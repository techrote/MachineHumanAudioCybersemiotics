"""Build an offline artistic packet sequencer from a pinned MHAC capture ZIP."""
import argparse, base64, hashlib, io, json, pathlib, wave, zipfile

PIN = '27bea081ee691c0495b731065bb8d0a14984512713a799259c998939aa3119cc'
SOURCES = {
    'open-erased': 'pair/confirm/session/job-1-attempt-1/1-forward.wav',
    'open-repair': 'pair/confirm/session/job-5-attempt-1/1-forward.wav',
    'stopped': 'pair/confirm/session/job-2-attempt-1/1-forward.wav',
    'query': 'pair/confirm/session/job-6-attempt-1/1-forward.wav',
    'answer': 'pair/confirm/session/job-6-attempt-1/1-return.wav',
    'fault': 'pair/data/session/job-6-attempt-1/1-forward.wav',
    'overload': 'pair/data/session/job-7-attempt-1/1-forward.wav',
    'observed-cue': 'composer-captures/reply/01-cue.wav',
    'unknown-cue': 'composer-captures/reply/02-cue.wav',
    'applied-cue': 'composer-captures/reply/03-cue.wav',
    'commit-cue': 'composer-captures/reply/04-cue.wav',
    'ack-cue': 'composer-captures/reply/05-cue.wav',
    'release-cue': 'composer-captures/reply/06-cue.wav',
}

def sha(b): return hashlib.sha256(b).hexdigest()

def build(archive, out):
    raw=archive.read_bytes()
    if sha(raw)!=PIN: raise ValueError('Predecessor archive digest mismatch')
    bank={}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        hashes={p:h for h,p in (line.split('  ',1) for line in z.read('SHA256SUMS').decode().splitlines())}
        for name,path in SOURCES.items():
            b=z.read(path)
            if sha(b)!=hashes[path]: raise ValueError('Source hash mismatch: '+path)
            with wave.open(io.BytesIO(b),'rb') as w:
                if (w.getnchannels(),w.getsampwidth(),w.getframerate())!=(1,2,16000): raise ValueError('Unsupported PCM')
                pcm=w.readframes(w.getnframes())
            bank[name]={'path':path,'sha256':sha(b),'frames':len(pcm)//2,'pcm':base64.b64encode(pcm).decode()}
    # Deterministic arrangements: common opening, divergent closing sections.
    common=[]
    for i in range(8):
        common += [[('open-erased' if i==0 else 'open-repair') if i%2==0 else 'stopped',i,0.12*(i%4),0.35,0.5 if i%4==0 else 1,0.45,-0.55], ['observed-cue' if i%2==0 else 'unknown-cue',i+0.5,0,0.2,1,0.6,0.6]]
    a=common[:]; b=common[:]
    for i in range(8,16):
        a += [['query' if i%2==0 else 'answer',i,0.1*(i%4),0.42,0.75,0.5,(-1)**i*0.7],['applied-cue' if i<14 else 'release-cue',i+0.5,0,0.2,1,0.55,0]]
        b += [['fault' if i%2==0 else 'overload',i,0.1*(i%4),0.24,1.5,0.5,(-1)**i*0.7],['unknown-cue',i+0.5,0,0.15,1.25,0.55,0]]
    presets={'Confirmation study':{'version':1,'bpm':104,'beats':16,'events':a},'Throughput study':{'version':1,'bpm':104,'beats':16,'events':b}}
    canon=[]
    for i in range(32):
        if i%4==0: canon.append(['open-repair',i,0.15,1.15,0.5,0.55,-0.7])
        if i%4==2: canon.append(['answer',i,0.4,1.1,0.75,0.5,0.7])
        canon.append([['commit-cue','unknown-cue','ack-cue','release-cue'][i%4],i+0.5,0,0.15,1,0.7,0])
        if i%2==1: canon.append(['fault' if i%4==1 else 'overload',i,0.3,0.28,1.5,0.45,(-1)**(i//2)*0.45])
    presets['Repair canon']={'version':1,'bpm':96,'beats':32,'events':canon}
    root=pathlib.Path(__file__).parent
    out.mkdir(parents=True,exist_ok=True)
    for n,data in [('bank.json',bank),('scores.json',presets)]: (out/n).write_text(json.dumps(data,separators=(',',':')),encoding='utf-8')
    html=(root/'packet-score.html.in').read_text(encoding='utf-8')
    html=html.replace('/*ENGINE*/',(root/'packet-score.js').read_text(encoding='utf-8')).replace('/*BANK*/',json.dumps(bank,separators=(',',':'))).replace('/*PRESETS*/',json.dumps(presets,separators=(',',':')))
    (out/'packet-score.html').write_text(html,encoding='utf-8')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('archive',type=pathlib.Path);p.add_argument('out',type=pathlib.Path);a=p.parse_args();build(a.archive,a.out)
