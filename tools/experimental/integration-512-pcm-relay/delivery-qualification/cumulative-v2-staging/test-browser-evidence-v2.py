"""Ordinary two-tab browser gate for cumulative v2. Refs #512/#456.
Requires installed Playwright + Chromium; no installation or policy changes.
Run from the staged runtime folder; all sessions are private temporary copies.
"""
import argparse, contextlib, hashlib, json, os, platform, queue, re, shutil, subprocess, tempfile, threading
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
import importlib.util
_spec=importlib.util.spec_from_file_location('evidence_v2',Path(__file__).with_name('evidence-v2.py'))
evidence=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(evidence)

HERE=Path(__file__).resolve().parent
P=argparse.ArgumentParser();P.add_argument('--runtime',type=Path,default=HERE.parent);P.add_argument('--node',default='node');P.add_argument('--chromium',default=None);P.add_argument('--receipt',type=Path,required=True);P.add_argument('--evidence-dir',type=Path,required=True);args=P.parse_args()
args.runtime=args.runtime.resolve();args.receipt=args.receipt.resolve();args.evidence_dir=args.evidence_dir.resolve()
evidence.need(not args.receipt.exists(),'receipt already exists');evidence.verify_runtime(args.runtime);args.evidence_dir.mkdir(parents=True,exist_ok=False)
retained={}
checks=[]; errors=[]; attempts=[]
def check(name,condition):
    if not condition: raise AssertionError(name)
    checks.append(name)
def snapshot(root):
    return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}
