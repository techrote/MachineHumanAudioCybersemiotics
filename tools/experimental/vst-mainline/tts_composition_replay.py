"""Bind historical composition data to fresh admitted TTS modules; replay via SDK host."""
import argparse
import json
import math
import pathlib
import struct
import subprocess
import array
import sys
from tts_fresh_intake import MODULES, archive, need, parse, sha, admit
from tts_source_profile import HISTORICAL_SOURCE

DONORS = {'windows-x64': 'b87a85178aa97d73147aac1839239dd529721679ad407b41027e895277847097',
          'linux-x86_64': 'e3e2e50bb0493cbe45ab0c4ab8b5f26f4f9f2915493d17b560fda8fc2862bb95'}
DONOR_HEAD = 'ef799646a9a53ec5c21666ade116d15bc8259fd2'
TRACKS = {'logos': ('MHACLogos', 'logos-folded-light.vstpreset'),
          'articulum': ('MHACArticulum', 'articulum-folded-light.vstpreset'),
          'polyphoneme': ('MHACPolyphoneme', 'paper-canon.vstpreset'),
          'semantic-voices': ('MHACSemanticVoices', 'glass-door.vstpreset')}
EDITIONS = {'Original': 'WorkshopSession', 'Performance': 'WorkshopSessionRefined'}
# Independently authenticated revision-10 Windows collection artifact 15561704491,
# inner SHA256 b4eaf790cdf1a35ae8afa7ca325dbcfa552324e1e30ec7abadf8103ff037a512.
# Keep the original eight stems exact as well as matching the fresh producer.
HISTORICAL_WINDOWS_STEMS = {
    'Original/articulum': '6d758bcfdfebe779fee7edb33cd413dbf42e12dcbbdbfcae7c87679407383718',
    'Original/logos': '356ace3f5e41e0066b880834111ddf01f5202fcc12fbbe284180b506434f97b5',
    'Original/polyphoneme': '548f771fd8465370c5958fe599850738927da31332fc4bb0715a8ddffdaa7d2d',
    'Original/semantic-voices': '3d9deef9e53e4c2102cac1b10c32cd794132db78b6374e71ce40fd97eee87d83',
    'Performance/articulum': '6d758bcfdfebe779fee7edb33cd413dbf42e12dcbbdbfcae7c87679407383718',
    'Performance/logos': '356ace3f5e41e0066b880834111ddf01f5202fcc12fbbe284180b506434f97b5',
    'Performance/polyphoneme': 'fbdc47ee77b489585ae8438ff6338a02478426f9c0c3d31d41725436133b7cda',
    'Performance/semantic-voices': '41e7baf81321c6129d77c54edf1f70ed7365e3ef67bffb2738c53b717ef1da38',
}
FRAMES = 1536000
GAINS = {'logos':.35,'articulum':.20,'polyphoneme':1.2,'semantic-voices':.70}

def component(data, cid):
    need(len(data) >= 76 and data[:8] == b'VST3\x01\0\0\0' and data[8:40] == cid.encode(), 'preset envelope/CID')
    end = struct.unpack_from('<Q', data, 40)[0]
    need(48 < end and end + 28 == len(data) and data[end:end+8] == b'List\x01\0\0\0' and struct.unpack_from('<4sQQ', data, end+8) == (b'Comp', 48, end-48), 'preset chunk bounds')
    return data[48:end]

