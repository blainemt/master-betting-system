#!/usr/bin/env python3
"""FBQ-FS-20261229-1735-0124 — NFL late-season rest and locked-seed starters: player prop hit rates, market line adjustment, near-miss lines, and inverse side.

Research only. Read-only inputs. No bets, no APIs, no SQLite, no git push.
Designed to run on Agent37 Tier 2 (reads AGENT37_INPUT_DIR, writes AGENT37_OUTPUT_DIR)
or locally with --input-dir / --out-dir.

Inputs (derived by fbq_fs_20261229_1353_0076_prep.py):
  games_et.parquet          REG schedules 2012-2026 with ET slate date + kickoff UTC
  lock_states.parquet       pre-kickoff clinch/seed-lock/eliminated state (scenario enumeration)
  player_week_panel.parquet player-weeks 2013-2026 with snaps/stats/prior usage/rest flags
  prop_legs_hist.parquet    2023-2025 real-vig consensus closing prop legs (3 markets)
  coverage_audit.json       F3 quote_time_log + Kalshi NFL coverage audit
  live_2026_context.json    2026 W17/W18 lock states + schedule

Outputs:
  <out_dir>/results.json                full compact result (no NaN)
  <out_dir>/oos_w17_18_side_rows.parquet  OOS side rows for frozen_evaluator / blind gate
"""

import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as sps

SEED = 20261229
B_BOOT = 2000
B_PLACEBO = 1000
PRICE_LO, PRICE_HI = 0.35, 0.70
MIN_N_BH = 30          # below this a look is flagged insufficient_n and p_for_bh=1
HOLDOUT_MAX = "2026-12-26"
T0 = time.time()


def log(msg):
    print(f"[eval {time.time() - T0:6.1f}s] {msg}", flush=True)


# ------------------------------------------------------------------ paths
def resolve_dirs():
    arg_in = None
    arg_out = None
    for i, a in enumerate(sys.argv):
        if a == "--input-dir" and i + 1 < len(sys.argv):
            arg_in = sys.argv[i + 1]
        if a == "--out-dir" and i + 1 < len(sys.argv):
            arg_out = sys.argv[i + 1]
    base_in = Path(arg_in or os.environ.get("AGENT37_INPUT_DIR", "."))
    out = Path(arg_out or os.environ.get("AGENT37_OUTPUT_DIR", str(base_in / "out")))
    out.mkdir(parents=True, exist_ok=True)
    cands = [base_in, base_in / "inputs", base_in / "payload", Path(".")]
    for c in cands:
        if (c / "prop_legs_hist.parquet").exists():
            return c, out
    raise SystemExit(f"Could not find inputs in {cands}")


IN, OUT = resolve_dirs()
log(f"IN={IN} OUT={OUT}")


# ------------------------------------------------------------------ helpers
def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return round(v, 8) if math.isfinite(v) else None
    if isinstance(o, (pd.Timestamp,)):
        return str(o)
    if o is pd.NaT:
        return None
    return o


def wilson_ci(k, n, z=1.959963984540054):
    if n <= 0:
        return [None, None]
    ph = k / n
    den = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / den
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return [float(c - h), float(c + h)]


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    out = np.ones(m)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pp = p[ok]
    order = np.argsort(pp, kind="mergesort")
    ranked = pp[order]
    adj = ranked * len(pp) / np.arange(1, len(pp) + 1)
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    adj = np.clip(adj, 0.0, 1.0)
    tmp = np.empty_like(adj)
    tmp[order] = adj
    out[ok] = tmp
    out[~ok] = 1.0
    return out


def holm_adjust(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    out = np.ones(m)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return out
    pp = p[ok]
    order = np.argsort(pp, kind="mergesort")
    ranked = pp[order]
    adj = np.maximum.accumulate(ranked * (len(pp) - np.arange(len(pp))))
    adj = np.clip(adj, 0.0, 1.0)
    tmp = np.empty_like(adj)
    tmp[order] = adj
    out[ok] = tmp
    out[~ok] = 1.0
    return out


def oe_roi(hit, price):
    """Flat-$1 stake ROI with exact Kalshi taker fee ceil(7*C*p*(1-p)*100)/100."""
    hit = np.asarray(hit, float)
    p = np.asarray(price, float)
    c = 1.0 / p
    fee = np.ceil(np.round(0.07 * c * p * (1 - p) * 100.0, 6) - 1e-9) / 100.0
    profit_pre = c * (hit - p)
    cap_pre = c * p
    profit_post = profit_pre - fee
    cap_post = cap_pre + fee
    return profit_pre, cap_pre, profit_post, cap_post


def bootstrap_roi_cluster(hit, price, clusters, B=B_BOOT, seed=SEED):
    hit = np.asarray(hit, float)
    p = np.asarray(price, float)
    if len(hit) == 0:
        return {"roi_pre": None, "roi_post": None, "ci_game": [None, None],
                "p_le0": None}
    pre, cap_pre, post, cap_post = oe_roi(hit, p)
    roi_pre = float(pre.sum() / cap_pre.sum())
    roi_post = float(post.sum() / cap_post.sum())
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str))
    C = len(uniq)
    num = np.bincount(codes, weights=post, minlength=C)
    den = np.bincount(codes, weights=cap_post, minlength=C)
    rng = np.random.default_rng(seed)
    stats_b = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, C, C)
        d = den[ii].sum()
        stats_b[b] = num[ii].sum() / d if d > 0 else np.nan
    stats_b = stats_b[np.isfinite(stats_b)]
    lo, hi = np.percentile(stats_b, [2.5, 97.5]) if len(stats_b) else (None, None)
    p_le0 = float((np.sum(stats_b <= 0) + 1) / (len(stats_b) + 1)) if len(stats_b) else None
    return {"roi_pre": roi_pre, "roi_post": roi_post,
            "ci_game": [float(lo), float(hi)] if lo is not None else [None, None],
            "p_le0": p_le0, "n_clusters": int(C)}


def cluster_boot_mean_diff(v_treat, cl_treat, v_ctrl, cl_ctrl, B=B_BOOT, seed=SEED):
    vt = np.asarray(v_treat, float)
    vc = np.asarray(v_ctrl, float)
    if len(vt) == 0 or len(vc) == 0:
        return {"diff": None, "ci": [None, None], "p_two_sided": None}
    obs = float(vt.mean() - vc.mean())

    def boot(v, cl):
        codes, uniq = pd.factorize(pd.Series(list(cl)).astype(str))
        C = len(uniq)
        s = np.bincount(codes, weights=v, minlength=C)
        n = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(seed + C)
        out = np.empty(B)
        for b in range(B):
            ii = rng.integers(0, C, C)
            nn = n[ii].sum()
            out[b] = s[ii].sum() / nn if nn > 0 else np.nan
        return out

    bt = boot(vt, cl_treat)
    bc = boot(vc, cl_ctrl)
    diff_b = bt - bc
    diff_b = diff_b[np.isfinite(diff_b)]
    lo, hi = np.percentile(diff_b, [2.5, 97.5])
    p = 2 * min(float(np.mean(diff_b <= 0)), float(np.mean(diff_b >= 0)))
    return {"diff": obs, "ci": [float(lo), float(hi)], "p_two_sided": min(1.0, p)}


def lockclass_of(df):
    """Vectorized lockclass from boolean lock-state columns."""
    lc = np.full(len(df), "alive", dtype=object)
    lc[df["eliminated"].to_numpy(bool)] = "eliminated"
    lc[df["clinched_berth"].to_numpy(bool) & ~df["seed_locked"].to_numpy(bool)] = "clinched_not_locked"
    lc[df["seed_locked"].to_numpy(bool)] = "seed_locked"
    return lc


# ------------------------------------------------------------------ load
games = pd.read_parquet(IN / "games_et.parquet")
lock = pd.read_parquet(IN / "lock_states.parquet")
panel = pd.read_parquet(IN / "player_week_panel.parquet")
legs = pd.read_parquet(IN / "prop_legs_hist.parquet")
cov = json.load(open(IN / "coverage_audit.json"))
live_ctx = json.load(open(IN / "live_2026_context.json"))
log(f"loaded games={games.shape} lock={lock.shape} panel={panel.shape} legs={legs.shape}")

results = {
    "study": "FBQ-FS-20261229-1735-0124",
    "title": "NFL late-season rest and locked-seed starters: player prop hit rates, near-miss lines, and inverse side",
    "date_utc": "2026-12-29",
    "holdout_max": HOLDOUT_MAX,
    "harness_fee_formula": "ceil(7*p*(1-p))/100 per contract (Kalshi taker)",
}

# ------------------------------------------------------------------ 1. coverage / lock-state audit
w17_18_games = games[(games.week.isin([17, 18])) & (games.season <= 2025)]
lk = lock[lock.season <= 2026].copy()
lk["lockclass"] = lockclass_of(lk)
lock_audit = {
    "seasons_lock_states": [int(lock.season.min()), int(lock.season.max())],
    "weeks_lock_states": sorted(int(w) for w in lock.week.unique()),
    "note_w18_only_2021_plus": "W18 added in 2021; 2012-2020 seasons had 17 weeks",
    "tiebreaker_method": "scenario enumeration over all remaining games; ranking by win% + division% + conference% + point diff (approximate NFL tiebreakers, not full league rules)",
    "by_season_week_lockclass_counts": {},
    "nothing_to_play_by_season": {
        str(int(k)): int(v) for k, v in lk.groupby("season")["nothing_to_play"].sum().items()
    },
    "seed_locked_team_weeks": lk[lk.seed_locked][
        ["season", "week", "team", "pre_w", "pre_l", "seed_min", "seed_max", "top_seed_locked"]
    ].to_dict("records"),
}
for (s, w), g in lk.groupby(["season", "week"]):
    lock_audit["by_season_week_lockclass_counts"][f"{int(s)}_W{int(w)}"] = (
        g["lockclass"].value_counts().to_dict()
    )
results["lock_states"] = lock_audit

data_audit = {
    "schedules_seasons": [int(games.season.min()), int(games.season.max())],
    "w17_18_games_2012_2025": int(len(w17_18_games)),
    "panel_seasons": [int(panel.season.min()), int(panel.season.max())],
    "panel_rows": int(len(panel)),
    "panel_w17_18_lock_rows_2013_2025": int(
        ((panel.season <= 2025) & (panel.week.isin([17, 18])) & panel.has_lock_state).sum()
    ),
    "prop_legs_rows": int(len(legs)),
    "prop_legs_seasons": sorted(int(s) for s in legs.season.unique()),
    "prop_legs_markets": legs.market.value_counts().to_dict(),
    "prop_legs_w17_18_lock_rows": int(
        (legs.week.isin([17, 18]) & legs.has_lock_state).sum()
    ),
    "prop_price_source": "real-vig consensus_main (median of >=4 books, vig 1%-15%); NO translated_main_fair rows; real book asks used, Kalshi taker fee applied as fee sensitivity (not a real Kalshi ask claim)",
    "rest_flags": {
        "seasons_with_rest_flag": sorted(
            int(s) for s in panel[(panel.week.isin([17, 18])) & (panel.rest_flag == 1)].season.unique()
        ),
        "seasons_with_rest_timing": sorted(
            int(s) for s in panel[(panel.week.isin([17, 18])) & (panel.rest_timing_available == 1)].season.unique()
        ),
        "note": "rest_flag = injury-report text containing 'rest' (practice rest); out_flag = official report_status 'Out'; timing only 2021-2024",
        "seasons_with_out_flag": sorted(
            int(s) for s in panel[(panel.week.isin([17, 18])) & (panel.out_flag == 1)].season.unique()
        ),
        "w17_18_locked_rows_out_or_rest": int(
            ((panel.season <= 2025) & (panel.week.isin([17, 18])) & panel.has_lock_state &
             (panel.out_or_rest_flag == 1)).sum()
        ),
    },
    "kalshi_coverage": cov,
    "kalshi_gaps": {
        "quote_time_log_nfl_prop_rows": int(cov["f3_global"]["nfl_prop_rows_in_quote_time_log"]),
        "quote_time_log_nfl_series_seen": cov["f3_global"]["nfl_series_seen"],
        "ladder_snapshot_slate_dates": cov["kalshi_nfl_props"]["ladder_snapshot"]["slate_dates"],
        "settled_kxnfl_outcomes": int(cov["results_kxnfl_settled"]),
        "historical_2025_w17_18_kalshi_prop_asks": 0,
        "live_2026_w17_18_kalshi_prop_asks": 0,
    },
}
results["data"] = data_audit
log("coverage audit done")

# ------------------------------------------------------------------ 2. mechanism: snap-share / stat shock
pan = panel[(panel.season <= 2025) & panel.week.isin([17, 18]) & panel.has_lock_state].copy()
pan["lockclass"] = lockclass_of(pan)
pan = pan[pan.snap_available == 1].copy()
LOCKCLASSES = ["seed_locked", "clinched_not_locked", "eliminated", "alive"]
ROLES = ["starter", "backup", "other"]

# 2a. W17/18 snap table by lockclass x role
snap_rows = []
for role in ROLES:
    for lc in LOCKCLASSES:
        d = pan[(pan.role == role) & (pan.lockclass == lc)]
        if len(d) == 0:
            continue
        k = int((d.offense_pct_obs <= 0.5).sum())
        snap_rows.append({
            "role": role, "lockclass": lc, "n": int(len(d)),
            "n_games": int(d.game_id.nunique()),
            "mean_offense_pct": float(d.offense_pct_obs.mean()),
            "median_offense_pct": float(d.offense_pct_obs.median()),
            "played_rate": float(d.played.mean()),
            "pct_snap_le_50": float(k / len(d)),
            "pct_snap_le_50_wilson95": wilson_ci(k, len(d)),
            "mean_offense_snaps": float(d.offense_snaps.mean()) if d.offense_snaps.notna().any() else None,
        })

