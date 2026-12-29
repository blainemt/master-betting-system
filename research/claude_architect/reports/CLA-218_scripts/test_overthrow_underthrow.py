"""Unit tests for the CLA-218 prototype. Run from the repository root:

    python3 -m pytest -q research/claude_architect/reports/CLA-218_scripts/test_overthrow_underthrow.py

All fixtures are synthetic; no file outside this folder is read.
"""
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import overthrow_underthrow as ou  # noqa: E402


# ----------------------------- fixtures ------------------------------------ #
def _play(game, pid, season, week, team, qb, air, outcome, pd_credit=False, hit=0, desc=""):
    return {
        "game_id": game, "play_id": pid, "season": season, "week": week, "game_date": "x",
        "posteam": team, "desc": desc, "play_type": "pass", "sack": 0, "qb_spike": 0,
        "two_point_attempt": 0,
        "complete_pass": int(outcome == "comp"), "incomplete_pass": int(outcome == "inc"),
        "interception": int(outcome == "int"), "qb_hit": hit, "air_yards": air,
        "passer_player_id": qb, "passer_player_name": qb,
        "pass_defense_1_player_id": ("D1" if pd_credit else None),
    }


def _season(qb_profiles, weeks=range(1, 13), season=2025, per_game=40, seed=7):
    """Synthetic league. qb_profiles: {team: (qb, p_untouched_deep, p_reach_deep)}."""
    rng = np.random.default_rng(seed)
    rows, pid = [], 0
    for w in weeks:
        for team, (qb, pu, pr) in qb_profiles.items():
            g = f"{season}_{w:02d}_{team}_OPP"
            for _ in range(per_game):
                pid += 1
                air = float(rng.choice([3, 6, 12, 15, 25, 32]))
                deep = air >= 20
                u = rng.random()
                p_u = pu if deep else 0.15
                p_r = pr if deep else 0.08
                if u < p_u:
                    rows.append(_play(g, pid, season, w, team, qb, air, "inc"))
                elif u < p_u + p_r:
                    rows.append(_play(g, pid, season, w, team, qb, air, "inc", pd_credit=True))
                elif u < p_u + p_r + 0.02:
                    rows.append(_play(g, pid, season, w, team, qb, air, "int"))
                else:
                    rows.append(_play(g, pid, season, w, team, qb, air, "comp"))
    return pd.DataFrame(rows)


@pytest.fixture(scope="module")
def league():
    prof = {"AAA": ("QB_LONG", 0.55, 0.05), "BBB": ("QB_SHORT", 0.15, 0.45),
            "CCC": ("QB_AVG", 0.35, 0.25), "DDD": ("QB_AVG2", 0.35, 0.25)}
    return _season(prof)


def _feats(df, labels=None):
    plays = ou.build_play_table(df, labels)
    qbg = ou.qb_game_counts(plays)
    return plays, qbg, ou.asof_features(qbg)


# ----------------------------- primitives ---------------------------------- #
@pytest.mark.parametrize("air,exp", [(-3, "behind"), (0, "short"), (9, "short"), (9.99, "short"),
                                     (10, "inter"), (19, "inter"), (20, "deep"), (55, "deep"),
                                     (float("nan"), None), (None, None), ("x", None)])
def test_depth_bucket_edges(air, exp):
    assert ou.depth_bucket(air) == exp


@pytest.mark.parametrize("desc,exp", [
    ("(3:10) J.Doe pass incomplete deep right to A.Roe. Pass was overthrown.", "over"),
    ("J.Doe pass incomplete short left to A.Roe (underthrown).", "under"),
    ("J.Doe pass incomplete short right. Thrown away under pressure.", "throwaway"),
    ("J.Doe pass incomplete deep middle to A.Roe (C.Poe).", None),
    ("", None), (None, None)])
def test_text_label(desc, exp):
    assert ou.text_label(desc) == exp


@pytest.mark.parametrize("args,exp", [
    ((1, 0, False, 0), "comp"), ((0, 1, False, 0), "int"), ((0, 1, True, 1), "int"),
    ((0, 0, True, 0), "inc_reach"), ((0, 0, True, 1), "inc_reach"),
    ((0, 0, False, 1), "inc_hit"), ((0, 0, False, 0), "inc_untouched")])
