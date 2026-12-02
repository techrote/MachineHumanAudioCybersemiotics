"""Native real HTTP and isolated DOM qualification of changed live guide."""
import hashlib,json,pathlib,re,shutil,subprocess,sys,tempfile,urllib.request,urllib.error
from playwright.sync_api import sync_playwright
P=pathlib.Path
runtime=P(sys.argv[1]); output=P(sys.argv[2]);output.mkdir()
S=lambda op,loss='clean':dict(type='send',op=op,id=23,seq=1,prev=0,loss=loss)
receipt={}
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 for mode in ('request','reply'):
  with tempfile.TemporaryDirectory() as tmp:
   work=P(tmp)/'runtime';shutil.copytree(runtime,work)
   proc=subprocess.Popen(['node',str(work/'cumulative-v2-staging/launch-v2.cjs'),'interaction','--new'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
   try:
    for line in proc.stdout:
     if line.startswith('Session: '):root=P(line.strip()[9:])
     if line.startswith('http://127.0.0.1:'):url=line.strip();break
    else:raise RuntimeError('launch failed')
    html=urllib.request.urlopen(url,timeout=10).read().decode();token=re.search(r'const T="([0-9a-f]{48})"',html)[1];url=url.rstrip('/')
    def req(path,rev=0,action=None):
     h={'X-Desk':token,'X-Desk-Revision':str(rev),'Content-Type':'application/json','Origin':url}
     with urllib.request.urlopen(urllib.request.Request(url+path,data=json.dumps(action).encode() if action is not None else None,headers=h),timeout=20) as r:return r.read()
    actions=[S('observe'),S('apply',mode),S('intent')];results=['observed','unknown: no authenticated reply','allocated' if mode=='request' else 'applied']
    if mode=='request':actions += [S('query'),S('apply'),S('intent')];results += ['unseen','applied','applied']
    actions += [dict(type='commit',id=23),dict(type='ack',id=23),S('release')];results += ['committed','acknowledged','released']
    states=[json.loads(req('/state'))]
    for n,(a,r) in enumerate(zip(actions,results)):
     v=json.loads(req('/action',n,a));assert v['trace'][-1]['result']==r,(mode,n,v['trace'][-1]['result']);states.append(v)
    final=states[-1];assert final['evaluator']['effects']==final['requester']['app']['effects']==1 and final['requester']['releaseConfirmed']==23
    assert json.loads(req('/state'))==final
    dest=output/mode;dest.mkdir();count=0
    for t in final['trace']:
     for k,w in t['wavs'].items():
      b=req(f'/audio/{t["n"]}/{k}');assert hashlib.sha256(b).hexdigest()==w['sha256'];(dest/f'{t["n"]:02d}-{k}.wav').write_bytes(b);count+=1
    (dest/'export.json').write_text(json.dumps(final,indent=2),encoding='utf-8')
    # DOM fixture serves captured states; no ordinary browser navigation or policy bypass.
    fixture='<script>window.states='+json.dumps(states).replace('</','<\\/')+';window.sent=[];window.i=0;window.fault=false;window.fetch=async (url,o={})=>{if(window.fault)return new Response("{}",{status:503});if(url==="/action"){window.sent.push({a:JSON.parse(o.body),rev:o.headers["X-Desk-Revision"]});window.i++;}return new Response(JSON.stringify(window.states[window.i]),{headers:{"Content-Type":"application/json"}});};</script>'
    page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(html.replace('<script>',fixture+'<script>',1));page.wait_for_function("document.getElementById('status').textContent==='Session ready'");page.select_option('#repairMode',mode)
    for n,a in enumerate(actions):
     assert json.loads(page.locator('#guideCommand').inner_text())==a
     page.locator('#guideNext').click();page.wait_for_function(f'window.i==={n+1} && !busy')
    assert page.locator('#guideNext').is_disabled();assert page.evaluate('window.sent')==[{'a':a,'rev':str(n)} for n,a in enumerate(actions)]
    # Simulate missing evidence on the critical prefix; guide must refuse without dispatch.
    n=4 if mode=='request' else 3
    page.evaluate(f"window.i={n};window.states[{n}].requester.knowledge=null")
    page.locator('#refreshDesk').click();page.wait_for_function('!busy');assert page.locator('#guideNext').is_disabled();assert 'Evidence or history differs' in page.locator('#guideExplain').inner_text()
    page.evaluate('window.fault=true');page.locator('#refreshDesk').click();page.wait_for_function('held');assert page.locator('#repairMode').is_disabled() and page.locator('#guideNext').is_disabled();assert not errors,errors;page.close()
    receipt[mode]={'actions':len(actions),'results':results,'remote_effects':1,'local_effects':1,'confirmed_release':23,'wire_samples':sum(t['wireSamples'] for t in final['trace']),'wav_count':count,'export_sha256':hashlib.sha256((dest/'export.json').read_bytes()).hexdigest()}
   finally:
    if proc.poll() is None:proc.stdin.write('stop\n');proc.stdin.flush();proc.communicate(timeout=20)
    assert proc.returncode==0
   assert not P(str(root)+'.dialogue072.lock').exists()
 receipt['browser']=browser.version;browser.close()
print(json.dumps(receipt,indent=2))
