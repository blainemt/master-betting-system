#!/usr/bin/env python3
"""Round 021: Kalshi combo markup from real fills (placer-recorded leg asks), applied to round 020 bands. Paper only, read-only inputs."""
import json, collections, math
from pathlib import Path
import numpy as np, pandas as pd
H=Path(__file__).resolve().parent; MB=Path('/workspace/master-betting')
rng=np.random.default_rng(21); B=4000
rows=[json.loads(l) for l in open(MB/'data/real_kalshi_combos.jsonl') if l.strip()]
def tk(r): return r.get('ticker') or r.get('market_ticker') or r.get('mve')
by=collections.defaultdict(list)
for r in rows:
    k=tk(r)
    if k and str(k).startswith('KXMVE'): by[k].append(r)
def num(x):
    try: x=float(x); return x if math.isfinite(x) else None
    except Exception: return None
out=[]; why=collections.Counter()
for k,rs in by.items():
    # price
    px=None; pa=None; psrc=None
    for r in rs:
        c=num(r.get('contracts')); cost=num(r.get('cost'))
        if c and cost and c>0:
            px=cost/c; psrc='cost'; f=num(r.get('fee')) or num(r.get('fees'))
            sa=num(r.get('stake_allin'))
            pa=(sa/c) if sa else ((cost+f)/c if f is not None else None); break
    if px is None:
        for r in rs:
            fl=r.get('fills')
            if isinstance(fl,list) and fl:
                cnt=sum(num(f.get('count_fp')) or 0 for f in fl)
                if cnt>0:
                    px=sum((num(f.get('count_fp')) or 0)*(num(f.get('yes_price_dollars')) or 0) for f in fl)/cnt; psrc='fills'
                    fee=sum(num(f.get('fee_cost')) or 0 for f in fl); pa=px+fee/cnt; break
    if px is None:
        for r in rs:
            c=num(r.get('contracts')); s=num(r.get('stake'))
            if c and s: px=s/c; psrc='stake'; pa=px; break
    if px is None or px<=0: why['no_price']+=1; continue
    # legs with asks
    best=None
    for r in rs:
        L=r.get('legs')
        if not isinstance(L,list) or not L: continue
        asks=[];ids=[]
        for l in L:
            if not isinstance(l,dict): asks=None; break
            a=None
            for key in ('side_ask','ask_at_place','ask','live_ask'):
                v=num(l.get(key))
                if v is not None and v>0: a=v/100 if v>1 else v; break
            t=l.get('market_ticker') or l.get('ticker') or (l.get('leg') or '').rsplit(':',1)[0]
            sd=l.get('side') or ((l.get('leg') or '').rsplit(':',1)[-1] if l.get('leg') else None)
            if a is None or not (0<a<1) or not t: asks=None; break
            asks.append(a); ids.append((t,str(sd).lower()))
        if asks: best=(asks,ids,r); break
    if not best: why['no_leg_asks']+=1; continue
    asks,ids,r0=best
    t=next((r.get('ts_pt') or r.get('placed_at') or r.get('row_time') or r.get('slate_date') for r in rs if (r.get('ts_pt') or r.get('placed_at') or r.get('row_time') or r.get('slate_date'))),None)
    if not t:
        for (tt,_) in ids:
            p=tt.split('-')
            if len(p)>1 and len(p[1])>=7: t='20'+p[1][:2]+'-'+p[1][2:7]; break
    prod=float(np.prod(asks)); M=px/prod
    games={tt.split('-')[1] if len(tt.split('-'))>1 else tt for tt,_ in ids}
    out.append(dict(k=k,date=str(t)[:10],n=len(asks),prod=prod,mult=1/prod,px=px,pa=pa,psrc=psrc,M=M,Ma=(pa/prod if pa else np.nan),
        ast=any(tt.startswith('KXNHLAST') and sd=='no' for tt,sd in ids),ngames=len(games),
        sports=','.join(sorted({tt.split('-')[0] for tt,_ in ids}))[:80]))
df=pd.DataFrame(out)
print('combos considered',len(by),'| priced',len(df),'| dropped',dict(why),'| price source',df.psrc.value_counts().to_dict())
bad=(df.M<0.5)|(df.M>5); print('dropped as data errors (M<0.5 or >5):',int(bad.sum()), df[bad][['k','n','mult','px','M']].round(4).to_string()[:1500] if bad.any() else '')
df=df[~bad].reset_index(drop=True); df.to_csv(H/'combos_markup.csv',index=False)
dates=df.date.unique(); idx={d:np.where(df.date.values==d)[0] for d in dates}
def boot_idx():
    ds=rng.choice(dates,len(dates)); return np.concatenate([idx[d] for d in ds])
