import copy
import unittest
from cumulative_host_plan import plan, admit_completed
from verify_cumulative_host import CHAINS


class PlanTests(unittest.TestCase):
    def setUp(self):
        inst={n for i,_ in CHAINS.values() for n in i}
        fx={n for _,e in CHAINS.values() for n in e}
        names=sorted(inst|fx)
        names+=['Extra'+str(i) for i in range(21-len(names))]
        tts={n for label,(i,_) in CHAINS.items() if label.startswith('tts-') for n in i}
        self.lock={'plugins':[dict(bundle=n+'.vst3',classes={'a':str(i)},origin='tts' if n in tts else 'corrected17') for i,n in enumerate(names)]}
        self.cat={'plugins':[dict(p,kind='Instruments' if p['bundle'][:-5] in inst else 'Effects') for p in self.lock['plugins']]}
        self.base={'plugins':[p for p in self.cat['plugins'] if p['origin']=='corrected17']}
    def test_routes(self):
        self.assertEqual(len(plan(self.lock,self.base)),6)
        self.assertEqual(len(plan(self.lock,self.cat,True)),8)
        self.assertEqual([r[0] for r in plan(self.lock,self.cat,True)][:6],[r[0] for r in plan(self.lock,self.base)])
    def test_reject(self):
        for cat,mode in ((self.cat,False),(self.base,True)):
            with self.assertRaises(ValueError): plan(self.lock,cat,mode)
        for mutate in (lambda p:p.pop(),lambda p:p.__setitem__(0,p[1]),lambda p:p[0].update(classes={'bad':'id'}),lambda p:next(x for x in p if x['bundle']=='MHACLogos.vst3').update(kind='Effects')):
            c=copy.deepcopy(self.cat); mutate(c['plugins'])
            with self.assertRaises(ValueError): plan(self.lock,c,True)
    def test_final_gate(self):
        self.assertIsNone(admit_completed(self.lock,self.base,{}))
        with self.assertRaises((KeyError,ValueError)): admit_completed(self.lock,self.cat,{},True)

if __name__=='__main__': unittest.main()
