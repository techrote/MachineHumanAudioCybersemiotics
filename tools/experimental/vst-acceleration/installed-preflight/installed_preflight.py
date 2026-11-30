"""Refs #607 #845. Read-only installed VST3 byte witness; not a host scan or installer."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import tempfile
import zipfile


def digest(data):
    return hashlib.sha256(data).hexdigest()


def file_digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def ordinary(path):
    s = path.lstat()
    return not (stat.S_ISLNK(s.st_mode) or getattr(s, 'st_file_attributes', 0) & 0x400)


def expected(package, sha, source):
    if not re.fullmatch('[0-9a-f]{40}', source) or file_digest(package) != sha:
        raise ValueError('source format or package SHA256 mismatch')
    result = {}
    with zipfile.ZipFile(package) as z:
        names = z.namelist()
        if len(names) != len({n.casefold() for n in names}):
            raise ValueError('ambiguous archive paths')
        cat = json.loads(z.read('MHAC-VST3/Catalogue/catalogue.json'))
        if cat['source'] != source:
            raise ValueError('catalogue source mismatch')
        for p in cat['plugins']:
            b, kind = p['bundle'], p['kind']
            if (not re.fullmatch(r'[A-Za-z0-9_-]+\.vst3', b) or
                    kind not in ('Instruments', 'Effects') or p['source'] != source or b.casefold() in result):
                raise ValueError('invalid catalogue row')
            prefix = f'MHAC-VST3/VST3/{kind}/{b}/'
            files = {}
            for n in names:
                if not n.startswith(prefix + 'Contents/') or n.endswith('/'):
                    continue
                rel = n[len(prefix):]
                if any(not part or part in ('.', '..') or ':' in part or '\\' in part for part in rel.split('/')):
                    raise ValueError('unsafe bundle member')
                files[rel] = digest(z.read(n))
            binary = f'Contents/x86_64-win/{b}'
            if files.get(binary) != p['binary_sha256'] or 'Contents/Resources/moduleinfo.json' not in files:
                raise ValueError('archive binary or moduleinfo mismatch')
            result[b.casefold()] = (b, files)
    if not result:
        raise ValueError('empty catalogue')
    return result


def inventory(spec, roots):
    # Explicit caller-supplied directories only. Do not recurse into a VST3 bundle during discovery.
    roots = [Path(os.path.abspath(r)) for r in roots]
    seen = {k: [] for k in spec}
    errors = []
    for i, root in enumerate(roots):
        if not root.is_dir() or not ordinary(root) or any(not ordinary(p) for p in root.parents):
            raise ValueError(f'not an ordinary scan root: {root}')
        if any(root == r or root in r.parents or r in root.parents for r in roots[:i]):
            raise ValueError('overlapping scan roots')
        for base, dirs, files in os.walk(root, followlinks=False, onerror=lambda e: errors.append(str(e))):
            for name in sorted(dirs + files):
                p = Path(base) / name
                key = name.casefold()
                if key in spec:
                    seen[key].append(p)
                if name in dirs and (key.endswith('.vst3') or not ordinary(p)):
                    dirs.remove(name)
                    if not ordinary(p):
                        errors.append(f'skipped reparse directory: {p}')
    rows = []
    for key, (bundle, wanted) in sorted(spec.items()):
        locations = seen[key]
        findings = []
        if len(locations) != 1:
            findings.append('missing bundle' if not locations else 'duplicate bundle name')
        for p in locations:
            if not ordinary(p) or not p.is_dir():
                findings.append(f'not an ordinary directory bundle: {p}')
                continue
            actual = {}
            contents = p / 'Contents'
            if not contents.is_dir() or not ordinary(contents):
                findings.append(f'missing or unsafe Contents: {p}')
                continue
            for base, dirs, files in os.walk(contents, followlinks=False, onerror=lambda e: findings.append(str(e))):
                for name in sorted(dirs + files):
                    f = Path(base) / name
                    if not ordinary(f):
                        findings.append(f'reparse member: {f}')
                        if name in dirs:
                            dirs.remove(name)
                    elif name in files:
                        if not f.is_file():
                            findings.append(f'not a regular file: {f}')
                        else:
                            actual[f.relative_to(p).as_posix()] = file_digest(f)
            for rel in sorted(set(wanted) | set(actual)):
                if rel not in actual:
                    findings.append(f'missing: {rel}')
                elif rel not in wanted:
                    findings.append(f'unexpected: {rel}')
                elif actual[rel] != wanted[rel]:
                    findings.append(f'changed: {rel}')
        rows.append({'bundle': bundle, 'locations': list(map(str, locations)), 'findings': findings})
    return {'status': 'fail' if errors or any(r['findings'] for r in rows) else 'pass',
            'scan_errors': errors, 'bundles': rows,
            'scope': 'Known bundle names and exact Contents bytes in explicitly listed roots only; not host discovery, class collision scan of renamed bundles, native execution or listening.'}


def exercise(package, sha, source):
    spec = expected(package, sha, source)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / 'scan'
        root.mkdir()
        with zipfile.ZipFile(package) as z:
            for n in z.namelist():
                parts = PurePosixPath(n).parts
                if len(parts) > 5 and parts[:2] == ('MHAC-VST3', 'VST3') and parts[3].casefold() in spec and parts[4] == 'Contents':
                    rel = '/'.join(parts[4:])
                    if rel in spec[parts[3].casefold()][1]:
                        dst = root / parts[3] / rel
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        dst.write_bytes(z.read(n))
        clean = inventory(spec, [root])
        if clean['status'] != 'pass':
            raise AssertionError(clean)
        b, wanted = next(iter(spec.values()))
        target = root / b / next(iter(wanted))
        original = target.read_bytes()
        controls = []
        def reject(label):
            if inventory(spec, [root])['status'] != 'fail':
                raise AssertionError(label)
            controls.append(label)
        target.write_bytes(original + b'!'); reject('changed member'); target.write_bytes(original)
        target.unlink(); reject('missing member'); target.write_bytes(original)
        extra = root / b / 'Contents' / 'unexpected.bin'
        extra.write_bytes(b'x'); reject('extra member'); extra.unlink()
        other = root / 'old'; other.mkdir()
        (other / b.lower()).mkdir(); reject('case-insensitive duplicate'); (other / b.lower()).rmdir()
        moved = root / 'hidden'; (root / b).rename(moved); reject('missing bundle')
        (root / b).write_bytes(b'MZ'); reject('legacy flat module'); (root / b).unlink(); moved.rename(root / b)
        try:
            inventory(spec, [root, other])
        except ValueError:
            controls.append('overlapping roots')
        else:
            raise AssertionError('overlapping roots')
        for wrong_sha, wrong_source, label in [('0'*64, source, 'wrong package digest'), (sha, '0'*40, 'wrong source')]:
            try:
                expected(package, wrong_sha, wrong_source)
            except ValueError:
                controls.append(label)
            else:
                raise AssertionError(label)
        if inventory(spec, [root])['status'] != 'pass':
            raise AssertionError('restored baseline')
        return {'status': 'pass', 'bundle_count': len(spec), 'contents_files': sum(len(v[1]) for v in spec.values()),
                'negative_controls': controls, 'scope': 'Actual archive bytes copied into temporary simulated installation; no installed owner system or host execution.'}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('package', type=Path)
    ap.add_argument('--sha256', required=True)
    ap.add_argument('--source', required=True)
    ap.add_argument('--root', action='append', type=Path, default=[])
    ap.add_argument('--exercise', action='store_true')
    a = ap.parse_args()
    if bool(a.root) == a.exercise:
        ap.error('choose --exercise or one or more --root arguments')
    try:
        r = exercise(a.package, a.sha256, a.source) if a.exercise else inventory(expected(a.package, a.sha256, a.source), a.root)
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as e:
        r = {'status': 'fail', 'error': str(e)}
    r.update(source=a.source, package_sha256=a.sha256)
    print(json.dumps(r, indent=2))
    return 0 if r['status'] == 'pass' else 1


if __name__ == '__main__':
    raise SystemExit(main())
