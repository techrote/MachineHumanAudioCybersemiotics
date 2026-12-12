'use strict';
// Changed entry point: actual child processes, HTTP/PCM and save/resume.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),assert=require('node:assert/strict'),crypto=require('node:crypto'),{spawn,spawnSync}=require('node:child_process');
const out=path.resolve(process.argv[2]);fs.mkdirSync(out,{recursive:true});
const launch=path.join(__dirname,'launch.cjs'),plan=['reserve','data-first','ack-first','reserve','data-first','ack-first','reserve','ack-first','data-first','reserve'];
const hash=b=>crypto.createHash('sha256').update(b).digest('hex'),delay=ms=>new Promise(r=>setTimeout(r,ms));
async function run(args,label,fn){
 const child=spawn(process.execPath,[launch,'requester',...args],{cwd:out,stdio:['pipe','pipe','pipe'],windowsHide:true});
 let stdout='',stderr='',exit=null,spawnError=null;
 child.stdout.on('data',b=>stdout+=b);child.stderr.on('data',b=>stderr+=b);child.on('error',e=>spawnError=e);child.on('exit',(code,signal)=>exit={code,signal});
 try{
  for(let i=0;i<1200&&!/http:\/\/127\.0\.0\.1:\d+\//.test(stdout);i++){if(spawnError||exit)throw Error('launcher exited before ready: '+stderr);await delay(100);}
  const u=stdout.match(/http:\/\/127\.0\.0\.1:\d+\//)?.[0],session=stdout.match(/Session: ([^\r\n]+)/)?.[1];assert(u&&session,'launcher not ready');
  const get=async p=>{const r=await fetch(new URL(p,u),{signal:AbortSignal.timeout(120000)});assert.equal(r.status,200,p);return Buffer.from(await r.arrayBuffer());};
  const post=async(p,obj,want=200)=>{const r=await fetch(new URL(p,u),{method:'POST',headers:{Origin:new URL(u).origin,'Content-Type':'application/json'},body:JSON.stringify(obj),signal:AbortSignal.timeout(120000)});assert.equal(r.status,want,p);return r.json();};
  const result=await fn({get,post,session});child.stdin.end('stop\n');for(let i=0;i<300&&!exit;i++)await delay(100);assert.deepEqual(exit,{code:0,signal:null},'clean stop');return result;
 }finally{if(!exit)child.kill();fs.writeFileSync(path.join(out,label+'.stdout.txt'),stdout);fs.writeFileSync(path.join(out,label+'.stderr.txt'),stderr);}
}
(async()=>{
 const tamper=fs.mkdtempSync(path.join(os.tmpdir(),'mhac-requester-tamper-'));
 try{
  for(const n of ['launch.cjs','launch-requester.cjs'])fs.copyFileSync(path.join(__dirname,n),path.join(tamper,n));
  fs.mkdirSync(path.join(tamper,'source'));fs.cpSync(path.join(__dirname,'source','requester'),path.join(tamper,'source','requester'),{recursive:true});
  const file=path.join(tamper,'source','requester','requester-web.cjs'),original=fs.readFileSync(file),records=[];
  function refuse(label){
   const r=spawnSync(process.execPath,[path.join(tamper,'launch.cjs'),'requester','--new','delayed','fine','2'],{encoding:'utf8',timeout:5000});
   assert.equal(r.error,undefined,label);assert.equal(r.status,1,label);assert.match(r.stderr,/Requester source mismatch/);assert(!fs.existsSync(path.join(tamper,'Runs')));records.push(label+': '+r.stderr.trim());
  }
  fs.appendFileSync(file,'\n// changed\n');refuse('oversized');
  const bad=Buffer.from(original);bad[0]^=1;fs.writeFileSync(file,bad);refuse('same-length corruption');
  fs.unlinkSync(file);fs.mkdirSync(file);refuse('directory');fs.rmdirSync(file);
  if(process.platform==='linux'){
   const fifo=spawnSync('mkfifo',[file],{encoding:'utf8'});assert.equal(fifo.status,0);refuse('FIFO without writer');fs.unlinkSync(file);
   const retained=file+'.retained';fs.writeFileSync(retained,original);fs.symlinkSync(retained,file);refuse('symbolic link');assert.deepEqual(fs.readFileSync(retained),original);fs.unlinkSync(file);
  }
  fs.writeFileSync(path.join(out,'tamper-refusal.txt'),records.join('\n')+'\n');
 }finally{fs.rmSync(tamper,{recursive:true,force:true});}
 const first=await run(['--new','delayed','fine','2'],'fresh',async({get,post,session})=>{
  await post('/action',{slot:10,choice:'restore-exports'},409);
  const wav=[];for(let i=0;i<5;i++){await post('/action',{slot:i,choice:plan[i]});wav.push(hash(await get('/slot/'+i+'.wav')));}
  await post('/review',{slot:3},409);await post('/action',{slot:5,choice:'save'});
  const cp=path.join(session,'checkpoint.json'),bytes=fs.readFileSync(cp);assert.deepEqual(JSON.parse(bytes).steps,plan.slice(0,5));return {cp,bytes,wav,session};
 });
 // An identical checkpoint may already exist after a successful write whose
 // acknowledgement was lost. Accept it without clobbering conflicting evidence.
 const recovered=await run(['--new','delayed','fine','2'],'save-retry',async({get,post,session})=>{
  for(let i=0;i<5;i++){await post('/action',{slot:i,choice:plan[i]});assert.equal(hash(await get('/slot/'+i+'.wav')),first.wav[i]);}
  const cp=path.join(session,'checkpoint.json'),bad=Buffer.from(first.bytes);bad[0]^=1;fs.writeFileSync(cp,bad,{flag:'wx'});
  const before=await get('/view');await post('/action',{slot:5,choice:'save'},500);assert.deepEqual(await get('/view'),before);assert.deepEqual(fs.readFileSync(cp),bad);
  fs.renameSync(cp,cp+'.damaged');fs.writeFileSync(cp,first.bytes,{flag:'wx'});const mtime=fs.statSync(cp,{bigint:true}).mtimeNs;
  const saved=await post('/action',{slot:5,choice:'save'});assert.equal(saved.status,'saved');assert.equal(saved.savedCheckpoint,'checkpoint.json');assert.equal(fs.statSync(cp,{bigint:true}).mtimeNs,mtime);assert.deepEqual(fs.readFileSync(cp),first.bytes);assert.deepEqual(fs.readFileSync(cp+'.damaged'),bad);return cp;
 });
 // Direct CLI and native HTTP launch must preserve the same checkpoint ABI.
 const cliRoot=path.join(__dirname,'source','requester'),cliModule=path.join(cliRoot,'resume-scheduler.cjs');
 const cliChoice={'data-first':'1','ack-first':'2',reserve:'3'};
 function cli(label,args,keys){
  const target=path.join(out,label);
  const r=spawnSync(process.execPath,[cliModule,path.join(cliRoot,'pinned'),target,...args],{input:keys.join('\n')+'\n',encoding:'utf8',timeout:120000,windowsHide:true});
  fs.writeFileSync(path.join(out,label+'.stdout.txt'),r.stdout||'');fs.writeFileSync(path.join(out,label+'.stderr.txt'),r.stderr||'');
  assert.equal(r.error,undefined,label);assert.equal(r.status,0,label);return target;
 }
 const cliSaved=cli('cli-save',['start','delayed','fine','2'],[...plan.slice(0,5).map(x=>cliChoice[x]),'s']);
 const cliCp=path.join(cliSaved,'checkpoint.json');assert.deepEqual(fs.readFileSync(cliCp),first.bytes);assert.deepEqual(fs.readFileSync(recovered),first.bytes);
 const cliCompleted=cli('cli-resume',['resume',recovered],plan.slice(5).map(x=>cliChoice[x]));
 const result=await run(['--resume',cliCp],'resume',async({get,post,session})=>{
  assert.notEqual(session,first.session);for(let i=0;i<5;i++)assert.equal(hash(await get('/slot/'+i+'.wav')),first.wav[i]);
  for(let i=5;i<10;i++)await post('/action',{slot:i,choice:plan[i]});
  const files=['requester.json','evaluator.json','session.wav'],original=await Promise.all(files.map(n=>get('/'+n)));
  assert.deepEqual(JSON.parse(original[0]).decisions,plan);assert.equal(original[2].length,672044);
  for(let i=0;i<files.length;i++)assert.deepEqual(fs.readFileSync(path.join(cliCompleted,files[i])),original[i],files[i]+' CLI/HTTP parity');
  assert.equal(JSON.parse(await get('/view')).status,'complete');await post('/review',{slot:3});
  const receipt=await get('/review/3/review.json'),review=JSON.parse(receipt);
  assert.deepEqual(review.checkpoint.steps,plan.slice(0,3));assert.deepEqual(review.common.pcm,first.wav.slice(0,3));assert.deepEqual(review.rows.map(x=>x.choice),['data-first','ack-first','reserve']);
  for(const row of review.rows){const wav=await get('/review/3/'+row.choice+'/session.wav');assert.equal(hash(wav),row.wavSha256);assert.deepEqual(wav.subarray(44,44+3*67200),original[2].subarray(44,44+3*67200));}
  // The completed session can regenerate missing exports without replacing
  // existing evidence or rerunning the ten actions. A conflict must be
  // refused before any missing earlier member is written.
  const primary=files.map(n=>path.join(session,n)),restore=want=>post('/action',{slot:10,choice:'restore-exports'},want);
  await post('/action',{slot:9,choice:'restore-exports'},409);
  const times=primary.map(f=>fs.statSync(f,{bigint:true}).mtimeNs);
  await restore(200);assert.deepEqual(primary.map(f=>fs.statSync(f,{bigint:true}).mtimeNs),times);
  fs.renameSync(primary[0],primary[0]+'.retained');
  const damaged=Buffer.from(original[1]);damaged[0]^=1;fs.writeFileSync(primary[1],damaged);
  await restore(500);assert(!fs.existsSync(primary[0]));assert.deepEqual(fs.readFileSync(primary[1]),damaged);
  fs.renameSync(primary[1],primary[1]+'.damaged');fs.renameSync(primary[2],primary[2]+'.retained');
  await restore(200);assert.deepEqual(fs.readFileSync(primary[0]+'.retained'),original[0]);assert.deepEqual(fs.readFileSync(primary[1]+'.damaged'),damaged);assert.deepEqual(fs.readFileSync(primary[2]+'.retained'),original[2]);
  assert.deepEqual(await get('/review/3/review.json'),receipt);
  for(let i=0;i<files.length;i++){assert.deepEqual(await get('/'+files[i]),original[i]);fs.writeFileSync(path.join(out,files[i]),original[i]);}
  fs.writeFileSync(path.join(out,'review.json'),receipt);return {hashes:Object.fromEntries(files.map((n,i)=>[n,hash(original[i])]))};
 });
 assert.deepEqual(fs.readFileSync(first.cp),first.bytes);fs.writeFileSync(path.join(out,'checkpoint.json'),first.bytes);
 fs.writeFileSync(path.join(out,'receipt.json'),JSON.stringify({node:process.version,platform:process.platform,plan,prefix:first.wav,checkpointUnchanged:true,tamperRefusedBeforeAllocation:true,cleanStop:true,cliCheckpointParity:true,cliHttpExportParity:true,...result},null,2)+'\n');
 console.log('PASS actual requester launcher: tamper refusal, manual save/resume, prefix PCM, retrospective review, immutable exports, clean stop');
})().catch(e=>{console.error(e);process.exitCode=1;});
