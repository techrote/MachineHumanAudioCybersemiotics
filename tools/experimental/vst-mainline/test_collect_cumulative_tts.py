import copy
import json
import tempfile
import unittest
from pathlib import Path
from collect_cumulative_tts import WORKFLOW, select_run, select_artifact, stage, sha

SOURCE = 'a'*40


class CollectorTests(unittest.TestCase):
    def test_run(self):
        r = dict(head_sha=SOURCE,event='pull_request',path=WORKFLOW,id=1,status='completed',conclusion='success')
        self.assertEqual(select_run([r],SOURCE,'pull_request'),1)
        self.assertIsNone(select_run([{**r,'head_sha':'b'*40}],SOURCE,'pull_request'))
        self.assertIsNone(select_run([r,{**r,'id':2,'status':'in_progress'}],SOURCE,'pull_request'))
        with self.assertRaises(ValueError):
            select_run([r,{**r,'id':2,'conclusion':'failure'}],SOURCE,'pull_request')

    def test_artifact(self):
        a = dict(name='MHAC-006-SOURCE-QUALIFICATION-Windows',expired=False,id=2,
                 workflow_run=dict(id=1,head_sha=SOURCE),digest='sha256:'+'a'*64,size_in_bytes=100)
        self.assertEqual(select_artifact([a],1,SOURCE),a)
        for bad in ([a,a],[{**a,'expired':True}],[{**a,'digest':'none'}],
                    [{**a,'workflow_run':dict(id=1,head_sha='b'*40)}]):
            with self.assertRaises(ValueError):
                select_artifact(bad,1,SOURCE)

    def test_stage(self):
        rows=[]; lock={'plugins':[]}; waves={'first':{}}; modules={}
        for i in range(21):
            m=f'Module{i}'; b=m+'.vst3'; c={'Audio Module Class':str(i*2),'Component Controller Class':str(i*2+1)}
            lock['plugins'].append(dict(bundle=b,classes=c,origin='corrected17' if i<17 else 'first-wave'))
            if i<17:
                rows.append(dict(bundle=b,classes=c,source=SOURCE)); continue
            binary=b+'/Contents/x86_64-win/'+b
            files=waves['first']; files[binary]=b'binary'+bytes([i]); presets={}
            for j in range(4):
                name=f'Presets/{m}-{j}.vstpreset'; files[name]=bytes([i,j]); presets[name]=sha(files[name])
            modules[m]=dict(wave='first',processor=c['Audio Module Class'],controller=c['Component Controller Class'],binary=binary,binary_sha256=sha(files[binary]),presets=presets,version='0.1',parameter_ids=[1],package_sha256='f'*64)
        receipt=dict(source=SOURCE,platform='windows-x64',modules=modules)
        for failure in ('source','hash','class','collision',None):
            with tempfile.TemporaryDirectory() as td:
                out=Path(td); cat=out/'Catalogue/catalogue.json'; cat.parent.mkdir(); cat.write_text(json.dumps(dict(source=SOURCE,plugins=rows)))
                r=copy.deepcopy(receipt)
                if failure=='source': r['source']='b'*40
                if failure=='hash': r['modules']['Module17']['binary_sha256']='b'*64
                if failure=='class': r['modules']['Module17']['processor']='bad'
                if failure=='collision':
                    dest=out/'VST3/Instruments'/modules['Module17']['binary']; dest.parent.mkdir(parents=True); dest.write_bytes(b'prior')
                if failure:
                    with self.assertRaises(ValueError): stage(out,lock,r,waves,{},dict(run=1,artifact_id=2,artifact_sha256='c'*64))
                    self.assertEqual(len(json.loads(cat.read_text())['plugins']),17)
                else:
                    stage(out,lock,r,waves,{},dict(run=1,artifact_id=2,artifact_sha256='c'*64))
                    self.assertEqual(len(json.loads(cat.read_text())['plugins']),21)
                    self.assertEqual(len(list((out/'Presets').rglob('*.vstpreset'))),16)
                    self.assertEqual((out/'VST3/Instruments'/modules['Module17']['binary']).read_bytes(),waves['first'][modules['Module17']['binary']])


if __name__=='__main__': unittest.main()
