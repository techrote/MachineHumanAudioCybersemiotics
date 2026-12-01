"""Actual native counterexamples to final-only replay; no browser PASS fixture."""
import argparse, importlib.util, json, shutil, tempfile
from pathlib import Path
spec=importlib.util.spec_from_file_location('scenario',Path(__file__).with_name('replay-conflict-scenario-v2.py')); r=importlib.util.module_from_spec(spec);spec.loader.exec_module(r)
i=r.i
p=argparse.ArgumentParser();p.add_argument('--results',type=Path,required=True);p.add_argument('--runtime-zip',type=Path,required=True);a=p.parse_args();checks=[]
def put(path,obj):path.write_text(json.dumps(obj,indent=2)+'\n',encoding='utf8')
def check(name,ok):r.need(ok,name);checks.append(name)
original=r.e.inventory(a.results)
with tempfile.TemporaryDirectory(prefix='mhac conflict counterexample ') as d:
    for kind in r.e.KINDS:
        root=Path(d)/kind;shutil.copytree(a.results,root)
        f=root/'native'/kind/'conflict.json';state=i.strict(f)
        if kind=='integration':state['scheduler']['spent']+=1
        else:state['advice']='synthetic substituted conflict export'
        put(f,state);m=i.strict(f.parent/'manifest.json');m['files']['conflict.json']=i.sha(f);put(f.parent/'manifest.json',m)
        s=i.strict(root/'summary.json');s['native_manifests'][kind]=i.sha(f.parent/'manifest.json');put(root/'summary.json',s);pin=i.sha(root/'summary.json')
        old=i.intake(root,pin,a.runtime_zip,'node');check(kind+' final-only replay accepts rehashed altered conflict',old['result']=='REPLAY_PASS_BROWSER_INCOMPLETE')
        before=r.e.inventory(root)
        try:r.qualify(root,pin,a.runtime_zip)
        except ValueError as exc:check(kind+' scenario replay rejects altered conflict',str(exc)==kind+' native-http conflict scenario mismatch')
        else:raise AssertionError('false acceptance: '+kind)
        check(kind+' rejected input unchanged',r.e.inventory(root)==before)
check('original evidence unchanged',r.e.inventory(a.results)==original)
print(json.dumps({'result':'PASS','count':len(checks),'checks':checks,'scope':'synthetic rehashed conflict mutations; real native replay; no browser/Windows claim'},indent=2))
