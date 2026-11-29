#!/usr/bin/env python3
"""Admit a PR-triggered campaign only when its fixed watched blobs changed."""
from __future__ import annotations
import argparse
import json
import math
import os
from pathlib import Path
import re
import subprocess
import time
import urllib.error
import urllib.request

REPOSITORY = "techrote/MachineHumanAudioCybersemiotics"
REPOSITORY_ID = 1404342627
BASE = "tools/experimental/vst-host-qualification/"
WATCHED = {
    "hosts": (BASE + "campaign-request.json", ".github/workflows/vst-independent-hosts.yml",
              ".github/workflows/vst-independent-hosts-request.yml"),
    "inspection": (BASE + "inspection-request.json", BASE + "reporting/inspect_artifacts.py",
                   BASE + "reporting/audit_element.py", ".github/workflows/vst-independent-hosts-evidence.yml"),
    "completed-lane": (BASE + "completed-lane-inspection-request.json",
                       BASE + "reporting/inspect_completed_lane.py", BASE + "reporting/inspect_artifacts.py",
                       BASE + "reporting/audit_element.py", BASE + "reporting/audit_element_campaign9.py",
                       BASE + "reporting/audit_bespoke_campaign9.py",
                       BASE + "reporting/audit_element_campaign10.py",
                       BASE + "reporting/audit_bespoke_campaign10.py",
                       BASE + "reporting/campaign10_tests/test_element_campaign10_audit.py",
                       BASE + "reporting/campaign10_tests/test_bespoke_campaign10_audit.py",
                       BASE + "reporting/completed_lane_tests/test_completed_lane.py",
                       BASE + "reporting/completed_lane_tests/test_hosted_suite_inventory.py",
                       BASE + "reporting/completed_lane_tests/test_native_crash_selection.py",
                       BASE + "reporting/tts001_state.py",
                       BASE + "reporting/tts001_state_tests/test_tts001_state.py",
                       BASE + "fixtures/instruments/logos-default-phrase-linux-native-initial-midi.json",
                       BASE + "fixtures/instruments/logos-default-phrase-windows-native-initial-midi.json",
                       BASE + "fixtures/instruments/articulum-manual-tract-linux-native-initial-midi.json",
                       BASE + "fixtures/instruments/articulum-manual-tract-windows-native-initial-midi.json",
                       BASE + "reporting/campaign9_tests/test_element_campaign9_audit.py",
                       BASE + "reporting/campaign9_tests/test_bespoke_audit.py",
                       ".github/workflows/vst-independent-hosts-lane-evidence.yml"),
    "tts001-distribution": (BASE + "tts001-distribution-inspection-request.json",
                           BASE + "reporting/inspect_tts001_distribution.py",
                           BASE + "reporting/tts001_distribution_tests/test_inspect_tts001_distribution.py",
                           BASE + "reporting/inspect_distribution.py", BASE + "reporting/inspect_artifacts.py",
                           BASE + "orchestration/common.py", BASE + "reporting/pr_admission.py",
                           BASE + "reporting/distribution_tests/test_inspect_distribution.py",
                           ".github/workflows/vst-independent-hosts-tts001-intake.yml"),
    "distribution": (BASE + "distribution-inspection-request.json", BASE + "reporting/inspect_distribution.py",
                     BASE + "reporting/inspect_artifacts.py", BASE + "orchestration/common.py",
                     ".github/workflows/vst-independent-hosts-distribution-inspection.yml"),
}

def require(value, message):
    if not value:
        raise ValueError(message)

def exact_sha(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value) is not None and value != "0" * 40

def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate JSON key")
        result[key] = value
    return result

def finite(value):
    result = float(value)
    require(math.isfinite(result), "non-finite JSON number")
    return result

def strict_json(raw):
    def reject(value):
        raise ValueError("non-finite JSON constant")
    return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique,
                      parse_float=finite, parse_constant=reject)

def comparison_heads(event, checkout_sha):
    require(isinstance(event, dict), "event must be an object")
    repository = event.get("repository", {})
    pr = event.get("pull_request", {})
    require(repository.get("full_name") == REPOSITORY and repository.get("id") == REPOSITORY_ID,
            "event repository differs from the fixed principal repository")
    head, base = pr.get("head", {}), pr.get("base", {})
    require(head.get("repo", {}).get("full_name") == REPOSITORY and
            base.get("repo", {}).get("full_name") == REPOSITORY,
            "PR head/base repository differs from this admission scope")
    current = head.get("sha")
    require(exact_sha(current) and current == checkout_sha, "event head differs from immutable checkout")
    action = event.get("action")
    if action == "synchronize":
        previous = event.get("before")
        require(exact_sha(previous), "synchronize event has no valid previous-head evidence")
        require(exact_sha(event.get("after")) and event["after"] == current,
                "synchronize after SHA differs from current PR head")
        basis = "actual-synchronize-before-to-head"
    elif action in {"opened", "reopened"}:
        previous = base.get("sha")
        require(exact_sha(previous), "initial PR event has no valid base commit")
        basis = "explicit-initial-pr-base-to-head"
    else:
        raise ValueError("unsupported pull-request action")
    return {"action": action, "before": previous, "head": current, "comparison_basis": basis}

