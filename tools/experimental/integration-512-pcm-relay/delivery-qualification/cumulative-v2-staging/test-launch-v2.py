"""Author-side native HTTP witness replay; no browser or Windows claims. Refs #512/#456."""
import argparse, contextlib, hashlib, json, os, platform, queue, re, shutil, subprocess, tempfile, threading, urllib.request, urllib.error, zipfile
from pathlib import Path
if not __debug__: raise SystemExit('Assertions required')
p=argparse.ArgumentParser();p.add_argument('witness',type=Path);p.add_argument('--node',default='node');args=p.parse_args()
HERE=Path(__file__).resolve().parent;BASE=HERE.parent/'cumulative-v1'; checks=0
sha=lambda b:hashlib.sha256(b).hexdigest()
def eq(a,b):
    global checks
    assert a==b,(str(a)[:180],str(b)[:180]);checks+=1
def snap(d): return {str(f.relative_to(d)):sha(f.read_bytes()) for f in d.rglob('*') if f.is_file()}
with zipfile.ZipFile(args.witness) as z:
    eq(sha(args.witness.read_bytes()),'43d7492e7d8b2233f9005afd4634e7e8c259a8446b9ec199db59b099b341692f')
    eq(sha(z.read('MHAC-v79-072-Cumulative-v1-HOLD.zip')),'dd18e950d79046b12b876db77d0e7447a726a5233d2e684344e20d52a8d65353')
    expected={k:json.loads(z.read('qualification/browser-'+k+'-export.json')) for k in ['integration','interaction']}
    original_pcm={k:{n.split('/session/',1)[1]:sha(z.read(n)) for n in z.namelist() if n.startswith('clean owner package/Runs/'+k+'-') and '/session/' in n and n.endswith('.wav')} for k in expected}
original=snap(BASE)
@contextlib.contextmanager
def launch(kind,session=None):
    command=[args.node,str(work/'cumulative-v2-staging/launch-v2.cjs'),kind]+(['--resume',str(session)] if session else ['--new'])
    proc=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf8'); q=queue.Queue(); lines=[]
    def drain():
        for line in proc.stdout: lines.append(line.strip());q.put(line.strip())
    threading.Thread(target=drain,daemon=True).start();root=url=None
    try:
        for _ in range(30):
            try: line=q.get(timeout=1)
            except queue.Empty:
                if proc.poll() is not None: raise RuntimeError(lines)
                continue
            if line.startswith('Session: '):root=Path(line[9:])
            if line.startswith('http://127.0.0.1:'):url=line;break
        assert root and url,lines
        yield root,Client(kind,url.rstrip('/'))
    finally:
        if proc.poll() is None:
            proc.stdin.write('stop\n');proc.stdin.flush()
            try: eq(proc.wait(timeout=20),0)
            except subprocess.TimeoutExpired: proc.kill();proc.wait();raise
        proc.stdin.close();proc.stdout.close()
        if root: eq(Path(str(root)+('.live75.lock' if kind=='integration' else '.dialogue072.lock')).exists(),False)
class Client:
    def __init__(self,kind,url):
        self.kind=kind;self.url=url;html=urllib.request.urlopen(url,timeout=10).read().decode();self.token=re.search(r"const token='([0-9a-f]{48})'" if kind=='integration' else r'const T="([0-9a-f]{48})"',html)[1];self.rev=None
    def raw(self,action=None,rev=None,path=None):
        h={('X-MHAC-Token' if self.kind=='integration' else 'X-Desk'):self.token,'Content-Type':'application/json','Origin':self.url}
        if rev is not None:h['X-MHAC-Revision' if self.kind=='integration' else 'X-Desk-Revision']=str(rev)
        req=urllib.request.Request(self.url+(path or ('/action' if action is not None else '/state')),data=json.dumps(action).encode() if action is not None else None,headers=h)
        try:r=urllib.request.urlopen(req,timeout=30)
        except urllib.error.HTTPError as e:r=e
        with r:
            b=r.read();return r.status,(b if path else json.loads(b)),r.headers.get('X-MHAC-Revision')
    def state(self):
        status,s,rev=self.raw();eq(status,200);self.rev=rev if self.kind=='integration' else len(s['trace']);assert self.rev is not None;return s
    def step(self,action):
        status,b,rev=self.raw(action,self.rev);eq(status,200)
        self.rev=rev if self.kind=='integration' else len(b['trace']);return b
    def reject(self,root,action,rev,code):
        old=self.state();files=snap(root);status,b,_=self.raw(action,rev);eq(status,code);eq(self.state(),old);eq(snap(root),files)
        if code==409:eq(b['current'],old)
