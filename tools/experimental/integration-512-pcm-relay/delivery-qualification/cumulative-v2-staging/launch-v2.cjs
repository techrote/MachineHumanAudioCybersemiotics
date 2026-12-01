'use strict';
// Refs #512/#456. Draft/HOLD successor: immutable v1 inputs, separate v2 sessions.
const fs=require('node:fs'),p=require('node:path'),os=require('node:os'),c=require('node:crypto'),rl=require('node:readline');
const sha=b=>c.createHash('sha256').update(b).digest('hex');
const blob=b=>c.createHash('sha1').update(`blob ${b.length}\0`).update(b).digest('hex');
const base=p.join(__dirname,'../cumulative-v1');
function pinned(file,expected,hash=sha){const b=fs.readFileSync(file);if(hash(b)!==expected)throw Error('Source mismatch: '+file);return b;}
function main(){
 if(process.version!=='v22.16.0')throw Error('Requires exact Node.js 22.16.0');
 const [kind,mode,requested]=process.argv.slice(2);
 if(!['integration','interaction'].includes(kind)||!((mode==='--new'&&process.argv.length===4)||(mode==='--resume'&&process.argv.length===5&&requested)))throw Error('Usage: node launch-v2.cjs integration|interaction --new OR --resume V2_SESSION');
 const pins=JSON.parse(pinned(p.join(base,'pins.json'),'b1b7409af864b75e84337d5fd79a0dbecad1f66fb15e47456d38721552a00377'));
 if(Object.keys(pins).length!==62)throw Error('Source pin count');
 const files=new Map();
 for(const [n,h] of Object.entries(pins)){const b=pinned(p.join(base,n),h,blob);if(n.startsWith('source/'+kind+'/'))files.set(p.basename(n),b);}
 const transform=pinned(p.join(__dirname,'integration-revision-fence.cjs'),'fbc33111e96e2dbe4f9d1ae56e6d5259892cad27ba6b8c0808e281a5c813f301');
 const dialogue=pinned(p.join(__dirname,'dialogue-072-revision-fence.cjs'),'b4696e92afcc7f6e9132e9e6984b133951828c4850ca0bbf9e0e24723991d4dd');
 const runs=p.join(__dirname,'Runs-v2');
 if(mode==='--new')fs.mkdirSync(runs,{recursive:true});
 if(fs.lstatSync(runs).isSymbolicLink())throw Error('Runs-v2 must not be a symbolic link');
 const runsReal=fs.realpathSync(runs);let root;
 if(mode==='--resume'){
  root=fs.realpathSync(requested);const rel=p.relative(runsReal,root),parts=rel.split(p.sep);
  if(parts.length!==2||!parts[0].startsWith(kind+'-')||parts[1]!=='session')throw Error('Resume requires a private v2 Runs-v2 session; copy ended evidence there, never edit accepted v1');
  const state=p.join(root,kind==='integration'?'airtime.json':'dialogue.json');
  if(!fs.statSync(root).isDirectory()||!fs.statSync(state).isFile()||!['requester','reporter'].every(n=>fs.statSync(p.join(root,n)).isDirectory()))throw Error('Not an existing '+kind+' session');
  if(kind==='integration'&&JSON.parse(fs.readFileSync(state)).schema!==74)throw Error('Unexpected airtime schema');
 }else root=p.join(fs.mkdtempSync(p.join(runsReal,kind+'-')),'session');
 const stage=fs.mkdtempSync(p.join(os.tmpdir(),'mhac-cumulative-v2-'));
 process.once('exit',()=>{try{fs.rmSync(stage,{recursive:true,force:true});}catch{}});
 for(const [n,b] of files)fs.writeFileSync(p.join(stage,n),b,{flag:'wx'});
 let start;
 if(kind==='integration'){
  require(p.join(stage,'build-live-v78.cjs')).build();
  const generator=p.join(stage,'integration-revision-fence.cjs');fs.writeFileSync(generator,transform,{flag:'wx'});
  require(generator).stage(stage);
  const entry=p.join(stage,'live-v78-revision-fence.cjs');
  pinned(entry,'4bc9f2fe7a41facfcc73f0aafc65ed2e222ce331222a658f673b3cec7c9dd49c');
  pinned(p.join(stage,'live-v78-revision-fence.html'),'ed04b662355dbd28db4d93c82f957c8cc40ace3f490e5764351128598f243f12');
  start=require(entry).create;
 }else{
  const entry=p.join(stage,'dialogue-072-revision-fence.cjs');fs.writeFileSync(entry,dialogue,{flag:'wx'});start=require(entry).serve;
 }
 console.log('DRAFT/HOLD — cumulative v2 development; synthetic sessions only.');console.log('Session: '+root);
 const server=start(root,0);let input,stopping=false,ready=false;
 function stop(){if(stopping)return;stopping=true;if(ready)finish();}
 function finish(){if(input)input.close();process.stdin.destroy();server.close(err=>{if(err){console.error(err.message);process.exitCode=1;}else console.log('Session closed; lock released.');});}
 server.once('error',e=>{console.error(e.message);process.exitCode=1;process.stdin.destroy();});
 server.once('listening',()=>{ready=true;if(stopping){finish();return;}input=rl.createInterface({input:process.stdin,output:process.stdout,terminal:!!process.stdin.isTTY});input.on('line',s=>{if(s.trim()==='stop')stop();else console.log('Type stop then Enter to close.');});input.on('close',stop);input.on('SIGINT',stop);if(kind==='integration')console.log(`http://127.0.0.1:${server.address().port}/`);console.log('Open the printed loopback URL manually. Type stop then Enter to close.');});
 process.on('SIGINT',stop);process.on('SIGTERM',stop);
}
try{main();}catch(e){console.error(e.message);process.exitCode=1;}
