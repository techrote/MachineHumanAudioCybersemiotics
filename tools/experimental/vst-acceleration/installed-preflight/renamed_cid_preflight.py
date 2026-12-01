"""Refs #607 #845. Static metadata witness for renamed VST3 class collisions.
Companion to installed_preflight.py; never loads plug-ins or modifies scan roots.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import zipfile


def ordinary(p):
    s = p.lstat()
    return not (stat.S_ISLNK(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 0x400)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'duplicate JSON member: {key}')
        result[key] = value
    return result


def module_classes(data):
    # SDK metadata permits trailing commas; tokenize strings intact before stripping them.
    raw = data.decode('utf-8-sig')
    raw = re.sub(r'"(?:\\.|[^"\\])*"|,(?=\s*[}\]])',
                 lambda m: m.group() if m.group().startswith('"') else '', raw)
    rows = json.loads(raw, object_pairs_hook=unique_object)['Classes']
    if not isinstance(rows, list) or not rows:
        raise ValueError('empty or invalid Classes')
    ids = []
    for row in rows:
        cid = row['CID']
        if not isinstance(cid, str) or not re.fullmatch(r'[0-9a-fA-F]{32}', cid):
            raise ValueError('invalid CID')
        ids.append(cid.upper())
    if len(set(ids)) != len(ids):
        raise ValueError('duplicate CID in moduleinfo')
    return set(ids)


def catalogue(package, sha, source):
    with package.open('rb') as f:
        if hashlib.file_digest(f, 'sha256').hexdigest() != sha:
            raise ValueError('package SHA256 mismatch')
    with zipfile.ZipFile(package) as z:
        if len(z.namelist()) != len({n.casefold() for n in z.namelist()}):
            raise ValueError('ambiguous archive paths')
        cat = json.loads(z.read('MHAC-VST3/Catalogue/catalogue.json'), object_pairs_hook=unique_object)
        if cat['source'] != source or not re.fullmatch(r'[0-9a-f]{40}', source):
            raise ValueError('source mismatch')
        known = {}
        names = set()
        for p in cat['plugins']:
            b, k = p['bundle'], p['kind']
            if (not re.fullmatch(r'[A-Za-z0-9_-]+\.vst3', b) or k not in ('Instruments', 'Effects')
                    or p['source'] != source or b.casefold() in names):
                raise ValueError('invalid catalogue row')
            names.add(b.casefold())
            ids = module_classes(z.read(f'MHAC-VST3/VST3/{k}/{b}/Contents/Resources/moduleinfo.json'))
            if ids != {v.upper() for v in p['classes'].values()} or len(ids) != 2:
                raise ValueError('catalogue/moduleinfo mismatch')
            for cid in ids:
                if cid in known:
                    raise ValueError('duplicate catalogue CID')
                known[cid] = b
        if not known:
            raise ValueError('empty catalogue')
    return known


def scan(known, roots):
    roots = [Path(os.path.abspath(r)) for r in roots]
    collisions, unknown = [], []
    examined = 0
    for i, root in enumerate(roots):
        if not root.is_dir() or any(not ordinary(p) for p in (root, *root.parents)):
            raise ValueError(f'unsafe root: {root}')
        if any(root == r or root in r.parents or r in root.parents for r in roots[:i]):
            raise ValueError('overlapping roots')
        for base, dirs, files in os.walk(root, followlinks=False, onerror=lambda e: unknown.append(str(e))):
            for name in sorted(dirs + files):
                p = Path(base) / name
                if name in dirs and (name.lower().endswith('.vst3') or not ordinary(p)):
                    dirs.remove(name)
                if not ordinary(p):
                    if p.is_dir() or name.lower().endswith('.vst3'):
                        unknown.append(f'unsafe path: {p}')
                    continue
                if not name.lower().endswith('.vst3'):
                    continue
                # Known names are already checked byte-for-byte by installed_preflight.py.
                if name.casefold() in {b.casefold() for b in known.values()}:
                    continue
                meta = p / 'Contents' / 'Resources' / 'moduleinfo.json'
                try:
                    if not p.is_dir() or not all(ordinary(q) for q in (meta.parent.parent, meta.parent, meta)):
                        raise ValueError('flat or unsafe module')
                    if not meta.is_file() or meta.stat().st_size > 1024 * 1024:
                        raise ValueError('missing or oversized metadata')
                    ids = module_classes(meta.read_bytes())
                except (OSError, ValueError, KeyError, TypeError) as e:
                    unknown.append(f'{p}: {e}')
                    continue
                examined += 1
                for cid in sorted(ids & known.keys()):
                    collisions.append({'path': str(p), 'CID': cid, 'catalogue_bundle': known[cid]})
    return {'status': 'fail' if collisions else 'inconclusive' if unknown else 'pass',
            'renamed_collisions': collisions, 'unresolved': unknown, 'metadata_examined': examined,
            'scope': 'Unknown bundle names only; static moduleinfo claims, not binary factory identity or host discovery.'}


def self_test():
    a, b, c = 'A'*32, 'B'*32, 'C'*32
    with tempfile.TemporaryDirectory() as t:
        root = Path(t) / 'root'; root.mkdir()
        zpath = Path(t) / 'fixture.zip'; source = '1'*40
        def info(ids):
            return json.dumps({'Classes': [{'CID': x, 'Name': 'literal ,} and ,]'} for x in ids]})
        cat = {'source': source, 'plugins': [{'source': source, 'bundle': 'Known.vst3',
               'kind': 'Instruments', 'classes': {'Component': a, 'Controller': b}}]}
        with zipfile.ZipFile(zpath, 'w') as z:
            z.writestr('MHAC-VST3/Catalogue/catalogue.json', json.dumps(cat))
            z.writestr('MHAC-VST3/VST3/Instruments/Known.vst3/Contents/Resources/moduleinfo.json', info([a,b]))
        sha = hashlib.sha256(zpath.read_bytes()).hexdigest()
        known = catalogue(zpath, sha, source)
        assert known == {a:'Known.vst3', b:'Known.vst3'}
        def put(name, data):
            p = root / name / 'Contents' / 'Resources' / 'moduleinfo.json'
            p.parent.mkdir(parents=True, exist_ok=True); p.write_text(data); return p
        put('Known.vst3', info([a,b]))
        meta = put('Other.vst3', '{"Classes":[{"CID":"'+c+'","Name":"literal ,}",},],}')
        assert scan(known,[root])['status'] == 'pass'
        meta.write_text(info([a.lower(),b]))
        result = scan(known,[root]); assert result['status']=='fail' and len(result['renamed_collisions'])==2
        meta.write_text('{'); assert scan(known,[root])['status']=='inconclusive'
        for raw in ('{"Classes":[{"CID":"'+a+'","CID":"'+c+'"}]}',
                    '{"Classes":[{"CID":"'+a+'"}],"Classes":[{"CID":"'+c+'"}]}'):
            meta.write_text(raw)
            result = scan(known,[root])
            assert result['status']=='inconclusive' and 'duplicate JSON member' in result['unresolved'][0]
        meta.write_text(info([c,c])); assert scan(known,[root])['status']=='inconclusive'
        meta.write_text(info([c])); (root/'Flat.vst3').write_bytes(b'MZ')
        assert scan(known,[root])['status']=='inconclusive'
        (root/'Flat.vst3').unlink(); assert scan(known,[root])['status']=='pass'
        for args in [(zpath,'0'*64,source),(zpath,sha,'0'*40)]:
            try: catalogue(*args)
            except ValueError: pass
            else: raise AssertionError('identity check')
        try: scan(known,[root,meta.parent])
        except ValueError: pass
        else: raise AssertionError('overlap')
    print('PASS: synthetic archive binding, unrelated metadata, renamed pair, malformed/duplicate metadata, flat module, restoration, wrong digest/source, overlapping roots')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('package', type=Path, nargs='?'); ap.add_argument('--sha256'); ap.add_argument('--source')
    ap.add_argument('--root', type=Path, action='append', default=[]); ap.add_argument('--self-test', action='store_true')
    a = ap.parse_args()
    if a.self_test:
        self_test(); return 0
    if not (a.package and a.sha256 and a.source and a.root):
        ap.error('package, --sha256, --source and --root required')
    try: result = scan(catalogue(a.package,a.sha256,a.source),a.root)
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as e:
        result = {'status':'inconclusive','error':str(e)}
    result.update(source=a.source, package_sha256=a.sha256)
    print(json.dumps(result,indent=2)); return {'pass':0,'fail':1,'inconclusive':2}[result['status']]


if __name__ == '__main__':
    raise SystemExit(main())
