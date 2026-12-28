import importlib.util
from pathlib import Path
import unittest
import math
import tempfile
import json
import sys
from types import SimpleNamespace
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
def module(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'figden_motion_studio'/(name+'.py'))
    m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
e=module('expressive_core')

class ExpressiveTests(unittest.TestCase):
    def test_motion_prompt(self):
        valid={'WALK','WAVE','WAVE_L','WAVE_R','CELEBRATE','HEAD_NOD'}
        p=e.motion_plan('Walk for 2 seconds then wave left for 1.5 seconds; shangilia haraka 3 sekunde',valid)
        self.assertEqual([c['preset'] for c in p],['WALK','WAVE_L','CELEBRATE'])
        self.assertEqual([c['end'] for c in p],[2,3.5,6.5])
        self.assertEqual(p[-1]['weight'],1.25)
        self.assertEqual(e.motion_plan('HEAD_NOD gently',valid)[0]['weight'],.55)
        with self.assertRaises(ValueError): e.motion_plan('fly into space',valid)
        with self.assertRaises(ValueError): e.motion_plan('walk 0 seconds',valid)
    def test_lyrics_timing_and_privacy(self):
        data='[ar:Example]\n[offset:100]\n[00:01.50]nakupenda moyo\n[00:04.00][00:08.00]furaha\n[00:11.00]machozi'
        cues=e.lyric_cues(data)
        self.assertEqual([x['emotion'] for x in cues],['LOVE','JOY','JOY','SAD'])
        self.assertAlmostEqual(cues[0]['start'],1.6)
        self.assertAlmostEqual(cues[0]['end'],4.1)
        self.assertNotIn('nakupenda',json.dumps(cues))
        with self.assertRaises(ValueError): e.lyric_cues('untimed lyrics')
    def test_contact_assist_bounds(self):
        times=[i/24 for i in range(49)]
        foot1=[(.05*t,0,0) for t in times]
        foot2=[(.05*t,.2,0) for t in times]
        correction,runs=e.contact_offsets(times,[foot1,foot2],2,0,strength=1)
        self.assertEqual(runs,2)
        self.assertAlmostEqual(correction[-1][0],-.1)
        self.assertTrue(all(abs(v[2])<1e-10 for v in correction))
        correction,_=e.contact_offsets(times,[foot1],2,0,max_offset=.02,strength=1)
        self.assertLessEqual(max(math.hypot(*v[:2]) for v in correction),.04+1e-9)
        _,runs=e.contact_offsets(times,[[(x,y,1) for x,y,z in foot1]],2,0)
        self.assertEqual(runs,0)

    def test_camera_worker_mock_pose_only(self):
        worker=module('video_extract_worker')
        class Clock:
            value=0.
            def monotonic(self):
                self.value+=.06
                return self.value
        class Camera:
            released=False
            def get(self,p): return 0
            def isOpened(self): return True
            def set(self,*a): return True
            def read(self): return True,object()
            def release(self): self.released=True
        camera=Camera()
        cv2=SimpleNamespace(VideoCapture=lambda source: camera, CAP_PROP_FPS=1,CAP_PROP_FRAME_WIDTH=2,CAP_PROP_FRAME_HEIGHT=3,COLOR_BGR2RGB=4,cvtColor=lambda image,code:image)
        landmarks=SimpleNamespace(landmark=[SimpleNamespace(x=.1,y=.2+i*.01,z=.0,visibility=1.) for i in range(33)])
        class Pose:
            def __init__(self,**kwargs): pass
            def __enter__(self): return self
            def __exit__(self,*args): pass
            def process(self,image): return SimpleNamespace(pose_world_landmarks=landmarks,pose_landmarks=landmarks)
        mp=SimpleNamespace(solutions=SimpleNamespace(pose=SimpleNamespace(Pose=Pose)))
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'pose.json'
            with patch.dict(sys.modules,{'cv2':cv2,'mediapipe':mp}), patch.object(worker,'time',Clock()), patch.object(sys,'argv',['worker','0',str(path),'--camera','--seconds','1','--countdown','0']):
                worker.main()
            obj=json.loads(path.read_text())
            self.assertEqual(obj['format'],'mediapipe_pose_world')
            self.assertGreater(len(obj['frames']),1)
            self.assertEqual(len(obj['frames'][0]['points']),33)
            self.assertEqual(list(Path(tmp).iterdir()),[path])
            self.assertTrue(camera.released)
            self.assertTrue(all(b['time']>a['time'] for a,b in zip(obj['frames'],obj['frames'][1:])))
            # Live worker only emits JSON to a pipe and releases its camera.
            import io
            from contextlib import redirect_stdout
            live=module('live_pose_worker')
            camera.released=False
            out=io.StringIO()
            with patch.dict(sys.modules,{'cv2':cv2,'mediapipe':mp}),patch.object(live,'time',Clock()),redirect_stdout(out):
                live.stream(0,1)
            packets=[json.loads(line) for line in out.getvalue().splitlines()]
            self.assertEqual(packets[0],{'status':'ready'})
            self.assertGreater(len(packets),2)
            self.assertEqual(len(packets[1]['points']),33)
            self.assertTrue(camera.released)
            self.assertEqual(list(Path(tmp).iterdir()),[path])
if __name__=='__main__': unittest.main()
