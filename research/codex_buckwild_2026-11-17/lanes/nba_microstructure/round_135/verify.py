#!/usr/bin/env python3
import hashlib,json,math,collections
from pathlib import Path
from scipy.stats import ttest_1samp
import numpy as np
P=Path(__file__).resolve().parent
source=(P.parent/'round_125/results.json').read_bytes(); inp=json.loads(source); out=json.loads((P/'results.json').read_bytes()); assert hashlib.sha256(source).hexdigest()==out['source_sha256']; assert len(inp['rows'])==out['eligible_games']==131
fee=lambda x:x+.07*x*(1-x)
def cndl(c,side):
    a=c['yes_ask'];b=c['yes_bid']
    if side=='YES':return float(a['close']),float(a['high']),float(a['low'])
    return 1-float(b['close']),1-float(b['low']),1-float(b['high'])
lookup={(r['period'],r['direction'],r['event']):r for r in out['records']}; assert len(lookup)==262
checks=0
for c in out['cells']:
    R=[]; bydate=collections.defaultdict(list)
    for raw in inp['rows']:
        day=raw['date'];period='discovery' if day<='2025-12-15' else 'replay'
        if period!=c['period']:continue
        sides=('YES','NO') if c['direction']=='A_wins' else ('NO','YES')
        a,b=[cndl(z,s) for z,s in zip(raw['candles'],sides)]
        first=fee(a[0])<=fee(b[0])+1e-12
        chosen,other=(a,b) if first else (b,a)
        bound=fee(other[2])-fee(chosen[1]); stress=fee(other[2])-fee(chosen[1]+.01) if chosen[1]+.01<1 else None
        row=lookup[(period,c['direction'],raw['event'])]
        assert row['chosen']==('A' if first else 'B')
        for field,value in [('bound',bound),('close_saving',fee(other[0])-fee(chosen[0])),('stressed_bound',stress)]:
            assert (value is None and row[field] is None) or math.isclose(value,row[field],abs_tol=1e-12)
            checks+=1
        R.append((bound,stress));bydate[day].append(bound)
    x=np.array([r[0] for r in R]);dm=np.array([np.mean(v) for v in bydate.values()]);
    assert len(x)==c['n'] and len(bydate)==c['dates']
    assert abs(x.mean()-c['mean_bound'])<1e-12 and sum(x>1e-12)==c['positive'] and sum(abs(x)<=1e-12)==c['zero'] and sum(x< -1e-12)==c['negative']
    assert abs(float(ttest_1samp(dm,0).pvalue)-c['p'])<1e-12
    assert abs(np.mean([r[1] for r in R if r[1] is not None])-c['stress_mean'])<1e-12
    checks+=7
# Independently compute rank-based adjusted p-values as min over all higher ranks.
ps=[c['p'] if c['p'] is not None else 1 for c in out['cells']]; ranking=sorted(range(4),key=lambda i:ps[i]);h=sum(1/j for j in range(1,5))
for rank,i in enumerate(ranking):
    bh=min([1.]+[4*ps[ranking[k]]/(k+1) for k in range(rank,4)])
    by=min([1.]+[h*4*ps[ranking[k]]/(k+1) for k in range(rank,4)])
    assert abs(bh-out['cells'][i]['bh_q'])<1e-12 and abs(by-out['cells'][i]['by_q'])<1e-12; checks+=2
result={'checks':checks,'source_hash_verified':True,'all_rows_recomputed':len(lookup),'mean_bounds_and_t_tests_verified':True,'adjusted_p_values_verified':True,'note':'Does not independently authenticate quotes, timing, depth, game matching, contract compatibility, or bootstrap coverage.'}
(P/'verification.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
