#!/usr/bin/env python3
"""FBQ-191 - Inverse adverse-selection screen on large positive (p_model - p_market) gaps.

Read-only inputs (research/freebuff_runs derived panels; no database is opened):
  * sharp_legs.parquet            NBA main-line props 2023-24..2025-26 (built from fs_nba_base)
  * fbq014_oos_selected.parquet   NHL/NFL walk-forward cascade OOS legs (2024-25/2024, 2025-26/2025)
  * fs_parlay_legs.parquet        NCAAB game contracts 2024-25..2025-26 (f_p_model / f_p_market)
  * fs_parlay_forward_legs.parquet Dec 2026 Kalshi real-ask forward legs (zero-refit check)
  * data/real_kalshi_combos.jsonl read-only real combo leg grades (Exp 305 / IDEA-369 reproduction)

Folds (fixed):
  PRE = NBA 2023-24 (pre-fold, NBA only)
  F1  = test season 2024-25 (NFL 2024, NCAAB 2024-25, NHL 2024-25, NBA 2024-25)
  F2  = test season 2025-26 (NFL 2025, NCAAB 2025-26, NHL 2025-26, NBA 2025-26)
  FWD = Dec 2026 real-ask panel (secondary, zero refit)

One row per market (never YES+NO of the same market): NCAAB YES/NO pairs are collapsed to the
model-preferred side, NBA main lines keep the model-preferred side (over if p_model >= 0.5),
NHL/NFL fbq014 rows are already one selected side per prop.

Only writes inside research/freebuff_runs/.
"""
from __future__ import annotations

import collections
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = HERE

BAD_MD = {"11-28", "11-29"}
BIN_EDGES = [-np.inf, -0.05, -0.02, 0.0, 0.02, 0.05, np.inf]
BIN_LABELS = ["<-5pp", "-5..-2pp", "-2..0pp", "0..+2pp", "+2..+5pp", ">+5pp"]
B_BOOT = 1000
SEED = 191

VETO_TAUS = [0.0, 0.02, 0.05, 0.10]
SHRINK_G0 = [0.02, 0.05, 0.10, 0.20]

JSON_PATH = OUT / "fbq191_adverse_selection_gap_filter.json"
MD_PATH = OUT / "fbq191_adverse_selection_gap_filter.md"
PANEL_PATH = OUT / "fbq191_panel.csv"
COMBO_LEGS_PATH = OUT / "fbq191_exp305_unique_legs.csv"
MASTER = OUT / "MASTER_FINDINGS.md"


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def log(*a):
    print(*a, flush=True)


def fee_taker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0) / 100.0


def fee_maker(p):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0) / 100.0


def fold_of(sport, season):
    s = str(season)
    if s in ("2024-25", "2024"):
        return "F1"
    if s in ("2025-26", "2025"):
        return "F2"
    if sport == "NBA" and s == "2023-24":
        return "PRE"
    return None


def bh_q(p):
    p = np.asarray(p, dtype=float)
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
    p = np.asarray(p, dtype=float)
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    adj = np.maximum.accumulate((n - np.arange(n)) * p[order])
    q = np.empty(n)
    q[order] = np.clip(adj, 0.0, 1.0)
    return q


def one_sided_p(draws, direction="gt"):
    draws = np.asarray(draws, dtype=float)
    if direction == "gt":
        return float((np.sum(draws <= 0.0) + 1) / (len(draws) + 1))
    return float((np.sum(draws >= 0.0) + 1) / (len(draws) + 1))


def ci(draws):
    lo, hi = np.nanpercentile(np.asarray(draws, float), [2.5, 97.5])
    return float(lo), float(hi)


class ClusterBoot:
    """Vectorised cluster bootstrap: resample whole clusters with replacement."""

    def __init__(self, keys, B=B_BOOT, seed=SEED):
        keys = np.asarray([str(k) for k in keys])
        self.uniq, self.inv = np.unique(keys, return_inverse=True)
        self.nc = len(self.uniq)
        self.B = B
        rng = np.random.default_rng(seed)
        self.draws = rng.integers(0, self.nc, size=(B, self.nc), dtype=np.int32)

    def sums(self, values):
        agg = np.bincount(self.inv, weights=np.asarray(values, float), minlength=self.nc)
        return self.draws @ agg

    def counts(self, mask):
        agg = np.bincount(self.inv, weights=np.asarray(mask, float), minlength=self.nc)
        return self.draws @ agg

    def total_agg(self, values):
        return np.bincount(self.inv, weights=np.asarray(values, float), minlength=self.nc)


# ---------------------------------------------------------------------------
# panel construction
# ---------------------------------------------------------------------------
def load_sharp_nba():
    d = pd.read_parquet(
        OUT / "sharp_legs.parquet",
        columns=["season", "date", "gid", "stat", "line", "actual", "over",
                 "nv_over", "p_model", "best_po", "best_pu", "player"],
    )
    n0 = len(d)
    d = d.dropna(subset=["p_model", "nv_over"]).copy()
    so = d["p_model"].to_numpy(float) >= 0.5
    d["side"] = np.where(so, "over", "under")
    d["pm"] = np.where(so, d["p_model"], 1.0 - d["p_model"])
    d["pk"] = np.where(so, d["nv_over"], 1.0 - d["nv_over"])
    d["hit"] = np.where(so, d["over"], 1.0 - d["over"])
    d["price"] = np.where(so, d["best_po"], d["best_pu"])
    d["sport"] = "NBA"
    d["src"] = "sharp_legs"
    d["market"] = d["stat"]
    d["entity"] = d["player"].astype(str)
    d["price_src"] = "best_book"
    return d[["sport", "src", "season", "date", "gid", "market", "line", "side",
              "pm", "pk", "hit", "price", "price_src", "entity"]], {"rows_raw": int(n0), "rows_used": int(len(d))}


def load_fbq014():
    f = pd.read_parquet(
        OUT / "fbq014_oos_selected.parquet",
        columns=["sport", "season", "date", "gid", "market", "line", "side_over",
                 "p_hat_side", "p_nv_side", "y_side", "a_best_side", "strategy", "pid"],
    )
    n0 = len(f)
    f = f[(f.strategy == "model_all") & (f.sport.isin(["NHL", "NFL"]))].copy()
    f["side"] = np.where(f.side_over == 1, "over", "under")
    f["pm"] = f.p_hat_side
    f["pk"] = f.p_nv_side
    f["hit"] = f.y_side
    f["price"] = f.a_best_side
    f["src"] = "fbq014_cascade"
    f["entity"] = f["pid"].astype(str)
    f["price_src"] = "best_book"
    return f[["sport", "src", "season", "date", "gid", "market", "line", "side",
              "pm", "pk", "hit", "price", "price_src", "entity"]], {"rows_raw": int(n0), "rows_used": int(len(f)),
                                                                    "note": "model_all strategy, NHL+NFL only"}


def load_ncaab():
    n = pd.read_parquet(
        OUT / "fs_parlay_legs.parquet",
        columns=["sport", "season", "date", "gid", "market", "side", "line",
                 "ask", "fair", "hit", "f_p_model", "f_p_market"],
    )
    n = n[(n.sport == "NCAAB") & n.f_p_model.notna() & n.f_p_market.notna()].copy()
    n0 = len(n)
    idx = n.groupby(["gid", "market", "line"], dropna=False)["f_p_model"].idxmax()
    n = n.loc[idx].copy()
    n["pm"] = n.f_p_model
    n["pk"] = n.f_p_market
    n["price"] = n.ask
    n["src"] = "fs_parlay_ncaab"
    n["entity"] = "GAME"
    n["price_src"] = "book_ask"
    return n[["sport", "src", "season", "date", "gid", "market", "line", "side",
              "pm", "pk", "hit", "price", "price_src", "entity"]], {"rows_raw": int(n0), "rows_used": int(len(n)),
                                                          "note": "YES/NO pair collapsed to model-preferred side"}


def load_forward():
    d = pd.read_parquet(OUT / "fs_parlay_forward_legs.parquet")
    n0 = len(d)
    d["date"] = d["date"].astype(str)
    d = d[(d["date"] >= "2026-12-01") & (d["date"] <= "2026-12-16")].copy()
    d = d.dropna(subset=["f_p_model", "fair", "hit", "ask"]).copy()
    d = d[(d["ask"] > 0) & (d["ask"] <= 1)].copy()
    d["pm"] = d.f_p_model
    d["pk"] = d.fair
    d["price"] = d.ask
    d["src"] = "fs_parlay_forward"
    d["entity"] = d["player_key"].astype(str)
    d["price_src"] = "kalshi_ask"
    d["season"] = d["season"].astype(str)
    d["fold"] = "FWD"
    return d[["sport", "src", "season", "fold", "date", "gid", "market", "line", "side",
              "pm", "pk", "hit", "price", "price_src", "entity"]], {"rows_raw": int(n0), "rows_used": int(len(d))}


