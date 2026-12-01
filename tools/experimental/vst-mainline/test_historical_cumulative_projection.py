"""Three authentic historical donors: projection only, no source relabel or host run."""
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import unittest
import zipfile
from release_metadata import read_moduleinfo, read_source_receipt

PINS = {
    'MHAC_FOUNDATION_DONOR': '26e32b0cf4b14e8bc3a97b81c31700764bcf787dde7f0bf71ab77efc472a7e81',
    'MHAC_TTS_INTAKE_DONOR': '20fe46b5e6f9400f020bde05b98ebd80ee62a5411e3a4cab1f83e2bc21fe9d28',
    'MHAC_TTS_COMPOSITION_DONOR': 'b87a85178aa97d73147aac1839239dd529721679ad407b41027e895277847097',
}
BASE = '833c5fdefe63c2f7c461b014d37e015fbd24caba'
TTS = '6e7bf403add872b51a75ddbc76f0e8d6daddd006'
COMPOSITION = 'ef799646a9a53ec5c21666ade116d15bc8259fd2'
TRACKS = dict(logos='MHACLogos', articulum='MHACArticulum',
              polyphoneme='MHACPolyphoneme', **{'semantic-voices':'MHACSemanticVoices'})


def sha(data):
    return hashlib.sha256(data).hexdigest()


def open_zip(raw):
    z = zipfile.ZipFile(io.BytesIO(raw))
    if z.testzip() is not None:
        raise ValueError('archive CRC failure')
    return z


