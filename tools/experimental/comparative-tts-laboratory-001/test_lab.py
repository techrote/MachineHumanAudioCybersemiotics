import io, json, stat, unittest, wave, zipfile
import numpy as np
from lab import safe, sha, require, metrics, match, decode, engine, verified, ROOT

def wav(vals):
    b=io.BytesIO()
    with wave.open(b,'wb') as w:w.setnchannels(1);w.setsampwidth(2);w.setframerate(24000);w.writeframes(np.array(vals,dtype='<i2').tobytes())
    return b.getvalue()
def archive(names):
    b=io.BytesIO()
    with zipfile.ZipFile(b,'w') as z:
        for n in names:z.writestr(n,b'x')
    return zipfile.ZipFile(io.BytesIO(b.getvalue()))
class Tests(unittest.TestCase):
    def test_paths(self):
        for n in ('../x','/x','C:/x','a\\b','a/../x','NUL.wav','a.','a//b'):
            with self.subTest(n=n),self.assertRaises(ValueError):safe(archive([n]))
    def test_duplicate(self):
        with self.assertRaises(ValueError):safe(archive(['A.wav','a.wav']))
    def test_hash(self):
        z=archive(['x']);verified(z,'x',sha(b'x'))
        with self.assertRaises(ValueError):verified(z,'x',sha(b'y'))
    def test_clip_silence(self):
        self.assertEqual(metrics(wav([0,32767,-32768,0]))['clipped_samples'],2)
        self.assertTrue(metrics(wav([0]*2000))['all_zero'])
    def test_match(self):
        b=wav([30000,-30000]*1000);m,g=match(b);self.assertLess(g,1);self.assertLessEqual(metrics(m)['peak'],10**(-3/20));self.assertEqual(sha(b),metrics(b)['sha256'])
        quiet=wav([1,-1]*1000);self.assertEqual(match(quiet)[1],1)
    def test_truncated(self):
        with self.assertRaises(ValueError):decode(wav([100]*300)[:-2])
    def test_deterministic(self):
        b=wav([100,-100]*1000);self.assertEqual(metrics(b),metrics(b));self.assertEqual(match(b),match(b))
    def test_corpus(self):
        import hashlib
        b=(ROOT/'corpus-baseline.json').read_bytes();c=json.loads((ROOT/'catalogue.json').read_text());self.assertEqual(hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),c['corpus']['git_blob']); ids=[x['id'] for x in json.loads(b)['items']];self.assertEqual(len(set(ids)),17)
    def test_engine(self):self.assertEqual(engine('module-specimens/articulum-loaded-spoken.wav'),'articulum');self.assertIsNone(engine('unknown.wav'))
if __name__=='__main__':unittest.main()
