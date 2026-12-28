"""Deterministic prompt, timed lyric and foot contact helpers; no model dependency."""
import math
import re

ALIASES={
 'HEAD_TURN':('turn head','look around','geuza kichwa'),
 'HEAD_NOD':('nod','nod head','tingisha kichwa','tikisa kichwa'),
 'BREATH':('breathe','breathing','pumua'),
 'WAVE_L':('wave left','left hand wave','salimia kushoto'),
 'WAVE_R':('wave right','right hand wave','wave','salimia'),
 'WALK':('walk','walking','tembea'),
 'RUN':('run','running','kimbia'),
 'JUMP':('jump','ruka'), 'SQUAT':('squat','chuchumaa'),
 'CLAP':('clap','piga makofi'), 'BOW':('bow','inama'),
 'CELEBRATE':('celebrate','shangilia'), 'GROOVE':('groove','dance','cheza'),
 'TWO_STEP':('two step','two-step','side step'),
 'SWAY':('sway','lean'), 'RAP':('rap','rap gesture'),
 'LOOK_UP':('look up','angalia juu'), 'SHOULDER':('shoulder groove','shrug'),
 'MIC':('microphone','sing','imba'), 'BOX':('box','boxing'),
}
DURATION=re.compile(r'(?<![\w.])([0-9]+(?:\.[0-9]+)?)\s*(?:seconds?|secs?|s|sekunde)(?!\w)',re.I)
TIMESTAMP=re.compile(r'\[(\d{1,3}):(\d{2}(?:\.\d{1,3})?)\]')
EMOTIONS={
 'JOY':('happy','joy','smile','celebrate','laugh','furaha','cheka','shangilia'),
 'LOVE':('love','heart','darling','sweetheart','nakupenda','upendo','mpenzi','moyo'),
 'SAD':('sad','cry','tears','lonely','miss you','pain','huzuni','lia','machozi','maumivu'),
 'ANGRY':('angry','anger','rage','hate','hasira','chuki'),
 'ENERGY':('dance','party','jump','fire','move','cheza','ruka','sherehe','ngoma'),
 'CALM':('calm','peace','gentle','breathe','amani','tulia','polepole'),
}
EMOTION_GESTURES={'JOY':'CELEBRATE','LOVE':'MIC','SAD':'BOW','ANGRY':'RAP','ENERGY':'GROOVE','CALM':'BREATH','NEUTRAL':'HEAD_NOD'}
EMOTION_FACE={'JOY':'Smile','LOVE':'Smile','SAD':'Sadness','ANGRY':'Anger','ENERGY':'Surprise','CALM':None,'NEUTRAL':None}
EMOTION_WEIGHT={'JOY':.65,'LOVE':.45,'SAD':.35,'ANGRY':.65,'ENERGY':.75,'CALM':.25,'NEUTRAL':.22}

def has(text,term):
    return bool(re.search(r'(?<!\w)'+re.escape(term)+r'(?!\w)',text))

def motion_plan(prompt,valid,default_seconds=2.0):
    """Translate explicit English/Kiswahili motion verbs into existing presets."""
    if not math.isfinite(default_seconds) or not .25<=default_seconds<=60: raise ValueError('Default duration must be .25–60 seconds')
    clauses=[x.strip() for x in re.split(r'[,;\n]|\bthen\b|\bhalafu\b|\band\b|\bkisha\b',prompt.casefold()) if x.strip()]
    if not 1<=len(clauses)<=100: raise ValueError('Enter 1–100 motion clauses')
    plan=[]
    cursor=0.
    for clause in clauses:
        times=DURATION.findall(clause)
        if len(times)>1: raise ValueError('Use one duration per motion clause')
        seconds=float(times[0]) if times else default_seconds
        if not .25<=seconds<=60: raise ValueError('Each motion must last .25–60 seconds')
        # Prefer explicit preset IDs; otherwise longest recognized phrase.
        hits=[(len(p),p) for p in valid if has(clause,p.casefold())]
        hits.extend((len(word),p) for p,words in ALIASES.items() if p in valid for word in words if has(clause,word))
        if not hits: raise ValueError('Unrecognized motion: '+clause)
        preset=max(hits)[1]
        power=.55 if any(has(clause,x) for x in ('soft','gently','gentle','slow','polepole')) else 1.25 if any(has(clause,x) for x in ('strong','energetic','powerful','quick','haraka')) else 1.
        plan.append({'start':cursor,'end':cursor+seconds,'preset':preset,'weight':power})
        cursor+=seconds
    if cursor>1800: raise ValueError('Limit motion composition to 30 minutes')
    return plan

