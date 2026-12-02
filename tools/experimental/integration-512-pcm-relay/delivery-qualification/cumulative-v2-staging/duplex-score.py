"""MHAC #512/#456: matched duplex packet counterpoint. Artistic only, not wire evidence."""
import argparse, base64, hashlib, importlib.util, json, pathlib, subprocess, wave

P = pathlib.Path
SR, SLOT = 16000, 49280
MODES = ('clean', 'request', 'reply')
PINS = {
    'music/packet-score.js': '1fe1fafdc5123fe26f6363b5a34bb79589deb6f5e5831a20ee2a3809a33b4050',
    'music/packet-score.html.in': '1bb8bd821570ec8dba304001033823323463e462b22be2410a2a6dd6ef4b70e4',
    'music/clip-editor.html': '97a1f167ea6e8264a1414ef5566f9153d0a77506be006b461da68e230afa1828',
    'labs/erasure-replay.py': 'b6a76e1e24455aab14b5d12ae1b6996004e29e4bda37fbe431a3b2c628abc098',
    'labs/dialogue-replay.py': '038c4db3dbbdb2199d4802422e76b036bdfe81e298540ef6a18859a016e55213',
    'labs/paired-replay.py': '8de754f9dd3b2492394d5808d32cf2559743491f5304e3c7923ab3cea790d7a6',
}

def sha(b): return hashlib.sha256(b).hexdigest()
def require(ok, msg):
    if not ok: raise ValueError(msg)
def safe(v): return json.dumps(v, separators=(',', ':')).replace('<', '\\u003c')

def build(root, out):
    root = root.resolve()
    for name, digest in PINS.items():
        require(sha((root/name).read_bytes()) == digest, 'Dependency changed: '+name)
    spec = importlib.util.spec_from_file_location('erasure', root/'labs/erasure-replay.py')
    mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    cases = mod.load(root/'labs/erasure')
    bank, scores, offsets = {}, {}, {}
    # Select a fixed energetic fragment from CLEAN emitted PCM, never from the condition being scored.
    for n in range(1, 4):
        for slot in range(2):
            a = cases['clean'][1][n, 'tx'][1][slot*SLOT:(slot+1)*SLOT]
            width = 6400
            start = max(range(0, SLOT-width+1, 800), key=lambda i: sum(x*x for x in a[i:i+width]))
            offsets[n, slot] = (slot*SLOT+start)/SR
    for mode in MODES:
        state, recordings, trace_sha = cases[mode]
        events = []
        for t in state['trace']:
            n = t['n']; beat = (n-1)*4
            for role in ('tx', 'rx', 'cue'):
                raw, samples = recordings[n, role]
                key = f'{mode}-{n:02}-{role}'
                bank[key] = dict(path=f'labs/erasure/{mode}/session/{n:02}-{role}.wav', sha256=sha(raw), frames=len(samples), pcm=base64.b64encode(raw[44:]).decode(), trace_sha256=trace_sha)
                if role == 'cue':
                    events.append([key, beat+3, 0, .10, 1, .24, 0]); continue
                pan = -1 if role == 'tx' else 1
                for slot in range(t['slots']):
                    off = offsets[n, slot]
                    # Identical score geometry for existing slots; absent reply has no event.
                    events.extend([[key, beat+slot*1.5, off, .24, 1, .35, pan],
                                   [key, beat+slot*1.5+.75, off, .18, 1.5 if slot == 0 else .75, .25, pan]])
        scores[mode] = dict(version=1, bpm=100, beats=12, events=events)
    out.mkdir(parents=True, exist_ok=False)
    for name, obj in [('bank.json',bank), ('scores.json',scores)]:
        (out/name).write_text(safe(obj), encoding='utf-8')
    template = (root/'music/packet-score.html.in').read_text(encoding='utf-8')
    page = template.replace('/*ENGINE*/',(root/'music/packet-score.js').read_text(encoding='utf-8')).replace('/*BANK*/',safe(bank)).replace('/*PRESETS*/',safe(scores))
    page = page.replace('</html>',(root/'music/clip-editor.html').read_text(encoding='utf-8')+'</html>')
    page = page.replace('<h1>Packet score / acoustic composition</h1>', '<h1>Duplex counterpoint</h1><p>Left = emitted, right = captured, centre = local feedback. Three matched dialogues; each action occupies four beats. A missing reply has no clips; an erased reply has a silent captured clip. Artistic comparison only.</p>')
    (out/'duplex.html').write_text(page, encoding='utf-8')
    js = """const fs=require('fs'),P=require(process.argv[1]),root=process.argv[2];
const bank=Object.fromEntries(Object.entries(JSON.parse(fs.readFileSync(root+'/bank.json'))).map(([k,v])=>[k,P.pcm(Buffer.from(v.pcm,'base64'))]));
const scores=JSON.parse(fs.readFileSync(root+'/scores.json'));let receipt={};
for(const [name,s] of Object.entries(scores)){const r=P.render(s,bank),again=P.render(s,bank);if(!Buffer.from(r.wav).equals(Buffer.from(again.wav))||r.scale!==1)throw Error('Nondeterminism or unequal gain scaling');fs.writeFileSync(root+'/'+name+'.wav',r.wav);receipt[name]={frames:r.frames,events:s.events.length,peak:r.peak,scale:r.scale};}console.log(JSON.stringify(receipt));"""
    receipt = json.loads(subprocess.check_output(['node','-e',js,str(root/'music/packet-score.js'),str(out.resolve())],text=True))
    audio = {}
    for mode in MODES:
        b = (out/(mode+'.wav')).read_bytes()
        with wave.open(str(out/(mode+'.wav')), 'rb') as w:
            require((w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getnframes()) == (2,2,SR,115200),'Invalid rendered WAV')
            audio[mode] = w.readframes(w.getnframes())
        receipt[mode]['sha256'] = sha(b)
    def segment(mode, a, b, channel=None):
        raw = audio[mode][round(a*.6*SR)*4:round(b*.6*SR)*4]
        return raw if channel is None else b''.join(raw[i+channel*2:i+channel*2+2] for i in range(0,len(raw),4))
    def nonzero(raw): return any(raw)
    require(segment('clean',0,4)==segment('request',0,4)==segment('reply',0,4),'Common opening differs')
    require(segment('clean',4,5.5,0)==segment('request',4,5.5,0)==segment('reply',4,5.5,0),'Emitted request differs')
    require(not nonzero(segment('request',4,5.5,1)) and nonzero(segment('reply',4,5.5,1)),'Request capture mismatch')
    require(nonzero(segment('reply',5.5,7,0)) and not nonzero(segment('reply',5.5,7,1)),'Reply-erased stereo mismatch')
    require(not nonzero(segment('request',5.5,7)) and nonzero(segment('clean',5.5,7,1)),'Absent/clean reply mismatch')
    require(segment('request',7,8)==segment('reply',7,8),'Uncertainty motif differs')
    receipt['checks'] = ['matched opening','identical emitted APPLY request','request erasure stereo','reply erasure stereo','absent versus clean reply','identical uncertainty motifs','deterministic render without normalization']
    (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')

if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('root',type=P);p.add_argument('output',type=P);a=p.parse_args();build(a.root,a.output)
