"""Run two fresh real-host processes against one verified distribution case."""
from __future__ import annotations

import argparse
import copy
import json
import math
import os
from pathlib import Path
import platform
import struct
import subprocess
import sys
import uuid
import xml.etree.ElementTree as ET

from acquire import acquire
from common import (NATIVE_INITIAL_MIDI_SETUP, QualificationError, STATUSES, bounded_process, canonical_hash,
                    confined, load_json, require, sha256, validate_manifest,
                    validate_setup_midi_sequence, validate_state_setup_midi_policy,
                    verify_payload, write_json)
from diagnostics import collect_bespoke_crash_text
from native_editor import CASE as NATIVE_EDITOR_CASE, verify_native_editor
from native_editor_windows import CASE as WINDOWS_EDITOR_CASE, verify_native_editor as verify_windows_editor
from post_edit_persistence import verify_persistence
import preset_import
import preset_cache_trace
from trace_profile import SPECS, profile_for, require_profile
from runtime_libraries import (apply_runtime_environment, verify_loaded_runtime_libraries,
                               verify_runtime_libraries)


ROOT = Path(__file__).resolve().parents[1]
REQUIRED_CHECKS = ("discovery", "identity", "processing", "parameters", "state", "topology")


def read_wave(path):
    """Read bounded little-endian PCM/IEEE WAV and measure the actual samples."""
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), "audio specimen missing/symlink")
    require(44 <= path.stat().st_size <= 256 * 1024 * 1024, "WAV size outside bound")
    data = path.read_bytes()
    require(data[:4] == b"RIFF" and data[8:12] == b"WAVE", "specimen is not RIFF/WAVE")
    require(struct.unpack_from("<I", data, 4)[0] + 8 == len(data), "WAV RIFF length mismatch")
    offset, fmt, payload = 12, None, None
    while offset + 8 <= len(data):
        name = data[offset:offset + 4]
        size = struct.unpack_from("<I", data, offset + 4)[0]
        start, end = offset + 8, offset + 8 + size
        require(end <= len(data), "WAV truncated chunk")
        if name == b"fmt ":
            require(fmt is None and size >= 16, "duplicate/truncated WAV format")
            fmt = struct.unpack_from("<HHIIHH", data, start)
        elif name == b"data":
            require(payload is None, "duplicate WAV data")
            payload = data[start:end]
        offset = end + size % 2
    require(offset == len(data) and fmt is not None and payload is not None, "invalid WAV chunks")
    encoding, channels, rate, byte_rate, block_align, bits = fmt
    require(1 <= channels <= 16 and 8000 <= rate <= 192000, "WAV layout outside bound")
    require(bits in (16, 24, 32, 64) and block_align == channels * bits // 8 and
            byte_rate == rate * block_align and len(payload) % block_align == 0, "WAV format/data alignment mismatch")
    if encoding == 3 and bits in (32, 64):
        code = "f" if bits == 32 else "d"
        samples = [s[0] for s in struct.iter_unpack("<" + code, payload)]
    elif encoding == 1 and bits in (16, 32):
        code = "h" if bits == 16 else "i"
        samples = [s[0] / (2 ** (bits - 1)) for s in struct.iter_unpack("<" + code, payload)]
    elif encoding == 1 and bits == 24:
        samples = [int.from_bytes(payload[i:i + 3], "little", signed=True) / 8388608
                   for i in range(0, len(payload), 3)]
    else:
        raise QualificationError(f"unsupported WAV encoding {encoding}/{bits}")
    require(samples and all(math.isfinite(s) for s in samples), "empty or nonfinite audio specimen")
    return {"frames": len(payload) // block_align, "channels": channels, "sample_rate": rate,
            "finite": True, "rms": math.sqrt(math.fsum(s * s for s in samples) / len(samples)),
            "peak": max(abs(s) for s in samples), "sha256": sha256(path)}, samples


def check_status(report, check):
    require(isinstance(report, dict) and isinstance(report.get("checks"), dict), "adapter checks must be an object")
    item = report["checks"].get(check)
    require(isinstance(item, dict) and isinstance(item.get("status"), str) and item["status"] in STATUSES and isinstance(item.get("detail"), str),
            f"missing or malformed check: {check}")
    return item["status"]


def require_adapter_exit(host, status, returncode, phase):
    """An initial BLOCKED receipt cannot conceal a later native crash."""
    expected = 0 if status == "PASS" else {"element": 1, "bespoke": 2}[host]
    require(returncode == expected,
            f"{phase} host abnormal or contradictory exit {returncode} "
            f"(expected {expected} for {host} {status}); preserved report cannot override process failure")


