'use strict';
// Refs #512. Pinned additive runtime successor, not an accepted baseline replacement.
const fs=require('node:fs'),p=require('node:path'),c=require('node:crypto');
const sha=b=>c.createHash('sha256').update(b).digest('hex');
const hold='Persistence outcome uncertain. Session held; preserve files and lock. Do not retry.';
function replace(s,a,b){if(s.split(a).length!==2)throw Error('unexpected anchor: '+a);return s.replace(a,()=>b);}
function correct(server,html){
 if(sha(server)!=='4bc9f2fe7a41facfcc73f0aafc65ed2e222ce331222a658f673b3cec7c9dd49c'||sha(html)!=='ed04b662355dbd28db4d93c82f957c8cc40ace3f490e5764351128598f243f12')throw Error('unexpected generated v2 source');
 server=replace(server,' let active=false;',' let active=false,fault=false;\n const hold='+JSON.stringify(hold)+';\n const held=()=>{if(fault)throw Error(hold);};');
 server=replace(server,' const state=()=>{',' const loadState=()=>{');
 server=replace(server,' const revision=s=>',' const state=()=>{held();try{return loadState();}catch(e){fault=true;held();}};\n const revision=s=>');
 server=replace(server,' function action(b){',' function perform(b){');
 // Exact known validation errors before writes, scoped by operation. Unknown failures latch.
 server=replace(server,' const server=http.createServer',` const ordinary=new Map([['preset',new Set(['preset/policy','preset requires a fresh session directory'])],['init',new Set(['budget/policy','policy'])],['register',new Set(['packet arguments','semantic contract','duplicate-offer','capacity'])],['enqueue',new Set(['job','offer','recover pending reservation'])],['step',new Set(['recover pending reservation'])]]);
 const known=new Set(['preset','init','register','enqueue','repair-preview','repair-enqueue','confirm-preview','confirm-enqueue','step','recover','ack']);
 function action(b){held();if(!known.has(b.op))throw Error('unknown operation');try{return perform(b);}catch(e){if(!e.code&&ordinary.get(b.op)?.has(e.message))throw e;fault=true;held();}}
 const server=http.createServer`);
 server=replace(server,"if(req.headers['x-mhac-token']!==token)return send(403,{error:'session token required'});","if(req.headers['x-mhac-token']!==token)return send(403,{error:'session token required'});if(fault)return send(503,{error:hold});");
 server=replace(server,"if(!res.headersSent)send(400,{error:e.message});","if(!res.headersSent)send(fault?503:400,{error:e.message});");
 server=replace(server,"server.once('close',()=>{fs.unlinkSync(lock);});server.once('error',()=>{if(fs.existsSync(lock))fs.unlinkSync(lock);});","server.once('close',()=>{if(!fault)fs.unlinkSync(lock);});server.once('error',()=>{if(!fault&&fs.existsSync(lock))fs.unlinkSync(lock);});");
 html=replace(html,'if(!r.ok){const e=await r.json();','if(!r.ok){const e=await r.json();if(r.status===503){revision=null;clearReplay();}');
 return {server,html};
}
function stage(input,dest){
 input=p.resolve(input);dest=p.resolve(dest);
 if(fs.existsSync(dest)||p.relative(input,dest).split(p.sep)[0]!=='..')throw Error('fresh destination outside input required');
 const dir=p.join(input,'cumulative-v2-staging'),name='integration-revision-fence.cjs',launch='launch-v2.cjs',dialog='dialogue-072-revision-fence.cjs';
 const src=fs.readFileSync(p.join(dir,name),'utf8'),old=fs.readFileSync(p.join(dir,launch),'utf8');
 const interactionTool=p.join(__dirname,'stage-interaction-fault-hold.cjs');
 if(sha(fs.readFileSync(interactionTool))!=='4cb7ab1983319e91cbfca3eeddbb8aa6239357461f4a714978f99f3131ba4189')throw Error('unexpected Interaction correction');
 const dialogSource=fs.readFileSync(p.join(dir,dialog)),dialogNext=require(interactionTool).transform(dialogSource);
 if(sha(src)!=='fbc33111e96e2dbe4f9d1ae56e6d5259892cad27ba6b8c0808e281a5c813f301'||sha(old)!=='bf419c052aa02691fb74c7bfce808021b35c14289d60624703a6cd69f4f1b90f')throw Error('unexpected v2 inputs');
 if(fs.existsSync(p.join(dir,'Runs-v2')))throw Error('fresh extracted input required');
 // Generate exact successor outputs in private scratch to compute launcher pins.
 const tmp=fs.mkdtempSync(p.join(require('node:os').tmpdir(),'mhac-integration-hold-'));
 let next,hashes;
 try{
  fs.cpSync(p.join(input,'cumulative-v1/source/integration'),tmp,{recursive:true});
  require(p.join(tmp,'build-live-v78.cjs')).build();
  fs.writeFileSync(p.join(tmp,name),src,{flag:'wx'});
  require(p.join(tmp,name)).stage(tmp);
  const corrected=correct(fs.readFileSync(p.join(tmp,'live-v78-revision-fence.cjs'),'utf8'),fs.readFileSync(p.join(tmp,'live-v78-revision-fence.html'),'utf8'));
  // Embed the exact transformation inside the existing generator, before writing outputs.
  next=src;
  next=replace(next," fs.writeFileSync(p.join(dir,'live-v78-revision-fence.cjs'),server,{flag:'wx'});",` ({server,html}=(${correct.toString()})(server,html));\n fs.writeFileSync(p.join(dir,'live-v78-revision-fence.cjs'),server,{flag:'wx'});`);
  // correct() references local shared sha, replace and hold.
  next=replace(next,"function stage(dir){",`const hold=${JSON.stringify(hold)};\nfunction stage(dir){`);
  hashes={server:sha(corrected.server),html:sha(corrected.html),generator:sha(next)};
 }finally{fs.rmSync(tmp,{recursive:true,force:true});}
 let launcher=replace(old,sha(src),hashes.generator);
 launcher=replace(launcher,'4bc9f2fe7a41facfcc73f0aafc65ed2e222ce331222a658f673b3cec7c9dd49c',hashes.server);
 launcher=replace(launcher,'ed04b662355dbd28db4d93c82f957c8cc40ace3f490e5764351128598f243f12',hashes.html);
 launcher=replace(launcher,sha(dialogSource),sha(dialogNext));
 launcher=replace(launcher,"'Session closed; lock released.'","'Session closed; inspect any retained fault lock.'");
 fs.mkdirSync(dest);fs.cpSync(p.join(input,'cumulative-v1'),p.join(dest,'cumulative-v1'),{recursive:true});
 const out=p.join(dest,'cumulative-v2-staging');fs.mkdirSync(out);
 fs.writeFileSync(p.join(out,name),next,{flag:'wx'});fs.writeFileSync(p.join(out,launch),launcher,{flag:'wx'});
 fs.writeFileSync(p.join(out,dialog),dialogNext,{flag:'wx'});
 return {...hashes,dialogue:sha(dialogNext),launcher:sha(launcher)};
}
module.exports={stage,correct};
if(require.main===module){if(process.argv.length!==4)throw Error('Usage: node stage-integration-fault-hold.cjs EXTRACTED_V2 NEW_DEST');console.log(JSON.stringify(stage(process.argv[2],process.argv[3])));}
