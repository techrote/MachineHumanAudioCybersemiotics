"""Actual donor data admission; no native execution is claimed by these tests."""
import os
import pathlib
import tempfile
import unittest
from unittest.mock import patch
import tts_composition_replay as c
from tts_fresh_intake import archive, admit, sha

@unittest.skipUnless(os.environ.get('MHAC_TTS_INTAKE_DONOR') and os.environ.get('MHAC_TTS_COMPOSITION_DONOR'),'requires two authentic Windows donor ZIPs')
class Donors(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raw=pathlib.Path(os.environ['MHAC_TTS_INTAKE_DONOR']).read_bytes()
        if sha(raw)!='20fe46b5e6f9400f020bde05b98ebd80ee62a5411e3a4cab1f83e2bc21fe9d28': raise ValueError('wrong historical source-suite artifact')
        cls.receipt,cls.waves=admit(archive(raw),'6e7bf403add872b51a75ddbc76f0e8d6daddd006','9942b7450525c7628fe839b966eb280ea43cf84b','windows-x64',historical_fixture=True)
        cls.donor=pathlib.Path(os.environ['MHAC_TTS_COMPOSITION_DONOR']).read_bytes()
    def test_actual_inputs(self):
        bank,scores,expected=c.plan(self.receipt,self.waves,self.donor)
        self.assertEqual((len(bank),len(scores),len(expected)),(18,14,4))
        self.assertEqual(sum('folded-light.vstpreset' in p for p in bank),2)
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td)/'inputs'; c.stage_inputs(bank,scores,root); c.verify_inputs(bank,scores,root)
            p=root/'Original/logos.csv'; p.write_bytes(p.read_bytes()+b'x')
            with self.assertRaises(ValueError): c.verify_inputs(bank,scores,root)
    def test_negative_controls(self):
        with self.assertRaises(ValueError): c.plan(self.receipt,self.waves,self.donor+b'x')
        for wave,name in [('first','Presets/LOGOS/01-Machine-Voice.vstpreset'),('second','WorkshopSession/logos.csv'),('second','ModuleSpecimens/Presets/paper-canon.vstpreset')]:
            with self.subTest(name=name):
                w={k:dict(v) for k,v in self.waves.items()}; w[wave][name]+=b'x'
                with self.assertRaises(ValueError): c.plan(self.receipt,w,self.donor)
        with tempfile.TemporaryDirectory() as td:
            root=pathlib.Path(td)
            for wave,files in self.waves.items():
                for name,data in files.items():
                    if name.split('/')[0].endswith('.vst3'):
                        p=root/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(data)
            c.verify_bundles(self.receipt,self.waves,root)
            p=root/self.receipt['modules']['MHACLogos']['binary']; p.write_bytes(p.read_bytes()+b'x')
            with self.assertRaises(ValueError): c.verify_bundles(self.receipt,self.waves,root)

class RawFormat(unittest.TestCase):
    def test_wave(self):
        import struct
        header=struct.pack('<4sI4s4sIHHIIHH4sI',b'RIFF',52,b'WAVE',b'fmt ',16,3,2,48000,384000,8,32,b'data',16)
        with patch.object(c,'FRAMES',2):
            stem=header+struct.pack('<4f',.1,-.1,.2,-.2)
            c.wave_check(stem)
            mixed,peak=c.mix({t:stem for t in c.TRACKS}); self.assertAlmostEqual(peak,.49,places=6)
            self.assertEqual(len(mixed),60)
            loud=header+struct.pack('<4f',.9,-.9,.9,-.9)
            with self.assertRaises(ValueError): c.mix({t:loud for t in c.TRACKS})
            for values in [(0,0,0,0),(1.1,0,0,0),(float('nan'),0,0,0)]:
                with self.subTest(values=values), self.assertRaises(ValueError): c.wave_check(header+struct.pack('<4f',*values))
            with self.assertRaises(ValueError): c.wave_check(header+b'x')

if __name__=='__main__': unittest.main()
