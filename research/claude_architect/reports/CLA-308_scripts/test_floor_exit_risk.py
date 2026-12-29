#!/usr/bin/env python3
"""CLA-308 unit tests: floor exit-risk feed and the frozen forward gate.
Run from the repository root:
    python3 -m pytest -q research/claude_architect/reports/CLA-308_scripts/test_floor_exit_risk.py -p no:cacheprovider
"""
import copy
import datetime
import json
import math
import os
import sys

import numpy as np
import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import floor_exit_risk as fer  # noqa: E402
import forward_gate as fg  # noqa: E402

q = fer.q
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
SRC = os.path.join(REPO, "research", "freebuff_runs", "fbq529_work")
OUT = os.path.join(HERE, "out")

NORMAL = dict(bf=24, pit=95, runs=2, outs=18, k=6)
SHORT = dict(bf=12, pit=50, runs=4, outs=7, k=1)      # under 10 outs, under 18 batters, not an opener
OPENER = dict(bf=6, pit=25, runs=0, outs=5, k=1)


def day(i, year=2025):
    return (datetime.date(year, 4, 1) + datetime.timedelta(days=i)).isoformat()


def mk(date, gpk, team, pid, line=NORMAL, home=1):
    r = {"date": date, "game_pk": gpk, "team_id": team, "pitcher_id": pid, "name": "P%d" % pid,
         "season": int(date[:4]), "home": home}
    r.update(line)
    return r


def league(n_teams=30, n_days=60, year=2025):
    """Team 100+t is short every (t+2)-th day, so team 100 has the most short starts and rates are distinct."""
    out = []
    for d in range(n_days):
        for t in range(n_teams):
            line = SHORT if d % (t + 2) == 0 else NORMAL
            out.append(mk(day(d, year), d * 100 + t, 100 + t, (100 + t) * 10 + d % 5, line))
    return out


def two_pitcher_team(n_days=10):
    """One team; pitcher 11 is always short, pitcher 12 never."""
    return [mk(day(d), d, 1, 11 if d % 2 == 0 else 12, SHORT if d % 2 == 0 else NORMAL) for d in range(n_days)]


# ---- arithmetic ----------------------------------------------------------------------------------------------
def test_u_rate_hand_example():
    # prior = (20 + 30*0.10) / (100 + 30) = 23/130 ; rate = (3 + 15*23/130) / (10 + 15)
    assert fer.u_rate(10, 3, 100, 20, 0.10) == pytest.approx((3 + 15 * 23 / 130) / 25)


def test_u_rate_without_history_is_the_league_placeholder():
    assert fer.u_rate(0, 0, 0, 0, 0.10) == pytest.approx(0.10)


def test_start_events_boundaries():
    assert fer.start_events(6, 25, 0, 5) == {"short10": 1, "early18": 1, "opener": 1}
    assert fer.start_events(17, 70, 3, 12) == {"short10": 0, "early18": 1, "opener": 0}
    assert fer.start_events(18, 70, 3, 9) == {"short10": 1, "early18": 0, "opener": 0}
    assert fer.start_events(24, 95, 2, 10)["short10"] == 0


# ---- as-of discipline ----------------------------------------------------------------------------------------
def test_own_rate_equals_cla258_u_short10():
    rows, _ = fer.build_asof(league(8, 30))
    assert max(abs(r["ser_u_short10"] - r["u_short10"]) for r in rows) == 0.0


def test_truncating_the_input_does_not_change_earlier_rows():
    full, _ = fer.build_asof(league(8, 20))
    part, _ = fer.build_asof([r for r in league(8, 20) if r["date"] <= day(9)])
    keys = [k for k in part[0] if k.startswith("ser_")]
    a = {(r["game_pk"], r["team_id"]): [r[k] for k in keys] for r in full if r["date"] <= day(9)}
    b = {(r["game_pk"], r["team_id"]): [r[k] for k in keys] for r in part}
    assert a == b and len(b) == 80


