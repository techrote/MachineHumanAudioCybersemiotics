"""Synthetic PE headers exercise receipt rejection; no executable host evidence."""
import copy
from pathlib import Path
import struct
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "orchestration"))
from common import QualificationError, load_json, sha256
from run import isolated_environment
from runtime_libraries import (VERSION_OVERRIDES, apply_runtime_environment,
                               verify_loaded_runtime_libraries, verify_runtime_libraries)


class RuntimeLibraryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.exe = self.root / "app" / "SYNTHETIC.exe"
        self.exe.parent.mkdir()
        self.exe.write_bytes(b"SYNTHETIC: never executable")
        self.lock = load_json(ROOT / "HOST-LOCK.json")["hosts"]["bespoke"]
        policy = self.lock["windows_software_opengl"]
        self.receipt = {"host": "bespoke", "platform": "windows-x64", "runtime_libraries": [],
                        "windows_software_opengl": {key: policy[key] for key in
                            ("name", "version", "lock_sha256", "source_sha256")}}
        self.receipt["windows_software_opengl"]["status"] = "PASS"
        for name in ("opengl32.dll", "libgallium_wgl.dll"):
            data = bytearray(128)
            data[:2] = b"MZ"
            struct.pack_into("<I", data, 60, 64)
            data[64:68] = b"PE\0\0"
            struct.pack_into("<H", data, 68, 0x8664)
            struct.pack_into("<H", data, 88, 0x20B)
            path = self.exe.parent / name
            path.write_bytes(data)
            self.receipt["runtime_libraries"].append({"path": str(path), "sha256": sha256(path),
                                                       "role": "windows-software-opengl"})
        self.report = {"loaded_runtime_libraries": [{"name": Path(item["path"]).name, "path": item["path"]}
                                                    for item in self.receipt["runtime_libraries"]],
                       "startup_graphics": {"renderer": "softpipe", "opengl_version": "3.3 Mesa " + policy["version"]}}

    def tearDown(self):
        self.temp.cleanup()

    def test_exact_adjacent_payload_rejects_missing_extra_tampered_and_unpinned(self):
        self.assertEqual(len(verify_runtime_libraries(self.receipt, self.exe, self.lock)), 2)
        for mutate in (lambda r: r["runtime_libraries"].pop(),
                       lambda r: r["runtime_libraries"][0].update(sha256="0" * 64),
                       lambda r: r["windows_software_opengl"].update(source_sha256="0" * 64),
                       lambda r: r["runtime_libraries"][0].update(path=str(self.root / "opengl32.dll"))):
            bad = copy.deepcopy(self.receipt)
            mutate(bad)
            with self.assertRaises(QualificationError):
                verify_runtime_libraries(bad, self.exe, self.lock)
        (self.exe.parent / "unreviewed.dll").write_bytes(b"SYNTHETIC")
        with self.assertRaisesRegex(QualificationError, "undeclared adjacent"):
            verify_runtime_libraries(self.receipt, self.exe, self.lock)

    def test_system_or_stale_loaded_dll_and_wrong_driver_cannot_pass(self):
        self.assertEqual(verify_loaded_runtime_libraries(self.report, self.receipt)["status"], "PASS")
        for mutate in (lambda r: r["loaded_runtime_libraries"].pop(),
                       lambda r: r["loaded_runtime_libraries"][0].update(path=str(self.root / "System32" / "opengl32.dll")),
                       lambda r: r["startup_graphics"].update(renderer="GDI Generic"),
                       lambda r: r["startup_graphics"].update(opengl_version="3.3 Mesa substituted")):
            bad = copy.deepcopy(self.report)
            mutate(bad)
            with self.assertRaises(QualificationError):
                verify_loaded_runtime_libraries(bad, self.receipt)

    def test_inherited_mesa_version_and_driver_overrides_do_not_reach_process(self):
        overrides = {key: "SYNTHETIC fake version" for key in VERSION_OVERRIDES}
        overrides["GALLIUM_DRIVER"] = "llvmpipe"
        with mock.patch.dict("os.environ", overrides):
            environment = isolated_environment(self.root / "isolated")
        apply_runtime_environment(environment, self.receipt)
        self.assertEqual(environment["GALLIUM_DRIVER"], "softpipe")
        self.assertTrue(all(key not in environment for key in VERSION_OVERRIDES))


if __name__ == "__main__":
    unittest.main()
