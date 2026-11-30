'use strict';
// Refs #512. Development-only existing-session evaluator; no baseline adoption.
const fs=require('node:fs'),path=require('node:path'),os=require('node:os'),crypto=require('node:crypto'),rl=require('node:readline');
const sha=b=>crypto.createHash('sha256').update(b).digest('hex');
function main(){
 if(process.version!=='v22.16.0')throw Error('Requires exact Node.js 22.16.0');
 if(process.argv.length!==3)throw Error('Usage: node resume-integration.cjs EXISTING_SESSION_DIRECTORY');
 const manifest=fs.readFileSync(path.join(__dirname,'pins.json'));
 if(sha(manifest)!=='4b908bd89bf5756e7733a9e4555c6866954babf4f390a7f789039e0df442cdff')throw Error('Source pin manifest mismatch');
 const pins=JSON.parse(manifest), files={};
 for(const [name,expected] of Object.entries(pins)){const b=fs.readFileSync(path.join(__dirname,'candidate',name));if(crypto.createHash('sha1').update(`blob ${b.length}\0`).update(b).digest('hex')!==expected)throw Error('Source mismatch: '+name);files[name]=b;}
 const root=fs.realpathSync(process.argv[2]);
 if(!fs.statSync(root).isDirectory()||!fs.statSync(path.join(root,'airtime.json')).isFile()||!['requester','reporter'].every(n=>fs.statSync(path.join(root,n)).isDirectory()))throw Error('Not an existing Integration session');
 if(JSON.parse(fs.readFileSync(path.join(root,'airtime.json'))).schema!==74)throw Error('Unexpected airtime schema');
 // Disposable source staging, never modify the pinned source or the original generated server.
 const stage=fs.mkdtempSync(path.join(os.tmpdir(),'mhac-resume-'));
 process.once('exit',()=>{try{fs.rmSync(stage,{recursive:true,force:true});}catch{}});
 for(const [n,b] of Object.entries(files))fs.writeFileSync(path.join(stage,n),b,{flag:'wx'});
 require(path.join(stage,'build-live-v78.cjs')).build();
 const original=fs.readFileSync(path.join(stage,'live-v78.cjs'));
 if(sha(original)!=='1a7445bfc2b35ff8d9dda2c02f38efd4ae9851ea02ce3f96c42f9bac1b9959aa')throw Error('Unexpected generated server');
 // Canonicalize the existing session before acquiring the sibling lock. Scope is existing-session only.
 const anchor='dir=path.resolve(dir);',s=original.toString('utf8');if(s.split(anchor).length!==2)throw Error('Unexpected lock anchor');
 const corrected=s.replace(anchor,'dir=fs.realpathSync(dir);');
 fs.writeFileSync(path.join(stage,'resume-server.cjs'),corrected,{flag:'wx'});
 console.log('DRAFT/HOLD candidate; use a disposable copy of an ended session only.');
 console.log('Session: '+root);
 const server=require(path.join(stage,'resume-server.cjs')).create(root,0);
 let input,stopping=false,ready=false;
 function stop(){if(stopping)return;stopping=true;if(ready)finish();}
 function finish(){if(input)input.close();process.stdin.destroy();server.close(err=>{if(err){console.error(err.message);process.exitCode=1;}else console.log('Session closed; lock released.');});}
 server.once('error',e=>{console.error(e.message);process.exitCode=1;process.stdin.destroy();});
 server.once('listening',()=>{ready=true;if(stopping){finish();return;}input=rl.createInterface({input:process.stdin,output:process.stdout,terminal:!!process.stdin.isTTY});input.on('line',s=>{if(s.trim()==='stop')stop();else console.log('Type stop then Enter to close.');});input.on('close',stop);input.on('SIGINT',stop);console.log(`http://127.0.0.1:${server.address().port}/`);console.log('Open the printed loopback URL manually. Type stop then Enter to close.');});
 process.on('SIGINT',stop);process.on('SIGTERM',stop);
}
try{main();}catch(e){console.error(e.message);process.exitCode=1;}