def validate_state_setup_midi(setup, case, host):
    """Never reinterpret a zero-MIDI scenario as an initialization-MIDI scenario."""
    mode = case.get("state_setup")
    if mode != NATIVE_INITIAL_MIDI_SETUP:
        require(type(setup.get("midi_event_count")) is int and setup["midi_event_count"] == 0,
                "zero-MIDI native-state setup received native MIDI input")
        for key, expected in (("native_input_midi_messages", []),
                              ("native_input_midi_total_count", 0),
                              ("native_input_midi_overflow", False)):
            if key in setup:
                require(type(setup[key]) is type(expected) and setup[key] == expected,
                        "zero-MIDI setup contains contradictory native MIDI evidence")
        return None
    declared = validate_state_setup_midi_policy(case)
    require(host in ("element", "bespoke"), "native initialization MIDI needs an exact host identity")
    actual = validate_setup_midi_sequence(setup.get("native_input_midi_messages"),
                                         case["block_size"], "observed native setup MIDI")
    expected = declared[host]
    require(actual == expected, "observed native initialization MIDI differs from the exact declared sequence")
    for key in ("midi_event_count", "native_input_midi_total_count"):
        require(type(setup.get(key)) is int and setup[key] == len(actual),
                "native initialization MIDI count disagrees with the observed sequence")
    require(setup.get("native_input_midi_overflow") is False,
            "native initialization MIDI observation is incomplete or overflowed")
    if host == "bespoke":
        for key, expected_count in (("native_input_midi_events_before", 0),
                                    ("native_input_midi_events_after", len(actual))):
            require(type(setup.get(key)) is int and setup[key] == expected_count,
                    "native initialization MIDI cumulative counter disagrees with the first callback")
    return {"native_input_midi_messages": actual,
            "native_input_midi_total_count": len(actual),
            "native_input_midi_overflow": False, "exact_declared_sequence_observed": True}


def validate_primary_midi_observation(audio, case, host, report=None):
    """Validate a bounded actual sequence without equating host input with fixture notes."""
    keys = {"native_input_midi_messages", "native_input_midi_total_count", "native_input_midi_overflow"}
    present = keys.intersection(audio)
    if not present:
        require(not (host == "bespoke" and case.get("state_setup") == NATIVE_INITIAL_MIDI_SETUP),
                "declared native initialization scenario lacks primary native MIDI observations")
        return None
    require(present == keys, "partial primary native MIDI observation")
    events = audio["native_input_midi_messages"]
    require(isinstance(events, list) and len(events) <= 256, "primary native MIDI sequence exceeds bound")
    require(type(audio["native_input_midi_total_count"]) is int and
            audio["native_input_midi_total_count"] == len(events) and
            audio["native_input_midi_overflow"] is False, "primary native MIDI count/overflow mismatch")
    previous = -1
    for event in events:
        require(isinstance(event, dict) and set(event) == {"frame", "sample_offset", "bytes"},
                "primary native MIDI event fields mismatch")
        frame, offset, data = event["frame"], event["sample_offset"], event["bytes"]
        require(type(frame) is int and previous <= frame < case["frame_count"] and frame >= 0 and
                type(offset) is int and 0 <= offset < case["block_size"] and
                frame % case["block_size"] == offset, "primary native MIDI time/order mismatch")
        require(isinstance(data, list) and 1 <= len(data) <= 16 and
                all(type(value) is int and 0 <= value <= 255 for value in data),
                "primary native MIDI byte observation outside bound")
        previous = frame
    if host == "bespoke":
        before, after = audio.get("native_input_midi_events_before"), audio.get("native_input_midi_events_after")
        expected_before = (len(case["state_setup_midi_by_host"]["bespoke"])
                           if case.get("state_setup") == NATIVE_INITIAL_MIDI_SETUP else 0)
        require(type(before) is int and type(after) is int and before == expected_before <= after and
                after - before == len(events), "primary native MIDI cumulative counter mismatch")
        require(isinstance(report, dict), "primary native MIDI observation lacks callback continuity")
        setup_calls = 1 if case.get("state_setup") else 0
        for key, value in (("pre_primary_native_process_calls", setup_calls),
                           ("pre_primary_native_processed_frames", setup_calls * case["block_size"]),
                           ("pre_primary_native_input_midi_events", expected_before)):
            require(type(report.get(key)) is int and report[key] == value,
                    "native processing before primary rendering differs from the declared setup")
    return {"native_input_midi_messages": events, "native_input_midi_total_count": len(events),
            "native_input_midi_overflow": False,
            "scope": "Observed actual plugin-input bytes; fixture dispatch is a separate observation."}


def validate_state_setup(report, case, phase, output, primary_wave, host=None):
    setup = report.get("state_setup")
    if case.get("state_setup") is None:
        require(setup is None, "stopped-state fixture reported an undeclared processing prelude")
        return None
    require(isinstance(setup, dict) and setup.get("mode") == case["state_setup"],
            "active-state setup evidence missing or mode mismatch")
    timing = "before_native_save" if phase == "save" else "after_native_restore_and_parameter_verification"
    order = (["initial_parameters_verified", "silent_native_callback", "native_session_saved", "primary_render"]
             if phase == "save" else
             ["native_session_loaded", "restored_parameters_verified", "silent_native_callback", "primary_render"])
    require(setup.get("timing") == timing and setup.get("order") == order, "native-state setup operation order mismatch")
    for key, value in (("native_process_calls_before", 0), ("native_process_calls_after", 1),
                       ("stimulus_parameter_event_count", 0),):
        require(type(setup.get(key)) is int and setup[key] == value, f"native-state setup {key} mismatch")
    midi = validate_state_setup_midi(setup, case, host or report.get("host"))
    require(type(setup.get("input_peak")) in (int, float) and setup["input_peak"] == 0,
            "native-state setup input was not silent")
    parameters = setup.get("parameters_before")
    require(isinstance(parameters, list) and all(isinstance(p, dict) for p in parameters),
            "pre-callback parameter observation missing")
    require([{key: p.get(key) for key in ("id", "name")} for p in parameters] == case["plugin"]["parameters"],
            "pre-callback parameter identities/order mismatch")
    require(all(type(p.get("value")) in (int, float) and math.isfinite(p["value"]) and 0 <= p["value"] <= 1
                for p in parameters), "invalid pre-callback normalized parameter observation")
    observed = {p["id"]: p["value"] for p in parameters}
    for requested in case.get("parameters", []):
        require(abs(observed[requested["id"]] - requested["value"]) <= case["expected"].get("parameter_tolerance", 1e-6),
                "native state parameter mismatch before any setup callback")
    audio = setup.get("audio")
    require(isinstance(audio, dict) and isinstance(audio.get("wav_path"), str), "native-state setup WAV evidence missing")
    wav = Path(audio["wav_path"])
    require(wav.is_absolute() and not wav.is_symlink() and wav.resolve().is_relative_to(Path(output).resolve()) and
            wav.resolve() != Path(primary_wave).resolve(), "native-state setup specimen is reused or outside its phase")
    measured, _ = read_wave(wav)
    for key, value in (("frames", case["block_size"]), ("channels", case["channels"]["output"]),
                       ("sample_rate", case["sample_rate"])):
        require(audio.get(key) == value and measured[key] == value, f"native-state setup reported/measured {key} mismatch")
    require(audio.get("finite") is True and type(audio.get("native_process_calls")) is int and audio["native_process_calls"] == 1 and
            type(audio.get("native_processed_frames")) is int and audio["native_processed_frames"] == case["block_size"],
            "native-state setup callback/frame/finite witness mismatch")
    for key in ("rms", "peak"):
        require(type(audio.get(key)) in (int, float) and math.isfinite(audio[key]) and
                abs(audio[key] - measured[key]) <= max(1e-5, measured[key] * 1e-4),
                f"native-state setup {key} disagrees with specimen")
    result = {"status": "PASS", "mode": setup["mode"], "timing": timing, "order": order,
              "parameters_observed_before_any_callback": parameters, "measured_audio": measured,
              "native_process_calls_before": 0, "native_process_calls_after": 1}
    if midi is not None:
        result["native_initial_midi"] = midi
    return result


