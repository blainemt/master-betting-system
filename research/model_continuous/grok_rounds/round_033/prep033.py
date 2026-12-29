#!/usr/bin/env python3
"""Round 033: adds per-game NO/YES counts. (from round 032 prep)
Round 032: rebuild round-021 markup per real fill + same-game concentration + same-player pair counts. Read-only inputs. Paper only."""
import json, collections, math
from pathlib import Path
import numpy as np, pandas as pd
H=Path(__file__).resolve().parent; MB=Path('/workspace/master-betting')
rows=[json.loads(l) for l in open(MB/'data/real_kalshi_combos.jsonl') if l.strip()]
def tk(r): return r.get('ticker') or r.get('market_ticker') or r.get('mve')
by=collections.defaultdict(list)
for r in rows:
    k=tk(r)
    if k and str(k).startswith('KXMVE'): by[k].append(r)
def num(x):
    try: x=float(x); return x if math.isfinite(x) else None
    except Exception: return None
out=[]; legs_out=[]
for k,rs in by.items():
    px=None; pa=None
    for r in rs:
        c=num(r.get('contracts')); cost=num(r.get('cost'))
        if c and cost and c>0: px=cost/c; break
    if px is None:
        for r in rs:
            fl=r.get('fills')
            if isinstance(fl,list) and fl:
                cnt=sum(num(f.get('count_fp')) or 0 for f in fl)
                if cnt>0: px=sum((num(f.get('count_fp')) or 0)*(num(f.get('yes_price_dollars')) or 0) for f in fl)/cnt; break
    if px is None:
        for r in rs:
            c=num(r.get('contracts')); s=num(r.get('stake'))
            if c and s: px=s/c; break
    if px is None or px<=0: continue
    best=None
    for r in rs:
        L=r.get('legs')
        if not isinstance(L,list) or not L: continue
        asks=[];ids=[]
        for l in L:
            if not isinstance(l,dict): asks=None; break
            a=None
            for key in ('side_ask','ask_at_place','ask','live_ask','yes_ask'):
                v=num(l.get(key))
                if v is not None and v>0: a=v/100 if v>1 else v; break
            t=l.get('market_ticker') or l.get('ticker') or (l.get('leg') or '').rsplit(':',1)[0]
            sd=l.get('side') or ((l.get('leg') or '').rsplit(':',1)[-1] if l.get('leg') else None)
            if a is None or not (0<a<1) or not t: asks=None; break
            asks.append(a); ids.append((t,str(sd).lower()))
        if asks: best=(asks,ids); break
    if not best: continue
    asks,ids=best
    t=next((r.get('ts_pt') or r.get('placed_at') or r.get('row_time') or r.get('slate_date') for r in rs if (r.get('ts_pt') or r.get('placed_at') or r.get('row_time') or r.get('slate_date'))),None)
    if not t:
        for (tt,_) in ids:
            p=tt.split('-')
            if len(p)>1 and len(p[1])>=7: t='20'+p[1][:2]+'-'+p[1][2:7]; break
    prod=float(np.prod(asks)); M=px/prod
    games=collections.Counter(tt.split('-')[1] if len(tt.split('-'))>1 else tt for tt,_ in ids)
    # players: player-prop series = ticker has >=4 parts and part 2 is a player code
    pl=[]
    for tt,sd in ids:
        p=tt.split('-'); s=p[0]
        isprop=len(p)>=4 and any(x in s for x in ['PTS','AST','REB','3PT','STL','BLK','GOAL','SOG','REC','RSHYDS','RECYDS','TD','PRA','STOCK','PASS','RRYDS','2D','PROT'])
        if isprop and 'TEAMTOTAL' not in s: pl.append((p[1],p[2]))
    pc=collections.Counter(pl)
    pairs=sum(v-1 for v in pc.values() if v>=2)            # excess legs on repeated players
    repplayers=sum(1 for v in pc.values() if v>=2)
    maxrep=max(pc.values()) if pc else 0
    # NHL PTS & AST both on same player, both NO
    nhl=collections.defaultdict(set)
    for tt,sd in ids:
        p=tt.split('-')
        if p[0] in ('KXNHLPTS','KXNHLAST') and len(p)>=4: nhl[p[2]].add((p[0],sd))
    nhlpairs=sum(1 for v in nhl.values() if any(a=='KXNHLPTS' for a,_ in v) and any(a=='KXNHLAST' for a,_ in v))
    nhlno=sum(1 for v in nhl.values() if ('KXNHLPTS','no') in v and ('KXNHLAST','no') in v)
    LG=collections.defaultdict(collections.Counter)
    for tt,sd in ids: LG[tt.split('-')[1] if len(tt.split('-'))>1 else tt][sd]+=1
    mg=max(games,key=lambda g:games[g]); mno=LG[mg]['no']; myes=LG[mg]['yes']; munk=games[mg]-mno-myes
    out.append(dict(maxg_no=mno,maxg_yes=myes,maxg_unk=munk,n_no=sum(sd=='no' for _,sd in ids),n_yes=sum(sd=='yes' for _,sd in ids),k=k,date=str(t)[:10],n=len(asks),prod=prod,px=px,M=M,ngames=len(games),maxgame=max(games.values()),
        maxnhlgame=max([v for g,v in games.items() for tt,_ in ids if False] or [0]),
        hasNHL=int(any(tt.startswith('KXNHL') for tt,_ in ids)),nNHL=sum(tt.startswith('KXNHL') for tt,_ in ids),
        nprops=len(pl),pairs=pairs,repplayers=repplayers,maxrep=maxrep,nhlpairs=nhlpairs,nhlno=nhlno))
d=pd.DataFrame(out)
ref=pd.read_csv(H.parent/'round_021'/'combos_markup.csv')
d=d[d.k.isin(set(ref.k))].reset_index(drop=True)
chk=d.merge(ref[['k','M','n']],on='k',suffixes=('','_ref'))
print('fills',len(d),'ref',len(ref),'| M matches ref:',bool(np.allclose(chk.M,chk.M_ref,rtol=1e-6)),'| n matches:',bool((chk.n==chk.n_ref).all()))
d.to_csv(H/'fills_sides.csv',index=False)
print('fills with >=1 repeated player',int((d.pairs>0).sum()),'of',len(d),'| repeated-player pairs total',int(d.pairs.sum()),'| max pairs in a fill',int(d.pairs.max()))
print('fills with NHL PTS+AST same player',int((d.nhlpairs>0).sum()),'| both NO',int((d.nhlno>0).sum()),'| fills with NHL legs',int(d.hasNHL.sum()))
print('maxgame side composition: fills with unk side in max game',int((d.maxg_unk>0).sum()),'| all-NO max game',int(((d.maxg_no==d.maxgame)).sum()),'| all-YES',int((d.maxg_yes==d.maxgame).sum()),'| mixed',int(((d.maxg_no>0)&(d.maxg_yes>0)).sum()))
print('pairs distribution',d.pairs.value_counts().sort_index().to_dict())
print('maxgame distribution',d.maxgame.value_counts().sort_index().to_dict())
print('corr(pairs, maxgame)',round(d[['pairs','maxgame']].corr().iloc[0,1],3),'corr(pairs, n)',round(d[['pairs','n']].corr().iloc[0,1],3))
ex=d[d.pairs>0]; print('among fills with pairs: NHL fills',int(ex.hasNHL.sum()),'maxgame median',ex.maxgame.median(),'legs median',ex.n.median())
