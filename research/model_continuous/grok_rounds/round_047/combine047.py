#!/usr/bin/env python3
"""Round 047 scoring per PREREG.md."""
import sys, json, numpy as np, pandas as pd, collections
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent; O=H/'out'
sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S
P=S.P[S.P.date<='2026-12-14'].copy(); NG=P.groupby('date').gid.nunique().to_dict()
SEEDS=[4701,4702,4703,4704,4705]; NB=2000; SPLIT='2026-11-18'; L=[]; RES={}; CALLS={}
MKS=['ANCH10','ANCH10H','FIT','FLAT265','ANCH10PH','ZERO','ZEROB']
T={}; F={}
for m in MKS:
    for s in [47]+SEEDS: T[m,s]=pd.read_csv(O/f'tickets_{m}_{s}.csv'); F[m,s]=pd.read_csv(O/f'feas_{m}_{s}.csv')
def pct(x,q): x=np.asarray(x,float); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
def paired(t,b,band,a,c,b2=None):
    s=t[(t.band==band)]
    x=s[(s.build==b)&(s.arm==a)].set_index(['date','draw'])[['pnl','hit']]; y=s[(s.build==(b2 or b))&(s.arm==c)].set_index(['date','draw'])[['pnl','hit']]
    w=x.join(y,lsuffix='_a',rsuffix='_b',how='inner').reset_index(); w['d']=w.pnl_a-w.pnl_b; return w
def de(w):
    if len(w)==0: return dict(est=np.nan,lo=np.nan,hi=np.nan,n=0)
    v=w.groupby('date').d.mean().values; I=np.random.default_rng(4543).integers(0,len(v),(NB,len(v))); b=v[I].mean(1)
    return dict(est=float(v.mean()),lo=pct(b,2.5),hi=pct(b,97.5),n=len(v))
def brate(m,s,b,band,arm):
    f=F[m,s]; f=f[(f.build==b)&(f.band==band)&(f.arm==arm)]; return float(f.built.mean()) if len(f) else 0.0
def battery(m,b,band,a,c,b2=None,halves=True):
    t=T[m,47]; w=paired(t,b,band,a,c,b2)
    r=de(w); r['cell']=f'{m} {a}{"" if b2 is None else "("+b+")"}-{c}{"" if b2 is None else "("+b2+")"} {b}@{band}x'; r['build_a']=brate(m,47,b,band,a); r['build_b']=brate(m,47,b2 or b,band,c)
    r['hitdates']=len(set(w[w.hit_a==1].date)|set(w[w.hit_b==1].date)); r['hits_a']=int(w.hit_a.sum()); r['hits_b']=int(w.hit_b.sum())
    r['empty']=bool(len(w)==0 or min(r['build_a'],r['build_b'])<0.10 or r['hitdates']<3)
    if len(w)==0: return r
    sg=np.sign(r['est']) if r['est']!=0 else 1.0; dm=w.groupby('date').d.mean(); n=len(dm)
    lo_=[(dm.sum()-dm[k])/(n-1) for k in dm.index] if n>1 else [np.nan]
    r['loso_min']=float(np.nanmin(lo_)); r['loso_max']=float(np.nanmax(lo_)); r['loso_ok']=bool(all(np.sign(x)==sg and x!=0 for x in lo_))
    tot=sg*dm.sum(); r['top_date']=str((sg*dm).idxmax()); r['top_share']=float((sg*dm).max()/tot) if tot>0 else float('nan')
    top2=list((sg*dm).sort_values(ascending=False).index[:2]); r['top2']=top2; r['wo2']=de(w[~w.date.isin(top2)]); r['wo2_ok']=bool(np.isfinite(r['wo2']['est']) and np.sign(r['wo2']['est'])==sg and r['wo2']['est']!=0)
    r['ge4']=de(w[w.date.map(NG)>=4]); r['h1']=de(w[w.date<=SPLIT]); r['h2']=de(w[w.date>SPLIT])
    r['seeds']=[de(paired(T[m,s],b,band,a,c,b2))['est'] for s in SEEDS]; r['seeds_ok']=bool(all(np.sign(x)==sg and x!=0 for x in r['seeds']))
    r['halves_ok']=(not halves) or bool(all(np.isfinite(h['est']) and np.sign(h['est'])==sg and h['est']!=0 for h in (r['h1'],r['h2'])))
    r['ge4_ok']=bool(np.isfinite(r['ge4']['est']) and (r['ge4']['lo']>0 if sg>0 else r['ge4']['hi']<0))
    return r
