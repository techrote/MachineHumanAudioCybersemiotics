"""Regression: direct capture-bank import must not overwrite an existing directory."""
import pathlib
import runpy
import sys
import tempfile

P = pathlib.Path
build = runpy.run_path(str(P(__file__).with_name('capture-score.py')))['build']
base, archive = map(P, sys.argv[1:])
with tempfile.TemporaryDirectory() as tmp:
    existing = P(tmp) / 'existing'
    existing.mkdir()
    sentinel = existing / 'bank.json'
    sentinel.write_bytes(b'owner score sentinel\n')
    try:
        build(base, [archive], existing)
    except FileExistsError:
        pass
    else:
        raise AssertionError('Existing bank accepted')
    assert sentinel.read_bytes() == b'owner score sentinel\n'
    assert set(existing.iterdir()) == {sentinel}
    fresh = P(tmp) / 'fresh'
    build(base, [archive], fresh)
    assert {p.name for p in fresh.iterdir()} == {'bank.json', 'scores.json', 'capture-score.html'}
    print('PASS: existing bank preserved; new bank created')