# 2b. season baseline (weeks 10-16 starters; lock states only exist for W17/18)
base_pan = panel[(panel.season <= 2025) & panel.week.between(10, 16)].copy()
base_pan = base_pan[(base_pan.snap_available == 1) & (base_pan.role == "starter")]
base_all = base_pan
base_alive = base_pan  # season baseline: all W10-16 starters
baseline = {
    "rows_starter_w10_16": int(len(base_all)),
    "mean_offense_pct_all": float(base_all.offense_pct_obs.mean()),
    "mean_offense_pct_alive": float(base_alive.offense_pct_obs.mean()),
    "played_rate_all": float(base_all.played.mean()),
    "note": "weeks 10-16 all starters; no lock-state columns exist outside W17/18",
}

# 2c. cluster bootstrap differences vs alive W17/18 (starter) and vs weeks 10-16 baseline
shock_tests = {}
for role in ["starter", "backup"]:
    alive_d = pan[(pan.role == role) & (pan.lockclass == "alive")]
    for lc in ["seed_locked", "clinched_not_locked", "eliminated"]:
        d = pan[(pan.role == role) & (pan.lockclass == lc)]
        if len(d) < 2 or len(alive_d) < 2:
            continue
        r = cluster_boot_mean_diff(
            d.offense_pct_obs.values, d.game_id.values,
            alive_d.offense_pct_obs.values, alive_d.game_id.values,
            B=1500, seed=SEED + 11)
        r2 = cluster_boot_mean_diff(
            d.played.values, d.game_id.values,
            alive_d.played.values, alive_d.game_id.values,
            B=1500, seed=SEED + 17)
        shock_tests[f"{role}|{lc}_vs_alive"] = {
            "n": int(len(d)), "n_alive": int(len(alive_d)),
            "offense_pct_diff": r["diff"], "offense_pct_diff_ci95": r["ci"],
            "offense_pct_p_two": r["p_two_sided"],
            "played_diff": r2["diff"], "played_diff_ci95": r2["ci"],
            "played_p_two": r2["p_two_sided"],
        }

# starter seed_locked vs W10-16 alive baseline
d_sl = pan[(pan.role == "starter") & (pan.lockclass == "seed_locked")]
r_base = cluster_boot_mean_diff(
    d_sl.offense_pct_obs.values, d_sl.game_id.values,
    base_alive.offense_pct_obs.values, base_alive.game_id.values,
    B=1500, seed=SEED + 23)
shock_tests["starter|seed_locked_vs_w10_16_alive_baseline"] = {
    "n": int(len(d_sl)), "n_baseline": int(len(base_alive)),
    "offense_pct_diff": r_base["diff"], "offense_pct_diff_ci95": r_base["ci"],
    "offense_pct_p_two": r_base["p_two_sided"],
    "baseline_mean": float(base_alive.offense_pct_obs.mean()),
}

# 2d. stat distribution vs same-player prior5 baseline, W17/18 by lockclass x role
STAT_COLS = ["receptions", "targets", "receiving_yards", "rushing_yards", "carries",
             "passing_yards", "anytime_td"]
PRIOR_MAP = {
    "receptions": "prior_receptions_avg5",
    "targets": "prior_targets_avg5",
    "receiving_yards": "prior_receiving_yards_avg5",
    "rushing_yards": "prior_rushing_yards_avg5",
    "carries": "prior_carries_avg5",
    "passing_yards": "prior_passing_yards_avg5",
    "anytime_td": "prior_anytime_td_avg5",
}
stat_rows = []
for role in ["starter", "backup", "other"]:
    for lc in LOCKCLASSES:
        d = pan[(pan.role == role) & (pan.lockclass == lc)]
        if len(d) == 0:
            continue
        rec = {"role": role, "lockclass": lc, "n": int(len(d)), "n_games": int(d.game_id.nunique())}
        for c in STAT_COLS:
            pc = PRIOR_MAP[c]
            if c in d.columns and pc in d.columns and d[pc].notna().any():
                rec[f"{c}_mean"] = float(d[c].mean())
                rec[f"{c}_prior5_mean"] = float(d[pc].mean())
                rec[f"{c}_ratio_vs_prior5"] = (
                    float(d[c].mean() / d[pc].mean()) if d[pc].mean() > 0 else None
                )
        stat_rows.append(rec)

# cluster bootstrap for seed_locked starter stats vs alive starter stats (ratio/diff)
stat_tests = {}
for c in STAT_COLS:
    pc = PRIOR_MAP[c]
    d = pan[(pan.role == "starter") & (pan.lockclass == "seed_locked")]
    a = pan[(pan.role == "starter") & (pan.lockclass == "alive")]
    if len(d) >= 2 and len(a) >= 2:
        rd = cluster_boot_mean_diff(d[c].values, d.game_id.values, a[c].values, a.game_id.values,
                                    B=1500, seed=SEED + 31)
        stat_tests[f"starter|{c}|seed_locked_vs_alive"] = {
            "n_seed_locked": int(len(d)), "n_alive": int(len(a)),
            "seed_locked_mean": float(d[c].mean()), "alive_mean": float(a[c].mean()),
            "diff": rd["diff"], "diff_ci95": rd["ci"], "p_two": rd["p_two_sided"],
        }

# 2e. rest timing table (2021-2025 only, timing 2021-2024)
rest_pan = pan[pan.season >= 2021].copy()
rest_rows = []
for role in ["starter", "backup"]:
    for flag_name, flag_col in [("rest_flag", "rest_flag"), ("late_rest_news", "late_rest_news"),
                                ("out_flag", "out_flag"), ("late_out_news", "late_out_news"),
                                ("out_or_rest_flag", "out_or_rest_flag")]:
        for lc_group, mask in [
            ("seed_locked", rest_pan.lockclass == "seed_locked"),
            ("nothing_to_play_other", rest_pan.lockclass.isin(["clinched_not_locked", "eliminated"])),
            ("alive", rest_pan.lockclass == "alive"),
        ]:
            d = rest_pan[(rest_pan.role == role) & mask]
            for val in [0, 1]:
                sub = d[d[flag_col] == val]
                if len(sub) == 0:
                    continue
                rest_rows.append({
                    "role": role, "flag": flag_name, "lockgroup": lc_group, "flag_value": int(val),
                    "n": int(len(sub)), "mean_offense_pct": float(sub.offense_pct_obs.mean()),
                    "played_rate": float(sub.played.mean()),
                    "mean_hours_before": (
                        float(sub.rest_report_hours_before.mean())
                        if sub.rest_report_hours_before.notna().any() else None
                    ),
                })

# 2f. seed_locked starter snap share by season + expanding-window walk-forward
season_rows = []
for s, d in pan[(pan.role == "starter") & (pan.lockclass == "seed_locked")].groupby("season"):
    season_rows.append({
        "season": int(s), "n": int(len(d)),
        "mean_offense_pct": float(d.offense_pct_obs.mean()),
        "played_rate": float(d.played.mean()),
    })
# expanding-window linear model on starter snap share: y ~ seed_locked, clinched, eliminated
sp = pan[pan.role == "starter"].copy()
wf_mech_rows = []
for test_season in range(2016, 2026):
    tr = sp[sp.season < test_season]
    te = sp[sp.season == test_season]
    if len(tr[tr.lockclass == "seed_locked"]) < 5 or len(te[te.lockclass == "seed_locked"]) < 1:
        continue
    # strict chronology check
    assert tr.game_id.nunique() > 0 and set(tr.game_id).isdisjoint(set(te.game_id))
    Xtr = np.column_stack([
        np.ones(len(tr)),
        (tr.lockclass == "seed_locked").astype(float),
        (tr.lockclass == "clinched_not_locked").astype(float),
        (tr.lockclass == "eliminated").astype(float),
    ])
    ytr = tr.offense_pct_obs.values
    beta = np.linalg.lstsq(Xtr, ytr, rcond=None)[0]
    Xte = np.column_stack([
        np.ones(len(te)),
        (te.lockclass == "seed_locked").astype(float),
        (te.lockclass == "clinched_not_locked").astype(float),
        (te.lockclass == "eliminated").astype(float),
    ])
    pred = Xte @ beta
    te_sl = te.lockclass == "seed_locked"
    wf_mech_rows.append({
        "test_season": int(test_season),
        "n_train": int(len(tr)), "n_test": int(len(te)),
        "n_test_seed_locked_starters": int(te_sl.sum()),
        "pred_seed_locked_snap": float(pred[te_sl].mean()) if te_sl.any() else None,
        "obs_seed_locked_snap": float(te[te_sl].offense_pct_obs.mean()) if te_sl.any() else None,
        "oos_mae_all_starters": float(np.mean(np.abs(pred - te.offense_pct_obs.values))),
        "oos_brier_snap_le_50": None,
    })
    # brier for snap<=50% using predicted probability? use linear clip
    if te_sl.any():
        p50 = np.clip(pred, 0, 1)
        # rough logistic transform around 0.5 threshold is not valid; instead report MAE only
wf_mech_summary = {}
if wf_mech_rows:
    wf_mech_summary = {
        "folds": wf_mech_rows,
        "mean_abs_error_pred_vs_obs_seed_locked_snap": float(np.mean([
            abs(r["pred_seed_locked_snap"] - r["obs_seed_locked_snap"])
            for r in wf_mech_rows if r["pred_seed_locked_snap"] is not None and r["obs_seed_locked_snap"] is not None
        ])),
    }

results["mechanism"] = {
    "snap_table_w17_18_2013_2025": snap_rows,
    "season_baseline_w10_16_alive_starters": baseline,
    "shock_tests_vs_alive": shock_tests,
    "stat_distribution_by_lockclass_role": stat_rows,
    "starter_stat_tests_seed_locked_vs_alive": stat_tests,
    "rest_timing_table_2021_2025": rest_rows,
    "rest_flag_caveat": "rest_flag is injury-report 'rest' text (practice rest); out_flag is official report_status 'Out' (game-day inactive); both are pregame-observable. late_* flags need report date_modified (2021-2024 only)",
    "seed_locked_starter_by_season": season_rows,
    "expanding_walk_forward_snap": wf_mech_summary,
}
log("mechanism analysis done")

# ------------------------------------------------------------------ 3. historical prop-leg pricing test
w = legs[(legs.week.isin([17, 18])) & legs.has_lock_state & (legs.slate_date_et <= HOLDOUT_MAX)].copy()
w["lockclass"] = lockclass_of(w)

# side-level rows
side_frames = []
for side, ycol, pcol, fcol in [
    ("over", "y_over", "over_ask", "over_fair"),
    ("under", "y_over", "under_ask", "under_fair"),
]:
    d = w.copy()
    d["side"] = side
    d["hit"] = d[ycol].astype(float) if side == "over" else 1.0 - d[ycol].astype(float)
    d["price"] = d[pcol].astype(float)
    d["fair"] = d[fcol].astype(float)
    side_frames.append(d)
side = pd.concat(side_frames, ignore_index=True)
side = side[(side.price >= 0.01) & (side.price <= 0.99)].copy()
side["in_band"] = side.price.between(PRICE_LO, PRICE_HI)


def _line_minus_prior(d):
    """Market line minus strictly-prior 5-week average stat (market-specific)."""
    out = np.full(len(d), np.nan)
    mapping = [("player_receptions", "prior_receptions_avg5"),
               ("player_reception_yds", "prior_receiving_yards_avg5"),
               ("player_rush_yds", "prior_rushing_yards_avg5")]
    for mkt, col in mapping:
        mm = d.market.values == mkt
        if mm.any() and col in d.columns:
            out[mm] = (pd.to_numeric(d.loc[mm, "line"], errors="coerce").values
                       - pd.to_numeric(d.loc[mm, col], errors="coerce").values)
    return out


side["line_minus_prior"] = _line_minus_prior(side)

