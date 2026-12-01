"""Refs #512/#456. Retain and verify ended synthetic v2 sessions; no promotion."""
import argparse, hashlib, json, os, platform, queue, re, shutil, subprocess, tempfile, threading, urllib.request, urllib.error, wave
from pathlib import Path

HEAD='1f73ae3066cc1312630358f269fd1187a2ddcd55'
RUNTIME_MANIFEST='b3d90bdc3b1febca2ad600fdc3a8485ebe0bf56ed351e69874418fee04920f13'
RUNTIME='8d61437582eb3fdde50db288e33203565e56b828d7b382b0ce25cc64c1c818c1'
KINDS=('integration','interaction')

def need(ok,message):
    if not ok: raise ValueError(message)
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def dump(p,obj):
    with p.open('x',encoding='utf8') as f: json.dump(obj,f,indent=2);f.write('\n')
def load(p): return json.loads(p.read_text(encoding='utf8'))
def inventory(root):
    result={}
    for p in sorted(root.rglob('*')):
        need(not p.is_symlink() and not getattr(p,'is_junction',lambda:False)(), 'linked evidence path')
        if p.is_file(): result[p.relative_to(root).as_posix()]=sha(p)
        else: need(p.is_dir(),'unsupported evidence path')
    return result

def lock(root,kind): return Path(str(root)+('.live75.lock' if kind=='integration' else '.dialogue072.lock'))
def recordings(state,kind):
    if kind=='integration': pairs=[(w['relative'].replace('\\','/'),w) for w in state['recordings']]
    else: pairs=[(f"{t['n']:02d}-{n}.wav",w) for t in state['trace'] for n,w in t['wavs'].items()]
    result={}
    for name,w in pairs:
        need(re.fullmatch(r'(?:job-\d+-attempt-\d+/\d+-(?:forward|return)\.wav|\d+-(?:tx|rx|cue)\.wav)',name) is not None,'unexpected recording path: '+name)
        need(name not in result,'duplicate recording path');result[name]=w
    return result

def check_wavs(root,state,kind):
    expected=recordings(state,kind);actual={n:h for n,h in inventory(root).items() if n.endswith('.wav')}
    need(expected.keys()==actual.keys(),'WAV inventory mismatch')
    for n,w in expected.items():
        p=root/n;need(actual[n]==w['sha256'],'WAV hash mismatch: '+n)
        with wave.open(str(p),'rb') as f:
            need((f.getnchannels(),f.getsampwidth(),f.getframerate(),f.getnframes())==(1,2,16000,w['samples']),'WAV format mismatch: '+n)
            need(len(f.readframes(w['samples']+1))==2*w['samples'],'WAV PCM length mismatch: '+n)
        need(p.stat().st_size==44+2*w['samples'],'WAV size mismatch: '+n)
    return len(expected)

def retain(kind,root,final,conflict,dest,origin,source_sha):
    need(kind in KINDS and origin in ('native-http','ordinary-browser'),'unsupported capture')
    need(not lock(root,kind).exists(),'session still locked')
    before=inventory(root);need(bool(before),'empty session')
    state=load(final);need(state!=load(conflict),'final state unchanged since conflict')
    count=check_wavs(root,state,kind);need(count>0,'empty recordings')
    dest.mkdir(parents=True,exist_ok=False)
    shutil.copytree(root,dest/'session');shutil.copy2(final,dest/'final.json');shutil.copy2(conflict,dest/'conflict.json')
    need(inventory(root)==before==inventory(dest/'session'),'capture changed during copy')
    manifest={'kind':kind,'origin':origin,'platform':platform.platform(),'staging_parent':HEAD,'runtime_archive_sha256':RUNTIME,'capture_script_sha256':source_sha,'collector_sha256':sha(Path(__file__)),'recordings':count,'files':inventory(dest),'scope':'synthetic author evidence; not independent, physical or human acceptance'}
    dump(dest/'manifest.json',manifest);return manifest

def verify(dest):
    m=load(dest/'manifest.json');need(m['kind'] in KINDS and m['origin'] in ('native-http','ordinary-browser'),'invalid manifest identity');need(m['staging_parent']==HEAD and m['runtime_archive_sha256']==RUNTIME,'wrong runtime pin')
    need(re.fullmatch(r'[0-9a-f]{64}',m['capture_script_sha256']) and re.fullmatch(r'[0-9a-f]{64}',m['collector_sha256']),'malformed source identity')
    actual=inventory(dest);actual.pop('manifest.json');need(actual==m['files'],'retained file inventory mismatch')
    need(not lock(dest/'session',m['kind']).exists(),'retained lock present')
    state=load(dest/'final.json');need(state!=load(dest/'conflict.json'),'no deliberate post-conflict progress')
    count=check_wavs(dest/'session',state,m['kind']);need(count==m['recordings'] and count>0,'recording count mismatch')
    return m

