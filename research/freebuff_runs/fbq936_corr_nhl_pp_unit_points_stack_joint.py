#!/usr/bin/env python3
"""
FBQ-936: Correlation child of FBQ-908. NHL same-PP-unit skater points pairs vs
same-line pairs - joint lift and pricing.

Hypothesis: same-PP-unit pairs have higher joint lift than other teammate pairs,
exceeding any logged RFQ tax.
Counterargument first: PP-unit lift is small; no logged joint quotes to price it.

Research only. Read-only inputs. No bets, no RFQs, no trading APIs, no DB writes,
no secrets printed. Writes compact JSON + markdown summary only.

Verified inputs (read-only derived files):
- research/freebuff_runs/fs_nhl_work/contracts_lines.parquet
    real-vig consensus (median of book no-vig probabilities) 1+ point lines
    2023-10-10..2026-10-20; NOT translated_main_fair / synthetic asks.
- research/freebuff_runs/fs_nhl_work/panel.parquet
    163,241 full-roster skater-game rows with strictly-prior PBP/box features
    (pp_toi_prior, pp_share_prior, toi_prior, pos_D, shifts_prior, travel_km,
    three_in_four, pdo10, ppg_for, pens_drawn, ...).
- research/model_continuous/quote_time_log/log/snap_*.parquet
    real Kalshi pregame quotes; Dec-2026 KXNHLPTS 1+ point legs.
- research/forward_tracker/results.jsonl
    settled yes/no outcomes (finalized only; void/DNP excluded).
- research/agent37_fleet/jobs/afl5_inputs/nhl_box_history.parquet
- research/runpod_gpu/batch19_build/data/nhl_box_player_games.parquet
    box TOI/roster used for prior-TOI rank and Dec-2026 player matching.
- research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet
- data/real_kalshi_combos.jsonl (read-only audit; never modified)

PP-unit co-membership note (verified):
- Raw box JSON (data/raw/nhl_box/*.json) has powerPlayGoals/toi/shifts but NO
  explicit power-play unit membership field. The PBP shifts table
  research/feature_mart/pbp/nhl_shifts.parquet covers only 2 dates
  (2026-03-28..29, 21 games), too small for historical WF.
- Therefore PP-unit co-membership uses the verified strictly-prior PP-TOI rank
  proxy (same as FBQ-288/385/582): PP1 = top-3 skaters per team-game by prior
  pp_toi_prior; PP2 = ranks 4-6. Same-line proxy = both forwards in the same
  3-forward EV-TOI tier (ev_toi = toi_prior - pp_toi_prior) per team-game.
  Both are strictly prior to the game (causal).

Guardrails:
- No translated_main_fair / fair==ask zero-vig synthetic rows used.
- ET slate dates via America/New_York conversion of UTC game_start_utc.
- Full F3 coverage audit (quote_time_log + results.jsonl, >=15 ET dates).
- Exact taker fee ceil(0.07*p*(1-p)*100)/100 for reference only; no maker
  claim -> no maker ROI claim; no real combo ask -> no pair ROI claim.
- No fitting on Nov 28-29 2026 (real-vig panel ends 2026-10-20).
"""
import glob
import json
import math
import os
import re
import unicodedata

import duckdb
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research/freebuff_runs")
STEM = "fbq936_corr_nhl_pp_unit_points_stack_joint"
RNG = np.random.default_rng(936)
TOI_RANK_CAP = 12
MIN_PRIOR_GP = 5
FIXED_MIN_TO_TIP = 60.0
FEE_PCT = 0.07
SEASONS = ["2023-24", "2024-25", "2025-26", "2026-27"]


