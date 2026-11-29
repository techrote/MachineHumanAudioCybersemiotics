#!/usr/bin/env python3
"""Byte-pinned, non-executing partial collection assembly. Never a host PASS."""
import argparse
import hashlib
import io
import json
import pathlib
import re
import stat
import struct
import sys
import unicodedata
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "vst-tts-foundry-001"))
from module_identity import class_roles

LIMIT = 512 * 1024 * 1024
MANIFEST = "COLLECTION-MANIFEST.json"
PLATFORMS = ("windows-x64", "linux-x86_64")
RESERVED = {"CON", "PRN", "AUX", "NUL"} | {
    x + str(i) for x in ("COM", "LPT") for i in range(1, 10)
}

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def unique(pairs):
    result = {}
    for k, v in pairs:
        require(k not in result, "duplicate JSON key: " + k)
        result[k] = v
    return result

def parse(data):
    return json.loads(data, object_pairs_hook=unique)

def encode(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()

def name_check(name):
    require(name and "\\" not in name and unicodedata.normalize("NFC", name) == name,
            "unsafe archive path: " + name)
    for p in name.split("/"):
        require(p not in ("", ".", "..") and not p.endswith((".", " "))
                and not any(ord(c) < 32 or c in ':<>\"|?*' for c in p)
                and p.split(".")[0].upper() not in RESERVED,
                "unsafe path component: " + name)

def check_names(entries):
    # entries is (path, directory flag); implicit parent prefixes are also checked.
    explicit = set()
    prefixes = {}
    files = set()
    for name, is_dir in entries:
        name_check(name)
        k = name.casefold()
        require(k not in explicit, "duplicate path: " + name)
        explicit.add(k)
        if not is_dir:
            files.add(k)
        parts = name.split("/")
        for i in range(1, len(parts)+1):
            prefix = "/".join(parts[:i])
            previous = prefixes.setdefault(prefix.casefold(), prefix)
            require(previous == prefix, "case collision: " + prefix)
    for p in prefixes:
        parts = p.split("/")
        require(all("/".join(parts[:i]) not in files for i in range(1,len(parts))),
                "file/directory collision: " + p)

def unzip(data):
    require(len(data) <= LIMIT, "compressed archive too large")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        infos = z.infolist()
        require(len(infos) <= 10000 and sum(i.file_size for i in infos) <= LIMIT,
                "archive expansion limit")
        require(all(i.orig_filename == i.filename for i in infos), "normalized/truncated ZIP name")
        check_names([(i.orig_filename.rstrip("/") if i.is_dir() else i.orig_filename,
                      i.is_dir()) for i in infos])
        for i in infos:
            mode = stat.S_IFMT(i.external_attr >> 16)
            require(mode in ((0, stat.S_IFDIR) if i.is_dir() else (0, stat.S_IFREG))
                    and not i.flag_bits & 1, "nonregular/encrypted member: " + i.filename)
        # ZipFile.read checks CRC; do not extract untrusted member paths.
        return {i.orig_filename: z.read(i) for i in infos if not i.is_dir()}

def payload_manifest(files, manifest=MANIFEST, sizes=True):
    return {p: ({"bytes":len(data), "sha256":sha(data)} if sizes else sha(data))
            for p, data in files.items() if p != manifest}

def binary_check(data, platform):
    if platform == "windows-x64":
        require(len(data) >= 64 and data[:2] == b"MZ", "invalid PE")
        off = struct.unpack_from("<I", data, 60)[0]
        require(data[off:off+6] == b"PE\0\0\x64\x86"
                and data[off+24:off+26] == b"\x0b\x02", "not AMD64 PE32+")
    else:
        require(data[:6] == b"\x7fELF\x02\x01" and data[18:20] == b"\x3e\x00",
                "not little-endian x86-64 ELF")

def bundle_names(files):
    # Refuse nested/additional .vst3 bundle directories as well as duplicate roots.
    names = set()
    for p in files:
        parts = p.split("/")
        for i, part in enumerate(parts[:-1]):
            if part.lower().endswith(".vst3"):
                require(i == 0, "nested bundle directory: " + p)
                names.add(part)
    return names

def check_bundle(files, b, platform, sdk):
    stem = b["stem"]
    prefix = stem + ".vst3/Contents/"
    arch, suffix = ("x86_64-win", ".vst3") if platform == PLATFORMS[0] else ("x86_64-linux", ".so")
    binary_check(files[prefix + arch + "/" + stem + suffix], platform)
    resources = prefix + "Resources/"
    for name in ("LICENSE.txt", "SDK-LOCK.txt", b["ui"], "moduleinfo.json"):
        require(bool(files[resources + name]), "empty resource: " + name)
    require(files[resources+"SDK-LOCK.txt"].decode().splitlines() == sdk,
            "SDK resource pin mismatch")
    return class_roles(files[resources+"moduleinfo.json"].decode("utf-8"),
                       stem, b["processor"], b["controller"])

def check_catalogues(lock):
    bundles = [b for w in lock["waves"] for b in w["bundles"]]
    ids = [b[k] for b in bundles for k in ("processor", "controller")]
    names = {b["stem"].casefold()+".vst3" for b in bundles}
    require(len(names) == 4 and len(set(ids)) == 8, "collection identity collision")
    for cat in lock["catalogues"]:
        prior = [cid for p in cat["plugins"] for cid in p["classes"].values()]
        require(len(prior) == len(set(prior)), "duplicate catalogue CID")
        require(not set(ids).intersection(prior), "catalogue CID collision")
        require(not names.intersection(p["bundle"].casefold() for p in cat["plugins"]),
                "catalogue bundle collision")

def admit(data, wave, platform, sdk):
    pin = wave["platforms"][platform]
    require(len(data) == pin["bytes"] and sha(data) == pin["outer"], "outer pin mismatch")
    outer = unzip(data)
    candidates = [k for k in outer if k.split("/")[-1] == wave["inner"]]
    require(len(candidates) == 1, "exactly one pinned inner archive required")
    inner_key = candidates[0]
    inner = outer.pop(inner_key)
    require(sha(inner) == pin["inner"], "inner pin mismatch")
    files = unzip(inner)
    m = wave["manifest"]
    declared = parse(files[m])
    require(len(declared) == pin["manifest_count"] and
            declared == payload_manifest(files, m, m == "PAYLOAD-MANIFEST.json"),
            "upstream manifest mismatch")
    source = parse(files["Provenance/source.json"])
    require(source["source_sha"] == wave["source"] and source["source_tree"] == wave["tree"],
            "upstream source mismatch")
    expected_platform = (("Windows" if platform == PLATFORMS[0] else "Linux")
                         if wave["key"] == "first-wave" else
                         ("win32" if platform == PLATFORMS[0] else "linux"))
    require(source["platform"] == expected_platform, "upstream platform mismatch")
    sdk_pins = source["sdk_pins"]
    if isinstance(sdk_pins, str):
        require(sdk_pins.splitlines() == sdk, "source SDK lock mismatch")
    else:
        require(sdk_pins == dict(x.split("=", 1) for x in sdk if "=" in x),
                "source SDK pin mismatch")
    require(bundle_names(files) == {b["stem"]+".vst3" for b in wave["bundles"]},
            "wrong bundle inventory")
    identities = [check_bundle(files, b, platform, sdk) for b in wave["bundles"]]
    return files, outer, {"wave":wave["key"], "source":wave["source"], "tree":wave["tree"],
                          "run":wave["run"], "artifact":pin["id"], "job":pin["job"],
                          "outer_sha256":sha(data), "inner_sha256":sha(inner),
                          "manifest_sha256":sha(files[m]), "identities":identities}

def write_zip(files, path):
    check_names([(p,False) for p in files])
    with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p, data in sorted(files.items()):
            i = zipfile.ZipInfo(p, (1980,1,1,0,0,0))
            i.create_system = 3
            mode = 0o755 if p.endswith(("/mhac_tts_audition","/mhac_collection_render")) else 0o644
            i.external_attr = (stat.S_IFREG | mode) << 16
            z.writestr(i, data, compress_type=zipfile.ZIP_DEFLATED)

def verify_collection(data, lock, platform):
    files = unzip(data)
    require(parse(files[MANIFEST]) == payload_manifest(files), "collection manifest mismatch")
    require(parse(files["Admission/input-lock.json"]) == lock, "collection lock mismatch")
    require(parse(files["Admission/status.json"])["platform"] == platform, "platform mismatch")
    check_catalogues(lock)
    expected = {b["stem"]+".vst3" for w in lock["waves"] for b in w["bundles"]}
    require(bundle_names(files) == expected, "collection bundle inventory mismatch")
    for w in lock["waves"]:
        for b in w["bundles"]:
            check_bundle(files,b,platform,lock["sdk_lock"])
    return files

def assemble(lock, platform, inputs, output):
    check_catalogues(lock)
    result = {}
    receipts = []
    for w, path in zip(lock["waves"], inputs, strict=True):
        files, outer, receipt = admit(path.read_bytes(),w,platform,lock["sdk_lock"])
        receipts.append(receipt)
        # Exactly one installable copy of each bundle. Preserve every other
        # source package byte and outer receipt in disjoint namespaces.
        for p,data in files.items():
            target = p if p.split("/")[0].endswith(".vst3") else "Upstream/"+w["key"]+"/"+p
            require(target not in result, "assembly collision: "+target)
            result[target] = data
        for p,data in outer.items():
            target = "Evidence/"+w["key"]+"/"+p
            require(target not in result, "receipt collision")
            result[target] = data
    stem_prefix = "Upstream/second-wave/WorkshopSession/Stems/"
    stems = {p[len(stem_prefix):] for p in result if p.startswith(stem_prefix) and p.endswith(".wav")}
    require(stems == {"polyphoneme.wav","semantic-voices.wav"}, "unexpected frozen M3 stem inventory")
    require("Upstream/second-wave/WorkshopSession/folded-light.mid" in result, "missing M3 MIDI")
    result["README.md"] = (ROOT/"OWNER-GUIDE.md").read_bytes()
    result["Admission/input-lock.json"] = encode(lock)
    result["Admission/inputs.json"] = encode(receipts)
    result["Admission/status.json"] = encode({
        "platform":platform,"disposition":"Draft/HOLD; PARTIAL",
        "assembly":"byte-pinned upstream inputs and four intact bundles",
        "actual_collection_module_replay":"NOT_RUN",
        "first_wave_session_stems":"MISSING",
        "second_wave_session_stems":"preserved frozen M3 upstream evidence; not rerendered",
        "four_engine_mix":"MISSING","independent_hosts":"PENDING",
        "owner_listening":"PENDING","catalogue_promotion":"NOT_AUTHORIZED"})
    result[MANIFEST] = encode(payload_manifest(result))
    output.parent.mkdir(parents=True, exist_ok=True)
    write_zip(result,output)
    try:
        extracted = verify_collection(output.read_bytes(),lock,platform)
        require(extracted == result,"archive replay mismatch")
    except Exception:
        output.unlink()
        raise
    receipt = {"status":"ASSEMBLY_ONLY_PASS","platform":platform,
               "sha256":sha(output.read_bytes()),"manifest_sha256":sha(result[MANIFEST]),
               "members":len(result),"inputs":receipts}
    output.with_suffix(".receipt.json").write_bytes(encode(receipt))
    return receipt

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--platform", required=True, choices=PLATFORMS)
    p.add_argument("--first-wave", type=pathlib.Path)
    p.add_argument("--second-wave", type=pathlib.Path)
    p.add_argument("--output", type=pathlib.Path)
    p.add_argument("--verify", type=pathlib.Path)
    args = p.parse_args()
    lock = parse((ROOT/"INPUT-LOCK.json").read_bytes())
    if args.verify:
        require(not any((args.first_wave,args.second_wave,args.output)), "ambiguous mode")
        verify_collection(args.verify.read_bytes(),lock,args.platform)
        print("COLLECTION_BYTES_PASS",sha(args.verify.read_bytes()))
    else:
        require(all((args.first_wave,args.second_wave,args.output)), "missing input/output")
        print(json.dumps(assemble(lock,args.platform,[args.first_wave,args.second_wave],args.output),
                         indent=2))
if __name__ == "__main__":
    main()
