"""Execute an explicit reviewed campaign; preserve BLOCKED lanes as non-PASS."""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

from common import QualificationError, confined, load_json, require, write_json
from run import ROOT, run_case, write_junit
from native_editor_windows import CASE as WINDOWS_EDITOR_CASE


def case_output_name(manifest, host):
    # Campaign 22 scanned the correct module but could not instantiate it.
    # Keep the case identity and all payload pins, vary only the filesystem
    # prefix for this diagnostic; the previous passing core path was shorter.
    if (host == "element" and manifest["platform"] == "windows-x64"
            and manifest["case_id"] == WINDOWS_EDITOR_CASE):
        return "r14-pp-win-ed"
    return manifest["case_id"]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--request", default="campaign-request.json")
    parser.add_argument("--host", required=True, choices=("element", "bespoke"))
    parser.add_argument("--platform", required=True, choices=("windows-x64", "linux-x86_64"))
    parser.add_argument("--host-receipt", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--case", help="Run exactly one case_id from the reviewed request")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    summary = {"schema_version": 1, "host": args.host, "platform": args.platform, "status": "FAIL", "cases": [],
               "qualification_kind": "instrumented-application", "promotion_authorized": False}
    try:
        request = load_json(confined(ROOT, args.request))
        require(request.get("schema_version") == 1, "unsupported campaign schema")
        summary["campaign_id"] = request["campaign_id"]
        summary["sequence"] = request["sequence"]
        require(args.host_receipt.is_file(), "host build receipt absent")
        host = load_json(args.host_receipt)
        summary["host_build_status"] = host.get("status", "FAIL")
        require(host.get("status") == "PASS", "host build failed; see host-build.json and log")
        lane = request["platforms"][args.platform]
        if lane.get("status") == "BLOCKED":
            require(bool(lane.get("reason")) and not lane.get("cases"), "blocked lane must have reason and no fabricated cases")
            summary["status"], summary["reason"] = "BLOCKED", lane["reason"]
        else:
            manifests = [load_json(confined(ROOT, path)) for path in lane.get("cases", [])]
            require(manifests, "empty campaign cannot pass")
            if args.case:
                manifests = [m for m in manifests if m["case_id"] == args.case]
                require(len(manifests) == 1, "target case absent/duplicated in reviewed campaign")
            names = [case_output_name(m, args.host) for m in manifests]
            require(len(set(names)) == len(names), "campaign output directory collision")
            for manifest, name in zip(manifests, names):
                require(manifest["platform"] == args.platform, "campaign platform/substitution mismatch")
                result = run_case(manifest, args.host, host, args.output / name)
                summary["cases"].append({"case_id": result["case_id"], "status": result["status"],
                                         "reason": result.get("reason"), "result": f"{name}/result.json"})
            statuses = {case["status"] for case in summary["cases"]}
            summary["status"] = "FAIL" if "FAIL" in statuses else "BLOCKED" if statuses & {"BLOCKED", "SKIP"} else "PASS"
        write_json(args.output / "campaign.json", summary)
        write_junit(args.output / "campaign-junit.xml", summary)
    except (QualificationError, OSError, ValueError, KeyError) as exc:
        summary["status"], summary["reason"] = "FAIL", str(exc)
        write_json(args.output / "campaign.json", summary)
        write_junit(args.output / "campaign-junit.xml", summary)
    print(f"{args.host}/{args.platform}: {summary['status']} {summary.get('reason', '')}")
    return 0 if summary["status"] == "PASS" else 2 if summary["status"] == "BLOCKED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
