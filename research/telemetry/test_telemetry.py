"""Tests for research/telemetry/."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from research.telemetry import EVENT_TYPES, SCHEMA_VERSION, build_envelope, deterministic_id, emit, emit_batch
from research.telemetry.daily_tracker import build_daily_tracker
from research.telemetry.grade_and_join import (
    query_calibration_and_breakdowns,
    query_funnel,
    query_skipped_winners,
    query_taken_misses,
)
from research.telemetry.hooks import emit_grader_outcomes, emit_placer_fill, emit_prewarm_pool
from research.telemetry.index import open_ro, sync_index


def test_emit_and_partitioning(tmp_path: Path):
    edir = tmp_path / "events"
    e1 = emit(
        "candidate_leg",
        {"ticker": "KXNBAPTSPROT-26DEC30LALBOS-LBJ-20", "side": "yes", "model_p": 0.91, "ask": 0.87},
        ts_pt="2026-12-30T14:00:00-08:00",
        events_dir=edir,
    )
    assert e1 is not None
    assert e1["schema_version"] == SCHEMA_VERSION
    assert e1["day"] == "2026-12-30"
    assert e1["slate_date"] == "2026-12-30"
    jf = edir / "2026-12-30.jsonl"
    assert jf.exists()
    lines = jf.read_text().splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["event_type"] == "candidate_leg"


def test_emit_never_raises_by_default(tmp_path: Path):
    # Unknown event type returns None instead of raising when raise_on_error=False
    assert emit("not_a_real_event", {}, events_dir=tmp_path) is None
    with pytest.raises(ValueError):
        emit("not_a_real_event", {}, events_dir=tmp_path, raise_on_error=True)


def test_index_joins_skipped_winners_and_taken_misses(tmp_path: Path):
    edir = tmp_path / "events"
    db = tmp_path / "telemetry.db"
    ts = "2026-12-30T15:00:00-08:00"

    # Leg A: taken and hit
    # Leg B: taken and miss (taken miss!)
    # Leg C: skipped (prob_gate) and hit (skipped winner!)
    # Leg D: skipped (tail_vet) and miss (skipped loser)
    batch = [
        ("candidate_leg", {"ticker": "KXNBASPREAD-26DEC30LALBOS-LAL5", "side": "yes", "model_p": 0.92, "p_cal": 0.91, "ask": 0.88}, {"ts_pt": ts, "event_id": deterministic_id("candidate_leg", "A")}),
        ("leg_decision", {"ticker": "KXNBASPREAD-26DEC30LALBOS-LAL5", "side": "yes", "decision": "taken", "gate": "placed", "ticket_id": "T1"}, {"ts_pt": ts, "event_id": deterministic_id("leg_decision", "A")}),
        ("outcome", {"entity_type": "leg", "ticker": "KXNBASPREAD-26DEC30LALBOS-LAL5", "side": "yes", "result": "hit", "kalshi_result": "yes"}, {"ts_pt": ts, "event_id": deterministic_id("outcome", "A")}),

        ("candidate_leg", {"ticker": "KXNBA3PTPROT-26DEC30NYKUTA-SHAMET-1", "side": "yes", "model_p": 0.87, "p_cal": 0.86, "ask": 0.87}, {"ts_pt": ts, "event_id": deterministic_id("candidate_leg", "B")}),
        ("leg_decision", {"ticker": "KXNBA3PTPROT-26DEC30NYKUTA-SHAMET-1", "side": "yes", "decision": "taken", "gate": "placed", "ticket_id": "T1"}, {"ts_pt": ts, "event_id": deterministic_id("leg_decision", "B")}),
        ("outcome", {"entity_type": "leg", "ticker": "KXNBA3PTPROT-26DEC30NYKUTA-SHAMET-1", "side": "yes", "result": "miss", "kalshi_result": "no"}, {"ts_pt": ts, "event_id": deterministic_id("outcome", "B")}),

        ("candidate_leg", {"ticker": "KXNCAAMBTOTAL-26DEC30DUKUNC-165", "side": "no", "model_p": 0.94, "p_cal": 0.93, "ask": 0.90}, {"ts_pt": ts, "event_id": deterministic_id("candidate_leg", "C")}),
        ("leg_decision", {"ticker": "KXNCAAMBTOTAL-26DEC30DUKUNC-165", "side": "no", "decision": "skipped", "gate": "prob_gate", "reason": "below_floor"}, {"ts_pt": ts, "event_id": deterministic_id("leg_decision", "C")}),
        ("outcome", {"entity_type": "leg", "ticker": "KXNCAAMBTOTAL-26DEC30DUKUNC-165", "side": "no", "result": "hit", "kalshi_result": "no"}, {"ts_pt": ts, "event_id": deterministic_id("outcome", "C")}),

        ("candidate_leg", {"ticker": "KXNHLSPREAD-26DEC30BOSNYR-BOS2", "side": "no", "model_p": 0.81, "ask": 0.82}, {"ts_pt": ts, "event_id": deterministic_id("candidate_leg", "D")}),
        ("leg_decision", {"ticker": "KXNHLSPREAD-26DEC30BOSNYR-BOS2", "side": "no", "decision": "skipped", "gate": "tail_vet", "reason": "high_var"}, {"ts_pt": ts, "event_id": deterministic_id("leg_decision", "D")}),
        ("outcome", {"entity_type": "leg", "ticker": "KXNHLSPREAD-26DEC30BOSNYR-BOS2", "side": "no", "result": "miss", "kalshi_result": "yes"}, {"ts_pt": ts, "event_id": deterministic_id("outcome", "D")}),

        ("ticket", {"ticket_id": "T1", "tier": "50X", "target_multiple": 50, "n_legs": 2, "quoted_multiple": 48.0, "filled_multiple": 48.0, "stake": 5.0, "placed": True}, {"ts_pt": ts, "slate_date": "2026-12-30", "event_id": deterministic_id("ticket", "T1")}),
        ("fill", {"ticket_id": "T1", "rfq_id": "rfq-1", "all_in": 5.0, "filled_multiple": 48.0}, {"ts_pt": ts, "slate_date": "2026-12-30", "event_id": deterministic_id("fill", "T1")}),
    ]
    n = emit_batch(batch, events_dir=edir, raise_on_error=True)
    assert n == len(batch)

    res1 = sync_index(edir, db)
    assert res1["ingested"] == len(batch)
    assert res1["errors"] == 0

    # Incremental sync with no new events is a no-op
    res2 = sync_index(edir, db)
    assert res2["ingested"] == 0

    # Read-only connection works and enforces query_only
    ro = open_ro(db)
    assert ro.execute("SELECT COUNT(*) FROM events").fetchone()[0] == len(batch)
    ro.close()

    sw = query_skipped_winners("2026-12-30", db_path=db)
    assert len(sw) == 1
    assert sw[0]["ticker"] == "KXNCAAMBTOTAL-26DEC30DUKUNC-165"
    assert sw[0]["skip_gate"] == "prob_gate"

    tm = query_taken_misses("2026-12-30", db_path=db)
    assert len(tm) == 1
    assert tm[0]["ticker"] == "KXNBA3PTPROT-26DEC30NYKUTA-SHAMET-1"
    assert tm[0]["ticket_id"] == "T1"

    fn = query_funnel("2026-12-30", db_path=db)
    assert fn["candidates"] == 4
    assert fn["placed_legs"] == 2
    assert fn["hit_taken_legs"] == 1
    assert fn["hit_skipped_legs"] == 1
    assert fn["fills"] == 1
    assert fn["total_stake_usd"] == 5.0

    cal = query_calibration_and_breakdowns("2026-12-30", db_path=db)
    assert cal["overall"]["taken"]["hits"] == 1
    assert cal["overall"]["taken"]["graded"] == 2
    assert cal["overall"]["skipped"]["hits"] == 1
    assert cal["overall"]["skipped"]["graded"] == 2

    trk = build_daily_tracker("2026-12-30", root=tmp_path, db_path=db, out_dir=tmp_path / "out")
    assert Path(trk["md_path"]).exists()
    assert Path(trk["json_path"]).exists()
    md_text = Path(trk["md_path"]).read_text()
    assert "Skipped winners" in md_text
    assert "Taken misses" in md_text
    assert "KXNBA3PTPROT-26DEC30NYKUTA-SHAMET-1" in md_text


def test_hooks_are_non_blocking(monkeypatch, tmp_path: Path):
    monkeypatch.setenv("TELEMETRY_EVENTS_DIR", str(tmp_path / "hook_events"))
    n1 = emit_placer_fill(
        {"ticket_id": "T_LIVE", "ts_pt": "2026-12-30T16:00:00-08:00", "target_multiple": 100, "all_in": 5.0, "rfq_id": "r1"},
        [{"ticker": "KXNBASPREAD-26DEC30LALBOS-LAL5", "side": "yes", "side_ask": 0.88, "model_p": 0.91}],
        "2026-12-30",
    )
    assert n1 == 4  # ticket + fill + candidate_leg + leg_decision

    n2 = emit_prewarm_pool({
        "generated_pt": "2026-12-30T16:05:00-08:00",
        "slate_dates": ["2026-12-30"],
        "legs": [{"ticker": "KXNBASPREAD-26DEC30LALBOS-LAL5", "side": "yes", "side_ask": 0.88, "model_p": 0.91}],
        "dropped_detail": {"prob_gate": [{"ticker": "KXNBASPREAD-26DEC30LALBOS-BOS5", "side": "no", "reason": "below_floor"}]},
    })
    assert n2 == 5  # model_run + kept and skipped candidate legs + their two decisions

    n3 = emit_grader_outcomes({
        "k1": {"ticker": "KXNBASPREAD-26DEC30LALBOS-LAL5", "side": "yes", "slate": "2026-12-30", "grade": "hit"},
    })
    assert n3 == 1

    # Corrupt inputs must NEVER raise
    assert emit_placer_fill(None, None, None) == 0  # type: ignore[arg-type]
    assert emit_prewarm_pool(None) == 0  # type: ignore[arg-type]
    assert emit_grader_outcomes(None) == 0  # type: ignore[arg-type]


def test_all_11_event_types_declared():
    assert len(EVENT_TYPES) == 11
    for et in EVENT_TYPES:
        env = build_envelope(et, {"ok": True}, ts_pt="2026-12-30T10:00:00-08:00")
        assert env["event_type"] == et
