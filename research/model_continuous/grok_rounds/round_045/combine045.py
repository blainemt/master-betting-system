#!/usr/bin/env python3
"""Round 045 scoring per PREREG.md (battery incl. pass-158 top-2-date check)."""
import sys, json, numpy as np, pandas as pd, collections
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent; O=H/'out'
sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S
P=S.P[S.P.date<='2026-12-14'].copy(); NG=P.groupby('date').gid.nunique().to_dict()
SEEDS=[4501,4502,4503,4504,4505]; NB=2000; SPLIT='2026-11-18'; L=[]; RES={}; CALLS={}
MKS=['FIT','ZERO','E010','E020','E031','E045','E068','E100','ANCH','ANCH10','ANCH10H']
T={}; F={}
for m in MKS:
    for s in [45]+SEEDS: T[m,s]=pd.read_csv(O/f'tickets_{m}_{s}.csv'); F[m,s]=pd.read_csv(O/f'feas_{m}_{s}.csv')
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
    t=T[m,45]; w=paired(t,b,band,a,c,b2)
    r=de(w); r['cell']=f'{m} {a}{"" if b2 is None else "("+b+")"}-{c}{"" if b2 is None else "("+b2+")"} {b}@{band}x'; r['build_a']=brate(m,45,b,band,a); r['build_b']=brate(m,45,b2 or b,band,c)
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
    t=T[m,45]; s=sel(t,b,band,arm); r,g=radj_g(s); r['cell']=f'{m} {arm} {b}@{band}x'; r['build']=brate(m,45,b,band,arm)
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
RU=json.load(open(O/'rules.json')); L.append('rules: '+json.dumps(RU))
L.append('## T1 refit maxgame slope (fills maxgame>=10), anchored at 2.65')
for b,band in [('G2',50),('G2',100)]:
    rs={m:rbat(m,b,band,'BASE') for m in ['ANCH10','ANCH10H','ANCH']}
    for m,r in rs.items(): L.append(rfmt(r)); RES[r['cell']]=r
    CALLS[f'T1 BASE {b}@{band}x']=rcall([rs['ANCH10'],rs['ANCH10H']])
L.append('## T2 DROP2 (1+ rungs / >.93 asks if first-half excess > pool) vs BASE, second half')
if not any(v['drop'] for v in RU['groups'].values()): CALLS['T2']='NOT RUN'
else:
    for b,band in [('G2',50),('G3',500)]:
        rs={m:battery(m,b,band,'DROP2','BASE',halves=False) for m in ['FIT','ZERO']}
        for m,r in rs.items(): L.append(fmt(r)); RES[r['cell']]=r
        CALLS[f'T2 {b}@{band}x']=call([rs['FIT'],rs['ZERO']])
L.append('## T3 CAP own R_adj (ZERO)')
for b in ['G4','G5']:
    for arm in ['CAP','BASE']: r=rbat('ZERO',b,250,arm); L.append(rfmt(r)); RES[r['cell']]=r
CALLS['T3 CAP 4g+5g 250x']=rcall([RES['ZERO CAP G4@250x'],RES['ZERO CAP G5@250x']])
L.append('## T4 pairs-term breakeven, PAIR vs BASE 2-game 50x')
EG=[('FIT',-0.0137),('ZERO',0.0),('E010',0.010),('E020',0.020),('E031',0.031),('E045',0.045),('E068',0.068),('E100',0.100)]
def curve(seed,excl=()):
    dms={}
    for m,e in EG:
        w=paired(T[m,seed],'G2',50,'PAIR','BASE'); w=w[~w.date.isin(excl)]; dms[e]=w.groupby('date').d.mean()
    return pd.DataFrame(dms)
def cross(ev,vals):
    for i in range(len(ev)-1):
        if vals[i]>0 and vals[i+1]<=0: return ev[i]+(ev[i+1]-ev[i])*vals[i]/(vals[i]-vals[i+1])
    return -np.inf if vals[0]<=0 else np.inf
