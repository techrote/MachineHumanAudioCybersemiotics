import hashlib
import io
import os
from pathlib import Path
import unittest
import zipfile
from release_metadata import read_moduleinfo, read_source_receipt


class Metadata(unittest.TestCase):
    def test_sdk_trailing_commas_and_quoted_text(self):
        self.assertEqual(read_moduleinfo(b'\xef\xbb\xbf{"Name":"literal,}","Classes":[{"CID":"x",},],}'),
                         {'Name':'literal,}', 'Classes':[{'CID':'x'}]})
        self.assertEqual(read_moduleinfo(br'{"Name":"escaped \" ,]",}'), {'Name':'escaped " ,]'})

    def test_duplicate_members_and_nonfinite(self):
        for data in (b'{"Classes":[],"Classes":[]}',
                     b'{"Classes":[{"CID":"bad","CID":"good"}]}',
                     b'{"CID":"bad","C\\u0049D":"good"}',
                     b'{"x":NaN}', b'{"x":Infinity}', b'{"x":-Infinity}'):
            with self.subTest(data=data), self.assertRaises(ValueError):
                read_moduleinfo(data)

    def test_source_receipt(self):
        self.assertEqual(read_source_receipt(b'\xef\xbb\xbfsdk=abc\r\nsource=def\r\n'), {'sdk':'abc','source':'def'})
        for data in (b'sdk=bad\nsdk=abc\nsource=def\n', b'source=bad\nsource=def\n', b'not a pair'):
            with self.subTest(data=data), self.assertRaises(ValueError):
                read_source_receipt(data)

    @unittest.skipUnless(os.environ.get('MHAC_FOUNDATION_DONOR'), 'exact historical distribution optional')
    def test_real_foundation_metadata(self):
        raw = Path(os.environ['MHAC_FOUNDATION_DONOR']).read_bytes()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), '26e32b0cf4b14e8bc3a97b81c31700764bcf787dde7f0bf71ab77efc472a7e81')
        with zipfile.ZipFile(io.BytesIO(raw)) as outer:
            self.assertIsNone(outer.testzip())
            with zipfile.ZipFile(io.BytesIO(outer.read('MHAC-VST3-Windows-x64.zip'))) as inner:
                self.assertIsNone(inner.testzip())
                names = [n for n in inner.namelist() if n.startswith('MHAC-VST3/VST3/') and n.endswith('/moduleinfo.json')]
                self.assertEqual(len(names),17)
                cids = set()
                for name in names:
                    data = inner.read(name)
                    info = read_moduleinfo(data)
                    self.assertEqual(len(info['Classes']),2)
                    for cls in info['Classes']:
                        self.assertNotIn(cls['CID'], cids)
                        cids.add(cls['CID'])
                    # Preserve valid trailing comma formatting and inject a
                    # second member ahead of the existing one.
                    mutated = data.decode('utf-8-sig').replace('"Classes"', '"Classes": [], "Classes"', 1)
                    self.assertNotEqual(mutated, data.decode('utf-8-sig'))
                    with self.assertRaisesRegex(ValueError,'duplicate JSON member'):
                        read_moduleinfo(mutated.encode())
                self.assertEqual(len(cids),34)


if __name__ == '__main__': unittest.main()
