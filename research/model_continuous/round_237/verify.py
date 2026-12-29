#!/usr/bin/env python3
"""Independently cross-check saved features against round 233's verified history and scores with scalar math."""
from pathlib import Path
from datetime import datetime
from collections import Counter
import hashlib,json,math
import numpy as np
here=Path(__file__).resolve().parent
root=here.parents[2]
rows=json.loads((here/'rows.json').read_text()); old=json.loads((root/'research/model_continuous/round_233/rows.json').read_text()); result=json.loads((here/'results.json').read_text()); original={r['gid']:r for r in old}; scores={k:[0.,0.] for k in result['metrics']}; n=0
for r in rows:
    o=original[r['gid']]; t=datetime.fromisoformat(r['candle']); p=[]
    for name in ('home_prior','away_prior'):
        p.append([x['game_id'] for x in o[name] if datetime.fromisoformat(x['start'])<t])
        assert p[-1]==[x['gid'] for x in r[name]]
    diff=len(p[0])-len(p[1]); f=max(-3,min(3,diff))/3; d=max(-3,min(3,(o['away_miles']-o['home_miles'])/1000)); x=f*d
    assert abs(x-r['x'])<1e-12 and r['difference']==diff
    for k,delta in [('positive',.15*x),('negative',-.15*x),('positive_main',.15*f),('negative_main',-.15*f)]:
        z=math.log(o['model']/(1-o['model']))+delta; assert abs(1/(1+math.exp(-z))-r[k])<1e-12
    assert all(r[k]==o[k] for k in ('ticker','y','ask','model','candle'))
    for k in scores:
        prob=r[k]; q=max(.001,min(.999,prob)); scores[k][0]+=(prob-r['y'])**2; scores[k][1]+=-r['y']*math.log(q)-(1-r['y'])*math.log(1-q)
    n+=1
assert n==result['n']==len(original)==157 and sum(r['y'] for r in rows)==result['hits']; assert len({r['date'] for r in rows})==result['dates']
assert Counter(r['difference'] for r in rows)==Counter({int(k):v for k,v in result['difference_counts'].items()})
assert sum(r['x']!=0 for r in rows)==result['nonzero_interaction']
for k,(b,l) in scores.items():
    assert abs(b/n-result['metrics'][k]['brier'])<1e-12 and abs(l/n-result['metrics'][k]['logloss'])<1e-12
for rel,h in result['source_sha256'].items():
    with (root/rel).open('rb') as f: assert hashlib.file_digest(f,'sha256').hexdigest()==h
print(json.dumps({'rows_verified':n,'scores_verified':list(scores),'source_hashes_verified':len(result['source_sha256']),'history_check':'round_233 saved prior lists filtered by candle','bootstrap_independently_verified':False},indent=2))
