#!/usr/bin/env python3
"""Authenticate corrected #838 TTS distributions as data, without executing modules."""
from __future__ import annotations
import argparse
import io
import os
from pathlib import Path
import re
import subprocess
import time
import uuid
import zipfile

import inspect_distribution as package
import inspect_artifacts as evidence

require = evidence.require
SOURCE_ROOT = "tools/experimental/tts-foundry/vst-tts-foundry-001/"
SOURCE_SHA = "672c3384f9c0162eb4fb83f7ec4685e7aee2ab23"
SOURCE_TREE = "5371c70eed80e2a6d1813942f6a928597cefb132"
RUN_ID = 46302923248
WORKFLOW = ".github/workflows/mhac-vst-tts-foundry-001.yml"
INNER_NAME = "MHAC-VST-TTS-FOUNDRY-002.zip"
MANIFEST = "PAYLOAD-MANIFEST.json"
MAX_OUTER = 16 * 1024 * 1024
MAX_INNER = 12 * 1024 * 1024
MAX_EXPANDED = 128 * 1024 * 1024
FIXED_JOBS = {141471689660: "sanitizer", 141471689683: "native (ubuntu-latest)",
              141471689701: "vst3 (ubuntu-latest)", 141471689732: "native (windows-2022)",
              141471689733: "vst3 (windows-2022)"}
FIXED_ARTIFACTS = {"linux-x86_64": (15326706757, 141471689701, 76),
                   "windows-x64": (15326294815, 141471689733, 77)}
FIXED_PLUGINS = {
    "MHACLogos": ("MHAC LOGOS", "E3B14C6F32DA44F1A221D9836F4AC587",
                  "8D4750C2B91E4F36A3F7C0125EDE2B9A", "logos.uidesc", 2100,
                  ("Pitch (-24..24 st)", "Speech rate", "Whisper", "Formant shift",
                   "Articulation", "Phrase program", "Gain")),
    "MHACArticulum": ("MHAC ARTICULUM", "5F86D4A1C7284A91B8C12F7DE09A6354",
                      "D21A8E9063CF4B109A287E5B4471C2DF", "articulum.uidesc", 2200,
                      ("Tongue front/back", "Tongue height", "Lip round", "Aspiration",
                       "Nasal coupling", "Pitch (-24..24 st)", "Gain")),
}
FIXED_SOURCE_FILES = {
    "SDK-LOCK.txt": "a1e97db6bb4375ca3534c11af27cda6f972fc7a6",
    "tts_sdk_probe.cpp": "fdfca75d2c683f9befa5ef4423f3715df39a24ea",
    "validate_bundles.py": "72da4eec136ee37e515a6330677e6d6cdb516d4d",
    "module_identity.py": "3fb08b39db0faafaf789053e5d579ec88e47c857",
    "logos_vst3.cpp": "79020a26477712ea84f36da080e5920cec05894f",
    "articulum_vst3.cpp": "e3163756e5b42360d5246b1a6a848ed174995d84",
    "logos.uidesc": "9600185d9fa6f2cad7d09ad24a91674087cb184c",
    "articulum.uidesc": "ca5f835a4e74bf3eb8817dac69b35609f70226ac",
}

