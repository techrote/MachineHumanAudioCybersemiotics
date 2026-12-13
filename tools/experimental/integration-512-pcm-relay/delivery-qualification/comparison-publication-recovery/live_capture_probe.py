#!/usr/bin/env python3
"""Real cumulative Integration launcher capture/compare failure and recovery.
Inputs: extracted historical 071A root, local composed root, fresh output dir.
Both roots must have exactly authenticated Integration/Interaction pin sets.
No browser or physical disk fault claim; no shared repository write.
"""
import hashlib,json,os,pathlib,re,subprocess,sys,time,urllib.request
P=pathlib.Path
base,candidate,out=(P(x).resolve() for x in sys.argv[1:4]);out.mkdir()
sha=lambda b:hashlib.sha256(b).hexdigest()
blob=lambda b:hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
for root in (base,candidate):
 pins=json.loads((root/'pins.json').read_bytes());assert len(pins)==63
 for n,h in pins.items():assert blob((root/n).read_bytes())==h,n
assert blob((base/'source/integration/compare-v79.cjs').read_bytes())=='219372752fe11f0968f0adfb75618b489e2104ff'
assert blob((candidate/'source/integration/compare-v79.cjs').read_bytes())=='c779b728e311072d12544e35e67b5cf4a5db3753'
def files(root):return {p.relative_to(root).as_posix():sha(p.read_bytes()) for p in root.rglob('*') if p.is_file()}
class Live:
 def __init__(self,root,label,resume=None):
  self.log=out/(label+'.log');self.f=self.log.open('wb');self.p=subprocess.Popen(['node',str(root/'launch.cjs'),'integration',*(['--resume',str(resume)] if resume else ['--new'])],stdin=subprocess.PIPE,stdout=self.f,stderr=subprocess.STDOUT)
  try:
   for _ in range(200):
    s=self.log.read_text();m=re.search(r'http://127\.0\.0\.1:\d+/',s);n=re.search(r'Session: ([^\r\n]+)',s)
    if m and n:self.url=m.group();self.root=P(n.group(1));break
    assert self.p.poll() is None,s;time.sleep(.05)
   else:raise RuntimeError('startup timeout')
   self.token=re.search(r"const token='([a-f0-9]{48})'",self.req('').decode()).group(1)
  except BaseException:self.close(force=True);raise
 def req(self,route,body=None):
  headers={'Origin':self.url.rstrip('/'),'Content-Type':'application/json'}
  if hasattr(self,'token'):headers['X-MHAC-Token']=self.token
  req=urllib.request.Request(self.url+route,data=json.dumps(body).encode() if body is not None else None,headers=headers)
  with urllib.request.urlopen(req,timeout=10) as f:return f.read()
 def preset(self,policy):
  self.req('action',{'op':'preset','name':'arbitration','policy':policy});self.req('action',{'op':'step'});self.req('action',{'op':'step'})
 def close(self,force=False):
  try:
   if self.p.poll() is None:
    if force:self.p.kill()
    else:self.p.stdin.write(b'stop\n');self.p.stdin.flush()
    self.p.wait(timeout=8)
   if not force:
    assert self.p.returncode==0,self.log.read_text();assert not P(str(self.root)+'.live75.lock').exists()
  finally:
   if self.p.poll() is None:self.p.kill();self.p.wait()
   self.p.stdin.close();self.f.close()
def command(root,label,args,fail=None):
 env=os.environ.copy();env.pop('MHAC_FAIL_LEAF',None)
 cmd=['node']
 if fail:cmd+=['--require',str(P(__file__).with_name('capture_fault.cjs'))];env['MHAC_FAIL_LEAF']=fail
 cmd+=[str(root/'source/integration/compare-v79.cjs'),*map(str,args)]
 r=subprocess.run(cmd,capture_output=True,env=env,timeout=20)
 (out/(label+'.stdout')).write_bytes(r.stdout);(out/(label+'.stderr')).write_bytes(r.stderr)
 if fail:assert r.returncode!=0 and b'MHAC injected partial write ENOSPC' in r.stderr,(label,r.returncode,r.stderr)
 else:assert r.returncode==0,(label,r.stderr)
 return r
