#!/usr/bin/env python3
"""Outcome-blind audit of a previously reported, quote-only R140 discovery cohort."""
import collections
import datetime as dt
import json
import math
from pathlib import Path

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent / 'round_140' / 'cohort.json'


def timestamp(value):
    if not isinstance(value, str):
        raise ValueError('missing timestamp')
    parsed = dt.datetime.fromisoformat(value)
    if parsed.utcoffset() is None:
        raise ValueError('naive timestamp')
    return parsed


def validate_path(row):
    """Return issues, elapsed gaps and wall-vs-monotonic drift, without trading inference."""
    issues, gaps, drifts = [], [], []
    try:
        origin = timestamp(row['first_end'])
        path = row['path']
        if not isinstance(path, list):
            raise ValueError('path not list')
        prev = 0.0
        prev_wall = origin
        for p in path:
            seconds = p['seconds']
            if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or not math.isfinite(seconds):
                raise ValueError('invalid elapsed time')
            end = timestamp(p['end'])
            gap = seconds - prev
            gaps.append(gap)
            drifts.append(abs((end - origin).total_seconds() - seconds))
            if gap <= 0 or end <= prev_wall:
                issues.append('nonpositive_elapsed')
            if gap > 45.000001:
                issues.append('gap_over_45_seconds')
            prev, prev_wall = seconds, end
    except (KeyError, TypeError, ValueError, OverflowError):
        issues.append('missing_or_invalid_path_time')
    return issues, gaps, drifts


def audit(data):
    rows = data['intentions']
    markets = data['markets']
    issues = collections.Counter()
    gaps, drifts, margins = [], [], []
    paths_by_side = collections.defaultdict(set)
    groups = collections.Counter()
    games, tickers, sides = set(), set(), set()
    for row in rows:
        problems, row_gaps, row_drifts = validate_path(row)
        issues.update(set(problems))
        gaps.extend(row_gaps)
        drifts.extend(row_drifts)
        tick, side, game = row['ticker'], row['side'], row['game']
        games.add(game); tickers.add(tick); sides.add((tick, side))
        groups[(tick, side, row['paper_bid_cents'])] += 1
        paths_by_side[(tick, side)].add(json.dumps([row['first_end'], row['path']], sort_keys=True))
        if len(row['path']) != 6:
            issues['not_six_subsequent_observations'] += 1
        try:
            start = timestamp(markets[tick]['start'])
            if markets[tick]['game'] != game:
                issues['game_identifier_mismatch'] += 1
            for endpoint in [row['first_end']] + [p['end'] for p in row['path']]:
                margin = (start - timestamp(endpoint)).total_seconds()
                margins.append(margin)
                if margin < 3600:
                    issues['endpoint_lt_60_minutes_before_recorded_tip'] += 1
        except (KeyError, TypeError, ValueError, OverflowError):
            issues['missing_or_invalid_recorded_tip'] += 1
    duplicate_groups = [n for n in groups.values() if n > 1]
    return {
        'intentions': len(rows), 'games': len(games), 'tickers': len(tickers),
        'ticker_sides': len(sides), 'ticker_side_price_groups': len(groups),
        'duplicate_price_groups': len(duplicate_groups),
        'rows_in_duplicate_price_groups': sum(duplicate_groups),
        'extra_labels_at_identical_price': sum(n-1 for n in duplicate_groups),
        'path_lengths': dict(sorted(collections.Counter(len(r['path']) for r in rows).items())),
        'censor_reasons': dict(collections.Counter(r['censor'] for r in rows)),
        'ticker_sides_with_inconsistent_saved_paths': sum(len(v) != 1 for v in paths_by_side.values()),
        'subsequent_intervals_checked': len(gaps),
        'min_gap_seconds': min(gaps) if gaps else None,
        'max_gap_seconds': max(gaps) if gaps else None,
        'max_wall_vs_monotonic_elapsed_difference_seconds': max(drifts) if drifts else None,
        'minimum_endpoint_to_recorded_tip_seconds': min(margins) if margins else None,
        'issues': dict(issues),
        'scope': 'Recorded local response-end UTC and monotonic elapsed times; recorded pregame schedule, not independently authenticated. No exchange clock, continuous book, queue, actual fill, outcome, fee or settlement verified.'
    }


def main():
    data = json.loads(SOURCE.read_text())
    if data.get('outcomes_accessed') is not False:
        raise SystemExit('refuse cohort without explicit outcome-blind marker')
    result = audit(data)
    (HERE / 'path_audit.json').write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+'\n')
    print(json.dumps(result, indent=2, sort_keys=True))
    if result['issues'] or result['ticker_sides_with_inconsistent_saved_paths']:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
