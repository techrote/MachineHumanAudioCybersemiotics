'use strict';
// Refs #456 #512 #873. Replay-only persistence for the synthetic requester lab.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const readline=require('node:readline/promises'),m=require('./requester-scheduler.cjs');
const choices=['data-first','ack-first','reserve'],cases=['clean','data-loss','ack-loss','persistent-loss','interference','drift','interrupt','splice','noise','delayed','expiry','revision','forged','wrong-actor','replay','burst-data','burst-ack','burst-both','burst-clock','tone-conflict'];
const donor='6741e1ed0e76b245951e51885e35362a97bc7dd0',schema='mhac-requester-replay-v2';
const digest=x=>crypto.createHash('sha256').update(JSON.stringify(x)).digest('hex');
function prepare(root,dest){const b=fs.readFileSync(path.join(__dirname,'requester-scheduler.cjs'));assert.equal(crypto.createHash('sha1').update(`blob ${b.length}\0`).update(b).digest('hex'),donor);return m.prepare(root,dest);}
function validate(c){assert(c&&cases.includes(c.name)&&['base','fine'].includes(c.mode)&&[1,2].includes(c.source),'invalid scenario/mode/source');}
function start(dest,pins,c,checkpoint=null,sessionFactory=m.session){validate(c);const config={name:c.name,mode:c.mode,source:c.source},s=sessionFactory(dest,c.name,c.mode,c.source),steps=[],views=[];
  function step(p){assert(s.view()&&choices.includes(p),'invalid or finished step');const v=s.view();s.step(p);views.push(v);steps.push(p);return s.view();}
  function snapshot(){assert(s.view(),'completed sessions are not checkpoints');const record={schema,donor,pins:structuredClone(pins),config:{...config},steps:[...steps],observationDigest:digest([...views,s.view()])};return {...record,historyDigest:digest(record)};}
  if(checkpoint!==null){assert.equal(checkpoint.schema,schema,'unsupported checkpoint schema; use the frozen original kit for v1');assert.equal(checkpoint.donor,donor);assert.deepEqual(checkpoint.pins,pins);assert.deepEqual(checkpoint.config,config);assert(Array.isArray(checkpoint.steps)&&checkpoint.steps.length<10&&checkpoint.steps.every(p=>choices.includes(p)),'invalid checkpoint prefix');const {schema:version,donor:source,pins:locked,config:cfg,steps:history,observationDigest,historyDigest}=checkpoint;assert.equal(historyDigest,digest({schema:version,donor:source,pins:locked,config:cfg,steps:history,observationDigest}),'checkpoint history digest mismatch');for(const p of checkpoint.steps)step(p);assert.deepEqual(checkpoint,snapshot(),'checkpoint replay mismatch');}
  return {view:()=>s.view(),step,snapshot,finish:()=>s.finish(),...(s.slotCount?{slotCount:()=>s.slotCount(),slotWav:i=>s.slotWav(i)}:{})};
}
function load(file){const fd=fs.openSync(file,fs.constants.O_RDONLY|(fs.constants.O_NONBLOCK||0));try{assert(fs.fstatSync(fd).isFile(),'checkpoint must be a regular file');const b=Buffer.alloc(8193);let n=0;while(n<b.length){const k=fs.readSync(fd,b,n,b.length-n,null);if(!k)break;n+=k;}assert(n<=8192,'checkpoint exceeds 8 KiB');return JSON.parse(b.subarray(0,n).toString('utf8'));}finally{fs.closeSync(fd);}}
function persist(file,s){
  const bytes=Buffer.from(JSON.stringify(s.snapshot(),null,2)+'\n');
  // An already published byte-identical checkpoint is a successful save,
  // not a conflicting file. Verify the exact file after exclusive creation
  // or EEXIST; never overwrite a conflicting checkpoint or follow a link.
  publishExact(file,bytes);
}
// Completed CLI publication: mirror the HTTP publisher's exclusive, verified retry contract.
function readExact(file,size){
  const st=fs.lstatSync(file);if(!st.isFile()||st.size!==size)throw Error('file type or length mismatch');
  const fd=fs.openSync(file,fs.constants.O_RDONLY|(fs.constants.O_NONBLOCK||0)|(fs.constants.O_NOFOLLOW||0));
  try{const actual=fs.fstatSync(fd);if(!actual.isFile()||actual.size!==size)throw Error('file type or length mismatch');
    const bytes=Buffer.alloc(size);let n=0;while(n<size){const k=fs.readSync(fd,bytes,n,size-n,null);if(!k)throw Error('short read');n+=k;}
    const extra=Buffer.alloc(1);if(fs.readSync(fd,extra,0,1,null)!==0)throw Error('overlong read');return bytes;
  }finally{fs.closeSync(fd);}
}
// Stage verified bytes beside the target, then atomically publish without
// replacing an existing file. A failed/partial write cannot occupy the
// canonical checkpoint or export name. Requires same-filesystem hard links.
function publishExact(file,bytes){
  const verify=()=>{if(!readExact(file,bytes.length).equals(bytes))throw Error('conflicting publication '+file);};
  try{verify();return;}catch(e){if(e.code!=='ENOENT')throw e;}
  const dir=fs.mkdtempSync(path.join(path.dirname(file),'.mhac-publish-'));
  const tmp=path.join(dir,path.basename(file));
  try{
    fs.writeFileSync(tmp,bytes,{flag:'wx'});
    if(!readExact(tmp,bytes.length).equals(bytes))throw Error('staged publication verification failed');
    try{fs.linkSync(tmp,file);}catch(e){if(e.code!=='EEXIST')throw e;}
    verify();
  }finally{
    try{fs.unlinkSync(tmp);}catch(e){if(e.code!=='ENOENT')throw e;}
    fs.rmdirSync(dir);
  }
}
function expectedExports(dest,result,pins){
  const {pcm,...evaluation}=result.evaluator,wav=require(path.resolve(dest,'relay.cjs')).wav(pcm);
  const wavSha256=crypto.createHash('sha256').update(wav).digest('hex'),jsonBytes=obj=>Buffer.from(JSON.stringify(obj,null,2)+'\n');
  return {'requester.json':jsonBytes({...result.requester,pins}),'evaluator.json':jsonBytes({...evaluation,pins,wavSha256}),'session.wav':Buffer.from(wav)};
}
function ensureExports(out,payloads){
  const missing=[];
  for(const [name,bytes] of Object.entries(payloads)){
    const file=path.join(out,name);let st;
    try{st=fs.lstatSync(file);}catch(e){if(e.code!=='ENOENT')throw e;missing.push(name);continue;}
    if(!st.isFile()||!readExact(file,bytes.length).equals(bytes))throw Error('conflicting export '+name);
  }
  for(const name of missing)publishExact(path.join(out,name),payloads[name]);
  for(const [name,bytes] of Object.entries(payloads))if(!readExact(path.join(out,name),bytes.length).equals(bytes))throw Error('export verification failed '+name);
}
function preserveRecovery(out,recovery){
  const name='export-recovery-'+recovery.policy+'.json',file=path.join(out,name),bytes=Buffer.from(JSON.stringify(recovery.checkpoint,null,2)+'\n');
  try{publishExact(file,bytes);}catch{return false;}
  console.log('Recovery checkpoint: '+name+'; resume in a new output directory and choose '+recovery.policy+' for slot 10.');return true;
}
async function complete(out,dest,result,pins,input,recovery){
  const payloads=expectedExports(dest,result,pins);
  for(;;){try{ensureExports(out,payloads);return true;}catch(e){
    console.error('Completed session retained; export failed: '+e.message);
    if(!preserveRecovery(out,recovery))console.error('Recovery checkpoint unavailable or conflicting; keep this process running.');
    console.log('Move conflicting or partial exports aside, then r retry completed exports or q abandon (incomplete publication).');
    for(;;){const a=await input.next();if(a.done||a.value.trim()==='q')return false;if(a.value.trim()==='r')break;console.log('Invalid; r retry or q abandon.');}
  }}
}
async function main(){const [root,out,operation,...args]=process.argv.slice(2);assert(root&&out&&['start','resume'].includes(operation),'node resume-scheduler.cjs PINNED NEW_OUTPUT start SCENARIO base|fine 1|2 OR resume CHECKPOINT.json');assert.equal(args.length,operation==='start'?3:1);const cp=operation==='resume'?load(args[0]):null,c=cp?cp.config:{name:args[0],mode:args[1],source:Number(args[2])};validate(c);fs.mkdirSync(out);const dest=path.join(out,'staged'),pins=prepare(root,dest),s=start(dest,pins,c,cp);const rl=readline.createInterface({input:process.stdin,output:process.stdout}),input=rl[Symbol.asyncIterator]();let recovery=null;try{while(s.view()){console.log(JSON.stringify(s.view()));console.log('1 data-first, 2 ACK-first, 3 reserve, a local suggestion, s save and exit, q abandon. Public ACK is not proof of delivery.');const a=await input.next();if(a.done||a.value.trim()==='q')return;const key=a.value.trim();if(key==='s'){try{persist(path.join(out,'checkpoint.json'),s);}catch(e){console.error('Checkpoint save failed; session remains active. Move the conflicting checkpoint aside or restore writable storage, then retry save. '+e.message);continue;}console.log('Saved incomplete session; no completion receipt.');return;}const p=key==='a'?m.suggest(s.view()):choices[['1','2','3'].indexOf(key)];if(p){if(s.view().slot===9)recovery={checkpoint:s.snapshot(),policy:p};s.step(p);}else console.log('Invalid; unchanged.');}if(!await complete(out,dest,s.finish(),pins,input,recovery)){console.error('Completed exports not verified.');process.exitCode=1;return;}console.log('Completed. Evaluator evidence is not requester knowledge.');}finally{rl.close();}}
module.exports={prepare,start,load,persist};
if(require.main===module)main().catch(e=>{console.error(e);process.exitCode=1;});
