#!/usr/bin/env python3
"""Round 020: game-stacked NO tickets at 50/100/250/500/1000x bands; builds SA, SM1, SX, SL2; plus rollover sims. See PREREG.md."""
import numpy as np, pandas as pd, math
from pathlib import Path
H=Path(__file__).resolve().parent
d=pd.read_csv(H.parent/'round_017'/'rows_exposed.csv')
d['k']=pd.to_numeric(d.k,errors='coerce')
d=d[(d.no_ask>=.80)&(d.no_ask<=.97)&(d.age_h<=3)].copy()
d['player']=d.ticker.str.rsplit('-',n=1).str[0]
d['dist']=(d.no_ask-.88).abs()
d=d.sort_values(['dist','k'],ascending=[True,False]).drop_duplicates(['series','player'])
d['A']=((d.series=='KXNBAPTS')&(d.k>=20))|((d.series=='KXNBA3PT')&(d.k>=3))|((d.series=='KXNHLPTS')&(d.k>=2))
d['S']=d.series=='KXNHLAST'
d['L']=((d.series=='KXNBAPTS')&(d.k<=15))|((d.series=='KXNBA3PT')&(d.k.isin([1,2])))|((d.series=='KXNHLPTS')&(d.k==1))
rng=np.random.default_rng(20); NDRAW=200; TRIES=30
BANDS={50:(40,60),100:(80,125),250:(200,320),500:(400,640),1000:(800,1280)}
def build_once(ask,y,lo,hi,f_ask=None,f_y=None):
    lp=0.0; hit=1; n=0; nf=0; llo=math.log(lo); lhi=math.log(hi)
    order=rng.permutation(len(ask)); ptr=0
    if f_ask is not None: fo=rng.permutation(len(f_ask)); fp=0
    while True:
        if f_ask is not None and fp<len(f_ask) and (nf<0.25*(n+1) or ptr>=len(order)):
            a=f_ask[fo[fp]]; yy=f_y[fo[fp]]; fp+=1; nf+=1
        else:
            if ptr>=len(order): return None
            a=ask[order[ptr]]; yy=y[order[ptr]]; ptr+=1
        n+=1; lp-=math.log(a); hit*=int(yy)
        if lp>=llo: return None if lp>lhi else (hit,math.exp(-lp),n)
rows=[]; feas=[]
for date,g in d.groupby('date'):
    games=g.gid.unique()
    G={gid:(gg.no_ask.values,gg.y.values.astype(int),gg.A.values,gg.S.values,gg.L.values) for gid,gg in g.groupby('gid')}
    for di in range(NDRAW):
        ng=min(int(rng.integers(1,4)),len(games)); sel=rng.choice(games,ng,replace=False)
        ask=np.concatenate([G[x][0] for x in sel]); y=np.concatenate([G[x][1] for x in sel])
        Am=np.concatenate([G[x][2] for x in sel]); Sm=np.concatenate([G[x][3] for x in sel]); Lm=np.concatenate([G[x][4] for x in sel])
        U=Am|Sm
        pools={'SA':(ask[Am],y[Am],None,None),'SM1':(ask[U],y[U],None,None),'SX':(ask,y,None,None),
               'SL2':(ask[Am],y[Am],ask[Lm],y[Lm]) if Lm.any() else None}
        for b,p in pools.items():
            if p is None: continue
            maxm=math.exp(-np.log(np.concatenate([p[0]]+([p[2]] if p[2] is not None else []))).sum())
            for band,(lo,hi) in BANDS.items():
                ok=maxm>=lo; t=None
                if ok:
                    for _ in range(TRIES):
                        t=build_once(p[0],p[1],lo,hi,p[2],p[3])
                        if t is not None: break
                feas.append((date,di,ng,b,band,ok,t is not None))
                if t is not None: rows.append((date,di,ng,b,band,t[0],t[1],t[2]))
