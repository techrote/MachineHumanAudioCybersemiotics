"""Exact Windows M5 paired native replay. No module rebuild or catalogue admission."""
import array, hashlib, io, json, math, pathlib, stat, struct, subprocess, sys, zipfile

PINS = {
    'historical': ('4f39527e691f73a0758ef068c426cf502327cf36f4349621eb381680dd4bf26c', '778439ddcfbf705eace8576f409e25dadacf6c41'),
    'strict': ('b0e85178570386d5751d6cf80e7478ab271df485faa68c615639b25657efaab6', '1ded1ea30f4ba24777de90de5c2c3bbcdc82a2c6'),
    'corrected': ('3502c5b21d68dc308f841e1f229a4908e6a3e8bceef7162ace91aabe0e9b448a', '1b017884ecd47ca321d28170671bee07008751e7'),
}
TRACKS = {
    'polyphoneme': ('MHACPolyphoneme', 'paper-canon.vstpreset', '83E0A7C1F9B54D62A149EC7D40A3D8B6', 'df659858e98b7308e17641e08b6a911a39c1f0ece447d49b16ba6941b9ec0685', '217e0a540b383c61a03db57c0c83e38827211d01f6b68a99d341af8e1c7ef61d'),
    'semantic-voices': ('MHACSemanticVoices', 'glass-door.vstpreset', 'C69FD17698464E02B871A2C35169DF04', '253e4419fe7d090fb0d87f04d0fb4b5512764f82a5ab86e2c1f2eb1a1971b8e5', '8f84f9aecdc9bb94d118c821aef504f62bbbadd3fcb5ea274f72c47b3d563b2d'),
}
EDITIONS = {'Original': 'WorkshopSession', 'Performance': 'WorkshopSessionRefined'}
FRAMES = 48000 * 32

def need(ok, msg):
    if not ok: raise ValueError(msg)

def sha(b): return hashlib.sha256(b).hexdigest()

def unique(pairs):
    result = {}
    for k, v in pairs:
        need(k not in result, 'duplicate JSON key'); result[k] = v
    return result

def parse(b): return json.loads(b, object_pairs_hook=unique)

