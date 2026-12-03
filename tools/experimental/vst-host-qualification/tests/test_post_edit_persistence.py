"""Synthetic receipt regression; not native host evidence."""
import struct
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "orchestration"))
from post_edit_persistence import CID, component, verify_persistence


def preset(generation, score):
    payload = b"\0"*32 + b"PP01" + struct.pack("<I", generation) + bytes([score])
    comp = b"FV01" + struct.pack("<I", len(payload)) + payload
    return (b"VST3" + struct.pack("<I", 1) + CID + struct.pack("<Q", 48+len(comp)) +
            comp + b"List" + struct.pack("<I", 1) + struct.pack("<4sQQ", b"Comp", 48, len(comp)))


class PersistenceTests(unittest.TestCase):
    def test_positive_and_adverse_receipts(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            s, r = root/"save", root/"restore"
            s.mkdir(); r.mkdir()
            before, edited = preset(1, 12), preset(2, 42)
            (s/"native-before.vstpreset").write_bytes(before)
            (s/"native-edited.vstpreset").write_bytes(edited)
            paths = [s/"post-edit-saved.vstpreset", r/"restored-before.vstpreset",
                     r/"restored-ready.vstpreset", r/"restored-after-setup.vstpreset"]
            for p in paths:
                p.write_bytes(edited)
            capture = dict(status="OBSERVED", callbacks_before=376, callbacks_after=376)
            restore = dict(status="OBSERVED", callbacks_before=0, callbacks_ready=0, callbacks_after_setup=1)
            digest = "a"*64
            verify = lambda: verify_persistence(s,r,capture,restore,digest,digest)
            self.assertEqual(verify()["generation"], 2)
            for p in paths:
                for wrong in (before, preset(3,12)):
                    p.write_bytes(wrong)
                    with self.assertRaises(ValueError):
                        verify()
                p.write_bytes(edited)
            restore["callbacks_before"] = 1
            with self.assertRaises(ValueError):
                verify()
            restore["callbacks_before"] = 0
            with self.assertRaises(ValueError):
                verify_persistence(s,r,capture,restore,digest,"b"*64)
            with self.assertRaises(ValueError):
                component(edited[:-1])


if __name__ == "__main__":
    unittest.main()
