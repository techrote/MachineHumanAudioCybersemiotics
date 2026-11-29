"""Synthetic diagnostic files only; no native-host or plugin qualification."""
from pathlib import Path
import hashlib
import os
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "orchestration"))
from diagnostics import collect_bespoke_crash_text


class NativeCrashDiagnosticsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.isolation = self.root / "isolated"
        self.source = self.isolation / "bespoke"
        self.source.mkdir(parents=True)
        self.environment = {"MHAC_QUALIFICATION_ROOT": str(self.isolation), "BESPOKE_DATA_DIR": str(self.source)}

    def tearDown(self):
        self.temp.cleanup()

    def test_exact_native_text_only_is_copied_with_original_digest(self):
        name = "crash_2026-11-29_16-44.txt"
        data = b"SYNTHETIC native stack\r\nexample.dll + 0x123\r\n"
        (self.source / name).write_bytes(data)
        for excluded in ("frabk.ttf", "example.bsk", "crash.dmp", "crash_unrelated.txt", "settings.json"):
            (self.source / excluded).write_bytes(b"must not copy")
        result = collect_bespoke_crash_text(self.environment, self.root / "output")
        self.assertEqual(result["status"], "PASS")
        self.assertTrue(result["all_matching_text_retained"])
        self.assertEqual(len(result["files"]), 1)
        item = result["files"][0]
        self.assertEqual(item["sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(item["sha256_scope"], "complete-file")
        self.assertEqual(Path(item["path"]).read_bytes(), data)
        self.assertEqual({p.name for p in Path(item["path"]).parent.iterdir()}, {name, "collection.json"})

    def test_regular_text_bounds_and_symlink_refusal_are_explicit(self):
        (self.source / "crash_2026-11-29_16-44.txt").write_bytes(b"SYNTHETIC overlong diagnostic")
        (self.source / "crash_2026-11-29_16-45.txt").write_bytes(b"another")
        result = collect_bespoke_crash_text(self.environment, self.root / "bounded", max_files=1, max_file_bytes=8)
        self.assertFalse(result["all_matching_text_retained"])
        self.assertEqual(result["retained_bytes"], 8)
        self.assertTrue(result["files"][0]["truncated"])
        self.assertEqual(result["files"][0]["sha256_scope"], "retained-prefix")
        self.assertEqual(result["files"][1]["status"], "REFUSED")
        (self.source / "crash_2026-11-29_16-44.txt").unlink()
        (self.source / "crash_2026-11-29_16-45.txt").unlink()
        (self.source / "crash_2026-11-29_16-46.txt").mkdir()
        (self.source / "crash_2026-11-29_16-47.txt").write_bytes(b"binary\0dump")
        # Windows runners may not grant symlink creation; regular/special-file
        # checks remain exercised there, and POSIX exercises the link case too.
        link = self.source / "crash_2026-11-29_16-48.txt"
        try:
            os.symlink(self.root / "outside.txt", link)
        except (OSError, NotImplementedError):
            pass
        result = collect_bespoke_crash_text(self.environment, self.root / "refused")
        self.assertFalse(result["all_matching_text_retained"])
        self.assertEqual(result["retained_bytes"], 0)
        self.assertTrue(all(item["status"] == "REFUSED" for item in result["files"]))


if __name__ == "__main__":
    unittest.main()
