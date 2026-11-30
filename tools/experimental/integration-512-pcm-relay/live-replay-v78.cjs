'use strict';
// Refs #512. Correct the generated v78 delivery surface without changing transport or session state.
function replace(s,a,b){if(s.split(a).length!==2)throw Error('unexpected replay anchor '+a);return s.replace(a,()=>b);}
function correct(server,html){
 server=replace(server,"const bytes=fs.readFileSync(path.join(dir,w.relative));res.writeHead(200,", "const bytes=fs.readFileSync(path.join(dir,w.relative));if(bytes.length!==44+2*w.samples||crypto.createHash('sha256').update(bytes).digest('hex')!==w.sha256)throw Error('recording length/hash mismatch');res.writeHead(200,");
 html=replace(html,'let current=null,busy=false,blob=null,proposal=null;',`let current=null,busy=false,blob=null,proposal=null,replayEpoch=0;
function clearReplay(){replayEpoch++;const a=$('audio');a.pause();a.removeAttribute('src');a.load();if(blob){URL.revokeObjectURL(blob);blob=null;}const c=$('wave');c.getContext('2d').clearRect(0,0,c.width,c.height);$('waveInfo').textContent='No recording loaded. Select and load a recording; start with low device volume.';return replayEpoch;}`);
 html=replace(html,'function render(s){scenarioView(s);','function render(s){clearReplay();scenarioView(s);');
 html=replace(html,"$('loadAudio').onclick=()=>run(async()=>{if(v('recording')==='')throw Error('Select a recording');const w=current.recordings[n('recording')],bytes=await(await request('/audio/'+n('recording'))).arrayBuffer(),d=new DataView(bytes),c=$('wave'),ctx=c.getContext('2d');",`$('recording').onchange=clearReplay;$('loadAudio').onclick=()=>run(async()=>{const epoch=clearReplay(),index=n('recording');if(v('recording')===''||!current?.recordings?.[index])throw Error('Select a recording');const w=current.recordings[index];let bytes;try{bytes=await(await request('/audio/'+index)).arrayBuffer();}catch(e){if(epoch!==replayEpoch)return;throw e;}if(epoch!==replayEpoch)return;const d=new DataView(bytes),c=$('wave'),ctx=c.getContext('2d');`);
 html=replace(html,"$('waveInfo').textContent=`${w.samples} samples · peak ${w.peak} · SHA-256 ${w.sha256}`;", "$('waveInfo').textContent=`Loaded recording ${index}: job ${w.job} / attempt ${w.attempt} / ${w.direction} · ${w.samples} samples · peak ${w.peak} · SHA-256 ${w.sha256}`;");
 return {server,html};
}
module.exports={correct};
