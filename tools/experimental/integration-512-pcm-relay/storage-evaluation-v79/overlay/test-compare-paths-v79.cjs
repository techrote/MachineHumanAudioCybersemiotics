'use strict';
// Refs #512. Cross-platform storage-path regression; no Windows execution claim.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),assert=require('node:assert/strict');
const {compare}=require('./compare-v79.cjs');
const fixtures=process.argv[2]||'scenarios78-results',root=fs.mkdtempSync(path.join(os.tmpdir(),'mhac79-paths-'));
let checks=0;const eq=(a,b)=>{assert.deepEqual(a,b);checks++;},reject=(f,r)=>{assert.throws(f,r);checks++;};
try{
 const left=path.join(fixtures,'repair-knowledge'),right=path.join(fixtures,'repair-effects'),win=path.join(root,'opposite separator style');
 fs.cpSync(right,win,{recursive:true});const file=path.join(win,'session.json'),s=JSON.parse(fs.readFileSync(file));
 // Flip each separator instead of unconditionally converting to Windows style.
 // Native Windows fixture paths already contain backslashes.
 const priorPaths=s.recordings.map(w=>w.relative);
 for(const w of s.recordings)w.relative=w.relative.replace(/[\\/]/g,c=>c==='/'?'\\':'/');
 eq(s.recordings.some((w,i)=>w.relative!==priorPaths[i]),true);
 fs.writeFileSync(file,JSON.stringify(s,null,2)+'\n');
 const original=compare(left,right,path.join(root,'baseline')),mixed=compare(left,win,path.join(root,'mixed'));
 eq(mixed.commonRecordedSlots,7);eq(mixed.match,original.match);
 eq(mixed.left,original.left);eq({...mixed.right,stateHash:original.right.stateHash},original.right);
 // The raw capture digest must still reflect the original serialized input.
 eq(mixed.right.stateHash===original.right.stateHash,false);
 eq(fs.readFileSync(path.join(root,'mixed','comparison.html')),fs.readFileSync(path.join(root,'baseline','comparison.html')));
 const reversed=compare(win,left,path.join(root,'reverse'));eq(reversed.commonRecordedSlots,7);
 s.recordings[0].channel='clean';fs.writeFileSync(file,JSON.stringify(s));
 reject(()=>compare(left,win,path.join(root,'different-channel')),/not a matched/);
 s.recordings[0].channel='erase';s.recordings[0].relative='different\\1-forward.wav';fs.writeFileSync(file,JSON.stringify(s));
 reject(()=>compare(left,win,path.join(root,'different-path')),/not a matched/);
 console.log('PASS',checks,'portable path separator checks');
}finally{fs.rmSync(root,{recursive:true,force:true});}
