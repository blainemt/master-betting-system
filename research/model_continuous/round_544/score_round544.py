#!/usr/bin/env python3
"""Round 544: fresh un-scored residual real-Kalshi slice (quote_time_log) +
outcome-free served-model line-responsiveness audit.

STRICTLY READ-ONLY on quote_time_log snapshots and settlement files.
Writes only inside research/model_continuous/round_544/ plus the look ledger
registration through research/model_continuous/look_ledger.py.
"""
from __future__ import annotations

import collections
import glob
import json
import math
import os
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research/model_continuous"))

from engine import shadow_fixes as sf  # read-only fee functions
import look_ledger

SAMPLE_ID = "qtl_residual_post_dec18_exposed_2026"
ROUND_ID = "544"
N_LOOKS = 3
SEED = 2026544
N_BOOT = 2000
MIN_DATE = "2026-12-18"

OUT_RESULT = ROUND / "result.json"
OUT_LEGS = ROUND / "legs_residual.csv"

QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
RES_PATH = ROOT / "research/forward_tracker/results.jsonl"
CHAL_PATH = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"
LOG_PATH = ROOT / "research/forward_tracker/log.jsonl"
R534_EVENTS = ROOT / "research/model_continuous/round_534/events_testA.csv"
R534_LEGS = ROOT / "research/model_continuous/round_534/legs_testB.csv"
R539_LEGS = ROOT / "research/model_continuous/round_539/legs.csv"
R540_LEGS = ROOT / "research/model_continuous/round_540/legs_dec24.csv"


def brier(y, p):
    return (y - p) ** 2


def logloss(y, p):
    pc = np.clip(p, 1e-6, 1.0 - 1e-6)
    return -(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc))


def cluster_boot_mean(values, clusters, n_draws=N_BOOT, seed=SEED):
    """Game-cluster percentile bootstrap for the mean; returns effect, CI, raw p."""
    values = np.asarray(values, dtype=float)
    n = len(values)
    if n == 0:
        return None
    cl_map = collections.defaultdict(list)
    for i, c in enumerate(clusters):
        cl_map[str(c)].append(i)
    keys = list(cl_map.keys())
    k = len(keys)
    c_sum = np.array([float(np.sum(values[cl_map[g]])) for g in keys], dtype=float)
    c_n = np.array([float(len(cl_map[g])) for g in keys], dtype=float)
    if k < 5:
        return {
            "n": int(n), "games": int(k), "effect": float(np.mean(values)),
            "ci": None, "boot_sd": None, "raw_p": None,
            "note": "insufficient_clusters(<5); CI and p not reported",
        }
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(n_draws, k))
    boot = c_sum[idx].sum(axis=1) / c_n[idx].sum(axis=1)
    lo, hi = np.quantile(boot, [0.025, 0.975])
    effect = float(np.mean(values))
    sd = float(np.std(boot, ddof=1))
    if sd == 0.0:
        p = 0.0 if effect != 0.0 else 1.0
    else:
        p = float(math.erfc(abs(effect) / sd / math.sqrt(2.0)))
    return {
        "n": int(n),
        "games": int(k),
        "effect": effect,
        "ci": [float(lo), float(hi)],
        "boot_sd": sd,
        "raw_p": p,
    }


def holm(pvals, alpha=0.05):
    """Holm step-down adjusted p-values and rejection flags (same order)."""
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [1.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, (m - rank) * pvals[i])
        running = max(running, val)
        adj[i] = running
    return adj, [a <= alpha for a in adj]


def team_key_spread(ticker):
    suffix = str(ticker).split("-")[-1]
    return re.sub(r"\d+$", "", suffix)


def load_settlements():
    res = {}
    for line in open(RES_PATH):
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        if d.get("status") == "finalized" and d.get("result") in ("yes", "no") and d.get("ticker"):
            res[d["ticker"]] = d["result"]
    chal = {}
    for line in open(CHAL_PATH):
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        if d.get("status") == "finalized" and d.get("result") in ("yes", "no") and d.get("ticker"):
            chal[d["ticker"]] = d["result"]
    return res, chal


def load_scored_tickers():
    logtk = set()
    for line in open(LOG_PATH):
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        t = d.get("ticker") or d.get("market_ticker")
        if t:
            logtk.add(t)
    scored = set(logtk)
    for p in (R534_EVENTS, R534_LEGS, R539_LEGS, R540_LEGS):
        if p.exists():
            df = pd.read_csv(p, usecols=lambda c: c == "ticker")
            if "ticker" in df.columns:
                scored |= set(df["ticker"].astype(str))
    return scored, logtk


