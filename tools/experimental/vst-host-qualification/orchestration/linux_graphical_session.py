#!/usr/bin/env python3
"""Run one bounded command with a real Openbox manager inside an existing Xvfb.

This supplies a graphical facility; it grants no plugin qualification or native
editor-attachment credit. The wrapped command and its environment are unchanged.
"""
from __future__ import annotations

import argparse
import ctypes
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time

from common import QualificationError, bounded_process, require, sha256, write_json

REQUIRED_ATOMS = ("WM_PROTOCOLS", "WM_DELETE_WINDOW", "WM_TAKE_FOCUS")
CONFIG = """<?xml version="1.0" encoding="UTF-8"?>
<openbox_config xmlns="http://openbox.org/3.4/rc">
  <focus><focusNew>yes</focusNew><followMouse>no</followMouse></focus>
  <desktops><number>1</number><firstdesk>1</firstdesk></desktops>
  <keyboard/><mouse/><applications/>
</openbox_config>
"""


def one(pattern, text, label):
    matches = re.findall(pattern, text, re.MULTILINE)
    require(len(matches) == 1, "Missing or ambiguous " + label)
    return matches[0]


def root_identity(text):
    window = int(one(r"^_NET_SUPPORTING_WM_CHECK\(WINDOW\): window id # (0x[0-9a-fA-F]+)\s*$",
                     text, "root WM support window"), 16)
    pid = int(one(r"^_OPENBOX_PID\(CARDINAL\) = ([0-9]+)\s*$", text, "Openbox PID"))
    require(0 < window <= 0xffffffff and pid > 0, "Zero or invalid WM window/PID")
    return window, pid


def validate_readiness(root_text, child_text, atom_text, expected_pid):
    """Accept an observed live-manager identity, not a fabricated atom list."""
    require(type(expected_pid) is int and expected_pid > 0, "Invalid expected manager PID")
    window, pid = root_identity(root_text)
    require(pid == expected_pid, "X11 Openbox PID differs from launched manager")
    child = int(one(r"^_NET_SUPPORTING_WM_CHECK\(WINDOW\): window id # (0x[0-9a-fA-F]+)\s*$",
                    child_text, "child WM self-reference"), 16)
    name = one(r'^_NET_WM_NAME\(UTF8_STRING\) = "([^"]*)"\s*$', child_text, "WM name")
    require(child == window and name == "Openbox", "Stale WM self-reference or wrong manager")
    atoms = {}
    for line in atom_text.splitlines():
        if not line.strip():
            continue
        match = re.fullmatch(r"([0-9]+)\s+([A-Z_]+)", line.strip())
        require(match is not None, "Unrecognized atom-list output")
        value, key = int(match[1]), match[2]
        require(key in REQUIRED_ATOMS and key not in atoms and 0 < value <= 0xffffffff,
                "Missing, duplicate or zero required atom")
        atoms[key] = value
    require(set(atoms) == set(REQUIRED_ATOMS) and len(set(atoms.values())) == len(atoms),
            "Incomplete or aliased WM protocol atoms")
    return {"manager_pid": pid, "support_window": hex(window), "manager_name": name,
            "existing_atoms": atoms, "root_child_self_reference": True}


def manager_environment(original, private):
    """Do not disclose artifact tokens/session secrets to the WM or X11 probes."""
    require(re.fullmatch(r":[0-9]+(?:\.[0-9]+)?", original.get("DISPLAY", "")) is not None,
            "Use this helper inside xvfb-run with a local DISPLAY")
    authority = original.get("XAUTHORITY", "")
    require(authority and Path(authority).is_absolute() and Path(authority).is_file(),
            "xvfb-run must supply an existing absolute XAUTHORITY file")
    values = {"PATH": os.defpath, "DISPLAY": original["DISPLAY"], "XAUTHORITY": authority,
              "LANG": "C", "LC_ALL": "C"}
    for key, relative in (("HOME", "home"), ("XDG_CONFIG_HOME", "config"),
                          ("XDG_CACHE_HOME", "cache"), ("XDG_DATA_HOME", "data"),
                          ("XDG_STATE_HOME", "state"), ("XDG_RUNTIME_DIR", "runtime"),
                          ("TMPDIR", "tmp")):
        path = private / relative
        path.mkdir(parents=True, exist_ok=True, mode=0o700)
        path.chmod(0o700)
        values[key] = str(path)
    return values


