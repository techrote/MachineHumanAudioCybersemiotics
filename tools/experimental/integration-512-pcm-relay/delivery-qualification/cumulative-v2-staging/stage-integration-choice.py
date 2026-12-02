"""Refs #512: optional finite-budget DATA alternative. Stages a new pinned UI only."""
import hashlib,json,pathlib,shutil,subprocess,sys,tempfile
P=pathlib.Path
sha=lambda b:hashlib.sha256(b).hexdigest()
LAUNCH='533e2db6640e860ac9a5de151fff6a2cb2a69539ef161da319c25622003f653d'
GEN='acbb72037e81ec505e47509b23fe2aba391091c5778f7f165d94adc5a630c574'
HTML='8c83e42e95d0100984e968127bff4eabd9ef79bf04e9ad01851850cd82f95f0a'
SERVER='f07ca0d3150ddeb3a606f7b006e01a73494d49f83137f33a3e6d4d4754689b61'
PANEL='''<label for="guideStrategy">Final budget strategy (choose before preview or enqueue)</label><select id="guideStrategy" disabled><option value="confirm">A: fresh confirmation</option><option value="data">B: two independent DATA offers</option></select><p id="guideComparison" role="status"></p><pre id="guideMetrics"></pre>'''
JS=r'''const originalRepairGuide=repairGuide;
repairGuide=function(s){
 originalRepairGuide(s);const choice=$('guideStrategy'),summary=$('guideComparison'),metrics=$('guideMetrics');choice.disabled=true;
 if(held||!s.initialized){summary.textContent='';metrics.textContent='';return;}
 const a=s.scheduler,r=s.endpoints.requester,reporter=s.endpoints.reporter;
 const e=r.offers[1]?.evidence;
 metrics.textContent=JSON.stringify({chargedSeconds:a.spent/16000,remainingSeconds:(a.budget-a.spent)/16000,requesterStoppedEvidence:e||null,evaluatorOnlyRemoteEffects:reporter.semantic.effects},null,2);
 const tail=a.jobs.slice(5),done=tail.filter(j=>j.status!=='queued').length;
 const branch=tail.length===0&&guideCommand?.op==='confirm-preview';
 if(branch)choice.disabled=busy||guideReview!==null;
 if(tail.length&&tail[0].id==='2:0')choice.value='data';
 if(tail.length&&tail[0].action==='query')choice.value='confirm';
 summary.textContent='Same ceiling: 46.248 s. A costs 10.576 s at the fork; B costs 9.680 s and leaves 0.896 s. Compare fresh requester knowledge separately from evaluator-only remote effects. Use separate fresh sessions and export each result.';
 if(choice.value!=='data'||(!branch&&!tail.length))return;
 const prefix=a.jobs.slice(0,5),matching=(x,k,v,c)=>x?.kind===k&&x.status===v&&x.challenge===c;
 const expectedOffers=[[1,0,1,'verify','open'],[1,1,2,'verify','stopped'],[2,0,1,'pump-reports','fault'],[2,1,2,'pump-reports','overload']];
 const exactOffers=r.offers.length===4&&r.offers.every((o,i)=>JSON.stringify([o.p.source,o.g,o.p.seq,o.p.tree[0],o.p.tree[1][0]])===JSON.stringify(expectedOffers[i]));
 const valid=a.pending===null&&a.policy==='dependency'&&a.budget===739968&&a.spent===570752+77440*done&&exactOffers&&r.delivery.length===0&&matching(e,'report','buffered',1)&&matching(r.offers[0].evidence,'absent','no-exact-retained-record',2)&&r.offers.slice(2).every(o=>o.evidence===null)&&prefix.length===5&&prefix.every((j,i)=>{const g=guideJobs[i];return j.n===i+1&&j.id===g[0]&&j.action===g[1]&&j.priority===g[2]&&JSON.stringify(j.plan)===JSON.stringify([[g[3],'clean']])&&j.status===(g[1]==='data'?'data-sent-unconfirmed':'evidence-consumed');})&&tail.length<=2&&tail.every((j,i)=>j.n===6+i&&j.id==='2:'+i&&j.action==='data'&&j.priority===1&&JSON.stringify(j.plan)==='[["clean","clean"]]'&&j.status===(i<done?'data-sent-unconfirmed':'queued'))&&tail.length-done<=1;
 clearRepairGuide();const explain=$('repairGuideExplain');
 if(!valid){explain.textContent='Session differs from the fixed DATA alternative. Continue manually.';return;}
 if(done===2){explain.textContent='Complete: both DATA slots sent without confirmation. STOPPED evidence remains historical BUFFERED. Inspect evaluator-only effects and export state.';return;}
 guideCommand=tail.length>done?{op:'step'}:{op:'enqueue',id:'2:'+done,action:'data',priority:1,plan:[['clean','clean']]};
 explain.textContent=tail.length>done?'Dispatch the queued independent DATA offer. Dispatch is not confirmation.':'Enqueue '+(done===0?'FAULT':'OVERLOAD')+' without spending acoustic samples yet.';
 $('repairGuideCommand').textContent=JSON.stringify(guideCommand,null,2);$('repairGuideNext').disabled=busy;
};
$('guideStrategy').onchange=()=>{if(!held&&!busy&&current&&!$('guideStrategy').disabled)repairGuide(current);};
'''
def once(s,a,b):
    if s.count(a)!=1:raise ValueError('unexpected anchor '+a)
    return s.replace(a,b)
def stage(src,dst):
    src,dst=map(P,(src,dst));d=src/'cumulative-v2-staging'
    launcher=(d/'launch-v2.cjs').read_bytes();generator=(d/'integration-revision-fence.cjs').read_bytes()
    if sha(launcher)!=LAUNCH or sha(generator)!=GEN or (d/'Runs-v2').exists() or dst.exists():raise ValueError('require pinned clean predecessor and new destination')
    with tempfile.TemporaryDirectory() as t:
        scratch=P(t);shutil.copytree(src/'cumulative-v1/source/integration',scratch,dirs_exist_ok=True);(scratch/'integration-revision-fence.cjs').write_bytes(generator)
        subprocess.run(['node','-e',"require('./build-live-v78.cjs').build();require('./integration-revision-fence.cjs').stage('.')"],cwd=scratch,check=True,stdout=subprocess.DEVNULL)
        old=(scratch/'live-v78-revision-fence.html').read_bytes();assert sha(old)==HTML and sha((scratch/'live-v78-revision-fence.cjs').read_bytes())==SERVER
        new=once(once(old.decode(),'<p id="repairGuideStatus"',PANEL+'<p id="repairGuideStatus"'),'function clearReplay(){',JS+'function clearReplay(){').encode()
        extra='\nconst choiceStage=module.exports.stage;\nmodule.exports.stage=function(dir){const r=choiceStage(dir),file=p.join(dir,"live-v78-revision-fence.html");let html=fs.readFileSync(file,"utf8");if(sha(html)!=='+json.dumps(HTML)+')throw Error("choice predecessor mismatch");html='+json.dumps(new.decode())+';fs.writeFileSync(file,html);return {...r,html:sha(html)};};\n'
        g=generator+extra.encode();l=once(once(launcher.decode(),GEN,sha(g)),HTML,sha(new)).encode()
    shutil.copytree(src,dst);out=dst/'cumulative-v2-staging';(out/'integration-revision-fence.cjs').write_bytes(g);(out/'launch-v2.cjs').write_bytes(l)
    return {'launcher':sha(l),'generator':sha(g),'html':sha(new),'server':SERVER}
if __name__=='__main__':print(json.dumps(stage(*sys.argv[1:]),indent=2))