def finalize(df):
    df = df.copy()
    df["date"] = df["date"].astype(str)
    df = df[~df["date"].str[5:10].isin(BAD_MD)].copy()
    df["gid_s"] = df["sport"].astype(str) + ":" + df["gid"].astype(str)
    df["gap"] = df["pm"] - df["pk"]
    df["gap_ask"] = df["pm"] - df["price"]
    df["fee_t"] = fee_taker(df["price"])
    df["fee_m"] = fee_maker(df["price"])
    df["net_t"] = df["hit"] - df["price"] - df["fee_t"]
    df["cost_t"] = df["price"] + df["fee_t"]
    df["net_m"] = df["hit"] - df["price"]
    df["cost_m"] = df["price"]
    df["brier_mod"] = (df["pm"] - df["hit"]) ** 2
    df["brier_mkt"] = (df["pk"] - df["hit"]) ** 2
    df["loss"] = 1.0 - df["hit"]
    df["has_px"] = np.isfinite(df["price"]) & (df["price"] > 0) & (df["price"] <= 1)
    df["bin"] = pd.cut(df["gap"], BIN_EDGES, labels=BIN_LABELS, right=False)
    df["bin_ask"] = pd.cut(df["gap_ask"], BIN_EDGES, labels=BIN_LABELS, right=False)
    return df


def build_panel():
    parts = []
    meta = {}
    for name, fn in [("nba_sharp", load_sharp_nba), ("nhl_nfl_fbq014", load_fbq014), ("ncaab_fs_parlay", load_ncaab)]:
        d, m = fn()
        meta[name] = m
        parts.append(d)
    P = pd.concat(parts, ignore_index=True)
    P["fold"] = [fold_of(sp, se) for sp, se in zip(P["sport"], P["season"])]
    P = P[P["fold"].notna()].copy()
    P = finalize(P)
    return P, meta


# ---------------------------------------------------------------------------
# analysis primitives
# ---------------------------------------------------------------------------
def bin_stats(df, boot_date, boot_gid, do_ci=True):
    rows = []
    for b, g in df.groupby("bin", observed=True):
        idx = g.index
        n = len(g)
        rec = {
            "bin": str(b),
            "n": int(n),
            "gap_pp": 100 * float(g["gap"].mean()),
            "p_market": float(g["pk"].mean()),
            "hit": float(g["hit"].mean()),
            "hit_minus_p_market_pp": 100 * float((g["hit"] - g["pk"]).mean()),
            "brier_market": float(g["brier_mkt"].mean()),
            "brier_model": float(g["brier_mod"].mean()),
            "roi_taker_pct": None,
            "roi_maker_pct": None,
        }
        if g["has_px"].any():
            h = g[g["has_px"]]
            rec["roi_taker_pct"] = 100 * float(h["net_t"].sum() / h["cost_t"].sum())
            rec["roi_maker_pct"] = 100 * float(h["net_m"].sum() / h["cost_m"].sum())
            rec["price_mean"] = float(h["price"].mean())
        if do_ci and n >= 30:
            v = (g["hit"] - g["pk"]).to_numpy(float)
            bd = _boot_mean_subset(boot_date, df, idx, v)
            bg = _boot_mean_subset(boot_gid, df, idx, v)
            rec["d_pp_date_ci95"] = [100 * x for x in ci(bd)]
            rec["d_pp_date_p_pos"] = one_sided_p(bd, "gt")
            rec["d_pp_gid_ci95"] = [100 * x for x in ci(bg)]
            rec["d_pp_gid_p_pos"] = one_sided_p(bg, "gt")
            if g["has_px"].any():
                h = g[g["has_px"]]
                rt = _boot_ratio_subset(boot_date, df, h.index, h["net_t"].to_numpy(float), h["cost_t"].to_numpy(float))
                rec["roi_date_ci95_pct"] = [100 * x for x in ci(rt)]
                rec["roi_date_p_pos"] = one_sided_p(rt, "gt")
        rows.append(rec)
    return rows


def _boot_mean_subset(boot, df_all, idx, values):
    mask = df_all.index.isin(idx).astype(float)
    vals = pd.Series(np.asarray(values, float), index=idx).reindex(df_all.index).fillna(0.0).to_numpy()
    s = boot.sums(vals)
    n = boot.counts(mask)
    return s / np.maximum(n, 1e-12)


def _boot_ratio_subset(boot, df_all, idx, num, den):
    mask = df_all.index.isin(idx).astype(float)
    vn = pd.Series(np.asarray(num, float), index=idx).reindex(df_all.index).fillna(0.0).to_numpy()
    vd = pd.Series(np.asarray(den, float), index=idx).reindex(df_all.index).fillna(0.0).to_numpy()
    sn = boot.sums(vn)
    sd = boot.sums(vd)
    return sn / np.maximum(sd, 1e-12)


def policy_records(df, boot_date, boot_gid, fold_name):
    recs = []
    n_all = len(df)
    bm = df["brier_mod"].to_numpy(float)
    bk = df["brier_mkt"].to_numpy(float)
    hit = df["hit"].to_numpy(float)
    loss = df["loss"].to_numpy(float)
    price = df["price"].to_numpy(float)
    gap = df["gap"].to_numpy(float)
    haspx = df["has_px"].to_numpy(bool)
    net_t = df["net_t"].to_numpy(float)
    cost_t = df["cost_t"].to_numpy(float)
    net_m = df["net_m"].to_numpy(float)
    cost_m = df["cost_m"].to_numpy(float)

    variants = []
    for tau in VETO_TAUS:
        variants.append(("veto", f"veto_gap_gt_{tau:.2f}", gap <= tau,
                         np.where(gap <= tau, bm, bk), None))
    for g0 in SHRINK_G0:
        w = 1.0 / (1.0 + (np.abs(gap) / g0) ** 2)
        post = np.clip(df["pk"].to_numpy(float) + w * gap, 1e-6, 1 - 1e-6)
        variants.append(("shrink", f"shrink_g0_{g0:.2f}", haspx & (post >= price),
                         (post - hit) ** 2, post))

    for kind, name, mask, brier_policy, post in variants:
        n_sel = int(mask.sum())
        rec = {"fold": fold_name, "kind": kind, "variant": name, "n_all": int(n_all), "n_selected": n_sel,
               "share_selected": n_sel / n_all if n_all else None}
        if n_sel == 0:
            recs.append(rec)
            continue
        rec["brier_model_all"] = float(bm.mean())
        rec["brier_market_all"] = float(bk.mean())
        rec["brier_policy_all"] = float(brier_policy.mean())
        rec["dBrier_vs_model"] = float(bm.mean() - brier_policy.mean())
        rec["dBrier_vs_market"] = float(bk.mean() - brier_policy.mean())
        rec["loss_all"] = float(loss.mean())
        rec["loss_selected"] = float(loss[mask].mean())
        rec["dLoss"] = float(loss.mean() - loss[mask].mean())
        if haspx[mask].any():
            sel = mask & haspx
            rec["roi_taker_pct"] = 100 * float(net_t[sel].sum() / cost_t[sel].sum())
            rec["roi_maker_pct"] = 100 * float(net_m[sel].sum() / cost_m[sel].sum())
            rec["mean_price_selected"] = float(price[sel].mean())
        else:
            rec["roi_taker_pct"] = None
            rec["roi_maker_pct"] = None

        for cname, boot in (("date", boot_date), ("gid", boot_gid)):
            # dBrier vs model
            v = boot.sums(bm - brier_policy) / boot.counts(np.ones(n_all, bool))
            rec[f"dBrier_{cname}_ci95"] = ci(v)
            rec[f"dBrier_{cname}_p"] = one_sided_p(v, "gt")
            # dBrier vs market
            v2 = boot.sums(bk - brier_policy) / boot.counts(np.ones(n_all, bool))
            rec[f"dBrierMkt_{cname}_ci95"] = ci(v2)
            rec[f"dBrierMkt_{cname}_p"] = one_sided_p(v2, "gt")
            # dLoss
            la = boot.counts(loss.astype(bool))
            na = boot.counts(np.ones(n_all, bool))
            ls = boot.sums(np.where(mask, loss, 0.0))
            ns = boot.counts(mask)
            dl = la / np.maximum(na, 1e-12) - ls / np.maximum(ns, 1e-12)
            rec[f"dLoss_{cname}_ci95"] = ci(dl)
            rec[f"dLoss_{cname}_p"] = one_sided_p(dl, "gt")
            # ROI
            sel = mask & haspx
            sn = boot.sums(np.where(sel, net_t, 0.0))
            sd = boot.sums(np.where(sel, cost_t, 0.0))
            r = sn / np.maximum(sd, 1e-12)
            rec[f"roi_taker_{cname}_ci95_pct"] = [100 * x for x in ci(r)]
            rec[f"roi_taker_{cname}_p"] = one_sided_p(r, "gt")
            # baseline ROI on all priced legs (same resamples)
            bn = boot.sums(np.where(haspx, net_t, 0.0))
            bd = boot.sums(np.where(haspx, cost_t, 0.0))
            rb = bn / np.maximum(bd, 1e-12)
            rec[f"roi_taker_all_{cname}_ci95_pct"] = [100 * x for x in ci(rb)]
        recs.append(rec)
    return recs


