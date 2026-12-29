#!/usr/bin/env python3
"""Round 022: fewer lower-ask legs (F/FM) vs current many-leg builds (C/CM/H) at real post-markup 50-1000x. See PREREG.md."""
import numpy as np, pandas as pd, math, json
from pathlib import Path
H=Path(__file__).resolve().parent
d0=pd.read_csv(H.parent/'round_017'/'rows_exposed.csv')
d0['k']=pd.to_numeric(d0.k,errors='coerce')
d0=d0[(d0.age_h<=3)].copy()
d0['player']=d0.ticker.str.rsplit('-',n=1).str[0]
d0['A']=((d0.series=='KXNBAPTS')&(d0.k>=20))|((d0.series=='KXNBA3PT')&(d0.k>=3))|((d0.series=='KXNHLPTS')&(d0.k>=2))
d0['S']=d0.series=='KXNHLAST'
d0['L']=((d0.series=='KXNBAPTS')&(d0.k<=15))|((d0.series=='KXNBA3PT')&(d0.k.isin([1,2])))|((d0.series=='KXNHLPTS')&(d0.k==1))
B0,B1=0.143,0.0097
def logM(n,b0=B0,b1=B1): return b0+b1*n
SPEC={'F':(.80,.88,.84,False),'FM':(.80,.88,.84,True),'C':(.80,.97,.88,False),'CM':(.80,.97,.88,True),'H':(.90,.97,.94,False)}
POOL={}
for b,(lo,hi,ctr,withS) in SPEC.items():
    x=d0[(d0.no_ask>=lo)&(d0.no_ask<=hi)&~d0.L&(d0.A|(d0.S if withS else False))].copy()
    x['dist']=(x.no_ask-ctr).abs()
    x=x.sort_values(['dist','k'],ascending=[True,False]).drop_duplicates(['date','series','player'])
    POOL[b]={(dt,g):(gg.no_ask.values.astype(float),gg.y.values.astype(int)) for (dt,g),gg in x.groupby(['date','gid'])}
BUILDS=list(SPEC)
rng=np.random.default_rng(22); NDRAW=200; TRIES=30
BANDS={50:(40,60),100:(80,125),250:(200,320),500:(400,640),1000:(800,1280)}
def build_once(ask,y,lo,hi):
    llo=math.log(lo); lhi=math.log(hi); lp=0.0; hit=1; n=0
    for j in rng.permutation(len(ask)):
        n+=1; lp-=math.log(ask[j]); hit*=int(y[j])
        u=lp-logM(n)
        if u>=llo: return None if u>lhi else (hit,lp,n)
    return None
rows=[]; feas=[]
dates_all=sorted(d0.date.unique())
for date in dates_all:
    games=sorted(d0[d0.date==date].gid.unique())
    for di in range(NDRAW):
        ng=min(int(rng.integers(1,4)),len(games)); sel=rng.choice(games,ng,replace=False)
        for b in BUILDS:
            parts=[POOL[b][(date,g)] for g in sel if (date,g) in POOL[b]]
            if parts: ask=np.concatenate([p[0] for p in parts]); y=np.concatenate([p[1] for p in parts])
            else: ask=np.array([]); y=np.array([],dtype=int)
            umax=(-np.log(ask).sum()-logM(len(ask))) if len(ask) else -1e9
            for band,(lo,hi) in BANDS.items():
                ok=umax>=math.log(lo); t=None
                if ok:
                    for _ in range(TRIES):
                        t=build_once(ask,y,lo,hi)
                        if t is not None: break
                feas.append((date,di,ng,b,band,ok,t is not None))
                if t is not None: rows.append((date,di,ng,b,band,t[0],t[1],t[2]))
t=pd.DataFrame(rows,columns=['date','draw','ngames','build','band','hit','lask','legs'])
F=pd.DataFrame(feas,columns=['date','draw','ngames','build','band','feasible','built'])
def payout(lask,n,mode='primary'):
    if mode=='primary': lm=logM(n)
    elif mode=='flat1266': lm=np.full_like(lask,math.log(1.266),dtype=float)
    elif mode=='fees': lm=logM(n)+math.log(1.063)
    elif mode=='slope_hi': lm=logM(26)+0.0144*(n-26)
    elif mode=='slope_lo': lm=logM(26)+0.0054*(n-26)
    return np.minimum(np.exp(lask-lm),1000.0)
t['pay']=payout(t.lask.values,t.legs.values); t['imp']=1/t.pay; t['pnl']=t.hit*t.pay-1; t['askmult']=np.exp(t.lask)
t.to_csv(H/'tickets.csv',index=False)
dates=np.array(dates_all)
def boot(s,num,den=None,B=4000):
    if den is None: agg=s.groupby('date').agg(a=(num,'sum'),n=(num,'size')).reindex(dates).fillna(0).values
    else: agg=s.groupby('date').agg(a=(num,'sum'),n=(den,'sum')).reindex(dates).fillna(0).values
    idx=rng.integers(0,len(dates),(B,len(dates))); S=agg[idx].sum(1); m=S[:,1]>0
    return np.percentile(S[m,0]/S[m,1],[2.5,97.5])