def validate_report(report, case, host, phase, output):
    require(isinstance(report, dict), "adapter report must be an object")
    require(report.get("schema_version") == 1, "adapter report schema mismatch")
    for key in ("case_id", "invocation_id"):
        require(report.get(key) == case[key], f"adapter {key} mismatch (stale/substituted report)")
    require(report.get("host") == host and report.get("phase") == phase, "adapter host/phase mismatch")
    require(isinstance(report.get("status"), str) and report["status"] in STATUSES, "adapter status missing/invalid")
    # Even a failure must identify what was actually attempted; success is stricter.
    statuses = {name: check_status(report, name) for name in REQUIRED_CHECKS + ("editor",)}
    if report["status"] != "PASS":
        return {"status": report["status"], "checks": statuses}, None
    require(all(statuses[name] == "PASS" for name in case["required_checks"]), "PASS report contains unqualified required checks")
    require(isinstance(report.get("loaded_module_path"), str), "actual loaded module path must be a string")
    loaded_path = Path(report["loaded_module_path"])
    bundle = Path(case["module_path"]).resolve()
    binary = confined(bundle, case["module_binary"]).resolve()
    require(loaded_path.is_absolute() and not loaded_path.is_symlink() and loaded_path.resolve() in {bundle, binary},
            "actual loaded module path differs from exact extracted bundle/declared binary")
    loaded_path_kind = "bundle" if loaded_path.resolve() == bundle else "declared_binary"
    if "loaded_path_kind" in report:
        require(report["loaded_path_kind"] == loaded_path_kind, "loaded module path kind disagrees with actual path")
    expected = case["plugin"]
    actual = report.get("plugin", {})
    require(isinstance(actual, dict), "actual plugin identity must be an object")
    require(actual.get("class_id") == expected["class_id"], "actual instantiated class CID mismatch")
    require(actual.get("controller_id") == expected["controller_id"], "actual instantiated controller CID mismatch")
    require(actual.get("name") == expected["name"] and actual.get("type") == expected["type"], "actual plugin name/category mismatch")
    actual_parameters = actual.get("parameters")
    require(isinstance(actual_parameters, list), "actual parameter identities missing")
    require(all(isinstance(p, dict) and isinstance(p.get("id"), str) and isinstance(p.get("name"), str)
                for p in actual_parameters), "actual parameter identity must contain string ID/name")
    require(len({p.get("id") for p in actual_parameters}) == len(actual_parameters), "duplicate actual parameter IDs")
    require([{k: p.get(k) for k in ("id", "name")} for p in actual_parameters] == expected["parameters"], "actual parameter identities/order mismatch")
    for parameter in actual_parameters:
        value = parameter.get("value")
        require(type(value) in (float, int) and math.isfinite(value) and 0 <= value <= 1, "invalid actual normalized parameter value")
    values = {p["id"]: p["value"] for p in actual_parameters}
    for parameter in case.get("parameters", []):
        require(parameter["id"] in values and abs(values[parameter["id"]] - parameter["value"]) <= case["expected"].get("parameter_tolerance", 1e-6), "requested parameter state not witnessed")
    automated = {event["id"]: event["value"] for event in case["stimuli"] if event["type"] == "parameter"}
    if automated:
        require(report.get("parameter_observation_phase") == "before_render", "parameter observation phase is ambiguous")
        post_render = report.get("post_render_plugin")
        require(isinstance(post_render, dict), "post-render plugin identity must be an object")
        final = post_render.get("parameters")
        require(isinstance(final, list) and all(isinstance(p, dict) and isinstance(p.get("id"), str)
                                               for p in final), "post-render parameter identities malformed")
        require([{k: p.get(k) for k in ("id", "name")} for p in final] == expected["parameters"],
                "post-render parameter identities/order mismatch")
        final_values = {parameter.get("id"): parameter.get("value") for parameter in final}
        for key, value in automated.items():
            require(key in final_values and type(final_values[key]) in (int, float) and math.isfinite(final_values[key]) and
                    abs(final_values[key] - value) <= case["expected"].get("parameter_tolerance", 1e-6), "final automation value not witnessed")
    require(isinstance(report.get("native_session_path"), str), "native session path must be a string")
    session = Path(report["native_session_path"])
    require(session.is_absolute() and not session.is_symlink() and session.resolve() == Path(case["native_session_path"]).resolve() and
            session.is_file() and session.stat().st_size > 0, "native host session missing/substituted")
    require(isinstance(report.get("topology"), (dict, list)) and report["topology"], "native graph topology evidence absent")
    audio = report.get("audio", {})
    require(isinstance(audio, dict) and isinstance(audio.get("wav_path"), str), "audio receipt/path malformed")
    wav = Path(audio["wav_path"])
    require(wav.is_absolute() and not wav.is_symlink() and wav.resolve().is_relative_to(Path(output).resolve()), "audio specimen escapes output directory")
    measured, samples = read_wave(wav)
    for key, expected_value in (("frames", case["frame_count"]), ("channels", case["channels"]["output"]), ("sample_rate", case["sample_rate"])):
        require(audio.get(key) == expected_value and measured[key] == expected_value, f"reported/measured audio {key} mismatch")
    require(audio.get("finite") is True, "adapter did not attest finite processing")
    if case.get("processing_witness") == "native-instance-callback-count":
        require(audio.get("native_process_calls") == case["frame_count"] // case["block_size"] and
                audio.get("native_processed_frames") == case["frame_count"], "actual plugin process callback/frame count mismatch")
    for key in ("rms", "peak"):
        require(type(audio.get(key)) in (int, float) and math.isfinite(audio[key]), f"invalid reported {key}")
        require(abs(audio[key] - measured[key]) <= max(1e-5, measured[key] * 1e-4), f"reported {key} disagrees with specimen")
    expectations = case["expected"]
    if "rms_min" in expectations:
        require(measured["rms"] >= expectations["rms_min"], "audio below case-specific RMS floor")
    if "rms_max" in expectations:
        require(measured["rms"] <= expectations["rms_max"], "audio above case-specific RMS ceiling")
    if "peak_max" in expectations:
        require(measured["peak"] <= expectations["peak_max"], "audio above case-specific peak bound")
    primary_midi = validate_primary_midi_observation(audio, case, host, report)
    state_setup = validate_state_setup(report, case, phase, output, wav, host)
    return {"status": "PASS", "checks": statuses, "measured_audio": measured,
            "loaded_module_path": str(loaded_path), "loaded_path_kind": loaded_path_kind,
            "state_setup": state_setup, "primary_native_midi": primary_midi,
            "native_session_sha256": sha256(session), "topology_sha256": canonical_hash(report["topology"]),
            "parameters": actual_parameters}, samples


