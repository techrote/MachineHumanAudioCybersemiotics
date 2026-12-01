"""Refs #512/#456: type-aware receiving replay of frozen v2 captures.
Supersedes loose receiving comparisons; does not change capture/runtime identities.
"""
import argparse, importlib.util, json, math, platform, subprocess, tempfile, shutil, zipfile
from pathlib import Path
from hashlib import sha256

HERE = Path(__file__).resolve().parent
SCENARIO = 'd08c20c55499592674df22a73fb231bd82bf641a8f26ca8f72f7f632eb7c7b91'

def need(ok, message):
    if not ok: raise ValueError(message)

def strict(path):
    def pairs(items):
        result = {}
        for k, v in items:
            need(k not in result, 'duplicate JSON key: '+k); result[k] = v
        return result
    def finite(s):
        n = float(s); need(math.isfinite(n), 'nonfinite JSON number: '+s); return n
    def constant(s): raise ValueError('nonfinite JSON constant: '+s)
    return json.loads(path.read_text(encoding='utf8'), object_pairs_hook=pairs,
                      parse_constant=constant, parse_float=finite)

def equal(a, b):
    if type(a) is bool or type(b) is bool: return type(a) is type(b) and a == b
    if type(a) in (int, float) and type(b) in (int, float):
        return all(type(n) is int or math.isfinite(n) for n in (a,b)) and a == b
    if type(a) is not type(b): return False
    if isinstance(a, dict): return a.keys() == b.keys() and all(equal(a[k], b[k]) for k in a)
    if isinstance(a, list): return len(a) == len(b) and all(equal(x,y) for x,y in zip(a,b))
    return a == b

need(sha256((HERE/'replay-conflict-scenario-v2.py').read_bytes()).hexdigest() == SCENARIO, 'scenario source pin mismatch')
spec = importlib.util.spec_from_file_location('scenario', HERE/'replay-conflict-scenario-v2.py')
r = importlib.util.module_from_spec(spec); spec.loader.exec_module(r)
i, e = r.i, r.e

def inspect(results, pin):
    # Do not replace or repin the historical collector; use its structural gate,
    # then impose typed receipt and state constraints on the same immutable input.
    s, roots, before = i.inspect(results, pin)
    s = strict(results/'summary.json'); n = strict(results/'native.log')
    b = strict(results/'browser.json')
    need(equal(b, strict(results/'browser.log')), 'typed browser receipt disagreement')
    need(type(n['count']) is int and n['count'] == 32, 'native count type mismatch')
    for root in roots:
        m = strict(root/'manifest.json')
        need(type(m['recordings']) is int and m['recordings'] > 0, 'manifest count type mismatch')
        need(equal(m, e.verify(root)), 'typed manifest disagreement')
        for label in ('conflict','final'): strict(root/(label+'.json'))
    return s, roots, before

def cold(root, runtime, node):
    m = strict(root/'manifest.json'); kind = m['kind']
    with tempfile.TemporaryDirectory(prefix='mhac typed cold ') as d:
        work = Path(d); e.copy_runtime(runtime, work)
        session = work/'cumulative-v2-staging'/'Runs-v2'/(kind+'-evidence')/'session'
        session.parent.mkdir(parents=True); shutil.copytree(root/'session',session)
        desk = e.Desk(work,kind,node,session)
        try:
            observed = desk.state(); expected = strict(root/'final.json')
            need(equal(r.normalized(observed,kind),r.normalized(expected,kind)),kind+' typed cold final mismatch')
        finally: desk.stop()
        need(e.check_wavs(session,expected,kind)==m['recordings'],'cold recording mismatch')

def qualify(results, pin, runtime_zip, node='node'):
    s, roots, before = inspect(results,pin)
    need(i.sha(runtime_zip)==e.RUNTIME,'runtime archive mismatch')
    need(subprocess.check_output([node,'--version'],text=True).strip()=='v22.16.0','exact Node required')
    reports=[]
    with tempfile.TemporaryDirectory(prefix='mhac typed runtime ') as d:
        runtime=Path(d)
        with zipfile.ZipFile(runtime_zip) as z: z.extractall(runtime)  # exact archive pin above
        e.verify_runtime(runtime)
        for kind in e.KINDS:
            conflict,final,count,wavs=r.scenario(runtime,kind,node)
            for root in roots:
                m=strict(root/'manifest.json')
                if m['kind']!=kind: continue
                for label,expected in [('conflict',conflict),('final',final)]:
                    need(equal(r.normalized(strict(root/(label+'.json')),kind),r.normalized(expected,kind)),kind+' typed '+label+' scenario mismatch')
                need(count==m['recordings'] and wavs=={n:h for n,h in e.inventory(root/'session').items() if n.endswith('.wav')},kind+' scenario WAV mismatch')
                cold(root,runtime,node)
                reports.append({'kind':kind,'origin':m['origin'],'manifest_sha256':i.sha(root/'manifest.json'),'typed_conflict_final_cold_match':True,'recordings':count})
    need(e.inventory(results)==before and i.sha(runtime_zip)==e.RUNTIME,'input changed')
    return {'result':'TYPED_REPLAY_PASS' if s['browser']=='PASS' else 'TYPED_REPLAY_PASS_BROWSER_INCOMPLETE',
            'summary_sha256':pin,'runtime_archive_sha256':e.RUNTIME,'scenario_sha256':SCENARIO,
            'verifier_sha256':i.sha(Path(__file__)),'replay_platform':platform.platform(),
            'capture_platform_reported':s['platform'],'browser_capture_reported':s['browser'],
            'input_unchanged':True,'comparisons':reports,
            'scope':'fixed scenario and retained cold resume; finite JSON numbers with runtime numeric precision; no operator authentication, independent, physical or human acceptance'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--results',type=Path,required=True);p.add_argument('--summary-sha256',required=True);p.add_argument('--runtime-zip',type=Path,required=True);p.add_argument('--receipt',type=Path,required=True);p.add_argument('--node',default='node');a=p.parse_args()
    need(not a.receipt.exists() and not a.receipt.resolve().is_relative_to(a.results.resolve()),'receipt must be new and external')
    report=qualify(a.results,a.summary_sha256,a.runtime_zip,a.node);e.dump(a.receipt,report);print(json.dumps(report,indent=2));return 0 if report['result']=='TYPED_REPLAY_PASS' else 2

if __name__=='__main__': raise SystemExit(main())
