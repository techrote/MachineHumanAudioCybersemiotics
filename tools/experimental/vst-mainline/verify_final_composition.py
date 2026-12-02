"""Read-only verification of the actual 21-candidate composition replay files."""
import hashlib
import math
import re
from pathlib import Path
from tts_source_profile import HISTORICAL_SOURCE


def need(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def read(root, name):
    p = root / name
    need(p.is_file() and not p.is_symlink(), 'missing/nonregular replay file: ' + name)
    return p.read_bytes()


def verify(root, result, intake, bank, tracks, editions, expected, component, wave_check, mix, gains, renderer_sha):
    """Bank and expected stem pins must come from freshly authenticated suite/donor.

    No receipt alone establishes native execution. Caller binds renderer build provenance.
    """
    root = Path(root)
    for k in ('source', 'tree', 'platform'):
        need(result[k] == intake[k], 'replay identity: ' + k)
    need(result['source_suite_sha256'] == intake['artifact_sha256'], 'suite digest mismatch')
    need(re.fullmatch('[0-9a-f]{64}', renderer_sha) and result['renderer_sha256'] == renderer_sha, 'renderer digest mismatch')
    pinned_tracks = set(tracks) if intake['platform'] == 'windows-x64' and intake['source'] != HISTORICAL_SOURCE else set(tracks) - {'logos', 'articulum'}
    need(len(bank) == 18 and len(tracks) == 4 and len(editions) == 2 and set(expected) == {e+'/'+t for e in editions for t in pinned_tracks}, 'composition population')
    jobs = {'Imports/' + p: (track, p, False) for p, (track, _) in bank.items()}
    jobs.update({edition + '/' + track: (track, track + '/' + pair[1], True)
                 for edition in editions for track, pair in tracks.items()})
    need(len(jobs) == 26 and set(result['records']) == set(jobs), 'replay record population')
    need(set(result['mixes']) == set(editions), 'mix population')
    files = {'composition-replay.json'}
    for key, (track, preset, render) in jobs.items():
        row = intake['modules'][tracks[track][0]]
        data = bank[preset][1]
        state = read(root, key + '.bin')
        log = read(root, key + '.txt')
        marker = ('COLLECTION_TRACK_PASS ' if render else 'COLLECTION_PRESET_PASS ') + track
        need(sum(line == marker or line.startswith(marker + ' ') for line in log.decode().splitlines()) == 1, 'native marker: ' + key)
        need(state == component(data, row['processor']), 'component bytes: ' + key)
        rec = dict(preset_sha256=sha(data), component_sha256=sha(state), binary_sha256=row['binary_sha256'], log_sha256=sha(log))
        files.update((key + '.bin', key + '.txt'))
        if render:
            stem = read(root, key + '.wav')
            wave_check(stem)
            rec['stem_sha256'] = sha(stem)
            need(key not in expected or rec['stem_sha256'] == expected[key], 'M5 stem drift: ' + key)
            files.add(key + '.wav')
        need(result['records'][key] == rec, 'replay receipt mismatch: ' + key)
    for track in ('logos', 'articulum'):
        need(result['records']['Original/' + track]['stem_sha256'] == result['records']['Performance/' + track]['stem_sha256'], 'first-wave stem drift: ' + track)
    for edition in editions:
        data, peak = mix({track: read(root, edition + '/' + track + '.wav') for track in tracks})
        actual = read(root, edition + '/mix.wav')
        rec = result['mixes'][edition]
        need(actual == data and rec['sha256'] == sha(actual) and rec['gains'] == gains, 'mix bytes/gains: ' + edition)
        need(type(rec['peak']) in (int, float) and math.isfinite(rec['peak']) and rec['peak'] == peak and 0 < peak <= .95, 'mix peak: ' + edition)
        files.add(edition + '/mix.wav')
    paths = list(root.rglob('*'))
    need(all(not p.is_symlink() for p in paths), 'replay symlink')
    need({p.relative_to(root).as_posix() for p in paths if p.is_file()} == files, 'unexpected replay payload inventory')
    return {'imports': 18, 'stems': 8, 'mixes': 2, 'files': len(files), 'source': intake['source'], 'tree': intake['tree']}
