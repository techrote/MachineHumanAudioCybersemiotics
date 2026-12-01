"""Refs #512/#456. Offline receiving-side replay of returned v2 evidence.
Transfer integrity and executable reconstruction, not authentication or approval.
"""
import argparse, hashlib, importlib.util, json, platform, re, subprocess, sys, tempfile, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCES = {
    'evidence-v2.py': 'd9fd206ef318ac02cad525c374eff4df63aa1e1ac344e59562530227b5fba3da',
    'test-browser-evidence-v2.py': '4c24831c5b3d7f76c12d91b8a9cc61e8fab8e7ad155bdd596740152f1ab99852',
    'qualify-successor-evidence.py': 'e6f41c10e453788f8e5ff35590e8528d032fbbaf881a89ea68611d35f9b24a60',
    'test-evidence-v2.py': 'e9d1332b866cb575af6241cde79345f7dce2b295e808ba423d188037c5cf5dc4',
}

def need(ok, message):
    if not ok: raise ValueError(message)

def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()

def strict(path):
    def pairs(items):
        result = {}
        for k, v in items:
            need(k not in result, 'duplicate JSON key: '+k); result[k] = v
        return result
    def constant(s): raise ValueError('nonfinite JSON constant: '+s)
    return json.loads(path.read_text(encoding='utf8'), object_pairs_hook=pairs, parse_constant=constant)

for name, digest in SOURCES.items():
    need(sha(HERE/name) == digest, 'intake source pin mismatch: '+name)
spec = importlib.util.spec_from_file_location('evidence_v2', HERE/'evidence-v2.py')
e = importlib.util.module_from_spec(spec); spec.loader.exec_module(e)

NATIVE = ('conflict HTTP 409','conflict no file changes','conflict current state','explicit progress',
          'exact retained inventory','native cold resume','retained evidence unmodified','rejects altered-wav',
          'rejects missing-wav','rejects extra-wav','rejects altered-export','rejects missing-export',
          'rejects same-final-conflict','rejects wrong-pin','rejects duplicate-path','no overwrite')
BROWSER = {
    'integration': ['#presetStart HTTP 200','#step HTTP 200','#step HTTP 409',
                    'integration stale action leaves every session file unchanged',
                    'integration refreshed export equals conflict state','integration no automatic retry after conflict export',
                    '#step HTTP 200','integration deliberate fresh dispatch changes session','integration audio remains paused'],
    'interaction': ['[data-op="observe"] HTTP 200','[data-op="apply"] HTTP 200','[data-op="intent"] HTTP 200',
                    '[data-local="commit"] HTTP 200','[data-local="ack"] HTTP 409',
                    'interaction stale action leaves every session file unchanged',
                    'interaction refreshed export equals conflict state','interaction no automatic retry after conflict export',
                    '[data-local="ack"] HTTP 200','interaction deliberate fresh acknowledgement changes session','interaction audio remains paused'],
}
for kind in e.KINDS:
    BROWSER[kind] += [kind+' '+x for x in ('no uncaught browser errors','final export equals server state',
                      'no browser errors after final refresh','clean process exit','lock released',
                      'retained final export and cold-resumed session agree')]

def capture(root, kind, origin, capture_platform, script, manifest_hash, count):
    need(not root.is_symlink() and not getattr(root,'is_junction',lambda:False)(), 'linked capture root')
    m = strict(root/'manifest.json')
    need(m == e.verify(root), 'manifest parser disagreement')
    need(m['kind']==kind and m['origin']==origin and m['platform']==capture_platform, 'capture origin/platform mismatch')
    need(m['capture_script_sha256']==SOURCES[script] and m['collector_sha256']==SOURCES['evidence-v2.py'], 'capture source mismatch')
    need(type(count) is int and count==m['recordings'] and sha(root/'manifest.json')==manifest_hash, 'capture count or manifest pin mismatch')
    for name in ('final.json','conflict.json'): strict(root/name)
    return root

