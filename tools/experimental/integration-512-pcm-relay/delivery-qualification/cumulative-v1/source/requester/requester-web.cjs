'use strict';
// Refs #456 #512 #873. Single-session local UI; synthetic evidence, not authority.
const fs=require('node:fs'),path=require('node:path'),http=require('node:http'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const resume=require('./resume-scheduler.cjs'),m=require('./requester-scheduler.cjs'),audition=require('./audition-session.cjs'),fork=require('./fork-review.cjs');
const page=`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MHAC requester laboratory</title><style>body{font:16px system-ui;max-width:850px;margin:2rem auto;padding:0 1rem;color:#202b32;background:#f7f9fa}section{background:white;padding:1rem;margin:1rem 0;border:1px solid #b9c7cf;border-radius:8px}button{font:inherit;margin:.3rem;padding:.6rem}pre{white-space:pre-wrap;overflow-wrap:anywhere}a{display:inline-block;margin:.5rem}a[hidden]{display:none}audio{width:100%}</style><h1>Requester acoustic laboratory</h1><p>Synthetic world. Matching public ACKs are not proof of delivery. Choices set global simulator preference, not distributed authority.</p><section><h2 id="progress">Loading</h2><div id="messages"></div><pre id="evidence"></pre><div id="controls"><button data-choice="data-first">Data first</button><button data-choice="ack-first">ACK first</button><button data-choice="reserve">Reserve</button><button data-choice="local">Local suggestion</button><button data-choice="retry-aware">Retry-aware suggestion</button><button data-choice="save">Save and stop</button><button data-choice="retry-export" hidden>Retry completed exports</button><button data-choice="retry-save" hidden>Restore saved checkpoint</button><button data-choice="restore-exports" hidden>Restore missing completed exports</button></div><p>Retry-aware suggestion sends a ready first attempt before acknowledgements, otherwise prefers ACKs over retries. Both suggestions use only the current requester view. History stores the actual selected action.</p><p id="notice" role="status"></p><p id="recovery-status" role="status"></p></section><section><h2>Channel audition</h2><p>Shared synthetic channel, not requester-only evidence. Completed slots only. Select a slot and press play at low volume.</p><label for="slot-select">Slot</label> <select id="slot-select" disabled></select><audio id="slot-player" controls preload="none"></audio></section><section id="results" hidden><h2>Completed session</h2><p>Full channel recording (not requester-only). Start playback at low volume.</p><audio controls preload="none" src="/session.wav"></audio><a href="/requester.json" download>Requester observations</a><a href="/evaluator.json" download>Separate evaluator ground truth</a><a href="/session.wav" download>WAV</a><h3>Retrospective comparison</h3><p>Only after completion: compare alternative decisions at a historical slot, using separate evaluator ground truth. Later decisions follow the original local suggestion (not the experimental retry-aware suggestion).</p><label for="review-slot">Decision slot</label> <select id="review-slot"><option value="0">1</option><option value="1">2</option><option value="2">3</option><option value="3">4</option><option value="4">5</option><option value="5">6</option><option value="6">7</option><option value="7">8</option><option value="8">9</option><option value="9">10</option></select><button id="review-button" disabled>Compare alternatives</button><p id="review-notice" role="status"></p><a id="review-link" hidden>Open comparison gallery</a></section><script>
const el=id=>document.getElementById(id),buttons=[...document.querySelectorAll('#controls button')];let state,busy=false,reviewBusy=false;
function show(s){state=s;const sel=el('slot-select');while(sel.options.length<s.slots){const option=document.createElement('option');option.value=String(sel.options.length);option.textContent='Slot '+(sel.options.length+1);sel.append(option);}sel.disabled=!s.slots;if(s.slots&&!el('slot-player').hasAttribute('src'))el('slot-player').src='/slot/'+sel.value+'.wav';el('progress').textContent=s.status==='active'?'Slot '+(s.view.slot+1)+' of 10':s.status;el('messages').replaceChildren();if(s.view){for(const row of s.view.own){const p=document.createElement('p');p.textContent='Revision '+row.packet.version+' / sequence '+row.packet.seq+': '+row.status+'; attempts '+row.attempts+(row.current?' (current)':' (historical)')+(row.ready?' — ready':'');el('messages').append(p)}}el('evidence').textContent=s.view?JSON.stringify({source:s.view.source,currentVersion:s.view.currentVersion,lastSend:s.view.lastSend,lastAcks:s.view.lastAcks},null,2):'';el('recovery-status').textContent=s.status==='export-pending'?(s.recovery?'Recovery checkpoint: '+s.recovery.checkpoint+'. To resume in a new session, choose '+s.recovery.finalChoice+' for slot 10.':'Recovery checkpoint unavailable or no longer matches. Keep this process running and retry completed exports.'):s.status==='saved'?(s.savedCheckpoint?'Checkpoint verified: '+s.savedCheckpoint+'. Close server and resume using the command in the README.':'Saved checkpoint missing or inconsistent. Keep this process running, move any conflicting file aside and restore saved checkpoint.'):'';el('results').hidden=s.status!=='complete';el('review-button').disabled=reviewBusy||s.status!=='complete';el('review-slot').disabled=reviewBusy||s.status!=='complete';buttons.forEach(b=>{const retry=b.dataset.choice==='retry-export',saveRetry=b.dataset.choice==='retry-save',restore=b.dataset.choice==='restore-exports';const required=retry?'export-pending':saveRetry?'saved':restore?'complete':'active';if(retry||saveRetry||restore)b.hidden=s.status!==required;b.disabled=busy||s.status!==required;});}
async function refresh(){const r=await fetch('/view');if(!r.ok)throw Error('Cannot read session');show(await r.json());}
async function act(choice){const retry=choice==='retry-export',saveRetry=choice==='retry-save',restore=choice==='restore-exports';if(busy||state?.status!==(retry?'export-pending':saveRetry?'saved':restore?'complete':'active'))return;busy=true;show(state);try{const r=await fetch('/action',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({slot:retry||restore?10:saveRetry?state.slots:state.view.slot,choice})});if(!r.ok){const failure=await r.json().catch(()=>null);throw Error(failure?.error||('Action refused: '+r.status));}show(await r.json());el('notice').textContent=restore?'Completed exports verified and missing files restored.':state.status==='saved'?'Checkpoint saved. Close server and resume using the command in the README.':'';}catch(e){el('notice').textContent=e.message;try{await refresh()}catch{}}finally{busy=false;if(state)show(state);}}
el('review-button').onclick=async()=>{if(reviewBusy||state?.status!=='complete')return;reviewBusy=true;show(state);el('review-link').hidden=true;el('review-link').removeAttribute('href');el('review-notice').textContent='Generating retrospective comparison…';try{const slot=Number(el('review-slot').value);const r=await fetch('/review',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({slot})});if(!r.ok){const failure=await r.json().catch(()=>null);throw Error(failure?.error||('Review refused: '+r.status));}const result=await r.json();el('review-link').href=result.url;el('review-link').hidden=false;el('review-notice').textContent='Comparison for slot '+(slot+1)+' ready.';}catch(e){el('review-notice').textContent=e.message;}finally{reviewBusy=false;show(state);}};
el('review-slot').onchange=()=>{el('review-link').hidden=true;el('review-link').removeAttribute('href');el('review-notice').textContent='';};
el('slot-select').onchange=()=>{const player=el('slot-player');player.pause();player.src='/slot/'+el('slot-select').value+'.wav';};buttons.forEach(b=>b.onclick=()=>act(b.dataset.choice));refresh().catch(e=>el('notice').textContent=e.message);
</script></html>`;
function retryAware(view){return view.own.some(r=>r.ready&&r.attempts===0)?'data-first':'ack-first';}
function create(root,out,config,cp=null){
  const b=fs.readFileSync(path.join(__dirname,'resume-scheduler.cjs'));assert.equal(crypto.createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex'),'8c7edbbcb7a046464f0df5fb17c780da454b5184');
  fs.mkdirSync(out);const dest=path.join(out,'staged'),pins=resume.prepare(root,dest),s=resume.start(dest,pins,config,cp,audition.session);let status='active',final=null,completed=null,pendingExports=null,exportHashes=null,recovery=null,savedCheckpointBytes=null;const reviews=new Map();
  const sha=bytes=>crypto.createHash('sha256').update(bytes).digest('hex');
  // Read only the expected number of bytes from a regular file. A damaged
  // export can be replaced by a FIFO/device/link or an oversized file; never
  // block the single-session event loop waiting for a special file or allocate
  // based on the size of an untrusted replacement. The descriptor is checked
  // again after open; this is not a hostile-directory sandbox.
  function readExact(file,size){
    const st=fs.lstatSync(file);
    if(!st.isFile()||st.size!==size)throw Error('file type or length mismatch');
    const fd=fs.openSync(file,fs.constants.O_RDONLY|(fs.constants.O_NONBLOCK||0)|(fs.constants.O_NOFOLLOW||0));
    try{
      const actual=fs.fstatSync(fd);
      if(!actual.isFile()||actual.size!==size)throw Error('file type or length mismatch');
      const bytes=Buffer.alloc(size);let n=0;
      while(n<size){const k=fs.readSync(fd,bytes,n,size-n,null);if(!k)throw Error('short read');n+=k;}
      const extra=Buffer.alloc(1);if(fs.readSync(fd,extra,0,1,null)!==0)throw Error('overlong read');
      return bytes;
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
  function expectedExports(result){
    const {pcm,...evaluation}=result.evaluator;
    const wav=require(path.join(dest,'relay.cjs')).wav(pcm),wavSha256=sha(wav);
    const jsonBytes=obj=>Buffer.from(JSON.stringify(obj,null,2)+'\n');
    return {'requester.json':jsonBytes({...result.requester,pins}),'evaluator.json':jsonBytes({...evaluation,pins,wavSha256}),'session.wav':Buffer.from(wav)};
  }
  function ensureExports(payloads){
    const missing=[];
    for(const [name,bytes] of Object.entries(payloads)){
      const file=path.join(out,name);let st;
      try{st=fs.lstatSync(file);}catch(e){if(e.code!=='ENOENT')throw e;missing.push(name);continue;}
      // A failed prior attempt may have left complete files. Preserve them;
      // never overwrite or silently repair an inconsistent file or link.
      if(!st.isFile()||!readExact(file,bytes.length).equals(bytes))throw Error('conflicting export '+name);
    }
    for(const name of missing)publishExact(path.join(out,name),payloads[name]);
    for(const [name,bytes] of Object.entries(payloads)){
      const file=path.join(out,name);
      if(!readExact(file,bytes.length).equals(bytes))throw Error('export verification failed '+name);
    }
  }
  function publishExports(){
    assert(status==='export-pending'&&pendingExports&&completed);
    ensureExports(pendingExports);
    exportHashes=Object.fromEntries(Object.entries(pendingExports).map(([name,bytes])=>[name,{sha:sha(bytes),size:bytes.length}]));
    pendingExports=null;final=completed.requester.final;status='complete';
  }
  function restoreCompletedExports(){
    assert(status==='complete'&&completed&&exportHashes);
    // Recreate only the originally published bytes from the retained session.
    // Refuse before writing if the regenerated inventory differs or any
    // existing export conflicts. Keep status, evidence and galleries intact.
    const payloads=expectedExports(completed);
    const hashes=Object.fromEntries(Object.entries(payloads).map(([name,bytes])=>[name,{sha:sha(bytes),size:bytes.length}]));
    assert.deepEqual(hashes,exportHashes,'regenerated exports differ');
    ensureExports(payloads);
  }
  // A successful save freezes the session. Retain its expected bytes until
  // shutdown so an accidentally lost checkpoint can be republished explicitly.
  const checkpointPath=path.join(out,'checkpoint.json');
  function savedCheckpoint(){
    if(!savedCheckpointBytes)return null;
    try{
      const st=fs.lstatSync(checkpointPath);
      if(st.isFile()&&st.size===savedCheckpointBytes.length&&readExact(checkpointPath,savedCheckpointBytes.length).equals(savedCheckpointBytes))return 'checkpoint.json';
    }catch{}
    return null;
  }
  function restoreSavedCheckpoint(){
    if(savedCheckpoint())return;
    publishExact(checkpointPath,savedCheckpointBytes);
    if(!savedCheckpoint())throw Error('saved checkpoint inconsistent');
  }
  function recoveryFile(){
    const {checkpoint,policy}=recovery;
    const name='export-recovery-'+policy+'.json';
    return {name,policy,file:path.join(out,name),bytes:Buffer.from(JSON.stringify(checkpoint,null,2)+'\n')};
  }
  function recoveryReceipt(){
    const {name,policy,file,bytes}=recoveryFile();
    try{
      if(readExact(file,bytes.length).equals(bytes))return {checkpoint:name,finalChoice:policy};
    }catch{}
    return null;
  }
  function exportFailure(){
    // A valid v2 prefix checkpoint is sufficient for ordinary fresh-process
    // recovery. Preserve the actual last action in the filename and receipt.
    // Never overwrite an obstruction or claim power-loss durability.
    const {name,policy,file,bytes}=recoveryFile();
    try{publishExact(file,bytes);}catch{}
    const saved=recoveryReceipt();
    return {error:'Completed session retained. Inspect the output directory, move conflicting or partial files aside without overwriting them, then retry completed exports.'+(saved?' To recover after stopping, resume '+name+' in a new session and choose '+policy+' for slot 10.':' Recovery checkpoint unavailable; keep this process running.'),recovery:saved};
  }
  // Bind each published gallery to its original generated bytes. This is
  // post-publication integrity, not authentication of an untrusted producer.
  function galleryRead(review,name){
    const expected=review.hashes.get(name);
    if(!expected)throw Error('unknown review file');
    const data=readExact(path.join(review.target,name),expected.size);
    if(sha(data)!==expected.sha)throw Error('review integrity mismatch');
    return data;
  }
  function compare(slot){
    const previous=reviews.get(slot);
    if(previous){
      // A lost gallery may be regenerated from the retained session, but
      // never replace damaged or conflicting evidence in place.
      let exists=true;
      try{fs.lstatSync(previous.target);}catch(e){if(e.code!=='ENOENT')throw e;exists=false;}
      if(exists){
        for(const name of previous.hashes.keys())galleryRead(previous,name);
        return previous.target;
      }
    }
    // Reconstruct even a prefix preceding a resumed session. No alternate
    // outcomes are computed until the original session is complete.
    const replay=resume.start(dest,pins,config,null,audition.session);
    let checkpoint=null;for(let i=0;i<10;i++){
      assert.deepEqual(replay.view(),completed.requester.views[i]);
      if(i===slot)checkpoint=replay.snapshot();
      replay.step(completed.requester.decisions[i]);
      assert.deepEqual(replay.slotWav(i),s.slotWav(i));
    }
    assert.deepEqual(replay.finish(),completed);
    const work=fs.mkdtempSync(path.join(out,'.review-input-'));
    try{
      const file=path.join(work,'checkpoint.json');fs.writeFileSync(file,JSON.stringify(checkpoint),{flag:'wx'});
      const target=path.join(out,'review-'+slot),receipt=fork.review(root,target,file);
      const hashes=new Map();
      const capture=name=>{const file=path.join(target,name),data=readExact(file,fs.lstatSync(file).size),digest=sha(data);hashes.set(name,{sha:digest,size:data.length});return digest;};
      capture('index.html');
      assert.equal(capture('review.json'),sha(JSON.stringify(receipt,null,2)+'\n'));
      for(const row of receipt.rows){
        assert.equal(capture(row.choice+'/session.wav'),row.wavSha256);
        assert.equal(capture(row.choice+'/fork-slot.wav'),row.forkSlotWavSha256);
        capture(row.choice+'/requester.json');capture(row.choice+'/evaluator.json');
      }
      assert.equal(hashes.size,14);
      // Regeneration must match the original publication, not merely form a
      // new internally consistent gallery. On mismatch retain adverse files.
      if(previous)assert.deepEqual(hashes,previous.hashes,'regenerated gallery differs');
      reviews.set(slot,{target,hashes});return target;
    }finally{fs.rmSync(work,{recursive:true,force:true});}
  }
  const view=()=>({status,view:status==='active'?s.view():status==='complete'?final:null,slots:s.slotCount(),...(status==='export-pending'?{recovery:recoveryReceipt()}:status==='saved'?{savedCheckpoint:savedCheckpoint()}:{})});
  const server=http.createServer(async(q,r)=>{
    const host='127.0.0.1:'+server.address().port,origin='http://'+host;
    r.setHeader('Cache-Control','no-store');r.setHeader('X-Content-Type-Options','nosniff');
    function send(code,type,data){r.writeHead(code,{'Content-Type':type});r.end(data);}
    // All audition audio is already available as immutable verified bytes.
    // Support one byte range for native media seeking; ignore unsupported
    // range units, multiple ranges, and conditional ranges (no validator).
    function audio(data){
      const bytes=Buffer.isBuffer(data)?data:Buffer.from(data);
      const headers={'Content-Type':'audio/wav','Accept-Ranges':'bytes'};
      const match=!q.headers['if-range']&&q.method==='GET'&&typeof q.headers.range==='string'?/^bytes=(\d*)-(\d*)$/i.exec(q.headers.range):null;
      if(match&&(match[1]||match[2])){
        const size=BigInt(bytes.length);
        let start,end;
        if(match[1]){start=BigInt(match[1]);end=match[2]?BigInt(match[2]):size-1n;}
        else{const suffix=BigInt(match[2]);start=suffix>=size?0n:size-suffix;end=size-1n;}
        if(start>=size||end<start){r.writeHead(416,{...headers,'Content-Range':'bytes */'+size,'Content-Length':0});return r.end();}
        if(end>=size)end=size-1n;
        const part=bytes.subarray(Number(start),Number(end)+1);
        r.writeHead(206,{...headers,'Content-Range':'bytes '+start+'-'+end+'/'+size,'Content-Length':part.length});return r.end(part);
      }
      r.writeHead(200,{...headers,'Content-Length':bytes.length});return r.end(q.method==='HEAD'?undefined:bytes);
    }
    const json=(code,obj)=>send(code,'application/json',JSON.stringify(obj));
    if(q.headers.host!==host)return json(403,{error:'local host required'});
    if(q.method==='GET'&&q.url==='/')return send(200,'text/html; charset=utf-8',page);
    if(q.method==='GET'&&q.url==='/view')return json(200,view());
    const slotMatch=/^\/slot\/([0-9])\.wav$/.exec(q.url);
    if(['GET','HEAD'].includes(q.method)&&slotMatch&&status!=='failed'){const data=s.slotWav(Number(slotMatch[1]));if(data)return audio(data);return json(404,{error:'slot not completed'});}
    if((q.method==='GET'||(q.method==='HEAD'&&q.url==='/session.wav'))&&status==='complete'&&['/requester.json','/evaluator.json','/session.wav'].includes(q.url)){try{const name=q.url.slice(1),expected=exportHashes?.[name];if(!expected)throw Error('export unavailable');const data=readExact(path.join(out,name),expected.size);if(sha(data)!==expected.sha)return json(500,{error:'export integrity mismatch; original session retained'});return q.url.endsWith('.wav')?audio(data):send(200,'application/json',data);}catch{return json(500,{error:'export unavailable'});}}
    const reviewMatch=/^\/review\/([0-9])\/(index\.html|review\.json|(?:data-first|ack-first|reserve)\/(?:session\.wav|fork-slot\.wav|requester\.json|evaluator\.json))$/.exec(q.url);
    if(reviewMatch&&(q.method==='GET'||(q.method==='HEAD'&&reviewMatch[2].endsWith('.wav')))&&status==='complete'&&reviews.has(Number(reviewMatch[1]))){const file=reviewMatch[2];try{const data=galleryRead(reviews.get(Number(reviewMatch[1])),file);return file.endsWith('.wav')?audio(data):send(200,file.endsWith('.html')?'text/html; charset=utf-8':'application/json',data);}catch{return json(500,{error:'review unavailable'});}}
    if(q.method!=='POST'||!['/action','/review'].includes(q.url))return json(404,{error:'not found'});
    if(q.headers.origin!==origin||q.headers['content-type']!=='application/json')return json(403,{error:'same-origin JSON required'});
    let a;try{let n=0,parts=[];for await(const chunk of q){n+=chunk.length;if(n>1024){q.destroy();return;}parts.push(chunk);}a=JSON.parse(Buffer.concat(parts).toString('utf8'));}catch{return json(400,{error:'invalid JSON'});}
    if(q.url==='/review'){
      if(status!=='complete')return json(409,{error:'complete session first'});
      if(!a||Object.keys(a).length!==1||!Number.isInteger(a.slot)||a.slot<0||a.slot>=10)return json(400,{error:'invalid review slot'});
      try{compare(a.slot);return json(200,{url:'/review/'+a.slot+'/index.html'});}catch{return json(500,{error:'Review unavailable; original session retained. Move a damaged comparison directory aside without overwriting it, then retry.'});}
    }
    if(!a||Object.keys(a).length!==2||!['data-first','ack-first','reserve','local','retry-aware','save','retry-export','retry-save','restore-exports'].includes(a.choice)||!Number.isInteger(a.slot))return json(400,{error:'invalid action'});
    if(a.choice==='retry-save'){
      if(status!=='saved'||a.slot!==s.slotCount())return json(409,{error:'no matching saved checkpoint'});
      try{restoreSavedCheckpoint();return json(200,view());}catch{return json(500,{error:'Saved checkpoint unavailable; keep the process running, move conflicting files aside, then retry.'});}
    }
    if(a.choice==='retry-export'){
      if(status!=='export-pending'||a.slot!==10)return json(409,{error:'no pending completed exports'});
      try{publishExports();return json(200,view());}catch{return json(500,exportFailure());}
    }
    if(a.choice==='restore-exports'){
      if(status!=='complete'||a.slot!==10)return json(409,{error:'no matching completed session'});
      try{restoreCompletedExports();return json(200,view());}catch{return json(500,{error:'Completed exports unavailable; original session retained. Move conflicting or partial files aside without overwriting them, then restore missing completed exports.'});}
    }
    if(status!=='active'||a.slot!==s.view().slot)return json(409,{error:'stale or terminal action'});
    if(a.choice==='save'){
      // Snapshot/persist does not advance the simulation. Refuse a failed save
      // without discarding the live session or overwriting existing evidence.
      try{savedCheckpointBytes=Buffer.from(JSON.stringify(s.snapshot(),null,2)+'\n');restoreSavedCheckpoint();status='saved';}
      catch{return json(500,{error:'Checkpoint save failed; session remains active. Inspect the output directory, resolve the storage obstruction, then retry or continue.'});}
      return json(200,view());
    }
    try{const policy=a.choice==='local'?m.suggest(s.view()):a.choice==='retry-aware'?retryAware(s.view()):a.choice;if(s.slotCount()===9)recovery={checkpoint:s.snapshot(),policy};s.step(policy);if(!s.view()){completed=s.finish();pendingExports=expectedExports(completed);status='export-pending';}}catch{status='failed';return json(500,{error:'session failed; inspect output directory'});}
    if(status==='export-pending'){try{publishExports();}catch{return json(500,exportFailure());}}
    return json(200,view());
  });server.requestTimeout=15000;return server;
}
module.exports={create};
if(require.main===module){const [root,out,op,...args]=process.argv.slice(2);assert(root&&out&&((op==='start'&&args.length===3)||(op==='resume'&&args.length===1)),'node requester-web.cjs PINNED NEW_OUTPUT start SCENARIO base|fine 1|2 OR resume CHECKPOINT');const cp=op==='resume'?resume.load(args[0]):null;const config=cp?cp.config:{name:args[0],mode:args[1],source:Number(args[2])};const server=create(root,out,config,cp);server.listen(0,'127.0.0.1',()=>console.log('Open http://127.0.0.1:'+server.address().port+' in your browser; Ctrl+C stops server.'));}
