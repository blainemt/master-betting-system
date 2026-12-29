#!/usr/bin/env python3
"""Round 044 scoring per PREREG.md."""
import sys, json, numpy as np, pandas as pd, collections
from pathlib import Path
H=Path(__file__).resolve().parent; G=H.parent; O=H/'out'
sys.path.insert(0,str(G/'round_028')); sys.path.insert(0,str(G/'round_027'))
import sig028 as S
P=S.P[S.P.date<='2026-12-14'].copy(); NG=P.groupby('date').gid.nunique().to_dict()
SEEDS=[4401,4402,4403,4404,4405]; NB=2000; SPLIT='2026-11-18'; L=[]; RES={}; CALLS={}
T={}; F={}
for m in ['FIT','ZERO','CORRH','ANCH','ANCHQ','ANCH125']:
    for s in [44]+SEEDS: T[m,s]=pd.read_csv(O/f'tickets_{m}_{s}.csv'); F[m,s]=pd.read_csv(O/f'feas_{m}_{s}.csv')
def pct(x,q): x=np.asarray(x,float); x=x[np.isfinite(x)]; return float(np.percentile(x,q)) if len(x) else float('nan')
def paired(t,b,band,a,c):
    s=t[(t.build==b)&(t.band==band)]
    x=s[s.arm==a].set_index(['date','draw'])[['pnl','hit']]; y=s[s.arm==c].set_index(['date','draw'])[['pnl','hit']]
    w=x.join(y,lsuffix='_a',rsuffix='_b',how='inner').reset_index(); w['d']=w.pnl_a-w.pnl_b; return w
def de(w):
    if len(w)==0: return dict(est=np.nan,lo=np.nan,hi=np.nan,n=0)
    v=w.groupby('date').d.mean().values; I=np.random.default_rng(4443).integers(0,len(v),(NB,len(v))); b=v[I].mean(1)
    return dict(est=float(v.mean()),lo=pct(b,2.5),hi=pct(b,97.5),n=len(v))
def brate(m,s,b,band,arm):
    f=F[m,s]; f=f[(f.build==b)&(f.band==band)&(f.arm==arm)]; return float(f.built.mean()) if len(f) else 0.0
def battery(m,b,band,a,c,filt=None,tag=''):
    t=T[m,44]; w=paired(t,b,band,a,c)
    if filt is not None: w=w[filt(w)]
    r=de(w); r['cell']=f'{m} {a}-{c} {b}@{band}x{tag}'; r['build_a']=brate(m,44,b,band,a); r['build_b']=brate(m,44,b,band,c)
    r['hitdates']=len(set(w[w.hit_a==1].date)|set(w[w.hit_b==1].date)); r['hits_a']=int(w.hit_a.sum()); r['hits_b']=int(w.hit_b.sum())
    r['empty']=bool(len(w)==0 or min(r['build_a'],r['build_b'])<0.10 or r['hitdates']<3)
    if len(w)==0: return r
    sg=np.sign(r['est']) if r['est']!=0 else 1.0; dm=w.groupby('date').d.mean(); n=len(dm)
    lo_=[(dm.sum()-dm[k])/(n-1) for k in dm.index] if n>1 else [np.nan]
    r['loso_min']=float(np.nanmin(lo_)); r['loso_max']=float(np.nanmax(lo_)); r['loso_ok']=bool(all(np.sign(x)==sg and x!=0 for x in lo_))
    tot=sg*dm.sum(); r['top_date']=str((sg*dm).idxmax()); r['top_share']=float((sg*dm).max()/tot) if tot>0 else float('nan')
    r['ge4']=de(w[w.date.map(NG)>=4]); r['h1']=de(w[w.date<=SPLIT]); r['h2']=de(w[w.date>SPLIT])
    def sw(s):
        x=paired(T[m,s],b,band,a,c); x=x[filt(x)] if filt is not None else x; return de(x)['est']
    r['seeds']=[sw(s) for s in SEEDS]; r['seeds_ok']=bool(all(np.sign(x)==sg and x!=0 for x in r['seeds']))
    r['halves_ok']=bool(all(np.isfinite(h['est']) and np.sign(h['est'])==sg and h['est']!=0 for h in (r['h1'],r['h2'])))
    r['ge4_ok']=bool(np.isfinite(r['ge4']['est']) and np.sign(r['ge4']['est'])==sg and (r['ge4']['lo']>0 if sg>0 else r['ge4']['hi']<0))
    return r
