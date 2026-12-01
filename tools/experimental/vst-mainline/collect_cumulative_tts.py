"""Stage fresh TTS source-suite outputs into a 17-plugin collector directory.

This is an intermediate collection, not final native qualification or release.
"""
import argparse
import hashlib
import json
import re
import subprocess
import time
from pathlib import Path

WORKFLOW = '.github/workflows/mhac-foundry-006-source-suite.yml'
ARTIFACTS = {'MHAC-006-SOURCE-QUALIFICATION-Windows',
             'MHAC-006-SOURCE-QUALIFICATION-windows-2022'}
HERE = Path(__file__).resolve().parent


def need(ok, why):
    if not ok:
        raise ValueError(why)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def select_run(rows, source, event):
    exact = [r for r in rows if r['head_sha'] == source and r['event'] == event
             and r['path'] == WORKFLOW]
    if not exact:
        return None
    run = max(exact, key=lambda r: r['id'])
    if run['status'] != 'completed':
        return None
    need(run['conclusion'] == 'success', 'fresh source-suite failure')
    return run['id']


def select_artifact(rows, run, source):
    matches = [a for a in rows if a['name'] in ARTIFACTS and not a['expired']]
    need(len(matches) == 1, 'fresh Windows artifact missing/ambiguous')
    a = matches[0]
    need(a['workflow_run']['id'] == run and a['workflow_run']['head_sha'] == source,
         'artifact run/source mismatch')
    need(re.fullmatch(r'sha256:[0-9a-f]{64}', a['digest']), 'artifact digest absent')
    need(0 < a['size_in_bytes'] <= 128*1024**2, 'artifact size budget')
    return a


def fetch(api, source, event):
    deadline = time.monotonic()+2400
    while True:
        runs = api('/actions/runs?head_sha='+source+'&event='+event+'&per_page=100')
        rid = select_run(runs['workflow_runs'], source, event)
        if rid is not None:
            break
        need(time.monotonic() < deadline, 'fresh source-suite timeout')
        time.sleep(30)
    a = select_artifact(api(f'/actions/runs/{rid}/artifacts?per_page=100')['artifacts'], rid, source)
    raw = api(f'/actions/artifacts/{a["id"]}/zip', raw=True)
    need(len(raw) == a['size_in_bytes'] and sha(raw) == a['digest'][7:], 'outer archive bytes')
    return raw, {'run': rid, 'artifact_id': a['id'], 'artifact_sha256': sha(raw)}


def stage(out, lock, receipt, waves, outer, provenance):
    cat = out/'Catalogue/catalogue.json'
    inventory = json.loads(cat.read_text(encoding='utf-8'))
    source = receipt['source']
    expected = {p['bundle']:p['classes'] for p in lock['plugins']}
    base = {p['bundle']:p['classes'] for p in lock['plugins'] if p['origin']=='corrected17'}
    rows = inventory['plugins']
    need(inventory['source']==source and len(rows)==len(base)==17 and
         {p['bundle']:p['classes'] for p in rows}==base and all(p['source']==source for p in rows),
         'foundation population/source mismatch')
    need(receipt['platform']=='windows-x64' and len(expected)==21 and
         set(receipt['modules'])=={n[:-5] for n in expected.keys()-base.keys()}, 'TTS population')
    planned = {}
    additions = []
    for module, row in sorted(receipt['modules'].items()):
        bundle = module+'.vst3'
        classes = {'Audio Module Class':row['processor'], 'Component Controller Class':row['controller']}
        need(classes==expected[bundle], 'TTS class mismatch')
        files = waves[row['wave']]
        need(sha(files[row['binary']])==row['binary_sha256'] and row['binary'].startswith(bundle+'/'), 'TTS binary mismatch')
        need(len(row['presets'])==4, 'fresh preset count')
        for name, digest in row['presets'].items():
            need(sha(files[name])==digest, 'TTS preset mismatch')
            planned['Presets/'+bundle+'/'+name] = files[name]
        for name, data in files.items():
            if name.startswith(bundle+'/'):
                planned['VST3/Instruments/'+name] = data
        additions.append(dict(bundle=bundle, name=module, kind='Instruments', source=source,
                              classes=classes, version=row['version'], bundle_version=row['version'],
                              parameters=row['parameter_ids'], binary_sha256=row['binary_sha256'],
                              presets=4, wave=row['wave'], package_sha256=row['package_sha256'], **provenance))
    for wave, files in waves.items():
        for name, data in files.items():
            if not name.split('/')[0].endswith('.vst3'):
                planned['Qualification/TTS/Payloads/'+wave+'/'+name] = data
    for name, data in outer.items():
        if not name.endswith('.zip'):
            planned['Qualification/TTS/SourceSuiteEvidence/'+name] = data
    planned['Qualification/TTS/intake.json'] = (json.dumps({**receipt, **provenance}, indent=2)+'\n').encode()
    all_rows = rows+additions
    need(len({c for p in all_rows for c in p['classes'].values()})==42, 'class collision')
    existing = {p.relative_to(out).as_posix().casefold() for p in out.rglob('*') if p.is_file() or p.is_symlink()}
    seen = set(existing)
    for name in planned:
        key = name.casefold()
        need(key not in seen and not any('/'.join(key.split('/')[:i]) in seen for i in range(1,len(key.split('/')))), 'destination collision')
        need(not (out/name).exists(), 'destination exists')
        seen.add(key)
    for name, data in planned.items():
        dest = out/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    inventory['plugins'] = all_rows
    inventory['qualification_scope'] = '21-plugin staging only; composition and final native host qualification pending'
    tmp = cat.with_suffix('.pending')
    tmp.write_text(json.dumps(inventory, indent=2)+'\n', encoding='utf-8')
    tmp.replace(cat)


def main():
    from release import api
    from tts_fresh_intake import archive, admit
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('out', type=Path)
    p.add_argument('--source', required=True)
    p.add_argument('--event', required=True, choices=('pull_request','workflow_dispatch','push'))
    p.add_argument('--suite-zip', required=True, type=Path)
    a = p.parse_args()
    def git(*args):
        return subprocess.check_output(['git',*args], text=True).strip()
    need(re.fullmatch('[0-9a-f]{40}',a.source) and git('rev-parse','HEAD')==a.source, 'exact checkout')
    lock = json.loads((HERE/'staged-21-source-lock.json').read_text(encoding='utf-8'))
    for name, pin in lock['source_trees'].items():
        need(git('rev-parse',a.source+':tools/experimental/tts-foundry/'+name)==pin, 'source subtree mismatch: '+name)
    tree = git('rev-parse','HEAD^{tree}')
    need(not a.suite_zip.exists() and not a.suite_zip.resolve().is_relative_to(a.out.resolve()), 'suite ZIP must be separate and new')
    raw, provenance = fetch(api,a.source,a.event)
    outer = archive(raw)
    receipt, waves = admit(outer,a.source,tree,'windows-x64')
    with a.suite_zip.open('xb') as stream:
        stream.write(raw)
    stage(a.out,lock,receipt,waves,outer,provenance)


if __name__=='__main__':
    main()
