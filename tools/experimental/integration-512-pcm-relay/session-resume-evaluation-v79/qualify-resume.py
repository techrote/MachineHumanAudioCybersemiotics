'''Native development witness, not independent/release acceptance. Run with original hosted launcher artifact and output receipt path.'''
import hashlib,json,pathlib,platform,queue,re,shutil,subprocess,sys,tempfile,threading,time,urllib.request,zipfile,os
R=pathlib.Path(__file__).resolve().parent; a=pathlib.Path(sys.argv[1]); out=pathlib.Path(sys.argv[2]); sha=lambda b:hashlib.sha256(b).hexdigest(); ah='d7aa44050b46e7f439cf931f034928bfb62d26fb44f0e60b7cebda9cb5dd396c'; assert sha(a.read_bytes())==ah
r={'platform':platform.platform(),'node':subprocess.check_output(['node','-v'],text=True).strip(),'fixture_sha256':ah,'wrapper_sha256':sha((R/'resume-integration.cjs').read_bytes()),'checks':{},'scope':'Native development qualification on disposable Windows-origin session copy; no browser, physical or independent acceptance.'}; assert r['node']=='v22.16.0'
def check(n,b):r['checks'][n]=bool(b);assert b,n
def norm(s):
 s=json.loads(json.dumps(s))
 for w in s.get('recordings',[]):w['relative']=w['relative'].replace('\\','/')
 return s
