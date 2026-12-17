"""Dependency-free, deterministic choreography and directing heuristics."""
import math
import random
import re

STYLE_WORDS={
 'AFROBEATS':('afrobeats','afrobeat','afro beat'),
 'AMAPIANO':('amapiano',),
 'HIP_HOP':('hip hop','hip-hop','hiphop','rap'),
 'DANCEHALL':('dancehall','dance hall'),
 'POP':('pop',), 'SLOW_GROOVE':('slow groove','ballad'),
 'FREESTYLE':('freestyle','free style'), 'STAGE':('stage performance',),
 'BONGO_FLAVA':('bongo flava','bongo flavor','bongo'),
 'SINGELI':('singeli',), 'GWARA_GWARA':('gwara gwara','gwara-gwara'),
}

def sections(values,dt,window=4.0):
    """Infer coarse energy regions, not semantic verse/chorus labels."""
    if not values or not math.isfinite(dt) or dt<=0 or window<=0:
        raise ValueError('Invalid audio envelope')
    size=max(1,round(window/dt))
    raw=[]
    for i in range(0,len(values),size):
        chunk=values[i:i+size]
        rms=math.sqrt(sum(v*v for v in chunk)/len(chunk))
        raw.append((i*dt,min(len(values),i+size)*dt,rms))
    peak=max((r[2] for r in raw),default=0)
    levels=[r[2]/max(peak,1e-9) for r in raw]
    spread=max(levels)-min(levels)
    result=[]
    for i,(start,end,rms) in enumerate(raw):
        energy=levels[i]
        prev=levels[i-1] if i else energy
        if peak<.0001 or energy<.35:
            kind='QUIET'
        elif i and energy-prev>=.18:
            kind='BUILD'
        elif i and prev-energy>=.18:
            kind='RELEASE'
        elif spread>=.25 and energy>=.72:
            kind='HIGH'
        else:
            kind='STEADY'
        result.append({'start':start,'end':end,'energy':energy,'kind':kind})
    return result

def smoothstep(t):
    t=max(0.,min(1.,t))
    return t*t*(3.-2.*t)

def section_gain(regions,second,quiet=1.0,high=1.0,width=.7):
    """Smooth energy-conditional choreography cues across section boundaries."""
    if not regions: return 1.
    def gain(r):
        if r['kind']=='QUIET': return quiet
        if r['kind']=='HIGH': return high
        if r['kind']=='BUILD': return (1.+high)*.5
        if r['kind']=='RELEASE': return (1.+quiet)*.5
        return 1.
    # Regions are contiguous and small. Binary search by start time.
    lo,hi=0,len(regions)
    while lo+1<hi:
        mid=(lo+hi)//2
        if regions[mid]['start']<=second: lo=mid
        else: hi=mid
    current=regions[lo]
    if lo and second-current['start']<width:
        x=smoothstep((second-current['start'])/width)
        return gain(regions[lo-1])*(1-x)+gain(current)*x
    return gain(current)

class Motifs:
    """Seeded 8-beat phrase variations; interpolate instead of random frame jitter."""
    def __init__(self,seed,amount):
        self.seed=int(seed)
        self.amount=max(0.,min(1.,float(amount)))
        self.cache={}
    def parameters(self,index):
        if index not in self.cache:
            rng=random.Random(self.seed+index*104729)
            # Arm, foot, hip, pulse, directional gesture; no beat re-timing.
            self.cache[index]=(rng.uniform(.72,1.28),rng.uniform(.75,1.18),
                               rng.uniform(.75,1.25),rng.uniform(.8,1.2),rng.uniform(-1,1))
        return self.cache[index]
    def at(self,beat):
        if not self.amount: return (1.,1.,1.,1.,0.)
        pos=max(0.,beat)/8
        i=math.floor(pos); x=smoothstep(pos-i)
        a,b=self.parameters(i),self.parameters(i+1)
        return tuple(base+self.amount*((u*(1-x)+v*x)-base)
                     for base,u,v in zip((1.,1.,1.,1.,0.),a,b))

