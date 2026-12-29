#!/usr/bin/env python3
"""Unit tests for qh3_index.py (CLA-258). Run: python3 -m pytest -q test_qh3_index.py -p no:cacheprovider

Synthetic fixtures cover the definitions; the last block checks invariants on the real starter files and
is skipped when they are not on disk."""
import copy
import json
import math
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qh3_index as q  # noqa: E402

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "freebuff_runs", "fbq529_work")


def start(game_pk, team, pitcher, date, bf, pit, runs, outs=None, k=4, season=None, name=None):
    return {"game_pk": game_pk, "team_id": team, "pitcher_id": pitcher, "date": date, "season": season or int(date[:4]),
            "bf": bf, "pit": pit, "runs": runs, "outs": outs if outs is not None else max(bf - 6, 0), "k": k,
            "home": 1, "name": name or "Pitcher %d" % pitcher}


# ---- 1. start labels ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("bf,pit,runs,outs,cls", [
    (9, 40, 0, 9, "opener"),          # both opener bounds inclusive
    (9, 41, 0, 9, "early_short"),     # 41 pitches: not an opener
    (10, 30, 0, 9, "early_short"),    # 10 batters: not an opener
    (14, 70, 5, 8, "early_ko"),
    (17, 80, 2, 12, "early_short"),   # one batter short of the window
    (18, 80, 2, 14, "qh3"),           # window lower bound, clean, under the pitch cap
    (21, 95, 2, 15, "qh3"),           # window upper bound and pitch cap inclusive
    (21, 96, 2, 15, "pc3"),           # 96 pitches: pitch-count exit, not a quick hook
    (20, 85, 3, 13, "ko3"),           # three runs: knock-out
    (22, 90, 1, 16, "normal"),
    (24, 99, 4, 16, "normal"),
    (25, 100, 1, 19, "long3"),        # long-leash lower bound
    (30, 110, 0, 24, "long3"),
])
def test_classify_start(bf, pit, runs, outs, cls):
    lab = q.classify_start(bf, pit, runs, outs)
    assert lab["exit_class"] == cls
    assert lab["exit_class"] in q.EXIT_CLASSES
    assert lab["qh3"] + lab["ko3"] + lab["pc3"] == lab["exit_w3"]      # window exits split three ways
    assert not (lab["opener"] and lab["elig"])
    assert lab["short10"] == int(outs < 10)


def test_long_and_window_are_disjoint_and_need_eligibility():
    for bf in range(0, 40):
        lab = q.classify_start(bf, 90, 1, 15)
        assert not (lab["exit_w3"] and lab["long3"])
        if lab["exit_w3"] or lab["long3"]:
            assert lab["elig"] == 1


# ---- 2. leash bucket and shrinkage arithmetic --------------------------------------------------------------
@pytest.mark.parametrize("mean_pit,n,exp", [(None, 0, "unk"), (95.0, 2, "unk"), (79.9, 3, "b0"), (80.0, 3, "b1"),
                                            (89.9, 5, "b1"), (90.0, 5, "b2"), (97.9, 9, "b2"), (98.0, 10, "b3")])
def test_leash_bucket(mean_pit, n, exp):
    assert q.leash_bucket(mean_pit, n) == exp


def test_shrunk_index_hand_example():
    # previous season 24 observed on 19 expected -> r_prev = 44/39; current 8 on 5 -> (8 + 10*44/39)/15
    assert q.shrunk_index(8, 5, 24, 19) == pytest.approx((8 + 10 * 44 / 39) / 15)
    assert q.shrunk_index(0, 0, 0, 0) == pytest.approx(1.0)           # no history: league-typical
    assert q.shrunk_index(0, 0, 30, 20) == pytest.approx(50 / 40)      # season opener = previous-season ratio
    assert q.shrunk_index(3, 3, 0, 0) == pytest.approx(1.0)            # observed = expected stays at 1
    assert q.clip_log(100.0) == pytest.approx(math.log(5.0)) and q.clip_log(0.01) == pytest.approx(math.log(0.2))


def test_norm_name_folds_accents_and_punctuation():
    assert q.norm_name("José Berríos") == "joseberrios"
    assert q.norm_name("Hyun Jin Ryu") == q.norm_name("Hyun-Jin Ryu") == "hyunjinryu"
    assert q.norm_name(None) == ""


