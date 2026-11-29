"""Independent byte construction from frozen CR01 format; not a host replay."""
import hashlib
import struct
import unittest
from counterfactual_delivery import EXPECTED, require_bank


def fixtures():
    controls = [(250,1000,800,0,0), (250,1000,800,1,0),
                (250,1000,800,2,0), (250,1000,800,1,1),
                (110,600,600,1,0), (880,700,650,1,0),
                (6000,800,500,2,0), (250,1000,800,1,2)]
    header = struct.pack("<4sI32sQ", b"VST3", 1, b"FBC2EF81CA534C7A8B3BC61D9929C901", 60)
    tail = struct.pack("<4sI4sQQ", b"List", 1, b"Comp", 48, 12)
    return {n: header + struct.pack("<4sHHHBB", b"CR01", *c) + tail
            for n,c in zip(sorted(EXPECTED), controls)}


class BankTest(unittest.TestCase):
    def setUp(self):
        self.bank = fixtures()

    def reject(self, names, data=None, version="0.2.0"):
        with self.assertRaises(ValueError):
            require_bank(version, names, (self.bank if data is None else data).__getitem__)

    def test_canonical(self):
        self.assertEqual({n: hashlib.sha256(d).hexdigest() for n,d in self.bank.items()}, EXPECTED)
        require_bank("0.2.0", list(self.bank) + ["Audio/reference.wav", "Presets/reference.cr01"], self.bank.__getitem__)

    def test_missing_extra_duplicate_relocated(self):
        for n in self.bank:
            with self.subTest(name=n):
                remaining = [p for p in self.bank if p != n]
                self.reject(remaining)
                self.reject(list(self.bank) + [n])
                self.reject(remaining + ["Other/" + n])
                self.reject(remaining + [n.upper()])
        self.reject(list(self.bank) + ["Presets/Extra.vstpreset"])

    def test_payloads(self):
        for n, data in self.bank.items():
            for i in range(len(data)):
                with self.subTest(name=n, byte=i):
                    bad = dict(self.bank)
                    bad[n] = data[:i] + bytes([data[i] ^ 1]) + data[i+1:]
                    self.reject(list(bad), bad)
            bad = dict(self.bank)
            bad[n] = data[:-1]
            self.reject(list(bad), bad)
        a,b = list(self.bank)[:2]
        bad = dict(self.bank)
        bad[a],bad[b] = bad[b],bad[a]
        self.reject(list(bad), bad)

    def test_unknown_version(self):
        self.reject(list(self.bank), version="0.2.1")


if __name__ == "__main__":
    unittest.main()
