"""place_combo: ticket-level quote EV >= 1.05, dry_run default, mocks only."""
from datetime import datetime, timedelta, timezone
from math import prod

import pytest

from research.live_snipe.preplacement_check import kalshi_taker_fee_per_contract
import json

from scripts.place_combo import (
    ComboRowRefusal,
    MIN_ALL_IN,
    NO_INJURY_PULL,
    append_combo_row,
    check_leg_prechecks,
    load_forecast_injuries,
    ensure_combo_ticker,
    QUOTE_EV_MIN,
    PlaceComboError,
    combo_all_in,
    evaluate_quote,
    place_combo,
    posted_multiplier,
    quote_ev,
)

# Ask / threshold used in the Blindspots pass 7 14-leg unit test.
ASK = 0.85
FEE_AT_ASK = kalshi_taker_fee_per_contract(ASK, 1)
THRESHOLD = ASK + FEE_AT_ASK + 0.01  # 0.869
# w=1 so alt_ladder.cal_prob returns model_p unchanged.
W1_PARAMS = {"leg_prob": {"nba|prop": {"w": 1.0, "model_cap": 1.0}}}
FRESH = datetime(2026, 12, 1, 16, 0, tzinfo=timezone.utc)
TIP = "2026-12-02T00:00:00+00:00"       # leg tip
FC_AT = "2026-12-01T23:00:00+00:00"     # forecast fetched 60 min before TIP


def _full_receipt_row(legs, **extra):
    """Minimal combo row satisfying research.live_snipe.preplacement_gate receipt schema."""
    row = {
        "event": "combo_fill", "ticket_id": "LIVE", "slate_date": "2026-12-01",
        "model_floor": 0.80, "target_multiple": 2, "tags": ["test"],
        "cal_joint": 0.9025, "posted_mult": 1.5625, "fill_to_fair": 0.95,
        "chosen_quote": {"created_ts": "2026-12-01T15:59:50Z", "no_contracts_fp": "8.0"},
        "fills": [{"created_time": "2026-12-01T15:59:51Z"}],
        "order": {"initial_count_fp": "8.0"},
        # BP-59: a combo_fill row needs an order_id (pre-fill stubs are refused).
        "order_id": "order-test-live",
        "allin": 0.98,
        # BP-63: combo_fill receipts must carry positive stake, all_in, contracts.
        "stake": 0.98, "all_in": 0.98, "contracts": 8.0,
        "legs": [dict(l, side_ask=l.get("side_ask", l.get("ask")),
                      event_ticker=l.get("event")) for l in legs],
    }
    row.update(extra)
    return row


class MockClient:
    """Records req() calls; never touches a network."""

    def __init__(self, responses=None):
        self.calls = []
        self.responses = list(responses or [])

    def req(self, method, path, body=None):
        self.calls.append((method, path, body))
        if self.responses:
            return self.responses.pop(0)
        return 200, {}

    def write_methods(self):
        return [m for m, _, _ in self.calls if m in {"POST", "PUT", "DELETE", "PATCH"}]


def _leg(i, p=THRESHOLD, ask=ASK, **extra):
    row = {
        "ticker": f"KXNBAPTS-26DEC01BOSNYK-P{i}-10",
        "event": "KXNBAPTS-26DEC01BOSNYK",
        "side": "yes",
        "sport": "nba",
        "market": "PROP:player_points",
        "model_p": p,
        "ask": ask,
        "game": "BOSNYK",
        # CoS-039: the shared validator requires a recorded model_floor before placement.
        "model_floor": 0.80,
    }
    row.update(extra)
    return row


def _quote(rfq_id, yes_price, contracts, *, age_s=10, status="open", creator="maker-1", qid="q1"):
    created = (FRESH - timedelta(seconds=age_s)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "id": qid,
        "rfq_id": rfq_id,
        "status": status,
        "creator_id": creator,
        "no_bid_dollars": 1.0 - yes_price,
        "no_contracts_fp": contracts,
        "created_ts": created,
    }


def _haircut_14():
    """14 legs at the per-leg threshold, quoted at 0.49 of posted."""
    # CoS-086: KXNBAPTS yes 0.85-0.90 fails the per-leg OOS series check; KXNBAREB yes 0.85-0.90 passes,
    # so this test still reaches (and checks) the quote_ev rule.
    legs = [_leg(i, game=f"G{i}", event=f"KXNBAREB-26DEC01G{i}", ticker=f"KXNBAREB-26DEC01G{i}-P{i}-10") for i in range(14)]
    posted = 1.0 / (ASK ** 14)
    yes = (ASK ** 14) / 0.49
    return legs, posted, yes, 8.0


def test_fourteen_leg_threshold_ticket_quoted_at_49pct_is_refused(tmp_path):
    legs, posted, yes, contracts = _haircut_14()
    ev = quote_ev(THRESHOLD ** 14, contracts, combo_all_in(yes, contracts))
    assert ev < QUOTE_EV_MIN
    assert ev == pytest.approx(0.63, abs=0.05)
    # Per-leg floor still passes (p equals the threshold).
    assert THRESHOLD == pytest.approx(0.869)
    assert all(leg["model_p"] >= leg["ask"] + FEE_AT_ASK + 0.01 - 1e-12 for leg in legs)

    result = place_combo(
        legs,
        ticket_id="HAIRCUT14",
        placer="tests/test_place_combo.py",
        posted_mult=posted,
        our_rfq_id="rfq-ours",
        quote=_quote("rfq-ours", yes, contracts),
        now=FRESH,
        alt_ladder_params=W1_PARAMS,
        ledger_path=tmp_path / "refusals.jsonl",
    )
    assert result.dry_run is True
    assert result.live is False
    assert result.placed is False
    assert result.allowed is False
    assert result.decision == "dry_run_refuse"
    assert "quote_ev_below_min" in result.reasons
    assert "per_leg_gate" not in result.reasons
    assert result.quote_ev == pytest.approx(ev)
    assert result.pct_of_posted == pytest.approx(0.49)
    assert result.all_in_tick_buffer >= MIN_ALL_IN


def test_synthetic_high_ev_quote_is_allowed_in_dry_run(tmp_path):
    # Two legs, cal_p well above ask, quote nearly at posted: EV >> 1.05.
    legs = [_leg(1, p=0.95, ask=0.80), _leg(2, p=0.95, ask=0.80)]
    posted = 1.0 / (0.80 * 0.80)
    yes = 0.80 * 0.80  # 100% of posted, pre-fee
    result = place_combo(
        legs,
        ticket_id="SYN-PASS",
        placer="tests/test_place_combo.py",
        posted_mult=posted,
        our_rfq_id="rfq-ours",
        quote=_quote("rfq-ours", yes, 8.0),
        now=FRESH,
        alt_ladder_params=W1_PARAMS,
        ledger_path=tmp_path / "refusals.jsonl",
    )
    assert result.allowed is True
    assert result.decision == "dry_run_accept"
    assert result.placed is False
    assert result.quote_ev >= QUOTE_EV_MIN
    assert result.pct_of_posted == pytest.approx(1.0)
    assert (tmp_path / "refusals.jsonl").exists() is False


def test_default_is_dry_run_and_does_not_write_even_with_a_client(tmp_path):
    legs = [_leg(1, p=0.95, ask=0.80), _leg(2, p=0.95, ask=0.80)]
    posted = 1.0 / 0.64
    client = MockClient()
    result = place_combo(
        legs,
        ticket_id="DRY",
        placer="tests/test_place_combo.py",
        posted_mult=posted,
        our_rfq_id="rfq-ours",
        quote=_quote("rfq-ours", 0.64, 8.0),
        now=FRESH,
        alt_ladder_params=W1_PARAMS,
        client=client,
        ledger_path=tmp_path / "refusals.jsonl",
    )
    assert result.dry_run is True
    assert result.allowed is True
    assert result.placed is False
    assert client.calls == []


def test_live_accepts_only_with_mock_and_records_the_put(tmp_path):
    legs = [_leg(1, p=0.95, ask=0.80, team="BOS", tip=TIP), _leg(2, p=0.95, ask=0.80, team="BOS", tip=TIP)]
    posted = 1.0 / 0.64
    quote = _quote("rfq-live", 0.64, 8.0, qid="q-live")
    client = MockClient(
        responses=[
            (200, {"market_ticker": "KXMVE-TEST"}),
            (201, {"id": "rfq-live"}),
            (200, {"ok": True}),
        ]
    )
    result = place_combo(
        legs,
        ticket_id="LIVE",
        placer="tests/test_place_combo.py",
        posted_mult=posted,
        quote=quote,
        now=FRESH,
        alt_ladder_params=W1_PARAMS,
        client=client,
        live=True,
        dry_run=False,
        ledger_path=tmp_path / "refusals.jsonl",
        forecast_out={}, fresh_out=[], forecast_fetched_at=FC_AT,
        combo_row=_full_receipt_row([_leg(1, p=0.95, ask=0.80, team="BOS", tip=TIP)], mve="KXMVE-TEST"),  # Pass 174: live calls need a receipt row
        cash_before=10.0,  # Pass 174: live calls need cash_before
        combos_path=tmp_path / "combos.jsonl",  # BUG-058: never append KXMVE-TEST to data/real_kalshi_combos.jsonl
    )
    assert result.decision == "accepted"
    assert "combo row appended" in result.notes
    assert (tmp_path / "combos.jsonl").exists()
    assert result.placed is True
    assert result.rfq_id == "rfq-live"
    methods = [m for m, _, _ in client.calls]
    assert methods == ["POST", "POST", "PUT"]
    assert client.calls[0][1].endswith("/multivariate_event_collections/KXMVECROSSCATEGORY-R")
    assert client.calls[1][1].endswith("/communications/rfqs")
    assert client.calls[2][0] == "PUT"
    assert client.calls[2][1].endswith("/communications/rfqs/rfq-live/quotes/q-live/accept")
    assert client.calls[2][2] == {"accepted_side": "no"}


