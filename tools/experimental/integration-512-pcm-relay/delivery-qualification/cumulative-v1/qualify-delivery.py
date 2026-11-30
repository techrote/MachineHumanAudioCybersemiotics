"""Strict normal-browser and native package qualification, no injected HTML or proxy.
Use only on a machine where the chosen browser permits localhost/file navigation.
Synthetic fixtures only; browser playback is muted, not physical audition.
"""
import argparse, contextlib, hashlib, json, platform, queue, subprocess, tempfile, threading, traceback, time
from pathlib import Path
import sys
sys.dont_write_bytecode = True

if not __debug__:
    raise SystemExit("Qualification requires assertions enabled; do not run Python with -O or PYTHONOPTIMIZE.")

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--integration', type=Path, required=True)
p.add_argument('--interaction', type=Path, required=True)
p.add_argument('--output', type=Path, required=True, help='Fresh output directory outside both source trees')
p.add_argument('--node', default='node')
p.add_argument('--package', type=Path, required=True, help='Clean extracted cumulative owner package')
p.add_argument('--browser-executable', help='Existing permitted Chromium/Chrome/Edge executable; otherwise use installed Playwright Chromium')
p.add_argument('--native-only', action='store_true', help='Run native checks; browser explicitly NOT RUN and overall gate remains incomplete')
a = p.parse_args(); I=a.integration.resolve(); J=a.interaction.resolve(); O=a.output.resolve()
if O.is_relative_to(I) or O.is_relative_to(J): p.error('output must be outside both source trees')
O.mkdir(parents=True, exist_ok=False)
report={'schema':'mhac-delivery-cumulative-v1','platform':platform.platform(),'python':platform.python_version(),'results':{}}

