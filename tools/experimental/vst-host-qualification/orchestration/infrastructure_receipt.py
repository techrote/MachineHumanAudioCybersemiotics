"""Keep the gate's code identity distinct from the plugin producer source."""
from __future__ import annotations
import argparse
import os
from pathlib import Path
import subprocess
from common import SHA1, require, sha256, write_json

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--output", required=True, type=Path)
args = parser.parse_args()
expected = os.environ.get("EXPECTED_INFRASTRUCTURE_SHA", "")
require(bool(SHA1.fullmatch(expected)), "literal infrastructure commit required")
root = Path(__file__).resolve().parents[4]
actual = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"], text=True, timeout=30).strip()
require(actual == expected, "checked out infrastructure differs from requested immutable commit")
tree = subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD^{tree}"], text=True, timeout=30).strip()
write_json(args.output, {"schema_version": 1, "status": "PASS", "infrastructure_repository": "techrote/MachineHumanAudioCybersemiotics",
                        "infrastructure_sha": actual, "infrastructure_tree": tree,
                        "checkout_workflow_sha256": sha256(root / ".github/workflows/vst-independent-hosts.yml"),
                        "github_workflow_ref": os.environ.get("GITHUB_WORKFLOW_REF"),
                        "github_workflow_sha": os.environ.get("GITHUB_WORKFLOW_SHA"),
                        "github_event_name": os.environ.get("GITHUB_EVENT_NAME"),
                        "source_identity_rule": "Plugin source SHA/tree are independently supplied and verified by each distribution manifest."})
