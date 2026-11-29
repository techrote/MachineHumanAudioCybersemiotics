#!/usr/bin/env python3
"""Execute exact extracted VST modules; keep original M3 stems and source packages."""
import argparse
import array
import json
import math
import os
import pathlib
import shutil
import struct
import subprocess
import sys
import tempfile
from collection import (ROOT, MANIFEST, encode, parse, require, sha, payload_manifest,
                        verify_collection, write_zip, PLATFORMS)

TRACKS = ("logos","articulum","polyphoneme","semantic-voices")
PRESETS = {"polyphoneme":"paper-canon.vstpreset","semantic-voices":"glass-door.vstpreset"}
GAINS = {"logos":0.20,"articulum":0.15,"polyphoneme":0.25,"semantic-voices":0.20}
FRAMES = 48000*32
SESSION = "Upstream/second-wave/WorkshopSession"
PRESET_ROOT = "Upstream/second-wave/ModuleSpecimens/Presets"
def extract(files, dest):
    dest.mkdir(parents=True)
    for name,data in files.items():
        p=dest.joinpath(*name.split("/"))
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_bytes(data)
        if p.name in ("mhac_tts_audition","mhac_collection_render"):
            p.chmod(0o755)

def executable(build,name):
    ext=".exe" if os.name=="nt" else ""
    found=[p for p in build.rglob(name+ext) if p.is_file()]
    require(len(found)==1,"expected one "+name+": "+str(found))
    return found[0].resolve()

def run(args,receipt,marker):
    result=subprocess.run([str(x) for x in args],stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT,timeout=240)
    receipt.write_bytes(result.stdout)
    text=result.stdout.decode("utf-8",errors="replace")
    require(result.returncode==0 and marker in text,
            "actual process failed: "+str(receipt)+"\n"+text[-5000:])
    return text

def read_wav(data):
    require(len(data)==44+FRAMES*8,"wrong float stem size")
    expected=struct.pack("<4sI4s4sIHHIIHH4sI",b"RIFF",36+FRAMES*8,b"WAVE",b"fmt ",
                         16,3,2,48000,48000*8,8,32,b"data",FRAMES*8)
    require(data[:44]==expected,"unexpected WAV header")
    x=array.array("f")
    x.frombytes(data[44:])
    if sys.byteorder!="little":x.byteswap()
    require(all(math.isfinite(v) and abs(v)<=1 for v in x),"nonfinite or overrange stem")
    require(any(x),"silent stem")
    return x

def metrics(x):
    return {"frames":FRAMES,"sample_rate":48000,"channels":2,
            "peak":max(abs(v) for v in x),"rms":math.sqrt(math.fsum(v*v for v in x)/len(x))}

