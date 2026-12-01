"""Refs #512/#456. Single-command successor evidence gate; never promotes."""
import argparse, importlib.util, json, platform, subprocess, sys, tempfile, zipfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('evidence_v2',HERE/'evidence-v2.py');e=importlib.util.module_from_spec(spec);spec.loader.exec_module(e)

def verify_capture(dest,kind,origin,script):
    m=e.verify(dest);e.need(m['kind']==kind and m['origin']==origin,'capture origin/kind mismatch')
    e.need(m['capture_script_sha256']==e.sha(script) and m['collector_sha256']==e.sha(HERE/'evidence-v2.py'),'capture source mismatch')
    e.need(m['platform']==platform.platform(),'capture platform mismatch')
    return m

def browser_disposition(code,receipt,root):
    e.need(receipt['script_sha256']==e.sha(HERE/'test-browser-evidence-v2.py'),'browser source mismatch')
    e.need(receipt['collector_sha256']==e.sha(HERE/'evidence-v2.py'),'collector source mismatch')
    e.need(receipt['staging_parent']==e.HEAD and receipt['runtime_archive_sha256']==e.RUNTIME and receipt['runtime_manifest_sha256']==e.RUNTIME_MANIFEST,'browser runtime mismatch')
    e.need(receipt['platform']==platform.platform() and receipt['node']=='v22.16.0','browser environment mismatch')
    retained=receipt['retained'];e.need(set(retained)<=set(e.KINDS),'unexpected retained desk')
    for k,v in retained.items():
        dest=root/k;m=verify_capture(dest,k,'ordinary-browser',HERE/'test-browser-evidence-v2.py')
        e.need(v=={'manifest_sha256':e.sha(dest/'manifest.json'),'recordings':m['recordings']},'retained manifest mismatch')
        e.need(k+' retained final export and cold-resumed session agree' in receipt['checks'],'missing resume gate')
    if code==2 and receipt['result']=='BLOCKED' and 'ERR_BLOCKED_BY_ADMINISTRATOR' in str(receipt['failure']):return 'BLOCKED'
    e.need(code==0 and receipt['result']=='PASS' and set(retained)==set(e.KINDS),'incomplete ordinary-browser evidence')
    for k in e.KINDS:
        required=[k+' final export equals server state',k+' clean process exit',k+' lock released',k+' no browser errors after final refresh',k+' refreshed export equals conflict state',k+' no automatic retry after conflict export']
        e.need(all(x in receipt['checks'] for x in required),'missing browser qualification checks: '+k)
    return 'PASS'

def run(cmd,log):
    with log.open('xb') as f:return subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT).returncode

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--runtime-zip',type=Path,required=True);p.add_argument('--out-dir',type=Path,required=True);p.add_argument('--node',default='node');p.add_argument('--chromium');a=p.parse_args();out=a.out_dir.resolve();archive=a.runtime_zip.resolve()
    e.need(e.sha(archive)==e.RUNTIME,'runtime archive mismatch');e.need(subprocess.check_output([a.node,'--version'],text=True).strip()=='v22.16.0','exact Node required');out.mkdir(parents=True,exist_ok=False)
    s={'staging_parent':e.HEAD,'runtime_archive_sha256':e.RUNTIME,'platform':platform.platform(),'python':sys.version,'node':'v22.16.0','native':'NOT_RUN','browser':'NOT_RUN','scope':'author-side synthetic successor evidence only; no independent or physical acceptance'}
    try:
        with tempfile.TemporaryDirectory(prefix='mhac successor evidence ') as t:
            rt=Path(t)/'runtime';rt.mkdir()
            with zipfile.ZipFile(archive) as z:z.extractall(rt) # exact pinned archive only
            e.verify_runtime(rt)
            native=out/'native';log=out/'native.log'
            code=run([sys.executable,'-B',str(HERE/'test-evidence-v2.py'),'--runtime',str(rt),'--out',str(native),'--node',a.node],log)
            n=e.load(log);e.need(code==0 and n['result']=='PASS' and n['count']==32 and len(n['checks'])==32,'native receipt mismatch')
            s['native_manifests']={}
            for k in e.KINDS:
                m=verify_capture(native/k,k,'native-http',HERE/'test-evidence-v2.py');e.need(m['recordings']==n['recordings'][k],'native recording count mismatch');s['native_manifests'][k]=e.sha(native/k/'manifest.json')
            s['native']='PASS'
            br=out/'browser.json';bd=out/'browser';cmd=[sys.executable,'-B',str(HERE/'test-browser-evidence-v2.py'),'--runtime',str(rt),'--receipt',str(br),'--evidence-dir',str(bd),'--node',a.node]
            if a.chromium:cmd+=['--chromium',a.chromium]
            code=run(cmd,out/'browser.log');s['browser']=browser_disposition(code,e.load(br),bd);s['browser_receipt_sha256']=e.sha(br)
    except Exception as ex:s['error']=f'{type(ex).__name__}: {ex}'
    s['input_unchanged']=e.sha(archive)==e.RUNTIME;s['result']='FAIL' if 'error' in s or not s['input_unchanged'] else ('PASS' if s['native']==s['browser']=='PASS' else 'INCOMPLETE')
    s['runner_sha256']=e.sha(Path(__file__));e.dump(out/'summary.json',s);print(json.dumps(s,indent=2));return {'PASS':0,'FAIL':1,'INCOMPLETE':2}[s['result']]
if __name__=='__main__':sys.exit(main())