def members(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        result, seen = {}, set()
        infos = z.infolist()
        need(len(infos) <= 10000 and sum(i.file_size for i in infos) <= 512*1024**2, 'ZIP bounds')
        for i in infos:
            n = i.filename.rstrip('/') if i.is_dir() else i.filename
            need(n and i.orig_filename == i.filename and all(p and p not in ('.','..') and not p.endswith(('.', ' ')) and not any(ord(c)<32 or c in '\\:<>\"|?*' for c in p) and p.split('.')[0].upper() not in {'CON','PRN','AUX','NUL',*(f'COM{x}' for x in range(1,10)),*(f'LPT{x}' for x in range(1,10))} for p in n.split('/')), 'unsafe ZIP path')
            need(n.casefold() not in seen and not i.flag_bits & 1 and stat.S_IFMT(i.external_attr >> 16) in ((0,stat.S_IFDIR) if i.is_dir() else (0,stat.S_IFREG)), 'unsafe ZIP member')
            seen.add(n.casefold())
            if not i.is_dir(): result[n] = z.read(i)
        return result

def manifest(files, name):
    m = parse(files[name]); need(set(m) == set(files)-{name}, 'manifest population')
    for n, r in m.items():
        need(sha(files[n]) == (r['sha256'] if isinstance(r,dict) else r), 'manifest hash '+n)
        if isinstance(r,dict): need(len(files[n]) == r['bytes'], 'manifest size '+n)

def load(path, kind):
    raw = path.read_bytes(); digest, head = PINS[kind]; need(sha(raw)==digest, 'outer pin '+kind)
    out = members(raw)
    if kind == 'historical':
        names = [n for n in out if n.endswith('.zip') and 'MHAC-TTS-FOUR-M5-windows-x64' in n]
        need(len(names)==1, 'historical archive'); files = members(out[names[0]])
        manifest(files,'COLLECTION-MANIFEST.json')
        need(parse(files['Admission/collection-source.json'])['source']==head, 'historical head')
    else:
        rec = parse(out['source.json']); done = parse(out['completed.json'])
        need(rec['source']==head and done['status']=='PASS' and all(done[k]==v for k,v in rec.items()), 'producer receipt')
        names = [n for n in out if n.startswith('second/') and n.endswith('/MHAC-VST-TTS-FOUNDRY-003.zip')]
        need(len(names)==1, 'producer archive'); raw = out[names[0]]
        need(sha(raw)==out['second/validation/package-sha256.txt'].decode().split()[0], 'producer inner pin')
        files = members(raw); manifest(files,'manifest.json')
        need(parse(files['Provenance/source.json'])['source_sha']==head, 'producer inner head')
    return files

def comp(data, cid):
    need(76 <= len(data)<131072 and data[:8]==b'VST3\x01\0\0\0' and data[8:40]==cid.encode(), 'preset header/CID')
    off=struct.unpack_from('<Q',data,40)[0]
    need(48<off and off+28==len(data) and data[off:off+8]==b'List\x01\0\0\0' and struct.unpack_from('<4sQQ',data,off+8)==(b'Comp',48,off-48), 'preset chunk')
    state=data[48:off]; need(state[:4]==b'FV01' and struct.unpack_from('<I',state,4)[0]==len(state)-8, 'FV01'); return state

def wave(path):
    b=path.read_bytes(); expected=struct.pack('<4sI4s4sIHHIIHH4sI',b'RIFF',36+FRAMES*8,b'WAVE',b'fmt ',16,3,2,48000,384000,8,32,b'data',FRAMES*8)
    need(len(b)==44+FRAMES*8 and b[:44]==expected,'raw stereo format')
    a=array.array('f'); a.frombytes(b[44:]); need(sys.byteorder=='little' and a.itemsize==4,'float32 platform')
    need(all(math.isfinite(x) and abs(x)<=1 for x in a) and any(x!=0 for x in a),'raw signal bounds'); return a

def compare(a,b):
    need(len(a)==len(b) and len(a)%2==0,'comparison size')
    count=0; maximum=0.; square=0.
    for i in range(0,len(a),2):
        x=float(a[i])-float(b[i]); y=float(a[i+1])-float(b[i+1]); count+=bool(x or y); maximum=max(maximum,abs(x),abs(y)); square+=x*x+y*y
    return {'different_frames':count,'max_abs_delta':maximum,'rms_delta':math.sqrt(square/len(a))}

def write(root,name,data):
    p=root/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(data); return p

def main(inp,out):
    out.mkdir(); work=out/'inputs'; hist=load(inp/'historical.zip','historical')
    renderer=write(work,'mhac_collection_render.exe',hist['Utilities/mhac_collection_render.exe'])
    for track,(_,preset,cid,h,s) in TRACKS.items():
        b=hist['Composition/Presets/'+preset]; need(sha(b)==h,'historical preset pin'); comp(b,cid); write(work,'historical/'+preset,b)
        for e in EDITIONS: write(work,e+'/'+track+'.csv',hist[f'Composition/{e}/{track}.csv'])
    del hist
    for kind in ('strict','corrected'):
        files=load(inp/(kind+'.zip'),kind)
        for track,(bundle,preset,cid,h,s) in TRACKS.items():
            b=files['ModuleSpecimens/Presets/'+preset]; need(sha(b)==(s if kind=='strict' else h),'actual generated preset pin'); comp(b,cid); write(work,kind+'/'+preset,b)
            for e,src in EDITIONS.items(): need(files[f'{src}/{track}.csv']==(work/e/(track+'.csv')).read_bytes(),'schedule drift')
            for name,data in files.items():
                if name.startswith(bundle+'.vst3/'): write(work,kind+'/'+name,data)
            need((work/kind/(bundle+'.vst3')/'Contents/x86_64-win'/(bundle+'.vst3')).is_file(),'actual module missing')
        del files
    receipt={'scope':'paired native replay only; Draft/HOLD; no cumulative admission','inputs':PINS,'renderer_sha256':sha(renderer.read_bytes()),'renders':{},'comparisons':{}}
    for track,(bundle,preset,cid,_,__) in TRACKS.items():
        for e in EDITIONS:
            waves={}
            for kind in ('strict','corrected'):
                for variant in ('historical','strict'):
                    label=f'{e}/{track}/{kind}-{variant}'; target=out/label; target.mkdir(parents=True)
                    p=work/variant/preset; state=target/'state.bin'; wav=target/'audio.wav'; schedule=work/e/(track+'.csv'); mod=work/kind/(bundle+'.vst3')
                    r=subprocess.run([str(x.resolve()) for x in (renderer,mod)]+[track,str(schedule.resolve()),str(p.resolve()),str(wav.resolve()),str(state.resolve()),'load-exact'],capture_output=True,timeout=120)
                    (target/'renderer.log').write_bytes(r.stdout+b'\n'+r.stderr)
                    need(r.returncode==0 and ('COLLECTION_TRACK_PASS '+track).encode() in r.stdout,'native renderer failed '+label)
                    need(state.read_bytes()==comp(p.read_bytes(),cid),'actual imported/stopped state mismatch '+label)
                    waves[kind,variant]=wave(wav)
                    receipt['renders'][label]={'module_sha256':sha((mod/'Contents/x86_64-win'/(bundle+'.vst3')).read_bytes()),'preset_sha256':sha(p.read_bytes()),'schedule_sha256':sha(schedule.read_bytes()),'state_sha256':sha(state.read_bytes()),'wav_sha256':sha(wav.read_bytes())}
            for kind in ('strict','corrected'): receipt['comparisons'][f'{e}/{track}/{kind}/preset-effect']=compare(waves[kind,'historical'],waves[kind,'strict'])
            for variant in ('historical','strict'): receipt['comparisons'][f'{e}/{track}/{variant}/binary-effect']=compare(waves['strict',variant],waves['corrected',variant])
            (out/'receipt.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
    need(len(receipt['renders'])==16 and len(receipt['comparisons'])==16,'complete paired replay')
    print('M5_PAIRED_NATIVE_REPLAY_COMPLETE 16 renders; numerical adjudication pending')

if __name__=='__main__': main(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]))