def mix(stems, gains=GAINS):
    values={t:read_wav(stems[t]) for t in TRACKS}
    bound=sum(max(abs(v) for v in values[t])*gains[t] for t in TRACKS)
    require(all(math.isfinite(gains[t]) and gains[t]>0 for t in TRACKS) and bound<=0.8,"mix gain/headroom bound")
    output=array.array("f",(sum(values[t][i]*gains[t] for t in TRACKS) for i in range(FRAMES*2)))
    require(max(abs(v) for v in output)<=bound+1e-6,"mix headroom")
    require(any(output),"silent mix")
    result_metrics=metrics(output)
    if sys.byteorder!="little":output.byteswap()
    return stems["logos"][:44]+output.tobytes(), {t:metrics(values[t]) for t in TRACKS}, result_metrics

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--platform",choices=PLATFORMS,required=True)
    p.add_argument("--partial",type=pathlib.Path,required=True)
    p.add_argument("--build",type=pathlib.Path,required=True)
    p.add_argument("--output",type=pathlib.Path,required=True)
    p.add_argument("--source",required=True)
    p.add_argument("--tree",required=True)
    a=p.parse_args()
    lock=parse((ROOT/"INPUT-LOCK.json").read_bytes())
    initial=verify_collection(a.partial.read_bytes(),lock,a.platform)
    renderer=executable(a.build,"mhac_collection_render")
    validator=executable(a.build,"validator")
    output=a.output.resolve()
    output.parent.mkdir(parents=True,exist_ok=True)
    evidence=output.parent/"replay receipts"
    evidence.mkdir()
    bundles={b["track"]:b for w in lock["waves"] for b in w["bundles"]}
    with tempfile.TemporaryDirectory(prefix="mhac collection ") as tmp:
        work=pathlib.Path(tmp)
        root=work/"first extracted package"
        extract(initial,root)
        composition=root/"Composition"
        composition.mkdir()
        (composition/"Stems").mkdir()
        (composition/"Presets").mkdir()
        (composition/"AuthoredState").mkdir()
        for t in TRACKS:
            preset=composition/"Presets"/(t+".vstpreset")
            if t in PRESETS:shutil.copyfile(root/PRESET_ROOT/PRESETS[t],preset)
            bundle=root/(bundles[t]["stem"]+".vst3")
            schedule=root/SESSION/(t+".csv")
            run([renderer,bundle,t,schedule,preset,composition/"Stems"/(t+".wav"),
                 composition/"AuthoredState"/(t+".bin"),"load" if t in PRESETS else "create"],
                evidence/(t+"-initial.txt"),"COLLECTION_TRACK_PASS "+t)
            if t in PRESETS:
                require((composition/"Stems"/(t+".wav")).read_bytes()==
                        initial[SESSION+"/Stems/"+t+".wav"],"M3 stem replay differs: "+t)
        stems={t:(composition/"Stems"/(t+".wav")).read_bytes() for t in TRACKS}
        stereo,stats,mix_stats=mix(stems)
        (composition/"reference-mix.wav").write_bytes(stereo)
        # Separate gain-only audition; no raw stem is altered. Match full-window RMS
        # and constrain the conservative sum of scaled absolute peaks to 0.8.
        target=0.015
        audition_gains={t:target/stats[t]["rms"] for t in TRACKS}
        bound=sum(stats[t]["peak"]*audition_gains[t] for t in TRACKS)
        trim=min(1.0,0.799999/bound)
        audition_gains={t:g*trim for t,g in audition_gains.items()}
        audition,_,audition_stats=mix(stems,audition_gains)
        (composition/"level-matched-audition.wav").write_bytes(audition)
        for name in ("folded-light.mid","score.json","session-frames.txt",*(t+".csv" for t in TRACKS)):
            shutil.copyfile(root/SESSION/name,composition/name)
        score=parse((composition/"score.json").read_bytes())
        for t in score["tracks"]:
            t["status"]="actual-module-render"
            t["preset"]="Presets/"+t["id"]+".vstpreset"
        (composition/"score.json").write_bytes(encode(score))
        details={"source":a.source,"tree":a.tree,"upstream_inputs":parse(initial["Admission/inputs.json"]),
                 "schedule":{t:sha((composition/(t+".csv")).read_bytes()) for t in TRACKS},
                 "presets":{t:sha((composition/"Presets"/(t+".vstpreset")).read_bytes()) for t in TRACKS},
                 "authored_state":{t:sha((composition/"AuthoredState"/(t+".bin")).read_bytes()) for t in TRACKS},
                 "stems":{t:{"sha256":sha(stems[t]),**stats[t]} for t in TRACKS},
                 "mix":{"sha256":sha(stereo),"gains":GAINS,**mix_stats},
                 "level_matched_audition":{"sha256":sha(audition),"gains":audition_gains,
                    "full_window_target_rms":target,"headroom_trim":trim,
                    "peak_bound":sum(stats[t]["peak"]*audition_gains[t] for t in TRACKS),**audition_stats},
                 "scope":"initial actual extracted module renders; no independent host or owner claim"}
        (composition/"render-receipt.json").write_bytes(encode(details))
        (composition/"README.md").write_bytes((ROOT/"PERFORMANCE.md").read_bytes())
        result=dict(initial)
        result["Assembly-README.md"]=result["README.md"]
        result["README.md"]=(ROOT/"COLLECTION-GUIDE.md").read_bytes()
        for f in composition.rglob("*"):
            if f.is_file():result[f.relative_to(root).as_posix()]=f.read_bytes()
        for t in TRACKS:
            result["Composition/Validation/"+t+"-initial.txt"]=(evidence/(t+"-initial.txt")).read_bytes()
        renderer_name="Utilities/"+renderer.name
        result[renderer_name]=renderer.read_bytes()
        status=parse(result["Admission/status.json"])
        status.update({"disposition":"Draft/HOLD; four-engine SDK rendering candidate",
                       "actual_collection_module_replay":"INITIAL_PASS; final extraction receipt external",
                       "first_wave_session_stems":"actual extracted VST3 stereo float32",
                       "second_wave_session_stems":"M3 re-render byte exact; original preserved",
                       "four_engine_mix":"actual four raw stems, fixed explicit gains",
                       "collection_editor_interaction":"NOT_RUN",
                       "independent_hosts":"PENDING"})
        result["Admission/status.json"]=encode(status)
        result[MANIFEST]=encode(payload_manifest(result))
        write_zip(result,output)
        final=verify_collection(output.read_bytes(),lock,a.platform)
        require(final==result,"final archive bytes")
        final_root=work/"final extracted package"
        extract(final,final_root)
        replay_dir=work/"fresh replay output"
        replay_dir.mkdir()
        for t in TRACKS:
            bundle=final_root/(bundles[t]["stem"]+".vst3")
            run([validator,bundle],evidence/(t+"-validator.txt"),"0 tests failed")
            run([final_root/renderer_name,bundle,t,final_root/"Composition"/(t+".csv"),
                 final_root/"Composition"/"Presets"/(t+".vstpreset"),replay_dir/(t+".wav"),
                 replay_dir/(t+".bin"),"load"],evidence/(t+"-final.txt"),"COLLECTION_TRACK_PASS "+t)
            require((replay_dir/(t+".wav")).read_bytes()==stems[t],"final raw replay mismatch: "+t)
            require((replay_dir/(t+".bin")).read_bytes()==result["Composition/AuthoredState/"+t+".bin"],
                    "final state replay mismatch: "+t)
        replay_stems={t:(replay_dir/(t+".wav")).read_bytes() for t in TRACKS}
        require(mix(replay_stems)[0]==stereo,"reference mix replay mismatch")
        require(mix(replay_stems,audition_gains)[0]==audition,"level-matched audition replay mismatch")
        for p0,data in final.items():
            require((final_root/p0).read_bytes()==data,"final payload mutated: "+p0)
        output.with_suffix(".receipt.json").write_bytes(encode({
            "status":"FOUR_ENGINE_SDK_RENDER_PASS","source":a.source,"tree":a.tree,
            "platform":a.platform,"sha256":sha(output.read_bytes()),"manifest_sha256":sha(final[MANIFEST]),
            "four_final_validators":"PASS","four_final_exact_stem_state_replays":"PASS",
            "two_final_mix_replays":"PASS",
            "combined_graphical_editor":"NOT_RUN","independent_application_hosts":"PENDING",
            "owner_listening":"PENDING","catalogue_promotion":"NOT_AUTHORIZED",
            "details":details}))
        print("FOUR_ENGINE_SDK_RENDER_PASS",sha(output.read_bytes()))
if __name__=="__main__":main()
