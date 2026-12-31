"""Tests for GB-218 thesis cash-out (shadow)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research/cashout_thesis"))
import decision  # noqa
import rules  # noqa
import sell_path  # noqa


DEAD_THESIS = "bench Landry Shamet, 0 threes, needs 1 more with 8:00 left; 16 min played, ~2.0 projected; close game, rotation tightening, 3 fouls; live p 0.20"


def legs(p, dead=False):
    l = {"ticker": "L", "side": "yes", "state": "open", "p": p, "thesis": "t"}
    if dead:
        l["flags"] = ["thesis_dead"]
        l["thesis"] = DEAD_THESIS
    return [{"ticker": "W", "state": "won", "p": 1.0}, l]


def test_near_max_90_cashes_out():
    d = decision.decide({"stake": 2.5, "payout": 55.0}, legs(0.91), {"bid": 0.91, "net": 49.5})
    assert d["decision"] == "CASH_OUT" and d["reason_code"] == "near max payout"
    assert d["rule_version"] == "H9"


def test_thesis_veto_holds_when_our_p_clearly_higher():
    d = decision.decide({"stake": 2.5, "payout": 55.0}, legs(0.96), {"bid": 0.91, "net": 49.5})
    assert d["decision"] == "HOLD"


def test_below_90_without_dead_leg_holds():
    assert decision.decide({"stake": 2.5, "payout": 55.0}, legs(0.60), {"bid": 0.86, "net": 47.0})["decision"] == "HOLD"
    assert decision.decide({"stake": 2.5, "payout": 55.0}, legs(0.70), {"bid": 0.82, "net": 45.0})["decision"] == "HOLD"


def test_low_combined_probability_does_not_cash_out():
    ls = [{"ticker": str(i), "side": "yes", "state": "open", "p": 0.70, "thesis": "t"} for i in range(5)]
    d = decision.decide({"stake": 2.5, "payout": 100.0}, ls, {"bid": 0.30, "net": 30.0})
    assert d["our_ticket_p"] < 0.20 and d["decision"] == "HOLD"


def test_dead_leg_requires_threshold_reason_and_profit():
    t = {"stake": 2.5, "payout": 54.46}
    sell = {"bid": 0.12, "net": 6.29}
    assert decision.decide(t, legs(0.26, dead=True), sell)["decision"] == "HOLD"
    assert decision.decide(t, legs(0.10), sell)["decision"] == "HOLD"
    assert decision.decide(t, legs(0.10, dead=True), {"bid": 0.04, "net": 2.0})["decision"] == "HOLD"
    under = legs(0.10, dead=True)
    under[1]["side"] = "no"
    assert decision.decide(t, under, sell)["decision"] == "HOLD"
    blowout = [{"ticker": "S", "side": "yes", "state": "open", "p": 0.15,
                "thesis": "starter A, 10 points, needs 10 more with 5:00 left; 30 min played, ~2.0 projected; blowout, starters may sit; live p 0.15"}]
    assert decision.decide(t, blowout, sell)["decision"] == "CASH_OUT"
    out = [{"ticker": "S", "side": "yes", "state": "open", "p": 0.05,
            "thesis": "starter A, 10 points, needs 10 more with 5:00 left; 30 min played, ~0.0 projected; ejected/out; on bench now; live p 0.05"}]
    assert decision.decide(t, out, sell)["decision"] == "CASH_OUT"


def test_no_bid_logs_and_holds():
    d = decision.decide({"stake": 2.5, "payout": 55.0}, legs(0.2, dead=True), None)
    assert d["decision"] == "NO_SELL_VALUE"
    assert any("no cash-out bid" in r for r in d["reasons"])


def test_thesis_dead_leg_locks_profit():
    d = decision.decide({"stake": 2.5, "payout": 54.46}, legs(0.2, dead=True), {"bid": 0.12, "net": 6.29})
    assert d["decision"] == "CASH_OUT" and d["reason_code"] == "thesis"


def test_big_upside_guardrail():
    # 100x ticket, our p 0.6, no dead leg: EV rule must not dump it early
    d = decision.decide({"stake": 2.5, "payout": 250.0}, legs(0.60), {"bid": 0.70, "net": 170.0})
    assert d["decision"] == "HOLD"


def test_rules_family():
    assert rules.rule("H3", 0.86, 47.0, 55.0, 2.5)
    assert not rules.rule("H3", 0.95, 47.0, 55.0, 2.5)
    assert not rules.rule("H4", 0.86, 47.0, 55.0, 2.5)
    assert rules.rule("H1", 0.70, 42.0, 55.0, 2.5)
    assert not rules.rule("H1", 0.5, None, 55.0, 2.5)


def test_sell_path_default_off(tmp_path):
    assert sell_path.live_allowed()[0] is False
    called = []
    rec = sell_path.execute({"decision": "CASH_OUT", "hold_ev": 10, "sell_net": 47, "thesis": "x"},
                            {"name": "T", "ticker": "K", "contracts": 55},
                            sell_fn=lambda *a: called.append(a), dry_log=tmp_path / "dry.jsonl")
    assert rec["action"] == "dry_run" and not called


def test_sell_path_flag_without_gate_still_off(tmp_path, monkeypatch):
    flag = tmp_path / "LIVE"
    flag.write_text("1")
    monkeypatch.setattr(sell_path, "FLAG", flag)
    monkeypatch.setenv("GB218_LIVE_CASHOUT", "1")
    monkeypatch.setattr(sell_path, "GATE", tmp_path / "missing.json")
    assert sell_path.live_allowed()[0] is False


def test_dead_ticket_thesis_names_lost_leg():
    ls = [{"ticker": "W", "state": "won", "p": 1.0, "thesis": "settled won"},
          {"ticker": "L", "state": "lost", "p": 0.0, "thesis": "bench Landry Shamet, 0 threes"},
          {"ticker": "O", "state": "open", "p": 0.87, "thesis": "HOU team total"}]
    d = decision.decide({"stake": 2.5, "payout": 13.0}, ls, None)
    assert d["decision"] == "DEAD" and d["thesis"].startswith("leg lost: bench Landry Shamet")


def test_live_sell_fn_refuses_when_disabled():
    import pytest
    assert sell_path.live_allowed()[0] is False
    with pytest.raises(RuntimeError):
        sell_path.live_sell_fn("K", 1.0, 0.5)


def test_best_per_rfq_takes_best_bid_with_size():
    import quote_feed
    qs = [{"rfq_id": "a", "market_ticker": "T", "yes_bid": 0.80, "yes_contracts_offered": 10, "recv_ms": 1},
          {"rfq_id": "a", "market_ticker": "T", "yes_bid": 0.85, "yes_contracts_offered": 2, "recv_ms": 2},
          {"rfq_id": "a", "market_ticker": "T", "yes_bid": 0.0, "yes_contracts_offered": None, "recv_ms": 3},
          {"rfq_id": "b", "market_ticker": "T", "yes_bid": 0.83, "yes_contracts_offered": 10, "recv_ms": 4}]
    best = quote_feed.best_per_rfq(qs, contracts=10)
    assert [b["bid"] for b in best] == [0.80, 0.83]