def fnum(v):
    return float(v) if v is not None and np.isfinite(v) else None


def main():
    # 1) Preflight look capacity BEFORE reading any outcome values.
    existing_looks = look_ledger.look_count(SAMPLE_ID)
    if existing_looks == 0:
        preflight = look_ledger.check_planned_looks({SAMPLE_ID: N_LOOKS})
    elif existing_looks == N_LOOKS:
        # Idempotent re-run after this round's own registration.
        preflight = {SAMPLE_ID: {"existing": existing_looks, "planned": N_LOOKS,
                                 "remaining": 0, "already_registered": True}}
    else:
        raise RuntimeError(f"unexpected existing look count {existing_looks}")
    print("look preflight:", json.dumps(preflight))

    res_map, chal_map = load_settlements()
    settled_map = dict(res_map)
    settled_map.update(chal_map)
    scored, logtk = load_scored_tickers()
    print(f"settlements: forward_tracker={len(res_map)} chalk={len(chal_map)} union={len(settled_map)}; prior scored tickers={len(scored)}")

    files = sorted(glob.glob(QUOTE_GLOB))
    print(f"quote_time_log snapshots: {len(files)}")

    cols = [
        "snapshot_id", "snapshot_ts_utc", "sport", "market_type", "series",
        "event_ticker", "ticker", "game_key", "game_date_pt", "line",
        "side", "ask", "bid", "ask_valid", "pregame", "minutes_to_tip",
        "model_p", "model_source", "yes_ask", "no_ask", "yes_bid", "no_bid",
        "proj_minutes",
    ]

    # Accumulators for the audit
    src_rows = []
    slope_rows = []
    lock_total = 0
    lock_raw = 0
    lock_fee = 0
    late_yes_chunks = []

    for f in files:
        t = pq.read_table(f, columns=cols)
        d = t.to_pandas()

        # ---- audit: model source summary on YES rows ----
        y = d[d["side"] == "yes"].copy()
        y["abs_off"] = np.where(
            y["ask"].notna() & y["model_p"].notna(),
            np.abs(y["model_p"] - y["ask"]) > 0.20,
            False,
        )
        y["has_ask"] = y["ask"].notna() & np.isfinite(y["ask"])
        g = y.groupby(["sport", "market_type", "model_source"], dropna=False).agg(
            n=("model_p", "size"),
            n_p=("model_p", lambda s: int(s.notna().sum())),
            p_min=("model_p", "min"),
            p_max=("model_p", "max"),
            n_ask=("has_ask", "sum"),
            off_ask=("abs_off", "sum"),
            ts_min=("snapshot_ts_utc", "min"),
            ts_max=("snapshot_ts_utc", "max"),
            d_min=("game_date_pt", "min"),
            d_max=("game_date_pt", "max"),
        ).reset_index()
        src_rows.append(g)

        # ---- audit: net-lock scan per snapshot-ticker (yes row has all four) ----
        yy = y[y["yes_ask"].notna() & y["no_ask"].notna() & y["yes_bid"].notna() & y["no_bid"].notna()]
        if len(yy):
            s = yy["yes_ask"].to_numpy(dtype=float) + yy["no_ask"].to_numpy(dtype=float)
            fee = np.ceil(0.07 * yy["yes_ask"].to_numpy(dtype=float) * (1 - yy["yes_ask"].to_numpy(dtype=float)) * 100) / 100.0 \
                + np.ceil(0.07 * yy["no_ask"].to_numpy(dtype=float) * (1 - yy["no_ask"].to_numpy(dtype=float)) * 100) / 100.0
            lock_total += len(s)
            lock_raw += int(np.sum(s < 1.0))
            lock_fee += int(np.sum(s + fee < 1.0))

        # ---- audit: within-ladder line slopes (NCAAB/NFL spread & total) ----
        ls = y[(y["sport"].isin(["NCAAB", "NFL"])) & (y["market_type"].isin(["spread", "total"])) & y["model_p"].notna() & y["ask"].notna()].copy()
        if len(ls):
            ls["teamkey"] = np.where(
                ls["market_type"] == "spread",
                ls["ticker"].map(team_key_spread),
                "TOT",
            )
            for (sid, ev, tk, sport, mt), grp in ls.groupby(
                ["snapshot_id", "event_ticker", "teamkey", "sport", "market_type"], sort=False
            ):
                if len(grp) < 3 or grp["line"].nunique() < 3 or grp["line"].std() == 0:
                    continue
                line = grp["line"].to_numpy(dtype=float)
                mp = grp["model_p"].to_numpy(dtype=float)
                ask = grp["ask"].to_numpy(dtype=float)
                mslope = float(np.polyfit(line, mp, 1)[0])
                aslope = float(np.polyfit(line, ask, 1)[0])
                slope_rows.append({
                    "sport": sport,
                    "market_type": mt,
                    "model_source": grp["model_source"].iloc[0],
                    "snapshot_id": sid,
                    "n": int(len(grp)),
                    "line_span": float(line.max() - line.min()),
                    "mspan": float(mp.max() - mp.min()),
                    "mslope": mslope,
                    "aslope": aslope,
                })

        # ---- cohort candidate rows: date >= MIN_DATE, side yes ----
        if len(y):
            yy2 = y[y["game_date_pt"] >= MIN_DATE]
            if len(yy2):
                late_yes_chunks.append(yy2[[
                    "snapshot_id", "snapshot_ts_utc", "sport", "market_type", "series",
                    "ticker", "game_key", "game_date_pt", "line", "ask", "bid",
                    "ask_valid", "pregame", "minutes_to_tip", "model_p",
                    "model_source", "proj_minutes",
                ]].copy())

        del d, y

    # 2) Build residual cohort (metadata only so far)
    late = pd.concat(late_yes_chunks, ignore_index=True)
    agg = late.groupby("ticker").agg(
        sport=("sport", "first"),
        market_type=("market_type", "first"),
        series=("series", "first"),
        game_date_pt=("game_date_pt", "first"),
        game_key=("game_key", "first"),
        has_p=("model_p", lambda s: bool(s.notna().any())),
    ).reset_index()
    agg = agg[agg["has_p"]].copy()
    agg["settled"] = agg["ticker"].isin(settled_map)
    agg["prior_scored"] = agg["ticker"].isin(scored)
    resid = agg[agg["settled"] & (~agg["prior_scored"])].copy()
    print(f"residual settled tickers={len(resid)} games={resid['game_key'].nunique()} dates={resid['game_date_pt'].nunique()}")
    print(resid.groupby(["sport", "market_type"]).size().to_string())

    # canonical near-tip YES row per residual ticker
    cand = late[
        late["ticker"].isin(set(resid["ticker"]))
        & (late["pregame"] == True)  # noqa: E712
        & (late["ask_valid"] == True)  # noqa: E712
        & late["ask"].notna()
        & late["model_p"].notna()
        & (late["minutes_to_tip"] >= 5)
        & (late["minutes_to_tip"] <= 240)
    ].copy()
    cand["dist"] = (cand["minutes_to_tip"] - 30.0).abs()
    cand = cand.sort_values(["ticker", "dist", "snapshot_ts_utc"]).drop_duplicates("ticker", keep="first")
    print(f"residual tickers with canonical row={len(cand)} (missing {len(resid) - len(cand)})")
    assert len(cand) == len(resid) == 1370, (len(cand), len(resid))

    cohort = cand.merge(resid[["ticker", "sport", "market_type", "series", "game_date_pt", "game_key"]],
                        on="ticker", how="left", suffixes=("", "_m"))
    cohort["y"] = cohort["ticker"].map(lambda t: 1.0 if settled_map[t] == "yes" else 0.0)
    cohort["dbrier"] = brier(cohort["y"].to_numpy(), cohort["model_p"].to_numpy()) - brier(cohort["y"].to_numpy(), cohort["ask"].to_numpy())
    cohort["dll"] = logloss(cohort["y"].to_numpy(), cohort["model_p"].to_numpy()) - logloss(cohort["y"].to_numpy(), cohort["ask"].to_numpy())

    # ---- registered looks ----
    looks = []
    looks.append({
        "variant": "residual_all_model_minus_ask_brier",
        "mask": np.ones(len(cohort), dtype=bool),
        "metric": "dbrier",
    })
    looks.append({
        "variant": "residual_all_model_minus_ask_logloss",
        "mask": np.ones(len(cohort), dtype=bool),
        "metric": "dll",
    })
    nba_mask = (cohort["sport"] == "NBA") & (cohort["market_type"].str.startswith("prop_"))
    looks.append({
        "variant": "residual_nba_props_model_minus_ask_brier",
        "mask": nba_mask.to_numpy(),
        "metric": "dbrier",
    })

    look_out = []
    for lk in looks:
        sub = cohort[lk["mask"]]
        r = cluster_boot_mean(sub[lk["metric"]].to_numpy(), sub["game_key"].to_numpy())
        r["variant"] = lk["variant"]
        r["metric"] = lk["metric"]
        look_out.append(r)
    pvals = [r["raw_p"] for r in look_out]
    adj, rej = holm(pvals)
    for r, a, j in zip(look_out, adj, rej):
        r["holm_p"] = float(a)
        r["holm_reject_0.05"] = bool(j)
        print("LOOK", r["variant"], "n", r["n"], "games", r["games"],
              "effect", round(r["effect"], 6), "ci", [round(x, 6) for x in r["ci"]],
              "raw_p", f"{r['raw_p']:.3g}", "holm_p", f"{r['holm_p']:.3g}")

    # register in the look ledger (idempotent)
    for r in look_out:
        look_ledger.register_look(SAMPLE_ID, ROUND_ID, r["variant"], r["effect"], r["ci"], r["n"])

    # ---- descriptive subset metrics ----
    def subset_metrics(df):
        n = len(df)
        if n == 0:
            return {"n": 0}
        y = df["y"].to_numpy()
        mp = df["model_p"].to_numpy()
        ask = df["ask"].to_numpy()
        fee = sf.kalshi_taker_fee_ceil(ask)
        pnl = y - ask - fee
        out = {
            "n": int(n),
            "games": int(df["game_key"].nunique()),
            "dates": int(df["game_date_pt"].nunique()),
            "hit": float(np.mean(y)),
            "mean_model": float(np.mean(mp)),
            "mean_ask": float(np.mean(ask)),
            "brier_model": float(np.mean(brier(y, mp))),
            "brier_ask": float(np.mean(brier(y, ask))),
            "dbrier": float(np.mean(df["dbrier"])),
            "dll": float(np.mean(df["dll"])),
            "roi_ceil": float(np.sum(pnl) / np.sum(ask + fee)) if np.sum(ask + fee) > 0 else None,
        }
        return out

    by_sport_market = {}
    for (sp, mt), g in cohort.groupby(["sport", "market_type"]):
        by_sport_market[f"{sp}|{mt}"] = subset_metrics(g)
    by_sport = {sp: subset_metrics(g) for sp, g in cohort.groupby("sport")}
    by_date = {str(k): subset_metrics(g) for k, g in cohort.groupby("game_date_pt")}
    by_source = {str(k): subset_metrics(g) for k, g in cohort.groupby("model_source")}
    by_market_nba = {str(k): subset_metrics(g) for k, g in cohort[cohort["sport"] == "NBA"].groupby("market_type")}

    # ask-bucket reliability (descriptive)
    bins = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0001]
    cohort["ask_bucket"] = pd.cut(cohort["ask"], bins=bins, right=False,
                                  labels=["[0,.2)", "[.2,.4)", "[.4,.6)", "[.6,.8)", "[.8,1]"])
    by_bucket = {}
    for k, g in cohort.groupby("ask_bucket", observed=True):
        by_bucket[str(k)] = subset_metrics(g)

    # cluster CI for all/sport subsets descriptive
    def with_ci(df, metric):
        r = cluster_boot_mean(df[metric].to_numpy(), df["game_key"].to_numpy())
        return r if r else {"n": 0}
    desc_ci = {
        "all_brier": with_ci(cohort, "dbrier"),
        "all_logloss": with_ci(cohort, "dll"),
        "nba_props_brier": with_ci(cohort[nba_mask], "dbrier"),
        "ncaab_brier": with_ci(cohort[cohort["sport"] == "NCAAB"], "dbrier"),
        "nhl_brier": with_ci(cohort[cohort["sport"] == "NHL"], "dbrier"),
        "nfl_brier": with_ci(cohort[cohort["sport"] == "NFL"], "dbrier"),
    }

    # ---- audit summaries ----
    src = pd.concat(src_rows, ignore_index=True)
    src = src.groupby(["sport", "market_type", "model_source"], dropna=False).agg(
        n=("n", "sum"), n_p=("n_p", "sum"), p_min=("p_min", "min"), p_max=("p_max", "max"),
        n_ask=("n_ask", "sum"), off_ask=("off_ask", "sum"),
        ts_min=("ts_min", "min"), ts_max=("ts_max", "max"),
        d_min=("d_min", "min"), d_max=("d_max", "max"),
    ).reset_index()
    src["off_ask_share"] = np.where(src["n_ask"] > 0, src["off_ask"] / src["n_ask"], np.nan)
    audit_sources = src.to_dict(orient="records")

    sl = pd.DataFrame(slope_rows)
    audit_ladders = {}
    if len(sl):
        def era(row):
            ms = str(row["model_source"])
            if "v2-games-frozen" in ms:
                return "old_v2-games-frozen"
            if "alt_dist-v1" in ms:
                return "new_alt_dist-v1"
            if "ncaab_shadow" in ms:
                return "ncaab_shadow"
            return "other"
        sl["era"] = sl.apply(era, axis=1)
        for (sp, mt, era_v), g in sl.groupby(["sport", "market_type", "era"]):
            wide = g[g["line_span"] >= 10]
            audit_ladders[f"{sp}|{mt}|{era_v}"] = {
                "groups": int(len(g)),
                "rows": int(g["n"].sum()),
                "median_model_slope": float(g["mslope"].median()),
                "mean_model_slope": float(g["mslope"].mean()),
                "median_ask_slope": float(g["aslope"].median()),
                "mean_ask_slope": float(g["aslope"].mean()),
                "median_mspan": float(g["mspan"].median()),
                "wide_groups_ge10": int(len(wide)),
                "wide_share_span_lt_0.05": float((wide["mspan"] < 0.05).mean()) if len(wide) else None,
                "wide_median_ask_slope": float(wide["aslope"].median()) if len(wide) else None,
                "wide_median_model_slope": float(wide["mslope"].median()) if len(wide) else None,
            }
        sl.to_csv(ROUND / "audit_ladders.csv", index=False)

    audit = {
        "snapshots": len(files),
        "snapshot_files": [os.path.basename(p) for p in files],
        "model_sources": audit_sources,
        "ladders": audit_ladders,
        "net_lock": {
            "snapshot_tickers_checked": int(lock_total),
            "raw_sum_lt_1": int(lock_raw),
            "fee_adjusted_lt_1": int(lock_fee),
        },
    }

    # ---- save legs ----
    legs = cohort[[
        "ticker", "sport", "market_type", "series", "game_date_pt", "game_key",
        "line", "model_source", "snapshot_id", "snapshot_ts_utc", "minutes_to_tip",
        "model_p", "ask", "bid", "y", "dbrier", "dll",
    ]].sort_values(["game_date_pt", "sport", "market_type", "ticker"]).copy()
    legs.to_csv(OUT_LEGS, index=False)

    # ---- write result ----
    def clean(o):
        if isinstance(o, dict):
            return {str(k): clean(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [clean(v) for v in o]
        if isinstance(o, (np.integer,)):
            return int(o)
        if isinstance(o, (np.floating,)):
            v = float(o)
            return None if not np.isfinite(v) else v
        if isinstance(o, float):
            return None if not np.isfinite(o) else o
        return o

    result = {
        "round": "544",
        "sample_id": SAMPLE_ID,
        "generated_utc": pd.Timestamp.now("UTC").isoformat(),
        "seed": SEED,
        "bootstrap_draws": N_BOOT,
        "preflight": preflight,
        "cohort": {
            "n": int(len(cohort)),
            "games": int(cohort["game_key"].nunique()),
            "dates": sorted(cohort["game_date_pt"].unique().tolist()),
            "by_date_sport_market": clean(subset_metrics(cohort).get("n")),
            "by_sport": clean(by_sport),
            "by_sport_market": clean(by_sport_market),
            "by_date": clean(by_date),
            "by_model_source": clean(by_source),
            "by_nba_market": clean(by_market_nba),
            "by_ask_bucket": clean(by_bucket),
            "minutes_to_tip": clean(cohort["minutes_to_tip"].describe().to_dict()),
            "overlap_forward_tracker_log": int(cohort["ticker"].isin(logtk).sum()),
        },
        "registered_looks": clean(look_out),
        "descriptive_ci": clean(desc_ci),
        "audit": clean(audit),
    }
    with open(OUT_RESULT, "w") as fh:
        json.dump(result, fh, indent=1, sort_keys=True)
    print("wrote", OUT_RESULT, "and", OUT_LEGS)


if __name__ == "__main__":
    main()
