"""Run with three authenticated historical Actions ZIPs, not a fresh 21 build."""
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import sys
import tempfile
import zipfile
from preset_copy_preflight import stock, verify, inspect_preset


def authenticated(path, digest):
    raw = Path(path).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == digest
    z = zipfile.ZipFile(io.BytesIO(raw))
    assert z.testzip() is None
    return z


def run(base, suite, composition):
    sha = 'feff6344a60a692fe0a724a5a0e9acb4dfb9b10774d09f103ce770d67f888fc1'
    source = '833c5fdefe63c2f7c461b014d37e015fbd24caba'
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        package = root / 'package.zip'
        with authenticated(base, '26e32b0cf4b14e8bc3a97b81c31700764bcf787dde7f0bf71ab77efc472a7e81') as z:
            package.write_bytes(z.read('MHAC-VST3-Windows-x64.zip'))
        expected = stock(package, sha, source, 48)
        copy = root / 'Presets'
        with zipfile.ZipFile(package) as z:
            assert z.testzip() is None
            for rel in expected:
                f = copy / rel
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(z.read('MHAC-VST3/Presets/'+rel))
        assert verify(expected, copy)['status'] == 'pass'
        f = copy / next(iter(expected))
        orig = f.read_bytes()
        off, = struct.unpack_from('<q', orig, 40)
        for bad in (orig[:48]+bytes([orig[48]^1])+orig[49:],
                    orig[:8]+b'0'*32+orig[40:],
                    orig[:40]+struct.pack('<q', -1)+orig[48:], orig[:-1],
                    orig[:off+12]+struct.pack('<q', 0)+orig[off+20:],
                    orig[:-8]+struct.pack('<q', 0)):
            f.write_bytes(bad)
            assert verify(expected, copy)['status'] == 'fail'
        f.unlink()
        assert verify(expected, copy)['status'] == 'fail'
        target = root / 'outside.vstpreset'
        target.write_bytes(orig)
        f.symlink_to(target)
        assert verify(expected, copy)['status'] == 'fail'
        f.unlink()
        f.write_bytes(orig)
        assert verify(expected, copy)['status'] == 'pass'
        for args in ((package, '0'*64, source, 48), (package, sha, '0'*40, 48), (package, sha, source, 66)):
            try:
                stock(*args)
            except ValueError:
                pass
            else:
                raise AssertionError('invalid identity/count accepted')
    print('48 stock copies PASS; 8 copy faults and 3 identity/count faults rejected; restored PASS')
    n = 0
    all_cids = set()
    with authenticated(suite, '20fe46b5e6f9400f020bde05b98ebd80ee62a5411e3a4cab1f83e2bc21fe9d28') as z:
        assert json.loads(z.read('source.json'))['source'] == '6e7bf403add872b51a75ddbc76f0e8d6daddd006'
        for path in ('first/MHAC-VST-TTS-FOUNDRY-002.zip', 'second/MHAC-VST-TTS-FOUNDRY-003.zip'):
            with zipfile.ZipFile(io.BytesIO(z.read(path))) as nested:
                assert nested.testzip() is None
                cids = set()
                for f in nested.namelist():
                    if f.endswith('/moduleinfo.json') and f.split('/')[0].endswith('.vst3'):
                        raw = nested.read(f).decode()
                        raw = re.sub(r'"(?:\\.|[^"\\])*"|,(?=\s*[}\]])', lambda m: m.group() if m.group().startswith('"') else '', raw)
                        cids.update(c['CID'].upper() for c in json.loads(raw)['Classes'] if c['Category'] == 'Audio Module Class')
                assert len(cids) == 2
                all_cids.update(cids)
                for f in nested.namelist():
                    if f.endswith('.vstpreset'):
                        b = nested.read(f)
                        cid = b[8:40].decode()
                        assert cid in cids
                        inspect_preset(b, cid)
                        n += 1
    assert len(all_cids) == 4 and n == 16
    with authenticated(composition, 'b87a85178aa97d73147aac1839239dd529721679ad407b41027e895277847097') as z:
        assert z.read('evidence-head.txt').decode().strip() == 'ef799646a9a53ec5c21666ade116d15bc8259fd2'
        for name, cid in [('logos-folded-light', 'E3B14C6F32DA44F1A221D9836F4AC587'), ('articulum-folded-light', '5F86D4A1C7284A91B8C12F7DE09A6354')]:
            assert cid in all_cids
            inspect_preset(z.read('Presets/'+name+'.vstpreset'), cid)
            n += 1
    assert n == 18
    print('18 historical TTS envelopes PASS, including two M5 composition edits; not a combined build')


if __name__ == '__main__':
    run(*sys.argv[1:])