def inspect(results, expected_summary):
    need(not results.is_symlink() and not getattr(results,'is_junction',lambda:False)(), 'linked results root')
    before = e.inventory(results)
    need(re.fullmatch('[0-9a-f]{64}',expected_summary) is not None and before.get('summary.json')==expected_summary, 'returned summary pin mismatch')
    s = strict(results/'summary.json'); p = s['platform']; n = strict(results/'native.log'); b = strict(results/'browser.json')
    need(strict(results/'browser.log')==b, 'browser stdout/receipt mismatch')
    need(s['runner_sha256']==SOURCES['qualify-successor-evidence.py'] and s['staging_parent']==e.HEAD and s['runtime_archive_sha256']==e.RUNTIME, 'summary source/runtime mismatch')
    need(s['input_unchanged'] is True and s['node']=='v22.16.0' and s['native']=='PASS' and 'error' not in s, 'incomplete native gate')
    need(isinstance(p,str) and bool(p) and n['platform']==b['platform']==p and b['node']==s['node'], 'capture platform disagreement')
    need(n['result']=='PASS' and n['count']==32 and n['checks']==[k+' '+x for k in e.KINDS for x in NATIVE], 'native check sequence mismatch')
    need(set(n['recordings'])==set(s['native_manifests'])==set(e.KINDS), 'native desk set mismatch')
    roots = [capture(results/'native'/k,k,'native-http',p,'test-evidence-v2.py',s['native_manifests'][k],n['recordings'][k]) for k in e.KINDS]
    need(before.get('browser.json')==s['browser_receipt_sha256'], 'browser receipt pin mismatch')
    need(b['script_sha256']==SOURCES['test-browser-evidence-v2.py'] and b['collector_sha256']==SOURCES['evidence-v2.py'] and b['staging_parent']==e.HEAD and b['runtime_archive_sha256']==e.RUNTIME and b['runtime_manifest_sha256']==e.RUNTIME_MANIFEST, 'browser source/runtime mismatch')
    retained = b['retained']; need(set(retained)<=set(e.KINDS), 'unexpected browser desk')
    for k in e.KINDS:
        if k in retained:
            v=retained[k]; roots.append(capture(results/'browser'/k,k,'ordinary-browser',p,'test-browser-evidence-v2.py',v['manifest_sha256'],v['recordings']))
    need((results/'browser').is_dir() and {x.name for x in (results/'browser').iterdir()}==set(retained), 'unlisted browser captures')
    need({x.name for x in (results/'native').iterdir()}==set(e.KINDS), 'unlisted native captures')
    need(set(x.name for x in results.iterdir())=={'summary.json','native.log','browser.json','browser.log','native','browser'}, 'unlisted result entries')
    if s['browser']=='PASS':
        need(s['result']==b['result']=='PASS' and b['failure'] is None and b['page_errors']==[] and set(retained)==set(e.KINDS), 'incomplete browser PASS')
        need(b['checks']==BROWSER['integration']+BROWSER['interaction'], 'browser check sequence mismatch')
        attempts=b['attempted_navigation']
        need(len(attempts)==4 and all(re.fullmatch(k+r' http://127\.0\.0\.1:\d+/',x) for k,x in zip(('integration','integration','interaction','interaction'),attempts)) and attempts[0]==attempts[1] and attempts[2]==attempts[3], 'browser navigation mismatch')
        need(isinstance(b['browser'],str) and bool(b['browser']), 'browser version absent')
    else:
        need(s['result']=='INCOMPLETE' and s['browser']==b['result']=='BLOCKED' and 'ERR_BLOCKED_BY_ADMINISTRATOR' in str(b['failure']), 'unsupported incomplete disposition')
        need(all(all(x in b['checks'] for x in BROWSER[k]) for k in retained), 'partial retained browser checks absent')
    return s, roots, before

def intake(results, summary_sha, runtime_zip, node):
    s, roots, before=inspect(results,summary_sha)
    need(sha(runtime_zip)==e.RUNTIME,'runtime archive mismatch')
    need(subprocess.check_output([node,'--version'],text=True).strip()=='v22.16.0','exact Node required')
    replays=[]
    with tempfile.TemporaryDirectory(prefix='mhac offline intake ') as d:
        runtime=Path(d)
        with zipfile.ZipFile(runtime_zip) as z:z.extractall(runtime)  # exact pinned archive only
        e.verify_runtime(runtime)
        for root in roots:
            m=strict(root/'manifest.json'); count=e.resume_verify(root,runtime,node)
            replays.append({'kind':m['kind'],'origin':m['origin'],'recordings':count,'manifest_sha256':sha(root/'manifest.json')})
    need(e.inventory(results)==before and sha(runtime_zip)==e.RUNTIME,'input changed during intake')
    return {'result':'REPLAY_PASS' if s['browser']=='PASS' else 'REPLAY_PASS_BROWSER_INCOMPLETE',
            'capture_platform_reported':s['platform'],'replay_platform':platform.platform(),
            'browser_capture_reported':s['browser'],'summary_sha256':summary_sha,'input_unchanged':True,
            'runtime_archive_sha256':e.RUNTIME,'intake_sha256':sha(Path(__file__)),'replays':replays,
            'scope':'offline software reconstruction; capture metadata is not authenticated; no independent review, physical or human acceptance'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--results',type=Path,required=True);p.add_argument('--summary-sha256',required=True);p.add_argument('--runtime-zip',type=Path,required=True);p.add_argument('--receipt',type=Path,required=True);p.add_argument('--node',default='node');a=p.parse_args()
    need(not a.receipt.exists() and not a.receipt.resolve().is_relative_to(a.results.resolve()),'receipt must be new and outside returned evidence')
    r=intake(a.results,a.summary_sha256,a.runtime_zip,a.node);e.dump(a.receipt,r);print(json.dumps(r,indent=2));return 0 if r['result']=='REPLAY_PASS' else 2

if __name__=='__main__':sys.exit(main())
