'use strict';
// Refs #512. Correct the generated v78 delivery surface without changing transport or session state.
function replace(s,a,b){if(s.split(a).length!==2)throw Error('unexpected replay anchor '+a);return s.replace(a,()=>b);}
function correct(server,html){
 // A stalled local command must not retain the single-writer gate indefinitely.
 // Bound receipt of the small JSON body; do not time out a running DSP action.
 server=replace(server,'function create(dir,port=0){',`const ACTION_BODY_DEADLINE_MS=2000;
 function readActionBody(req){
  let timer;
  const receive=async()=>{const chunks=[];let size=0;
   for await(const c of req.iterator({destroyOnReturn:false})){size+=c.length;
    if(size>8192)throw Object.assign(Error('request too large'),{status:413});chunks.push(c);}
   return JSON.parse(Buffer.concat(chunks));};
  const deadline=new Promise((_,reject)=>{timer=setTimeout(()=>reject(Object.assign(Error('request body deadline exceeded'),{status:408})),ACTION_BODY_DEADLINE_MS);});
  return Promise.race([receive(),deadline]).finally(()=>clearTimeout(timer));
 }
 function create(dir,port=0){`);
 server=replace(server,"let chunks=[],size=0;for await(const c of req){size+=c.length;if(size>8192){return send(413,{error:'request too large'});}chunks.push(c);}const b=JSON.parse(Buffer.concat(chunks));",`let b;try{b=await readActionBody(req);}catch(e){
  if(e.status===408||e.status===413){res.setHeader('Connection','close');return send(e.status,{error:e.message});}
  throw e;
 }`);

 // v72 recordings are mono 16-bit PCM plus two 1500-sample silence guards.
 // Bound the read independently of the persisted recording metadata. Read only
 // regular files of the exact expected size; a substituted pipe must not block
 // the local server. Recheck the opened descriptor before allocating.
 const replayRead=`const expected=44+2*w.samples;
 if(!Number.isSafeInteger(w.samples)||w.samples<1||w.samples>A.QUERY+3000)throw Error('invalid recording sample count');
 const f=path.join(dir,w.relative),st=fs.lstatSync(f);
 if(!st.isFile()||st.size!==expected)throw Error('recording length/hash mismatch');
 const flags=fs.constants.O_RDONLY|(fs.constants.O_NONBLOCK||0)|(fs.constants.O_NOFOLLOW||0);
 const fd=fs.openSync(f,flags);let bytes;
 try{const opened=fs.fstatSync(fd);
 if(!opened.isFile()||opened.size!==expected||opened.dev!==st.dev||opened.ino!==st.ino)throw Error('recording changed before read');
 bytes=Buffer.alloc(expected);let pos=0;
 while(pos<expected){const n=fs.readSync(fd,bytes,pos,expected-pos,pos);if(n<=0)throw Error('recording length/hash mismatch');pos+=n;}
 const extra=Buffer.alloc(1);if(fs.readSync(fd,extra,0,1,expected)!==0)throw Error('recording length/hash mismatch');
 }finally{fs.closeSync(fd);}
 if(crypto.createHash('sha256').update(bytes).digest('hex')!==w.sha256)throw Error('recording length/hash mismatch');res.writeHead(200,`;
 server=replace(server,"const bytes=fs.readFileSync(path.join(dir,w.relative));res.writeHead(200,",replayRead);
 html=replace(html,'let current=null,busy=false,blob=null,proposal=null;',`let current=null,busy=false,blob=null,proposal=null,replayEpoch=0;
function clearReplay(){replayEpoch++;const a=$('audio');a.pause();a.removeAttribute('src');a.load();if(blob){URL.revokeObjectURL(blob);blob=null;}const c=$('wave');c.getContext('2d').clearRect(0,0,c.width,c.height);$('waveInfo').textContent='No recording loaded. Select and load a recording; start with low device volume.';return replayEpoch;}`);
 html=replace(html,'function render(s){scenarioView(s);','function render(s){clearReplay();scenarioView(s);');
 html=replace(html,"$('loadAudio').onclick=()=>run(async()=>{if(v('recording')==='')throw Error('Select a recording');const w=current.recordings[n('recording')],bytes=await(await request('/audio/'+n('recording'))).arrayBuffer(),d=new DataView(bytes),c=$('wave'),ctx=c.getContext('2d');",`$('recording').onchange=clearReplay;$('loadAudio').onclick=()=>run(async()=>{const epoch=clearReplay(),index=n('recording');if(v('recording')===''||!current?.recordings?.[index])throw Error('Select a recording');const w=current.recordings[index];let bytes;try{bytes=await(await request('/audio/'+index)).arrayBuffer();}catch(e){if(epoch!==replayEpoch)return;throw e;}if(epoch!==replayEpoch)return;const d=new DataView(bytes),c=$('wave'),ctx=c.getContext('2d');`);
 html=replace(html,"$('waveInfo').textContent=`${w.samples} samples · peak ${w.peak} · SHA-256 ${w.sha256}`;", "$('waveInfo').textContent=`Loaded recording ${index}: job ${w.job} / attempt ${w.attempt} / ${w.direction} · ${w.samples} samples · peak ${w.peak} · SHA-256 ${w.sha256}`;");
 // Bind browser commands to the exact semantic view, including scheduler,
 // endpoint and recording identities. Legacy direct API clients remain opt-in.
 server=replace(server,'function action(b){',`const revision=s=>crypto.createHash('sha256').update(JSON.stringify(s)).digest('hex');
 function action(b){`);
 server=replace(server,"if(req.method==='GET'&&url.pathname==='/state')return send(200,state());",`if(req.method==='GET'&&url.pathname==='/state'){const s=state();res.setHeader('X-MHAC-Revision',revision(s));return send(200,s);}`);
 server=replace(server,'const result=action(b);return send(200,{result,state:state()});',`const expected=req.headers['x-mhac-revision'];
 if(expected!==undefined){if(typeof expected!=='string'||!/^[0-9a-f]{64}$/.test(expected))return send(400,{error:'Invalid session revision'});
 if(expected!==revision(state()))return send(409,{error:'Session changed; refresh and inspect before another command'});}
 const result=action(b),s=state();res.setHeader('X-MHAC-Revision',revision(s));return send(200,{result,state:s});`);
 html=replace(html,'async function request(url,body){',`let sessionRevision=null;
 async function request(url,body){`);
 html=replace(html,"if(body){opts.method='POST';",`if(body){if(!sessionRevision)throw Error('Refresh session before issuing a command');opts.headers['X-MHAC-Revision']=sessionRevision;opts.method='POST';`);
 html=replace(html,'function opts(id,items){',`// Never advance the observed revision until the corresponding view renders.
 // After an uncertain response, require an explicit refresh, never resend.
 async function receiveState(body){try{const r=await request(body?'/action':'/state',body),x=await r.json(),rev=r.headers.get('X-MHAC-Revision');
 if(!rev||!/^[0-9a-f]{64}$/.test(rev))throw Error('Missing session revision');render(body?x.state:x);sessionRevision=rev;return x;
 }catch(e){sessionRevision=null;throw Error(e.message+'. Refresh and inspect the session before retrying.');}}
 function opts(id,items){`);
 html=replace(html,"const x=await(await request('/action',body)).json();render(x.state);",'const x=await receiveState(body);');
 html=replace(html,"return run(async()=>render(await(await request('/state')).json()));",'return run(async()=>receiveState());');
 html=replace(html,"const x=await(await request('/action',{op:'repair-preview',id:v('offer')})).json();render(x.state);","const x=await receiveState({op:'repair-preview',id:v('offer')});");
 html=replace(html,"const x=await(await request('/action',{op:'confirm-preview',id:v('offer')})).json();render(x.state);","const x=await receiveState({op:'confirm-preview',id:v('offer')});");
 return {server,html};
}
module.exports={correct};
