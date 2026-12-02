"""Synthetic transport faults plus optional real donor replay (not native execution)."""
import io
import json
import os
import pathlib
import unittest
import zipfile
from unittest import mock
from tts_fresh_intake import admit, archive, sha


def packed(entries):
    buf=io.BytesIO()
    with zipfile.ZipFile(buf,'w',zipfile.ZIP_DEFLATED) as z:
        for k,v in entries: z.writestr(k,v)
    return buf.getvalue()



def raw_member_name(data, good, bad):
    # Replace both local and central name bytes after writing, since ZipInfo
    # sanitizes names on Windows (and NUL on every platform) during writestr.
    if len(good) != len(bad) or data.count(good) != 2:
        raise AssertionError('fixture must replace exactly two equal-length names')
    return data.replace(good, bad)


class Transport(unittest.TestCase):
    def test_archive(self):
        self.assertEqual(archive(packed([('a/b',b'1')])),{'a/b':b'1'})
        for paths in [('a/B','A/c'),('a','a/b'),('../a',),('CON.txt',),('a. ',)]:
            with self.subTest(paths=paths), self.assertRaises(ValueError):
                archive(packed([(p,b'1') for p in paths]))


    def test_raw_member_names(self):
        good = packed([('a/b', b'1')])
        for sep in ('/', '\\'):
            with mock.patch.object(zipfile.os, 'sep', sep):
                self.assertEqual(archive(good), {'a/b': b'1'})
                for bad in (b'a\\b', b'a\x00b'):
                    with self.subTest(sep=sep, bad=bad):
                        data = raw_member_name(good, b'a/b', bad)
                        with zipfile.ZipFile(io.BytesIO(data)) as z:
                            i = z.infolist()[0]
                            self.assertEqual(i.orig_filename, bad.decode('ascii'))
                            if bad == b'a\x00b': self.assertEqual(i.filename, 'a')
                            elif sep == '\\': self.assertEqual(i.filename, 'a/b')
                        with self.assertRaisesRegex(ValueError, 'unsafe path'):
                            archive(data)


@unittest.skipUnless(os.getenv('MHAC_TTS_INTAKE_DONOR'),'optional exact historical artifact')
class Donor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.outer=archive(pathlib.Path(os.environ['MHAC_TTS_INTAKE_DONOR']).read_bytes())
        cls.source='6e7bf403add872b51a75ddbc76f0e8d6daddd006'
        cls.tree='9942b7450525c7628fe839b966eb280ea43cf84b'

    def check(self,outer=None,source=None,platform='windows-x64'):
        return admit(self.outer if outer is None else outer,source or self.source,self.tree,platform,historical_fixture=True)

    def test_positive(self):
        receipt,_=self.check(); self.assertEqual(len(receipt['modules']),4)
        self.assertEqual(sum(len(x['presets']) for x in receipt['modules'].values()),16)

    def test_adverse(self):
        with self.assertRaisesRegex(ValueError,'fresh source'): self.check(source='a'*40)
        with self.assertRaisesRegex(ValueError,'platform'): self.check(platform='linux-x86_64')
        for key,change,reason in [
            ('completed.json',lambda b:b.replace(b'PASS',b'FAIL'),'fresh source'),
            ('first/source-head.txt',lambda b:b'0'*40,'wave head'),
            ('first/validation/package-sha256.txt',lambda b:b'0'*64+b'  fake.zip','package receipt'),
            ('first/validation/final-MHACLogos-host.txt',lambda b:b.replace(b'FACTORY_CIDS',b'INVALID_CIDS'),'native host'),
            ('second/validation/extracted-MHACPolyphoneme-host.txt',lambda b:b.replace(b'WORKSHOP_M5_CONTINUITY_PASS',b'FAIL'),'M5 replay'),
        ]:
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,reason):
                altered=dict(self.outer); altered[key]=change(altered[key]); self.check(altered)
        # Rebind the external package digest and inner manifest so the semantic
        # module gate, not a stale checksum, must reject the wrong version.
        altered=dict(self.outer); k='first/MHAC-VST-TTS-FOUNDRY-002.zip'
        inner=archive(altered[k]); meta='MHACLogos.vst3/Contents/Resources/moduleinfo.json'
        inner[meta]=inner[meta].replace(b'0.2.0',b'9.9.9'); manifest=json.loads(inner['PAYLOAD-MANIFEST.json']); manifest[meta]={'bytes':len(inner[meta]),'sha256':sha(inner[meta])}; inner['PAYLOAD-MANIFEST.json']=json.dumps(manifest).encode()
        altered[k]=packed(inner.items()); altered['first/validation/package-sha256.txt']=(sha(altered[k])+'  '+k.split('/')[-1]).encode()
        with self.assertRaisesRegex(ValueError,'module identity/version'): self.check(altered)

if __name__=='__main__': unittest.main()
