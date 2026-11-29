"""Run a bounded real-host startup/refusal diagnostic without a plugin artifact.

This is deliberately separate from module qualification and from negative
controls that require a successful positive hosting baseline.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import uuid

from common import QualificationError, bounded_process, load_json, require, write_json
from diagnostics import collect_bespoke_crash_text
from runtime_libraries import (apply_runtime_environment, verify_loaded_runtime_libraries,
                               verify_runtime_libraries)
from run import (ROOT, check_status, isolated_environment, validate_report,
                 verify_host_receipt, write_junit)


REFUSALS = {
    "element": (1, "Exact extracted module path does not exist"),
    "bespoke": (2, "missing or non-VST3 distribution bundle"),
}
SURFACES = {
    "element": "Real mhac_element executable and JUCE initialization; missing path refused before Element Context construction",
    "bespoke": "Real Bespoke application initialization; missing path refused by instrumented native scan/load entry point",
}


def probe(host, receipt, output, *, timeout=90):
    require(host in REFUSALS, "unknown startup probe host")
    require(isinstance(timeout, (int, float)) and 0 < timeout <= 300, "startup timeout must be within 300 seconds")
    output = Path(output).resolve()
    require(not output.exists(), "startup probe output must be new to prevent stale evidence")
    output.mkdir(parents=True)
    case_id = f"mhac-startup-refusal-{host}"
    invocation_id = str(uuid.uuid4())
    module_qualification = {
        "status": "BLOCKED",
        "reason": "No MHAC distribution was consumed and no positive plugin-hosting baseline was executed",
    }
    result = {
        "schema_version": 1, "host": host, "case_id": case_id,
        "invocation_id": invocation_id, "status": "FAIL",
        "qualification_kind": "startup-refusal-diagnostic",
        "startup_surface": SURFACES[host],
        "artifact_consumed": False, "negative_control_credit": False,
        "milestone_completion_credit": False, "promotion_authorized": False,
        "module_qualification": module_qualification,
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }
    try:
        executable = verify_host_receipt(receipt, host)
        result["host_provenance"] = receipt
        missing_module = output / f"deliberately-absent-{invocation_id}.vst3"
        native_session = output / ("unused.els" if host == "element" else "unused.bsk")
        require(not missing_module.exists(), "probe module path unexpectedly exists")
        # These are only runtime bounds needed to start the real application.
        # No source SHA, distribution identity, payload or plugin CID is invented.
        case = {
            "schema_version": 1, "case_id": case_id,
            "invocation_id": invocation_id, "probe_only": True,
            "module_path": str(missing_module),
            "native_session_path": str(native_session),
            "sample_rate": 48000, "block_size": 256, "frame_count": 256,
            "channels": {"input": 0, "output": 2},
            "input_signal": {"type": "silence", "amplitude": 0},
            "stimuli": [], "parameters": [], "expected": {"peak_max": 1.0},
            "exercise_editor": False,
        }
        case_path, report_path = output / "runtime-case.json", output / "adapter.json"
        write_json(case_path, case)
        environment = isolated_environment(output / "isolated", receipt.get("environment"))
        apply_runtime_environment(environment, receipt)
        if host == "bespoke":
            environment["BESPOKE_DATA_DIR"] = str(output / "isolated" / "bespoke")
        result["isolation_root"] = environment["MHAC_QUALIFICATION_ROOT"]
        process = bounded_process(
            [str(executable), "--mhac-case", str(case_path), "--mhac-output", str(report_path), "--mhac-phase", "save"],
            cwd=receipt.get("working_directory", str(executable.parent)),
            log_path=output / "process.log", timeout=timeout, env=environment,
        )
        result["process"] = process
        if host == "bespoke":
            process["native_crash_diagnostics"] = collect_bespoke_crash_text(environment, output)
        verify_runtime_libraries(receipt, executable, load_json(ROOT / "HOST-LOCK.json")["hosts"][host])
        report = load_json(report_path) if report_path.is_file() else None
        if report is not None:
            result["adapter_report"] = report
        require(not process["timed_out"], "real-host startup probe exceeded its external timeout")
        require(report is not None, f"real host produced no structured refusal (exit {process['returncode']})")
        require(report.get("status") in {"FAIL", "BLOCKED"}, "missing-module startup probe cannot accept a successful plugin report")
        verified, _ = validate_report(report, case, host, "save", output)
        result["adapter_checks"] = verified["checks"]
        require(all(check_status(report, name) != "PASS" for name in ("discovery", "identity", "processing", "state")),
                "startup refusal nevertheless attested plugin qualification")
        require(not report.get("loaded_module_path") and not native_session.exists(),
                "startup refusal unexpectedly loaded a module or saved a native project")
        expected_code, expected_reason = REFUSALS[host]
        require(process["returncode"] == expected_code,
                f"startup exit {process['returncode']} differs from the native refusal exit {expected_code}")
        result["runtime_library_observation"] = verify_loaded_runtime_libraries(report, receipt)
        diagnostic = report.get("error") or report.get("reason") or report.get("detail")
        require(isinstance(diagnostic, str) and bool(diagnostic), "structured startup diagnostic absent")
        if verified["status"] == "BLOCKED":
            result["status"] = "BLOCKED"
            result["reason"] = diagnostic
        else:
            require(diagnostic == expected_reason, f"host failed for an unrelated startup reason: {diagnostic}")
            result["status"] = "PASS"
            result["reason"] = "Real executable returned the exact deliberate missing-module refusal; no plugin was qualified"
            result["expected_refusal"] = {"observed": True, "exit_code": expected_code, "diagnostic": diagnostic}
    except (QualificationError, OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as error:
        result["status"], result["reason"] = "FAIL", str(error)
    write_json(output / "startup-probe.json", result)
    # Keep the non-qualification visible even in JUnit consumers that only
    # display pass/fail/skipped counts.
    junit = {
        **result,
        "phases": {
            "native-startup-refusal": {"status": result["status"], "reason": result.get("reason"), "process": result.get("process", {})},
            "module-qualification": module_qualification,
        },
    }
    write_junit(output / "startup-probe-junit.xml", junit)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", required=True, choices=tuple(REFUSALS))
    parser.add_argument("--host-receipt", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--timeout", type=float, default=90)
    args = parser.parse_args()
    try:
        result = probe(args.host, load_json(args.host_receipt), args.output, timeout=args.timeout)
    except (QualificationError, OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 1
    print(json.dumps({"host": args.host, "startup_diagnostic": result["status"],
                      "module_qualification": "BLOCKED", "output": str(args.output)}))
    return 0 if result["status"] == "PASS" else 2 if result["status"] == "BLOCKED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
