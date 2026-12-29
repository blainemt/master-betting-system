#!/usr/bin/env python3
"""Round 024: NHL assists NO split + 10-seed CM/HY stability at real 500x/1000x. See PREREG.md. Paper only."""
import numpy as np, pandas as pd, math, json, sys
from pathlib import Path
from multiprocessing import Pool
H=Path(__file__).resolve().parent
d0=pd.read_csv(H.parent/'round_017'/'rows_exposed.csv')
d0['k']=pd.to_numeric(d0.k,errors='coerce')
d0=d0[(d0.age_h<=3)].copy()
d0['player']=d0.ticker.str.rsplit('-',n=1).str[0]
d0['A']=((d0.series=='KXNBAPTS')&(d0.k>=20))|((d0.series=='KXNBA3PT')&(d0.k>=3))|((d0.series=='KXNHLPTS')&(d0.k>=2))
d0['S']=d0.series=='KXNHLAST'
d0['L']=((d0.series=='KXNBAPTS')&(d0.k<=15))|((d0.series=='KXNBA3PT')&(d0.k.isin([1,2])))|((d0.series=='KXNHLPTS')&(d0.k==1))
# categories: 0 A-NBA, 1 A-NHL pts, 2 S k=1, 3 S k>=2
d0['cat']=np.where(d0.S,np.where(d0.k==1,2,3),np.where(d0.series=='KXNHLPTS',1,0))
B0,B1=0.143,0.0097
def logM(n): return B0+B1*n
def pick(x,ctr):
    x=x.copy(); x['dist']=(x.no_ask-ctr).abs()
    return x.sort_values(['dist','k'],ascending=[True,False]).drop_duplicates(['date','series','player'])
def pool_frame(b):
    if b=='CM': sm=d0.S
    elif b=='HYA': sm=pd.Series(False,index=d0.index)
    elif b=='HY1': sm=d0.S&(d0.k==1)
    elif b=='HY2': sm=d0.S&(d0.k>=2)
    else: sm=d0.S
    base=d0[~d0.L&(d0.A|sm)]
    if b=='CM':
        x=pick(base[(base.no_ask>=.80)&(base.no_ask<=.97)],.88); x['tier']=1
    else:
        t1=pick(base[(base.no_ask>=.80)&(base.no_ask<=.88)],.84); t1['tier']=1
        rest=base[(base.no_ask>.88)&(base.no_ask<=.97)]
        rest=rest.merge(t1[['date','series','player']].assign(_h=1),on=['date','series','player'],how='left')
        t2=pick(rest[rest._h.isna()].drop(columns='_h'),.88); t2['tier']=2
        x=pd.concat([t1,t2])
    return x