REGISTERED = [
    ("seed_locked_starter_under", "lockclass", "seed_locked", "starter", "under"),
    ("seed_locked_backup_over", "lockclass", "seed_locked", "backup", "over"),
    ("clinched_not_locked_starter_under", "lockclass", "clinched_not_locked", "starter", "under"),
    ("clinched_not_locked_backup_over", "lockclass", "clinched_not_locked", "backup", "over"),
    ("eliminated_starter_under", "lockclass", "eliminated", "starter", "under"),
    ("eliminated_backup_over", "lockclass", "eliminated", "backup", "over"),
    ("alive_starter_under", "lockclass", "alive", "starter", "under"),
    ("alive_backup_over", "lockclass", "alive", "backup", "over"),
    ("late_rest_starter_under", "late_rest_news", 1, "starter", "under"),
    ("late_rest_backup_over", "late_rest_news", 1, "backup", "over"),
    ("seed_locked_other_over", "lockclass", "seed_locked", "other", "over"),
    ("clinched_not_locked_other_over", "lockclass", "clinched_not_locked", "other", "over"),
    ("eliminated_other_over", "lockclass", "eliminated", "other", "over"),
    ("alive_other_over", "lockclass", "alive", "other", "over"),
    ("late_rest_other_over", "late_rest_news", 1, "other", "over"),
    ("seed_locked_starter_under_line_ge_prior", "lockclass_geprior", "seed_locked", "starter", "under"),
    ("clinched_not_locked_starter_under_line_ge_prior", "lockclass_geprior", "clinched_not_locked", "starter", "under"),
    ("eliminated_starter_under_line_ge_prior", "lockclass_geprior", "eliminated", "starter", "under"),
    ("alive_starter_under_line_ge_prior", "lockclass_geprior", "alive", "starter", "under"),
    ("nothing_to_play_starter_under_line_ge_prior", "nothing_to_play_geprior", 1, "starter", "under"),
    ("nothing_to_play_starter_under_line_dropped_ge1", "nothing_to_play_dropped", 1, "starter", "under"),
    # Extension 1: official injury-report Out / any rest-or-out signal (pregame-observable)
    ("official_out_starter_under", "out_flag", 1, "starter", "under"),
    ("official_out_backup_over", "out_flag", 1, "backup", "over"),
    ("official_out_other_over", "out_flag", 1, "other", "over"),
    ("out_or_rest_starter_under", "out_or_rest_flag", 1, "starter", "under"),
    ("out_or_rest_backup_over", "out_or_rest_flag", 1, "backup", "over"),
    ("out_or_rest_other_over", "out_or_rest_flag", 1, "other", "over"),
    ("late_out_news_starter_under", "late_out_news", 1, "starter", "under"),
    ("late_out_news_backup_over", "late_out_news", 1, "backup", "over"),
    ("late_news_any_starter_under", "late_news_any", 1, "starter", "under"),
    ("late_news_any_backup_over", "late_news_any", 1, "backup", "over"),
]
NTP_LC = ["seed_locked", "clinched_not_locked", "eliminated"]


def select_mask(df, col, val, role, sd):
    m = (df.role == role) & (df.side == sd) & df.in_band
    if col == "lockclass":
        m &= df.lockclass == val
    elif col == "lockclass_geprior":
        m &= (df.lockclass == val) & df.line_minus_prior.notna() & (df.line_minus_prior >= 0)
    elif col == "nothing_to_play_geprior":
        m &= df.lockclass.isin(NTP_LC) & df.line_minus_prior.notna() & (df.line_minus_prior >= 0)
    elif col == "nothing_to_play_dropped":
        m &= df.lockclass.isin(NTP_LC) & df.line_minus_prior.notna() & (df.line_minus_prior <= -1.0)
    else:
        m &= df[col].astype(int) == int(val)
    return m


look_results = []
LATE_FLAG_COLS = {"late_rest_news", "late_out_news", "late_news_any"}
for name, col, val, role, sd in REGISTERED:
    if col in LATE_FLAG_COLS:
        pool = side[side.season >= 2021]
    else:
        pool = side
    m = select_mask(pool, col, val, role, sd)
    d = pool[m]
    n = len(d)
    rec = {"look": name, "role": role, "side": sd, "lockclass": val if col == "lockclass" else None,
           "flag_col": col, "n": int(n), "n_games": int(d.game_id.nunique()),
           "n_dates": int(d.slate_date_et.nunique()),
           "price_band": [PRICE_LO, PRICE_HI]}
    if n > 0:
        k = int(d.hit.sum())
        rec.update({
            "hit_rate": float(d.hit.mean()),
            "hit_rate_wilson95": wilson_ci(k, n),
            "mean_price": float(d.price.mean()),
            "mean_fair_B1": float(d.fair.mean()),
            "hit_minus_fair_pp": float(100.0 * (d.hit.mean() - d.fair.mean())),
            "hit_minus_price_pp": float(100.0 * (d.hit.mean() - d.price.mean())),
        })
        # game-cluster bootstrap ROI and hit-fair
        br = bootstrap_roi_cluster(d.hit.values, d.price.values, d.game_id.values, B=B_BOOT, seed=SEED + 101)
        br_date = bootstrap_roi_cluster(d.hit.values, d.price.values, d.slate_date_et.values, B=B_BOOT, seed=SEED + 103)
        rec.update({
            "roi_pre_fee": br["roi_pre"],
            "roi_post_fee_kalshi_sched": br["roi_post"],
            "roi_post_fee_ci95_game": br["ci_game"],
            "roi_post_fee_ci95_date": br_date["ci_game"],
            "p_roi_post_le0_game": br["p_le0"],
            "n_clusters_game": br["n_clusters"],
            "n_clusters_date": br_date["n_clusters"],
        })
        # hit-fair cluster bootstrap
        codes, uniq = pd.factorize(pd.Series(list(d.game_id.values)).astype(str))
        C = len(uniq)
        vals = (d.hit.values - d.fair.values)
        s = np.bincount(codes, weights=vals, minlength=C)
        cnt = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(SEED + 107)
        bdiff = np.empty(1500)
        for b in range(1500):
            ii = rng.integers(0, C, C)
            bdiff[b] = s[ii].sum() / cnt[ii].sum()
        rec["hit_minus_fair_ci95_game"] = [
            float(np.percentile(bdiff, 2.5) * 100.0), float(np.percentile(bdiff, 97.5) * 100.0)
        ]
        rec["p_hit_minus_fair_two_sided"] = float(min(1.0, 2 * min(np.mean(bdiff <= 0), np.mean(bdiff >= 0))))
        rec["insufficient_n"] = bool(n < MIN_N_BH)
    else:
        rec.update({"insufficient_n": True})
    look_results.append(rec)

# BH across all 10 registered looks (insufficient_n -> p_bh=1)
p_for_bh = []
for r in look_results:
    if r.get("insufficient_n", True) or r.get("p_roi_post_le0_game") is None:
        p_for_bh.append(1.0)
    else:
        p_for_bh.append(float(r["p_roi_post_le0_game"]))
q_bh = bh_adjust(p_for_bh)
p_hit_for_bh = []
for r in look_results:
    if r.get("insufficient_n", True) or r.get("p_hit_minus_fair_two_sided") is None:
        p_hit_for_bh.append(1.0)
    else:
        p_hit_for_bh.append(float(r["p_hit_minus_fair_two_sided"]))
q_bh_hit = bh_adjust(p_hit_for_bh)
for r, p, q, ph, qh in zip(look_results, p_for_bh, q_bh, p_hit_for_bh, q_bh_hit):
    r["p_for_bh"] = float(p)
    r["bh_q_roi"] = float(q)
    r["p_hit_fair_for_bh"] = float(ph)
    r["bh_q_hit_fair"] = float(qh)
    r["bh_significant"] = bool(q <= 0.05 and not r.get("insufficient_n", True))

# family-level summary
results["registered_looks"] = {
    "family": "primary_locked_seed_prop_legs",
    "hypothesis": "starter-over NO (starter under) and backup-over YES on locked/nothing-to-play teams, especially late rest news; ask price in 35-70c",
    "n_looks": len(look_results),
    "price_band": [PRICE_LO, PRICE_HI],
    "min_n_for_bh": MIN_N_BH,
    "bn_vs_fair_note": "B1 = real-vig consensus close no-vig fair; B2 Kalshi mid unavailable historically (0 Kalshi NFL prop rows in quote_time_log; ladder snapshot 2026 W16 only; 0 settled KXNFL outcomes)",
    "looks": look_results,
    "bh_any_significant": bool(any(r["bh_significant"] for r in look_results)),
    "bh_summary": {
        "min_q_roi": float(np.min(q_bh)),
        "min_q_hit_fair": float(np.min(q_bh_hit)),
    },
}

log("registered looks done")

# ------------------------------------------------------------------ 3b. near-miss lines and inverse side
# Half-point lines only (NFL feature-mart lines are 99.97% half-point; pushes excluded in prep).
# Near-miss loss: actual is exactly 0.5 from the line (over-loss: y=0, actual=line-0.5;
# under-loss: y=1, actual=line+0.5). Inverse side at same line wins 100% by construction -> diagnostic only.
NM_PRICE_LO, NM_PRICE_HI = 0.10, 0.90
legs_nm = legs[legs.slate_date_et.astype(str) <= HOLDOUT_MAX].copy()
legs_nm["lockclass"] = lockclass_of(legs_nm)
legs_nm["margin"] = legs_nm.actual.astype(float) - legs_nm.line.astype(float)
legs_nm["near_miss_any"] = np.isclose(np.abs(legs_nm.margin.values), 0.5, atol=1e-6)
legs_nm["nm_over_loss"] = (legs_nm.y_over.values == 0) & legs_nm.near_miss_any.values
legs_nm["nm_under_loss"] = (legs_nm.y_over.values == 1) & legs_nm.near_miss_any.values
legs_nm["integer_line"] = (legs_nm.line.astype(float).values % 1 == 0)

# strictly prior last-game stat per market (for pregame-observable inverse rule R1)
prev = np.full(len(legs_nm), np.nan)
for mkt, col in [("player_receptions", "last_receptions"),
                 ("player_reception_yds", "last_receiving_yards"),
                 ("player_rush_yds", "last_rushing_yards")]:
    if col in legs_nm.columns:
        m = legs_nm.market.values == mkt
        prev[m] = pd.to_numeric(legs_nm.loc[m, col], errors="coerce").values
legs_nm["prev_stat"] = prev
legs_nm["prev_minus_line"] = legs_nm.prev_stat - legs_nm.line
legs_nm["prev_is_nm"] = np.isclose(np.abs(legs_nm.prev_minus_line.values), 0.5, atol=1e-6)


def nm_diag_block(d, name):
    n = int(len(d))
    if n == 0:
        return {"name": name, "n": 0}
    nm = d.near_miss_any.values
    over = d.y_over.values == 0
    under = d.y_over.values == 1
    rec = {
        "name": name, "n": n,
        "n_games": int(d.game_id.nunique()), "n_dates": int(d.slate_date_et.nunique()),
        "near_miss_n": int(nm.sum()),
        "near_miss_share": float(nm.mean()),
        "near_miss_share_wilson95": wilson_ci(int(nm.sum()), n),
        "over_loss_n": int(over.sum()), "under_loss_n": int(under.sum()),
        "over_loss_near_miss_n": int((over & nm).sum()),
        "under_loss_near_miss_n": int((under & nm).sum()),
        "over_loss_near_miss_share": float((over & nm).sum() / over.sum()) if over.sum() else None,
        "under_loss_near_miss_share": float((under & nm).sum() / under.sum()) if under.sum() else None,
        "near_miss_over_loss_frac": float((over & nm).sum() / nm.sum()) if nm.sum() else None,
    }
    inv = d[d.near_miss_any.values].copy()
    if len(inv):
        inv_price = np.where(inv.nm_over_loss.values, inv.under_ask.values, inv.over_ask.values).astype(float)
        ok = (inv_price >= 0.01) & (inv_price <= 0.99)
        inv_price = inv_price[ok]
        if len(inv_price):
            hit = np.ones(len(inv_price))
            pre, cap_pre, post, cap_post = oe_roi(hit, inv_price)
            rec.update({
                "inverse_conditional_n": int(len(inv_price)),
                "mean_inverse_ask": float(inv_price.mean()),
                "inverse_conditional_roi_pre_fee": float(pre.sum() / cap_pre.sum()),
                "inverse_conditional_roi_post_fee": float(post.sum() / cap_post.sum()),
                "inverse_conditional_note": "post-game selected: inverse side wins 100% by construction; NOT tradable",
            })
    return rec


nm_blocks = {}
nm_blocks["all_hist_2023_2025"] = nm_diag_block(legs_nm, "all_hist_2023_2025")
for s_, d in legs_nm.groupby("season"):
    nm_blocks[f"season_{int(s_)}"] = nm_diag_block(d, f"season_{int(s_)}")
for mkt, d in legs_nm.groupby("market"):
    nm_blocks[f"market_{mkt}"] = nm_diag_block(d, f"market_{mkt}")
w1718_nm = legs_nm[legs_nm.week.isin([17, 18]) & legs_nm.has_lock_state].copy()
nm_blocks["w17_18_locked_state_all"] = nm_diag_block(w1718_nm, "w17_18_locked_state_all")
for lc in LOCKCLASSES:
    for role in ["starter", "backup", "other"]:
        d = w1718_nm[(w1718_nm.lockclass == lc) & (w1718_nm.role == role)]
        nm_blocks[f"w17_18|{lc}|{role}"] = nm_diag_block(d, f"w17_18|{lc}|{role}")

