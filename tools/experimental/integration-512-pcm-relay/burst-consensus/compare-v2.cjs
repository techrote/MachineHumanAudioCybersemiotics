'use strict';
// Refs #512 #873. Run with exact pinned sources, on identical PCM for all receivers.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),assert=require('node:assert/strict');
const root=path.resolve(process.argv[2]||'pinned'),out=process.argv[3]||'results';
const pin={'relay.cjs':'3ba457f85f496e4d57d9789a2dc3b7d68fe2c071','bound-v2.cjs':'2aa2905d4f4d756276814d5ca941c02c51e63f97'};
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
for(const [f,s] of Object.entries(pin)){const b=fs.readFileSync(path.join(root,f));assert.equal(crypto.createHash('sha1').update(`blob ${b.length}\0`).update(b).digest('hex'),s,f);}
const v1=require(path.join(root,'relay.cjs')),v2=require(path.join(root,'bound-v2.cjs')),candidate=require('./consensus-v2.cjs');
const A=v1.base,B={...A,source:2,actor:3,event:2,seq:4,tree:['quote',['open']]},eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const pad=(p,n=256)=>v1.join(new Int16Array(n),p,new Int16Array(640-n));
function capture(packet,seed,kind,offset=0,length=320,onset=256,ppm=0,block=0){
  let state=seed>>>0;const rand=()=>{state=(Math.imul(state,1664525)+1013904223)>>>0;return state/2**32;};
  let p=v2.render(packet,rand()*6.28);const tag=v2.tag(packet),a=tag.reduce((x,y)=>x+y,0),b=tag.reduce((x,y,i)=>x+(i+1)*y,0),z=((7*a-b)%17+17)%17;const words=[...v1.frame(packet),...tag,((-a-z)%17+17)%17,z];
  for(const j of [0,2,4].map(i=>i+block*8)){const s=640+j*1280+offset;
    if(kind==='burst')for(let i=0;i<length;i++)p[s+i]=Math.round((rand()*2-1)*8192);
    if(kind==='conflict')for(let i=0;i<length;i++)p[s+i]=Math.round(4096*Math.sin(2*Math.PI*(400+100*((words[j]+5)%17))*i/16000));
    if(kind==='persistent')for(let i=0;i<960;i++)p[640+j*1280+i]+=Math.round(4096*Math.sin(2*Math.PI*(400+100*((words[j]+5)%17))*i/16000));
    if(kind==='erase')p.fill(0,640+j*1280,640+(j+1)*1280);
  }
  if(ppm){const old=p,scale=1+ppm/1e6;p=Int16Array.from({length:Math.round(old.length*scale)},(_,i)=>{const x=i/scale,k=Math.floor(x),f=x-k;return Math.round((old[k]||0)*(1-f)+(old[k+1]||0)*f);});}
  return pad(p,onset);
}
const rows=[];fs.mkdirSync(out);
function classify(p,expected,mode){const r=mode==='pinned'?v2.acquire(p).filter(h=>h.status==='ok').map(h=>h.packet):[candidate.acquire(p,v1,v2,mode).packet].filter(Boolean);return r.length===0?'refused':r.length===1&&eq(r[0],expected)?'exact':'wrong';}
function test(name,pcm,expected,save=false){const r={name,samples:pcm.length};for(const mode of ['pinned','coarse','fine'])r[mode]=classify(pcm,expected,mode);assert(!Object.values(r).includes('wrong'),JSON.stringify(r));if(save){r.wav=name+'.wav';const bytes=v1.wav(pcm);fs.writeFileSync(path.join(out,r.wav),bytes);r.sha256=sha(bytes);}rows.push(r);return r;}
for(const seed of [17,29,43]){
  test(`clean-${seed}`,capture(A,seed,'clean'),A,seed===17);
  for(const offset of [0,80,160,240,320,400,480,560,640])test(`burst-${seed}-${offset}`,capture(A,seed,'burst',offset),A,seed===17&&[0,80,640].includes(offset));
  for(const offset of [0,80,280,640])test(`conflict-${seed}-${offset}`,capture(A,seed,'conflict',offset),A,seed===17&&offset===80);
  for(const k of ['persistent','erase'])test(`${k}-${seed}`,capture(A,seed,k),A);
}
// Distinct held-out seeds and other field blocks; no tuning after observing these outcomes.
for(const block of [1,2])for(const seed of [211,223])for(const offset of [80,280,560])test(`otherblock-${block}-${seed}-${offset}`,capture(B,seed,'burst',offset,320,256,0,block),B);
for(const length of [80,160,240,400])for(const offset of [40,280,520])test(`shortlong-${length}-${offset}`,capture(A,233,'burst',offset,length),A);
for(const ppm of [-5000,-2500,-1000,-500,500,1000,2500,5000])test(`clock-${ppm}`,capture(A,101,'clean',0,320,256,ppm),A);
for(const onset of [0,1,31,143,333,639])test(`onset-${onset}`,capture(A,103,'clean',0,320,onset),A);
for(const [name,pcm] of [['truncated',pad(v2.render(A).slice(0,-1280))],['wrong-tag',pad(v2.render(A,0,w=>w.map((v,i)=>i===3?(v+1)%17:v)))],['splice',pad(v1.join(v2.render(A).slice(0,21120),v2.render(B).slice(21120)))],['silence',new Int16Array(32000)]])test(name,pcm,A);
// Preserve historical public-tag weakness as an explicit negative security control.
const forged={...A,kind:1};test('public-forged-ack',pad(v2.render(forged)),forged);
for(const r of rows){
  if(/^(conflict|persistent|erase|truncated|wrong-tag|splice|silence)-?/.test(r.name))for(const m of ['pinned','coarse','fine'])assert.equal(r[m],'refused',r.name+' '+m);
  if(/^(clean|onset|public)-/.test(r.name))for(const m of ['pinned','coarse','fine'])assert.equal(r[m],'exact',r.name+' '+m);
  if(r.name.startsWith('burst-'))assert.equal(r.fine,'exact',r.name);
}
const summary={};for(const r of rows){const group=r.name.split('-')[0];const t=summary[group]??={n:0,pinned:0,coarse:0,fine:0};t.n++;for(const m of ['pinned','coarse','fine'])t[m]+=Number(r[m]==='exact');}
const session=[];for(const mode of ['pinned','coarse','fine']){
  const frames=[capture(A,17,'burst',80),capture(B,29,'clean')];
  if(classify(frames[0],A,mode)!=='exact')frames.push(capture(A,43,'clean'));
  assert.equal(classify(frames[1],B,mode),'exact');assert.equal(classify(frames.at(-1),frames.length===3?A:B,mode),'exact');
  const pcm=v1.join(...frames),file=`session-${mode}.wav`,bytes=v1.wav(pcm);fs.writeFileSync(path.join(out,file),bytes);
  session.push({mode,frames:frames.length,samples:pcm.length,file,sha256:sha(bytes)});
}
const receipt={node:process.version,ref:'8012c8f7aa9f6074c3fe39283dae266a54ec2f1f',pin,summary,rows,session,scope:'single-frame nominal-clock synthetic acquisition; public tag not authentication; no runtime adoption or human evidence'};
fs.writeFileSync(path.join(out,'receipt.json'),JSON.stringify(receipt,null,2)+'\n');console.log(JSON.stringify({summary,session},null,2));
