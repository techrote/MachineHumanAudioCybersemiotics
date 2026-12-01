"""Native runtime fault gate: restart token, recording damage, crash lock. Refs #512/#456.
Only disposable copies; deliberately killed process and corrupted PCM are synthetic fault fixtures.
"""
import argparse, hashlib, json, os, platform, queue, re, shutil, subprocess, tempfile, threading, urllib.request, urllib.error
from pathlib import Path
P=argparse.ArgumentParser();P.add_argument('--runtime',type=Path,required=True);P.add_argument('--node',default='node');P.add_argument('--receipt',type=Path,required=True);args=P.parse_args()
checks=[]
def check(name,condition):
    if not condition:raise AssertionError(name)
    checks.append(name)
def sha(b):return hashlib.sha256(b).hexdigest()
def snap(root):return {p.relative_to(root).as_posix():sha(p.read_bytes()) for p in root.rglob('*') if p.is_file()}
class Desk:
    def __init__(self,work,kind,root=None):
        self.kind=kind;tmp=work/'private-node-temp';tmp.mkdir(exist_ok=True);self.env={**os.environ,'TMPDIR':str(tmp),'TEMP':str(tmp),'TMP':str(tmp)};self.cmd=[args.node,str(work/'cumulative-v2-staging/launch-v2.cjs'),kind]+(['--resume',str(root)] if root else ['--new']);self.proc=subprocess.Popen(self.cmd,env=self.env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf8');q=queue.Queue();lines=[]
        def drain():
            for line in self.proc.stdout:lines.append(line.strip());q.put(line.strip())
        threading.Thread(target=drain,daemon=True).start();self.root=self.url=None
        try:
            for _ in range(30):
                try:line=q.get(timeout=1)
                except queue.Empty:
                    if self.proc.poll() is not None:raise RuntimeError(lines)
                    continue
                if line.startswith('Session: '):self.root=Path(line[9:])
                if re.fullmatch(r'http://127\.0\.0\.1:\d+/',line):self.url=line.rstrip('/');break
            if not self.root or not self.url:raise RuntimeError(lines)
            html=urllib.request.urlopen(self.url,timeout=10).read().decode();self.token=re.search(r"const token='([0-9a-f]{48})'" if kind=='integration' else r'const T="([0-9a-f]{48})"',html)[1]
            self.lock=Path(str(self.root)+('.live75.lock' if kind=='integration' else '.dialogue072.lock'));self.rev=None
        except BaseException:self.stop(crash=True);raise
    def raw(self,path='/state',action=None,token=None,rev=None):
        h={('X-MHAC-Token' if self.kind=='integration' else 'X-Desk'):self.token if token is None else token,'Content-Type':'application/json','Origin':self.url}
        if rev is not None:h['X-MHAC-Revision' if self.kind=='integration' else 'X-Desk-Revision']=str(rev)
        req=urllib.request.Request(self.url+path,data=json.dumps(action).encode() if action is not None else None,headers=h)
        try:r=urllib.request.urlopen(req,timeout=30)
        except urllib.error.HTTPError as e:r=e
        with r:return r.status,r.read(),r.headers.get('X-MHAC-Revision')
    def state(self):
        status,b,r=self.raw();check(self.kind+' state HTTP 200',status==200);s=json.loads(b);self.rev=r if self.kind=='integration' else len(s['trace']);return s
    def step(self,a):
        self.state();status,b,_=self.raw('/action',a,rev=self.rev);check(self.kind+' accepted '+str(a),status==200);return json.loads(b)
    def stop(self,crash=False):
        if self.proc.poll() is None:
            if crash:self.proc.kill()
            else:self.proc.stdin.write('stop\n');self.proc.stdin.flush()
            try:self.proc.wait(timeout=20)
            except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait();raise
        self.proc.stdin.close();self.proc.stdout.close()
        if not crash:check(self.kind+' graceful exit',self.proc.returncode==0);check(self.kind+' lock released',not self.lock.exists())
result='FAIL';failure=None;details=[]
try:
    with tempfile.TemporaryDirectory(prefix='mhac fault v2 ') as d:
        work=Path(d);shutil.copytree(args.runtime/'cumulative-v1',work/'cumulative-v1');target=work/'cumulative-v2-staging';target.mkdir()
        for n in ('launch-v2.cjs','integration-revision-fence.cjs','dialogue-072-revision-fence.cjs'):shutil.copy2(args.runtime/'cumulative-v2-staging'/n,target/n)
        source=snap(work/'cumulative-v1')
        for kind in ('integration','interaction'):
            desk=Desk(work,kind)
            try:
                if kind=='integration':
                    desk.step({'op':'preset','name':'repair','policy':'dependency'});desk.step({'op':'step'});action={'op':'step'};route='/audio/0'
                else:
                    desk.step({'type':'send','op':'observe','id':23,'seq':1,'prev':0,'loss':'clean'});action={'type':'send','op':'intent','id':23,'seq':1,'prev':0,'loss':'clean'};route='/audio/1/tx'
                old=desk.state();root=desk.root;token=desk.token;rev=desk.rev;before=snap(root)
                status,pcm,_=desk.raw(route);check(kind+' intact recording',status==200 and pcm[:4]==b'RIFF')
                wav=root/(old['recordings'][0]['relative'] if kind=='integration' else '01-tx.wav');check(kind+' exact routed recording found on disk',wav.is_file() and sha(wav.read_bytes())==sha(pcm))
                corrupt=bytearray(pcm);corrupt[-1]^=1;wav.write_bytes(corrupt)
                damaged=snap(root);status,b,_=desk.raw(route);check(kind+' damaged recording refused',status==400 and (b'integrity mismatch' in b.lower() or b'hash mismatch' in b.lower()));check(kind+' failed read has no side effects',snap(root)==damaged)
                wav.write_bytes(pcm);check(kind+' restoration byte exact',snap(root)==before);check(kind+' restored recording available',desk.raw(route)[:2]==(200,pcm))
            finally:desk.stop()
            desk=Desk(work,kind,root)
            try:
                check(kind+' cold resume state exact',desk.state()==old);check(kind+' token renewed',desk.token!=token);check(kind+' old token rejected on GET',desk.raw(token=token)[0]==403);check(kind+' old token rejected on POST even with current revision',desk.raw('/action',action,token=token,rev=desk.rev)[0]==403);check(kind+' rejected stale credential has no file effects',snap(root)==before);desk.step(action);check(kind+' current token performs explicit action',snap(root)!=before);post=snap(root)
            finally:desk.stop(crash=True)
            check(kind+' abrupt termination leaves lock',desk.lock.exists());refused=subprocess.run(desk.cmd,env=desk.env,capture_output=True,text=True,timeout=20);check(kind+' crash-lock resume refused',refused.returncode==1 and 'EEXIST' in refused.stderr);check(kind+' locked crash evidence not mutated',snap(root)==post);check(kind+' lock not silently removed',desk.lock.exists());details.append({'kind':kind,'pcm_sha256':sha(pcm),'crash_exit':desk.proc.returncode,'resume_exit':refused.returncode,'resume_error':next(line for line in refused.stderr.splitlines() if 'EEXIST' in line)})
        check('all pinned source files unchanged',snap(work/'cumulative-v1')==source)
    result='PASS'
except Exception as e:failure=f'{type(e).__name__}: {e}'
receipt={'result':result,'checks':checks,'count':len(checks),'details':details,'failure':failure,'platform':platform.platform(),'node':subprocess.check_output([args.node,'--version'],text=True).strip(),'script_sha256':sha(Path(__file__).read_bytes()),'scope':'author-side native HTTP/file/process faults, not Windows/browser/physical/human qualification'}
args.receipt.write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf8');print(json.dumps(receipt,indent=2));raise SystemExit(0 if result=='PASS' else 1)
