#!/usr/bin/env python3
"""Round 060 scoring (frozen by PREREG.md, commit 80c93e8f8). Usage: run_r060.py [--heldout FROM TO] (held-out mode reads quotes for those dates)."""
import json, sys, numpy as np, pandas as pd
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
H=Path(__file__).resolve().parent; ET=ZoneInfo('America/New_York')
NEWF={'KXNBAREB':'NBA_REB','KXNBAAST':'NBA_AST','KXNBASTL':'NBA_STL','KXNBABLK':'NBA_BLK','KXNBAPRA':'NBA_PRA'}
OLDF={'KXNBAPTS':'NBA_PTS','KXNBA3PT':'NBA_3PT'}
rows=[]
for s,f in NEWF.items():
    for l in open(H/f'quotes_{s}.jsonl'): r=json.loads(l); r['fam']=f; r['src']='r060'; rows.append(r)
for s,f in OLDF.items():
    for l in open(H.parent/'round_017'/f'quotes_{s}.jsonl'):
        r=json.loads(l)
        if r.get('season_type')!=2 or r.get('win')!='3h': continue
        r['fam']=f; r['src']='r017'; r['player']=r['ticker'].rsplit('-',2)[1]; rows.append(r)
    p=H/f'quotes_{s}.jsonl'
    if p.exists():
        for l in open(p): r=json.loads(l); r['fam']=f; r['src']='r060'; rows.append(r)
raw=pd.DataFrame(rows)
raw['tipd']=pd.to_datetime(raw.tip,utc=True)
raw['date']=raw.tipd.dt.tz_convert(ET).dt.strftime('%Y-%m-%d')
raw=raw.drop_duplicates('ticker',keep='last')
cnt={'rows':len(raw)}
cnt['scalar_or_other']=int((~raw.result.isin(['yes','no'])).sum()); raw=raw[raw.result.isin(['yes','no'])]
cnt['no_candle_3h']=int(raw.c_ts.isna().sum()); raw=raw[raw.c_ts.notna()]
cnt['no_NO_offer']=int((~(raw.yb>0)).sum()); raw=raw[raw.yb>0]
raw['no_ask']=1-raw.yb; raw['no_bid']=1-raw.ya; raw['no_mid']=(raw.no_ask+raw.no_bid)/2
raw['y']=(raw.result=='no').astype(int)
raw['age_h']=(raw.tipd.map(lambda x:x.timestamp())-300-raw.c_ts)/3600  # bugfix 1st run: int64 cast unit was not ns
raw['r']=raw.y-raw.no_ask; raw['rm']=raw.y-raw.no_mid
mode='exposed'
if len(sys.argv)>1 and sys.argv[1]=='--heldout':
    mode='heldout'; d0,d1=sys.argv[2],sys.argv[3]; df=raw[(raw.date>=d0)&(raw.date<=d1)]
else:
    df=raw[raw.date<='2026-12-14']; post=raw[raw.date=='2026-12-15']
L=[f'mode {mode}; counts {cnt}']
B=4000
def boot(sub,col,cl,seed=60):
    u,c=np.unique(sub[cl].values,return_inverse=True); G=len(u)
    W=np.random.default_rng(seed).multinomial(G,np.full(G,1/G),size=B)
    n=np.bincount(c,minlength=G); s=np.bincount(c,weights=sub[col].values,minlength=G)
    rep=(W@s)/np.maximum(W@n,1)
    return sub[col].mean(),np.percentile(rep,2.5),np.percentile(rep,97.5)
F=lambda t:f'{t[0]*100:+.2f} [{t[1]*100:+.2f}, {t[2]*100:+.2f}]'
FAMS=['NBA_REB','NBA_AST','NBA_STL','NBA_BLK','NBA_PRA','NBA_PTS','NBA_3PT']
RES={}
def table(coh,title):
    L.append(f'\n=== {title}: {len(coh)} legs, {coh.gid.nunique()} games, {coh.date.nunique()} dates')
    if len(coh)==0: return
    L.append('quote age h: med %.3f p90 %.3f >1h %.1f%%'%(coh.age_h.median(),coh.age_h.quantile(.9),(coh.age_h>1).mean()*100))
    L.append('| group | legs | games | dates | hit | NO ask | y-ask pp game CI | y-ask pp date CI | y-mid pp game CI |'); L.append('|---|---|---|---|---|---|---|---|---|')
    groups=[(f,coh[coh.fam==f]) for f in FAMS]+[('NEW(5)',coh[coh.fam.isin(FAMS[:5])]),('ALL(7)',coh)]
    for g,sub in groups:
        if len(sub)<5: L.append(f'| {g} | {len(sub)} | too few |'); continue
        a=boot(sub,'r','gid'); d=boot(sub,'r','date') if sub.date.nunique()>1 else (sub.r.mean(),np.nan,np.nan); m=boot(sub,'rm','gid')
        RES[(title,g)]=dict(n=len(sub),games=int(sub.gid.nunique()),dates=int(sub.date.nunique()),hit=sub.y.mean(),ask=sub.no_ask.mean(),r_game=a,r_date=d,rm_game=m)
        L.append(f'| {g} | {len(sub)} | {sub.gid.nunique()} | {sub.date.nunique()} | {sub.y.mean():.4f} | {sub.no_ask.mean():.4f} | {F(a)} | {F(d)} | {F(m)} |')
