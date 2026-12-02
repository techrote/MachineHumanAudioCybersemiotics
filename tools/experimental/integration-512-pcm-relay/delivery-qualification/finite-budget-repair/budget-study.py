"""MHAC #512: finite-budget repair study against the frozen synthetic PCM runtime."""
import argparse, importlib.util, json, pathlib, platform, sys, zipfile, shutil
P=pathlib.Path
spec=importlib.util.spec_from_file_location('owner',P(__file__).with_name('qualify-owner.py'))
owner=importlib.util.module_from_spec(spec);spec.loader.exec_module(owner)
DATA,QUERY=77440,169216
CASES=[(493311,'knowledge'),(493312,'knowledge'),(570751,'knowledge'),(570752,'knowledge'),(725632,'knowledge'),(739968,'knowledge'),(739968,'effects')]

def trial(suite,d,budget,goal):
    history=[]
    with owner.launch(suite,d,'integration') as (root,c):
        s=c.state()
        def act(op,**kw):
            nonlocal s
            a=dict(op=op,**kw);status,x,rev=c.request(a,revision=c.rev)
            owner.check(status==200,f'{a}: {status} {x}');s=x['state'];c.rev=rev
            r=x['result'];history.append({'command':a,'result':r,'spent':s.get('scheduler',{}).get('spent',0)})
            return r
        def enq(id,kind='data',forward='clean'):
            return act('enqueue',id=id,action=kind,priority=1,plan=[[forward,'clean']])
        def step():return act('step')
        def ack():
            delivery=s['endpoints']['requester']['delivery'];owner.check(len(delivery)==1,'expected one receipt');act('ack',token=delivery[0]['token'])
        def propose(kind):
            p=act(kind+'-preview',id='1:1')
            if p['decision']!='proposal':return p['reason']
            owner.check(act(kind+'-enqueue',id='1:1',expected=p)['decision']=='queued','proposal not queued');step();return None
        act('init',policy='dependency',budget=budget,world='typed')
        for typ,seq,value,source,generation in [('ordered',1,'open',1,0),('ordered',2,'stopped',1,1),('event',1,'fault',2,0),('event',2,'overload',2,1)]:
            act('register',type=typ,seq=seq,value=value,source=source,generation=generation)
        enq('1:0',forward='erase');enq('1:1');step();step();enq('1:1','query');step();ack()
        blocked=propose('repair')
        if not blocked:
            ack();blocked=propose('repair')
        if not blocked:
            if goal=='knowledge':
                blocked=propose('confirm')
                if not blocked:ack()
            else:
                for id in ['2:0','2:1']:enq(id);step()
        owner.check(s['scheduler']['spent']<=budget,'budget exceeded')
        for i,w in enumerate(s['recordings']):
            status,b,_=c.request(path=f'/audio/{i}');owner.check(status==200 and owner.sha(b)==w['sha256'] and len(b)==44+2*w['samples'],'PCM mismatch');(d/f'{i:02d}-{w["direction"]}.wav').write_bytes(b)
        world=s['endpoints']['reporter']['semantic']['world'];offers=s['endpoints']['requester']['offers'];evidence=offers[1].get('evidence') or {}
        row={'budget':budget,'goal':goal,'spent':s['scheduler']['spent'],'remaining':budget-s['scheduler']['spent'],'ordered':len(world['tape']),'events':len(world['events']),'dependent_evidence':evidence.get('status'),'blocked':blocked,'recordings':len(s['recordings'])}
        owner.save(d/'state.json',s);owner.save(d/'commands.json',history);owner.save(d/'result.json',row)
    return row

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('archive',type=P);p.add_argument('output',type=P);a=p.parse_args();out=a.output.resolve()
    owner.check(owner.filehash(a.archive)==owner.PIN,'wrong frozen evaluator');owner.check(owner.command(['node','--version'],P.cwd()).strip()=='v22.16.0','wrong Node version')
    out.mkdir();suite=out/'scratch-suite';suite.mkdir()
    with zipfile.ZipFile(a.archive) as z:z.extractall(suite)
    owner.command([sys.executable,suite/'start.py','verify'],suite)
    rows=[]
    for i,(b,g) in enumerate(CASES):
        d=out/f'case-{i+1}';d.mkdir();row=trial(suite,d,b,g);rows.append(row);print(json.dumps(row),flush=True)
    expected=[(324096,0,0,'buffered','insufficient-airtime'),(493312,0,0,'buffered','insufficient-airtime'),(493312,0,0,'buffered','insufficient-airtime'),(570752,2,0,'buffered','insufficient-airtime'),(570752,2,0,'buffered','insufficient-airtime'),(739968,2,0,'applied',None),(725632,2,2,'buffered',None)]
    actual=[(r['spent'],r['ordered'],r['events'],r['dependent_evidence'],r['blocked']) for r in rows]
    owner.check(actual==expected,f'threshold outcomes differ: {actual}')
    owner.command([sys.executable,suite/'start.py','verify'],suite)
    shutil.rmtree(suite) # private scratch copy only; exported traces and PCM retained
    owner.save(out/'receipt.json',{'status':'PASS','candidate':owner.HEAD,'archive_sha256':owner.PIN,'node':'v22.16.0','python':platform.python_version(),'platform':platform.platform(),'evidence':'author native HTTP / synthetic PCM, no independent or physical evidence','rows':rows})
if __name__=='__main__':main()
