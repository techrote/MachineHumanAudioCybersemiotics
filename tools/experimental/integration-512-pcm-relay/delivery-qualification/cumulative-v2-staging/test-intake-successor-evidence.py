"""Executed receiving-side controls using existing actual native capture; no browser PASS fixture."""
import argparse, importlib.util, json, shutil, tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('intake',HERE/'intake-successor-evidence.py');i=importlib.util.module_from_spec(spec);spec.loader.exec_module(i)
p=argparse.ArgumentParser();p.add_argument('--results',type=Path,required=True);p.add_argument('--runtime-zip',type=Path,required=True);a=p.parse_args();checks=[]
def put(path,obj):path.write_text(json.dumps(obj,indent=2)+'\n',encoding='utf8')
def refuse(name,fn):
    try:fn()
    except (ValueError,KeyError,FileNotFoundError):checks.append(name)
    else:raise AssertionError('false acceptance: '+name)
def rewrite_browser(root,mutate):
    b=i.strict(root/'browser.json');mutate(b);put(root/'browser.json',b);put(root/'browser.log',b)
    s=i.strict(root/'summary.json');s['browser_receipt_sha256']=i.sha(root/'browser.json');put(root/'summary.json',s)
def inspect(root):return i.inspect(root,i.sha(root/'summary.json'))
with tempfile.TemporaryDirectory(prefix='mhac intake controls ') as d:
    d=Path(d)
    def copy():
        root=d/str(len(checks));shutil.copytree(a.results,root);return root
    refuse('out-of-band summary mismatch',lambda:i.inspect(a.results,'0'*64))
    root=copy();s=i.strict(root/'summary.json');s['runner_sha256']='0'*64;put(root/'summary.json',s);refuse('changed runner identity',lambda:inspect(root))
    root=copy();(root/'browser.log').write_text('{}');refuse('browser stdout disagrees',lambda:inspect(root))
    root=copy();n=i.strict(root/'native.log');n['checks'][0]=n['checks'][1];put(root/'native.log',n);refuse('duplicate native check replacing required check',lambda:inspect(root))
    root=copy();n=i.strict(root/'native.log');n['platform']='Windows-synthetic';put(root/'native.log',n);refuse('mixed platform receipt',lambda:inspect(root))
    root=copy();(root/'browser'/'extra').mkdir();refuse('unlisted browser directory',lambda:inspect(root))
    root=copy();(root/'native'/'extra').mkdir();refuse('unlisted native directory',lambda:inspect(root))
    root=copy();rewrite_browser(root,lambda b:b.update(result='PASS',failure=None));s=i.strict(root/'summary.json');s.update(result='PASS',browser='PASS');put(root/'summary.json',s);refuse('false green without browser captures',lambda:inspect(root))
    root=copy();shutil.copytree(root/'native'/'integration',root/'browser'/'integration');m=i.strict(root/'browser'/'integration'/'manifest.json');rewrite_browser(root,lambda b:b['retained'].update(integration={'manifest_sha256':i.sha(root/'browser'/'integration'/'manifest.json'),'recordings':m['recordings']}));refuse('native capture relabelled by receipt',lambda:inspect(root))
    root=copy();(root/'summary.json').write_text('{"result":"PASS",'+(root/'summary.json').read_text()[1:]);refuse('duplicate JSON key',lambda:inspect(root))
    root=copy();f=root/'native'/'interaction'/'final.json';state=i.strict(f);state['advice']='synthetic substituted export';put(f,state);m=i.strict(f.parent/'manifest.json');m['files']['final.json']=i.sha(f);put(f.parent/'manifest.json',m);s=i.strict(root/'summary.json');s['native_manifests']['interaction']=i.sha(f.parent/'manifest.json');put(root/'summary.json',s);inspect(root);checks.append('rehashed semantic substitution passes structural inspection');refuse('actual replay rejects rehashed semantic substitution',lambda:i.intake(root,i.sha(root/'summary.json'),a.runtime_zip,'node'))
    root=copy();s=i.strict(root/'summary.json');s['platform']='Windows-SYNTHETIC-METADATA-ONLY';put(root/'summary.json',s);n=i.strict(root/'native.log');n['platform']=s['platform'];put(root/'native.log',n);rewrite_browser(root,lambda b:b.update(platform=s['platform']));s=i.strict(root/'summary.json');
    for k in i.e.KINDS:
        f=root/'native'/k/'manifest.json';m=i.strict(f);m['platform']=s['platform'];put(f,m);s['native_manifests'][k]=i.sha(f)
    put(root/'summary.json',s);r=i.intake(root,i.sha(root/'summary.json'),a.runtime_zip,'node');assert r['result']=='REPLAY_PASS_BROWSER_INCOMPLETE' and r['capture_platform_reported']!=r['replay_platform'];checks.append('synthetic different-platform metadata stays reported, never upgrades blocked browser')
print(json.dumps({'result':'PASS','count':len(checks),'checks':checks,'scope':'actual native session replay and synthetic mutation controls; no Windows or browser execution claim'},indent=2))
