async function deskRequest(path,obj){
 const res=await fetch('/api/local/'+path,obj?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(obj)}:{cache:'no-store'});
 let value=await res.json().catch(()=>({error:'无法读取服务响应'}))
 if(!res.ok)throw Error(value.error||'请求失败')
 return value
}
function DesktopIdentity({children}){
 const [local,setLocal]=k.useState(null)
 k.useEffect(()=>{fetch('/api/local/profile').then(res=>res.ok?res.json():null).then(setLocal).catch(()=>setLocal(null))},[])
 const info=local?{user:{email:local.name},device:{id:'local'},remote:{},onboarding_pending:false}:null
 return s.jsx(gA.Provider,{value:{account:info,channel:info?'local':'remote',refresh:async()=>{},action:async(name)=>{if(name==='onboarding/complete')localStorage.setItem('tutorial','done');return {}},error:''},children})
}
function deskModal(title,html){
 const d=document.createElement('dialog')
 d.className='desk-modal';d.setAttribute('aria-label',title)
 d.innerHTML='<div class="desk-line"><h2>'+title+'</h2><button class="desk-close" aria-label="关闭">×</button></div>'+html+'<p class="desk-feedback" role="status"></p>'
 d.querySelector('.desk-close').onclick=()=>d.close()
 document.body.appendChild(d)
 d.onclose=()=>d.remove()
 d.showModal()
 const $=sel=>d.querySelector(sel)
 const note=(text,bad=false)=>{let el=$('.desk-feedback');el.textContent=text;el.style.color=bad?'#d45132':'inherit'}
 const run=async fn=>{
  let controls=d.querySelectorAll('button:not(.desk-close)')
  controls.forEach(c=>c.disabled=true)
  note('处理中…')
  try{await fn()}catch(e){note(e.message,true)}finally{controls.forEach(c=>c.disabled=false)}
 }
 return {$,note,run,d}
}
function deskAI(){
 const {$,note,run,d}=deskModal('AI 接口',`
 <p>使用兼容 OpenAI Chat Completions 的服务。简历、岗位及相关对话会随任务发送至你选择的接口，请使用可信服务。</p>
 <label>接口地址<input id="endpoint" placeholder="https://api.openai.com/v1" autocomplete="off"></label>
 <p>可填写基础路径或完整的 /chat/completions 地址。本机模型可使用 http://127.0.0.1:11434/v1。</p>
 <label>模型名称<input id="model-name" placeholder="填写服务商提供的模型 ID" autocomplete="off"></label>
 <label>API Key<input type="password" id="api-key" autocomplete="new-password" placeholder="仅保存在本机"></label>
 <label class="desk-check"><input type="checkbox" id="without"> 不使用密钥，清除已保存的密钥</label>
 <p id="usage"></p><div class="desk-line"><button id="forget">清除配置</button><span style="flex:1"></span><button id="test">测试连接</button><button class="strong" id="save">保存接口</button></div>`)
 function load(x){
  $('#endpoint').value=x.url;$('#model-name').value=x.model;$('#api-key').value='';$('#without').checked=false
  $('#api-key').placeholder=x.hasKey?'已保存，留空保持不变':'本机模型可留空'
  $('#usage').textContent='今日成功请求 '+x.calls+' 次 · 服务商返回 '+x.tokens+' Tokens'
 }
 run(async()=>{load(await deskRequest('model'));note('')})
 const cfg=()=>({url:$('#endpoint').value,model:$('#model-name').value,key:$('#api-key').value,clear:$('#without').checked})
 $('#api-key').oninput=()=>{if($('#api-key').value)$('#without').checked=false}
 $('#test').onclick=()=>run(async()=>{note('正在请求模型…');const r=await deskRequest('model',{...cfg(),operation:'test'});note('连接成功，模型返回 '+r.content+'。请保存以启用。')})
 $('#save').onclick=()=>run(async()=>{load(await deskRequest('model',cfg()));window.dispatchEvent(new Event('bossinterview:points-changed'));note('接口已保存。可以关闭此窗口，开始使用助手。');window.dispatchEvent(new Event('desk-model'))})
 $('#forget').onclick=()=>run(async()=>{if(!confirm('清除本机保存的 AI 接口和密钥？'))return note('已取消');load(await deskRequest('model',{operation:'remove'}));note('已清除');window.dispatchEvent(new Event('bossinterview:points-changed'))})
}
function deskImport(){
 const {$,note,run}=deskModal('导入岗位',`
 <p>手动录入岗位，或选择 UTF-8 CSV 和 JSON 文件批量导入。岗位名称、公司与职位描述必填。无链接的岗位可评分、生成招呼语，无法向平台投递。</p>
 <div class="desk-row"><label>岗位名称<input name="title"></label><label>公司<input name="company"></label><label>城市<input name="city"></label><label>薪资<input name="salary" placeholder="如 15-25K"></label></div>
 <label>职位描述<textarea name="jd" rows="5"></textarea></label>
 <label>职位链接（选填）<input name="url" placeholder="https://www.zhipin.com/job_detail/…"></label>
 <div class="desk-line"><button id="csv">下载 CSV 模板</button><button id="select">从文件导入</button><button class="strong" id="add">保存岗位</button></div>
 <input id="file" type="file" accept=".csv,.json" hidden>`)
 const submit=async jobs=>{const x=await deskRequest('jobs',{jobs});note('新增 '+x.inserted+' 个岗位，跳过重复 '+x.duplicates+' 个。');if(x.inserted)setTimeout(()=>location.assign('/jobs?imported='+Date.now()),850)}
 $('#add').onclick=()=>run(()=>submit([Object.fromEntries(['title','company','salary','city','jd','url'].map(x=>[x,$('[name='+x+']').value]))]))
 $('#select').onclick=()=>$('#file').click()
 $('#file').onchange=()=>run(async()=>{let file=$('#file').files[0];if(!file)return;let text=await file.text();await submit(/\.json$/i.test(file.name)?JSON.parse(text):text)})
 $('#csv').onclick=()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeff岗位名称,公司,城市,薪资,职位描述,职位链接,经验\r\n'],{type:'text/csv;charset=utf-8'}));a.download='岗位模板.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),10000)}
}
function deskResume(){
 const {$,note,run}=deskModal('简历管理',`
 <p>粘贴简历原文或上传 Markdown、Word（.docx）、文字版 PDF、TXT 文件。新简历将替代当前使用的版本。</p>
 <label>上传文件<input type="file" id="cvfile" accept=".pdf,.txt,.md,.docx"></label>
 <label>简历正文<textarea rows="10" id="cv"></textarea></label><div class="desk-line"><button id="upload">上传所选文件</button><button id="paste" class="strong">保存正文</button></div>`)
 $('#paste').onclick=()=>run(async()=>{await deskRequest('backup-resume',{text:$('#cv').value});note('已保存，重新检测就绪状态后生效。')})
 $('#upload').onclick=()=>run(async()=>{
  let f=$('#cvfile').files[0];if(!f)return note('请先选择文件',true)
  let body=new FormData();body.append('file',f)
  let res=await fetch('/api/resume/upload',{method:'POST',body});let x=await res.json();if(!res.ok)throw Error(x.error);note('已保存 '+x.filename+'，重新检测就绪状态后生效。')
 })
}
function deskActivity(){
 const {$,note,run}=deskModal('本机活动','<div id="events"></div>')
 run(async()=>{const x=await deskRequest('usage');note('今日成功请求 '+x.calls+' 次 · '+x.tokens+' Tokens');$('#events').textContent=x.events.map(r=>[r.created_at,r.title,r.action].join('　')).join('\n')||'暂无操作记录。'})
}
function DeskTailorButton({job}){
 const {channel}=jt()
 if(channel!=='local')return null
 return s.jsx(J,{variant:'secondary',size:'sm',className:'mt-3',onClick:ev=>{ev.stopPropagation();deskTailor(job)},children:'定制简历'})
}
function deskTailor(job){
 const {$,note,run}=deskModal('定制简历','<p id="target"></p><p>生成会把原简历和岗位说明发送给已配置的模型。请核实日期、经历和联系方式。此草稿只保存在本机，不会自动发给招聘方。</p><label>Markdown 草稿<textarea rows="12" id="draft"></textarea></label><div class="desk-line"><button id="make">AI 生成</button><button id="keep">保存草稿</button><button id="md">导出 MD</button><button id="pdf" class="strong">导出 PDF</button></div>')
 $('#target').textContent=job.company+' · '+job.title
 const call=operation=>deskRequest('tailor',{id:job.id,operation,text:$('#draft').value})
 run(async()=>{$('#draft').value=(await call('read')).text;note('')})
 $('#make').onclick=()=>run(async()=>{
  if($('#draft').value&&!confirm('重新生成会替换编辑区内容，继续吗？'))return note('已取消')
  const x=await call('generate');$('#draft').value=x.text;note(x.issues.length?x.issues.join('；'):'已生成，请核对内容后保存。',!!x.issues.length)
 })
 $('#keep').onclick=()=>run(async()=>{await call('save');note('已保存草稿。')})
 for(const ext of ['md','pdf'])$('#'+ext).onclick=()=>run(async()=>{await call('save');let a=document.createElement('a');a.href='/api/local/draft/resume.'+ext+'?id='+encodeURIComponent(job.id);a.download='resume.'+ext;a.click();note('草稿已保存，已请求下载。')})
}
function DeskSettings(){
 const {channel}=jt()
 if(channel!=='local')return s.jsx('p',{children:'请在电脑本机配置模型与简历。'})
 return s.jsxs(kt,{title:'本机工作区',description:'模型由你选择，所有任务共用一个接口。费用按服务商实际用量结算。',children:[
 s.jsxs('div',{className:'flex flex-wrap gap-2',children:[
 s.jsx(J,{onClick:deskAI,children:'AI 接口'}),s.jsx(J,{variant:'secondary',onClick:deskResume,children:'简历管理'}),s.jsx(J,{variant:'secondary',onClick:deskImport,children:'导入岗位'}),s.jsx(J,{variant:'secondary',onClick:deskActivity,children:'本机活动'}),
 s.jsx('a',{className:'text-sm p-2 underline',href:'/api/local/export',download:'jobs.json',children:'导出岗位'})]})]})
}
