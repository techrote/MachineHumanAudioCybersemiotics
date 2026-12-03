import unittest
from win_trace import verify_trace
from campaign import case_output_name
from native_editor_windows import CASE
WITNESS=dict(native_peer=100,native_child=300,root_x=4,root_y=5)
LOG="""[mhac-vst3-editor] setFrame.before this=000000000000AA00
[mhac-vst3-editor] setFrame.after this=000000000000AA00 result=0
[mhac-vst3-editor] attach.enter this=000000000000AA00 cached_parent=00000000000000C8
[mhac-vst3-editor] attached.before this=000000000000AA00 parent=00000000000000C8
[mhac-vst3-editor] attached.after this=000000000000AA00 result=0
[mhac-native-input] peer=100 child=300 ancestors=300,200,100 geometry=4,5,1040,745
[mhac-native-input] WINMSG button child=300 local=392,709 released=1
[mhac-native-input] WINMSG button child=300 local=477,129 released=1
[mhac-vst3-editor] removed.before this=000000000000AA00
[mhac-vst3-editor] removed.after this=000000000000AA00 result=0
[mhac-vst3-editor] clearFrame.before this=000000000000AA00
[mhac-vst3-editor] clearFrame.after this=000000000000AA00 result=0
"""
class NativeWindowsTraceTests(unittest.TestCase):
    def test_short_case_output_name(self):
        manifest = {'case_id': CASE, 'platform': 'windows-x64'}
        self.assertEqual(case_output_name(manifest, 'element'), 'r14-pp-win-ed')
        self.assertEqual(manifest['case_id'], CASE)
        self.assertEqual(case_output_name(manifest, 'bespoke'), CASE)
        self.assertEqual(case_output_name(dict(manifest, platform='linux-x86_64'), 'element'), CASE)
        self.assertEqual(case_output_name(dict(manifest, case_id='other'), 'element'), 'other')
    def test_valid(self):
        self.assertEqual(verify_trace(LOG,WITNESS),['setFrame','attached','removed','clearFrame'])
    def test_queries(self):
        q='[mhac-vst3-editor] query.before this=000000000000AA00 iid=00000000000000000000000000000000\n[mhac-vst3-editor] query.after this=000000000000AA00 iid=00000000000000000000000000000000 result=0 output_observed=1 out=000000000000BEEF\n'
        with_query=LOG.replace('[mhac-vst3-editor] setFrame.after',q+'[mhac-vst3-editor] setFrame.after')
        self.assertEqual(verify_trace(with_query,WITNESS),['setFrame','attached','removed','clearFrame'])
        with self.assertRaises(ValueError):verify_trace(with_query.replace('out=000000000000BEEF','out=0000000000000000'),WITNESS)
        self.assertEqual(verify_trace(with_query.replace('result=0 output_observed=1 out=000000000000BEEF','result=-1 output_observed=0 out=0000000000000000'),WITNESS),['setFrame','attached','removed','clearFrame'])
    def test_refusals(self):
        for old,new in [('parent=00000000000000C8\n[mhac-vst3-editor] attached.after','parent=00000000000000C9\n[mhac-vst3-editor] attached.after'),
                        ('ancestors=300,200,100','ancestors=300,100'),
                        ('local=392,709 released=1','local=392,709 released=0'),
                        ('local=477,129','local=478,129'),
                        ('removed.after this=000000000000AA00 result=0','removed.after this=000000000000AA00 result=1'),
                        ('clearFrame.after this=000000000000AA00 result=0',''),
                        ('child=300 local=392,709','child=301 local=392,709'),
                        ('attached.after this=000000000000AA00 result=0','attached.after this=000000000000AA00 result=1'),
                        ('ancestors=300,200,100','ancestors=300,200,200,100'),
                        ('geometry=4,5,1040,745','geometry=4,5,1039,745'),
                        ('setFrame.after this=000000000000AA00','setFrame.after this=000000000000AA01')]:
            self.assertIn(old,LOG)
            with self.subTest(old=old), self.assertRaises(ValueError):
                verify_trace(LOG.replace(old,new),WITNESS)
if __name__=='__main__': unittest.main()
