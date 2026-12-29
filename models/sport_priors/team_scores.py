"""Independent joint team-score research model, including exact team totals.

No archive betting model, odds, future outcomes, I/O or serving mutations.
Shared home/away residual pairs retain observed score dependence. Integer-score
masses make Over/Under/push consistent; fixed-line tests are not market edges.
"""
from collections import defaultdict
from datetime import date
from itertools import groupby
import math

import numpy as np

DEFAULT={'nba':110.,'nhl':3.,'nfl':23.,'cfb':28.}


def panel(games,sport):
    history=defaultdict(list);out=[]
    for day,batch in groupby(sorted(games,key=lambda r:(r['date'],str(r['gid']))),key=lambda r:r['date']):
        batch=list(batch)
        for g in batch:
            x=[];asofs=[]
            for side in ['home','away']:
                h=history[g[side]];last=[r for r in h if r['season']==g['season']-1][-30:]
                current=[r for r in h if r['season']==g['season']][-20:]
                for field in ['scored','allowed']:
                    prior=(sum(r[field] for r in last)+8*DEFAULT[sport])/(len(last)+8)
                    x.append((sum(r[field] for r in current)+8*prior)/(len(current)+8))
                rest=min(14,(date.fromisoformat(day)-date.fromisoformat(h[-1]['date'])).days) if h else 7
                x.extend([float(rest),float(len(current))])
                if h:asofs.append(h[-1]['date'])
            out.append(dict(g,x=x,features_asof=max(asofs,default='1900-01-01')))
        for g in batch:
            if g.get('home_score') is None or g.get('away_score') is None:continue
            for side,other in [('home','away'),('away','home')]:
                history[g[side]].append(dict(date=day,season=g['season'],scored=g[side+'_score'],allowed=g[other+'_score']))
    return out


def fit(rows,sport):
    if len(rows)<100:raise ValueError('Need at least 100 earlier games')
    x=np.asarray([r['x'] for r in rows]);y=np.asarray([[r['home_score'],r['away_score']] for r in rows])
    center=x.mean(0);scale=np.maximum(x.std(0),1.)
    z=np.column_stack([np.ones(len(x)),(x-center)/scale])
    penalty=np.eye(z.shape[1])*100;penalty[0,0]=0
    coef=np.linalg.solve(z.T@z+penalty,z.T@y)
    residual=y-z@coef
    return dict(sport=sport,center=center.tolist(),scale=scale.tolist(),coef=coef.tolist(),residual_pairs=residual.tolist(),
       training_cutoff=max(r['date'] for r in rows),n_train=len(rows),status='research_only',version='joint-team-scores-recovery-v1')


def means(row,artifact):
    if row['date']<=artifact['training_cutoff']:
        raise ValueError('Training must end strictly before forecast date')
    x=(np.array(row['x'])-artifact['center'])/artifact['scale']
    return (np.r_[1.,x]@np.array(artifact['coef'])).tolist()


def score_samples(mu,artifact):
    samples=np.maximum(0,np.rint(np.array(artifact['residual_pairs'])+np.array(mu))).astype(int)
    if artifact['sport'] in ('nba','nhl'):
        # Full-game final scores cannot tie; condition the discrete residual
        # sample on that rule, rather than treating NHL ties as a moneyline push.
        samples=samples[samples[:,0]!=samples[:,1]]
    if not len(samples):raise ValueError('Empty score distribution')
    return samples


def masses(samples,market,line=0.,*,team=None,selection='over'):
    if not math.isfinite(float(line)):raise ValueError('Finite line required')
    if market in ('ML','SPREAD'):
        if selection not in ('home','away'):raise ValueError('Choose home or away')
        v=samples[:,0]-samples[:,1]
        if selection=='away':v=-v
        v=v+(line if market=='SPREAD' else 0.)
    elif market=='TOTAL':v=samples.sum(1)-line
    elif market=='TEAM_TOTAL':
        if team not in ('home','away'):raise ValueError('Choose home or away team')
        v=samples[:,int(team=='away')]-line
    else:raise ValueError('Unsupported market')
    # Jeffreys regularization across observed win/loss/push categories. A
    # half-point line has zero push mass by the integer-score construction.
    win=float((v>0).sum());lose=float((v<0).sum());push=float((v==0).sum())
    categories=3 if push else 2;den=len(v)+.5*categories
    over=(win+.5)/den;under=(lose+.5)/den;p0=(push+.5)/den if push else 0.
    if market in ('TOTAL','TEAM_TOTAL') and selection=='under':over,under=under,over
    elif market in ('TOTAL','TEAM_TOTAL') and selection!='over':raise ValueError('Choose over or under')
    return dict(win=over,loss=under,push=p0)


def probability(row,artifact,market,selection,line=0.,team=None):
    return masses(score_samples(means(row,artifact),artifact),market,line,team=team,selection=selection)


def calibrated_masses(raw,coef):
    """Monotone survival map on both boundaries preserves integer push mass."""
    from .core import transform
    win=float(transform(raw['win'],coef))
    atleast=float(transform(1-raw['loss'],coef))
    return dict(win=win,loss=1-atleast,push=max(0.,atleast-win))
