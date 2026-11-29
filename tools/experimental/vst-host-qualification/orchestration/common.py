"""Strict, standard-library support for the opt-in independent-host gates.

This module never builds MHAC plugins, installs plugins globally, or decides
catalogue promotion. A matching archive is necessary, not sufficient, evidence.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path, PurePosixPath
import re
import signal
import stat
import struct
import subprocess
import time
import zipfile


REPOSITORY = "techrote/MachineHumanAudioCybersemiotics"
SHA256 = re.compile(r"^[0-9a-f]{64}$")
SHA1 = re.compile(r"^[0-9a-f]{40}$")
CID = re.compile(r"^[0-9A-F]{32}$")
STATUSES = {"PASS", "FAIL", "BLOCKED", "SKIP"}
MAX_JSON_BYTES = 8 * 1024 * 1024


class QualificationError(ValueError):
    """An explicit failed contract, provenance, or execution condition."""


def require(condition, message):
    if not condition:
        raise QualificationError(message)


def _object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def parse_json(text, label="input"):
    try:
        value = json.loads(text, object_pairs_hook=_object,
                           parse_constant=lambda value: (_ for _ in ()).throw(
                               QualificationError(f"nonfinite JSON constant: {value}")))
        # json.loads accepts overflow in exponent notation; reject it recursively.
        def finite(item):
            if isinstance(item, float):
                require(math.isfinite(item), "nonfinite JSON number")
            elif isinstance(item, dict):
                for child in item.values():
                    finite(child)
            elif isinstance(item, list):
                for child in item:
                    finite(child)
        finite(value)
        return value
    except (UnicodeError, json.JSONDecodeError, RecursionError) as exc:
        raise QualificationError(f"invalid JSON {label}: {exc}") from exc


def load_json(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), f"missing or symlink JSON: {path}")
    require(path.stat().st_size <= MAX_JSON_BYTES, f"oversized JSON: {path}")
    return parse_json(path.read_text(encoding="utf-8"), str(path))


def load_sdk_json(path):
    """Accept only the SDK moduleinfo writer's trailing-comma extension.

    This is deliberately separate from manifests and reports, which stay strict.
    A character scanner preserves all quoted content/escapes; it does not use a
    regular expression that could silently rewrite plugin names or state text.
    Duplicate keys, comments, bad escapes and other malformed JSON still fail.
    """
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and path.stat().st_size <= MAX_JSON_BYTES,
            "moduleinfo missing/symlink/oversized")
    text = path.read_text(encoding="utf-8")
    output, quoted, escaped, removed = [], False, False, 0
    for index, char in enumerate(text):
        if quoted:
            output.append(char)
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
        elif char == '"':
            quoted = True
            output.append(char)
        elif char == ',':
            following = index + 1
            while following < len(text) and text[following] in " \r\n\t":
                following += 1
            if following < len(text) and text[following] in "]}":
                removed += 1
            else:
                output.append(char)
        else:
            output.append(char)
    return parse_json("".join(output), str(path)), removed


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")


def sha256(path):
    path = Path(path)
    require(path.is_file() and not path.is_symlink(), f"SHA256 input must be a regular non-symlink file: {path}")
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def canonical_hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def safe_relative(value):
    require(isinstance(value, str) and value and "\\" not in value and ":" not in value,
            f"unsafe relative path: {value!r}")
    require(not any(ord(c) < 32 for c in value), f"control character in path: {value!r}")
    path = PurePosixPath(value)
    require(not path.is_absolute() and all(p not in ("", ".", "..") for p in value.rstrip("/").split("/")),
            f"unsafe relative path: {value!r}")
    for part in path.parts:
        require(not part.endswith((" ", ".")), f"Windows-ambiguous path: {value!r}")
        require(part.split(".")[0].upper() not in
                {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(10)), *(f"LPT{i}" for i in range(10))},
                f"reserved Windows path: {value!r}")
    return path


def confined(root, relative):
    root = Path(root).resolve()
    target = root.joinpath(*safe_relative(relative).parts)
    require(target.resolve().is_relative_to(root), f"path escapes root: {relative}")
    require(not target.is_symlink(), f"symlink refused: {target}")
    return target


def safe_extract(archive, destination, *, max_entries=20000, max_bytes=2 * 1024**3,
                 max_file_bytes=512 * 1024**2, max_ratio=1000):
    """Validate the entire ZIP, then extract only plain files into a fresh root.

    Reject traversal, case-fold aliases, device names, links, special files,
    encrypted entries, large expansion and file/directory prefix collisions.
    Do not trust zipfile.extract's platform-dependent name sanitisation.
    """
    destination = Path(destination)
    require(not destination.exists(), f"extraction root already exists: {destination}")
    require(Path(archive).is_file() and not Path(archive).is_symlink(), "archive missing/symlink")
    with zipfile.ZipFile(archive) as source:
        entries = source.infolist()
        require(0 < len(entries) <= max_entries, "archive entry count outside bound")
        total = 0
        seen = {}
        for entry in entries:
            path = safe_relative(entry.filename)
            key = str(path).casefold()
            require(key not in seen, f"duplicate/case-colliding ZIP path: {entry.filename}")
            mode = (entry.external_attr >> 16) & 0xFFFF
            kind = stat.S_IFMT(mode)
            require(kind in (0, stat.S_IFREG, stat.S_IFDIR), f"link/special ZIP entry: {entry.filename}")
            require((kind != stat.S_IFDIR or entry.is_dir()) and
                    (kind != stat.S_IFREG or not entry.is_dir()), "ZIP type/name disagreement")
            require(not entry.flag_bits & 1, "encrypted ZIP entry refused")
            require(0 <= entry.file_size <= max_file_bytes, "archive file exceeds bound")
            total += entry.file_size
            require(total <= max_bytes, "archive expansion exceeds bound")
            require(entry.file_size <= max(1, entry.compress_size) * max_ratio, "ZIP expansion ratio exceeds bound")
            seen[key] = entry.is_dir()
        for key in seen:
            for parent in PurePosixPath(key).parents:
                require(str(parent) not in seen or seen[str(parent)], "ZIP file/directory prefix collision")
        destination.mkdir(parents=True)
        for entry in entries:
            target = confined(destination, entry.filename)
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            written = 0
            with source.open(entry) as src, target.open("xb") as dst:
                for block in iter(lambda: src.read(1024 * 1024), b""):
                    written += len(block)
                    require(written <= entry.file_size, "ZIP actual size exceeds declaration")
                    dst.write(block)
            require(written == entry.file_size, "ZIP truncated member")
    return destination.resolve()


def hash_tree(root):
    root = Path(root)
    require(root.is_dir() and not root.is_symlink(), f"payload root missing/symlink: {root}")
    result = {}
    for path in sorted(root.rglob("*")):
        require(not path.is_symlink(), f"payload contains symlink: {path}")
        if path.is_file():
            result[path.relative_to(root).as_posix()] = sha256(path)
        else:
            require(path.is_dir(), f"payload contains special file: {path}")
    require(result, "empty payload")
    return result


def verify_payload(root, expected, *, exact=True):
    require(isinstance(expected, dict) and expected, "payload hashes missing")
    for name, digest in expected.items():
        safe_relative(name)
        require(isinstance(digest, str) and SHA256.fullmatch(digest), f"invalid payload SHA256: {name}")
    actual = hash_tree(root)
    require(all(actual.get(name) == digest for name, digest in expected.items()), "payload SHA256 mismatch/missing file")
    if exact:
        require(actual == expected, "undeclared payload files")
    return actual


def verify_architecture(path, platform):
    """Bounded structural machine checks; runtime instantiation remains required."""
    with Path(path).open("rb") as stream:
        header = stream.read(4096)
        if platform == "linux-x86_64":
            require(header[:6] == b"\x7fELF\x02\x01", "expected little-endian ELF64")
            require(len(header) >= 20 and struct.unpack_from("<H", header, 18)[0] == 62, "expected ELF x86-64")
        elif platform == "windows-x64":
            require(header[:2] == b"MZ" and len(header) >= 64, "expected PE DOS header")
            offset = struct.unpack_from("<I", header, 60)[0]
            require(64 <= offset <= 16 * 1024 * 1024, "PE header offset outside bound")
            stream.seek(offset)
            pe = stream.read(26)
            require(pe[:4] == b"PE\0\0" and len(pe) == 26, "invalid PE header")
            require(struct.unpack_from("<H", pe, 4)[0] == 0x8664 and
                    struct.unpack_from("<H", pe, 24)[0] == 0x20B, "expected PE32+ AMD64")
        else:
            raise QualificationError(f"unsupported platform {platform}")


class WindowsJob:
    """Kill-on-close Job Object, assigned while the child is still suspended.

    ResumeThread uses the documented Toolhelp thread enumeration; no launch
    window exists in which a child can spawn an uncontained grandchild.
    """
    def __init__(self):
        import ctypes
        from ctypes import wintypes
        self.ctypes, self.wintypes = ctypes, wintypes
        self.api = ctypes.WinDLL("kernel32", use_last_error=True)
        class Basic(ctypes.Structure):
            _fields_ = [("process_time", ctypes.c_int64), ("job_time", ctypes.c_int64),
                        ("flags", wintypes.DWORD), ("minimum_working_set", ctypes.c_size_t),
                        ("maximum_working_set", ctypes.c_size_t), ("active_limit", wintypes.DWORD),
                        ("affinity", ctypes.c_size_t), ("priority", wintypes.DWORD), ("scheduling", wintypes.DWORD)]
        class IO(ctypes.Structure):
            _fields_ = [(name, ctypes.c_uint64) for name in ("read_ops", "write_ops", "other_ops", "read_bytes", "write_bytes", "other_bytes")]
        class Extended(ctypes.Structure):
            _fields_ = [("basic", Basic), ("io", IO), ("process_memory", ctypes.c_size_t),
                        ("job_memory", ctypes.c_size_t), ("peak_process_memory", ctypes.c_size_t),
                        ("peak_job_memory", ctypes.c_size_t)]
        self.api.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        self.api.CreateJobObjectW.restype = wintypes.HANDLE
        self.api.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        self.api.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        self.api.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
        self.api.CloseHandle.argtypes = [wintypes.HANDLE]
        self.handle = self.api.CreateJobObjectW(None, None)
        if not self.handle:
            raise ctypes.WinError(ctypes.get_last_error())
        info = Extended()
        info.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not self.api.SetInformationJobObject(self.handle, 9, ctypes.byref(info), ctypes.sizeof(info)):
            error = ctypes.WinError(ctypes.get_last_error())
            self.close()
            raise error

    def assign_and_resume(self, process):
        ctypes, wintypes, api = self.ctypes, self.wintypes, self.api
        if not api.AssignProcessToJobObject(self.handle, int(process._handle)):
            raise ctypes.WinError(ctypes.get_last_error())
        class ThreadEntry(ctypes.Structure):
            _fields_ = [("size", wintypes.DWORD), ("usage", wintypes.DWORD), ("thread_id", wintypes.DWORD),
                        ("owner_pid", wintypes.DWORD), ("base_priority", wintypes.LONG),
                        ("delta_priority", wintypes.LONG), ("flags", wintypes.DWORD)]
        api.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        api.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        api.Thread32First.argtypes = [wintypes.HANDLE, ctypes.POINTER(ThreadEntry)]
        api.Thread32Next.argtypes = [wintypes.HANDLE, ctypes.POINTER(ThreadEntry)]
        api.OpenThread.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
        api.OpenThread.restype = wintypes.HANDLE
        api.ResumeThread.argtypes = [wintypes.HANDLE]
        api.ResumeThread.restype = wintypes.DWORD
        snapshot = api.CreateToolhelp32Snapshot(4, 0)  # TH32CS_SNAPTHREAD
        require(snapshot not in (None, ctypes.c_void_p(-1).value), "cannot enumerate suspended host thread")
        thread_ids = []
        try:
            entry = ThreadEntry()
            entry.size = ctypes.sizeof(entry)
            ok = api.Thread32First(snapshot, ctypes.byref(entry))
            while ok:
                if entry.owner_pid == process.pid:
                    thread_ids.append(entry.thread_id)
                ok = api.Thread32Next(snapshot, ctypes.byref(entry))
        finally:
            api.CloseHandle(snapshot)
        require(len(thread_ids) == 1, f"expected one initial suspended host thread, found {len(thread_ids)}")
        thread = api.OpenThread(2, False, thread_ids[0])  # THREAD_SUSPEND_RESUME
        require(bool(thread), "cannot open suspended host thread")
        try:
            require(api.ResumeThread(thread) != 0xFFFFFFFF, "cannot resume contained host")
        finally:
            api.CloseHandle(thread)

    def close(self):
        if self.handle:
            self.api.CloseHandle(self.handle)
            self.handle = None

    def terminate(self, exit_code=124):
        if self.handle and not self.api.TerminateJobObject(self.handle, exit_code):
            raise self.ctypes.WinError(self.ctypes.get_last_error())


def bounded_process(command, *, cwd, log_path, timeout, env=None):
    require(isinstance(timeout, (int, float)) and 0 < timeout <= 7200, "process timeout outside bound")
    require(command and all(isinstance(arg, str) for arg in command), "command must be an argument list")
    start = time.monotonic()
    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    timed_out = False
    with log_path.open("wb") as log:
        kwargs = {"cwd": str(cwd), "stdout": log, "stderr": subprocess.STDOUT, "env": env,
                  "stdin": subprocess.DEVNULL}
        job = WindowsJob() if os.name == "nt" else None
        if job:
            kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP | 0x00000004  # CREATE_SUSPENDED
        else:
            kwargs["start_new_session"] = True
        try:
            process = subprocess.Popen(command, **kwargs)
        except BaseException:
            if job:
                job.close()
            raise
        try:
            if job:
                job.assign_and_resume(process)
            return_code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            if job:
                job.terminate(124)
                job.close()
            else:
                os.killpg(process.pid, signal.SIGKILL)
            return_code = process.wait(timeout=30)
        finally:
            # A child surviving its parent must not contaminate the next phase.
            if job:
                job.close()
                if process.poll() is None:
                    process.kill()
                process.wait(timeout=30)
            else:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
    return {"command": command, "returncode": return_code, "timed_out": timed_out,
            "elapsed_seconds": time.monotonic() - start, "log": str(log_path.resolve()), "pid": process.pid}


NATIVE_INITIAL_MIDI_SETUP = "one_silent_processing_block_with_native_initial_midi"


def validate_setup_midi_sequence(sequence, block_size, label):
    """Bound a declared/observed ordered channel-voice sequence for one setup block."""
    require(type(block_size) is int and 16 <= block_size <= 8192, "invalid setup MIDI block size")
    require(isinstance(sequence, list) and len(sequence) <= 64, f"{label} must contain at most 64 messages")
    previous = -1
    for event in sequence:
        require(isinstance(event, dict) and set(event) == {"sample_offset", "bytes"},
                f"{label} event fields mismatch")
        offset, data = event["sample_offset"], event["bytes"]
        require(type(offset) is int and 0 <= offset < block_size and offset >= previous,
                f"{label} sample offset is unordered or outside the setup block")
        previous = offset
        require(isinstance(data, list) and 2 <= len(data) <= 3 and
                all(type(value) is int for value in data),
                f"{label} requires integer channel-voice MIDI bytes")
        require(0x80 <= data[0] <= 0xef and all(0 <= value <= 127 for value in data[1:]),
                f"{label} contains invalid channel-voice MIDI bytes")
        required_size = 2 if (data[0] & 0xf0) in (0xc0, 0xd0) else 3
        require(len(data) == required_size, f"{label} MIDI message length mismatch")
    return sequence


def validate_state_setup_midi_policy(manifest):
    mode = manifest.get("state_setup")
    declared = manifest.get("state_setup_midi_by_host")
    if mode != NATIVE_INITIAL_MIDI_SETUP:
        require("state_setup_midi_by_host" not in manifest,
                "native initialization MIDI policy requires its separately declared setup mode")
        return None
    require(isinstance(declared, dict) and set(declared) == {"element", "bespoke"},
            "native initialization MIDI policy must declare exactly both hosts")
    for host in ("element", "bespoke"):
        validate_setup_midi_sequence(declared[host], manifest["block_size"], host + " declared setup MIDI")
    require(declared["element"] == [], "Element native initialization scenario requires an explicit empty sequence")
    require(declared["bespoke"], "native initialization scenario must declare its expected Bespoke messages")
    return declared


def validate_manifest(manifest):
    require(isinstance(manifest, dict), "manifest must be an object")
    require(manifest.get("schema_version") == 1, "manifest schema_version must be 1")
    setup = manifest.get("state_setup")
    require(setup is None or setup in ("one_silent_processing_block", NATIVE_INITIAL_MIDI_SETUP),
            "unsupported explicit native-state setup")
    if setup is not None:
        require(isinstance(manifest.get("state_setup_rationale"), str) and manifest["state_setup_rationale"],
                "active-state fixture requires a source-appropriate setup rationale")
    require(isinstance(manifest.get("case_id"), str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,99}", manifest["case_id"]), "invalid case_id")
    for key in ("source", "artifact", "plugin", "channels", "expected", "input_signal", "payload"):
        require(isinstance(manifest.get(key), dict), f"manifest {key} must be an object")
    source = manifest.get("source", {})
    require(source.get("repository") == REPOSITORY, "only principal MHAC source repository is allowed")
    require(all(isinstance(source.get(key), str) and SHA1.fullmatch(source[key]) for key in ("sha", "tree")), "exact source SHA/tree required")
    artifact = manifest.get("artifact", {})
    require(type(artifact.get("id")) is int and artifact["id"] > 0, "positive exact artifact ID required")
    require(type(artifact.get("run_id")) is int and artifact["run_id"] > 0, "positive exact run ID required")
    require(isinstance(artifact.get("sha256"), str) and SHA256.fullmatch(artifact["sha256"]), "exact outer artifact SHA256 required")
    require(isinstance(artifact.get("name"), str) and artifact["name"], "exact artifact name required")
    if "inner_archive" in artifact:
        inner = artifact["inner_archive"]
        require(isinstance(inner, dict), "inner archive identity must be an object")
        safe_relative(inner.get("path"))
        require(isinstance(inner.get("sha256"), str) and SHA256.fullmatch(inner["sha256"]), "exact inner ZIP hash required")
    require(isinstance(manifest.get("platform"), str) and manifest["platform"] in {"windows-x64", "linux-x86_64"}, "explicit supported platform required")
    safe_relative(manifest.get("bundle_path", ""))
    safe_relative(manifest.get("module_binary", ""))
    require(manifest["bundle_path"].lower().endswith(".vst3"), "bundle_path must be a VST3 bundle")
    plugin = manifest.get("plugin", {})
    require(isinstance(plugin.get("type"), str) and plugin["type"] in {"instrument", "effect"}, "plugin type must be explicit")
    require(all(isinstance(plugin.get(key), str) and CID.fullmatch(plugin[key]) for key in ("class_id", "controller_id")), "exact processor/controller CIDs required")
    require(isinstance(plugin.get("name"), str) and plugin["name"], "expected plugin name required")
    require(isinstance(plugin.get("parameters"), list), "expected parameter identities required")
    require(all(isinstance(p, dict) and isinstance(p.get("id"), str) and isinstance(p.get("name"), str) for p in plugin["parameters"]), "invalid parameter identity")
    require(len({p["id"] for p in plugin["parameters"]}) == len(plugin["parameters"]), "duplicate expected parameter ID")
    require(isinstance(manifest.get("payload"), dict) and manifest["payload"], "complete bundle payload hash map required")
    for name, digest in manifest["payload"].items():
        safe_relative(name)
        require(isinstance(digest, str) and SHA256.fullmatch(digest), f"invalid payload hash: {name}")
    require(isinstance(manifest.get("disposition"), str) and manifest["disposition"] in {"qualified-distribution", "infrastructure-witness-only"}, "explicit package disposition required")
    if manifest["disposition"] == "infrastructure-witness-only":
        require(bool(manifest.get("hold_reason")), "held candidate needs explicit reason")
    for key in ("frame_count", "block_size"):
        require(type(manifest.get(key)) is int and 0 < manifest[key] <= 100_000_000, f"invalid {key}")
    require(16 <= manifest["block_size"] <= 8192, "block size outside contract")
    require(isinstance(manifest.get("sample_rate"), (int, float)) and 8000 <= manifest["sample_rate"] <= 192000, "invalid sample rate")
    require(manifest["frame_count"] % manifest["block_size"] == 0, "frame_count must contain complete blocks")
    validate_state_setup_midi_policy(manifest)
    channels = manifest.get("channels", {})
    require(type(channels.get("input")) is int and 0 <= channels["input"] <= 16 and
            type(channels.get("output")) is int and 1 <= channels["output"] <= 16, "invalid channel layout")
    require(isinstance(manifest.get("expected"), dict), "explicit signal-specific expectations required")
    require(manifest.get("processing_witness") == "native-instance-callback-count", "native plugin callback witness must be explicit")
    required_checks = manifest.get("required_checks")
    require(isinstance(required_checks, list) and all(isinstance(name, str) for name in required_checks) and set(required_checks) >= {"discovery", "identity", "processing", "parameters", "state", "topology"} and
            set(required_checks) <= {"discovery", "identity", "processing", "parameters", "state", "topology", "editor"}, "explicit required functional checks missing/invalid")
    controls = manifest.get("negative_controls")
    require(isinstance(controls, list) and controls and all(isinstance(control, dict) and isinstance(control.get("kind"), str) for control in controls), "explicit negative-control policy required")
    require(len({control.get("kind") for control in controls}) == len(controls), "duplicate negative control")
    stages = {"missing-module": "discovery", "wrong-class": "identity", "malformed-state": "state", "no-signal": "processing"}
    for control in controls:
        require(control.get("kind") in stages and control.get("expected_status") == "FAIL" and
                control.get("expected_stage") == stages[control["kind"]] and bool(control.get("rationale")),
                "negative control needs known kind, expected failing stage and case-specific rationale")
        if control["kind"] == "no-signal":
            minimum = manifest["expected"].get("rms_min")
            require(type(minimum) in (int, float) and math.isfinite(minimum) and minimum > 0, "no-signal control requires an explicitly expected nonzero case")
    require(isinstance(manifest.get("stimuli"), list), "explicit MIDI sequence required (may be empty for effects)")
    previous = -1
    for event in manifest["stimuli"]:
        require(isinstance(event, dict), "stimulus event must be an object")
        require(type(event.get("frame")) is int and 0 <= event["frame"] < manifest["frame_count"] and previous <= event["frame"], "stimulus sequence must be ordered/bounded")
        previous = event["frame"]
        require(isinstance(event.get("type"), str) and event["type"] in {"note_on", "note_off", "cc", "parameter"}, "unsupported stimulus event")
        if event["type"] == "parameter":
            require(isinstance(event.get("id"), str) and event["id"] in {p["id"] for p in plugin["parameters"]} and
                    type(event.get("value")) in (int, float) and math.isfinite(event["value"]) and 0 <= event["value"] <= 1,
                    "invalid parameter automation event")
            require(event["frame"] % manifest["block_size"] == 0, "parameter automation must occur on a block boundary in v1")
            continue
        require(type(event.get("channel")) is int and 1 <= event["channel"] <= 16, "invalid MIDI channel")
        if event["type"] in {"note_on", "note_off"}:
            require(type(event.get("note")) is int and 0 <= event["note"] <= 127, "invalid MIDI note")
            require(isinstance(event.get("velocity"), (int, float)) and 0 <= event["velocity"] <= 1, "invalid MIDI velocity")
        else:
            require(type(event.get("controller")) is int and 0 <= event["controller"] <= 127 and
                    type(event.get("value")) is int and 0 <= event["value"] <= 127, "invalid MIDI CC")
    for name, value in manifest["expected"].items():
        require(name in {"rms_min", "rms_max", "peak_max", "audio_abs_tolerance", "parameter_tolerance"}, "unknown signal expectation")
        require(type(value) in (int, float) and math.isfinite(value) and value >= 0, "invalid signal expectation/tolerance")
    signal_spec = manifest.get("input_signal", {})
    require(isinstance(signal_spec.get("type"), str) and signal_spec["type"] in {"silence", "sine", "impulse", "noise"}, "explicit input signal type required")
    amplitude = signal_spec.get("amplitude")
    require(type(amplitude) in (int, float) and math.isfinite(amplitude) and 0 <= amplitude <= 1, "invalid fixture amplitude")
    if signal_spec["type"] == "sine":
        frequency = signal_spec.get("frequency")
        require(type(frequency) in (int, float) and math.isfinite(frequency) and 0 < frequency < manifest["sample_rate"] / 2, "invalid fixture sine frequency")
    require(isinstance(manifest.get("parameters", []), list), "initial parameter configuration must be an array")
    for parameter in manifest.get("parameters", []):
        require(isinstance(parameter, dict) and isinstance(parameter.get("id"), str) and parameter["id"] in {p["id"] for p in plugin["parameters"]} and
                type(parameter.get("value")) in (int, float) and math.isfinite(parameter["value"]) and 0 <= parameter["value"] <= 1,
                "invalid initial parameter configuration")
    return manifest
