'use strict';
// Refs #456. Synthetic dialogue desk over the unchanged 071 PCM protocol.
const fs=require('node:fs'),p=require('node:path'),http=require('node:http'),c=require('node:crypto'),P=require('./intent-retention-071.cjs');
const sha=b=>c.createHash('sha256').update(b).digest('hex'),read=f=>JSON.parse(fs.readFileSync(f,'utf8'));
const ops=['observe','apply','cancel','skip','intent','query','replace','release'];
const losses=['clean','request','reply'];
const limit=64;
function desk(root){
 root=p.resolve(root);const q=p.join(root,'requester'),r=p.join(root,'reporter'),log=p.join(root,'dialogue.json');
 // Initialize both endpoints and the trace privately before publishing a new session.
 // The ordinary HTTP entry point holds the single-writer session lock.
 if(!fs.existsSync(root)){
  const fresh=()=>{try{fs.lstatSync(root);}catch(e){if(e.code==='ENOENT')return;throw e;}throw Error('Session destination already exists; preserve it.');};
  fresh();
  const staged=fs.mkdtempSync(p.join(p.dirname(root),'.dialogue-init-'));
  let committed=false;
  try{
   for(const role of ['requester','reporter']){
    const endpoint=p.join(staged,role);P.init(endpoint,role);
    const state=P.recover(endpoint);
    if(state.role!==role||state.gen!==0)throw Error('Initial endpoint verification failed');
   }
   const traceFile=p.join(staged,'dialogue.json');fs.writeFileSync(traceFile,'[]',{flag:'wx'});
   if(fs.readFileSync(traceFile,'utf8')!=='[]')throw Error('Initial trace verification failed');
   fresh();fs.renameSync(staged,root);committed=true;
  }finally{if(!committed)fs.rmSync(staged,{recursive:true,force:true});}
 }
 const transaction=p.join(root,'.dialogue-action');
 function absent(file,message){try{fs.lstatSync(file);}catch(e){if(e.code==='ENOENT')return;throw e;}throw Error(message);}
 function noTransaction(){absent(transaction,'Unresolved dialogue action; preserve this session for inspection.');}
 noTransaction();
 const trace=read(log);if(!Array.isArray(trace)||trace.length>limit)throw Error('trace domain');
 const state=()=>({requester:P.recover(q),evaluator:P.recover(r)});
 function consistent(){noTransaction();const initial=state(),last=trace.at(-1);if(initial.requester.gen!==(last?.requesterGen??0)||initial.evaluator.gen!==(last?.reporterGen??0))throw Error('Unlogged endpoint change; preserve this session for inspection.');}consistent();
 function view(){consistent();const {requester:s,evaluator}=state(),v=s.app.delivery,k=s.knowledge;let advice='Observe an intent or send an explicit enquiry. Silence is not a terminal outcome.';
  if(v)advice=v.committed?'Acknowledge the committed local delivery.':'Review and commit the pending local delivery.';
  else if(s.app.floor>s.releaseConfirmed)advice='Local prefix acknowledged; send or retry RELEASE '+s.app.floor+' to confirm remote reclamation.';
  else if(k?.result==='window')advice='Peer reported WINDOW. Enquire about the first unclosed intent '+(s.app.floor+1)+'. Do not assume execution.';
  else if(k?.result==='retired')advice='Exact history unavailable. Do not convert RETIRED to success or advance the application frontier.';
  return {requester:s,evaluator,advice,trace,limit};
 }
 function action(a){consistent();if(trace.length>=limit)throw Error('Session action limit');if(!a||typeof a!=='object')throw Error('action');const n=trace.length+1,stem=String(n).padStart(2,'0'),out=name=>p.join(root,stem+'-'+name+'.wav');
  // Refuse existing publication obstructions before any protocol state changes.
  // lstat also detects dangling links; never remove or overwrite prior evidence.
  for(const name of ['tx','rx','cue'])absent(out(name),'Unlogged audio; preserve session.');
  for(const dir of [q,r])for(const name of ['state','stage','witness'])absent(p.join(dir,name+'.tmp'),'Unresolved endpoint staging entry; preserve session.');
  absent(log+'.tmp','Unresolved dialogue staging entry; preserve session.');
  // The protocol commits individual endpoint files. Execute the complete desk
  // action against private copies first; no canonical mutation during PCM or
  // trace generation. A retained transaction is an explicit inspection fence.
  fs.mkdirSync(transaction);
  const work=p.join(transaction,'work'),backup=p.join(transaction,'backup');
  const wq=p.join(work,'requester'),wr=p.join(work,'reporter');
  const plan=[],published=[];let retain=false;
  try{
   fs.mkdirSync(work);fs.mkdirSync(backup);
   for(const [dir,staged] of [[q,wq],[r,wr]]){
    const prior=p.join(backup,p.basename(dir));fs.mkdirSync(prior);fs.mkdirSync(staged);
    for(const name of ['state','stage','witness']){
     const src=p.join(dir,name);let st;
     try{st=fs.lstatSync(src);}catch(e){if(e.code==='ENOENT'&&name==='stage')continue;throw e;}
     if(!st.isFile()||st.isSymbolicLink())throw Error('Unsafe endpoint state; preserve session.');
     fs.copyFileSync(src,p.join(prior,name),fs.constants.COPYFILE_EXCL);
     fs.copyFileSync(src,p.join(staged,name),fs.constants.COPYFILE_EXCL);
    }
   }
   fs.copyFileSync(log,p.join(backup,'dialogue.json'),fs.constants.COPYFILE_EXCL);
  let result,remote=null,tx=[],rx=[],slots=0;
  if(a.type==='send'){
   if(!ops.includes(a.op)||!losses.includes(a.loss)||!Number.isInteger(a.id)||a.id<23||a.id>28||!Number.isInteger(a.seq)||!Number.isInteger(a.prev))throw Error('send domain');
   const m=P.begin(wq,a.op,a.id,a.seq,a.prev),x=P.encode(m);tx.push(x);const captured=a.loss==='request'?new Int16Array(x.length):x;rx.push(captured);slots++;
   const rr=P.receive(wr,captured);remote=rr.result;result='unknown: no authenticated reply';
   if(rr.reply){const y=P.encode(rr.reply,1.12),z=a.loss==='reply'?new Int16Array(y.length):y;tx.push(y);rx.push(z);slots++;const got=P.accept(wq,z);if(got!=='unmatched')result=got;}
   if(P.recover(wq).pending)P.abandon(wq);
  }else if(a.type==='commit'||a.type==='ack'){
   const d=P.peek(wq);if(!d)throw Error('No pending application delivery');if(a.id!==d.id)throw Error('Local delivery identity mismatch');result=a.type==='commit'?P.applyDelivery(wq,d.nonce):P.ack(wq,d.nonce);
  }else if(a.type==='reopen'){P.reopen(wr);result='simulated world reopened';}
  else if(a.type==='forget'){if(!Number.isInteger(a.id)||a.id<23||a.id>28)throw Error('intent');P.forget(wq,a.id);result='local observation forgotten';}
  else throw Error('unknown action');
  const wavs={};function save(name,pcm){const b=P.D.R.wav(pcm);fs.writeFileSync(p.join(work,p.basename(out(name))),b,{flag:'wx'});wavs[name]={samples:pcm.length,sha256:sha(b)};}
  if(slots){save('tx',P.D.R.join(...tx));save('rx',P.D.R.join(...rx));}
  // Local feedback is a separate arbitrary motif, never protocol evidence.
  const kind=result.startsWith('unknown')?'uncertain':result==='window'||result==='retired'||result==='unmatched'?'blocked':result==='released'?'released':result==='committed'||result==='acknowledged'?'local':'report';
  const notes={uncertain:[330,220],blocked:[220,220,220],released:[440,660,880],local:[550,550],report:[440,550]}[kind],tone=new Int16Array(notes.length*1920);
  notes.forEach((f,j)=>{for(let i=0;i<1600;i++)tone[j*1920+i]=Math.round(1800*Math.sin(2*Math.PI*f*i/16000)*Math.sin(Math.PI*i/1599)**2);});save('cue',tone);
  const s={requester:P.recover(wq),evaluator:P.recover(wr)},row={n,action:a,result,remoteEvaluator:remote,kind,slots,wireSamples:slots*P.C.F,wavs,requesterGen:s.requester.gen,reporterGen:s.evaluator.gen,requester:s.requester,evaluator:s.evaluator};
  fs.writeFileSync(p.join(work,'dialogue.json'),JSON.stringify([...trace,row],null,2)+'\n',{flag:'wx'});
  // Prepare all replacements and rollback copies before changing canonical files.
  for(const [dir,staged] of [[q,wq],[r,wr]])for(const name of ['state','stage','witness']){
   const dst=p.join(dir,name),src=p.join(staged,name),old=p.join(backup,p.basename(dir),name);
   if(!fs.existsSync(src))continue;
   if(fs.existsSync(old)&&fs.readFileSync(old).equals(fs.readFileSync(src)))continue;
   plan.push({src,dst,old:fs.existsSync(old)?old:null});
  }
  for(const name of Object.keys(wavs))plan.push({src:p.join(work,p.basename(out(name))),dst:out(name),old:null});
  plan.push({src:p.join(work,'dialogue.json'),dst:log,old:p.join(backup,'dialogue.json')});
  try{
   for(const x of plan){if(x.old)fs.renameSync(x.src,x.dst);else fs.linkSync(x.src,x.dst);published.push(x);}
  }catch(e){
   try{for(const x of published.reverse()){if(x.old)fs.renameSync(x.old,x.dst);else fs.unlinkSync(x.dst);}}
   catch(rollback){retain=true;throw Error('Dialogue publication rollback failed; preserve session: '+rollback.message);}
   throw e;
  }
  trace.push(row);
  }finally{if(!retain)fs.rmSync(transaction,{recursive:true,force:true});}
  return view();
 }
 function audio(n,name){if(!Number.isInteger(n)||n<1||n>trace.length||!['tx','rx','cue'].includes(name)||!trace[n-1].wavs[name])throw Error('audio selection');const meta=trace[n-1].wavs[name],bytes=fs.readFileSync(p.join(root,String(n).padStart(2,'0')+'-'+name+'.wav'));if(bytes.length!==44+2*meta.samples||sha(bytes)!==meta.sha256)throw Error('Recording integrity mismatch');return bytes;}
 return {view,action,audio};
}
function page(token){return `<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>MHAC 072 dialogue desk</title><style>body{font:16px system-ui;background:#15202a;color:#e4edf4;max-width:1000px;margin:24px auto;padding:0 16px}section,details{background:#202e3a;padding:16px;margin:12px 0;border-radius:8px}button,select,input{font:inherit;margin:4px;padding:8px}pre{white-space:pre-wrap;overflow-wrap:anywhere}audio{width:100%}label{display:inline-block}small{color:#b5c6d4}</style><h1>Acknowledgement dialogue desk</h1><p>Fictional world only. No automatic transmission or playback. A local motif is feedback, not decoded evidence.</p><section><h2>Requester dialogue</h2><p id="advice"></p><p id="summary"></p><label>Intent <input id="id" type="number" min="23" max="28" value="23"></label><label>Sequence <input id="seq" type="number" min="1" max="16" value="1"></label><label>Predecessor <input id="prev" type="number" min="0" max="16" value="0"></label><label>Channel <select id="loss"><option value="clean">Clean</option><option value="request">Erase request</option><option value="reply">Erase reply</option></select></label><div id="ops"></div><button data-local="commit">Commit local delivery</button><button data-local="ack">Acknowledge local delivery</button><button data-local="forget">Forget observation</button><pre id="requester"></pre></section><section><h2>Conversation and audio</h2><p id="status" role="status"></p><select id="record"></select><select id="sound"><option value="rx">Captured PCM</option><option value="tx">Emitted PCM</option><option value="cue">Local feedback motif</option></select><button id="listen">Load audio</button><canvas id="wave" width="900" height="100" style="width:100%;background:#15202a" aria-label="Measured waveform envelope"></canvas><audio id="player" controls preload="none"></audio><button id="export">Export full trace JSON</button><pre id="trace"></pre></section><details><summary>Evaluator only — hidden world state</summary><button data-local="reopen">Reopen simulated world</button><pre id="evaluator"></pre></details><script>const T=${JSON.stringify(token)},$=s=>document.getElementById(s);let current,busy=false,audioSelection=0;const ops=${JSON.stringify(ops)};for(const op of ops){const b=document.createElement('button');b.textContent=op;b.dataset.op=op;$('ops').append(b)}function render(v){current=v;$('advice').textContent=v.advice;const q=v.requester;$('summary').textContent='Local effects: '+q.app.effects+' | Application prefix: '+q.app.floor+' | Confirmed release: '+q.releaseConfirmed+' | Last authenticated report: '+(q.knowledge?.result||'none')+' | Total wire time: '+(v.trace.reduce((n,t)=>n+t.wireSamples,0)/16000).toFixed(3)+' s';for(const b of document.querySelectorAll('[data-local=commit],[data-local=ack]')){const d=q.app.delivery;b.textContent=(b.dataset.local==='commit'?'Commit':'Acknowledge')+' local delivery'+(d?' (pending '+d.id+')':' (none pending)');} $('requester').textContent=JSON.stringify(v.requester,null,2);$('evaluator').textContent=JSON.stringify(v.evaluator,null,2);$('trace').textContent=v.trace.map(t=>t.n+' '+(t.action.op||t.action.type)+' '+(t.action.id||'')+' : '+t.result+' | '+(t.wireSamples/16000).toFixed(3)+' s | '+t.kind).join('\\n');const s=$('record'),old=s.value;s.replaceChildren();for(const t of v.trace){const o=document.createElement('option');o.value=t.n;o.textContent=t.n+' '+(t.action.op||t.action.type);s.append(o)}s.value=old||String(v.trace.length);if(!s.value)s.value=String(v.trace.length);}
async function call(a){if(busy)return;busy=true;try{const res=await fetch(a?'/action':'/state',{method:a?'POST':'GET',headers:{'X-Desk':T,'Content-Type':'application/json'},body:a?JSON.stringify(a):undefined});const v=await res.json();if(!res.ok)throw Error(v.error);render(v);$('status').textContent=a?v.trace.at(-1).result:'Session ready';}catch(e){$('status').textContent=e.message}finally{busy=false}}
for(const b of document.querySelectorAll('[data-op],[data-local]'))b.onclick=()=>call(b.dataset.op?{type:'send',op:b.dataset.op,id:+$('id').value,seq:+$('seq').value,prev:+$('prev').value,loss:$('loss').value}:{type:b.dataset.local,id:+$('id').value});$('listen').onclick=async()=>{const selection=++audioSelection,t=current?.trace[+$('record').value-1],name=$('sound').value;$('player').pause();$('player').volume=.12;$('player').removeAttribute('src');$('player').load();const cv=$('wave'),ctx=cv.getContext('2d');ctx.clearRect(0,0,cv.width,cv.height);cv.dataset.samples='0';if(!t?.wavs[name]){$('status').textContent='No such recording for this action';return}const url='/audio/'+t.n+'/'+name;try{const response=await fetch(url);if(!response.ok)throw Error('Recording unavailable or failed integrity check');const bytes=await response.arrayBuffer();if(selection!==audioSelection)return;const data=new DataView(bytes),count=(bytes.byteLength-44)/2;$('player').src=url;ctx.strokeStyle='#8ed8d1';ctx.beginPath();for(let x=0;x<cv.width;x++){let lo=0,hi=0;for(let i=Math.floor(x*count/cv.width);i<Math.floor((x+1)*count/cv.width);i++){const v=data.getInt16(44+2*i,true);lo=Math.min(lo,v);hi=Math.max(hi,v)}ctx.moveTo(x,50-hi/32768*48);ctx.lineTo(x,50-lo/32768*48)}ctx.stroke();cv.dataset.samples=String(count);$('status').textContent='Loaded recording '+t.n+' '+name;}catch(e){if(selection===audioSelection)$('status').textContent=e.message}};$('export').onclick=()=>{if(!current)return;const u=URL.createObjectURL(new Blob([JSON.stringify(current,null,2)],{type:'application/json'})),a=document.createElement('a');a.href=u;a.download='dialogue-072.json';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000)};call();</script>`;}
function serve(root,port=8766){
 // One live HTTP owner per session. Never auto-reclaim a lock left by a crash.
 root=p.resolve(root);root=fs.existsSync(root)?fs.realpathSync(root):p.join(fs.realpathSync(p.dirname(root)),p.basename(root));
 const lock=root+'.dialogue072.lock';const fd=fs.openSync(lock,'wx');fs.closeSync(fd);let held=true;
 const release=()=>{if(held){fs.unlinkSync(lock);held=false;}};
 let d;try{d=desk(root);}catch(e){release();throw e;}
 const token=c.randomBytes(24).toString('hex');let host;const server=http.createServer(async(req,res)=>{const send=(status,body,type='application/json')=>{res.writeHead(status,{'Content-Type':type,'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'unsafe-inline'; media-src 'self'; object-src 'none'; frame-ancestors 'none'"});res.end(type==='application/json'?JSON.stringify(body):body);};try{if(req.headers.host!==host||(req.headers.origin&&req.headers.origin!=='http://'+host))return send(403,{error:'origin'});if(req.method==='GET'&&req.url==='/')return send(200,page(token),'text/html; charset=utf-8');const match=/^\/audio\/(\d+)\/(tx|rx|cue)$/.exec(req.url);if(req.method==='GET'&&match)return send(200,d.audio(+match[1],match[2]),'audio/wav');if(req.headers['x-desk']!==token)return send(403,{error:'token'});if(req.method==='GET'&&req.url==='/state')return send(200,d.view());if(req.method==='POST'&&req.url==='/action'){let body='';for await(const chunk of req){body+=chunk;if(body.length>4096)return send(413,{error:'body limit'});}return send(200,d.action(JSON.parse(body)));}send(404,{error:'route'});}catch(e){send(400,{error:e.message});}});server.once('close',release);server.once('error',release);try{server.listen(port,'127.0.0.1',()=>{host='127.0.0.1:'+server.address().port;console.log('http://'+host+'/');});}catch(e){release();throw e;}return server;}
module.exports={desk,serve};if(require.main===module){if(!process.argv[2])throw Error('Usage: node dialogue-072.cjs SESSION_DIR [PORT]');const server=serve(process.argv[2],Number(process.argv[3]??8766));for(const sig of ['SIGINT','SIGTERM'])process.on(sig,()=>server.close(()=>process.exit(0)));}
