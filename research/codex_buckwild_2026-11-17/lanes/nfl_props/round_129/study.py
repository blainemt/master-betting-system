#!/usr/bin/env python3
"""R129 short-rest and participant-row selection; no 2026 rows or quotes."""
import csv, hashlib, json
from collections import Counter
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression

ROOT=Path('/workspace/master-betting'); OUT=Path(__file__).resolve().parent
counts=Counter(); schedule=[]; digest=hashlib.sha256()
with (ROOT/'research/historical_trends/raw/nflverse_games.csv').open(newline='') as f:
    header=next(csv.reader([next(f)])); assert header[:2]==['game_id','season']
    for line in f:
        if line.split(',',2)[1:2] not in [[str(y)] for y in range(2021,2026)]: continue
        digest.update(line.encode()); z=dict(zip(header,next(csv.reader([line]))))
        if z['game_type']!='REG': continue
        try:
            yr=int(z['season']); week=int(z['week']); date=pd.Timestamp(z['gameday']); gid=z['game_id']; home=z['home_team']; away=z['away_team']
            assert 1<=week<=18 and gid and home and away and home!=away and not pd.isna(date)
        except (ValueError,AssertionError,KeyError): counts['invalid_schedule']+=1; continue
        for h,t in ((1,home),(0,away)): schedule.append(dict(season=yr,week=week,date=date,game=gid,team=t,home=h))
s=pd.DataFrame(schedule); dup=s.duplicated(['season','team','game'],keep=False); counts['duplicate_schedule_sides']=int(dup.sum()); s=s[~dup]
cols=['season','season_type','week','game_id','team','player_id','position','attempts','passing_yards','targets','receiving_yards']; frames=[]; hashes={}
for yr in range(2021,2026):
    path=ROOT/f'data/raw/nfl_week_{yr}.csv'; hashes[str(yr)]=hashlib.sha256(path.read_bytes()).hexdigest()
    x=pd.read_csv(path,usecols=cols,low_memory=False); assert set(x.season.dropna().unique())<={yr}
    x=x[(x.season==yr)&(x.season_type=='REG')&x.team.notna()&x.game_id.notna()].copy()
    for col in ['attempts','passing_yards','targets','receiving_yards']: x[col]=pd.to_numeric(x[col],errors='coerce')
    frames.append(x)
a=pd.concat(frames,ignore_index=True); groups={(int(y),str(g),str(t)):d for (y,g,t),d in a.groupby(['season','game_id','team'],sort=False)}
records=[]
for (yr,team),g in s.groupby(['season','team'],sort=True):
    games=g.sort_values(['date','week','game']).to_dict('records'); weeks=Counter(x['week'] for x in games)
    for i,cur in enumerate(games):
        if i<3: continue
        counts['scheduled_after_warmup']+=1; prev=games[i-3:i]
        if weeks[cur['week']]!=1 or len({q['date'] for q in prev})!=3 or any(weeks[q['week']]!=1 or q['week']>=cur['week'] or q['date']>=cur['date'] for q in prev): counts['ambiguous_chronology']+=1; continue
        fs=[groups.get((yr,q['game'],team)) for q in prev]; now=groups.get((yr,cur['game'],team))
        if any(f is None for f in fs) or now is None: counts['missing_frame']+=1; continue
        if any(not (f.week==q['week']).all() for f,q in zip(fs,prev)) or not (now.week==cur['week']).all(): counts['week_mismatch']+=1; continue
        if any(f.player_id.isna().any() or f.player_id.duplicated().any() or f.position.isna().any() or f.attempts.isna().any() or f.targets.isna().any() or not np.isfinite(f.attempts).all() or not np.isfinite(f.targets).all() or (f.attempts<0).any() or (f.targets<0).any() for f in fs): counts['invalid_prior_identity_or_volume']+=1; continue
        if any(f.attempts.sum()<=0 or f.targets.sum()<=0 for f in fs): counts['zero_team_attempts_or_targets']+=1; continue
        maps=[f.set_index('player_id',drop=False) for f in fs]; common=set(maps[0].index)&set(maps[1].index)&set(maps[2].index)
        qbs=[]; receivers=[]
        for pid in common:
            rows=[m.loc[pid] for m in maps]
            if all(r.position=='QB' for r in rows) and all(np.isfinite(r.passing_yards) for r in rows):
                v=sum(float(r.attempts) for r in rows)
                if v>0: qbs.append((str(pid),v))
            if all(r.position in ('WR','TE') for r in rows) and all(np.isfinite(r.receiving_yards) for r in rows):
                v=sum(float(r.targets) for r in rows)
                if v>0: receivers.append((str(pid),v))
        if not qbs or not receivers: counts['missing_eligible_qb_or_receiver']+=1; continue
        qid=sorted(qbs,key=lambda x:(-x[1],x[0]))[0][0]; rid=sorted(receivers,key=lambda x:(-x[1],x[0]))[0][0]
        q=[m.loc[qid] for m in maps]; r=[m.loc[rid] for m in maps]; qnow=now[now.player_id==qid]; rnow=now[now.player_id==rid]
        rest=(cur['date']-prev[-1]['date']).days
        assert rest>0
        qn=len(qnow); rn=len(rnow)
        qyard=pd.to_numeric(qnow.passing_yards,errors='coerce').iloc[0] if qn==1 else np.nan
        ryard=pd.to_numeric(rnow.receiving_yards,errors='coerce').iloc[0] if rn==1 else np.nan
        records.append(dict(season=yr,game=cur['game'],team=team,rest=rest,short=int(rest<7),qn=qn,rn=rn,missing=int(qn!=1 or rn!=1),invalid_yards=int(qn==1 and rn==1 and (not np.isfinite(qyard) or not np.isfinite(ryard)))))

