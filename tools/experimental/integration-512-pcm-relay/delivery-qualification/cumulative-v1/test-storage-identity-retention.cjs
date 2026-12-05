'use strict';
// Refs #512. Exact journal-level static-alias and short rollback evidence regression.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),assert=require('node:assert/strict'),{spawnSync}=require('node:child_process'),{DatabaseSync}=require('node:sqlite');
const J=require('./source/integration/journal-delivery-v67.cjs'),P=require('./source/integration/session-playground-v72.cjs'),S=require('./source/integration/portable-store-v79.cjs');
if(process.argv[2]==='repair-child'){
 const [dir,w,target]=process.argv.slice(3);const j=J.open(dir,w,point=>{if(point==='after-quarantine-file'){fs.writeSync(1,point);process.kill(process.pid,'SIGKILL');}});if(target==='candidate')j.allocate('1:0');process.exit(92);
}
if(process.argv[2]==='hot-child'){
 const db=new DatabaseSync(process.argv[3]);db.exec('PRAGMA journal_mode=PERSIST; PRAGMA synchronous=FULL; PRAGMA cache_size=1; BEGIN IMMEDIATE');db.prepare('UPDATE record SET payload=? WHERE id=1').run(Buffer.alloc(16384,66));process.kill(process.pid,'SIGKILL');process.exit(92);
}
const root=fs.mkdtempSync(path.join(os.tmpdir(),'mhac-identity-retention-')),rows=[];
const short=Buffer.from('malformed rollback log!'),bad=Buffer.from('deliberately invalid SQLite container');assert.equal(short.length,23);
function setup(n){const base=path.join(root,n);fs.mkdirSync(base);const dir=path.join(base,'requester'),w=path.join(base,'witness');J.provision(dir,w,'shared',1,0);const j=J.open(dir,w);j.register(P.packet('ordered',1,'open',1),0);return {dir,w,current:path.join(dir,'current'),candidate:path.join(dir,'candidate'),snapshot:j.snapshot()};}
function saved(dir,name,bytes){return fs.readdirSync(dir).filter(n=>n.startsWith(name.replace(/-journal$/,'')+'.damaged-')).some(n=>{const f=path.join(dir,n,name);return fs.existsSync(f)&&fs.readFileSync(f).equals(bytes);});}
function killed(c){assert.equal(c.error,undefined);assert.ok(c.signal==='SIGKILL'||(process.platform==='win32'&&c.signal===null&&c.status!==null&&c.status!==0&&c.status!==92),JSON.stringify(c));}
try{
 for(const kind of ['hardlink','symlink']){
  const s=setup(kind),a=fs.readFileSync(s.current),b=fs.readFileSync(s.w);fs.unlinkSync(s.candidate);
  if(kind==='hardlink')fs.linkSync(s.current,s.candidate);else fs.symlinkSync(s.current,s.candidate,'file');
  assert.throws(()=>J.open(s.dir,s.w).allocate('1:0'),/no-witness-matching-state|not a regular file|aliased file/);
  assert.deepEqual(fs.readFileSync(s.current),a);assert.deepEqual(fs.readFileSync(s.w),b);
  rows.push({kind,target:'candidate/current',result:'refused; peer and witness unchanged'});
 }
 for(const target of ['current','candidate'])for(const cut of [false,true]){
  const s=setup(target+'-'+cut),f=s[target],peer=target==='current'?s.candidate:s.current;
  fs.writeFileSync(f,bad);fs.writeFileSync(f+'-journal',short);
  const a=fs.readFileSync(peer),b=fs.readFileSync(s.w);
  assert.throws(()=>S.read(f),/damaged short rollback journal/);
  assert.deepEqual(fs.readFileSync(f+'-journal'),short);
  if(cut){const c=spawnSync(process.execPath,[__filename,'repair-child',s.dir,s.w,target],{encoding:'utf8'});killed(c);assert.equal(c.stdout,'after-quarantine-file');assert.deepEqual(fs.readFileSync(peer),a);assert.deepEqual(fs.readFileSync(s.w),b);assert.ok(saved(s.dir,target,bad));assert.deepEqual(fs.readFileSync(f+'-journal'),short);}
  const j=J.open(s.dir,s.w);assert.deepEqual(j.snapshot(),s.snapshot);assert.equal(j.allocate('1:0'),1);assert.equal(j.snapshot().commit,2);assert.deepEqual(S.read(s.current),S.read(s.candidate));assert.ok(saved(s.dir,target,bad));assert.ok(saved(s.dir,target+'-journal',short));rows.push({target,cut,result:'both damaged files retained; recovered and advanced'});
 }
 {const s=setup('bad-witness'),a=fs.readFileSync(s.current),b=fs.readFileSync(s.candidate);fs.writeFileSync(s.w,bad);fs.writeFileSync(s.w+'-journal',short);assert.throws(()=>J.open(s.dir,s.w),/damaged short rollback journal/);assert.deepEqual(fs.readFileSync(s.w),bad);assert.deepEqual(fs.readFileSync(s.w+'-journal'),short);assert.deepEqual(fs.readFileSync(s.current),a);assert.deepEqual(fs.readFileSync(s.candidate),b);rows.push({target:'witness',result:'refused; no repair or evidence loss'});}
 {const f=path.join(root,'hot');S.init(f,Buffer.alloc(16384,65));const a=fs.readFileSync(f),c=spawnSync(process.execPath,[__filename,'hot-child',f],{encoding:'utf8'});killed(c);const journal=fs.readFileSync(f+'-journal');assert.ok(journal.length>512);assert.equal(journal.subarray(0,8).toString('hex'),'d9d505f920a163d7');assert.ok(!fs.readFileSync(f).equals(a));assert.deepEqual(S.read(f),Buffer.alloc(16384,65));assert.deepEqual(fs.readFileSync(f),a);rows.push({target:'hot rollback',bytes:journal.length,result:'actual changed pages rolled back byte-exact'});}
 console.log(JSON.stringify({node:process.version,platform:process.platform,sqlite:new DatabaseSync(':memory:').prepare('select sqlite_version() as v').get().v,rows},null,2));
}finally{fs.rmSync(root,{recursive:true,force:true});}
