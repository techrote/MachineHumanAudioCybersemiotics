"""Native HTTP differential regression on disposable runtime copies, no browser/Windows claim."""
import hashlib, json, os, pathlib as P, re, shutil, subprocess as S, sys, tempfile, urllib.request, urllib.error
PRELOAD = r'''
const fs=require('node:fs'),p=require('node:path');
const cfg=JSON.parse(process.env.MHAC_TEST_FAULT),dest=p.resolve(cfg.target);
const rename=fs.renameSync,write=fs.writeFileSync;let fired=false;
function match(f){return !fired&&typeof f==='string'&&p.resolve(f)===dest&&fs.existsSync(cfg.arm);}
function fail(){fired=true;const e=Error('synthetic persistence EIO');e.code='EIO';throw e;}
fs.renameSync=function(a,b){if(match(b)&&cfg.phase==='before')fail();const v=rename.call(fs,a,b);if(match(b)&&cfg.phase==='after')fail();return v;};
fs.writeFileSync=function(f,b,...r){if(match(f)&&cfg.phase==='partial'){const bytes=Buffer.from(b);write.call(fs,f,bytes.subarray(0,Math.floor(bytes.length/2)),...r);fail();}return write.call(fs,f,b,...r);};
'''

def inventory(root):
    return {str(f.relative_to(root)):hashlib.sha256(f.read_bytes()).hexdigest() for f in sorted(root.rglob('*')) if f.is_file()}

def launch(pkg, root=None, fault=None):
    args=['node']; env=os.environ.copy()
    if fault:
        args+=['--require',str(preload)];env['MHAC_TEST_FAULT']=json.dumps(fault)
    args += [str(pkg/'cumulative-v2-staging/launch-v2.cjs'),'interaction',*(['--resume',str(root)] if root else ['--new'])]
    proc=S.Popen(args,stdin=S.PIPE,stdout=S.PIPE,stderr=S.PIPE,text=True,env=env)
    procs.append(proc); url=None
    for line in proc.stdout:
        if line.startswith('Session: '): root=P.Path(line.strip()[9:])
        if line.startswith('http://'): url=line.strip();break
    if not url: raise RuntimeError(proc.stderr.read())
    token=re.search(r'const T="([0-9a-f]{48})"',urllib.request.urlopen(url,timeout=15).read().decode())[1]
    def call(action=None,rev=None):
        h={'X-Desk':token,'Origin':url.rstrip('/'),'Content-Type':'application/json'}
        if rev is not None:h['X-Desk-Revision']=str(rev)
        req=urllib.request.Request(url+('action' if action is not None else 'state'),data=json.dumps(action).encode() if action is not None else None,headers=h)
        try: r=urllib.request.urlopen(req,timeout=15)
        except urllib.error.HTTPError as e:r=e
        with r:return r.status,json.load(r)
    def stop():
        proc.communicate('stop\n',timeout=15);assert proc.returncode==0
    return root,call,stop

def check(name,ok):
    assert ok,name
    checks.append(name)

