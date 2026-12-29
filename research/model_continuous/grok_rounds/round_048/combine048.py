#!/usr/bin/env python3
"""Round 048 scoring per PREREG.md."""
import sys, json, numpy as np, pandas as pd, collections
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent; O=H/'out'
sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S
P=S.P[S.P.date<='2026-12-14'].copy()
SEEDS=[4801,4802,4803,4804,4805]; NB=2000; SPLIT='2026-11-18'; L=[]; RES={}; CALLS={}
T={}; F={}
for m in ['ANCH10','ANCH10H','ANCHMIX']:
    for s in [48]+SEEDS: T[m,s]=pd.read_csv(O/f'tickets_{m}_{s}.csv'); F[m,s]=pd.read_csv(O/f'feas_{m}_{s}.csv')
def pct(x,q): x=np.asarray(x,float); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
def sel(t,b,band): return t[(t.build==b)&(t.band==band)]
def radj_g(s):
    g=s.groupby('date').agg(h=('hit','sum'),i=('imp','sum'))
    if len(g)==0 or g.i.sum()==0: return dict(R=np.nan,lo=np.nan,hi=np.nan,n=len(g),hits=0,hd=0),g
    I=np.random.default_rng(4845).integers(0,len(g),(NB,len(g))); bb=g.h.values[I].sum(1)/g.i.values[I].sum(1)
    return dict(R=float(g.h.sum()/g.i.sum()),lo=pct(bb,2.5),hi=pct(bb,97.5),n=len(g),hits=int(g.h.sum()),hd=int((g.h>0).sum())),g
def brate(m,s,b,band):
    f=F[m,s]; f=f[(f.build==b)&(f.band==band)]; return float(f.built.mean()) if len(f) else 0.0
def rbat(m,b,band,regime=None):
    t=T[m,48]; s=sel(t,b,band); s=s[s.date>SPLIT] if regime=='H2' else s
    r,g=radj_g(s); r['cell']=f'{m} {b}@{band}x'+(f' {regime}' if regime else ''); r['build']=brate(m,48,b,band)
    r['legs']=float(s.legs.median()) if len(s) else np.nan; r['maxgame']=float(s.maxgame.median()) if len(s) else np.nan
    r['empty']=bool(r['build']<0.10 or r['hd']<3)
    def cut(x,b,band): 
        s2=sel(x,b,band); return s2[s2.date>SPLIT] if regime=='H2' else s2
    if r['n']>0 and r['hits']>0:
        lo_=[(g.h.sum()-g.h[k])/(g.i.sum()-g.i[k]) for k in g.index if g.i.sum()-g.i[k]>0]; r['loso_min']=float(min(lo_)); sh=g.h/g.h.sum(); r['top_share']=float(sh.max()); r['top']=str(sh.idxmax())
        top2=list(sh.sort_values(ascending=False).index[:2]); r['wo2']=radj_g(s[~s.date.isin(top2)])[0]['R']
        r['h1']=radj_g(s[s.date<=SPLIT])[0]['R']; r['h2']=radj_g(s[s.date>SPLIT])[0]['R']
        r['seeds']=[radj_g(cut(T[m,x],b,band))[0]['R'] for x in SEEDS]
        r['seeds_wo2']=[]
    return r
def rfmt(r):
    s=f"{r['cell']}: R_adj {r['R']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}], {r['hits']} hits on {r['hd']} of {r['n']} dates, build {r['build']:.0%}, legs {r['legs']}, max/game {r['maxgame']}"
    if 'loso_min' in r: s+=f"; LOSO min {r['loso_min']:.2f}; top {r['top']} {r['top_share']:.0%}; w/o top 2 {r['wo2']:.2f}; halves {r['h1']:.2f}/{r['h2']:.2f}; seeds "+','.join(f'{x:.2f}' for x in r['seeds'])
    return s
def rcall(rs):
    if any(r['empty'] for r in rs): return 'EMPTY'
    if all(r['lo']>1 for r in rs):
        fl=[]
        for r in rs:
            if r['loso_min']<=1: fl.append('LOSO')
            if r['top_share']>0.5: fl.append('top date >50%')
            if not r['wo2']>1: fl.append('without top 2 dates')
            if not all(x>1 for x in r['seeds']): fl.append('seeds')
            if not (r['h1']>1 and r['h2']>1): fl.append('halves')
        fl=sorted(set(fl)); return 'SUPPORTED above implied (in-sample)' if not fl else 'FRAGILE (fails '+', '.join(fl)+')'
    if all(r['hi']<1 for r in rs): return 'REFUTED (below implied)'
    return 'INCONCLUSIVE'
