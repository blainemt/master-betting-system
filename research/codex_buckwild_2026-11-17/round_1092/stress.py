#!/usr/bin/env python3
"""Stress an already-exposed pregame package without reading outcomes."""
from decimal import Decimal as D, ROUND_CEILING
import hashlib, json, statistics, subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SOURCE = '699ed7d28:research/codex_buckwild_2026-11-17/round_817/capture.json'
def fee(p):
    return (D('7') * p * (1-p)).to_integral_value(rounding=ROUND_CEILING) / 100

def run():
    assert fee(D('0.5')) == D('.02')
    assert fee(D('0.2')) == D('.02')
    assert fee(D('0')) == D('0')
    assert (D('1.000001').to_integral_value(rounding=ROUND_CEILING)) == 2
    for w,s in ((0,0),(1,0),(1,1)):
        assert w + (1-s) == 1 + (w-s)
    raw = subprocess.check_output(['git', 'show', SOURCE], cwd=ROOT)
    data = json.loads(raw, parse_float=D)
    rows = data['selected']
    assert not data['errors'] and len(rows) == data['counts']['selected_games'] == 42
    assert len({r['game_id'] for r in rows}) == 42
    scenarios = {}
    for cents in (0, 1, 2):
        hurdles, excluded = [], 0
        for r in rows:
            raw_prices = [D(str(r[k])) for k in ('winner_ask', 'spread_no_ask_inferred', 'spread_yes_bid')]
            a, b, bid = [x.quantize(D('.00000001')) for x in raw_prices]
            assert all(abs(x-y) <= D('.00000001') for x,y in zip(raw_prices, (a,b,bid)))
            assert 0 < a < 1 and 0 < b < 1 and abs(b + bid - 1) < D('0.00000001')
            base = a+b+fee(a)+fee(b)-1
            assert abs(base+D(str(r['margin']))) < D('0.00000001')
            a += D(cents)/100
            b += D(cents)/100
            if a >= 1 or b >= 1:
                excluded += 1
                continue
            hurdles.append(a+b+fee(a)+fee(b)-1)
        assert len(hurdles)+excluded == 42
        scenarios[str(cents)] = {
            'eligible':len(hurdles), 'excluded':excluded,
            'min':float(min(hurdles)) if hurdles else None,
            'median':float(statistics.median(hurdles)) if hurdles else None,
            'max':float(max(hurdles)) if hurdles else None,
            'strictly_positive_at_hypothetical_q': {str(q):sum(D(q)/100 > h for h in hurdles) for q in (5,10,15)}
        }
    result = {'source':SOURCE,'source_sha256':hashlib.sha256(raw).hexdigest(),
              'selected_games':len(rows),'scenarios_cents_added_to_each_ask':scenarios,
              'settlements_accessed':False,'fee':'rounded single-contract proxy, not authenticated',
              'meaning':'exposed indicative quotes only; scenario q is not a probability estimate'}
    Path(__file__).with_name('stress_results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print(json.dumps(result,indent=2,sort_keys=True))
if __name__ == '__main__':
    run()
