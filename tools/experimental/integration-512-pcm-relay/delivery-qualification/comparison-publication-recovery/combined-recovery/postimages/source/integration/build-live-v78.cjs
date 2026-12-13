'use strict';
// Refs #512. Repeatable owner-operated scenarios, no automatic acoustic dispatch.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const A=require('./airtime-v74.cjs'),P=require('./session-playground-v72.cjs');
const presets={arbitration:{budget:2*A.DATA,offers:[['ordered',1,'open',1,0],['ordered',2,'stopped',1,1],['event',1,'fault',2,0]],jobs:[['1:0',0,'clean'],['1:1',1,'clean'],['2:0',3,'clean']]},repair:{budget:3*A.DATA+3*A.QUERY,offers:[['ordered',1,'open',1,0],['ordered',2,'stopped',1,1],['event',1,'fault',2,0],['event',2,'overload',2,1]],jobs:[['1:0',0,'erase'],['1:1',1,'clean']]}};
function preset(dir,name,policy){
 if(!Object.hasOwn(presets,name)||!['fifo','priority','dependency'].includes(policy)||(name==='repair'&&policy!=='dependency'))throw Error('preset/policy');
 // No acoustic dispatch occurs during preset setup. Keep incomplete setup
 // private, so an ordinary synchronous failure permits a same-session retry.
 // The live HTTP entry point holds its existing single-writer lock.
 dir=path.resolve(dir);
 const fresh=()=>{try{fs.lstatSync(dir);}catch(e){if(e.code==='ENOENT')return;throw e;}throw Error('preset requires a fresh session directory');};
 fresh();
 const p=presets[name],stage=fs.mkdtempSync(path.join(path.dirname(dir),'.mhac-preset-'));
 const work=path.join(stage,'session');
 let published=false;
 try{
  A.init(work,policy,p.budget,'typed');
  for(const [type,seq,value,source,generation] of p.offers)P.cli(['register',work,type,String(seq),value,String(source),String(generation)]);
  for(const [id,priority,forward] of p.jobs)A.enqueue(work,id,'data',priority,[[forward,'clean']]);
  const scheduler=A.load(work),endpoints=P.cli(['show',work]);
  if(scheduler.policy!==policy||scheduler.budget!==p.budget||scheduler.spent!==0||scheduler.pending!==null||scheduler.jobs.length!==p.jobs.length||endpoints.requester.offers.length!==p.offers.length)throw Error('Incomplete preset setup');
  fresh();fs.renameSync(work,dir);published=true;
 }finally{
  // Do not report a failed setup after the complete session has been published.
  try{fs.rmSync(stage,{recursive:true,force:true});}catch(e){if(!published)throw e;}
 }
 return {decision:'preset-ready',name,policy,budget:p.budget,queued:p.jobs.length,warning:'No transmission performed. If setup was interrupted, inspect the existing session; never reload over it.'};
}
function source(name,sha){const b=fs.readFileSync(path.join(__dirname,name));if(crypto.createHash('sha1').update(`blob ${b.length}\0`).update(b).digest('hex')!==sha)throw Error('unexpected parent '+name);return b.toString('utf8');}
function replace(s,a,b){if(s.split(a).length!==2)throw Error('unexpected anchor '+a);return s.replace(a,()=>b);}
function build(){require('./build-live-v77.cjs');let server=source('live-v77.cjs','1768292be84f1512a5bb0776bb04e1b854fe281a');
 server=replace(server,"'live-v77.html'","'live-v78.html'");server=replace(server,"case 'init':","case 'preset':return require('./build-live-v78.cjs').preset(dir,b.name,b.policy);case 'init':");server=replace(server,"'live-session77'","'live-session78'");
 let html=source('live-v77.html','8814a29f5f16acb09152e6bf1952cc13e221ce0e');html=replace(html,'<small>v77</small>','<small>v78</small>');
 html=replace(html,'<section id="setup">',`<section id="scenario"><h2>Scenario desk</h2><p>Choose a repeatable experiment. Loading registers and queues offers only; you decide when to dispatch.</p><label>Scenario<select id="preset"><option value="arbitration">Two slots: competing priorities</option><option value="repair">Repair or confirm: finite budget</option></select></label><label>Arbitration<select id="presetPolicy"><option>dependency</option><option>fifo</option><option>priority</option></select></label><button id="presetStart">Load fresh scenario</button><label>Communication objective<select id="goal"><option value="knowledge">Obtain new evidence</option><option value="effects">Send more independent events</option></select></label><p id="guide"></p><p id="knowledge"></p><p id="evaluation"></p></section><section id="setup">`);
 html=replace(html,'function render(s){clearConfirmation();','function render(s){scenarioView(s);clearConfirmation();');
 html=replace(html,'function act(body){',`function scenarioView(s){$('presetStart').disabled=s.initialized;$('presetPolicy').disabled=v('preset')==='repair'||s.initialized;$('preset').disabled=s.initialized;const g=$('guide');if(!s.initialized){g.textContent=v('preset')==='repair'?'46.248 s; erased OPEN, clean STOPPED, then historical repair and a choice of confirmation or two independent events.':'9.680 s; dispatch twice and compare ordered effects and FAULT across policies in separate sessions.';$('knowledge').textContent='';$('evaluation').textContent='';return;}const a=s.scheduler,r=s.endpoints.requester,w=s.endpoints.reporter.semantic.world;const e=r.offers.find(o=>o.p.source===1&&o.g===1)?.evidence;const pending=r.delivery.length;const queued=a.jobs.filter(j=>j.status==='queued').length;$('knowledge').textContent='Requester evidence for 1:1: '+(e?e.kind+' / '+e.status+' / challenge '+e.challenge:'none')+'; pending deliveries '+pending+'. Dispatch is not confirmation.';$('evaluation').textContent='Evaluator only: '+w.tape.length+' ordered effects; '+w.events.length+' independent events.';const repair=a.budget===739968&&r.offers.length===4&&a.policy==='dependency';if(pending)g.textContent='Inspect and acknowledge the pending authenticated delivery before further enquiries.';else if(a.pending)g.textContent='Recover the interrupted reservation; outcome remains uncertain.';else if(queued)g.textContent='Queued operations: '+queued+'. Dispatch next when ready; an exhausted budget may leave jobs queued.';else if(!repair)g.textContent='Compare evaluator effects and requester evidence. Reopen with a different directory for another preset.';else if(!e)g.textContent='Select offer 1:1, queue a clean QUERY and dispatch. Inspect the BUFFERED report.';else if(e.status==='buffered'&&a.jobs.filter(j=>j.id==='1:0'&&j.action==='data').length===1)g.textContent='Select 1:1 and preview the reviewed repair. Enqueue, dispatch and acknowledge any delivery; repeat to propose prerequisite replay.';else if(e.status==='buffered'&&v('goal')==='knowledge')g.textContent='Select 1:1 and preview confirmation; review and enqueue the QUERY if available.';else if(e.status==='buffered')g.textContent='Queue clean DATA for 2:0 and 2:1 if not already dispatched; compare new effects against unchanged historical evidence.';else g.textContent='Inspect the recovered report, remaining budget and evaluation. Export state for comparison.';}
$('preset').onchange=()=>scenarioView(current||{initialized:false});$('goal').onchange=()=>scenarioView(current||{initialized:false});$('presetStart').onclick=()=>act({op:'preset',name:v('preset'),policy:v('preset')==='repair'?'dependency':v('presetPolicy')});function act(body){`);
 ({server,html}=require('./live-replay-v78.cjs').correct(server,html));
 for(const [name,content] of [['live-v78.cjs',server],['live-v78.html',html]]){const dest=path.join(__dirname,name);if(fs.existsSync(dest)){if(fs.readFileSync(dest,'utf8')!==content)throw Error('refuse overwrite '+name);}else fs.writeFileSync(dest,content,{flag:'wx'});}
}
module.exports={preset,build};if(require.main===module)build();
