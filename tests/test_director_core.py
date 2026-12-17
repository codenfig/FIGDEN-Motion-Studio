import importlib.util
from pathlib import Path
import unittest
import math
spec=importlib.util.spec_from_file_location('director_core',Path(__file__).resolve().parents[1]/'figden_motion_studio/director_core.py')
d=importlib.util.module_from_spec(spec); spec.loader.exec_module(d)

class DirectorCoreTests(unittest.TestCase):
    def test_sections_and_smooth_gain(self):
        r=d.sections([.05]*40+[.6]*40+[.65]*40+[.2]*40, .1)
        self.assertEqual([x['kind'] for x in r],['QUIET','BUILD','HIGH','QUIET'])
        self.assertEqual(r[0]['start'],0)
        self.assertEqual(r[-1]['end'],16)
        self.assertAlmostEqual(d.section_gain(r,4,.5,1.2),.5)
        self.assertGreater(d.section_gain(r,4.5,.5,1.2),.5)
        self.assertAlmostEqual(d.section_gain(r,9,.5,1.2),1.2)
        self.assertEqual(d.sections([.1]*80,.1)[0]['kind'],'STEADY')
        self.assertEqual(d.sections([0]*80,.1)[0]['kind'],'QUIET')
    def test_seeded_motifs_continuous_and_repeatable(self):
        a=d.Motifs(42,.8); b=d.Motifs(42,.8); c=d.Motifs(143,.8)
        for beat in (0,2.5,7.9,8,8.1,32):
            self.assertEqual(a.at(beat),b.at(beat))
            self.assertTrue(all(math.isfinite(x) for x in a.at(beat)))
        self.assertNotEqual(a.at(2.5),c.at(2.5))
        self.assertEqual(d.Motifs(99,0).at(100),(1,1,1,1,0))
        self.assertLess(max(abs(x-y) for x,y in zip(a.at(7.999),a.at(8.001))),1e-4)
    def test_prompt_keywords_and_fusion(self):
        r=d.prompt_settings('Mix Bongo Flava and Amapiano, gentle verse and energetic chorus, cinematic, wide shots')
        self.assertEqual(r['dance_style'],'BONGO_FLAVA')
        self.assertEqual(r['dance_style_secondary'],'AMAPIANO')
        self.assertEqual(r['director_quiet_gain'],.55)
        self.assertEqual(r['director_high_gain'],1.2)
        self.assertNotIn('intensity',r)
        self.assertEqual(r['studio_style'],'CINEMATIC')
        self.assertEqual(r['director_camera_bias'],'WIDE')
        self.assertEqual(d.prompt_settings('unrecognized instructions'),{})
        self.assertEqual(d.prompt_settings('Singeli energetic')['intensity'],.95)
    def test_camera_schedule_preserves_boundaries(self):
        r=d.sections([.05]*40+[.6]*80+[.3]*40,.1)
        cuts=d.camera_schedule(r,16,3)
        times=[x[0] for x in cuts]
        self.assertEqual(times,sorted(set(times)))
        self.assertIn(4,times);self.assertIn(8,times)
        self.assertEqual(times[0],0)
        self.assertTrue(all(0<=t<16 and 0<=i<=2 for t,i in cuts))
        self.assertTrue(all(i in (0,1) for t,i in d.camera_schedule(r,16,3,'WIDE')))
if __name__=='__main__': unittest.main()
