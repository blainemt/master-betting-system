"""Outcome-blind, price-aware selection on archived target-venue packets.

This is a retrospective diagnostic of a selected, incomplete quote archive.
It does not promote the props challenger, reconstruct missing offers, backfill
prices, infer fills, or emit executable tickets. Source probabilities are the
props stream's earlier-date OOF forecasts and the historical logged incumbent.
"""
import argparse
from collections import Counter, defaultdict
from functools import lru_cache
import gzip
import json
import math
from pathlib import Path
import sqlite3
import sys

import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from research.megaparlay.common import ROOT, PT, digest, key, now, read, stamp, write
from research.megaparlay.selected_tail import metrics, qualifies

EVIDENCE = ROOT/'research/overnight_nov3/props_round_1/evidence'
POLICIES = ('incumbent_max_p', 'challenger_max_p', 'incumbent_max_log_edge',
            'challenger_max_log_edge', 'challenger_guarded_log_edge',
            'challenger_stable_low_rung')


def identity(r):
    return tuple(r[k] for k in ('sport', 'gid', 'pid', 'stat', 'side', 'line', 'venue'))


def rank(r, policy):
    """Only predecision fields enter admission or ranking; smaller wins."""
    p = r['p_logged'] if policy.startswith('incumbent_') else r['p']
    if p is None or not math.isfinite(p) or not .85 <= p < 1:
        return None
    if policy == 'challenger_stable_low_rung' and not qualifies(r):
        return None
    if 'log_edge' in policy:
        if not isinstance(r.get('price'), (int, float)) or not 0 < r['price'] < 1:
            return None
        if p-r['price'] <= .03:
            return None
        if 'guarded' in policy and p-r['price'] > .15:
            return None
        objective = -math.log(p/r['price'])
    else:
        objective = -p
    return (objective, -p, r['pid'], r['stat'], r['side'], r['line'])


def choose(rows, policy):
    candidates = [(rank(r, policy), r) for r in rows]
    candidates = [(k, r) for k, r in candidates if k is not None]
    if not candidates:
        return None
    return min(candidates, key=lambda v: v[0])[1]


def first_packets(rows):
    """Earliest packet per physical game, frozen before probability filtering.

    No policy may scan later packets after seeing that an earlier packet is
    unattractive. A list snapshot is a packet, not a union of daily snapshots.
    Native source timestamps within a packet must all agree on the decision
    clock; lists spanning different frozen_at clocks are separate packets.
    """
    packets = defaultdict(list)
    for r in rows:
        packets[(r['sport'], r['gid'], r['packet'], r['issued'])].append(r)
    first = {}
    for k, rr in packets.items():
        game = k[:2]
        if game not in first or (stamp(k[3]), k[2]) < (stamp(first[game][3]), first[game][2]):
            first[game] = k
    return [packets[k] for _, k in sorted(first.items())]


def paired_interval(rows, candidate='p', benchmark='p_logged'):
    """Date-block paired log loss, candidate minus incumbent on same legs."""
    if not rows:
        return dict(change=None, date_block95=[None, None], dates=0)
    groups = defaultdict(lambda: [0., 0])
    total = 0.
    for r in rows:
        def loss(field):
            p = min(1-1e-8, max(1e-8, r[field]))
            return -r['y']*math.log(p)-(1-r['y'])*math.log1p(-p)
        delta = loss(candidate)-loss(benchmark)
        groups[r['date']][0] += delta
        groups[r['date']][1] += 1
        total += delta
    a = np.array(list(groups.values()))
    ci = [None, None]
    if len(a) >= 2:
        rng = np.random.default_rng(20261105)
        ix = rng.integers(0, len(a), size=(4000, len(a)))
        ci = np.quantile(a[ix, 0].sum(1)/a[ix, 1].sum(1), [.025, .975]).tolist()
    return dict(change=total/len(rows), date_block95=ci, dates=len(a))