@contextlib.contextmanager
def launch(work,kind):
    proc=subprocess.Popen([args.node,str(work/'cumulative-v2-staging/launch-v2.cjs'),kind,'--new'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf8');q=queue.Queue();lines=[]
    def drain():
        for line in proc.stdout: lines.append(line.strip());q.put(line.strip())
    threading.Thread(target=drain,daemon=True).start();root=url=None
    try:
        for _ in range(30):
            try: line=q.get(timeout=1)
            except queue.Empty:
                if proc.poll() is not None: raise RuntimeError(lines)
                continue
            if line.startswith('Session: '):root=Path(line[9:])
            if re.fullmatch(r'http://127\.0\.0\.1:\d+/',line):url=line;break
        if not root or not url:raise RuntimeError(lines)
        yield root,url
    finally:
        if proc.poll() is None:
            proc.stdin.write('stop\n');proc.stdin.flush()
            try:proc.wait(timeout=20)
            except subprocess.TimeoutExpired:proc.kill();proc.wait();raise
        proc.stdin.close();proc.stdout.close()
        check(kind+' clean process exit',proc.returncode==0)
        if root:check(kind+' lock released',not Path(str(root)+('.live75.lock' if kind=='integration' else '.dialogue072.lock')).exists())
def post(page,selector,expected):
    with page.expect_response(lambda r:r.request.method=='POST' and r.url.endswith('/action')) as info:page.locator(selector).click()
    r=info.value;check(selector+' HTTP '+str(expected),r.status==expected);return r.json()
def export(page,root,name):
    with page.expect_download() as d:page.locator('#export').click()
    target=root.parent/name;evidence.need(not target.exists(),'duplicate export');d.value.save_as(target);return json.loads(target.read_text(encoding='utf8'))
def run(browser,work,kind):
    with launch(work,kind) as (root,url):
        context=browser.new_context(accept_downloads=True)
        try:
            a,b=context.new_page(),context.new_page()
            for page in (a,b):page.on('pageerror',lambda e:errors.append(str(e)))
            status='Ready' if kind=='integration' else 'Session ready'
            for page in (a,b):
                attempts.append(kind+' '+url)
                page.goto(url,wait_until='domcontentloaded',timeout=15000)
                expect(page.locator('#status')).to_have_text(status,timeout=15000)
            if kind=='integration':
                a.locator('#preset').select_option('repair');post(a,'#presetStart',200);expect(a.locator('#status')).to_have_text('Ready')
                b.reload();expect(b.locator('#status')).to_have_text('Ready')
                post(b,'#step',200);expect(b.locator('#status')).to_have_text('Ready')
                saved=snapshot(root);refusal=post(a,'#step',409);expect(a.locator('#status')).to_have_text('Command refused')
                check('integration stale action leaves every session file unchanged',snapshot(root)==saved)
                check('integration refreshed export equals conflict state',export(a,root,'integration-refusal.json')==refusal['current']);check('integration no automatic retry after conflict export',snapshot(root)==saved)
                expect(a.locator('#error')).to_contain_text('Session changed')
                post(a,'#step',200);expect(a.locator('#status')).to_have_text('Ready')
                check('integration deliberate fresh dispatch changes session',snapshot(root)!=saved)
                a.locator('#recording').select_option(index=0);a.locator('#loadAudio').click();expect(a.locator('#waveInfo')).to_contain_text('Loaded recording');check('integration audio remains paused',a.locator('#audio').evaluate('(e)=>e.paused'))
            else:
                post(a,'[data-op="observe"]',200);expect(a.locator('#status')).to_have_text('observed')
                a.locator('#loss').select_option('reply');post(a,'[data-op="apply"]',200);expect(a.locator('#status')).to_contain_text('unknown')
                a.locator('#loss').select_option('clean');post(a,'[data-op="intent"]',200);expect(a.locator('#status')).to_have_text('applied')
                b.reload();expect(b.locator('#status')).to_have_text('Session ready')
                post(b,'[data-local="commit"]',200);expect(b.locator('#status')).to_have_text('committed')
                saved=snapshot(root);refusal=post(a,'[data-local="ack"]',409);expect(a.locator('#status')).to_contain_text('Session changed')
                check('interaction stale action leaves every session file unchanged',snapshot(root)==saved)
                check('interaction refreshed export equals conflict state',export(a,root,'interaction-refusal.json')==refusal['current']);check('interaction no automatic retry after conflict export',snapshot(root)==saved)
                post(a,'[data-local="ack"]',200);expect(a.locator('#status')).to_have_text('acknowledged')
                check('interaction deliberate fresh acknowledgement changes session',snapshot(root)!=saved)
                a.locator('#record').select_option('1');a.locator('#sound').select_option('cue');a.locator('#listen').click();expect(a.locator('#status')).to_have_text('Loaded recording 1 cue');check('interaction audio remains paused',a.locator('#player').evaluate('(e)=>e.paused'))
            check(kind+' no uncaught browser errors',not errors)
            final=export(a,root,kind+'-final.json')
            # Compare actual downloaded final view against fresh read-only state from a new tab.
            with b.expect_response(lambda r:r.request.method=='GET' and r.url.endswith('/state')) as response:b.reload(wait_until='domcontentloaded')
            check(kind+' final export equals server state',response.value.status==200 and final==response.value.json())
            check(kind+' no browser errors after final refresh',not errors)
        finally:context.close()
    dest=args.evidence_dir/kind
    m=evidence.retain(kind,root,root.parent/(kind+'-final.json'),root.parent/(kind+'-refusal.json'),dest,'ordinary-browser',evidence.sha(Path(__file__)))
    count=evidence.resume_verify(dest,args.runtime,args.node)
    check(kind+' retained final export and cold-resumed session agree',count==m['recordings'])
    retained[kind]={'manifest_sha256':evidence.sha(dest/'manifest.json'),'recordings':count}
result='FAIL';failure=None;version=None
try:
    with tempfile.TemporaryDirectory(prefix='mhac browser v2 ') as d:
        work=Path(d);shutil.copytree(args.runtime/'cumulative-v1',work/'cumulative-v1');target=work/'cumulative-v2-staging';target.mkdir()
        for n in ('launch-v2.cjs','integration-revision-fence.cjs','dialogue-072-revision-fence.cjs'):shutil.copy2(args.runtime/'cumulative-v2-staging'/n,target/n)
        with sync_playwright() as p:
            opts={'headless':True};
            if args.chromium:opts['executable_path']=args.chromium
            browser=p.chromium.launch(**opts);version=browser.version
            try:
                for kind in ('integration','interaction'):run(browser,work,kind)
            finally:browser.close()
        result='PASS'
except Exception as e:
    failure=f'{type(e).__name__}: {e}';result='BLOCKED' if 'ERR_BLOCKED_BY_ADMINISTRATOR' in failure else 'FAIL'
receipt={'result':result,'checks':checks,'attempted_navigation':attempts,'failure':failure,'page_errors':errors,'browser':version,'platform':platform.platform(),'node':subprocess.check_output([args.node,'--version'],text=True).strip(),'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'staging_parent':evidence.HEAD,'runtime_archive_sha256':evidence.RUNTIME,'runtime_manifest_sha256':evidence.RUNTIME_MANIFEST,'collector_sha256':evidence.sha(Path(evidence.__file__)),'retained':retained,'scope':'ordinary headless browser, actual loopback navigation; no playback or Windows claim unless platform is Windows; no human claim'}
evidence.dump(args.receipt,receipt);print(json.dumps(receipt,indent=2));raise SystemExit(0 if result=='PASS' else 2 if result=='BLOCKED' else 1)
