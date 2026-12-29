"""PP-minutes trend (reuses Matchup Engineer's as-of builder p2_role_nhl.asof on scratch_nhl_toi 485 games) + PP1 flag,
alone and with opponent-goalie quality; same walk-forward as p2_core (>=4 earlier days, daily expanding)."""
import sys,json,numpy as np,pandas as pd
from pathlib import Path
M='/workspace/master-betting/research/matchup_features';sys.path.insert(0,M)
from p2_core import prep,predict,boot,brier,ll
import p2_role_nhl as R
C=Path(__file__).parent/'goalie_features_cache'
x=prep(pd.read_pickle(f'{M}/scratch_calib_nhl_dabble.pkl'))
F=pd.DataFrame([r for r in (R.asof(a,b) for a,b in x[['player','pt_date']].drop_duplicates().itertuples(index=False)) if r])
x=R.add_x(x.merge(F,on=['player','pt_date'],how='left'))
# PP1 flag: player's last-3 mean pp_share >= 0.5 of team-max PP TOI (prior games only)
g=R.g
def pp1(nm,dt):
    h=g[(g.name==nm)&(g.date<dt)].tail(3);return float(len(h)>0 and h.pp_share.mean()>=.5)
key=x[['player','pt_date']].drop_duplicates();key['pp1']=[pp1(a,b) for a,b in key.itertuples(index=False)]
x=x.merge(key,on=['player','pt_date'],how='left');x['pp1']=x.pp1.fillna(0)
f=pd.read_pickle(C/'team_goalie_flags.pkl');f['gd']=f.date.dt.strftime('%Y-%m-%d')
x['gd']=pd.to_datetime(x.start_utc,utc=True).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
tm=g[['name','date','team']].drop_duplicates(['name','date']).rename(columns={'name':'player','date':'gd'})
x=x.merge(tm,on=['player','gd'],how='left').merge(f[['team','gd','opp_g_q']],on=['team','gd'],how='left')
x['oppq_s']=x.opp_g_q.fillna(0)*100*x.sgn
pts=x.market.str.contains('points').values.astype(float)
x['x_pp_z_pts']=x.x_pp_z*pts;x['x_pp_z_sog']=x.x_pp_z*(1-pts);x['x_pp1']=x.sgn*x.pp1;x['x_pp1_pts']=x.x_pp1*pts
x['x_pp1_oppq']=x.x_pp1*x.opp_g_q.fillna(0)*100   # PP1 skater vs weak/strong goalie
SETS={'F_pp(replicate)':['x_pp_promo','x_pp_z'],'pp_z_only':['x_pp_z'],'pp_z_by_market':['x_pp_z_pts','x_pp_z_sog'],
 'pp1_flag':['x_pp1'],'pp1_by_market':['x_pp1','x_pp1_pts'],'pp_z+oppq':['x_pp_z','oppq_s'],'pp_all+oppq':['x_pp_promo','x_pp_z','x_pp1','oppq_s']}
days=sorted(x.pt_date.unique());parts={k:[] for k in ['B1']+list(SETS)};tes=[]
for i,dd in enumerate(days):
    if i<4:continue
    tr=x[x.pt_date<dd];te=x[x.pt_date==dd]
    if te.empty:continue
    parts['B1'].append(predict(tr,te,[])[0])
    for k,c in SETS.items():parts[k].append(predict(tr,te,c)[0])
    tes.append(te)
te=pd.concat(tes);P={k:np.concatenate(v) for k,v in parts.items()};yy=te.y.values.astype(float);gg=te.event_id.values
res=dict(n_test=len(te),games_test=int(te.event_id.nunique()),coverage=dict(rows=len(x),pp_feature=float(x.pp_z.notna().mean()) if 'pp_z' in x else None,pp1_rows=int(x.pp1.sum()),oppq=float(x.opp_g_q.notna().mean())),
 models={k:dict(brier=round(brier(P[k],yy),5),logloss=round(ll(P[k],yy),5),**({} if k=='B1' else {'vs_B1':boot(P['B1'],P[k],yy,gg)})) for k in P})
# per-night gate: fraction of nights where candidate beats B1 on Brier
for k in SETS:
    wins=[];o=0
    for t in tes:
        n=len(t);pb=P['B1'][o:o+n];pk=P[k][o:o+n];yt=t.y.values;o+=n;wins.append(brier(pk,yt)<brier(pb,yt))
    res['models'][k]['nights_won']=f'{sum(wins)}/{len(wins)}'
w=predict(x,x.iloc[:5],SETS['pp_all+oppq'])[1];res['full_window_coef_pp_all+oppq']=dict(zip(['icpt','logit']+SETS['pp_all+oppq'],np.round(w,4).tolist()))
json.dump(res,open(Path(__file__).parent/'pp_trend_test_2026-12-08.json','w'),indent=1,default=float);print(json.dumps(res,indent=1,default=float))
