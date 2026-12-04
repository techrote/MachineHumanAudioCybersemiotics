'use strict';
// Refs #512 #873. Stage a separate derivative, never mutate the pinned receiver.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
const pins={'relay.cjs':'3ba457f85f496e4d57d9789a2dc3b7d68fe2c071','bound-v2.cjs':'2aa2905d4f4d756276814d5ca941c02c51e63f97','stream-v4.cjs':'31769f808469b4416412be25a41eb238bfc1fdde'};
function stage(root,out){
  const bytes={};for(const [f,sha] of Object.entries(pins)){const b=fs.readFileSync(path.join(root,f));if(crypto.createHash('sha1').update(`blob ${b.length}\0`).update(b).digest('hex')!==sha)throw Error('pin mismatch '+f);bytes[f]=b;}
  const source=bytes['stream-v4.cjs'].toString('utf8');
  const from='const at=Math.round(h.start+(640+i*1280+320)*s);let a=0,b=0,v=-1;for(let k=0;k<17;k++){const q=this.score(at,n,body[k]);if(q>a){b=a;a=q;v=k;}else if(q>b)b=q;}return a>=.85&&a-b>=.2?v:null;';
  const to=`const symbol=(offset,length)=>{const start=Math.round(h.start+(640+i*1280+offset)*s),end=Math.round(h.start+(640+i*1280+offset+length)*s);let a=0,b=0,v=-1;for(let k=0;k<17;k++){const q=this.score(start,end-start,body[k]);if(q>a){b=a;a=q;v=k;}else if(q>b)b=q;}return a>=.85&&a-b>=.2?v:null;};
      const fine=Array.from({length:6},(_,j)=>symbol(j*160,160)).filter(v=>v!==null);
      const coarse=Array.from({length:3},(_,j)=>symbol(j*320,320)).filter(v=>v!==null);
      return fine.length>=3&&new Set([...fine,...coarse]).size===1?fine[0]:null;`;
  if(source.split(from).length!==2)throw Error('nonunique anchor');
  const derived=source.replace(from,to);
  fs.mkdirSync(out);for(const [f,b] of Object.entries(bytes))fs.writeFileSync(path.join(out,f),b,{flag:'wx'});
  fs.writeFileSync(path.join(out,'stream-fine.cjs'),derived,{flag:'wx'});
}
module.exports={stage,pins};
if(require.main===module){if(process.argv.length!==4)throw Error('usage: node stage-stream.cjs PINNED NEW_DIRECTORY');stage(process.argv[2],process.argv[3]);}
