"""Actual extracted cumulative fresh/resume and crash-lock tests. No physical evidence."""
import hashlib,json,os,pathlib as P,platform,queue,re,subprocess as S,sys,tempfile,threading,time,urllib.request as U,zipfile
if not __debug__: raise SystemExit('Assertions required')
sha=lambda b:hashlib.sha256(b).hexdigest()
archive=P.Path(sys.argv[1]).resolve(); OUT=P.Path(sys.argv[2]).resolve()
r={'scope':'Development cumulative extracted owner launcher; not independent acceptance or release','platform':platform.platform(),'node':S.check_output(['node','--version'],text=True).strip(),'archive_sha256':sha(archive.read_bytes()),'checks':{},'sessions':{}}
def save():OUT.write_text(json.dumps(r,indent=2)+'\n',encoding='utf-8')
def ck(n,b):
 r['checks'][n]=bool(b);save();assert b,n
class Server:
 def __init__(self,cmd,kind):
  self.lines=[];self.q=queue.Queue();self.p=S.Popen(list(map(str,cmd)),stdin=S.PIPE,stdout=S.PIPE,stderr=S.STDOUT,text=True,encoding='utf-8')
  def drain():
   for l in self.p.stdout:self.lines.append(l.rstrip());self.q.put(l.strip())
  threading.Thread(target=drain,daemon=True).start()
  try:
   end=time.monotonic()+25
   while time.monotonic()<end:
    try:l=self.q.get(timeout=.2)
    except queue.Empty:
     if self.p.poll() is not None:raise RuntimeError(self.lines)
     continue
    m=re.fullmatch(r'(http://127\.0\.0\.1:\d+/)',l)
    if m:self.url=m.group(1);break
   else:raise RuntimeError(self.lines)
   with U.urlopen(self.url,timeout=8) as x:h=x.read().decode()
   token=re.search(r"const token='([0-9a-f]{48})'" if kind=='integration' else r'const T="([0-9a-f]{48})"',h).group(1)
   self.headers={('X-MHAC-Token' if kind=='integration' else 'X-Desk'):token,'Content-Type':'application/json','Origin':self.url.rstrip('/')}
  except BaseException:self.cleanup();raise
 def call(self,path,data=None,raw=False):
  with U.urlopen(U.Request(self.url+path,headers=self.headers,data=None if data is None else json.dumps(data).encode()),timeout=45) as x:
   b=x.read();return b if raw else json.loads(b)
 def stop(self):
  self.p.stdin.write('stop\n');self.p.stdin.flush()
  return self.p.wait(timeout=20)
 def cleanup(self):
  if self.p.poll() is None:self.p.kill();self.p.wait(timeout=10)
  if not self.p.stdin.closed:self.p.stdin.close()
  self.p.stdout.close()
 def __enter__(self):return self
 def __exit__(self,*a):self.cleanup()
def refused(cmd):
 try:
  p=S.run(list(map(str,cmd)),input='',capture_output=True,text=True,encoding='utf-8',timeout=8)
  return p.returncode,p.stdout+p.stderr
 except S.TimeoutExpired:return None,'unexpected continued process (timeout)'
def audio(s,k,st):
 entries=[(f'audio/{i}',w) for i,w in enumerate(st['recordings'])] if k=='integration' else [(f"audio/{t['n']}/{name}",w) for t in st['trace'] for name,w in t['wavs'].items()]
 out=[]
 for route,w in entries:
  b=s.call(route,raw=True);assert b[:4]==b'RIFF' and sha(b)==w['sha256'] and len(b)==44+2*w['samples'];out.append({'route':route,'sha256':sha(b),'samples':w['samples'],'nonzero':any(b[44:])})
 return out
