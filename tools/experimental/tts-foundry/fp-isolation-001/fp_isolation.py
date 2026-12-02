"""Target-native FP isolation, diagnostic only. Never publish diagnostic binaries."""
import json, pathlib, re, shutil, subprocess, sys, zipfile, hashlib, struct
import paired_replay as p

HIST = "7f45c1580f3c65b6cf5c468fdd665c2a9ef2c3cc"
CORR = "1b017884ecd47ca321d28170671bee07008751e7"
EXPR = "1987f7f8a502f371f4dd8bf26081aa06b640b9b6"
TRACK = "semantic-voices"
BUNDLE, PRESET, CID, PRESET_SHA, _ = p.TRACKS[TRACK]
PREFIX = "MHAC-VST3/"
COLL = "b4eaf790cdf1a35ae8afa7ca325dbcfa552324e1e30ec7abadf8103ff037a512"
OUTER = "d1d114622130d19aa63cba55d422c2e5ad1b0491409a93888500da18f7d1f5ca"
EXPRESSIVE = "1ee78047c2cc9ef101f8a6574521d4442948edef4033ff2ad5ad66e5fe704347"
REL = pathlib.Path("tools/experimental/tts-foundry/vst-tts-foundry-003")
ORIG_SAMPLES = [(842161,1),(1217760,1),(1258411,0),(1353132,0),(1430865,1),(1437102,1)]
def run(args, log):
    with log.open("w", encoding="utf8") as f:
        f.write(subprocess.list2cmdline([str(a) for a in args])+"\n");f.flush()
        subprocess.run([str(a) for a in args], stdout=f, stderr=subprocess.STDOUT,check=True,timeout=1200)
def git(root,*args):
    return subprocess.check_output(["git","-C",str(root),*args],text=True).strip()
def digest(path):
    return p.sha(path.read_bytes())
def get_historical(outer):
    raw=outer.read_bytes();p.need(p.sha(raw)==OUTER,"revision-10 outer hash")
    entries=p.members(raw)
    hits=[b for n,b in entries.items() if n.endswith(".zip") and p.sha(b)==COLL]
    p.need(len(hits)==1,"revision-10 inner archive pin")
    return p.members(hits[0])