def test_touch_class(args, exp):
    assert ou.touch_class(*args) == exp


# ----------------------------- features ------------------------------------ #
def test_twin_separates_long_and_short_missers(league):
    _, _, f = _feats(league)
    last = f[f["week"] == 12].set_index("team")
    assert last.loc["AAA", "dir_deep"] > 0.5      # misses untouched: long/wide-like
    assert last.loc["BBB", "dir_deep"] < -0.5     # misses reached or intercepted: short-like
    assert abs(last.loc["CCC", "dir_deep"]) < 0.5
    assert last.loc["AAA", "ou_deep"] > last.loc["CCC", "ou_deep"] > last.loc["BBB", "ou_deep"]
    assert set(last["direction_tier"]) == {"twin_only"}


def test_no_history_rows_are_null(league):
    _, _, f = _feats(league)
    w1 = f[f["week"] == 1]
    assert w1["expected_qb_id"].isna().all() and w1["dir_deep"].isna().all()
    w3 = f[f["week"] == 3]   # two prior games = 80 attempts < MIN_WINDOW_ATT
    assert (w3["natt"] == 80).all() and w3["dir_deep"].isna().all()
    assert set(w3["direction_tier"]) == {"none"}
    w5 = f[f["week"] == 5]   # four prior games = 160 attempts
    assert (w5["natt"] == 160).all() and w5["dir_deep"].notna().all()


def test_no_lookahead_changing_the_future_changes_nothing(league):
    _, _, f1 = _feats(league)
    alt = league.copy()
    fut = alt["week"] >= 8
    alt.loc[fut, ["complete_pass", "incomplete_pass", "interception"]] = [0, 1, 0]  # all misses
    _, _, f2 = _feats(alt)
    cols = ["natt", "ou_deep", "ur_deep", "dir_deep", "dir_all", "hit_miss_rate"]
    a = f1[f1["week"] <= 8].sort_values(["team", "week"])[cols].reset_index(drop=True)
    b = f2[f2["week"] <= 8].sort_values(["team", "week"])[cols].reset_index(drop=True)
    pd.testing.assert_frame_equal(a, b)          # week 8 itself uses weeks 1-7 only
    c = f1[f1["week"] == 9]["ou_deep"].to_numpy()
    d = f2[f2["week"] == 9]["ou_deep"].to_numpy()
    assert not np.allclose(c, d)                  # week 9 does see the altered week 8


def test_same_week_games_do_not_feed_the_league_prior(league):
    plays, qbg, _ = _feats(league)
    pri = ou.league_priors_asof(qbg)
    wk1 = min(k for k in pri if k != "_final")
    assert pri[wk1] is None                       # nothing exists before the first week
    alt = qbg.copy()
    alt.loc[alt["t"] == 202506, "u_deep"] += 5
    pri2 = ou.league_priors_asof(alt)
    assert pri[202506]["mu_u_deep"] == pri2[202506]["mu_u_deep"]
    assert pri[202507]["mu_u_deep"] != pri2[202507]["mu_u_deep"]


def test_shrinkage_pulls_small_samples_to_the_league_rate():
    prior = {"mu_u_deep": 0.30}
    assert ou._shrunk(0, 0, 0.30, 40.0) == pytest.approx(0.30)
    assert ou._shrunk(10, 10, 0.30, 40.0) == pytest.approx((10 + 12) / 50)
    assert ou._shrunk(400, 1000, 0.30, 40.0) == pytest.approx(412 / 1040)
    assert ou._shrunk(1, 2, None, 40.0) is None and prior


def test_expected_starter_is_previous_games_primary_passer():
    a = _season({"AAA": ("QB_ONE", 0.3, 0.2)}, weeks=range(1, 6))
    b = _season({"AAA": ("QB_TWO", 0.3, 0.2)}, weeks=range(6, 9), seed=11)
    b["play_id"] += 100000
    _, _, f = _feats(pd.concat([a, b], ignore_index=True))
    f = f.set_index("week")
    assert f.loc[6, "expected_qb_id"] == "QB_ONE" and f.loc[6, "actual_qb_id"] == "QB_TWO"
    assert f.loc[7, "expected_qb_id"] == "QB_TWO"
    assert f.loc[7, "natt"] == 40 and math.isnan(f.loc[7, "dir_deep"])  # new starter: no window
    assert f.loc[6, "natt"] == 200                                       # the old starter's window


