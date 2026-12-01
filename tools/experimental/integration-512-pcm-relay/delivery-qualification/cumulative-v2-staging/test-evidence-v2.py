"""Actual native HTTP capture and offline intake, not browser evidence."""
import argparse, importlib.util, json, shutil, tempfile, unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location('evidence',Path(__file__).with_name('evidence-v2.py'));e=importlib.util.module_from_spec(spec);spec.loader.exec_module(e)
p=argparse.ArgumentParser();p.add_argument('--runtime',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--node',default='node');a=p.parse_args();a.out.mkdir(exist_ok=False,parents=True)
checks=[]
def check(name,value):e.need(value,name);checks.append(name)
with tempfile.TemporaryDirectory(prefix='mhac native capture ') as d:
    work=Path(d);e.copy_runtime(a.runtime,work)
    for kind in e.KINDS:
        desk=e.Desk(work,kind,a.node)
        try:
            if kind=='integration':
                desk.step({'op':'preset','name':'repair','policy':'dependency'});desk.state();stale=desk.rev;desk.step({'op':'step'});action={'op':'step'}
            else:
                send=lambda op,loss='clean':{'type':'send','op':op,'id':23,'seq':1,'prev':0,'loss':loss}
                desk.step(send('observe'));desk.step(send('apply','reply'));desk.step(send('intent'));desk.state();stale=desk.rev;desk.step({'type':'commit','id':23});action={'type':'ack','id':23}
            before=e.inventory(desk.root);status,conflict,_=desk.raw(action,stale);check(kind+' conflict HTTP 409',status==409);check(kind+' conflict no file changes',e.inventory(desk.root)==before);check(kind+' conflict current state',desk.state()==conflict['current']);desk.step(action);final=desk.state();check(kind+' explicit progress',final!=conflict['current']);root=desk.root
        finally:desk.stop()
        f=work/(kind+'-final.json');c=work/(kind+'-conflict.json');e.dump(f,final);e.dump(c,conflict['current']);dest=a.out/kind
        m=e.retain(kind,root,f,c,dest,'native-http',e.sha(Path(__file__)));check(kind+' exact retained inventory',e.verify(dest)==m);check(kind+' native cold resume',e.resume_verify(dest,a.runtime,a.node)==m['recordings']);check(kind+' retained evidence unmodified',e.verify(dest)==m)
        for mode in ('altered-wav','missing-wav','extra-wav','altered-export','missing-export','same-final-conflict','wrong-pin','duplicate-path'):
            bad=work/(kind+'-'+mode);shutil.copytree(dest,bad);manifest=e.load(bad/'manifest.json');wav=next((bad/'session').rglob('*.wav'));f=bad/'final.json'
            if mode=='altered-wav':b=bytearray(wav.read_bytes());b[-1]^=1;wav.write_bytes(b)
            elif mode=='missing-wav':wav.unlink()
            elif mode=='extra-wav':shutil.copy2(wav,wav.with_name('extra.wav'))
            elif mode=='altered-export':f.write_text('{}')
            elif mode=='missing-export':f.unlink()
            elif mode=='same-final-conflict':shutil.copy2(f,bad/'conflict.json')
            elif mode=='wrong-pin':manifest['runtime_archive_sha256']='0'*64
            elif mode=='duplicate-path':
                s=e.load(f)
                if kind=='integration':s['recordings'].append(s['recordings'][0])
                else:s['trace'].append(s['trace'][0])
                f.write_text(json.dumps(s))
            # Recompute inventory for semantic faults to exercise deeper gate, not only checksum.
            if mode in ('same-final-conflict','duplicate-path','extra-wav','altered-wav','missing-wav'):manifest['files']={k:v for k,v in e.inventory(bad).items() if k!='manifest.json'}
            (bad/'manifest.json').write_text(json.dumps(manifest))
            try:e.verify(bad)
            except (ValueError,KeyError,FileNotFoundError):check(kind+' rejects '+mode,True)
            else:raise AssertionError('false accept '+mode)
        try:e.retain(kind,root,work/(kind+'-final.json'),c,dest,'native-http',e.sha(Path(__file__)))
        except FileExistsError:check(kind+' no overwrite',True)
        else:raise AssertionError('overwrote evidence')
print(json.dumps({'result':'PASS','count':len(checks),'checks':checks,'recordings':{k:e.verify(a.out/k)['recordings'] for k in e.KINDS},'platform':e.platform.platform(),'scope':'native HTTP only'},indent=2))
