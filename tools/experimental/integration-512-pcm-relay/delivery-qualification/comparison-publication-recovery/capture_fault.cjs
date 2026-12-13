'use strict';
const fs=require('node:fs'),path=require('node:path');
const real=fs.writeFileSync;
let armed=true;
fs.writeFileSync=function(file,data,...args){
 if(armed && typeof file==='string' && path.basename(file)===process.env.MHAC_FAIL_LEAF){
  armed=false;real.call(fs,file,Buffer.from(data).subarray(0,128),...args);
  const e=Error('MHAC injected partial write ENOSPC');e.code='ENOSPC';throw e;
 }
 return real.call(fs,file,data,...args);
};
