#!/usr/bin/env python3
"""FBQ-867: Expected cost of a parlay as a function of leg count and average half-spread.

Research only. Read-only inputs. No database opened, no network, no live edits.
Writes compact JSON to research/freebuff_runs/fbqx867_work/ and prints short summaries.
"""
from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
from scipy.special import gammaln

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs/fbqx867_work"
OUT.mkdir(parents=True, exist_ok=True)
LEGS = ROOT / "research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl"
SNAP = ROOT / "research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet"
SHADOW = ROOT / "research/freebuff_runs/xres042_work/inputs/shadow_sim.parquet"
SIM_DIR = ROOT / "research/freebuff_runs/xres042_work/inputs"

FEE_TAKER = 0.07
FEE_MAKER = 0.0175
RHO_SCENARIOS = [0.0, 0.02, 0.05, 0.107]
NS_GRID = [2, 5, 10, 20, 30, 40, 50, 60, 75, 90, 100, 125, 150]

HS_EDGES = [0.0, 0.50, 1.001, 1.501, 2.001, 3.001, 5.001, 100.0]
HS_LABELS = ["0.5c", "1c", "1.5c", "2c", "2.5-3c", "3.5-5c", ">5c"]
ASK_EDGES = [0.849, 0.899, 0.929, 1.0]
ASK_LABELS = ["85-89", "90-92", "93-95"]


def load_legs() -> pd.DataFrame:
    rows = []
    with open(LEGS) as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    df = pd.DataFrame(rows)
    df["spread_c"] = ((df["ask"] - df["bid"]) * 100).round(0).astype(int)
    df["hs_c"] = df["spread_c"] / 2.0
    df["split"] = np.where(
        df["date"] <= "2026-09-30",
        "train",
        np.where(df["date"] <= "2026-11-30", "test", "holdout"),
    )
    df["hsb"] = pd.cut(df["hs_c"], HS_EDGES, labels=HS_LABELS, right=True).astype(str)
    df["askb"] = pd.cut(df["ask"], ASK_EDGES, labels=ASK_LABELS, right=True).astype(str)
    df["fee_taker"] = FEE_TAKER * df["ask"] * (1.0 - df["ask"])
    df["fee_maker"] = FEE_MAKER * df["ask"] * (1.0 - df["ask"])
    df["cost_taker"] = df["ask"] + df["fee_taker"]
    df["cost_maker"] = df["ask"] + df["fee_maker"]
    df["cost_zero"] = df["ask"]
    return df


def cluster_se(x: np.ndarray, cl: np.ndarray) -> float:
    """CR1 cluster-robust SE of the mean."""
    n = len(x)
    if n < 2:
        return float("nan")
    m = x.mean()
    codes, uniq = pd.factorize(cl, sort=False)
    G = len(uniq)
    if G < 2:
        return float("nan")
    S = np.bincount(codes, weights=x, minlength=G)
    N = np.bincount(codes, minlength=G)
    var = (G / (G - 1.0)) * np.sum((S - N * m) ** 2) / (n * n)
    return float(math.sqrt(max(var, 0.0)))


def max_cluster_se(df: pd.DataFrame, xcol: str) -> tuple[float, str, float, float]:
    x = df[xcol].to_numpy(float)
    se_g = cluster_se(x, df["game"].to_numpy())
    se_d = cluster_se(x, df["date"].to_numpy())
    if np.isfinite(se_g) and np.isfinite(se_d):
        if se_g >= se_d:
            return se_g, "game", se_d, se_g
        return se_d, "date", se_d, se_g
    se = se_g if np.isfinite(se_g) else se_d
    return se, "game" if np.isfinite(se_g) else "date", se_d, se_g


