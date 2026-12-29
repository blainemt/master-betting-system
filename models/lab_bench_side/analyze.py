"""Reproduce bench-side feasibility study. No writes outside authorized directories."""
from pathlib import Path
import json,tarfile,hashlib,sqlite3
from zoneinfo import ZoneInfo
from datetime import datetime
import numpy as np
import pandas as pd
from scipy.stats import norm
from types import SimpleNamespace

def ols(y, X):
 # OLS with game-level independent observations and HC3 robust covariance.
 a=X.to_numpy(float); y=np.asarray(y,float)
 beta=np.linalg.lstsq(a,y,rcond=None)[0]
 bread=np.linalg.pinv(a.T@a); e=y-a@beta
 leverage=np.sum((a@bread)*a,axis=1)
 u=e/np.maximum(1-leverage,1e-10)
 cov=bread@((a*u[:,None]).T@(a*u[:,None]))@bread
 se=np.sqrt(np.maximum(np.diag(cov),0))
 z=np.divide(beta,se,out=np.zeros_like(beta),where=se>0)
 return SimpleNamespace(params=pd.Series(beta,index=X.columns),pvalues=pd.Series(2*norm.sf(abs(z)),index=X.columns),conf_int=lambda:pd.DataFrame({0:beta-1.95996398454*se,1:beta+1.95996398454*se},index=X.columns),predict=lambda B:B.to_numpy(float)@beta)

def bh(p,alpha=.10):
 p=np.asarray(p); order=np.argsort(p); ranked=p[order]*len(p)/np.arange(1,len(p)+1)
 qsorted=np.minimum.accumulate(ranked[::-1])[::-1].clip(0,1)
 q=np.empty(len(p));q[order]=qsorted
 return q<=alpha,q
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import Ridge

ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/'research/bench_side'; RAW=ROOT/'data/raw/bench_side'
def archive(name,cols=None):
 with tarfile.open(RAW/name) as t:
  return pd.read_csv(t.extractfile(t.getmembers()[0]),usecols=cols,low_memory=False)
def clean(o):
 if isinstance(o,dict):return {str(k):clean(v) for k,v in o.items()}
 if isinstance(o,(list,tuple)):return [clean(v) for v in o]
 if isinstance(o,np.generic):return clean(o.item())
 if isinstance(o,float) and not np.isfinite(o):return None
 return o

def write_json(name,o): (OUT/name).write_text(json.dumps(clean(o),indent=2,allow_nan=False)+'\n')

aliases={'GS':'GSW','NY':'NYK','SA':'SAS','NO':'NOP','UTAH':'UTA','WSH':'WAS','PHO':'PHX'}
venues={}
for p in sorted(RAW.glob('espn_??????.json')):
 for e in json.loads(p.read_text()).get('events',[]):
  for c in e.get('competitions',[]):
   teams={x['homeAway']:aliases.get(x['team']['abbreviation'],x['team']['abbreviation']) for x in c['competitors']}
   date=datetime.fromisoformat(e['date'].replace('Z','+00:00')).astimezone(ZoneInfo('America/New_York')).strftime('%Y%m%d')
   v=c.get('venue',{});key=(date,teams.get('home'),teams.get('away'))
   venues[key]={'arena_id':v.get('id'),'arena':v.get('fullName'),'neutral':c.get('neutralSite',False),'espn_id':e['id']}

