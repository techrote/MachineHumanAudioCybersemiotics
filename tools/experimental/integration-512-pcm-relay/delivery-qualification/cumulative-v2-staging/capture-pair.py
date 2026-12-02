"""Native HTTP capture of two guided routes for offline replay."""
import hashlib,json,pathlib,re,shutil,subprocess,sys,tempfile,urllib.request,zipfile

P=pathlib.Path

def run(runtime,witness,strategy,dest):
    with tempfile.TemporaryDirectory() as tmp:
        work=P(tmp)/'runtime';shutil.copytree(runtime,work)
        proc=subprocess.Popen(['node',str(work/'cumulative-v2-staging/launch-v2.cjs'),'integration','--new'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
        try:
            for line in proc.stdout:
                if line.startswith('http://127.0.0.1:'):url=line.strip().rstrip('/');break
            else:raise RuntimeError('launch failed')
            html=urllib.request.urlopen(url,timeout=10).read().decode();token=re.search(r"const token='([0-9a-f]{48})'",html)[1];rev=None;rows=[];dest.mkdir(parents=True); (dest/"session").mkdir()
            def req(a=None):
                nonlocal rev
                h={'X-MHAC-Token':token,'Content-Type':'application/json','Origin':url}
                if rev:h['X-MHAC-Revision']=rev
                with urllib.request.urlopen(urllib.request.Request(url+('/action' if a else '/state'),data=json.dumps(a).encode() if a else None,headers=h),timeout=20) as r:
                    x=json.load(r);rev=r.headers['X-MHAC-Revision'];rows.append([a,x,rev]);return x
            req();req({'op':'preset','name':'repair','policy':'dependency'});req({'op':'step'});req({'op':'step'});req({'op':'enqueue','id':'1:1','action':'query','priority':0,'plan':[['clean','clean']]});req({'op':'step'})
            def ack():req({'op':'ack','token':rows[-1][1]['state']['endpoints']['requester']['delivery'][0]['token']})
            def prop(k):
                v=req({'op':k+'-preview','id':'1:1'})['result'];assert v['decision']=='proposal';req({'op':k+'-enqueue','id':'1:1','expected':v});req({'op':'step'})
            ack();prop('repair');ack();prop('repair')
            if strategy=='confirm':prop('confirm');ack()
            else:
                for id in ['2:0','2:1']:req({'op':'enqueue','id':id,'action':'data','priority':1,'plan':[['clean','clean']]});req({'op':'step'})
            final=rows[-1][1]['state'];assert final['scheduler']['spent']==(739968 if strategy=='confirm' else 725632)
            assert final['endpoints']['requester']['offers'][1]['evidence']['status']==('applied' if strategy=='confirm' else 'buffered')
            assert final['endpoints']['reporter']['semantic']['effects']==(['1:0','1:1'] if strategy=='confirm' else ['1:0','1:1','2:0','2:1'])
            assert all(o['evidence'] is None for o in final['endpoints']['requester']['offers'][2:])
            with zipfile.ZipFile(witness) as z:
                expected=json.loads(z.read('qualification/browser-integration-export.json'))
            def portable(s):
                s=json.loads(json.dumps(s))
                for w in s['recordings']:w['relative']=w['relative'].replace('\\','/')
                return s
            if strategy=='confirm':assert portable(final)==portable(expected)
            for i,w in enumerate(final['recordings']):
                with urllib.request.urlopen(urllib.request.Request(url+'/audio/'+str(i),headers={'X-MHAC-Token':token,'Origin':url}),timeout=20) as r:
                    data=r.read();assert hashlib.sha256(data).hexdigest()==w['sha256']; f=dest/'session'/w['relative'].replace('\\','/');f.parent.mkdir(exist_ok=True);f.write_bytes(data)
            (dest/'export.json').write_text(json.dumps(final,indent=2))
        finally:
            if proc.poll() is None:proc.stdin.write('stop\n');proc.stdin.flush();proc.communicate(timeout=20)
            assert proc.returncode==0

if __name__=="__main__":
    for strategy in ["confirm","data"]:run(P(sys.argv[1]),P(sys.argv[2]),strategy,P(sys.argv[3])/strategy)
