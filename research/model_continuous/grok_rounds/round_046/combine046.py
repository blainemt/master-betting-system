#!/usr/bin/env python3
"""Round 046 scoring per PREREG.md."""
import sys, json, numpy as np, pandas as pd, collections
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent; O=H/'out'
sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S
P=S.P[S.P.date<='2026-12-14'].copy(); NG=P.groupby('date').gid.nunique().to_dict()
SEEDS=[4601,4602,4603,4604,4605]; NB=2000; SPLIT='2026-11-18'; L=[]; RES={}; CALLS={}
MKS=['ANCH10','ZERO']
T={}; F={}
for m in MKS:
    for s in [46]+SEEDS: T[m,s]=pd.read_csv(O/f'tickets_{m}_{s}.csv'); F[m,s]=pd.read_csv(O/f'feas_{m}_{s}.csv')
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
    t=T[m,46]; w=paired(t,b,band,a,c,b2)
    r=de(w); r['cell']=f'{m} {a}{"" if b2 is None else "("+b+")"}-{c}{"" if b2 is None else "("+b2+")"} {b}@{band}x'; r['build_a']=brate(m,46,b,band,a); r['build_b']=brate(m,46,b2 or b,band,c)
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
    t=T[m,46]; s=sel(t,b,band,arm); r,g=radj_g(s); r['cell']=f'{m} {arm} {b}@{band}x'; r['build']=brate(m,46,b,band,arm)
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

# ---------------- T1 L24 ----------------
L.append('## T1 L24 capture timing')
Q=P.copy(); Q['bust']=1-Q.y; Q['ex']=Q.bust-(1-Q.no_ask); Q['H2']=Q.date>SPLIT
Q['lead']=(pd.to_datetime(Q.tipd,utc=True)-pd.to_datetime(Q.capT,utc=True)).dt.total_seconds()/3600
Q['lb']=pd.cut(Q.lead,[-1e9,2,6,12,24,48,1e9],labels=['<=2','2-6','6-12','12-24','24-48','>48']).astype(str)
Q['wk']=pd.to_datetime(Q.date).dt.to_period('W').astype(str)
GR={'2+ rungs':Q.k==2,'3+ rungs':Q.k==3,'1+ rungs':Q.k==1,'asks > .93':Q.no_ask>0.93,'PP defense':Q.role=='D_PP','AST 2+ .84-.90 TOP/D_PP':(Q.series=='KXNHLAST')&(Q.k==2)&(Q.no_ask>=0.84)&(Q.no_ask<=0.90)&Q.role.isin(['TOP','D_PP'])}
for nm,m in GR.items(): Q['g_'+nm]=m.values
dates1=np.array(sorted(Q[~Q.H2].date.unique())); dates2=np.array(sorted(Q[Q.H2].date.unique()))
BY={d:g for d,g in Q.groupby('date')}
W=Q.lb.value_counts(normalize=True)
def stats(q,group=None):
    """raw H2-H1, lead-adjusted H2-H1; if group: (group-pool) relative excess per half, lead-adjusted."""
    out={}
    a=q[~q.H2]; b=q[q.H2]
    if group is None:
        out['raw']=b.ex.mean()-a.ex.mean(); out['h1']=a.ex.mean(); out['h2']=b.ex.mean()
        m1=a.groupby('lb').ex.mean(); m2=b.groupby('lb').ex.mean(); bins=[x for x in m1.index if x in m2.index]; w=W[bins]/W[bins].sum()
        out['adj']=float(((m2[bins]-m1[bins])*w).sum())
    else:
        for h,x in (('h1',a),('h2',b)):
            g=x[x['g_'+group]]; mg=g.groupby('lb').ex.mean(); mp=x.groupby('lb').ex.mean(); bins=[k for k in mg.index if (g.lb==k).sum()>=5]; w=W[bins]/W[bins].sum()
            out[h]=float(((mg[bins]-mp[bins])*w).sum()) if bins else np.nan
            out[h+'_raw']=float(g.ex.mean()-x.ex.mean())
    return out