def diff(a,b):
    result=p.compare(a,b)
    result["bit_differences"]=sum(struct.pack("<f",x)!=struct.pack("<f",y) for x,y in zip(a,b))
    result["witnesses"]=[]
    for i,(x,y) in enumerate(zip(a,b)):
        xb=struct.pack("<f",x);yb=struct.pack("<f",y)
        if xb!=yb and len(result["witnesses"])<128:
            result["witnesses"].append({"frame":i//2,"channel":i%2,"ref_bits":xb.hex(),"actual_bits":yb.hex(),"ref":x,"actual":y})
    return result
def copy_module(files,prefix,target):
    for name,data in files.items():
        if name.startswith(prefix):
            p.write(target,name[len(prefix):],data)
    p.need((target/"Contents/x86_64-win"/(BUNDLE+".vst3")).is_file(),"module missing")
def build_variant(src,sdk,build,out,name,strict):
    target=out/name;target.mkdir()
    if strict:
        # Historical source remains byte-identical except target-local compile policy.
        cm=src/"CMakeLists.txt";s=cm.read_text(encoding="utf8")
        anchor="  target_compile_definitions(MHACSemanticVoices PRIVATE MHAC_SEMANTIC=1)"
        p.need(s.count(anchor)==1,"unique historical target")
        cm.write_text(s.replace(anchor,anchor+"\n  target_compile_options(MHACSemanticVoices PRIVATE /fp:precise)"),encoding="utf8")
    run(["cmake","-S",src,"-B",build,"-A","x64","-DCMAKE_BUILD_TYPE=Release","-DMHAC_BUILD_VST3=ON","-DMHAC_VST3_SDK="+str(sdk)],target/"configure.log")
    run(["cmake","--build",build,"--config","Release","--parallel","2","--target",BUNDLE],target/"build.log")
    logs=[x for x in build.rglob("CL.command.1.tlog") if any(BUNDLE.lower() in q.lower() for q in x.parts)]
    p.need(logs,"missing actual compiler command receipt")
    contents=[]
    for log in logs:
        raw=log.read_bytes();s=raw.decode("utf-16" if raw.startswith(b"\xff\xfe") else "utf-8-sig",errors="strict")
        contents.append(s)
    commands="\n".join(contents);(target/"compiler-commands.txt").write_text(commands,encoding="utf8")
    flags=re.findall(r"/fp:(?:fast|precise|strict)",commands,re.I)
    if strict:p.need(flags and flags[-1].lower()=="/fp:precise","effective precise compiler command not observed")
    (target/"flags.json").write_text(json.dumps({"fp_flags_in_command_log":flags,"strict_only":strict},indent=2),encoding="utf8")
    modules=[x for x in build.rglob(BUNDLE+".vst3") if x.is_dir()]
    p.need(len(modules)==1,"unique built bundle")
    return modules[0]
def main(root,sdk,inputs,out):
    p.need(sys.platform=="win32","Windows native only")
    out.mkdir(); work=out/"private-work";work.mkdir()
    src=root/REL;build=work/"build"
    p.need(git(root,"rev-parse","HEAD")==HIST and not git(root,"status","--porcelain"),"historical checkout")
    p.need(git(root,"rev-parse","HEAD:"+REL.as_posix()),"historical subtree")
    for name,sha in {"CMakeLists.txt":"31e5f7bae4512dd5186d72a587d0357aeaa80087","vst3.cpp":"8aabe5cc6b99b74ae5e6ef775860c72fce20b9fb","foundry.hpp":"b4844e739e71dd3d736a1ed489a3559c2220ad74"}.items():
        p.need(git(root,"hash-object",str(src/name))==sha,"historical source blob "+name)
    run([sys.executable,src.parent/"vst-tts-foundry-001/verify_sdk.py",sdk],out/"sdk.log")
    hist=get_historical(inputs/"rev10.zip")
    host=p.load(inputs/"historical.zip","historical")
    renderer=p.write(work,"mhac_collection_render.exe",host["Utilities/mhac_collection_render.exe"])
    preset=hist[PREFIX+"Qualification/TTS/CompositionInputs/Presets/"+TRACK+"/"+PRESET]
    p.need(p.sha(preset)==PRESET_SHA and preset==host["Composition/Presets/"+PRESET],"historical preset pin")
    state=p.comp(preset,CID);preset_path=p.write(work,PRESET,preset)
    refs={};schedules={}
    for e in p.EDITIONS:
        s=hist[PREFIX+"Qualification/TTS/CompositionInputs/"+e+"/"+TRACK+".csv"]
        p.need(s==host["Composition/"+e+"/"+TRACK+".csv"],"schedule drift")
        schedules[e]=p.write(work,e+".csv",s)
        ref=hist[PREFIX+"Qualification/TTS/CompositionReplay/"+e+"/"+TRACK+".wav"]
        refs[e]=p.write(out,"reference/"+e+".wav",ref)
        p.need(hist[PREFIX+"Qualification/TTS/CompositionReplay/"+e+"/"+TRACK+".bin"]==state,"historical stopped state")
    archived=work/"archived"/(BUNDLE+".vst3")
    copy_module(hist,PREFIX+"VST3/Instruments/"+BUNDLE+".vst3/",archived)
    del hist,host
    corrected=p.load(inputs/"corrected.zip","corrected")
    cm=work/"corrected"/(BUNDLE+".vst3")
    copy_module(corrected,BUNDLE+".vst3/",cm)
    p.need(corrected["ModuleSpecimens/Presets/"+PRESET]==preset,"corrected actual preset")
    del corrected
    p.PINS["expressive"]=(EXPRESSIVE,EXPR)
    expressive=p.load(inputs/"expressive.zip","expressive")
    em=work/"expressive"/(BUNDLE+".vst3")
    copy_module(expressive,BUNDLE+".vst3/",em)
    p.need(expressive["ModuleSpecimens/Presets/"+PRESET]==preset,"expressive actual preset")
    del expressive
    receipt={"scope":"diagnostic only; no promotion","historical_source":HIST,"source_tree":git(root,"rev-parse","HEAD:"+REL.as_posix()),"corrected":CORR,"expressive":EXPR,"renderer_sha256":digest(renderer),"preset_sha256":digest(preset_path),"renders":{}}
    def render(name,mod):
        for e in p.EDITIONS:
            dst=out/name/e;dst.mkdir(parents=True,exist_ok=True)
            wav=dst/"audio.wav"; saved=dst/"state.bin"
            args=[renderer,mod,TRACK,schedules[e],preset_path,wav,saved,"load-exact"]
            run(args,dst/"renderer.log")
            p.need("COLLECTION_TRACK_PASS "+TRACK in (dst/"renderer.log").read_text(encoding="utf8"),"native renderer witness")
            p.need(saved.read_bytes()==state,"exact stopped state "+name+"/"+e)
            result=diff(p.wave(refs[e]),p.wave(wav))
            receipt["renders"][name+"/"+e]={"module_sha256":digest(mod/"Contents/x86_64-win"/(BUNDLE+".vst3")),"wav_sha256":digest(wav),"state_sha256":digest(saved),"schedule_sha256":digest(schedules[e]),"reference_sha256":digest(refs[e]),**result}
            (out/"receipt.json").write_text(json.dumps(receipt,indent=2),encoding="utf8")
    # Actual archived reference first; then exact old-code rebuild and strict-only rebuild
    # in the same build tree, with SDK unchanged; render before reconfiguring.
    render("archived",archived)
    render("corrected",cm)
    render("expressive",em)
    render("historical-rebuild",build_variant(src,sdk,build,out,"historical-rebuild",False))
    render("strict-only",build_variant(src,sdk,build,out,"strict-only",True))
    p.need(len(receipt["renders"])==10,"matrix incomplete")
    p.need(git(root,"diff","--name-only")== (REL/"CMakeLists.txt").as_posix(),"unexpected historical source modification")
    run([sys.executable,src.parent/"vst-tts-foundry-001/verify_sdk.py",sdk],out/"sdk-after.log")
    print("FP_ISOLATION_MATRIX_COMPLETE 10 actual renders; no acceptance waiver")
if __name__=="__main__":main(*(pathlib.Path(a).resolve() for a in sys.argv[1:]))