def fmt(r):
    if r.get('n',0)==0: return f"{r['cell']}: no matched tickets (build {r['build_a']:.0%}/{r['build_b']:.0%})"
    return (f"{r['cell']}: {r['est']:+.3f} [{r['lo']:+.3f}, {r['hi']:+.3f}] {r['n']}d, build {r['build_a']:.0%}/{r['build_b']:.0%}, hits {r['hits_a']}/{r['hits_b']} on {r['hitdates']} dates"
      f"; LOSO [{r['loso_min']:+.3f},{r['loso_max']:+.3f}]; top {r['top_date']} {r['top_share']:.0%}; w/o top2 {r['top2']} {r['wo2']['est']:+.3f} [{r['wo2']['lo']:+.3f},{r['wo2']['hi']:+.3f}]"
      f"; >=4g {r['ge4']['est']:+.3f} [{r['ge4']['lo']:+.3f},{r['ge4']['hi']:+.3f}]; halves {r['h1']['est']:+.3f}/{r['h2']['est']:+.3f}; seeds "+','.join(f'{x:+.2f}' for x in r['seeds']))
def fails(r):
    f=[]
    if not r['loso_ok']: f.append('LOSO')
    if np.isfinite(r.get('top_share',np.nan)) and r['top_share']>0.5: f.append('top date >50%')
    if not r['wo2_ok']: f.append('without top 2 dates')
    if not r['ge4_ok']: f.append('4+ game CI')
    if not r['seeds_ok']: f.append('seeds')
    if not r['halves_ok']: f.append('halves')
    return f
def call(rs):
    if any(r['empty'] for r in rs): return 'EMPTY'
    if all(r['lo']>0 for r in rs):
        fl=sorted(set(sum([fails(r) for r in rs],[]))); return 'SUPPORTED (in-sample)' if not fl else 'FRAGILE (fails '+', '.join(fl)+')'
    if all(r['hi']<0 for r in rs): return 'REFUTED'
    return 'INCONCLUSIVE'
def radj_g(s):
    g=s.groupby('date').agg(h=('hit','sum'),i=('imp','sum'))
    if len(g)==0 or g.i.sum()==0: return dict(R=np.nan,lo=np.nan,hi=np.nan,n=0,hits=0,hd=0),g
    I=np.random.default_rng(4545).integers(0,len(g),(NB,len(g))); hv=g.h.values; iv=g.i.values; bb=hv[I].sum(1)/iv[I].sum(1)
    return dict(R=float(hv.sum()/iv.sum()),lo=pct(bb,2.5),hi=pct(bb,97.5),n=len(g),hits=int(hv.sum()),hd=int((hv>0).sum())),g
