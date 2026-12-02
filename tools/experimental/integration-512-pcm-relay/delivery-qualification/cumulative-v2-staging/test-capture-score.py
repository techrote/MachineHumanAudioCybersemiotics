"""Run after capture-score.py; tests supplied capture integrity and actual browser edits."""
import hashlib, json, pathlib, sys, tempfile, zipfile
from playwright.sync_api import sync_playwright
from importlib.machinery import SourceFileLoader
P=pathlib.Path
M=SourceFileLoader('capture_score',str(P(__file__).with_name('capture-score.py'))).load_module()
archive,root=P(sys.argv[1]),P(sys.argv[2]); source=M.capture(archive)
with tempfile.TemporaryDirectory() as tmp:
    bad=P(tmp)/'bad.zip'
    with zipfile.ZipFile(archive) as z: files={n:z.read(n) for n in z.namelist()}
    wav=next(n for n in files if n.endswith('.wav')); files[wav]=files[wav][:-1]+bytes([files[wav][-1]^1])
    def refuse():
        with zipfile.ZipFile(bad,'w') as z:
            for n,b in files.items(): z.writestr(n,b)
        try: M.capture(bad)
        except ValueError: return
        raise AssertionError('Altered recording accepted')
    refuse()
    files['SHA256SUMS']=''.join(f'{M.digest(b)}  {n}\n' for n,b in sorted(files.items()) if n!='SHA256SUMS').encode(); refuse()
expected=json.loads((root/'receipt.json').read_text()); name=next(n for n in expected['arrangements'] if n.startswith('Capture '))
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    page=browser.new_page(accept_downloads=True); errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.set_content((root/'capture-score.html').read_text()); page.select_option('#preset',name);page.click('#load')
    count=expected['arrangements'][name]['events']; assert page.locator('#clip-grid button').count()==count
    page.click('#render');page.wait_for_function('document.querySelector("audio").readyState>=1')
    with page.expect_download() as d:page.click('#download')
    assert hashlib.sha256(d.value.path().read_bytes()).hexdigest()==expected['arrangements'][name]['sha256']
    page.select_option('#clip-select','0');page.fill('#clip-gain','0.2');page.click('#clip-apply');assert page.is_disabled('#download')
    assert page.evaluate('JSON.parse(document.querySelector("#score").value).events[0][5]')==.2
    page.click('#clip-add');assert page.locator('#clip-grid button').count()==count+1
    page.click('#clip-delete');assert page.locator('#clip-grid button').count()==count
    page.fill('#clip-beat','99');page.click('#clip-add');assert 'Invalid event' in page.inner_text('#clip-status');assert page.locator('#clip-grid button').count()==count
    assert not errors,errors
    print(json.dumps({'browser':browser.version,'fixture':'isolated DOM/media','capture_sources':len(source),'altered_wav_refused':True,'rehashed_manifest_trace_mismatch_refused':True,'browser_native_wav_equal':True,'graphical_edit_add_delete':True,'invalid_event_refused':True,'render_invalidated':True,'physical_audition':False},indent=2));browser.close()
