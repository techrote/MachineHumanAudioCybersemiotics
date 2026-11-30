"""Synthetic transcript negatives; these do not establish native execution."""
import unittest
from cr_import_receipt import require_import_receipt


class ReceiptTest(unittest.TestCase):
    def test_exact_inventory_and_adversaries(self):
        names = [f"Presets/{i:02d} Test.vstpreset" for i in range(8)]
        rows = [f"SDK_CR_IMPORT_PASS file={n.split('/')[-1]} component=12 controller=8 negative=2 stereo_frames=1024 delta=0" for n in names]
        require_import_receipt("\n".join(rows), names)
        require_import_receipt("\r\n".join(rows[::-1]), names)
        bad = [rows[:-1], rows + rows[:1], rows + ["SDK_CR_IMPORT_FAIL native"], rows + ["SDK_CR_IMPORT_PASS malformed"]]
        for row in rows:
            for old, new in [("component=12", "component=14"), ("controller=8", "controller=7"), ("negative=2", "negative=1"), ("stereo_frames=1024", "stereo_frames=0"), ("delta=0", "delta=nan"), ("delta=0", "delta=inf"), ("delta=0", "delta=-1"), ("delta=0", "delta=0.000002"), ("delta=0", "delta=bogus")]:
                bad.append([r if r != row else r.replace(old, new) for r in rows])
        bad.append(rows[:-1] + [rows[-1].replace("07 Test", "09 Other")])
        for lines in bad:
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                require_import_receipt("\n".join(lines), names)
        with self.assertRaises(ValueError):
            require_import_receipt("\n".join(rows), names[:-1])
        print(f"native import receipt admission: 2 positive, {len(bad)+1} negative transcript fixtures")


if __name__ == "__main__":
    unittest.main()