@unittest.skipUnless(all(os.environ.get(k) for k in PINS), 'three exact historical archives required')
class HistoricalProjection(unittest.TestCase):
    def setUp(self):
        self.archives = {}
        for k, digest in PINS.items():
            data = Path(os.environ[k]).read_bytes()
            self.assertEqual(sha(data), digest)
            z = open_zip(data)
            self.addCleanup(z.close)
            self.archives[k] = z

    def test_cross_donor_identity_and_projection(self):
        suite = self.archives['MHAC_TTS_INTAKE_DONOR']
        donor = self.archives['MHAC_TTS_COMPOSITION_DONOR']
        self.assertEqual(json.loads(suite.read('source.json'))['source'], TTS)
        self.assertEqual(donor.read('evidence-head.txt').decode().strip(), COMPOSITION)
        with open_zip(self.archives['MHAC_FOUNDATION_DONOR'].read('MHAC-VST3-Windows-x64.zip')) as base:
            cat = json.loads(base.read('MHAC-VST3/Catalogue/catalogue.json'))
            self.assertEqual(cat['source'], BASE)
            self.assertEqual(len(cat['plugins']), 17)
            paths = {n.removeprefix('MHAC-VST3/') for n in base.namelist()}
            cids, names = set(), set()
            for p in cat['plugins']:
                bundle = p['bundle']
                self.assertNotIn(bundle.casefold(), names)
                names.add(bundle.casefold())
                prefix = 'MHAC-VST3/VST3/'+p['kind']+'/'+bundle+'/Contents/'
                self.assertEqual(sha(base.read(prefix+'x86_64-win/'+bundle)), p['binary_sha256'])
                info = read_moduleinfo(base.read(prefix+'Resources/moduleinfo.json'))
                classes = {c['Category']:c['CID'] for c in info['Classes']}
                self.assertEqual(classes, p['classes'])
                self.assertFalse(cids.intersection(classes.values()))
                cids.update(classes.values())
                self.assertEqual(read_source_receipt(base.read('MHAC-VST3/Qualification/'+bundle+'/BUILD-SOURCE.txt')),
                                 {'source':BASE, 'sdk':'9fad9770f2ae8542ab1a548a68c1ad1ac690abe0'})
            self.assertEqual(sum(n.startswith('Presets/') and n.endswith('.vstpreset') for n in paths), 48)
        preset_counts = {}
        for wave, number in [('first','002'), ('second','003')]:
            with open_zip(suite.read(f'{wave}/MHAC-VST-TTS-FOUNDRY-{number}.zip')) as z:
                self.assertEqual(json.loads(z.read('Provenance/source.json'))['source_sha'], TTS)
                modules = {}
                for n in z.namelist():
                    if n.endswith('/moduleinfo.json') and n.split('/')[0].endswith('.vst3'):
                        info = read_moduleinfo(z.read(n))
                        classes = {c['Category']:c['CID'] for c in info['Classes']}
                        bundle = n.split('/')[0]
                        self.assertEqual(len(classes), 2)
                        self.assertNotIn(bundle.casefold(), names)
                        names.add(bundle.casefold())
                        self.assertFalse(cids.intersection(classes.values()))
                        cids.update(classes.values())
                        modules[classes['Audio Module Class']] = bundle
                self.assertEqual(len(modules), 2)
                for n in z.namelist():
                    if n.split('/')[0].endswith('.vst3'):
                        paths.add('VST3/Instruments/'+n)
                    else:
                        paths.add('Qualification/TTS/Payloads/'+wave+'/'+n)
                    if n.endswith('.vstpreset'):
                        data = z.read(n)
                        self.assertEqual(data[:4], b'VST3')
                        bundle = modules[data[8:40].decode()]
                        paths.add('Presets/'+bundle+'/'+n)
                        preset_counts[bundle] = preset_counts.get(bundle, 0)+1
        self.assertEqual(set(preset_counts), {m+'.vst3' for m in TRACKS.values()})
        self.assertEqual(set(preset_counts.values()), {4})
        for track in ('logos','articulum'):
            name = track+'-folded-light.vstpreset'
            self.assertEqual(donor.read('Presets/'+name)[:4], b'VST3')
            paths.add('Presets/'+TRACKS[track]+'.vst3/Performance/'+name)
        self.assertEqual((len(names),len(cids)), (21,42))
        self.assertEqual(sum(n.startswith('Presets/') and n.endswith('.vstpreset') for n in paths), 66)
        for n in suite.namelist():
            if not n.endswith('.zip'):
                paths.add('Qualification/TTS/SourceSuiteEvidence/'+n)
        for n in list(paths):
            if n.startswith('Presets/') and n.split('/')[1][:-5] in TRACKS.values():
                track = next(t for t,m in TRACKS.items() if m+'.vst3' == n.split('/')[1])
                leaf = PurePosixPath(n).name
                paths.add('Qualification/TTS/CompositionInputs/Presets/'+track+'/'+leaf)
                for ext in ('bin','txt'):
                    paths.add('Qualification/TTS/CompositionReplay/Imports/'+track+'/'+leaf+'.'+ext)
        for edition in ('Original','Performance'):
            for track in TRACKS:
                for ext in ('wav','bin','txt'):
                    paths.add(f'Qualification/TTS/CompositionReplay/{edition}/{track}.{ext}')
        self.assertEqual(len({n.casefold() for n in paths}), len(paths))
        # Conservative conventional path budget, not Windows runtime proof.
        self.assertLessEqual(max(map(len, paths)), 120)

    def test_composition_input_equivalence(self):
        suite = self.archives['MHAC_TTS_INTAKE_DONOR']
        donor = self.archives['MHAC_TTS_COMPOSITION_DONOR']
        with open_zip(suite.read('second/MHAC-VST-TTS-FOUNDRY-003.zip')) as z:
            for edition, root in [('Original','WorkshopSession'), ('Performance','WorkshopSessionRefined')]:
                for n in [t+'.csv' for t in TRACKS]+['folded-light.mid','score.json','session-frames.txt',
                                                       'Stems/polyphoneme.wav','Stems/semantic-voices.wav']:
                    self.assertEqual(sha(donor.read(edition+'/'+n)), sha(z.read(root+'/'+n)), n)
            for n in ('paper-canon.vstpreset','glass-door.vstpreset'):
                self.assertEqual(donor.read('Presets/'+n), z.read('ModuleSpecimens/Presets/'+n))


if __name__ == '__main__': unittest.main()
