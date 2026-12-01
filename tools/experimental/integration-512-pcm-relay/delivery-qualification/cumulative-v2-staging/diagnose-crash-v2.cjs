'use strict';
// Refs #512/#456. Inspect a quiescent COPY only; never start runtime or recover locks.
const fs=require('node:fs'),p=require('node:path'),c=require('node:crypto');
const hash=b=>c.createHash('sha256').update(b).digest('hex');
const nat=x=>Number.isSafeInteger(x)&&x>=0;
function inspect(kind,root){
 if(!['integration','interaction'].includes(kind))throw Error('unknown laboratory');
 root=p.resolve(root);const files=new Map(),flags=[],bad=[],referenced=new Set();let total=0;
 function walk(d,prefix=''){
  const ds=fs.lstatSync(d);if(!ds.isDirectory()||ds.isSymbolicLink())throw Error('not an ordinary directory: '+prefix);
  for(const e of fs.readdirSync(d).sort()){
   const key=prefix+e,f=p.join(d,e),s=fs.lstatSync(f);
   if(s.isSymbolicLink())throw Error('symlink refused: '+key);
   if(s.isDirectory()){walk(f,key+'/');continue;}
   if(!s.isFile()||s.size>32*1024*1024||total+s.size>128*1024*1024||files.size>=2048)throw Error('unsupported or oversized inventory: '+key);
   const b=fs.readFileSync(f);if(b.length!==s.size)throw Error('inventory changed: '+key);total+=b.length;files.set(key,b);
  }
 }
 walk(root);
 const lockPath=root+(kind==='integration'?'.live75.lock':'.dialogue072.lock');let lock=false;
 try{const s=fs.lstatSync(lockPath);if(!s.isFile()||s.isSymbolicLink())throw Error('nonordinary lock');lock=true;}catch(e){if(e.code!=='ENOENT')throw e;}
 const get=(key,required=true)=>{if(!files.has(key)){if(required)bad.push('missing:'+key);return null;}try{return JSON.parse(files.get(key).toString('utf8'));}catch{bad.push('malformed:'+key);return null;}};
 const stage=key=>{if(files.has(key)){let parsed=true;try{JSON.parse(files.get(key).toString('utf8'));}catch{parsed=false;}flags.push({kind:'unpublished-file',file:key,parseable:parsed});}};
 const wav=(key,meta)=>{referenced.add(key);const b=files.get(key);if(!b||!meta||!nat(meta.samples)||b.length!==44+2*meta.samples||hash(b)!==meta.sha256)bad.push('recording-mismatch:'+key);};
 const waveShape=b=>b.length>=44&&b.toString('ascii',0,4)==='RIFF'&&b.toString('ascii',8,16)==='WAVEfmt '&&b.toString('ascii',36,40)==='data'&&b.readUInt32LE(4)+8===b.length&&b.readUInt32LE(40)+44===b.length&&b.readUInt32LE(40)%2===0;
 let state={};
 if(kind==='integration'){
  const s=get('airtime.json');stage('airtime.json.stage');
  if(!s||s.schema!==74||!nat(s.spent)||!nat(s.budget)||s.spent>s.budget||!Array.isArray(s.jobs)||s.jobs.length>8)bad.push('invalid-scheduler');
  else{
   let charged=0,attempts=0;const dirs=new Set(),jobs=new Set();
   for(const j of s.jobs){if(!j||!nat(j.n)||j.n===0||jobs.has(j.n)||!Array.isArray(j.attempts)||j.attempts.length>3||j.cursor!==j.attempts.length){bad.push('invalid-job');continue;}jobs.add(j.n);
    for(const [i,a] of j.attempts.entries()){attempts++;if(!a||!nat(a.charged)||a.index!==i){bad.push('invalid-attempt');continue;}charged+=a.charged;
     const dir=`job-${j.n}-attempt-${i+1}`;if(a.trace===null&&a.status==='interrupted-unknown'){flags.push({kind:'recorded-unknown-attempt',dir});continue;}
     dirs.add(dir);if(a.trace!==dir+'/trace.json'){bad.push('invalid-trace-reference:'+dir);continue;}const t=get(a.trace);
     if(!t||t.schema!=='mhac-session-v72'||t.wireSamples!==a.charged||!Array.isArray(t.attempts)){bad.push('invalid-trace:'+dir);continue;}
     for(const [k,x] of t.attempts.entries()){for(const [field,suffix] of [['forward','forward'],['return','return']]){const m=x?.[field];if(field==='return'&&!m)continue;const name=`${k+1}-${suffix}.wav`;if(m?.file!==name)bad.push('invalid-wave-reference:'+dir+'/'+name);else wav(dir+'/'+name,m);}}
    }
   }
   let reserved=0;if(s.pending!==null){const q=s.pending,j=s.jobs.find(x=>x?.n===q?.n);if(!j||!nat(q.reserved)||q.reserved!==(j.action==='data'?77440:169216)||q.out!==`job-${j.n}-attempt-${j.cursor+1}`)bad.push('invalid-reservation');else{reserved=q.reserved;flags.push({kind:'pending-reservation',samples:reserved,outputPresent:files.has(q.out+'/trace.json')});}}
   if(charged+reserved!==s.spent)bad.push('acoustic-accounting-mismatch');
   state={spent:s.spent,budget:s.budget,attempts,reserved};
  }
  flags.push({kind:'opaque-sqlite-endpoints-not-opened'});
 }else{
  const trace=get('dialogue.json');stage('dialogue.json.tmp');
  if(!Array.isArray(trace)||trace.length>64)bad.push('invalid-dialogue');
  else{
   for(const [i,row] of trace.entries()){if(!row||row.n!==i+1||!nat(row.requesterGen)||!nat(row.reporterGen)||!row.wavs||typeof row.wavs!=='object'||!row.wavs.cue){bad.push('invalid-dialogue-row:'+i);continue;}for(const [name,m] of Object.entries(row.wavs)){if(!['tx','rx','cue'].includes(name))bad.push('invalid-recording-name:'+name);else wav(String(i+1).padStart(2,'0')+'-'+name+'.wav',m);}}
   const last=trace.at(-1);state={trace:trace.length};
   for(const [role,field] of [['requester','requesterGen'],['reporter','reporterGen']]){
    stage(role+'/witness.tmp');stage(role+'/state.tmp');stage(role+'/stage.tmp');const w=get(role+'/witness');let matched=false;
    if(w&&nat(w.gen)){for(const name of ['state','stage']){const key=role+'/'+name;if(!files.has(key))continue;try{const s=JSON.parse(files.get(key));if(s?.schema===71&&s.role===role&&s.gen===w.gen&&hash(JSON.stringify(s))===w.hash)matched=true;}catch{}}
     state[role]=w.gen;if(w.gen!==(last?.[field]??0))flags.push({kind:'endpoint-trace-generation-mismatch',role,witness:w.gen,trace:last?.[field]??0});
    }if(!matched)bad.push('no-witness-matching-state:'+role);
   }
  }
 }
 for(const [key,b] of files)if(key.endsWith('.wav')){if(!waveShape(b))bad.push('invalid-wave-shape:'+key);if(!referenced.has(key))flags.push({kind:'unreferenced-recording',file:key});}
 const unresolved=flags.some(x=>x.kind!=='opaque-sqlite-endpoints-not-opened');
 return {schema:'mhac-crash-diagnostic-v2',laboratory:kind,disposition:bad.length?'INTEGRITY_CONCERNS_HOLD':unresolved?'UNRESOLVED_PERSISTENCE_HOLD':'VISIBLE_RECORDS_CONSISTENT_HOLD',lockPresent:lock,state,flags,concerns:bad,inventory:Object.fromEntries([...files].map(([k,b])=>[k,{bytes:b.length,sha256:hash(b)}])),limitations:['Quiescent copy required; lock presence does not establish owner liveness.','No inference of acknowledgement, execution, rollback, safe resume or physical durability.','No SQLite recovery, session mutation, lock removal or replay.']};
}
module.exports={inspect};
if(require.main===module){try{if(process.argv.length!==4)throw Error('Usage: node diagnose-crash-v2.cjs integration|interaction QUIESCENT_SESSION_COPY');console.log(JSON.stringify(inspect(process.argv[2],process.argv[3]),null,2));}catch(e){console.error(e.message);process.exitCode=2;}}
