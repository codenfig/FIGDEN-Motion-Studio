"""Bounded beat-conditioned control trajectories for a saved FIGDEN phase model."""
import bisect
import math
import random
import re

def smoothstep(x):
    x=max(0.,min(1.,x)); return x*x*(3.-2*x)

def parse_neural_prompt(text):
    """Explicit blend position, optional energy, and beat count. Not open-ended NLP."""
    if len(text)>4096: raise ValueError('Prompt exceeds 4096 characters')
    phrases=[]
    for raw in re.split(r'[;\n]+',text.strip()):
        if not raw.strip(): continue
        m=re.fullmatch(r'\s*(?:blend|mchanganyiko)\s+([0-9]+(?:\.[0-9]+)?|\.[0-9]+)\s+(?:(gentle|energetic|steady|taratibu|haraka)\s+)?(\d+)\s*(?:beats?|mapigo)\s*',raw,re.I)
        if not m: raise ValueError('Use blend 0.2 gentle 8 beats; blend 0.8 energetic 8 beats')
        blend=float(m[1]); count=int(m[3])
        if not 0<=blend<=1 or not 2<=count<=64: raise ValueError('Use blend 0–1 and 2–64 beats per phrase')
        word=(m[2] or 'steady').lower(); gain=.5 if word in ('gentle','taratibu') else 1. if word in ('energetic','haraka') else .8
        phrases.append((blend,gain,count))
    if len(phrases)>64 or sum(p[2] for p in phrases)>1024: raise ValueError('Limit prompt to 64 phrases / 1024 beats')
    return phrases

class Controls:
    def __init__(self,phrases,blend,variation,seed,cycle_beats):
        if not 0<=blend<=1 or not 0<=variation<=1 or cycle_beats<=0: raise ValueError('Invalid performance controls')
        self.phrases=phrases; self.blend=blend; self.variation=variation; self.seed=seed; self.cycle=cycle_beats
        self.ends=[]; total=0
        for _,_,length in phrases:
            total+=length; self.ends.append(total)
        self.total=total
        self.cache={}
    def random_at(self,i):
        if i not in self.cache: self.cache[i]=random.Random(self.seed+104729*i).uniform(-1,1)
        return self.cache[i]
    def at(self,beat):
        pos=max(0,beat)
        style=self.blend; gain=1.
        if self.phrases:
            local=pos%self.total
            i=min(len(self.phrases)-1,bisect.bisect_right(self.ends,local))
            start=self.ends[i-1] if i else 0
            style,gain,_=self.phrases[i]
            if pos>=self.total or i:
                a,b,_=self.phrases[i-1]
                w=smoothstep(local-start)
                style=a+(style-a)*w; gain=b+(gain-b)*w
        j=math.floor(pos/8); w=smoothstep(pos/8-j)
        variation=(self.random_at(j)*(1-w)+self.random_at(j+1)*w)*.35*self.variation
        style=max(0.,min(1.,style+variation))
        return beat/self.cycle,style,gain

def integrate_beats(times,bpm,phase,local_tempos=None,hop=None):
    if not times or bpm<=0: raise ValueError('Invalid tempo timeline')
    def tempo(t):
        if not local_tempos: return bpm
        p=max(0,t/hop); i=min(int(p),len(local_tempos)-1); j=min(i+1,len(local_tempos)-1)
        return local_tempos[i]+(local_tempos[j]-local_tempos[i])*(p-int(p))
    beat=-phase*bpm/60; prev=0.; prev_bpm=tempo(0)
    result=[]
    for t in times:
        if t<prev: raise ValueError('Times must be sorted')
        b=tempo(t); beat+=(t-prev)*(prev_bpm+b)/120.
        result.append(beat); prev=t; prev_bpm=b
    return result