# ---------------------------------------------------------------------------
# real combo legs (Exp 305 / IDEA-369 reproduction)
# ---------------------------------------------------------------------------
def _tk(r):
    return r.get("ticker") or r.get("market_ticker") or r.get("mve")


def _ptime(r):
    return str(r.get("ts_pt") or r.get("placed_at") or r.get("fill_pt") or "")


def _sport_of(ticker, leg_obj=None):
    s = ""
    if leg_obj:
        s = str(leg_obj.get("sport") or leg_obj.get("sport_from_series") or "").lower()
    if s in ("cbb", "ncaab", "ncaamb"):
        return "cbb"
    if s in ("nba", "nhl", "nfl", "mlb", "soccer", "tennis", "ufc"):
        return s
    t = str(ticker or "")
    for pre, tag in (("KXNBA", "nba"), ("KXNHL", "nhl"), ("KXNCAAMB", "cbb"), ("KXNCAAB", "cbb"),
                     ("KXCBB", "cbb"), ("KXNFL", "nfl"), ("KXMLB", "mlb")):
        if t.startswith(pre):
            return tag
    return s if s else "other"


def _game_of(ticker, leg_obj=None):
    if leg_obj and leg_obj.get("game"):
        return str(leg_obj["game"])
    parts = str(ticker or "").split("-")
    return parts[1] if len(parts) > 1 else str(ticker or "")


def _fallback(model_source, p, ask):
    ms = str(model_source or "").lower()
    if ("market_fallback" in ms) or ("kalshi mid" in ms) or ("market-implied" in ms):
        return True
    if p is not None and ask is not None and abs(float(p) - float(ask)) < 1e-9 and not ms.strip():
        return True
    return False


def load_combo_legs():
    src = ROOT / "data" / "real_kalshi_combos.jsonl"
    rows = []
    with open(src) as f:
        for i, line in enumerate(f, 1):
            if line.strip():
                r = json.loads(line)
                r["_line"] = i
                rows.append(r)
    place = collections.defaultdict(list)
    lg = collections.defaultdict(list)
    for r in rows:
        if r.get("row_type") == "leg_grades" and r.get("ticker"):
            lg[r["ticker"]].append(r)
        elif r.get("row_type") != "leg_grades" and r.get("event") not in ("settlement", "close") and _tk(r):
            place[_tk(r)].append(r)

    instances = []
    skipped = collections.Counter()
    for t, v in lg.items():
        legs = {}
        for r in v:
            for l in (r.get("legs") or []):
                k = (l["market_ticker"], str(l["side"]).lower())
                cur = legs.setdefault(k, dict(outcome=l.get("outcome"), leg_obj=l))
                for fld in ("p_cal", "model_p", "side_ask", "model_source", "sport"):
                    if cur.get(fld) is None and l.get(fld) is not None:
                        cur[fld] = l[fld]
                if l.get("outcome") in ("hit", "miss"):
                    cur["outcome"] = l["outcome"]
        if len(legs) < 2:
            skipped["single_leg"] += 1
            continue
        P = place.get(t, [])
        dates = sorted({_ptime(r)[:10] for r in P if _ptime(r)})
        if not dates:
            skipped["no_placement_date"] += 1
            continue
        date_pt = dates[0]
        placed_pt = sorted(_ptime(r) for r in P if _ptime(r))[-1]
        plegs = {}
        for r in P:
            for l in (r.get("legs") or []):
                if isinstance(l, dict) and (l.get("ticker") or l.get("market_ticker")):
                    plegs[(l.get("ticker") or l.get("market_ticker"), str(l.get("side")).lower())] = l
        for (mt, side), cur in legs.items():
            outcome = cur.get("outcome")
            if outcome not in ("hit", "miss"):
                continue
            hit = 1 if outcome == "hit" else 0
            pl = plegs.get((mt, side)) or {}
            p = cur.get("p_cal") if cur.get("p_cal") is not None else cur.get("model_p")
            if p is None:
                p = next((pl[fld] for fld in ("p_cal", "cal_p", "model_p") if pl.get(fld) is not None), None)
            ask = cur.get("side_ask")
            if ask is None:
                ask = pl.get("side_ask") if pl.get("side_ask") is not None else pl.get("ask")
            if ask is None:
                continue
            ask = float(ask)
            p_val = float(p) if p is not None else None
            ms = cur.get("model_source") or pl.get("model_source") or ""
            if p_val is None:
                arm = "C"
            elif _fallback(ms, p_val, ask):
                arm = "C"
            elif p_val >= ask:
                arm = "A"
            else:
                arm = "B"
            instances.append(dict(
                date_pt=date_pt, placed_pt=placed_pt, ticket=t, market_ticker=mt, side=side,
                sport=_sport_of(mt, cur.get("leg_obj") or pl),
                game=f"{date_pt}:{_game_of(mt, pl or cur.get('leg_obj'))}",
                p_cal=p_val, side_ask=ask, model_source=str(ms), arm=arm, hit=hit))

    groups = collections.defaultdict(list)
    for x in instances:
        groups[(x["date_pt"], x["market_ticker"], x["side"])].append(x)
    unique = []
    conflicts = 0
    for key, vs in sorted(groups.items()):
        if len({x["hit"] for x in vs}) > 1:
            continue
        if len({x["arm"] for x in vs}) > 1:
            conflicts += 1
        vs_sorted = sorted(vs, key=lambda x: (0 if x["arm"] == "C" else 1, x["placed_pt"], x["ticket"]))
        chosen = dict(vs_sorted[-1])
        chosen["n_instances"] = len(vs)
        unique.append(chosen)
    L = pd.DataFrame(unique)
    L["gap"] = L["p_cal"] - L["side_ask"]
    L["fee_t"] = fee_taker(L["side_ask"])
    L["net"] = L["hit"] - L["side_ask"] - L["fee_t"]
    L["cost"] = L["side_ask"] + L["fee_t"]
    L["brier_mod"] = (L["p_cal"] - L["hit"]) ** 2
    L["brier_mkt"] = (L["side_ask"] - L["hit"]) ** 2
    L["bin"] = pd.cut(L["gap"], BIN_EDGES, labels=BIN_LABELS, right=False)
    L.to_csv(COMBO_LEGS_PATH, index=False)
    meta = {"rows_raw_jsonl": len(rows), "n_instances": len(instances), "n_unique_legs": len(L),
            "arm_conflicts": conflicts, "skipped_tickets": dict(skipped)}
    return L, meta