def summarize(df: pd.DataFrame, cost_col="cost_taker") -> dict:
    n = len(df)
    if n == 0:
        return {"n": 0}
    xcol = "_edge"
    d = df.copy()
    d[xcol] = d["outcome_hit"] - d[cost_col]
    se, se_basis, se_date, se_game = max_cluster_se(d, xcol)
    mean_hit = float(d["outcome_hit"].mean())
    mean_ask = float(d["ask"].mean())
    mean_cost = float(d[cost_col].mean())
    edge = float(d[xcol].mean())
    r = mean_hit / mean_cost
    se_r = se / mean_cost if np.isfinite(se) else float("nan")
    return {
        "n": int(n),
        "n_dates": int(d["date"].nunique()),
        "n_games": int(d["game"].nunique()),
        "mean_ask": mean_ask,
        "mean_hit": mean_hit,
        "overpay_c": (mean_ask - mean_hit) * 100.0,
        "mean_cost": mean_cost,
        "mean_fee_c": (mean_cost - mean_ask) * 100.0,
        "edge_c": edge * 100.0,
        "r": r,
        "se_edge_c": se * 100.0 if np.isfinite(se) else None,
        "se_r": se_r if np.isfinite(se_r) else None,
        "se_basis": se_basis,
        "ci_lo_r": r - 1.96 * se_r if np.isfinite(se_r) else None,
        "ci_hi_r": r + 1.96 * se_r if np.isfinite(se_r) else None,
        "ci_lo_edge_c": edge * 100.0 - 1.96 * se * 100.0 if np.isfinite(se) else None,
        "ci_hi_edge_c": edge * 100.0 + 1.96 * se * 100.0 if np.isfinite(se) else None,
    }


def expected_returns(r: float, ns=NS_GRID) -> dict:
    out = {}
    for n in ns:
        if r <= 0:
            out[str(n)] = 0.0
        else:
            out[str(n)] = float(r ** n)
    return out


def loss_frontier(r: float, p: float, c: float) -> dict:
    """Independent-model leg counts at which expected return per $1 hits thresholds."""
    out = {}
    for thr in (0.95, 0.75, 0.50, 0.25, 0.10):
        if r >= 1.0:
            out[f"N_below_{thr}"] = "none (r>=1)"
        elif r <= 0:
            out[f"N_below_{thr}"] = 1
        else:
            out[f"N_below_{thr}"] = int(math.ceil(math.log(thr) / math.log(r) - 1e-12))
    out["N_be_independent"] = "none (r>=1)" if r >= 1.0 else 0
    return out


def log_joint_beta_binomial(n: int, p: float, rho: float) -> float:
    if rho <= 0:
        return n * math.log(max(p, 1e-12))
    rho = min(rho, 0.99)
    p = min(max(p, 1e-6), 1 - 1e-6)
    a = p * (1.0 / rho - 1.0)
    b = (1.0 - p) * (1.0 / rho - 1.0)
    return float(
        gammaln(a + n) - gammaln(a) + gammaln(a + b) - gammaln(a + b + n)
    )


def correlated_ev(n: int, p: float, c: float, rho: float) -> float:
    return float(math.exp(log_joint_beta_binomial(n, p, rho) - n * math.log(c)))


def break_even_correlated(p: float, c: float, rho: float, nmax: int = 100000):
    """Smallest N with correlated joint-hit expected return per $1 >= 1 (none if > nmax)."""
    if rho <= 0:
        return None
    if p / c >= 1.0:
        return 1
    for n in range(2, nmax + 1):
        if log_joint_beta_binomial(n, p, rho) - n * math.log(c) >= 0:
            return int(n)
    return None


def build_cells(df: pd.DataFrame, ledger: list, split_name: str):
    out = []
    for hsb in HS_LABELS:
        for askb in ASK_LABELS:
            d = df[(df["hsb"] == hsb) & (df["askb"] == askb)]
            if len(d) == 0:
                continue
            s = summarize(d, "cost_taker")
            s_m = summarize(d, "cost_maker")
            s_z = summarize(d, "cost_zero")
            s["split"] = split_name
            s["hs_band_c"] = hsb
            s["ask_band"] = askb
            s["r_maker"] = s_m["r"]
            s["r_zero"] = s_z["r"]
            s["fee_taker_c"] = s["mean_fee_c"]
            s["fee_maker_c"] = s_m["mean_fee_c"]
            out.append(s)
            ledger.append(
                {
                    "family": "cell_hs_x_ask",
                    "variant": f"{split_name}|{hsb}|{askb}|taker",
                    "split": split_name,
                    "n": s["n"],
                    "r": s["r"],
                    "n_dates": s["n_dates"],
                }
            )
            ledger.append(
                {
                    "family": "cell_hs_x_ask",
                    "variant": f"{split_name}|{hsb}|{askb}|maker_fee_stress",
                    "split": split_name,
                    "n": s["n"],
                    "r": s_m["r"],
                    "n_dates": s["n_dates"],
                }
            )
            ledger.append(
                {
                    "family": "cell_hs_x_ask",
                    "variant": f"{split_name}|{hsb}|{askb}|zero_fee_sensitivity",
                    "split": split_name,
                    "n": s["n"],
                    "r": s["r_zero"],
                    "n_dates": s["n_dates"],
                }
            )
    return out


