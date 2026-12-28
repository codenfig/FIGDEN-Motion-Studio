"""Extract pose landmarks only. Run in a separate Python 3.11 environment."""
import argparse
import json
import math
from pathlib import Path

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('video',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    import cv2
    import mediapipe as mp
    if args.output.suffix.lower()!='.json':
        raise ValueError('Output must be JSON')
    cap=cv2.VideoCapture(str(args.video))
    try:
        fps=cap.get(cv2.CAP_PROP_FPS)
        if not cap.isOpened() or not math.isfinite(fps) or fps<=0:
            raise ValueError('Cannot read video or frame rate')
        frames=[]
        with mp.solutions.pose.Pose(static_image_mode=False,model_complexity=1,enable_segmentation=False) as pose:
            i=0
            while True:
                ok,image=cap.read()
                if not ok: break
                result=pose.process(cv2.cvtColor(image,cv2.COLOR_BGR2RGB))
                landmarks=result.pose_world_landmarks
                points=[[float(p.x),float(p.y),float(p.z),float(p.visibility)] for p in landmarks.landmark] if landmarks else None
                if points and not all(math.isfinite(v) for p in points for v in p): points=None
                frames.append({'time':i/fps,'points':points})
                i+=1
        if not any(f['points'] for f in frames):
            raise ValueError('No person detected')
        with args.output.open('x',encoding='utf-8') as out:
            json.dump({'schema':1,'format':'mediapipe_pose_world','fps':fps,'frames':frames},out,allow_nan=False,separators=(',',':'))
        print(f'Extracted {len(frames)} frames; no video copied')
    finally:
        cap.release()

if __name__=='__main__':
    main()