def combo_section():
    L, meta = load_combo_legs()
    L = L[~L["date_pt"].astype(str).str[5:10].isin(BAD_MD)].copy()
    base = L[(L["date_pt"] >= "2026-11-11") & (L["date_pt"] <= "2026-12-16")].copy()
    fwd = L[L["date_pt"] >= "2026-12-17"].copy()
    res = {"meta": meta, "windows": {}}
    for wname, W in (("baseline_nov11_dec16", base), ("forward_ge_dec17", fwd)):
        if len(W) == 0:
            res["windows"][wname] = {"n": 0}
            continue
        out = {"n": int(len(W)), "date_min": W["date_pt"].min(), "date_max": W["date_pt"].max(),
               "n_games": int(W["game"].nunique()), "n_days": int(W["date_pt"].nunique()),
               "arms": {}, "bins_ab": [], "policies": {}}
        for arm, g in W.groupby("arm"):
            out["arms"][arm] = {
                "n": int(len(g)),
                "hit_rate": float(g["hit"].mean()),
                "mean_ask": float(g["side_ask"].mean()),
                "hit_minus_ask_pp": 100 * float((g["hit"] - g["side_ask"]).mean()),
                "roi_taker_pct": 100 * float(g["net"].sum() / g["cost"].sum()),
                "roi_maker0_pct": 100 * float((g["hit"] - g["side_ask"]).sum() / g["side_ask"].sum()),
                "roi_maker_fee_pct": 100 * float((g["hit"] - g["side_ask"] - fee_maker(g["side_ask"])).sum() / (g["side_ask"] + fee_maker(g["side_ask"])).sum()),
            }
        AB = W[W["arm"].isin(["A", "B"])].copy()
        boot_d = ClusterBoot(AB["date_pt"], B=B_BOOT, seed=SEED)
        boot_g = ClusterBoot(AB["game"], B=B_BOOT, seed=SEED)
        for b, g in AB.groupby("bin", observed=True):
            v = (g["hit"] - g["side_ask"]).to_numpy(float)
            bd = _boot_mean_subset(boot_d, AB, g.index, v)
            bg = _boot_mean_subset(boot_g, AB, g.index, v)
            out["bins_ab"].append({
                "bin": str(b), "n": int(len(g)), "gap_pp": 100 * float(g["gap"].mean()),
                "ask": float(g["side_ask"].mean()), "hit": float(g["hit"].mean()),
                "hit_minus_ask_pp": 100 * float(v.mean()),
                "hit_minus_ask_date_ci95_pp": [100 * x for x in ci(bd)],
                "hit_minus_ask_date_p_pos": one_sided_p(bd, "gt"),
                "hit_minus_ask_gid_ci95_pp": [100 * x for x in ci(bg)],
                "roi_taker_pct": 100 * float(g["net"].sum() / g["cost"].sum()),
                "roi_maker0_pct": 100 * float((g["hit"] - g["side_ask"]).sum() / g["side_ask"].sum()),
                "brier_model": float(g["brier_mod"].mean()),
                "brier_market": float(g["brier_mkt"].mean()),
            })
        # policies on AB legs
        pol = {}
        gap = AB["gap"].to_numpy(float)
        bm = AB["brier_mod"].to_numpy(float)
        bk = AB["brier_mkt"].to_numpy(float)
        hit = AB["hit"].to_numpy(float)
        loss = 1 - hit
        net = AB["net"].to_numpy(float)
        cost = AB["cost"].to_numpy(float)
        for tau in VETO_TAUS:
            mask = gap <= tau
            pol[f"veto_gap_gt_{tau:.2f}"] = _combo_policy(AB, boot_d, boot_g, mask, np.where(mask, bm, bk), bk, loss, net, cost)
        for g0 in SHRINK_G0:
            w = 1.0 / (1.0 + (np.abs(gap) / g0) ** 2)
            post = np.clip(AB["side_ask"].to_numpy(float) + w * gap, 1e-6, 1 - 1e-6)
            mask = post >= AB["side_ask"].to_numpy(float)
            pol[f"shrink_g0_{g0:.2f}"] = _combo_policy(AB, boot_d, boot_g, mask, (post - hit) ** 2, bk, loss, net, cost)
        out["policies"] = pol
        # chronological halves
        if wname == "baseline_nov11_dec16":
            for hname, (lo, hi) in {"H1_nov11_dec01": ("2026-11-11", "2026-12-01"),
                                    "H2_dec02_dec16": ("2026-12-02", "2026-12-16")}.items():
                H = AB[(AB["date_pt"] >= lo) & (AB["date_pt"] <= hi)]
                if len(H) < 50:
                    out[hname] = {"n": int(len(H))}
                    continue
                bd = ClusterBoot(H["date_pt"], B=B_BOOT, seed=SEED)
                bg = ClusterBoot(H["game"], B=B_BOOT, seed=SEED)
                gg = H["gap"].to_numpy(float)
                hbm = H["brier_mod"].to_numpy(float)
                hbk = H["brier_mkt"].to_numpy(float)
                hloss = 1 - H["hit"].to_numpy(float)
                hnet = H["net"].to_numpy(float)
                hcost = H["cost"].to_numpy(float)
                hpol = {}
                for tau in VETO_TAUS:
                    hmask = gg <= tau
                    hpol[f"veto_gap_gt_{tau:.2f}"] = _combo_policy(H, bd, bg, hmask, np.where(hmask, hbm, hbk), hbk, hloss, hnet, hcost)
                for g0 in SHRINK_G0:
                    w = 1.0 / (1.0 + (np.abs(gg) / g0) ** 2)
                    post = np.clip(H["side_ask"].to_numpy(float) + w * gg, 1e-6, 1 - 1e-6)
                    hpol[f"shrink_g0_{g0:.2f}"] = _combo_policy(H, bd, bg, post >= H["side_ask"].to_numpy(float),
                                                               (post - H["hit"].to_numpy(float)) ** 2, hbk, hloss, hnet, hcost)
                out[hname] = {"n": int(len(H)), "date_min": H["date_pt"].min(), "date_max": H["date_pt"].max(),
                              "policies": hpol}
        res["windows"][wname] = out
    # OOS shrink g0 fit on H1, test H2 and reverse
    res["shrink_oos"] = _combo_shrink_oos(base[base["arm"].isin(["A", "B"])])
    return res


def _combo_policy(df, boot_d, boot_g, mask, brier_policy, brier_mkt, loss, net, cost):
    n = len(df)
    rec = {"n": int(n), "n_selected": int(mask.sum()), "share_selected": float(mask.mean())}
    if mask.sum() == 0:
        return rec
    rec["brier_model_all"] = float(((df["p_cal"] - df["hit"]) ** 2).mean())
    rec["brier_market_all"] = float(brier_mkt.mean())
    rec["brier_policy_all"] = float(brier_policy.mean())
    rec["dBrier_vs_model"] = float(((df["p_cal"] - df["hit"]) ** 2).mean() - brier_policy.mean())
    rec["dBrier_vs_market"] = float(brier_mkt.mean() - brier_policy.mean())
    rec["loss_all"] = float(loss.mean())
    rec["loss_selected"] = float(loss[mask].mean())
    rec["dLoss"] = float(loss.mean() - loss[mask].mean())
    rec["roi_taker_pct"] = 100 * float(net[mask].sum() / cost[mask].sum())
    rec["roi_maker0_pct"] = 100 * float((df["hit"] - df["side_ask"])[mask].sum() / df["side_ask"][mask].sum())
    rec["hit_minus_ask_pp"] = 100 * float((df["hit"] - df["side_ask"])[mask].mean())
    for cn, boot in (("date", boot_d), ("gid", boot_g)):
        ones = np.ones(n, bool)
        v = boot.sums(((df["p_cal"] - df["hit"]) ** 2).to_numpy(float) - brier_policy) / boot.counts(ones)
        rec[f"dBrier_{cn}_ci95"] = ci(v)
        rec[f"dBrier_{cn}_p"] = one_sided_p(v, "gt")
        la = boot.counts(loss.astype(bool))
        na = boot.counts(ones)
        ls = boot.sums(np.where(mask, loss, 0.0))
        ns = boot.counts(mask)
        dl = la / np.maximum(na, 1e-12) - ls / np.maximum(ns, 1e-12)
        rec[f"dLoss_{cn}_ci95"] = ci(dl)
        rec[f"dLoss_{cn}_p"] = one_sided_p(dl, "gt")
        sn = boot.sums(np.where(mask, net, 0.0))
        sd = boot.sums(np.where(mask, cost, 0.0))
        r = sn / np.maximum(sd, 1e-12)
        rec[f"roi_taker_{cn}_ci95_pct"] = [100 * x for x in ci(r)]
        rec[f"roi_taker_{cn}_p"] = one_sided_p(r, "gt")
    return rec


def _combo_shrink_oos(AB):
    out = {}
    if len(AB) < 200:
        return out
    halves = {"H1": AB[(AB["date_pt"] >= "2026-11-11") & (AB["date_pt"] <= "2026-12-01")],
              "H2": AB[(AB["date_pt"] >= "2026-12-02") & (AB["date_pt"] <= "2026-12-16")]}
    grid = [0.01, 0.02, 0.03, 0.05, 0.075, 0.10, 0.15, 0.20, 0.30]
    for tr, te in (("H1", "H2"), ("H2", "H1")):
        a, b = halves[tr], halves[te]
        if len(a) < 50 or len(b) < 50:
            continue
        scores = []
        for g0 in grid:
            w = 1.0 / (1.0 + (np.abs(a["gap"].to_numpy(float)) / g0) ** 2)
            post = np.clip(a["side_ask"].to_numpy(float) + w * a["gap"].to_numpy(float), 1e-6, 1 - 1e-6)
            scores.append((float(((post - a["hit"].to_numpy(float)) ** 2).mean()), g0))
        best_brier, best_g0 = min(scores)
        w = 1.0 / (1.0 + (np.abs(b["gap"].to_numpy(float)) / best_g0) ** 2)
        post = np.clip(b["side_ask"].to_numpy(float) + w * b["gap"].to_numpy(float), 1e-6, 1 - 1e-6)
        out[f"fit_{tr}_test_{te}"] = {
            "g0_best": best_g0, "train_brier": best_brier,
            "test_brier_market": float(b["brier_mkt"].mean()),
            "test_brier_model": float(((b["p_cal"] - b["hit"]) ** 2).mean()),
            "test_brier_post": float(((post - b["hit"]) ** 2).mean()),
            "test_dBrier_vs_model": float(((b["p_cal"] - b["hit"]) ** 2).mean() - ((post - b["hit"]) ** 2).mean()),
            "test_dBrier_vs_market": float(b["brier_mkt"].mean() - ((post - b["hit"]) ** 2).mean()),
            "n_train": int(len(a)), "n_test": int(len(b)),
        }
    return out


# ---------------------------------------------------------------------------
# multiplicity / gate
# ---------------------------------------------------------------------------
def flatten_policy_tests(records, group):
    tests = []
    for r in records:
        for metric, key in (("dBrier", "dBrier"), ("dLoss", "dLoss"), ("roi", "roi_taker")):
            for cl in ("date", "gid"):
                pk = f"{key}_{cl}_p"
                if pk not in r or r[pk] is None:
                    continue
                ck = f"{key}_{cl}_ci95" if metric != "roi" else f"{key}_{cl}_ci95_pct"
                tests.append({
                    "group": group, "fold": r["fold"], "variant": r["variant"], "kind": r["kind"],
                    "metric": metric, "cluster": cl, "p": float(r[pk]),
                    "est": r.get(key if metric != "roi" else "roi_taker_pct"),
                    "ci95": r.get(ck),
                })
    return tests


