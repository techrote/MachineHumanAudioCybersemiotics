#!/usr/bin/env python3
"""Exact campaign-010 Element evidence audit; prior auditors remain immutable.

This reader inspects authenticated ZIP members, never executes the archive, and
does not grant independent qualification or promotion. Native case outcomes,
reader consistency, graphical-facility evidence and owner acceptance are separate.
"""
from __future__ import annotations

import base64
import copy
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import re
from typing import Any
import zipfile

import audit_element_campaign9 as prior

frozen = prior.frozen
need = frozen.need
digest = frozen.digest
finite_number = frozen.finite_number
ppath = prior.ppath
case_root = prior.case_root
specimen_member = prior.specimen_member
check_process = prior.check_process
verify_case_receipt = prior.verify_case_receipt
bind_positive_acquisition = prior.bind_positive_acquisition
poly_plugin = prior.poly_plugin
poly_topology = prior.poly_topology
poly_audio = prior.poly_audio
poly_editor = prior.poly_editor
poly_native_state = prior.poly_native_state

TARGET_INFRASTRUCTURE_SHA = "ed2d6f75b0df701eb6e62a16d383e5741436349f"
TARGET_INFRASTRUCTURE_TREE = "b4c12585e1d3d6dcea7cce8d4a126c2f3394e000"
PRIOR_AUDITOR_BLOB = "d56e4ef082d6cc837c485baa062c5aea46077c34"
ORIGINAL_SETUP = "one_silent_processing_block"
NATIVE_INITIAL_SETUP = "one_silent_processing_block_with_native_initial_midi"
DECLARED_INITIAL_MIDI = {
    "element": [],
    "bespoke": [{"sample_offset": 0, "bytes": [208, 63]} for _ in range(17)],
}
POLY_SCOPE = dict(prior.POLY_SCOPE)
PENDING = "CORE_COMPLETE_EDITOR_PENDING"
PENDING_ERROR = ("Incomplete host phase: core observations preserved; "
                 "editor lifecycle and cleanup pending")
POLY_CAMPAIGN9_WINDOWS_MAIN_SHA256 = "a3600a14f681611274a8d90bdb3c43fc8f5f72bcedfccac058ea40f87a436a9e"

HOST_EXPECTATIONS = json.loads(r'''{
  "windows-x64": {
    "source_sha": "b6d9373ddbadc5f1da3ccb3479c4b20ff23707ac",
    "source_tree": "43549483a09e5cd925e7aeeaeb6d2ad134c92164",
    "dependencies": {
      "deps/clap-juce-extensions": {
        "sha": "645ed2fd0949d36639e3d63333f26136df6df769",
        "tree": "b6806d8524179195772e9b50f9c4818fd1991c2e",
        "url": "https://github.com/free-audio/clap-juce-extensions"
      },
      "deps/clap-juce-extensions/clap-libs/clap": {
        "sha": "df8f16c69ba1c1a15fb105f0c5a2e5b9ac6be742",
        "tree": "28a5b3866a672b1d8fbe5ea5ef028d0a57e21714",
        "url": "https://github.com/free-audio/clap.git"
      },
      "deps/clap-juce-extensions/clap-libs/clap-helpers": {
        "sha": "7b53a685e11465154b4ccba3065224dbcbf8a893",
        "tree": "7ac36fb7fadcb406f447809e852b8cb1ffe20f96",
        "url": "https://github.com/free-audio/clap-helpers.git"
      },
      "juce": {
        "sha": "7c9d3783b127263d72bb65fe0a7e2dc8a02a7ac2",
        "tree": "6d56aa6aa551eaa574cb40bc15dc8c820dd6bfeb",
        "url": "https://github.com/juce-framework/JUCE.git"
      },
      "sol2": {
        "sha": "c1f95a773c6f8f4fde8ca3efe872e7286afe4444",
        "tree": "34a10d6b127f4afc914c1049e6250718fdf1d6bb",
        "url": "https://github.com/ThePhD/sol2.git"
      }
    },
    "adapter_files": {
      "README.md": "067f5e9e802b08b72531b1561087e269bf0b500799687cf00c7fbe6f615a1daf",
      "build.py": "fd4d67cf99980a58f9f5b5c4e13f4591a1184cc2b35fc34221e0dc643b7ac74e",
      "inject.cmake": "f7cb270bce79a6710a4a4cbdd4f3e1d240f13fceea18849cdc737178a4b6b841",
      "main.cpp": "b38cad9860d450bde43f39a5bfb8623c40b27cd439df0f5d9b009446d5192176",
      "target.cmake": "d6ae2c59253b668e4ba228d35a9cb969ad64d2386eec253253cbf39b640b2a89"
    },
    "generated_overrides": {
      "mhac-overrides\\datapath.cpp": "f09ba54bda377fde7cd2778e5d655e05ce58d8c6a65b724fd79a52938a85d23e",
      "mhac-overrides\\graphbuilder.cpp": "ebbff2d8683752f414362821cf47e82fdca1fd77fb2c01f0eddd80edc1366a8b",
      "mhac-overrides\\graphmanager.cpp": "d89c453b48039706c33c39975312c5b32a62158e9a9778cc46a40e318cf273f7"
    },
    "adapter_source_sha256": "ea543ce5897ad7ab9752c1f4f2cb60a46468262cd7cdc1110cf3af1251951898"
  },
  "linux-x86_64": {
    "source_sha": "b6d9373ddbadc5f1da3ccb3479c4b20ff23707ac",
    "source_tree": "43549483a09e5cd925e7aeeaeb6d2ad134c92164",
    "dependencies": {
      "deps/clap-juce-extensions": {
        "sha": "645ed2fd0949d36639e3d63333f26136df6df769",
        "tree": "b6806d8524179195772e9b50f9c4818fd1991c2e",
        "url": "https://github.com/free-audio/clap-juce-extensions"
      },
      "deps/clap-juce-extensions/clap-libs/clap": {
        "sha": "df8f16c69ba1c1a15fb105f0c5a2e5b9ac6be742",
        "tree": "28a5b3866a672b1d8fbe5ea5ef028d0a57e21714",
        "url": "https://github.com/free-audio/clap.git"
      },
      "deps/clap-juce-extensions/clap-libs/clap-helpers": {
        "sha": "7b53a685e11465154b4ccba3065224dbcbf8a893",
        "tree": "7ac36fb7fadcb406f447809e852b8cb1ffe20f96",
        "url": "https://github.com/free-audio/clap-helpers.git"
      },
      "juce": {
        "sha": "7c9d3783b127263d72bb65fe0a7e2dc8a02a7ac2",
        "tree": "6d56aa6aa551eaa574cb40bc15dc8c820dd6bfeb",
        "url": "https://github.com/juce-framework/JUCE.git"
      },
      "sol2": {
        "sha": "c1f95a773c6f8f4fde8ca3efe872e7286afe4444",
        "tree": "34a10d6b127f4afc914c1049e6250718fdf1d6bb",
        "url": "https://github.com/ThePhD/sol2.git"
      }
    },
    "adapter_files": {
      "README.md": "067f5e9e802b08b72531b1561087e269bf0b500799687cf00c7fbe6f615a1daf",
      "build.py": "fd4d67cf99980a58f9f5b5c4e13f4591a1184cc2b35fc34221e0dc643b7ac74e",
      "inject.cmake": "be87ffd89860cc8822c73615b8f0eac184aa36ade552178f27dba84b7fc2cf33",
      "main.cpp": "b20faef179efb308611042426eb47dabfefc6904cfd448d9c96d4b0e5c77a102",
      "target.cmake": "9e8c82ebf560032b62dfe75cdca81bf16db768f538696700bf5a34ec7cafbfbd"
    },
    "generated_overrides": {
      "mhac-overrides/datapath.cpp": "01c288b9152c309c159e5a0feffad0b248f644a16e29fcdc5dd752ec673575e2",
      "mhac-overrides/graphbuilder.cpp": "ef7706483ee137eb38b751c4c30ebddcbecc44c05e208253bb5fd2f1e1887d07",
      "mhac-overrides/graphmanager.cpp": "02b1dc87665499cdf31fcc642249f672deac55ace06708f488587b99b0d05adf"
    },
    "adapter_source_sha256": "2fc2ef643bda209ef74f3d53ecc56b8ae852c9da584c0cb736cf7667e99ae4d1"
  }
}''')

