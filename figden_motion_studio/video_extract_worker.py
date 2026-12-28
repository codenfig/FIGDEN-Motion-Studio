"""Extract pose landmarks only. Run in a separate Python 3.11 environment."""
import argparse
import json
import math
import time
from pathlib import Path

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('video',help='video file, or camera index when --camera is set')
    parser.add_argument('output',type=Path)
    parser.add_argument('--camera',action='store_true',help='capture live camera pose only')
    parser.add_argument('--seconds',type=float,default=10.)
    parser.add_argument('--countdown',type=float,default=3.)
    args=parser.parse_args()
    if args.camera and (not 1<=args.seconds<=120 or not 0<=args.countdown<=10 or not 0<=int(args.video)<=10):
        raise ValueError('Camera index 0–10; capture 1–120 seconds; countdown 0–10 seconds')
    import cv2
    import mediapipe as mp
    if args.output.suffix.lower()!='.json':
        raise ValueError('Output must be JSON')
    cap=cv2.VideoCapture(int(args.video) if args.camera else str(args.video))
    try:
        fps=cap.get(cv2.CAP_PROP_FPS)
        if not cap.isOpened(): raise ValueError('Cannot open camera or video. Check macOS camera permission.')
        if not args.camera and (not math.isfinite(fps) or fps<=0): raise ValueError('Cannot read video frame rate')
        if args.camera:
            # Warm up without retaining raw camera images. The worker never creates a VideoWriter.
            cap.set(cv2.CAP_PROP_FRAME_WIDTH,640)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT,480)
            until=time.monotonic()+args.countdown
            while time.monotonic()<until:
                ok,_=cap.read()
                if not ok: raise ValueError('Camera did not return an image')
            fps=20.
        frames=[]
        with mp.solutions.pose.Pose(static_image_mode=False,model_complexity=1,enable_segmentation=False) as pose:
            i=0
            started=time.monotonic()
            last=-1.
            while True:
                if args.camera and time.monotonic()-started>=args.seconds: break
                ok,image=cap.read()
                if not ok: break
                if i>=54000: raise ValueError('Pose sample limit exceeded')
                timestamp=time.monotonic()-started if args.camera else i/fps
                if args.camera and last>=0 and timestamp-last<.05: continue
                last=timestamp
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
                if anchor and (not all(math.isfinite(v) for v in anchor) or anchor[2]<=0): anchor=None
                frames.append({'time':timestamp,'points':points,'anchor':anchor})
                i+=1
        if len(frames)<2 or not any(f['points'] for f in frames):
            raise ValueError('No usable person motion detected')
        if args.camera:
            if frames[-1]['time']<max(.25,args.seconds*.65): raise ValueError('Camera capture stopped early; try again')
            fps=(len(frames)-1)/max(.001,frames[-1]['time']-frames[0]['time'])
        import shutil, subprocess, tempfile, wave
        from array import array
        bpm=None
        ffmpeg=shutil.which('ffmpeg')
        if ffmpeg and not args.camera:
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
        print(f'Extracted {len(frames)} pose samples; no camera footage or video copied')
    finally:
        cap.release()

if __name__=='__main__':
    main()

