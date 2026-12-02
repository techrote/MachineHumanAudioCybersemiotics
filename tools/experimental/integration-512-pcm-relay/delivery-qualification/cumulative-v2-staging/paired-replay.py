"""Refs #512: offline paired Integration export/WAV viewer, never resumes sessions."""
import argparse, base64, hashlib, html, json, pathlib, struct, math
P=pathlib.Path
H=html.escape

def require(ok,msg):
    if not ok: raise ValueError(msg)

def digest(b): return hashlib.sha256(b).hexdigest()
def strict_json(b):
    def pairs(rows):
        d={}
        for k,v in rows:
            require(k not in d,'duplicate JSON key');d[k]=v
        return d
    def bad(s): raise ValueError('nonfinite JSON: '+s)
    def finite(s):
        v=float(s);require(math.isfinite(v),"nonfinite JSON number");return v
    return json.loads(b,object_pairs_hook=pairs,parse_constant=bad,parse_float=finite)
def same(a,b): return json.dumps(a,sort_keys=True,allow_nan=False)==json.dumps(b,sort_keys=True,allow_nan=False)

def read_session(export,root):
    root=P(root).resolve(strict=True); raw=P(export).read_bytes();s=strict_json(raw)
    q=s['scheduler']; require(s['initialized'] is True and q['schema']==74 and q['policy']=='dependency' and q['budget']==739968 and q['pending'] is None,'not a settled repair experiment')
    require(not P(str(root)+'.live75.lock').exists(),'session still locked; use closed session')
    jobs=q['jobs']; require(all(j['cursor']==1 and len(j['attempts'])==1 for j in jobs),'not a single-attempt route')
    require(sum(j['attempts'][0]['charged'] for j in jobs)==q['spent'],'charge mismatch')
    rec={}
    for w in s['recordings']:
        key=(w['job'],w['attempt'],w['direction']); require(type(key[0]) is int and type(key[1]) is int and key not in rec,'invalid/duplicate recording')
        rel=w['relative'].replace('\\','/'); expected=f'job-{key[0]}-attempt-{key[1]}/{key[1]}-{key[2]}.wav'
        require(key[2] in ('forward','return') and rel==expected and w['file']==expected.split('/')[1],'unexpected recording path')
        f=root/rel;require(f.is_file() and not f.is_symlink() and not f.parent.is_symlink() and f.resolve().is_relative_to(root),'recording path invalid')
        require(f.stat().st_size<=2_000_044,'recording too large');b=f.read_bytes()
        require(digest(b)==w['sha256'],'recording hash mismatch: '+rel)
        n=w['samples']; require(type(n) is int and n>=320 and len(b)==44+2*n,'PCM size mismatch')
        head=struct.pack('<4sI4s4sIHHIIHH4sI',b'RIFF',len(b)-8,b'WAVE',b'fmt ',16,1,1,16000,32000,2,16,b'data',2*n)
        require(b[:44]==head,'noncanonical PCM header'); samples=struct.unpack('<'+str(n)+'h',b[44:]);peak=max(map(abs,samples))
        require(peak==w['peak'],'PCM peak mismatch')
        rec[key]=(w,b,samples)
    expected={(j['n'],1,d) for j in jobs for d in (('forward','return') if j['action']=='query' else ('forward',))}
    require(set(rec)==expected,'recording inventory mismatch')
    return s,rec,digest(raw)

def compare(a,b):
    sa,ra,_=a;sb,rb,_=b;qa=sa['scheduler'];qb=sb['scheduler']
    ja,jb=qa['jobs'],qb['jobs']; require(len(ja)==6 and len(jb)==7,'expected completed A and B routes')
    require(same(ja[:5],jb[:5]) and same([o['p'] for o in sa['endpoints']['requester']['offers']],[o['p'] for o in sb['endpoints']['requester']['offers']]),'common job/offer records differ')
    require(qa['spent']==739968 and qb['spent']==725632,'unexpected route charge')
    require([(j['id'],j['action']) for j in ja]==[('1:0','data'),('1:1','data'),('1:1','query'),('1:0','query'),('1:0','data'),('1:1','query')],'A route differs')
    require([(j['id'],j['action']) for j in jb[5:]]==[('2:0','data'),('2:1','data')],'B route differs')
    common={k for k in ra if k[0]<=5};require(common=={k for k in rb if k[0]<=5} and all(ra[k][1]==rb[k][1] for k in common),'common PCM differs')
    require(sum(j['attempts'][0]['charged'] for j in ja[:5])==570752,'common charge differs')
    return sorted(common)

