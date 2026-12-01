"""Independent host implementation smoke and real-module cross-plugin render.
The official SDK validator/probes are separate per-plugin Windows jobs.
"""
import argparse, hashlib, json, math, time, wave, struct
from pathlib import Path
import numpy as np
import pedalboard as pb
from pedalboard import load_plugin
from cumulative_host_plan import plan, admit_completed
MIDI=[(bytes([0x90,48,84]),0.0),(bytes([0x90,55,72]),0.24),(bytes([0x80,48,0]),0.80),(bytes([0x90,60,76]),0.92),(bytes([0x80,55,0]),1.05),(bytes([0x80,60,0]),1.64)]
def require(x,msg):
    if not x: raise RuntimeError(msg)
def wav(path,arr,rate):
    path.parent.mkdir(parents=True,exist_ok=True)
    with wave.open(str(path),"wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(rate)
        w.writeframes(np.rint(np.clip(arr.T,-1,1)*32767).astype("<i2").tobytes())
def bounded(x,rate):
    require(x.shape==(2,rate*3) and np.isfinite(x).all(),"invalid stereo frames/nonfinite")
    require(float(np.max(np.abs(x)))<=8.0,"unbounded output")
    return x
def load(root,row):
    bundle=root/"VST3"/row["kind"]/row["bundle"]; inner=bundle/"Contents/x86_64-win"/bundle.name
    require(hashlib.sha256(inner.read_bytes()).hexdigest()==row["binary_sha256"],"host binary identity")
    try: p=load_plugin(str(bundle)); method="bundle"
    except Exception: p=load_plugin(str(inner)); method="inner-module"
    require(bool(p.is_instrument)==(row["kind"]=="Instruments"),"plugin category")
    return p,method
def prepare(p,instrument,rate,block):
    if instrument: p([],sample_rate=rate,duration=0.05,num_channels=2,buffer_size=block,reset=True)
    else: p(np.zeros((2,64),dtype=np.float32),sample_rate=rate,buffer_size=block,reset=True)
def render(p,inst,rate,block,signal):
    t=time.perf_counter()
    if inst: y=p(MIDI,sample_rate=rate,duration=3.0,num_channels=2,buffer_size=block,reset=False)
    else: y=p(signal.copy(),sample_rate=rate,buffer_size=block,reset=False)
    return bounded(np.asarray(y),rate),time.perf_counter()-t
def gain(x):
    return x*min(1.0,0.22/max(1e-9,float(np.max(np.abs(x)))))
def main(root, cumulative21=False):
    catalog=json.loads((root/"Catalogue/catalogue.json").read_text(encoding="utf-8")); rows={x["bundle"][:-5]:x for x in catalog["plugins"]}
    lock=json.loads((Path(__file__).resolve().parent/"staged-21-source-lock.json").read_text(encoding="utf-8"))
    chains=plan(lock,catalog,cumulative21)
    q=root/"Qualification"; report={"status":"running","source":catalog["source"],"host":"Pedalboard "+pb.__version__,"scope":"fresh default and matched restored-history stereo rendering, restore and block comparison; not full DAW/automation/auxiliary-bus qualification","modules":[],"chains":[],"failures":[]}
    def flush(): (q/"combined-host.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    flush()
    try:
        for rate in (44100,48000,96000):
            t=np.arange(3*rate,dtype=np.float64)/rate
            sig=np.stack([0.12*np.sin(2*np.pi*220*t),0.10*np.sin(2*np.pi*317*t)]).astype(np.float32); sig[:,int(1.5*rate):]=0
            for name,row in rows.items():
                inst=row["kind"]=="Instruments"; outputs=[]
                for block in (127,1024):
                    case={"bundle":name,"binary_sha256":row["binary_sha256"],"rate":rate,"block":block}
                    try:
                        cold,method=load(root,row); prepare(cold,inst,rate,block); state=cold.preset_data
                        fresh,_=render(cold,inst,rate,block,sig)
                        p,_=load(root,row); prepare(p,inst,rate,block); p.preset_data=state
                        y,elapsed=render(p,inst,rate,block,sig)
                        new,_=load(root,row); prepare(new,inst,rate,block); new.preset_data=state
                        y2,_=render(new,inst,rate,block,sig)
                        err=float(np.max(np.abs(y-y2))); default_err=float(np.max(np.abs(fresh-y)))
                        case.update({"load":method,"matched_restore_max_error":err,"default_vs_restored_max_error":default_err,"peak":float(np.max(np.abs(y))),"offline_seconds":elapsed})
                        require(float(np.max(np.abs(fresh)))>1e-7 and case["peak"]>1e-7,"silent default/restored state")
                        require(err<=2e-5,"matched fresh restore mismatch "+str(err))
                        outputs.append(y); case["status"]="pass"
                    except Exception as exc:
                        case["status"]="fail"; case["error"]=str(exc); report["failures"].append(dict(case))
                    report["modules"].append(case); flush()
                if len(outputs)==2:
                    err=float(np.max(np.abs(outputs[0]-outputs[1])))
                    report["modules"][-1]["partition_max_error"]=err
                    if err>2e-4:
                        report["failures"].append({"bundle":name,"rate":rate,"error":"partition mismatch","max_error":err})
                    flush()
        rate=48000; block=127
        # Routes selected and checked against immutable population before rendering.
        for label,instruments,effects in chains:
            try:
                folder=root/"Sessions"/"Stems"/label; stems=[]
                for name in instruments:
                    p,_=load(root,rows[name]); prepare(p,True,rate,block); y,_=render(p,True,rate,block,None)
                    stems.append(gain(y)); wav(folder/(name+".wav"),stems[-1],rate)
                dry=gain(sum(stems)); wav(folder/"dry.wav",dry,rate)
                y=dry
                for name in effects:
                    p,_=load(root,rows[name]); prepare(p,False,rate,block); y,_=render(p,False,rate,block,y); y=gain(y)
                    wav(folder/(name+".wav"),y,rate)
                require(float(np.max(np.abs(y)))>1e-7,"silent chain "+label)
                report["chains"].append({"name":label,"instruments":instruments,"effects":effects,"frames":len(y[0]),"rate":rate,"input_peak":float(np.max(np.abs(dry))),"output_peak":float(np.max(np.abs(y))),"routing":"serial effects, summed instrument stems, explicit peak cap 0.22 FS; frame aligned, no claim of latency compensation"})
            except Exception as exc:
                report["failures"].append({"chain":label,"error":str(exc)}); flush()
        midi=root/"Sessions"/"MIDI"; midi.mkdir(parents=True,exist_ok=True)
        (midi/"events.json").write_text(json.dumps([{"seconds":t,"bytes":list(b)} for b,t in MIDI],indent=2))
        # Standard MIDI file: 480 PPQ, 120 BPM; integer tick fixture.
        def vlq(v):
            b=[v&127];v>>=7
            while v:b.append((v&127)|128);v>>=7
            return bytes(reversed(b))
        track=bytearray(b"\x00\xff\x51\x03\x07\xa1\x20"); last=0
        for msg,seconds in MIDI:
            tick=round(seconds*960);track.extend(vlq(tick-last));track.extend(msg);last=tick
        track.extend(b"\x00\xff\x2f\x00")
        (midi/"fixture.mid").write_bytes(b"MThd"+struct.pack(">IHHH",6,0,1,480)+b"MTrk"+struct.pack(">I",len(track))+track)
        require(not report["failures"],"one or more module/chain cases failed: "+str(len(report["failures"])))
        report["status"]="pass"
        admission=admit_completed(lock,catalog,report,cumulative21)
        if admission is not None:
            (q/"cumulative-host-admission.json").write_text(json.dumps(admission,indent=2)+"\n",encoding="utf-8")
    except Exception as exc:
        report["status"]="fail"; report["error"]=str(exc); raise
    finally: flush()
if __name__=="__main__":
    a=argparse.ArgumentParser(); a.add_argument("root",type=Path); a.add_argument("--cumulative-21",action="store_true"); args=a.parse_args(); main(args.root,args.cumulative_21)