halves=[];games=[];audit=[]
for yr in (2022,2023):
 meta=archive(f'shotdetail_{yr}.tar.xz',['GAME_ID','HTM','VTM','GAME_DATE']).drop_duplicates('GAME_ID').set_index('GAME_ID')
 cols=['gameId','orderNumber','actionNumber','period','teamTricode','side','x','y','isFieldGoal','actionType','shotResult','shotDistance','scoreHome','scoreAway']
 d=archive(f'cdnnba_{yr}.tar.xz',cols).sort_values(['gameId','orderNumber','actionNumber'])
 for gid,g in d.groupby('gameId',sort=False):
  if gid not in meta.index:audit.append({'game':int(gid),'excluded':'missing metadata'});continue
  m=meta.loc[gid];home,away=m.HTM,m.VTM;date=str(int(m.GAME_DATE))
  venue=venues.get((date,home,away),{})
  if not venue.get('arena_id'):
   audit.append({'game':int(gid),'excluded':'missing venue','date':date,'home':home,'away':away});continue
  ends={p:q.iloc[-1] for p,q in g.groupby('period')}
  if not all(p in ends for p in [1,2,3,4]):audit.append({'game':int(gid),'excluded':'missing regulation period'});continue
  shots=g[g.isFieldGoal.eq(1)&g.period.le(4)].copy();shots['half']=np.where(shots.period.le(2),1,2)
  row={'game_id':int(gid),'season':yr,'date':date,'home':home,'away':away,**venue}
  local=[];valid=True
  for team,is_home in [(home,True),(away,False)]:
   field='scoreHome' if is_home else 'scoreAway'
   for half in [1,2]:
    f=shots[shots.teamTricode.eq(team)&shots.half.eq(half)]
    modes=f.side.dropna().mode()
    if len(modes)!=1:valid=False;continue
    side=modes.iloc[0];agreement=f.side.eq(side).mean()
    close=f[f.shotDistance.lt(30)&f.x.notna()]
    coord_agreement=(close.x.lt(50) if side=='left' else close.x.gt(50)).mean()
    if agreement<.95 or coord_agreement<.95:valid=False
    pts=float(ends[half*2][field])-(float(ends[2][field]) if half==2 else 0)
    f3=f[f.actionType.eq('3pt')]
    h={'game_id':int(gid),'season':yr,'date':date,'home':home,'away':away,**venue,'team':team,'opponent':away if is_home else home,'is_home':int(is_home),'half':half,'side':side,'side_agreement':agreement,'coordinate_agreement':coord_agreement,'points':pts,'fgm':int(f.shotResult.eq('Made').sum()),'fga':len(f),'fg3m':int(f3.shotResult.eq('Made').sum()),'fg3a':len(f3)}
    h['fg_pct']=h['fgm']/h['fga'] if h['fga'] else np.nan
    h['fg3_pct']=h['fg3m']/h['fg3a'] if h['fg3a'] else np.nan
    local.append(h)
    prefix=('h' if is_home else 'a')+str(half)
    for metric in ['points','fg_pct','fg3_pct','side']:row[prefix+'_'+metric]=h[metric]
  if len(local)!=4 or not valid:audit.append({'game':int(gid),'excluded':'side/coordinate quality'});continue
  if not (row['h1_side']!=row['a1_side'] and row['h2_side']!=row['a2_side'] and row['h1_side']!=row['h2_side'] and row['a1_side']!=row['a2_side']):
   audit.append({'game':int(gid),'excluded':'no opposite ends / reversal'});continue
  row['s']=1 if row['h1_side']=='right' else -1
  row['right_first']=int(row['s']==1)
  for metric in ['points','fg_pct','fg3_pct']:
   row['w_'+metric]=((row['h1_'+metric]-row['h2_'+metric])-(row['a1_'+metric]-row['a2_'+metric]))/2
  row['total_1h']=row['h1_points']+row['a1_points'];row['total_2h']=row['h2_points']+row['a2_points']
  row['total_profile']=row['total_2h']-row['total_1h']
  row['total_regulation']=row['total_1h']+row['total_2h']
  row['ot_points']=float(g.iloc[-1].scoreHome+g.iloc[-1].scoreAway)-row['total_regulation']
  games.append(row);halves.extend(local)
 print('aggregated',yr,len(games),flush=True)
