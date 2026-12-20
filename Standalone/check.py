from pathlib import Path
import subprocess,sys,os,tempfile,time,json,threading,contextlib,hashlib
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parent
runtime=root/'runtime'
art=root/'checks'
art.mkdir(exist_ok=True)
def server():
    target=[runtime/'python/python.exe','-X','utf8',runtime/'main.py','--test-server']
    if '--exe' in sys.argv:target=[root/'BossInterview-Local.exe','--test-server']
    return subprocess.Popen(target,cwd=root,env={**os.environ,'BI_LOCAL_ROOT':str(profile)},stdin=subprocess.PIPE,stdout=subprocess.PIPE,encoding='utf8')
class Fixture(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def do_POST(self):
        assert self.path=='/v1/chat/completions' and self.headers.get('Authorization')=='Bearer local-fixture-key'
        doc=json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        sysmsg=doc['messages'][0]['content']
        print('MODEL',sysmsg[:18],flush=True)
        text='OK'
        if '匹配度' in sysmsg:text='{"score":92,"reason":"相关测试","missing":"无"}'
        if '自然、具体' in sysmsg:text='您好，我曾参与产品设计，有团队协作经验，对岗位感兴趣，方便交流吗？'
        if '清晰度' in sysmsg:text='{"avg":9.1,"critique":"表达具体"}'
        if '搜索词' in sysmsg:text='{"base_keywords":["设计师"],"expanded_keywords":["交互"],"preference_keywords":["双休"],"reason":"岗位匹配"}'
        if '针对职位整理' in sysmsg:text='# 测试简历\n\n## 工作经历\n三年产品设计、团队协作和用户访谈经验。\n<!-- BOSSINTERVIEW_RESUME_DONE -->'
        if '本地求职助手' in sysmsg:
            text='{"reply":"请确认加入外包","tool_calls":[{"name":"update_config","args":{"changes":{"profile":{"deal_breakers":["外包"]}}}}]}'
        payload=json.dumps(dict(id='req-test',choices=[dict(message=dict(content=text))],usage=dict(prompt_tokens=6,completion_tokens=8))).encode()
        self.send_response(200);self.send_header('Content-type','application/json');self.send_header('Content-Length',str(len(payload)));self.end_headers();self.wfile.write(payload)

@contextlib.contextmanager
def backend():
    p=server()
    try:
        url=p.stdout.readline().strip()
        assert url.startswith('http://127.0.0.1:'),url
        yield url
    finally:
        if p.poll() is None:p.communicate('stop\n',timeout=20)

def ui(b,url):
    host=url.split('/open/')[0]
    page=b.new_page(viewport={'width':1510,'height':920})
    page.set_default_timeout(6000)
    errors=[]
    def err(e):
        errors.append(str(e))
        print('ERR',str(e)[:220])
    page.on('pageerror',err)
    page.on('response',lambda res:print('HTTP',res.status,res.url.replace(host,'')) if res.status>=400 else None)
    page.on('console',lambda m:print('CONSOLE',m.text[:190]) if m.type=='error' else None)
    page.goto(url)
    page.wait_for_timeout(1250)
    def snap(name):
        print(name,page.locator('body').inner_text()[:188].replace('\n',' '),flush=True)
        page.screenshot(path=art/(name+'.png'))
    snap('assistant')
    assert '求职助手' in page.locator('body').inner_text()
    assert page.request.get(host+'/api/config').ok
    def api(path,payload=None):
        x=page.evaluate("""async ([path,payload])=>{let r=await fetch('/api/'+path,payload===null?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});return [r.status,await r.text()]}""",[path,payload])
        if x[0]>=400:print('API ERROR',path,x[0],x[1][:250])
        return json.loads(x[1])
    if '--verify' in sys.argv:
        page.get_by_title('AI 接口',exact=True).click()
        page.locator('#endpoint').fill(f'http://127.0.0.1:{fixture.server_port}/v1')
        page.locator('#model-name').fill('fixture-model')
        page.locator('#api-key').fill('local-fixture-key')
        page.locator('#test').click()
        page.get_by_text('连接成功',exact=False).wait_for()
        page.locator('#save').click()
        page.get_by_text('接口已保存',exact=False).wait_for()
        assert 'local-fixture-key' not in (profile/'model.json').read_text()
        page.locator('.desk-close').click()
        print(api('local/backup-resume',{'text':'# 测试\n三年产品设计，团队协作，原型设计，熟悉用户访谈。'}))
        cfg=api('config')
        cfg['search']['keywords']=['设计师']
        print('save',api('config',cfg))
        print('suggest',api('search/suggest',{'intent':'设计','base_keywords':[]}))
        j=api('local/jobs',{'jobs':[{'title':'交互设计师','company':'测试甲','city':'北京','salary':'20-30K','jd':'交互设计，用户访谈。'}]})
        print('inserted',j)
        assert j['inserted']==1
        rows='岗位名称,公司,城市,职位描述\n平面设计师,测试乙,上海,平面设计'
        assert api('local/jobs',{'jobs':rows})['inserted']==1
        assert api('local/jobs',{'jobs':rows})['duplicates']==1
        print('readiness',str(api('workbench/readiness'))[:430])
        for task in ['score','greet']:
            resp=api('workbench/'+task,{'job_ids':j['ids']})
            print('start',task,str(resp)[:290])
            for i in range(60):
                time.sleep(.25)
                status=api('workbench/status')
                if not status.get('task'):break
            print('result',str(status)[:490])
            row=api('jobs/'+j['ids'][0]);print('job',str(row)[:620])
            assert row['score']==92 and status['last_task']['status']=='completed'
            if task=='greet':assert row['greeting'] and row['greeting_score']>7
        print(api('assistant/messages',{'text':'把外包加到排除词'}))
        for _ in range(50):
            time.sleep(.25)
            if not api('assistant/messages')['busy']:break
        msgs=api('assistant/messages')
        print('messages',str(msgs)[:620])
        for m in msgs.get('messages',[]):
            if m['kind']=='action':
                print('confirm',api('assistant/actions/'+m['meta']['action_id']+'/confirm',{}))
                print('changed',api('config')['profile']['deal_breakers'])
        print('model',api('local/model'))
        assert '外包' in api('config')['profile']['deal_breakers']
        assert 'key' not in api('local/model')
        key=j['ids'][0]
        draft=api('local/tailor',{'id':key,'operation':'generate'})
        assert '测试简历' in draft['text'],draft
        assert api('local/tailor',{'id':key,'operation':'save','text':draft['text']})['ok']
        doc=page.request.get(host+'/api/local/draft/resume.pdf?id='+key)
        assert doc.body().startswith(b'%PDF'),doc.body()[:120]
        assert page.request.get(host+'/api/local/draft/resume.md?id='+key).text().splitlines()==draft['text'].splitlines()
        import io,docx
        word=docx.Document()
        word.add_paragraph('简历文档导入')
        buf=io.BytesIO();word.save(buf)
        for name,payload in [('resume.pdf',doc.body()),('cv.docx',buf.getvalue()),('file.md',b'# Demo'),('test.txt',b'Test')]:
            res=page.request.post(host+'/api/resume/upload',headers={'Origin':host},multipart={'file':dict(name=name,mimeType='application/octet-stream',buffer=payload)})
            assert res.ok,(name,res.status,res.text()[:200])
        print('PASS resume generation, PDF/MD export and 4 formats upload',flush=True)
        remote=api('remote/settings',{'enabled':True})
        assert remote['listener']['listening'],remote
        import urllib.request as ur,http.cookiejar
        remote_url='http://127.0.0.1:'+str(remote['port'])
        device=ur.build_opener(ur.ProxyHandler({}),ur.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        def remote_call(path,obj=None):
            req=ur.Request(remote_url+'/api/'+path,data=json.dumps(obj).encode() if obj else None,headers={'Content-Type':'application/json','Origin':remote_url})
            try:
                with device.open(req,timeout=5) as rr:return rr.status,json.load(rr)
            except ur.HTTPError as e:return e.code,e.read()[:100]
        assert remote_call('jobs')[0]==401
        code=api('remote/pairing-code',{})['code']
        rc=remote_call('remote/pair',dict(code=code,device_name='Test'))
        assert rc[0]==200,rc
        assert remote_call('jobs')[0]==200
        assert remote_call('local/model')[0]==403
        assert api('remote/devices/'+rc[1]['device']['id']+'/revoke',{})
        assert remote_call('jobs')[0]==401
        assert not api('remote/settings',{'enabled':False})['enabled']
        print('PASS pair, read, secret isolation and revoke',flush=True)
        assert api('workbench/deliver',{'job_ids':j['ids']})['error'].startswith('包含没有职位链接')
    for path in ['/','/workbench','/jobs','/monitor','/config','/remote','/account','/config?tab=ai']:
        page.goto(host+path+('&' if '?' in path else '?')+'check=1')
        page.wait_for_timeout(880)
        if path=='/jobs' and '--verify' in sys.argv:
            page.get_by_text('测试甲',exact=True).first.click()
            page.get_by_role('button',name='定制简历',exact=True).first.click()
            from playwright.sync_api import expect
            import re
            expect(page.locator('#draft')).to_have_value(re.compile('测试简历'))
            page.locator('.desk-close').click()
            page.get_by_text('正在检查评分条件',exact=True).wait_for(state='hidden',timeout=18000)
        assert len(page.locator('body').inner_text())>40,path
        snap(path.replace('/','').replace('?','_') or 'dashboard')
    assert not errors,errors
    page.close()

if __name__=='__main__':
    fixture=ThreadingHTTPServer(('127.0.0.1',0),Fixture)
    threading.Thread(target=fixture.serve_forever,daemon=True).start()
    with tempfile.TemporaryDirectory(dir=art,ignore_cleanup_errors=True) as tmp,sync_playwright() as p:
        profile=Path(tmp)
        import socket
        with socket.socket() as soc:
            soc.bind(('127.0.0.1',0))
            (profile/'config.yaml').write_text('remote:\n  port: '+str(soc.getsockname()[1])+'\n',encoding='utf8')
        b=p.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',headless=True)
        try:
            with backend() as url:ui(b,url)
            if '--verify' in sys.argv:
                with backend() as url:
                    p2=b.new_page()
                    p2.goto(url)
                    host=url.split('/open/')[0]
                    assert '外包' in p2.request.get(host+'/api/config').json()['profile']['deal_breakers']
                    assert len(p2.request.get(host+'/api/local/export').json())==2
                    assert p2.request.get(host+'/api/diagnostics/ai').json()['ok']
                    print('PASS restart, model, jobs and profile persistence')
                    p2.close()
        finally:
            b.close()
            if (profile/'desktop.log').exists():print((profile/'desktop.log').read_text('utf8')[-950:])
    fixture.shutdown()
