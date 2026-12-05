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
    require(len(str(root)) <= 55, "runner temp root is too long for the controlled Windows test")
    return root, [(label, root / short, flag) for label, short, flag in ARMS]


def ignore_payload(directory, names):
    return [name for name in names if name in EXCLUDED or Path(directory, name).is_symlink()]


def windows_units(path):
    return len(str(path).encode("utf-16-le")) // 2


def run():
    require(os.name == "nt", "this staging runner requires Windows")
    require("MHAC_STOPPED_SAVE_FLUSH" not in os.environ, "unexpected inherited diagnostic flag")
    evidence = Path("host-evidence").resolve()
    receipt = evidence / "host-build.json"
    root, arms = staged_arms(Path(os.environ["RUNNER_TEMP"]).resolve())
    staging = {"root": str(root), "max_binary_path_utf16_units": MAX_BINARY_PATH, "arms": {}}
    try:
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
    finally:
        (evidence / "paired-staging.json").write_text(json.dumps(staging, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    run()