def fmt(r):
    if r.get('n',0)==0: return f"{r['cell']}: no matched tickets (build {r['build_a']:.0%}/{r['build_b']:.0%})"
    s=f"{r['cell']}: {r['est']:+.3f} [{r['lo']:+.3f}, {r['hi']:+.3f}] {r['n']}d, build {r['build_a']:.0%}/{r['build_b']:.0%}, hits {r['hits_a']}/{r['hits_b']} on {r['hitdates']} dates"
    return s+f"; LOSO [{r['loso_min']:+.3f},{r['loso_max']:+.3f}] ok={r['loso_ok']}; top {r['top_date']} {r['top_share']:.0%}; >=4g {r['ge4']['est']:+.3f} [{r['ge4']['lo']:+.3f},{r['ge4']['hi']:+.3f}]; halves {r['h1']['est']:+.3f}/{r['h2']['est']:+.3f}; seeds "+','.join(f'{x:+.2f}' for x in r['seeds'])
def fails(r,halves=True):
    f=[]
    if not r['loso_ok']: f.append('LOSO')
    if np.isfinite(r.get('top_share',np.nan)) and r['top_share']>0.5: f.append('top date >50%')
    if not r['ge4_ok']: f.append('4+ game CI')
    if not r['seeds_ok']: f.append('seeds')
    if halves and not r['halves_ok']: f.append('halves')
    return f
def call(rs,halves=True):
    if any(r['empty'] for r in rs): return 'EMPTY'
    if all(r['lo']>0 for r in rs):
        fl=sorted(set(sum([fails(r,halves) for r in rs],[]))); return 'SUPPORTED (in-sample)' if not fl else 'FRAGILE (fails '+', '.join(fl)+')'
    if all(r['hi']<0 for r in rs): return 'REFUTED'
    return 'INCONCLUSIVE'
def radj(t,b,band,arm,mask=None):
    s=t[(t.build==b)&(t.band==band)&(t.arm==arm)]
    if mask is not None: s=s[mask(s)]
    g=s.groupby('date').agg(h=('hit','sum'),i=('imp','sum'))
    if len(g)==0 or g.i.sum()==0: return dict(R=np.nan,lo=np.nan,hi=np.nan,n=0,hits=0,hd=0),g
    I=np.random.default_rng(4445).integers(0,len(g),(NB,len(g))); hv=g.h.values; iv=g.i.values; bb=hv[I].sum(1)/iv[I].sum(1)
    return dict(R=float(hv.sum()/iv.sum()),lo=pct(bb,2.5),hi=pct(bb,97.5),n=len(g),hits=int(hv.sum()),hd=int((hv>0).sum())),g
def rbat(m,b,band,arm):
    t=T[m,44]; r,g=radj(t,b,band,arm); r['cell']=f'{m} {arm} {b}@{band}x'; r['build']=brate(m,44,b,band,arm)
    s=t[(t.build==b)&(t.band==band)&(t.arm==arm)]; r['legs']=float(s.legs.median()) if len(s) else np.nan; r['maxgame']=float(s.maxgame.median()) if len(s) else np.nan
    r['empty']=bool(r['build']<0.10 or r['hd']<3)
    if r['n']==0 or r['hits']==0: return r
    lo_=[(g.h.sum()-g.h[k])/(g.i.sum()-g.i[k]) for k in g.index]; r['loso_min']=float(min(lo_)); r['top_share']=float((g.h/g.h.sum()).max()); r['top']=str((g.h/g.h.sum()).idxmax())
    r['h1']=radj(t,b,band,arm,lambda s:s.date<=SPLIT)[0]['R']; r['h2']=radj(t,b,band,arm,lambda s:s.date>SPLIT)[0]['R']
    g4=radj(t,b,band,arm,lambda s:s.date.map(NG)>=4)[0]; r['ge4']=g4['R']; r['ge4_lo']=g4['lo']
    r['seeds']=[radj(T[m,s],b,band,arm)[0]['R'] for s in SEEDS]
    return r
def rfmt(r):
    s=f"{r['cell']}: R_adj {r['R']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}], {r['hits']} hits on {r['hd']} of {r['n']} dates, build {r['build']:.0%}, median legs {r['legs']}, max/game {r['maxgame']}"
    if 'loso_min' in r: s+=f"; LOSO min {r['loso_min']:.2f}; top {r['top']} {r['top_share']:.0%}; halves {r['h1']:.2f}/{r['h2']:.2f}; >=4g lo {r['ge4_lo']:.2f}; seeds "+','.join(f'{x:.2f}' for x in r['seeds'])
    return s
