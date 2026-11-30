"""Stage exact source blobs into fresh separate lab directories, never checkout or write Git refs."""
import argparse, hashlib, json, re, subprocess
from pathlib import Path

root = Path(__file__).resolve().parent

def blob(b):
    return hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()

def rows():
    seen=set()
    for line in (root/'pins.tsv').read_text(encoding='utf-8').splitlines():
        if not line or line.startswith('#'): continue
        lab,rev,folder,name,sha=line.split('\t')
        if lab not in ('Integration v79','Interaction 072') or folder not in ('integration-512-pcm-relay','interaction-456-situated-relay') or not re.fullmatch(r'[A-Za-z0-9_-]+\.(cjs|html)',name) or not all(re.fullmatch('[0-9a-f]{40}',v) for v in (rev,sha)) or (lab,name) in seen:
            raise ValueError('invalid pin row: '+line)
        seen.add((lab,name)); yield lab,rev,folder,name,sha

def main():
    p=argparse.ArgumentParser(description=__doc__);g=p.add_mutually_exclusive_group(required=True);g.add_argument('--git-repo',type=Path,help='Existing local Git object database with all three exact commits');g.add_argument('--verified-package',type=Path,help='Existing extracted combined closure package; each source blob is checked again');p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    out=a.output.resolve(); source=(a.git_repo or a.verified_package).resolve()
    if out.is_relative_to(source) or out.exists(): p.error('output must be fresh and outside source')
    entries=[]; content=[]
    for lab,rev,folder,name,sha in rows():
        repo_path=f'tools/experimental/{folder}/{name}'
        if a.git_repo:
            obj=f'{rev}:{repo_path}'
            r=subprocess.run(['git','-C',str(source),'show',obj],capture_output=True,timeout=30)
            if r.returncode: raise RuntimeError(f'Git object unavailable: {obj}: {r.stderr.decode(errors="replace")}')
            b=r.stdout
        else: b=(source/lab/name).read_bytes()
        if blob(b)!=sha: raise ValueError(f'Git blob mismatch: {lab}/{name}')
        entries.append(dict(lab=lab,revision=rev,repositoryPath=repo_path,name=name,gitBlob=sha,sha256=hashlib.sha256(b).hexdigest(),bytes=len(b)))
        content.append((lab,name,b))
    # Validate every source before creating output. No generated files or recorded results are copied.
    out.mkdir(parents=True,exist_ok=False)
    for lab,name,b in content:
        f=out/lab/name; f.parent.mkdir(exist_ok=True); f.write_bytes(b)
        if blob(f.read_bytes())!=blob(b): raise IOError('write verification failed: '+str(f))
    (out/'stage-receipt.json').write_text(json.dumps({'schema':'mhac-pinned-source-stage-1','sourceMode':'git-object' if a.git_repo else 'verified-package','files':entries},indent=2)+'\n',encoding='utf-8')
    print(f'PASS {len(entries)} pinned files; source-only staging')
if __name__=='__main__': main()
