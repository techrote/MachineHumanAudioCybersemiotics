#!/usr/bin/env python3
"""Exact-head packaging gate; no changes to instrument synthesis or state."""
import hashlib
import json
import os
import pathlib
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
import wave
import zipfile
from module_identity import class_roles, verify_factory_receipt

SOURCE = pathlib.Path(__file__).resolve().parent
MANIFEST = "PAYLOAD-MANIFEST.json"
BUNDLES = {
    "MHACLogos": ("logos", 2100, "E3B14C6F32DA44F1A221D9836F4AC587",
                  "8D4750C2B91E4F36A3F7C0125EDE2B9A"),
    "MHACArticulum": ("articulum", 2200, "5F86D4A1C7284A91B8C12F7DE09A6354",
                      "D21A8E9063CF4B109A287E5B4471C2DF"),
}
FROZEN = "d5bd6a130bb07ab5347f1ca54442b9949fb03b33"
WINDOWS = sys.platform == "win32"
PLATFORM = "Windows" if WINDOWS else "Linux"

def require(condition, message):
    if not condition:
        raise ValueError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def digest(path):
    return sha(path.read_bytes())

def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], text=True).strip()

def put_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(data, sort_keys=True, indent=2) + "\n").encode())

def safe_name(name):
    require(name and not name.startswith("/") and "\\" not in name and ":" not in name,
            f"unsafe archive path: {name}")
    parts = name.split("/")
    for part in parts:
        require(part not in ("", ".", "..") and not part.endswith((" ", ".")) and
                not any(ord(c) < 32 or c in '<>"|?*' for c in part) and
                part.split(".")[0].upper() not in
                {"CON", "PRN", "AUX", "NUL", *("COM"+str(i) for i in range(1,10)),
                 *("LPT"+str(i) for i in range(1,10))}, f"unsafe component: {name}")
    return parts

def check_names(names):
    prefixes = {}
    files = set()
    for name in names:
        parts = safe_name(name)
        key = name.casefold()
        require(key not in files, f"duplicate or case-fold collision: {name}")
        files.add(key)
        for i in range(1, len(parts)+1):
            prefix = "/".join(parts[:i])
            previous = prefixes.setdefault(prefix.casefold(), prefix)
            require(previous == prefix, f"case-fold prefix collision: {name}")
    for name in files:
        parts = name.split("/")
        require(all("/".join(parts[:i]) not in files for i in range(1,len(parts))),
                f"file/directory collision: {name}")

def files_at(root):
    require(root.is_dir() and not root.is_symlink(), f"unsafe or missing root: {root}")
    files = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), f"symlink refused: {path}")
        if hasattr(path, "is_junction"):
            require(not path.is_junction(), f"junction refused: {path}")
        if path.is_dir():
            continue
        require(path.is_file(), f"non-regular payload: {path}")
        files[path.relative_to(root).as_posix()] = path
    check_names(files)
    return files

def write_zip(root, target):
    with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, path in files_at(root).items():
            z.write(path, name)

def extract_zip(archive, destination):
    require(not destination.exists(), "extraction destination must be new")
    with zipfile.ZipFile(archive) as z:
        infos = z.infolist()
        check_names([i.filename for i in infos])
        for i in infos:
            mode = stat.S_IFMT(i.external_attr >> 16)
            require(not i.is_dir() and mode in (0, stat.S_IFREG),
                    f"non-regular zip entry: {i.filename}")
        require(z.testzip() is None, "ZIP CRC failure")
        destination.mkdir(parents=True)
        for i in infos:
            path = destination.joinpath(*safe_name(i.filename))
            path.parent.mkdir(parents=True, exist_ok=True)
            with z.open(i) as src, path.open("xb") as dst:
                shutil.copyfileobj(src, dst)
            if not WINDOWS and i.filename == "Utilities/mhac_tts_audition":
                path.chmod(0o755)
    files_at(destination)

def module_path(bundle):
    name = bundle.stem
    return bundle / "Contents" / ("x86_64-win" if WINDOWS else "x86_64-linux") / (
        name + (".vst3" if WINDOWS else ".so"))

def verify_binary(path):
    require(path.is_file() and not path.is_symlink(), f"missing binary: {path}")
    data = path.read_bytes()
    if WINDOWS:
        require(len(data) >= 64 and data[:2] == b"MZ", f"invalid PE: {path}")
        offset = struct.unpack_from("<I", data, 60)[0]
        require(data[offset:offset+6] == b"PE\0\0\x64\x86" and
                data[offset+24:offset+26] == b"\x0b\x02", f"not AMD64 PE32+: {path}")
    else:
        require(data[:6] == b"\x7fELF\x02\x01" and data[18:20] == b"\x3e\x00",
                f"not little-endian ELF64 x86-64: {path}")
    return data