NEW_SETUP_RATIONALE = "This separate active-save scenario preserves the original zero-MIDI case. The pinned Bespoke VSTPlugin initializes 17 modulation slots with channel pressure 63 at offset 0; campaign 9 observed 17 actual setup input messages but did not record their bytes. This scenario requires the new native observer to confirm the exact source-derived ordered bytes, with no suppression, hidden warmup or parameter reapplication. Element explicitly declares and must observe no setup MIDI. Both hosts must verify restored parameters before any callback, then perform exactly one silent audio-input block before the separate primary render. POLYPHONEME serializes authored/default state and parameters, not transient voices or cursors."

EXPECTED_POLY = {}
for _platform, _old in prior.EXPECTED_POLY.items():
    _new = copy.deepcopy(_old)
    _new["case_id"] = _old["case_id"].removesuffix("-active-state") + "-native-initial-midi"
    _new["state_setup"] = NATIVE_INITIAL_SETUP
    _new["state_setup_rationale"] = NEW_SETUP_RATIONALE
    _new["state_setup_midi_by_host"] = copy.deepcopy(DECLARED_INITIAL_MIDI)
    EXPECTED_POLY[_platform] = [_old, _new]


def strict_json_equal(actual, expected):
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return set(actual) == set(expected) and all(
            strict_json_equal(actual[key], value) for key, value in expected.items())
    if isinstance(expected, list):
        return len(actual) == len(expected) and all(
            strict_json_equal(a, b) for a, b in zip(actual, expected))
    return actual == expected


def verify_runtime_fixture(case, expected):
    for key, value in expected.items():
        need(strict_json_equal(case.get(key), value),
             "Runtime case differs from exact reviewed fixture: " + key)


def prior_source_receipts():
    path = Path(prior.__file__)
    need(path.stat().st_size <= 128 * 1024, "Prior auditor source exceeds bound")
    data = path.read_bytes()
    identity = hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()
    need(identity == PRIOR_AUDITOR_BLOB, "Frozen campaign-009 reader changed")
    return {"campaign009": {"git_blob": identity, "sha256": digest(data), "byte_size": len(data)},
            "campaign007_008": prior.frozen_source_receipt()}


def completion_kind(report):
    """A persisted core checkpoint must never masquerade as phase completion."""
    status, stage = report.get("status"), report.get("completion_state")
    if status == "PASS":
        need(stage == "COMPLETE" and "error" not in report,
             "Native PASS lacks completed editor/cleanup or retains an error")
        return "COMPLETE"
    need(status in ("FAIL", "BLOCKED"), "Unknown native phase status")
    if stage == PENDING:
        need(status == "FAIL" and report.get("error") == PENDING_ERROR,
             "Incomplete checkpoint changed its explicit failure status/reason")
        return PENDING
    need(stage is None, "Adverse native report claims an unknown or completed phase")
    return "EARLY_REFUSAL"


def poly_setup(reader, base: str, root, scope: str, report: dict[str, Any],
               case: dict[str, Any], phase: str, platform: str) -> dict[str, Any]:
    setup = report["state_setup"]
    timing = "before_native_save" if phase == "save" else "after_native_restore_and_parameter_verification"
    need(setup.get("mode") == case.get("state_setup") and
         setup["mode"] in (ORIGINAL_SETUP, NATIVE_INITIAL_SETUP) and
         setup.get("order") == frozen.ORDERS[phase] and setup.get("timing") == timing,
         "Declared setup/save/render ordering differs")
    need(type(setup.get("native_process_calls_before")) is int and
         type(setup.get("native_process_calls_after")) is int and
         setup["native_process_calls_before"] == 0 and setup["native_process_calls_after"] == 1,
         "Setup did not follow initial/restored parameters as the first actual callback")
    observed = frozen.parameter_observation(setup["parameters_before"], case)
    need(observed["configured_values_match"], "Parameters differ before any setup callback")
    need(finite_number(setup.get("input_peak")) and setup["input_peak"] == 0 and
         type(setup.get("midi_event_count")) is int and setup["midi_event_count"] == 0 and
         type(setup.get("stimulus_parameter_event_count")) is int and setup["stimulus_parameter_event_count"] == 0,
         "Setup contains undeclared or incorrectly typed stimuli")
    if setup["mode"] == NATIVE_INITIAL_SETUP:
        need(type(setup.get("native_input_midi_total_count")) is int and
             setup["native_input_midi_total_count"] == 0,
             "Element setup lacks its actual empty-input counter")
        need(strict_json_equal(case.get("state_setup_midi_by_host"), DECLARED_INITIAL_MIDI),
             "Different explicitly reviewed host-initialization sequence")
        need(setup.get("native_input_midi_messages") == [] and
             setup.get("native_input_midi_overflow") is False,
             "Observed Element setup is nonempty, missing or truncated")
    else:
        need("state_setup_midi_by_host" not in case and
             "native_input_midi_total_count" not in setup and
             "native_input_midi_messages" not in setup and
             "native_input_midi_overflow" not in setup,
             "Original strict-zero scenario acquired undeclared initialization policy")
    measured, _ = poly_audio(reader, base, root, scope, setup["audio"], platform, 256, 1, 0)
    need(measured["rms"] == 0 and measured["peak"] == 0, "Setup output is not exactly silent")
    return {"mode": setup["mode"], "timing": timing, "order": setup["order"],
            "parameters_before_any_callback": observed,
            "native_process_calls_before": 0, "native_process_calls_after": 1,
            "midi_event_count": 0, "stimulus_parameter_event_count": 0,
            **({"native_input_midi_total_count": setup["native_input_midi_total_count"],
                "native_input_midi_messages": setup["native_input_midi_messages"],
                "native_input_midi_overflow": setup["native_input_midi_overflow"]}
               if setup["mode"] == NATIVE_INITIAL_SETUP else {}),
            "independently_measured_audio": measured}


