'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const {prepare,receiver,session,runPlan,write}=require('./guided-scheduler.cjs');
const out=process.argv[2], dest=path.join(out,'staged');fs.mkdirSync(out);const pins=prepare('pinned',dest);
const baseline=require(path.resolve(dest,'scheduler-derived.cjs'));
for(const [name,mode,policy] of [['revision','fine','data-first'],['revision','fine','ack-first'],['burst-both','fine','reserve'],['forged','base','ack-first']]){
 const rx=receiver(dest,mode),a=baseline.simulate(name,policy,rx.push);rx.finish();const b=runPlan(dest,name,mode,Array(10).fill(policy));assert.deepEqual(a.trace,b.trace);assert.deepEqual(a.metrics,b.metrics);assert.deepEqual(a.pcm,b.pcm);assert.equal(b.metrics.invalid,name==='forged'?1:0);console.log('constant parity',name,mode,policy,b.metrics.genuineCurrentConfirmed,b.metrics.staleAtAck);
}
const mixed=['data-first','ack-first','ack-first','data-first','ack-first','ack-first','data-first','ack-first','ack-first','reserve'];
const s=session(dest,'revision','fine');const before=s.view();assert.throws(()=>s.step('bad'));assert.deepEqual(before,s.view());before.data.length=0;assert.notDeepEqual(before,s.view());assert.throws(()=>s.result());
const result=runPlan(dest,'revision','fine',mixed);assert.equal(result.views.length,10);assert(result.trace.every((t,i)=>t.hits.every(e=>e.at<=(i+1)*33600)));assert(result.trace.every(t=>t.returnQueue.length<=4));write(out,result,pins);fs.writeFileSync(path.join(out,'plan.json'),JSON.stringify(mixed)+'\n');console.log('mixed revision',JSON.stringify(result.metrics));console.log('PASS');