def emotion(text):
    text=text.casefold()
    # Whole-word lexical matching only; no context-aware sentiment model.
    hits=[(len(phrase),label) for label,words in EMOTIONS.items() for phrase in words if has(text,phrase)]
    return max(hits)[1] if hits else 'NEUTRAL'

def lyric_cues(text,tail=3.,max_span=6.):
    """Read timestamped LRC lines and optional millisecond offset; no guessed alignment."""
    if not 0<tail<=max_span<=30: raise ValueError('Invalid cue duration')
    offset=0.
    matches=re.findall(r'\[offset:([+-]?\d+)\]',text,re.I)
    if matches: offset=int(matches[-1])/1000
    rows={}
    for line in text.splitlines():
        times=list(TIMESTAMP.finditer(line))
        if not times: continue
        lyric=TIMESTAMP.sub('',line).strip()
        if not lyric: continue
        for tag in times:
            minute,second=int(tag[1]),float(tag[2])
            if second>=60: raise ValueError('Invalid timestamp: '+tag[0])
            t=minute*60+second+offset
            if t<0: raise ValueError('Offset moves a lyric before the soundtrack')
            rows.setdefault(t,[]).append(lyric)
    starts=sorted(rows)
    if not 1<=len(starts)<=1000: raise ValueError('Provide 1–1000 timestamped LRC lines, e.g. [00:12.50] your lyric')
    if starts[-1]+tail>1800: raise ValueError('Limit lyrics to 30 minutes')
    result=[]
    for i,start in enumerate(starts):
        stop=min(start+max_span,starts[i+1]) if i+1<len(starts) else start+tail
        label=emotion(' '.join(rows[start]))
        # Retain timing and emotion only; never include lyrics in the resulting action.
        result.append({'start':start,'end':stop,'emotion':label,'preset':EMOTION_GESTURES[label]})
    return result

def expression_cues(label,start,end):
    if label not in EMOTION_GESTURES or not math.isfinite(start+end) or end<=start:
        raise ValueError('Invalid emotion interval')
    return [{'start':start,'end':end,'emotion':label,'preset':EMOTION_GESTURES[label]}]

def interpolate_angles(angles,phase):
    phase=min(1.,max(0.,phase))*4
    i=min(3,int(phase)); mix=phase-i
    mix=mix*mix*(3-2*mix)
    return angles[i]*(1-mix)+angles[i+1]*mix

def contact_offsets(times,feet,height,ground,tolerance=.05,max_speed=.6,minimum=.15,max_offset=.08,strength=.8):
    """Bounded translation only; estimate low, slow foot runs then blend XY corrections."""
    n=len(times)
    if n<2 or height<=0 or any(b<=a for a,b in zip(times,times[1:])):
        raise ValueError('Invalid sampled trajectory')
    if not 0<max_offset<=.4 or not 0<=strength<=1: raise ValueError('Invalid correction settings')
    sums=[[0.,0.,0.] for _ in times]; weights=[0.]*n
    runs=0
    for positions in feet:
        if len(positions)!=n: raise ValueError('Mismatched foot samples')
        flags=[]
        for i,p in enumerate(positions):
            a=max(0,i-1); b=min(n-1,i+1); dt=times[b]-times[a]
            speed=math.hypot(positions[b][0]-positions[a][0],positions[b][1]-positions[a][1])/dt
            vertical=abs(positions[b][2]-positions[a][2])/dt
            flags.append(ground-.035*height<=p[2]<=ground+tolerance*height and speed<=max_speed*height and vertical<=.18*height)
        i=0
        while i<n:
            if not flags[i]: i+=1; continue
            j=i+1
            while j<n and flags[j]: j+=1
            if times[j-1]-times[i]>=minimum:
                runs+=1
                anchor=positions[i]
                for k in range(i,j):
                    # Fade in/out over .12 sec, except at timeline edge. No sudden root jumps.
                    fade=min(1.,(times[k]-times[i])/.12 if i else 1.,
                             (times[j-1]-times[k])/.12 if j<n else 1.)
                    fade=fade*fade*(3-2*fade)
                    dx,dy=anchor[0]-positions[k][0],anchor[1]-positions[k][1]
                    sums[k][0]+=dx*fade; sums[k][1]+=dy*fade
                    weights[k]+=fade
            i=j
    result=[]
    for (dx,dy,_),weight in zip(sums,weights):
        # Preserve a single fading contact's fade and average competing contacts.
        denom=max(1.,weight)
        dx,dy=dx/denom*strength,dy/denom*strength
        length=math.hypot(dx,dy); limit=max_offset*height
        if length>limit: dx,dy=dx*limit/length,dy*limit/length
        result.append((dx,dy,0.))
    return result,runs
