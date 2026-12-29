import pandas as pd, numpy as np, re, unicodedata
def norm_name(s):
    s=unicodedata.normalize("NFKD",str(s)).encode("ascii","ignore").decode().lower()
    s=re.sub(r"[^a-z ]"," ",s); s=re.sub(r"\b(jr|sr|ii|iii|iv|v)\b"," ",s)
    return " ".join([t for t in s.split() if t])
box=pd.read_parquet('research/model_researcher/mr89_nba_minutes_floor_gate_2026-12-26/nba_box_minutes.parquet')
box=box[~box.dnp & (box['min']>0)].copy()
box['ts']=pd.to_datetime(box.game_utc,utc=True)
box=box.sort_values('ts')
df=pd.read_parquet('research/model_researcher/mr89_nba_minutes_floor_gate_2026-12-26/picklog_raw.parquet')
df['d']=df.start_utc_pt
df['st']=pd.to_datetime(df.start_utc,utc=True,errors='coerce')
df['pk']=df.player.map(norm_name)
# ET slate date
df['et']=df.st.dt.tz_convert('America/New_York').dt.date.astype(str)
g=df[(df.league=='nba')&(df.d>='2026-11-26')&(df.d<='2026-12-25')&df.result.isin(['win','loss'])&df.p.notna()].copy()
feat={}
byk={k:v for k,v in box.groupby('pk')}
def f(pk,st):
    key=(pk,st)
    if key in feat: return feat[key]
    v=byk.get(pk)
    out=(np.nan,)*5
    if v is not None and pd.notna(st):
        prev=v[v.ts<st-pd.Timedelta(hours=3)]
        prev=prev[prev.slate_date < st.tz_convert('America/New_York').strftime('%Y-%m-%d')]
        l5=prev.tail(5)
        if len(l5)>=3:
            out=(l5['min'].min(), l5['min'].mean(), np.percentile(l5['min'],10), l5.starter.mean(), len(l5))
    feat[key]=out; return out
F=[f(p,s) for p,s in zip(g.pk,g.st)]
g[['l5_min','l5_mean','l5_p10','l5_start_rate','l5_n']]=pd.DataFrame(F,index=g.index)
g['win']=(g.result=='win').astype(int)
print('match rate', g.l5_min.notna().mean().round(3), 'unmatched players', sorted(g[g.l5_min.isna()].player.unique())[:30])
g['role']=np.where(g.l5_start_rate>=0.6,'starter',np.where(g.l5_start_rate.isna(),'unk','bench'))
g['l5min_bin']=pd.cut(g.l5_min,[-1,10,18,24,60])
pd.set_option('display.width',250); pd.set_option('display.max_rows',300)
for lo,lab in [('2026-12-19','7d'),('2026-11-26','30d')]:
  for blo,bhi in [(0.8,0.85),(0.85,0.9)]:
    b=g[(g.d>=lo)&(g.p>=blo)&(g.p<bhi)]
    dd=b.sort_values('shown_at').drop_duplicates('leg_key',keep='last')
    print(f'\n== {lab} {blo}-{bhi} rows {len(b)} hit {b.win.mean():.3f} p {b.p.mean():.3f} | dedup {len(dd)} hit {dd.win.mean():.3f}')
    for k in [['venue','role'],['venue','l5min_bin'],['selection','market']]:
        print(b.groupby(k,observed=True).agg(n=('win','size'),hit=('win','mean'),p=('p','mean'),fair=('fair_prob','mean'),legs=('leg_key','nunique')).round(3).to_string())
        print(' dedup:',dd.groupby(k,observed=True).agg(n=('win','size'),hit=('win','mean'),p=('p','mean')).round(3).to_dict('index'))
g.to_parquet('research/model_researcher/mr89_nba_minutes_floor_gate_2026-12-26/picklog_nba_minutes.parquet')
