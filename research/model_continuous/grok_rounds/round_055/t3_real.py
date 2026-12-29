#!/usr/bin/env python3
"""T3 real combo fills winners vs losers, descriptive. Paper only."""
import json, collections, math, re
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
MON={'JAN':1,'FEB':2,'MAR':3,'APR':4,'MAY':5,'JUN':6,'JUL':7,'AUG':8,'SEP':9,'OCT':10,'NOV':11,'DEC':12}
def ldate(t):
    p=t.split('-')
    if len(p)>1 and len(p[1])>=7:
        m=MON.get(p[1][2:5]);
        if m: return f"20{p[1][:2]}-{m:02d}-{int(p[1][5:7]):02d}"
    return None
def legs_of(rs):
    cands=[]
    for r in rs:
        L=r.get('legs')
        if isinstance(L,list) and L and all(isinstance(l,dict) for l in L):
            na=sum(1 for l in L if any(num(l.get(key)) for key in ('side_ask','ask_at_place','ask','live_ask','yes_ask','no_ask')))
            cands.append((na,len(L),L))
    for r in rs:
        f=r.get('legs_file')
        if f and (MB/f).exists():
            try:
                j=json.load(open(MB/f)); L=j if isinstance(j,list) else j.get('legs')
                if isinstance(L,list) and L and all(isinstance(l,dict) for l in L):
                    na=sum(1 for l in L if any(num(l.get(key)) for key in ('side_ask','ask_at_place','ask','live_ask','yes_ask','no_ask')))
                    cands.append((na,len(L),L))
            except Exception: pass
    if cands:
        cands.sort(key=lambda c:(c[0],c[1])); return cands[-1][2], 'best'
    return None, None

out=[]
for k,rs in by.items():
    ev=[r for r in rs if 'event' in r]
    if not any(r.get('won') is not None for r in ev): continue
    sold=any(r.get('result')=='sold' or r.get('event')=='close' for r in ev)
    pnl=None
    for r in ev:
        if (r.get('result')=='sold' or r.get('event')=='close') and num(r.get('pnl')) is not None: pnl=num(r.get('pnl'))
    if pnl is None:
        for r in reversed(ev):
            if num(r.get('pnl')) is not None: pnl=num(r.get('pnl')); break
    settled_yes=any(r.get('won') is True and r.get('result') in ('yes','scalar') for r in ev)
    L,src=legs_of(rs)
    rec=dict(k=k,sold=sold,pnl=pnl,settled_yes=settled_yes,legs_src=src,n_ev=len(ev))
    refs=' '.join(str(r.get('ref_id',''))+' '+str(r.get('tag','')) for r in rs); rec['blaine']='blaine' in refs.lower() or any(r.get('owner')=='Blaine' for r in rs)
    if L:
        legs=[]
        for l in L:
            t=l.get('market_ticker') or l.get('ticker') or (l.get('leg') or '').rsplit(':',1)[0] or ''
            sd=str(l.get('side') or ((l.get('leg') or '').rsplit(':',1)[-1] if l.get('leg') else '')).lower()
            a=None
            for key in ('side_ask','ask_at_place','ask','live_ask','yes_ask','no_ask'):
                v=num(l.get(key))
                if v is not None and v>0: a=v/100 if v>1 else v; break
            ser=t.split('-')[0]; p=t.split('-'); game=p[1] if len(p)>1 else ''
            strike=None; m=re.search(r'-(\d+(?:\.\d+)?)$',t)
            if m: strike=float(m.group(1))
            legs.append((t,sd,a,ser,game,strike,ldate(t)))
        L2=legs; n=len(L2)
        rec.update(n=n, games=len({x[4] for x in L2}), leagues=len({re.sub(r'(GAME|SPREAD|TOTAL|TEAMTOTAL|PTS|AST|REB|3PT|PRA|.*)$','',x[3][:0]) for x in L2}))
        def lg(s):
            for p in ['KXNBA','KXNCAAMB','KXNCAAF','KXNFL','KXNHL','KXMLB','KXWNBA','KXEPL','KXUCL','KXATP','KXWTA']:
                if s.startswith(p): return p[2:]
            return s[:8]
        lgs=collections.Counter(lg(x[3]) for x in L2); rec['league']=lgs.most_common(1)[0][0]; rec['n_leagues']=len(lgs)
        sts=collections.Counter(x[3] for x in L2); rec['stats']=','.join(f"{s}:{c}" for s,c in sts.most_common())
        rec['prop_share']=sum(c for s,c in sts.items() if any(q in s for q in ('PTS','AST','REB','3PT','PRA','YDS')))/n
        rec['no_share']=sum(x[1]=='no' for x in L2)/n
        asks=[x[2] for x in L2 if x[2] is not None]; rec['n_asks']=len(asks)
        if asks: rec['mean_ask']=float(np.mean(asks)); rec['ask_ge90']=float(np.mean([a>=.90 for a in asks])); rec['prod_ask']=float(np.prod(asks))
        st=[x[5] for x in L2 if x[5] is not None]; rec['med_strike']=float(np.median(st)) if st else None
        ds=[x[6] for x in L2 if x[6]]; rec['leg_date']=min(ds) if ds else None; rec['leg_date_max']=max(ds) if ds else None
        rec['lpg']=n/max(1,rec['games'])
    px=None
    for r in rs:
        c=num(r.get('contracts')); cost=num(r.get('cost'))
        if c and cost and c>0: px=cost/c; break
    if px is None:
        for r in rs:
            c=num(r.get('contracts')); s=num(r.get('stake'))
            if c and s and c>0: px=s/c; break
    if px is None:
        for r in rs:
            v=num(r.get('yes_price'))
            if v and 0<v<1: px=v; break
    rec['px']=px; rec['mult']=1/px if px else None
    if rec.get('prod_ask') and px: rec['markup']=px/rec['prod_ask']
    out.append(rec)
