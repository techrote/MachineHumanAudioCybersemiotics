'use strict';
// Development-only overlay evaluator, not runtime adoption or CLI signal qualification.
const fs=require('node:fs'),p=require('node:path'),os=require('node:os'),crypto=require('node:crypto'),cp=require('node:child_process'),assert=require('node:assert/strict');
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const blob=b=>crypto.createHash('sha1').update(`blob ${b.length}\0`).update(b).digest('hex');
if(process.argv[2]==='child'){
 const s=require(process.argv[3]).serve(process.argv[4],Number(process.argv[5]));
 s.once('listening',()=>process.send({port:s.address().port}));
 s.once('error',e=>{console.error(e);process.exit(1)});
 process.on('message',m=>{if(m==='close')s.close(e=>process.exit(e?1:0));});
}else main().catch(e=>{console.error(e);process.exitCode=1});
async function main(){
 const src=p.resolve(process.argv[2]),output=p.resolve(process.argv[3]);fs.mkdirSync(output,{recursive:true});
 const tmp=fs.mkdtempSync(p.join(os.tmpdir(),'mhac lifecycle 演奏 '));const children=new Set();
 const r={node:process.version,platform:process.platform,release:os.release(),checks:{},sourceBlobs:{},scope:'Native direct HTTP serve()/IPC close; not CLI console signal, independent, physical or release acceptance'};
 const check=(name,v)=>{r.checks[name]=!!v;assert.ok(v,name)};
 const names=['bound-v2.cjs','dialogue-072.cjs','intent-continuity-065.cjs','intent-fence-064.cjs','intent-retention-071.cjs','relay.cjs','sequence-v22.cjs','test-dialogue-072.cjs','test-dialogue-audio-072.cjs','test-dialogue-selection-072.cjs'];
 const fixdir=p.join(tmp,'candidate');fs.mkdirSync(fixdir);for(const n of names){const b=fs.readFileSync(p.join(src,n));r.sourceBlobs[n]=blob(b);fs.writeFileSync(p.join(fixdir,n),b)}
 const original=p.join(src,'dialogue-072.cjs'),candidate=p.join(fixdir,'dialogue-072.cjs');
 function replace(s,a,b){assert.equal(s.split(a).length,2);return s.replace(a,b)}
 let f=fs.readFileSync(original,'utf8');check('frozen baseline blob',blob(Buffer.from(f))==='601793a00a842de8bfe954c6687208fb0dc10c50');
 f=replace(f,"function serve(root,port=8766){const d=desk(root),token=c.randomBytes(24).toString('hex');let host;",`function serve(root,port=8766){
 // One live HTTP owner per session. Never auto-reclaim a lock left by a crash.
 root=p.resolve(root);root=fs.existsSync(root)?fs.realpathSync(root):p.join(fs.realpathSync(p.dirname(root)),p.basename(root));
 const lock=root+'.dialogue072.lock';const fd=fs.openSync(lock,'wx');fs.closeSync(fd);let held=true;
 const release=()=>{if(held){fs.unlinkSync(lock);held=false;}};
 let d;try{d=desk(root);}catch(e){release();throw e;}
 const token=c.randomBytes(24).toString('hex');let host;`);
 f=replace(f,"server.listen(port,'127.0.0.1',()=>{host='127.0.0.1:'+server.address().port;console.log('http://'+host+'/');});return server;}","server.once('close',release);server.once('error',release);try{server.listen(port,'127.0.0.1',()=>{host='127.0.0.1:'+server.address().port;console.log('http://'+host+'/');});}catch(e){release();throw e;}return server;}");
 f=replace(f,"serve(process.argv[2],Number(process.argv[3]??8766));}","const server=serve(process.argv[2],Number(process.argv[3]??8766));for(const sig of ['SIGINT','SIGTERM'])process.on(sig,()=>server.close(()=>process.exit(0)));}");
 r.candidateBlob=blob(Buffer.from(f));check('previously evaluated candidate blob',r.candidateBlob==='90e93ab00d50fbea448d02e23b6d377d3af90008');fs.writeFileSync(candidate,f);fs.copyFileSync(candidate,p.join(output,'candidate-dialogue-072.cjs'));
 function spawn(file,dir,port=0){const ch=cp.fork(__filename,['child',file,dir,String(port)],{stdio:['ignore','ignore','pipe','ipc']});children.add(ch);let err='';ch.stderr.on('data',b=>err+=b);const done=new Promise(resolve=>ch.once('exit',(code,signal)=>{children.delete(ch);resolve({code,signal,err})}));const ready=new Promise(resolve=>ch.once('message',resolve));return {ch,done,ready};}
 async function wait(q){let timer;try{return await Promise.race([q,new Promise((_,reject)=>timer=setTimeout(()=>reject(Error('timeout')),15000))])}finally{clearTimeout(timer)}}
 async function start(file,dir,port=0){const h=spawn(file,dir,port);const v=await wait(Promise.race([h.ready,h.done]));assert.ok(v.port,JSON.stringify(v));h.port=v.port;const base=`http://127.0.0.1:${v.port}`;const html=await(await fetch(base)).text();const token=/const T="([0-9a-f]{48})"/.exec(html)[1];h.call=async(route='/state',body)=>{const res=await fetch(base+route,{method:body?'POST':'GET',headers:{'X-Desk':token,'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});assert.equal(res.status,200);return route.startsWith('/audio/')?Buffer.from(await res.arrayBuffer()):res.json()};return h;}
 async function close(h){h.ch.send('close');const v=await wait(h.done);assert.equal(v.code,0,v.err)}
 async function refuse(file,dir,port,pattern){const h=spawn(file,dir,port);const v=await wait(Promise.race([h.done,h.ready]));assert.ok(v.code!==0&&!v.port&&pattern.test(v.err),JSON.stringify(v));return v.err;}
 function snap(dir){return Object.fromEntries(fs.readdirSync(dir,{recursive:true,withFileTypes:true}).filter(d=>d.isFile()).map(d=>{const f=p.join(d.parentPath,d.name);return [p.relative(dir,f),sha(fs.readFileSync(f))]}).sort((a,b)=>a[0].localeCompare(b[0])))}
 const send=op=>({type:'send',op,id:23,seq:1,prev:0,loss:'clean'});
 const lock=dir=>dir+'.dialogue072.lock';
 try{
  const seed=p.join(tmp,'seed');let h=await start(original,seed);const observed=await h.call('/action',send('observe'));check('real observed fixture',observed.trace.at(-1).result==='observed');await close(h);
  const base=p.join(tmp,'baseline');fs.cpSync(seed,base,{recursive:true});const a=await start(original,base),b=await start(original,base);const applied=await a.call('/action',send('apply')),stale=await b.call();check('baseline stale trace reproduced',stale.trace.length===1&&stale.requester.gen!==stale.trace.at(-1).requesterGen);fs.writeFileSync(p.join(output,'stale.json'),JSON.stringify(stale,null,2));await close(a);await close(b);
  const dir=p.join(tmp,'corrected');fs.cpSync(seed,dir,{recursive:true});h=await start(candidate,dir);check('lock acquired',fs.existsSync(lock(dir)));const before=snap(dir);await refuse(candidate,dir,0,/EEXIST/);check('duplicate leaves files unchanged',JSON.stringify(snap(dir))===JSON.stringify(before)&&fs.existsSync(lock(dir)));
  const alias=p.join(tmp,'alias');fs.symlinkSync(dir,alias,process.platform==='win32'?'junction':'dir');await refuse(candidate,alias,0,/EEXIST/);check('alias refused and files unchanged',JSON.stringify(snap(dir))===JSON.stringify(before)&&fs.existsSync(lock(dir)));
  const collision=p.join(tmp,'collision');await refuse(candidate,collision,h.port,/EADDRINUSE/);check('listen failure releases only own lock',!fs.existsSync(lock(collision))&&fs.existsSync(lock(dir)));
  const invalid=p.join(tmp,'invalid');fs.mkdirSync(invalid);await refuse(candidate,invalid,0,/ENOENT/);check('failed desk initialization releases lock',!fs.existsSync(lock(invalid)));
  const after=await h.call('/action',send('apply'));assert.deepEqual(after,applied);check('corrected exact action result',after.trace.at(-1).result==='applied');fs.writeFileSync(p.join(output,'continued.json'),JSON.stringify(after,null,2));
  for(const row of after.trace)for(const [name,w] of Object.entries(row.wavs)){const data=await h.call(`/audio/${row.n}/${name}`);check(`PCM ${row.n}/${name}`,sha(data)===w.sha256&&data.length===44+2*w.samples)}
  await close(h);check('graceful serve close releases lock',!fs.existsSync(lock(dir)));h=await start(candidate,dir);assert.deepEqual(await h.call(),after);check('fresh process restored exact trace',true);h.ch.kill('SIGKILL');await wait(h.done);check('abrupt process termination retains lock',fs.existsSync(lock(dir)));const saved=snap(dir);await refuse(candidate,dir,0,/EEXIST/);check('crash lock refusal preserves session',JSON.stringify(snap(dir))===JSON.stringify(saved));
  check('all frozen sources unchanged',names.every(n=>blob(fs.readFileSync(p.join(src,n)))===r.sourceBlobs[n]));
 }catch(e){r.error=String(e.stack||e);throw e}finally{for(const ch of children)ch.kill('SIGKILL');fs.writeFileSync(p.join(output,'receipt.json'),JSON.stringify(r,null,2)+'\n');fs.rmSync(tmp,{recursive:true,force:true});console.log(JSON.stringify(r));}
}
