#!/usr/bin/env python3
"""Prepare candidate paper quotes for the existing NCAAB PRESAFE prereg.

Input is independently captured, already normalized JSONL; this program does not
fetch quotes, infer event identities, inspect settlement or score a look. Its
output is preliminary until the specified identity, seal and model audits pass.
"""
import argparse
import collections
import datetime as dt
import hashlib
import json
import math
from pathlib import Path


def timestamp(value):
    t = dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
    if t.tzinfo is None or t.utcoffset() is None:
        raise ValueError('timezone required')
    return t.astimezone(dt.timezone.utc)


def probability(value):
    if isinstance(value, bool):
        raise ValueError('boolean price')
    value = float(value)
    if not math.isfinite(value) or not 0 < value < 1:
        raise ValueError('probability outside (0,1)')
    return value


def candidates(rows):
    # Keep all eligible records until the last record per market is selected;
    # require explicit evidence links rather than guessing from team names.
    eligible = collections.defaultdict(list)
    reasons = collections.Counter()
    for r in rows:
        try:
            if r['family'] not in ('winner', 'spread', 'total'):
                raise ValueError('unsupported family')
            if not all(isinstance(r[k], str) and r[k].strip() for k in
                       ('game_id', 'ticker', 'quote_source', 'quote_receipt_sha256',
                        'identity_evidence', 'settlement_rule_evidence', 'model_id')):
                raise ValueError('missing provenance')
            digest = r['quote_receipt_sha256']
            if len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
                raise ValueError('invalid receipt hash')
            start = timestamp(r['start_utc'])
            if timestamp(r['forecast_known_at']) >= start or timestamp(r['quote_observed_at']) >= start:
                raise ValueError('not pretip')
            if r['family'] != 'winner':
                strike = float(r['strike'])
                if not math.isfinite(strike) or abs(strike * 2 - round(strike * 2)) > 1e-9 or round(strike * 2) % 2 != 1:
                    raise ValueError('non half-point strike')
            p, bid, ask = map(probability, (r['yes_model_probability'], r['yes_bid'], r['yes_ask']))
            if bid > ask:
                raise ValueError('crossed quote')
            no_ask = probability(r['no_ask']) if r.get('no_ask') is not None else 1-bid
            no_bid = probability(r['no_bid']) if r.get('no_bid') is not None else 1-ask
            if no_bid > no_ask:
                raise ValueError('crossed NO quote')
            eligible[(r['game_id'], r['family'], r['ticker'])].append((timestamp(r['quote_observed_at']), r, p, bid, ask, no_bid, no_ask))
        except (KeyError, TypeError, ValueError, OverflowError) as e:
            reasons[str(e)] += 1

    ticker_mappings = collections.defaultdict(set)
    for game, family, ticker in eligible:
        ticker_mappings[ticker].add((game, family))
    choices = collections.defaultdict(list)
    for (game, family, ticker), group in eligible.items():
        if len(ticker_mappings[ticker]) != 1:
            reasons['ticker maps to multiple events or families'] += 1
            continue
        fixed = ('model_id', 'start_utc', 'forecast_known_at', 'yes_model_probability',
                 'strike', 'identity_evidence', 'settlement_rule_evidence')
        if len({json.dumps([x[1].get(k) for k in fixed]) for x in group}) != 1:
            reasons['inconsistent market or forecast identity'] += 1
            continue
        latest = max(x[0] for x in group)
        tied = [x for x in group if x[0] == latest]
        # Do not silently choose between conflicting observations at the same time.
        if len({json.dumps(x[1], sort_keys=True) for x in tied}) != 1:
            reasons['ambiguous latest quote'] += 1
            continue
        _, row, yes_p, bid, ask, no_bid, no_ask = tied[0]
        for side, p, side_bid, side_ask in (('YES', yes_p, bid, ask), ('NO', 1-yes_p, no_bid, no_ask)):
            choices[(game, family)].append({**row, 'side': side, 'model_probability': p,
                'side_bid': side_bid, 'side_ask': side_ask,
                'side_midpoint': (side_bid + side_ask)/2, 'gap': p-side_ask})
    selected = [min(group, key=lambda r: (-r['gap'], r['ticker'], r['side'] != 'YES'))
                for _, group in sorted(choices.items())]
    return selected, dict(reasons)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('input_jsonl', type=Path)
    args = ap.parse_args()
    raw = args.input_jsonl.read_bytes()
    rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
    selected, rejected = candidates(rows)
    print(json.dumps({'status': 'PRELIMINARY_NOT_SCORED',
        'input_sha256': hashlib.sha256(raw).hexdigest(), 'input_rows': len(rows),
        'rejected': rejected, 'selected': selected,
        'warning': 'Verify mapping, settlement terms, first forecast, quote receipt, model probabilities, seals and ledger before any score.'},
        indent=2, sort_keys=True, allow_nan=False))


if __name__ == '__main__':
    main()
