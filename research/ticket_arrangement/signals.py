"""Leg-level ex-ante signals: does removing legs flagged by a rule cut misses more than hits? Rolling by day."""
import json,glob,collections
from arrange import pool_for,graded,T
raw={}
for f in glob.glob('../../data/real_bets/dec0[3-8]*receipt.json'):
    for l in json.load(open(f)).get('legs') or []: raw[(l['ticker'],l['side'])]=l
def nrungs(pool):
    c=collections.Counter(l['grp'] for l in pool.values()); return c
SIG={
 'gap>5 (cal_p-ask>0.05)': lambda l,r,c: (l.get('cal_p') or 0)-l['ask']>0.05,
 'gap>10': lambda l,r,c: (l.get('cal_p') or 0)-l['ask']>0.10,
 'ask<0.85': lambda l,r,c: l['ask']<0.85,
 'ask<0.90': lambda l,r,c: l['ask']<0.90,
 'cbb total over (YES)': lambda l,r,c: l['sp']=='cbb' and l['mt']=='total' and l['side']=='yes',
 'cbb spread NO (fav won\'t cover)': lambda l,r,c: l['sp']=='cbb' and l['mt']=='spread' and l['side']=='no',
 'any YES leg': lambda l,r,c: l['side']=='yes',
 'nhl prop NO': lambda l,r,c: l['sp']=='nhl' and l['mt']=='prop' and l['side']=='no',
 'nba prop': lambda l,r,c: l['sp']=='nba' and l['mt']=='prop',
 'not deepest rung in group': lambda l,r,c: c['deep'].get(l['grp'])!=(l['ticker'],l['side']),
 'group has 2+ rungs (stacked)': lambda l,r,c: c['n'][l['grp']]>=2,
 'cbb leg': lambda l,r,c: l['sp']=='cbb',
 'model_p - ask >0.08 (raw)': lambda l,r,c: (l.get('model_p') or 0)-l['ask']>0.08,
 'alt depth <1 (dist_below_main<1)': lambda l,r,c: r.get('dist_below_main') is not None and float(r['dist_below_main'])<1,
}
days=sorted({t['day'] for t in T})
out={}
for d in days:
    G={k:l for k,l in graded(pool_for(d)).items() if l['out']!='void'}
    deep={}
    for k,l in G.items():
        if l['grp'] not in deep or l['ask']>G[deep[l['grp']]]['ask']: deep[l['grp']]=k
    c={'n':nrungs(G),'deep':deep}
    H=sum(l['out']=='hit' for l in G.values()); M=len(G)-H
    out[d]={'n':len(G),'hit':H,'miss':M}
    for name,f in SIG.items():
        fl=[l for k,l in G.items() if f(l,raw.get(k,{}),c)]
        fm=sum(l['out']=='miss' for l in fl); fh=len(fl)-fm
        keep=len(G)-len(fl); keepm=M-fm
        out[d][name]=dict(flagged=len(fl),miss_cut=fm,hit_cut=fh,flag_hit=round(fh/len(fl),3) if fl else None,
            keep_hit=round((keep-keepm)/keep,3) if keep else None)
for d in days:
    print('\n##',d,out[d]['n'],'legs, base hit',round(out[d]['hit']/out[d]['n'],3))
    for k,v in out[d].items():
        if isinstance(v,dict): print(f'  {k:38s} flagged {v["flagged"]:4d} misses cut {v["miss_cut"]:3d}/{out[d]["miss"]} hits cut {v["hit_cut"]:4d}  flagged-hit {v["flag_hit"]}  kept-hit {v["keep_hit"]}')
json.dump(out,open('signals.json','w'),indent=1)
