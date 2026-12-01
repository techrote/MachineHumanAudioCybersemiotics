"""Verify the final owner-facing Windows bundle and preset inventory."""
import hashlib
import re
from pathlib import Path


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def files(root):
    need(root.is_dir() and not root.is_symlink(), 'missing/nonregular root')
    nodes = list(root.rglob('*'))
    names = [p.relative_to(root).as_posix().casefold() for p in nodes]
    need(len(names) == len(set(names)), 'case collision')
    need(all(not p.is_symlink() and (p.is_file() or p.is_dir()) for p in nodes), 'nonregular member')
    return {p.relative_to(root).as_posix(): p for p in nodes if p.is_file()}


def verify(root, lock, catalogue, intake, bank, tracks, preset_check, *, install_edits=False):
    """Bind actual owner bank and module bytes to exact catalogue and fresh TTS bank.

    The 17-plugin collector owns base receipts; the caller authenticates the TTS
    intake, composition donor and host receipts before invoking this gate.
    """
    root = Path(root)
    rows = catalogue['plugins']
    pinned = {p['bundle']: p for p in lock['plugins']}
    by_name = {p['bundle']: p for p in rows}
    need(len(rows) == len(by_name) == len(pinned) == 21 and set(by_name) == set(pinned), 'module population')
    source = catalogue['source']
    need(re.fullmatch('[0-9a-f]{40}', source) and intake['source'] == source, 'source identity')
    need(all(p['classes'] == pinned[n]['classes'] and p['source'] == source for n, p in by_name.items()), 'catalogue identity')
    need(len({c for p in rows for c in p['classes'].values()}) == 42, 'CID collision')
    expected_bundles = set()
    actual_files = files(root/'VST3')
    for n, row in by_name.items():
        kind = row['kind']
        need(kind in ('Instruments', 'Effects') and n.endswith('.vst3'), 'bundle kind/name')
        expected_bundles.add(kind+'/'+n)
        binary = kind+'/'+n+'/Contents/x86_64-win/'+n
        need(binary in actual_files and sha(actual_files[binary].read_bytes()) == row['binary_sha256'], 'delivered binary: '+n)
    need(all(len(n.split('/')) > 2 for n in actual_files) and { '/'.join(n.split('/')[:2]) for n in actual_files } == expected_bundles, 'unexpected VST3 payload')
    preset_root = root/'Presets'
    actual = files(preset_root)
    tts = {m+'.vst3' for m in intake['modules']}
    need(tts == {n for n,p in pinned.items() if p['origin'] != 'corrected17'} and len(tts) == 4, 'TTS population')
    expected = {}
    fresh_bank = {}
    for module, row in intake['modules'].items():
        bundle = module+'.vst3'
        need(by_name[bundle]['binary_sha256'] == row['binary_sha256'] and by_name[bundle]['classes']['Audio Module Class'] == row['processor'], 'TTS receipt binding')
        track_names = [t for t,pair in tracks.items() if pair[0] == module]
        need(len(track_names) == 1 and len(row['presets']) == 4, 'fresh preset population')
        track = track_names[0]
        for name, digest in row['presets'].items():
            key = track+'/'+Path(name).name
            need(key not in fresh_bank and key in bank and bank[key][0] == track and sha(bank[key][1]) == digest, 'fresh preset identity')
            fresh_bank[key] = bundle+'/'+name
            expected[bundle+'/'+name] = bank[key][1]
    need(len(bank) == 18 and len(fresh_bank) == 16, 'composition bank population')
    edits = {}
    for key in set(bank)-set(fresh_bank):
        track, data = bank[key]
        module, preset = tracks[track]
        need(track in ('logos', 'articulum') and key == track+'/'+preset, 'unexpected performance edit')
        path = module+'.vst3/Performance/'+preset
        edits[path] = data
    need(len(edits) == 2 and {p.split('/')[0] for p in edits} == {'MHACLogos.vst3', 'MHACArticulum.vst3'}, 'edited preset population')
    expected.update(edits)
    present_tts = {n for n in actual if n.split('/')[0] in tts}
    need(present_tts == (set(expected)-set(edits) if install_edits else set(expected)), 'TTS preset inventory')
    need(all(actual[n].read_bytes() == expected[n] for n in present_tts), 'TTS preset bytes')
    base = {n:p for n,p in actual.items() if n.split('/')[0] not in tts}
    counts = {n:0 for n in by_name}
    for n,p in base.items():
        bundle = n.split('/')[0]
        need(bundle in by_name and n.lower().endswith('.vstpreset'), 'unexpected base preset path')
        preset_check(p.read_bytes(), by_name[bundle]['classes']['Audio Module Class'])
        counts[bundle] += 1
    need(len(base) == 48 and all(counts[n] == by_name[n]['presets'] for n in by_name if n not in tts), 'base preset population')
    for n,data in expected.items():
        bundle = n.split('/')[0]
        need(n.lower().endswith('.vstpreset'), 'TTS preset extension')
        preset_check(data, by_name[bundle]['classes']['Audio Module Class'])
        counts[bundle] += 1
    need(sum(counts.values()) == 66, 'total preset population')
    if install_edits:
        for n,data in edits.items():
            p = preset_root/n
            need(not p.exists() and not p.is_symlink(), 'edited preset destination occupied')
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open('xb') as stream:
                stream.write(data)
        for n in tts:
            by_name[n]['presets'] = counts[n]
    else:
        need(all(by_name[n]['presets'] == counts[n] for n in tts), 'final catalogue preset count')
    need(len(files(preset_root)) == 66, 'final owner preset population')
    return {'modules':21, 'cids':42, 'presets':66, 'per_bundle':counts, 'source':source}
