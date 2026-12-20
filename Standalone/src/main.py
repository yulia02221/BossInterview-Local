"""Independent single-user desktop deployment of the recovered job management modules."""
import os,sys,threading,ctypes,secrets,datetime,json,time,hashlib,logging,traceback,shutil,sqlite3
from pathlib import Path
from contextlib import closing
from wsgiref.simple_server import WSGIRequestHandler,make_server
from urllib.parse import urlsplit
from http.cookies import SimpleCookie
base=Path(__file__).resolve().parent
data=Path(os.getenv('BI_LOCAL_ROOT') or Path(os.environ['LOCALAPPDATA'])/'JobDeskLocal').absolute()
data.mkdir(parents=True,exist_ok=True)
os.environ.update(BI_LOCAL_ROOT=str(data),BOSSINTERVIEW_HOME=str(data),BOSSINTERVIEW_NODE_PATH=str(base/'modules/patchright/driver/node.exe'),BOSSINTERVIEW_DESKTOP='1',PYTHONUTF8='1')
os.chdir(data)
sys.path.extend([str(base/'modules'),str(base/'native'),str(base)])
dll=os.add_dll_directory(str(base/'native'))
sys.dont_write_bytecode=True
if sys.stderr is None:sys.stderr=open(data/'runtime.log','a',encoding='utf8')
if sys.stdout is None:sys.stdout=sys.stderr
logging.basicConfig(filename=data/'desktop.log',encoding='utf8',level=logging.WARNING)
logging.getLogger('httpx').setLevel(logging.ERROR)
def failure(t,v,tb):
    logging.critical('Desktop error',exc_info=(t,v,tb))
    if hasattr(sys,'_bi_visible'):
        ctypes.windll.user32.MessageBoxW(None,'启动异常，请查看 '+str(data/'desktop.log'),'求职助手',16)
    else:traceback.print_exception(t,v,tb)
sys.excepthook=failure
headless='--test-server' in sys.argv
window_test='--window-test' in sys.argv
if not headless and not window_test:sys._bi_visible=True
import yaml
from bottle import Bottle,request,response,abort,static_file
from bossinterview.web import server as core,assistant_routes,remote_auth as ra
from bossinterview import db,browser
from bossinterview.browser import runtime
from bossinterview.ai import cloud
from bossinterview.config import load_config,DEFAULTS
core.set_base_dir(data)
cfgpath=data/'config.yaml'
if not cfgpath.exists():
    conf=load_config(cfgpath)
    conf['profile']['resume_path']=''
    cfgpath.write_text(yaml.safe_dump(conf,allow_unicode=True,sort_keys=False),'utf8')
browser.configure(load_config(cfgpath))
runtime.account_profile=data/'chrome-profile'
with closing(core._get_web_db()) as c:pass
app=Bottle()
def reply(payload,code=200):return core._json_response(payload,code)
def is_local():return ra.request_channel(request.environ)=='local'
def only_local():
    if not is_local():abort(403,'仅限本机')
def body():
    j=request.json
    if not isinstance(j,dict):abort(400,'需要 JSON 对象')
    return j
import materials
materials.install(app,core,data,cloud,only_local,body,reply)
@app.get('/api/local/model')
def provider():
    only_local()
    cfg=cloud.settings()
    return reply(dict(url=cfg['url'],model=cfg['model'],hasKey=bool(cfg['key']),**cloud.stats()))
@app.post('/api/local/model')
def update_provider():
    only_local()
    x=body()
    try:
        if x.get('operation')=='remove':
            cloud.save(dict(model='',key='',url=''))
            return provider()
        cfg=cloud.candidate(x)
        if x.get('operation')=='test':
            result=cloud.request_model(cfg,'test','测试连接',128)
            return reply(dict(ok=True,content=result.text[:100]))
        cloud.save(cfg)
        return provider()
    except (ValueError,cloud.AIRequestError) as e:return reply({'error':str(e)},400)
@app.get('/api/points/status')
def usage():
    return reply(cloud.status())
@app.get('/api/diagnostics/ai')
def diagnose():
    try:
        cloud.run_task('test','测试连接',128)
        return reply(dict(ok=True,checks=[],messages=[]))
    except Exception as e:return reply(dict(ok=False,messages=[str(e)],checks=[]))
