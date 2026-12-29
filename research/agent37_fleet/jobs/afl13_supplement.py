#!/usr/bin/env python3
import json,re,collections
from pathlib import Path
import numpy as np,pandas as pd,pyarrow.parquet as pq
F=Path('/workspace/master-betting/research/agent37_fleet');J=F/'jobs';B=J/'afl13_stage/market'
O=F/'outputs/afl13_staging_market/000/output';D=J/'afl13_supplement';D.mkdir(exist_ok=True)
MAX='2026-12-26'
def norm(x):return re.sub('[^a-z0-9]','',str(x).lower())
TM=json.load(open(B/'team_mapping.json'))['afl4_team_map']['NFL']
AL={'LA':'LAR','JAC':'JAX','WSH':'WAS','LVR':'LV','OAK':'LV','SD':'LAC','STL':'LAR'}
def cn(x):return AL.get(str(x),str(x))
mp={}
for name,c in TM.items():
 mp[norm(name)]=cn(c);mp[norm(name.split()[-1])]=cn(c);mp[norm(c)]=cn(c)
mp.update({norm(k):v for k,v in {'Oakland Raiders':'LV','San Diego Chargers':'LAC','St. Louis Rams':'LAR','Washington Football Team':'WAS','Redskins':'WAS','Washington Redskins':'WAS','Oakland':'LV','SanDiego':'LAC','StLouis':'LAR','St. Louis':'LAR','Fortyniners':'SF','Niners':'SF'}.items()})
def code(x):return mp.get(norm(x),cn(x))
def amer(o):
 try:o=float(o)
 except:return np.nan
 if o<=-100:return -o/(-o+100)
 if o>=100:return 100/(o+100)
 return np.nan
G=pd.read_parquet(O/'nfl_games.parquet')
idx=collections.defaultdict(list)
for i,r in G.iterrows():idx[(str(r.game_date),r.home,r.away)].append(i)
S=pd.read_parquet(B/'sbr.parquet')
S=S[S.sport.astype(str).str.upper()=='NFL'].copy()
S['game_date']=pd.to_datetime(S.game_date.astype(str),format='%Y%m%d').dt.strftime('%Y-%m-%d')
S=S[S.game_date<=MAX]
matched=0;unmatched=collections.Counter()
for r in S.itertuples():
 cand=idx.get((r.game_date,code(r.home_team),code(r.away_team)),[])
 if len(cand)==1:
  i=cand[0];matched+=1
  G.loc[i,'sbr_open_total']=r.open_total_line;G.loc[i,'sbr_close_total']=r.close_total_line
  if r.price_source=='sbr_source_two_way_close_total':
   G.loc[i,'sbr_over_price']=amer(r.over_price_close);G.loc[i,'sbr_under_price']=amer(r.under_price_close)
 else:unmatched[(str(r.home_team),str(r.away_team))]+=1
assert (G.game_date<=MAX).all()
G.to_parquet(D/'nfl_games.parquet',index=False,compression='zstd')
print('sbr',len(S),'matched',matched,'unmatched examples',unmatched.most_common(8))

# Additional real sportsbook data for sports without usable Odds API history.
for sp,dss in [('NCAAF',['ncaaf_draftkings_close','ncaaf_draftkings_open']),('MLB',['mlb_sbr'])]:
 H=pd.read_parquet(B/'historical.parquet',filters=[('game_date','<=',MAX),('sport','=',sp),('dataset','in',dss),('price_type','=','real_sportsbook')])
 for c in H:
  if isinstance(H[c].dtype,pd.CategoricalDtype):H[c]=H[c].astype(str)
 print(sp,len(H),H.groupby(['dataset','market','side']).size().to_dict())
 parts=[]
 for a,b in [('HOME','AWAY'),('OVER','UNDER')]:
  x=H[H.side==a].copy()
  y=H[H.side==b][['sport','game_key','dataset','market','price','pay','hit']].rename(columns={'price':'price2','pay':'pay2','hit':'hit2'})
  x=x.drop_duplicates(['sport','game_key','dataset','market']);y=y.drop_duplicates(['sport','game_key','dataset','market'])
  parts.append(x.merge(y,on=['sport','game_key','dataset','market'],how='inner'))
 P=pd.concat(parts,ignore_index=True)
 if len(P):
  scale=17. if sp=='NCAAF' else 4.
  P['p_line']=P.line/scale;P['p_abs_line']=P.line.abs()/scale
  P['p_overround']=P.price+P.price2-1;P['p_fair_sq']=(P.fair-.5)*np.abs(P.fair-.5)
  P=P[P.game_date.astype(str)<=MAX]
  firstdate=P.groupby('game_key').game_date.transform('min');P=P[P.game_date==firstdate]
  P=P.drop(columns=[c for c in ['model_p','x1','x2','x3','x4','x5','x6'] if c in P])
  P.to_parquet(D/f'paid_{sp}.parquet',index=False,compression='zstd')
 print(sp,'paired',len(P))
