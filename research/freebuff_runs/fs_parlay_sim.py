#!/usr/bin/env python3
"""FS-PARLAY: full-season parlay construction, RFQ haircut and bankroll simulator.

Runs on Agent37. Reads staged compact parquets from AGENT37_INPUT_DIR[/stage].
Builds tickets per slate date across construction rules, applies fee-adjusted
payouts and RFQ fill-to-posted haircuts, reports season-by-season results,
walk-forward rule selection, bootstrap CIs, BH correction, and bankroll paths.
"""
import json
import os
import time
import warnings
from collections import defaultdict

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy import stats

warnings.filterwarnings("ignore")
SEED = 20261227
B_BOOT = 200
HAIRCUTS = [1.0, 0.64, 0.40, 0.10]
PRIMARY_R = 0.64
MAX_LEGS = 64

BANDS = [
    ("ask_10_50", 0.10, 0.50),
    ("ask_50_70", 0.50, 0.70),
    ("ask_70_85", 0.70, 0.85),
    ("ask_85_95", 0.85, 0.95),
    ("ask_95_99", 0.95, 0.99),
]
BUCKETS = [
    ("core_10_50", 10.0, 50.0),
    ("x250_150_350", 150.0, 350.0),
    ("x500_350_750", 350.0, 750.0),
    ("x1000_750_2000", 750.0, 2000.0),
]
SIDES = ["yes", "no", "mixed"]
ALTS = ["all", "main"]
CAPS = ["player", "game"]
SPORT_MIXES = ["all", "props", "NBA", "NCAAB"]
RANKS = ["ev", "prob"]


def build_configs():
    cfgs = []
    cid = 0
    for side in SIDES:
        for bname, lo, hi in BANDS:
            for alt in ALTS:
                for cap in CAPS:
                    for mix in SPORT_MIXES:
                        for rank in RANKS:
                            cfgs.append({
                                "cfg_id": cid, "side": side, "band": bname,
                                "band_lo": lo, "band_hi": hi, "alt": alt,
                                "cap": cap, "sport_mix": mix, "rank": rank,
                            })
                            cid += 1
    return cfgs