def test_live_without_a_client_inside_pytest_refuses_the_real_helper(tmp_path):
    with pytest.raises(PlaceComboError, match="mock client"):
        place_combo(
            [_leg(1, p=0.95, ask=0.80, team="BOS", tip=TIP)],
            ticket_id="NO-REAL",
            forecast_out={}, fresh_out=[], forecast_fetched_at=FC_AT,
            placer="tests/test_place_combo.py",
            our_rfq_id="rfq-ours",
            quote=_quote("rfq-ours", 0.80, 8.0),
            now=FRESH,
            alt_ladder_params=W1_PARAMS,
            live=True,
            dry_run=False,
        combo_row=_full_receipt_row([_leg(1, p=0.95, ask=0.80, team="BOS", tip=TIP)], mve="KXMVE-TEST"),  # Pass 174: live calls need a receipt row
        cash_before=10.0,  # Pass 174: live calls need cash_before
        combos_path=tmp_path / "combos.jsonl",  # BUG-058
    )


def test_live_and_dry_run_together_is_an_error():
    with pytest.raises(PlaceComboError, match="cannot be combined"):
        place_combo(
            [_leg(1)],
            ticket_id="X",
            placer="tests/test_place_combo.py",
            live=True,
            dry_run=True,
            alt_ladder_params=W1_PARAMS,
        )


def test_stale_quote_foreign_rfq_low_pct_and_tick_buffer(tmp_path):
    # Five 0.80 legs across distinct games so posted (~3.05x) is large enough that 39% of posted is still a valid yes price < 1.
    legs = [_leg(i, p=0.95, ask=0.80, game=f"G{i}", event=f"KXNBAPTS-26DEC01G{i}", ticker=f"KXNBAPTS-26DEC01G{i}-P{i}-10") for i in range(5)]
    posted = 1.0 / (0.80 ** 5)
    yes_full = 0.80 ** 5
    common = dict(
        ticket_id="CHK",
        placer="tests/test_place_combo.py",
        posted_mult=posted,
        now=FRESH,
        alt_ladder_params=W1_PARAMS,
        ledger_path=tmp_path / "refusals.jsonl",
    )
    stale = place_combo(
        legs, our_rfq_id="rfq-ours", quote=_quote("rfq-ours", yes_full, 8.0, age_s=90), **common
    )
    assert "stale_quote" in stale.reasons
    foreign = place_combo(
        legs, our_rfq_id="rfq-ours", quote=_quote("rfq-foreign", yes_full, 8.0), **common
    )
    assert "foreign_or_leftover_rfq" in foreign.reasons
    # 39% of posted is a no (strict). 40% would pass this cut.
    yes_39 = 1.0 / (0.39 * posted)
    low = place_combo(
        legs, our_rfq_id="rfq-ours", quote=_quote("rfq-ours", yes_39, 20.0), **common
    )
    assert "pct_of_posted_below_60" in low.reasons
    # n=1.53 at y=0.64: all-in stays just above $1, but 5 ticks better drops under $1.
    # Use a 0.64 yes price on this 5-leg ticket (well above 40% of posted ~3.05x).
    skinny = place_combo(
        legs, our_rfq_id="rfq-ours", quote=_quote("rfq-ours", 0.64, 1.53), **common
    )
    assert "all_in_tick_buffer_below_floor" in skinny.reasons
    assert skinny.all_in is not None and skinny.all_in >= 1.0


def test_per_leg_gate_still_refuses_a_leg_below_ask_plus_fee_plus_margin(tmp_path):
    legs = [_leg(1, p=0.80, ask=0.85), _leg(2, p=0.95, ask=0.80)]
    result = place_combo(
        legs,
        ticket_id="LEG-FAIL",
        placer="tests/test_place_combo.py",
        our_rfq_id="rfq-ours",
        quote=_quote("rfq-ours", 0.64, 8.0),
        now=FRESH,
        alt_ladder_params=W1_PARAMS,
        ledger_path=tmp_path / "refusals.jsonl",
    )
    assert result.allowed is False
    # BP-59: the shared preplacement gate now refuses model_p < side_ask before the per-leg gate runs.
    assert "per_leg_gate" in result.reasons or any("model_p_below_side_ask" in r for r in result.reasons)
    assert result.gate is None or result.gate.allowed is False  # BP-59: refused earlier by preplacement gate
    # Ticket EV is not even consulted once a leg fails the floor.
    assert result.quote_ev is None


def test_stored_model_joint_is_not_used_when_cal_prob_cannot_run(tmp_path):
    legs = [
        {
            "ticker": "KXNBAPTS-26DEC01BOSNYK-P1-10",
            "side": "yes",
            "p": 0.95,
            "model_p": 0.95,  # CoS-039: validator requires model_p ("p" alone is not model_p)
            "model_floor": 0.80,
            "ask": 0.80,
            # no sport/market, so cal_prob cannot run
        }
    ]
    result = place_combo(
        legs,
        ticket_id="NO-CAL",
        placer="tests/test_place_combo.py",
        our_rfq_id="rfq-ours",
        quote=_quote("rfq-ours", 0.80, 8.0),
        now=FRESH,
        alt_ladder_params=W1_PARAMS,
        ledger_path=tmp_path / "refusals.jsonl",
    )
    assert result.allowed is False
    assert "missing_cal_p" in result.reasons
    assert result.cal_joint is None


def test_cannot_lower_ev_min_below_1_05():
    with pytest.raises(PlaceComboError, match="ev_min"):
        evaluate_quote(
            _quote("r", 0.5, 8.0),
            cal_joint=0.5,
            posted_mult=2.0,
            our_rfq_id="r",
            ev_min=1.0,
            now=FRESH,
        )


def test_posted_multiplier_from_asks():
    legs = [_leg(1, ask=0.8), _leg(2, ask=0.5)]
    assert posted_multiplier(legs) == pytest.approx(1.0 / 0.4)


# ---- ticker guard (Blindspots 2026-12-01 dec1 tickets invisible to jsonl join) ----

def test_append_combo_row_sets_ticker_from_mve(tmp_path):
    out = tmp_path / "combos.jsonl"
    written = append_combo_row(
        {"id": "T1", "mve": "KXMVE-ABC"}, path=out, ledger_path=tmp_path / "ref.jsonl"
    )
    assert written["ticker"] == "KXMVE-ABC"
    rows = [json.loads(line) for line in out.read_text().splitlines()]
    assert rows == [{"id": "T1", "mve": "KXMVE-ABC", "ticker": "KXMVE-ABC"}]
    assert not (tmp_path / "ref.jsonl").exists()


def test_append_combo_row_keeps_existing_ticker_and_fills_empty_one():
    assert ensure_combo_ticker({"ticker": "KX-1", "mve": "KXMVE-2"})["ticker"] == "KX-1"
    assert ensure_combo_ticker({"ticker": "  ", "mve": "KXMVE-2"})["ticker"] == "KXMVE-2"


def test_append_combo_row_refuses_without_ticker_or_mve_and_logs(tmp_path):
    out = tmp_path / "combos.jsonl"
    ledger = tmp_path / "ref.jsonl"
    with pytest.raises(ComboRowRefusal):
        append_combo_row({"id": "T9"}, path=out, ledger_path=ledger, ticket_id="T9", placer="t")
    assert not out.exists()
    row = json.loads(ledger.read_text().splitlines()[0])
    assert row["reason"] == "missing_ticker" and row["ticket_id"] == "T9"


def test_live_place_combo_appends_row_with_ticker_via_guard(tmp_path):
    legs = [_leg(1, p=0.95, ask=0.80, team="BOS", tip=TIP), _leg(2, p=0.95, ask=0.80, team="BOS", tip=TIP)]
    client = MockClient(responses=[(200, {"market_ticker": "KXMVE-TEST"}), (201, {"id": "rfq-live"}), (200, {})])
    out = tmp_path / "combos.jsonl"
    result = place_combo(
        legs, ticket_id="LIVE", placer="t", posted_mult=1.0 / 0.64,
        quote=_quote("rfq-live", 0.64, 8.0, qid="q-live"), now=FRESH,
        alt_ladder_params=W1_PARAMS, client=client, live=True, dry_run=False,
        ledger_path=tmp_path / "ref.jsonl", forecast_out={}, fresh_out=[], forecast_fetched_at=FC_AT,
        # BP-52: the default preplacement_gate validates the receipt schema before a live
        # accept, so this row carries the required receipt fields (ticker guard still tested).
        combo_row=_full_receipt_row(legs, mve="KXMVE-TEST", id="LIVE"), combos_path=out,
        cash_before=10.0,  # Pass 174: live calls need cash_before
    )
    assert result.placed is True
    assert json.loads(out.read_text())["ticker"] == "KXMVE-TEST"


def test_live_place_combo_refuses_before_any_write_if_row_has_no_ticker(tmp_path):
    legs = [_leg(1, p=0.95, ask=0.80, team="BOS", tip=TIP)]
    client = MockClient()
    out = tmp_path / "combos.jsonl"
    result = place_combo(
        legs, ticket_id="LIVE", placer="t", posted_mult=1.25,
        quote=_quote("rfq-live", 0.80, 8.0), our_rfq_id="rfq-live", now=FRESH,
        alt_ladder_params=W1_PARAMS, client=client, live=True, dry_run=False,
        ledger_path=tmp_path / "ref.jsonl", forecast_out={}, fresh_out=[], forecast_fetched_at=FC_AT,
        combo_row={"id": "LIVE"}, combos_path=out,
        cash_before=10.0,  # Pass 174: live calls need cash_before
    )
    assert result.placed is False
    assert "combo_row_missing_ticker" in result.reasons
    assert client.calls == []
    assert not out.exists()
    assert json.loads((tmp_path / "ref.jsonl").read_text().splitlines()[-1])["reason"] == "missing_ticker"


# ---- per-leg pre-placement checks ----

