import copy
import unittest
from tts_source_profile import (expected_source, verify_source_receipts, verify_runtime_controls,
                                HISTORICAL_SOURCE, HISTORICAL_TREE, HISTORICAL_SECOND, FRESH_SECOND, verify_expressive_controls)


class SourceProfileTests(unittest.TestCase):
    def test_fresh_and_historical_separation(self):
        source, tree = 'a'*40, 'b'*40
        fresh = expected_source(source, tree)
        self.assertEqual(fresh['waves']['second']['tree'], FRESH_SECOND)
        historic = expected_source(HISTORICAL_SOURCE, HISTORICAL_TREE, historical_fixture=True)
        self.assertEqual(historic['waves']['second']['tree'], HISTORICAL_SECOND)
        for a,b,flag in [(source,tree,True),(HISTORICAL_SOURCE,HISTORICAL_TREE,False),
                         (HISTORICAL_SOURCE,tree,False),(source,HISTORICAL_TREE,False),
                         (source,tree[:-1],False)]:
            with self.subTest(a=a,b=b,flag=flag), self.assertRaises(ValueError):
                expected_source(a,b,historical_fixture=flag)

    def test_source_receipts(self):
        for old in (False,True):
            source,tree=(HISTORICAL_SOURCE,HISTORICAL_TREE) if old else ('a'*40,'b'*40)
            started=expected_source(source,tree,historical_fixture=old)
            done={**copy.deepcopy(started),'mode':'vst3','status':'PASS'}
            verify_source_receipts(started,done,source,tree,historical_fixture=old)
            for key,value in [('status','FAIL'),('mode','native'),('source','c'*40),('tree','d'*40)]:
                with self.subTest(old=old,key=key), self.assertRaises(ValueError):
                    verify_source_receipts(started,{**done,key:value},source,tree,historical_fixture=old)
            altered=copy.deepcopy(started)
            altered['waves']['second']['tree']=FRESH_SECOND if old else HISTORICAL_SECOND
            with self.assertRaises(ValueError):
                verify_source_receipts(altered,{**altered,'mode':'vst3','status':'PASS'},source,tree,historical_fixture=old)

    def test_reject_revision_11_second_tree(self):
        source, tree = 'a'*40, 'b'*40
        stale = expected_source(source, tree)
        stale['waves']['second']['tree'] = '8e8ef0aad8d0c0c1e89568c789c8e8dddbce0d9b'
        with self.assertRaises(ValueError):
            verify_source_receipts(stale, {**copy.deepcopy(stale), 'mode':'vst3', 'status':'PASS'}, source, tree)

    def test_reject_revision_12_second_tree(self):
        source, tree = 'a'*40, 'b'*40
        stale = expected_source(source, tree)
        stale['waves']['second']['tree'] = '03d043f314837743c05da1900cf5a2d6b5faa5cd'
        with self.assertRaises(ValueError):
            verify_source_receipts(stale, {**copy.deepcopy(stale), 'mode':'vst3', 'status':'PASS'}, source, tree)

    def test_expressive_receipts(self):
        for first in (2300,2400):
            a=f'FOUNDRY_NOTE_TUNING_PASS {first} actual cents/offset/held-note/saturation/state'
            b=f'FOUNDRY_POLY_PRESSURE_PASS {first} actual offset/ramp/identity/state'
            verify_expressive_controls([a,b,'other',a,b],first)
            for lines in ([a,b,a],[b,a,b,a],[a,b,a,b+' extra'],[a,b,a.replace(str(first),'9999'),b]):
                with self.subTest(first=first,lines=lines), self.assertRaises(ValueError):
                    verify_expressive_controls(lines,first)

    def test_runtime_receipts(self):
        for first in (2300,2400):
            a=f'FOUNDRY_RUNTIME_CONTROLS_PASS {first} actual gain/flush/seek/invalid tuning'
            b=f'WORKSHOP_M5_CONTINUITY_PASS {first} sample-offset retrigger; active restore then automation'
            verify_runtime_controls(['other',a,b,'other',a,b],first)
            for lines in ([b,a,b],[a,b,b],[a,b,a,b,a],[b,a,b,a],[a,b,a.replace(str(first),'9999'),b],[a+' extra',b,a,b]):
                with self.subTest(first=first,lines=lines), self.assertRaises(ValueError):
                    verify_runtime_controls(lines,first)


if __name__ == '__main__': unittest.main()
