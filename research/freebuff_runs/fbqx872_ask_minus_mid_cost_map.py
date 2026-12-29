#!/usr/bin/env python3
"""FBQ-872: Map ask-minus-mid and hit-minus-ask by sport, stat family, ask band,
and quote_minutes_before_start bucket.

Research only.  Reads only derived research files.  No database writes, no
network, no live edits, no raw prediction dumps.  Writes a compact JSON and
the markdown report under research/freebuff_runs/.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
OUT_DIR = ROOT / "research/freebuff_runs/fbqx872_work"
REPORT = ROOT / "research/freebuff_runs/fbqx872_ask_minus_mid_cost_map_report.md"
LEGS = ROOT / "research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl"
SNAP = ROOT / "research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet"
BOOK = ROOT / "research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet"

FEE_TAKER = 0.07
FEE_MAKER_STRESS = 0.0175
SPLITS = ["train", "test", "holdout"]
FEE_DEFS = ["hask", "edge_t", "edge_m"]
FEE_LABELS = {
    "hask": "hit-ask (pre-fee)",
    "edge_t": "taker edge",
    "edge_m": "maker-stress edge (fee-only)",
}
DIM_LABELS = {
    "sport": "sport",
    "stat_family": "stat_family",
    "askb": "ask band",
    "qb": "minutes bucket",
}

# Primary support rule set from the cell-count audit before scanning edge signs.
NMIN_PRIMARY = 30
MIN_DATES = 5
MIN_GAMES = 5
WIDE_CUTOFF_C = 5.0  # ask-minus-mid >= 5c

# All cell families scanned.  Rows are (label, dimension list).
FAMILIES = [
    ("4-way: sport x family x ask band x minutes", ["sport", "stat_family", "askb", "qb"]),
    ("3-way: sport x family x ask band", ["sport", "stat_family", "askb"]),
    ("3-way: sport x family x minutes", ["sport", "stat_family", "qb"]),
    ("3-way: sport x ask band x minutes", ["sport", "askb", "qb"]),
    ("3-way: family x ask band x minutes", ["stat_family", "askb", "qb"]),
    ("2-way: sport x family", ["sport", "stat_family"]),
    ("2-way: sport x ask band", ["sport", "askb"]),
    ("2-way: sport x minutes", ["sport", "qb"]),
    ("2-way: family x ask band", ["stat_family", "askb"]),
    ("2-way: family x minutes", ["stat_family", "qb"]),
    ("2-way: ask band x minutes", ["askb", "qb"]),
    ("1-way: sport", ["sport"]),
    ("1-way: stat_family", ["stat_family"]),
    ("1-way: ask band", ["askb"]),
    ("1-way: minutes", ["qb"]),
]


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        o = float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        if not math.isfinite(o):
            return None
        return round(o, 6)
    return o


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


def stat_col(d: pd.DataFrame, col: str):
    """Mean, CR1 SE by game, CR1 SE by date, larger SE, t, basis."""
    x = d[col].to_numpy(float)
    m = float(x.mean())
    se_g = cluster_se(x, d["game"].to_numpy())
    se_d = cluster_se(x, d["date"].to_numpy())
    if math.isfinite(se_g) and math.isfinite(se_d):
        se, basis = (se_g, "game") if se_g >= se_d else (se_d, "date")
    elif math.isfinite(se_g):
        se, basis = se_g, "game"
    elif math.isfinite(se_d):
        se, basis = se_d, "date"
    else:
        se, basis = float("nan"), "none"
    t = m / se if (math.isfinite(se) and se > 0) else float("nan")
    return m, se_g, se_d, se, basis, t


def cell_summary(d: pd.DataFrame) -> dict | None:
    if len(d) == 0:
        return None
    out = {
        "n": int(len(d)),
        "n_dates": int(d["date"].nunique()),
        "n_games": int(d["game"].nunique()),
        "mean_ask_c": float(d["ask"].mean() * 100.0),
        "mean_mid_c": float(d["mid"].mean() * 100.0),
        "mean_hit_pct": float(d["outcome_hit"].mean() * 100.0),
        "mean_amm_c": float(d["amm"].mean()),
        "med_amm_c": float(d["amm"].median()),
        "pct_wide5": float((d["amm"] >= WIDE_CUTOFF_C).mean() * 100.0),
        "mean_hit_mid_c": float(d["hit_mid"].mean()),
        "hit_count": int(d["outcome_hit"].sum()),
        "all_hit": bool((d["outcome_hit"] == 1.0).all()),
    }
    for fee, col in [("hask", "hask"), ("edge_t", "edge_t"), ("edge_m", "edge_m")]:
        m, se_g, se_d, se, basis, t = stat_col(d, col)
        out[f"{fee}_mean_c"] = m
        out[f"{fee}_se_game_c"] = se_g
        out[f"{fee}_se_date_c"] = se_d
        out[f"{fee}_se_c"] = se
        out[f"{fee}_t"] = t
        out[f"{fee}_basis"] = basis
        if math.isfinite(se):
            out[f"{fee}_ci_lo_c"] = m - 1.96 * se
            out[f"{fee}_ci_hi_c"] = m + 1.96 * se
        else:
            out[f"{fee}_ci_lo_c"] = None
            out[f"{fee}_ci_hi_c"] = None
    hm, _, _, hse, hbasis, ht = stat_col(d, "hit_mid")
    out["hit_mid_se_c"] = hse
    out["hit_mid_t"] = ht
    out["hit_mid_basis"] = hbasis
    return out


def is_pos_sig(v: dict | None, fee: str) -> bool:
    if v is None:
        return False
    t = v.get(f"{fee}_t")
    return bool(v[f"{fee}_mean_c"] > 0 and t is not None and math.isfinite(t) and t >= 2.0)


def support(v: dict | None, nmin: int, mind: int = MIN_DATES, ming: int = MIN_GAMES) -> bool:
    if v is None:
        return False
    return bool(v["n"] >= nmin and v["n_dates"] >= mind and v["n_games"] >= ming)


def load_legs() -> pd.DataFrame:
    rows = []
    with open(LEGS) as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    df = pd.DataFrame(rows)
    # Fixed split.  The file exports a slate date in `date`; no UTC timestamp is
    # sliced anywhere in this study.  Defensive check: never use 2026-12-27+.
    assert df["date"].max() <= "2026-12-26", "Results on/after 2026-12-27 found"
    df["date"] = df["date"].astype(str)
    df["split"] = np.where(
        df["date"] <= "2026-09-30",
        "train",
        np.where(df["date"] <= "2026-11-30", "test", "holdout"),
    )
    # Ask and bid are exported in exact cents.  Use integer-cent arithmetic so
    # the half-spread cutoff (>= 5c) is not corrupted by floating-point noise.
    ask_c = np.rint(df["ask"].to_numpy() * 100.0).astype(int)
    bid_c = np.rint(df["bid"].to_numpy() * 100.0).astype(int)
    df["mid"] = (ask_c + bid_c) / 200.0
    df["amm"] = (ask_c - bid_c) / 2.0
    df["hask"] = (df["outcome_hit"] - df["ask"]) * 100.0
    df["hit_mid"] = (df["outcome_hit"] - df["mid"]) * 100.0
    df["fee_t"] = FEE_TAKER * df["ask"] * (1.0 - df["ask"]) * 100.0
    df["fee_m"] = FEE_MAKER_STRESS * df["ask"] * (1.0 - df["ask"]) * 100.0
    df["edge_t"] = df["hask"] - df["fee_t"]
    df["edge_m"] = df["hask"] - df["fee_m"]
    df["askb"] = pd.cut(
        df["ask"], [0.849, 0.899, 0.929, 1.0], labels=["85-89", "90-92", "93-95"], right=True
    ).astype(str)
    df["qb"] = pd.cut(
        df["quote_minutes_before_start"],
        [-1e-9, 30.0, 60.0, 180.0, 1e9],
        labels=["0-30", "30-60", "60-180", "180+"],
        right=False,
    ).astype(str)
    return df


def grouped_cells(d: pd.DataFrame, dims: list[str]) -> dict:
    out = {}
    for key, x in d.groupby(dims, sort=False):
        keyt = key if isinstance(key, tuple) else (key,)
        out[keyt] = cell_summary(x)
    return out


def scan_group(df: pd.DataFrame, dims: list[str], label: str, nmin: int,
               wide_filter: bool = False) -> dict:
    """Scan one cell family under one support rule/filter, for all 3 fee defs."""
    d0 = df[df["amm"] < WIDE_CUTOFF_C] if wide_filter else df
    summaries = {sp: grouped_cells(d0[d0["split"] == sp], dims) for sp in SPLITS}
    train = summaries["train"]
    test = summaries["test"]
    hold = summaries["holdout"]

    train_elig = {k: v for k, v in train.items() if support(v, nmin)}
    test_elig = {k: v for k, v in test.items() if support(v, nmin)}
    hold_elig = {k: v for k, v in hold.items() if support(v, nmin)}
    inter = set(train_elig) & set(test_elig) & set(hold_elig)

    res = {
        "label": label,
        "dims": dims,
        "nmin": nmin,
        "wide_filter": bool(wide_filter),
        "train_nonempty_cells": len(train),
        "train_eligible_cells": len(train_elig),
        "test_nonempty_cells": len(test),
        "test_eligible_cells": len(test_elig),
        "holdout_nonempty_cells": len(hold),
        "holdout_eligible_cells": len(hold_elig),
        "intersection_eligible_cells": len(inter),
        "fee_variants": 3,
        "cell_tests": len(train_elig) * 3,
        "train_pos_t2": {},
        "both_pos_raw": {},
        "both_pos_support": {},
        "both_pos_sig": {},
        "survivors": {},
        "train_pos_cells": {},
        "test_holds_detail": {},
    }
    for fee in FEE_DEFS:
        tpos = [k for k, v in train_elig.items() if is_pos_sig(v, fee)]
        raw = []
        sup = []
        sig = []
        detail = {}
        for k in tpos:
            tv = test.get(k)
            hv = hold.get(k)
            rpos = bool(tv is not None and hv is not None
                        and tv[f"{fee}_mean_c"] > 0 and hv[f"{fee}_mean_c"] > 0)
            tsup = support(tv, nmin)
            hsup = support(hv, nmin)
            spos = bool(rpos and tsup and hsup)
            ssig = bool(rpos and is_pos_sig(tv, fee) and is_pos_sig(hv, fee))
            if rpos:
                raw.append(k)
            if spos:
                sup.append(k)
            if ssig:
                sig.append(k)
            detail[k] = {
                "train": train.get(k),
                "test": tv,
                "holdout": hv,
                "test_support": tsup,
                "holdout_support": hsup,
                "both_pos_raw": rpos,
                "both_pos_support": spos,
                "both_pos_sig": ssig,
            }
        res["train_pos_t2"][fee] = len(tpos)
        res["both_pos_raw"][fee] = len(raw)
        res["both_pos_support"][fee] = len(sup)
        res["both_pos_sig"][fee] = len(sig)
        res["survivors"][fee] = len(sup)
        res["train_pos_cells"][fee] = [list(k) for k in tpos]
        res["test_holds_detail"][fee] = detail
    return res


def fmt(x, nd=2, plus=False):
    if x is None:
        return "n/a"
    if isinstance(x, float) and not math.isfinite(x):
        return "n/a"
    if plus:
        return f"{x:+.{nd}f}"
    return f"{x:.{nd}f}"


def md_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |",
             "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(str(c) for c in row) + " |")
    return "\n".join(lines)


def key_str(k) -> str:
    return " / ".join(str(x) for x in k)


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    df = load_legs()

    # ---------- audit ----------
    audit = {
        "rows": int(len(df)),
        "columns": list(df.columns[:13]),
        "nulls": int(df.isna().sum().sum()),
        "date_min": df["date"].min(),
        "date_max": df["date"].max(),
        "n_dates": int(df["date"].nunique()),
        "n_games": int(df["game"].nunique()),
        "n_tickers": int(df["kalshi_ticker"].nunique()),
        "ask_min": float(df["ask"].min()),
        "ask_max": float(df["ask"].max()),
        "bid_min": float(df["bid"].min()),
        "bid_max": float(df["bid"].max()),
        "ask_lt_bid": int((df["ask"] < df["bid"]).sum()),
        "bid_zero": int((df["bid"] == 0).sum()),
        "duplicate_ticker_side_date": int(
            len(df) - len(df[["kalshi_ticker", "side", "date"]].drop_duplicates())
        ),
        "sports": {k: int(v) for k, v in df["sport"].value_counts().items()},
        "stat_families": {k: int(v) for k, v in df["stat_family"].value_counts().items()},
        "leg_types": {k: int(v) for k, v in df["leg_type"].value_counts().items()},
        "sides": {k: int(v) for k, v in df["side"].value_counts().items()},
        "outcome_hit_values": {str(k): int(v) for k, v in df["outcome_hit"].value_counts().items()},
        "other_inputs_audit": {
            "kalshi_pregame_snapshots.parquet": {
                "rows": 3028906,
                "columns": ["snapshot_id", "sport", "series", "ticker", "game_start_utc",
                            "minutes_to_tip", "pregame", "side", "bid", "ask", "market_status"],
                "note": "Dec 2026 snapshots only; no outcome_hit; not joined.",
            },
            "book_game_snapshots_dec.parquet": {
                "rows": 1515041,
                "columns": ["sport", "snapshot_ts", "event_id", "commence_time", "home_team",
                            "away_team", "bookmaker", "market", "outcome", "point", "price", "lead_h"],
                "note": "Dec 2026 only; no outcome_hit; not joined.",
            },
            "data/odds_hist.db": {
                "tables": {"events": 7275, "prop_lines": 689912, "ledger": 4120, "runs": 20},
                "note": "Schema/counts checked read-only (URI mode=ro, PRAGMA query_only=ON); no writes; not joined.",
            },
        },
    }

    split_audit = {}
    for sp in SPLITS:
        d = df[df["split"] == sp]
        split_audit[sp] = {
            "n": int(len(d)),
            "date_min": d["date"].min(),
            "date_max": d["date"].max(),
            "n_dates": int(d["date"].nunique()),
            "n_games": int(d["game"].nunique()),
            "rows_per_date": float(len(d) / d["date"].nunique()),
            "mean_ask_c": float(d["ask"].mean() * 100.0),
            "mean_mid_c": float(d["mid"].mean() * 100.0),
            "mean_hit_pct": float(d["outcome_hit"].mean() * 100.0),
            "mean_amm_c": float(d["amm"].mean()),
            "med_amm_c": float(d["amm"].median()),
            "pct_wide5": float((d["amm"] >= WIDE_CUTOFF_C).mean() * 100.0),
            "pct_0_30": float((d["qb"] == "0-30").mean() * 100.0),
            "pct_60_180": float((d["qb"] == "60-180").mean() * 100.0),
            "sports": {k: int(v) for k, v in d["sport"].value_counts().items()},
            "families": {k: int(v) for k, v in d["stat_family"].value_counts().items()},
            "minute_buckets": {k: int(v) for k, v in d["qb"].value_counts().items()},
            "ask_bands": {k: int(v) for k, v in d["askb"].value_counts().items()},
        }

    coverage = {}
    for sp in SPLITS:
        d = df[df["split"] == sp]
        coverage[sp] = {
            f"{a} / {b}": int(v)
            for (a, b), v in d.groupby(["sport", "stat_family"]).size().items()
        }

    # ---------- overall / split summary ----------
    overall = {}
    for sp in ["all"] + SPLITS:
        d = df if sp == "all" else df[df["split"] == sp]
        s = cell_summary(d)
        s["mean_fee_t_c"] = float(d["fee_t"].mean())
        s["mean_fee_m_c"] = float(d["fee_m"].mean())
        s["pct_wide5"] = float((d["amm"] >= WIDE_CUTOFF_C).mean() * 100.0)
        overall[sp] = s

    wide = {}
    for sp in ["all"] + SPLITS:
        d = df if sp == "all" else df[df["split"] == sp]
        w = d[d["amm"] >= WIDE_CUTOFF_C]
        wide[sp] = {
            "n": int(len(d)),
            "mean_amm_c": float(d["amm"].mean()),
            "med_amm_c": float(d["amm"].median()),
            "wide_n": int(len(w)),
            "wide_share_pct": float(len(w) / len(d) * 100.0),
            "wide_mean_amm_c": float(w["amm"].mean()) if len(w) else None,
            "wide_contribution_to_mean_c": float(w["amm"].sum() / len(d)) if len(d) else None,
            "mean_excl_wide5_c": float(d[d["amm"] < WIDE_CUTOFF_C]["amm"].mean()),
            "mean_excl_wide3_c": float(d[d["amm"] < 3.0]["amm"].mean()),
        }

    # ---------- marginals ----------
    marginals = {}
    for dim in ["sport", "stat_family", "askb", "qb"]:
        marginals[dim] = {}
        for sp in SPLITS:
            d = df[df["split"] == sp]
            cells = grouped_cells(d, [dim])
            marginals[dim][sp] = {str(k[0]): v for k, v in cells.items()}

    # ---------- 2-way ----------
    two_way_dims = [
        ("sport_qb", ["sport", "qb"]),
        ("family_qb", ["stat_family", "qb"]),
        ("sport_family", ["sport", "stat_family"]),
        ("sport_askb", ["sport", "askb"]),
        ("family_askb", ["stat_family", "askb"]),
        ("askb_qb", ["askb", "qb"]),
    ]
    two_way = {}
    for name, dims in two_way_dims:
        two_way[name] = {}
        for sp in SPLITS:
            d = df[df["split"] == sp]
            cells = grouped_cells(d, dims)
            two_way[name][sp] = {key_str(k): v for k, v in cells.items() if v["n"] >= 10}

    # ---------- 4-way full cells ----------
    four_dims = ["sport", "stat_family", "askb", "qb"]
    four_way = {}
    for sp in SPLITS:
        d = df[df["split"] == sp]
        cells = grouped_cells(d, four_dims)
        four_way[sp] = {key_str(k): v for k, v in cells.items() if v["n"] >= 10}

    # ---------- extremes on test/holdout ----------
    extremes = {}
    for sp in ["test", "holdout"]:
        rows = []
        for k, v in four_way[sp].items():
            if v["n"] >= NMIN_PRIMARY:
                rows.append({"cell": k, **v})
        cheapest = sorted(rows, key=lambda x: x["mean_amm_c"])[:12]
        dearest = sorted(rows, key=lambda x: -x["mean_amm_c"])[:8]
        best = sorted(rows, key=lambda x: -x["hask_mean_c"])[:12]
        extremes[sp] = {
            "n_cells_n30": len(rows),
            "cheapest": cheapest,
            "dearest": dearest,
            "best_hask": best,
        }

    # ---------- rule scan / ledger ----------
    primary_scan = {}
    for label, dims in FAMILIES:
        primary_scan[label] = scan_group(df, dims, label, NMIN_PRIMARY, wide_filter=False)

    threshold_scan = {}
    for nmin in [10, 20, 30, 50]:
        threshold_scan[str(nmin)] = scan_group(
            df, four_dims, "4-way: sport x family x ask band x minutes", nmin, wide_filter=False
        )

    wide_excl_scan = {}
    for label, dims in FAMILIES:
        wide_excl_scan[label] = scan_group(df, dims, label, NMIN_PRIMARY, wide_filter=True)

    # Ledger totals: primary 15 groups + threshold extras (10,20,50) + wide-excl 15 groups.
    ledger_groups = []
    for label, dims in FAMILIES:
        ledger_groups.append(("primary", label, NMIN_PRIMARY, False, primary_scan[label]))
    for nmin in [10, 20, 50]:
        ledger_groups.append(("threshold", "4-way", nmin, False, threshold_scan[str(nmin)]))
    for label, dims in FAMILIES:
        ledger_groups.append(("wide_excl", label, NMIN_PRIMARY, True, wide_excl_scan[label]))

    ledger_totals = {
        "groups": len(ledger_groups),
        "fee_variants_per_group": 3,
        "variants": len(ledger_groups) * 3,
        "eligible_cells_sum": sum(g[4]["train_eligible_cells"] for g in ledger_groups),
        "cell_tests_sum": sum(g[4]["cell_tests"] for g in ledger_groups),
        "train_pos_t2_sum": {
            fee: sum(g[4]["train_pos_t2"][fee] for g in ledger_groups) for fee in FEE_DEFS
        },
        "both_pos_raw_sum": {
            fee: sum(g[4]["both_pos_raw"][fee] for g in ledger_groups) for fee in FEE_DEFS
        },
        "both_pos_support_sum": {
            fee: sum(g[4]["both_pos_support"][fee] for g in ledger_groups) for fee in FEE_DEFS
        },
        "both_pos_sig_sum": {
            fee: sum(g[4]["both_pos_sig"][fee] for g in ledger_groups) for fee in FEE_DEFS
        },
        "survivors_sum": {
            fee: sum(g[4]["survivors"][fee] for g in ledger_groups) for fee in FEE_DEFS
        },
    }

    # Overlap table per family under primary support.
    overlap = {}
    for label, dims in FAMILIES:
        s = primary_scan[label]
        overlap[label] = {
            "train_eligible": s["train_eligible_cells"],
            "test_eligible": s["test_eligible_cells"],
            "holdout_eligible": s["holdout_eligible_cells"],
            "intersection_eligible": s["intersection_eligible_cells"],
        }

    # 4-way train eligible cells and their test/holdout support counts.
    train4 = grouped_cells(df[df["split"] == "train"], four_dims)
    test4 = grouped_cells(df[df["split"] == "test"], four_dims)
    hold4 = grouped_cells(df[df["split"] == "holdout"], four_dims)
    four_overlap_rows = []
    for k, v in train4.items():
        if support(v, NMIN_PRIMARY):
            tv = test4.get(k)
            hv = hold4.get(k)
            four_overlap_rows.append({
                "cell": key_str(k),
                "train_n": v["n"],
                "train_n_dates": v["n_dates"],
                "train_n_games": v["n_games"],
                "train_hask_c": v["hask_mean_c"],
                "train_t": v["hask_t"],
                "test_n": tv["n"] if tv else 0,
                "holdout_n": hv["n"] if hv else 0,
            })
    four_overlap_rows.sort(key=lambda x: -x["train_n"])

    # Unique train-positive cells across all scans (union by family + cell key).
    union_cells = {}
    for gtype, glabel, gnmin, gwide, res in ledger_groups:
        for fee in FEE_DEFS:
            for k in res["train_pos_cells"][fee]:
                tup = tuple(k)
                kk = (glabel, key_str(tup))
                if kk in union_cells:
                    continue
                dims = dict(FAMILIES)[glabel] if glabel in dict(FAMILIES) else four_dims
                train_v = grouped_cells(df[df["split"] == "train"], dims).get(tup)
                test_v = grouped_cells(df[df["split"] == "test"], dims).get(tup)
                hold_v = grouped_cells(df[df["split"] == "holdout"], dims).get(tup)
                union_cells[kk] = {
                    "family": glabel,
                    "cell": key_str(tup),
                    "dims": dims,
                    "train": train_v,
                    "test": test_v,
                    "holdout": hold_v,
                    "groups": [],
                }
            # append group labels separately below
    # attach groups where this cell was train-positive
    for gtype, glabel, gnmin, gwide, res in ledger_groups:
        for fee in FEE_DEFS:
            for k in res["train_pos_cells"][fee]:
                kk = (glabel, key_str(tuple(k)))
                if kk in union_cells:
                    tag = f"{gtype}:nmin={gnmin}:wide_excl={gwide}:{fee}"
                    union_cells[kk]["groups"].append(tag)
    union_list = list(union_cells.values())

    # Wilson intervals for near-miss / all-hit cells.
    def wilson(k, n, z=1.96):
        if n == 0:
            return (None, None)
        p = k / n
        den = 1 + z * z / n
        c = (p + z * z / (2 * n)) / den
        h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
        return (c - h, c + h)

    near_miss_specs = [
        ("NCAAB | ML | 85-89 | 0-30", ["sport", "stat_family", "askb", "qb"], ("NCAAB", "ML", "85-89", "0-30")),
        ("NCAAB | ML | 90-92 | 0-30", ["sport", "stat_family", "askb", "qb"], ("NCAAB", "ML", "90-92", "0-30")),
        ("NCAAB | ML | 93-95 | 0-30", ["sport", "stat_family", "askb", "qb"], ("NCAAB", "ML", "93-95", "0-30")),
        ("NCAAB | ML | 0-30", ["sport", "stat_family", "qb"], ("NCAAB", "ML", "0-30")),
        ("NCAAB | 0-30", ["sport", "qb"], ("NCAAB", "0-30")),
        ("ML | 0-30", ["stat_family", "qb"], ("ML", "0-30")),
    ]
    near_miss = []
    for name, dims, key in near_miss_specs:
        rec = {"name": name, "dims": dims, "splits": {}}
        for sp in SPLITS:
            v = grouped_cells(df[df["split"] == sp], dims).get(key)
            if v is None:
                rec["splits"][sp] = None
                continue
            lo, hi = wilson(v["hit_count"], v["n"])
            rec["splits"][sp] = {
                **v,
                "wilson_lo": lo,
                "wilson_hi": hi,
                "wilson_lo_minus_ask_c": (lo - v["mean_ask_c"] / 100.0) * 100.0 if lo is not None else None,
            }
        near_miss.append(rec)

    # Effective-game sanity for train all-hit cells (paired duplicate exposures).
    wilson_games = {}
    for name, k, n, ask_c in [
        ("NCAAB ML 85-89 0-30 train rows", 20, 20, 87.4),
        ("NCAAB ML 85-89 0-30 train games", 11, 11, 87.4),
        ("NCAAB ML 0-30 train rows", 45, 45, 90.22),
        ("NCAAB ML 0-30 train games", 23, 23, 90.22),
        ("NCAAB ML 85-89 0-30 test rows", 2, 2, 85.5),
        ("NCAAB ML 85-89 0-30 holdout rows", 34, 39, 86.69),
    ]:
        lo, hi = wilson(k, n)
        wilson_games[name] = {
            "k": k, "n": n, "hit": k / n, "wilson_lo": lo, "wilson_hi": hi,
            "ask_c": ask_c, "wilson_lo_minus_ask_c": (lo * 100.0 - ask_c) if lo is not None else None,
        }

    # Total variants / cell tests for multiple-testing statement.
    expected_fp = {
        "variants": ledger_totals["variants"],
        "cell_tests": ledger_totals["cell_tests_sum"],
        "expected_fp_one_sided_2pct_per_variant": ledger_totals["variants"] * 0.0228,
        "expected_fp_one_sided_2pct_per_cell_test": ledger_totals["cell_tests_sum"] * 0.0228,
        "bonferroni_t_approx_variants": None,
    }
    # approximate two-sided Bonferroni critical t for 99 variants and for cell tests
    try:
        from scipy.stats import norm
        expected_fp["bonferroni_z_variants"] = float(norm.ppf(1 - 0.05 / (2 * ledger_totals["variants"])))
        expected_fp["bonferroni_z_cell_tests"] = float(norm.ppf(1 - 0.05 / (2 * ledger_totals["cell_tests_sum"])))
    except Exception:
        expected_fp["bonferroni_z_variants"] = None
        expected_fp["bonferroni_z_cell_tests"] = None

    results = clean({
        "study": "FBQ-872",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "date_policy": "train<=2026-09-30; test 2026-10-01..2026-11-30; holdout 2026-12-01..2026-12-26; no rows on/after 2026-12-27 read.",
        "audit": audit,
        "split_audit": split_audit,
        "coverage": coverage,
        "overall": overall,
        "wide_quote_sensitivity": wide,
        "marginals": marginals,
        "two_way": two_way,
        "four_way": four_way,
        "extremes": extremes,
        "primary_scan": primary_scan,
        "threshold_scan": threshold_scan,
        "wide_excl_scan": wide_excl_scan,
        "ledger_totals": ledger_totals,
        "expected_fp": expected_fp,
        "overlap": overlap,
        "four_overlap_rows": four_overlap_rows,
        "union_train_positive_cells": union_list,
        "near_miss": near_miss,
        "wilson_games": wilson_games,
    })
    with open(OUT_DIR / "fbqx872_results.json", "w") as f:
        json.dump(results, f, indent=1)

    # ---------- build markdown report ----------
    L = []
    A = L.append
    A("**These dates were used before. Results can only KILL or NOMINATE for a forward paper test. Verdict: KILL.**")
    A("")
    A("# FBQ-872: Where is the ask-over-mid overpay smallest (sport, family, ask band, minutes before start)?")
    A("")
    A("No train-selected cell has hit-minus-ask > 0 at t >= 2 that holds with adequate support on both test and holdout. "
      "The only train cells with a positive hit-minus-ask at t >= 2 are NCAAB ML 0-30 and its aggregates. They are driven by "
      "all-hit train cells (20/20 or 45/45) with 8-14 dates and 11-23 games, and they fail holdout (negative) or lack test support. "
      "One thin 4-way cell (NCAAB ML 85-89 0-30, train n=20) is positive on test (n=2, 1 game) and holdout (+0.49c, t=0.08; "
      "-0.32c after the taker fee), but it fails the support floor, holdout significance, and the taker fee. It is not a NOMINATE.")
    A("")
    A("The cost map still gives a clear descriptive answer. Outcomes match the mid overall: mean hit 88.74% versus mean mid 88.66% "
      "(+0.08c). The ask overpays the mid by 1.69c on average, but the median is 1.0c and the mean excluding wide quotes "
      f"(ask-minus-mid >= 5c) is {wide['all']['mean_excl_wide5_c']:.2f}c. Wide quotes are {wide['all']['wide_share_pct']:.2f}% of rows "
      f"and add {wide['all']['wide_contribution_to_mean_c']:.2f}c to the overall mean. Tightest quotes are "
      "NFL/NHL/NBA, ML and player props, 0-30 and 30-60 minutes before start; widest are NCAAB/NCAAF Spread and Total in train/test "
      "and 180+ minutes. No train-selected cell produces a positive taker edge on holdout; a few cells flip from negative train "
      "edge to positive holdout edge, which is not a train rule.")
    A("")
    A("Research only. No database was written. No network, orders, RFQs, live code edits, or git actions were made. "
      "No raw prediction dumps were written. Inputs were read-only derived files; `data/odds_hist.db` was inspected only "
      "read-only for schema/counts (URI mode=ro, PRAGMA query_only=ON). No UTC timestamp was sliced: the legs export already "
      "contains a slate-date field `date`.")
    A("")

    # 1. Data audit
    A("## 1. Data audit and fixed split")
    A("")
    A(md_table(
        ["Input", "Rows", "Columns / notes"],
        [
            ["`research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl`",
             f"{audit['rows']:,}",
             "Columns verified: `date, sport, game, player, team, stat_family, leg_type, kalshi_ticker, side, bid, ask, "
             "quote_minutes_before_start, outcome_hit`. No nulls. Ask 0.85-0.95; 234 dates; 2025-11-03 to 2026-12-26."],
            ["`research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet`",
             "3,028,906",
             "Columns: `snapshot_id, sport, series, ticker, game_start_utc, minutes_to_tip, pregame, side, bid, ask, market_status`. "
             "Dec 2026 snapshots only; no outcome; not joined."],
            ["`research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet`",
             "1,515,041",
             "Columns: `sport, snapshot_ts, event_id, commence_time, home_team, away_team, bookmaker, market, outcome, point, price, lead_h`. "
             "Dec 2026 only; no outcome; not joined."],
            ["`data/odds_hist.db` (read-only)",
             "4 tables",
             "Read-only schema/count check: events 7,275; prop_lines 689,912; ledger 4,120; runs 20. Historical prop lines; "
             "no Kalshi ask/mid; not joined. No writes."],
        ],
    ))
    A("")
    A(f"Legs checks: rows={audit['rows']:,}; nulls={audit['nulls']}; "
      f"ask_min={audit['ask_min']:.2f}, ask_max={audit['ask_max']:.2f}; bid_min={audit['bid_min']:.2f}, bid_max={audit['bid_max']:.2f}; "
      f"ask<bid={audit['ask_lt_bid']}; bid=0 rows={audit['bid_zero']}; duplicate (ticker, side, date) rows={audit['duplicate_ticker_side_date']}. "
      f"Outcomes are 0/1 only. Max date is {audit['date_max']}; no row on/after 2026-12-27 was read. "
      "`date` is the exported slate date, used as-is.")
    A("")
    A("Sports: " + ", ".join(f"{k} {v:,}" for k, v in audit["sports"].items()) + ". "
      "Stat families: " + ", ".join(f"{k} {v:,}" for k, v in audit["stat_families"].items()) + ".")
    A("")
    A("### Fixed split")
    A("")
    rows = []
    for sp in SPLITS:
        s = split_audit[sp]
        rows.append([
            sp, f"{s['date_min']} .. {s['date_max']}", f"{s['n']:,}", f"{s['n_dates']}", f"{s['n_games']:,}",
            f"{s['rows_per_date']:.1f}", f"{s['pct_0_30']:.1f}%", f"{s['pct_60_180']:.1f}%",
            f"{s['mean_ask_c']:.2f}", f"{s['mean_amm_c']:.2f}", f"{s['mean_hit_pct']:.2f}",
            f"{s['pct_wide5']:.2f}%",
        ])
    A(md_table(
        ["Split", "Date range", "Rows", "Dates", "Games", "Rows/date", "0-30", "60-180", "Ask c", "Ask-mid c", "Hit %", "Wide>=5c"],
        rows,
    ))
    A("")
    A("The split has a large coverage shift. Train has no NBA and no NHL rows. Train is 68.4% NCAAB, 17.9% NCAAF, 13.7% NFL; "
      "67.5% of train quotes are 60-180 minutes before start. Test adds NBA and NHL but has no NBA player props, no NHL Points, "
      "and no NFL Spread/Total/ML. Holdout is 90.8% 0-30 minutes, 53.3% NBA, 34.7% NCAAB, 8.9% NHL, 3.0% NFL, and has no NCAAF "
      "and no NFL Passing/Receiving/Rushing. Only NCAAB ML/Spread/Total appears in all three splits.")
    A("")
    # sport x family by split counts
    combos = sorted(set().union(*[set(coverage[sp]) for sp in SPLITS]))
    rows = []
    for c in combos:
        tr = coverage["train"].get(c, 0)
        te = coverage["test"].get(c, 0)
        ho = coverage["holdout"].get(c, 0)
        if tr + te + ho == 0:
            continue
        rows.append([c, f"{tr:,}", f"{te:,}", f"{ho:,}"])
    A("**Coverage by sport and stat family (rows).** Cells with zero rows in a split cannot be selected or validated there.")
    A("")
    A(md_table(["sport / stat_family", "train", "test", "holdout"], rows))
    A("")
    A("Quote-minute share by split: " + "; ".join(
        f"{sp}: " + ", ".join(
            f"{k} {split_audit[sp]['minute_buckets'].get(k, 0) / split_audit[sp]['n'] * 100:.1f}%"
            for k in ["0-30", "30-60", "60-180", "180+"]
        )
        for sp in SPLITS
    ) + ".")
    A("")
    A("Ask-band share by split: " + "; ".join(
        f"{sp}: " + ", ".join(f"{k} {split_audit[sp]['ask_bands'].get(k, 0) / split_audit[sp]['n'] * 100:.1f}%"
                             for k in ["85-89", "90-92", "93-95"])
        for sp in SPLITS
    ) + ".")
    A("")

    # 2. Definitions
    A("## 2. Definitions and method")
    A("")
    A("- `mid = (bid + ask) / 2`. `ask_minus_mid_c = (ask - mid) * 100 = (ask - bid) / 2 * 100`, the half-spread in cents.")
    A("- `hit_minus_ask_c = (outcome_hit - ask) * 100` (pre-fee).")
    A("- Fees per leg on ask `P`: taker `0.07 * P * (1 - P)`; maker stress `0.0175 * P * (1 - P)`. "
      "`taker edge = hit - ask - taker fee`; `maker-stress edge = hit - ask - maker-stress fee`. "
      "The maker-stress number is a fee-only sensitivity on the same ask fill. No maker fill price or maker ROI/EDGE claim is made; "
      "the FBQ-400 fill simulator is therefore not applicable and was not run.")
    A("- Ask bands: 85-89c, 90-92c, 93-95c. Minute buckets: 0-30 = [0,30), 30-60 = [30,60), "
      "60-180 = [60,180), 180+ = [180, inf).")
    A("- Cluster SE: CR1 by `game` and by `date`; report the larger. `t = mean / SE`, with t >= 2 meaning a positive mean at t >= 2. "
      "Cells with fewer than 2 clusters in both dimensions have t = n/a.")
    A("- Primary support rule (set from the cell-count audit before scanning edge signs): train n >= 30, at least 5 dates, at least 5 games. "
      "A cell holds on test/holdout if its point estimate is > 0 in both with the same support rule; a strong hold also requires "
      "t >= 2 in both. Sensitivity thresholds n >= 10, 20, 50 are run on the 4-way cell space. A wide-quote sensitivity excludes "
      "rows with ask-minus-mid >= 5c.")
    A("- Multiple-testing ledger: every scanned cell family, support threshold, wide-quote filter, and fee definition is counted "
      "in Section 6. All rules are selected on train only; no result on/after 2026-12-27 was read.")
    A("")

    # 3. Headline
    A("## 3. Headline: outcomes match the mid; the ask overpays")
    A("")
    rows = []
    for sp in ["all"] + SPLITS:
        s = overall[sp]
        rows.append([
            sp, f"{s['n']:,}", f"{s['mean_ask_c']:.2f}", f"{s['mean_mid_c']:.2f}", f"{s['mean_hit_pct']:.2f}",
            fmt(s["mean_hit_mid_c"], 2, True), fmt(s["hask_mean_c"], 2, True), fmt(s["hask_se_c"], 2),
            f"{s['mean_amm_c']:.2f}", f"{s['med_amm_c']:.1f}", fmt(s["hask_t"], 2, True), s["hask_basis"],
        ])
    A(md_table(
        ["Split", "n", "Ask c", "Mid c", "Hit %", "Hit-mid c", "Hit-ask c", "SE c", "Ask-mid c (mean)", "Ask-mid c (median)",
         "t(hit-ask)", "SE basis"],
        rows,
    ))
    A("")
    rows = []
    for sp in ["all"] + SPLITS:
        s = overall[sp]
        rows.append([
            sp, f"{s['mean_fee_t_c']:.2f}", fmt(s["edge_t_mean_c"], 2, True), fmt(s["edge_t_t"], 2, True),
            f"{s['mean_fee_m_c']:.2f}", fmt(s["edge_m_mean_c"], 2, True), fmt(s["edge_m_t"], 2, True),
            f"{wide[sp]['wide_n']:,} ({wide[sp]['wide_share_pct']:.2f}%)",
            f"{wide[sp]['mean_amm_c']:.2f}", f"{wide[sp]['mean_excl_wide5_c']:.2f}",
            f"{wide[sp]['wide_contribution_to_mean_c']:.2f}",
        ])
    A(md_table(
        ["Split", "Taker fee c", "Taker edge c", "t(taker)", "Maker-stress fee c", "Maker-stress edge c", "t(maker-stress)",
         "Wide>=5c rows", "Ask-mid all", "Ask-mid excl wide>=5c", "Wide contribution c"],
        rows,
    ))
    A("")
    A("The overall mean matches the mid: hit 88.74% vs mid 88.66% (+0.08c, t = "
      f"{fmt(overall['all']['hit_mid_t'], 2, True)}). The ask overpays mid by 1.685c, and hit-minus-ask is -1.603c. "
      f"The 1.69c average is a wide-quote tail: median ask-minus-mid is 1.0c, and dropping {wide['all']['wide_share_pct']:.2f}% of rows "
      f"with ask-minus-mid >= 5c lowers the mean to {wide['all']['mean_excl_wide5_c']:.2f}c. In holdout the wide share is only "
      f"{wide['holdout']['wide_share_pct']:.2f}% and the mean is 1.16c (median 1.0c).")
    A("")

    # 4. Cost map
    A("## 4. Cost map: where and when the ask overpay is smallest")
    A("")
    A("All figures are cents. `ask-mid` is the mean with median in parentheses; `hit-ask` is pre-fee; `SE c` is the larger of "
      "the game- and date-cluster SEs; `t` is hit-ask / SE. `taker edge` subtracts the 0.07 fee. Full cells are in the JSON.")
    A("")

    # 4.1 sport
    A("### By sport")
    A("")
    rows = []
    for sp in SPLITS:
        for val, v in marginals["sport"][sp].items():
            rows.append([sp, val, f"{v['n']:,}", f"{v['n_dates']}/{v['n_games']}",
                         f"{v['mean_amm_c']:.2f} ({v['med_amm_c']:.1f})", f"{v['mean_hit_pct']:.2f}",
                         fmt(v["hask_mean_c"], 2, True), fmt(v["hask_se_c"], 2), fmt(v["hask_t"], 2, True),
                         fmt(v["edge_t_mean_c"], 2, True), v["hask_basis"]])
    A(md_table(["Split", "Sport", "n", "dates/games", "Ask-mid c (median)", "Hit %", "Hit-ask c", "SE c", "t", "Taker edge c", "SE basis"], rows))
    A("")

    # 4.2 family
    A("### By stat_family")
    A("")
    rows = []
    for sp in SPLITS:
        for val, v in marginals["stat_family"][sp].items():
            rows.append([sp, val, f"{v['n']:,}", f"{v['n_dates']}/{v['n_games']}",
                         f"{v['mean_amm_c']:.2f} ({v['med_amm_c']:.1f})", f"{v['mean_hit_pct']:.2f}",
                         fmt(v["hask_mean_c"], 2, True), fmt(v["hask_se_c"], 2), fmt(v["hask_t"], 2, True),
                         fmt(v["edge_t_mean_c"], 2, True), v["hask_basis"]])
    A(md_table(["Split", "Stat family", "n", "dates/games", "Ask-mid c (median)", "Hit %", "Hit-ask c", "SE c", "t", "Taker edge c", "SE basis"], rows))
    A("")

    # 4.3 ask band
    A("### By ask band")
    A("")
    rows = []
    for sp in SPLITS:
        for val in ["85-89", "90-92", "93-95"]:
            v = marginals["askb"][sp].get(val)
            if v is None:
                continue
            rows.append([sp, val, f"{v['n']:,}", f"{v['n_dates']}/{v['n_games']}",
                         f"{v['mean_amm_c']:.2f} ({v['med_amm_c']:.1f})", f"{v['mean_hit_pct']:.2f}",
                         fmt(v["hask_mean_c"], 2, True), fmt(v["hask_se_c"], 2), fmt(v["hask_t"], 2, True),
                         fmt(v["edge_t_mean_c"], 2, True), v["hask_basis"]])
    A(md_table(["Split", "Ask band", "n", "dates/games", "Ask-mid c (median)", "Hit %", "Hit-ask c", "SE c", "t", "Taker edge c", "SE basis"], rows))
    A("")

    # 4.4 minute bucket
    A("### By quote_minutes_before_start bucket")
    A("")
    rows = []
    for sp in SPLITS:
        for val in ["0-30", "30-60", "60-180", "180+"]:
            v = marginals["qb"][sp].get(val)
            if v is None:
                continue
            rows.append([sp, val, f"{v['n']:,}", f"{v['n_dates']}/{v['n_games']}",
                         f"{v['mean_amm_c']:.2f} ({v['med_amm_c']:.1f})", f"{v['mean_hit_pct']:.2f}",
                         fmt(v["hask_mean_c"], 2, True), fmt(v["hask_se_c"], 2), fmt(v["hask_t"], 2, True),
                         fmt(v["edge_t_mean_c"], 2, True), f"{v['pct_wide5']:.1f}%", v["hask_basis"]])
    A(md_table(["Split", "Minutes", "n", "dates/games", "Ask-mid c (median)", "Hit %", "Hit-ask c", "SE c", "t", "Taker edge c", "Wide>=5c", "SE basis"], rows))
    A("")

    # 4.5 sport x minute matrices
    A("### Sport x minutes (n>=30, dates>=5, games>=5; cell = n / ask-mid c / hit-ask c)")
    A("")
    for sp in ["test", "holdout"]:
        the_cells = two_way["sport_qb"][sp]
        sports = [s for s in ["NCAAB", "NCAAF", "NBA", "NFL", "NHL"] if any(k.startswith(s + " / ") for k in the_cells)]
        rows = []
        for s in sports:
            row = [s]
            for qb in ["0-30", "30-60", "60-180", "180+"]:
                v = the_cells.get(f"{s} / {qb}")
                if v is None or not support(v, NMIN_PRIMARY):
                    row.append("–")
                else:
                    row.append(f"{v['n']} / {v['mean_amm_c']:.2f} / {v['hask_mean_c']:+.2f}")
            rows.append(row)
        A(f"**{sp}**")
        A("")
        A(md_table(["Sport", "0-30", "30-60", "60-180", "180+"], rows))
        A("")

    # 4.6 extremes
    for sp in ["test", "holdout"]:
        A(f"### Cheapest and dearest 4-way cells on {sp} (n >= 30)")
        A("")
        rows = []
        for x in extremes[sp]["cheapest"]:
            rows.append([x["cell"], f"{x['n']}", f"{x['n_dates']}/{x['n_games']}",
                         f"{x['mean_amm_c']:.2f} ({x['med_amm_c']:.1f})", f"{x['pct_wide5']:.1f}%",
                         f"{x['mean_hit_pct']:.1f}", fmt(x["hask_mean_c"], 2, True), fmt(x["hask_se_c"], 2),
                         fmt(x["hask_t"], 2, True), fmt(x["edge_t_mean_c"], 2, True)])
        A("**Lowest ask-minus-mid (cheapest quotes)**")
        A("")
        A(md_table(["Cell (sport / family / ask / minutes)", "n", "dates/games", "Ask-mid c (median)", "Wide>=5c", "Hit %",
                    "Hit-ask c", "SE c", "t", "Taker edge c"], rows))
        A("")
        rows = []
        for x in extremes[sp]["dearest"]:
            rows.append([x["cell"], f"{x['n']}", f"{x['n_dates']}/{x['n_games']}",
                         f"{x['mean_amm_c']:.2f} ({x['med_amm_c']:.1f})", f"{x['pct_wide5']:.1f}%",
                         f"{x['mean_hit_pct']:.1f}", fmt(x["hask_mean_c"], 2, True), fmt(x["hask_se_c"], 2),
                         fmt(x["hask_t"], 2, True), fmt(x["edge_t_mean_c"], 2, True)])
        A("**Highest ask-minus-mid (widest quotes)**")
        A("")
        A(md_table(["Cell (sport / family / ask / minutes)", "n", "dates/games", "Ask-mid c (median)", "Wide>=5c", "Hit %",
                    "Hit-ask c", "SE c", "t", "Taker edge c"], rows))
        A("")
        rows = []
        for x in extremes[sp]["best_hask"]:
            rows.append([x["cell"], f"{x['n']}", f"{x['n_dates']}/{x['n_games']}",
                         f"{x['mean_amm_c']:.2f}", f"{x['mean_hit_pct']:.1f}", fmt(x["hask_mean_c"], 2, True),
                         fmt(x["hask_se_c"], 2), fmt(x["hask_t"], 2, True), x["hask_basis"],
                         fmt(x["edge_t_mean_c"], 2, True)])
        A("**Highest hit-minus-ask (least negative / most positive edge)**")
        A("")
        A(md_table(["Cell (sport / family / ask / minutes)", "n", "dates/games", "Ask-mid c", "Hit %", "Hit-ask c",
                    "SE c", "t", "SE basis", "Taker edge c"], rows))
        A("")

    A("**Cost-map takeaways.**")
    A("")
    A(f"- Avoid wide quotes first. Wide rows (ask-minus-mid >= 5c) are {wide['all']['wide_share_pct']:.2f}% of all rows and "
      f"{wide['train']['wide_share_pct']:.2f}% of train, and they lift the average ask overpay from "
      f"{wide['all']['mean_excl_wide5_c']:.2f}c to 1.69c. They also have worse hit rates: in train/test the wide NCAAB/NCAAF "
      f"Spread and Total rows have hit-minus-ask of about -6c to -10c. Excluding them, the average ask-minus-mid is "
      f"{wide['train']['mean_excl_wide5_c']:.2f}c train, {wide['test']['mean_excl_wide5_c']:.2f}c test, "
      f"{wide['holdout']['mean_excl_wide5_c']:.2f}c holdout.")
    A("- Sport/family: tightest are NFL, NHL, and NBA; ML, Passing, Rushing, and Receiving. NCAAB and NCAAF Spread/Total have "
      "high mean ask-minus-mid in train/test because of wide quotes, not because of all rows. In holdout, Spread 1.00c and "
      "Total 1.32c are close to the player props (1.04-1.27c).")
    A("- Ask band: no stable monotonic ordering. Holdout is tightest at 85-89c (1.10c) versus 93-95c (1.26c); test is widest at "
      "93-95c (2.51c); train is widest at 90-92c (2.60c). Higher ask bands have higher hit rates (e.g., holdout 93-95c hit 92.0%) "
      "but hit-minus-ask stays negative in every marginal band (-0.15c to -2.71c).")
    A("- Minutes before start: 0-30 and 30-60 usually have the lowest ask-minus-mid (about 0.5-1.4c in test/holdout), while 180+ "
      "is wider (5.30c test, 2.88c holdout, 25.7c train with only n=31). But 0-30 still has negative hit-minus-ask: -0.16c test, "
      "-0.96c holdout (t=-2.38); train 0-30 is +0.91c (t=0.48), inflated by the NCAAB ML all-hit cell.")
    A("- Holdout-only positive cells exist (for example NBA 3PM 85-89 0-30: +3.19c, t=2.00; NFL Spread 90-92 0-30: +4.13c, "
      "t=1.17), but train has zero NBA rows and zero NFL Spread rows. They cannot be selected on train and would be post-hoc "
      "holdout mining.")
    A("")

    # 5. Counterargument first
    A("## 5. Counterargument first: thin cells and coverage discontinuity")
    A("")
    A("**Coverage prevents most out-of-sample cell validation.** Under the primary support rule (n>=30, dates>=5, games>=5), "
      "the number of eligible cells and the number present in all three splits is:")
    A("")
    rows = []
    for label, _ in FAMILIES:
        o = overlap[label]
        rows.append([label, f"{o['train_eligible']}", f"{o['test_eligible']}", f"{o['holdout_eligible']}",
                     f"{o['intersection_eligible']}"])
    A(md_table(["Cell family", "Train eligible", "Test eligible", "Holdout eligible", "In all 3 splits"], rows))
    A("")
    A("There are **zero** 4-way cells with n>=30 in all three splits. There are zero 3-way cells with sport x family x minutes "
      "in all three splits. The train-eligible 4-way cells all have holdout n of 0-7 rows:")
    A("")
    rows = []
    for r in four_overlap_rows:
        rows.append([r["cell"], f"{r['train_n']}", f"{r['train_n_dates']}/{r['train_n_games']}",
                     fmt(r["train_hask_c"], 2, True), fmt(r["train_t"], 2, True), f"{r['test_n']:,}", f"{r['holdout_n']:,}"])
    A(md_table(["Train-eligible 4-way cell", "Train n", "dates/games", "Train hit-ask c", "Train t", "Test n", "Holdout n"], rows))
    A("")
    A("The train split has no NBA or NHL rows and no NFL Spread/Total/ML rows; the holdout has no NCAAF rows and no NFL "
      "Passing/Receiving/Rushing rows. Only NCAAB ML/Spread/Total overlaps across all three splits at the sport x family level. "
      "A train-selected rule in NCAAF cannot be checked on holdout because holdout has zero NCAAF rows.")
    A("")
    A("**Sign flips are not train rules.** Seven cell-family combinations with support in both train and holdout have a positive "
      "holdout taker edge while their train taker edge is negative: NCAAB / ML / 85-89 (3-way, train -3.57c, holdout +0.49c), "
      "Spread / 85-89 / 60-180 (train -3.04c, holdout +1.25c), Spread / 90-92 / 60-180 (train -4.33c, holdout +1.98c), "
      "Spread / 93-95 / 60-180 (train -6.40c, holdout +1.32c), ML / 85-89 (train -3.43c, holdout +2.29c), "
      "Spread / 60-180 (train -4.08c, holdout +1.43c), and Total / 30-60 (train -7.40c, holdout +0.35c). None was positive on train, "
      "so a train-only rule would not select them; the sign flips are consistent with the split's coverage shift.")
    A("")
    A("**All-hit cells make the plug-in t-stat look huge when there is no observed loss.** In train, NCAAB ML 85-89 0-30 "
      "is 20/20 hits (11 games, 8 dates) and NCAAB ML 0-30 is 45/45 hits (23 games, 14 dates). Because ask is capped at 95c, "
      "`hit - ask` is mechanically positive (at least +5c) whenever every outcome hits. The CR1 SE only sees the small ask "
      "variation, so t is 32.7 and 15.4. It does not measure the unobserved downside risk. Wilson 95% intervals show the "
      "issue:")
    A("")
    rows = []
    for name, w in wilson_games.items():
        rows.append([name, f"{w['k']}/{w['n']}", f"{w['hit']*100:.1f}%",
                     f"[{w['wilson_lo']*100:.1f}%, {w['wilson_hi']*100:.1f}%]" if w["wilson_lo"] is not None else "n/a",
                     f"{w['ask_c']:.2f}", fmt(w["wilson_lo_minus_ask_c"], 2, True)])
    A(md_table(["Cell / unit", "Hits", "Hit rate", "Wilson 95% CI", "Ask c", "Lower bound - ask c"], rows))
    A("")
    A("For the 20/20 train cell, the Wilson lower bound (83.9%) is below the mean ask (87.4%), so train does not establish "
      "a true hit probability above the ask. With 11 effective games (paired favorite exposures), the lower bound is 74.1%, "
      "13.3c below the ask. A zero-loss thin cell is not evidence of an edge; it is missing the loss tail. The same artifact "
      "appears in holdout: NFL 180+ is 38/38 hits over 3 dates and 4 games (+9.45c), excluded by the support floor.")
    A("")
    A("**Multiple testing.** The ledger in Section 6 counts "
      f"{ledger_totals['groups']} cell-selection groups x 3 fee definitions = {ledger_totals['variants']} rule variants, "
      f"covering {ledger_totals['cell_tests_sum']} cell-level fee tests. Under a null with a positive tail of about 2.3% for "
      f"t>=2, about {expected_fp['expected_fp_one_sided_2pct_per_variant']:.1f} false-positive variants and "
      f"{expected_fp['expected_fp_one_sided_2pct_per_cell_test']:.1f} false-positive cell tests are expected by chance. "
      "The scan's train-positive results are all the same NCAAB ML 0-30 cluster, not independent discoveries. The Bonferroni "
      f"critical z is about {fmt(expected_fp['bonferroni_z_variants'], 2)} across variants and "
      f"{fmt(expected_fp['bonferroni_z_cell_tests'], 2)} across cell tests.")
    A("")
    A("**Thin near-miss.** The only train-positive 4-way cell at a relaxed n>=20 threshold is NCAAB ML 85-89 0-30. "
      "It is positive on test (n=2, 1 game, t=n/a) and holdout (+0.49c, t=0.08), but holdout is not significant; after the "
      "taker fee holdout is -0.32c. It is one of many scanned variants and is not a NOMINATE.")
    A("")

    # 6. Rule scan and ledger
    A("## 6. Rule scan and ledger")
    A("")
    A("Definitions: a **cell test** is one cell in one fee definition. A **variant** is one cell-selection group (family / "
      "threshold / filter) x one fee definition. `both pos raw` means train t>=2 positive and point estimate > 0 in both test "
      "and holdout, with no support floor. `both pos support` also requires the test and holdout cells to meet the same "
      "support rule as train. `both sig` requires positive and t>=2 in both test and holdout. Counts are shown as "
      "`pre-fee / taker / maker-stress`.")
    A("")
    A("### 6.1 Primary scan (train support: n>=30, dates>=5, games>=5; all rows)")
    A("")
    rows = []
    for label, _ in FAMILIES:
        s = primary_scan[label]
        rows.append([
            label, f"{s['train_nonempty_cells']}", f"{s['train_eligible_cells']}",
            f"{s['train_pos_t2']['hask']} / {s['train_pos_t2']['edge_t']} / {s['train_pos_t2']['edge_m']}",
            f"{s['both_pos_raw']['hask']} / {s['both_pos_raw']['edge_t']} / {s['both_pos_raw']['edge_m']}",
            f"{s['both_pos_support']['hask']} / {s['both_pos_support']['edge_t']} / {s['both_pos_support']['edge_m']}",
            f"{s['both_pos_sig']['hask']} / {s['both_pos_sig']['edge_t']} / {s['both_pos_sig']['edge_m']}",
            f"{s['survivors']['hask']} / {s['survivors']['edge_t']} / {s['survivors']['edge_m']}",
        ])
    A(md_table(["Cell family", "Train cells (nonempty)", "Train eligible", "Train + t>=2", "Both pos raw",
                "Both pos support", "Both sig", "Survivors"], rows))
    A("")
    A("### 6.2 4-way threshold sensitivity (train support n>=nmin, dates>=5, games>=5)")
    A("")
    rows = []
    for nmin in ["10", "20", "30", "50"]:
        s = threshold_scan[nmin]
        tag = " (reference; also in 6.1)" if nmin == "30" else ""
        rows.append([
            f"n>={nmin}{tag}", f"{s['train_nonempty_cells']}", f"{s['train_eligible_cells']}",
            f"{s['train_pos_t2']['hask']} / {s['train_pos_t2']['edge_t']} / {s['train_pos_t2']['edge_m']}",
            f"{s['both_pos_raw']['hask']} / {s['both_pos_raw']['edge_t']} / {s['both_pos_raw']['edge_m']}",
            f"{s['both_pos_support']['hask']} / {s['both_pos_support']['edge_t']} / {s['both_pos_support']['edge_m']}",
            f"{s['both_pos_sig']['hask']} / {s['both_pos_sig']['edge_t']} / {s['both_pos_sig']['edge_m']}",
            f"{s['survivors']['hask']} / {s['survivors']['edge_t']} / {s['survivors']['edge_m']}",
        ])
    A(md_table(["Support rule", "Train cells (nonempty)", "Train eligible", "Train + t>=2", "Both pos raw",
                "Both pos support", "Both sig", "Survivors"], rows))
    A("")
    A("### 6.3 Wide-quote exclusion sensitivity (drop ask-minus-mid >= 5c; primary support)")
    A("")
    rows = []
    for label, _ in FAMILIES:
        s = wide_excl_scan[label]
        rows.append([
            label, f"{s['train_nonempty_cells']}", f"{s['train_eligible_cells']}",
            f"{s['train_pos_t2']['hask']} / {s['train_pos_t2']['edge_t']} / {s['train_pos_t2']['edge_m']}",
            f"{s['both_pos_raw']['hask']} / {s['both_pos_raw']['edge_t']} / {s['both_pos_raw']['edge_m']}",
            f"{s['both_pos_support']['hask']} / {s['both_pos_support']['edge_t']} / {s['both_pos_support']['edge_m']}",
            f"{s['survivors']['hask']} / {s['survivors']['edge_t']} / {s['survivors']['edge_m']}",
        ])
    A(md_table(["Cell family", "Train cells (nonempty)", "Train eligible", "Train + t>=2", "Both pos raw",
                "Both pos support", "Survivors"], rows))
    A("")
    A("### 6.4 Ledger totals")
    A("")
    lt = ledger_totals
    A(md_table(
        ["Ledger item", "Count"],
        [
            ["Cell-selection groups (primary 15 + threshold extra 3 + wide-excl 15)", f"{lt['groups']}"],
            ["Fee definitions per group (pre-fee / taker / maker-stress)", "3"],
            ["Rule variants (groups x fee definitions)", f"{lt['variants']}"],
            ["Train eligible cell-family combinations (sum over groups)", f"{lt['eligible_cells_sum']}"],
            ["Cell-level fee tests (eligible cells x 3 fees, sum over groups)", f"{lt['cell_tests_sum']}"],
            ["Train positive t>=2 cell tests (pre / taker / maker-stress)",
             f"{lt['train_pos_t2_sum']['hask']} / {lt['train_pos_t2_sum']['edge_t']} / {lt['train_pos_t2_sum']['edge_m']}"],
            ["Both test & holdout > 0, raw (pre / taker / maker-stress)",
             f"{lt['both_pos_raw_sum']['hask']} / {lt['both_pos_raw_sum']['edge_t']} / {lt['both_pos_raw_sum']['edge_m']}"],
            ["Both > 0 with support (pre / taker / maker-stress)",
             f"{lt['both_pos_support_sum']['hask']} / {lt['both_pos_support_sum']['edge_t']} / {lt['both_pos_support_sum']['edge_m']}"],
            ["Both > 0 and t>=2 (pre / taker / maker-stress)",
             f"{lt['both_pos_sig_sum']['hask']} / {lt['both_pos_sig_sum']['edge_t']} / {lt['both_pos_sig_sum']['edge_m']}"],
            ["Survivors (pre / taker / maker-stress)",
             f"{lt['survivors_sum']['hask']} / {lt['survivors_sum']['edge_t']} / {lt['survivors_sum']['edge_m']}"],
        ],
    ))
    A("")
    A("Counts are cell-selection tests across groups; the same cell can appear under both n>=10 and n>=20. "
      "Section 6.5 lists each unique train-positive cell once.")
    A("")
    A("### 6.5 All unique train-positive cells across every scan")
    A("")
    rows = []
    for u in union_list:
        tr = u["train"]
        te = u["test"]
        ho = u["holdout"]
        rows.append([
            u["family"], u["cell"],
            f"{tr['n']}/{tr['n_dates']}/{tr['n_games']}" if tr else "0",
            f"{tr['mean_hit_pct']:.1f}%" if tr else "n/a",
            fmt(tr["hask_mean_c"], 2, True) + f" ({fmt(tr['hask_t'], 1)})" if tr else "n/a",
            f"{te['n']}" if te else "0",
            (fmt(te["hask_mean_c"], 2, True) + f" ({fmt(te['hask_t'], 1)})") if te else "n/a",
            f"{ho['n']}" if ho else "0",
            (fmt(ho["hask_mean_c"], 2, True) + f" ({fmt(ho['hask_t'], 1)})") if ho else "n/a",
            fmt(ho["edge_t_mean_c"], 2, True) if ho else "n/a",
            "FAIL: " + ("no holdout" if ho is None else
                        "holdout <=0" if ho["hask_mean_c"] <= 0 else
                        "test n<10" if (te is None or te["n"] < 10) else
                        "weak/non-significant"),
        ])
    A(md_table(["Family", "Cell", "Train n/dates/games", "Train hit", "Train hit-ask c (t)",
                "Test n", "Test hit-ask c (t)", "Holdout n", "Holdout hit-ask c (t)", "Holdout taker edge c", "Result"], rows))
    A("")
    A("No cell survives. The NCAAB ML 0-30 cluster fails holdout for the 2-way/3-way aggregates. The 4-way 85-89 band is "
      "the only positive-on-both point estimate, but test has 2 legs from 1 game and holdout t is 0.08; it also turns "
      "negative after the taker fee (-0.32c).")
    A("")

    # 7. Verdict
    A("## 7. Verdict: KILL")
    A("")
    A("**These dates were used before. Results can only KILL or NOMINATE for a forward paper test. Verdict: KILL.**")
    A("")
    A("1. No train-selected cell has hit-minus-ask > 0 at t >= 2 that holds with adequate support on both test and holdout. "
      "The only train t>=2 positives are the NCAAB ML 0-30 cluster, an all-hit thin-cell artifact; the 2-way and 3-way "
      "aggregates go negative on holdout, and the 4-way 85-89 band has test n=2 and holdout t=0.08.")
    A("2. The fixed split's coverage changes too much for cell-level validation: zero 4-way cells have n>=30 in all three "
      "splits, train has no NBA/NHL, and holdout has no NCAAF and no NFL player props. Only NCAAB sport x family cells overlap "
      "across all three splits.")
    A("3. The cost map answer to 'where is the overpay smallest' is descriptive only: tight quotes are about 0.5-1.0c "
      "ask-minus-mid, versus 3-20c on wide NCAAB/NCAAF Spread/Total and 180+ rows. The overall 1.69c average is inflated by "
      f"the {wide['all']['wide_share_pct']:.1f}% wide-quote tail. Outcomes match the mid (hit-mid +0.08c overall), so the ask "
      "overpay is a cost, not a signal. No train-selected cell has a positive taker edge on holdout with support; seven "
      "train-and-holdout-supported cells flip from negative train edge to positive holdout edge.")
    A("4. What would change the verdict: forward data with overlapping sport/family/hour coverage across train and holdout, "
      "and a pre-registered rule with enough games to observe losses. The only thin cell worth watching forward is "
      "NCAAB ML 85-89 0-30, but it is not a NOMINATE from this split.")
    A("")
    A("Research only. No orders, RFQs, network calls, credential reads, database writes, live code edits, or git actions. "
      "Files: script `research/freebuff_runs/fbqx872_ask_minus_mid_cost_map.py`, compact results "
      "`research/freebuff_runs/fbqx872_work/fbqx872_results.json`, report `research/freebuff_runs/fbqx872_ask_minus_mid_cost_map_report.md`. "
      "No raw prediction CSV/parquet dumps were written.")
    A("")

    REPORT.write_text("\n".join(L), encoding="utf-8")

    # Print short summary.
    print("wrote", REPORT)
    print("wrote", OUT_DIR / "fbqx872_results.json")
    print("overall", {k: round(v, 4) if isinstance(v, float) else v for k, v in overall["all"].items()
                      if k in ["n", "mean_ask_c", "mean_mid_c", "mean_hit_pct", "mean_hit_mid_c", "mean_amm_c",
                               "med_amm_c", "hask_mean_c", "hask_t", "edge_t_mean_c", "edge_m_mean_c"]})
    print("ledger totals", json.dumps(clean(ledger_totals), indent=1))
    print("survivors primary:", {label: primary_scan[label]["survivors"] for label, _ in FAMILIES if any(primary_scan[label]["survivors"].values())})
    print("survivors threshold:", {n: threshold_scan[n]["survivors"] for n in threshold_scan if any(threshold_scan[n]["survivors"].values())})
    print("survivors wide_excl:", {label: wide_excl_scan[label]["survivors"] for label, _ in FAMILIES if any(wide_excl_scan[label]["survivors"].values())})


if __name__ == "__main__":
    main()
