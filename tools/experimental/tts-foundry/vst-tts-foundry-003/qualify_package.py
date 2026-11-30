"""Fail-closed actual module and clean extraction qualification for Foundry 003."""
import hashlib
import json
import pathlib
import re
import shutil
import stat
import struct
import subprocess
import sys
import zipfile
import workshop_session

SOURCE=pathlib.Path(__file__).resolve().parent
PREDECESSOR=SOURCE.parent/"vst-tts-foundry-001"
BUNDLES={
    "MHACPolyphoneme": (2300,"polyphoneme.uidesc","83E0A7C1F9B54D62A149EC7D40A3D8B6","2D6BE914715C48AD91FEA2B7C08356E2"),
    "MHACSemanticVoices": (2400,"semantic.uidesc","C69FD17698464E02B871A2C35169DF04","5A9C7E13A12D4F09B4C38D1E76F25AA9")
}
WINDOWS=sys.platform=="win32"
def need(condition,message):
    if not condition:
        raise RuntimeError(message)
def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()
def git(path,*args):
    return subprocess.check_output(["git","-C",str(path),*args],text=True).strip()
def files(root):
    paths=sorted(root.rglob("*"))
    need(not any(p.is_symlink() for p in paths),"symlink in package")
    return [p for p in paths if p.is_file()]
def manifest(root):
    return {p.relative_to(root).as_posix():sha(p) for p in files(root) if p!=root/"manifest.json"}
def archive(stage,path):
    with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED) as z:
        for p in files(stage):
            z.write(p,p.relative_to(stage).as_posix())
def extract(path,root):
    root.mkdir()
    with zipfile.ZipFile(path) as z:
        seen=set()
        for entry in z.infolist():
            p=pathlib.PurePosixPath(entry.filename)
            key=entry.filename.casefold()
            need(not p.is_absolute() and ".." not in p.parts and "\\" not in entry.filename and ":" not in entry.filename and key not in seen and not stat.S_ISLNK(entry.external_attr>>16),"unsafe archive member")
            seen.add(key)
        need(z.testzip() is None,"ZIP CRC")
        z.extractall(root)
    need(json.loads((root/"manifest.json").read_text())==manifest(root),"payload SHA mismatch")