def test_doubleheader_second_game_cannot_see_the_first():
    hist = [mk(day(d), d, 1, 11) for d in range(3)]
    res = []
    for first_line in (SHORT, NORMAL):
        rows, _ = fer.build_asof(hist + [mk(day(5), 50, 1, 12, first_line), mk(day(5), 51, 1, 13)])
        res.append([r for r in rows if r["date"] == day(5)])
    for a, b in zip(res[0], res[1]):
        assert a["ser_u_short10"] == b["ser_u_short10"]
    assert res[0][0]["ser_u_short10"] == res[0][1]["ser_u_short10"]


def test_dates_must_increase():
    st = fer.FloorRiskState()
    st.apply_date(day(1), [mk(day(1), 1, 1, 11)])
    with pytest.raises(ValueError):
        st.apply_date(day(1), [mk(day(1), 2, 1, 12)])
    with pytest.raises(ValueError):
        st.apply_date(day(0), [mk(day(0), 3, 1, 12)])


def test_leaving_the_pitcher_out_removes_only_his_starts():
    _, st = fer.build_asof(two_pitcher_team(10))
    fa = st.features(1, 11, 2025)
    fb = st.features(1, 12, 2025)
    assert fa["ser_u_short10"] == pytest.approx((5 + 15 * 0.10) / 25)        # 5 short of 10
    assert fa["ser_u_short10_lpo"] == pytest.approx((0 + 15 * 0.10) / 20)    # the other pitcher: 0 of 5
    assert fb["ser_u_short10_lpo"] == pytest.approx((5 + 15 * 0.10) / 20)    # the other pitcher: 5 of 5
    assert fa["ser_p_team_n"] == 5 and fb["ser_p_team_n"] == 5


def test_pitcher_own_rate_shrinks_to_the_league_placeholder():
    _, st = fer.build_asof(two_pitcher_team(10))
    fa = st.features(1, 11, 2025)
    fb = st.features(1, 12, 2025)
    assert fa["ser_p_short10"] == pytest.approx((5 + 5 * 0.10) / 10)
    assert fb["ser_p_short10"] == pytest.approx((0 + 5 * 0.10) / 10)
    assert fa["ser_p_last_pit"] == 50 and fb["ser_p_last_bf"] == 24
    new = st.features(1, 99, 2025)
    assert new["ser_p_n"] == 0 and new["ser_p_last_pit"] is None and new["ser_p_short10"] == pytest.approx(0.10)


def test_opener_counts_in_the_team_opener_rate():
    _, st = fer.build_asof([mk(day(d), d, 1, 11, OPENER) for d in range(4)])
    f = st.features(1, 11, 2025)
    assert f["ser_u_open"] == pytest.approx((4 + 15 * 0.04) / 19)
    assert f["ser_u_early18"] == pytest.approx((4 + 15 * 0.11) / 19)


def test_new_season_opens_from_last_seasons_rate():
    _, st = fer.build_asof(league(30, 60))
    f = st.features(100, 555, 2026)                # team 100 was short on 30 of 60 days
    assert f["ser_u_short10"] == pytest.approx((30 + 30 * 0.10) / 90)
    assert f["ser_team_n_cur"] == 0 and f["ser_team_n_prev"] == 60


def test_state_round_trip_and_schema_guard():
    _, st = fer.build_asof(league(30, 20))
    st2 = fer.FloorRiskState.from_json(json.loads(json.dumps(st.to_json())))
    t1, t2 = st.team_short_table(2025), st2.team_short_table(2025)
    assert t1 == t2
    assert st.features(103, 1033, 2025, None, t1) == st2.features(103, 1033, 2025, None, t2)
    bad = st.to_json()
    bad["schema"] = "something.else"
    with pytest.raises(ValueError):
        fer.FloorRiskState.from_json(bad)


# ---- rank and flag -------------------------------------------------------------------------------------------
def test_exactly_six_of_thirty_teams_are_flagged():
    _, st = fer.build_asof(league(30, 60))
    t = st.team_short_table(2025)
    assert sorted(int(k) for k, v in t.items() if v["flag"]) == [100, 101, 102, 103, 104, 105]
    assert sorted(v["rank"] for v in t.values()) == list(range(1, 31))
    assert all(v["n_teams"] == 30 for v in t.values())


def test_ties_are_broken_by_team_id():
    starts = [mk(day(d), d * 100 + t, 100 + t, 1000 + t) for d in range(3) for t in range(30)]
    _, st = fer.build_asof(starts)
    t = st.team_short_table(2025)
    assert sorted(int(k) for k, v in t.items() if v["flag"]) == [100, 101, 102, 103, 104, 105]
    assert all(v["pct"] == 0.5 for v in t.values())


