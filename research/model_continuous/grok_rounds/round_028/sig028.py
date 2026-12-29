#!/usr/bin/env python3
"""Round 028 game-level flags: non-usual DFO g1 (by capture source) and back-to-back, per eligible NHL game. Read-only inputs. Paper only."""
import importlib.util, sys, numpy as np, pandas as pd
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent
sys.path.insert(0,str(G/'round_027'))
import sig027 as S27
r26=S27.r26; src=S27.src; capsrc=S27.capsrc; ge=S27.ge; TG=S27.TG; first=S27.first
P=S27.PF[S27.PF.elig].copy(); P['y']=P.y.astype(int)
GI=r26.GI[r26.GI.gid.isin(r26.EG)].copy()
GI=GI.merge(ge[['gid','gd','home','away']].rename(columns={'home':'h2','away':'a2'}),on='gid',how='left')
GI['home']=GI.home.fillna(GI.h2); GI['away']=GI.away.fillna(GI.a2)
# per team g1 history: modal g1 over PRIOR captures (>=3)
g1=src[(src.grp=='g')&(src.pos=='g1')][['team','cap','pn']].drop_duplicates(['team','cap']).sort_values('cap')
rows=[]
for tm,gg in g1.groupby('team'):
    seen=[]
    for r in gg.itertuples():
        usual=pd.Series(seen).mode().iloc[0] if len(seen)>=3 else None
        rows.append((tm,r.cap,r.pn,usual)); seen.append(r.pn)
G1=pd.DataFrame(rows,columns=['team','gcap','g1','usual']).merge(capsrc.rename(columns={'cap':'gcap'})[['team','gcap','proj']],on=['team','gcap'],how='left').sort_values('gcap')
def team_flags(tm,tip,gd):
    s=G1[(G1.team==tm)&(G1.gcap<tip)&(G1.gcap>=tip-pd.Timedelta('3D'))]
    if len(s)==0: gf=('UNK',None,False)
    else:
        x=s.iloc[-1]; fl='UNK' if x.usual is None else ('BK' if x.g1!=x.usual else 'US')
        sameday=(x.gcap.tz_convert('America/New_York').date()==gd.date()) if pd.notna(gd) else False
        gf=(fl,'PROJ' if x.proj else 'LAST',bool(sameday))
    b2b='UNK' if pd.isna(gd) or gd<=first else ('B2B' if (tm,gd-pd.Timedelta('1D')) in TG else 'REST')
    return gf+(b2b,)
out=[]
for r in GI.itertuples():
    fh=team_flags(r.home,r.tipT,r.gd); fa=team_flags(r.away,r.tipT,r.gd)
    out.append(dict(gid=r.gid,hg=fh[0],hsrc=fh[1],hsd=fh[2],hb=fh[3],ag=fa[0],asrc=fa[1],asd=fa[2],ab=fa[3]))
GF=GI.merge(pd.DataFrame(out),on='gid')
def anyf(r,src_=None,sameday=False):
    vals=[]
    for g,s,sd in ((r.hg,r.hsrc,r.hsd),(r.ag,r.asrc,r.asd)):
        if g=='UNK' or (src_ and s!=src_) or (sameday and not sd): vals.append(None)
        else: vals.append(g=='BK')
    if any(v is True for v in vals): return 1
    if all(v is False for v in vals): return 0
    return np.nan
GF['BK']=[anyf(r) for r in GF.itertuples()]
GF['BK_PROJ']=[anyf(r,'PROJ') for r in GF.itertuples()]
GF['BK_LAST']=[anyf(r,'LAST') for r in GF.itertuples()]
GF['BK_SD']=[anyf(r,sameday=True) for r in GF.itertuples()]
GF['B2B']=[np.nan if 'UNK' in (r.hb,r.ab) else float('B2B' in (r.hb,r.ab)) for r in GF.itertuples()]
GF['SEL']=[1.0 if (r.BK==1 or r.B2B==1) else (0.0 if (r.BK==0 and r.B2B==0) else np.nan) for r in GF.itertuples()]
GF['period']=np.where(GF.date<'2026-12-01','OctNov','Dec')
