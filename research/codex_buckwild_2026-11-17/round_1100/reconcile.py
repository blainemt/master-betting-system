#!/usr/bin/env python3
"""Reconcile only the already-published R247 first-date frozen NHL totals."""
import base64, gzip, hashlib, json, math, subprocess
from decimal import Decimal as D, ROUND_CEILING
from pathlib import Path

base = Path(__file__).resolve().parent.parent
source = subprocess.check_output(['git', 'show', 'e80af8240:research/codex_buckwild_2026-11-17/round_247/freeze_summary.json'])
custody = json.loads((base/'round_1001/custody.json').read_text())
assert hashlib.sha256(source).hexdigest() == custody['summary_sha256']
summary = json.loads(source)
rows = [r for r in summary['games'] if r['reason'] == 'book_observed_rules_and_forecast_unverified']
with gzip.open(base/'round_1001/settlements.json.gz', 'rt') as f: replies = json.load(f)
reps = {r['ticker']: r for r in replies}
assert len(rows) == len(replies) == len(reps) == 12
assert len({r['ticker'] for r in rows}) == len({r['game_id'] for r in rows}) == 12
by_side = {'over': [], 'under': []}
fee = lambda p: (D(100)*D('.07')*p*(1-p)).to_integral_value(rounding=ROUND_CEILING)/100
for row in rows:
    rep = reps[row['ticker']]
    body = base64.b64decode(rep['body_b64'])
    assert hashlib.sha256(body).hexdigest() == rep['sha256'] and rep['status'] == 200
    market = json.loads(body)['market']
    assert market['ticker'] == row['ticker'] and market['status'] == 'finalized' and market['result'] in ('yes', 'no')
    yask, nask = D(row['over_ask']), D(row['under_ask'])
    assert 0 < yask < 1 and 0 < nask < 1 and yask+nask >= 1
    mid = (yask + 1 - nask)/2
    for side, ask, p, hit in (('over', yask, mid, market['result']=='yes'), ('under', nask, 1-mid, market['result']=='no')):
        q=ask+D('.01')
        assert q < 1
        by_side[side].append((ask,p,int(hit),ask+fee(ask),q+fee(q)))

def metrics(items):
    n=len(items); hits=sum(x[2] for x in items); cost=sum(x[3] for x in items); stress=sum(x[4] for x in items)
    def losses(idx):
        probs=[float(x[idx]) for x in items]
        brier=sum((p-x[2])**2 for p,x in zip(probs,items))/n
        ll=sum(-(x[2]*math.log(max(.001,min(.999,p)))+(1-x[2])*math.log(1-max(.001,min(.999,p)))) for p,x in zip(probs,items))/n
        return {'brier':brier,'log_loss':ll}
    mean_ask=sum(x[0] for x in items)/n
    return {'n':n,'hits':hits,'mean_ask':float(mean_ask),'hit_rate':hits/n,'hit_minus_ask':hits/n-float(mean_ask),
            'ask_score':losses(0),'midpoint_score':losses(1),'fee_proxy_cost':float(cost),'fee_proxy_roi':float((D(hits)-cost)/cost),
            'stress_cost':float(stress),'stress_roi':float((D(hits)-stress)/stress)}
out={'source_sha256':hashlib.sha256(source).hexdigest(),'games':len(rows),'interpretation':'previously published, one date, same sample; midpoint diagnostic is exposed and has no verified fills',
     'over':metrics(by_side['over']),'under':metrics(by_side['under']),'both_sides':metrics(by_side['over']+by_side['under'])}
prior=json.loads((base/'round_1001/score.json').read_text())
for side in by_side:
    for new, old in [('n','n'),('hits','wins'),('mean_ask','mean_ask'),('hit_rate','hit_rate'),('hit_minus_ask','hit_minus_ask'),('fee_proxy_cost','cost'),('fee_proxy_roi','roi'),('stress_cost','stress_cost'),('stress_roi','stress_roi')]:
        assert abs(out[side][new]-prior['results'][side][old]) < 1e-10, (side,new)
Path(__file__).with_name('reconciliation.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
