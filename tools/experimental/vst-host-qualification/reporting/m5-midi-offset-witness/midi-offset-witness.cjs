// Offline model only; not a native host or plugin test.
function run() {
  "use strict";
  const assert=(ok,msg)=>{if(!ok)throw new Error(msg)};
  const view=new DataView(new ArrayBuffer(8));
  function nextUp(x) {
    if(x===0)return Number.MIN_VALUE;
    view.setFloat64(0,x,false);
    view.setBigUint64(0,view.getBigUint64(0,false)+(x>0?1n:-1n),false);
    return view.getFloat64(0,false);
  }
  const raw=(time,note,rate)=>(note-time)*(rate/1000);
  const timestamp=(time,offset,rate)=>time+offset*1000/rate;
  function candidate(time,offset,rate,block) {
    assert(Number.isFinite(time)&&time>=0&&Number.isInteger(rate)&&rate>=8000&&rate<=192000&&Number.isInteger(block)&&block>=16&&block<=4096&&Number.isInteger(offset)&&offset>=0&&offset<block,"invalid fixture coordinate");
    let note=timestamp(time,offset,rate), steps=0;
    let delivered=Math.trunc(raw(time,note,rate));
    while(delivered<offset&&steps<4) {
      note=nextUp(note);++steps;delivered=Math.trunc(raw(time,note,rate));
    }
    assert(delivered===offset,"unrepresentable fixture coordinate");
    return {note,steps};
  }
  let time=0; const frames=[512,8192,12288,32000,40000,48000],events=[];
  let sweep={samples:0,early:0,late:0,exact:0,candidate_adjusted:0,max_steps:0};
  function exercise(t,k,r,b) {
    const q=Math.trunc(raw(t,timestamp(t,k,r),r));
    ++sweep.samples; if(q<k)++sweep.early;else if(q>k)++sweep.late;else ++sweep.exact;
    const p=candidate(t,k,r,b);
    assert(Math.trunc(raw(t,p.note,r))===k,"candidate offset mismatch");
    assert(p.note>=timestamp(t,k,r),"candidate moved backwards");
    if(p.steps)++sweep.candidate_adjusted;
    sweep.max_steps=Math.max(sweep.max_steps,p.steps);
    return p;
  }
  for(let start=0;start<96000;start+=256) {
    for(const f of frames) if(f>=start&&f<start+256) {
      const note=timestamp(time,f-start,48000),q=raw(time,note,48000);
      const p=candidate(time,f-start,48000,256);
      events.push({fixture_frame:f,block_start:start,clock_ms:time,timestamp_ms:note,raw_sample_offset:q,observed_model_frame:start+Math.trunc(q),candidate_model_frame:start+Math.trunc(raw(time,p.note,48000)),candidate_ulp_steps:p.steps});
    }
    for(let k=0;k<256;++k)exercise(time,k,48000,256);
    time+=(1000/48000)*256;
  }
  assert(JSON.stringify(events.map(x=>x.observed_model_frame))===JSON.stringify([512,8192,12288,32000,40000,47999]),"historical offset model no longer reproduces");
  assert(events.every(x=>x.candidate_model_frame===x.fixture_frame),"candidate M5 event mismatch");
  const m5={...sweep}; sweep={samples:0,early:0,late:0,exact:0,candidate_adjusted:0,max_steps:0};
  const rates=[8000,44100,48000,96000,192000],blocks=[16,64,128,256,512,1024,4096],times=[0,1000,3600000,86400000,604800000];
  for(const r of rates)for(const b of blocks)for(const t of times)for(let k=0;k<b;++k)exercise(t,k,r,b);
  const matrix={...sweep};
  const invalid=[[NaN,0,48000,256],[-1,0,48000,256],[0,-1,48000,256],[0,256,48000,256],[0,0.5,48000,256],[0,0,0,256],[0,0,48000,0],[0,0,48000,4097],[1e30,1,48000,256]];
  let refused=0;for(const args of invalid){try{candidate(...args)}catch(e){++refused}}
  assert(refused===invalid.length,"invalid coordinate accepted");
  return {scope:"offline binary64 source arithmetic model; not native host or plugin acceptance",events,m5_accumulated_clock:m5,sampled_clock_origins:matrix,matrix:{rates,blocks,times_ms:times},invalid_refused:refused,invalid_total:invalid.length,physical_acceptance:"HOLD",native_application_qualification:"NOT_RUN"};
}
console.log(JSON.stringify(run(),null,2));
