import ast
import datetime as dt
import json
import sqlite3
from pathlib import Path

import pytest

from research.telemetry import emit_batch
from research.telemetry.canonical import ask_band, rebuild
from research.telemetry.credits import export_credits
from research.telemetry.daily_tracker import build_daily_tracker
from research.telemetry.enrich import enrich_outcomes
from research.telemetry.games import market_info
from research.telemetry.index import open_ro, sync_index
from research.telemetry import lane_hooks
from research.telemetry.reviews import collect_reviews, record_review
from research.telemetry.schema import build_envelope, deterministic_id

ROOT = Path(__file__).resolve().parents[2]
TK = "KXNBA3PTPROT-26DEC30NYKUTA-NYKLSHAMET44-1"


def read_events(d):
    out = []
    for p in sorted(Path(d).glob("*.jsonl")):
        out += [json.loads(x) for x in p.read_text().splitlines() if x.strip()]
    return out


@pytest.fixture
def env(tmp_path, monkeypatch):
    d = tmp_path / "events"
    monkeypatch.setenv("TELEMETRY_EVENTS_DIR", str(d))
    monkeypatch.delenv("TELEMETRY_AGENT", raising=False)
    return d


@pytest.mark.parametrize("value,expected", [
    (None, "no_ask"), (0, "no_ask"), (0.84, "below_0.85"),
    (0.85, "0.85-0.95"), (0.95, "0.85-0.95"), (0.951, "above_0.95"),
])
def test_ask_band_boundaries(value, expected):
    assert ask_band(value) == expected


def test_three_point_series_is_not_a_hockey_period():
    m = market_info(TK)
    assert m["kind"] == "prop" and m["stat"] == "threes" and m["period"] is None
    assert market_info("KXNHL1PTOTAL-26DEC30NYKUTA-2")["period"] == "1P"


def make_master(root):
    (root / "data").mkdir(parents=True, exist_ok=True)
    p = root / "data/master.db"
    c = sqlite3.connect(p)
    c.executescript("""
    CREATE TABLE events(event_id,league,start_utc,home,away,status,completed,home_score,away_score,home_abbr,away_abbr);
    CREATE TABLE forecasts(event_id,player,market,actual);
    """)
    c.execute("INSERT INTO events VALUES ('100','nba','2026-12-31T02:00:00+00:00','Utah Jazz','New York Knicks','Final/OT',1,100,125,'UTA','NYK')")
    c.execute("INSERT INTO forecasts VALUES ('100','Landry Shamet','player_threes',0)")
    c.commit()
    c.close()
    box = root / "data/raw/nba_box"
    box.mkdir(parents=True)
    (box / "100.json").write_text(json.dumps({
        "boxscore": {"players": [{
            "team": {"abbreviation": "NY"},
            "statistics": [{"labels": ["MIN", "PF", "3PT"], "athletes": [{
                "athlete": {"displayName": "Landry Shamet"}, "stats": ["24", "4", "0-2"]
            }]}]
        }]}
    }))
    return p