def isolated_environment(root, extra=None):
    root = Path(root).resolve()
    # In particular, never pass GitHub credentials to a downloaded plugin.
    allowed = ("PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "PATHEXT", "DISPLAY", "WAYLAND_DISPLAY",
               "LD_LIBRARY_PATH", "LANG", "LC_ALL", "XAUTHORITY", "LIBGL_DRIVERS_PATH")
    environment = {key: os.environ[key] for key in allowed if key in os.environ}
    for key, subdir in {"HOME": "home", "USERPROFILE": "home", "APPDATA": "appdata", "LOCALAPPDATA": "localappdata",
                        "XDG_CONFIG_HOME": "config", "XDG_DATA_HOME": "data", "XDG_CACHE_HOME": "cache",
                        "TMPDIR": "tmp", "TMP": "tmp", "TEMP": "tmp"}.items():
        directory = root / subdir
        directory.mkdir(parents=True, exist_ok=True)
        environment[key] = str(directory)
    environment["MHAC_QUALIFICATION_ROOT"] = str(root)
    environment["LIBGL_ALWAYS_SOFTWARE"] = "1"
    for key, value in (extra or {}).items():
        require(key in {"BESPOKE_DATA_DIR", "BESPOKE_RESOURCE_DIR", "PYTHONHOME", "PYTHONPATH"}, f"unapproved host environment key: {key}")
        require(isinstance(value, str), "host environment value must be a string")
        environment[key] = value
    return environment


def verify_host_receipt(receipt, host):
    require(isinstance(receipt, dict) and receipt.get("status") == "PASS", "successful host build receipt required")
    lock = load_json(ROOT / "HOST-LOCK.json")["hosts"][host]
    require(receipt.get("host") == host and receipt.get("source_sha") == lock["sha"], "host build receipt/source pin mismatch")
    require(receipt.get("source_tree") == lock["tree"], "host source tree mismatch")
    require(receipt.get("dependencies") == lock["dependencies"], "host recursive dependency receipt mismatch")
    require(receipt.get("adapter_source_sha256") == hash_adapter(host), "host adapter source changed since build")
    expected_platform = "windows-x64" if sys.platform == "win32" else "linux-x86_64" if sys.platform.startswith("linux") else "unsupported"
    require(receipt.get("platform") == expected_platform, "host receipt platform differs from current execution platform")
    executable = Path(receipt.get("executable", ""))
    require(executable.is_file() and not executable.is_symlink(), "host executable missing/symlink")
    require(sha256(executable) == receipt.get("executable_sha256"), "host executable changed since build")
    require(bool(receipt.get("toolchain")) and bool(receipt.get("build_options")), "host toolchain/build options missing")
    resources = receipt.get("runtime_resources", [])
    require(isinstance(resources, list) and (host != "bespoke" or resources), "Bespoke runtime resource inventory missing")
    for resource in resources:
        require(isinstance(resource, dict) and Path(resource.get("root", "")).is_absolute(), "invalid host runtime resource root")
        verify_payload(resource["root"], resource.get("payload"))
    verify_runtime_libraries(receipt, executable, lock)
    return executable.resolve()


