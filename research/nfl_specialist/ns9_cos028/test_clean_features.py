"""Zero-leakage unit tests for 01_NFL-01 clean NFL contract feature table.

Tests (all mandatory):
  1. Temporal source-week assertion: feature_max_week < target_week for every row.
  2. Exact-match test vs same-game nfl_week values (beyond chance <= 5%).
  3. Correlation-spike test: flag |corr(feature, y)| > 0.15 while lagged counterpart < 0.05.
  4. Shuffle test: permuting same-game outcomes must not change any feature.
Also asserts dropped same-game columns are absent and manifest covers all columns.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import time

import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
STUDY = os.path.join(ROOT, "research", "nfl_specialist", "ns9_cos028")
CLEAN = os.path.join(STUDY, "fs_nfl_contracts_features_clean.parquet")
MANIFEST = os.path.join(STUDY, "fs_nfl_contracts_features_clean_manifest.json")
OLD = os.path.join(ROOT, "research", "freebuff_runs", "fs_nfl_contracts_features.parquet")
BUILD_SCRIPT = os.path.join(ROOT, "research", "freebuff_runs",
                            "nfl-01_leakfree_feature_rebuild_strict_temporal_audit.py")
RESULTS_JSON = os.path.join(STUDY, "test_clean_features_results.json")
SAME_GAME_COLS = ["snap_pct", "offense_snaps", "target_share", "air_yards_share",
                  "wopr", "receiving_air_yards", "route_proxy", "route_proxy_prior"]


def load_build_module():
    spec = importlib.util.spec_from_file_location("nfl01_build", BUILD_SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def exact_match_rate(a, b):
    m = np.isfinite(a) & np.isfinite(b)
    if m.sum() == 0:
        return 0.0, 0
    return float(np.mean(np.isclose(a[m], b[m], rtol=0, atol=1e-9))), int(m.sum())


def chance_match_rate(vals, n_perm=25, seed=0):
    """Empirical chance exact-match probability via within-row permutation."""
    v = np.asarray(vals)
    v = v[np.isfinite(v)]
    if len(v) < 2:
        return 0.0
    rng = np.random.default_rng(seed)
    rates = []
    for _ in range(n_perm):
        p = rng.permutation(v)
        rates.append(float(np.mean(np.isclose(v, p, rtol=0, atol=1e-9))))
    return float(np.mean(rates))


def main():
    results = {"tests": {}, "passed": True}
    clean = pd.read_parquet(CLEAN)
    with open(MANIFEST) as f:
        manifest = json.load(f)
    cols_manifest = [e["column"] for e in manifest["columns"]]
    print(f"Loaded clean table {clean.shape}, manifest cols {len(cols_manifest)}")

    # ------------------------------------------------------------------
    # Test 0: same-game columns absent + manifest coverage
    # ------------------------------------------------------------------
    t0 = {}
    present_sg = [c for c in SAME_GAME_COLS if c in clean.columns]
    manifest_ok = set(cols_manifest) == set(clean.columns)
    t0["same_game_columns_present"] = present_sg
    t0["manifest_covers_all_columns"] = bool(manifest_ok)
    t0["pass"] = bool(len(present_sg) == 0 and manifest_ok)
    results["tests"]["0_dropped_columns_and_manifest"] = t0
    print("[0] dropped same-game columns present:", present_sg, "| manifest ok:", manifest_ok)

    # ------------------------------------------------------------------
    # Test 1: temporal source week < target week
    # ------------------------------------------------------------------
    fw = pd.to_numeric(clean["feature_max_week"], errors="coerce")
    tw = pd.to_numeric(clean["target_week"], errors="coerce")
    ss = pd.to_numeric(clean["feature_source_max_season"], errors="coerce")
    ts = pd.to_numeric(clean["target_season"], errors="coerce")
    ok_week = bool((fw < tw).all())
    same_season = ss == ts
    ok_season = bool(((ss <= ts) & ((~same_season) | (fw < tw))).all())
    ok_week1 = bool((ss[~same_season] < ts[~same_season]).all()) if (~same_season).any() else True
    t1 = {
        "all_feature_max_week_lt_target_week": ok_week,
        "max_feature_max_week": float(fw.max()),
        "min_target_week_minus_feature_max_week": float((tw - fw).min()),
        "all_source_season_le_target_season": ok_season,
        "week1_prior_season_strictly_before": ok_week1,
        "rows": int(len(clean)),
        "pass": bool(ok_week and ok_season and ok_week1),
    }
    results["tests"]["1_temporal_source_week"] = t1
    print("[1] feature_max_week < target_week:", ok_week, "| season rule:", ok_season, "| week1:", ok_week1)

    # ------------------------------------------------------------------
    # Test 2: exact-match vs same-game nfl_week values
    # ------------------------------------------------------------------
    wk_cols = ["game_id", "season", "week", "season_type", "player_id", "targets",
               "carries", "receptions", "receiving_yards", "rushing_yards",
               "receiving_air_yards", "target_share", "air_yards_share", "wopr",
               "passing_epa", "rushing_epa", "receiving_epa", "passing_cpoe",
               "attempts"]
    frames_w = []
    for yr in [2023, 2024, 2025]:
        path = os.path.join(ROOT, "data", "raw", f"nfl_week_{yr}.csv")
        header = pd.read_csv(path, nrows=0).columns.tolist()
        use = [c for c in wk_cols if c in header]
        w = pd.read_csv(path, usecols=use, low_memory=False)
        w = w[w["season_type"].astype(str) == "REG"]
        frames_w.append(w)
    wk = pd.concat(frames_w, ignore_index=True)
    wk["game_id"] = wk["game_id"].astype(str)
    wk["player_id"] = wk["player_id"].astype(str)
    # snaps same-game for snap_pct/offense_snaps
    snaps = []
    for yr in [2023, 2024, 2025]:
        p = os.path.join(ROOT, "data", "raw", "nfl_v2", f"snap_counts_{yr}.csv")
        s = pd.read_csv(p, usecols=["game_id", "team", "player", "game_type",
                                    "offense_snaps", "offense_pct"], low_memory=False)
        s = s[s["game_type"].astype(str) == "REG"]
        snaps.append(s)
    snaps = pd.concat(snaps, ignore_index=True)
    import re
    def _norm(s):
        return re.sub(r"[^a-z]", "", str(s).lower())
    snaps["nn"] = snaps["player"].map(_norm)
    wnames = []
    for yr in [2023, 2024, 2025]:
        path = os.path.join(ROOT, "data", "raw", f"nfl_week_{yr}.csv")
        wnames.append(pd.read_csv(path, usecols=["game_id", "player_id", "player_display_name"],
                                  low_memory=False))
    wn = pd.concat(wnames, ignore_index=True).drop_duplicates(["game_id", "player_id"])
    wn["game_id"] = wn["game_id"].astype(str)
    wn["player_id"] = wn["player_id"].astype(str)
    wn["nn"] = wn["player_display_name"].map(_norm)
    wk = wk.merge(wn, on=["game_id", "player_id"], how="left")
    snaps_sg = snaps.groupby(["game_id", "nn"], as_index=False).agg(
        offense_snaps_sg=("offense_snaps", "max"), snap_pct_sg=("offense_pct", "max"))
    wk = wk.merge(snaps_sg, on=["game_id", "nn"], how="left")
    # derived same-game columns
    wk["adot_sg"] = np.where(wk["targets"] > 0, wk["receiving_air_yards"] / wk["targets"], np.nan)
    wk["pass_epa_per_att_sg"] = np.where(wk["attempts"] > 0, wk["passing_epa"] / wk["attempts"], np.nan)
    wk["rush_epa_per_carry_sg"] = np.where(wk["carries"] > 0, wk["rushing_epa"] / wk["carries"], np.nan)
    wk["rec_epa_per_target_sg"] = np.where(wk["targets"] > 0, wk["receiving_epa"] / wk["targets"], np.nan)
    wk["passing_cpoe_sg"] = pd.to_numeric(wk.get("passing_cpoe", np.nan), errors="coerce")
    sg_cols_raw = {"targets": "targets", "carries": "carries", "receptions": "receptions",
                   "receiving_yards": "receiving_yards", "rushing_yards": "rushing_yards",
                   "receiving_air_yards": "receiving_air_yards", "target_share": "target_share",
                   "air_yards_share": "air_yards_share", "wopr": "wopr",
                   "snap_pct": "snap_pct_sg", "offense_snaps": "offense_snaps_sg",
                   "adot": "adot_sg", "pass_epa_per_att": "pass_epa_per_att_sg",
                   "rush_epa_per_carry": "rush_epa_per_carry_sg",
                   "rec_epa_per_target": "rec_epa_per_target_sg",
                   "passing_cpoe": "passing_cpoe_sg"}
    # rename weekly stat cols so they do not collide with clean feature names
    wk_rename = {v: f"sg__{k}" for k, v in sg_cols_raw.items()}
    wk2 = wk[["game_id", "player_id"] + list(sg_cols_raw.values())].rename(
        columns={"game_id": "gid", "player_id": "pid", **wk_rename})
    base = clean[clean["source"] == "book_2023_2025"].drop_duplicates(["gid", "pid"]).copy()
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    base = base.merge(wk2, on=["gid", "pid"], how="left")
    em_rows = []
    em_fail = []
    for feat_root, sg_raw in sg_cols_raw.items():
        sg_col = f"sg__{feat_root}"
        sg = pd.to_numeric(base[sg_col], errors="coerce").values
        # exact-match test on non-saturated same-game values: exclude 0/1 boundary
        # values (trivial all-zero/all-one matches from sticky roles, not leakage)
        nz = np.isfinite(sg) & (sg != 0) & (sg != 1)
        candidate_cols = [f"{feat_root}{suf}" for suf in ["_last", "_ewm5", "_ewm10", "_ma3"]
                          if f"{feat_root}{suf}" in base.columns]
        for col in candidate_cols:
            vals = pd.to_numeric(base[col], errors="coerce").values
            if nz.sum() > 0:
                own, n = exact_match_rate(vals[nz], sg[nz])
                chance = chance_match_rate(sg[nz][::max(1, int(nz.sum()) // 20000)], n_perm=15, seed=1)
                beyond = own - chance
            else:
                own, chance, beyond, n = 0.0, 0.0, 0.0, 0
            row = {"feature": col, "same_game_col": feat_root,
                   "own_exact_rate_nonzero": round(own, 4),
                   "chance_rate": round(chance, 4), "beyond_chance": round(beyond, 4), "n": n}
            em_rows.append(row)
            if beyond > 0.05:
                em_fail.append(row)
    t2 = {
        "n_feature_pairs_checked": len(em_rows),
        "max_beyond_chance": float(max(r["beyond_chance"] for r in em_rows)) if em_rows else 0.0,
        "fails": em_fail[:20],
        "top10": sorted(em_rows, key=lambda r: r["beyond_chance"], reverse=True)[:10],
        "note": "exact-match measured on rows with non-saturated same-game value (excluding 0 and 1 boundaries); leaky same-game columns still match 100%",
        "pass": bool(len(em_fail) == 0),
    }
    results["tests"]["2_exact_match_same_game"] = t2
    print(f"[2] exact-match pairs={len(em_rows)} fails={len(em_fail)} "
          f"max_beyond_chance={t2['max_beyond_chance']:.4f}")

    # Control: old table should fail exact-match on leaked columns
    if os.path.exists(OLD):
        old = pd.read_parquet(OLD, columns=["gid", "pid", "wopr", "target_share",
                                            "air_yards_share", "receiving_air_yards"])
        old["gid"] = old["gid"].astype(str); old["pid"] = old["pid"].astype(str)
        occ = wk[['game_id', 'player_id', 'wopr', 'target_share', 'air_yards_share',
                  'receiving_air_yards']].rename(columns={'game_id': 'gid', 'player_id': 'pid'})
        oc = old.merge(occ, on=["gid", "pid"], how="left", suffixes=("_old", "_sg"))
        ctrl = {}
        for c in ["wopr", "target_share", "air_yards_share", "receiving_air_yards"]:
            sg = pd.to_numeric(oc[f"{c}_sg"], errors="coerce").values
            va = pd.to_numeric(oc[f"{c}_old"], errors="coerce").values
            nz = np.isfinite(sg) & (sg != 0) & (sg != 1)
            own, n = exact_match_rate(va[nz], sg[nz])
            ctrl[c] = round(own, 4)
        results["tests"]["2_control_old_table_exact_match"] = ctrl
        print("[2-control] old table exact-match rates (nonzero sg):", ctrl)

    # ------------------------------------------------------------------
    # Test 3: correlation spike test
    # ------------------------------------------------------------------
    ydf = base[base["y"].notna()].copy()
    ydf["y"] = pd.to_numeric(ydf["y"], errors="coerce")
    # manifest groups which are features
    groups = {e["column"]: e["group"] for e in manifest["columns"]}
    feature_cols = [c for c in clean.columns
                    if groups.get(c) in ("player_lagged_base", "player_lagged_advanced",
                                         "team_or_def_lagged", "physicality_prior",
                                         "tactical_prior", "tail_hazard_prior",
                                         "pregame_context", "teammate_out_2026",
                                         "teammate_out_guard")]
    spike_rows = []
    flags = []
    for c in feature_cols:
        if c not in ydf.columns:
            continue
        v = pd.to_numeric(ydf[c], errors="coerce")
        m = v.notna() & ydf["y"].notna()
        if m.sum() < 100 or v[m].std() == 0:
            continue
        corr = float(v[m].corr(ydf.loc[m, "y"]))
        # lagged counterpart mapping
        counterpart = None
        if c.endswith("_last"):
            cand = c[:-5] + "_ewm5"
            counterpart = cand if cand in ydf.columns else None
        elif c.endswith("_ewm5"):
            cand = c[:-5] + "_last"
            counterpart = cand if cand in ydf.columns else None
        elif c.endswith("_ewm10"):
            cand = c[:-6] + "_ewm5"
            counterpart = cand if cand in ydf.columns else None
        elif c.endswith("_ma3"):
            cand = c[:-4] + "_ewm5"
            counterpart = cand if cand in ydf.columns else None
        elif c.startswith("route_part_clean"):
            counterpart = "route_part_clean_ewm5" if c != "route_part_clean_ewm5" else "route_part_clean_last"
        cc = np.nan
        if counterpart is not None and counterpart in ydf.columns:
            vv = pd.to_numeric(ydf[counterpart], errors="coerce")
            mm = vv.notna() & ydf["y"].notna()
            if mm.sum() > 100 and vv[mm].std() > 0:
                cc = float(vv[mm].corr(ydf.loc[mm, "y"]))
        spike_rows.append({"feature": c, "corr_y": round(corr, 4),
                           "counterpart": counterpart,
                           "corr_counterpart": None if pd.isna(cc) else round(cc, 4)})
        if abs(corr) > 0.15 and counterpart is not None and pd.notna(cc) and abs(cc) < 0.05:
            flags.append(spike_rows[-1])
    # Also per-market main-line top correlations (reception yds reference)
    per_mk = {}
    for mk in ["player_reception_yds", "player_receptions", "player_rush_yds"]:
        sub = ydf[(ydf["market"] == mk) & (ydf["modal"].astype(bool))]
        top = {}
        for c in ["target_share_ewm5", "wopr_ewm5", "receiving_air_yards_ewm5",
                  "snap_pct_ewm5", "targets_ewm5", "targets_last", "route_part_clean_ewm5",
                  "rec_epa_per_target_ewm5", "rz_target_share_ewm5", "rz_carry_share_ewm5"]:
            if c in sub.columns:
                v = pd.to_numeric(sub[c], errors="coerce")
                m = v.notna() & sub["y"].notna()
                if m.sum() > 50 and v[m].std() > 0:
                    top[c] = round(float(v[m].corr(sub.loc[m, "y"])), 4)
        per_mk[mk] = top
    t3 = {
        "n_features_tested": len(spike_rows),
        "n_flags": len(flags),
        "flags": flags,
        "max_abs_corr_feature_y": float(max(abs(r["corr_y"]) for r in spike_rows)) if spike_rows else 0.0,
        "top15_by_abs_corr": sorted(spike_rows, key=lambda r: abs(r["corr_y"]), reverse=True)[:15],
        "per_market_main_line_corr": per_mk,
        "pass": bool(len(flags) == 0),
    }
    results["tests"]["3_correlation_spike"] = t3
    print(f"[3] corr-spike features={len(spike_rows)} flags={len(flags)} "
          f"max|corr|={t3['max_abs_corr_feature_y']:.4f}")

    # ------------------------------------------------------------------
    # Test 4: shuffle test (permute same-game outcomes, recompute features)
    # Poison ONE target week at a time so prior-season carry for later seasons
    # is not contaminated by the poison (that would be a legitimate prior link).
    # ------------------------------------------------------------------
    mod = load_build_module()
    frames = mod.prepare_frames()
    test_weeks = [(2023, 8), (2024, 8), (2025, 8)]
    mask = pd.Series(False, index=clean.index)
    for s, w in test_weeks:
        mask |= (clean["target_season"] == s) & (clean["target_week"] == w)
    sub_clean = clean[mask].copy().reset_index(drop=True)
    target_cols = ["gid", "pid", "target_season", "target_week", "team", "position", "opponent", "date"]
    targets_all = sub_clean[target_cols].copy()
    feat_all = mod.compute_target_features(frames, targets_all)
    poison_cols = [c for c in [
        "targets", "carries", "receptions", "receiving_yards", "rushing_yards",
        "receiving_air_yards", "target_share", "air_yards_share", "wopr",
        "passing_epa", "rushing_epa", "receiving_epa", "passing_cpoe", "attempts",
        "completions", "passing_yards", "passing_tds", "rushing_tds", "receiving_tds",
        "receiving_yards_after_catch", "passing_interceptions", "snap_pct",
        "offense_snaps", "rz_carries", "rz_targets", "inside5_carries",
        "inside5_targets", "rz_carry_share", "rz_target_share",
        "inside5_carry_share", "inside5_target_share", "route_participation",
        "adot", "pass_epa_per_att", "rush_epa_per_carry", "rec_epa_per_target",
    ] if c in frames["spine"].columns]
    tpoison = [c for c in ["team_epa_per_play", "team_pass_epa_per_play",
                           "team_pass_rate_pbp", "team_dropback_rate",
                           "team_pass_rate_week"] if c in frames["team_game"].columns]
    dpoison = [c for c in ["opp_def_epa_per_play", "opp_def_pass_epa_per_play"]
               if c in frames["pbp_def"].columns]
    exclude_cmp = (
        "event_id", "market", "player", "line", "gid", "pid", "date",
        "actual", "y", "books", "market_p", "over_decimal", "under_decimal",
        "actual_book", "actual_over_decimal", "actual_under_decimal", "modal",
        "nfl_season", "week", "modal_line", "alt_dir", "source", "team",
        "position", "opponent", "home_flag", "home_team", "away_team",
        "game_id", "roof", "surface", "weekday", "target_season",
        "target_week", "feature_max_week", "feature_source_max_season",
        "yes_bid", "yes_ask", "no_bid", "no_ask", "kalshi_spread", "ticker",
        "kalshi_event", "fetched_at", "start_utc", "kalshi_event_id",
        "kalshi_series", "kalshi_team")
    diffs_all = []
    n_poisoned_total = 0
    n_features_compared = 0
    for s, w in test_weeks:
        rng = np.random.default_rng(42 + s)
        spine = frames["spine"].copy()
        mm = (spine["season"].astype(int) == s) & (spine["week"].astype(int) == w)
        n_poisoned_total += int(mm.sum())
        for c in poison_cols:
            vals = spine.loc[mm, c].values.astype(float).copy()
            finite = np.isfinite(vals)
            if finite.sum() > 1:
                vals[finite] = rng.permutation(vals[finite])
            spine.loc[mm, c] = vals
        team_game = frames["team_game"].copy()
        mt = (team_game["season"].astype(int) == s) & (team_game["week"].astype(int) == w)
        for c in tpoison:
            vals = team_game.loc[mt, c].values.astype(float).copy()
            finite = np.isfinite(vals)
            if finite.sum() > 1:
                vals[finite] = rng.permutation(vals[finite])
            team_game.loc[mt, c] = vals
        pbp_def = frames["pbp_def"].copy()
        md = (pbp_def["season"].astype(int) == s) & (pbp_def["week"].astype(int) == w)
        for c in dpoison:
            vals = pbp_def.loc[md, c].values.astype(float).copy()
            finite = np.isfinite(vals)
            if finite.sum() > 1:
                vals[finite] = rng.permutation(vals[finite])
            pbp_def.loc[md, c] = vals
        week_idx = sub_clean.index[(sub_clean["target_season"] == s) &
                                   (sub_clean["target_week"] == w)].tolist()
        targets_w = targets_all.loc[week_idx].reset_index(drop=True)
        feat_w = mod.compute_target_features(
            {"spine": spine, "team_game": team_game, "pbp_def": pbp_def}, targets_w)
        feat_orig_w = feat_all.loc[week_idx].reset_index(drop=True)
        feature_cmp = [c for c in feat_orig_w.columns
                       if c in feat_w.columns and c not in exclude_cmp
                       and pd.api.types.is_numeric_dtype(feat_orig_w[c])]
        n_features_compared = len(feature_cmp)
        for c in feature_cmp:
            a = pd.to_numeric(feat_orig_w[c], errors="coerce").values.astype(float)
            b = pd.to_numeric(feat_w[c], errors="coerce").values.astype(float)
            if not np.allclose(a, b, rtol=1e-9, atol=1e-9, equal_nan=True):
                diff = a - b
                mx = np.nanmax(np.abs(diff)) if np.isfinite(diff).any() else np.nan
                diffs_all.append({"week": f"{s}_{w}", "feature": c,
                                  "max_abs_diff": float(mx) if np.isfinite(mx) else None,
                                  "n_changed": int(np.sum(~np.isclose(a, b, rtol=1e-9, atol=1e-9, equal_nan=True)))})
    t4 = {
        "test_weeks": test_weeks,
        "n_target_rows": int(len(sub_clean)),
        "n_spine_rows_poisoned": n_poisoned_total,
        "n_features_compared": n_features_compared,
        "n_features_changed": len(diffs_all),
        "changed_examples": diffs_all[:15],
        "pass": bool(len(diffs_all) == 0),
    }
    results["tests"]["4_shuffle_same_game_outcomes"] = t4
    print(f"[4] shuffle test rows={len(sub_clean)} features_compared={n_features_compared} "
          f"changed={len(diffs_all)} poisoned_spine_rows={n_poisoned_total}")

    # Overall
    results["passed"] = bool(all(t.get("pass", False) for t in results["tests"].values()
                                 if isinstance(t, dict) and "pass" in t))
    results["generated_at_utc"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    with open(RESULTS_JSON, "w") as f:
        json.dump(results, f, indent=2, default=str)
    print("OVERALL PASS:", results["passed"])
    print("Wrote", RESULTS_JSON)
    if not results["passed"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
