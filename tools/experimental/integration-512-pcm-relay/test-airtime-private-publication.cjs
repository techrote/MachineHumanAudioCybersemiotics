const fs=require('node:fs'),os=require('node:os'), path=require('node:path'), assert=require('node:assert/strict'),vm=require('node:vm');
const input=fs.readFileSync(process.argv[2],'utf8');
const dir=fs.mkdtempSync(path.join(os.tmpdir(),'mhac-publish-check-'));
const rs=fs.mkdtempSync(path.join(dir,'session-'));
const canon=path.join(rs,'airtime.json'), legacy=canon+'.stage';
let fail=null;
const trial=Object.create(fs);
trial.renameSync=(a,b)=>{if(fail==='rename')throw new Error('injected rename failure');return fs.renameSync(a,b);};
trial.fsyncSync=(a)=>{if(fail==='sync')throw new Error('injected sync failure');return fs.fsyncSync(a);};
const mod={exports:{}};const req=(name)=>name==='node:fs'?trial:name==='node:path'?path:name==='./session-playground-v72.cjs'?{init(){}}:name==='./semantic-v33.cjs'?{DATA:1,QUERY:2}:null;
vm.runInNewContext(input,{require:req,module:mod});
const api=mod.exports;
try{
 fs.writeFileSync(legacy,'preserve this artifact\n');
 api.init(rs,'fifo',4);
 assert.equal(api.load(rs).budget,4);
 assert.equal(fs.readFileSync(legacy,'utf8'),'preserve this artifact\n');
 const original=fs.readFileSync(canon);
 for(const event of ['sync','rename']){
  fail=event;assert.throws(()=>api.init(rs,'priority',5),new RegExp('injected '+event+' failure'));fail=null;
  assert.deepEqual(fs.readFileSync(canon),original);
  assert.deepEqual(fs.readdirSync(rs).sort(),['airtime.json','airtime.json.stage']);
 }
 api.init(rs,'priority',5);assert.equal(api.load(rs).budget,5);
 assert.deepEqual(fs.readdirSync(rs).sort(),['airtime.json','airtime.json.stage']);
 console.log('PASS: private publication, stale regular stage retained, injected fsync/rename preserve canonical bytes, retry succeeds. Local sentinel harness; no Node SQLite or PCM run.');
}finally{fs.rmSync(dir,{recursive:true,force:true});}
