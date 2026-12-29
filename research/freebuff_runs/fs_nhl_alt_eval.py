#!/usr/bin/env python3
"""FS-NHL analysis part 1: season-by-season alt thresholds, book market prices, filters, forward check.

Runs on Agent37 (heavy bootstrap offload). Reads compact parquet inputs from AGENT37_INPUT_DIR:
  panel.parquet, contracts_lines.parquet, f3_matched.parquet, sidecar_matched.parquet,
  real_bets_matched.parquet, box_players.parquet (if present)
Writes JSON summaries to AGENT37_OUTPUT_DIR. No database, no betting, read-only inputs.
"""
from __future__ import annotations

import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 20261227
B = int(os.environ.get("FS_NHL_B", "1000"))
FEE_TAKER = 0.07
MIN_N = 30
IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "."))
OUT.mkdir(parents=True, exist_ok=True)

TEST_THRESH = {
    "goals": [1, 2, 3, 4],
    "assists": [1, 2, 3, 4],
    "points": [1, 2, 3, 4],
    "sog": [1, 2, 3, 4, 5, 6],
}
FILTER_MODEL_THRESH = {
    "goals": [1, 2, 3],
    "assists": [1, 2, 3],
    "points": [1, 2, 3],
    "sog": [1, 2, 3, 4, 5],
}
STAT_COL = {"goals": "y_goals", "assists": "y_assists", "points": "y_points", "sog": "y_sog"}
MARKET_STAT = {"player_points": "points", "player_shots_on_goal": "sog"}
FILTERS = [
    "all", "toi_high", "toi_low", "pp_share_high", "pp_share_low", "pp_unit_high",
    "shifts_high", "pos_F", "pos_D", "home", "away", "b2b", "rest_ge3",
    "three_in_four", "backup", "goalie_b2b", "g_workload_high",
    "travel_high", "opp_ga10_high", "opp_sog_a10_high", "bottom_share_high",
]


