import pandas as pd, numpy as np
df=pd.read_parquet('research/model_researcher/mr89_nba_minutes_floor_gate_2026-12-26/picklog_raw.parquet')
df['d']=df.start_utc_pt
df['mkt']=df.market.str.replace('PROP:','',regex=False)
df['is_prop']=df.market.str.startswith('PROP:')
df['cal_eq_model']=np.isclose(df.cal_p.fillna(-1),df.model_prob.fillna(-2))
pd.set_option('display.width',250); pd.set_option('display.max_rows',500)
def summ(b,keys):
    t=b.groupby(keys,dropna=False).agg(n=('win','size'),hit=('win','mean'),p=('p','mean'),model=('model_prob','mean'),cal=('cal_p','mean'),vimp=('venue_implied','mean'),fair=('fair_prob','mean'),uniq=('leg_key','nunique'))
    return t.round(3)
for lo,lab in [('2026-12-19','7d'),('2026-11-26','30d')]:
  g=df[(df.d>=lo)&(df.d<='2026-12-25')&df.result.isin(['win','loss'])&df.p.notna()].copy()
  g['win']=(g.result=='win').astype(int)
  for blo,bhi,bl in [(0.80,0.85,'80-85'),(0.85,0.90,'85-90')]:
    b=g[(g.p>=blo)&(g.p<bhi)]
    print(f'\n===== {lab} {bl} n={len(b)} hit={b.win.mean():.3f} p={b.p.mean():.3f} unique legs={b.leg_key.nunique()} unique player-event={b.groupby(["event_id","player"]).ngroups} events={b.event_id.nunique()} dates={b.d.nunique()}')
    # dedupe by leg_key keep last shown
    dd=b.sort_values('shown_at').drop_duplicates('leg_key',keep='last')
    print('dedup leg_key last: n',len(dd),'hit',round(dd.win.mean(),3),'p',round(dd.p.mean(),3))
    for k in [['league'],['league','selection'],['league','mkt'],['venue'],['page'],['league','is_prop'],['cal_eq_model'],['d']]:
        print(summ(b,k).to_string())
    print('venue_implied describe', b.venue_implied.describe().round(3).to_dict())
    print('fair describe', b.fair_prob.describe().round(3).to_dict())
