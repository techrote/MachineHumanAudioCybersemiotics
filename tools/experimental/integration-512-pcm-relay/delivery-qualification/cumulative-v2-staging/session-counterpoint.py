"""MHAC #512/#456: turn a portable dialogue capture into editable duplex musical movements."""
import argparse, base64, hashlib, html, importlib.util, json, pathlib, struct, subprocess, tempfile, zipfile

P = pathlib.Path
SR, SLOT, PAGE = 16000, 49280, 8
PINS = {
    'capture-score.py': 'a4e2d930f04493efd8d583a44e476794934b322a75a9d5c4a5d56c8fa662de4e',
    'packet-score.js': '1fe1fafdc5123fe26f6363b5a34bb79589deb6f5e5831a20ee2a3809a33b4050',
    'packet-score.html.in': '1bb8bd821570ec8dba304001033823323463e462b22be2410a2a6dd6ef4b70e4',
    'clip-editor.html': '97a1f167ea6e8264a1414ef5566f9153d0a77506be006b461da68e230afa1828',
}

def sha(b): return hashlib.sha256(b).hexdigest()
def require(ok, msg):
    if not ok: raise ValueError(msg)
def safe(v): return json.dumps(v, separators=(',', ':'), ensure_ascii=True).replace('<', '\\u003c')
def pcm(v): return struct.unpack('<'+'h'*v['frames'], base64.b64decode(v['pcm']))

def arrange(bank, trace):
    require(1 <= len(trace) <= 32, 'Action count outside 1–32')
    index = {(v['action'], v['role']): k for k, v in bank.items()}
    require(len(index) == len(bank), 'Duplicate recording role')
    scores, rows = {}, []
    for start in range(0, len(trace), PAGE):
        name = f'movement-{start//PAGE+1:02}'
        events = []
        for i, t in enumerate(trace[start:start+PAGE], start+1):
            beat = ((i-1)%PAGE)*4
            slots = t['slots']
            require(t['n'] == i and type(slots) is int and 0 <= slots <= 2 and t['wireSamples'] == slots*SLOT, 'Invalid slot geometry')
            roles = {role for n, role in index if n == i}
            require(roles == ({'tx','rx','cue'} if slots else {'cue'}), 'Missing or extra action recording')
            cue = index[i,'cue']
            require(bank[cue]['frames'] >= 1600, 'Cue too short')
            row = dict(action=i, command=t['action'], result=t['result'], movement=name, beat=beat, slots=[])
            if slots:
                tx, rx = (index[i,r] for r in ('tx','rx'))
                emitted, captured = pcm(bank[tx]), pcm(bank[rx])
                require(len(emitted) == len(captured) == slots*SLOT, 'Wire length mismatch')
                for slot in range(slots):
                    base = slot*SLOT
                    a, b = emitted[base:base+SLOT], captured[base:base+SLOT]
                    # Choose only from emitted energy, then use the exact same window for both roles.
                    off = max(range(0,SLOT-6400+1,800), key=lambda j:sum(x*x for x in a[j:j+6400]))
                    offset = (base+off)/SR
                    for key, pan in ((tx,-1),(rx,1)):
                        events.extend([[key,beat+slot*1.5,offset,.24,1,.18,pan],
                                       [key,beat+slot*1.5+.75,offset,.18,1.5 if slot==0 else .75,.12,pan]])
                    row['slots'].append(dict(slot=slot+1, offset_samples=base+off, emitted_nonzero=any(a), captured_nonzero=any(b)))
            events.append([cue,beat+3,0,.10,1,.18,0])
            rows.append(row)
        scores[name] = dict(version=1,bpm=100,beats=4*len(trace[start:start+PAGE]),events=events)
    return scores, rows

