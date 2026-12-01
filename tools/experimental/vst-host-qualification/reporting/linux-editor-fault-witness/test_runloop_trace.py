import copy
import json
import unittest

from runloop_trace import PREFIX, PROBES, SHA, verify_trace


class TraceTests(unittest.TestCase):
    def test_sequence(self):
        rows = [dict(schema_version=1,event='armed',sha256=SHA)]
        rows += [dict(schema_version=1,event=n,offset=o,thread=1) for o,c,n in PROBES[:4]]
        rows[1]['wrapper'] = rows[2]['wrapper'] = 123
        rows[3].update(slot=456,value=0)
        rows[4]['value'] = 0
        log = lambda values: '\n'.join(PREFIX+json.dumps(v) for v in values)
        self.assertEqual(verify_trace(log(rows)), rows)
        for idx,k,v in [(0,'sha256','bad'),(1,'wrapper',0),(2,'thread',2),
                        (3,'value',1),(4,'value',1),(3,'slot',0),(2,'offset',0),
                        (2,'schema_version',2)]:
            with self.subTest(idx=idx,key=k):
                bad = copy.deepcopy(rows)
                bad[idx][k] = v
                with self.assertRaises(ValueError):
                    verify_trace(log(bad))
        for bad in [rows[:-1], rows+[dict(event='after_init')], rows[:2]+rows[3:]]:
            with self.assertRaises(ValueError):
                verify_trace(log(bad))


if __name__ == '__main__':
    unittest.main()
