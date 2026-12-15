"""Audit #842 stopped-save control/intervention without crediting synthetic evidence."""
from __future__ import annotations
import argparse
import hashlib
import json
import ntpath
import re
from pathlib import Path
from stopped_save_component_audit import ARTIFACT, CASES, SOURCE, audit, require
from stage_stopped_save_pair import ARMS, MAX_BINARY_PATH, windows_units

EVIDENCE = Path("host-evidence")
BUILD = Path(".mhac-hosts/element-diagnostic/build")
EXPECTED = (
    "73ab9725ded3c0077ce03a796c5422f24566780bca56195feb4bf87b337f12f4",
    "b17bf8e2385e1cab8b6c556051b91caa0d93a27e01a9393a16a57917ce048076",
)
PREFIXES = ("MHAC_STOPPED_FLUSH_", "MHAC_STOPPED_SAVE_SCOPE_")
EXPECTED_BINARY = {
    "golden-receipt-windows-48k-256-841-stopped": "38f27134a981d3639829918c4f266b9ba338dc04129afb1abe46960165a4afb7",
    "freeze-socket-windows-48k-256-841-stopped": "65d87ec02fb07e6b5e231cd0f1c64d0a8494cb11d70f7b902f0ab53c866e1609",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


class Directory:
    def __init__(self, path):
        self.path = path
    def read(self, path):
        return (self.path / path).read_bytes()


def verified_host():
    host = read_json(EVIDENCE / "host-build.json")
    require(host["status"] == "PASS" and host["cache_reused"] is False, "fresh host was not built")
    require(digest(Path(host["executable"])) == host["executable_sha256"], "host executable identity mismatch")
    commands = read_json(EVIDENCE / "compile-commands.json")
    selected = [row["file"] for row in commands if
                "mhac-stopped-save-juce" in row["file"] and
                Path(row["file"]).name in ("juce_audio_processors_headless.cpp", "juce_audio_processors.cpp")]
    require(selected, "diagnostic JUCE processor translation unit was not selected")
    source = host["stopped_save_juce"]
    require(source["juce_commit"] == "7c9d3783b127263d72bb65fe0a7e2dc8a02a7ac2"
            and source["spec_sha256"] == "976e6367050d6421454690882f90951dc3f24f43c40855ebdc60a34d086a1e42",
            "diagnostic JUCE source/spec pin mismatch")
    require(len(source["files"]) == 1, "wrong diagnostic source inventory")
    row = source["files"][0]
    name = "modules/juce_audio_processors_headless/format_types/juce_VST3PluginFormatImpl.h"
    require(row["path"].replace("\\", "/") == name
            and row["git_blob"] == "feeb930012d3b3eb116712567e3f5c909629b143"
            and row["original_sha256"] == "55766ebcffe577d4133eb0a7ec05c6feb142adb5cbbdb3ecb0ff2eb6e27bf406"
            and row["instrumented_sha256"] == "f86aa5c33a5cbdf8ec5a702c90ad741244f5102c6451a0f914e6b07d0eb74491",
            "diagnostic header provenance mismatch")
    path = BUILD / "mhac-stopped-save-juce" / name
    require(digest(path) == row["instrumented_sha256"], "instrumented file changed after build")
    return {"executable_sha256": host["executable_sha256"], "translation_units": sorted(set(selected)),
            "host_receipt_sha256": digest(EVIDENCE / "host-build.json")}


def classify_load(root, case, staging):
    directory = root / "campaign" / case
    row = {"case": case, "status": "BLOCKED"}
    try:
        acq = read_json(directory / "input/acquisition.json")
        spec = read_json(directory / "save/case.json")
        report = read_json(directory / "save/adapter.json")
        identity = acq["identity"]
        plugin = report.get("plugin", {})
        bundle, binary = (acq[name] for name in ("module_path", "module_binary"))
        row.update(binary_path=binary, path_units=windows_units(binary),
                   binary_sha256=acq.get("module_binary_sha256"),
                   loaded_path=report.get("loaded_module_path"), adapter_error=report.get("error"))
        require(acq["status"] == "PASS" and acq["case_id"] == case
                and identity["artifact_id"] == 15341395096 and identity["run_id"] == 46338168411
                and identity["source_sha"] == SOURCE and identity["github_digest"] == "sha256:" + ARTIFACT
                and re.fullmatch(r"[0-9a-f]{64}", row["binary_sha256"] or ""),
                "exact acquisition receipt not proven")
        require(row["binary_sha256"] == EXPECTED_BINARY[case],
                "binary digest differs from frozen manifest")
        require(ntpath.isabs(binary) and ntpath.commonpath([ntpath.normcase(binary),
                ntpath.normcase(staging)]) == ntpath.normcase(staging)
                and row["path_units"] <= MAX_BINARY_PATH, "binary is outside the controlled short staging path")
        require(report["case_id"] == spec["case_id"] == case
                and report["invocation_id"] == spec["invocation_id"]
                and report["host"] == "element" and report["phase"] == "save", "stale or mismatched save receipt")
        require(report["checks"]["identity"]["status"] == "PASS",
                report.get("error") or "real plugin runtime identity not proven")
        loaded = ntpath.normcase(report["loaded_module_path"])
        require(loaded in {ntpath.normcase(bundle), ntpath.normcase(binary)}, "real plugin loaded from the wrong path")
        require(plugin["class_id"] == CASES[case][1] == spec["plugin"]["class_id"]
                and plugin["controller_id"] == spec["plugin"]["controller_id"]
                and plugin["name"] == spec["plugin"]["name"] and plugin["type"] == spec["plugin"]["type"],
                "wrong instantiated plugin identity")
        row["status"] = "PASS"
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        row["reason"] = str(exc)
    return row


def verified_instantiation(evidence):
    staging = read_json(evidence / "paired-staging.json")
    roots = {label: staging["arms"][label]["directory"] for label, _, _ in ARMS}
    rows = {label: [classify_load(evidence / label, case, roots[label]) for case in CASES]
            for label, _, _ in ARMS}
    left, right = rows["control-off"], rows["intervention-on"]
    matched = all(a.get("path_units") is not None and a.get("path_units") == b.get("path_units")
                  and a.get("binary_sha256") and a.get("binary_sha256") == b.get("binary_sha256")
                  for a, b in zip(left, right, strict=True))
    status = "PASS" if matched and all(row["status"] == "PASS" for row in left + right) else "BLOCKED"
    (evidence / "paired-plugin-instantiation.json").write_text(
        json.dumps({"status": status, "matched_path_lengths_and_binary_hashes": bool(matched), "arms": rows},
                   indent=2) + "\n", encoding="utf-8")
    for label, arm_rows in rows.items():
        for row in arm_rows:
            print(f"{label} {row['case']}: {row['status']} {row.get('reason', '')}")
    require(status == "PASS", "Plugin-instantiation prerequisite blocked; see paired-plugin-instantiation.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-only", action="store_true")
    args = parser.parse_args()
    host = verified_host()
    identity_path = EVIDENCE / "paired-build-identity.json"
    if args.build_only:
        identity_path.write_text(json.dumps(host, indent=2) + "\n", encoding="utf-8")
        return
    require(host == read_json(identity_path), "different host identities before and after the pair")
    verified_instantiation(EVIDENCE)
    rows = {}
    for arm, off in (("control-off", True), ("intervention-on", False)):
        root = EVIDENCE / arm
        summary = read_json(root / "campaign/campaign.json")
        require(summary["status"] == ("FAIL" if off else "PASS"), arm + ": wrong campaign status")
        require(len(summary["cases"]) == len(CASES) and
                {row["case_id"]: row["status"] for row in summary["cases"]} ==
                {case: "FAIL" if off else "PASS" for case in CASES}, arm + ": wrong native per-case outcomes")
        require((root / "exit-code.txt").read_text(encoding="utf-8").strip() == ("1" if off else "0"),
                arm + ": unexpected exit")
        rows[arm] = []
        for case, expected in zip(CASES, EXPECTED, strict=True):
            reader = Directory(root)
            result = audit(reader, case, off)
            if off:
                require(result["component_sha256"] == expected, case + ": control component differs from baseline")
                for phase in ("save", "restore"):
                    log = reader.read(f"campaign/{case}/{phase}/process.log").decode("utf-8")
                    require(not any(line.strip().startswith(PREFIXES) for line in log.splitlines()),
                            case + ": unexpected trace in control arm")
            rows[arm].append(result)
    result = {"scope": "instrumented Windows Element #842 causal comparison; no promotion",
              "host": host, "arms": rows}
    (EVIDENCE / "paired-result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print("Paired Windows Element component and restoration audit passed for both fixtures.")


if __name__ == "__main__":
    main()