def call(t):
    _,gl,gu=t['r_game']; _,dl,du=t['r_date']
    if gl>0 and dl>0: return 'NO UNDERPRICED (SUPPORTED+)'
    if gu<0 and du<0: return 'NO OVERPRICED (SUPPORTED-)'
    if gl>=-0.01 and gu<=0.01: return 'FAIR'
    return 'INCONCLUSIVE'
P=df[(df.no_ask>=.85)&(df.no_ask<=.97)]
table(P,'PRIMARY .85-.97')
for g in ['NEW(5)','ALL(7)']:
    if ('PRIMARY .85-.97',g) in RES: L.append(f'CALL {g}: {call(RES[("PRIMARY .85-.97",g)])}')
L.append('\nband x family y-ask pp (legs; hit; ask)')
for b0,b1 in [(.85,.90),(.90,.95),(.95,.9701)]:
    cells=[]
    for f in FAMS+['ALL']:
        s=P[(P.no_ask>=b0)&(P.no_ask<b1)&((P.fam==f) if f!='ALL' else True)]
        cells.append(f'{s.r.mean()*100:+.2f} ({len(s)}; {s.y.mean():.3f}; {s.no_ask.mean():.3f})' if len(s) else '-')
    L.append(f'{b0:.2f}-{b1:.2f}: '+' | '.join(f'{f} {c}' for f,c in zip(FAMS+['ALL'],cells)))
table(df[(df.no_ask>.97)&(df.no_ask<=.995)],'SECONDARY .97-.995')
table(P[P.age_h<=1],'SENS age<=1h')
ds=sorted(P.date.unique())
if len(ds)>3:
    h=ds[len(ds)//2]; table(P[P.date<h],f'SENS first half <{h}'); table(P[P.date>=h],f'SENS second half >={h}')
    for mo in sorted(set(d[:7] for d in ds)): table(P[P.date.str[:7]!=mo],f'SENS leave out {mo}')
# H3 tickets
def tickets(coh,K,n=500,seed=60):
    rng=np.random.default_rng(seed); per={}
    for d,g in coh.groupby('date'):
        # one rung per player per family-free: no player twice
        g=g.reset_index(drop=True); pl=g.player.values
        if len(set(pl))<K: continue
        hits=[];prods=[]
        for _ in range(n):
            idx=rng.permutation(len(g)); seen=set(); pick=[]
            for i in idx:
                if pl[i] in seen: continue
                seen.add(pl[i]); pick.append(i)
                if len(pick)==K: break
            hits.append(g.y.values[pick].all()); prods.append(np.prod(g.no_ask.values[pick]))
        per[d]=(np.mean(hits),np.mean(prods))
    return per
L.append('\n=== H3 tickets (primary pool, no player twice, 500/date)')
for K in (8,12):
    per=tickets(P,K)
    if len(per)<2: L.append(f'K={K}: {len(per)} dates'); continue
    dd=list(per); h=np.array([per[d][0] for d in dd]); p=np.array([per[d][1] for d in dd])
    rng=np.random.default_rng(60); reps=[]
    for _ in range(B):
        i=rng.integers(0,len(dd),len(dd)); reps.append(h[i].sum()/p[i].sum())
    L.append(f'K={K}: {len(dd)} dates, all-hit {h.mean():.4f} vs ask-product {p.mean():.4f}, ratio {h.sum()/p.sum():.3f} [{np.percentile(reps,2.5):.3f}, {np.percentile(reps,97.5):.3f}]')
if mode=='exposed':
    table(post[(post.no_ask>=.85)&(post.no_ask<=.97)],'POST-IDEA Dec 15 (descriptive, not held-out)')
out=H/('results.txt' if mode=='exposed' else f'heldout_{sys.argv[2]}_{sys.argv[3]}.txt')
open(out,'w').write('\n'.join(L)+'\n'); print('\n'.join(L))
json.dump({f'{k[0]}|{k[1]}':v for k,v in RES.items()},open(out.with_suffix('.json'),'w'),default=float,indent=1)