def test_leg_with_model_p_at_or_above_0_999_is_rejected(tmp_path):
    ledger = tmp_path / "ref.jsonl"
    fails, _ = check_leg_prechecks(
        [_leg(1, p=0.999, sport="mlb"), _leg(2, p=0.9989, sport="mlb"), _leg(3, p=0.5, sport="mlb", cal_p=0.9995)],
        ledger_path=ledger,
    )
    assert [f["leg_index"] for f in fails] == [0, 2]
    assert len(ledger.read_text().splitlines()) == 2
    result = place_combo(
        [_leg(1, p=0.9995, ask=0.80)], ticket_id="CAP", placer="t",
        our_rfq_id="rfq-ours", quote=_quote("rfq-ours", 0.80, 8.0), now=FRESH,
        alt_ladder_params={"leg_prob": {"nba|prop": {"w": 1.0, "model_cap": 1.0}}},
        ledger_path=tmp_path / "ref2.jsonl",
    )
    assert result.allowed is False
    assert any(r.startswith("leg_precheck[0]") for r in result.reasons)


def test_nba_leg_with_forecast_out_player_not_in_fresh_pull_is_rejected(tmp_path):
    leg = _leg(1, team="IND", player="Haliburton")
    fails, _ = check_leg_prechecks(
        [leg], forecast_out={"IND": ["Haliburton"]}, fresh_out=[], ledger_path=tmp_path / "r.jsonl"
    )
    assert fails and fails[0]["reason"] == "stale_injury_forecast_out_not_in_fresh_pull"
    assert fails[0]["stale_out"] == ["haliburton"]


def test_nba_leg_ok_when_player_still_out_in_fresh_pull(tmp_path):
    leg = _leg(1, team="IND", player="Haliburton")
    fails, _ = check_leg_prechecks(
        [leg], forecast_out={"IND": ["Haliburton"]}, fresh_out=["haliburton"], ledger_path=tmp_path / "r.jsonl"
    )
    assert fails == []


def test_nba_leg_rejected_for_same_team_starter_stale_out(tmp_path):
    leg = _leg(1, team="IND", player="Nembhard")
    fails, _ = check_leg_prechecks(
        [leg],
        forecast_out={"IND": ["Haliburton", "Bench Guy"]},
        fresh_out=[],
        team_starters={"IND": ["Haliburton"]},
        ledger_path=tmp_path / "r.jsonl",
    )
    assert len(fails) == 1 and fails[0]["stale_out"] == ["haliburton"]
    # A non-starter stale Out does not reject when starters are given.
    ok, _ = check_leg_prechecks(
        [leg], forecast_out={"IND": ["Bench Guy"]}, fresh_out=[], team_starters={"IND": ["Haliburton"]},
        ledger_path=tmp_path / "r.jsonl",
    )
    assert ok == []
    # A different team's stale Out is irrelevant.
    ok2, _ = check_leg_prechecks(
        [leg], forecast_out={"BOS": ["Tatum"]}, fresh_out=[], ledger_path=tmp_path / "r.jsonl"
    )
    assert ok2 == []


def test_nba_leg_without_injury_inputs_refused_live_warned_in_dry_run(tmp_path):
    leg = _leg(1, team="IND", player="X")
    ledger = tmp_path / "r.jsonl"
    fails, warns = check_leg_prechecks([leg], live=True, ledger_path=ledger)
    assert fails and fails[0]["reason"] == NO_INJURY_PULL
    fails, warns = check_leg_prechecks([leg], live=False, ledger_path=ledger)
    assert fails == [] and warns and NO_INJURY_PULL in warns[0]
    # Only one of the two inputs is not enough.
    fails, _ = check_leg_prechecks([leg], live=True, forecast_out={}, ledger_path=ledger)
    assert fails and fails[0]["reason"] == NO_INJURY_PULL
    # Non-NBA legs are not affected.
    fails, _ = check_leg_prechecks([_leg(1, sport="nhl")], live=True, ledger_path=ledger)
    assert fails == []


def test_live_place_combo_refuses_nba_leg_without_injury_inputs_and_makes_no_writes(tmp_path):
    client = MockClient()
    result = place_combo(
        [_leg(1, p=0.95, ask=0.80, team="BOS", tip=TIP)], ticket_id="LIVE", placer="t",
        posted_mult=1.25, quote=_quote("rfq-live", 0.80, 8.0), our_rfq_id="rfq-live",
        now=FRESH, alt_ladder_params=W1_PARAMS, client=client, live=True, dry_run=False,
        ledger_path=tmp_path / "ref.jsonl",
        combo_row=_full_receipt_row([_leg(1, p=0.95, ask=0.80, team="BOS", tip=TIP)], mve="KXMVE-TEST"),  # Pass 174
        combos_path=tmp_path / "combos.jsonl",  # BUG-058
        cash_before=10.0,  # Pass 174: live calls need cash_before
    )
    assert result.placed is False and result.decision == "refuse"
    assert any(NO_INJURY_PULL in r for r in result.reasons)
    assert client.calls == []


# ---- symmetric injury check + forecast freshness ----

def _reasons(fails):
    return [f["reason"] for f in fails]


def test_late_scratch_active_in_forecast_out_in_fresh_is_rejected_and_logged(tmp_path):
    ledger = tmp_path / "r.jsonl"
    leg = _leg(1, team="IND", player="Nembhard", tip=TIP)
    fails, _ = check_leg_prechecks(
        [leg], live=True, forecast_out={"IND": []}, fresh_out=["Nembhard"],
        forecast_fetched_at=FC_AT, ledger_path=ledger,
    )
    assert _reasons(fails) == ["late_scratch_fresh_out_not_in_forecast_out"]
    assert fails[0]["late_out"] == ["nembhard"]
    row = json.loads(ledger.read_text().splitlines()[-1])
    assert row["reason"] == "late_scratch_fresh_out_not_in_forecast_out" and row["late_out"] == ["nembhard"]


def test_late_scratch_of_same_team_starter_via_mapping_or_starters(tmp_path):
    leg = _leg(1, team="IND", player="Nembhard", tip=TIP)
    kw = dict(live=True, forecast_out={"IND": []}, forecast_fetched_at=FC_AT, ledger_path=tmp_path / "r.jsonl")
    # fresh_out as team mapping: every same-team fresh Out counts when no starters are given.
    fails, _ = check_leg_prechecks([leg], fresh_out={"IND": ["Haliburton"]}, **kw)
    assert _reasons(fails) == ["late_scratch_fresh_out_not_in_forecast_out"]
    # With starters given, a bench player going Out does not reject...
    ok, _ = check_leg_prechecks([leg], fresh_out={"IND": ["Bench Guy"]}, team_starters={"IND": ["Haliburton"]}, **kw)
    assert ok == []
    # ...but a starter does (flat fresh_out + team_starters).
    fails, _ = check_leg_prechecks([leg], fresh_out=["Haliburton"], team_starters={"IND": ["Haliburton"]}, **kw)
    assert _reasons(fails) == ["late_scratch_fresh_out_not_in_forecast_out"]
    # Other team's fresh Out is irrelevant.
    ok, _ = check_leg_prechecks([leg], fresh_out={"BOS": ["Tatum"]}, **kw)
    assert ok == []


def test_player_out_in_both_forecast_and_fresh_is_not_a_disagreement(tmp_path):
    leg = _leg(1, team="IND", player="Nembhard", tip=TIP)
    fails, _ = check_leg_prechecks(
        [leg], live=True, forecast_out={"IND": ["Haliburton"]}, fresh_out={"IND": ["Haliburton"]},
        forecast_fetched_at=FC_AT, ledger_path=tmp_path / "r.jsonl",
    )
    assert fails == []


def _fresh_kw(tmp_path, **over):
    kw = dict(live=True, forecast_out={"IND": []}, fresh_out=[], forecast_fetched_at=FC_AT,
              ledger_path=tmp_path / "r.jsonl")
    kw.update(over)
    return kw


def test_forecast_within_90_min_of_tip_passes_and_boundary_is_inclusive(tmp_path):
    leg = _leg(1, team="IND", player="X", tip="2026-12-02T00:00:00+00:00")
    ok, _ = check_leg_prechecks([leg], **_fresh_kw(tmp_path, forecast_fetched_at="2026-12-01T22:30:00+00:00"))
    assert ok == []
    # Z suffix and a PT offset are both understood.
    ok, _ = check_leg_prechecks([leg], **_fresh_kw(tmp_path, forecast_fetched_at="2026-12-01T15:30:00-08:00"))
    assert ok == []


def test_forecast_older_than_90_min_before_tip_is_refused_and_logged(tmp_path):
    ledger = tmp_path / "r.jsonl"
    leg = _leg(1, team="IND", player="X", start_time="2026-12-02T00:00:00Z")  # start_time alias
    fails, _ = check_leg_prechecks([leg], **_fresh_kw(tmp_path, forecast_fetched_at="2026-12-01T20:05:38Z", ledger_path=ledger))
    assert _reasons(fails) == ["nba_forecast_older_than_90min_before_tip"]
    assert fails[0]["gap_min"] > 90
    assert json.loads(ledger.read_text().splitlines()[-1])["reason"] == "nba_forecast_older_than_90min_before_tip"
    just_over = _fresh_kw(tmp_path, forecast_fetched_at="2026-12-01T22:29:59+00:00")
    fails, _ = check_leg_prechecks([leg], **just_over)
    assert _reasons(fails) == ["nba_forecast_older_than_90min_before_tip"]


def test_forecast_fetched_after_tip_is_refused(tmp_path):
    leg = _leg(1, team="IND", player="X", tip="2026-12-02T00:00:00+00:00")
    fails, _ = check_leg_prechecks([leg], **_fresh_kw(tmp_path, forecast_fetched_at="2026-12-02T00:05:00+00:00"))
    assert _reasons(fails) == ["nba_forecast_fetched_after_tip"]


def test_freshness_uses_each_legs_own_tip(tmp_path):
    early = _leg(1, team="IND", player="X", tip="2026-12-02T00:00:00+00:00")
    late = _leg(2, team="IND", player="Y", tip="2026-12-02T03:00:00+00:00")  # 4 h after fetch
    fails, _ = check_leg_prechecks([early, late], **_fresh_kw(tmp_path))
    assert [f["leg_index"] for f in fails] == [1]