def poly_core(reader, base, root, phase, report, case, expected, receipt, platform,
              output, *, common_acceptance):
    parameters = poly_plugin(report, case, platform)
    output["parameters"] = parameters
    need(parameters["configured_values_match"], "Initial/freshly restored parameters differ")
    need(report.get("topology") == poly_topology(), "Actual native routing differs from the source-reviewed graph")
    need(report.get("parameter_observation_phase") == "before_render", "Parameter observation timing differs")
    need(ppath(report["native_session_path"], platform) == root / "audition.els",
         "Native session path differs")
    for key in expected["required_checks"]:
        need(report["checks"][key]["status"] == "PASS" and
             (not common_acceptance or receipt["checks"][key] == "PASS"),
             "Required native/common gate is not PASS: " + key)
    output["state_setup"] = poly_setup(reader, base, root, phase, report, case, phase, platform)
    measured, samples = poly_audio(reader, base, root, phase, report["audio"], platform, 96000, 375, 6)
    output["independently_measured_primary_audio"] = measured
    need(measured["rms"] >= expected["expected"]["rms_min"] and
         measured["peak"] <= expected["expected"]["peak_max"], "Measured specimen violates case-specific bounds")
    if common_acceptance:
        for key in ("frames", "channels", "sample_rate", "finite", "sha256"):
            need(receipt["measured_audio"].get(key) == measured[key], "Common specimen receipt differs: " + key)
    final = frozen.parameter_observation(report["post_render_plugin"]["parameters"], case)
    wanted = {p["id"]: p["value"] for p in case["parameters"]}
    for event in case["stimuli"]:
        if event["type"] == "parameter":
            wanted[event["id"]] = event["value"]
    need(all(abs(p["value"] - wanted[p["id"]]) <= case["expected"]["parameter_tolerance"]
             for p in final["observed"]), "Observed final gain automation differs")
    output["post_render_parameters"] = final["observed"]
    evidence = report["evidence"]
    need(evidence.get("host_source_sha") == HOST_EXPECTATIONS[platform]["source_sha"] and
         evidence.get("native_engine") == "element::GraphNode::render" and
         evidence.get("graph_enabled") is True and evidence.get("node_enabled") is True and
         evidence.get("node_bypassed") is False and evidence.get("plugin_suspended") is False and
         evidence.get("physical_audio_device") is False and evidence.get("stock_application") is False,
         "Actual native graph/enabled/bypass scope differs")
    return samples


def poly_phase(reader, base, phase, expected, result, host, platform, nonces, output):
    case = reader.json(base + "/" + phase + "/case.json")
    report = reader.json(base + "/" + phase + "/adapter.json")
    receipt = result["phases"][phase]
    output.update({"reported_status": receipt.get("status"), "native_status": report.get("status"),
                   "native_error": report.get("error"), "native_checks": report.get("checks"),
                   "completion_state": report.get("completion_state"),
                   "parameter_mismatch": report.get("parameter_mismatch"),
                   "observed_plugin": report.get("plugin"), "topology": report.get("topology"),
                   "process": receipt.get("process"), "invocation_id": report.get("invocation_id")})
    verify_runtime_fixture(case, expected)
    frozen.verify_envelope(report, case, phase, nonces)
    root = case_root(case, platform)
    output["positive_acquisition_path_binding"] = bind_positive_acquisition(case, result, expected, platform)
    need(ppath(receipt["isolation_root"], platform) == root / phase / "isolated",
         "Settings isolation is not specific to this fresh phase")
    native_status = report.get("status")
    completion = completion_kind(report)
    check_process(receipt["process"], phase, root, phase, host, platform,
                  0 if native_status == "PASS" else 1)
    if native_status != "PASS":
        need(result.get("status") != "PASS" and receipt.get("status") != "PASS" and
             isinstance(report.get("error"), str) and report["error"] and
             any(isinstance(value, dict) and value.get("status") in ("FAIL", "BLOCKED")
                 for value in report.get("checks", {}).values()),
             "Adverse native phase lacks a retained diagnostic or was promoted")
        output["adverse_native_phase_preserved"] = True
        output["functional_observations_complete"] = False
        if completion == PENDING:
            partial = {}
            poly_core(reader, base, root, phase, report, case, expected, receipt,
                      platform, partial, common_acceptance=False)
            output["independently_checked_pending_core_observations"] = partial
            output["editor_and_cleanup_completed"] = False
        elif isinstance(report.get("audio"), dict) and isinstance(report["audio"].get("wav_path"), str):
            member = specimen_member(base, root, phase, report["audio"]["wav_path"], platform)
            measured, _ = frozen.parse_float_wav(reader.read(member, 8 * 1024 * 1024))
            output["partial_audio_after_adverse_phase"] = {"member": member, **measured}
        return None
    need(receipt.get("status") == "PASS", "Native PASS was rejected by the common validator")
    samples = poly_core(reader, base, root, phase, report, case, expected, receipt,
                        platform, output, common_acceptance=True)
    output["editor"] = poly_editor(reader, base, root, phase, report, platform)
    need(receipt["checks"].get("editor") == "BLOCKED", "Common receipt hid custom-editor limitation")
    output["functional_observations_complete"] = True
    output["editor_and_cleanup_completed"] = True
    return samples