# pregame-observable inverse rule R1 replication: prior-game stat is exactly 0.5 from today's line
def inverse_rule_cell(name, pool):
    d = pool[pool.prev_is_nm].copy()
    rec = {"name": name, "n": int(len(d)), "rule": "prior_game_stat = today_line - 0.5 -> under; = today_line + 0.5 -> over",
           "price_band": [NM_PRICE_LO, NM_PRICE_HI]}
    if len(d) == 0:
        rec["insufficient_n"] = True
        return rec
    side = np.where(d.prev_minus_line.values < 0, "under", "over")
    hit = np.where(side == "under", 1.0 - d.y_over.values, d.y_over.values).astype(float)
    price = np.where(side == "under", d.under_ask.values, d.over_ask.values).astype(float)
    fair = np.where(side == "under", d.under_fair.values, d.over_fair.values).astype(float)
    ok = (price >= NM_PRICE_LO) & (price <= NM_PRICE_HI)
    d = d[ok]; hit = hit[ok]; price = price[ok]; fair = fair[ok]
    n = len(d)
    rec["n"] = int(n)
    if n == 0:
        rec["insufficient_n"] = True
        return rec
    rec.update({
        "n_games": int(d.game_id.nunique()), "n_dates": int(d.slate_date_et.nunique()),
        "hit_rate": float(hit.mean()), "hit_rate_wilson95": wilson_ci(int(hit.sum()), n),
        "mean_price": float(price.mean()), "mean_fair_B1": float(fair.mean()),
        "hit_minus_fair_pp": float(100.0 * (hit.mean() - fair.mean())),
        "hit_minus_price_pp": float(100.0 * (hit.mean() - price.mean())),
        "under_share": float(np.mean(side[ok] == "under")),
        "insufficient_n": bool(n < MIN_N_BH),
    })
    br = bootstrap_roi_cluster(hit, price, d.game_id.values, B=B_BOOT, seed=SEED + 401)
    brd = bootstrap_roi_cluster(hit, price, d.slate_date_et.values, B=B_BOOT, seed=SEED + 409)
    rec.update({
        "roi_pre_fee": br["roi_pre"], "roi_post_fee_kalshi_sched": br["roi_post"],
        "roi_post_fee_ci95_game": br["ci_game"], "roi_post_fee_ci95_date": brd["ci_game"],
        "p_roi_post_le0_game": br["p_le0"], "n_clusters_game": br["n_clusters"],
    })
    return rec


# ------------------------------------------------------------------ 3b2. auxiliary alt-line near-miss & inverse extension (real-vig book asks)
ALTP = IN / "nfl_alt_panel.parquet"
alt_summary = {"available": bool(ALTP.exists())}
alt_nm_blocks = {}
alt_inverse_cells = []
alt_ext_looks = []
alt_side = pd.DataFrame()
if ALTP.exists():
    ap = pd.read_parquet(ALTP)
    ap["season_int"] = ap["gid"].astype(str).str.split("_").str[0].astype(int)
    ap["week_int"] = ap["gid"].astype(str).str.split("_").str[1].astype(int)
    ap = ap[ap["slate_date"].astype(str) <= HOLDOUT_MAX].copy()
    pf2 = panel[["season", "week", "game_id", "player_id", "role", "p_playoff",
                 "clinched_berth", "eliminated", "seed_locked", "nothing_to_play",
                 "rest_flag", "late_rest_news", "out_flag", "late_out_news", "out_or_rest_flag",
                 "prior_receptions_avg5", "prior_receiving_yards_avg5", "prior_rushing_yards_avg5",
                 "last_receptions", "last_receiving_yards", "last_rushing_yards"]].copy()
    pf2 = pf2.drop_duplicates(["season", "week", "game_id", "player_id"])
    pf2 = pf2.rename(columns={"season": "p_season", "week": "p_week",
                              "game_id": "p_gid", "player_id": "p_pid"})
    ap = ap.merge(pf2, left_on=["season_int", "week_int", "gid", "pid"],
                  right_on=["p_season", "p_week", "p_gid", "p_pid"], how="left")
    ap["role"] = ap["role"].fillna("other")
    for c in ["clinched_berth", "eliminated", "seed_locked", "nothing_to_play",
              "rest_flag", "late_rest_news", "out_flag", "late_out_news", "out_or_rest_flag"]:
        ap[c] = ap[c].fillna(False).astype(int) if c in ("rest_flag", "late_rest_news", "out_flag", "late_out_news", "out_or_rest_flag") else ap[c].fillna(False).astype(bool)
    ap["has_lock_state"] = ap["p_playoff"].notna()
    ap["lockclass"] = lockclass_of(ap)
    ap["game_id"] = ap["gid"].astype(str)
    ap["slate_date_et"] = ap["slate_date"].astype(str)
    ap["y_over"] = pd.to_numeric(ap["y"], errors="coerce").fillna(0).astype(int)
    ap["over_ask"] = pd.to_numeric(ap["ask"], errors="coerce")
    ap["under_ask"] = 1.0 / pd.to_numeric(ap["under_decimal"], errors="coerce")
    ap["over_fair"] = pd.to_numeric(ap["fair"], errors="coerce")
    ap["under_fair"] = 1.0 - ap["over_fair"]
    pv = np.full(len(ap), np.nan)
    lmp = np.full(len(ap), np.nan)
    for mkt, lastcol, priorcol in [
        ("player_receptions", "last_receptions", "prior_receptions_avg5"),
        ("player_reception_yds", "last_receiving_yards", "prior_receiving_yards_avg5"),
        ("player_rush_yds", "last_rushing_yards", "prior_rushing_yards_avg5"),
    ]:
        m = ap.market.values == mkt
        pv[m] = pd.to_numeric(ap.loc[m, lastcol], errors="coerce").values
        lmp[m] = (pd.to_numeric(ap.loc[m, "line"], errors="coerce").values
                  - pd.to_numeric(ap.loc[m, priorcol], errors="coerce").values)
    ap["prev_stat"] = pv
    ap["line_minus_prior"] = lmp
    ap["prev_minus_line"] = ap["prev_stat"].astype(float) - ap["line"].astype(float)
    ap["prev_is_nm"] = np.isclose(np.abs(ap["prev_minus_line"].values), 0.5, atol=1e-6)
    ap["margin"] = ap["actual"].astype(float) - ap["line"].astype(float)
    ap["near_miss_any"] = np.isclose(np.abs(ap["margin"].values), 0.5, atol=1e-6)
    ap["nm_over_loss"] = (ap["y_over"].values == 0) & ap["near_miss_any"].values
    ap["nm_under_loss"] = (ap["y_over"].values == 1) & ap["near_miss_any"].values
    ap["integer_line"] = (ap["line"].astype(float).values % 1 == 0)
    w_ap = ap[(ap["week_int"].isin([17, 18])) & ap["has_lock_state"]].copy()
    alt_summary = {
        "available": True,
        "source": "research/freebuff_runs/fbq834_work/nfl_panel.parquet (book_2023_2025 real-vig consensus asks; ask > fair, over/under decimal implied probs sum > 1)",
        "n_rows": int(len(ap)),
        "n_games": int(ap["game_id"].nunique()),
        "n_rows_by_alt_dir": {str(k): int(v) for k, v in ap["alt_dir"].value_counts().items()},
        "markets": ap["market"].value_counts().to_dict(),
        "n_w17_18_lock_rows": int(len(w_ap)),
        "n_w17_18_lock_rows_by_alt_dir": {str(k): int(v) for k, v in w_ap["alt_dir"].value_counts().items()},
        "seed_locked_starter_rows": int(((w_ap["lockclass"] == "seed_locked") & (w_ap["role"] == "starter")).sum()),
        "seed_locked_backup_rows": int(((w_ap["lockclass"] == "seed_locked") & (w_ap["role"] == "backup")).sum()),
        "seed_locked_other_rows": int(((w_ap["lockclass"] == "seed_locked") & (w_ap["role"] == "other")).sum()),
        "where_ask_gt_fair": float((ap["over_ask"] > ap["over_fair"]).mean()),
        "books_ge4_share": float((pd.to_numeric(ap["books"], errors="coerce") >= 4).mean()),
        "note": "auxiliary real-vig book-ask alt-line panel (main+high+low); not used for synthetic-ask claims; joint by game_id/player_id to ET slate dates and pre-kickoff lock states",
    }
    alt_nm_blocks["alt_all_hist_2023_2025"] = nm_diag_block(ap, "alt_all_hist_2023_2025")
    for ad, d in ap.groupby("alt_dir"):
        alt_nm_blocks[f"alt_dir_{ad}"] = nm_diag_block(d, f"alt_dir_{ad}")
    alt_nm_blocks["alt_w17_18_locked_state_all"] = nm_diag_block(w_ap, "alt_w17_18_locked_state_all")
    for lc in LOCKCLASSES:
        for role in ["starter", "backup", "other"]:
            d = w_ap[(w_ap.lockclass == lc) & (w_ap.role == role)]
            alt_nm_blocks[f"alt_w17_18|{lc}|{role}"] = nm_diag_block(d, f"alt_w17_18|{lc}|{role}")
    alt_inverse_cells = [
        inverse_rule_cell("prior_game_nm_inverse_alt_all_hist", ap),
        inverse_rule_cell("prior_game_nm_inverse_alt_main_only", ap[ap.alt_dir == "main"]),
        inverse_rule_cell("prior_game_nm_inverse_alt_high_low", ap[ap.alt_dir != "main"]),
        inverse_rule_cell("prior_game_nm_inverse_alt_w17_18_locked", w_ap),
        inverse_rule_cell("prior_game_nm_inverse_alt_w17_18_starter_locked", w_ap[w_ap.role == "starter"]),
        inverse_rule_cell("prior_game_nm_inverse_alt_official_out", ap[ap.out_flag == 1]),
    ]
    # alt-line hypothesis sensitivity looks (real-vig asks, 35-70c band)
    alt_frames = []
    for sd, ycol, pcol, fcol in [
        ("over", "y_over", "over_ask", "over_fair"),
        ("under", "y_over", "under_ask", "under_fair"),
    ]:
        dd = ap.copy()
        dd["side"] = sd
        dd["hit"] = dd[ycol].astype(float) if sd == "over" else 1.0 - dd[ycol].astype(float)
        dd["price"] = dd[pcol].astype(float)
        dd["fair"] = dd[fcol].astype(float)
        alt_frames.append(dd)
    alt_side = pd.concat(alt_frames, ignore_index=True)
    alt_side = alt_side[(alt_side.price >= 0.01) & (alt_side.price <= 0.99)].copy()
    alt_side["in_band"] = alt_side.price.between(PRICE_LO, PRICE_HI)
    for lname, mask in [
        ("alt_seed_locked_starter_under", (alt_side.lockclass == "seed_locked") & (alt_side.role == "starter") & (alt_side.side == "under")),
        ("alt_seed_locked_backup_over", (alt_side.lockclass == "seed_locked") & (alt_side.role == "backup") & (alt_side.side == "over")),
        ("alt_nothing_to_play_starter_under", alt_side.lockclass.isin(NTP_LC) & (alt_side.role == "starter") & (alt_side.side == "under")),
        ("alt_nothing_to_play_backup_over", alt_side.lockclass.isin(NTP_LC) & (alt_side.role == "backup") & (alt_side.side == "over")),
        ("alt_official_out_starter_under", (alt_side.out_flag == 1) & (alt_side.role == "starter") & (alt_side.side == "under")),
        ("alt_official_out_backup_over", (alt_side.out_flag == 1) & (alt_side.role == "backup") & (alt_side.side == "over")),
    ]:
        d = alt_side[mask & alt_side.in_band]
        n = len(d)
        rec = {"look": lname, "n": int(n), "n_games": int(d.game_id.nunique()),
               "n_dates": int(d.slate_date_et.nunique()), "price_band": [PRICE_LO, PRICE_HI]}
        if n > 0:
            rec.update({
                "hit_rate": float(d.hit.mean()),
                "hit_rate_wilson95": wilson_ci(int(d.hit.sum()), n),
                "mean_price": float(d.price.mean()),
                "mean_fair_B1": float(d.fair.mean()),
                "hit_minus_fair_pp": float(100.0 * (d.hit.mean() - d.fair.mean())),
            })
            br = bootstrap_roi_cluster(d.hit.values, d.price.values, d.game_id.values, B=B_BOOT, seed=SEED + 101)
            rec.update({
                "roi_pre_fee": br["roi_pre"],
                "roi_post_fee_kalshi_sched": br["roi_post"],
                "roi_post_fee_ci95_game": br["ci_game"],
                "p_roi_post_le0_game": br["p_le0"],
                "n_clusters_game": br["n_clusters"],
                "insufficient_n": bool(n < MIN_N_BH),
            })
        else:
            rec["insufficient_n"] = True
        alt_ext_looks.append(rec)
    log(f"alt-line extension: rows={len(ap)} w17_18_locked={len(w_ap)} seed_locked_starter={alt_summary['seed_locked_starter_rows']}")

inv_pool_locked = legs_nm[(legs_nm.week.isin([17, 18])) & legs_nm.has_lock_state & (legs_nm.lockclass != "alive")]
inverse_results = [
    inverse_rule_cell("prior_game_nm_inverse_all_hist", legs_nm),
    inverse_rule_cell("prior_game_nm_inverse_w17_18", legs_nm[legs_nm.week.isin([17, 18]) & legs_nm.has_lock_state]),
    inverse_rule_cell("prior_game_nm_inverse_w17_18_locked", inv_pool_locked),
    inverse_rule_cell("prior_game_nm_inverse_w17_18_starter_locked",
                      inv_pool_locked[inv_pool_locked.role == "starter"]),
    inverse_rule_cell("prior_game_nm_inverse_w17_18_clinched_starter",
                      inv_pool_locked[(inv_pool_locked.lockclass == "clinched_not_locked") &
                                      (inv_pool_locked.role == "starter")]),
    inverse_rule_cell("prior_game_nm_inverse_w17_18_other_locked",
                      inv_pool_locked[inv_pool_locked.role == "other"]),
    inverse_rule_cell("prior_game_nm_inverse_late_rest_news",
                      legs_nm[(legs_nm.season >= 2021) & (legs_nm.late_rest_news == 1)]),
    inverse_rule_cell("prior_game_nm_inverse_official_out",
                      legs_nm[legs_nm.out_flag == 1]),
    inverse_rule_cell("prior_game_nm_inverse_late_out_news",
                      legs_nm[(legs_nm.season >= 2021) & (legs_nm.late_out_news == 1)]),
    inverse_rule_cell("prior_game_nm_inverse_out_or_rest_w17_18_starter_locked",
                      legs_nm[legs_nm.week.isin([17, 18]) & legs_nm.has_lock_state &
                              (legs_nm.lockclass != "alive") & (legs_nm.role == "starter") &
                              (legs_nm.out_or_rest_flag == 1)]),
] + alt_inverse_cells
inv_p = [1.0 if r.get("insufficient_n", True) or r.get("p_roi_post_le0_game") is None
         else float(r["p_roi_post_le0_game"]) for r in inverse_results]
