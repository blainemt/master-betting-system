#!/usr/bin/env python3
"""Round 043 scoring per PREREG.md: paired date-equal comparisons + section 2.2 battery; C4 R_adj; C3 rollover; Who missed."""
import sys, json, numpy as np, pandas as pd, collections
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent; O=H/'out'
sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S
P=S.P[S.P.date<='2026-12-14'].copy(); NG=P.groupby('date').gid.nunique().to_dict()
SEEDS=[4301,4302,4303,4304,4305]; NB=2000; SPLIT='2026-11-18'; L=[]; RES={}
def ld(m,s): return pd.read_csv(O/f'tickets_{m}_{s}.csv'), pd.read_csv(O/f'feas_{m}_{s}.csv')
T={}; F={}
for m in ['FIT','ZERO','CORRH','CORR','FLAT265','FLAT331']:
    for s in [43]+SEEDS: T[m,s],F[m,s]=ld(m,s)
def pct(x,q): x=np.asarray(x,float); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
def paired(t,b,band,a,c):
    s=t[(t.build==b)&(t.band==band)]
    x=s[s.arm==a].set_index(['date','draw'])[['pnl','hit']]; y=s[s.arm==c].set_index(['date','draw'])[['pnl','hit']]
    w=x.join(y,lsuffix='_a',rsuffix='_b',how='inner').reset_index(); w['d']=w.pnl_a-w.pnl_b; return w
def de(w):
    if len(w)==0: return dict(est=np.nan,lo=np.nan,hi=np.nan,n=0)
    dm=w.groupby('date').d.mean(); v=dm.values; I=np.random.default_rng(4343).integers(0,len(v),(NB,len(v))); b=v[I].mean(1)
    return dict(est=float(v.mean()),lo=pct(b,2.5),hi=pct(b,97.5),n=len(v))
def brate(m,s,b,band,arm):
    f=F[m,s]; f=f[(f.build==b)&(f.band==band)&(f.arm==arm)]; return float(f.built.mean()) if len(f) else 0.0
def battery(m,b,band,a,c):
    t=T[m,43]; w=paired(t,b,band,a,c); r=de(w); r['cell']=f'{m} {a}-{c} {b}@{band}x'
    r['build_a']=brate(m,43,b,band,a); r['build_b']=brate(m,43,b,band,c)
    r['hitdates']=len(set(w[w.hit_a==1].date)|set(w[w.hit_b==1].date)); r['hits_a']=int(w.hit_a.sum()); r['hits_b']=int(w.hit_b.sum())
    if len(w)==0: r['empty']=True; return r
    sg=np.sign(r['est']) if r['est']!=0 else 1.0
    dm=w.groupby('date').d.mean(); n=len(dm)
    lo_=[(dm.sum()-dm[k])/(n-1) for k in dm.index] if n>1 else [np.nan]
    r['loso_min']=float(np.nanmin(lo_)); r['loso_max']=float(np.nanmax(lo_)); r['loso_ok']=bool(all(np.sign(x)==sg and x!=0 for x in lo_))
    tot=sg*dm.sum(); r['top_date']=str((sg*dm).idxmax()); r['top_share']=float((sg*dm).max()/tot) if tot>0 else np.nan
    r['ge4']=de(w[w.date.map(NG)>=4]); r['h1']=de(w[w.date<=SPLIT]); r['h2']=de(w[w.date>SPLIT])
    r['seeds']=[de(paired(T[m,s],b,band,a,c))['est'] for s in SEEDS]
    r['seeds_ok']=bool(all(np.sign(x)==sg and x!=0 for x in r['seeds']))
    r['halves_ok']=bool(all(np.isfinite(h['est']) and np.sign(h['est'])==sg and h['est']!=0 for h in (r['h1'],r['h2'])))
    r['ge4_ok']=bool(np.isfinite(r['ge4']['est']) and np.sign(r['ge4']['est'])==sg)
    r['empty']=bool(min(r['build_a'],r['build_b'])<0.10 or r['hitdates']<3)
    return r
