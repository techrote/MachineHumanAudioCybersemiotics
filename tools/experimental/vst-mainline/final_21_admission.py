"""Re-admit exact fresh inputs and actual staged delivery before archive creation."""
from pathlib import Path
from final_21_inventory import files, need, sha, verify as verify_inventory


def verify_payload(root, expected):
    actual = files(root)
    need(set(actual) == set(expected), 'payload inventory: '+str(root))
    need(all(actual[n].read_bytes() == data for n, data in expected.items()), 'payload bytes: '+str(root))


def verify_provenance(intake, receipt, suite_digest):
    for k in ('run', 'artifact_id'):
        need(type(intake[k]) is int and intake[k] > 0, 'source-suite provenance: '+k)
    need(intake == {**receipt, 'run':intake['run'], 'artifact_id':intake['artifact_id'], 'artifact_sha256':suite_digest}, 'fresh intake differs')


def admit_final(out, lock, catalogue, host, source, tree, suite, donor, renderer, preset_check):
    from tts_fresh_intake import admit, archive, parse
    from tts_composition_replay import (DONORS, TRACKS, EDITIONS, GAINS, component,
        input_files, mix, plan, verify_bundles, wave_check)
    from verify_cumulative_host import verify as verify_host
    from verify_final_composition import verify as verify_composition
    out = Path(out)
    tts = out/'Qualification/TTS'
    intake = parse((tts/'intake.json').read_bytes())
    raw = suite.read_bytes()
    digest = sha(raw)
    outer = archive(raw)
    receipt, waves = admit(outer, source, tree, 'windows-x64')
    verify_provenance(intake, receipt, digest)
    receipt['artifact_sha256'] = digest
    for wave, payload in waves.items():
        verify_payload(tts/'Payloads'/wave, {n:b for n,b in payload.items() if not n.split('/')[0].endswith('.vst3')})
    verify_payload(tts/'SourceSuiteEvidence', {n:b for n,b in outer.items() if not n.endswith('.zip')})
    bank, scores, expected = plan(receipt, waves, donor.read_bytes())
    verify_payload(tts/'CompositionInputs', input_files(bank, scores))
    verify_bundles(receipt, waves, out/'VST3/Instruments')
    replay = tts/'CompositionReplay'
    result = parse((replay/'composition-replay.json').read_bytes())
    need(result['composition_donor_sha256'] == DONORS['windows-x64'], 'composition donor mismatch')
    renderer_sha = sha(renderer.read_bytes())
    composition = verify_composition(replay, result, receipt, bank, TRACKS, EDITIONS, expected, component, wave_check, mix, GAINS, renderer_sha)
    host_summary = verify_host(lock, catalogue, host, source)
    rows = {p['bundle']:p for p in catalogue['plugins']}
    for m, row in receipt['modules'].items():
        c = rows[m+'.vst3']
        for k, v in {'parameters':row['parameter_ids'], 'version':row['version'], 'bundle_version':row['version'], 'wave':row['wave'], 'package_sha256':row['package_sha256'], 'run':intake['run'], 'artifact_id':intake['artifact_id'], 'artifact_sha256':digest}.items():
            need(c[k] == v, 'TTS catalogue receipt: '+m+'/'+k)
    inventory = verify_inventory(out, lock, catalogue, receipt, bank, TRACKS, preset_check, install_edits=True)
    return {'scope':'exact-checkout delivery admission; not independent application-host or physical acceptance', 'source':source, 'tree':tree, 'inventory':inventory, 'composition':composition, 'host':host_summary, 'source_suite_sha256':digest, 'renderer_sha256':renderer_sha}


def verify_cold_archive(archive_path, expected, manifest_bytes, temp_root=None):
    import re
    import stat
    import tempfile
    import zipfile
    prefix = 'MHAC-VST3/'
    names = {prefix+n for n in expected} | {prefix+'SHA256SUMS'}
    with zipfile.ZipFile(archive_path) as z:
        members = z.infolist()
        need(all(i.orig_filename == i.filename for i in members), 'cold archive unsafe path: normalized ZIP member name')
        need(len(members) == len(names) and {i.filename for i in members} == names, 'cold archive inventory')
        need(len({i.filename.casefold() for i in members}) == len(names), 'cold archive case collision')
        for i in members:
            need(stat.S_IFMT(i.external_attr >> 16) in (0, stat.S_IFREG) and not i.is_dir(), 'cold archive nonregular member')
            need(all(p and p not in ('.','..') and not p.endswith(('.', ' ')) and not re.search(r'[\\:<>"|?*\x00-\x1f]',p) and not re.fullmatch(r'CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]',p.split('.')[0],re.I) for p in i.filename.split('/')), 'cold archive unsafe path')
        with tempfile.TemporaryDirectory(prefix='mh21-', dir=temp_root) as tmp:
            z.extractall(tmp)
            actual = files(Path(tmp)/'MHAC-VST3')
            need(set(actual) == set(expected)|{'SHA256SUMS'}, 'cold extraction inventory')
            need(actual['SHA256SUMS'].read_bytes() == manifest_bytes, 'cold extraction manifest')
            need(all(sha(actual[n].read_bytes()) == digest for n,digest in expected.items()), 'cold extraction bytes')
    return {'members':len(names), 'manifest_members':len(expected), 'scope':'cold extracted file bytes; no native host execution'}