inv_q = bh_adjust(inv_p)
inv_holm = holm_adjust(inv_p)
for r, pv, q, h in zip(inverse_results, inv_p, inv_q, inv_holm):
    r["p_for_bh"] = float(pv); r["bh_q_roi"] = float(q); r["holm_p_roi"] = float(h)
    r["bh_significant"] = bool(q <= 0.05 and not r.get("insufficient_n", True))
nm_blocks.update(alt_nm_blocks)
results["near_miss"] = {
    "definition": "half-point lines: near-miss loss = |actual - line| == 0.5; pushes excluded; 4 integer-line legs reported separately",
    "n_integer_line_legs": int(legs_nm.integer_line.sum()),
    "diagnostic_blocks": nm_blocks,
    "diagnostic_caveat": "inverse-conditional ROI on near-miss rows is 100% by construction and selected after the final stat is known; excluded from EDGE claims and formal multiplicity family",
}
results["alt_lines_extension"] = {
    "family": "auxiliary_real_vig_alt_line_panel",
    "summary": alt_summary,
    "registered_looks": alt_ext_looks,
    "note": "real-vig book asks from nfl_panel (ask>fair); used as auxiliary near-miss/inverse power check and alt-line sensitivity; BH applied in global ledger",
}
results["near_miss_inverse_rules"] = {
    "family": "pregame_observable_inverse_rule_R1",
    "min_n_for_bh": MIN_N_BH, "price_band": [NM_PRICE_LO, NM_PRICE_HI],
    "cells": inverse_results,
    "bh_any_significant": bool(any(r["bh_significant"] for r in inverse_results)),
    "bh_summary": {"min_q_roi": float(np.min(inv_q)), "min_holm_p": float(np.min(inv_holm))},
}
log("near-miss and inverse-side analysis done")

# ------------------------------------------------------------------ 3c. market line adjustment diagnostic
legs_line = legs[legs.slate_date_et.astype(str) <= HOLDOUT_MAX].copy()
legs_line["lockclass"] = lockclass_of(legs_line)
legs_line["line_minus_prior"] = _line_minus_prior(legs_line)
line_gap_rows = []
for lc in LOCKCLASSES:
    for role in ROLES:
        d = legs_line[(legs_line.week.isin([17, 18])) & legs_line.has_lock_state &
                      (legs_line.lockclass == lc) & (legs_line.role == role)]
        d = d[d.line_minus_prior.notna()]
        if len(d) == 0:
            continue
        v = d.line_minus_prior.values.astype(float)
        codes, uniq = pd.factorize(pd.Series(d.game_id.values).astype(str))
        C = len(uniq)
        sums = np.bincount(codes, weights=v, minlength=C)
        cnts = np.bincount(codes, minlength=C).astype(float)
        rng = np.random.default_rng(SEED + 401)
        boots = np.empty(1000)
        for bi in range(1000):
            ii = rng.integers(0, C, C)
            boots[bi] = sums[ii].sum() / cnts[ii].sum()
        lo, hi = np.percentile(boots, [2.5, 97.5])
        line_gap_rows.append({
            "lockclass": lc, "role": role, "n": int(len(d)),
            "n_games": int(d.game_id.nunique()),
            "mean_line_minus_prior": float(v.mean()),
            "mean_ci95_game": [float(lo), float(hi)],
            "median_line_minus_prior": float(np.median(v)),
            "share_line_ge_prior": float((v >= 0).mean()),
            "mean_line": float(d.line.mean()),
            "insufficient_n": bool(len(d) < MIN_N_BH),
        })
baseline_gap = None
d_base = legs_line[(legs_line.week.between(10, 16)) & (legs_line.role == "starter")]
d_base = d_base[d_base.line_minus_prior.notna()]
if len(d_base):
    vv = d_base.line_minus_prior.values.astype(float)
    baseline_gap = {
        "scope": "W10-16 all starters (no lock state; pre-rest baseline)", "n": int(len(d_base)),
        "n_games": int(d_base.game_id.nunique()),
        "mean_line_minus_prior": float(vv.mean()),
        "median_line_minus_prior": float(np.median(vv)),
        "share_line_ge_prior": float((vv >= 0).mean()),
        "insufficient_n": bool(len(d_base) < MIN_N_BH),
    }
lg_test = None
d_sl_gap = legs_line[(legs_line.week.isin([17, 18])) & legs_line.has_lock_state &
                     (legs_line.lockclass == "seed_locked") & (legs_line.role == "starter")]
d_sl_gap = d_sl_gap[d_sl_gap.line_minus_prior.notna()]
d_al_gap = legs_line[(legs_line.week.isin([17, 18])) & legs_line.has_lock_state &
                     (legs_line.lockclass == "alive") & (legs_line.role == "starter")]
d_al_gap = d_al_gap[d_al_gap.line_minus_prior.notna()]
if len(d_sl_gap) >= MIN_N_BH and len(d_al_gap) >= MIN_N_BH:
    rr = cluster_boot_mean_diff(d_sl_gap.line_minus_prior.values, d_sl_gap.game_id.values,
                                d_al_gap.line_minus_prior.values, d_al_gap.game_id.values,
                                B=1500, seed=SEED + 409)
    lg_test = {
        "sufficient_n": True,
        "n_seed_locked": int(len(d_sl_gap)), "n_alive": int(len(d_al_gap)),
        "seed_locked_mean_line_minus_prior": float(d_sl_gap.line_minus_prior.mean()),
        "alive_mean_line_minus_prior": float(d_al_gap.line_minus_prior.mean()),
        "diff": rr["diff"], "diff_ci95": rr["ci"], "p_two": rr["p_two_sided"],
    }
else:
    lg_test = {
        "sufficient_n": False,
        "n_seed_locked": int(len(d_sl_gap)), "n_alive": int(len(d_al_gap)),
        "seed_locked_mean_line_minus_prior": (float(d_sl_gap.line_minus_prior.mean())
                                               if len(d_sl_gap) else None),
        "alive_mean_line_minus_prior": (float(d_al_gap.line_minus_prior.mean())
                                        if len(d_al_gap) else None),
        "note": f"insufficient N (<{MIN_N_BH}) for seed_locked starter leg class; no test performed",
    }
results["market_line_adjustment"] = {
    "definition": "consensus main line minus strictly-prior 5-week average of the same stat; negative = market already lowered the line relative to recent production",
    "table_w17_18_2013_2025_seasons_2023_2025": line_gap_rows,
    "w10_16_alive_starter_baseline": baseline_gap,
    "test_starter_seed_locked_vs_alive_w17_18": lg_test,
    "note": "descriptive mechanism diagnostic; no ROI claim; tests whether the market line already drops for locked-seed starters",
}
log("market line adjustment diagnostic done")

# ------------------------------------------------------------------ 4. price-matched placebo
def diff_in_diff(df, treat_mask, value_col, strata):
    d = df.copy()
    d["_treat"] = treat_mask.astype(int)
    out_num, out_den = 0.0, 0.0
    for _, g in d.groupby(strata):
        t = g[g._treat == 1]
        c = g[g._treat == 0]
        if len(t) == 0 or len(c) == 0:
            continue
        out_num += len(t) * (t[value_col].mean() - c[value_col].mean())
        out_den += len(t)
    if out_den == 0:
        return None
    return float(out_num / out_den)


placebo_results = {}
for name, col, val, role, sd in REGISTERED:
    pool = side[side.season >= 2021].copy() if col in LATE_FLAG_COLS else side.copy()
    pool = pool[(pool.role == role) & (pool.side == sd) & pool.in_band].copy()
    if len(pool) < 10:
        placebo_results[name] = {"n_treated": 0, "n_pool": int(len(pool)), "note": "too few rows"}
        continue
    pool["price_bin"] = pd.cut(pool.price, bins=[0.35, 0.42, 0.49, 0.56, 0.63, 0.70],
                               include_lowest=True, labels=False)
    strata = ["market", "price_bin"]
    if col == "lockclass":
        treat = (pool.lockclass == val)
    elif col == "lockclass_geprior":
        treat = (pool.lockclass == val) & pool.line_minus_prior.notna() & (pool.line_minus_prior >= 0)
    elif col == "nothing_to_play_geprior":
        treat = pool.lockclass.isin(NTP_LC) & pool.line_minus_prior.notna() & (pool.line_minus_prior >= 0)
    elif col == "nothing_to_play_dropped":
        treat = pool.lockclass.isin(NTP_LC) & pool.line_minus_prior.notna() & (pool.line_minus_prior <= -1.0)
    else:
        treat = (pool[col].astype(int) == int(val))
    n_t = int(treat.sum())
    if n_t == 0:
        placebo_results[name] = {"n_treated": 0, "n_pool": int(len(pool))}
        continue
    val_col = "hit_minus_fair"
    pool[val_col] = pool.hit - pool.fair
    obs = diff_in_diff(pool, treat, val_col, strata)
    # strata codes for permutation
    str_code = pool.groupby(strata).ngroup().values
    y = pool[val_col].values
    t0 = treat.values.astype(int)
    rng = np.random.default_rng(SEED + 211)
    perm_diffs = []
    for b in range(B_PLACEBO):
        tsh = t0.copy()
        for sc in np.unique(str_code):
            m = str_code == sc
            tsh[m] = rng.permutation(tsh[m])
        # compute weighted diff
        num, den = 0.0, 0.0
        for sc in np.unique(str_code):
            m = str_code == sc
            tm = m & (tsh == 1)
            cm = m & (tsh == 0)
            nt = int(tm.sum())
            if nt == 0 or cm.sum() == 0:
                continue
            num += nt * (y[tm].mean() - y[cm].mean())
            den += nt
        perm_diffs.append(num / den if den > 0 else np.nan)
    perm_diffs = np.asarray(perm_diffs, float)
    perm_diffs = perm_diffs[np.isfinite(perm_diffs)]
    p_perm = float((1 + np.sum(np.abs(perm_diffs) >= abs(obs))) / (len(perm_diffs) + 1)) if obs is not None else None
    placebo_results[name] = {
        "n_treated": n_t, "n_pool": int(len(pool)),
        "obs_hit_minus_fair_diff_pp": None if obs is None else float(obs * 100.0),
        "perm_p_two_sided": p_perm,
        "n_perm": int(len(perm_diffs)),
        "strata": "market x price_bin(5) within role x side; lock/rest label permuted within strata",
    }
results["price_matched_placebo"] = placebo_results
log("placebo done")

# ------------------------------------------------------------------ 5. walk-forward models (GLM + LightGBM + NB count)
model_legs = legs[legs.slate_date_et <= HOLDOUT_MAX].copy()
model_legs["lockclass"] = lockclass_of(model_legs)
model_legs["side_target"] = model_legs.y_over.astype(int)  # P(over)

NUM_FEATS = [
    "line", "prior_snap_avg5", "prior_receptions_avg5", "prior_targets_avg5",
    "prior_receiving_yards_avg5", "prior_rushing_yards_avg5", "prior_carries_avg5",
    "prior_passing_yards_avg5", "prior_attempts_avg5", "prior_anytime_td_avg5",
    "spread_line", "total_line", "week", "rest_flag", "late_rest_news",
    "out_flag", "late_out_news", "out_or_rest_flag", "late_news_any",
    "line_minus_prior", "prev_minus_line", "prior_missing",
]
FIXED_MARKETS = ["player_receptions", "player_reception_yds", "player_rush_yds"]
FIXED_ROLES = ["starter", "backup", "other"]
FIXED_POS = ["QB", "RB", "WR", "TE", "FB", "OTHER"]
FIXED_LC = ["alive", "clinched_not_locked", "eliminated", "seed_locked"]


def prep_frame(df):
    d = df.copy()
    # market-specific line vs strictly-prior average
    lmp = np.full(len(d), np.nan)
    m = d.market == "player_receptions"
    lmp[m] = d.loc[m, "line"] - d.loc[m, "prior_receptions_avg5"]
    m = d.market == "player_reception_yds"
    lmp[m] = d.loc[m, "line"] - d.loc[m, "prior_receiving_yards_avg5"]
    m = d.market == "player_rush_yds"
    lmp[m] = d.loc[m, "line"] - d.loc[m, "prior_rushing_yards_avg5"]
    d["line_minus_prior"] = lmp
    psm = np.full(len(d), np.nan)
    m = d.market == "player_receptions"
    psm[m] = pd.to_numeric(d.loc[m, "last_receptions"], errors="coerce") - d.loc[m, "line"]
    m = d.market == "player_reception_yds"
    psm[m] = pd.to_numeric(d.loc[m, "last_receiving_yards"], errors="coerce") - d.loc[m, "line"]
    m = d.market == "player_rush_yds"
    psm[m] = pd.to_numeric(d.loc[m, "last_rushing_yards"], errors="coerce") - d.loc[m, "line"]
    d["prev_minus_line"] = psm
    d["prior_missing"] = d["prior_snap_avg5"].isna().astype(float)
    pos = d["position"].fillna("OTHER").astype(str).str.upper()
    pos = np.where(pos.isin(["QB", "RB", "WR", "TE", "FB"]), pos, "OTHER")
    d["_pos"] = pos
    d["_market"] = np.where(d.market.isin(FIXED_MARKETS), d.market, "OTHER")
    d["_role"] = np.where(d.role.isin(FIXED_ROLES), d.role, "other")
    d["_lc"] = np.where(d.lockclass.isin(FIXED_LC), d.lockclass, "alive")
    return d