d=pd.DataFrame(out)
d['late']=d.leg_date_max.fillna('').ge('2026-12-15')
def grp(r):
    if r.sold: return 'sold_profit' if (r.pnl or 0)>0 else 'sold_loss'
    return 'settled_win' if r.settled_yes else 'settled_loss'
d['group']=d.apply(grp,axis=1)
d.to_csv(H/'t3_fills.csv',index=False)
L=['## T3 real combo fills']
L.append(f"combos with outcome: {len(d)}; with legs: {d.n.notna().sum()}; with asks: {d.mean_ask.notna().sum() if 'mean_ask' in d else 0}; late (Dec 15+): {d.late.sum()}")
L.append(str(d.groupby(['group','late']).size().to_dict()))
e=d[~d.late].copy()
e['outcome']=np.where(e.group.isin(['sold_profit','settled_win']),'WIN_OR_PROFIT','LOSS')
cols=['n','games','lpg','n_leagues','prop_share','no_share','mean_ask','ask_ge90','med_strike','mult','markup','pnl']
for name,s in [('by group',e),]:
    L.append(s.groupby('group').agg(count=('k','size'),**{c:(c,'median') for c in cols if c in s}).round(3).to_string())
    L.append(s.groupby('outcome').agg(count=('k','size'),**{c:(c,'median') for c in cols if c in s}).round(3).to_string())
    L.append('league mix:\n'+pd.crosstab(s.league,s.outcome).to_string())
    L.append('blaine-tagged:\n'+s[s.blaine].groupby('outcome').agg(count=('k','size'),**{c:(c,'median') for c in cols if c in s}).round(3).to_string())
# winner listing
w=e[e.outcome=='WIN_OR_PROFIT']
L.append('winners:')
for _,r in w.sort_values('leg_date').iterrows():
    L.append(f"  {r.k[-10:]} {r.group} {r.leg_date} n={r.get('n')} games={r.get('games')} league={r.get('league')} NO={r.get('no_share')} mean_ask={r.get('mean_ask')} mult={r.get('mult')} pnl={r.pnl} blaine={r.blaine} stats={r.get('stats')}")
L.append('late (Dec 15+), recorded only:')
for _,r in d[d.late].iterrows():
    L.append(f"  {r.k[-10:]} {r.group} {r.leg_date_max} n={r.get('n')} games={r.get('games')} league={r.get('league')} NO={r.get('no_share')} mean_ask={r.get('mean_ask')} mult={r.get('mult')} pnl={r.pnl} stats={r.get('stats')}")
txt='\n'.join(L); print(txt); (H/'t3.txt').write_text(txt+'\n')
