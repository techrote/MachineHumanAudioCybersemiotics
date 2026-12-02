"""Author qualification: real native HTTP and isolated DOM, not Windows or physical audio."""
import hashlib,json,pathlib,re,shutil,subprocess,sys,tempfile,urllib.request
from playwright.sync_api import sync_playwright
P=pathlib.Path
runtime=P(sys.argv[1]);output=P(sys.argv[2]);output.mkdir()
S=lambda op,loss='clean':dict(type='send',op=op,id=23,seq=1,prev=0,loss=loss)
receipt={}
with sync_playwright() as pw:
 browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox'])
 for mode in ('clean','request','reply','extended'):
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
    actions=[S('observe'),S('apply','clean' if mode=='extended' else mode),S('intent')];results=['observed','applied' if mode in ('clean','extended') else 'unknown: no authenticated reply','allocated' if mode=='request' else 'applied']
    if mode=='request':actions += [S('query'),S('apply'),S('intent')];results += ['unseen','applied','applied']
    actions += [dict(type='commit',id=23),dict(type='ack',id=23),S('release')];results += ['committed','acknowledged','released']
    if mode=='extended':
     actions += [dict(S('skip'),id=24),dict(S('skip'),id=25)];results += ['skipped','skipped']
    plan={'schema':'mhac-dialogue-plan-1','steps':[{'action':a,'expect':r} for a,r in zip(actions,results)]}
    states=[json.loads(req('/state'))]
    for n,(a,r) in enumerate(zip(actions,results)):
     v=json.loads(req('/action',n,a));assert v['trace'][-1]['result']==r;states.append(v)
    final=states[-1];assert final['evaluator']['effects']==final['requester']['app']['effects']==1 and final['requester']['releaseConfirmed']==23
    dest=output/mode;dest.mkdir();count=0
    for t in final['trace']:
     for k,w in t['wavs'].items():
      b=req(f'/audio/{t["n"]}/{k}');assert hashlib.sha256(b).hexdigest()==w['sha256'];(dest/f'{t["n"]:02d}-{k}.wav').write_bytes(b);count+=1
    (dest/'export.json').write_text(json.dumps(final,indent=2),encoding='utf-8');(dest/'plan.json').write_text(json.dumps(plan,indent=2),encoding='utf-8')
    fixture='<script>window.states='+json.dumps(states).replace('</','<\\/')+';window.sent=[];window.i=0;window.fault=false;window.fetch=async (url,o={})=>{if(window.fault)return new Response("{}",{status:503});if(url==="/action"){window.sent.push({a:JSON.parse(o.body),rev:o.headers["X-Desk-Revision"]});window.i++;}return new Response(JSON.stringify(window.states[window.i]),{headers:{"Content-Type":"application/json"}});};</script>'
    page=browser.new_page(accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(html.replace('<script>',fixture+'<script>',1));page.wait_for_function("document.getElementById('status').textContent==='Session ready'");page.locator('summary').filter(has_text='Compose a custom scenario').click()
    page.locator('#composerText').fill(json.dumps(plan));page.locator('#composerArm').click();assert page.locator('#repairMode').input_value()=='custom'
    with page.expect_download() as dl:page.locator('#composerSave').click()
    assert json.loads(P(dl.value.path()).read_text())==plan
    for n,a in enumerate(actions):
     assert json.loads(page.locator('#guideCommand').inner_text())==a
     page.locator('#guideNext').click();page.wait_for_function(f'window.i==={n+1} && !busy')
    assert page.locator('#guideNext').is_disabled();assert page.evaluate('window.sent')==[{'a':a,'rev':str(n)} for n,a in enumerate(actions)]
    # Editing disarms, malformed and divergent plans cannot enable execution.
    page.locator('#composerText').fill('{}');page.locator('#composerArm').click();assert page.locator('#guideNext').is_disabled()
    page.evaluate('window.i=2');page.locator('#refreshDesk').click();page.wait_for_function('!busy')
    bad=json.loads(json.dumps(plan));bad['steps'][0]['expect']='wrong';page.locator('#composerText').fill(json.dumps(bad));page.locator('#composerArm').click();assert page.locator('#guideNext').is_disabled()
    if mode in ('request','reply'):
     # Plan with the correct prefix but an immediate repeat APPLY must be refused.
     retry={'schema':plan['schema'],'steps':plan['steps'][:2]+[{'action':S('apply'),'expect':'applied'}]}
     page.locator('#composerText').fill(json.dumps(retry));page.locator('#composerArm').click();assert page.locator('#guideNext').is_disabled();assert 'Repeat APPLY requires' in page.locator('#composerNote').inner_text()
    page.evaluate('window.fault=true');page.locator('#refreshDesk').click();page.wait_for_function('held');assert page.locator('#composerText').is_disabled() and page.locator('#composerArm').is_disabled() and page.locator('#composerSave').is_disabled();assert not errors,errors;page.close()
    receipt[mode]={'actions':len(actions),'remote_effects':1,'local_effects':1,'confirmed_release':23,'wire_samples':sum(t['wireSamples'] for t in final['trace']),'wav_count':count,'export_sha256':hashlib.sha256((dest/'export.json').read_bytes()).hexdigest()}
   finally:
    if proc.poll() is None:proc.stdin.write('stop\n');proc.stdin.flush();proc.communicate(timeout=20)
    assert proc.returncode==0
   assert not P(str(root)+'.dialogue072.lock').exists()
 receipt['browser']=browser.version;browser.close()
print(json.dumps(receipt,indent=2))
