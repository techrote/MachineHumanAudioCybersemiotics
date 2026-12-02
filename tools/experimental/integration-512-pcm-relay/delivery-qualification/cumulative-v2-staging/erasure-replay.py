"""Refs #456/#512: matched clean/request/reply erasure, native capture and slot replay."""
import base64, hashlib, html, importlib.util, json, pathlib, re, shutil, struct, subprocess, sys, tempfile, urllib.request
P = pathlib.Path
spec = importlib.util.spec_from_file_location('dialogue', P(__file__).with_name('dialogue-replay.py'))
d = importlib.util.module_from_spec(spec); spec.loader.exec_module(d)
MODES = ('clean', 'request', 'reply')
SLOT = 49280

def capture(runtime, dest, mode):
    with tempfile.TemporaryDirectory() as tmp:
        work = P(tmp)/'runtime'; shutil.copytree(runtime, work)
        proc = subprocess.Popen(['node',str(work/'cumulative-v2-staging/launch-v2.cjs'),'interaction','--new'], stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        try:
            for line in proc.stdout:
                if line.startswith('Session: '): root=P(line.strip()[9:])
                if line.startswith('http://127.0.0.1:'): url=line.strip().rstrip('/'); break
            else: raise RuntimeError('launch failed')
            token=re.search(r'const T="([0-9a-f]{48})"',urllib.request.urlopen(url,timeout=10).read().decode())[1]
            def req(path,rev=0,action=None):
                h={'X-Desk':token,'X-Desk-Revision':str(rev),'Content-Type':'application/json','Origin':url}
                with urllib.request.urlopen(urllib.request.Request(url+path,data=json.dumps(action).encode() if action is not None else None,headers=h),timeout=20) as r: return r.read()
            initial=json.loads(req('/state')); assert not initial['trace']
            (dest/'session').mkdir(parents=True)
            (dest/'initial.json').write_text(json.dumps(initial,indent=2),encoding='utf-8')
            for rev,(op,loss) in enumerate((('observe','clean'),('apply',mode),('intent','clean'))):
                state=json.loads(req('/action',rev,dict(type='send',op=op,id=23,seq=1,prev=0,loss=loss)))
            assert json.loads(req('/state'))==state
            for t in state['trace']:
                for name,w in t['wavs'].items():
                    b=req(f'/audio/{t["n"]}/{name}'); assert hashlib.sha256(b).hexdigest()==w['sha256']
                    (dest/'session'/f'{t["n"]:02d}-{name}.wav').write_bytes(b)
            (dest/'export.json').write_text(json.dumps(state,indent=2),encoding='utf-8')
        finally:
            if proc.poll() is None: proc.stdin.write('stop\n'); proc.stdin.flush(); proc.communicate(timeout=20)
            assert proc.returncode==0
        assert not P(str(root)+'.dialogue072.lock').exists()

def wav(samples):
    n=len(samples)*2
    return struct.pack('<4sI4s4sIHHIIHH4sI',b'RIFF',36+n,b'WAVE',b'fmt ',16,1,1,16000,32000,2,16,b'data',n)+struct.pack('<'+str(len(samples))+'h',*samples)

def load(root):
    cases={m:d.read_session(root/m/'export.json',root/m/'session') for m in MODES}
    base,br,_=cases['clean']; initial=(root/'clean/initial.json').read_bytes()
    for m,(s,r,_) in cases.items():
        d.require((root/m/'initial.json').read_bytes()==initial,'initial state mismatch')
        d.require(len(s['trace'])==3 and s['trace'][0]==base['trace'][0], 'common observation mismatch')
        for i,(op,loss) in enumerate((('observe','clean'),('apply',m),('intent','clean'))):
            d.require(s['trace'][i]['action']==dict(type='send',op=op,id=23,seq=1,prev=0,loss=loss),'unexpected action')
        d.require(all(r[1,k][0]==br[1,k][0] for k in ('tx','rx','cue')),'common recording mismatch')
        expected={'clean':('applied','applied',1),'request':('unknown: no authenticated reply','allocated',0),'reply':('unknown: no authenticated reply','applied',1)}[m]
        d.require((s['trace'][1]['result'],s['trace'][2]['result'],s['trace'][1]['evaluator']['effects'])==expected,'unexpected experiment outcome')
        d.require(s['trace'][2]['evaluator']['effects']==expected[2] and all(t['requester']['app']['effects']==0 for t in s['trace']),'enquiry or local effect mismatch')
        tx,rx=r[2,'tx'][1],r[2,'rx'][1]
        d.require(tx[:SLOT]==br[2,'tx'][1][:SLOT] and any(tx[:SLOT]),'request waveform mismatch')
        if m=='request': d.require(len(tx)==SLOT and not any(rx),'request erasure mismatch')
        else:
            d.require(tx==br[2,'tx'][1] and len(tx)==2*SLOT and rx[:SLOT]==tx[:SLOT],'reply slot mismatch')
            d.require(rx[SLOT:]==(tx[SLOT:] if m=='clean' else (0,)*SLOT),'reply capture mismatch')
    return cases

def render(cases):
    H=html.escape
    out=['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; script-src \'unsafe-inline\'; media-src data:"><title>MHAC slot erasure — HOLD</title><style>body{font:16px system-ui;max-width:1100px;margin:24px auto;padding:0 16px;background:#f6f8fa;color:#202a32}article,section{background:white;border:1px solid #ccd2d8;padding:16px;margin:12px 0;border-radius:8px}svg,audio{width:100%}.tracks{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px}svg{background:#eef2f4}button{padding:8px}nav{position:sticky;top:0;background:#f6f8fa;padding:10px}code{overflow-wrap:anywhere}</style><h1>Where did the silence occur?</h1><p>Draft/HOLD · Matched synthetic dialogue sessions. Each begins with a clean observation, then applies intent 23 under one channel condition, then sends a clean enquiry. No automatic retry. These are modeled erasures, not physical acoustics or human evidence.</p><nav><button id="stop">Stop all</button> <label><input id="show" type="checkbox"> Reveal evaluator-only effects</label></nav><p>Each focused wire slot is 3.080 s, extracted without gain changes from a digest-checked original WAV. Local cues are separate feedback, not evidence. Use low device volume.</p>']
    for mode,(s,r,digest) in cases.items():
        out.append(f'<article><h2>{mode.title()} channel</h2><p>Export SHA-256: <code>{digest}</code></p>')
        for n in (2,3):
            t=s['trace'][n-1]; q=t['requester']; e=t['evaluator']; out.append(f'<h3>{n}. {H(t["action"]["op"])}</h3><p>Requester result: <strong>{H(t["result"])}</strong> · {t["wireSamples"]/16000:.3f} s charged · local effects {q["app"]["effects"]}</p><p class="evaluator" hidden>Evaluator only: {H(str(t["remoteEvaluator"]))}; effects {e["effects"]}</p><div class="tracks">')
            for i,slot in enumerate(('Request','Reply')):
                if i>=t['slots']:
                    out.append('<section><h4>Reply not emitted</h4><p>No reply slot charged; not a silent recorded reply.</p></section>'); continue
                for k,label in (('tx','emitted'),('rx','captured')):
                    samples=r[n,k][1][i*SLOT:(i+1)*SLOT]; b=wav(samples); out.append(f'<section><h4>{slot} {label}</h4><p>{"All zero samples" if not any(samples) else "Nonzero PCM"}</p>'+d.paired.waveform(samples)+f'<audio controls preload="none" aria-label="{mode} step {n} {slot} {label}" src="data:audio/wav;base64,{base64.b64encode(b).decode()}"></audio></section>')
            b,samples=r[n,"cue"]; out.append(f'<section><h4>Local feedback motif</h4><p>Not wire evidence</p>'+d.paired.waveform(samples)+f'<audio controls preload="none" aria-label="{mode} step {n} local cue" src="data:audio/wav;base64,{base64.b64encode(b).decode()}"></audio></section>')
            out.append('</div>')
        out.append('</article>')
    out.append('<script>const a=[...document.querySelectorAll("audio")];for(const p of a){p.volume=.12;p.addEventListener("play",()=>a.forEach(q=>{if(q!==p)q.pause()}))}document.getElementById("stop").onclick=()=>a.forEach(p=>p.pause());document.getElementById("show").onchange=e=>document.querySelectorAll(".evaluator").forEach(x=>x.hidden=!e.target.checked);</script></html>')
    return '\n'.join(out)

if __name__=='__main__':
    if not __debug__: raise SystemExit('assertions required')
    runtime,root,output=map(P,sys.argv[1:]); root.mkdir()
    for mode in MODES: capture(runtime,root/mode,mode)
    cases=load(root)
    with output.open('x',encoding='utf-8',newline='\n') as f: f.write(render(cases))
    print(json.dumps({m:[{k:t[k] for k in ('result','remoteEvaluator','wireSamples')}|{'remoteEffects':t['evaluator']['effects'],'localEffects':t['requester']['app']['effects']} for t in s['trace']] for m,(s,r,h) in cases.items()},indent=2))
