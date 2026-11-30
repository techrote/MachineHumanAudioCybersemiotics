'use strict';
// Refs #512. Generate additive live v77 files from exact v76 inputs, never overwrite v76.
const fs=require('node:fs'),path=require('node:path'),crypto=require('node:crypto');
function source(name,sha){const b=fs.readFileSync(path.join(__dirname,name));const got=crypto.createHash('sha1').update(`blob ${b.length}\0`).update(b).digest('hex');if(got!==sha)throw Error('unexpected parent blob '+name);return b.toString('utf8');}
function replace(s,a,b){if(s.split(a).length!==2)throw Error('unexpected replacement '+a);return s.replace(a,()=>b);}
let server=source('live-v76.cjs','2b9befb75b60840682eedd6d53d28efa79592a8f');
server=replace(server,"const R=require('./repair-v76.cjs');","const R=require('./repair-v76.cjs'),C=require('./confirmation-v77.cjs');");
server=replace(server,"'live-v76.html'","'live-v77.html'");
server=replace(server,"case 'step':","case 'confirm-preview':return C.preview(dir,b.id);case 'confirm-enqueue':return C.enqueue(dir,b.id,b.expected);case 'step':");
server=replace(server,"'live-session76'","'live-session77'");
let html=source('live-v76.html','21ce31be0a5017090dcc6f88690737afd518cb47');
html=replace(html,'<small>v76</small>','<small>v77</small>');
html=replace(html,'<pre id="repairView"></pre>','<pre id="repairView"></pre><h3>Fresh confirmation after replay</h3><p>Compare a new authenticated historical enquiry against more DATA airtime. Select the dependent. Dispatch alone does not prove its execution.</p><button id="confirmPreview">Preview confirmation</button><button id="confirmEnqueue" disabled>Enqueue reviewed confirmation</button><pre id="confirmView"></pre>');
html=replace(html,'function render(s){proposal=null;','let confirmation=null;function clearConfirmation(){confirmation=null;$(\'confirmEnqueue\').disabled=true;$(\'confirmView\').textContent=\'\';}function render(s){clearConfirmation();proposal=null;');
html=replace(html,"$('offer').onchange=()=>{proposal=null;","$('offer').onchange=()=>{clearConfirmation();proposal=null;");
html=replace(html,"$('step').onclick=", "$('confirmPreview').onclick=()=>run(async()=>{const x=await(await request('/action',{op:'confirm-preview',id:v('offer')})).json();render(x.state);confirmation=x.result;$('confirmView').textContent=JSON.stringify(confirmation,null,2);$('confirmEnqueue').disabled=confirmation.decision!=='proposal';});$('confirmEnqueue').onclick=()=>{if(confirmation)act({op:'confirm-enqueue',id:v('offer'),expected:confirmation});};$('step').onclick=");
for(const [name,content] of [['live-v77.cjs',server],['live-v77.html',html]]){const dest=path.join(__dirname,name);if(fs.existsSync(dest)){if(fs.readFileSync(dest,'utf8')!==content)throw Error('refuse overwrite '+name);}else fs.writeFileSync(dest,content,{flag:'wx'});}