def verify_moduleinfo(bundle, processor, controller):
    path = bundle / "Contents" / "Resources" / "moduleinfo.json"
    require(path.is_file() and not path.is_symlink(), f"missing moduleinfo: {path}")
    return class_roles(path.read_text(encoding="utf-8"), bundle.stem, processor, controller)

def verify_bundle(bundle, expected):
    files_at(bundle)
    name = bundle.stem
    mode, first, processor, controller = BUNDLES[name]
    verify_binary(module_path(bundle))
    verify_moduleinfo(bundle, processor, controller)
    for filename, authentic in expected[name].items():
        path = bundle / "Contents" / "Resources" / filename
        require(path.is_file() and path.read_bytes() == authentic,
                f"missing or altered distribution resource: {path}")

def stage_resources(bundle, expected):
    # Source-level resource correction must be independently demonstrated.
    # Never silently repair a missing build output in the packaging stage.
    files_at(bundle)
    for name, authentic in expected[bundle.stem].items():
        p = bundle / "Contents" / "Resources" / name
        require(p.is_file() and p.read_bytes() == authentic,
                f"build resource absent or altered before packaging: {p}")
        print("BUILT_RESOURCE_PASS", p, sha(authentic))
    verify_bundle(bundle, expected)

def manifest(root):
    return {name: {"bytes": path.stat().st_size, "sha256": digest(path)}
            for name, path in files_at(root).items() if name != MANIFEST}

def verify_payload(root, expected, provenance):
    actual = json.loads((root / MANIFEST).read_text(encoding="utf-8"))
    require(actual == manifest(root), "payload manifest mismatch")
    require(json.loads((root / "Provenance/source.json").read_text(encoding="utf-8"))
            == provenance, "embedded source identity mismatch")
    require((root / "Provenance/source-head.txt").read_text().strip() ==
            provenance["source_sha"], "source-head mismatch")
    for name in BUNDLES:
        verify_bundle(root / (name + ".vst3"), expected)
    verify_binary(root / "Utilities" / ("mhac_tts_audition.exe" if WINDOWS else "mhac_tts_audition"))
    require((root / "Documentation/EDITOR-GUIDE.md").is_file(), "missing guide")
    for directory in ("Specimens", "ModuleSpecimens", "Presets", "Provenance/Validation"):
        require(any((root / directory).rglob("*")), f"empty {directory}")
    for name in BUNDLES:
        for tag in ("built", "extracted"):
            for kind, marker in (("validator", "0 tests failed"), ("host", "VST_TTS_HOST_PASS"),
                                 ("editor", "VST_TTS_EDITOR_PASS"), ("audition", "VST_TTS_AUDITION_PASS")):
                receipt = root / "Provenance/Validation" / f"{tag}-{name}-{kind}.txt"
                require(receipt.is_file() and marker in receipt.read_text(encoding="utf-8"),
                        f"missing or failed validation receipt: {receipt}")
                if kind == "host":
                    verify_factory_receipt(receipt.read_text(encoding="utf-8"), *BUNDLES[name][2:])

def expect_rejection(label, call, reason=None):
    try:
        call()
    except (ValueError, OSError, zipfile.BadZipFile) as exc:
        require(reason is None or reason in str(exc),
                f"negative control failed for wrong reason: {label}: {exc}")
        print("NEGATIVE_CONTROL_PASS", label)
        return
    raise ValueError(f"negative control falsely accepted: {label}")

