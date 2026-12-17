import unittest
import importlib.util
from pathlib import Path
import math

def module(name):
    spec=importlib.util.spec_from_file_location(name,Path(__file__).resolve().parents[1]/'figden_motion_studio'/(name+'.py'))
    m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

remix=module('remix_core'); spacing=module('spacing_core'); rhythm=module('rhythm_core')
class ChoreographyCoreTests(unittest.TestCase):
    def test_prompt_and_preference(self):
        phrases=remix.parse_prompt('gentle hip hop 8 beats; haraka afrobeats 16 mapigo')
        self.assertEqual(phrases,[{'label':'hip hop','beats':8,'energy':.25},{'label':'afrobeats','beats':16,'energy':.85}])
        assets=[dict(asset=str(i),name='Move',category='HIP_HOP',bpm=120,seconds=4,energy=.25,preference=p) for i,p in enumerate([0,10])]
        self.assertEqual(remix.asset_choices(assets,phrases[0],120,{},None,42)[0][0]['asset'],'1')
        self.assertEqual(remix.asset_choices(assets,phrases[1],120,{},None,42),[])
        with self.assertRaises(ValueError): remix.parse_prompt('random arbitrary motion')
        with self.assertRaises(ValueError): remix.parse_prompt('gentle energetic auto 4 beats')
    def test_spacing_bounds(self):
        pts=[(0.,0.),(0.,0.),(.01,0.)]; h=[1.8]*3
        offsets=spacing.separate(pts,h,.4,.7)
        self.assertTrue(all(math.hypot(*x)<=.7*1.8+1e-7 for x in offsets))
        self.assertAlmostEqual(sum(x[0] for x in offsets),0,places=6)
        self.assertAlmostEqual(sum(x[1] for x in offsets),0,places=6)
        out=[(p[0]+c[0],p[1]+c[1]) for p,c in zip(pts,offsets)]
        self.assertLess(spacing.metrics(out,h,.4)[1],spacing.metrics(pts,h,.4)[1])
        limited=spacing.separate(pts,h,.4,.05)
        self.assertTrue(all(math.hypot(*c)<=.09+1e-7 for c in limited))
    def test_rhythm(self):
        t=[i*.02 for i in range(600)]
        levels=[.3+.2*math.cos(2*math.pi*x/.5) for x in t]
        speed=[1+math.cos(2*math.pi*x/.5) for x in t]
        at=rhythm.alignment(t,speed,120,0)
        shifted=rhythm.alignment(t,speed,120,.25)
        self.assertGreater(at['within'],.95)
        self.assertLess(shifted['within'],.05)
        self.assertIsNone(rhythm.energy_response([.1]*60,[1]*60))
        r=rhythm.energy_response([.05]*30+[.5]*30,[1]*30+[3]*30)
        self.assertAlmostEqual(r['ratio'],3.)
        self.assertTrue(0<=rhythm.beat_phase(levels,.02,120)<.5)
if __name__=='__main__': unittest.main()
