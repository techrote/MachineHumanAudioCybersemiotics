'use strict';
// Refs #512. Closure feasibility only; not a substitute for the accepted file journal.
// SQLite 3.49.1 / Node 22.16.0 experimental API. Single writer. New sessions only.
const fs=require('node:fs'),path=require('node:path'),{DatabaseSync}=require('node:sqlite');
const LIMIT=16384;
function validate(b){if(!Buffer.isBuffer(b)||b.length<1||b.length>LIMIT)throw Error('size');return b;}
// Single-writer, static identity guard; refuse aliases before SQLite can mutate them.
function regular(f){const st=fs.lstatSync(f);if(!st.isFile())throw Error('not a regular file');if(st.nlink!==1)throw Error('aliased file');return st;}
// Static, single-writer only: check all SQLite sidecars before opening or creating.
function presentRegular(f){try{regular(f);return true;}catch(e){if(e.code==='ENOENT')return false;throw e;}}
function sidecars(f){return [f+'-journal',f+'-wal',f+'-shm'];}
function guardSidecars(f){for(const x of sidecars(f))presentRegular(x);}
// A nonempty journal shorter than its 28-byte header cannot be a hot rollback
// journal. For an invalid main header, do not let SQLite discard this evidence
// before the journal caller has a verified peer. Leave valid hot rollback alone.
function preserveShortJournal(f,st){let j;try{j=fs.lstatSync(f+'-journal');}catch(e){if(e.code==='ENOENT')return;throw e;}
 if(!j.isFile()||j.size===0||j.size>=28)return;
 if(st.size<100)throw Error('damaged short rollback journal');
 const h=Buffer.alloc(16),fd=fs.openSync(f,'r');let n;try{n=fs.readSync(fd,h,0,h.length,0);}finally{fs.closeSync(fd);}
 if(n!==16||!h.equals(Buffer.from('SQLite format 3\0')))throw Error('damaged short rollback journal');
}
function use(f,fn){const st=regular(f);guardSidecars(f);preserveShortJournal(f,st);const db=new DatabaseSync(f);try{
 const mode=db.prepare('PRAGMA journal_mode=PERSIST').get().journal_mode;
 db.exec('PRAGMA synchronous=FULL');
 if(mode!=='persist'||db.prepare('PRAGMA synchronous').get().synchronous!==2)throw Error('durability settings');
 return fn(db);
}finally{db.close();}}
function init(f,b){validate(b);guardSidecars(f);fs.closeSync(fs.openSync(f,'wx'));use(f,db=>{db.exec('BEGIN IMMEDIATE');try{db.exec('CREATE TABLE record (id INTEGER PRIMARY KEY CHECK(id=1), payload BLOB NOT NULL CHECK(length(payload) BETWEEN 1 AND 16384))');db.prepare('INSERT INTO record VALUES(1,?)').run(b);db.exec('COMMIT');}catch(e){try{db.exec('ROLLBACK');}catch{}throw e;}});}
function read(f){return use(f,db=>{const r=db.prepare("SELECT typeof(payload) AS kind, length(payload) AS size, CASE WHEN typeof(payload)='blob' AND length(payload) BETWEEN 1 AND 16384 THEN payload END AS payload FROM record WHERE id=1").get();if(!r)throw Error('missing record');if(r.kind!=='blob')throw Error('payload type');if(!Number.isInteger(r.size)||r.size<1||r.size>LIMIT)throw Error('size');if(!(r.payload instanceof Uint8Array)||r.payload.length!==r.size)throw Error('payload type');return validate(Buffer.from(r.payload));});}
function put(f,b){validate(b);use(f,db=>{db.exec('BEGIN IMMEDIATE');try{if(db.prepare('UPDATE record SET payload=? WHERE id=1').run(b).changes!==1)throw Error('missing record');db.exec('COMMIT');}catch(e){try{db.exec('ROLLBACK');}catch{}throw e;}});}
// Only the journal caller may replace current/candidate, after verifying the other
// record against the independent witness. Never use this for witness or reporter.
// Retain damaged containers and sidecars for inspection; do not mask I/O errors.
function repairable(e){return e.code==='ENOENT'||(e.code==='ERR_SQLITE_ERROR'&&([11,26].includes(e.errcode&255)||(e.errcode===1&&e.message==='no such table: record')))||e.message==='missing record'||e.message==='size'||e.message==='payload type'||e.message==='damaged short rollback journal';}
function replaceFromVerifiedPeer(f,b,cut=()=>{}){
 validate(b);let failed=false;
 try{read(f);}catch(e){if(!repairable(e))throw e;failed=true;}
 if(!failed){put(f,b);return;}
 // Under the single-writer contract, the peer remains untouched throughout.
 // A fresh quarantine directory avoids overwriting previous negative evidence.
 const files=[f,...sidecars(f)];
 const existing=files.filter(presentRegular);
 if(existing.length){const q=fs.mkdtempSync(path.join(path.dirname(f),path.basename(f)+'.damaged-'));for(const x of existing){fs.renameSync(x,path.join(q,path.basename(x)));cut('after-quarantine-file');}}
 cut('before-recreate');init(f,b);cut('after-recreate');
 if(!read(f).equals(b))throw Error('repair readback mismatch');
}
module.exports={init,read,put,replaceFromVerifiedPeer,LIMIT};
