"""Edit-the-actual-tickets counterfactual: strip legs flagged by an ex-ante rule from each real ticket,
then ask: does the ticket now have zero misses, and what ask-multiple is left?"""
import collections,json
from arrange import T,mult
def safest_in_wave(tk):
    best={}
    for t in tk:
        for l in t['legs']:
            g=l['grp']
            if g not in best or l['ask']>best[g]['ask']: best[g]=l
    return {g:(l['ticker'],l['side']) for g,l in best.items()}
RULES={
 'gap>5': lambda l,c: (l.get('cal_p') or l['ask'])-l['ask']>0.05,
 'ask<0.85': lambda l,c: l['ask']<0.85,
 'ask<0.90': lambda l,c: l['ask']<0.90,
 'not safest rung in wave': lambda l,c: c[l['grp']]!=(l['ticker'],l['side']),
 'gap>5 + ask<0.85': lambda l,c: (l.get('cal_p') or l['ask'])-l['ask']>0.05 or l['ask']<0.85,
 'gap>5 + ask<0.85 + not safest rung': lambda l,c: (l.get('cal_p') or l['ask'])-l['ask']>0.05 or l['ask']<0.85 or c[l['grp']]!=(l['ticker'],l['side']),
 'all CBB game legs (hindsight)': lambda l,c: l.get('sport')=='cbb' or l['market'].startswith('KXNCAAMB'),
}
out={}
for d in ('dec03','dec04','dec08'):
    tk=[t for t in T if t['day']==d]; c=safest_in_wave(tk)
    out[d]={}
    for rn,f in RULES.items():
        alive=0;rows=[]
        for t in tk:
            keep=[l for l in t['legs'] if not f(l,c)]
            m=sum(l['out']=='miss' for l in keep); o=sum(l['out']=='open' for l in keep)
            rows.append((t['tag'],len(keep),round(mult(keep),1),m,o))
            alive+= m==0
        cut_m=sum(1 for t in tk for l in t['legs'] if f(l,c) and l['out']=='miss')
        cut_h=sum(1 for t in tk for l in t['legs'] if f(l,c) and l['out']=='hit')
        out[d][rn]=dict(alive=alive,of=len(tk),leg_uses_cut_miss=cut_m,leg_uses_cut_hit=cut_h,
                        alive_tickets=[r for r in rows if r[3]==0],closest=min(r[3] for r in rows))
        print(d,f'{rn:36s} tickets with 0 misses {alive}/{len(tk)}  closest {out[d][rn]["closest"]}  miss-uses cut {cut_m} hit-uses cut {cut_h}  alive:{[r for r in rows if r[3]==0]}')
json.dump(out,open('edits.json','w'),indent=1)
