'use strict';
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),assert=require('node:assert/strict'),{spawnSync}=require('node:child_process');
const J=require('./journal-delivery-v67.cjs'),P=require('./session-playground-v72.cjs'),store=require('./portable-store-v79.cjs');
if(process.argv[2]==='provision-child'){
 const [dir,w,cut]=process.argv.slice(3);J.provision(dir,w,'shared',1,0,point=>{if(point===cut){fs.writeSync(1,point);process.kill(process.pid,'SIGKILL');}});process.exit(92);
}
if(process.argv[2]==='child'){
 const [dir,w,cut,mode]=process.argv.slice(3);const j=J.open(dir,w,point=>{if(point===cut){fs.writeSync(1,point);process.kill(process.pid,'SIGKILL');}});if(mode==='candidate')j.allocate('1:0');process.exit(92);
}
const terminated=(child,cut)=>{eq(child.stdout,cut);eq(child.error,undefined);eq(child.stderr.split(/\r?\n/).filter(x=>x&&!x.includes('ExperimentalWarning: SQLite')&&!x.includes('Use `node --trace-warnings')).length,0);eq(child.signal==='SIGKILL'||(process.platform==='win32'&&child.signal===null&&child.status!==null&&child.status!==0&&child.status!==92),true);};
const root=fs.mkdtempSync(path.join(os.tmpdir(),'mhac-repair-'));let checks=0;const rows=[];
const eq=(a,b)=>{assert.deepEqual(a,b);checks++;};const rejects=(fn,re)=>{assert.throws(fn,re);checks++;};
function setup(name){const base=path.join(root,name);fs.mkdirSync(base);const dir=path.join(base,'requester'),w=path.join(base,'witness');J.provision(dir,w,'shared',1,0);const j=J.open(dir,w);j.register(P.packet('ordered',1,'open',1),0);return {dir,w,j,current:path.join(dir,'current'),candidate:path.join(dir,'candidate')};}
function corrupt(f){fs.writeFileSync(f,Buffer.from('deliberately invalid SQLite container'));}
function remove(f){fs.unlinkSync(f);}
function quarantineContains(dir,base,bytes){return fs.readdirSync(dir).filter(x=>x.startsWith(base+'.damaged-')).some(x=>{const f=path.join(dir,x,base);return fs.existsSync(f)&&fs.readFileSync(f).equals(bytes);});}
try{
 for(const mode of ['missing','corrupt','empty']){
  const {dir,w,j,current,candidate}=setup('current-'+mode);const s=j.snapshot(),peer=store.read(candidate),witness=store.read(w);
  if(mode==='missing')remove(current);else if(mode==='corrupt')corrupt(current);else fs.truncateSync(current,0);
  const bad=fs.existsSync(current)?fs.readFileSync(current):null;
  eq(J.open(dir,w).snapshot(),s);eq(store.read(current),peer);eq(store.read(candidate),peer);eq(store.read(w),witness);
  if(mode==='corrupt')eq(quarantineContains(dir,'current',bad),true);
  eq(J.open(dir,w).allocate('1:0'),1);rows.push({mode,target:'current',recovered:true});
 }
 for(const mode of ['missing','corrupt','empty']){
  const {dir,w,j,current,candidate}=setup('candidate-'+mode);const s=j.snapshot();if(mode==='missing')remove(candidate);else if(mode==='corrupt')corrupt(candidate);else fs.truncateSync(candidate,0);
  eq(J.open(dir,w).snapshot(),s);eq(J.open(dir,w).allocate('1:0'),1);eq(J.open(dir,w).snapshot().commit,2);eq(store.read(current),store.read(candidate));rows.push({mode,target:'candidate',recovered:true});
 }
 for(const target of ['current','candidate'])for(const cut of ['after-quarantine-file','before-recreate','after-recreate']){
  const {dir,w,j,current,candidate}=setup(target+'-'+cut);const s=j.snapshot(),witness=store.read(w),peer=store.read(target==='current'?candidate:current);corrupt(target==='current'?current:candidate);
  const child=spawnSync(process.execPath,[__filename,'child',dir,w,cut,target],{encoding:'utf8'});terminated(child,cut);eq(store.read(w),witness);eq(store.read(target==='current'?candidate:current),peer);eq(J.open(dir,w).snapshot(),s);eq(J.open(dir,w).allocate('1:0'),1);eq(J.open(dir,w).snapshot().commit,2);rows.push({target,cut,signal:child.signal,recovered:true});
 }
 {const {dir,w,current,candidate}=setup('no-peer');corrupt(current);corrupt(candidate);const b=fs.readFileSync(current);rejects(()=>J.open(dir,w),/no-witness-matching-state/);eq(fs.readFileSync(current),b);}
 {const {dir,w,current,candidate}=setup('bad-witness');corrupt(current);corrupt(w);const b=fs.readFileSync(current),p=fs.readFileSync(candidate);rejects(()=>J.open(dir,w),/not a database/);eq(fs.readFileSync(current),b);eq(fs.readFileSync(candidate),p);}
 {const {dir,w,current,candidate}=setup('stale-peer');store.put(candidate,Buffer.from('{}'));remove(current);rejects(()=>J.open(dir,w),/no-witness-matching-state/);eq(fs.existsSync(current),false);}
 {const {dir,w,current}=setup('wrong-file-type');remove(current);fs.mkdirSync(current);rejects(()=>J.open(dir,w),/not a regular file/);eq(fs.statSync(current).isDirectory(),true);}
 for(const cut of ['after-directory','after-current','after-candidate','after-witness']){
  const base=path.join(root,'provision-'+cut);fs.mkdirSync(base);const dir=path.join(base,'requester'),w=path.join(base,'witness');
  const child=spawnSync(process.execPath,[__filename,'provision-child',dir,w,cut],{encoding:'utf8'});terminated(child,cut);
  if(cut==='after-witness'){const s=J.open(dir,w).snapshot();eq(s.commit,0);eq(s.offers,[]);eq(store.read(path.join(dir,'current')),store.read(path.join(dir,'candidate')));}
  else{eq(fs.existsSync(w),false);rejects(()=>J.open(dir,w),/ENOENT/);rejects(()=>J.provision(dir,w,'shared',1,0),/EEXIST/);}
  rows.push({target:'provision',cut,signal:child.signal,admitted:cut==='after-witness'});
 }
 {const {dir,w,j,current,candidate}=setup('orphan-sidecar');const s=j.snapshot();remove(current);const sidecar=Buffer.from('deliberate orphan sidecar');fs.writeFileSync(current+'-journal',sidecar);eq(J.open(dir,w).snapshot(),s);eq(store.read(current),store.read(candidate));eq(fs.readdirSync(dir).filter(x=>x.startsWith('current.damaged-')).some(x=>{const f=path.join(dir,x,'current-journal');return fs.existsSync(f)&&fs.readFileSync(f).equals(sidecar);}),true);}
 console.log(JSON.stringify({checks,rows,platform:process.platform,node:process.version,scope:'single writer, process termination; not power failure'},null,2));
}finally{fs.rmSync(root,{recursive:true,force:true});}