BR={e:(brate(m,45,'G2',50,'PAIR'),brate(m,45,'G2',50,'BASE')) for m,e in EG}
for tag,excl in [('all dates',()),('without Dec 2 and Nov 9',('2026-12-02','2026-11-09'))]:
    C=curve(45,excl); ev=list(C.columns); means=np.nanmean(C.values,0)
    I=np.random.default_rng(4547).integers(0,len(C),(NB,len(C))); bs=np.array([cross(ev,np.nan_to_num(np.nanmean(C.values[ix],0))) for ix in I])
    es=cross(ev,means); sd=[cross(ev,np.nanmean(curve(x,excl).values,0)) for x in SEEDS]
    lo,hi=pct(np.clip(bs,-1,1),2.5),pct(np.clip(bs,-1,1),97.5)
    L.append(f"T4 {tag}: diff by e (dates, build PAIR/BASE): "+', '.join(f'{e:+.4f}: {v:+.3f} ({int(C[e].notna().sum())}d, {BR[e][0]:.0%}/{BR[e][1]:.0%})' for e,v in zip(ev,means))+f" | breakeven e* {es:+.4f} [{lo:+.4f}, {hi:+.4f}] (±1 = outside grid); seeds "+','.join(f'{x:+.4f}' for x in sd))
    RES[f'T4 {tag}']=dict(curve=dict(zip(map(str,ev),map(float,means))),estar=float(es),lo=lo,hi=hi,seeds=[float(x) for x in sd])
for m in ['ZERO','FIT','E031']:
    r=battery(m,'G2',50,'PAIR','BASE'); L.append(fmt(r)); RES[r['cell']]=r
CALLS['T4 L16 pass-158 (ZERO, FIT)']=call([RES['ZERO PAIR-BASE G2@50x'],RES['FIT PAIR-BASE G2@50x']])
r4=RES['T4 all dates']; CALLS['T4 breakeven']=f"e* {r4['estar']:+.4f} [{r4['lo']:+.4f}, {r4['hi']:+.4f}]; "+('needs makers to under-charge overlap (CI upper < +0.068)' if r4['hi']<0.068 else 'CI reaches the full lift')
L.append('## T5 1-game vs 2-game tier-1-first')
for band in [50,20]:
    for m in ['ANCH10','ANCH']:
        for b in ['G1','G2']: r=rbat(m,b,band,'BASE'); L.append(rfmt(r)); RES[r['cell']]=r
        r=battery(m,'G1',band,'BASE','BASE',b2='G2'); L.append(fmt(r)); RES[r['cell']]=r
    CALLS[f'T5 1g-2g {band}x (ANCH10)']=call([RES[f'ANCH10 BASE(G1)-BASE(G2) G1@{band}x']])+f"; R_adj 1g {RES[f'ANCH10 BASE G1@{band}x']['R']:.2f} vs 2g {RES[f'ANCH10 BASE G2@{band}x']['R']:.2f}"
L.append('## Who missed (main seed: ZERO, ANCH10 tickets)')
t=pd.concat([T['ZERO',45],T['ANCH10',45]]); lost=t[t.hit==0]; kills=collections.Counter()
for d_,bs in zip(lost.date,lost.bust.fillna('')):
    for pk in bs.split(';'):
        if pk: kills[(d_,pk)]+=1
P['pk']=P.gid.astype(str)+':'+P.pn
info=P.groupby(['date','pk']).agg(title=('title',lambda x:' / '.join(sorted(set(x)))[:50]),ser=('series',lambda x:'/'.join(sorted(set(s[-3:] for s in x)))),team=('team','first'),opp=('opp','first'),home=('home','first'),ask=('no_ask','max'),role=('role','first'))
for (d_,pk),k in kills.most_common(12):
    i=info.loc[(d_,pk)]; L.append(f"{d_} {i.title} [{i.ser}] ({i.team} vs {i.opp}, {'home' if i.team==i.home else 'away'}, {i.role}, ask {i.ask:.2f}): killed {k}")
Q=P.copy(); Q['bust']=1-Q.y; Q['imp']=1-Q.no_ask; Q['h']=np.where(Q.date<=SPLIT,'H1','H2'); Q['askb']=pd.cut(Q.no_ask,[0,0.84,0.87,0.90,0.93,1.0])
for col in ['k','askb','role']:
    g=Q.groupby([col,'h'],observed=True).agg(n=('bust','size'),bust=('bust','mean'),imp=('imp','mean')); g['ex']=g.bust-g.imp
    L.append(f"excess by {col} x half: "+'; '.join(f"{k}: n {int(r.n)} {r.ex:+.3f}" for k,r in g.iterrows() if r.n>=50))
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