def load_quotes(db, captures, counts):
    db.row_factory = sqlite3.Row

    @lru_cache(maxsize=8)
    def snapshot(sid):
        row = db.execute('SELECT created_at, rows_json FROM list_snapshots WHERE id=?', (sid,)).fetchone()
        return (row['created_at'], json.loads(row['rows_json'])) if row else (None, [])

    accepted = []
    for r in captures:
        if r['venue'] not in ('Kalshi', 'Dabble'):
            continue
        source, sid = r['source'], r['source_id']
        if source == 'list_snapshot':
            _, snap_id, index = sid.split(':')
            created, rows = snapshot(int(snap_id))
            raw = rows[int(index)]
            issued = raw.get('frozen_at') or created
            packet = 'list:'+snap_id
        elif source == 'pick_log':
            row = db.execute('SELECT * FROM pick_log WHERE id=?', (int(sid),)).fetchone()
            if row is None:
                counts['missing_source'] += 1
                continue
            raw = dict(row)
            issued = raw['shown_at']
            packet = 'pick_log:'+str(issued)
            if str(raw.get('ranking_source', '')).startswith('data/real_bets/') or raw.get('ranking_source') in (
                    'kalshi_api_fill', 'c1_place', 'c3_place'):
                counts['backfilled_execution_record'] += 1
                continue
        else:
            counts['unsupported_source'] += 1
            continue
        # Check the exact source record, without consulting final y or actual.
        if (raw.get('venue') != r['venue'] or raw.get('selection') != r['side']
                or raw.get('line') != r['line'] or raw.get('league') != r['sport']):
            counts['source_identity_mismatch'] += 1
            continue
        saved_p = raw.get('model_prob') if raw.get('model_prob') is not None else raw.get('hit_prob')
        if not isinstance(saved_p, (int, float)) or abs(saved_p-r['p_logged']) > 1e-8:
            counts['changed_or_missing_incumbent_probability'] += 1
            continue
        metadata = raw.get('entry_snapshot_json') or '{}'
        metadata = json.loads(metadata) if isinstance(metadata, str) else metadata
        if raw.get('prob_source') not in (None, 'model') or metadata.get('prob_source') not in (None, 'model'):
            counts['not_model_probability'] += 1
            continue
        start = stamp(r['start_utc'])
        at = stamp(issued)
        if not start or not at or at >= start or at != stamp(r['shown_at']):
            counts['invalid_or_changed_clock'] += 1
            continue
        price = raw.get('venue_price') if r['venue'] == 'Kalshi' else None
        if r['venue'] == 'Kalshi' and (not isinstance(price, (int, float)) or not 0 < price < 1):
            counts['no_exact_binary_price'] += 1
            continue
        counts['quoted_rows'] += 1
        accepted.append(dict(r, price=price, issued=issued, packet=packet,
            date=start.astimezone(PT).date().isoformat(),
            price_basis=('archived selected-side venue_price; depth and fill not established'
                         if r['venue'] == 'Kalshi' else 'No single-leg Dabble price or implied entry payout assigned')))
    return accepted


