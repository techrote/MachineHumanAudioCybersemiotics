"""MHAC #512 matched channel and return-evidence experiment; pinned synthetic PCM runtime."""
import argparse, json, pathlib, platform, shutil, sys, zipfile, wave, html
import importlib.util
P=pathlib.Path
spec=importlib.util.spec_from_file_location('owner',P(__file__).with_name('qualify-owner.py'))
owner=importlib.util.module_from_spec(spec);spec.loader.exec_module(owner)
BUDGET=909184
CASES=[('clean','erase'),('erase','erase'),('gap','erase'),('delay96','erase'),('delay160','erase'),('erase','gap'),('erase','clean')]

def trial(suite,d,forward,back):
    history=[]; snapshots={}
    with owner.launch(suite,d,'integration') as (root,c):
        s=c.state()
        def act(op,**kw):
            nonlocal s
            a=dict(op=op,**kw); status,x,rev=c.request(a,revision=c.rev)
            owner.check(status==200,f'{a}: {status} {x}');s=x['state'];c.rev=rev
            r=x['result'];history.append({'command':a,'result':r,'spent':s['scheduler']['spent']});return r
        def observe(label):
            r=s['endpoints']['requester']; w=s['endpoints']['reporter']['semantic']['world'];o=r['offers'][1]
            snapshots[label]={'spent':s['scheduler']['spent'],'ordered':len(w['tape']),'dependent_evidence':o['evidence'],'pending':o['pending'],'delivery':len(r['delivery']),'repair':act('repair-preview',id='1:1')}
            return snapshots[label]
        def enq(id,action,plan):return act('enqueue',id=id,action=action,priority=1,plan=plan)
        def ack():
            delivery=s['endpoints']['requester']['delivery'];owner.check(len(delivery)==1,'expected receipt');act('ack',token=delivery[0]['token'])
        def propose(kind):
            p=act(kind+'-preview',id='1:1')
            if p['decision']!='proposal':return p['reason']
            owner.check(act(kind+'-enqueue',id='1:1',expected=p)['decision']=='queued','proposal not queued');act('step');return None
        act('init',policy='dependency',budget=BUDGET,world='typed')
        for seq,val,g in [(1,'open',0),(2,'stopped',1)]:act('register',type='ordered',seq=seq,value=val,source=1,generation=g)
        enq('1:0','data',[[forward,'clean']]);enq('1:1','data',[['clean','clean']]);act('step');act('step')
        # One bounded query job, up to two attempts; never resend DATA merely because a return is lost.
        enq('1:1','query',[['clean',back],['clean','clean']]);act('step');first=observe('first_return')
        if back!='clean':
            owner.check(first['dependent_evidence'] is None and first['delivery']==0 and first['pending'] is not None,'lost return became evidence')
            owner.check(first['repair']['decision']=='abstain','repair authorized without report')
            act('step');second=observe('clean_retry')
            owner.check(second['dependent_evidence'] is not None and second['pending'] is None,'clean query retry failed')
            owner.check(second['ordered']==first['ordered'],'query changed world')
        else:second=first
        ack(); blocked=None
        if second['dependent_evidence']['status']=='buffered':
            blocked=propose('repair');owner.check(blocked is None,'inspection unavailable');ack()
            blocked=propose('repair');owner.check(blocked is None,'bounded replay unavailable')
            blocked=propose('confirm');owner.check(blocked is None,'confirmation unavailable');ack()
        final=observe('final')
        owner.check(final['ordered']==2 and final['dependent_evidence']['status']=='applied','final state not confirmed')
        owner.check(final['spent']<=BUDGET,'budget exceeded')
        data_jobs=[j for j in s['scheduler']['jobs'] if j['action']=='data']
        owner.check(len(data_jobs)==(3 if second['dependent_evidence']['status']=='buffered' else 2),'unexpected DATA replay')
        # Export actual runtime acquisition traces, not just final state; paths are runtime-generated in private scratch.
        traces=[]
        for j in s['scheduler']['jobs']:
            for a in j['attempts']:
                if a['trace']:
                    t=json.loads((root/a['trace']).read_text());traces.append({'job':j['n'],'attempt':a['index']+1,'trace':t})
        owner.save(d/'acquisition.json',traces)
        for i,w in enumerate(s['recordings']):
            status,b,_=c.request(path=f'/audio/{i}');owner.check(status==200 and owner.sha(b)==w['sha256'] and len(b)==44+2*w['samples'],'PCM mismatch');f=d/f'{i:02d}-{w["direction"]}.wav';f.write_bytes(b)
            with wave.open(str(f),'rb') as wav:owner.check((wav.getnchannels(),wav.getsampwidth(),wav.getframerate(),wav.getnframes())==(1,2,16000,w['samples']),'PCM geometry mismatch')
        row={'forward':forward,'first_return':back,'first_ordered':first['ordered'],'first_evidence':first['dependent_evidence'],'first_repair':first['repair']['reason'],'retry_evidence':second['dependent_evidence']['status'],'final_ordered':final['ordered'],'final_evidence':final['dependent_evidence']['status'],'data_jobs':len(data_jobs),'spent':final['spent'],'remaining':BUDGET-final['spent'],'recordings':len(s['recordings']),'first_missing_samples':s['recordings'][0]['missingSamples']}
        owner.save(d/'state.json',s);owner.save(d/'commands.json',history);owner.save(d/'observations.json',snapshots);owner.save(d/'result.json',row)
    return row

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=P);p.add_argument('output',type=P);a=p.parse_args();out=a.output.resolve()
    owner.check(owner.filehash(a.archive)==owner.PIN,'wrong frozen evaluator');owner.check(owner.command(['node','--version'],P.cwd()).strip()=='v22.16.0','wrong Node version')
    out.mkdir();suite=out/'scratch-suite';suite.mkdir()
    with zipfile.ZipFile(a.archive) as z:z.extractall(suite)
    owner.command([sys.executable,suite/'start.py','verify'],suite)
    rows=[]
    for i,(f,b) in enumerate(CASES,1):
        d=out/f'case-{i}';d.mkdir();r=trial(suite,d,f,b);rows.append(r);print(json.dumps(r),flush=True)
    owner.check(rows[0]['first_ordered']==2 and rows[1]['first_ordered']==0,'matched ambiguity not reproduced')
    owner.check(rows[0]['first_evidence']==rows[1]['first_evidence'] is None and rows[0]['first_repair']==rows[1]['first_repair'],'missing evidence improperly discriminated')
    owner.check(rows[0]['retry_evidence']=='applied' and rows[1]['retry_evidence']=='buffered','clean retry failed to distinguish reports')
    owner.check(rows[2]['first_missing_samples']>0 and rows[1]['first_missing_samples']==0,'gap vs erase lost')
    owner.command([sys.executable,suite/'start.py','verify'],suite);shutil.rmtree(suite)
    owner.save(out/'receipt.json',{'status':'PASS','candidate':owner.HEAD,'archive_sha256':owner.PIN,'budget':BUDGET,'node':'v22.16.0','python':platform.python_version(),'platform':platform.platform(),'evidence':'author native HTTP / synthetic PCM, no independent or physical evidence','rows':rows})
if __name__=='__main__':main()
