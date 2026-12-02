"""Refs #456/#512: editable competing-intent PCM scenarios on the corrected desk.
Requires run-study.py and patch-context.py from the contextual companion.
No protocol or endpoint policy changes; never operates on a live owner session.
"""
import argparse, json, pathlib, subprocess, sys
P = pathlib.Path

def send(op, result, id=23, seq=1, prev=0, loss='clean', status=200):
    return dict(action=dict(type='send',op=op,id=id,seq=seq,prev=prev,loss=loss),result=result,status=status)

def local(op, result, id=None, status=200):
    a=dict(type=op)
    if id is not None: a['id']=id
    return dict(action=a,result=result,status=status)

def plans():
    common=[send('observe','observed'),send('observe','observed',24)]
    def finish(id):
        return [send('intent','applied',id),local('commit','committed',id),local('ack','acknowledged',id)]
    def cancel(id):
        return [send('cancel','cancelled',id),send('intent','cancelled',id),local('commit','committed',id),local('ack','acknowledged',id)]
    def case(name,steps,n):return dict(name=name,corrected=True,steps=steps,remote=n,local=n)
    return [
        case('priority-23',common+[send('apply','applied'),send('apply','refused',24)]+finish(23)+cancel(24)+[send('release','released',24)],1),
        case('priority-24',common+[send('apply','applied',24),send('apply','refused')]+cancel(23)+finish(24)+[send('release','released',24)],1),
        case('reacquire-second',common+[send('apply','applied')]+finish(23)+[local('reopen','simulated world reopened'),send('query','unseen',24),send('replace','observed',24,2,1),send('apply','applied',24,2,1)]+finish(24)+[send('release','released',24)],2),
        case('delivery-target-regression',common+[send('apply','applied'),send('intent','applied'),local('commit','Local delivery identity mismatch',status=400),local('commit','Local delivery identity mismatch',24,400),local('commit','committed',23),local('ack','Local delivery identity mismatch',status=400),local('ack','Local delivery identity mismatch',24,400),local('ack','acknowledged',23),send('release','released')],1)
    ]

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('archive',type=P);ap.add_argument('output',type=P);args=ap.parse_args()
    plan=args.output.with_name(args.output.name+'-plans.json')
    with plan.open('x',encoding='utf8') as f: json.dump(plans(),f,indent=2)
    subprocess.run([sys.executable,str(P(__file__).with_name('run-study.py')),str(args.archive),str(args.output),'--plans',str(plan)],check=True)
    def load(name):return json.loads((args.output/name/'export.json').read_text())
    a,b,c,d=map(load,['priority-23','priority-24','reacquire-second','delivery-target-regression'])
    for v in (b,c,d):
        assert [x['wavs'] for x in a['trace'][:2]]==[x['wavs'] for x in v['trace'][:2]],'Common prefix changed'
    for v in (a,b,c):assert v['requester']['releaseConfirmed']==24
    assert a['trace'][2]['action']['id']==23 and b['trace'][2]['action']['id']==24
    assert c['evaluator']['effects']==2 and c['requester']['app']['effects']==2
    attempts=json.loads((args.output/'delivery-target-regression/attempts.json').read_text())
    assert sum(x['status']==400 for x in attempts)==4
    report={'common_prefix_wavs':sum(len(t['wavs']) for t in a['trace'][:2]),'priority23_effects':a['evaluator']['effects'],'priority24_effects':b['evaluator']['effects'],'reacquisition_effects':c['evaluator']['effects'],'missing_or_wrong_identity_refusals':4,'qualification':'author-side synthetic native PCM only'}
    with (args.output/'attention-receipt.json').open('x',encoding='utf8') as f:json.dump(report,f,indent=2)
    print(json.dumps(report,indent=2))
if __name__=='__main__':main()
