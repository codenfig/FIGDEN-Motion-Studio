"""External camera worker. Emits pose samples through stdout, never writes recordings."""
import argparse
import json
import math
import time

def stream(index,seconds):
    import cv2
    import mediapipe as mp
    cap=cv2.VideoCapture(index)
    try:
        if not cap.isOpened(): raise ValueError('Cannot open camera; check macOS camera permission')
        cap.set(cv2.CAP_PROP_FRAME_WIDTH,640)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT,480)
        with mp.solutions.pose.Pose(static_image_mode=False,model_complexity=1,enable_segmentation=False) as pose:
            print(json.dumps({'status':'ready'}),flush=True)
            start=time.monotonic(); last=-1.
            while time.monotonic()-start<seconds:
                ok,image=cap.read()
                if not ok: raise ValueError('Camera stopped returning images')
                now=time.monotonic()
                if last>=0 and now-last<.05: continue
                last=now
                result=pose.process(cv2.cvtColor(image,cv2.COLOR_BGR2RGB))
                landmarks=result.pose_world_landmarks
                points=[[float(p.x),float(p.y),float(p.z),float(p.visibility)] for p in landmarks.landmark] if landmarks else None
                if points and (len(points)!=33 or not all(math.isfinite(v) for p in points for v in p)): points=None
                print(json.dumps({'points':points},allow_nan=False,separators=(',',':')),flush=True)
    finally:
        cap.release()

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--camera',type=int,default=0)
    p.add_argument('--seconds',type=float,default=15.)
    a=p.parse_args()
    try:
        if not 0<=a.camera<=10 or not 1<=a.seconds<=120: raise ValueError('Invalid camera or duration')
        stream(a.camera,a.seconds)
    except Exception as exc:
        print(json.dumps({'error':str(exc)[:500]}),flush=True)
        return 1
    return 0

if __name__=='__main__': raise SystemExit(main())