def hash_adapter(host):
    directory = ROOT / "adapters" / host
    values = {path.relative_to(directory).as_posix(): sha256(path)
              for path in sorted(directory.rglob("*")) if path.is_file() and
              "__pycache__" not in path.parts and path.suffix not in {".pyc"}}
    require(values, "adapter source absent")
    return canonical_hash(values)


def require_specific_negative_refusal(report, host, control):
    """A failure at the right stage can still have an unrelated cause.

    Match explicit adapter diagnostics, in addition to the nonce, exit code and
    stage checks below. A settings, graphics, output-file or initialization error
    must never be credited as proof that a bad identity/state was rejected.
    These are source-derived diagnostics, not success receipts.
    """
    expected = {
        "element": {
            "missing-module": ("Exact extracted module path does not exist",),
            "wrong-class": ("Actual instantiated VST3 processor CID mismatch",),
            "malformed-state": ("Malformed or incompatible native Element session",),
            "no-signal": ("Output RMS below case-specific lower bound",),
        },
        "bespoke": {
            "missing-module": ("missing or non-VST3 distribution bundle",),
            "wrong-class": ("runtime processor CID mismatch",),
            "malformed-state": ("native patch did not reconstruct VSTPlugin",),
            "no-signal": ("audio RMS below case-specific lower bound",),
        },
    }
    require(isinstance(report, dict) and report.get("schema_version") == 1, "negative report schema mismatch")
    diagnostic = report.get("error") or report.get("reason")
    require(isinstance(diagnostic, str), "negative refusal diagnostic missing")
    require(host in expected and control in expected[host], "unknown negative refusal contract")
    require(any(diagnostic == reason for reason in expected[host][control]),
            f"negative {control} failed for an unrelated reason: {diagnostic}")


def negative_controls(case, host, receipt, output, timeout):
    """Real application refusals, run only after its positive baseline passes.

    Crashes/timeouts/no report are retained failures of the control, never
    credited as a correct refusal. Each mutation has a required rejection stage.
    """
    executable = verify_host_receipt(receipt, host)
    results = {}
    for policy in case["negative_controls"]:
        name = policy["kind"]
        negative = copy.deepcopy(case)
        negative["invocation_id"] = str(uuid.uuid4())
        directory = Path(output) / "negative" / name
        directory.mkdir(parents=True)
        environment = isolated_environment(directory / "isolated", receipt.get("environment"))
        apply_runtime_environment(environment, receipt)
        if host == "bespoke":
            environment["BESPOKE_DATA_DIR"] = str(directory / "isolated" / "bespoke")
        phase = "save"
        negative["native_session_path"] = str(directory / ("negative.els" if host == "element" else "negative.bsk"))
        if name == "missing-module":
            negative["module_path"] = str(directory / "does-not-exist.vst3")
            blocked_check, prior_checks = "discovery", ()
        elif name == "wrong-class":
            negative["plugin"]["class_id"] = "0" * 32
            blocked_check, prior_checks = "identity", ("discovery",)
        elif name == "malformed-state":
            if host == "bespoke":
                # Bounded native header with malformed layout JSON, rather than
                # an arbitrary uint64 string length that upstream does not bound.
                invalid_json = b"{ deliberately invalid JSON"
                malformed = struct.pack("<Q", 7) + b"bskfile" + struct.pack("<iiQ", 427, 0, len(invalid_json)) + invalid_json
            else:
                malformed = b"MHAC deliberately malformed native state\x00\xff"
            Path(negative["native_session_path"]).write_bytes(malformed)
            phase = "restore"
            blocked_check, prior_checks = "state", ("discovery",)
        else:
            negative["stimuli"] = []
            negative["input_signal"] = {"type": "silence", "amplitude": 0}
            blocked_check, prior_checks = "processing", ("discovery", "identity")
        if phase == "restore":
            negative.pop("authored_preset_path", None)
        case_path, report_path = directory / "case.json", directory / "adapter.json"
        write_json(case_path, negative)
        process = bounded_process([str(executable), "--mhac-case", str(case_path), "--mhac-output", str(report_path), "--mhac-phase", phase],
                                  cwd=receipt.get("working_directory", str(executable.parent)),
                                  log_path=directory / "process.log", timeout=timeout, env=environment)
        if host == "bespoke":
            process["native_crash_diagnostics"] = collect_bespoke_crash_text(environment, directory)
        item = {"status": "FAIL", "process": process, "expected_rejection_check": blocked_check, "policy": policy,
                "isolation_root": environment["MHAC_QUALIFICATION_ROOT"]}
        try:
            verify_runtime_libraries(receipt, executable, load_json(ROOT / "HOST-LOCK.json")["hosts"][host])
            require(not process["timed_out"] and report_path.is_file(), "negative control hung/crashed without structured refusal")
            report = load_json(report_path)
            require(isinstance(report, dict), "negative report must be an object")
            require(report.get("case_id") == case["case_id"] and report.get("invocation_id") == negative["invocation_id"] and
                    report.get("host") == host and report.get("phase") == phase, "stale/substituted negative report")
            require(report.get("status") == "FAIL" and process["returncode"] != 0 and
                    bool(report.get("error") or report.get("reason")), "negative control was not a structured failing refusal")
            require_adapter_exit(host, "FAIL", process["returncode"], "negative " + name)
            item["runtime_library_observation"] = verify_loaded_runtime_libraries(report, receipt)
            require(check_status(report, blocked_check) != "PASS", "negative control passed its rejection stage")
            require(all(check_status(report, check) == "PASS" for check in prior_checks), "negative failed before reaching its intended stage")
            require(check_status(report, "processing") != "PASS", "negative control nevertheless passed processing")
            require_specific_negative_refusal(report, host, name)
            item.update(status="PASS", reason=report.get("error", report.get("reason")), actual_refusal_status="FAIL")
        except (QualificationError, OSError, ValueError, KeyError) as exc:
            item["reason"] = str(exc)
        results[name] = item
    return results


