"""Author qualification of the offline viewer using retained native captures."""
import base64,hashlib,importlib.util,json,pathlib,shutil,tempfile,sys
from html.parser import HTMLParser
P=pathlib.Path
spec=importlib.util.spec_from_file_location('paired',P(__file__).with_name('paired-replay.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
root=P(sys.argv[1]);a=root/'confirm';b=root/'data'
def read(d):return m.read_session(d/'export.json',d/'session')
def refuse(fn):
    try:fn()
    except ValueError:return
    raise AssertionError('invalid pair accepted')
a0,b0=read(a),read(b);report=m.render(a0,b0);assert len(m.compare(a0,b0))==7
class Tracks(HTMLParser):
    def __init__(self):super().__init__();self.tracks=[]
    def handle_starttag(self,t,attrs):
        if t=='audio':
            d=dict(attrs);assert 'autoplay' not in d;self.tracks.append(base64.b64decode(d['src'].split(',',1)[1],validate=True))
p=Tracks();p.feed(report);common=m.compare(a0,b0);expected=[a0[1][k][1] for k in common]+[r[k][1] for r in [a0[1],b0[1]] for k in sorted(r) if k not in common];assert p.tracks==expected
with tempfile.TemporaryDirectory() as tmp:
    copy=P(tmp)/'data';shutil.copytree(b,copy);w=next((copy/'session').rglob('*.wav'));orig=w.read_bytes();w.write_bytes(orig[:-1]+bytes([orig[-1]^1]));refuse(lambda:read(copy));w.write_bytes(orig)
    f=copy/'export.json';original=f.read_bytes();v=json.loads(original);v['scheduler']['jobs'][0]['priority']=False;f.write_text(json.dumps(v));refuse(lambda:m.render(a0,read(copy)));f.write_bytes(original)
    lock=P(str(copy/'session')+'.live75.lock');lock.touch();refuse(lambda:read(copy));lock.unlink()
    v=json.loads(original);v['recordings'][0]['relative']='../outside.wav';f.write_text(json.dumps(v));refuse(lambda:read(copy));f.write_bytes(original)
    v=json.loads(original);v['recordings'].pop();f.write_text(json.dumps(v));refuse(lambda:read(copy));f.write_bytes(original)
    refuse(lambda:m.render(b0,a0));refuse(lambda:m.strict_json('{"x":1e999}'));refuse(lambda:m.strict_json('{"x":1,"x":2}'))
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(report,wait_until='load');assert page.locator('audio').count()==11
    assert page.evaluate('[...document.querySelectorAll("audio")].every(a=>a.paused&&a.volume===.12&&!a.autoplay)')
    durations=page.evaluate('''async()=>{let out=[];for(const a of document.querySelectorAll('audio')){a.preload='metadata';a.load();await new Promise((resolve,reject)=>{if(a.readyState>=1)return resolve();a.addEventListener('loadedmetadata',resolve,{once:true});a.addEventListener('error',()=>reject(Error('media error')),{once:true});setTimeout(()=>reject(Error('metadata timeout')),5000)});out.push(a.duration)}return out}''')
    assert all(abs(d-(len(b)-44)/32000)<1e-5 for d,b in zip(durations,expected))
    page.evaluate('''async()=>{let [a,b]=document.querySelectorAll('audio');await a.play();await b.play();}''');page.wait_for_function('document.querySelectorAll("audio")[0].paused');page.locator('#stop').click();assert page.evaluate('[...document.querySelectorAll("audio")].every(a=>a.paused)');assert not errors,errors
    version=browser.version;browser.close()
print(json.dumps({'result':'PASS','common_recordings':7,'embedded_recordings':11,'original_recordings':18,'negative_controls':['altered PCM','typed common job difference','lock','path traversal','missing recording','reversed routes','numeric overflow','duplicate key'],'browser':version,'media_metadata_seconds':durations,'playback_switch_and_stop':'PASS','report_sha256':hashlib.sha256(report.encode()).hexdigest(),'scope':'native HTTP capture + isolated Chromium DOM/media; no ordinary file navigation, Windows or audible playback claim'},indent=2))
