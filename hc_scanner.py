"""Offline high-confidence paper combos from immutable list snapshots. No order APIs."""
import argparse
from collections import Counter
from datetime import date
from itertools import combinations
import json
import math
from pathlib import Path
import sqlite3

from ui_read_data import read_db

import dabble_payouts
from engine import parlay_rules as rules


def load_frozen(db_path, day):
    """Read latest version per supported list tag for exactly the requested day."""
    date.fromisoformat(day)
    if not Path(db_path).is_file():
        return [], []
    with read_db(db_path) as conn:
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE name='list_snapshots'").fetchone():
            return [], []
        snapshots = conn.execute('''SELECT s.tag,s.version,s.created_at,s.rows_json FROM list_snapshots s
            WHERE s.list_date=? AND s.version=(SELECT MAX(t.version) FROM list_snapshots t
            WHERE t.tag=s.tag AND t.list_date=s.list_date) ORDER BY s.tag''', (day,)).fetchall()
    rows, sources = [], []
    for tag, version, created, payload in snapshots:
        if not (tag in ('list:daily_top50', 'list:placeable') or tag.startswith(('list:placeable:', 'list:alt50:', 'list:top50_props:', 'list:top100_all:'))):
            continue
        source = dict(tag=tag, version=version, created_at=created)
        sources.append(source)
        for row in json.loads(payload):
            rows.append(dict(row, hc_source=source))
    from datetime import datetime
    from engine import injury_gate
    if day >= datetime.now(injury_gate.PT).date().isoformat():
        rows = injury_gate.load().filter(rows)
    return rows, sources


def adapt(row):
    r = dict(row)
    # Model probability wins over blended/display probability. Never use market as model.
    r['p_model'] = rules.model_probability(r)
    if r.get('ask') is None and r.get('yes_ask') is None and r.get('venue') == 'Kalshi':
        r['ask'] = r.get('venue_price')
    # Paper-only interpretation of explicit frozen lineup evidence. Do not infer
    # from historical starter_rate/core, truthy strings, or live observations.
    evidence = ('pregame_starter', 'in_lineup')
    if (not r.get('live') and any(r.get(k) is True for k in evidence)
            and not any(r.get(k) is False for k in (*evidence, 'starter'))):
        r['hc_lineup_evidence'] = [k for k in evidence if r.get(k) is True]
        r['starter'] = True
        r['in_lineup'] = True
    return rules.normalize(r)


def scan(rows, pool_limit=24):
    """Best admitted ticket at each size, ranked by independent joint hit estimate.

    Search is exhaustive within the highest-model-probability bounded pool. Frozen
    evidence only: missing lineup/price evidence is never filled from live feeds.
    """
    if not isinstance(pool_limit, int) or not 2 <= pool_limit <= 30:
        raise ValueError('pool_limit must be 2–30')
    failures, accepted, seen = Counter(), [], set()
    rows = list(rows)
    for row in rows:
        r = adapt(row)
        reasons = rules.admit(r)[1]
        if not r.get('game'):
            reasons.append('Game identity required for correlation cap')
        if r.get('degenerate') or r.get('model_degenerate'):
            reasons.append('Degenerate model')
        if reasons:
            failures.update(set(reasons))
            continue
        identity = (str(r.get('game')), r.get('player'), r.get('market'), r.get('selection'), r.get('line'))
        if identity in seen:
            failures['Duplicate leg'] += 1
            continue
        seen.add(identity)
        accepted.append(r)
    accepted.sort(key=lambda r: (-r['p'], r['ask']))
    pool = accepted[:pool_limit]
    combos, ticket_failures = [], Counter()
    for size in range(2, min(4, len(pool)) + 1):
        best = None
        for legs in combinations(pool, size):
            reasons = rules.combo_reasons(legs)
            if reasons:
                ticket_failures.update(set(reasons))
                continue
            joint = math.prod(r['p'] for r in legs)
            quote = rules.quote_estimate([r['ask'] for r in legs])
            # Include the shared estimator's fee in displayed dollar returns.
            decimal = quote['est_payout_multiple']
            candidate = dict(legs=list(legs), n_legs=size, joint_p=joint,
                             kalshi_decimal=decimal, kalshi_return_10=10 * decimal,
                             kalshi_profit_10=10 * (decimal - 1),
                             dabble_reference={mode: ({0: 10 * table[size]} if mode == 'all_in'
                                 else {misses: 10 * mult for misses, mult in table[size].items()})
                                 for mode, table in dabble_payouts.tables().items() if size in table})
            if best is None or (joint, decimal) > (best['joint_p'], best['kalshi_decimal']):
                best = candidate
        if best:
            combos.append(best)
    combos.sort(key=lambda c: (-c['joint_p'], -c['kalshi_decimal']))
    return dict(paper=True, tag='paper:hc_scan', considered=len(rows), admitted=len(accepted),
                searched=len(pool), truncated=len(accepted) > len(pool), pool_limit=pool_limit,
                failures=dict(failures), ticket_failures=dict(ticket_failures), combos=combos,
                message='Paper combos available' if combos else 'No compatible 2–4 leg paper combos; rules were not relaxed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', default=str(Path(__file__).parent / 'data/master.db'))
    parser.add_argument('--date', required=True)
    args = parser.parse_args()
    rows, sources = load_frozen(args.db, args.date)
    print(json.dumps(dict(scan(rows), sources=sources, date=args.date), indent=2))


if __name__ == '__main__':
    main()
