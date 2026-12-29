"""Safest-first prefix test: order a day's legs by an ex-ante score (one rung per group) and
walk down the list; report the multiple reached (by ask product) before the first miss, and
how many misses sit inside the first 50x / 100x / 250x worth of legs. Also game-disjoint packing."""
import math,collections,json
from arrange import pool_for,graded,T,one_rung,mult
from feats import mkt_type,sport
def F_none(l): return True
def F_rec(l): return l['ask']>=0.90 and (l.get('cal_p') or l['ask'])-l['ask']<=0.05
def F_ask90(l): return l['ask']>=0.90
def F_gap(l): return (l.get('cal_p') or l['ask'])-l['ask']<=0.05
SC={'ask':lambda l:l['ask'],'cal':lambda l:min(l['cal'],.995),'min':lambda l:min(l['ask'],l['cal'])}
res={}
for d in sorted({t['day'] for t in T}):
    G=[l for l in graded(pool_for(d)).values() if l['out']!='void']
    for fn,F in (('none',F_none),('ask90',F_ask90),('gap5',F_gap),('ask90+gap5',F_rec)):
        for sn,s in SC.items():
            for rung in (False,True):
                L=[l for l in G if F(l)]
                if rung: L=one_rung(L,s)
                L.sort(key=s,reverse=True)
                m=1;pre=1;first=None;miss_at={}
                cum=1;misses=0
                for i,l in enumerate(L):
                    cum*=1/l['ask']
                    if l['out']=='miss':
                        misses+=1
                        if first is None: first=i;pre=cum*l['ask']
                    for tg in (50,100,250,1000):
                        if cum>=tg and tg not in miss_at: miss_at[tg]=misses
                if first is None: pre=cum
                res[(d,fn,sn,rung)]=dict(n=len(L),hit=round(sum(l['out']=='hit' for l in L)/max(len(L),1),3),prefix_mult=round(pre,1),
                     misses_by={k:miss_at.get(k,'n/a') for k in (50,100,250,1000)},maxmult=f"{cum:.3g}")
for k,v in res.items(): print(k,v)
json.dump({str(k):v for k,v in res.items()},open('prefix.json','w'),indent=1)
