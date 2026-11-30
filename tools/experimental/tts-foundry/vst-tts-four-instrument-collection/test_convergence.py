import copy
import struct
import unittest
from convergence import preset_state, MAGIC, bundles, verify_wave, ROOT, parse
from collection import encode, payload_manifest, sha, PLATFORMS

class ConvergenceTests(unittest.TestCase):
    def setUp(self):
        self.lock=parse((ROOT/"CONVERGENCE-LOCK.json").read_bytes())
        self.cid=bundles(self.lock)["logos"]["processor"]
        self.state=b"LG02"+b"\0"*872
        self.preset=b"VST3\x01\0\0\0"+self.cid.encode()+struct.pack("<Q",48+len(self.state))+self.state+b"List"+struct.pack("<I4sQQ",1,b"Comp",48,len(self.state))

    def test_preset_exact_chunk(self):
        self.assertEqual(preset_state(self.preset,"logos",self.cid),self.state)

    def test_bad_presets(self):
        mutations=[self.preset[:-1],self.preset+b"x",b"WRNG"+self.preset[4:],
                   self.preset[:8]+b"0"*32+self.preset[40:],
                   self.preset[:40]+struct.pack("<Q",0)+self.preset[48:],
                   self.preset[:48]+b"LG01"+self.preset[52:],
                   self.preset[:-20]+b"Cont"+self.preset[-16:],
                   self.preset[:-8]+struct.pack("<Q",1)]
        for bad in mutations:
            with self.subTest(size=len(bad)), self.assertRaises(ValueError):
                preset_state(bad,"logos",self.cid)

    def test_upstream_manifest_anchor_and_membership(self):
        w=copy.deepcopy(self.lock["waves"][1]); platform=PLATFORMS[0]
        files={"original":b"data"}
        files[w["manifest"]]=encode(payload_manifest(files,w["manifest"],False))
        pin=w["platforms"][platform]
        pin["manifest_count"]=1;pin["manifest_sha256"]=sha(files[w["manifest"]])
        verify_wave(files,w,platform)
        with self.assertRaisesRegex(ValueError,"exact manifest"):
            verify_wave({**files,"extra":b"x"},w,platform)
        files["original"]=b"tamper"
        files[w["manifest"]]=encode(payload_manifest(files,w["manifest"],False))
        with self.assertRaisesRegex(ValueError,"manifest anchor"):
            verify_wave(files,w,platform)

if __name__=="__main__": unittest.main()
