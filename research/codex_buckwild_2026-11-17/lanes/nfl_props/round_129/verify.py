#!/usr/bin/env python3
"""Independently reconstruct aggregate endpoint and compare retained R128 rows."""
import csv,json,math
from pathlib import Path
from collections import defaultdict
import numpy as np
D=Path(__file__).resolve().parent
with (D/'cohort.csv').open() as f: rows=list(csv.DictReader(f))
with (D.parent/'round_128/scored.csv').open() as f: old=list(csv.DictReader(f))
with (D/'results.json').open() as f: report=json.load(f)
keys=lambda r:(r['season'],r['game'],r['team'])
new={keys(r) for r in rows if int(r['season']) in (2023,2024,2025) and int(r['missing'])==0 and int(r['invalid_yards'])==0}
oldkeys={keys(r) for r in old}
assert len(new)==len(oldkeys)==len(old)==900 and new==oldkeys
assert len({keys(r) for r in rows})==len(rows)
assert sum(int(x['missing']) for x in rows)==245
assert sum(int(x['invalid_yards']) for x in rows)==0
rng=np.random.default_rng(1292026); maxerr=0
for label,years in [('2023',{2023}),('2024',{2024}),('2025',{2025}),('validation',{2024,2025})]:
    data=[x for x in rows if int(x['season']) in years]; games=sorted(set(x['game'] for x in data)); bygame=defaultdict(list)
    for x in data:
        assert int(x['short'])==int(int(x['rest'])<7)
        assert int(x['missing'])==int(int(x['qn'])!=1 or int(x['rn'])!=1)
        bygame[x['game']].append(x)
    arr=np.array([[sum(int(x['missing']) for x in bygame[g] if int(x['short'])==1),sum(1 for x in bygame[g] if int(x['short'])==1),sum(int(x['missing']) for x in bygame[g] if int(x['short'])==0),sum(1 for x in bygame[g] if int(x['short'])==0)] for g in games])
    sums=arr.sum(axis=0); point=sums[0]/sums[1]-sums[2]/sums[3]
    idx=rng.integers(0,len(games),size=(10000,len(games))); s=arr[idx].sum(axis=1); v=(s[:,1]>0)&(s[:,3]>0); boot=s[v,0]/s[v,1]-s[v,2]/s[v,3]
    ci=np.quantile(boot,[.025,.975]);p=(1+sum(abs(boot-point)>=abs(point)))/(1+len(boot))
    expected=report['results'][label]; maxerr=max(maxerr,abs(point-expected['difference']),abs(ci[0]-expected['ci95'][0]),abs(ci[1]-expected['ci95'][1]),abs(p-expected['p_two_sided']))
    assert int(sums[1])==expected['short']['n'] and int(sums[3])==expected['normal']['n']
assert maxerr<1e-12
out={'matched_r128_rows':len(new),'unique_team_game_rows':len(rows),'matched_original_missing_count':245,'max_endpoint_and_bootstrap_difference':maxerr,'limitations':'Uses the same cohort and historical sources; does not independently rebuild player selection, authenticate data vintage or infer activity or venue settlement.'}
(D/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
