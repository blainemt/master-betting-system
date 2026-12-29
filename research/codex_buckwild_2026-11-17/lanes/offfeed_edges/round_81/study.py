"""Round 81 frozen, completed-season conditional classification diagnostic."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.special import expit, logit

P=Path(__file__).resolve().parent
x=pd.read_csv(P.parent/'round_4/nhl_2021_2025_slice.csv.gz',dtype={'gid':str})
assert x.season.between(2021,2025).all()
assert not x.duplicated(['gid','team']).any()
x=x[(x.neutral_site_verified==0)&x.gid.notna()&x.team.notna()&x.arena.notna()&x.venue.notna()&x.game_date.notna()&x.sog.notna()&x.missed.notna()&(x.sog>=0)&(x.missed>=0)].copy()
valid=x.groupby('gid').side.agg(lambda s: sorted(s.tolist())==['away','home'])
x=x[x.gid.isin(valid[valid].index)&(x.side=='away')].copy()
x['attempts']=x.sog+x.missed
x=x[x.attempts>0].copy()
rng=np.random.default_rng(81001)
records=[]
for season in (2024,2025):
    train=x[x.season<season].copy(); ev=x[x.season==season].copy()
    prior=train.groupby('team').agg(sog=('sog','sum'), attempts=('attempts','sum'), games=('gid','size'))
    league=train.sog.sum()/train.attempts.sum()
    prior['base']=(prior.sog+100*league)/(prior.attempts+100)
    prior=prior[prior.games>=10]
    train=train.join(prior[['base']],on='team',how='inner')
    mode=(train.groupby(['arena','venue']).size().reset_index(name='n').sort_values(['arena','n','venue'],ascending=[True,False,True]).drop_duplicates('arena')[['arena','venue']])
    train=train.merge(mode,on=['arena','venue'],how='inner',validate='many_to_one')
    train['expected']=train.attempts*train.base
    arena=train.groupby('arena').agg(sog=('sog','sum'),attempts=('attempts','sum'),expected=('expected','sum'),games=('gid','size'))
    arena=arena[arena.games>=20].copy()
    arena['expect_fraction']=arena.expected/arena.attempts
    arena['smooth']=(arena.sog+300*arena.expect_fraction)/(arena.attempts+300)
    arena['delta']=logit(arena.smooth.clip(.005,.995))-logit(arena.expect_fraction.clip(.005,.995))
    eval_n=len(ev)
    ev=ev.join(prior[['base']],on='team',how='inner').merge(mode,on=['arena','venue'],how='inner',validate='many_to_one').join(arena[['delta']],on='arena',how='inner')
    n=len(ev)
    for sign,label in ((1,'persistence'),(-1,'reversal')):
        rec={'season':season,'direction':label,'input_games':eval_n,'included_games':n,'excluded_games':eval_n-n,'prior_games':len(train),'arenas':ev.arena.nunique()}
        if n==0:
            rec['p_two_sided']=1.0; records.append(rec);continue
        y=ev.sog.to_numpy(float); misses=ev.missed.to_numpy(float); count=y+misses
        b=ev.base.to_numpy(float).clip(.005,.995)
        p=expit(logit(b)+sign*ev.delta.to_numpy(float)).clip(.005,.995)
        ll=lambda q: -y*np.log(q)-misses*np.log1p(-q)
        diff=ll(b)-ll(p)
        N=count.sum()
        boot=[]
        for _ in range(50):
            idx=rng.integers(0,n,size=(100,n))
            boot.extend((diff[idx].sum(axis=1)/count[idx].sum(axis=1)).tolist())
        boot=np.array(boot)
        pval=min(1.,2*min(np.mean(boot<=0),np.mean(boot>=0)))
        bs=lambda q: (y*(1-q)**2+misses*q**2).sum()/N
        rec.update(attempts=int(N),observed=float(y.sum()/N),baseline_mean=float(np.dot(count,b)/N),adjusted_mean=float(np.dot(count,p)/N),baseline_ll=float(ll(b).sum()/N),adjusted_ll=float(ll(p).sum()/N),gain=float(diff.sum()/N),ci95=np.quantile(boot,[.025,.975]).tolist(),p_two_sided=float(pval),baseline_brier=float(bs(b)),adjusted_brier=float(bs(p)))
        records.append(rec)
order=sorted(range(4),key=lambda i:records[i]['p_two_sided'])
h=sum(1/k for k in range(1,5)); q=np.minimum.accumulate([records[j]['p_two_sided']*4*h/(i+1) for i,j in enumerate(order)][::-1])[::-1]
for i,j in enumerate(order):records[j]['BY_q']=float(min(1,q[i]))
complete=all('gain' in r for r in records)
passed=False
for direction in ('persistence','reversal'):
    pair=[r for r in records if r['direction']==direction]
    if len(pair)==2 and all('gain' in r and r['gain']>0 for r in pair) and pair[1]['ci95'][0]>0 and pair[1]['BY_q']<.1:passed=True
out={'family_count':4,'bootstrap_draws':5000,'verdict':'DEVELOPMENTAL_LEAD' if passed else ('NOT_GO' if complete else 'NEEDS_FORWARD_DATA'),'results':records}
(P/'results.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
