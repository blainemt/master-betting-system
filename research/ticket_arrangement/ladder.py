"""Safest-first ladder with exclusion rules; prints misses inside the first 50x/100x/250x."""
import json,sys
from arrange import pool_for,graded,one_rung,mult
R=json.load(open('leg_results.json'))
def cbb_over(l): return l['market'].startswith('KXNCAAMBTOTAL') and l['side']=='yes'
def gap5(l): return (l.get('cal_p') or l['ask'])-l['ask']>0.05
EX={'none':lambda l:False,'no live':lambda l:l['live'],'no CBB overs':cbb_over,
    'no CBB overs, no live':lambda l:cbb_over(l) or l['live'],
    'no CBB overs, no live, gap<=5':lambda l:cbb_over(l) or l['live'] or gap5(l),
    'gap<=5, no live':lambda l:l['live'] or gap5(l)}
out={}
for d in ('dec03','dec04','dec08'):
    G=[l for l in graded(pool_for(d)).values() if l['out']!='void']
    for en,ex in EX.items():
        s=lambda l:min(l['ask'],l['cal'])
        L=one_rung([l for l in G if not ex(l)],s); L.sort(key=s,reverse=True)
        cum=1;m=0;res={};first=None;misses=[]
        for l in L:
            cum/=l['ask']
            if l['out']=='miss':
                m+=1; misses.append((round(cum,1),l['leg'] or R[l['ticker']].get('yes_sub_title'),l['side'],l['ask']))
            for tg in (50,100,250):
                if cum>=tg and tg not in res: res[tg]=m
        out[f'{d}|{en}']=dict(misses_within=res,max_mult=round(cum,1),first_misses=misses[:4])
        print(d,f'{en:32s}',res,'max',f'{cum:.3g}',misses[:3])
json.dump(out,open('ladder.json','w'),indent=1)
