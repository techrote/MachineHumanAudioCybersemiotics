"""Synthetic Git checkouts exercise source/cache provenance, not host builds."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "orchestration"))
from build_host import verify_checkout
from common import QualificationError, sha256


class BuildSourceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.source = Path(self.temp.name)
        self.git("init", "-q")
        self.git("config", "core.autocrlf", "false")
        self.git("config", "user.name", "MHAC synthetic provenance test")
        self.git("config", "user.email", "synthetic@example.invalid")
        (self.source / "CMakeLists.txt").write_text('file(GLOB sources "*.cpp")\n')
        (self.source / "main.cpp").write_text("int synthetic_value = 1;\n")
        (self.source / ".gitignore").write_text("ignored.cpp\n")
        self.git("add", ".")
        self.git("commit", "-qm", "Synthetic source fixture")
        self.pin = {"sha": self.git("rev-parse", "HEAD").strip(), "tree": self.git("rev-parse", "HEAD^{tree}").strip()}

    def tearDown(self):
        self.temp.cleanup()

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.source), *args], check=True, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10).stdout

    def test_head_pin_does_not_hide_untracked_ignored_or_staged_source(self):
        verify_checkout(self.source, self.pin)
        for name in ("extra.cpp", "ignored.cpp"):
            with self.subTest(source=name):
                path = self.source / name
                path.write_text("int undeclared_compilation_input = 1;\n")
                with self.assertRaises(QualificationError):
                    verify_checkout(self.source, self.pin)
                path.unlink()
        (self.source / "main.cpp").write_text("int synthetic_value = 2;\n")
        self.git("add", "main.cpp")
        with self.assertRaises(QualificationError):
            verify_checkout(self.source, self.pin)

    def test_only_exact_declared_patch_and_adapter_copies_are_accepted(self):
        (self.source / "main.cpp").write_text("int synthetic_value = 2;\n")
        patch = self.git("diff", "--binary", "HEAD")
        copy = self.source / "qualification.cpp"
        copy.write_text("int explicit_adapter_copy = 1;\n")
        allowed = {copy.name: sha256(copy)}
        verify_checkout(self.source, self.pin, expected_diff=patch, allowed_untracked=allowed)
        copy.write_text("int substituted_adapter_copy = 1;\n")
        with self.assertRaises(QualificationError):
            verify_checkout(self.source, self.pin, expected_diff=patch, allowed_untracked=allowed)
        copy.write_text("int explicit_adapter_copy = 1;\n")
        (self.source / "CMakeLists.txt").write_text("# unrelated tracked modification\n")
        with self.assertRaises(QualificationError):
            verify_checkout(self.source, self.pin, expected_diff=patch, allowed_untracked=allowed)


if __name__ == "__main__":
    unittest.main()