ALLB=['CM','HY','HYA','HY1','HY2']
PF={b:pool_frame(b) for b in ALLB}
POOL={b:{(dt,g):(gg.no_ask.values.astype(float),gg.y.values.astype(int),gg.tier.values.astype(int),gg.cat.values.astype(int)) for (dt,g),gg in x.groupby(['date','gid'])} for b,x in PF.items()}
BANDS={250:(200,320),500:(400,640),1000:(800,1280)}
dates_all=sorted(d0.date.unique()); GAMES={dt:sorted(d0[d0.date==dt].gid.unique()) for dt in dates_all}
def simulate(args):
    seed,builds,bands=args
    rng=np.random.default_rng(seed); rows=[]; feas=[]
    def build_once(ask,tier,lo,hi,lowfirst):
        llo=math.log(lo); lhi=math.log(hi); lp=0.0; n=0
        if lowfirst:
            order=np.concatenate([rng.permutation(np.flatnonzero(tier==1)),rng.permutation(np.flatnonzero(tier==2))])
        else: order=rng.permutation(len(ask))
        for i,j in enumerate(order):
            n+=1; lp-=math.log(ask[j]); u=lp-logM(n)
            if u>=llo: return None if u>lhi else order[:i+1]
        return None
    for date in dates_all:
        games=GAMES[date]
        for di in range(200):
            ng=min(int(rng.integers(1,4)),len(games)); sel=rng.choice(games,ng,replace=False)
            for b in builds:
                parts=[POOL[b][(date,g)] for g in sel if (date,g) in POOL[b]]
                if not parts:
                    for band in bands: feas.append((date,di,ng,b,band,False))
                    continue
                ask=np.concatenate([p[0] for p in parts]); y=np.concatenate([p[1] for p in parts]); tier=np.concatenate([p[2] for p in parts]); cat=np.concatenate([p[3] for p in parts])
                umax=-np.log(ask).sum()-logM(len(ask))
                for band in bands:
                    lo,hi=BANDS[band]; o=None
                    if umax>=math.log(lo):
                        for _ in range(30):
                            o=build_once(ask,tier,lo,hi,b!='CM')
                            if o is not None: break
                    feas.append((date,di,ng,b,band,o is not None))
                    if o is None: continue
                    c=cat[o]; yy=y[o]; la=np.log(ask[o]); isS=c>=2
                    rows.append((seed,date,di,ng,b,band,int(yy.all()),float(-la.sum()),len(o),int((c==0).sum()),int((c==1).sum()),int((c==2).sum()),int((c==3).sum()),
                                 int(yy[~isS].all()),int(yy[isS].all()),float(la[~isS].sum()),float(la[isS].sum())))
    t=pd.DataFrame(rows,columns=['seed','date','draw','ngames','build','band','hit','lask','legs','nANBA','nANHL','nS1','nS2','hitA','hitS','laA','laS'])
    F=pd.DataFrame(feas,columns=['date','draw','ngames','build','band','built'])
    t['pay']=np.minimum(np.exp(t.lask-logM(t.legs)),1000.0); t['imp']=1/t.pay; t['pnl']=t.hit*t.pay-1
    return t,F
dates=np.array(dates_all); brng=np.random.default_rng(2424); NB=2000
IDX=brng.integers(0,len(dates),(NB,len(dates)))
def agg(s,cols):
    return s.groupby('date')[cols].sum().reindex(dates).fillna(0).values
def ci(x):
    x=x[np.isfinite(x)]
    return [float('nan'),float('nan')] if len(x)==0 else [float(np.percentile(x,2.5)),float(np.percentile(x,97.5))]
def ratio(s,num,den):
    a=agg(s,[num,den]); S=a[IDX].sum(1)
    with np.errstate(all='ignore'): r=S[:,0]/S[:,1]
    return float(a[:,0].sum()/a[:,1].sum()), ci(r)
def ratio_of_ratios(s1,s2,num,den):
    a=agg(s1,[num,den]); b=agg(s2,[num,den]); A=a[IDX].sum(1); Bm=b[IDX].sum(1)
    with np.errstate(all='ignore'): r=(A[:,0]/A[:,1])/(Bm[:,0]/Bm[:,1]); d=(A[:,0]/A[:,1])-(Bm[:,0]/Bm[:,1])
    p=(a[:,0].sum()/a[:,1].sum())/(b[:,0].sum()/b[:,1].sum())
    return float(p),ci(r),float(a[:,0].sum()/a[:,1].sum()-b[:,0].sum()/b[:,1].sum()),ci(d)