def sel(t,b,band,arm): return t[(t.build==b)&(t.band==band)&(t.arm==arm)]
def rbat(m,b,band,arm):
    t=T[m,47]; s=sel(t,b,band,arm); r,g=radj_g(s); r['cell']=f'{m} {arm} {b}@{band}x'; r['build']=brate(m,47,b,band,arm)
    r['legs']=float(s.legs.median()) if len(s) else np.nan; r['maxgame']=float(s.maxgame.median()) if len(s) else np.nan; r['hitrate']=float(s.hit.mean()) if len(s) else np.nan
    r['empty']=bool(r['build']<0.10 or r['hd']<3)
    if r['n']==0 or r['hits']==0: return r
    lo_=[(g.h.sum()-g.h[k])/(g.i.sum()-g.i[k]) for k in g.index]; r['loso_min']=float(min(lo_)); sh=g.h/g.h.sum(); r['top_share']=float(sh.max()); r['top']=str(sh.idxmax())
    top2=list(sh.sort_values(ascending=False).index[:2]); r['wo2']=radj_g(s[~s.date.isin(top2)])[0]['R']
    r['h1']=radj_g(s[s.date<=SPLIT])[0]['R']; r['h2']=radj_g(s[s.date>SPLIT])[0]['R']; g4=radj_g(s[s.date.map(NG)>=4])[0]; r['ge4']=g4['R']; r['ge4_lo']=g4['lo']
    r['seeds']=[radj_g(sel(T[m,x],b,band,arm))[0]['R'] for x in SEEDS]
    return r
def rfmt(r):
    s=f"{r['cell']}: R_adj {r['R']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}], {r['hits']} hits on {r['hd']} of {r['n']} dates, hit {r['hitrate']:.2%}, build {r['build']:.0%}, legs {r['legs']}, max/game {r['maxgame']}"
    if 'loso_min' in r: s+=f"; LOSO min {r['loso_min']:.2f}; top {r['top']} {r['top_share']:.0%}; w/o top2 {r['wo2']:.2f}; halves {r['h1']:.2f}/{r['h2']:.2f}; >=4g lo {r['ge4_lo']:.2f}; seeds "+','.join(f'{x:.2f}' for x in r['seeds'])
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
            if not r['ge4_lo']>1: fl.append('4+ game CI')
        fl=sorted(set(fl)); return 'SUPPORTED above implied (in-sample)' if not fl else 'FRAGILE (fails '+', '.join(fl)+')'
    if all(r['hi']<1 for r in rs): return 'REFUTED (below implied)'
    return 'INCONCLUSIVE'


L.append('## T1 L06 pricing battery: 1-game vs 2-game 5x')
c1=[]
for m in ['ANCH10H','FIT','FLAT265','ANCH10']:
    for b in ['G1','G2']: r=rbat(m,b,5,'BASE'); L.append(rfmt(r)); RES[r['cell']]=r
    r=battery(m,'G1',5,'BASE','BASE',b2='G2'); L.append(fmt(r)); RES[r['cell']]=r
    if m!='ANCH10': c1.append(r)
cc=call(c1); below=all(RES[f'{m} BASE {b}@5x']['hi']<1 or RES[f'{m} BASE {b}@5x']['R']<1 for m in ['ANCH10H','FIT','FLAT265'] for b in ['G1','G2'])
CALLS['T1 1g-2g 5x (ANCH10H, FIT, FLAT265)']=(cc.replace('SUPPORTED (in-sample)','CANDIDATE (relative; arms below implied)') if below else cc)+'; R_adj 1g/2g: '+', '.join(f"{m} {RES[f'{m} BASE G1@5x']['R']:.2f}/{RES[f'{m} BASE G2@5x']['R']:.2f}" for m in ['ANCH10H','FIT','FLAT265','ANCH10'])
for m in ['ANCH10','FIT','FLAT265']:
    for band in [50,100]:
        r=rbat(m,'G1',band,'BASE'); L.append(rfmt(r)); RES[r['cell']]=r
CALLS['T1 1-game at 50x/100x']='; '.join(f"{m} build {RES[f'{m} BASE G1@50x']['build']:.0%}/{RES[f'{m} BASE G1@100x']['build']:.0%}" for m in ['ANCH10','FIT','FLAT265'])
L.append('## T2 1-game 5x pairs-first vs tier-1-first')
c2=[]
for m in ['ANCH10','ANCH10PH']:
    r=rbat(m,'G1',5,'PAIR'); L.append(rfmt(r)); RES[r['cell']]=r
    r=battery(m,'G1',5,'PAIR','BASE'); L.append(fmt(r)); RES[r['cell']]=r; c2.append(r)