def plan(receipt, waves, donor_raw):
    need(sha(donor_raw) == DONORS[receipt['platform']], 'composition donor digest')
    d = archive(donor_raw)
    need(d['evidence-head.txt'].decode().strip() == DONOR_HEAD and parse(d['manifest.json']) == {k:sha(v) for k,v in d.items() if k != 'manifest.json'}, 'composition donor manifest/head')
    bank, scores, expected = {}, {}, {}
    for track, (module, preset) in TRACKS.items():
        row = receipt['modules'][module]; wave = row['wave']; cid = MODULES[module][5]
        need(row['processor'] == cid and row['wave'] == MODULES[module][0] and len(row['presets']) == 4, 'intake identity')
        for p, digest in row['presets'].items():
            data = waves[wave][p]; need(sha(data) == digest, 'fresh preset digest'); component(data,cid)
            bank[track+'/'+pathlib.PurePosixPath(p).name] = (track,data)
        data = d['Presets/'+preset]; component(data,cid)
        if wave == 'first': bank[track+'/'+preset] = (track,data)
        else: need(data == waves[wave]['ModuleSpecimens/Presets/'+preset], 'M5 composition preset drift')
        for edition, root in EDITIONS.items():
            for n in (track+'.csv','folded-light.mid','score.json','session-frames.txt'):
                b = waves['second'][root+'/'+n]; need(b == d[edition+'/'+n], 'composition schedule drift'); scores[edition+'/'+n] = b
            if wave == 'second': expected[edition+'/'+track] = sha(waves['second'][root+'/Stems/'+track+'.wav'])
    need(len(bank) == 18 and len(scores) == 14 and len(expected) == 4, 'composition population')
    if receipt['platform'] == 'windows-x64' and receipt['source'] != HISTORICAL_SOURCE:
        need(all(HISTORICAL_WINDOWS_STEMS[k] == v for k,v in expected.items()), 'historical Windows producer stem drift')
        expected = dict(HISTORICAL_WINDOWS_STEMS)
    return bank, scores, expected

def wave_check(data):
    header = struct.pack('<4sI4s4sIHHIIHH4sI', b'RIFF',36+FRAMES*8,b'WAVE',b'fmt ',16,3,2,48000,384000,8,32,b'data',FRAMES*8)
    need(len(data)==44+FRAMES*8 and data[:44]==header,'raw stem format')
    values=array.array('f'); values.frombytes(data[44:]);
    if sys.byteorder!='little': values.byteswap()
    need(all(math.isfinite(v) and abs(v)<=1 for v in values) and any(values),'raw stem bounds'); return values

def mix(stems):
    values={t:wave_check(stems[t]) for t in TRACKS}
    output=array.array('f',(sum(GAINS[t]*values[t][i] for t in TRACKS) for i in range(FRAMES*2)))
    peak=max(map(abs,output)); need(0<peak<=.95,'fixed gain mix headroom')
    if sys.byteorder!='little': output.byteswap()
    return stems['logos'][:44]+output.tobytes(),peak

def stage_inputs(bank,scores,root):
    root.mkdir(parents=True,exist_ok=False)
    for name,data in input_files(bank,scores).items():
        p=root/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(data)

def input_files(bank,scores):
    return {**{'Presets/'+p:data for p,(_,data) in bank.items()},**scores}

def verify_inputs(bank,scores,root):
    for name,data in input_files(bank,scores).items():
        p=root/name; need(p.is_file() and not p.is_symlink() and p.read_bytes()==data,'final composition input '+name)

def verify_bundles(receipt, waves, bundles):
    for module,row in receipt['modules'].items():
        prefix=module+'.vst3/'
        expected={k:sha(v) for k,v in waves[row['wave']].items() if k.startswith(prefix)}
        paths=list((bundles/(module+'.vst3')).rglob('*'))
        need(all(not p.is_symlink() for p in paths),'bundle symlink')
        actual={p.relative_to(bundles).as_posix():sha(p.read_bytes()) for p in paths if p.is_file()}
        need(actual==expected and bool(expected),'final bundle payload differs')

