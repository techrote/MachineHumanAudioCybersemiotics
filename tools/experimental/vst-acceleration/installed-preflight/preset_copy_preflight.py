"""Refs #607 #626 #845. Read-only stock preset copy witness; not host import.

Pass the copied Presets directory with its original relative paths intact, not
an editable user preset library. Extra user files are not inspected or removed.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import stat
import struct
import zipfile


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'duplicate JSON key: {key}')
        result[key] = value
    return result


def inspect_preset(data, cid):
    if len(data) < 76 or data[:8] != b'VST3\x01\x00\x00\x00':
        raise ValueError('invalid preset header/version')
    if data[8:40].decode('ascii').upper() != cid:
        raise ValueError('component CID mismatch')
    offset, = struct.unpack_from('<q', data, 40)
    if not 48 <= offset <= len(data) - 8 or data[offset:offset+4] != b'List':
        raise ValueError('invalid chunk list offset')
    count, = struct.unpack_from('<I', data, offset+4)
    if not count or count > 64 or offset + 8 + count*20 != len(data):
        raise ValueError('invalid chunk list size')
    chunks = {}
    ranges = []
    for i in range(count):
        key, start, size = struct.unpack_from('<4sqq', data, offset+8+i*20)
        if key in chunks or start < 48 or size < 0 or start+size > offset:
            raise ValueError('duplicate or out-of-bounds chunk')
        chunks[key] = size
        if size:
            ranges.append((start, start+size))
    ranges.sort()
    if any(a[1] > b[0] for a, b in zip(ranges, ranges[1:])) or not chunks.get(b'Comp'):
        raise ValueError('overlapping chunks or missing component state')
    return chunks[b'Comp']


def stock(package, sha, source, count):
    with package.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != sha:
            raise ValueError('package digest mismatch')
    with zipfile.ZipFile(package) as z:
        if len(z.namelist()) != len({n.casefold() for n in z.namelist()}):
            raise ValueError('ambiguous archive paths')
        cat = json.loads(z.read('MHAC-VST3/Catalogue/catalogue.json'), object_pairs_hook=unique)
        if not re.fullmatch('[0-9a-f]{40}', source) or cat['source'] != source:
            raise ValueError('catalogue source mismatch')
        ids = {}
        for row in cat['plugins']:
            b = row['bundle']
            cid = row['classes']['Audio Module Class'].upper()
            if (not re.fullmatch(r'[A-Za-z0-9_-]+\.vst3', b) or b in ids or
                    b.casefold() in {k.casefold() for k in ids} or cid in ids.values() or
                    not re.fullmatch('[0-9A-F]{32}', cid) or row['source'] != source):
                raise ValueError('invalid catalogue identity')
            ids[b] = cid
        result = {}
        for n in z.namelist():
            if not n.startswith('MHAC-VST3/Presets/') or not n.lower().endswith('.vstpreset'):
                continue
            rel = n.removeprefix('MHAC-VST3/Presets/')
            parts = rel.split('/')
            if (len(parts) < 2 or parts[0] not in ids or
                    any(not p or p in ('.', '..') or p.endswith(('.', ' ')) or
                        re.search(r'[<>:"\\|?*\x00-\x1f]', p) for p in parts)):
                raise ValueError(f'unsafe or unknown preset path: {rel}')
            data = z.read(n)
            size = inspect_preset(data, ids[parts[0]])
            result[rel] = (ids[parts[0]], hashlib.sha256(data).hexdigest(), size)
        if len(result) != count or count <= 0:
            raise ValueError(f'expected {count} stock presets, found {len(result)}')
        return result


def ordinary(path):
    s = path.lstat()
    return not (stat.S_ISLNK(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 0x400)


def verify(expected, root):
    root = Path(root.absolute())
    if not root.is_dir() or any(not ordinary(p) for p in (root, *root.parents)):
        raise ValueError('unsafe preset root')
    rows = []
    for rel, (cid, sha, size) in sorted(expected.items()):
        p = root.joinpath(*rel.split('/'))
        status = 'pass'
        try:
            if any(not ordinary(q) for q in (p, *p.parents) if q != root and root in q.parents):
                raise ValueError('unsafe preset path')
            if not p.is_file() or p.stat().st_size > 16*1024*1024:
                raise ValueError('not an ordinary bounded preset file')
            data = p.read_bytes()
            inspect_preset(data, cid)
            if hashlib.sha256(data).hexdigest() != sha:
                raise ValueError('stock preset bytes changed')
        except (OSError, ValueError) as e:
            status = str(e)
        rows.append({'path': rel, 'component_cid': cid, 'state_bytes': size, 'status': status})
    return {'status': 'pass' if all(r['status'] == 'pass' for r in rows) else 'fail',
            'counts': dict(Counter(r['status'] for r in rows)), 'presets': rows,
            'scope': 'Original stock preset paths, envelope and bytes only; not host import or user-edited state.'}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('package', type=Path)
    ap.add_argument('--sha256', required=True)
    ap.add_argument('--source', required=True)
    ap.add_argument('--count', required=True, type=int)
    ap.add_argument('--root', required=True, type=Path)
    a = ap.parse_args()
    try:
        result = verify(stock(a.package, a.sha256, a.source, a.count), a.root)
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as e:
        result = {'status': 'fail', 'error': str(e)}
    result.update(source=a.source, package_sha256=a.sha256)
    print(json.dumps(result, indent=2))
    return 0 if result['status'] == 'pass' else 1


if __name__ == '__main__':
    raise SystemExit(main())