G=pd.DataFrame(games).sort_values(['season','date','game_id']);H=pd.DataFrame(halves)
G.to_csv(OUT/'games.csv',index=False);H.to_csv(OUT/'team_halves.csv',index=False)
# Shot weighted descriptive splits. Not adjusted causal effects.
splits=[]
for grouping in [['season','arena_id','arena','half','side'],['season','half','side']]:
 for key,g in H.groupby(grouping):
  r=dict(zip(grouping,key));r.update(n_team_halves=len(g),n_games=g.game_id.nunique(),points_mean=g.points.mean(),fgm=int(g.fgm.sum()),fga=int(g.fga.sum()),fg3m=int(g.fg3m.sum()),fg3a=int(g.fg3a.sum()))
  r['fg_pct']=r['fgm']/r['fga'];r['fg3_pct']=r['fg3m']/r['fg3a'];splits.append(r)
pd.DataFrame(splits).to_csv(OUT/'descriptive_splits.csv',index=False)

variants={'physical_points':('w_points','s','points per team-half, right minus left'), 'physical_fg':('w_fg_pct','s','FG fraction, right minus left'), 'physical_3p':('w_fg3_pct','s','3P fraction, right minus left'), 'total_half_profile':('total_profile','right_first','points in (2H minus 1H), home right-first minus left-first')}
train=G[G.season.eq(2022)];test=G[G.season.eq(2023)]
eligible=[];ineligible=[]
for aid,g in train.groupby('arena_id'):
 counts=g.right_first.value_counts().to_dict()
 if min(counts.get(0,0),counts.get(1,0))>=10:eligible.append(aid)
 else:ineligible.append({'arena_id':aid,'arena':g.arena.iloc[0],'train_n':len(g),'orientation_counts':counts,'reason':'fewer than 10 games in either training orientation'})

def design(g,x,pool,levels=None):
 if pool:
  a=pd.Categorical(g.arena_id,categories=levels)
  fixed=pd.get_dummies(a,prefix='venue',dtype=float).iloc[:,1:].reset_index(drop=True)
  out=pd.concat([pd.Series(1.,index=range(len(g)),name='const'),fixed,pd.Series(g[x].to_numpy(float),name='effect')],axis=1)
 else:out=pd.DataFrame({'const':np.ones(len(g)),'effect':g[x].to_numpy(float)})
 return out

hypotheses=[]
for group in eligible+['POOLED']:
 pool=group=='POOLED'
 tr=train[train.arena_id.isin(eligible)] if pool else train[train.arena_id.eq(group)]
 te=test[test.arena_id.isin(eligible)] if pool else test[test.arena_id.eq(group)]
 levels=sorted(eligible) if pool else None
 for variant,(y,x,unit) in variants.items():
  a=tr.dropna(subset=[y]);b=te.dropna(subset=[y]);X=design(a,x,pool,levels);Xt=design(b,x,pool,levels)
  model=ols(a[y].to_numpy(),X);null=ols(a[y].to_numpy(),X.drop(columns='effect'))
  obs=None;ci=None
  if len(b)>len(X.columns)+2 and b[x].nunique()==2:
   check=ols(b[y].to_numpy(),Xt);obs=float(check.params['effect']);ci=check.conf_int().loc['effect'].tolist()
  pred=model.predict(Xt);base=null.predict(Xt.drop(columns='effect'));err=b[y].to_numpy()
  mse=float(np.mean((err-pred)**2));mse0=float(np.mean((err-base)**2))
  hypotheses.append({'arena_id':group,'arena':'POOLED eligible arenas' if pool else a.arena.iloc[0],'variant':variant,'unit':unit,'train_n_games':len(a),'test_n_games':len(b),'train_n_right_first':int(a.right_first.sum()),'test_n_right_first':int(b.right_first.sum()),'train_effect':float(model.params['effect']),'train_ci95':model.conf_int().loc['effect'].tolist(),'p_value':float(model.pvalues['effect']),'oos_effect':obs,'oos_ci95':ci,'oos_mse':mse,'baseline_oos_mse':mse0,'oos_mse_lift':mse0-mse,'oos_mse_relative_lift':1-mse/mse0,'holdout_same_sign':bool(obs*model.params['effect']>0) if obs is not None else None})