def safe(o):
    if isinstance(o, dict):
        return {str(k): safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe(v) for v in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def kalshi_fee(p, rate=FEE_TAKER):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def bh_q(pvals):
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    out = np.full(m, np.nan)
    ok = np.isfinite(p)
    idx = np.where(ok)[0]
    if len(idx) == 0:
        return out
    order = idx[np.argsort(p[idx], kind="mergesort")]
    mm = len(idx)
    prev = 1.0
    for rank in range(mm, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * mm / rank)
        out[i] = min(1.0, val)
        prev = val
    return out


class SeasonBoot:
    def __init__(self, groups, seed):
        s = pd.Series(np.asarray(groups, dtype=object))
        s = s.where(s.notna(), "NA")
        s = s.astype(str).replace({"nan": "NA", "None": "NA", "<NA>": "NA"})
        codes, uniq = pd.factorize(s, sort=False)
        if (codes < 0).any():
            codes = np.where(codes < 0, len(uniq), codes)
        self.codes = codes
        self.C = len(uniq)
        rng = np.random.default_rng(seed)
        self.W = rng.multinomial(self.C, np.full(self.C, 1.0 / self.C), size=B).astype(np.float64)
        self.Wden = self.W.sum(axis=1)

    def mean_ci(self, vals, mask=None, seed=None):
        if mask is None:
            vals = np.asarray(vals, float)
            codes = self.codes
        else:
            vals = np.asarray(vals, float)[mask]
            codes = self.codes[mask]
        if len(vals) < 1:
            return None
        sums = np.bincount(codes, weights=vals, minlength=self.C)
        cnts = np.bincount(codes, minlength=self.C).astype(float)
        den = self.W @ cnts
        num = self.W @ sums
        ok = den > 0
        if not ok.any():
            return None
        boot = np.full(B, np.nan)
        boot[ok] = num[ok] / den[ok]
        boot = boot[np.isfinite(boot)]
        if len(boot) < 10:
            return None
        est = float(np.nanmean(vals))
        lo, hi = np.percentile(boot, [2.5, 97.5])
        p_le0 = float((1 + np.sum(boot <= 0)) / (len(boot) + 1))
        p_ge0 = float((1 + np.sum(boot >= 0)) / (len(boot) + 1))
        return {
            "n": int(len(vals)), "est": est, "lo": float(lo), "hi": float(hi),
            "p_le0": min(1.0, p_le0), "p_ge0": min(1.0, p_ge0),
            "p_two": min(1.0, 2 * min(p_le0, p_ge0)),
        }


def eval_hit_edge_roi(hit, price, mask, sb):
    """Return hit rate CI, edge vs price CI (pp), ROI after exact taker fee CI (%)."""
    hit = np.asarray(hit, float)
    price = np.asarray(price, float)
    valid = mask & np.isfinite(hit) & np.isfinite(price) & (price > 0) & (price < 1)
    out = {"n": int(valid.sum())}
    if valid.sum() < 1:
        return out
    h = sb.mean_ci(hit, valid)
    edge = hit - price
    e = sb.mean_ci(edge, valid)
    cost = price + kalshi_fee(price)
    roi = (hit - cost) / cost
    r = sb.mean_ci(roi, valid)
    out.update({
        "hit_rate": h["est"], "hit_ci": [h["lo"], h["hi"]],
        "mean_price": float(np.nanmean(price[valid])),
        "edge_pp": e["est"] * 100.0, "edge_ci": [e["lo"] * 100.0, e["hi"] * 100.0],
        "p_edge_le0": e["p_le0"],
        "roi_pct": r["est"] * 100.0, "roi_ci": [r["lo"] * 100.0, r["hi"] * 100.0],
        "p_roi_le0": r["p_le0"],
    })
    return out


def make_thresholds(df, train_mask):
    d = df[train_mask]
    th = {}
    for c in ["toi_prior", "pp_share_prior", "pp_unit_share_prior", "shifts_prior",
              "g_workload", "travel_km", "opp_team_ga10", "opp_team_sog_a10", "bottom_share"]:
        if c in d.columns:
            v = pd.to_numeric(d[c], errors="coerce")
            th[c + "_med"] = float(v.quantile(0.5)) if v.notna().any() else np.nan
            th[c + "_q75"] = float(v.quantile(0.75)) if v.notna().any() else np.nan
    return th


def filter_masks(df, th):
    x = df
    out = {"all": pd.Series(True, index=x.index)}
    def num(c):
        return pd.to_numeric(x[c], errors="coerce") if c in x.columns else pd.Series(np.nan, index=x.index)
    toi = num("toi_prior"); pps = num("pp_share_prior"); ppu = num("pp_unit_share_prior")
    sh = num("shifts_prior"); gw = num("g_workload"); tv = num("travel_km")
    oga = num("opp_team_ga10"); oso = num("opp_team_sog_a10"); bot = num("bottom_share")
    posd = num("pos_D"); home = num("home"); b2b = num("b2b"); rest = num("rest")
    tif = num("three_in_four"); back = num("backup"); gb = num("goalie_b2b")
    out["toi_high"] = toi >= th.get("toi_prior_med", np.nan)
    out["toi_low"] = toi < th.get("toi_prior_med", np.nan)
    out["pp_share_high"] = pps >= th.get("pp_share_prior_q75", np.nan)
    out["pp_share_low"] = pps <= th.get("pp_share_prior_med", np.nan)
    out["pp_unit_high"] = ppu >= th.get("pp_unit_share_prior_q75", np.nan)
    out["shifts_high"] = sh >= th.get("shifts_prior_med", np.nan)
    out["pos_F"] = posd == 0
    out["pos_D"] = posd == 1
    out["home"] = home == 1
    out["away"] = home == 0
    out["b2b"] = b2b == 1
    out["rest_ge3"] = rest >= 3
    out["three_in_four"] = tif == 1
    out["backup"] = back == 1
    out["goalie_b2b"] = gb == 1
    out["g_workload_high"] = gw >= th.get("g_workload_q75", np.nan)
    out["travel_high"] = tv >= th.get("travel_km_med", np.nan)
    out["opp_ga10_high"] = oga >= th.get("opp_team_ga10_med", np.nan)
    out["opp_sog_a10_high"] = oso >= th.get("opp_team_sog_a10_med", np.nan)
    out["bottom_share_high"] = bot >= th.get("bottom_share_med", np.nan)
    return out


def main():
    panel = pd.read_parquet(IN / "panel.parquet")
    panel["gid"] = panel["gid"].astype(str)
    panel["pid"] = panel["pid"].astype(str)
    panel["season"] = panel["season"].astype(str)
    contracts = pd.read_parquet(IN / "contracts_lines.parquet")
    contracts["gid"] = contracts["gid"].astype(str)
    contracts["pid"] = contracts["pid"].astype(str)
    f3 = pd.read_parquet(IN / "f3_matched.parquet")
    sidecar = pd.read_parquet(IN / "sidecar_matched.parquet") if (IN / "sidecar_matched.parquet").exists() else None
    rb = pd.read_parquet(IN / "real_bets_matched.parquet") if (IN / "real_bets_matched.parquet").exists() else None

    seasons = ["2023-24", "2024-25", "2025-26", "2026-27"]
    train_map = {
        "2023-24": ["2023-24"],
        "2024-25": ["2023-24"],
        "2025-26": ["2023-24", "2024-25"],
        "2026-27": ["2023-24", "2024-25", "2025-26"],
    }
    # season bootstrap objects and thresholds
    sb = {}
    for s in seasons:
        d = panel[panel["season"] == s]
        sb[s] = SeasonBoot(d["gid"].values, seed=SEED + int(s[:4]))
    thresholds = {s: make_thresholds(panel, panel["season"].isin(train_map[s])) for s in seasons}

    # training base rates for each stat/k/side (strictly earlier seasons)
    base_lookup = {}
    for s in seasons:
        tr = panel[panel["season"].isin(train_map[s])]
        for stat, col in STAT_COL.items():
            for k in TEST_THRESH[stat]:
                y = tr[col].to_numpy()
                base_lookup[(s, stat, k, "yes")] = float(np.mean(y >= k)) if len(y) else np.nan
                base_lookup[(s, stat, k, "no")] = float(np.mean(y < k)) if len(y) else np.nan

    # ---------- 1) Base alt thresholds, season by season ----------
    base_rows = []
    for s in seasons:
        d = panel[panel["season"] == s]
        b = sb[s]
        for stat, col in STAT_COL.items():
            y = d[col].to_numpy()
            for k in TEST_THRESH[stat]:
                for side in ["yes", "no"]:
                    hit = (y >= k).astype(float) if side == "yes" else (y < k).astype(float)
                    base = base_lookup[(s, stat, k, side)]
                    h = b.mean_ci(hit)
                    edge = hit - base
                    e = b.mean_ci(edge)
                    base_rows.append({
                        "season": s, "stat": stat, "k": int(k), "side": side,
                        "n": int(len(hit)), "games": int(d["gid"].nunique()),
                        "hit_rate": h["est"], "hit_ci": [h["lo"], h["hi"]],
                        "train_base": base, "edge_pp": e["est"] * 100.0,
                        "edge_ci": [e["lo"] * 100.0, e["hi"] * 100.0],
                        "p_edge_le0": e["p_le0"],
                    })
    bq = bh_q([r["p_edge_le0"] for r in base_rows])
    for r, q in zip(base_rows, bq):
        r["q_edge"] = float(q)

    # ---------- 2) Book contract lines: all cells by season/market/line/side ----------
    cdf = contracts.merge(
        panel[["gid", "pid", "season", "team", "opp", "home", "date_et",
               "toi_prior", "pp_share_prior", "pp_unit_share_prior", "shifts_prior",
               "g_workload", "travel_km", "opp_team_ga10", "opp_team_sog_a10",
               "bottom_share", "pos_D", "b2b", "rest", "three_in_four",
               "backup", "goalie_b2b"]],
        on=["gid", "pid"], how="left", suffixes=("", "_panel"),
    )
    # if season column duplicated use contracts season
    if "season_panel" in cdf.columns:
        cdf = cdf.drop(columns=["season_panel"])
    cdf["k"] = np.floor(pd.to_numeric(cdf["line"], errors="coerce")).astype(int) + 1
    cdf["stat"] = cdf["market"].map(MARKET_STAT)
    cdf["_boot_season"] = cdf["season"]
    # primary real-vig consensus requires >=2 books
    cdf_all = cdf.copy()
    cdf = cdf[pd.to_numeric(cdf["books"], errors="coerce") >= 2].copy()
    # season bootstrap for contract rows (gid clusters)
    sb_c = {s: SeasonBoot(cdf.loc[cdf["season"] == s, "gid"].values, seed=SEED + 1000 + int(s[:4])) for s in seasons}

    book_rows = []
    that = {}
    for s in seasons:
        ds = cdf[cdf["season"] == s]
        if len(ds) == 0:
            continue
        for (market, line), g in ds.groupby(["market", "line"]):
            for side in ["yes", "no"]:
                hit = g["y_over"].to_numpy() if side == "yes" else g["y_no"].to_numpy()
                price = g["fair_yes"].to_numpy() if side == "yes" else g["fair_no"].to_numpy()
                ask = g["ask_yes"].to_numpy() if side == "yes" else g["ask_no"].to_numpy()
                mask = np.ones(len(g), dtype=bool)
                sh = SeasonBoot(g["gid"].values, seed=SEED + 2000 + len(book_rows))
                fair_res = eval_hit_edge_roi(hit, price, mask, sh)
                ask_res = eval_hit_edge_roi(hit, ask, mask, sh)
                if fair_res.get("n", 0) < 1:
                    continue
                book_rows.append({
                    "season": s, "market": market, "stat": MARKET_STAT[market],
                    "line": float(line), "k": int(g["k"].iloc[0]), "side": side,
                    "n": int(len(g)), "games": int(g["gid"].nunique()),
                    "hit_rate": fair_res["hit_rate"], "hit_ci": fair_res["hit_ci"],
                    "fair_mean": fair_res["mean_price"], "ask_mean": ask_res.get("mean_price"),
                    "edge_fair_pp": fair_res["edge_pp"], "edge_fair_ci": fair_res["edge_ci"],
                    "p_edge_fair_le0": fair_res["p_edge_le0"],
                    "edge_ask_pp": ask_res.get("edge_pp"), "edge_ask_ci": ask_res.get("edge_ci"),
                    "roi_pct": ask_res.get("roi_pct"), "roi_ci": ask_res.get("roi_ci"),
                    "p_roi_le0": ask_res.get("p_roi_le0"),
                })
    bq2 = bh_q([r["p_edge_fair_le0"] for r in book_rows])
    bq3 = bh_q([r["p_roi_le0"] if r["p_roi_le0"] is not None else np.nan for r in book_rows])
    for r, q1, q2 in zip(book_rows, bq2, bq3):
        r["q_edge_fair"] = float(q1)
        r["q_roi"] = float(q2)

    # ---------- 3) Filter tests on panel (hit rate vs training base), all stats ----------
    filt_rows = []
    for s in seasons:
        d = panel[panel["season"] == s].copy()
        th = thresholds[s]
        fm = filter_masks(d, th)
        for stat, col in STAT_COL.items():
            y = d[col].to_numpy()
            for k in FILTER_MODEL_THRESH[stat]:
                for side in ["yes", "no"]:
                    hit = (y >= k).astype(float) if side == "yes" else (y < k).astype(float)
                    base = base_lookup[(s, stat, k, side)]
                    edge = hit - base
                    for fname in FILTERS:
                        mask = fm[fname].to_numpy()
                        if mask.sum() < MIN_N:
                            continue
                        e = sb[s].mean_ci(edge, mask)
                        h = sb[s].mean_ci(hit, mask)
                        if e is None:
                            continue
                        filt_rows.append({
                            "season": s, "stat": stat, "k": int(k), "side": side,
                            "filter": fname, "n": e["n"],
                            "hit_rate": h["est"], "hit_ci": [h["lo"], h["hi"]],
                            "train_base": base, "edge_pp": e["est"] * 100.0,
                            "edge_ci": [e["lo"] * 100.0, e["hi"] * 100.0],
                            "p_le0": e["p_le0"],
                        })
    fq = bh_q([r["p_le0"] for r in filt_rows])
    for r, q in zip(filt_rows, fq):
        r["q_edge"] = float(q)

    # ---------- 4) Filter tests on book-priced lines (edge vs fair, ROI at ask) ----------
    book_filt = []
    for s in seasons:
        ds = cdf[cdf["season"] == s].copy()
        if len(ds) == 0:
            continue
        th = thresholds[s]
        fm = filter_masks(ds, th)
        for (market, line), g in ds.groupby(["market", "line"]):
            idx = g.index
            for side in ["yes", "no"]:
                sh = SeasonBoot(g["gid"].values, seed=SEED + 3000 + len(book_filt) + len(idx))
                hit = (g["y_over"].to_numpy() if side == "yes" else g["y_no"].to_numpy())
                fair = (g["fair_yes"].to_numpy() if side == "yes" else g["fair_no"].to_numpy())
                ask = (g["ask_yes"].to_numpy() if side == "yes" else g["ask_no"].to_numpy())
                for fname in FILTERS:
                    mask = fm[fname].reindex(idx).fillna(False).to_numpy()
                    if mask.sum() < MIN_N:
                        continue
                    fr = eval_hit_edge_roi(hit, fair, mask, sh)
                    ar = eval_hit_edge_roi(hit, ask, mask, sh)
                    if fr.get("n", 0) < MIN_N:
                        continue
                    book_filt.append({
                        "season": s, "market": market, "line": float(line), "side": side,
                        "filter": fname, "n": fr["n"],
                        "hit_rate": fr["hit_rate"], "hit_ci": fr["hit_ci"],
                        "fair_mean": fr["mean_price"], "ask_mean": ar.get("mean_price"),
                        "edge_fair_pp": fr["edge_pp"], "edge_fair_ci": fr["edge_ci"],
                        "p_edge_le0": fr["p_edge_le0"],
                        "roi_pct": ar.get("roi_pct"), "roi_ci": ar.get("roi_ci"),
                        "p_roi_le0": ar.get("p_roi_le0"),
                    })
    bfq = bh_q([r["p_edge_le0"] for r in book_filt])
    bfrq = bh_q([r["p_roi_le0"] if r["p_roi_le0"] is not None else np.nan for r in book_filt])
    for r, q1, q2 in zip(book_filt, bfq, bfrq):
        r["q_edge_fair"] = float(q1)
        r["q_roi"] = float(q2)

    # ---------- 5) Forward F3 KXNHLPTS ----------
    f3 = f3.copy()
    f3["gid"] = f3["gid"].fillna(f3["ticker"]).astype(str)
    f3["slate_date_et"] = f3["slate_date_et"].astype(str)
    f3["hit"] = f3["hit"].astype(float)
    f3["ask"] = pd.to_numeric(f3["ask"], errors="coerce")
    f3["mid_p"] = pd.to_numeric(f3["mid_p"], errors="coerce")
    f3["line"] = pd.to_numeric(f3["line"], errors="coerce")
    f3["side"] = f3["side"].astype(str).str.lower()
    # all valid-result nodes
    f3_overall = []
    for (line, side), g in f3.groupby(["line", "side"]):
        sh_f3 = SeasonBoot(g["gid"].astype(str).values, seed=SEED + 5000 + len(f3_overall))
        hit = g["hit"].to_numpy(); ask = g["ask"].to_numpy()
        res = eval_hit_edge_roi(hit, ask, np.ones(len(g), dtype=bool), sh_f3)
        # mid edge (mid_p is YES-oriented in F3; convert for NO side)
        mid = g["mid_p"].to_numpy()
        if side == "no":
            mid = 1.0 - mid
        res_mid = eval_hit_edge_roi(hit, mid, np.ones(len(g), dtype=bool), sh_f3)
        res.update({
            "line": float(line), "side": side, "games": int(g["gid"].nunique()),
            "dates": int(g["slate_date_et"].nunique()),
            "mid_mean": res_mid.get("mean_price"), "edge_mid_pp": res_mid.get("edge_pp"),
            "edge_mid_ci": res_mid.get("edge_ci"),
        })
        f3_overall.append(res)
    # pooled all no and all yes
    f3_pooled = []
    for side in ["yes", "no"]:
        g = f3[f3["side"] == side]
        sh_p = SeasonBoot(g["gid"].astype(str).values, seed=SEED + 5050 + (0 if side == "yes" else 1))
        sh_f3 = sh_p
        res = eval_hit_edge_roi(g["hit"].to_numpy(), g["ask"].to_numpy(), np.ones(len(g), dtype=bool), sh_p)
        mid_pool = g["mid_p"].to_numpy()
        if side == "no":
            mid_pool = 1.0 - mid_pool
        res.update({"side": side, "games": int(g["gid"].nunique()), "dates": int(g["slate_date_et"].nunique()),
                    "edge_mid_pp": eval_hit_edge_roi(g["hit"].to_numpy(), mid_pool, np.ones(len(g), dtype=bool), sh_f3).get("edge_pp")})
        f3_pooled.append(res)
    q_f3 = bh_q([r["p_edge_le0"] for r in f3_overall])
    q_f3_roi = bh_q([r["p_roi_le0"] for r in f3_overall])
    for r, q1, q2 in zip(f3_overall, q_f3, q_f3_roi):
        r["q_edge"] = float(q1); r["q_roi"] = float(q2)

    # F3 filters using panel features (matched rows)
    f3f = []
    f3m = f3[f3["panel_matched"] == True].copy()
    if len(f3m):
        th26 = thresholds["2026-27"]
        fm = filter_masks(f3m, th26)
        for (line, side), g in f3m.groupby(["line", "side"]):
            idx = g.index
            sh_f3m = SeasonBoot(g["gid"].astype(str).values, seed=SEED + 5100 + len(f3f))
            hit = g["hit"].to_numpy(); ask = g["ask"].to_numpy(); mid = g["mid_p"].to_numpy()
            if side == "no":
                mid = 1.0 - mid
            for fname in FILTERS:
                mask = fm[fname].reindex(idx).fillna(False).to_numpy()
                if mask.sum() < MIN_N:
                    continue
                res = eval_hit_edge_roi(hit, ask, mask, sh_f3m)
                resm = eval_hit_edge_roi(hit, mid, mask, sh_f3m)
                if res.get("n", 0) < MIN_N:
                    continue
                res.update({
                    "line": float(line), "side": side, "filter": fname,
                    "games": int(g.loc[mask, "gid"].nunique()),
                    "dates": int(g.loc[mask, "slate_date_et"].nunique()),
                    "mid_mean": resm.get("mean_price"), "edge_mid_pp": resm.get("edge_pp"),
                    "edge_mid_ci": resm.get("edge_ci"),
                })
                f3f.append(res)
    qf3f = bh_q([r["p_edge_le0"] for r in f3f])
    qf3fr = bh_q([r["p_roi_le0"] for r in f3f])
    for r, q1, q2 in zip(f3f, qf3f, qf3fr):
        r["q_edge"] = float(q1); r["q_roi"] = float(q2)

    # forward sidecar
    sc_out = {}
    if sidecar is not None and len(sidecar):
        sd = sidecar.copy()
        sd["side"] = sd["side"].astype(str).str.lower()
        sd["line"] = pd.to_numeric(sd["line"], errors="coerce")
        sd["ask"] = pd.to_numeric(sd["ask"], errors="coerce")
        sd["hit"] = pd.to_numeric(sd["hit"], errors="coerce")
        sd["model_p"] = pd.to_numeric(sd["model_p"], errors="coerce")
        sd["cal_p"] = pd.to_numeric(sd["cal_p"], errors="coerce")
        sd["gid"] = sd.get("gid", pd.Series(index=sd.index, dtype=object)).fillna(sd["ticker"]).astype(str)
        sc_rows = []
        for (side, line), g in sd.groupby(["side", "line"]):
            if len(g) < 5:
                continue
            ssc = SeasonBoot(g["gid"].values, seed=SEED + 5200 + len(sc_rows))
            res = eval_hit_edge_roi(g["hit"].to_numpy(), g["ask"].to_numpy(), np.ones(len(g), dtype=bool), ssc)
            res.update({"side": side, "line": float(line), "games": int(g["gid"].nunique()),
                        "model_p_mean": float(g["model_p"].mean()), "cal_p_mean": float(g["cal_p"].mean()),
                        "brier_model_p": float(np.mean((g["model_p"] - g["hit"]) ** 2)),
                        "brier_cal_p": float(np.mean((g["cal_p"] - g["hit"]) ** 2)),
                        "brier_ask": float(np.mean((g["ask"] - g["hit"]) ** 2))})
            sc_rows.append(res)
        # all side summary
        all_sc = []
        for side, g in sd.groupby("side"):
            ssc2 = SeasonBoot(g["gid"].values, seed=SEED + 5250 + (0 if side == "yes" else 1))
            res = eval_hit_edge_roi(g["hit"].to_numpy(), g["ask"].to_numpy(), np.ones(len(g), dtype=bool), ssc2)
            res.update({"side": side, "games": int(g["gid"].nunique()),
                        "brier_model_p": float(np.mean((g["model_p"] - g["hit"]) ** 2)),
                        "brier_cal_p": float(np.mean((g["cal_p"] - g["hit"]) ** 2)),
                        "brier_ask": float(np.mean((g["ask"] - g["hit"]) ** 2))})
            all_sc.append(res)
        sc_out = {"nodes": int(len(sd)), "dates": int(sd["tip_et"].nunique()), "by_side_line": sc_rows, "by_side": all_sc}

    # forward real ticket legs
    rb_out = {}
    if rb is not None and len(rb):
        rbd = rb.copy()
        rbd["hit"] = pd.to_numeric(rbd["hit"], errors="coerce")
        rbd["ask"] = pd.to_numeric(rbd["ask"], errors="coerce")
        rbd["model_p_side"] = pd.to_numeric(rbd["model_p_side"], errors="coerce")
        rbd["gid"] = rbd["gid"].fillna(rbd["ticker"]).astype(str)
        rbd["date_et"] = rbd["date_et"].astype(str)
        rb_rows = []
        for (market, side, date_et), g in rbd.groupby(["market", "side", "date_et"]):
            hit = g["hit"].to_numpy()
            mask = np.isfinite(hit)
            if mask.sum() < 1:
                continue
            srb = SeasonBoot(g["gid"].values, seed=SEED + 5300 + len(rb_rows))
            row = {"market": market, "side": side, "date_et": date_et,
                   "n": int(mask.sum()), "hit_rate": float(np.nanmean(hit[mask])),
                   "games": int(g.loc[mask, "gid"].nunique())}
            if g["ask"].notna().sum() >= 1:
                res = eval_hit_edge_roi(hit, g["ask"].to_numpy(), mask & g["ask"].notna().to_numpy(), srb)
                row.update({k: res.get(k) for k in ["n", "mean_price", "edge_pp", "edge_ci", "p_edge_le0", "roi_pct", "roi_ci", "p_roi_le0"]})
            if g["model_p_side"].notna().sum() >= 1:
                mm = mask & g["model_p_side"].notna().to_numpy()
                row["brier_model"] = float(np.mean((g["model_p_side"].to_numpy()[mm] - hit[mm]) ** 2))
                if g["ask"].notna().sum() >= 1:
                    aa = mm & g["ask"].notna().to_numpy()
                    if aa.sum():
                        row["brier_ask"] = float(np.mean((g["ask"].to_numpy()[aa] - hit[aa]) ** 2))
            rb_rows.append(row)
        # pooled all with ask
        srb_all = SeasonBoot(rbd["gid"].values, seed=SEED + 5350)
        res_all = eval_hit_edge_roi(rbd["hit"].to_numpy(), rbd["ask"].to_numpy(),
                                    rbd["hit"].notna().to_numpy() & rbd["ask"].notna().to_numpy(), srb_all)
        rb_out = {"rows_box_matched": int(rbd["hit"].notna().sum()), "with_ask": int(rbd["ask"].notna().sum()),
                  "by_market_side_date": rb_rows, "pooled_with_ask": res_all}

    out = {
        "meta": {
            "study": "full_season_nhl_edge", "B": B, "seed": SEED,
            "min_n": MIN_N, "fee_rate": FEE_TAKER,
            "seasons": seasons, "train_map": train_map,
            "filters": FILTERS,
            "test_thresh": TEST_THRESH,
        },
        "base_alt": base_rows,
        "book_overall": book_rows,
        "panel_filters": filt_rows,
        "book_filters": book_filt,
        "f3_overall": f3_overall,
        "f3_pooled": f3_pooled,
        "f3_filters": f3f,
        "sidecar": sc_out,
        "real_bets": rb_out,
        "family_sizes": {
            "base_alt": len(base_rows),
            "book_overall": len(book_rows),
            "panel_filters": len(filt_rows),
            "book_filters": len(book_filt),
            "f3_overall": len(f3_overall),
            "f3_filters": len(f3f),
        },
    }
    with open(OUT / "alt_eval.json", "w") as fh:
        json.dump(safe(out), fh, indent=2)
    # compact CSVs for report inspection
    pd.DataFrame(base_rows).to_csv(OUT / "base_alt.csv", index=False)
    pd.DataFrame(book_rows).to_csv(OUT / "book_overall.csv", index=False)
    pd.DataFrame(filt_rows).to_csv(OUT / "panel_filters.csv", index=False)
    pd.DataFrame(book_filt).to_csv(OUT / "book_filters.csv", index=False)
    print(json.dumps(safe(out["family_sizes"]), indent=2))
    print("done alt_eval")


if __name__ == "__main__":
    main()
