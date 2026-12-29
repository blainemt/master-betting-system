#!/usr/bin/env python3
"""Round 051 scoring per PREREG.md (reuses round 049/050 tickets)."""
import sys, json, numpy as np, pandas as pd, collections
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent; O49=G/'round_049'/'out'; O50=G/'round_050'/'out'
sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S
from scipy.stats import spearmanr
P=S.P[S.P.date<='2026-12-14'].copy(); NG=P.groupby('date').gid.nunique().to_dict()
SG=S.GF.dropna(subset=['goals']).groupby('date').goals.mean().to_dict()
SPLIT='2026-11-18'; NB=2000; L=[]; RES={}; CALLS={}
def pct(x,q): x=np.asarray(x,float); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
def radj(s):
    g=s.groupby('date').agg(h=('hit','sum'),i=('imp','sum'))
    if len(g)==0 or g.i.sum()==0: return dict(R=np.nan,lo=np.nan,hi=np.nan,n=len(g),hits=0,hd=0),g
    I=np.random.default_rng(5145).integers(0,len(g),(NB,len(g))); bb=g.h.values[I].sum(1)/g.i.values[I].sum(1)
    return dict(R=float(g.h.sum()/g.i.sum()),lo=pct(bb,2.5),hi=pct(bb,97.5),n=len(g),hits=int(g.h.sum()),hd=int((g.h>0).sum())),g
def cell(t,b,band): return t[(t.build==b)&(t.band==band)] if 'build' in t.columns else t
BIG=sorted(d for d,n in NG.items() if n>=6)
# T1
L.append('## T1 first-half near-zero, 2-game 50x, 6+ game slates (round 050 tickets)')
P['ex']=(1-P.y)-(1-P.no_ask); P['wk']=pd.to_datetime(P.date).dt.to_period('W').astype(str)
for m in ['ANCH10','ANCH10H']:
    t=pd.read_csv(O50/f'tickets_{m}_50.csv'); t['wk']=pd.to_datetime(t.date).dt.to_period('W').astype(str)
    rows=[]
    for w,g in t.groupby('wk'):
        ds=sorted(g.date.unique()); goals=np.nanmean([SG.get(d,np.nan) for d in ds]); ex=P[P.wk==w].ex.mean()
        r=radj(g)[0]; per=[radj(pd.read_csv(O50/f'tickets_{m}_{x}.csv').pipe(lambda q:q[q.date.isin(ds)]))[0]['R'] for x in [5001,5002,5003,5004,5005]]
        rows.append(f"{w[:10]} ({'H1' if ds[-1]<=SPLIT else ('H2' if ds[0]>SPLIT else 'split')}, {len(ds)} dates): {r['hits']} hits, R_adj {r['R']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}], seeds {min(per):.2f}–{max(per):.2f}; mean slate goals {goals:.2f}; leg excess {ex:+.3f}")
    L.append(f"{m}:"); L+=['  '+x for x in rows]
    h1=t[t.date<=SPLIT]; g=h1.groupby('date').agg(h=('hit','sum'),i=('imp','sum')); g['goals']=[SG.get(d,np.nan) for d in g.index]; g['R']=g.h/g.i
    gg=g.dropna(subset=['goals']); rho=spearmanr(gg.goals,gg.R).statistic if gg.R.nunique()>1 else np.nan
    L.append(f"  first half per-date: "+'; '.join(f"{d} {r.goals:.2f}g {int(r.h)} hits R {r.R:.2f}" for d,r in gg.sort_values('goals').iterrows())+f"; Spearman goals vs per-date R {rho:+.2f}")
    RES[f'T1 {m}']=dict(rho=rho)
