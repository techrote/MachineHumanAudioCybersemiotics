'use strict';
// Exact previously qualified extracted kit and local UI-only derivative.
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto'),{spawn}=require('node:child_process');
const [original,updated,out]=process.argv.slice(2).map(p=>path.resolve(p));
const expected=JSON.parse(fs.readFileSync(path.join(__dirname,'expected.json'))),sha=b=>crypto.createHash('sha256').update(b).digest('hex'),sleep=ms=>new Promise(r=>setTimeout(r,ms));
fs.mkdirSync(out);const rows=[];
async function run(root,args,label,fn){
 const c=spawn(process.execPath,[path.join(root,'launch.cjs'),'requester',...args],{cwd:out,stdio:['pipe','pipe','pipe'],windowsHide:true});let stdout='',stderr='',exit=null,err=null;
 c.stdout.on('data',b=>stdout+=b);c.stderr.on('data',b=>stderr+=b);c.on('error',e=>err=e);c.on('exit',(code,signal)=>exit={code,signal});
 try{
  for(let i=0;i<300&&!/http:\/\/127\.0\.0\.1:\d+\//.test(stdout);i++){if(exit||err)throw Error('startup: '+stderr);await sleep(50);}
  const url=stdout.match(/http:\/\/127\.0\.0\.1:\d+\//)?.[0],session=stdout.match(/Session: ([^\r\n]+)/)?.[1];assert(url&&session,'launcher not ready');
  const get=async p=>{const r=await fetch(new URL(p,url),{signal:AbortSignal.timeout(30000)});assert.equal(r.status,200,p);return Buffer.from(await r.arrayBuffer());};
  const post=async(obj,want=200,endpoint='/action')=>{const r=await fetch(new URL(endpoint,url),{method:'POST',headers:{Origin:new URL(url).origin,'Content-Type':'application/json'},body:JSON.stringify(obj),signal:AbortSignal.timeout(30000)});assert.equal(r.status,want,JSON.stringify(obj));return r.json();};
  const result=await fn({get,post,session});c.stdin.end('stop\n');for(let i=0;i<300&&!exit;i++)await sleep(50);assert.deepEqual(exit,{code:0,signal:null});rows.push({label,cleanStop:true});return result;
 }finally{if(!exit)c.kill();fs.writeFileSync(path.join(out,label+'.stdout.txt'),stdout);fs.writeFileSync(path.join(out,label+'.stderr.txt'),stderr);}
}
const files=['requester.json','evaluator.json','session.wav'];
async function final(get,arm){const result=await Promise.all(files.map(n=>get('/'+n)));const [req,e,pcm]=result;assert.deepEqual(JSON.parse(req).decisions,arm.decisions);assert.deepEqual(JSON.parse(e).metrics,arm.metrics);assert.equal(pcm.length,672044);assert.equal(sha(pcm.subarray(44)),arm.pcmSha256);assert.equal(JSON.parse(await get('/view')).status,'complete');return result;}
(async()=>{
 assert.equal(process.version,'v22.16.0');
 const first=await run(updated,['--new','delayed','fine','2'],'candidate-prefix',async({get,post,session})=>{
  assert.match((await get('/')).toString(),/data-choice="retry-aware"/);assert.match((await get('/')).toString(),/original local suggestion \(not the experimental retry-aware suggestion\)/);
  const before=await get('/view');await post({slot:0,choice:'unknown'},400);assert.deepEqual(await get('/view'),before);
  const prefix=[];for(let i=0;i<5;i++){await post({slot:i,choice:'retry-aware'});prefix.push(sha(await get('/slot/'+i+'.wav')));}
  const v=await get('/view');await post({slot:4,choice:'retry-aware'},409);assert.deepEqual(await get('/view'),v);await post({slot:5,choice:'save'});
  const cp=path.join(session,'checkpoint.json'),bytes=fs.readFileSync(cp);assert.deepEqual(JSON.parse(bytes).steps,expected.candidate.decisions.slice(0,5));assert.equal(JSON.parse(bytes).schema,'mhac-requester-replay-v2');assert.equal(JSON.parse(await get('/view')).status,'saved');assert(!fs.existsSync(path.join(session,'session.wav')));return {cp,bytes,prefix,session};
 });
 const candidate=await run(updated,['--resume',first.cp],'candidate-resume',async({get,post,session})=>{
  assert.notEqual(session,first.session);for(let i=0;i<5;i++)assert.equal(sha(await get('/slot/'+i+'.wav')),first.prefix[i]);
  for(let i=5;i<10;i++)await post({slot:i,choice:'retry-aware'});const result=await final(get,expected.candidate);
  // Existing retrospective review retains the original-policy suffix. The original exports remain immutable.
  await post({slot:4},200,'/review');const review=JSON.parse(await get('/review/4/review.json'));assert.deepEqual(review.checkpoint.steps,expected.candidate.decisions.slice(0,4));assert.deepEqual(review.common.pcm,first.prefix.slice(0,4));assert.deepEqual(review.rows.map(r=>r.choice),['data-first','ack-first','reserve']);
  for(let i=0;i<files.length;i++)assert.deepEqual(await get('/'+files[i]),result[i]);
  return result;
 });
 const legacy=await run(original,['--resume',first.cp],'legacy-resume',async({get,post})=>{for(let i=0;i<5;i++)assert.equal(sha(await get('/slot/'+i+'.wav')),first.prefix[i]);for(let i=5;i<10;i++)await post({slot:i,choice:expected.candidate.decisions[i]});return final(get,expected.candidate);});
 assert.deepEqual(legacy,candidate);assert.deepEqual(fs.readFileSync(first.cp),first.bytes);
 const baseline=await run(updated,['--new','delayed','fine','2'],'original-local',async({get,post})=>{for(let i=0;i<10;i++)await post({slot:i,choice:'local'});return final(get,expected.baseline);});
 for(const [label,result] of [['candidate',candidate],['baseline',baseline]])for(let i=0;i<files.length;i++){if(i!==2)fs.writeFileSync(path.join(out,label+'-'+files[i]),result[i]);}
 fs.writeFileSync(path.join(out,'checkpoint.json'),first.bytes);
 fs.writeFileSync(path.join(out,'receipt.json'),JSON.stringify({node:process.version,platform:process.platform,rows,checkpointPrefix:first.prefix,checkpointSha256:sha(first.bytes),candidate:Object.fromEntries(files.map((n,i)=>[n,sha(candidate[i])])),baseline:Object.fromEntries(files.map((n,i)=>[n,sha(baseline[i])])),originalLauncherExactResume:true,priorDecisionsMetricsPcmMatch:true,invalidAndStaleUnchanged:true,reviewOriginalExportsUnchanged:true},null,2)+'\n');
 console.log('PASS: retry-aware HTTP action, baseline action parity, v2 checkpoint compatibility with frozen launcher, exact prior PCM/metrics, review integrity, invalid/stale refusal, 4 clean stops');
})().catch(e=>{console.error(e);process.exitCode=1;});