def snap(d):return {str(p.relative_to(d)):sha(p.read_bytes()) for p in d.rglob('*') if p.is_file()}
assert r['node']=='v22.16.0'
with tempfile.TemporaryDirectory(prefix='mhac cumulative \u6f14\u594f ') as tmp:
 t=P.Path(tmp);pkg=t/'extracted';pkg.mkdir()
 with zipfile.ZipFile(archive) as z:
  ck('archive CRC',z.testzip() is None);z.extractall(pkg)
 before_files=snap(pkg);launcher=pkg/'launch.cjs'
 def command(k,*args):return ['node',launcher,k,*args]
 for k in ['integration','interaction']:
  def check(n,b):ck(k+' '+n,b)
  runs=pkg/'Runs'
  with Server(command(k,'--new'),k) as a:
   root=P.Path(next(x[len('Session: '):] for x in a.lines if x.startswith('Session: ')));lock=P.Path(str(root)+('.live75.lock' if k=='integration' else '.dialogue072.lock'))
   check('fresh session canonical location',root.parent.parent.resolve()==runs.resolve() and lock.is_file());st=a.call('state');check('fresh initial state',not st['initialized'] if k=='integration' else st['trace']==[])
   if k=='integration':a.call('action',{'op':'preset','name':'repair','policy':'dependency'});a.call('action',{'op':'step'})
   else:a.call('action',{'type':'send','op':'observe','id':23,'seq':1,'prev':0,'loss':'clean'})
   before=a.call('state');recs=audio(a,k,before);files=snap(root)
   rc,log=refused(command(k,'--resume',root));check('same launcher resume refused while fresh active',rc not in (0,None) and 'EEXIST' in log and snap(root)==files)
   alias=t/(k+' alias')
   if os.name=='nt':S.run(['cmd','/c','mklink','/J',str(alias),str(root)],check=True,capture_output=True)
   else:alias.symlink_to(root,target_is_directory=True)
   rc,log=refused(command(k,'--resume',alias));check('alias resume refused while active',rc not in (0,None) and 'EEXIST' in log and snap(root)==files)
   check('fresh stop and lock release',a.stop()==0 and not lock.exists())
  with Server(command(k,'--resume',alias),k) as b:
   check('resume exact state and historical PCM',b.call('state')==before and audio(b,k,before)==recs)
   if k=='integration':b.call('action',{'op':'step'})
   else:b.call('action',{'type':'send','op':'apply','id':23,'seq':1,'prev':0,'loss':'clean'})
   after=b.call('state');new=audio(b,k,after);check('continued actual PCM',new[:len(recs)]==recs and len(new)==(2 if k=='integration' else 6) and all(x['nonzero'] for x in new[len(recs):]))
   b.p.stdin.close();check('resume EOF releases ownership',b.p.wait(timeout=20)==0 and not lock.exists())
  with Server(command(k,'--resume',root),k) as c:
   check('cold resume state and complete audio',c.call('state')==after and audio(c,k,after)==new);check('cold explicit stop',c.stop()==0 and not lock.exists())
  with Server(command(k,'--resume',root),k) as d:
   files=snap(root);d.p.kill();d.p.wait(timeout=10)
   check('abrupt termination retains lock',lock.is_file())
   rc,log=refused(command(k,'--resume',alias));check('crash lock refusal preserves state',rc not in (0,None) and 'EEXIST' in log and snap(root)==files)
  rc,log=refused(command(k,'--resume',t/'missing'));check('missing session refused',rc not in (0,None) and not (t/'missing').exists());r['sessions'][k]={'before':recs,'after':new}
  if os.name=='nt':os.rmdir(alias)
  else:alias.unlink()
 target=pkg/'source'/'interaction'/'dialogue-072.cjs';original=target.read_bytes();target.write_bytes(original+b'\n// tampered\n');count=len(list(runs.iterdir()))
 rc,log=refused(command('integration','--new'));ck('cross-lab source corruption refused before new session',rc not in (0,None) and 'Source mismatch' in log and len(list(runs.iterdir()))==count);target.write_bytes(original)
 ck('all original package files unchanged',all(sha((pkg/n).read_bytes())==h for n,h in before_files.items()))
ck('input archive unchanged',sha(archive.read_bytes())==r['archive_sha256']);r['overall']='PASS';save();print(len(r['checks']),'checks PASS')