def controls(root, expected, provenance):
    # Recompute the manifest after deliberately omitting a resource: the
    # per-bundle contract must fail independently of checksum consistency.
    for name in BUNDLES:
        for resource in expected[name]:
            path = root / (name+".vst3") / "Contents/Resources" / resource
            saved = path.read_bytes()
            path.unlink()
            try:
                put_json(root/MANIFEST, manifest(root))
                expect_rejection(f"{name} missing {resource}",
                                 lambda: verify_payload(root, expected, provenance))
            finally:
                path.write_bytes(saved)
                put_json(root/MANIFEST, manifest(root))
    for name in BUNDLES:
        binary = module_path(root/(name+".vst3"))
        saved_binary = binary.read_bytes()
        binary.unlink()
        try:
            put_json(root/MANIFEST, manifest(root))
            expect_rejection(f"{name} missing binary", lambda: verify_payload(root, expected, provenance))
        finally:
            binary.write_bytes(saved_binary)
            put_json(root/MANIFEST, manifest(root))
    # Recompute the manifest so that the semantic gates, not a stale
    # checksum, must refuse each negative witness.
    def changed_payload(path, replacement, label, reason):
        saved = path.read_bytes()
        try:
            if replacement is None:
                path.unlink()
            else:
                path.write_bytes(replacement)
            put_json(root/MANIFEST, manifest(root))
            expect_rejection(label, lambda: verify_payload(root, expected, provenance), reason)
        finally:
            path.write_bytes(saved)
            put_json(root/MANIFEST, manifest(root))
    for name in BUNDLES:
        bundle = root/(name+".vst3")
        metadata = bundle/"Contents/Resources/moduleinfo.json"
        other = next(key for key in BUNDLES if key != name)
        foreign = root/(other+".vst3")/"Contents/Resources/moduleinfo.json"
        changed_payload(metadata, None, f"{name} missing metadata", "missing moduleinfo")
        changed_payload(metadata, b'{"Classes":', f"{name} malformed metadata", "Expecting value")
        changed_payload(metadata, foreign.read_bytes(), f"{name} foreign metadata", "unexpected module name")
        binary = module_path(bundle)
        damaged = bytearray(binary.read_bytes())
        if WINDOWS:
            offset = struct.unpack_from("<I", damaged, 60)[0]
            damaged[offset+4:offset+6] = b"\x4c\x01"
        else:
            damaged[18:20] = b"\x03\x00"
        changed_payload(binary, bytes(damaged), f"{name} wrong architecture",
                        "not AMD64 PE32+" if WINDOWS else "not little-endian ELF64 x86-64")
        receipt = root/"Provenance/Validation"/f"built-{name}-host.txt"
        changed_payload(receipt, None, f"{name} missing host receipt", "missing or failed validation receipt")
        altered = receipt.read_text(encoding="utf-8").replace(BUNDLES[name][2], "0"*32)
        changed_payload(receipt, altered.encode("utf-8"), f"{name} corrupt factory receipt", "factory/reload receipt mismatch")
    path = root / MANIFEST
    saved = path.read_bytes()
    bad = json.loads(saved)
    bad[next(iter(bad))]["sha256"] = "0"*64
    put_json(path, bad)
    try:
        expect_rejection("altered manifest", lambda: verify_payload(root, expected, provenance))
    finally:
        path.write_bytes(saved)
    for label, names in (("case collision", ["A/a","a/b"]), ("traversal", ["../escape"]),
                         ("drive path", ["C:/escape"]), ("file prefix", ["a","a/b"])):
        expect_rejection(label, lambda: check_names(names))
    with tempfile.TemporaryDirectory() as td:
        p = pathlib.Path(td)
        with zipfile.ZipFile(p/"bad.zip","w") as z:
            i = zipfile.ZipInfo("link")
            i.create_system = 3
            i.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(i, "../outside")
        expect_rejection("symlink archive", lambda: extract_zip(p/"bad.zip",p/"out"))
    verify_payload(root, expected, provenance)