def validate_request(request):
    require(isinstance(request, dict) and type(request.get("schema_version")) is int and
            request["schema_version"] == 1 and request.get("repository") == evidence.REPOSITORY and
            request.get("scope") == "data-only-qualified-distribution-candidate-intake",
            "request schema/scope differs")
    expected = request.get("expected", {})
    require(expected.get("repository_id") == 1404342627 and type(expected.get("run_id")) is int and
            expected["run_id"] == RUN_ID and type(expected.get("run_attempt")) is int and
            expected["run_attempt"] == 1 and expected.get("source_sha") == SOURCE_SHA and
            expected.get("source_tree") == SOURCE_TREE and expected.get("workflow_path") == WORKFLOW,
            "request differs from the exact reviewed #838 producer")
    jobs = expected.get("jobs")
    require(isinstance(jobs, list) and len(jobs) == len(FIXED_JOBS) and
            all(isinstance(j, dict) and type(j.get("id")) is int for j in jobs) and
            {j["id"]: j.get("name") for j in jobs} == FIXED_JOBS, "exact producer job inventory differs")
    artifacts = request.get("artifacts")
    require(isinstance(artifacts, list) and len(artifacts) == 2 and
            {a.get("platform") for a in artifacts} == set(FIXED_ARTIFACTS),
            "exact two-platform artifact inventory required")
    for item in artifacts:
        platform = item["platform"]
        aid, jid, count = FIXED_ARTIFACTS[platform]
        require(all(type(item.get(k)) is int for k in
                    ("id", "job_id", "size_in_bytes", "inner_size_in_bytes", "manifest_files")) and
                item["id"] == aid and item["job_id"] == jid and item["manifest_files"] == count and
                item.get("job_name") == FIXED_JOBS[jid] and item.get("name") ==
                "MHAC-VST-TTS-PACKAGE-CLOSURE-001-"+("Linux" if platform == "linux-x86_64" else "Windows") and
                0 < item["size_in_bytes"] <= MAX_OUTER and 0 < item["inner_size_in_bytes"] <= MAX_INNER and
                all(isinstance(item.get(k), str) and re.fullmatch("[0-9a-f]{64}", item[k])
                    for k in ("sha256", "inner_sha256", "manifest_sha256")), "artifact identity/bounds invalid")
    plugins = request.get("plugins")
    require(isinstance(plugins, list) and len(plugins) == 2 and
            {p.get("stem") for p in plugins} == set(FIXED_PLUGINS), "reviewed plugin inventory differs")
    for plugin in plugins:
        name, cid, controller, ui, first, names = FIXED_PLUGINS[plugin["stem"]]
        require(plugin.get("bundle") == plugin["stem"]+".vst3" and plugin.get("name") == name and
                plugin.get("class_id") == cid and plugin.get("controller_id") == controller and
                plugin.get("ui") == ui and plugin.get("ui_source_blob") == FIXED_SOURCE_FILES[ui] and
                plugin.get("parameters") == [{"id": str(first+i), "name": value} for i, value in enumerate(names)],
                "reviewed CID/name/seven-parameter identity differs")
    require(request.get("source_files") == FIXED_SOURCE_FILES and
            request.get("frozen_predecessor") == "d5bd6a130bb07ab5347f1ca54442b9949fb03b33",
            "exact reviewed source files/frozen predecessor differ")
    pins = request.get("sdk_pins")
    require(isinstance(pins, dict) and set(pins) ==
            {"root", "base", "cmake", "doc", "pluginterfaces", "public.sdk", "tutorials", "vstgui4"} and
            all(isinstance(value, str) and re.fullmatch("[0-9a-f]{40}", value) for value in pins.values()),
            "SDK pin inventory malformed")
    return request

def bounded_inventory(archive):
    infos = archive.infolist()
    require(0 < len(infos) <= 256 and sum(i.file_size for i in infos) <= MAX_EXPANDED,
            "TTS package entry/expanded-size bound")
    return package.inventory(archive, max_entries=256)

def compare_payload_manifest(index, manifest, count):
    require(isinstance(manifest, dict) and len(manifest) == count, "manifest file count differs")
    for path, item in manifest.items():
        package.safe_name(path)
        require(isinstance(item, dict) and set(item) == {"bytes", "sha256"} and
                type(item["bytes"]) is int and 0 <= item["bytes"] <= package.MAX_MEMBER and
                isinstance(item["sha256"], str) and re.fullmatch("[0-9a-f]{64}", item["sha256"]),
                "malformed payload manifest entry")
    actual = {path: {"bytes": item["byte_size"], "sha256": item["sha256"]}
              for path, item in index.items() if path != MANIFEST}
    require(manifest == actual, "complete manifest bytes/hash/membership differ from actual payload")