def decide(profile, previous, current):
    watched = WATCHED[profile]
    require(set(previous) == set(current) == set(watched), "watched-file inventory differs")
    for path in watched:
        require(previous[path] is None or exact_sha(previous[path]), "invalid prior watched blob")
        require(exact_sha(current[path]), "required current watched file missing or invalid: " + path)
    changed = [path for path in watched if previous[path] != current[path]]
    return {"decision": "RUN" if changed else "SKIP", "run": bool(changed),
            "reason": "fixed watched blobs changed in this update" if changed else
                      "fixed watched blobs are unchanged in this update",
            "changed_paths": changed, "before_blobs": previous, "head_blobs": current}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, msg, headers, newurl):
        return None

class GitHubTrees:
    def __init__(self, token):
        self.token = token
        self.opener = urllib.request.build_opener(NoRedirect())
        self.deadline = time.monotonic() + 120
        self.requests = 0
        self.trees = {}

    def get(self, path):
        require(path.startswith("/git/") and not path.startswith("//"), "API scope invalid")
        require(time.monotonic() < self.deadline and self.requests < 32, "admission API time/count bound reached")
        self.requests += 1
        request = urllib.request.Request("https://api.github.com/repos/" + REPOSITORY + path,
                    headers={"Accept": "application/vnd.github+json", "Accept-Encoding": "identity",
                             "Authorization": "Bearer " + self.token, "X-GitHub-Api-Version": "2022-11-28"})
        try:
            with self.opener.open(request, timeout=min(15, max(0.5, self.deadline-time.monotonic()))) as response:
                require(response.status == 200, "unexpected GitHub status")
                raw = bytearray()
                while True:
                    require(time.monotonic() < self.deadline, "admission API deadline reached")
                    chunk = response.read(min(65536, 2*1024*1024+1-len(raw)))
                    if not chunk:
                        break
                    raw.extend(chunk)
                    require(len(raw) <= 2*1024*1024, "Git object response exceeds bound")
        except urllib.error.HTTPError as error:
            raise RuntimeError("Git object HTTP status " + str(error.code)) from None
        except urllib.error.URLError:
            raise RuntimeError("Git object connection failed") from None
        value = strict_json(bytes(raw))
        require(isinstance(value, dict), "Git object response is not an object")
        return value

    def commit_tree(self, commit):
        require(exact_sha(commit), "invalid immutable commit")
        value = self.get("/git/commits/" + commit)
        require(value.get("sha") == commit and exact_sha(value.get("tree", {}).get("sha")),
                "live commit/tree identity mismatch")
        return value["tree"]["sha"]

    def tree(self, sha):
        if sha not in self.trees:
            value = self.get("/git/trees/" + sha)
            require(value.get("sha") == sha and value.get("truncated") is False and
                    isinstance(value.get("tree"), list) and len(value["tree"]) <= 4096,
                    "incomplete or oversized Git tree")
            self.trees[sha] = value["tree"]
        return self.trees[sha]

    def blob_at(self, root, path):
        tree = root
        parts = path.split("/")
        for index, part in enumerate(parts):
            matches = [entry for entry in self.tree(tree) if entry.get("path") == part]
            require(len(matches) <= 1, "ambiguous Git tree entry")
            if not matches:
                return None
            entry = matches[0]
            require(exact_sha(entry.get("sha")), "invalid Git entry identity")
            if index == len(parts)-1:
                require(entry.get("type") == "blob" and entry.get("mode") in {"100644", "100755"},
                        "watched file is not a regular Git blob")
                return entry["sha"]
            require(entry.get("type") == "tree" and entry.get("mode") == "040000",
                    "watched-file ancestor is not a Git tree")
            tree = entry["sha"]
        raise ValueError("empty watched path")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", required=True, choices=tuple(WATCHED))
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = {"schema_version": 1, "profile": args.profile, "decision": "HOLD", "run": False,
              "qualification_credit": False, "promotion_authorized": False}
    exit_code = 1
    try:
        require(os.environ.get("GITHUB_EVENT_NAME") == "pull_request", "only actual pull_request events are admitted")
        expected = os.environ.get("EXPECTED_HEAD_SHA", "")
        require(exact_sha(expected), "immutable expected head missing")
        actual = subprocess.check_output(["git", "-C", str(Path(__file__).resolve().parent),
                                          "rev-parse", "HEAD"], timeout=10).decode().strip()
        require(actual == expected, "checked-out helper source differs from event head")
        event_path = Path(os.environ["GITHUB_EVENT_PATH"])
        require(event_path.stat().st_size <= 1024*1024, "event payload exceeds bound")
        heads = comparison_heads(strict_json(event_path.read_bytes()), actual)
        result.update(heads)
        token = os.environ.get("GH_TOKEN", "")
        require(token, "read-only GitHub token missing")
        api = GitHubTrees(token)
        roots = {name: api.commit_tree(heads[name]) for name in ("before", "head")}
        previous = {path: api.blob_at(roots["before"], path) for path in WATCHED[args.profile]}
        current = {path: api.blob_at(roots["head"], path) for path in WATCHED[args.profile]}
        result.update(decide(args.profile, previous, current))
        result.update({"before_tree": roots["before"], "head_tree": roots["head"],
                       "api_request_count": api.requests})
        exit_code = 0
    except Exception as error:
        result.update({"error_type": type(error).__name__, "reason": str(error)})
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes((json.dumps(result, sort_keys=True, indent=2, allow_nan=False)+"\n").encode())
    # Only a literal boolean is sent to GITHUB_OUTPUT; artifact/event text cannot enter it.
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as stream:
            stream.write("run=" + ("true" if exit_code == 0 and result["run"] else "false") + "\n")
    print(json.dumps(result, sort_keys=True, ensure_ascii=True, allow_nan=False))
    return exit_code

if __name__ == "__main__":
    raise SystemExit(main())