L.append('## T1 L07 full battery, 6+ game slates')
for b,band in [('G2',50),('G2',100)]:
    rs={m:rbat(m,b,band) for m in ['ANCH10','ANCH10H','ANCHMIX']}
    for m,r in rs.items(): L.append(rfmt(r)); RES[r['cell']]=r
    CALLS[f'T1 {b}@{band}x']=rcall([rs['ANCH10'],rs['ANCH10H']])
L.append('## T2 second half Nov 19 - Dec 14, 6+ game slates')
for b,band in [('G2',50),('G2',100)]:
    for m in ['ANCH10','ANCH10H']:
        r=rbat(m,b,band,'H2'); L.append(rfmt(r)); RES[r['cell']]=r
    CALLS[f'T2 {b}@{band}x H2']=('point above 1' if RES[f'ANCH10 {b}@{band}x H2']['R']>1 else 'not above 1')+f"; ANCH10 {RES[f'ANCH10 {b}@{band}x H2']['R']:.2f} [{RES[f'ANCH10 {b}@{band}x H2']['lo']:.2f}, {RES[f'ANCH10 {b}@{band}x H2']['hi']:.2f}], ANCH10H {RES[f'ANCH10H {b}@{band}x H2']['R']:.2f} [{RES[f'ANCH10H {b}@{band}x H2']['lo']:.2f}, {RES[f'ANCH10H {b}@{band}x H2']['hi']:.2f}]"
L.append('## T3 upper bands, 6+ game slates')
for b,band in [('G3',250),('G3',500),('G4',1000)]:
    rs={m:rbat(m,b,band) for m in ['ANCH10','ANCH10H']}
    for m,r in rs.items(): L.append(rfmt(r)); RES[r['cell']]=r
    CALLS[f'T3 {b}@{band}x']=rcall([rs['ANCH10'],rs['ANCH10H']])
L.append('## T4 slope by fill content'); L.append((H/'mix_refit.txt').read_text().strip())
for b,band in [('G2',50),('G2',100)]:
    CALLS[f'T4 ANCHMIX {b}@{band}x']=f"R_adj {RES[f'ANCHMIX {b}@{band}x']['R']:.2f} [{RES[f'ANCHMIX {b}@{band}x']['lo']:.2f}, {RES[f'ANCHMIX {b}@{band}x']['hi']:.2f}] (vs ANCH10 {RES[f'ANCH10 {b}@{band}x']['R']:.2f})"
L.append('## Who missed (main seed, ANCH10 + ANCH10H tickets)')
GF=S.GF[['gid','goals']].drop_duplicates('gid')
t=pd.concat([T['ANCH10',48],T['ANCH10H',48]]); lost=t[t.hit==0]; kills=collections.Counter(); kb=collections.Counter()
for (b,band),grp in lost.groupby(['build','band']):
    for bs_ in grp.bust.fillna(''):
        for pk in bs_.split(';'):
            if pk: kb[((b,band),pk)]+=1
for d_,bs_ in zip(lost.date,lost.bust.fillna('')):
    for pk in bs_.split(';'):
        if pk: kills[(d_,pk)]+=1
P['pk']=P.gid.astype(str)+':'+P.pn
info=P.merge(GF,on='gid',how='left').groupby(['date','pk']).agg(title=('title',lambda x:' / '.join(sorted(set(x)))[:50]),team=('team','first'),opp=('opp','first'),ask=('no_ask','max'),role=('role','first'),goals=('goals','first'))
for (d_,pk),k in kills.most_common(12):
    i=info.loc[(d_,pk)]; L.append(f"{d_} {i.title} ({i.team} vs {i.opp}, {i.role}, ask {i.ask:.2f}, game goals {i.goals}): killed {k}")
for b,band in [('G2',100),('G3',500),('G4',1000)]:
    tops=sorted([(k,pk) for (c,pk),k in kb.items() if c==(b,band)],reverse=True)[:4]
    L.append(f"cell {b}@{band}x top killers (player-game keys): "+'; '.join(f"{pk} x{k}" for k,pk in tops))
L.append('## Calls'); [L.append(f'{k}: {v}') for k,v in CALLS.items()]
txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n')
def clean(o):
    if isinstance(o,dict): return {str(k):clean(v) for k,v in o.items()}
    if isinstance(o,(list,tuple)): return [clean(v) for v in o]
    if isinstance(o,(np.floating,float)): return None if not np.isfinite(o) else float(o)
    if isinstance(o,np.integer): return int(o)
    if isinstance(o,np.bool_): return bool(o)
    return o
json.dump(clean({'calls':CALLS,'res':RES}),open(H/'results.json','w'),indent=1)