@app.get('/api/local/usage')
def recent():
    with closing(core._get_web_db()) as c:
        events=[dict(x) for x in c.execute('SELECT action,created_at,title FROM history LEFT JOIN jobs ON jobs.id=history.job_id ORDER BY history.id DESC LIMIT 30'.replace('action,created_at','action,history.created_at'))]
    return reply(dict(events=events,**cloud.stats()))
@app.post('/api/local/jobs')
def add_jobs():
    only_local()
    rows=body().get('jobs')
    if isinstance(rows,str):
        import csv,io
        names={'岗位名称':'title','岗位':'title','职位':'title','公司':'company','城市':'city','薪资':'salary','职位描述':'jd','岗位描述':'jd','职位链接':'url','经验':'experience'}
        rows=[{names.get(k.strip(),k.strip()):v for k,v in row.items() if k} for row in csv.DictReader(io.StringIO(rows.lstrip('\ufeff')))]
    if not isinstance(rows,list) or not 1<=len(rows)<=500:return reply({'error':'需要 1 到 500 条岗位记录'},400)
    fields='title company salary city experience jd hr_name hr_title hr_active company_size company_industry url'.split()
    clean=[]
    for i,row in enumerate(rows,1):
        if not isinstance(row,dict):return reply({'error':f'第 {i} 条记录格式错误'},400)
        job={k:str(row.get(k) or '').strip()[:(30000 if k=='jd' else 1024)] for k in fields}
        if not all(job[k] for k in ('title','company','jd')):return reply({'error':f'第 {i} 条缺少岗位、公司或职位描述'},400)
        url=urlsplit(job['url'])
        if job['url'] and (url.scheme!='https' or url.hostname not in ('www.zhipin.com','zhipin.com') or not url.path.startswith('/job_detail/')):
            return reply({'error':f'第 {i} 条链接须为 BOSS 直聘 HTTPS 职位详情页，也可留空。'},400)
        identity=url.path if job['url'] else '\n'.join(job[k] for k in ['company','title','city','jd'])
        job['id']='local-'+hashlib.sha256(identity.encode()).hexdigest()[:20]
        clean.append(job)
    ids=[]
    with closing(core._get_web_db()) as c,c:
        for job in clean:
            if c.execute('SELECT id FROM jobs WHERE id=?',(job['id'],)).fetchone():continue
            db.insert_job(c,job)
            ids.append(job['id'])
    return reply(dict(inserted=len(ids),duplicates=len(rows)-len(ids),ids=ids))

@app.post('/api/workbench/deliver')
def deliver():
    ids=body().get('job_ids') or []
    if not isinstance(ids,list) or not ids:return reply({'error':'请选择岗位'},400)
    with closing(core._get_web_db()) as conn:
        for key in ids:
            row=conn.execute('SELECT url FROM jobs WHERE id=?',(str(key),)).fetchone()
            if not row or not row['url']:
                return reply({'error':'包含没有职位链接的岗位，请取消勾选后再投递。'},400)
    return core.api_workbench_deliver()

@app.get('/api/local/export')
def export():
    only_local()
    with closing(core._get_web_db()) as c:
        jobs=[dict(r) for r in c.execute('SELECT * FROM jobs ORDER BY created_at DESC')]
    response.set_header('Content-Disposition','attachment; filename="jobs.json"')
    return reply(jobs)

@app.get('/api/local/profile')
def profile():
    only_local()
    return reply(dict(name='本机用户',date=datetime.date.today().isoformat()))

@app.post('/api/local/backup-resume')
def text_resume():
    only_local()
    text=str(body().get('text','')).strip()
    if not 1<=len(text)<=80000:return reply({'error':'请粘贴 1 至 80000 字的简历内容'},400)
    path=core.RESUME_DIR/'resume-local.md'
    path.parent.mkdir(exist_ok=True,parents=True)
    path.write_text(text,'utf8')
    cfg=load_config(cfgpath)
    cfg['profile']['resume_path']=str(path)
    write_config(cfg)
    return reply(dict(success=True))

def write_config(cfg):
    p=cfgpath.with_suffix('.new')
    p.write_text(yaml.safe_dump(cfg,allow_unicode=True,sort_keys=False),'utf8')
    p.replace(cfgpath)

