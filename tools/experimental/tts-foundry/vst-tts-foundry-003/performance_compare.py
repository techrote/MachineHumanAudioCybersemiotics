#!/usr/bin/env python3
"""Audit and compare the original actual-module workshop corpus from two Actions ZIPs.
Usage: python performance_compare.py M3.zip candidate.zip output [--audition]
Requires numpy; analysis only, no dependency for plugin operation.
"""
import argparse
import csv
import hashlib
import io
import json
import pathlib
import stat
import struct
import zipfile
import numpy as np

def sha(data):
    return hashlib.sha256(data).hexdigest()

def need(ok, message):
    if not ok:
        raise ValueError(message)

def safe_zip(z):
    seen = set()
    for e in z.infolist():
        p = pathlib.PurePosixPath(e.filename)
        key = e.filename.casefold()
        need(not p.is_absolute() and '..' not in p.parts and '\\' not in e.filename
             and ':' not in e.filename and key not in seen
             and not stat.S_ISLNK(e.external_attr >> 16), 'unsafe member: '+e.filename)
        seen.add(key)
    need(z.testzip() is None, 'CRC failure')

def load(path):
    data = path.read_bytes()
    outer = zipfile.ZipFile(io.BytesIO(data))
    safe_zip(outer)
    names = [n for n in outer.namelist() if n.endswith('.zip')]
    need(len(names) == 1, 'exactly one inner archive')
    raw = outer.read(names[0]); inner = zipfile.ZipFile(io.BytesIO(raw))
    safe_zip(inner)
    need(outer.read('validation/package-sha256.txt').decode().split()[0] == sha(raw), 'inner digest mismatch')
    manifest = json.loads(inner.read('manifest.json'))
    need({e.filename for e in inner.infolist() if not e.is_dir()} == set(manifest) | {'manifest.json'}, 'manifest file set mismatch')
    for name, digest in manifest.items():
        need(sha(inner.read(name)) == digest, 'payload digest mismatch: '+name)
    source = json.loads(inner.read('Provenance/source.json'))
    need(outer.read('source-head.txt').decode().strip() == source['source_sha'], 'source head mismatch')
    receipt = dict(file=path.name, bytes=len(data), outer_sha256=sha(data), inner_sha256=sha(raw),
                   manifest_count=len(manifest), application=source['source_sha'], tree=source['source_tree'],
                   platform=source['platform'], sdk_pins=source['sdk_pins'])
    for n in outer.namelist():
        if n.endswith('-host.txt'):
            receipt[n] = [s for s in outer.read(n).decode(errors='replace').splitlines() if
                          any(m in s for m in ('WORKSHOP_M4_PROCESS_PROFILE','WORKSHOP_M5_RAW_PROFILE',
                                                'WORKSHOP_M5_CONTINUITY_PASS','WORKSHOP_SESSION_STEM_PASS','WORKSHOP_REFINED_STEM_PASS'))]
    return inner, receipt

def wave(data):
    need(data[:4] == b'RIFF' and data[8:12] == b'WAVE', 'not WAVE')
    need(struct.unpack_from('<I', data, 4)[0] == len(data)-8, 'RIFF size')
    pos = 12; fmt = payload = None
    while pos+8 <= len(data):
        tag = data[pos:pos+4]; size = struct.unpack_from('<I', data, pos+4)[0]; pos += 8
        need(pos+size <= len(data), 'invalid WAVE chunk')
        if tag == b'fmt ': fmt = data[pos:pos+size]
        if tag == b'data': payload = data[pos:pos+size]
        pos += size + (size & 1)
    need(fmt is not None and payload is not None and len(fmt) >= 16, 'missing fmt/data')
    need(struct.unpack_from('<HHIIHH',fmt) == (3,2,48000,384000,8,32), 'not raw stereo float32 48kHz')
    need(len(payload)%8==0,'frame alignment')
    x = np.frombuffer(payload, dtype='<f4').reshape(-1,2)
    need(len(x)>0 and np.isfinite(x).all() and np.max(np.abs(x))<=1 and np.any(x!=0),'invalid or silent audio')
    return x.astype(np.float64)

