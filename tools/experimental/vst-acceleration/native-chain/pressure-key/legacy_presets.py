"""Extract original #819 preset files and old bundles, never regenerate presets."""
import argparse
import hashlib
import io
import json
import struct
import zipfile
from pathlib import Path

OUTER = '8c09f5de1dbafd403c95c88b253164202f023e4f45f909f6b5a85399068809ad'
INNER = 'd7861c8f4aefa01ab24158fcbb3ebcf54925688278919091f749cbd5495cb2d5'
MODULES = (
    ('MHACOrbitLantern', '24C15B793B8C4F4B98275F233EE969C4', 17, 'Instruments'),
    ('MHACHarmonicMemoryBank', 'AE00577BADF94D9C8F2FB9D04991475C', 4, 'Effects'),
    ('MHACPalimpsestShuttle', '58F3C28ABA5142D1AF75DF83173B962E', 5, 'Effects'),
)

def require(ok, message):
    if not ok:
        raise ValueError(message)

def digest(data):
    return hashlib.sha256(data).hexdigest()

def component(data, cid):
    require(len(data) >= 76 and data[:4] == b'VST3', 'preset header')
    require(data[4:8] == b'\x01\0\0\0' and data[8:40] == cid.encode('ascii'), 'preset version/CID')
    offset, = struct.unpack_from('<Q', data, 40)
    require(48 <= offset == len(data)-28, 'chunk list extent')
    require(data[offset:offset+12] == b'List\x01\0\0\0Comp', 'one Comp chunk required')
    start, size = struct.unpack_from('<QQ', data, offset+12)
    require(start == 48 and size == offset-start, 'component extent')
    return data[start:offset]

def extract(archive, out):
    raw = archive.read_bytes()
    require(digest(raw) == OUTER, 'outer SHA256')
    with zipfile.ZipFile(io.BytesIO(raw)) as outer:
        require(outer.testzip() is None, 'outer CRC')
        inner = outer.read('MHAC-VST3-Windows-x64.zip')
    require(digest(inner) == INNER, 'inner SHA256')
    report = []
    with zipfile.ZipFile(io.BytesIO(inner)) as z:
        require(z.testzip() is None and len(z.namelist()) == len(set(z.namelist())), 'inner CRC/unique names')
        out.mkdir(parents=True, exist_ok=False)
        for name, cid, count, kind in MODULES:
            prefix = 'MHAC-VST3/Presets/' + name + '.vst3/Presets/'
            presets = sorted(n for n in z.namelist() if n.startswith(prefix) and n.endswith('.vstpreset'))
            require(len(presets) == count, 'preset inventory ' + name)
            target = out/'presets'/name
            target.mkdir(parents=True)
            for n in presets:
                data = z.read(n)
                comp = component(data, cid)
                expected = comp
                if name == 'MHACHarmonicMemoryBank':
                    require(len(comp) == 43 and comp[:4] == b'HM01', 'Bank legacy state')
                    expected = b'HM02' + comp[4:] + b'\0\0'
                elif name == 'MHACPalimpsestShuttle':
                    require(len(comp) == 13 and comp[:4] == b'PS01', 'Shuttle legacy state')
                else:
                    require((comp[:4], len(comp)) in ((b'OL01',10),(b'OL02',11),(b'OL03',13),(b'OL04',17)), 'Orbit legacy state')
                dest = target/Path(n).name
                dest.write_bytes(data)
                dest.with_suffix('.old').write_bytes(comp)
                dest.with_suffix('.new').write_bytes(expected)
                report.append(dict(module=name, file=dest.name, sha256=digest(data), state=comp.hex(), expected=expected.hex()))
            base = 'MHAC-VST3/VST3/'+kind+'/'+name+'.vst3/'
            files = [n for n in z.namelist() if n.startswith(base) and not n.endswith('/')]
            require(base+'Contents/x86_64-win/'+name+'.vst3' in files, 'old PE missing')
            for n in files:
                rel = Path(n[len(base):])
                require(not rel.is_absolute() and '..' not in rel.parts, 'unsafe path')
                dest = out/'modules'/(name+'.vst3')/rel
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(z.read(n))
    (out/'inventory.json').write_text(json.dumps(report, indent=2)+'\n', encoding='utf-8')
    print('LEGACY_PRESETS_EXTRACTED count='+str(len(report)))

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('archive', type=Path)
    p.add_argument('out', type=Path)
    a = p.parse_args()
    extract(a.archive, a.out)

if __name__ == '__main__':
    main()