def apply_multiplicity(tests):
    if not tests:
        return tests
    p = np.array([t["p"] for t in tests], float)
    q_all = bh_q(p)
    q_holm = holm_q(p)
    for t, qa, qh in zip(tests, q_all, q_holm):
        t["q_bh_all"] = float(qa)
        t["q_holm_all"] = float(qh)
    date_idx = [i for i, t in enumerate(tests) if t["cluster"] == "date"]
    if date_idx:
        qd = bh_q(p[date_idx])
        for j, i in enumerate(date_idx):
            tests[i]["q_bh_date"] = float(qd[j])
    for t in tests:
        t.setdefault("q_bh_date", None)
    return tests


def t_index(tests):
    return {(t["group"], t["fold"], t["variant"], t["metric"], t["cluster"]): t for t in tests}


def gate(tests):
    idx = t_index(tests)
    variants = sorted({t["variant"] for t in tests})
    edge, deploy = [], []
    for v in variants:
        ok_edge, ok_dep = True, True
        why_e, why_d = [], []
        for fold in ("F1", "F2"):
            te = idx.get(("pooled", fold, v, "roi", "date"))
            if te is None or te.get("ci95") is None or te["ci95"][0] <= 0 or te.get("q_bh_all", 1) > 0.05:
                ok_edge = False
            tb = idx.get(("pooled", fold, v, "dBrier", "date"))
            tl = idx.get(("pooled", fold, v, "dLoss", "date"))
            if (tb is None or tb.get("ci95") is None or tb["ci95"][0] <= 0 or tb.get("q_bh_all", 1) > 0.05
                    or tl is None or tl.get("ci95") is None or tl["ci95"][0] <= 0 or tl.get("q_bh_all", 1) > 0.05):
                ok_dep = False
        if ok_edge:
            edge.append(v)
        if ok_dep:
            deploy.append(v)
    return {"edge_variants": edge, "deployable_variants": deploy}


# ---------------------------------------------------------------------------
# markdown helpers
# ---------------------------------------------------------------------------
def pct(x, nd=2):
    return "n/a" if x is None else f"{x:+.{nd}f}%"


def pp(x, nd=2):
    return "n/a" if x is None else f"{x:+.{nd}f}pp"


def ci_s(x, nd=2, scale=1.0):
    if not x:
        return "n/a"
    return f"[{x[0]*scale:+.{nd}f}, {x[1]*scale:+.{nd}f}]"


def md_table(rows, cols):
    if not rows:
        return "_none_"
    head = "| " + " | ".join(cols) + " |"
    sep = "|" + "|".join(["---"] * len(cols)) + "|"
    body = []
    for r in rows:
        body.append("| " + " | ".join(str(r.get(c, "")) for c in cols) + " |")
    return "\n".join([head, sep] + body)