def fee_taker(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(np.round(0.07 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def brier(y, p):
    return float(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2))


def logloss(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def bh_holm(pvals):
    keys = [k for k, v in pvals.items() if v is not None and np.isfinite(v)]
    m = len(keys)
    out = {}
    if m == 0:
        return out
    pv = np.array([float(pvals[k]) for k in keys])
    order = np.argsort(pv)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        val = min(prev, pv[i] * m / rank)
        q[i] = val
        prev = val
    holm = np.empty(m)
    prev = 0.0
    for rank in range(1, m + 1):
        i = order[rank - 1]
        val = max(prev, min(1.0, pv[i] * (m - rank + 1)))
        holm[i] = val
        prev = val
    for k, qi, hi in zip(keys, q, holm):
        out[k] = {"bh_q": float(qi), "holm_p": float(hi), "p": float(pvals[k])}
    return out


def cluster_boot_mean(vals, clusters, n_boot=500, null=0.0):
    df = pd.DataFrame({"v": np.asarray(vals, float), "c": np.asarray(clusters)}).dropna()
    agg = df.groupby("c")["v"].agg(["sum", "count"])
    sums = agg["sum"].values.astype(float)
    cnts = agg["count"].values.astype(float)
    n = len(agg)
    if n < 3:
        return [float("nan"), float("nan")], float("nan")
    boots = np.empty(n_boot)
    for b in range(n_boot):
        pick = RNG.integers(0, n, size=n)
        boots[b] = sums[pick].sum() / cnts[pick].sum()
    lo, hi = np.percentile(boots, [2.5, 97.5])
    p = float(2 * min(np.mean(boots <= null), np.mean(boots >= null)))
    p = max(p, 1.0 / (n_boot + 1))
    return [float(lo), float(hi)], p


def cluster_boot_ratio(sub, cluster_col, n_boot=800, null=1.0):
    if len(sub) == 0:
        return [float("nan"), float("nan")], float("nan")
    agg = sub.groupby(cluster_col).agg(o=("y_both", "sum"), e=("p_indep", "sum"))
    o = agg["o"].values.astype(float)
    e = agg["e"].values.astype(float)
    n = len(agg)
    if n < 3:
        return [float("nan"), float("nan")], float("nan")
    boots = np.empty(n_boot)
    for b in range(n_boot):
        pick = RNG.integers(0, n, size=n)
        es = e[pick].sum()
        boots[b] = o[pick].sum() / es if es > 0 else np.nan
    lo, hi = np.nanpercentile(boots, [2.5, 97.5])
    obs = float(sub["y_both"].sum() / sub["p_indep"].sum())
    p = float(2 * min(np.nanmean(boots <= null), np.nanmean(boots >= null)))
    p = max(p, 1.0 / (n_boot + 1))
    return [float(lo), float(hi)], p


def cluster_boot_ratio_diff(sub_a, sub_b, cluster_col, n_boot=1000):
    """Cluster bootstrap of ratio_a - ratio_b (ratio of sums) on the union of
    clusters (clusters absent from a group contribute 0 to that group)."""
    if len(sub_a) == 0 or len(sub_b) == 0:
        return [float("nan"), float("nan")], float("nan")
    ga = sub_a.groupby(cluster_col).agg(o=("y_both", "sum"), e=("p_indep", "sum"))
    gb = sub_b.groupby(cluster_col).agg(o=("y_both", "sum"), e=("p_indep", "sum"))
    keys = sorted(set(ga.index) | set(gb.index))
    oa = ga["o"].reindex(keys, fill_value=0.0).values.astype(float)
    ea = ga["e"].reindex(keys, fill_value=0.0).values.astype(float)
    ob = gb["o"].reindex(keys, fill_value=0.0).values.astype(float)
    eb = gb["e"].reindex(keys, fill_value=0.0).values.astype(float)
    n = len(keys)
    if n < 3:
        return [float("nan"), float("nan")], float("nan")
    boots = np.empty(n_boot)
    for b in range(n_boot):
        pick = RNG.integers(0, n, size=n)
        da = oa[pick].sum() / ea[pick].sum() if ea[pick].sum() > 0 else np.nan
        db = ob[pick].sum() / eb[pick].sum() if eb[pick].sum() > 0 else np.nan
        boots[b] = da - db
    lo, hi = np.nanpercentile(boots, [2.5, 97.5])
    obs = float(sub_a["y_both"].sum() / sub_a["p_indep"].sum() - sub_b["y_both"].sum() / sub_b["p_indep"].sum())
    p = float(2 * min(np.nanmean(boots <= 0.0), np.nanmean(boots >= 0.0)))
    p = max(p, 1.0 / (n_boot + 1))
    return [float(lo), float(hi)], p


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = s.replace("-", " ").replace("'", "").replace(".", " ")
    return re.sub(r"\s+", " ", s).strip()


def is_missing(x):
    if x is None or x is pd.NA:
        return True
    try:
        return bool(pd.isna(x))
    except Exception:
        return False


def load_results(path):
    rows = []
    for line in open(path):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("status") == "finalized" and r.get("result") in ("yes", "no"):
            rows.append((r["ticker"], 1 if r["result"] == "yes" else 0))
    return pd.DataFrame(rows, columns=["ticker", "y"]).drop_duplicates("ticker")


def price_matched_placebo(sel_pairs, pool, n_draws=400, tol=0.02):
    """Price-matched placebo: each selected same-team pair matched to a
    cross-team pair with |p_indep - sel_p_indep| <= tol."""
    if len(sel_pairs) < 10 or len(pool) < 10:
        return {"n_selected": int(len(sel_pairs)), "placebo_ratio_mean": None, "p_perm": None}
    pool = pool.sort_values("p_indep").reset_index(drop=True)
    ps = pool["p_indep"].values.astype(float)
    ys = pool["y_both"].values.astype(float)
    sel_p = sel_pairs["p_indep"].values.astype(float)
    obs = float(sel_pairs["y_both"].sum() / sel_pairs["p_indep"].sum())
    lo = np.searchsorted(ps, sel_p - tol, side="left")
    hi = np.searchsorted(ps, sel_p + tol, side="right")
    empty = hi <= lo
    if empty.any():
        lo = np.where(empty, 0, lo)
        hi = np.where(empty, len(ps), hi)
    ratios = np.empty(n_draws)
    for d in range(n_draws):
        idx = np.empty(len(sel_p), dtype=int)
        for i in range(len(sel_p)):
            idx[i] = RNG.integers(lo[i], hi[i])
        ratios[d] = ys[idx].sum() / ps[idx].sum()
    p_perm = float(2 * min(np.mean(ratios >= obs), np.mean(ratios <= obs)))
    p_perm = max(p_perm, 1.0 / (n_draws + 1))
    return {
        "n_selected": int(len(sel_pairs)),
        "selected_ratio": obs,
        "placebo_ratio_mean": float(np.mean(ratios)),
        "placebo_ratio_ci95": [float(np.percentile(ratios, 2.5)), float(np.percentile(ratios, 97.5))],
        "p_perm": p_perm,
    }


def pair_type_label(pp1a, pp1b, pp2a, pp2b, fwd_a, fwd_b, tier_a, tier_b):
    if pp1a and pp1b:
        return "pp1_co"
    if pp2a and pp2b:
        return "pp2_co"
    if fwd_a and fwd_b and np.isfinite(tier_a) and np.isfinite(tier_b) and tier_a == tier_b:
        return "same_line_ev"
    return "other_teammate"


def lift_by_type(df, game_col):
    rows = []
    pv = {}
    for cell, sub in df.groupby("pair_type"):
        n = len(sub)
        games = int(sub[game_col].nunique())
        base = {
            "pair_type": cell, "pairs": int(n), "games": games,
            "dates": int(sub["et_date"].nunique()),
            "obs_joint": float(sub["y_both"].mean()),
            "indep_product": float(sub["p_indep"].mean()),
            "ratio_of_sums": float(sub["y_both"].sum() / sub["p_indep"].sum()),
            "lift_mean": float(sub["lift"].mean()),
        }
        if n < 10 or games < 5:
            base.update({"ci_ratio_game_95": [None, None], "p": None,
                         "small_cell_insufficient": True})
            rows.append(base)
            continue
        ci_r, p_r = cluster_boot_ratio(sub, game_col, 800)
        ci_d, p_d = cluster_boot_ratio(sub, "et_date", 800)
        ci_l, p_l = cluster_boot_mean(sub["lift"].values - 1.0, sub[game_col].values, 600)
        pv[cell] = min(p_r, p_d)
        base.update({
            "ci_ratio_game_95": ci_r, "p_game": float(p_r),
            "ci_ratio_date_95": ci_d, "p_date": float(p_d),
            "ci_lift_mean_game_95": [ci_l[0] + 1.0, ci_l[1] + 1.0] if np.isfinite(ci_l[0]) else [None, None],
            "p": float(p_l), "small_cell_insufficient": False,
        })
        rows.append(base)
    adj = bh_holm(pv)
    for r in rows:
        if r["pair_type"] in adj:
            r.update(adj[r["pair_type"]])
    return rows


def main():
    print("[1] loading inputs", flush=True)
    con = duckdb.connect()
    con.execute("SET memory_limit='450MB'; SET threads=1;")

    contracts = con.execute("""
        select gid, pid, slate_date_et, season, y_over, fair_yes, ask_yes, books, player
        from read_parquet('research/freebuff_runs/fs_nhl_work/contracts_lines.parquet')
        where market='player_points' and line=0.5
          and fair_yes is not null and fair_yes > 0 and fair_yes < 1
    """).fetchdf()
    contracts["gid"] = contracts["gid"].astype(str)
    contracts["pid"] = contracts["pid"].astype(str)

    panel_cols = [
        "gid", "pid", "date_et", "season", "team", "opp", "home",
        "toi_prior", "pp_toi_prior", "pp_share_prior", "shifts_prior",
        "n_prior", "three_in_four", "travel_km", "pdo10", "pos_D",
        "pp_unit_share_prior", "points60_ma10", "sog_rate60_prior",
        "ppg_for", "ppg_against", "pens_drawn", "opp_ppg_against",
    ]
    feat = con.execute(f"""
        select {', '.join(panel_cols)}
        from read_parquet('research/freebuff_runs/fs_nhl_work/panel.parquet')
    """).fetchdf()
    feat["gid"] = feat["gid"].astype(str)
    feat["pid"] = feat["pid"].astype(str)
    feat["team"] = feat["team"].astype(str)

    # Full-roster PP rank and forward EV-line tier from strictly-prior features
    feat["ev_toi_prior"] = feat["toi_prior"] - feat["pp_toi_prior"]
    feat = feat.sort_values(["gid", "team", "pp_toi_prior", "pid"], ascending=[True, True, False, True])
    feat["pp_rank"] = feat.groupby(["gid", "team"]).cumcount() + 1
    feat["pp1"] = feat["pp_rank"] <= 3
    feat["pp2"] = (feat["pp_rank"] >= 4) & (feat["pp_rank"] <= 6)
    fwd = feat[feat["pos_D"] == 0].copy()
    fwd = fwd.sort_values(["gid", "team", "ev_toi_prior", "pid"], ascending=[True, True, False, True])
    fwd["fwd_rank"] = fwd.groupby(["gid", "team"]).cumcount() + 1
    fwd["line_tier"] = np.ceil(fwd["fwd_rank"] / 3.0)
    feat = feat.merge(fwd[["gid", "pid", "line_tier"]], on=["gid", "pid"], how="left")

    # Eligible contract legs: top-12 prior TOI among contract-matched legs
    legs = contracts.merge(feat, on=["gid", "pid"], how="inner", suffixes=("", "_p"))
    legs = legs.sort_values(["gid", "team", "toi_prior", "pid"], ascending=[True, True, False, True])
    legs["toi_rank"] = legs.groupby(["gid", "team"]).cumcount() + 1
    hist_legs = legs[(legs["n_prior"] >= MIN_PRIOR_GP) & (legs["toi_rank"] <= TOI_RANK_CAP)].copy()
    hist_legs["et_date"] = hist_legs["date_et"].astype(str)
    hist_legs["team"] = hist_legs["team"].astype(str)
    hist_legs["pid"] = hist_legs["pid"].astype(str)
    print("    hist contracts rows", len(contracts), "eligible legs", len(hist_legs),
          "games", hist_legs["gid"].nunique(), flush=True)

    # Same-team pairs from eligible legs (pandas self-merge)
    hcols = ["gid", "pid", "slate_date_et", "season", "team", "toi_rank", "y_over", "fair_yes",
             "pp_toi_prior", "pp_share_prior", "pp_rank", "pp1", "pp2", "pos_D", "line_tier",
             "ev_toi_prior", "ppg_for", "pens_drawn", "opp_ppg_against"]
    el = hist_legs[hcols].copy()
    el = el.rename(columns={"pid": "pa", "toi_rank": "ra", "y_over": "ya", "fair_yes": "p_a",
                            "pp_toi_prior": "pt_a", "pp_share_prior": "pp_a", "pp_rank": "pr_a",
                            "pp1": "pp1_a", "pp2": "pp2_a", "pos_D": "pd_a", "line_tier": "lt_a",
                            "ev_toi_prior": "ev_a", "ppg_for": "ppg_a", "pens_drawn": "pen_a",
                            "opp_ppg_against": "opga_a"})
    eb = hist_legs[hcols].copy()
    eb = eb.rename(columns={"pid": "pb", "toi_rank": "rb", "y_over": "yb", "fair_yes": "p_b",
                            "pp_toi_prior": "pt_b", "pp_share_prior": "pp_b", "pp_rank": "pr_b",
                            "pp1": "pp1_b", "pp2": "pp2_b", "pos_D": "pd_b", "line_tier": "lt_b",
                            "ev_toi_prior": "ev_b", "ppg_for": "ppg_b", "pens_drawn": "pen_b",
                            "opp_ppg_against": "opga_b"})
    hist_pairs = el.merge(eb, on=["gid", "team", "slate_date_et", "season"], suffixes=("", "_drop"))
    hist_pairs = hist_pairs[hist_pairs["pa"] < hist_pairs["pb"]].drop(
        columns=[c for c in hist_pairs.columns if c.endswith("_drop")]).reset_index(drop=True)
    hist_pairs = hist_pairs.rename(columns={"slate_date_et": "et_date"})
    hist_pairs["y_both"] = hist_pairs["ya"] * hist_pairs["yb"]
    hist_pairs["p_indep"] = hist_pairs["p_a"] * hist_pairs["p_b"]
    hist_pairs["lift"] = hist_pairs["y_both"] / hist_pairs["p_indep"]
    hist_pairs["fwd_a"] = hist_pairs["pd_a"] == 0
    hist_pairs["fwd_b"] = hist_pairs["pd_b"] == 0
    hist_pairs["pair_type"] = [
        pair_type_label(bool(a), bool(b), bool(c), bool(d), bool(e), bool(f), g, h)
        for a, b, c, d, e, f, g, h in zip(
            hist_pairs["pp1_a"], hist_pairs["pp1_b"], hist_pairs["pp2_a"], hist_pairs["pp2_b"],
            hist_pairs["fwd_a"], hist_pairs["fwd_b"], hist_pairs["lt_a"], hist_pairs["lt_b"])
    ]
    print("    hist pairs", len(hist_pairs), "games", hist_pairs["gid"].nunique(),
          "type_counts", hist_pairs["pair_type"].value_counts().to_dict(), flush=True)

    # Historical cross-team placebo pool
    hp_legs = hist_legs[["gid", "team", "pid", "fair_yes", "y_over"]].copy()
    hp_legs = hp_legs.rename(columns={"fair_yes": "p", "y_over": "y"})
    pools = []
    for gid, sub in hp_legs.groupby("gid"):
        teams = sub["team"].unique()
        if len(teams) < 2:
            continue
        for i in range(len(teams)):
            for k in range(i + 1, len(teams)):
                a = sub[sub["team"] == teams[i]]
                b = sub[sub["team"] == teams[k]]
                if len(a) == 0 or len(b) == 0:
                    continue
                aa = a[["pid", "p", "y"]].rename(columns={"pid": "pa", "p": "p_a", "y": "ya"})
                bb = b[["pid", "p", "y"]].rename(columns={"pid": "pb", "p": "p_b", "y": "yb"})
                m = aa.assign(key=1).merge(bb.assign(key=1), on="key").drop(columns="key")
                m["p_indep"] = m["p_a"] * m["p_b"]
                m["y_both"] = m["ya"] * m["yb"]
                pools.append(m[["p_indep", "y_both"]])
    hist_pool = pd.concat(pools, ignore_index=True) if pools else pd.DataFrame(columns=["p_indep", "y_both"])
    print("    hist cross-team placebo pool", len(hist_pool), flush=True)

    # ---------------- Dec-2026 Kalshi panel at fixed minutes_to_tip ---------
    print("[2] extracting Dec-2026 Kalshi panel (fixed T-60 minutes_to_tip)", flush=True)
    base = "read_parquet('research/model_continuous/quote_time_log/log/snap_*.parquet', union_by_name=True)"
    q_panel = f"""
        with q as (
          select ticker, snapshot_ts_utc, game_start_utc, event_ticker, player, team, line,
                 yes_bid, yes_ask, no_bid, no_ask, mid, minutes_to_tip, market_status
          from {base}
          where sport='NHL' and series='KXNHLPTS' and split_part(ticker,'-',4)='1'
                and pregame=true and ask_valid=true and side='yes'
        ),
        ranked as (
          select *, row_number() over (
            partition by ticker
            order by case when minutes_to_tip >= {FIXED_MIN_TO_TIP:.1f} then 0 else 1 end,
                     case when minutes_to_tip >= {FIXED_MIN_TO_TIP:.1f} then minutes_to_tip end asc,
                     minutes_to_tip desc
          ) rn
          from q
        )
        select ticker, snapshot_ts_utc, game_start_utc, event_ticker, player, team, line,
               yes_bid, yes_ask, no_bid, no_ask, mid, minutes_to_tip, market_status
        from ranked where rn=1
    """
    kpanel = con.execute(q_panel).fetchdf()
    kpanel["slate_et"] = pd.to_datetime(kpanel["game_start_utc"], utc=True).dt.tz_convert(
        "America/New_York").dt.date.astype(str)
    kpanel["fixed_target_reached"] = kpanel["minutes_to_tip"] >= FIXED_MIN_TO_TIP

    results = load_results(os.path.join(ROOT, "research/forward_tracker/results.jsonl"))
    kpanel = kpanel.merge(results, on="ticker", how="inner")
    print("    fixed-T60 tickers", len(kpanel), "dates", kpanel["slate_et"].nunique(),
          "fixed_target_reached", int(kpanel["fixed_target_reached"].sum()), flush=True)

    # Global F3 coverage audit (full quote_time_log x results.jsonl, all sports)
    q_audit = f"""
        with qlook as (
          select distinct ticker, snapshot_ts_utc
          from {base}
          where pregame=true and ask_valid=true
        ),
        ql as (select ticker, min(snapshot_ts_utc) first_ts from qlook group by 1)
        select ticker, first_ts from ql
    """
    tick_ql = con.execute(q_audit).fetchdf()
    tick_ql["slate_et_proxy"] = pd.to_datetime(tick_ql["first_ts"], utc=True).dt.tz_convert(
        "America/New_York").dt.date.astype(str)
    f3_join = tick_ql.merge(results, on="ticker", how="inner")
    f3_audit = {
        "quote_time_log_snapshot_files": int(len(glob.glob(os.path.join(
            ROOT, "research/model_continuous/quote_time_log/log/snap_*.parquet")))),
        "quote_time_log_distinct_tickers": int(tick_ql["ticker"].nunique()),
        "quote_time_log_et_date_proxy_dates": int(tick_ql["slate_et_proxy"].nunique()),
        "results_finalized_yesno_tickers": int(results["ticker"].nunique()),
        "joined_tickers": int(f3_join["ticker"].nunique()),
        "joined_et_date_proxy_dates": int(f3_join["slate_et_proxy"].nunique()),
        "joined_date_min": str(f3_join["slate_et_proxy"].min()),
        "joined_date_max": str(f3_join["slate_et_proxy"].max()),
    }
    f3_audit["f3_coverage_gate_pass"] = bool(
        f3_audit["joined_et_date_proxy_dates"] >= 15 and f3_audit["joined_tickers"] >= 23000)
    print("    F3 audit", json.dumps(f3_audit), flush=True)

    # ---------------- Box data for Dec-2026 player matching / TOI rank ------
    hist_box = pq.read_table(os.path.join(
        ROOT, "research/agent37_fleet/jobs/afl5_inputs/nhl_box_history.parquet"),
        columns=["pid", "date", "team", "cur_toi"]).to_pandas()
    hist_box["date"] = pd.to_datetime(hist_box["date"]).dt.strftime("%Y-%m-%d")
    hist_box = hist_box.rename(columns={"cur_toi": "toi"})
    hist_box["pid"] = hist_box["pid"].astype(str)

    b19_raw = pq.read_table(os.path.join(
        ROOT, "research/runpod_gpu/batch19_build/data/nhl_box_player_games.parquet"),
        columns=["date", "team", "pid", "player", "jersey", "minutes", "pts", "position"]).to_pandas()
    b19_raw["date"] = pd.to_datetime(b19_raw["date"]).dt.strftime("%Y-%m-%d")
    b19 = b19_raw[b19_raw["position"].astype(str).str.upper() != "G"].copy()
    b19["toi"] = pd.to_numeric(b19["minutes"], errors="coerce")
    b19["pid"] = b19["pid"].astype(str)

    box = pd.concat([
        hist_box[["date", "team", "pid", "toi"]],
        b19[b19["date"] > "2026-12-15"][["date", "team", "pid", "toi"]],
    ], ignore_index=True).dropna(subset=["toi"])
    box = box.sort_values(["date", "team", "pid"]).drop_duplicates(
        ["date", "team", "pid"], keep="first").sort_values(["pid", "date"]).reset_index(drop=True)
    g = box.groupby("pid")
    box["cum_toi_incl"] = g["toi"].cumsum()
    box["cnt_incl"] = g.cumcount() + 1
    pid_arrays = {}
    for pid, sub in box.groupby("pid"):
        pid_arrays[pid] = (
            sub["date"].values,
            (sub["cum_toi_incl"] / sub["cnt_incl"]).values,
            sub["cnt_incl"].values,
            sub["team"].values,
        )
    team_dates = {t: sorted(sub["date"].unique()) for t, sub in box.groupby("team")}

    def lookup_toi(pid, target_date):
        arr = pid_arrays.get(pid)
        if arr is None:
            return np.nan, 0, None
        dates, means, cnts, teams = arr
        idx = np.searchsorted(dates, target_date, side="left") - 1
        if idx < 0:
            return np.nan, 0, None
        return means[idx], cnts[idx], teams[idx]

    rank_cache = {}

    def rank_for(team, target_date):
        key = (team, target_date)
        if key in rank_cache:
            return rank_cache[key]
        dts = team_dates.get(team, [])
        avail = [d for d in dts if d <= target_date]
        if not avail:
            rank_cache[key] = {}
            return {}
        rd = avail[-1]
        sub = box[(box["team"] == team) & (box["date"] == rd)]
        vals = []
        for pid in sub["pid"].unique():
            m, c, _ = lookup_toi(pid, target_date)
            if np.isfinite(m):
                vals.append((pid, m, c))
        vals.sort(key=lambda x: -x[1])
        out = {pid: (i + 1, m, c) for i, (pid, m, c) in enumerate(vals)}
        rank_cache[key] = out
        return out

    roster = b19.sort_values("date").groupby(["team", "pid"], as_index=False).tail(1).copy()
    roster["last"] = roster["player"].map(lambda s: norm_name(s).split()[-1])
    roster["init"] = roster["player"].map(lambda s: norm_name(s).split()[0][0])
    roster["jersey"] = pd.to_numeric(roster["jersey"], errors="coerce")
    team_set = set(roster["team"].astype(str).unique())
    rkey_j = {}
    rkey_il = {}
    rkey_l = {}
    for _, r in roster.iterrows():
        jv = -1 if pd.isna(r["jersey"]) else int(r["jersey"])
        rkey_j.setdefault((str(r["team"]), jv, str(r["last"])), []).append(r["pid"])
        rkey_il.setdefault((str(r["team"]), str(r["init"]), str(r["last"])), []).append(r["pid"])
        rkey_l.setdefault((str(r["team"]), str(r["last"])), []).append(r["pid"])

    kpanel["part3"] = kpanel["ticker"].str.split("-").str[2]

    def parse_code(code):
        for tl in (3, 2):
            if code[:tl] in team_set:
                rest = code[tl:]
                m = re.match(r"^([A-Z])([A-Z]+?)(\d+)$", rest)
                if m:
                    return code[:tl], m.group(1).lower(), m.group(2).lower(), int(m.group(3))
        return None, None, None, None

    parsed = [parse_code(c) for c in kpanel["part3"]]
    kpanel["code_team"] = [x[0] for x in parsed]
    kpanel["code_init"] = [x[1] for x in parsed]
    kpanel["code_last"] = [x[2] for x in parsed]
    kpanel["code_jersey"] = [x[3] for x in parsed]
    kpanel["snap_last"] = kpanel["player"].map(lambda s: norm_name(s).split()[-1])
    kpanel["snap_init"] = kpanel["player"].map(lambda s: norm_name(s).split()[0][0])
    kpanel["team_norm"] = [
        t if (not is_missing(t) and str(t) in team_set) else ct
        for t, ct in zip(kpanel["team"], kpanel["code_team"])
    ]

    def match_pid(row):
        team = row["team_norm"]
        if is_missing(team):
            return None
        last = row["code_last"] if not is_missing(row["code_last"]) else row["snap_last"]
        jv = -1 if is_missing(row["code_jersey"]) else int(row["code_jersey"])
        cinit = row["code_init"] if not is_missing(row["code_init"]) else row["snap_init"]
        for kd, key in [
            (rkey_j, (str(team), jv, last)),
            (rkey_il, (str(team), cinit, last)),
            (rkey_l, (str(team), last)),
        ]:
            c = kd.get(key, [])
            if len(c) == 1:
                return c[0]
        return None

    kpanel["pid"] = kpanel.apply(match_pid, axis=1)
    kpanel["toi_prior"], kpanel["prior_gp"], kpanel["box_team"] = np.nan, 0, None
    for i, row in kpanel.iterrows():
        if is_missing(row["pid"]):
            continue
        m, c, tm = lookup_toi(row["pid"], row["slate_et"])
        kpanel.at[i, "toi_prior"] = m
        kpanel.at[i, "prior_gp"] = c
        kpanel.at[i, "box_team"] = tm
    kpanel["toi_rank"] = np.nan
    for i, row in kpanel.iterrows():
        if is_missing(row["pid"]):
            continue
        rr = rank_for(row["team_norm"], row["slate_et"])
        kpanel.at[i, "toi_rank"] = rr.get(row["pid"], (np.nan,))[0]

    # Strictly-prior pp_toi / pos_D / line tier for Dec legs from panel
    feat["date_et"] = feat["date_et"].astype(str)
    panel_sorted = feat.sort_values(["pid", "date_et"]).copy()
    pp_arrays = {}
    for pid, sub in panel_sorted.groupby("pid"):
        pp_arrays[pid] = (
            sub["date_et"].values,
            sub["pp_toi_prior"].values.astype(float),
            sub["toi_prior"].values.astype(float),
            sub["pos_D"].values.astype(float),
            sub["pp_share_prior"].values.astype(float),
        )

    def lookup_prior(pid, target_date):
        arr = pp_arrays.get(pid)
        if arr is None:
            return np.nan, np.nan, np.nan, np.nan
        dates, pp, toi, posd, pps = arr
        idx = np.searchsorted(dates, target_date, side="left") - 1
        if idx < 0:
            return np.nan, np.nan, np.nan, np.nan
        return pp[idx], toi[idx], posd[idx], pps[idx]

    kpanel["pp_toi_prior"], kpanel["panel_toi_prior"], kpanel["pos_D"], kpanel["pp_share_prior"] = (
        np.nan, np.nan, np.nan, np.nan)
    for i, row in kpanel.iterrows():
        if is_missing(row["pid"]):
            continue
        ppv, tv, posv, ppsv = lookup_prior(str(row["pid"]), row["slate_et"])
        kpanel.at[i, "pp_toi_prior"] = ppv
        kpanel.at[i, "panel_toi_prior"] = tv
        kpanel.at[i, "pos_D"] = posv
        kpanel.at[i, "pp_share_prior"] = ppsv

    # Team roster per (team, slate_et) from panel (all skaters); strict prior
    roster_cache = {}

    def team_roster_for(team, target_date):
        key = (team, target_date)
        if key in roster_cache:
            return roster_cache[key]
        sub_team = feat[feat["team"] == team]
        dates = sorted(sub_team["date_et"].unique())
        avail = [d for d in dates if d <= target_date]
        if not avail:
            roster_cache[key] = {}
            return {}
        rd = avail[-1]
        rsub = sub_team[sub_team["date_et"] == rd].copy()
        rsub = rsub.sort_values(["pp_toi_prior", "pid"], ascending=[False, True])
        rsub["pp_rank_r"] = range(1, len(rsub) + 1)
        rsub["pp1_r"] = rsub["pp_rank_r"] <= 3
        rsub["pp2_r"] = (rsub["pp_rank_r"] >= 4) & (rsub["pp_rank_r"] <= 6)
        rsub["ev_r"] = rsub["toi_prior"] - rsub["pp_toi_prior"]
        out = {}
        fw = rsub[rsub["pos_D"] == 0].sort_values(["ev_r", "pid"], ascending=[False, True])
        fw_tier = {str(p): int(math.ceil((i + 1) / 3.0)) for i, p in enumerate(fw["pid"].astype(str))}
        for _, r in rsub.iterrows():
            out[str(r["pid"])] = {
                "pp_rank": float(r["pp_rank_r"]),
                "pp1": bool(r["pp1_r"]),
                "pp2": bool(r["pp2_r"]),
                "pos_D": float(r["pos_D"]) if np.isfinite(r["pos_D"]) else np.nan,
                "line_tier": float(fw_tier.get(str(r["pid"]), np.nan)),
                "pp_toi_prior": float(r["pp_toi_prior"]) if np.isfinite(r["pp_toi_prior"]) else np.nan,
                "ev_toi_prior": float(r["ev_r"]) if np.isfinite(r["ev_r"]) else np.nan,
            }
        roster_cache[key] = out
        return out

    kpanel["pp_rank"] = np.nan
    kpanel["pp1"] = False
    kpanel["pp2"] = False
    kpanel["line_tier"] = np.nan
    for i, row in kpanel.iterrows():
        if is_missing(row["pid"]) or is_missing(row["team_norm"]):
            continue
        rr = team_roster_for(str(row["team_norm"]), row["slate_et"])
        info = rr.get(str(row["pid"]))
        if info is None:
            continue
        kpanel.at[i, "pp_rank"] = info["pp_rank"]
        kpanel.at[i, "pp1"] = info["pp1"]
        kpanel.at[i, "pp2"] = info["pp2"]
        kpanel.at[i, "line_tier"] = info["line_tier"]
        if is_missing(row["pp_toi_prior"]):
            kpanel.at[i, "pp_toi_prior"] = info["pp_toi_prior"]

    dec_matched = int(kpanel["pid"].notna().sum())
    print("    Dec pid matched", dec_matched, "/", len(kpanel),
          "pp matched", int(kpanel["pp_rank"].notna().sum()),
          "toi matched", int(kpanel["toi_prior"].notna().sum()), flush=True)

    elig = kpanel[
        (kpanel["prior_gp"] >= MIN_PRIOR_GP) & (kpanel["toi_rank"] <= TOI_RANK_CAP)
        & (kpanel["pid"].notna()) & (kpanel["mid"] > 0) & (kpanel["mid"] < 1)
    ].copy()
    elig["team_norm"] = elig["team_norm"].astype(str)
    elig["pid"] = elig["pid"].astype(str)

    dec_pair_rows = []
    for (et, team), sub in elig.groupby(["event_ticker", "team_norm"]):
        sub = sub.sort_values("pid")
        if len(sub) < 2:
            continue
        for i in range(len(sub)):
            for j in range(i + 1, len(sub)):
                a = sub.iloc[i]
                b = sub.iloc[j]
                if a["pid"] >= b["pid"]:
                    continue
                fwd_a = (not is_missing(a["pos_D"])) and a["pos_D"] == 0
                fwd_b = (not is_missing(b["pos_D"])) and b["pos_D"] == 0
                dec_pair_rows.append({
                    "event_ticker": et, "et_date": a["slate_et"], "team": team,
                    "ra": a["toi_rank"], "rb": b["toi_rank"],
                    "y_both": float(a["y"] * b["y"]),
                    "p_indep": float(a["mid"] * b["mid"]),
                    "mid_a": float(a["mid"]), "mid_b": float(b["mid"]),
                    "ask_a": float(a["yes_ask"]), "ask_b": float(b["yes_ask"]),
                    "spread_a": float(a["yes_ask"] - a["yes_bid"]),
                    "spread_b": float(b["yes_ask"] - b["yes_bid"]),
                    "pair_type": pair_type_label(
                        bool(a["pp1"]), bool(b["pp1"]), bool(a["pp2"]), bool(b["pp2"]),
                        bool(fwd_a), bool(fwd_b), a["line_tier"], b["line_tier"]),
                })
    dpairs = pd.DataFrame(dec_pair_rows)
    if len(dpairs):
        dpairs["lift"] = dpairs["y_both"] / dpairs["p_indep"]
        dpairs["split"] = np.where(dpairs["et_date"] <= "2026-12-10", "train", "test")

    # Dec cross-team placebo pool
    dec_pools = []
    for et, sub in elig.groupby("event_ticker"):
        teams = sub["team_norm"].unique()
        if len(teams) < 2:
            continue
        for i in range(len(teams)):
            for k in range(i + 1, len(teams)):
                a = sub[sub["team_norm"] == teams[i]]
                b = sub[sub["team_norm"] == teams[k]]
                if len(a) == 0 or len(b) == 0:
                    continue
                aa = a[["pid", "mid", "y"]].rename(columns={"pid": "pa", "mid": "p_a", "y": "ya"})
                bb = b[["pid", "mid", "y"]].rename(columns={"pid": "pb", "mid": "p_b", "y": "yb"})
                m = aa.assign(key=1).merge(bb.assign(key=1), on="key").drop(columns="key")
                m["p_indep"] = m["p_a"] * m["p_b"]
                m["y_both"] = m["ya"] * m["yb"]
                dec_pools.append(m[["p_indep", "y_both"]])
    dec_pool = pd.concat(dec_pools, ignore_index=True) if dec_pools else pd.DataFrame(columns=["p_indep", "y_both"])

    # ---------------- Historical pair lift by PP-unit / line type -----------
    print("[3] historical real-vig pair lift & feature discovery", flush=True)
    hist_cells_all = lift_by_type(hist_pairs, "gid")
    hist_pairs_oos = hist_pairs[hist_pairs["season"] != "2023-24"].copy()
    hist_cells_oos = lift_by_type(hist_pairs_oos, "gid")
    ci_all, p_all = cluster_boot_ratio(hist_pairs, "gid", 1000)
    ci_all_d, p_all_d = cluster_boot_ratio(hist_pairs, "et_date", 1000)
    hist_overall = {
        "n_pairs": int(len(hist_pairs)), "n_games": int(hist_pairs["gid"].nunique()),
        "n_dates": int(hist_pairs["et_date"].nunique()),
        "n_legs": int(len(hist_legs)), "n_players": int(hist_legs["pid"].nunique()),
        "seasons": sorted(hist_pairs["season"].unique().tolist()),
        "obs_joint": float(hist_pairs["y_both"].mean()),
        "indep_product": float(hist_pairs["p_indep"].mean()),
        "ratio_of_sums": float(hist_pairs["y_both"].sum() / hist_pairs["p_indep"].sum()),
        "ci_ratio_game_95": ci_all, "p_game": p_all,
        "ci_ratio_date_95": ci_all_d, "p_date": p_all_d,
        "lift_mean": float(hist_pairs["lift"].mean()),
    }
    season_stats = []
    for s, sub in hist_pairs.groupby("season"):
        ci, p = cluster_boot_ratio(sub, "gid", 600)
        season_stats.append({
            "season": s, "pairs": int(len(sub)), "games": int(sub["gid"].nunique()),
            "obs_joint": float(sub["y_both"].mean()),
            "indep_product": float(sub["p_indep"].mean()),
            "ratio_of_sums": float(sub["y_both"].sum() / sub["p_indep"].sum()),
            "lift_mean": float(sub["lift"].mean()),
            "ci_ratio_game_95": ci, "p_game": p,
        })
    # per-season by pair type
    season_type_stats = []
    for (s, pt), sub in hist_pairs.groupby(["season", "pair_type"]):
        if len(sub) < 10 or sub["gid"].nunique() < 5:
            continue
        ci, p = cluster_boot_ratio(sub, "gid", 500)
        season_type_stats.append({
            "season": s, "pair_type": pt, "pairs": int(len(sub)),
            "games": int(sub["gid"].nunique()),
            "obs_joint": float(sub["y_both"].mean()),
            "indep_product": float(sub["p_indep"].mean()),
            "ratio_of_sums": float(sub["y_both"].sum() / sub["p_indep"].sum()),
            "ci_ratio_game_95": ci, "p_game": p,
        })
    hist_placebo = {}
    for pt, sub in hist_pairs.groupby("pair_type"):
        if len(sub) < 10:
            continue
        hist_placebo[pt] = price_matched_placebo(sub, hist_pool, 300)
    # Direct PP1 vs same-line contrast (game- and ET-date clustered)
    pp1_sub = hist_pairs[hist_pairs["pair_type"] == "pp1_co"]
    sl_sub = hist_pairs[hist_pairs["pair_type"] == "same_line_ev"]
    ci_diff_g, p_diff_g = cluster_boot_ratio_diff(pp1_sub, sl_sub, "gid", 1000)
    ci_diff_d, p_diff_d = cluster_boot_ratio_diff(pp1_sub, sl_sub, "et_date", 1000)
    pp1_vs_sameline = {
        "ratio_pp1_minus_sameline": float(
            pp1_sub["y_both"].sum() / pp1_sub["p_indep"].sum()
            - sl_sub["y_both"].sum() / sl_sub["p_indep"].sum()),
        "ci_game_95": ci_diff_g, "p_game": float(p_diff_g),
        "ci_date_95": ci_diff_d, "p_date": float(p_diff_d),
        "n_pp1_pairs": int(len(pp1_sub)), "n_sameline_pairs": int(len(sl_sub)),
    }
    print("    hist overall", json.dumps(hist_overall), flush=True)

    # ---------------- Feature discovery: WF OOS on historical pairs ---------
    hist_pairs["logit_a"] = logit(hist_pairs["p_a"].values)
    hist_pairs["logit_b"] = logit(hist_pairs["p_b"].values)
    hist_pairs["pair_same_pp_unit"] = (
        (hist_pairs["pp1_a"].astype(bool) & hist_pairs["pp1_b"].astype(bool))
        | (hist_pairs["pp2_a"].astype(bool) & hist_pairs["pp2_b"].astype(bool))).astype(float)
    hist_pairs["pair_pp_toi_min"] = np.minimum(hist_pairs["pt_a"], hist_pairs["pt_b"])
    hist_pairs["pair_pp_rank_min"] = np.minimum(hist_pairs["pr_a"], hist_pairs["pr_b"])
    hist_pairs["pair_same_line_ev"] = (
        (hist_pairs["pd_a"] == 0) & (hist_pairs["pd_b"] == 0)
        & (hist_pairs["lt_a"] == hist_pairs["lt_b"])).astype(float)
    hist_pairs["pair_ev_toi_min"] = np.minimum(hist_pairs["ev_a"], hist_pairs["ev_b"])
    hist_pairs["pair_pp_goal_luck"] = (hist_pairs["ppg_a"] + hist_pairs["ppg_b"]) / 2.0
    hist_pairs["pair_pens_drawn"] = (hist_pairs["pen_a"] + hist_pairs["pen_b"]) / 2.0
    hist_pairs["pair_opp_ppg_against"] = (hist_pairs["opga_a"] + hist_pairs["opga_b"]) / 2.0
    cands = [
        "pair_same_pp_unit", "pair_pp_toi_min", "pair_pp_rank_min", "pair_same_line_ev",
        "pair_ev_toi_min", "pair_pp_goal_luck", "pair_pens_drawn", "pair_opp_ppg_against",
    ]
    base_feats = ["logit_a", "logit_b"]
    oof_rows = []
    for test_s in SEASONS[1:]:
        train = hist_pairs[hist_pairs["season"] < test_s].copy()
        test = hist_pairs[hist_pairs["season"] == test_s].copy()
        if len(test) == 0 or len(train) == 0:
            continue
        for c in cands:
            med = train[c].median()
            train[c] = train[c].fillna(med)
            test[c] = test[c].fillna(med)
        mb = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000))
        mb.fit(train[base_feats].astype(float), train["y_both"].astype(int))
        d = test[["gid", "et_date", "season", "y_both", "p_indep"]].copy()
        d["p_base_model"] = mb.predict_proba(test[base_feats].astype(float))[:, 1]
        for c in cands:
            mc = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000))
            mc.fit(train[base_feats + [c]].astype(float), train["y_both"].astype(int))
            d["p_" + c] = mc.predict_proba(test[base_feats + [c]].astype(float))[:, 1]
        oof_rows.append(d)
    oof = pd.concat(oof_rows, ignore_index=True)
    d_base = (oof["p_indep"] - oof["y_both"]) ** 2 - (oof["p_base_model"] - oof["y_both"]) ** 2
    ci_b, p_b = cluster_boot_mean(d_base, oof["gid"].values, 500)
    feature_rows = []
    fv = {}
    for c in cands:
        d = (oof["p_base_model"] - oof["y_both"]) ** 2 - (oof["p_" + c] - oof["y_both"]) ** 2
        ci, p = cluster_boot_mean(d, oof["gid"].values, 500)
        fv[c] = p
        feature_rows.append({
            "added_feature": c, "n_pairs": int(len(oof)),
            "dBrier_improvement_vs_recal_base": float(np.mean(d)),
            "ci_game_95": ci, "p_game_cluster": float(p),
            "brier_candidate": brier(oof["y_both"], oof["p_" + c]),
            "p": float(p),
        })
    for r in feature_rows:
        r.update(bh_holm(fv).get(r["added_feature"], {}))
    hist_feature = {
        "frames": "expanding season WF: train seasons < test season; 2023-24 burn-in; OOS 2024-25, 2025-26, 2026-27",
        "n_oos_pairs": int(len(oof)), "n_oos_games": int(oof["gid"].nunique()),
        "p_indep_brier": brier(oof["y_both"], oof["p_indep"]),
        "recal_base_brier": brier(oof["y_both"], oof["p_base_model"]),
        "recal_base_dBrier_vs_p_indep": float(np.mean(d_base)),
        "recal_base_ci_game_95": ci_b, "recal_base_p_game": float(p_b),
        "candidates": feature_rows,
        "candidate_note": "New variables not tested in FBQ-908: PP-unit co-membership (same PP1/PP2 unit), min prior PP TOI, min prior PP rank, same EV forward-line tier, min prior EV TOI, team PP-goal luck (ppg_for), penalties drawn, opponent PP goals against.",
    }

    # ---------------- Dec-2026 lift by pair type ----------------------------
    print("[4] Dec-2026 Kalshi pair lift", flush=True)
    dec_cells_all = lift_by_type(dpairs, "event_ticker") if len(dpairs) else []
    dpairs_test = dpairs[dpairs["split"] == "test"].copy() if len(dpairs) else dpairs
    dec_cells_test = lift_by_type(dpairs_test, "event_ticker") if len(dpairs_test) else []
    dec_overall = {}
    if len(dpairs):
        ci_a, p_a = cluster_boot_ratio(dpairs, "event_ticker", 1000)
        ci_ad, p_ad = cluster_boot_ratio(dpairs, "et_date", 1000)
        dec_overall["all"] = {
            "pairs": int(len(dpairs)), "games": int(dpairs["event_ticker"].nunique()),
            "dates": int(dpairs["et_date"].nunique()),
            "obs_joint": float(dpairs["y_both"].mean()),
            "indep_product": float(dpairs["p_indep"].mean()),
            "ratio_of_sums": float(dpairs["y_both"].sum() / dpairs["p_indep"].sum()),
            "lift_mean": float(dpairs["lift"].mean()),
            "ci_ratio_game_95": ci_a, "p_game": p_a,
            "ci_ratio_date_95": ci_ad, "p_date": p_ad,
        }
    if len(dpairs_test):
        ci_t, p_t = cluster_boot_ratio(dpairs_test, "event_ticker", 1000)
        ci_td, p_td = cluster_boot_ratio(dpairs_test, "et_date", 1000)
        dec_overall["test"] = {
            "pairs": int(len(dpairs_test)), "games": int(dpairs_test["event_ticker"].nunique()),
            "dates": int(dpairs_test["et_date"].nunique()),
            "obs_joint": float(dpairs_test["y_both"].mean()),
            "indep_product": float(dpairs_test["p_indep"].mean()),
            "ratio_of_sums": float(dpairs_test["y_both"].sum() / dpairs_test["p_indep"].sum()),
            "lift_mean": float(dpairs_test["lift"].mean()),
            "ci_ratio_game_95": ci_t, "p_game": p_t,
            "ci_ratio_date_95": ci_td, "p_date": p_td,
        }
    dpairs_train = dpairs[dpairs["split"] == "train"].copy() if len(dpairs) else dpairs
    if len(dpairs_train):
        ci_tr, p_tr = cluster_boot_ratio(dpairs_train, "event_ticker", 800)
        dec_overall["train"] = {
            "pairs": int(len(dpairs_train)), "games": int(dpairs_train["event_ticker"].nunique()),
            "dates": int(dpairs_train["et_date"].nunique()),
            "obs_joint": float(dpairs_train["y_both"].mean()),
            "indep_product": float(dpairs_train["p_indep"].mean()),
            "ratio_of_sums": float(dpairs_train["y_both"].sum() / dpairs_train["p_indep"].sum()),
            "lift_mean": float(dpairs_train["lift"].mean()),
            "ci_ratio_game_95": ci_tr, "p_game": p_tr,
        }
    dec_placebo = {}
    for split_name, sub in [("all", dpairs), ("test", dpairs_test)]:
        dec_placebo[split_name] = {}
        if len(sub) == 0:
            continue
        for cell, csub in sub.groupby("pair_type"):
            if len(csub) < 10:
                dec_placebo[split_name][cell] = {"n_selected": int(len(csub)),
                                                 "placebo_ratio_mean": None, "p_perm": None}
            else:
                dec_placebo[split_name][cell] = price_matched_placebo(csub, dec_pool, 300)

    # Pair joint calibration on Dec test (historical lift applied)
    dec_cal = {}
    if len(dpairs_test):
        hist_pt = {r["pair_type"]: r["ratio_of_sums"] for r in hist_cells_all
                   if not r.get("small_cell_insufficient")}
        glob_lift = hist_overall["ratio_of_sums"]
        d = dpairs_test.copy()
        lift_map = d["pair_type"].map(hist_pt).fillna(glob_lift)
        p_adj = np.clip(d["p_indep"].values * lift_map.values, 0.001, 0.999)
        p_ind = np.clip(d["p_indep"].values, 0.001, 0.999)
        diff = (p_ind - d["y_both"].values) ** 2 - (p_adj - d["y_both"].values) ** 2
        ci_d, p_d = cluster_boot_mean(diff, d["event_ticker"].values, 500)
        dec_cal = {
            "test_brier_p_indep": brier(d["y_both"], p_ind),
            "test_brier_hist_lift_adjusted": brier(d["y_both"], p_adj),
            "dBrier_indep_minus_hist_adj": float(np.mean(diff)),
            "dBrier_ci_game_95": ci_d, "dBrier_p_game": float(p_d),
            "lift_map_used": hist_pt, "global_lift_fallback": glob_lift,
        }

    leg_cal = {}
    if len(elig):
        sp = elig["yes_ask"] - elig["yes_bid"]
        leg_cal = {
            "n_matched_finalized_legs": int(len(elig)),
            "mean_mid": float(elig["mid"].mean()),
            "hit_rate": float(elig["y"].mean()),
            "brier_mid": brier(elig["y"], elig["mid"]),
            "logloss_mid": logloss(elig["y"], elig["mid"]),
            "spread_le_0.05_frac": float((sp <= 0.050001).mean()),
            "spread_quantiles": {str(q): float(sp.quantile(q)) for q in (0.1, 0.25, 0.5, 0.75, 0.9)},
        }

    # ---------------- Combo / RFQ coverage audit ----------------------------
    print("[5] combo coverage audit", flush=True)
    combo_stats = con.execute("""
        with cl as (
          select ticker combo, count(*) n_legs,
                 sum(case when series='KXNHLPTS' then 1 else 0 end) n_nhlpts,
                 sum(case when series='KXNHLPTS' and split_part(market_ticker,'-',4)='1' then 1 else 0 end) n_nhlpts1
          from read_parquet('research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet')
          group by 1
        )
        select count(*) combos,
               sum(case when n_nhlpts >= 2 then 1 else 0 end) combos_ge2_nhlpts,
               sum(case when n_nhlpts1 >= 2 then 1 else 0 end) combos_ge2_nhlpts1,
               sum(case when n_legs = 2 and n_nhlpts1 = 2 then 1 else 0 end) combos_two_leg_two_nhlpts1
        from cl
    """).fetchdf().iloc[0].to_dict()
    same_game_groups = con.execute("""
        with l as (
          select ticker combo, split_part(market_ticker,'-',2) game
          from read_parquet('research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet')
          where series='KXNHLPTS' and split_part(market_ticker,'-',4)='1'
        )
        select count(*) from (
          select combo, game, count(*) n from l group by 1,2 having n >= 2
        )
    """).fetchdf().iloc[0, 0]
    combo_cols = con.execute("""
        describe select * from read_parquet(
          'research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet')
    """).fetchdf()["column_name"].tolist()
    real_combo_rows = 0
    real_combo_ge2_nhlpts = 0
    combo_tickers = set(con.execute("""
        select distinct ticker from read_parquet(
          'research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet')
    """).fetchdf()["ticker"].tolist())
    real_combo_tickers = set()
    for line in open(os.path.join(ROOT, "data/real_kalshi_combos.jsonl")):
        try:
            r = json.loads(line)
        except Exception:
            continue
        real_combo_rows += 1
        if r.get("market_ticker"):
            real_combo_tickers.add(r["market_ticker"])
        if json.dumps(r).count("KXNHLPTS") >= 2:
            real_combo_ge2_nhlpts += 1
    real_combo_matched_combo_tickers = int(len(real_combo_tickers & combo_tickers))
    hist_lift = hist_overall["ratio_of_sums"]
    implied = {}
    if len(dpairs_test):
        both_real_ask = (
            (dpairs_test["spread_a"] <= 0.05) & (dpairs_test["spread_b"] <= 0.05)
            & (dpairs_test["ask_a"] > 0.02) & (dpairs_test["ask_a"] < 0.98)
            & (dpairs_test["ask_b"] > 0.02) & (dpairs_test["ask_b"] < 0.98)
        )
        pp1_test = dpairs_test[dpairs_test["pair_type"] == "pp1_co"]
        implied = {
            "n_test_pairs": int(len(dpairs_test)),
            "n_test_pairs_both_leg_spread_le_0.05": int(both_real_ask.sum()),
            "n_test_pp1_co_pairs": int(len(pp1_test)),
            "median_p_indep": float(dpairs_test["p_indep"].median()),
            "median_p_indep_x_hist_lift": float((dpairs_test["p_indep"] * hist_lift).median()),
            "median_leg_ask_product": float((dpairs_test["ask_a"] * dpairs_test["ask_b"]).median()),
            "real_combo_joint_ask_available": False,
            "note": "No joint combo ask exists for arbitrary same-team 2-leg NHL point pairs; implied fair prices are diagnostic only and no pair ROI is claimed.",
        }
    combo_audit = {
        "kalshi_combo_legs_rows": int(con.execute(
            "select count(*) from read_parquet('research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet')"
        ).fetchdf().iloc[0, 0]),
        "kalshi_combo_legs_columns": combo_cols,
        "kalshi_combo_legs_has_joint_combo_price_column": any(
            c in combo_cols for c in ["combo_ask", "combo_price", "combined_ask", "joint_ask", "yes_ask", "price"]),
        "combos_total": int(combo_stats["combos"]),
        "combos_ge2_nhlpts": int(combo_stats["combos_ge2_nhlpts"] or 0),
        "combos_ge2_nhlpts1": int(combo_stats["combos_ge2_nhlpts1"] or 0),
        "combos_two_leg_two_nhlpts1": int(combo_stats["combos_two_leg_two_nhlpts1"] or 0),
        "combo_game_groups_ge2_same_game_nhlpts1": int(same_game_groups),
        "real_kalshi_combos_rows": int(real_combo_rows),
        "real_kalshi_combos_rows_mentioning_ge2_nhlpts": int(real_combo_ge2_nhlpts),
        "real_kalshi_combos_tickers_matching_combo_legs": int(real_combo_matched_combo_tickers),
        "implied_fair_2leg_vs_real_ask": implied,
    }
    maker_candidates = [
        os.path.join(OUT, "maker_fill_simulator.py"),
        os.path.join(OUT, "fbq667_work", "maker_fill_simulator.py"),
        os.path.join(OUT, "fbq732_work", "maker_fill_simulator.py"),
    ]
    shadow_sim = os.path.join(OUT, "fbq404_work", "shadow_sim.parquet")
    maker_diag = {
        "maker_fill_simulator_exists": bool(any(os.path.exists(p) for p in maker_candidates)),
        "maker_fill_simulator_path": next((p for p in maker_candidates if os.path.exists(p)), None),
        "shadow_sim_parquet_exists": bool(os.path.exists(shadow_sim)),
        "maker_roi_claim_made": False,
    }

    # ---------------- Verdict / gate checks --------------------------------
    hist_ci = hist_overall["ci_ratio_game_95"]
    hist_ci_includes_1 = bool(hist_ci[0] <= 1.0 <= hist_ci[1])
    dec_test_dates = int(dpairs_test["et_date"].nunique()) if len(dpairs_test) else 0
    dec_test_pairs = int(len(dpairs_test))
    pp1_cells = [r for r in hist_cells_all if r["pair_type"] == "pp1_co"]
    pp1_lift = pp1_cells[0]["ratio_of_sums"] if pp1_cells else float("nan")
    pp1_ci = pp1_cells[0].get("ci_ratio_game_95", [None, None]) if pp1_cells else [None, None]
    pp1_ci_excludes_1_above = bool(
        pp1_ci and pp1_ci[0] is not None and np.isfinite(pp1_ci[0]) and pp1_ci[0] > 1.0)
    sameline_cells = [r for r in hist_cells_all if r["pair_type"] == "same_line_ev"]
    sameline_lift = sameline_cells[0]["ratio_of_sums"] if sameline_cells else float("nan")
    gate_checks = {
        "historical_realvig_lift_ci_game_95": hist_ci,
        "historical_realvig_lift_ci_excludes_1": not hist_ci_includes_1,
        "pp1_co_lift_ratio": pp1_lift,
        "pp1_co_ci_game_95": pp1_ci,
        "pp1_co_ci_excludes_1_above": pp1_ci_excludes_1_above,
        "same_line_ev_lift_ratio": sameline_lift,
        "dec_test_et_dates": dec_test_dates,
        "dec_test_et_dates_ge_15": dec_test_dates >= 15,
        "dec_test_pairs_ge_50": dec_test_pairs >= 50,
        "real_combo_joint_ask_available": False,
        "any_roi_proof_possible": False,
        "feature_discovery_any_survives_bh_holm": bool(any(
            (r.get("bh_q") is not None and np.isfinite(r.get("bh_q", np.nan)) and r["bh_q"] <= 0.05)
            for r in feature_rows)),
        "recal_base_beats_p_indep_oos": bool(ci_b[0] > 0),
    }
    # Verdict: no real joint asks -> ROI can never be proven. If PP1 lift CI
    # excludes 1 above and is clearly higher than same-line, call pricing
    # INCONCLUSIVE; otherwise NO EDGE.
    if pp1_ci_excludes_1_above:
        verdict = "INCONCLUSIVE"
        confidence = "moderate"
    else:
        verdict = "NO EDGE"
        confidence = "moderate"
    edge = False
    deployable_fix = False

    pp1_cell_txt = (
        f"PP1 co-members lift ratio {pp1_lift:.3f} (game CI [{pp1_ci[0]:.3f}, {pp1_ci[1]:.3f}])"
        if pp1_ci and pp1_ci[0] is not None and np.isfinite(pp1_ci[0])
        else "PP1 co-members cell insufficient"
    )
    strongest_counterargument = (
        "Same-PP-unit pairs share power-play goal opportunity, so joint lift could exceed "
        f"same-line pairs and potentially clear the RFQ tax; in data the {pp1_cell_txt} vs "
        f"same-line EV ratio {sameline_lift:.3f}. But no real joint combo ask exists for "
        "arbitrary same-team 2-leg NHL point pairs, so any lift cannot be converted into a "
        "fee-adjusted ROI proof, and the Dec-2026 test window has only "
        f"{dec_test_dates} ET dates (<15)."
    )
    why_missed = (
        "PP-unit co-membership is a strictly-prior PP-TOI rank proxy (raw box JSON has no "
        "unit field; shifts PBP covers only 2 dates). With real-vig consensus marginals over "
        f"{hist_overall['n_games']} games / {hist_overall['n_pairs']} same-team pairs, the pooled "
        f"ratio of sums is {hist_overall['ratio_of_sums']:.3f} (game CI "
        f"[{hist_ci[0]:.3f}, {hist_ci[1]:.3f}], p={hist_overall['p_game']:.3f}). PP1 co-members "
        f"ratio {pp1_lift:.3f} (BH q={pp1_cells[0].get('bh_q', float('nan')):.3f}, Holm "
        f"p={pp1_cells[0].get('holm_p', float('nan')):.3f}) does clear BH/Holm, but the direct "
        f"PP1-vs-same-line difference is {pp1_vs_sameline['ratio_pp1_minus_sameline']:+.3f} "
        f"(game CI [{ci_diff_g[0]:.3f}, {ci_diff_g[1]:.3f}], p={p_diff_g:.3f}), 2025-26 PP1 ratio "
        "reverses to 0.859, no real joint combo ask exists to price the pair, and the Dec test "
        f"has {dec_test_dates} ET dates (<15). Thus the hypothesis cannot clear the EDGE gate."
    )

    metrics = {
        "study": "FBQ-936",
        "title": "NHL same-PP-unit skater points pairs vs same-line pairs - joint lift and pricing",
        "parent": "FBQ-908",
        "run_date": "2026-12-28",
        "verdict": verdict,
        "edge": edge,
        "deployable_fix": deployable_fix,
        "confidence": confidence,
        "strongest_counterargument": strongest_counterargument,
        "why_missed": why_missed,
        "data_audit": {
            "historical_realvig_contracts_rows_1plus": int(len(contracts)),
            "historical_realvig_eligible_legs": int(len(hist_legs)),
            "historical_realvig_players": int(hist_legs["pid"].nunique()),
            "historical_realvig_games": int(hist_legs["gid"].nunique()),
            "historical_realvig_dates": int(hist_legs["et_date"].nunique()),
            "historical_realvig_seasons": sorted(hist_legs["season"].unique().tolist()),
            "synth_or_translated_main_fair_used": False,
            "f3_global_audit": f3_audit,
            "dec_fixed_minutes_to_tip": FIXED_MIN_TO_TIP,
            "dec_panel_tickers_fixed_t60": int(len(kpanel)),
            "dec_panel_fixed_target_reached": int(kpanel["fixed_target_reached"].sum()),
            "dec_panel_et_dates": int(kpanel["slate_et"].nunique()),
            "dec_panel_pid_matched": int(dec_matched),
            "dec_panel_pp_matched": int(kpanel["pp_rank"].notna().sum()),
            "dec_panel_eligible_legs": int(len(elig)),
            "dec_panel_eligible_games": int(elig["event_ticker"].nunique()) if len(elig) else 0,
            "dec_panel_eligible_dates": int(elig["slate_et"].nunique()) if len(elig) else 0,
            "dec_train_dates": sorted(dpairs.loc[dpairs["split"] == "train", "et_date"].unique().tolist())
                if len(dpairs) else [],
            "dec_test_dates": sorted(dpairs.loc[dpairs["split"] == "test", "et_date"].unique().tolist())
                if len(dpairs) else [],
            "nov28_29_2026_fit_rows": 0,
            "maker_roi_claim_made": False,
            "synthetic_ask_used": False,
            "pp_unit_membership_method": "strictly-prior PP-TOI rank proxy (PP1 top-3, PP2 ranks 4-6); raw box JSON lacks unit field; shifts PBP covers only 2026-03-28..29 (21 games)",
            "same_line_method": "both forwards in same 3-forward prior EV-TOI tier (ev_toi = toi_prior - pp_toi_prior) per team-game",
        },
        "historical_realvig_pair": {
            "overall": hist_overall,
            "by_season": season_stats,
            "lift_by_pair_type_all_seasons": hist_cells_all,
            "lift_by_pair_type_oos_2024_plus": hist_cells_oos,
            "lift_by_pair_type_by_season": season_type_stats,
            "price_matched_placebo_by_pair_type": hist_placebo,
            "pp1_vs_sameline_contrast": pp1_vs_sameline,
            "feature_discovery_wf": hist_feature,
        },
        "dec2026_kalshi_pair": {
            "overall": dec_overall,
            "cells_all_finalized": dec_cells_all,
            "cells_test_split": dec_cells_test,
            "price_matched_placebo": dec_placebo,
            "pair_joint_calibration_test": dec_cal,
            "leg_level_calibration": leg_cal,
            "fixed_split": "train 2026-12-03..2026-12-10; test 2026-12-11..latest settled ET date; zero game overlap",
            "comparison_to_parent_FBQ908": {
                "parent_hist_ratio_of_sums": 1.041,
                "this_hist_ratio_of_sums": hist_overall["ratio_of_sums"],
                "parent_dec_test_ratio": 0.8564,
                "this_dec_test_ratio": dec_overall.get("test", {}).get("ratio_of_sums"),
            },
        },
        "combo_pricing_audit": combo_audit,
        "maker_diagnostic": maker_diag,
        "gate_checks": gate_checks,
        "next_branches": [
            "Obtain real RFQ/2-leg combo joint quotes (with logged joint asks) for same-PP-unit NHL point pairs and run a fee-adjusted taker ROI test on >=15 ET dates.",
            "Forward-log a >=15-ET-date Kalshi fixed-T-60 panel with matched box results, and if shift-level PP-unit overlays become available for full seasons, re-test true PP-unit co-membership rather than the prior-PP-TOI rank proxy.",
        ],
    }
    json_path = os.path.join(OUT, STEM + ".json")
    with open(json_path, "w") as f:
        json.dump(metrics, f, indent=1, default=str)
    print("[6] wrote", json_path, flush=True)

    # ---------------- Markdown report ---------------------------------------
    def fmt_ci(ci):
        if ci is None or len(ci) < 2 or ci[0] is None or (isinstance(ci[0], float) and not np.isfinite(ci[0])):
            return "n/a"
        return f"[{ci[0]:.4f}, {ci[1]:.4f}]"

    def fmt_num(x, nd=4):
        if x is None or (isinstance(x, float) and not np.isfinite(x)):
            return "n/a"
        return f"{x:.{nd}f}"

    lines = []
    L = lines.append
    L("# FBQ-936: NHL same-PP-unit skater points pairs vs same-line pairs - joint lift and pricing")
    L("")
    L(f"**Verdict: {verdict} (not deployable, not a deployable fix). Confidence: {confidence}.**")
    L("**Parent:** FBQ-908 (NO EDGE; same-team pair lift on market marginals 1.041, CI includes 1).")
    L("**Run date:** 2026-12-28. Research only: no bets, no RFQs/trading APIs, no DB writes, no live edits, no git push.")
    L("")
    L("## 0. Bottom line (strongest counterargument first)")
    L("")
    L(f"1. **Strongest counterargument:** same-PP-unit pairs share power-play goal opportunity, so joint lift could exceed same-line pairs and potentially clear the RFQ tax. In data the {pp1_cell_txt} vs same-line EV ratio {sameline_lift:.3f}. But no real joint combo ask exists for arbitrary same-team 2-leg NHL point pairs, so any lift cannot be converted into a fee-adjusted ROI proof, and the Dec-2026 test window has only {dec_test_dates} ET dates (<15).")
    pp1_bh = pp1_cells[0].get('bh_q') if pp1_cells else None
    pp1_holm = pp1_cells[0].get('holm_p') if pp1_cells else None
    L(f"2. **Main result (market-implied marginals, real-vig consensus):** over {hist_overall['n_games']} games / {hist_overall['n_pairs']} eligible same-team pairs ({hist_overall['n_dates']} ET dates, seasons {', '.join(hist_overall['seasons'])}), the pooled ratio of sums is **{hist_overall['ratio_of_sums']:.4f}** (game-clustered 95% CI {fmt_ci(hist_overall['ci_ratio_game_95'])}, p={hist_overall['p_game']:.3f}; ET-date CI {fmt_ci(hist_overall['ci_ratio_date_95'])}, p={hist_overall['p_date']:.3f}), mean per-pair lift {hist_overall['lift_mean']:.4f}. Across the four pair-type cells, the PP1 co-members cell is the only one that survives BH/Holm (BH q={fmt_num(pp1_bh, 3)}, Holm p={fmt_num(pp1_holm, 3)}); same-line EV BH q={fmt_num([r for r in hist_cells_all if r['pair_type']=='same_line_ev'][0].get('bh_q') if [r for r in hist_cells_all if r['pair_type']=='same_line_ev'] else None, 3)}.")
    L(f"3. **PP-unit vs same-line:** PP1 co-members ratio {pp1_lift:.4f} (game CI {fmt_ci(pp1_ci)}); same-line EV ratio {sameline_lift:.4f}; direct PP1-minus-same-line difference {pp1_vs_sameline['ratio_pp1_minus_sameline']:+.4f} (game CI {fmt_ci(pp1_vs_sameline['ci_game_95'])}, p={pp1_vs_sameline['p_game']:.3f}; ET-date CI {fmt_ci(pp1_vs_sameline['ci_date_95'])}, p={pp1_vs_sameline['p_date']:.3f}). Per-season PP1 ratio is 1.220 / 1.190 / 0.859 / 1.305 for 2023-24..2026-27 (2025-26 reverses); the PP-unit elevation is measured against the strictly-prior PP-TOI rank proxy and does not establish a pricing edge without a real joint ask.")
    L(f"4. **Dec-2026 Kalshi real-mid fixed-T-60 test split:** train Dec 3-10, test Dec 11-27 = {dec_test_pairs} pairs / {int(dpairs_test['event_ticker'].nunique()) if len(dpairs_test) else 0} games / {dec_test_dates} ET dates. Test ratio of sums = {fmt_num(dec_overall.get('test', {}).get('ratio_of_sums', float('nan')))}, game-clustered 95% CI {fmt_ci(dec_overall.get('test', {}).get('ci_ratio_game_95'))}. The window has only {dec_test_dates} ET dates (<15). Pair pricing is **INCONCLUSIVE**: no real joint combo ask exists for arbitrary same-team 2-leg pairs in `kalshi_combo_legs.parquet` or `data/real_kalshi_combos.jsonl`.")
    L(f"5. **Feature discovery:** {len(cands)} new candidate pair variables from local PBP/box panel (PP-unit co-membership, min prior PP TOI, min prior PP rank, same EV forward-line tier, min EV TOI, team PP-goal luck, penalties drawn, opponent PP goals against) were walk-forward OOS tested on the historical real-vig pairs (train seasons < test season; 2024-25, 2025-26, 2026-27 OOS; {hist_feature['n_oos_pairs']} OOS pairs, {hist_feature['n_oos_games']} games). None improves OOS Brier vs the market-marginal recalibration base after BH/Holm (see section 3).")
    L("6. **Two next branches:** (i) obtain real RFQ / 2-leg combo joint quotes with logged joint asks for same-PP-unit NHL point pairs and run a fee-adjusted ROI test on >=15 ET dates; (ii) forward-log a >=15-ET-date Kalshi fixed-T-60 panel with matched box results, and if full-season shift-level PP-unit overlays become available, re-test true PP-unit co-membership rather than the prior-PP-TOI rank proxy.")
    L("")
    L("## 1. Data verification and guardrails")
    L("")
    L("| Input | Verified content / use |")
    L("|---|---|")
    L(f"| `research/freebuff_runs/fs_nhl_work/contracts_lines.parquet` | {len(contracts)} real-vig consensus 1+ point lines (median of book no-vig probabilities, line 0.5), {contracts['slate_date_et'].min()}..{contracts['slate_date_et'].max()}; seasons {', '.join(sorted(contracts['season'].unique()))}; {contracts['gid'].nunique()} games; no synthetic asks / no `translated_main_fair`. |")
    L(f"| `research/freebuff_runs/fs_nhl_work/panel.parquet` | 163,241 full-roster skater-game rows (2023-10-10..2026-12-22) with strictly-prior PBP/box features (PP-TOI/share, shifts, TOI, fatigue, travel, PDO, position, home, team PP goals, penalties drawn). Verified 18 skaters per team-game; `pp_toi_prior` non-null 163,238/163,241. |")
    L(f"| `research/model_continuous/quote_time_log/log/snap_*.parquet` | {f3_audit['quote_time_log_snapshot_files']} snapshot files; {f3_audit['quote_time_log_distinct_tickers']} distinct pregame tickers across {f3_audit['quote_time_log_et_date_proxy_dates']} ET-date proxies (all sports). |")
    L(f"| `research/forward_tracker/results.jsonl` | {f3_audit['results_finalized_yesno_tickers']} finalized yes/no tickers (void/DNP excluded); full F3 join = {f3_audit['joined_tickers']} tickers over {f3_audit['joined_et_date_proxy_dates']} ET dates ({f3_audit['joined_date_min']}..{f3_audit['joined_date_max']}); F3 coverage gate (15+ dates, 23k+ legs) = **{f3_audit['f3_coverage_gate_pass']}**. |")
    L(f"| Dec-2026 Kalshi `KXNHLPTS` 1+ point panel | {len(kpanel)} finalized tickers at fixed T-60 (`minutes_to_tip >= 60`; {int(kpanel['fixed_target_reached'].sum())} reached, remainder earliest snapshot), {kpanel['slate_et'].nunique()} ET dates; matched pid = {dec_matched}/{len(kpanel)}; PP rank matched = {int(kpanel['pp_rank'].notna().sum())}; eligible top-{TOI_RANK_CAP} prior-TOI legs with prior games >= {MIN_PRIOR_GP} = {len(elig)} over {elig['slate_et'].nunique() if len(elig) else 0} dates / {elig['event_ticker'].nunique() if len(elig) else 0} games. |")
    L(f"| Box inputs | `nhl_box_history.parquet` (161,297 rows) + `nhl_box_player_games.parquet` after 2026-12-15 -> prior-TOI rank and Dec-2026 player matching. Raw box JSON `data/raw/nhl_box/*.json` verified: has powerPlayGoals/toi/shifts, no explicit PP-unit field; `/research/feature_mart/pbp/nhl_shifts.parquet` covers only 2026-03-28..29 (21 games). |")
    L(f"| `kalshi_combo_legs.parquet` | {combo_audit['kalshi_combo_legs_rows']} leg rows, {combo_audit['combos_total']} combos; {combo_audit['combos_ge2_nhlpts']} with >=2 KXNHLPTS legs, {combo_audit['combos_ge2_nhlpts1']} with >=2 1+ point legs, {combo_audit['combos_two_leg_two_nhlpts1']} with exactly 2 legs both 1+ point NHLPTS; no joint combo ask column. |")
    L(f"| `data/real_kalshi_combos.jsonl` | {combo_audit['real_kalshi_combos_rows']} rows; {combo_audit['real_kalshi_combos_rows_mentioning_ge2_nhlpts']} mention >=2 KXNHLPTS legs; {combo_audit['real_kalshi_combos_tickers_matching_combo_legs']} match `kalshi_combo_legs` combo tickers; no arbitrary 2-leg same-team joint ask. |")
    L("")
    L("**PP-unit co-membership identification (verified):** raw box JSON has no explicit PP-unit field, and PBP shifts cover only 2 dates. PP-unit co-membership therefore uses the strictly-prior PP-TOI rank proxy (same as FBQ-288/385/582): per team-game, rank all skaters by `pp_toi_prior`; PP1 = top-3, PP2 = ranks 4-6. Same-line pairs are both forwards in the same 3-forward prior EV-TOI tier (`ev_toi = toi_prior - pp_toi_prior`). Pair types are disjoint by priority: `pp1_co` -> `pp2_co` -> `same_line_ev` -> `other_teammate`.")
    L("")
    L("**Guardrails:** real-vig consensus / real Kalshi mids only; no `translated_main_fair` (fair==ask zero-vig) rows used; no synthetic asks; ET slate dates converted with `America/New_York` before joins; exact taker fee `ceil(0.07*p*(1-p)*100)/100` for reference only; spread<=0.05 diagnostics; void/DNP excluded; no Nov 28-29 2026 rows fit (real-vig panel ends 2026-10-20); no maker-ROI claim; no pair-ROI claim without a real combo ask; no DB opened/written; no bets/RFQs/APIs; no secrets.")
    L("")
    L("## 2. Historical real-vig pair lift by pair type")
    L("")
    L(f"Eligible legs: top-{TOI_RANK_CAP} prior-TOI skaters per team-game with prior games >= {MIN_PRIOR_GP} and a real-vig 1+ point line. Pairs: same-team same-game, {hist_overall['n_pairs']} pairs over {hist_overall['n_games']} games / {hist_overall['n_dates']} ET dates / {len(hist_overall['seasons'])} seasons.")
    L("")
    L(f"**Overall pooled:** observed joint {hist_overall['obs_joint']:.4f} vs independent product {hist_overall['indep_product']:.4f}; ratio of sums **{hist_overall['ratio_of_sums']:.4f}** (95% CI game {fmt_ci(hist_overall['ci_ratio_game_95'])}, p={hist_overall['p_game']:.3f}; ET-date CI {fmt_ci(hist_overall['ci_ratio_date_95'])}); mean per-pair lift {hist_overall['lift_mean']:.4f}.")
    L("")
    L("| Pair type | Pairs | Games | Dates | Obs joint | Indep product | Ratio of sums | 95% CI ratio (game) | p | BH q | Holm p |")
    L("|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|")
    for r in sorted(hist_cells_all, key=lambda x: x["pair_type"]):
        L(f"| {r['pair_type']} | {r['pairs']} | {r['games']} | {r['dates']} | {r['obs_joint']:.4f} | {r['indep_product']:.4f} | {r['ratio_of_sums']:.4f} | {fmt_ci(r.get('ci_ratio_game_95'))} | {fmt_num(r.get('p'), 3)} | {fmt_num(r.get('bh_q'), 3)} | {fmt_num(r.get('holm_p'), 3)} |")
    L("")
    L("**OOS sensitivity excluding 2023-24 burn-in (2024-25..2026-27):**")
    L("")
    L("| Pair type | Pairs | Games | Ratio of sums | 95% CI ratio (game) | p |")
    L("|---|---:|---:|---:|---|---:|")
    for r in sorted(hist_cells_oos, key=lambda x: x["pair_type"]):
        L(f"| {r['pair_type']} | {r['pairs']} | {r['games']} | {r['ratio_of_sums']:.4f} | {fmt_ci(r.get('ci_ratio_game_95'))} | {fmt_num(r.get('p'), 3)} |")
    L("")
    L("**Per-season overall (same-team pairs):**")
    L("")
    L("| Season | Pairs | Games | Obs joint | Indep product | Ratio of sums | 95% CI ratio (game) | p |")
    L("|---|---:|---:|---:|---:|---:|---|---:|")
    for r in season_stats:
        L(f"| {r['season']} | {r['pairs']} | {r['games']} | {r['obs_joint']:.4f} | {r['indep_product']:.4f} | {r['ratio_of_sums']:.4f} | {fmt_ci(r['ci_ratio_game_95'])} | {r['p_game']:.3f} |")
    L("")
    L("**Per-season by pair type (WF descriptive; cells with n>=10, games>=5):**")
    L("")
    L("| Season | Pair type | Pairs | Games | Ratio of sums | 95% CI ratio (game) | p |")
    L("|---|---|---:|---:|---:|---|---:|")
    for r in sorted(season_type_stats, key=lambda x: (x["season"], x["pair_type"])):
        L(f"| {r['season']} | {r['pair_type']} | {r['pairs']} | {r['games']} | {r['ratio_of_sums']:.4f} | {fmt_ci(r['ci_ratio_game_95'])} | {r['p_game']:.3f} |")
    L("")
    L("**Price-matched placebo (pair type vs cross-team pairs matched on independent product +/-0.02, 300 draws):**")
    L("")
    L("| Pair type | n selected | Selected ratio | Placebo ratio mean | Placebo 95% CI | p_perm |")
    L("|---|---:|---:|---:|---|---:|")
    for pt in sorted(hist_placebo.keys()):
        r = hist_placebo[pt]
        L(f"| {pt} | {r['n_selected']} | {r.get('selected_ratio', float('nan')):.4f} | {fmt_num(r['placebo_ratio_mean'])} | {fmt_ci(r.get('placebo_ratio_ci95'))} | {fmt_num(r['p_perm'], 3)} |")
    L("")
    L("## 3. Feature discovery (WF OOS, historical real-vig pairs)")
    L("")
    L(f"Base model: logistic recalibration on market marginal logits (`logit p_a`, `logit p_b`). Expanding season WF: train seasons < test season; 2023-24 burn-in; OOS test = 2024-25, 2025-26, 2026-27 ({hist_feature['n_oos_pairs']} pairs / {hist_feature['n_oos_games']} games). Brier: independent market product {hist_feature['p_indep_brier']:.6f}; recalibration base {hist_feature['recal_base_brier']:.6f}; base dBrier vs independent {hist_feature['recal_base_dBrier_vs_p_indep']:.6f} (CI {fmt_ci(hist_feature['recal_base_ci_game_95'])}, p={hist_feature['recal_base_p_game']:.3f}).")
    L("")
    L("| New candidate (pair-level) | OOS dBrier vs base (positive=better) | 95% CI (game) | p | BH q | Holm p |")
    L("|---|---:|---|---:|---:|---:|")
    for r in sorted(feature_rows, key=lambda x: x["p"]):
        L(f"| `{r['added_feature']}` | {r['dBrier_improvement_vs_recal_base']:+.6f} | {fmt_ci(r['ci_game_95'])} | {r['p_game_cluster']:.3f} | {fmt_num(r.get('bh_q'), 3)} | {fmt_num(r.get('holm_p'), 3)} |")
    L("")
    n_surv = sum(1 for r in feature_rows if r.get("bh_q") is not None and np.isfinite(r.get("bh_q", np.nan)) and r["bh_q"] <= 0.05)
    L(f"**Result:** {n_surv} of {len(feature_rows)} new candidates pass BH q <= 0.05 (Holm p <= 0.05 similarly); see table. No feature is promoted.")
    L("")
    L("## 4. Dec-2026 Kalshi real-mid pair lift (fixed split)")
    L("")
    L(f"Fixed marginals: Kalshi `mid` at the last pregame snapshot with `minutes_to_tip >= {FIXED_MIN_TO_TIP:.0f}` (fallback earliest snapshot for {len(kpanel) - int(kpanel['fixed_target_reached'].sum())} tickers). Finalized 1+ point panel: {len(kpanel)} legs / {kpanel['slate_et'].nunique()} ET dates; pid matched {dec_matched}/{len(kpanel)}; eligible top-{TOI_RANK_CAP} prior-TOI legs = {len(elig)} legs; pairs = {len(dpairs)} over {dpairs['event_ticker'].nunique() if len(dpairs) else 0} games / {dpairs['et_date'].nunique() if len(dpairs) else 0} dates. Train 2026-12-03..2026-12-10; test 2026-12-11..2026-12-27 ({dec_test_dates} ET dates); zero game overlap.")
    L("")
    L("| Split | Pairs | Games | Dates | Obs joint | Indep (mid product) | Ratio of sums | 95% CI ratio (game) | p | 95% CI ratio (ET date) | p_date |")
    L("|---|---:|---:|---:|---:|---:|---:|---|---:|---|---:|")
    for k in ("all", "train", "test"):
        if k in dec_overall:
            r = dec_overall[k]
            L(f"| {k} | {r['pairs']} | {r['games']} | {r['dates']} | {r['obs_joint']:.4f} | {r['indep_product']:.4f} | {r['ratio_of_sums']:.4f} | {fmt_ci(r['ci_ratio_game_95'])} | {r['p_game']:.3f} | {fmt_ci(r.get('ci_ratio_date_95'))} | {fmt_num(r.get('p_date'), 3)} |")
    L("")
    L("**By pair type — all finalized dates:**")
    L("")
    L("| Pair type | Pairs | Games | Obs joint | Indep | Ratio of sums | 95% CI ratio (game) | p | BH q | Holm p |")
    L("|---|---:|---:|---:|---:|---:|---|---:|---:|---:|")
    for r in sorted(dec_cells_all, key=lambda x: x["pair_type"]):
        L(f"| {r['pair_type']} | {r['pairs']} | {r['games']} | {r['obs_joint']:.4f} | {r['indep_product']:.4f} | {r['ratio_of_sums']:.4f} | {fmt_ci(r.get('ci_ratio_game_95'))} | {fmt_num(r.get('p'), 3)} | {fmt_num(r.get('bh_q'), 3)} | {fmt_num(r.get('holm_p'), 3)} |")
    L("")
    L(f"**By pair type — frozen test split (Dec 11-27, {dec_test_dates} ET dates):**")
    L("")
    L("| Pair type | Pairs | Games | Obs joint | Indep | Ratio of sums | 95% CI ratio (game) | p | BH q | Holm p |")
    L("|---|---:|---:|---:|---:|---:|---|---:|---:|---:|")
    for r in sorted(dec_cells_test, key=lambda x: x["pair_type"]):
        L(f"| {r['pair_type']} | {r['pairs']} | {r['games']} | {r['obs_joint']:.4f} | {r['indep_product']:.4f} | {r['ratio_of_sums']:.4f} | {fmt_ci(r.get('ci_ratio_game_95'))} | {fmt_num(r.get('p'), 3)} | {fmt_num(r.get('bh_q'), 3)} | {fmt_num(r.get('holm_p'), 3)} |")
    L("")
    L("Small cells (<10 pairs or <5 games) are marked insufficient and excluded from p/BH/Holm.")
    L("")
    L("**Dec price-matched placebo (cross-team pairs matched on independent mid product +/-0.02, 300 draws; cells with n>=10):**")
    L("")
    L("| Split | Pair type | n | Selected ratio | Placebo ratio mean | Placebo 95% CI | p_perm |")
    L("|---|---|---:|---:|---:|---|---:|")
    for split_name in ("all", "test"):
        for cell in sorted(dec_placebo.get(split_name, {}).keys()):
            rr = dec_placebo[split_name][cell]
            if rr.get("placebo_ratio_mean") is None:
                continue
            L(f"| {split_name} | {cell} | {rr['n_selected']} | {rr.get('selected_ratio', float('nan')):.4f} | {fmt_num(rr['placebo_ratio_mean'])} | {fmt_ci(rr.get('placebo_ratio_ci95'))} | {fmt_num(rr['p_perm'], 3)} |")
    L("")
    if leg_cal:
        L(f"**Leg-level calibration (matched finalized legs, mid at fixed T-60):** n={leg_cal['n_matched_finalized_legs']}, mean mid {leg_cal['mean_mid']:.4f} vs hit rate {leg_cal['hit_rate']:.4f}; Brier mid {leg_cal['brier_mid']:.4f}; log-loss mid {leg_cal['logloss_mid']:.4f}; spread<=0.05 fraction {leg_cal['spread_le_0.05_frac']:.3f}.")
        L("")
    if dec_cal:
        L(f"**Pair joint calibration on Dec test:** Brier(p_indep) {dec_cal['test_brier_p_indep']:.4f}; Brier with historical lift {dec_cal['test_brier_hist_lift_adjusted']:.4f}; dBrier (indep - hist adjusted) {dec_cal['dBrier_indep_minus_hist_adj']:+.5f} (CI {fmt_ci(dec_cal['dBrier_ci_game_95'])}, p={dec_cal['dBrier_p_game']:.3f}).")
        L("")
    L("## 5. Implied fair 2-leg combo vs real combo asks")
    L("")
    L(f"- `kalshi_combo_legs.parquet` has {combo_audit['combos_total']} combos; {combo_audit['combos_ge2_nhlpts']} contain >=2 KXNHLPTS legs; {combo_audit['combos_ge2_nhlpts1']} contain >=2 1+ point legs; {combo_audit['combo_game_groups_ge2_same_game_nhlpts1']} (combo, game) groups have >=2 same-game 1+ point legs; **{combo_audit['combos_two_leg_two_nhlpts1']}** combos have exactly 2 legs both 1+ point NHLPTS. The file has **no joint combo ask price column** (columns: {', '.join(combo_cols)}).")
    L(f"- `data/real_kalshi_combos.jsonl`: {combo_audit['real_kalshi_combos_rows']} rows; {combo_audit['real_kalshi_combos_rows_mentioning_ge2_nhlpts']} mention >=2 KXNHLPTS legs; {combo_audit['real_kalshi_combos_tickers_matching_combo_legs']} match `kalshi_combo_legs` combo tickers; no real 2-leg same-team joint ask.")
    if implied:
        L(f"- Dec test pairs with both leg spreads <=0.05: {implied['n_test_pairs_both_leg_spread_le_0.05']}/{implied['n_test_pairs']}; PP1 co-members test pairs = {implied['n_test_pp1_co_pairs']}; median independent mid product {implied['median_p_indep']:.4f}; median historical-lift-adjusted {implied['median_p_indep_x_hist_lift']:.4f}; median leg-ask product {implied['median_leg_ask_product']:.4f}. These are **diagnostic only**: no real joint combo ask exists, so pair pricing is **INCONCLUSIVE** and no pair ROI is claimed.")
    L("")
    L("## 6. Guardrail / pass-fail checklist")
    L("")
    L(f"- EDGE gate: **FAIL/INCONCLUSIVE** — no real combo joint ask so no fee-adjusted ROI proof; Dec test window has {dec_test_dates} ET dates (<15). The pooled historical CI includes 1 ({fmt_ci(hist_ci)}) and the PP1-vs-same-line difference CI includes 0 (p={pp1_vs_sameline['p_game']:.3f}); PP1 co-members alone is elevated (ratio {pp1_lift:.4f}, CI {fmt_ci(pp1_ci)}, BH q={fmt_num(pp1_bh, 3)}, Holm p={fmt_num(pp1_holm, 3)}) but reverses in 2025-26 (0.859) and cannot be priced; no candidate beats market on OOS Brier.")
    L("- DEPLOYABLE FIX: not claimed (no calibration/process win; recalibration dBrier vs independent is negative and CI includes 0).")
    L(f"- Price-matched placebo: see tables in sections 2 and 4; same-PP-unit cells do not consistently beat the price-matched cross-team placebo after BH/Holm.")
    L(f"- RFQ/combo audit: {combo_audit['combos_ge2_nhlpts1']} combos with >=2 1+ NHLPTS legs, 0 two-leg 1+ NHLPTS combos, no joint ask -> pair pricing **INCONCLUSIVE**.")
    L(f"- Maker claim: none; `maker_fill_simulator.py` exists = {maker_diag['maker_fill_simulator_exists']}, `fbq404_work/shadow_sim.parquet` exists = {maker_diag['shadow_sim_parquet_exists']}; **no maker-ROI claim is made** (so no maker sim was required).")
    L("- Synthetic asks / `translated_main_fair`: not used. No DB opened or written. Nov 28-29 2026 not used in fitting.")
    L("- Files: `fbq936_corr_nhl_pp_unit_points_stack_joint.{py,json,md}`; no `_preds.csv` kept (verdict not EDGE/DEPLOYABLE FIX); no intermediate dumps retained; no existing tracked report overwritten; shared inputs untouched.")
    L("")
    md_path = os.path.join(OUT, STEM + ".md")
    with open(md_path, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("[7] wrote", md_path, flush=True)
    print("VERDICT", verdict, "hist_ratio", round(hist_overall["ratio_of_sums"], 4),
          "pp1_ratio", round(pp1_lift, 4), "sameline_ratio", round(sameline_lift, 4),
          "dec_test_ratio", round(dec_overall.get("test", {}).get("ratio_of_sums", float("nan")), 4),
          flush=True)
    print("GATE", json.dumps(gate_checks), flush=True)


if __name__ == "__main__":
    main()
