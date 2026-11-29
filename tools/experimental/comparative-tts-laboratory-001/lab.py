#!/usr/bin/env python3
"""Offline evidence importer; never executes downloaded code or flashes hardware."""
import argparse, csv, hashlib, html, io, json, random, re, stat, wave, zipfile
from pathlib import Path, PurePosixPath
import numpy as np
ROOT=Path(__file__).resolve().parent

def sha(b): return hashlib.sha256(b).hexdigest()
def require(ok, msg):
    if not ok: raise ValueError(msg)
def safe(z):
    seen=set(); total=0
    for i in z.infolist():
        n=i.filename; p=PurePosixPath(n); key=n.rstrip('/').casefold()
        require(n and not p.is_absolute() and '\\' not in n and ':' not in n and all(x not in ('','..','.') for x in n.rstrip('/').split('/')) and not any(x.rstrip(' .')!=x or x.split('.')[0].upper() in {'CON','PRN','AUX','NUL',*(f'COM{i}' for i in range(1,10)),*(f'LPT{i}' for i in range(1,10))} for x in p.parts),'unsafe path: '+n)
        require(key not in seen and not stat.S_ISLNK(i.external_attr>>16) and not (i.flag_bits & 1),'duplicate/link/encrypted: '+n)
        seen.add(key); total+=i.file_size
        require(i.file_size<=128*1024*1024 and total<=512*1024*1024,'archive limit')
    require(z.testzip() is None,'CRC error')
def verified(z,n,d): require(sha(z.read(n))==d.lower(),'hash mismatch: '+n)
def verify_payload(z,i):
    names=set(z.namelist()); checked=0
    if 'media.sha256' in names:
        for line in z.read('media.sha256').decode().splitlines():
            d,n=line.split(maxsplit=1);verified(z,n,d);checked+=1
    if 'receipt.json' in names:
        r=json.loads(z.read('receipt.json'))
        for n,v in r.get('files',{}).items(): verified(z,n,v['sha256']);checked+=1
        for e,v in r.get('engines',{}).items():
            for j,row in enumerate(v['renders']): verified(z,f'{e}-{j:02d}.wav',row['sha256']);checked+=1
            for row in v['comparative_renders']: verified(z,f'{e}-cmp-{row["id"]}.wav',row['sha256']);checked+=1
    if 'audio.json' in names:
        for n,v in json.loads(z.read('audio.json')).items():verified(z,n,v['sha256']);checked+=1
    if 'validation/package-sha256.txt' in names:
        d,n=z.read('validation/package-sha256.txt').decode().split();verified(z,n,d);checked+=1
        with zipfile.ZipFile(io.BytesIO(z.read(n))) as inner: safe(inner)
    expected={15284913996:('source-revision.txt','16f03114e053a3a3e838a743da4855fe0f0c6573'),15285810149:('pins.txt','candidate=16f03114e053a3a3e838a743da4855fe0f0c6573'),15284555702:('source-receipt.txt','workflow_sha=84a475484e5b86a080b68dd26b7c5727eb0755ce'),15284255669:('source-head.txt','d5bd6a130bb07ab5347f1ca54442b9949fb03b33'),15309962918:('source-revision.txt','915e8272029f8b5a2cd9aa4d36b7fe8ed9a49469')}
    if i in expected:
        n,s=expected[i];require(s in z.read(n).decode().splitlines(),'source receipt mismatch')
    return checked

def decode(b):
    with wave.open(io.BytesIO(b),'rb') as w:
        sr,ch,frames=w.getframerate(),w.getnchannels(),w.getnframes(); require(w.getsampwidth()==2 and ch in (1,2) and 8000<=sr<=192000 and frames>0,'unsupported/empty WAV')
        raw=w.readframes(frames); require(len(raw)==2*ch*frames,'truncated PCM')
    return sr,np.frombuffer(raw,dtype='<i2').reshape(-1,ch)