def fmt(r):
    if r.get('n',0)==0: return f"{r['cell']}: no matched tickets (build {r['build_a']:.0%}/{r['build_b']:.0%})"
    s=f"{r['cell']}: {r['est']:+.3f} [{r['lo']:+.3f}, {r['hi']:+.3f}] {r['n']}d, build {r['build_a']:.0%}/{r['build_b']:.0%}, hits {r['hits_a']}/{r['hits_b']} on {r['hitdates']} dates"
    if 'loso_min' in r:
        s+=f"; LOSO [{r['loso_min']:+.3f},{r['loso_max']:+.3f}] ok={r['loso_ok']}; top {r['top_date']} {r['top_share']:.0%}; >=4g {r['ge4']['est']:+.3f} [{r['ge4']['lo']:+.3f},{r['ge4']['hi']:+.3f}]; halves {r['h1']['est']:+.3f}/{r['h2']['est']:+.3f}; seeds "+','.join(f'{x:+.2f}' for x in r['seeds'])
    return s
def passes(r): return r.get('n',0)>0 and not r['empty'] and r['lo']>0
def battery_fails(r):
    f=[]
    if not r['loso_ok']: f.append('LOSO')
    if np.isfinite(r.get('top_share',np.nan)) and r['top_share']>0.5: f.append('top date >50%')
    if not r['ge4_ok']: f.append('>=4-game')
    if not r['seeds_ok']: f.append('seeds')
    if not r['halves_ok']: f.append('halves')
    return f
def call(rs,robust=None):
    if any(r.get('n',0)==0 or r['empty'] for r in rs): return 'EMPTY'
    if all(passes(r) for r in rs):
        fl=sorted(set(sum([battery_fails(r) for r in rs],[])))
        c='SUPPORTED (in-sample)' if not fl else 'FRAGILE (fails '+', '.join(fl)+')'
        if robust is not None and not fl: c+=' ROBUST' if all(passes(r) for r in robust) else ' (not robust to correlation charge)'
        return c
    if all(r['hi']<0 for r in rs): return 'REFUTED'
    return 'INCONCLUSIVE'
CALLS={}
L.append('## C1 CAP (one leg per player) vs BASE, more games')
for b,band in [('G3',100),('G4',250),('G5',500),('G6',1000)]:
    rs={m:battery(m,b,band,'CAP','BASE') for m in ['FIT','ZERO','CORRH','CORR']}
    for m in rs: L.append(fmt(rs[m])); RES[rs[m]['cell']]=rs[m]
    CALLS[f'C1 {b}@{band}x']=call([rs['FIT'],rs['ZERO']],[rs['CORRH'],rs['CORR']])
L.append('## C2 PAIRLO (pairs both legs <=.90 first) vs BASE')
for band in [50,100]:
    rs={m:battery(m,'G2',band,'PAIRLO','BASE') for m in ['ZERO','CORRH','FIT']}
    for m in rs: L.append(fmt(rs[m])); RES[rs[m]['cell']]=rs[m]
    CALLS[f'C2 G2@{band}x']=call([rs['ZERO'],rs['CORRH']])
L.append('## C3 LOW (lowest asks first) vs BASE')
for band in [50,100]:
    rs={m:battery(m,'G2',band,'LOW','BASE') for m in ['FIT','ZERO','CORRH']}
    for m in rs: L.append(fmt(rs[m])); RES[rs[m]['cell']]=rs[m]
    CALLS[f'C3 G2@{band}x'+(' (secondary)' if band==100 else '')]=call([rs['FIT'],rs['ZERO']])
def legs_summary(m,b,band,arms):
    t=T[m,43]; s=t[(t.build==b)&(t.band==band)]
    return '; '.join(f"{a}: median legs {s[s.arm==a].legs.median():.0f}, mean ask {s[s.arm==a]['mask'].mean():.3f}, hit {s[s.arm==a].hit.mean():.3%}, R_adj {s[s.arm==a].hit.sum()/s[s.arm==a].imp.sum():.2f}" for a in arms)
L.append('C3 shape ZERO 50x: '+legs_summary('ZERO','G2',50,['BASE','LOW','PAIRLO']))
def roll(m,s,a,c):
    t=T[m,s]; x=t[(t.build=='G2')&(t.band==50)]; ds=sorted(x.date.unique()); rows=[]
    for d1,d2 in zip(ds[:-1],ds[1:]):
        def r_(arm):
            a1=x[(x.date==d1)&(x.arm==arm)].set_index('draw'); a2=x[(x.date==d2)&(x.arm==arm)].set_index('draw')
            j=a1[['hit','pay']].join(a2[['hit','pay']],lsuffix='1',rsuffix='2',how='inner'); return j.hit1*j.hit2*j.pay1*j.pay2-1
        ra=r_(a); rc=r_(c); j=pd.concat([ra.rename('a'),rc.rename('c')],axis=1,join='inner')
        if len(j): rows.append((d1,(j.a-j.c).mean(),ra.mean(),rc.mean()))
    v=np.array([r[1] for r in rows]); I=np.random.default_rng(4344).integers(0,len(v),(NB,len(v))); b=v[I].mean(1)
    return dict(est=float(v.mean()),lo=pct(b,2.5),hi=pct(b,97.5),n=len(v),pnl_a=float(np.mean([r[2] for r in rows])),pnl_c=float(np.mean([r[3] for r in rows])),
                top_share=float(np.max(v)/v.sum()) if v.sum()>0 else np.nan, pos_pairs=int((v>0).sum()))
