"""Offline date-split Model 80–89% shrink experiment; never changes production."""
import argparse
import json
import math
import sqlite3
from pathlib import Path

import unders_tracking as tracking

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / 'research/loop_runs/unders_less_wave26_2026-10-28'


def bucket(row):
    return .80 <= row['p'] < .89


def score(rows, alpha=1):
    if not rows:
        return dict(n=0, hit=None, model=None, abs_gap=None, brier=None)
    ps = [.5 + alpha * (r['p'] - .5) if bucket(r) else r['p'] for r in rows]
    hit = sum(r['y'] for r in rows) / len(rows)
    model = sum(ps) / len(ps)
    return dict(n=len(rows), hit=hit, model=model, abs_gap=abs(hit-model),
                brier=sum((p-r['y'])**2 for p, r in zip(ps, rows))/len(rows))


def evaluate(sides, split_dates=None):
    dates = sorted({r['date'] for rows in sides.values() for r in rows})
    cut = max(1, min(len(dates)-1, int(len(dates)*2/3)))
    train_dates, held_dates = split_dates or (dates[:cut], dates[cut:])
    out = dict(status='PAPER/EXPERIMENTAL', promoted=False, game_date_basis='UTC start date, matching unders_tracking',
               train_dates=train_dates, holdout_dates=held_dates, sides={})
    for side, rows in sides.items():
        rows = [r for r in rows if isinstance(r['p'], (int, float)) and math.isfinite(r['p']) and 0 < r['p'] <= 1]
        train = [r for r in rows if r['date'] in train_dates and bucket(r)]
        held = [r for r in rows if r['date'] in held_dates]
        # Ridge toward no change (alpha=1), fit only on earlier dates.
        # Fixed penalty=2 chosen before inspecting holdout; no tuning on holdout.
        alpha = min(1., max(0., (2 + sum((r['p']-.5)*(r['y']-.5) for r in train)) /
                                      (2 + sum((r['p']-.5)**2 for r in train))))
        target = [r for r in held if bucket(r)]
        before, after = score(target), score(target, alpha)
        out['sides'][side] = dict(alpha=alpha, train=score(train), holdout_bucket_baseline=before,
                                 holdout_bucket_shrink=after, holdout_all_baseline=score(held),
                                 holdout_all_shrink=score(held, alpha),
                                 other_buckets_unchanged=True,
                                 improves=bool(target and after['brier'] < before['brier'] and after['abs_gap'] < before['abs_gap']),
                                 holdout_bucket_by_date={d: dict(baseline=score([r for r in target if r['date']==d]),
                                                                shrink=score([r for r in target if r['date']==d], alpha)) for d in held_dates})
    return out


def expanded(sides):
    """Expanding windows plus adjacent-date sensitivity; pool each holdout once."""
    sides = {side: [r for r in rows if isinstance(r['p'], (int, float)) and math.isfinite(r['p']) and 0 < r['p'] <= 1]
             for side, rows in sides.items()}
    dates = sorted({r['date'] for rows in sides.values() for r in rows})
    splits = []
    pooled = {side: [] for side in sides}
    for i in range(1, len(dates)):
        plans = [('expanding', dates[:i])]
        if i > 1:
            plans.append(('adjacent', dates[i-1:i]))
        for kind, train_dates in plans:
            subset = {side: [r for r in rows if r['date'] in train_dates + [dates[i]]]
                      for side, rows in sides.items()}
            # Explicit dates avoid the legacy two-thirds split with longer histories.
            fit = evaluate_split(subset, train_dates, [dates[i]])
            fit['kind'] = kind
            splits.append(fit)
            if kind == 'expanding':
                for side, rows in subset.items():
                    alpha = fit['sides'][side]['alpha']
                    pooled[side].extend(dict(r, adjusted=.5 + alpha*(r['p']-.5))
                                        for r in rows if r['date'] == dates[i] and bucket(r))
    summary = {}
    for side, rows in pooled.items():
        after = score([dict(r, p=r['adjusted']) for r in rows])
        baseline = score(rows)
        summary[side] = dict(baseline=baseline, shrink=after,
                             improves=bool(rows and after['abs_gap'] < baseline['abs_gap'] and after['brier'] < baseline['brier']))
    return dict(status='PAPER/EXPERIMENTAL', promoted=False, dates=dates, splits=splits,
                pooled_expanding=summary, blocker='Need more graded dates after 2026-10-23; sparse holdouts and game clustering prevent promotion.')


