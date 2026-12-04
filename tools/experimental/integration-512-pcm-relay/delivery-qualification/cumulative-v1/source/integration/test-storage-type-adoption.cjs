'use strict';
// #512: exercise the real journal's recovery boundary, not just the store codec.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),assert=require('node:assert/strict');
const {DatabaseSync}=require('node:sqlite'),J=require('./journal-delivery-v67.cjs'),P=require('./session-playground-v72.cjs'),S=require('./portable-store-v79.cjs');
const root=fs.mkdtempSync(path.join(os.tmpdir(),'mhac-type-adopt-'));const rows=[];
function setup(n){const b=path.join(root,n);fs.mkdirSync(b);const dir=path.join(b,'requester'),w=path.join(b,'witness');J.provision(dir,w,'shared',1,0);const j=J.open(dir,w);j.register(P.packet('ordered',1,'open',1),0);return {dir,w,current:path.join(dir,'current'),candidate:path.join(dir,'candidate'),snapshot:j.snapshot()};}
function change(f,kind){const b=S.read(f),db=new DatabaseSync(f);try{db.exec('PRAGMA journal_mode=PERSIST; PRAGMA synchronous=FULL');if(kind==='text')db.prepare('UPDATE record SET payload=? WHERE id=1').run(b.toString('utf8'));else if(kind==='integer')db.prepare('UPDATE record SET payload=123 WHERE id=1').run();else {db.exec('PRAGMA ignore_check_constraints=ON; UPDATE record SET payload=zeroblob(33554432) WHERE id=1');}}finally{db.close();}}
function preserved(dir,base,bytes){return fs.readdirSync(dir).filter(x=>x.startsWith(base+'.damaged-')).some(x=>{const f=path.join(dir,x,base);return fs.existsSync(f)&&fs.readFileSync(f).equals(bytes);});}
try{
 for(const kind of ['text','integer','oversize'])for(const target of ['current','candidate','w']){
  const s=setup(kind+'-'+target),f=s[target];change(f,kind);const before=fs.readFileSync(f),witness=fs.readFileSync(s.w),peer=target==='current'?s.candidate:s.current,peerBytes=fs.readFileSync(peer);
  assert.throws(()=>S.read(f),kind==='oversize'?/size/:/payload type/);
  if(target==='w'){assert.throws(()=>J.open(s.dir,s.w),kind==='oversize'?/size/:/payload type/);assert.deepEqual(fs.readFileSync(s.w),before);assert.deepEqual(fs.readFileSync(peer),peerBytes);}
  else {const j=J.open(s.dir,s.w);assert.deepEqual(j.snapshot(),s.snapshot);if(target==='current'){assert.deepEqual(fs.readFileSync(s.w),witness);assert.deepEqual(fs.readFileSync(peer),peerBytes);}assert.equal(j.allocate('1:0'),1);assert.equal(j.snapshot().commit,2);assert.deepEqual(S.read(s.current),S.read(s.candidate));assert.ok(preserved(s.dir,target,before));}
  rows.push({kind,target,result:target==='w'?'refused':'recovered and advanced'});
 }
 const s=setup('both-text');change(s.current,'text');change(s.candidate,'text');const a=fs.readFileSync(s.current),b=fs.readFileSync(s.candidate);assert.throws(()=>J.open(s.dir,s.w),/no-witness-matching-state/);assert.deepEqual(fs.readFileSync(s.current),a);assert.deepEqual(fs.readFileSync(s.candidate),b);rows.push({kind:'text',target:'both',result:'refused without repair'});
 console.log(JSON.stringify({node:process.version,platform:process.platform,rows},null,2));
}finally{fs.rmSync(root,{recursive:true,force:true});}
