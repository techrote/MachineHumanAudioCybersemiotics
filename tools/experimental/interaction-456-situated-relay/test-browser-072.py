from pathlib import Path
import subprocess,tempfile,json,urllib.request,base64
from playwright.sync_api import sync_playwright
p=Path(__file__).resolve().parent
result={}
with tempfile.TemporaryDirectory() as tmp:
 proc=subprocess.Popen(['node',str(p/'dialogue-072.cjs'),str(Path(tmp)/'session'),'0'],stdout=subprocess.PIPE,text=True)
 try:
  base=proc.stdout.readline().strip().rstrip('/')
  with sync_playwright() as w:
   b=w.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox']);page=b.new_page(accept_downloads=True);errors=[]
   def bind(pg):pg.on('pageerror',lambda e:errors.append(str(e)))
   bind(page)
   try:
    page.goto(base,timeout=7000);page.wait_for_function('document.querySelector("#status").textContent==="Session ready"',timeout=5000);result['ordinary_navigation']='passed'
   except Exception as e:
    result['ordinary_navigation']='blocked: '+str(e).splitlines()[0];page.close();page=b.new_page(accept_downloads=True);bind(page)
    # Test-only bridge: UI still calls the actual Node server. This does not test browser security enforcement.
    def bridge(source):
     req=urllib.request.Request(base+source['path'],data=source['body'].encode() if source.get('body') else None,headers=source['headers'],method=source['method'])
     with urllib.request.urlopen(req) as r:return {'status':r.status,'body':base64.b64encode(r.read()).decode(),'type':r.headers.get('Content-Type')}
    page.expose_function('nativeBridge',bridge)
    page.add_init_script('')
    html=urllib.request.urlopen(base).read().decode()
    bridge_script="""<script>window.fetch=async(path,o={})=>{const r=await nativeBridge({path,method:o.method||'GET',headers:o.headers||{},body:o.body});return new Response(Uint8Array.from(atob(r.body),x=>x.charCodeAt(0)),{status:r.status,headers:{'Content-Type':r.type}})};</script>"""
    page.set_content(html.replace('<script>const T=',bridge_script+'<script>const T='),wait_until='domcontentloaded')
    page.wait_for_function('document.querySelector("#status").textContent==="Session ready"',timeout=7000)
   def click(op,expected,id=23,loss='clean'):
    page.fill('#id',str(id));page.select_option('#loss',loss);page.click('[data-op="'+op+'"]');page.wait_for_function('(s)=>document.querySelector("#status").textContent===s',arg=expected,timeout=10000)
   click('observe','observed');click('apply','unknown: no authenticated reply',loss='reply');click('skip','skipped',24);click('skip','window',25);assert 'first unclosed intent 23' in page.locator('#advice').inner_text();click('intent','applied')
   for op,expected in [('commit','committed'),('ack','acknowledged')]:
    page.click('[data-local="'+op+'"]');page.wait_for_function('(s)=>document.querySelector("#status").textContent===s',arg=expected)
   click('release','unknown: no authenticated reply',loss='reply');click('release','released');click('skip','skipped',25);result['dialogue_controls']='passed'
   page.select_option('#record','9');page.select_option('#sound','cue');page.click('#listen');audio=page.locator('#player');assert audio.get_attribute('src')=='/audio/9/cue';page.wait_for_function('Number(document.querySelector("#wave").dataset.samples)>0');assert page.locator('#wave').evaluate('(c)=>c.getContext("2d").getImageData(0,0,c.width,c.height).data.some((v,i)=>i%4===3&&v>0)');result['measured_waveform']='passed'
   if result['ordinary_navigation']!='passed':
    data=urllib.request.urlopen(base+'/audio/9/cue').read();audio.evaluate('(a,s)=>{a.src=s}', 'data:audio/wav;base64,'+base64.b64encode(data).decode())
   audio.evaluate('(a)=>{a.muted=true;return a.play()}');page.wait_for_function('document.querySelector("audio").currentTime>0',timeout=5000);result['muted_playback']='passed'
   with page.expect_download() as d:page.click('#export')
   exported=json.loads(Path(d.value.path()).read_text());assert exported['requester']['releaseConfirmed']==23;assert exported['evaluator']['floor']==25;assert len(exported['trace'])==10;result['json_export']='passed';assert not errors,errors;result['page_errors']=errors;b.close()
 finally:
  proc.terminate();proc.wait(timeout=5)
print(json.dumps(result,indent=2))
