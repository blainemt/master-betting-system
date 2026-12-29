"""Frozen 2026-10-28 cached NHL candidates; confirmations are fixtures only.

Run: python3 -m pytest -q -s tests/test_nhl_confirm_to_tickets.py
No production database is opened; only tmp_path databases receive writes.
"""
import json
import math
import socket
import sqlite3
from pathlib import Path
from collections import Counter
from datetime import datetime, timedelta
from itertools import combinations

import pytest
import hc_scanner as hc
from engine import parlay_rules as rules
from recorder.storage import connect, insert
from scripts import confident_picks_rebuild as pipeline

DAY = "2026-10-28"
# Copy from research/cal89/confident_board_2026-10-28.json generated
# 2026-10-28T19:12:51.413283+00:00; retain original model, ask and identity.
CANDIDATES = json.loads((Path(__file__).parent / "fixtures/nhl_numeric_28_w6.json").read_text())


def test_confirmed_cached_nhl_forms_paper_tickets(tmp_path, monkeypatch):
    import daily_top50 as daily

    monkeypatch.setattr(socket, "create_connection", lambda *a, **kw: (_ for _ in ()).throw(AssertionError("network forbidden")))
    # Catch accidental evidence fallback to production, including core_status().
    monkeypatch.setenv("MB_SNAPSHOT_DB", str(tmp_path / "recorder.db"))
    original = json.dumps(CANDIDATES, sort_keys=True)
    assert len(CANDIDATES) == 28
    baseline = hc.scan(CANDIDATES, pool_limit=30)
    assert baseline["admitted"] == 0 and not baseline["combos"]
    assert baseline["failures"] == {"Prop requires a starter in the confirmed lineup": 28}

    master, recorder = tmp_path / "master.db", tmp_path / "recorder.db"
    with sqlite3.connect(master) as conn:
        daily.ensure(conn)
        conn.execute("CREATE TABLE events(event_id,league,start_utc,home,away,home_abbr,away_abbr)")
        conn.execute("CREATE TABLE pick_log(event_id,ranking_source,shown_at,start_utc)")
        conn.execute("INSERT INTO list_snapshots(tag,list_date,version,created_at,content_sha,n,rows_json,params_json) VALUES(?,?,?,?,?,?,?,?)",
                     ("list:daily_top50", DAY, 1, "fixture", "fixture", 28, json.dumps(CANDIDATES), "{}"))
    conn = connect(recorder)
    try:
        for row in CANDIDATES:
            # The captured contract ticker explicitly identifies the player's team.
            token = row["kalshi_ticker"].split("-")[2]
            sides = [s for s in ("home", "away") if token.startswith(row[s + "_abbr"])]
            assert len(sides) == 1
            cutoff = min(datetime.fromisoformat(row[k]) for k in ("shown_at", "start_utc"))
            at = (cutoff - timedelta(seconds=1)).isoformat()
            insert(conn, "lineup_snapshot", source="W6 SYNTHETIC confirmed participation fixture",
                   league="nhl", event_id=row["event_id"], team=row[sides[0]], player=row["player"],
                   starter=1, status="confirmed", fetched_at=at, slot=at)
        assert conn.execute("SELECT count(*) FROM lineup_snapshot").fetchone()[0] == 28
    finally:
        conn.close()

    before = master.read_bytes(), recorder.read_bytes()
    report = pipeline.rebuild(DAY, master, recorder, dry_run=True, pool_limit=30,
                              now=datetime.fromisoformat("2026-10-28T19:07:51.413283+00:00"))
    assert (master.read_bytes(), recorder.read_bytes()) == before
    assert json.dumps(CANDIDATES, sort_keys=True) == original
    legs = report["admitted_legs"]
    assert len(legs) == report["hc"]["admitted"] == 28
    assert all(rules.admit(r) == (True, []) for r in legs)
    assert not report["hc"]["truncated"]
    assert {t["n_legs"] for t in report["paper_tickets"]} == {2, 3, 4}
    from scripts.dump_confident_tickets import dump_tickets
    target = dump_tickets(report, tmp_path / 'wave17', now=datetime.fromisoformat(report['generated_at']))
    text = target.read_text()
    assert 'Status: READY' in text
    for ticket in report['paper_tickets']:
        assert f'{math.prod(r["p"] for r in ticket["legs"]):.8f}' in text
        for leg in ticket['legs']:
            assert leg['player'] in text
            assert f'{leg["ask"] * 100:.2f}¢' in text
            assert f'{(leg["p"] - leg["ask"]) * 100:.4f}pp' in text
    dump_tickets(dict(report, paper_tickets=[]), target.parent)
    assert 'Status: EMPTY' in target.read_text()
    assert '## Ticket' not in target.read_text()
    diagnostics = {}
    for size in (2, 3, 4):
        failures, valid = Counter(), 0
        for combo in combinations(legs, size):
            reasons = rules.combo_reasons(combo)
            failures.update(set(reasons))
            valid += not reasons
        diagnostics[size] = dict(valid=valid, blockers=dict(failures))
    assert diagnostics == {
        2: dict(valid=364, blockers={"EV below zero floor": 14}),
        3: dict(valid=3012, blockers={"At most two legs per game": 264}),
        4: dict(valid=15453, blockers={"At most two legs per game": 5022}),
    }
    # The normal 24-leg bounded search also returns every supported ticket size.
    assert {t["n_legs"] for t in hc.scan(legs)["combos"]} == {2, 3, 4}
    for ticket in report["paper_tickets"]:
        assert rules.combo_reasons(ticket["legs"]) == []
        assert ticket["joint_p"] >= rules.MIN_JOINT_P
        assert math.prod(r["p"] for r in ticket["legs"]) / (math.prod(r["ask"] for r in ticket["legs"]) * rules.FITTED_MARKUP) - 1 >= rules.MIN_EV
    print(json.dumps(dict(admitted=len(legs), fixture_rows=28, diagnostics=diagnostics,
                         tickets=[dict(size=t["n_legs"], joint_p=t["joint_p"],
                                       decimal=t["kalshi_decimal"],
                                       legs=[dict(player=r["player"], event_id=r["event_id"], line=r["line"], p=r["p"], ask=r["ask"]) for r in t["legs"]])
                                  for t in report["paper_tickets"]]), sort_keys=True))


