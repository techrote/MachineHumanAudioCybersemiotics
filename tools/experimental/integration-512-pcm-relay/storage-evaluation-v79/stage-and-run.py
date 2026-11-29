"""Disposable v79 SQLite corrective evaluation. No runtime adoption or power-loss claim."""
import argparse, hashlib, json, platform, re, subprocess, sys
from pathlib import Path

PREFIX = 'tools/experimental/integration-512-pcm-relay/'
HARNESS = '371d0823e62143f645107a05f436617addd02842'
PIN_BLOB = '887f5defa98750a1a23594dd7e78f03bddb37ed4'
OVERLAY = {
    'journal-delivery-v67.cjs': '38108764362332f7d03a1ad5a95eda8185800e74',
    'semantic-v33.cjs': '9948dd14f7c2e63c2d7d84d28e53c4130ca3e3aa',
    'portable-store-v79.cjs': '2fd3c5f5e9453273095b67e48fa711d3727eaaee',
    'test-storage-cuts-v79.cjs': '4657ff1cf8b398367ab78bfbfd583e83ce43318a',
    'test-storage-repair-v79.cjs': '300e29c94495aa85c790a6669804969b7a51fcb9',
    'test-compare-paths-v79.cjs': '0a094f349f2c2638d433e5e3ab98b6be008b37a8',
}

def blob(b):
    return hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()

def verify(b, pin, name):
    if blob(b) != pin: raise ValueError('blob mismatch: '+name)
    return b

def main():
    p = argparse.ArgumentParser(description=__doc__)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument('--git-repo', type=Path)
    g.add_argument('--local-evaluation', type=Path)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--node', default='node')
    p.add_argument('--inject-directory-fsync', action='store_true', help='Local Linux evaluation only')
    a = p.parse_args()
    if a.inject_directory_fsync and (not a.local_evaluation or sys.platform != 'linux'):
        p.error('fault injection is limited to local Linux reproduction')
    if not __debug__: p.error('assertions must remain enabled')
    out = a.output.resolve(); out.mkdir(parents=True, exist_ok=False)
    report = {'schema':'mhac-v79-storage-evaluation-2','platform':platform.platform(), 'runtime_adoption':False, 'power_loss_qualified':False, 'fault_injection':a.inject_directory_fsync, 'results':{}}
    def save():
        (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    def git_show(obj):
        return subprocess.check_output(['git','-C',str(a.git_repo),'show',obj],timeout=60)
    def fetch(refs):
        subprocess.run(['git','-C',str(a.git_repo),'fetch','--no-tags','--depth=1','origin',*sorted(refs)],check=True,timeout=180)
    try:
        if a.git_repo:
            fetch({HARNESS})
            pins = git_show(f'{HARNESS}:{PREFIX}delivery-qualification/pins.tsv')
            report['evaluation_head'] = subprocess.check_output(['git','-C',str(a.git_repo),'rev-parse','HEAD'],text=True).strip()
        else: pins = (a.local_evaluation/'baseline-pins.tsv').read_bytes()
        verify(pins,PIN_BLOB,'baseline pin manifest')
        rows = [line.split('\t') for line in pins.decode().splitlines() if line.startswith('Integration v79\t')]
        if len(rows)!=49 or len({r[3] for r in rows})!=49: raise ValueError('unexpected baseline placements')
        if a.git_repo: fetch({r[1] for r in rows})
        base = out/'baseline'; stage = out/'disposable candidate'; overlay = out/'overlay'; base.mkdir(); stage.mkdir(); overlay.mkdir()
        for lab,ref,folder,name,pin in rows:
            if not re.fullmatch(r'[A-Za-z0-9_-]+\.(cjs|html)',name): raise ValueError('unsafe source name')
            b = git_show(f'{ref}:tools/experimental/{folder}/{name}') if a.git_repo else (a.local_evaluation/'baseline'/name).read_bytes()
            verify(b,pin,name); (base/name).write_bytes(b); (stage/name).write_bytes(b)
        for name,pin in OVERLAY.items():
            b = git_show(f'HEAD:{PREFIX}storage-evaluation-v79/overlay/{name}') if a.git_repo else (a.local_evaluation/'overlay'/name).read_bytes()
            verify(b,pin,name); (overlay/name).write_bytes(b); (stage/name).write_bytes(b)
        report['baseline_placements']=len(rows); report['overlay_blobs']=OVERLAY
        report['node']=subprocess.check_output([a.node,'--version'],text=True).strip()
        if report['node']!='v22.16.0': raise ValueError('unexpected Node version')
        report['results']['source_pins']={'status':'PASS'}; save()
        preload=[]
        if a.inject_directory_fsync:
            pre=a.local_evaluation/'deny-directory-sync.cjs'; verify(pre.read_bytes(),'97efcb9d2f126b2d87c68db9aa4d4ce9491cad22',str(pre)); preload=['--require',str(pre.resolve())]
        commands=[('storage_cuts',['test-storage-cuts-v79.cjs']),('storage_repair',['test-storage-repair-v79.cjs']),('scenarios',['test-scenarios-v78.cjs',str(out/'scenarios78-results')]),('comparisons',['test-compare-v79.cjs',str(out/'scenarios78-results'),str(out/'comparison79-results')]),('paths',['test-compare-paths-v79.cjs',str(out/'scenarios78-results')]),('live_replay',['test-live-replay-v78.cjs'])]
        for label,args in commands:
            cmd=[a.node,*preload,*args]
            r=subprocess.run(cmd,cwd=stage,capture_output=True,timeout=240)
            (out/(label+'.stdout')).write_bytes(r.stdout); (out/(label+'.stderr')).write_bytes(r.stderr)
            report['results'][label]={'status':'PASS' if r.returncode==0 else 'FAIL','returncode':r.returncode,'command':cmd}; save()
            if r.returncode: break
        for label,_ in commands: report['results'].setdefault(label,{'status':'NOT RUN'})
    except Exception as e:
        report['exception']=repr(e)
    report['overall']='PASS' if not report.get('exception') and len(report['results'])==7 and all(r['status']=='PASS' for r in report['results'].values()) else 'INCOMPLETE'
    report['ordinary_browser']='NOT RUN'; report['independent_acceptance']='HOLD'; save()
    print(json.dumps(report,indent=2)); return 0 if report['overall']=='PASS' else 1

if __name__=='__main__': sys.exit(main())
