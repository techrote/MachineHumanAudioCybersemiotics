'use strict';
// Refs #512. Native HTTP + actual served JS under a minimal DOM; not browser qualification.
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),assert=require('node:assert/strict'),vm=require('node:vm'),{once}=require('node:events');
require('./build-live-v78.cjs').build();const {create}=require('./live-v78.cjs');
(async()=>{const root=fs.mkdtempSync(path.join(os.tmpdir(),'mhac78-replay-')),dir=path.join(root,'session');let server,checks=0;const eq=(a,b)=>{assert.deepEqual(a,b);checks++;};
try{server=create(dir);await once(server,'listening');const base=`http://127.0.0.1:${server.address().port}`;const html=await(await fetch(base)).text(),headers={'X-MHAC-Token':html.match(/const token='([a-f0-9]+)'/)[1]};
const post=async b=>{const r=await fetch(base+'/action',{method:'POST',headers:{...headers,Origin:base,'Content-Type':'application/json'},body:JSON.stringify(b)});eq(r.status,200);};
await post({op:'preset',name:'arbitration',policy:'fifo'});await post({op:'step'});await post({op:'step'});
const state=await(await fetch(base+'/state',{headers})).json(),audio=i=>fetch(base+'/audio/'+i,{headers});eq(state.recordings.length,2);
const file=path.join(dir,state.recordings[1].relative),good=fs.readFileSync(file),bad=Buffer.from(good);bad[44]^=1;
eq(Buffer.from(await(await audio(1)).arrayBuffer()),good);fs.writeFileSync(file,bad);eq((await audio(1)).status,400);fs.writeFileSync(file,good.subarray(0,-2));eq((await audio(1)).status,400);fs.unlinkSync(file);eq((await audio(1)).status,400);fs.writeFileSync(file,good);eq(Buffer.from(await(await audio(1)).arrayBuffer()),good);eq(await(await fetch(base+'/state',{headers})).json(),state);
// Run actual inline application, with only DOM/media plumbing simulated.
const elements=new Map(),ctx={clearRect(){},beginPath(){},moveTo(){},lineTo(){},stroke(){}};
function el(id){if(!elements.has(id))elements.set(id,{value:'',textContent:'',src:'',width:1000,height:100,volume:1,pause(){},load(){},removeAttribute(k){if(k==='src')this.src='';},getContext(){return ctx;},replaceChildren(){},append(){},click(){return this.onclick?.();}});return elements.get(id);}
let serial=0,delay=null;const box=vm.createContext({document:{getElementById:el,createElement:()=>el('temp')},Option:function(l,v){this.value=v;},URL:{createObjectURL:()=>`blob:${++serial}`,revokeObjectURL(){}},Blob,DataView,setTimeout,fetch:async (url,opts)=>{const r=await fetch(base+url,opts);if(delay&&url==='/audio/0'){const d=delay;delay=null;await d;}return r;}});
const code=html.match(/<script>([\s\S]*?)<\/script>/)[1].replace(/refresh\(\);\s*$/,'');vm.runInContext(code,box);box.fixture=state;vm.runInContext('current=fixture',box);
const select=i=>{el('recording').value=String(i);el('recording').onchange?.();};
select(0);await el('loadAudio').onclick();eq(el('audio').src,'blob:1');eq(el('audio').volume,.12);
select(1);eq(el('audio').src,'');fs.writeFileSync(file,bad);await el('loadAudio').onclick();eq(el('audio').src,'');eq(el('status').textContent,'Command refused');fs.writeFileSync(file,good);
await el('loadAudio').onclick();eq(el('audio').src,'blob:2');eq(el('waveInfo').textContent.includes(state.recordings[1].sha256),true);
let release;delay=new Promise(r=>release=r);select(0);const pending=el('loadAudio').onclick();select(1);release();await pending;eq(el('audio').src,'');await el('loadAudio').onclick();eq(el('audio').src,'blob:3');eq(el('waveInfo').textContent.includes(state.recordings[1].sha256),true);
console.log('PASS',checks,'live recording integrity and selection checks (native HTTP + stub DOM)');
}finally{if(server)await new Promise(r=>server.close(r));fs.rmSync(root,{recursive:true,force:true});}})().catch(e=>{console.error(e);process.exitCode=1;});
