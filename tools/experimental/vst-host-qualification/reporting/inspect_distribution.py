#!/usr/bin/env python3
"""Inspect two pinned Foundry-003 distributions as data; never load a plugin."""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import struct
import subprocess
import sys
import time
import uuid
import zipfile

import inspect_artifacts as evidence
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "orchestration"))
from common import load_sdk_json

require = evidence.require
MAX_OUTER = 96 * 1024 * 1024
MAX_INNER = 80 * 1024 * 1024
MAX_MEMBER = 128 * 1024 * 1024
MAX_EXPANDED = 512 * 1024 * 1024
INNER_NAME = "MHAC-VST-TTS-FOUNDRY-003.zip"

def safe_name(name, directory=False):
    value = evidence.safe_name(name, directory)
    require(not any(c in '<>"|?*' for c in value), "Windows-invalid ZIP path")
    return value

def inventory(archive, *, max_entries=1024):
    infos = archive.infolist()
    require(0 < len(infos) <= max_entries, "ZIP entry-count bound")
    seen, files, total = {}, {}, 0
    for item in infos:
        evidence.check_time()
        name = safe_name(item.filename, item.is_dir())
        key = name.casefold()
        require(key not in seen, "duplicate/case-aliased ZIP member")
        mode = stat.S_IFMT(item.external_attr >> 16)
        require(mode in {0, stat.S_IFREG, stat.S_IFDIR}, "ZIP link/special file")
        require((mode != stat.S_IFDIR or item.is_dir()) and
                (mode != stat.S_IFREG or not item.is_dir()), "ZIP name/type disagreement")
        require(not item.flag_bits & 1 and item.compress_type in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED},
                "encrypted/unsupported ZIP member")
        require(0 <= item.file_size <= MAX_MEMBER, "ZIP member-size bound")
        total += item.file_size
        require(total <= MAX_EXPANDED and item.file_size <= max(1, item.compress_size)*1000,
                "ZIP expansion bound")
        seen[key] = "directory" if item.is_dir() else "file"
        if item.is_dir():
            require(item.file_size == 0 and item.CRC == 0, "directory payload/CRC differs from empty bytes")
            continue
        digest, count = hashlib.sha256(), 0
        with archive.open(item) as stream:
            while True:
                evidence.check_time()
                chunk = stream.read(min(1024*1024, item.file_size+1-count))
                if not chunk:
                    break
                count += len(chunk)
                require(count <= item.file_size, "ZIP member exceeds declared size")
                digest.update(chunk)
        require(count == item.file_size, "ZIP member truncated")
        files[item.filename] = {"byte_size": count, "sha256": digest.hexdigest()}
    for name in seen:
        for parent in PurePosixPath(name).parents:
            require(seen.get(parent.as_posix()) != "file", "ZIP file/directory prefix collision")
    return files

def member(archive, name, limit=MAX_MEMBER):
    info = archive.getinfo(name)
    require(not info.is_dir() and 0 <= info.file_size <= limit, "named member exceeds read bound")
    with archive.open(info) as stream:
        data = stream.read(info.file_size+1)
    require(len(data) == info.file_size, "named member size mismatch")
    return data

def compare_manifest(index, manifest, expected_count):
    require(isinstance(manifest, dict) and len(manifest) == expected_count, "manifest file count differs")
    for path, digest in manifest.items():
        safe_name(path)
        require(isinstance(digest, str) and re.fullmatch("[0-9a-f]{64}", digest), "malformed manifest digest")
    actual = {path: item["sha256"] for path, item in index.items() if path != "manifest.json"}
    require(manifest == actual, "complete package manifest differs from actual payload")

def bounded_string(data, offset, *, limit=1024):
    require(type(offset) is int and 0 <= offset < len(data), "string offset outside binary")
    end = data.find(b"\0", offset, min(len(data), offset+limit))
    require(end >= offset, "unterminated binary string")
    return data[offset:end].decode("ascii")