def boot(group=None):
    rng=np.random.default_rng(4646); res=[]
    for _ in range(1000):
        d1=rng.choice(dates1,len(dates1)); d2=rng.choice(dates2,len(dates2))
        q=pd.concat([BY[d] for d in np.concatenate([d1,d2])]); res.append(stats(q,group))
    return pd.DataFrame(res)
st=stats(Q); bs=boot()
ci=lambda c:(pct(bs[c],2.5),pct(bs[c],97.5))
L.append(f"pool excess H1 {st['h1']:+.4f} [{ci('h1')[0]:+.4f}, {ci('h1')[1]:+.4f}], H2 {st['h2']:+.4f} [{ci('h2')[0]:+.4f}, {ci('h2')[1]:+.4f}]; raw shift {st['raw']:+.4f} [{ci('raw')[0]:+.4f}, {ci('raw')[1]:+.4f}]; lead-adjusted shift {st['adj']:+.4f} [{ci('adj')[0]:+.4f}, {ci('adj')[1]:+.4f}]")
t1=Q.groupby(['lb','H2']).agg(n=('ex','size'),ex=('ex','mean')).unstack(); L.append('lead bin x half (n, excess): '+'; '.join(f"{k}: H1 {int(r[('n',False)]) if r[('n',False)]==r[('n',False)] else 0} {r[('ex',False)]:+.3f}, H2 {int(r[('n',True)]) if r[('n',True)]==r[('n',True)] else 0} {r[('ex',True)]:+.3f}" for k,r in t1.iterrows()))
wk=Q.groupby('wk').agg(n=('ex','size'),ex=('ex','mean'),lead=('lead','median'),dates=('date','nunique')); L.append('week (n, excess, median lead h, dates): '+'; '.join(f"{k[:10]}: {int(r.n)} {r.ex:+.3f} {r.lead:.1f}h {int(r.dates)}d" for k,r in wk.iterrows()))
if np.sign(ci('adj')[0])==np.sign(ci('adj')[1]) and abs(st['adj'])>=0.5*abs(st['raw']): c1='NOT TIMING'
elif ci('adj')[0]<=0<=ci('adj')[1] and abs(st['adj'])<=0.5*abs(st['raw']): c1='CAPTURE-TIMING ARTIFACT'
else: c1='MIXED'
CALLS['T1 L24 shift']=f"{c1} (raw {st['raw']:+.4f}, lead-adjusted {st['adj']:+.4f} [{ci('adj')[0]:+.4f}, {ci('adj')[1]:+.4f}])"
RES['T1']=dict(st=st,adj_ci=ci('adj'),raw_ci=ci('raw'))
for nm in GR:
    sg=stats(Q,nm); bg=boot(nm); c=lambda k:(pct(bg[k],2.5),pct(bg[k],97.5))
    tr=(np.sign(sg['h1'])==np.sign(sg['h2'])) and (c('h2')[0]>0 or c('h2')[1]<0)
    L.append(f"group {nm} (n {int(Q['g_'+nm].sum())}): lead-adjusted group-minus-pool excess H1 {sg['h1']:+.4f} [{c('h1')[0]:+.4f}, {c('h1')[1]:+.4f}], H2 {sg['h2']:+.4f} [{c('h2')[0]:+.4f}, {c('h2')[1]:+.4f}] (raw {sg['h1_raw']:+.4f}/{sg['h2_raw']:+.4f}) -> {'transfers' if tr else 'does not transfer'}")
    CALLS[f'T1 trim {nm}']='transfers' if tr else 'does not transfer'
