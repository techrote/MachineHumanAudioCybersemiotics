"""Native scenario and isolated Chromium DOM fixture, not browser transport/Windows."""
import hashlib, json, pathlib, re, shutil, subprocess, sys, tempfile, urllib.request, zipfile
from playwright.sync_api import sync_playwright
from importlib.machinery import SourceFileLoader
P=pathlib.Path
stage=SourceFileLoader('guide',str(P(__file__).with_name('stage-dialogue-guide.py'))).load_module()

def run(runtime,witness):
    with tempfile.TemporaryDirectory() as tmp:
        work=P(tmp)/'runtime';shutil.copytree(runtime,work)
        proc=subprocess.Popen(['node',str(work/'cumulative-v2-staging/launch-v2.cjs'),'interaction','--new'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        try:
            for line in proc.stdout:
                if line.startswith('http://127.0.0.1:'):
                    url=line.strip().rstrip('/');break
            else: raise RuntimeError('launch failed')
            html=urllib.request.urlopen(url,timeout=10).read().decode();token=re.search(r'const T="([0-9a-f]{48})"',html)[1]
            def request(path,body=None,revision=0):
                req=urllib.request.Request(url+path,data=None if body is None else json.dumps(body).encode(),headers={'X-Desk':token,'X-Desk-Revision':str(revision),'Content-Type':'application/json','Origin':url})
                return urllib.request.urlopen(req,timeout=20).read()
            states=[json.loads(request('/state'))]
            for n,(action,result,_) in enumerate(stage.PLAN):
                v=json.loads(request('/action',action,n));assert v['trace'][-1]['result']==result;states.append(v)
            with zipfile.ZipFile(witness) as z:
                assert states[-1]==json.loads(z.read('qualification/browser-interaction-export.json'))
            recordings=0
            for t in states[-1]['trace']:
                for name,w in t['wavs'].items():
                    b=request('/audio/'+str(t['n'])+'/'+name);assert hashlib.sha256(b).hexdigest()==w['sha256'];recordings+=1
        finally:
            if proc.poll() is None:proc.stdin.write('stop\n');proc.stdin.flush();proc.communicate(timeout=20)
            assert proc.returncode==0
    # Browser fixture returns actual captured native states, but is NOT live transport.
    fixture="""<script>const states=STATE_DATA;window.index=0;window.posts=[];window.mode='normal';window.fetch=async(url,o={})=>{const resp=(v,status=200)=>new Response(JSON.stringify(v),{status});if(url==='/state')return resp(states[index]);if(url!=='/action')throw Error('unexpected '+url);posts.push({action:JSON.parse(o.body),revision:o.headers['X-Desk-Revision']});if(mode==='hold')return new Response('',{status:503});if(mode==='conflict'){index++;return resp({error:'Session changed',current:states[index]},409)}if(mode==='diverge'){const v=structuredClone(states[++index]);v.trace.at(-1).result='different result';return resp(v)}return resp(states[++index]);};</script>""".replace('STATE_DATA',json.dumps(states,separators=(',',':')))
    def load(browser):
        page=browser.new_page(accept_downloads=True);page.set_content(html.replace('<script>',fixture+'<script>',1));page.wait_for_function("document.getElementById('guideExplain').textContent.startsWith('Step 1')");return page
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);version=browser.version
        page=load(browser);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        assert page.locator('#listen').is_disabled();assert page.evaluate('posts.length')==0
        for n,(action,result,_) in enumerate(stage.PLAN):
            assert json.loads(page.locator('#guideCommand').inner_text())==action
            page.locator('#guideNext').click();page.wait_for_function('(n)=>document.getElementById("guideProgress").textContent.startsWith("Session actions: "+n+" / ")',arg=n+1)
            assert page.evaluate('posts.at(-1)')=={'action':action,'revision':str(n)}
            assert page.locator('#record').input_value()==str(n+1)
            if action['type']!='send':assert page.locator('#sound').input_value()=='cue' and page.locator('#sound option[value=rx]').is_disabled()
            assert not page.locator('#listen').is_disabled()
        assert page.locator('#guideNext').is_disabled();assert 'complete' in page.locator('#guideExplain').inner_text();assert not errors,errors
        with page.expect_download() as d:page.locator('#export').click()
        assert json.loads(P(d.value.path()).read_text())==states[-1];page.close()
        page=load(browser);page.evaluate("mode='conflict'");page.locator('#guideNext').click();page.wait_for_function("document.getElementById('guideExplain').textContent.startsWith('Step 2')");assert page.evaluate('posts.length')==1
        page.evaluate("mode='normal'");page.locator('#refreshDesk').click();page.wait_for_function("document.getElementById('status').textContent==='Session ready'");assert page.evaluate('posts.length')==1
        page.evaluate("mode='hold'");page.locator('#guideNext').click();page.wait_for_function("!document.getElementById('heldNotice').hidden");assert page.locator('#guideNext').is_disabled() and page.locator('#refreshDesk').is_disabled();page.evaluate("document.getElementById('guideNext').onclick();document.getElementById('refreshDesk').onclick()");assert page.evaluate('posts.length')==2;page.close()
        page=load(browser);page.evaluate("mode='diverge'");page.locator('#guideNext').click();page.wait_for_function("document.getElementById('guideExplain').textContent.includes('differs')");assert page.locator('#guideNext').is_disabled() and not page.locator('[data-op=observe]').is_disabled();page.close();browser.close()
    return {'native_actions':len(stage.PLAN),'native_recordings':recordings,'final_state_matches_original_witness':True,'browser':version,'dom_guided_actions':len(stage.PLAN),'manual_conflict_refresh_hold_divergence':'PASS','export_matches':True,'scope':'native Linux HTTP plus isolated DOM fixture; Windows/browser transport/physical NOT RUN'}

if __name__=='__main__':print(json.dumps(run(*map(P,sys.argv[1:])),indent=2))