def rcall(rs,halves=True):
    if any(r['empty'] for r in rs): return 'EMPTY'
    if all(r['lo']>1 for r in rs):
        fl=[]
        for r in rs:
            if r['loso_min']<=1: fl.append('LOSO')
            if r['top_share']>0.5: fl.append('top date >50%')
            if not all(x>1 for x in r['seeds']): fl.append('seeds')
            if halves and not (r['h1']>1 and r['h2']>1): fl.append('halves')
            if not r['ge4_lo']>1: fl.append('4+ game CI')
        fl=sorted(set(fl)); return 'SUPPORTED above implied (in-sample)' if not fl else 'FRAGILE (fails '+', '.join(fl)+')'
    if all(r['hi']<1 for r in rs): return 'REFUTED (below implied)'
    return 'INCONCLUSIVE'
RU=json.load(open(O/'rules.json')); L.append('rules: '+json.dumps(RU))
L.append('## T1 L07 anchored markup')
for b,band,arm in [('G2',250,'BASE'),('G10',50,'S3'),('G10',100,'S3'),('G10',250,'S3')]:
    rs={m:rbat(m,b,band,arm) for m in ['ANCH','ANCHQ','ANCH125']+(['FIT'] if b=='G10' else [])}
    for m,r in rs.items(): L.append(rfmt(r)); RES[r['cell']]=r
    CALLS[f'T1 {arm} {b}@{band}x']=rcall([rs['ANCH'],rs['ANCHQ'],rs['ANCH125']])+f" (ANCH alone: {rcall([rs['ANCH']])})"
L.append('## T2 L21 falsification, 2-game 50x')
for a,c in [('PAIRLO','PAIRHI'),('PAIRLO','BASE'),('PAIRHI','BASE')]:
    rs={m:battery(m,'G2',50,a,c) for m in ['ZERO','CORRH','FIT']}
    for m,r in rs.items(): L.append(fmt(r)); RES[r['cell']]=r
    CALLS[f'T2 {a}-{c}']=call([rs['ZERO'],rs['CORRH']])
for tag,fl in [(' no Nov 9',lambda w:w.date!='2026-11-09'),(' 4+ game slates',lambda w:w.date.map(NG)>=4)]:
    rs={m:battery(m,'G2',50,'PAIRLO','BASE',fl,tag) for m in ['ZERO','CORRH']}
    for m,r in rs.items(): L.append(fmt(r)); RES[r['cell']]=r
    CALLS[f'T2 PAIRLO-BASE{tag}']=call([rs['ZERO'],rs['CORRH']])
L.append('## T3 L20 CAP own R_adj (ZERO; CAP price independent of the pairs term)')
for b,band in [('G5',500),('G6',1000)]:
    for arm in ['CAP','BASE']:
        r=rbat('ZERO',b,band,arm); L.append(rfmt(r)); RES[r['cell']]=r
    CALLS[f'T3 CAP {b}@{band}x']=rcall([RES[f'ZERO CAP {b}@{band}x']])
L.append('## T4 L22 drop AST 2+ .84-.90 TOP/D_PP, Nov 19 - Dec 14')
if not RU['drop_on']: CALLS['T4']='NOT RUN (first-half group excess not above pool)'
else:
    for band in [50,250]:
        rs={m:battery(m,'G2',band,'DROP','BASE') for m in ['FIT','ZERO']}
        for m,r in rs.items(): L.append(fmt(r)); RES[r['cell']]=r
        CALLS[f'T4 G2@{band}x']=call([rs['FIT'],rs['ZERO']],halves=False)
