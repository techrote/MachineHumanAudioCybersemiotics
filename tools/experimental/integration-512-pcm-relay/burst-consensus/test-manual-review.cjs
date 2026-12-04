'use strict';
// Refs #512 #873. Manual-choice admission witness; not a policy optimality test.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {create}=require('./requester-web.cjs'),resume=require('./resume-scheduler.cjs'),m=require('./requester-scheduler.cjs');
const plan=['reserve','data-first','ack-first','reserve','data-first','ack-first','reserve','ack-first','data-first','reserve'];
const c={name:'delayed',mode:'fine',source:2},cut=5,slot=3,files=['requester.json','evaluator.json','session.wav'];
const out=process.argv[2];assert(out&&process.argv.length===3,'node test-manual-review.cjs NEW_OUTPUT');fs.mkdirSync(out);
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
async function serve(dir,cp,fn){const s=create('pinned',dir,c,cp);await new Promise((ok,bad)=>{s.once('error',bad);s.listen(0,'127.0.0.1',ok);});const u='http://127.0.0.1:'+s.address().port;const get=p=>fetch(u+p),post=(p,obj)=>fetch(u+p,{method:'POST',headers:{Origin:u,'Content-Type':'application/json'},body:JSON.stringify(obj)});try{return await fn(get,post);}finally{await new Promise(ok=>s.close(ok));}}
async function bytes(get,p){const r=await get(p);assert.equal(r.status,200,p);return Buffer.from(await r.arrayBuffer());}
(async()=>{
  const paused=path.join(out,'paused'),dir=path.join(out,'complete');
  const prefix=[];
  const cp=await serve(paused,null,async(get,post)=>{
    for(let i=0;i<cut;i++){assert.equal((await post('/action',{slot:i,choice:plan[i]})).status,200);prefix.push(await bytes(get,'/slot/'+i+'.wav'));}
    assert.equal((await post('/review',{slot})).status,409);
    assert.equal((await post('/action',{slot:cut,choice:'save'})).status,200);
    const checkpoint=resume.load(path.join(paused,'checkpoint.json'));assert.deepEqual(checkpoint.steps,plan.slice(0,cut));return checkpoint;
  });
  await serve(dir,cp,async(get,post)=>{
    for(let i=0;i<cut;i++)assert.deepEqual(await bytes(get,'/slot/'+i+'.wav'),prefix[i]);
    for(let i=cut;i<plan.length;i++)assert.equal((await post('/action',{slot:i,choice:plan[i]})).status,200);
    const before=files.map(f=>fs.readFileSync(path.join(dir,f))),original=JSON.parse(before[0]);assert.deepEqual(original.decisions,plan);
    const view=await (await get('/view')).json();assert.equal(view.status,'complete');
    assert.equal((await post('/review',{slot})).status,200);
    const base='/review/'+slot+'/',r=JSON.parse(await bytes(get,base+'review.json'));
    assert.equal(r.prefix,slot);assert.deepEqual(r.checkpoint.steps,plan.slice(0,slot));assert.deepEqual(r.common.view,original.views[slot]);assert.deepEqual(r.common.pcm,prefix.slice(0,slot).map(sha));
    assert.deepEqual(r.rows.map(x=>x.choice),['data-first','ack-first','reserve']);
    for(const row of r.rows){
      assert.deepEqual(row.decisions.slice(0,slot),plan.slice(0,slot));assert.equal(row.decisions[slot],row.choice);assert.notEqual(row.decisions.at(-1),plan.at(-1));
      const ref=path.join(out,'ref-'+row.choice);fs.mkdirSync(ref);const staged=path.join(ref,'staged'),pins=resume.prepare('pinned',staged);m.save(ref,m.run(staged,c.name,c.mode,c.source,row.decisions),pins);
      for(const f of files){const b=await bytes(get,base+row.choice+'/'+f);assert.deepEqual(b,fs.readFileSync(path.join(ref,f)));if(f==='session.wav')assert.deepEqual(b.subarray(44,44+slot*67200),before[2].subarray(44,44+slot*67200));}
      const forkRequester=JSON.parse(fs.readFileSync(path.join(ref,'requester.json')));for(let i=slot+1;i<plan.length;i++)assert.equal(row.decisions[i],m.suggest(forkRequester.views[i]));
      const wav=await bytes(get,base+row.choice+'/fork-slot.wav');assert.equal(sha(wav),row.forkSlotWavSha256);assert.deepEqual(wav.subarray(44),fs.readFileSync(path.join(ref,'session.wav')).subarray(44+slot*67200,44+(slot+1)*67200));
    }
    files.forEach((f,i)=>assert.deepEqual(fs.readFileSync(path.join(dir,f)),before[i]));assert.deepEqual(await (await get('/view')).json(),view);
    console.log('PASS explicit manual plan; 5 resumed PCM slots; 3 common fork slots; 9 direct-replay files; 3 fork slots; original immutable');
    console.log(JSON.stringify({original:plan,originalMetrics:JSON.parse(before[1]).metrics,alternatives:r.rows.map(x=>({choice:x.choice,decisions:x.decisions,metrics:x.metrics,wavSha256:x.wavSha256}))},null,2));
  });
})().catch(e=>{console.error(e);process.exitCode=1;});