def poly_control(reader, base: str, kind: str, expected: dict[str, Any],
                 positive_case: dict[str, Any], result: dict[str, Any],
                 host: dict[str, Any], platform: str, nonces: set[str],
                 output: dict[str, Any]) -> None:
    scope = "negative/" + kind
    case = reader.json(base + "/" + scope + "/case.json")
    report = reader.json(base + "/" + scope + "/adapter.json")
    receipt = result["negative_controls"][kind]
    root = case_root(positive_case, platform)
    directory = root.joinpath(*scope.split("/"))
    stage, diagnostic, phase = frozen.REFUSALS[kind]
    output.update({"native_status": report.get("status"), "native_error": report.get("error"),
                   "native_checks": report.get("checks"), "reported_control_status": receipt.get("status"),
                   "process": receipt.get("process"), "invocation_id": report.get("invocation_id")})
    mutation = copy.deepcopy(positive_case)
    mutation["invocation_id"] = case.get("invocation_id")
    mutation["native_session_path"] = str(directory / "negative.els")
    if kind == "missing-module":
        mutation["module_path"] = str(directory / "does-not-exist.vst3")
    elif kind == "wrong-class":
        mutation["plugin"]["class_id"] = "0" * 32
    elif kind == "no-signal":
        mutation["stimuli"] = []
        mutation["input_signal"] = {"type": "silence", "amplitude": 0}
    need(strict_json_equal(case, mutation), "Negative control changed more than its declared stimulus/identity/state")
    completion = completion_kind(report)
    need(completion == "EARLY_REFUSAL", "Negative control unexpectedly reached or completed the editor checkpoint")
    frozen.verify_envelope(report, case, phase, nonces)
    check_process(receipt["process"], phase, root, scope, host, platform, 1)
    need(report.get("status") == "FAIL" and report.get("error") == diagnostic and
         report["checks"][stage]["status"] in ("FAIL", "BLOCKED") and
         report["checks"]["processing"]["status"] != "PASS", "Control lacked its exact intended native refusal")
    prior = () if kind == "missing-module" else ("discovery",) if kind in ("wrong-class", "malformed-state") else ("discovery", "identity")
    need(all(report["checks"][name]["status"] == "PASS" for name in prior),
         "Control failed before its intended rejection stage")
    need(receipt.get("status") == "PASS" and receipt.get("actual_refusal_status") == "FAIL" and
         receipt.get("expected_rejection_check") == stage and receipt.get("reason") == diagnostic,
         "Common control receipt promoted an unrelated failure")
    need(ppath(receipt["isolation_root"], platform) == directory / "isolated",
         "Control settings were not isolated from the positive phases")
    log = reader.read(base + "/" + scope + "/process.log", 256 * 1024)
    need(diagnostic.encode("utf-8") in log, "Native refusal diagnostic is absent from actual process log")
    output["process_log_sha256"] = digest(log)
    if kind == "malformed-state":
        malformed = reader.read(base + "/" + scope + "/negative.els", 1024)
        need(malformed == b"MHAC deliberately malformed native state\x00\xff",
             "Malformed native-state fixture differs")
        output["malformed_state_sha256"] = digest(malformed)
    elif kind == "no-signal":
        parameters = poly_plugin(report, case, platform)
        need(parameters["configured_values_match"], "No-signal control changed initial parameters")
        output["parameters"] = parameters
        output["state_setup"] = poly_setup(reader, base, root, scope, report, case, "save", platform)
        measured, _ = poly_audio(reader, base, root, scope, report["audio"], platform, 96000, 375, 0)
        need(measured["rms"] == 0 and measured["peak"] == 0, "No-signal control did not produce an actual silent specimen")
        output["independently_measured_refused_audio"] = measured
    output["intended_refusal_observed"] = True


def poly_case(reader, expected: dict[str, Any], row: dict[str, Any], host: dict[str, Any],
              platform: str, nonces: set[str]) -> dict[str, Any]:
    case_id = expected["case_id"]
    base = "campaign/" + case_id
    item: dict[str, Any] = {"case_id": case_id, "case_group": ("original_strict_zero_poly" if expected["state_setup"] == ORIGINAL_SETUP
                                          else "additive_native_initial_midi_poly"),
                           "coverage": dict(POLY_SCOPE), "phases": {}, "negative_controls": {},
                           "failures": [], "functional_observations_complete": False}
    errors = item["failures"]
    result: dict[str, Any] = {}
    try:
        result = reader.json(base + "/result.json")
        item.update({"reported_status": result.get("status"), "reported_reason": result.get("reason"),
                     "reported_qualification_scope": result.get("qualification_scope")})
        need(result.get("status") in ("PASS", "FAIL", "BLOCKED"), "Unexpected additive case status")
        verify_case_receipt(result, expected, row, host, platform)
        item["acquisition_receipt_matches_exact_source_and_distribution"] = True
    except Exception as error:
        errors.append("case receipt: " + type(error).__name__ + ": " + str(error)[:1200])
    samples = {}
    phases = result.get("phases", {})
    try:
        need(isinstance(phases, dict) and set(phases) in ({"save"}, {"save", "restore"}),
             "Missing or unexpected actual phase inventory")
    except Exception as error:
        errors.append("phase inventory: " + type(error).__name__ + ": " + str(error)[:1200])
    for phase in ("save", "restore"):
        phase_output: dict[str, Any] = {}
        item["phases"][phase] = phase_output
        if phase not in phases:
            phase_output.update({"audit_consistency_status": "BLOCKED", "native_status": "NOT_RUN",
                                 "reason": "No phase receipt; earlier hosting failure retained without restore credit."})
            if result.get("status") == "PASS":
                errors.append(phase + ": PASS case has no actual phase receipt")
            continue
        try:
            value = poly_phase(reader, base, phase, expected, result, host, platform, nonces, phase_output)
            if value is not None:
                samples[phase] = value
            phase_output["audit_consistency_status"] = "PASS"
        except Exception as error:
            phase_output["audit_consistency_status"] = "FAIL"
            phase_output["audit_error"] = type(error).__name__ + ": " + str(error)[:1200]
            errors.append(phase + ": " + phase_output["audit_error"])
    try:
        if "save" in samples:
            save_case = reader.json(base + "/save/case.json")
            root = case_root(save_case, platform)
            item["native_saved_state"] = poly_native_state(reader, base, expected, result, "restore" in samples)
        if set(samples) == {"save", "restore"}:
            restore_case = reader.json(base + "/restore/case.json")
            need(case_root(restore_case, platform) == root, "Fresh process selected another project")
            verify_runtime_fixture(restore_case, expected)
            need(phases["save"]["process"]["pid"] != phases["restore"]["process"]["pid"],
                 "Native save/restore did not use separate process IDs")
            a, b = samples["save"], samples["restore"]
            maximum = max((abs(x - y) for x, y in zip(a, b)), default=0.0)
            same_count = len(a) == len(b)
            comparison = {"same_sample_count": same_count, "max_absolute_difference": maximum,
                          "exact_float_samples_equal": same_count and a == b,
                          "within_fixture_tolerance": same_count and maximum <= expected["expected"]["audio_abs_tolerance"],
                          "cross_platform_bit_identity_required": False}
            item["independent_save_restore_audio_comparison"] = comparison
            if comparison["within_fixture_tolerance"]:
                need(result["fresh_process_state"].get("status") == "PASS" and
                     result["fresh_process_state"].get("maximum_sample_delta") == maximum,
                     "Common fresh-state comparison differs")
                need(set(result.get("negative_controls", {})) == set(frozen.REFUSALS),
                     "Complete positive baseline lacks four deliberate controls")
                for kind in frozen.REFUSALS:
                    control: dict[str, Any] = {}
                    item["negative_controls"][kind] = control
                    try:
                        poly_control(reader, base, kind, expected, save_case, result, host, platform, nonces, control)
                        control["audit_consistency_status"] = "PASS"
                    except Exception as error:
                        control["audit_consistency_status"] = "FAIL"
                        control["audit_error"] = type(error).__name__ + ": " + str(error)[:1200]
                        errors.append(kind + ": " + control["audit_error"])
                item["functional_observations_complete"] = not errors
                if item["functional_observations_complete"]:
                    need(result.get("status") == "PASS", "Complete observations conflict with common case outcome")
            else:
                need(result.get("status") == "FAIL" and not result.get("negative_controls"),
                     "Failed fresh-state audio comparison was promoted or given control credit")
                item["adverse_fresh_state_comparison_preserved"] = True
        else:
            need(result.get("status") != "PASS" and not result.get("negative_controls"),
                 "Incomplete positive baseline received qualification/control credit")
    except Exception as error:
        errors.append("state/comparison: " + type(error).__name__ + ": " + str(error)[:1200])
    item["functional_observations_complete"] = item["functional_observations_complete"] and not errors
    item["audit_consistency_status"] = "FAIL" if errors else "PASS"
    return item