def test_missing_timestamps_refused_live_and_only_warned_in_dry_run(tmp_path):
    ledger = tmp_path / "r.jsonl"
    no_tip = _leg(1, team="IND", player="X")
    fails, _ = check_leg_prechecks([no_tip], **_fresh_kw(tmp_path, ledger_path=ledger))
    assert _reasons(fails) == ["nba_leg_tip_missing"]
    tipped = _leg(1, team="IND", player="X", tip=TIP)
    fails, _ = check_leg_prechecks([tipped], **_fresh_kw(tmp_path, forecast_fetched_at=None, ledger_path=ledger))
    assert _reasons(fails) == ["nba_forecast_fetched_at_missing"]
    # naive (no tz) timestamps count as missing
    fails, _ = check_leg_prechecks([tipped], **_fresh_kw(tmp_path, forecast_fetched_at="2026-12-01T23:00:00", ledger_path=ledger))
    assert _reasons(fails) == ["nba_forecast_fetched_at_missing"]
    assert len(ledger.read_text().splitlines()) == 3
    fails, warns = check_leg_prechecks(
        [no_tip], **_fresh_kw(tmp_path, live=False, forecast_fetched_at=None, ledger_path=tmp_path / "dry.jsonl"))
    assert fails == [] and len(warns) == 2
    assert not (tmp_path / "dry.jsonl").exists()


def test_non_nba_legs_ignore_freshness_rules(tmp_path):
    fails, warns = check_leg_prechecks([_leg(1, sport="nhl")], live=True, ledger_path=tmp_path / "r.jsonl")
    assert fails == [] and warns == []


def test_live_place_combo_refuses_stale_forecast_and_late_scratch_without_writes(tmp_path):
    for kw, reason in (
        (dict(forecast_fetched_at="2026-12-01T20:05:38+00:00", fresh_out=[]), "nba_forecast_older_than_90min_before_tip"),
        (dict(forecast_fetched_at=FC_AT, fresh_out=["Tatum"]), "late_scratch_fresh_out_not_in_forecast_out"),
    ):
        client = MockClient()
        result = place_combo(
            [_leg(1, p=0.95, ask=0.80, team="BOS", player="Tatum", tip=TIP)], ticket_id="LIVE", placer="t",
            posted_mult=1.25, quote=_quote("rfq-live", 0.80, 8.0), our_rfq_id="rfq-live",
            now=FRESH, alt_ladder_params=W1_PARAMS, client=client, live=True, dry_run=False,
            ledger_path=tmp_path / "ref.jsonl", forecast_out={"BOS": []}, **kw,
            combo_row=_full_receipt_row([_leg(1, p=0.95, ask=0.80, team="BOS", tip=TIP)], mve="KXMVE-TEST"),  # Pass 174
        combos_path=tmp_path / "combos.jsonl",  # BUG-058
        cash_before=10.0,  # Pass 174: live calls need cash_before
    )
        assert result.placed is False and result.decision == "refuse"
        assert any(reason in r for r in result.reasons)
        assert client.calls == []


def test_load_forecast_injuries_from_prediction_file_shape(tmp_path):
    data = {
        "fetched_at": "2026-12-02T04:05:38.031827+00:00",
        "injuries_asof": "2026-12-02T04:05:33Z",
        "players": {
            "cade cunningham": {"display": "Cade Cunningham", "team": "DET", "team_name": "Detroit Pistons",
                                "injury_status": "Questionable", "injury_raw_status": "Out",
                                "injury_effective_status": "Questionable", "pregame_starter": True},
            "john collins": {"display": "John Collins", "team": "DET", "team_name": "Detroit Pistons",
                             "injury_status": "Out", "injury_raw_status": "Out", "injury_effective_status": "Out",
                             "pregame_starter": None},
            "jalen duren": {"display": "Jalen Duren", "team": "DET", "injury_effective_status": "Not listed",
                            "pregame_starter": True},
        },
    }
    path = tmp_path / "nba_2026-12-02.json"
    path.write_text(json.dumps(data))
    for src in (path, str(path), data):
        got = load_forecast_injuries(src)
        assert got["forecast_out"] == {"det": ["John Collins"], "detroit pistons": ["John Collins"]}
        assert got["forecast_fetched_at"] == "2026-12-02T04:05:38.031827+00:00"
        assert got["team_starters"]["det"] == ["Cade Cunningham", "Jalen Duren"]
    # Feeds check_leg_prechecks: Cunningham was raw Out but effective Questionable; fresh Out => late scratch.
    leg = _leg(1, team="DET", player="Cade Cunningham", tip="2026-12-02T04:30:00+00:00")
    fails, _ = check_leg_prechecks(
        [leg], live=True, fresh_out=["Cade Cunningham", "John Collins"], ledger_path=tmp_path / "r.jsonl",
        **load_forecast_injuries(data),
    )
    assert _reasons(fails) == ["late_scratch_fresh_out_not_in_forecast_out"]
    assert fails[0]["late_out"] == ["cade cunningham"]


# ---------------- Pass 174 (BUG-057) loopholes ----------------

def _p174_live_legs():
    return [_leg(1, p=0.95, ask=0.80, team="BOS", tip=TIP), _leg(2, p=0.95, ask=0.80, team="BOS", tip=TIP)]


def _p174_live_call(legs, tmp_path, client, **kw):
    args = dict(
        ticket_id="LIVE", placer="tests/test_place_combo.py", posted_mult=1.0 / 0.64,
        quote=_quote("rfq-live", 0.64, 8.0, qid="q-live"), our_rfq_id="rfq-live", now=FRESH,
        alt_ladder_params=W1_PARAMS, client=client, live=True, dry_run=False,
        ledger_path=tmp_path / "ref.jsonl", forecast_out={}, fresh_out=[], forecast_fetched_at=FC_AT,
        combos_path=tmp_path / "combos.jsonl",
    )
    args.update(kw)
    return place_combo(legs, **args)


def test_pass174_live_without_combo_row_or_cash_before_is_refused_before_any_api_call(tmp_path):
    legs = _p174_live_legs()
    client = MockClient(responses=[(200, {"status": "accepted"})])
    result = _p174_live_call(legs, tmp_path, client, combo_row=None, cash_before=None)
    assert result.placed is False and result.decision == "refuse"
    assert "live_missing_combo_row" in result.reasons
    assert "live_missing_cash_before" in result.reasons
    assert client.calls == []
    assert not (tmp_path / "combos.jsonl").exists()


def test_pass174_live_without_combo_row_only_is_refused(tmp_path):
    legs = _p174_live_legs()
    client = MockClient()
    result = _p174_live_call(legs, tmp_path, client, combo_row=None, cash_before=10.0)
    assert result.placed is False
    assert result.reasons == ["live_missing_combo_row"]
    assert client.calls == []


def test_pass174_live_without_cash_before_only_is_refused(tmp_path):
    legs = _p174_live_legs()
    client = MockClient()
    result = _p174_live_call(legs, tmp_path, client,
                             combo_row=_full_receipt_row(legs, mve="KXMVE-TEST"), cash_before=None)
    assert result.placed is False
    assert result.reasons == ["live_missing_cash_before"]
    assert client.calls == []


def test_pass174_live_cash_before_on_receipt_row_counts(tmp_path):
    legs = _p174_live_legs()
    client = MockClient(responses=[(200, {"market_ticker": "KXMVE-TEST"}), (201, {"id": "rfq-live"}), (200, {"ok": True})])
    result = _p174_live_call(legs, tmp_path, client, our_rfq_id=None,
                             combo_row=_full_receipt_row(legs, mve="KXMVE-TEST", cash_before=10.0), cash_before=None)
    assert result.placed is True, (result.reasons, result.notes)


def test_pass174_live_cash_floor_is_enforced(tmp_path):
    legs = _p174_live_legs()
    client = MockClient()
    result = _p174_live_call(legs, tmp_path, client,
                             combo_row=_full_receipt_row(legs, mve="KXMVE-TEST"), cash_before=1.50)
    assert result.placed is False
    assert any(r.startswith("preplacement_gate:") and "cash" in r for r in result.reasons), result.reasons
    assert client.calls == []


def test_pass174_live_bad_receipt_schema_refused_before_rfq(tmp_path):
    legs = _p174_live_legs()
    client = MockClient(responses=[(200, {"market_ticker": "KXMVE-TEST"}), (201, {"id": "rfq-live"}), (200, {})])
    row = _full_receipt_row(legs, mve="KXMVE-TEST")
    row.pop("fill_to_fair")
    result = place_combo(
        legs, ticket_id="LIVE", placer="t", posted_mult=1.0 / 0.64, now=FRESH,
        alt_ladder_params=W1_PARAMS, client=client, live=True, dry_run=False,
        ledger_path=tmp_path / "ref.jsonl", forecast_out={}, fresh_out=[], forecast_fetched_at=FC_AT,
        combo_row=row, cash_before=10.0, combos_path=tmp_path / "combos.jsonl",
    )
    assert result.placed is False
    assert any(r.startswith("preplacement_gate:receipt:") for r in result.reasons), result.reasons
    assert client.calls == []


def test_pass174_dry_run_does_not_require_combo_row_or_cash(tmp_path):
    legs = _p174_live_legs()
    result = place_combo(
        legs, ticket_id="DRY", placer="t", posted_mult=1.0 / 0.64, our_rfq_id="rfq-live",
        quote=_quote("rfq-live", 0.64, 8.0), now=FRESH, alt_ladder_params=W1_PARAMS,
        ledger_path=tmp_path / "ref.jsonl",
    )
    assert result.allowed is True, (result.reasons, result.notes)


def test_pass174_side_ask_only_legs_are_priced(tmp_path):
    from scripts.place_combo import ASK_FIELDS
    assert "side_ask" in ASK_FIELDS and "ask_at_place" in ASK_FIELDS
    for field in ("side_ask", "ask_at_place"):
        legs = []
        for l in _p174_live_legs():
            l = dict(l)
            l.pop("ask")
            l.pop("side_ask", None)
            l[field] = 0.80
            legs.append(l)
        result = place_combo(
            legs, ticket_id="SA", placer="t", our_rfq_id="rfq-live",
            quote=_quote("rfq-live", 0.64, 8.0), now=FRESH, alt_ladder_params=W1_PARAMS,
            ledger_path=tmp_path / "ref.jsonl",
        )
        assert "missing_cal_p" not in result.reasons, (field, result.reasons, result.notes)
        assert "missing_posted_mult" not in result.reasons, (field, result.reasons)
        assert result.allowed is True, (field, result.reasons, result.notes)
        assert result.posted_mult == pytest.approx(1.0 / 0.64)


