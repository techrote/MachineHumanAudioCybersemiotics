#!/usr/bin/env python3
"""Read authenticated campaign evidence without executing or extracting its content."""
from __future__ import annotations
import argparse
import base64
import hashlib
import io
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile

REPOSITORY = "techrote/MachineHumanAudioCybersemiotics"
API = "https://api.github.com/repos/" + REPOSITORY
PREFIX = "MHAC_INSPECTION_RECORD "
DEADLINE_SECONDS = 480
MAX_ARCHIVE = 16 * 1024 * 1024
MAX_MEMBER = 16 * 1024 * 1024
MAX_EXPANDED = 128 * 1024 * 1024
MAX_TEXT_FILE = 256 * 1024
MAX_TEXT_TOTAL = 2 * 1024 * 1024
MAX_JOB_LOG = 2 * 1024 * 1024
RESERVED = {"CON", "PRN", "AUX", "NUL", *("COM" + str(i) for i in range(1, 10)), *("LPT" + str(i) for i in range(1, 10))}
FORBIDDEN_SUFFIXES = {".exe", ".dll", ".so", ".ttf", ".otf", ".zip", ".vst3"}
TEXT_SUFFIXES = {".json", ".xml", ".log", ".jsonl", ".txt"}
TEXT_EMITTED = 0
RECORDS = []
END = 0.0
OUT = None
TOKEN = None

def require(condition, message):
    if not condition:
        raise ValueError(message)

def check_time():
    require(time.monotonic() < END, "global 480-second inspection deadline reached")

def sha256(data):
    return hashlib.sha256(data).hexdigest()

