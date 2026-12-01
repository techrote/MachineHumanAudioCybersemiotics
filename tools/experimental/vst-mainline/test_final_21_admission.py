import tempfile
import unittest
from unittest import mock
from pathlib import Path
from final_21_admission import verify_payload, verify_provenance, verify_cold_archive
from final_21_inventory import sha
import zipfile


class AdmissionTests(unittest.TestCase):
    def test_payload_bytes_and_population(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p = root/'a'; p.write_bytes(b'original')
            verify_payload(root, {'a':b'original'})
            p.write_bytes(b'mutated')
            with self.assertRaises(ValueError): verify_payload(root, {'a':b'original'})
            p.write_bytes(b'original')
            (root/'extra').write_bytes(b'extra')
            with self.assertRaises(ValueError): verify_payload(root, {'a':b'original'})
            (root/'extra').unlink(); p.unlink()
            with self.assertRaises(ValueError): verify_payload(root, {'a':b'original'})
    def test_provenance(self):
        receipt = {'source':'a'*40,'tree':'b'*40,'platform':'windows-x64','modules':{}}
        digest = 'c'*64
        intake = {**receipt,'run':1,'artifact_id':2,'artifact_sha256':digest}
        verify_provenance(intake,receipt,digest)
        for key,value in [('source','d'*40),('tree','d'*40),('artifact_sha256','d'*64),('run',False),('artifact_id',0),('modules',{'extra':{}})]:
            with self.subTest(key=key):
                with self.assertRaises(ValueError): verify_provenance({**intake,key:value},receipt,digest)
    def test_cold_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); path=root/'candidate.zip'
            expected={'a.bin':sha(b'a'), 'sub/b.bin':sha(b'b')}
            manifest=''.join(f'{d}  {n}\n' for n,d in expected.items()).encode()
            good={'a.bin':b'a','sub/b.bin':b'b','SHA256SUMS':manifest}
            def build(rows):
                with zipfile.ZipFile(path,'w') as z:
                    for n,data in rows.items(): z.writestr('MHAC-VST3/'+n,data)
            build(good)
            self.assertEqual(verify_cold_archive(path,expected,manifest,root)['members'],3)
            for bad in ({**good,'a.bin':b'x'}, {**good,'SHA256SUMS':b'fake'}, {**good,'extra':b'x'}, {k:v for k,v in good.items() if k!='a.bin'}):
                build(bad)
                with self.assertRaises(ValueError): verify_cold_archive(path,expected,manifest,root)
            build({'../bad':b'x','SHA256SUMS':manifest})
            with self.assertRaises(ValueError): verify_cold_archive(path,{'../bad':sha(b'x')},manifest,root)


    def test_cold_archive_normalized_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); path=root/'candidate.zip'
            expected={'sub/b.bin':sha(b'b')}
            manifest=f"{expected['sub/b.bin']}  sub/b.bin\n".encode()
            with zipfile.ZipFile(path,'w') as z:
                z.writestr('MHAC-VST3/sub/b.bin',b'b')
                z.writestr('MHAC-VST3/SHA256SUMS',manifest)
            self.assertEqual(verify_cold_archive(path,expected,manifest,root)['members'],2)
            data=path.read_bytes(); good=b'MHAC-VST3/sub/b.bin'; bad=b'MHAC-VST3/sub\\b.bin'
            self.assertEqual(data.count(good),2)
            path.write_bytes(data.replace(good,bad))
            with mock.patch.object(zipfile.os,'sep','\\'):
                with zipfile.ZipFile(path) as z:
                    i=z.infolist()[0]
                    self.assertEqual(i.orig_filename,bad.decode('ascii'))
                    self.assertEqual(i.filename,good.decode('ascii'))
                with self.assertRaisesRegex(ValueError,'cold archive unsafe path'):
                    verify_cold_archive(path,expected,manifest,root)


if __name__ == '__main__': unittest.main()
