#!/usr/bin/env python3
"""Authenticate one completed lane without claiming the other jobs are finished."""
from __future__ import annotations
import argparse
import io
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import subprocess
import sys
import time
import uuid
import zipfile

import inspect_artifacts as core

require = core.require
SLOTS = {(host, platform) for host in ("element", "bespoke")
         for platform in ("linux-x86_64", "windows-x64")}
TERMINAL = {"success", "failure", "cancelled", "timed_out", "skipped", "neutral", "action_required", "stale"}

def validate_request(request):
    require(isinstance(request, dict) and type(request.get("schema_version")) is int and
            request["schema_version"] == 1 and
            request.get("repository") == core.REPOSITORY and
            request.get("scope") == "one-completed-lane-diagnostic",
            "completed-lane request scope invalid")
    expected, selected, jobs = request["expected"], request["selected"], request["reviewed_jobs"]
    for key in ("head_sha", "head_tree", "called_workflow_sha", "called_workflow_blob"):
        require(isinstance(expected.get(key), str) and re.fullmatch("[0-9a-f]{40}", expected[key]),
                "immutable source/workflow identity invalid")
    require(type(expected.get("repository_id")) is int and expected["repository_id"] == 1404342627 and
            type(expected.get("run_id")) is int and expected["run_id"] > 0 and
            type(expected.get("run_attempt")) is int and expected["run_attempt"] == 1 and
            type(expected.get("campaign_sequence")) is int and
            expected["campaign_sequence"] in (9, 10, 11), "reviewed run/attempt/sequence invalid")
    core.validate_hosted_test_inventory(expected.get("test_suite_counts"), expected["campaign_sequence"])
    require(isinstance(jobs, list) and len(jobs) == 5 and
            all(isinstance(job, dict) and type(job.get("id")) is int and job["id"] > 0 for job in jobs) and
            len({job["id"] for job in jobs}) == 5, "reviewed five-job inventory invalid")
    admissions = [job for job in jobs if job.get("role") == "admission"]
    qualification = [job for job in jobs if job.get("role") == "qualification"]
    require(len(admissions) == 1 and admissions[0].get("name") ==
            "Admit only a changed campaign request or workflow" and
            len(qualification) == 4 and {(job.get("host"), job.get("platform")) for job in qualification} == SLOTS,
            "reviewed job roles/slots differ")
    for job in qualification:
        require(job.get("name") == "qualification / " + job["host"] + " / " + job["platform"],
                "reviewed qualification name differs")
    require(type(selected.get("job_id")) is int and
            (selected.get("host"), selected.get("platform")) in SLOTS and
            selected.get("conclusion") in {"success", "failure"},
            "selected completed-lane identity/outcome invalid")
    target = next((job for job in qualification if job["id"] == selected["job_id"]), None)
    require(target is not None and target["host"] == selected["host"] and
            target["platform"] == selected["platform"], "selected job is not its reviewed host/platform")
    require(type(selected.get("artifact_id")) is int and selected["artifact_id"] > 0 and
            type(selected.get("size_in_bytes")) is int and 0 < selected["size_in_bytes"] <= core.MAX_ARCHIVE and
            isinstance(selected.get("sha256"), str) and re.fullmatch("[0-9a-f]{64}", selected["sha256"]),
            "selected artifact identity/bounds invalid")
    expected_name = ("independent-host-" + selected["host"] + "-" + selected["platform"] +
                     "-" + str(expected["run_id"]) + "-" + str(expected["run_attempt"]))
    require(selected.get("artifact_name") == expected_name, "selected artifact name differs")
    require(isinstance(selected.get("case_ids"), list) and 1 <= len(selected["case_ids"]) <= 8 and
            len(set(selected["case_ids"])) == len(selected["case_ids"]) and
            all(isinstance(case, str) and re.fullmatch("[a-z0-9][a-z0-9-]{0,127}", case)
                for case in selected["case_ids"]), "selected exact case inventory invalid")
    require(type(selected.get("export_native_projects", False)) is bool,
            "native project export opt-in must be an explicit boolean")
    return expected, selected