@pytest.mark.parametrize('market_mid', [.12, .98])
def test_projected_confirm_handoff_writes_all_ticket_sizes(tmp_path, monkeypatch, market_mid):
    """Exercise the real handoff/rebuild/dump against temporary SQLite files."""
    import daily_top50 as daily
    from scripts import nhl_neartip_capture as capture
    from engine import placeable

    monkeypatch.setenv('MB_DB', str(tmp_path / 'master.db'))
    monkeypatch.setenv('MB_SNAPSHOT_DB', str(tmp_path / 'recorder.db'))
    monkeypatch.delenv('MB_LIVE_SHADOW_LEDGER', raising=False)
    monkeypatch.setattr(socket, 'create_connection', lambda *a, **kw: pytest.fail('network forbidden'))
    master, recorder = tmp_path / 'master.db', tmp_path / 'recorder.db'
    # Explicit stale aliases reproduce a previously frozen non-starter row.
    rows = [dict(r, starter=False, pregame_starter=False, in_lineup=False, p=.99, mid=market_mid)
            for r in CANDIDATES]
    original_models = {r['kalshi_ticker']: r['p_model'] for r in CANDIDATES}
    with sqlite3.connect(master) as conn:
        daily.ensure(conn)
        conn.execute('INSERT INTO list_snapshots(tag,list_date,version,created_at,content_sha,n,rows_json,params_json) VALUES(?,?,?,?,?,?,?,?)',
                     ('list:daily_top50', DAY, 1, 'fixture', 'original', len(rows), json.dumps(rows), '{}'))
    # Cached scoring is independent; exercise frozen admission without model files.
    monkeypatch.setattr(placeable, 'build', lambda *a, **kw: dict(placeable.select([]), model_excluded={}))
    output = tmp_path / 'wave22'
    monkeypatch.setattr(capture, 'WAVE', output)
    now = datetime.fromisoformat('2026-10-28T19:07:51.413283+00:00')
    monkeypatch.setattr(capture, 'rebuild', lambda day: pipeline.rebuild(
        day, master, recorder, output_dir=output, write_placeable=True, now=now))
    conn = connect(recorder)
    try:
        for r in rows:
            team = next(r[s] for s in ('home', 'away')
                        if r['kalshi_ticker'].split('-')[2].startswith(r[s + '_abbr']))
            at = (min(datetime.fromisoformat(r[k]) for k in ('shown_at', 'start_utc')) - timedelta(seconds=1)).isoformat()
            insert(conn, 'lineup_snapshot', source='fixture', league='nhl', event_id=r['event_id'],
                   team=team, player=r['player'], starter=1, status='projected', fetched_at=at, slot=at)
        ids = list({r['event_id'] for r in rows})
        def poll():
            conf = sum(r[3] for r in capture.counts(conn, ids) if r[1] == 'confirmed' and r[2] == 1)
            return capture.handoff(DAY, capture.evidence_key(conn, ids), conf, now=now)
        assert poll()['status'] == 'WAITING'
        assert not output.exists()
        # Section-A candidates stay blocked until explicit confirmation arrives.
        before = master.read_bytes(), recorder.read_bytes()
        blocked = pipeline.rebuild(DAY, master, recorder, dry_run=True, now=now)
        assert blocked['admitted_legs'] == [] and blocked['paper_tickets'] == []
        assert blocked['readiness']['status'] == 'EMPTY'
        assert (master.read_bytes(), recorder.read_bytes()) == before
        projected = conn.execute('SELECT event_id,team,player,fetched_at FROM lineup_snapshot').fetchall()
        for eid, team, player, at in projected:
            # Recorder evidence is append-only; confirmation supersedes projection.
            at = (now - timedelta(seconds=1)).isoformat()
            assert datetime.fromisoformat(at) > datetime.fromisoformat(rows[0]['shown_at'])
            insert(conn, 'lineup_snapshot', source='fixture', league='nhl', event_id=eid,
                   team=team, player=player, starter=1, status='confirmed', fetched_at=at, slot=at)
        receipt = poll()
        assert receipt['admitted'] == 28 and receipt['admitted'] > 0
        assert receipt['paper_tickets'] == 3
        assert receipt['orders_placed'] is False
        assert poll()['snapshot']['created'] is False
    finally:
        conn.close()
    report = json.loads((output / f'confident_board_{DAY}.json').read_text())
    assert {t['n_legs'] for t in report['paper_tickets']} == {2, 3, 4}
    assert all(r['shown_at'] == next(original['shown_at'] for original in rows if original['kalshi_ticker'] == r['kalshi_ticker']) for r in report['admitted_legs'])
    assert all(r['starter'] is True and rules.admit(r)[0] for r in report['admitted_legs'])
    for leg in report['admitted_legs']:
        probability = original_models[leg['kalshi_ticker']]
        assert rules.model_probability(leg) == probability
        assert probability != market_mid
        ask = rules.normalize(leg)['ask']
        assert probability >= .89 and 0 < ask <= .90
        assert probability - ask <= .15 + 1e-12
    text = (output / 'TICKETS_READY.md').read_text()
    assert 'Status: READY' in text
    for ticket in report['paper_tickets']:
        for leg in ticket['legs']:
            from engine.quote_freshness import quote_age
            # Expected display comes from the frozen model, independently of
            # both the normalizer and renderer (and deliberately hostile mid).
            probability = original_models[leg['kalshi_ticker']]
            ask = rules.normalize(leg)['ask']
            age = quote_age(leg, now)
            fields = [str(leg.get(k) if leg.get(k) is not None else '—')
                      for k in ('player', 'game', 'market', 'selection', 'line')]
            fields += [f'{probability:.4%}', f'{ask * 100:.2f}¢',
                       f'{(probability - ask) * 100:.4f}pp',
                       f"{age['age_minutes']:.2f} min ({age['reason']})"]
            assert '| ' + ' | '.join(fields) + ' |' in text
    assert '| model_p | Ask | Gap |' in text
    assert '99.0000%' not in text and f'{market_mid:.4%}' not in text
    from scripts.dump_confident_tickets import dump_tickets
    stale = dump_tickets(report, output, now=now + timedelta(minutes=6)).read_text()
    assert 'Status: NOT-READY' in stale and '(stale quote)' in stale
    with sqlite3.connect(master) as conn:
        assert json.loads(conn.execute("SELECT rows_json FROM list_snapshots WHERE tag='list:daily_top50'").fetchone()[0]) == rows
        assert conn.execute("SELECT n FROM list_snapshots WHERE tag='list:placeable'").fetchone()[0] == 28
