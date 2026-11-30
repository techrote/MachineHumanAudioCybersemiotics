import unittest
from score_bridge import translate

HEADER=b'frame,on,channel,pitch,velocity,id\n'
BASE=b'0,1,7,60,127,1\n257,0,7,60,0,1\n'

class ScoreBridgeTests(unittest.TestCase):
    def test_exact_order_channel_velocity_and_offset(self):
        r=translate(HEADER+BASE+b'257,1,0,60,1,2\n512,0,0,60,0,2\n')
        self.assertEqual(r['channels'],[1,8])
        self.assertEqual(r['bespoke'],'BLOCKED_CHANNEL_1_ONLY')
        self.assertEqual(r['non_block_aligned_events'],2)
        self.assertEqual(r['source_note_ids_not_transmitted_by_v1'],[1,1,2,2])
        self.assertEqual([e['velocity'] for e in r['stimuli']],[1,0,1/127,0])
        self.assertEqual([e['type'] for e in r['stimuli']],['note_on','note_off','note_on','note_off'])

    def test_single_channel_not_a_pass(self):
        r=translate(HEADER+BASE.replace(b',7,',b',0,'))
        self.assertEqual(r['bespoke'],'REPRESENTABLE_NOT_RUN')

    def test_refuse_bad_inputs(self):
        cases=[b'', HEADER, HEADER+BASE.replace(b'257',b'1536000'), HEADER+BASE.replace(b',7,',b',16,'),
               HEADER+BASE.replace(b'127',b'128'), HEADER+BASE.replace(b'0,1\n',b'1,1\n'),
               HEADER+BASE.replace(b'257,0',b'0,0'), HEADER+BASE.splitlines(keepends=True)[0],
               HEADER+BASE.replace(b'0,1,7',b'0,0,7'), HEADER+BASE.replace(b'257,0,7',b'257,0,6'),
               HEADER+BASE+b'300,1,7,60,80,1\n400,0,7,60,0,1\n',
               HEADER+b'0,1,0,60,127,1\n1,1,0,60,127,2\n',
               HEADER+BASE+b'1,1,0,60,1,2\n', HEADER+BASE+b'x', b'x'*65537]
        for i, data in enumerate(cases):
            with self.subTest(case=i),self.assertRaises((ValueError,UnicodeError)):
                translate(data)

if __name__=='__main__':
    unittest.main()
