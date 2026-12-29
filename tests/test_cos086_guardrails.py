"""CoS-086 (Blindspots Pass 179) + QA-1356 regression tests.

1. Guardrail 1: <= 2/leg across ALL open tickets on the same slate, across wave_ids
   (D25W3 + D25W3L wave-id split). Settled / other-date tickets are not counted.
2. Guardrail 2: zero-model ask-echo legs (model_p == p_cal == side_ask) refused on live
   legs and under owner_requested=True.
3. Live-mix detection: any live leg ("is_live" or "live") makes the ticket live.
4. Receipts: per-leg p_cal and top-level fill_multiple / fill_over_fair populated when
   computable; minimum-multiple abort when target_multiple / target_mult is set.

Never writes data/real_kalshi_combos.jsonl (read-only replay only).
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from research.live_snipe import preplacement_gate as g
from scripts import place_combo as pc

ROOT = Path(__file__).resolve().parents[1]
REAL_LEDGER = ROOT / "data" / "real_kalshi_combos.jsonl"
FRESH = datetime(2026, 12, 25, 23, 0, 0, tzinfo=timezone.utc)
TIP = (FRESH + timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:%SZ")
FC_AT = (FRESH - timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
W1_PARAMS = {"leg_prob": {"nba|prop": {"w": 1.0, "model_cap": 1.0}}}


def _leg(ticker, *, side="yes", ask=0.85, mp=0.90, **extra):
    d = {
        "ticker": ticker,
        "event_ticker": ticker.rsplit("-", 2)[0],
        "event": ticker.rsplit("-", 2)[0],
        "side": side,
        "sport": "nba",
        "market": "PROP:player_points",
        "side_ask": ask,
        "ask": ask,
        "model_p": mp,
        "model_floor": 0.80,
        "tip": TIP,
    }
    d.update(extra)
    return d


def _ticket(legs, **kw):
    t = {"ticket_id": "T_NEW", "slate_date": "2026-12-25", "legs": legs, "stake": 1.0,
         "cash_before": 10.0, "model_floor": 0.80, "target_multiple": 50}
    t.update(kw)
    return t


def _has(res, tok):
    return any(tok in r for r in res.reasons)


def _write(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return path


SHARED = "KXNBAPTS-26DEC25OKCMIN-MINLBALL1-30"


def _prior(tag, wave, legs, **kw):
    r = {"event": "combo_fill", "tag": tag, "ticket_id": tag, "wave_id": wave,
         "slate_date": "2026-12-25", "legs": legs}
    r.update(kw)
    return r


# ------------------------------------------------------------ (a) cross-wave cap

def test_history_loader_counts_all_waves_on_slate(tmp_path):
    hist = _write(tmp_path / "h.jsonl", [
        _prior("D25W3_100", "D25W3", [_leg(SHARED, side="no")]),
        _prior("D25W3L_250", "D25W3L", [_leg(SHARED, side="no")]),
        _prior("OLD", "D24", [_leg("KXNBAPTS-26DEC24OKCMIN-MINLBALL1-30", side="no")], slate_date="2026-12-24"),
        {"event": "combo_refusal", "tag": "REF", "slate_date": "2026-12-25", "legs": [_leg(SHARED, side="no")]},
    ])
    got = g.load_wave_history_tickets(hist, slate_date="2026-12-25", wave_id="D25W3L")
    assert sorted(r["tag"] for r in got) == ["D25W3L_250", "D25W3_100"]
    legacy = g.load_wave_history_tickets(hist, slate_date="2026-12-25", wave_id="D25W3L", all_waves=False)
    assert [r["tag"] for r in legacy] == ["D25W3L_250"]


def test_history_loader_skips_settled_and_matches_rows_without_slate_date(tmp_path):
    hist = _write(tmp_path / "h.jsonl", [
        _prior("SETTLED_A", "W1", [_leg(SHARED, side="no")]),
        {"event": "settlement", "tag": "SETTLED_A", "result": "no"},
        _prior("SETTLED_B", "W1", [_leg(SHARED, side="no")], market_ticker="KXMVE-B"),
        {"event": "settlement", "ticker": "KXMVE-B", "result": "yes"},
        _prior("CLOSED_C", "W1", [_leg(SHARED, side="no")], status="closed"),
        # legacy row: no slate_date, no wave_id; game date comes from the ticker
        {"tag": "NOSLATE_OPEN", "legs": [_leg(SHARED, side="no")]},
        {"tag": "NOSLATE_OLD", "legs": [_leg("KXNBAPTS-26DEC22OKCMIN-MINLBALL1-30", side="no")]},
        _prior("DUP", "W2", [_leg(SHARED, side="no")]),
        _prior("DUP", "W2", [_leg(SHARED, side="no")]),
    ])
    got = sorted(r["tag"] for r in g.load_wave_history_tickets(hist, slate_date="2026-12-25", wave_id="W9"))
    assert got == ["DUP", "NOSLATE_OPEN"]


def test_cross_wave_third_occurrence_blocked_via_history(tmp_path):
    shared = _leg(SHARED, side="no")
    hist = _write(tmp_path / "h.jsonl", [
        _prior("D25W3_100", "D25W3", [shared, _leg("KXNBAPTS-26DEC25DENGSW-A-10")]),
        _prior("D25W3_250", "D25W3", [shared, _leg("KXNBAPTS-26DEC25DENGSW-B-10")]),
    ])
    new = _ticket([shared, _leg("KXNBAREB-26DEC25LARSEA-C-5")], wave_id="D25W3L", ticket_id="D25W3L_250")
    res = g.validate_pregame_ticket(new, wave_history_path=hist, slate_date="2026-12-25", wave_id="D25W3L")
    assert _has(res, "wave_leg_exposure_cap_exceeded"), res.reasons
    # second occurrence (one prior) is still allowed by the cap itself
    hist1 = _write(tmp_path / "h1.jsonl", [_prior("D25W3_100", "D25W3", [shared])])
    res1 = g.validate_wave_exposure(new["legs"], wave_history_path=hist1, slate_date="2026-12-25", wave_id="D25W3L")
    assert res1.allowed, res1.reasons


def _real_rows():
    if not REAL_LEDGER.exists():
        pytest.skip("real ledger missing")
    return [json.loads(l) for l in REAL_LEDGER.read_text(encoding="utf-8").splitlines() if l.strip()]


def test_replay_d25w3_plus_d25w3l_cross_wave_blocked(tmp_path):
    rows = _real_rows()
    w3 = {r["tag"]: r for r in rows if r.get("event") == "combo_fill"
          and str(r.get("tag", "")).startswith("D25W3") and r.get("slate_date") == "2026-12-25"}
    if not {"D25W3_100", "D25W3_250", "D25W3_500", "D25W3L_250"} <= set(w3):
        pytest.skip("D25W3 rows not in ledger")
    prior = [w3["D25W3_100"], w3["D25W3_250"], w3["D25W3_500"]]
    for tag in ("D25W3L_250", "D25W3L_500", "D25W3_1000"):
        res = g.validate_wave_exposure(w3[tag]["legs"], prior_wave_tickets=prior)
        assert not res.allowed and _has(res, "wave_leg_exposure_cap_exceeded"), (tag, res.reasons)
    # the loader itself returns D25W3 rows for a D25W3L wave_id query, and drops settled morning tickets
    # Replay the ledger as it stood when these tickets were open; they have since settled.
    snapshot = tmp_path / "d25w3_open.jsonl"
    end = max(i for i, r in enumerate(rows) if r.get("event") == "combo_fill"
              and r.get("slate_date") == "2026-12-25"
              and r.get("tag") in {"D25W3_100", "D25W3_250", "D25W3_500",
                                   "D25W3L_250", "D25W3L_500", "D25W3_1000"})
    snapshot.write_text("".join(json.dumps(r) + "\n" for r in rows[:end + 1]), encoding="utf-8")
    tags = {r.get("tag") for r in g.load_wave_history_tickets(snapshot, slate_date="2026-12-25", wave_id="D25W3L")}
    assert {"D25W3_100", "D25W3_250", "D25W3_500"} <= tags
    assert not ({t for t in tags if t and t.startswith(("D25_5", "D25_1", "D25_2"))} & {"D25_50", "D25_100", "D25_250", "D25_500", "D25_1000"})


# ------------------------------------------------------------ (b) zero-model legs

def _echo(ticker, ask=0.88, **kw):
    return _leg(ticker, ask=ask, mp=ask, p_cal=ask, cal_p=ask, **kw)


LIVE_TK = "KXNBAPTS-26DEC25PHILAL-PHILJAMES23-20"


@pytest.mark.parametrize("marker", [
    {"live": True, "model_source": "live_market_price"},
    {"is_live": True, "model_source": "live_market_price"},
    {"live": True},
    {"is_live": True},
    {"has_model": False},
])
@pytest.mark.parametrize("live_arg", [None, True, False])
def test_zero_model_ask_echo_leg_rejected(marker, live_arg):
    legs = [_echo(LIVE_TK, **marker), _leg("KXNBAREB-26DEC25DENGSW-X-5")]
    res = g.validate_pregame_ticket(_ticket(legs), live=live_arg)
    assert not res.allowed and _has(res, "zero_model_ask_echo_leg"), res.reasons
    neg = g.validate_negative_edge_legs(legs)
    assert not neg.allowed and _has(neg, "zero_model_ask_echo_leg"), neg.reasons


def test_pregame_modeled_leg_equal_to_ask_still_not_zero_model():
    # BP-59: a pregame leg with model_p == side_ask and no unmodeled marker is not an ask echo.
    leg = _leg("KXNBAPTS-26DEC24NYKSAC-SACC3-10", ask=0.90, mp=0.90)
    assert not g.is_zero_model_ask_echo_leg(leg)
    assert not g.is_zero_model_ask_echo_leg(_echo(LIVE_TK, live=True, model_source="nba_event_forecasts"))


def _spy_live(tmp_path, legs, **kw):
    class Spy:
        def __init__(self):
            self.calls = []

        def _req(self, method, path, body=None):
            self.calls.append((method, path, body))
            return 200, {"market_ticker": "KXMVE-NOPE", "id": "rfq-nope"}
    client = Spy()
    row = {"event": "combo_fill", "ticket_id": "E2E_COS086", "slate_date": "2026-12-25", "model_floor": 0.80,
           "target_multiple": 50, "stake": 1.0, "cash_before": 10.0, "legs": legs}
    args = dict(ticket_id="E2E_COS086", placer="tests/test_cos086_guardrails.py", posted_mult=1.4,
                our_rfq_id="rfq-1", now=FRESH, alt_ladder_params=W1_PARAMS, client=client, live=True,
                dry_run=False, cash_before=10.0, combo_row=row, combos_path=tmp_path / "combos.jsonl",
                ledger_path=tmp_path / "refusals.jsonl", forecast_out={}, fresh_out=[],
                forecast_fetched_at=FC_AT, owner_requested=True, best_effort_fill=True)
    args.update(kw)
    return pc.place_combo(legs, **args), client


def test_place_combo_owner_requested_live_zero_model_leg_refused_before_api(tmp_path):
    legs = [_echo(LIVE_TK, live=True, model_source="live_market_price"),
            _leg("KXNBAREB-26DEC25DENGSW-X-5"), _leg("KXNBAAST-26DEC25OKCMIN-Y-3")]
    res, client = _spy_live(tmp_path, legs)
    assert res.allowed is False and res.placed is False
    assert any("zero_model_ask_echo_leg" in r for r in res.reasons), res.reasons
    assert client.calls == []


def test_replay_d25w3l_live_legs_all_rejected_as_zero_model():
    rows = _real_rows()
    seen = 0
    for r in rows:
        if r.get("event") != "combo_fill" or r.get("placer") != "bp68/live_mix":
            continue
        live = [l for l in r["legs"] if l.get("live") or l.get("is_live")]
        assert live
        assert all(g.is_zero_model_ask_echo_leg(l) for l in live), r["tag"]
        assert not g.validate_negative_edge_legs(r["legs"]).allowed
        seen += 1
    if not seen:
        pytest.skip("no bp68 rows")


# ------------------------------------------------------------ (c) live-mix detection

def _mix(n=12, live_key="live"):
    legs = [_leg(f"KXNBAPTS-26DEC25G{i}H{i}-P{i}-10", ask=0.80, mp=0.86) for i in range(n)]
    legs[0][live_key] = True
    return legs


@pytest.mark.parametrize("live_key", ["live", "is_live"])
@pytest.mark.parametrize("live_arg", [None, False])
def test_live_mix_ticket_detected_as_live(live_key, live_arg):
    legs = _mix(live_key=live_key)
    res = g.validate_pregame_ticket(_ticket(legs, fill_to_fair=0.20), live=live_arg)
    assert res.metrics["live"] is True
    assert _has(res, "live_combo_over_10_legs"), res.reasons


def test_pregame_ticket_without_live_legs_not_live():
    legs = [_leg(f"KXNBAPTS-26DEC25G{i}H{i}-P{i}-10", ask=0.80, mp=0.86, live=False) for i in range(12)]
    res = g.validate_pregame_ticket(_ticket(legs, fill_to_fair=0.20))
    assert res.metrics["live"] is False
    assert not _has(res, "live_combo_over_10_legs")


def test_ticket_has_live_legs_helper():
    assert g.ticket_has_live_legs(None, [{"live": True}])
    assert g.ticket_has_live_legs(None, [{"is_live": True}])
    assert g.ticket_has_live_legs({"live_legs": [{"ticker": "x"}]}, [{}, {}])
    assert not g.ticket_has_live_legs({"live_legs": 0}, [{"live": False}, {}])
    assert not g.ticket_has_live_legs(None, [{}, {}])


def test_place_combo_rfq_live_mix_uses_live_rule():
    src = (ROOT / "scripts" / "place_combo.py").read_text(encoding="utf-8")
    assert 'all(isinstance(l, Mapping) and l.get("is_live") for l in enriched)' not in src
    assert "_ppg_ticket_has_live_legs(" in src


# ------------------------------------------------------------ (4) receipts + min multiple

def test_build_combo_fill_row_populates_p_cal_and_fill_fields():
    caller_legs = [
        {"ticker": "KXNBAPTS-26DEC25OKCMIN-A-10", "side": "yes", "side_ask": 0.80, "model_p": 0.86},
        {"ticker": "KXNBAPTS-26DEC25DENGSW-B-10", "side": "no", "side_ask": 0.50, "model_p": 0.60},
    ]
    placed = [dict(caller_legs[0], cal_p=0.84, cal_p_source="alt_ladder.cal_prob"),
              dict(caller_legs[1], cal_p=0.55, cal_p_source="alt_ladder.cal_prob")]
    row = pc.build_combo_fill_row(
        {"ticket_id": "R1", "legs": caller_legs, "posted_mult": 2.5},
        legs=placed, ticket_id="R1", placer="t", contracts=4.0, all_in=1.0,
    )
    assert [l["p_cal"] for l in row["legs"]] == [0.84, 0.55]
    assert row["fill_multiple"] == pytest.approx(4.0)
    assert row["fill_over_fair"] == pytest.approx(4.0 / 2.5)
    assert row["fill_to_fair"] == pytest.approx(4.0 / 2.5)


def test_build_combo_fill_row_fill_over_fair_from_leg_asks_and_no_fake_p_cal():
    caller_legs = [
        {"ticker": "KXNBAPTS-26DEC25OKCMIN-A-10", "side": "yes", "side_ask": 0.80, "model_p": 0.86},
        {"ticker": "KXNBAPTS-26DEC25DENGSW-B-10", "side": "no", "side_ask": 0.50, "model_p": 0.60},
    ]
    row = pc.build_combo_fill_row({"ticket_id": "R2", "legs": caller_legs}, legs=caller_legs,
                                  ticket_id="R2", placer="t", contracts=2.0, all_in=1.0)
    assert row["fill_multiple"] == pytest.approx(2.0)
    assert row["fill_over_fair"] == pytest.approx(2.0 / 2.5)
    assert all(l.get("p_cal") is None for l in row["legs"])  # nothing computable -> stays missing


def _mult_quote(mult, all_in=1.5):
    contracts = mult * all_in
    y = 1.0 / mult
    for _ in range(80):
        y *= all_in / pc.combo_all_in(y, contracts)
    created = (FRESH - timedelta(seconds=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"id": "q1", "rfq_id": "rfq-1", "status": "open", "creator_id": "maker-1",
            "no_bid_dollars": 1.0 - y, "no_contracts_fp": contracts, "created_ts": created}


def _mult_run(tmp_path, mult, target_fields):
    legs = [dict(_leg(f"KXNBAPTS-26DEC01G{i}-P{i}-10", ask=0.85, mp=0.95), game=f"G{i}",
                 event=f"KXNBAPTS-26DEC01G{i}", event_ticker=f"KXNBAPTS-26DEC01G{i}") for i in range(24)]
    posted = 1.0 / (0.85 ** 24)
    row = {"event": "combo_fill", "ticket_id": "MM", "slate_date": "2026-12-01", "model_floor": 0.80,
           "posted_mult": posted, "legs": legs, "stake": 1.0, "cash_before": 10.0, "ticker": "KXMVE-TEST", "mve": "KXMVE-TEST"}
    row.update(target_fields)
    return pc.place_combo(legs, ticket_id="MM", placer="tests/test_cos086_guardrails.py", posted_mult=posted,
                          combo_row=row, quote=_mult_quote(mult), our_rfq_id="rfq-1", now=FRESH,
                          alt_ladder_params=W1_PARAMS, ledger_path=tmp_path / "ref.jsonl",
                          combos_path=tmp_path / "combos.jsonl", cash_before=10.0,
                          owner_requested=True, best_effort_fill=True,
                          # isolate the BP-64 quote guard from the (separately tested, currently
                          # OOS-refusing) pregame gate
                          preplacement_gate=False)


def test_min_multiple_abort_on_target_multiple_and_target_mult_alias(tmp_path):
    for fields in ({"target_multiple": 50}, {"target_mult": 50}):
        res = _mult_run(tmp_path, 2.57, fields)
        assert res.allowed is False
        assert pc.QUOTE_FAR_BELOW_TARGET in res.reasons, (fields, res.reasons, res.notes)
    ok = _mult_run(tmp_path, 40.0, {"target_multiple": 50})  # 40x >= 0.50 x 50x
    assert pc.QUOTE_FAR_BELOW_TARGET not in ok.reasons, (ok.reasons, ok.notes)
