import json
import subprocess

from research.telemetry import emit
from research.telemetry.attribution_backfill import Dispatch, run, signature
from research.telemetry.canonical import rebuild
from research.telemetry.credits import export_credits
from research.telemetry.hooks import emit_grader_outcomes
from research.telemetry.index import open_ro, sync_index


def test_grader_deduplicates_across_calls_and_keeps_corrections(tmp_path, monkeypatch):
    d = tmp_path / "events"
    monkeypatch.setenv("TELEMETRY_EVENTS_DIR", str(d))
    def grade(g):
        return {"ticker": "KXNBAGAME-26DEC30NYKUTA-NYK", "side": "yes", "grade": g}
    assert emit_grader_outcomes({"a": grade("hit"), "b": grade("hit")}) == 1
    assert emit_grader_outcomes({"a": grade("hit")}) == 0
    assert emit_grader_outcomes({"a": grade("miss")}) == 1
    assert emit_grader_outcomes({"a": grade("hit")}) == 1


def test_git_and_dispatch_attribution_preserve_unknowns(tmp_path, monkeypatch):
    root = tmp_path
    edir = root / "events"
    monkeypatch.setenv("TELEMETRY_EVENTS_DIR", str(edir))
    monkeypatch.delenv("TELEMETRY_AGENT", raising=False)
    receipts = root / "data/real_bets"
    receipts.mkdir(parents=True)

    def git(*args):
        subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True)

    git("init", "-q")
    git("config", "user.name", "Grok Bot")
    git("config", "user.email", "bot@local")
    from research.telemetry.schema import deterministic_id

    for name, subject in (
        ("known", "Bet Placer BP-1: place known Kalshi parlay"),
        ("unknown", "Record Kalshi parlay receipt"),
    ):
        tk = "KXNBAGAME-26DEC30NYKUTA-" + name.upper()
        leg = {"ticker": tk, "side": "yes", "ask": 0.9}
        receipt = {"ticket_id": name, "ts_pt": "2026-12-30T12:00:00-08:00",
                   "slate_date": "2026-12-30", "order_id": "o-" + name, "legs": [leg]}
        (receipts / (name + ".json")).write_text(json.dumps(receipt))
        git("add", "data/real_bets/" + name + ".json")
        git("commit", "-qm", subject)
        emit("ticket", {"ticket_id": name, "placed": True, "stake": 1, "order_id": "o-" + name,
                        "legs": [leg]}, ts_pt=receipt["ts_pt"], source="backfill:real_bets",
             event_id=deterministic_id("ticket", "real_bets", name + ".json"),
             slate_date="2026-12-30", events_dir=edir, raise_on_error=True)
        emit("outcome", {"entity_type": "leg", "ticker": tk, "side": "yes", "result": "hit"},
             ts_pt="2026-12-30T22:00:00-08:00", events_dir=edir, raise_on_error=True)

    q = root / "research/freebuff_runs/queue"
    q.mkdir(parents=True)
    (q / "queue.json").write_text(json.dumps({"items": [
        {"id": "FBQ-10", "claimed_by": "opencode", "status": "done_opencode",
         "output_json": "research/studies/ten.json", "authored_by": "Ideas"},
        {"id": "FBQ-11", "authored_by": "Ideas", "status": "queued"},
    ]}))
    dispatch = Dispatch(root)
    assert dispatch.job("FBQ-10")["agent"] == "OpenCode"
    assert dispatch.file("research/studies/ten.json")["agent"] == "OpenCode"
    assert dispatch.job("FBQ-11") is None
    assert signature("Bet Placer: place a ticket") == "Bet Placer"

    db = root / "telemetry.db"
    sync_index(edir, db)
    rebuild(root, db)
    out = root / "out"
    run(root, db, out)
    run(root, db, out)  # repeated run retains evidence
    export_credits(root, db, out)
    rows = {r["credit_id"]: r for r in map(json.loads, (out / "credited_results.jsonl").read_text().splitlines())}
    known = rows["leg:KXNBAGAME-26DEC30NYKUTA-KNOWN:yes"]
    unknown = rows["leg:KXNBAGAME-26DEC30NYKUTA-UNKNOWN:yes"]
    assert known["agent"] == "Bet Placer"
    assert known["agent_attribution"].startswith("inferred:")
    assert known["eligible_for_credit"] is False
    assert known["agent_evidence"]
    assert unknown["agent"] == "unattributed"
    conn = open_ro(db)
    try:
        assert conn.execute("SELECT COUNT(*) FROM canonical_tickets WHERE status='placed'").fetchone()[0] == 2
    finally:
        conn.close()
