#!/usr/bin/env python3
"""Prepare an diagnostic Windows stopped-save host-source copy. Never edit a pinned checkout."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
import shutil

SPEC = Path(__file__).with_name("stopped_save_juce_spec.json")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode("ascii") + b"\0" + data).hexdigest()


def patch(raw, record):
    if blob(raw) != record["git_blob"]:
        raise RuntimeError("Stopped-save source blob differs from approved pin: " + record["path"])
    text = raw.decode("utf-8")
    newline = "\r\n" if "\r\n" in text else "\n"
    normalized = text.replace("\r\n", "\n")
    if normalized.replace("\n", newline) != text:
        raise RuntimeError("Mixed line endings in stopped-save source")
    for old, new in record["edits"]:
        if normalized.count(old) != 1:
            raise RuntimeError("Nonunique stopped-save anchor: " + old)
        normalized = normalized.replace(old, new, 1)
    return normalized.replace("\n", newline).encode("utf-8")


def prepare(source, destination):
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    if destination.exists():
        raise RuntimeError("Stopped-save copy already exists; use a fresh diagnostic build root")
    prepared = []
    for record in spec["files"]:
        path = Path(record["path"])
        raw = (source / path).read_bytes()
        prepared.append((record, raw, patch(raw, record)))
    shutil.copytree(source, destination, symlinks=True, ignore=shutil.ignore_patterns(".git"))
    receipts = []
    for record, raw, changed in prepared:
        path = Path(record["path"])
        if (destination / path).read_bytes() != raw:
            raise RuntimeError("Copied stopped-save source differs from pristine input")
        (destination / path).write_bytes(changed)
        if (source / path).read_bytes() != raw:
            raise RuntimeError("Pristine source changed during stopped-save preparation")
        receipts.append({"path": str(path), "git_blob": record["git_blob"],
                         "original_sha256": digest(raw), "instrumented_sha256": digest(changed)})
    return {"scope": "diagnostic host source copy only; no plugin or stock app repair",
            "juce_commit": spec["juce_commit"], "spec_sha256": digest(SPEC.read_bytes()),
            "files": receipts}
