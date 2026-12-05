'use strict';
// Refs #456 #512 #873. Synthetic stepwise scheduling, not authenticated control.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const readline=require('node:readline/promises');
const choices=['data-first','ack-first','reserve'], slots=10, samples=33600;
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const blob=b=>crypto.createHash('sha1').update(`blob ${b.length}\0`).update(b).digest('hex');
function replace(s,a,b){assert.equal(s.split(a).length,2,'unique anchor');return s.replace(a,b);}
function prepare(root,dest){
  for(const [file,pin] of [['compare-scheduler.cjs','3228d3e5cfc5339628f30289ac53121c70b4b166'],['stage-stream.cjs','b98aa9b6bdf065ff855ad3c73757cbfbca925d78']])assert.equal(blob(fs.readFileSync(path.join(__dirname,file))),pin);
  const hash=require('./compare-scheduler.cjs').prepare(root,dest);
  const file=path.join(dest,'scheduler-derived.cjs');let s=fs.readFileSync(file,'utf8');assert.equal(sha(s),hash);
  s=replace(s,'function simulate(name,policy,slotReceiver=v2.acquire){\n  if(!policies.includes(policy))throw Error(\'policy\');','function* simulate(name,slotReceiver){\n  const decisions=[];');
  s=replace(s,"const ret=queue.filter(r=>r.ready<=slot);const preferReturn=policy==='ack-first'||(policy==='reserve'&&slot%3===2);",`const ret=queue.filter(r=>r.ready<=slot);
    const policy=yield {slot,current:Object.fromEntries(current),data:data.map(r=>({source:r.packet.source,version:r.packet.version,seq:r.packet.seq,attempts:r.attempts})),returns:ret.map(r=>({source:r.packet.source,version:r.packet.version,seq:r.packet.seq,expires:r.expires})),prior:trace.length?trace.at(-1).events:[]};
    if(!policies.includes(policy))throw Error('policy');decisions.push(policy);
    const preferReturn=policy==='ack-first'||(policy==='reserve'&&slot%3===2);`);
  s=replace(s,'return {name,policy,config:cfg,metrics,continuousMatch,samples:pcm.length,trace,continuous:scanned,pcm};','return {name,decisions,config:cfg,metrics,continuousMatch,samples:pcm.length,trace,continuous:scanned,pcm};');
  fs.writeFileSync(path.join(dest,'scheduler-guided.cjs'),s,{flag:'wx'});
  return {original:hash,derived:sha(s)};
}
function receiver(dest,mode){
  assert(['base','fine'].includes(mode));const {Stream}=require(path.resolve(dest,mode==='fine'?'stream-fine.cjs':'stream-v4.cjs'));
  let events=[],at=0;const stream=new Stream(e=>events.push(e));
  return {push(pcm){events=[];for(let i=0;i<pcm.length;i+=511)stream.push(pcm.subarray(i,i+511));at+=pcm.length;assert(events.every(e=>e.at<=at));return events;},finish(){events=[];stream.finish();assert(!events.some(e=>e.status==='ok'),'late valid evidence');},stats:stream.stats};
}
function session(dest,name,mode){
  const rx=receiver(dest,mode),g=require(path.resolve(dest,'scheduler-guided.cjs')).simulate(name,rx.push);let next=g.next(),count=0;
  return {view(){return next.done?null:structuredClone(next.value);},step(policy){if(next.done||!choices.includes(policy))throw Error('invalid or finished step');next=g.next(policy);count++;return this.view();},result(){assert(next.done&&count===slots);rx.finish();return {...next.value,stats:rx.stats};}};
}
function runPlan(dest,name,mode,plan){assert(Array.isArray(plan)&&plan.length===slots&&plan.every(p=>choices.includes(p)),'ten valid choices required');const s=session(dest,name,mode),views=[];for(const p of plan){views.push(s.view());s.step(p);}return {...s.result(),views};}
function write(out,result,pins){const {pcm,...rest}=result;assert.equal(pcm.length,slots*samples);const v1=require(path.resolve(out,'staged','relay.cjs')),wav=v1.wav(pcm);fs.writeFileSync(path.join(out,'session.wav'),wav,{flag:'wx'});fs.writeFileSync(path.join(out,'receipt.json'),JSON.stringify({...rest,pins,wavSha256:sha(wav)},null,2)+'\n',{flag:'wx'});}
async function main(){
  const [root,out,name,mode,planFile]=process.argv.slice(2);if(!root||!out||!name||!['base','fine'].includes(mode))throw Error('node guided-scheduler.cjs PINNED NEW_OUTPUT SCENARIO base|fine [PLAN.json]');
  const plan=planFile?JSON.parse(fs.readFileSync(planFile,'utf8')):null;if(planFile)assert(Array.isArray(plan)&&plan.length===slots&&plan.every(p=>choices.includes(p)));
  fs.mkdirSync(out);const dest=path.join(out,'staged'),pins=prepare(root,dest);let result;
  if(planFile)result=runPlan(dest,name,mode,plan);
  else {const s=session(dest,name,mode),views=[],rl=readline.createInterface({input:process.stdin,output:process.stdout});const input=rl[Symbol.asyncIterator]();try{while(s.view()){const view=s.view();console.log(JSON.stringify(view));console.log('Choose 1 data-first, 2 ack-first, 3 reserve, q quit:');const a=await input.next();if(a.done||a.value.trim()==='q'){console.log('Abandoned; no completed receipt.');return;}const p=choices[['1','2','3'].indexOf(a.value.trim())];if(!p){console.log('Invalid choice; no step executed.');continue;}views.push(view);s.step(p);}result={...s.result(),views};}finally{rl.close();}}
  write(out,result,pins);console.log(JSON.stringify(result.metrics));
}
module.exports={prepare,receiver,session,runPlan,write};
if(require.main===module)main().catch(e=>{console.error(e);process.exitCode=1;});
