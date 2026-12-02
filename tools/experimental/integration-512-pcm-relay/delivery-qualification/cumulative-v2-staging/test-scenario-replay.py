"""Author qualification: supplied PCM and isolated Chromium DOM/media controls."""
import hashlib, json, pathlib, shutil, tempfile, importlib.util
from playwright.sync_api import sync_playwright
P=pathlib.Path
spec=importlib.util.spec_from_file_location('replay',P(__file__).with_name('scenario-replay.py')); R=importlib.util.module_from_spec(spec);spec.loader.exec_module(R)
base=P(__file__).parent/'composer-captures'
def load(name):
    d=base/name;return R.session(name,d/'export.json',d,d/'plan.json')
sessions=[load(x) for x in ('clean','request','reply','extended')]
assert [len(x['rows']) for x in sessions]==[6,9,6,8]
assert all(r['audit']=='match' for s in sessions for r in s['rows'])
assert sum(len(r['tracks']) for s in sessions for r in s['rows'])==71
with tempfile.TemporaryDirectory() as tmp:
    dest=P(tmp)/'session';shutil.copytree(base/'clean',dest);p=dest/'plan.json';plan=json.loads(p.read_text());plan['steps'][0]['expect']='wrong';plan['steps'].append(plan['steps'][0]);p.write_text(json.dumps(plan));v=R.session('</script><script>alert(1)</script>',dest/'export.json',dest,p);assert v['rows'][0]['audit']=='mismatch' and v['planned']==7
    assert '</script><script>alert(1)</script>' not in R.render([v])
    f=dest/'01-tx.wav';b=f.read_bytes();f.write_bytes(b[:-1]+bytes([b[-1]^1]))
    try:R.session('bad',dest/'export.json',dest,p)
    except ValueError as e:assert 'digest' in str(e)
    else:raise AssertionError('altered PCM accepted')
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox']);page=browser.new_page();errs=[];page.on('pageerror',lambda e:errs.append(str(e)));page.set_content(R.render(sessions),timeout=60000)
    assert '1 steps' in page.locator('#summary').inner_text();page.locator('#prefix').click();assert page.get_by_label('Action 1',exact=True).input_value()=='1' and page.get_by_label('Action 2',exact=True).input_value()=='1'
    assert 'Evaluator only: remote effects' not in page.locator('#panes').inner_text();page.locator('#truth').check();assert 'Evaluator only: remote effects' in page.locator('#panes').inner_text()
    checks=0
    for k,s in enumerate(sessions):
        page.get_by_label('Session 1',exact=True).select_option(str(k))
        for i,r in enumerate(s['rows']):
            page.get_by_label('Action 1',exact=True).select_option(str(i));players=page.locator('#panes section').first.locator('audio');assert players.count()==len(r['tracks'])
            for j,t in enumerate(r['tracks'].values()):
                a=players.nth(j);actual=a.evaluate('(a)=>a.src.split(",")[1]');assert actual==t['wav'];checks+=1
    page.get_by_label('Session 1',exact=True).select_option('0');a=page.locator('audio').first;b=page.locator('audio').nth(1);a.evaluate('a=>new Promise((resolve,reject)=>{a.addEventListener("loadedmetadata",resolve,{once:true});a.addEventListener("error",reject,{once:true});a.load()})');assert abs(a.evaluate('a=>a.duration')-6.16)<.001
    a.evaluate('a=>a.play()');b.evaluate('a=>a.play()');assert a.evaluate('a=>a.paused');page.locator('#stop').click();assert page.evaluate('[...document.querySelectorAll("audio")].every(a=>a.paused)');assert not errs,errs
    print(json.dumps(dict(sessions=4,actions=29,recording_correspondence=checks,plan_mismatch=True,altered_pcm_refused=True,chromium=browser.version,isolated_dom_media=True),indent=2));browser.close()
