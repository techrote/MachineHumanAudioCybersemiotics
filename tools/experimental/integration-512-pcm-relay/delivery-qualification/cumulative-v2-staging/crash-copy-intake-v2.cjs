'use strict';
// Refs #512/#456. Quiescent copies only; never recover, unlock or launch.
const fs=require('node:fs'),p=require('node:path'),c=require('node:crypto');
const sha=b=>c.createHash('sha256').update(b).digest('hex');
const diagnosticPin='5ee7773948f32b76eabf68a6313f8d562d6e3456d64af2cec21613873a530a9b';
const need=(v,m)=>{if(!v)throw Error(m);};
function ordinary(s){return !s.isSymbolicLink()&&s.isFile()&&s.nlink===1;}
function inventory(kind,root){
 need(['integration','interaction'].includes(kind),'laboratory');root=p.resolve(root);
 const entries=[],waves=[];let bytes=0;
 function add(f,key,s){
  need(entries.length<4096,'entry bound');
  if(s.isDirectory()){entries.push({path:key,kind:'directory'});return;}
  need(ordinary(s)&&s.size<=32*1024*1024&&bytes+s.size<=128*1024*1024,'nonordinary or oversized: '+key);
  const b=fs.readFileSync(f),after=fs.lstatSync(f);
  need(ordinary(after)&&b.length===s.size&&after.size===s.size&&after.mtimeMs===s.mtimeMs&&after.ino===s.ino&&after.dev===s.dev,'changed: '+key);
  bytes+=b.length;entries.push({path:key,kind:'file',bytes:b.length,sha256:sha(b)});
  if(key.endsWith('.wav')&&!(b.length>=44&&b.toString('ascii',0,4)==='RIFF'&&b.toString('ascii',8,16)==='WAVEfmt '&&b.readUInt32LE(4)===b.length-8&&b.readUInt32LE(16)===16&&b.readUInt16LE(20)===1&&b.readUInt16LE(22)===1&&b.readUInt32LE(24)===16000&&b.readUInt32LE(28)===32000&&b.readUInt16LE(32)===2&&b.readUInt16LE(34)===16&&b.toString('ascii',36,40)==='data'&&b.readUInt32LE(40)===b.length-44&&(b.length-44)%2===0))waves.push(key);
 }
 function walk(f,key,depth){
  need(depth<=16,'depth bound');const s=fs.lstatSync(f);need(!s.isSymbolicLink(),'link refused: '+key);add(f,key,s);
  if(s.isDirectory())for(const n of fs.readdirSync(f).sort())walk(p.join(f,n),key+'/'+n,depth+1);
 }
 need(fs.lstatSync(root).isDirectory()&&!fs.lstatSync(root).isSymbolicLink(),'ordinary session directory required');walk(root,'session',0);
 const lock=root+(kind==='integration'?'.live75.lock':'.dialogue072.lock');
 try{const s=fs.lstatSync(lock);need(ordinary(s),'nonordinary lock');add(lock,'sibling-lock',s);}catch(e){if(e.code!=='ENOENT')throw e;}
 return {entries,waves};
}
function capture(kind,root){
 const source=p.join(__dirname,'diagnose-crash-v2.cjs');need(sha(fs.readFileSync(source))===diagnosticPin,'diagnostic source pin mismatch');
 const before=inventory(kind,root),diagnosis=require(source).inspect(kind,root),after=inventory(kind,root);
 need(JSON.stringify(before)===JSON.stringify(after),'copy changed during diagnostic');
 const files=Object.fromEntries(before.entries.filter(x=>x.kind==='file'&&x.path.startsWith('session/')).map(x=>[x.path.slice(8),{bytes:x.bytes,sha256:x.sha256}]));
 need(JSON.stringify(files)===JSON.stringify(diagnosis.inventory),'diagnostic inventory mismatch');
 need(diagnosis.lockPresent===before.entries.some(x=>x.path==='sibling-lock'),'lock changed during diagnostic');
 const concerns=before.waves.map(x=>'noncanonical-16k-mono-pcm:'+x);
 return {schema:'mhac-crash-copy-intake-v2',laboratory:kind,diagnosticSourceSha256:diagnosticPin,entries:before.entries,diagnosis,additionalConcerns:concerns,disposition:concerns.length?'INTEGRITY_CONCERNS_HOLD':diagnosis.disposition,limitations:['Quiescent copy required; repeated reads are not an atomic snapshot.','Digest proves byte correspondence to supplied receipt, not origin or authenticity.','No recovery, unlock, retransmission, SQLite open, or Windows/physical qualification.']};
}
function bytes(kind,root){return Buffer.from(JSON.stringify(capture(kind,root),null,2)+'\n');}
function verify(kind,root,receipt,digest){
 need(/^[0-9a-f]{64}$/.test(digest),'external SHA256 required');const s=fs.lstatSync(receipt);need(ordinary(s)&&s.size<=8*1024*1024,'ordinary bounded receipt required');
 const expected=fs.readFileSync(receipt);need(sha(expected)===digest,'receipt digest mismatch');
 need(bytes(kind,root).equals(expected),'copy or diagnostic receipt mismatch');return {result:'COPY_MATCH_HOLD',receiptSha256:digest};
}
module.exports={capture,bytes,verify};
if(require.main===module){try{const [mode,kind,root,receipt,digest]=process.argv.slice(2);if(mode==='capture'&&process.argv.length===5)process.stdout.write(bytes(kind,root));else if(mode==='verify'&&process.argv.length===7)console.log(JSON.stringify(verify(kind,root,receipt,digest)));else throw Error('Usage: capture KIND SESSION_COPY | verify KIND SESSION_COPY RECEIPT EXTERNAL_SHA256');}catch(e){console.error(e.message);process.exitCode=2;}}
