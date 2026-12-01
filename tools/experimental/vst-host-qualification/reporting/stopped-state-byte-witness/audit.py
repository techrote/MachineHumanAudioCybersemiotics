"""Offline comparison of the two frozen #842 native project archives."""
import argparse
import hashlib
import io
import json
import struct
import xml.etree.ElementTree as ET
import zipfile
import zlib
from pathlib import Path

LIMIT = 8 * 1024 * 1024
ALPHABET = '.ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+'
PINS = ('9eb0fabdfff2df6d7a3f15e9936b8654a3f30d53e685725530f04ec6c06a63f8',
        '2342d42a0f12a95b4d1d557200a82ddc97eacd04ceb6707435e34b39a6e2f47e')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def memoryblock(text):
    size, sep, encoded = text.partition('.')
    require(sep and size.isascii() and size.isdecimal() and len(size) <= 7, 'invalid length')
    n = int(size)
    require(0 < n <= LIMIT and len(encoded) == (n * 8 + 5) // 6, 'invalid encoded size')
    result = bytearray()
    acc = bits = 0
    for ch in encoded:
        require(ch in ALPHABET, 'invalid alphabet')
        acc |= ALPHABET.index(ch) << bits
        bits += 6
        if bits >= 8:
            result.append(acc & 255)
            acc >>= 8
            bits -= 8
    require(len(result) == n and acc == 0, 'noncanonical padding')
    return bytes(result)


def element_state(project, inspection):
    d = zlib.decompressobj()
    raw = d.decompress(project, LIMIT + 1)
    require(len(raw) <= LIMIT and d.eof and not d.unused_data and not d.unconsumed_tail, 'invalid compressed project')
    nodes = [n for n in ET.fromstring(inspection).iter('Node') if n.get('id') == '100' and n.get('format') == 'VST3']
    require(len(nodes) == 1, 'ambiguous plugin node')
    token = nodes[0].get('state', '')
    state = memoryblock(token)
    require(raw.count(token.encode('ascii')) == 1, 'inspection not bound to native project')
    return state


def bespoke_state(project):
    require(project.count(b'VC2!') == 1, 'ambiguous VST state marker')
    i = project.index(b'VC2!')
    require(i >= 4, 'missing state length')
    size = struct.unpack_from('<I', project, i - 4)[0]
    require(9 <= size <= LIMIT and i + size <= len(project), 'invalid state length')
    return project[i:i + size]


def component_state(blob):
    require(len(blob) >= 9 and blob[:4] == b'VC2!', 'invalid state envelope')
    size = struct.unpack_from('<I', blob, 4)[0]
    require(size + 9 == len(blob) and blob[-1] == 0, 'invalid XML extent')
    root = ET.fromstring(blob[8:-1])
    nodes = root.findall('IComponent')
    require(root.tag == 'VST3PluginState' and len(nodes) == 1 and nodes[0].text, 'missing or ambiguous component')
    return memoryblock(nodes[0].text)


def archive(path, pin):
    with path.open('rb') as f:
        raw = f.read(LIMIT + 1)
    require(len(raw) <= LIMIT and sha(raw) == pin, 'archive hash mismatch')
    z = zipfile.ZipFile(io.BytesIO(raw))
    try:
        infos = z.infolist()
        require(len(infos) <= 512 and len(set(z.namelist())) == len(infos), 'ambiguous archive')
        require(sum(i.file_size for i in infos) <= 64 * LIMIT and all(i.file_size <= LIMIT for i in infos), 'archive bounds exceeded')
        require(z.testzip() is None, 'archive CRC failure')
    except Exception:
        z.close()
        raise
    return z


def report(element, bespoke):
    rows = []
    with archive(element, PINS[0]) as e, archive(bespoke, PINS[1]) as b:
        for name in ('golden-receipt', 'freeze-socket'):
            case = name + '-windows-48k-256-841-stopped'
            p = 'campaign/' + case + '/'
            es = element_state(e.read(p + 'audition.els'), e.read(p + 'save/session-inspect.xml'))
            bs = bespoke_state(b.read(p + 'audition.bsk'))
            ec, bc = component_state(es), component_state(bs)
            require(es == bs and ec == bc, 'cross-host state differs')
            results = {}
            for host, z in [('element', e), ('bespoke', b)]:
                for phase in ('save', 'restore'):
                    obs = json.loads(z.read(p + phase + '/adapter.json'))
                    require((obs['host'], obs['phase'], obs['case_id']) == (host, phase, case), 'receipt identity mismatch')
                    require(obs['status'] in ('PASS', 'FAIL', 'BLOCKED', 'SKIP'), 'invalid status')
                    results[host + '_' + phase] = obs['status']
            rows.append(dict(case=case, state_bytes=len(es), state_sha256=sha(es), component_bytes=len(ec),
                             component_sha256=sha(ec), archived_adapter_status=results))
    return dict(scope='offline historical byte comparison only', native_execution=False, qualification_unchanged=True, cases=rows)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('element', type=Path)
    p.add_argument('bespoke', type=Path)
    args = p.parse_args()
    print(json.dumps(report(args.element, args.bespoke), indent=2, sort_keys=True))