def waveform(samples):
    # Same fixed full-scale axis for every recording, no normalization.
    n=len(samples); bars=[]
    for i in range(320):
        v=samples[i*n//320:(i+1)*n//320]; lo=min(v);hi=max(v)
        bars.append(f'M{i} {40-hi*39/32768:.2f}V{40-lo*39/32768:.2f}')
    return '<svg viewBox="0 0 320 80" role="img" aria-label="Fixed-scale PCM waveform"><path d="M0 40H320" stroke="#888"/><path d="'+''.join(bars)+'" stroke="#167c80" fill="none"/></svg>'

def render(a,b):
    common=compare(a,b);out=['<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; script-src \'unsafe-inline\'; media-src data:"><title>MHAC paired replay — HOLD</title><style>body{font:16px system-ui;max-width:1050px;margin:24px auto;padding:0 16px;color:#202a32;background:#f7f8fa}h1{font-size:1.8rem}h2{font-size:1.25rem}section,article{background:white;border:1px solid #ccd2d8;padding:12px;border-radius:8px;margin:12px 0}table{border-collapse:collapse;width:100%;table-layout:fixed}td,th{padding:8px;border-bottom:1px solid #ddd;text-align:left;overflow-wrap:anywhere}svg,audio{width:100%}svg{background:#eef2f4}pre{white-space:pre-wrap;overflow-wrap:anywhere}.pair{display:grid;grid-template-columns:1fr 1fr;gap:12px}@media(max-width:650px){.pair{grid-template-columns:1fr}}button{padding:8px;margin:4px}</style><h1>Finite-budget acoustic replay</h1><p>Draft/HOLD · Synthetic sessions · Read-only export comparison, not authentication or proof of complete command history. Use low device volume. No autoplay or gain normalization.</p>']
    def cell(s):return '<td>'+H(str(s))+'</td>'
    out.append('<table><thead><tr><th>Measured outcome</th><th>A · Confirmation</th><th>B · Additional DATA</th></tr></thead><tbody>')
    for label,fn in [('Budget (s)',lambda s:s['scheduler']['budget']/16000),('Charged (s)',lambda s:s['scheduler']['spent']/16000),('Unused (s)',lambda s:(s['scheduler']['budget']-s['scheduler']['spent'])/16000),('Requester STOPPED evidence',lambda s:next(o['evidence'] for o in s['endpoints']['requester']['offers'] if o['p']['source']==1 and o['g']==1)),('Evaluator-only remote effects',lambda s:s['endpoints']['reporter']['semantic']['effects'])]:
        out.append('<tr>'+cell(label)+cell(fn(a[0]))+cell(fn(b[0]))+'</tr>')
    out.append('</tbody></table><p>Common completed job records: 5; byte-identical common recordings: '+str(len(common))+'. Export hashes: <code>'+a[2]+'</code> / <code>'+b[2]+'</code>.</p><button id="stop">Stop all audio</button><h2>Common recordings (same bytes in A and B)</h2>')
    def track(key,rec):
        w,pcm,samples=rec[key];j,attempt,d=key
        return f'<article><h3>Job {j} / {H(d)}</h3><p>{H(w["channel"])} · {len(samples)/16000:.3f} s recorded · peak {w["peak"]}/32768</p>'+waveform(samples)+'<audio controls preload="none" aria-label="'+H(f'Job {j} {d} recording')+'" src="data:audio/wav;base64,'+base64.b64encode(pcm).decode()+'"></audio></article>'
    out.extend(track(k,a[1]) for k in common)
    out.append('<h2>After the fork</h2><div class="pair">')
    for label,(_,rec,_) in [('A · Confirmation',a),('B · Additional DATA',b)]:
        out.append('<section><h2>'+label+'</h2>');out.extend(track(k,rec) for k in sorted(rec) if k not in common);out.append('</section>')
    out.append('</div><script>const players=[...document.querySelectorAll("audio")];for(const a of players){a.volume=.12;a.addEventListener("play",()=>{for(const b of players)if(b!==a)b.pause()})}document.getElementById("stop").onclick=()=>players.forEach(a=>a.pause());</script></html>')
    return '\n'.join(out)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('a_export','a_session','b_export','b_session','output'):p.add_argument(n,type=P)
    x=p.parse_args();a=read_session(x.a_export,x.a_session);b=read_session(x.b_export,x.b_session)
    report=render(a,b)
    with x.output.open('x',encoding='utf-8',newline='\n') as f:f.write(report)
if __name__=='__main__':main()