def build(root, source, out):
    root, source, out = map(P,(root,source,out))
    for name,digest in PINS.items():
        require(sha((root/name).read_bytes()) == digest, 'Dependency changed: '+name)
    spec=importlib.util.spec_from_file_location('capture',root/'capture-score.py')
    mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    require(source.stat().st_size <= mod.LIMIT, 'Capture exceeds archive bound')
    with tempfile.TemporaryDirectory() as tmp:
        snapshot=P(tmp)/'capture.zip'
        with source.open('rb') as f: raw=f.read(mod.LIMIT+1)
        require(len(raw)<=mod.LIMIT,'Capture exceeds archive bound')
        snapshot.write_bytes(raw)
        bank=mod.capture(snapshot)
        with zipfile.ZipFile(snapshot) as z: trace=json.loads(z.read('export.json'))['trace']
    require(len(bank)<=96 and sum(v['frames'] for v in bank.values())<=8000000,'Bank exceeds capacity')
    scores,rows=arrange(bank,trace)
    out.mkdir(parents=True,exist_ok=False)
    for name,obj in [('bank.json',bank),('scores.json',scores),('actions.json',rows)]:
        (out/name).write_text(safe(obj),encoding='utf-8')
    page=(root/'packet-score.html.in').read_text(encoding='utf-8').replace('/*ENGINE*/',(root/'packet-score.js').read_text(encoding='utf-8')).replace('/*BANK*/',safe(bank)).replace('/*PRESETS*/',safe(scores))
    guide=''.join('<li>'+html.escape(f"{r['movement']} / beat {r['beat']}: action {r['action']} — {r['command'].get('op',r['command'].get('type'))}; {r['result']}; {len(r['slots'])} recorded slots")+'</li>' for r in rows)
    page=page.replace('<h1>Packet score / acoustic composition</h1>','<h1>Session counterpoint</h1><p>Emitted left, captured right, local motifs centre. Eight actions per editable movement. Original slots remain absent or silent as captured; fragment offsets are derived from the emitted signal. Not a matched-condition experiment unless separately controlled.</p><details><summary>Action to movement index</summary><ol>'+guide+'</ol></details>')
    page=page.replace('</html>',(root/'clip-editor.html').read_text(encoding='utf-8')+'</html>')
    (out/'session-counterpoint.html').write_text(page,encoding='utf-8')
    js="""const fs=require('fs'),P=require(process.argv[1]),root=process.argv[2];
const bank=Object.fromEntries(Object.entries(JSON.parse(fs.readFileSync(root+'/bank.json'))).map(([k,v])=>[k,P.pcm(Buffer.from(v.pcm,'base64'))]));
const scores=JSON.parse(fs.readFileSync(root+'/scores.json'));let receipt={},parts=[];
for(const [name,s] of Object.entries(scores)){const r=P.render(s,bank),again=P.render(s,bank);if(!Buffer.from(r.wav).equals(Buffer.from(again.wav))||r.scale!==1)throw Error('Nondeterminism or gain scaling');fs.writeFileSync(root+'/'+name+'.wav',r.wav);parts.push(Buffer.from(r.wav));receipt[name]={frames:r.frames,events:s.events.length,peak:r.peak,scale:r.scale};}
const payload=Buffer.concat(parts.map(p=>p.subarray(44))),header=Buffer.from(parts[0].subarray(0,44));header.writeUInt32LE(36+payload.length,4);header.writeUInt32LE(payload.length,40);fs.writeFileSync(root+'/complete.wav',Buffer.concat([header,payload]));console.log(JSON.stringify(receipt));"""
    receipt=json.loads(subprocess.check_output(['node','-e',js,str((root/'packet-score.js').resolve()),str(out.resolve())],text=True))
    for name in receipt: receipt[name]['sha256']=sha((out/(name+'.wav')).read_bytes())
    result=dict(capture_sha256=sha(raw),actions=len(rows),sources=len(bank),movements=receipt,complete_sha256=sha((out/'complete.wav').read_bytes()),claim='Artistic transformation; supplied-byte consistency, not authentication or human evidence.')
    (out/'receipt.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('music','capture','output'): p.add_argument(n,type=P)
    a=p.parse_args(); print(json.dumps(build(a.music,a.capture,a.output),indent=2))