def system_tool(name):
    path = shutil.which(name, path=os.defpath)
    require(path is not None, "Required graphical tool is absent: " + name)
    resolved = Path(path).resolve(strict=True)
    require(resolved.is_file() and os.access(resolved, os.X_OK), "Not an executable: " + str(resolved))
    return {"path": str(resolved), "sha256": sha256(resolved)}


def stop_manager(process):
    """Only terminate the process group created for this helper's own manager."""
    if process is None:
        return {"status": "NOT_STARTED"}
    forced = False
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        forced = True
        os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=5)
    finally:
        # Also remove a manager child which outlived its leader.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    return {"status": "PASS", "pid": process.pid, "returncode": process.returncode,
            "forced_kill": forced, "scope": "owned manager process group"}


def enable_subreaper():
    """Adopt orphaned descendants even when an inner host starts a new session."""
    require(sys.platform.startswith("linux"), "Child subreaper requires Linux")
    libc = ctypes.CDLL(None, use_errno=True)
    prctl = libc.prctl
    prctl.argtypes = [ctypes.c_int, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong]
    prctl.restype = ctypes.c_int
    enabled = ctypes.c_int()
    if prctl(37, ctypes.addressof(enabled), 0, 0, 0) != 0:  # PR_GET_CHILD_SUBREAPER
        error = ctypes.get_errno()
        raise OSError(error, "Cannot read child-subreaper state")
    previous = bool(enabled.value)
    if prctl(36, 1, 0, 0, 0) != 0:  # PR_SET_CHILD_SUBREAPER
        error = ctypes.get_errno()
        raise OSError(error, "Cannot enable child-subreaper containment")
    if prctl(37, ctypes.addressof(enabled), 0, 0, 0) != 0 or enabled.value != 1:
        raise QualificationError("Kernel did not confirm child-subreaper containment")
    return {"enabled": True, "previously_enabled": previous, "scope": "this process's descendants only"}


def owned_children():
    """Read only this process's direct/adopted children, never a system PID scan."""
    result = set()
    for task in Path("/proc/self/task").iterdir():
        try:
            with (task / "children").open("rb") as stream:
                raw = stream.read(1024 * 1024 + 1)
        except FileNotFoundError:  # A helper thread may have just terminated.
            continue
        require(len(raw) <= 1024 * 1024, "Owned-child inventory exceeded bound")
        for word in raw.split():
            require(word.isdigit(), "Invalid kernel child inventory")
            pid = int(word)
            require(pid > 1 and pid != os.getpid(), "Invalid owned child PID")
            result.add(pid)
    return sorted(result)


def cleanup_descendants(timeout=10):
    """Kill/reap only waitable adopted children; repeat as their children orphan.

    waitpid(WNOHANG) proves current parentage before signalling. A still-waitable
    child cannot have its PID reused until this process reaps it.
    """
    require(type(timeout) in (int, float) and 0 < timeout <= 10, "Cleanup deadline outside bound")
    start = time.monotonic()
    observed = {}
    while True:
        children = owned_children()
        if not children:
            return {"status": "PASS", "elapsed_seconds": time.monotonic() - start,
                    "observed": list(observed.values()), "remaining_pids": [],
                    "scope": "waitable direct/adopted descendants of this wrapper"}
        if time.monotonic() - start >= timeout:
            return {"status": "FAIL", "elapsed_seconds": time.monotonic() - start,
                    "observed": list(observed.values()), "remaining_pids": children,
                    "error": "Owned descendant cleanup deadline expired"}
        for pid in children:
            receipt = observed.setdefault(pid, {"pid": pid, "reaped": False})
            try:
                waited, status = os.waitpid(pid, os.WNOHANG)
            except ChildProcessError:
                receipt["not_waitable_skipped"] = True
                continue
            if waited == pid:
                receipt.update({"reaped": True, "wait_status": status})
                continue
            require(waited == 0, "Unexpected waitpid result during owned cleanup")
            try:
                os.kill(pid, signal.SIGKILL)
                receipt["signal_sent"] = "SIGKILL"
            except ProcessLookupError:
                pass
        time.sleep(min(0.02, max(0, timeout - (time.monotonic() - start))))


