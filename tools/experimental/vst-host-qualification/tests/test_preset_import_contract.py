"""Test authored-preset verifier boundaries with synthetic, not native, fixtures."""
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'orchestration'))
import preset_import as p


def fixture(gain, generation):
    body = struct.pack('<4d',gain,0,0,0)+b'PP01'+struct.pack('<I',generation)+b'authored-score'
    comp = b'FV01'+struct.pack('<I',len(body))+body
    return b'VST3\x01\x00\x00\x00'+p.CID.encode()+struct.pack('<Q',48+len(comp))+comp+b'List'+struct.pack('<I4sQQ',1,b'Comp',48,len(comp))


class PresetImportContract(unittest.TestCase):
    def test_actual_bytes_and_phase_refusal(self):
        target=fixture(.75,101); default=fixture(.6,0); imported=fixture(.75,1)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); src=root/'input.vstpreset'; src.write_bytes(target)
            save=root/'save';save.mkdir(); restore=root/'restore';restore.mkdir()
            for n,b in [('preset-default.vstpreset',default),('preset-imported.vstpreset',imported),('preset-before-session.vstpreset',imported)]:
                (save/n).write_bytes(b)
            (restore/'preset-restored.vstpreset').write_bytes(imported)
            case={'case_id':p.CASE,'invocation_id':'fresh'}
            report={'case_id':p.CASE,'invocation_id':'fresh','phase':'save','host':'element','status':'PASS','completion_state':'COMPLETE','preset_import':{'attempted':True,'api_success':True,'pre_callback_count':0,'post_callback_count':0}}
            with patch.dict(p.PIN,{'sha256':p.digest(target),'component_sha256':p.digest(p.component(target))}):
                self.assertEqual(p.verify_phase(case,'save',save,src,report)['status'],'PASS')
                for n in ('preset-imported.vstpreset','preset-before-session.vstpreset'):
                    (save/n).write_bytes(default)
                    with self.assertRaises(ValueError):p.verify_phase(case,'save',save,src,report)
                    (save/n).write_bytes(imported)
                report['preset_import']['api_success']=False
                with self.assertRaises(ValueError):p.verify_phase(case,'save',save,src,report)
                report.update(phase='restore',preset_import={'attempted':False,'pre_callback_count':0,'post_callback_count':0})
                self.assertEqual(p.verify_phase(case,'restore',restore,src,report)['status'],'PASS')
                report['invocation_id']='stale'
                with self.assertRaises(ValueError):p.verify_phase(case,'restore',restore,src,report)
                report['invocation_id']='fresh'; (restore/'preset-imported.vstpreset').write_bytes(imported)
                with self.assertRaises(ValueError):p.verify_phase(case,'restore',restore,src,report)
                src.write_bytes(default)
                with self.assertRaises(ValueError):p.source_component(src)

    def test_non_fixture_and_bad_header(self):
        self.assertFalse(p.requested({'case_id':'other'},'element'))
        with self.assertRaises(ValueError):p.requested({'case_id':'other','authored_preset_path':'anything'},'element')
        target=fixture(.75,101)
        for malformed in (target[:55],b'BAD!'+target[4:],target[:40]+b'\xff'*8+target[48:]):
            with self.assertRaises(ValueError):p.component(malformed)


if __name__=='__main__':unittest.main()