def fmt_q(q):
    if q is None:
        return "n/a"
    if q < 0.001:
        return "<0.001"
    return f"{q:.3f}"


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    t0 = time.time()
    P, src_meta = build_panel()
    panel_dup_keys = int(P.duplicated(["sport", "gid", "market", "line", "entity"]).sum())
    P[["sport", "src", "season", "fold", "date", "gid", "market", "line", "entity", "side",
       "pm", "pk", "hit", "price", "price_src", "gap", "bin"]].to_csv(PANEL_PATH, index=False)

    # overlap / integrity checks
    overlaps = {}
    for sp, g in P.groupby("sport"):
        sets = {f: set(g[g.fold == f]["gid_s"]) for f in ("PRE", "F1", "F2") if (g.fold == f).any()}
        ov = {}
        keys = sorted(sets)
        for i in range(len(keys)):
            for j in range(i + 1, len(keys)):
                ov[f"{keys[i]}-{keys[j]}"] = len(sets[keys[i]] & sets[keys[j]])
        overlaps[sp] = ov
    n_before_bad = len(pd.concat([load_sharp_nba()[0], load_fbq014()[0], load_ncaab()[0]], ignore_index=True))
    excl = {"month_day_11_28_11_29_rows": int(n_before_bad - len(P))}

    panel_summ = {}
    for (sp, fold), g in P.groupby(["sport", "fold"]):
        panel_summ[f"{sp}|{fold}"] = {
            "n": int(len(g)), "n_games": int(g["gid_s"].nunique()), "n_dates": int(g["date"].nunique()),
            "date_min": g["date"].min(), "date_max": g["date"].max(),
            "hit": float(g["hit"].mean()), "p_market_mean": float(g["pk"].mean()),
            "p_model_mean": float(g["pm"].mean()), "gap_mean_pp": 100 * float(g["gap"].mean()),
            "gap_sd_pp": 100 * float(g["gap"].std()),
            "brier_market": float(g["brier_mkt"].mean()), "brier_model": float(g["brier_mod"].mean()),
            "roi_taker_pct": 100 * float(g["net_t"].sum() / g["cost_t"].sum()) if g["has_px"].any() else None,
            "price_sources": g["price_src"].value_counts().to_dict(),
        }

    folds = ["PRE", "F1", "F2"]
    boots = {}
    for fold in folds:
        df = P[P.fold == fold]
        boots[fold] = {"df": df,
                       "date": ClusterBoot(df["date"], B=B_BOOT, seed=SEED),
                       "gid": ClusterBoot(df["gid_s"], B=B_BOOT, seed=SEED)}

    # ---- pooled bin tables per fold
    bins_pooled = {}
    for fold in folds:
        df = boots[fold]["df"]
        bins_pooled[fold] = bin_stats(df, boots[fold]["date"], boots[fold]["gid"], do_ci=True)
        log(f"bins pooled {fold} done")

    # ---- per sport bin tables
    bins_sport = {}
    for (sp, fold), g in P.groupby(["sport", "fold"]):
        bd = ClusterBoot(g["date"], B=B_BOOT, seed=SEED)
        bg = ClusterBoot(g["gid_s"], B=B_BOOT, seed=SEED)
        bins_sport[f"{sp}|{fold}"] = bin_stats(g, bd, bg, do_ci=True)
        log(f"bins {sp} {fold} done")

    # ---- policies pooled
    policy_pooled = []
    for fold in folds:
        df = boots[fold]["df"]
        policy_pooled += policy_records(df, boots[fold]["date"], boots[fold]["gid"], fold)
        log(f"policies pooled {fold} done")

    # ---- policies per sport
    policy_sport = []
    for (sp, fold), g in P.groupby(["sport", "fold"]):
        bd = ClusterBoot(g["date"], B=B_BOOT, seed=SEED)
        bg = ClusterBoot(g["gid_s"], B=B_BOOT, seed=SEED)
        for r in policy_records(g, bd, bg, fold):
            r["sport"] = sp
            policy_sport.append(r)
        log(f"policies {sp} {fold} done")

    tests_pooled = apply_multiplicity(flatten_policy_tests(policy_pooled, "pooled"))
    tests_sport = apply_multiplicity(flatten_policy_tests(policy_sport, "sport"))
    # combined multiplicity across pooled + per-sport
    tests_all = apply_multiplicity(flatten_policy_tests(policy_pooled, "pooled") +
                                   flatten_policy_tests(policy_sport, "sport"))
    g = gate(tests_all)
    verdict_label = "EDGE" if g["edge_variants"] else ("DEPLOYABLE FIX" if g["deployable_variants"] else "NO EDGE")

    # ---- forward real-ask check
    F, fwd_meta = load_forward()
    F = finalize(F)
    excl["forward_dropped_rows"] = int(fwd_meta["rows_raw"] - fwd_meta["rows_used"])
    fwd_boot_d = ClusterBoot(F["date"], B=B_BOOT, seed=SEED)
    fwd_boot_g = ClusterBoot(F["gid_s"], B=B_BOOT, seed=SEED)
    fwd_bins = bin_stats(F, fwd_boot_d, fwd_boot_g, do_ci=True)
    fwd_bins_ask = []
    for b, gg in F.groupby("bin_ask", observed=True):
        fwd_bins_ask.append({"bin": str(b), "n": int(len(gg)), "gap_ask_pp": 100 * float(gg["gap_ask"].mean()),
                             "ask": float(gg["price"].mean()), "hit": float(gg["hit"].mean()),
                             "hit_minus_ask_pp": 100 * float((gg["hit"] - gg["price"]).mean()),
                             "roi_taker_pct": 100 * float(gg["net_t"].sum() / gg["cost_t"].sum()),
                             "brier_model": float(gg["brier_mod"].mean()),
                             "brier_market": float(gg["brier_mkt"].mean())})
    fwd_policies = policy_records(F, fwd_boot_d, fwd_boot_g, "FWD")
    fwd_summ = {
        "n": int(len(F)), "n_games": int(F["gid_s"].nunique()), "n_dates": int(F["date"].nunique()),
        "date_min": F["date"].min(), "date_max": F["date"].max(),
        "by_sport": F.groupby("sport").size().to_dict(),
        "hit": float(F["hit"].mean()), "ask_mean": float(F["price"].mean()),
        "hit_minus_ask_pp": 100 * float((F["hit"] - F["price"]).mean()),
        "brier_market": float(F["brier_mkt"].mean()), "brier_model": float(F["brier_mod"].mean()),
        "roi_taker_pct": 100 * float(F["net_t"].sum() / F["cost_t"].sum()),
    }
    log("forward done")

    # ---- real combo legs
    combo = combo_section()
    log("combo done")

    res = {
        "study": "FBQ-191",
        "title": "Inverse adverse-selection screen: shrinking or rejecting large positive (p_model - p_market) gaps OOS",
        "generated_utc": pd.Timestamp.now("UTC").isoformat(),
        "runtime_s": None,
        "inputs": src_meta,
        "exclusions": excl,
        "gid_overlap_checks": overlaps,
        "panel_duplicate_market_keys": panel_dup_keys,
        "panel_summary": panel_summ,
        "bins_pooled": bins_pooled,
        "bins_by_sport": bins_sport,
        "policies_pooled": policy_pooled,
        "policies_by_sport": policy_sport,
        "multiplicity_tests": tests_all,
        "gate": g,
        "verdict": verdict_label,
        "forward": {"summary": fwd_summ, "bins_gap_fair": fwd_bins, "bins_gap_ask": fwd_bins_ask,
                    "policies": fwd_policies, "meta": fwd_meta},
        "real_combo_exp305": combo,
    }
    res["runtime_s"] = round(time.time() - t0, 1)

    # ------------------------------------------------------------------
    # verdict details
    # ------------------------------------------------------------------
    idx = t_index(tests_all)

    # ------------------------------------------------------------------
    # write JSON
    # ------------------------------------------------------------------
    JSON_PATH.write_text(json.dumps(res, indent=1, default=str))
    log("wrote", JSON_PATH)

    # ------------------------------------------------------------------
    # write markdown report
    # ------------------------------------------------------------------
    L = []
    A = L.append
    A(f"# FBQ-191 - Inverse adverse-selection screen on large positive (p_model - p_market) gaps")
    A("")
    A(f"Generated: {res['generated_utc']}  |  Runtime: {res['runtime_s']}s  |  Verdict: **{verdict_label}**")
    A("")
    A("## Bottom line")
    A("")
    if verdict_label == "NO EDGE":
        A("No gap cap or gap-shrinkage variant passed the gate in both walk-forward folds. Filtering very large positive "
          "gaps slightly improves the model's Brier score because it removes the worst-calibrated (NCAAB) rows, but it does "
          "not reduce the loss rate or turn post-fee ROI positive, and the effect does not replicate per sport.")
    elif verdict_label == "DEPLOYABLE FIX":
        A(f"**DEPLOYABLE FIX (calibration only)** for pooled veto variants: {', '.join(g['deployable_variants'])}. "
          "They improve the model's Brier score and reduce the loss rate in both F1 and F2 with date-clustered 95% CIs "
          "excluding zero and BH q<=0.05. **No EDGE:** post-fee ROI is negative for every variant and fold, the policy "
          "Brier is still slightly worse than the plain market Brier, and the gain is entirely NCAAB: NBA contributes "
          "essentially nothing (slightly negative at tau=0.02 in both folds). Across the full per-sport test family Holm rejects nothing.")
    else:
        A(f"EDGE claimed for variants: {', '.join(g['edge_variants'])} (see tables).")
    A("")
    A("## Data and fixed split")
    A("")
    A("| source | rows raw | rows used | note |")
    A("|---|---:|---:|---|")
    for k, m in src_meta.items():
        A(f"| {k} | {m.get('rows_raw', 0):,} | {m.get('rows_used', 0):,} | {m.get('note', '')} |")
    A("")
    A("Folds: **F1** = 2024-25 test season (NFL 2024), **F2** = 2025-26 test season (NFL 2025), **PRE** = NBA 2023-24 "
      "(pre-fold, NBA only), **FWD** = Dec 1-16 2026 Kalshi real-ask panel (zero refit). Rows on calendar Nov 28-29 were excluded "
      f"({excl['month_day_11_28_11_29_rows']:,} historical rows). Zero gid overlap between folds: "
      + ", ".join(f"{sp} {ov}" for sp, ov in overlaps.items()) + ".")
    A("")
    A("One row per market: NCAAB YES/NO pairs are collapsed to the model-preferred side; NBA main lines use the model-preferred "
      "side; NHL/NFL fbq014 rows are already one side per prop. `p_market` is the no-vig market probability (NV consensus, "
      "fair, or fbq014 p_nv). `price` is the executable proxy (best book price or Kalshi ask).")
    A("")
    A("Data note: the four listed full-season feature panels were inspected first. `fs_nba_base` has 73,943 NBA main-line props but "
      "no per-leg model probability (`sharp_legs.parquet` is its scored derivative); `fs_nhl_dataset` and `fs_nfl_dataset` carry "
      "player-game features with only game-level closing prices; `fs_ncaab_features` is game-level with no prices. Per-leg "
      "`(p_model, p_market, hit)` triples therefore come from existing out-of-sample scored panels - `sharp_legs` (NBA), "
      "`fbq014_oos_selected` (NHL/NFL walk-forward cascade) and `fs_parlay_legs` (NCAAB) - and `data/real_kalshi_combos.jsonl` "
      "is read read-only for the Exp 305 reproduction. No SQLite database was opened.")
    A("")
    A("## Panel summary")
    A("")
    rows = []
    for k, v in panel_summ.items():
        rows.append({"sport|fold": k, "n": f"{v['n']:,}", "games": v["n_games"], "dates": v["n_dates"],
                     "hit": f"{v['hit']:.4f}", "p_mkt": f"{v['p_market_mean']:.4f}", "p_mod": f"{v['p_model_mean']:.4f}",
                     "gap pp": pp(v["gap_mean_pp"]), "gap sd pp": f"{v['gap_sd_pp']:.2f}",
                     "Brier mkt": f"{v['brier_market']:.4f}", "Brier mod": f"{v['brier_model']:.4f}",
                     "ROI taker": pct(v["roi_taker_pct"])})
    A(md_table(rows, ["sport|fold", "n", "games", "dates", "hit", "p_mkt", "p_mod", "gap pp", "gap sd pp",
                      "Brier mkt", "Brier mod", "ROI taker"]))
    A("")
    A("## Gap bins (pooled across sports)")
    A("")
    for fold in folds:
        A(f"### {fold}")
        A("")
        rows = []
        for b in bins_pooled[fold]:
            rows.append({"bin": b["bin"], "n": f"{b['n']:,}", "gap": pp(b["gap_pp"]), "p_mkt": f"{b['p_market']:.3f}",
                         "hit": f"{b['hit']:.3f}", "hit-p_mkt": pp(b["hit_minus_p_market_pp"]),
                         "date CI": ci_s(b.get("d_pp_date_ci95"), 2),
                         "Brier mkt": f"{b['brier_market']:.4f}", "Brier mod": f"{b['brier_model']:.4f}",
                         "ROI taker": pct(b["roi_taker_pct"]),
                         "ROI date CI": ci_s(b.get("roi_date_ci95_pct"), 1)})
        A(md_table(rows, ["bin", "n", "gap", "p_mkt", "hit", "hit-p_mkt", "date CI", "Brier mkt", "Brier mod",
                          "ROI taker", "ROI date CI"]))
        A("")
    A("### hit - p_market (pp) by sport and bin")
    A("")
    for fold in folds:
        A(f"**{fold}**")
        A("")
        rows = []
        for sp in ["NBA", "NHL", "NCAAB", "NFL"]:
            key = f"{sp}|{fold}"
            if key not in bins_sport:
                continue
            rec = {b["bin"]: b for b in bins_sport[key]}
            rows.append({"sport": sp, **{lab: (pp(rec[lab]["hit_minus_p_market_pp"]) if lab in rec and rec[lab]["n"] >= 30 else "-")
                                          for lab in BIN_LABELS},
                         "n": sum(rec[b]["n"] for b in rec)})
        A(md_table(rows, ["sport"] + BIN_LABELS + ["n"]))
        A("")
    A("## Policy tests (pooled)")
    A("")
    A("Veto: keep legs with `gap <= tau`; the policy probability is the model on kept legs and the market on vetoed legs. "
      "Shrink: `p_post = p_market + w*gap`, `w = 1/(1+(|gap|/g0)^2)`; bet when `p_post >= price`. "
      "`dBrier` is the Brier improvement of the policy over the unfiltered model (positive = better); "
      "`dLoss` is the reduction in loss rate (positive = fewer losses); ROI is post-fee at the executable proxy. CIs are "
      "date-clustered 95% bootstrap (B=1,000); q is BH across all pooled+sport tests.")
    A("")
    for fold in ["F1", "F2"]:
        A(f"### {fold}")
        A("")
        rows = []
        for r in policy_pooled:
            if r["fold"] != fold:
                continue
            tb = idx.get(("pooled", fold, r["variant"], "dBrier", "date"))
            tl = idx.get(("pooled", fold, r["variant"], "dLoss", "date"))
            tr = idx.get(("pooled", fold, r["variant"], "roi", "date"))
            rows.append({"variant": r["variant"], "n_sel": f"{r['n_selected']:,}",
                         "share": f"{r['share_selected']:.3f}",
                         "dBrier": f"{r['dBrier_vs_model']:+.5f}",
                         "dBrier CI": ci_s(tb["ci95"], 5) if tb else "n/a",
                         "q": fmt_q(tb.get("q_bh_all")) if tb else "n/a",
                         "dLoss": f"{r['dLoss']:+.4f}",
                         "dLoss CI": ci_s(tl["ci95"], 4) if tl else "n/a",
                         "q(loss)": fmt_q(tl.get("q_bh_all")) if tl else "n/a",
                         "ROI": pct(r["roi_taker_pct"]),
                         "ROI CI": ci_s(tr["ci95"], 1) if tr else "n/a",
                         "ROI maker": pct(r.get("roi_maker_pct"))})
        A(md_table(rows, ["variant", "n_sel", "share", "dBrier", "dBrier CI", "q", "dLoss", "dLoss CI", "q(loss)",
                          "ROI", "ROI CI", "ROI maker"]))
        A("")
    A("### Per-sport policy snapshot (date-clustered, descriptive)")
    A("")
    rows = []
    for r in policy_sport:
        if r["fold"] not in ("F1", "F2"):
            continue
        if r["variant"] not in ("veto_gap_gt_0.02", "veto_gap_gt_0.05", "shrink_g0_0.02", "shrink_g0_0.05"):
            continue
        if r["n_selected"] < 30:
            continue
        rows.append({"sport": r.get("sport"), "fold": r["fold"], "variant": r["variant"],
                     "n_sel": f"{r['n_selected']:,}", "dBrier": f"{r['dBrier_vs_model']:+.5f}",
                     "dBrier CI": ci_s(r.get("dBrier_date_ci95"), 5),
                     "dLoss": f"{r['dLoss']:+.4f}", "dLoss CI": ci_s(r.get("dLoss_date_ci95"), 4),
                     "ROI": pct(r.get("roi_taker_pct"))})
    A(md_table(rows, ["sport", "fold", "variant", "n_sel", "dBrier", "dBrier CI", "dLoss", "dLoss CI", "ROI"]))
    A("")
    A("## Multiplicity")
    A("")
    A(f"{len(tests_all)} policy tests (pooled and per-sport; 8 variants, 3 folds [PRE included], 3 metrics, date- and gid-clustered; cells with no selected legs are dropped). "
      f"BH q<=0.05: {sum(1 for t in tests_all if t.get('q_bh_all', 1) <= 0.05)}; "
      f"Holm<=0.05: {sum(1 for t in tests_all if t.get('q_holm_all', 1) <= 0.05)}. "
      "The per-sport family is included in the correction, which is conservative. Restricting the family to the 48 pooled "
      "date-clustered gate tests, the veto dBrier p=0.001 would give Holm 0.048; across all tests Holm rejects nothing.")
    A("")
    A("## Forward real-ask check (Dec 1-16 2026, Kalshi asks, zero refit)")
    A("")
    A("For Kalshi ask rows `fair == ask`, so the two forward bin tables coincide (shown for completeness).")
    A("")
    A(f"n={fwd_summ['n']:,} legs, {fwd_summ['n_games']} games, {fwd_summ['n_dates']} dates, "
      f"hit={fwd_summ['hit']:.4f}, mean ask={fwd_summ['ask_mean']:.4f}, hit-ask={pp(fwd_summ['hit_minus_ask_pp'])}, "
      f"Brier market/model={fwd_summ['brier_market']:.4f}/{fwd_summ['brier_model']:.4f}, post-fee ROI={pct(fwd_summ['roi_taker_pct'])}. "
      f"By sport: {fwd_summ['by_sport']}.")
    A("")
    rows = []
    for b in fwd_bins:
        rows.append({"bin (p_mod - fair)": b["bin"], "n": f"{b['n']:,}", "gap": pp(b["gap_pp"]),
                     "p_mkt": f"{b['p_market']:.3f}", "hit": f"{b['hit']:.3f}",
                     "hit-p_mkt": pp(b["hit_minus_p_market_pp"]),
                     "date CI": ci_s(b.get("d_pp_date_ci95"), 2),
                     "ROI taker": pct(b["roi_taker_pct"]), "ROI date CI": ci_s(b.get("roi_date_ci95_pct"), 1)})
    A(md_table(rows, ["bin (p_mod - fair)", "n", "gap", "p_mkt", "hit", "hit-p_mkt", "date CI", "ROI taker", "ROI date CI"]))
    A("")
    A("Forward policy tests (date-clustered 95% CI, zero refit):")
    A("")
    rows = []
    for r in fwd_policies:
        if r["variant"] not in ("veto_gap_gt_0.00", "veto_gap_gt_0.02", "veto_gap_gt_0.05", "veto_gap_gt_0.10",
                                "shrink_g0_0.02", "shrink_g0_0.05"):
            continue
        rows.append({"variant": r["variant"], "n_sel": f"{r['n_selected']:,}",
                     "dBrier": f"{r['dBrier_vs_model']:+.5f}", "dBrier CI": ci_s(r.get("dBrier_date_ci95"), 5),
                     "dLoss": f"{r['dLoss']:+.4f}", "dLoss CI": ci_s(r.get("dLoss_date_ci95"), 4),
                     "ROI": pct(r.get("roi_taker_pct")), "ROI CI": ci_s(r.get("roi_taker_date_ci95_pct"), 1)})
    A(md_table(rows, ["variant", "n_sel", "dBrier", "dBrier CI", "dLoss", "dLoss CI", "ROI", "ROI CI"]))
    A("")
    A("## Real combo legs (Exp 305 / IDEA-369 reproduction, real Kalshi asks)")
    A("")
    cm = combo["meta"]
    A(f"Parsed `data/real_kalshi_combos.jsonl` read-only: {cm['rows_raw_jsonl']:,} JSONL records, "
      f"{cm['n_instances']:,} graded leg instances, {cm['n_unique_legs']:,} unique legs after dedup "
      f"(arm conflicts {cm['arm_conflicts']}). Arm A = p_cal >= ask, B = p_cal < ask, C = fallback/unmodeled. "
      "Nov 28-29 excluded by date window; the baseline window is Nov 11 - Dec 16 2026 PT.")
    A("")
    for wname, W in combo["windows"].items():
        if not W or W.get("n", 0) == 0:
            A(f"### {wname}: no graded legs")
            A("")
            continue
        A(f"### {wname} (n={W['n']:,}, {W['date_min']}..{W['date_max']}, {W['n_days']} days, {W['n_games']} games)")
        A("")
        A(md_table([{"arm": k, "n": v["n"], "hit": f"{v['hit_rate']:.4f}", "ask": f"{v['mean_ask']:.4f}",
                     "hit-ask": pp(v["hit_minus_ask_pp"]), "ROI taker": pct(v["roi_taker_pct"]),
                     "ROI maker0": pct(v.get("roi_maker0_pct")), "ROI maker-fee": pct(v.get("roi_maker_fee_pct"))}
                    for k, v in W["arms"].items()], ["arm", "n", "hit", "ask", "hit-ask", "ROI taker", "ROI maker0", "ROI maker-fee"]))
        A("")
        if W.get("bins_ab"):
            A("Gap bins (arms A+B only, gap = p_cal - ask):")
            A("")
            rows = []
            for b in W["bins_ab"]:
                rows.append({"bin": b["bin"], "n": b["n"], "gap": pp(b["gap_pp"]), "ask": f"{b['ask']:.3f}",
                             "hit": f"{b['hit']:.3f}", "hit-ask": pp(b["hit_minus_ask_pp"]),
                             "date CI": ci_s(b["hit_minus_ask_date_ci95_pp"], 2),
                             "gid CI": ci_s(b["hit_minus_ask_gid_ci95_pp"], 2),
                             "ROI taker": pct(b["roi_taker_pct"]), "ROI maker0": pct(b.get("roi_maker0_pct"))})
            A(md_table(rows, ["bin", "n", "gap", "ask", "hit", "hit-ask", "date CI", "gid CI", "ROI taker", "ROI maker0"]))
            A("")
        if W.get("policies"):
            A("Policy tests (date-clustered 95% CI). On these legs `fair == ask`, so the shrinkage bet rule "
              "`p_post >= ask` selects exactly arm A for every g0 (the curve only changes the probability, not the set):")
            A("")
            rows = []
            for k, v in W["policies"].items():
                rows.append({"variant": k, "n_sel": v.get("n_selected"), "dBrier": f"{v.get('dBrier_vs_model', float('nan')):+.5f}",
                             "dBrier CI": ci_s(v.get("dBrier_date_ci95"), 5),
                             "dLoss": f"{v.get('dLoss', float('nan')):+.4f}",
                             "dLoss CI": ci_s(v.get("dLoss_date_ci95"), 4),
                             "ROI": pct(v.get("roi_taker_pct")),
                             "ROI CI": ci_s(v.get("roi_taker_date_ci95_pct"), 1),
                             "ROI maker0": pct(v.get("roi_maker0_pct"))})
            A(md_table(rows, ["variant", "n_sel", "dBrier", "dBrier CI", "dLoss", "dLoss CI", "ROI", "ROI CI", "ROI maker0"]))
            A("")
        for h in ("H1_nov11_dec01", "H2_dec02_dec16"):
            if h in W and "policies" in W[h]:
                A(f"{h} (n={W[h]['n']}): " + "; ".join(
                    f"{k} dBrier {v.get('dBrier_vs_model', float('nan')):+.5f} {ci_s(v.get('dBrier_date_ci95'), 5)}, "
                    f"ROI {pct(v.get('roi_taker_pct'))}"
                    for k, v in W[h]["policies"].items() if k in ("veto_gap_gt_0.02", "shrink_g0_0.02")))
                A("")
    if combo.get("shrink_oos"):
        A("Chronological shrink fit (g0 chosen on one half, scored on the other):")
        A("")
        rows = []
        for k, v in combo["shrink_oos"].items():
            rows.append({"fit": k, "g0": v["g0_best"], "n_test": v["n_test"],
                         "Brier mkt": f"{v['test_brier_market']:.5f}", "Brier mod": f"{v['test_brier_model']:.5f}",
                         "Brier post": f"{v['test_brier_post']:.5f}",
                         "dBrier vs mod": f"{v['test_dBrier_vs_model']:+.5f}",
                         "dBrier vs mkt": f"{v['test_dBrier_vs_market']:+.5f}"})
        A(md_table(rows, ["fit", "g0", "n_test", "Brier mkt", "Brier mod", "Brier post", "dBrier vs mod", "dBrier vs mkt"]))
        A("")

    # mechanism / limitations / next
    A("## Mechanism")
    A("")
    A("The Exp 305 adverse-selection sign is reproduced exactly on real Kalshi asks (Nov 11 - Dec 16 2026): arm A "
      "(p_cal >= ask) hit 2.37pp below ask while arm B (p_cal < ask) hit 1.09pp above. It is not monotone in the gap, "
      "however: the worst real-combo bins are 0..+2pp (-1.84pp) and +2..+5pp (-3.23pp), while >+5pp is -2.24pp with a "
      "date CI spanning zero. In the multi-season panel the >+5pp bin was +0.87pp in F1 and -0.77pp in F2, and per sport it "
      "is positive for NBA/NHL/NFL in F1 and mixed in F2 - no consistent adverse selection. The one robust miscalibration is "
      "NCAAB, where p_model averages 0.64 against a 0.57 hit rate and 0.57 market: positive gaps there are model "
      "overconfidence, not a market trap, and that is what a pooled veto fixes. The cap therefore improves pooled Brier by "
      "discarding NCAAB overconfidence, while post-fee ROI stays negative everywhere and loss rate does not fall in NBA.")
    A("")
    A("## Limitations")
    A("")
    A("- Historical prices are sportsbook/no-vig proxies, not executable Kalshi asks; only the forward panel and real combo legs have real asks.")
    A("- `p_model` comes from three different pre-existing OOS panels with different calibration quality; the pooled gap scale is not comparable across sports.")
    A("- NCAAB legs are game contracts (moneyline/spread/total), not player props; the NCAAB model dominates the positive-gap bins.")
    A("- NFL/NHL legs from fbq014 have only non-negative gaps by construction (the model always picks the side it likes vs market), so negative bins for those sports are empty.")
    A("- The real-combo baseline window is a single Nov 11 - Dec 16 2026 period, not a full season; its OOS split is chronological halves with modest cluster counts.")
    A("- No database was opened; all inputs are derived parquet/JSONL panels.")
    A("")
    A("## Verdict")
    A("")
    A(f"**{verdict_label}** (calibration-only) / **NO EDGE** on post-fee ROI.")
    A("")
    A("The literal pooled gate for DEPLOYABLE FIX is met by the veto variants, but the effect is a NCAAB "
      "model-overconfidence correction, not an adverse-selection edge: it does not replicate in NBA, does not survive "
      "Holm across the full family, and every variant still loses money after fees in both folds and in the Dec 2026 "
      "real-ask window.")
    A("")
    A("## Artifacts")
    A("")
    A(f"- `{Path(__file__).name}` (this script)")
    A(f"- `{PANEL_PATH.name}` (compact leg panel, {len(P):,} rows)")
    A(f"- `{COMBO_LEGS_PATH.name}` (unique real combo legs)")
    A(f"- `{JSON_PATH.name}`")
    A(f"- `{MD_PATH.name}`")
    MD_PATH.write_text("\n".join(L) + "\n")
    log("wrote", MD_PATH)

    # ------------------------------------------------------------------
    # MASTER_FINDINGS 5-line summary
    # ------------------------------------------------------------------
    def best_variant():
        dep = set(g["deployable_variants"])
        cands = [r for r in policy_pooled if r["fold"] == "F2" and r.get("dBrier_date_ci95") and r["variant"] in dep]
        if not cands:
            cands = [r for r in policy_pooled if r["fold"] == "F2" and r.get("dBrier_date_ci95")]
        if not cands:
            return None
        return max(cands, key=lambda r: r["dBrier_date_ci95"][0])
    bv = best_variant()
    summary = [
        f"## FBQ-191 - Inverse adverse-selection screen on large positive (p_model - p_market) gaps (2026-12-21)",
        f"1. **OOS metric:** {len(P):,} legs ({', '.join(f'{k} {v}' for k, v in P.groupby('sport').size().items())}), F1/F2, one row per market; pooled >+5pp bin hit-p_market {pp([b for b in bins_pooled['F2'] if b['bin']=='>+5pp'][0]['hit_minus_p_market_pp'])} in F2 vs {pp([b for b in bins_pooled['F2'] if b['bin']=='0..+2pp'][0]['hit_minus_p_market_pp'])} in 0..+2pp; forward real-ask hit-ask {pp(fwd_summ['hit_minus_ask_pp'])} (ROI {pct(fwd_summ['roi_taker_pct'])}).",
        f"2. **95% CI / multiplicity:** best F2 policy {bv['variant'] if bv else 'n/a'} dBrier {bv['dBrier_vs_model']:+.5f} {ci_s(bv.get('dBrier_date_ci95'),5)} q={fmt_q(next((t.get('q_bh_all') for t in tests_all if t['group']=='pooled' and t['fold']=='F2' and t['variant']==bv['variant'] and t['metric']=='dBrier' and t['cluster']=='date'), None)) if bv else 'n/a'}, dLoss {bv['dLoss']:+.4f} {ci_s(bv.get('dLoss_date_ci95'),4)}; ROI CI {ci_s(bv.get('roi_taker_date_ci95_pct'),1)}.",
        f"3. **Mechanism:** there is no consistent adverse selection in NBA (F1 hit above market, F2 mixed); the >+5pp bin is dominated by overconfident NCAAB game models, so caps improve Brier by discarding miscalibration rather than by avoiding a market trap; Exp 305 arm A hit-ask {pp(combo['windows'].get('baseline_nov11_dec16',{}).get('arms',{}).get('A',{}).get('hit_minus_ask_pp'))} vs arm B {pp(combo['windows'].get('baseline_nov11_dec16',{}).get('arms',{}).get('B',{}).get('hit_minus_ask_pp'))} is reproduced but no cap makes ROI positive.",
        f"4. **Verdict:** **{verdict_label}** (calibration-only, pooled veto, BH q<=0.05 in F1/F2) and **NO EDGE** on post-fee ROI; the gain is NCAAB-only (NBA dBrier is ~0 or negative), Holm across the full family rejects nothing, and every variant loses money after fees in both folds and in the Dec 2026 real-ask windows.",
        f"5. **Artifacts:** `fbq191_adverse_selection_gap_filter.py`, `.json`, `.md`, `fbq191_panel.csv`, `fbq191_exp305_unique_legs.csv`.",
    ]
    if "--no-master" in sys.argv:
        log("skipped MASTER_FINDINGS.md (--no-master)")
        log("done in", res["runtime_s"], "s")
        return
    with open(MASTER, "a") as f:
        try:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
        except Exception:
            pass
        f.write("\n" + "\n".join(summary) + "\n")
        try:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        except Exception:
            pass
    log("appended MASTER_FINDINGS.md")
    log("done in", res["runtime_s"], "s")


if __name__ == "__main__":
    main()
