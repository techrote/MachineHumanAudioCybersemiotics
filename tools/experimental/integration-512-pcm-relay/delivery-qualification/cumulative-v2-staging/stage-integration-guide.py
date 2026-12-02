"""Refs #512: optional sender-local, fixed repair/confirmation walkthrough.
No changes to persistence, wire protocol, server or immutable v1 inputs.
"""
import hashlib, json, pathlib, shutil, subprocess, sys, tempfile
P=pathlib.Path
sha=lambda b:hashlib.sha256(b).hexdigest()
LAUNCH='91a21485d332f27fac7e28df1687a62692cab19b9540ca37b7482975ba68e08d'
GEN='f169d758d962bea1a6694c3b6508beef15f2c72e5054d78646eecc45b9e1c4ab'
HTML='06ae2ae2f66216412990615233f7f7f786c8a1b8117f8e3487ef58bd0409afb2'
SERVER='f07ca0d3150ddeb3a606f7b006e01a73494d49f83137f33a3e6d4d4754689b61'
PANEL='''<section><h2>Guided repair and confirmation</h2><p>Optional fixed 46.248-second synthetic experiment. Every command is deliberate. Preview, enqueue and acoustic dispatch are separate. Choose manual controls below to explore other strategies.</p><p id="repairGuideStatus" role="status"></p><p id="repairGuideExplain"></p><pre id="repairGuideCommand"></pre><button id="repairGuideNext" disabled>Run displayed step</button><button id="repairGuideRefresh">Refresh session (read only)</button></section>'''
JS=r'''let guideCommand=null,guideReview=null;
const guideJobs=[['1:0','data',0,'erase'],['1:1','data',1,'clean'],['1:1','query',0,'clean'],['1:0','query',1,'clean'],['1:0','data',1,'clean'],['1:1','query',1,'clean']];
const guideRows=[
 [2,0,0,0,'step','Send OPEN into an erased forward channel. The sender cannot infer receipt from dispatch.'],
 [2,1,77440,0,'step','Send dependent STOPPED on a clean channel. A successful transmission does not establish execution.'],
 [2,2,154880,0,'query','Queue a clean historical enquiry about STOPPED. No acoustic samples are charged until dispatch.'],
 [3,2,154880,0,'step','Dispatch the enquiry; inspect the requester report of BUFFERED.'],
 [3,3,324096,1,'ack','Acknowledge the authenticated report locally; this does not change the remote effect.'],
 [3,3,324096,0,'repair','Inspect the prerequisite with a reviewed QUERY proposal.'],
 [4,3,324096,0,'step','Dispatch the prerequisite enquiry; inspect the exact-record absence report.'],
 [4,4,493312,1,'ack','Acknowledge the absence report locally. Absence of a retained record is not proof of universal non-execution.'],
 [4,4,493312,0,'repair','Preview bounded prerequisite replay, based on sender-local evidence.'],
 [5,4,493312,0,'step','Dispatch the reviewed OPEN replay. STOPPED evidence is still historical.'],
 [5,5,570752,0,'confirm','Choose fresh confirmation. The remaining 10.576 s can fund this QUERY or two DATA slots; the latter cannot establish fresh authenticated knowledge.'],
 [6,5,570752,0,'step','Dispatch the fresh historical enquiry; compare BUFFERED with APPLIED.'],
 [6,6,739968,1,'ack','Acknowledge the fresh authenticated report locally.'],
 [6,6,739968,0,'done','Complete: the requester has a fresh APPLIED report and the acoustic budget is exhausted. Export state and inspect the recordings.']];
function clearRepairGuide(){guideCommand=null;$('repairGuideNext').disabled=true;$('repairGuideCommand').textContent='';}
function repairGuide(s){clearRepairGuide();if(held)return;const status=$('repairGuideStatus'),explain=$('repairGuideExplain');
 function set(cmd,why){guideCommand=cmd;explain.textContent=why;$('repairGuideCommand').textContent=JSON.stringify(cmd,null,2);$('repairGuideNext').disabled=false;}
 if(!s.initialized){status.textContent='Fresh session';set({op:'preset',name:'repair',policy:'dependency'},'Load the finite-budget preset. This queues two offers without transmitting.');return;}
 const a=s.scheduler,r=s.endpoints.requester,offers=r.offers;
 const evidence=(i)=>offers[i]?.evidence;
 const expectedOffers=[[1,0,1,'verify','open'],[1,1,2,'verify','stopped'],[2,0,1,'pump-reports','fault'],[2,1,2,'pump-reports','overload']];
 const exactOffers=offers.length===4&&offers.every((o,i)=>JSON.stringify([o.p.source,o.g,o.p.seq,o.p.tree[0],o.p.tree[1][0]])===JSON.stringify(expectedOffers[i]));
 const done=a.jobs.filter(j=>j.status!=='queued').length;
 const row=a.pending===null&&a.policy==='dependency'&&a.budget===739968&&exactOffers&&guideRows.find(([count,completed,spent,deliveries])=>count===a.jobs.length&&completed===done&&spent===a.spent&&deliveries===r.delivery.length&&a.jobs.every((j,i)=>{const g=guideJobs[i];return g&&j.n===i+1&&j.id===g[0]&&j.action===g[1]&&j.priority===g[2]&&JSON.stringify(j.plan)===JSON.stringify([[g[3],'clean']])&&j.status===(i>=done?'queued':g[1]==='data'?'data-sent-unconfirmed':'evidence-consumed');}));
 const matching=(e,kind,state,challenge)=>e?.kind===kind&&e.status===state&&e.challenge===challenge;
 const valid=row&&(done<3?evidence(1)===null:done<6?matching(evidence(1),'report','buffered',1):matching(evidence(1),'report','applied',3))&&(done<4?evidence(0)===null:matching(evidence(0),'absent','no-exact-retained-record',2));
 status.textContent='Charged '+(a.spent/16000).toFixed(3)+' / '+(a.budget/16000).toFixed(3)+' s';
 if(!valid){explain.textContent='Session differs from the fixed repair path, or has a pending reservation. Continue with manual controls; the guide will not dispatch.';return;}
 const op=row[4],why=row[5];if(op==='done'){explain.textContent=why;return;}
 if(op==='query'){set({op:'enqueue',id:'1:1',action:'query',priority:0,plan:[['clean','clean']]},why);return;}
 if(op==='ack'){set({op:'ack',token:r.delivery[0].token},why);return;}
 if(op==='step'){set({op:'step'},why);return;}
 const reason=op==='confirm'?'refresh-dependent-after-replay-dispatch':done===3?'inspect-prerequisite':'bounded-replay-after-absence';
 const action=done===4?'data':'query',target=op==='confirm'?'1:1':'1:0';
 if(guideReview?.revision===revision&&guideReview?.op===op){const p=guideReview.result;if(p.decision==='proposal'&&p.reason===reason&&p.id==='1:1'&&p.target===target&&p.action===action){set({op:op+'-enqueue',id:'1:1',expected:p},'Review the actual server proposal below, then deliberately enqueue. This does not dispatch.');return;}explain.textContent='The returned proposal differs from the expected tutorial. Review it manually; no guided enqueue.';$('repairGuideCommand').textContent=JSON.stringify(p,null,2);return;}
 set({op:op+'-preview',id:'1:1'},why);
}
$('repairGuideNext').onclick=()=>{if(held||busy||!current||!revision||!guideCommand)return;const command=guideCommand;if(!command.op.endsWith('-preview'))return act(command);return run(async()=>{const x=await(await request('/action',command)).json();render(x.state);guideReview={revision,op:command.op.replace('-preview',''),result:x.result};repairGuide(current);$('lastResult').textContent=JSON.stringify(x.result,null,2);});};
$('repairGuideRefresh').onclick=()=>refresh();
'''

