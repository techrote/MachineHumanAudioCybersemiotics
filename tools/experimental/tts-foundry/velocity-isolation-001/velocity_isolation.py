"""Paired Windows host event normalization; no producer rebuild or promotion."""
import csv
import json
import pathlib
import re
import struct
import sys
import math

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "fp-isolation-001"))
import fp_isolation as f
import paired_replay as p

COLLECTION = "068fc12ac2fb70c96e59022d6c36bf5c1b4ac09c"
PRODUCER = "b42978b1af431aa50099a3b5af57fc9f34149c44"
PRODUCER_ZIP = "0e18f8ae15f8f17cca2b2e07ff9ecdad8aa6ac7c473caf09494dc5e2e1e1eb5a"
REL = pathlib.Path("tools/experimental/tts-foundry/vst-tts-four-instrument-collection")
TRACK = "polyphoneme"
BUNDLE, PRESET, CID, PRESET_SHA, _ = p.TRACKS[TRACK]
PERFORMANCE_HISTORY = "fbdc47ee77b489585ae8438ff6338a02478426f9c0c3d31d41725436133b7cda"
PERFORMANCE_PRODUCER = "e693dd5c1eb20d124aba68d495ed1764017d51e21a67e9c0bed3a41875fe33b8"
ANCHOR = "e.noteOn.velocity=static_cast<float>(x.velocity)/127.f;"
TRACE = """e.noteOn.velocity=historicalVelocity
                    ? static_cast<float>(x.velocity)*0x1.020408p-7f
                    : static_cast<float>(x.velocity)/127.f;
                std::uint32_t velocityBits=0;
                std::memcpy(&velocityBits,&e.noteOn.velocity,sizeof(velocityBits));
                std::cout<<"VELOCITY_BITS "<<x.frame<<" "<<x.id<<" "<<x.velocity<<" "<<std::hex<<velocityBits<<std::dec<<"\\n";"""

def replace(s, old, new):
    p.need(s.count(old) == 1, "unique source anchor: " + old)
    return s.replace(old, new)

def instrument(src):
    s = replace(src, "namespace {\nusing Bytes=", "namespace {\nbool historicalVelocity=false;\nusing Bytes=")
    s = replace(s, 'require(argc==8,"usage: renderer bundle track schedule.csv preset.vstpreset output.wav state.bin create|load");',
        'require(argc==9,"diagnostic requires velocity mode");\n        const std::string mode=argv[8];\n        require(mode=="division"||mode=="reciprocal","velocity mode");\n        historicalVelocity=mode=="reciprocal";')
    return replace(s, ANCHOR, TRACE)

def f32(v):
    return struct.unpack("<f", struct.pack("<f", v))[0]

def bits(v, mode):
    x = v / 127 if mode == "division" else v * f32(1/127)
    return struct.unpack("<I", struct.pack("<f", x))[0]

def event_trace(log, schedule, mode):
    with schedule.open(newline="", encoding="utf8") as fp:
        rows = [(int(x["frame"]), int(x["id"]), int(x["velocity"]))
                for x in csv.DictReader(fp) if x["on"] == "1"]
    actual = [(int(a), int(b), int(c), int(d,16)) for a,b,c,d in
              re.findall(r"^VELOCITY_BITS (\d+) (\d+) (\d+) ([0-9a-fA-F]+)$",
                         log, re.M)]
    expected = [(*row,bits(row[2],mode)) for row in rows]
    p.need(actual == expected and actual, "actual event velocity bit trace " + mode)
    return [dict(frame=a,id=b,midi_velocity=c,velocity_bits=f"{d:08x}") for a,b,c,d in actual]

