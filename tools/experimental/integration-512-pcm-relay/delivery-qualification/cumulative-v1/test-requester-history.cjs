'use strict';
// Refs #512. Checkpoint v2 detects unrecomputed history edits; not authenticity.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),a=require('node:assert/strict'),crypto=require('node:crypto');
const root=path.resolve(process.argv[2]||__dirname),src=path.join(root,'source/requester'),resume=require(path.join(src,'resume-scheduler.cjs')),audition=require(path.join(src,'audition-session.cjs'));
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'mhac-history-')),rows=[],cfg={name:'burst-both',mode:'fine',source:2};
const digest=x=>crypto.createHash('sha256').update(JSON.stringify(x)).digest('hex'),hash=b=>crypto.createHash('sha256').update(b).digest('hex');
let serial=0;
function start(cp=null){const d=path.join(tmp,String(serial++)),pins=resume.prepare(path.join(src,'pinned'),d);return resume.start(d,pins,cfg,cp,audition.session);}
function prefix(s){return Array.from({length:s.slotCount()},(_,i)=>hash(s.slotWav(i)));}
function complete(s){while(s.view())s.step('reserve');return {pcm:prefix(s),result:s.finish()};}
try{
 const original=start();for(const x of ['reserve','ack-first','data-first'])original.step(x);const cp=original.snapshot();const altered=structuredClone(cp);altered.steps[0]='ack-first';
 const alternative=start();for(const x of altered.steps)alternative.step(x);const equivalent=alternative.snapshot();
 a.equal(cp.observationDigest,equivalent.observationDigest);a.deepEqual(prefix(original),prefix(alternative));rows.push('observational-equivalence reproduced');
 if(cp.schema==='mhac-requester-replay-v1'){
  const changed=start(altered);a.deepEqual(prefix(changed),prefix(original));a.notDeepEqual(complete(changed).result.requester.decisions,complete(original).result.requester.decisions);rows.push('v1 accepts unrecomputed edit (historical negative)');
 }else{
  a.equal(cp.schema,'mhac-requester-replay-v2');a.notEqual(cp.historyDigest,equivalent.historyDigest);a.throws(()=>start(altered),/history digest mismatch/);rows.push('unrecomputed equivalent edit refused');
  const good=start(cp);a.deepEqual(prefix(good),prefix(original));a.deepEqual(complete(good),complete(original));rows.push('unchanged checkpoint exact audio and export replay');
  const legacy={...cp,schema:'mhac-requester-replay-v1'};delete legacy.historyDigest;a.throws(()=>start(legacy),/unsupported checkpoint schema/);rows.push('v1 refused with explicit recovery direction');
  for(const [name,mutate] of [['observation',x=>x.observationDigest='0'.repeat(64)],['history',x=>x.historyDigest='0'.repeat(64)],['config',x=>x.config.mode='base'],['donor',x=>x.donor='0'.repeat(40)],['extra field',x=>x.extra=true],['pins',x=>x.pins={}],['invalid decision',x=>x.steps[0]='bad']]){const x=structuredClone(cp);mutate(x);a.throws(()=>start(x),undefined,name);rows.push(name+' edit refused');}
  const forged={...altered};delete forged.historyDigest;forged.historyDigest=digest(forged);const recomputed=start(forged);a.deepEqual(prefix(recomputed),prefix(alternative));rows.push('recomputed equivalent edit accepted: no authenticity claim');
 }
 console.log(JSON.stringify({node:process.version,platform:process.platform,schema:cp.schema,rows,observationDigest:cp.observationDigest,originalHistoryDigest:cp.historyDigest,alternativeHistoryDigest:equivalent.historyDigest},null,2));
}finally{fs.rmSync(tmp,{recursive:true,force:true});}
