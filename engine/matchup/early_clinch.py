"""Pregame FULL-game checkpoint diagnostics. Research flags default OFF.

Checkpoint crossing is not a settled win: corrections and negative yardage can
reverse it. Under safety is provisional. This module never modifies a leg.
"""
from datetime import date
import math
import os
import numpy as np

GROUPS = {
 'floor_early': ['log_floor_ratio','early_share','floor_early'],
 'stable_exposure': ['minutes_cv','starter_rate','stat_cv','stable_early'],
 'late_safe': ['half_safe','late_bust','empirical_gap'],
}
GROUPS['combined'] = list(dict.fromkeys(sum(GROUPS.values(), [])))

def enabled():
    return os.getenv('EARLY_CLINCH_SCORE','0').strip().lower() in {'1','true','on','yes'}

def weights(rows, day):
    return np.array([2**(-(date.fromisoformat(day)-date.fromisoformat(r['date'])).days/60) for r in rows])

def exposure_summary(rows,w):
    """CV of observed minutes/TOI or explicitly tagged snap exposure only."""
    values=[]
    for r in rows:
        value=r.get('exposure',r.get('minutes'))
        try:value=float(value)
        except (ValueError,TypeError):value=float('nan')
        values.append(value)
    a=np.asarray(values);mask=np.isfinite(a)
    if not mask.any():return 0.,0.
    ww=w[mask];a=a[mask];mean=float(ww@a/ww.sum())
    cv=float(np.sqrt(ww@((a-mean)**2)/ww.sum())/mean) if mean else 0.
    return mean,cv

def crossing(path, line):
    """First and terminal crossing in elapsed regulation minutes (OT retained)."""
    indices=[i for i,(t,x) in enumerate(path) if x>line]
    if not indices:return None,None
    first=path[indices[0]][0]
    if path[-1][1]<=line:return first,None
    last_unsafe=max((i for i,(_,x) in enumerate(path) if x<=line),default=-1)
    return first,path[last_unsafe+1][0]

def describe(own, league, day, line, side, checkpoints, duration=12, include_time=True):
    """20-game league prior, own last40, 60-day decay; strict PT-day embargo.

    league rows must be same sport/stat, may span players; own is not deduplicated
    from the prior (empirical Bayes shrinkage, not independent evidence).
    """
    if side not in {'over','under'}:raise ValueError('side')
    own=[r for r in own if r['date']<day][-40:]
    league=[r for r in league if 0<(date.fromisoformat(day)-date.fromisoformat(r['date'])).days<=365]
    if len(own)<5 or not league:return None
    w=weights(own,day); lw=weights(league,day);lw=20*lw/lw.sum()
    rows=own+league;ww=np.r_[w,lw];den=ww.sum()
    actual=np.array([r['full'] for r in rows]);hit=actual>line if side=='over' else actual<line
    empirical=float(ww@hit/den)
    cp=[]
    for j in range(checkpoints):
        v=np.array([r['cp'][j] for r in rows]);cross=v>line
        cp.append(float(ww@(cross if side=='over' else v<line)/den))
    half_index=1
    half=np.array([r['cp'][half_index] for r in rows]);safe=half<line
    late=safe & (actual>=line)
    safe_den=float(ww@safe)
    late_bust=float(ww@late/safe_den) if safe_den else None
    full=np.array([r['full'] for r in own]);p10=float(np.quantile(full,.1));mean=float(w@full/w.sum())
    std=float(np.sqrt(w@((full-mean)**2)/w.sum()))
    h=np.array([r['cp'][half_index] for r in own]);share=float((w@h+1)/(w@full+2)) if np.all(full>=0) else .5
    mm,mcv=exposure_summary(own,w)
    starts=np.array([r.get('starter',0) or 0 for r in own]);starter=float(w@starts/w.sum())
    ratio=float(math.log(max(line,.01)/max(p10,1)))
    # Timing CDF uses ALL history, including never-hit mass; do not condition on wins.
    times=[]
    crossing_line=line if side=='over' else float(np.nextafter(line,-np.inf))
    for t in ([duration*i for i in range(1,5 if checkpoints==3 else 4)] if include_time else []):
        times.append(dict(minute=t,first=float(sum(z for r,z in zip(rows,ww) if crossing(r['path'],crossing_line)[0] is not None and crossing(r['path'],crossing_line)[0]<=t)/den),terminal=float(sum(z for r,z in zip(rows,ww) if crossing(r['path'],crossing_line)[1] is not None and crossing(r['path'],crossing_line)[1]<=t)/den)))
    return dict(empirical=float(np.clip(empirical,.001,.999)),checkpoint=cp,half_safe=float(ww@safe/den),late_bust=late_bust,
      log_floor_ratio=ratio,early_share=share,floor_early=ratio*share,minutes_cv=mcv,starter_rate=starter,stat_cv=std/max(abs(mean),1),stable_early=share/(1+mcv),
      history_n=len(own),effective_own_n=float(w.sum()),features_asof=max(r['date'] for r in rows),time_cdf=times,time_cdf_kind='more_crossing' if side=='over' else 'under_danger_crossing',mean=mean,std=std,
      p10=p10,exposure_available=bool(mm),exposure_kind=own[-1].get('exposure_kind','minutes_or_toi'))