def factory_receipt(raw, plugin):
    text = raw.decode("utf-8")
    require(len(raw) <= 256*1024 and "VST_TTS_HOST_FAIL" not in text, "failed/oversized host receipt")
    events = [line for line in text.splitlines()
              if line.startswith(("FACTORY_CIDS", "VST_TTS_HOST_PASS"))]
    require(len(events) == 4, "factory/reload receipt event count differs")
    expected = "FACTORY_CIDS "+plugin["class_id"]+" "+plugin["controller_id"]
    observations = []
    for i in range(2):
        require(events[i*2] == expected, "actual factory processor/controller CIDs differ")
        match = re.fullmatch(r"VST_TTS_HOST_PASS name="+re.escape(plugin["name"])+
                             r" reload_pass=([12]) configs=4 tail=([0-9]{1,10}) latency=([0-9]{1,10})",
                             events[i*2+1])
        require(match is not None and int(match.group(1)) == i+1 and
                int(match.group(2)) <= 0xffffffff and int(match.group(3)) <= 0x7fffffff,
                "actual successful reload order/name/configuration differs")
        observations.append({"reload_pass": i+1, "tail_samples": int(match.group(2)),
                             "latency_samples": int(match.group(3)), "configurations": 4})
    return {"processor_cid": plugin["class_id"], "controller_cid": plugin["controller_id"],
            "reloads": observations, "parameter_ids_asserted_by_pinned_probe":
            [int(p["id"]) for p in plugin["parameters"]],
            "parameter_name_observation": "Not printed by producer probe; names are reviewed source expectations",
            "probe_source_blob": FIXED_SOURCE_FILES["tts_sdk_probe.cpp"], "receipt_sha256": evidence.sha256(raw)}

def outer_duplicate_target(path):
    for outer, inner in (("module-specimens/", "ModuleSpecimens/"), ("preset-bank/", "Presets/")):
        if path.startswith(outer):
            return inner+path[len(outer):]
    if path == "specimens/comparative-corpus.tsv":
        return "Specimens/comparative-corpus.tsv"
    return None

def verify_provenance(provenance, request, item, index):
    require(isinstance(provenance, dict) and type(provenance.get("schema")) is int and
            provenance["schema"] == 1 and provenance.get("source_sha") == SOURCE_SHA and
            provenance.get("source_tree") == SOURCE_TREE and
            provenance.get("platform") == ("Linux" if item["platform"] == "linux-x86_64" else "Windows") and
            provenance.get("frozen_predecessor") == request["frozen_predecessor"] and
            provenance.get("sdk_version") == "3.8.0 build 66" and
            provenance.get("sdk_pins") == request["sdk_pins"], "packaged exact source/SDK/platform differs")
    verify_recursive_sdk(provenance.get("sdk_recursive_status"), request["sdk_pins"])
    components = provenance.get("components")
    require(isinstance(components, dict) and set(components) == set(FIXED_PLUGINS),
            "packaged component set differs")
    for plugin in request["plugins"]:
        component = components[plugin["stem"]]
        require(isinstance(component, dict) and set(component) ==
                {"processor_cid", "controller_cid", "original_parameter_ids", "resources"} and
                component["processor_cid"] == plugin["class_id"] and
                component["controller_cid"] == plugin["controller_id"] and
                component["original_parameter_ids"] == [int(p["id"]) for p in plugin["parameters"]] and
                all(type(value) is int for value in component["original_parameter_ids"]),
                "packaged component class/parameter identity differs")
        resources = component["resources"]
        require(isinstance(resources, dict) and set(resources) == {"LICENSE.txt", "SDK-LOCK.txt", plugin["ui"]},
                "packaged authentic resource set differs")
        for name, digest in resources.items():
            path = plugin["bundle"]+"/Contents/Resources/"+name
            require(path in index and digest == index[path]["sha256"], "authentic resource bytes differ")

def verify_metadata_roles(info, plugin):
    require(isinstance(info, dict) and info.get("Name") == plugin["stem"] and
            isinstance(info.get("Classes"), list) and len(info["Classes"]) == 2,
            "moduleinfo top-level name/class population differs")
    roles = {}
    for entry in info["Classes"]:
        require(isinstance(entry, dict) and isinstance(entry.get("CID"), str) and
                entry.get("Category") in {"Audio Module Class", "Component Controller Class"} and
                entry["Category"] not in roles, "duplicate/unknown moduleinfo class role")
        roles[entry["Category"]] = entry["CID"].upper()
    require(roles == {"Audio Module Class": plugin["class_id"],
                      "Component Controller Class": plugin["controller_id"]},
            "moduleinfo processor/controller roles differ")