def record(name, fn):
    try: report['results'][name]={'status':'PASS','details':fn()}
    except Exception as e:
        msg=str(e); status='BLOCKED' if 'ERR_BLOCKED_BY_ADMINISTRATOR' in msg else 'FAIL'
        report['results'][name]={'status':status,'error':msg,'traceback':traceback.format_exc()}
    finally: (O/'receipt.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    return report['results'][name]['status']=='PASS'

def pins():
    from source_pin_gate import verify_sources
    return verify_sources(Path(__file__).resolve().parent/'pins.json', I, J)

def native(name, cwd, *args):
    r=subprocess.run([a.node,*map(str,args)],cwd=cwd,capture_output=True,text=True,timeout=240)
    (O/(name+'.log')).write_text(r.stdout+'\nSTDERR:\n'+r.stderr,encoding='utf-8')
    r.check_returncode(); return {'exit':r.returncode,'log':name+'.log'}

session_paths={}
@contextlib.contextmanager
def server(cwd, entry, session):
    kind='integration' if cwd==I else 'interaction'
    proc=subprocess.Popen([a.node,str(a.package.resolve()/'launch.cjs'),kind,'--new'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8')
    q=queue.Queue(); lines=[]
    def drain():
        for line in proc.stdout:
            lines.append(line.rstrip());q.put(line.strip())
    threading.Thread(target=drain,daemon=True).start()
    root=None;url=None
    try:
        deadline=time.monotonic()+25
        while time.monotonic()<deadline:
            try: line=q.get(timeout=.2)
            except queue.Empty:
                if proc.poll() is not None: raise RuntimeError(str(lines))
                continue
            if line.startswith('Session: '): root=Path(line[9:])
            if line.startswith('http://127.0.0.1:'): url=line;break
        if not root or not url: raise RuntimeError('owner launcher startup failed '+str(lines))
        session_paths[kind]=root
        report.setdefault('browser_session_paths',{})[kind]=str(root)
        yield url
    finally:
        try:
            if proc.poll() is None:
                proc.stdin.write('stop\n');proc.stdin.flush()
                if proc.wait(timeout=20)!=0: raise RuntimeError('owner launcher shutdown failed '+str(lines))
                if root and Path(str(root)+('.live75.lock' if kind=='integration' else '.dialogue072.lock')).exists(): raise RuntimeError('owner launcher left lock')
        finally:
            if proc.poll() is None: proc.kill();proc.wait(timeout=10)
            proc.stdin.close();proc.stdout.close()

def eventually(read, description, timeout=30):
    # Poll observable DOM properties from Python: no string eval or CSP relaxation.
    deadline=time.monotonic()+timeout
    while True:
        if read(): return
        if time.monotonic()>=deadline: raise AssertionError('Timed out: '+description)
        time.sleep(.05)

def text_is(page, selector, value):
    eventually(lambda:page.locator(selector).text_content()==value,selector+' == '+value)

def media_ready(page, selector):
    # Both desks deliberately use preload=none. Request media loading explicitly
    # before waiting for metadata; keep the subsequent real muted playback check.
    media=page.locator(selector)
    assert media.get_attribute('src'),selector+' has no selected recording'
    media.evaluate('(a)=>a.load()')
    eventually(lambda:media.evaluate('(a)=>a.readyState')>=1,selector+' media ready')

def storage_diagnostic():
    # Diagnostic only. Do not alter, bypass or weaken the frozen persistence path.
    code=r"""
const fs=require('node:fs'), path=require('node:path');
const root=process.argv[2], journal=process.argv[1];
fs.mkdirSync(root);
const result={platform:process.platform,node:process.version};
function attempt(name,fn){try{fn();result[name]={status:'PASS'};}catch(e){result[name]={status:'FAIL',code:e.code||null,syscall:e.syscall||null,message:e.message,stack:e.stack};}}
attempt('directory_open',()=>{const fd=fs.openSync(root,'r');fs.closeSync(fd);});
attempt('directory_fsync',()=>{const fd=fs.openSync(root,'r');try{fs.fsyncSync(fd);}finally{fs.closeSync(fd);}});
attempt('exact_v67_provision',()=>require(journal).provision(path.join(root,'requester'),path.join(root,'witness'),'shared'));
result.current_exists=fs.existsSync(path.join(root,'requester','current'));
result.witness_exists=fs.existsSync(path.join(root,'witness'));
console.log(JSON.stringify(result));
"""
    run=subprocess.run([a.node,'-e',code,str(I/'journal-delivery-v67.cjs'),str(O/'storage diagnostic')],capture_output=True,text=True,timeout=30)
    (O/'storage-diagnostic.log').write_text(run.stdout+'\nSTDERR:\n'+run.stderr,encoding='utf-8')
    run.check_returncode()
    details=json.loads(run.stdout)
    (O/'storage-diagnostic.json').write_text(json.dumps(details,indent=2)+'\n',encoding='utf-8')
    return details

def playback(page, selector):
    player=page.locator(selector)
    assert player.evaluate('(a)=>a.volume')==.12
    player.evaluate('(a)=>{a.muted=true;return a.play()}')
    eventually(lambda:player.evaluate('(a)=>a.currentTime')>0.1,selector+' muted playback',10)

def download(page, selector):
    with page.expect_download(timeout=10000) as d: page.locator(selector).click()
    return json.loads(Path(d.value.path()).read_text(encoding='utf-8'))

@contextlib.contextmanager
def ordinary_page(browser, url):
    page=browser.new_page(accept_downloads=True); errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    try:
        page.goto(url,timeout=15000)
        yield page
        assert not errors,errors
    finally: page.close()

def integration(browser):
    with server(I,'live-v78.cjs',O/'browser integration session') as url, ordinary_page(browser,url) as page:
        text_is(page,'#status','Ready')
        def click(id):
            page.locator('#'+id).click();eventually(lambda:page.locator('#status').text_content()!='Working…','command completion: '+id);assert not page.locator('#error').inner_text(),page.locator('#error').inner_text()
        page.select_option('#preset','repair');click('presetStart');click('step');click('step')
        page.select_option('#offer','1:1');page.select_option('#action','query');click('enqueue');click('step')
        assert 'buffered' in page.locator('#evidence').inner_text()
        def ack():
            page.locator('#deliveries button').click();text_is(page,'#evidence','[]')
        ack();click('repairPreview');assert 'inspect-prerequisite' in page.locator('#repairView').inner_text()
        click('repairEnqueue');click('step');assert 'no-exact-retained-record' in page.locator('#evidence').inner_text();ack()
        click('repairPreview');assert 'bounded-replay-after-absence' in page.locator('#repairView').inner_text();click('repairEnqueue');click('step')
        assert json.loads(page.locator('#reporter').inner_text())['world']['floor']==2
        click('confirmPreview');assert 'refresh-dependent-after-replay-dispatch' in page.locator('#confirmView').inner_text();click('confirmEnqueue');click('step')
        assert '"status": "applied"' in page.locator('#evidence').inner_text();ack()
        page.select_option('#recording','8');click('loadAudio');media_ready(page,'#audio')
        assert page.locator('#wave').evaluate("(c)=>c.getContext('2d').getImageData(0,0,1000,100).data.some(x=>x!==0)")
        playback(page,'#audio'); page.locator('#audio').evaluate('(a)=>a.pause()')
        state=download(page,'#export');assert state['scheduler']['spent']==739968 and len(state['recordings'])==9
        (O/'browser-integration-export.json').write_text(json.dumps(state,indent=2)+'\n',encoding='utf-8')
        # Ordinary UI replay checks, using real persisted WAVs (no intercepted responses).
        page.select_option('#recording','7')
        assert page.locator('#audio').get_attribute('src') is None
        page.select_option('#recording','8')
        file=session_paths['integration']/state['recordings'][8]['relative']
        original=file.read_bytes()
        try:
            file.unlink()
            page.click('#loadAudio')
            text_is(page,'#status','Command refused')
            assert page.locator('#audio').get_attribute('src') is None
            assert page.locator('#error').inner_text()
        finally:
            file.write_bytes(original)
        click('loadAudio')
        media_ready(page,'#audio')
        assert state['recordings'][8]['sha256'] in page.locator('#waveInfo').inner_text()
        playback(page,'#audio'); page.locator('#audio').evaluate('(a)=>a.pause()')
        return {'wire_budget_samples':739968,'recordings':9,'muted_playback':True,'export':True,'selection_clears':True,'missing_recording_refused':True,'restored_replay':True}

def comparison(browser):
    report_path=O/'comparisons'/'repair'/'comparison.html'
    with ordinary_page(browser,report_path.as_uri()) as page:
        assert page.locator('main section').count()==2 and page.locator('audio').count()==18
        assert '7 identical' in page.locator('body > p').first.inner_text()
        for i in (7,16):
            page.locator('details').nth(i).locator('summary').click()
            playback(page,f'main section:nth-of-type({1 if i<9 else 2}) details:nth-of-type({i+1 if i<9 else i-8}) audio')
        assert page.locator('audio').nth(7).evaluate('(a)=>a.paused')
        return {'panels':2,'recordings':18,'exclusive_muted_playback':True}

def interaction(browser):
    with server(J,'dialogue-072.cjs',O/'browser interaction session') as url, ordinary_page(browser,url) as page:
        text_is(page,'#status','Session ready')
        def click(op, expected, id=23, loss='clean'):
            page.fill('#id',str(id));page.select_option('#loss',loss);page.click('[data-op="'+op+'"]');text_is(page,'#status',expected)
        click('observe','observed');click('apply','unknown: no authenticated reply',loss='reply');click('skip','skipped',24);click('skip','window',25);click('intent','applied')
        for op,expected in [('commit','committed'),('ack','acknowledged')]:
            page.click('[data-local="'+op+'"]');text_is(page,'#status',expected)
        click('release','unknown: no authenticated reply',loss='reply');click('release','released');click('skip','skipped',25)
        page.select_option('#record','9');page.select_option('#sound','cue');page.click('#listen');eventually(lambda:int(page.locator('#wave').get_attribute('data-samples') or 0)>0,'waveform sample count')
        assert page.locator('#wave').evaluate('(c)=>c.getContext("2d").getImageData(0,0,c.width,c.height).data.some((v,i)=>i%4===3&&v>0)')
        playback(page,'#player');state=download(page,'#export');assert state['requester']['releaseConfirmed']==23 and state['evaluator']['floor']==25 and len(state['trace'])==10
        (O/'browser-interaction-export.json').write_text(json.dumps(state,indent=2)+'\n',encoding='utf-8')
        # Local-only action has no captured PCM; selecting it must invalidate old audio.
        page.select_option('#record','6'); page.select_option('#sound','rx'); page.click('#listen')
        text_is(page,'#status','No such recording for this action')
        assert page.locator('#player').get_attribute('src') is None
        assert page.locator('#wave').get_attribute('data-samples')=='0'
        # Missing persisted recording must refuse through the real HTTP server.
        file=session_paths['interaction']/'09-cue.wav'; original=file.read_bytes()
        try:
            file.unlink()
            page.select_option('#record','9');page.select_option('#sound','cue');page.click('#listen')
            text_is(page,'#status','Recording unavailable or failed integrity check')
            assert page.locator('#player').get_attribute('src') is None
        finally:
            file.write_bytes(original)
        # Two actual DOM button activations in one turn; the selected recording must win.
        # No claimed deterministic response reversal: the native VM test covers that control.
        page.evaluate("""()=>{const r=document.querySelector('#record'), b=document.querySelector('#listen');r.value='10';b.click();r.value='9';b.click()}""")
        text_is(page,'#status','Loaded recording 9 cue')
        media_ready(page,'#player')
        assert page.locator('#player').get_attribute('src')=='/audio/9/cue'
        playback(page,'#player')
        return {'confirmed_release':23,'reporter_floor':25,'trace_actions':10,'muted_playback':True,'export':True,'missing_selection_clears':True,'missing_recording_refused':True,'rapid_reselection':True}

if record('source_pins',pins):
    if record('storage_diagnostic',storage_diagnostic):
        print('Storage diagnostic: '+json.dumps(report['results']['storage_diagnostic']['details']))
    if record('native_build',lambda:native('build',I,'build-live-v78.cjs')):
        if record('native_v78',lambda:native('v78',I,'test-scenarios-v78.cjs',O/'fixtures')):
            record('native_v79',lambda:native('v79',I,'test-compare-v79.cjs',O/'fixtures',O/'comparisons'))
            record('portable_paths',lambda:native('paths',I,'test-compare-paths-v79.cjs',O/'fixtures'))
    record('storage_cuts_v79',lambda:native('storage_cuts_v79',I,'test-storage-cuts-v79.cjs'))
    record('storage_repair_v79',lambda:native('storage_repair_v79',I,'test-storage-repair-v79.cjs'))
    record('live_replay_v78',lambda:native('live_replay_v78',I,'test-live-replay-v78.cjs'))
    record('native_072',lambda:native('072',J,'test-dialogue-072.cjs',O/'dialogue'))
    record('replay_integrity_072',lambda:native('replay_integrity_072',J,'test-dialogue-audio-072.cjs'))
    record('replay_selection_072',lambda:native('replay_selection_072',J,'test-dialogue-selection-072.cjs'))
    if not a.native_only:
        try:
            from playwright.sync_api import sync_playwright
            with sync_playwright() as pw:
                opts={'headless':True}
                if a.browser_executable: opts['executable_path']=a.browser_executable
                browser=pw.chromium.launch(**opts)
                report['browser']=browser.version
                try:
                    record('ordinary_live_integration',lambda:integration(browser))
                    if (O/'comparisons'/'repair'/'comparison.html').is_file(): record('ordinary_file_comparison',lambda:comparison(browser))
                    record('ordinary_live_interaction',lambda:interaction(browser))
                finally: browser.close()
        except Exception as e: report['results']['browser_start']={'status':'FAIL','error':str(e)}
required=['source_pins','storage_cuts_v79','storage_repair_v79','native_build','native_v78','native_v79','portable_paths','live_replay_v78','native_072','replay_integrity_072','replay_selection_072','ordinary_live_integration','ordinary_file_comparison','ordinary_live_interaction']
for k in required: report['results'].setdefault(k,{'status':'NOT RUN'})
report['overall']='PASS' if all(report['results'][k]['status']=='PASS' for k in required) else 'INCOMPLETE'
(O/'receipt.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
print(json.dumps({k:v['status'] for k,v in report['results'].items()},indent=2));print(report['overall'])
raise SystemExit(0 if report['overall']=='PASS' else 1)
