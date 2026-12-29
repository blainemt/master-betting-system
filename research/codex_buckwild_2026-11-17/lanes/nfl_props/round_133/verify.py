from pathlib import Path
import csv,json
import numpy as np,pandas as pd
D=Path(__file__).resolve().parent;ROOT=D.parents[4]
a=pd.read_csv(D/'scored.csv.gz');old=pd.read_csv(D.parent/'round_128/scored.csv')
comp=a[a.season.isin([2023,2024,2025])].merge(old,on=['season','game','team'],validate='one_to_one',suffixes=('','_old'))
assert len(comp)==len(old)==900
assert (comp.hit==comp.rec_hit).all()
base=['home','week','qb_attempts','passprod','rec_targets','rec_yards','share','rec_floor_rate']
max_existing=max(float(np.max(np.abs(comp[k]-comp[k+'_old']))) for k in base)
assert max_existing<1e-10
schedule=[]
with (ROOT/'research/historical_trends/raw/nflverse_games.csv').open(newline='') as f:
 for z in csv.DictReader(f):
  if z['season'] not in ('2023','2024','2025') or z['game_type']!='REG' or not 1<=int(z['week'])<=18:continue
  for team in (z['home_team'],z['away_team']):schedule.append((int(z['season']),team,z['gameday'],int(z['week']),z['game_id']))
prior={}
for (yr,team),g in pd.DataFrame(schedule,columns=['season','team','date','week','game']).groupby(['season','team']):
 games=g.sort_values(['date','week','game']).game.tolist()
 for i in range(3,len(games)):prior[(yr,team,games[i])]=games[i-3:i]
weekly=[]
for y in (2023,2024,2025):
 d=pd.read_csv(ROOT/f'data/raw/nfl_week_{y}.csv',usecols=['season','season_type','game_id','team','player_id','targets','attempts'],low_memory=False)
 weekly.append(d[d.season_type=='REG'])
w=pd.concat(weekly);grp={(int(y),g,t):x for (y,g,t),x in w.groupby(['season','game_id','team'])}
diffs=[]
for r in comp.itertuples():
 frames=[grp[(r.season,g,r.team)] for g in prior[(r.season,r.team,r.game)]]
 shares=[float(f.loc[f.player_id==r.rid,'targets'].iloc[0])/float(f.targets.sum()) for f in frames]
 vols=[float(f.attempts.sum()) for f in frames]
 A=shares[2]-(shares[0]+shares[1])/2;B=(vols[2]-(vols[0]+vols[1])/2)/40
 diffs.append((abs(A-r.A),abs(B-r.B),abs(float(np.std(shares,ddof=0))-r.dispersion)))
mx=np.max(diffs,axis=0);assert (mx<1e-10).all()
v=comp[comp.season.isin([2024,2025])];y=v.hit.to_numpy();b=v.baseline.to_numpy();c=v.challenger.to_numpy()
ll=lambda p:-np.mean(y*np.log(p)+(1-y)*np.log1p(-p))
res={'matched_2023_2025':len(comp),'same_label_all':True,'max_baseline_feature_abs_difference':max_existing,'max_independent_A_B_dispersion_abs_diff':mx.tolist(),'pooled_loss_base':float(ll(b)),'pooled_loss_challenger':float(ll(c)),'checks_scope':'Checks retained rows, feature arithmetic and loss; does not reconstruct excluded rows, independently refit models, validate vintage, or assess settlement.'}
(D/'verification.json').write_text(json.dumps(res,indent=2)+'\n');print(json.dumps(res,indent=2))
