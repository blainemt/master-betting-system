"""Tests for GB-214: side-first multi-leg-per-game, period market models, and side-accuracy gate fix."""
import sys
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from research.live_snipe import fast_parlay_placer as fp
from research.live_snipe import game_line_model as glm
from research.live_snipe import leg_policy_v2 as v2
from research.live_snipe import mandatory_model_gate as mmg
from research.live_snipe import period_model as pm
from research.live_snipe import prewarm_pool as pw
from research.live_snipe import side_first_gate as sfg


def _leg(ticker, side="no", ask=0.90, mp=0.93, **kw):
    d = {
        "ticker": ticker,
        "market_ticker": ticker,
        "side": side,
        "side_ask": ask,
        "side_bid": round(ask - 0.02, 2),
        "model_p": mp,
        "raw_model_p": mp,
        "event_ticker": fp.event_of(ticker),
        "game_key": fp.game_key(ticker),
    }
    d.update(kw)
    return d


def test_multi_leg_per_game_allows_distinct_markets_and_players():
    cfg = v2.load_cfg()
    assert cfg.get("multi_leg_per_game") is True
    legs = [
        _leg("KXNBAGAME-26DEC30HOUGSW-HOU", "yes", 0.90, 0.93),
        _leg("KXNBASPREAD-26DEC30HOUGSW-GSW20", "no", 0.91, 0.94),
        _leg("KXNBATEAMTOTAL-26DEC30HOUGSW-HOU95", "yes", 0.89, 0.92),
        _leg("KXNBATEAMTOTAL-26DEC30HOUGSW-GSW92", "yes", 0.88, 0.91),
        _leg("KXNBAREBPROT-26DEC30HOUGSW-HOUASENGUN28-6", "yes", 0.87, 0.90),
        _leg("KXNBAASTPROT-26DEC30HOUGSW-HOUASENGUN28-2", "yes", 0.88, 0.91),
        _leg("KXNBAREBPROT-26DEC30HOUGSW-GSWYLENDEBORG1-4", "yes", 0.87, 0.90),
        _leg("KXNBA1HTOTAL-26DEC30HOUGSW-135", "no", 0.90, 0.93),
    ]
    # Note: 1H total NO conflicts with prop YES (opposite-lean), so the first 7 survive or 1H total drops.
    old_cfg = fp.V2_CFG
    try:
        fp.V2_CFG = cfg
        kept, dropped = fp.dedupe_conflicts(legs[:7])
        assert len(kept) == 7, f"Expected all 7 non-conflicting same-game legs, got {len(kept)}: {dropped}"
        assert len(dropped) == 0
    finally:
        fp.V2_CFG = old_cfg


def test_multi_leg_blocks_logical_conflicts_and_opposite_leans():
    # Opposite sides of same ticker
    a = _leg("KXNBATOTAL-26DEC30HOUGSW-220", "yes", 0.88, 0.91, line=220.5)
    b = _leg("KXNBATOTAL-26DEC30HOUGSW-220", "no", 0.88, 0.91, line=220.5)
    assert v2._conflicts([a], b)

    # Opposing MLs
    ml1 = _leg("KXNBAGAME-26DEC30HOUGSW-HOU", "yes", 0.90, 0.93)
    ml2 = _leg("KXNBAGAME-26DEC30HOUGSW-GSW", "yes", 0.90, 0.93)
    assert v2._conflicts([ml1], ml2)

    # GB-216: game total NO + player prop YES are correlated, not contradictory; allowed.
    gt_no = _leg("KXNBATOTAL-26DEC30HOUGSW-245", "no", 0.90, 0.93, line=245.5)
    p_yes = _leg("KXNBAPTSPROT-26DEC30HOUGSW-HOUKDURANT7-15", "yes", 0.89, 0.92)
    assert not v2._conflicts([gt_no], p_yes)

    # Game total NO + Team total YES (opposite lean)
    tt_yes = _leg("KXNBATEAMTOTAL-26DEC30HOUGSW-HOU95", "yes", 0.89, 0.92, line=95.5)
    assert v2._conflicts([gt_no], tt_yes)

    # Team ML YES + same-team Team Total NO (opposite lean)
    tt_no = _leg("KXNBATEAMTOTAL-26DEC30HOUGSW-HOU135", "no", 0.90, 0.93, line=135.5)
    assert v2._conflicts([ml1], tt_no)

    # Same-player PRA + PTS overlap
    pra = _leg("KXNBAPRAPROT-26DEC30HOUGSW-HOUKDURANT7-25", "yes", 0.88, 0.91)
    assert v2._conflicts([p_yes], pra)

    # Same-player REB + AST allowed (distinct stats)
    reb = _leg("KXNBAREBPROT-26DEC30HOUGSW-HOUKDURANT7-4", "yes", 0.88, 0.91)
    ast = _leg("KXNBAASTPROT-26DEC30HOUGSW-HOUKDURANT7-2", "yes", 0.88, 0.91)
    assert not v2._conflicts([reb], ast)

    # Kalshi-redundant triple: Team A TT NO + Team B TT NO + Game Total NO
    tt_no_b = _leg("KXNBATEAMTOTAL-26DEC30HOUGSW-GSW130", "no", 0.90, 0.93, line=130.5)
    assert not v2._conflicts([tt_no], tt_no_b)
    assert v2._conflicts([tt_no, tt_no_b], gt_no)


