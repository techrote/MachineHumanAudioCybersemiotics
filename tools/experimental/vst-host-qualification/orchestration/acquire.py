"""Acquire a literal Actions artifact and establish its reviewed identity."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess

from common import (CID, REPOSITORY, QualificationError, confined, load_json, load_sdk_json, require,
                    safe_extract, sha256, validate_manifest, verify_architecture,
                    verify_payload, write_json)


def github_json(endpoint):
    result = subprocess.run(["gh", "api", endpoint], stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            timeout=120, check=False)
    require(result.returncode == 0, f"GitHub API failed ({endpoint}): {result.stderr.decode(errors='replace')[-3000:]}")
    require(len(result.stdout) <= 16 * 1024 * 1024, "oversized GitHub metadata")
    try:
        return json.loads(result.stdout)
    except ValueError as exc:
        raise QualificationError(f"invalid GitHub JSON for {endpoint}") from exc


def fetch_metadata(manifest):
    source = manifest["source"]
    artifact = manifest["artifact"]
    prefix = f"repos/{REPOSITORY}"
    return {
        "artifact": github_json(f"{prefix}/actions/artifacts/{artifact['id']}"),
        "run": github_json(f"{prefix}/actions/runs/{artifact['run_id']}"),
        "commit": github_json(f"{prefix}/git/commits/{source['sha']}"),
    }


def verify_metadata(manifest, metadata):
    expected = manifest["artifact"]
    source = manifest["source"]
    artifact, run, commit = (metadata[k] for k in ("artifact", "run", "commit"))
    require(artifact.get("id") == expected["id"] and artifact.get("name") == expected["name"], "artifact ID/name mismatch")
    require(not artifact.get("expired", True), "artifact expired or expiry unavailable")
    require(artifact.get("workflow_run", {}).get("id") == expected["run_id"], "artifact belongs to another workflow run")
    require(artifact.get("workflow_run", {}).get("head_sha") == source["sha"], "artifact belongs to another source SHA")
    digest = artifact.get("digest")
    require(digest in (None, "sha256:" + expected["sha256"]), "GitHub artifact digest mismatch")
    require(run.get("id") == expected["run_id"] and run.get("head_sha") == source["sha"], "producer run/source mismatch")
    require(run.get("repository", {}).get("full_name") == REPOSITORY, "producer repository mismatch")
    require(run.get("status") == "completed" and run.get("conclusion") == "success", "producer workflow is not completed/success")
    require(commit.get("sha") == source["sha"] and commit.get("tree", {}).get("sha") == source["tree"], "source commit/tree mismatch")
    return {"artifact_id": expected["id"], "run_id": expected["run_id"],
            "source_sha": source["sha"], "source_tree": source["tree"],
            "producer_status": run["status"], "producer_conclusion": run["conclusion"],
            "github_digest": digest}


def download_artifact(manifest, destination):
    destination = Path(destination)
    require(not destination.exists(), "refusing to overwrite downloaded archive")
    with destination.open("xb") as stream:
        result = subprocess.run(["gh", "api", f"repos/{REPOSITORY}/actions/artifacts/{manifest['artifact']['id']}/zip"],
                                stdin=subprocess.DEVNULL, stdout=stream, stderr=subprocess.PIPE,
                                timeout=300, check=False)
    require(result.returncode == 0, f"artifact download failed: {result.stderr.decode(errors='replace')[-3000:]}")


def verify_moduleinfo(bundle, manifest):
    moduleinfo = confined(bundle, "Contents/Resources/moduleinfo.json")
    data, trailing_commas = load_sdk_json(moduleinfo)
    classes = data.get("Classes", [])
    require(isinstance(classes, list), "moduleinfo Classes missing")
    cids = [item.get("CID", "").upper() for item in classes]
    require(all(CID.fullmatch(cid) for cid in cids), "malformed moduleinfo CID")
    plugin = manifest["plugin"]
    require(plugin["class_id"] in cids and plugin["controller_id"] in cids, "moduleinfo expected classes absent")
    processor = next(item for item in classes if item["CID"].upper() == plugin["class_id"])
    require(processor.get("Name") == plugin["name"], "moduleinfo expected plugin name mismatch")
    return {"path": str(moduleinfo), "sha256": sha256(moduleinfo), "cids": cids,
            "sdk_trailing_commas": trailing_commas,
            "limit": "Packaging identity only. The adapter must also interrogate the actual instantiated component."}


def acquire(manifest, output, *, archive=None, metadata_file=None):
    validate_manifest(manifest)
    output = Path(output).resolve()
    require(not output.exists(), f"acquisition directory exists: {output}")
    output.mkdir(parents=True)
    metadata = load_json(metadata_file) if metadata_file else fetch_metadata(manifest)
    identity = verify_metadata(manifest, metadata)
    write_json(output / "github-metadata.json", metadata)
    if archive is None:
        archive = output / "actions-artifact.zip"
        download_artifact(manifest, archive)
    archive = Path(archive).resolve()
    require(sha256(archive) == manifest["artifact"]["sha256"], "outer archive SHA256 mismatch")
    extracted = safe_extract(archive, output / "outer")
    inner_receipt = None
    if "inner_archive" in manifest["artifact"]:
        inner = manifest["artifact"]["inner_archive"]
        inner_path = confined(extracted, inner["path"])
        require(sha256(inner_path) == inner["sha256"], "inner archive SHA256 mismatch")
        extracted = safe_extract(inner_path, output / "distribution")
        inner_receipt = {"path": str(inner_path), "sha256": inner["sha256"]}
    bundle = confined(extracted, manifest["bundle_path"])
    payload = verify_payload(bundle, manifest["payload"])
    binary = confined(bundle, manifest["module_binary"])
    verify_architecture(binary, manifest["platform"])
    moduleinfo = verify_moduleinfo(bundle, manifest)
    receipt = {"schema_version": 1, "case_id": manifest["case_id"], "status": "PASS",
               "disposition": manifest["disposition"], "promotion_authorized": False,
               "metadata_mode": "saved-api-receipt" if metadata_file else "live-github-api",
               "identity": identity, "outer_archive": {"path": str(archive), "sha256": sha256(archive)},
               "inner_archive": inner_receipt, "module_path": str(bundle),
               "module_binary": str(binary), "module_binary_sha256": sha256(binary),
               "payload": payload, "moduleinfo": moduleinfo}
    write_json(output / "acquisition.json", receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--metadata", type=Path, help="Saved exact GitHub API receipt for offline replay; not a new API verification")
    args = parser.parse_args()
    try:
        receipt = acquire(load_json(args.manifest), args.output, archive=args.archive, metadata_file=args.metadata)
        print(json.dumps({"status": "PASS", "module_path": receipt["module_path"]}))
        return 0
    except (QualificationError, OSError, ValueError, subprocess.SubprocessError) as exc:
        args.output.mkdir(parents=True, exist_ok=True)
        write_json(args.output / "acquisition-failure.json", {"status": "FAIL", "reason": str(exc)})
        print(str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