def test_canonical_dedup_pregame_enrichment_and_credit(tmp_path, env):
    root = tmp_path
    master = make_master(root)
    db = root / "telemetry.db"
    receipts = root / "data/real_bets"
    receipts.mkdir()
    other = "KXNBAGAME-26DEC30NYKUTA-NYK"
    live = "KXNBATOTAL-26DEC30NYKUTA-220"
    missing = "KXNBASPREAD-26DEC30NYKUTA-NYK2"

    receipt = {
        "ticket_id": "T_A", "ts": "2026-12-30T17:00:00-08:00", "slate_date": "2026-12-30",
        "placer": "bet_placer", "order_id": "o1", "all_in": 5.0, "contracts": 10,
        "legs": [{"ticker": TK, "side": "yes", "side_ask": 0.88, "model_p": 0.9, "prob_source": "model"}],
    }
    (receipts / "a.json").write_text(json.dumps(receipt))
    ledger = [
        dict(receipt, event="combo_fill"),
        dict(receipt, event="combo_fill", ticket_id="T_TOPUP", order_id="o2", all_in=2.0),
    ]
    (root / "data/real_kalshi_combos.jsonl").write_text("".join(json.dumps(x) + "\n" for x in ledger))

    events = []
    def add(t, p, eid, ts="2026-12-30T17:00:00-08:00", source="backfill:real_bets", slate="2026-12-30"):
        events.append(build_envelope(t, p, ts_pt=ts, source=source, event_id=eid, slate_date=slate))

    leg = {"ticker": TK, "side": "yes", "ask": 0.88, "model_p": 0.9}
    add("ticket", {"ticket_id": "T_A", "stake": 5, "placed": True, "legs": [leg]},
        deterministic_id("ticket", "real_bets", "a.json"))
    add("fill", {"ticket_id": "T_A", "order_id": "o1", "all_in": 5},
        deterministic_id("fill", "real_bets", "a.json", None))
    for idx, tid, oid, amount in ((1, "T_A", "o1", 5), (2, "T_TOPUP", "o2", 2)):
        add("ticket", {"ticket_id": tid, "stake": amount, "placed": True, "legs": [leg]},
            deterministic_id("ticket", "combos", idx, tid), source="backfill:real_kalshi_combos")
        add("fill", {"ticket_id": tid, "order_id": oid, "all_in": amount},
            deterministic_id("fill", "combos", idx, tid), source="backfill:real_kalshi_combos")

    add("candidate_leg", dict(leg, model_source="model"),
        deterministic_id("candidate_leg", "real_bets", "a.json", TK, "yes"))
    add("leg_decision", {"ticker": TK, "side": "yes", "decision": "taken", "ticket_id": "T_A"},
        deterministic_id("leg_decision", "real_bets", "a.json", TK, "yes"))
    # A later live snapshot must not replace the pregame price; a differing stored slate is the same leg.
    add("candidate_leg", dict(leg, ask=0.99, model_p=0.1), "live", ts="2026-12-30T18:05:00-08:00",
        source="hook:prewarm_pool", slate="2026-12-29")
    add("candidate_leg", {"ticker": other, "side": "yes", "ask": 0.95}, "other", source="hook:prewarm_pool")
    add("candidate_leg", {"ticker": missing, "side": "no"}, "missing", source="hook:prewarm_pool")
    add("candidate_leg", {"ticker": other, "side": "no", "ask": 0.97}, "high", source="hook:prewarm_pool")
    add("candidate_leg", {"ticker": live, "side": "yes", "ask": 0.9}, "at-tip",
        ts="2026-12-30T18:00:00-08:00", source="hook:prewarm_pool")
    for tk, side, result in ((TK, "yes", "hit"), (other, "yes", "hit"), (missing, "no", "hit"),
                             (other, "no", "miss"), (live, "yes", "hit")):
        add("outcome", {"entity_type": "leg", "ticker": tk, "side": side, "result": result,
                        "kalshi_result": side if result == "hit" else ("no" if side == "yes" else "yes")},
            f"o-{tk}-{side}", source="backfill:grader_cache")
    emit_batch(events, events_dir=env, raise_on_error=True)
    sync_index(env, db)
    before = master.read_bytes()

    audit = rebuild(root, db)
    assert audit["canonical_ticket_status"]["placed"] == 2  # duplicate copies merge; distinct top-up remains
    assert audit["canonical_legs"] == 5
    e1 = enrich_outcomes(root, env, db)
    e2 = enrich_outcomes(root, env, db)
    assert e1["written"] == 5
    assert e2["written"] == 0
    rebuild(root, db)

    conn = open_ro(db)
    try:
        r = conn.execute("SELECT * FROM canonical_legs WHERE ticker=? AND side='yes'", (TK,)).fetchone()
        assert r["ask"] == 0.88 and r["pregame_status"] == "pregame"
        assert r["decision"] == "taken" and r["result"] == "hit"
        b = json.loads(r["box_score_json"])
        assert (b["minutes"], b["fouls"], b["stat_value"], b["final_margin"]) == (24, 4, 0, 25)
        assert b["blowout"] is True and b["ot"] is True
        assert r["box_agrees"] == 0  # official settlement is preserved
        assert conn.execute("SELECT pregame_status FROM canonical_legs WHERE ticker=?", (live,)).fetchone()[0] == "post_tip"
    finally:
        conn.close()
    assert master.read_bytes() == before

    out = root / "out"
    build_daily_tracker("2026-12-30", root=root, db_path=db, out_dir=out)
    report = json.loads((out / "daily_tracker_2026-12-30.json").read_text())
    fn = report["funnel_day"]
    assert (fn["tickets_placed"], fn["fills"], fn["total_stake_usd"]) == (2, 2, 7.0)
    bands = report["calibration_day"]["by_ask_band"]
    assert bands["0.85-0.95"]["taken"]["graded"] == 1
    assert bands["0.85-0.95"]["skipped"]["graded"] == 1
    assert bands["above_0.95"]["skipped"]["graded"] == 1
    assert bands["no_ask"]["skipped"]["graded"] == 1
    assert report["calibration_day"]["excluded_timing"]["post_tip"]["skipped"]["total"] == 1

    export_credits(root, db, out)
    credits = [json.loads(x) for x in (out / "credited_results.jsonl").read_text().splitlines()]
    assert credits and all(c.get("agent") for c in credits)
    taken = next(c for c in credits if c["credit_id"] == f"leg:{TK}:yes")
    assert taken["agent"] == "Bet Placer" and taken["eligible_for_credit"]


