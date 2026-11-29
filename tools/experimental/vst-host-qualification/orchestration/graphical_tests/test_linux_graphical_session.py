"""Negative boundaries for the real-window-manager readiness wrapper.

These fixtures exercise reader/environment refusals. They are not an X11,
Openbox, native editor or plugin-qualification witness.
"""
import os
import json
import signal
import subprocess
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import QualificationError
import linux_graphical_session as session


ROOT = "_NET_SUPPORTING_WM_CHECK(WINDOW): window id # 0x40000b\n_OPENBOX_PID(CARDINAL) = 321\n"
CHILD = '_NET_SUPPORTING_WM_CHECK(WINDOW): window id # 0x40000b\n_NET_WM_NAME(UTF8_STRING) = "Openbox"\n'
ATOMS = "240\tWM_PROTOCOLS\n241\tWM_DELETE_WINDOW\n242\tWM_TAKE_FOCUS\n"


class GraphicalSessionBoundaries(unittest.TestCase):
    def test_exact_root_child_pid_and_existing_atoms(self):
        result = session.validate_readiness(ROOT, CHILD, ATOMS, 321)
        self.assertEqual(result["manager_pid"], 321)
        self.assertEqual(result["support_window"], "0x40000b")
        self.assertEqual(result["existing_atoms"]["WM_PROTOCOLS"], 240)
        self.assertTrue(result["root_child_self_reference"])

    def test_stale_window_foreign_pid_or_manager_is_refused(self):
        for root, child, pid in (
            (ROOT, CHILD, 322),
            (ROOT, CHILD.replace("0x40000b", "0x40000c"), 321),
            (ROOT, CHILD.replace('"Openbox"', '"other-manager"'), 321),
            (ROOT.replace("0x40000b", "0x0"), CHILD, 321),
            (ROOT.replace("= 321", "= 0"), CHILD, 321),
            (ROOT, CHILD, True),
        ):
            with self.subTest(root=root, child=child, pid=pid):
                with self.assertRaises(QualificationError):
                    session.validate_readiness(root, child, ATOMS, pid)

    def test_missing_zero_duplicate_or_aliased_protocol_atoms_are_refused(self):
        for atoms in (
            "",
            ATOMS.replace("240\t", "0\t"),
            ATOMS + "243\tWM_PROTOCOLS\n",
            ATOMS.replace("241\t", "240\t"),
            ATOMS.replace("WM_PROTOCOLS", "WM_PROTOCOLS_FAKE"),
            ATOMS.replace("242\tWM_TAKE_FOCUS\n", ""),
            "WM_PROTOCOLS: no such atom\n",
        ):
            with self.subTest(atoms=atoms):
                with self.assertRaises(QualificationError):
                    session.validate_readiness(ROOT, CHILD, atoms, 321)

    def test_duplicate_or_untyped_window_properties_are_refused(self):
        for root, child in (
            (ROOT + ROOT, CHILD),
            (ROOT, CHILD + CHILD),
            (ROOT.replace("(CARDINAL)", "(STRING)"), CHILD),
            (ROOT.replace("(WINDOW)", "(ATOM)"), CHILD),
            (ROOT, CHILD.replace("(UTF8_STRING)", "(STRING)")),
        ):
            with self.subTest(root=root, child=child):
                with self.assertRaises(QualificationError):
                    session.validate_readiness(root, child, ATOMS, 321)

    def test_manager_launch_error_still_preserves_structured_failure(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp).resolve() / "display"
            with mock.patch.object(session.sys, "platform", "linux"), \
                 mock.patch.object(session, "enable_subreaper", return_value={"enabled": True}), \
                 mock.patch.object(session, "cleanup_descendants", return_value={"status": "PASS"}), \
                 mock.patch.object(session, "manager_environment", return_value={"DISPLAY": ":99"}), \
                 mock.patch.object(session, "system_tool", return_value={"path": "/fake/openbox", "sha256": "0" * 64}), \
                 mock.patch.object(session.Probes, "run", side_effect=["Openbox test", "no existing WM"]), \
                 mock.patch.object(session.subprocess, "Popen", side_effect=OSError("synthetic spawn failure")):
                result = session.execute(output, ["unchanged", "argument"], 20, 1)
            self.assertEqual(result["status"], "FAIL")
            self.assertEqual(result["environment_status"], "FAIL")
            self.assertIn("synthetic spawn failure", result["error"])
            self.assertIsNone(result["command"])
            self.assertEqual(result["cleanup"]["status"], "NOT_STARTED")
            self.assertTrue((output / "graphical-session.json").is_file())
            self.assertEqual(result["window_manager"]["byte_size"], 0)

    def test_subreaper_kernel_refusal_fails_before_children(self):
        libc = mock.MagicMock()
        libc.prctl.return_value = -1
        with mock.patch.object(session.sys, "platform", "linux"), \
             mock.patch.object(session.ctypes, "CDLL", return_value=libc), \
             mock.patch.object(session.ctypes, "get_errno", return_value=22):
            with self.assertRaisesRegex(OSError, "Cannot read child-subreaper state"):
                session.enable_subreaper()

    def test_descendant_cleanup_signals_only_current_waitable_children(self):
        with mock.patch.object(session, "owned_children", side_effect=[[101, 202], [101], []]), \
             mock.patch.object(session.os, "waitpid",
                               side_effect=[(0, 0), ChildProcessError(), (101, 9)], create=True), \
             mock.patch.object(session.os, "WNOHANG", 1, create=True), \
             mock.patch.object(session.signal, "SIGKILL", 9, create=True), \
             mock.patch.object(session.os, "kill", create=True) as kill, \
             mock.patch.object(session.time, "sleep"):
            result = session.cleanup_descendants(timeout=1)
        self.assertEqual(result["status"], "PASS")
        kill.assert_called_once_with(101, 9)
        seen = {item["pid"]: item for item in result["observed"]}
        self.assertTrue(seen[101]["reaped"])
        self.assertTrue(seen[202]["not_waitable_skipped"])
        self.assertNotIn("signal_sent", seen[202])

    def test_platform_containment_boundary(self):
        if not sys.platform.startswith("linux"):
            with tempfile.TemporaryDirectory() as temp:
                output = Path(temp) / "display"
                with self.assertRaisesRegex(QualificationError, "requires Linux"):
                    session.execute(output, ["must-not-launch"], 1, 1)
                self.assertFalse(output.exists())
            print("MHAC_GRAPHICAL_CONTAINMENT_TEST " + json.dumps({
                "platform": sys.platform, "status": "PASS", "actual_native_test": False,
                "scope": "Non-Linux refusal before any launch; no Linux orphan-cleanup coverage."
            }, sort_keys=True))
            return

        # This runs in its own unittest interpreter, which owns no unrelated
        # children. A genuine intermediate process exits after starting a child
        # in a separate session. The kernel must adopt that orphan here.
        enabled = session.enable_subreaper()
        self.assertTrue(enabled["enabled"])
        launcher = (
            "import subprocess,sys\n"
            "child=subprocess.Popen([sys.executable,'-c','import time; time.sleep(300)'],"
            "stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,"
            "start_new_session=True)\n"
            "print(child.pid,flush=True)\n"
        )
        try:
            parent = subprocess.run([sys.executable, "-c", launcher], stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                    check=True, timeout=5)
            orphan = int(parent.stdout.strip())
            self.assertEqual(os.getsid(orphan), orphan)
            self.assertIn(orphan, session.owned_children())
            cleanup = session.cleanup_descendants(timeout=3)
            self.assertEqual(cleanup["status"], "PASS")
            observed = next(item for item in cleanup["observed"] if item["pid"] == orphan)
            self.assertEqual(observed["signal_sent"], "SIGKILL")
            self.assertTrue(observed["reaped"])
            with self.assertRaises(ProcessLookupError):
                os.kill(orphan, 0)
            print("MHAC_GRAPHICAL_CONTAINMENT_TEST " + json.dumps({
                "platform": sys.platform, "status": "PASS", "actual_native_test": True,
                "scope": "Actual Linux detached child adopted, signalled and reaped.",
                "detached_pid": orphan, "cleanup": cleanup
            }, sort_keys=True))
        finally:
            # If an assertion fails, still terminate only our waitable children.
            session.cleanup_descendants(timeout=3)

    def test_window_manager_environment_excludes_artifact_credentials(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            authority = root / "authority"
            authority.write_bytes(b"synthetic-cookie")
            original = {
                "DISPLAY": ":99", "XAUTHORITY": str(authority), "PATH": "untrusted-path",
                "GH_TOKEN": "do-not-forward", "GITHUB_TOKEN": "do-not-forward-either",
                "DBUS_SESSION_BUS_ADDRESS": "private-session", "LD_PRELOAD": "injected.so",
                "HOME": "owner-profile", "XDG_CONFIG_HOME": "owner-config",
            }
            before = dict(original)
            result = session.manager_environment(original, root / "isolated")
            self.assertEqual(original, before)
            self.assertEqual(result["DISPLAY"], ":99")
            self.assertEqual(result["XAUTHORITY"], str(authority))
            self.assertEqual(result["PATH"], os.defpath)
            for key in ("GH_TOKEN", "GITHUB_TOKEN", "DBUS_SESSION_BUS_ADDRESS", "LD_PRELOAD"):
                self.assertNotIn(key, result)
            self.assertEqual(result["HOME"], str(root / "isolated" / "home"))
            self.assertTrue(Path(result["HOME"]).is_dir())
            for display in ("", "remote.example:0", "localhost:99"):
                with self.subTest(display=display), self.assertRaises(QualificationError):
                    session.manager_environment({**original, "DISPLAY": display}, root / "other")


if __name__ == "__main__":
    unittest.main()
