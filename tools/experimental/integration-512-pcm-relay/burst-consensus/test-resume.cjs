'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),path=require('node:path');
const r=require('./resume-scheduler.cjs'),m=require('./requester-scheduler.cjs');
const out=process.argv[2];fs.mkdirSync(out);const dest=path.join(out,'staged'),pins=r.prepare('pinned',dest);
for(const [name,mode,source,cut] of [['revision','fine',2,5],['forged','base',1,3],['persistent-loss','fine',1,9]]){
  const c={name,mode,source},s=r.start(dest,pins,c);for(let i=0;i<cut;i++)s.step(m.suggest(s.view()));const cp=s.snapshot(),file=path.join(out,name+'.json');r.persist(file,s);assert.throws(()=>r.persist(file,s));assert.deepEqual(r.load(file),cp);const resumed=r.start(dest,pins,c,r.load(file));assert.deepEqual(resumed.view(),s.view());while(s.view()){const p=m.suggest(s.view());s.step(p);resumed.step(p);}const a=s.finish(),b=resumed.finish();assert.deepEqual(a,b);assert.throws(()=>s.snapshot());console.log(name,'prefix',cut,'exact full observations, trace, metrics and PCM',JSON.stringify(a.evaluator.metrics));
  if(name==='revision'){m.save(out,b,pins);for(const patch of [{schema:'wrong'},{donor:'wrong'},{pins:{}},{steps:['bad']},{steps:Array(10).fill('reserve')},{observationDigest:'0'.repeat(64)},{extra:true}])assert.throws(()=>r.start(dest,pins,c,{...cp,...patch}));assert.throws(()=>r.start(dest,pins,{...c,source:1},cp));}
}
const zero=r.start(dest,pins,{name:'clean',mode:'base',source:1});assert.deepEqual(r.start(dest,pins,{name:'clean',mode:'base',source:1},zero.snapshot()).view(),zero.view());fs.writeFileSync(path.join(out,'large.json'),' '.repeat(8193));assert.throws(()=>r.load(path.join(out,'large.json')));assert.throws(()=>r.load(out));console.log('PASS zero-prefix, invalid/tampered checkpoint, no overwrite, size and regular-file checks');