BI=[boot_idx() for _ in range(B)]
def gm(sub,col='M'):
    v=np.log(df.loc[sub,col].dropna()); 
    if len(v)==0: return None
    pt=math.exp(v.mean()); m=np.array(sub); bs=[]
    for bi in BI:
        s=bi[m[bi]]; x=np.log(df[col].values[s]); x=x[np.isfinite(x)]
        if len(x): bs.append(math.exp(x.mean()))
    lo,hi=np.percentile(bs,[2.5,97.5]); return pt,lo,hi,int(np.isfinite(v).sum())
def line(name,sub,col='M'):
    r=gm(sub,col)
    if r is None: print(f'  {name}: n=0'); return
    s=df.loc[sub,col]; print(f'  {name}: n={r[3]} geo-mean {r[0]:.3f} [{r[1]:.3f}, {r[2]:.3f}] median {s.median():.3f} IQR {s.quantile(.25):.3f}-{s.quantile(.75):.3f} | legs med {df.loc[sub,"n"].median():.0f} max {df.loc[sub,"n"].max()} | mult med {df.loc[sub,"mult"].median():.0f}x max {df.loc[sub,"mult"].max():.0f}x | dates {df.loc[sub,"date"].nunique()}')
allm=np.ones(len(df),bool)
print('\n## Markup M = fill price ex-fee / prod(placement leg asks)'); line('ALL',allm)
print('## All-in (incl. fee)'); line('ALL all-in',allm,'Ma')
print('## Subgroups')
line('has NHL assists NO',df.ast.values); line('no NHL assists NO',~df.ast.values)
line('<=3 games',df.ngames.values<=3); line('>3 games',df.ngames.values>3)
line('<50x',df.mult.values<50); line('50-200x',(df.mult.values>=50)&(df.mult.values<=200)); line('>200x',df.mult.values>200)
line('<=3 games & >=50x',(df.ngames.values<=3)&(df.mult.values>=50))
line('price src cost',df.psrc.values=='cost'); line('price src fills/stake',df.psrc.values!='cost')
# fits
def fit(xcol):
    X=df[xcol].values; Y=np.log(df.M.values)
    def f(s): 
        x=X[s]; y=Y[s]; A=np.c_[np.ones(len(x)),x]; return np.linalg.lstsq(A,y,rcond=None)[0]
    pt=f(np.arange(len(df))); bs=np.array([f(bi) for bi in BI]); return pt,bs
df['lmult']=np.log(df.mult)
fn,bn=fit('n'); fl,bl=fit('lmult')
print('\n## Dose fits (log M)')
print(f'  vs n_legs: a {fn[0]:.3f}, b per leg {fn[1]:.4f} [{np.percentile(bn[:,1],2.5):.4f}, {np.percentile(bn[:,1],97.5):.4f}]')
print(f'  vs log(implied mult): a {fl[0]:.3f}, c {fl[1]:.4f} [{np.percentile(bl[:,1],2.5):.4f}, {np.percentile(bl[:,1],97.5):.4f}]')
for n_ in (10,20,30,40,50,60): print(f'   fitted M at {n_} legs: {math.exp(fn[0]+fn[1]*n_):.3f} [{np.percentile(np.exp(bn[:,0]+bn[:,1]*n_),2.5):.3f}, {np.percentile(np.exp(bn[:,0]+bn[:,1]*n_),97.5):.3f}]')
for m_ in (50,100,250,500,1000): print(f'   fitted M at {m_}x: {math.exp(fl[0]+fl[1]*math.log(m_)):.3f} [{np.percentile(np.exp(bl[:,0]+bl[:,1]*math.log(m_)),2.5):.3f}, {np.percentile(np.exp(bl[:,0]+bl[:,1]*math.log(m_)),97.5):.3f}]')
nmax=int(df.n.max()); mmax=df.mult.max()
# pooled & assists boot arrays
def gm_boot(sub):
    m=np.array(sub); out=[]
    for bi in BI:
        s=bi[m[bi]]; out.append(math.exp(np.log(df.M.values[s]).mean()) if len(s) else np.nan)
    return math.exp(np.log(df.M.values[m]).mean()), np.array(out)