for m in ['ZERO','FIT']:
    r=roll(m,43,'LOW','BASE'); sd=[roll(m,s,'LOW','BASE')['est'] for s in SEEDS]; r['seeds']=sd; RES[f'C3 rollover {m}']=r
    L.append(f"C3 50x two-day rollover LOW-BASE {m}: {r['est']:+.3f} [{r['lo']:+.3f}, {r['hi']:+.3f}] over {r['n']} date pairs ({r['pos_pairs']} positive); LOW mean {r['pnl_a']:+.3f}, BASE mean {r['pnl_c']:+.3f}; top pair share {r['top_share']:.0%}; seeds "+','.join(f'{x:+.2f}' for x in sd))
rr=RES['C3 rollover ZERO']; rf=RES['C3 rollover FIT']
CALLS['C3 rollover']=('SUPPORTED (in-sample)' if rr['lo']>0 and rf['lo']>0 and all(x>0 for x in rr['seeds']+rf['seeds']) and not (rr['top_share']>0.5) else ('FRAGILE' if rr['lo']>0 and rf['lo']>0 else ('REFUTED' if rr['hi']<0 and rf['hi']<0 else 'INCONCLUSIVE')))
L.append('## C4 2-game 250x tier-1-first, R_adj = hits / sum(1/pay)')
def radj(t,mask=None):
    s=t[(t.build=='G2')&(t.band==250)&(t.arm=='BASE')]
    if mask is not None: s=s[mask(s)]
    g=s.groupby('date').agg(h=('hit','sum'),i=('imp','sum')); 
    if len(g)==0: return dict(R=np.nan,lo=np.nan,hi=np.nan,n=0,hits=0,hd=0)
    I=np.random.default_rng(4345).integers(0,len(g),(NB,len(g))); hv=g.h.values; iv=g.i.values; b=hv[I].sum(1)/iv[I].sum(1)
    return dict(R=float(hv.sum()/iv.sum()),lo=pct(b,2.5),hi=pct(b,97.5),n=len(g),hits=int(hv.sum()),hd=int((hv>0).sum()),g=g)
for m in ['FLAT265','FLAT331','ZERO','FIT']:
    t=T[m,43]; r=radj(t); g=r.pop('g',None)
    if g is None: L.append(f'{m}: none'); continue
    lo_=[(g.h.sum()-g.h[k])/(g.i.sum()-g.i[k]) for k in g.index]; top=str((g.h/g.h.sum()).idxmax()); ts=float((g.h/g.h.sum()).max())
    h1=radj(t,lambda s:s.date<=SPLIT); h2=radj(t,lambda s:s.date>SPLIT); g4=radj(t,lambda s:s.date.map(NG)>=4)
    for x in (h1,h2,g4): x.pop('g',None)
    sd=[radj(T[m,s]) for s in SEEDS]; sdR=[x['R'] for x in sd]
    br=brate(m,43,'G2',250,'BASE'); mp=float(t[(t.build=='G2')&(t.band==250)].pay.median())
    r.update(loso_min=float(min(lo_)),top=top,top_share=ts,h1=h1['R'],h2=h2['R'],ge4=g4['R'],ge4_lo=g4['lo'],seeds=sdR,build=br,median_pay=mp); RES[f'C4 {m}']=r
    L.append(f"C4 {m}: R_adj {r['R']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}], {r['hits']} hits on {r['hd']} of {r['n']} dates, build {br:.0%}, median pay {mp:.0f}; LOSO min {r['loso_min']:.2f}; top {top} {ts:.0%} of hits; halves {h1['R']:.2f}/{h2['R']:.2f}; >=4g {g4['R']:.2f} [{g4['lo']:.2f}, {g4['hi']:.2f}]; seeds "+','.join(f'{x:.2f}' for x in sdR))
