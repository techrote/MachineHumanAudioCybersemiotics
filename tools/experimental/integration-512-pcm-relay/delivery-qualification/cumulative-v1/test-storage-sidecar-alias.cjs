'use strict';
// Refs #512. Static identity boundary; no concurrent adversary or power-loss claim.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),a=require('node:assert/strict'),{spawnSync}=require('node:child_process'),{DatabaseSync}=require('node:sqlite');
const S=require(process.env.MHAC_STORE_TEST_MODULE||'./source/integration/portable-store-v79.cjs');
if(process.argv[2]==='hot-child'){
 const db=new DatabaseSync(process.argv[3]);db.exec('PRAGMA journal_mode=PERSIST; PRAGMA synchronous=FULL; PRAGMA cache_size=1; BEGIN IMMEDIATE');db.prepare('UPDATE record SET payload=? WHERE id=1').run(Buffer.alloc(16384,66));process.kill(process.pid,'SIGKILL');process.exit(92);
}
const root=fs.mkdtempSync(path.join(os.tmpdir(),'mhac-sidecar-')),rows=[];
const A=Buffer.alloc(4096,65),B=Buffer.alloc(4096,88),C=Buffer.alloc(4096,66);
const make=(n)=>{const d=path.join(root,n);fs.mkdirSync(d);return [d,path.join(d,'a'),path.join(d,'b')];};
function snapshot(f){return fs.readdirSync(f).sort().map(n=>{const p=path.join(f,n),st=fs.lstatSync(p);return [n,st.isFile()?'file':st.isSymbolicLink()?'link':'other',st.nlink,st.isFile()?fs.readFileSync(p).toString('hex'):st.isSymbolicLink()?fs.readlinkSync(p):null];});}
try{
 for(const suffix of ['-journal','-wal','-shm'])for(const op of ['read','put','init','repair-present','repair-missing']){
  const [d,f,p]=make(suffix.slice(1)+'-'+op);S.init(p,B);S.put(p,Buffer.alloc(4096,89));
  if(op!=='init'&&op!=='repair-missing')S.init(f,A);
  if(suffix!=='-journal')fs.copyFileSync(p+'-journal',p+suffix);
  fs.rmSync(f+suffix,{force:true});fs.linkSync(p+suffix,f+suffix);
  if(op==='repair-present')fs.writeFileSync(f,Buffer.from('invalid SQLite container'));
  const before=snapshot(d);let cuts=0;
  const fn=()=>{switch(op){case 'read':return S.read(f);case 'put':return S.put(f,C);case 'init':return S.init(f,C);default:return S.replaceFromVerifiedPeer(f,C,()=>cuts++);}};
  a.throws(fn,/aliased file/);a.equal(cuts,0);a.deepEqual(snapshot(d),before);rows.push({suffix,op,result:'refused; both stores and sidecars unchanged'});
 }
 for(const suffix of ['-journal','-wal','-shm']){
  const [d,f]=make('directory'+suffix);S.init(f,A);fs.rmSync(f+suffix,{force:true});fs.mkdirSync(f+suffix);const before=snapshot(d);a.throws(()=>S.read(f),/not a regular file/);a.deepEqual(snapshot(d),before);rows.push({suffix,op:'directory',result:'refused'});
 }
 // Windows symbolic link creation may require developer mode / administrator; hardlinks above remain mandatory.
 if(process.platform!=='win32')for(const suffix of ['-journal','-wal','-shm']){
  const [d,f,p]=make('symlink'+suffix);S.init(f,A);S.init(p,B);fs.rmSync(f+suffix,{force:true});fs.symlinkSync(p+'-journal',f+suffix,'file');const before=snapshot(d);a.throws(()=>S.put(f,C),/not a regular file/);a.deepEqual(snapshot(d),before);rows.push({suffix,op:'symlink',result:'refused'});
 }
 {const [d,f]=make('ordinary');S.init(f,A);a.deepEqual(S.read(f),A);S.put(f,C);a.deepEqual(S.read(f),C);rows.push({op:'ordinary',result:'read/write PASS'});}
 {const [d,f]=make('orphan');const bad=Buffer.from('orphan journal evidence');fs.writeFileSync(f+'-journal',bad);S.replaceFromVerifiedPeer(f,C);a.deepEqual(S.read(f),C);const q=fs.readdirSync(d).find(n=>n.startsWith('a.damaged-'));a.deepEqual(fs.readFileSync(path.join(d,q,'a-journal')),bad);rows.push({op:'orphan repair',result:'recovered; evidence retained'});}
 {const [d,f]=make('hot');S.init(f,Buffer.alloc(16384,65));const before=fs.readFileSync(f),c=spawnSync(process.execPath,[__filename,'hot-child',f],{encoding:'utf8'});a.equal(c.error,undefined);a.ok(c.signal==='SIGKILL'||(process.platform==='win32'&&c.signal===null&&c.status!==null&&c.status!==0&&c.status!==92));const j=fs.readFileSync(f+'-journal');a.ok(j.length>512);a.equal(j.subarray(0,8).toString('hex'),'d9d505f920a163d7');a.notDeepEqual(fs.readFileSync(f),before);a.deepEqual(S.read(f),Buffer.alloc(16384,65));a.deepEqual(fs.readFileSync(f),before);rows.push({op:'hot rollback',bytes:j.length,result:'byte-exact recovery'});}
 console.log(JSON.stringify({node:process.version,platform:process.platform,sqlite:new DatabaseSync(':memory:').prepare('select sqlite_version() as v').get().v,rows},null,2));
}finally{fs.rmSync(root,{recursive:true,force:true});}
