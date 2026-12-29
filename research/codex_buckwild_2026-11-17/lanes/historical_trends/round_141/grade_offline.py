#!/usr/bin/env python3
"""R136–139 descriptive scorer; no network and no input reads before embargo.
Authenticity of rules, receipt links and payout must be independently checked.
"""
import datetime as dt
import json
import math
import sys
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
from zoneinfo import ZoneInfo

GATE = dt.datetime(2026, 12, 5, 12, tzinfo=ZoneInfo('America/Los_Angeles'))


def fee(price):
    p = Decimal(str(price))
    return (Decimal(100)*Decimal('.07')*p*(1-p)).to_integral_value(rounding=ROUND_CEILING)/100


def score(rows, evidence):
    if not rows or evidence.get('rules_authenticated') is not True or evidence.get('all_contracts_settled') is not True:
        raise ValueError('nonempty cohort, verified rules and all settlements required')
    contracts = evidence.get('contracts')
    if not isinstance(contracts, dict):
        raise ValueError('contracts must be keyed by ticker')
    tickers = [r['ticker'] for r in rows]
    games = [r['game_id'] for r in rows]
    if len(set(tickers)) != len(tickers) or len(set(games)) != len(games) or set(tickers) != set(contracts):
        raise ValueError('duplicate ticker/game or incomplete settlement set')
    economy = {k: {'n': 0, 'excluded': 0, 'cost': Decimal(0), 'net': Decimal(0)} for k in ('yes', 'no', 'yes_stress', 'no_stress')}
    values = {k: [] for k in ('ask', 'normalized', 'plus', 'minus')}
    statuses = {'binary': 0, 'nonbinary_or_void': 0}
    for row in rows:
        s = contracts[row['ticker']]
        if s.get('status') not in ('settled', 'void') or not s.get('settlement_evidence') or not s.get('rules_evidence'):
            raise ValueError('terminal status and per-contract evidence required')
        payouts = {}
        for side in ('yes', 'no'):
            p = Decimal(str(row['quote'][side+'_ask']))
            payout = Decimal(str(s[side+'_payout']))
            if not p.is_finite() or not (0 < p < 1) or not payout.is_finite() or not (0 <= payout <= 1):
                raise ValueError('invalid price or payout')
            payouts[side] = payout
            for stress, key in ((Decimal(0), side), (Decimal('.01'), side+'_stress')):
                price = p+stress; agg = economy[key]
                if price >= 1:
                    agg['excluded'] += 1
                    continue
                cost = price+fee(price)
                agg['n'] += 1; agg['cost'] += cost; agg['net'] += payout-cost
        binary = s['status'] == 'settled' and (payouts['yes'], payouts['no']) in ((1,0),(0,1))
        statuses['binary' if binary else 'nonbinary_or_void'] += 1
        if binary:
            y = float(payouts['yes'])
            for name, value in (('ask', row['quote']['yes_ask']), ('normalized', row['q']), ('plus', row['forecast_plus']), ('minus', row['forecast_minus'])):
                p = float(value)
                if not math.isfinite(p) or not 0 < p < 1:
                    raise ValueError('invalid forecast')
                values[name].append((y,p))
    metrics = {}
    for name, v in values.items():
        if not v:
            metrics[name] = None; continue
        n = len(v)
        metrics[name] = {'mean_forecast': sum(p for y,p in v)/n, 'hit_rate': sum(y for y,p in v)/n,
                         'calibration_hit_minus_forecast': sum(y-p for y,p in v)/n,
                         'brier': sum((y-p)**2 for y,p in v)/n,
                         'log_loss': sum(-y*math.log(p)-(1-y)*math.log1p(-p) for y,p in v)/n}
    for e in economy.values():
        e['roi'] = float(e['net']/e['cost']) if e['cost'] else None
        e['cost'] = float(e['cost']); e['net'] = float(e['net'])
    return {'n': len(rows), **statuses, 'forecast_metrics': metrics, 'economy': economy,
            'inference': 'descriptive only; p, q and CI not computed',
            'execution': 'displayed asks are not verified fills',
            'evidence_limit': 'input assertions and links are not independently verified by this script'}


def main():
    if dt.datetime.now(dt.timezone.utc) < GATE:
        raise SystemExit('Embargo: no input files read before Dec 5 noon PT.')
    if len(sys.argv) != 3:
        raise SystemExit('usage: grade_offline.py CAPTURE_JSON VERIFIED_SETTLEMENT_JSON')
    capture = json.loads(Path(sys.argv[1]).read_text())
    evidence = json.loads(Path(sys.argv[2]).read_text())
    print(json.dumps(score(capture['candidates'],evidence), indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
