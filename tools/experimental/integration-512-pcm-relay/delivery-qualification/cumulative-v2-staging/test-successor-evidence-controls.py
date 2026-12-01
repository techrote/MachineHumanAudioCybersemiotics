"""Synthetic receipt controls plus actual retained-session semantic mismatch tests."""
import argparse, copy, importlib.util, json, shutil, tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('runner',HERE/'qualify-successor-evidence.py');q=importlib.util.module_from_spec(spec);spec.loader.exec_module(q);e=q.e
p=argparse.ArgumentParser();p.add_argument('--results',type=Path,required=True);p.add_argument('--runtime',type=Path,required=True);p.add_argument('--node',default='node');a=p.parse_args();b=e.load(a.results/'browser.json');root=a.results/'browser';checks=[]
def expect_refusal(name,fn):
    try:fn()
    except (ValueError,KeyError,FileNotFoundError):checks.append(name)
    else:raise AssertionError('false acceptance: '+name)
e.need(b['result']=='BLOCKED' and q.browser_disposition(2,b,root)=='BLOCKED','expected real blocked fixture');checks.append('actual policy-block receipt remains BLOCKED')
for key,value in [('script_sha256','0'*64),('collector_sha256','0'*64),('runtime_archive_sha256','0'*64),('platform','other platform')]:
    r=copy.deepcopy(b);r[key]=value;expect_refusal('reject changed '+key,lambda:q.browser_disposition(2,r,root))
expect_refusal('reject blocked receipt with success exit',lambda:q.browser_disposition(0,b,root))
r=copy.deepcopy(b);r['result']='PASS';r['failure']=None;expect_refusal('reject zero-exit PASS with no ended sessions',lambda:q.browser_disposition(0,r,root))
with tempfile.TemporaryDirectory(prefix='mhac evidence controls ') as t:
    t=Path(t)
    for k in e.KINDS:
        src=a.results/'native'/k
        expect_refusal(k+' native cannot substitute for browser',lambda:q.verify_capture(src,k,'ordinary-browser',HERE/'test-browser-evidence-v2.py'))
        bad=t/k;shutil.copytree(src,bad);m=e.load(bad/'manifest.json');f=bad/'final.json';s=e.load(f)
        if k=='integration':s['initialized']=False
        else:s['advice']='fabricated final state'
        f.write_text(json.dumps(s),encoding='utf8');m['files']['final.json']=e.sha(f);(bad/'manifest.json').write_text(json.dumps(m),encoding='utf8')
        e.verify(bad);checks.append(k+' checksums alone cannot detect semantic export substitution')
        expect_refusal(k+' actual cold resume rejects rehashed semantic mismatch',lambda:e.resume_verify(bad,a.runtime,a.node))
print(json.dumps({'result':'PASS','count':len(checks),'checks':checks,'scope':'synthetic receipt controls and actual native cold-resume negative controls; no browser PASS'},indent=2))