CALLS['T2 1g pairs-first 5x']=call(c2)
L.append('## T3 L24 goals vs excess')
GF=S.GF[['gid','goals']].drop_duplicates('gid')
Q=P.merge(GF,on='gid',how='left'); Q['ex']=(1-Q.y)-(1-Q.no_ask); Q['H2']=(Q.date>SPLIT).astype(float)
L.append(f"legs with game goals: {int(Q.goals.notna().sum())} of {len(Q)}")
Q=Q.dropna(subset=['goals'])
def ols(q,cols):
    X=np.column_stack([np.ones(len(q))]+[q[c].values.astype(float) for c in cols]); return np.linalg.lstsq(X,q.ex.values,rcond=None)[0]
BYd={d_:g for d_,g in Q.groupby('date')}; ds=np.array(sorted(BYd))
br=ols(Q,['H2']); ba=ols(Q,['H2','goals'])
rng=np.random.default_rng(4747); bb=[]
for _ in range(1000):
    q=pd.concat([BYd[x] for x in rng.choice(ds,len(ds))])
    if q.H2.nunique()<2: continue
    bb.append((ols(q,['H2'])[1],ols(q,['H2','goals'])[1],ols(q,['H2','goals'])[2]))
bb=np.array(bb); ci=lambda j:(pct(bb[:,j],2.5),pct(bb[:,j],97.5))
L.append(f"raw H2 shift {br[1]:+.4f} [{ci(0)[0]:+.4f}, {ci(0)[1]:+.4f}]; goals-adjusted H2 shift {ba[1]:+.4f} [{ci(1)[0]:+.4f}, {ci(1)[1]:+.4f}]; excess per extra game goal {ba[2]:+.4f} [{ci(2)[0]:+.4f}, {ci(2)[1]:+.4f}]")
gh=Q.groupby('H2').agg(goals=('goals','mean')); L.append(f"mean game goals (leg-weighted): H1 {gh.goals.iloc[0]:.2f}, H2 {gh.goals.iloc[1]:.2f}")
Q['wk']=pd.to_datetime(Q.date).dt.to_period('W').astype(str)
wk=Q.groupby('wk').agg(ex=('ex','mean'),goals=('goals','mean'),n=('ex','size')); L.append('week (excess, mean game goals): '+'; '.join(f"{k[:10]} {r.ex:+.3f} {r.goals:.2f}" for k,r in wk.iterrows()))
from scipy.stats import spearmanr
dd=Q.groupby('date').agg(ex=('ex','mean'),goals=('goals','mean')); rho=spearmanr(dd.goals,dd.ex).statistic; L.append(f"date-level Spearman mean goals vs mean excess: {rho:+.3f} ({len(dd)} dates)")
adj=ba[1]; raw=br[1]; a_lo,a_hi=ci(1)
c3='TRACKS OUTCOMES' if (a_lo<=0<=a_hi and abs(adj)<=0.5*abs(raw)) else ('NOT OUTCOMES' if (not (a_lo<=0<=a_hi) and abs(adj)>=0.5*abs(raw)) else 'MIXED')
CALLS['T3 L24']=f"{c3} (raw {raw:+.4f}, goals-adjusted {adj:+.4f} [{a_lo:+.4f}, {a_hi:+.4f}]; rho {rho:+.2f})"
RES['T3']=dict(raw=raw,adj=adj,adj_ci=[a_lo,a_hi],per_goal=ba[2],rho=rho)
L.append('## T4 ladder on >=6-game slates (round 046 ANCH10 tickets)')
O46=G/'round_046'/'out'; T46={sd:pd.read_csv(O46/f'tickets_ANCH10_{sd}.csv') for sd in [46,4601,4602,4603,4604,4605]}
big=lambda s_:s_.date.map(NG)>=6
for band in [100,150]:
    s_=sel(T46[46],'G2',band,'BASE'); s_=s_[big(s_)]; r,g=radj_g(s_)
    sh=(g.h/g.h.sum()) if g.h.sum()>0 else g.h; top2=list(sh.sort_values(ascending=False).index[:2]) if g.h.sum()>0 else []
    r2=radj_g(s_[~s_.date.isin(top2)])[0]; sdv=[radj_g(sel(T46[x],'G2',band,'BASE').pipe(lambda q:q[big(q)]))[0]['R'] for x in [4601,4602,4603,4604,4605]]
    sd2=[]
    for x in [4601,4602,4603,4604,4605]:
        q=sel(T46[x],'G2',band,'BASE'); q=q[big(q)]; gq=q.groupby('date').hit.sum(); t2=list(gq.sort_values(ascending=False).index[:2]); sd2.append(radj_g(q[~q.date.isin(t2)])[0]['R'])
    L.append(f"G2@{band}x >=6 games: R_adj {r['R']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}], {r['hits']} hits on {r['hd']} of {r['n']} dates; top date share {float(sh.max()) if len(sh) else float('nan'):.0%}; w/o top 2 {top2}: {r2['R']:.2f} [{r2['lo']:.2f}, {r2['hi']:.2f}]; seeds {','.join(f'{x:.2f}' for x in sdv)}; seeds w/o top2 {','.join(f'{x:.2f}' for x in sd2)}")
    RES[f'T4 {band}']=dict(r=r,wo2=r2,seeds=sdv,seeds_wo2=sd2)