if hypotheses:
 reject,q=bh([h['p_value'] for h in hypotheses],alpha=.10)
 for h,r,p in zip(hypotheses,reject,q):h.update(q_value=float(p),fdr_pass=bool(r),verdict='rejected' if not r else ('kept_observational_only' if h['holdout_same_sign'] and h['oos_mse_lift']>0 else 'rejected_oos'))
pd.DataFrame(hypotheses).to_csv(OUT/'hypotheses.csv',index=False)

# Training-season team-strength expected scoring; frozen for the next season.
# Offense/defense, home advantage and global half effect. Full game uses regulation only.
records=[{'offense='+r.team:1.,'defense='+r.opponent:1.,'home':float(r.is_home),'second_half':float(r.half==2)} for r in H.itertuples()]
v=DictVectorizer();mask=H.season.eq(2022).to_numpy();Z=v.fit_transform([records[i] for i in np.flatnonzero(mask)])
model=Ridge(alpha=50.,solver='lsqr').fit(Z,H.loc[mask,'points'])
H['proxy_prediction']=model.predict(v.transform(records))
# One prespecified descriptive augmentation, no bet: residual arena/end means shrunk by 20 team-halves.
H['resid']=H.points-H.proxy_prediction
adj=H[H.season.eq(2022)].groupby(['arena_id','side']).resid.agg(['sum','count'])
corrections={(aid,side):r['sum']/(r['count']+20) for (aid,side),r in adj.iterrows()}
H['side_augmented_proxy']=H.proxy_prediction+np.array([corrections.get((r.arena_id,r.side),0.) for r in H.itertuples()])
# 1H physical orientation can be observed by halftime; pregame 1H availability not established.
H.to_csv(OUT/'team_halves.csv',index=False)
proxies={}
for market,keys in [('team_half',['game_id','team','half']),('game_1h',['game_id','half']),('team_full_regulation',['game_id','team']),('game_full_regulation',['game_id'])]:
 b=H[H.season.eq(2023)]
 if market=='game_1h':b=b[b.half.eq(1)]
 b=b.groupby(keys)[['points','proxy_prediction','side_augmented_proxy']].sum()
 mse=np.mean((b.points-b.proxy_prediction)**2);aug=np.mean((b.points-b.side_augmented_proxy)**2)
 proxies[market]={'n':len(b),'baseline_mae':float(np.mean(abs(b.points-b.proxy_prediction))),'side_augmented_mae':float(np.mean(abs(b.points-b.side_augmented_proxy))),'baseline_mse':float(mse),'side_augmented_mse':float(aug),'oos_mse_lift':float(mse-aug),'mean_actual':float(b.points.mean()),'mean_prediction':float(b.proxy_prediction.mean()),'betting_hit_rate':None}

# Preserve the predicted full-game total and allocate it between halves using
# frozen arena/orientation half-profile estimates. This targets the podcast mechanism.
P=H.groupby(['game_id','half']).proxy_prediction.sum().unstack()
B=G.copy();B['pred_1h']=B.game_id.map(P[1]);B['pred_2h']=B.game_id.map(P[2])
B['profile_resid']=B.total_profile-(B.pred_2h-B.pred_1h)
fit=B[B.season.eq(2022)].groupby(['arena_id','right_first']).profile_resid.agg(['sum','count'])
profile_correction={(a,r):v['sum']/(v['count']+20) for (a,r),v in fit.iterrows()}
B['profile_correction']=[profile_correction.get((r.arena_id,r.right_first),0.) for r in B.itertuples()]
B['aug_1h']=B.pred_1h-B.profile_correction/2
B['aug_2h']=B.pred_2h+B.profile_correction/2
B.to_csv(OUT/'half_profile_predictions.csv',index=False)
profile_metrics={}
for half in [1,2]:
 b=B[B.season.eq(2023)];y=b['total_'+str(half)+'h'];base=b['pred_'+str(half)+'h'];pred=b['aug_'+str(half)+'h']
 mse=float(np.mean((y-base)**2));aug=float(np.mean((y-pred)**2))
 profile_metrics[str(half)+'H']={'n':len(b),'baseline_mae':float(np.mean(abs(y-base))),'augmented_mae':float(np.mean(abs(y-pred))),'baseline_mse':mse,'augmented_mse':aug,'mse_lift':mse-aug,'relative_mse_lift':1-aug/mse,'mean_abs_prediction_change_points':float(np.mean(abs(pred-base))),'note':'Proxy targets; 1H mode is retrospective for 1H, observable by halftime for 2H; no market win rate'}

