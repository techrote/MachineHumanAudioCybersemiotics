"""Source-only reconstruction of the owner UTF8 HOLD preview's exact live launchers.
No claim of full outer archive or independent/runtime acceptance.
"""
import argparse, hashlib, json, os, subprocess, sys, zipfile
from pathlib import Path
PIN='76157ca1a9543a9ef7857ed5ed13bf6b3e6a82544fce0dffae44108c4e9d3301'
DIR='tools/experimental/integration-512-pcm-relay/launcher-evaluation-v79'
WRAPPERS={
'launch.py':'573a629b9cb5ba2fb97de6bc5d01d9d09adb3ce2',
'qualify-launchers.py':'7cb04b470cdcd7ceeabdcc115b2bc4e43c6136de',
'verify-package.py':'27a96554fdbd0cee1054ce7dc17c2b55d1e664c3',
'Open Integration preview.cmd':'cd231797838c774ecd3c2ee8bef591771f9f00ed',
'Open Interaction 072.cmd':'b53e3142e21688204657ad24ea448aac40b50491'}
INPUTS=[
('integration.zip','869e697cc41b60653739d31a542f1f4ecbeb41a021ac2fa9d26132429db996a3','witness/disposable candidate/','Integration preview',52),
('interaction.zip','1f190ad9a62007378a16f029b5e3a46c825898ca1ff038afe9b0e4e9ef8d8b67','clean source stage/Interaction 072/','Interaction 072',10)]
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()
def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def stage(root,repo):
    payload={};pins={};receipt={'scope':'source-only exact live-wrapper reconstruction, not full outer ZIP','owner_outer_zip_sha256':'34733f131f4ef42c6a420699e057569840feba568511f0bd6e92a3fb8fa8fbdc','inputs':{},'wrapper_git_blobs':WRAPPERS,'physical_audio':'HOLD','independent_acceptance':'HOLD'}
    for name,digest,prefix,folder,count in INPUTS:
        p=root/name;need(sha(p.read_bytes())==digest,'input artifact hash: '+name)
        with zipfile.ZipFile(p) as z:
            need(z.testzip() is None,'input archive CRC')
            chosen={}
            for n in z.namelist():
                if not n.startswith(prefix):continue
                leaf=n[len(prefix):]
                if not leaf or '/' in leaf or '\\' in leaf:continue
                if folder=='Integration preview' and leaf in ('live-v77.cjs','live-v77.html','live-v78.cjs','live-v78.html'):continue
                need(leaf.endswith(('.cjs','.html')) and leaf not in chosen,'unexpected source: '+n)
                chosen[leaf]=z.read(n)
            need(len(chosen)==count,'source inventory mismatch: '+folder)
            for leaf,b in chosen.items():
                key=folder+'/'+leaf;payload[key]=b;pins[key]=blob(b)
        receipt['inputs'][name]={'sha256':digest,'placements':count}
    raw=(json.dumps(pins,indent=2,sort_keys=True)+'\n').encode()
    need(sha(raw)==PIN,'exact owner pin manifest mismatch')
    payload['Evidence/preview-pins.json']=raw
    for name,h in WRAPPERS.items():
        b=subprocess.check_output(['git','-C',str(repo),'show','HEAD:'+DIR+'/'+name]);need(blob(b)==h,'exact wrapper blob mismatch: '+name);payload[name]=b
    payload['SHA256SUMS.txt']=''.join(sha(b)+'  '+n+'\n' for n,b in sorted(payload.items())).encode()
    package=root/'source-only-preview.zip'
    with zipfile.ZipFile(package,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for name,b in sorted(payload.items()):z.writestr(zipfile.ZipInfo(name,date_time=(2026,11,29,0,0,0)),b,compress_type=zipfile.ZIP_DEFLATED)
    dest=root/'Extracted 演奏 preview';dest.mkdir()
    with zipfile.ZipFile(package) as z:
        need(z.testzip() is None,'package CRC')
        for n in z.namelist():
            p=dest/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(z.read(n))
    receipt.update({'source_pins':len(pins),'pin_manifest_sha256':PIN,'package_sha256':sha(package.read_bytes()),'immutable_files':len(payload)-1})
    (root/'staging.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
    subprocess.run([sys.executable,str(dest/'verify-package.py')],check=True,cwd=dest)
    return dest
def cmd_negative(root):
    need(os.name=='nt','CMD gate requires native Windows')
    dest=root/'Extracted 演奏 preview';pin=dest/'Evidence/preview-pins.json';raw=pin.read_bytes()
    before=set((dest/'Runs').glob('*')) if (dest/'Runs').exists() else set()
    results={}
    try:
        pin.write_bytes(raw+b' ')
        for name in ('Open Integration preview.cmd','Open Interaction 072.cmd'):
            p=subprocess.run(['cmd.exe','/d','/c','call',name],cwd=dest,input=b'\r\n',stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=40)
            text=p.stdout.decode('utf-8',errors='replace')
            results[name]={'exit_code':p.returncode,'pin_refusal':'pin manifest changed' in text,'log':text}
    finally:pin.write_bytes(raw)
    after=set((dest/'Runs').glob('*')) if (dest/'Runs').exists() else set()
    passed=before==after and len(results)==2 and all(v['exit_code']!=0 and v['pin_refusal'] for v in results.values())
    (root/'cmd-negative.json').write_text(json.dumps({'status':'PASS' if passed else 'FAIL','no_new_sessions':before==after,'cases':results},indent=2)+'\n',encoding='utf-8')
    need(passed,'CMD exit propagation/refusal')
    subprocess.run([sys.executable,str(dest/'verify-package.py')],check=True,cwd=dest)
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('root',type=Path);ap.add_argument('--repo',type=Path);ap.add_argument('--cmd-negative',action='store_true');a=ap.parse_args()
    if a.cmd_negative:cmd_negative(a.root.resolve())
    else:
        need(a.repo is not None,'--repo required')
        stage(a.root.resolve(),a.repo.resolve())