c4=RES['C4 FLAT265']; ok=c4['lo']>1; fl=[]
if c4['loso_min']<=1: fl.append('LOSO')
if c4['top_share']>0.5: fl.append('top date >50%')
if not all(x>1 for x in c4['seeds']): fl.append('seeds')
if not (c4['h1']>1 and c4['h2']>1): fl.append('halves')
if not c4['ge4_lo']>1: fl.append('>=4-game CI')
CALLS['C4 2-game 250x at flat 2.65']=('SUPPORTED above implied (in-sample)' if ok and not fl else ('FRAGILE (fails '+', '.join(fl)+')' if ok else ('REFUTED (below implied)' if c4['hi']<1 else 'INCONCLUSIVE')))+f"; adverse 3.31: R_adj {RES['C4 FLAT331']['R']:.2f} [{RES['C4 FLAT331']['lo']:.2f}, {RES['C4 FLAT331']['hi']:.2f}]"
L.append('## C5 AVOID (repeat-killer legs only in learned bad state) vs BASE, Nov 19 - Dec 14')
AR=json.load(open(O/'avoid_rule.json')); L.append('avoid rule rows (title, state, n first half, bust rate, implied bust, avoid): '+json.dumps(AR['rule_rows'])); L.append(f"avoided legs in second half: {AR['second_half_avoided_legs']}; home share check {AR['home_share']:.2f}")
if not AR['avoid']: CALLS['C5']='NOT RUN (no avoid state learned)'
else:
    for band in [50,100,250]:
        rs={m:battery(m,'G2',band,'AVOID','BASE') for m in ['FIT','ZERO']}
        f=F['ZERO',43]; f=f[(f.build=='G2')&(f.band==band)&(f.arm=='AVOID')]
        L.append(f"G2@{band}x: draws whose pool held an avoided leg {f.anyav.mean():.1%}")
        for m in rs: L.append(fmt(rs[m])); RES[rs[m]['cell']]=rs[m]
        CALLS[f'C5 G2@{band}x']=call([rs['FIT'],rs['ZERO']])
# Who missed: main-seed ZERO tickets (FIT for C1 too), legs that busted, weighted by distinct (date, player-game)
L.append('## Who missed (main seed, ZERO markup, all arms, all cells)')
t=pd.concat([T['ZERO',43],T['FLAT265',43]]); lost=t[t.hit==0]
cnt=collections.Counter(); kills=collections.Counter()
for d_,bs in zip(lost.date,lost.bust.fillna('')):
    for pk in bs.split(';'):
        if pk: kills[(d_,pk)]+=1
P['pk']=P.gid.astype(str)+':'+P.pn
info=P.groupby(['date','pk']).agg(title=('title',lambda x:' / '.join(sorted(set(x)))[:60]),team=('team','first'),opp=('opp','first'),home=('home','first'),ask=('no_ask','max'),role=('role','first'),b2b=('b2b','first'),oppb2b=('oppb2b','first'),y=('y','min'))
top=kills.most_common(15)
for (d_,pk),k in top:
    i=info.loc[(d_,pk)]; L.append(f"{d_} {i.title} ({i.team} vs {i.opp}, {'home' if i.team==i.home else 'away'}, role {i.role}, max ask {i.ask:.2f}, b2b {i.b2b}/{i.oppb2b}): killed {k} paper tickets")
# killing legs vs all legs offered: bust beyond implied by pregame bucket (leg level, distinct legs)
Q=P.copy(); Q['bust']=1-Q.y; Q['imp']=1-Q.no_ask; Q['hm']=(Q.team==Q.home).astype(int)
for col in ['hm','b2b','oppb2b','role','tier']:
    g=Q.groupby(col).agg(n=('bust','size'),bust=('bust','mean'),imp=('imp','mean')); g['excess']=g.bust-g.imp
    L.append(f"bust vs implied by {col}: "+'; '.join(f"{k}: n {int(r.n)}, bust {r.bust:.3f}, implied {r.imp:.3f}, excess {r.excess:+.3f}" for k,r in g.iterrows() if r.n>=50))
L.append('## Calls'); [L.append(f'{k}: {v}') for k,v in CALLS.items()]
txt='\n'.join(L); print(txt); (H/'results.txt').write_text(txt+'\n')
def clean(o):
    if isinstance(o,dict): return {k:clean(v) for k,v in o.items()}
    if isinstance(o,(list,tuple)): return [clean(v) for v in o]
    if isinstance(o,(np.floating,float)): return None if not np.isfinite(o) else float(o)
    if isinstance(o,(np.integer,)): return int(o)
    if isinstance(o,np.bool_): return bool(o)
    return o
json.dump(clean({'calls':CALLS,'res':RES}),open(H/'results.json','w'),indent=1)