def main():
    need(sys.platform in ("win32","linux"),"unsupported OS")
    build=pathlib.Path(sys.argv[1]).resolve()
    sdk=pathlib.Path(sys.argv[2]).resolve()
    out=build/"validation"
    out.mkdir(exist_ok=True)
    subprocess.run([sys.executable,str(PREDECESSOR/"verify_sdk.py"),str(sdk)],check=True)
    head=git(SOURCE,"rev-parse","HEAD")
    tree=git(SOURCE,"rev-parse","HEAD^{tree}")
    need((build/"source-head.txt").read_text().strip()==head,"source checkout mismatch")
    def find_exec(name):
        matches=sorted(p for p in build.rglob("*") if p.is_file() and p.name in (name,name+".exe"))
        need(matches,f"missing executable {name}")
        return matches[0]
    validator=find_exec("validator")
    probe=find_exec("mhac_tts003_sdk_probe")
    editor=find_exec("mhac_tts003_editor_probe")
    built={p.stem:p for p in build.rglob("*.vst3") if p.is_dir() and p.stem in BUNDLES}
    need(set(built)==set(BUNDLES),"two plugin bundles required")
    workshop_session.build(SOURCE/"workshop-score.json",build/"WorkshopSession")
    workshop_session.build(SOURCE/"workshop-score-performance.json",build/"WorkshopSessionRefined")
    def verify(bundle):
        first,ui,processor,controller=BUNDLES[bundle.stem]
        resources=bundle/"Contents"/"Resources"
        expected={"LICENSE.txt":sdk/"LICENSE.txt","SDK-LOCK.txt":PREDECESSOR/"SDK-LOCK.txt",ui:SOURCE/ui}
        for name,original in expected.items():
            p=resources/name
            need(p.is_file() and sha(p)==sha(original),f"missing or changed authentic resource: {p}")
        info=resources/"moduleinfo.json"
        need(info.is_file(),f"missing SDK moduleinfo: {info}")
        cids=re.findall(r'"CID"\s*:\s*"([0-9A-Fa-f]{32})"',info.read_text(encoding="utf-8"))
        need(len(cids)==2 and set(x.upper() for x in cids)=={processor,controller},f"incorrect moduleinfo identities {cids}")
        arch="x86_64-win" if WINDOWS else "x86_64-linux"
        suffix=".vst3" if WINDOWS else ".so"
        binary=bundle/"Contents"/arch/(bundle.stem+suffix)
        need(binary.is_file(),f"missing binary {binary}")
        data=binary.read_bytes()
        if WINDOWS:
            offset=struct.unpack_from("<I",data,0x3c)[0]
            need(data[:2]==b"MZ" and data[offset:offset+4]==b"PE\0\0" and struct.unpack_from("<H",data,offset+4)[0]==0x8664 and struct.unpack_from("<H",data,offset+24)[0]==0x20b,"not x64 PE32+")
        else:
            need(data[:6]==b"\x7fELF\x02\x01" and struct.unpack_from("<H",data,18)[0]==62,"not x64 ELF")
    def run(args,log,marker):
        result=subprocess.run([str(x) for x in args],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding="utf-8",errors="replace",timeout=240)
        log.write_text(result.stdout,encoding="utf-8")
        need(result.returncode==0 and marker in result.stdout,f"{log.name} failed:\n{result.stdout}")
        return result.stdout
    def exercise(bundle,tag):
        verify(bundle)
        first,_,processor,controller=BUNDLES[bundle.stem]
        run([validator,bundle],out/f"{tag}-{bundle.stem}-validator.txt","0 tests failed")
        args=[probe,bundle,first]
        if tag=="built":
            args.append(build/"module-specimens")
        else:
            args.extend(["--verify-presets",bundle.parent/"ModuleSpecimens"/"Presets"])
        result=run(args,out/f"{tag}-{bundle.stem}-host.txt","VST_TTS_HOST_PASS")
        need(result.count("VST_TTS_HOST_PASS")==2 and f"FACTORY_CIDS {processor} {controller}" in result,"factory/reload qualification")
        need(result.count("WORKSHOP_VSTPRESET_PASS")==4,"four real standard preset round trips")
        need(result.count("WORKSHOP_RAW_MODULE_PASS")==4,"four actual stereo module renders or exact extracted replay")
        need(result.count("WORKSHOP_SESSION_STEM_PASS")==1,"actual composition stem or exact extracted replay")
        need(result.count("WORKSHOP_REFINED_STEM_PASS")==1,"refined composition stem or exact extracted replay")
        need(result.count("WORKSHOP_M5_CONTINUITY_PASS")==2,"actual sample-offset continuity and restore witness")
        need(result.count("WORKSHOP_M4_PROCESS_PROFILE")==2,"actual irregular block process profiles")
        need(result.count("WORKSHOP_M5_RAW_PROFILE")==6,"actual raw workload process profiles")
        editor_args=[editor,bundle,first]
        if WINDOWS and tag=="built":
            editor_args.append(build/"Screenshots")
        editor_result=run(editor_args,out/f"{tag}-{bundle.stem}-editor.txt","VST_TTS003_EDITOR_PASS")
        if WINDOWS:
            need(f"WORKSHOP_GUI_PASS {first}" in editor_result,"actual workshop GUI interaction")
            need(f"WORKSHOP_M2_GUI_PASS {first}" in editor_result,"actual proportional editor gesture and form qualification")
            if first==2300:
                need("WORKSHOP_M3_LANE_PASS" in editor_result,"selected-only audition and routing")
            if tag=="built":
                screenshot=build/"Screenshots"/("POLYPHONEME.bmp" if first==2300 else "SEMANTIC-VOICES.bmp")
                if f"WORKSHOP_SCREENSHOT_PASS {first}" in editor_result:
                    need(screenshot.is_file() and screenshot.stat().st_size>100000 and screenshot.read_bytes()[:2]==b"BM","actual screenshot receipt")
                else:
                    need("WORKSHOP_SCREENSHOT_UNAVAILABLE" in editor_result,"screenshot disposition")
    for bundle in built.values():
        exercise(bundle,"built")
    stage=build/"distribution-staging"
    stage.mkdir()
    for bundle in built.values():
        shutil.copytree(bundle,stage/bundle.name)
    for name,target in [("specimens","Specimens"),("module-specimens","ModuleSpecimens")]:
        need(files(build/name),f"missing {name}")
        shutil.copytree(build/name,stage/target)
    need(len(list((stage/"ModuleSpecimens"/"Presets").glob("*.vstpreset")))==8,"eight standard workshop presets")
    need(len(list((stage/"ModuleSpecimens"/"WorkshopRaw").glob("*.wav")))==8,"eight actual raw stereo module renders")
    for edition in ("WorkshopSession","WorkshopSessionRefined"):
        shutil.copytree(build/edition,stage/edition)
        workshop_session.verify(stage/edition)
        need({p.stem for p in (stage/edition/"Stems").glob("*.wav")}=={"polyphoneme","semantic-voices"},"exact two supported actual composition stems: "+edition)
    (stage/"Documentation").mkdir()
    if (build/"Screenshots").is_dir():
        shutil.copytree(build/"Screenshots",stage/"Documentation"/"Screenshots")
    shutil.copy2(SOURCE/"README.md",stage/"Documentation"/"README.md")
    shutil.copy2(SOURCE/"WORKSHOP-004.md",stage/"Documentation"/"WORKSHOP-004.md")
    shutil.copy2(SOURCE/"WORKSHOP-M2.md",stage/"Documentation"/"WORKSHOP-M2.md")
    shutil.copy2(SOURCE/"WORKSHOP-M3.md",stage/"Documentation"/"WORKSHOP-M3.md")
    shutil.copy2(SOURCE/"WORKSHOP-M4.md",stage/"Documentation"/"WORKSHOP-M4.md")
    shutil.copy2(SOURCE/"WORKSHOP-M5.md",stage/"Documentation"/"WORKSHOP-M5.md")
    shutil.copy2(SOURCE/"performance_compare.py",stage/"Documentation"/"performance_compare.py")
    shutil.copy2(SOURCE/"WORKSHOP-RECONCILIATION.md",stage/"Documentation"/"WORKSHOP-RECONCILIATION.md")
    (stage/"Provenance").mkdir()
    shutil.copytree(out,stage/"Provenance"/"BuiltValidation")
    pins=(PREDECESSOR/"SDK-LOCK.txt").read_text()
    receipt={"source_sha":head,"source_tree":tree,"sdk_pins":pins,"sdk_recursive":git(sdk,"submodule","status","--recursive"),"platform":sys.platform,"components":BUNDLES,"editor_scope":"Windows HWND workshop proportional edge/body drag, contextual retime, undo/redo, structured forms, stopped-save and audition/cancel; Linux headless view construction","status":"Draft/HOLD; final extraction receipts external"}
    (stage/"Provenance"/"source.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
    (stage/"manifest.json").write_text(json.dumps(manifest(stage),indent=2),encoding="utf-8")
    package=build/"MHAC-VST-TTS-FOUNDRY-003.zip"
    archive(stage,package)
    final=build/"final extracted package"
    extract(package,final)
    workshop_session.verify(final/"WorkshopSession")
    workshop_session.verify(final/"WorkshopSessionRefined")
    for name in BUNDLES:
        exercise(final/(name+".vst3"),"extracted")
    need(json.loads((final/"manifest.json").read_text())==manifest(final),"extracted payload changed")
    (out/"package-sha256.txt").write_text(f"{sha(package)}  {package.name}\n")
    print("PACKAGE_PASS",sha(package))
if __name__=="__main__":
    main()
