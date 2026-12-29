#!/usr/bin/env python3
"""Round 040 pregame total signal: last DraftKings NHL total captured before tip (data/game_lines.db, ESPN game captures), read-only.
TQ = line - devigged P(under). Lower = quieter expected game."""
import sqlite3, numpy as np, pandas as pd
from pathlib import Path
MB=Path('/workspace/master-betting')
def american_to_p(a):
    a=np.asarray(a,float); return np.where(a<0,-a/(-a+100),100/(a+100))
def load(GF):
    c=sqlite3.connect(f'file:{MB}/data/game_lines.db?mode=ro',uri=True)
    g=pd.read_sql("select l.event_key,e.source_event_id gid,l.line,l.over_price,l.under_price,l.fetched_at from game_lines l join game_events e using(event_key) where l.sport='NHL' and l.market='total' and l.game_date between '2026-10-20' and '2026-12-15'",c)
    g['gid']=g.gid.astype(str); g['ft']=pd.to_datetime(g.fetched_at,utc=True,errors='coerce')
    tip=GF[['gid','tipT']].copy(); tip['gid']=tip.gid.astype(str); tip['tipT']=pd.to_datetime(tip.tipT,utc=True)
    g=g.merge(tip,on='gid'); g=g[(g.ft<g.tipT)&g.over_price.notna()&g.under_price.notna()]
    g=g.sort_values('ft').groupby('gid').tail(1)
    po=american_to_p(g.over_price); pu=american_to_p(g.under_price); g['pu']=pu/(po+pu)
    g['TQ']=g.line-g.pu; g['age_h']=(g.tipT-g.ft).dt.total_seconds()/3600
    return g[['gid','line','pu','TQ','age_h']]
if __name__=='__main__':
    import sys; G=Path(__file__).resolve().parent.parent
    sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
    import sig028 as S
    t=load(S.GF); GF=S.GF.copy(); GF['gid']=GF.gid.astype(str)
    m=GF.merge(t,on='gid',how='left')
    print('games',len(GF),'with pregame total',int(m.TQ.notna().sum()),'| age_h median',round(t.age_h.median(),1),'p90',round(t.age_h.quantile(.9),1))
    print(t.line.value_counts().to_dict()); print(t.TQ.describe().round(3).to_dict())
    print('dates with >=4 eligible games', int((GF.groupby('date').size()>=4).sum()), 'of', GF.date.nunique())