def run_refused(kind,session=None):
    cmd=[args.node,str(work/'cumulative-v2-staging/launch-v2.cjs'),kind]+(['--resume',str(session)] if session else ['--new'])
    x=subprocess.run(cmd,capture_output=True,text=True,timeout=20);eq(x.returncode,1);return x.stderr
with tempfile.TemporaryDirectory(prefix='mhac v2 qualification ') as tmp:
    work=Path(tmp);shutil.copytree(BASE,work/'cumulative-v1');d=work/'cumulative-v2-staging';d.mkdir()
    for n in ['launch-v2.cjs','integration-revision-fence.cjs','dialogue-072-revision-fence.cjs']:shutil.copy2(HERE/n,d/n)
    with launch('integration') as (r,c):
        c.state();preset={'op':'preset','name':'repair','policy':'dependency'};c.reject(r,preset,None,428);c.reject(r,preset,'00',400);c.step(preset);old=c.rev;c.step({'op':'step'});c.reject(r,{'op':'step'},old,409);c.step({'op':'step'});c.step({'op':'enqueue','id':'1:1','action':'query','priority':0,'plan':[['clean','clean']]});c.step({'op':'step'});mid=c.state();session=r
        eq('EEXIST' in run_refused('integration',r),True)
    with launch('integration',session) as (r,c):
        eq(c.state(),mid)
        def ack(): c.step({'op':'ack','token':c.state()['endpoints']['requester']['delivery'][0]['token']})
        def proposal(prefix):
            v=c.step({'op':prefix+'-preview','id':'1:1'})['result'];eq(v['decision'],'proposal');c.step({'op':prefix+'-enqueue','id':'1:1','expected':v});c.step({'op':'step'})
        ack();proposal('repair');ack();proposal('repair');proposal('confirm');ack();s=c.state()
        for w in s['recordings']:w['relative']=w['relative'].replace('\\','/')
        for w in expected['integration']['recordings']:w['relative']=w['relative'].replace('\\','/')
        eq(s,expected['integration']);eq(s['scheduler']['spent'],739968)
        for i,w in enumerate(s['recordings']):status,b,_=c.raw(path='/audio/'+str(i));eq(status,200);eq(sha(b),w['sha256'])
        eq({n:h for n,h in snap(r).items() if n.endswith('.wav')},original_pcm['integration'])
    with launch('interaction') as (r,c):
        c.state();actions=[t['action'] for t in expected['interaction']['trace']];c.reject(r,actions[0],None,428);c.reject(r,actions[0],'00',400)
        for a in actions[:5]:c.step(a)
        old=c.rev;c.step(actions[5]);c.reject(r,actions[6],old,409);mid=c.state();session=r;eq('EEXIST' in run_refused('interaction',r),True)
    with launch('interaction',session) as (r,c):
        eq(c.state(),mid)
        for a in actions[6:]:c.step(a)
        s=c.state();eq(s,expected['interaction'])
        for t in s['trace']:
            for n,w in t['wavs'].items():status,b,_=c.raw(path=f"/audio/{t['n']}/{n}");eq(status,200);eq(sha(b),w['sha256'])
        eq({n:h for n,h in snap(r).items() if n.endswith('.wav')},original_pcm['interaction'])
    eq('private v2' in run_refused('interaction',BASE),True)
    for file in [d/'integration-revision-fence.cjs',d/'dialogue-072-revision-fence.cjs',work/'cumulative-v1/pins.json']:
        b=file.read_bytes();file.write_bytes(b+b' ')
        try:eq('Source mismatch' in run_refused('integration'),True)
        finally:file.write_bytes(b)
    eq(snap(work/'cumulative-v1'),original)
eq(snap(BASE),original)
print(json.dumps({'result':'PASS','checks':checks,'platform':platform.platform(),'node':subprocess.check_output([args.node,'--version'],text=True).strip(),'matched_recordings':{k:len(v) for k,v in original_pcm.items()},'scope':'author-side native HTTP; Windows/browser/physical NOT RUN'},indent=2))