def once(s,a,b):
    if s.count(a)!=1:raise ValueError('unexpected anchor '+a)
    return s.replace(a,b)

def page(s):
    s=once(s,'<section id="scenario">',PANEL+'<section id="scenario">')
    s=once(s,'function clearReplay(){',JS+'function clearReplay(){')
    s=once(s,'held=true;revision=null;current=null;clearReplay();','held=true;revision=null;current=null;guideReview=null;clearRepairGuide();clearReplay();')
    s=once(s,'if(held)return;revision=null;clearReplay();scenarioView(s);','if(held)return;const oldCount=current?.recordings?.length||0,oldIndex=$(\'recording\').value;guideReview=null;revision=null;clearReplay();scenarioView(s);')
    s=once(s,'revision=revisions.get(s)||null;return;}','revision=revisions.get(s)||null;repairGuide(s);return;}')
    s=once(s,'${w.channel}`]));revision=revisions.get(s)||null;}','${w.channel}`]));if(s.recordings.length&&(!oldCount||Number(oldIndex)===oldCount-1))$(\'recording\').value=String(s.recordings.length-1);$(\'loadAudio\').disabled=!s.recordings.length;revision=revisions.get(s)||null;repairGuide(s);}')
    s=once(s,'busy=true;$(\'error\')','busy=true;$(\'repairGuideNext\').disabled=true;$(\'error\')')
    s=once(s,'finally{busy=false;}}','finally{busy=false;if(!held&&current)repairGuide(current);}}')
    return s

def stage(src,dst):
    src,dst=map(P,(src,dst));d=src/'cumulative-v2-staging'
    launcher=(d/'launch-v2.cjs').read_bytes();generator=(d/'integration-revision-fence.cjs').read_bytes()
    if sha(launcher)!=LAUNCH or sha(generator)!=GEN or (d/'Runs-v2').exists() or dst.exists():raise ValueError('require pinned clean predecessor and new destination')
    with tempfile.TemporaryDirectory() as t:
        scratch=P(t);shutil.copytree(src/'cumulative-v1/source/integration',scratch,dirs_exist_ok=True);(scratch/'integration-revision-fence.cjs').write_bytes(generator)
        subprocess.run(['node','-e',"require('./build-live-v78.cjs').build();require('./integration-revision-fence.cjs').stage('.')"],cwd=scratch,check=True,stdout=subprocess.DEVNULL)
        old=(scratch/'live-v78-revision-fence.html').read_bytes();assert sha(old)==HTML and sha((scratch/'live-v78-revision-fence.cjs').read_bytes())==SERVER
        new=page(old.decode()).encode()
        # Append a pinned scratch HTML replacement, preserving the server and v1 pins.
        extra='\nconst guidedStage=module.exports.stage;\nmodule.exports.stage=function(dir){const r=guidedStage(dir),file=p.join(dir,"live-v78-revision-fence.html");let html=fs.readFileSync(file,"utf8");if(sha(html)!=='+json.dumps(HTML)+')throw Error("guide predecessor mismatch");html='+json.dumps(new.decode())+';fs.writeFileSync(file,html);return {...r,html:sha(html)};};\n'
        g=generator+extra.encode();l=once(once(launcher.decode(),GEN,sha(g)),HTML,sha(new)).encode()
    shutil.copytree(src,dst);out=dst/'cumulative-v2-staging';(out/'integration-revision-fence.cjs').write_bytes(g);(out/'launch-v2.cjs').write_bytes(l)
    return {'launcher':sha(l),'generator':sha(g),'html':sha(new),'server':SERVER}
if __name__=='__main__':print(json.dumps(stage(*sys.argv[1:]),indent=2))
