'use strict';
// Refs #512 #873. Offline synthetic scheduler integration; not v79 admission.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const {stage}=require('./stage-stream.cjs');
const SLOT=33600, HORIZON=10, PIN='60983bd9369729fb7dcc8f548c5371a74d02c7aa';
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const blob=b=>crypto.createHash('sha1').update(`blob ${b.length}\0`).update(b).digest('hex');
function replace(s,a,b){assert.equal(s.split(a).length,2,'unique scheduler anchor');return s.replace(a,b);}
function prepare(root,dest){
  const raw=fs.readFileSync(path.join(root,'scheduled-v2.cjs'));assert.equal(blob(raw),PIN);
  let s=raw.toString('utf8');
  s=replace(s,'STEP=32000','STEP='+SLOT);
  s=replace(s,"'wrong-actor','replay'];\nconst key=","'wrong-actor','replay','burst-data','burst-ack','burst-both','burst-clock','tone-conflict'];\nconst key=");
  s=replace(s,"  if(fault==='lost')pcm.fill(0);",`  if(['burst','burst-clock','tone-conflict'].includes(fault)){
    let seed=71+p.source*101+p.seq*17;const words=[...v1.frame(p),...v2.tag(p)];
    for(const j of [0,2,4])for(let i=0;i<320;i++){seed=(Math.imul(seed,1664525)+1013904223)>>>0;pcm[640+j*1280+280+i]=fault==='tone-conflict'?Math.round(4096*Math.sin(2*Math.PI*(400+100*((words[j]+5)%17))*i/16000)):Math.round((seed/2**32*2-1)*8192);}
    if(fault==='burst-clock'){const a=pcm,scale=p.kind===0?1.005:.995;pcm=Int16Array.from({length:Math.round(a.length*scale)},(_,i)=>{const x=i/scale,k=Math.floor(x),f=x-k;return Math.round((a[k]||0)*(1-f)+(a[k+1]||0)*f);});}
  }
  if(fault==='lost')pcm.fill(0);`);
  s=replace(s,"if(name==='noise')fault='noise';}","if(name==='noise')fault='noise';if(['burst-data','burst-both'].includes(name))fault='burst';if(name==='burst-clock')fault='burst-clock';if(name==='tone-conflict')fault='tone-conflict';}");
  s=replace(s,"if(name==='ack-loss'&&p.source===1&&n===1)fault='lost';}","if(name==='ack-loss'&&p.source===1&&n===1)fault='lost';if(p.source===1&&n===1){if(['burst-ack','burst-both'].includes(name))fault='burst';if(name==='burst-clock')fault='burst-clock';}}");
  stage(root,dest);fs.writeFileSync(path.join(dest,'scheduler-derived.cjs'),s,{flag:'wx'});return sha(Buffer.from(s));
}
function run(root,out){
  fs.mkdirSync(out);const dest=path.join(out,'staged'),derived=prepare(root,dest);
  const scheduler=require(path.resolve(dest,'scheduler-derived.cjs')),v1=require(path.resolve(dest,'relay.cjs'));
  const modes={base:require(path.resolve(dest,'stream-v4.cjs')),fine:require(path.resolve(dest,'stream-fine.cjs'))};
  const hits=es=>es.filter(e=>e.status==='ok').map(e=>e.packet),rows=[];
  const cases=['clean','burst-data','burst-ack','burst-both','burst-clock','tone-conflict','persistent-loss','forged','expiry'];
  for(const name of cases)for(const policy of ['data-first','ack-first','reserve']){
    const pair={};for(const [mode,rx] of Object.entries(modes)){
      let events=[],at=0;const stream=new rx.Stream(e=>events.push(e));
      const s=scheduler.simulate(name,policy,pcm=>{events=[];for(let i=0;i<pcm.length;i+=511)stream.push(pcm.subarray(i,i+511));at+=pcm.length;assert(events.every(e=>e.at<=at));return events;});
      events=[];stream.finish();assert.equal(hits(events).length,0,'late valid evidence '+name+'/'+mode);
      assert.equal(s.samples,SLOT*HORIZON);assert.equal(at,s.samples);const m=s.metrics;
      assert(m.dataAttempts<=2*m.offered&&s.trace.every(t=>t.returnQueue.length<=4));assert.equal(m.confirmations,m.genuineConfirmations+m.invalid);
      assert.equal(m.invalid,name==='forged'?1:0,'public forged ACK witness');
      if(name==='persistent-loss')assert.equal(m.genuineConfirmations,1);
      if(name==='expiry')assert.equal(m.confirmations,0);
      for(const t of s.trace)for(const e of t.hits){assert(e.at>t.slot*SLOT&&e.at<=(t.slot+1)*SLOT);if(e.status==='ok')assert.deepEqual(e.packet,t.tx);}
      const observed=s.trace.flatMap(t=>hits(t.hits));
      // Check no future data was used by the scheduler; offline re-decoding cannot alter the decisions.
      if(policy==='data-first')assert.deepEqual(hits(rx.decode(s.pcm,8192).events),observed);
      const trace=s.trace.map(t=>({slot:t.slot,tx:t.tx,origin:t.origin,fault:t.fault,hits:t.hits.map(e=>({status:e.status,at:e.at,packet:e.packet})),events:t.events,returnQueue:t.returnQueue.length,pcmSha:sha(v1.wav(s.pcm.subarray(t.slot*SLOT,(t.slot+1)*SLOT)))}));
      const occupied=HORIZON-m.idleSlots;
      const r={metrics:m,occupied,occupiedSamples:occupied*SLOT,horizonSamples:s.samples,trace,stats:stream.stats};
      if(policy==='data-first'&&['burst-both','burst-clock','tone-conflict','forged'].includes(name)){const file=`${name}-${mode}.wav`,b=v1.wav(s.pcm);fs.writeFileSync(path.join(out,file),b,{flag:'wx'});r.wav={file,sha256:sha(b)};}
      pair[mode]=r;
    }
    const {base,fine}=pair;let matchedSlots=0;
    for(let i=0;i<HORIZON;i++){const a=base.trace[i],b=fine.trace[i];if(JSON.stringify([a.tx,a.fault])===JSON.stringify([b.tx,b.fault])){assert.equal(a.pcmSha,b.pcmSha);matchedSlots++;}}
    assert.equal(base.metrics.offered,fine.metrics.offered);
    if(name==='clean')assert.deepEqual(base.metrics,fine.metrics);
    if(name.startsWith('burst-')){assert.equal(fine.metrics.genuineConfirmations,2);assert.equal(fine.metrics.retries,0);assert.equal(fine.occupied,4);assert(base.metrics.retries>0);}
    if(name==='tone-conflict')for(const r of [base,fine]){assert.equal(r.metrics.retries,1);assert.equal(r.metrics.genuineConfirmations,2);assert.equal(hits(r.trace[0].hits).length,0);}
    rows.push({name,policy,matchedSlots,...pair});
  }
  const receipt={schema:'mhac-stream-scheduler-1',node:process.version,schedulerPin:PIN,derived,slot:SLOT,horizon:HORIZON,rows,scope:'Pinned v2 scheduler derivative; extended guard, burst fixture, persistent v4 receiver; no v79, authentication, physical or human evidence.'};
  fs.writeFileSync(path.join(out,'receipt.json'),JSON.stringify(receipt,null,2)+'\n',{flag:'wx'});
  console.log(rows.map(r=>[r.name,r.policy,r.base.metrics.genuineConfirmations,r.fine.metrics.genuineConfirmations,r.base.metrics.retries,r.fine.metrics.retries,r.base.occupied,r.fine.occupied].join(' ')).join('\n'));
}
module.exports={prepare,run};
if(require.main===module){if(process.argv.length!==4)throw Error('node compare-scheduler.cjs PINNED NEW_RESULTS');run(process.argv[2],process.argv[3]);}