def test_sacks_spikes_and_two_point_tries_are_excluded(tmp_path, league):
    extra = pd.DataFrame([
        dict(_play("2025_01_AAA_OPP", 900001, 2025, 1, "AAA", "QB_LONG", 5, "inc"), sack=1),
        dict(_play("2025_01_AAA_OPP", 900002, 2025, 1, "AAA", "QB_LONG", 5, "inc"), qb_spike=1),
        dict(_play("2025_01_AAA_OPP", 900003, 2025, 1, "AAA", "QB_LONG", 5, "comp"), two_point_attempt=1),
        dict(_play("2025_01_AAA_OPP", 900004, 2025, 1, "AAA", "QB_LONG", 5, "comp"), play_type="no_play"),
    ])
    p = tmp_path / "pbp.csv"
    pd.concat([league, extra], ignore_index=True).to_csv(p, index=False)
    d = ou.load_pbp([p])
    assert len(d) == len(league) and not d["play_id"].isin([900001, 900002, 900003, 900004]).any()


# ----------------------------- charted labels ------------------------------ #
def _labels(df, over_qb, under_qb):
    plays = ou.build_play_table(df)
    rows = []
    for r in plays.itertuples(index=False):
        if r.touch == "comp":
            lab = "accurate"
        elif r.passer_player_id == over_qb:
            lab = "over"
        elif r.passer_player_id == under_qb:
            lab = "under"
        else:
            lab = "over" if r.play_id % 2 else "under"
        rows.append({"game_id": r.game_id, "play_id": r.play_id, "miss_dir": lab,
                     "provider": "synthetic", "captured_at_utc": "2025-01-01T00:00:00Z"})
    return pd.DataFrame(rows)


def test_charted_labels_switch_the_tier_and_fill_the_rates(tmp_path, league):
    lab = _labels(league, "QB_LONG", "QB_SHORT")
    p = tmp_path / "labels.csv"
    lab.to_csv(p, index=False)
    loaded = ou.load_direction_labels(p)
    _, _, f = _feats(league, loaded)
    last = f[f["week"] == 12].set_index("team")
    assert set(last["direction_tier"]) == {"charted"}
    assert last.loc["AAA", "over_minus_under_deep"] > 0.2
    assert last.loc["BBB", "over_minus_under_deep"] < -0.2
    assert last.loc["AAA", "under_rate_deep"] < last.loc["CCC", "under_rate_deep"]
    assert last.loc["AAA", "over_minus_under_all"] > 0 > last.loc["BBB", "over_minus_under_all"]


def test_too_few_labels_keeps_twin_tier_and_null_charted_rates(league):
    lab = _labels(league, "QB_LONG", "QB_SHORT")
    lab = lab[lab["game_id"].str.contains("_01_")].head(30)   # 30 labelled passes only
    _, _, f = _feats(league, lab)
    last = f[f["week"] == 12]
    assert set(last["direction_tier"]) == {"twin_only"}
    assert last["over_rate_deep"].isna().all() and last["over_minus_under_all"].isna().all()


def test_label_file_validation(tmp_path):
    good = pd.DataFrame([{"game_id": "g", "play_id": 1, "miss_dir": "over", "provider": "p",
                          "captured_at_utc": "2026-01-01T00:00:00Z"}])
    for bad in (good.assign(miss_dir="high"), good.drop(columns=["provider"]),
                pd.concat([good, good])):
        p = tmp_path / "bad.csv"
        bad.to_csv(p, index=False)
        with pytest.raises(ValueError):
            ou.load_direction_labels(p)


def test_text_labels_are_counted_but_never_become_rates(league):
    df = league.copy()
    idx = df[(df["posteam"] == "AAA") & (df["week"] == 2) & (df["incomplete_pass"] == 1)].index[:3]
    df.loc[idx, "desc"] = "Pass incomplete deep left. Pass was overthrown."
    _, _, f = _feats(df)
    r = f[(f["team"] == "AAA") & (f["week"] == 12)].iloc[0]
    assert r["direction_tier"] == "text" and r["text_over_n"] == 3 and r["text_under_n"] == 0
    assert r["over_rate_deep"] is None or (isinstance(r["over_rate_deep"], float) and math.isnan(r["over_rate_deep"]))


