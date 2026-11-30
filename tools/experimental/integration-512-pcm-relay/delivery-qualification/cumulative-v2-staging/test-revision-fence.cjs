'use strict';
// Refs #456 #512. Author-side synthetic HTTP regression; no owner session or playback.
const fs=require('node:fs'),p=require('node:path'),os=require('node:os'),c=require('node:crypto'),a=require('node:assert/strict'),{once}=require('node:events');
const blob=b=>c.createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex');
const base=p.resolve(__dirname,'../cumulative-v1'),entry='source/interaction/dialogue-072.cjs';
const pinsBytes=fs.readFileSync(p.join(base,'pins.json')),pins=JSON.parse(pinsBytes);
a.equal(process.version,'v22.16.0');a.equal(blob(pinsBytes),'66f95e86ada3c02c438a0ce9e2510cea84014ece');a.equal(Object.keys(pins).length,62);
for(const [n,h] of Object.entries(pins))a.equal(blob(fs.readFileSync(p.join(base,n))),h,n);
a.equal(pins[entry],'90e93ab00d50fbea448d02e23b6d377d3af90008');
const replacement=fs.readFileSync(p.join(__dirname,'dialogue-072-revision-fence.cjs'));
a.equal(blob(replacement),'b4a7a7b6aeb90df9c21275626b7cbf6e62364f22');
const root=fs.mkdtempSync(p.join(os.tmpdir(),'mhac revision '));let checks=0;
const eq=(x,y)=>{a.deepEqual(x,y);checks++;};
const send=(op,id,loss='clean')=>({type:'send',op,id,seq:1,prev:0,loss});
const local=type=>({type});
function snapshot(dir){const out={};function walk(d){for(const x of fs.readdirSync(d,{withFileTypes:true})){const f=p.join(d,x.name);if(x.isDirectory())walk(f);else out[p.relative(dir,f)]=blob(fs.readFileSync(f));}}walk(dir);return out;}
async function scenario(mode){
 const stage=p.join(root,mode),session=p.join(stage,'session');fs.mkdirSync(stage);
 for(const n of Object.keys(pins).filter(n=>n.startsWith('source/interaction/')))fs.copyFileSync(p.join(base,n),p.join(stage,p.basename(n)));
 if(mode==='candidate')fs.writeFileSync(p.join(stage,'dialogue-072.cjs'),replacement);
 const server=require(p.join(stage,'dialogue-072.cjs')).serve(session,0);
 try{
  if(!server.listening)await once(server,'listening');const url='http://127.0.0.1:'+server.address().port;
  const page=await (await fetch(url)).text(),token=/const T="([0-9a-f]{48})"/.exec(page)[1];
  async function request(action,revision){const headers={'X-Desk':token,'Content-Type':'application/json'};if(revision!==undefined)headers['X-Desk-Revision']=String(revision);const r=await fetch(url+(action?'/action':'/state'),{method:action?'POST':'GET',headers,body:action?JSON.stringify(action):undefined});return [r.status,await r.json()];}
  async function state(){const [status,v]=await request();a.equal(status,200);return v;}
  async function step(action,result){const [status,v]=await request(action,(await state()).trace.length);eq(status,200);eq(v.trace.at(-1).result,result);return v;}
  async function refused(action,rev,status){const before=await state(),files=snapshot(session),[code,v]=await request(action,rev);eq(code,status);eq(await state(),before);eq(snapshot(session),files);if(code===409)eq(v.current,before);}
  eq((await state()).trace.length,0);
  if(mode==='candidate'){await refused(send('observe',23),undefined,428);await refused(send('observe',23),'00',400);}
  await step(send('observe',23),'observed');await step(send('apply',23,'reply'),'unknown: no authenticated reply');const first=(await step(send('intent',23),'applied')).trace.length;
  const firstAck=(await step(local('commit'),'committed')).trace.length;await step(local('ack'),'acknowledged');await step(send('release',23),'released');await step(local('reopen'),'simulated world reopened');await step(send('observe',24),'observed');await step(send('apply',24,'reply'),'unknown: no authenticated reply');const second=await step(send('intent',24),'applied');eq(second.requester.app.delivery.id,24);eq(second.requester.app.effects,1);
  if(mode==='frozen'){const [status,v]=await request(local('commit'),first);eq(status,200);eq(v.requester.app.delivery.id,24);eq(v.requester.app.effects,2);const [ack,w]=await request(local('ack'),firstAck);eq(ack,200);eq(w.requester.app.delivery,null);return {staleCommit:status,staleAck:ack};}
  await refused(local('commit'),first,409);const rev=second.trace.length,answers=await Promise.all([request(local('commit'),rev),request(local('commit'),rev)]);eq(answers.map(x=>x[0]).sort(),[200,409]);const final=await state();eq(final.trace.length,rev+1);eq(final.requester.app.effects,2);await refused(local('ack'),firstAck,409);await step(local('ack'),'acknowledged');await refused(local('ack'),rev+1,409);return {staleCommit:409,staleAck:409,race:answers.map(x=>x[0]).sort()};
 }finally{await new Promise((resolve,reject)=>server.close(err=>err?reject(err):resolve()));a.equal(fs.existsSync(session+'.dialogue072.lock'),false);}
}
(async()=>{try{const frozen=await scenario('frozen'),candidate=await scenario('candidate');console.log(JSON.stringify({result:'PASS',checks,frozen,candidate,node:process.version,scope:'author-side synthetic HTTP regression'},null,2));}finally{fs.rmSync(root,{recursive:true,force:true});}})().catch(e=>{console.error(e);process.exitCode=1;});