CALLS['T4 ladder big slates']=('few-date/small-slate artifact' if RES['T4 100']['wo2']['R']<1 and RES['T4 150']['wo2']['R']<1 else 'not explained by few dates')+f" (w/o top 2: 100x {RES['T4 100']['wo2']['R']:.2f}, 150x {RES['T4 150']['wo2']['R']:.2f})"
L.append('## T5 L16 fair-maker bucket pricing, 2-game 50x')
c5={}
for m in ['ZEROB','ZERO']:
    r=battery(m,'G2',50,'PAIR','BASE'); L.append(fmt(r)); RES[r['cell']]=r; c5[m]=r
r=c5['ZEROB']; CALLS['T5 L16 bucket half-lift']=('REFUTED' if r['hi']<0 else call([r]))+f" ({r['est']:+.3f} [{r['lo']:+.3f}, {r['hi']:+.3f}]; ZERO ref {c5['ZERO']['est']:+.3f})"
L.append('## Who missed (main seed, ANCH10 + FLAT265 + ZEROB tickets)')
t=pd.concat([T['ANCH10',47],T['FLAT265',47],T['ZEROB',47]]); lost=t[t.hit==0]; kills=collections.Counter()
for d_,bs_ in zip(lost.date,lost.bust.fillna('')):
    for pk in bs_.split(';'):
        if pk: kills[(d_,pk)]+=1
P['pk']=P.gid.astype(str)+':'+P.pn
info=P.merge(GF,on='gid',how='left').groupby(['date','pk']).agg(title=('title',lambda x:' / '.join(sorted(set(x)))[:50]),ser=('series',lambda x:'/'.join(sorted(set(s_[-3:] for s_ in x)))),team=('team','first'),opp=('opp','first'),ask=('no_ask','max'),role=('role','first'),goals=('goals','first'))
for (d_,pk),k in kills.most_common(12):
    i=info.loc[(d_,pk)]; L.append(f"{d_} {i.title} [{i.ser}] ({i.team} vs {i.opp}, {i.role}, ask {i.ask:.2f}, game goals {i.goals}): killed {k}")
kg=pd.DataFrame([(d_,pk,k) for (d_,pk),k in kills.items()],columns=['date','pk','k']).merge(info.reset_index()[['date','pk','goals']],on=['date','pk'],how='left')
L.append(f"killing legs' game goals (ticket-weighted mean): {np.average(kg.goals.fillna(kg.goals.mean()),weights=kg.k):.2f} vs all-leg mean {Q.goals.mean():.2f}")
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
