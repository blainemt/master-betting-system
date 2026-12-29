#!/usr/bin/env python3
"""FBQ-320: Pre-registered low-multiplicity audit of NHL same-team high-usage
Points-NO stacks (K=2, K=3) x game regimes (all, road underdog, low total /
tight defensive matchup). Research only.

Read-only inputs:
  research/freebuff_runs/fs_nhl_contracts_features.parquet
  research/freebuff_runs/fs_nhl_dataset.parquet
  research/freebuff_runs/rfq_fills.csv (derived from data/real_kalshi_combos.jsonl)
  data/real_kalshi_combos.jsonl (read-only verification)
No SQLite opened, no bets/APIs/secrets/live processes, no git push.
Outputs only inside research/freebuff_runs/.
"""
from __future__ import annotations

import itertools
import json
import math
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
PROJ = HERE.parent.parent
STUDY = "FBQ-320"
PREFIX = "fbq320_nhl_focused_preregistered_same_team_points_no_shutout_stacks"
CONTRACTS = HERE / "fs_nhl_contracts_features.parquet"
DATASET = HERE / "fs_nhl_dataset.parquet"
RFQ_CSV = HERE / "rfq_fills.csv"
COMBOS = PROJ / "data" / "real_kalshi_combos.jsonl"
EVAL_DIR = HERE / "fbq320_work" / "eval"
REPORT = HERE / f"{PREFIX}.md"
OUT_JSON = HERE / f"{PREFIX}.json"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN = HERE / "frozen_evaluator.py"

SEED = 3202026
B = 1000
TAKER = 0.07
MAKER = 0.0175
MIN_N_GATE = 50
NOV_EXCL = ["2026-11-28", "2026-11-29"]
H_GRID = [0.85, 0.90, 0.9660, 0.9825]
H_PRIMARY = {2: 0.9825, 3: 0.9660}
FOLDS = [
    {"fold": "F1", "train": ["2023-24"], "test": "2024-25", "primary": True},
    {"fold": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26", "primary": True},
    {"fold": "F3", "train": ["2023-24", "2024-25", "2025-26"], "test": "2026-27", "primary": False},
]
LINES = [("primary", 0.5), ("stability", 1.5)]
REGIMES = [
    ("all", "All games"),
    ("road_underdog", "Road underdog: away team and home-win close_p_ml > 0.5"),
    ("low_total_tight", "Low implied total / tight defensive matchup: close_tot <= 5.5"),
]
T0 = time.time()


def log(msg):
    print(f"[{time.time()-T0:6.1f}s] {msg}", flush=True)


def safe_float(x):
    if x is None:
        return None
    try:
        v = float(x)
    except Exception:
        return None
    return v if math.isfinite(v) else None


def kalshi_fee(p, rate):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return safe_float(o)
    if isinstance(o, float):
        return safe_float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def bh_holm(tests):
    p = np.array([t["p"] if t.get("p") is not None else np.nan for t in tests], dtype=float)
    ok = np.isfinite(p)
    m = int(ok.sum())
    bh = np.full(len(p), np.nan)
    holm = np.full(len(p), np.nan)
    if m == 0:
        return 0, 0, 0, None, None
    idx = np.where(ok)[0]
    order = idx[np.argsort(p[idx], kind="mergesort")]
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * m / rank)
        bh[i] = min(1.0, val)
        prev = val
    prev = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, p[i] * (m - rank))
        holm[i] = max(prev, val)
        prev = holm[i]
    for i, t in enumerate(tests):
        if np.isfinite(bh[i]):
            t["bh_q"] = float(bh[i])
            t["holm_p"] = float(holm[i])
    return (m, int(np.sum(bh <= 0.05)), int(np.sum(holm <= 0.05)),
            float(np.nanmin(bh)) if m else None, float(np.nanmin(holm)) if m else None)