@app.post('/api/resume/upload')
def upload_resume():
    only_local()
    f=request.files.get('file')
    if not f:return reply({'error':'未选择文件'},400)
    name=f.raw_filename or f.filename
    ext=Path(name).suffix.lower()
    content=f.file.read(10485761)
    if len(content)>10485760:return reply({'error':'简历不能超过 10MB'},400)
    try:
        if ext in ['.pdf','.txt']:
            if ext=='.pdf':
                from pypdf import PdfReader
                from io import BytesIO
                document=PdfReader(BytesIO(content))
                if len(document.pages)>50:raise ValueError('简历页数超过 50 页')
                text='\n'.join((page.extract_text() or '') for page in document.pages)
            else:text=content.decode('utf-8-sig')
            if not text.strip():raise ValueError('未能提取文字，请上传文字版 PDF 或粘贴正文')
            name=Path(name).stem+'.md'
            content=text.encode('utf8')
        safe,content=core.prepare_resume_content(name,content)
        path=core.RESUME_DIR/Path(safe).name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_bytes(content)
        cfg=load_config(cfgpath)
        cfg['profile']['resume_path']=str(path)
        write_config(cfg)
        return reply(dict(success=True,filename=path.name,size=len(content),path=str(path)))
    except Exception as e:
        return reply({'error':str(e) if isinstance(e,ValueError) else '无法读取简历，请检查文件格式或改为 Markdown'},400)

@app.post('/api/config')
def config_save():
    raw=body()
    if not is_local() and not ra.can_use_sensitive(request.environ,core._remote_settings()):abort(403)
    cfg=load_config(cfgpath)
    for group in ('profile','search','ai','autonomy','scoring','throttle','follow_up','monitor'):
        if not isinstance(raw.get(group),dict):continue
        for key,val in raw[group].items():
            if key in ('resume_path','resume_output_dir','chat_url') or key.startswith('_'):continue
            if key in DEFAULTS[group] or key in ('target_roles','portfolio_url','extra_highlights','resume_max_pages','resume_max_tokens'):
                cfg[group][key]=val
    try:
        p=cfg['profile']
        if float(p['salary_max']) and float(p['salary_min'])>float(p['salary_max']):raise ValueError('最低薪资不能高于最高薪资')
        if cfg['autonomy']['level'] not in ['manual','smart','auto']:raise ValueError('自动化档位无效')
        if cfg['search'].get('keywords') or cfg['search'].get('base_keywords'):core.search_preview(cfg)
        write_config(cfg)
        return reply({'success':True,'message':'配置已保存'})
    except (TypeError,ValueError) as e:return reply({'error':str(e)},400)

class Quiet(WSGIRequestHandler):
    def log_message(self,*args):pass

def listen(host,port,handler):
    srv=make_server(host,port,handler,server_class=core.ThreadingWSGIServer,handler_class=Quiet)
    threading.Thread(target=srv.serve_forever,daemon=True).start()
    return srv

remote=None
def remote_start(cfg):
    global remote
    if cfg.enabled and not remote:
        remote=listen('127.0.0.1',cfg.port,ra.RemoteAccessMiddleware(app,core._get_web_db,core._remote_settings))
    elif not cfg.enabled and remote:
        remote.shutdown()
        remote.server_close()
        remote=None

@app.route('/api/remote/settings',method=['GET','POST'])
def remote_cfg():
    if request.method=='POST':
        only_local()
        x=body()
        cfg=load_config(cfgpath)
        r=cfg['remote']
        url=str(x.get('public_url',r.get('public_url',''))).strip().rstrip('/')
        if url and (not url.startswith('https://') or not urlsplit(url).hostname or urlsplit(url).path):
            return reply({'error':'请填写 HTTPS 反向代理的根地址，或留空。'},400)
        r.update(host='127.0.0.1',public_url=url,token_ttl_days=max(1,min(180,int(x.get('token_ttl_days',30)))),
                 enabled=bool(x.get('enabled',r.get('enabled'))),allow_sensitive_ops=bool(x.get('allow_sensitive_ops',False)))
        try:remote_start(ra.RemoteSettings.from_config(cfg))
        except OSError:return reply({'error':'远程端口被占用，请检查本机 8687 端口'},409)
        write_config(cfg)
    r=core._remote_settings()
    return reply(dict(enabled=r.enabled,port=r.port,host=r.host,public_url=r.public_url,token_ttl_days=r.token_ttl_days,
                      allow_sensitive_ops=r.allow_sensitive_ops,listener=dict(listening=bool(remote),running=bool(remote),address='127.0.0.1:'+str(r.port)),tunnel=dict(configured=False,running=False,logs=[])))