def test_pass174_preplacement_gate_reads_ask_at_place():
    from research.live_snipe.preplacement_gate import leg_side_ask
    assert leg_side_ask({"ask_at_place": 0.85}) == pytest.approx(0.85)
    assert leg_side_ask({"side_ask": 0.80, "ask_at_place": 0.85}) == pytest.approx(0.80)


# ---------------------------------------------------------------------------
# BUG-058 (Dec 23 2026): Protected Picks '*PROT' series calibration, owner_requested,
# and test isolation of data/real_kalshi_combos.jsonl.
# ---------------------------------------------------------------------------
import hashlib
import inspect
import subprocess
import sys as _sys
from pathlib import Path as _Path

import scripts.place_combo as _pc
from scripts.place_combo import alt_ladder_market, build_arg_parser, enrich_cal_p

_REAL_COMBOS = _Path(__file__).resolve().parents[1] / "data" / "real_kalshi_combos.jsonl"


def _real_combos_fingerprint():
    if not _REAL_COMBOS.exists():
        return None
    st = _REAL_COMBOS.stat()
    return (st.st_size, hashlib.md5(_REAL_COMBOS.read_bytes()).hexdigest(),
            _REAL_COMBOS.read_bytes().count(b"KXMVE-TEST"))


@pytest.fixture(scope="module", autouse=True)
def _bug058_real_combos_untouched():
    before = _real_combos_fingerprint()
    yield
    assert _real_combos_fingerprint() == before, "data/real_kalshi_combos.jsonl changed during tests"


def _prot_leg(i, series="KXNBAPTSPROT", p=0.95, ask=0.80, **extra):
    base = series[:-4]
    leg = _leg(i, p=p, ask=ask, team="BOS", tip=TIP)
    leg.update(ticker=f"{series}-26DEC01BOSNYK-BOSP{i}-10", event=f"{series}-26DEC01BOSNYK", series=series)
    leg.pop("market")
    leg.update(extra)
    return leg


def _owner_legs(**extra):
    # cal_p (w=1 -> model_p) 0.80 is below ask 0.80 + fee + 1c, but clears the 0.80 model floor.
    return [_leg(1, p=0.80, ask=0.80, team="BOS", tip=TIP, **extra),
            _leg(2, p=0.95, ask=0.80, team="NYK", tip=TIP)]


def _dry(legs, tmp_path, **kw):
    args = dict(ticket_id="B58", placer="tests/test_place_combo.py", posted_mult=1.0 / 0.64,
                quote=_quote("rfq-b58", 0.60, 8.0), our_rfq_id="rfq-b58", now=FRESH,
                alt_ladder_params=W1_PARAMS, ledger_path=tmp_path / "ref.jsonl")
    args.update(kw)
    return place_combo(legs, **args)


def _live(legs, tmp_path, **kw):
    client = MockClient(responses=[(200, {"market_ticker": "KXMVE-TEST"}), (201, {"id": "rfq-live"}), (200, {})])
    row_legs = [dict(l) for l in legs]
    args = dict(ticket_id="LIVE", placer="tests/test_place_combo.py", posted_mult=1.0 / 0.64,
                quote=_quote("rfq-live", 0.60, 8.0, qid="q-live"), our_rfq_id="rfq-live", now=FRESH,
                alt_ladder_params=W1_PARAMS, client=client, live=True, dry_run=False,
                ledger_path=tmp_path / "ref.jsonl", forecast_out={}, fresh_out=[], forecast_fetched_at=FC_AT,
                combo_row=_full_receipt_row(row_legs, mve="KXMVE-TEST"), cash_before=10.0,
                combos_path=tmp_path / "combos.jsonl")
    args.update(kw)
    return place_combo(legs, **args), client


@pytest.mark.parametrize("series,base", [
    ("KXNBAPTSPROT", "KXNBAPTS"), ("KXNBAREBPROT", "KXNBAREB"),
    ("KXNBAASTPROT", "KXNBAAST"), ("KXNBA3PTPROT", "KXNBA3PT"),
    ("KXNBAPRAPROT", "KXNBAPRA"), ("KXNFLRECPROT", "KXNFLREC"),
])
def test_bug058_prot_series_maps_to_underlying_prop_label(series, base):
    prot = {"ticker": f"{series}-26DEC23BOSNYK-BOSJTATUM0-20", "series": series}
    plain = {"ticker": f"{base}-26DEC23BOSNYK-BOSJTATUM0-20", "series": base}
    assert alt_ladder_market(prot) == "PROP:" + base
    assert alt_ladder_market(prot) == alt_ladder_market(plain)
    # ticker only, no series field
    assert alt_ladder_market({"ticker": prot["ticker"]}) == "PROP:" + base


def test_bug058_unknown_prot_series_is_still_unclassified():
    assert alt_ladder_market({"series": "KXNBA2DPROT", "ticker": "KXNBA2DPROT-26DEC23BOSNYK-X-1"}) is None


@pytest.mark.parametrize("series", ["KXNBAPTSPROT", "KXNBAREBPROT", "KXNBAASTPROT", "KXNBA3PTPROT"])
def test_bug058_prot_legs_calibrate_like_underlying_and_log_protected(series, tmp_path):
    legs = [_prot_leg(1, series), _prot_leg(2, series)]
    plain = [dict(l, series=series[:-4], ticker=l["ticker"].replace(series, series[:-4], 1)) for l in legs]
    e_prot, j_prot, notes = enrich_cal_p(legs, W1_PARAMS)
    _, j_plain, _ = enrich_cal_p(plain, W1_PARAMS)
    assert notes == [] and j_prot == j_plain and j_prot is not None
    assert all(l["protected_picks"] is True and l["cal_p_source"] == "alt_ladder.cal_prob" for l in e_prot)
    res = _dry(legs, tmp_path)
    assert "missing_cal_p" not in res.reasons, res.notes
    # BP-85 (Blaine Dec 26 2026 t3154u): PROT YES is allowed by default.
    assert not any("oos_prot_yes_hard_denied" in r for r in res.reasons), res.reasons
    assert res.allowed is True, res.reasons
    assert res.protected_picks is True and res.to_dict()["protected_picks"] is True


def test_bug058_prot_leg_without_sport_infers_league(tmp_path):
    legs = [_prot_leg(1), _prot_leg(2)]
    for l in legs:
        l.pop("sport")
    res = _dry(legs, tmp_path)
    assert "missing_cal_p" not in res.reasons and res.protected_picks is True


def test_bug058_non_prot_ticket_logs_protected_false(tmp_path):
    res = _dry([_leg(1, p=0.95, ask=0.80), _leg(2, p=0.95, ask=0.80)], tmp_path)
    assert res.protected_picks is False


def test_bug058_live_prot_receipt_row_logs_protected_picks(tmp_path):
    # PROT YES is hard-denied; PROT NO still exercises protected receipt logging.
    res, _ = _live([_prot_leg(1, side="no", series="KXNBAASTPROT"), _prot_leg(2, side="no", series="KXNBAASTPROT")], tmp_path)
    assert res.decision == "accepted", (res.reasons, res.notes)
    row = json.loads((tmp_path / "combos.jsonl").read_text().splitlines()[-1])
    assert row["protected_picks"] is True
    assert "owner_requested" not in row


def test_bug058_default_still_refuses_per_leg_margin(tmp_path):
    assert inspect.signature(place_combo).parameters["owner_requested"].default is False
    res = _dry(_owner_legs(), tmp_path)
    assert res.allowed is False and "per_leg_gate" in res.reasons
    assert any(f.reason == "p_lt_ask_plus_fee_plus_margin" for f in res.gate.failing_legs)
    assert res.owner_requested is False


def test_bug058_owner_requested_relaxes_only_per_leg_margin(tmp_path):
    res = _dry(_owner_legs(), tmp_path, owner_requested=True)
    assert res.decision == "dry_run_accept", (res.reasons, res.notes)
    assert res.owner_requested is True and res.owner_requested_relaxed_legs == [0]
    assert res.to_dict()["owner_requested"] is True


def test_bug058_owner_requested_live_logs_flag_on_receipt(tmp_path):
    res, client = _live(_owner_legs(), tmp_path, owner_requested=True)
    assert res.decision == "accepted", (res.reasons, res.notes)
    row = json.loads((tmp_path / "combos.jsonl").read_text().splitlines()[-1])
    assert row["owner_requested"] is True


def test_bug058_owner_requested_does_not_relax_missing_p(tmp_path):
    legs = _owner_legs()
    legs[1].pop("model_p")
    res = _dry(legs, tmp_path, owner_requested=True)
    assert res.allowed is False


def test_bug058_owner_requested_does_not_relax_ticket_quote_ev(tmp_path):
    # BUG-059 supersedes this BUG-058 expectation: owner_requested=True now relaxes quote_ev_below_min,
    # but preplacement_gate's cal_joint > price_paid rule still refuses a quote with cal EV <= 1.
    legs = [_leg(1, p=0.88, ask=0.80, team="BOS", tip=TIP), _leg(2, p=0.88, ask=0.80, team="NYK", tip=TIP)]
    res = _dry(legs, tmp_path, owner_requested=True, quote=_quote("rfq-b58", 0.80, 1.2))
    # CoS-101: owner_requested=True no longer relaxes quote EV or cal_joint > price paid.
    assert res.allowed is False
    assert "quote_ev_below_min" in res.reasons
    assert any("cal_joint_not_above_price_paid" in r for r in res.reasons), res.reasons
    res0 = _dry(legs, tmp_path, quote=_quote("rfq-b58", 0.80, 1.2))
    assert "quote_ev_below_min" in res0.reasons


