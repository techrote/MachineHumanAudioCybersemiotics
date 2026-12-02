"""MHAC #512/#456: offline capture-to-art bank adapter, not protocol evidence."""
import argparse, base64, hashlib, io, json, pathlib, re, wave, zipfile

LIMIT = 32 * 1024 * 1024

def digest(b): return hashlib.sha256(b).hexdigest()

def capture(path):
    if path.stat().st_size > LIMIT: raise ValueError('Archive too large')
    raw = path.read_bytes(); key = digest(raw)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        entries = z.infolist(); names = [e.filename for e in entries]
        if len(names) != len(set(names)) or len(names)>200 or sum(e.file_size for e in entries)>LIMIT:
            raise ValueError('Invalid archive inventory or size')
        if any(not re.fullmatch(r'[A-Za-z0-9_.-]+', n) or n in ('.','..') for n in names):
            raise ValueError('Unexpected archive path')
        files = {n:z.read(n) for n in names}
    hashes = {}
    for line in files['SHA256SUMS'].decode().splitlines():
        h,n = line.split('  ',1)
        if n in hashes or not re.fullmatch('[0-9a-f]{64}',h): raise ValueError('Invalid manifest')
        hashes[n]=h
    if set(hashes) != set(files)-{'SHA256SUMS'} or any(digest(files[n])!=h for n,h in hashes.items()):
        raise ValueError('Manifest mismatch')
    meta=json.loads(files['capture.json']); export=json.loads(files['export.json']); trace=export['trace']
    if meta['schema']!='mhac-closed-capture-1' or export['requester']['schema']!=71 or not 1<=len(trace)<=32 or meta['actions']!=len(trace):
        raise ValueError('Unsupported capture')
    bank={}; expected=set(); charged=0
    for i,t in enumerate(trace,1):
        if t['n']!=i or type(t['wireSamples']) is not int or t['wireSamples']<0: raise ValueError('Invalid trace')
        charged+=t['wireSamples']
        if not set(t['wavs']) <= {'tx','rx','cue'}: raise ValueError('Unknown recording role')
        for role,record in sorted(t['wavs'].items()):
            name=f'{i:02}-{role}.wav'; expected.add(name); b=files[name]
            if record['sha256']!=digest(b): raise ValueError('Trace recording hash mismatch')
            with wave.open(io.BytesIO(b),'rb') as w:
                if (w.getnchannels(),w.getsampwidth(),w.getframerate(),w.getcomptype())!=(1,2,16000,'NONE'): raise ValueError('Unsupported PCM')
                frames=w.getnframes(); pcm=w.readframes(frames)
            if frames!=record['samples'] or len(pcm)!=2*frames or not 1<=frames<=192000: raise ValueError('Recording length mismatch')
            bank[f'cap-{key[:16]}-{name[:-4]}']={'path':name,'sha256':digest(b),'frames':frames,'pcm':base64.b64encode(pcm).decode(),'capture_sha256':key,'role':role,'action':i}
    if expected!={n for n in files if n.lower().endswith('.wav')} or len(bank)!=meta['recordings'] or charged!=meta['charged_samples'] or not bank:
        raise ValueError('Capture inventory/accounting mismatch')
    return bank

def build(base, captures, out):
    bank_bytes=(base/'bank.json').read_bytes(); score_bytes=(base/'scores.json').read_bytes()
    if digest(bank_bytes)!='ae5cde4d3a7d0e5403a04f0cb8223100d6b6efc180983b8de2d1c89570be1c17' or digest(score_bytes)!='31fb518e4cd236e7dcf626e82966ab29ae5125fb7e0e87ebb3bd04b37084cbf1': raise ValueError('Pinned base bank/score mismatch')
    bank=json.loads(bank_bytes); scores=json.loads(score_bytes)
    if not 1<=len(captures)<=4: raise ValueError('Supply 1–4 capture ZIPs')
    for path in captures:
        extra=capture(path)
        if set(bank)&set(extra): raise ValueError('Duplicate capture bank')
        bank.update(extra)
        events=[]
        for j,(name,v) in enumerate(extra.items()):
            if j>=32: break
            duration=min(.24,v['frames']/16000)
            if duration>=.02: events.append([name,j//2+(j%2)*.5,0,duration,1,.55,-.65 if v['role']=='tx' else .65 if v['role']=='rx' else 0])
        scores['Capture '+next(iter(extra.values()))['capture_sha256'][:16]]={'version':1,'bpm':110,'beats':max(2,(len(events)+1)//2+1),'events':events}
    if len(bank)>109 or sum(v['frames'] for v in bank.values())>8000000: raise ValueError('Bank exceeds bounded capacity')
    root=pathlib.Path(__file__).parent
    html=(root/'packet-score.html.in').read_text(encoding='utf-8')
    def safe(obj): return json.dumps(obj,separators=(',',':')).replace('<','\\u003c')
    html=html.replace('/*ENGINE*/',(root/'packet-score.js').read_text(encoding='utf-8')).replace('/*BANK*/',safe(bank)).replace('/*PRESETS*/',safe(scores))
    html=html.replace('</html>',(root/'clip-editor.html').read_text(encoding='utf-8')+'</html>')
    out.mkdir(parents=True,exist_ok=False)
    for name,obj in [('bank.json',bank),('scores.json',scores)]: (out/name).write_text(safe(obj),encoding='utf-8')
    (out/'capture-score.html').write_text(html,encoding='utf-8')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('base',type=pathlib.Path);p.add_argument('out',type=pathlib.Path);p.add_argument('captures',nargs='+',type=pathlib.Path);a=p.parse_args();build(a.base,a.captures,a.out)