df=pd.DataFrame(records); counts['eligible_before_current_check']=len(df)
counts['missing_or_duplicate_current_participant']=int(df.missing.sum())
counts['invalid_current_yards']=int(df.invalid_yards.sum())
counts['r128_retainable']=int((1-df.missing-df.invalid_yards).sum())
df.to_csv(OUT/'cohort.csv',index=False)
rng=np.random.default_rng(1292026)
def metrics(d):
    groups=[]
    for v in [1,0]:
        x=d[d.short==v]
        groups.append({'n':int(len(x)),'games':int(x.game.nunique()),'missing':int(x.missing.sum()),'rate':float(x.missing.mean()) if len(x) else None,'qb_missing_or_duplicate':int((x.qn!=1).sum()),'rec_missing_or_duplicate':int((x.rn!=1).sum()),'qb_zero':int((x.qn==0).sum()),'qb_multiple':int((x.qn>1).sum()),'rec_zero':int((x.rn==0).sum()),'rec_multiple':int((x.rn>1).sum()),'invalid_yards':int(x.invalid_yards.sum())})
    if not all(g['n'] for g in groups): return {'short':groups[0],'normal':groups[1],'difference':None,'ci95':None,'p_two_sided':None,'invalid_bootstrap':10000}
    point=groups[0]['rate']-groups[1]['rate']
    ids,ix=np.unique(d.game,return_inverse=True)
    short=d.short.to_numpy(); miss=d.missing.to_numpy()
    nshort=np.bincount(ix,weights=short,minlength=len(ids)); nnormal=np.bincount(ix,weights=1-short,minlength=len(ids))
    mshort=np.bincount(ix,weights=short*miss,minlength=len(ids)); mnormal=np.bincount(ix,weights=(1-short)*miss,minlength=len(ids))
    samples=rng.integers(0,len(ids),size=(10000,len(ids))); a=nshort[samples].sum(axis=1); b=nnormal[samples].sum(axis=1); valid=(a>0)&(b>0)
    vals=mshort[samples[valid]].sum(axis=1)/a[valid]-mnormal[samples[valid]].sum(axis=1)/b[valid]
    p=(1+int((np.abs(vals-point)>=abs(point)).sum()))/(1+len(vals)) if len(vals) else None
    return {'short':groups[0],'normal':groups[1],'difference':float(point),'ci95':list(map(float,np.quantile(vals,[.025,.975]))) if len(vals) else None,'p_two_sided':p,'invalid_bootstrap':int((~valid).sum())}
r={str(y):metrics(df[df.season==y]) for y in (2023,2024,2025)};r['validation']=metrics(df[df.season.isin([2024,2025])])
v=r['validation'];p=v['p_two_sided']; bh=min(1,3*p);by=min(1,3*(1+1/2+1/3)*p)
signs=[np.sign(r[str(y)]['difference']) for y in (2023,2024,2025)]
lead=(all(g['n']>=100 and g['games']>=50 for g in (v['short'],v['normal'])) and signs[0]!=0 and len(set(signs))==1 and (v['ci95'][0]>0 or v['ci95'][1]<0) and by<=.1)
out={'prereg_sha256':hashlib.sha256((OUT/'PREREG.md').read_bytes()).hexdigest(),'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'schedule_filtered_sha256':digest.hexdigest(),'weekly_sha256':hashes,'counts':dict(counts),'results':r,'planned_endpoints':3,'historical_tests_run':1,'economic_tests_run':0,'bh':bh,'by':by,'developmental_lead':bool(lead)}
(OUT/'results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n'); print(json.dumps(out,indent=2,sort_keys=True))
