'use strict';
// Refs #456/#512. Additive experimental successor; never edit the v2 input.
const fs=require('node:fs'),p=require('node:path'),c=require('node:crypto');
const sha=b=>c.createHash('sha256').update(b).digest('hex');
const dialogPin='b4696e92afcc7f6e9132e9e6984b133951828c4850ca0bbf9e0e24723991d4dd';
function replace(s,a,b){if(s.split(a).length!==2)throw Error('unexpected anchor: '+a);return s.replace(a,()=>b);}
function transform(source){
 if(sha(source)!==dialogPin)throw Error('unexpected dialogue source');
 let s=source.toString('utf8');
 s=replace(s,' const trace=read(log);',' let fault=false;\n const hold=()=>{if(fault)throw Error("Persistence outcome uncertain. Session held; preserve files and lock. Do not retry.");};\n const trace=read(log);');
 s=replace(s,' function view(){',' function view(){hold();');
 s=replace(s,' function action(a){consistent();',' function perform(a){consistent();');
 s=replace(s,"  trace.push(row);fs.writeFileSync(log+'.tmp',JSON.stringify(trace,null,2)+'\\n');fs.renameSync(log+'.tmp',log);return view();","  fs.writeFileSync(log+'.tmp',JSON.stringify([...trace,row],null,2)+'\\n');fs.renameSync(log+'.tmp',log);trace.push(row);return view();");
 s=replace(s,' function audio(n,name){',` // Only known pre-mutation domain refusals with unchanged visible state are retryable.
 const ordinary=new Set(['Session action limit','action','send domain','No pending application delivery','intent','unknown action','pending or exhausted','domain','release requires locally acknowledged prefix','intent enquiry domain or delivery pending','fresh execution not authorized','unexpected predecessor','no correlated observation','requester capacity','pending','revision exhausted','application fence']);
 function action(a){hold();try{return perform(a);}catch(e){
  let safe=false;
  if(ordinary.has(e.message)&&!e.code)try{
   consistent();const next=String(trace.length+1).padStart(2,'0');
   safe=JSON.stringify(read(log))===JSON.stringify(trace)&&!fs.existsSync(log+'.tmp')&&!['tx','rx','cue'].some(n=>fs.existsSync(p.join(root,next+'-'+n+'.wav')));
  }catch{}
  if(!safe){fault=true;hold();}throw e;
 }}
 function audio(n,name){hold();`);
 s=replace(s,'return {view,action,audio,revision:()=>trace.length};','return {view,action,audio,revision:()=>trace.length,faulted:()=>fault};');
 s=replace(s,'if(held){fs.unlinkSync(lock);held=false;}','if(held&&!d?.faulted()){fs.unlinkSync(lock);held=false;}');
 s=replace(s,"if(req.method==='GET'&&req.url==='/state')return send(200,d.view());","if(d.faulted())return send(503,{error:'Persistence outcome uncertain. Session held; preserve files and lock. Do not retry.'});if(req.method==='GET'&&req.url==='/state')return send(200,d.view());");
 s=replace(s,'catch(e){send(400,{error:e.message});}','catch(e){send(d.faulted()?503:400,{error:e.message});}');
 return s;
}
function stage(input,dest){
 input=p.resolve(input);dest=p.resolve(dest);
 if(fs.existsSync(dest)||p.relative(input,dest).split(p.sep)[0]!=='..')throw Error('fresh destination outside input required');
 const dir=p.join(input,'cumulative-v2-staging'),name='dialogue-072-revision-fence.cjs',launch='launch-v2.cjs';
 const source=fs.readFileSync(p.join(dir,name)),old=fs.readFileSync(p.join(dir,launch),'utf8');
 if(sha(old)!=='bf419c052aa02691fb74c7bfce808021b35c14289d60624703a6cd69f4f1b90f')throw Error('unexpected launcher source');
 if(fs.existsSync(p.join(dir,'Runs-v2')))throw Error('use freshly extracted runtime, not an active or used package');
 const next=transform(source);let launcher=replace(old,dialogPin,sha(next));
 launcher=replace(launcher,"!['integration','interaction'].includes(kind)","kind!=='interaction'");
 launcher=replace(launcher,"'Session closed; lock released.'","'Session closed; inspect any retained fault lock.'");
 fs.mkdirSync(dest);fs.cpSync(p.join(input,'cumulative-v1'),p.join(dest,'cumulative-v1'),{recursive:true});
 const out=p.join(dest,'cumulative-v2-staging');fs.mkdirSync(out);
 fs.writeFileSync(p.join(out,name),next,{flag:'wx'});fs.writeFileSync(p.join(out,launch),launcher,{flag:'wx'});
 fs.copyFileSync(p.join(dir,'integration-revision-fence.cjs'),p.join(out,'integration-revision-fence.cjs'),fs.constants.COPYFILE_EXCL);
 return {dialogue:sha(next),launcher:sha(launcher)};
}
module.exports={stage,transform};
if(require.main===module){if(process.argv.length!==4)throw Error('Usage: node stage-interaction-fault-hold.cjs EXTRACTED_V2 NEW_DEST');console.log(JSON.stringify(stage(process.argv[2],process.argv[3])));}
