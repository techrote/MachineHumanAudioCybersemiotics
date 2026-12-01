import copy
import tempfile
import unittest
from pathlib import Path
from final_21_inventory import sha, verify


class Inventory(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.tracks = {t:(m, t+'-edited.vstpreset') for t,m in zip(('logos','articulum','polyphoneme','semantic-voices'),('MHACLogos','MHACArticulum','MHACPolyphoneme','MHACSemanticVoices'))}
        self.lock = {'plugins':[]}
        self.cat = {'source':'a'*40,'plugins':[]}
        self.intake = {'source':'a'*40,'modules':{}}
        self.bank = {}
        for i,m in enumerate(['Base'+str(i) for i in range(17)]+[p[0] for p in self.tracks.values()]):
            n = m+'.vst3'; cid = f'{i*2:032X}'; kind = 'Instruments'
            classes = {'Audio Module Class':cid,'Component Controller Class':f'{i*2+1:032X}'}
            self.lock['plugins'].append(dict(bundle=n,classes=classes,origin='corrected17' if i<17 else 'tts'))
            p = 3 if i<14 else 2 if i<17 else 4
            blob = m.encode()
            self.cat['plugins'].append(dict(bundle=n,classes=classes,kind=kind,source='a'*40,presets=p,binary_sha256=sha(blob)))
            self.put('VST3/'+kind+'/'+n+'/Contents/x86_64-win/'+n,blob)
            row = dict(binary_sha256=sha(blob),processor=cid,presets={})
            for j in range(p):
                name = 'Bank/'+str(j)+'.vstpreset'; data = cid.encode()+str(j).encode()
                self.put('Presets/'+n+'/'+name,data)
                row['presets'][name] = sha(data)
                if i>=17:
                    track = next(t for t,pair in self.tracks.items() if pair[0]==m)
                    self.bank[track+'/'+Path(name).name] = (track,data)
            if i>=17:
                self.intake['modules'][m] = row
                if track in ('logos','articulum'):
                    self.bank[track+'/'+self.tracks[track][1]] = (track,cid.encode()+b'edit')
    def put(self,n,data):
        p=self.root/n; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(data)
    def check(self,install=False):
        def preset(data,cid):
            if not data.startswith(cid.encode()): raise ValueError('CID')
        return verify(self.root,self.lock,self.cat,self.intake,self.bank,self.tracks,preset,install_edits=install)
    def test_valid_and_repeated_read_only(self):
        self.assertEqual(self.check(True)['presets'],66)
        self.assertEqual(self.check()['modules'],21)
        self.assertEqual(self.cat['plugins'][17]['presets'],5)
        self.assertEqual(self.cat['plugins'][19]['presets'],4)
    def test_missing_foundation(self):
        (self.root/'Presets/Base0.vst3/Bank/0.vstpreset').unlink()
        with self.assertRaises(ValueError): self.check(True)
    def test_wrong_binary(self):
        self.put('VST3/Instruments/Base0.vst3/Contents/x86_64-win/Base0.vst3',b'wrong')
        with self.assertRaises(ValueError): self.check(True)
    def test_wrong_tts_bytes(self):
        self.put('Presets/MHACLogos.vst3/Bank/0.vstpreset',b'wrong')
        with self.assertRaises(ValueError): self.check(True)
    def test_extra_tts(self):
        self.put('Presets/MHACLogos.vst3/extra.vstpreset',b'wrong')
        with self.assertRaises(ValueError): self.check(True)
    def test_wrong_base_cid(self):
        self.put('Presets/Base0.vst3/Bank/0.vstpreset',b'wrong')
        with self.assertRaises(ValueError): self.check(True)
    def test_edited_preset_changed(self):
        self.check(True)
        self.put('Presets/MHACLogos.vst3/Performance/logos-edited.vstpreset',b'wrong')
        with self.assertRaises(ValueError): self.check()
    def test_catalogue_count_drift(self):
        self.check(True)
        self.cat['plugins'][17]['presets']=4
        with self.assertRaises(ValueError): self.check()
    def test_unexpected_bundle(self):
        self.put('VST3/Instruments/Extra.vst3/Contents/foo',b'wrong')
        with self.assertRaises(ValueError): self.check(True)
    def test_wrong_receipt_hash(self):
        self.intake['modules']['MHACLogos']['binary_sha256']='f'*64
        with self.assertRaises(ValueError): self.check(True)


if __name__ == '__main__': unittest.main()
