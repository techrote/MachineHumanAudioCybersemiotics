'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const resume=require('./resume-scheduler.cjs'),m=require('./requester-scheduler.cjs'),{review}=require('./fork-review.cjs');
const out=process.argv[2];fs.mkdirSync(out);let comparisons=0;
for(const [name,mode,source,cut] of [['revision','fine',2,2],['delayed','fine',2,3],['forged','base',1,2],['persistent-loss','fine',1,9],['burst-both','fine',1,0],['tone-conflict','fine',2,1],['expiry','base',2,4]]){
  const dir=path.join(out,name);fs.mkdirSync(dir);const staged=path.join(dir,'staged'),pins=resume.prepare('pinned',staged),config={name,mode,source},s=resume.start(staged,pins,config);
  for(let i=0;i<cut;i++)s.step(m.suggest(s.view()));const file=path.join(dir,'checkpoint.json');resume.persist(file,s);const original=fs.readFileSync(file);
  const dest=path.join(dir,'review'),r=review('pinned',dest,file);assert.deepEqual(fs.readFileSync(file),original);assert.equal(r.prefix,cut);assert.equal(r.rows.length,3);
  let prefix=null;for(const row of r.rows){
    assert.equal(row.decisions[cut],row.choice);const ref=path.join(dir,'direct-'+row.choice);fs.mkdirSync(ref);const st=path.join(ref,'staged'),p=resume.prepare('pinned',st);const direct=m.run(st,name,mode,source,row.decisions);m.save(ref,direct,p);
    for(const f of ['requester.json','evaluator.json','session.wav']){assert.deepEqual(fs.readFileSync(path.join(dest,row.choice,f)),fs.readFileSync(path.join(ref,f)));comparisons++;}
    const wav=fs.readFileSync(path.join(ref,'session.wav')),slot=fs.readFileSync(path.join(dest,row.choice,'fork-slot.wav'));assert.deepEqual(slot.subarray(44),wav.subarray(44+cut*67200,44+(cut+1)*67200));assert.equal(crypto.createHash('sha256').update(slot).digest('hex'),row.forkSlotWavSha256);
    if(prefix===null)prefix=wav.subarray(44,44+cut*67200);else assert.deepEqual(wav.subarray(44,44+cut*67200),prefix);
    if(name==='forged')assert.equal(row.metrics.invalid,1);if(name==='persistent-loss')assert.equal(row.metrics.unconfirmed,1);if(name==='expiry')assert.equal(row.metrics.confirmations,0);
  }
  assert.equal(r.rows.filter(x=>x.localSuggestion).length,1);
  if(name==='revision')assert.deepEqual(r.rows.map(x=>[x.metrics.retries,x.metrics.genuineFreshAtAck]),[[1,2],[0,3],[0,3]]);
  if(name==='delayed')assert.deepEqual(r.rows.map(x=>[x.metrics.genuineConfirmations,x.metrics.expiredAck]),[[1,1],[2,0],[1,1]]);
  assert.throws(()=>review('pinned',dest,file));const bad=JSON.parse(original);bad.observationDigest='0'.repeat(64);const bf=path.join(dir,'bad.json');fs.writeFileSync(bf,JSON.stringify(bad));assert.throws(()=>review('pinned',path.join(dir,'bad-review'),bf),/checkpoint replay mismatch/);assert(!fs.existsSync(path.join(dir,'bad-review','review.json')));
  console.log(name,'prefix',cut,'PASS',JSON.stringify(r.rows.map(x=>[x.choice,x.metrics.genuineConfirmations,x.metrics.invalid,x.metrics.retries,x.metrics.unconfirmed])));
}
console.log('PASS',comparisons,'exact direct-replay files; fork slot PCM, common prefix, checkpoint immutability and negative controls');
