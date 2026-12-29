"""Offline, append-only paper shadow history. No network or execution imports.

python -m research.live_snipe.shadow_ledger --replay-dir data/live_snipe
"""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
from itertools import combinations
import json
import math
from pathlib import Path
import sqlite3

from engine import parlay_rules as rules
from research.live_snipe import select_combo, shadow

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LEDGER = ROOT / 'data/live_snipe/shadow/ledger.sqlite3'


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)


def fingerprint(value):
    return hashlib.sha256(encoded(value).encode()).hexdigest()


def rule_version():
    # Admission dependencies can change independently of the rule module.
    return fingerprint({name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                        for name in ('engine/parlay_rules.py', 'engine/blowout.py',
                                     'research/model_v2/live_v2.py',
                                     'research/live_snipe/select_combo.py',
                                     'research/live_snipe/shadow.py',
                                     'research/live_snipe/shadow_ledger.py')})


def append_record(path, record):
    """Transactional dedupe; bounded lock wait so an optional hook cannot block rebuild."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    record_id = fingerprint(record)
    with sqlite3.connect(path, timeout=.2) as conn:
        conn.execute('CREATE TABLE IF NOT EXISTS shadow_runs (id TEXT PRIMARY KEY, recorded_at TEXT NOT NULL, night TEXT NOT NULL, payload TEXT NOT NULL)')
        cur = conn.execute('INSERT OR IGNORE INTO shadow_runs VALUES (?,?,?,?)',
                           (record_id, datetime.now(timezone.utc).isoformat(), record['night'], encoded(record)))
    return dict(id=record_id, created=bool(cur.rowcount))


def annotate(leg, source=None, at=None):
    source_p = next((leg[k] for k in ('model_p', 'p_model', 'hit_prob', 'p') if leg.get(k) is not None), None)
    row = rules.normalize(dict(leg, p_model=source_p, live_p=source_p))
    row['model_p'] = source_p
    row.setdefault('mid', None)
    row['gap'] = row['p'] - row['ask'] if rules._number(row.get('p')) and rules._number(row.get('ask')) else None
    row['confirm_flags'] = {key: row.get(key) for key in ('starter', 'in_lineup', 'core', 'b2b')}
    row['source_timestamps'] = {key: (source or leg).get(key, leg.get('source_timestamps', {}).get(key)) for key in shadow.TIMESTAMP_FIELDS}
    row['evidence_reasons'] = leg.get('evidence_reasons') if source is None and 'evidence_reasons' in leg else (shadow.evidence_reasons(source or leg, at) if rules._number(at) else ['Missing observation time; live evidence not evaluated']) if row.get('live') else []
    return row


def proposals(legs, pool_limit=24):
    pool = sorted(legs, key=lambda r: (-r['p'], r['ask'], str(r.get('ticker', ''))))[:pool_limit]
    tickets = []
    for size in range(2, min(4, len(pool)) + 1):
        best = None
        for group in combinations(pool, size):
            if rules.combo_reasons(group):
                continue
            joint = math.prod(r['p'] for r in group)
            quote = rules.quote_estimate([r['ask'] for r in group])
            item = dict(legs=list(group), n_legs=size, joint_p=joint, quote_estimate=quote,
                        model_p=joint, ask=quote['est_quote'], mid=None, gap=joint-quote['est_quote'],
                        ask_source='estimated combo quote; not executable ask', admitted=True, admission_reasons=[],
                        joint_p_method='independent product; not calibrated joint probability',
                        live_evidence_ready=all(r.get('live') and not r['evidence_reasons'] for r in group))
            if best is None or (joint, quote['est_payout_multiple']) > (best['joint_p'], best['quote_estimate']['est_payout_multiple']):
                best = item
        if best:
            tickets.append(best)
    return dict(tickets=tickets, pool_limit=pool_limit, searched=len(pool), truncated=len(legs) > len(pool))


def build_record(night, source, observed_at, legs, rejected=None):
    admitted = []
    observations = []
    failures = Counter(rejected or {})
    seen = set()
    for leg in legs:
        leg = annotate(leg)
        reasons = rules.admit(leg)[1]
        if not leg.get('game'):
            reasons.append('Game identity required for correlation cap')
        if leg.get('degenerate') or leg.get('model_degenerate'):
            reasons.append('Degenerate model')
        leg['admitted'] = not reasons
        leg['admission_reasons'] = list(reasons)
        observations.append(leg)
        if reasons:
            failures.update(set(reasons))
            continue
        key = leg.get('ticker') or fingerprint(leg)
        if key not in seen:
            admitted.append(leg)
            seen.add(key)
    return dict(schema_version=2, night=night, source=source, observed_at=observed_at,
                rule_version=rule_version(), paper=True, orders_placed=False, order_ready=False,
                observations=observations, admitted_legs=admitted, rejection_counts=dict(failures), proposals=proposals(admitted))


def append_rebuild(report, path=DEFAULT_LEDGER):
    """Re-evaluate admitted legs; preserve frozen evidence rather than claim a live scan."""
    legs = [annotate(r) for r in report['admitted_legs']]
    record = build_record(report['date'], 'confident_picks_rebuild:cached', report['generated_at'], legs)
    return append_record(path, record)


def outcome(row, finals):
    """Only grading uses final boxes; they never supply admission confirmation."""
    box = finals.get(row.get('game'), {})
    result = None
    if str(row.get('stat', '')).startswith('KXNBA'):
        scores = box.get('_score', {})
        if len(scores) != 2:
            return None
        if row['stat'] == 'KXNBATOTAL':
            result = sum(scores.values()) > row['strike']
        else:
            team = ''.join(c for c in row['ticker'].split('-')[-1] if c.isalpha())
            if team in scores:
                result = scores[team] - next(v for k, v in scores.items() if k != team) > (row.get('strike') or 0)
    else:
        players = box.get('_players', {})
        player = players.get(str(row.get('aid'))) or next((p for p in players.values() if p.get('name') == (row.get('player') or row.get('who'))), {})
        if row.get('stat') in player and row.get('strike') is not None:
            result = player[row['stat']] >= row['strike']
    return (not result if row.get('side') == 'no' else result) if result is not None else None


def convert(row):
    source = dict(row)
    if str(source.get('stat', '')).startswith('KXNBA'):
        source['kind'] = 'game_line'
    # Archived est is our unblended estimate. Never run a mid-backed estimator.
    model_key = next((k for k in ('model_p', 'p_model', 'hit_prob', 'est') if source.get(k) is not None), None)
    source['est'] = source.get(model_key) if model_key else None
    leg = select_combo.to_leg(source, est_version='v1')
    leg['model_p_source'] = model_key
    leg['mid'] = source.get('mid')
    if leg['mid'] is None and rules._number(source.get('bid')) and rules._number(source.get('ask')):
        leg['mid'] = (source['bid'] + source['ask']) / 2
    # The existing selector infers lineup from starter. Shadow requires explicit
    # confirmation, retaining unknown independently and rejecting truthy strings.
    leg['starter'] = source.get('starter')
    leg['in_lineup'] = source.get('in_lineup')
    for key in ('core', 'b2b', 'degenerate', 'model_degenerate'):
        if key in source:
            leg[key] = source[key]
    return annotate(leg, source, source.get('scan_ts'))


def journal_leg(original):
    """Normalize older entry schemas only; never borrow confirmations from finals."""
    row = dict(original)
    row['ticker'] = row.get('ticker') or row.get('kalshi_ticker')
    row['player'] = row.get('player') or (row.get('who') if str(row.get('market', '')).startswith('PROP:') else None)
    row['live'] = bool(row.get('in_game') or row.get('placed_in_game') or row.get('kind') == 'game_line')
    row['p_model'] = next((row[k] for k in ('model_p', 'p_model', 'hit_prob', 'live_est', 'est') if row.get(k) is not None), None)
    if row.get('ask') is None and row.get('yes_ask') is not None:
        row['ask'] = row['yes_ask'] / (100 if row['yes_ask'] > 1 else 1)
    bid = row.get('bid', row.get('yes_bid'))
    if bid is not None and row.get('ask') is not None:
        row['mid'] = (bid / (100 if bid > 1 else 1) + row['ask']) / 2
    stat = str(row.get('stat', ''))
    row['kind'] = ('total' if stat == 'KXNBATOTAL' else 'spread' if stat == 'KXNBASPREAD'
                   else 'ml' if stat == 'KXNBAGAME' else 'prop')
    return annotate(row)


def replay(directory, ledger=DEFAULT_LEDGER, actual_dir=None, bet_journal_dir=None):
    directory = Path(directory)
    actual_dir = Path(actual_dir) if actual_dir is not None else ROOT / 'data/real_bets'
    bet_journal_dir = Path(bet_journal_dir) if bet_journal_dir is not None else ROOT / 'research/model_v2'
    nights = []
    for path in sorted(directory.glob('scans_*.jsonl')):
        night = path.stem.removeprefix('scans_')
        final_path = directory / f'finals_{night}.json'
        finals = json.loads(final_path.read_text()) if final_path.exists() else {}
        source_hash = hashlib.sha256(path.read_bytes()).hexdigest()
        batches = defaultdict(list)
        for line in path.read_text().splitlines():
            if line.strip():
                row = json.loads(line)
                batches[row.get('scan_ts')].append(row)
        ids, admitted_tickers, ticket_sets = [], set(), set()
        counters = Counter()
        grade_counts = Counter()
        failures = Counter()
        for ts, rows in sorted(batches.items(), key=lambda x: str(x[0])):
            legs, errors = [], Counter()
            sources = {r['ticker']: r for r in rows}
            for row in sources.values():
                try:
                    legs.append(convert(row))
                except (KeyError, TypeError, ValueError, OverflowError) as exc:
                    errors[f'Cannot rebuild candidate: {type(exc).__name__}'] += 1
            record = build_record(night, dict(path=str(path), sha256=source_hash), ts, legs, errors)
            for leg in record['admitted_legs']:
                hit = outcome(sources[leg['ticker']], finals)
                leg['outcome'] = hit
                grade_counts['graded_observations'] += hit is not None
                grade_counts['hit_observations'] += hit is True
                admitted_tickers.add(leg['ticker'])
            for ticket in record['proposals']['tickets']:
                hits = [l['outcome'] for l in ticket['legs']]
                ticket['outcome'] = all(hits) if None not in hits else None
                ticket_sets.add(tuple(sorted(l['ticker'] for l in ticket['legs'])))
            ids.append(append_record(ledger, record)['id'])
            counters['observations'] += len(rows)
            counters['admitted_observations'] += len(record['admitted_legs'])
            counters['proposed_tickets'] += len(record['proposals']['tickets'])
            counters['live_evidence_ready_tickets'] += sum(t['live_evidence_ready'] for t in record['proposals']['tickets'])
            failures.update(record['rejection_counts'])
        actual = []
        placement_path = bet_journal_dir / f'bets_{night}.json'
        placement = json.loads(placement_path.read_text()).get('kalshi', []) if placement_path.exists() else []
        placement = {b['name']: b for b in placement if b.get('placed_at')}
        for journal in sorted(actual_dir.glob(f'*_{night}_legs.json')):
            bet = json.loads(journal.read_text())
            tag = journal.name.removeprefix('kalshi_').split('_')[0]
            stamp = placement.get(tag, {}).get('placed_at')
            rows = bet if isinstance(bet, list) else bet.get('legs', [])
            if isinstance(bet, dict):
                stamp = next((bet.get(k) for k in ('executed_ts', 'placed_pt', 'placed_at', 'fill_ts_utc', 'fill_pt') if bet.get(k)), stamp)
            if not stamp:
                continue
            details = []
            graded = {r.get('ticker'): r for r in placement.get(tag, {}).get('legs', [])}
            entry_legs = []
            for row in rows:
                leg = journal_leg(row)
                entry_legs.append(leg)
                try:
                    reasons = rules.admit(leg)[1]
                except (KeyError, TypeError, ValueError, OverflowError) as exc:
                    reasons = [f'Cannot rebuild candidate: {type(exc).__name__}']
                details.append(dict(ticker=leg.get('ticker'), side=row.get('side', 'yes'), current_rule_reasons=reasons,
                                    admitted_in_any_scan=leg.get('ticker') in admitted_tickers,
                                    recorded_result=graded.get(leg.get('ticker'), {}).get('result'),
                                    model_p=leg.get('model_p'), p=leg.get('p'), ask=leg.get('ask'), mid=leg.get('mid'), gap=leg.get('gap'), admitted=not reasons, confirm_flags=leg['confirm_flags']))
            actual.append(dict(source=str(journal), tag=tag, placed_at=stamp, placement_source=str(placement_path) if tag in placement else str(journal),
                               legs=details, current_ticket_reasons=rules.combo_reasons(entry_legs),
                               comparison_model='Stored entry model probability; missing fields retained; not a fresh estimator rerun',
                               exact_yes_ticket_proposed=bool(details) and all(d['side'] == 'yes' for d in details) and tuple(sorted(d['ticker'] for d in details)) in ticket_sets))
        nights.append(dict(night=night, scan_batches=len(batches), ledger_ids=ids, counts=dict(counters),
                           grades=dict(grade_counts), unique_admitted=len(admitted_tickers), rejection_counts=dict(failures),
                           actual_bets=actual, actual_sources='Local real_bets legs with execution timestamps or placement evidence in model_v2/bets journal; absence is not proof of no other trades',
                           comparison='Any-scan overlap is not admission at execution time; missing journal evidence fails closed'))
    return dict(schema_version=2, paper=True, orders_placed=False, rule_version=rule_version(), nights=nights)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--replay-dir', type=Path, default=ROOT / 'data/live_snipe')
    parser.add_argument('--ledger', type=Path, default=DEFAULT_LEDGER)
    parser.add_argument('--actual-dir', type=Path, default=ROOT / 'data/real_bets')
    parser.add_argument('--bet-journal-dir', type=Path, default=ROOT / 'research/model_v2')
    parser.add_argument('--report', type=Path, default=ROOT / 'research/live_snipe/shadow/replay.json')
    args = parser.parse_args(argv)
    report = replay(args.replay_dir, args.ledger, args.actual_dir, args.bet_journal_dir)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, allow_nan=False) + '\n')
    print(json.dumps({n['night']: dict(n['counts'], scan_batches=n['scan_batches'], actual_bets=len(n['actual_bets'])) for n in report['nights']}))


if __name__ == '__main__':
    main()
