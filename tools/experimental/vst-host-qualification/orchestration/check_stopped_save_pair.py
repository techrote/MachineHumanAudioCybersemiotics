"""Audit #842 stopped-save control/intervention without crediting synthetic evidence."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
from stopped_save_component_audit import CASES, audit, require

EVIDENCE = Path("host-evidence")
BUILD = Path(".mhac-hosts/element-diagnostic/build")
EXPECTED = (
    "73ab9725ded3c0077ce03a796c5422f24566780bca56195feb4bf87b337f12f4",
    "b17bf8e2385e1cab8b6c556051b91caa0d93a27e01a9393a16a57917ce048076",
)
PREFIXES = ("MHAC_STOPPED_FLUSH_", "MHAC_STOPPED_SAVE_SCOPE_")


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
    for row in source["files"]:
        path = BUILD / "mhac-stopped-save-juce" / row["path"]
        require(digest(path) == row["instrumented_sha256"], "instrumented file changed after build")
    return {"executable_sha256": host["executable_sha256"], "translation_units": sorted(set(selected)),
            "host_receipt_sha256": digest(EVIDENCE / "host-build.json")}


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