def verify_job_inventory(response, request):
    expected, selected = validate_request(request)
    jobs = response.get("jobs")
    reviewed = {job["id"]: job for job in request["reviewed_jobs"]}
    require(isinstance(jobs, list) and response.get("total_count") == len(jobs) == len(reviewed) and
            {job.get("id") for job in jobs} == set(reviewed),
            "live run has missing, extra or unreviewed jobs")
    observations = []
    for job in jobs:
        wanted = reviewed[job["id"]]
        require(job.get("run_id") == expected["run_id"] and job.get("name") == wanted["name"] and
                job.get("status") in {"queued", "in_progress", "completed"},
                "live job identity or state invalid")
        if job["status"] == "completed":
            require(job.get("conclusion") in TERMINAL, "completed job has no recognized conclusion")
        else:
            require(job.get("conclusion") is None, "unfinished job claims a terminal conclusion")
        if wanted["role"] == "admission":
            require(job["status"] == "completed" and job["conclusion"] == "success",
                    "campaign admission did not complete successfully")
        if job["id"] == selected["job_id"]:
            require(job["status"] == "completed" and job["conclusion"] == selected["conclusion"],
                    "selected lane is unfinished or its exact conclusion differs")
        observations.append({"id": job["id"], "name": job["name"], "status": job["status"],
                             "conclusion": job.get("conclusion"),
                             "artifact_inspected": job["id"] == selected["job_id"]})
    return observations

def selected_members(case_ids):
    names = ["infrastructure.json", "host-build.json", "adapter-build-receipt.json",
             "campaign/campaign.json", "campaign/campaign-junit.xml",
             "startup/startup-probe.json", "startup/adapter.json", "startup/process.log",
             "startup/save-startup-trace.jsonl", "startup/native-crash/collection.json"]
    for case in case_ids:
        base = "campaign/" + case
        names += [base + "/result.json", base + "/junit.xml"]
        for scope in ("save", "restore", "negative/missing-module", "negative/wrong-class",
                      "negative/malformed-state", "negative/no-signal"):
            names += [base + "/" + scope + "/" + name for name in
                      ("case.json", "adapter.json", "process.log", "save-startup-trace.jsonl",
                       "restore-startup-trace.jsonl", "native-crash/collection.json")]
    return names

