#!/usr/bin/env python3
"""FBQ-197: Cross-book dispersion x Venn-Abers width abstention gate.

Research only. Read-only inputs:
  * research/freebuff_runs/fs_nba_base.parquet (NBA alt rungs, listed source)
  * research/freebuff_runs/fs_nhl_dataset.parquet / fs_nfl_dataset.parquet
      (used via derived scored/contracts panels in the same folder)
  * research/freebuff_runs/sharp_legs.parquet (NBA main-line scored reference)
  * research/freebuff_runs/fs_parlay_legs.parquet + fs_parlay_scored_{nhl,nfl}.parquet
      and fs_nhl_contracts_features.parquet / fs_nfl_contracts_features.parquet
      (derived alt-line panels for NHL/NFL and outcome/dispersion joins)
  * data/odds_hist.db opened ONLY via URI 'file:...?mode=ro' (prop_lines).

All outputs written only under research/freebuff_runs/.
No prediction dumps are written (only JSON + markdown).

Panel: one row per high-probability leg (side/line), p = stored model prior
probability (NBA: prior_hit_{yes,no}_k; NHL/NFL: p_prior), ask = stored market
implied price proxy. Cross-book dispersion (std_p, range_p, n_books) is the
cross-book dispersion of the quoting books' no-vig implied probability on the
same player-game-market main line in odds_hist (odds_hist stores one line per
player-market; attached to each alt-rung leg of that player-market).

Folds (fixed): F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 ->
test 2025-26. Nov 28-29 excluded. Zero gid overlap asserted.
Venn-Abers IVAP (isotonic) fit per (sport, pool) on train rows only.
Gate thresholds are train-fold quantiles of std_p and width (p1-p0).
"""
from __future__ import annotations

import json
import sqlite3
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")

T0 = time.time()
HERE = Path("/workspace/master-betting/research/freebuff_runs")
DB = "/workspace/master-betting/data/odds_hist.db"
OUT_JSON = HERE / "fbq197_dispersion_venn_abers_abstention.json"
OUT_MD = HERE / "fbq197_dispersion_venn_abers_abstention.md"
MASTER = HERE / "MASTER_FINDINGS.md"

SEED = 20261221
B = 1000
BAD_MD = {"11-28", "11-29"}
SPORTS = ["NBA", "NHL", "NFL"]
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
POOLS = [0.80, 0.90]
# Variants: (name, std_p quantile, width quantile); 1.0 means no cutoff on that axis
VARIANTS = [
    ("V_BOTH_Q60", 0.60, 0.60),
    ("V_BOTH_Q80", 0.80, 0.80),
    ("V_BOTH_Q90", 0.90, 0.90),
    ("V_STD_Q80", 0.80, 1.0),
    ("V_WIDTH_Q80", 1.0, 0.80),
]
HEADLINE_VAR = "V_BOTH_Q80"
SMAP = {"basketball_nba": "NBA", "icehockey_nhl": "NHL", "americanfootball_nfl": "NFL"}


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


def pava_blocks(p, y, chunk=20000):
    """Weighted isotonic (PAVA) blocks on sorted p; supports chunked prefix."""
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
    ux, mins, maxs = blocks["ux"], blocks["mins"], blocks["maxs"]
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
    """IVAP (isotonic) Venn-Abers p0, p1, width and midpoint for array x."""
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
# odds_hist dispersion (read-only URI)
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
    g = raw.groupby(["sport", "event_id", "market", "player"], sort=False).agg(
        std_p=("pnv", lambda s: s.std(ddof=1) if len(s) > 1 else np.nan),
        min_p=("pnv", "min"), max_p=("pnv", "max"),
        n_books=("book", "nunique"), p_cons=("pnv", "mean"),
    ).reset_index()
    g["range_p"] = g["max_p"] - g["min_p"]
    g["sport"] = g["sport"].map(SMAP)
    return g


# ---------------------------------------------------------------------------
# high-prob alt-line panels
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
    # Map gid/player/market -> event_id via derived contracts panel (same source games)
    c = pd.read_parquet(HERE / contracts_file,
                        columns=["gid", "event_id", "market", "player"])
    c["player"] = c["player"].astype(str).str.lower().str.strip()
    cm = c.groupby(["gid", "market", "player"], as_index=False)["event_id"].first()
    d = d.merge(cm, on=["gid", "market", "player"], how="left")
    d["source"] = "fs_parlay_scored"
    return d