def build_pair_table(d: pd.DataFrame):
    rows = []
    cols = ["kalshi_ticker", "stat_family", "player", "outcome_hit", "p", "date", "game"]
    for (dt, g), sub in d.groupby(["date", "game"], sort=False):
        if len(sub) < 2:
            continue
        arr = sub[cols].to_records(index=False)
        n = len(arr)
        for i in range(n):
            a = arr[i]
            for j in range(i + 1, n):
                b = arr[j]
                if a.kalshi_ticker == b.kalshi_ticker:
                    continue
                if a.stat_family != b.stat_family:
                    s = "diff_stat_family"
                elif a.player != b.player:
                    s = "same_stat_diff_player"
                elif a.player != "":
                    s = "same_player_diff_line"
                else:
                    s = "game_level_same_stat"
                num = (float(a.outcome_hit) - a.p) * (float(b.outcome_hit) - b.p)
                den = math.sqrt(max(a.p * (1 - a.p) * b.p * (1 - b.p), 0.0))
                rows.append(
                    (s, dt, g, float(a.outcome_hit), float(b.outcome_hit), a.p, b.p, num, den)
                )
    if not rows:
        return pd.DataFrame(
            columns=["stratum", "date", "game", "h1", "h2", "p1", "p2", "num", "den"]
        )
    return pd.DataFrame(
        rows, columns=["stratum", "date", "game", "h1", "h2", "p1", "p2", "num", "den"]
    )


def icc_summary(pt: pd.DataFrame, split_name: str, ledger: list, B: int = 300):
    if len(pt) == 0:
        return {"n_pairs": 0}
    out = {"split": split_name, "n_pairs": int(len(pt))}
    out["n_with_denominator"] = int((pt["den"] > 0).sum())
    out["obs_joint"] = float((pt["h1"] * pt["h2"]).mean())
    out["exp_joint_product"] = float((pt["p1"] * pt["p2"]).mean())
    out["phi_pooled"] = float(pt["num"].sum() / pt["den"].sum())
    strata = {}
    for s, v in pt.groupby("stratum"):
        den = float(v["den"].sum())
        strata[s] = {
            "n_pairs": int(len(v)),
            "obs_joint": float((v["h1"] * v["h2"]).mean()),
            "exp_joint_product": float((v["p1"] * v["p2"]).mean()),
            "phi": float(v["num"].sum() / den) if den > 0 else None,
        }
        ledger.append(
            {
                "family": "pair_correlation_stratum",
                "variant": f"{split_name}|{s}",
                "split": split_name,
                "n": int(len(v)),
                "r": strata[s]["phi"],
            }
        )
    out["strata"] = strata
    # game-cluster bootstrap on pooled phi
    agg = pt.groupby("game")[["num", "den"]].sum()
    if len(agg) > 1:
        rng = np.random.default_rng(867)
        G = len(agg)
        nums = agg["num"].to_numpy()
        dens = agg["den"].to_numpy()
        idx = rng.integers(0, G, size=(B, G))
        phib = nums[idx].sum(1) / np.maximum(dens[idx].sum(1), 1e-12)
        vals = phib[np.isfinite(phib)]
        if len(vals) > 10:
            out["phi_ci_game"] = [
                float(np.percentile(vals, 2.5)),
                float(np.percentile(vals, 97.5)),
            ]
    # cross-market (exclude duplicate/nested same-market) pooled phi
    cross = pt[pt["stratum"].isin(["diff_stat_family", "same_stat_diff_player"])]
    out["cross_market_phi"] = (
        float(cross["num"].sum() / cross["den"].sum()) if len(cross) and cross["den"].sum() > 0 else None
    )
    out["cross_market_n_pairs"] = int(len(cross))
    return out