def rank_score(p, diagnostic, side):
    """Research ranking only; preserves full-game p and requires known risk."""
    if side=='over':early=diagnostic['checkpoint'][1]
    else:
        if diagnostic['late_bust'] is None:return None
        early=1-diagnostic['late_bust']
    return float(p*(.75+.25*early))

class Profile:
    """Reusable as-of empirical profile for evaluating a full line ladder."""
    def __init__(self,own,league,day,checkpoints,duration):
        self.own=[r for r in own if r['date']<day][-40:]
        self.league=[r for r in league if 0<(date.fromisoformat(day)-date.fromisoformat(r['date'])).days<=365]
        self.day=day;self.checkpoints=checkpoints;self.duration=duration
        self.valid=len(self.own)>=5 and bool(self.league)
        if not self.valid:return
        w=weights(self.own,day);lw=weights(self.league,day);lw=20*lw/lw.sum()
        self.rows=self.own+self.league;self.w=np.r_[w,lw];self.den=self.w.sum()
        self.full=np.array([r['full'] for r in self.rows]);self.cp=np.array([r['cp'] for r in self.rows]);full=np.array([r['full'] for r in self.own]);h=np.array([r['cp'][1] for r in self.own])
        self.mean=float(w@full/w.sum());self.std=float(np.sqrt(w@((full-self.mean)**2)/w.sum()));self.p10=float(np.quantile(full,.1))
        share=float((w@h+1)/(w@full+2)) if np.all(full>=0) else .5
        mm,mcv=exposure_summary(self.own,w)
        self.common=dict(early_share=share,minutes_cv=mcv,starter_rate=float(w@np.array([r.get('starter',0) or 0 for r in self.own])/w.sum()),stat_cv=self.std/max(abs(self.mean),1),stable_early=share/(1+mcv),history_n=len(self.own),effective_own_n=float(w.sum()),features_asof=max(r['date'] for r in self.rows),mean=self.mean,std=self.std,p10=self.p10,exposure_available=bool(mm),exposure_kind=self.own[-1].get('exposure_kind','minutes_or_toi'))
    def predict(self,line,side,include_time=False):
        if not self.valid:return None
        if side not in ['over','under']:raise ValueError('side')
        hit=self.full>line if side=='over' else self.full<line
        cp=np.clip((self.cp>line if side=='over' else self.cp<line).T@self.w/self.den,0,1)
        safe=self.cp[:,1]<line;sd=float(self.w@safe);late=float(np.clip(self.w@(safe&(self.full>=line))/sd,0,1)) if sd else None
        ratio=float(math.log(max(line,.01)/max(self.p10,1)))
        r=dict(self.common,empirical=float(np.clip(self.w@hit/self.den,.001,.999)),checkpoint=cp.tolist(),half_safe=float(np.clip(sd/self.den,0,1)),late_bust=late,log_floor_ratio=ratio,floor_early=ratio*self.common['early_share'])
        if include_time:
            ref=describe(self.own,self.league,self.day,line,side,self.checkpoints,self.duration,True);r['time_cdf']=ref['time_cdf'];r['time_cdf_kind']=ref['time_cdf_kind']
        return r

