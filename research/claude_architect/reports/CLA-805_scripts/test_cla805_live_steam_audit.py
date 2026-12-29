"""Unit tests for cla805_live_steam_audit (run: python3 -m pytest -q test_cla805_live_steam_audit.py).

NOT EXECUTED in the CLA-805 runner (python3 refused). Expected values were checked by the jq
replay in README.md, which reproduces evaluate_leg on fixtures F1-F8 (all 8 match).
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import cla805_live_steam_audit as m  # noqa: E402


def prot(**kw):
    base = {"ticker": "KXNBAREBPROT-26DEC28NOPTOR-TORJPOELTL7-4", "side": "yes", "sport": "NBA",
            "leg_type": "prot_yes_floor", "protected": True, "player": "Jakob Poeltl", "phase": "pregame",
            "side_bid": 0.96, "side_ask": 0.97, "best_p": 0.97, "prob_source": "model", "rank_p": 0.97}
    base.update(kw)
    return base


def team(**kw):
    base = {"ticker": "KXNBASPREAD-26DEC28MINDEN-MIN23", "side": "no", "sport": "NBA",
            "leg_type": "spread_no", "protected": False, "phase": "pregame", "side_bid": 0.97,
            "side_ask": 0.98, "best_p": 0.989, "prob_source": "sharp", "sharp_age_min": 19.6, "rank_p": 0.9845}
    base.update(kw)
    return base


def test_f1_clean_prot_passes_and_p_use_is_mid():
    r = m.evaluate_leg(prot(), screen={"side_bid": 0.96, "side_ask": 0.97})
    assert r.action_live_rules == "PASS" and r.action_shadow == "PASS"
    assert r.steam_c == 0 and r.steam_source == "POOL_SNAPSHOT"
    assert abs(r.p_use - 0.965) < 1e-9 and r.rank_p_mid == r.p_use


def test_f2_prot_under_955_is_swap():
    r = m.evaluate_leg(prot(side_bid=0.86, side_ask=0.88, best_p=0.91))
    assert "F2_PROT_UNDER_955" in r.flags and r.action_live_rules == "SWAP"


def test_f3_s769_1_is_audit_only_and_steam_against_is_requote():
    # team leg, price fell 3c since the screen, best_p 6c above the mid
    r = m.evaluate_leg(team(side_bid=0.89, side_ask=0.90, best_p=0.955), screen={"side_bid": 0.92, "side_ask": 0.93})
    assert r.steam_c == -3 and r.gap_c == 6
    assert r.audit["S769_1_steam_against_model_above"] is True
    assert r.action_live_rules == "PASS"          # S769-1 is not a veto
    assert r.action_shadow == "REQUOTE"           # steam against triggers a fresh GET only


def test_f4_player_no_blocked():
    r = m.evaluate_leg(prot(side="no", protected=False, leg_type="player_no"))
    assert "G7_PLAYER_NO" in r.flags and r.action_live_rules == "BLOCK"


def test_f5_ncaab_blocked():
    r = m.evaluate_leg(team(sport="NCAAB"))
    assert "G7_NCAAB" in r.flags and r.action_live_rules == "BLOCK"


def test_f6_wide_book_requote_and_no_steam():
    r = m.evaluate_leg(team(side_bid=0.80, side_ask=0.90), screen={"side_bid": 0.90, "side_ask": 0.91})
    assert r.mid is None and "INVALID_BOOK" in r.flags and r.action_live_rules == "REQUOTE"
    assert r.steam_source == "NOT_EVALUATED"


def test_f7_twin_fallback_for_prot():
    q = [{"t": "2026-12-28T10:00:00", "a": 0.97, "b": 0.96}, {"t": "2026-12-28T11:30:00", "a": 0.95, "b": 0.94}]
    r = m.evaluate_leg(prot(side_bid=0.94, side_ask=0.95), screen=None, twin_quotes=q,
                       screen_ts="2026-12-28T10:10:00", now_ts="2026-12-28T11:40:00")
    assert r.steam_source == "PROT_TWIN_TRACKER" and r.steam_c == -2
    assert m.twin_key(prot()) == "KXNBAREB-26DEC28NOPTOR-TORJPOELTL7-4:yes"


def test_f8_live_phase_blocked_and_stale_sharp_warns():
    assert m.evaluate_leg(team(phase="live")).action_live_rules == "BLOCK"
    r = m.evaluate_leg(team(sharp_age_min=45.0))
    assert "SHARP_STALE" in r.flags and r.action_shadow == "WARN"


def test_cent_rounding_float_trap():
    assert m._c(0.885 - 0.905) == -2 and m._c(0.905 - 0.885) == 2 and m._c(0.0) == 0


def test_screen_snapshot_lag_window():
    snaps = [{"generated_pt": "2026-12-28T08:10:00-08:00"}, {"generated_pt": "2026-12-28T10:05:57-08:00"},
             {"generated_pt": "2026-12-28T11:21:00-08:00"}]
    s = m.pick_screen_snapshot(snaps, "2026-12-28T11:40:44-08:00")
    assert s["generated_pt"].startswith("2026-12-28T10:05")   # 95 min lag; 11:21 is too recent, 08:10 too old


def test_dabble_never_short_and_one_leg_per_player():
    rows = [m.asdict(m.evaluate_leg(prot(ticker="KXNBAPTSPROT-26DEC28NOPTOR-P%02dX10-%d" % (i, k))))
            for i in range(10) for k in (1, 2)]
    assert m.dabble_order(rows) == []            # only 10 distinct players: no short slip
    rows = [m.asdict(m.evaluate_leg(prot(ticker="KXNBAPTSPROT-26DEC28NOPTOR-P%sX10-1" % chr(65 + i))))
            for i in range(20)]
    slip = m.dabble_order(rows)
    assert len(slip) == 16


def test_selection_alarm():
    placed = [{"y": 0 if i < 15 else 1, "mid": 0.8, "g": "g%d" % i, "audit": {"S769_1_steam_against_model_above": True}}
              for i in range(30)]
    univ = [{"y": 1 if i % 5 else 0, "mid": 0.8, "g": "u%d" % i, "audit": {"S769_1_steam_against_model_above": True}}
            for i in range(200)]
    out = m.selection_alarm(placed, univ)
    assert out["alarm"] is True and abs(out["universe"]["gap_pp"]) < 1e-9
