"""Author qualification of chronological replay using captured native dialogue."""
import base64,hashlib,importlib.util,json,pathlib,shutil,sys,tempfile
from html.parser import HTMLParser
P=pathlib.Path
spec=importlib.util.spec_from_file_location('replay',P(__file__).with_name('dialogue-replay.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
root=P(sys.argv[1]); data=m.read_session(root/'export.json',root/'session');s,records,_=data;report=m.render(data)
assert len(s['trace'])==10 and len(records)==26 and sum(t['wireSamples'] for t in s['trace'])==788480
for n in (2,8):
    tx=records[n,'tx'][1];rx=records[n,'rx'][1]
    assert tx[:49280]==rx[:49280] and any(tx[49280:]) and not any(rx[49280:])
    assert s['trace'][n-1]['result']=='unknown: no authenticated reply'
for n in (6,7):assert (n,'tx') not in records and (n,'rx') not in records and s['trace'][n-1]['wireSamples']==0
assert s['trace'][7]['requester']['releaseConfirmed']==22 and s['trace'][7]['evaluator']['releaseFloor']==23
assert s['trace'][8]['requester']['releaseConfirmed']==23
class Tracks(HTMLParser):
    def __init__(self):super().__init__();self.tracks=[]
    def handle_starttag(self,tag,attrs):
        if tag=='audio':
            d=dict(attrs);assert 'autoplay' not in d;self.tracks.append(base64.b64decode(d['src'].split(',',1)[1],validate=True))
p=Tracks();p.feed(report);expected=[v[0] for v in records.values()];assert p.tracks==expected

def refuse(fn):
    try:fn()
    except ValueError:return
    raise AssertionError('invalid evidence accepted')
with tempfile.TemporaryDirectory() as tmp:
    copy=P(tmp)/'dialogue';shutil.copytree(root,copy)
    def read():return m.read_session(copy/'export.json',copy/'session')
    wav=copy/'session/02-rx.wav';b=wav.read_bytes();wav.write_bytes(b[:-1]+bytes([b[-1]^1]));refuse(read);wav.write_bytes(b)
    lock=P(str(copy/'session')+'.dialogue072.lock');lock.touch();refuse(read);lock.unlink()
    f=copy/'export.json';original=f.read_bytes();v=json.loads(original);v['trace'][1]['wireSamples']=0;f.write_text(json.dumps(v));refuse(read);f.write_bytes(original)
    v=json.loads(original);v['trace'][5]['wavs']['tx']=v['trace'][5]['wavs']['cue'];f.write_text(json.dumps(v));refuse(read);f.write_bytes(original)
    v=json.loads(original);v['trace'][-1]['requester']['releaseConfirmed']=22;f.write_text(json.dumps(v));refuse(read);f.write_bytes(original)
    v=json.loads(original);bad=bytearray(b);bad[24:28]=(8000).to_bytes(4,'little');wav.write_bytes(bad);v['trace'][1]['wavs']['rx']['sha256']=hashlib.sha256(bad).hexdigest();f.write_text(json.dumps(v));refuse(read);wav.write_bytes(b);f.write_bytes(original)
    (copy/'session/extra.wav').write_bytes(b);refuse(read);(copy/'session/extra.wav').unlink()
    v=json.loads(original);v['trace'][0]['requester']['app']['effects']='<script>alert(1)</script>';f.write_text(json.dumps(v));assert '&lt;script&gt;alert(1)&lt;/script&gt;' in m.render(read())
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(report,wait_until='load')
    assert page.locator('article').count()==10 and page.locator('audio').count()==26 and page.locator('.evaluator:visible').count()==0
    page.locator('#show').check();assert page.locator('.evaluator:visible').count()==10;page.locator('#show').uncheck();assert page.locator('.evaluator:visible').count()==0
    assert page.evaluate('[...document.querySelectorAll("audio")].every(a=>a.paused&&a.volume===.12&&!a.autoplay)')
    durations=page.evaluate('''async()=>{let out=[];for(const a of document.querySelectorAll('audio')){a.preload='metadata';a.load();await new Promise((resolve,reject)=>{if(a.readyState>=1)return resolve();a.addEventListener('loadedmetadata',resolve,{once:true});a.addEventListener('error',()=>reject(Error('media error')),{once:true});setTimeout(()=>reject(Error('metadata timeout')),5000)});out.push(a.duration)}return out}''')
    assert all(abs(d-(len(b)-44)/32000)<1e-5 for d,b in zip(durations,expected))
    page.evaluate('''async()=>{let [a,b]=document.querySelectorAll('audio');await a.play();await b.play()}''');page.wait_for_function('document.querySelectorAll("audio")[0].paused');page.locator('#stop').click();assert page.evaluate('[...document.querySelectorAll("audio")].every(a=>a.paused)');assert not errors,errors
    version=browser.version;browser.close()
print(json.dumps({'result':'PASS','actions':10,'recordings':26,'wire_samples':788480,'erased_reply_slots':[2,8],'local_only_steps':[6,7],'negative_controls':['altered PCM','lock','wire accounting','local recording inventory','final snapshot mismatch','rehashed wrong PCM header','extra WAV','HTML escaping'],'browser':version,'media_metadata_seconds':durations,'evaluator_toggle':'PASS','exclusive_playback_and_stop':'PASS','report_sha256':hashlib.sha256(report.encode()).hexdigest(),'scope':'native capture + isolated Chromium DOM/media; no ordinary navigation, Windows or audible playback claim'},indent=2))
