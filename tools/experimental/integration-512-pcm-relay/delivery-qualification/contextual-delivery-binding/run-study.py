"""Execute owner-editable cases using the pinned live PCM runtime, no symbolic substitution."""
import argparse,hashlib,html,importlib.util,json,pathlib,re,shutil,subprocess,sys,tempfile,urllib.request,urllib.error,zipfile
P=pathlib.Path
spec=importlib.util.spec_from_file_location('patch_context',P(__file__).with_name('patch-context.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
PIN='bc9d523c6eedeb63b49f1619302099f3aba80ef291c1c0d3079e3418b302151a'
def sha(b):return hashlib.sha256(b).hexdigest()
def S(op,id=23,seq=1,prev=0,loss='clean'):return dict(type='send',op=op,id=id,seq=seq,prev=prev,loss=loss)
def L(type,id=23):return dict(type=type,id=id)
def step(action,result,status=200):return dict(action=action,result=result,status=status)
def defaults():
    a=[step(S('observe'),'observed'),step(dict(type='reopen'),'simulated world reopened')];r=[step(S('query'),'unseen'),step(S('replace',seq=2,prev=1),'observed'),step(S('apply',seq=2,prev=1),'applied'),step(S('intent'),'applied')]
    return [dict(name='stale-context',corrected=True,steps=a+[step(S('apply'),'refused'),step(S('query'),'refused'),step(S('replace',seq=2,prev=1),'fresh execution not authorized',400),step(S('cancel'),'cancelled'),step(S('intent'),'cancelled'),step(L('commit'),'committed'),step(L('ack'),'acknowledged'),step(S('release'),'released')],remote=0,local=0),dict(name='reacquire-context',corrected=True,steps=a+r+[step(L('commit',24),'Local delivery identity mismatch',400),step(L('commit'),'committed'),step(L('ack',24),'Local delivery identity mismatch',400),step(L('ack'),'acknowledged'),step(S('release'),'released')],remote=1,local=1),dict(name='original-mismatch-witness',corrected=False,steps=a+r+[step(L('commit',24),'committed'),step(L('ack',24),'acknowledged'),step(S('release'),'released')],remote=1,local=1),dict(name='interrupted-observation',corrected=True,steps=[step(S('observe'),'observed'),step(S('observe',24),'observed'),step(S('query',24),'unseen'),step(S('query',24),'unseen'),step(S('apply'),'refused'),step(S('query'),'refused')],remote=0,local=0),dict(name='within-freshness-window',corrected=True,steps=[step(S('observe'),'observed'),step(S('observe',24),'observed'),step(S('query',24),'unseen'),step(S('apply'),'applied'),step(S('intent'),'applied'),step(L('commit'),'committed'),step(L('ack'),'acknowledged'),step(S('release'),'released')],remote=1,local=1)]
def execute(runtime,case,dest):
    dest.mkdir();proc=subprocess.Popen(['node',str(runtime/'cumulative-v2-staging/launch-v2.cjs'),'interaction','--new'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    try:
        for line in proc.stdout:
            if line.startswith('Session: '):root=P(line.strip()[9:])
            if line.startswith('http://127.0.0.1:'):url=line.strip().rstrip('/');break
        else:raise RuntimeError('Launch failed')
        page=urllib.request.urlopen(url,timeout=10).read().decode();token=re.search(r'const T="([0-9a-f]{48})"',page)[1]
        def call(path,rev=0,a=None):
            req=urllib.request.Request(url+path,data=None if a is None else json.dumps(a).encode(),headers={'X-Desk':token,'X-Desk-Revision':str(rev),'Content-Type':'application/json','Origin':url})
            try:
                with urllib.request.urlopen(req,timeout=20) as res:return res.status,res.read()
            except urllib.error.HTTPError as e:return e.code,e.read()
        def state():
            status,b=call('/state');assert status==200;return json.loads(b)
        def files():return {str(p.relative_to(root)):sha(p.read_bytes()) for p in root.rglob('*') if p.is_file()}
        attempts=[];v=state()
        for st in case['steps']:
            before=v;f=files();code,b=call('/action',len(v['trace']),st['action']);res=json.loads(b);assert code==st['status'],(case['name'],st,code,res.get('error'))
            if code==200:
                v=res;result=v['trace'][-1]['result'];assert len(v['trace'])==len(before['trace'])+1
            else:
                result=res['error'];v=state();assert before==v and f==files(),'Refusal mutated persisted bytes or state'
            assert result==st['result'],(case['name'],st,result)
            attempts.append(dict(action=st['action'],status=code,result=result,trace_length=len(v['trace']),remote=v['evaluator']['effects'],local=v['requester']['app']['effects'],remote_revision=v['evaluator']['rev'],observations=v['requester']['observations'],delivery=v['requester']['app']['delivery'],release=v['requester']['releaseConfirmed']))
        assert v['evaluator']['effects']==case['remote'] and v['requester']['app']['effects']==case['local']
        audio=dest/'session';audio.mkdir();count=0
        for t in v['trace']:
            for k,w in t['wavs'].items():
                code,b=call(f'/audio/{t["n"]}/{k}');assert code==200 and sha(b)==w['sha256'] and len(b)==44+2*w['samples'];(audio/f'{t["n"]:02d}-{k}.wav').write_bytes(b);count+=1
        (dest/'export.json').write_text(json.dumps(v,indent=2),encoding='utf8');(dest/'attempts.json').write_text(json.dumps(attempts,indent=2),encoding='utf8')
        return dict(name=case['name'],actions=len(v['trace']),attempts=len(attempts),refusals=sum(x['status']!=200 for x in attempts),remote=case['remote'],local=case['local'],wire_samples=sum(t['wireSamples'] for t in v['trace']),wavs=count)
    finally:
        if proc.poll() is None:proc.stdin.write('stop\n');proc.stdin.flush();proc.communicate(timeout=20)
        assert proc.returncode==0
    
def main():
    ap=argparse.ArgumentParser();ap.add_argument('archive',type=P);ap.add_argument('output',type=P);ap.add_argument('--plans',type=P);args=ap.parse_args();assert sha(args.archive.read_bytes())==PIN,'Wrong frozen evaluator archive';plans=json.loads(args.plans.read_text()) if args.plans else defaults();assert 1<=len(plans)<=8
    assert len({c['name'] for c in plans})==len(plans) and all(re.fullmatch('[a-z0-9-]{1,48}',c['name']) and 1<=len(c['steps'])<=32 for c in plans)
    args.output.mkdir();(args.output/'plans.json').write_text(json.dumps(plans,indent=2),encoding='utf8');receipts=[]
    with tempfile.TemporaryDirectory() as tmp:
        base=P(tmp)/'base';zipfile.ZipFile(args.archive).extractall(base)
        original=base/'labs/composer-runtime';fixed=P(tmp)/'fixed';shutil.copytree(original,fixed);pins=m.patch(fixed)
        for case in plans:
            dest=args.output/case['name'];receipts.append(execute(fixed if case['corrected'] else original,case,dest))
            subprocess.run([sys.executable,str(base/'labs/dialogue-replay.py'),str(dest/'export.json'),str(dest/'session'),str(dest/'replay.html')],check=True)
    report=dict(archive_sha256=PIN,patch=pins,cases=receipts);(args.output/'receipt.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    rows=[]
    for r in receipts:
        n=r['name'];a=json.loads((args.output/n/'attempts.json').read_text());t=''.join('<tr>'+''.join('<td>'+html.escape(str(x))+'</td>' for x in [i+1, f'{v["action"].get("op",v["action"]["type"])} {v["action"].get("id","")}',v['status'],v['result'],v['remote_revision'],v['remote'],v['local'],v['release']])+'</tr>' for i,v in enumerate(a));rows.append(f'<section><h2>{n}</h2><p>{r["wire_samples"]/16000:.3f} s charged • {r["wavs"]} original recordings • <a href="{n}/replay.html">Audio and full trace replay</a> · <a href="{n}/attempts.json">Attempts JSON</a></p><table><thead><tr><th>Step</th><th>Action</th><th>HTTP</th><th>Result</th><th>World revision</th><th>Remote effects</th><th>Local effects</th><th>Release confirmed</th></tr></thead><tbody>{t}</tbody></table></section>')
    (args.output/'index.html').write_text('<!doctype html><meta charset=utf-8><title>MHAC contextual interruption study</title><style>body{font:16px system-ui;max-width:1100px;margin:35px auto;padding:0 16px;background:#14202a;color:#e8f0f6}a{color:#9de3dd}section{margin:24px 0;padding:20px;background:#20303e;border-radius:10px;overflow:auto}table{border-collapse:collapse;width:100%}td,th{padding:8px;border-bottom:1px solid #53616b;text-align:left}th{font-size:13px}p{line-height:1.5}</style><h1>Contextual interruption and local delivery binding</h1><p>Synthetic PCM execution; evaluator state is not requester evidence. The original mismatch witness is deliberately adverse. HTTP refusals do not enter the dialogue trace. <a href="plans.json">Editable experiment plans</a>. Use low volume; audio is not human evidence.</p>'+''.join(rows),encoding='utf8');print(json.dumps(report,indent=2))
if __name__=='__main__':main()