t=pd.DataFrame(rows,columns=['date','draw','ngames','build','band','hit','imp','legs'])
F=pd.DataFrame(feas,columns=['date','draw','ngames','build','band','feasible','built'])
t.to_csv(H/'tickets.csv',index=False)
dates=np.array(sorted(d.date.unique()))
L=[f'legs {len(d)}; A {int(d.A.sum())} S {int(d.S.sum())} L {int(d.L.sum())}; slates {len(dates)}; draws {F.groupby(["date","draw"]).ngroups}']
L.append('## Feasibility (share of draws) by build/band and games in stack')
for b in ['SA','SM1','SX','SL2']:
    for band in BANDS:
        f=F[(F.build==b)&(F.band==band)]
        parts=' '.join(f'{ng}g feas {f[f.ngames==ng].feasible.mean():.2f}/built {f[f.ngames==ng].built.mean():.2f}' for ng in [1,2,3])
        L.append(f'{b} {band}x: feasible {f.feasible.mean():.3f} built {f.built.mean():.3f} | {parts}')
def boot_ratio(s,B=4000):
    agg=s.groupby('date').agg(h=('hit','sum'),i=('imp','sum')).reindex(dates).fillna(0).values; v=[]
    for _ in range(B):
        a=agg[rng.integers(0,len(dates),len(dates))].sum(0)
        if a[1]>0: v.append(a[0]/a[1])
    return np.percentile(v,[2.5,97.5])
def boot_pnl(s,B=4000):
    s=s.assign(p=s.hit/s.imp-1); agg=s.groupby('date').agg(p=('p','sum'),n=('p','size')).reindex(dates).fillna(0).values; v=[]
    for _ in range(B):
        a=agg[rng.integers(0,len(dates),len(dates))].sum(0)
        if a[1]>0: v.append(a[0]/a[1])
    return np.percentile(v,[2.5,97.5])
L.append('## Tickets')
L.append('| build | band | tickets | slates | legs | games | hits | hit | implied | hit/imp [CI] | $1 P&L [CI] | h/i 1st | 2nd | slates with >=1 hit |')
L.append('|---|---|---|---|---|---|---|---|---|---|---|---|---|---|')
for b in ['SA','SM1','SX','SL2']:
    for band in BANDS:
        s=t[(t.build==b)&(t.band==band)]
        if len(s)==0: L.append(f'| {b} | {band} | 0 |'); continue
        lo,hi=boot_ratio(s); plo,phi=boot_pnl(s)
        e=s[s.date<='2026-11-10']; l=s[s.date>'2026-11-10']
        r1=e.hit.sum()/e.imp.sum() if len(e) else float('nan'); r2=l.hit.sum()/l.imp.sum() if len(l) else float('nan')
        sh=s.groupby('date').hit.max().sum()
        L.append(f'| {b} | {band} | {len(s)} | {s.date.nunique()} | {s.legs.mean():.1f} | {s.ngames.mean():.2f} | {int(s.hit.sum())} | {s.hit.mean():.5f} | {s.imp.mean():.5f} | {s.hit.sum()/s.imp.sum():.3f} [{lo:.3f}, {hi:.3f}] | {(s.hit/s.imp-1).mean():+.3f} [{plo:+.3f}, {phi:+.3f}] | {r1:.3f} | {r2:.3f} | {int(sh)} |')
L.append('## Paired hit differences (same draw)')
for band in BANDS:
    W=t[t.band==band].pivot_table(index=['date','draw'],columns='build',values='hit').reset_index()
    for b2 in ['SL2','SM1']:
        if b2 not in W or 'SA' not in W: continue
        w=W.dropna(subset=['SA',b2]); w=w.assign(dd=w.SA-w[b2])
        agg=w.groupby('date').agg(s=('dd','sum'),n=('dd','size')).reindex(dates).fillna(0).values; v=[]
        for _ in range(4000):
            a=agg[rng.integers(0,len(dates),len(dates))].sum(0)
            if a[1]>0: v.append(a[0]/a[1])
        lo,hi=np.percentile(v,[2.5,97.5])
        L.append(f'{band}x SA-{b2}: {w.SA.mean():.4f} vs {w[b2].mean():.4f} = {w.dd.mean()*100:+.2f}pp [{lo*100:+.2f}, {hi*100:+.2f}] pairs {len(w)}')
