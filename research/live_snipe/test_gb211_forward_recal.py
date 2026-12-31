"""GB-211 tests: forward-results recalibration in the mandatory model gate."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import pytest

from research.live_snipe import forward_recal as fr
from research.live_snipe import mandatory_model_gate as mmg
from research.live_snipe.preplacement_check import kalshi_taker_fee_per_contract


def _art():
    art = fr.load_artifact()
    assert art is not None, "forward_recal_artifact.json missing"
    return art


def test_flag_default_on_and_off(monkeypatch):
    monkeypatch.delenv(fr.FLAG_ENV, raising=False)
    assert fr.enabled() is True
    for v in ("0", "off", "FALSE", "no"):
        monkeypatch.setenv(fr.FLAG_ENV, v)
        assert fr.enabled() is False


def test_curves_monotone_and_artifact_prospective_only():
    art = _art()
    assert art["seed_excluded"] == 146
    assert art["n_legs"] == 37681
    curves = [art["global"]] + list(art["sport"].values()) + list(art["sport_market"].values())
    for c in curves:
        ys = c["y"]
        assert all(b >= a - 1e-12 for a, b in zip(ys, ys[1:]))
        assert all(0.0 <= v <= 1.0 for v in ys)


def test_recal_never_raises_probability(monkeypatch):
    monkeypatch.delenv(fr.FLAG_ENV, raising=False)
    legs = [{"ticker": "KXNCAAMBSPREAD-26DEC30AAA-BBB5"}, {"ticker": "KXNBAPTS-26DEC30AAA-BBB1"},
            {"ticker": "KXNCAAMBGAME-26DEC30AAA-BBB"}, {"ticker": "KXNFLGAME-26DEC30AAA-BBB"},
            {"ticker": "KXNHLTOTAL-26DEC30AAA-BBB"}]
    for leg in legs:
        for p in [i / 100 for i in range(1, 100)]:
            rc = fr.recalibrate(p, leg)
            assert rc["active"]
            assert rc["recal_p"] <= p + 1e-12


def test_top_band_shrunk_for_ncaab_spread(monkeypatch):
    monkeypatch.delenv(fr.FLAG_ENV, raising=False)
    rc = fr.recalibrate(0.975, {"ticker": "KXNCAAMBSPREAD-26DEC30AAA-BBB5"})
    assert rc["curve"] == "ncaab|spread"
    assert rc["recal_p"] < 0.95


def test_sport_market_mapping():
    assert fr.sport_market_of({"ticker": "KXNBAAST-26DEC30X-Y1"}) == ("nba", "player_assists")
    assert fr.sport_market_of({"ticker": "KXNCAAMBTOTAL-26DEC30X-150"}) == ("ncaab", "total")
    assert fr.sport_market_of({"ticker": "KXNHLPTS-26DEC30X-Y1"}) == ("nhl", "player_points")


def test_fee_requirement_and_floor(monkeypatch):
    monkeypatch.delenv(fr.FLAG_ENV, raising=False)
    leg = {"ticker": "KXNCAAMBSPREAD-26DEC30AAA-BBB5"}
    rc = fr.recalibrate(0.93, leg)
    rp = rc["recal_p"]
    # ask just below recal_p but ask + fee above it -> rejected by fee rule
    ask = round(rp - 0.002, 4)
    fee = kalshi_taker_fee_per_contract(ask, 1)
    assert ask < rp < ask + fee
    reasons, info = fr.gate_reasons(0.93, ask, 0.87, leg)
    assert any("fee" in r for r in reasons)
    # floor applies to recal_p: raw 0.875 may pass raw floor but recal below 0.87 fails
    rc2 = fr.recalibrate(0.875, leg)
    if rc2["recal_p"] < 0.87:
        reasons2, _ = fr.gate_reasons(0.875, 0.80, 0.87, leg)
        assert any("recal_p" in r and "floor" in r for r in reasons2)


def test_missing_artifact_falls_back(monkeypatch):
    monkeypatch.delenv(fr.FLAG_ENV, raising=False)
    with mock.patch.object(fr, "ARTIFACT_PATH", Path("/nonexistent/forward_recal_artifact.json")):
        fr.clear_cache()
        reasons, info = fr.gate_reasons(0.99, 0.95, 0.87, {"ticker": "KXNCAAMBSPREAD-26DEC30AAA-BBB5"})
        assert reasons == []
        assert info["forward_recal"] == "artifact_missing"
    fr.clear_cache()


def test_flag_off_adds_nothing(monkeypatch):
    monkeypatch.setenv(fr.FLAG_ENV, "0")
    reasons, info = fr.gate_reasons(0.99, 0.95, 0.87, {"ticker": "KXNCAAMBSPREAD-26DEC30AAA-BBB5"})
    assert reasons == []


def _game_leg(mp, ask):
    return {"ticker": "KXNCAAMBSPREAD-26DEC30AAA-BBB5", "side": "no", "side_ask": ask, "model_p": mp,
            "raw_model_p": mp, "sport": "NCAAB",
            "model_generated": datetime.now(timezone.utc).isoformat()}


def test_check_leg_only_tightens(monkeypatch):
    now = datetime.now(timezone.utc)
    cases = [(0.975, 0.95), (0.93, 0.90), (0.90, 0.88), (0.88, 0.87), (0.875, 0.87), (0.99, 0.90)]
    for mp, ask in cases:
        leg = _game_leg(mp, ask)
        monkeypatch.setenv(fr.FLAG_ENV, "0")
        off = mmg.check_leg(leg, floor=0.87, now=now, injuries={}, trades={})
        monkeypatch.setenv(fr.FLAG_ENV, "1")
        on = mmg.check_leg(leg, floor=0.87, now=now, injuries={}, trades={})
        # every reason present with the flag off is still present with it on
        assert set(off["reasons"]) <= set(on["reasons"])
        if on["ok"]:
            assert off["ok"]
            assert on["recal_p"] >= 0.87 - 1e-9
            assert on["recal_p"] >= ask + kalshi_taker_fee_per_contract(ask, 1) - 1e-9