# ---------------- T2 L16 lift ----------------
L.append('## T2 L16 lift of used pairs')
P['pk']=P.gid.astype(str)+':'+P.pn
two=[]
for (d_,pk),g in P.groupby(['date','pk']):
    if len(g)==2 and set(g.series)=={'KXNHLPTS','KXNHLAST'}:
        a=g[g.series=='KXNHLPTS'].iloc[0]; b=g[g.series=='KXNHLAST'].iloc[0]
        two.append((d_,pk,int(a.y),int(b.y),int(a.k),int(b.k),float(max(a.no_ask,b.no_ask))))
TW=pd.DataFrame(two,columns=['date','pk','yp','ya','kp','ka','maxask'])
use=collections.Counter()
for sd in [46]+SEEDS:
    t=T['ZERO',sd]; t=t[(t.arm=='PAIR')&(t.build=='G2')&(t.band==50)]
    for d_,ps in zip(t.date,t.pairs.fillna('')):
        for p in ps.split(';'):
            if p: use[(d_,p)]+=1
TW['w']=[use.get((d_,p),0) for d_,p in zip(TW.date,TW.pk)]
L.append(f"2-leg PTS+AST player-games in pool: {len(TW)}; used by PAIR tickets: {int((TW.w>0).sum())}; share of ticket pair-uses that are 2-leg groups: {TW.w.sum()/max(1,sum(use.values())):.0%}")
def lift(df,wcol=None):
    w=df[wcol].values.astype(float) if wcol else np.ones(len(df))
    if w.sum()==0: return np.nan
    pb=(w*(df.yp*df.ya)).sum()/w.sum(); pp=(w*df.yp).sum()/w.sum(); pa=(w*df.ya).sum()/w.sum(); return float(np.log(pb/(pp*pa)))
def liftci(df,wcol=None):
    ds=df.date.unique(); BYd={d:g for d,g in df.groupby('date')}; rng=np.random.default_rng(4647); r=[]
    for _ in range(1000): r.append(lift(pd.concat([BYd[d] for d in rng.choice(ds,len(ds))]),wcol))
    return lift(df,wcol),pct(r,2.5),pct(r,97.5)
BK={'all':TW.index==TW.index,'both 2+':(TW.kp==2)&(TW.ka==2),'any 1+':(TW.kp==1)|(TW.ka==1),'any 3+':(TW.kp>=3)|(TW.ka>=3),'max ask <= .90':TW.maxask<=0.90,'max ask > .90':TW.maxask>0.90}
for nm,m in BK.items():
    sub=TW[m]; u=liftci(sub); w=liftci(sub,'w') if sub.w.sum()>0 else (np.nan,np.nan,np.nan)
    L.append(f"lift {nm}: n {len(sub)} (used {int((sub.w>0).sum())}, uses {int(sub.w.sum())}); ln lift unweighted {u[0]:+.4f} [{u[1]:+.4f}, {u[2]:+.4f}]; usage-weighted {w[0]:+.4f} [{w[1]:+.4f}, {w[2]:+.4f}]; half-lift {w[0]/2:+.4f} vs e* +0.032 / +0.015")
    RES[f'T2 {nm}']=dict(n=len(sub),u=u,w=w)
