"""Browser-only qualification of the disposable v79 storage overlay. Not runtime adoption."""
import argparse, ast, contextlib, hashlib, json, platform, queue, re, subprocess, tempfile, threading, traceback, time
from pathlib import Path
from types import SimpleNamespace
import sys
from playwright.sync_api import sync_playwright

PREFIX = 'tools/experimental/integration-512-pcm-relay/'
BASE = '371d0823e62143f645107a05f436617addd02842'
CANDIDATE = 'efd159759bf1e74e61470a11da152dca6483eb8c'
PINS = '887f5defa98750a1a23594dd7e78f03bddb37ed4'
HARNESS = 'fe0a1f704ae89e8e9d8523acba62355a22fdc87d'
OVERLAY = {
    'journal-delivery-v67.cjs': '38108764362332f7d03a1ad5a95eda8185800e74',
    'semantic-v33.cjs': '9948dd14f7c2e63c2d7d84d28e53c4130ca3e3aa',
    'portable-store-v79.cjs': '2fd3c5f5e9453273095b67e48fa711d3727eaaee',
    'test-storage-cuts-v79.cjs': '4657ff1cf8b398367ab78bfbfd583e83ce43318a',
    'test-storage-repair-v79.cjs': '300e29c94495aa85c790a6669804969b7a51fcb9',
    'test-compare-paths-v79.cjs': '0a094f349f2c2638d433e5e3ab98b6be008b37a8',
}
FUNCTIONS = {'server','eventually','text_is','media_ready','playback','download','ordinary_page','integration','comparison'}
def blob(b):
    return hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()
def verify(b, pin, name):
    if blob(b) != pin: raise ValueError('blob mismatch: '+name)
    return b
def main():
    if not __debug__: raise SystemExit('assertions required')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--git-repo',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    O=args.output.resolve(); O.mkdir(parents=True,exist_ok=False)
    I=O/'disposable candidate'; I.mkdir()
    report={'schema':'mhac-v79-overlay-browser-1','platform':platform.platform(),'candidate':CANDIDATE,'runtime_adoption':False,'physical_power_loss':'HOLD','independent_acceptance':'HOLD','results':{}}
    def save():
        (O/'receipt.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    def gate(name,fn):
        try: report['results'][name]={'status':'PASS','details':fn()}
        except Exception as e:
            report['results'][name]={'status':'BLOCKED' if 'ERR_BLOCKED_BY_ADMINISTRATOR' in str(e) else 'FAIL','error':str(e),'traceback':traceback.format_exc()}
        save()
        return report['results'][name]['status']=='PASS'
    def git(*args_):
        return subprocess.check_output(['git','-C',str(args.git_repo),*args_],timeout=240)
    def fetch(refs):
        git('fetch','--no-tags','--depth=1','origin',*sorted(refs))
    def stage():
        report['workflow_head']=git('rev-parse','HEAD').decode().strip()
        fetch({BASE,CANDIDATE})
        pins=verify(git('show',f'{BASE}:{PREFIX}delivery-qualification/pins.tsv'),PINS,'pins')
        harness=verify(git('show',f'{BASE}:{PREFIX}delivery-qualification/qualify-delivery.py'),HARNESS,'harness')
        rows=[line.split('\t') for line in pins.decode().splitlines() if line.startswith('Integration v79\t')]
        if len(rows)!=49 or len({row[3] for row in rows})!=49: raise ValueError('baseline placements')
        fetch({row[1] for row in rows})
        for _,ref,folder,name,pin in rows:
            if not re.fullmatch(r'[A-Za-z0-9_-]+\.(cjs|html)',name): raise ValueError('unsafe source name')
            (I/name).write_bytes(verify(git('show',f'{ref}:tools/experimental/{folder}/{name}'),pin,name))
        for name,pin in OVERLAY.items():
            (I/name).write_bytes(verify(git('show',f'{CANDIDATE}:{PREFIX}storage-evaluation-v79/overlay/{name}'),pin,name))
        (O/'baseline-pins.tsv').write_bytes(pins); (O/'frozen-harness.py').write_bytes(harness)
        if subprocess.check_output(['node','--version'],text=True).strip()!='v22.16.0': raise ValueError('Node pin')
        return {'baseline_placements':49,'overlay_blobs':OVERLAY,'harness_blob':HARNESS}
    def native(label,*argv):
        r=subprocess.run(['node',*map(str,argv)],cwd=I,capture_output=True,timeout=240)
        (O/(label+'.stdout')).write_bytes(r.stdout); (O/(label+'.stderr')).write_bytes(r.stderr)
        r.check_returncode(); return {'returncode':r.returncode}
    if gate('source_pins',stage):
        # Extract exactly the named functions from the immutable, verified prior
        # evaluator. Do not run its top-level CLI or alter its acceptance gate.
        tree=ast.parse((O/'frozen-harness.py').read_bytes())
        funcs=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in FUNCTIONS]
        if {n.name for n in funcs}!=FUNCTIONS: raise ValueError('frozen function inventory')
        ns=dict(globals(),I=I,O=O,a=SimpleNamespace(node='node'))
        exec(compile(ast.Module(body=funcs,type_ignores=[]),'frozen-harness.py','exec'),ns)
        built=gate('native_build',lambda:native('build','build-live-v78.cjs'))
        # Generate inputs needed for the actual file:// comparison. No storage
        # interruption or replay-regression reruns: see the prior pinned witness.
        fixtures=gate('comparison_fixtures',lambda:native('scenarios','test-scenarios-v78.cjs',O/'fixtures'))
        comparison=fixtures and gate('comparison_generation',lambda:native('compare','test-compare-v79.cjs',O/'fixtures',O/'comparisons'))
        def browse():
            with sync_playwright() as pw:
                browser=pw.chromium.launch(headless=True)
                report['browser']=browser.version
                try:
                    if built: gate('ordinary_live_integration',lambda:ns['integration'](browser))
                    if comparison: gate('ordinary_file_comparison',lambda:ns['comparison'](browser))
                finally: browser.close()
            return {'browser':report['browser']}
        gate('browser_start',browse)
    required=['source_pins','native_build','comparison_fixtures','comparison_generation','browser_start','ordinary_live_integration','ordinary_file_comparison']
    for key in required: report['results'].setdefault(key,{'status':'NOT RUN'})
    report['overall']='PASS' if all(report['results'][k]['status']=='PASS' for k in required) else 'INCOMPLETE'
    save(); print(json.dumps(report,indent=2)); return 0 if report['overall']=='PASS' else 1
if __name__=='__main__': sys.exit(main())
