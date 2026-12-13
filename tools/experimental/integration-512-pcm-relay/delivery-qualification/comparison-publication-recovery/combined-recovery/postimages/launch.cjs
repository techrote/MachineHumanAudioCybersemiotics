// MHAC #512/#456 cumulative adoption candidate. Development only; no independent approval.
'use strict';
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),crypto=require('node:crypto'),rl=require('node:readline');
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
const blob=b=>crypto.createHash('sha1').update(`blob ${b.length}\0`).update(b).digest('hex');
function main(){
 if(process.version!=='v22.16.0')throw Error('Requires exact Node.js 22.16.0');
 const [kind,mode,requested]=process.argv.slice(2);
 if(kind==='requester'){require('./launch-requester.cjs').main(process.argv.slice(3));return;}
 if(!['integration','interaction'].includes(kind)||!((mode==='--new'&&process.argv.length===4)||(mode==='--resume'&&process.argv.length===5&&requested)))throw Error('Usage: node launch.cjs integration|interaction --new OR --resume EXISTING_SESSION');
 const manifest=fs.readFileSync(path.join(__dirname,'pins.json'));
 if(sha(manifest)!=='dab6ff58ff8cbef5d4e1af39cc42daff46555250bc98d1b24695d24291b12b19')throw Error('Source pin manifest mismatch');
 const pins=JSON.parse(manifest),files={};
 if(Object.keys(pins).length!==63)throw Error('Source pin count');
 for(const [n,h] of Object.entries(pins)){const b=fs.readFileSync(path.join(__dirname,n));if(blob(b)!==h)throw Error('Source mismatch: '+n);if(n.startsWith('source/'+kind+'/'))files[path.basename(n)]=b;}
 let root;
 if(mode==='--resume'){
  root=fs.realpathSync(requested);
  const state=path.join(root,kind==='integration'?'airtime.json':'dialogue.json');
  if(!fs.statSync(root).isDirectory()||!fs.statSync(state).isFile()||!['requester','reporter'].every(n=>fs.statSync(path.join(root,n)).isDirectory()))throw Error('Not an existing '+kind+' session');
  if(kind==='integration'&&JSON.parse(fs.readFileSync(state)).schema!==74)throw Error('Unexpected airtime schema');
 }else{
  const runs=path.join(__dirname,'Runs');fs.mkdirSync(runs,{recursive:true});root=path.join(fs.mkdtempSync(path.join(fs.realpathSync(runs),kind+'-')),'session');
 }
 const stage=fs.mkdtempSync(path.join(os.tmpdir(),'mhac-cumulative-'));
 process.once('exit',()=>{try{fs.rmSync(stage,{recursive:true,force:true});}catch{}});
 for(const [n,b] of Object.entries(files))fs.writeFileSync(path.join(stage,n),b,{flag:'wx'});
 let start;
 if(kind==='integration'){
  require(path.join(stage,'build-live-v78.cjs')).build();
  const entry=path.join(stage,'live-v78.cjs'),original=fs.readFileSync(entry);
  if(sha(original)!=='1a7445bfc2b35ff8d9dda2c02f38efd4ae9851ea02ce3f96c42f9bac1b9959aa'||sha(fs.readFileSync(path.join(stage,'live-v78.html')))!=='52b07914b50867216100abcd29343cb7d3af53224ad5160a91e0b1b65a3f9d71')throw Error('Generated output mismatch');
  const a='dir=path.resolve(dir);',b='dir=path.resolve(dir);dir=fs.existsSync(dir)?fs.realpathSync(dir):path.join(fs.realpathSync(path.dirname(dir)),path.basename(dir));',s=original.toString('utf8');
  if(s.split(a).length!==2)throw Error('Unexpected lock anchor');const corrected=s.replace(a,b);
  if(sha(corrected)!=='9e845c9863fc5cbd5b0aab64a12a5e5a37376f624cb9753bb1764fd623b621fb')throw Error('Corrected server mismatch');fs.writeFileSync(entry,corrected);
  start=require(entry).create;
 }else{start=require(path.join(stage,'dialogue-072.cjs')).serve;}
 console.log('DRAFT/HOLD — cumulative development candidate; synthetic sessions only.');console.log('Session: '+root);
 const server=start(root,0);let input,stopping=false,ready=false;
 function stop(){if(stopping)return;stopping=true;if(ready)finish();}
 function finish(){if(input)input.close();process.stdin.destroy();server.close(err=>{if(err){console.error(err.message);process.exitCode=1;}else console.log('Session closed; lock released.');});server.closeAllConnections();}
 server.once('error',e=>{console.error(e.message);process.exitCode=1;process.stdin.destroy();});
 server.once('listening',()=>{ready=true;if(stopping){finish();return;}input=rl.createInterface({input:process.stdin,output:process.stdout,terminal:!!process.stdin.isTTY});input.on('line',s=>{if(s.trim()==='stop')stop();else console.log('Type stop then Enter to close.');});input.on('close',stop);input.on('SIGINT',stop);if(kind==='integration')console.log(`http://127.0.0.1:${server.address().port}/`);console.log('Open the printed loopback URL manually. Type stop then Enter to close.');});
 process.on('SIGINT',stop);process.on('SIGTERM',stop);
}
try{main();}catch(e){console.error(e.message);process.exitCode=1;}