def make_design(train, test, include_line=True):
    tr = prep_frame(train)
    te = prep_frame(test)
    num_cols = [c for c in NUM_FEATS if include_line or c not in ("line", "line_minus_prior")]
    med = {}
    for c in num_cols:
        med[c] = float(pd.to_numeric(tr[c], errors="coerce").median()) if pd.to_numeric(tr[c], errors="coerce").notna().any() else 0.0
    Xtr = pd.DataFrame(index=tr.index)
    Xte = pd.DataFrame(index=te.index)
    for c in num_cols:
        Xtr[c] = pd.to_numeric(tr[c], errors="coerce").fillna(med[c]).astype(float)
        Xte[c] = pd.to_numeric(te[c], errors="coerce").fillna(med[c]).astype(float)
    catdefs = [("_market", FIXED_MARKETS), ("_role", FIXED_ROLES), ("_pos", FIXED_POS), ("_lc", FIXED_LC)]
    for col, cats in catdefs:
        for cat in cats:
            Xtr[f"{col}={cat}"] = (tr[col] == cat).astype(float)
            Xte[f"{col}={cat}"] = (te[col] == cat).astype(float)
    Xtr = Xtr.values.astype(float)
    Xte = Xte.values.astype(float)
    mu = Xtr.mean(axis=0)
    sd = Xtr.std(axis=0)
    sd[sd == 0] = 1.0
    Xtr_s = (Xtr - mu) / sd
    Xte_s = (Xte - mu) / sd
    return Xtr, Xte, Xtr_s, Xte_s, med, num_cols


def platt_fit(p_oof, y):
    p = np.clip(np.asarray(p_oof, float), 1e-4, 1 - 1e-4)
    z = np.log(p / (1 - p)).reshape(-1, 1)
    lr = __import__("sklearn.linear_model", fromlist=["LogisticRegression"]).LogisticRegression(
        C=1e6, max_iter=1000)
    lr.fit(z, np.asarray(y, int))
    return lr


def platt_apply(lr, p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    z = np.log(p / (1 - p)).reshape(-1, 1)
    return lr.predict_proba(z)[:, 1]


def group_kfold_groups(groups, k=3):
    uniq = np.array(sorted(pd.Series(groups).astype(str).unique()))
    fold_of = {u: i % k for i, u in enumerate(uniq)}
    return np.array([fold_of[str(g)] for g in groups])


def run_glm(train, test):
    from sklearn.linear_model import LogisticRegression
    Xtr, Xte, Xtr_s, Xte_s, _, _ = make_design(train, test)
    y = train.side_target.values

    def fit_pred(tr_df_idx):
        pass

    # OOF for Platt
    folds = group_kfold_groups(train.game_id.values, 3)
    oof = np.zeros(len(train))
    for f in range(3):
        trm = folds != f
        vam = folds == f
        if trm.sum() == 0 or vam.sum() == 0:
            continue
        _, _, Xa, Xb, _, _ = make_design(train.iloc[trm], train.iloc[vam])
        lr = LogisticRegression(C=1.0, max_iter=3000, solver="lbfgs")
        lr.fit(Xa, y[trm])
        oof[vam] = lr.predict_proba(Xb)[:, 1]
    lr_all = LogisticRegression(C=1.0, max_iter=3000, solver="lbfgs")
    lr_all.fit(Xtr_s, y)
    p_test_raw = lr_all.predict_proba(Xte_s)[:, 1]
    try:
        cal = platt_fit(oof, y)
        p_test = platt_apply(cal, p_test_raw)
    except Exception:
        p_test = p_test_raw
    return np.clip(p_test, 1e-4, 1 - 1e-4), {"coef_shape": list(lr_all.coef_.shape)}


def run_lgbm(train, test):
    try:
        from lightgbm import LGBMClassifier
    except Exception:
        return None, {"error": "lightgbm unavailable"}
    Xtr, Xte, _, _, _, _ = make_design(train, test)
    y = train.side_target.values
    params = dict(n_estimators=250, learning_rate=0.05, num_leaves=15,
                  min_child_samples=30, subsample=0.8, colsample_bytree=0.8,
                  reg_lambda=1.0, random_state=SEED, verbose=-1, n_jobs=2)
    folds = group_kfold_groups(train.game_id.values, 3)
    oof = np.zeros(len(train))
    for f in range(3):
        trm = folds != f
        vam = folds == f
        if trm.sum() == 0 or vam.sum() == 0:
            continue
        _, _, Xa, Xb, _, _ = make_design(train.iloc[trm], train.iloc[vam])
        clf = LGBMClassifier(**params)
        clf.fit(Xa, y[trm])
        oof[vam] = clf.predict_proba(Xb)[:, 1]
    clf_all = LGBMClassifier(**params)
    clf_all.fit(Xtr, y)
    p_test_raw = clf_all.predict_proba(Xte)[:, 1]
    try:
        cal = platt_fit(oof, y)
        p_test = platt_apply(cal, p_test_raw)
    except Exception:
        p_test = p_test_raw
    return np.clip(p_test, 1e-4, 1 - 1e-4), {"n_estimators": 250}


def nb_p_over(mu, alpha, line):
    from scipy.stats import nbinom, poisson
    k = np.floor(np.asarray(line, float)).astype(int)
    k = np.maximum(k, 0)
    mu = np.clip(np.asarray(mu, float), 1e-6, 1e5)
    if alpha is None or alpha <= 1e-8:
        return 1.0 - poisson.cdf(k, mu)
    r = 1.0 / alpha
    q = 1.0 / (1.0 + alpha * mu)
    return 1.0 - nbinom.cdf(k, r, q)


def run_nb(train, test):
    from sklearn.linear_model import PoissonRegressor
    # count model: per market Poisson GLM on actual stat, NB2 predictive pmf
    p_over = np.full(len(test), np.nan)
    info = {}
    for mkt in ["player_receptions", "player_reception_yds", "player_rush_yds"]:
        tr = train[train.market == mkt]
        te = test[test.market == mkt]
        if len(tr) < 30 or len(te) == 0:
            if len(te):
                p_over[test.market.values == mkt] = te.over_fair.mean()
            continue
        y_count = np.clip(tr.actual.values.astype(float), 0, None)
        y_over = tr.side_target.values
        # OOF predictions
        folds = group_kfold_groups(tr.game_id.values, 3)
        oof_p = np.zeros(len(tr))
        for f in range(3):
            trm = folds != f
            vam = folds == f
            if trm.sum() == 0 or vam.sum() == 0:
                continue
            Xa, Xb, _, _, _, _ = make_design(tr.iloc[trm], tr.iloc[vam], include_line=False)
            reg = PoissonRegressor(alpha=1e-3, max_iter=500)
            reg.fit(Xa, y_count[trm])
            mu_a = np.clip(reg.predict(Xa), 1e-3, None)
            alpha_a = max(0.0, (np.mean((y_count[trm] - mu_a) ** 2) - np.mean(mu_a)) / np.mean(mu_a ** 2))
            mu_b = reg.predict(Xb)
            oof_p[vam] = nb_p_over(mu_b, alpha_a, tr.iloc[vam].line.values)
        Xfull, Xte, _, _, _, _ = make_design(tr, te, include_line=False)
        reg = PoissonRegressor(alpha=1e-3, max_iter=500)
        reg.fit(Xfull, y_count)
        mu_full = np.clip(reg.predict(Xfull), 1e-3, None)
        alpha = max(0.0, (np.mean((y_count - mu_full) ** 2) - np.mean(mu_full)) / np.mean(mu_full ** 2))
        mu_te = reg.predict(Xte)
        raw = nb_p_over(mu_te, alpha, te.line.values)
        try:
            cal = platt_fit(np.clip(oof_p, 1e-4, 1 - 1e-4), y_over)
            p_final = platt_apply(cal, np.clip(raw, 1e-4, 1 - 1e-4))
        except Exception:
            p_final = raw
        p_over[test.market.values == mkt] = np.clip(p_final, 1e-4, 1 - 1e-4)
        info[mkt] = {"n_train": int(len(tr)), "alpha_nb2": float(alpha)}
    p_over = np.where(np.isfinite(p_over), p_over, test.over_fair.values)
    return np.clip(p_over, 1e-4, 1 - 1e-4), info


# walk-forward by season: train < test season
model_test_frames = []
for test_season in [2024, 2025]:
    tr = model_legs[model_legs.season < test_season].copy()
    te = model_legs[model_legs.season == test_season].copy()
    if len(tr) < 200 or len(te) == 0:
        continue
    # strict chronology: all train games strictly before test games
    assert pd.to_datetime(tr.kickoff_utc, utc=True).max() < pd.to_datetime(te.kickoff_utc, utc=True).min()
    assert set(tr.game_id).isdisjoint(set(te.game_id))
    log(f"WF fold test={test_season}: train={len(tr)} test={len(te)}")
    p_glm, info_glm = run_glm(tr, te)
    p_lgbm, info_lgbm = run_lgbm(tr, te)
    p_nb, info_nb = run_nb(tr, te)
    te = te.copy()
    te["p_glm"] = p_glm
    te["p_lgbm"] = p_lgbm if p_lgbm is not None else np.nan
    te["p_nb"] = p_nb
    te["test_season"] = test_season
    model_test_frames.append(te)
    log(f"WF fold test={test_season} done")
model_oos = pd.concat(model_test_frames, ignore_index=True) if model_test_frames else pd.DataFrame()

# OOS metrics
def brier(p, y):
    return float(np.mean((np.asarray(p, float) - np.asarray(y, float)) ** 2))


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def ece(p, y, bins=10):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p, edges[1:-1], right=False), 0, bins - 1)
    tot = 0.0
    for b in range(bins):
        m = idx == b
        if m.sum() == 0:
            continue
        tot += m.mean() * abs(y[m].mean() - p[m].mean())
    return float(tot)


