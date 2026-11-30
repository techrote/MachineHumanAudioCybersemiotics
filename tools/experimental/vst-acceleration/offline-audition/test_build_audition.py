import io
import json
import pathlib
import struct
import tempfile
import unittest
import wave
import zipfile

from html.parser import HTMLParser

from build_audition import attenuate, build, digest, ROOT

SOURCE = '1'*40


def clip(values, channels=2):
    out = io.BytesIO()
    with wave.open(out, 'wb') as w:
        w.setparams((channels, 2, 48000, len(values)//channels, 'NONE', 'not compressed'))
        w.writeframes(struct.pack('<'+'h'*len(values), *values))
    return out.getvalue()


class AuditionTests(unittest.TestCase):
    def test_signed_gain(self):
        values = [-32768, 32767, -7, 7, -3, 3, 0, 4]
        data, frames, before, after = attenuate(clip(values))
        with wave.open(io.BytesIO(data)) as r:
            self.assertEqual(struct.unpack('<8h', r.readframes(frames)), (-8192,8191,-1,1,0,0,0,1))
        self.assertEqual((frames,before,after), (4,32768,8192))

    def test_invalid_audio(self):
        with self.assertRaises(ValueError):
            attenuate(clip([1,2], channels=1))
        with self.assertRaises(ValueError):
            attenuate(clip([1,2,3,4])[:-2])

    def test_build_and_refusals(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            package = root/'fixture.zip'
            def populate(name='Audio/Effects/Test.vst3/demo.wav', source=SOURCE):
                with zipfile.ZipFile(package,'w') as z:
                    z.writestr(ROOT+'Catalogue/catalogue.json', json.dumps({'source':source,'plugins':[{'source':source,'name':'<test>','kind':'Effects','version':'1','bundle':'Test.vst3'}]}))
                    z.writestr(ROOT+name,clip([32767,-32768]))
                    z.writestr(ROOT+'Sessions/Stems/test-chain/dry.wav',clip([4,-4]))
                return digest(package.read_bytes())
            sha = populate()
            result=build(package,sha,SOURCE,root/'good')
            self.assertEqual(len(result['clips']),2)
            class AudioParser(HTMLParser):
                def __init__(self):
                    super().__init__(); self.sources = []
                def handle_starttag(self, tag, attrs):
                    if tag == 'audio':
                        self.sources.append(dict(attrs)['src'])
            parser = AudioParser(); parser.feed((root/'good/index.html').read_text())
            self.assertCountEqual(parser.sources, [r['preview'] for r in result['clips']])
            self.assertEqual(digest((root/'good/clips/001.wav').read_bytes()), result['clips'][0]['preview_sha256'])
            self.assertIn('&lt;test&gt;', (root/'good/index.html').read_text())
            for expected, src, output in [('0'*64,SOURCE,'bad-hash'),(sha,'2'*40,'bad-source'),(sha,SOURCE,'good')]:
                with self.subTest(output=output), self.assertRaises(ValueError):
                    build(package,expected,src,root/output)
            for name in ['Audio/Effects/Other.vst3/demo.wav','Audio/Effects/Test.vst3/../demo.wav']:
                with self.subTest(name=name), self.assertRaises(ValueError):
                    build(package,populate(name),SOURCE,root/'bad-member')


if __name__ == '__main__':
    unittest.main()
