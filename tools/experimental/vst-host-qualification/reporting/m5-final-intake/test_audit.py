"""Negative controls for exact-pin intake, plus actual platform swap tests."""
import argparse
import io
from pathlib import Path
import tempfile
import zipfile
import audit


def run(linux, windows):
    checks = []

    def reject(name, call, expected):
        try:
            call()
        except ValueError as e:
            assert expected in str(e), (name, str(e))
            checks.append(name)
        else:
            raise AssertionError(name)

    reject('Linux as Windows', lambda: audit.inspect(linux, 'windows-x64'), 'outer hash')
    reject('Windows as Linux', lambda: audit.inspect(windows, 'linux-x86_64'), 'outer hash')
    with tempfile.TemporaryDirectory() as td:
        p = Path(td) / 'bad.zip'
        p.write_bytes(b'not an archive')
        reject('wrong content', lambda: audit.inspect(p, 'linux-x86_64'), 'outer hash')
        with p.open('wb') as f:
            f.truncate(512*2**20+1)
        reject('outer length bound', lambda: audit.inspect(p, 'linux-x86_64'), 'outer bound')
    reject('duplicate JSON key', lambda: audit.load(b'{"x":1,"x":2}'), 'duplicate JSON')
    for name, entries, msg in [
        ('case collision', [('foo', b'x'), ('FOO', b'y')], 'ZIP name collision'),
        ('ratio bound', [('zeros', b'\0'*2000000)], 'ZIP member bound'),
    ]:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', compression=zipfile.ZIP_DEFLATED) as z:
            for path, data in entries:
                z.writestr(path, data)
        with zipfile.ZipFile(buf) as z:
            reject(name, lambda: audit.check_zip(z), msg)
    return checks


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('linux', type=Path)
    p.add_argument('windows', type=Path)
    a = p.parse_args()
    result = run(a.linux, a.windows)
    print('PASS', len(result), result)
