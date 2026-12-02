"""Refs #456/#512. Add bounded guided contextual plans to the exact corrected desk."""
import hashlib,pathlib
DIALOGUE='4817d13be7eb1ebad127e90b3144d6468b684ce478f08456a8fb47ca30efddc4'
LAUNCH='29f4c1734d613ddf5c2974357f98147d12293d4eb3e35702f7518d7c689a6083'
def sha(b):return hashlib.sha256(b).hexdigest()
def patch(runtime):
    d=pathlib.Path(runtime)/'cumulative-v2-staging'
    f=d/'dialogue-072-revision-fence.cjs';l=d/'launch-v2.cjs'
    b=f.read_bytes();lb=l.read_bytes()
    if sha(b)!=DIALOGUE or sha(lb)!=LAUNCH:raise ValueError('Unexpected corrected input pin')
    s=b.decode()
    def sub(old,new):
        nonlocal s
        if s.count(old)!=1:raise ValueError('Unique anchor absent: '+old)
        s=s.replace(old,new)
    sub('intents 23–28, sequence 1.', 'intents 23–28, initial observations and one replacement. Reopen is an explicit simulator-only intervention.')
    sub('<option value="request">Request-erasure repair</option></select></label><button id="composerLoad">','<option value="request">Request-erasure repair</option><option value="priority23">Competing intentions — prioritize 23</option><option value="priority24">Competing intentions — prioritize 24</option><option value="reacquire">Reopen and reacquire second intention</option></select></label><button id="composerLoad">')
    sub("  if(!a||!Number.isInteger(a.id)","  if(keys(a,'type')&&a.type==='reopen')return [a,s.expect,'Explicit simulated world reopen; not requester evidence.'];\n  if(!a||!Number.isInteger(a.id)")
    sub("!['observe','apply','intent','query','skip','release'].includes(a.op)||!['clean','request','reply'].includes(a.loss)||a.seq!==1||a.prev!==0","!['observe','apply','intent','query','skip','release','cancel','replace'].includes(a.op)||!['clean','request','reply'].includes(a.loss)||!(a.op==='replace'?(a.seq===2&&a.prev===1&&a.loss==='clean'):((a.seq===1&&a.prev===0)||(['apply','query'].includes(a.op)&&a.seq===2&&a.prev===1&&a.loss==='clean')))|| (a.op==='cancel'&&a.loss!=='clean')")
    sub('Composer supports sequence 1, predecessor 0, and six send operations','Unsupported operation, sequence, predecessor or channel combination')
    sub(" if(a.op==='query'&&!q.observations[a.id+':1'])return 'Query requires a correlated observation.';", " if(a.type==='reopen'&&d)return 'Resolve the pending local delivery before simulated reopening.';\n const obs=q.observations[a.id+':'+a.seq];\n if(['query','cancel','apply'].includes(a.op)&&(!obs||obs.prev!==a.prev))return 'Action requires a correlated observation and predecessor.';\n if(a.op==='cancel'&&!(known('query','unseen')&&q.app.floor<a.id))return 'Cancel requires matching authenticated UNSEEN evidence.';\n if(a.op==='replace'&&!(q.observations[a.id+':1']&&!q.observations[a.id+':2']&&known('query','unseen')&&q.app.floor<a.id))return 'Replacement requires matching authenticated predecessor UNSEEN evidence.';")
    sub("if(!q.observations[a.id+':1']||q.app.floor>=a.id)","if(!obs||q.app.floor>=a.id)")
    sub("t.action.op==='apply'&&t.action.id===a.id);","t.action.op==='apply'&&t.action.id===a.id&&t.action.seq===a.seq);")
    sub("if(!prior.length){if(!known('observe','observed'))return 'First APPLY requires matching authenticated observation.';}","if(!prior.length){if(a.seq===1?!known('observe','observed'):!(k?.op==='replace'&&k.id===a.id&&k.seq===2&&k.result==='observed'))return 'First APPLY requires matching authenticated observation.';}")
    sub("if(prior.at(-1).result!=='unknown: no authenticated reply'","if(a.seq!==1||prior.at(-1).result!=='unknown: no authenticated reply'")
    sub(" function load(){if(held||busy)return;", " const S=(op,id,seq=1,prev=0)=>({type:'send',op,id,seq,prev,loss:'clean'}), R=(op,id,result,seq=1,prev=0)=>[S(op,id,seq,prev),result], F=(id,result)=>[R('intent',id,result),[{type:'commit',id},'committed'],[{type:'ack',id},'acknowledged']], C=id=>[R('query',id,'unseen'),R('cancel',id,'cancelled')];\n presets.priority23=[R('observe',24,'observed'),R('observe',23,'observed'),R('apply',23,'applied'),...F(23,'applied'),...C(24),...F(24,'cancelled'),R('release',24,'released')];\n presets.priority24=[R('observe',23,'observed'),R('observe',24,'observed'),R('apply',24,'applied'),...C(23),...F(23,'cancelled'),...F(24,'applied'),R('release',24,'released')];\n presets.reacquire=[R('observe',24,'observed'),R('observe',23,'observed'),R('apply',23,'applied'),...F(23,'applied'),[{type:'reopen'},'simulated world reopened'],R('query',24,'unseen'),R('replace',24,'observed',2,1),R('apply',24,'applied',2,1),...F(24,'applied'),R('release',24,'released')];\n function load(){if(held||busy)return;")
    out=s.encode();new=sha(out);newlb=lb.replace(DIALOGUE.encode(),new.encode());f.write_bytes(out);l.write_bytes(newlb)
    return {'dialogue_sha256':new,'launcher_sha256':sha(newlb)}
