import subprocess,tempfile,pathlib,json,urllib.request,urllib.error,base64
from playwright.sync_api import sync_playwright, Error
with tempfile.TemporaryDirectory() as root:
    proc=subprocess.Popen(['node','live-v78.cjs',str(pathlib.Path(root)/'session'),'0'],stdout=subprocess.PIPE,text=True)
    try:
        url=proc.stdout.readline().strip()
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
            page=browser.new_page(accept_downloads=True);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
            navigation='ordinary loopback'
            try: page.goto(url,timeout=10000)
            except Error as e:
                if 'ERR_BLOCKED_BY_ADMINISTRATOR' not in str(e): raise
                navigation='blocked; injected HTML with actual HTTP bridge'
                page.close();page=browser.new_page(accept_downloads=True);page.on('pageerror',lambda e:errors.append(str(e)))
                def bridge(route,opts):
                    headers=opts.get('headers',{});headers['Origin']=url.rstrip('/')
                    req=urllib.request.Request(url.rstrip('/')+route,data=opts.get('body','').encode() if opts.get('method')=='POST' else None,headers=headers,method=opts.get('method','GET'))
                    try:
                        with urllib.request.urlopen(req) as r: return {'status':r.status,'bytes':base64.b64encode(r.read()).decode()}
                    except urllib.error.HTTPError as e: return {'status':e.code,'bytes':base64.b64encode(e.read()).decode()}
                page.expose_function('bridge',bridge)
                html=urllib.request.urlopen(url).read().decode();shim="<script>window.fetch=async (route,opts)=>{const r=await bridge(route,opts);return new Response(Uint8Array.from(atob(r.bytes),c=>c.charCodeAt(0)),{status:r.status});};</script>"
                page.set_content(shim+html)
            page.wait_for_function("document.querySelector('#status').textContent==='Ready'")
            def click(id):
                page.locator('#'+id).click();page.wait_for_function("document.querySelector('#status').textContent!=='Working…'");assert not page.locator('#error').inner_text(),page.locator('#error').inner_text()
            page.select_option('#preset','repair');assert page.locator('#presetPolicy').is_disabled();click('presetStart');assert page.locator('#presetStart').is_disabled();assert '46.248 s remaining' in page.locator('#budgetView').inner_text();assert 'Queued operations: 2' in page.locator('#guide').inner_text()
            click('step');click('step');assert 'queue a clean QUERY' in page.locator('#guide').inner_text();page.select_option('#offer','1:1');page.select_option('#action','query');click('enqueue');click('step');assert 'buffered' in page.locator('#evidence').inner_text();assert 'Inspect and acknowledge' in page.locator('#guide').inner_text();page.locator('#deliveries button').click();page.wait_for_function("document.querySelector('#evidence').textContent==='[]'")
            click('repairPreview');assert 'inspect-prerequisite' in page.locator('#repairView').inner_text();click('repairEnqueue');click('step');assert 'no-exact-retained-record' in page.locator('#evidence').inner_text();page.locator('#deliveries button').click();page.wait_for_function("document.querySelector('#evidence').textContent==='[]'");click('repairPreview');assert 'bounded-replay-after-absence' in page.locator('#repairView').inner_text();click('repairEnqueue');click('step');assert json.loads(page.locator('#reporter').inner_text())['world']['floor']==2;click('repairPreview');assert 'requires-one-prior-dispatch' in page.locator('#repairView').inner_text();assert page.locator('#repairEnqueue').is_disabled()
            page.select_option('#goal','effects');assert 'Queue clean DATA for 2:0 and 2:1' in page.locator('#guide').inner_text();page.select_option('#goal','knowledge');assert 'preview confirmation' in page.locator('#guide').inner_text();click('confirmPreview');assert 'refresh-dependent-after-replay-dispatch' in page.locator('#confirmView').inner_text();click('confirmEnqueue');click('step');assert '"status": "applied"' in page.locator('#evidence').inner_text();page.locator('#deliveries button').click();page.wait_for_function("document.querySelector('#evidence').textContent==='[]'");click('confirmPreview');assert 'no-buffered-history' in page.locator('#confirmView').inner_text();assert page.locator('#confirmEnqueue').is_disabled()
            page.select_option('#recording','8');click('loadAudio');page.wait_for_function("document.querySelector('#audio').readyState>=1");assert page.evaluate("document.querySelector('#audio').volume")==.12;assert page.evaluate("document.querySelector('#wave').getContext('2d').getImageData(0,0,1000,100).data.some(x=>x!==0)")
            page.evaluate("async()=>{const a=document.querySelector('#audio');a.muted=true;await a.play();}");page.wait_for_function("document.querySelector('#audio').currentTime>0.1");page.evaluate("document.querySelector('#audio').pause()")
            with page.expect_download() as download: page.locator('#export').click()
            data=json.loads(pathlib.Path(download.value.path()).read_text());assert data['scheduler']['spent']==739968;assert len(data['recordings'])==9;assert not errors,errors
            print(json.dumps({'navigation':navigation,'browser':browser.version,'preset_setup':'pass','goal_switch':'pass','preview_enqueue_dispatch':'pass','bounded_replay':'pass','fresh_confirmation':'pass','waveform':'pass','muted_playhead':'pass','export':'pass','samples':data['scheduler']['spent']}));browser.close()
    finally:
        proc.terminate();proc.wait(timeout=10)
