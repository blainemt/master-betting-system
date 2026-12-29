import pandas as pd, numpy as np
from pathlib import Path
import sys
HERE=Path(__file__).parent; ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT)); from models.harness import norm_name
R=pd.read_csv(HERE/'legs_rescored.csv')
print(R.groupby('matched').size(), R.get('no_receipt',pd.Series()).sum(), 'no receipt')
R=R[R.mu_reproduced.notna()].copy()
R['repro_err']=(R.mu_reproduced-R.proj_served).abs()
print('reproduction |mu-served| max %.2e median %.2e'%(R.repro_err.max(),R.repro_err.median()))
# season-to-date avg from nflverse weekly (prior games only)
stat={'receptions':'receptions','reception_yds':'receiving_yards','rush_yds':'rushing_yards','pass_yds':'passing_yards'}
w=pd.read_csv(ROOT/'data/raw/nfl_week_2026.csv',low_memory=False); g=pd.read_csv(ROOT/'data/raw/nfl_games.csv').set_index('game_id')
w=w[w.player_display_name.notna()].copy(); w['date']=w.game_id.map(g.gameday); w['nk']=w.player_display_name.map(norm_name)
def savg(r):
    h=w[(w.nk==norm_name(r.player))&(w.date<r.pt)]
    return h[stat[r.mtype]].mean() if len(h) else np.nan
R['szn_avg']=R.apply(savg,axis=1)
R['r_served']=R.proj_served/R.szn_avg; R['r_fixed']=R.mu_fixed/R.szn_avg
R['snap3_gap']=R.true_snap3-R.served_snap3
R.to_csv(HERE/'legs_rescored_analyzed.csv',index=False)
print('\nServed vs true snap3 by slate week (all matched legs):')
print(R.groupby('week').agg(n=('id','size'),served_snap3=('served_snap3','mean'),true_snap3=('true_snap3','mean'),share_snap3_zero=('served_snap3',lambda x:(x==0).mean()),files=('file',lambda x:','.join(sorted(set(x)))[:80])).round(3).to_string())
for mt in ['receptions','reception_yds','rush_yds','pass_yds']:
    x=R[(R.mtype==mt)&np.isfinite(R.r_served)&(R.szn_avg>0)]
    print(f'\n{mt}: median projection/season-avg by week, served vs fixed')
    print(x.groupby('week').agg(n=('id','size'),served=('r_served','median'),fixed=('r_fixed','median')).round(2).to_string())
    print('ALL', len(x), round(x.r_served.median(),3), round(x.r_fixed.median(),3))
# calibration on raw model p (reproduced vs fixed)
def cal(df,p):
    b=pd.cut(df[p],[0,.5,.6,.7,.8,.85,.9,1.0],include_lowest=True)
    return df.groupby(b,observed=True).agg(n=('y','size'),hit=('y','mean'),mean_p=(p,'mean')).round(3)
def brier(p,y): return float(np.mean((p-y)**2))
def ll(p,y): p=np.clip(p,1e-4,1-1e-4); return float(-np.mean(y*np.log(p)+(1-y)*np.log(1-p)))
print('\nraw p served(reproduced) vs pick_log model_prob corr', round(R[['p_served_raw','model_prob']].corr().iloc[0,1],3), 'median abs diff', round((R.p_served_raw-R.model_prob).abs().median(),3))
for name,df in [('ALL props',R),('receptions',R[R.mtype=='receptions']),('rec+recyds',R[R.mtype.isin(['receptions','reception_yds'])]),('weeks Nov1-Nov22 (bug window)',R[(R.week>='2026-11-01')&(R.week<='2026-11-22')]),('weeks Nov29+ (post-restore)',R[R.week>='2026-11-29'])]:
    print(f'\n== {name}: n={len(df)}  Brier served {brier(df.p_served_raw,df.y):.4f} fixed {brier(df.p_fixed_raw,df.y):.4f} market {brier(df.mkt_p,df.y):.4f} | LogLoss served {ll(df.p_served_raw,df.y):.4f} fixed {ll(df.p_fixed_raw,df.y):.4f} market {ll(df.mkt_p,df.y):.4f}')
    a=df[df.p_served_raw>=.8]; b=df[df.p_fixed_raw>=.8]
    print(f'   80%+ served: n={len(a)} hit {a.y.mean():.3f} mean p {a.p_served_raw.mean():.3f} | 80%+ fixed: n={len(b)} hit {b.y.mean() if len(b) else float("nan"):.3f} mean p {b.p_fixed_raw.mean() if len(b) else float("nan"):.3f}')
    print('   same legs (served>=80pct) after fix: mean fixed p %.3f; still >=80pct: %d'%(a.p_fixed_raw.mean(), (a.p_fixed_raw>=.8).sum()))
print('\nCalibration fixed p, bug window legs:'); print(cal(R[(R.week>='2026-11-01')&(R.week<='2026-11-22')],'p_fixed_raw').to_string())
print('\nCalibration served p, bug window legs:'); print(cal(R[(R.week>='2026-11-01')&(R.week<='2026-11-22')],'p_served_raw').to_string())
