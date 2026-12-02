"""Author native HTTP/PCM plus isolated Chromium DOM fixture; no ordinary browser navigation."""
import importlib.util,json,pathlib,subprocess,sys,urllib.request,tempfile,shutil
from playwright.sync_api import sync_playwright
P=pathlib.Path
here=P(__file__).parent
def mod(name):
    spec=importlib.util.spec_from_file_location(name,here/(name+'.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
runner=mod('run-study')
def S(op,id=23,seq=1,prev=0,loss='clean'):return dict(type='send',op=op,id=id,seq=seq,prev=prev,loss=loss)
def R(op,id,result,seq=1,prev=0):return runner.step(S(op,id,seq,prev),result)
def F(id,result):return [R('intent',id,result),runner.step(dict(type='commit',id=id),'committed'),runner.step(dict(type='ack',id=id),'acknowledged')]
def C(id):return [R('query',id,'unseen'),R('cancel',id,'cancelled')]
def cases():
    clean=dict(name='clean',steps=[R('observe',23,'observed'),R('apply',23,'applied'),*F(23,'applied'),R('release',23,'released')],remote=1,local=1)
    request=dict(name='request',steps=[R('observe',23,'observed'),runner.step(S('apply',loss='request'),'unknown: no authenticated reply'),R('intent',23,'allocated'),R('query',23,'unseen'),R('apply',23,'applied'),*F(23,'applied'),R('release',23,'released')],remote=1,local=1)
    return [clean,request,dict(name='priority23',steps=[R('observe',24,'observed'),R('observe',23,'observed'),R('apply',23,'applied'),*F(23,'applied'),*C(24),*F(24,'cancelled'),R('release',24,'released')],remote=1,local=1),dict(name='priority24',steps=[R('observe',23,'observed'),R('observe',24,'observed'),R('apply',24,'applied'),*C(23),*F(23,'cancelled'),*F(24,'applied'),R('release',24,'released')],remote=1,local=1),dict(name='reacquire',steps=[R('observe',24,'observed'),R('observe',23,'observed'),R('apply',23,'applied'),*F(23,'applied'),runner.step(dict(type='reopen'),'simulated world reopened'),R('query',24,'unseen'),R('replace',24,'observed',2,1),R('apply',24,'applied',2,1),*F(24,'applied'),R('release',24,'released')],remote=2,local=2)]
def main():
    runtime=P(sys.argv[1]).resolve();out=P(sys.argv[2]).resolve();out.mkdir();report=[]
    with tempfile.TemporaryDirectory() as tmp:
        live=P(tmp)/'runtime';shutil.copytree(runtime,live)
        proc=subprocess.Popen(['node',str(live/'cumulative-v2-staging/launch-v2.cjs'),'interaction','--new'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        try:
            for line in proc.stdout:
                if line.startswith('http://127.0.0.1:'):url=line.strip().rstrip('/');break
            else:raise RuntimeError('launch failed')
            page=urllib.request.urlopen(url,timeout=10).read().decode();import re
            token=re.search(r'const T="([0-9a-f]{48})"',page)[1]
            initial=json.loads(urllib.request.urlopen(urllib.request.Request(url+'/state',headers={'X-Desk':token}),timeout=10).read())
        finally:
            proc.stdin.write('stop\n');proc.stdin.flush();proc.communicate(timeout=20);assert proc.returncode==0
        for case in cases():report.append(runner.execute(live,case,out/case['name']))
        with sync_playwright() as pw:
            b=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);errors=[];checks=[]
            for case in cases():
                v=json.loads((out/case['name']/'export.json').read_text());states=[initial]+[{**v,'trace':v['trace'][:i+1],'requester':t['requester'],'evaluator':t['evaluator']} for i,t in enumerate(v['trace'])]
                pg=b.new_page(accept_downloads=True);pg.on('pageerror',lambda e:errors.append(str(e)))
                fix='<script>window.states='+json.dumps(states).replace('</','<\\/')+''';window.pos=0;window.sent=[];window.fetch=async(u,o={})=>{if(u==='/action'){window.sent.push({action:JSON.parse(o.body),revision:o.headers['X-Desk-Revision']});window.pos++;}return new Response(JSON.stringify(window.states[window.pos]),{headers:{'Content-Type':'application/json'}})};</script>'''
                pg.set_content(page.replace('<script>',fix+'<script>',1));pg.wait_for_function("document.getElementById('status').textContent==='Session ready'");pg.locator('summary').first.click();pg.locator('#composerPreset').select_option(case['name']);pg.locator('#composerLoad').click();expected=[dict(action=t['action'],expect=t['result']) for t in case['steps']];assert json.loads(pg.locator('#composerText').input_value())['steps']==expected
                with pg.expect_download() as download:pg.locator('#composerSave').click()
                assert json.loads(P(download.value.path()).read_text())['steps']==expected
                pg.locator('#composerArm').click();assert pg.evaluate('sent.length')==0
                for i,step in enumerate(expected):
                    assert pg.locator('#guideNext').is_enabled(),(case['name'],i,pg.locator('#composerNote').inner_text());assert json.loads(pg.locator('#guideCommand').inner_text())==step['action'];pg.locator('#guideNext').click();pg.wait_for_function(f'pos==={i+1} && !busy');assert pg.evaluate('sent.at(-1)')==dict(action=step['action'],revision=str(i));assert pg.locator('#status').inner_text()==step['expect']
                assert pg.locator('#guideNext').is_disabled();assert pg.evaluate('sent.length')==len(expected);checks.append(case['name']+': all deliberate steps and export');pg.close()
            # Verify that the replacement step is disallowed without matching evidence, and malformed combinations fail arming.
            pg=b.new_page();pg.on('pageerror',lambda e:errors.append(str(e)))
            v=json.loads((out/'reacquire/export.json').read_text());t=v['trace'][7];bad={**v,'trace':v['trace'][:8],'requester':{**t['requester'],'knowledge':None},'evaluator':t['evaluator']};fix='<script>window.sent=[];window.fetch=async(u,o={})=>{if(u===\'/action\')window.sent.push(o);return new Response(JSON.stringify('+json.dumps(bad).replace('</','<\\/')+'),{headers:{\'Content-Type\':\'application/json\'}})};</script>'
            pg.set_content(page.replace('<script>',fix+'<script>',1));pg.wait_for_function("document.getElementById('status').textContent==='Session ready'");pg.locator('summary').first.click();pg.locator('#composerPreset').select_option('reacquire');pg.locator('#composerLoad').click();pg.locator('#composerArm').click();assert pg.locator('#guideNext').is_disabled() and 'UNSEEN evidence' in pg.locator('#composerNote').inner_text();assert pg.evaluate('sent.length')==0
            p=json.loads(pg.locator('#composerText').input_value());p['steps'][8]['action']['prev']=0;pg.locator('#composerText').fill(json.dumps(p));pg.locator('#composerArm').click();assert 'Unsupported operation' in pg.locator('#composerNote').inner_text();assert pg.locator('#guideNext').is_disabled();checks.append('missing replacement evidence and wrong predecessor blocked');pg.close();assert not errors,errors;version=b.version;b.close()
    receipt=dict(native=report,chromium=version,dom_fixture=checks,ordinary_browser_navigation='not attempted; previously blocked by administrator policy',python=sys.version,node=subprocess.check_output(['node','--version'],text=True).strip());(out/'receipt.json').write_text(json.dumps(receipt,indent=2));print(json.dumps(receipt,indent=2))
if __name__=='__main__':main()