# ----------------------------- shadow rows --------------------------------- #
def test_shadow_row_schema_and_shadow_only_invariants(league):
    _, _, f = _feats(league)
    cuts = ou.expanding_flag_cuts(f, 202513)
    rows = [ou.make_shadow_row(r, "2026-12-27T12:00:00Z", flag_cuts=cuts)
            for r in f.to_dict("records")]
    assert all(set(r) == set(ou.SHADOW_FIELDS) for r in rows)
    assert all(r["promoted"] is False and r["action"] == "NONE" and r["leg_adjust_pp"] == 0.0
               and r["max_stake_change_usd"] == 0.0 for r in rows)
    st = {r["status"] for r in rows}
    assert st == {"NO_PRIOR_GAME", "NO_HISTORY", "OK_TWIN_ONLY"}
    for r in rows:
        if r["status"] != "OK_TWIN_ONLY":
            assert r["flags"] == [] and r["features"]["dir_deep"] is None
        assert all(v is None or not (isinstance(v, float) and math.isnan(v))
                   for v in r["features"].values())           # JSON-safe: no NaN


def test_validator_rejects_any_row_that_tries_to_act(league):
    _, _, f = _feats(league)
    row = ou.make_shadow_row(f[f["week"] == 12].iloc[0].to_dict(), "2026-12-27T12:00:00Z")
    for key, val in (("promoted", True), ("action", "VETO"), ("leg_adjust_pp", -1.5),
                     ("max_stake_change_usd", 5.0), ("status", "BLOCK"), ("sport", "SOCCER")):
        bad = dict(row)
        bad[key] = val
        with pytest.raises(ValueError):
            ou.validate_shadow_row(bad)
    bad = dict(row, features=dict(row["features"], over_rate_deep=0.2))
    with pytest.raises(ValueError):
        ou.validate_shadow_row(bad)            # charted rate without the charted tier
    bad = dict(row)
    bad["extra"] = 1
    with pytest.raises(ValueError):
        ou.validate_shadow_row(bad)


def test_game_keys_for_consumers(league):
    _, _, f = _feats(league)
    r = f[(f["team"] == "AAA") & (f["week"] == 12)].iloc[0].to_dict()
    g = {"espn": 401772001.0, "away_team": "JAX", "home_team": "LA", "gameday": "2026-12-27",
         "gametime": "13:00"}
    row = ou.make_shadow_row(r, "2026-12-27T12:00:00Z", game=g)
    assert row["espn_event_id"] == "401772001" and row["kalshi_teams"] == "JACLAR"
    assert (row["away_team"], row["home_team"], row["gameday"]) == ("JAX", "LA", "2026-12-27")
    bare = ou.make_shadow_row(r, "2026-12-27T12:00:00Z")
    assert bare["espn_event_id"] is None and bare["kalshi_teams"] is None


def test_kickoff_conversion_and_started_games_are_skipped(tmp_path, league):
    assert ou.kickoff_utc("2026-12-27", "13:00").strftime("%Y-%m-%dT%H:%MZ") == "2026-12-27T18:00Z"
    assert ou.kickoff_utc("2026-09-13", "20:20").strftime("%H:%M") == "00:20"   # daylight time
    assert ou.kickoff_utc(None, "13:00") is None
    _, qbg, f = _feats(league)
    games = pd.DataFrame([
        {"game_id": "2025_13_AAA_BBB", "season": 2025, "game_type": "REG", "week": 13,
         "gameday": "2025-11-30", "gametime": "13:00", "away_team": "AAA", "home_team": "BBB", "espn": 1},
        {"game_id": "2025_13_CCC_DDD", "season": 2025, "game_type": "REG", "week": 13,
         "gameday": "2025-11-30", "gametime": "20:20", "away_team": "CCC", "home_team": "DDD", "espn": 2},
    ])
    p = tmp_path / "games.csv"
    games.to_csv(p, index=False)
    rows = ou.upcoming_shadow(qbg, f, p, "2025-11-30T20:00:00Z")   # 15:00 ET: first game started
    assert [r["team"] for r in rows] == ["DDD", "CCC"]
    assert all(r["kickoff_utc"] == "2025-12-01T01:20:00Z" and r["week"] == 13 for r in rows)
    assert all(r["asof_through_week_code"] == 202512 and r["status"] == "OK_TWIN_ONLY" for r in rows)
    early = ou.upcoming_shadow(qbg, f, p, "2025-11-30T12:00:00Z")
    assert len(early) == 4


