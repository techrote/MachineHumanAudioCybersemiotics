import copy
import itertools
import unittest
from verify_cumulative_host import CHAINS, RATES, BLOCKS, verify

class GateTests(unittest.TestCase):
    def setUp(self):
        self.source = 'a'*40
        names = sorted({n for route in CHAINS.values() for group in route for n in group})
        names += ['Extra'+str(i) for i in range(21-len(names))]
        self.lock = {'plugins': [{'bundle': n+'.vst3', 'classes': {'Audio Module Class': f'{2*i:032X}', 'Component Controller Class': f'{2*i+1:032X}'}} for i,n in enumerate(names)]}
        self.cat = {'source': self.source, 'plugins': [{**p, 'source': self.source, 'binary_sha256': f'{i:064x}'} for i,p in enumerate(self.lock['plugins'])]}
        self.report = {'source': self.source, 'status':'pass', 'failures':[], 'modules':[], 'chains':[]}
        for p,r,b in itertools.product(self.cat['plugins'],RATES,BLOCKS):
            self.report['modules'].append(dict(bundle=p['bundle'][:-5],rate=r,block=b,binary_sha256=p['binary_sha256'],status='pass',peak=.1,matched_restore_max_error=0,default_vs_restored_max_error=0,offline_seconds=.1,partition_max_error=0))
        for name,(i,e) in CHAINS.items():
            self.report['chains'].append(dict(name=name,instruments=i,effects=e,rate=48000,frames=144000,input_peak=.1,output_peak=.1))
    def test_complete(self):
        self.assertEqual(verify(self.lock,self.cat,self.report,self.source)['modules'],126)
    def test_rejections(self):
        mutations = [
            lambda c,r:r['modules'].pop(),
            lambda c,r:r['modules'].__setitem__(1,r['modules'][0]),
            lambda c,r:r['modules'][0].update(binary_sha256='f'*64),
            lambda c,r:r['modules'][0].update(peak=float('nan')),
            lambda c,r:r['modules'][0].update(matched_restore_max_error=.001),
            lambda c,r:r['modules'][1].pop('partition_max_error'),
            lambda c,r:r['modules'][1].update(partition_max_error=.001),
            lambda c,r:r['chains'].pop(),
            lambda c,r:r['chains'][-1].update(effects=['MHACFreezeSocket']),
            lambda c,r:r['chains'][0].update(output_peak=.3),
            lambda c,r:r.update(source='b'*40),
            lambda c,r:c['plugins'][0].update(source='b'*40),
            lambda c,r:c['plugins'][0]['classes'].update({'Audio Module Class':'bad'}),
            lambda c,r:r['failures'].append('adverse'),
        ]
        for n,mutate in enumerate(mutations):
            with self.subTest(n=n):
                c,r=copy.deepcopy((self.cat,self.report)); mutate(c,r)
                with self.assertRaises(ValueError): verify(self.lock,c,r,self.source)
if __name__=='__main__': unittest.main()