L.append('## T5 PAIRLO 50x two-day rollover vs BASE rollover')
def roll(m,s,a,c,detail=False):
    t=T[m,s]; x=t[(t.build=='G2')&(t.band==50)]; ds=sorted(x.date.unique()); rows=[]
    for d1,d2 in zip(ds[:-1],ds[1:]):
        def r_(arm):
            a1=x[(x.date==d1)&(x.arm==arm)].set_index('draw'); a2=x[(x.date==d2)&(x.arm==arm)].set_index('draw')
            j=a1[['hit','pay']].join(a2[['hit','pay']],lsuffix='1',rsuffix='2',how='inner'); return j.hit1*j.hit2*j.pay1*j.pay2-1
        ra=r_(a); rc=r_(c); j=pd.concat([ra.rename('a'),rc.rename('c')],axis=1,join='inner')
        if len(j): rows.append((d1,d2,float((j.a-j.c).mean()),float(j.a.mean()),float(j.c.mean()),int((j.a>0).sum()),int((j.c>0).sum()),len(j)))
    v=np.array([r[2] for r in rows]); I=np.random.default_rng(4446).integers(0,len(v),(NB,len(v))); b=v[I].mean(1)
    out=dict(est=float(v.mean()),lo=pct(b,2.5),hi=pct(b,97.5),n=len(v),top_share=float(v.max()/v.sum()) if v.sum()>0 else float('nan'),npos=int((v>0).sum()),nneg=int((v<0).sum()))
    if detail: out['rows']=rows
    return out
for m in ['ZERO','CORRH','FIT']:
    r=roll(m,44,'PAIRLO','BASE',True); r['seeds']=[roll(m,s,'PAIRLO','BASE')['est'] for s in SEEDS]; RES[f'T5 {m}']=r
    L.append(f"T5 {m}: PAIRLO-BASE rollover {r['est']:+.3f} [{r['lo']:+.3f}, {r['hi']:+.3f}] over {r['n']} date pairs ({r['npos']} up, {r['nneg']} down); top pair share {r['top_share']:.0%}; seeds "+','.join(f'{x:+.2f}' for x in r['seeds']))
    if m=='ZERO':
        for d1,d2,dd,pa,pc,ha,hc,nn in r['rows']:
            if ha or hc: L.append(f"  {d1}->{d2}: PAIRLO cashed {ha}/{nn} draws (mean {pa:+.2f}), BASE {hc}/{nn} (mean {pc:+.2f}), diff {dd:+.2f}")
rz,rh=RES['T5 ZERO'],RES['T5 CORRH']
if rz['lo']>0 and rh['lo']>0:
    fl=[x for x,ok in [('seeds',all(v>0 for v in rz['seeds']+rh['seeds'])),('top pair >50%',not rz['top_share']>0.5)] if not ok]
    CALLS['T5']='SUPPORTED (in-sample)' if not fl else 'FRAGILE (fails '+', '.join(fl)+')'
else: CALLS['T5']='REFUTED' if rz['hi']<0 and rh['hi']<0 else 'INCONCLUSIVE'
L.append('## Who missed (main seed, ZERO + ANCH tickets, all arms)')
t=pd.concat([T['ZERO',44],T['ANCH',44]]); lost=t[t.hit==0]; kills=collections.Counter()
for d_,bs in zip(lost.date,lost.bust.fillna('')):
    for pk in bs.split(';'):
        if pk: kills[(d_,pk)]+=1
P['pk']=P.gid.astype(str)+':'+P.pn
info=P.groupby(['date','pk']).agg(title=('title',lambda x:' / '.join(sorted(set(x)))[:60]),ser=('series',lambda x:'/'.join(sorted(set(s[-3:] for s in x)))),team=('team','first'),opp=('opp','first'),home=('home','first'),ask=('no_ask','max'),role=('role','first'))
for (d_,pk),k in kills.most_common(12):
    i=info.loc[(d_,pk)]; L.append(f"{d_} {i.title} [{i.ser}] ({i.team} vs {i.opp}, {'home' if i.team==i.home else 'away'}, {i.role}, ask {i.ask:.2f}): killed {k}")
Q=P.copy(); Q['bust']=1-Q.y; Q['imp']=1-Q.no_ask
Q['askb']=pd.cut(Q.no_ask,[0,0.84,0.87,0.90,0.93,1.0])
for col in ['series','k','askb']:
    g=Q.groupby(col,observed=True).agg(n=('bust','size'),bust=('bust','mean'),imp=('imp','mean')); g['ex']=g.bust-g.imp
    L.append(f"bust vs implied by {col}: "+'; '.join(f"{k}: n {int(r.n)}, excess {r.ex:+.3f}" for k,r in g.iterrows() if r.n>=50))
for h,lab in [(Q.date<=SPLIT,'first half'),(Q.date>SPLIT,'second half')]:
    g=Q[h&(Q.series=='KXNHLAST')&(Q.k==2)]; L.append(f"AST 2+ {lab}: n {len(g)}, excess {(g.bust.mean()-g.imp.mean()):+.3f}")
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