def main(root,sdk,inputs,out):
    p.need(sys.platform=="win32","native Windows only")
    p.need(f.git(root,"rev-parse","HEAD")==COLLECTION and not f.git(root,"status","--porcelain"),"immutable collection source checkout")
    src=root/REL
    cpp=src/"collection_render.cpp"; cm=src/"CMakeLists.txt"
    p.need(f.git(root,"hash-object",str(cpp))=="181fbee5d9a34c9dbd9dc62823d3d5ecdbad3335","renderer blob")
    p.need(f.git(root,"hash-object",str(cm))=="160a78a85a63251778c8d68705c470eb6351a4a9","CMake blob")
    out.mkdir(); work=out/"private-work";work.mkdir()
    f.run([sys.executable,src.parent/"vst-tts-foundry-001/verify_sdk.py",sdk],out/"sdk.log")
    cpp.write_text(instrument(cpp.read_text(encoding="utf8")),encoding="utf8",newline="\n")
    cm.write_text(replace(cm.read_text(encoding="utf8"),
      'target_compile_definitions(mhac_collection_render PRIVATE NOMINMAX)',
      'target_compile_definitions(mhac_collection_render PRIVATE NOMINMAX)\n  target_compile_options(mhac_collection_render PRIVATE /fp:precise)'),
      encoding="utf8",newline="\n")
    p.need(set(f.git(root,"diff","--name-only").splitlines())=={(REL/"collection_render.cpp").as_posix(),(REL/"CMakeLists.txt").as_posix()},"disposable host edits only")
    (out/"candidate-renderer.cpp").write_bytes(cpp.read_bytes())
    build=work/"build"
    f.run(["cmake","-S",src,"-B",build,"-A","x64","-DCMAKE_BUILD_TYPE=Release","-DMHAC_VST3_SDK="+str(sdk)],out/"configure.log")
    f.run(["cmake","--build",build,"--config","Release","--parallel","2","--target","mhac_collection_render"],out/"build.log")
    logs=[x for x in build.rglob("CL.command.1.tlog") if any("mhac_collection_render" in q.lower() for q in x.parts)]
    p.need(logs,"actual host compiler commands")
    commands="\n".join(x.read_bytes().decode("utf-16" if x.read_bytes().startswith(b"\xff\xfe") else "utf-8-sig") for x in logs)
    (out/"compiler-commands.txt").write_text(commands,encoding="utf8")
    flags=re.findall(r"/fp:(?:fast|precise|strict)",commands,re.I)
    p.need(flags and flags[-1].lower()=="/fp:precise","effective precise host target flags")
    hosts=list(build.rglob("mhac_collection_render.exe"));p.need(len(hosts)==1,"unique host");host=hosts[0]
    hist=f.get_historical(inputs/"rev10.zip")
    p.PINS["production"]=(PRODUCER_ZIP,PRODUCER)
    producer=p.load(inputs/"production.zip","production")
    prefix=f.PREFIX+"Qualification/TTS/"
    preset=hist[prefix+"CompositionInputs/Presets/"+TRACK+"/"+PRESET]
    p.need(p.sha(preset)==PRESET_SHA and producer["ModuleSpecimens/Presets/"+PRESET]==preset,"exact historical preset")
    preset_path=p.write(work,PRESET,preset); state=p.comp(preset,CID)
    module=work/(BUNDLE+".vst3")
    for name,data in producer.items():
        if name.startswith(BUNDLE+".vst3/"):p.write(work,name,data)
    binary=module/"Contents/x86_64-win"/(BUNDLE+".vst3")
    p.need(binary.is_file(),"actual production binary")
    receipt={"scope":"paired host normalization, diagnostic only","collection_source":COLLECTION,
             "producer":PRODUCER,"producer_archive":PRODUCER_ZIP,"module_sha256":f.digest(binary),
             "renderer_sha256":f.digest(host),"fp_flags":flags,"preset_sha256":p.sha(preset),"renders":{}}
    for edition,session in p.EDITIONS.items():
        schedule=hist[prefix+"CompositionInputs/"+edition+"/"+TRACK+".csv"]
        p.need(schedule==producer[session+"/"+TRACK+".csv"],"exact producer schedule")
        sched=p.write(work,edition+".csv",schedule)
        h=hist[prefix+"CompositionReplay/"+edition+"/"+TRACK+".wav"]
        q=producer[session+"/Stems/"+TRACK+".wav"]
        p.need(hist[prefix+"CompositionReplay/"+edition+"/"+TRACK+".bin"]==state,"historical stopped state")
        if edition=="Performance":
            p.need(p.sha(h)==PERFORMANCE_HISTORY and p.sha(q)==PERFORMANCE_PRODUCER,"known adverse reference hashes")
        hpath=p.write(out,"reference/"+edition+"/historical.wav",h)
        qpath=p.write(out,"reference/"+edition+"/producer.wav",q)
        for mode in ("division","reciprocal"):
            dst=out/edition/mode;dst.mkdir(parents=True)
            wav=dst/"audio.wav";saved=dst/"state.bin"
            f.run([host,module,TRACK,sched,preset_path,wav,saved,"load-exact",mode],dst/"renderer.log")
            log=(dst/"renderer.log").read_text(encoding="utf8")
            p.need("COLLECTION_TRACK_PASS "+TRACK in log,"actual renderer result")
            p.need(saved.read_bytes()==state,"exact stopped state")
            trace=event_trace(log,sched,mode)
            signal=p.wave(wav)
            result={"wav_sha256":f.digest(wav),"historical_sha256":p.sha(h),"producer_sha256":p.sha(q),
                    "state_sha256":f.digest(saved),"schedule_sha256":f.digest(sched),
                    "exact_historical":wav.read_bytes()==h,"exact_producer":wav.read_bytes()==q,
                    "historical_delta":p.compare(p.wave(hpath),signal),
                    "producer_delta":p.compare(p.wave(qpath),signal),"event_velocity_bits":trace}
            receipt["renders"][edition+"/"+mode]=result
            (out/"receipt.json").write_text(json.dumps(receipt,indent=2),encoding="utf8")
    receipt["causal_witness"]=all(receipt["renders"][e+"/division"]["exact_producer"] and
        receipt["renders"][e+"/reciprocal"]["exact_historical"] for e in p.EDITIONS)
    (out/"receipt.json").write_text(json.dumps(receipt,indent=2),encoding="utf8")
    f.run([sys.executable,src.parent/"vst-tts-foundry-001/verify_sdk.py",sdk],out/"sdk-after.log")
    p.need(receipt["causal_witness"],"normalization not sufficient; preserve adverse outputs")
    print("VELOCITY_CAUSAL_WITNESS exact producer division and historical reciprocal, both editions")

if __name__=="__main__":
    main(*(pathlib.Path(a).resolve() for a in sys.argv[1:]))