def test_cashout_and_compute_events(env):
    rec = {"ts_pt": "2026-12-30T19:00:00-08:00", "ticket": "T_A · 123", "ticker": "MKT",
           "decision": "HOLD", "hold_ev": 3.0, "sell_net": 2.0, "stake": 2.5, "payout": 10,
           "our_ticket_p": 0.3, "legs": []}
    assert lane_hooks.emit_cashout(rec) == 1
    assert lane_hooks.cashout_envelope(rec)["event_id"] == lane_hooks.cashout_envelope(rec, live=False)["event_id"]

    summary = {"batch_id": "b1", "runtime_seconds": 20, "estimated_cost_usd": 0.4,
               "jobs": [{"index": 0, "name": "a", "status": "succeeded", "job_seconds": 5},
                        {"index": 1, "name": "b", "status": "failed", "job_seconds": 15},
                        {"index": 2, "name": "c", "status": "not_started"}],
               "_telemetry_skip": [2]}
    assert lane_hooks.emit_batch_compute("runpod", summary) == 2
    assert lane_hooks.emit_batch_compute("agent37", {
        "batch_id": "b2", "jobs": [{"index": 0, "status": "succeeded", "runtime_seconds": 3,
                                    "estimated_cost_usd": 0.02}]}) == 1
    assert lane_hooks.emit_freebuff({"session": "fb", "state": "running"}) == 0
    assert lane_hooks.emit_freebuff({"session": "fb", "state": "timeout", "elapsed_s": 10}) == 1
    assert lane_hooks.emit_daex("worker", {"task": "d1", "sent_at": 1, "status": "active",
                                          "title": "private prompt"}, 70) == 1
    ev = read_events(env)
    cash = next(e for e in ev if e["event_type"] == "cashout_shadow")
    assert cash["payload"]["ticket_id"] == "T_A" and cash["payload"]["shadow"]
    jobs = [e["payload"] for e in ev if e["event_type"] == "compute_usage"]
    rp = [j for j in jobs if j["lane"] == "runpod"]
    assert sum(j["cost_usd"] for j in rp) == pytest.approx(0.4)
    daex = next(j for j in jobs if j["lane"] == "daex")
    assert daex["cost_usd"] is None and daex["duration_s"] == 70
    assert "private prompt" not in json.dumps(ev)
    assert lane_hooks.emit_cashout(None) == 0
    assert lane_hooks.emit_batch_compute("runpod", None) == 0


