"""Retain only bounded native Bespoke crash text outside excluded profiles."""
from __future__ import annotations

import codecs
import hashlib
import os
from pathlib import Path
import re
import stat
import time

from common import require, write_json


NATIVE_CRASH_NAME = re.compile(r"crash_[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{2}-[0-9]{2}\.txt\Z")


def collect_bespoke_crash_text(environment, output, *, max_files=8,
                               max_file_bytes=1024 * 1024, max_total_bytes=4 * 1024 * 1024,
                               max_entries=1024, timeout=2.0):
    """Diagnostic collection never changes the process/qualification outcome.

    Upstream ModularSynth::DumpStats writes this exact basename in ofToDataPath.
    Preserve raw UTF-8 bytes or an explicitly identified bounded prefix, never
    a whole profile, native resource, binary dump or an arbitrary named file.
    """
    started = time.monotonic()
    deadline = started + timeout
    destination = Path(output) / "native-crash"
    destination_ready = False
    receipt = {"schema_version": 1, "status": "FAIL", "source_directory": environment.get("BESPOKE_DATA_DIR"),
               "limits": {"files": max_files, "file_bytes": max_file_bytes, "total_bytes": max_total_bytes,
                          "directory_entries": max_entries, "seconds": timeout},
               "files": [], "inventory_complete": True, "all_matching_text_retained": True,
               "qualification_status_unchanged": True}
    try:
        require(0 < max_files <= 8 and 0 < max_file_bytes <= 1024 * 1024 and
                0 < max_total_bytes <= 4 * 1024 * 1024 and 0 < max_entries <= 1024 and
                0 < timeout <= 2, "native crash diagnostic bounds invalid")
        root = Path(environment["MHAC_QUALIFICATION_ROOT"])
        source = Path(environment["BESPOKE_DATA_DIR"])
        require(root.is_absolute() and source.is_absolute() and not source.is_symlink() and
                source.resolve().is_relative_to(root.resolve()) and source.resolve() != root.resolve(),
                "native crash source is not an isolated regular directory")
        require(not destination.exists(), "native crash evidence destination must be new")
        destination.mkdir(parents=True)
        destination_ready = True
        if not source.exists():
            receipt.update(status="SKIP", reason="Process created no isolated Bespoke data directory")
        else:
            source_stat = source.lstat()
            require(stat.S_ISDIR(source_stat.st_mode) and
                    not (getattr(source_stat, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)),
                    "native crash source is not a regular directory")
            candidates = []
            with os.scandir(source) as entries:
                for index, entry in enumerate(entries):
                    if index >= max_entries or time.monotonic() >= deadline:
                        receipt["inventory_complete"] = False
                        receipt["all_matching_text_retained"] = False
                        break
                    if NATIVE_CRASH_NAME.fullmatch(entry.name):
                        candidates.append(Path(entry.path))
            total_bytes = 0
            for index, path in enumerate(sorted(candidates)):
                item = {"source_name": path.name}
                receipt["files"].append(item)
                try:
                    require(index < max_files, "native crash file-count limit reached")
                    require(time.monotonic() < deadline, "native crash collection deadline reached")
                    before = path.lstat()
                    require(stat.S_ISREG(before.st_mode) and not path.is_symlink() and
                            not (getattr(before, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0)),
                            "native crash text is a link or nonregular file")
                    limit = min(max_file_bytes, max_total_bytes - total_bytes)
                    require(limit > 0, "native crash total-byte limit reached")
                    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
                    descriptor = os.open(path, flags)
                    with os.fdopen(descriptor, "rb") as stream:
                        opened = os.fstat(stream.fileno())
                        require(stat.S_ISREG(opened.st_mode) and
                                (opened.st_dev, opened.st_ino, opened.st_size) == (before.st_dev, before.st_ino, before.st_size),
                                "native crash file changed before reading")
                        chunks, size = [], 0
                        while size < min(limit, before.st_size):
                            require(time.monotonic() < deadline, "native crash collection deadline reached")
                            chunk = stream.read(min(65536, limit - size))
                            if not chunk:
                                break
                            chunks.append(chunk)
                            size += len(chunk)
                        after = os.fstat(stream.fileno())
                    require(after.st_size == before.st_size and after.st_mtime_ns == before.st_mtime_ns,
                            "native crash file changed while reading")
                    data = b"".join(chunks)
                    truncated = len(data) < before.st_size
                    require(b"\0" not in data, "native crash text contains binary NUL bytes")
                    decoder = codecs.getincrementaldecoder("utf-8")()
                    decoder.decode(data, final=not truncated)
                    retained = destination / path.name
                    with retained.open("xb") as stream:
                        stream.write(data)
                    digest = hashlib.sha256(data).hexdigest()
                    item.update(status="RETAINED", source_size=before.st_size, retained_bytes=len(data),
                                truncated=truncated, sha256=digest,
                                sha256_scope="retained-prefix" if truncated else "complete-file",
                                path=str(retained))
                    total_bytes += len(data)
                    if truncated:
                        receipt["all_matching_text_retained"] = False
                except (OSError, ValueError, UnicodeError) as error:
                    item.update(status="REFUSED", reason=str(error))
                    receipt["all_matching_text_retained"] = False
            receipt.update(status="PASS", retained_bytes=total_bytes)
    except (OSError, ValueError, KeyError) as error:
        receipt.update(status="FAIL", reason=str(error), all_matching_text_retained=False)
    receipt["elapsed_seconds"] = time.monotonic() - started
    receipt["deadline_exceeded"] = receipt["elapsed_seconds"] > timeout
    if destination_ready and not destination.is_symlink():
        try:
            write_json(destination / "collection.json", receipt)
        except (OSError, ValueError) as error:
            receipt.update(status="FAIL", receipt_write_error=str(error))
    else:
        receipt["receipt_write_error"] = "A new regular diagnostic directory was not available"
    return receipt