def git_blob_sha1(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()

def duplicates(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result

def finite_float(value):
    number = float(value)
    require(math.isfinite(number), "non-finite JSON number")
    return number

def strict_json(data):
    def invalid_constant(value):
        raise ValueError("non-finite JSON constant")
    return json.loads(data.decode("utf-8-sig"), object_pairs_hook=duplicates,
                      parse_float=finite_float, parse_constant=invalid_constant)

def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes((json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8"))

def record(value):
    line = json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False)
    require("\n" not in line and "\r" not in line, "record framing failure")
    RECORDS.append(line)
    print(PREFIX + line, flush=True)

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None

OPENER = urllib.request.build_opener(NoRedirect())

def remaining_timeout():
    check_time()
    return max(0.5, min(20.0, END - time.monotonic()))

def read_response(response, limit):
    require(limit > 0, "invalid network byte bound")
    announced = response.headers.get("Content-Length")
    if announced is not None:
        require(announced.isdigit() and int(announced) <= limit, "response length exceeds bound")
    data = bytearray()
    while True:
        check_time()
        chunk = response.read(min(65536, limit + 1 - len(data)))
        if not chunk:
            break
        data.extend(chunk)
        require(len(data) <= limit, "response exceeded byte bound")
    return bytes(data)

def api_request(path):
    require(path == "" or (path.startswith("/") and not path.startswith("//")), "invalid API path")
    return urllib.request.Request(API + path, headers={
        "Accept": "application/vnd.github+json", "Accept-Encoding": "identity",
        "Authorization": "Bearer " + TOKEN, "X-GitHub-Api-Version": "2022-11-28"})

def api_json(path, filename):
    try:
        with OPENER.open(api_request(path), timeout=remaining_timeout()) as response:
            require(response.status == 200, "unexpected GitHub JSON status")
            raw = read_response(response, 2 * 1024 * 1024)
    except urllib.error.HTTPError as error:
        raise RuntimeError("GitHub JSON HTTP status " + str(error.code)) from None
    except urllib.error.URLError:
        raise RuntimeError("GitHub JSON connection failed") from None
    target = OUT / "metadata" / filename
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(raw)
    parsed = strict_json(raw)
    require(isinstance(parsed, dict), "GitHub JSON root is not an object")
    return parsed

def signed_download(path, limit):
    # NoRedirect prevents Authorization from being forwarded to the signed CDN.
    try:
        response = OPENER.open(api_request(path), timeout=remaining_timeout())
    except urllib.error.HTTPError as error:
        if error.code not in {301, 302, 303, 307, 308}:
            raise RuntimeError("GitHub download HTTP status " + str(error.code)) from None
        location = error.headers.get("Location")
        error.close()
    except urllib.error.URLError:
        raise RuntimeError("GitHub download connection failed") from None
    else:
        response.close()
        raise ValueError("GitHub download endpoint did not return a redirect")
    for _ in range(4):
        check_time()
        parsed = urllib.parse.urlsplit(location or "")
        require(parsed.scheme == "https" and parsed.hostname and not parsed.username and
                not parsed.password and not parsed.fragment, "unsafe signed-download location")
        # A new unauthenticated Request is made at every cross-origin hop.
        request = urllib.request.Request(location, headers={"Accept": "application/octet-stream",
                                                           "Accept-Encoding": "identity"})
        try:
            with OPENER.open(request, timeout=remaining_timeout()) as response:
                require(response.status == 200, "unexpected signed-download status")
                return read_response(response, limit)
        except urllib.error.HTTPError as error:
            if error.code not in {301, 302, 303, 307, 308}:
                raise RuntimeError("Signed-download HTTP status " + str(error.code)) from None
            location = urllib.parse.urljoin(location, error.headers.get("Location", ""))
            error.close()
        except urllib.error.URLError:
            raise RuntimeError("Signed-download connection failed") from None
    raise ValueError("signed-download redirect bound exceeded")

def safe_name(name, is_directory=False):
    require(isinstance(name, str) and name and "\0" not in name and "\\" not in name and
            not name.startswith("/"), "unsafe ZIP member name")
    value = name[:-1] if is_directory and name.endswith("/") else name
    parts = value.split("/")
    require(all(part and part not in {".", ".."} and ":" not in part and
                part[-1:] not in {".", " "} and not any(ord(c) < 32 for c in part) and
                part.split(".")[0].upper() not in RESERVED for part in parts),
            "unsafe ZIP path component")
    require("isolated" not in [part.lower() for part in parts], "isolated profile unexpectedly present")
    return PurePosixPath(*parts).as_posix()

def read_member(archive, name):
    info = archive.getinfo(name)
    require(not info.is_dir() and 0 <= info.file_size <= MAX_MEMBER, "member read exceeds bound")
    result = bytearray()
    with archive.open(info) as stream:
        while True:
            check_time()
            chunk = stream.read(min(65536, info.file_size + 1 - len(result)))
            if not chunk:
                break
            result.extend(chunk)
            require(len(result) <= info.file_size, "member grew beyond declared size")
    require(len(result) == info.file_size, "member size differs from declaration")
    return bytes(result)

def validate_archive(archive):
    infos = archive.infolist()
    require(0 < len(infos) <= 1024, "ZIP entry count exceeds bound")
    kinds, total, inventory = {}, 0, {}
    for info in infos:
        check_time()
        path = safe_name(info.filename, info.is_dir())
        key = path.casefold()
        require(key not in kinds, "duplicate or case-aliased ZIP member")
        for parent in PurePosixPath(key).parents:
            require(kinds.get(parent.as_posix()) != "file", "ZIP file/directory prefix collision")
        if not info.is_dir():
            require(not any(old.startswith(key + "/") for old in kinds), "ZIP prefix collision")
        kinds[key] = "directory" if info.is_dir() else "file"
        mode = stat.S_IFMT(info.external_attr >> 16)
        require(mode in {0, stat.S_IFREG, stat.S_IFDIR}, "ZIP link or special file refused")
        require(not info.flag_bits & 1 and info.compress_type in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED},
                "encrypted or unsupported ZIP compression")
        require(info.is_dir() or mode != stat.S_IFDIR, "ZIP directory/file mode mismatch")
        if info.is_dir():
            require(info.file_size == 0, "ZIP directory carries a payload")
            continue
        require(PurePosixPath(path).suffix.lower() not in FORBIDDEN_SUFFIXES,
                "host/plugin binary, font or nested archive unexpectedly present")
        total += info.file_size
        require(0 <= info.file_size <= MAX_MEMBER and total <= MAX_EXPANDED and
                info.file_size <= max(1, info.compress_size) * 2000, "ZIP expansion bound exceeded")
        raw = read_member(archive, info.filename)  # Reads to EOF and checks the ZIP CRC.
        inventory[info.filename] = {"byte_size": len(raw), "sha256": sha256(raw)}
    return inventory

def preserve_text(lane, member, raw, *, tail=False):
    global TEXT_EMITTED
    original_size, original_hash = len(raw), sha256(raw)
    offset = 0
    if tail:
        if len(raw) > 96 * 1024:
            offset = len(raw) - 96 * 1024
            newline = raw.find(b"\n", offset)
            offset = newline + 1 if newline >= 0 else len(raw)
            raw = raw[offset:]
    if len(raw) > MAX_TEXT_FILE or TEXT_EMITTED + len(raw) > MAX_TEXT_TOTAL:
        record({"type": "text_not_emitted", "lane": lane, "member": member,
                "reason": "text emission bound", "original_byte_size": original_size,
                "original_sha256": original_hash, "preserved_in_authenticated_input": True})
        return None
    try:
        content = raw.decode("utf-8")
    except UnicodeDecodeError:
        record({"type": "text_not_emitted", "lane": lane, "member": member,
                "reason": "not strict UTF-8", "original_byte_size": original_size,
                "original_sha256": original_hash, "preserved_in_authenticated_input": True})
        return None
    path = OUT / "selected-text" / lane / (member + (".tail.txt" if tail else ""))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    item = {"type": "raw_text_tail" if tail else "raw_text", "lane": lane, "member": member,
            "byte_size": len(raw), "sha256": sha256(raw), "git_blob_sha1": git_blob_sha1(raw),
            "content": content, "preserved_path": path.relative_to(OUT).as_posix()}
    if tail:
        item.update({"offset_bytes": offset, "original_byte_size": original_size,
                     "original_sha256": original_hash})
    TEXT_EMITTED += len(raw)
    record(item)
    return {key: value for key, value in item.items() if key != "content"}

def validate_hosted_test_inventory(counts, campaign_sequence):
    require(type(campaign_sequence) is int and 1 <= campaign_sequence <= 1000000,
            "reviewed campaign sequence is invalid")
    require(isinstance(counts, list) and all(type(count) is int and 1 <= count <= 10000 for count in counts),
            "reviewed test suite inventory is invalid")
    if campaign_sequence in (10, 11):
        require(counts == [52, 11, 9], "campaign 10/11 requires its exact common/provider/graphical test inventory")
    else:
        require(len(counts) == 2, "historical campaign requires its reviewed two-suite test inventory")
    return counts


def inspect_job_log(raw, expected_counts):
    text = raw.decode("utf-8-sig")
    begin = text.find("##[group]GITHUB_TOKEN Permissions")
    end = text.find("##[endgroup]", begin)
    require(begin >= 0 and end > begin, "actual token permission block missing")
    permissions = dict(re.findall(r"Z ([A-Za-z_]+): (read|write|none)\s*$",
                                  text[begin:end], re.MULTILINE))
    require(permissions == {"Actions": "read", "Contents": "read", "Metadata": "read"},
            "actual job token permissions differ from read-only scope")
    lines = text.splitlines()
    suites = []
    for index, line in enumerate(lines):
        match = re.search(r"Ran (\d+) tests? in ([0-9.]+)s", line)
        if not match:
            continue
        following = "\n".join(lines[index + 1:index + 5])
        outcome = re.search(r"Z (OK(?: \(skipped=(\d+)\))?|FAILED[^\r\n]*)", following)
        require(outcome is not None, "test suite summary missing")
        skipped = int(outcome.group(2) or 0)
        suites.append({"tests_run": int(match.group(1)), "duration_seconds": float(match.group(2)),
                       "summary": outcome.group(1), "skipped": skipped,
                       "executed_test_methods": int(match.group(1)) - skipped})
    require([suite["tests_run"] for suite in suites] == expected_counts, "actual test suite inventory differs from the reviewed request")
    require(all(suite["summary"].startswith("OK") for suite in suites), "actual test suite failed")
    return {"token_permissions": permissions, "suites": suites,
            "skip_lines": [line for line in lines if "... skipped " in line],
            "dangling_symlink_probe_lines": [line for line in lines
                                             if "test_runtime_copy_refuses_a_dangling_destination_symlink" in line]}

def verify_merged_cache_receipt(build, reviewed, pin, infrastructure_sha):
    """Verify the explicit Element cache representation without inventing a raw build file."""
    require(isinstance(build, dict) and build.get("host") == "element" and
            build.get("status") == "PASS" and build.get("cache_reused") is True,
            "reviewed merged receipt is not a successful Element cache hit")
    fields = {"executable_sha256", "adapter_source_sha256", "cache_key", "adapter_files", "generated_overrides"}
    require(isinstance(reviewed, dict) and set(reviewed) == fields | {"infrastructure_sha"} and
            reviewed["infrastructure_sha"] == infrastructure_sha and re.fullmatch("[0-9a-f]{40}", infrastructure_sha),
            "reviewed cache identity inventory/target differs")
    for name in fields:
        require(build.get(name) == reviewed[name], "merged cached adapter identity differs: " + name)
    for name in ("executable_sha256", "adapter_source_sha256"):
        require(isinstance(reviewed[name], str) and re.fullmatch("[0-9a-f]{64}", reviewed[name]),
                "reviewed cached digest invalid")
    require(isinstance(reviewed["cache_key"], str) and
            re.fullmatch("[0-9a-f]{64}", reviewed["cache_key"]),
            "reviewed exact Element cache key invalid")
    for name in ("adapter_files", "generated_overrides"):
        require(isinstance(reviewed[name], dict) and reviewed[name] and
                all(isinstance(key, str) and isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value)
                    for key, value in reviewed[name].items()), "reviewed generated/source digest map invalid")
    require(set(reviewed["adapter_files"]) == {"README.md", "build.py", "inject.cmake", "main.cpp", "target.cmake"},
            "reviewed adapter file inventory differs")
    require(build.get("source_sha") == pin["sha"] and build.get("source_tree") == pin["tree"] and
            build.get("dependencies") == pin["dependencies"], "merged cached source pins differ")
    checked = build.get("source_checkout_verification")
    require(isinstance(checked, dict) and isinstance(checked.get("host"), dict) and
            isinstance(checked.get("dependencies"), dict) and
            set(checked["dependencies"]) == set(pin["dependencies"]), "cached checkout receipt incomplete")
    pairs = [(checked["host"], pin)] + [(checked["dependencies"][name], value)
                                        for name, value in pin["dependencies"].items()]
    empty_diff_hash = sha256(b'""')  # build_host.canonical_hash of the empty normalized Git diff.
    for actual, expected in pairs:
        require(isinstance(actual, dict) and actual.get("sha") == expected["sha"] and
                actual.get("tree") == expected["tree"] and actual.get("untracked_payload") == {} and
                actual.get("tracked_diff_sha256") == empty_diff_hash,
                "cached checkout was modified, untracked or differs from its pin")
    historical = build.get("build_process")
    require(isinstance(historical, dict) and type(historical.get("returncode")) is int and
            historical["returncode"] == 0 and historical.get("timed_out") is False and
            isinstance(historical.get("command"), list) and historical["command"] and
            all(isinstance(value, str) and value for value in historical["command"]) and
            type(historical.get("elapsed_seconds")) in (int, float) and
            math.isfinite(historical["elapsed_seconds"]) and historical["elapsed_seconds"] > 0 and
            isinstance(historical.get("log"), str) and historical["log"],
            "cached historical successful build process receipt missing or invalid")
    return {"kind": "merged-cache", "standalone_receipt_present": False,
            "source_checkout_receipts_verified": len(pairs),
            "executable_sha256": reviewed["executable_sha256"], "target_infrastructure_sha": infrastructure_sha,
            "historical_build_process_retained": True,
            "scope": "Authenticated merged cache receipt matched to exact reviewed identities; no synthetic standalone receipt"}

def inspect_lane(lane, expected, host_lock):
    check_time()
    name, artifact_id = lane["lane"], lane["artifact_id"]
    result = {"lane": name, "inspection_status": "FAIL", "qualification_credit": False,
              "artifact_id": artifact_id, "target_module_campaign_status": None}
    job = api_json("/actions/jobs/" + str(lane["job_id"]), name + "-job.json")
    require(job.get("run_id") == expected["run_id"] and job.get("id") == lane["job_id"] and
            job.get("name") == lane["job_name"] and job.get("status") == "completed" and
            job.get("conclusion") == "failure", "job identity or expected adverse conclusion differs")
    result["job_steps"] = [{"name": step["name"], "conclusion": step["conclusion"]}
                           for step in job.get("steps", [])]
    job_log = signed_download("/actions/jobs/" + str(lane["job_id"]) + "/logs", MAX_JOB_LOG)
    log_path = OUT / "job-logs" / (name + ".log")
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_bytes(job_log)
    result["actual_job_log"] = {"byte_size": len(job_log), "sha256": sha256(job_log),
                                **inspect_job_log(job_log, expected["test_suite_counts"])}
    preserve_text(name, "job.log", job_log)
    metadata = api_json("/actions/artifacts/" + str(artifact_id), name + "-artifact.json")
    producer = metadata.get("workflow_run", {})
    require(metadata.get("id") == artifact_id and metadata.get("name") == lane["artifact_name"] and
            metadata.get("size_in_bytes") == lane["size_in_bytes"] and
            metadata.get("digest") == "sha256:" + lane["sha256"] and metadata.get("expired") is False and
            producer.get("id") == expected["run_id"] and producer.get("head_sha") == expected["head_sha"] and
            producer.get("repository_id") == expected["repository_id"] and
            producer.get("head_repository_id") == expected["repository_id"],
            "artifact identity, producer, digest, size or expiry differs")
    raw = signed_download("/actions/artifacts/" + str(artifact_id) + "/zip", lane["size_in_bytes"] + 1)
    require(len(raw) == lane["size_in_bytes"] and sha256(raw) == lane["sha256"],
            "downloaded ZIP bytes differ from exact artifact")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        inventory = validate_archive(archive)
        artifact_path = OUT / "input-artifacts" / (str(artifact_id) + ".zip")
        artifact_path.parent.mkdir(parents=True, exist_ok=True)
        artifact_path.write_bytes(raw)
        result["authenticated_archive"] = {"byte_size": len(raw), "sha256": sha256(raw),
                                            "members": inventory}
        texts = []
        for member in lane["required_receipts"]:
            require(member in inventory, "required receipt missing: " + member)
            item = preserve_text(name, member, read_member(archive, member))
            if item:
                texts.append(item)
        for member in lane.get("optional_receipts", []):
            if member in inventory:
                item = preserve_text(name, member, read_member(archive, member))
                if item:
                    texts.append(item)
        if lane.get("build_log_tail"):
            member = "host-build.log"
            require(member in inventory, "required compiler/provider log missing")
            item = preserve_text(name, member, read_member(archive, member), tail=True)
            if item:
                texts.append(item)
        def receipt(member):
            value = strict_json(read_member(archive, member))
            require(isinstance(value, dict), "receipt root is not an object")
            return value
        infrastructure = receipt("infrastructure.json")
        require(infrastructure.get("status") == "PASS" and
                infrastructure.get("infrastructure_sha") == expected["head_sha"] and
                infrastructure.get("infrastructure_tree") == expected["head_tree"] and
                infrastructure.get("github_workflow_sha") == expected["called_workflow_sha"] and
                infrastructure.get("checkout_workflow_sha256") == expected["called_workflow_sha256"],
                "actual gate/caller infrastructure receipt differs")
        build, campaign = receipt("host-build.json"), receipt("campaign/campaign.json")
        require(build.get("host") == lane["host"] and campaign.get("host") == lane["host"] and
                campaign.get("platform") == lane["platform"] and campaign.get("sequence") == expected["campaign_sequence"] and
                campaign.get("promotion_authorized") is False, "campaign identity/scope differs")
        if build.get("status") == "PASS":
            pin = host_lock["hosts"][lane["host"]]
            require(build.get("source_sha") == pin["sha"] and build.get("source_tree") == pin["tree"] and
                    build.get("dependencies") == pin["dependencies"], "actual host source/dependency pins differ")
        if "cache_receipt" in lane:
            require(lane["host"] == "element" and "adapter-build-receipt.json" not in inventory,
                    "explicit merged-cache representation differs from actual artifact")
            result["adapter_receipt_representation"] = verify_merged_cache_receipt(
                build, lane["cache_receipt"], host_lock["hosts"][lane["host"]], expected["head_sha"])
        else:
            require("adapter-build-receipt.json" in inventory, "standalone adapter receipt missing without reviewed cache identity")
            result["adapter_receipt_representation"] = {"kind": "standalone", "standalone_receipt_present": True}
        result["host_build_status"] = build.get("status")
        result["target_module_campaign_status"] = campaign.get("status")
        result["target_campaign_reason"] = campaign.get("reason")
        result["startup"] = None
        if "startup/startup-probe.json" in inventory:
            startup = receipt("startup/startup-probe.json")
            require(startup.get("artifact_consumed") is False and startup.get("negative_control_credit") is False and
                    startup.get("module_qualification", {}).get("status") == "BLOCKED",
                    "startup probe incorrectly claims qualification")
            result["startup"] = {"status": startup.get("status"), "reason": startup.get("reason"),
                                 "process": startup.get("process"), "expected_refusal": startup.get("expected_refusal"),
                                 "graphics": startup.get("adapter_report", {}).get("startup_graphics")}
        if lane["host"] == "element" and lane["platform"] == "windows-x64":
            from audit_element import audit_element
            audit = audit_element(archive, prefix="", infrastructure_sha=expected["head_sha"],
                                  campaign_sequence=expected["campaign_sequence"])
            write_json(OUT / name / "independent-element-audit.json", audit)
            record({"type": "independent_element_audit", "lane": name, "audit": audit})
            result["independent_element_audit"] = audit
            require(audit.get("audit_consistency_status") == "PASS", "independent Element evidence consistency failed")
            for member in audit.get("inputs", {}):
                if member in inventory and PurePosixPath(member).suffix.lower() in TEXT_SUFFIXES and member not in lane["required_receipts"]:
                    item = preserve_text(name, member, read_member(archive, member))
                    if item:
                        texts.append(item)
        result["selected_text"] = texts
    result["inspection_status"] = "PASS"
    return result

def content_at(path, revision, filename):
    metadata = api_json("/contents/" + path + "?ref=" + revision, filename + "-api.json")
    require(metadata.get("encoding") == "base64" and metadata.get("type") == "file",
            "expected GitHub source file response missing")
    raw = base64.b64decode("".join(metadata["content"].split()), validate=True)
    require(len(raw) <= MAX_TEXT_FILE and metadata.get("sha") == git_blob_sha1(raw),
            "source blob identity mismatch")
    (OUT / "metadata" / filename).write_bytes(raw)
    return raw

def main():
    global END, OUT, TOKEN
    END = time.monotonic() + DEADLINE_SECONDS
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(args.request.stat().st_size <= 32768, "inspection request too large")
    request = strict_json(args.request.read_bytes())
    require(request.get("schema_version") == 1 and request.get("repository") == REPOSITORY,
            "inspection request scope invalid")
    expected, lanes = dict(request["expected"]), request["lanes"]
    # Defaults preserve the original, immutable campaign-007 inspection request.
    expected.setdefault("campaign_sequence", 7)
    expected.setdefault("test_suite_counts", [42, 7])
    validate_hosted_test_inventory(expected["test_suite_counts"], expected["campaign_sequence"])
    require(len(lanes) == 4 and {(lane["host"], lane["platform"]) for lane in lanes} ==
            {(host, platform) for host in ("element", "bespoke") for platform in ("linux-x86_64", "windows-x64")},
            "request must name exactly four host/platform lanes")
    require(len({lane["artifact_id"] for lane in lanes}) == 4 and len({lane["job_id"] for lane in lanes}) == 4,
            "duplicate requested artifact/job")
    admission_job = request.get("admission_job")
    if admission_job is not None:
        require(isinstance(admission_job, dict) and type(admission_job.get("id")) is int and admission_job["id"] > 0 and
                admission_job.get("name") == "Admit only a changed campaign request or workflow" and
                admission_job.get("conclusion") == "success" and
                admission_job["id"] not in {lane["job_id"] for lane in lanes},
                "reviewed additional admission-job identity invalid")
    for lane in lanes:
        require(lane["lane"] == lane["host"] + ("-linux" if lane["platform"] == "linux-x86_64" else "-windows") and
                isinstance(lane["artifact_id"], int) and lane["artifact_id"] > 0 and
                isinstance(lane["job_id"], int) and lane["job_id"] > 0 and
                0 < lane["size_in_bytes"] <= MAX_ARCHIVE and re.fullmatch(r"[0-9a-f]{64}", lane["sha256"]),
                "lane bounds or immutable digest invalid")
        for member in lane["required_receipts"] + lane.get("optional_receipts", []):
            safe_name(member)
    require(re.fullmatch(r"[0-9a-f]{40}", expected["head_sha"]) and
            re.fullmatch(r"[0-9a-f]{40}", expected["head_tree"]) and
            re.fullmatch(r"[0-9a-f]{40}", expected["called_workflow_sha"]), "source identity invalid")
    inspector_sha = os.environ.get("EXPECTED_INSPECTOR_SHA", "")
    require(re.fullmatch(r"[0-9a-f]{40}", inspector_sha), "immutable inspector SHA missing")
    actual = subprocess.check_output(["git", "-C", str(Path(__file__).resolve().parent), "rev-parse", "HEAD"],
                                     timeout=10).decode().strip()
    require(actual == inspector_sha, "inspector checkout differs from expected immutable source")
    TOKEN = os.environ.get("GH_TOKEN")
    require(isinstance(TOKEN, str) and TOKEN, "read-only GitHub token missing")
    OUT = args.output.resolve()
    OUT.mkdir(parents=True, exist_ok=False)
    (OUT / "inspection-request.json").write_bytes(args.request.read_bytes())
    repository = api_json("", "repository.json")
    require(repository.get("full_name") == REPOSITORY and repository.get("id") == expected["repository_id"],
            "live repository identity differs")
    run = api_json("/actions/runs/" + str(expected["run_id"]), "workflow-run.json")
    require(run.get("id") == expected["run_id"] and run.get("head_sha") == expected["head_sha"] and
            run.get("head_commit", {}).get("tree_id") == expected["head_tree"] and
            run.get("status") == "completed" and run.get("conclusion") == "failure" and
            run.get("event") == "pull_request" and run.get("run_attempt") == 1 and
            run.get("path") == ".github/workflows/vst-independent-hosts-request.yml",
            "live workflow run/source/conclusion differs")
    expected_jobs = {lane["job_id"]: {"name": lane["job_name"], "conclusion": "failure"} for lane in lanes}
    if admission_job is not None:
        expected_jobs[admission_job["id"]] = {"name": admission_job["name"], "conclusion": admission_job["conclusion"]}
    jobs_response = api_json("/actions/runs/"+str(expected["run_id"])+"/jobs?filter=latest&per_page=100",
                             "reviewed-job-inventory.json")
    actual_jobs = jobs_response.get("jobs")
    require(isinstance(actual_jobs, list) and jobs_response.get("total_count") == len(actual_jobs) == len(expected_jobs) and
            {job.get("id") for job in actual_jobs} == set(expected_jobs),
            "actual run has missing, extra or unreviewed jobs")
    for job in actual_jobs:
        reviewed = expected_jobs[job["id"]]
        require(job.get("run_id") == expected["run_id"] and job.get("name") == reviewed["name"] and
                job.get("status") == "completed" and job.get("conclusion") == reviewed["conclusion"],
                "actual job inventory identity/outcome differs")
    referenced = run.get("referenced_workflows")
    require(isinstance(referenced, list) and len(referenced) == 1 and
            referenced[0].get("sha") == expected["called_workflow_sha"] and
            referenced[0].get("path") == REPOSITORY + "/.github/workflows/vst-independent-hosts.yml@" + expected["called_workflow_sha"],
            "actual reusable workflow reference differs")
    workflow_path = ".github/workflows/vst-independent-hosts.yml"
    head_workflow = content_at(workflow_path, expected["head_sha"], "head-workflow.yml")
    called_workflow = content_at(workflow_path, expected["called_workflow_sha"], "called-workflow.yml")
    require(head_workflow == called_workflow and sha256(head_workflow) == expected["called_workflow_sha256"],
            "called workflow bytes differ from reviewed infrastructure workflow")
    host_lock = strict_json(content_at("tools/experimental/vst-host-qualification/HOST-LOCK.json",
                                       expected["head_sha"], "HOST-LOCK.json"))
    results = []
    for lane in lanes:
        try:
            result = inspect_lane(lane, expected, host_lock)
        except Exception as error:
            result = {"lane": lane["lane"], "inspection_status": "FAIL",
                      "error_type": type(error).__name__, "reason": str(error),
                      "qualification_credit": False, "promotion_authorized": False}
        results.append(result)
        write_json(OUT / lane["lane"] / "inspection.json", result)
        record({"type": "lane_finding", "finding": result})
    summary = {"schema_version": 1, "inspection_status": "PASS" if all(result["inspection_status"] == "PASS" for result in results) else "FAIL",
               "inspector_sha": inspector_sha, "target_run_id": expected["run_id"], "target_head_sha": expected["head_sha"],
               "target_run_conclusion": "failure", "target_campaign_sequence": expected["campaign_sequence"],
               "expected_test_suite_counts": expected["test_suite_counts"],
               "reviewed_job_inventory": [{"id": job_id, **value} for job_id, value in expected_jobs.items()],
               "qualification_credit": False, "promotion_authorized": False,
               "scope": "Independent inspection of existing authenticated evidence; no host or plugin is executed",
               "lanes": results}
    write_json(OUT / "inspection.json", summary)
    record({"type": "inspection_summary", "summary": summary})
    return 0 if summary["inspection_status"] == "PASS" else 1

if __name__ == "__main__":
    marker = uuid.uuid4().hex
    print("::stop-commands::" + marker, flush=True)
    exit_code = 1
    try:
        exit_code = main()
    except Exception as error:
        record({"type": "inspection_failure", "error_type": type(error).__name__, "reason": str(error),
                "qualification_credit": False, "promotion_authorized": False})
    finally:
        if OUT is not None and OUT.is_dir():
            (OUT / "emitted-records.jsonl").write_bytes(("\n".join(RECORDS) + "\n").encode("utf-8"))
        print("::" + marker + "::", flush=True)
    raise SystemExit(exit_code)
