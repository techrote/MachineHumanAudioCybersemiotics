"""Retire only this mission's old Bespoke caches; never execute a host/plugin.

Official API/permission references (verified 2026-11-29):
https://docs.github.com/en/rest/actions/cache
https://docs.github.com/en/actions/how-tos/manage-workflow-runs/manage-caches
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

REPOSITORY = "techrote/MachineHumanAudioCybersemiotics"
REFS = ("refs/pull/832/merge", "refs/heads/mhac-vst-independent-hosts-001")
KEY = re.compile(r"mhac-host-v1-(linux-x86_64|windows-x64)-bespoke-[0-9a-f]{64}")
API_PATH = f"/repos/{REPOSITORY}/actions/caches"
API_VERSION = "2026-03-10"


class Refusal(ValueError):
    pass


class APIError(RuntimeError):
    def __init__(self, status, method):
        self.status = status
        super().__init__(f"GitHub cache API {method} returned HTTP {status}; no credential or policy escalation attempted")


def require(condition, reason):
    if not condition:
        raise Refusal(reason)


def selected(entry):
    return (isinstance(entry, dict) and type(entry.get("id")) is int and entry["id"] > 0 and
            isinstance(entry.get("key"), str) and KEY.fullmatch(entry["key"]) is not None and
            entry.get("ref") in REFS)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, request, fp, code, message, headers, new_url):
        return None


class GitHub:
    def __init__(self, token):
        require(bool(token), "GitHub job token absent")
        self.token, self.deadline = token, time.monotonic() + 240
        self.opener = urllib.request.build_opener(NoRedirect)

    def request(self, method, path, query=None):
        require(time.monotonic() < self.deadline, "cache maintenance exceeded bounded duration")
        require((method == "GET" and path == API_PATH) or
                (method == "DELETE" and re.fullmatch(re.escape(API_PATH) + r"/[1-9][0-9]*", path)),
                "cache API operation outside the maintenance allowlist")
        url = "https://api.github.com" + path
        if query:
            url += "?" + urllib.parse.urlencode(query)
        request = urllib.request.Request(url, method=method, headers={
            "Accept": "application/vnd.github+json", "Authorization": "Bearer " + self.token,
            "X-GitHub-Api-Version": API_VERSION, "User-Agent": "MHAC-owned-cache-retirement"})
        try:
            with self.opener.open(request, timeout=min(20, max(1, self.deadline - time.monotonic()))) as response:
                payload = response.read(2 * 1024 * 1024 + 1)
                require(len(payload) <= 2 * 1024 * 1024, "cache API response exceeds bound")
                require(response.status == (200 if method == "GET" else 204), "unexpected cache API success status")
                return json.loads(payload) if method == "GET" else response.status
        except urllib.error.HTTPError as error:
            raise APIError(error.code, method) from None

    def inventory(self):
        found = {}
        for ref in REFS:
            for page in range(1, 11):
                data = self.request("GET", API_PATH, {"ref": ref, "per_page": 100, "page": page,
                                                       "sort": "created_at", "direction": "asc"})
                require(isinstance(data, dict) and isinstance(data.get("actions_caches"), list), "malformed cache inventory")
                entries = data["actions_caches"]
                require(len(entries) <= 100, "cache inventory page exceeds declared size")
                for entry in entries:
                    require(isinstance(entry, dict) and type(entry.get("id")) is int and entry["id"] > 0 and
                            isinstance(entry.get("key"), str) and isinstance(entry.get("ref"), str), "malformed cache identity")
                    require(entry["ref"] == ref, "cache API returned a different ref than requested")
                    if entry["id"] in found:
                        require(found[entry["id"]] == entry, "cache identity changed during inventory")
                    found[entry["id"]] = entry
                if len(entries) < 100:
                    break
            else:
                raise Refusal("cache inventory exceeds bounded pagination; nothing outside the observed scope is deleted")
        return sorted(found.values(), key=lambda entry: entry["id"])


def execution_context():
    require(os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("GITHUB_REPOSITORY") == REPOSITORY,
            "execution restricted to the principal repository's GitHub Actions job")
    require(os.environ.get("GITHUB_REF") in REFS, "execution ref is outside this mission")
    event = os.environ.get("GITHUB_EVENT_NAME")
    if event == "pull_request":
        data = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
        request = data.get("pull_request", {})
        require(data.get("number") == 832 and request.get("head", {}).get("ref") == "mhac-vst-independent-hosts-001" and
                request.get("head", {}).get("repo", {}).get("full_name") == REPOSITORY,
                "cleanup refuses a different pull request or fork checkout")
    else:
        require(event == "workflow_dispatch" and os.environ["GITHUB_REF"] == REFS[1], "cleanup trigger outside mission authority")
    expected = os.environ.get("MHAC_EXPECTED_INFRASTRUCTURE_SHA", "")
    require(re.fullmatch(r"[0-9a-f]{40}", expected), "literal cleanup implementation SHA required")
    actual = subprocess.run(["git", "rev-parse", "HEAD"], check=True, capture_output=True, text=True, timeout=10).stdout.strip()
    require(actual == expected, "cleanup checkout differs from the exact trusted mission revision")
    return {"repository": REPOSITORY, "ref": os.environ["GITHUB_REF"], "event": event, "implementation_sha": actual,
            "workflow_run_id": os.environ.get("GITHUB_RUN_ID")}


def retire(client, receipt, persist, execute):
    receipt["before"] = client.inventory()
    targets = [entry for entry in receipt["before"] if selected(entry)]
    require(len(targets) <= 32, "selected cache count exceeds this mission's retirement bound")
    receipt["selected"] = targets
    persist()
    if not execute:
        receipt.update(status="SKIP", reason="Read-only inventory; no deletion requested")
        persist()
        return
    for entry in targets:
        require(selected(entry), "cache identity outside exact retirement scope")
        outcome = {"id": entry["id"], "key": entry["key"], "ref": entry["ref"], "status": "attempting"}
        receipt["deletions"].append(outcome)
        persist()
        try:
            outcome.update(http_status=client.request("DELETE", f"{API_PATH}/{entry['id']}"), status="deleted")
        except APIError as error:
            outcome.update(http_status=error.status, status="blocked" if error.status in (401, 403) else "failed")
            if error.status == 404:
                outcome["status"] = "already_absent_at_delete"
            else:
                persist()
                raise
        persist()
    receipt["after"] = client.inventory()
    receipt["remaining_selected"] = [entry for entry in receipt["after"] if selected(entry)]
    require(not receipt["remaining_selected"], "matching mission caches remain or appeared during cleanup; retirement not verified")
    receipt.update(status="PASS", reason="All observed exact-scope legacy caches are absent in the final inventory",
                   removed_ids_verified=[entry["id"] for entry in targets])
    persist()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--execute", action="store_true")
    args = parser.parse_args()
    receipt = {"schema_version": 1, "status": "FAIL", "repository": REPOSITORY, "allowed_refs": REFS,
               "allowed_key_fullmatch": KEY.pattern, "api_version": API_VERSION, "execute": args.execute,
               "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(), "deletions": [],
               "host_or_plugin_executed": False, "scope": "Only this mission's reproducible Bespoke build caches"}
    receipt.update(before=None, after=None)
    def persist():
        args.output.parent.mkdir(parents=True, exist_ok=True)
        temporary = args.output.with_suffix(".tmp")
        temporary.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        temporary.replace(args.output)
    persist()
    client = None
    try:
        if args.execute:
            receipt["execution_context"] = execution_context()
        client = GitHub(os.environ.get("GH_TOKEN"))
        retire(client, receipt, persist, args.execute)
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        receipt.update(status="BLOCKED" if isinstance(error, APIError) and error.status in (401, 403, 404) else "FAIL", reason=str(error))
        if client is not None and receipt["before"] is not None and receipt["after"] is None:
            try:
                receipt["after"] = client.inventory()
            except (OSError, ValueError, RuntimeError) as inventory_error:
                receipt["after_inventory_error"] = str(inventory_error)
    receipt["finished_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    persist()
    print(json.dumps({"status": receipt["status"], "output": str(args.output), "reason": receipt.get("reason")}))
    return 0 if receipt["status"] in {"PASS", "SKIP"} else 2 if receipt["status"] == "BLOCKED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
