'use strict';
// Refs #456: native HTTP + deterministic JS event-order regression, not browser qualification.
const fs=require('node:fs'),os=require('node:os'),path=require('node:path'),vm=require('node:vm'),assert=require('node:assert/strict'),{once}=require('node:events');
const {desk,serve}=require('./dialogue-072.cjs');
(async()=>{const root=fs.mkdtempSync(path.join(os.tmpdir(),'mhac072-selection-'));const session=path.join(root,'session with spaces');let server,n=0;
 const eq=(a,b)=>{assert.deepEqual(a,b);n++;};
 try{const d=desk(session);d.action({type:'send',op:'observe',id:23,seq:1,prev:0,loss:'clean'});d.action({type:'reopen'});server=serve(session,0);await once(server,'listening');const base=`http://127.0.0.1:${server.address().port}`;
 const html=await(await fetch(base+'/')).text(),script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
 const elements=new Map(),pending=[],canvas={clearRect(){},beginPath(){},moveTo(){},lineTo(){},stroke(){}};
 function el(id){if(!elements.has(id))elements.set(id,{value:'',dataset:{},textContent:'',src:'',paused:false,width:9,height:100,append(){},replaceChildren(){},pause(){this.paused=true;},removeAttribute(k){this[k]='';},load(){},getContext(){return canvas;}});return elements.get(id);}
 const document={getElementById:el,createElement:()=>({dataset:{}}),querySelectorAll:()=>[]};
 const context=vm.createContext({document,fetch:(url,opts)=>url==='/state'?fetch(base+url,opts):new Promise(resolve=>pending.push({url,resolve})),DataView,JSON});
 vm.runInContext(script,context);for(let i=0;i<100&&el('status').textContent!=='Session ready';i++)await new Promise(r=>setTimeout(r,10));eq(el('status').textContent,'Session ready');
 function select(record,sound){el('record').value=String(record);el('sound').value=sound;return el('listen').onclick();}
 async function finish(i){const p=pending.splice(i,1)[0];p.resolve(await fetch(base+p.url));}
 let first=select(1,'cue');await finish(0);await first;eq(el('player').src,'/audio/1/cue');eq(Number(el('wave').dataset.samples)>0,true);
 el('player').paused=false;await select(2,'rx');eq(el('player').src,'');eq(el('player').paused,true);eq(el('wave').dataset.samples,'0');eq(el('status').textContent,'No such recording for this action');
 first=select(1,'tx');let second=select(2,'cue');await finish(1);await second;eq(el('player').src,'/audio/2/cue');const count=el('wave').dataset.samples;await finish(0);await first;eq(el('player').src,'/audio/2/cue');eq(el('wave').dataset.samples,count);
 first=select(1,'cue');second=select(1,'rx');const file=path.join(session,'01-rx.wav'),original=fs.readFileSync(file);const altered=Buffer.from(original);altered[44]^=1;fs.writeFileSync(file,altered);await finish(1);await second;eq(el('status').textContent,'Recording unavailable or failed integrity check');eq(el('player').src,'');await finish(0);await first;eq(el('player').src,'');eq(el('wave').dataset.samples,'0');eq(el('status').textContent,'Recording unavailable or failed integrity check');fs.writeFileSync(file,original);
 first=select(1,'cue');await select(2,'rx');await finish(0);await first;eq(el('player').src,'');eq(el('wave').dataset.samples,'0');eq(el('status').textContent,'No such recording for this action');
 first=select(1,'rx');await finish(0);await first;eq(el('player').src,'/audio/1/rx');eq(Number(el('wave').dataset.samples)>0,true);eq(el('player').volume,.12);eq(pending.length,0);
 console.log('PASS',n,'selection-order checks (native HTTP / JS VM, no browser)');
 }finally{if(server)await new Promise(r=>server.close(r));fs.rmSync(root,{recursive:true,force:true});}})().catch(e=>{console.error(e);process.exitCode=1;});