def verify_recursive_sdk(value, pins):
    require(isinstance(value, str) and len(value) <= 4096, "recursive SDK status malformed")
    observed = {}
    for line in value.splitlines():
        match = re.fullmatch(r" ?([0-9a-f]{40}) ([A-Za-z0-9_.-]+)(?: \([^()\r\n]+\))?", line)
        require(match is not None and match.group(2) not in observed,
                "dirty/malformed/duplicate recursive SDK status")
        observed[match.group(2)] = match.group(1)
    require(observed == {k: v for k, v in pins.items() if k != "root"},
            "recursive SDK checkout differs from exact source lock")

def inspect_package(item, request):
    expected, platform = request["expected"], item["platform"]
    output = evidence.OUT/platform
    output.mkdir(parents=True)
    job = evidence.api_json("/actions/jobs/"+str(item["job_id"]), platform+"-job.json")
    require(job.get("id") == item["job_id"] and job.get("run_id") == RUN_ID and
            job.get("name") == item["job_name"] and job.get("status") == "completed" and
            job.get("conclusion") == "success", "successful producer job differs")
    meta = evidence.api_json("/actions/artifacts/"+str(item["id"]), platform+"-artifact.json")
    producer = meta.get("workflow_run", {})
    require(meta.get("id") == item["id"] and meta.get("name") == item["name"] and
            meta.get("size_in_bytes") == item["size_in_bytes"] and meta.get("expired") is False and
            meta.get("digest") == "sha256:"+item["sha256"] and producer.get("id") == RUN_ID and
            producer.get("head_sha") == SOURCE_SHA and producer.get("repository_id") == 1404342627 and
            producer.get("head_repository_id") == 1404342627, "live artifact identity/digest differs")
    raw = evidence.signed_download("/actions/artifacts/"+str(item["id"])+"/zip", item["size_in_bytes"]+1)
    require(len(raw) == item["size_in_bytes"] and evidence.sha256(raw) == item["sha256"],
            "actual downloaded outer bytes differ")
    with zipfile.ZipFile(io.BytesIO(raw)) as outer:
        outer_index = bounded_inventory(outer)
        require(INNER_NAME in outer_index and "source-head.txt" in outer_index, "outer package/head absent")
        require(package.member(outer, "source-head.txt", 4096).decode("utf-8-sig").strip() == SOURCE_SHA,
                "outer exact source-head differs")
        for path in outer_index:
            require(path in {INNER_NAME, "source-head.txt"} or
                    (path.startswith("validation/") and path.endswith(".txt")) or
                    (outer_duplicate_target(path) is not None and
                     (not path.startswith("preset-bank/") or path.endswith(".vstpreset"))),
                    "unexpected outer payload")
            if path == "source-head.txt" or path.startswith("validation/"):
                evidence.preserve_text(platform, "outer/"+path, package.member(outer, path, 256*1024))
        for filename, digest in (("package-sha256.txt", item["inner_sha256"]),
                                  ("manifest-sha256.txt", item["manifest_sha256"])):
            expected_name = INNER_NAME if filename == "package-sha256.txt" else MANIFEST
            observed = package.member(outer, "validation/"+filename, 4096).decode("ascii").strip()
            require(observed == digest+"  "+expected_name, "external digest anchor differs")
        inner_bytes = package.member(outer, INNER_NAME, MAX_INNER)
        require(len(inner_bytes) == item["inner_size_in_bytes"] and
                evidence.sha256(inner_bytes) == item["inner_sha256"], "actual inner bytes differ")
        with zipfile.ZipFile(io.BytesIO(inner_bytes)) as archive:
            index = bounded_inventory(archive)
            manifest_bytes = package.member(archive, MANIFEST, 256*1024)
            require(evidence.sha256(manifest_bytes) == item["manifest_sha256"],
                    "actual manifest digest differs from external anchor")
            manifest = evidence.strict_json(manifest_bytes)
            compare_payload_manifest(index, manifest, item["manifest_files"])
            provenance_bytes = package.member(archive, "Provenance/source.json", 256*1024)
            provenance = evidence.strict_json(provenance_bytes)
            verify_provenance(provenance, request, item, index)
            require(package.member(archive, "Provenance/source-head.txt", 4096).decode("utf-8-sig").strip() ==
                    SOURCE_SHA, "embedded source-head differs")
            duplicates = []
            for path, info in outer_index.items():
                target = outer_duplicate_target(path)
                if target is not None:
                    require(index.get(target) == info, "outer specimen/preset differs from inner payload")
                    duplicates.append({"outer": path, "inner": target, **info})
            require(any(p["outer"].startswith("module-specimens/") for p in duplicates) and
                    sum(p["outer"].startswith("preset-bank/") for p in duplicates) == 8 and
                    any(p["outer"] == "specimens/comparative-corpus.tsv" for p in duplicates),
                    "expected duplicate specimen/eight-preset inventory differs")
            evidence.preserve_text(platform, MANIFEST, manifest_bytes)
            evidence.preserve_text(platform, "Provenance/source.json", provenance_bytes)
            modules = []
            for plugin in request["plugins"]:
                module = package.verify_module(archive, index, plugin, platform, output)
                info, _ = package.load_sdk_json(output/(plugin["stem"]+"-moduleinfo.json"))
                verify_metadata_roles(info, plugin)
                source_lock = package.member(archive, plugin["bundle"]+"/Contents/Resources/SDK-LOCK.txt", 4096)
                require(evidence.git_blob_sha1(source_lock.replace(b"\r\n", b"\n")) ==
                        FIXED_SOURCE_FILES["SDK-LOCK.txt"], "packaged SDK lock differs from reviewed source")
                receipts = []
                for tag in ("built", "extracted", "final"):
                    name = tag+"-"+plugin["stem"]+"-host.txt"
                    receipt = package.member(outer, "validation/"+name, 256*1024)
                    if tag != "final":
                        inner_name = "Provenance/Validation/"+name
                        require(package.member(archive, inner_name, 256*1024) == receipt,
                                "embedded producer receipt differs from outer receipt")
                    receipts.append({"stage": tag, "outer_member": "validation/"+name,
                                     **factory_receipt(receipt, plugin)})
                module["producer_factory_receipts"] = receipts
                module["parameter_identity_scope"] = (
                    "Seven IDs were asserted by the exact pinned producer probe in built/first/final extracted "
                    "modules and both reloads. Names are source-reviewed expectations. This intake loads no instance.")
                modules.append(module)
    result = {"schema_version": 1, "platform": platform, "integrity_status": "PASS", "artifact": item,
              "outer_inventory": outer_index, "inner_inventory": index,
              "inner_archive": {"path": INNER_NAME, "sha256": item["inner_sha256"],
                                "byte_size": len(inner_bytes)},
              "manifest_files_verified": len(manifest), "source_provenance": provenance,
              "duplicate_outer_payloads_verified": duplicates, "modules": modules,
              "candidate_admission": "Exact #838 inputs for infrastructure tests; Draft/HOLD remains",
              "module_qualification": "BLOCKED", "qualification_credit": False,
              "promotion_authorized": False, "artifact_binary_payload_republished": False,
              "reason": "All outer/inner payload bytes authenticated as data; no host or module executed"}
    evidence.write_json(output/"package-intake.json", result)
    return result

