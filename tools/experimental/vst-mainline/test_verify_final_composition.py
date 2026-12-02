import copy
import json
import tempfile
import unittest
from pathlib import Path
from verify_final_composition import sha, verify


class FinalCompositionTests(unittest.TestCase):
    def test_population_and_faults(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tracks = {t: (t, 'chosen') for t in ('logos', 'articulum', 'polyphoneme', 'semantic-voices')}
            editions = ('Original', 'Performance')
            bank = {t + '/' + p: (t, (t + p).encode()) for t in tracks for p in ('chosen', 'a', 'b', 'c')}
            for t in ('logos', 'articulum'):
                bank[t + '/extra'] = (t, b'extra')
            intake = dict(source='a'*40, tree='b'*40, platform='windows-x64', artifact_sha256='c'*64,
                          modules={t: dict(processor=t, binary_sha256=sha(t.encode())) for t in tracks})
            result = dict(source=intake['source'], tree=intake['tree'], platform=intake['platform'],
                          source_suite_sha256=intake['artifact_sha256'], renderer_sha256='d'*64, records={}, mixes={})
            expected = {}
            gains = {t: .1 for t in tracks}
            def put(n, data):
                p = root/n; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
            def component(data, cid): return data + cid.encode()
            def wave_check(data):
                if not data.startswith(b'WAV'): raise ValueError('fixture wave')
            def mix(stems): return b''.join(stems[t] for t in tracks), .2
            jobs = {'Imports/'+p:(t,p,False) for p,(t,_) in bank.items()}
            jobs.update({e+'/'+t:(t,t+'/chosen',True) for e in editions for t in tracks})
            for key,(t,p,render) in jobs.items():
                data=bank[p][1]; state=component(data,t); log=(('COLLECTION_TRACK_PASS ' if render else 'COLLECTION_PRESET_PASS ')+t+'\n').encode()
                put(key+'.bin',state); put(key+'.txt',log)
                rec=dict(preset_sha256=sha(data),component_sha256=sha(state),binary_sha256=intake['modules'][t]['binary_sha256'],log_sha256=sha(log))
                if render:
                    stem=b'WAV'+t.encode(); put(key+'.wav',stem); rec['stem_sha256']=sha(stem)
                    expected[key]=sha(stem)
                result['records'][key]=rec
            for e in editions:
                data,peak=mix({t:(root/(e+'/'+t+'.wav')).read_bytes() for t in tracks}); put(e+'/mix.wav',data)
                result['mixes'][e]=dict(sha256=sha(data),peak=peak,gains=gains)
            put('composition-replay.json',json.dumps(result).encode())
            def check(r=result): return verify(root,r,intake,bank,tracks,editions,expected,component,wave_check,mix,gains,'d'*64)
            self.assertEqual(check()['files'],63)
            pin = expected.pop('Original/logos')
            with self.assertRaisesRegex(ValueError, 'composition population'): check()
            expected['Original/logos'] = pin
            for key,value in [('source','f'*40),('tree','f'*40),('source_suite_sha256','f'*64),('renderer_sha256','f'*64)]:
                with self.subTest(key=key):
                    bad=copy.deepcopy(result); bad[key]=value
                    with self.assertRaises(ValueError): check(bad)
            for key in ('preset_sha256','component_sha256','binary_sha256','log_sha256','stem_sha256'):
                with self.subTest(key=key):
                    bad=copy.deepcopy(result); bad['records']['Original/logos'][key]='f'*64
                    with self.assertRaises(ValueError): check(bad)
            bad=copy.deepcopy(result); del bad['records']['Original/logos']
            with self.assertRaises(ValueError): check(bad)
            bad=copy.deepcopy(result); bad['mixes']['Original']['peak']=float('nan')
            with self.assertRaises(ValueError): check(bad)
            for n in ('Original/logos.bin','Original/logos.txt','Original/logos.wav','Original/mix.wav'):
                with self.subTest(file=n):
                    data=(root/n).read_bytes(); put(n,b'corrupt')
                    with self.assertRaises(ValueError): check()
                    put(n,data)
            put('extra.bin',b'extra')
            with self.assertRaises(ValueError): check()
            (root/'extra.bin').unlink()
            self.assertEqual(check()['imports'],18)


if __name__ == '__main__': unittest.main()
