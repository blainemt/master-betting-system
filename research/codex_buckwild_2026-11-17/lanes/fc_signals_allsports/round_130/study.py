#!/usr/bin/env python3
"""Round 130 registered CBB turnover and steal matchup replay; paper only."""
from collections import Counter,defaultdict
from datetime import timedelta
from itertools import groupby
from fractions import Fraction
from pathlib import Path
import hashlib,json,math,sqlite3
import numpy as np
import pandas as pd
from scipy.special import ndtr

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[3].parent
counts=Counter(); games=[]; boxes=defaultdict(list); hashes={}
def digest(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
for year in range(2023,2027):
    sp=ROOT/f'data/cbb/schedule_{year}.parquet'; bp=ROOT/f'data/cbb/team_box_{year}.parquet'
    hashes[str(sp.relative_to(ROOT))]=digest(sp); hashes[str(bp.relative_to(ROOT))]=digest(bp)
    s=pd.read_parquet(sp,columns=['season','game_id','date','status_type_completed','home_id','away_id','home_score','away_score','neutral_site'])
    for r in s.itertuples(index=False):
        if r.status_type_completed != True: counts['nonfinal_schedule']+=1; continue
        try:
            assert int(r.season)==year and all(pd.notna(x) for x in (r.game_id,r.home_id,r.away_id,r.home_score,r.away_score))
            gid,h,a,hs,aws=map(int,(r.game_id,r.home_id,r.away_id,r.home_score,r.away_score))
            assert h!=a and hs>=0 and aws>=0 and hs==r.home_score and aws==r.away_score and hs!=aws
            ts=pd.Timestamp(r.date); assert ts.tzinfo is not None
            day=ts.tz_convert('America/Los_Angeles').date(); assert day.year in (year-1,year)
            games.append(dict(season=year,gid=gid,home=h,away=a,day=day,y=int(hs>aws),neutral=bool(r.neutral_site) if pd.notna(r.neutral_site) else None))
        except (AssertionError,ValueError,TypeError,OverflowError): counts['invalid_schedule']+=1
    b=pd.read_parquet(bp,columns=['season','game_id','team_id','field_goals_attempted','turnovers','steals'])
    for r in b.itertuples(index=False):
        try:
            assert int(r.season)==year and pd.notna(r.game_id) and pd.notna(r.team_id)
            boxes[(year,int(r.game_id),int(r.team_id))].append((r.field_goals_attempted,r.turnovers,r.steals))
        except (AssertionError,ValueError,TypeError,OverflowError): counts['invalid_box_key']+=1
ids=Counter((g['season'],g['gid']) for g in games)
td=Counter((g['season'],g['day'],t) for g in games for t in (g['home'],g['away']))
valid=[]
for g in games:
    if ids[(g['season'],g['gid'])]!=1 or any(td[(g['season'],g['day'],t)]!=1 for t in (g['home'],g['away'])): counts['ambiguous_schedule']+=1
    else: valid.append(g)
games=sorted(valid,key=lambda g:(g['day'],g['gid']))
p=pd.read_parquet(ROOT/'research/college_pregame_2026-11-28/cbb_v2_predictions.parquet',columns=['season','game_id','day','features_asof','train_max_date','mean_margin','sd_margin'],filters=[('season','>=',2023),('season','<=',2026)])
hashes['prediction_filtered_rows']=hashlib.sha256(pd.util.hash_pandas_object(p,index=True).values.tobytes()).hexdigest()
preds=defaultdict(list)
for r in p.itertuples(index=False): preds[(int(r.season),str(r.game_id))].append(r)
def prob(mu,sd): return float(np.clip(ndtr(mu/sd),.005,.995))
def teamrate(hist,season,team):
    vals=[]
    for g in hist[-3:]:
        opponent=g['away'] if g['home']==team else g['home']
        rec=boxes[(season,g['gid'],team)]; other=boxes[(season,g['gid'],opponent)]
        if len(rec)!=1 or len(other)!=1:
            counts['missing_or_duplicate_prior_box']+=1; return None
        try:
            own_fga, own_to, own_st = rec[0]
            opp_fga, opp_to, opp_st = other[0]
            vs=(own_fga,own_to,own_st,opp_fga,opp_to,opp_st)
            assert all(pd.notna(v) and float(v).is_integer() for v in vs)
            own_fga,own_to,own_st,opp_fga,opp_to,opp_st=map(int,vs)
            assert all(0<=v<=150 for v in vs) and own_st<=opp_to and opp_st<=own_to
        except (AssertionError,TypeError,ValueError,OverflowError):
            counts['malformed_prior_box']+=1; return None
        vals.append((own_fga,own_to,own_st,opp_to))
    if sum(v[0] for v in vals)==0 or sum(v[3] for v in vals)==0:
        counts['zero_shot_denominator']+=1; return None
    return (Fraction(sum(v[1] for v in vals),sum(v[0] for v in vals)),
            Fraction(sum(v[2] for v in vals),sum(v[3] for v in vals)))

hist=defaultdict(list);rows=[]
for day,group in groupby(games,key=lambda g:g['day']):
    today=list(group)
    for g in today:
        h=hist[(g['season'],g['home'])]; a=hist[(g['season'],g['away'])]
        if len(h)<3 or len(a)<3: counts['insufficient_history']+=1;continue
        if h[-1]['day']>day-timedelta(days=2) or a[-1]['day']>day-timedelta(days=2): counts['two_day_guard']+=1;continue
        hr=teamrate(h,g['season'],g['home']); ar=teamrate(a,g['season'],g['away'])
        if hr is None or ar is None: counts['excluded_missing_box']+=1;continue
        ps=preds[(g['season'],str(g['gid']))]
        if len(ps)!=1: counts['missing_or_duplicate_prediction']+=1;continue
        pr=ps[0]
        try:
            assert pr.day==day.isoformat() and pd.notna(pr.train_max_date) and pd.notna(pr.features_asof) and pr.train_max_date<pr.day and pr.features_asof<pr.day
            mu,sd=float(pr.mean_margin),float(pr.sd_margin);assert math.isfinite(mu) and math.isfinite(sd) and sd>0
        except (AssertionError,TypeError,ValueError): counts['invalid_prediction']+=1;continue
        x=ar[0]*hr[1]-hr[0]*ar[1]
        sign=(x>0)-(x<0)
        rows.append(dict(season=g['season'],gid=g['gid'],day=day.isoformat(),y=g['y'],sign=sign,neutral=g['neutral'],shared=len({x['gid'] for x in h[-3:]+a[-3:]})<6,base=prob(mu,sd),plus=prob(mu+sign,sd),minus=prob(mu-sign,sd)))
    for g in today:
        for t in (g['home'],g['away']): hist[(g['season'],t)].append(g)
assert len(rows)+sum(counts[k] for k in ['insufficient_history','two_day_guard','excluded_missing_box','missing_or_duplicate_prediction','invalid_prediction'])==len(games)
def loss(y,p): return -math.log(p if y else 1-p)
def summary(rs):
    d={'games':len(rs),'dates':len({r['day'] for r in rs}),'signals':dict(Counter(str(r['sign']) for r in rs)),'neutral':sum(r['neutral'] is True for r in rs),'neutral_unknown':sum(r['neutral'] is None for r in rs),'shared_prior_games':sum(r['shared'] for r in rs)}
    if rs:
        d['hit']=sum(r['y'] for r in rs)/len(rs)
        for k in ('base','plus','minus'):
            d[k]={'mean_p':sum(r[k] for r in rs)/len(rs),'log_loss':sum(loss(r['y'],r[k]) for r in rs)/len(rs),'brier':sum((r['y']-r[k])**2 for r in rs)/len(rs)}
    return d
rng=np.random.default_rng(130130); tests=[]
for year in (2024,2025,2026):
    rs=[r for r in rows if r['season']==year]
    for key in ('plus','minus'):
        t={'season':year,'direction':key,'games':len(rs)}
        if len(rs)>=200 and len({r['day'] for r in rs})>=20 and sum(r['sign']!=0 for r in rs)>=30:
            vals=np.array([loss(r['y'],r['base'])-loss(r['y'],r[key]) for r in rs]); n=len(vals); effect=float(vals.mean())
            boot=np.array([vals[rng.integers(0,n,n)].mean() for _ in range(5000)])
            groups=defaultdict(list)
            for r,v in zip(rs,vals): groups[r['day']].append(v)
            ds=sorted(groups); sums=np.array([sum(groups[d]) for d in ds]); sizes=np.array([len(groups[d]) for d in ds]); k=len(ds)
            db=[]
            for _ in range(5000):
                ix=rng.integers(0,k,k); db.append(sums[ix].sum()/sizes[ix].sum())
            game_p=float((1+np.count_nonzero(np.abs(boot-effect)>=abs(effect)))/5001)
            date_p=float((1+np.count_nonzero(np.abs(np.array(db)-effect)>=abs(effect)))/5001)
            p=max(game_p,date_p) if np.any(vals) else 1.
            t.update(effect=effect,game_ci=np.quantile(boot,[.025,.975]).tolist(),date_ci=np.quantile(db,[.025,.975]).tolist(),p=p)
        tests.append(t)
def adjust(ps,factor):
    order=sorted(range(len(ps)),key=ps.__getitem__);out=[1.]*len(ps);prev=1.
    for rank in range(len(ps),0,-1):
        i=order[rank-1];prev=min(prev,ps[i]*len(ps)*factor/rank,1.);out[i]=prev
    return out
ps=[t.get('p',1.) for t in tests]+[1.,1.];bh=adjust(ps,1.);by=adjust(ps,sum(1/i for i in range(1,9)))
for i,t in enumerate(tests): t.update(bh_q=bh[i],by_q=by[i])
out=dict(prereg_commit='2a3fff72b',source_sha256=hashes,schedule_valid_games=len(games),counts=dict(counts),eligible_games=len(rows),summaries={str(y):summary([r for r in rows if r['season']==y]) for y in range(2023,2027)},planned_predictive_tests=6,estimable_predictive_tests=sum('p' in t for t in tests),planned_economic_tests=2,estimable_economic_tests=0,multiplicity_m=8,tests=tests)
(HERE/'results.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
(HERE/'scored.csv').write_text(pd.DataFrame(rows).to_csv(index=False))
print(json.dumps(out,indent=2,allow_nan=False))
