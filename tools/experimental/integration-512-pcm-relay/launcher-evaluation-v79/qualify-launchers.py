"""Targeted extracted-preview launcher witness. No runtime adoption or formal acceptance."""
import argparse, contextlib, hashlib, json, os, platform, queue, re, signal, subprocess, sys, threading, time, urllib.request
from pathlib import Path

ap=argparse.ArgumentParser(description=__doc__)
ap.add_argument('root',type=Path);ap.add_argument('--output',type=Path,required=True)
ap.add_argument('--browser',action='store_true',help='Use ordinary installed Playwright Chromium; no policy changes')
a=ap.parse_args();root=a.root.resolve();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
report={'platform':platform.platform(),'python':sys.version,'node':subprocess.check_output(['node','--version'],text=True).strip(),'results':{},'physical_audio':'HOLD','independent_acceptance':'HOLD'}

def require(ok,msg):
    if not ok: raise RuntimeError(msg)

def gate(name,fn):
    try: report['results'][name]={'status':'PASS','details':fn()}
    except Exception as e: report['results'][name]={'status':'BLOCKED' if 'ERR_BLOCKED_BY_ADMINISTRATOR' in str(e) else 'FAIL','error':repr(e)}
    (out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')

@contextlib.contextmanager
def launch(kind,tag):
    kwargs={'creationflags':subprocess.CREATE_NEW_PROCESS_GROUP} if os.name=='nt' else {'start_new_session':True}
    p=subprocess.Popen([sys.executable,'-u',str(root/'launch.py'),kind,'--no-browser'],cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',**kwargs)
    q=queue.Queue();lines=[];run_dir=None;pid=None
    def drain():
        for l in p.stdout:lines.append(l);q.put(l)
    t=threading.Thread(target=drain,daemon=True);t.start()
    try:
        end=time.monotonic()+45;url=None;pid=None
        while time.monotonic()<end:
            if p.poll() is not None:raise RuntimeError('launcher exited before readiness')
            try:l=q.get(timeout=.2)
            except queue.Empty:continue
            if l.startswith('Fresh isolated session: '):run_dir=Path(l.strip().split(': ',1)[1])
            if l.startswith('Node server PID: '):pid=int(l.split(': ',1)[1])
            m=re.fullmatch(r'Open this address in your ordinary browser: (http://127\.0\.0\.1:\d+/)\s*',l)
            if m:url=m.group(1);break
        require(url and run_dir and pid,'launcher readiness, run path or child PID missing')
        with urllib.request.urlopen(url,timeout=10) as r:require(r.status==200 and r.headers.get('Content-Security-Policy'),'HTTP readiness or CSP')
        yield p,pid,url,run_dir
    finally:
        if p.poll() is None:
            # Clean up the real child; do not depend on hosted Windows console control events.
            if pid:
                try:os.kill(pid,signal.SIGTERM)
                except ProcessLookupError:pass
            else:p.terminate()
            try:p.wait(timeout=15)
            except subprocess.TimeoutExpired:
                p.kill();p.wait();raise RuntimeError('launcher did not terminate')
        t.join(timeout=3);p.stdout.close();(out/(tag+'.log')).write_text(''.join(lines),encoding='utf-8')

def crash(kind):
    with launch(kind,kind+'-crash') as (p,pid,url,d):
        os.kill(pid,signal.SIGTERM if os.name=='nt' else signal.SIGKILL)
        rc=p.wait(timeout=15);require(rc!=0,'unexpected server death reported success');require(d.is_dir(),'run lost')
        return {'http':'200','forced_server_exit':True,'launcher_exit':rc,'session_retained':True}

def smoke(kind):
    p=subprocess.run([sys.executable,str(root/'launch.py'),kind,'--smoke'],cwd=root,capture_output=True,text=True,encoding='utf-8',errors='strict',timeout=180)
    (out/(kind+'-smoke.log')).write_text(p.stdout+'\n'+p.stderr,encoding='utf-8');p.check_returncode()
    return json.loads(p.stdout.strip().splitlines()[-1])

def wait_for(check,label):
    end=time.monotonic()+20
    while time.monotonic()<end:
        if check():return
        time.sleep(.05)
    raise RuntimeError('timeout: '+label)

def browse(kind):
    from playwright.sync_api import sync_playwright
    with launch(kind,kind+'-browser') as (p,pid,url,d),sync_playwright() as pw:
        browser=pw.chromium.launch(headless=True)
        try:
            page=browser.new_page(accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            page.goto(url,timeout=15000)
            if kind=='integration':
                wait_for(lambda:page.locator('#status').text_content()=='Ready','ready')
                page.select_option('#preset','repair');page.click('#presetStart')
                wait_for(lambda:page.locator('#status').text_content()!='Working…' and page.locator('#workspace').is_visible(),'preset')
                page.click('#step');wait_for(lambda:page.locator('#recording option').count()>0 and page.locator('#status').text_content()!='Working…','recording')
                page.select_option('#recording','0');page.click('#loadAudio');selector='#audio'
            else:
                wait_for(lambda:page.locator('#status').text_content()=='Session ready','ready')
                page.click('[data-op="observe"]');wait_for(lambda:page.locator('#status').text_content()=='observed','observe')
                page.select_option('#record','1');page.select_option('#sound','tx');page.click('#listen');selector='#player'
            media=page.locator(selector);wait_for(lambda:bool(media.get_attribute('src')),'media source');media.evaluate('(a)=>a.load()')
            wait_for(lambda:media.evaluate('(a)=>a.readyState')>=1,'media metadata');require(media.evaluate('(a)=>a.volume')==.12,'unexpected digital gain')
            media.evaluate('(a)=>{a.muted=true;return a.play()}');wait_for(lambda:media.evaluate('(a)=>a.currentTime')>.1,'muted playback');media.evaluate('(a)=>a.pause()')
            with page.expect_download(timeout=15000) as dl:page.click('#export')
            data=Path(dl.value.path()).read_bytes();state=json.loads(data);(out/(kind+'-export.json')).write_bytes(data)
            rec=state['recordings'][0] if kind=='integration' else state['trace'][0]['wavs']['tx']
            path='audio/0' if kind=='integration' else 'audio/1/tx'
            headers={}
            if kind=='integration':
                with urllib.request.urlopen(url,timeout=10) as r:html=r.read().decode()
                token=re.search(r"const token='([0-9a-f]{48})'",html);require(token,'session token absent');headers['X-MHAC-Token']=token.group(1)
            with urllib.request.urlopen(urllib.request.Request(url+path,headers=headers),timeout=15) as r:wav=r.read()
            require(hashlib.sha256(wav).hexdigest()==rec['sha256'],'recording hash mismatch');require(not errors,str(errors))
            return {'browser':browser.version,'muted_playback':True,'export':True,'audio_sha256':rec['sha256'],'audio_bytes':len(wav)}
        finally:browser.close()

def verify():
    p=subprocess.run([sys.executable,str(root/'verify-package.py')],cwd=root,capture_output=True,text=True,encoding='utf-8',errors='strict',timeout=60);p.check_returncode();return p.stdout.strip()

gate('package_before',verify)
if report['results']['package_before']['status']!='PASS':
    report['overall']='INCOMPLETE';(out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');sys.exit(1)
for kind in ('integration','interaction'):
    gate(kind+'_crash',lambda:crash(kind));gate(kind+'_smoke',lambda:smoke(kind))
    if a.browser:gate(kind+'_ordinary_browser',lambda:browse(kind))
    else:report['results'][kind+'_ordinary_browser']={'status':'NOT RUN'}
gate('package_after',verify)
report['overall']='PASS' if all(x['status']=='PASS' for x in report['results'].values()) else 'INCOMPLETE'
(out/'receipt.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8');print(json.dumps(report,indent=2));sys.exit(0 if report['overall']=='PASS' else 1)
