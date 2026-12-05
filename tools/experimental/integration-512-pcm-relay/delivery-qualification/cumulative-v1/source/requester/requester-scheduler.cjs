'use strict';
// Refs #456 #512 #873. Source-local synthetic observation, not a security boundary.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const readline=require('node:readline/promises');
const guided=require('./guided-scheduler.cjs');
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const blob=b=>crypto.createHash('sha1').update(`blob ${b.length}\0`).update(b).digest('hex');
const choices=['data-first','ack-first','reserve'];
function prepare(root,dest){
  assert.equal(blob(fs.readFileSync(path.join(__dirname,'guided-scheduler.cjs'))),'a7b8761526aa2634d92190d9228c20da6afdbc39');
  const pins=guided.prepare(root,dest),file=path.join(dest,'scheduler-guided.cjs');
  let s=fs.readFileSync(file,'utf8');assert.equal(sha(s),pins.derived);
  const old='function* simulate(name,slotReceiver){';assert.equal(s.split(old).length,2);
  s=s.replace(old,'function* simulate(name,slotReceiver,source){');
  const anchor='const policy=yield {slot,current:Object.fromEntries(current),data:data.map(r=>({source:r.packet.source,version:r.packet.version,seq:r.packet.seq,attempts:r.attempts})),returns:ret.map(r=>({source:r.packet.source,version:r.packet.version,seq:r.packet.seq,expires:r.expires})),prior:trace.length?trace.at(-1).events:[]};';
  assert.equal(s.split(anchor).length,2);
  const loop='for(let slot=0;slot<HORIZON;slot++){';assert.equal(s.split(loop).length,2);
  s=s.replace(loop,`function localView(slot){const own=[...records.values()].filter(r=>r.packet.source===source).map(r=>({packet:r.packet,attempts:r.attempts,current:r.packet.version===current.get(source),ready:slot<HORIZON&&!r.confirmed&&r.attempts<MAX_ATTEMPTS&&r.ready<=slot&&r.packet.version===current.get(source),status:r.confirmed?'matched-public-ack':r.attempts===0?'not-sent':'unconfirmed'}));
    const previous=trace.at(-1);
    const lastSend=previous?.origin==='data'&&previous.tx.source===source?previous.tx:null;
    const lastAcks=(previous?.events||[]).filter(e=>e.type==='ack-receipt'&&e.packet.source===source).map(e=>({packet:e.packet,matched:e.accepted,fresh:e.fresh}));
    return {slot,source,currentVersion:current.get(source)??null,own,lastSend,lastAcks};}
  ${loop}`);
  s=s.replace(anchor,'const policy=yield localView(slot);');
  const end='return {name,decisions,config:cfg,metrics,continuousMatch,samples:pcm.length,trace,continuous:scanned,pcm};';assert.equal(s.split(end).length,2);
  s=s.replace(end,'return {name,decisions,config:cfg,metrics,continuousMatch,samples:pcm.length,trace,continuous:scanned,pcm,finalLocal:localView(HORIZON)};');
  fs.writeFileSync(path.join(dest,'scheduler-requester.cjs'),s,{flag:'wx'});
  return {...pins,requester:sha(s)};
}
function suggest(view){return view.own.some(r=>r.ready)?'data-first':'ack-first';}
function session(dest,name,mode,source){
  assert([1,2].includes(source));const rx=guided.receiver(dest,mode),g=require(path.resolve(dest,'scheduler-requester.cjs')).simulate(name,rx.push,source);let next=g.next(),views=[],decisions=[];
  return {view(){return next.done?null:structuredClone(next.value);},step(policy){assert(!next.done&&choices.includes(policy),'invalid or finished step');views.push(this.view());decisions.push(policy);next=g.next(policy);return this.view();},finish(){assert(next.done&&views.length===10);rx.finish();const {finalLocal,...evaluation}=next.value;return {requester:{schema:'mhac-requester-observation-v1',source,views,decisions,final:structuredClone(finalLocal),scope:'public ACK matching, not authenticated delivery or action'},evaluator:{...evaluation,stats:rx.stats}};}};
}
function run(dest,name,mode,source,plan){const s=session(dest,name,mode,source);assert(plan==='local'||(Array.isArray(plan)&&plan.length===10&&plan.every(p=>choices.includes(p))));while(s.view())s.step(plan==='local'?suggest(s.view()):plan[s.view().slot]);return s.finish();}
function save(out,r,pins){const {pcm,...evaluation}=r.evaluator;const wav=require(path.resolve(out,'staged','relay.cjs')).wav(pcm);const digest=sha(wav);for(const [file,obj] of [['requester.json',{...r.requester,pins}],['evaluator.json',{...evaluation,pins,wavSha256:digest}]])fs.writeFileSync(path.join(out,file),JSON.stringify(obj,null,2)+'\n',{flag:'wx'});fs.writeFileSync(path.join(out,'session.wav'),wav,{flag:'wx'});}
async function main(){
  const [root,out,name,mode,rawSource,planFile]=process.argv.slice(2),source=Number(rawSource);assert(root&&out&&name&&['base','fine'].includes(mode)&&[1,2].includes(source),'node requester-scheduler.cjs PINNED NEW_OUTPUT SCENARIO base|fine 1|2 [local|PLAN.json]');
  const plan=planFile==='local'?'local':planFile?JSON.parse(fs.readFileSync(planFile,'utf8')):null;fs.mkdirSync(out);const dest=path.join(out,'staged'),pins=prepare(root,dest);let r;
  if(plan!==null)r=run(dest,name,mode,source,plan);else{const s=session(dest,name,mode,source),rl=readline.createInterface({input:process.stdin,output:process.stdout}),input=rl[Symbol.asyncIterator]();try{while(s.view()){const v=s.view();console.log(JSON.stringify(v));console.log('Coordinator choice: 1 data-first, 2 ACK-first, 3 reserve, a local suggestion, q quit. Matched public ACK is NOT proof of delivery.');const a=await input.next();if(a.done||a.value.trim()==='q')return;const p=a.value.trim()==='a'?suggest(v):choices[['1','2','3'].indexOf(a.value.trim())];if(p)s.step(p);else console.log('Invalid; unchanged.');}r=s.finish();}finally{rl.close();}}
  save(out,r,pins);console.log(JSON.stringify(r.requester.final));console.log('Completed. requester.json is local evidence; evaluator.json is simulator ground truth.');
}
module.exports={prepare,suggest,session,run,save};
if(require.main===module)main().catch(e=>{console.error(e);process.exitCode=1;});
