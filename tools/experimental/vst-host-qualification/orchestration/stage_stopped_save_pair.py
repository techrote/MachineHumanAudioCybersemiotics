"""Stage the paired Windows run under equally short runner-owned paths."""
from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from stopped_save_component_audit import require

ARMS = (("control-off", "of", "0"), ("intervention-on", "on", "1"))
MAX_BINARY_PATH = 220
EXCLUDED = {"actions-artifact.zip", "distribution", "isolated", "outer"}


def staged_arms(runner_temp):
    root = Path(tempfile.mkdtemp(prefix="m842-", dir=runner_temp)).resolve()
    if len(str(root)) > 55:
        root.rmdir()
        require(False, "runner temp root is too long for the controlled Windows test")
    return root, [(label, root / short, flag) for label, short, flag in ARMS]


def ignore_payload(directory, names):
    return [name for name in names if name in EXCLUDED or Path(directory, name).is_symlink()]


def windows_units(path):
    return len(str(path).encode("utf-16-le")) // 2


def projected_paths(arms, fixture_root):
    request = json.loads((fixture_root / "stopped-save-841-request.json").read_text(encoding="utf-8"))
    rows = []
    for rel in request["platforms"]["windows-x64"]["cases"]:
        manifest = json.loads((fixture_root / rel).read_text(encoding="utf-8"))
        lengths = []
        for label, arm, _ in arms:
            binary = (arm / "campaign" / manifest["case_id"] / "input" /
                      "distribution" / manifest["bundle_path"] / manifest["module_binary"])
            units = windows_units(binary)
            lengths.append(units)
            rows.append({"arm": label, "case": manifest["case_id"],
                         "binary_path": str(binary), "utf16_units": units})
        require(len(lengths) == 2 and lengths[0] == lengths[1], "unequal projected arm paths")
    require(rows, "empty projected binary inventory")
    return rows


def run():
    require(os.name == "nt", "this staging runner requires Windows")
    require("MHAC_STOPPED_SAVE_FLUSH" not in os.environ, "unexpected inherited diagnostic flag")
    evidence = Path("host-evidence").resolve()
    receipt = evidence / "host-build.json"
    staging = {"root": None, "max_binary_path_utf16_units": MAX_BINARY_PATH, "arms": {},
               "preflight": {"status": "BLOCKED", "paths": []}}
    root = None
    try:
        root, arms = staged_arms(Path(os.environ["RUNNER_TEMP"]).resolve())
        staging["root"] = str(root)
        rows = projected_paths(arms, Path(__file__).resolve().parents[1])
        staging["preflight"]["paths"] = rows
        require(all(row["utf16_units"] <= MAX_BINARY_PATH for row in rows),
                "projected binary exceeds controlled UTF-16 path limit")
        staging["preflight"]["status"] = "PASS"
        for label, arm, flag in arms:
            arm.mkdir()
            environment = {**os.environ, "MHAC_STOPPED_SAVE_REQUEST": flag}
            staging["arms"][label] = {"directory": str(arm), "utf16_units": windows_units(arm)}
            try:
                with (arm / "campaign-console.log").open("wb") as stream:
                    proc = subprocess.run([
                        sys.executable, str(Path(__file__).with_name("campaign.py").resolve()),
                        "--host", "element", "--platform", "windows-x64",
                        "--request", "stopped-save-841-request.json",
                        "--host-receipt", str(receipt), "--output", str(arm / "campaign"),
                    ], env=environment, stdout=stream, stderr=subprocess.STDOUT, check=False)
                code = proc.returncode
            except OSError as exc:
                staging["arms"][label]["launch_error"] = str(exc)
                code = 125
            (arm / "exit-code.txt").write_text(f"{code}\n", encoding="utf-8")
            shutil.copytree(arm, evidence / label, ignore=ignore_payload)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        if staging["preflight"]["status"] != "PASS":
            staging["preflight"]["reason"] = str(exc)
            if root is not None:
                root.rmdir()  # no arm or payload has been created
        raise
    finally:
        (evidence / "paired-staging.json").write_text(json.dumps(staging, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    run()
