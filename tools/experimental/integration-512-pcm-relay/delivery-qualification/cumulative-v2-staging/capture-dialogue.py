"""Native HTTP capture of the ten-action Situated Interaction guide."""
import hashlib,json,pathlib,re,shutil,subprocess,sys,tempfile,urllib.request,zipfile
P=pathlib.Path

def capture(runtime,witness,dest):
    with zipfile.ZipFile(witness) as z:
        expected=json.loads(z.read('qualification/browser-interaction-export.json'))
    with tempfile.TemporaryDirectory() as tmp:
        work=P(tmp)/'runtime';shutil.copytree(runtime,work)
        proc=subprocess.Popen(['node',str(work/'cumulative-v2-staging/launch-v2.cjs'),'interaction','--new'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        try:
            for line in proc.stdout:
                if line.startswith('Session: '): root=P(line.strip()[9:])
                if line.startswith('http://127.0.0.1:'):url=line.strip().rstrip('/');break
            else:raise RuntimeError('launch failed')
            token=re.search(r'const T="([0-9a-f]{48})"',urllib.request.urlopen(url,timeout=10).read().decode())[1]
            dest.mkdir(parents=True); (dest/'session').mkdir(); rev=0
            def req(path,action=None):
                h={'X-Desk':token,'X-Desk-Revision':str(rev),'Content-Type':'application/json','Origin':url}
                with urllib.request.urlopen(urllib.request.Request(url+path,data=json.dumps(action).encode() if action is not None else None,headers=h),timeout=20) as r:return r.read()
            state=json.loads(req('/state'));assert state['trace']==[]
            for t in expected['trace']:
                state=json.loads(req('/action',t['action']));rev+=1;assert state['trace'][-1]==t
            assert json.loads(req('/state'))==state==expected
            for t in state['trace']:
                for name,w in t['wavs'].items():
                    b=req(f'/audio/{t["n"]}/{name}');assert hashlib.sha256(b).hexdigest()==w['sha256']
                    (dest/'session'/f'{t["n"]:02d}-{name}.wav').write_bytes(b)
            (dest/'export.json').write_text(json.dumps(state,indent=2),encoding='utf-8')
        finally:
            if proc.poll() is None:proc.stdin.write('stop\n');proc.stdin.flush();proc.communicate(timeout=20)
            assert proc.returncode==0
        assert not P(str(root)+'.dialogue072.lock').exists()

if __name__=='__main__':
    if not __debug__:raise SystemExit('assertions required')
    capture(*(P(x) for x in sys.argv[1:]))