def main():
    evidence.END = time.monotonic()+480
    evidence.PREFIX = "MHAC_TTS001_INTAKE_RECORD "
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(args.request.is_file() and args.request.stat().st_size <= 64*1024, "request file bound")
    request = validate_request(evidence.strict_json(args.request.read_bytes()))
    sha = os.environ.get("EXPECTED_INSPECTOR_SHA", "")
    require(re.fullmatch("[0-9a-f]{40}", sha), "immutable inspector source absent")
    actual = subprocess.check_output(["git", "-C", str(Path(__file__).resolve().parent), "rev-parse", "HEAD"],
                                     timeout=10).decode().strip()
    require(actual == sha, "inspector source differs from validated checkout")
    evidence.TOKEN = os.environ.get("GH_TOKEN", "")
    require(evidence.TOKEN, "read-only GitHub token absent")
    evidence.OUT = args.output.resolve()
    evidence.OUT.mkdir(parents=True, exist_ok=False)
    (evidence.OUT/"tts001-distribution-inspection-request.json").write_bytes(args.request.read_bytes())
    repo = evidence.api_json("", "repository.json")
    require(repo.get("id") == 1404342627 and repo.get("full_name") == evidence.REPOSITORY,
            "live repository identity differs")
    run = evidence.api_json("/actions/runs/"+str(RUN_ID), "producer-run.json")
    require(run.get("id") == RUN_ID and run.get("head_sha") == SOURCE_SHA and
            run.get("head_commit", {}).get("tree_id") == SOURCE_TREE and run.get("status") == "completed" and
            run.get("conclusion") == "success" and run.get("path") == WORKFLOW and
            type(run.get("run_attempt")) is int and run["run_attempt"] == 1,
            "live successful producer/source identity differs")
    commit = evidence.api_json("/git/commits/"+SOURCE_SHA, "producer-commit.json")
    require(commit.get("sha") == SOURCE_SHA and commit.get("tree", {}).get("sha") == SOURCE_TREE,
            "live source commit/tree differs")
    jobs = evidence.api_json("/actions/runs/"+str(RUN_ID)+"/jobs?per_page=100", "producer-jobs.json")
    require(jobs.get("total_count") == 5 and isinstance(jobs.get("jobs"), list) and len(jobs["jobs"]) == 5 and
            {j.get("id"): j.get("name") for j in jobs["jobs"]} == FIXED_JOBS and
            all(j.get("run_id") == RUN_ID and j.get("status") == "completed" and
                j.get("conclusion") == "success" for j in jobs["jobs"]), "complete producer job inventory differs")
    sources = {}
    for name, blob in FIXED_SOURCE_FILES.items():
        raw = evidence.content_at(SOURCE_ROOT+name, SOURCE_SHA, "source-"+name)
        require(evidence.git_blob_sha1(raw) == blob, "reviewed source blob absent at exact path: "+name)
        sources[name] = {"git_blob": blob, "sha256": evidence.sha256(raw), "byte_size": len(raw)}
        if name == "SDK-LOCK.txt":
            pins = dict(line.split("=", 1) for line in raw.decode("utf-8").splitlines() if "=" in line)
            require(pins == request["sdk_pins"], "requested SDK pins differ from source lock")
    results = []
    for item in request["artifacts"]:
        try:
            result = inspect_package(item, request)
        except Exception as error:
            result = {"platform": item["platform"], "integrity_status": "FAIL", "error_type": type(error).__name__,
                      "reason": str(error), "module_qualification": "BLOCKED", "qualification_credit": False,
                      "promotion_authorized": False}
            evidence.write_json(evidence.OUT/item["platform"]/"package-intake.json", result)
        results.append(result)
        evidence.record({"type": "tts001_distribution_finding", "finding": result})
    summary = {"schema_version": 1, "inspector_sha": sha, "source": request["expected"], "source_files": sources,
               "integrity_status": "PASS" if all(r["integrity_status"] == "PASS" for r in results) else "FAIL",
               "scope": "Independent authenticated package byte inspection; no binaries executed or republished",
               "module_qualification": "BLOCKED", "qualification_credit": False, "promotion_authorized": False,
               "candidate_disposition": request["disposition"], "packages": results}
    evidence.write_json(evidence.OUT/"tts001-distribution-inspection.json", summary)
    evidence.record({"type": "tts001_distribution_summary", "summary": summary})
    return 0 if summary["integrity_status"] == "PASS" else 1

if __name__ == "__main__":
    marker = uuid.uuid4().hex
    print("::stop-commands::"+marker, flush=True)
    status = 1
    try:
        status = main()
    except Exception as error:
        evidence.record({"type": "tts001_distribution_failure", "error_type": type(error).__name__,
                         "reason": str(error), "qualification_credit": False, "promotion_authorized": False})
    finally:
        if evidence.OUT is not None and evidence.OUT.is_dir():
            (evidence.OUT/"emitted-records.jsonl").write_bytes(("\n".join(evidence.RECORDS)+"\n").encode("utf-8"))
        print("::"+marker+"::", flush=True)
    raise SystemExit(status)
