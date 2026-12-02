"""Refs #456/#512: read-only chronological Situated Interaction acoustic replay."""
import argparse, base64, hashlib, html, importlib.util, pathlib, struct
P = pathlib.Path
spec = importlib.util.spec_from_file_location('paired', P(__file__).with_name('paired-replay.py'))
paired = importlib.util.module_from_spec(spec)
spec.loader.exec_module(paired)
H = html.escape
require = paired.require

def read_session(export, root):
    root = P(root).absolute()
    require(root.is_dir() and not root.is_symlink(), 'invalid session directory')
    lock = P(str(root)+'.dialogue072.lock')
    require(not lock.exists() and not lock.is_symlink(), 'session locked; close normally first')
    require(P(export).stat().st_size <= 4_000_000, 'export too large')
    raw = P(export).read_bytes()
    s = paired.strict_json(raw); rows = s['trace']; records = {}
    require(s['requester']['schema'] == s['evaluator']['schema'] == 71 and 0 < len(rows) <= 64, 'unsupported trace')
    require(paired.same(rows[-1]['requester'], s['requester']) and paired.same(rows[-1]['evaluator'], s['evaluator']), 'final snapshot mismatch')
    for n,t in enumerate(rows,1):
        require(type(t['n']) is int and t['n'] == n, 'nonsequential trace')
        slots = t['slots']; wire = t['wireSamples']; names = t['wavs']
        require(type(slots) is int and slots in (0,1,2) and type(wire) is int and wire == slots*49280, 'wire accounting mismatch')
        require(set(names) == ({'tx','rx','cue'} if slots else {'cue'}), 'recording inventory mismatch')
        for name in ('tx','rx','cue'):
            if name not in names: continue
            w = names[name]; count = w['samples']; f = root / f'{n:02d}-{name}.wav'
            require(type(count) is int and (count == wire if name != 'cue' else count in (1920,3840,5760)), 'sample count mismatch')
            require(f.is_file() and not f.is_symlink() and f.resolve().parent == root.resolve(), 'invalid recording path')
            require(f.stat().st_size == 44+2*count, 'recording size mismatch')
            b = f.read_bytes(); require(paired.digest(b) == w['sha256'], 'recording digest mismatch')
            header = struct.pack('<4sI4s4sIHHIIHH4sI',b'RIFF',len(b)-8,b'WAVE',b'fmt ',16,1,1,16000,32000,2,16,b'data',2*count)
            require(b[:44] == header, 'noncanonical PCM header')
            records[n,name] = (b,struct.unpack('<'+str(count)+'h',b[44:]))
    require({f.name for f in root.glob('*.wav')} == {f'{n:02d}-{name}.wav' for n,name in records}, 'extra/missing WAV')
    return s,records,paired.digest(raw)

def render(data):
    s,records,digest = data
    out = ['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; script-src \'unsafe-inline\'; media-src data:"><title>MHAC dialogue replay — HOLD</title><style>body{font:16px system-ui;max-width:1100px;margin:24px auto;padding:0 16px;color:#202a32;background:#f7f8fa}article,section{background:white;border:1px solid #ccd2d8;padding:16px;margin:12px 0;border-radius:8px}h1{font-size:1.8rem}h2{font-size:1.25rem}h3{font-size:1rem}svg,audio{width:100%}svg{background:#eef2f4}pre{white-space:pre-wrap;overflow-wrap:anywhere}.tracks{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}button{padding:8px;margin:4px}nav{position:sticky;top:0;background:#f7f8fa;padding:8px;border-bottom:1px solid #ccd2d8}.evaluator{border-left:3px solid #966438;padding-left:12px}</style><h1>Situated Interaction — chronological acoustic replay</h1><p>Draft/HOLD · Synthetic sessions · This is supplied-byte correspondence, not authentication, a human experiment or proof of complete persistence. Use low device volume. No autoplay or normalization.</p>']
    out.append(f'<p>{len(s["trace"])} actions · {len(records)} recordings · {sum(t["wireSamples"] for t in s["trace"])/16000:.3f} s charged wire time. Export SHA-256: <code>{digest}</code></p><nav><button id="stop">Stop all audio</button><label><input id="show" type="checkbox"> Show evaluator-only world state</label></nav><p>TX/RX contain concatenated request and reply slots (when present), not a single endpoint microphone. RX includes modeled erasures. Local cues are feedback motifs, not decoded acoustic evidence.</p>')
    elapsed = 0
    for t in s['trace']:
        n = t['n']; a=t['action']; q=t['requester']; e=t['evaluator']; wire=t['wireSamples']; end=elapsed+wire
        out.append(f'<article id="step-{n}"><h2>{n:02d} · {H(str(a.get("op",a["type"])))} · intent {H(str(a.get("id","—")))}</h2><p>Requester result: <strong>{H(t["result"])}</strong> · {H(t["kind"])} · channel {H(str(a.get("loss","local only")))}</p><p>Charged interval {elapsed/16000:.3f}–{end/16000:.3f} s · {t["slots"]} wire slots. Local effects: {H(str(q["app"]["effects"]))}; application prefix: {H(str(q["app"]["floor"]))}; confirmed release: {H(str(q["releaseConfirmed"]))}; last report: {H(str(q["knowledge"]))}.</p>')
        out.append(f'<div class="evaluator" hidden>Evaluator only: {H(str(t["remoteEvaluator"]))}; remote effects {H(str(e["effects"]))}; remote release floor {H(str(e["releaseFloor"]))}. Not requester knowledge.</div><div class="tracks">')
        for name,label in [('tx','Emitted PCM (both directions)'),('rx','Captured PCM (both directions)'),('cue','Local feedback motif')]:
            if (n,name) not in records: continue
            b,samples = records[n,name]; peak=max(map(abs,samples))
            out.append(f'<section><h3>{label}</h3><p>{len(samples)/16000:.3f} s · peak {peak}/32768</p>'+paired.waveform(samples)+f'<audio controls preload="none" aria-label="Step {n} {name}" src="data:audio/wav;base64,{base64.b64encode(b).decode()}"></audio></section>')
        out.append('</div></article>');elapsed=end
    out.append('<script>const players=[...document.querySelectorAll("audio")];for(const a of players){a.volume=.12;a.addEventListener("play",()=>{for(const b of players)if(b!==a)b.pause()})}document.getElementById("stop").onclick=()=>players.forEach(a=>a.pause());document.getElementById("show").onchange=e=>document.querySelectorAll(".evaluator").forEach(x=>x.hidden=!e.target.checked);</script></html>')
    return '\n'.join(out)

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('export','session','output'):p.add_argument(name,type=P)
    a=p.parse_args(); report=render(read_session(a.export,a.session))
    with a.output.open('x',encoding='utf-8',newline='\n') as f:f.write(report)
