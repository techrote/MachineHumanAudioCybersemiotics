"""Author qualification: exact focused PCM, matched conditions and media controls."""
import base64, hashlib, importlib.util, json, pathlib, shutil, sys, tempfile
from html.parser import HTMLParser
P=pathlib.Path
spec=importlib.util.spec_from_file_location('erasure',P(__file__).with_name('erasure-replay.py')); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
root=P(sys.argv[1]); cases=m.load(root); report=m.render(cases)
class Tracks(HTMLParser):
    def __init__(self): super().__init__(); self.tracks=[]
    def handle_starttag(self,tag,attrs):
        if tag=='audio':
            d=dict(attrs); assert 'autoplay' not in d; self.tracks.append(base64.b64decode(d['src'].split(',',1)[1],validate=True))
p=Tracks(); p.feed(report); expected=[]
for mode,(s,r,_) in cases.items():
    for n in (2,3):
        for i in range(s['trace'][n-1]['slots']):
            for k in ('tx','rx'):
                src=r[n,k][0]; b=src[44+i*m.SLOT*2:44+(i+1)*m.SLOT*2]; expected.append(b)
        expected.append(r[n,'cue'][0][44:])
assert [b[44:] for b in p.tracks]==expected and len(expected)==28
assert cases['request'][1][2,'cue'][0]==cases['reply'][1][2,'cue'][0]
with tempfile.TemporaryDirectory() as tmp:
    dest=P(tmp)/'cases'; shutil.copytree(root,dest)
    def refuse():
        try: m.load(dest)
        except ValueError: return
        raise AssertionError('invalid evidence accepted')
    f=dest/'request/initial.json'; b=f.read_bytes(); f.write_bytes(b+b' '); refuse(); f.write_bytes(b)
    f=dest/'reply/session/02-rx.wav'; b=f.read_bytes(); f.write_bytes(b[:-1]+bytes([b[-1]^1])); refuse(); f.write_bytes(b)
    f=dest/'request/export.json'; b=f.read_bytes(); v=json.loads(b); v['trace'][1]['action']['loss']='reply'; f.write_text(json.dumps(v)); refuse(); f.write_bytes(b)
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']); page=browser.new_page(); errors=[]; page.on('pageerror',lambda e:errors.append(str(e))); page.set_content(report,wait_until='load')
    assert page.locator('audio').count()==28 and page.locator('.evaluator:visible').count()==0
    page.locator('#show').check(); assert page.locator('.evaluator:visible').count()==6; page.locator('#show').uncheck()
    assert page.evaluate('[...document.querySelectorAll("audio")].every(a=>a.paused&&a.volume===.12&&!a.autoplay)')
    durations=page.evaluate('''async()=>{let out=[];for(const a of document.querySelectorAll('audio')){a.preload='metadata';a.load();await new Promise((ok,no)=>{if(a.readyState>=1)return ok();a.addEventListener('loadedmetadata',ok,{once:true});a.addEventListener('error',()=>no(Error('media error')),{once:true});setTimeout(()=>no(Error('timeout')),5000)});out.push(a.duration)}return out}''')
    assert all(abs(t-len(b)/32000)<1e-5 for t,b in zip(durations,expected))
    page.evaluate('''async()=>{let [a,b]=document.querySelectorAll('audio');await a.play();await b.play()}''');page.wait_for_function('document.querySelectorAll("audio")[0].paused');page.locator('#stop').click();assert page.evaluate('[...document.querySelectorAll("audio")].every(a=>a.paused)'); assert not errors,errors
    version=browser.version;browser.close()
print(json.dumps({'result':'PASS','tracks':len(expected),'same_uncertainty_cue':True,'negative_controls':['initial mismatch','altered PCM','wrong condition'],'browser':version,'durations':durations,'report_sha256':hashlib.sha256(report.encode()).hexdigest(),'scope':'author native HTTP capture and isolated Chromium DOM/media, no physical or Windows evidence'},indent=2))