def evaluate_split(sides, train_dates, held_dates):
    # Reuse the identical fixed estimator while selecting dates explicitly.
    return evaluate(sides, split_dates=(train_dates, held_dates))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--db', type=Path, default=ROOT/'data/master.db')
    ap.add_argument('--output', type=Path, default=DEST)
    args = ap.parse_args()
    with sqlite3.connect(f'file:{args.db}?mode=ro', uri=True) as c:
        c.row_factory = sqlite3.Row
        sides = {side: tracking.rows(c, side) for side in ('under', 'over')}
        result = evaluate(sides)
        expansion = expanded(sides)
        result['shrink_flags'] = dict(c.execute("SELECT coalesce(flags,'') AS f,count(*) FROM pick_log WHERE flags LIKE '%calibration_shrink=%' GROUP BY f").fetchall())
    # Summarize flags without copying unrelated metadata into the research artifact.
    flags = {}
    for raw, n in result.pop('shrink_flags').items():
        for flag in json.loads(raw):
            if flag.startswith('calibration_shrink='):
                flags[flag] = flags.get(flag, 0) + n
    result['existing_market_shrink_flags'] = flags
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output/'OOS_80_89_SHRINK.json').write_text(json.dumps(result, indent=2)+'\n')
    note = ['# Model 80–89% date-split OOS shrink', '', '**PAPER/EXPERIMENTAL — production weights unchanged.**', '',
            'Earliest exact-contract captures from unders_tracking (graded pregame pick_log plus official lists); win/loss only. '
            'Split all sides on the same sorted UTC game dates: first two thirds train, remaining dates held out. '
            'Same-date games never cross the split. UTC date matches the tracker; this is not a PT slate split. '
            'Existing source deduplication is retained; legs within games and alternate strikes remain correlated.', '',
            'Candidate: p_new = 0.5 + alpha*(p_model−0.5) only for 0.80 ≤ Model < 0.89. '
            'Fit alpha in [0,1] by squared loss on training rows, with fixed ridge penalty 2 toward alpha=1. '
            'All other buckets unchanged. Empty training buckets imply alpha=1. No holdout tuning.', '',
            'The calibration_shrink=0.85 flag shrinks **market** probability toward 0.5 in picks.true_prob(), '
            'before ordinary model/market blending (strong-disagreement safety blending follows a separate branch; see picks.py and edge_log.py). It does not directly multiply stored model_prob. '
            'This experiment uses stored Model %, never blended_prob or fair_prob, and does not undo or stack that market shrink.', '',
            f"Train dates: {result['train_dates']}. Holdout dates: {result['holdout_dates']}.", '']
    for side, v in result['sides'].items():
        note += [f"## {side.title()}", '', f"Alpha={v['alpha']:.6f}; training bucket n={v['train']['n']}.", '',
                 f"Holdout baseline: {json.dumps(v['holdout_bucket_baseline'])}", '',
                 f"Holdout candidate: {json.dumps(v['holdout_bucket_shrink'])}", '',
                 f"Both calibration gap and Brier improve: {v['improves']}. Full holdout: {json.dumps(v['holdout_all_baseline'])} → {json.dumps(v['holdout_all_shrink'])}.", '']
    note += ['No promotion: this single retrospective date split is exploratory, with correlated contracts and sparse target-bucket dates. '
             'Even a favorable pooled score needs prospective game-clustered replication and market-level stability before production use. '
             'NBA 80–90% is not labeled calibrated confidence. See JSON for per-date scores and existing flag counts.', '',
             'Reproduce: `PYTHONPATH=. python3 scripts/unders_oos_shrink.py`. Read-only database; no network.', '']
    (args.output/'OOS_80_89_SHRINK.md').write_text('\n'.join(note))
    expansion['existing_market_shrink_flags'] = flags
    (args.output/'OOS_80_89_EXPANDED.json').write_text(json.dumps(expansion, indent=2)+'\n')
    lines = ['# Expanded Model 80–89% OOS', '', '**PAPER/EXPERIMENTAL; no promotion.**', '',
             'Actual UTC game dates: ' + ', '.join(expansion['dates']), '',
             'Same earliest-contract rules for overs and unders from unders_tracking. Fixed ridge=2 toward alpha=1; fit earlier dates only. Stored model_prob only; calibration_shrink=0.85 is market-side and is never stacked onto Model.', '',
             '| Split (UTC) | Side | Train n | Alpha | Holdout n | Abs gap before → after | Brier before → after | Both improve |',
             '|---|---|---:|---:|---:|---|---|---|']
    for split in expansion['splits']:
        for side, v in split['sides'].items():
            b, a = v['holdout_bucket_baseline'], v['holdout_bucket_shrink']
            fmt = lambda x: 'NA' if x is None else f'{x:.6f}'
            lines.append(f"| {split['kind']}: {','.join(split['train_dates'])} → {','.join(split['holdout_dates'])} | {side} | {v['train']['n']} | {v['alpha']:.6f} | {b['n']} | {fmt(b['abs_gap'])} → {fmt(a['abs_gap'])} | {fmt(b['brier'])} → {fmt(a['brier'])} | {v['improves']} |")
    lines += ['', 'Pooled expanding windows (each held-out contract once; adjacent checks excluded):', '',
              '```json', json.dumps(expansion['pooled_expanding'], indent=2), '```', '',
              expansion['blocker'], '',
              'Contracts share games, players and alternate strikes. Contract n is not independent game n. The adjacent and expanding Oct 23 tests overlap and are sensitivity checks, not additional independent evidence. Full-holdout and per-date scores are in JSON; bucket improvements can worsen aggregate calibration. No future-date or market-level replication is available.', '',
              'Reproduce: `PYTHONPATH=. python3 scripts/unders_oos_shrink.py` (read-only SQLite, no network).', '']
    (args.output/'OOS_80_89_EXPANDED.md').write_text('\n'.join(lines))
    print(json.dumps(expansion['pooled_expanding']))


if __name__ == '__main__':
    main()