# Rollover
NS=2000
def slate_lists(b,band):
    s=t[(t.build==b)&(t.band==band)]
    return {dt:(g.hit.values,g.imp.values) for dt,g in s.groupby('date')}
def pick(lst,dt):
    h,i=lst[dt]; j=rng.integers(0,len(h)); return h[j],i[j]
def dd(cum):
    c=np.concatenate([[0],cum]); return float(np.max(np.maximum.accumulate(c)-c))
L.append('## Rollover (ticket-choice percentiles over 2000 sims: median [2.5, 97.5]; dollars)')
for b in ['SA','SM1']:
    LS={band:slate_lists(b,band) for band in BANDS}
    def summ(name,res):
        a=np.array(res)
        q=lambda k: np.percentile(a[:,k],[50,2.5,97.5])
        f=lambda x: f'{x[0]:.1f} [{x[1]:.1f}, {x[2]:.1f}]'
        L.append(f'{b} {name}: out-of-pocket {f(q(0))} | ending $ {f(q(1))} | net {f(q(2))} | max drawdown {f(q(3))} | step1 hit chains {f(q(4))} | step2 hit chains {f(q(5))}')
    for band in BANDS:
        res=[]
        for _ in range(NS):
            out=0;end=0;cum=np.zeros(len(dates));hits=0
            for k,dt in enumerate(dates):
                if dt not in LS[band]: continue
                h,i=pick(LS[band],dt); out+=1; cum[k]-=1
                if h: end+=1/i; cum[k]+=1/i; hits+=1
            res.append((out,end,end-out,dd(np.cumsum(cum)),hits,0))
        summ(f'FLAT_{band}',res)
    for band in BANDS:
        res=[]
        for _ in range(NS):
            out=0;end=0;cum=np.zeros(len(dates));h1=0;h2=0
            for k,dt in enumerate(dates):
                if dt not in LS[50]: continue
                h,i=pick(LS[50],dt); out+=1; cum[k]-=1
                if not h: continue
                h1+=1; stake=1/i
                nxt=[j for j in range(k+1,len(dates)) if dates[j] in LS[band]]
                if not nxt: end+=stake; cum[k]+=stake; continue
                j=nxt[0]; h2_,i2=pick(LS[band],dates[j])
                if h2_: pay=stake/i2; end+=pay; cum[j]+=pay; h2+=1
            res.append((out,end,end-out,dd(np.cumsum(cum)),h1,h2))
        summ(f'ROLL50->{band}',res)
    # until bust
    surv=[]; ends=[]
    LS50=LS[50]; ds=[x for x in dates if x in LS50]
    for _ in range(NS):
        e=0
        for k0 in range(len(ds)):
            n=0; stake=1.0
            for k in range(k0,len(ds)):
                h,i=pick(LS50,ds[k])
                if not h: stake=0; break
                stake/=i; n+=1
            surv.append(n); e+=stake
        ends.append(e)
    sv=np.array(surv)
    L.append(f'{b} ROLL50-until-bust: chains {len(ds)} per sim; share surviving >=1 roll {np.mean(sv>=1):.4f}, >=2 {np.mean(sv>=2):.5f}, >=3 {np.mean(sv>=3):.6f}; max rolls seen {sv.max()}; ending $ per sim median {np.median(ends):.1f} [{np.percentile(ends,2.5):.1f}, {np.percentile(ends,97.5):.1f}] vs {len(ds)} out of pocket')
txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n')
