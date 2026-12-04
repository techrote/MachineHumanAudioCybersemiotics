'use strict';
// Refs #456 #512 #873. Capture only PCM actually passed to the pinned receiver.
const path=require('node:path'),assert=require('node:assert/strict');
const guided=require('./guided-scheduler.cjs');
const SLOT=33600,HORIZON=10,choices=['data-first','ack-first','reserve'];
function session(dest,name,mode,source){
  assert([1,2].includes(source));
  const rx=guided.receiver(dest,mode),audio=[],views=[],decisions=[];
  const wav=require(path.resolve(dest,'relay.cjs')).wav;
  const g=require(path.resolve(dest,'scheduler-requester.cjs')).simulate(name,pcm=>{
    assert(pcm instanceof Int16Array&&pcm.length===SLOT&&audio.length<HORIZON);
    const result=rx.push(pcm);audio.push(pcm.slice());return result;
  },source);
  let next=g.next();
  return {
    view:()=>next.done?null:structuredClone(next.value),
    step(policy){assert(!next.done&&choices.includes(policy),'invalid or finished step');views.push(this.view());decisions.push(policy);next=g.next(policy);return this.view();},
    slotCount:()=>audio.length,
    slotWav(i){return Number.isInteger(i)&&i>=0&&i<audio.length?wav(audio[i]):null;},
    finish(){assert(next.done&&views.length===HORIZON&&audio.length===HORIZON);rx.finish();const {finalLocal,...evaluation}=next.value;for(let i=0;i<HORIZON;i++)assert.deepEqual(audio[i],evaluation.pcm.subarray(i*SLOT,(i+1)*SLOT));return {requester:{schema:'mhac-requester-observation-v1',source,views,decisions,final:structuredClone(finalLocal),scope:'public ACK matching, not authenticated delivery or action'},evaluator:{...evaluation,stats:rx.stats}};}
  };
}
module.exports={session};
