"""Artifact-fed four-instrument rendering; no plugin binaries built or modified."""
import argparse, array, hashlib, io, json, math, pathlib, shutil, stat, struct, subprocess, sys, zipfile

PINS = {
 "Windows": {
  "first": (15326294815, "92cf28ea09f78149b31d9fad9b7ac0d4001d50511f8b7f9425ae72fe252b5093", "57588b5eafcceaa7cc9e8303564a8d0795f06e1657b2ae407dffbe4bdcd9e6f7", 77),
  "second": (15330892535, "3726bad8c7f218df54864b311de00ad8964cba9e64a31f6759040a3c561aae7f", "dbb483f888ed38fb26db1686f3f874223335765566ef7b0fe941dc085e12756f", 108)},
 "Linux": {
  "first": (15326706757, "bd8946ebdcd5ccbe3b6ded36d3d7814556c8855fdbe76befba9354c884d810b8", "5feb9f0c16079071385d5cea7a5929061dee41726efc84634659996a4fb2c17a", 76),
  "second": (15330623882, "12cb26f76f68f445e98830b7d555d8b63bcce9bbd298bea5f53816a0884ff7ed", "f11b930b0023cf878c821070eee24024dc58c5abafc3422e92ee84523d991e33", 104)}}
SOURCE = {
 "first": ("672c3384f9c0162eb4fb83f7ec4685e7aee2ab23", "5371c70eed80e2a6d1813942f6a928597cefb132"),
 "second": ("7c7b538bc00dc23beabbd32ef0bfb3313fbb7ae0", "8144c875f070dff379278026cbf31e23464d663b")}
def need(ok, message):
    if not ok: raise ValueError(message)
def sha(b): return hashlib.sha256(b).hexdigest()
def safe(z):
    seen=set()
    for e in z.infolist():
        p=pathlib.PurePosixPath(e.filename); key=e.filename.casefold()
        need(not p.is_absolute() and '..' not in p.parts and '\\' not in e.filename and ':' not in e.filename and key not in seen and not stat.S_ISLNK(e.external_attr>>16),'unsafe path '+e.filename)
        seen.add(key)
    need(z.testzip() is None,'CRC')
def unpack(root, platform, kind):
    pin=PINS[platform][kind]
    raw=(root/(kind+'.zip')).read_bytes();need(sha(raw)==pin[1],'outer hash '+kind)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        safe(z); names=[n for n in z.namelist() if n.endswith('.zip')]
        need(len(names)==1,'one inner ZIP');inner=z.read(names[0])
        need(sha(inner)==pin[2] and z.read('validation/package-sha256.txt').decode().split()[0]==pin[2],'inner hash')
        with zipfile.ZipFile(io.BytesIO(inner)) as q:
            safe(q); name='PAYLOAD-MANIFEST.json' if kind=='first' else 'manifest.json'
            mb=q.read(name);manifest=json.loads(mb)
            if kind=='first': need(z.read('validation/manifest-sha256.txt').decode().split()[0]==sha(mb),'manifest anchor')
            need(len(manifest)==pin[3] and {e.filename for e in q.infolist() if not e.is_dir()}==set(manifest)|{name},'manifest membership')
            for n,h in manifest.items():
                b=q.read(n);need(sha(b)==(h['sha256'] if isinstance(h,dict) else h),'payload hash '+n)
                if isinstance(h,dict): need(len(b)==h['bytes'],'payload size')
            source=json.loads(q.read('Provenance/source.json'))
            need((source['source_sha'],source['source_tree'])==SOURCE[kind],'application pin')
            dst=root/kind;q.extractall(dst)
    return dst, dict(artifact_id=pin[0],outer_sha256=pin[1],inner_sha256=pin[2],manifest_count=pin[3],application=SOURCE[kind][0],tree=SOURCE[kind][1])
def read_wave(p):
    b=p.read_bytes();need(b[:4]==b'RIFF' and b[8:16]==b'WAVEfmt ' and b[36:40]==b'data','canonical stereo WAV')
    need(struct.unpack_from('<IHHIIHH',b,16)==(16,3,2,48000,384000,8,32),'float32 stereo')
    need(len(b)==44+1536000*8 and struct.unpack_from('<I',b,4)[0]==len(b)-8 and struct.unpack_from('<I',b,40)[0]==len(b)-44,'frame count')
    a=array.array('f');a.frombytes(b[44:])
    if sys.byteorder!='little':a.byteswap()
    need(all(math.isfinite(x) and abs(x)<=1 for x in a) and any(a),'finite nonzero audio')
    return a