def finish_panel(d, disp):
    d = d.copy()
    d["date"] = d["date"].astype(str).str[:10]
    d = d[~d["date"].str[5:10].isin(BAD_MD)].copy()
    # one row per (sport, gid, player, market, line)
    d = d.sort_values("p", ascending=False).drop_duplicates(
        ["sport", "gid", "player", "market", "line"], keep="first")
    # join cross-book main-line dispersion
    dp = disp.copy()
    dp["player_l"] = dp["player"].astype(str).str.lower().str.strip()
    d["player_l"] = d["player"].astype(str).str.lower().str.strip()
    d = d.merge(
        dp[["sport", "event_id", "market", "player_l", "std_p", "range_p",
            "n_books", "p_cons"]],
        on=["sport", "event_id", "market", "player_l"], how="left")
    d["ask"] = np.clip(pd.to_numeric(d["ask"], errors="coerce"), 1e-6, 1 - 1e-6)
    d["p"] = np.clip(pd.to_numeric(d["p"], errors="coerce"), 1e-6, 1 - 1e-6)
    d["hit"] = pd.to_numeric(d["hit"], errors="coerce").astype(float)
    d["fee_t"] = fee_taker(d["ask"])
    d["fee_m"] = fee_maker(d["ask"])
    d["net_t"] = d["hit"] - d["ask"] - d["fee_t"]
    d["cost_t"] = d["ask"] + d["fee_t"]
    d["net_m"] = d["hit"] - d["ask"] - d["fee_m"]
    d["cost_m"] = d["ask"] + d["fee_m"]
    d["brier"] = (d["p"] - d["hit"]) ** 2
    d["markout"] = d["hit"] - d["ask"]
    return d


# ---------------------------------------------------------------------------
# Venn-Abers + train-fold gate thresholds
# ---------------------------------------------------------------------------
def add_va_and_gates(panel, pools):
    """Fit IVAP per (sport, pool, fold) on train rows; attach OOS width + gates."""
    out = []
    meta = []
    for pool in pools:
        for sp in SPORTS:
            sp_rows = panel[(panel["sport"] == sp) & (panel["p"] >= pool)].copy()
            for fold in FOLDS:
                tr = sp_rows[sp_rows["season"].isin(fold["train"])]
                te = sp_rows[sp_rows["season"] == fold["test"]].copy()
                if len(tr) < 50 or len(te) == 0:
                    meta.append({"sport": sp, "pool": pool, "fold": fold["name"],
                                 "n_train": int(len(tr)), "n_test": int(len(te)),
                                 "fit": False})
                    continue
                blocks = pava_blocks(tr["p"].to_numpy(float),
                                     tr["hit"].to_numpy(float))
                lo, hi, w, mid = venn_width(blocks, te["p"].to_numpy(float))
                te["va_p0"] = lo
                te["va_p1"] = hi
                te["va_width"] = w
                te["va_mid"] = mid
                # train-fold widths for threshold quantiles
                tr_lo, tr_hi, tr_w, tr_mid = venn_width(
                    blocks, tr["p"].to_numpy(float))
                # thresholds fixed on train: std_p and width quantiles
                std_tr = tr["std_p"].to_numpy(float)
                std_tr = std_tr[np.isfinite(std_tr)]
                w_tr = tr_w[np.isfinite(tr_w)]
                qs_map = {v[1]: np.quantile(std_tr, v[1]) if len(std_tr) else np.nan
                          for v in VARIANTS}
                qw_map = {v[2]: np.quantile(w_tr, v[2]) if len(w_tr) else np.nan
                          for v in VARIANTS}
                for vname, qs, qw in VARIANTS:
                    qsv = qs_map[qs]
                    qwv = qw_map[qw]
                    keep = np.isfinite(te["std_p"].to_numpy(float)) & \
                        np.isfinite(te["va_width"].to_numpy(float))
                    if qs < 1.0:
                        keep &= te["std_p"].to_numpy(float) <= qsv
                    if qw < 1.0:
                        keep &= te["va_width"].to_numpy(float) <= qwv
                    te[f"keep_{vname}"] = keep.astype(int)
                te["pool"] = pool
                te["fold"] = fold["name"]
                meta.append({
                    "sport": sp, "pool": pool, "fold": fold["name"],
                    "n_train": int(len(tr)), "n_test": int(len(te)),
                    "fit": True, "train_p_mean": float(tr["p"].mean()),
                    "train_hit_mean": float(tr["hit"].mean()),
                    "test_p_mean": float(te["p"].mean()),
                    "test_hit_mean": float(te["hit"].mean()),
                    "test_va_width_mean": float(np.nanmean(te["va_width"])),
                    "test_std_p_mean": float(np.nanmean(te["std_p"])),
                    "test_n_disp": int(np.isfinite(te["std_p"]).sum()),
                    "thresholds": {
                        vname: {"q_std": float(qs_map[qs]),
                                "q_width": float(qw_map[qw])}
                        for vname, qs, qw in VARIANTS
                    },
                    "kept_frac": {
                        vname: float(te[f"keep_{vname}"].mean())
                        for vname, _, _ in VARIANTS
                    },
                })
                out.append(te)
    return pd.concat(out, ignore_index=True) if out else pd.DataFrame(), meta


