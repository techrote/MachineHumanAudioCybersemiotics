"""Refs #512: synthetic v2 wire acquisition comparison, not admission/authentication.
Wire reference: #513 8012c8f7aa9f6074c3fe39283dae266a54ec2f1f.
Run: python burst-consensus.py OUTPUT (new directory; stdlib only).
"""
import hashlib, json, math, random, sys, wave
from pathlib import Path
from array import array
RATE, SLOT, HEADER, FRAME = 16000, 1280, 640, 31360
FREQ = [400+100*i for i in range(17)]
def protect(d):
    a=sum(d); b=sum((i+1)*v for i,v in enumerate(d)); z=(7*a-b)%17
    return list(d)+[(-a-z)%17,z]
def recover(w):
    m=[i for i,v in enumerate(w) if v is None]
    if len(m)>2:return None
    import itertools
    for vals in itertools.product(range(17),repeat=len(m)):
        x=list(w)
        for i,v in zip(m,vals):x[i]=v
        if x==protect(x[:6]):return x
    return None
def tag(w):
    n=int.from_bytes(hashlib.sha256(b'MHAC-relay-v2\0'+bytes(w)).digest()[:4],'big')%17**6
    d=[]
    for _ in range(6):d.append(n%17);n//=17
    return protect(d)
def wire(meta,body):
    w=protect(meta)+protect(body);return w+tag(w)
def tone(f,n,active,phase=0):
    return [round(4096*min(1,i/32,(active-1-i)/32)*math.sin(2*math.pi*f*i/RATE+phase)) if i<active else 0 for i in range(n)]
def render(w,phase=0):
    p=tone(2300,320,320,phase)+tone(2700,320,320,phase)
    for v in w:p+=tone(FREQ[v],SLOT,960,phase)
    return p
# Same normalized projection as v1/v2; precomputed finite bank.
BANK={(n,f):[(math.cos(2*math.pi*f*i/RATE),math.sin(2*math.pi*f*i/RATE)) for i in range(n)] for n in (320,640) for f in FREQ+[2300,2700]}
def score(x,f):
    n=len(x);e=sum(v*v for v in x)
    if e<n*250**2:return 0
    b=BANK[n,f];a=sum(v*c for v,(c,s) in zip(x,b));t=sum(v*s for v,(c,s) in zip(x,b))
    return 2*(a*a+t*t)/(n*e)
def symbol(x):
    z=sorted(((score(x,f),i) for i,f in enumerate(FREQ)),reverse=True)
    return z[0][1] if z[0][0]>=.85 and z[0][0]-z[1][0]>=.2 else None

def acquire(p,mode):
    if len(p)>FRAME+2048 or len(p)<FRAME:return None
    hits=[]
    for i in range(0,len(p)-FRAME+1,16):
        q=min(score(p[i:i+320],2300),score(p[i+320:i+640],2700))
        if q>=.72:hits.append((q,i))
    if not hits:return None
    _,start=max(hits,key=lambda h:(h[0],-h[1]))
    if any(abs(i-start)>=HEADER for _,i in hits):return None
    words=[]
    for j in range(24):
        k=start+HEADER+j*SLOT
        if mode=='baseline':v=symbol(p[k+160:k+800])
        else:
            votes=[symbol(p[k+i:k+i+320]) for i in (0,320,640)]
            good=[x for x in votes if x is not None]
            v=good[0] if len(good)>=2 and len(set(good))==1 else None
        words.append(v)
    blocks=[recover(words[i:i+8]) for i in (0,8,16)]
    if any(b is None for b in blocks):return None
    w=blocks[0]+blocks[1]
    if tag(w)!=blocks[2]:return None
    # Narrow laboratory contract: return protected fields, not an admitted AST.
    return w

def capture(w,case,seed):
    rng=random.Random(seed);p=render(w,rng.random()*6.28)
    if case!='clean':
        # First block's first three symbols, beyond its two-erasure capacity.
        for j in (0,2,4):
            k=HEADER+j*SLOT;other=(w[j]+5)%17
            if case=='burst':
                for i in range(320):p[k+i]=rng.randint(-8192,8192)
            elif case=='conflict':p[k:k+320]=tone(FREQ[other],320,320)
            elif case=='persistent':
                t=tone(FREQ[other],SLOT,960)
                for i in range(960):p[k+i]+=t[i]
            elif case=='erase':p[k:k+SLOT]=[0]*SLOT
            else:raise ValueError(case)
    return [0]*256+p+[0]*384

def write_wav(path,p):
    a=array('h',p)
    if sys.byteorder!='little':a.byteswap()
    with wave.open(str(path),'wb') as f:f.setparams((1,2,RATE,0,'NONE','not compressed'));f.writeframes(a.tobytes())
    return hashlib.sha256(path.read_bytes()).hexdigest()
def run(out):
    out.mkdir();A=wire([0,1,2,2,1,3],[1,7,0,13,13,13]);B=wire([0,2,2,3,2,4],[1,5,1,13,13,13]);rows=[]
    for case in ('clean','burst','conflict','persistent','erase'):
        for seed in (17,29,43):
            p=capture(A,case,seed);row={'case':case,'seed':seed,'samples':len(p),'peak':max(map(abs,p))}
            for mode in ('baseline','consensus'):
                x=acquire(p,mode);row[mode]='refused' if x is None else 'exact' if x==A[:16] else 'wrong'
            if seed==17:row['wav']=case+'.wav';row['sha256']=write_wav(out/row['wav'],p)
            rows.append(row)
    assert all(r['baseline']==r['consensus']=='exact' for r in rows if r['case']=='clean')
    assert all(r['consensus']=='exact' for r in rows if r['case']=='burst')
    assert all(r['consensus']=='refused' for r in rows if r['case'] in ('conflict','persistent','erase'))
    assert all('wrong' not in (r['baseline'],r['consensus']) for r in rows)
    # Same offered workload: A burst, B clean, one optional full-frame repair.
    # This is receiver-local acquisition scheduling, not sender acknowledgement.
    sessions=[]
    for mode in ('baseline','consensus'):
        frames=[capture(A,'burst',17),capture(B,'clean',29)];rx=[acquire(p,mode) for p in frames]
        if rx[0] is None:frames.append(capture(A,'clean',43));rx.append(acquire(frames[-1],mode))
        assert set(tuple(x) for x in rx if x is not None)=={tuple(A[:16]),tuple(B[:16])}
        pcm=sum(frames,[]);name=mode+'-session.wav';sessions.append({'mode':mode,'frames':len(frames),'samples':len(pcm),'distinct':2,'wav':name,'sha256':write_wav(out/name,pcm)})
    receipt={'wire_ref':'8012c8f7aa9f6074c3fe39283dae266a54ec2f1f','rows':rows,'sessions':sessions,'scope':'finite synthetic, nominal clock, bounded one-frame capture; public tag, no AST admission, no sender ACK or human evidence'}
    (out/'receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');print(json.dumps(receipt,indent=2))
if __name__=='__main__':run(Path(sys.argv[1]))
