"""Interpretable rhythm/energy review metrics. Does not judge perceptual dance quality."""
import math
import statistics

def quantile(values,q):
    v=sorted(values)
    return v[round((len(v)-1)*q)]

def energy_response(levels,speeds):
    if len(levels)!=len(speeds) or len(levels)<12: return None
    low,high=quantile(levels,.25),quantile(levels,.75)
    if high-low<max(.003,.15*high): return None
    quiet=[s for e,s in zip(levels,speeds) if e<=low]
    loud=[s for e,s in zip(levels,speeds) if e>=high]
    if not quiet or not loud: return None
    q=statistics.mean(quiet); h=statistics.mean(loud)
    return {'quiet':q,'loud':h,'ratio':None if q<1e-5 else h/q,'quiet_n':len(quiet),'loud_n':len(loud)}

def beat_phase(levels,dt,bpm):
    if not levels or dt<=0 or bpm<=0: raise ValueError('Invalid rhythm inputs')
    period=60/bpm
    onset=[0.]+[max(0.,b-a) for a,b in zip(levels,levels[1:])]
    bins=max(1,round(period/dt))
    # Fold onto floating-point beat period, avoiding cumulative integer-lag drift.
    folded=[0.]*bins
    for i,v in enumerate(onset):
        k=round(((i*dt)%period)/period*bins)%bins
        folded[k]+=v
    idx=max(range(bins),key=lambda k:folded[k])
    return idx*period/bins

def alignment(times,speeds,bpm,phase):
    if len(times)!=len(speeds) or len(times)<12: return None
    if max(speeds)<1e-4: return None
    period=60/bpm
    high=quantile(speeds,.7)
    # Local peaks only, retaining a minimum separation to avoid overcounting plateaus.
    events=[]
    for i in range(1,len(times)-1):
        if speeds[i]>=high and speeds[i]>speeds[i-1] and speeds[i]>=speeds[i+1]:
            if not events or times[i]-times[events[-1]]>=period*.25: events.append(i)
            elif speeds[i]>speeds[events[-1]]: events[-1]=i
    if len(events)<4: return None
    distances=[abs(((times[i]-phase+period/2)%period)-period/2) for i in events]
    tolerance=min(.12,period*.25)
    return {'events':len(events),'median_ms':statistics.median(distances)*1000,
            'within':sum(d<=tolerance for d in distances)/len(distances),
            'tolerance_ms':tolerance*1000,'uniform_baseline':2*tolerance/period}