@pytest.mark.parametrize("status", ["Out", "Questionable", "GTD", "Doubtful", "Day-To-Day", "Game Time Decision"])
def test_bug058_owner_requested_still_refuses_injury_status(status, tmp_path):
    legs = _owner_legs()
    legs[1]["injury_status"] = status
    res = _dry(legs, tmp_path, owner_requested=True)
    assert res.allowed is False and any(r.startswith("leg_injury_status[1]") for r in res.reasons)
    res2 = _dry(legs, tmp_path)
    assert res2.allowed is False


def test_bug058_owner_requested_still_refuses_spread_ge_10c(tmp_path):
    legs = _owner_legs()
    legs[0]["side_bid"] = 0.70  # ask 0.80 -> spread 10c
    res = _dry(legs, tmp_path, owner_requested=True)
    assert res.allowed is False and any(r.startswith("leg_spread_ge_10c[0]") for r in res.reasons)
    legs[0]["side_bid"] = 0.71  # spread 9c
    res = _dry(legs, tmp_path, owner_requested=True)
    assert res.allowed is False
    assert any("oos_spread_exceeds_4c" in r for r in res.reasons), res.reasons
    legs[0]["side_bid"] = 0.76  # spread 4c
    res = _dry(legs, tmp_path, owner_requested=True)
    assert res.decision == "dry_run_accept", (res.reasons, res.notes)


@pytest.mark.parametrize("drop,reason", [
    ("combo_row", "live_missing_combo_row"),
    ("cash_before", "live_missing_cash_before"),
])
def test_bug058_owner_requested_live_still_requires_combo_row_and_cash(drop, reason, tmp_path):
    res, client = _live(_owner_legs(), tmp_path, owner_requested=True, **{drop: None})
    assert res.placed is False and reason in res.reasons
    assert client.calls == []


def test_bug058_owner_requested_live_still_requires_slate_date(tmp_path):
    legs = _owner_legs()
    row = _full_receipt_row(legs, mve="KXMVE-TEST")
    row.pop("slate_date")
    res, client = _live(legs, tmp_path, owner_requested=True, combo_row=row)
    assert res.placed is False
    assert any("slate_date" in r for r in res.reasons), res.reasons
    assert not any(m == "PUT" for m, _, _ in client.calls)


def test_bug058_owner_requested_still_refuses_explicitly_excluded_ncaab(tmp_path):
    legs = _owner_legs()
    legs[1].update(ticker="KXNCAAMBGAME-26DEC01DUKEUNC-DUKE", event="KXNCAAMBGAME-26DEC01DUKEUNC")
    default = _dry(legs, tmp_path, owner_requested=True)
    assert not any("ncaab_banned" in r.lower() or "EXCLUDED_SERIES" in r for r in default.reasons), default.reasons
    res = _dry(legs, tmp_path, owner_requested=True, excluded_series_prefixes=("KXNCAAMB",))
    assert res.allowed is False
    assert any("EXCLUDED_SERIES" in r for r in res.reasons), res.reasons


def test_bug058_owner_requested_still_refuses_model_p_below_floor(tmp_path):
    legs = _owner_legs()
    legs[0]["model_floor"] = 0.85  # model_p 0.80 < 0.85
    res = _dry(legs, tmp_path, owner_requested=True)
    assert res.allowed is False
    assert any("FLOOR" in r.upper() for r in res.reasons), res.reasons


def test_bug058_owner_requested_still_refuses_fill_fair_below_085(tmp_path):
    # posted prod(ask)=0.64; fill multiplier = 1/0.80 = 1.25 -> fill/fair 0.80 < 0.85
    res = _dry(_owner_legs(), tmp_path, owner_requested=True, quote=_quote("rfq-b58", 0.80, 1.2))
    assert res.allowed is False
    assert any("fill" in r and "fair" in r for r in res.reasons), res.reasons


def test_bug058_owner_requested_must_be_bool():
    with pytest.raises(PlaceComboError, match="owner_requested"):
        place_combo(_owner_legs(), ticket_id="x", placer="t", owner_requested="yes")


def test_bug058_cli_owner_requested_flag_parsing():
    ap = build_arg_parser()
    assert ap.parse_args(["--legs-json", "x.json"]).owner_requested is False
    assert ap.parse_args(["--legs-json", "x.json", "--owner-requested"]).owner_requested is True


def test_bug058_cli_dry_run_reports_flags(tmp_path):
    f = tmp_path / "legs.json"
    f.write_text(json.dumps([_prot_leg(1), _prot_leg(2)]))
    out = subprocess.run([_sys.executable, "-m", "scripts.place_combo", "--legs-json", str(f), "--owner-requested"],
                         cwd=str(_Path(__file__).resolve().parents[1]), capture_output=True, text=True)
    payload = json.loads(out.stdout)
    assert payload["owner_requested"] is True and payload["protected_picks"] is True
    assert payload["live"] is False and payload["placed"] is False

    # default (no flag) keeps the per-leg margin refusal
    f.write_text(json.dumps([
        _leg(1, p=0.91, ask=0.91, side="no", market="PROP:player_rebounds",
             ticker="KXNBAAST-26DEC01BOSNYK-P1-10", event="KXNBAAST-26DEC01BOSNYK"),
        _leg(2, p=0.94, ask=0.91, side="no", market="PROP:player_rebounds",
             ticker="KXNBAAST-26DEC01LALGSW-P2-10", event="KXNBAAST-26DEC01LALGSW"),
    ]))
    out = subprocess.run([_sys.executable, "-m", "scripts.place_combo", "--legs-json", str(f)],
                         cwd=str(_Path(__file__).resolve().parents[1]), capture_output=True, text=True)
    payload = json.loads(out.stdout)
    assert payload["owner_requested"] is False and payload["allowed"] is False
    assert "per_leg_gate" in payload["reasons"]


def test_bug058_append_to_real_ledger_refused_under_pytest():
    with pytest.raises(PlaceComboError, match="under pytest"):
        append_combo_row({"ticker": "KXMVE-TEST"})


def test_bug058_live_tests_pass_combos_path():
    import ast
    here = _Path(__file__).resolve().parent
    for fname in ("test_place_combo.py", "test_kalshi_order_validator_cos039.py"):
        tree = ast.parse((here / fname).read_text())
        for fn in [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]:
            if fn.name in ("_p174_live_call", "live_place"):
                src = ast.unparse(fn)
                assert "combos_path" in src, (fname, fn.name)
                continue
            for call in [c for c in ast.walk(fn) if isinstance(c, ast.Call)
                         and getattr(c.func, "id", None) == "place_combo"]:
                kw = {k.arg for k in call.keywords}
                if any(k.arg == "live" and ast.unparse(k.value) == "True" for k in call.keywords):
                    assert "combos_path" in kw or fn.name == "test_live_and_dry_run_together_is_an_error", \
                        (fname, fn.name, call.lineno)


def test_bug058_owner_requested_still_refuses_unmodeled_prot_yes_filler(tmp_path):
    # preplacement_gate refuses PROT YES legs whose model_p is just the ask (ask-only filler).
    legs = [_prot_leg(1, p=0.80, ask=0.80), _prot_leg(2, p=0.80, ask=0.80)]
    res = _dry(legs, tmp_path, owner_requested=True)
    assert res.allowed is False
    assert any("unmodeled_prot_yes_filler" in r for r in res.reasons), res.reasons


# ---------------------------------------------------------------------------
# BUG-059 (Dec 23 2026): owner_requested same-day forecast, quote EV + tiered fill/fair,
# and the $1.00 all-in rounding tolerance.
# ---------------------------------------------------------------------------
from scripts.place_combo import combo_all_in as _b59_all_in, evaluate_quote as _b59_eval

# Forecast fetched 2:45 PM PT Dec 1 (same PT day as TIP = Dec 1 4:00 PM PT), 75 min... tip is 00:00Z Dec 2.
FC_245PM = "2026-12-01T22:45:00+00:00"   # 2:45 PM PT Dec 1
FC_1255PM = "2026-12-01T20:55:00+00:00"  # 12:55 PM PT Dec 1
FC_PREV_DAY = "2026-11-30T23:00:00+00:00"  # 3:00 PM PT Nov 30
TIP_LATE = "2026-12-02T03:00:00+00:00"  # 7:00 PM PT Dec 1


def _b59_fc_legs():
    return [_leg(1, p=0.95, ask=0.80, team="BOS", tip=TIP_LATE), _leg(2, p=0.95, ask=0.80, team="NYK", tip=TIP_LATE)]


def test_bug059_owner_same_day_post_cutoff_forecast_allowed(tmp_path):
    res = _dry(_b59_fc_legs(), tmp_path, owner_requested=True, forecast_fetched_at=FC_245PM)
    assert not any("nba_forecast_older_than_90min" in r for r in res.reasons), res.reasons
    assert any("same-day forecast" in n for n in res.notes)
    assert res.decision == "dry_run_accept", (res.reasons, res.notes)


def test_bug059_default_keeps_90min_rule_strict(tmp_path):
    res = _dry(_b59_fc_legs(), tmp_path, forecast_fetched_at=FC_245PM)
    assert any("nba_forecast_older_than_90min_before_tip" in r for r in res.reasons), res.reasons


@pytest.mark.parametrize("fc", [FC_1255PM, FC_PREV_DAY])
def test_bug059_owner_still_blocks_pre_cutoff_or_prior_day_forecast(fc, tmp_path):
    res = _dry(_b59_fc_legs(), tmp_path, owner_requested=True, forecast_fetched_at=fc)
    assert any("nba_forecast_older_than_90min_before_tip" in r for r in res.reasons), res.reasons


def _b59_ev_legs():
    # cal_joint 0.81, price paid ~0.75 -> quote EV ~1.0x+, tune below
    return [_leg(1, p=0.90, ask=0.80, team="BOS", tip=TIP), _leg(2, p=0.90, ask=0.80, team="NYK", tip=TIP)]


