"""PART A evolution metrics per sport x season (PREREG A1-A7). Writes results/evolution_by_season.csv, results/era_summary.json"""
import json, numpy as np, pandas as pd
from common_be import *
rows=[]; eras={}
for s in SPORTS:
    d=load(s)
    for yr,g in d.groupby('season'):
        r=dict(sport=s,season=int(yr),n=len(g))
        sp=g.dropna(subset=['spread','margin']); tt=g.dropna(subset=['total','pts'])
        if len(sp)>50:
            res=sp.margin+sp.spread; r['spread_mae']=res.abs().mean(); r['margin_sd']=sp.margin.std(); r['spread_eff']=r['spread_mae']/r['margin_sd']
            r['home_margin']=sp.margin.mean(); r['priced_home']=(-sp.spread).mean(); r['hfa_resid']=res.mean()
            if s=='nfl': r['key3']=(sp.spread.abs()==3).mean(); r['key7']=(sp.spread.abs()==7).mean()
            so=sp.dropna(subset=['spread_open']) if 'spread_open' in sp else sp.iloc[:0]
            if len(so)>50:
                r['n_open_sp']=len(so); r['spread_mae_open']=(so.margin+so.spread_open).abs().mean(); r['spread_mae_close_same']=(so.margin+so.spread).abs().mean()
                r['spread_move']=(so.spread-so.spread_open).abs().mean(); r['spread_moved_share']=((so.spread-so.spread_open).abs()>0).mean()
        if len(tt)>50:
            r['total_mae']=(tt.pts-tt.total).abs().mean(); r['pts_sd']=tt.pts.std(); r['total_eff']=r['total_mae']/r['pts_sd']
            r['over_rate']=((tt.pts>tt.total).sum())/max(1,((tt.pts!=tt.total).sum())); r['total_bias']=(tt.pts-tt.total).mean(); r['mean_pts']=tt.pts.mean()
            to=tt.dropna(subset=['total_open']) if 'total_open' in tt else tt.iloc[:0]
            if len(to)>50:
                r['total_mae_open']=(to.pts-to.total_open).abs().mean(); r['total_mae_close_same']=(to.pts-to.total).abs().mean(); r['total_move']=(to.total-to.total_open).abs().mean()
        ml=g.dropna(subset=['aml','hml','margin']); ml=ml[ml.margin!=0]
        if len(ml)>50:
            ph=imp(ml.hml); pa=imp(ml.aml); r['ml_overround']=float(np.median(ph+pa-1)); pnv=ph/(ph+pa); y=(ml.margin>0).astype(float).values
            r['ml_brier']=float(np.mean((pnv-y)**2))
            # longshot (dog +200 or longer) ROI
            dogh=ml.hml>=200; doga=ml.aml>=200
            pr=np.concatenate([[profit(w,o) for w,o in zip(y[dogh.values],ml.hml[dogh])],[profit(w,o) for w,o in zip(1-y[doga.values],ml.aml[doga])]])
            r['dog200_n']=len(pr); r['dog200_roi']=float(pr.mean()) if len(pr) else np.nan
        rows.append(r)
    # era-level ML calibration slope
    ml=d.dropna(subset=['aml','hml','margin']); ml=ml[ml.margin!=0].copy(); ml['era']=ml.season.map(era)
    from sklearn.linear_model import LogisticRegression
    for e,g in ml.groupby('era'):
        if len(g)<300: continue
        ph=imp(g.hml); pa=imp(g.aml); pnv=np.clip(ph/(ph+pa),1e-3,1-1e-3); x=np.log(pnv/(1-pnv)).reshape(-1,1); y=(g.margin>0).astype(int)
        m=LogisticRegression(C=1e6).fit(x,y); eras[f'{s}_{e}']=dict(n=len(g),ml_slope=round(float(m.coef_[0][0]),3),ml_int=round(float(m.intercept_[0]),3))
df=pd.DataFrame(rows); df.to_csv('results/evolution_by_season.csv',index=False)
df['era']=df.season.map(era)
agg=df.groupby(['sport','era']).mean(numeric_only=True).round(4)
agg.to_csv('results/evolution_by_era.csv')
json.dump(eras,open('results/ml_slope_by_era.json','w'),indent=1)
pd.set_option('display.width',250); pd.set_option('display.max_columns',40)
print(agg[['spread_mae','spread_eff','hfa_resid','home_margin','priced_home','total_mae','total_eff','over_rate','total_bias','ml_overround','ml_brier','dog200_roi','spread_mae_open','spread_mae_close_same','spread_move','spread_moved_share','total_mae_open','total_mae_close_same','total_move']].to_string())
print(json.dumps(eras))
print(df[df.sport=='nfl'][['season','key3','key7']].to_string())
