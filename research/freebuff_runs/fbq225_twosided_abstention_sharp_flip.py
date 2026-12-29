#!/usr/bin/env python3
"""FBQ-225: Two-sided abstention & sharp-outlier flip gate in extreme cross-book
dispersion regimes.

Research only. Read-only inputs (URI mode=ro for SQLite):
  * sharp_legs.parquet (NBA sharp/retail no-vig pool features)
  * fs_nba_base.parquet (NBA alt-rung panel)
  * fs_nhl_dataset.parquet / fs_nfl_dataset.parquet (listed sources; the
    derived parlay scored/contracts panels in the same folder supply the
    alt-line prices and outcomes as in the parent FBQ-197 study)
  * data/odds_hist.db opened ONLY via URI 'file:...?mode=ro' (prop_lines).

All outputs are written only inside research/freebuff_runs/.
No raw prediction dumps are retained after evaluation.

Plan
1. Rebuild the FBQ-197 panel and Venn-Abers (IVAP) gate strictly out-of-sample.
2. Isolate the dropped high-dispersion 20% (std_p > train q80) and 40%
   (std_p > train q60) tails in test folds F1/F2.
3. Within each tail compare four actions: abstain (0), buy YES contract at the
   same line, flip to NO contract at the same line, and follow the sharp-book
   direction only when |p_sharp - p_retail| >= delta (train q75 of |sr|).
4. Date- and game-clustered bootstrap CIs (B=1000), BH and Holm q-values, exact
   Kalshi taker/maker fees, and an optional frozen-evaluator / blind-recompute
   check on the headline NO-flip cell.
"""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

T0 = time.time()
HERE = Path("/workspace/master-betting/research/freebuff_runs")
DB = "/workspace/master-betting/data/odds_hist.db"
OUT_JSON = HERE / "fbq225_twosided_abstention_sharp_flip.json"
OUT_MD = HERE / "fbq225_twosided_abstention_sharp_flip.md"
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq225_work"
WORK.mkdir(exist_ok=True)