def bh_adjust(pvals):
    p = np.asarray(pvals, dtype=np.float64)
    out = np.full(len(p), np.nan)
    ok = np.where(np.isfinite(p))[0]
    if len(ok) == 0:
        return out
    pv = p[ok]
    order = np.argsort(pv)
    ranked = pv[order] * len(pv) / np.arange(1, len(pv) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    ranked = np.clip(ranked, 0, 1)
    out[ok[order]] = ranked
    return out


def resolve_input_dir(d):
    if os.path.exists(os.path.join(d, "fs_parlay_base_NBA.parquet")):
        return d
    s = os.path.join(d, "stage")
    if os.path.exists(os.path.join(s, "fs_parlay_base_NBA.parquet")):
        return s
    return d


def load_base_universe(inp):
    parts = []
    for sp in ["NBA", "NFL", "NHL"]:
        p = os.path.join(inp, f"fs_parlay_base_{sp}.parquet")
        if not os.path.exists(p):
            continue
        d = pq.read_table(p).to_pandas()
        for c in ["ask_yes", "ask_no", "fair_yes", "fair_no", "y_over"]:
            d[c] = pd.to_numeric(d[c], errors="coerce")
        d = d.dropna(subset=["ask_yes", "ask_no", "fair_yes", "fair_no", "y_over"])
        d["alt_abs"] = pd.to_numeric(d["alt_dist"], errors="coerce").abs().fillna(0.0)
        yes = pd.DataFrame({
            "date": d["date"].astype(str), "season": d["season"].astype(str),
            "sport": sp, "game_key": sp + "|" + d["gid"].astype(str),
            "player_key": sp + "|" + d["pid"].astype(str),
            "side": "yes", "ask": d["ask_yes"], "fair": d["fair_yes"],
            "hit": d["y_over"].astype(int), "alt_abs": d["alt_abs"],
            "market": d["market_short"].astype(str), "line": d["line"],
        })
        no = pd.DataFrame({
            "date": d["date"].astype(str), "season": d["season"].astype(str),
            "sport": sp, "game_key": sp + "|" + d["gid"].astype(str),
            "player_key": sp + "|" + d["pid"].astype(str),
            "side": "no", "ask": d["ask_no"], "fair": d["fair_no"],
            "hit": 1 - d["y_over"].astype(int), "alt_abs": d["alt_abs"],
            "market": d["market_short"].astype(str), "line": d["line"],
        })
        parts.extend([yes, no])
    pth = os.path.join(inp, "fs_parlay_base_NCAAB.parquet")
    if os.path.exists(pth):
        d = pq.read_table(pth).to_pandas()
        d["ask_yes"] = pd.to_numeric(d["ask_yes"], errors="coerce")
        d["fair_yes"] = pd.to_numeric(d["fair_yes"], errors="coerce")
        d["y_over"] = pd.to_numeric(d["y_over"], errors="coerce")
        d = d.dropna(subset=["ask_yes", "fair_yes", "y_over"])
        d["side_l"] = d["side"].astype(str).str.lower()
        g = pd.DataFrame({
            "date": d["date"].astype(str), "season": d["season"].astype(str),
            "sport": "NCAAB", "game_key": "NCAAB|" + d["gid"].astype(str),
            "player_key": "NCAAB|" + d["gid"].astype(str) + "|" + d["market_short"].astype(str) + "|" + d["side_l"],
            "side": d["side_l"], "ask": d["ask_yes"], "fair": d["fair_yes"],
            "hit": d["y_over"].astype(int), "alt_abs": 0.0,
            "market": d["market_short"].astype(str), "line": d["line"],
        })
        parts.append(g)
    df = pd.concat(parts, ignore_index=True)
    df["p_use"] = df["fair"].astype(float)
    return clean_legs(df)


def load_oos_universe(inp):
    parts = []
    for sp in ["NBA", "NFL", "NHL"]:
        p = os.path.join(inp, f"fs_parlay_oos_{sp}.parquet")
        if not os.path.exists(p):
            continue
        d = pq.read_table(p).to_pandas()
        d = d.dropna(subset=["ask_yes", "ask_no", "fair_yes", "fair_no", "y_over", "p_best"])
        d["alt_abs"] = pd.to_numeric(d["alt_dist"], errors="coerce").abs().fillna(0.0)
        pb = np.clip(pd.to_numeric(d["p_best"], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
        yes = pd.DataFrame({
            "date": d["date"].astype(str), "season": d["season"].astype(str),
            "sport": sp, "game_key": sp + "|" + d["gid"].astype(str),
            "player_key": sp + "|" + d["pid"].astype(str),
            "side": "yes", "ask": d["ask_yes"], "fair": d["fair_yes"],
            "hit": d["y_over"].astype(int), "alt_abs": d["alt_abs"],
            "market": d["market_short"].astype(str), "line": d["line"],
            "p_use": pb,
        })
        no = pd.DataFrame({
            "date": d["date"].astype(str), "season": d["season"].astype(str),
            "sport": sp, "game_key": sp + "|" + d["gid"].astype(str),
            "player_key": sp + "|" + d["pid"].astype(str),
            "side": "no", "ask": d["ask_no"], "fair": d["fair_no"],
            "hit": 1 - d["y_over"].astype(int), "alt_abs": d["alt_abs"],
            "market": d["market_short"].astype(str), "line": d["line"],
            "p_use": 1.0 - pb,
        })
        parts.extend([yes, no])
    pth = os.path.join(inp, "fs_parlay_oos_NCAAB.parquet")
    if os.path.exists(pth):
        d = pq.read_table(pth).to_pandas()
        d = d.dropna(subset=["ask_yes", "fair_yes", "y_over", "p_best"])
        d["side_l"] = d["side"].astype(str).str.lower()
        g = pd.DataFrame({
            "date": d["date"].astype(str), "season": d["season"].astype(str),
            "sport": "NCAAB", "game_key": "NCAAB|" + d["gid"].astype(str),
            "player_key": "NCAAB|" + d["gid"].astype(str) + "|" + d["market_short"].astype(str) + "|" + d["side_l"],
            "side": d["side_l"], "ask": d["ask_yes"], "fair": d["fair_yes"],
            "hit": d["y_over"].astype(int), "alt_abs": 0.0,
            "market": d["market_short"].astype(str), "line": d["line"],
            "p_use": pd.to_numeric(d["p_best"], errors="coerce"),
        })
        parts.append(g)
    df = pd.concat(parts, ignore_index=True)
    return clean_legs(df)


def clean_legs(df):
    for c in ["ask", "fair", "hit", "p_use", "alt_abs", "line"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df = df.dropna(subset=["ask", "fair", "hit", "p_use", "date", "season", "sport"])
    df = df[(df.ask > 0.01) & (df.ask < 0.99)].copy()
    df["fair"] = np.clip(df["fair"], 0.01, 0.99)
    df["p_use"] = np.clip(df["p_use"], 1e-4, 1 - 1e-4)
    df["hit"] = (df["hit"] > 0.5).astype(int)
    df["side"] = df["side"].astype(str).str.lower()
    df["sport"] = df["sport"].astype(str).str.upper()
    df["date"] = df["date"].astype(str)
    df["season"] = df["season"].astype(str)
    df["market"] = df["market"].astype(str)
    df["alt_abs"] = df["alt_abs"].fillna(0.0)
    return df.reset_index(drop=True)


def load_panel(path, mode, inp):
    if mode == "corr":
        d = pq.read_table(os.path.join(inp, path)).to_pandas()
        df = pd.DataFrame({
            "date": d["date"].astype(str), "season": "2026-27",
            "sport": d["sport"].astype(str).str.upper(),
            "game_key": d["sport"].astype(str).str.upper() + "|" + d["game_id"].astype(str),
            "player_key": d["sport"].astype(str).str.upper() + "|" + d["player_key"].astype(str),
            "side": d["side"].astype(str).str.lower(), "ask": d["ask"],
            "fair": d["p"], "hit": d["hit"], "alt_abs": 0.0,
            "market": d["market"].astype(str), "line": d["line"],
            "p_use": d["p"],
        })
    else:
        d = pq.read_table(os.path.join(inp, path)).to_pandas()
        df = pd.DataFrame({
            "date": d["date"].astype(str), "season": "2026-27",
            "sport": d["sport"].astype(str).str.upper(),
            "game_key": d["sport"].astype(str).str.upper() + "|" + d["gid"].astype(str),
            "player_key": d["sport"].astype(str).str.upper() + "|" + d["player_key"].astype(str),
            "side": d["side"].astype(str).str.lower(), "ask": d["ask"],
            "fair": d["p"], "hit": d["hit"], "alt_abs": 0.0,
            "market": d["market_type"].astype(str), "line": d["line"],
            "p_use": d["p"],
        })
    return clean_legs(df)


def filter_config_mask(df, cfg):
    m = (df["ask"].to_numpy() >= cfg["band_lo"]) & (df["ask"].to_numpy() < cfg["band_hi"])
    if cfg["side"] != "mixed":
        m &= (df["side"].to_numpy() == cfg["side"])
    if cfg["alt"] == "main":
        m &= (df["alt_abs"].to_numpy() <= 0.01)
    mix = cfg["sport_mix"]
    sp = df["sport"].to_numpy()
    if mix == "props":
        m &= np.isin(sp, ["NBA", "NFL", "NHL"])
    elif mix in ("NBA", "NCAAB", "NFL", "NHL"):
        m &= (sp == mix)
    return m


def build_tickets(df, configs):
    chunks = []
    cols = ["date", "season", "sport", "game_key", "player_key", "side", "ask", "hit", "p_use", "alt_abs"]
    for cfg in configs:
        m = filter_config_mask(df, cfg)
        sub = df.loc[m, cols].copy()
        if len(sub) < 2:
            continue
        if cfg["rank"] == "ev":
            sub["score"] = np.log(sub["p_use"].to_numpy(float)) - np.log(sub["ask"].to_numpy(float))
        else:
            sub["score"] = sub["p_use"].to_numpy(float)
        sub.sort_values(["date", "score"], ascending=[True, False], inplace=True, kind="mergesort")
        if cfg["cap"] == "player":
            sub.drop_duplicates(["date", "player_key"], keep="first", inplace=True)
        else:
            sub.drop_duplicates(["date", "game_key"], keep="first", inplace=True)
        if len(sub) < 2:
            continue
        g = sub.groupby("date", sort=False)
        sub["leg_rank"] = g.cumcount() + 1
        sub["logM"] = -np.log(sub["ask"].to_numpy(float))
        sub["cum_logM"] = sub.groupby("date", sort=False)["logM"].cumsum()
        sub["logp"] = np.log(sub["p_use"].to_numpy(float))
        sub["cum_logp"] = sub.groupby("date", sort=False)["logp"].cumsum()
        sub["M"] = np.exp(sub["cum_logM"].to_numpy(float))
        sub["fail"] = 1 - sub["hit"].to_numpy(int)
        sub["cum_fail"] = sub.groupby("date", sort=False)["fail"].cumsum()
        sub["pair_new"] = sub.groupby(["date", "game_key"], sort=False).cumcount()
        sub["cum_same_pairs"] = sub.groupby("date", sort=False)["pair_new"].cumsum()
        for bname, lo, hi in BUCKETS:
            cand = sub[(sub["leg_rank"] >= 2) & (sub["leg_rank"] <= MAX_LEGS) & (sub["M"] >= lo)]
            if len(cand) == 0:
                continue
            first = cand.drop_duplicates("date", keep="first")
            first = first[first["M"] <= hi]
            if len(first) == 0:
                continue
            out = pd.DataFrame({
                "cfg_id": cfg["cfg_id"], "side": cfg["side"], "band": cfg["band"],
                "alt": cfg["alt"], "cap": cfg["cap"], "sport_mix": cfg["sport_mix"],
                "rank": cfg["rank"], "bucket": bname, "season": first["season"].to_numpy(),
                "date": first["date"].to_numpy(), "L": first["leg_rank"].to_numpy(int),
                "M": first["M"].to_numpy(float),
                "p_win_ind": np.exp(first["cum_logp"].to_numpy(float)),
                "hit": (first["cum_fail"].to_numpy(int) == 0).astype(int),
                "same_pairs": first["cum_same_pairs"].to_numpy(int),
                "pbar": np.exp(first["cum_logp"].to_numpy(float) / first["leg_rank"].to_numpy(float)),
            })
            chunks.append(out)
    if not chunks:
        return pd.DataFrame()
    t = pd.concat(chunks, ignore_index=True)
    # first-order same-game correlation adjustment using a small pooled rho
    rho = 0.005
    adj = rho * t["same_pairs"].to_numpy(float) * ((1 - t["pbar"].to_numpy(float)) /
                                                    np.clip(t["pbar"].to_numpy(float), 0.05, 0.99))
    adj = np.clip(adj, -1.0, 1.0)
    t["p_win_corr"] = np.clip(t["p_win_ind"].to_numpy(float) * np.exp(adj), 1e-12, 1.0)
    t["L_bin"] = pd.cut(t["L"], bins=[1, 4, 8, 12, 20, 30, 45, 64],
                        labels=["2-4", "5-8", "9-12", "13-20", "21-30", "31-45", "46-64"])
    t["cross_game"] = (t["same_pairs"].to_numpy() == 0)
    return t


def add_haircut_cols(df, r):
    M = df["M"].to_numpy(float)
    hit = df["hit"].to_numpy(float)
    p = df["p_win_ind"].to_numpy(float)
    fee = 0.07 * (1.0 - np.clip(1.0 / np.maximum(M * r, 1.0), 1e-4, 0.999))
    gross = M * r
    profit = hit * gross - 1.0 - fee
    cost = 1.0 + fee
    ev = p * gross - 1.0 - fee
    elg = {}
    for f in (0.01, 0.025, 0.05):
        elg[f] = p * np.log1p(f * (gross - 1.0 - fee)) + (1 - p) * np.log1p(-f * cost)
    out = df.copy()
    out["fee"] = fee
    out["profit"] = profit
    out["cost"] = cost
    out["ev_model"] = ev
    for f, v in elg.items():
        out[f"elg_{f}"] = v
    return out


def boot_ratio(sub, r, seed=SEED):
    n = len(sub)
    if n == 0:
        return {"n": 0, "roi": None, "ci_lo": None, "ci_hi": None, "p": None}
    M = sub["M"].to_numpy(float)
    hit = sub["hit"].to_numpy(float)
    fee = 0.07 * (1.0 - np.clip(1.0 / np.maximum(M * r, 1.0), 1e-4, 0.999))
    profit = hit * (M * r) - 1.0 - fee
    cost = 1.0 + fee
    dates = sub["date"].to_numpy()
    codes, uniq = pd.factorize(dates)
    G = len(uniq)
    gpr = np.bincount(codes, weights=profit)
    gco = np.bincount(codes, weights=cost)
    roi = float(gpr.sum() / gco.sum())
    pval = None
    if G >= 2:
        diff = gpr - roi * gco
        var = (G / (G - 1.0)) * np.sum(diff ** 2) / (gco.sum() ** 2)
        se = float(np.sqrt(max(var, 0.0)))
        pval = float(2 * (1 - stats.norm.cdf(abs(roi / se)))) if se > 0 else 1e-12
    ci_lo = ci_hi = None
    if G >= 5 and n >= 10:
        rng = np.random.default_rng(seed + int(sub["cfg_id"].iloc[0]) + int(sub["L"].iloc[0]) * 7)
        counts = rng.multinomial(G, np.full(G, 1.0 / G), size=B_BOOT).astype(float)
        den = counts @ gco
        num = counts @ gpr
        with np.errstate(divide="ignore", invalid="ignore"):
            b = np.where(den > 0, num / den, np.nan)
        if np.isfinite(b).sum() >= 20:
            lo, hi = np.nanpercentile(b, [2.5, 97.5])
            ci_lo, ci_hi = float(lo), float(hi)
    return {"n": int(n), "roi": round(roi, 5),
            "ci_lo": None if ci_lo is None else round(ci_lo, 5),
            "ci_hi": None if ci_hi is None else round(ci_hi, 5),
            "p": None if pval is None else float(f"{pval:.6g}")}


def summarize_grouped(df, keys, r):
    d = add_haircut_cols(df, r)
    g = d.groupby(keys, sort=False, observed=True)
    agg = g.agg(n=("hit", "size"), hits=("hit", "sum"),
                hit_rate=("hit", "mean"), mean_p=("p_win_ind", "mean"),
                mean_M=("M", "mean"), med_M=("M", "median"),
                mean_L=("L", "mean"), mean_same_pairs=("same_pairs", "mean"),
                cross_frac=("cross_game", "mean"),
                profit=("profit", "sum"), cost=("cost", "sum"),
                ev_sum=("ev_model", "sum"),
                elg1=("elg_0.01", "mean"), elg2=("elg_0.025", "mean"),
                elg5=("elg_0.05", "mean"),
                pwin_sum=("p_win_ind", "sum")).reset_index()
    agg["roi"] = (agg["profit"] / agg["cost"]).round(5)
    agg["model_roi"] = (agg["ev_sum"] / agg["cost"]).round(5)
    agg["hit_over_p"] = (agg["hits"] / agg["pwin_sum"].replace(0, np.nan)).round(4)
    for c in ["hit_rate", "mean_p", "mean_M", "med_M", "mean_L", "mean_same_pairs",
              "cross_frac", "elg1", "elg2", "elg5"]:
        agg[c] = agg[c].round(4)
    for c in ["profit", "cost", "ev_sum"]:
        agg[c] = agg[c].round(3)
    return agg.to_dict(orient="records")


def cells_with_boot(tickets, keys, r, min_n=10):
    d = add_haircut_cols(tickets, r)
    g = d.groupby(keys, sort=False, observed=True)
    agg = g.agg(n=("hit", "size"), hits=("hit", "sum"),
                hit_rate=("hit", "mean"), mean_p=("p_win_ind", "mean"),
                mean_M=("M", "mean"), med_M=("M", "median"),
                mean_L=("L", "mean"), mean_same_pairs=("same_pairs", "mean"),
                cross_frac=("cross_game", "mean"),
                profit=("profit", "sum"), cost=("cost", "sum"),
                ev_sum=("ev_model", "sum"),
                elg1=("elg_0.01", "mean"), elg2=("elg_0.025", "mean"),
                elg5=("elg_0.05", "mean"),
                pwin_sum=("p_win_ind", "sum")).reset_index()
    cells = []
    indices = g.indices
    for row in agg.itertuples(index=False):
        key = tuple(getattr(row, k) for k in keys)
        sub = tickets.iloc[indices[key]]
        bs = boot_ratio(sub, r) if row.n >= min_n else {"ci_lo": None, "ci_hi": None, "p": None}
        rec = {k: (v.item() if hasattr(v, "item") else v) for k, v in zip(keys, key)}
        rec.update({
            "n": int(row.n), "hits": int(row.hits),
            "hit_rate": round(float(row.hit_rate), 4),
            "mean_p": round(float(row.mean_p), 4),
            "hit_over_p": round(float(row.hits / row.pwin_sum), 4) if row.pwin_sum > 0 else None,
            "mean_M": round(float(row.mean_M), 2),
            "med_M": round(float(row.med_M), 2),
            "mean_L": round(float(row.mean_L), 2),
            "mean_same_pairs": round(float(row.mean_same_pairs), 2),
            "cross_frac": round(float(row.cross_frac), 4),
            "profit": round(float(row.profit), 3),
            "cost": round(float(row.cost), 3),
            "roi": round(float(row.profit / row.cost), 5),
            "model_roi": round(float(row.ev_sum / row.cost), 5),
            "elg1": round(float(row.elg1), 5),
            "elg2": round(float(row.elg2), 5),
            "elg5": round(float(row.elg5), 5),
            "ci_lo": bs["ci_lo"], "ci_hi": bs["ci_hi"], "p": bs["p"],
        })
        cells.append(rec)
    return cells


def run_universe(name, df, configs, do_boot=True):
    t0 = time.time()
    tickets = build_tickets(df, configs)
    res = {
        "universe": name, "n_legs": int(len(df)),
        "seasons": sorted(df["season"].unique().tolist()),
        "dates": int(df["date"].nunique()),
        "date_range": [str(df["date"].min()), str(df["date"].max())],
        "n_tickets": int(len(tickets)),
    }
    if len(tickets) == 0:
        res["note"] = "no tickets formed"
        return res, tickets
    res["ticket_summary"] = {
        "median_L": float(tickets["L"].median()),
        "median_M": round(float(tickets["M"].median()), 2),
        "frac_cross_game": round(float(tickets["cross_game"].mean()), 4),
        "frac_with_same_game_pairs": round(float((~tickets["cross_game"]).mean()), 4),
    }
    # factor summaries at primary haircut
    factor_cols = ["side", "band", "alt", "cap", "sport_mix", "rank", "bucket", "season", "L_bin"]
    fac = {}
    for fc in factor_cols:
        if fc == "season":
            fac[fc] = summarize_grouped(tickets, ["season"], PRIMARY_R)
        else:
            fac[fc] = summarize_grouped(tickets, [fc], PRIMARY_R)
    res["factor_summaries_r064"] = fac
    # haircut sensitivity overall and by bucket/season/side
    haircut_summary = {}
    for r in HAIRCUTS:
        haircut_summary[str(r)] = {
            "overall": summarize_grouped(tickets, ["season"], r),
            "by_bucket": summarize_grouped(tickets, ["bucket"], r),
            "by_side": summarize_grouped(tickets, ["side"], r),
        }
    res["haircut_summaries"] = haircut_summary
    # cell stats with bootstrap at primary haircut
    keys = ["cfg_id", "side", "band", "alt", "cap", "sport_mix", "rank", "bucket", "season"]
    cells = cells_with_boot(tickets, keys, PRIMARY_R, min_n=10) if do_boot else []
    if cells:
        pvals = [np.nan if c["p"] is None else c["p"] for c in cells]
        q = bh_adjust(pvals)
        for c, qq in zip(cells, q):
            c["bh_q"] = None if not np.isfinite(qq) else float(f"{qq:.6g}")
        res["n_cells_tested_n10"] = int(sum(1 for x in pvals if np.isfinite(x)))
        res["all_primary_pvals"] = [float(f"{x:.6g}") for x in pvals if np.isfinite(x)]
        # top cells by ROI and by model ROI after requiring n>=10
        valid = [c for c in cells if c["n"] >= 10]
        by_roi = sorted(valid, key=lambda x: x["roi"], reverse=True)
        by_model = sorted(valid, key=lambda x: x["model_roi"], reverse=True)
        res["top_cells_by_roi_r064"] = by_roi[:25]
        res["top_cells_by_model_roi_r064"] = by_model[:25]
        res["bh_significant_positive_r064"] = [
            c for c in valid if c["bh_q"] is not None and c["bh_q"] < 0.05 and c["roi"] > 0
        ][:100]
        res["n_bh_sig_positive_r064"] = int(sum(
            1 for c in valid if c["bh_q"] is not None and c["bh_q"] < 0.05 and c["roi"] > 0))
        res["n_bh_sig_negative_r064"] = int(sum(
            1 for c in valid if c["bh_q"] is not None and c["bh_q"] < 0.05 and c["roi"] < 0))
        # survivors: positive ROI with CI lower > 0 in every season
        seasons = sorted(tickets["season"].unique())
        by_rule = defaultdict(dict)
        for c in valid:
            by_rule[(c["cfg_id"], c["side"], c["band"], c["alt"], c["cap"],
                     c["sport_mix"], c["rank"], c["bucket"])][c["season"]] = c
        surv = []
        for k, dct in by_rule.items():
            if all(s in dct for s in seasons):
                if all(dct[s]["roi"] > 0 and dct[s]["ci_lo"] is not None and dct[s]["ci_lo"] > 0
                       for s in seasons):
                    surv.append({
                        "cfg": list(k[:7]), "bucket": k[7],
                        "season_roi": {s: dct[s]["roi"] for s in seasons},
                        "season_ci_lo": {s: dct[s]["ci_lo"] for s in seasons},
                        "season_n": {s: dct[s]["n"] for s in seasons},
                        "max_bh_q": max([dct[s]["bh_q"] if dct[s]["bh_q"] is not None else 1
                                         for s in seasons]),
                    })
        res["survivors_all_seasons_ci_pos"] = surv
        # maximin rules (highest worst-season ROI, point estimate, n>=10 each season)
        maximin = []
        for k, dct in by_rule.items():
            if all(s in dct for s in seasons):
                min_roi = min(dct[s]["roi"] for s in seasons)
                maximin.append({
                    "cfg": list(k[:7]), "bucket": k[7], "min_season_roi": min_roi,
                    "season_roi": {s: dct[s]["roi"] for s in seasons},
                    "season_n": {s: dct[s]["n"] for s in seasons},
                    "season_ci_lo": {s: dct[s]["ci_lo"] for s in seasons},
                })
        maximin.sort(key=lambda x: x["min_season_roi"], reverse=True)
        res["top_maximin_rules"] = maximin[:25]
        res["n_rules_evaluated_all_seasons"] = len(maximin)
    res["runtime_sec"] = round(time.time() - t0, 1)
    return res, tickets


def subset_metrics(sub, r, seed=SEED):
    if len(sub) == 0:
        return {"n": 0, "hits": 0, "roi": None, "ci_lo": None, "ci_hi": None,
                "p": None, "model_roi": None, "mean_p": None, "mean_M": None, "mean_L": None}
    bs = boot_ratio(sub, r, seed=seed)
    d = add_haircut_cols(sub, r)
    return {
        "n": int(len(sub)), "hits": int(d["hit"].sum()),
        "hit_rate": round(float(d["hit"].mean()), 4),
        "roi": bs["roi"], "ci_lo": bs["ci_lo"], "ci_hi": bs["ci_hi"], "p": bs["p"],
        "model_roi": round(float(d["ev_model"].sum() / d["cost"].sum()), 5),
        "mean_p": round(float(d["p_win_ind"].mean()), 4),
        "mean_M": round(float(d["M"].mean()), 2),
        "mean_L": round(float(d["L"].mean()), 2),
        "mean_L_max": int(d["L"].max()),
        "elg1": round(float(d["elg_0.01"].mean()), 5),
        "elg2": round(float(d["elg_0.025"].mean()), 5),
        "elg5": round(float(d["elg_0.05"].mean()), 5),
        "date_min": str(d["date"].min()), "date_max": str(d["date"].max()),
    }


def walkforward_select(tickets, label):
    out = {"label": label, "buckets": {}}
    if len(tickets) == 0:
        return out
    r = PRIMARY_R
    keys = ["cfg_id", "side", "band", "alt", "cap", "sport_mix", "rank", "bucket", "season"]
    d = add_haircut_cols(tickets, r)
    for bname, _, _ in BUCKETS:
        tb = d[d["bucket"] == bname]
        if len(tb) == 0:
            out["buckets"][bname] = {"note": "no tickets"}
            continue
        bres = {}
        if "2024-25" in tb["season"].unique():
            s1 = tb[tb["season"] == "2024-25"].copy()
            dates = np.sort(s1["date"].unique())
            if len(dates) >= 4:
                cut = dates[int(len(dates) * 0.6)]
            else:
                cut = dates[0]
            tr = s1[s1["date"] < cut]
            te = s1[s1["date"] >= cut]
            # choose cfg on train by model ROI with n>=10
            g = tr.groupby("cfg_id").agg(n=("hit", "size"), profit=("profit", "sum"),
                                         cost=("cost", "sum"), ev=("ev_model", "sum"))
            cand = g[(g["n"] >= 10) & (g["cost"] > 0)]
            if len(cand):
                best_cfg = int((cand["ev"] / cand["cost"]).idxmax())
                crows = d[(d["cfg_id"] == best_cfg) & (d["bucket"] == bname) & (d["season"] == "2024-25")]
                cmeta = {k: (crows[k].iloc[0].item() if hasattr(crows[k].iloc[0], "item") else crows[k].iloc[0])
                         for k in ["cfg_id", "side", "band", "alt", "cap", "sport_mix", "rank"]}
                bres["2024-25"] = {
                    "selected_on": f"first 60% dates of 2024-25 (< {cut})",
                    "rule": cmeta,
                    "train": subset_metrics(crows[crows["date"] < cut], r),
                    "test": subset_metrics(crows[crows["date"] >= cut], r),
                    "full_season": subset_metrics(crows, r),
                }
            else:
                bres["2024-25"] = {"note": "no cfg with n>=10 in train"}
        if "2025-26" in tb["season"].unique() and "2024-25" in tb["season"].unique():
            tr = tb[tb["season"] == "2024-25"]
            g = tr.groupby("cfg_id").agg(n=("hit", "size"), profit=("profit", "sum"),
                                         cost=("cost", "sum"), ev=("ev_model", "sum"))
            cand = g[(g["n"] >= 10) & (g["cost"] > 0)]
            if len(cand):
                best_cfg = int((cand["ev"] / cand["cost"]).idxmax())
                crow = tb[(tb["cfg_id"] == best_cfg) & (tb["season"] == "2025-26")]
                crows = d[(d["cfg_id"] == best_cfg) & (d["bucket"] == bname) & (d["season"] == "2024-25")]
                cmeta = {k: (crows[k].iloc[0].item() if hasattr(crows[k].iloc[0], "item") else crows[k].iloc[0])
                         for k in ["cfg_id", "side", "band", "alt", "cap", "sport_mix", "rank"]}
                bres["2025-26"] = {
                    "selected_on": "full 2024-25 season",
                    "rule": cmeta,
                    "train": subset_metrics(crows, r),
                    "test": subset_metrics(crow, r),
                }
            else:
                bres["2025-26"] = {"note": "no cfg with n>=10 in 2024-25"}
        out["buckets"][bname] = bres
    return out


def bankroll_sim(sub, r, start=100.0):
    if len(sub) == 0:
        return {}
    s = sub.sort_values("date")
    M = s["M"].to_numpy(float)
    hit = s["hit"].to_numpy(float)
    fee = 0.07 * (1.0 - np.clip(1.0 / np.maximum(M * r, 1.0), 1e-4, 0.999))
    policies = [
        ("flat_1", "flat", 1.0, 1.0, 2.5),
        ("flat_2_5", "flat", 2.5, 1.0, 2.5),
        ("frac_1pct_cap", "frac", 0.01, 1.0, 2.5),
        ("frac_2_5pct_cap", "frac", 0.025, 1.0, 2.5),
        ("frac_5pct_cap", "frac", 0.05, 1.0, 2.5),
    ]
    out = {}
    for pname, typ, val, floor, cap in policies:
        B = float(start)
        peak = B
        maxdd = 0.0
        max_win = 0.0
        total_staked = 0.0
        n_bet = 0
        n_win = 0
        for i in range(len(M)):
            fee_i = float(fee[i])
            if typ == "flat":
                stake = val
            else:
                stake = min(cap, max(floor, val * B))
            if B <= stake * (1.0 + fee_i) or stake <= 0:
                continue
            if typ == "frac":
                stake = min(stake, B / (1.0 + fee_i))
            B += stake * (hit[i] * M[i] * r - 1.0 - fee_i)
            if B < 0:
                B = 0.0
            total_staked += stake
            n_bet += 1
            if hit[i] > 0:
                n_win += 1
                w = stake * (M[i] * r - 1.0 - fee_i)
                if w > max_win:
                    max_win = w
            peak = max(peak, B)
            dd = (peak - B) / peak if peak > 0 else 0.0
            if dd > maxdd:
                maxdd = dd
        out[pname] = {
            "start": start, "terminal": round(B, 2),
            "total_profit": round(B - start, 2),
            "roi_on_start": round((B - start) / start, 4),
            "max_drawdown": round(maxdd, 4),
            "max_single_win": round(max_win, 2),
            "tickets_bet": int(n_bet), "tickets_won": int(n_win),
            "tickets_skipped": int(len(M) - n_bet),
            "total_staked": round(total_staked, 2),
        }
    return out


def pick_canonical_cfgs(configs):
    # fixed a priori rules for reporting / bankroll illustration
    wanted = []
    for side in ["no", "yes", "mixed"]:
        for band in ["ask_85_95", "ask_70_85", "ask_50_70"]:
            for mix in ["all", "props", "NBA", "NCAAB"]:
                for cap in ["player", "game"]:
                    for alt in ["main", "all"]:
                        for rank in ["ev", "prob"]:
                            wanted.append((side, band, alt, cap, mix, rank))
    out = []
    for c in configs:
        key = (c["side"], c["band"], c["alt"], c["cap"], c["sport_mix"], c["rank"])
        if key in set(wanted):
            out.append(c["cfg_id"])
    return out


def selected_rule_bankroll(tickets, selected_rules, buckets, label):
    out = {}
    if len(tickets) == 0:
        return out
    d = add_haircut_cols(tickets, PRIMARY_R)
    for bname, _, _ in buckets:
        for rule_name, cfg_id in selected_rules.items():
            sub = d[(d["bucket"] == bname) & (d["cfg_id"] == cfg_id)]
            if len(sub) == 0:
                continue
            for season in sorted(sub["season"].unique()):
                s = sub[sub["season"] == season]
                out[f"{rule_name}|{bname}|{season}"] = {
                    "rule_name": rule_name, "cfg_id": int(cfg_id), "bucket": bname,
                    "season": season, "metrics_r064": subset_metrics(s, PRIMARY_R),
                    "metrics_r100": subset_metrics(s, 1.0),
                    "bankroll_r064_start100": bankroll_sim(s, PRIMARY_R, start=100.0),
                    "bankroll_r100_start100": bankroll_sim(s, 1.0, start=100.0),
                }
    return out


def main():
    t0 = time.time()
    inp = resolve_input_dir(os.environ.get("AGENT37_INPUT_DIR", "."))
    outdir = os.environ.get("AGENT37_OUTPUT_DIR", ".")
    os.makedirs(outdir, exist_ok=True)
    configs = build_configs()
    cfg_ids = pick_canonical_cfgs(configs)
    results = {
        "meta": {
            "seed": SEED, "primary_haircut": PRIMARY_R,
            "haircuts": HAIRCUTS, "bands": BANDS, "buckets": BUCKETS,
            "n_configs": len(configs), "max_legs": MAX_LEGS,
        },
        "universes": {},
        "walkforward": {},
        "bankroll_selected": {},
    }
    # 1) historical base market-fair 3 seasons
    base = load_base_universe(inp)
    res_base, tick_base = run_universe("base_fair_3seasons", base, configs)
    results["universes"]["base_fair_3seasons"] = res_base
    results["walkforward"]["base_fair"] = walkforward_select(tick_base, "base_fair")
    results["bankroll_selected"]["base_fair"] = selected_rule_bankroll(tick_base, {}, BUCKETS, "base_fair")
    del tick_base, base
    # 2) historical OOS model 2 seasons
    oos = load_oos_universe(inp)
    res_oos, tick_oos = run_universe("oos_model_2seasons", oos, configs)
    results["universes"]["oos_model_2seasons"] = res_oos
    results["walkforward"]["oos_model"] = walkforward_select(tick_oos, "oos_model")
    results["bankroll_selected"]["oos_model"] = selected_rule_bankroll(tick_oos, {}, BUCKETS, "oos_model")
    # canonical rules for OOS bankroll illustration
    canon = {}
    # find ids for a few canonical rules
    def find_cfg(side, band, alt, cap, mix, rank):
        for c in configs:
            if (c["side"], c["band"], c["alt"], c["cap"], c["sport_mix"], c["rank"]) == (side, band, alt, cap, mix, rank):
                return c["cfg_id"]
        return None
    canon_rules = {}
    for side in ["no", "yes", "mixed"]:
        for cap in ["player", "game"]:
            cid = find_cfg(side, "ask_85_95", "main", cap, "all", "ev")
            if cid is not None:
                canon_rules[f"{side}_{cap}_85_95_main_all_ev"] = cid
    for cap in ["player", "game"]:
        cid = find_cfg("no", "ask_70_85", "all", cap, "props", "ev")
        if cid is not None:
            canon_rules[f"no_{cap}_70_85_all_props_ev"] = cid
    results["canonical_cfg_ids"] = canon_rules
    results["bankroll_canonical_oos"] = selected_rule_bankroll(tick_oos, canon_rules, BUCKETS, "oos_model")
    del tick_oos, oos
    # 3) current-season real-ask panels
    for mode, fname, label in [
        ("corr", "fs_parlay_corr_legs.parquet", "forward_corr_57dates"),
        ("panel", "fs_parlay_panel_h60.parquet", "forward_panel_h60"),
    ]:
        pth = os.path.join(inp, fname)
        if not os.path.exists(pth):
            results["universes"][label] = {"note": "missing " + fname}
            continue
        p = load_panel(fname, mode, inp)
        rp, _ = run_universe(label, p, configs)
        results["universes"][label] = rp
        del p
    results["runtime_sec"] = round(time.time() - t0, 1)
    out_path = os.path.join(outdir, "fs_parlay_sim_results.json")
    with open(out_path, "w") as f:
        json.dump(results, f, indent=1, default=str)
    # compact run marker
    with open(os.path.join(outdir, "fs_parlay_sim_marker.json"), "w") as f:
        json.dump({"runtime_sec": results["runtime_sec"],
                   "universes": {k: {"n_tickets": v.get("n_tickets"),
                                     "n_cells_tested": v.get("n_cells_tested_n10"),
                                     "n_bh_sig_pos": v.get("n_bh_sig_positive_r064")}
                                 for k, v in results["universes"].items()}},
                  f, indent=1)
    print(json.dumps({"runtime_sec": results["runtime_sec"],
                      "universes": {k: v.get("n_tickets") for k, v in results["universes"].items()}},
                     default=str))


if __name__ == "__main__":
    main()
