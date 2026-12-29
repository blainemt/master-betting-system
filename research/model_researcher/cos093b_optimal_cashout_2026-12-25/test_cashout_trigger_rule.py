"""Unit tests for CoS-093B optimal live cash-out decision rule."""
import math
from cashout_trigger_rule import (
    certainty_equivalent_hold,
    evaluate_cashout,
    kalshi_combo_exit_fee,
    load_config,
    net_cashout_proceeds,
)


def test_kalshi_combo_exit_fee_exact_zero_residual_on_dec25_fills():
    # Exact CoS-093A (abac22f92) verified residuals = $0.000000
    for c, p, exp_fee, exp_net in [
        (1044.88, 0.376, 17.160780, 375.7141),
        (166.66, 0.463, 2.900580, 74.2630),
        (247.52, 0.420, 4.220800, 99.7376),
    ]:
        _, fee, net = net_cashout_proceeds(c, p)
        assert fee == exp_fee
        assert net == exp_net
        assert kalshi_combo_exit_fee(c, p) == exp_fee


def test_certainty_equivalent_matches_closed_form():
    ce = certainty_equivalent_hold(100.0, 1000.0, 0.5, gamma=1.0)
    assert math.isclose(ce, math.sqrt(110000.0) - 100.0, rel_tol=1e-9)
    ce_lin = certainty_equivalent_hold(100.0, 1000.0, 0.4, gamma=0.0)
    assert math.isclose(ce_lin, 400.0, rel_tol=1e-9)


def test_dec25_mzngrathn_triggers_cashout_at_live_bankroll():
    cfg = load_config()
    den_legs = [
        {"ticker": "KXNBATOTAL-26DEC25DENGSW-218", "game": "DENGSW", "live_p": 0.90},
        {"ticker": "KXNBASPREAD-26DEC25DENGSW-GSW12", "game": "DENGSW", "live_p": 0.89},
        {"ticker": "KXNBATEAMTOTAL-26DEC25DENGSW-GSW104", "game": "DENGSW", "live_p": 0.88},
        {"ticker": "KXNBA3PT-26DEC25DENGSW-DENCJOHNSON23-5", "game": "DENGSW", "live_p": 0.94},
        {"ticker": "KXNBAAST-26DEC25DENGSW-DENJMURRAY27-10", "game": "DENGSW", "live_p": 0.88},
        {"ticker": "KXNBAAST-26DEC25DENGSW-DENKDUNN8-8", "game": "DENGSW", "live_p": 0.96},
        {"ticker": "KXNBAREB-26DEC25DENGSW-DENNJOKIC15-16", "game": "DENGSW", "live_p": 0.89},
        {"ticker": "KXNBASTL-26DEC25DENGSW-DENDJONES5-3", "game": "DENGSW", "live_p": 0.90},
    ]
    dec = evaluate_cashout(
        bankroll_usd=8.28,
        stake_usd=11.4466,
        max_payout_usd=1044.88,
        live_bid_usd=1044.88 * 0.376,
        remaining_legs=den_legs,
        config=cfg,
        p_rem_override=0.3771,
    )
    assert dec.action == "CASH_OUT"
    assert dec.net_cashout_usd == 375.7141
    assert dec.fee_usd == 17.16078
    assert dec.delta_log_wealth > 1.5
    assert dec.ev_gap_usd < 0.0
    assert dec.n_volatile_open == 2
    assert dec.n_same_game_extra == 7


def test_holds_on_small_fraction_of_large_bankroll():
    cfg = load_config()
    dec = evaluate_cashout(
        bankroll_usd=10000.0,
        stake_usd=5.0,
        max_payout_usd=10.0,
        live_bid_usd=4.90,
        remaining_legs=[{"ticker": "KXNBATOTAL-GAME1", "game": "GAME1", "live_p": 0.50}],
        config=cfg,
    )
    assert dec.action == "HOLD"
    assert dec.delta_log_wealth < 0.0


def test_holds_on_tiny_bankroll_noise():
    cfg = load_config()
    dec = evaluate_cashout(
        bankroll_usd=500.0,
        stake_usd=1.0,
        max_payout_usd=20.0,
        live_bid_usd=2.0,
        remaining_legs=[{"ticker": "KXNBASTL-G1", "game": "G1", "live_p": 0.12}],
        config=cfg,
    )
    assert dec.action == "HOLD"
    assert any("below_min_bankroll_frac" in r for r in dec.reasons)


def test_anti_lowball_blocks_thin_offer_unless_massive_log_wealth():
    cfg = load_config()
    dec = evaluate_cashout(
        bankroll_usd=200.0,
        stake_usd=2.0,
        max_payout_usd=40.0,
        live_bid_usd=10.0,
        remaining_legs=[{"ticker": "KXNBAPTS-G1", "game": "G1", "live_p": 0.50}],
        config=cfg,
        bid_is_net=True,
    )
    assert dec.action == "HOLD"
    assert any("illiquid_lowball_bid" in r for r in dec.reasons)

    dec_huge = evaluate_cashout(
        bankroll_usd=15.0,
        stake_usd=5.0,
        max_payout_usd=1000.0,
        live_bid_usd=300.0,
        remaining_legs=[{"ticker": "KXNBAPTS-G1", "game": "G1", "live_p": 0.50}],
        config=cfg,
        bid_is_net=True,
    )
    assert dec_huge.action == "CASH_OUT"
    assert any("lowball_overridden_by_large_dlog" in r for r in dec_huge.reasons)


def test_fail_closed_on_bad_inputs():
    cfg = load_config()
    for kwargs in [
        dict(bankroll_usd=0.0, stake_usd=5.0, max_payout_usd=100.0, live_bid_usd=50.0, remaining_legs=[{"live_p": 0.5}]),
        dict(bankroll_usd=50.0, stake_usd=5.0, max_payout_usd=100.0, live_bid_usd=0.0, remaining_legs=[{"live_p": 0.5}]),
        dict(bankroll_usd=50.0, stake_usd=5.0, max_payout_usd=100.0, live_bid_usd=50.0, remaining_legs=[]),
    ]:
        dec = evaluate_cashout(**kwargs, config=cfg)
        assert dec.action == "HOLD"
