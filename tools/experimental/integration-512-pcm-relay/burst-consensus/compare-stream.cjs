'use strict';
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const {stage,pins}=require('./stage-stream.cjs');
const out=path.resolve(process.argv[3]||'results');fs.mkdirSync(out);const staged=path.join(out,'staged');stage(process.argv[2]||'pinned',staged);
const v1=require(path.join(staged,'relay.cjs')),v2=require(path.join(staged,'bound-v2.cjs')),base=require(path.join(staged,'stream-v4.cjs')),fine=require(path.join(staged,'stream-fine.cjs'));
const A=v1.base,B={...A,source:2,actor:3,event:2,seq:4,tree:['quote',['open']]};
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b),sha=b=>crypto.createHash('sha256').update(b).digest('hex');
function capture(packet,seed,kind,offset,ppm,block=0){let state=seed>>>0;const rand=()=>{state=(Math.imul(state,1664525)+1013904223)>>>0;return state/2**32;};let p=v2.render(packet,rand()*6.28);const tag=v2.tag(packet),words=[...v1.frame(packet),...tag];
  for(const j of [0,2,4].map(i=>i+block*8)){const s=640+j*1280+offset;if(kind==='burst')for(let i=0;i<320;i++)p[s+i]=Math.round((rand()*2-1)*8192);if(kind==='conflict')for(let i=0;i<320;i++)p[s+i]=Math.round(4096*Math.sin(2*Math.PI*(400+100*((words[j]+5)%17))*i/16000));if(kind==='erase')p.fill(0,640+j*1280,640+(j+1)*1280);}
  if(ppm){const old=p,scale=1+ppm/1e6;p=Int16Array.from({length:Math.round(old.length*scale)},(_,i)=>{const x=i/scale,k=Math.floor(x),f=x-k;return Math.round((old[k]||0)*(1-f)+(old[k+1]||0)*f);});}return v1.join(new Int16Array(480),p,new Int16Array(1600));}
const rows=[];function test(name,p,expected,save=false){const row={name,samples:p.length};for(const [label,rx] of [['base',base],['fine',fine]]){const result=rx.decode(p,511),packets=result.events.filter(e=>e.status==='ok').map(e=>e.packet);assert(packets.every(q=>expected.some(x=>eq(x,q))),name+' wrong packet '+label);row[label]={exact:eq(packets,expected),packets,status:result.events.map(e=>e.status),at:result.events.filter(e=>e.status==='ok').map(e=>e.at),stats:result.stats};if(expected.length===0)assert.equal(packets.length,0,name+' unexpected packet');}if(save){const b=v1.wav(p);fs.writeFileSync(path.join(out,name+'.wav'),b);row.wav={file:name+'.wav',sha256:sha(b)};}rows.push(row);return row;}
for(const ppm of [-5000,0,5000]){test('clean-'+ppm,capture(A,911,'clean',0,ppm),[A]);for(const offset of [80,280,560])test(`burst-${ppm}-${offset}`,capture(A,919,'burst',offset,ppm),[A],offset===280);}
for(const block of [1,2])test('body-tag-'+block,capture(B,927,'burst',280,0,block),[B]);
for(const kind of ['conflict','erase'])test(kind,capture(A,929,kind,80,0),[],true);
test('truncated',capture(A,931,'clean',0,0).slice(0,20000),[]);
test('silence',new Int16Array(35000),[]);
const session=v1.join(capture(A,937,'burst',280,2500),new Int16Array(1600),capture(B,941,'clean',0,-2500));const multi=test('two-packets',session,[A,B],true);
for(const chunk of [1,127,8192])assert.deepEqual(fine.decode(session,chunk),fine.decode(session,511),'partition '+chunk);
const a=v2.render(A),b=v2.render(B),preamble=a.slice(0,640);
const adjacent=test('adjacent',v1.join(a,b),[]);for(const m of ['base','fine'])assert.deepEqual(adjacent[m].status,['ambiguous','ambiguous']);
test('decoy',v1.join(preamble,new Int16Array(1000),a,new Int16Array(1600)),[A]);
const flood=test('flood',v1.join(...Array.from({length:12},()=>v1.join(preamble,new Int16Array(1000)))),[]);for(const m of ['base','fine'])assert.deepEqual(flood[m].status,['overflow']);
test('repeat',v1.join(a,new Int16Array(2000),a,new Int16Array(2000)),[A,A]);
const forged={...A,kind:1};test('public-forged-ack',v2.render(forged),[forged]);
const C={...A,version:1,actor:9,event:6,seq:15},D={...A,version:2,actor:5,event:9,seq:16};assert(eq(v2.tag(C),v2.tag(D)));test('public-tag-collision',v1.join(v2.render(D).slice(0,21120),v2.render(C).slice(21120)),[D]);
for(const r of rows){if(r.name.startsWith('clean')||r.name==='decoy'||r.name==='repeat'||r.name.startsWith('public-'))for(const m of ['base','fine'])assert(r[m].exact,r.name+' '+m);}
assert(multi.fine.exact,'two packet recovery');
const summary={};for(const r of rows){const k=r.name.startsWith('clean')?'clean':r.name.startsWith('burst')?'burst':r.name.startsWith('body-tag')?'body-tag':r.name==='two-packets'?'session':r.name.startsWith('public-')?'retained-security-failure':['decoy','repeat'].includes(r.name)?'association':'refusal';const s=summary[k]??={n:0,base:0,fine:0};s.n++;for(const m of ['base','fine'])s[m]+=Number(r[m].exact);}
const receipt={node:process.version,pins,summary,rows,scope:'synthetic streaming v4 derivative; no authority, runtime adoption or real-time claim'};fs.writeFileSync(path.join(out,'receipt.json'),JSON.stringify(receipt,null,2)+'\n');console.log(JSON.stringify(summary,null,2));
