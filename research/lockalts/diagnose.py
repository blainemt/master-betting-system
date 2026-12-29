"""Risk and realized same-game dependence diagnostics, with no invented PMFs."""
from collections import defaultdict
import gzip
import json
import math
import numpy as np
from common import HERE,write,stats


def run():
    with gzip.open(HERE/'contracts.jsonl.gz','rt') as f:rows=[json.loads(line) for line in f]
    scored=[r for r in rows if r['p']>=.95 and r['y'] in (0,1)]
    risks=[]
    for name,chosen in [('all',scored),('proven_independent',[r for r in scored if r['timing']=='proven_pregame' and r['independent_model']])]:
        for elevated in (False,True):
            group=[r for r in chosen if r['elevated_risk']==elevated]
            s=stats(group);s.update(cohort=name,elevated_risk=elevated,
                risk_definition='saved flags/status mention questionable, out, doubtful, restriction, bench or rookie; absence of flags is not proof of safety')
            if s['n']:
                expected=sum(1-r['p'] for r in group)
                s['observed_to_forecast_failure_ratio']=(s['losses']/expected if expected else None)
            risks.append(s)
    games=defaultdict(list)
    for r in scored:
        if r['timing']=='proven_pregame' and r['independent_model']:games[r['game_key']].append(r)
    pairgroups=defaultdict(list)
    for gid,group in games.items():
        # One deterministic rung per player/market/side prevents ladders from
        # dominating the dependence diagnostic. No outcome-based selection.
        representatives={}
        for r in sorted(group,key=lambda r:r['contract_key']):
            representatives.setdefault((r['player_key'],r['market'],r['side']),r)
        reps=list(representatives.values())[:50]
        for i,a in enumerate(reps):
            for b in reps[i+1:]:
                key=a['sport']+'|'+' + '.join(sorted((a['market']+':'+a['side'],b['market']+':'+b['side'])))
                pairgroups[key].append((gid,a['date'],a['y'],b['y'],a['p'],b['p']))
    dependence=[]
    for key,pairs in sorted(pairgroups.items()):
        a=np.array([p[2] for p in pairs],float);b=np.array([p[3] for p in pairs],float)
        phi=float(np.corrcoef(a,b)[0,1]) if a.std()>0 and b.std()>0 else None
        dependence.append(dict(pair=key,pairs=len(pairs),games=len({p[0] for p in pairs}),
            dates=len({p[1] for p in pairs}),observed_both_hit=float(np.mean(a*b)),
            mean_independence_forecast=float(np.mean([p[4]*p[5] for p in pairs])),
            binary_phi=phi,note='Descriptive dependent pairs, not an independent sample or a validated joint model'))
    write(HERE/'risk_dependence.json',dict(risk_groups=risks,same_game_pairs=dependence,
        decision='No same-game two-leg admission without a separately validated joint probability. No validated physical minutes/injury/blowout process was recovered.'))


if __name__=='__main__':run()
