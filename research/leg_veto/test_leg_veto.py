"""Unit tests for research.leg_veto (GB-219)."""
from pathlib import Path
from research.leg_veto import recalibrate_leg, evaluate_leg, evaluate_pool_shadow
from research.live_snipe.fast_parlay_placer import build_parser


def test_default_placer_flag_is_off():
    args = build_parser().parse_args([])
    assert args.leg_veto_shadow is False


def test_ncaab_total_yes_penalized_and_flagged():
    leg = {
        "market_ticker": "KXNCAAMBTOTAL-26DEC08BUCKUMBC-120",
        "side": "yes",
        "sport": "ncaab",
        "model_p": 0.971,
        "side_ask": 0.92,
    }
    res = evaluate_leg(leg, mode="blend", floor=0.85)
    assert "ncaab_total_yes_overconf" in res["risk_flags"]
    assert "winners_curse_edge_gt_5pp" in res["risk_flags"]
    assert res["p_recal"] < 0.90
    assert res["recommended_action"] == "veto_shadow"


def test_unprotected_yes_prop_recommends_route_to_prot():
    leg = {
        "market_ticker": "KXNBAREB-26DEC20LALBOS-LALAJAMES23-4",
        "side": "yes",
        "sport": "nba",
        "model_p": 0.92,
        "side_ask": 0.91,
    }
    res = evaluate_leg(leg, mode="blend", floor=0.85)
    assert "unprotected_yes_prop_route_to_prot" in res["risk_flags"]
    assert res["recommended_action"] == "route_to_prot"
    assert res["would_keep"] is True


def test_minutes_and_injury_symmetry():
    base_yes = {
        "market_ticker": "KXNBAPTSPROT-26DEC20LALBOS-LALAJAMES23-15",
        "side": "yes",
        "sport": "nba",
        "model_p": 0.90,
        "side_ask": 0.90,
    }
    r_clean = recalibrate_leg(base_yes)
    r_inj_yes = recalibrate_leg({**base_yes, "had_inj_flag": True})
    assert r_inj_yes["p_recal_blend"] < r_clean["p_recal_blend"]

    base_no = {**base_yes, "side": "no"}
    r_no_clean = recalibrate_leg(base_no)
    r_no_inj = recalibrate_leg({**base_no, "had_inj_flag": True})
    assert r_no_inj["p_recal_blend"] > r_no_clean["p_recal_blend"]


def test_shadow_pool_never_mutates_legs(tmp_path: Path):
    pool = [
        {"market_ticker": "KXNCAAMBTOTAL-26DEC08BUCKUMBC-120", "side": "yes", "model_p": 0.97, "side_ask": 0.80},
        {"market_ticker": "KXNBAREBPROT-26DEC20LALBOS-LALAJAMES23-4", "side": "no", "model_p": 0.94, "side_ask": 0.94},
    ]
    before = [dict(x) for x in pool]
    log_file = tmp_path / "shadow.jsonl"
    summary = evaluate_pool_shadow(pool, mode="blend", floor=0.85, label="TEST", log_path=log_file)
    assert pool == before
    assert summary["shadow_only"] is True
    assert summary["n_total"] == 2
    assert summary["n_would_keep"] == 1
    assert summary["n_would_veto"] == 1
    assert log_file.exists()
