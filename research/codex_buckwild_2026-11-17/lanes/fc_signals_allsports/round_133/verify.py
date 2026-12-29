#!/usr/bin/env python3
"""Independent recalculation of recorded probabilities and sample prior-box features."""
from pathlib import Path
from collections import Counter
from datetime import timedelta
from fractions import Fraction
import json
import numpy as np
import pandas as pd
from scipy.special import ndtr
H=Path(__file__).resolve().parent; R=H.parents[3].parent
rows=pd.read_csv(H/'scored.csv'); expected=json.loads((H/'results.json').read_text()); checks=[]
for year in (2024,2025,2026):
    r=rows[rows.season==year]; d=expected['summaries'][str(year)]
    assert len(r)==d['games'] and r.day.nunique()==d['dates']
    for k in ('base','plus','minus'):
        p=r[k].to_numpy(); y=r.y.to_numpy(); ll=np.mean(-(y*np.log(p)+(1-y)*np.log1p(-p)));br=np.mean((y-p)**2)
        assert abs(ll-d[k]['log_loss'])<1e-12 and abs(br-d[k]['brier'])<1e-12 and abs(p.mean()-d[k]['mean_p'])<1e-12
    s=pd.read_parquet(R/f'data/cbb/schedule_{year}.parquet',columns=['season','game_id','date','status_type_completed','home_id','away_id','home_score','away_score'])
    s=s[s.status_type_completed==True].copy();s['day']=pd.to_datetime(s.date,utc=True).dt.tz_convert('America/Los_Angeles').dt.date
    good=s.home_id.notna() & s.away_id.notna() & s.home_score.notna() & s.away_score.notna() & (s.home_id!=s.away_id) & (s.home_score>=0) & (s.away_score>=0) & (s.home_score!=s.away_score)
    s=s[good].copy();ids=s.groupby('game_id').game_id.transform('size');teamday=Counter((int(t),day) for x in s.itertuples() for t,day in ((x.home_id,x.day),(x.away_id,x.day)));s=s[ids==1]
    s=s[[teamday[(int(x.home_id),x.day)]==1 and teamday[(int(x.away_id),x.day)]==1 for x in s.itertuples()]]
    box=pd.read_parquet(R/f'data/cbb/team_box_{year}.parquet',columns=['game_id','team_id','offensive_rebounds','defensive_rebounds'])
    pred=pd.read_parquet(R/'research/college_pregame_2026-11-28/cbb_v2_predictions.parquet',columns=['season','game_id','day','mean_margin','sd_margin'],filters=[('season','==',year)])
    for record in r.sort_values('gid').iloc[np.linspace(0,len(r)-1,20,dtype=int)].itertuples():
        target=s[s.game_id==record.gid];assert len(target)==1;t=target.iloc[0];rates=[]
        for team in (int(t.home_id),int(t.away_id)):
            prior=s[((s.home_id==team)|(s.away_id==team)) & (s.day<t.day)].sort_values(['day','game_id']).tail(3)
            assert len(prior)==3 and prior.day.max()<=t.day-timedelta(days=2)
            totals=[0,0,0,0]
            for pg in prior.itertuples():
                opp=int(pg.away_id) if int(pg.home_id)==team else int(pg.home_id)
                own=box[(box.team_id==team)&(box.game_id==pg.game_id)]
                other=box[(box.team_id==opp)&(box.game_id==pg.game_id)]
                assert len(own)==1 and len(other)==1
                values=[int(own.iloc[0].offensive_rebounds),int(own.iloc[0].defensive_rebounds),int(other.iloc[0].offensive_rebounds),int(other.iloc[0].defensive_rebounds)]
                assert all(0<=v<=150 for v in values)
                totals=[a+b for a,b in zip(totals,values)]
            rates.append((Fraction(totals[0],totals[0]+totals[3]),Fraction(totals[2],totals[2]+totals[1])))
        x=rates[0][0]*rates[1][1]-rates[1][0]*rates[0][1];assert (int(x>0)-int(x<0))==record.sign
        pr=pred[(pred.game_id==str(record.gid))&(pred.day==record.day)];assert len(pr)==1;pr=pr.iloc[0]
        for label,shift in [('base',0),('plus',record.sign),('minus',-record.sign)]: assert abs(float(np.clip(ndtr((pr.mean_margin+shift)/pr.sd_margin),.005,.995))-getattr(record,label))<1e-12
        assert record.y==int(t.home_score>t.away_score)
    checks.append({'season':year,'summary_recomputed':True,'sampled_full_feature_rows':20})
out={'checks':checks,'limitations':'Sample feature audit and score reconstruction on same sources, not an independent complete cohort, bootstrap, timestamp or custody audit.'};(H/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
