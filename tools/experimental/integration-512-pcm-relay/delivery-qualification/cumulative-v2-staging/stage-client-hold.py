"""Refs #512/#456: separate browser HOLD successor of exact correction batch."""
import hashlib, pathlib, shutil, subprocess, sys, tempfile

def sha(data): return hashlib.sha256(data).hexdigest()
def replace(s,a,b):
    if s.count(a)!=1: raise ValueError('unexpected anchor: '+a)
    return s.replace(a,b)
def pinned(path,digest):
    data=path.read_bytes()
    if sha(data)!=digest: raise ValueError('source mismatch: '+str(path))
    return data.decode()
def stage(src,dst):
    src,dst=map(pathlib.Path,(src,dst))
    d=src/'cumulative-v2-staging'
    launcher=pinned(d/'launch-v2.cjs','f8ecb3888287ca0e7fe1afe7900a4a1ccdb8006474f2e8683b4f88defc946c29')
    dialogue=pinned(d/'dialogue-072-revision-fence.cjs','a9c061f32acc3a5b59c6ad640240881458adc61d3a02a04f75043c0d8abc376c')
    generator=pinned(d/'integration-revision-fence.cjs','fb76b5329ed875593d3d1443a1b6ffc93d061668f9727b24ce44b37160628cbe')
    if (d/'Runs-v2').exists() or dst.exists(): raise ValueError('require clean source and new destination')
    warning='Persistence outcome uncertain. Session held; preserve files and lock. Do not retry.'
    notice='<p id="heldNotice" role="alert" hidden></p>'
    dialogue=replace(dialogue,'<p id="advice"></p>',notice+'<p id="advice"></p>')
    dialogue=replace(dialogue,'let current,busy=false,audioSelection=0;',f"let current,busy=false,audioSelection=0,held=false,clip=null;const HOLD={warning!r};")
    dialogue=replace(dialogue,'function render(v){current=v;',"function clearAudio(){audioSelection++;const a=$('player');a.pause();a.removeAttribute('src');a.load();if(clip){URL.revokeObjectURL(clip);clip=null;}const c=$('wave');c.getContext('2d').clearRect(0,0,c.width,c.height);c.dataset.samples='0';}function latch(){held=true;current=null;clearAudio();$('heldNotice').hidden=false;$('heldNotice').textContent=HOLD+' Displayed data are a cached pre-HOLD view, not a complete session export.';$('status').textContent=HOLD;for(const e of document.querySelectorAll('button,input,select'))e.disabled=true;}function render(v){if(held)return;clearAudio();current=v;")
    dialogue=replace(dialogue,'async function call(a){if(busy)return;', 'async function call(a){if(held||busy)return;')
    dialogue=replace(dialogue,'const v=await res.json();if(!res.ok)', 'if(res.status===503){latch();return}const v=await res.json();if(held)return;if(!res.ok)')
    dialogue=replace(dialogue,"catch(e){$('status').textContent=e.message}finally", "catch(e){if(!held)$('status').textContent=e.message}finally")
    dialogue=replace(dialogue,"$('listen').onclick=async()=>{const selection=", "$('record').onchange=clearAudio;$('sound').onchange=clearAudio;$('listen').onclick=async()=>{if(held)return;const selection=")
    dialogue=replace(dialogue,'const response=await fetch(url);if(!response.ok)', 'const response=await fetch(url);if(response.status===503){latch();return}if(!response.ok)')
    dialogue=replace(dialogue,'if(selection!==audioSelection)return;', 'if(held||selection!==audioSelection)return;')
    dialogue=replace(dialogue,'if(selection===audioSelection)', 'if(!held&&selection===audioSelection)')
    dialogue=replace(dialogue,"$('export').onclick=()=>{if(!current)return;", "$('export').onclick=()=>{if(held||!current)return;")
    dialogue=replace(dialogue,"const selection=++audioSelection,t=current?.trace", "clearAudio();const selection=audioSelection,t=current?.trace")
    dialogue=replace(dialogue,"$('player').src=url;", "clip=URL.createObjectURL(new Blob([bytes],{type:'audio/wav'}));$('player').src=clip;")
    dialogue=replace(dialogue,"media-src 'self';", "media-src 'self' blob:;")
    # Integration already serializes commands/audio; make the HOLD terminal and visible.
    patches=[
        ('<div id="error" role="alert"></div>', '<div id="error" role="alert"></div>'+notice),
        ('revision=null;const revisions=', f"revision=null,held=false;const HOLD={warning!r};const revisions="),
        ('async function request(url,body){', "function latch(){held=true;revision=null;current=null;clearReplay();proposal=null;confirmation=null;$('heldNotice').hidden=false;$('heldNotice').textContent=HOLD+' Displayed data are a cached pre-HOLD view, not a complete session export.';$('status').textContent='Session HOLD';$('error').textContent=HOLD;for(const e of document.querySelectorAll('button,input,select'))e.disabled=true;}async function request(url,body){if(held)throw Error(HOLD);"),
        ("if(!r.ok){const e=await r.json();if(r.status===503){revision=null;clearReplay();}", "if(r.status===503){latch();throw Error(HOLD);}if(!r.ok){const e=await r.json();"),
        ('function render(s){revision=null;', 'function render(s){if(held)return;revision=null;'),
        ('async function run(fn){if(busy)return;', 'async function run(fn){if(held||busy)return;'),
        ("await fn();$('status').textContent='Ready';}catch(e){$('error').textContent=e.message;$('status').textContent='Command refused';}", "await fn();if(!held)$('status').textContent='Ready';}catch(e){if(!held){$('error').textContent=e.message;$('status').textContent='Command refused';}}"),
        ('function scenarioView(s){', 'function scenarioView(s){if(held)return;'),
        ("$('export').onclick=()=>{const u=", "$('export').onclick=()=>{if(held||!current)return;const u="),
    ]
    import json
    generator += '\nconst priorStage=module.exports.stage;\nmodule.exports.stage=function(dir){const r=priorStage(dir),file=p.join(dir,"live-v78-revision-fence.html");let html=fs.readFileSync(file,"utf8");for(const [a,b] of '+json.dumps(patches)+')html=replace(html,a,b);fs.writeFileSync(file,html);return {...r,html:sha(html)};};\n'
    with tempfile.TemporaryDirectory() as temp:
        t=pathlib.Path(temp)
        shutil.copytree(src/'cumulative-v1/source/integration',t/'source')
        q=t/'source'; (q/'integration-revision-fence.cjs').write_bytes(generator.encode())
        subprocess.run(['node','-e',"require('./build-live-v78.cjs').build();require('./integration-revision-fence.cjs').stage(process.cwd())"],cwd=q,check=True)
        html=(q/'live-v78-revision-fence.html').read_bytes()
        if sha((q/'live-v78-revision-fence.cjs').read_bytes())!='f07ca0d3150ddeb3a606f7b006e01a73494d49f83137f33a3e6d4d4754689b61': raise ValueError('server changed')
    for old,new in [('fb76b5329ed875593d3d1443a1b6ffc93d061668f9727b24ce44b37160628cbe',sha(generator.encode())),('a9c061f32acc3a5b59c6ad640240881458adc61d3a02a04f75043c0d8abc376c',sha(dialogue.encode())),('8772e3b7496d12c73d26d0fdf1a18559879ddd2cd8a801cd9b4506be1382449d',sha(html))]: launcher=replace(launcher,old,new)
    shutil.copytree(src,dst)
    out=dst/'cumulative-v2-staging'
    for n,data in [('launch-v2.cjs',launcher),('dialogue-072-revision-fence.cjs',dialogue),('integration-revision-fence.cjs',generator)]: (out/n).write_bytes(data.encode())
    return {'launcher':sha(launcher.encode()),'dialogue':sha(dialogue.encode()),'generator':sha(generator.encode()),'integration_html':sha(html)}
if __name__=='__main__': print(stage(*sys.argv[1:]))