@app.hook('before_request')
def guard():
    if request.content_length>12*1024*1024:abort(413)
    if is_local():return
    if request.path.startswith('/api/local/'):abort(403)
    if request.method not in ('GET','HEAD') and request.path not in ['/api/remote/pair','/api/remote/logout','/api/search/preview']:
        device=ra.request_device(request.environ) or {}
        if device.get('role')!='owner' or request.path.startswith('/api/remote/'):abort(403)

for route in core.app.routes:
    if route.callback.__module__!=core.__name__:continue
    if route.rule in ('/api/remote/settings','/api/remote/tunnel/restart','/api/points/status','/api/diagnostics/ai'):continue
    if route.rule in ('/api/config','/api/resume/upload','/api/workbench/deliver') and route.method=='POST':continue
    app.route(route.rule,method=route.method,callback=route.callback)
assistant=assistant_routes.register_routes(app,core._get_web_db,core._remote_settings)
token=secrets.token_urlsafe(32)
cookie='bi_session_'+token[:10]
def local(env,start):
    if env.get('PATH_INFO')=='/open/'+token:
        start('302 Found',[('Location','/assistant'),('Set-Cookie',cookie+'='+token+'; Path=/; HttpOnly; SameSite=Strict'),('Cache-Control','no-store'),('Referrer-Policy','no-referrer')])
        return [b'']
    cookies=SimpleCookie(env.get('HTTP_COOKIE',''))
    if cookie not in cookies or not secrets.compare_digest(cookies[cookie].value,token):
        start('403 Forbidden',[('Content-Type','text/plain')])
        return [b'Open the desktop application to access this local workspace.']
    def headers(status,h,exc=None):
        h.extend([('X-Frame-Options','DENY'),('Referrer-Policy','no-referrer'),('Content-Security-Policy',"default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")])
        return start(status,h,exc)
    return app(env,headers)
def start():
    global local_server
    local_server=listen('127.0.0.1',0,ra.LocalAccessMiddleware(local))
    remote_cfg_saved=core._remote_settings()
    if remote_cfg_saved.enabled and not headless:
        try:remote_start(remote_cfg_saved)
        except OSError:logging.exception('Remote listener failed')
    return 'http://127.0.0.1:'+str(local_server.server_port)+'/open/'+token

def desktop(url):
    import webview
    webview.settings['ALLOW_FILE_URLS']=False
    webview.settings['ALLOW_DOWNLOADS']=True
    webview.settings['OPEN_EXTERNAL_LINKS_IN_BROWSER']=True
    win=webview.create_window('BossInterview · 本地版',url,width=1440,height=910,min_size=(980,680),text_select=True,background_color='#ECEEF1',hidden=window_test)
    core.register_desktop_hooks(win.show)
    def verify_window():
        try:
            for _ in range(70):
                time.sleep(.25)
                try:content=win.evaluate_js('document.body.innerText')
                except Exception:continue
                if content and '求职助手' in content and '岗位池' in content:
                    (data/'window-check.txt').write_text(content[:500],encoding='utf8')
                    return
        finally:win.destroy()
    webview.start(verify_window if window_test else None,gui='edgechromium',private_mode=False,storage_path=str(data/'webview'),icon=str(base/'modules/resources/icon.ico'))
    if window_test and not (data/'window-check.txt').exists():raise RuntimeError('WebView2 page did not render')
if __name__=='__main__':
    url=start()
    try:
        if headless:
            print(url,flush=True)
            for line in sys.stdin:
                if line.strip()=='stop':break
        else:desktop(url)
    finally:
        runtime.stop_runtime()
        local_server.shutdown()
        if remote:remote.shutdown()