# ---------------------------------------------------------------------------
# evaluation
# ---------------------------------------------------------------------------
def eval_cell(g, vname, boot_d, boot_g, tag):
    k = g[f"keep_{vname}"].to_numpy(bool)
    hit = g["hit"].to_numpy(float)
    ask = g["ask"].to_numpy(float)
    p = g["p"].to_numpy(float)
    brier = g["brier"].to_numpy(float)
    mk = g["markout"].to_numpy(float)
    net_t = g["net_t"].to_numpy(float)
    cost_t = g["cost_t"].to_numpy(float)
    net_m = g["net_m"].to_numpy(float)
    cost_m = g["cost_m"].to_numpy(float)
    n = len(g)
    nk = int(k.sum())
    nr = n - nk
    rec = {
        "tag": tag, "variant": vname, "n": n, "n_kept": nk, "n_dropped": nr,
        "kept_frac": float(nk / n) if n else None,
        "kept_p_mean": float(p[k].mean()) if nk else None,
        "kept_hit": float(hit[k].mean()) if nk else None,
        "kept_ask": float(ask[k].mean()) if nk else None,
        "kept_brier": float(brier[k].mean()) if nk else None,
        "kept_markout_pp": float(100 * mk[k].mean()) if nk else None,
        "dropped_p_mean": float(p[~k].mean()) if nr else None,
        "dropped_hit": float(hit[~k].mean()) if nr else None,
        "dropped_ask": float(ask[~k].mean()) if nr else None,
        "dropped_brier": float(brier[~k].mean()) if nr else None,
        "dropped_markout_pp": float(100 * mk[~k].mean()) if nr else None,
    }
    # full-cell ROI baselines
    for bname, boot in (("date", boot_d), ("gid", boot_g)):
        nk_b = boot.counts(k)
        nd_b = boot.counts(~k)
        # kept ROI taker
        sn = boot.sums(np.where(k, net_t, 0.0))
        sd = boot.sums(np.where(k, cost_t, 0.0))
        rk = sn / np.maximum(sd, 1e-12)
        rec[f"kept_roi_taker_{bname}_ci95_pct"] = [100 * x if x is not None else None
                                                   for x in ci(rk)]
        rec[f"kept_roi_taker_{bname}_p_gt0"] = one_sided_p(rk, "gt")
        # dropped ROI taker
        dn = boot.sums(np.where(~k, net_t, 0.0))
        dd = boot.sums(np.where(~k, cost_t, 0.0))
        rd = dn / np.maximum(dd, 1e-12)
        d_r = rk - rd
        rec[f"dROI_taker_{bname}_ci95_pct"] = [100 * x if x is not None else None
                                               for x in ci(d_r)]
        rec[f"dROI_taker_{bname}_p_gt0"] = one_sided_p(d_r, "gt")
        # kept ROI maker
        snm = boot.sums(np.where(k, net_m, 0.0))
        sdm = boot.sums(np.where(k, cost_m, 0.0))
        rkm = snm / np.maximum(sdm, 1e-12)
        rec[f"kept_roi_maker_{bname}_ci95_pct"] = [100 * x if x is not None else None
                                                   for x in ci(rkm)]
        rec[f"kept_roi_maker_{bname}_p_gt0"] = one_sided_p(rkm, "gt")
        dnm = boot.sums(np.where(~k, net_m, 0.0))
        ddm = boot.sums(np.where(~k, cost_m, 0.0))
        rdm = dnm / np.maximum(ddm, 1e-12)
        d_rm = rkm - rdm
        rec[f"dROI_maker_{bname}_ci95_pct"] = [100 * x if x is not None else None
                                               for x in ci(d_rm)]
        rec[f"dROI_maker_{bname}_p_gt0"] = one_sided_p(d_rm, "gt")
        # Brier kept - dropped (negative = kept better)
        bk = boot.sums(np.where(k, brier, 0.0)) / np.maximum(nk_b, 1)
        bd = boot.sums(np.where(~k, brier, 0.0)) / np.maximum(nd_b, 1)
        d_b = bk - bd
        rec[f"dBrier_{bname}_ci95"] = ci(d_b)
        rec[f"dBrier_{bname}_p_lt0"] = one_sided_p(d_b, "lt")
        # markout kept - dropped (positive = kept better)
        mk_k = boot.sums(np.where(k, mk, 0.0)) / np.maximum(nk_b, 1)
        mk_d = boot.sums(np.where(~k, mk, 0.0)) / np.maximum(nd_b, 1)
        d_mk = mk_k - mk_d
        rec[f"dMarkout_{bname}_ci95_pct"] = [100 * x if x is not None else None
                                             for x in ci(d_mk)]
        rec[f"dMarkout_{bname}_p_gt0"] = one_sided_p(d_mk, "gt")
        # full-cell ROI (same resamples)
        an = boot.sums(net_t)
        ad = boot.sums(cost_t)
        ra = an / np.maximum(ad, 1e-12)
        rec[f"roi_taker_all_{bname}_ci95_pct"] = [100 * x if x is not None else None
                                                  for x in ci(ra)]
    return rec


