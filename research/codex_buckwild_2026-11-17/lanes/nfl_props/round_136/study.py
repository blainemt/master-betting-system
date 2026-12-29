#!/usr/bin/env python3
"""R136 injury flag interaction; no 2026 rows or quotes."""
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
inj_parts=[]
for yr in range(2021,2026):
    p=ROOT/f'research/codex_buckwild_2026-11-17/lanes/nfl_props/round_80/injuries_{yr}.csv.gz'
    hashes['injury_'+str(yr)]=hashlib.sha256(p.read_bytes()).hexdigest()
    f=pd.read_csv(p,usecols=['season','game_type','team','week','gsis_id','report_status'],dtype={'gsis_id':str},low_memory=False)
    f=f[(f.season==yr)&(f.game_type=='REG') & f.gsis_id.notna() & f.team.notna() & f.week.notna()]
    inj_parts.append(f)
inj=pd.concat(inj_parts,ignore_index=True)
injs={(int(y),int(w),str(t),str(p)):g for (y,w,t,p),g in inj.groupby(['season','week','team','gsis_id'],sort=False)}
def flag(yr,week,team,pid):
    f=injs.get((yr,week,team,str(pid)))
    if f is None:return 0,'absent'
    if len(f)!=1:return None,'duplicate'
    val=f.report_status.iloc[0]
    if pd.isna(val) or val=='':return 0,'blank'
    if val in ('Questionable','Doubtful','Out'):return 1,val
    return None,'unknown'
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
        if len(qnow)>1 or len(rnow)>1: counts['duplicate_selected_current_participant']+=1; continue
        ryard=0.0 if len(rnow)==0 else float(rnow.receiving_yards.iloc[0])
        if not np.isfinite(ryard): counts['invalid_current_receiver_yards']+=1; continue
        both=int(len(qnow)==1 and len(rnow)==1)
        q_missing=int(len(qnow)==0); r_missing=int(len(rnow)==0)
        passprod=np.mean([float(v.passing_yards) for v in q])/100
        share=sum(float(v.targets) for v in r)/sum(float(f.targets.sum()) for f in fs)
        shares=[float(r[i].targets)/float(fs[i].targets.sum()) for i in range(3)]
        attempts=[float(f.attempts.sum()) for f in fs]
        A=shares[2]-(shares[0]+shares[1])/2
        B=(attempts[2]-(attempts[0]+attempts[1])/2)/40
        rf,rc=flag(yr,cur['week'],team,rid); qf,qc=flag(yr,cur['week'],team,qid)
        if rf is None or qf is None:
            counts['invalid_injury_status_or_duplicate']+=1; continue
        counts['receiver_status_'+rc]+=1; counts['qb_status_'+qc]+=1
        rec=dict(receiver_flag=rf,qb_flag=qf,joint_flag=rf*qf,season=yr,game=cur['game'],team=team,home=cur['home'],week=cur['week'],qb_attempts=np.mean([float(v.attempts) for v in q]),passprod=passprod,rec_targets=np.mean([float(v.targets) for v in r]),rec_yards=np.mean([float(v.receiving_yards) for v in r]),share=share,rec_floor_rate=np.mean([float(v.receiving_yards)>=40 for v in r]),A=A,B=B,dispersion=float(np.std(shares,ddof=0)),both=both,q_missing=q_missing,r_missing=r_missing,hit=int(ryard>=40))
        if not all(np.isfinite(v) for k,v in rec.items() if k not in ('game','team')): counts['invalid_derived_features']+=1; continue
        records.append(rec)
df=pd.DataFrame(records); counts['eligible_total']=len(df)
features=['home','week','qb_attempts','passprod','rec_targets','rec_yards','share','rec_floor_rate','A','B']
evaluated=[]; training={}
for yr in (2023,2024,2025):
    train=df[df.season<yr]; test=df[df.season==yr].copy()
    assert len(train)>0 and len(test)>0 and train.season.max()<yr
    training[str(yr)]={'full':len(train),'max_year':int(train.season.max()),'test':len(test)}
    for name,columns in [('filtered',features+['receiver_flag','qb_flag']),('full',features+['receiver_flag','qb_flag','joint_flag'])]:
        model=make_pipeline(StandardScaler(),LogisticRegression(C=1,solver='lbfgs',max_iter=2000,tol=1e-10,random_state=136))
        test[name]=model.fit(train[columns],train.hit).predict_proba(test[columns])[:,1]
    evaluated.append(test)
ev=pd.concat(evaluated,ignore_index=True)
ev.to_csv(OUT/'scored.csv.gz',index=False,compression='gzip')
rng=np.random.default_rng(1362026)
def metrics(d):
    y=d.hit.to_numpy(); base=np.clip(d.filtered.to_numpy(),1e-12,1-1e-12); alt=np.clip(d.full.to_numpy(),1e-12,1-1e-12)
    loss=lambda p:-(y*np.log(p)+(1-y)*np.log1p(-p))
    delta=loss(base)-loss(alt); ids,inv=np.unique(d.game,return_inverse=True); sums=np.bincount(inv,weights=delta); ns=np.bincount(inv)
    ix=rng.integers(0,len(ids),size=(10000,len(ids))); boot=sums[ix].sum(axis=1)/ns[ix].sum(axis=1); point=float(delta.mean())
    def score(p): return {'log_loss':float(loss(p).mean()),'brier':float(np.mean((y-p)**2)),'mean_forecast':float(p.mean()),'actual_minus_forecast':float(np.mean(y-p))}
    return {'n':len(d),'games':len(ids),'hits':int(y.sum()),'joint_positive':int(d.joint_flag.sum()),'joint_positive_games':int(d.loc[d.joint_flag==1,'game'].nunique()),'observed':float(y.mean()),'both_present':int(d.both.sum()),'qb_missing':int(d.q_missing.sum()),'receiver_missing':int(d.r_missing.sum()),'filtered':score(base),'full':score(alt),'gain':point,'ci95':list(map(float,np.quantile(boot,[.025,.975]))),'p_two_sided':(1+int(np.sum(np.abs(boot-point)>=abs(point))))/10001}
res={str(y):metrics(ev[ev.season==y]) for y in (2023,2024,2025)};res['validation']=metrics(ev[ev.season.isin([2024,2025])])
p=res['validation']['p_two_sided'];bh=min(1,3*p);by=min(1,5.5*p)
lead=res['2023']['gain']>0 and all(res[str(y)]['n']>=200 and res[str(y)]['games']>=100 and res[str(y)]['gain']>0 for y in (2024,2025)) and all(res[str(y)]['joint_positive']>=10 for y in (2023,2024,2025)) and res['validation']['joint_positive']>=50 and res['validation']['ci95'][0]>0 and by<=.10
season_counts={str(y):{'n':len(g),'both_present':int(g.both.sum()),'qb_missing':int(g.q_missing.sum()),'receiver_missing':int(g.r_missing.sum())} for y,g in df.groupby('season')}
out={'prereg_sha256':hashlib.sha256((OUT/'PREREG.md').read_bytes()).hexdigest(),'script_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'schedule_filtered_sha256':digest.hexdigest(),'weekly_sha256':hashes,'counts':dict(counts),'season_counts':season_counts,'training':training,'results':res,'planned_endpoints':3,'predictive_tests_run':1,'economic_tests_run':0,'bh':bh,'by':by,'developmental_lead':bool(lead)}
(OUT/'results.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(json.dumps(out,indent=2,sort_keys=True))