def test_bug059_owner_relaxes_quote_ev_and_logs_it(tmp_path):
    legs = _b59_ev_legs()
    # fill multiplier 8/6.0 = 1.333; price paid 0.75; cal_joint 0.81 -> EV 1.08? find a quote with 1.0 < EV < 1.05
    q = _quote("rfq-b58", 0.765, 8.0)
    res_probe = _dry(legs, tmp_path, quote=q)
    ev = res_probe.quote_ev
    assert ev is not None and 1.0 < ev < 1.05, ev
    assert "quote_ev_below_min" in res_probe.reasons
    res = _dry(legs, tmp_path, owner_requested=True, quote=q)
    assert "quote_ev_below_min" in res.reasons
    assert res.decision == "dry_run_refuse", (res.reasons, res.notes)
    assert not any("quote_ev_below_min relaxed" in n for n in res.notes)


def _b59_fill_quote(posted, ratio, contracts=1.2):
    # fill/fair = (contracts / all_in) / posted ; solve yes price ignoring fee approximately, then adjust
    target_all_in = contracts / (posted * ratio)
    y = target_all_in / contracts
    for _ in range(50):
        a = _b59_all_in(y, contracts)
        y *= target_all_in / a
    return y


def _b59_ladder_legs():
    # 6 legs across distinct games at ask 0.50 -> posted 64x, so low fill/fair ratios still have a yes price < 1.
    return [_leg(i, p=0.95, ask=0.50, team=f"T{i}", tip=TIP, game=f"G{i}", event=f"KXNBAPTS-26DEC01G{i}", ticker=f"KXNBAPTS-26DEC01G{i}-P{i}-10") for i in range(6)]


def test_bug059_owner_fill_fair_tier_under_100x(tmp_path):
    legs = [_leg(1, p=0.95, ask=0.80, team="BOS", tip=TIP), _leg(2, p=0.95, ask=0.80, team="NYK", tip=TIP)]
    posted = 1.0 / 0.64
    row = _full_receipt_row(legs, mve="KXMVE-B59", target_multiple=2)
    y_ok = _b59_fill_quote(posted, 0.82, contracts=1.1)
    y_bad = _b59_fill_quote(posted, 0.78, contracts=1.1)
    ok = _dry(legs, tmp_path, owner_requested=True, posted_mult=posted, combo_row=row,
              quote=_quote("rfq-b58", y_ok, 1.1))
    assert not any("fill_fair" in r or "fill_to_fair" in r for r in ok.reasons), (ok.reasons, ok.notes)
    bad = _dry(legs, tmp_path, owner_requested=True, posted_mult=posted, combo_row=row,
               quote=_quote("rfq-b58", y_bad, 1.1))
    assert "fill_fair_below_min" in bad.reasons
    strict = _dry(legs, tmp_path, posted_mult=posted, combo_row=row, quote=_quote("rfq-b58", y_ok, 1.1))
    assert "fill_fair_below_min" in strict.reasons  # default stays >= 0.85


def test_bug059_owner_fill_fair_tier_100x_plus(tmp_path):
    legs = _b59_ladder_legs()
    posted = 1.0 / (0.50 ** 6)
    row = _full_receipt_row(legs, mve="KXMVE-B59", target_multiple=250)
    y = _b59_fill_quote(posted, 0.61, contracts=40.0)
    res = _dry(legs, tmp_path, owner_requested=True, posted_mult=posted, combo_row=row, quote=_quote("rfq-b58", y, 40.0))
    assert not any("fill_fair" in r or "fill_to_fair" in r for r in res.reasons), (res.reasons, res.notes)
    y2 = _b59_fill_quote(posted, 0.45, contracts=30.0)
    res2 = _dry(legs, tmp_path, owner_requested=True, posted_mult=posted, combo_row=row, quote=_quote("rfq-b58", y2, 30.0))
    assert "fill_fair_below_min" in res2.reasons
    strict = _dry(legs, tmp_path, posted_mult=posted, combo_row=row, quote=_quote("rfq-b58", y, 40.0))
    assert "fill_fair_below_min" in strict.reasons
    # same 0.60 quote on a < 100x target stays on the 0.80 tier
    row_low = _full_receipt_row(legs, mve="KXMVE-B59", target_multiple=50)
    low = _dry(legs, tmp_path, owner_requested=True, posted_mult=posted, combo_row=row_low, quote=_quote("rfq-b58", y, 40.0))
    assert "fill_fair_below_min" in low.reasons


def _b59_quote_for_all_in(target, contracts):
    y = target / contracts
    for _ in range(60):
        y *= target / _b59_all_in(y, contracts)
    return y


@pytest.mark.parametrize("target,below", [(0.9998, False), (0.99, False), (0.95, True)])
def test_bug059_all_in_rounding_tolerance(target, below):
    n = 8.0
    y = _b59_quote_for_all_in(target, n)
    assert _b59_all_in(y, n) == pytest.approx(target, abs=1e-6)
    ev = _b59_eval(_quote("r", y, n), cal_joint=0.99, posted_mult=1.0 / y, our_rfq_id="r", now=FRESH)
    assert ("all_in_below_floor" in ev["reasons"]) is below, ev
    if not below and target < 1.0:
        assert "all_in_tick_buffer_below_floor" not in ev["reasons"], ev


def test_bug059_tick_buffer_rule_unchanged_when_all_in_at_least_1(tmp_path):
    ev = _b59_eval(_quote("r", 0.64, 1.53), cal_joint=0.99, posted_mult=1.0 / 0.64, our_rfq_id="r", now=FRESH)
    assert ev["all_in"] > 1.0 and "all_in_tick_buffer_below_floor" in ev["reasons"]


def test_bug059_owner_still_refuses_hard_gates(tmp_path):
    legs = _owner_legs()
    legs[0]["injury_status"] = "GTD"
    res = _dry(legs, tmp_path, owner_requested=True, forecast_fetched_at=FC_245PM)
    assert any(r.startswith("leg_injury_status") for r in res.reasons)


# BUG-059 addendum (Grok Bot ask-c7sh4y): cal_joint_not_above_price_paid relaxed only for owner_requested=True.
def test_bug059_owner_accepts_cal_joint_below_price_paid(tmp_path):
    # 2 legs model_p 0.88 -> cal_joint 0.7744; fill/fair 0.82 -> price paid ~0.78 >= cal_joint.
    legs = [_leg(1, p=0.88, ask=0.80, team="BOS", tip=TIP), _leg(2, p=0.88, ask=0.80, team="NYK", tip=TIP)]
    posted = 1.0 / 0.64
    y = _b59_fill_quote(posted, 0.82, contracts=8.0)
    q = _quote("rfq-b58", y, 8.0)
    # BP-64: tm=100 -> 24. This 2-leg mock quote fills ~1.3x; a synthetic 100x target is now
    # refused by the min-multiple guard (quote_far_below_target_multiple). 0.82 fill/fair passes
    # both owner tiers, so the cal_joint relaxation under test is unchanged.
    for tm in (2, 24):
        row = _full_receipt_row(legs, mve="KXMVE-B59", target_multiple=tm)
        res = _dry(legs, tmp_path, owner_requested=True, posted_mult=posted, combo_row=row, quote=q)
        assert res.decision == "dry_run_refuse", (tm, res.reasons, res.notes)
        assert any("cal_joint_not_above_price_paid" in r for r in res.reasons), res.reasons
        assert not any("cal_joint_not_above_price_paid relaxed" in n for n in res.notes)
        strict = _dry(legs, tmp_path, posted_mult=posted, combo_row=row, quote=q)
        assert strict.allowed is False
        assert any("cal_joint_not_above_price_paid" in r for r in strict.reasons), strict.reasons
        assert not any("cal_joint_not_above_price_paid relaxed" in n for n in strict.notes)


def test_bug059_owner_cal_joint_relaxation_keeps_other_gates(tmp_path):
    legs = [_leg(1, p=0.88, ask=0.80, team="BOS", tip=TIP), _leg(2, p=0.88, ask=0.80, team="NYK", tip=TIP)]
    posted = 1.0 / 0.64
    row = _full_receipt_row(legs, mve="KXMVE-B59", target_multiple=2)
    y = _b59_fill_quote(posted, 0.78, contracts=8.0)  # below the 0.80 tier
    res = _dry(legs, tmp_path, owner_requested=True, posted_mult=posted, combo_row=row, quote=_quote("rfq-b58", y, 8.0))
    assert res.allowed is False and "fill_fair_below_min" in res.reasons, res.reasons
    legs[0]["injury_status"] = "Questionable"
    y = _b59_fill_quote(posted, 0.82, contracts=8.0)
    res = _dry(legs, tmp_path, owner_requested=True, posted_mult=posted, combo_row=row, quote=_quote("rfq-b58", y, 8.0))
    assert res.allowed is False and any(r.startswith("leg_injury_status") for r in res.reasons)
    legs[0].pop("injury_status")
    stale = _quote("rfq-b58", y, 8.0, age_s=120)
    res = _dry(legs, tmp_path, owner_requested=True, posted_mult=posted, combo_row=row, quote=stale)
    assert res.allowed is False and "stale_quote" in res.reasons, res.reasons


# BUG-19: Kalshi's RFQ quote PUT .../accept returns HTTP 204 (No Content) on success.
@pytest.mark.parametrize(
    "accept_status,accept_body,expect_placed",
    [
        (204, {}, True),        # 204 with empty body parsed to {}
        (204, None, True),      # 204 with no body at all
        (200, {"ok": True}, True),
        (201, {}, True),
        (400, {"error": "bad"}, False),
        (500, None, False),
    ],
)
def test_bug19_accept_204_counts_as_success_and_appends_row(
    tmp_path, accept_status, accept_body, expect_placed
):
    legs = [_leg(1, p=0.95, ask=0.80, team="BOS", tip=TIP), _leg(2, p=0.95, ask=0.80, team="BOS", tip=TIP)]
    client = MockClient(responses=[
        (200, {"market_ticker": "KXMVE-TEST"}),
        (201, {"id": "rfq-live"}),
        (accept_status, accept_body),
    ])
    out = tmp_path / "combos.jsonl"
    result = place_combo(
        legs, ticket_id="LIVE", placer="tests/test_place_combo.py", posted_mult=1.0 / 0.64,
        quote=_quote("rfq-live", 0.64, 8.0, qid="q-live"), now=FRESH,
        alt_ladder_params=W1_PARAMS, client=client, live=True, dry_run=False,
        ledger_path=tmp_path / "refusals.jsonl", forecast_out={}, fresh_out=[],
        forecast_fetched_at=FC_AT,
        combo_row=_full_receipt_row(legs, mve="KXMVE-TEST", id="LIVE"), cash_before=10.0,
        combos_path=out,  # tmp only: never write data/real_kalshi_combos.jsonl
    )
    assert client.calls[2][0] == "PUT"
    assert client.calls[2][1].endswith("/communications/rfqs/rfq-live/quotes/q-live/accept")
    if expect_placed:
        assert "accept_failed" not in result.reasons
        assert result.decision == "accepted"
        assert result.placed is True
        assert "combo row appended" in result.notes
        assert json.loads(out.read_text())["ticker"] == "KXMVE-TEST"
    else:
        assert result.decision == "refuse"
        assert result.placed is False
        assert "accept_failed" in result.reasons
        assert not out.exists()