def snapshot(d):return {str(p.relative_to(d)):sha(p.read_bytes()) for p in d.rglob('*') if p.is_file()}
def start(args):
 p=subprocess.Popen(['node',*map(str,args)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf8',errors='replace');q=queue.Queue();lines=[]
 def drain():
  for line in p.stdout:lines.append(line.rstrip());q.put(line.strip())
 threading.Thread(target=drain,daemon=True).start()
 try:
  deadline=time.monotonic()+15;url=None
  while time.monotonic()<deadline:
   if p.poll() is not None:raise RuntimeError(lines)
   try:line=q.get(timeout=.2)
   except queue.Empty:continue
   if re.fullmatch(r'http://127\.0\.0\.1:\d+/',line):url=line;break
  assert url,lines
  with urllib.request.urlopen(url,timeout=10) as response:html=response.read().decode()
  token=re.search(r"const token='([0-9a-f]{48})'",html).group(1);headers={'X-MHAC-Token':token,'Content-Type':'application/json','Origin':url.rstrip('/')}
  def call(path,body=None,raw=False):
   with urllib.request.urlopen(urllib.request.Request(url+path,headers=headers,data=None if body is None else json.dumps(body).encode()),timeout=30) as response:
    data=response.read();return data if raw else json.loads(data)
  return p,call
 except BaseException:p.kill();p.wait();raise
def cleanup(p):
 if p.poll() is None:p.kill();p.wait(timeout=5)
def stop(p,mode='line'):
 if mode=='line':p.stdin.write('stop\n');p.stdin.flush()
 elif mode=='eof':p.stdin.close()
 else:p.terminate()
 return p.wait(timeout=10)
def refuse(args,needle):
 p=subprocess.run(['node',*map(str,args)],capture_output=True,text=True,encoding='utf8',errors='replace',timeout=20);return p.returncode!=0 and needle.lower() in p.stderr.lower()
def validate(call,state):
 for i,w in enumerate(state['recordings']):
  b=call('audio/'+str(i),raw=True);assert b[:4]==b'RIFF' and sha(b)==w['sha256'] and len(b)==44+2*w['samples']
 return len(state['recordings'])
with tempfile.TemporaryDirectory(prefix='mhac v79 resume 演奏 ') as tmp:
 t=pathlib.Path(tmp);session=t/'copied session';session.mkdir();prefix='Extracted 演奏 preview/Runs/integration-qp6ih_32/session/'
 with zipfile.ZipFile(a) as z:
  orig=json.loads(z.read('launcher-witness/integration-export.json'))
  for n in z.namelist():
   if n.startswith(prefix) and not n.endswith('/'):
    p=session/n[len(prefix):];p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(n))
  check('archived lock exists but not copied into new private session',prefix[:-1]+'.live75.lock' in z.namelist() and not pathlib.Path(str(session)+'.live75.lock').exists())
 alias=t/'session alias'
 if sys.platform=='win32':subprocess.run(['cmd','/c','mklink','/J',str(alias),str(session)],check=True,capture_output=True)
 else:alias.symlink_to(session,target_is_directory=True)
 lock=pathlib.Path(str(session)+'.live75.lock'); aliaslock=pathlib.Path(str(alias)+'.live75.lock'); script=R/'resume-integration.cjs'
 baseline=t/'baseline';shutil.copytree(R/'candidate',baseline);subprocess.run(['node',str(baseline/'build-live-v78.cjs')],check=True,capture_output=True,timeout=30)
 # Adverse baseline: two live servers, read-only witness. Do not dispatch against competing owners.
 assert sha((baseline/'live-v78.cjs').read_bytes())=='1a7445bfc2b35ff8d9dda2c02f38efd4ae9851ea02ce3f96c42f9bac1b9959aa'
 # Same exact create() API as CLI, with portable explicit shutdown instead of platform signals.
 driver=baseline/'baseline-driver.cjs';driver.write_text("const s=require('./live-v78.cjs').create(process.argv[2],0);s.once('listening',()=>console.log('http://127.0.0.1:'+s.address().port+'/'));process.stdin.once('data',()=>{process.stdin.destroy();s.close(()=>{});});process.stdin.resume();\n",encoding='utf8')
 p,c=start([driver,session]);q=None
 try:
  q,d=start([driver,alias]);check('baseline alias bypass reproduces two owners',lock.exists() and aliaslock.exists() and norm(c('state'))==norm(d('state'))==norm(orig));r['baseline_scope']='Two servers acquired distinct sibling locks on the same real directory; no concurrent writes attempted.'
 finally:
  for x in [q,p]:
   if x is not None:
    assert stop(x)==0;cleanup(x)
 check('baseline graceful locks released',not lock.exists() and not aliaslock.exists())
 check('missing path refuses',refuse([script,t/'typo'],'ENOENT') and not (t/'typo').exists());(t/'empty').mkdir();check('empty path refuses',refuse([script,t/'empty'],'ENOENT') and not list((t/'empty').iterdir()))
 p,c=start([script,session]);
 try:
  before=c('state');check('restored exact Windows export',norm(before)==norm(orig));check('original recording replay',validate(c,before)==1);snap=snapshot(session)
  check('duplicate canonical path refuses',refuse([script,session],'EEXIST') and snapshot(session)==snap and lock.exists());check('duplicate alias refuses',refuse([script,alias],'EEXIST') and snapshot(session)==snap and not aliaslock.exists())
  after=c('action',{'op':'step'})['state'];check('real continuation adds recording',len(after['recordings'])==2 and after['recordings'][0]==before['recordings'][0]);check('new PCM matches prior separate Windows repair bytes',after['recordings'][1]['sha256']=='16ae532b53341af28536dde749857419589286c5575dd5107edc7ee62548f3cd');check('both PCM replay',validate(c,after)==2);check('explicit stop releases lock',stop(p)==0 and not lock.exists())
 finally:cleanup(p)
 p,c=start([script,alias]);
 try:check('fresh alias process restores continued state',c('state')==after and validate(c,after)==2);check('EOF releases canonical lock',stop(p,'eof')==0 and not lock.exists() and not aliaslock.exists())
 finally:cleanup(p)
 p,c=start([script,session]);
 try:p.kill();p.wait(timeout=5)
 finally:cleanup(p)
 check('abrupt kill retains canonical lock and alias refuses',lock.exists() and refuse([script,alias],'EEXIST') and not aliaslock.exists())
 # No live or stale lock is deleted by the launcher. Temp tree is disposable after all processes have ended.
 modified=t/'tampered';shutil.copytree(R,modified,ignore=shutil.ignore_patterns('receipt.json','__pycache__'));(modified/'candidate/relay.cjs').write_bytes((modified/'candidate/relay.cjs').read_bytes()+b'\n// tamper\n');check('source mismatch refuses before session access',refuse([modified/'resume-integration.cjs',session],'source mismatch'))
 r['continued_state']=after
check('original archive unchanged',sha(a.read_bytes())==ah);out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r['checks'],indent=2))
