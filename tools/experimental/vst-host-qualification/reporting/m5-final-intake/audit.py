"""Read-only exact M5 final collection intake; no native host acceptance."""
import argparse
import hashlib
import io
import json
import struct
import zipfile
from pathlib import Path

SOURCE = '778439ddcfbf705eace8576f409e25dadacf6c41'
TREE = 'b4766f333aaff29142416993b5bd894c4e8a8554'
PINS = {
    'linux-x86_64': (15367853489, 'fe90f7ea9bb000df050aa2bba0f67fdea21531a4bd55a844b830a55f3ad9afac', '605abb850c9a66114f8c4539abccdce65caed9e40d59d36b984a861095b48662', 'd0696cb5982c3cda7301bbdc1e93793d61e25b3ae8aa65102705cb87217597ef', 327),
    'windows-x64': (15369197038, '4f39527e691f73a0758ef068c426cf502327cf36f4349621eb381680dd4bf26c', 'e657a3dec31076bc938330a74d48b80de4056a0d6a1ebf1717f5da5e946cdd2d', '312d00434cf179413981bdf036d4b458b1784116f5201107aa683126c547918e', 330),
}
PLUGINS = {'articulum': 'MHACArticulum', 'logos': 'MHACLogos', 'polyphoneme': 'MHACPolyphoneme', 'semantic-voices': 'MHACSemanticVoices'}

def require(ok, msg):
    if not ok:
        raise ValueError(msg)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def pairs(items):
    result = {}
    for k, v in items:
        require(k not in result, 'duplicate JSON key')
        result[k] = v
    return result

def load(data):
    return json.loads(data, object_pairs_hook=pairs)

def check_zip(z):
    names = z.namelist()
    require(len(names) == len(set(n.casefold() for n in names)) <= 20000, 'ZIP name collision or count')
    require(sum(i.file_size for i in z.infolist()) <= 2**31, 'ZIP total bound')
    require(all(i.file_size <= 512*2**20 and i.file_size <= max(1,i.compress_size)*1000 for i in z.infolist()), 'ZIP member bound')
    require(z.testzip() is None, 'ZIP CRC')
    return set(names)

def inspect(path, platform):
    aid, outer_hash, inner_hash, manifest_hash, count = PINS[platform]
    require(path.stat().st_size <= 512*2**20, 'outer bound')
    raw = path.read_bytes()
    require(sha(raw) == outer_hash, 'outer hash')
    with zipfile.ZipFile(io.BytesIO(raw)) as outer:
        check_zip(outer)
        basename = 'MHAC-TTS-FOUR-M5-' + platform
        inner = outer.read(basename + '.zip')
        receipt = load(outer.read(basename + '.receipt.json'))
    require(sha(inner) == inner_hash, 'inner hash')
    require(receipt['source'] == SOURCE and receipt['tree'] == TREE and receipt['platform'] == platform and receipt['sha256'] == inner_hash and receipt['manifest_sha256'] == manifest_hash and receipt['manifest_count'] == count and receipt['status'] == 'M5_COLLECTION_SDK_PASS' and receipt['independent_application_hosts'] == 'PENDING', 'receipt identity')
    with zipfile.ZipFile(io.BytesIO(inner)) as z:
        names = check_zip(z)
        manifest_bytes = z.read('COLLECTION-MANIFEST.json')
        require(sha(manifest_bytes) == manifest_hash, 'manifest hash')
        manifest = load(manifest_bytes)
        require(len(manifest) == count and set(manifest) == names - {'COLLECTION-MANIFEST.json'}, 'manifest inventory')
        for name, expected in manifest.items():
            b = z.read(name)
            require(len(b) == expected['bytes'] and sha(b) == expected['sha256'], 'manifest member: ' + name)
        require(load(z.read('Admission/collection-source.json')) == {'platform': platform, 'source': SOURCE, 'tree': TREE}, 'source identity')
        result = {}
        for track, stem in PLUGINS.items():
            prefix = stem + '.vst3/'
            payload = {n[len(prefix):]: e['sha256'] for n,e in manifest.items() if n.startswith(prefix)}
            binary = 'Contents/x86_64-linux/'+stem+'.so' if platform == 'linux-x86_64' else 'Contents/x86_64-win/'+stem+'.vst3'
            b = z.read(prefix+binary)
            if platform == 'linux-x86_64':
                require(b[:6] == b'\x7fELF\x02\x01' and struct.unpack_from('<H',b,18)[0] == 62, 'ELF architecture')
            else:
                offset = struct.unpack_from('<I',b,60)[0]
                require(b[:2] == b'MZ' and b[offset:offset+6] == b'PE\0\0\x64\x86' and struct.unpack_from('<H',b,offset+24)[0] == 0x20b, 'PE architecture')
            editions = {}
            for edition in ('Original','Performance'):
                state = 'Replay/'+edition+'/AuthoredState/'+track+'.bin'
                stem_path = 'Composition/'+edition+'/Stems/'+track+'.wav'
                score = 'Composition/'+edition+'/'+track+'.csv'
                ref = load(z.read('Replay/'+edition+'/state-and-mix.json'))
                require(ref['state_hashes'][track] == manifest[state]['sha256'] and ref['stem_hashes'][track] == manifest[stem_path]['sha256'], 'replay binding')
                editions[edition] = {n: manifest[n] for n in (state, stem_path, score)}
            result[track] = {'bundle_path': prefix[:-1], 'module_binary': binary, 'payload': payload, 'editions': editions}
    return {'platform': platform, 'artifact_id': aid, 'outer_sha256': outer_hash, 'inner_sha256': inner_hash, 'manifest_sha256': manifest_hash, 'manifest_count': count, 'plugins': result, 'host_status': 'NOT_RUN'}

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('linux', type=Path)
    p.add_argument('windows', type=Path)
    a = p.parse_args()
    print(json.dumps({'source': SOURCE, 'tree': TREE, 'run': 46398346821, 'admission': [inspect(a.linux,'linux-x86_64'),inspect(a.windows,'windows-x64')]}, indent=2, sort_keys=True))