# ---------------------------------------------------------------------------
# Data loading and stack construction
# ---------------------------------------------------------------------------
def load_team_points():
    """Load Points contract rows for lines 0.5 and 1.5 and attach team, game
    regime fields, prior rolling TOI rank (top-3 high-usage), and team goals."""
    need = ["gid", "pid", "stat", "line", "date", "season", "y", "market_p",
            "over_decimal", "under_decimal", "toi_prior", "pp_share_prior",
            "pp_unit_prior", "home", "close_p_ml", "close_tot"]
    c = pd.read_parquet(CONTRACTS, columns=need)
    c = c[c["stat"].astype(str).str.lower().str.strip() == "points"].copy()
    c = c[c["line"].isin([0.5, 1.5])].copy()
    c["date"] = pd.to_datetime(c["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    c["season"] = c["season"].astype(str)
    c = c[~c.date.isin(NOV_EXCL)].copy()
    for col in ["line", "y", "market_p", "over_decimal", "under_decimal", "toi_prior",
                "pp_share_prior", "pp_unit_prior", "home", "close_p_ml", "close_tot"]:
        c[col] = pd.to_numeric(c[col], errors="coerce")
    c = c.dropna(subset=["gid", "pid", "date", "season", "y", "market_p", "under_decimal",
                         "toi_prior", "home", "close_p_ml", "close_tot"])
    c["y_yes"] = c.y.clip(0, 1).astype(int)
    c["y_no"] = 1 - c.y_yes
    c["market_p"] = c.market_p.clip(0.01, 0.99)
    c["m_no"] = (1.0 - c.market_p).clip(0.01, 0.99)
    c["ask_no"] = (1.0 / c.under_decimal.where(c.under_decimal > 1.0)).clip(0.01, 0.99)

    # Team and opponent mapping from the verified skater dataset.
    roster = pd.read_parquet(DATASET, columns=["gid", "pid", "team", "opp"])
    roster = roster.rename(columns={"team": "team_ds", "opp": "opp_ds"}).drop_duplicates(["gid", "pid"])
    c = c.merge(roster, on=["gid", "pid"], how="left", validate="many_to_one")
    c = c.dropna(subset=["team_ds"]).rename(columns={"team_ds": "team", "opp_ds": "opp"})

    # Team goals in each game (sum of skater goals) -> team shutout indicator.
    d = pd.read_parquet(DATASET, columns=["gid", "team", "y_goals"])
    tg = d.groupby(["gid", "team"], sort=False)["y_goals"].sum().rename("team_goals").reset_index()
    c = c.merge(tg, on=["gid", "team"], how="left", validate="many_to_one")
    c["team_goals"] = c.team_goals.fillna(-1)
    c["team_shutout"] = (c.team_goals == 0).astype(int)

    # Top-3 rolling-prior-TOI players per (line, gid, team). `toi_prior` is the
    # strictly-prior rolling TOI (t < d). Tie-break by pid for determinism.
    c = c.sort_values(["line", "gid", "team", "toi_prior", "pid"],
                      ascending=[True, True, True, False, True], kind="mergesort")
    c["usage_rank"] = c.groupby(["line", "gid", "team"]).cumcount() + 1
    c["n_contracts_teamgame"] = c.groupby(["line", "gid", "team"])["pid"].transform("size")
    c["reg_all"] = True
    # close_p_ml is the game's home-team close win probability; road underdog =
    # away team (home == 0) facing a home favorite (close_p_ml > 0.5).
    c["reg_road_underdog"] = (c.home == 0) & (c.close_p_ml > 0.5)
    # Lowest closing total line = low implied total / tight defensive matchup.
    c["reg_low_total_tight"] = (c.close_tot <= 5.5)
    return c


def build_stacks(c, line, k):
    """Build same-team Points-NO stacks from top-3 prior-TOI players per team-game."""
    s = c[(c.line == line) & (c.usage_rank <= 3)].copy()
    rows = []
    for (gid, team), g in s.groupby(["gid", "team"], sort=False):
        if len(g) < 3:
            continue  # pre-registered top-3 usage requires 3 available players
        g = g.sort_values(["usage_rank", "pid"], kind="mergesort").reset_index(drop=True)
        for comb in itertools.combinations(range(3), k):
            r = g.iloc[list(comb)]
            rec = {
                "gid": gid, "date": r.date.iloc[0], "season": r.season.iloc[0],
                "line": float(line), "k": int(k), "team": team,
                "home": int(r.home.iloc[0]), "close_p_ml": float(r.close_p_ml.iloc[0]),
                "close_tot": float(r.close_tot.iloc[0]),
                "team_goals": float(r.team_goals.iloc[0]),
                "team_shutout": int(r.team_shutout.iloc[0]),
                "reg_all": True,
                "reg_road_underdog": bool(r.reg_road_underdog.iloc[0]),
                "reg_low_total_tight": bool(r.reg_low_total_tight.iloc[0]),
            }
            y_j = 1
            prod_ask = 1.0
            prod_m_row = 1.0
            for j, letter in enumerate("abc"[:k]):
                rec[f"y_{letter}"] = int(r.y_no.iloc[j])
                rec[f"m_{letter}"] = float(r.m_no.iloc[j])
                rec[f"ask_{letter}"] = float(r.ask_no.iloc[j])
                rec[f"pid_{letter}"] = str(r.pid.iloc[j])
                y_j *= int(r.y_no.iloc[j])
                prod_ask *= float(r.ask_no.iloc[j])
                prod_m_row *= float(r.m_no.iloc[j])
            rec["y_joint"] = int(y_j)
            rec["prod_ask"] = float(prod_ask)
            rec["prod_m_row"] = float(prod_m_row)
            rows.append(rec)
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows)


def load_rfq_haircut():
    out = {"source": "rfq_fills.csv derived from data/real_kalshi_combos.jsonl",
           "excluded_dates": NOV_EXCL}
    rf = pd.read_csv(RFQ_CSV)
    rf = rf[~rf.slate_date.astype(str).isin(NOV_EXCL)].copy()
    if "credible" in rf:
        rf = rf[rf.credible == True]  # noqa: E712
    rf["ff"] = pd.to_numeric(rf.fill_fair_a, errors="coerce")
    rf = rf[np.isfinite(rf.ff) & (rf.ff > 0)]
    rf["n_legs"] = pd.to_numeric(rf.n_legs, errors="coerce")
    out["n_valid_fills"] = int(len(rf))
    k2 = rf[rf.n_legs == 2]
    k34 = rf[(rf.n_legs >= 2) & (rf.n_legs <= 4)]
    k10 = rf[rf.n_legs <= 10]
    out["k2_exact"] = {"n": int(len(k2)), "median_fill_fair_a": safe_float(k2.ff.median()) if len(k2) else None}
    out["k2_k4_nearest"] = {"n": int(len(k34)), "median_fill_fair_a": safe_float(k34.ff.median()) if len(k34) else None}
    out["le10_standard"] = {"n": int(len(k10)), "median_fill_fair_a": safe_float(k10.ff.median()) if len(k10) else None}
    out["H2"] = out["k2_exact"]["median_fill_fair_a"]
    out["H3"] = out["k2_k4_nearest"]["median_fill_fair_a"]
    out["grid_H_used_primary"] = {"K2": H_PRIMARY[2], "K3": H_PRIMARY[3]}
    # Direct read-only verification against real_kalshi_combos.jsonl
    cnt, direct = {}, []
    with open(COMBOS) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            nl = o.get("n_legs")
            if isinstance(nl, (int, float)) and int(nl) in (2, 3):
                cnt[int(nl)] = cnt.get(int(nl), 0) + 1
                if int(nl) in (2, 3) and o.get("fill_yes_price") and o.get("posted_mult"):
                    direct.append({"slate_date": o.get("slate_date"), "n_legs": int(nl),
                                   "fill_yes_price": safe_float(o.get("fill_yes_price")),
                                   "posted_mult": safe_float(o.get("posted_mult")),
                                   "prefee_fair_ratio": safe_float((1.0 / float(o["fill_yes_price"])) / float(o["posted_mult"]))})
    out["combos_jsonl_n_legs_counts_2_3"] = cnt
    out["combos_jsonl_direct_fills_2_3"] = direct
    return out


# ---------------------------------------------------------------------------
# Metrics, exact h_crit, cluster bootstrap
# ---------------------------------------------------------------------------
def h_crit_pre(prod_ask, y):
    sy = float(np.sum(y))
    if sy <= 0:
        return None
    return float(np.sum(prod_ask) / sy)


def h_crit_post_fee(prod_ask, y, rate):
    sy = float(np.sum(y))
    if sy <= 0:
        return None

    def f(H):
        cp = np.clip(prod_ask / H, 0.01, 0.99)
        cost = cp + kalshi_fee(cp, rate)
        return float(np.sum(cost) - sy)

    lo, hi = 0.01, 5.0
    if f(lo) <= 0:
        return lo
    if f(hi) > 0:
        return None
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if f(mid) > 0:
            lo = mid
        else:
            hi = mid
    return float(0.5 * (lo + hi))


def _cluster_draws(df, cols, cluster_col, B, seed):
    """Return (draws dict col->array(B), k_clusters) using cluster-sum bootstrapping."""
    if len(df) == 0:
        return None, 0
    gb = df.groupby(cluster_col, sort=False)
    agg = gb[cols].sum()
    if len(agg) < 2:
        return None, int(len(agg))
    k = len(agg)
    vals = agg.to_numpy(dtype=float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(B, k))
    draws = {}
    for j, c in enumerate(cols):
        colvals = vals[:, j]
        draws[c] = colvals[idx].sum(axis=1)
    return draws, k


def evaluate(df, k, line, fold, cell_id, tests):
    if df is None or len(df) == 0:
        return {"n": 0, "below_min_n_gate": True}
    n = int(len(df))
    y = df.y_joint.to_numpy(dtype=float)
    letters = "abc"[:k]
    ms = [df[f"m_{c}"].to_numpy(dtype=float) for c in letters]
    asks = [df[f"ask_{c}"].to_numpy(dtype=float) for c in letters]
    prod_ask = np.prod(np.vstack(asks), axis=0)
    prod_m_row = np.prod(np.vstack(ms), axis=0)
    prod_mean_m = float(np.prod([m.mean() for m in ms]))
    joint_rate = float(y.mean())
    lift = joint_rate / prod_mean_m if prod_mean_m > 0 else float("nan")
    phis = []
    for i, j in itertools.combinations(range(k), 2):
        ya = df[f"y_{letters[i]}"].to_numpy(float)
        yb = df[f"y_{letters[j]}"].to_numpy(float)
        pa, pb = ya.mean(), yb.mean()
        den = math.sqrt(max(pa * (1 - pa) * pb * (1 - pb), 1e-12))
        phis.append((float((ya * yb).mean()) - pa * pb) / den)
    phi = float(np.mean(phis))
    h_pre = h_crit_pre(prod_ask, y)
    h_t = h_crit_post_fee(prod_ask, y, TAKER)
    h_m = h_crit_post_fee(prod_ask, y, MAKER)

    roi_grid = {}
    cost_cols = {}
    for H in H_GRID:
        combo_p = np.clip(prod_ask / H, 0.01, 0.99)
        fee_t = kalshi_fee(combo_p, TAKER)
        fee_m = kalshi_fee(combo_p, MAKER)
        ct = combo_p + fee_t
        cm = combo_p + fee_m
        cost_cols[H] = (ct, cm, combo_p)
        roi_grid[str(H)] = {
            "taker": safe_float((y.sum() - ct.sum()) / ct.sum()),
            "maker": safe_float((y.sum() - cm.sum()) / cm.sum()),
            "pre_fee": safe_float((y.sum() - combo_p.sum()) / combo_p.sum()),
        }

    # --- Bootstrap values ---
    base = pd.DataFrame({
        "y": y, "m_a": ms[0], "m_b": ms[1],
        "team_shutout": df.team_shutout.to_numpy(float),
    })
    if k == 3:
        base["m_c"] = ms[2]
    val_cols = ["y", "m_a", "m_b"] + (["m_c"] if k == 3 else [])
    cost_names = []
    for H in H_GRID:
        ct, cm, _ = cost_cols[H]
        base[f"cost_t_{H}"] = ct
        base[f"cost_m_{H}"] = cm
        cost_names.extend([f"cost_t_{H}", f"cost_m_{H}"])
    base["gid"] = df.gid.to_numpy()
    base["date"] = df.date.to_numpy()
    base["_one"] = 1.0
    all_cols = val_cols + cost_names + ["_one"]

    prim = H_PRIMARY[k]
    rec = {
        "n": n, "n_games": int(df.gid.nunique()), "n_dates": int(df.date.nunique()),
        "k": int(k), "line": float(line),
        "joint_hit_rate": safe_float(joint_rate),
        "marginal_hit_rates": [safe_float(df[f"y_{c}"].mean()) for c in letters],
        "marginal_mean_probs": [safe_float(m.mean()) for m in ms],
        "independent_product": safe_float(prod_mean_m),
        "mean_row_prod_m": safe_float(prod_m_row.mean()),
        "lift": safe_float(lift),
        "phi": safe_float(phi),
        "H_primary": prim,
        "h_crit_pre_fee": safe_float(h_pre),
        "h_crit_taker_post_fee": safe_float(h_t),
        "h_crit_maker_post_fee": safe_float(h_m),
        "roi_grid": roi_grid,
        "roi_primary_taker": roi_grid[str(prim)]["taker"],
        "roi_primary_maker": roi_grid[str(prim)]["maker"],
        "below_min_n_gate": n < MIN_N_GATE,
    }

    for cluster, seed_off in [("gid", 1), ("date", 2)]:
        draws, kcl = _cluster_draws(base, all_cols, cluster, B, SEED + seed_off + n % 97 + (hash(cell_id + fold) % 1000))
        if draws is None:
            rec[f"lift_ci_{cluster}"] = [None, None]
            rec[f"roi_taker_primary_ci_{cluster}"] = [None, None]
            rec[f"roi_maker_primary_ci_{cluster}"] = [None, None]
            continue
        nd = draws["_one"]
        sy = draws["y"]
        if k == 2:
            lift_d = (sy / nd) / ((draws["m_a"] / nd) * (draws["m_b"] / nd))
        else:
            lift_d = (sy / nd) / ((draws["m_a"] / nd) * (draws["m_b"] / nd) * (draws["m_c"] / nd))
        lift_d = lift_d[np.isfinite(lift_d)]
        rec[f"lift_ci_{cluster}"] = [safe_float(np.quantile(lift_d, .025)),
                                     safe_float(np.quantile(lift_d, .975))]
        rec[f"n_clusters_{cluster}"] = int(kcl)

        # ROI CIs for all H (taker & maker)
        for H in H_GRID:
            for mode, cname in [("taker", f"cost_t_{H}"), ("maker", f"cost_m_{H}")]:
                sc = draws[cname]
                roi_d = (sy - sc) / sc
                roi_d = roi_d[np.isfinite(roi_d)]
                entry = rec.setdefault("roi_grid_ci", {}).setdefault(str(H), {}).setdefault(mode, {})
                entry[f"ci_{cluster}"] = [safe_float(np.quantile(roi_d, .025)),
                                          safe_float(np.quantile(roi_d, .975))]

        def p_gt(d, null):
            d = d[np.isfinite(d)]
            if len(d) == 0:
                return None
            return float((np.count_nonzero(d <= null) + 1) / (len(d) + 1))

        p_lift = p_gt(lift_d, 1.0)
        sy_p = draws["y"]
        sc_t_p = draws[f"cost_t_{prim}"]
        sc_m_p = draws[f"cost_m_{prim}"]
        roi_t_d = (sy_p - sc_t_p) / sc_t_p
        roi_m_d = (sy_p - sc_m_p) / sc_m_p
        p_rt = p_gt(roi_t_d, 0.0)
        p_rm = p_gt(roi_m_d, 0.0)
        rec[f"p_lift_gt1_{cluster}"] = p_lift
        rec[f"p_roi_taker_gt0_{cluster}"] = p_rt
        rec[f"p_roi_maker_gt0_{cluster}"] = p_rm
        tests.append({"test_id": f"{fold}|{cell_id}|lift_gt1|{cluster}", "fold": fold,
                      "cell": cell_id, "metric": "lift_gt1", "cluster": cluster,
                      "p": p_lift, "estimate": safe_float(lift), "null": 1.0})
        tests.append({"test_id": f"{fold}|{cell_id}|roi_taker_gt0|{cluster}", "fold": fold,
                      "cell": cell_id, "metric": "roi_taker_gt0", "cluster": cluster,
                      "p": p_rt, "estimate": roi_grid[str(prim)]["taker"], "null": 0.0})
        tests.append({"test_id": f"{fold}|{cell_id}|roi_maker_gt0|{cluster}", "fold": fold,
                      "cell": cell_id, "metric": "roi_maker_gt0", "cluster": cluster,
                      "p": p_rm, "estimate": roi_grid[str(prim)]["maker"], "null": 0.0})

    # --- Shutout diagnostic ---
    shut = df.team_shutout.to_numpy(float)
    p_shut = float(shut.mean())
    ns = df[df.team_shutout == 0].copy()
    diag = {
        "team_shutout_freq": safe_float(p_shut),
        "n_shutout_stacks": int(shut.sum()),
        "n_non_shutout_stacks": int(len(ns)),
        "hit_rate_shutout": safe_float(y[shut == 1].mean()) if (shut == 1).any() else None,
    }
    if len(ns) >= 2:
        y_ns = ns.y_joint.to_numpy(float)
        ms_ns = [ns[f"m_{c}"].to_numpy(float) for c in letters]
        prod_mean_ns = float(np.prod([m.mean() for m in ms_ns]))
        hit_ns = float(y_ns.mean())
        lift_ns = hit_ns / prod_mean_ns if prod_mean_ns > 0 else None
        diag["non_shutout_joint_hit_rate"] = safe_float(hit_ns)
        diag["non_shutout_independent_product"] = safe_float(prod_mean_ns)
        diag["non_shutout_lift"] = safe_float(lift_ns)
        # ROI at primary H in non-shutout games
        prod_ask_ns = np.prod(np.vstack([ns[f"ask_{c}"].to_numpy(float) for c in letters]), axis=0)
        cp_ns = np.clip(prod_ask_ns / prim, 0.01, 0.99)
        ct_ns = cp_ns + kalshi_fee(cp_ns, TAKER)
        diag["non_shutout_roi_taker_primary"] = safe_float((y_ns.sum() - ct_ns.sum()) / ct_ns.sum())
        # Counterfactual lift if non-shutout joint hits were independent and
        # shutout games always hit (i.e. lift fully explained by shutouts).
        hit_cf = p_shut * 1.0 + (1.0 - p_shut) * prod_mean_ns
        lift_cf = hit_cf / prod_mean_m if prod_mean_m > 0 else None
        diag["lift_if_shutout_only"] = safe_float(lift_cf)
        excess_obs = joint_rate - prod_mean_m
        excess_cf = hit_cf - prod_mean_m
        diag["shutout_explained_excess_share"] = safe_float(excess_cf / excess_obs) if abs(excess_obs) > 1e-12 else None
        # Non-shutout lift bootstrap CIs
        ns_base = pd.DataFrame({"y": y_ns, "m_a": ms_ns[0], "m_b": ms_ns[1]})
        if k == 3:
            ns_base["m_c"] = ms_ns[2]
        ns_cols = ["y", "m_a", "m_b"] + (["m_c"] if k == 3 else [])
        ns_base["_one"] = 1.0
        ns_cols = ns_cols + ["_one"]
        ns_base["gid"] = ns.gid.to_numpy()
        ns_base["date"] = ns.date.to_numpy()
        for cluster, seed_off in [("gid", 11), ("date", 12)]:
            d2, kcl2 = _cluster_draws(ns_base, ns_cols, cluster, B,
                                      SEED + seed_off + n % 97 + (hash(cell_id + fold) % 1000))
            if d2 is None:
                diag[f"non_shutout_lift_ci_{cluster}"] = [None, None]
                continue
            nd2 = d2["_one"]
            if k == 2:
                ld2 = (d2["y"] / nd2) / ((d2["m_a"] / nd2) * (d2["m_b"] / nd2))
            else:
                ld2 = (d2["y"] / nd2) / ((d2["m_a"] / nd2) * (d2["m_b"] / nd2) * (d2["m_c"] / nd2))
            ld2 = ld2[np.isfinite(ld2)]
            diag[f"non_shutout_lift_ci_{cluster}"] = [
                safe_float(np.quantile(ld2, .025)), safe_float(np.quantile(ld2, .975))]
    rec["shutout_diagnostic"] = diag
    return rec


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    log("loading Points contracts and team/regime fields")
    c = load_team_points()
    log(f"points contract rows={len(c)} seasons={c.season.value_counts().sort_index().to_dict()} "
        f"lines={c.line.value_counts().to_dict()}")

    rfq = load_rfq_haircut()
    log(f"RFQ H2={rfq['H2']} (n={rfq['k2_exact']['n']}), H3={rfq['H3']} (n={rfq['k2_k4_nearest']['n']})")

    # availability diagnostics
    pp_unit_all = pd.read_parquet(DATASET, columns=["pp_unit"])
    diag = {
        "contract_rows_total_parquet": 14298,
        "dataset_rows_total_parquet": 161297,
        "points_rows_used_lines_0_5_1_5": int(len(c)),
        "points_line_counts": {str(k): int(v) for k, v in c.line.value_counts().items()},
        "pp_unit_is_fractional_pp_share": True,
        "pp_unit_min": safe_float(pp_unit_all.pp_unit.min()),
        "pp_unit_max": safe_float(pp_unit_all.pp_unit.max()),
        "pp_unit_eq_1_exists": bool((pp_unit_all.pp_unit == 1).any()),
        "high_usage_rule": "top-3 per (line, gid, team) by strictly-prior rolling toi_prior (t<d); exact pp_unit==1 does not exist because pp_unit is a continuous PP-time share in [0, 0.667]",
        "close_p_ml_interpretation": "home-team closing win probability (identical for both teams in a game; home goals 3.40 when >0.5 vs 2.80 when <0.5); road underdog = home==0 and close_p_ml>0.5",
        "low_total_tight_rule": "close_tot <= 5.5 (lowest closing total line; tight defensive matchup proxy)",
        "team_goals_source": "sum of y_goals across 18 skaters per (gid, team) in fs_nhl_dataset.parquet; team_shutout = team_goals == 0",
        "f3_note": "2026-27 contracts available only 2026-10-07..2026-10-20 in verified parquet; no Dec-2026 contract rows exist, so F3 is a zero-refit early-2026-27 proxy sanity check",
    }

    # Build stack frames per (line, k)
    stacks = {}
    for _, line in LINES:
        for k in (2, 3):
            stacks[(line, k)] = build_stacks(c, line, k)
            log(f"stacks line={line} K={k} rows={len(stacks[(line, k)])}")

    # Fold metadata and strict chronological assertions
    folds_meta = []
    for spec in FOLDS:
        train = c[c.season.isin(spec["train"])]
        test = c[c.season == spec["test"]]
        train_gids = set(train.gid.astype(str))
        test_gids = set(test.gid.astype(str))
        overlap = len(train_gids & test_gids)
        assert overlap == 0, f"gid overlap in {spec['fold']}"
        if len(train) and len(test):
            assert str(train.date.max()) < str(test.date.min()), f"date order violated in {spec['fold']}"
        assert not test.date.isin(NOV_EXCL).any(), f"Nov 28-29 leaked into {spec['fold']}"
        folds_meta.append({
            "fold": spec["fold"], "primary": spec["primary"],
            "train_seasons": spec["train"], "test_season": spec["test"],
            "gid_overlap": overlap,
            "train_contracts": int(len(train)), "test_contracts": int(len(test)),
            "train_date_max": str(train.date.max()) if len(train) else None,
            "test_date_min": str(test.date.min()) if len(test) else None,
            "test_date_max": str(test.date.max()) if len(test) else None,
            "test_games": int(test.gid.nunique()),
            "nov_28_29_rows_test": int(test.date.isin(NOV_EXCL).sum()),
        })
    log(f"folds verified zero gid overlap and strict date order")

    cell_defs = []
    for tag, line in LINES:
        for k in (2, 3):
            for reg, reg_desc in REGIMES:
                cell_id = f"line{line}_K{k}_{reg}"
                cell_defs.append({"cell_id": cell_id, "line": float(line), "tag": tag,
                                  "k": int(k), "regime": reg, "regime_desc": reg_desc})

    results = {cd["cell_id"]: {} for cd in cell_defs}
    tests = []
    predictions_for_eval = {}

    for cd in cell_defs:
        cid, line, k, reg = cd["cell_id"], cd["line"], cd["k"], cd["regime"]
        sdf = stacks[(line, k)]
        if len(sdf):
            sdf = sdf[sdf[f"reg_{reg}"]].copy()
        for spec in FOLDS:
            fold = spec["fold"]
            td = sdf[sdf.season == spec["test"]].copy() if len(sdf) else pd.DataFrame()
            rec = evaluate(td, k, line, fold, cid, tests)
            if rec.get("n", 0) > 0:
                rec["k"] = int(k)
                rec["line"] = float(line)
                rec["regime"] = reg
            results[cid][fold] = rec
            if fold != "F3" and line == 0.5 and rec.get("n", 0) >= MIN_N_GATE:
                prod_ask = td.prod_ask.to_numpy(float)
                prim = H_PRIMARY[k]
                combo_p = np.clip(prod_ask / prim, 0.01, 0.99)
                vid = f"{fold}_{cid}".replace(".", "p")
                predictions_for_eval[vid] = pd.DataFrame({
                    "outcome": td.y_joint.astype(int).to_numpy(),
                    "date": td.date.to_numpy(), "gid": td.gid.to_numpy(),
                    "p_market": combo_p,
                    "p_model": np.clip(td.prod_m_row.to_numpy(float), 0.001, 0.999),
                    "split": fold,
                })

    # Full-family BH + Holm across ALL tests (12 cells x folds x 6 tests)
    m_tests, n_bh, n_holm, min_bh, min_holm = bh_holm(tests)
    log(f"multiplicity tests={m_tests} BH<=0.05={n_bh} Holm<=0.05={n_holm} minBH={min_bh}")
    test_map = {t["test_id"]: t for t in tests}

    def q_of(fold, cell, metric, cluster):
        t = test_map.get(f"{fold}|{cell}|{metric}|{cluster}")
        return t.get("bh_q") if t and "bh_q" in t else None

    for cd in cell_defs:
        cid = cd["cell_id"]
        for fold in results[cid]:
            rec = results[cid][fold]
            if rec.get("n", 0) == 0:
                continue
            for metric in ["lift_gt1", "roi_taker_gt0", "roi_maker_gt0"]:
                for cluster in ["gid", "date"]:
                    rec[f"q_{metric}_{cluster}"] = q_of(fold, cid, metric, cluster)

    # EDGE / DEPLOYABLE FIX gates
    def pass_roi(rec):
        if rec.get("n", 0) < MIN_N_GATE:
            return False
        rt = rec.get("roi_primary_taker")
        cg = (rec.get("roi_grid_ci", {}).get(str(rec.get("H_primary")), {})
              .get("taker", {}).get("ci_gid", [None, None]))
        cd_ = (rec.get("roi_grid_ci", {}).get(str(rec.get("H_primary")), {})
               .get("taker", {}).get("ci_date", [None, None]))
        return (rt is not None and rt > 0
                and cg and cg[0] is not None and cg[0] > 0
                and cd_ and cd_[0] is not None and cd_[0] > 0
                and (rec.get("q_roi_taker_gt0_gid") is not None and rec["q_roi_taker_gt0_gid"] <= 0.05)
                and (rec.get("q_roi_taker_gt0_date") is not None and rec["q_roi_taker_gt0_date"] <= 0.05))

    def pass_fix(rec):
        if rec.get("n", 0) < MIN_N_GATE:
            return False
        lg = rec.get("lift_ci_gid") or [None, None]
        ld = rec.get("lift_ci_date") or [None, None]
        return (rec.get("lift") is not None and rec["lift"] > 1.0
                and lg[0] is not None and lg[0] > 1.0
                and ld[0] is not None and ld[0] > 1.0
                and (rec.get("q_lift_gt1_gid") is not None and rec["q_lift_gt1_gid"] <= 0.05)
                and (rec.get("q_lift_gt1_date") is not None and rec["q_lift_gt1_date"] <= 0.05))

    edge_candidates, fix_candidates, fix_candidates_any_regime = [], [], []
    for cd in cell_defs:
        cid = cd["cell_id"]
        r1 = results[cid].get("F1", {})
        r2 = results[cid].get("F2", {})
        if r1.get("n", 0) < MIN_N_GATE or r2.get("n", 0) < MIN_N_GATE:
            continue
        if pass_roi(r1) and pass_roi(r2):
            edge_candidates.append({"cell_id": cid, "line": cd["line"], "k": cd["k"], "regime": cd["regime"],
                                    "F1": {k: r1.get(k) for k in ["n", "lift", "roi_primary_taker", "roi_grid", "q_roi_taker_gt0_gid", "q_roi_taker_gt0_date"]},
                                    "F2": {k: r2.get(k) for k in ["n", "lift", "roi_primary_taker", "roi_grid", "q_roi_taker_gt0_gid", "q_roi_taker_gt0_date"]}})
        if pass_fix(r1) and pass_fix(r2):
            entry = {"cell_id": cid, "line": cd["line"], "k": cd["k"], "regime": cd["regime"],
                     "F1": {k: r1.get(k) for k in ["n", "lift", "lift_ci_gid", "lift_ci_date", "q_lift_gt1_gid", "q_lift_gt1_date"]},
                     "F2": {k: r2.get(k) for k in ["n", "lift", "lift_ci_gid", "lift_ci_date", "q_lift_gt1_gid", "q_lift_gt1_date"]}}
            fix_candidates_any_regime.append(entry)
            if cd["regime"] == "all":
                fix_candidates.append(entry)

    EDGE = len(edge_candidates) > 0
    DEPLOYABLE_FIX = len(fix_candidates) > 0
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")

    # Headline: primary line-0.5 cell with n>=50 in F1 & F2 maximizing min(lift F1, lift F2)
    cand = []
    for cd in cell_defs:
        if cd["line"] != 0.5:
            continue
        r1 = results[cd["cell_id"]].get("F1", {})
        r2 = results[cd["cell_id"]].get("F2", {})
        if r1.get("n", 0) < MIN_N_GATE or r2.get("n", 0) < MIN_N_GATE:
            continue
        cand.append((min(r1.get("lift") or 0, r2.get("lift") or 0), cd["cell_id"]))
    headline_cell = max(cand)[1] if cand else None

    # Frozen evaluator sanity on primary line-0.5 F1/F2 cells n>=50
    frozen_outputs = {}
    for vid, pdf in predictions_for_eval.items():
        tmp_csv = HERE / f"_tmp_fbq320_{vid}.csv"
        out_path = EVAL_DIR / f"{vid}.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = [sys.executable, str(FROZEN), "eval", "--preds", str(tmp_csv),
               "--study-id", STUDY, "--variant-id", vid, "--status", "discard",
               "--stake", "contract", "--liquidity", "taker", "--no-log", "--out", str(out_path)]
        try:
            r = subprocess.run(cmd, check=False, capture_output=True, text=True, timeout=240)
            if r.returncode == 0 and out_path.exists():
                ev = json.loads(out_path.read_text())
                met = ev.get("metrics", ev)
                frozen_outputs[vid] = {k: met.get(k) for k in ["n", "hit_rate", "brier", "log_loss", "roi_post_fee", "roi_pre_fee", "p_value_roi_post_fee_le0"] if k in met}
            else:
                frozen_outputs[vid] = {"status": "evaluator_error", "returncode": r.returncode, "stderr": r.stderr[-400:]}
        except Exception as exc:
            frozen_outputs[vid] = {"status": "evaluator_error", "error": str(exc)}
        finally:
            tmp_csv.unlink(missing_ok=True)
    log(f"frozen evaluator done variants={len(frozen_outputs)}")

    # Gate at every H grid value (reported in JSON, informative)
    gate_by_H = {}
    for H in H_GRID:
        any_edge = False
        for cd in cell_defs:
            if cd["line"] != 0.5:
                continue
            r1, r2 = results[cd["cell_id"]].get("F1", {}), results[cd["cell_id"]].get("F2", {})
            if r1.get("n", 0) < MIN_N_GATE or r2.get("n", 0) < MIN_N_GATE:
                continue
            def ok_h(r):
                rt = r.get("roi_grid", {}).get(str(H), {}).get("taker")
                cg = r.get("roi_grid_ci", {}).get(str(H), {}).get("taker", {}).get("ci_gid", [None, None])
                cd_ = r.get("roi_grid_ci", {}).get(str(H), {}).get("taker", {}).get("ci_date", [None, None])
                return bool(rt is not None and rt > 0 and cg and cg[0] is not None and cg[0] > 0
                            and cd_ and cd_[0] is not None and cd_[0] > 0)
            if ok_h(r1) and ok_h(r2):
                any_edge = True
        gate_by_H[str(H)] = {"positive_roi_ci_both_clusters_both_folds_exists": any_edge,
                             "note": "uses full-family q from primary H only; CI check at this H"}

    payload = {
        "study": STUDY,
        "hypothesis": "High-usage same-team NHL Points-NO stacks (top-3 prior-TOI, K=2/K=3) show joint NO lift above 1 and positive post-fee ROI at empirical Kalshi RFQ haircuts, concentrated in low-implied-total / road-underdog regimes, and not fully explained by team shutouts.",
        "data": diag,
        "rfq_haircut": rfq,
        "folds": folds_meta,
        "cells": cell_defs,
        "results": results,
        "frozen_evaluator": frozen_outputs,
        "multiplicity": {"m_tests": m_tests, "family": "all non-empty tests across 12 cells x folds F1/F2/F3 x 6 tests (lift_gt1 gid/date, roi_taker_gt0 gid/date, roi_maker_gt0 gid/date) where cluster bootstrap is defined", 
                         "bh_q_le_0_05": n_bh, "holm_p_le_0_05": n_holm,
                         "minimum_bh_q": min_bh, "minimum_holm_p": min_holm},
        "gate_by_H": gate_by_H,
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "edge_candidates": edge_candidates,
        "fix_candidates_full_universe": fix_candidates,
        "fix_candidates_any_regime": fix_candidates_any_regime,
        "headline_cell": headline_cell,
        "notes": [
            "Strict chronological: gid overlap checked = 0 in all folds; train max date < test min date; prior rolling features (toi_prior) are strictly t<d; thresholds 0.5 ML and 5.5 total are fixed pre-registered rules (not fit on test); Nov 28-29 excluded.",
            "Points-NO side: y_no = 1 - contract y; market NO = 1-market_p; ask NO = 1/under_decimal; combo price = clip(prod(ask_NO)/H, 0.01, 0.99).",
            "Exact Kalshi fees: taker ceil(0.07*p*(1-p)*100)/100, maker stress ceil(0.0175*p*(1-p)*100)/100.",
            "ROI is a historical sportsbook-reciprocal-ask proxy scaled by RFQ haircut H, not an executable Kalshi combo ask; proxy pricing limitation.",
            "h_crit_pre_fee = sum(prod_ask)/sum(y_no); post-fee h_crit solves sum(cost(H)) = sum(y_no). ROI>0 requires H > h_crit.",
            "EDGE gate uses primary grid H: K=2 -> 0.9825, K=3 -> 0.9660; requires positive post-fee taker ROI in F1 and F2, both gid and date bootstrap 95% CI > 0, BH q<=0.05 in full family, n>=50.",
            "DEPLOYABLE_FIX gate requires lift>1 vs independence baseline on the full all-games universe in both F1 and F2 with both gid/date 95% CI > 1 and BH q<=0.05; regime-specific candidates reported separately.",
            "Bootstrap B=1000 percentile cluster bootstrap by gid and by date.",
            "Line 1.5 cells are stability checks (pre-registered as part of the <=12 cells); their top-3 availability is small (many team-games have fewer than 3 line-1.5 contracts) and all fall below n>=50.",
        ],
    }
    OUT_JSON.write_text(json.dumps(sanitize(payload), indent=2))
    log("wrote JSON")

    # ---------------- Markdown report ----------------
    def fmt_ci(ci):
        if not ci or ci[0] is None or ci[1] is None:
            return "NA"
        return f"[{ci[0]:.3f}, {ci[1]:.3f}]"

    L = []
    L.append(f"# {STUDY}: Pre-registered low-multiplicity audit of NHL same-team high-usage Points-NO stacks (K=2, K=3) x game regimes")
    L.append("")
    L.append("## Bottom line")
    L.append(f"**Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}).")
    L.append("")
    L.append(f"- Pre-registered 12 cells = 2 K values x 3 game regimes x 2 lines (line 0.5 primary, line 1.5 stability).")
    L.append(f"- High-usage rule: top-3 players per `(gid, team)` by strictly-prior rolling `toi_prior`; exact `pp_unit==1` does not exist because `pp_unit` is a continuous PP-time share (min={diag['pp_unit_min']:.3f}, max={diag['pp_unit_max']:.3f}).")
    L.append(f"- Regimes: all games; road underdog (team away and home close win prob `close_p_ml > 0.5`); low implied total / tight defensive (`close_tot <= 5.5`).")
    L.append(f"- Empirical RFQ haircut: K=2 H={rfq['H2']} (n={rfq['k2_exact']['n']}); K=3 nearest <=4-leg H={rfq['H3']} (n={rfq['k2_k4_nearest']['n']}); <=10-leg standard H={rfq['le10_standard']['median_fill_fair_a']}. Primary grid H: K=2 -> 0.9825, K=3 -> 0.9660.")
    L.append(f"- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; F3 zero-refit 2026-27 (available contracts 2026-10-07..2026-10-20). Zero gid overlap and strict date order in all folds; Nov 28-29 excluded.")
    L.append(f"- Full-family multiplicity over {m_tests} non-empty tests (all 12 cells x folds x 6 metrics/clusters where bootstrap is defined): BH q<=0.05={n_bh}, Holm<=0.05={n_holm}, min BH q={min_bh}, min Holm p={min_holm}.")
    L.append("")
    L.append("## Folds")
    L.append("| Fold | Train | Test | gid overlap | test games | test date range |")
    L.append("|---|---|---|---:|---:|---|")
    for f in folds_meta:
        L.append(f"| {f['fold']} | {', '.join(f['train_seasons'])} | {f['test_season']} | {f['gid_overlap']} | {f['test_games']} | {f['test_date_min']}..{f['test_date_max']} |")
    L.append("")
    L.append("## Primary line 0.5 results (F1 and F2)")
    L.append("Points-NO stacks. Lift = joint NO hit / product of mean marginal NO probs. ROI is post-fee taker at primary H (K=2 H=0.9825; K=3 H=0.9660) with combo price = prod(NO asks)/H. CIs are B=1000 gid/date cluster bootstrap.")
    L.append("")
    L.append("| Cell | Fold | n | games | joint | prod_m | lift [gid CI] / [date CI] | phi | h_crit_pre | h_crit_taker | ROI taker [gid CI] / [date CI] | q_lift_gid | q_roi_gid |")
    L.append("|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|---:|---:|")
    for cd in cell_defs:
        if cd["line"] != 0.5:
            continue
        for fold in ["F1", "F2"]:
            r = results[cd["cell_id"]][fold]
            if r.get("n", 0) == 0:
                L.append(f"| {cd['cell_id']} | {fold} | 0 | 0 | NA | NA | NA | NA | NA | NA | NA | NA | NA |")
                continue
            ci_t = r.get("roi_grid_ci", {}).get(str(r["H_primary"]), {}).get("taker", {})
            L.append(
                f"| {cd['cell_id']} | {fold} | {r['n']} | {r['n_games']} | {r['joint_hit_rate']:.4f} | {r['independent_product']:.4f} | "
                f"{r['lift']:.4f} {fmt_ci(r.get('lift_ci_gid'))} / {fmt_ci(r.get('lift_ci_date'))} | {r['phi']:.4f} | "
                f"{r.get('h_crit_pre_fee') if r.get('h_crit_pre_fee') is not None else 'NA'} | "
                f"{r.get('h_crit_taker_post_fee') if r.get('h_crit_taker_post_fee') is not None else 'NA'} | "
                f"{r['roi_primary_taker']:.4f} {fmt_ci(ci_t.get('ci_gid'))} / {fmt_ci(ci_t.get('ci_date'))} | "
                f"{r.get('q_lift_gt1_gid') if r.get('q_lift_gt1_gid') is not None else 'NA'} | "
                f"{r.get('q_roi_taker_gt0_gid') if r.get('q_roi_taker_gt0_gid') is not None else 'NA'} |")
    L.append("")
    L.append("## ROI across RFQ haircut grid H in {0.85, 0.90, 0.9660, 0.9825} (taker / maker)")
    L.append("| Cell | Fold | n | H=0.85 T/M | H=0.90 T/M | H=0.9660 T/M | H=0.9825 T/M | h_crit_taker |")
    L.append("|---|---|---:|---|---|---|---|---:|")
    for cd in cell_defs:
        if cd["line"] != 0.5:
            continue
        for fold in ["F1", "F2"]:
            r = results[cd["cell_id"]][fold]
            if r.get("n", 0) == 0:
                continue
            g = r.get("roi_grid", {})
            cells_txt = " | ".join(
                f"{g[str(H)]['taker']:.4f}/{g[str(H)]['maker']:.4f}" if g.get(str(H)) else "NA"
                for H in H_GRID)
            L.append(f"| {cd['cell_id']} | {fold} | {r['n']} | {cells_txt} | "
                     f"{r.get('h_crit_taker_post_fee') if r.get('h_crit_taker_post_fee') is not None else 'NA'} |")
    L.append("")
    L.append("## Shutout diagnostic (does same-team shutout frequency explain the lift?)")
    L.append("Team shutout = sum of skater goals for the team in the game equals 0. In a shutout, every Points-NO leg hits. Non-shutout lift tests residual co-movement after removing shutout games.")
    L.append("| Cell | Fold | shutout freq | hit in shutout | lift all | lift if shutout-only | non-shutout lift [gid CI] / [date CI] | non-shutout ROI taker | excess share explained |")
    L.append("|---|---|---:|---:|---:|---:|---|---:|---:|")
    for cd in cell_defs:
        if cd["line"] != 0.5:
            continue
        for fold in ["F1", "F2"]:
            r = results[cd["cell_id"]][fold]
            if r.get("n", 0) == 0:
                continue
            d = r.get("shutout_diagnostic", {})
            L.append(
                f"| {cd['cell_id']} | {fold} | {d.get('team_shutout_freq')} | {d.get('hit_rate_shutout')} | {r.get('lift')} | "
                f"{d.get('lift_if_shutout_only')} | {d.get('non_shutout_lift')} {fmt_ci(d.get('non_shutout_lift_ci_gid'))} / {fmt_ci(d.get('non_shutout_lift_ci_date'))} | "
                f"{d.get('non_shutout_roi_taker_primary')} | {d.get('shutout_explained_excess_share')} |")
    L.append("")
    L.append("## Stability across line 0.5 vs line 1.5 (line 1.5 cells, F1/F2/F3)")
    L.append("Line 1.5 requires 3 players with a line-1.5 contract in the team-game; many team-games have fewer than 3, so line-1.5 samples are far below the n>=50 gate. Reported as pre-registered stability cells, not deployable candidates.")
    L.append("")
    L.append("| Cell | Fold | n | lift | ROI taker primary | below_min_n_gate |")
    L.append("|---|---|---:|---:|---:|---|")
    for cd in cell_defs:
        if cd["line"] != 1.5:
            continue
        for fold in ["F1", "F2", "F3"]:
            r = results[cd["cell_id"]][fold]
            if r.get("n", 0) == 0:
                continue
            L.append(f"| {cd['cell_id']} | {fold} | {r['n']} | {r.get('lift')} | {r.get('roi_primary_taker')} | {r.get('below_min_n_gate')} |")
    L.append("")
    L.append("## F3 zero-refit 2026-27 sanity (line 0.5, secondary)")
    L.append("Available verified contracts for 2026-27 run 2026-10-07..2026-10-20; no Dec-2026 contract rows exist in the parquet, so this is an early-2026-27 proxy check, not a Dec-2026 real-ask evaluation.")
    L.append("")
    L.append("| Cell | n | games | lift [gid CI] / [date CI] | ROI taker primary | ROI grid H=0.85..0.9825 (taker) |")
    L.append("|---|---:|---:|---|---:|---|")
    for cd in cell_defs:
        if cd["line"] != 0.5:
            continue
        r = results[cd["cell_id"]]["F3"]
        if r.get("n", 0) == 0:
            continue
        g = r.get("roi_grid", {})
        grid_txt = " / ".join(f"{g[str(H)]['taker']:.4f}" for H in H_GRID if g.get(str(H)))
        L.append(f"| {cd['cell_id']} | {r['n']} | {r['n_games']} | {r['lift']:.4f} {fmt_ci(r.get('lift_ci_gid'))} / {fmt_ci(r.get('lift_ci_date'))} | {r.get('roi_primary_taker')} | {grid_txt} |")
    L.append("")
    L.append("## Gate details")
    L.append(f"- EDGE candidates: {[c['cell_id'] for c in edge_candidates]}")
    L.append(f"- DEPLOYABLE_FIX candidates (full all-games universe): {[c['cell_id'] for c in fix_candidates]}")
    L.append(f"- DEPLOYABLE_FIX candidates (any regime): {[c['cell_id'] for c in fix_candidates_any_regime]}")
    L.append(f"- Headline primary cell (max min-F1/F2 lift, n>=50): `{headline_cell}`")
    L.append(f"- Gate at each H grid value (positive ROI CI both clusters both folds; uses primary-H full-family q): {json.dumps(gate_by_H)}")
    L.append("")
    L.append("## Frozen evaluator")
    L.append(f"- Completed {len(frozen_outputs)} compact primary line-0.5 F1/F2 variants (n>=50); metrics in `fbq320_work/eval/`. All temp prediction CSVs deleted.")
    L.append("")
    L.append("## Limitations")
    L.append("- Contract asks are historical sportsbook reciprocal-decimal NO prices, not executable Kalshi combo asks; ROI is a proxy scaled by RFQ haircut H.")
    L.append("- K=3 empirical RFQ sample is absent; H3 is proxied from <=4-leg fills. K=2 exact fill sample is n=1.")
    L.append("- `pp_unit==1` is not present in the data; `pp_unit` is a continuous PP share. The pre-registered top-3 prior-TOI high-usage proxy is used instead.")
    L.append("- `close_p_ml` is a game-level home win probability (identical for both teams); road-underdog classification relies on this interpretation.")
    L.append("- Line 1.5 stability cells have small n because line-1.5 contracts exist for few players per team-game.")
    L.append("- F3 covers early 2026-27 only; no Dec-2026 real-ask rows exist in verified parquet.")
    L.append("")
    L.append("## 5-line verified summary")
    hr = results.get(headline_cell or "", {})
    h1, h2 = hr.get("F1", {}), hr.get("F2", {})
    five = [
        f"1. {STUDY} audited 12 pre-registered NHL same-team top-3 prior-TOI Points-NO stack cells (K=2/K=3 x all/road-underdog/low-total x line 0.5/1.5); folds F1/F2/F3 had zero gid overlap, strict date order, Nov 28-29 excluded; full-family BH+Holm over {m_tests} tests.",
        f"2. Empirical RFQ haircut: K=2 H={rfq['H2']} (n={rfq['k2_exact']['n']}); K=3 nearest <=4-leg H={rfq['H3']} (n={rfq['k2_k4_nearest']['n']}); <=10-leg standard H={rfq['le10_standard']['median_fill_fair_a']}; ROI evaluated at H in {{0.85, 0.90, 0.9660, 0.9825}}.",
        f"3. Headline `{headline_cell}`: F1 lift={h1.get('lift')} CI gid={h1.get('lift_ci_gid')} ROI_taker={h1.get('roi_primary_taker')} q_roi_gid={h1.get('q_roi_taker_gt0_gid')}; F2 lift={h2.get('lift')} CI gid={h2.get('lift_ci_gid')} ROI_taker={h2.get('roi_primary_taker')} q_roi_gid={h2.get('q_roi_taker_gt0_gid')}.",
        f"4. Verdict: {verdict} (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); BH q<=0.05={n_bh}, Holm<=0.05={n_holm}, min BH q={min_bh}; shutout-frequency diagnostic and line 0.5 vs 1.5 stability in JSON/report.",
        f"5. Artifacts: `{PREFIX}.py/.json/.md` and compact `fbq320_work/eval/`; no SQLite opened, no raw prediction dumps retained, no bets/APIs/secrets/live processes, no git push.",
    ]
    L.extend(five)
    REPORT.write_text("\n".join(L) + "\n")

    master_text = MASTER.read_text() if MASTER.exists() else ""
    if "## FBQ-320" not in master_text:
        add = "\n\n## FBQ-320 verified summary\n" + "\n".join(five) + "\n"
        with open(MASTER, "a") as fh:
            fh.write(add)
    log("wrote report and appended MASTER_FINDINGS")
    print(json.dumps({"verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
                      "headline_cell": headline_cell, "m_tests": m_tests, "bh": n_bh, "holm": n_holm,
                      "min_bh": min_bh, "H2": rfq["H2"], "H3": rfq["H3"]}, indent=2))


if __name__ == "__main__":
    main()
