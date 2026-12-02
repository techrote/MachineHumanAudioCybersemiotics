"""Refs #456/#512. Guided fixed witness path; no protocol or storage changes."""
import hashlib, json, pathlib, shutil, sys

P=pathlib.Path
sha=lambda b:hashlib.sha256(b).hexdigest()
OLD='c3061d912891e389b984b304ea25e0a19be913821b63e773ac940443d38e56bb'
LAUNCH='aeee3f538b74c6cb1c51b23cb125a36e8f70fdad1adce5027bafdf619d1d51a7'

def send(op,id=23,loss='clean'):
    return dict(type='send',op=op,id=id,seq=1,prev=0,loss=loss)

PLAN=[
    [send('observe'),'observed','Observe intent 23. Establish a correlated observation before applying.'],
    [send('apply',loss='reply'),'unknown: no authenticated reply','Apply intent 23 with its reply erased. Silence is not evidence of failure.'],
    [send('skip',24),'skipped','Skip intent 24 to fill the bounded remote window.'],
    [send('skip',25),'window','Attempt to skip intent 25. Inspect the WINDOW refusal.'],
    [send('intent'),'applied','Enquire about intent 23, rather than executing it again.'],
    [dict(type='commit',id=23),'committed','Commit the recovered local delivery. This is a separate local operation.'],
    [dict(type='ack',id=23),'acknowledged','Acknowledge the committed delivery; this does not establish remote release.'],
    [send('release',loss='reply'),'unknown: no authenticated reply','Send RELEASE 23 with its reply erased. Local acknowledgement is not release confirmation.'],
    [send('release'),'released','Deliberately enquire again using the existing idempotent RELEASE operation.'],
    [send('skip',25),'skipped','Skip intent 25 again after confirmed release; compare with the earlier WINDOW refusal.'],
]

def once(s,a,b):
    if s.count(a)!=1: raise ValueError('unexpected anchor: '+a)
    return s.replace(a,b)

def stage(src,dst):
    src,dst=map(P,(src,dst));d=src/'cumulative-v2-staging'
    dialogue=(d/'dialogue-072-revision-fence.cjs').read_bytes();launcher=(d/'launch-v2.cjs').read_bytes()
    if sha(dialogue)!=OLD or sha(launcher)!=LAUNCH or (d/'Runs-v2').exists() or dst.exists(): raise ValueError('require pinned clean predecessor and new destination')
    s=dialogue.decode()
    panel='<section><h2>Guided experiment: lost reply and confirmed release</h2><p>Optional fixed synthetic scenario. Each step is a separate deliberate action; manual controls remain available below.</p><p id="guideProgress" role="status"></p><p id="guideExplain"></p><pre id="guideCommand"></pre><button id="guideNext" disabled>Run displayed step</button><button id="refreshDesk">Refresh session (read only)</button></section>'
    s=once(s,'<section><h2>Requester dialogue</h2>',panel+'<section><h2>Requester dialogue</h2>')
    js="""const plan=PLAN_DATA;let guideAction=null;
function clearGuide(){guideAction=null;$('guideNext').disabled=true;}
function guide(v){clearGuide();const n=v.trace.length;$('guideProgress').textContent='Session actions: '+n+' / '+v.limit;const prefix=n<=plan.length&&v.trace.every((t,i)=>t.result===plan[i][1]&&Object.keys(t.action).length===Object.keys(plan[i][0]).length&&Object.entries(plan[i][0]).every(([k,x])=>t.action[k]===x));if(!prefix){$('guideExplain').textContent='Session differs from the fixed tutorial. Continue with manual controls or start a new session.';$('guideCommand').textContent='';return;}if(n===plan.length){$('guideExplain').textContent='Tutorial complete. Compare local acknowledgement, authenticated release, recordings and exported trace.';$('guideCommand').textContent='';return;}$('guideExplain').textContent='Step '+(n+1)+' of '+plan.length+': '+plan[n][2];guideAction=plan[n][0];$('guideCommand').textContent=JSON.stringify(guideAction,null,2);$('guideNext').disabled=false;}
$('guideNext').onclick=()=>{if(!held&&!busy&&current&&guideAction)call(guideAction);};$('refreshDesk').onclick=()=>call();
function recordingChoices(){const t=current?.trace[+$('record').value-1],s=$('sound');for(const o of s.options)o.disabled=!t?.wavs[o.value];if(!t?.wavs[s.value])s.value=t?.wavs.rx?'rx':t?.wavs.cue?'cue':'';$('listen').disabled=!t?.wavs[s.value];}
""".replace('PLAN_DATA',json.dumps(PLAN,separators=(',',':')))
    s=once(s,'function clearAudio(){',js+'function clearAudio(){')
    s=once(s,'held=true;current=null;clearAudio();','held=true;current=null;clearGuide();clearAudio();')
    s=once(s,'if(held)return;clearAudio();current=v;','if(held)return;clearAudio();const priorLatest=current?.trace.length;current=v;guide(v);')
    s=once(s,"s.value=old||String(v.trace.length);if(!s.value)s.value=String(v.trace.length);}","s.value=(!old||Number(old)===priorLatest)?String(v.trace.length):old;if(!s.value)s.value=String(v.trace.length);recordingChoices();}")
    s=once(s,'busy=true;try{const res=await fetch','busy=true;clearGuide();try{const res=await fetch')
    s=once(s,"$('record').onchange=clearAudio;$('sound').onchange=clearAudio;","$('record').onchange=()=>{if(held)return;clearAudio();recordingChoices();};$('sound').onchange=()=>{if(held)return;clearAudio();recordingChoices();};")
    # Keep the legacy exact export and server behavior unchanged.
    b=s.encode();l=once(launcher.decode(),OLD,sha(b)).encode()
    shutil.copytree(src,dst);out=dst/'cumulative-v2-staging'
    (out/'dialogue-072-revision-fence.cjs').write_bytes(b);(out/'launch-v2.cjs').write_bytes(l)
    return {'dialogue':sha(b),'launcher':sha(l),'predecessor':OLD}

if __name__=='__main__': print(json.dumps(stage(*sys.argv[1:]),indent=2))