def audit_completion_inventory(reader, case_id, item):
    """Check every persisted phase/control completion marker without changing its outcome."""
    base = "campaign/" + case_id
    observations = {}
    scopes = [phase for phase in ("save", "restore")
              if base + "/" + phase + "/adapter.json" in reader_names(reader)]
    scopes += ["negative/" + name for name in frozen.REFUSALS
               if base + "/negative/" + name + "/adapter.json" in reader_names(reader)]
    for scope in scopes:
        report = reader.json(base + "/" + scope + "/adapter.json")
        observations[scope] = {"native_status": report.get("status"),
                               "completion_kind": completion_kind(report)}
    item["native_completion_markers"] = observations


def native_project_export(reader, item):
    need(item.get("audit_consistency_status") == "PASS" and
         item.get("functional_observations_complete") is True and
         item.get("reported_status") == "PASS", "Incomplete case cannot export an audition project")
    saved = item["native_saved_state"]
    member = "campaign/" + item["case_id"] + "/audition.els"
    need(saved.get("member") == member and
         saved.get("immutability_corroborated_by_both_phase_receipts") is True,
         "Native export lacks the exact immutable saved-project witness")
    data = reader.read(member, 64 * 1024)
    need(data and digest(data) == saved["sha256"], "Native export bytes differ from decoded/hash-reviewed project")
    encoded = base64.b64encode(data).decode("ascii")
    return {"member": member, "byte_size": len(data), "sha256": digest(data),
            "git_blob": hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest(),
            "encoding": "base64", "chunks": [encoded[i:i + 32768] for i in range(0, len(encoded), 32768)],
            "intended_use": ("Draft/HOLD native Element default-score audition witness; absolute CI plugin paths "
                             "require local regeneration. No stock application or human listening acceptance.")}


def parse_manager_observation(root_text, child_text, atoms_text, expected_pid):
    def exactly_one(pattern, text):
        values = re.findall(pattern, text, re.MULTILINE)
        need(len(values) == 1, "Missing or ambiguous graphical-manager property")
        return values[0]
    need(type(expected_pid) is int and expected_pid > 0, "Invalid live manager PID")
    window = int(exactly_one(r"^_NET_SUPPORTING_WM_CHECK\(WINDOW\): window id # (0x[0-9a-fA-F]+)\s*$",
                             root_text), 16)
    pid = int(exactly_one(r"^_OPENBOX_PID\(CARDINAL\) = ([0-9]+)\s*$", root_text))
    child = int(exactly_one(r"^_NET_SUPPORTING_WM_CHECK\(WINDOW\): window id # (0x[0-9a-fA-F]+)\s*$",
                            child_text), 16)
    name = exactly_one(r'^_NET_WM_NAME\(UTF8_STRING\) = "([^"]*)"\s*$', child_text)
    need(0 < window <= 0xffffffff and child == window and pid == expected_pid and name == "Openbox",
         "Foreign/stale graphical-manager PID, window or self-reference")
    atoms = {}
    for line in atoms_text.splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r"([0-9]+)\s+(WM_PROTOCOLS|WM_DELETE_WINDOW|WM_TAKE_FOCUS)", line.strip())
        need(match is not None, "Unexpected graphical protocol-atom output")
        value, key = int(match[1]), match[2]
        need(0 < value <= 0xffffffff and key not in atoms, "Zero or duplicate graphical protocol atom")
        atoms[key] = value
    need(set(atoms) == {"WM_PROTOCOLS", "WM_DELETE_WINDOW", "WM_TAKE_FOCUS"} and
         len(set(atoms.values())) == 3, "Missing or aliased graphical protocol atoms")
    return {"manager_pid": pid, "support_window": hex(window), "manager_name": name,
            "existing_atoms": atoms, "root_child_self_reference": True}


def check_descendant_cleanup(report):
    subreaper, cleanup = report["subreaper"], report["descendant_cleanup"]
    need(subreaper.get("enabled") is True and type(subreaper.get("previously_enabled")) is bool and
         subreaper.get("scope") == "this process's descendants only",
         "Linux orphan containment was not actually enabled/verified")
    need(cleanup.get("status") == "PASS" and cleanup.get("remaining_pids") == [] and
         finite_number(cleanup.get("elapsed_seconds")) and 0 <= cleanup["elapsed_seconds"] <= 30,
         "Owned descendants remain or cleanup exceeded its bounded evidence window")
    seen = set()
    need(isinstance(cleanup.get("observed"), list) and len(cleanup["observed"]) <= 4096,
         "Invalid owned-descendant inventory")
    for item in cleanup["observed"]:
        pid = item.get("pid")
        need(type(pid) is int and pid > 1 and pid not in seen, "Invalid/duplicate owned descendant")
        seen.add(pid)
        if item.get("not_waitable_skipped") is True:
            need("signal_sent" not in item, "A non-waitable PID was signalled")
        else:
            need(item.get("reaped") is True and type(item.get("wait_status")) is int,
                 "Owned descendant was not reaped")
            need("signal_sent" not in item or item["signal_sent"] == "SIGKILL",
                 "Unknown owned-descendant cleanup signal")
    return {"subreaper": subreaper, "cleanup": cleanup,
            "scope": "Actual helper receipts; native detached-orphan regression is separately in CI test logs."}