def test_profile_flags_need_history_and_use_prior_games_only(league):
    _, _, f = _feats(league)
    assert ou.expanding_flag_cuts(f, 202506) == (None, None)   # under MIN_FLAG_HISTORY rows
    big = pd.concat([f.assign(t=f["t"] - 100 * i) for i in range(8)], ignore_index=True)
    lo, hi = ou.expanding_flag_cuts(big, 202513)
    assert lo < 0 < hi
    r = f[(f["team"] == "AAA") & (f["week"] == 12)].iloc[0].to_dict()
    row = ou.make_shadow_row(r, "2026-12-27T12:00:00Z", flag_cuts=(lo, hi))
    assert row["flags"] == ["TWIN_LONG_MISS_PROFILE_DEEP"]
    r = f[(f["team"] == "BBB") & (f["week"] == 12)].iloc[0].to_dict()
    assert ou.make_shadow_row(r, "2026-12-27T12:00:00Z", flag_cuts=(lo, hi))["flags"] == ["TWIN_SHORT_MISS_PROFILE_DEEP"]


# ----------------------------- walk-forward -------------------------------- #
def _legs(n=6000, effect=0.0, seed=3):
    rng = np.random.default_rng(seed)
    s = rng.choice([2023, 2024, 2025, 2026], n)
    x = rng.normal(size=n)
    c = rng.normal(size=n)
    p = np.clip(0.90 + effect * np.sign(x) * (np.abs(x) > 0.43), 0.01, 0.99)
    return pd.DataFrame({"cls": "payd|floor", "s": s, "w": rng.integers(1, 18, n),
                         "y": (rng.random(n) < p).astype(int), "feat": x, "inacc": c})


def test_walk_forward_finds_a_planted_effect_and_not_a_null_one():
    hit = ou.summarize(ou.walk_forward(_legs(effect=0.06), "feat"))
    assert hit["d_brier_hi"] < 0 and hit["resid_top_minus_bottom_tercile"] > 0.08
    assert hit["folds_better"] == hit["folds"] == 3
    null = ou.summarize(ou.walk_forward(_legs(effect=0.0), "feat"))
    assert null["d_brier_lo"] < 0 < null["d_brier_hi"] or abs(null["d_brier"]) < 0.0005
    assert abs(null["resid_top_minus_bottom_tercile"]) < 0.04


def test_walk_forward_trains_on_earlier_seasons_only():
    legs = _legs(effect=0.0)
    legs.loc[legs["s"] == 2026, "y"] = (legs.loc[legs["s"] == 2026, "feat"] > 0).astype(int)
    rows = ou.walk_forward(legs, "feat")
    r26 = rows[rows["s"] == 2026]
    # the 2026 relationship is invisible to the 2026 predictions, so they stay near 0.90
    assert r26["pf"].between(0.85, 0.95).all()
    assert set(rows["s"]) == {2024, 2025, 2026}


def test_leg_family_mapping():
    assert ou.leg_family("payd|floor") == "YES floors"
    assert ou.leg_family("p20|yes1") == "YES floors"
    assert ou.leg_family("recyd|ceil2") == "NO ceilings"
    assert ou.leg_family("int|no2") == "NO ceilings"
    assert ou.leg_family("r20|yes1") == "Right tail (not 90% legs)"


