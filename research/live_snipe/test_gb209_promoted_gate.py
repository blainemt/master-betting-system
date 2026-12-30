"""Tests for GB-209 promoted model-gate scorers (NCAAB ML ens_res & NBA Props Batch 22 ens_res)."""
from __future__ import annotations

import os
from pathlib import Path
from unittest import mock

import pytest

from research.live_snipe import promoted_mainline_models as pmm


def test_flag_defaults_on_and_toggles_off(monkeypatch):
    monkeypatch.delenv(pmm.FLAG_ENV, raising=False)
    assert pmm.is_enabled() is True
    for val in ("0", "false", "OFF", "no"):
        monkeypatch.setenv(pmm.FLAG_ENV, val)
        assert pmm.is_enabled() is False
    monkeypatch.setenv(pmm.FLAG_ENV, "1")
    assert pmm.is_enabled() is True


def test_ncaab_ml_promotion_and_fallback(monkeypatch):
    monkeypatch.setenv(pmm.FLAG_ENV, "1")
    pmm.clear_cache()
    base_gl = {
        "model_p": 0.90,
        "generated": "2026-12-30T08:00:00+00:00",
        "source": "ncaab_capture_forecast:test.parquet:cal_gb200",
        "kind": "GAME",
        "team_side": "home",
        "min_games": 12,
    }
    leg = {"ticker": "KXNCAAMBGAME-26DEC30DUKEGT-DUKE", "side": "yes"}
    row = {"home_abbr": "DUKE", "away_abbr": "GT"}

    out_on = pmm.promote_ncaab_ml(leg, base_gl, row)
    assert 0.0 < out_on["model_p"] < 1.0
    assert "gb209_ncaab_ml_ens_v1" in out_on["source"]
    assert out_on["base_model_p"] == 0.90
    assert abs(out_on["promoted_delta"]) <= 0.15

    # Flag OFF falls back identically
    monkeypatch.setenv(pmm.FLAG_ENV, "0")
    out_off = pmm.promote_ncaab_ml(leg, base_gl, row)
    assert out_off == base_gl

    # Non-GAME (SPREAD) passes through untouched
    monkeypatch.setenv(pmm.FLAG_ENV, "1")
    sp_gl = dict(base_gl, kind="SPREAD")
    assert pmm.promote_ncaab_ml(leg, sp_gl, row) == sp_gl

    # Missing artifact falls back cleanly
    with mock.patch.object(pmm, "NCAAB_ART_PATH", Path("/nonexistent/missing.pkl")):
        pmm.clear_cache()
        assert pmm.promote_ncaab_ml(leg, base_gl, row) == base_gl
    pmm.clear_cache()


def test_nba_prop_promotion_traits_and_fallback(monkeypatch):
    monkeypatch.setenv(pmm.FLAG_ENV, "1")
    pmm.clear_cache()
    base_lookup = {
        "model_p": 0.91,
        "generated": "2026-12-30T08:00:00+00:00",
        "source": "data/predictions/nba_2026-12-30.json",
        "player_rec": {
            "projected_minutes": 34.0,
            "projected_minutes_adjusted": 33.5,
            "pregame_starter": True,
            "blowout_prob": 0.10,
            "markets": {"player_points": {"vacated_adj": 1.2}},
        },
    }
    leg_yes = {"ticker": "KXNBAPTS-26DEC30-TEST-15", "side": "yes", "p_sharp_minus_soft": 0.04}
    out_on = pmm.promote_nba_prop(leg_yes, base_lookup, "player_points")
    assert 0.0 < out_on["model_p"] < 1.0
    assert "gb209_nba_props_b22_ens_v1" in out_on["source"]
    assert out_on["base_model_p"] == 0.91

    # Higher vacated_adj should increase YES (over) probability relative to 0 vacated_adj
    base_no_vac = {
        **base_lookup,
        "player_rec": {**base_lookup["player_rec"], "markets": {"player_points": {"vacated_adj": 0.0}}},
    }
    out_novac = pmm.promote_nba_prop(leg_yes, base_no_vac, "player_points")
    assert out_on["model_p"] >= out_novac["model_p"]

    # Flag OFF falls back identically
    monkeypatch.setenv(pmm.FLAG_ENV, "0")
    assert pmm.promote_nba_prop(leg_yes, base_lookup, "player_points") == base_lookup

    # Unsupported market falls back cleanly
    monkeypatch.setenv(pmm.FLAG_ENV, "1")
    assert pmm.promote_nba_prop(leg_yes, base_lookup, "player_steals") == base_lookup
