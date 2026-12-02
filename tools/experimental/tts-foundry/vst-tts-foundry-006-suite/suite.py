"""One source checkout, one pinned SDK checkout, independent CMake build trees.

The two original projects retain their qualified source and test contracts.
Fresh rebuilds are new evidence; never substitute them for admitted M5 binaries.
"""
import argparse
import hashlib
import json
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[3]
WAVES = (
    ("first", "vst-tts-foundry-001", "1227465e2a609e894d30d22270a6d0f358366898"),
    ("second", "vst-tts-foundry-003", "7d880ca28ad86b83800d55028dfaba0f268c7c73"),
)
TARGETS = {
    "first": ("MHACLogos", "MHACArticulum", "validator", "mhac_tts_sdk_probe",
              "mhac_tts_editor_probe", "mhac_tts_audition", "mhac_tts_preset_bank", "mhac_tts_render"),
    "second": ("MHACPolyphoneme", "MHACSemanticVoices", "validator", "mhac_tts003_sdk_probe",
               "mhac_tts003_editor_probe", "mhac_tts003_native", "mhac_tts003_runtime_controls"),
}
RESOURCES = {"first": (("MHACLogos","logos.uidesc"),("MHACArticulum","articulum.uidesc")),
             "second": (("MHACPolyphoneme","polyphoneme.uidesc"),("MHACSemanticVoices","semantic.uidesc"))}
FROZEN_FIRST = "d5bd6a130bb07ab5347f1ca54442b9949fb03b33"

def git(*args):
    return subprocess.check_output(["git","-C",str(ROOT),*args], text=True).strip()

def run(*args, env=None):
    cmd = [str(x) for x in args]
    print("+", subprocess.list2cmdline(cmd), flush=True)
    subprocess.run(cmd, cwd=ROOT, env=env, check=True)

def need(ok, msg):
    if not ok:
        raise RuntimeError(msg)

def verify_source():
    head = git("rev-parse", "HEAD")
    tree = git("rev-parse", "HEAD^{tree}")
    need(not git("status","--porcelain","--untracked-files=no"),"tracked checkout dirty")
    result = {}
    for key,name,pin in WAVES:
        src=HERE.parent/name
        rel=src.relative_to(ROOT).as_posix()
        actual=git("rev-parse","HEAD:"+rel)
        need(actual==pin, "source subtree differs: "+name)
        result[key]={"path":rel,"tree":actual}
    return {"source":head,"tree":tree,"waves":result}

def write_json(path, value):
    path.write_text(json.dumps(value,indent=2)+"\n",encoding="utf-8")

def resources(src, build, key, sdk):
    out=build/"validation";out.mkdir(exist_ok=True)
    lines=[]
    for bundle,ui in RESOURCES[key]:
        paths=[p for p in build.rglob(bundle+".vst3") if p.is_dir()]
        need(len(paths)==1,"built bundle population "+bundle)
        folder=paths[0]/"Contents/Resources"
        for original in (sdk/"LICENSE.txt",src.parent/"vst-tts-foundry-001/SDK-LOCK.txt",src/ui):
            actual=folder/original.name
            need(actual.is_file() and actual.read_bytes()==original.read_bytes(),"authentic resource missing: "+str(actual))
            lines.append("PASS "+bundle+"/"+original.name+" "+hashlib.sha256(actual.read_bytes()).hexdigest())
    (out/"built-resource-completeness.txt").write_text("\n".join(lines)+"\n",encoding="utf-8")

def execute(mode, build, sdk, jobs):
    receipt=verify_source()
    if mode=="verify":
        print(json.dumps(receipt,indent=2));return
    need(not build.exists(),"use a new build directory for exact evidence")
    build.mkdir(parents=True)
    write_json(build/"source.json",receipt)
    first=HERE.parent/WAVES[0][1]
    env=dict(os.environ,ASAN_OPTIONS="detect_leaks=1:halt_on_error=1",
             UBSAN_OPTIONS="halt_on_error=1:print_stacktrace=1")
    if mode=="vst3":
        need(sdk is not None and sdk.is_dir(),"--sdk required")
        run(sys.executable,first/"verify_sdk.py",sdk)
        # First-wave package verification compares frozen wrappers to this ref.
        if subprocess.run(["git","-C",str(ROOT),"cat-file","-e",FROZEN_FIRST+"^{commit}"],
                          capture_output=True).returncode:
            run("git","fetch","--no-tags","--depth=1","origin",FROZEN_FIRST)
    run(sys.executable,first/"test_module_identity.py")
    for key,name,pin in WAVES:
        src=HERE.parent/name
        out=build/key
        config="RelWithDebInfo" if mode=="sanitizer" else "Release"
        args=["cmake","-S",src,"-B",out,"-DCMAKE_BUILD_TYPE="+config]
        if sys.platform=="win32":
            args+=["-A","x64"]
        if mode=="sanitizer":
            need(sys.platform.startswith("linux"),"sanitizers qualified on Linux only")
            args+=["-DCMAKE_CXX_FLAGS=-fsanitize=address,undefined -fno-omit-frame-pointer"] if key=="first" else ["-DMHAC_SANITIZERS=ON"]
        if mode=="vst3":
            args+=["-DMHAC_BUILD_VST3=ON","-DMHAC_VST3_SDK="+str(sdk)]
        run(*args)
        cmd=["cmake","--build",out,"--config",config,"--parallel",jobs]
        if mode=="vst3":
            cmd+=["--target",*TARGETS[key]]
        run(*cmd,env=env)
        tests=["ctest","--test-dir",out,"-C",config,"--output-on-failure"]
        if key=="first":
            if mode=="sanitizer": tests+=["-R","tts_native|tts_state|tts_thread"]
            elif mode=="vst3": tests+=["-R","tts_specimens|tts_preset_bank"]
        run(*tests,env=env)
        if mode=="vst3":
            resources(src,out,key,sdk)
            if key=="first" and sys.platform.startswith("linux"):
                log=out/"validation/shared-resource-repro.txt"
                p=subprocess.run([sys.executable,str(src/"resource_copy_repro.py"),str(sdk)],
                                 cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
                log.write_text(p.stdout,encoding="utf-8");print(p.stdout)
                need(p.returncode==0,"shared resource reproduction failed")
            (out/"source-head.txt").write_text(receipt["source"]+"\n",encoding="ascii")
            if key=="first": run(sys.executable,src/"validate_bundles.py",out)
            else: run(sys.executable,src/"qualify_package.py",out,sdk)
    need(verify_source()==receipt,"source changed during build")
    if mode=="vst3":run(sys.executable,first/"verify_sdk.py",sdk)
    write_json(build/"completed.json",{**receipt,"mode":mode,"status":"PASS",
               "scope":"combined source checkout; not an independent application host or owner audition"})
    print("FOUNDRY_006_SOURCE_SUITE_PASS",mode,flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode",choices=("verify","native","sanitizer","vst3"))
    p.add_argument("--build",type=pathlib.Path)
    p.add_argument("--sdk",type=pathlib.Path)
    p.add_argument("--jobs",type=int,default=2)
    a=p.parse_args()
    need(1<=a.jobs<=16,"bounded build parallelism")
    if a.mode!="verify":need(a.build is not None,"--build required")
    execute(a.mode,a.build.resolve() if a.build else None,a.sdk.resolve() if a.sdk else None,a.jobs)
if __name__=="__main__":main()