c=sqlite3.connect('file:'+str(ROOT/'data/master.db')+'?mode=ro',uri=True)
local_events=[dict(zip(['league','n','min_start','max_start'],r)) for r in c.execute('select league,count(*),min(start_utc),max(start_utc) from events group by league')]
local_markets=[dict(zip(['market','n'],r)) for r in c.execute("select market,count(*) from quotes where lower(league)='nba' group by market")]
c.close()
manifest=[]
for p in sorted(OUT.iterdir()):
 if p.suffix=='.xz' or (p.name.startswith('espn_') and len(p.stem)==11):
  url=f'https://raw.githubusercontent.com/shufinskiy/nba_data/main/datasets/{p.name}' if p.suffix=='.xz' else f'https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates={p.stem[5:]}&limit=1000'
  manifest.append({'file':p.name,'url':url,'bytes':p.stat().st_size,'sha256':hashlib.sha256(p.read_bytes()).hexdigest()})
write_json('manifest.json',manifest)
summary={'verdict':'untestable','reason':'Half-profile association retained as exploratory; exact bench mechanism and profitability untestable: bench-to-end mapping and contemporaneous half-market lines unavailable. Exact historical coaching era unverified and not covered. No market betting rule derived.', 'source_episode':{'number':674,'date':'2025-02-07','guest':'Haralabos Voulgaris','independent_audio_verification':'UNKNOWN'},'seasons':{'fit':'2022-23','test':'2023-24'},'n_games':len(G),'n_team_halves':len(H),'n_shots':int(H.fga.sum()),'n_3p_attempts':int(H.fg3a.sum()),'games_by_season':G.groupby('season').size().to_dict(),'arenas':G.arena_id.nunique(),'neutral_games':int(G.neutral.sum()),'exclusions':audit,'minimum_side_agreement':H.side_agreement.min(),'minimum_coordinate_agreement':H.coordinate_agreement.min(),'eligible_arenas':len(eligible),'ineligible':ineligible,'multiple_testing':{'method':'Benjamini-Hochberg','q':.10,'family':'all eligible arena + pooled x four variants','n_tests':len(hypotheses),'n_fdr_pass':sum(h['fdr_pass'] for h in hypotheses)},'hypotheses':hypotheses,'scoring_proxy':{'method':'Ridge alpha=50; team offense/opponent defense/home/half; all parameters fit 2022-23, frozen 2023-24; side residual correction shrunk by 20 team-halves','limitation':'Retrospective orientation from PBP; no verified pregame feature for 1H (1H orientation is observable before a 2H bet), no closing market, no betting hit rate; full-game proxy excludes OT','holdout':proxies,'arena_orientation_half_allocation_holdout':profile_metrics},'odds_audit':{'events':local_events,'nba_quote_markets':local_markets,'matching_historical_closing_game_totals':0,'matching_historical_team_totals':0,'matching_historical_1h_totals':0,'matching_historical_2h_totals':0},'betting':{'rule_derived':False,'hit_rate':None,'roi':None,'break_even_decimal':.524,'exact_minus110_break_even':110/210,'verdict':'untestable'},'descriptive':[{'season':int(y),'n_games':len(g),'mean_1h':g.total_1h.mean(),'mean_2h_regulation':g.total_2h.mean(),'mean_ot_points_per_game':g.ot_points.mean()} for y,g in G.groupby('season')]}
write_json('results.json',summary)
print(json.dumps(clean({k:summary[k] for k in ['n_games','n_team_halves','arenas','eligible_arenas','multiple_testing','descriptive','scoring_proxy']}),indent=2),flush=True)