def _has(text,phrase):
    return re.search(r'(?<![\w])'+re.escape(phrase)+r'(?![\w])',text) is not None

def prompt_settings(prompt):
    """Recognize explicit keywords only. No LLM or invented understanding."""
    text=' '.join(prompt.casefold().split())
    result={}
    style_hits=[(text.find(word),style) for style,words in STYLE_WORDS.items() for word in words if _has(text,word)]
    if style_hits:
        ordered=list(dict.fromkeys(style for _,style in sorted(style_hits)))
        result['dance_style']=ordered[0]
        result['dance_style_secondary']=ordered[1] if len(ordered)>1 and any(_has(text,x) for x in ('mix','blend','fusion','fuse','combine')) else 'NONE'
    # Local clauses with a verse/chorus cue affect quiet/high regions, not the global intensity.
    for clause in re.split(r'[,;.!]|\band\b|\bthen\b',text):
        gentle=any(_has(clause,x) for x in ('slow','gentle','soft','calm','relaxed'))
        strong=any(_has(clause,x) for x in ('energetic','powerful','intense','fast','strong'))
        value=.55 if gentle else 1.2 if strong else None
        if value is None: continue
        if any(_has(clause,x) for x in ('verse','quiet','intro')):
            result['director_quiet_gain']=value
        elif any(_has(clause,x) for x in ('chorus','hook','high energy')):
            result['director_high_gain']=value
        else: result['intensity']=.45 if gentle else .95
    if any(_has(text,x) for x in ('cinematic','dramatic','movie')):
        result.update(studio_style='CINEMATIC',studio_motion='DOLLY')
    elif any(_has(text,x) for x in ('concert','neon','club')):
        result.update(studio_style='CONCERT',studio_motion='ORBIT')
    if _has(text,'orbit'): result['studio_motion']='ORBIT'
    if _has(text,'static camera'): result['studio_motion']='STATIC'
    if any(_has(text,x) for x in ('wide shot','wide shots')): result['director_camera_bias']='WIDE'
    if any(_has(text,x) for x in ('close up','close-up','closeups','close-ups')): result['director_camera_bias']='CLOSE'
    if any(_has(text,x) for x in ('varied','variation','freestyle')): result['dance_variety']=.9
    if any(_has(text,x) for x in ('synchronized','in unison')): result['director_group_mode']='UNISON'
    if any(_has(text,x) for x in ('complementary','backup dancers')): result['director_group_mode']='VARIED'
    return result

def camera_schedule(regions,duration,shot_seconds,bias='AUTO'):
    """Section-aware camera plan, seconds relative to soundtrack start."""
    if duration<=0 or shot_seconds<=0: raise ValueError('Invalid camera timing')
    times={0.}
    last=0.
    for region in regions:
        t=region['start']
        if 0<t<duration and t-last>=min(1.,shot_seconds):
            times.add(t); last=t
    # Fill long gaps; keep boundaries from the music analysis.
    bounds=sorted(times)+[duration]
    for start,end in zip(bounds,bounds[1:]):
        t=start+shot_seconds
        while t<end-min(.5,shot_seconds*.25):
            times.add(t); t+=shot_seconds
            if len(times)>1000: raise ValueError('Camera cut limit exceeded')
    result=[]
    k=0
    previous=None
    for i,t in enumerate(sorted(times)):
        while k+1<len(regions) and regions[k+1]['start']<=t: k+=1
        kind=regions[k]['kind'] if regions else 'STEADY'
        if bias=='WIDE': choices=(0,1,0)
        elif bias=='CLOSE': choices=(2,1,2)
        else: choices={'QUIET':(2,1),'HIGH':(0,1),'BUILD':(1,0),'RELEASE':(2,0),'STEADY':(0,1,2)}[kind]
        choice=choices[i%len(choices)]
        if choice==previous: choice=next((x for x in choices if x!=previous),choice)
        result.append((t,choice)); previous=choice
    if len(result)>1000: raise ValueError('Camera cut limit exceeded')
    return result
