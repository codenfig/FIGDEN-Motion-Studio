"""Bounded, deterministic planning for learned phrase prompts (not an LLM)."""
import math
import random
import re

def tokens(text):
    return re.findall(r'\w+',text.casefold().replace('_',' '),re.UNICODE)

def parse_prompt(prompt):
    if not isinstance(prompt,str) or len(prompt)>4096: raise ValueError('Prompt exceeds 4096 characters')
    phrases=[]
    for part in re.split(r'[;\n]+',prompt):
        if not part.strip(): continue
        match=re.fullmatch(r'\s*(.*?)\s+(\d+)\s*(?:beats?|mapigo)\s*',part,re.I)
        if not match: raise ValueError('Use style or motion name + number of beats, separated by semicolons')
        words=tokens(match[1]); beats=int(match[2])
        if not 2<=beats<=64 or not words: raise ValueError('Each phrase needs a motion/style and 2–64 beats')
        quiet={'gentle','quiet','soft','polepole','taratibu'}
        strong={'energetic','strong','intense','haraka'}
        if quiet.intersection(words) and strong.intersection(words): raise ValueError('Conflicting energy cues')
        energy=.25 if quiet.intersection(words) else .85 if strong.intersection(words) else .5
        label=' '.join(w for w in words if w not in quiet|strong|{'auto'})
        phrases.append({'label':label,'beats':beats,'energy':energy})
    if not 1<=len(phrases)<=64 or sum(p['beats'] for p in phrases)>1024:
        raise ValueError('Use 1–64 phrases and at most 1024 beats')
    return phrases

def asset_choices(candidates,phrase,bpm,usage,last,seed):
    """Rank eligible assets. Metadata is not trusted as a motion/genre classifier."""
    query=set(tokens(phrase['label']))
    ranked=[]
    for m in candidates:
        try:
            name=m['name']; category=m['category']; asset=m['asset']
            if not query.issubset(set(tokens(name)+tokens(category))): continue
            source_bpm=float(m['bpm']); sec=float(m['seconds']); energy=float(m.get('energy',.5))
            preference=float(m.get('preference',0))
            if not all(math.isfinite(v) for v in (source_bpm,sec,energy,preference)) or not 30<=source_bpm<=300 or not .4<=sec<=120: continue
            target=phrase['beats']*60/bpm
            natural=sec*source_bpm/bpm
            cycles=max(1,min(32,round(target/natural)))
            speed=sec*cycles/target
            if not .25<=speed<=4: continue
            rng=random.Random(f'{seed}:{asset}')
            score=(.6*abs(math.log(speed))+.5*abs(math.log(source_bpm/bpm))+
                .5*abs(max(0,min(1,energy))-phrase['energy'])+.35*(asset==last)+
                .12*usage.get(asset,0)-.035*max(-10,min(10,preference))+.06*rng.random())
            ranked.append((score,asset,m,cycles))
        except (TypeError,ValueError,KeyError): continue
    return [(m,n) for _,_,m,n in sorted(ranked,key=lambda x:(x[0],x[1]))]

def smoothstep(x):
    x=max(0.,min(1.,x)); return x*x*(3-2*x)
