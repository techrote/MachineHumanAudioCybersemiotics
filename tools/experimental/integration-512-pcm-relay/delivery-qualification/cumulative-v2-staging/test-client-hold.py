"""Browser DOM fixture; not browser transport or Windows qualification. Refs #512/#456."""
import base64, json, pathlib, re, subprocess, sys, tempfile, shutil, urllib.request, zipfile, hashlib
from playwright.sync_api import sync_playwright
P=pathlib.Path
HOLD='Persistence outcome uncertain. Session held; preserve files and lock. Do not retry.'
def page_source(runtime,kind):
    with tempfile.TemporaryDirectory() as t:
        copy=P(t)/'runtime';shutil.copytree(runtime,copy)
        proc=subprocess.Popen(['node',str(copy/'cumulative-v2-staging/launch-v2.cjs'),kind,'--new'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        try:
            for line in proc.stdout:
                if line.startswith('http://127.0.0.1:'):
                    html=urllib.request.urlopen(line.strip(),timeout=10).read().decode();break
            else: raise RuntimeError('launch failed')
        finally:
            proc.stdin.write('stop\n');proc.stdin.flush();proc.communicate(timeout=20);assert proc.returncode==0
        return html

def fixture(page,html,state,kind,wav):
    # No navigation or real network in DOM fixture. Synthetic fetch explicitly separated from native launch.
    script="""<script>window.requests=[];window.mode='ok';window.audioMode='ok';window.releaseAudio=null;window.fetch=async(url,o={})=>{requests.push([url,o.method||'GET',o.headers||{}]);const headers={'Content-Type':'application/json','X-MHAC-Revision':'a'.repeat(64)};const reply=(v,status=200)=>new Response(JSON.stringify(v),{status,headers});if(url==='/state')return reply(STATE);if(url==='/action'){if(mode==='hold')return reply({error:HOLD},503);if(mode==='conflict')return reply({error:'Session changed. Review refreshed state before retrying.',current:STATE},409);return reply(KIND==='integration'?{state:STATE,result:{decision:'proposal'}}:STATE);}if(url.startsWith('/audio/')){if(audioMode==='hold')return reply({error:HOLD},503);const wav=Uint8Array.from(atob(WAV64),c=>c.charCodeAt(0));const response=new Response(wav,{status:200});if(audioMode==='delay')return await new Promise(r=>window.releaseAudio=()=>r(response));return response;}throw Error('unexpected fetch '+url)};</script>"""
    script=script.replace('STATE',json.dumps(state,separators=(',',':'))).replace('HOLD',json.dumps(HOLD)).replace('KIND',json.dumps(kind)).replace('WAV64',json.dumps(base64.b64encode(wav).decode()))
    # Insert prior to the application script, after the HTML controls.
    assert html.count('<script>')==1
    page.set_content(html.replace('<script>',script+'<script>',1),wait_until='domcontentloaded')
    page.wait_for_function("requests.length===1 && document.getElementById('status').textContent.includes('ready') || requests.length===1 && document.getElementById('status').textContent==='Ready'")

def clicks(page,selector): return page.evaluate('(s)=>document.querySelector(s).click()',selector)
def posts(page): return page.evaluate("requests.filter(x=>x[1]==='POST').length")

def run(original,successor,witness):
    with zipfile.ZipFile(witness) as z:
        states={k:json.loads(z.read('qualification/browser-'+k+'-export.json')) for k in ['integration','interaction']}
        recordings={hashlib.sha256(z.read(n)).hexdigest():z.read(n) for n in z.namelist() if n.endswith('.wav')}
    receipt={}
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);receipt['browser']=browser.version
        for kind in states:
            state=states[kind];action='#step' if kind=='integration' else '[data-op="observe"]';audio='#loadAudio' if kind=='integration' else '#listen';player='#audio' if kind=='integration' else '#player'
            meta=state['recordings'][-1] if kind=='integration' else state['trace'][-1]['wavs']['cue'];wav=recordings[meta['sha256']]
            old=page_source(original,kind);new=page_source(successor,kind)
            # Actual predecessor evidence defect, fresh context.
            page=browser.new_page(accept_downloads=True);fixture(page,old,state,kind,wav);page.evaluate("mode='hold'");page.locator(action).click();page.wait_for_function("document.getElementById('status').textContent.includes('uncertain') || document.getElementById('error')?.textContent.includes('uncertain')")
            with page.expect_download() as d: page.locator('#export').click()
            assert json.loads(P(d.value.path()).read_text())==state
            receipt[kind]={'predecessor_unlabelled_export':True};page.close()
            page=browser.new_page(accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)));fixture(page,new,state,kind,wav)
            with page.expect_download() as d: page.locator('#export').click()
            assert json.loads(P(d.value.path()).read_text())==state
            if kind=='integration':page.locator('#recording').select_option(str(len(state['recordings'])-1))
            else:
                page.locator('#record').select_option(str(state['trace'][-1]['n']));page.locator('#sound').select_option('cue')
            page.locator(audio).click();page.wait_for_function("document.querySelector('audio').getAttribute('src')?.startsWith('blob:')")
            # Check exact bytes bound to playback, no autoplay. Fetch blob with original browser fetch, not synthetic route.
            assert page.locator(player).evaluate('(a)=>a.paused && a.volume===0.12')
            assert page.locator(player).evaluate("a=>new Promise((resolve,reject)=>{const r=new XMLHttpRequest();r.open('GET',a.src);r.responseType='arraybuffer';r.onload=()=>resolve(Array.from(new Uint8Array(r.response)));r.onerror=reject;r.send()})")==list(wav)
            page.evaluate("mode='conflict'");page.locator(action).click();page.wait_for_function("document.getElementById('status').textContent.includes('changed') || document.getElementById('error')?.textContent.includes('changed')")
            assert not page.locator(action).is_disabled();assert posts(page)==1
            page.evaluate("mode='ok'");page.locator(action).click();page.wait_for_function("requests.filter(x=>x[1]==='POST').length===2")
            if kind=='interaction':
                page.locator('#record').select_option(str(state['trace'][-1]['n']));page.locator('#sound').select_option('cue');page.evaluate("audioMode='delay'");page.locator(audio).click();page.wait_for_function('releaseAudio!==null')
            page.evaluate("mode='hold'");page.locator(action).click();page.wait_for_function("!document.getElementById('heldNotice').hidden")
            assert HOLD in page.locator('#heldNotice').inner_text();assert page.locator(action).is_disabled() and page.locator('#export').is_disabled() and page.locator(audio).is_disabled()
            count=page.evaluate('requests.length');downloads=[];page.on('download',lambda d:downloads.append(d.suggested_filename))
            for s in [action,audio,'#export']: clicks(page,s)
            if kind=='interaction':page.evaluate('releaseAudio()')
            page.wait_for_timeout(150);assert page.evaluate('requests.length')==count and not downloads;assert not page.locator(player).get_attribute('src');assert HOLD in page.locator('#heldNotice').inner_text();assert not errors,errors
            receipt[kind].update({'normal_export':True,'exact_replay_blob':True,'conflict_then_manual_action':True,'terminal_hold':True,'no_post_hold_fetch_or_export':True,'audio_cleared':True,'delayed_audio_refused':True if kind=='interaction' else 'not concurrent: serialized requests'});page.close()
            page=browser.new_page();fixture(page,new,state,kind,wav)
            if kind=='interaction':page.locator('#sound').select_option('cue')
            else:page.locator('#recording').select_option(str(len(state['recordings'])-1))
            page.evaluate("audioMode='hold'");page.locator(audio).click();page.wait_for_function("!document.getElementById('heldNotice').hidden");assert page.locator(action).is_disabled() and page.locator('#export').is_disabled();receipt[kind]['audio_503_latches']=True;page.close()
        browser.close()
    return receipt
if __name__=='__main__':print(json.dumps(run(*map(P,sys.argv[1:])),indent=2))
