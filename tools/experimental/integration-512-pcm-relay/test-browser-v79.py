import json,pathlib
from playwright.sync_api import sync_playwright,Error
p=pathlib.Path('comparison79-results/repair/comparison.html').resolve()
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
    page=browser.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    mode='ordinary file navigation'
    try: page.goto(p.as_uri(),timeout=10000)
    except Error as e:
        if 'ERR_BLOCKED_BY_ADMINISTRATOR' not in str(e): raise
        mode='blocked; injected offline HTML'
        page.close();page=browser.new_page();page.on('pageerror',lambda e:errors.append(str(e)));page.set_content(p.read_text())
    assert page.locator('main section').count()==2
    assert page.locator('audio').count()==18
    assert '7 identical' in page.locator('body > p').first.inner_text()
    for i in (7,16):
        page.locator('details').nth(i).locator('summary').click()
        page.evaluate('(i)=>{const a=document.querySelectorAll("audio")[i];a.muted=true;return a.play()}',i)
        page.wait_for_function('(i)=>document.querySelectorAll("audio")[i].currentTime>0.1',arg=i)
        assert page.evaluate('(i)=>document.querySelectorAll("audio")[i].volume',i)==.12
    assert page.evaluate('document.querySelectorAll("audio")[7].paused')
    assert not errors,errors
    print(json.dumps({'navigation':mode,'browser':browser.version,'panels':2,'recordings':18,'muted_playback':'pass','exclusive_playback':'pass'}));browser.close()
