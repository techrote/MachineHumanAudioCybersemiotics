"""Refs #512. Actual native loopback differential tests, disposable sessions only."""
import hashlib,json,os,pathlib as P,re,shutil,subprocess as S,sys,tempfile,urllib.request,urllib.error
assert __debug__
PRELOAD=r'''
const fs=require('node:fs'),p=require('node:path');const cfg=JSON.parse(process.env.MHAC_TEST_FAULT),dest=p.resolve(cfg.target);
const rename=fs.renameSync,write=fs.writeFileSync;let count=0,fired=false;
function match(f){return !fired&&typeof f==='string'&&p.resolve(f)===dest&&fs.existsSync(cfg.arm)&&++count===cfg.hit;}
function fail(){fired=true;const e=Error('synthetic persistence EIO');e.code='EIO';throw e;}
fs.renameSync=function(a,b){const hit=match(b);if(hit&&cfg.phase==='before')fail();const v=rename.call(fs,a,b);if(hit&&cfg.phase==='after')fail();return v;};
fs.writeFileSync=function(f,b,...r){if(match(f)&&cfg.phase==='partial'){const bytes=Buffer.from(b);write.call(fs,f,bytes.subarray(0,Math.floor(bytes.length/2)),...r);fail();}return write.call(fs,f,b,...r);};
'''
def inventory(root):return {str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(root.rglob('*')) if f.is_file()}
def check(name,ok):
    assert ok,name
    checks.append(name)
def launch(pkg,root=None,fault=None):
    args=['node'];env=os.environ.copy()
    if fault:args+=['--require',str(preload)];env['MHAC_TEST_FAULT']=json.dumps(fault)
    args += [str(pkg/'cumulative-v2-staging/launch-v2.cjs'),'integration',*(['--resume',str(root)] if root else ['--new'])]
    proc=S.Popen(args,stdin=S.PIPE,stdout=S.PIPE,stderr=S.PIPE,text=True,env=env);procs.append(proc);url=None
    for line in proc.stdout:
        if line.startswith('Session: '):root=P.Path(line.strip()[9:])
        if line.startswith('http://'):url=line.strip();break
    if not url:raise RuntimeError(proc.stderr.read())
    token=re.search(r"const token='([0-9a-f]{48})'",urllib.request.urlopen(url,timeout=15).read().decode())[1]
    def call(action=None,rev=None,path=None):
        h={'X-MHAC-Token':token,'Origin':url.rstrip('/'),'Content-Type':'application/json'}
        if rev is not None:h['X-MHAC-Revision']=str(rev)
        req=urllib.request.Request(url+(path or ('action' if action is not None else 'state')),data=json.dumps(action).encode() if action is not None else None,headers=h)
        try:r=urllib.request.urlopen(req,timeout=20)
        except urllib.error.HTTPError as e:r=e
        with r:
            data=r.read();return r.status,(data if r.headers.get_content_type()=='audio/wav' else json.loads(data)),r.headers.get('X-MHAC-Revision')
    def stop():
        proc.communicate('stop\n',timeout=15);assert proc.returncode==0
    return root,call,stop
