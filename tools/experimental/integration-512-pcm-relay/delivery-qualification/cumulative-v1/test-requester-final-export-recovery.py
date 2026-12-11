import hashlib,json,pathlib,subprocess,urllib.request,urllib.error,sys
from contextlib import contextmanager
PLAN=['reserve','data-first','ack-first','reserve','data-first','ack-first','reserve','ack-first','data-first','reserve']
FILES=['requester.json','evaluator.json','session.wav']
sha=lambda b:hashlib.sha256(b).hexdigest()
@contextmanager
def launch(root):
 p=subprocess.Popen(['node',str(root/'launch.cjs'),'requester','--new','delayed','fine','2'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
 try:
  session=base=None
  while not base:
   line=p.stdout.readline()
   if not line:raise RuntimeError(p.stderr.read())
   if line.startswith('Session: '):session=pathlib.Path(line.strip()[9:])
   if line.startswith('http://'):base=line.strip().rstrip('/')
  def req(name,obj=None):
   q=urllib.request.Request(base+'/'+name,data=None if obj is None else json.dumps(obj).encode(),headers={'Origin':base,'Content-Type':'application/json'})
   try:
    with urllib.request.urlopen(q,timeout=60) as r:return r.status,r.read()
   except urllib.error.HTTPError as e:return e.code,e.read()
  yield session,req
  p.stdin.write('stop\n');p.stdin.flush();p.wait(timeout=20);assert p.returncode==0,p.stderr.read()
 finally:
  if p.poll() is None:p.kill();p.wait()
def step(req,i):return req('action',{'slot':i,'choice':PLAN[i]})
def retry(req,i=10):return req('action',{'slot':i,'choice':'retry-export'})
def view(req):return json.loads(req('view')[1])
def baseline(root):
 with launch(root) as (_,req):
  for i in range(10):assert step(req,i)[0]==200
  assert view(req)['status']=='complete'
  data={n:req(n)[1] for n in FILES}
  slots=[req(f'slot/{i}.wav')[1] for i in range(10)]
  assert b''.join(x[44:] for x in slots)==data['session.wav'][44:]
  return data,slots

def scenario(root,corrected,kind,ref,slots):
 with launch(root) as (out,req):
  if corrected:assert retry(req)[0]==409
  for i in range(9):assert step(req,i)[0]==200
  if kind=='partial':
   (out/FILES[0]).write_bytes(ref[FILES[0]]); blocked=out/FILES[2];blocked.write_bytes(b'partial')
  elif kind=='directory':blocked=out/FILES[1];blocked.mkdir()
  elif kind=='symlink':
   target=out/'canary';target.write_bytes(ref[FILES[1]]);blocked=out/FILES[1];blocked.symlink_to(target)
  elif kind=='file':blocked=out/FILES[0];blocked.write_bytes(b'conflict')
  assert step(req,9)[0]==500
  before=view(req);assert before['status']==('export-pending' if corrected else 'failed');assert before['slots']==10
  assert step(req,9)[0]==409
  if corrected:
   assert retry(req,9)[0]==409
   assert retry(req)[0]==500
   assert view(req)==before
   assert [req(f'slot/{i}.wav') for i in range(10)]==[(200,x) for x in slots]
   assert all(req(n)[0]==404 for n in FILES)
   assert req('review',{'slot':3})[0]==409
  # Explicit operator intervention: retain obstruction, not delete it.
  if kind=='directory':assert blocked.is_dir()
  elif kind=='symlink':assert blocked.is_symlink() and target.read_bytes()==ref[FILES[1]]
  else:assert blocked.read_bytes()==(b'partial' if kind=='partial' else b'conflict')
  if kind=='partial':assert (out/FILES[0]).read_bytes()==ref[FILES[0]];stat=(out/FILES[0]).stat()
  blocked.rename(out/'retained-obstruction')
  code=retry(req)[0]
  if corrected:
   assert code==200 and view(req)['status']=='complete'
   assert [req(n) for n in FILES]==[(200,ref[n]) for n in FILES]
   assert [req(f'slot/{i}.wav') for i in range(10)]==[(200,x) for x in slots]
   assert json.loads(req('requester.json')[1])['decisions']==PLAN
   if kind=='partial':assert (out/FILES[0]).stat().st_mtime_ns==stat.st_mtime_ns and (out/FILES[0]).stat().st_ino==stat.st_ino
   assert retry(req)[0]==409
   assert req('review',{'slot':3})[0]==200
  else:assert code==400 and view(req)['status']=='failed'
  return {'status_after_failure':before['status'],'retry_after_resolution':code,'final_status':view(req)['status'],'obstruction_retained':True,'clean_stop':True}
if __name__=='__main__':
 old,new=map(lambda x:pathlib.Path(x).resolve(),sys.argv[1:3]);ref,slots=baseline(old);data,ss=baseline(new);assert data==ref and ss==slots
 cases={}
 for k in ('file','directory','partial','symlink'):
  cases[k]={'original':scenario(old,False,k,ref,slots),'corrected':scenario(new,True,k,ref,slots)}
 print(json.dumps({'node':subprocess.check_output(['node','--version'],text=True).strip(),'normal_exports_identical':True,'hashes':{n:sha(b) for n,b in ref.items()},'cases':cases},indent=2))
