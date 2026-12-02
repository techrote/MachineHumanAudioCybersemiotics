"""Actual native HTTP guide route and Chromium DOM controls; no browser transport claim."""
import hashlib,json,pathlib,re,shutil,subprocess,sys,tempfile,urllib.request,zipfile
from playwright.sync_api import sync_playwright
P=pathlib.Path

def run(runtime,witness,strategy):
    with tempfile.TemporaryDirectory() as tmp:
        work=P(tmp)/'runtime';shutil.copytree(runtime,work)
        proc=subprocess.Popen(['node',str(work/'cumulative-v2-staging/launch-v2.cjs'),'integration','--new'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        try:
            for line in proc.stdout:
                if line.startswith('http://127.0.0.1:'):url=line.strip().rstrip('/');break
            else:raise RuntimeError('launch failed')
            html=urllib.request.urlopen(url,timeout=10).read().decode();token=re.search(r"const token='([0-9a-f]{48})'",html)[1];rev=None;rows=[]
            def req(a=None):
                nonlocal rev
                h={'X-MHAC-Token':token,'Content-Type':'application/json','Origin':url}
                if rev:h['X-MHAC-Revision']=rev
                with urllib.request.urlopen(urllib.request.Request(url+('/action' if a else '/state'),data=json.dumps(a).encode() if a else None,headers=h),timeout=20) as r:
                    x=json.load(r);rev=r.headers['X-MHAC-Revision'];rows.append([a,x,rev]);return x
            req();req({'op':'preset','name':'repair','policy':'dependency'});req({'op':'step'});req({'op':'step'});req({'op':'enqueue','id':'1:1','action':'query','priority':0,'plan':[['clean','clean']]});req({'op':'step'})
            def ack():req({'op':'ack','token':rows[-1][1]['state']['endpoints']['requester']['delivery'][0]['token']})
            def prop(k):
                v=req({'op':k+'-preview','id':'1:1'})['result'];assert v['decision']=='proposal';req({'op':k+'-enqueue','id':'1:1','expected':v});req({'op':'step'})
            ack();prop('repair');ack();prop('repair')
            if strategy=='confirm':prop('confirm');ack()
            else:
                for id in ['2:0','2:1']:req({'op':'enqueue','id':id,'action':'data','priority':1,'plan':[['clean','clean']]});req({'op':'step'})
            final=rows[-1][1]['state'];assert final['scheduler']['spent']==(739968 if strategy=='confirm' else 725632)
            assert final['endpoints']['requester']['offers'][1]['evidence']['status']==('applied' if strategy=='confirm' else 'buffered')
            assert final['endpoints']['reporter']['semantic']['effects']==(['1:0','1:1'] if strategy=='confirm' else ['1:0','1:1','2:0','2:1'])
            assert all(o['evidence'] is None for o in final['endpoints']['requester']['offers'][2:])
            with zipfile.ZipFile(witness) as z:
                expected=json.loads(z.read('qualification/browser-integration-export.json'))
            def portable(s):
                s=json.loads(json.dumps(s))
                for w in s['recordings']:w['relative']=w['relative'].replace('\\','/')
                return s
            if strategy=='confirm':assert portable(final)==portable(expected)
            for i,w in enumerate(final['recordings']):
                with urllib.request.urlopen(urllib.request.Request(url+'/audio/'+str(i),headers={'X-MHAC-Token':token,'Origin':url}),timeout=20) as r:assert hashlib.sha256(r.read()).hexdigest()==w['sha256']
        finally:
            if proc.poll() is None:proc.stdin.write('stop\n');proc.stdin.flush();proc.communicate(timeout=20)
            assert proc.returncode==0
    fixture=r'''<script>const rows=ROW_DATA;window.index=0;window.posts=[];window.mode='normal';window.fetch=async(url,o={})=>{const response=(data,status=200,rev=rows[index][2])=>new Response(JSON.stringify(data),{status,headers:{'X-MHAC-Revision':rev}});const state=()=>rows[index][1].state||rows[index][1];if(url==='/state')return response(state());if(url!=='/action')throw Error('unexpected '+url);posts.push({action:JSON.parse(o.body),revision:o.headers['X-MHAC-Revision']});if(mode==='hold')return new Response('',{status:503});if(mode==='conflict'){index++;return response({error:'Session changed',current:state()},409)}if(mode==='diverge'){const next=structuredClone(rows[++index][1]);next.state.scheduler.jobs[0].plan=[['clean','clean']];return response(next)}return response(rows[++index][1]);};</script>'''.replace('ROW_DATA',json.dumps(rows,separators=(',',':')))
    def load(browser):
        p=browser.new_page(accept_downloads=True);p.set_content(html.replace('<script>',fixture+'<script>',1));p.wait_for_function("!document.getElementById('repairGuideNext').disabled");return p
    with sync_playwright() as p:
        browser=p.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);version=browser.version
        page=load(browser);errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        assert page.evaluate('posts.length')==0
        for n,(action,result,rev) in enumerate(rows[1:],1):
            if n==14:
                assert not page.locator('#guideStrategy').is_disabled();page.locator('#guideStrategy').select_option(strategy)
            actual=json.loads(page.locator('#repairGuideCommand').inner_text());assert actual==action,(n,actual,action)
            page.locator('#repairGuideNext').click();page.wait_for_function('(n)=>posts.length===n&&document.getElementById("status").textContent==="Ready"',arg=n)
            assert page.evaluate('posts.at(-1)')=={'action':action,'revision':rows[n-1][2]}
            state=result['state'];recordings=state['recordings'];
            if state['initialized']:
                metrics=json.loads(page.locator('#guideMetrics').inner_text());assert metrics['chargedSeconds']==state['scheduler']['spent']/16000 and metrics['evaluatorOnlyRemoteEffects']==state['endpoints']['reporter']['semantic']['effects']
            if n>=14:assert page.locator('#guideStrategy').is_disabled()
            assert page.locator('#loadAudio').is_disabled()==(not recordings)
            if recordings:assert page.locator('#recording').input_value()==str(len(recordings)-1)
        assert page.locator('#guideStrategy').is_disabled();assert page.locator('#repairGuideNext').is_disabled();assert 'Complete' in page.locator('#repairGuideExplain').inner_text();assert not errors,errors
        with page.expect_download() as d:page.locator('#export').click()
        assert json.loads(P(d.value.path()).read_text())==final;page.close()
        page=load(browser);page.evaluate("mode='conflict'");page.locator('#repairGuideNext').click();page.wait_for_function("document.getElementById('status').textContent==='Command refused'");assert page.evaluate('posts.length')==1
        page.evaluate("mode='normal'");page.locator('#repairGuideRefresh').click();page.wait_for_function("document.getElementById('status').textContent==='Ready'");assert page.evaluate('posts.length')==1
        page.evaluate("mode='hold'");page.locator('#repairGuideNext').click();page.wait_for_function("!document.getElementById('heldNotice').hidden");assert page.locator('#repairGuideNext').is_disabled() and page.locator('#repairGuideRefresh').is_disabled();page.evaluate("document.getElementById('repairGuideNext').onclick();document.getElementById('repairGuideRefresh').onclick()");assert page.evaluate('posts.length')==2;page.close()
        page=load(browser);page.evaluate("mode='diverge'");page.locator('#repairGuideNext').click();page.wait_for_function("document.getElementById('repairGuideExplain').textContent.includes('differs')");assert page.locator('#repairGuideNext').is_disabled() and not page.locator('#step').is_disabled();page.close()
        # Refresh after a preview discards the approval; the guide cannot enqueue cached proposals.
        page=load(browser)
        for n in range(1,8):
            page.locator('#repairGuideNext').click();page.wait_for_function('(n)=>posts.length===n&&document.getElementById("status").textContent==="Ready"',arg=n)
        assert json.loads(page.locator('#repairGuideCommand').inner_text())['op']=='repair-enqueue'
        page.locator('#repairGuideRefresh').click();page.wait_for_function("document.getElementById('status').textContent==='Ready'");assert json.loads(page.locator('#repairGuideCommand').inner_text())['op']=='repair-preview';assert page.evaluate('posts.length')==7;page.close();browser.close()
    return {'strategy':strategy,'remote_effects':final['endpoints']['reporter']['semantic']['effects'],'requester_stopped_evidence':final['endpoints']['requester']['offers'][1]['evidence'],'remaining_samples':739968-final['scheduler']['spent'],'common_commands':[a for a,_,_ in rows[1:14]],'native_actions':len(rows)-1,'native_recordings':len(final['recordings']),'charged_samples':final['scheduler']['spent'],'final_state_matches_original_witness':strategy=='confirm','browser':version,'dom_guided_actions':len(rows)-1,'manual_conflict_refresh_hold_divergence_and_review_invalidation':'PASS','export_matches':True,'scope':'native Linux HTTP plus isolated DOM fixture; Windows/browser transport/physical NOT RUN'}
if __name__=='__main__':
    results=[run(*map(P,sys.argv[1:]),strategy) for strategy in ['confirm','data']]
    assert results[0]['common_commands']==results[1]['common_commands']
    print(json.dumps(results,indent=2))