def test_fewer_known_teams_flag_a_fifth_rounded_down():
    _, st = fer.build_asof(league(10, 20))
    assert sum(v["flag"] for v in st.team_short_table(2025).values()) == 2
    assert fer.FloorRiskState().team_short_table(2025) == {}


def test_unknown_team_is_neutral_and_unflagged():
    _, st = fer.build_asof(league(30, 20))
    f = st.features(999, 1, 2025, None, st.team_short_table(2025))
    assert f["ser_flag"] is False and f["ser_rank"] is None and f["ser_pct"] == 0.5


# ---- shadow row ----------------------------------------------------------------------------------------------
ZC = {"mu": 0.0888, "sd": 0.0456}


def _shadow(team=100, flagged_state=None):
    _, st = flagged_state or fer.build_asof(league(30, 60))
    tab = st.team_short_table(2026)
    f = st.features(team, team * 10 + 1, 2026, None, tab, st.q.team_pct_table(2026))
    return fer.shadow_row("2026-04-01", 900001, team, team * 10 + 1, "José Álvarez-Smith", f, st.last_date, ZC)


def test_shadow_row_is_valid_and_keeps_probabilities_null():
    row = _shadow(100)
    assert fer.validate_shadow_row(row) == []
    assert row["flags"] == [fer.FLAG_SHORT6] and row["team"]["short_rank"] == 1
    assert row["p_base"] is None and row["p_adj"] is None and row["action"] == "none_shadow_only"
    assert row["player_norm"] == "josealvarezsmith" and row["mgr_source"] == "team_proxy"
    assert row["team"]["u_short10_z"] == pytest.approx((row["team"]["u_short10"] - ZC["mu"]) / ZC["sd"], abs=1e-3)
    assert _shadow(120)["flags"] == []
    json.dumps(row)


@pytest.mark.parametrize("mutate,err", [
    (lambda r: r.update(action="veto"), "action"),
    (lambda r: r.update(sport="NBA"), "sport"),
    (lambda r: r.update(asof="same_day"), "asof"),
    (lambda r: r.update(state_through="2026-04-01"), "state_through_not_before_slate"),
    (lambda r: r.update(flags=["made_up_flag"]), "unknown_flag:made_up_flag"),
    (lambda r: r.update(flags=[]), "flag_rank_mismatch"),
    (lambda r: r.update(p_adj=0.91), "probability_fields_must_stay_null"),
    (lambda r: r.update(result={"exit_class": "walked_off"}), "result.exit_class"),
    (lambda r: r["team"].update(u_short10=1.4), "team.u_short10"),
    (lambda r: r["team"].update(short_rank=31), "team.short_rank"),
])
def test_validator_rejects_corruptions(mutate, err):
    row = copy.deepcopy(_shadow(100))
    mutate(row)
    assert err in fer.validate_shadow_row(row)


# ---- leg annotation ------------------------------------------------------------------------------------------
TICKER = "KXMLBKS-26SEP271505CHCBOS-CHCSIMANAGA18-3"


def test_flagged_yes_floor_gets_the_shadow_caution_and_keeps_prot():
    a = fer.annotate_floor_leg(_shadow(100), "k", 3, "yes", yes_bid=0.88, yes_ask=0.91, ticker=TICKER)
    assert a["gate_leg"] and a["shadow_veto"] and a["veto_reasons"] == [fer.FLAG_SHORT6]
    assert a["prot_required"] is True and a["action"] == "none_shadow_only"
    assert a["replacement_rule"] == "different_pitcher_same_leg_class"
    assert a["gate_key"] == "chcsimanaga18|KXMLBKS|3|yes" and a["leg_key"] == TICKER + "|yes"
    assert a["side_mid"] == pytest.approx(0.895) and a["width"] == 0.03 and a["tight"] is True


