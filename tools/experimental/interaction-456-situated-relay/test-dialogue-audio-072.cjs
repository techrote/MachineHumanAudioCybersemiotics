'use strict';
// Refs #456: replay integrity, not physical playback qualification.
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),assert=require('node:assert/strict'),{once}=require('node:events');
const {desk,serve}=require('./dialogue-072.cjs');
(async()=>{const root=fs.mkdtempSync(path.join(os.tmpdir(),'mhac072-replay-'));const session=path.join(root,'session with spaces');let server,n=0;
 const eq=(a,b)=>{assert.deepEqual(a,b);n++;};
 try{const d=desk(session);d.action({type:'send',op:'observe',id:23,seq:1,prev:0,loss:'clean'});const trace=fs.readFileSync(path.join(session,'dialogue.json'));server=serve(session,0);await once(server,'listening');const url=`http://127.0.0.1:${server.address().port}/audio/1/`;
 const get=async kind=>{const r=await fetch(url+kind);return {status:r.status,type:r.headers.get('content-type'),body:Buffer.from(await r.arrayBuffer())};};
 for(const kind of ['tx','rx','cue']){const file=path.join(session,'01-'+kind+'.wav'),original=fs.readFileSync(file),good=await get(kind);eq(good.status,200);eq(good.body,original);const altered=Buffer.from(original);altered[44]^=1;fs.writeFileSync(file,altered);const wrong=await get(kind);eq(wrong.status,400);eq(wrong.type,'application/json');eq(JSON.parse(wrong.body).error,'Recording integrity mismatch');fs.writeFileSync(file,original.subarray(0,-2));eq((await get(kind)).status,400);fs.unlinkSync(file);eq((await get(kind)).status,400);fs.writeFileSync(file,original);eq((await get(kind)).body,original);}
 eq(fs.readFileSync(path.join(session,'dialogue.json')),trace);console.log('PASS',n,'replay integrity checks');
 }finally{if(server)await new Promise(r=>server.close(r));fs.rmSync(root,{recursive:true,force:true});}})().catch(e=>{console.error(e);process.exitCode=1;});
