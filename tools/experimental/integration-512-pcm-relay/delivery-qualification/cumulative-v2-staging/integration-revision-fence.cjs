'use strict';
// Refs #512. Scratch successor transform; never modify the accepted package.
const fs=require('node:fs'),p=require('node:path'),c=require('node:crypto');
const sha=b=>c.createHash('sha256').update(b).digest('hex');
function replace(s,a,b){if(s.split(a).length!==2)throw Error('unexpected anchor: '+a);return s.replace(a,()=>b);}
function stage(dir){
 const entry=p.join(dir,'live-v78.cjs'),page=p.join(dir,'live-v78.html');
 let server=fs.readFileSync(entry,'utf8'),html=fs.readFileSync(page,'utf8');
 if(sha(server)!=='1a7445bfc2b35ff8d9dda2c02f38efd4ae9851ea02ce3f96c42f9bac1b9959aa'||sha(html)!=='52b07914b50867216100abcd29343cb7d3af53224ad5160a91e0b1b65a3f9d71')throw Error('generated v1 identity mismatch');
 server=replace(server,'dir=path.resolve(dir);','dir=path.resolve(dir);dir=fs.existsSync(dir)?fs.realpathSync(dir):path.join(fs.realpathSync(path.dirname(dir)),path.basename(dir));');
 if(sha(server)!=='9e845c9863fc5cbd5b0aab64a12a5e5a37376f624cb9753bb1764fd623b621fb')throw Error('v1 owner server identity mismatch');
 server=replace(server,' function action(b)'," const revision=s=>crypto.createHash('sha256').update(JSON.stringify(s)).digest('hex');\n function action(b)");
 server=replace(server,"if(req.method==='GET'&&url.pathname==='/state')return send(200,state());","if(req.method==='GET'&&url.pathname==='/state'){const s=state();res.setHeader('X-MHAC-Revision',revision(s));return send(200,s);}");
 server=replace(server,'const result=action(b);return send(200,{result,state:state()});',"const supplied=req.headers['x-mhac-revision'];if(supplied===undefined)return send(428,{error:'Refresh before sending a command.'});if(typeof supplied!=='string'||!/^[0-9a-f]{64}$/.test(supplied))return send(400,{error:'Invalid state revision'});const before=state(),expected=revision(before);if(supplied!==expected){res.setHeader('X-MHAC-Revision',expected);return send(409,{error:'Session changed. Review refreshed state before retrying.',current:before});}const result=action(b),after=state();res.setHeader('X-MHAC-Revision',revision(after));return send(200,{result,state:after});");
 html=replace(html,'replayEpoch=0;','replayEpoch=0,revision=null;const revisions=new WeakMap();');
 html=replace(html,"if(body){opts.method='POST';opts.headers['Content-Type']='application/json';opts.body=JSON.stringify(body);}const r=await fetch(url,opts);if(!r.ok)throw Error((await r.json()).error);return r;", "if(body){if(!revision)throw Error('Refresh before sending a command.');opts.method='POST';opts.headers['Content-Type']='application/json';opts.headers['X-MHAC-Revision']=revision;opts.body=JSON.stringify(body);}const r=await fetch(url,opts);if(!r.ok){const e=await r.json();if(r.status===409&&e.current){revisions.set(e.current,r.headers.get('X-MHAC-Revision'));render(e.current);}throw Error(e.error);}if(url==='/state'||url==='/action'){const next=r.headers.get('X-MHAC-Revision');if(!next)throw Error('Missing state revision');const data=await r.json();revisions.set(url==='/state'?data:data.state,next);return {json:async()=>data};}return r;");
 html=replace(html,'function render(s){clearReplay();','function render(s){revision=null;clearReplay();');
 html=replace(html,'if(!s.initialized)return;const a=s.scheduler','if(!s.initialized){revision=revisions.get(s)||null;return;}const a=s.scheduler');
 html=replace(html,'${w.channel}`]));}','${w.channel}`]));revision=revisions.get(s)||null;}');
 // Distinct filenames keep the generated predecessor intact even in scratch.
 server=replace(server,"'live-v78.html'","'live-v78-revision-fence.html'");
 fs.writeFileSync(p.join(dir,'live-v78-revision-fence.cjs'),server,{flag:'wx'});
 fs.writeFileSync(p.join(dir,'live-v78-revision-fence.html'),html,{flag:'wx'});
 return {server:sha(server),html:sha(html)};
}
module.exports={stage};