class Desk:
    def __init__(self,work,kind,node='node',root=None):
        self.kind=kind;self.proc=subprocess.Popen([node,str(work/'cumulative-v2-staging/launch-v2.cjs'),kind]+(['--resume',str(root)] if root else ['--new']),stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf8');self.root=None;self.url=None;q=queue.Queue();lines=[]
        def drain():
            for line in self.proc.stdout: lines.append(line.strip());q.put(line.strip())
        threading.Thread(target=drain,daemon=True).start()
        try:
            for _ in range(30):
                try: line=q.get(timeout=1)
                except queue.Empty:
                    if self.proc.poll() is not None: break
                    continue
                if line.startswith('Session: '): self.root=Path(line[9:])
                if re.fullmatch(r'http://127\.0\.0\.1:\d+/',line): self.url=line.rstrip('/');break
            need(self.root and self.url,'launch failed: '+str(lines))
            html=urllib.request.urlopen(self.url,timeout=10).read().decode();self.token=re.search(r"const token='([0-9a-f]{48})'" if kind=='integration' else r'const T="([0-9a-f]{48})"',html)[1];self.rev=None
        except BaseException:
            self.proc.kill();self.proc.wait();self.proc.stdin.close();self.proc.stdout.close();raise
    def raw(self,action=None,rev=None):
        h={('X-MHAC-Token' if self.kind=='integration' else 'X-Desk'):self.token,'Content-Type':'application/json','Origin':self.url}
        if rev is not None:h['X-MHAC-Revision' if self.kind=='integration' else 'X-Desk-Revision']=str(rev)
        req=urllib.request.Request(self.url+('/action' if action is not None else '/state'),data=json.dumps(action).encode() if action is not None else None,headers=h)
        try:r=urllib.request.urlopen(req,timeout=30)
        except urllib.error.HTTPError as e:r=e
        with r:return r.status,json.loads(r.read()),r.headers.get('X-MHAC-Revision')
    def state(self):
        status,s,rev=self.raw();need(status==200,'state failed');self.rev=rev if self.kind=='integration' else len(s['trace']);return s
    def step(self,a):
        self.state();status,s,_=self.raw(a,self.rev);need(status==200,'action failed: '+str(s));return s
    def stop(self):
        try:
            if self.proc.poll() is None:
                self.proc.stdin.write('stop\n');self.proc.stdin.flush()
                try:self.proc.wait(timeout=20)
                except subprocess.TimeoutExpired:self.proc.kill();self.proc.wait();raise
            need(self.proc.returncode==0,'nonzero process exit');need(not lock(self.root,self.kind).exists(),'lock not released')
        finally:self.proc.stdin.close();self.proc.stdout.close()

def verify_runtime(runtime):
    manifest=runtime/'SHA256SUMS'
    need(sha(manifest)==RUNTIME_MANIFEST,'runtime manifest pin mismatch')
    for row in manifest.read_text(encoding='utf8').splitlines():
        h,n=row.split('  ',1);p=runtime/n
        need(not p.is_symlink() and p.is_file() and sha(p)==h,'runtime file pin mismatch: '+n)

def copy_runtime(runtime,work):
    verify_runtime(runtime)
    shutil.copytree(runtime/'cumulative-v1',work/'cumulative-v1');target=work/'cumulative-v2-staging';target.mkdir()
    for n in ('launch-v2.cjs','integration-revision-fence.cjs','dialogue-072-revision-fence.cjs'):shutil.copy2(runtime/'cumulative-v2-staging'/n,target/n)

def resume_verify(dest,runtime,node='node'):
    m=verify(dest);before=inventory(dest)
    with tempfile.TemporaryDirectory(prefix='mhac evidence resume ') as tmp:
        work=Path(tmp);copy_runtime(runtime,work);root=work/'cumulative-v2-staging'/'Runs-v2'/(m['kind']+'-evidence')/'session';root.parent.mkdir(parents=True);shutil.copytree(dest/'session',root)
        desk=Desk(work,m['kind'],node,root)
        try:
            observed=desk.state();expected=load(dest/'final.json')
            if m['kind']=='integration':
                for state in (observed,expected):
                    for w in state['recordings']:w['relative']=w['relative'].replace('\\','/')
            need(observed==expected,'cold resume/export mismatch')
        finally:desk.stop()
        need(check_wavs(root,load(dest/'final.json'),m['kind'])==m['recordings'],'resume recording mismatch')
    need(inventory(dest)==before,'original retained evidence changed');return m['recordings']

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('evidence',type=Path);p.add_argument('--runtime',type=Path);p.add_argument('--node',default='node');a=p.parse_args()
    m=verify(a.evidence);n=resume_verify(a.evidence,a.runtime,a.node) if a.runtime else None
    print(json.dumps({'result':'PASS','kind':m['kind'],'origin':m['origin'],'recordings':m['recordings'],'cold_resume_recordings':n,'manifest_sha256':sha(a.evidence/'manifest.json')}))