L=[]; J={'tickets':{},'paired':{},'sens':{}}
L.append(f'legs per build pool: '+', '.join(f'{b} {sum(len(v[0]) for v in POOL[b].values())}' for b in BUILDS)+f'; slates {len(dates)}; draws {F.groupby(["date","draw"]).ngroups}')
L.append('## Feasibility / built share by games (1g/2g/3g)')
for b in BUILDS:
    for band in BANDS:
        f=F[(F.build==b)&(F.band==band)]
        L.append(f'{b} {band}x: feas {f.feasible.mean():.3f} built {f.built.mean():.3f} | '+' '.join(f'{g}g {f[f.ngames==g].feasible.mean():.2f}/{f[f.ngames==g].built.mean():.2f}' for g in [1,2,3]))
L.append('## Tickets (real post-markup prices)')
L.append('| build | band | tickets | legs | askmult | real payout | hits (slates) | hit [CI] | real implied | R_adj [CI] | $1 P&L [CI] | R_adj <=Nov10 / after |')
L.append('|---|---|---|---|---|---|---|---|---|---|---|---|')
for b in BUILDS:
    for band in BANDS:
        s=t[(t.build==b)&(t.band==band)]
        if len(s)==0: L.append(f'| {b} | {band}x | 0 |'); continue
        hl,hh=boot(s,'hit'); rl,rh=boot(s,'hit','imp'); pl,ph=boot(s,'pnl')
        R=s.hit.sum()/s.imp.sum(); e=s[s.date<='2026-11-10']; l=s[s.date>'2026-11-10']
        r1=e.hit.sum()/e.imp.sum() if len(e) else float('nan'); r2=l.hit.sum()/l.imp.sum() if len(l) else float('nan')
        sh=int(s.groupby('date').hit.max().sum())
        J['tickets'][f'{b}_{band}']=dict(n=len(s),legs=s.legs.mean(),hit=s.hit.mean(),hit_ci=[hl,hh],imp=s.imp.mean(),R=R,R_ci=[rl,rh],pnl=s.pnl.mean(),pnl_ci=[pl,ph],hits=int(s.hit.sum()),slates_hit=sh,r_early=r1,r_late=r2)
        L.append(f'| {b} | {band}x | {len(s)} | {s.legs.mean():.1f} | {s.askmult.median():.0f} | {s.pay.median():.0f} | {int(s.hit.sum())} ({sh}) | {s.hit.mean()*100:.2f}% [{hl*100:.2f}, {hh*100:.2f}] | {s.imp.mean()*100:.2f}% | {R:.3f} [{rl:.3f}, {rh:.3f}] | {s.pnl.mean():+.3f} [{pl:+.3f}, {ph:+.3f}] | {r1:.2f} / {r2:.2f} |')
L.append('## Paired on same draws (both built): diff in hit (pp) and $1 P&L')
for band in BANDS:
    for a,c in [('F','C'),('FM','CM'),('F','H'),('FM','C')]:
        sa=t[(t.build==a)&(t.band==band)].set_index(['date','draw']); sc=t[(t.build==c)&(t.band==band)].set_index(['date','draw'])
        w=sa[['hit','pnl','legs']].join(sc[['hit','pnl','legs']],lsuffix='_a',rsuffix='_c',how='inner').reset_index()
        if len(w)==0: L.append(f'{band}x {a}-{c}: no pairs'); continue
        w['dh']=w.hit_a-w.hit_c; w['dp']=w.pnl_a-w.pnl_c
        hl,hh=boot(w,'dh'); pl,ph=boot(w,'dp')
        verdict='SUPPORTED' if pl>0 else ('REFUTED' if ph<0 else 'INCONCLUSIVE')
        J['paired'][f'{band}_{a}-{c}']=dict(pairs=len(w),legs_a=w.legs_a.mean(),legs_c=w.legs_c.mean(),hit_a=w.hit_a.mean(),hit_c=w.hit_c.mean(),dh=w.dh.mean(),dh_ci=[hl,hh],dp=w.dp.mean(),dp_ci=[pl,ph],verdict=verdict)
        L.append(f'{band}x {a}-{c}: pairs {len(w)} legs {w.legs_a.mean():.1f} vs {w.legs_c.mean():.1f} | hit {w.hit_a.mean()*100:.2f}% vs {w.hit_c.mean()*100:.2f}% = {w.dh.mean()*100:+.2f}pp [{hl*100:+.2f}, {hh*100:+.2f}] | $1 P&L diff {w.dp.mean():+.3f} [{pl:+.3f}, {ph:+.3f}] {verdict}')
L.append('## Sensitivity R_adj (same tickets, payout recomputed)')
for mode in ['flat1266','fees','slope_hi','slope_lo']:
    parts=[]
    for b in ['F','FM','C','CM']:
        for band in BANDS:
            s=t[(t.build==b)&(t.band==band)]
            if len(s)==0: continue
            p=payout(s.lask.values,s.legs.values,mode); R=s.hit.sum()/(1/p).sum()
            J['sens'][f'{mode}_{b}_{band}']=R; parts.append(f'{b}{band} {R:.2f}')
    L.append(f'{mode}: '+' '.join(parts))
txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n')
(H/'results.json').write_text(json.dumps(J,indent=1,default=float))