def test_no_caution_off_the_frozen_leg_set():
    sh = _shadow(100)
    assert not fer.annotate_floor_leg(sh, "k", 3, "yes", 0.80, 0.84, TICKER)["shadow_veto"]        # ask under 85c
    wide = fer.annotate_floor_leg(sh, "k", 3, "yes", 0.85, 0.90, TICKER)                           # exactly 5c wide
    assert wide["tight"] is False and not wide["gate_leg"] and not wide["shadow_veto"]
    assert not fer.annotate_floor_leg(sh, "outs", 15, "yes", 0.88, 0.91)["shadow_veto"]            # outs leg
    assert not fer.annotate_floor_leg(_shadow(120), "k", 3, "yes", 0.88, 0.91, TICKER)["shadow_veto"]  # unflagged team
    assert not fer.annotate_floor_leg(sh, "k", 3, "yes")["shadow_veto"]                            # unpriced


def test_no_side_is_a_placebo_leg_never_cautioned():
    a = fer.annotate_floor_leg(_shadow(100), "k", 8, "no", yes_bid=0.08, yes_ask=0.10, ticker=TICKER)
    assert a["side_ask"] == pytest.approx(0.92) and a["side_bid"] == pytest.approx(0.90)
    assert a["placebo_leg"] and not a["gate_leg"] and not a["shadow_veto"] and a["prot_required"] is False


def test_dabble_style_leg_without_ticker_and_bad_inputs():
    a = fer.annotate_floor_leg(_shadow(100), "k", 4, "yes")
    assert a["leg_key"] == "josealvarezsmith_k_4|yes" and a["gate_key"] is None and a["leg_class"] == "unpriced"
    with pytest.raises(ValueError):
        fer.annotate_floor_leg(_shadow(100), "k", 4, "over")
    with pytest.raises(ValueError):
        fer.annotate_floor_leg(_shadow(100), "hits", 4, "yes")


# ---- post-mortem ---------------------------------------------------------------------------------------------
def test_postmortem_counts_one_row_per_pitcher_game():
    legs = [{"game_pk": 1, "pitcher_id": 1, "hit": 0, "exit_class": "opener"},
            {"game_pk": 1, "pitcher_id": 1, "hit": 1, "exit_class": "opener"},     # second rung, same game: ignored
            {"game_pk": 2, "pitcher_id": 2, "hit": 1, "exit_class": "normal"},
            {"game_pk": 3, "pitcher_id": 3, "hit": 0, "exit_class": "early_ko"},
            {"game_pk": 4, "pitcher_id": 4, "hit": 1, "exit_class": "normal"}]
    pm = fer.postmortem_by_exit_class(legs)
    assert pm["all"] == {"games": 4, "lost": 2, "loss_rate": 0.5}
    assert pm["opener"]["games"] == 1 and pm["opener"]["share_of_losses"] == 0.5
    assert pm["normal"]["loss_rate"] == 0.0 and pm["qh3"]["games"] == 0 and pm["qh3"]["loss_rate"] is None