EXPECTED_OPENBOX_CONFIG = "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n<openbox_config xmlns=\"http://openbox.org/3.4/rc\">\n  <focus><focusNew>yes</focusNew><followMouse>no</followMouse></focus>\n  <desktops><number>1</number><firstdesk>1</firstdesk></desktops>\n  <keyboard/><mouse/><applications/>\n</openbox_config>\n".encode("utf-8")


def reader_names(reader):
    return {name[len(reader.prefix):] for name in reader.archive.namelist()
            if name.startswith(reader.prefix)}


def audit_graphical_session(reader, lane, campaign_status):
    need(lane in ("startup", "campaign"), "Unknown graphical evidence lane")
    directory = lane + "-display"
    report = reader.json(directory + "/graphical-session.json")
    need(type(report.get("schema_version")) is int and report["schema_version"] == 1 and report.get("qualification_credit") is False and
         report.get("promotion_authorized") is False and report.get("environment_status") == "PASS",
         "Real graphical facility is absent, adverse or promoted into plugin credit")
    expected_return = 0 if lane == "startup" or campaign_status == "PASS" else 2 if campaign_status == "BLOCKED" else 1
    expected_status = "PASS" if expected_return == 0 else "FAIL"
    need(report.get("status") == expected_status, "Graphical wrapper hid the wrapped command outcome")
    limit = 180 if lane == "startup" else 3600
    need(finite_number(report.get("elapsed_seconds")) and 0 <= report["elapsed_seconds"] <= limit + 120,
         "Graphical wrapper elapsed time is unbounded")
    tools = report["tools"]
    need(set(tools) == {"openbox", "xprop", "xlsatoms"}, "Graphical tool inventory differs")
    for name, item in tools.items():
        path = ppath(item["path"], "linux-x86_64")
        need(path.name == name and isinstance(item.get("sha256"), str) and
             re.fullmatch("[0-9a-f]{64}", item["sha256"]), "Graphical executable identity is incomplete")
    manager = report["window_manager"]
    pid = manager.get("pid")
    need(type(pid) is int and pid > 0, "No actual Openbox child PID")
    log_path = ppath(manager["log"], "linux-x86_64")
    root = log_path.parent
    need(root.name == directory and root.parent.name == "host-evidence" and log_path.name == "window-manager.log",
         "Graphical logs are outside their dedicated evidence directory")
    config = reader.read(directory + "/openbox-rc.xml", 8192)
    need(config == EXPECTED_OPENBOX_CONFIG and report["config"].get("sha256") == digest(config) and
         ppath(report["config"]["path"], "linux-x86_64") == root / "openbox-rc.xml",
         "Different or unbound native manager configuration")
    need(manager.get("command") == [tools["openbox"]["path"], "--sm-disable", "--config-file",
                                    str(root / "openbox-rc.xml")],
         "Window manager used an unreviewed command/session script")
    log = reader.read(directory + "/window-manager.log", 1024 * 1024)
    need(type(manager.get("byte_size")) is int and manager["byte_size"] == len(log) and
         manager.get("sha256") == digest(log), "Window-manager log receipt differs")
    cleanup = report["cleanup"]
    need(cleanup.get("status") == "PASS" and type(cleanup.get("pid")) is int and cleanup["pid"] == pid and
         type(cleanup.get("returncode")) is int and type(cleanup.get("forced_kill")) is bool and
         cleanup.get("scope") == "owned manager process group", "Owned window-manager cleanup is incomplete")
    descendant = check_descendant_cleanup(report)
    need(report.get("wrapped_environment_policy") == "inherited unchanged" and
         report.get("window_manager_environment_policy") == "explicit sanitized allowlist; separate HOME/XDG/TMP" and
         set(report.get("manager_environment_keys", [])) == {
             "PATH", "DISPLAY", "XAUTHORITY", "LANG", "LC_ALL", "HOME", "XDG_CONFIG_HOME",
             "XDG_CACHE_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME", "XDG_RUNTIME_DIR", "TMPDIR"} and
         isinstance(report.get("display"), str) and re.fullmatch(r":[0-9]+(?:\.[0-9]+)?", report["display"]),
         "Graphical helper lost token/profile isolation or local-display binding")
    argv = ["python", "tools/experimental/vst-host-qualification/orchestration/" +
            ("startup_probe.py" if lane == "startup" else "campaign.py")]
    if lane == "startup":
        argv += ["--host", "element", "--host-receipt", "host-evidence/host-build.json",
                 "--output", "host-evidence/startup", "--timeout", "90"]
    else:
        argv += ["--request", "campaign-request.json", "--host", "element", "--platform", "linux-x86_64",
                 "--host-receipt", "host-evidence/host-build.json", "--output", "host-evidence/campaign"]
    command = report["command"]
    need(report.get("wrapped_command") == argv and command.get("command") == argv and
         type(command.get("returncode")) is int and command["returncode"] == expected_return and
         command.get("timed_out") is False and type(command.get("pid")) is int and command["pid"] > 0 and
         finite_number(command.get("elapsed_seconds")) and 0 <= command["elapsed_seconds"] <= limit + 31 and
         ppath(command["log"], "linux-x86_64") == root / "command.log",
         "Graphical wrapper changed or lost the actual bounded native campaign/startup command")
    command_log = reader.read(directory + "/command.log", 8 * 1024 * 1024)
    probes = report["probes"]
    need(isinstance(probes, list) and 8 <= len(probes) <= 2048, "Incomplete or excessive graphical probe inventory")
    texts = []
    for index, probe in enumerate(probes):
        name = "probe-%03d.log" % index
        need(ppath(probe["log"], "linux-x86_64") == root / name and
             type(probe.get("pid")) is int and probe["pid"] > 0 and
             type(probe.get("returncode")) is int and type(probe.get("timed_out")) is bool and
             isinstance(probe.get("command"), list) and probe["command"] and
             all(isinstance(arg, str) and arg for arg in probe["command"]) and
             probe["command"][0] in {item["path"] for item in tools.values()} and
             finite_number(probe.get("elapsed_seconds")) and 0 <= probe["elapsed_seconds"] <= 35,
             "Probe path/PID/deadline receipt differs")
        data = reader.read(directory + "/" + name, 65536)
        need(type(probe.get("byte_size")) is int and probe["byte_size"] == len(data) and
             probe.get("sha256") == digest(data), "Graphical raw probe bytes differ")
        texts.append(data.decode("utf-8", "strict"))
    need(probes[0].get("command") == [tools["openbox"]["path"], "--version"] and
         probes[0].get("returncode") == 0 and probes[0].get("timed_out") is False and
         texts[0].strip() == report.get("openbox_version"), "Actual Openbox version probe differs")
    root_command = [tools["xprop"]["path"], "-root", "_NET_SUPPORTING_WM_CHECK", "_OPENBOX_PID"]
    need(probes[1].get("command") == root_command and probes[1].get("returncode") == 0 and
         probes[1].get("timed_out") is False and
         not re.search(r"window id # 0x[0-9a-fA-F]*[1-9a-fA-F][0-9a-fA-F]*", texts[1]) and
         not re.search(r"_OPENBOX_PID\(CARDINAL\) = [1-9][0-9]*", texts[1]),
         "Helper replaced an existing window manager")
    accepted = []
    for index in range(2, len(probes) - 2):
        group = probes[index:index + 3]
        if group[0].get("command") != root_command:
            continue
        if not all(p.get("returncode") == 0 and p.get("timed_out") is False for p in group):
            continue
        try:
            observed = parse_manager_observation(texts[index], texts[index + 1], texts[index + 2], pid)
        except (frozen.EvidenceError, ValueError, KeyError):
            continue  # Bounded startup retries are retained in the raw inventory.
        child_command = [tools["xprop"]["path"], "-id", observed["support_window"],
                         "_NET_SUPPORTING_WM_CHECK", "_NET_WM_NAME"]
        atoms_command = [tools["xlsatoms"]["path"], "-name", "WM_PROTOCOLS",
                         "-name", "WM_DELETE_WINDOW", "-name", "WM_TAKE_FOCUS"]
        need(group[1].get("command") == child_command and group[2].get("command") == atoms_command,
             "Raw readiness text is not bound to the observed window/protocol probe")
        observed["live_executable"] = tools["openbox"]["path"]
        accepted.append({"first_probe_index": index, "observation": observed})
    need(len(accepted) == 2 and accepted[-1]["first_probe_index"] == len(probes) - 3,
         "Missing or ambiguous before/after live-manager probe triplets")
    need(strict_json_equal(report.get("readiness"), {
        "before_command": accepted[0]["observation"], "after_command": accepted[1]["observation"]}),
        "Reported graphical readiness differs from independently decoded raw probes")
    return {"status": "PASS", "environment_status": "PASS", "wrapped_status": report["status"],
            "wrapped_returncode": expected_return, "output_root": str(root.parent),
            "display": report["display"], "tools": tools, "openbox_version": report["openbox_version"],
            "readiness": report["readiness"], "native_manager_cleanup": cleanup,
            "native_descendant_cleanup": descendant, "probe_count": len(probes),
            "window_manager_log_sha256": digest(log), "command_log_sha256": digest(command_log),
            "qualification_credit": False, "custom_editor_attachment_credit": False}