def replay(receipt, waves, bank, scores, expected, bundles, inputs, renderer, renderer_sha, out):
    verify_bundles(receipt,waves,bundles); verify_inputs(bank,scores,inputs)
    need(sha(renderer.read_bytes()) == renderer_sha,'renderer digest')
    for module,row in receipt['modules'].items():
        need(sha((bundles/row['binary']).read_bytes()) == row['binary_sha256'],'final module digest')
    out.mkdir(parents=True,exist_ok=False)
    def put(name,data):
        p=out/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(data); return p
    records={}
    def run(key,track,preset,edition,mode):
        module=TRACKS[track][0]; row=receipt['modules'][module]; cid=row['processor']; wav=out/(key+'.wav'); state=out/(key+'.bin'); state.parent.mkdir(parents=True,exist_ok=True)
        schedule=inputs/(edition+'/'+track+'.csv'); p=inputs/('Presets/'+preset)
        cp=subprocess.run([str(renderer.resolve()),str((bundles/(module+'.vst3')).resolve()),track,str(schedule.resolve()),str(p.resolve()),str(wav.resolve()),str(state.resolve()),mode],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=240)
        put(key+'.txt',cp.stdout); marker=('COLLECTION_PRESET_PASS ' if mode=='inspect' else 'COLLECTION_TRACK_PASS ')+track
        need(cp.returncode==0 and sum(line == marker or line.startswith(marker+' ') for line in cp.stdout.decode().splitlines())==1 and state.read_bytes()==component(bank[preset][1],cid),'native state/replay '+key)
        rec={'preset_sha256':sha(bank[preset][1]),'component_sha256':sha(state.read_bytes()),'binary_sha256':row['binary_sha256'],'log_sha256':sha(cp.stdout)}
        if mode!='inspect':
            data=wav.read_bytes(); wave_check(data); rec['stem_sha256']=sha(data); need(key not in expected or rec['stem_sha256']==expected[key],'fresh M5 stem mismatch')
        records[key]=rec
    for p,(track,_) in sorted(bank.items()): run('Imports/'+p,track,p,'Original','inspect')
    for edition in EDITIONS:
        for track,(_,name) in TRACKS.items(): run(edition+'/'+track,track,track+'/'+name,edition,'load-exact' if receipt['source'] == HISTORICAL_SOURCE else 'load-exact-fresh')
    for track in ('logos','articulum'): need(records['Original/'+track]['stem_sha256']==records['Performance/'+track]['stem_sha256'],'identical first-wave schedule replay')
    for module,row in receipt['modules'].items(): need(sha((bundles/row['binary']).read_bytes())==row['binary_sha256'],'module mutated')
    mixes={}
    for edition in EDITIONS:
        data,peak=mix({t:(out/(edition+'/'+t+'.wav')).read_bytes() for t in TRACKS}); put(edition+'/mix.wav',data)
        mixes[edition]={'sha256':sha(data),'peak':peak,'gains':GAINS}
    need(sha(renderer.read_bytes())==renderer_sha,'renderer mutated'); verify_bundles(receipt,waves,bundles); verify_inputs(bank,scores,inputs)
    result={'source':receipt['source'],'tree':receipt['tree'],'platform':receipt['platform'],'source_suite_sha256':receipt['artifact_sha256'],'composition_donor_sha256':DONORS[receipt['platform']],'renderer_sha256':renderer_sha,'scope':'18 native SDK preset imports, 8 offline native stems; not independent application host or owner audition','records':records,'mixes':mixes}
    put('composition-replay.json',(json.dumps(result,indent=2,sort_keys=True)+'\n').encode()); return result

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=('prepare','replay'))
    for name in ('source','tree','platform','suite-sha256'): p.add_argument('--'+name,required=True)
    for name in ('suite','donor','inputs'): p.add_argument('--'+name,type=pathlib.Path,required=True)
    for name in ('bundles','renderer','out'): p.add_argument('--'+name,type=pathlib.Path)
    p.add_argument('--renderer-sha256')
    a=p.parse_args(); raw=a.suite.read_bytes(); need(sha(raw)==a.suite_sha256,'source suite digest'); receipt,waves=admit(archive(raw),a.source,a.tree,a.platform); receipt['artifact_sha256']=sha(raw)
    bank,scores,expected=plan(receipt,waves,a.donor.read_bytes())
    if a.mode=='prepare': stage_inputs(bank,scores,a.inputs)
    else:
        need(all((a.bundles,a.renderer,a.renderer_sha256,a.out)),'native replay requires bundle, renderer, digest and output')
        replay(receipt,waves,bank,scores,expected,a.bundles,a.inputs,a.renderer,a.renderer_sha256,a.out)
if __name__=='__main__': main()
