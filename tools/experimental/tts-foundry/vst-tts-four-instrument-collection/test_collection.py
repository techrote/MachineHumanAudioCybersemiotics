import io
import json
import struct
import unittest
import warnings
import zipfile
import collection as c

def archive(items):
    f=io.BytesIO()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore",UserWarning)
        with zipfile.ZipFile(f,"w") as z:
            for name,data in items:
                z.writestr(name,data)
    return f.getvalue()

class Tests(unittest.TestCase):
    def test_round_trip_and_directories(self):
        self.assertEqual(c.unzip(archive([("A/",b""),("A/hi",b"x")])),{"A/hi":b"x"})
    def test_unsafe_paths(self):
        for path in ("../escape","/absolute","a:ads","a/../b","NUL.txt","a."):
            with self.subTest(path=path), self.assertRaises(ValueError):
                c.unzip(archive([(path,b"x")]))
    def test_literal_backslash_in_archive(self):
        raw = archive([("a/b",b"x")]).replace(b"a/b", bytes([97,92,98]))
        with self.assertRaises(ValueError):
            c.unzip(raw)
    def test_collisions(self):
        for entries in ([("A",b"a"),("a",b"b")],[("x/A",b"a"),("X/B",b"b")],
                        [("a",b"x"),("a/b",b"x")],[("x",b"a"),("x",b"b")]):
            with self.subTest(entries=entries),self.assertRaises(ValueError):
                c.unzip(archive(entries))
    def test_symlink(self):
        f=io.BytesIO()
        with zipfile.ZipFile(f,"w") as z:
            i=zipfile.ZipInfo("link")
            i.create_system=3
            i.external_attr=0o120777<<16
            z.writestr(i,b"target")
        with self.assertRaises(ValueError):
            c.unzip(f.getvalue())
    def test_crc_and_truncation(self):
        with self.assertRaises(zipfile.BadZipFile):
            c.unzip(archive([("x",b"payload")])[:-10])
    def test_json_duplicate(self):
        with self.assertRaises(ValueError):
            c.parse(b'{"x":1,"x":2}')
    def test_wrong_architecture(self):
        with self.assertRaises(ValueError):
            c.binary_check(b"MZ"+b"\0"*100,"windows-x64")
        with self.assertRaises(ValueError):
            c.binary_check(b"\x7fELF\x01\x01"+b"\0"*20,"linux-x86_64")
    def test_nested_module(self):
        with self.assertRaises(ValueError):
            c.bundle_names({"nested/Extra.vst3/Contents/a":b"x"})
    def test_catalogue_id_collision(self):
        lock=c.parse((c.ROOT/"INPUT-LOCK.json").read_bytes())
        c.check_catalogues(lock)
        lock["catalogues"][0]["plugins"][0]["classes"]["Audio Module Class"]=lock["waves"][0]["bundles"][0]["processor"]
        with self.assertRaises(ValueError):
            c.check_catalogues(lock)
    def test_pinned_input_refusal(self):
        lock=c.parse((c.ROOT/"INPUT-LOCK.json").read_bytes())
        with self.assertRaisesRegex(ValueError,"outer pin mismatch"):
            c.admit(b"not an artifact",lock["waves"][0],c.PLATFORMS[0],lock["sdk_lock"])
    def test_manifest_detects_changed_payload(self):
        a={"x":b"abc"}
        original=c.payload_manifest(a)
        a["x"]=b"abd"
        self.assertNotEqual(original,c.payload_manifest(a))
if __name__=="__main__":
    unittest.main()
