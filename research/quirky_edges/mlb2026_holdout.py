"""MLB 2026 = final holdout for QO19 (day-after-night unders) and QO20 (Coors unders); definitions identical to tests.py."""
import pandas as pd, numpy as np, json, datetime as dt, sys
sys.path.insert(0,'.'); from common import *
allm=pd.read_csv('data/espn_mlb.csv'); allm['loct']=[local_time(u,MLB_TZ.get(h,'America/New_York')) for u,h in zip(allm.date_utc,allm.home)]
night={}
for r in allm.itertuples():
    if r.loct.hour>=18:
        for t in (r.home,r.away): night[(t,r.loct.date())]=True
em=allm[(allm.season_type==2)&allm.total_close.notna()].copy(); em['sport']='mlb'
em['hs']=em.home_score; em['as_']=em.away_score; em['total']=em.total_close; em['over_odds']=em.over_odds_close; em['under_odds']=em.under_odds_close
em['ldate']=[t.date() for t in em.loct]; em['lh']=[t.hour for t in em.loct]
em['dan']=np.array([(lh<17) and night.get((h,d-dt.timedelta(1)),False) and night.get((a,d-dt.timedelta(1)),False) for lh,h,a,d in zip(em.lh,em.home,em.away,em.ldate)])
out={}
w,p=grade(em[em.dan],'total','under'); out['QO19']=summarize(w,p)
w,p=grade(em[em.home=='COL'],'total','under'); out['QO20']=summarize(w,p)
w,p=grade(em,'total','under'); out['all_unders_2026']=summarize(w,p)
json.dump(out,open('results/mlb2026_holdout.json','w'),indent=1); print(out)
