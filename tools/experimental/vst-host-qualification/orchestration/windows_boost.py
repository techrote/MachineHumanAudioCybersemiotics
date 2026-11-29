"""Provision pinned official Boost source headers for Element on Windows.

No executable installer, precompiled library, or ambient runner SDK is used.
"""
from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import stat
import time
import urllib.request
import zipfile

from common import canonical_hash, confined, hash_tree, load_json, require, safe_relative, sha256, write_json

ROOT = Path(__file__).resolve().parents[1]


def download(url, destination):
    deadline = time.monotonic() + 600
    total = 0
    with urllib.request.urlopen(url, timeout=60) as response, destination.open("xb") as output:
        require(response.geturl().startswith("https://"), "Boost download redirected away from HTTPS")
        while True:
            require(time.monotonic() < deadline, "Boost download exceeded time bound")
            block = response.read(1024 * 1024)
            if not block:
                break
            total += len(block)
            require(total <= 512 * 1024**2, "Boost source archive exceeds size bound")
            output.write(block)


def source_headers(archive, destination, prefix):
    """Extract/verify only the reviewed source header subtree and its license."""
    destination = Path(destination)
    expected, selected, seen = {}, [], set()
    total = 0
    with zipfile.ZipFile(archive) as source:
        for entry in source.infolist():
            if not (entry.filename.startswith(prefix + "/boost/") or entry.filename == prefix + "/LICENSE_1_0.txt"):
                continue
            relative = entry.filename[len(prefix) + 1:]
            safe_relative(relative)
            key = relative.rstrip("/").casefold()
            require(key not in seen, "Boost source duplicate/case-colliding selected path")
            seen.add(key)
            mode = stat.S_IFMT((entry.external_attr >> 16) & 0xFFFF)
            require(mode in (0, stat.S_IFDIR, stat.S_IFREG) and not entry.flag_bits & 1, "Boost selected link/special/encrypted entry refused")
            if entry.is_dir():
                continue
            require(mode != stat.S_IFDIR and 0 <= entry.file_size <= 16 * 1024**2, "Boost header size/type outside bound")
            total += entry.file_size
            require(total <= 512 * 1024**2 and len(selected) < 50000, "Boost header tree exceeds bound")
            require(entry.file_size <= max(1, entry.compress_size) * 2000, "Boost source expansion ratio exceeds bound")
            selected.append((entry, relative))
        require(any(name == "boost/version.hpp" for _, name in selected) and any(name == "LICENSE_1_0.txt" for _, name in selected), "Boost archive lacks headers/license")
        # No extraction until the selected directory has been validated.
        existing = destination.exists()
        if not existing:
            destination.mkdir(parents=True)
        for entry, relative in selected:
            data = source.read(entry)
            require(len(data) == entry.file_size, "Boost source member length mismatch")
            expected[relative] = hashlib.sha256(data).hexdigest()
            if not existing:
                path = confined(destination, relative)
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as output:
                    output.write(data)
    require(hash_tree(destination) == expected, "Boost extracted headers differ from pinned original archive")
    return expected


def prepare(output, receipt, archive=None):
    pin = load_json(ROOT / "HOST-LOCK.json")["hosts"]["element"]["source_archives"]["windows-x64"]["boost"]
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=True)
    if archive is None:
        archive = output / pin["file"]
        if not archive.exists():
            download(pin["url"], archive)
    archive = Path(archive).resolve()
    require(sha256(archive) == pin["sha256"], "Boost original source archive SHA256 mismatch")
    include = output / "source"
    hashes = source_headers(archive, include, pin["prefix"])
    require("#define BOOST_VERSION 108700" in (include / "boost/version.hpp").read_text(), "Boost source version does not match literal pin")
    identity = canonical_hash(hashes)
    result = {"schema_version": 1, "status": "PASS", "dependency": "Boost", "version": pin["version"],
              "source_archive": str(archive), "source_archive_sha256": sha256(archive), "source_metadata_url": pin["metadata_url"],
              "include_root": str(include), "header_tree_sha256": identity, "header_files": len(hashes),
              "selected_payload": hashes, "precompiled_code_consumed": False}
    write_json(receipt, result)
    settings = {"Boost_ROOT": str(include), "BOOST_ROOT": str(include), "MHAC_BOOST_VERSION": "108700",
                "MHAC_BOOST_HEADERS_SHA256": identity, "MHAC_BOOST_SOURCE_ARCHIVE": str(archive),
                "MHAC_BOOST_SOURCE_RECEIPT": str(Path(receipt).resolve())}
    if os.environ.get("GITHUB_ENV"):
        with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as environment:
            for key, value in settings.items():
                environment.write(f"{key}={value}\n")
    print(f"Pinned Boost {pin['version']}: {len(hashes)} headers/license files, tree {identity}")
    print(f"Boost_ROOT={include}")
    return settings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path(".mhac-build-deps/boost-1.87.0"))
    parser.add_argument("--receipt", type=Path, default=Path("host-evidence/boost-source.json"))
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    prepare(args.output, args.receipt, args.archive)


if __name__ == "__main__":
    main()
