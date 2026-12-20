from pathlib import Path
from contextlib import closing
from io import BytesIO
from html import escape
import re,os,threading,hashlib

render_lock=threading.Lock()
def pdf(text):
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfbase import pdfmetrics
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    buf=BytesIO()
    with render_lock:
        try:
            if 'CJKLocal' not in pdfmetrics.getRegisteredFontNames():
                fonts=Path(os.environ['WINDIR'])/'Fonts'
                font=next(p for p in [fonts/'msyh.ttc',fonts/'simsun.ttc',fonts/'simhei.ttf'] if p.exists())
                pdfmetrics.registerFont(TTFont('CJKLocal',str(font),subfontIndex=0))
            face='CJKLocal'
        except (StopIteration,ValueError,OSError):
            pdfmetrics.registerFont(UnicodeCIDFont('STSong-Light'))
            face='STSong-Light'
        doc=SimpleDocTemplate(buf,pagesize=A4,leftMargin=42,rightMargin=42,topMargin=38,bottomMargin=38)
        paragraphs=[]
        for line in text.splitlines():
            line=line.strip()
            if not line:continue
            size=19 if line.startswith('# ') else 14 if line.startswith('#') else 10.5
            line=re.sub('^#+ +','',line).replace('**','')
            style=ParagraphStyle('cv',fontName=face,fontSize=size,leading=size*1.55,wordWrap='CJK',spaceAfter=4,spaceBefore=6 if size>11 else 0)
            paragraphs.append(Paragraph(escape(line),style))
        doc.build(paragraphs)
    return buf.getvalue()

def install(app,core,home,cloud,only_local,body,reply):
    from bottle import response,request
    from bossinterview.ai import resume
    from bossinterview.config import load_config
    root=home/'drafts'
    root.mkdir(exist_ok=True)
    @app.post('/api/local/tailor')
    def tailor():
        only_local()
        args=body()
        key=str(args.get('id',''))
        with closing(core._get_web_db()) as conn:
            row=conn.execute('SELECT title,company,jd,salary FROM jobs WHERE id=?',(key,)).fetchone()
        if not row:return reply({'error':'岗位不存在'},404)
        path=root/(hashlib.sha256(key.encode()).hexdigest()+'.md')
        op=args.get('operation')
        if op=='read':return reply({'text':path.read_text('utf8') if path.exists() else ''})
        if op=='generate':
            profile=load_config(core.CONFIG_PATH)['profile']
            source=Path(profile.get('resume_path') or '')
            if not source.is_file():return reply({'error':'请先上传一份简历'},400)
            original=source.read_text('utf8')
            try:
                result=cloud.run_task('resume',{**dict(row),'resume':original,'resume_max_pages':2},8192)
                text=result.text.split(resume.RESUME_COMPLETION_MARKER)[0].strip()
                if not text:return reply({'error':'模型未返回有效内容'},422)
                issues=resume._find_blocking_integrity_issues(text,original)
                return reply({'text':text,'issues':issues})
            except cloud.AIRequestError as e:return reply({'error':e.user_message},400)
        if op!='save':return reply({'error':'未知操作'},400)
        text=str(args.get('text') or '').strip()
        if not 0<len(text)<=80000:return reply({'error':'草稿内容应为 1 到 80000 个字符'},400)
        path.write_text(text,'utf8')
        return reply({'ok':True})
    @app.get('/api/local/draft/<name>')
    def download(name):
        only_local()
        key=str(request.query.get('id',''))
        path=root/(hashlib.sha256(key.encode()).hexdigest()+'.md')
        if not path.is_file() or name not in ('resume.pdf','resume.md'):return reply({'error':'请先保存草稿'},404)
        response.set_header('Content-Disposition','attachment; filename="'+name+'"')
        response.content_type='application/pdf' if name.endswith('pdf') else 'text/markdown; charset=utf-8'
        return pdf(path.read_text('utf8')) if name.endswith('pdf') else path.read_bytes()
