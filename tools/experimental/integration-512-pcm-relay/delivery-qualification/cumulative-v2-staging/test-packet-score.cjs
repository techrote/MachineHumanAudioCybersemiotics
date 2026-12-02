'use strict';
const fs=require('node:fs'),assert=require('node:assert/strict'),crypto=require('node:crypto');
const P=require('./packet-score.js'),root=process.argv[2]||'out';
const raw=JSON.parse(fs.readFileSync(root+'/bank.json')), scores=JSON.parse(fs.readFileSync(root+'/scores.json'));
const bank=Object.fromEntries(Object.entries(raw).map(([k,v])=>[k,P.pcm(Buffer.from(v.pcm,'base64'))]));
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const result={engine:process.version,sourceCount:Object.keys(bank).length,arrangements:{}};
const rendered={};
for(const [name,s] of Object.entries(scores)){
 const r=P.render(s,bank), bytes=Buffer.from(r.wav), same=P.render(JSON.parse(JSON.stringify(s)),bank);
 assert.deepEqual(r.wav,same.wav); assert.equal(bytes.toString('ascii',0,4),'RIFF');assert.equal(bytes.readUInt32LE(40),r.frames*4);
 assert.equal(bytes.readUInt32LE(24),16000);assert.equal(bytes.readUInt16LE(22),2);
 let peak=0,stereo=false;for(let i=44;i<bytes.length;i+=4){const l=bytes.readInt16LE(i),rr=bytes.readInt16LE(i+2);peak=Math.max(peak,Math.abs(l),Math.abs(rr));if(l!==rr)stereo=true;}
 assert(peak>0&&peak<=8192&&stereo);assert.equal(bytes.readInt16LE(44),0);assert.equal(bytes.readInt16LE(bytes.length-2),0);
 fs.writeFileSync(root+'/'+name.toLowerCase().replaceAll(' ','-')+'.wav',bytes);rendered[name]=bytes;
 result.arrangements[name]={events:s.events.length,frames:r.frames,seconds:r.frames/16000,peak,sha256:sha(bytes)};
}
const a=rendered['Confirmation study'],b=rendered['Throughput study'],split=44+Math.round(8*60/104*16000)*4;
assert(a.subarray(44,split).equals(b.subarray(44,split)));assert(!a.subarray(split).equals(b.subarray(split)));
const s={version:1,bpm:120,beats:2,events:[['open-repair',0,0,.4,1,1,-1]]};
const l=Buffer.from(P.render(s,bank).wav);for(let i=46;i<l.length;i+=4)assert.equal(l.readInt16LE(i),0);
const silent=P.render({...s,events:[['open-erased',0,0,.4,1,1,0]]},bank);assert.equal(silent.peak,0);
const hot=P.render({...s,events:Array(32).fill(s.events[0])},bank);assert(hot.scale<1);
for(const score of [{...s,bpm:0},{...s,beats:33},{...s,events:Array(129).fill(s.events[0])},{...s,events:[['missing',0,0,.4,1,1,0]]},{...s,events:[['open-repair',0,5,.5,1,1,0]]},{...s,events:[['open-repair',1.9,0,.5,1,1,0]]},{...s,events:[['open-repair',0,0,.4,NaN,1,0]]}])assert.throws(()=>P.render(score,bank));
result.tests=['deterministic WAV','common prefix equality','divergent ending','stereo pan','erased source silence','peak guard','invalid score refusal'];
console.log(JSON.stringify(result,null,2));
