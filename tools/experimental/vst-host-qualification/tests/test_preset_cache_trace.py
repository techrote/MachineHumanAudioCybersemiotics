import unittest
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'orchestration'))
from preset_cache_trace import verify_trace, STAGES, EXPECTED


def fixture():
    lines = []
    for s in STAGES:
        if s == 'after-load': lines.append('MHAC_PRESET_LOAD result=1')
        lines.append(f'MHAC_PRESET_SYNC stage={s} controller=1')
        for pid, value in EXPECTED.items():
            before = .8 if pid == 2300 else value
            ctrl = before if s == 'before' else value
            cache = value if s == 'after-reset' else before
            lines.append(f'MHAC_PRESET_PARAM stage={s} id={pid} controller={ctrl} cache={cache}')
    return '\n'.join(lines)


class TraceTest(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(verify_trace(fixture(), 'save')['loader_calls'], 1)
        self.assertEqual(verify_trace('ordinary unrelated log', 'restore')['loader_calls'], 0)
    def test_negative(self):
        good = fixture()
        cases = [good.replace('result=1','result=0'), good.replace('controller=1','controller=0',1),
                 good.replace('id=2300 controller=0.75 cache=0.8','id=2300 controller=0.8 cache=0.8'),
                 good.replace('id=2300 controller=0.75 cache=0.75','id=2300 controller=0.75 cache=0.8'),
                 good.replace('id=2301 controller=0.0 cache=0.0','id=2300 controller=0.0 cache=0.0',1),
                 good.replace('id=2303 controller=0.0 cache=0.0','id=2303 controller=nan cache=0.0',1),
                 good+'\nMHAC_PRESET_LOAD result=1', '\n'.join(good.splitlines()[:-1]), '']
        for i, data in enumerate(cases):
            with self.subTest(i=i), self.assertRaises(ValueError): verify_trace(data,'save')
        with self.assertRaises(ValueError): verify_trace(good,'restore')

if __name__ == '__main__': unittest.main()