SEED = 20261222
B = 1000
BAD_MD = {"11-28", "11-29"}
SPORTS = ["NBA", "NHL", "NFL"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
POOLS = [0.80, 0.90]
TAILS = [("DISP20", 0.80), ("DISP40", 0.60)]
ACTIONS = ["ORIG", "FLIP", "SHARP"]
SMAP = {"basketball_nba": "NBA", "icehockey_nhl": "NHL", "americanfootball_nfl": "NFL"}
SHARP_BOOKS = {"betonlineag", "bovada"}
RETAIL_BOOKS = {"draftkings", "fanduel", "betmgm"}


def log(msg):
    print(f"[{time.time() - T0:7.1f}s] {msg}", flush=True)


def fee_taker(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0) / 100.0


def fee_maker(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0) / 100.0


def bh_q(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty(n)
    q[order] = np.clip(ranked, 0.0, 1.0)
    return q


def holm_q(p):
    p = np.asarray(p, float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    adj = np.maximum.accumulate((n - np.arange(n)) * p[order])
    q = np.empty(n)
    q[order] = np.clip(adj, 0.0, 1.0)
    return q


def one_sided_p(draws, direction="gt"):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    if direction == "gt":
        return float((np.sum(d <= 0.0) + 1) / (len(d) + 1))
    return float((np.sum(d >= 0.0) + 1) / (len(d) + 1))


def ci(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return [None, None]
    lo, hi = np.percentile(d, [2.5, 97.5])
    return [float(lo), float(hi)]


class ClusterBoot:
    def __init__(self, keys, B=B, seed=SEED):
        keys = np.asarray([str(k) for k in keys])
        self.uniq, self.inv = np.unique(keys, return_inverse=True)
        self.nc = len(self.uniq)
        rng = np.random.default_rng(seed)
        self.draws = rng.integers(0, self.nc, size=(B, self.nc), dtype=np.int32)

    def _agg(self, values):
        return np.bincount(self.inv, weights=np.asarray(values, float), minlength=self.nc)

    def sums(self, values):
        return self.draws @ self._agg(values)

    def counts(self, mask):
        return self.draws @ self._agg(np.asarray(mask, float))


def pava_blocks(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    order = np.argsort(p, kind="mergesort")
    p, y = p[order], y[order]
    ux, inv = np.unique(p, return_inverse=True)
    cnt = np.bincount(inv, minlength=len(ux)).astype(float)
    sm = np.bincount(inv, weights=y, minlength=len(ux))
    lo, hi, csum, ccnt = [], [], [], []
    for i in range(len(ux)):
        sy, ct = sm[i], cnt[i]
        while csum and csum[-1] / ccnt[-1] > sy / ct + 1e-15:
            lo.pop(); hi.pop()
            sy += csum.pop(); ct += ccnt.pop()
        lo.append(i); hi.append(i); csum.append(sy); ccnt.append(ct)
    lo = np.asarray(lo, int); hi = np.asarray(hi, int)
    csum = np.asarray(csum, float); ccnt = np.asarray(ccnt, float)
    return {"ux": ux, "lo": lo, "hi": hi, "csum": csum, "ccnt": ccnt,
            "mins": ux[lo], "maxs": ux[hi], "means": csum / ccnt}


def venn_predict_one(blocks, xv, y_new):
    mins, maxs = blocks["mins"], blocks["maxs"]
    csum, ccnt, means = blocks["csum"], blocks["ccnt"], blocks["means"]
    nb = len(means)
    b = int(np.searchsorted(maxs, xv, side="left"))
    if b < nb and xv >= mins[b]:
        sy = csum[b] + y_new
        ct = ccnt[b] + 1.0
        left, right = b - 1, b + 1
    else:
        sy = float(y_new)
        ct = 1.0
        left, right = b - 1, b
    while True:
        m = sy / ct
        if left >= 0 and means[left] > m + 1e-14:
            sy += csum[left]; ct += ccnt[left]; left -= 1
            continue
        if right < nb and m > means[right] - 1e-14:
            sy += csum[right]; ct += ccnt[right]; right += 1
            continue
        break
    return sy / ct


def venn_width(blocks, x):
    xr = np.round(np.asarray(x, float), 4)
    ux = np.unique(xr)
    p0u = np.array([venn_predict_one(blocks, v, 0.0) for v in ux])
    p1u = np.array([venn_predict_one(blocks, v, 1.0) for v in ux])
    idx = np.searchsorted(ux, xr)
    p0 = p0u[idx]
    p1 = p1u[idx]
    lo = np.minimum(p0, p1)
    hi = np.maximum(p0, p1)
    return lo, hi, hi - lo, 0.5 * (lo + hi)


# ---------------------------------------------------------------------------
# odds_hist dispersion + sharp/retail pools (read-only URI)
# ---------------------------------------------------------------------------
def load_dispersion():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    q = """select sport, event_id, book, market, player, line, over_price, under_price,
                  snapshot_ts from prop_lines
           where sport in ('basketball_nba','icehockey_nhl','americanfootball_nfl')"""
    raw = pd.read_sql(q, con)
    con.close()
    a = np.asarray(raw["over_price"], float)
    b = np.asarray(raw["under_price"], float)
    po = np.where(a > 0, 100.0 / (a + 100.0), (-a) / ((-a) + 100.0))
    pu = np.where(b > 0, 100.0 / (b + 100.0), (-b) / ((-b) + 100.0))
    raw["po"] = po
    raw["pu"] = pu
    raw["or"] = po + pu - 1.0
    raw = raw[(raw["or"] > -0.05) & (raw["or"] < 0.5)].copy()
    raw["pnv"] = raw["po"] / np.maximum(raw["po"] + raw["pu"], 1e-9)
    raw = raw.sort_values("snapshot_ts").drop_duplicates(
        ["sport", "event_id", "book", "market", "player", "line"], keep="last")

    def pool_mean(books, name):
        sub = raw[raw["book"].isin(books)]
        z = sub.groupby(["sport", "event_id", "market", "player"], sort=False).agg(
            **{name: ("pnv", "mean"), f"{name}_n": ("book", "nunique")}).reset_index()
        return z

    g = raw.groupby(["sport", "event_id", "market", "player"], sort=False).agg(
        std_p=("pnv", lambda s: s.std(ddof=1) if len(s) > 1 else np.nan),
        min_p=("pnv", "min"), max_p=("pnv", "max"),
        n_books=("book", "nunique"), p_cons=("pnv", "mean"),
    ).reset_index()
    g["range_p"] = g["max_p"] - g["min_p"]
    g = g.merge(pool_mean(SHARP_BOOKS, "sharp_p"), on=["sport", "event_id", "market", "player"], how="left")
    g = g.merge(pool_mean(RETAIL_BOOKS, "retail_p"), on=["sport", "event_id", "market", "player"], how="left")
    g["sr_nv_oh"] = g["sharp_p"] - g["retail_p"]
    g["sport"] = g["sport"].map(SMAP)
    return g


# ---------------------------------------------------------------------------
# panels (same construction as FBQ-197)
# ---------------------------------------------------------------------------
def load_nba_panel():
    b = pd.read_parquet(HERE / "fs_nba_base.parquet")
    parts = []
    for side, kmax in [("yes", 6), ("no", 8)]:
        for k in range(1, kmax + 1):
            pc = f"p_implied_{side}_{k}"
            if pc not in b.columns:
                continue
            t = b[["event_id", "gid", "player", "market", "season", "date_et",
                   f"alt_line_{side}_{k}", f"prior_hit_{side}_{k}", pc,
                   f"hit_{side}_{k}"]].copy()
            t.columns = ["event_id", "gid", "player", "market", "season", "date",
                         "line", "p", "ask", "hit"]
            t["side"] = side.upper()
            t["k"] = k
            t = t[t["p"].notna() & t["ask"].notna() & t["hit"].notna()]
            parts.append(t)
    d = pd.concat(parts, ignore_index=True)
    d["sport"] = "NBA"
    d["source"] = "fs_nba_base_alt_rungs"
    return d


def load_parlay_panel(sport, scored_file, contracts_file):
    leg = pd.read_parquet(HERE / "fs_parlay_legs.parquet")
    leg = leg[leg["sport"] == sport].copy()
    sc = pd.read_parquet(HERE / scored_file, columns=["leg_id", "p_prior"])
    d = leg.merge(sc, on="leg_id", how="left")
    d = d[d["p_prior"].notna() & d["ask"].notna() & d["hit"].notna()].copy()
    d = d.rename(columns={"p_prior": "p"})
    d["player"] = d["player_key"].astype(str).str.lower().str.strip()
    c = pd.read_parquet(HERE / contracts_file, columns=["gid", "event_id", "market", "player"])
    c["player"] = c["player"].astype(str).str.lower().str.strip()
    cm = c.groupby(["gid", "market", "player"], as_index=False)["event_id"].first()
    d = d.merge(cm, on=["gid", "market", "player"], how="left")
    d["source"] = "fs_parlay_scored"
    return d


def finish_panel(d, disp, sharp_nba):
    d = d.copy()
    d["date"] = d["date"].astype(str).str[:10]
    d = d[~d["date"].str[5:10].isin(BAD_MD)].copy()
    d = d.sort_values("p", ascending=False).drop_duplicates(
        ["sport", "gid", "player", "market", "line"], keep="first")
    dp = disp.copy()
    dp["player_l"] = dp["player"].astype(str).str.lower().str.strip()
    d["player_l"] = d["player"].astype(str).str.lower().str.strip()
    d = d.merge(
        dp[["sport", "event_id", "market", "player_l", "std_p", "range_p",
            "n_books", "p_cons", "sharp_p", "retail_p", "sr_nv_oh"]],
        on=["sport", "event_id", "market", "player_l"], how="left")
    # NBA: attach sharp_legs primary sharp/retail pool features
    sn = sharp_nba.copy()
    sn["player_l"] = sn["player"].astype(str).str.lower().str.strip()
    sn = sn.drop_duplicates(["event_id", "market", "player_l"])
    sn = sn[["event_id", "market", "player_l", "sharp_nv", "retail_nv", "sr_nv"]]
    sn = sn.rename(columns={"sharp_nv": "sharp_nv_sl", "retail_nv": "retail_nv_sl",
                             "sr_nv": "sr_nv_sl"})
    d = d.merge(sn, on=["event_id", "market", "player_l"], how="left")
    # Primary p_sharp / p_retail: NBA sharp_legs, fallback odds_hist; other sports odds_hist
    is_nba = d["sport"] == "NBA"
    d["p_sharp"] = np.where(is_nba & d["sharp_nv_sl"].notna(), d["sharp_nv_sl"], d["sharp_p"])
    d["p_retail"] = np.where(is_nba & d["retail_nv_sl"].notna(), d["retail_nv_sl"], d["retail_p"])
    d["sr"] = d["p_sharp"] - d["p_retail"]

    d["ask"] = np.clip(pd.to_numeric(d["ask"], errors="coerce"), 1e-6, 1 - 1e-6)
    d["p"] = np.clip(pd.to_numeric(d["p"], errors="coerce"), 1e-6, 1 - 1e-6)
    d["hit"] = pd.to_numeric(d["hit"], errors="coerce").astype(float)
    # original-side contract economics
    d["fee_t_orig"] = fee_taker(d["ask"])
    d["cost_t_orig"] = d["ask"] + d["fee_t_orig"]
    d["net_t_orig"] = d["hit"] - d["ask"] - d["fee_t_orig"]
    d["fee_m_orig"] = fee_maker(d["ask"])
    d["cost_m_orig"] = d["ask"] + d["fee_m_orig"]
    d["net_m_orig"] = d["hit"] - d["ask"] - d["fee_m_orig"]
    # standardize to YES orientation at the same line
    is_no = d["side"].astype(str).str.upper() == "NO"
    d["ask_yes"] = np.where(is_no, 1.0 - d["ask"], d["ask"])
    d["hit_yes"] = np.where(is_no, 1.0 - d["hit"], d["hit"])
    d["p_yes"] = np.where(is_no, 1.0 - d["p"], d["p"])
    d["ask_no"] = 1.0 - d["ask_yes"]
    d["hit_no"] = 1.0 - d["hit_yes"]
    d["p_no"] = 1.0 - d["p_yes"]
    d["gid_s"] = d["sport"].astype(str) + ":" + d["gid"].astype(str)
    return d


# ---------------------------------------------------------------------------
# Venn-Abers gates + tail flags
# ---------------------------------------------------------------------------
def add_va_and_tails(panel, pool):
    out = []
    meta = []
    for sp in SPORTS:
        sp_rows = panel[(panel["sport"] == sp) & (panel["p"] >= pool)].copy()
        for fold in FOLDS:
            tr = sp_rows[sp_rows["season"].isin(fold["train"])]
            te = sp_rows[sp_rows["season"] == fold["test"]].copy()
            if len(tr) < 50 or len(te) == 0:
                meta.append({"sport": sp, "pool": pool, "fold": fold["name"],
                             "n_train": int(len(tr)), "n_test": int(len(te)), "fit": False})
                continue
            blocks = pava_blocks(tr["p"].to_numpy(float), tr["hit"].to_numpy(float))
            lo, hi, w, mid = venn_width(blocks, te["p"].to_numpy(float))
            te["va_width"] = w
            tr_lo, tr_hi, tr_w, tr_mid = venn_width(blocks, tr["p"].to_numpy(float))
            std_tr = tr["std_p"].to_numpy(float)
            std_tr = std_tr[np.isfinite(std_tr)]
            w_tr = tr_w[np.isfinite(tr_w)]
            thresholds = {}
            for tname, q in TAILS:
                qstd = float(np.quantile(std_tr, q)) if len(std_tr) else np.nan
                qw = float(np.quantile(w_tr, q)) if len(w_tr) else np.nan
                thresholds[tname] = {"q": q, "q_std": qstd, "q_width": qw}
                te[f"tail_{tname}"] = (
                    np.isfinite(te["std_p"].to_numpy(float)) &
                    (te["std_p"].to_numpy(float) > qstd))
            sr_tr = tr["sr"].to_numpy(float)
            sr_tr = sr_tr[np.isfinite(sr_tr)]
            delta = float(np.quantile(np.abs(sr_tr), 0.75)) if len(sr_tr) else np.nan
            te["delta"] = delta
            te["pool"] = pool
            te["fold"] = fold["name"]
            meta.append({
                "sport": sp, "pool": pool, "fold": fold["name"],
                "n_train": int(len(tr)), "n_test": int(len(te)), "fit": True,
                "test_std_p_mean": float(np.nanmean(te["std_p"])),
                "test_va_width_mean": float(np.nanmean(te["va_width"])),
                "thresholds": thresholds,
                "delta_abs_sr_q75": delta,
                "tail_counts": {t: int(te[f"tail_{t}"].sum()) for t, _ in TAILS},
            })
            out.append(te)
    return (pd.concat(out, ignore_index=True) if out else pd.DataFrame()), meta


# ---------------------------------------------------------------------------
# evaluation helpers
# ---------------------------------------------------------------------------
def cluster_roi_boot(boot, net, cost, hit):
    sn = boot.sums(net)
    sd = boot.sums(cost)
    r = sn / np.maximum(sd, 1e-12)
    sh = boot.sums(hit)
    nh = boot.counts(np.ones(len(hit), bool))
    hr = sh / np.maximum(nh, 1.0)
    return r, hr, sn, sd, sh, nh


def action_arrays(t, action, delta):
    if action == "ORIG":
        sub = t
        hit = sub["hit"].to_numpy(float)
        ask = sub["ask"].to_numpy(float)
        pm = sub["p"].to_numpy(float)
    elif action == "FLIP":
        sub = t
        hit = 1.0 - sub["hit"].to_numpy(float)
        ask = 1.0 - sub["ask"].to_numpy(float)
        pm = 1.0 - sub["p"].to_numpy(float)
    elif action == "SHARP":
        sr = t["sr"].to_numpy(float)
        ok = np.isfinite(sr) & (np.abs(sr) >= delta)
        sub = t[ok]
        s = sr[ok]
        hit_y = sub["hit_yes"].to_numpy(float)
        ask_y = sub["ask_yes"].to_numpy(float)
        hit_n = sub["hit_no"].to_numpy(float)
        ask_n = sub["ask_no"].to_numpy(float)
        pos = s > 0
        hit = np.where(pos, hit_y, hit_n)
        ask = np.where(pos, ask_y, ask_n)
        pm = np.where(pos, sub["p_yes"].to_numpy(float), sub["p_no"].to_numpy(float))
    else:
        raise ValueError(action)
    hit = np.asarray(hit, float)
    ask = np.clip(np.asarray(ask, float), 1e-6, 1 - 1e-6)
    fee_t = fee_taker(ask)
    net_t = hit - ask - fee_t
    cost_t = ask + fee_t
    fee_m = fee_maker(ask)
    net_m = hit - ask - fee_m
    cost_m = ask + fee_m
    return sub, hit, ask, np.asarray(pm, float), net_t, cost_t, net_m, cost_m


def eval_action(t, action, delta, tag, pool, fold, tail):
    sub, hit, ask, pm, net_t, cost_t, net_m, cost_m = action_arrays(t, action, delta)
    n = int(len(sub))
    if n == 0:
        return None
    rec = {
        "tag": tag, "sport": tag, "pool": pool, "fold": fold, "tail": tail,
        "action": action, "n_tail": int(len(t)), "n": n,
        "hit": float(hit.mean()), "ask_mean": float(ask.mean()),
        "brier_model": float(np.mean((pm - hit) ** 2)),
    }
    for bname, key in (("date", "date"), ("gid", "gid_s")):
        boot = ClusterBoot(sub[key].values)
        r_t, hr, _, _, _, _ = cluster_roi_boot(boot, net_t, cost_t, hit)
        r_m, _, _, _, _, _ = cluster_roi_boot(boot, net_m, cost_m, hit)
        rec[f"roi_taker_{bname}"] = float(net_t.sum() / max(cost_t.sum(), 1e-12))
        rec[f"roi_taker_{bname}_ci95"] = ci(r_t)
        rec[f"roi_taker_{bname}_p_gt0"] = one_sided_p(r_t, "gt")
        rec[f"roi_maker_{bname}"] = float(net_m.sum() / max(cost_m.sum(), 1e-12))
        rec[f"roi_maker_{bname}_ci95"] = ci(r_m)
        rec[f"hit_{bname}_ci95"] = ci(hr)
    return rec


def daily_drawdown(dates, net, total_cost):
    if len(net) == 0 or total_cost <= 0:
        return 0.0
    s = pd.Series(np.asarray(net, float)).groupby(pd.Series(dates).astype(str).values).sum()
    s = s.sort_index()
    cum = np.cumsum(s.values)
    peak = np.maximum.accumulate(np.concatenate([[0.0], cum]))[1:]
    dd = np.max(peak - cum) if len(cum) else 0.0
    return float(dd / total_cost)


def portfolio_compare(g, tail, action, delta):
    """Compare kept-only pure abstention vs kept + tail action."""
    tk = g[~g[tail]]
    ttail = g[g[tail]]
    # pure abstention: kept rows original side
    k_hit = tk["hit"].to_numpy(float)
    k_ask = tk["ask"].to_numpy(float)
    k_p = tk["p"].to_numpy(float)
    k_net = tk["net_t_orig"].to_numpy(float)
    k_cost = tk["cost_t_orig"].to_numpy(float)
    k_brier = np.mean((k_p - k_hit) ** 2) if len(tk) else np.nan
    k_roi = float(k_net.sum() / max(k_cost.sum(), 1e-12)) if len(tk) else np.nan
    k_dd = daily_drawdown(tk["date"].values, k_net, k_cost.sum())
    if len(ttail) == 0:
        return None
    sub, hit, ask, pm, net_t, cost_t, _, _ = action_arrays(ttail, action, delta)
    if len(sub) == 0:
        return None
    c_hit = np.concatenate([k_hit, hit])
    c_net = np.concatenate([k_net, net_t])
    c_cost = np.concatenate([k_cost, cost_t])
    c_p = np.concatenate([k_p, pm])
    c_brier = float(np.mean((c_p - c_hit) ** 2))
    c_roi = float(c_net.sum() / max(c_cost.sum(), 1e-12))
    c_dates = np.concatenate([tk["date"].astype(str).values, sub["date"].astype(str).values])
    c_dd = daily_drawdown(c_dates, c_net, c_cost.sum())
    return {
        "abstain_roi": k_roi, "combined_roi": c_roi,
        "abstain_brier": float(k_brier), "combined_brier": c_brier,
        "abstain_drawdown": k_dd, "combined_drawdown": c_dd,
        "n_tail_traded": int(len(sub)),
        "roi_improves": bool(c_roi > k_roi),
        "brier_not_worse": bool(c_brier <= k_brier),
        "drawdown_not_worse": bool(c_dd <= k_dd + 1e-12),
    }


def sanitize(obj):
    if isinstance(obj, dict):
        return {k: sanitize(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [sanitize(v) for v in obj]
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        return None if not np.isfinite(v) else v
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    return obj


def main():
    log("loading odds_hist dispersion + sharp/retail pools (read-only URI)")
    disp = load_dispersion()
    log(f"dispersion rows={len(disp)} by sport={disp['sport'].value_counts().to_dict()}")

    log("loading panels")
    sharp_nba = pd.read_parquet(HERE / "sharp_legs.parquet")
    panels = [
        load_nba_panel(),
        load_parlay_panel("NHL", "fs_parlay_scored_nhl.parquet", "fs_nhl_contracts_features.parquet"),
        load_parlay_panel("NFL", "fs_parlay_scored_nfl.parquet", "fs_nfl_contracts_features.parquet"),
    ]
    raw = pd.concat([finish_panel(x, disp, sharp_nba) for x in panels], ignore_index=True)
    log(f"panel rows={len(raw)} by sport={raw['sport'].value_counts().to_dict()}")
    log("sr coverage by sport: " + str(raw.groupby("sport")["sr"].apply(lambda s: float(s.notna().mean())).round(3).to_dict()))

    all_eval_frames = []
    va_meta = []
    for pool in POOLS:
        ev, meta = add_va_and_tails(raw, pool)
        va_meta.extend(meta)
        if len(ev):
            all_eval_frames.append(ev)
    ev = pd.concat(all_eval_frames, ignore_index=True)
    log(f"evaluation rows={len(ev)}")

    # zero gid overlap assertions
    overlap_checks = {}
    for pool in POOLS:
        for sp in SPORTS:
            for fold in FOLDS:
                tr_fr = raw[(raw["sport"] == sp) & (raw["season"].isin(fold["train"]))]
                te_fr = raw[(raw["sport"] == sp) & (raw["season"] == fold["test"])]
                ov = len(set(tr_fr["gid_s"]) & set(te_fr["gid_s"]))
                overlap_checks[f"{sp}|pool{pool}|{fold['name']}|gid_overlap"] = int(ov)
                assert ov == 0, f"gid overlap in {sp} pool={pool} {fold['name']}"

    records = []
    for pool in POOLS:
        for fold in FOLDS:
            base_f = ev[(ev["pool"] == pool) & (ev["fold"] == fold["name"])]
            frames = [(sp, base_f[base_f["sport"] == sp].copy()) for sp in SPORTS]
            frames.append(("POOLED", base_f.copy()))
            for tag, g in frames:
                if len(g) == 0:
                    continue
                delta = float(np.nanmedian(g["delta"].to_numpy(float))) if g["delta"].notna().any() else np.nan
                for tail, _ in TAILS:
                    t = g[g[f"tail_{tail}"]].copy()
                    if len(t) == 0:
                        continue
                    for action in ACTIONS:
                        rec = eval_action(t, action, delta, tag, pool, fold["name"], tail)
                        if rec is not None:
                            records.append(rec)
    log(f"action cells evaluated={len(records)}")

    # multiplicity family: one-sided p for ROI > 0 per action/cell/cluster
    tests = []
    for r in records:
        for bname in ("date", "gid"):
            pv = r.get(f"roi_taker_{bname}_p_gt0")
            if pv is None:
                continue
            tests.append({
                "tag": r["tag"], "pool": r["pool"], "fold": r["fold"],
                "tail": r["tail"], "action": r["action"], "cluster": bname,
                "n": r["n"], "p_value": float(pv),
            })
    ps = np.array([t["p_value"] for t in tests], float)
    bq = bh_q(ps)
    hq = holm_q(ps)
    for i, t in enumerate(tests):
        t["bh_q"] = float(bq[i])
        t["holm_q"] = float(hq[i])
    test_idx = {}
    for t in tests:
        test_idx[(t["tag"], t["pool"], t["fold"], t["tail"], t["action"], t["cluster"])] = t

    # fold summaries for headline diagnostics
    diag = []
    for pool in POOLS:
        for fold in FOLDS:
            for tag in SPORTS + ["POOLED"]:
                g = ev[(ev["pool"] == pool) & (ev["fold"] == fold["name"])]
                if tag != "POOLED":
                    g = g[g["sport"] == tag]
                if len(g) == 0:
                    continue
                diag.append({
                    "tag": tag, "pool": pool, "fold": fold["name"], "n": int(len(g)),
                    **{t: int(g[f"tail_{t}"].sum()) for t, _ in TAILS},
                })

    # portfolio comparison (DEPLOYABLE FIX evidence)
    portfolio = []
    for pool in POOLS:
        for fold in FOLDS:
            base_f = ev[(ev["pool"] == pool) & (ev["fold"] == fold["name"])]
            for tag in SPORTS + ["POOLED"]:
                g = base_f if tag == "POOLED" else base_f[base_f["sport"] == tag]
                if len(g) == 0:
                    continue
                delta = float(np.nanmedian(g["delta"].to_numpy(float))) if g["delta"].notna().any() else np.nan
                for tail, _ in TAILS:
                    for action in ACTIONS:
                        pc = portfolio_compare(g, f"tail_{tail}", action, delta)
                        if pc is not None:
                            portfolio.append({
                                "tag": tag, "pool": pool, "fold": fold["name"],
                                "tail": tail, "action": action, **pc,
                            })

    # verdict gates
    def rec_lookup(tag, pool, fold, tail, action):
        for r in records:
            if (r["tag"] == tag and r["pool"] == pool and r["fold"] == fold
                    and r["tail"] == tail and r["action"] == action):
                return r
        return None

    edge_cells = []
    for pool in POOLS:
        for tag in SPORTS + ["POOLED"]:
            for tail, _ in TAILS:
                for action in ("FLIP", "SHARP"):
                    ok = True
                    for fold in ("F1", "F2"):
                        r = rec_lookup(tag, pool, fold, tail, action)
                        if r is None or r["n"] < 50:
                            ok = False
                            break
                        for bname in ("date", "gid"):
                            ci_lo = r[f"roi_taker_{bname}_ci95"][0]
                            t = test_idx.get((tag, pool, fold, tail, action, bname))
                            if (ci_lo is None or ci_lo <= 0 or t is None
                                    or t["bh_q"] > 0.05):
                                ok = False
                                break
                        if not ok:
                            break
                    if ok:
                        edge_cells.append({"tag": tag, "pool": pool, "tail": tail,
                                           "action": action})

    fix_cells = []
    for pool in POOLS:
        for tag in SPORTS + ["POOLED"]:
            for tail, _ in TAILS:
                for action in ACTIONS:
                    rows = [p for p in portfolio if p["tag"] == tag and p["pool"] == pool
                            and p["tail"] == tail and p["action"] == action]
                    if len(rows) < 2:
                        continue
                    p1 = next((x for x in rows if x["fold"] == "F1"), None)
                    p2 = next((x for x in rows if x["fold"] == "F2"), None)
                    if not p1 or not p2:
                        continue
                    ok1 = (p1["roi_improves"] and p1["brier_not_worse"]
                           and p1["drawdown_not_worse"] and p1["n_tail_traded"] >= 50)
                    ok2 = (p2["roi_improves"] and p2["brier_not_worse"]
                           and p2["drawdown_not_worse"] and p2["n_tail_traded"] >= 50)
                    if not (ok1 and ok2):
                        continue
                    # require statistical support for the tail action in both folds
                    stat_ok = True
                    for fold in ("F1", "F2"):
                        r = rec_lookup(tag, pool, fold, tail, action)
                        if r is None or r["n"] < 50:
                            stat_ok = False
                            break
                        for bname in ("date", "gid"):
                            ci_lo = r[f"roi_taker_{bname}_ci95"][0]
                            tt = test_idx.get((tag, pool, fold, tail, action, bname))
                            if (ci_lo is None or ci_lo <= 0 or tt is None
                                    or tt["bh_q"] > 0.05):
                                stat_ok = False
                                break
                        if not stat_ok:
                            break
                    if stat_ok:
                        fix_cells.append({"tag": tag, "pool": pool, "tail": tail,
                                          "action": action, "F1": p1, "F2": p2})

    edge_gate = len(edge_cells) > 0
    fix_gate = len(fix_cells) > 0
    verdict = "EDGE" if edge_gate else ("DEPLOYABLE FIX" if fix_gate else "NO EDGE")

    # ---------------- frozen evaluator + blind recompute on headline cell -------
    frozen_check = {"ran": False}
    try:
        hl = [r for r in records if r["tag"] == "POOLED" and r["pool"] == 0.80
              and r["fold"] == "F2" and r["tail"] == "DISP20" and r["action"] == "FLIP"]
        if hl:
            r0 = hl[0]
            base_f = ev[(ev["pool"] == 0.80) & (ev["fold"] == "F2")]
            t = base_f[base_f["tail_DISP20"]].copy()
            delta = float(np.nanmedian(base_f["delta"].to_numpy(float)))
            sub, hit, ask, pm, net_t, cost_t, _, _ = action_arrays(t, "FLIP", delta)
            tmp_pred = WORK / "fbq225_tmp_eval_preds.csv"
            tmp_metrics = WORK / "fbq225_tmp_frozen_metrics.json"
            tmp_claim = WORK / "fbq225_tmp_claim.json"
            pd.DataFrame({
                "date": sub["date"].astype(str).values,
                "gid": sub["gid_s"].astype(str).values,
                "outcome": hit.astype(int),
                "p_market": ask.astype(float),
            }).to_csv(tmp_pred, index=False)
            cmd = [sys.executable, str(HERE / "frozen_evaluator.py"), "eval",
                   "--preds", str(tmp_pred), "--study-id", "FBQ-225",
                   "--variant-id", "FLIP_POOLED_P08_F2_DISP20",
                   "--status", "discard", "--liquidity", "taker",
                   "--stake", "contract", "--bootstrap", "1000",
                   "--out", str(tmp_metrics)]
            cp = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
            fe_res = json.loads(tmp_metrics.read_text()) if tmp_metrics.exists() else {"error": cp.stderr[-500:]}
            # claimed JSON for blind recompute (our cell numbers only)
            n_tr = int(((ev["pool"] == 0.80) & (ev["fold"] == "F2") & (ev["sport"] == "NBA")).sum())
            claim = {
                "n": int(r0["n"]),
                "hit_rate": float(r0["hit"]),
                "roi_one_contract_post_fee": float(r0["roi_taker_date"]),
                "fold_meta": {
                    "n_train": n_tr,
                    "n_test": int(r0["n"]),
                    "test_season": "2025-26",
                    "train_seasons": ["2023-24", "2024-25"],
                },
            }
            tmp_claim.write_text(json.dumps(claim, indent=2))
            cmd2 = [sys.executable, str(HERE / "blind_recompute.py"),
                    "--preds", str(tmp_pred), "--claimed", str(tmp_claim),
                    "--tol", "0.005", "--min-n", "50", "--bootstrap", "1000", "--json"]
            cp2 = subprocess.run(cmd2, capture_output=True, text=True, timeout=600)
            try:
                br_res = json.loads(cp2.stdout)
            except Exception:
                br_res = {"raw": cp2.stdout[-1000:], "err": cp2.stderr[-500:]}
            frozen_check = {
                "ran": True,
                "headline_cell": "POOLED|pool0.80|F2|DISP20|FLIP",
                "frozen_eval": {
                    "n": fe_res.get("metrics", {}).get("n"),
                    "hit_rate": fe_res.get("metrics", {}).get("hit_rate"),
                    "roi_one_contract_post_fee": fe_res.get("metrics", {}).get("roi_one_contract_post_fee"),
                    "brier": fe_res.get("metrics", {}).get("brier"),
                    "cli_logged": bool(fe_res.get("logged_to")),
                },
                "blind_recompute": {
                    "result": br_res.get("result"),
                    "n_recomputed": br_res.get("n_recomputed"),
                    "split_status": (br_res.get("split") or {}).get("status"),
                    "blocks": br_res.get("blocks"),
                    "comparisons": [
                        {k: c.get(k) for k in ("metric", "claimed", "recomputed", "status", "diff")}
                        for c in br_res.get("comparisons", [])
                    ],
                },
            }
            for p in (tmp_pred, tmp_metrics, tmp_claim):
                try:
                    p.unlink()
                except OSError:
                    pass
    except Exception as e:
        frozen_check = {"ran": False, "error": f"{type(e).__name__}: {e}"}
        for nm in ("fbq225_tmp_eval_preds.csv", "fbq225_tmp_frozen_metrics.json", "fbq225_tmp_claim.json"):
            try:
                (WORK / nm).unlink()
            except OSError:
                pass

    result = {
        "study": "FBQ-225",
        "title": "Two-sided abstention & sharp-outlier flip gate in extreme cross-book dispersion regimes",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "data": {
            "panel_rows": int(len(raw)),
            "panel_rows_by_sport": raw["sport"].value_counts().to_dict(),
            "panel_by_sport_season": {
                f"{sp}|{se}": int(n)
                for (sp, se), n in raw.groupby(["sport", "season"]).size().items()
            },
            "dispersion_rows_by_sport": disp["sport"].value_counts().to_dict(),
            "sr_coverage_by_sport": raw.groupby("sport")["sr"].apply(
                lambda s: float(s.notna().mean())).to_dict(),
            "sharp_source_note": (
                "NBA sharp direction from sharp_legs.parquet sharp_nv/retail_nv "
                "(Pinnacle/Circa absent from quotes; sharp pool = betonlineag+bovada, "
                "retail pool = draftkings+fanduel+betmgm); NHL/NFL sharp direction from "
                "the same book pools in odds_hist prop_lines. Pinnacle/Circa are not present."
            ),
        },
        "setup": {
            "folds": FOLDS,
            "pools": POOLS,
            "tails": [{"name": t, "std_p_train_quantile": q} for t, q in TAILS],
            "actions": ["ABSTAIN", "ORIG", "FLIP", "SHARP"],
            "tail_rule": "test leg is in tail if finite std_p > train-fold quantile of std_p",
            "action_rule": (
                "ORIG = bet the original high-probability panel side (hit, ask), which is "
                "mostly NO alt rungs; FLIP = take the opposite side at the same line "
                "(hit=1-hit, ask=1-ask, model p=1-p); SHARP = follow the sharp-book "
                "direction relative to the line (buy YES contract if sr>=delta, NO contract "
                "if sr<=-delta, else abstain), delta = train-fold q75 of |sr|; ABSTAIN = 0."
            ),
            "venn_abers": "IVAP isotonic per (sport, pool, fold) fit on train rows only",
            "fees": {
                "taker": "ceil(0.07*p*(1-p)*100)/100",
                "maker_175": "ceil(0.0175*p*(1-p)*100)/100",
            },
            "bootstrap": f"date-clustered and gid-clustered percentile CIs, B={B}",
            "overlap_checks": overlap_checks,
        },
        "va_fold_meta": va_meta,
        "diag": diag,
        "cells": records,
        "tests": tests,
        "portfolio": portfolio,
        "frozen_check": frozen_check,
        "verdict": {
            "label": verdict,
            "EDGE_gate": edge_gate,
            "DEPLOYABLE_FIX_gate": fix_gate,
            "edge_cells": edge_cells,
            "fix_cells": fix_cells,
            "rule": (
                "EDGE: FLIP or SHARP action in a high-dispersion tail has post-fee "
                "taker ROI date/gid CI>0 in BOTH F1 and F2 with BH q<=0.05 and n>=50 "
                "per fold. DEPLOYABLE FIX: action combined kept+tail portfolio strictly "
                "beats pure abstention (kept-only) on ROI, has Brier no worse, and does "
                "not increase normalized max drawdown in BOTH F1 and F2, with >=50 traded "
                "tail legs per fold and tail ROI date/gid CI>0 and BH q<=0.05 in both folds. "
                "Else NO EDGE."
            ),
            "n_tests": int(len(tests)),
            "min_bh_q": float(np.min([t["bh_q"] for t in tests])) if tests else None,
            "min_holm_q": float(np.min([t["holm_q"] for t in tests])) if tests else None,
            "n_bh_le_005": int(sum(t["bh_q"] <= 0.05 for t in tests)),
            "n_holm_le_005": int(sum(t["holm_q"] <= 0.05 for t in tests)),
        },
        "limitations": [
            "Historical asks are stored market-implied price proxies, not executable Kalshi asks.",
            "The NO contract price is the complement 1 - ask_yes at the same line; real bid/ask spreads are not available.",
            "Pinnacle/Circa are absent from available quotes; the sharp pool is betonlineag+bovada as in sharp_legs.parquet and the parent sharp-line study.",
            "NHL/NFL test folds are small (tens to low thousands of legs); wide CIs are expected.",
            "F3 (2026-27 forward real-ask panel) is not present in the derived alt-line panels.",
            "Cross-book dispersion is the player-market main-line dispersion in odds_hist attached to alt-rung legs.",
            "No raw prediction dumps are retained; the frozen-evaluator temporary cell file was deleted after recomputation.",
        ],
    }
    OUT_JSON.write_text(json.dumps(sanitize(result), indent=2, default=str))
    log(f"wrote {OUT_JSON}")

    # ---------------- markdown report ----------------
    L = []
    A = L.append
    A("# FBQ-225 - Two-sided abstention & sharp-outlier flip gate in extreme cross-book dispersion")
    A("")
    A("## Hypothesis")
    A("In extreme cross-book dispersion regimes, retail books lag sharp books on late information. Selectively flipping high-dispersion high-probability legs to the sharp-book side (or to NO against overconfident retail YES) should outperform pure abstention on out-of-sample Brier and post-fee ROI.")
    A("")
    A("## Data and method")
    A("- Read-only sources: `sharp_legs.parquet`, `fs_nba_base.parquet`, `fs_nhl_dataset.parquet`, `fs_nfl_dataset.parquet` (listed; the derived parlay scored/contracts panels supply the alt-line panels exactly as in FBQ-197), and `data/odds_hist.db` opened only with URI `?mode=ro`.")
    A("- The FBQ-197 panel is rebuilt: one row per (sport, gid, player, market, line) high-probability side, pools p>=0.80 and p>=0.90; Venn-Abers IVAP width fitted strictly on train seasons.")
    A("- Tails use the dropped high-dispersion shares: `DISP20` = test `std_p` above the train-fold q80; `DISP40` = above train q60. Thresholds are fixed on train rows only.")
    A("- Four actions on each tail: (a) abstain (0), (b) bet the original high-probability panel side (`ORIG`; most panel legs are NO alt rungs), (c) flip to the opposite side at the same line (`FLIP`; `hit=1-hit`, `ask=1-ask`, so a retail YES leg flips to NO and a retail NO leg flips to YES), (d) follow the sharp-book direction when `|p_sharp - p_retail| >= delta` (`SHARP`; buy YES contract if sharp leans over, NO if under; `delta` = train q75 of `|sr|`; NBA from `sharp_legs.parquet`, NHL/NFL from the same book pools in `odds_hist`; Pinnacle/Circa are absent).")
    A("- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Nov 28-29 excluded; zero `gid` overlap asserted.")
    A("- Fees: taker `ceil(0.07*p*(1-p)*100)/100`, maker `ceil(0.0175*p*(1-p)*100)/100`; ROI = sum(hit - ask - fee)/sum(ask + fee). CIs: date- and gid-clustered bootstrap (B=1000). Multiplicity: BH and Holm across all action cells and both clusters.")
    A("")
    A("## Panel counts")
    A("| sport | season | n (p>=0.80) | n (p>=0.90) | sr coverage |")
    A("|---|---|---|---|---|")
    for sp in SPORTS:
        for se in ["2023-24", "2024-25", "2025-26"]:
            g = raw[(raw["sport"] == sp) & (raw["season"] == se)]
            cov = float(g["sr"].notna().mean()) if len(g) else float("nan")
            A(f"| {sp} | {se} | {int((g['p']>=0.80).sum())} | {int((g['p']>=0.90).sum())} | {cov:.3f} |")
    A("")
    A("## Tail sizes (test folds)")
    A("| tag | pool | fold | n | DISP20 | DISP40 |")
    A("|---|---|---|---|---|---|")
    for d in diag:
        A(f"| {d['tag']} | {d['pool']:.2f} | {d['fold']} | {d['n']} | {d['DISP20']} | {d['DISP40']} |")
    A("")
    A("## Action results (pool 0.80, pooled and per sport)")
    A("| tag | fold | tail | action | n | hit | hit CI date | taker ROI% | taker CI date | taker CI gid | BH q (min cluster) | maker ROI% date |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in records:
        if r["pool"] != 0.80:
            continue
        qd = test_idx.get((r["tag"], r["pool"], r["fold"], r["tail"], r["action"], "date"), {}).get("bh_q")
        qg = test_idx.get((r["tag"], r["pool"], r["fold"], r["tail"], r["action"], "gid"), {}).get("bh_q")
        qmin = min([x for x in (qd, qg) if x is not None], default=None)
        def fp(x):
            return "None" if x is None else f"{x:+.2f}"
        hci = r.get("hit_date_ci95") or [None, None]
        dci = r.get("roi_taker_date_ci95") or [None, None]
        gci = r.get("roi_taker_gid_ci95") or [None, None]
        A(f"| {r['tag']} | {r['fold']} | {r['tail']} | {r['action']} | {r['n']} | {r['hit']:.4f} | "
          f"{fp(None if hci[0] is None else 100*hci[0])}..{fp(None if hci[1] is None else 100*hci[1])} | "
          f"{fp(100*r['roi_taker_date'])} | {fp(None if dci[0] is None else 100*dci[0])}..{fp(None if dci[1] is None else 100*dci[1])} | "
          f"{fp(None if gci[0] is None else 100*gci[0])}..{fp(None if gci[1] is None else 100*gci[1])} | "
          f"{'None' if qmin is None else f'{qmin:.4f}'} | {fp(100*r['roi_maker_date'])} |")
    A("")
    A("## Multiplicity and gates")
    A(f"- Tests in BH/Holm family: {len(tests)}; BH q<=0.05: {result['verdict']['n_bh_le_005']}; Holm q<=0.05: {result['verdict']['n_holm_le_005']}; min BH q={result['verdict']['min_bh_q']}; min Holm q={result['verdict']['min_holm_q']}.")
    A(f"- EDGE gate: {edge_gate}; cells: {edge_cells}")
    A(f"- DEPLOYABLE FIX gate: {fix_gate}; cells: {fix_cells}")
    fc = frozen_check
    if fc.get("ran"):
        A(f"- Frozen evaluator headline cell {fc.get('headline_cell')}: n={fc['frozen_eval'].get('n')}, hit={fc['frozen_eval'].get('hit_rate')}, one-contract post-fee ROI={fc['frozen_eval'].get('roi_one_contract_post_fee')}.")
        A(f"- Blind recompute: {fc['blind_recompute'].get('result')} (split {fc['blind_recompute'].get('split_status')}).")
    else:
        A(f"- Frozen evaluator/blind recompute: not run ({fc.get('error', 'no headline cell')}).")
    A("")
    A("## Verdict")
    A(f"**{verdict}**")
    A("")
    A("## Limitations")
    for x in result["limitations"]:
        A(f"- {x}")
    OUT_MD.write_text("\n".join(L) + "\n")
    log(f"wrote {OUT_MD}")

    # ---------------- 5-line summary ----------------
    def fmt_cell(tag, fold, tail, action):
        r = next((x for x in records if x["tag"] == tag and x["pool"] == 0.80
                  and x["fold"] == fold and x["tail"] == tail and x["action"] == action), None)
        if r is None:
            return "n/a"
        dci = r["roi_taker_date_ci95"]
        return (f"{r['roi_taker_date']*100:+.2f}% (CI {dci[0]*100:+.2f}..{dci[1]*100:+.2f}%, "
                f"n={r['n']}, hit={r['hit']:.3f})")

    lines = [
        "## FBQ-225 - Two-sided abstention & sharp-outlier flip in high-dispersion regimes (2026-12-22)",
        "1. **OOS metric:** pool p>=0.80 DISP20 tail taker ROI — FLIP POOLED F1 "
        f"{fmt_cell('POOLED','F1','DISP20','FLIP')}, F2 {fmt_cell('POOLED','F2','DISP20','FLIP')}; "
        f"SHARP POOLED F1 {fmt_cell('POOLED','F1','DISP20','SHARP')}, F2 {fmt_cell('POOLED','F2','DISP20','SHARP')}; "
        f"NBA ORIG F1 {fmt_cell('NBA','F1','DISP20','ORIG')}, F2 {fmt_cell('NBA','F2','DISP20','ORIG')}.",
        "2. **95% CI / multiplicity:** date- and gid-clustered B=1000 CIs; "
        f"{len(tests)} tests, BH q<=0.05={result['verdict']['n_bh_le_005']}, "
        f"Holm q<=0.05={result['verdict']['n_holm_le_005']}, min BH q={result['verdict']['min_bh_q']}.",
        "3. **Mechanism:** train-only Venn-Abers width plus odds_hist cross-book dispersion isolates the dropped top 20%/40% dispersion tails; actions bet the original high-probability side (mostly NO alt rungs), flip to the opposite side at the same line (complement price), or follow the sharp-retail pool direction when |sr|>=delta (NBA sharp_legs, NHL/NFL odds_hist sharp/retail pools; Pinnacle/Circa absent).",
        f"4. **Verdict:** **{verdict}**; EDGE gate={edge_gate}, DEPLOYABLE FIX gate={fix_gate}; edge_cells={edge_cells}, fix_cells={fix_cells}.",
        "5. **Artifacts:** `fbq225_twosided_abstention_sharp_flip.py`, `.json`, `.md`; no raw prediction dumps retained; historical asks are proxy prices and FLIP price is 1-ask.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    log("appended 5-line summary to MASTER_FINDINGS.md")
    print("VERDICT:", verdict, "EDGE:", edge_gate, "FIX:", fix_gate, flush=True)


if __name__ == "__main__":
    main()