# ----------------------------- listed starter (schema v2) ------------------ #
def test_listed_starter_replaces_previous_game_passer(tmp_path, league):
    _, qbg, f = _feats(league)
    base = {"season": 2025, "game_type": "REG", "week": 13, "gameday": "2025-11-30",
            "gametime": "13:00"}
    games = pd.DataFrame([
        dict(base, game_id="2025_13_AAA_BBB", away_team="AAA", home_team="BBB", espn=1,
             away_qb_id="QB_SHORT", home_qb_id="QB_NEW", away_qb_name="Short Arm",
             home_qb_name="New Guy"),
        dict(base, game_id="2025_13_CCC_DDD", away_team="CCC", home_team="DDD", espn=2,
             away_qb_id=None, home_qb_id="QB_AVG2", away_qb_name=None, home_qb_name="Avg Two"),
    ])
    p = tmp_path / "games.csv"
    games.to_csv(p, index=False)
    rows = {r["team"]: r for r in ou.upcoming_shadow(qbg, f, p, "2025-11-30T12:00:00Z")}
    a = rows["AAA"]      # a different quarterback is listed, and he has a window
    assert (a["expected_qb_id"], a["starter_source"], a["prev_game_qb_id"],
            a["starter_changed"]) == ("QB_SHORT", "listed", "QB_LONG", True)
    assert a["features"]["dir_deep"] < -0.5 and a["expected_qb_name"] == "Short Arm"
    b = rows["BBB"]      # the listed quarterback has never thrown a pass
    assert b["status"] == "NO_HISTORY" and b["flags"] == [] and b["starter_changed"] is True
    assert b["expected_qb_name"] == "New Guy" and b["features"]["dir_deep"] is None
    c = rows["CCC"]      # nothing listed: previous-game rule
    assert (c["starter_source"], c["expected_qb_id"], c["starter_changed"]) == ("prev_game", "QB_AVG", False)
    d = rows["DDD"]      # listed and unchanged
    assert (d["starter_source"], d["starter_changed"]) == ("listed", False)


def test_validator_checks_starter_fields(league):
    _, _, f = _feats(league)
    row = ou.make_shadow_row(f[f["week"] == 12].iloc[0].to_dict(), "2026-12-27T12:00:00Z")
    assert row["schema_version"] == "cla218.nfl02.v2"
    assert row["starter_source"] == "prev_game" and row["starter_changed"] is False
    for key, val in (("starter_source", "guess"), ("starter_source", "none"),
                     ("starter_changed", "no"), ("schema_version", "cla218.nfl02.v1")):
        with pytest.raises(ValueError):
            ou.validate_shadow_row(dict(row, **{key: val}))
    w1 = ou.make_shadow_row(f[f["week"] == 1].iloc[0].to_dict(), "2026-12-27T12:00:00Z")
    assert (w1["starter_source"], w1["starter_changed"], w1["status"]) == ("none", None, "NO_PRIOR_GAME")


# ----------------------------- consumer readers ---------------------------- #
def _shadow_file(tmp_path, league):
    import json
    _, _, f = _feats(league)
    g = {"espn": 401772001.0, "away_team": "JAX", "home_team": "LA", "gameday": "2026-12-27",
         "gametime": "13:00"}
    wk = f[f["week"] == 12].set_index("team")
    rows = [ou.make_shadow_row(dict(wk.loc[src].to_dict(), team=team, game_id="2026_16_JAX_LA"),
                               "2026-12-27T12:00:00Z", opponent=opp, game=g)
            for src, team, opp in (("AAA", "JAX", "LA"), ("BBB", "LA", "JAX"))]
    p = tmp_path / "shadow.jsonl"
    p.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return p


def test_shadow_file_round_trip_and_kalshi_lookup(tmp_path, league):
    idx = ou.index_shadow(ou.load_shadow(_shadow_file(tmp_path, league)))
    c = ou.kalshi_leg_context("KXNFLPASSYDSPROT-26DEC27JACLAR-JACTLAWRENCE16-225", idx,
                              now_utc="2026-12-27T15:00:00Z")
    assert c["scope"] == "player_team" and c["is_prot"] is True and c["applies"] is True
    assert [t["team"] for t in c["teams"]] == ["JAX"] and c["teams"][0]["pregame"] is True
    assert c["audit_status_cap"] == "PASS"
    t = c["teams"][0]
    assert (t["promoted"], t["action"], t["leg_adjust_pp"], t["max_stake_change_usd"]) == (False, "NONE", 0.0, 0.0)
    c2 = ou.kalshi_leg_context("KXNFLRECYDS-26DEC27JACLAR-LARPNACUA17-110", idx,
                               now_utc="2026-12-27T19:00:00Z")
    assert [t["team"] for t in c2["teams"]] == ["LA"] and c2["is_prot"] is False and c2["applies"] is True
    assert c2["teams"][0]["pregame"] is False                 # after the 18:00 UTC kickoff
    g = ou.kalshi_leg_context("KXNFLSPREAD-26DEC27JACLAR-JAC7", idx)
    assert g["scope"] == "game" and [t["team"] for t in g["teams"]] == ["JAX", "LA"]
    assert g["applies"] is False and g["teams"][0]["pregame"] is None
    r = ou.kalshi_leg_context("KXNFLRSHYDSPROT-26DEC27JACLAR-JACTETIENNE1-40", idx)
    assert r["applies"] is False and r["is_prot"] is True     # rushing leg: logged, not in scope
    assert ou.kalshi_leg_context("KXNBAPTS-26DEC27LALBOS-LALLJAMES23-25", idx) is None
    assert ou.kalshi_leg_context("KXNFLPASSYDS-26DEC27SFKC-SFBPURDY13-225", idx) is None
    assert ou.kalshi_leg_context("garbage", idx) is None


