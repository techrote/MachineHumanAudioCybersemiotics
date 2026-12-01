"""Refs #512/#456: re-execute fixed v2 capture scenarios, including conflict state.
Supplement to receiving intake; does not authenticate browser or operator evidence.
"""
import argparse, copy, hashlib, importlib.util, json, platform, subprocess, tempfile, zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
INTAKE = 'a2b3133c56d6a1d8ef7d38c5c1e6f886d7129af11d853940e2c86980c41183db'

def need(ok, message):
    if not ok: raise ValueError(message)

need(hashlib.sha256((HERE/'intake-successor-evidence.py').read_bytes()).hexdigest() == INTAKE, 'intake source pin mismatch')
spec = importlib.util.spec_from_file_location('intake', HERE/'intake-successor-evidence.py')
i = importlib.util.module_from_spec(spec); spec.loader.exec_module(i)
e = i.e

def normalized(state, kind):
    state = copy.deepcopy(state)
    if kind == 'integration':
        for w in state['recordings']: w['relative'] = w['relative'].replace('\\','/')
    return state

def scenario(runtime, kind, node):
    with tempfile.TemporaryDirectory(prefix='mhac conflict reconstruction ') as d:
        work = Path(d); e.copy_runtime(runtime, work)
        desk = e.Desk(work, kind, node)
        try:
            if kind == 'integration':
                desk.step({'op':'preset','name':'repair','policy':'dependency'})
                desk.state(); stale = desk.rev; desk.step({'op':'step'}); action = {'op':'step'}
            else:
                def send(op, loss='clean'):
                    return {'type':'send','op':op,'id':23,'seq':1,'prev':0,'loss':loss}
                desk.step(send('observe')); desk.step(send('apply','reply')); desk.step(send('intent'))
                desk.state(); stale = desk.rev; desk.step({'type':'commit','id':23}); action = {'type':'ack','id':23}
            current = desk.state(); before = e.inventory(desk.root)
            status, response, _ = desk.raw(action, stale)
            need(status == 409 and response['current'] == current, kind+' conflict response mismatch')
            need(e.inventory(desk.root) == before and desk.state() == current, kind+' conflict mutated session')
            desk.step(action); final = desk.state()
            need(final != current, kind+' deliberate action made no progress')
            recordings = e.check_wavs(desk.root, final, kind)
            wavs = {n:h for n,h in e.inventory(desk.root).items() if n.endswith('.wav')}
        finally: desk.stop()
        return current, final, recordings, wavs

def qualify(results, summary_sha, runtime_zip, node='node'):
    s, roots, before = i.inspect(results, summary_sha)
    need(i.sha(runtime_zip) == e.RUNTIME, 'runtime archive mismatch')
    need(subprocess.check_output([node,'--version'], text=True).strip() == 'v22.16.0', 'exact Node required')
    reports = []
    with tempfile.TemporaryDirectory(prefix='mhac conflict runtime ') as d:
        runtime = Path(d)
        with zipfile.ZipFile(runtime_zip) as z: z.extractall(runtime)  # exact pinned archive only
        e.verify_runtime(runtime)
        for kind in e.KINDS:
            conflict, final, count, wavs = scenario(runtime, kind, node)
            for root in roots:
                m = i.strict(root/'manifest.json')
                if m['kind'] != kind: continue
                for label, expected in [('conflict', conflict), ('final', final)]:
                    need(normalized(i.strict(root/(label+'.json')),kind) == normalized(expected,kind), kind+' '+m['origin']+' '+label+' scenario mismatch')
                need(count == m['recordings'] and wavs == {n:h for n,h in e.inventory(root/'session').items() if n.endswith('.wav')}, kind+' '+m['origin']+' scenario recording mismatch')
                reports.append({'kind':kind,'origin':m['origin'],'manifest_sha256':i.sha(root/'manifest.json'),'conflict_match':True,'final_match':True,'recordings_matched':count})
    need(e.inventory(results) == before and i.sha(runtime_zip) == e.RUNTIME, 'inputs changed')
    return {'result':'SCENARIO_PASS_BROWSER_INCOMPLETE' if s['browser'] != 'PASS' else 'SCENARIO_PASS', 'summary_sha256':summary_sha,'runtime_archive_sha256':e.RUNTIME,'intake_sha256':INTAKE,'script_sha256':i.sha(Path(__file__)),'replay_platform':platform.platform(),'capture_platform_reported':s['platform'],'browser_capture_reported':s['browser'],'input_unchanged':True,'comparisons':reports,'scope':'fixed capture scenario re-execution over native HTTP; supplement to cold resume, not browser authentication or independent acceptance'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--results',type=Path,required=True);p.add_argument('--summary-sha256',required=True);p.add_argument('--runtime-zip',type=Path,required=True);p.add_argument('--receipt',type=Path,required=True);p.add_argument('--node',default='node');a=p.parse_args()
    need(not a.receipt.exists() and not a.receipt.resolve().is_relative_to(a.results.resolve()),'receipt must be new and external')
    r=qualify(a.results,a.summary_sha256,a.runtime_zip,a.node);e.dump(a.receipt,r);print(json.dumps(r,indent=2));return 0 if r['result']=='SCENARIO_PASS' else 2

if __name__=='__main__':raise SystemExit(main())
