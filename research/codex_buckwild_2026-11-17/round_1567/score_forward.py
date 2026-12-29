#!/usr/bin/env python3
"""One-look scorer for the existing CBB-CM-2026-12-04-PRESAFE prereg.

Input is a separately reviewed, already-joined CSV. This program never fetches
quotes, outcomes, schedules or sealed files. See FORWARD_SCORER.md first.
"""
import argparse
import csv
import hashlib
import json
import math
from decimal import Decimal
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
PREREG = ROOT / 'research/codex_manager/builds/2026-12-03_ncaab/PREREG_NOTE.md'
PREREG_HASH = 'd61501fe306af27794ff924c5d7371ad38ce13e2e833a20b021f60d9f07df9d2'
SAMPLE = 'CBB-CM-2026-12-04-PRESAFE'
FAMILIES = ('winner', 'spread', 'total')
PACIFIC = ZoneInfo('America/Los_Angeles')
# Conservative operational floor: the last of 14 dates starting Dec 4 is Dec 17.
EARLIEST = datetime(2026, 12, 18, 12, tzinfo=PACIFIC)


def digest(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def timestamp(s):
    t = datetime.fromisoformat(s.replace('Z', '+00:00'))
    if t.tzinfo is None:
        raise ValueError('timezone required: ' + s)
    return t.astimezone(timezone.utc)


def authorize(clearance, ledger_path, now):
    """Refuse before reading the observation file; attestations require human review."""
    if now < EARLIEST:
        raise ValueError('before conservative scoring date')
    if digest(PREREG) != PREREG_HASH:
        raise ValueError('prereg hash mismatch')
    if clearance.get('sample_id') != SAMPLE or clearance.get('prereg_sha256') != PREREG_HASH:
        raise ValueError('wrong sample or prereg')
    required = ('all_applicable_seals_released', 'closed_and_sealed_overlaps_excluded',
                'all_cohort_games_final_or_excluded', 'source_custody_and_completeness_reviewed',
                'first_forecasts_and_last_eligible_quotes_verified',
                'hypothesis_family_open_under_three_look_cap')
    if not all(clearance.get(k) is True for k in required):
        raise ValueError('missing affirmative reviewer attestations')
    if not clearance.get('reviewer') or not clearance.get('review_notes') or not clearance.get('family_id'):
        raise ValueError('reviewer, family id and evidence notes required')
    expected_ledger = ROOT / 'research/codex_manager/look_ledger/CBB_CM_20261204_PRESAFE_LOOK.jsonl'
    if Path(ledger_path).resolve() != expected_ledger.resolve():
        raise ValueError('wrong ledger path')
    registered = [json.loads(line) for line in Path(ledger_path).read_text().splitlines() if line.strip()]
    sample_records = [x for x in registered if x.get('sample_id') == SAMPLE]
    if len(sample_records) != 1:
        raise ValueError('look already scored, duplicated or not registered')
    matches = [x for x in sample_records if x.get('sample_id') == SAMPLE
               and x.get('status') == 'registered_before_scoring'
               and x.get('prereg_sha256') == PREREG_HASH
               and x.get('input_sha256') == clearance.get('input_sha256')
               and x.get('family_id') == clearance.get('family_id')]
    if len(matches) != 1 or not (EARLIEST <= timestamp(matches[0]['registered_at_utc']) <= now.astimezone(timezone.utc)):
        raise ValueError('exactly one matching pre-score ledger registration required')


def read_rows(path, now=None):
    now = now or datetime.now(timezone.utc)
    with open(path, newline='', encoding='utf-8') as f:
        rows = list(csv.DictReader(f))
    seen = set()
    game_times = {}
    for r in rows:
        if r['family'] not in FAMILIES or r['side'] not in ('YES', 'NO'):
            raise ValueError('invalid family or side')
        for field in ('game_id', 'ticker', 'quote_source', 'mapping_evidence', 'settlement_source'):
            if not r[field].strip():
                raise ValueError('missing ' + field)
        key = (r['game_id'], r['family'], r['ticker'], r['side'])
        if key in seen:
            raise ValueError('duplicate game/family/ticker/side')
        seen.add(key)
        start, forecast, quote, settled = map(timestamp, (r['start_utc'], r['forecast_utc'], r['quote_utc'], r['settled_utc']))
        if not (forecast < start and quote < start and start < settled <= now):
            raise ValueError('invalid forecast, quote or settlement time')
        times = (start, forecast)
        if r['game_id'] in game_times and game_times[r['game_id']] != times:
            raise ValueError('inconsistent game start or first forecast time')
        game_times[r['game_id']] = times
        day = start.astimezone(PACIFIC).date().isoformat()
        if day < '2026-12-04':
            raise ValueError('game before cohort')
        r['day'] = day
        for field in ('p', 'bid', 'ask'):
            r[field] = float(r[field])
            if not math.isfinite(r[field]) or not 0 < r[field] < 1:
                raise ValueError('invalid probability or quote')
        if r['bid'] > r['ask']:
            raise ValueError('crossed quote')
        if r['outcome'] not in ('0', '1'):
            raise ValueError('only settled binary outcomes allowed')
        r['outcome'] = int(r['outcome'])
        if r['family'] != 'winner':
            strike = float(r['strike'])
            if not math.isfinite(strike) or abs((strike % 1) - 0.5) > 1e-9:
                raise ValueError('non half-point strike')
    if len({r['game_id'] for r in rows}) < 200 or len({r['day'] for r in rows}) < 14:
        raise ValueError('fewer than 200 eligible games or 14 Pacific game dates')
    return rows


def select(rows):
    chosen = {}
    for r in rows:
        key = (r['family'], r['game_id'])
        rank = (-(Decimal(str(r['p'])) - Decimal(str(r['ask']))), r['ticker'], 0 if r['side'] == 'YES' else 1)
        if key not in chosen or rank < chosen[key][0]:
            chosen[key] = (rank, r)
    return [x[1] for x in chosen.values()]


def scores(rows):
    if not rows:
        return None
    y = np.array([r['outcome'] for r in rows], dtype=float)
    p = np.array([r['p'] for r in rows])
    ask = np.array([r['ask'] for r in rows])
    mid = np.array([(r['bid'] + r['ask']) / 2 for r in rows])
    result = {'n': len(rows), 'games': len({r['game_id'] for r in rows}),
              'date_range_pt': [min(r['day'] for r in rows), max(r['day'] for r in rows)],
              'scores': {}, 'calibration': {}}
    for label, q in [('model', p), ('ask', ask), ('midpoint', mid), ('blend', (p + mid) / 2)]:
        result['scores'][label] = {'log_loss': float(np.mean(-y*np.log(q)-(1-y)*np.log1p(-q))),
                                   'brier': float(np.mean((q-y)**2))}
    for lo, hi in ((.70, .80), (.80, .90)):
        mask = (p >= lo) & (p < hi)
        result['calibration'][f'{lo:.2f}-{hi:.2f}'] = {'n': int(mask.sum()),
            'mean_p': float(p[mask].mean()) if mask.any() else None,
            'hits': int(y[mask].sum()), 'hit_rate': float(y[mask].mean()) if mask.any() else None}
    return result


def paper(rows, rng):
    selected = [r for r in rows if Decimal(str(r['p'])) - Decimal(str(r['ask'])) >= Decimal('0.05')]
    result = {'entries': len(selected), 'games': len({r['game_id'] for r in selected}),
              'dates': len({r['day'] for r in selected}), 'wins': sum(r['outcome'] for r in selected),
              'cost': 0.0, 'net_profit': 0.0, 'roi': None, 'holm_p': None}
    if not selected:
        return result, None
    # Integer-cent arithmetic protects the prescribed rounded per-contract fee.
    def cost(r):
        ask = Decimal(str(r['ask']))
        cents = (Decimal('100') * Decimal('0.07') * ask * (1-ask)).to_integral_value(rounding='ROUND_CEILING')
        return float(ask + cents / 100)
    costs = np.array([cost(r) for r in selected])
    profits = np.array([r['outcome'] for r in selected]) - costs
    result.update(cost=float(costs.sum()), net_profit=float(profits.sum()), roi=float(profits.sum()/costs.sum()))
    if result['dates'] < 14:
        return result, None
    days = sorted({r['day'] for r in selected})
    idx = {d: i for i, d in enumerate(days)}
    sums = np.zeros(len(days)); counts = np.zeros(len(days))
    for r, profit in zip(selected, profits):
        sums[idx[r['day']]] += profit
        counts[idx[r['day']]] += 1
    draws = rng.multinomial(len(days), np.full(len(days), 1/len(days)), size=10000)
    means = (draws @ sums) / (draws @ counts)
    if np.ptp(means) < 1e-15:
        return result, None
    obs = profits.mean()
    pval = float((1 + np.count_nonzero(means - obs >= obs - 1e-15))/10001)
    return result, pval


def game_intervals(rows, rng):
    """Simultaneous descriptive intervals; no additional hypothesis tests."""
    if len({r['game_id'] for r in rows}) < 2:
        return None
    game_ids = sorted({r['game_id'] for r in rows})
    pos = {g: i for i, g in enumerate(game_ids)}
    ll = np.zeros(len(game_ids)); br = np.zeros(len(game_ids)); counts = np.zeros(len(game_ids))
    profits = np.zeros(len(game_ids)); costs = np.zeros(len(game_ids))
    for r in rows:
        i = pos[r['game_id']]; p, a, y = r['p'], r['ask'], r['outcome']
        ll[i] += (-y*math.log(p)-(1-y)*math.log1p(-p)) - (-y*math.log(a)-(1-y)*math.log1p(-a))
        br[i] += (p-y)**2-(a-y)**2
        counts[i] += 1
        if Decimal(str(p)) - Decimal(str(a)) >= Decimal('0.05'):
            price = Decimal(str(a))
            fee = (Decimal('100')*Decimal('0.07')*price*(1-price)).to_integral_value(rounding='ROUND_CEILING')/100
            c = float(price + fee)
            profits[i] += y-c; costs[i] += c
    vals_ll, vals_br, vals_roi = [], [], []
    for _ in range(50):
        draw = rng.multinomial(len(game_ids), np.full(len(game_ids), 1/len(game_ids)), size=200)
        denom = draw @ counts
        vals_ll.extend((draw @ ll / denom).tolist())
        vals_br.extend((draw @ br / denom).tolist())
        cost = draw @ costs
        valid = cost > 0
        vals_roi.extend(((draw @ profits)[valid] / cost[valid]).tolist())
    # Bonferroni intervals: six probability differences, three ROI families.
    def bounds(values, alpha):
        return [float(x) for x in np.quantile(values, [alpha/2, 1-alpha/2])]
    return {'model_minus_ask_log_loss_ci': bounds(vals_ll, .05/6),
            'model_minus_ask_brier_ci': bounds(vals_br, .05/6),
            'probability_ci_level': 1-.05/6,
            'paper_roi_ci': bounds(vals_roi, .05/3) if len(vals_roi) == 10000 else None,
            'roi_ci_level': 1-.05/3,
            'note': 'Game-cluster percentile bootstrap, 10000 draws; Bonferroni simultaneous intervals. ROI interval unavailable if any resample has zero cost.'}


def holm(ps):
    out = [1.0] * len(ps)
    prev = 0.0
    for rank, i in enumerate(sorted(range(len(ps)), key=lambda j: ps[j])):
        prev = max(prev, min(1.0, (len(ps)-rank)*ps[i]))
        out[i] = prev
    return out


def main():
    raise RuntimeError('DISABLED: this preparation was outside the authorized settled-or-due NCAAB scope; do not score without a new applicable authorization')
    ap = argparse.ArgumentParser()
    for option in ('clearance', 'ledger', 'input', 'output'):
        ap.add_argument('--'+option, required=True)
    a = ap.parse_args()
    clearance = json.loads(Path(a.clearance).read_text())
    authorize(clearance, a.ledger, datetime.now(timezone.utc))
    if digest(a.input) != clearance.get('input_sha256'):
        raise ValueError('input does not match registered hash')
    rows = read_rows(a.input)
    chosen = select(rows)
    rng = np.random.default_rng(20261204)
    output = {'sample_id': SAMPLE, 'input_sha256': clearance['input_sha256'],
              'prereg_sha256': PREREG_HASH, 'paper_only': True,
              'reviewer': clearance['reviewer'], 'review_notes': clearance['review_notes'],
              'scored_at_utc': datetime.now(timezone.utc).isoformat(),
              'exclusions': clearance.get('exclusions'), 'families': {}, 'pooled': scores(chosen)}
    if not isinstance(output['exclusions'], dict):
        raise ValueError('exclusion counts and reasons required in clearance')
    pvals = []
    ci_rng = np.random.default_rng(1567)
    for family in FAMILIES:
        subset = [r for r in chosen if r['family'] == family]
        pstats, pv = paper(subset, rng)
        output['families'][family] = {'probability_scores': scores(subset), 'paper': pstats, 'game_cluster_intervals': game_intervals(subset, ci_rng)}
        pvals.append(pv)
    for family, adjusted in zip(FAMILIES, holm([p if p is not None else 1.0 for p in pvals])):
        ps = output['families'][family]['paper']
        if pvals[FAMILIES.index(family)] is not None:
            ps['holm_p'] = adjusted
    with open(a.output, 'x', encoding='utf-8') as f:
        json.dump(output, f, indent=2, allow_nan=False)
        f.write('\n')


if __name__ == '__main__':
    main()
