import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "orchestration"))
import unittest
from trace_profile import PRESET_CASE, profile_for, require_profile

class ProfileTest(unittest.TestCase):
    def test_routes(self):
        self.assertEqual(profile_for('element', PRESET_CASE, 'linux-x86_64'), 'preset-cache')
        for p in ('linux-x86_64','windows-x64'):
            for case in ('', 'r14-polyphoneme-windows-x64-element-native-input-48k-256', 'other'):
                self.assertEqual(profile_for('element',case,p),'editor')
                self.assertEqual(profile_for('bespoke',case,p),'none')
        for h,p in [('element','windows-x64'),('bespoke','linux-x86_64'),('element','unknown')]:
            with self.assertRaises(ValueError): profile_for(h,PRESET_CASE,p)
    def test_receipt(self):
        for profile in ('editor','preset-cache'):
            r={'element_trace_profile':profile,'editor_trace_source':{'spec_sha256':'a'*64}}
            require_profile(r,profile,'a'*64)
            with self.assertRaises(ValueError): require_profile(r,profile,'b'*64)
            with self.assertRaises(ValueError): require_profile(r,'editor' if profile=='preset-cache' else 'preset-cache','a'*64)
            with self.assertRaises(ValueError): require_profile({},profile,'a'*64)
        require_profile({'element_trace_profile':'none'},'none')

if __name__=='__main__': unittest.main()