def run(out, evidence=EVIDENCE, database=ROOT/'data/master.db'):
    out, evidence = Path(out), Path(evidence)
    captures_path = evidence/'input_captures.jsonl.gz'
    scores_path = evidence/'scored.jsonl.gz'
    write(out/'protocol.json', dict(marker='megaparlay_round_2', frozen_at=now(),
        policies=list(POLICIES), venues=['Kalshi', 'Dabble'], p_floor=.85, minimum_log_edge_policy_gap=.03,
        guarded_max_disagreement=.15, packet_selection='earliest quoted packet per physical game before any policy filter',
        trial_unit='one chosen leg per physical game per policy, sport and side scope',
        windows='chronological OOF probabilities on captured contracts through Nov3; no new model fitting',
        benchmark='logged incumbent probability, same exact quoted contract; historical serving versions are mixed',
        participation='All source forecasts are conditional on appearing; DNP and ungraded/void outcomes are outside this diagnostic',
        uncertainty='Wilson and whole-date bootstrap; no independent repeated-rung trials',
        promotion='No promotion: short, already-inspected, selectively logged archive without prospective CLV or fills',
        limitation='Earliest capture retained per contract by upstream source; these packets are incomplete even relative to their original lists. Not a full-slate replay.',
        sources={str(p.relative_to(ROOT)): digest(p) for p in (captures_path, scores_path)},
        code_sha256=digest(__file__)))
    with gzip.open(captures_path, 'rt') as f:
        captures = [json.loads(line) for line in f]
    counts = Counter()
    db = sqlite3.connect(Path(database).resolve().as_uri()+'?mode=ro', uri=True)
    quotes = load_quotes(db, captures, counts)
    db.close()
    by_contract = {identity(r): r for r in quotes}
    joined = []
    with gzip.open(scores_path, 'rt') as f:
        for line in f:
            r = json.loads(line)
            counts['streamed_scores'] += 1
            q = by_contract.get(identity(r))
            if q is None or r['kind'] != 'captured':
                continue
            if r['y'] != q['y'] or abs(r['p_logged']-q['p_logged']) > 1e-8:
                raise ValueError('Inconsistent upstream contract evidence')
            joined.append(dict(r, **{k: q[k] for k in ('price', 'issued', 'packet', 'date', 'price_basis', 'source_id')}))
    counts['joined_scores'] = len(joined)
    results, selected = [], []
    scopes = [(venue, sport, side) for venue in ('Kalshi', 'Dabble')
              for sport in ('nba', 'nhl') for side in ('both', 'over', 'under')]
    for venue, sport, side in scopes:
        universe = [r for r in joined if r['venue'] == venue and r['sport'] == sport
                    and (side == 'both' or r['side'] == side)]
        packets = first_packets(universe)
        for policy in POLICIES:
            if venue == 'Dabble' and 'log_edge' in policy:
                continue
            rr = [r for rows in packets if (r := choose(rows, policy)) is not None]
            field = 'p_logged' if policy.startswith('incumbent_') else 'p'
            stats = metrics(rr, field)
            by_day = []
            for day in sorted({r['date'] for r in rr}):
                slate = [r for r in rr if r['date'] == day]
                by_day.append(dict(date=day, games=len(slate), wins=sum(r['y'] for r in slate),
                    all_selected_won=all(r['y'] for r in slate),
                    posted_multiple=1/math.prod(r['price'] for r in slate) if venue == 'Kalshi' else None,
                    executable70_scenario=.70/math.prod(r['price'] for r in slate) if venue == 'Kalshi' else None,
                    hit_probability_independence_scenario=math.prod(r[field] for r in slate)))
            results.append(dict(venue=venue, sport=sport, side_scope=side, policy=policy, available_games=len(packets),
                selected=stats, abstained_games=len(packets)-len(rr),
                paired_challenger_minus_logged=paired_interval(rr),
                mean_ask=float(np.mean([r['price'] for r in rr])) if rr and venue == 'Kalshi' else None,
                mean_stated_edge=float(np.mean([r[field]-r['price'] for r in rr])) if rr and venue == 'Kalshi' else None,
                daily_selected_leg_diagnostic=by_day, certified=False, promoted=False))
            selected.extend(dict(r, policy=policy, side_scope=side) for r in rr)
    write(out/'joined_quotes.json.gz', joined)
    write(out/'selected.json.gz', selected)
    write(out/'results.json', dict(created_at=now(), counts=dict(counts), cells=results,
        certified=0, promoted=False, real_orders=0, rfqs=0,
        interpretation='Sides/policies overlap; never add their N. Posted inverse-price products are price scenarios, not maker quotes or realized ROI. Under selections cannot use the legacy YES-only executor.'))
    print(dict(counts=counts, cells=len(results), promoted=False), flush=True)


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    run(ap.parse_args().out)