def audit_element_campaign10(archive: zipfile.ZipFile, *, platform: str,
                             infrastructure_sha: str, campaign_sequence: int = 10,
                             prefix: str = "", export_native_projects: bool = False) -> dict[str, Any]:
    reader = frozen.Members(archive, prefix)
    output: dict[str, Any] = {
        "schema_version": 1, "audit_kind": "independent authenticated-artifact inspection",
        "scope": ("Exact campaign10: unchanged campaign006 Windows baselines, original strict-zero Poly "
                  "and separately declared native-initial-MIDI Poly; custom attachment remains BLOCKED."),
        "target_infrastructure_sha": infrastructure_sha,
        "target_campaign_sequence": campaign_sequence, "platform": platform,
        "qualification_credit": False, "promotion_authorized": False,
        "frozen_baseline": {
            "implementation_sha": frozen.BASELINE_IMPLEMENTATION_SHA,
            "artifact_id": frozen.BASELINE_ARTIFACT_ID,
            "artifact_sha256": frozen.BASELINE_ARTIFACT_SHA256, "cases": {},
        },
        "additive_default_score_cases": {}, "graphical_facility": {},
        "cross_scenario_audio_observations": {}, "failures": [],
    }
    failures, nonces = output["failures"], set()
    try:
        need(platform in ("windows-x64", "linux-x86_64") and
             infrastructure_sha == TARGET_INFRASTRUCTURE_SHA and
             type(campaign_sequence) is int and campaign_sequence == 10,
             "This independent audit is bound only to exact campaign10")
        need(type(export_native_projects) is bool, "Native export opt-in must be explicit boolean")
        output["prior_auditor_sources"] = prior_source_receipts()
        infrastructure = reader.json("infrastructure.json")
        need(infrastructure.get("infrastructure_sha") == infrastructure_sha and
             infrastructure.get("infrastructure_tree") == TARGET_INFRASTRUCTURE_TREE and
             infrastructure.get("status") == "PASS", "Different infrastructure input or infrastructure_tree")
        host = reader.json("host-build.json")
        output["host_build_status"] = host.get("status")
        need(host.get("status") == "PASS" and host.get("host") == "element" and
             host.get("platform") == platform and host.get("stock_application_built") is False,
             "Host receipt does not describe the reviewed instrumented build")
        for key, value in HOST_EXPECTATIONS[platform].items():
            need(host.get(key) == value, "Campaign 10 host source/adapter/generated bytes differ: " + key)
        need(isinstance(host.get("executable_sha256"), str) and
             re.fullmatch("[0-9a-f]{64}", host["executable_sha256"]), "Missing executable digest")
        checkouts = host.get("source_checkout_verification")
        pins = HOST_EXPECTATIONS[platform]
        need(isinstance(checkouts, dict) and isinstance(checkouts.get("dependencies"), dict) and
             set(checkouts["dependencies"]) == set(pins["dependencies"]),
             "Pinned recursive checkout receipts are incomplete")
        pairs = [(checkouts.get("host"), {"sha": pins["source_sha"], "tree": pins["source_tree"]})]
        pairs += [(checkouts["dependencies"][name], pin) for name, pin in pins["dependencies"].items()]
        for actual, pin in pairs:
            need(isinstance(actual, dict) and actual.get("sha") == pin["sha"] and
                 actual.get("tree") == pin["tree"] and actual.get("untracked_payload") == {} and
                 actual.get("tracked_diff_sha256") == digest(b'""'),
                 "Host or dependency checkout was changed or untracked")
        output["host"] = {key: host.get(key) for key in
                          ("source_sha", "source_tree", "adapter_files", "adapter_source_sha256",
                           "generated_overrides", "executable_sha256", "cache_key",
                           "cache_reused", "qualification_kind")}
        output["host"]["clean_checkout_receipts_verified"] = len(pairs)

        campaign = reader.json("campaign/campaign.json")
        output["reported_module_campaign_status"] = campaign.get("status")
        need(type(campaign.get("sequence")) is int and campaign["sequence"] == 10 and
             campaign.get("host") == "element" and campaign.get("platform") == platform and
             campaign.get("promotion_authorized") is False, "Different campaign identity/scope")
        expected_poly = EXPECTED_POLY[platform]
        expected_ids = set(frozen.EXPECTED_CASES) if platform == "windows-x64" else set()
        expected_ids.update(case["case_id"] for case in expected_poly)
        rows = campaign.get("cases")
        need(isinstance(rows, list) and len(rows) == len(expected_ids) and
             all(isinstance(row, dict) for row in rows) and
             {row.get("case_id") for row in rows} == expected_ids,
             "Campaign omitted or substituted an exact original/additive case")
        by_id = {row["case_id"]: row for row in rows}
        statuses = [row.get("status") for row in rows]
        need(all(value in ("PASS", "FAIL", "BLOCKED", "SKIP") for value in statuses),
             "Unknown campaign case outcome")
        aggregate = "FAIL" if "FAIL" in statuses else "BLOCKED" if any(
            value in ("BLOCKED", "SKIP") for value in statuses) else "PASS"
        need(campaign.get("status") == aggregate, "Aggregate status hides individual case outcomes")

        if platform == "linux-x86_64":
            for lane in ("startup", "campaign"):
                try:
                    output["graphical_facility"][lane] = audit_graphical_session(reader, lane, aggregate)
                except Exception as error:
                    detail = type(error).__name__ + ": " + str(error)[:1200]
                    output["graphical_facility"][lane] = {"status": "FAIL", "audit_error": detail,
                                                         "qualification_credit": False}
                    failures.append(lane + " graphical facility: " + detail)
        else:
            output["graphical_facility"] = {
                "status": "NOT_APPLICABLE", "reason": "Native Windows lane does not use the Linux display helper."}

        if platform == "windows-x64":
            for case_id, expected in frozen.EXPECTED_CASES.items():
                item = prior.frozen_case(reader, case_id, expected, by_id[case_id], host, nonces)
                output["frozen_baseline"]["cases"][case_id] = item
                try:
                    audit_completion_inventory(reader, case_id, item)
                except Exception as error:
                    item["failures"].append("completion: " + type(error).__name__ + ": " + str(error)[:1200])
                    item["audit_consistency_status"] = "FAIL"
                failures.extend(case_id + ": " + message for message in item["failures"])
            if len(nonces) != 16:
                failures.append("Frozen four-case baseline lacks its 16 independent invocations")
            output["frozen_baseline"]["distinct_native_invocation_count"] = len(nonces)
            output["frozen_baseline"]["audit_consistency_status"] = (
                "PASS" if all(item["audit_consistency_status"] == "PASS"
                              for item in output["frozen_baseline"]["cases"].values()) else "FAIL")
            output["frozen_baseline"]["original_stopped_failures_required"] = True
        else:
            output["frozen_baseline"].update({
                "audit_consistency_status": "NOT_APPLICABLE",
                "reason": "Original four frozen-catalogue fixtures bind Windows distributions only."})

        for expected in expected_poly:
            before = len(nonces)
            case_id = expected["case_id"]
            item = poly_case(reader, expected, by_id[case_id], host, platform, nonces)
            output["additive_default_score_cases"][case_id] = item
            try:
                audit_completion_inventory(reader, case_id, item)
                count = len(nonces) - before
                item["distinct_native_invocation_count"] = count
                need(count == 6 if item["functional_observations_complete"] else 0 <= count <= 6,
                     "Poly phase/control invocation count differs")
                for phase in ("save", "restore"):
                    measured = item["phases"][phase].get("independently_measured_primary_audio")
                    if measured:
                        item["phases"][phase]["campaign009_windows_primary_hash_observation"] = {
                            "baseline_sha256": POLY_CAMPAIGN9_WINDOWS_MAIN_SHA256,
                            "actual_sha256": measured["sha256"],
                            "exact_hash_match": measured["sha256"] == POLY_CAMPAIGN9_WINDOWS_MAIN_SHA256,
                            "scope": "Historical source-specific observation; cross-platform bit identity is not a universal acceptance requirement."}
                if platform == "linux-x86_64":
                    save = reader.json("campaign/" + case_id + "/save/case.json")
                    actual_root = str(case_root(save, platform).parent.parent)
                    for lane in ("startup", "campaign"):
                        graphical = output["graphical_facility"][lane]
                        if graphical["status"] == "PASS":
                            need(graphical["output_root"] == actual_root,
                                 "Graphical evidence belongs to another native campaign directory")
                if export_native_projects and item["functional_observations_complete"] and not item["failures"]:
                    item["native_project_export"] = native_project_export(reader, item)
            except Exception as error:
                item["failures"].append("completion/export: " + type(error).__name__ + ": " + str(error)[:1200])
                item["audit_consistency_status"] = "FAIL"
                item["functional_observations_complete"] = False
            failures.extend(case_id + ": " + message for message in item["failures"])

        variants = [output["additive_default_score_cases"][case["case_id"]] for case in expected_poly]
        if all(item.get("functional_observations_complete") for item in variants):
            for phase in ("save", "restore"):
                a, b = [item["phases"][phase]["independently_measured_primary_audio"] for item in variants]
                _, first = frozen.parse_float_wav(reader.read(a["member"], 8 * 1024 * 1024))
                _, second = frozen.parse_float_wav(reader.read(b["member"], 8 * 1024 * 1024))
                same_count = len(first) == len(second)
                maximum = max((abs(x - y) for x, y in zip(first, second)), default=0.0)
                output["cross_scenario_audio_observations"][phase] = {
                    "original_sha256": a["sha256"], "additive_sha256": b["sha256"],
                    "same_sample_count": same_count, "maximum_sample_delta": maximum,
                    "exact_float_samples_equal": same_count and first == second,
                    "within_shared_fixture_tolerance": same_count and maximum <= expected_poly[0]["expected"]["audio_abs_tolerance"],
                    "scope": "Same source/default score and silent setup input in both Element scenarios; reported separately from each fresh-process acceptance."}
        output["distinct_native_invocation_count"] = len(nonces)
    except Exception as error:
        failures.append("global: " + type(error).__name__ + ": " + str(error)[:1200])
    output["inputs"] = reader.inputs
    output["audit_consistency_status"] = "FAIL" if failures else "PASS"
    return output