def annotate_research(leg, profile, slate_date):
    """Optional diagnostic envelope, never a probability/selection promotion.

    OFF returns an equal copy. Explicit research enabling does not bypass injury,
    pregame, participation, price, correlation or LEG_FLOOR_GUARD checks.
    Venue N+/NOT thresholds must first be normalized by an audited adapter.
    """
    result=dict(leg)
    if not enabled():return result
    from engine.leg_floor import probability
    p=probability(leg)
    if p is None or not profile.valid or profile.day>slate_date:return result
    side=leg.get('side',leg.get('selection'))
    side={'More':'over','Less':'under','more':'over','less':'under'}.get(side,side)
    if side not in ['over','under']:return result
    try:line=float(leg['line'])
    except (KeyError,ValueError,TypeError):return result
    if not math.isfinite(line):return result
    d=profile.predict(line,side,include_time=True)
    if d is None or d['features_asof']>=min(profile.day,slate_date):return result
    result['early_clinch_research']=dict(d,status='research_unpromoted',rank_score=rank_score(p,d,side),incumbent_probability=p)
    return result

def event_minute(sport,period,clock_minutes,postseason=False,sequence=0):
    """Regulation elapsed minutes; CFB OT uses an explicitly ordered OT marker.

    Events timestamped at the START of a new period belong after the preceding
    horn. NFL playoff OT and NHL playoff OT use their actual period lengths.
    CFB OT is clockless: values>60 encode order, never literal elapsed minutes.
    """
    if period<1:raise ValueError('period')
    if sport=='cfb' and period>4:return 60+(period-4)*.001+sequence*1e-9
    if sport=='nba':
        base=(period-1)*12 if period<=4 else 48+(period-5)*5
        value=base+(12 if period<=4 else 5)-clock_minutes
    elif sport=='nhl':
        length=20 if period<=3 or postseason else 5
        base=(period-1)*20 if period<=3 else 60+(period-4)*length
        value=base+clock_minutes
    elif sport in ['nfl','cfb']:
        length=15 if period<=4 or postseason else 10
        base=(period-1)*15 if period<=4 else 60+(period-5)*length
        value=base+length-clock_minutes
    else:raise ValueError('sport')
    return max(value,base+1e-5) if period>1 else max(value,0.)

def timing_distribution(profile,line,side):
    """Minute CDF including never-crossed and OT mass; under = danger timing."""
    if not profile.valid:return None
    threshold=line if side=='over' else float(np.nextafter(line,-np.inf))
    pairs=[crossing(r['path'],threshold) for r in profile.rows]
    end=profile.duration*(4 if profile.checkpoints==3 else 3);out={}
    for index,label in [(0,'first'),(1,'terminal')]:
        values=[v[index] for v in pairs];cdf=[]
        for minute in range(int(end)+1):cdf.append(dict(minute=minute,p=float(np.clip(sum(w for t,w in zip(values,profile.w) if t is not None and t<=minute)/profile.den,0,1))))
        never=float(np.clip(sum(w for t,w in zip(values,profile.w) if t is None)/profile.den,0,1));ot=float(np.clip(sum(w for t,w in zip(values,profile.w) if t is not None and t>end)/profile.den,0,1))
        out[label]=dict(cdf=cdf,never_mass=never,overtime_mass=ot,unconditional_regulation_quantiles={str(q):next((v['minute'] for v in cdf if v['p']>=q),None) for q in [.1,.25,.5,.75,.9]})
    return dict(kind='more_crossing' if side=='over' else 'under_danger_crossing',clock='regulation elapsed minutes; CFB OT markers are order only',features_asof=profile.common['features_asof'],**out)
