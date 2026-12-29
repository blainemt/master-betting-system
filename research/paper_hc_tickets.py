"""Reproduce W6 with synthetic confirmations in disposable DBs; print paper JSON.

Run from the repository: python3 research/paper_hc_tickets.py
No database arguments are accepted. The frozen fixture is never live refreshed.
"""
import argparse
from contextlib import contextmanager
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DAY = '2026-10-28'
CAPTURED_AT = '2026-10-28T19:12:51.413283+00:00'
FIXTURE = ROOT / 'tests/fixtures/nhl_numeric_28_w6.json'


@contextmanager
def recorder_fallback(path):
    previous = os.environ.get('MB_SNAPSHOT_DB')
    os.environ['MB_SNAPSHOT_DB'] = str(path)
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop('MB_SNAPSHOT_DB', None)
        else:
            os.environ['MB_SNAPSHOT_DB'] = previous


def build_samples():
    import daily_top50 as daily
    import hc_scanner as hc
    from engine import parlay_rules as rules
    from recorder.storage import connect, insert
    from scripts.confident_picks_rebuild import rebuild

    candidates = json.loads(FIXTURE.read_text())
    with TemporaryDirectory(prefix='paper-hc-w4-') as folder:
        master, recorder = (Path(folder) / name for name in ('master.db', 'recorder.db'))
        with sqlite3.connect(master) as conn:
            daily.ensure(conn)
            conn.execute('CREATE TABLE events(event_id,league,start_utc,home,away,home_abbr,away_abbr)')
            conn.execute('CREATE TABLE pick_log(event_id,ranking_source,shown_at,start_utc)')
            conn.execute('INSERT INTO list_snapshots(tag,list_date,version,created_at,content_sha,n,rows_json,params_json) VALUES(?,?,?,?,?,?,?,?)',
                         ('list:daily_top50', DAY, 1, 'fixture', 'fixture', len(candidates), json.dumps(candidates), '{}'))
        confirmations = []
        conn = connect(recorder)
        try:
            for row in candidates:
                token = row['kalshi_ticker'].split('-')[2]
                sides = [side for side in ('home', 'away') if token.startswith(row[side + '_abbr'])]
                if len(sides) != 1:
                    raise ValueError('Ambiguous fixture team')
                at = (min(datetime.fromisoformat(row[k]) for k in ('shown_at', 'start_utc')) - timedelta(seconds=1)).isoformat()
                evidence = dict(source='W4 SYNTHETIC confirmed participation fixture', league='nhl',
                                event_id=row['event_id'], team=row[sides[0]], player=row['player'],
                                starter=1, status='confirmed', fetched_at=at, slot=at)
                insert(conn, 'lineup_snapshot', **evidence)
                confirmations.append(evidence)
        finally:
            conn.close()
        before = master.read_bytes(), recorder.read_bytes()
        with recorder_fallback(recorder):
            baseline = hc.scan(candidates, pool_limit=30)
            report = rebuild(DAY, master, recorder, dry_run=True, pool_limit=30,
                             now=datetime.fromisoformat(CAPTURED_AT))
        if before != (master.read_bytes(), recorder.read_bytes()):
            raise RuntimeError('Dry-run mutated a fixture database')

    tickets = []
    keys = ('player', 'event_id', 'game', 'market', 'selection', 'line', 'kalshi_ticker',
            'contract_side', 'shown_at', 'start_utc', 'p', 'ask')
    for ticket in report['paper_tickets']:
        tickets.append(dict(n_legs=ticket['n_legs'], legs=[{k: leg[k] for k in keys} for leg in ticket['legs']],
                            joint_p=ticket['joint_p'], stake_usd=10,
                            quote_estimate=rules.quote_estimate([r['ask'] for r in ticket['legs']]),
                            est_return_10=ticket['kalshi_return_10'], est_profit_10=ticket['kalshi_profit_10']))
    return dict(paper=True, synthetic_confirmations=True, orders_placed=False, date=DAY,
                fixture_source='tests/fixtures/nhl_numeric_28_w6.json', captured_at=CAPTURED_AT,
                notice='Counterfactual backdated confirmations; cached identities and asks, not verified rosters or executable quotes. Joint p assumes independence. Estimated returns include the shared estimator fee and stake; profits subtract stake.',
                baseline=dict(admitted=baseline['admitted'], failures=baseline['failures']),
                admitted=report['hc']['admitted'], searched=report['hc']['searched'],
                truncated=report['hc']['truncated'], confirmations=confirmations,
                ticket_failures=report['hc']['ticket_failures'], tickets=tickets)


def main():
    argparse.ArgumentParser(description=__doc__).parse_args()
    print(json.dumps(build_samples(), indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
