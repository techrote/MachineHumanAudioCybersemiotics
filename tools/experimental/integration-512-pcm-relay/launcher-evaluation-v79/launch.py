"""HOLD preview only. Starts a fresh isolated local synthetic session."""
import argparse, hashlib, json, os, platform, queue, re, shutil, subprocess, sys, tempfile, threading, time, urllib.request, webbrowser
from pathlib import Path
ROOT=Path(__file__).resolve().parent
PIN_DIGEST='76157ca1a9543a9ef7857ed5ed13bf6b3e6a82544fce0dffae44108c4e9d3301'
def blob(b): return hashlib.sha1(f'blob {len(b)}\0'.encode()+b).hexdigest()
def verify_sources():
    raw=(ROOT/'Evidence/preview-pins.json').read_bytes()
    if hashlib.sha256(raw).hexdigest()!=PIN_DIGEST: raise ValueError('pin manifest changed')
    pins=json.loads(raw)
    if len(pins)!=62: raise ValueError('pin count')
    for name,h in pins.items():
        if blob((ROOT/name).read_bytes())!=h: raise ValueError('source mismatch: '+name)
    return pins
def run(kind,smoke=False,no_browser=False):
    pins=verify_sources()
    if subprocess.check_output(['node','--version'],text=True).strip()!='v22.16.0': raise ValueError('requires Node.js 22.16.0 (exact tested version)')
    folder='Integration preview' if kind=='integration' else 'Interaction 072'
    runs=ROOT/'Runs';runs.mkdir(exist_ok=True)
    run_dir=Path(tempfile.mkdtemp(prefix=kind+'-',dir=runs));stage=run_dir/'source';stage.mkdir()
    for p in pins:
        if p.startswith(folder+'/'): shutil.copyfile(ROOT/p,stage/Path(p).name)
    print('Fresh isolated session:',run_dir,flush=True)
    if kind=='integration': subprocess.run(['node','build-live-v78.cjs'],cwd=stage,check=True,timeout=120)
    entry='live-v78.cjs' if kind=='integration' else 'dialogue-072.cjs'
    p=subprocess.Popen(['node',entry,str(run_dir/'session'),'0'],cwd=stage,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace')
    print('Node server PID:',p.pid,flush=True)
    q=queue.Queue()
    def drain():
        for line in p.stdout:
            print(line.rstrip(),flush=True);q.put(line)
    threading.Thread(target=drain,daemon=True).start()
    try:
        url=None;deadline=time.monotonic()+20
        while time.monotonic()<deadline:
            if p.poll() is not None: raise RuntimeError('server exited before readiness')
            try: line=q.get(timeout=.2)
            except queue.Empty: continue
            m=re.fullmatch(r'http://127\.0\.0\.1:\d+/\s*',line)
            if m: url=line.strip();break
        if not url: raise RuntimeError('server did not report loopback URL')
        with urllib.request.urlopen(url,timeout=5) as resp:
            if resp.status!=200 or not resp.headers.get('Content-Security-Policy'): raise ValueError('readiness HTTP/CSP')
            html=resp.read().decode()
        if smoke:
            token=re.search(r"const token='([0-9a-f]{48})'",html) if kind=='integration' else re.search(r'const T="([0-9a-f]{48})"',html)
            if not token: raise ValueError('session token missing')
            headers={('X-MHAC-Token' if kind=='integration' else 'X-Desk'):token.group(1),'Content-Type':'application/json','Origin':url.rstrip('/')}
            def call(path,body=None):
                with urllib.request.urlopen(urllib.request.Request(url+path,headers=headers,data=json.dumps(body).encode() if body else None),timeout=60) as r:return json.load(r)
            before=call('state')
            if kind=='integration':
                if before.get('initialized') is not False: raise ValueError('expected fresh state')
                after=call('action',{'op':'preset','name':'repair','policy':'dependency'});call('action',{'op':'step'});state=call('state')
                if not state.get('initialized') or not state['recordings']: raise ValueError('no integration recordings')
                rec=state['recordings'][0];audio_path='audio/0';expected=rec['sha256']
            else:
                if before['trace']: raise ValueError('expected fresh trace')
                state=call('action',{'type':'send','op':'observe','id':23,'seq':1,'prev':0,'loss':'clean'})
                if len(state['trace'])!=1: raise ValueError('no interaction trace')
                rec=state['trace'][0]['wavs']['tx'];audio_path='audio/1/tx';expected=rec['sha256']
            with urllib.request.urlopen(urllib.request.Request(url+audio_path,headers=headers),timeout=10) as r: wav=r.read()
            if wav[:4]!=b'RIFF' or hashlib.sha256(wav).hexdigest()!=expected: raise ValueError('WAV mismatch')
            result={'kind':kind,'platform':platform.platform(),'node':'v22.16.0','http_launch':'PASS','fresh_session':'PASS','action':'PASS','audio_bytes':len(wav),'audio_sha256':expected,'browser':'NOT RUN','physical_audio':'HOLD'}
            (run_dir/'smoke.json').write_text(json.dumps(result,indent=2)+'\n'); print(json.dumps(result),flush=True)
        else:
            print('Open this address in your ordinary browser:',url,flush=True)
            if not no_browser:
                try:
                    if not webbrowser.open(url): print('Automatic browser open unavailable; use the printed URL.',flush=True)
                except Exception as e: print('Automatic browser open unavailable:',e,flush=True)
            print('Keep this terminal open. Ctrl+C stops the server. Session files remain in Runs.',flush=True)
            rc=p.wait()
            raise RuntimeError(f'Server exited unexpectedly (status {rc}); session files retained in {run_dir}')
    except KeyboardInterrupt: pass
    finally:
        if p.poll() is None:
            p.terminate()
            try:p.wait(timeout=5)
            except subprocess.TimeoutExpired:p.kill();p.wait()

def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('kind',choices=['integration','interaction']);ap.add_argument('--smoke',action='store_true');ap.add_argument('--no-browser',action='store_true',help='Print the URL without opening the default browser');a=ap.parse_args();run(a.kind,a.smoke,a.no_browser)
if __name__=='__main__':
    # Pipe output is a machine-readable UTF-8 readiness protocol, including paths.
    # Windows redirected streams can otherwise use a legacy code page.
    for stream in (sys.stdout,sys.stderr):
        stream.reconfigure(encoding='utf-8',errors='backslashreplace')
    main()
