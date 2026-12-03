'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {create}=require('./requester-web.cjs'),resume=require('./resume-scheduler.cjs'),m=require('./requester-scheduler.cjs');
const out=process.argv[2];fs.mkdirSync(out);
const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
async function exercise(dir,c,cp,cut,reference){
  const server=create('pinned',dir,c,cp);await new Promise((ok,bad)=>{server.once('error',bad);server.listen(0,'127.0.0.1',ok);});
  const u='http://127.0.0.1:'+server.address().port;
  const get=p=>fetch(u+p),post=(slot,choice)=>fetch(u+'/action',{method:'POST',headers:{Origin:u,'Content-Type':'application/json'},body:JSON.stringify({slot,choice})});
  let verified=0;
  async function verify(i){const r=await get('/slot/'+i+'.wav');assert.equal(r.status,200);assert.equal(r.headers.get('content-type'),'audio/wav');const b=Buffer.from(await r.arrayBuffer());assert.equal(b.length,67244);assert.equal(b.readUInt32LE(24),16000);assert.deepEqual(b.subarray(44),reference.subarray(44+i*67200,44+(i+1)*67200));verified++;}
  try{
    assert.match(await (await get('/')).text(),/Channel audition/);
    let v=await (await get('/view')).json();assert.equal(v.slots,cp?cp.steps.length:0);
    for(let i=0;i<v.slots;i++)await verify(i);
    for(const p of ['/slot/10.wav','/slot/-1.wav','/slot/01.wav','/slot/0.wav?future=1'])assert.equal((await get(p)).status,404);
    while(v.status==='active'){
      const i=v.view.slot;assert.equal(v.slots,i);assert.equal((await get('/slot/'+i+'.wav')).status,404);assert.equal((await get('/evaluator.json')).status,404);assert.equal((await get('/session.wav')).status,404);
      if(i===cut){const r=await post(i,'save');assert.equal(r.status,200);v=await r.json();assert.equal(v.status,'saved');assert.equal(v.slots,i);if(i)await verify(i-1);assert.equal((await get('/slot/'+i+'.wav')).status,404);return {cp:resume.load(path.join(dir,'checkpoint.json')),verified};}
      const r=await post(i,'local');assert.equal(r.status,200);v=await r.json();assert.equal(v.slots,i+1);await verify(i);assert.equal((await post(i,'local')).status,409);
    }
    assert.equal(v.status,'complete');assert.equal(v.slots,10);assert.deepEqual(Buffer.from(await (await get('/session.wav')).arrayBuffer()),reference);return {verified};
  }finally{await new Promise(ok=>server.close(ok));}
}
(async()=>{for(const [name,mode,source,cut] of [['revision','fine',2,5],['forged','base',1,3],['persistent-loss','fine',1,9],['burst-both','fine',1,4],['tone-conflict','fine',2,0]]){
  const c={name,mode,source},base=path.join(out,name+'-reference');fs.mkdirSync(base);const pins=resume.prepare('pinned',path.join(base,'staged'));m.save(base,m.run(path.join(base,'staged'),name,mode,source,'local'),pins);const ref=fs.readFileSync(path.join(base,'session.wav'));
  const a=await exercise(path.join(out,name+'-paused'),c,null,cut,ref),end=path.join(out,name+'-resumed'),b=await exercise(end,c,a.cp,-1,ref);for(const f of ['requester.json','evaluator.json','session.wav'])assert.deepEqual(fs.readFileSync(path.join(base,f)),fs.readFileSync(path.join(end,f)));const e=JSON.parse(fs.readFileSync(path.join(end,'evaluator.json')));if(name==='forged')assert.equal(e.metrics.invalid,1);if(name==='persistent-loss')assert.equal(e.metrics.unconfirmed,1);console.log(name,'PASS slot reads',a.verified+b.verified,'full SHA256',hash(ref),'metrics',JSON.stringify(e.metrics));
}console.log('PASS 5 interrupted cases; future slots, stale actions, incomplete full exports refused; all completed outputs exact');})().catch(e=>{console.error(e);process.exitCode=1;});
