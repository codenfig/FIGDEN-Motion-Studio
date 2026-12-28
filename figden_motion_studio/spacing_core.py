"""Approximate horizontal hip-disc separation with symmetric bounded offsets."""
import math

def metrics(points,heights,ratio):
    minimum=math.inf; close=0
    for i,p in enumerate(points):
        for j in range(i+1,len(points)):
            d=math.hypot(p[0]-points[j][0],p[1]-points[j][1])
            minimum=min(minimum,d)
            if d+1e-6<ratio*(heights[i]+heights[j])/2: close+=1
    return minimum,close

def separate(points,heights,ratio,max_fraction,initial=None,iterations=24):
    n=len(points)
    if not 2<=n<=12 or len(heights)!=n or any(not math.isfinite(h) or h<=0 for h in heights):
        raise ValueError('Invalid performers')
    if not .1<=ratio<=2 or not .01<=max_fraction<=2: raise ValueError('Invalid spacing settings')
    if any(len(p)!=2 or not all(math.isfinite(v) for v in p) for p in points): raise ValueError('Invalid positions')
    offsets=[[0.,0.] for _ in points] if initial is None else [list(p) for p in initial]
    caps=[max_fraction*h for h in heights]
    def clamp(i):
        length=math.hypot(*offsets[i])
        if length>caps[i]:
            offsets[i]=[v*caps[i]/length for v in offsets[i]]
    for i in range(n): clamp(i)
    for _ in range(iterations):
        moved=False
        # Sequential symmetric projection; deterministic fallback for coincident centers.
        for i in range(n):
            for j in range(i+1,n):
                x=points[i][0]+offsets[i][0]-points[j][0]-offsets[j][0]
                y=points[i][1]+offsets[i][1]-points[j][1]-offsets[j][1]
                d=math.hypot(x,y); target=(ratio+.00001)*(heights[i]+heights[j])/2
                if d+1e-5>=target: continue
                if d<1e-8:
                    angle=(i*2.399963+j*.571)%(2*math.pi); x,y=math.cos(angle),math.sin(angle)
                else: x/=d; y/=d
                delta=(target-d)*.5
                offsets[i][0]+=x*delta; offsets[i][1]+=y*delta
                offsets[j][0]-=x*delta; offsets[j][1]-=y*delta
                clamp(i); clamp(j); moved=True
        if not moved: break
    # Recenter as far as individual limits allow without creating excessive translation.
    center=[sum(v[k] for v in offsets)/n for k in range(2)]
    centered=[[v[k]-center[k] for k in range(2)] for v in offsets]
    if all(math.hypot(*v)<=cap+1e-8 for v,cap in zip(centered,caps)): offsets=centered
    return offsets

def smooth_offsets(series,heights,ratio,max_fraction,points):
    """Light temporal smoothing then limited reprojection; not physics or path planning."""
    if len(series)!=len(points): raise ValueError('Mismatched sample count')
    corrected=[]
    for i,v in enumerate(series):
        before=series[max(0,i-1)]; after=series[min(len(series)-1,i+1)]
        seed=[[(before[j][k]+2*v[j][k]+after[j][k])/4 for k in range(2)] for j in range(len(v))]
        corrected.append(separate(points[i],heights,ratio,max_fraction,seed,iterations=12))
    return corrected