# T2
L.append('## T2 random 20-draw cap per date, all dates, 6+ game slates (round 049 tickets)')
CELLS=[('G2',50),('G2',100),('G2',250),('G3',100),('G3',250),('G3',500),('G4',1000)]
for m in ['ANCH10','ANCH10H']:
    t=pd.read_csv(O49/f'tickets_{m}_49.csv')
    for b,band in CELLS:
        s=cell(t,b,band); un,gu=radj(s)
        vals=[]
        for c in range(20):
            rng=np.random.default_rng(8000+c); parts=[g.sample(min(20,len(g)),random_state=int(rng.integers(1e9))) for _,g in s.groupby('date')]
            vals.append(radj(pd.concat(parts))[0]['R'] if parts else np.nan)
        d12=float(gu.loc['2026-12-12','h']/gu.h.sum()) if '2026-12-12' in gu.index and gu.h.sum()>0 else 0.0
        top2=list((gu.h/gu.h.sum()).sort_values(ascending=False).index[:2]) if gu.h.sum()>0 else []
        w2=radj(s[~s.date.isin(top2)])[0]['R']; h2=radj(s[s.date>SPLIT])[0]['R']; h1=radj(s[s.date<=SPLIT])[0]['R']
        L.append(f"{m} {b}@{band}x: uncapped {un['R']:.2f} [{un['lo']:.2f}, {un['hi']:.2f}], {un['hits']} hits on {un['hd']} of {un['n']} dates; random-cap mean {np.nanmean(vals):.2f} ({np.nanmin(vals):.2f}–{np.nanmax(vals):.2f}), caps > 1: {sum(1 for v in vals if v>1)}/20; Dec 12 share of hits {d12:.0%}; w/o top 2 {w2:.2f}; halves {h1:.2f}/{h2:.2f}")
        RES[f'T2 {m} {b} {band}']=dict(un=un,mean=float(np.nanmean(vals)),d12=d12,wo2=w2)
# T3
L.append('## T3 per-date R_adj vs slate goals (outcome check), ANCH10, 6+ game slates (round 049 tickets)')
t=pd.read_csv(O49/'tickets_ANCH10_49.csv')
for b,band in CELLS:
    s=cell(t,b,band); out=[]
    for lab,ss in [('all',s),('H1',s[s.date<=SPLIT]),('H2',s[s.date>SPLIT])]:
        g=ss.groupby('date').agg(h=('hit','sum'),i=('imp','sum')); g['R']=g.h/g.i; g['goals']=[SG.get(d,np.nan) for d in g.index]; g=g.dropna(subset=['goals'])
        rho=spearmanr(g.goals,g.R).statistic if len(g)>3 and g.R.nunique()>1 else np.nan
        gs=g.sort_values('goals'); half=len(gs)//2
        lo=radj(ss[ss.date.isin(gs.index[:half])])[0]['R']; hi=radj(ss[ss.date.isin(gs.index[-half:])])[0]['R']
        out.append(f"{lab}: rho {rho:+.2f} ({len(g)} dates, {int(g.h.sum())} hits); lowest-scoring half R {lo:.2f}, highest-scoring half R {hi:.2f}")
    L.append(f"{b}@{band}x: "+' | '.join(out))
# Who missed
L.append('## Who missed (round 050 T3 main seed, 2-game 50x, first half; round 049 4-game 1000x all dates)')
GF=S.GF[['gid','goals']].drop_duplicates('gid'); P['pk']=P.gid.astype(str)+':'+P.pn
info=P.merge(GF,on='gid',how='left').groupby(['date','pk']).agg(title=('title',lambda x:' / '.join(sorted(set(x)))[:50]),team=('team','first'),opp=('opp','first'),ask=('no_ask','max'),role=('role','first'),goals=('goals','first'))
for lab,tt in [('2g 50x first half',pd.concat([pd.read_csv(O50/f'tickets_{m}_50.csv') for m in ['ANCH10','ANCH10H']]).pipe(lambda q:q[q.date<=SPLIT])),('4g 1000x all dates',pd.concat([pd.read_csv(O49/f'tickets_{m}_49.csv') for m in ['ANCH10','ANCH10H']]).pipe(lambda q:cell(q,'G4',1000)))]:
    lost=tt[tt.hit==0]; k=collections.Counter()
    for d_,bs in zip(lost.date,lost.bust.fillna('')):
        for pk in bs.split(';'):
            if pk: k[(d_,pk)]+=1
    L.append(f"{lab}:")
    for (d_,pk),c in k.most_common(8):
        i=info.loc[(d_,pk)]; L.append(f"  {d_} {i.title} ({i.team} vs {i.opp}, {i.role}, ask {i.ask:.2f}, game goals {i.goals}): killed {c}")
txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n')
