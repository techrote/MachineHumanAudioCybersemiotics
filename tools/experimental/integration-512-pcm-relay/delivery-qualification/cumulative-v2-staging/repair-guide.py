"""Refs #456/#512: stage an optional live evidence-gated repair guide, not a protocol change."""
import hashlib, pathlib, shutil, sys
P=pathlib.Path
BASE='6c6acde32f6acf85130b8c0c9f6b1ae5e692dd78bcae2563e9fdb847bc00ff01'
LAUNCH='a1ebbebaa28724eb7008b97fa80925b7099fe399b4da938bd2d975bc77492490'
CLIENT='''function repairPlan(mode,v){
 const send=(op,loss='clean')=>({type:'send',op,id:23,seq:1,prev:0,loss});
 const row=(a,r,msg)=>[a,r,msg];
 const unknown='unknown: no authenticated reply';
 const steps=[row(send('observe'),'observed','Establish a correlated observation.'),row(send('apply',mode),unknown,'Apply with selected modeled erasure. Do not infer remote failure.'),row(send('intent'),mode==='request'?'allocated':'applied','Ask for intent-wide knowledge before deciding whether to retry.')];
 if(mode==='request')steps.push(row(send('query'),'unseen','Check the exact observation before authorizing a new APPLY.'),row(send('apply'),'applied','Authenticated exact UNSEEN permits a deliberate attempt; freshness remains checked by the peer.'),row(send('intent'),'applied','Recover terminal intent evidence for local delivery.'));
 steps.push(row({type:'commit',id:23},'committed','Commit the recovered local delivery.'),row({type:'ack',id:23},'acknowledged','Acknowledge local delivery separately.'),row(send('release'),'released','Confirm remote release.'));
 const n=v.trace.length,q=v.requester;
 if(n>steps.length||!v.trace.every((t,i)=>t.result===steps[i][1]&&Object.keys(t.action).length===Object.keys(steps[i][0]).length&&Object.entries(steps[i][0]).every(([k,x])=>t.action[k]===x)))return null;
 if(n===steps.length)return steps;
 const a=steps[n][0],k=q.knowledge,d=q.app.delivery;
 if(q.pending)return null;
 if(n===2&&a.op==='intent'&&d)return null;
 if(mode==='request'&&n===3&&!(k?.op==='intent'&&k.id===23&&k.seq===1&&k.result==='allocated'&&!d))return null;
 if(mode==='request'&&n===4&&!(k?.op==='query'&&k.id===23&&k.seq===1&&k.result==='unseen'&&q.observations['23:1']?.prev===0&&!d))return null;
 if(a.type==='commit'&&!(k?.op==='intent'&&k.id===23&&k.result==='applied'&&d?.id===23&&d.result==='applied'&&!d.committed))return null;
 if(a.type==='ack'&&!(d?.id===23&&d.committed))return null;
 if(a.op==='release'&&!(q.app.floor===23&&!d&&q.releaseConfirmed===22))return null;
 return steps;
}
function repairMode(v){return $('repairMode').value;}
$('repairMode').onchange=()=>{if(!held&&!busy&&current)guide(current);};
'''
# The original guide is preserved; each selected guide must match the actual trace prefix.
def replace(s,a,b):
    if s.count(a)!=1: raise ValueError('anchor mismatch: '+a[:80])
    return s.replace(a,b)
def digest(b):return hashlib.sha256(b).hexdigest()
def stage(src,dest):
    old=src/'cumulative-v2-staging'; entry=(old/'dialogue-072-revision-fence.cjs').read_bytes(); launcher=(old/'launch-v2.cjs').read_bytes()
    if digest(entry)!=BASE or digest(launcher)!=LAUNCH:raise ValueError('predecessor mismatch')
    s=entry.decode();s=replace(s,"Guided experiment: lost reply and confirmed release","Guided experiments: evidence-gated repair");s=replace(s,"Optional fixed synthetic scenario.","Choose a synthetic scenario. A guide only advances on a matching history and requester evidence.");s=replace(s,'<p id="guideProgress"','<label>Guided experiment <select id="repairMode"><option value="original">Original retention and release</option><option value="request">Request erased — investigate and repair</option><option value="reply">Reply erased — recover without retry</option></select></label><p id="guideProgress"')
    s=replace(s,'function guide(v){clearGuide();','function guide(v){clearGuide();const mode=repairMode(v);const selected=mode===\'original\'?plan:repairPlan(mode,v);if(!selected){$(\'guideExplain\').textContent=\'Evidence or history differs from this guide. No further guided action.\';$(\'guideCommand\').textContent=\'\';return;}const planForView=selected;')
    start=s.index('function guide(v)');end=s.index("$('guideNext').onclick",start);s=s[:start]+s[start:end].replace('plan.length','planForView.length').replace('plan[i]','planForView[i]').replace('plan[n]','planForView[n]')+s[end:]
    s=replace(s,"$('guideNext').onclick",CLIENT+"$('guideNext').onclick")
    s=replace(s,"Session differs from the fixed tutorial.","Session differs from the selected tutorial.")
    s=replace(s,"Tutorial complete. Compare local acknowledgement, authenticated release, recordings and exported trace.","Tutorial complete. Compare local acknowledgement, authenticated release, recordings and exported trace.")
    new=s.encode();shutil.copytree(src,dest);out=dest/'cumulative-v2-staging';(out/'dialogue-072-revision-fence.cjs').write_bytes(new);(out/'launch-v2.cjs').write_bytes(launcher.replace(BASE.encode(),digest(new).encode()))
    return {'dialogue':digest(new),'launcher':digest((out/'launch-v2.cjs').read_bytes())}
if __name__=='__main__':
    import json
    print(json.dumps(stage(P(sys.argv[1]),P(sys.argv[2])),indent=2))
