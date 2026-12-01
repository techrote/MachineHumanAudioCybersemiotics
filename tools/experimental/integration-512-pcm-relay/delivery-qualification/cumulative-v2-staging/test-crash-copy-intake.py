"""Run on retained synthetic fault copies, never on live sessions."""
import hashlib, json, pathlib, shutil, subprocess, sys, tempfile
P = pathlib.Path
HERE = P(__file__).resolve().parent
TOOL = HERE / 'crash-copy-intake-v2.cjs'
checks = []
rows = []
def ck(name, cond):
    if not cond: raise AssertionError(name)
    checks.append(name)
def run(*args):
    return subprocess.run(['node', str(TOOL), *map(str,args)], capture_output=True, timeout=30)
def digest(b): return hashlib.sha256(b).hexdigest()
def snap(p):
    return {x.relative_to(p).as_posix(): (None if x.is_dir() else digest(x.read_bytes())) for x in p.rglob('*')}
def capture(kind, root):
    r=run('capture',kind,root)
    if r.returncode: raise RuntimeError(r.stderr.decode())
    return r.stdout
def main():
    faults=P(sys.argv[1]); receipt=P(sys.argv[2]); assert not receipt.exists()
    with tempfile.TemporaryDirectory(prefix='mhac-intake-') as td:
        work=P(td)
        for lock in sorted(faults.glob('*/session.*.lock')):
            kind='integration' if lock.name.endswith('.live75.lock') else 'interaction'
            root=lock.parent/'session'; original=snap(lock.parent)
            record=capture(kind,root); obj=json.loads(record)
            ck(kind+' actual lock pinned',any(e['path']=='sibling-lock' and e['sha256']==digest(lock.read_bytes()) for e in obj['entries']))
            rp=work/'receipt.json'; rp.write_bytes(record)
            ck(kind+' exact receiving match',run('verify',kind,root,rp,digest(record)).returncode==0)
            ck(kind+' original bytes unchanged',snap(lock.parent)==original)
            rows.append({'kind':kind,'disposition':obj['disposition'],'additionalConcerns':obj['additionalConcerns'],'receiptSha256':digest(record)})
            if kind=='interaction' and obj['disposition']=='VISIBLE_RECORDS_CONSISTENT_HOLD': control=lock.parent
        ck('twelve actual process-cut copies',len(rows)==12)
        ck('one partial WAV observed',sum(bool(r['additionalConcerns']) for r in rows)==1)
        def fixture():
            dest=work/'copy'; shutil.rmtree(dest,ignore_errors=True); shutil.copytree(control,dest)
            return dest/'session',dest/'session.dialogue072.lock'
        def check_change(name,mutate):
            root,lock=fixture(); record=capture('interaction',root); rp.write_bytes(record); mutate(root,lock)
            before=snap(root.parent); r=run('verify','interaction',root,rp,digest(record))
            ck(name,r.returncode==2); ck(name+' evidence unchanged',snap(root.parent)==before)
        check_change('altered lock bytes refused',lambda r,l:l.write_bytes(l.read_bytes()+b'x'))
        check_change('missing lock refused',lambda r,l:l.unlink())
        check_change('extra empty directory refused',lambda r,l:(r/'empty').mkdir())
        check_change('extra file refused',lambda r,l:(r/'extra').write_bytes(b'x'))
        check_change('removed recording refused',lambda r,l:(r/'01-cue.wav').unlink())
        root,lock=fixture(); record=capture('interaction',root); rp.write_bytes(record)
        ck('bad external digest refused',run('verify','interaction',root,rp,'0'*64).returncode==2)
        ck('wrong laboratory refused',run('verify','integration',root,rp,digest(record)).returncode==2)
        # Rehash malformed WAV metadata to demonstrate independent header check.
        f=root/'01-cue.wav'; b=bytearray(f.read_bytes()); b[24:28]=(8000).to_bytes(4,'little'); f.write_bytes(b)
        t=root/'dialogue.json'; trace=json.loads(t.read_text());trace[0]['wavs']['cue']['sha256']=digest(b);t.write_text(json.dumps(trace))
        old=subprocess.check_output(['node',str(HERE/'diagnose-crash-v2.cjs'),'interaction',str(root)])
        ck('old diagnostic accepts rehashed wrong sample rate',json.loads(old)['disposition']=='VISIBLE_RECORDS_CONSISTENT_HOLD')
        new=json.loads(capture('interaction',root)); ck('new diagnostic flags wrong sample rate',new['disposition']=='INTEGRITY_CONCERNS_HOLD' and new['additionalConcerns']==['noncanonical-16k-mono-pcm:session/01-cue.wav'])
        root,lock=fixture(); (root/'extra').hardlink_to(root/'01-cue.wav'); ck('hardlinked input refused',run('capture','interaction',root).returncode==2)
        root,lock=fixture(); (root/'extra').symlink_to(root/'01-cue.wav'); ck('symlink input refused',run('capture','interaction',root).returncode==2)
    result={'result':'PASS','scope':'native Linux synthetic fault copies, no recovery or Windows claim','node':subprocess.check_output(['node','-v'],text=True).strip(),'python':sys.version,'sourceSha256':digest(TOOL.read_bytes()),'checks':checks,'count':len(checks),'rows':rows}
    with receipt.open('x') as f: json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps({'result':'PASS','count':len(checks),'cases':len(rows)}))
if __name__=='__main__':main()
