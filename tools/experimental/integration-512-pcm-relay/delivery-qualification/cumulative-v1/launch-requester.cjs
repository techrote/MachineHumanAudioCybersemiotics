'use strict';
// Refs #512 #873. Separate synthetic requester state.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto'),rl=require('node:readline'),assert=require('node:assert/strict');
const pins={
  "requester-web.cjs": ["ea466c733db10c84f5c663065802ee252cc082e4", 24237],
  "resume-scheduler.cjs": ["d80adcf8faf678fc6c540fe236a3fe35b0275a77", 4635],
  "requester-scheduler.cjs": ["6741e1ed0e76b245951e51885e35362a97bc7dd0", 5790],
  "audition-session.cjs": ["f1ad58dd05bd5c96517ea1821d8772dcbdbdbb7e", 1611],
  "fork-review.cjs": ["f61960f3937f3adefe7d9279b2307d07ef62aaca", 5309],
  "guided-scheduler.cjs": ["a7b8761526aa2634d92190d9228c20da6afdbc39", 5247],
  "compare-scheduler.cjs": ["3228d3e5cfc5339628f30289ac53121c70b4b166", 6462],
  "stage-stream.cjs": ["b98aa9b6bdf065ff855ad3c73757cbfbca925d78", 1934],
  "pinned/relay.cjs": ["3ba457f85f496e4d57d9789a2dc3b7d68fe2c071", 9364],
  "pinned/bound-v2.cjs": ["2aa2905d4f4d756276814d5ca941c02c51e63f97", 6272],
  "pinned/stream-v4.cjs": ["31769f808469b4416412be25a41eb238bfc1fdde", 5802],
  "pinned/scheduled-v2.cjs": ["60983bd9369729fb7dcc8f548c5371a74d02c7aa", 10155]
};
const source=path.join(__dirname,'source','requester');
function main(args){
  assert.equal(process.version,'v22.16.0','exact Node runtime required');
  const [mode,...rest]=args;
  assert((mode==='--new'&&rest.length===3)||(mode==='--resume'&&rest.length===1),'Usage: node launch.cjs requester --new SCENARIO base|fine 1|2 OR --resume CHECKPOINT.json');
  for(const [name,[expected,size]] of Object.entries(pins)){
    const file=path.join(source,name),message='Requester source mismatch: '+name;
    // Reject obstructions before opening: a FIFO can hang startup, and an
    // oversized replacement must not determine the allocation. This is a
    // normal extracted-package check, not a concurrent-writer sandbox.
    const entry=fs.lstatSync(file);assert(entry.isFile()&&entry.size===size,message);
    const fd=fs.openSync(file,fs.constants.O_RDONLY|(fs.constants.O_NONBLOCK||0)|(fs.constants.O_NOFOLLOW||0));
    try{
      const opened=fs.fstatSync(fd);assert(opened.isFile()&&opened.size===size,message);
      const bytes=Buffer.alloc(size);let n=0;
      while(n<size){const k=fs.readSync(fd,bytes,n,size-n,null);assert(k>0,message);n+=k;}
      assert.equal(fs.readSync(fd,Buffer.alloc(1),0,1,null),0,message);
      assert.equal(crypto.createHash('sha1').update('blob '+size+'\0').update(bytes).digest('hex'),expected,message);
    }finally{fs.closeSync(fd);}
  }
  const resume=require(path.join(source,'resume-scheduler.cjs')),create=require(path.join(source,'requester-web.cjs')).create;
  const cp=mode==='--resume'?resume.load(rest[0]):null;
  const config=mode==='--resume'?cp?.config:{name:rest[0],mode:rest[1],source:Number(rest[2])};
  assert(config&&['clean','data-loss','ack-loss','persistent-loss','interference','drift','interrupt','splice','noise','delayed','expiry','revision','forged','wrong-actor','replay','burst-data','burst-ack','burst-both','burst-clock','tone-conflict'].includes(config.name)&&['base','fine'].includes(config.mode)&&[1,2].includes(config.source),'invalid scenario/mode/source');
  const runs=path.join(__dirname,'Runs');fs.mkdirSync(runs,{recursive:true});
  const out=path.join(fs.mkdtempSync(path.join(fs.realpathSync(runs),'requester-')),'session');
  const server=create(path.join(source,'pinned'),out,config,cp);
  console.log('DRAFT/HOLD — synthetic requester; public ACK is not proof of delivery.');
  console.log('Session: '+out);
  let input,ready=false,stopping=false;
  function finish(){
    if(input)input.close();process.stdin.destroy();
    // Explicit stop must not wait for an abandoned request body. JS actions
    // already executing synchronously finish before this callback runs; an
    // incomplete body cannot become a new transaction after connections close.
    server.close(err=>{if(err){console.error(err.message);process.exitCode=1;}else console.log('Requester server closed.');});
    server.closeAllConnections();
  }
  function stop(){if(stopping)return;stopping=true;if(ready)finish();}
  server.once('error',e=>{console.error(e.message);process.exitCode=1;process.stdin.destroy();});
  server.once('listening',()=>{ready=true;if(stopping){finish();return;}input=rl.createInterface({input:process.stdin,output:process.stdout,terminal:!!process.stdin.isTTY});input.on('line',s=>{if(s.trim()==='stop')stop();else console.log('Type stop then Enter to close.');});input.on('close',stop);input.on('SIGINT',stop);console.log('http://127.0.0.1:'+server.address().port+'/');console.log('Open the printed URL manually. Save incomplete sessions in the UI; type stop to close.');});
  process.on('SIGINT',stop);process.on('SIGTERM',stop);server.listen(0,'127.0.0.1');
}
module.exports={main};
