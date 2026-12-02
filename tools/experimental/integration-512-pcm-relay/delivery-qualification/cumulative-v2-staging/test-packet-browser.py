"""Isolated DOM/media fixture; not ordinary navigation or physical audition."""
import hashlib, json, pathlib
from playwright.sync_api import sync_playwright
root=pathlib.Path('out')
expected=json.loads((root/'receipt.json').read_text())
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    page=browser.new_page(accept_downloads=True)
    errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    page.set_content((root/'packet-score.html').read_text())
    for name,record in expected['arrangements'].items():
        page.select_option('#preset',name);page.click('#load');page.click('#render')
        page.wait_for_function('document.querySelector("audio").readyState >= 1')
        assert abs(page.locator('audio').evaluate('(a)=>a.duration')-record['seconds'])<.002
        assert page.locator('audio').evaluate('(a)=>a.paused && a.volume===0.25')
        with page.expect_download() as d:page.click('#download')
        assert hashlib.sha256(d.value.path().read_bytes()).hexdigest()==record['sha256']
        page.click('#stop');assert page.locator('audio').evaluate('(a)=>a.paused')
    with page.expect_download() as d:page.click('#save')
    score=d.value.path().read_bytes()
    page.fill('#score','{"version":1,"bpm":0}');assert page.is_disabled('#download')
    page.click('#render');assert 'Invalid score' in page.inner_text('#status')
    page.set_input_files('#import',{'name':'score.json','mimeType':'application/json','buffer':score})
    page.wait_for_function('JSON.parse(document.querySelector("#score").value).bpm === 96')
    page.click('#render');assert page.is_enabled('#download')
    page.select_option('#source','open-erased');page.click('#preview');assert page.is_disabled('#download')
    page.wait_for_function('document.querySelector("audio").readyState >= 1')
    assert not errors,errors
    print(json.dumps({'browser':browser.version,'fixture':'isolated set_content DOM/media','all_preset_browser_wav_matches':True,'metadata':True,'no_autoplay':True,'edit_invalidates':True,'invalid_refusal':True,'import_export':True,'preview':True,'physical_audition':False},indent=2))
    browser.close()