pool_pt,pool_bs=gm_boot(allm); ast_pt,ast_bs=gm_boot(df.ast.values)
# round 020
t=pd.read_csv(H.parent/'round_020'/'tickets.csv')
print('\n## Round 020 bands after markup (R = hit/implied; R_adj = R / M)')
print('build band tickets legs | R [CI] | M_primary(n_legs fit) | R_adj primary [CI] | R_adj pooled [CI] | R_adj assists-M [CI] | verdict(primary)')
res=[]
for (bld,band),g in t.groupby(['build','band']):
    sl=g.groupby('date').agg(h=('hit','sum'),i=('imp','sum')); H_=sl.h.values; I_=sl.i.values
    R=H_.sum()/I_.sum(); nl=g.legs.mean()
    Rb=np.empty(B)
    for j in range(B):
        s=rng.integers(0,len(sl),len(sl)); Rb[j]=H_[s].sum()/I_[s].sum()
    Mp=math.exp(fn[0]+fn[1]*nl); Mpb=np.exp(bn[:,0]+bn[:,1]*nl)
    adj=lambda Mb: np.nanpercentile(Rb/Mb,[2.5,97.5])
    ap=adj(Mpb); apo=adj(pool_bs); aas=adj(ast_bs)
    v='SURVIVES' if ap[0]>1 else ('DEAD' if ap[1]<1 else 'INCONCLUSIVE')
    ext=' EXTRAPOLATED' if nl>nmax else ''
    rl,rh=np.percentile(Rb,[2.5,97.5])
    print(f'{bld:4s} {band:5d} {len(g):6d} {nl:5.1f} | {R:.3f} [{rl:.3f}, {rh:.3f}] | {Mp:.3f} | {R/Mp:.3f} [{ap[0]:.3f}, {ap[1]:.3f}] | {R/pool_pt:.3f} [{apo[0]:.3f}, {apo[1]:.3f}] | {R/ast_pt:.3f} [{aas[0]:.3f}, {aas[1]:.3f}] | {v}{ext}')
    res.append(dict(build=bld,band=int(band),tickets=len(g),legs=round(nl,1),R=R,R_ci=[rl,rh],M_primary=Mp,Radj=R/Mp,Radj_ci=list(ap),Radj_pooled=R/pool_pt,Radj_pooled_ci=list(apo),Radj_ast=R/ast_pt,Radj_ast_ci=list(aas),verdict=v,extrapolated=bool(ext)))
json.dump(dict(n_combos=len(df),pooled=gm(allm),allin=gm(allm,'Ma'),fit_nlegs=list(fn),fit_lmult=list(fl),nmax=nmax,mmax=float(mmax),cells=res),open(H/'results.json','w'),indent=1,default=float)

print('\n## EXPLORATORY (not preregistered)')
st=df.ngames.values<=3
Xs=df.n.values[st]; Ys=np.log(df.M.values[st]); A=np.c_[np.ones(st.sum()),Xs]; cs=np.linalg.lstsq(A,Ys,rcond=None)[0]
print(f'  <=3-game combos only: n={st.sum()}, log M = {cs[0]:.3f} + {cs[1]:.4f}*legs; legs range {Xs.min()}-{Xs.max()}; combos with >=40 legs: {(Xs>=40).sum()}')
A2=np.c_[np.ones(len(df)),df.n.values,(df.ngames.values>3).astype(float)]; c2=np.linalg.lstsq(A2,np.log(df.M.values),rcond=None)[0]
print(f'  joint fit: log M = {c2[0]:.3f} + {c2[1]:.4f}*legs + {c2[2]:.3f}*[>3 games]  -> M at 50/57/62 legs, <=3 games: '+', '.join(f'{math.exp(c2[0]+c2[1]*n_):.3f}' for n_ in (50,57,62)))
print('  assists combos by date:',df[df.ast].date.value_counts().to_dict())
for lo_,hi_ in [(0,20),(20,30),(30,40),(40,60),(60,99)]:
    s=(df.n>=lo_)&(df.n<hi_); 
    if s.any(): print(f'  legs {lo_}-{hi_-1}: n={s.sum()} median M {df.M[s].median():.3f}, median px {df.px[s].median():.4f}')
print('  share of combos with price at the $0.001-$0.002 floor:', round(float((df.px<=0.002).mean()),3), '| among >200x:', round(float((df.px[df.mult>200]<=0.002).mean()),3))
