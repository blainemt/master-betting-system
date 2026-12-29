#!/usr/bin/env python3
"""Compare baseline vs saturated-raw-excluded results for every rerun. Verdict flag := (95% CI excludes 0) for each comparison found."""
import json,re
from pathlib import Path
H=Path(__file__).resolve().parent
LABELS=['r1218','r1219','r1224','r1225','r1226','r1227','r165_nba_micro','r163_nba_micro','r164_nba_maker','r163_nfl_props']
def comps(o,path=''):
    if isinstance(o,dict):
        ci=[k for k in o if re.search(r'ci',k.lower()) and isinstance(o[k],list) and len(o[k])==2 and all(isinstance(x,(int,float)) for x in o[k])]
        if ci:
            est=o.get('mean')
            for k in ci:
                yield path+'/'+k, est, o[k], o.get('n')
        for k,v in o.items(): yield from comps(v,path+'/'+k)
    elif isinstance(o,list):
        for i,v in enumerate(o[:60]): yield from comps(v,path+f'[{i}]')
def exc(ci): return (ci[0]>0 and ci[1]>0) or (ci[0]<0 and ci[1]<0)
rows=[];summary=[]
for L in LABELS:
    b=json.load(open(H/L/'baseline/results.json')); s=json.load(open(H/L/'sat_excluded/results.json'))
    dropped=json.load(open(H/L/'sat_excluded/sat_dropped.json'))['saturated_rows_dropped']
    B={p:(e,c) for p,e,c,n in comps(b)}; S={p:(e,c) for p,e,c,n in comps(s)}
    common=[p for p in B if p in S]
    ch=[p for p in common if exc(B[p][1])!=exc(S[p][1])]
    sign=[p for p in common if B[p][0] is not None and S[p][0] is not None and (B[p][0]>0)!=(S[p][0]>0)]
    summary.append(dict(label=L,sat_rows_dropped=dropped,n_ci=len(common),ci_excl0_baseline=sum(exc(B[p][1]) for p in common),ci_excl0_sat=sum(exc(S[p][1]) for p in common),verdict_flag_changes=ch,point_sign_changes=sign))
    for p in common: rows.append(dict(label=L,path=p,base_est=B[p][0],base_ci=B[p][1],sat_est=S[p][0],sat_ci=S[p][1],base_excl0=exc(B[p][1]),sat_excl0=exc(S[p][1])))
(H/'comparison_all_cis.json').write_text(json.dumps(rows,indent=1))
(H/'comparison_summary.json').write_text(json.dumps(summary,indent=1))
for s in summary: print(s['label'],'dropped',s['sat_rows_dropped'],'nCI',s['n_ci'],'excl0 base/sat',s['ci_excl0_baseline'],s['ci_excl0_sat'],'flagchg',len(s['verdict_flag_changes']),'signchg',len(s['point_sign_changes']))
