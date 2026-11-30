'use strict';
// Process termination at existing logical cut points; NOT machine/power failure.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),assert=require('node:assert/strict'),{spawnSync}=require('node:child_process');
const J=require('./journal-delivery-v67.cjs'),P=require('./session-playground-v72.cjs'),store=require('./portable-store-v79.cjs');
const {DatabaseSync}=require('node:sqlite');
if(process.argv[2]==='child'){
 const [dir,w,cut]=process.argv.slice(3);
 J.open(dir,w).allocate('1:0',point=>{if(point===cut){fs.writeSync(1,point);process.kill(process.pid,'SIGKILL');}});process.exit(92);
}
if(process.argv[2]==='sql-child'){
 const db=new DatabaseSync(process.argv[3]);db.exec('PRAGMA journal_mode=PERSIST; PRAGMA synchronous=FULL; BEGIN IMMEDIATE;');
 db.prepare('UPDATE record SET payload=? WHERE id=1').run(Buffer.from('uncommitted'));
 fs.writeSync(1,'sql-uncommitted');process.kill(process.pid,'SIGKILL');
}
const root=fs.mkdtempSync(path.join(os.tmpdir(),'mhac-storage-cut-'));let checks=0;const rows=[];
const eq=(a,b)=>{assert.deepEqual(a,b);checks++;};const rejects=(fn,re)=>{assert.throws(fn,re);checks++;};
function terminated(child,cut){eq(child.stdout,cut);eq(child.error,undefined);eq(child.stderr.split(/\r?\n/).filter(x=>x&&!x.includes('ExperimentalWarning: SQLite')&&!x.includes('Use `node --trace-warnings')).length,0);eq(child.signal==='SIGKILL'||(process.platform==='win32'&&child.signal===null&&child.status!==null&&child.status!==0&&child.status!==92),true);}
function setup(name){const base=path.join(root,name);fs.mkdirSync(base);const dir=path.join(base,'requester'),w=path.join(base,'witness');J.provision(dir,w,'shared',1,0);const j=J.open(dir,w);j.register(P.packet('ordered',1,'open',1),0);return {dir,w,j};}
try{
 for(const [cut,expected] of [['before-stage',1],['after-stage',1],['after-witness',2],['after-publish',2]]){
  const {dir,w}=setup(cut);const child=spawnSync(process.execPath,[__filename,'child',dir,w,cut],{encoding:'utf8'});terminated(child,cut);const j=J.open(dir,w),s=j.snapshot();eq(s.commit,expected);eq(s.offers[0].pending,expected===2?1:null);eq(j.snapshot(),s);eq(j.allocate('1:0'),expected===2?2:1);rows.push({cut,expected,recovered:s.commit,signal:child.signal});
 }
 const {dir,w,j}=setup('tamper');j.allocate('1:0');const s=j.snapshot(),current=path.join(dir,'current'),candidate=path.join(dir,'candidate');
 store.put(current,Buffer.from('{}'));eq(J.open(dir,w).snapshot(),s);eq(store.read(current),store.read(candidate));
 const witness=store.read(w);store.put(w,Buffer.from('{}'));rejects(()=>J.open(dir,w),/no-witness-matching-state/);store.put(w,witness);eq(J.open(dir,w).snapshot(),s);
 fs.renameSync(w,w+'.saved');rejects(()=>J.open(dir,w),/ENOENT/);fs.renameSync(w+'.saved',w);eq(J.open(dir,w).snapshot(),s);
 const original=store.read(current);const child=spawnSync(process.execPath,[__filename,'sql-child',current],{encoding:'utf8'});terminated(child,'sql-uncommitted');eq(store.read(current),original);eq(J.open(dir,w).snapshot(),s);
 rejects(()=>store.init(current,Buffer.from('x')),/EEXIST/);rejects(()=>store.put(path.join(dir,'missing'),Buffer.from('x')),/ENOENT/);rejects(()=>store.put(current,Buffer.alloc(16385)),/size/);
 // The independent witness and candidate must match before any reconstruction.
 fs.unlinkSync(current);eq(J.open(dir,w).snapshot(),s);eq(store.read(current),store.read(candidate));rows.push({recovery:'missing current restored from matching candidate'});
 console.log(JSON.stringify({checks,rows,platform:process.platform,node:process.version,sqlite:new DatabaseSync(':memory:').prepare('select sqlite_version() v').get().v},null,2));
}finally{fs.rmSync(root,{recursive:true,force:true});}
