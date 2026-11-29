"""Synthetic archive guards for source-header provisioning; no host witness."""
from pathlib import Path
import stat
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "orchestration"))
from common import QualificationError
from windows_boost import source_headers


class BoostSourceTests(unittest.TestCase):
    def archive(self, root, extras=()):
        path = root / "source.zip"
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("boost_test/boost/version.hpp", "#define BOOST_VERSION 108700\n")
            archive.writestr("boost_test/LICENSE_1_0.txt", "SYNTHETIC license fixture")
            archive.writestr("boost_test/libs/ignored/test.cpp", "not extracted")
            for name, content in extras:
                archive.writestr(name, content)
        return path

    def test_extract_only_headers_license_then_verify_cache_against_archive(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = self.archive(root)
            expected = source_headers(archive, root / "headers", "boost_test")
            self.assertEqual(set(expected), {"boost/version.hpp", "LICENSE_1_0.txt"})
            self.assertFalse((root / "headers/libs").exists())
            self.assertEqual(source_headers(archive, root / "headers", "boost_test"), expected)
            (root / "headers/boost/version.hpp").write_text("changed cached header")
            with self.assertRaises(QualificationError):
                source_headers(archive, root / "headers", "boost_test")

    def test_selected_traversal_and_symlink_are_refused_before_write(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            archive = self.archive(root, [("boost_test/boost/../../escape", b"bad")])
            with self.assertRaises(QualificationError):
                source_headers(archive, root / "headers", "boost_test")
            self.assertFalse((root / "headers").exists())
            symlink = zipfile.ZipInfo("boost_test/boost/link.hpp")
            symlink.create_system = 3
            symlink.external_attr = (stat.S_IFLNK | 0o777) << 16
            archive = self.archive(root, [(symlink, b"outside")])
            with self.assertRaises(QualificationError):
                source_headers(archive, root / "headers", "boost_test")


if __name__ == "__main__":
    unittest.main()