def rule_defs(train_cells):
    # Train-only selection: cells with n>=100 ranked by train net taker r
    elig = {c["hs_band_c"]: None for c in []}
    cells100 = [c for c in train_cells if c["n"] >= 100]
    best = max(cells100, key=lambda c: c["r"]) if cells100 else None
    pos = [c for c in cells100 if c["r"] > 1.0]

    def is_best(row):
        return best is not None and row["hsb"] == best["hs_band_c"] and row["askb"] == best["ask_band"]

    def is_pos(row):
        return any(row["hsb"] == c["hs_band_c"] and row["askb"] == c["ask_band"] for c in pos)

    rules = {
        "R0_all_legs": lambda d: pd.Series(True, index=d.index),
        "R1_hs_le_1c": lambda d: d["hs_c"] <= 1.0,
        "R2_hs_le_1.5c": lambda d: d["hs_c"] <= 1.5,
        "R3_ask_ge_90c": lambda d: d["askb"].isin(["90-92", "93-95"]),
        "R4_train_best_cell": lambda d: d.apply(is_best, axis=1),
        "R5_train_cells_r_gt_1": lambda d: d.apply(is_pos, axis=1),
        "R6_exclude_gt_5c": lambda d: d["hs_c"] <= 5.0,
    }
    sel_info = {
        "train_cells_n_ge_100": len(cells100),
        "best_cell": {"hs_band_c": best["hs_band_c"], "ask_band": best["ask_band"], "n": best["n"], "r": best["r"]} if best else None,
        "cells_r_gt_1": [
            {"hs_band_c": c["hs_band_c"], "ask_band": c["ask_band"], "n": c["n"], "r": c["r"]} for c in pos
        ],
    }
    return rules, sel_info


