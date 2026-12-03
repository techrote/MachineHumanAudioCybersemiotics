'use strict';
// Refs #456 #512 #873. Single-session local UI; synthetic evidence, not authority.
const fs=require('node:fs'),path=require('node:path'),http=require('node:http'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const resume=require('./resume-scheduler.cjs'),m=require('./requester-scheduler.cjs');
const page=`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MHAC requester laboratory</title><style>body{font:16px system-ui;max-width:850px;margin:2rem auto;padding:0 1rem;color:#202b32;background:#f7f9fa}section{background:white;padding:1rem;margin:1rem 0;border:1px solid #b9c7cf;border-radius:8px}button{font:inherit;margin:.3rem;padding:.6rem}pre{white-space:pre-wrap;overflow-wrap:anywhere}a{display:inline-block;margin:.5rem}audio{width:100%}</style><h1>Requester acoustic laboratory</h1><p>Synthetic world. Matching public ACKs are not proof of delivery. Choices set global simulator preference, not distributed authority.</p><section><h2 id="progress">Loading</h2><div id="messages"></div><pre id="evidence"></pre><div id="controls"><button data-choice="data-first">Data first</button><button data-choice="ack-first">ACK first</button><button data-choice="reserve">Reserve</button><button data-choice="local">Local suggestion</button><button data-choice="save">Save and stop</button></div><p id="notice" role="status"></p></section><section id="results" hidden><h2>Completed session</h2><p>Full channel recording (not requester-only). Start playback at low volume.</p><audio controls preload="none" src="/session.wav"></audio><a href="/requester.json" download>Requester observations</a><a href="/evaluator.json" download>Separate evaluator ground truth</a><a href="/session.wav" download>WAV</a></section><script>
const el=id=>document.getElementById(id),buttons=[...document.querySelectorAll('button')];let state,busy=false;
function show(s){state=s;el('progress').textContent=s.status==='active'?'Slot '+(s.view.slot+1)+' of 10':s.status;el('messages').replaceChildren();if(s.view){for(const row of s.view.own){const p=document.createElement('p');p.textContent='Revision '+row.packet.version+' / sequence '+row.packet.seq+': '+row.status+'; attempts '+row.attempts+(row.current?' (current)':' (historical)')+(row.ready?' — ready':'');el('messages').append(p)}}el('evidence').textContent=s.view?JSON.stringify({source:s.view.source,currentVersion:s.view.currentVersion,lastSend:s.view.lastSend,lastAcks:s.view.lastAcks},null,2):'';el('results').hidden=s.status!=='complete';buttons.forEach(b=>b.disabled=busy||s.status!=='active');}
async function refresh(){const r=await fetch('/view');if(!r.ok)throw Error('Cannot read session');show(await r.json());}
async function act(choice){if(busy||state?.status!=='active')return;busy=true;show(state);try{const r=await fetch('/action',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({slot:state.view.slot,choice})});if(!r.ok)throw Error('Action refused: '+r.status);show(await r.json());el('notice').textContent=state.status==='saved'?'Checkpoint saved. Close server and resume using the command in the README.':'';}catch(e){el('notice').textContent=e.message;try{await refresh()}catch{}}finally{busy=false;if(state)show(state);}}
buttons.forEach(b=>b.onclick=()=>act(b.dataset.choice));refresh().catch(e=>el('notice').textContent=e.message);
</script></html>`;
function create(root,out,config,cp=null){
  const b=fs.readFileSync(path.join(__dirname,'resume-scheduler.cjs'));assert.equal(crypto.createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex'),'010126601a2e7e61835c34ec8f2de7f5036e65e2');
  fs.mkdirSync(out);const dest=path.join(out,'staged'),pins=resume.prepare(root,dest),s=resume.start(dest,pins,config,cp);let status='active',final=null;
  const view=()=>({status,view:status==='active'?s.view():status==='complete'?final:null});
  const server=http.createServer(async(q,r)=>{
    const host='127.0.0.1:'+server.address().port,origin='http://'+host;
    r.setHeader('Cache-Control','no-store');r.setHeader('X-Content-Type-Options','nosniff');
    function send(code,type,data){r.writeHead(code,{'Content-Type':type});r.end(data);}
    const json=(code,obj)=>send(code,'application/json',JSON.stringify(obj));
    if(q.headers.host!==host)return json(403,{error:'local host required'});
    if(q.method==='GET'&&q.url==='/')return send(200,'text/html; charset=utf-8',page);
    if(q.method==='GET'&&q.url==='/view')return json(200,view());
    if(q.method==='GET'&&status==='complete'&&['/requester.json','/evaluator.json','/session.wav'].includes(q.url)){try{const data=fs.readFileSync(path.join(out,q.url.slice(1)));return send(200,q.url.endsWith('.wav')?'audio/wav':'application/json',data);}catch{return json(500,{error:'export unavailable'});}}
    if(q.method!=='POST'||q.url!=='/action')return json(404,{error:'not found'});
    if(q.headers.origin!==origin||q.headers['content-type']!=='application/json')return json(403,{error:'same-origin JSON required'});
    let a;try{let n=0,parts=[];for await(const chunk of q){n+=chunk.length;if(n>1024){q.destroy();return;}parts.push(chunk);}a=JSON.parse(Buffer.concat(parts).toString('utf8'));}catch{return json(400,{error:'invalid JSON'});}
    if(!a||Object.keys(a).length!==2||!['data-first','ack-first','reserve','local','save'].includes(a.choice)||!Number.isInteger(a.slot))return json(400,{error:'invalid action'});
    if(status!=='active'||a.slot!==s.view().slot)return json(409,{error:'stale or terminal action'});
    try{if(a.choice==='save'){resume.persist(path.join(out,'checkpoint.json'),s);status='saved';}else{s.step(a.choice==='local'?m.suggest(s.view()):a.choice);if(!s.view()){const result=s.finish();m.save(out,result,pins);final=result.requester.final;status='complete';}}return json(200,view());}catch{status='failed';return json(500,{error:'session failed; inspect output directory'});}
  });server.requestTimeout=15000;return server;
}
module.exports={create};
if(require.main===module){const [root,out,op,...args]=process.argv.slice(2);assert(root&&out&&((op==='start'&&args.length===3)||(op==='resume'&&args.length===1)),'node requester-web.cjs PINNED NEW_OUTPUT start SCENARIO base|fine 1|2 OR resume CHECKPOINT');const cp=op==='resume'?resume.load(args[0]):null;const config=cp?cp.config:{name:args[0],mode:args[1],source:Number(args[2])};const server=create(root,out,config,cp);server.listen(0,'127.0.0.1',()=>console.log('Open http://127.0.0.1:'+server.address().port+' in your browser; Ctrl+C stops server.'));}