if len(model_oos):
    model_oos["lockclass"] = lockclass_of(model_oos)
    mo_w1718 = model_oos[model_oos.week.isin([17, 18])].copy()
    model_summary = {"test_seasons": sorted(int(s) for s in model_oos.season.unique()),
                     "n_oos_legs_all": int(len(model_oos)),
                     "n_oos_legs_w17_18": int(len(mo_w1718)),
                     "walk_forward": "strict season expanding window: 2023->2024 and 2023-24->2025; features strictly prior; no lookahead",
                     "calibration": "Platt scaling fit on group-CV OOF train predictions for each model; no raw uncalibrated probabilities"}
    # overall OOS metrics vs B1 fair / ask
    for model_col in ["p_glm", "p_lgbm", "p_nb"]:
        if model_oos[model_col].isna().all():
            continue
        mm = {"all_legs": {}, "w17_18": {}}
        for tag, d in [("all_legs", model_oos), ("w17_18", mo_w1718)]:
            ok = d[model_col].notna()
            d = d[ok]
            if len(d) == 0:
                continue
            y = d.y_over.values
            p = d[model_col].values
            mm[tag] = {
                "n": int(len(d)),
                "brier_model": brier(p, y),
                "brier_B1_fair": brier(d.over_fair.values, y),
                "brier_B1_ask": brier(d.over_ask.values, y),
                "logloss_model": logloss(p, y),
                "logloss_B1_fair": logloss(d.over_fair.values, y),
                "ece_model": ece(p, y),
                "brier_skill_vs_B1_fair": float(1 - brier(p, y) / brier(d.over_fair.values, y)),
                "brier_skill_vs_B1_ask": float(1 - brier(p, y) / brier(d.over_ask.values, y)),
                "auc": float(__import__("sklearn.metrics", fromlist=["roc_auc_score"]).roc_auc_score(y, p)) if len(np.unique(y)) > 1 else None,
                "B2_kalshi_mid": None,
            }
        model_summary[model_col] = mm

    # OOS strategy cells on W17/18 (registered model family, BH across 3 models x 3 strategies)
    model_looks = []
    strategies = [
        ("hyp_side_any_edge", "starter_under_backup_over_any_nothing_to_play", 0.0),
        ("hyp_side_edge5", "starter_under_backup_over_nothing_to_play_edge5c", 0.05),
        ("all_sides_edge5", "any_side_edge5c", 0.05),
    ]
    for model_col in ["p_glm", "p_lgbm", "p_nb"]:
        if mo_w1718[model_col].isna().all():
            continue
        for sname, sdesc, thresh in strategies:
            rows = []
            for r in mo_w1718.itertuples(index=False):
                p_over = getattr(r, model_col)
                if not np.isfinite(p_over):
                    continue
                bet_under = (r.role == "starter" and r.lockclass in ("seed_locked", "clinched_not_locked", "eliminated"))
                bet_over = (r.role == "backup" and r.lockclass in ("seed_locked", "clinched_not_locked", "eliminated"))
                if sname.startswith("hyp_side"):
                    if bet_under:
                        sd, p_side, pr, fa, hit = "under", 1 - p_over, r.under_ask, r.under_fair, 1 - r.y_over
                    elif bet_over:
                        sd, p_side, pr, fa, hit = "over", p_over, r.over_ask, r.over_fair, r.y_over
                    else:
                        continue
                else:
                    if p_over - r.over_ask >= thresh:
                        sd, p_side, pr, fa, hit = "over", p_over, r.over_ask, r.over_fair, r.y_over
                    elif (1 - p_over) - r.under_ask >= thresh:
                        sd, p_side, pr, fa, hit = "under", 1 - p_over, r.under_ask, r.under_fair, 1 - r.y_over
                    else:
                        continue
                if not (PRICE_LO <= pr <= PRICE_HI):
                    continue
                if p_side - pr < thresh:
                    continue
                rows.append({"hit": float(hit), "price": float(pr), "fair": float(fa),
                             "game_id": r.game_id, "date": r.slate_date_et, "side": sd})
            rr = {"look": f"{model_col}|{sname}", "model": model_col, "strategy": sdesc,
                  "edge_threshold": thresh, "n": int(len(rows))}
            if rows:
                rd = pd.DataFrame(rows)
                br = bootstrap_roi_cluster(rd.hit.values, rd.price.values, rd.game_id.values, B=B_BOOT, seed=SEED + 307)
                rr.update({
                    "hit_rate": float(rd.hit.mean()),
                    "hit_rate_wilson95": wilson_ci(int(rd.hit.sum()), len(rd)),
                    "mean_price": float(rd.price.mean()),
                    "mean_fair": float(rd.fair.mean()),
                    "hit_minus_fair_pp": float(100 * (rd.hit.mean() - rd.fair.mean())),
                    "roi_pre_fee": br["roi_pre"],
                    "roi_post_fee_kalshi_sched": br["roi_post"],
                    "roi_post_fee_ci95_game": br["ci_game"],
                    "p_roi_post_le0_game": br["p_le0"],
                    "n_games": int(rd.game_id.nunique()),
                    "insufficient_n": bool(len(rd) < MIN_N_BH),
                })
            else:
                rr["insufficient_n"] = True
            model_looks.append(rr)
    pm = []
    for r in model_looks:
        pm.append(1.0 if r.get("insufficient_n", True) or r.get("p_roi_post_le0_game") is None else float(r["p_roi_post_le0_game"]))
    qm = bh_adjust(pm)
    for r, p, q in zip(model_looks, pm, qm):
        r["p_for_bh"] = p
        r["bh_q_roi"] = float(q)
        r["bh_significant"] = bool(q <= 0.05 and not r.get("insufficient_n", True))
    model_summary["oos_strategy_looks"] = model_looks
    model_summary["bh_any_significant"] = bool(any(r["bh_significant"] for r in model_looks))
    model_summary["nb_count_info"] = "Poisson GLM on actual stat per market, NB2 predictive pmf (alpha method-of-moments), Platt-calibrated P(over)"
    results["model_walkforward"] = model_summary
    log("model evaluation done")

    # save canonical OOS side rows for frozen_evaluator / blind gate (W17/18 only)
    keep_cols = ["season", "week", "game_id", "slate_date_et", "market", "player", "team", "position",
                 "role", "lockclass", "line", "actual", "y_over", "over_ask", "under_ask",
                 "over_fair", "under_fair", "p_glm", "p_lgbm", "p_nb", "kickoff_utc"]
    mo_w1718[keep_cols].to_parquet(OUT / "oos_w17_18_legs.parquet", index=False)

    # canonical OOS hypothesis-side slice (starter-under / backup-over on non-alive lockclasses, ask 35-70c)
    canon_rows = []
    for r in mo_w1718.itertuples(index=False):
        if r.lockclass not in ("seed_locked", "clinched_not_locked", "eliminated"):
            continue
        if r.role == "starter":
            sd = "under"
            hit = 1.0 - float(r.y_over)
            price = float(r.under_ask); fair = float(r.under_fair)
            pg = 1.0 - float(r.p_glm) if np.isfinite(r.p_glm) else np.nan
            pl = 1.0 - float(r.p_lgbm) if np.isfinite(r.p_lgbm) else np.nan
            pn = 1.0 - float(r.p_nb) if np.isfinite(r.p_nb) else np.nan
        elif r.role == "backup":
            sd = "over"
            hit = float(r.y_over)
            price = float(r.over_ask); fair = float(r.over_fair)
            pg = float(r.p_glm) if np.isfinite(r.p_glm) else np.nan
            pl = float(r.p_lgbm) if np.isfinite(r.p_lgbm) else np.nan
            pn = float(r.p_nb) if np.isfinite(r.p_nb) else np.nan
        else:
            continue
        if not (PRICE_LO <= price <= PRICE_HI):
            continue
        canon_rows.append({
            "outcome": hit, "date": str(r.slate_date_et), "p_market": price, "p_close": fair,
            "gid": r.game_id, "side": sd, "market": r.market, "player": r.player,
            "team": r.team, "role": r.role, "lockclass": r.lockclass,
            "season": int(r.season), "week": int(r.week),
            "p_glm_side": pg, "p_lgbm_side": pl, "p_nb_side": pn,
            "fee_type": "taker",
        })
    canon = pd.DataFrame(canon_rows)
    canon.to_parquet(OUT / "canonical_oos_side_rows.parquet", index=False)
    model_summary["canonical_oos_slice"] = {
        "definition": "W17-18 OOS (2024, 2025) hypothesis sides: starter-under / backup-over on seed_locked|clinched_not_locked|eliminated, real-vig consensus ask in 35-70c",
        "n": int(len(canon)), "n_games": int(canon.gid.nunique()) if len(canon) else 0,
        "n_dates": int(canon.date.nunique()) if len(canon) else 0,
        "date_min": str(canon.date.min()) if len(canon) else None,
        "date_max": str(canon.date.max()) if len(canon) else None,
        "hit_rate": float(canon.outcome.mean()) if len(canon) else None,
        "mean_price": float(canon.p_market.mean()) if len(canon) else None,
    }

    # calibration summary + reliability bins on OOS predictions
    cal_rows = []
    bins_rows = []
    for scope, dd in [("all_legs", model_oos), ("w17_18", mo_w1718)]:
        for mname, pcol in [("glm", "p_glm"), ("lgbm", "p_lgbm"), ("nb", "p_nb"),
                            ("market_fair", "over_fair"), ("market_ask", "over_ask")]:
            if pcol not in dd.columns:
                continue
            ok = dd[pcol].notna()
            dsub = dd.loc[ok]
            if len(dsub) == 0:
                continue
            yv = dsub.y_over.values.astype(float)
            pv = np.clip(dsub[pcol].values.astype(float), 1e-4, 1 - 1e-4)
            b = brier(pv, yv)
            ll = logloss(pv, yv)
            e = ece(pv, yv)
            z = np.log(pv / (1 - pv))
            vz = float(np.var(z))
            slope = float(np.cov(yv, z, bias=True)[0, 1] / vz) if vz > 0 else None
            intercept = float(float(np.mean(yv)) - slope * float(np.mean(z))) if slope is not None else None
            cal_rows.append({
                "scope": scope, "model": mname, "n": int(len(dsub)),
                "mean_pred": float(np.mean(pv)), "hit_rate": float(np.mean(yv)),
                "brier": b, "log_loss": ll, "ece_10bin": e,
                "cal_slope_logit": slope, "cal_intercept_logit": intercept,
            })
            edges = np.linspace(0, 1, 11)
            idx = np.clip(np.digitize(pv, edges[1:-1], right=False), 0, 9)
            for bi in range(10):
                m = idx == bi
                if not m.any():
                    continue
                bins_rows.append({
                    "scope": scope, "model": mname, "bin_lo": float(edges[bi]), "bin_hi": float(edges[bi + 1]),
                    "n": int(m.sum()), "mean_pred": float(pv[m].mean()), "hit_rate": float(yv[m].mean()),
                })
    pd.DataFrame(cal_rows).to_csv(OUT / "calibration_summary.csv", index=False)
    pd.DataFrame(bins_rows).to_csv(OUT / "calibration_bins.csv", index=False)
    results["calibration"] = {"summary": cal_rows, "bins_n": len(bins_rows)}
else:
    results["model_walkforward"] = {"error": "no OOS frames"}

# ------------------------------------------------------------------ 6. live 2026 context
l26 = lock[lock.season == 2026].copy()
l26["lockclass"] = lockclass_of(l26)
live = {"note": "2026 schedule on disk: W17 slate 2026-12-31..2027-01-04, W18 slate 2027-01-10 (not Dec 27-28/Jan 2-3 as in prompt assumption); W18 lock states are provisional because W17 games are unplayed as of 2026-12-28",
        "schedule_2026_weeks": live_ctx.get("schedule_2026_weeks"),
        "n_week_games_2026": live_ctx.get("n_week_games"),
        "lock_2026_w17": l26[l26.week == 17][["team", "pre_w", "pre_l", "p_playoff", "clinched_berth",
                                             "eliminated", "seed_min", "seed_max", "seed_locked",
                                             "top_seed_locked", "nothing_to_play", "lockclass"]].to_dict("records"),
        "lock_2026_w18_provisional": l26[l26.week == 18][["team", "pre_w", "pre_l", "p_playoff", "clinched_berth",
                                                         "eliminated", "seed_min", "seed_max", "seed_locked",
                                                         "top_seed_locked", "nothing_to_play", "lockclass"]].to_dict("records"),
        "counts_2026": {
            f"W{int(w)}|{lc}": int(n)
            for (w, lc), n in l26.groupby(["week", "lockclass"]).size().items()
        },
        "kalshi_nfl_prop_coverage": {
            "quote_time_log_prop_rows": int(cov["f3_global"]["nfl_prop_rows_in_quote_time_log"]),
            "ladder_snapshot_opened": False,
            "w17_18_asks_available": False,
            "settled_kxnfl_outcomes": int(cov["results_kxnfl_settled"]),
            "results_dec2026_finalized": cov.get("results_dec2026_finalized"),
            "note": "snapshots.db not opened per hard no-SQLite rule; quote_time_log has 0 Kalshi NFL prop rows (only KXNFLSPREAD/TOTAL/GAME); results.jsonl has 0 settled KXNFL rows; no 2025 W17-18 or 2026 W17-18 Kalshi NFL prop asks exist on disk",
        },
        "injury_rest_flags_2026_w16plus": live_ctx.get("injury_rest_flags_2026_w16plus"),
        }
results["live_2026"] = live

# ------------------------------------------------------------------ 7. verdict / precheck
# Determine edge: any registered look significant with n>=50 and CI lower>0 and placebo p<=0.05, or model BH sig + brier skill>0
def look_qualifies(r):
    ci = r.get("roi_post_fee_ci95_game") or [None, None]
    return (r.get("n", 0) >= 50 and not r.get("insufficient_n", True)
            and ci[0] is not None and ci[0] > 0 and r.get("bh_significant", False))


reg_qual = [r for r in look_results if look_qualifies(r)]
mod_qual = []
if "model_walkforward" in results:
    for r in results["model_walkforward"].get("oos_strategy_looks", []):
        ci = r.get("roi_post_fee_ci95_game") or [None, None]
        if (r.get("n", 0) >= 50 and not r.get("insufficient_n", True)
                and ci[0] is not None and ci[0] > 0 and r.get("bh_significant", False)):
            mod_qual.append(r)
inv_qual = [r for r in inverse_results if look_qualifies(r)]
edge = bool(len(reg_qual) > 0 or len(mod_qual) > 0 or len(inv_qual) > 0)
verdict_text = "EDGE" if edge else "NO EDGE"

