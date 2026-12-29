"""Walk-forward test: does backup goalie / goalie flags explain the B1 over-optimism on NHL B2B overs (Dabble, Nov 15-Dec 7 2026)?"""
import sys,json,numpy as np,pandas as pd
from pathlib import Path
M='/workspace/master-betting/research/matchup_features';sys.path.insert(0,M)
from p2_core import prep,predict,boot,brier,ll
C=Path(__file__).parent/'goalie_features_cache'
f=pd.read_pickle(C/'team_goalie_flags.pkl');f['gd']=f.date.dt.strftime('%Y-%m-%d')
f['backup_share']=(f.start_share<.5).astype(float);f['opp_backup_share']=(f.opp_start_share<.5).astype(float)
y=prep(pd.read_pickle(f'{M}/scratch_calib_nhl_dabble.pkl'))
y['gd']=pd.to_datetime(y.start_utc,utc=True).dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
g=pd.read_pickle(f'{M}/scratch_nhl_games.pkl')
tm=g[['name','date','team']].drop_duplicates(['name','date']).rename(columns={'name':'player','date':'gd'})
y=y.merge(tm,on=['player','gd'],how='left').merge(f.drop(columns=['date']),on=['team','gd'],how='left')
cov=dict(rows=len(y),with_team=int(y.team.notna().sum()),with_goalie_flags=int(y.starter.notna().sum()))
y=y[y.starter.notna()&y.opp_starter.notna()].copy()
y['over']=(y.sgn>0).astype(float);y['under']=1-y.over
for c in ['team_b2b','backup','backup_share','opp_backup','opp_backup_share','opp_team_b2b','g_b2b','opp_g_b2b']:
    y[c]=y[c].fillna(0).astype(float);y[c+'_x_over']=y[c]*y.over;y[c+'_x_under']=y[c]*y.under
y['oppq_s']=y.opp_g_q.fillna(0)*100*y.sgn   # opp goalie quality in sv% pts, signed: good opp goalie -> lowers over
y['ownq_s']=y.g_q.fillna(0)*100*y.sgn
SETS={'B2B_side':['team_b2b_x_over','team_b2b_x_under'],
 'opp_backup_side':['opp_backup_x_over','opp_backup_x_under'],
 'own_backup_side':['backup_x_over','backup_x_under'],
 'B2B_backup_over':['team_b2b_x_over','team_b2b_x_under','backup_x_over'],
 'opp_goalie_q':['oppq_s'],
 'opp_goalie_q+opp_backup':['oppq_s','opp_backup_x_over','opp_backup_x_under'],
 'goalie_all':['oppq_s','ownq_s','opp_backup_x_over','opp_backup_x_under','backup_x_over','backup_x_under']}
days=sorted(y.pt_date.unique());parts={k:[] for k in ['B1']+list(SETS)};tes=[]
for i,dd in enumerate(days):
    if i<4:continue
    tr=y[y.pt_date<dd];te=y[y.pt_date==dd]
    if te.empty:continue
    parts['B1'].append(predict(tr,te,[])[0])
    for k,c in SETS.items():parts[k].append(predict(tr,te,c)[0])
    tes.append(te)
te=pd.concat(tes);P={k:np.concatenate(v) for k,v in parts.items()};yy=te.y.values.astype(float);gg=te.event_id.values
def sl(m):
    m=np.asarray(m);n=int(m.sum())
    if n==0:return dict(n=0)
    hit=yy[m].mean();p=P['B1'][m].mean()
    # game-clustered CI on hit-p
    rng=np.random.default_rng(7);ug=np.unique(gg[m]);idx=[np.where(m&(gg==u))[0] for u in ug];bs=[]
    for _ in range(1000):
        ii=np.concatenate([idx[k] for k in rng.integers(0,len(ug),len(ug))]);bs.append(yy[ii].mean()-P['B1'][ii].mean())
    return dict(n=n,games=len(ug),hit=round(hit,4),B1_p=round(p,4),bias_pts=round(100*(hit-p),1),ci=[round(100*np.percentile(bs,2.5),1),round(100*np.percentile(bs,97.5),1)])
ov=te.over.values==1;b2b=te.team_b2b.values==1
slices={'B2B_overs_all':ov&b2b,'B2B_overs_own_backup':ov&b2b&(te.backup.values==1),'B2B_overs_own_starter':ov&b2b&(te.backup.values==0),
 'B2B_overs_opp_backup':ov&b2b&(te.opp_backup.values==1),'B2B_overs_opp_starter':ov&b2b&(te.opp_backup.values==0),
 'nonB2B_overs_opp_backup':ov&~b2b&(te.opp_backup.values==1),'nonB2B_overs_opp_starter':ov&~b2b&(te.opp_backup.values==0),
 'overs_opp_b2b':ov&(te.opp_team_b2b.values==1),'B2B_overs_opp_also_b2b':ov&b2b&(te.opp_team_b2b.values==1),
 'nonB2B_overs_own_backup':ov&~b2b&(te.backup.values==1),'B2B_unders':(~ov)&b2b,
 'overs_oppq_top_tercile':ov&(te.opp_g_q.values>=np.nanpercentile(te.opp_g_q,66.7)),'overs_oppq_bottom_tercile':ov&(te.opp_g_q.values<=np.nanpercentile(te.opp_g_q,33.3))}
mk=lambda col:{'shots':te.market.str.contains('shots').values,'points':te.market.str.contains('points').values}
for s,m in mk(0).items():slices[f'B2B_overs_{s}']=ov&b2b&m
res=dict(coverage=cov,test_days=f'{days[4]}..{days[-1]}',n_test=len(te),games_test=int(te.event_id.nunique()),
 slices={k:sl(v) for k,v in slices.items()},
 models={k:dict(brier=round(brier(P[k],yy),5),logloss=round(ll(P[k],yy),5),**({} if k=='B1' else {'vs_B1':boot(P['B1'],P[k],yy,gg)})) for k in P})
w=predict(y,y.iloc[:5],SETS['goalie_all'])[1];res['full_window_coef_goalie_all']=dict(zip(['icpt','logit']+SETS['goalie_all'],np.round(w,4).tolist()))
json.dump(res,open(Path(__file__).parent/'b2b_goalie_test_2026-12-08.json','w'),indent=1,default=float)
print(json.dumps(res,indent=1,default=float))