runtime=P.Path(sys.argv[1]).resolve();out=P.Path(sys.argv[2]).resolve();assert not out.exists()
assert S.check_output(['node','--version'],text=True).strip()=='v22.16.0'
checks=[];rows=[];procs=[];before=inventory(runtime)
with tempfile.TemporaryDirectory(prefix='mhac-hold-') as w:
    work=P.Path(w);preload=work/'fault.cjs';preload.write_text(PRELOAD)
    old=work/'old';shutil.copytree(runtime,old)
    new=work/'new';generated=json.loads(S.check_output(['node',str(P.Path(__file__).with_name('stage-integration-fault-hold.cjs')),str(runtime),str(new)],text=True))
    try:
        seed,call,stop=launch(old);observe={'type':'send','op':'observe','id':23,'seq':1,'prev':0,'loss':'clean'};intent={**observe,'op':'intent'}
        check('seed observation',call(observe,0)[0]==200);stop();seedbytes=inventory(seed)
        def clone(pkg,name):
            root=pkg/'cumulative-v2-staging/Runs-v2'/('interaction-'+name)/'session';root.parent.mkdir(parents=True);shutil.copytree(seed,root);return root
        # A trace publication failure previously left the in-memory revision ahead of disk.
        cases=[('dialogue.json','before'),('dialogue.json','after'),('02-tx.wav','partial'),('requester/witness','before')]
        for i,(target,phase) in enumerate(cases):
            for label,pkg in [('old',old),('new',new)]:
                root=clone(pkg,f'{i}-{label}');arm=root.parent/'arm';lock=P.Path(str(root)+'.dialogue072.lock')
                _,call,stop=launch(pkg,root,{'target':str(root/target),'phase':phase,'arm':str(arm)})
                arm.touch();status,body=call(intent,1);snap=inventory(root);state_status,state=call();
                if label=='old':
                    check('old fault surfaces '+target+phase,status==400)
                    if target=='dialogue.json' and phase=='before':
                        check('old false published revision exposed',state_status==200 and len(state['trace'])==2 and len(json.loads((root/'dialogue.json').read_text()))==1)
                        check('old accepts next command despite unpublished trace',call({'type':'forget','id':23},2)[0]==200)
                else:
                    check('fault HOLD '+target+phase,status==503 and 'Do not retry' in body['error'])
                    check('state withheld '+target+phase,state_status==503)
                    check('later action refused '+target+phase,call({'type':'forget','id':23},2)[0]==503)
                    check('refusal leaves exact files '+target+phase,inventory(root)==snap)
                stop();retained=lock.exists();rows.append({'case':target+':'+phase,'runtime':label,'action_status':status,'state_status':state_status,'lock_retained':retained})
                check(label+' shutdown lock disposition '+target+phase,retained==(label=='new'))
                if label=='new':
                    r=S.run(['node',str(pkg/'cumulative-v2-staging/launch-v2.cjs'),'interaction','--resume',str(root)],capture_output=True,text=True,timeout=15)
                    check('ordinary restart refuses '+target+phase,r.returncode==1 and 'EEXIST' in r.stderr and inventory(root)==snap and lock.exists())
        control=clone(old,'normal-control');_,call,stop=launch(old,control)
        check('old normal control completes',call(intent,1)[0]==200);stop()
        root=clone(new,'normal');_,call,stop=launch(new,root)
        check('ordinary invalid domain not latched',call({'type':'bad'},1)[0]==400)
        check('ordinary protocol refusal not latched',call({**observe,'op':'apply','id':24},1)[0]==400)
        check('stale refusal not latched',call(intent,0)[0]==409)
        check('fresh action succeeds',call(intent,1)[0]==200)
        check('published trace length matches view',len(json.loads((root/'dialogue.json').read_text()))==len(call()[1]['trace'])==2)
        stop();check('normal lock released',not P.Path(str(root)+'.dialogue072.lock').exists())
        _,call,stop=launch(new,root);check('normal cold resume',call()[0]==200 and len(call()[1]['trace'])==2);stop()
        check('normal control persisted bytes identical',inventory(root)==inventory(control))
        check('seed unchanged',inventory(seed)==seedbytes);check('input unchanged',inventory(runtime)==before)
    finally:
        for proc in procs:
            if proc.poll() is None:proc.kill();proc.communicate()
receipt={'result':'PASS','count':len(checks),'checks':checks,'cases':rows,'generated':generated,'node':'v22.16.0','platform':sys.platform,'scope':'synthetic synchronous filesystem errors, native loopback HTTP, no Windows/browser/power-loss qualification'}
with out.open('x') as f:json.dump(receipt,f,indent=2);f.write('\n')
print(json.dumps({'result':'PASS','count':len(checks),'cases':len(rows)}))