# ---- 3. as-of behaviour ------------------------------------------------------------------------------------
def season_fixture():
    """Team 1 pulls clean starters early; team 2 lets them go deep. Four pitchers each, 40 dates."""
    rows, gp = [], 1000
    for d in range(40):
        date = "2025-%02d-%02d" % (4 + d // 28, 1 + d % 28)
        rows.append(start(gp, 1, 100 + d % 4, date, 19, 82, 1)); gp += 1
        rows.append(start(gp, 2, 200 + d % 4, date, 27, 104, 1)); gp += 1
        rows.append(start(gp, 3, 300 + d % 4, date, 23, 92, 2)); gp += 1
    return rows


def test_index_separates_quick_hook_and_long_leash_teams():
    rows, state = q.build_asof(season_fixture())
    f1 = state.features(1, 100, 2025)
    f2 = state.features(2, 200, 2025)
    f3 = state.features(3, 300, 2025)
    assert f1["qh3_idx"] > f3["qh3_idx"] >= f2["qh3_idx"]        # teams 2 and 3 never quick-hook
    assert f2["long3_idx"] > f3["long3_idx"] >= f1["long3_idx"]
    assert f1["qh3_idx"] > 1.0 and f2["long3_idx"] > 1.0
    assert f1["qh3_idx_c"] > 1.0 > f2["qh3_idx_c"] and f2["long3_idx_c"] > 1.0 > f1["long3_idx_c"]
    assert state.n_starts == len(rows) == 120


def test_centring_removes_a_league_wide_shift():
    """Season 1: nobody is pulled early. Season 2: every team is, equally. The uncentred index calls every
    team a quick-hook team; the centred index moves each of them back toward league-typical."""
    rows, gp = [], 1
    for season, bf, pit in ((2024, 23, 92), (2025, 19, 82)):
        for d in range(40):
            date = "%d-%02d-%02d" % (season, 4 + d // 28, 1 + d % 28)
            for team in (1, 2, 3):
                rows.append(start(gp, team, team * 100 + d % 4, date, bf, pit, 1)); gp += 1
    _, state = q.build_asof(rows)
    fs = [state.features(t, t * 100, 2025) for t in (1, 2, 3)]
    assert fs[0]["qh3_idx"] == pytest.approx(fs[1]["qh3_idx"]) == pytest.approx(fs[2]["qh3_idx"])
    for f in fs:
        assert f["qh3_idx"] > 1.5 and f["lg_qh3_idx"] > 1.5
        assert abs(math.log(f["qh3_idx_c"])) < 0.7 * abs(math.log(f["qh3_idx"]))


def test_first_row_of_history_is_league_typical():
    rows, _ = q.build_asof(season_fixture())
    first = rows[0]
    assert first["qh3_idx"] == pytest.approx(1.0) and first["long3_idx"] == pytest.approx(1.0)
    assert first["leash_bucket"] == "unk" and first["prior_placeholder"] == 1
    assert first["e_qh"] == pytest.approx(q.PLACEHOLDER_QH)


def test_no_leak_truncation_invariance():
    """Features of a date must not change when later dates are removed from the input."""
    full = season_fixture()
    rows_full, _ = q.build_asof(full)
    cut = "2025-04-20"
    rows_cut, _ = q.build_asof([r for r in full if r["date"] <= cut])
    a = {(r["game_pk"], r["team_id"]): r for r in rows_full if r["date"] <= cut}
    b = {(r["game_pk"], r["team_id"]): r for r in rows_cut}
    assert a.keys() == b.keys() and len(a) > 30
    for k in a:
        assert a[k] == b[k]


def test_no_leak_same_date_and_doubleheader():
    """Two games of one team on one date see the same state; the outcome of game 1 is not in game 2."""
    base = [start(1, 1, 10, "2025-04-01", 19, 80, 0), start(2, 1, 11, "2025-04-02", 19, 80, 0)]
    dh_a = base + [start(3, 1, 12, "2025-04-03", 19, 80, 0), start(4, 1, 13, "2025-04-03", 30, 110, 0)]
    dh_b = base + [start(3, 1, 12, "2025-04-03", 30, 110, 9), start(4, 1, 13, "2025-04-03", 30, 110, 0)]
    ra, _ = q.build_asof(dh_a)
    rb, _ = q.build_asof(dh_b)
    ga = [r for r in ra if r["game_pk"] == 4][0]
    gb = [r for r in rb if r["game_pk"] == 4][0]
    for k in ("qh3_idx", "long3_idx", "qh3_num", "qh3_exp", "e_qh", "u_tto3", "u_short10"):
        assert ga[k] == gb[k], k
    # and a start never contributes to its own features
    own = [r for r in ra if r["game_pk"] == 1][0]
    assert own["qh3_num"] == 0 and own["qh3_exp"] == 0 and own["p_n_starts"] == 0


def test_dates_must_increase():
    st = q.QuickHookState()
    st.apply_date("2025-04-02", [start(1, 1, 10, "2025-04-02", 19, 80, 0)])
    with pytest.raises(ValueError):
        st.apply_date("2025-04-02", [start(2, 1, 11, "2025-04-02", 19, 80, 0)])
    with pytest.raises(ValueError):
        st.apply_date("2025-04-01", [start(3, 1, 12, "2025-04-01", 19, 80, 0)])


def test_openers_and_early_exits_stay_out_of_the_index_denominator():
    rows = [start(i, 1, 10 + i % 3, "2025-04-%02d" % (i + 1), 6, 25, 0, outs=6) for i in range(10)]      # openers
    rows += [start(20 + i, 1, 10 + i % 3, "2025-05-%02d" % (i + 1), 12, 60, 5, outs=7) for i in range(10)]  # early KOs
    _, state = q.build_asof(rows)
    f = state.features(1, 10, 2025)
    assert f["qh3_elig"] == 0 and f["qh3_exp"] == 0 and f["qh3_idx"] == pytest.approx(1.0)
    assert f["u_short10"] > 0.5                                   # but the short-start rate sees all 20


def test_new_season_starts_from_previous_season_ratio():
    rows, state = q.build_asof(season_fixture())
    prev = state.features(1, 100, 2025)
    nxt = state.features(1, 100, 2026)
    assert nxt["qh3_num"] == 0 and nxt["qh3_exp"] == 0
    assert nxt["qh3_num_prev"] == prev["qh3_num"] and nxt["qh3_exp_prev"] == pytest.approx(prev["qh3_exp"])
    assert nxt["qh3_idx"] == pytest.approx((prev["qh3_num"] + q.M_PREV) / (prev["qh3_exp"] + q.M_PREV))
    assert state.features(1, 100, 2027)["qh3_idx"] == pytest.approx(1.0)   # two seasons on: no carry-over


def test_manager_change_resets_the_index():
    look = q.manager_lookup_from_rows([
        {"team_id": 1, "manager_id": "A", "from_date": "2025-01-01", "to_date": "2025-04-20"},
        {"team_id": 1, "manager_id": "B", "from_date": "2025-04-21", "to_date": "2025-12-31"}])
    assert look(1, "2025-04-20") == "A" and look(1, "2025-04-21") == "B" and look(2, "2025-04-21") is None
    full = season_fixture()
    _, st_a = q.build_asof([r for r in full if r["date"] <= "2025-04-20"], look)
    fa = st_a.features(1, 100, 2025, "A")
    fb = st_a.features(1, 100, 2025, "B")
    assert fa["qh3_idx"] > 1.05 and fa["mgr_source"] == "manager" and fa["mgr_key"] == "1|A"
    assert fb["qh3_idx"] == pytest.approx(1.0) and fb["qh3_elig"] == 0 and fb["mgr_key"] == "1|B"
    # team 2 has no manager row: falls back to the team key and is labelled as a proxy
    assert st_a.features(2, 200, 2025, look(2, "2025-04-21"))["mgr_source"] == "team_proxy"


def test_leave_pitcher_out_excludes_only_own_starts():
    rows = []
    for d in range(30):
        date = "2025-04-%02d" % (d + 1)
        if d % 2 == 0:
            rows.append(start(d, 1, 10, date, 19, 82, 1))      # pitcher 10 is always pulled early
        else:
            rows.append(start(d, 1, 11, date, 23, 92, 1))      # pitcher 11 never is
    _, state = q.build_asof(rows)
    f10, f11 = state.features(1, 10, 2025), state.features(1, 11, 2025)
    assert f10["qh3_idx"] == pytest.approx(f11["qh3_idx"])     # the team index is shared
    assert f10["qh3_idx_lpo"] < f10["qh3_idx"] < f11["qh3_idx_lpo"]
    assert f10["p_qh3_idx"] > 1.0 > f11["p_qh3_idx"]
    assert state.features(1, 99, 2025)["qh3_idx_lpo"] == pytest.approx(f10["qh3_idx"])   # a newcomer removes nothing


def test_state_json_round_trip():
    _, state = q.build_asof(season_fixture())
    again = q.QuickHookState.from_json(json.loads(json.dumps(state.to_json())))
    assert again.features(1, 100, 2025) == state.features(1, 100, 2025)
    assert again.features(2, 201, 2026) == state.features(2, 201, 2026)
    nxt = [start(9001, 1, 100, "2025-06-01", 19, 80, 1)]
    assert again.apply_date("2025-06-01", copy.deepcopy(nxt)) == state.apply_date("2025-06-01", copy.deepcopy(nxt))
    with pytest.raises(ValueError):
        q.QuickHookState.from_json({"schema": "something.else"})


# ---- 4. flags, shadow rows, leg annotation -----------------------------------------------------------------
CUTS = {"fit_through_season": 2025, "log_qh3": [-0.05, 0.05], "log_long3": [-0.04, 0.04]}


def feat(qh3_pct=0.5, long3_pct=0.5, u_short10=0.10, raw_qh3=0.0, raw_long3=0.0):
    """Feature block with the cross-team rank set by hand (raw_* are the uncentred log indices)."""
    _, st = q.build_asof(season_fixture())
    f = st.features(3, 300, 2025)
    f.update({"qh3_pct": qh3_pct, "long3_pct": long3_pct, "u_short10": u_short10,
              "log_qh3": raw_qh3, "log_long3": raw_long3})
    return f


def test_flags_use_rank_thirds_by_default_and_cut_points_only_on_request():
    f = feat(qh3_pct=0.5, raw_qh3=0.20)                 # league drift pushed the uncentred value over its cut
    assert q.flags_for(f) == []
    assert q.flags_for(f, CUTS, prereg=True) == [q.FLAG_QUICK]
    row = q.shadow_row("2026-04-10", 1, 3, 300, "A B", f, CUTS, "2026-04-09")
    assert row["flags"] == [] and row["flags_uncentred_prereg"] == [q.FLAG_QUICK]


def test_flags():
    assert q.flags_for(feat()) == []
    assert q.flags_for(feat(qh3_pct=0.10, long3_pct=0.90)) == [q.FLAG_LONG]
    assert q.flags_for(feat(qh3_pct=0.50, long3_pct=0.90)) == []                  # needs the low quick-hook third too
    assert q.flags_for(feat(qh3_pct=0.70)) == [q.FLAG_QUICK]
    assert q.flags_for(feat(qh3_pct=2.0 / 3)) == []                               # the upper third is strict
    assert q.flags_for(feat(u_short10=0.151)) == [q.FLAG_SHORT]
    assert q.flags_for(feat(u_short10=0.15)) == []                                # strict inequality
    assert [q.pct_tercile(p) for p in (0.0, 1.0 / 3, 0.34, 2.0 / 3, 0.67, 1.0)] == [0, 0, 1, 1, 2, 2]
    assert q.tercile(-0.05, CUTS["log_qh3"]) == 0 and q.tercile(0.0, CUTS["log_qh3"]) == 1 and q.tercile(0.051, CUTS["log_qh3"]) == 2


def test_rank_percentiles_across_teams():
    """Team 1 is the only quick-hook team and team 2 the only long-leash team of the fixture."""
    _, state = q.build_asof(season_fixture())
    pct = state.team_pct_table(2025)
    assert sorted(pct) == ["1", "2", "3"]
    assert pct["1"]["qh3_pct"] == pytest.approx(2.5 / 3) and pct["2"]["long3_pct"] == pytest.approx(2.5 / 3)
    assert pct["2"]["qh3_pct"] == pct["3"]["qh3_pct"] == pytest.approx(1.0 / 3)      # tied at the bottom: mid-rank
    f2 = state.features(2, 200, 2025, None, pct)
    assert q.flags_for(f2) == [q.FLAG_LONG]
    assert q.flags_for(state.features(1, 100, 2025, None, pct)) == [q.FLAG_QUICK]
    assert q.flags_for(state.features(3, 300, 2025, None, pct)) == []
    assert state.features(9, 900, 2025, None, pct)["qh3_pct"] == 0.5                 # unknown team: neutral
    assert q.QuickHookState().team_pct_table(2025) == {}                             # empty state: no table


def shadow(**kw):
    return q.shadow_row("2026-04-10", 777, 3, 300, "José Ureña", feat(**kw), CUTS, "2026-04-09",
                        built_at_utc="2026-04-10T15:00:00Z")


def test_shadow_row_is_valid_and_action_is_shadow_only():
    row = shadow(qh3_pct=0.10, long3_pct=0.90)
    assert q.validate_shadow_row(row) == []
    assert row["qh3"]["tercile"] == 0 and row["long3"]["tercile"] == 2 and row["long3"]["pct"] == 0.9
    assert row["action"] == "none_shadow_only" and row["p_adj"] is None and row["sport"] == "MLB"
    assert row["player_norm"] == "joseurena" and row["flags"] == [q.FLAG_LONG]
    assert json.loads(json.dumps(row)) == row                      # JSON-safe


@pytest.mark.parametrize("mutate,err", [
    (lambda r: r.pop("flags"), "missing:flags"),
    (lambda r: r.update(action="veto"), "action"),
    (lambda r: r.update(sport="NBA"), "sport"),
    (lambda r: r.update(state_through="2026-04-10"), "state_not_before_slate"),   # same-day state = leak
    (lambda r: r.update(flags=["made_up"]), "flag:made_up"),
    (lambda r: r.update(schema="cla168.quick_hook.shadow.v1"), "schema"),
    (lambda r: r["qh3"].update(idx=0.0), "qh3.idx"),
    (lambda r: r.update(result={"exit_class": "weird"}), "result.exit_class"),
])
def test_shadow_row_validation_rejects(mutate, err):
    row = shadow()
    mutate(row)
    assert err in q.validate_shadow_row(row)


def test_parse_kalshi_ticker():
    p = q.parse_kalshi_k_ticker("KXMLBKS-26SEP271505CHCBOS-CHCSIMANAGA18-6")
    assert p == {"series": "KXMLBKS", "base_series": "KXMLBKS", "event_ticker": "KXMLBKS-26SEP271505CHCBOS",
                 "player_segment": "CHCSIMANAGA18", "team_code": "CHC", "player_token": "SIMANAGA", "jersey": "18",
                 "rung": 6}
    assert q.parse_kalshi_k_ticker("KXNBAPTS-26DEC27LALBOS-LEBRON-25") is None
    # same key the pre-placement gate derives from the ticker, with or without a *PROT series
    assert q.gate_key("KXMLBKS-26SEP271505CHCBOS-CHCSIMANAGA18-6", "yes") == "chcsimanaga18|KXMLBKS|6|yes"
    assert q.gate_key("KXMLBKSPROT-26SEP271505CHCBOS-CHCSIMANAGA18-6", "yes") == "chcsimanaga18|KXMLBKS|6|yes"
    assert q.gate_key("not-a-ticker", "no") is None


def test_leg_annotation_rules():
    long_sh = shadow(qh3_pct=0.10, long3_pct=0.90)
    quick_sh = shadow(qh3_pct=0.90)
    plain = shadow()
    # NO 9+ strikeouts at a 91c NO ask on a long-leash team: shadow veto, replacement is another pitcher
    a = q.annotate_leg(long_sh, "k", 9, "no", yes_bid=0.09, yes_ask=0.11, ticker="KXMLBKS-26APR101905AAABBB-AAAJURENA5-9")
    assert a["leg_class"] == "no_ceiling" and a["side_ask"] == pytest.approx(0.91) and a["shadow_veto"] is True
    assert a["veto_reasons"] == [q.FLAG_LONG] and a["replacement_rule"] == "different_pitcher_same_leg_class"
    assert a["prot_required"] is False and a["action"] == "none_shadow_only" and a["tight"] is True
    # the same leg without the flag is untouched
    assert q.annotate_leg(plain, "k", 9, "no", yes_bid=0.09, yes_ask=0.11)["shadow_veto"] is False
    # YES 2+ strikeouts floor: *PROT is mandatory, the long flag does not apply to floors
    b = q.annotate_leg(long_sh, "k", 2, "yes", yes_bid=0.91, yes_ask=0.93)
    assert b["leg_class"] == "yes_floor" and b["prot_required"] is True and b["shadow_veto"] is False
    # quick-hook flag touches only outs floors at 13-18 outs, not strikeout floors and not 12 outs
    assert q.annotate_leg(quick_sh, "outs", 15, "yes", yes_bid=0.90, yes_ask=0.92)["veto_reasons"] == [q.FLAG_QUICK]
    assert q.annotate_leg(quick_sh, "outs", 12, "yes", yes_bid=0.90, yes_ask=0.92)["shadow_veto"] is False
    assert q.annotate_leg(quick_sh, "k", 3, "yes", yes_bid=0.90, yes_ask=0.92)["shadow_veto"] is False
    # a leg under 90c on its side is never a floor or ceiling, so it is never vetoed here
    c = q.annotate_leg(long_sh, "k", 7, "no", yes_bid=0.30, yes_ask=0.33)
    assert c["leg_class"] == "mid" and c["shadow_veto"] is False
    # width is rounded before the 5c test (0.85 - 0.80 is under 0.05 in floating point)
    d = q.annotate_leg(plain, "k", 8, "no", yes_bid=0.15, yes_ask=0.20)
    assert d["width"] == 0.05 and d["tight"] is False
    assert q.annotate_leg(plain, "k", 8, "no")["leg_class"] == "unpriced"
    with pytest.raises(ValueError):
        q.annotate_leg(plain, "hits", 5, "yes")


# ---- 5. invariants on the real files (skipped when absent) -------------------------------------------------
@pytest.fixture(scope="module")
def real():
    if not os.path.exists(os.path.join(SRC, "box_starters_2026.parquet")):
        pytest.skip("starter files not on disk")
    starts = q.load_starts(SRC)
    rows, state = q.build_asof(starts)
    return starts, rows, state


def test_real_row_counts_and_label_rates(real):
    starts, rows, state = real
    assert len(rows) == len(starts) == 19174 and state.n_starts == 19174
    by = {}
    for r in rows:
        by.setdefault(r["season"], []).append(r)
    assert sorted(by) == [2023, 2024, 2025, 2026]
    for s, rs in by.items():
        n = len(rs)
        assert 4700 < n < 4900
        assert 0.02 < sum(r["opener"] for r in rs) / n < 0.07
        assert 0.85 < sum(r["elig"] for r in rs) / n < 0.92
        assert 0.10 < sum(r["qh3"] for r in rs) / n < 0.16
        assert 0.24 < sum(r["long3"] for r in rs) / n < 0.32


def test_real_centred_index_is_centred(real):
    """The uncentred index drifts with the league (observed/expected was 1.18 in 2024); the centred one
    must sit at league-typical in every scored season."""
    _, rows, _ = real
    for s in (2024, 2025, 2026):
        rs = [r for r in rows if r["season"] == s]
        el = [r for r in rs if r["elig"]]
        assert abs(sum(r["qh3"] for r in el) / sum(r["e_qh_c"] for r in el) - 1.0) < 0.06
        assert abs(sum(r["long3"] for r in el) / sum(r["e_long_c"] for r in el) - 1.0) < 0.06


def test_real_rank_flags_have_stable_prevalence(real):
    """Rank thirds cannot drift: about a third of starts carry the quick flag in every season."""
    _, rows, _ = real
    for s in (2024, 2025, 2026):
        rs = [r for r in rows if r["season"] == s]
        quick = sum(q.FLAG_QUICK in q.flags_for(r) for r in rs) / len(rs)
        long_ = sum(q.FLAG_LONG in q.flags_for(r) for r in rs) / len(rs)
        assert 0.28 < quick < 0.38 and 0.08 < long_ < 0.30
        assert abs(sum(r["qh3_pct"] for r in rs) / len(rs) - 0.5) < 0.03


def test_real_no_leak_truncation(real):
    starts, rows, _ = real
    cut = "2024-06-15"
    rows_cut, _ = q.build_asof([r for r in starts if r["date"] <= cut])
    a = {(r["game_pk"], r["team_id"]): r for r in rows if r["date"] <= cut}
    assert len(rows_cut) == len(a) > 6000
    for r in rows_cut:
        assert a[(r["game_pk"], r["team_id"])] == r
