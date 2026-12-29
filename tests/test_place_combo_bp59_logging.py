"""BP-59: place_combo writes complete post-fill combo_fill rows and never pre-fill stubs."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from scripts.place_combo import (
    ComboRowRefusal,
    append_combo_row,
    build_combo_fill_row,
    place_combo,
)

PT = timezone(timedelta(hours=-8))
FRESH = datetime(2026, 12, 1, 16, 0, tzinfo=timezone.utc)
FC_AT = "2026-12-01T23:00:00+00:00"
W1_PARAMS = {"leg_prob": {"nba|prop": {"w": 1.0, "model_cap": 1.0}}}


def _leg(i, p=0.95, ask=0.80):
    return {"ticker": f"KXNBAPTS-26DEC01BOSNYK-P{i}-10", "event": "KXNBAPTS-26DEC01BOSNYK", "team": "BOS", "tip": "2026-12-02T00:00:00+00:00",
            "side": "yes", "sport": "nba", "market": "PROP:player_points", "model_p": p,
            "ask": ask, "game": "BOSNYK", "model_floor": 0.80}


def _quote(rfq_id, yes_price, contracts, qid="q-live"):
    created = (FRESH - timedelta(seconds=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"id": qid, "rfq_id": rfq_id, "status": "open", "no_bid_dollars": 1.0 - yes_price,
            "no_contracts_fp": str(contracts), "created_ts": created, "creator_id": "maker-1"}


class MockClient:
    def __init__(self, responses=None):
        self.calls = []
        self.responses = list(responses or [])

    def req(self, method, path, body=None):
        self.calls.append((method, path, body))
        if self.responses:
            return self.responses.pop(0)
        return 200, {}


ORDER = {"order_id": "ord-123", "initial_count_fp": "8.00", "status": "executed", "ticker": "KXMVE-TEST"}
FILL = {"order_id": "ord-123", "fill_id": "f-1", "created_time": "2026-12-01T16:00:01Z", "count_fp": "8.00"}


def _stub_row():
    # The D23N pre-fill stub shape: no order_id, no legs.
    return {"ticket_id": "LIVE", "tag": "LIVE", "tags": ["test"], "ticker": "KXMVE-TEST",
            "mve": "KXMVE-TEST", "event": "combo_fill", "slate_date": "2026-12-01",
            "model_floor": 0.80, "target_multiple": 2, "posted_mult": 1.5625, "stake": 0.98}


def _run(tmp_path, combo_row, extra_responses):
    legs = [_leg(1), _leg(2)]
    client = MockClient(responses=[(200, {"market_ticker": "KXMVE-TEST"}), (201, {"id": "rfq-live"}),
                                   (204, None)] + extra_responses)
    out = tmp_path / "combos.jsonl"
    res = place_combo(
        legs, ticket_id="LIVE", placer="tests/test_place_combo_bp59_logging.py", posted_mult=1.0 / 0.64,
        quote=_quote("rfq-live", 0.64, 8.0), now=FRESH, alt_ladder_params=W1_PARAMS, client=client,
        live=True, dry_run=False, ledger_path=tmp_path / "ref.jsonl", forecast_out={}, fresh_out=[],
        forecast_fetched_at=FC_AT, combo_row=combo_row, cash_before=10.0, combos_path=out,
        receipt_schema_gate=False,
    )
    return res, out, client


def test_stub_combo_row_is_completed_from_post_fill_records(tmp_path):
    res, out, client = _run(tmp_path, _stub_row(),
                            [(200, {"orders": [ORDER]}), (200, {"fills": [FILL]})])
    assert res.placed is True, (res.reasons, res.notes)
    assert "combo row appended" in res.notes
    row = json.loads(out.read_text().splitlines()[0])
    assert row["order_id"] == "ord-123"
    assert len(row["legs"]) == 2 and all(l.get("side_ask") == 0.80 for l in row["legs"])
    assert row["order"]["initial_count_fp"] == "8.00"
    assert row["chosen_quote"]["created_ts"] and row["chosen_quote"]["no_contracts_fp"] == "8.0"
    assert "creator_id" not in row["chosen_quote"]
    assert row["fills"][0]["created_time"] == FILL["created_time"]
    for f in ("ts_pt", "placer", "side_ask", "model_floor", "target_multiple", "slate_date", "protected_picks"):
        assert f in row, f
    assert row["placer"] == "tests/test_place_combo_bp59_logging.py"
    assert row["fill_fair_floor"] == pytest.approx(0.85)
    assert row["fill_fair_override"] is False
    gets = [p for m, p, _ in client.calls if m == "GET"]
    assert any("/portfolio/orders?ticker=KXMVE-TEST" in p for p in gets)


def test_stub_not_written_when_order_id_unrecoverable(tmp_path):
    res, out, _ = _run(tmp_path, _stub_row(), [(200, {}), (200, {})])
    assert res.placed is True
    assert not out.exists()
    assert any("combo row NOT appended" in n for n in res.notes)
    led = [json.loads(x) for x in (tmp_path / "ref.jsonl").read_text().splitlines()]
    assert any("combo_fill_row_incomplete_not_written" in r["reason"] for r in led)


def test_append_combo_row_refuses_prefill_stub(tmp_path):
    out = tmp_path / "combos.jsonl"
    with pytest.raises(ComboRowRefusal, match="pre-fill stub"):
        append_combo_row(_stub_row(), path=out, ledger_path=tmp_path / "ref.jsonl")
    assert not out.exists()
    row = dict(_stub_row(), order_id="o1")  # order_id but still no legs
    with pytest.raises(ComboRowRefusal, match="missing_or_empty_legs"):
        append_combo_row(row, path=out, ledger_path=tmp_path / "ref.jsonl")
    assert not out.exists()


def test_append_combo_row_allows_non_fill_events_and_complete_fills(tmp_path):
    out = tmp_path / "combos.jsonl"
    append_combo_row({"event": "settlement", "ticker": "KXMVE-A"}, path=out)
    append_combo_row({"event": "combo_fill", "ticker": "KXMVE-B", "order_id": "o", "legs": [{"ticker": "x"}]},
                     path=out)
    assert len(out.read_text().splitlines()) == 2


def test_build_row_logs_fill_fair_override_reason():
    row = build_combo_fill_row(_stub_row(), legs=[_leg(1), _leg(2)], ticket_id="LIVE", placer="p",
                               chosen_quote=_quote("r", 0.64, 8.0), order=ORDER, fills=[FILL],
                               fill_fair_ratio=0.62, fill_fair_floor=0.50, owner_requested=True)
    assert row["fill_fair_override"] is True
    assert "owner_requested=True" in row["override_reason"] and "0.50" in row["override_reason"]
    assert row["order_id"] == "ord-123"
    strict = build_combo_fill_row(_stub_row(), legs=[_leg(1)], ticket_id="LIVE", placer="p",
                                  order=ORDER, fill_fair_floor=0.85)
    assert strict["fill_fair_override"] is False and "override_reason" not in strict


def test_build_row_does_not_overwrite_caller_fields():
    src = dict(_stub_row(), order_id="caller", legs=[{"ticker": "a", "side_ask": 0.9}], placer="caller")
    row = build_combo_fill_row(src, legs=[_leg(1)], ticket_id="LIVE", placer="other", order=ORDER)
    assert row["order_id"] == "caller" and row["placer"] == "caller" and len(row["legs"]) == 1


# ------------------------------------------------ BP-63 amounts + under_target

WAVE2_FILL = {
    "order_id": "ord-w2", "fill_id": "f-w2", "created_time": "2026-12-25T18:55:47Z",
    "count_fp": "176.47", "outcome_side": "yes", "side": "yes",
    "yes_price_dollars": "0.0079", "no_price_dollars": "0.9921", "fee_cost": "0.096887",
}


def test_bp63_build_row_populates_amounts_from_fills_and_flags_under_target():
    src = dict(_stub_row(), ticket_id="D25A_250", target_multiple=250)
    src.pop("stake")
    row = build_combo_fill_row(src, legs=[_leg(1), _leg(2)], ticket_id="D25A_250", placer="p",
                               chosen_quote=_quote("r", 0.64, 8.0), order=ORDER, fills=[WAVE2_FILL])
    assert row["contracts"] == pytest.approx(176.47)
    assert row["all_in"] == pytest.approx(1.491, abs=1e-4)
    assert row["allin"] == pytest.approx(1.491, abs=1e-4)
    assert row["stake"] == pytest.approx(1.491, abs=1e-4)
    assert row["payout"] == pytest.approx(176.47)
    assert row["filled_mult"] == pytest.approx(176.47 / 1.491, rel=1e-3)
    assert row["under_target"] is True


def test_bp63_build_row_uses_result_amounts_when_fills_lack_prices_and_met_target():
    src = dict(_stub_row(), ticket_id="D25A_50", target_multiple=50)
    src.pop("stake")
    row = build_combo_fill_row(src, legs=[_leg(1)], ticket_id="D25A_50", placer="p",
                               order=ORDER, fills=[FILL], contracts=107.91, all_in=1.4998)
    assert row["contracts"] == pytest.approx(107.91)
    assert row["all_in"] == pytest.approx(1.4998)
    assert row["stake"] == pytest.approx(1.4998)
    assert row["payout"] == pytest.approx(107.91)
    assert row["filled_mult"] == pytest.approx(107.91 / 1.4998, rel=1e-3)
    assert row["under_target"] is False


def test_bp63_under_target_uses_logged_filled_mult_and_keeps_caller_amounts():
    src = dict(_stub_row(), ticket_id="D25_50", target_multiple=50, filled_mult=2.5682,
               stake=1.4991, all_in=1.4991, contracts=3.85, payout=3.85)
    row = build_combo_fill_row(src, legs=[_leg(1)], ticket_id="D25_50", placer="p",
                               order=ORDER, fills=[WAVE2_FILL], contracts=99, all_in=9)
    assert row["stake"] == 1.4991 and row["contracts"] == 3.85 and row["filled_mult"] == 2.5682
    assert row["under_target"] is True


def test_bp63_live_fill_row_logs_amounts(tmp_path):
    stub = _stub_row()
    stub.pop("stake")
    res, out, _ = _run(tmp_path, stub, [(200, {"orders": [ORDER]}), (200, {"fills": [FILL]})])
    assert res.placed is True, (res.reasons, res.notes)
    row = json.loads(out.read_text().splitlines()[0])
    for f in ("stake", "all_in", "allin", "contracts", "payout"):
        assert isinstance(row.get(f), (int, float)) and row[f] > 0, (f, row.get(f))
    assert row["contracts"] == pytest.approx(res.contracts)
    assert row["all_in"] == pytest.approx(res.all_in)
    assert row["under_target"] is bool(row["filled_mult"] < row["target_multiple"])


# ------------------------------------------------ BP-64 min-multiple abort guard
from scripts.place_combo import combo_all_in


def _bp64_legs(n, ask=0.85, p=0.95):
    # distinct games so no same-game stacking concerns
    return [dict(_leg(i, p=p, ask=ask), game=f"G{i}", team=f"T{i}",
                 event=f"KXNBAREB-26DEC01G{i}", ticker=f"KXNBAREB-26DEC01G{i}-P{i}-10")
            for i in range(n)]


def _bp64_quote_for_mult(mult, all_in=1.5):
    """Quote whose implied filled multiple contracts / all_in is ~mult."""
    contracts = mult * all_in
    y = 1.0 / mult
    for _ in range(80):
        y *= all_in / combo_all_in(y, contracts)
    return _quote("rfq-live", y, contracts), contracts


def _bp64_run(tmp_path, n_legs, mult, target, **kw):
    legs = _bp64_legs(n_legs)
    posted = 1.0 / (0.85 ** n_legs)
    q, _ = _bp64_quote_for_mult(mult)
    row = dict(_stub_row(), ticket_id="BP64", target_multiple=target, posted_mult=posted,
               order_id="ord-123", legs=legs)
    args = dict(posted_mult=posted, combo_row=row, quote=q)
    args.update(kw)
    client = MockClient(responses=[(200, {"market_ticker": "KXMVE-TEST"}), (201, {"id": "rfq-live"}),
                                   (204, None), (200, {"orders": [ORDER]}), (200, {"fills": [FILL]})])
    out = tmp_path / "combos.jsonl"
    res = place_combo(
        legs, ticket_id="BP64", placer="tests/bp64", now=FRESH, alt_ladder_params=W1_PARAMS,
        our_rfq_id="rfq-live", ledger_path=tmp_path / "ref.jsonl", forecast_out={}, fresh_out=[],
        forecast_fetched_at=FC_AT, cash_before=10.0, combos_path=out, client=client, **args)
    return res, out


def test_bp64_257x_on_50x_refused_even_with_owner_and_best_effort(tmp_path):
    res, _ = _bp64_run(tmp_path, 24, 2.57, 50, owner_requested=True, best_effort_fill=True)
    assert res.allowed is False and res.placed is False
    assert "quote_far_below_target_multiple" in res.reasons, (res.reasons, res.notes)


def test_bp64_841x_on_1000x_refused(tmp_path):
    res, _ = _bp64_run(tmp_path, 40, 8.41, 1000, owner_requested=True, best_effort_fill=True)
    assert res.allowed is False
    assert "quote_far_below_target_multiple" in res.reasons, (res.reasons, res.notes)


def test_bp64_668x_on_50x_passes(tmp_path):
    res, _ = _bp64_run(tmp_path, 26, 66.8, 50)
    assert "quote_far_below_target_multiple" not in res.reasons, (res.reasons, res.notes)
    assert res.decision == "dry_run_accept", (res.reasons, res.notes)
    assert res.contracts / res.all_in == pytest.approx(66.8, rel=1e-3)


def test_bp64_187x_on_250x_passes(tmp_path):
    res, _ = _bp64_run(tmp_path, 33, 187.0, 250)
    assert 187.0 / 250.0 >= 0.50
    assert "quote_far_below_target_multiple" not in res.reasons, (res.reasons, res.notes)
    assert res.decision == "dry_run_accept", (res.reasons, res.notes)


def test_bp64_allow_under_target_without_reason_still_refused(tmp_path):
    for reason in (None, "", "   "):
        res, _ = _bp64_run(tmp_path, 24, 2.57, 50, allow_under_target=True,
                           under_target_override_reason=reason)
        assert res.allowed is False
        assert "quote_far_below_target_multiple" in res.reasons, (reason, res.reasons)
    res, _ = _bp64_run(tmp_path, 24, 2.57, 50, allow_under_target=False,
                       under_target_override_reason="Blaine said so")
    assert "quote_far_below_target_multiple" in res.reasons


def test_bp64_explicit_override_with_reason_passes_and_logs(tmp_path):
    # 187x on a 1000x target is below 0.50 x 1000 = 500x, but otherwise a clean quote (see 187x/250x above).
    res, out = _bp64_run(tmp_path, 33, 187.0, 1000, allow_under_target=True,
                         under_target_override_reason="Blaine approved 2.57x explicitly",
                         live=True, dry_run=False, receipt_schema_gate=False)
    assert res.placed is True, (res.reasons, res.notes)
    assert any("under_target_override" in n and "Blaine approved 2.57x explicitly" in n for n in res.notes)
    row = json.loads(out.read_text().splitlines()[0])
    assert row["under_target_override"] is True
    assert row["under_target_override_reason"] == "Blaine approved 2.57x explicitly"
    assert row["under_target"] is True


def test_bp64_guard_inactive_below_25x_target(tmp_path):
    res, _ = _bp64_run(tmp_path, 6, 2.0, 20)
    assert "quote_far_below_target_multiple" not in res.reasons, res.reasons


def test_bp64_build_row_populates_p_cal_fill_multiple_fill_over_fair():
    legs = [dict(_leg(1), cal_p=0.91), dict(_leg(2), p_cal=0.88), dict(_leg(3), cal_p=0.80, p_cal=0.93)]
    src = dict(_stub_row(), ticket_id="D25A_50", target_multiple=50, fill_to_fair=0.9)
    src.pop("stake")
    row = build_combo_fill_row(src, legs=legs, ticket_id="D25A_50", placer="p", order=ORDER,
                               fills=[FILL], contracts=107.91, all_in=1.4998)
    assert row["legs"][0]["p_cal"] == 0.91 and row["legs"][0]["cal_p"] == 0.91
    assert row["legs"][1]["cal_p"] == 0.88 and row["legs"][1]["p_cal"] == 0.88
    assert row["legs"][2]["p_cal"] == 0.93 and row["legs"][2]["cal_p"] == 0.80  # never overwritten
    assert row["fill_multiple"] == row["filled_mult"] == pytest.approx(107.91 / 1.4998, rel=1e-3)
    assert row["fill_over_fair"] == row["fill_to_fair"] == 0.9
    assert legs[0].get("p_cal") is None  # caller's legs not mutated


def test_bp64_live_fill_row_logs_aliases(tmp_path):
    stub = _stub_row()
    res, out, _ = _run(tmp_path, stub, [(200, {"orders": [ORDER]}), (200, {"fills": [FILL]})])
    assert res.placed is True, (res.reasons, res.notes)
    row = json.loads(out.read_text().splitlines()[0])
    assert row["fill_multiple"] == row["filled_mult"]
    assert "fill_over_fair" in row and row["fill_over_fair"] == row["fill_to_fair"]
    assert all("p_cal" in l and "cal_p" in l for l in row["legs"])