# missing-leg-class diagnosis from results
seed_n = int(((side.lockclass == "seed_locked") & side.in_band & side.role.isin(["starter", "backup"])).sum())
results["verdict"] = {
    "verdict": verdict_text,
    "edge": edge,
    "deployable_fix": False,
    "confidence": "high" if not edge else "low",
    "headline": ("Mechanism is real and large (locked-seed starters lose snap share / played rate in W17/18) "
                 "but the tradable prop-leg mispricing is NOT certified: the core seed_locked leg class has only "
                 f"{seed_n} side-rows in 2023-2025 real-vig consensus (market withdraws/only lists backups), and the broader "
                 "clinched_not_locked / eliminated / alive cells fail BH/placebo; near-miss inverse-conditional ROI is "
                 "100% by construction (post-game selected, not tradable) and pregame-observable inverse rules fail fees; "
                 "official injury-report Out and rest-or-out extension cells, deep-depth other-over, line-vs-prior5 conditional "
                 "starter-under, auxiliary real-vig alt-line near-miss/inverse cells, and extra inverse cells are also non-significant."),
    "mechanism_finding": {
        "seed_locked_starter_snap_share_mean": float(d_sl.offense_pct_obs.mean()) if len(d_sl) else None,
        "seed_locked_starter_played_rate": float(d_sl.played.mean()) if len(d_sl) else None,
        "alive_w17_18_starter_snap_share_mean": float(
            pan[(pan.role == "starter") & (pan.lockclass == "alive")].offense_pct_obs.mean()),
        "w10_16_alive_starter_snap_share_mean": baseline["mean_offense_pct_alive"],
        "seed_locked_n_starter_rows": int(len(d_sl)),
        "volume_absorber": "deep-depth 'other' role snap share rises 0.091->0.245 on seed_locked teams while 'backup' role rises only 0.389->0.421, explaining weak backup-over",
    },
    "which_leg_class_misses": {
        "core": "seed_locked starter-under / backup-over in W17-18, especially late rest news",
        "why": ("No historical real-vig consensus prop coverage: only 4 prop legs total on seed_locked teams in 2023-2025 "
                "(2 starter, 1 backup, 1 other; 4 side-rows in band) because books only list backups/other or pull starter lines; "
                "Kalshi NFL prop asks are absent (0 rows in quote_time_log; snapshots.db not opened per no-SQLite rule; 0 settled KXNFL outcomes). "
                "Testable broader cells: clinched_not_locked starter-under / backup-over are not BH/placebo significant; eliminated backup-over is negative; "
                "injury-report rest flag is a practice-rest flag, not game-day inactive, so late-rest starter snap share stays ~0.64."),
    },
    "next_branch": ("Capture a live W17/W18 Kalshi NFL prop ladder (KXNFLRECYDS/KXNFLREC/KXNFLRSHYDS) + official game-day inactive/Out rest news "
                    "for 2026 W17 (slate Dec 31-Jan 4) and W18 (Jan 10), pre-register seed_locked starter-under / backup-over and deep-depth alt-line YES "
                    "alternatively test team-level locked-seed lines (spread/total) where real asks exist, since player-prop markets already de-list resting starters."),
    "precheck": {
        "status": "NOT_DEPLOYED_NO_EDGE",
        "required_flags_if_future_edge": ["lock_state.seed_locked==True or nothing_to_play==True",
                                          "late_rest_news==1 (must be game-day inactive/Out, not practice 'rest')"],
        "note": "Bet Placer pre-check not written because no certifiable leg-class edge; would gate week-18 NFL player-prop legs only if live ask capture + settled replay proves it.",
        "official_out_signal": "added official injury-report report_status='Out' and late Out news flags; these are pregame-observable and tested in mechanism + prop-leg + inverse cells",
    },
}

# ------------------------------------------------------------------ 8. multiple-testing ledger
ledger_rows = []


def add_ledger(family, variant_id, scope, n, **kw):
    row = {"family": family, "variant_id": variant_id, "scope": scope, "n": int(n) if n is not None else None}
    row.update(kw)
    ledger_rows.append(row)


for r in look_results:
    pl = results.get("price_matched_placebo", {}).get(r["look"], {})
    add_ledger("registered_prop_look", r["look"], "hist_2023_2025_W17_18", r.get("n", 0),
               test_type="ROI_post_fee<=0_one_sided_game_cluster_boot",
               hit_rate=r.get("hit_rate"), mean_price=r.get("mean_price"), mean_fair=r.get("mean_fair_B1"),
               hit_minus_fair_pp=r.get("hit_minus_fair_pp"),
               roi_pre_fee=r.get("roi_pre_fee"), roi_post_fee=r.get("roi_post_fee_kalshi_sched"),
               ci_low=(r.get("roi_post_fee_ci95_game") or [None, None])[0],
               ci_high=(r.get("roi_post_fee_ci95_game") or [None, None])[1],
               p_value=r.get("p_for_bh"), bh_q=r.get("bh_q_roi"),
               placebo_diff_pp=pl.get("obs_hit_minus_fair_diff_pp"), placebo_p=pl.get("perm_p_two_sided"),
               insufficient_n=r.get("insufficient_n"), note="B1 real-vig consensus fair; ask fee sensitivity only")
for r in inverse_results:
    add_ledger("near_miss_inverse_pregame_rule", r["name"], "hist_2023_2025", r.get("n", 0),
               test_type="ROI_post_fee<=0_one_sided_game_cluster_boot",
               hit_rate=r.get("hit_rate"), mean_price=r.get("mean_price"), mean_fair=r.get("mean_fair_B1"),
               hit_minus_fair_pp=r.get("hit_minus_fair_pp"),
               roi_pre_fee=r.get("roi_pre_fee"), roi_post_fee=r.get("roi_post_fee_kalshi_sched"),
               ci_low=(r.get("roi_post_fee_ci95_game") or [None, None])[0],
               ci_high=(r.get("roi_post_fee_ci95_game") or [None, None])[1],
               p_value=r.get("p_for_bh"), bh_q=r.get("bh_q_roi"),
               insufficient_n=r.get("insufficient_n"),
               note="pregame rule: prior played-game stat = line +/-0.5; inverse side; real asks; price band 0.10-0.90")
for r in results.get("price_matched_placebo", {}).items() if isinstance(results.get("price_matched_placebo"), dict) else []:
    nm, br = r
    if br.get("perm_p_two_sided") is None:
        continue
    add_ledger("price_matched_placebo", nm, "hist_2023_2025_W17_18", br.get("n_treated", 0),
               test_type="permutation_two_sided_hit_minus_fair",
               hit_minus_fair_pp=br.get("obs_hit_minus_fair_diff_pp"),
               p_value=br.get("perm_p_two_sided"),
               note="label permuted within market x price_bin strata")
if "model_walkforward" in results:
    mw = results["model_walkforward"]
    for r in mw.get("oos_strategy_looks", []):
        add_ledger("walk_forward_model_strategy", r.get("look"), "oos_W17_18", r.get("n", 0),
                   test_type="ROI_post_fee<=0_one_sided_game_cluster_boot",
                   hit_rate=r.get("hit_rate"), mean_price=r.get("mean_price"), mean_fair=r.get("mean_fair"),
                   hit_minus_fair_pp=r.get("hit_minus_fair_pp"),
                   roi_pre_fee=r.get("roi_pre_fee"), roi_post_fee=r.get("roi_post_fee_kalshi_sched"),
                   ci_low=(r.get("roi_post_fee_ci95_game") or [None, None])[0],
                   ci_high=(r.get("roi_post_fee_ci95_game") or [None, None])[1],
                   p_value=r.get("p_for_bh"), bh_q=r.get("bh_q_roi"),
                   insufficient_n=r.get("insufficient_n"),
                   note="Platt-calibrated walk-forward model strategy cell")
    for model_col in ["p_glm", "p_lgbm", "p_nb"]:
        if model_col not in mw:
            continue
        for tag in ["all_legs", "w17_18"]:
            blk = mw[model_col].get(tag, {})
            if not blk:
                continue
            add_ledger("walk_forward_model_calibration", f"{model_col}|{tag}", tag, blk.get("n", 0),
                       test_type="brier_calibration_metrics",
                       brier_model=blk.get("brier_model"), brier_market_fair=blk.get("brier_B1_fair"),
                       brier_market_ask=blk.get("brier_B1_ask"),
                       brier_skill_vs_fair=blk.get("brier_skill_vs_B1_fair"),
                       brier_skill_vs_ask=blk.get("brier_skill_vs_B1_ask"),
                       ece=blk.get("ece_model"), log_loss=blk.get("logloss_model"),
                       p_value=None, note="calibration/Brier metrics; no ROI edge test")
for key, blk in results.get("near_miss", {}).get("diagnostic_blocks", {}).items():
    if not blk or blk.get("n", 0) == 0:
        continue
    add_ledger("near_miss_diagnostic", key, "diagnostic", blk.get("n", 0),
               test_type="descriptive_post_game_selected",
               hit_rate=blk.get("near_miss_share"),
               roi_pre_fee=blk.get("inverse_conditional_roi_pre_fee"),
               roi_post_fee=blk.get("inverse_conditional_roi_post_fee"),
               p_value=None,
               note=f"near_miss_share={blk.get('near_miss_share')} inverse_cond_n={blk.get('inverse_conditional_n')} post-game selected; NOT tradable")
for r in results.get("market_line_adjustment", {}).get("table_w17_18_2013_2025_seasons_2023_2025", []):
    add_ledger("market_line_adjustment_diagnostic", f"{r['lockclass']}|{r['role']}", "diagnostic",
               r.get("n", 0), test_type="descriptive_line_vs_prior5",
               hit_minus_fair_pp=None, p_value=None,
               note=f"mean_line_minus_prior={r.get('mean_line_minus_prior')} share_line_ge_prior={r.get('share_line_ge_prior')}")
for r in alt_ext_looks:
    add_ledger("alt_line_extension", r["look"], "hist_2023_2025_W17_18", r.get("n", 0),
               test_type="ROI_post_fee<=0_one_sided_game_cluster_boot",
               hit_rate=r.get("hit_rate"), mean_price=r.get("mean_price"), mean_fair=r.get("mean_fair_B1"),
               hit_minus_fair_pp=r.get("hit_minus_fair_pp"),
               roi_pre_fee=r.get("roi_pre_fee"), roi_post_fee=r.get("roi_post_fee_kalshi_sched"),
               ci_low=(r.get("roi_post_fee_ci95_game") or [None, None])[0],
               ci_high=(r.get("roi_post_fee_ci95_game") or [None, None])[1],
               p_value=(None if r.get("insufficient_n", True) else r.get("p_roi_post_le0_game")),
               insufficient_n=r.get("insufficient_n"),
               note="auxiliary real-vig alt-line panel (main+high+low); fee sensitivity on consensus ask")
led = pd.DataFrame(ledger_rows)
formal_fams = ["registered_prop_look", "near_miss_inverse_pregame_rule",
               "walk_forward_model_strategy", "price_matched_placebo", "alt_line_extension"]
formal_mask = led["family"].isin(formal_fams) & led["p_value"].notna()
led["bh_q_global"] = np.nan
led["holm_p_global"] = np.nan
led["significant_global_bh"] = False
if formal_mask.sum() > 0:
    pv = pd.to_numeric(led.loc[formal_mask, "p_value"], errors="coerce").values.astype(float)
    pv_fin = np.where(np.isfinite(pv), pv, 1.0)
    qg = bh_adjust(pv_fin)
    hg = holm_adjust(pv_fin)
    led.loc[formal_mask, "bh_q_global"] = qg
    led.loc[formal_mask, "holm_p_global"] = hg
    led.loc[formal_mask, "significant_global_bh"] = (qg <= 0.05)
led.to_csv(OUT / "multiple_testing_ledger.csv", index=False)
results["multiple_testing"] = {
    "ledger_rows_total": int(len(led)),
    "formal_family_size": int(formal_mask.sum()),
    "diagnostic_rows": int((led["family"] == "near_miss_diagnostic").sum()),
    "calibration_rows": int((led["family"] == "walk_forward_model_calibration").sum()),
    "by_family": {str(k): int(v) for k, v in led["family"].value_counts().items()},
    "bh_q_le_0_05": int(led.loc[formal_mask, "significant_global_bh"].sum()) if formal_mask.sum() else 0,
    "min_bh_q": float(np.nanmin(led.loc[formal_mask, "bh_q_global"])) if formal_mask.sum() else None,
    "min_holm_p": float(np.nanmin(led.loc[formal_mask, "holm_p_global"])) if formal_mask.sum() else None,
    "note": "every tested variant counted; near-miss diagnostic / calibration rows listed with p_value blank and excluded from formal BH family",
}
log(f"ledger written rows={len(led)} formal={int(formal_mask.sum())}")

results["guardrails"] = {
    "synthetic_ask_claims": "none: used real-vig consensus_main book asks; translated_main_fair rows excluded; Kalshi taker fee applied only as a conservative fee sensitivity on consensus asks (not a Kalshi-ask claim)",
    "et_slate_dates": "all joins on ET slate_date_et / game_id; raw UTC not sliced; holdout max 2026-12-26",
    "maker_claims": "none (taker/consensus only; maker_fill_simulator not required)",
    "sqlite": "not opened by this script; derived parquet inputs only",
    "f3_coverage": (f"quote_time_log global gate={cov['f3_global']['f3_global_gate_15dates_23klegs']} "
                    f"({cov['f3_global']['n_et_dates']} ET dates, {cov['f3_global']['matched_pregame_legs_rows']} matched pregame legs); "
                    f"NFL prop rows in quote_time_log={cov['f3_global']['nfl_prop_rows_in_quote_time_log']}; "
                    f"results.jsonl Dec-2026 finalized={cov.get('results_dec2026_finalized')} over {len(cov.get('results_dec2026_settled_dates') or [])} dates; "
                    f"settled KXNFL={cov['results_kxnfl_settled']} (NFL prop F3 inconclusive, historical real-vig consensus used)"),
    "near_miss_inverse": "near-miss inverse-conditional ROI is 100% by construction and post-game selected (diagnostic only); pregame inverse rule tested separately in formal ledger",
}

# ------------------------------------------------------------------ write
out_json = OUT / "results.json"
with open(out_json, "w") as fh:
    json.dump(clean(results), fh, indent=2, allow_nan=False)
log(f"wrote {out_json} ({out_json.stat().st_size} bytes)")
print(json.dumps(clean({
    "verdict": results["verdict"]["verdict"],
    "edge": results["verdict"]["edge"],
    "n_registered_looks": len(look_results),
    "looks": [{k: r.get(k) for k in ("look", "n", "hit_rate", "mean_price", "mean_fair", "hit_minus_fair_pp",
                                     "roi_post_fee_kalshi_sched", "roi_post_fee_ci95_game", "p_for_bh", "bh_q_roi")}
              for r in look_results],
    "model_bh_sig": results.get("model_walkforward", {}).get("bh_any_significant"),
    "near_miss_inverse_bh_sig": results.get("near_miss_inverse_rules", {}).get("bh_any_significant"),
    "multiple_testing": results.get("multiple_testing"),
}), indent=2))
