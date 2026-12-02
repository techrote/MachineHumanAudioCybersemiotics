"""Refs #456/#512. Read-only scenario comparison; no command execution."""
import argparse, base64, json, pathlib
import importlib.util
spec=importlib.util.spec_from_file_location('dialogue',pathlib.Path(__file__).with_name('dialogue-replay.py'))
D=importlib.util.module_from_spec(spec);spec.loader.exec_module(D)
P=pathlib.Path

def session(label, export, root, plan=None):
    D.require(1<=len(label)<=100,'invalid session label')
    s, records, digest=D.read_session(export, root)
    plan_steps=[]
    if plan is not None:
        D.require(plan.stat().st_size<=24000,'plan too large')
        p=D.paired.strict_json(plan.read_bytes())
        D.require(set(p)=={'schema','steps'} and p['schema']=='mhac-dialogue-plan-1' and isinstance(p['steps'],list) and 1<=len(p['steps'])<=32,'invalid plan envelope')
        plan_steps=p['steps']
        for step in plan_steps:
            D.require(isinstance(step,dict) and set(step)=={'action','expect'} and isinstance(step['action'],dict) and isinstance(step['expect'],str),'invalid plan step')
    rows=[]; elapsed=0
    for i,t in enumerate(s['trace']):
        q=t['requester']; e=t['evaluator']; expected=plan_steps[i] if i<len(plan_steps) else None
        audit=('match' if D.paired.same(expected['action'],t['action']) and expected['expect']==t['result'] else 'mismatch') if expected else ('outside plan' if plan else 'no plan')
        tracks={}
        for kind in ('tx','rx','cue'):
            if (i+1,kind) in records:
                b,pcm=records[i+1,kind]
                tracks[kind]={'wav':base64.b64encode(b).decode(),'wave':D.paired.waveform(pcm),'samples':len(pcm),'sha256':D.paired.digest(b)}
        rows.append(dict(action=t['action'],result=t['result'],audit=audit,expected=expected,begin=elapsed,end=elapsed+t['wireSamples'],local=q['app']['effects'],release=q['releaseConfirmed'],remote=e['effects'],remoteRelease=e['releaseFloor'],knowledge=q['knowledge'],tracks=tracks))
        elapsed+=t['wireSamples']
    return dict(label=label,digest=digest,rows=rows,planned=len(plan_steps),planHash=D.paired.digest(plan.read_bytes()) if plan else None)