def test_multi_leg_flag_off_restores_legacy_units():
    cfg_off = dict(v2.load_cfg(), multi_leg_per_game=False)
    tt1 = _leg("KXNBATEAMTOTAL-26DEC30HOUGSW-HOU95", "yes", 0.89, 0.92)
    tt2 = _leg("KXNBATEAMTOTAL-26DEC30HOUGSW-GSW92", "yes", 0.88, 0.91)
    assert v2.unit(tt1, cfg_off) == v2.unit(tt2, cfg_off) == ("total", "NBA|26DEC30HOUGSW")
    assert v2.unit(tt1, {"multi_leg_per_game": True}) != v2.unit(tt2, {"multi_leg_per_game": True})


def test_period_model_live_vs_shadow_and_calibration():
    assert pm.is_live_period_series("KXNBA1HTOTAL")
    assert pm.is_live_period_series("KXNBA1QSPREAD")
    assert pm.is_live_period_series("KXNCAAMB1H")
    assert not pm.is_live_period_series("KXNHL1PTOTAL")
    assert pm.is_shadow_period_series("KXNHL1PTOTAL")

    # Full-game NBA samples -> 1H & 1Q samples are deterministic and properly scaled
    rng = np.random.default_rng(7)
    fg = np.column_stack([rng.normal(114, 11, 2000), rng.normal(110, 11, 2000)])
    s1h = pm.period_samples_from_full(fg, "NBA", "1H", key="test_game")
    s1h_b = pm.period_samples_from_full(fg, "NBA", "1H", key="test_game")
    assert np.allclose(s1h, s1h_b)
    assert 52.0 < float(np.mean(s1h[:, 0])) < 62.0
    s1q = pm.period_samples_from_full(fg, "NBA", "1Q", key="test_game")
    assert 24.0 < float(np.mean(s1q[:, 0])) < 33.0

    # NHL 1P abstains unless allow_shadow=True
    nhl_fg = np.column_stack([rng.poisson(3.2, 1000), rng.poisson(2.8, 1000)])
    assert pm.period_samples_from_full(nhl_fg, "NHL", "1P", key="nhl_test") is None
    assert pm.period_samples_from_full(nhl_fg, "NHL", "1P", key="nhl_test", allow_shadow=True) is not None

    # NCAAB 1H analytical moments: mean total ~47% of full-game
    mt, st, mm, sm = pm.ncaab_1h_moments(145.0, 14.0, 6.0, 10.0)
    assert 65.0 < mt < 72.0 and st > 6.0
    assert 2.0 < mm < 4.5 and sm > 5.0


def test_game_line_model_and_prewarm_period_parsing():
    # Live calibrated periods parse cleanly
    p1 = glm.parse_ticker("KXNBA1HTOTAL-26DEC30HOUGSW-130")
    assert p1 is not None and p1["period"] == "1H" and p1["kind"] == "TOTAL"
    p2 = glm.parse_ticker("KXNBA1QSPREAD-26DEC30HOUGSW-HOU8")
    assert p2 is not None and p2["period"] == "1Q" and p2["kind"] == "SPREAD"
    p3 = glm._ncaab_parse("KXNCAAMB1HTOTAL-26DEC30OREOSU-82")
    assert p3 is not None and p3["period"] == "1H" and p3["kind"] == "TOTAL"
    # NHL 1P abstains from live
    assert glm.parse_ticker("KXNHL1PTOTAL-26DEC30NYRBUF-3") is None
    # prewarm_pool market_kind
    assert pw.market_kind("KXNBA1HTOTAL") == "game_total"
    assert pw.market_kind("KXNBA1QSPREAD") == "spread"
    assert pw.market_kind("KXNCAAMB1H") == "moneyline"
    assert pw.market_kind("KXNHL1PTOTAL") is None


def test_mandatory_gate_rejects_live_market_price_source():
    leg = _leg("KXNBAPTSPROT-26DEC30HOUGSW-HOUKDURANT7-10", "yes", 0.90, 0.90,
               model_source="live_market_price", model_generated="2026-12-30T16:00:00Z")
    mp, gen, src, note = mmg.recorded_model(leg)
    assert mp is None and "non_model_source_rejected" in note


def test_side_first_gate_parses_period_series():
    info = sfg.parse({"ticker": "KXNBA1HTOTAL-26DEC30HOUGSW-130"})
    assert info is not None and info["period"] == "1H" and info["kind"] == "total"
    info2 = sfg.parse({"ticker": "KXNCAAMB1HSPREAD-26DEC30OREOSU-ORE10"})
    assert info2 is not None and info2["period"] == "1H" and info2["kind"] == "spread"