def collect_tests(records):
    """Build flat test list for BH/Holm across all cells/variants/metrics/clusters."""
    tests = []
    for r in records:
        base = {k: r[k] for k in ("tag", "variant", "n", "n_kept", "n_dropped")}
        for bname in ("date", "gid"):
            for mkey, pkey, label in [
                ("kept_roi_taker", "kept_roi_taker", f"kept_roi_taker_{bname}"),
                ("dROI_taker", "dROI_taker", f"dROI_taker_{bname}"),
                ("kept_roi_maker", "kept_roi_maker", f"kept_roi_maker_{bname}"),
                ("dROI_maker", "dROI_maker", f"dROI_maker_{bname}"),
                ("dBrier", "dBrier", f"dBrier_{bname}"),
                ("dMarkout", "dMarkout", f"dMarkout_{bname}"),
            ]:
                pv = r.get(f"{pkey}_{bname}_p_gt0")
                if pv is None:
                    pv = r.get(f"{pkey}_{bname}_p_lt0")
                if pv is None:
                    continue
                tests.append({**base, "metric": mkey, "cluster": bname, "p_value": pv})
    ps = np.array([t["p_value"] for t in tests], float)
    bq = bh_q(ps)
    hq = holm_q(ps)
    for i, t in enumerate(tests):
        t["bh_q"] = float(bq[i])
        t["holm_q"] = float(hq[i])
    return tests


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
    log("loading odds_hist dispersion (read-only URI)")
    disp = load_dispersion()
    log(f"dispersion rows={len(disp)} by sport={disp['sport'].value_counts().to_dict()}")

    log("building high-prob alt-line panels")
    panels = []
    panels.append(load_nba_panel())
    panels.append(load_parlay_panel("NHL", "fs_parlay_scored_nhl.parquet",
                                    "fs_nhl_contracts_features.parquet"))
    panels.append(load_parlay_panel("NFL", "fs_parlay_scored_nfl.parquet",
                                    "fs_nfl_contracts_features.parquet"))
    raw = pd.concat([finish_panel(x, disp) for x in panels], ignore_index=True)
    raw["gid_s"] = raw["sport"].astype(str) + ":" + raw["gid"].astype(str)
    log(f"panel rows={len(raw)} by sport={raw['sport'].value_counts().to_dict()}")

    # pool-specific Venn-Abers + gates
    all_eval_frames = []
    va_meta = []
    for pool in POOLS:
        ev, meta = add_va_and_gates(raw, [pool])
        va_meta.extend(meta)
        if len(ev):
            all_eval_frames.append(ev)
    ev = pd.concat(all_eval_frames, ignore_index=True)
    log(f"evaluation rows={len(ev)}")

    # zero overlap assertions between train/test folds (gid)
    overlap_checks = {}
    for pool in POOLS:
        for sp in SPORTS:
            for fold in FOLDS:
                sub = ev[(ev["sport"] == sp) & (ev["pool"] == pool)]
                tr_fr = raw[(raw["sport"] == sp) & (raw["season"].isin(fold["train"]))]
                te_fr = raw[(raw["sport"] == sp) & (raw["season"] == fold["test"])]
                ov = len(set(tr_fr["gid_s"]) & set(te_fr["gid_s"]))
                overlap_checks[f"{sp}|pool{pool}|{fold['name']}|gid_overlap"] = int(ov)
                assert ov == 0, f"gid overlap in {sp} pool={pool} {fold['name']}"

    # evaluate cells: sport and POOLED across sports (per-sport gates already applied)
    records = []
    for pool in POOLS:
        for fold in FOLDS:
            base_f = ev[(ev["pool"] == pool) & (ev["fold"] == fold["name"])]
            frames = []
            for sp in SPORTS:
                frames.append((sp, base_f[base_f["sport"] == sp].copy()))
            frames.append(("POOLED", base_f.copy()))
            for tag, g in frames:
                if len(g) == 0:
                    continue
                boot_d = ClusterBoot(g["date"].values)
                boot_g = ClusterBoot(g["gid_s"].values)
                for vname, _, _ in VARIANTS:
                    rec = eval_cell(g, vname, boot_d, boot_g, f"{tag}|{pool}|{fold['name']}")
                    rec.update({"sport": tag, "pool": pool, "fold": fold["name"],
                                "n_kept": int(g[f"keep_{vname}"].sum())})
                    records.append(rec)
    log(f"cells evaluated={len(records)}")

    tests = collect_tests(records)
    # attach test results to a lookup for verdict
    test_idx = {}
    for t in tests:
        test_idx[(t["tag"], t["variant"], t["metric"], t["cluster"])] = t

    # fold summaries for kept/dropped diagnostics
    diag = []
    for pool in POOLS:
        for fold in FOLDS:
            for tag in SPORTS + ["POOLED"]:
                g = ev[(ev["pool"] == pool) & (ev["fold"] == fold["name"]) &
                       (ev["sport"] == tag if tag != "POOLED" else True)].copy()
                if len(g) == 0:
                    continue
                d = {"tag": f"{tag}|{pool}|{fold['name']}", "sport": tag, "pool": pool,
                     "fold": fold["name"], "n": int(len(g))}
                for vname, _, _ in VARIANTS:
                    k = g[f"keep_{vname}"].to_numpy(bool)
                    d[f"{vname}_kept_frac"] = float(k.mean())
                diag.append(d)

    # ---------------- verdict gates ----------------
    def get(tag, variant, metric, cluster, field):
        t = test_idx.get((tag, variant, metric, cluster))
        return None if t is None else t.get(field)

    edge_cells = []
    fix_cells = []
    for pool in POOLS:
        for tag in SPORTS + ["POOLED"]:
            for vname, _, _ in VARIANTS:
                tagF = {f: f"{tag}|{pool}|{f}" for f in ("F1", "F2")}
                # EDGE: kept taker ROI CI>0 (date & gid) + BH q<=0.05, n_kept>=50, both folds
                edge_ok = True
                for f in ("F1", "F2"):
                    r = next((x for x in records if x["tag"] == tagF[f] and
                              x["variant"] == vname), None)
                    if r is None or r["n_kept"] < 50:
                        edge_ok = False; break
                    for bname in ("date", "gid"):
                        ci_ = r[f"kept_roi_taker_{bname}_ci95_pct"]
                        q = get(tagF[f], vname, "kept_roi_taker", bname, "bh_q")
                        if ci_[0] is None or ci_[0] <= 0 or q is None or q > 0.05:
                            edge_ok = False; break
                    if not edge_ok:
                        break
                if edge_ok:
                    edge_cells.append({"sport": tag, "pool": pool, "variant": vname})
                # DEPLOYABLE FIX: dROI_taker OR dBrier improves significantly
                # in BOTH folds (CI direction + BH q<=0.05, both clusters)
                def fold_fix(f):
                    r = next((x for x in records if x["tag"] == tagF[f] and
                              x["variant"] == vname), None)
                    if r is None:
                        return None
                    if r["n_kept"] < 50 or r["n_dropped"] < 50:
                        return None
                    # ROI improvement
                    roi_pos = True
                    for bname in ("date", "gid"):
                        ci_ = r[f"dROI_taker_{bname}_ci95_pct"]
                        q = get(tagF[f], vname, "dROI_taker", bname, "bh_q")
                        if ci_[0] is None or ci_[0] <= 0 or q is None or q > 0.05:
                            roi_pos = False; break
                    # Brier improvement (kept lower)
                    br_pos = True
                    for bname in ("date", "gid"):
                        ci_ = r[f"dBrier_{bname}_ci95"]
                        q = get(tagF[f], vname, "dBrier", bname, "bh_q")
                        if ci_[1] is None or ci_[1] >= 0 or q is None or q > 0.05:
                            br_pos = False; break
                    return {"dROI_pass": roi_pos, "dBrier_pass": br_pos}
                f1 = fold_fix("F1")
                f2 = fold_fix("F2")
                if f1 and f2:
                    if (f1["dROI_pass"] and f2["dROI_pass"]) or \
                       (f1["dBrier_pass"] and f2["dBrier_pass"]):
                        fix_cells.append({
                            "sport": tag, "pool": pool, "variant": vname,
                            "F1": f1, "F2": f2,
                            "dROI_both": bool(f1["dROI_pass"] and f2["dROI_pass"]),
                            "dBrier_both": bool(f1["dBrier_pass"] and f2["dBrier_pass"]),
                        })

    edge_gate = len(edge_cells) > 0
    fix_gate = len(fix_cells) > 0
    if edge_gate:
        verdict = "EDGE"
    elif fix_gate:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    # Headline stats (headline variant + pooled/pool-specific) for report
    headline_records = [r for r in records if r["variant"] == HEADLINE_VAR]

    result = {
        "study": "FBQ-197",
        "title": "Cross-book dispersion x Venn-Abers width abstention gate",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "data": {
            "panel_rows": int(len(raw)),
            "panel_rows_by_sport": raw["sport"].value_counts().to_dict(),
            "panel_by_sport_season": {
                f"{sp}|{se}": int(n)
                for (sp, se), n in raw.groupby(["sport", "season"]).size().items()
            },
            "dispersion_rows_by_sport": disp["sport"].value_counts().to_dict(),
            "dispersion_note": (
                "odds_hist prop_lines stores one main line per player-market; "
                "std_p/range_p/n_books are computed across quoting books' no-vig "
                "over probability at the latest snapshot per book, then attached "
                "to the player-market's alt-rung legs."
            ),
            "n_dispersion_missing_high_prob": {
                f"{sp}|pool{p}": int(len(raw[(raw.sport == sp) & (raw.p >= p) &
                                             ~np.isfinite(raw.std_p.replace(np.nan, np.nan))]))
                for sp in SPORTS for p in POOLS
            },
        },
        "setup": {
            "folds": FOLDS,
            "pools": POOLS,
            "variants": VARIANTS,
            "headline_variant": HEADLINE_VAR,
            "venn_abers": "IVAP isotonic per (sport, pool, fold) fit on train rows only",
            "gate_rule": "keep if std_p <= train_q_std AND va_width <= train_q_width; missing std_p abstained",
            "fees": {
                "taker": "ceil(0.07*p*(1-p)*100)/100",
                "maker_175": "ceil(0.0175*p*(1-p)*100)/100",
            },
            "bootstrap": f"date-clustered and gid-clustered percentile CIs, B={B}",
            "overlap_checks": overlap_checks,
        },
        "va_fold_meta": va_meta,
        "headline_cells": headline_records,
        "all_cells": records,
        "tests": tests,
        "diag": diag,
        "verdict": {
            "label": verdict,
            "EDGE_gate": edge_gate,
            "DEPLOYABLE_FIX_gate": fix_gate,
            "edge_cells": edge_cells,
            "fix_cells": fix_cells,
            "rule": (
                "EDGE: kept-pool post-fee ROI date/gid CI>0 in BOTH F1 and F2 with "
                "BH q<=0.05 and n>=50. DEPLOYABLE FIX: gate significantly improves "
                "post-fee ROI or Brier of kept vs dropped in BOTH F1 and F2 "
                "(BH q<=0.05, both clusters). Else NO EDGE."
            ),
            "n_tests": int(len(tests)),
            "min_bh_q": float(np.min([t["bh_q"] for t in tests])) if tests else None,
            "min_holm_q": float(np.min([t["holm_q"] for t in tests])) if tests else None,
            "n_bh_le_005": int(sum(t["bh_q"] <= 0.05 for t in tests)),
            "n_holm_le_005": int(sum(t["holm_q"] <= 0.05 for t in tests)),
        },
        "limitations": [
            "Historical asks are sportsbook/consensus translated proxies, not executable Kalshi asks.",
            "odds_hist stores one main line per player-market; cross-book dispersion is the player-market main-line dispersion attached to alt-rung legs.",
            "NBA alt rungs use stored p_implied as price proxy and prior_hit as model probability; NHL/NFL use fs_parlay scored p_prior and ask proxy.",
            "NHL p>=0.90 test folds have n<50; NHL p>=0.80 test folds have n~70.",
            "F3 2026-27 is not available in the derived alt-line panels.",
        ],
    }

    OUT_JSON.write_text(json.dumps(sanitize(result), indent=2, default=str))
    log(f"wrote {OUT_JSON}")

    # ---------------- markdown report ----------------
    L = []
    A = L.append
    A("# FBQ-197 - Cross-book dispersion x Venn-Abers width abstention gate")
    A("")
    A("## Hypothesis")
    A("Combining cross-book implied-probability dispersion (`std_p` across quoting books) with Venn-Abers conformal interval width `(p1 - p0)` identifies uncertain/stale high-probability legs vulnerable to adverse selection; abstaining on high-uncertainty legs increases net post-fee ROI and Sharpe across NBA, NHL, and NFL.")
    A("")
    A("## Data and method")
    A("- Read-only sources: `fs_nba_base.parquet` (NBA alt rungs), `fs_parlay_legs.parquet` with `fs_parlay_scored_nhl.parquet` / `fs_parlay_scored_nfl.parquet` and derived NHL/NFL contracts feature panels for alt lines/outcomes, `sharp_legs.parquet` reference, and `data/odds_hist.db` opened only with URI `?mode=ro`.")
    A("- Panel: one row per (sport, gid, player, market, line), high-probability side, `p>=0.80` and `p>=0.90` pools. `p` is the stored model prior (NBA `prior_hit_{yes,no}_k`, NHL/NFL `p_prior`); `ask` is the stored market implied price proxy.")
    A("- Cross-book dispersion: for each player-game-market main line in `odds_hist`, latest snapshot per book, American odds to raw probability, no-vig over probability per book, then `std_p`, `max_p - min_p` (`range_p`), `n_books`. `odds_hist` stores one main line per player-market, so this player-market dispersion is attached to that player-market's alt-rung legs.")
    A("- Venn-Abers IVAP (isotonic) is fit per (sport, pool, fold) on train seasons only; test-fold width `va_width = p1 - p0` is strictly out-of-sample. Gate thresholds are train-fold quantiles of `std_p` and `va_width`; the headline gate is `std_p <= q80` AND `va_width <= q80`. Legs with missing dispersion are abstained.")
    A("- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Nov 28-29 excluded; zero `gid` overlap asserted in both folds for all sports.")
    A("- Fees: taker `ceil(0.07*p*(1-p)*100)/100`, maker `ceil(0.0175*p*(1-p)*100)/100`. ROI = sum(hit - ask - fee)/sum(ask + fee). CIs: date- and gid-clustered bootstrap (B=1000). Multiplicity: BH and Holm across all cells/variants/metrics/clusters.")
    A("")
    A("## Panel counts")
    A("| sport | season | n (p>=0.80) | n (p>=0.90) | disp matched (p>=0.80) |")
    A("|---|---|---|---|---|")
    for sp in SPORTS:
        for se in ["2023-24", "2024-25", "2025-26"]:
            g = raw[(raw["sport"] == sp) & (raw["season"] == se)]
            A(f"| {sp} | {se} | {int((g['p']>=0.80).sum())} | {int((g['p']>=0.90).sum())} | "
              f"{int((g['p']>=0.80).sum() and ((g['p']>=0.80)&np.isfinite(g['std_p'])).sum())} |")
    A("")
    A("## Headline gate (V_BOTH_Q80) results")
    A("| cell | pool | fold | variant | n | kept | kept% | kept hit | kept p | kept ask | kept ROI% (date CI) | kept ROI% (gid CI) | dROI% kept-dropped (date CI) | dBrier kept-dropped (date CI) | dMarkout pp (date CI) |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in headline_records:
        dci = r.get("kept_roi_taker_date_ci95_pct") or [None, None]
        gci = r.get("kept_roi_taker_gid_ci95_pct") or [None, None]
        dr = r.get("dROI_taker_date_ci95_pct") or [None, None]
        db = r.get("dBrier_date_ci95") or [None, None]
        dm = r.get("dMarkout_date_ci95_pct") or [None, None]
        def f2(x):
            return "None" if x is None else f"{x:+.2f}"
        A(f"| {r['tag']} | {r['pool']:.2f} | {r['fold']} | {r['variant']} | {r['n']} | {r['n_kept']} | "
          f"{100*(r['kept_frac'] or 0):.1f}% | {r['kept_hit'] if r['kept_hit'] is None else round(r['kept_hit'],4)} | "
          f"{r['kept_p_mean'] if r['kept_p_mean'] is None else round(r['kept_p_mean'],4)} | "
          f"{r['kept_ask'] if r['kept_ask'] is None else round(r['kept_ask'],4)} | "
          f"{f2(dci[0])}..{f2(dci[1])} | {f2(gci[0])}..{f2(gci[1])} | "
          f"{f2(dr[0])}..{f2(dr[1])} | {f2(db[0])}..{f2(db[1])} | {f2(dm[0])}..{f2(dm[1])} |")
    A("")
    A("## Multiplicity and gates")
    A(f"- Tests in BH/Holm family: {len(tests)}; BH q<=0.05: {result['verdict']['n_bh_le_005']}; Holm q<=0.05: {result['verdict']['n_holm_le_005']}; min BH q={result['verdict']['min_bh_q']}; min Holm q={result['verdict']['min_holm_q']}.")
    A(f"- EDGE gate: {edge_gate}; cells: {edge_cells}")
    A(f"- DEPLOYABLE FIX gate: {fix_gate}; cells: {fix_cells}")
    if va_meta:
        A("- Train/test sizes and thresholds per sport/pool/fold are in JSON `va_fold_meta`.")
    A("")
    A("## Verdict")
    A(f"**{verdict}**")
    A("")
    A("## Limitations")
    for x in result["limitations"]:
        A(f"- {x}")
    OUT_MD.write_text("\n".join(L) + "\n")
    log(f"wrote {OUT_MD}")

    # 5-line summary appended to MASTER_FINDINGS.md
    # headline pooled + each sport F1/F2 kept ROI and dBrier (date CI)
    hl = {}
    for r in headline_records:
        hl[(r["sport"], r["pool"], r["fold"])] = r

    def summarize(tag, pool):
        parts = []
        for f in ("F1", "F2"):
            r = hl.get((tag, pool, f))
            if r is None:
                parts.append(f"{f} n/a")
                continue
            dci = r.get("kept_roi_taker_date_ci95_pct") or [None, None]
            parts.append(
                f"{f} keptROI={r['kept_roi_taker_date_ci95_pct'][0] if r['kept_roi_taker_date_ci95_pct'][0] is not None else float('nan'):+.2f}%"
                f" (CI {dci[0]:+.2f}..{dci[1]:+.2f}%), n={r['n_kept']}")
        return "; ".join(parts)

    # Choose most informative line: NBA and POOLED at pool 0.80
    lines = []
    lines.append(f"## FBQ-197 - Cross-book dispersion x Venn-Abers width abstention gate (2026-12-21)")
    lines.append("1. **OOS metric:** pool p>=0.80 headline gate V_BOTH_Q80 kept taker ROI: "
                 f"NBA {summarize('NBA', 0.80)}; NHL {summarize('NHL', 0.80)}; NFL {summarize('NFL', 0.80)}; "
                 f"POOLED {summarize('POOLED', 0.80)}.")
    lines.append("2. **95% CI / multiplicity:** date- and gid-clustered B=1000 CIs; "
                 f"{len(tests)} tests, BH q<=0.05={result['verdict']['n_bh_le_005']}, Holm q<=0.05={result['verdict']['n_holm_le_005']}, min BH q={result['verdict']['min_bh_q']}.")
    lines.append("3. **Mechanism:** cross-book dispersion (std_p/range_p/n_books) from odds_hist main-line book quotes attached to alt-rung legs; Venn-Abers IVAP width fitted strictly on train seasons identifies overconfident high-prob legs; abstaining on high dispersion x width is compared kept vs dropped on Brier, realized markout (hit-ask), and exact-fee ROI.")
    lines.append(f"4. **Verdict:** **{verdict}**; EDGE gate={edge_gate}, DEPLOYABLE FIX gate={fix_gate}; edge_cells={edge_cells}, fix_cells={fix_cells}.")
    lines.append("5. **Artifacts:** `fbq197_dispersion_venn_abers_abstention.py`, `.json`, `.md`; no predictions dumps retained; cross-book dispersion is main-line per player-market and historical asks are proxy prices.")
    summary = "\n".join(lines) + "\n"
    with open(MASTER, "a") as fh:
        fh.write("\n" + summary)
    log("appended 5-line summary to MASTER_FINDINGS.md")

    print("VERDICT:", verdict, "EDGE:", edge_gate, "FIX:", fix_gate, flush=True)


if __name__ == "__main__":
    main()