def metrics(b):
    sr,q=decode(b); x=q.astype(np.float64)/32768; mono=x.mean(axis=1); peak=float(np.max(np.abs(x)));rms=float(np.sqrt(np.mean(x*x)))
    active=np.any(q!=0,axis=1); nz=np.flatnonzero(active); tail=(len(q)-1-int(nz[-1]))/sr if len(nz) else len(q)/sr
    # 40 ms Hann-window spectral summaries; F0 candidate only, not a voicing oracle.
    n=max(256,round(sr*.04)); hop=n//2; spectra=[]; pitch=[]; env=[]; freq=np.fft.rfftfreq(n,1/sr); window=np.hanning(n)
    for pos in range(0,len(mono)-n+1,hop):
        y=mono[pos:pos+n]; r=float(np.sqrt(np.mean(y*y)));env.append(round(r,6))
        if r<1e-4: pitch.append(None);continue
        p=np.abs(np.fft.rfft((y-y.mean())*window))**2;spectra.append(p)
        a=np.fft.irfft(np.abs(np.fft.rfft(y-y.mean(),2*n))**2,2*n)[:n];lo=max(1,sr//500);hi=min(n-1,sr//70)
        k=lo+int(np.argmax(a[lo:hi+1]));pitch.append(round(sr/k,2) if a[0]>0 and a[k]/a[0]>=.6 else None)
    s=np.mean(spectra,axis=0) if spectra else np.zeros(len(freq)); total=float(s.sum()); cent=float((s*freq).sum()/total) if total else None
    bands=[float(s[(freq>=a)&(freq<b)].sum()/total) if total else None for a,b in [(0,250),(250,500),(500,1000),(1000,2000),(2000,4000),(4000,sr/2+1)]]
    return dict(sample_rate=sr,channels=q.shape[1],frames=len(q),seconds=len(q)/sr,peak=peak,rms=rms,dc_by_channel=x.mean(axis=0).tolist(),clipped_samples=int(np.count_nonzero((q==32767)|(q==-32768))),all_zero=not bool(len(nz)),exact_zero_tail_seconds=tail,spectral_centroid_hz=cent,spectral_band_power_fraction=bands,analysis_hop_seconds=hop/sr,rms_trajectory=env,f0_candidates_hz=pitch,sha256=sha(b))
def match(b,target=10**(-24/20)):
    sr,q=decode(b);x=q.astype(np.float64);rms=np.sqrt(np.mean(x*x));peak=np.max(np.abs(x));gain=min(1.,32768*target/rms,32767*10**(-3/20)/peak) if rms and peak else 1.
    out=io.BytesIO()
    with wave.open(out,'wb') as w:w.setnchannels(q.shape[1]);w.setsampwidth(2);w.setframerate(sr);w.writeframes(np.rint(x*gain).astype('<i2').tobytes())
    return out.getvalue(),float(gain)
def pcm_wav(sr,q):
    out=io.BytesIO()
    with wave.open(out,"wb") as w:w.setnchannels(q.shape[1]);w.setsampwidth(2);w.setframerate(sr);w.writeframes(q.astype("<i2").tobytes())
    return out.getvalue()
def engine(n):
    return next((e for e in ('voxform','glossolalia','vocalis','phonogrid','microvox','lpc','logos','articulum','chimera','herald') if re.search(r'(^|[/_-])'+e+r'([_.-]|$)',n.lower())),None)
def main():
    p=argparse.ArgumentParser();p.add_argument('archives',type=Path);p.add_argument('output',type=Path);p.add_argument('--audition',action='store_true');p.add_argument('--seed',type=int,default=20261129);a=p.parse_args(); a.output.mkdir(parents=True,exist_ok=False)
    cat=json.loads((ROOT/'catalogue.json').read_text()); corpus=(ROOT/'corpus-baseline.json').read_bytes();require(hashlib.sha1(b'blob '+str(len(corpus)).encode()+b'\0'+corpus).hexdigest()==cat['corpus']['git_blob'],'corpus blob mismatch');items=json.loads(corpus)['items'];ids=[x['id'] for x in items];require(len(ids)==17 and len(set(ids))==17,'corpus ids')
    rows=[];receipts=[];plans={}; missing=[]; media=[]
    artifact_ids=[x["id"] for x in cat["artifacts"]];require(len(set(artifact_ids))==len(artifact_ids),"duplicate artifact id")
    for art in cat['artifacts']:
        i=art['id']; file=a.archives/f'github-actions-artifact-{i}.zip'
        if not file.exists():missing.append(i);continue
        b=file.read_bytes();require(sha(b)==art['sha256'],f'archive hash {i}')
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            safe(z);checks=verify_payload(z,i);receipts.append(dict(id=i,archive_sha256=sha(b),payload_hashes_verified=checks))
            for n in sorted(z.namelist()):
                if n.startswith('plan-') and n.endswith('.json'):plans[n[5:-5]]=json.loads(z.read(n))
                if not n.lower().endswith('.wav'):continue
                e=engine(n);require(e is not None,'unknown engine '+n); raw=z.read(n);row=dict(artifact=i,engine=e,lane=art['lane'],member=n,phrase_id=next((x for x in ids if n.endswith('-cmp-'+x+'.wav')),None),**metrics(raw)); rows.append(row)
                if a.audition:media.append((row,raw))
                if i==15284555702 and n.endswith('-common-corpus.wav'):
                    sr,q=decode(raw); require(sr==24000 and len(q)==17*50400,'CYD fixed-window length')
                    for j,it in enumerate(items):
                        start=j*50400; b=pcm_wav(sr,q[start:start+48000]); derived=dict(artifact=i,engine=e,lane='native-cyd-fixed-window',member=n,phrase_id=it['id'],derived=True,source_sha256=sha(raw),start_frame=start,completion='UNKNOWN: 2-second window; aggregate parser reports 4 truncated',**metrics(b)); rows.append(derived)
                        if a.audition:media.append((derived,b))
    if a.audition:
        # Match only within comparable native corpus/fixture groups. No boost or limiting.
        groups={}
        def group(r):
            if r['phrase_id']:return (r['lane'],r['phrase_id'])
            if r['artifact']==15283807398:return (r['lane'],r['member'].rsplit('-',1)[0])
            return None
        for r,b in media:
            g=group(r)
            if g and r['rms']>0:groups[g]=min(groups.get(g,10**(-24/20)),r['rms'])
        rng=random.Random(a.seed); audio=a.output/'audio';audio.mkdir(exist_ok=True)
        for r,b in media:
            key=f'{rng.getrandbits(96):024x}'; target=groups.get(group(r),10**(-24/20)); matched,g=match(b,target)
            suffix='derived-window' if r.get('derived') else 'raw'; (audio/(key+'-original.wav')).write_bytes(b);(audio/(key+'-matched.wav')).write_bytes(matched)
            r.update(raw_path='audio/'+key+'-original.wav',matched_path='audio/'+key+'-matched.wav',matched_gain=g,matched_target_rms=target,audition_original_kind=suffix)
    oracle=[]
    for it in items:
        if it['mode']!='phonemes' or it['id'] not in plans:continue
        expected=[(re.sub(r'[012]$','',t),int(t[-1]) if t[-1] in '012' else 0) for t in it['payload'].split()];observed=[(u['phone'],u['stress']) for u in plans[it['id']]['units']];oracle.append(dict(id=it['id'],expected=expected,observed=observed,exact=expected==observed))
    report=dict(archive_receipts=receipts,missing_archives=missing,rows=rows,esp_shared_frontend_plans=plans,explicit_oracle=oracle,limitations=['F0 candidates are autocorrelation proxies, not voiced labels; spectral bands are not formant estimates.','No ASR, physical measurements, formal listening or cross-platform numerical equivalence asserted.','Corpus coverage distinct from specimen coverage; nonbaseline WAVs have null phrase_id.'])
    (a.output/'analysis.json').write_text(json.dumps(report,indent=2,allow_nan=False),encoding='utf-8')
    fields=['artifact','engine','lane','member','phrase_id','derived','source_sha256','start_frame','completion','sample_rate','channels','seconds','peak','rms','clipped_samples','all_zero','exact_zero_tail_seconds','spectral_centroid_hz','sha256'];
    with (a.output/'metrics.csv').open('w',encoding='utf-8',newline='') as f:w=csv.DictWriter(f,fields,extrasaction='ignore');w.writeheader();w.writerows(rows)
    if a.audition:
        trials=list(rows);random.Random(a.seed).shuffle(trials); key=[];parts=['<!doctype html><meta charset="utf-8"><title>MHAC offline audition</title><h1>Blinded exploratory audition</h1><p>Local files only. Start at low system volume. Use tab to navigate; no autoplay. Matched copies attenuate only: paired comparable fixtures use the quieter RMS capped at -24 dBFS; other specimens use the cap only. -3 dBFS peak ceiling. CYD derived windows are not complete-utterance claims. No population-level conclusions. Record responses locally.</p>']
        for j,r in enumerate(trials,1):
            key.append(dict(trial=j,engine=r['engine'],member=r['member'],artifact=r['artifact'],phrase_id=r['phrase_id']));parts.append(f'<section data-trial="{j}"><h2>Trial {j}</h2><label>Raw <audio controls preload="none" src="{r["raw_path"]}"></audio></label><label>Matched <audio controls preload="none" src="{r["matched_path"]}"></audio></label><p><label>Transcription <textarea></textarea></label></p>'+''.join(f'<label>{name} (1–5) <input type="number" min="1" max="5"></label> ' for name in ['Comprehensibility','Character','Expressivity','Musical usefulness'])+'</section>')
        parts.append("""<button id="save">Export local responses (JSON)</button><script>document.getElementById('save').onclick=()=>{const rows=[...document.querySelectorAll('section')].map(s=>({trial:Number(s.dataset.trial),transcription:s.querySelector('textarea').value,ratings:[...s.querySelectorAll('input')].map(x=>x.value===''?null:Number(x.value))}));const url=URL.createObjectURL(new Blob([JSON.stringify(rows,null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='audition-responses.json';a.click();URL.revokeObjectURL(url);};</script>""")
        (a.output/'audition.html').write_text('\n'.join(parts),encoding='utf-8');(a.output/'answer-key.json').write_text(json.dumps(key,indent=2),encoding='utf-8')
        named=['<!doctype html><meta charset="utf-8"><title>MHAC named specimen browser</title><h1>Named specimen browser</h1><p>Use this separately from blinded trials. No autoplay. Raw or source-derived window; matched copy is gain-only.</p><label>Filter <input id="filter"></label>']
        for r in rows:
            title=html.escape(r['engine']+' — '+(r['phrase_id'] or r['member'])+' — '+r['lane']); detail=html.escape(json.dumps({k:r.get(k) for k in ('sample_rate','seconds','peak','rms','spectral_centroid_hz','spectral_band_power_fraction','completion','exact_zero_tail_seconds')}))
            trace=r['rms_trajectory']; step=max(1,len(trace)//160); poly=' '.join(f'{i*300/max(1,len(trace[::step])-1):.1f},{65-60*min(1,x):.2f}' for i,x in enumerate(trace[::step])); named.append(f'<section><h2>{title}</h2><audio controls preload="none" src="{r["raw_path"]}"></audio> <audio controls preload="none" src="{r["matched_path"]}"></audio><p>{detail}</p><svg width="300" height="70" viewBox="0 0 300 70" role="img" aria-label="RMS trajectory"><polyline fill="none" stroke="currentColor" points="{poly}"/></svg></section>')
        named.append("<script>document.getElementById('filter').oninput=e=>document.querySelectorAll('section').forEach(s=>s.hidden=!s.querySelector('h2').textContent.toLowerCase().includes(e.target.value.toLowerCase()));</script>");(a.output/'named.html').write_text('\n'.join(named),encoding='utf-8')
    print(f'{len(receipts)} archives; {len(rows)} WAVs; {len(oracle)} explicit plan checks; {len(missing)} missing')
if __name__=='__main__':main()