def elf_identity(data):
    require(len(data) >= 64 and data[:6] == b"\x7fELF\x02\x01", "expected little-endian ELF64")
    h = struct.unpack_from("<16sHHIQQQIHHHHHH", data)
    require(h[1] == 3 and h[2] == 62 and h[3] == 1 and h[8] == 64, "expected x86-64 ELF shared object")
    phoff, phsize, phcount = h[5], h[9], h[10]
    require(0 < phcount <= 256 and 56 <= phsize <= 256 and phoff+phsize*phcount <= len(data),
            "ELF program-header bounds")
    loads, dynamic = [], []
    for i in range(phcount):
        p = struct.unpack_from("<IIQQQQQQ", data, phoff+i*phsize)
        require(p[2]+p[5] <= len(data), "ELF segment outside file")
        if p[0] == 1:
            loads.append(p)
        if p[0] == 2:
            dynamic.append(p)
    require(loads and len(dynamic) == 1, "ELF load/dynamic segment inventory")
    dynamic = dynamic[0]
    require(dynamic[5] % 16 == 0 and dynamic[5]//16 <= 8192, "ELF dynamic-table bound")
    tags, ended = {}, False
    for offset in range(dynamic[2], dynamic[2]+dynamic[5], 16):
        tag, value = struct.unpack_from("<qQ", data, offset)
        if tag == 0:
            ended = True
            break
        tags.setdefault(tag, []).append(value)
    require(ended and len(tags.get(5, [])) == len(tags.get(10, [])) == 1, "ELF string table missing/ambiguous")
    address, size = tags[5][0], tags[10][0]
    require(0 < size <= 4*1024*1024, "ELF string-table bound")
    matches = [p[2]+address-p[3] for p in loads if p[3] <= address and address+size <= p[3]+p[5]]
    require(len(matches) == 1, "ELF string table mapping ambiguous")
    strings = data[matches[0]:matches[0]+size]
    require(len(tags.get(1, [])) <= 128 and len(tags.get(15, [])) <= 1 and len(tags.get(29, [])) <= 1,
            "ELF dependency/path count bound")
    needed = [bounded_string(strings, offset) for offset in tags.get(1, [])]
    require(all(re.fullmatch(r"[A-Za-z0-9_+.-]+", name) for name in needed), "ELF dependency is not a plain filename")
    return {"format": "ELF64", "machine": "x86_64", "needed_libraries": needed,
            "rpath": [bounded_string(strings, offset) for offset in tags.get(15, [])],
            "runpath": [bounded_string(strings, offset) for offset in tags.get(29, [])],
            "scope": "Static direct dependencies only; no dynamic loader or plugin code executed"}

def pe_identity(data):
    require(len(data) >= 64 and data[:2] == b"MZ", "expected PE DOS header")
    offset = struct.unpack_from("<I", data, 60)[0]
    require(64 <= offset <= 16*1024*1024 and offset+24 <= len(data) and data[offset:offset+4] == b"PE\0\0",
            "PE header bounds/signature")
    machine, sections = struct.unpack_from("<HH", data, offset+4)
    optional_size, flags = struct.unpack_from("<HH", data, offset+20)
    optional = offset+24
    require(machine == 0x8664 and flags & 0x2000 and 1 <= sections <= 96 and
            128 <= optional_size <= 4096 and optional+optional_size+40*sections <= len(data) and
            struct.unpack_from("<H", data, optional)[0] == 0x20b, "expected AMD64 PE32+ DLL")
    table = []
    for i in range(sections):
        p = struct.unpack_from("<8sIIIIIIHHI", data, optional+optional_size+40*i)
        require(p[4]+p[3] <= len(data), "PE section outside file")
        table.append(p)
    def mapped(rva, size):
        matches = [p[4]+rva-p[2] for p in table if p[2] <= rva and rva+size <= p[2]+p[3]]
        require(len(matches) == 1, "PE RVA outside/ambiguous raw section")
        return matches[0]
    count = struct.unpack_from("<I", data, optional+108)[0]
    require(2 <= count <= 32 and 112+8*count <= optional_size, "PE directory bounds")
    address, size = struct.unpack_from("<II", data, optional+120)
    imports = []
    if address:
        require(20 <= size <= 65536, "PE import-table bound")
        start = mapped(address, size)
        ended = False
        for index in range(min(size//20, 128)):
            entry = struct.unpack_from("<IIIII", data, start+index*20)
            if not any(entry):
                ended = True
                break
            name_offset = mapped(entry[3], 1)
            name = bounded_string(data, name_offset, limit=512)
            require(mapped(entry[3], len(name)+1) == name_offset, "PE import string crosses its mapped section")
            require(re.fullmatch(r"[A-Za-z0-9_.+-]+\.dll", name, re.I), "PE import is not a DLL filename")
            imports.append(name)
        require(ended, "PE import terminator missing")
    delay = struct.unpack_from("<II", data, optional+112+13*8) if count > 13 else (0, 0)
    return {"format": "PE32+", "machine": "AMD64", "dll": True, "imported_libraries": imports,
            "delay_import_table_present": bool(delay[0]),
            "scope": "Static ordinary imports only; delay/transitive resolution and execution are not performed"}

def verify_module(archive, index, plugin, platform, output):
    bundle = plugin["bundle"]
    prefix = bundle+"/"
    payload = {path[len(prefix):]: item["sha256"] for path, item in index.items() if path.startswith(prefix)}
    require(payload, "expected bundle payload absent")
    binary = "Contents/" + ("x86_64-linux/" if platform == "linux-x86_64" else "x86_64-win/") + plugin["stem"] + (".so" if platform == "linux-x86_64" else ".vst3")
    require(binary in payload, "declared platform binary absent")
    binary_bytes = member(archive, prefix+binary)
    architecture = elf_identity(binary_bytes) if platform == "linux-x86_64" else pe_identity(binary_bytes)
    info_member = prefix+"Contents/Resources/moduleinfo.json"
    info_bytes = member(archive, info_member, 256*1024)
    info_path = output/(plugin["stem"]+"-moduleinfo.json")
    info_path.write_bytes(info_bytes)
    info, commas = load_sdk_json(info_path)
    require(isinstance(info, dict) and isinstance(info.get("Classes"), list) and len(info["Classes"]) == 2,
            "moduleinfo class inventory differs")
    classes = info["Classes"]
    require(all(isinstance(item, dict) and isinstance(item.get("CID"), str) for item in classes),
            "moduleinfo class malformed")
    require({item["CID"].upper() for item in classes} == {plugin["class_id"], plugin["controller_id"]},
            "moduleinfo processor/controller identity differs")
    processor = next(item for item in classes if item["CID"].upper() == plugin["class_id"])
    require(processor.get("Name") == plugin["name"] and processor.get("Category") == "Audio Module Class" and
            isinstance(processor.get("Sub Categories"), list) and
            all(isinstance(value, str) for value in processor["Sub Categories"]) and
            "Instrument" in processor["Sub Categories"], "moduleinfo name/category differs")
    ui_member = prefix+"Contents/Resources/"+plugin["ui"]
    ui = member(archive, ui_member, 256*1024)
    require(evidence.git_blob_sha1(ui.replace(b"\r\n", b"\n")) == plugin["ui_source_blob"],
            "UI text differs from exact source after line-ending normalization")
    for resource in ("LICENSE.txt", "SDK-LOCK.txt"):
        require("Contents/Resources/"+resource in payload, "required license/SDK resource missing")
    evidence.preserve_text(platform, info_member, info_bytes)
    return {"bundle_path": bundle, "module_binary": binary, "payload": payload,
            "module_binary_sha256": payload[binary], "architecture": architecture,
            "moduleinfo_sha256": evidence.sha256(info_bytes), "sdk_trailing_commas": commas,
            "packaging_processor_identity": processor, "expected_plugin": {
                "name": plugin["name"], "type": "instrument", "class_id": plugin["class_id"],
                "controller_id": plugin["controller_id"], "parameters": plugin["parameters"]},
            "parameter_identity_scope": "Expected identities reviewed from pinned source; not observed in a loaded instance",
            "loaded_instance_observed": False, "qualification_credit": False}

def inspect_package(item, expected, plugins):
    platform = item["platform"]
    output = evidence.OUT/platform
    output.mkdir(parents=True)
    result = {"platform": platform, "integrity_status": "FAIL", "module_qualification": "BLOCKED",
              "qualification_credit": False, "promotion_authorized": False,
              "candidate_admission": "REVIEW_REQUIRED", "artifact": item}
    job = evidence.api_json("/actions/jobs/"+str(item["job_id"]), platform+"-job.json")
    require(job.get("id") == item["job_id"] and job.get("run_id") == expected["run_id"] and
            job.get("name") == item["job_name"] and job.get("status") == "completed" and
            job.get("conclusion") == "success", "successful producer job identity differs")
    meta = evidence.api_json("/actions/artifacts/"+str(item["id"]), platform+"-artifact.json")
    producer = meta.get("workflow_run", {})
    require(meta.get("id") == item["id"] and meta.get("name") == item["name"] and
            meta.get("size_in_bytes") == item["size_in_bytes"] and
            meta.get("digest") == "sha256:"+item["sha256"] and meta.get("expired") is False and
            producer.get("id") == expected["run_id"] and producer.get("head_sha") == expected["source_sha"] and
            producer.get("repository_id") == expected["repository_id"] and
            producer.get("head_repository_id") == expected["repository_id"], "artifact live identity/digest differs")
    raw = evidence.signed_download("/actions/artifacts/"+str(item["id"])+"/zip", item["size_in_bytes"]+1)
    require(len(raw) == item["size_in_bytes"] and evidence.sha256(raw) == item["sha256"],
            "outer artifact bytes differ")
    with zipfile.ZipFile(io.BytesIO(raw)) as outer:
        outer_index = inventory(outer, max_entries=128)
        require(INNER_NAME in outer_index and "source-head.txt" in outer_index, "outer package/head absent")
        require(member(outer, "source-head.txt", 4096).decode("utf-8-sig").strip() == expected["source_sha"],
                "outer source-head differs")
        for path in outer_index:
            require(path == INNER_NAME or path == "source-head.txt" or
                    (path.startswith("validation/") and path.endswith(".txt")), "unexpected outer artifact payload")
            if path != INNER_NAME:
                evidence.preserve_text(platform, "outer/"+path, member(outer, path, 2*1024*1024))
        inner_bytes = member(outer, INNER_NAME, MAX_INNER)
    require(evidence.sha256(inner_bytes) == item["inner_sha256"], "inner package bytes differ")
    with zipfile.ZipFile(io.BytesIO(inner_bytes)) as archive:
        index = inventory(archive)
        manifest_bytes = member(archive, "manifest.json", 256*1024)
        manifest = evidence.strict_json(manifest_bytes)
        compare_manifest(index, manifest, item["manifest_files"])
        provenance_bytes = member(archive, "Provenance/source.json", 256*1024)
        provenance = evidence.strict_json(provenance_bytes)
        require(isinstance(provenance, dict) and provenance.get("source_sha") == expected["source_sha"] and
                provenance.get("source_tree") == expected["source_tree"] and
                provenance.get("platform") == ("linux" if platform == "linux-x86_64" else "win32"),
                "packaged exact source/tree/platform differs")
        expected_components = {p["stem"]: [int(p["parameters"][0]["id"]), p["ui"], p["class_id"], p["controller_id"]]
                               for p in plugins}
        require(provenance.get("components") == expected_components, "packaged component declarations differ")
        require(isinstance(provenance.get("status"), str) and provenance["status"].startswith("Draft/HOLD"),
                "packaged candidate disposition differs")
        evidence.preserve_text(platform, "manifest.json", manifest_bytes)
        evidence.preserve_text(platform, "Provenance/source.json", provenance_bytes)
        modules = [verify_module(archive, index, plugin, platform, output) for plugin in plugins]
    result.update({"integrity_status": "PASS", "outer_inventory": outer_index,
                   "inner_archive": {"path": INNER_NAME, "sha256": item["inner_sha256"], "byte_size": len(inner_bytes)},
                   "inner_inventory": index, "manifest_files_verified": len(manifest),
                   "source_provenance": provenance, "modules": modules,
                   "artifact_binary_payload_republished": False,
                   "reason": "Exact candidate bytes inspected as data; no host or plugin was executed"})
    evidence.write_json(output/"package-intake.json", result)
    return result

def main():
    evidence.END = time.monotonic()+480
    evidence.PREFIX = "MHAC_DISTRIBUTION_RECORD "
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    require(args.request.stat().st_size <= 32768, "request size bound")
    request = evidence.strict_json(args.request.read_bytes())
    require(request.get("schema_version") == 1 and request.get("repository") == evidence.REPOSITORY and
            request.get("scope") == "data-only-held-candidate-intake", "request scope differs")
    expected, artifacts, plugins = request["expected"], request["artifacts"], request["plugins"]
    require(expected.get("repository_id") == 1404342627 and type(expected.get("run_id")) is int and expected["run_id"] > 0 and
            all(isinstance(expected.get(key), str) and re.fullmatch("[0-9a-f]{40}", expected[key])
                for key in ("source_sha", "source_tree")), "exact producer source missing")
    require(len(artifacts) == 2 and {a["platform"] for a in artifacts} == {"linux-x86_64", "windows-x64"} and
            len({a["id"] for a in artifacts}) == 2, "exact two-platform artifact inventory required")
    for item in artifacts:
        require(type(item.get("id")) is int and item["id"] > 0 and type(item.get("job_id")) is int and
                item["job_id"] > 0 and type(item.get("size_in_bytes")) is int and
                0 < item["size_in_bytes"] <= MAX_OUTER and type(item.get("manifest_files")) is int and
                1 <= item["manifest_files"] <= 1024 and
                all(isinstance(item.get(key), str) and re.fullmatch("[0-9a-f]{64}", item[key])
                    for key in ("sha256", "inner_sha256")), "artifact request bounds invalid")
    require(len(plugins) == 2 and {p["stem"] for p in plugins} == {"MHACPolyphoneme", "MHACSemanticVoices"},
            "intake is scoped to the two reviewed Foundry-003 modules")
    for plugin in plugins:
        require(plugin["bundle"] == plugin["stem"]+".vst3" and re.fullmatch("[0-9a-f]{40}", plugin["ui_source_blob"]) and
                all(re.fullmatch("[0-9A-F]{32}", plugin[key]) for key in ("class_id", "controller_id")),
                "reviewed plugin/source identity invalid")
        safe_name(plugin["ui"])
        require(len(plugin["parameters"]) == 4 and len({p["id"] for p in plugin["parameters"]}) == 4 and
                all(isinstance(p.get("id"), str) and p["id"].isdigit() and isinstance(p.get("name"), str)
                    for p in plugin["parameters"]), "expected parameter inventory malformed")
    sha = os.environ.get("EXPECTED_INSPECTOR_SHA", "")
    require(re.fullmatch("[0-9a-f]{40}", sha), "immutable inspector source missing")
    actual = subprocess.check_output(["git", "-C", str(Path(__file__).resolve().parent), "rev-parse", "HEAD"],
                                     timeout=10).decode().strip()
    require(actual == sha, "inspector source differs from validated checkout")
    evidence.TOKEN = os.environ.get("GH_TOKEN", "")
    require(evidence.TOKEN, "read-only GitHub token missing")
    evidence.OUT = args.output.resolve()
    evidence.OUT.mkdir(parents=True, exist_ok=False)
    (evidence.OUT/"distribution-inspection-request.json").write_bytes(args.request.read_bytes())
    repo = evidence.api_json("", "repository.json")
    require(repo.get("id") == expected["repository_id"] and repo.get("full_name") == evidence.REPOSITORY,
            "live repository identity differs")
    run = evidence.api_json("/actions/runs/"+str(expected["run_id"]), "producer-run.json")
    require(run.get("id") == expected["run_id"] and run.get("head_sha") == expected["source_sha"] and
            run.get("head_commit", {}).get("tree_id") == expected["source_tree"] and
            run.get("status") == "completed" and run.get("conclusion") == "success" and
            run.get("path") == ".github/workflows/mhac-vst-tts-foundry-003-vst3.yml" and run.get("run_attempt") == 1,
            "live successful producer/source identity differs")
    commit = evidence.api_json("/git/commits/"+expected["source_sha"], "producer-commit.json")
    require(commit.get("sha") == expected["source_sha"] and commit.get("tree", {}).get("sha") == expected["source_tree"],
            "live source commit/tree differs")
    for plugin in plugins:
        ui_source = evidence.content_at("tools/experimental/tts-foundry/vst-tts-foundry-003/"+plugin["ui"],
                                        expected["source_sha"], plugin["stem"]+"-source.uidesc")
        require(evidence.git_blob_sha1(ui_source) == plugin["ui_source_blob"],
                "reviewed UI blob is not at the exact source path")
    results = []
    for item in artifacts:
        try:
            result = inspect_package(item, expected, plugins)
        except Exception as error:
            result = {"platform": item["platform"], "integrity_status": "FAIL", "error_type": type(error).__name__,
                      "reason": str(error), "module_qualification": "BLOCKED", "qualification_credit": False,
                      "candidate_admission": "REVIEW_REQUIRED", "promotion_authorized": False}
            evidence.write_json(evidence.OUT/item["platform"]/"package-intake.json", result)
        results.append(result)
        evidence.record({"type": "distribution_finding", "finding": result})
    summary = {"schema_version": 1, "inspector_sha": sha, "source": expected,
               "integrity_status": "PASS" if all(r["integrity_status"] == "PASS" for r in results) else "FAIL",
               "scope": "Static authenticated package inspection; no binary is executed or republished",
               "candidate_admission": "REVIEW_REQUIRED", "module_qualification": "BLOCKED",
               "qualification_credit": False, "promotion_authorized": False, "packages": results}
    evidence.write_json(evidence.OUT/"distribution-inspection.json", summary)
    evidence.record({"type": "distribution_summary", "summary": summary})
    return 0 if summary["integrity_status"] == "PASS" else 1

if __name__ == "__main__":
    marker = uuid.uuid4().hex
    print("::stop-commands::"+marker, flush=True)
    status = 1
    try:
        status = main()
    except Exception as error:
        evidence.record({"type": "distribution_failure", "error_type": type(error).__name__, "reason": str(error),
                         "qualification_credit": False, "promotion_authorized": False})
    finally:
        if evidence.OUT is not None and evidence.OUT.is_dir():
            (evidence.OUT/"emitted-records.jsonl").write_bytes(("\n".join(evidence.RECORDS)+"\n").encode("utf-8"))
        print("::"+marker+"::", flush=True)
    raise SystemExit(status)
