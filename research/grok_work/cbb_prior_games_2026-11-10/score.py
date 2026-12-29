# CBB rating update speed (prior_games) test. Paper only, no odds used.
# Pre-stated: select prior_games on historical opening 14 days (seasons 2024-2026); confirm on 2027 finals Nov 5-9 PT.
# Success: selected value != 8 beats baseline 8 on confirm-set margin MAE by >=0.3 pt with game-bootstrap 95% CI excluding 0.
import pandas as pd, numpy as np, json
arms={8:'/workspace/grok_sandboxes/cbb_20261110',4:'/workspace/grok_sandboxes/cbb_pg4',16:'/workspace/grok_sandboxes/cbb_pg16'}
res={}; conf={}
for k,p in arms.items():
    f=pd.read_parquet(p+'/data/cbb/features.parquet'); f=f[f.final & f.margin.notna() & f.raw_margin.notna()].copy()
    f['day']=pd.to_datetime(f.game_day)
    f['dsi']=(f.day-f.groupby('season').day.transform('min')).dt.days
    early=f[(f.dsi<14)]
    hist=early[early.season.isin([2024,2025,2026])]
    a,b=np.polyfit(hist.raw_margin,hist.margin,1)  # calibration fit on history only
    per={int(s):float(np.mean(np.abs(g.margin-(a+b*g.raw_margin)))) for s,g in hist.groupby('season')}
    c=f[(f.season==2027)&(f.game_day>='2026-11-05')&(f.game_day<='2026-11-09')].copy()
    c['err']=np.abs(c.margin-(a+b*c.raw_margin))
    conf[k]=c.set_index('game_id').err
    res[k]=dict(cal=[a,b],hist_mae_by_season=per,hist_mae=float(np.mean(list(per.values()))),confirm_n=len(c),confirm_mae=float(c.err.mean()))
sel=min(res,key=lambda k:res[k]['hist_mae'])
ids=conf[8].index.intersection(conf[sel].index)
d=(conf[sel].loc[ids]-conf[8].loc[ids]).values
rng=np.random.default_rng(3); bs=np.sort([rng.choice(d,len(d)).mean() for _ in range(4000)])
out=dict(arms=res,selected=sel,confirm_delta_mae_sel_minus_8=float(d.mean()),ci95=[float(bs[100]),float(bs[3899])],n=len(d),
 success=bool(sel!=8 and d.mean()<=-0.3 and bs[3899]<0))
print(json.dumps(out,indent=1)); json.dump(out,open('result.json','w'),indent=1)
