'use strict';
// Refs #456/#512. Optional authoring UI, not a new protocol or authority boundary.
const fs=require('node:fs'),p=require('node:path'),crypto=require('node:crypto');
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const BASE='0362442f2033d1e1f9f8ee982b9b2283e35621891ce6118d720db34a03d87a9b';
const LAUNCH='e770ce24825ba763d08ac40fa8906ecbcc1a89a27c6182967462718fed96ec36';
function parsePlan(raw){
 if(typeof raw!=='string'||raw.length>24000)throw Error('Plan exceeds text limit');
 const v=JSON.parse(raw),keys=(o,k)=>o&&typeof o==='object'&&!Array.isArray(o)&&Object.keys(o).sort().join(',')===k;
 if(!keys(v,'schema,steps')||v.schema!=='mhac-dialogue-plan-1'||!Array.isArray(v.steps)||v.steps.length<1||v.steps.length>32)throw Error('Expected schema mhac-dialogue-plan-1 and 1–32 steps');
 return v.steps.map(s=>{
  if(!keys(s,'action,expect')||typeof s.expect!=='string'||s.expect.length<1||s.expect.length>80)throw Error('Each step needs action and expected requester result');
  const a=s.action;
  if(!a||!Number.isInteger(a.id)||a.id<23||a.id>28)throw Error('Intent must be 23–28');
  if(a.type==='send'){
   if(!keys(a,'id,loss,op,prev,seq,type')||!['observe','apply','intent','query','skip','release'].includes(a.op)||!['clean','request','reply'].includes(a.loss)||a.seq!==1||a.prev!==0)throw Error('Composer supports sequence 1, predecessor 0, and six send operations');
  }else if(!keys(a,'id,type')||!['commit','ack'].includes(a.type))throw Error('Unsupported local action');
  return [a,s.expect,'Custom plan; expected requester result: '+s.expect];
 });
}
function nextPlan(steps,v){
 const n=v.trace.length,q=v.requester,a=steps[n]?.[0],k=q.knowledge,d=q.app.delivery;
 if(n>steps.length||!v.trace.every((t,i)=>t.result===steps[i][1]&&Object.keys(t.action).length===Object.keys(steps[i][0]).length&&Object.entries(steps[i][0]).every(([key,x])=>t.action[key]===x)))return 'History or requester result differs; stop and inspect.';
 if(!a)return null;
 if(n>=v.limit||q.pending)return 'No available action slot or pending request.';
 const known=(op,result)=>k?.op===op&&k.id===a.id&&k.seq===1&&k.result===result;
 if(a.type==='commit'&&!(d?.id===a.id&&!d.committed&&known('intent',d.result)))return 'Commit requires matching authenticated terminal intent and pending delivery.';
 if(a.type==='ack'&&!(d?.id===a.id&&d.committed))return 'Acknowledge requires matching committed delivery.';
 if(a.type==='send'&&d)return 'Resolve the pending local delivery first.';
 if(a.op==='release'&&!(a.id===q.app.floor&&q.releaseConfirmed<a.id))return 'Release requires a locally acknowledged, not yet confirmed prefix.';
 if(a.op==='query'&&!q.observations[a.id+':1'])return 'Query requires a correlated observation.';
 if(a.op==='apply'){
  if(!q.observations[a.id+':1']||q.app.floor>=a.id)return 'Apply requires a live correlated observation.';
  const prior=v.trace.filter(t=>t.action.op==='apply'&&t.action.id===a.id);
  if(!prior.length){if(!known('observe','observed'))return 'First APPLY requires matching authenticated observation.';}
  else {
   const t=v.trace.slice(-2),same=(r,op,result)=>r?.action.op===op&&r.action.id===a.id&&r.result===result;
   if(prior.at(-1).result!=='unknown: no authenticated reply'||!same(t[0],'intent','allocated')||!same(t[1],'query','unseen')||!known('query','unseen'))return 'Repeat APPLY requires unknown prior outcome, then ALLOCATED intent and exact UNSEEN query.';
  }
 }
 return null;
}
function installComposer(){
 let armed=null;
 const mode=$('repairMode'),edit=$('composerText'),note=$('composerNote');
 const send=(op,loss='clean')=>({type:'send',op,id:23,seq:1,prev:0,loss});
 const local=type=>({type,id:23});
 const presets={clean:[[send('observe'),'observed'],[send('apply'),'applied'],[send('intent'),'applied'],[local('commit'),'committed'],[local('ack'),'acknowledged'],[send('release'),'released']],request:[[send('observe'),'observed'],[send('apply','request'),'unknown: no authenticated reply'],[send('intent'),'allocated'],[send('query'),'unseen'],[send('apply'),'applied'],[send('intent'),'applied'],[local('commit'),'committed'],[local('ack'),'acknowledged'],[send('release'),'released']]};
 function load(){if(held||busy)return;edit.value=JSON.stringify({schema:'mhac-dialogue-plan-1',steps:presets[$('composerPreset').value].map(([action,expect])=>({action,expect}))},null,2);disarm();}
 function disarm(){armed=null;note.textContent='Edited or loaded; validate and arm before executing.';if(mode.value==='custom'&&current&&!held)guide(current);}
 edit.oninput=disarm;$('composerLoad').onclick=load;
 $('composerArm').onclick=()=>{if(held||busy||!current)return;try{armed=parsePlan(edit.value);mode.value='custom';note.textContent='Plan armed. Review and run each displayed command deliberately.';guide(current);}catch(e){disarm();note.textContent=e.message;}};
 $('composerSave').onclick=()=>{if(held||busy)return;try{const steps=parsePlan(edit.value).map(([action,expect])=>({action,expect}));const u=URL.createObjectURL(new Blob([JSON.stringify({schema:'mhac-dialogue-plan-1',steps},null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=u;a.download='mhac-dialogue-plan.json';a.click();setTimeout(()=>URL.revokeObjectURL(u),1000);}catch(e){note.textContent=e.message;}};
 load();
 return v=>{if(!armed){note.textContent='Validate and arm an editable plan first.';return null;}const why=nextPlan(armed,v);if(why){note.textContent=why;return null;}note.textContent='Plan matches requester history; '+v.trace.length+' / '+armed.length+' actions.';return armed;};
}
function stage(src,dest){
 const old=p.join(src,'cumulative-v2-staging'),entry=fs.readFileSync(p.join(old,'dialogue-072-revision-fence.cjs')),launcher=fs.readFileSync(p.join(old,'launch-v2.cjs'));
 if(sha(entry)!==BASE||sha(launcher)!==LAUNCH)throw Error('Pinned predecessor mismatch');
 if(fs.existsSync(dest))throw Error('Destination already exists');
 let s=entry.toString();function replace(a,b){if(s.split(a).length!==2)throw Error('Anchor mismatch: '+a.slice(0,70));s=s.replace(a,()=>b);}
 replace('</select></label><p id="guideProgress"','<option value="custom">Editable scenario composer</option></select></label><p id="guideProgress"');
 replace('</button></section><section><h2>Requester dialogue','</button><details><summary>Compose a custom scenario</summary><p>Load a starting plan, edit JSON or paste a saved plan, then validate and arm. The composer stops on unexpected results; no automatic execution. Supports 1–32 actions, intents 23–28, sequence 1.</p><label>Starting plan <select id="composerPreset"><option value="clean">Clean delivery</option><option value="request">Request-erasure repair</option></select></label><button id="composerLoad">Load preset</button><textarea id="composerText" aria-label="Editable scenario JSON" rows="16" maxlength="24000" style="width:100%;box-sizing:border-box;font:14px monospace"></textarea><button id="composerArm">Validate and arm</button><button id="composerSave">Export plan JSON</button><p id="composerNote" role="status"></p></details></section><section><h2>Requester dialogue');
 replace("mode==='original'?plan:repairPlan(mode,v)","mode==='original'?plan:mode==='custom'?customPlan(v):repairPlan(mode,v)");
 replace("$('guideNext').onclick=",parsePlan.toString()+'\n'+nextPlan.toString()+'\n'+installComposer.toString()+'\nconst customPlan=installComposer();\n$(\'guideNext\').onclick=');
 replace("querySelectorAll('button,input,select')","querySelectorAll('button,input,select,textarea')");
 fs.cpSync(src,dest,{recursive:true,errorOnExist:true});const out=p.join(dest,'cumulative-v2-staging');fs.writeFileSync(p.join(out,'dialogue-072-revision-fence.cjs'),s);fs.writeFileSync(p.join(out,'launch-v2.cjs'),launcher.toString().replace(BASE,sha(s)));return {dialogue:sha(s),launcher:sha(fs.readFileSync(p.join(out,'launch-v2.cjs')))};
}
module.exports={parsePlan,nextPlan,stage};
if(require.main===module)console.log(JSON.stringify(stage(process.argv[2],process.argv[3]),null,2));
