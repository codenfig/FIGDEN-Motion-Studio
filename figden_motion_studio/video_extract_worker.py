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
                image_points=result.pose_landmarks
                anchor=None
                if image_points:
                    p=image_points.landmark
                    if min(p[j].visibility for j in (11,12,23,24))>=.55:
                        anchor=[(p[23].x+p[24].x)/2,(p[23].y+p[24].y)/2,math.hypot((p[11].x+p[12].x-p[23].x-p[24].x)/2,(p[11].y+p[12].y-p[23].y-p[24].y)/2)]
                frames.append({'time':i/fps,'points':points,'anchor':anchor})
                i+=1
        if not any(f['points'] for f in frames):
            raise ValueError('No person detected')
        import shutil, subprocess, tempfile, wave
        from array import array
        bpm=None
        ffmpeg=shutil.which('ffmpeg')
        if ffmpeg:
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    wav=str(Path(tmp)/'audio.wav')
                    subprocess.run([ffmpeg,'-nostdin','-v','error','-i',str(args.video),'-vn','-ac','1','-ar','10000','-c:a','pcm_s16le',wav],check=True,timeout=300,capture_output=True)
                    with wave.open(wav,'rb') as w:
                        rms=[]
                        while True:
                            raw=w.readframes(200)
                            if not raw: break
                            a=array('h',raw)
                            rms.append(math.sqrt(sum(x*x for x in a)/len(a)))
                    onset=[max(0,b-a) for a,b in zip(rms,rms[1:])]
                    if len(onset)>=400 and max(onset)>1:
                        def score(k):
                            a,b=onset[:-k],onset[k:]
                            return sum(x*y for x,y in zip(a,b))/max(1e-9,math.sqrt(sum(x*x for x in a)*sum(y*y for y in b)))
                        bpm=3000/max(range(17,51),key=score)
            except (OSError,subprocess.SubprocessError,wave.Error):
                pass
        with args.output.open('x',encoding='utf-8') as out:
            json.dump({'schema':1,'format':'mediapipe_pose_world','fps':fps,'bpm':bpm,'frames':frames},out,allow_nan=False,separators=(',',':'))
        print(f'Extracted {len(frames)} frames; no video copied')
    finally:
        cap.release()

if __name__=='__main__':
    main()
