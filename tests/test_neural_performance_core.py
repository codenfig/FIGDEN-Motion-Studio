import unittest
import importlib.util
from pathlib import Path

spec=importlib.util.spec_from_file_location('core',Path(__file__).resolve().parents[1]/'figden_motion_studio/neural_performance_core.py')
core=importlib.util.module_from_spec(spec); spec.loader.exec_module(core)
class NeuralControlTests(unittest.TestCase):
    def test_phrase_parser_and_transitions(self):
        p=core.parse_neural_prompt('blend .2 gentle 8 beats; mchanganyiko 0.8 haraka 8 mapigo')
        self.assertEqual(p,[(.2,.5,8),(.8,1.,8)])
        c=core.Controls(p,.5,0,42,4)
        self.assertAlmostEqual(c.at(7.999)[1],c.at(8)[1],places=5)
        self.assertAlmostEqual(c.at(9)[1],.8)
        self.assertAlmostEqual(c.at(16)[1],.8)
        self.assertAlmostEqual(c.at(17)[1],.2)
        with self.assertRaises(ValueError): core.parse_neural_prompt('invent a style')
        with self.assertRaises(ValueError): core.parse_neural_prompt('blend 1.1 8 beats')
    def test_seeded_continuous(self):
        a=core.Controls([],.5,.8,12,4); b=core.Controls([],.5,.8,12,4)
        c=core.Controls([],.5,.8,13,4)
        samples=[a.at(i/20) for i in range(200)]
        self.assertEqual(samples,[b.at(i/20) for i in range(200)])
        self.assertNotEqual(samples,[c.at(i/20) for i in range(200)])
        self.assertLess(abs(a.at(7.99999)[1]-a.at(8)[1]),1e-5)
        self.assertTrue(all(0<=v[1]<=1 for v in samples))
    def test_integrated_beats(self):
        b=core.integrate_beats([0,1,2],120,.25)
        self.assertEqual(b,[-.5,1.5,3.5])
        self.assertEqual(core.integrate_beats([0,1,2],120,0,[120,180],2),[0,2.25,5.])
if __name__=='__main__': unittest.main()