def write_junit(path, result):
    cases = dict(result.get("phases", {}))
    if "post_edit_persistence" in result:
        cases["edited-restore"] = result["post_edit_persistence"]
    count = max(1, len(cases))
    suite = ET.Element("testsuite", name=f"MHAC.{result.get('host', 'unknown')}.{result.get('case_id', 'unknown')}", tests=str(count))
    failures, skipped = 0, 0
    for name, phase in cases.items() if cases else [("qualification", result)]:
        case = ET.SubElement(suite, "testcase", name=name, classname=result.get("host", "unknown"),
                             time=str(phase.get("process", {}).get("elapsed_seconds", 0)))
        status = phase.get("status", "FAIL")
        if status == "FAIL":
            failures += 1
            ET.SubElement(case, "failure", message=phase.get("reason", result.get("reason", "qualification failed"))).text = json.dumps(phase, sort_keys=True)
        elif status in ("BLOCKED", "SKIP"):
            skipped += 1
            ET.SubElement(case, "skipped", message=phase.get("reason", result.get("reason", status)))
    # An aggregate state-comparison failure must not disappear behind two passing phases.
    if result.get("status") == "FAIL" and failures == 0:
        case = ET.SubElement(suite, "testcase", name="aggregate-validation", classname=result.get("host", "unknown"))
        ET.SubElement(case, "failure", message=result.get("reason", "aggregate validation failed"))
        count += 1
        failures += 1
    suite.set("tests", str(count))
    suite.set("failures", str(failures))
    suite.set("skipped", str(skipped))
    ET.ElementTree(suite).write(path, encoding="utf-8", xml_declaration=True)


def run_edited_restore(runtime_case, host_receipt, executable, acquisition, output, timeout, result, reports):
    """Extra fresh process; original save/restore and negative gates have already passed."""
    receipt = {"status": "FAIL"}
    result["post_edit_persistence"] = receipt
    edited_session = output / "edited.els"
    capture = reports["save"].get("post_edit_capture", {})
    require(capture.get("status") == "OBSERVED" and Path(capture.get("native_session_path", "")).resolve() == edited_session.resolve(),
            "actual edited native save receipt/path absent")
    require(edited_session.is_file() and not edited_session.is_symlink() and edited_session.stat().st_size > 0,
            "edited native session absent or linked")
    edited_sha = sha256(edited_session)
    original_sha = result["phases"]["save"]["native_session_sha256"]
    require(edited_sha != original_sha and sha256(output / "audition.els") == original_sha,
            "edited session did not differ or original session changed")
    case = copy.deepcopy(runtime_case)
    case["invocation_id"] = str(uuid.uuid4())
    case["native_session_path"] = str(edited_session)
    case["post_edit_persistence_mode"] = "restore"
    # This extra process must inspect the persisted edit before any new UI action.
    # The original two processes still require the full native editor gate.
    case["exercise_editor"] = False
    case["required_checks"] = [name for name in case["required_checks"] if name != "editor"]
    final = {p["id"]: p["value"] for p in case["parameters"]}
    final.update({event["id"]: event["value"] for event in case["stimuli"] if event["type"] == "parameter"})
    case["parameters"] = [{"id": key, "value": value} for key, value in final.items()]
    directory = output / "edited-restore"
    directory.mkdir()
    environment = isolated_environment(directory / "isolated", host_receipt.get("environment"))
    apply_runtime_environment(environment, host_receipt)
    case_path, report_path = directory / "case.json", directory / "adapter.json"
    write_json(case_path, case)
    process = bounded_process([str(executable), "--mhac-case", str(case_path), "--mhac-output", str(report_path), "--mhac-phase", "restore"],
                              cwd=host_receipt.get("working_directory", str(executable.parent)),
                              log_path=directory / "process.log", timeout=timeout, env=environment)
    receipt.update(process=process, isolation_root=environment["MHAC_QUALIFICATION_ROOT"])
    verify_runtime_libraries(host_receipt, executable, load_json(ROOT / "HOST-LOCK.json")["hosts"]["element"])
    require(not process["timed_out"] and report_path.is_file(), "edited restore timed out or emitted no report")
    report = load_json(report_path)
    require_adapter_exit("element", report["status"], process["returncode"], "edited restore")
    verified, samples = validate_report(report, case, "element", "restore", directory)
    receipt["core"] = verified
    require(verified["status"] == "PASS", "edited native restore: " + str(report.get("error", "core did not pass")))
    receipt["runtime_library_observation"] = verify_loaded_runtime_libraries(report, host_receipt)
    require(report["topology"] == reports["save"]["topology"], "edited native restore changed graph topology")
    require(process["pid"] not in [result["phases"][p]["process"]["pid"] for p in ("save", "restore")],
            "edited restore process identity reused")
    require(environment["MHAC_QUALIFICATION_ROOT"] not in [result["phases"][p]["isolation_root"] for p in ("save", "restore")],
            "edited restore isolation reused")
    require(verified["native_session_sha256"] == edited_sha and sha256(output / "audition.els") == original_sha,
            "edited or original session changed during fresh restore")
    verify_payload(acquisition["module_path"], runtime_case["payload"])
    receipt.update(verify_persistence(output / "save", directory, capture, report.get("post_edit_restore"),
                                      edited_sha, sha256(edited_session)))
    receipt["invocation_id"] = case["invocation_id"]
    write_json(directory / "post-edit-persistence-verification.json", receipt)