class Probes:
    def __init__(self, output, env):
        self.output, self.env, self.records = output, env, []

    def run(self, command, deadline):
        remaining = deadline - time.monotonic()
        require(remaining > 0, "Graphical readiness deadline expired")
        log = self.output / ("probe-%03d.log" % len(self.records))
        result = bounded_process(command, cwd=self.output, log_path=log,
                                 timeout=min(2.0, remaining), env=self.env)
        result["sha256"] = sha256(log)
        result["byte_size"] = log.stat().st_size
        self.records.append(result)
        require(not result["timed_out"] and result["returncode"] == 0, "Graphical probe failed")
        require(result["byte_size"] <= 65536, "Graphical probe output exceeded bound")
        return log.read_text(encoding="utf-8", errors="strict")


def observe_manager(process, tools, probes, deadline):
    require(process.poll() is None, "Openbox exited before graphical observation")
    observed_exe = Path("/proc/%d/exe" % process.pid).resolve(strict=True)
    require(str(observed_exe) == tools["openbox"]["path"] and
            sha256(observed_exe) == tools["openbox"]["sha256"],
            "Live manager executable differs from recorded Openbox")
    root = probes.run([tools["xprop"]["path"], "-root",
                       "_NET_SUPPORTING_WM_CHECK", "_OPENBOX_PID"], deadline)
    window, pid = root_identity(root)
    require(pid == process.pid, "Observed X11 manager is not the launched process")
    child = probes.run([tools["xprop"]["path"], "-id", hex(window),
                        "_NET_SUPPORTING_WM_CHECK", "_NET_WM_NAME"], deadline)
    atom_command = [tools["xlsatoms"]["path"]]
    for atom in REQUIRED_ATOMS:
        atom_command += ["-name", atom]
    atoms = probes.run(atom_command, deadline)
    result = validate_readiness(root, child, atoms, process.pid)
    require(process.poll() is None, "Openbox exited during graphical observation")
    result["live_executable"] = str(observed_exe)
    return result


