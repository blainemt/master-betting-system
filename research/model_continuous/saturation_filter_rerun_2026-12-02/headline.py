#!/usr/bin/env python3
"""Build HEADLINE.md: primary comparisons, baseline vs saturated-raw-excluded. Positive loss difference = candidate WORSE."""
import json
from pathlib import Path
H=Path(__file__).resolve().parent
def L(x): return json.load(open(H/x))
f=lambda c:'[%+.4f, %+.4f]'%tuple(c)
def ex(c): return 'EXCL0' if (c[0]>0 and c[1]>0) or (c[0]<0 and c[1]<0) else 'incl0'
out=['| round | comparison (log-loss unless noted; game-cluster 95% CI) | baseline n | baseline CI | flag | sat-excluded n | sat-excluded CI | flag | changed? |','|---|---|---:|---|---|---:|---|---|---|']
def add(rd,name,nb,cb,ns,cs):
    out.append(f'| {rd} | {name} | {nb} | {f(cb)} | {ex(cb)} | {ns} | {f(cs)} | {ex(cs)} | {"**YES**" if ex(cb)!=ex(cs) else "no"} |')
for r in ('r1224','r1225','r1226','r1227'):
    b=L(r+'/baseline/results.json')['bands']['high']; s=L(r+'/sat_excluded/results.json')['bands']['high']
    for k,nm in (('shrink_minus_ask','candidate − ask'),('shrink_minus_incumbent','candidate − incumbent'),('shrink_minus_raw','candidate − raw model')):
        add(r[1:],nm+f' (high band p>.9)',b['n'],b[k]['game_ci'],s['n'],s[k]['game_ci'])
b=L('r165_nba_micro/baseline/results.json')['bands']['high']; s=L('r165_nba_micro/sat_excluded/results.json')['bands']['high']
for k,nm in (('candidate_minus_ask','candidate − ask'),('candidate_minus_incumbent','candidate − incumbent'),('candidate_minus_raw','candidate − raw model')):
    add('165',nm+' (high band p>.9)',b['n'],b[k]['game']['ci'],s['n'],s[k]['game']['ci'])
    add('165',nm+' DATE-cluster',b['n'],b[k]['date']['ci'],s['n'],s[k]['date']['ci'])
b=L('r1218/baseline/results.json')['test']['paired']; s=L('r1218/sat_excluded/results.json')['test']['paired']
for k in ('ask','cap','raw'):
    nb=L('r1218/baseline/results.json')['test']['candidate']['n'] if 'candidate' in L('r1218/baseline/results.json')['test'] else '?'
    ns=L('r1218/sat_excluded/results.json')['test']['candidate']['n'] if 'candidate' in L('r1218/sat_excluded/results.json')['test'] else '?'
    add('1218',f'test cap-candidate vs {k} (game)',nb,b[k]['game_ci'],ns,s[k]['game_ci']); add('1218',f'test cap-candidate vs {k} (DATE)',nb,b[k]['date_ci'],ns,s[k]['date_ci'])
b=L('r164_nba_maker/baseline/results.json')['test']['above_90']['paired']; s=L('r164_nba_maker/sat_excluded/results.json')['test']['above_90']['paired']
for k in ('ask_brier','ask_ll','incumbent_ll','raw_brier','raw_ll'):
    add('164(maker)',f'above_90 {k} (game)',b.get('n','-'),b[k]['game_ci'],s.get('n','-'),s[k]['game_ci'])
(H/'HEADLINE.md').write_text('\n'.join(out)+'\n'); print('\n'.join(out))
