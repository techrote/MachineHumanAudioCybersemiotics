/* MHAC #512: artistic PCM transformations, never protocol evidence. */
'use strict';
const PacketScore = (() => {
  const SR = 16000;
  function render(score, bank) {
    const finite = (v, lo, hi) => typeof v === 'number' && Number.isFinite(v) && v >= lo && v <= hi;
    if (!score || score.version !== 1 || !finite(score.bpm,60,180) || !finite(score.beats,1,32) || !Array.isArray(score.events) || score.events.length > 128) throw Error('Invalid score');
    const frames = Math.round(score.beats*60/score.bpm*SR);
    const out = new Float64Array(frames*2);
    for (const e of score.events) {
      if (!Array.isArray(e) || e.length !== 7) throw Error('Expected [source,beat,offset,duration,rate,gain,pan]');
      const [id,beat,offset,duration,rate,gain,pan] = e;
      if (typeof id !== 'string' || !Object.hasOwn(bank,id) || !(bank[id] instanceof Int16Array) || !finite(beat,0,score.beats) || !finite(offset,0,6) || !finite(duration,0.02,6) || !finite(rate,0.25,4) || !finite(gain,0,1) || !finite(pan,-1,1)) throw Error('Invalid event');
      const src=bank[id], at=Math.round(beat*60/score.bpm*SR), start=Math.round(offset*SR), n=Math.round(duration*SR);
      if (at+n>frames || start+(n-1)*rate>src.length-1) throw Error('Event exceeds source or score');
      const fade=Math.min(160,Math.floor(n/2));
      for(let i=0;i<n;i++) {
        const p=start+i*rate,j=Math.floor(p),f=p-j;
        const sample=(src[j]*(1-f)+src[Math.min(j+1,src.length-1)]*f)/32768;
        const env=Math.min(1,i/fade,(n-1-i)/fade), v=sample*env*gain;
        out[2*(at+i)]+=v*(1-pan)/2;
        out[2*(at+i)+1]+=v*(1+pan)/2;
      }
    }
    let peak=0; for(const x of out) peak=Math.max(peak,Math.abs(x));
    const scale=peak>0.25?0.25/peak:1;
    const wav=new Uint8Array(44+frames*4), d=new DataView(wav.buffer);
    const tag=(at,s)=>{for(let i=0;i<s.length;i++)wav[at+i]=s.charCodeAt(i);};
    tag(0,'RIFF');d.setUint32(4,wav.length-8,true);tag(8,'WAVE');tag(12,'fmt ');d.setUint32(16,16,true);d.setUint16(20,1,true);d.setUint16(22,2,true);d.setUint32(24,SR,true);d.setUint32(28,SR*4,true);d.setUint16(32,4,true);d.setUint16(34,16,true);tag(36,'data');d.setUint32(40,frames*4,true);
    for(let i=0;i<out.length;i++)d.setInt16(44+2*i,Math.round(out[i]*scale*32767),true);
    return {wav,frames,peak,scale};
  }
  function pcm(bytes) {
    if (bytes.length%2) throw Error('Odd PCM');
    const v=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength), a=new Int16Array(bytes.length/2);
    for(let i=0;i<a.length;i++)a[i]=v.getInt16(i*2,true);return a;
  }
  return {render,pcm,SR};
})();
if(typeof module !== 'undefined') module.exports=PacketScore;