def call(lo,hi,one=1.0): return 'SUPPORTED' if lo>one else ('REFUTED' if hi<one else 'INCONCLUSIVE')
if __name__=='__main__':
    L=[]; J={'legs':{},'tickets':{},'split':{},'part':{},'paired':{},'feas':{},'seeds':{},'h2':{}}
    # ---------- Part 1: leg level
    L.append('## Part 1 — leg-level R = NO wins / sum of NO asks (date-clustered 95% CI)')
    cm=PF['CM'].copy(); allr=d0[~d0.L&(d0.A|d0.S)&(d0.no_ask>=.80)&(d0.no_ask<=.97)].copy()
    edges=[.80,.84,.88,.92,.97]; labs=['.80-.84','.84-.88','.88-.92','.92-.97']
    CATN={0:'A-NBA',1:'A-NHLpts',2:'AST k=1',3:'AST k>=2'}
    for nm,df in [('CMpool',cm),('allrungs',allr)]:
        df['ab']=pd.cut(df.no_ask,edges,labels=labs,include_lowest=True)
        for c in [0,1,2,3]:
            for ab in labs+['all']:
                s=df[(df.cat==c)&((df.ab==ab) if ab!='all' else True)]
                if len(s)<30: continue
                Rv,(lo,hi)=ratio(s,'y','no_ask')
                J['legs'][f'{nm}|{CATN[c]}|{ab}']=dict(n=len(s),R=Rv,ci=[lo,hi],nowin=float(s.y.mean()),ask=float(s.no_ask.mean()),verdict=call(lo,hi))
                L.append(f'{nm} {CATN[c]:9s} {ab:8s} n {len(s):6d} NO win {s.y.mean()*100:5.1f}% ask {s.no_ask.mean()*100:5.1f}% R {Rv:.4f} [{lo:.4f}, {hi:.4f}] {call(lo,hi)}')
        for ab in labs+['all']:
            sS=df[(df.cat>=2)&((df.ab==ab) if ab!='all' else True)]; sA=df[(df.cat<=1)&((df.ab==ab) if ab!='all' else True)]
            if len(sS)<30 or len(sA)<30: continue
            p,rc,dd,dc=ratio_of_ratios(sS,sA,'y','no_ask')
            J['legs'][f'{nm}|AST-minus-A|{ab}']=dict(diff=dd,ci=dc)
            L.append(f'{nm} AST minus A {ab:8s} R diff {dd:+.4f} [{dc[0]:+.4f}, {dc[1]:+.4f}]')
    # ---------- Part 2: main seed 24
    t,F=simulate((24,ALLB,[250,500,1000]))
    t.to_csv(H/'tickets.csv',index=False)
    t['nS']=t.nS1+t.nS2; t['nNHL']=t.nANHL+t.nS; t['sshare']=t.nS/t.legs; t['nhlshare']=t.nNHL/t.legs
    t['impA']=np.exp(t.laA); t['impS']=np.exp(t.laS)
    L.append('## Part 2 — main seed 24, real post-markup tickets')
    L.append('| build | band | built share (3g) | tickets | legs | A-NBA/A-NHL/S1/S2 | hits (slates) | R_adj [CI] | $1 P&L [CI] |'); L.append('|---|---|---|---|---|---|---|---|---|')
    for b in ALLB:
        for band in BANDS:
            f=F[(F.build==b)&(F.band==band)]; s=t[(t.build==b)&(t.band==band)]
            bs=float(f.built.mean()); b3=float(f[f.ngames==3].built.mean())
            if len(s)==0: L.append(f'| {b} | {band}x | {bs:.2f} ({b3:.2f}) | 0 |'); J['tickets'][f'{b}_{band}']=dict(n=0,built=bs,built3=b3); continue
            Rv,rc=ratio(s,'hit','imp'); a=agg(s,['pnl','hit']); cnt=s.groupby('date').size().reindex(dates).fillna(0).values
            S=a[IDX].sum(1)[:,0]/np.maximum(cnt[IDX].sum(1),1); pc=ci(S); sh=int(s.groupby('date').hit.max().sum())
            J['tickets'][f'{b}_{band}']=dict(n=len(s),built=bs,built3=b3,legs=float(s.legs.mean()),mix=[float(s.nANBA.mean()),float(s.nANHL.mean()),float(s.nS1.mean()),float(s.nS2.mean())],hits=int(s.hit.sum()),slates=sh,R=Rv,R_ci=rc,pnl=float(s.pnl.mean()),pnl_ci=pc)
            L.append(f'| {b} | {band}x | {bs:.2f} ({b3:.2f}) | {len(s)} | {s.legs.mean():.1f} | {s.nANBA.mean():.1f}/{s.nANHL.mean():.1f}/{s.nS1.mean():.1f}/{s.nS2.mean():.1f} | {int(s.hit.sum())} ({sh}) | {Rv:.2f} [{rc[0]:.2f}, {rc[1]:.2f}] | {s.pnl.mean():+.2f} [{pc[0]:+.2f}, {pc[1]:+.2f}] |')
    L.append('## Part 2 — splits (CM, HY): assists share above vs at/below band median; NHL-heavy (>=50% NHL legs) vs NBA-heavy')
    for b in ['CM','HY']:
        for band in BANDS:
            s=t[(t.build==b)&(t.band==band)]
            if len(s)==0: continue
            med=s.sshare.median()
            for nm,hi_,lo_ in [('assists-share',s[s.sshare>med],s[s.sshare<=med]),('NHL-heavy',s[s.nhlshare>=.5],s[s.nhlshare<.5])]:
                if len(hi_)==0 or len(lo_)==0: L.append(f'{b} {band}x {nm}: one side empty (hi {len(hi_)}, lo {len(lo_)})'); continue
                R1,c1=ratio(hi_,'hit','imp'); R2,c2=ratio(lo_,'hit','imp'); p,rc,dd,dc=ratio_of_ratios(hi_,lo_,'hit','imp')
                J['split'][f'{b}_{band}_{nm}']=dict(med=float(med),n_hi=len(hi_),n_lo=len(lo_),hits_hi=int(hi_.hit.sum()),hits_lo=int(lo_.hit.sum()),R_hi=R1,ci_hi=c1,R_lo=R2,ci_lo=c2,ratio=p,ratio_ci=rc)
                L.append(f'{b} {band}x {nm} (median S share {med:.2f}): high n {len(hi_)} hits {int(hi_.hit.sum())} R {R1:.2f} [{c1[0]:.2f}, {c1[1]:.2f}] | low n {len(lo_)} hits {int(lo_.hit.sum())} R {R2:.2f} [{c2[0]:.2f}, {c2[1]:.2f}] | ratio {p:.2f} [{rc[0]:.2f}, {rc[1]:.2f}]')
    L.append('## Part 2 — component survival on the same tickets (raw asks, no markup): R_part = all-legs-of-component won / product of their asks')
    for b in ['CM','HY','HY1','HY2']:
        for band in BANDS:
            s=t[(t.build==b)&(t.band==band)]
            if len(s)==0: continue
            sS=s[s.nS>0]; RA,cA=ratio(s,'hitA','impA'); RS,cS=ratio(sS,'hitS','impS')
            J['part'][f'{b}_{band}']=dict(RA=RA,ciA=cA,RS=RS,ciS=cS,survA=float(s.hitA.mean()),impA=float(s.impA.mean()),survS=float(sS.hitS.mean()),impS=float(sS.impS.mean()))
            L.append(f'{b} {band}x: A part surv {s.hitA.mean()*100:.2f}% vs asks {s.impA.mean()*100:.2f}% R {RA:.2f} [{cA[0]:.2f}, {cA[1]:.2f}] | S part surv {sS.hitS.mean()*100:.2f}% vs asks {sS.impS.mean()*100:.2f}% R {RS:.2f} [{cS[0]:.2f}, {cS[1]:.2f}]')
    L.append('## H2 call per band (CM and HY): edge from assists legs?')
    for b in ['CM','HY']:
        for band in BANDS:
            P=J['part'].get(f'{b}_{band}'); 
            if P is None: continue
            hya=J['tickets'][f'HYA_{band}']; hyaR=hya.get('R',None)
            sup=P['ciS'][0]>1 and P['RA']<=1.05 and (hyaR is None or hyaR<1)
            ref=P['ciS'][1]<1 or (P['ciA'][0]>1 and P['RS']<=1)
            v='SUPPORTED' if sup else ('REFUTED' if ref else 'INCONCLUSIVE'); J['h2'][f'{b}_{band}']=v
            L.append(f'{b} {band}x: R_part S {P["RS"]:.2f} [{P["ciS"][0]:.2f}, {P["ciS"][1]:.2f}], R_part A {P["RA"]:.2f}, HYA R_adj {hyaR if hyaR is None else round(hyaR,2)} -> {v}')
    L.append('## Part 2 — H3 paired HY1 (assists k=1 only) vs HY2 (assists k>=2 only), same draws')
    for band in BANDS:
        a=t[(t.build=='HY1')&(t.band==band)].set_index(['date','draw']); c=t[(t.build=='HY2')&(t.band==band)].set_index(['date','draw'])
        w=a[['hit','pnl','legs']].join(c[['hit','pnl','legs']],lsuffix='_1',rsuffix='_2',how='inner').reset_index()
        if len(w)==0: L.append(f'{band}x: no pairs'); continue
        w['dp']=w.pnl_1-w.pnl_2; w['one']=1.0; Dv,dc=ratio(w,'dp','one')
        v=call(dc[0],dc[1],0.0); J['paired'][f'{band}']=dict(pairs=len(w),hits1=int(w.hit_1.sum()),hits2=int(w.hit_2.sum()),legs1=float(w.legs_1.mean()),legs2=float(w.legs_2.mean()),dp=Dv,ci=dc,verdict=v)
        L.append(f'{band}x: pairs {len(w)} legs {w.legs_1.mean():.1f} vs {w.legs_2.mean():.1f} hits {int(w.hit_1.sum())} vs {int(w.hit_2.sum())} $1 P&L diff (HY1-HY2) {Dv:+.3f} [{dc[0]:+.3f}, {dc[1]:+.3f}] {v}')
    # ---------- Part 3: seeds
    seeds=list(range(2401,2411))
    with Pool(8) as pp: res=pp.map(simulate,[(sd,['CM','HY'],[500,1000]) for sd in seeds])
    T=pd.concat([r[0] for r in res]); T.to_csv(H/'seed_tickets.csv',index=False)
    L.append('## Part 3 — 10-seed stability (seeds 2401-2410), R_adj per seed')
    for b in ['CM','HY']:
        for band in [500,1000]:
            Rs=[]; lows=[]; row=[]
            for sd in seeds:
                s=T[(T.seed==sd)&(T.build==b)&(T.band==band)]
                Rv,rc=ratio(s,'hit','imp'); Rs.append(Rv); lows.append(rc[0])
                row.append(dict(seed=sd,n=len(s),hits=int(s.hit.sum()),slates=int(s.groupby('date').hit.max().sum()),R=Rv,ci=rc,pnl=float(s.pnl.mean())))
            s=T[(T.build==b)&(T.band==band)]; PR,pc=ratio(s,'hit','imp')
            Rs=np.array(Rs); nab=int((Rs>1).sum()); ncl=int((np.array(lows)>1).sum())
            call3='STABLE-ABOVE-1' if nab>=9 and ncl>=8 else ('SIGN-STABLE' if nab>=9 else 'UNSTABLE')
            J['seeds'][f'{b}_{band}']=dict(per_seed=row,mean=float(Rs.mean()),sd=float(Rs.std(ddof=1)),min=float(Rs.min()),max=float(Rs.max()),n_above1=nab,n_cilo_above1=ncl,pooled=PR,pooled_ci=pc,call=call3,hits_range=[min(r['hits'] for r in row),max(r['hits'] for r in row)],slates_hit=[r['slates'] for r in row])
            L.append(f'{b} {band}x: '+' '.join(f'{r["R"]:.2f}' for r in row))
            L.append(f'   mean {Rs.mean():.2f} SD {Rs.std(ddof=1):.2f} min {Rs.min():.2f} max {Rs.max():.2f}; points>1 {nab}/10; CI lower>1 {ncl}/10; hits {min(r["hits"] for r in row)}-{max(r["hits"] for r in row)}; hitting slates {min(r["slates"] for r in row)}-{max(r["slates"] for r in row)}; pooled R {PR:.2f} [{pc[0]:.2f}, {pc[1]:.2f}]; $1 P&L mean over seeds {np.mean([r["pnl"] for r in row]):+.2f} -> {call3}')
    txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n')
    (H/'results.json').write_text(json.dumps(J,indent=1,default=float))
