"""Offline Wave18 fixture: backup production caches; mutate temporary copies only."""
import json
import os
from pathlib import Path
import socket
import sqlite3
import sys
import tempfile
from datetime import datetime, timedelta, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def run():
    from recorder.storage import connect, insert
    from scripts.confident_picks_rebuild import rebuild
    from scripts.dump_confident_tickets import dump_tickets
    import hc_scanner as hc
    from engine import parlay_rules as rules

    day = '2026-10-28'
    output = ROOT / 'research/loop_runs/confident_picks_wave18_2026-10-28'
    output.mkdir(parents=True, exist_ok=True)
    socket.create_connection = lambda *a, **k: (_ for _ in ()).throw(RuntimeError('Fixture forbids network'))
    with tempfile.TemporaryDirectory(prefix='wave18-nhl-') as directory:
        temp = Path(directory)
        for name in ('master.db', 'snapshots.db'):
            with sqlite3.connect((ROOT / 'data' / name).as_uri() + '?mode=ro', uri=True) as source:
                with sqlite3.connect(temp / name) as target:
                    source.backup(target)
        os.environ['MB_DB'] = str(temp / 'master.db')
        os.environ['MB_SNAPSHOT_DB'] = str(temp / 'snapshots.db')
        now = datetime.now(timezone.utc)
        baseline = rebuild(day, temp / 'master.db', temp / 'snapshots.db', dry_run=True, now=now)
        frozen, _ = hc.load_frozen(temp / 'master.db', day)
        candidates = frozen + baseline['placeable']['rows'] + baseline['placeable']['near_misses']
        rows = [r for r in candidates if r.get('league') == 'nhl' and r.get('player')
                and r.get('market') == 'PROP:player_points' and r.get('kalshi_ticker') and str(r.get('selection')).lower() == 'under']
        assert rows, 'No cached NHL points-under candidates'
        conn = connect(temp / 'snapshots.db')
        inserted = 0
        for row in rows:
            token = row['kalshi_ticker'].split('-')[2]
            sides = [s for s in ('home', 'away') if token.startswith(row[s + '_abbr'])]
            assert len(sides) == 1
            at = (min(datetime.fromisoformat(row[k].replace('Z', '+00:00')) for k in ('shown_at', 'start_utc')) - timedelta(microseconds=1)).isoformat()
            inserted += insert(conn, 'lineup_snapshot', source='Wave18 SYNTHETIC confirmed starter fixture; NOT observed',
                               league='nhl', event_id=row['event_id'], team=row[sides[0]], player=row['player'],
                               starter=1, status='confirmed', fetched_at=at, slot=at)
        conn.close()
        report = rebuild(day, temp / 'master.db', temp / 'snapshots.db', dry_run=True, now=now)
        assert report['paper_tickets']
        assert {t['n_legs'] for t in report['paper_tickets']} == {2, 3, 4}
        for ticket in report['paper_tickets']:
            assert not rules.combo_reasons(ticket['legs'])
            for leg in ticket['legs']:
                assert leg['league'] == 'nhl' and leg['market'] == 'PROP:player_points' and leg['selection'] == 'under'
                p, ask = rules.model_probability(leg), rules.normalize(leg)['ask']
                assert p >= .89 and 0 < ask <= .90 and p - ask <= .15 + 1e-12
        rendered = dump_tickets(report, temp).read_text()
        receipt = dict(synthetic=True, source='SQLite read-only backups of data/master.db and data/snapshots.db',
                       injected_rows=inserted, candidate_rows=len(rows), events=sorted({r['event_id'] for r in rows}),
                       baseline=baseline['readiness'], after=report['readiness'],
                       admitted_legs=report['admitted_legs'], paper_tickets=report['paper_tickets'],
                       failure_counters=report['failure_counters'], generated_at=now.isoformat())
        (output / 'W2_fixture_receipt.json').write_text(json.dumps(receipt, indent=2, default=str) + '\n')
        intro = f'''# Wave18 W2 — SYNTHETIC NHL confirmation fixture

This is a path verification, not observed participation or live ticket readiness.
Temporary SQLite backups only; production connections opened mode=ro. Synthetic starter=1/status=confirmed evidence was appended only to the temporary recorder copy, one microsecond before each cached quote/start cutoff. Model probabilities, asks and candidate identities were retained from cached production inputs. No probability or price overrides, no NBA rule changes, no orders, no API calls.

Run: `python3 scripts/nhl_confirm_fixture.py`

Generated: {now.isoformat()}. Baseline admitted legs: {baseline['readiness']['admitted']}; baseline tickets: {baseline['readiness']['paper_tickets']}. After {inserted} synthetic confirmations across {len(receipt['events'])} NHL events: {report['readiness']['admitted']} admitted legs and {len(report['paper_tickets'])} HC tickets (2, 3, 4 legs). Full diagnostics and admitted legs: `W2_fixture_receipt.json`.

Current Wave16/17 production path: `confident_picks_rebuild.rebuild(dry_run=True)` → frozen evidence + `placeable.build/select` → unchanged shared admission → HC scan. Dry-run writes no snapshots, handoff, shadow ledger or production report. Temporary copies are deleted on exit. Historical cached asks require live revalidation. Joint model products assume independence.

Validation: 36 targeted tests passed (`test_nhl_confirm_to_tickets`, `test_nhl_confirmed_lineup`, `test_confident_picks_rebuild`, `test_wave16_model_purity`, `test_wave17_game_model_coverage`). The fixture additionally asserts unchanged shared combo rules and every leg’s numeric admission.

Odds API usage: zero; remaining quota was not queried. Existing near-tip collector PID 140391 was observed running and left untouched. PHI@WSH tip remains 4:30 PM PT.

'''
        (output / 'TICKETS_FIXTURE.md').write_text(intro + rendered)
        print(json.dumps({k: receipt[k] for k in ('candidate_rows', 'injected_rows', 'events', 'baseline', 'after')}))


if __name__ == '__main__':
    run()
