'use strict';
// Refs #512 #873. Bounded, single-frame nominal-clock alternative acquisition.
// Caller supplies exact pinned relay.cjs + bound-v2.cjs. Never edits them.
const RATE=16000,SLOT=1280,HEADER=640,FRAME=31360,MAX=FRAME+2048;
const vocab=['fault','open','stopped','overload','not','quote','question','verify','pump-reports','relay-reports','uncertain','and','if'];
const eq=(a,b)=>JSON.stringify(a)===JSON.stringify(b);
const mod=x=>((x%17)+17)%17;
const banks=new Map([160,320].map(n=>[n,Array.from({length:17},(_,v)=>Array.from({length:n},(_,i)=>[Math.cos(2*Math.PI*(400+100*v)*i/RATE),Math.sin(2*Math.PI*(400+100*v)*i/RATE)]))]));
function symbol(p,start,n){
  let e=0;for(let i=0;i<n;i++)e+=p[start+i]**2;
  if(e<n*250**2)return null;
  let best=-1,second=-1,index=-1;
  for(let v=0;v<17;v++){
    let a=0,b=0;const bank=banks.get(n)[v];
    for(let i=0;i<n;i++){const x=p[start+i];a+=x*bank[i][0];b+=x*bank[i][1];}
    const q=2*(a*a+b*b)/(n*e);
    if(q>best){second=best;best=q;index=v;}else if(q>second)second=q;
  }
  return best>=.85&&best-second>=.2?index:null;
}
function decide(p,start,mode){
  const coarse=[0,320,640].map(i=>symbol(p,start+i,320));
  const fine=mode==='fine'?Array.from({length:6},(_,i)=>symbol(p,start+i*160,160)):[];
  // Cross-resolution votes are correlated; only disjoint fine windows count toward fine quorum.
  const valid=[...coarse,...fine].filter(x=>x!==null);
  const contradiction=new Set(valid).size>1;
  const count=(mode==='fine'?fine:coarse).filter(x=>x!==null).length;
  return {word:!contradiction&&count>=(mode==='fine'?3:2)?valid[0]:null,contradiction,coarse,fine};
}
function recover(w){
  const missing=w.flatMap((x,i)=>x===null?[i]:[]);if(missing.length>2)return null;
  let result=null;
  for(let a=0;a<(missing.length?17:1);a++)for(let b=0;b<(missing.length===2?17:1);b++){
    const x=w.slice();if(missing.length)x[missing[0]]=a;if(missing.length===2)x[missing[1]]=b;
    if(mod(x.reduce((s,v)=>s+v,0))===0&&mod(x.reduce((s,v,i)=>s+(i+1)*v,0))===0){if(result)return null;result=x;}
  }return result;
}
function parse(w,v1,v2){
  const [meta,body,tag]=[0,8,16].map(i=>recover(w.slice(i,i+8)));
  if(!meta||!body||!tag||meta[0]>1||meta.slice(1,6).some(v=>v<1))return null;
  const n=body[0]+1;if(n<1||n>4||body.slice(n+1,6).some(x=>x!==13))return null;
  let j=1;function read(){if(j>n||body[j]>=13)throw Error('syntax');const v=body[j++];return [vocab[v],...Array.from({length:v<4?0:v<11?1:2},read)];}
  try{
    const tree=read();if(j!==n+1)return null;
    const [kind,source,version,actor,event,seq]=meta,packet={kind,source,version,actor,event,seq,tree};
    // Pinned encoder and tag implementation independently check reconstructed fields.
    return eq(v1.frame(packet),[...meta,...body])&&eq(v2.tag(packet),tag.slice(0,6))?packet:null;
  }catch{return null;}
}
function acquire(p,v1,v2,mode='fine'){
  if(!['coarse','fine'].includes(mode))throw Error('mode');
  if(!(p instanceof Int16Array)||p.length<FRAME||p.length>MAX)return {status:'capture-bound'};
  // Use actual pinned header candidate finder, even when its payload was refused.
  const hits=v1.acquire(p);
  if(hits.length!==1)return {status:'header-refused',hits:hits.length};
  const start=hits[0].start;if(start+FRAME>p.length)return {status:'truncated',start};
  const decisions=Array.from({length:24},(_,i)=>decide(p,start+HEADER+i*SLOT,mode));
  const words=decisions.map(d=>d.word),packet=parse(words,v1,v2);
  return {status:packet?'ok':'refused',start,packet,words,contradictions:decisions.flatMap((d,i)=>d.contradiction?[i]:[]),decisions};
}
module.exports={acquire};
