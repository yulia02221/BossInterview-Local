import shutil,sys,hashlib,zipfile,subprocess
from pathlib import Path
here=Path(__file__).resolve().parent
root=here.parent
src=here/'src'
out=here/'runtime'
web=out/'modules/bossinterview/web/frontend/dist'
out.mkdir(exist_ok=True)
if not web.exists() or '--refresh' in sys.argv:
    shutil.copytree(root/'tools/python313',out/'python',dirs_exist_ok=True)
    shutil.copytree(root/'recovered/modules',out/'modules',dirs_exist_ok=True,ignore=shutil.ignore_patterns('__pycache__'))
    (out/'native').mkdir(exist_ok=True)
    for f in (root/'client/_internal').iterdir():
        if f.is_file() and f.suffix in {'.dll','.pyd'} and f.name.lower() not in {'python313.dll','python3.dll'}:shutil.copy2(f,out/'native')
for name,dest in [('main.py','main.py'),('materials.py','materials.py'),('cloud.py','modules/bossinterview/ai/cloud.py'),('policy.py','modules/bossinterview/policy.py')]:
    shutil.copy2(src/name,out/dest)
js=root/'report/frontend/index-BgWLpiqB.js'
original=js.read_text('utf8')
lines=original.splitlines(keepends=True)
assert 'function a5' in lines[11899] and 'AI 服务' in lines[24165]
def sub(a,b,t):
    lines[a-1]=t+'\n'
    for i in range(a,b):lines[i]=''
sub(14179,14189,'''c==="local"&&r.pathname==="/jobs"&&s.jsx("button",{className:N,onClick:deskImport,children:"导入岗位"}),
c==="local"&&s.jsx("button",{className:N,title:"本机活动",onClick:deskActivity,children:s.jsx(GP,{className:"h-3.5 w-3.5"})}),
c==="local"&&s.jsxs("button",{className:N,title:"AI 接口",onClick:deskAI,children:[s.jsx(sf,{className:"h-3.5 w-3.5"}),E("AI 接口")]}),''')
sub(14230,14236,'''s.jsx("button",{className:"w-full rounded-lg p-2 text-left",onClick:deskResume,children:"简历管理"}),''')
sub(15658,15673,'T.mode!=="monitor"&&s.jsx("small",{className:"ml-auto text-muted",children:"使用自配模型"}),')
sub(15709,15711,'N?.ok ? "模型用量按服务商实际结算" : "请检查 AI 接口配置",')
sub(18080,18080,'label:"本机工作区",')
sub(20085,20101,'I=s.jsx(BS,{title:"生成招呼语",lines:["已选 "+T.length+" 个岗位。使用自配模型进行生成与复核。"],note:"生成后可编辑，确认后再发送。"}),')
sub(22404,22450,'X=s.jsx(kt,{title:"用量提示",description:"每个岗位单独评分。调用次数受搜索范围和招呼语复核次数影响，按所配置模型的实际用量结算。"});')
sub(24214,24305,'s.jsx(DeskSettings,{}),')
sub(53524,53524,'children:"开启本机 8687 配对端口。手机访问请在自建服务器设置中填写指向该端口的 HTTPS 代理地址。",')
sub(53531,53543,'checked:!!u?.enabled,disabled:A,onChange:(re)=>z({enabled:re}),')
sub(53548,53571,'u?.public_url&&s.jsx("span",{children:u.public_url}),')
sub(53584,53590,'children:[')
sub(56887,56887,'"",')
sub(57198,57198,': (w?.model || "请先配置 AI 接口")+" · Enter 发送，Shift + Enter 换行",')
text=''.join(lines)
text=text.replace('!r &&\n                i.url &&','s.jsx(DeskTailorButton,{job:i}),!r &&\n                i.url &&')
assert 's.jsx(DeskTailorButton' in text
text=text.replace('window.addEventListener("bossinterview:config-saved", C),','window.addEventListener("bossinterview:config-saved", C),window.addEventListener("desk-model",qLocalRefresh),').replace('window.removeEventListener("bossinterview:config-saved", C),','window.removeEventListener("bossinterview:config-saved", C),window.removeEventListener("desk-model",qLocalRefresh),').replace('const C = () => {\n          b("local");','const qLocalRefresh=()=>b("all"), C = () => {\n          b("local");')
assert 'const qLocalRefresh=' in text
text=text.replace('s.jsx(a5, {','s.jsx(DesktopIdentity, {').replace('s.jsx(UQ, {','s.jsx(s.Fragment, {').replace('s.jsx(RQ, {})','null').replace('s.jsx(VQ, {})','s.jsx(DeskSettings, {})')
text=text.replace('["active", "grace"].includes(e.state) &&','').replace('账号中心','本机工作区').replace('平台 AI 服务暂未开放','请先在右上角配置 AI 接口').replace('调整表达风格，查看积分与服务状态。','设置接口、模型和表达风格。').replace('AI 由平台提供，按积分计费，无需 API Key。','请先点右上角的 AI 接口，填写服务地址、模型名称和密钥。').replace('按实际 Token 消耗积分','按服务商实际用量计费').replace('岗位评分与积分。','岗位评分与模型状态。')
text=text.replace('远程 · 操作员：可查看数据、启停任务、审批与发送','远程 · 操作员：只读访问，修改须在本机授权').replace('远程 · 所有者：可修改 AI 设置、管理其他设备','远程 · 所有者：可操作任务，密钥与配对须在本机管理')
text=text.replace('q5();\nX5();',(src/'local.js').read_text('utf8')+'\nq5();\nX5();')
assert 'function DesktopIdentity' in text
text=text.replace('md|docx','md|docx|pdf|txt').replace('.md,.docx','.md,.docx,.pdf,.txt').replace('.md 或 .docx','Markdown、Word、PDF 或 TXT').replace('.md / .docx','Markdown / Word / PDF / TXT').replace('.md、.docx','.md、.docx、.pdf、.txt').replace('正在检查浏览器、关键词和积分','正在检查浏览器、关键词和模型')
(web/'assets/index-BgWLpiqB.js').write_text(text,'utf8')
old=root/'recovered/modules/bossinterview/web/frontend/dist/assets/index-BlkLt2ep.css'
(web/'assets/index-BlkLt2ep.css').write_text(old.read_text('utf8')+'\n'+(src/'local.css').read_text('utf8'),'utf8')
if '--pack' in sys.argv:
    import pack
    pack.run(out,here)