def render(sessions):
    # All imported strings enter the script as JSON, not HTML; only internally generated SVG is inserted.
    payload=json.dumps(sessions,ensure_ascii=True,separators=(',',':')).replace('<','\\u003c')
    return '''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; media-src data:"><title>MHAC scenario replay — HOLD</title><style>body{font:16px system-ui;background:#14202b;color:#e4edf4;max-width:1200px;margin:auto;padding:20px}h1{font-size:1.8rem}h2{font-size:1.2rem}button,select{font:inherit;padding:8px;margin:4px;max-width:95%}section{background:#233340;padding:16px;border-radius:10px;min-width:0}#panes{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,340px),1fr));gap:12px}pre{white-space:pre-wrap;overflow-wrap:anywhere}svg,audio{width:100%}svg{background:#eef2f4}small{overflow-wrap:anywhere}label{display:block;margin:6px 0}</style><h1>MHAC · Scenario replay workbench</h1><p>Draft/HOLD · Original synthetic PCM, no normalization or autoplay. Inspect two independently selected actions. Same ordinal is not necessarily the same event. Plan expectations are not evidence; digests establish supplied-byte correspondence, not authenticity or complete persistence.</p><button id="stop">Stop audio</button><label><input type="checkbox" id="truth"> Reveal evaluator-only outcomes</label><button id="prefix">Jump to first differing action/result</button><p id="summary"></p><div id="panes"></div><script>const sessions='''+payload+''';
const $=id=>document.getElementById(id), panes=$('panes');
function el(tag,parent,value){const x=document.createElement(tag);if(value!==undefined)x.textContent=value;parent.append(x);return x}
function select(parent,values){const s=el('select',parent);values.forEach((v,i)=>{const o=el('option',s,v);o.value=i});return s}
const states=[];let players=[];function stop(){players.forEach(p=>p.pause())}
function panel(index){const p=el('section',panes),ss=select(p,sessions.map(s=>s.label));ss.value=Math.min(index,sessions.length-1);ss.setAttribute('aria-label','Session '+(index+1));const step=select(p,[]);step.setAttribute('aria-label','Action '+(index+1));const detail=el('div',p);const state={ss,step,detail};states.push(state);ss.onchange=()=>{fill(state);draw()};step.onchange=draw;fill(state)}
function fill(st){st.step.replaceChildren();sessions[+st.ss.value].rows.forEach((r,i)=>{const o=el('option',st.step,(i+1)+' · '+(r.action.op||r.action.type)+' · '+r.result);o.value=i})}
function canonical(x){if(Array.isArray(x))return x.map(canonical);if(x&&typeof x==='object')return Object.fromEntries(Object.keys(x).sort().map(k=>[k,canonical(x[k])]));return x}
function signature(r){return JSON.stringify([canonical(r.action),r.result])}
function prefix(){const a=sessions[+states[0].ss.value].rows,b=sessions[+states[1].ss.value].rows;let i=0;while(i<Math.min(a.length,b.length)&&signature(a[i])===signature(b[i]))i++;return i}
function draw(){stop();players=[];for(const st of states){const s=sessions[+st.ss.value],r=s.rows[+st.step.value],d=st.detail;d.replaceChildren();el('h2',d,s.label);el('p',d,s.rows.length+' actions · '+(s.rows.at(-1).end/16000).toFixed(3)+' s charged · '+(s.planned?s.rows.filter(x=>x.audit==='match').length+'/'+s.planned+' plan matches; '+Math.max(0,s.planned-s.rows.length)+' unexecuted':'No plan supplied'));el('small',d,'Export SHA-256 '+s.digest);if(s.planHash)el('small',d,' · Plan SHA-256 '+s.planHash);el('pre',d,JSON.stringify(r.action,null,2));el('p',d,'Requester: '+r.result+' · Plan: '+r.audit);if(r.expected)el('pre',d,'Expected: '+JSON.stringify(r.expected));el('p',d,'Charged interval '+(r.begin/16000).toFixed(3)+'–'+(r.end/16000).toFixed(3)+' s · local effects '+r.local+' · confirmed release '+r.release);el('pre',d,'Requester knowledge: '+JSON.stringify(r.knowledge));if($('truth').checked)el('p',d,'Evaluator only: remote effects '+r.remote+' · release floor '+r.remoteRelease);for(const [k,label] of [['tx','Emitted PCM (both directions)'],['rx','Captured PCM (both directions)'],['cue','Local feedback motif — not decoded evidence']]){const t=r.tracks[k];el('h3',d,label);if(!t){el('p',d,'Not recorded');continue}el('p',d,(t.samples/16000).toFixed(3)+' s');const wave=el('div',d);wave.innerHTML=t.wave;const player=el('audio',d);player.controls=true;player.preload='none';player.volume=.12;player.src='data:audio/wav;base64,'+t.wav;player.setAttribute('aria-label',label);players.push(player);player.onplay=()=>players.forEach(p=>{if(p!==player)p.pause()});el('small',d,t.sha256)}}$('summary').textContent='Common action/result prefix: '+prefix()+' steps. After divergence, compare by action and meaning, not index.'}
panel(0);panel(1);$('stop').onclick=stop;$('truth').onchange=draw;$('prefix').onclick=()=>{const i=prefix();states.forEach(st=>st.step.value=Math.min(i,st.step.options.length-1));draw()};draw();</script></html>'''

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('output',type=P);p.add_argument('--session',nargs=4,action='append',required=True,metavar=('LABEL','EXPORT','WAV_DIR','PLAN_OR_DASH'));a=p.parse_args();D.require(1<=len(a.session)<=4,'1–4 sessions required');data=[session(label,P(export),P(root),None if plan=='-' else P(plan)) for label,export,root,plan in a.session];report=render(data)
    with a.output.open('x',encoding='utf-8',newline='\n') as f:f.write(report)
if __name__=='__main__':main()