def execute(output, command, timeout, startup_timeout):
    require(sys.platform.startswith("linux"), "This graphical-session helper requires Linux")
    require(command and all(isinstance(x, str) and x for x in command), "Missing wrapped command")
    require(type(timeout) is int and 1 <= timeout <= 7200, "Command deadline outside 1..7200 seconds")
    require(type(startup_timeout) is int and 1 <= startup_timeout <= 30,
            "Manager startup deadline outside 1..30 seconds")
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)  # Fresh evidence; never reuse a prior readiness receipt.
    started = time.monotonic()
    report = {"schema_version": 1, "status": "FAIL", "environment_status": "BLOCKED",
              "qualification_credit": False, "promotion_authorized": False,
              "scope": "Real X11 window-manager facility only; native editor attachment remains separately qualified.",
              "wrapped_command": command, "wrapped_environment_policy": "inherited unchanged",
              "window_manager_environment_policy": "explicit sanitized allowlist; separate HOME/XDG/TMP",
              "readiness": {}, "command": None}
    manager, log_stream, probes = None, None, None
    try:
        report["subreaper"] = enable_subreaper()
        env = manager_environment(os.environ, output / "isolated")
        report["display"] = env["DISPLAY"]
        report["manager_environment_keys"] = sorted(env)
        tools = {name: system_tool(name) for name in ("openbox", "xprop", "xlsatoms")}
        report["tools"] = tools
        config = output / "openbox-rc.xml"
        config.write_text(CONFIG, encoding="utf-8")
        report["config"] = {"path": str(config), "sha256": sha256(config)}
        probes = Probes(output, env)
        report["openbox_version"] = probes.run([tools["openbox"]["path"], "--version"],
                                               time.monotonic() + 5).strip()
        before = probes.run([tools["xprop"]["path"], "-root", "_NET_SUPPORTING_WM_CHECK",
                             "_OPENBOX_PID"], time.monotonic() + 5)
        require(not re.search(r"window id # 0x[0-9a-fA-F]*[1-9a-fA-F][0-9a-fA-F]*", before) and
                not re.search(r"_OPENBOX_PID\(CARDINAL\) = [1-9][0-9]*", before),
                "Refusing to replace an existing window manager; use a fresh xvfb-run")
        manager_command = [tools["openbox"]["path"], "--sm-disable", "--config-file", str(config)]
        report["window_manager"] = {"command": manager_command, "pid": None,
                                    "log": str(output / "window-manager.log")}
        log_stream = (output / "window-manager.log").open("wb")
        manager = subprocess.Popen(manager_command, cwd=output, env=env, stdin=subprocess.DEVNULL,
                                   stdout=log_stream, stderr=subprocess.STDOUT, start_new_session=True)
        report["window_manager"]["pid"] = manager.pid
        deadline = time.monotonic() + startup_timeout
        last_error = "manager did not become ready"
        while time.monotonic() < deadline:
            require(manager.poll() is None, "Openbox exited during startup")
            try:
                report["readiness"]["before_command"] = observe_manager(manager, tools, probes, deadline)
                break
            except (QualificationError, OSError) as exc:
                last_error = str(exc)
                time.sleep(min(0.1, max(0, deadline - time.monotonic())))
        require("before_command" in report["readiness"],
                "Openbox readiness was not observed: " + last_error)
        report["environment_status"] = "READY"
        # The existing bounded process primitive preserves command argv and env,
        # limits runtime and cleans up its owned process group on every return.
        report["command"] = bounded_process(command, cwd=Path.cwd(),
                                            log_path=output / "command.log", timeout=timeout,
                                            env=None)
        report["readiness"]["after_command"] = observe_manager(manager, tools, probes,
                                                               time.monotonic() + 10)
        report["environment_status"] = "PASS"
        result = report["command"]
        report["status"] = "PASS" if result["returncode"] == 0 and not result["timed_out"] else "FAIL"
    except Exception as exc:
        report["error"] = type(exc).__name__ + ": " + str(exc)
        report["environment_status"] = "FAIL"
    finally:
        try:
            report["cleanup"] = stop_manager(manager)
        except Exception as exc:
            report["cleanup"] = {"status": "FAIL", "error": type(exc).__name__ + ": " + str(exc)}
            report["status"] = "FAIL"
            report["environment_status"] = "FAIL"
        try:
            if report.get("subreaper", {}).get("enabled"):
                report["descendant_cleanup"] = cleanup_descendants()
                if report["descendant_cleanup"]["status"] != "PASS":
                    report["status"] = "FAIL"
                    report["environment_status"] = "FAIL"
            else:
                report["descendant_cleanup"] = {"status": "NOT_ENABLED"}
        except Exception as exc:
            report["descendant_cleanup"] = {"status": "FAIL", "error": type(exc).__name__ + ": " + str(exc)}
            report["status"] = "FAIL"
            report["environment_status"] = "FAIL"
        if log_stream is not None:
            log_stream.close()
            path = output / "window-manager.log"
            report["window_manager"].update({"sha256": sha256(path), "byte_size": path.stat().st_size})
        report["probes"] = probes.records if probes is not None else []
        report["elapsed_seconds"] = time.monotonic() - started
        write_json(output / "graphical-session.json", report)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--timeout", type=int, default=3600)
    parser.add_argument("--startup-timeout", type=int, default=20)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    command = args.command[1:] if args.command[:1] == ["--"] else args.command

    def interrupted(signum, _frame):
        raise RuntimeError("Graphical session interrupted by signal %d" % signum)

    signal.signal(signal.SIGTERM, interrupted)
    signal.signal(signal.SIGINT, interrupted)
    try:
        report = execute(args.output, command, args.timeout, args.startup_timeout)
    except Exception as exc:
        print("Graphical session failed before launch: %s: %s" % (type(exc).__name__, exc), file=sys.stderr)
        return 1
    result = report.get("command") or {}
    print("Graphical session environment=%s command_returncode=%s status=%s" %
          (report["environment_status"], result.get("returncode"), report["status"]))
    if report["status"] == "PASS":
        return 0
    code = result.get("returncode")
    return code if type(code) is int and 1 <= code <= 125 else 1


if __name__ == "__main__":
    raise SystemExit(main())