def test_load_shadow_rejects_a_tampered_row(tmp_path, league):
    import json
    p = _shadow_file(tmp_path, league)
    rows = [json.loads(x) for x in p.read_text().splitlines()]
    rows[1]["leg_adjust_pp"] = -2.0
    p.write_text("".join(json.dumps(r) + "\n" for r in rows))
    with pytest.raises(ValueError):
        ou.load_shadow(p)


def test_dabble_lookup_by_event_id_and_espn_team_code(tmp_path, league):
    idx = ou.index_shadow(ou.load_shadow(_shadow_file(tmp_path, league)))
    c = ou.dabble_leg_context("401772001", "LAR", idx, stat="receptions")
    assert c["teams"][0]["team"] == "LA" and c["series"] == "DABBLE" and c["applies"] is True
    j = ou.dabble_leg_context(401772001, "JAX", idx, stat="sacks")
    assert j["teams"][0]["team"] == "JAX" and j["applies"] is False
    assert ou.dabble_leg_context("401772001", "KC", idx) is None
    assert ou.dabble_leg_context("999", "LA", idx) is None


def test_row_is_pregame_window():
    row = {"generated_at_utc": "2026-12-27T12:00:00Z", "kickoff_utc": "2026-12-27T18:00:00Z"}
    assert ou.row_is_pregame(row, "2026-12-27T12:00:00Z")
    assert ou.row_is_pregame(row, "2026-12-27T17:59:59Z")
    assert not ou.row_is_pregame(row, "2026-12-27T18:00:00Z")     # at kickoff the row is spent
    assert not ou.row_is_pregame(row, "2026-12-27T11:59:59Z")     # before it was built
    assert not ou.row_is_pregame(dict(row, kickoff_utc=None), "2026-12-27T13:00:00Z")
    assert not ou.row_is_pregame(row, "bad")


def test_tag_legs_uses_prior_cuts_and_marks_missing_twins():
    n = 300
    common = {"expected_qb_id": "Q", "actual_qb_id": "Q", "ur_deep": 0.2, "ou_deep": 0.35, "dir_all": 0.0}
    hist = pd.DataFrame(dict(common, game_id=[f"h{i}" for i in range(n)], team="ZZZ",
                             t=202501 + (np.arange(n) % 10), direction_tier="twin_only",
                             dir_deep=np.linspace(-1, 1, n)))
    cur = pd.DataFrame(dict(common, game_id=["g1", "g2", "g3", "g4"], team=["A", "B", "C", "D"],
                            t=202512, direction_tier=["twin_only"] * 3 + ["none"],
                            dir_deep=[0.95, -0.95, 0.0, np.nan]))
    feats = pd.concat([hist, cur], ignore_index=True)
    legs = pd.DataFrame({"game_id": ["g1", "g2", "g3", "g4", "zz"],
                         "team": ["A", "B", "C", "D", "A"], "y": [1, 0, 1, 1, 1]})
    out = ou.tag_legs(legs, feats)
    assert list(out["nfl02_flag"]) == ["long_miss", "short_miss", "unflagged", "no_twin", "no_twin"]
    later = pd.DataFrame(dict(common, game_id=[f"f{i}" for i in range(200)], team="ZZZ", t=202601,
                              direction_tier="twin_only", dir_deep=50.0))
    again = ou.tag_legs(legs, pd.concat([feats, later], ignore_index=True))
    assert list(again["nfl02_flag"]) == list(out["nfl02_flag"])   # later games never move a cut
