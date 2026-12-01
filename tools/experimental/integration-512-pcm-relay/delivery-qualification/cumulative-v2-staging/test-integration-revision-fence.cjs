'use strict';
// Refs #512. Native synthetic HTTP only. Run with Node 22.16.0 and extracted cumulative-v1.
const fs=require('node:fs'),p=require('node:path'),os=require('node:os'),c=require('node:crypto'),a=require('node:assert/strict'),{once}=require('node:events');
const hash=b=>c.createHash('sha256').update(b).digest('hex'),blob=b=>c.createHash('sha1').update('blob '+b.length+'\0').update(b).digest('hex');
const base=p.resolve(process.argv[2]||p.join(__dirname,'../cumulative-v1')),manifest=fs.readFileSync(p.join(base,'pins.json')),pins=JSON.parse(manifest);
a.equal(process.version,'v22.16.0');a.equal(blob(manifest),'66f95e86ada3c02c438a0ce9e2510cea84014ece');a.equal(Object.keys(pins).length,62);
for(const [n,h] of Object.entries(pins))a.equal(blob(fs.readFileSync(p.join(base,n))),h,n);
const root=fs.mkdtempSync(p.join(os.tmpdir(),'mhac integration fence '));let checks=0;
const eq=(x,y)=>{a.deepEqual(x,y);checks++;};
function snapshot(dir){const out={};function walk(d){for(const x of fs.readdirSync(d,{withFileTypes:true})){const f=p.join(d,x.name);if(x.isDirectory())walk(f);else out[p.relative(dir,f)]=hash(fs.readFileSync(f));}}if(fs.existsSync(dir))walk(dir);return out;}
async function scenario(mode){
 const stage=p.join(root,mode),session=p.join(stage,'session');fs.mkdirSync(stage);
 for(const n of Object.keys(pins).filter(n=>n.startsWith('source/integration/')))fs.copyFileSync(p.join(base,n),p.join(stage,p.basename(n)));
 require(p.join(stage,'build-live-v78.cjs')).build();const orig=p.join(stage,'live-v78.cjs');let entry=orig,generated;
 if(mode==='candidate'){generated=require('./integration-revision-fence.cjs').stage(stage);entry=p.join(stage,'live-v78-revision-fence.cjs');}
 else {const b=fs.readFileSync(orig,'utf8').replace('dir=path.resolve(dir);','dir=path.resolve(dir);dir=fs.existsSync(dir)?fs.realpathSync(dir):path.join(fs.realpathSync(path.dirname(dir)),path.basename(dir));');eq(hash(b),'9e845c9863fc5cbd5b0aab64a12a5e5a37376f624cb9753bb1764fd623b621fb');fs.writeFileSync(orig,b);}
 const server=require(entry).create(session,0);
 try{
  if(!server.listening)await once(server,'listening');const url='http://127.0.0.1:'+server.address().port;
  const page=await (await fetch(url)).text(),token=/const token='([0-9a-f]{48})'/.exec(page)[1];
  async function req(action,revision){const headers={'X-MHAC-Token':token,'Content-Type':'application/json',Origin:url};if(revision!==undefined)headers['X-MHAC-Revision']=revision;const r=await fetch(url+(action?'/action':'/state'),{method:action?'POST':'GET',headers,body:action?JSON.stringify(action):undefined});return {status:r.status,body:await r.json(),rev:r.headers.get('X-MHAC-Revision')};}
  async function state(){const r=await req();a.equal(r.status,200);if(mode==='candidate')eq(r.rev,hash(JSON.stringify(r.body)));return r;}
  async function step(op,revision){const r=await req(op,revision);eq(r.status,200);if(mode==='candidate')eq(r.rev,hash(JSON.stringify(r.body.state)));return r;}
  async function refused(op,rev,status){const before=await state(),files=snapshot(session),r=await req(op,rev);eq(r.status,status);eq((await state()).body,before.body);eq(snapshot(session),files);if(status===409){eq(r.body.current,before.body);eq(r.rev,before.rev);}return r;}
  const initial=await state();eq(initial.body,{initialized:false});const preset={op:'preset',name:'arbitration',policy:'dependency'};
  if(mode==='candidate'){await refused(preset,undefined,428);await refused(preset,'00',400);}
  const loaded=await step(preset,initial.rev??undefined);eq(loaded.body.state.scheduler.spent,0);
  const stale=loaded.rev??'0'.repeat(64),first=await step({op:'step'},stale);eq(first.body.state.scheduler.jobs.filter(j=>j.attempts.length>0).length,1);
  if(mode==='frozen'){const r=await step({op:'step'},stale);eq(r.body.state.scheduler.spent,first.body.state.scheduler.spent*2);eq(r.body.state.recordings.length,2);return {staleDispatch:r.status,charged:r.body.state.scheduler.spent,recordings:r.body.state.recordings.map(w=>w.sha256)};}
  await refused({op:'step'},stale,409);await refused({op:'repair-preview',id:'1:1'},stale,409);const fresh=await state();eq(fresh.rev,first.rev);
  const race=await Promise.all([req({op:'step'},fresh.rev),req({op:'step'},fresh.rev)]);eq(race.map(r=>r.status).sort(),[200,409]);const end=await state();eq(end.body.scheduler.spent,first.body.state.scheduler.spent*2);eq(end.body.recordings.length,2);
  await refused({op:'step'},fresh.rev,409);for(let i=0;i<end.body.recordings.length;i++){const w=end.body.recordings[i],r=await fetch(url+'/audio/'+i,{headers:{'X-MHAC-Token':token}});eq(r.status,200);eq(hash(Buffer.from(await r.arrayBuffer())),w.sha256);}
  return {staleDispatch:409,charged:end.body.scheduler.spent,generated,recordings:end.body.recordings.map(w=>w.sha256)};
 }finally{await new Promise((resolve,reject)=>server.close(err=>err?reject(err):resolve()));eq(fs.existsSync(session+'.live75.lock'),false);}
}
(async()=>{try{const frozen=await scenario('frozen'),candidate=await scenario('candidate');eq(frozen.recordings,candidate.recordings);console.log(JSON.stringify({result:'PASS',checks,frozen,candidate,node:process.version,scope:'author-side synthetic HTTP regression'},null,2));}finally{fs.rmSync(root,{recursive:true,force:true});}})().catch(e=>{console.error(e);process.exitCode=1;});