wa=RES['T2 all']['w']; CALLS['T2 L16 lift']=f"usage-weighted ln lift {wa[0]:+.4f} [{wa[1]:+.4f}, {wa[2]:+.4f}]; half of it {wa[0]/2:+.4f} vs breakeven +0.032 (all) / +0.015 (w/o top 2): "+('a half-lift charge exceeds both breakevens' if wa[0]/2>0.032 else ('a half-lift charge exceeds the w/o-top-2 breakeven only' if wa[0]/2>0.015 else 'a half-lift charge is below both breakevens'))
# ---------------- T3 ladder ----------------
L.append('## T3 band ladder, 2-game tier-1-first, ANCH10')
LAD=[20,50,100,150,200]
for b in LAD: r=rbat('ANCH10','G2',b,'BASE'); L.append(rfmt(r)); RES[r['cell']]=r; CALLS[f'T3 G2@{b}x']=rcall([r])
seedR={sd:[radj_g(sel(T['ANCH10',sd],'G2',b,'BASE'))[0]['R'] for b in LAD] for sd in [46]+SEEDS}
for sd,v in seedR.items(): L.append(f"seed {sd}: "+', '.join(f'{b}x {x:.2f}' for b,x in zip(LAD,v)))
mono=sum(1 for v in seedR.values() if v[1]<v[2]<max(v[3],v[4]) )
top=200 if RES['ANCH10 BASE G2@200x']['build']>=0.10 else 150
def jointdiff(bh,bl):
    t=T['ANCH10',46]; gh=sel(t,'G2',bh,'BASE').groupby('date').agg(h=('hit','sum'),i=('imp','sum')); gl=sel(t,'G2',bl,'BASE').groupby('date').agg(h=('hit','sum'),i=('imp','sum'))
    ds=sorted(set(gh.index)|set(gl.index)); gh=gh.reindex(ds).fillna(0); gl=gl.reindex(ds).fillna(0)
    I=np.random.default_rng(4648).integers(0,len(ds),(NB,len(ds)))
    rh=gh.h.values[I].sum(1)/gh.i.values[I].sum(1); rl=gl.h.values[I].sum(1)/gl.i.values[I].sum(1); dd=rh-rl
    return float(gh.h.sum()/gh.i.sum()-gl.h.sum()/gl.i.sum()),pct(dd,2.5),pct(dd,97.5)
jd=jointdiff(top,50); L.append(f"R_adj({top}x) - R_adj(50x): {jd[0]:+.2f} [{jd[1]:+.2f}, {jd[2]:+.2f}]; monotone 50<100<max(150,200) on {mono}/6 seeds")
CALLS['T3 ladder']=('keeps rising' if mono>=4 and jd[1]>0 else 'does not keep rising')+f" (monotone on {mono}/6 seeds; R{top}-R50 {jd[0]:+.2f} [{jd[1]:+.2f}, {jd[2]:+.2f}])"
# ---------------- T4 1g vs 2g ----------------
L.append('## T4 1-game vs 2-game, ANCH10')
for band in [5,10]:
    for b in ['G1','G2']: r=rbat('ANCH10',b,band,'BASE'); L.append(rfmt(r)); RES[r['cell']]=r
    r=battery('ANCH10','G1',band,'BASE','BASE',b2='G2'); L.append(fmt(r)); RES[r['cell']]=r
    CALLS[f'T4 1g-2g {band}x']=call([r])+f"; R_adj 1g {RES[f'ANCH10 BASE G1@{band}x']['R']:.2f} vs 2g {RES[f'ANCH10 BASE G2@{band}x']['R']:.2f}"
# ---------------- Who missed ----------------
L.append('## Who missed (main seed, ANCH10 ladder + 1g/2g tickets)')
t=T['ANCH10',46]; lost=t[t.hit==0]; kills=collections.Counter()
for d_,bs_ in zip(lost.date,lost.bust.fillna('')):
    for pk in bs_.split(';'):
        if pk: kills[(d_,pk)]+=1
info=P.assign(lead=(pd.to_datetime(P.tipd,utc=True)-pd.to_datetime(P.capT,utc=True)).dt.total_seconds()/3600).groupby(['date','pk']).agg(title=('title',lambda x:' / '.join(sorted(set(x)))[:50]),ser=('series',lambda x:'/'.join(sorted(set(s_[-3:] for s_ in x)))),team=('team','first'),opp=('opp','first'),ask=('no_ask','max'),role=('role','first'),lead=('lead','median'))
for (d_,pk),k in kills.most_common(12):
    i=info.loc[(d_,pk)]; L.append(f"{d_} {i.title} [{i.ser}] ({i.team} vs {i.opp}, {i.role}, ask {i.ask:.2f}, captured {i.lead:.1f}h before tip): killed {k}")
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
