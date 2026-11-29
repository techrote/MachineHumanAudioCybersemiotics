"""Actual existing-session CLI lifecycle and PCM replay, using pinned Windows fixture.
python qualify-resume.py PATH_TO_HOSTED_LAUNCHER_ARTIFACT OUTPUT_JSON
No lock removal or writes to source archives. No browser/physical acceptance.
"""
import hashlib,json,pathlib,platform,queue,re,shutil,signal,subprocess,sys,tempfile,threading,time,urllib.request,zipfile
ROOT=pathlib.Path(__file__).resolve().parent; archive=pathlib.Path(sys.argv[1]); out=pathlib.Path(sys.argv[2]); sha=lambda b:hashlib.sha256(b).hexdigest(); expected='d7aa44050b46e7f439cf931f034928bfb62d26fb44f0e60b7cebda9cb5dd396c'
assert sha(archive.read_bytes())==expected;assert subprocess.check_output(['node','-v'],text=True).strip()=='v22.16.0'
r={'platform':platform.platform(),'node':'v22.16.0','fixture_sha256':expected,'candidate_blob':'90e93ab00d50fbea448d02e23b6d377d3af90008','wrapper_sha256':sha((ROOT/'resume-interaction.cjs').read_bytes()),'checks':{},'scope':'Development lane: actual native CLI and HTTP/PCM; no browser or physical acceptance.'}
def check(n,b):r['checks'][n]=bool(b);assert b,n
def snap(d):return {str(p.relative_to(d)):sha(p.read_bytes()) for p in d.rglob('*') if p.is_file()}
with tempfile.TemporaryDirectory(prefix='mhac resume 演奏 ') as tmp:
 t=pathlib.Path(tmp); session=t/'copied session';session.mkdir(); prefix='Extracted 演奏 preview/Runs/interaction-3uuyq06w/session/'
 with zipfile.ZipFile(archive) as z:
  orig=json.loads(z.read('launcher-witness/interaction-export.json'))
  for n in z.namelist():
   if n.startswith(prefix) and not n.endswith('/'):
    q=session/n[len(prefix):];q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(z.read(n))
 lock=pathlib.Path(str(session)+'.dialogue072.lock'); original=snap(session);script=ROOT/'resume-interaction.cjs';candidate=ROOT/'candidate/dialogue-072.cjs'
 def refuse(args,needle):
  p=subprocess.run(['node',*map(str,args)],capture_output=True,text=True,encoding='utf8',errors='replace',timeout=10);return p.returncode!=0 and needle.lower() in p.stderr.lower()
 check('missing path refuses without creating session',refuse([script,t/'typo'],'ENOENT') and not (t/'typo').exists())
 (t/'empty').mkdir();check('empty folder refuses without initializing',refuse([script,t/'empty'],'ENOENT') and not list((t/'empty').iterdir()))
 def start(direct=False):
  cmd=['node',str(candidate if direct else script),str(session)]+(['0'] if direct else [])
  p=subprocess.Popen(cmd,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf8',errors='replace');q=queue.Queue();lines=[]
  def drain():
   for line in p.stdout:lines.append(line.rstrip());q.put(line.strip())
  threading.Thread(target=drain,daemon=True).start()
  try:
   deadline=time.monotonic()+12;url=None
   while time.monotonic()<deadline:
    if p.poll() is not None:raise RuntimeError(lines)
    try:line=q.get(timeout=.2)
    except queue.Empty:continue
    if re.fullmatch(r'http://127\.0\.0\.1:\d+/',line):url=line;break
   assert url,lines
   with urllib.request.urlopen(url,timeout=8) as response:html=response.read().decode()
   token=re.search(r'const T="([0-9a-f]{48})"',html).group(1);headers={'X-Desk':token,'Content-Type':'application/json','Origin':url.rstrip('/')}
   def call(path,body=None,raw=False):
    with urllib.request.urlopen(urllib.request.Request(url+path,headers=headers,data=None if body is None else json.dumps(body).encode()),timeout=10) as response:
     data=response.read();return data if raw else json.loads(data)
   return p,call,lines
  except BaseException:p.kill();p.wait();raise
 def stop(p,method):
  if method=='line':p.stdin.write('stop\n');p.stdin.flush()
  elif method=='eof':p.stdin.close()
  else:p.send_signal(signal.SIGINT)
  return p.wait(timeout=10)
 def cleanup(p):
  if p.poll() is None:p.kill();p.wait(timeout=5)
 def validate(call,state):
  count=0
  for row in state['trace']:
   for name,m in row['wavs'].items():
    b=call(f"audio/{row['n']}/{name}",raw=True);assert b[:4]==b'RIFF' and sha(b)==m['sha256'] and len(b)==44+2*m['samples'];count+=1
  return count
 p,call,lines=start()
 try:
  check('explicit existing session restored exact Windows export',call('state')==orig)
  check('original three recordings replay',validate(call,orig)==3)
  check('duplicate resume refuses without changing session',refuse([script,session],'EEXIST') and snap(session)==original and lock.exists())
  after=call('action',{'type':'send','op':'apply','id':23,'seq':1,'prev':0,'loss':'clean'})
  check('continued trace applied',after['trace'][-1]['result']=='applied' and len(after['trace'])==len(orig['trace'])+1)
  check('six old/new recordings replay',validate(call,after)==6)
  check('explicit stop returns 0 and releases lock',stop(p,'line')==0 and not lock.exists())
 finally:cleanup(p)
 continued=snap(session)
 p,call,lines=start()
 try:
  check('new launcher process resumes continued trace',call('state')==after and validate(call,after)==6)
  check('EOF returns 0 and releases lock',stop(p,'eof')==0 and not lock.exists())
 finally:cleanup(p)
 if sys.platform!='win32':
  for direct in [False,True]:
   p,call,lines=start(direct)
   try:
    check(('direct' if direct else 'wrapper')+' actual SIGINT exit and lock release',stop(p,'signal')==0 and not lock.exists() and snap(session)==continued)
   finally:cleanup(p)
 else:r['console_ctrl_c']='NOT RUN: explicit stdin stop tested; actual Windows console signal requires separate interactive console witness.'
 p,call,lines=start()
 try:p.kill();p.wait(timeout=5)
 finally:cleanup(p)
 check('forced termination leaves lock and restart refuses',lock.exists() and refuse([script,session],'EEXIST') and snap(session)==continued)
 # No removal even in this test; private temporary tree is discarded after all child processes ended.
 staged=t/'tampered wrapper';shutil.copytree(ROOT,staged,ignore=shutil.ignore_patterns('receipt.json','__pycache__'))
 with (staged/'candidate/relay.cjs').open('ab') as f:f.write(b'\n// corruption control\n')
 check('tampered source refusal before session open',refuse([staged/'resume-interaction.cjs',session],'source mismatch') and snap(session)==continued)
 r['continued_recordings']=6;r['continued_state']=after
check('original archive unchanged',sha(archive.read_bytes())==expected);out.write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r['checks'],indent=2))
