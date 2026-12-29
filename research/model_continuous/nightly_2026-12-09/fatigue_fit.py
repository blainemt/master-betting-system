#!/usr/bin/env python3
"""Training-only CBB pregame schedule residual fit, seasons 2024-26."""
import hashlib,json,subprocess
from collections import defaultdict
from pathlib import Path
import numpy as np,pandas as pd
R=Path('/workspace/master-betting'); O=Path(__file__).resolve().parent
features=['home_rest','away_rest','rest_diff','sum_last4','diff_last4','sum_last7','diff_last7','neutral','home_road_streak','away_road_streak','home_neutral_round','away_neutral_round']
def panel(seasons):
 g=pd.read_parquet(R/'data/cbb/games.parquet');g=g[g.season.isin(seasons)&(g.final==True)].copy();g['start_utc']=pd.to_datetime(g.start_utc,utc=True);g=g.sort_values(['start_utc','game_id'])
 sched=pd.concat([pd.read_parquet(R/f'data/cbb/schedule_{s}.parquet')[['game_id','venue_id']] for s in seasons]);sched=sched.drop_duplicates('game_id');g=g.merge(sched,on='game_id',how='left');g=g.sort_values(['start_utc','game_id'])
 h=defaultdict(list); rows=[]
 for r in g.itertuples():
  out={};time=r.start_utc; day=time.date();neutral=bool(r.neutral);venue=None if pd.isna(r.venue_id) else str(r.venue_id)
  for label,tid,isroad in [('home',r.home_id,False),('away',r.away_id,True)]:
   prev=[x for x in h[(r.season,str(tid))] if x['time'].date()<day]; days=[(day-x['time'].date()).days for x in prev]; last=days[-1] if days else None
   rest=min(max(last-1,0),14) if last is not None else 14
   n4=sum(0<=d<=4 for d in days);n7=sum(0<=d<=7 for d in days)
   streak=0
   for x in reversed(prev):
    if x['road']:streak+=1
    else:break
   round_=0
   if neutral and venue:
    for x in reversed(prev):
     delta=(day-x['time'].date()).days
     if delta>2 or not x['neutral'] or x['venue']!=venue:break
     round_+=1
   out[label]=(rest,n4,n7,min(streak,8),min(round_,4));
  a,b=out['home'],out['away']; row={'game_id':str(r.game_id),'season':int(r.season),'start_utc':str(time),'home_rest':a[0],'away_rest':b[0],'rest_diff':a[0]-b[0],'sum_last4':a[1]+b[1],'diff_last4':a[1]-b[1],'sum_last7':a[2]+b[2],'diff_last7':a[2]-b[2],'neutral':int(neutral),'home_road_streak':a[3],'away_road_streak':b[3],'home_neutral_round':a[4],'away_neutral_round':b[4],'total_result':r.home_score+r.away_score,'margin_result':r.home_score-r.away_score};rows.append(row)
  for tid,road in [(r.home_id,False),(r.away_id,not neutral)]:h[(r.season,str(tid))].append({'time':time,'road':road,'venue':venue,'neutral':neutral})
 return pd.DataFrame(rows)
def main():
 x=panel([2024,2025,2026]);cl=pd.read_parquet(R/'data/cbb/closing_lines.parquet');cl=cl[cl.season.isin([2024,2025,2026])].sort_values(['game_id','priority']).drop_duplicates('game_id');cl['game_id']=cl.game_id.astype(str);x=x.merge(cl[['game_id','total','home_spread']],on='game_id',how='inner');fits={}
 for name,target,line in [('total','total_result','total'),('margin','margin_result','home_spread')]:
  d=x.dropna(subset=[target,line]+features).copy();y=d[target]-d[line] if name=='total' else d[target]+d[line];X=np.column_stack([np.ones(len(d)),d[features].to_numpy(float)]);pen=np.eye(X.shape[1])*100;pen[0,0]=0;coef=np.linalg.solve(X.T@X+pen,X.T@y);fits[name]={'n':len(d),'games_by_season':{str(k):int(v) for k,v in d.season.value_counts().sort_index().items()},'intercept':float(coef[0]),'coefficients':dict(zip(features,coef[1:].tolist())),'ridge':100.0}
 paths=['data/cbb/games.parquet','data/cbb/closing_lines.parquet']+[f'data/cbb/schedule_{s}.parquet' for s in (2024,2025,2026)];out={'trained_at':subprocess.check_output(['date','-Is'],text=True).strip(),'seasons':[2024,2025,2026],'features':features,'fits':fits,'sha256':{p:hashlib.sha256((R/p).read_bytes()).hexdigest() for p in paths},'note':'Only historical rows loaded for fitting; event round is a prior neutral same-venue game within 2 calendar days proxy; no coordinates/timezone inferred.'};(O/'frozen_fatigue.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
if __name__=='__main__':main()