def native_crash_diagnostic_members(archive, inventory, case_ids, platform):
    """Select only collector-authenticated, phase-bound native crash text."""
    path_type = PureWindowsPath if platform == "windows-x64" else PurePosixPath
    scopes = ["startup"]
    for case in case_ids:
        scopes += ["campaign/"+case+"/"+phase for phase in
                   ("save", "restore", "negative/missing-module", "negative/wrong-class",
                    "negative/malformed-state", "negative/no-signal")]
    selected, receipts, omitted = [], [], []
    selected_bytes = 0
    for scope in scopes:
        collection_name = scope+"/native-crash/collection.json"
        if collection_name not in inventory:
            continue
        require(inventory[collection_name]["byte_size"] <= 256*1024, "native crash collection exceeds bound")
        collection = core.strict_json(core.read_member(archive, collection_name))
        require(isinstance(collection, dict) and type(collection.get("schema_version")) is int and
                collection["schema_version"] == 1 and collection.get("qualification_status_unchanged") is True and
                isinstance(collection.get("files"), list) and len(collection["files"]) <= 1024,
                "native crash collection schema/bounds differ")
        entries = collection["files"]
        retained = [entry for entry in entries if isinstance(entry, dict) and entry.get("status") == "RETAINED"]
        require(all(isinstance(entry, dict) and entry.get("status") in {"RETAINED", "REFUSED"}
                    for entry in entries) and len(retained) <= 8, "native crash collector file inventory differs")
        if not retained:
            receipts.append({"member": collection_name, "retained_file_count": 0,
                             "collector_status": collection.get("status")})
            continue
        source = collection.get("source_directory")
        require(isinstance(source, str), "native crash source directory absent")
        source_path = path_type(source)
        tail = PurePosixPath("host-evidence/"+scope+"/isolated/bespoke").parts
        require(source_path.is_absolute() and ".." not in source_path.parts and
                source_path.parts[-len(tail):] == tail, "native crash source crosses the declared phase")
        destination = source_path.parents[1]/"native-crash"
        seen, retained_total = set(), 0
        for entry in retained:
            name = entry.get("source_name")
            require(isinstance(name, str) and
                    re.fullmatch(r"crash_[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{2}-[0-9]{2}\.txt", name) and
                    name not in seen, "native crash text name is unsafe, foreign or duplicate")
            seen.add(name)
            member = scope+"/native-crash/"+name
            require(isinstance(entry.get("path"), str) and
                    path_type(entry["path"]) == destination/name and
                    ".." not in path_type(entry["path"]).parts,
                    "native crash retained path crosses its collector destination")
            size, original = entry.get("retained_bytes"), entry.get("source_size")
            require(type(size) is int and 0 <= size <= 1024*1024 and
                    type(original) is int and original >= size and
                    type(entry.get("truncated")) is bool and entry["truncated"] == (original > size) and
                    entry.get("sha256_scope") == ("retained-prefix" if original > size else "complete-file") and
                    isinstance(entry.get("sha256"), str) and re.fullmatch("[0-9a-f]{64}", entry["sha256"]),
                    "native crash retained size/hash/truncation receipt differs")
            require(member in inventory and inventory[member] ==
                    {"byte_size": size, "sha256": entry["sha256"]},
                    "native crash text differs from authenticated archive/collector hash")
            retained_total += size
            require(retained_total <= 4*1024*1024, "native crash collector total exceeds bound")
            observation = {"member": member, "byte_size": size, "sha256": entry["sha256"],
                           "source_size": original, "truncated": entry["truncated"],
                           "sha256_scope": entry["sha256_scope"], "collector": collection_name}
            if len(selected) >= 32 or selected_bytes+size > 4*1024*1024:
                omitted.append({**observation, "reason": "bounded diagnostic text selection",
                                "preserved_in_authenticated_input": True})
                continue
            selected.append(member)
            selected_bytes += size
            receipts.append(observation)
        require(type(collection.get("retained_bytes")) is int and
                collection["retained_bytes"] == retained_total, "native crash collection total differs")
    return selected, {"files": receipts, "selected_file_count": len(selected),
                      "selected_bytes": selected_bytes, "omitted": omitted,
                      "limits": {"files": 32, "total_bytes": 4*1024*1024, "file_bytes": 1024*1024},
                      "scope": "Collector-authenticated native crash text only; no profiles/resources/dumps",
                      "qualification_status_unchanged": True}

def graphical_diagnostic_members(inventory):
    """Select only public display receipts/logs; never private WM profiles."""
    names, counts = [], {}
    for scope in ("startup-display", "campaign-display"):
        names += [scope + "/" + name for name in
                  ("graphical-session.json", "openbox-rc.xml", "window-manager.log", "command.log")
                  if scope + "/" + name in inventory]
        probes = sorted(name for name in inventory
                        if re.fullmatch(re.escape(scope) + r"/probe-[0-9]{3}\.log", name))
        chosen = sorted(set(probes[:8] + probes[-8:]))
        names += chosen
        counts[scope] = {"available_probe_logs": len(probes), "selected_probe_logs": len(chosen),
                         "selection": "first eight and last eight exact probe logs; full archive retained"}
    return names, counts


