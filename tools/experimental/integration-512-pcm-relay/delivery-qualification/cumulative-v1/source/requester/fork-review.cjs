'use strict';
// Refs #512 #456 #873. Offline evaluator only: not a requester policy oracle.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const resume=require('./resume-scheduler.cjs'),m=require('./requester-scheduler.cjs'),audition=require('./audition-session.cjs');
const policies=['data-first','ack-first','reserve'];
const hash=b=>crypto.createHash('sha256').update(b).digest('hex');
const blob=b=>crypto.createHash('sha1').update(`blob ${b.length}\0`).update(b).digest('hex');
function buildReview(root,out,cp){
  for(const [f,pin] of [['resume-scheduler.cjs','817c8a8dfaf7be21ab08b2a050f8f510fb7e8d5b'],['audition-session.cjs','f1ad58dd05bd5c96517ea1821d8772dcbdbdbb7e']])assert.equal(blob(fs.readFileSync(path.join(__dirname,f))),pin);
  const prefix=cp.steps.length,config=cp.config;
  let common=null,local=null;const rows=[];
  for(const choice of policies){
    const dir=path.join(out,choice);fs.mkdirSync(dir);const staged=path.join(dir,'staged'),pins=resume.prepare(root,staged),s=resume.start(staged,pins,config,cp,audition.session);
    const witness={view:s.view(),pcm:Array.from({length:prefix},(_,i)=>hash(s.slotWav(i)))};
    if(common===null){common=witness;local=m.suggest(witness.view);}else assert.deepEqual(witness,common,'fork prefix diverged');
    s.step(choice);while(s.view())s.step(m.suggest(s.view()));const result=s.finish();
    assert.deepEqual(result.requester.decisions.slice(0,prefix),cp.steps);m.save(dir,result,pins);
    const wav=fs.readFileSync(path.join(dir,'session.wav'));assert.equal(wav.length,672044);
    rows.push({choice,localSuggestion:choice===local,decisions:result.requester.decisions,metrics:result.evaluator.metrics,final:result.requester.final,wavSha256:hash(wav),forkSlotWavSha256:hash(s.slotWav(prefix))});
    fs.writeFileSync(path.join(dir,'fork-slot.wav'),s.slotWav(prefix),{flag:'wx'});
  }
  const receipt={schema:'mhac-requester-fork-review-v1',scope:'Retrospective synthetic evaluator; not requester knowledge, authenticated delivery, or policy optimality.',config,prefix,checkpoint:cp,common,localSuggestion:local,rows};
  fs.writeFileSync(path.join(out,'review.json'),JSON.stringify(receipt,null,2)+'\n',{flag:'wx'});
  const esc=x=>String(x).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
  const cards=rows.map(r=>`<section><h2>${r.choice}${r.localSuggestion?' (local suggestion)':''}</h2><p>Decisions: ${esc(r.decisions.join(' / '))}</p><h3>Requester final observation</h3><pre>${esc(JSON.stringify(r.final,null,2))}</pre><h3>Separate evaluator ground truth</h3><pre>${esc(JSON.stringify(r.metrics,null,2))}</pre><p>Fork slot ${prefix+1}: </p><audio controls preload="none" src="${r.choice}/fork-slot.wav"></audio><p>Complete channel:</p><audio controls preload="none" src="${r.choice}/session.wav"></audio><p><a href="${r.choice}/requester.json">Requester log</a> · <a href="${r.choice}/evaluator.json">Evaluator log</a></p></section>`).join('');
  fs.writeFileSync(path.join(out,'index.html'),`<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MHAC retrospective fork review</title><style>body{font:16px system-ui;margin:2rem;max-width:1200px}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(270px,1fr));gap:1rem}section{border:1px solid #888;padding:1rem}pre{white-space:pre-wrap;overflow-wrap:anywhere}audio{width:100%}</style><h1>Retrospective acoustic fork review</h1><p>${esc(config.name)} / ${esc(config.mode)} / source ${config.source}. Common prefix: ${prefix} completed slots. Change only the next decision, then follow the local suggestion. Ground truth below is not available to the live requester; no universal ranking. Start audio manually at low volume.</p><a href="review.json">Complete review receipt</a><main>${cards}</main></html>`,{flag:'wx'});
  return receipt;
}
// The caller owns a new output directory exclusively. Stage privately in the
// same parent, reserve the final name without replacement, and publish the
// completion receipt last. Ordinary exceptions roll back this invocation only;
// process/power loss is not a crash-durability guarantee.
function review(root,out,file){
  const dest=path.resolve(out),parent=path.dirname(dest);
  if(fs.existsSync(dest))throw Error('output already exists: '+dest);
  const cp=resume.load(file),work=fs.mkdtempSync(path.join(parent,'.mhac-fork-'));
  let reserved=false;
  try{
    const receipt=buildReview(root,work,cp);
    fs.mkdirSync(dest);reserved=true; // exclusive, even if another review won the race
    for(const name of [...policies,'index.html','review.json'])
      fs.renameSync(path.join(work,name),path.join(dest,name));
    return receipt;
  }catch(error){
    if(reserved)fs.rmSync(dest,{recursive:true,force:true});
    throw error;
  }finally{fs.rmSync(work,{recursive:true,force:true});}
}
module.exports={review};
if(require.main===module){const [root,out,file]=process.argv.slice(2);assert(root&&out&&file&&process.argv.length===5,'node fork-review.cjs PINNED NEW_OUTPUT CHECKPOINT.json');const r=review(root,out,file);console.log(JSON.stringify(r.rows.map(({choice,metrics,wavSha256})=>({choice,metrics,wavSha256})),null,2));}
