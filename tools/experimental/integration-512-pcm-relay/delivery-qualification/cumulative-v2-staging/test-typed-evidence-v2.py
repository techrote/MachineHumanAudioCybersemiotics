"""Native end-to-end type substitution witnesses against actual retained v2 capture."""
import argparse, importlib.util, json, shutil, tempfile, zipfile
from pathlib import Path
spec=importlib.util.spec_from_file_location('typed',Path(__file__).with_name('verify-typed-evidence-v2.py'));t=importlib.util.module_from_spec(spec);spec.loader.exec_module(t)
p=argparse.ArgumentParser();p.add_argument('--results',type=Path,required=True);p.add_argument('--runtime-zip',type=Path,required=True);a=p.parse_args();checks=[]
i,e,r=t.i,t.e,t.r

def check(name,ok):t.need(ok,name);checks.append(name)
def put(path,obj):path.write_text(json.dumps(obj,indent=2)+'\n',encoding='utf8')
def refuse(name,fn,expected):
    try:fn()
    except ValueError as exc:check(name,expected in str(exc))
    else:raise AssertionError('false acceptance: '+name)
original=e.inventory(a.results)
with tempfile.TemporaryDirectory(prefix='mhac typed controls ') as d:
    d=Path(d)
    t.need(i.sha(a.runtime_zip)==e.RUNTIME,'runtime pin');runtime=d/'runtime';runtime.mkdir()
    with zipfile.ZipFile(a.runtime_zip) as z:z.extractall(runtime)
    e.verify_runtime(runtime)
    cases=[('integration','conflict',('scheduler','jobs',0,'priority'),False),
           ('integration','final',('initialized',),1),
           ('interaction','conflict',('requester','app','delivery','committed'),1),
           ('interaction','final',('requester','app','effects'),True)]
    for idx,(kind,label,path,value) in enumerate(cases):
        root=d/str(idx);shutil.copytree(a.results,root)
        f=root/'native'/kind/(label+'.json');state=i.strict(f);parent=state
        for key in path[:-1]:parent=parent[key]
        old=parent[path[-1]];check(kind+' '+label+' substitution differs in JSON type',type(old) is not type(value) and old==value)
        parent[path[-1]]=value;put(f,state)
        mf=f.parent/'manifest.json';m=i.strict(mf);m['files'][f.name]=i.sha(f);put(mf,m)
        s=i.strict(root/'summary.json');s['native_manifests'][kind]=i.sha(mf);put(root/'summary.json',s);pin=i.sha(root/'summary.json')
        before=e.inventory(root)
        check(kind+' '+label+' old combined scenario accepts',r.qualify(root,pin,a.runtime_zip)['result']=='SCENARIO_PASS_BROWSER_INCOMPLETE')
        if label=='final':
            check(kind+' old cold intake accepts',i.intake(root,pin,a.runtime_zip,'node')['result']=='REPLAY_PASS_BROWSER_INCOMPLETE')
            refuse(kind+' typed cold directly rejects',lambda:t.cold(f.parent,runtime,'node'),kind+' typed cold final mismatch')
        refuse(kind+' '+label+' typed replay rejects',lambda:t.qualify(root,pin,a.runtime_zip),kind+' typed '+label+' scenario mismatch')
        check(kind+' '+label+' rejected copy unchanged',e.inventory(root)==before)
    for idx,number in enumerate(('1e999','-1e999')):
        root=d/('overflow'+str(idx));shutil.copytree(a.results,root)
        f=root/'native'/'integration'/'conflict.json';f.write_text(f.read_text().replace('"spent": 77440','"spent": '+number),encoding='utf8')
        mf=f.parent/'manifest.json';m=i.strict(mf);m['files'][f.name]=i.sha(f);put(mf,m)
        s=i.strict(root/'summary.json');s['native_manifests']['integration']=i.sha(mf);put(root/'summary.json',s);pin=i.sha(root/'summary.json')
        check(number+' old structural inspection accepts',bool(i.inspect(root,pin)))
        refuse(number+' typed parser refuses',lambda:t.inspect(root,pin),'nonfinite JSON number')
    f=d/'literal.json'
    for val in ('NaN','Infinity','-Infinity','{"x":0,"x":1}'):
        f.write_text(val);refuse('reject '+val,lambda:t.strict(f),'duplicate JSON key' if val.startswith('{') else 'nonfinite JSON constant')
    f.write_text('1e308');check('finite large exponent accepted',t.strict(f)==1e308)
    check('JSON Number equality retains 1 vs 1.0',t.equal({'a':[1]}, {'a':[1.0]}))
    check('nested bool/number inequality',not t.equal({'a':[False]}, {'a':[0]}))
    check('nonfinite equality refused',not t.equal(float('inf'),float('inf')))
    report=t.qualify(a.results,i.sha(a.results/'summary.json'),a.runtime_zip)
    check('original positive typed replay',report['result']=='TYPED_REPLAY_PASS_BROWSER_INCOMPLETE' and sum(x['recordings'] for x in report['comparisons'])==13)
check('original input unchanged',e.inventory(a.results)==original)
print(json.dumps({'result':'PASS','count':len(checks),'checks':checks,'scope':'actual retained native capture with synthetic rehashed copies; not Windows/browser acceptance'},indent=2))