runtime=P.Path(sys.argv[1]).resolve();out=P.Path(sys.argv[2]).resolve();assert not out.exists()
assert S.check_output(['node','--version'],text=True).strip()=='v22.16.0'
checks=[];rows=[];procs=[];before=inventory(runtime)
with tempfile.TemporaryDirectory(prefix='mhac-integration-hold-') as w:
    work=P.Path(w);preload=work/'fault.cjs';preload.write_text(PRELOAD)
    old=work/'old';shutil.copytree(runtime,old);new=work/'new'
    generated=json.loads(S.check_output(['node',str(P.Path(__file__).with_name('stage-integration-fault-hold.cjs')),str(runtime),str(new)],text=True))
    try:
        seed,call,stop=launch(old);preset={'op':'preset','name':'repair','policy':'dependency'};step={'op':'step'}
        check('seed preset',call(preset,call()[2])[0]==200);stop();seedbytes=inventory(seed)
        def clone(pkg,name):
            root=pkg/'cumulative-v2-staging/Runs-v2'/('integration-'+name)/'session';root.parent.mkdir(parents=True);shutil.copytree(seed,root);return root
        cases=[('airtime.json','before',1),('airtime.json','after',1),('airtime.json','before',2),('airtime.json','after',2),('job-1-attempt-1/trace.json','partial',1)]
        for i,(target,phase,hit) in enumerate(cases):
            for label,pkg in [('old',old),('new',new)]:
                root=clone(pkg,f'{i}-{label}');arm=root.parent/'arm';lock=P.Path(str(root)+'.live75.lock')
                _,call,stop=launch(pkg,root,{'target':str(root/target),'phase':phase,'arm':str(arm),'hit':hit});rev=call()[2];arm.touch();status,body,_=call(step,rev);snap=inventory(root);state_status,state,newrev=call()
                if label=='old':
                    check('original misclassifies '+str(i),status==400)
                    if i==0:check('original accepts retry after ambiguous error',state_status==200 and call(step,newrev)[0]==200)
                    if i==3:check('original published despite error',state_status==200 and state['scheduler']['jobs'][0]['cursor']==1)
                else:
                    check('fault HOLD '+str(i),status==503 and 'Do not retry' in body['error'])
                    check('state withheld '+str(i),state_status==503)
                    check('later action refused '+str(i),call(step,rev)[0]==503)
                    check('audio withheld '+str(i),call(path='audio/0')[0]==503)
                    check('refusal leaves files unchanged '+str(i),inventory(root)==snap)
                stop();retained=lock.exists();rows.append({'case':target+':'+phase+':'+str(hit),'runtime':label,'action_status':status,'state_status':state_status,'lock_retained':retained})
                check(label+' shutdown lock '+str(i),retained==(label=='new'))
                if label=='new':
                    x=S.run(['node',str(pkg/'cumulative-v2-staging/launch-v2.cjs'),'integration','--resume',str(root)],capture_output=True,text=True,timeout=15)
                    check('restart refuses '+str(i),x.returncode==1 and 'EEXIST' in x.stderr and inventory(root)==snap and lock.exists())
        control=clone(old,'control');_,call,stop=launch(old,control);check('control step',call(step,call()[2])[0]==200);s=call()[1];stop()
        root=clone(new,'normal');_,call,stop=launch(new,root);rev=call()[2]
        check('unknown operation nonlatching',call({'op':'bad'},rev)[0]==400)
        check('invalid enqueue nonlatching',call({'op':'enqueue','id':'1:0','action':'bad'},rev)[0]==400)
        check('duplicate preset nonlatching',call(preset,rev)[0]==400)
        check('stale revision nonlatching',call(step,'0'*64)[0]==409)
        check('fresh step',call(step,rev)[0]==200);check('state parity',call()[1]==s)
        for i,record in enumerate(s['recordings']):
            status,data,_=call(path='audio/'+str(i));check('audio parity '+str(i),status==200 and hashlib.sha256(data).hexdigest()==record['sha256'])
        stop();check('normal lock released',not P.Path(str(root)+'.live75.lock').exists());_,call,stop=launch(new,root);check('cold resume parity',call()[1]==s);stop()
        # SQLite PERSIST sidecars can vary by execution; compare logical state and actual WAVs/JSON, not container bytes.
        def evidence(r):return {k:v for k,v in inventory(r).items() if k.endswith(('.wav','.json')) and not k.startswith('reporter/')}
        check('normal JSON and WAV byte parity',evidence(root)==evidence(control));check('seed unchanged',inventory(seed)==seedbytes);check('input unchanged',inventory(runtime)==before)
    finally:
        for proc in procs:
            if proc.poll() is None:proc.kill();proc.communicate()
receipt={'result':'PASS','count':len(checks),'checks':checks,'cases':rows,'generated':generated,'node':'v22.16.0','platform':sys.platform,'scope':'synthetic synchronous filesystem errors, native loopback HTTP, no Windows/browser/power-loss qualification'}
with out.open('x') as f:json.dump(receipt,f,indent=2);f.write('\n')
print(json.dumps({'result':'PASS','count':len(checks),'cases':len(rows)}))
