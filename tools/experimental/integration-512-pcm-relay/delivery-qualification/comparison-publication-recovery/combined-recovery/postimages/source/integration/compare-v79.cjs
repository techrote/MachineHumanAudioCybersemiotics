'use strict';
// Refs #512. Read-only capture and matched comparison of synthetic v78 sessions.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const pin='be6d4b1ebad442a972b267ce8adb7c39effbe862';
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const json=x=>JSON.stringify(x,null,2)+'\n';
const check=(ok,msg)=>{if(!ok)throw Error(msg);};
const same=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const name=(r,i)=>`${i}-${r.direction}.wav`;
// A failed capture/comparison must not occupy the intended fresh output.
// Publish a complete sibling directory by rename, under the single-writer
// contract. No concurrent external directory changes or power-loss guarantee.
function fresh(dest){
 try{fs.lstatSync(dest);}catch(e){if(e.code==='ENOENT')return;throw e;}
 throw Error('fresh output directory required');
}
function publish(dest,entries){
 dest=path.resolve(dest);fresh(dest);
 const stage=fs.mkdtempSync(path.join(path.dirname(dest),'.mhac-comparison-'));
 let committed=false;
 try{
  for(const [name,bytes] of entries){
   const file=path.join(stage,name),expected=Buffer.from(bytes);
   fs.writeFileSync(file,expected,{flag:'wx'});
   check(fs.readFileSync(file).equals(expected),'staged output mismatch '+name);
  }
  fresh(dest);fs.renameSync(stage,dest);committed=true;
 }finally{if(!committed)fs.rmSync(stage,{recursive:true,force:true});}
}
// Reuse the existing metadata limit before requesting or allocating PCM.
function wavLength(v){
 check(['forward','return'].includes(v.direction)&&Number.isSafeInteger(v.samples)&&v.samples>=0&&v.samples<=200000&&Number.isSafeInteger(v.wireSamples)&&v.wireSamples>=0&&v.wireSamples<=v.samples,'recording metadata');
 return 44+2*v.samples;
}
async function readExactAudio(response,expected){
 check(response.body,'missing WAV body');
 const reader=response.body.getReader(),bytes=Buffer.alloc(expected);
 let n=0,complete=false;
 try{
  for(;;){
   const {done,value}=await reader.read();
   if(done)break;
   check(value.byteLength<=expected-n,'HTTP WAV exceeds declared length');
   bytes.set(value,n);n+=value.byteLength;
  }
  check(n===expected,'HTTP WAV truncated');complete=true;return bytes;
 }finally{
  if(!complete)try{await reader.cancel();}catch{} // preserve original failure
  reader.releaseLock();
 }
}
// WAV metadata already bounds the permitted file length. Reject special files
// and mismatched sizes before allocating or reading an unbounded input.
function readWav(file,expected){
 const info=fs.statSync(file);
 check(info.isFile()&&info.size===expected,'WAV file type/length '+file);
 const fd=fs.openSync(file,fs.constants.O_RDONLY|(fs.constants.O_NONBLOCK||0));
 try{
  const opened=fs.fstatSync(fd);
  check(opened.isFile()&&opened.size===expected,'WAV file type/length '+file);
  const bytes=Buffer.alloc(expected);let n=0;
  while(n<expected){const got=fs.readSync(fd,bytes,n,expected-n,null);check(got>0,'WAV truncated '+file);n+=got;}
  check(fs.readSync(fd,Buffer.alloc(1),0,1,null)===0,'WAV trailing data '+file);
  return bytes;
 }finally{fs.closeSync(fd);}
}
function inspect(s,read){
 const a=s.scheduler,r=s.endpoints?.requester,w=s.endpoints?.reporter?.semantic?.world;
 check(s.initialized&&a?.schema===74&&r&&w&&Array.isArray(s.recordings),'v78 initialized state required');
 check(Number.isSafeInteger(a.budget)&&Number.isSafeInteger(a.spent)&&a.spent>=0&&a.spent<=a.budget,'invalid budget');
 check(s.recordings.length<=64,'recording limit');
 const clips=s.recordings.map((v,i)=>{
  const expected=wavLength(v);
  const b=read(name(v,i),i,expected);check(b.length===expected&&sha(b)===v.sha256,'WAV length/hash '+i);
  check(b.toString('ascii',0,4)==='RIFF'&&b.toString('ascii',8,16)==='WAVEfmt '&&b.readUInt32LE(4)===b.length-8&&b.readUInt32LE(16)===16&&b.readUInt16LE(20)===1&&b.readUInt16LE(22)===1&&b.readUInt32LE(24)===16000&&b.readUInt32LE(28)===32000&&b.readUInt16LE(32)===2&&b.readUInt16LE(34)===16&&b.toString('ascii',36,40)==='data'&&b.readUInt32LE(40)===b.length-44,'WAV format '+i);
  return {meta:v,bytes:b};
 });
 const offers=r.offers.map(o=>({p:o.p,g:o.g}));
 const jobs=a.jobs.map(j=>({id:j.id,action:j.action,priority:j.priority,plan:j.plan}));
 const evidence=r.offers.map(o=>({id:`${o.p.source}:${o.g}`,evidence:o.evidence??null,pending:o.pending??null}));
 const recorded=clips.reduce((n,c)=>n+c.meta.wireSamples,0);
 return {offers,jobs,clips,summary:{policy:a.policy,budget:a.budget,charged:a.spent,recordedWireSamples:recorded,ordered:w.tape.length,events:w.events.length,evidence,queued:a.jobs.filter(j=>j.status==='queued').length,pendingReservation:!!a.pending,pendingDeliveries:r.delivery.length}};
}
async function capture(url,dest){
 const u=new URL(url);check(u.protocol==='http:'&&u.hostname==='127.0.0.1'&&u.port&&u.pathname==='/'&&!u.search&&!u.hash&&!u.username&&!u.password,'explicit loopback URL required');
 fresh(dest);
 const get=async(route,headers={})=>{const r=await fetch(new URL(route,u),{headers,redirect:'error',signal:AbortSignal.timeout(10000)});check(r.ok,'HTTP '+r.status);return r;};
 const html=await(await get('/')).text(),token=html.match(/const token='([a-f0-9]{48})'/)?.[1];check(token,'v78 token missing');
 const headers={'X-MHAC-Token':token},s=await(await get('/state',headers)).json();check(s.initialized&&Array.isArray(s.recordings)&&s.recordings.length<=64,'initialized bounded session required');
 const lengths=s.recordings.map(wavLength);
 const bytes=[];for(let i=0;i<lengths.length;i++)bytes.push(await readExactAudio(await get('/audio/'+i,headers),lengths[i]));
 inspect(s,(_,i)=>bytes[i]);check(same(s,await(await get('/state',headers)).json()),'state changed during capture; retry when idle');
 publish(dest,[['session.json',json(s)],...bytes.map((b,i)=>[name(s.recordings[i],i),b])]);return {recordings:bytes.length,stateHash:sha(Buffer.from(json(s)))};
}
function compare(left,right,dest){
 fresh(dest);
 const load=d=>{const b=fs.readFileSync(path.join(d,'session.json'));return {...inspect(JSON.parse(b),(n,i,expected)=>readWav(path.join(d,n),expected)),stateHash:sha(b)};};
 const a=load(left),b=load(right);check(same(a.offers,b.offers)&&a.summary.budget===b.summary.budget,'unmatched offers or budget');
 const arbitration=a.offers.length===3&&a.summary.budget===154880&&same(a.jobs,b.jobs)&&a.jobs.length===3;
 const repair=a.offers.length===4&&a.summary.budget===739968&&a.summary.policy==='dependency'&&b.summary.policy==='dependency'&&a.jobs.length>=5&&b.jobs.length>=5&&same(a.jobs.slice(0,5),b.jobs.slice(0,5));
 // Only the storage path separator is platform-dependent; retain all PCM and channel metadata.
 const portableMeta=m=>({...m,relative:typeof m.relative==='string'?m.relative.replaceAll('\\','/'):m.relative});
 let common=0;while(common<Math.min(a.clips.length,b.clips.length)&&same(portableMeta(a.clips[common].meta),portableMeta(b.clips[common].meta)))common++;
 check(arbitration||(repair&&common>=7),'not a matched preset comparison');
 const result={schema:'mhac-comparison-v79',expectedSource:pin,match:arbitration?'arbitration-offers-and-jobs':'repair-common-prefix',commonRecordedSlots:common,sharedOffers:a.offers,left:{stateHash:a.stateHash,...a.summary},right:{stateHash:b.stateHash,...b.summary},limitations:'Self-reported synthetic state; WAV bytes verified against supplied hashes, not independently decoded. Recorded wire samples and conservative charges are distinct. Job order is enqueue order, not transmission chronology. No human or physical evidence.'};
 const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const panel=(label,x)=>`<section><h2>${label}</h2><p>${esc(x.summary.policy)} · ${(x.summary.charged/16000).toFixed(3)} s charged · ${(x.summary.recordedWireSamples/16000).toFixed(3)} s recorded wire</p><h3>Evaluator only</h3><p>${x.summary.ordered} ordered effects · ${x.summary.events} events</p><h3>Requester evidence</h3><pre>${esc(json(x.summary.evidence))}</pre><p>${x.summary.queued} queued · ${x.summary.pendingDeliveries} pending deliveries · reservation ${x.summary.pendingReservation?'pending':'none'}</p><h3>Recorded PCM (enqueue order)</h3>${x.clips.map((c,i)=>`<details><summary>${i}: job ${esc(c.meta.job)} / ${esc(c.meta.direction)} / ${esc(c.meta.channel)} / ${(c.meta.wireSamples/16000).toFixed(3)} s wire</summary><audio controls preload="none" src="data:audio/wav;base64,${c.bytes.toString('base64')}"></audio><p>SHA256 ${esc(c.meta.sha256)}</p></details>`).join('')}</section>`;
 const html=`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MHAC v79 comparison</title><style>body{font:16px system-ui;background:#101820;color:#e6edf3;margin:2rem}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:1rem}section{background:#20303b;padding:1rem;border-radius:12px;min-width:0}pre{white-space:pre-wrap;overflow-wrap:anywhere}details{padding:.5rem;border-top:1px solid #52616b}audio{max-width:100%}p{overflow-wrap:anywhere}</style><h1>MHAC comparative session desk</h1><p>${esc(result.match)} · ${common} identical initial recorded slots · shared budget ${(a.summary.budget/16000).toFixed(3)} s</p><p>${esc(result.limitations)} Start with low device volume; playback is manual.</p><main>${panel('Session A',a)}${panel('Session B',b)}</main><script>document.querySelectorAll('audio').forEach(a=>{a.volume=.12;a.addEventListener('play',()=>document.querySelectorAll('audio').forEach(b=>{if(b!==a)b.pause()}))})</script></html>`;
 publish(dest,[['comparison.json',json(result)],['comparison.html',html]]);return result;
}
module.exports={capture,compare};
if(require.main===module)(async()=>{const [op,...args]=process.argv.slice(2);check((op==='capture'&&args.length===2)||(op==='compare'&&args.length===3),'usage: capture URL NEW_DIR | compare A B NEW_DIR');console.log(json(await (op==='capture'?capture(...args):compare(...args))));})().catch(e=>{console.error(e.message);process.exitCode=1;});