def main():
    p=argparse.ArgumentParser();p.add_argument('platform',choices=PINS);p.add_argument('inputs',type=pathlib.Path);p.add_argument('build',type=pathlib.Path);p.add_argument('out',type=pathlib.Path);a=p.parse_args()
    f,fr=unpack(a.inputs,a.platform,'first');s,sr=unpack(a.inputs,a.platform,'second')
    need(a.out.resolve()!=a.inputs.resolve(),'distinct output')
    a.out.mkdir(parents=True,exist_ok=False)
    (a.out/'Presets').mkdir()
    exes=[x for x in a.build.rglob('mhac_four_composition'+('.exe' if a.platform=='Windows' else '')) if x.is_file()]
    need(len(exes)==1,'unique SDK renderer')
    base=s/'WorkshopSession';ref=s/'WorkshopSessionRefined'
    tracks=[('logos','MHACLogos.vst3','LOGOS/03-Melodic-Recitation.vstpreset'),('articulum','MHACArticulum.vst3','ARTICULUM/04-Tract-Song.vstpreset')]
    first=a.out/'FirstWave';first.mkdir()
    for name,bundle,preset in tracks:
        need((base/(name+'.csv')).read_bytes()==(ref/(name+'.csv')).read_bytes(),'identical first-wave score')
        args=[str(exes[0].resolve()),str((f/bundle).resolve()),name,str((f/'Presets'/preset).resolve()),str((base/(name+'.csv')).resolve()),str((first/(name+'.wav')).resolve()),str((a.out/'Presets'/(name+'-folded-light.vstpreset')).resolve())]
        cp=subprocess.run(args,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=180)
        (first/(name+'-replay.txt')).write_text(cp.stdout,encoding='utf-8');print(cp.stdout)
        need(cp.returncode==0 and cp.stdout.count('FOUR_INSTRUMENT_FIRST_WAVE_PASS')==2,'actual module repeat '+name)
    for name in ['paper-canon.vstpreset','glass-door.vstpreset']:
        shutil.copy2(s/'ModuleSpecimens'/'Presets'/name,a.out/'Presets'/name)
    gains={'logos':.35,'articulum':.20,'polyphoneme':1.2,'semantic-voices':.70}
    editions={}
    for label,src in [('Original',base),('Performance',ref)]:
        dest=a.out/label;shutil.copytree(src,dest)
        for name,_,_ in tracks:shutil.copy2(first/(name+'.wav'),dest/'Stems'/(name+'.wav'))
        stems={n:read_wave(dest/'Stems'/(n+'.wav')) for n in gains}
        mix=array.array('f',(sum(gains[n]*stems[n][i] for n in gains) for i in range(1536000*2)))
        peak=max(map(abs,mix));need(0<peak<=.95,'mix headroom')
        if sys.byteorder!='little':mix.byteswap()
        payload=mix.tobytes()
        (dest/'mix.wav').write_bytes(b'RIFF'+struct.pack('<I',len(payload)+36)+b'WAVEfmt '+struct.pack('<IHHIIHH',16,3,2,48000,384000,8,32)+b'data'+struct.pack('<I',len(payload))+payload)
        editions[label]={'mix_peak':peak,'frames':1536000,'mix_gains':gains,'stem_hashes':{n:sha((dest/'Stems'/(n+'.wav')).read_bytes()) for n in gains},'score_sha256':sha((dest/'score.json').read_bytes()),'midi_sha256':sha((dest/'folded-light.mid').read_bytes())}
    receipt={'status':'actual four-instrument offline stems and fixed-gain mix, not a simultaneous DAW graph or owner audition','platform':a.platform,'first_wave':fr,'second_wave':sr,'editions':editions,'first_wave_realization':'Source preset patch retained; authored LG02 fold the light one-shot with explicit phones and melodic contour; AR03 a door of glass loop with automatic tract plan and melodic contour. Reload generated standard presets in actual modules and repeat byte-exact renders. First-wave schedules identical in original/refined. Original score JSONs preserved with historical conditional labels; this receipt records actual realization.'}
    (a.out/'realization.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
    (a.out/'README.md').write_text("# Folded Light / Glass Door — four-instrument performance\n\nLoad the four exact qualified VST3 bundles separately from their original distribution packages. Use Presets/ with the matching Original/ or Performance/ folded-light.mid. Both editions are 32 seconds at 48 kHz. Stems are untouched actual-module float32 stereo; mix.wav is a fixed-gain sum, no normalization, no synthetic tracks. Original score files retain historical conditional labels; realization.json is the admission and rendering receipt. LOGOS and ARTICULUM are independently replayed from saved standard presets. This is offline creative evidence, not simultaneous multi-plugin host qualification or human listening acceptance. Draft/HOLD.\n",encoding='utf-8')
    (a.out/'evidence-head.txt').write_text(subprocess.check_output(['git','rev-parse','HEAD'],text=True),encoding='ascii')
    manifest={x.relative_to(a.out).as_posix():sha(x.read_bytes()) for x in sorted(a.out.rglob('*')) if x.is_file()}
    (a.out/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n',encoding='utf-8')
    print("FOUR_INSTRUMENT_COMPOSITION_PASS",a.platform,len(manifest),editions)
if __name__=='__main__':main()