def stats(x):
    d = np.abs(np.diff(x,axis=0)); n=2048; w=np.hanning(n); power=np.zeros(n//2+1)
    for start in range(0,len(x)-n+1,n*64):
        y=x[start:min(len(x),start+n*64)]
        y=y[:len(y)//n*n].reshape(-1,n,2)
        power+=(np.abs(np.fft.rfft(y*w[None,:,None],axis=1))**2).sum(axis=(0,2))
    power[1:-1]*=2
    hf=power[np.fft.rfftfreq(n,1/48000)>=12000].sum()/max(power.sum(),1e-100)
    return dict(peak=float(np.max(np.abs(x))),rms=float(np.sqrt(np.mean(x*x))),
                max_step=float(d.max()),p99_step=float(np.quantile(d,.99)),
                rms_step=float(np.sqrt(np.mean(d*d))),hf12k_fraction=float(hf))

def boundary(x, frames):
    frames=[i for i in sorted(set(frames)) if 0<i<len(x)]
    return dict(event_step_max=float(max((np.max(np.abs(x[i]-x[i-1])) for i in frames),default=0)),
                event_4ms_step_max=float(max((np.max(np.abs(np.diff(x[i-1:min(len(x),i+192)],axis=0))) for i in frames),default=0)))

def write_ab(path,a,b):
    data=np.concatenate((a,np.zeros((24000,2)),b)).astype('<f4').tobytes()
    path.write_bytes(b'RIFF'+struct.pack('<I',len(data)+36)+b'WAVEfmt '+
                     struct.pack('<IHHIIHH',16,3,2,48000,384000,8,32)+b'data'+struct.pack('<I',len(data))+data)

def write_csv(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

# Explicit authored M3 contextual boundaries in workshop_presets.hpp; raw
# preset captures start at frame zero, with tempo sync disabled.
CONTEXT={'two-lanterns':[(2200,'revision')],'unsent-atlas':[(1850,'interrupt')],
         'tide-of-clocks':[(1440,'interrupt'),(2200,'revision')]}

def compare(baseline,candidate,out,audition=False):
    a,ar=load(baseline);b,br=load(candidate)
    need(ar['platform']==br['platform'] and ar['sdk_pins']==br['sdk_pins'],'platform/SDK mismatch')
    paths=sorted(n for n in a.namelist() if n.endswith('.wav') and
                 (n.startswith('ModuleSpecimens/WorkshopRaw/') or n.startswith('WorkshopSession/Stems/')))
    need(len(paths)==10 and set(paths)<=set(b.namelist()),'eight captures and two stems required')
    authored=sorted(n for n in a.namelist() if n.startswith('ModuleSpecimens/Presets/') or
                    (n.startswith('WorkshopSession/') and '/Stems/' not in n) or
                    (n.startswith('Specimens/workshop/') and n.endswith(('.pp01','.sv01','-receipts.csv'))))
    for n in authored:
        need(a.read(n)==b.read(n),'original authored material changed: '+n)
    out.mkdir(parents=True,exist_ok=True);rows=[];events=[]
    for name in paths:
        x=wave(a.read(name));y=wave(b.read(name));need(x.shape==y.shape,'frame mismatch: '+name)
        stem=pathlib.PurePosixPath(name).stem
        frames=[int(r['frame']) for r in csv.DictReader(io.StringIO(a.read('WorkshopSession/'+stem+'.csv').decode()))] if name.startswith('WorkshopSession/') else [48000*8]
        ax=stats(x)|boundary(x,frames);by=stats(y)|boundary(y,frames)
        row=dict(file=name,frames=len(x),baseline_wav_sha256=sha(a.read(name)),candidate_wav_sha256=sha(b.read(name)),
                 difference_rms=float(np.sqrt(np.mean((x-y)**2))))
        for k in ax: row['m3_'+k]=ax[k];row['candidate_'+k]=by[k]
        rows.append(row)
        for ms,kind in CONTEXT.get(stem,[]):
            f=ms*48;xa=boundary(x,[f]);yb=boundary(y,[f])
            events.append(dict(file=name,milliseconds=ms,frame=f,kind=kind,
                               m3_step=xa['event_step_max'],candidate_step=yb['event_step_max'],
                               m3_4ms_max=xa['event_4ms_step_max'],candidate_4ms_max=yb['event_4ms_step_max']))
        if audition and stem in {'paper-canon','glass-door','tidal-ostinato','tide-of-clocks','polyphoneme','semantic-voices'}:
            dest=out/'AB';dest.mkdir(exist_ok=True);write_ab(dest/(stem+'-M3_then_candidate.wav'),x,y)
    write_csv(out/'metrics.csv',rows);write_csv(out/'context-events.csv',events)
    refined=[]
    for name in sorted(n for n in b.namelist() if n.startswith('WorkshopSessionRefined/Stems/') and n.endswith('.wav')):
        x=wave(b.read(name));refined.append(dict(file=name,frames=len(x),wav_sha256=sha(b.read(name)),**stats(x)))
    if refined:
        need(len(refined)==2,'refined stem population');write_csv(out/'refined-metrics.csv',refined)
    (out/'audit.json').write_text(json.dumps(dict(baseline=ar,candidate=br,identical_authored_files=authored,
        actual_module_comparisons=len(rows),notes='Acoustic observations only. HF energy is not isolated aliasing. AB: exact samples, 0.5s silence, no normalization.'),indent=2)+'\n')
    print('COMPARE_PASS',ar['platform'],len(rows),'actual module pairs;',len(authored),'unchanged authored files')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('baseline',type=pathlib.Path)
    p.add_argument('candidate',type=pathlib.Path);p.add_argument('out',type=pathlib.Path);p.add_argument('--audition',action='store_true')
    a=p.parse_args();compare(a.baseline,a.candidate,a.out,a.audition)