def audition_copies(root):
    receipts = []
    for folder in ("Specimens", "ModuleSpecimens"):
        for path in sorted((root/folder).rglob("*.wav")):
            with wave.open(str(path), "rb") as reader:
                require(reader.getsampwidth() == 2 and reader.getcomptype() == "NONE",
                        f"unexpected qualification PCM format: {path}")
                params = reader.getparams()
                raw = reader.readframes(reader.getnframes())
            peak = max((abs(v[0]) for v in struct.iter_unpack("<h",raw)), default=0)
            if peak < 0.95*32768:
                continue
            # Fixed gain only; round toward zero. Original file never opened for writing.
            copy = root/"AuditionCopies"/path.relative_to(root)
            copy.parent.mkdir(parents=True, exist_ok=True)
            with wave.open(str(copy), "wb") as writer:
                writer.setparams(params)
                writer.writeframes(b"".join(struct.pack("<h",int(v[0]/2))
                                             for v in struct.iter_unpack("<h",raw)))
            receipts.append({"original":path.relative_to(root).as_posix(),
                             "original_sha256":digest(path),"copy":copy.relative_to(root).as_posix(),
                             "copy_sha256":digest(copy),"gain":0.5,
                             "original_peak_pcm16":peak,"copy_peak_pcm16":peak//2})
    require(receipts, "expected near-full-scale specimens were not found")
    put_json(root/"AuditionCopies/gain-only.json", receipts)

def main():
    require(sys.platform in ("win32","linux"), "only Windows/Linux distribution")
    build = pathlib.Path(sys.argv[1]).resolve()
    out = build/"validation"
    out.mkdir(exist_ok=True)
    head = git(SOURCE,"rev-parse","HEAD")
    require((build/"source-head.txt").read_text().strip() == head, "checkout receipt mismatch")
    tree = git(SOURCE,"rev-parse","HEAD^{tree}")
    cache = (build/"CMakeCache.txt").read_text(encoding="utf-8")
    sdk_path = re.search(r"^MHAC_VST3_SDK:PATH=(.+)$",cache,re.M)
    require(sdk_path is not None,"SDK path absent from cache")
    sdk = pathlib.Path(sdk_path.group(1).strip())
    subprocess.run([sys.executable,str(SOURCE/"verify_sdk.py"),str(sdk)],check=True)
    lock = (SOURCE/"SDK-LOCK.txt").read_bytes()
    pins = dict(line.split("=",1) for line in lock.decode().splitlines() if "=" in line)
    require(git(sdk,"rev-parse","HEAD")==pins["root"],"SDK root mismatch")
    recursive = git(sdk,"submodule","status","--recursive")
    require(all(line.startswith(" ") for line in subprocess.check_output(
        ["git","-C",str(sdk),"submodule","status","--recursive"],text=True).splitlines()),
        "unqualified recursive SDK status")
    expected = {}
    identity = {}
    for name,(mode,first,processor,controller) in BUNDLES.items():
        expected[name] = {"LICENSE.txt":(sdk/"LICENSE.txt").read_bytes(),
                          "SDK-LOCK.txt":lock,
                          mode+".uidesc":(SOURCE/(mode+".uidesc")).read_bytes()}
        # Confirm these wrapper declarations are unmodified from the qualified checkpoint.
        wrapper = SOURCE/(mode+"_vst3.cpp")
        rel = wrapper.relative_to(pathlib.Path(git(SOURCE,"rev-parse","--show-toplevel"))).as_posix()
        require(not git(SOURCE,"diff",FROZEN,head,"--",rel),f"frozen wrapper changed: {rel}")
        identity[name] = {"processor_cid":processor,"controller_cid":controller,
                          "original_parameter_ids":list(range(first,first+7)),
                          "resources":{k:sha(v) for k,v in expected[name].items()}}
    provenance = {"schema":1,"source_sha":head,"source_tree":tree,"frozen_predecessor":FROZEN,
                  "platform":PLATFORM,"sdk_version":"3.8.0 build 66","sdk_pins":pins,
                  "sdk_recursive_status":recursive,"components":identity,
                  "receipt_scope":"built and first clean extracted replay; final archive replay external",
                  "archive_digest_scope":"external validation/package-sha256.txt; manifest excludes itself"}
    def find_exec(name):
        found = sorted(p for p in build.rglob("*") if p.is_file()
                       and p.name in {name,name+".exe"} and not
                       any("extracted package" in s or s=="distribution-staging" for s in p.parts))
        require(found, f"missing executable: {name}")
        return found[0]
    validator = find_exec("validator")
    probe = find_exec("mhac_tts_sdk_probe")
    editor = find_exec("mhac_tts_editor_probe")
    audition = find_exec("mhac_tts_audition")
    original = sorted(p for p in build.rglob("*.vst3") if p.is_dir() and
                      p.stem in BUNDLES and not any("extracted package" in s or
                      s=="distribution-staging" for s in p.parts))
    require(len(original)==2 and {b.stem for b in original}==set(BUNDLES),
            f"expected two original bundles: {original}")
    def run(args, receipt, marker, cwd=None):
        result = subprocess.run([str(a) for a in args],cwd=cwd,text=True,encoding="utf-8",
                                errors="replace",stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        receipt.write_text(result.stdout,encoding="utf-8")
        require(result.returncode==0 and marker in result.stdout,
                f"{receipt.name} failed: {result.returncode}\n{result.stdout}")
        return result.stdout
    def exercise(bundle, tag, utility):
        mode,first,_,_ = BUNDLES[bundle.stem]
        verify_bundle(bundle,expected)
        run([validator,bundle],out/f"{tag}-{bundle.stem}-validator.txt","0 tests failed")
        args=[probe,bundle,first]
        if tag=="built": args.append(build/"module-specimens")
        host_receipt = run(args,out/f"{tag}-{bundle.stem}-host.txt","VST_TTS_HOST_PASS")
        verify_factory_receipt(host_receipt, *BUNDLES[bundle.stem][2:])
        run([editor,bundle,first],out/f"{tag}-{bundle.stem}-editor.txt","VST_TTS_EDITOR_PASS")
        if tag=="built":
            dst=build/"module-specimens"/f"{mode}-audition-utility.wav"
            dst.parent.mkdir(exist_ok=True)
            run([utility,bundle,mode,"the word grows a mouth",dst,57,3],
                out/f"{tag}-{bundle.stem}-audition.txt","VST_TTS_AUDITION_PASS")
        else:
            # Match guide invocation: relative bundle and executable from a root
            # whose path contains spaces. Output is external to payload.
            root=bundle.parent
            exe=pathlib.Path("Utilities")/utility.name
            exe_arg=(".\\" if WINDOWS else "./")+str(exe)
            dst=out/f"{tag}-{mode}-audition.wav"
            previous = pathlib.Path.cwd()
            try:
                # Windows CreateProcess resolves a relative executable against
                # the parent's cwd, not necessarily subprocess cwd.
                os.chdir(root)
                run([exe_arg,("." + os.sep + bundle.name),mode,"the word grows a mouth",dst,57,3],
                    out/f"{tag}-{bundle.stem}-audition.txt","VST_TTS_AUDITION_PASS",cwd=root)
            finally:
                os.chdir(previous)
    for bundle in original:
        stage_resources(bundle,expected)
        exercise(bundle,"built",audition)
    stage=build/"distribution-staging"
    stage.mkdir()
    for bundle in original:
        shutil.copytree(bundle,stage/bundle.name)
    for source,dest in (("specimens","Specimens"),("module-specimens","ModuleSpecimens"),
                        ("preset-bank","Presets")):
        files_at(build/source)
        shutil.copytree(build/source,stage/dest)
    (stage/"Documentation").mkdir()
    for name in ("EDITOR-GUIDE.md","COMPARATIVE-REPORT.md","DISTRIBUTION-GUIDE.md"):
        shutil.copy2(SOURCE/name,stage/"Documentation"/name)
    (stage/"Utilities").mkdir()
    shutil.copy2(audition,stage/"Utilities"/audition.name)
    (stage/"Provenance").mkdir()
    shutil.copy2(build/"source-head.txt",stage/"Provenance/source-head.txt")
    put_json(stage/"Provenance/source.json",provenance)
    audition_copies(stage)
    # First pass archive and extraction, then embed its receipts. The final
    # archive is separately extracted and exercised without modifying its bytes.
    provisional=build/"provisional-package.zip"
    write_zip(stage,provisional)
    extracted=build/"first extracted package"
    extract_zip(provisional,extracted)
    for name in BUNDLES:
        exercise(extracted/(name+".vst3"),"extracted",extracted/"Utilities"/audition.name)
    receipts=stage/"Provenance/Validation"
    receipts.mkdir()
    for p in sorted(out.glob("*.txt")):
        if p.name.startswith(("built-","extracted-")):
            shutil.copy2(p,receipts/p.name)
    if not WINDOWS:
        for name in BUNDLES:
            binary=module_path(stage/(name+".vst3"))
            result=subprocess.run(["ldd",str(binary)],capture_output=True,text=True)
            require(result.returncode==0 and "not found" not in result.stdout+result.stderr,
                    f"unresolved Linux dependency: {name}")
            (receipts/f"{name}-ldd.txt").write_text(result.stdout,encoding="utf-8")
        result=subprocess.run(["ldd",str(stage/"Utilities"/audition.name)],capture_output=True,text=True)
        require(result.returncode==0 and "not found" not in result.stdout+result.stderr,
                "unresolved audition utility dependency")
        (receipts/"audition-ldd.txt").write_text(result.stdout,encoding="utf-8")
    put_json(stage/MANIFEST,manifest(stage))
    verify_payload(stage,expected,provenance)
    controls(stage,expected,provenance)
    package=build/"MHAC-VST-TTS-FOUNDRY-002.zip"
    write_zip(stage,package)
    final=build/"final extracted package"
    extract_zip(package,final)
    verify_payload(final,expected,provenance)
    for name in BUNDLES:
        exercise(final/(name+".vst3"),"final",final/"Utilities"/audition.name)
    verify_payload(final,expected,provenance)
    (out/"package-sha256.txt").write_text(f"{digest(package)}  {package.name}\n")
    (out/"manifest-sha256.txt").write_text(f"{digest(final/MANIFEST)}  {MANIFEST}\n")
    print("PACKAGE_PASS",package,digest(package))

if __name__=="__main__":
    main()
