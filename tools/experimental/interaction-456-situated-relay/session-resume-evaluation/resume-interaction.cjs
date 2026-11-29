'use strict';
// #456 development candidate, not a runtime adoption. Explicit existing-session resume only.
const fs=require('node:fs'),p=require('node:path'),crypto=require('node:crypto'),rl=require('node:readline');
const digest=(b,alg='sha256')=>crypto.createHash(alg).update(b).digest('hex');
function main(){
 if(process.version!=='v22.16.0')throw Error('Requires exact Node.js 22.16.0');
 if(process.argv.length!==3)throw Error('Usage: node resume-interaction.cjs EXISTING_SESSION_DIRECTORY');
 const manifest=fs.readFileSync(p.join(__dirname,'pins.json'));
 if(digest(manifest)!=='7df517cb9b1be04419afcae0378f8a6b976d375054c02c43a0f2a612a6205e3b')throw Error('Candidate pin manifest mismatch');
 for(const [name,expected] of Object.entries(JSON.parse(manifest))){const b=fs.readFileSync(p.join(__dirname,'candidate',name));if(digest(Buffer.concat([Buffer.from(`blob ${b.length}\0`),b]),'sha1')!==expected)throw Error('Candidate source mismatch: '+name);}
 const root=fs.realpathSync(process.argv[2]);
 if(!fs.statSync(root).isDirectory()||!fs.statSync(p.join(root,'dialogue.json')).isFile()||!['requester','reporter'].every(n=>fs.statSync(p.join(root,n)).isDirectory()))throw Error('Not an existing Interaction session');
 console.log('DRAFT/HOLD candidate; resume only a disposable copy of an ended session.');
 console.log('Session: '+root);
 const server=require('./candidate/dialogue-072.cjs').serve(root,0);
 let input,stopping=false,ready=false;
 function stop(){if(stopping)return;stopping=true;if(ready)finish();}
 function finish(){if(input)input.close();process.stdin.destroy();server.close(err=>{if(err){console.error(err.message);process.exitCode=1;}else console.log('Session closed; lock released.');});}
 server.once('listening',()=>{ready=true;if(stopping){finish();return;}input=rl.createInterface({input:process.stdin,output:process.stdout,terminal:!!process.stdin.isTTY});input.on('line',s=>{if(s.trim()==='stop')stop();else console.log('Type stop then Enter to close the session.');});input.on('close',stop);input.on('SIGINT',stop);console.log('Open the printed loopback URL manually. Type stop then Enter (or Ctrl+C) to close.');});
 process.on('SIGINT',stop);process.on('SIGTERM',stop);
}
try{main();}catch(e){console.error(e.message);process.exitCode=1;}