rows=[]
# Both policies run real pinned application, not synthetic HTTP fixtures.
for policy in ('fifo','dependency'):
 s=Live(candidate,policy)
 try:
  s.preset(policy);state=s.req('state');before=files(s.root);saved=s.root
  ref=out/(policy+'-clean');command(candidate,policy+'-clean',['capture',s.url,ref]);assert len(files(ref))==3
  if policy=='fifo':
   for leaf in ('session.json','0-forward.wav','1-forward.wav'):
    old=out/('old-'+leaf);new=out/('new-'+leaf)
    command(base,'old-'+leaf,['capture',s.url,old],leaf)
    assert old.is_dir() and (old/leaf).stat().st_size==128
    refused=subprocess.run(['node',str(base/'source/integration/compare-v79.cjs'),'capture',s.url,str(old)],capture_output=True,timeout=20);assert refused.returncode!=0 and b'fresh output' in refused.stderr
    command(candidate,'new-'+leaf,['capture',s.url,new],leaf)
    assert not new.exists() and not list(out.glob('.mhac-comparison-*'))
    command(candidate,'retry-'+leaf,['capture',s.url,new]);assert files(new)==files(ref)
    assert s.req('state')==state and files(s.root)==before
    rows.append({'case':'live capture '+leaf,'baseline':'partial canonical output; retry refused','candidate':'retry identical; live state unchanged'})
  assert s.req('state')==state and files(s.root)==before
 finally:s.close()
 s=Live(candidate,policy+'-resume',saved)
 try:
  assert s.req('state')==state and files(s.root)==before
  dest=out/(policy+'-resumed');command(candidate,policy+'-resumed',['capture',s.url,dest]);assert files(dest)==files(ref)
  rows.append({'case':policy+' fresh process resume and capture','candidate':'byte-identical'})
 finally:s.close()
left,right=out/'fifo-clean',out/'dependency-clean';ref=out/'comparison-clean'
command(candidate,'comparison-clean',['compare',left,right,ref]); expected=files(ref)
result=json.loads((ref/'comparison.json').read_bytes());assert result['match']=='arbitration-offers-and-jobs';assert [result['left']['ordered'],result['right']['ordered'],result['left']['events'],result['right']['events']]==[2,1,0,1]
for leaf in ('comparison.json','comparison.html'):
 old=out/('old-'+leaf);new=out/('new-'+leaf)
 command(base,'old-'+leaf,['compare',left,right,old],leaf);assert old.is_dir() and (old/leaf).stat().st_size==128
 refused=subprocess.run(['node',str(base/'source/integration/compare-v79.cjs'),'compare',str(left),str(right),str(old)],capture_output=True,timeout=20);assert refused.returncode!=0 and b'fresh output' in refused.stderr
 command(candidate,'new-'+leaf,['compare',left,right,new],leaf);assert not new.exists() and not list(out.glob('.mhac-comparison-*'))
 command(candidate,'retry-'+leaf,['compare',left,right,new]);assert files(new)==expected
 rows.append({'case':'real session comparison '+leaf,'baseline':'partial canonical output; retry refused','candidate':'retry identical'})
# Compare resumed pair, not just a copy of the original captures.
dest=out/'comparison-resumed';command(candidate,'comparison-resumed',['compare',out/'fifo-resumed',out/'dependency-resumed',dest]);assert files(dest)==expected
rows.append({'case':'comparison of both fresh-process resumed captures','candidate':'byte-identical'})
receipt={'node':subprocess.check_output(['node','--version'],text=True).strip(),'rows':rows,'candidate_blobs':{n:blob((candidate/n).read_bytes()) for n in ('pins.json','launch.cjs','source/integration/compare-v79.cjs','source/interaction/dialogue-072.cjs')},'comparison_sha256':expected,'capture_sha256':{p:files(out/(p+'-clean')) for p in ('fifo','dependency')},'scope':'actual Linux ordinary Node HTTP launchers, synthetic sessions, injected synchronous partial write; no browser, Windows, VST3, physical fault or independent qualification'}
(out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt,indent=2))
