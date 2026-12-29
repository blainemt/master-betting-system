#!/usr/bin/env python3
"""Bounded, read-only ticket source inventory; descriptive, not an OOS test.

Limits: only explicit Nov 20–24 PT filenames, ledger placements and leg game
starts, and only explicit per-leg settlements timestamped no later than Nov 24.
No caches, API calls, synthetic fills, inferred lost legs or holdout access.
"""
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo
import json
import math
import re

ROOT = Path(__file__).resolve().parents[5]
BET_ROOT = (ROOT / 'data' / 'real_bets').resolve()
LEDGER = ROOT / 'data' / 'real_kalshi_combos.jsonl'
START, END = date(2026, 11, 20), date(2026, 11, 24)
PT = ZoneInfo('America/Los_Angeles')
BUCKETS = ((0, .7, '<70'), (.7, .8, '70–<80'), (.8, .9, '80–<90'), (.9, .95, '90–<95'), (.95, 1.000001, '95–100'))


def ptdate(value):
    if not isinstance(value, str):
        return None
    try:
        d = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if d.tzinfo is None:
            return None
        return d.astimezone(PT).date()
    except ValueError:
        return None


def in_window(value):
    d = ptdate(value)
    return d is not None and START <= d <= END


def eligible_name(name):
    n = name.lower()
    if not n.endswith('_legs.json'):
        return False
    return any(re.search(r'(?:^|[_-])(?:nov0?'+str(day)+r'|2026[_-]?11[_-]?'+str(day)+r')(?:[_-]|$)', n) for day in range(20, 25))


def safe_receipt(value):
    if not isinstance(value, str):
        return None
    path = (ROOT / value).resolve()
    if path.parent != BET_ROOT or not eligible_name(path.name) or not path.is_file():
        return None
    return path


def number(v):
    if isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) and 0 <= f <= 1 else None


def model_p(leg):
    # A generic p does not document model provenance; raw_p is not presumed calibrated.
    if 'model_p' in leg:
        return number(leg['model_p'])
    source = str(leg.get('probability_source') or '').lower()
    if 'model' in source and not any(x in source for x in ('market', 'blend', 'fallback')):
        return number(leg.get('p'))
    return None


def terminal(leg):
    # Require separately timed final settlement before accessing outcome.
    if not in_window(leg.get('settled_at')) or str(leg.get('status', '')).lower() not in ('settled', 'final', 'finalized'):
        return None
    side = str(leg.get('side') or '').lower()
    if side not in ('yes', 'no'):
        return None
    r = str(leg.get('result') or '').lower()
    return int(r == side) if r in ('yes', 'no') else None


def main():
    counts = Counter()
    matches = defaultdict(list)
    for path in BET_ROOT.glob('*_legs.json'):
        if eligible_name(path.name):
            counts['dated_candidate_files'] += 1
    with LEDGER.open() as f:
        for line in f:
            try:
                row = json.loads(line)
            except (ValueError, TypeError):
                counts['malformed_ledger_lines'] += 1
                continue
            if not isinstance(row, dict) or not in_window(row.get('placed_at')):
                continue
            counts['ledger_rows_in_window'] += 1
            path = safe_receipt(row.get('legs_file'))
            if path is None:
                counts['ledger_rows_without_safe_dated_file'] += 1
                continue
            matches[path].append(row)
    buckets = {label: {'probabilities': 0, 'settled': 0, 'hits': 0} for _, _, label in BUCKETS}
    seen = set()
    money = []
    for path, records in sorted(matches.items()):
        if len(records) != 1:
            counts['ambiguous_ledger_file_links'] += 1
            continue
        record = records[0]
        try:
            payload = json.loads(path.read_text())
        except (OSError, ValueError):
            counts['unreadable_files'] += 1
            continue
        legs = payload if isinstance(payload, list) else payload.get('legs', []) if isinstance(payload, dict) else []
        if not isinstance(legs, list):
            counts['unsupported_payloads'] += 1
            continue
        counts['matched_files'] += 1
        stake = record.get('stake')
        if isinstance(stake, (int, float)) and not isinstance(stake, bool) and math.isfinite(stake) and stake >= 0:
            money.append(stake)
        for leg in legs:
            if not isinstance(leg, dict) or not in_window(leg.get('start_utc')):
                counts['legs_without_in_window_timed_start'] += 1
                continue
            counts['in_window_legs'] += 1
            ticker = leg.get('ticker') or leg.get('kalshi_ticker')
            side = str(leg.get('side') or '').lower()
            if not isinstance(ticker, str) or side not in ('yes', 'no'):
                counts['legs_missing_ticker_or_side'] += 1
                continue
            key = (ticker, side)
            if key in seen:
                counts['duplicate_ticker_side'] += 1
                continue
            seen.add(key)
            p = model_p(leg)
            if p is None:
                counts['legs_missing_explicit_model_probability'] += 1
                continue
            label = next(label for lo, hi, label in BUCKETS if lo <= p < hi)
            buckets[label]['probabilities'] += 1
            y = terminal(leg)
            if y is None:
                counts['model_legs_without_timed_final_binary_result'] += 1
                continue
            buckets[label]['settled'] += 1
            buckets[label]['hits'] += y
    out = {'scope': 'live-tier only, understates historical loss (-$2.8k lifetime); selected, exposed and descriptive; no OOS claim',
           'placement_and_game_window_PT': [str(START), str(END)], 'counts': dict(sorted(counts.items())),
           'bucket_counts': buckets, 'matched_ticket_stake_dollars': round(sum(money), 2),
           'stake_records': len(money), 'settled_pnl_dollars': None,
           'limits': 'Stored stake is not profit. No independent timestamp provenance, timed bid, fills, fees, joint forecasts or model promotion established.'}
    print(json.dumps(out, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