def test_reviews_all_levels_are_idempotent(tmp_path, env):
    root = tmp_path
    (root / "research/review").mkdir(parents=True)
    (root / "research/org/minutes").mkdir(parents=True)
    files = {
        "research/review/REVIEW_2026-12-30_x.md": "# Review\nReviewed: x\nMaker: NBA Specialist\nReviewer: Blindspots\n## Verdict: FAIL\n",
        "research/org/minutes/director_modeling_2026-12-30.md": "# Director\nMaker: NFL Specialist\nVerdict: PASS\n",
        "research/org/minutes/vp_strategy_2027-01-03.md": "# VP\n## Decisions\nItem: a\nMaker: Ideas\nVerdict: SENT BACK\n\n## Other\nItem: b\nMaker: Thinker\nVerdict: APPROVED\n",
        "research/org/minutes/board_2027-01-03.md": "# Board\n## Decisions\nNothing recorded.\n",
    }
    for name, text in files.items():
        (root / name).write_text(text)
    first = collect_reviews(root, events_dir=env)
    assert first["errors"] == 0 and first["emitted"] == 5
    assert collect_reviews(root, events_dir=env)["emitted"] == 0
    ev = read_events(env)
    assert {e["payload"]["reviewer_level"] for e in ev} == {"manager", "director", "vp", "board"}
    board = next(e for e in ev if e["payload"]["reviewer_level"] == "board")
    assert board["payload"]["verdict"] == "UNKNOWN"

    p = root / "research/review/REVIEW_2026-12-30_x.md"
    p.write_text(files["research/review/REVIEW_2026-12-30_x.md"].replace("FAIL", "PASS WITH FIXES"))
    assert collect_reviews(root, level="manager", events_dir=env)["emitted"] == 1


def test_record_review_command_data(tmp_path, env):
    p = record_review(tmp_path, "board", name="weekly", target="system", agent="Grok Bot",
                      verdict="PASS", reviewer="Chief of Staff", date="2027-01-03")
    assert p.exists()
    ev = read_events(env)
    assert len(ev) == 1
    assert ev[0]["payload"]["agent"] == "Grok Bot"
    assert ev[0]["payload"]["verdict"] == "PASS"


@pytest.mark.parametrize("path,func", [
    ("research/cashout_thesis/shadow_daemon.py", "emit_cashout"),
    ("research/agent37_fleet/agent37_runner.py", "emit_batch_compute"),
    ("research/runpod_gpu/runpod_batch.py", "emit_batch_compute"),
    ("research/daex_cloud/daex_247_daemon.py", "emit_daex"),
    ("research/freebuff_runs/run_freebuff.py", "emit_freebuff"),
])
def test_lane_hooks_are_guarded(path, func):
    tree = ast.parse((ROOT / path).read_text())
    found = False
    for node in ast.walk(tree):
        if isinstance(node, ast.Try):
            calls = [n for stmt in node.body for n in ast.walk(stmt)
                     if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == func]
            if calls and any(isinstance(h.type, ast.Name) and h.type.id == "Exception" for h in node.handlers):
                found = True
    assert found

def test_counterparty_id_is_not_an_agent():
    from research.telemetry.attribution import explicit_agent, ticket_agent
    assert explicit_agent({'maker': 'a' * 64}) == (None, None)
    assert ticket_agent({'maker': 'a' * 64, 'placer': 'bet_placer'}) == ('Bet Placer', 'explicit:placer')
    assert explicit_agent({'maker': 'a' * 64, 'agent': 'Ideas'})[0] == 'Ideas'