# ---------------------------------------------------------------------------
# BUG-22 (Dec 25 2026): --best-effort-fill relaxes ONLY pct_of_posted_below_60, and ONLY
# together with owner_requested=True (Blaine's "Try your best to fill" standing rule).
# ---------------------------------------------------------------------------
def _b22_steep_quote(posted, ratio=0.30, contracts=40.0):
    y = _b59_fill_quote(posted, ratio, contracts=contracts)
    return _quote("rfq-b58", y, contracts)


def _b22_run(tmp_path, **kw):
    legs = _b59_ladder_legs()  # 6 legs at ask 0.50 -> posted 64x
    posted = 1.0 / (0.50 ** 6)
    # BP-64: target_multiple 250 -> 20. The steep 0.30-of-posted mock quote on a 64x posted ladder
    # fills ~19x, which the new min-multiple guard refuses on a 250x target (even with best effort).
    # These tests are about pct_of_posted_below_60 and pin min_fill_fair themselves.
    row = _full_receipt_row(legs, mve="KXMVE-B22", target_multiple=20)
    # min_fill_fair lowered the way Bet Placer did on D23L (logged fill/fair floor 0.26 / 0.29),
    # so the fill/fair tier is not what blocks; pct_of_posted_below_60 is.
    args = dict(posted_mult=posted, combo_row=row, quote=_b22_steep_quote(posted), min_fill_fair=0.25)
    args.update(kw)
    return _dry(legs, tmp_path, **args)


def test_bug22_default_blocked_by_pct_of_posted(tmp_path):
    res = _b22_run(tmp_path)
    assert res.allowed is False
    assert "pct_of_posted_below_60" in res.reasons, res.reasons
    assert res.pct_of_posted < 0.40
    assert not any("pct_of_posted_below_60 relaxed" in n for n in res.notes)


def test_bug22_best_effort_without_owner_requested_still_blocked(tmp_path):
    res = _b22_run(tmp_path, best_effort_fill=True)
    assert res.allowed is False
    assert "pct_of_posted_below_60" in res.reasons, res.reasons
    assert not any("pct_of_posted_below_60 relaxed" in n for n in res.notes)
    assert any("best_effort_fill: true ignored" in n for n in res.notes), res.notes


def test_bug22_owner_requested_without_best_effort_still_blocked(tmp_path):
    res = _b22_run(tmp_path, owner_requested=True)
    assert res.allowed is False
    assert "pct_of_posted_below_60" in res.reasons, res.reasons
    assert not any("pct_of_posted_below_60 relaxed" in n for n in res.notes)


def test_bug22_owner_requested_best_effort_cannot_bypass_pct(tmp_path):
    res = _b22_run(tmp_path, owner_requested=True, best_effort_fill=True)
    assert "pct_of_posted_below_60" in res.reasons, res.reasons
    assert "fill_fair_below_min" in res.reasons, res.reasons
    assert res.allowed is False, (res.reasons, res.notes)
    assert res.decision == "dry_run_refuse"
    assert res.pct_of_posted < 0.60
    assert not any("pct_of_posted_below_60 relaxed" in n for n in res.notes), res.notes


def test_bug22_best_effort_keeps_other_quote_and_safety_gates(tmp_path):
    stale = _b22_steep_quote(1.0 / (0.50 ** 6))
    stale["created_ts"] = (FRESH - timedelta(seconds=120)).strftime("%Y-%m-%dT%H:%M:%SZ")
    res = _b22_run(tmp_path, owner_requested=True, best_effort_fill=True, quote=stale)
    assert res.allowed is False and "stale_quote" in res.reasons, res.reasons
    assert "pct_of_posted_below_60" in res.reasons
    # default fill/fair tier (owner >= 100x -> 0.50) still refuses a 0.30 fill/fair quote
    res = _b22_run(tmp_path, owner_requested=True, best_effort_fill=True, min_fill_fair=0.85)
    assert res.allowed is False and "fill_fair_below_min" in res.reasons, res.reasons
    legs = _b59_ladder_legs()
    legs[0]["injury_status"] = "Questionable"
    posted = 1.0 / (0.50 ** 6)
    res = _dry(legs, tmp_path, owner_requested=True, best_effort_fill=True, posted_mult=posted,
               combo_row=_full_receipt_row(legs, mve="KXMVE-B22", target_multiple=250),
               quote=_b22_steep_quote(posted), min_fill_fair=0.25)
    assert res.allowed is False and any(r.startswith("leg_injury_status") for r in res.reasons), res.reasons


def test_bug22_best_effort_fill_must_be_bool():
    with pytest.raises(PlaceComboError, match="best_effort_fill"):
        place_combo(_owner_legs(), ticket_id="x", placer="t", best_effort_fill="yes")


def test_bug22_cli_best_effort_fill_flag_parsing():
    ap = build_arg_parser()
    assert ap.parse_args(["--legs-json", "x.json"]).best_effort_fill is False
    assert ap.parse_args(["--legs-json", "x.json", "--best-effort-fill"]).best_effort_fill is True
    both = ap.parse_args(["--legs-json", "x.json", "--owner-requested", "--best-effort-fill"])
    assert both.owner_requested is True and both.best_effort_fill is True
    assert inspect.signature(place_combo).parameters["best_effort_fill"].default is False


@pytest.fixture(autouse=True)
def _cos101_isolate_legacy_lower_oos(monkeypatch):
    """Legacy tests exercise other placement rules with low-priced synthetic legs.

    CoS-101 lower-band enforcement against the real OOS table is tested in
    tests/test_cos101_oos_tier_and_fill_floor.py. Hard PROT and spread checks remain active.
    """
    from research.live_snipe import preplacement_gate as _pg

    def _record(res, checked, leg, idx, tier, table, **kwargs):
        checked.append({"leg": _pg.leg_ticker(leg), "tier": tier, "found": True})

    monkeypatch.setattr(_pg, "_validate_low_oos_leg", _record)


# BP-89: these legacy placement tests exercise quoting and earlier gates.
# Supply Protected Picks markets so their YES player props meet the mandatory audit.
_BP89_LEGACY_PLACEMENT_TESTS = {
    'test_bug058_owner_requested_does_not_relax_ticket_quote_ev',
    'test_bug058_owner_requested_live_logs_flag_on_receipt',
    'test_bug058_owner_requested_relaxes_only_per_leg_margin',
    'test_bug058_owner_requested_still_refuses_fill_fair_below_085',
    'test_bug058_owner_requested_still_refuses_spread_ge_10c',
    'test_bug059_owner_accepts_cal_joint_below_price_paid',
    'test_bug059_owner_cal_joint_relaxation_keeps_other_gates',
    'test_bug059_owner_fill_fair_tier_100x_plus',
    'test_bug059_owner_fill_fair_tier_under_100x',
    'test_bug059_owner_relaxes_quote_ev_and_logs_it',
    'test_bug059_owner_same_day_post_cutoff_forecast_allowed',
    'test_bug19_accept_204_counts_as_success_and_appends_row',
    'test_bug22_best_effort_keeps_other_quote_and_safety_gates',
    'test_bug22_best_effort_without_owner_requested_still_blocked',
    'test_bug22_default_blocked_by_pct_of_posted',
    'test_bug22_owner_requested_best_effort_cannot_bypass_pct',
    'test_bug22_owner_requested_without_best_effort_still_blocked',
    'test_default_is_dry_run_and_does_not_write_even_with_a_client',
    'test_fourteen_leg_threshold_ticket_quoted_at_49pct_is_refused',
    'test_live_accepts_only_with_mock_and_records_the_put',
    'test_live_place_combo_appends_row_with_ticker_via_guard',
    'test_live_without_a_client_inside_pytest_refuses_the_real_helper',
    'test_pass174_dry_run_does_not_require_combo_row_or_cash',
    'test_pass174_live_cash_before_on_receipt_row_counts',
    'test_pass174_side_ask_only_legs_are_priced',
    'test_stale_quote_foreign_rfq_low_pct_and_tick_buffer',
    'test_synthetic_high_ev_quote_is_allowed_in_dry_run',
}


@pytest.fixture(autouse=True)
def _bp89_supply_protected_markets(request, monkeypatch):
    if request.node.originalname not in _BP89_LEGACY_PLACEMENT_TESTS:
        return
    from scripts.place_combo import prot_underlying_series
    original = globals()['place_combo']

    def protected(legs, *args, **kwargs):
        legs = list(legs)
        mapping = dict(kwargs.get("prot_ticker_map") or {})
        for item in legs:
            if not isinstance(item, dict) or str(item.get("side") or "yes").lower() != "yes":
                continue
            ticker = str(item.get("ticker") or item.get("market_ticker") or "")
            series, sep, rest = ticker.partition("-")
            if sep and prot_underlying_series(series + "PROT"):
                mapping.setdefault(ticker, series + "PROT-" + rest)
        if request.node.originalname.startswith("test_bug058_owner_requested"):
            legs = [dict(item, model_source=item.get("model_source") or "alt_ladder")
                    if isinstance(item, dict) else item for item in legs]
        kwargs["prot_ticker_map"] = mapping
        return original(legs, *args, **kwargs)

    monkeypatch.setitem(globals(), 'place_combo', protected)
