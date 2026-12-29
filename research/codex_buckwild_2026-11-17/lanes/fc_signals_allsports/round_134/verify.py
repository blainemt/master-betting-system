#!/usr/bin/env python3
from pathlib import Path
from fractions import Fraction
import json, re, math
import pandas as pd
import numpy as np
from scipy.special import ndtr
H=Path(__file__).resolve().parent;ROOT=H.parents[4];S=ROOT/'research/college_pregame_2026-11-28'
r=pd.read_csv(H/'scored.csv');out=json.loads((H/'results.json').read_text());maxerr=0.;ncheck=0
for yr in range(2022,2026):
 sub=r[r.season==yr];sm=out['summaries'][str(yr)]
 assert len(sub)==sm['games']
 for name in ('base','plus','minus'):
  p=sub[name].to_numpy();y=sub.y.to_numpy();ll=np.mean(-y*np.log(p)-(1-y)*np.log1p(-p));br=np.mean((p-y)**2)
  maxerr=max(maxerr,abs(ll-sm[name]['log_loss']),abs(br-sm[name]['brier']))
 s=pd.read_parquet(S/f'cfb_schedule_{yr}.parquet');s=s[s.status=='STATUS_FINAL'].copy();s['day']=pd.to_datetime(s.game_date,utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
 s=s[(s.home_id!=s.away_id)&s.home_score.notna()&s.away_score.notna()&(s.home_score!=s.away_score)].copy()
 b=pd.read_parquet(S/f'cfb_team_box_{yr}.parquet');pred=pd.read_parquet(S/'cfb_v2_predictions.parquet',columns=['season','event','date','features_asof','train_max_date','mean_margin','sd_margin'],filters=[('season','==',yr)])
 for row in sub.sort_values('gid').head(15).itertuples(index=False):
  target=s[s.game_id==row.gid];assert len(target)==1;g=target.iloc[0];assert int(g.home_score>g.away_score)==row.y and g.day==row.day
  rates=[]
  for team in (row.home,row.away):
   prior=s[(s.day<row.day)&((s.home_id==team)|(s.away_id==team))].sort_values(['day','game_id']).tail(3);assert len(prior)==3 and (pd.Timestamp(row.day)-pd.Timestamp(prior.day.iloc[-1])).days>=2
   own=[];opp=[]
   for z in prior.itertuples(index=False):
    other=z.away_id if z.home_id==team else z.home_id
    vals=[]
    for t in (team,other):
     bx=b[(b.game_id==z.game_id)&(b.team_id==t)];assert len(bx)==1
     match=re.fullmatch(r'\s*(\d+)\s*[-/]\s*(\d+)\s*',str(bx.iloc[0].completionAttempts));assert match
     v,n=map(int,match.groups());assert 0<=v<=n<=150 and n>0
     yards=str(bx.iloc[0].netPassingYards);assert re.fullmatch(r'\s*\d+\s*',yards) and int(yards)<=1000;vals.append((int(yards),n))
    own.append(vals[0]);opp.append(vals[1])
   rates.append((Fraction(sum(x[0] for x in own),sum(x[1] for x in own)),Fraction(sum(x[0] for x in opp),sum(x[1] for x in opp))))
  x=rates[0][0]+rates[1][1]-rates[1][0]-rates[0][1];assert int((x>0)-(x<0))==row.sign;maxerr=max(maxerr,abs(float(x)-row.x))
  p=pred[pred.event==str(row.gid)];assert len(p)==1;q=p.iloc[0];assert q.date==row.day and q.features_asof<row.day and q.train_max_date<row.day
  for name,shift in [('base',0),('plus',row.sign),('minus',-row.sign)]:
   val=float(np.clip(ndtr((float(q.mean_margin)+shift)/float(q.sd_margin)),.005,.995));maxerr=max(maxerr,abs(val-getattr(row,name)))
  ncheck+=1
assert maxerr<1e-12
(H/'verification.json').write_text(json.dumps({'scored_rows':len(r),'source_reconstructed':ncheck,'max_absolute_error':maxerr,'scope':'All split aggregate scores; first 15 eligible IDs per season reconstructed independently; bootstrap and all exclusions not independently audited.'},indent=2)+'\n')
print('Verified',len(r),'scores;',ncheck,'source reconstructions; max error',maxerr)
