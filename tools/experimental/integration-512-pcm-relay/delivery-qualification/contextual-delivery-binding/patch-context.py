"""Add explicit local delivery identity binding to the pinned composer, in a disposable copy only."""
import hashlib,pathlib
EXPECTED='94c7a9cf3fd2c0ca6a00a2d3033d0f5415d1f3df82ac5e25c1abf424f4b2e60f'
LAUNCH='1861abc26c7f09756caec09243b55aefce16aaacf32e6a93756229d5f1ec9e44'
def digest(b):return hashlib.sha256(b).hexdigest()
def patch(runtime):
    d=pathlib.Path(runtime)/'cumulative-v2-staging'
    f=d/'dialogue-072-revision-fence.cjs';l=d/'launch-v2.cjs'
    b=f.read_bytes();lb=l.read_bytes()
    if digest(b)!=EXPECTED or digest(lb)!=LAUNCH:raise ValueError('Unexpected input pin')
    s=b.decode();old="if(!d)throw Error('No pending application delivery');result=";new="if(!d)throw Error('No pending application delivery');if(a.id!==d.id)throw Error('Local delivery identity mismatch');result="
    if s.count(old)!=1:raise ValueError('Mutation anchor')
    s=s.replace(old,new);old="'No pending application delivery','intent'";new="'No pending application delivery','Local delivery identity mismatch','intent'"
    if s.count(old)!=1:raise ValueError('Refusal anchor')
    s=s.replace(old,new)
    # Keep explicit selected target rather than silently selecting a different pending intent.
    old="$('requester').textContent=JSON.stringify(v.requester,null,2);"
    new="for(const op of ['commit','ack']){const b=document.querySelector('[data-local='+op+']');const d=q.app.delivery;b.textContent=(op==='commit'?'Commit':'Acknowledge')+' local delivery'+(d?' (pending '+d.id+')':' (none pending)');} "+old
    if s.count(old)!=1:raise ValueError('UI anchor')
    s=s.replace(old,new);out=s.encode();f.write_bytes(out);l.write_bytes(lb.replace(EXPECTED.encode(),digest(out).encode()));return {'dialogue_sha256':digest(out),'launcher_sha256':digest(l.read_bytes())}