def run_case(manifest, host, host_receipt, output, *, archive=None, metadata=None, timeout=120):
    validate_manifest(manifest)
    output = Path(output).resolve()
    require(not output.exists(), "case output must be new to prevent stale evidence")
    output.mkdir(parents=True)
    result = {"schema_version": 1, "case_id": manifest["case_id"], "host": host, "platform": manifest["platform"],
              "status": "FAIL", "qualification_kind": "instrumented-application",
              "required_checks": manifest["required_checks"],
              "qualification_scope": "Declared functional checks for this single-plugin fixture",
              "state_qualification_mode": ("active-save-after-declared-native-initial-midi"
                                           if manifest.get("state_setup") == NATIVE_INITIAL_MIDI_SETUP else
                                           "active-save-after-one-silent-block" if manifest.get("state_setup") else "stopped-save"),
              "milestone_m1_status": "BLOCKED",
              "stock_application": {"status": "BLOCKED", "reason": "Separate stock application witness required"},
              "physical_owner_audition": {"status": "BLOCKED", "reason": "No human listening acceptance"},
              "promotion_authorized": False, "disposition": manifest["disposition"], "phases": {}}
    try:
        persistence = manifest.get("post_edit_persistence") is True
        if "post_edit_persistence" in manifest:
            require(persistence and host == "element" and manifest["platform"] == "windows-x64"
                    and manifest["case_id"] == WINDOWS_EDITOR_CASE and manifest["artifact"]["id"] == 15622295342
                    and manifest["source"]["sha"] == "eb24e235858d27f6bf26e32f8932a4c60b808000",
                    "post-edit persistence request outside exact C30 fixture")
            result["post_edit_persistence"] = {"status": "BLOCKED", "reason": "Original native gates not yet complete"}
        current_platform = "windows-x64" if sys.platform == "win32" else "linux-x86_64" if sys.platform.startswith("linux") else "unsupported"
        require(manifest["platform"] == current_platform and platform.machine().lower() in {"amd64", "x86_64"}, "distribution does not match current platform")
        executable = verify_host_receipt(host_receipt, host)
        result["host_provenance"] = host_receipt
        authored = preset_import.requested(manifest, host)
        trace_profile = profile_for(host, manifest["case_id"], current_platform)
        require_profile(host_receipt, trace_profile, sha256(ROOT / "adapters" / "element" / SPECS[trace_profile]) if trace_profile in SPECS else None)
        acquisition = acquire(manifest, output / "input", archive=archive, metadata_file=metadata)
        result["acquisition"] = acquisition
        runtime_case = copy.deepcopy(manifest)
        runtime_case["module_path"] = acquisition["module_path"]
        runtime_case["native_session_path"] = str(output / ("audition.els" if host == "element" else "audition.bsk"))
        if authored:
            preset_path = confined(output / "input" / "distribution", preset_import.PIN["path"])
            preset_import.source_component(preset_path)
            runtime_case["authored_preset_path"] = str(preset_path)
        reports, samples_by_phase = {}, {}
        for phase in ("save", "restore"):
            runtime_case.pop("post_edit_persistence_mode", None)
            if persistence and phase == "save":
                runtime_case["post_edit_persistence_mode"] = "capture"
            runtime_case["invocation_id"] = str(uuid.uuid4())
            phase_dir = output / phase
            phase_dir.mkdir()
            # The native session is the only persisted host state carried into
            # restore. User preferences/plugin caches cannot supply its state.
            environment = isolated_environment(phase_dir / "isolated", host_receipt.get("environment"))
            apply_runtime_environment(environment, host_receipt)
            if host == "bespoke":
                environment["BESPOKE_DATA_DIR"] = str(phase_dir / "isolated" / "bespoke")
            case_path, report_path = phase_dir / "case.json", phase_dir / "adapter.json"
            phase_case = copy.deepcopy(runtime_case)
            if phase == "restore":
                phase_case.pop("authored_preset_path", None)
            write_json(case_path, phase_case)
            process = bounded_process([str(executable), "--mhac-case", str(case_path), "--mhac-output", str(report_path), "--mhac-phase", phase],
                                      cwd=host_receipt.get("working_directory", str(executable.parent)),
                                      log_path=phase_dir / "process.log", timeout=timeout, env=environment)
            if host == "bespoke":
                process["native_crash_diagnostics"] = collect_bespoke_crash_text(environment, phase_dir)
            result["phases"][phase] = {"status": "FAIL", "process": process,
                                        "isolation_root": environment["MHAC_QUALIFICATION_ROOT"]}
            verify_runtime_libraries(host_receipt, executable, load_json(ROOT / "HOST-LOCK.json")["hosts"][host])
            require(not process["timed_out"], f"{phase} host exceeded timeout")
            require(report_path.is_file(), f"{phase} host produced no report (exit {process['returncode']})")
            report = load_json(report_path)
            if (host == "element" and runtime_case["case_id"] in (NATIVE_EDITOR_CASE, WINDOWS_EDITOR_CASE)
                    and (runtime_case["case_id"] != WINDOWS_EDITOR_CASE or report["status"] == "PASS")):
                # Preserve the raw adapter report; admit the exact editor subgate only
                # after the real process and independent phase-local evidence agree.
                require_adapter_exit(host, report["status"], process["returncode"], phase)
                verifier = verify_windows_editor if runtime_case["case_id"] == WINDOWS_EDITOR_CASE else verify_native_editor
                evidence = verifier(report, runtime_case, phase, phase_dir)
                write_json(phase_dir / "native-editor-verification.json", evidence)
                report = copy.deepcopy(report)
                for name in ("editor", "custom_plugin_editor", "editor_control_interaction"):
                    report["checks"][name] = {"status": "PASS", "detail": "Verified phase-local native editor evidence; see native-editor-verification.json"}
            # A fresh nonce is insufficient if restore can reuse save's WAV.
            verified, samples = validate_report(report, runtime_case, host, phase, phase_dir)
            result["phases"][phase].update(adapter_report_status=verified["status"], checks=verified["checks"])
            require_adapter_exit(host, verified["status"], process["returncode"], phase)
            if authored and verified["status"] == "PASS":
                preset_evidence = preset_import.verify_phase(runtime_case, phase, phase_dir, preset_path, report)
                preset_evidence["cache_trace"] = preset_cache_trace.verify_file(phase_dir / "process.log", phase)
                write_json(phase_dir / "preset-import-verification.json", preset_evidence)
                verified["authored_preset"] = preset_evidence
            if verified["status"] == "PASS" or report.get("loaded_runtime_libraries") is not None:
                verified["runtime_library_observation"] = verify_loaded_runtime_libraries(report, host_receipt)
            verified["process"] = process
            verified["isolation_root"] = environment["MHAC_QUALIFICATION_ROOT"]
            result["phases"][phase] = verified
            verify_payload(acquisition["module_path"], manifest["payload"])
            reports[phase], samples_by_phase[phase] = report, samples
            if verified["status"] != "PASS":
                result["status"] = verified["status"]
                result["reason"] = f"{phase} application integration is {verified['status']}"
                if runtime_case["case_id"] == WINDOWS_EDITOR_CASE and isinstance(report.get("error"), str):
                    result["reason"] += ": " + report["error"]
                break
        else:
            require(result["phases"]["save"]["native_session_sha256"] == result["phases"]["restore"]["native_session_sha256"], "native project bytes changed during restore")
            require(reports["save"]["topology"] == reports["restore"]["topology"], "native graph topology differs after fresh-process restore")
            before_parameters, after_parameters = reports["save"]["plugin"]["parameters"], reports["restore"]["plugin"]["parameters"]
            parameter_tolerance = manifest["expected"].get("parameter_tolerance", 1e-6)
            require(len(before_parameters) == len(after_parameters) and all(
                a["id"] == b["id"] and a["name"] == b["name"] and abs(a["value"] - b["value"]) <= parameter_tolerance
                for a, b in zip(before_parameters, after_parameters)), "parameter state differs after fresh-process restore")
            before, after = samples_by_phase["save"], samples_by_phase["restore"]
            require(len(before) == len(after), "fresh-process audio length mismatch")
            delta = max(abs(a - b) for a, b in zip(before, after))
            tolerance = manifest["expected"].get("audio_abs_tolerance", 1e-5)
            require(delta <= tolerance, f"fresh-process render delta {delta} exceeds {tolerance}")
            result["fresh_process_state"] = {"status": "PASS", "maximum_sample_delta": delta,
                                              "tolerance": tolerance, "separate_process_ids": [result["phases"][p]["process"]["pid"] for p in ("save", "restore")]}
            result["negative_controls"] = negative_controls(runtime_case, host, host_receipt, output, timeout)
            require(all(control["status"] == "PASS" for control in result["negative_controls"].values()), "one or more deliberate negative controls failed")
            verify_payload(acquisition["module_path"], manifest["payload"])
            result["optional_checks"] = {phase: {name: status for name, status in result["phases"][phase]["checks"].items()
                                                 if name not in manifest["required_checks"]} for phase in ("save", "restore")}
            if persistence:
                run_edited_restore(runtime_case, host_receipt, executable, acquisition, output, timeout, result, reports)
            result["status"] = "PASS"
    except (QualificationError, OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        result["status"] = "FAIL"
        result["reason"] = str(exc)
    write_json(output / "result.json", result)
    write_junit(output / "junit.xml", result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--host", required=True, choices=("element", "bespoke"))
    parser.add_argument("--host-receipt", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--metadata", type=Path)
    parser.add_argument("--timeout", type=float, default=120)
    args = parser.parse_args()
    try:
        result = run_case(load_json(args.manifest), args.host, load_json(args.host_receipt), args.output,
                          archive=args.archive, metadata=args.metadata, timeout=args.timeout)
    except (QualificationError, OSError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1
    print(json.dumps({"status": result["status"], "host": args.host, "case_id": result["case_id"], "output": str(args.output)}))
    return 0 if result["status"] == "PASS" else 2 if result["status"] in {"BLOCKED", "SKIP"} else 1


if __name__ == "__main__":
    raise SystemExit(main())