def main():
    core.END = time.monotonic() + 480
    core.PREFIX = "MHAC_COMPLETED_LANE_RECORD "
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(args.request.is_file() and args.request.stat().st_size <= 32768, "request missing or oversized")
    request = core.strict_json(args.request.read_bytes())
    expected, selected = validate_request(request)
    implementation = os.environ.get("EXPECTED_INSPECTOR_SHA", "")
    require(re.fullmatch("[0-9a-f]{40}", implementation), "immutable inspector source missing")
    actual = subprocess.check_output(["git", "-C", str(Path(__file__).resolve().parent), "rev-parse", "HEAD"],
                                     timeout=10).decode().strip()
    require(actual == implementation, "inspector checkout differs")
    core.TOKEN = os.environ.get("GH_TOKEN")
    require(isinstance(core.TOKEN, str) and core.TOKEN, "read-only API token missing")
    core.OUT = args.output.resolve()
    core.OUT.mkdir(parents=True, exist_ok=False)
    core.TEXT_EMITTED = 0
    core.RECORDS = []
    (core.OUT / "request.json").write_bytes(args.request.read_bytes())
    repository = core.api_json("", "repository.json")
    require(repository.get("full_name") == core.REPOSITORY and repository.get("id") == expected["repository_id"],
            "live repository differs")
    run = core.api_json("/actions/runs/" + str(expected["run_id"]), "run.json")
    require(run.get("id") == expected["run_id"] and run.get("head_sha") == expected["head_sha"] and
            run.get("head_commit", {}).get("tree_id") == expected["head_tree"] and
            run.get("event") == "pull_request" and run.get("run_attempt") == expected["run_attempt"] and
            run.get("path") == ".github/workflows/vst-independent-hosts-request.yml" and
            run.get("status") in {"in_progress", "completed"}, "live source/run scope differs")
    require((run["status"] == "in_progress" and run.get("conclusion") is None) or
            (run["status"] == "completed" and run.get("conclusion") in TERMINAL),
            "aggregate observed state is contradictory")
    referenced = run.get("referenced_workflows")
    require(isinstance(referenced, list) and len(referenced) == 1 and
            referenced[0].get("sha") == expected["called_workflow_sha"] and
            referenced[0].get("path") == core.REPOSITORY + "/.github/workflows/vst-independent-hosts.yml@" +
            expected["called_workflow_sha"], "actual called workflow identity differs")
    path = ".github/workflows/vst-independent-hosts.yml"
    head_workflow = core.content_at(path, expected["head_sha"], "head-workflow.yml")
    called_workflow = core.content_at(path, expected["called_workflow_sha"], "called-workflow.yml")
    require(head_workflow == called_workflow and core.git_blob_sha1(head_workflow) == expected["called_workflow_blob"],
            "actual called workflow bytes differ from reviewed source")
    jobs = core.api_json("/actions/runs/" + str(expected["run_id"]) + "/jobs?filter=latest&per_page=100", "jobs.json")
    observations = verify_job_inventory(jobs, request)
    result = {"schema_version": 1, "scope": request["scope"], "diagnostic_status": "FAIL",
              "inspector_sha": implementation, "target_run_id": expected["run_id"],
              "target_head_sha": expected["head_sha"], "target_head_tree": expected["head_tree"],
              "aggregate_run_observation": {"status": run["status"], "conclusion": run.get("conclusion"),
                                            "final_campaign_assessment": False},
              "reviewed_job_observations": observations, "selected_job_id": selected["job_id"],
              "selected_job_conclusion": selected["conclusion"], "artifact_id": selected["artifact_id"],
              "qualification_credit": False, "promotion_authorized": False,
              "uninspected_lane_count": 3}
    lane = selected["host"] + ("-linux" if selected["platform"] == "linux-x86_64" else "-windows")
    log = core.signed_download("/actions/jobs/" + str(selected["job_id"]) + "/logs", core.MAX_JOB_LOG)
    (core.OUT / "selected-job.log").write_bytes(log)
    result["actual_job_log"] = {"byte_size": len(log), "sha256": core.sha256(log),
                                **core.inspect_job_log(log, expected["test_suite_counts"])}
    core.preserve_text(lane, "job.log", log)
    metadata = core.api_json("/actions/artifacts/" + str(selected["artifact_id"]), "artifact.json")
    producer = metadata.get("workflow_run", {})
    require(metadata.get("id") == selected["artifact_id"] and metadata.get("name") == selected["artifact_name"] and
            metadata.get("size_in_bytes") == selected["size_in_bytes"] and metadata.get("expired") is False and
            metadata.get("digest") == "sha256:" + selected["sha256"] and
            producer.get("id") == expected["run_id"] and producer.get("head_sha") == expected["head_sha"] and
            producer.get("repository_id") == expected["repository_id"] and
            producer.get("head_repository_id") == expected["repository_id"], "live artifact identity differs")
    raw = core.signed_download("/actions/artifacts/" + str(selected["artifact_id"]) + "/zip", selected["size_in_bytes"] + 1)
    require(len(raw) == selected["size_in_bytes"] and core.sha256(raw) == selected["sha256"],
            "selected archive bytes differ")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        inventory = core.validate_archive(archive)
        (core.OUT / "authenticated-input.zip").write_bytes(raw)
        result["authenticated_archive"] = {"byte_size": len(raw), "sha256": core.sha256(raw), "members": inventory}
        result["selected_text"] = []
        # Preserve exact bounded diagnostics before interpreting campaign/audit outcomes.
        text_members = selected_members(selected["case_ids"])
        if expected["campaign_sequence"] in (10, 11) and selected["platform"] == "linux-x86_64":
            graphical_members, probe_selection = graphical_diagnostic_members(inventory)
            text_members += graphical_members
            result["graphical_diagnostic_selection"] = probe_selection
            result["graphical_environment_qualification_credit"] = False
        if selected["host"] == "bespoke":
            crash_members, crash_selection = native_crash_diagnostic_members(
                archive, inventory, selected["case_ids"], selected["platform"])
            text_members = crash_members + text_members  # Give adverse native text priority within stdout bounds.
            result["native_crash_diagnostic_selection"] = crash_selection
        for member in text_members:
            if member in inventory:
                item = core.preserve_text(lane, member, core.read_member(archive, member))
                if item:
                    result["selected_text"].append(item)
        if "host-build.log" in inventory:
            item = core.preserve_text(lane, "host-build.log", core.read_member(archive, "host-build.log"), tail=True)
            if item:
                result["selected_text"].append(item)
        def receipt(member):
            require(member in inventory, "required diagnostic receipt missing: " + member)
            value = core.strict_json(core.read_member(archive, member))
            require(isinstance(value, dict), "diagnostic receipt root invalid")
            return value
        infrastructure = receipt("infrastructure.json")
        require(infrastructure.get("status") == "PASS" and
                infrastructure.get("infrastructure_sha") == expected["head_sha"] and
                infrastructure.get("infrastructure_tree") == expected["head_tree"] and
                infrastructure.get("github_workflow_sha") == expected["called_workflow_sha"] and
                infrastructure.get("checkout_workflow_sha256") == core.sha256(head_workflow),
                "actual infrastructure receipt differs")
        build, campaign = receipt("host-build.json"), receipt("campaign/campaign.json")
        require(build.get("host") == selected["host"] and campaign.get("host") == selected["host"] and
                campaign.get("platform") == selected["platform"] and
                campaign.get("sequence") == expected["campaign_sequence"] and
                campaign.get("promotion_authorized") is False, "selected campaign identity/scope differs")
        rows = campaign.get("cases", [])
        require(isinstance(rows, list) and len(rows) <= len(selected["case_ids"]) and
                all(isinstance(row, dict) and row.get("case_id") in selected["case_ids"] for row in rows) and
                len({row["case_id"] for row in rows}) == len(rows), "unexpected/substituted case in diagnostic")
        if expected["campaign_sequence"] in (10, 11) and selected["platform"] == "linux-x86_64":
            result["observed_graphical_environment"] = {}
            for scope in ("startup-display", "campaign-display"):
                member = scope + "/graphical-session.json"
                if member in inventory:
                    value = receipt(member)
                    require(value.get("qualification_credit") is False and value.get("promotion_authorized") is False,
                            "display facility receipt claims module/promotion credit")
                    result["observed_graphical_environment"][scope] = {
                        "member": member, "sha256": inventory[member]["sha256"],
                        "status": value.get("status"), "environment_status": value.get("environment_status"),
                        "readiness": value.get("readiness"), "subreaper": value.get("subreaper"),
                        "cleanup": value.get("cleanup"), "descendant_cleanup": value.get("descendant_cleanup"),
                        "qualification_credit": False,
                        "scope": "Authenticated raw environment observations; no independent native editor credit."}
                else:
                    result["observed_graphical_environment"][scope] = {
                        "status": "MISSING", "qualification_credit": False,
                        "reason": "No graphical-session receipt in the selected completed artifact."}
        result["observed_host_build_status"] = build.get("status")
        result["observed_module_campaign"] = campaign
        result["case_diagnostics"] = {}
        for case in selected["case_ids"]:
            member = "campaign/" + case + "/result.json"
            if member in inventory:
                value = receipt(member)
                require(value.get("case_id") == case and value.get("host") == selected["host"] and
                        value.get("platform") == selected["platform"] and value.get("promotion_authorized") is False,
                        "case diagnostic identity/scope differs")
                result["case_diagnostics"][case] = {"status": value.get("status"), "reason": value.get("reason"),
                                                    "phases": {key: {"status": phase.get("status"),
                                                                     "returncode": phase.get("process", {}).get("returncode"),
                                                                     "timed_out": phase.get("process", {}).get("timed_out")}
                                                               for key, phase in value.get("phases", {}).items()}}
        if expected["campaign_sequence"] == 9 and selected["host"] == "element":
            from audit_element_campaign9 import audit_element_campaign9
            audit = audit_element_campaign9(archive, platform=selected["platform"],
                                           infrastructure_sha=expected["head_sha"],
                                           campaign_sequence=expected["campaign_sequence"])
            core.write_json(core.OUT / "independent-element-audit.json", audit)
            core.record({"type": "independent_element_audit", "lane": lane, "audit": audit})
            result["independent_audit_status"] = audit.get("audit_consistency_status")
            # Diagnostic success only means authenticated data were retained.
            # A failed or incomplete independent audit remains adverse evidence.
        elif expected["campaign_sequence"] == 9 and selected["host"] == "bespoke":
            from audit_bespoke_campaign9 import audit_bespoke_campaign9
            audit = audit_bespoke_campaign9(archive, platform=selected["platform"],
                                           infrastructure_sha=expected["head_sha"],
                                           campaign_sequence=expected["campaign_sequence"],
                                           export_native_projects=selected["platform"] == "windows-x64")
            core.write_json(core.OUT / "independent-bespoke-audit.json", audit)
            core.record({"type": "independent_bespoke_audit", "lane": lane, "audit": audit})
            result["independent_audit_status"] = audit.get("audit_consistency_status")
            # Explicit bounded native-project export is archived evidence; neither
            # export nor diagnostic consistency grants promotion or stock-host credit.
        elif expected["campaign_sequence"] == 10 and selected["host"] == "element":
            from audit_element_campaign10 import audit_element_campaign10
            audit = audit_element_campaign10(archive, platform=selected["platform"],
                                            infrastructure_sha=expected["head_sha"],
                                            campaign_sequence=expected["campaign_sequence"],
                                            export_native_projects=selected.get("export_native_projects", False))
            core.write_json(core.OUT / "independent-element-audit.json", audit)
            core.record({"type": "independent_element_audit", "lane": lane, "audit": audit})
            result["independent_audit_status"] = audit.get("audit_consistency_status")
        elif expected["campaign_sequence"] == 10 and selected["host"] == "bespoke":
            from audit_bespoke_campaign10 import audit_bespoke_campaign10
            audit = audit_bespoke_campaign10(archive, platform=selected["platform"],
                                            infrastructure_sha=expected["head_sha"],
                                            campaign_sequence=expected["campaign_sequence"],
                                            export_native_projects=selected.get("export_native_projects", False))
            core.write_json(core.OUT / "independent-bespoke-audit.json", audit)
            core.record({"type": "independent_bespoke_audit", "lane": lane, "audit": audit})
            result["independent_audit_status"] = audit.get("audit_consistency_status")
        elif expected["campaign_sequence"] == 11:
            result["independent_audit_status"] = "NOT_RUN"
            result["independent_audit_reason"] = (
                "Campaign 11 raw diagnostics only. Its additive LOGOS/ARTICULUM fixtures require separately "
                "reviewed source-bound auditors; campaign 9/10 readers are not applied to the new target.")
        else:
            raise ValueError("No reviewed source-bound auditor for this requested campaign")
        result["diagnostic_status"] = "PASS"
    core.write_json(core.OUT / "diagnostic-summary.json", result)
    core.record({"type": "completed_lane_summary", "summary": result})
    return 0

if __name__ == "__main__":
    nonce = uuid.uuid4().hex
    print("::stop-commands::" + nonce, flush=True)
    try:
        raise SystemExit(main())
    except Exception as error:
        failure = {"type": "completed_lane_error", "diagnostic_status": "FAIL",
                   "error": type(error).__name__ + ": " + str(error)[:2000],
                   "qualification_credit": False, "promotion_authorized": False}
        if core.OUT is not None:
            core.write_json(core.OUT / "diagnostic-error.json", failure)
        core.record(failure)
        raise SystemExit(1)
    finally:
        print("::" + nonce + "::", flush=True)