def main():
    ledger = []
    df = load_legs()
    data_audit = {
        "rows": int(len(df)),
        "cols": list(pd.DataFrame([json.loads(open(LEGS).readline())]).columns),
        "date_min": df["date"].min(),
        "date_max": df["date"].max(),
        "n_dates": int(df["date"].nunique()),
        "sports": df["sport"].value_counts().to_dict(),
        "splits": {
            sp: {
                "n": int((df["split"] == sp).sum()),
                "n_dates": int(df.loc[df["split"] == sp, "date"].nunique()),
                "n_games": int(df.loc[df["split"] == sp, "game"].nunique()),
                "date_min": df.loc[df["split"] == sp, "date"].min(),
                "date_max": df.loc[df["split"] == sp, "date"].max(),
            }
            for sp in ["train", "test", "holdout"]
        },
        "overall": summarize(df),
    }

    # ---------- 1. Cell tables ----------
    cells_by_split = {}
    for sp in ["train", "test", "holdout"]:
        d = df[df["split"] == sp]
        cells_by_split[sp] = build_cells(d, ledger, sp)

    pooled = {}
    for sp in ["train", "test", "holdout"]:
        d = df[df["split"] == sp]
        pooled[sp] = {
            "overall": summarize(d),
            "by_hs": {
                h: summarize(d[d["hsb"] == h]) for h in HS_LABELS if (d["hsb"] == h).any()
            },
            "by_ask": {
                a: summarize(d[d["askb"] == a]) for a in ASK_LABELS if (d["askb"] == a).any()
            },
        }
        for h in pooled[sp]["by_hs"]:
            ledger.append({"family": "pooled_hs", "variant": f"{sp}|{h}", "split": sp,
                           "n": pooled[sp]["by_hs"][h]["n"], "r": pooled[sp]["by_hs"][h]["r"]})
        for a in pooled[sp]["by_ask"]:
            ledger.append({"family": "pooled_ask", "variant": f"{sp}|{a}", "split": sp,
                           "n": pooled[sp]["by_ask"][a]["n"], "r": pooled[sp]["by_ask"][a]["r"]})

    # ---------- 2. Train-only rule selection & evaluation ----------
    rules, sel_info = rule_defs(cells_by_split["train"])
    rule_eval = {}
    for rname, fn in rules.items():
        rule_eval[rname] = {}
        for sp in ["train", "test", "holdout"]:
            d = df[df["split"] == sp]
            m = fn(d)
            sub = d[m]
            s = summarize(sub, "cost_taker")
            s_m = summarize(sub, "cost_maker")
            s_z = summarize(sub, "cost_zero")
            r = s.get("r", float("nan")) if s["n"] else float("nan")
            s["r_maker"] = s_m.get("r") if s_m["n"] else None
            s["r_zero"] = s_z.get("r") if s_z["n"] else None
            s["expected_return_taker"] = expected_returns(r) if s["n"] else {}
            s["loss_frontier"] = loss_frontier(r, s.get("mean_hit", 0), s.get("mean_cost", 1)) if s["n"] else {}
            rule_eval[rname][sp] = s
            if s["n"]:
                ledger.append({"family": "rule_eval", "variant": f"{rname}|{sp}|taker", "split": sp,
                               "n": s["n"], "r": r})
                ledger.append({"family": "rule_eval", "variant": f"{rname}|{sp}|maker_fee_stress", "split": sp,
                               "n": s["n"], "r": s["r_maker"]})
                ledger.append({"family": "rule_eval", "variant": f"{rname}|{sp}|zero_fee", "split": sp,
                               "n": s["n"], "r": s["r_zero"]})

    # ---------- 3. Empirical within-game correlation (train-selected p map) ----------
    tr = df[df["split"] == "train"].copy()
    cellhit = (
        tr.groupby(["hsb", "askb"])["outcome_hit"]
        .mean()
        .reset_index()
        .rename(columns={"outcome_hit": "p"})
    )
    train_overall_hit = float(tr["outcome_hit"].mean())
    pair_out = {}
    for sp in ["train", "test", "holdout"]:
        d = df[df["split"] == sp].merge(cellhit, on=["hsb", "askb"], how="left")
        d["p"] = d["p"].fillna(train_overall_hit)
        pt = build_pair_table(d)
        pair_out[sp] = icc_summary(pt, sp, ledger)
        if sp == "train":
            train_pairs = pt
    rho_pooled = pair_out["train"]["phi_pooled"]
    rho_cross = pair_out["train"]["cross_market_phi"]

    # ---------- 4. Break-even / correlated compounding ----------
    # Representative model parameters per split from test/holdout cells & overall.
    compound = {}
    for sp in ["test", "holdout"]:
        d = df[df["split"] == sp]
        s_all = summarize(d)
        p_all, c_all = s_all["mean_hit"], s_all["mean_cost"]
        comp = {
            "overall": {
                "p": p_all,
                "c_taker": c_all,
                "r_taker": s_all["r"],
                "independent_expected_return": expected_returns(s_all["r"]),
                "loss_frontier": loss_frontier(s_all["r"], p_all, c_all),
                "correlated": {},
            },
            "cells": {},
        }
        for rho in [0.0, 0.02, 0.05, 0.107]:
            comp["overall"]["correlated"][str(rho)] = {
                "N_be": break_even_correlated(p_all, c_all, rho),
                "ev_at_N": {str(n): correlated_ev(n, p_all, c_all, rho) for n in NS_GRID},
            }
            ledger.append({"family": "correlated_overall", "variant": f"{sp}|all|rho={rho}", "split": sp,
                           "n": int(len(d)), "r": correlated_ev(10, p_all, c_all, rho)})
        # mixed tickets: G games, k legs per game
        mix = {}
        for k in [2, 5, 10, 20]:
            entry = {}
            for rho in [0.0, 0.02, 0.05, 0.107]:
                # per-game expected return for k legs
                ev_game = correlated_ev(k, p_all, c_all, rho)
                # break-even in games G: ev_game^G >= 1
                if ev_game >= 1.0:
                    G_be = 1
                    N_be = k
                elif ev_game <= 0:
                    G_be = None
                    N_be = None
                else:
                    G_be = int(math.ceil(math.log(1.0) / math.log(ev_game))) if ev_game < 1 else 1
                    # log(1)=0 -> for ev<1, no finite G; break-even only if ev_game >=1
                    G_be = None
                    N_be = None
                entry[str(rho)] = {
                    "ev_per_game_ticket": ev_game,
                    "legs_per_game": k,
                    "break_even_legs": N_be,
                    "ev_at_N": {
                        str(n): float(ev_game ** (n / k))
                        for n in NS_GRID
                        if n % k == 0
                    },
                }
            mix[str(k)] = entry
        comp["mixed_k_per_game"] = mix
        # per-cell break-even and EV grid
        for hsb in HS_LABELS:
            for askb in ASK_LABELS:
                dd = d[(d["hsb"] == hsb) & (d["askb"] == askb)]
                if len(dd) < 20:
                    continue
                ss = summarize(dd)
                p, c = ss["mean_hit"], ss["mean_cost"]
                key = f"{hsb}|{askb}"
                comp["cells"][key] = {
                    "n": ss["n"],
                    "p": p,
                    "mean_ask": ss["mean_ask"],
                    "c_taker": c,
                    "r_taker": ss["r"],
                    "overpay_c": ss["overpay_c"],
                    "expected_return_independent": expected_returns(ss["r"]),
                    "loss_frontier": loss_frontier(ss["r"], p, c),
                    "N_be_corr": {str(rho): break_even_correlated(p, c, rho) for rho in [0.0, 0.02, 0.05, 0.107]},
                    "ev_corr_0.107_at_60_100_150": {
                        str(n): correlated_ev(n, p, c, 0.107) for n in [60, 100, 150]
                    },
                    "ev_corr_0.02_at_60_100_150": {
                        str(n): correlated_ev(n, p, c, 0.02) for n in [60, 100, 150]
                    },
                }
        compound[sp] = comp

    # ---------- 5. Pregame snapshot bid/ask path (descriptive, ET slate date) ----------
    snap_out = {}
    try:
        import pyarrow.parquet as pq

        pf = pq.ParquetFile(SNAP)
        et = ZoneInfo("America/New_York")
        chunks = []
        for batch in pf.iter_batches(
            batch_size=250000,
            columns=["game_start_utc", "minutes_to_tip", "bid", "ask", "sport", "side"],
        ):
            b = batch.to_pandas()
            ts = pd.to_datetime(b["game_start_utc"], utc=True)
            b["slate_et"] = ts.dt.tz_convert(et).dt.date.astype(str)
            b = b[b["slate_et"] <= "2026-12-26"]
            b = b[(b["ask"] >= 0.85) & (b["ask"] <= 0.95) & (b["bid"] >= 0)]
            if len(b) == 0:
                continue
            b["spread_c"] = ((b["ask"] - b["bid"]) * 100).round(0)
            b["bin"] = pd.cut(
                b["minutes_to_tip"],
                [0, 15, 30, 60, 120, 240, 480, 1441],
                labels=["0-15", "15-30", "30-60", "60-120", "120-240", "240-480", "480+"],
                right=True,
            ).astype(str)
            chunks.append(
                b.groupby("bin", observed=True)
                .agg(n=("spread_c", "size"), mean_spread_c=("spread_c", "mean"),
                     median_spread_c=("spread_c", "median"),
                     frac_1c=("spread_c", lambda x: float((x == 1).mean())))
                .reset_index()
            )
        if chunks:
            allc = pd.concat(chunks)
            agg = (
                allc.groupby("bin")
                .apply(
                    lambda x: pd.Series(
                        {
                            "n": float(x["n"].sum()),
                            "mean_spread_c": float(np.average(x["mean_spread_c"], weights=x["n"])),
                            "frac_1c": float(np.average(x["frac_1c"], weights=x["n"])),
                        }
                    )
                )
                .reset_index()
            )
            snap_out = {
                "note": "Descriptive only; Dec 2026 snapshot parquet, ET slate_date converted from game_start_utc; no rule fitted on this.",
                "n_quotes_ask_85_95_on_or_before_2026-12-26_ET": int(agg["n"].sum()),
                "by_minutes_to_tip": agg.to_dict("records"),
            }
    except Exception as e:  # keep analysis robust
        snap_out = {"error": repr(e)}

    # ---------- 6. Maker adverse-selection simulator (FBQ-400 reusable) ----------
    maker_out = {}
    try:
        sys.path.insert(0, str(SIM_DIR))
        import maker_fill_simulator as mfs

        sh = mfs.standardize_shadow_cache(SHADOW)
        for scope_name, scope in [
            ("all_asks", sh),
            ("ask_85_95", sh[(sh["ask"] >= 0.85) & (sh["ask"] <= 0.95)]),
        ]:
            maker_out[scope_name] = {"n": int(len(scope)), "n_games": int(scope["gid"].nunique()),
                                     "n_dates": int(scope["slate_date"].nunique())}
            for lim, fill in [("L_bid", "fill_bid"), ("L_1c", "fill_1c"), ("L_mid", "fill_mid")]:
                st = mfs.cell_stats(scope, lim, fill, B=400, seed=867, rate=FEE_MAKER)
                maker_out[scope_name][lim] = {
                    "point": st["point"] if st else None,
                    "ci_gid": st.get("ci_gid") if st else None,
                    "ci_date": st.get("ci_date") if st else None,
                }
                if st:
                    ledger.append({
                        "family": "maker_fill_sim",
                        "variant": f"{scope_name}|{lim}|{fill}",
                        "split": "holdout_shadow_dec2026",
                        "n": int(st["point"]["n"]),
                        "r": st["point"].get("roi_fill_ceil"),
                    })
    except Exception as e:
        maker_out = {"error": repr(e)}

    # ---------- 7. Ledger summary ----------
    led_df = pd.DataFrame(ledger)
    ledger_summary = {
        "total_variant_rows": int(len(led_df)),
        "by_family": led_df["family"].value_counts().to_dict(),
    }

    result = {
        "study": "FBQ-867",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "date_policy": "train<=2026-09-30; test 2026-10-01..2026-11-30; holdout 2026-12-01..2026-12-26; no rows on/after 2026-12-27 read.",
        "data_audit": data_audit,
        "fee_model": {
            "taker": "0.07*P*(1-P) per leg on ask P",
            "maker_stress": "0.0175*P*(1-P) per leg on ask P",
            "note": "Fee applied per leg; zero-fee sensitivity reported. correlation model is beta-binomial on per-game latent hit probability; ICC from train pairs.",
        },
        "cells_by_split": cells_by_split,
        "pooled": pooled,
        "train_selection": sel_info,
        "rule_eval": rule_eval,
        "pair_correlation": pair_out,
        "compound": compound,
        "snapshot_path": snap_out,
        "maker_adverse_selection_FBQ400": maker_out,
        "ledger_summary": ledger_summary,
        "ledger": ledger,
    }
    with open(OUT / "fbqx867_results.json", "w") as f:
        json.dump(result, f, indent=1, default=str)

    # concise prints
    print("DATA", json.dumps(data_audit["splits"]))
    print("OVERALL", {sp: round(pooled[sp]["overall"]["r"], 4) for sp in pooled})
    print("TRAIN SEL", json.dumps(sel_info))
    for rname in rules:
        print(
            "RULE",
            rname,
            {sp: (rule_eval[rname][sp]["n"], round(rule_eval[rname][sp].get("r", float("nan")), 4))
             for sp in ["train", "test", "holdout"]},
        )
    print("ICC", {sp: (pair_out[sp].get("n_pairs"), round(pair_out[sp].get("phi_pooled", float("nan")), 4),
                       round(pair_out[sp].get("cross_market_phi", float("nan")), 4) if pair_out[sp].get("cross_market_phi") is not None else None)
                  for sp in pair_out})
    for sp in ["test", "holdout"]:
        o = compound[sp]["overall"]
        print("COMPOUND", sp, "r", round(o["r_taker"], 4),
              "EV N=60,100,150", {k: round(o["independent_expected_return"][str(k)], 4) for k in [60, 100, 150]})
        print("  corr rho=0.02 Nbe", o["correlated"]["0.02"]["N_be"],
              "rho=0.107 Nbe", o["correlated"]["0.107"]["N_be"],
              "EV150 rho.107", round(o["correlated"]["0.107"]["ev_at_N"]["150"], 4))
    print("LEDGER", ledger_summary)
    print("SNAP", json.dumps(snap_out)[:400])
    if "error" not in maker_out:
        for sc in maker_out:
            if isinstance(maker_out[sc], dict) and "L_bid" in maker_out[sc]:
                pt = maker_out[sc]["L_bid"]["point"]
                print("MAKER", sc, "n", pt["n"], "fill", round(pt["fill_rate"], 4),
                      "hit_fill", round(pt["y_fill"], 4), "adv_vs_all", round(pt["adverse_vs_all"], 4),
                      "rma_fill", round(pt["realized_minus_ask"], 4), "roi_fill", round(pt["roi_fill_ceil"], 4))
    else:
        print("MAKER ERROR", maker_out["error"])


if __name__ == "__main__":
    main()