# ---- statistics ----------------------------------------------------------------------------------------------
def synth_legs(season, beta, seed, n_dates=150, per_date=16, placebo_beta=0.0):
    """Team-level z in [-1.6, 1.6]; the six highest are flagged. logit P(hit) = logit(mid) + beta * z."""
    rng = np.random.default_rng(seed)
    zt = np.linspace(-1.6, 1.6, 30)
    legs = []
    for d in range(n_dates):
        date = "%d-%02d-%02d" % (season, 4 + d // 30, 1 + d % 30)
        for t in rng.choice(30, size=per_date, replace=False):
            for side, b in (("yes", beta), ("no", placebo_beta)):
                mid = float(rng.uniform(0.87, 0.94))
                p = 1.0 / (1.0 + math.exp(-(math.log(mid / (1 - mid)) + b * zt[t])))
                legs.append({"slate_date": date, "team_id": 100 + int(t), "pitcher_id": 1000 + int(t), "game_pk": d * 100 + int(t),
                             "side": side, "stat": "k", "gate_leg": side == "yes", "placebo_leg": side == "no",
                             "side_mid": mid, "side_ask": mid + 0.01, "hit": int(rng.random() < p),
                             "u_short10_z": float(zt[t]), "short_flag": bool(t >= 24), "asof": "prior_dates_only",
                             "state_through": "%d-03-31" % season, "lead_min": 15.0, "graded_from": "box",
                             "action": "none_shadow_only"})
    return legs


def test_offset_logit_recovers_a_planted_slope_and_matches_the_fast_fit():
    g = [a for a in synth_legs(2027, -0.45, 1) if a["gate_leg"]]
    y = np.array([a["hit"] for a in g], float)
    mid = np.array([a["side_mid"] for a in g])
    z = np.array([a["u_short10_z"] for a in g])
    b, se = fg.offset_logit(y, fg.logit(mid), z, [a["slate_date"] for a in g])
    assert abs(b[1] - (-0.45)) < 3 * se[1] and se[1] < 0.1
    assert fg.slope_only(y, fg.logit(mid), z) == pytest.approx(b[1], abs=1e-6)


def test_cluster_bootstrap_difference_is_exact_on_the_point_estimate():
    x = np.array([1.0, 0.0, 1.0, 1.0, 0.0, 0.0])
    a = np.array([1, 1, 1, 0, 0, 0], bool)
    d, se = fg.cboot_diff(x, a, ~a, ["d1", "d2", "d3", "d1", "d2", "d3"])
    assert d == pytest.approx(2 / 3 - 1 / 3) and se > 0
    assert fg.cboot_diff(x, np.zeros(6, bool), ~a, list("abcdef")) == (None, None)


def test_planted_effect_passes_the_gate_in_a_forward_season():
    v = fg.evaluate(synth_legs(2027, -0.45, 11), 2027, pooled_prior=synth_legs(2026, -0.45, 12))
    assert v["F1_slope"]["pass"] and v["F1_slope"]["pass_pooled"] and v["F1b_team_cluster"]["pass"]
    assert v["F2_flag"]["pass"] and v["F2_flag"]["flagged"] >= 400 and v["F3_placebo"]["pass"] and v["F4_hygiene"]["pass"]
    assert v["verdict"] == "eligible_for_blaine_review" and v["action"] == "none_shadow_only"


def test_gate_pass_with_forward_t_under_three_stays_shadow(monkeypatch):
    monkeypatch.setattr(fg, "F5_T_MAX", -1e9)                 # make the forward t-stat rule impossible to meet
    v = fg.evaluate(synth_legs(2027, -0.45, 11), 2027, pooled_prior=synth_legs(2026, -0.45, 12))
    assert v["pass_with_cla308_additions"] and not v["promotable_under_standing_orders"]
    assert v["verdict"] == "gate_passed_forward_t_under_3_keep_shadow"


def test_two_forward_seasons_can_be_pooled():
    legs = synth_legs(2027, -0.45, 11) + synth_legs(2028, -0.45, 13)
    v = fg.evaluate(legs, [2027, 2028], pooled_prior=synth_legs(2026, -0.45, 12))
    assert v["season"] == [2027, 2028] and v["n_gate_legs"] == 2 * 150 * 16
    assert v["F5_standing_order_forward_t3"]["pass"] and v["verdict"] == "eligible_for_blaine_review"
    mixed = fg.evaluate(legs + synth_legs(2026, -0.45, 12), [2026, 2027], pooled_prior=None)
    assert mixed["verdict"] == "in_sample_replay_not_a_forward_result"


def test_no_effect_is_not_promoted():
    v = fg.evaluate(synth_legs(2027, 0.0, 21), 2027, pooled_prior=synth_legs(2026, 0.0, 22))
    assert not v["F1_slope"]["pass"] and v["verdict"] == "not_promoted"


def test_discovery_season_can_never_be_a_forward_result():
    v = fg.evaluate(synth_legs(2026, -0.45, 11), 2026)
    assert v["F1_slope"]["pass_season"] is True
    assert v["verdict"] == "in_sample_replay_not_a_forward_result"
    assert v["pass_frozen_F1_F4"] is False and v["pass_with_cla308_additions"] is False


def test_missing_pooled_file_is_not_a_pass():
    v = fg.evaluate(synth_legs(2027, -0.45, 11), 2027)
    assert v["F1_slope"]["pass_season"] and v["F1_slope"]["pass"] is False and v["verdict"] == "not_promoted"


def test_too_few_flagged_legs_fails_f2():
    v = fg.evaluate(synth_legs(2027, -0.45, 11, n_dates=40), 2027, pooled_prior=synth_legs(2026, -0.45, 12))
    assert v["F2_flag"]["enough_sample"] is False and v["F2_flag"]["pass"] is False and v["verdict"] == "not_promoted"


def test_placebo_effect_on_no_legs_fails_f3():
    v = fg.evaluate(synth_legs(2027, -0.45, 11, placebo_beta=-0.45), 2027, pooled_prior=synth_legs(2026, -0.45, 12))
    assert v["F3_placebo"]["pass"] is False and v["verdict"] == "not_promoted"


def test_hygiene_failures_block_the_gate():
    legs = synth_legs(2027, -0.45, 11)
    legs[0]["state_through"] = legs[0]["slate_date"]
    legs[2]["lead_min"] = 0.0
    legs[4]["action"] = "veto"
    legs[6]["asof"] = "same_day"
    v = fg.evaluate(legs, 2027, pooled_prior=synth_legs(2026, -0.45, 12))
    assert v["F4_hygiene"]["pass"] is False and len(v["F4_hygiene"]["problems"]) == 4
    assert v["verdict"] == "not_promoted"


def test_small_samples_return_insufficient_data():
    assert fg.evaluate(synth_legs(2027, -0.45, 11, n_dates=1), 2027)["verdict"] == "insufficient_data"


def test_team_label_permutation_sees_a_team_effect_and_not_noise():
    dates = sorted({a["slate_date"] for a in synth_legs(2027, 0.0, 31)})
    table = {"dates": dates, "teams": [100 + t for t in range(30)],
             "U": [list(np.linspace(-1.6, 1.6, 30)) for _ in dates]}
    zc = {"mu": 0.0, "sd": 1.0}
    hot = fg.evaluate(synth_legs(2027, -0.45, 31), 2027, synth_legs(2026, -0.45, 32), table, zc, n_perm=300)
    cold = fg.evaluate(synth_legs(2027, 0.0, 31), 2027, synth_legs(2026, 0.0, 32), table, zc, n_perm=300)
    assert hot["F1c_permutation"]["p_one_sided"] <= 0.01 and hot["F1c_permutation"]["pass"]
    assert cold["F1c_permutation"]["p_one_sided"] > 0.05 and not cold["F1c_permutation"]["pass"]
    assert hot["F1c_permutation"]["slope"] == pytest.approx(hot["F1_slope"]["slope_per_sd"], abs=1e-3)


def test_power_table_is_monotone_and_null_false_pass_is_small():
    p = fg.false_pass_and_power(0.0544, 0.0417, 0.0466)
    by = {r["true_slope"]: r for r in p["by_true_slope"]}
    assert by[0.0]["p_pass_F1_and_F1b"] <= by[0.0]["p_pass_F1"] < 0.10
    assert by[0.0]["p_pass_F1"] < by[-0.0667]["p_pass_F1"] < by[-0.1335]["p_pass_F1"]
    assert p["slope_needed_F1"] == pytest.approx(-0.0834, abs=1e-4)


# ---- command line --------------------------------------------------------------------------------------------
def test_update_then_slate_commands(tmp_path):
    _, st = fer.build_asof(league(30, 20))
    sp, cp, pp, up = (str(tmp_path / n) for n in ("state.json", "const.json", "prob.csv", "starts.csv"))
    with open(sp, "w") as fh:
        json.dump(st.to_json(), fh)
    with open(cp, "w") as fh:
        json.dump({"u_short10_z": ZC}, fh)
    with open(up, "w") as fh:
        fh.write("date,game_pk,team_id,pitcher_id,name,season,home,outs,bf,pit,runs,k\n")
        fh.write("%s,7001,100,1001,A,2025,1,7,12,50,4,1\n" % day(25))
        fh.write("%s,7002,129,1291,B,2025,0,18,24,95,2,6\n" % day(25))
    fer.main(["update", "--state", sp, "--starts", up, "--out-state", sp])
    with open(sp) as fh:
        st2 = fer.FloorRiskState.from_json(json.load(fh))
    assert st2.last_date == day(25) and st2.q.n_starts == st.q.n_starts + 2
    with pytest.raises(ValueError):
        fer.main(["update", "--state", sp, "--starts", up, "--out-state", sp])       # same date twice
    with open(pp, "w") as fh:
        fh.write("game_pk,team_id,pitcher_id,name\n900001,100,1001,Max Example\n900001,129,1291,Other Example\n")
    fer.main(["slate", "--state", sp, "--constants", cp, "--probables", pp, "--date", "2026-04-01", "--out", str(tmp_path)])
    rows = fg.read_jsonl(str(tmp_path / "shadow_mlb04b_20260401.jsonl"))
    assert len(rows) == 2 and all(fer.validate_shadow_row(r) == [] for r in rows)
    assert rows[0]["flags"] == [fer.FLAG_SHORT6] and rows[1]["flags"] == [] and rows[0]["state_through"] == day(25)
    with pytest.raises(SystemExit):
        fer.main(["slate", "--state", sp, "--constants", cp, "--probables", pp, "--date", day(25), "--out", str(tmp_path)])


# ---- the real files ------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def real():
    if not os.path.exists(os.path.join(SRC, "box_starters_2026.parquet")):
        pytest.skip("starter box files not on disk")
    starts = q.load_starts(SRC)
    rows, st = fer.build_asof(starts)
    return starts, rows, st


def test_real_row_count_and_exact_parity_with_cla258(real):
    _, rows, _ = real
    assert len(rows) == 19174
    assert max(abs(r["ser_u_short10"] - r["u_short10"]) for r in rows) == 0.0


def test_real_flag_is_a_fifth_of_starts_and_never_more_than_six_teams(real):
    _, rows, _ = real
    for s in (2024, 2025, 2026):
        x = [r for r in rows if r["season"] == s]
        assert 0.19 < sum(r["ser_flag"] for r in x) / len(x) < 0.21
    per_date = {}
    for r in rows:
        if r["ser_flag"]:
            per_date.setdefault(r["date"], set()).add(r["team_id"])
    assert max(len(v) for v in per_date.values()) <= 6


def test_real_no_leak_through_mid_2024(real):
    starts, rows, _ = real
    part, _ = fer.build_asof([r for r in starts if r["date"] <= "2024-06-15"])
    keys = ("ser_u_short10", "ser_u_short10_lpo", "ser_rank", "ser_flag", "ser_p_short10", "ser_p_open", "ser_u_open")
    a = {(r["game_pk"], r["team_id"]): tuple(r[k] for k in keys) for r in rows if r["date"] <= "2024-06-15"}
    b = {(r["game_pk"], r["team_id"]): tuple(r[k] for k in keys) for r in part}
    assert a == b and len(a) > 6000


def test_real_final_state_opens_2027_with_six_flagged_teams(real):
    _, _, st = real
    t = st.team_short_table(2027)
    assert len(t) == 30 and sum(v["flag"] for v in t.values()) == 6 and st.last_date == "2026-09-27"


def test_saved_outputs_are_valid_and_reproduce_cla258():
    res_path = os.path.join(OUT, "results.json")
    if not os.path.exists(res_path):
        pytest.skip("run run_floor_risk_walkforward.py first")
    with open(res_path) as fh:
        res = json.load(fh)
    c = res["kalshi"]["cells"]["yes_floor_85_tight"]
    assert c["all"]["n"] == 3399 and res["kalshi"]["cells"]["yes_floor_90_tight"]["all"]["n"] == 1958
    assert res["kalshi"]["cells"]["no_ceiling_90_tight"]["all"]["n"] == 5241
    assert c["slope_cla258_z_parity"]["slope_per_sd"] == pytest.approx(-0.124, abs=5e-4)       # CLA-258 section 5.6
    assert c["flag_fixed_015_parity"]["n_flag"] == 494
    assert res["gate_replay_2026"]["verdict"] == "in_sample_replay_not_a_forward_result"
    shadows = fg.read_jsonl(os.path.join(OUT, "shadow_mlb04b_2026.jsonl"))
    assert len(shadows) == 4802 and all(fer.validate_shadow_row(r) == [] for r in shadows)
    legs = fg.read_jsonl(os.path.join(OUT, "kalshi_k_gate_legs_2026.jsonl"))
    assert all(a["action"] == "none_shadow_only" and a["prot_required"] == (a["side"] == "yes") for a in legs)
    assert all(a["shadow_veto"] == (a["gate_leg"] and a["short_flag"]) for a in legs)
    assert sum(a["gate_leg"] for a in legs) == 3399
