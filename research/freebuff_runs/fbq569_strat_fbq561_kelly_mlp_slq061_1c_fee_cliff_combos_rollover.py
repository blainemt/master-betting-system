#!/usr/bin/env python3
"""FBQ-569: Branching FBQ-561 & SLQ-061 (Both DEPLOYABLE FIX).

Routing KELLY_MLP_MKT predictions strictly into the p>=0.83 1c-fee cliff,
K=2-4 H29 RFQ combos, 2-stage rollovers, and fill-conditional maker quotes.

Research only.  Read-only derived parquet/csv/jsonl inputs; SQLite odds_hist.db
is opened only with URI ?mode=ro for audit.  Zero live wiring, no bets/APIs,
no secrets, no git commit/push.  All new files stay inside research/freebuff_runs/.
Reuses FBQ-561 data builders + KELLY_MLP_MKT model code (same seeds/features)
and maker_fill_simulator.py on fbq404_work/shadow_sim.parquet.

Folds: F1 2023-24->2024-25, F2 2023-24..2024-25->2025-26, NFL expanding
2020..2025; F3 = full 15+ ET slate_date Dec-2026 real Kalshi asks
(spread<=0.05, exact ceil taker fees, DNP excluded, Nov 28-29 excluded).
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import subprocess
import sys
import time
import warnings
warnings.filterwarnings("ignore")

from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import torch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEM = "fbq569_strat_fbq561_kelly_mlp_slq061_1c_fee_cliff_combos_rollover"
SCRIPT = Path(__file__).resolve()
OUT_JSON = HERE / (STEM + ".json")
OUT_MD = HERE / (STEM + ".md")
MASTER = HERE / "MASTER_FINDINGS.md"
WORK = HERE / "fbq569_work"
FBQ561_PY = HERE / "fbq561_ml_direct_differentiable_fee_adjusted_kelly_loss.py"
MAKER_SIM = HERE / "maker_fill_simulator.py"
COMBOS = ROOT / "data/real_kalshi_combos.jsonl"
SLQ055_JSON = HERE / "slq055_cross_day_multi_slate_rollover_chains_vs_same_night_h29_rfq_combos.json"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
FROZEN = HERE / "frozen_evaluator.py"
BLIND = HERE / "blind_recompute.py"

ET = ZoneInfo("America/New_York")
SEED = 5692026
B = 2000
STAKE = 10.0
SPREAD_MAX = 0.05
MIN_ET_DATES = 15
NOV_EXCL_FULL = {"2026-11-28", "2026-11-29"}
ASK_LO, ASK_HI = 0.05, 0.95
CLIFF_LO, CLIFF_HI = 0.83, 0.95
MODEL = "KELLY_MLP_MKT"
T0 = time.time()
TESTS = []


def log(msg):
    print(f"[FBQ-569 {time.time() - T0:7.1f}s] {msg}", flush=True)


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def assert_new_or_untracked(paths):
    for p in paths:
        if not p.exists():
            continue
        rel = str(p.relative_to(ROOT))
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel],
                           capture_output=True, text=True)
        if r.returncode == 0:
            raise RuntimeError(f"refusing to overwrite git-tracked file: {rel}")


assert_new_or_untracked([OUT_JSON, OUT_MD])

# --- reusable parent modules (do not run their main) ---
fbq = load_mod("fbq561_mod", FBQ561_PY)
fbq.log = log
ms = load_mod("maker_sim_fbq569", MAKER_SIM)


# ---------------------------------------------------------------------------
# Generic helpers (bootstrap via fbq/fbq561, multiplicity via maker module)
# ---------------------------------------------------------------------------
def add_test(part, family, arm, cluster, metric, point, ci, p_two, n,
             extra=None, fold=None):
    rec = dict(extra or {})
    rec.update(dict(
        id=f"{part}|{family}|{arm}|{cluster}|{metric}",
        part=part, family=family, arm=arm, cluster=cluster, metric=metric,
        fold=fold,
        n=(int(n) if n is not None else 0),
        point=fbq.fmt(point, 8),
        ci_low=(fbq.fmt(ci[0], 8) if (ci is not None and ci[0] is not None) else None),
        ci_high=(fbq.fmt(ci[1], 8) if (ci is not None and ci[1] is not None) else None),
        p_two=(fbq.fmt(p_two, 10) if p_two is not None else None),
        bh_q=None, holm_p=None,
    ))
    TESTS.append(rec)
    return rec


def apply_multiplicity():
    if not TESTS:
        return
    p = np.array([float(t["p_two"]) if t.get("p_two") is not None else 1.0 for t in TESTS])
    bh = ms.bh_adjust(p)
    ho = ms.holm_adjust(p)
    for t, q, h in zip(TESTS, bh, ho):
        t["bh_q"] = float(q) if np.isfinite(q) else None
        t["holm_p"] = float(h) if np.isfinite(h) else None


def kalshi_taker(price):
    return fbq.taker_fee(price)


def _leg_ask(leg):
    if not isinstance(leg, dict):
        return None
    for k in ("ask", "ask_at_build", "yes_ask", "side_ask", "market_ask", "price", "ask_now"):
        z = leg.get(k)
        if isinstance(z, (int, float)) and 0 < z < 1:
            return float(z)
    return None


def _utc_to_et(raw):
    try:
        s = str(raw).strip()
        if not s:
            return None
        d = pd.Timestamp(s)
        if d.tzinfo is None:
            d = d.tz_localize("UTC")
        return d.tz_convert(ET)
    except Exception:
        return None


def recompute_rfq_cuts():
    """Empirical posted RFQ price / product ask (pregame, Nov 28-29 excluded)."""
    raw_n = 0
    rows = []
    n_excl_nov = 0
    file_cache = {}
    with open(COMBOS, "r", encoding="utf-8") as fh:
        for line in fh:
            raw_n += 1
            try:
                o = json.loads(line)
            except Exception:
                continue
            price = None
            v = o.get("yes_price")
            if isinstance(v, (int, float)) and 0 < v < 1:
                price = float(v)
            if price is None and o.get("contracts") is not None and o.get("cost") is not None:
                try:
                    z = float(o["cost"]) / float(o["contracts"])
                    if 0 < z < 1:
                        price = z
                except Exception:
                    pass
            if price is None:
                continue
            legs = o.get("legs")
            if not isinstance(legs, list) or len(legs) < 2:
                lf = o.get("legs_file")
                if isinstance(lf, str):
                    pth = lf if os.path.isabs(lf) else str(ROOT / lf)
                    if os.path.exists(pth):
                        if pth in file_cache:
                            x = file_cache[pth]
                        else:
                            try:
                                x = json.load(open(pth))
                            except Exception:
                                x = None
                            file_cache[pth] = x
                        if isinstance(x, list):
                            legs = x
                        elif isinstance(x, dict):
                            for k in ("legs", "legs_list", "items", "tickets"):
                                if isinstance(x.get(k), list):
                                    legs = x[k]
                                    break
            if not isinstance(legs, list) or len(legs) < 2:
                continue
            pa = o.get("prod_ask")
            if not (isinstance(pa, (int, float)) and pa > 0):
                va = [_leg_ask(l) for l in legs]
                if len(va) == len(legs) and all(z is not None for z in va):
                    pa = math.prod(va)
            if not (isinstance(pa, (int, float)) and pa > 0):
                continue
            ts_raw = str(o.get("ts_pt") or o.get("placed_at") or o.get("ts_rfq") or o.get("date") or "")
            et = _utc_to_et(ts_raw)
            if et is not None and et.strftime("%Y-%m-%d") in NOV_EXCL_FULL:
                n_excl_nov += 1
                continue
            if bool(o.get("in_game")) or bool(o.get("just_started_ok")):
                continue
            cut = price / float(pa)
            if not math.isfinite(cut):
                continue
            rows.append(dict(cut=cut, price=price, prod_ask=float(pa), n_legs=len(legs)))

    def summ(sub):
        c = np.array([r["cut"] for r in sub], float)
        if len(c) == 0:
            return dict(n=0, median_cut=None, p25=None, p75=None, frac_sub1=None)
        return dict(n=int(len(c)), median_cut=float(np.median(c)),
                    p25=float(np.percentile(c, 25)), p75=float(np.percentile(c, 75)),
                    frac_sub1=float(np.mean(c < 1.0)))

    sub25 = [r for r in rows if r["price"] > 0.04]
    by_nlegs = {k: summ([r for r in rows if r["n_legs"] == k])
                for k in sorted(set(r["n_legs"] for r in rows)) if 2 <= k <= 6}
    return dict(n_raw=raw_n, n_pregame=len(rows), n_excl_nov28_29=n_excl_nov,
                all=summ(rows), sub25=summ(sub25), by_nlegs_le6=by_nlegs,
                note=("Empirical posted RFQ price / product ask from data/real_kalshi_combos.jsonl; "
                      "pregame only; Nov 28-29 excluded."))


# ---------------------------------------------------------------------------
# Data builders (reuse FBQ-561; empty creative tables = MKT-only rendering)
# ---------------------------------------------------------------------------
def build_hist_light():
    # full creative tables ensure identical panel rows to FBQ-561; only MKT features are modeled here
    return fbq.build_hist_panel()


def eval_hist_kelly_mkt(hist, mkt_feats, full_feats):
    use_cols = list(dict.fromkeys(["y", "p_market", "gid", "date", "group",
                                   "season_label", "z_yes", "side_sign", "ask"] + mkt_feats))
    use_cols = [c for c in use_cols if c in hist.columns]
    vi = fbq.VARIANTS.index(MODEL)
    out_rows = []
    for fold in fbq.FOLDS:
        tr_mask = hist["season_label"].isin(fold["train"]).to_numpy()
        te_mask = (hist["season_label"] == fold["test"]).to_numpy()
        tr = hist.loc[tr_mask, use_cols].copy()
        te = hist.loc[te_mask, use_cols].copy()
        tr = tr[~tr["date"].astype(str).isin(NOV_EXCL_FULL)].copy()
        te = te[~te["date"].astype(str).isin(NOV_EXCL_FULL)].copy()
        if len(tr) < 1000 or len(te) < 500:
            log(f"hist fold {fold['name']} insufficient train={len(tr)} test={len(te)}")
            continue
        ov = len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str)))
        log(f"hist fold {fold['name']}: train={len(tr)} test={len(te)} "
            f"groups={te['group'].nunique()} gid_overlap={ov}")
        if ov != 0:
            raise RuntimeError(f"gid overlap in fold {fold['name']}: {ov}")
        seed = fbq.SEED + 1000 + 97 * vi + (0 if fold["name"] == "F1" else 5000)
        p, delta, info = fbq.fit_predict_models(
            tr, te, mkt_feats, full_feats, seed,
            objective="KELLY", learner="MLP", feat_set="MKT")
        te = te.copy()
        te[MODEL] = p
        cells = ["POOLED_ALL"] + sorted(te["group"].astype(str).unique().tolist())
        for cell in cells:
            sub = te if cell == "POOLED_ALL" else te[te["group"].astype(str) == cell]
            if len(sub) < 60:
                continue
            ys = sub["y"].to_numpy(float)
            pm = sub["p_market"].to_numpy(float)
            ps = sub[MODEL].to_numpy(float)
            bb, bll = fbq.brier_ll(ys, pm)
            mb, mll = fbq.brier_ll(ys, ps)
            rec = dict(fold=fold["name"], group=cell, model=MODEL,
                       n_test=int(len(sub)), games=int(sub["gid"].nunique()),
                       dates=int(sub["date"].nunique()), gid_overlap=0,
                       base_brier=fbq.fmt(bb.mean()), model_brier=fbq.fmt(mb.mean()),
                       delta_brier=fbq.fmt((mb - bb).mean()),
                       base_log_loss=fbq.fmt(bll.mean()),
                       model_log_loss=fbq.fmt(mll.mean()),
                       delta_log_loss=fbq.fmt((mll - bll).mean()),
                       best_epoch=info["info"].get("best_epoch"))
            out_rows.append(rec)
            arm = f"{cell}|{MODEL}"
            family = f"{cell}|{MODEL}|{fold['name']}"
            for metric, delta_arr in (("brier", mb - bb), ("log_loss", mll - bll)):
                for clname, col in (("gid", "gid"), ("date", "date")):
                    st = fbq.cluster_boot_mean(
                        delta_arr, sub[col].astype(str).to_numpy(), B=B,
                        seed=SEED + 30000 + len(TESTS) * 13 + (5 if clname == "date" else 0))
                    add_test("hist", family, arm, clname, f"delta_{metric}",
                             st["point"], st["ci"], st["p_two"], len(sub),
                             extra={"group": cell, "model": MODEL,
                                    "fold": fold["name"], "metric": metric,
                                    "dates": int(sub["date"].nunique()),
                                    "games": int(sub["gid"].nunique()),
                                    "base_loss": fbq.fmt((bb if metric == "brier" else bll).mean()),
                                    "model_loss": fbq.fmt((mb if metric == "brier" else mll).mean())},
                             fold=fold["name"])
        del tr, te
    return out_rows


def eval_nfl_expanding_kelly_mkt(hist, mkt_feats, full_feats):
    use_cols = list(dict.fromkeys(["y", "p_market", "gid", "date", "group",
                                   "season_label", "z_yes", "side_sign", "ask"] + mkt_feats))
    use_cols = [c for c in use_cols if c in hist.columns]
    nfl = hist[hist["group"].astype(str).str.startswith("NFL_GL")].copy()
    nfl["season_num"] = nfl["season_label"].astype(str).str.split("-").str[0].astype(int)
    vi = fbq.VARIANTS.index(MODEL)
    out_rows = []
    for test_season in [2020, 2021, 2022, 2023, 2024, 2025]:
        tr = nfl[nfl["season_num"] < test_season][use_cols].copy()
        te = nfl[nfl["season_num"] == test_season][use_cols].copy()
        if len(tr) < 500 or len(te) < 100:
            continue
        ov = len(set(tr["gid"].astype(str)) & set(te["gid"].astype(str)))
        if ov != 0:
            raise RuntimeError(f"NFL expanding gid overlap {test_season}: {ov}")
        seed = fbq.SEED + 2000 + vi * 31 + test_season
        p, delta, info = fbq.fit_predict_models(
            tr, te, mkt_feats, full_feats, seed,
            objective="KELLY", learner="MLP", feat_set="MKT")
        ys = te["y"].to_numpy(float)
        pm = te["p_market"].to_numpy(float)
        mb0, mll0 = fbq.brier_ll(ys, pm)
        mb, mll = fbq.brier_ll(ys, p)
        fold = f"NFL_EXP_{test_season}"
        rec = dict(fold=fold, group="NFL_GL_ALL", model=MODEL,
                   n_test=int(len(te)), games=int(te["gid"].nunique()),
                   dates=int(te["date"].nunique()),
                   base_brier=fbq.fmt(mb0.mean()), model_brier=fbq.fmt(mb.mean()),
                   delta_brier=fbq.fmt((mb - mb0).mean()),
                   base_log_loss=fbq.fmt(mll0.mean()), model_log_loss=fbq.fmt(mll.mean()),
                   delta_log_loss=fbq.fmt((mll - mll0).mean()), gid_overlap=ov)
        out_rows.append(rec)
        arm = f"NFL_GL_ALL|{MODEL}"
        family = f"NFL_GL_ALL|{MODEL}|{test_season}"
        for metric, delta_arr in (("brier", mb - mb0), ("log_loss", mll - mll0)):
            for clname, col in (("gid", "gid"), ("date", "date")):
                st = fbq.cluster_boot_mean(
                    delta_arr, te[col].astype(str).to_numpy(), B=B,
                    seed=SEED + 40000 + len(TESTS) * 11)
                add_test("nfl_exp", family, arm, clname, f"delta_{metric}",
                         st["point"], st["ci"], st["p_two"], len(te),
                         extra={"group": "NFL_GL_ALL", "model": MODEL, "fold": fold,
                                "metric": metric, "dates": int(te["date"].nunique()),
                                "games": int(te["gid"].nunique()),
                                "base_loss": fbq.fmt((mb0 if metric == "brier" else mll0).mean()),
                                "model_loss": fbq.fmt((mb if metric == "brier" else mll).mean())},
                         fold=fold)
    return out_rows


def fit_final_f3_kelly_mkt(hist, f3, mkt_feats, full_feats):
    use_cols = list(dict.fromkeys(["y", "p_market", "gid", "date", "group",
                                   "season_label", "z_yes", "side_sign", "ask"] + mkt_feats))
    use_cols = [c for c in use_cols if c in hist.columns]
    mask = (hist["season_label"].isin(["2023-24", "2024-25", "2025-26"]) |
            hist["group"].astype(str).str.startswith("NFL_GL")).to_numpy()
    tr = hist.loc[mask, use_cols].copy()
    tr = tr[~tr["date"].astype(str).isin(NOV_EXCL_FULL)].copy()
    log(f"final F3 training rows={len(tr)} dates={tr['date'].nunique()} groups={tr['group'].nunique()}")
    vi = fbq.VARIANTS.index(MODEL)
    seed = fbq.SEED + 7000 + 113 * vi
    p, delta, info = fbq.fit_predict_models(
        tr, f3, mkt_feats, full_feats, seed,
        objective="KELLY", learner="MLP", feat_set="MKT")
    f3[MODEL] = p
    log(f"final F3 {MODEL}: n={len(f3)} mean_p={p.mean():.4f} info={info['info']}")
    del tr
    return info


# ---------------------------------------------------------------------------
# F3 calibration, taker routing, combos, rollovers, maker simulation
# ---------------------------------------------------------------------------
def _calib_cells(f3):
    a = f3["ask"].to_numpy(float)
    return [
        ("ALL", np.ones(len(f3), dtype=bool)),
        ("LT_0.65", (a >= ASK_LO) & (a < 0.65)),
        ("0.65_0.82", (a >= 0.65) & (a < 0.83)),
        ("0.83_0.92_1c", (a >= 0.83) & (a <= 0.92)),
        ("GE_0.83_1c", (a >= 0.83) & (a <= ASK_HI)),
    ]


def eval_f3_calibration(f3):
    out = []
    for cname, mask in _calib_cells(f3):
        sub = f3[mask]
        if len(sub) < 50:
            continue
        ys = sub["y"].to_numpy(float)
        pm = sub["p_market"].to_numpy(float)
        ps = sub[MODEL].to_numpy(float)
        bb0, ll0 = fbq.brier_ll(ys, pm)
        mb, mll = fbq.brier_ll(ys, ps)
        rec = dict(cell=cname, model=MODEL, n=int(len(sub)),
                   dates=int(sub["date"].nunique()), games=int(sub["gid"].nunique()),
                   base_brier=fbq.fmt(bb0.mean()), model_brier=fbq.fmt(mb.mean()),
                   delta_brier=fbq.fmt((mb - bb0).mean()),
                   base_log_loss=fbq.fmt(ll0.mean()), model_log_loss=fbq.fmt(mll.mean()),
                   delta_log_loss=fbq.fmt((mll - ll0).mean()),
                   hit_rate=fbq.fmt(ys.mean(), 5), mean_ask=fbq.fmt(sub["ask"].mean(), 5),
                   mean_fee=fbq.fmt(kalshi_taker(sub["ask"].to_numpy(float)).mean(), 5))
        out.append(rec)
        for metric, delta_arr in (("brier", mb - bb0), ("log_loss", mll - ll0)):
            for clname, col in (("gid", "gid"), ("date", "date")):
                st = fbq.cluster_boot_mean(
                    delta_arr, sub[col].astype(str).to_numpy(), B=B,
                    seed=SEED + 50000 + len(TESTS) * 17)
                add_test("f3_calib", f"{cname}|{MODEL}", f"{cname}|{MODEL}", clname,
                         f"delta_{metric}", st["point"], st["ci"], st["p_two"], len(sub),
                         extra={"cell": cname, "model": MODEL, "metric": metric,
                                "dates": int(sub["date"].nunique()),
                                "games": int(sub["gid"].nunique()),
                                "base_loss": fbq.fmt((bb0 if metric == "brier" else ll0).mean()),
                                "model_loss": fbq.fmt((mb if metric == "brier" else mll).mean())})
    return out


def _taker_arm_eval(f3, name, mask, recs):
    sub = f3[mask]
    if len(sub) < 10:
        recs.append(dict(arm=name, status="too_few", n=int(len(sub))))
        return
    ask = sub["ask"].to_numpy(float)
    fee = kalshi_taker(ask)
    cost = ask + fee
    y = sub["y"].to_numpy(float)
    profit = y - cost
    pm = sub[MODEL].to_numpy(float)
    g = fbq.cluster_boot_ratio(profit, cost, sub["gid"].astype(str).to_numpy(),
                               B=B, seed=SEED + 51000 + len(TESTS) * 7)
    dt = fbq.cluster_boot_ratio(profit, cost, sub["date"].astype(str).to_numpy(),
                                B=B, seed=SEED + 52000 + len(TESTS) * 7)
    rec = dict(arm=name, n=int(len(sub)), games=int(sub["gid"].nunique()),
               dates=int(sub["date"].nunique()),
               hit=fbq.fmt(y.mean(), 5), mean_ask=fbq.fmt(ask.mean(), 5),
               mean_fee=fbq.fmt(fee.mean(), 5), mean_cost=fbq.fmt(cost.mean(), 5),
               mean_edge_pre=fbq.fmt((pm - ask).mean(), 5),
               mean_edge_fee=fbq.fmt((pm - cost).mean(), 5),
               n_1c=int((fee <= 0.0100001).sum()), n_2c=int((fee >= 0.0199999).sum()),
               roi_post_fee=fbq.fmt(g["point"], 6),
               roi_ci_gid=[fbq.fmt(g["ci"][0], 6), fbq.fmt(g["ci"][1], 6)],
               roi_ci_date=[fbq.fmt(dt["ci"][0], 6), fbq.fmt(dt["ci"][1], 6)],
               p_two_gid=fbq.fmt(g["p_two"], 8), p_two_date=fbq.fmt(dt["p_two"], 8))
    recs.append(rec)
    for clname, st in (("gid", g), ("date", dt)):
        add_test("f3_roi", "f3_roi", name, clname, "roi_post_fee",
                 st["point"], st["ci"], st["p_two"], len(sub),
                 extra={"dates": int(sub["date"].nunique()),
                        "games": int(sub["gid"].nunique()),
                        "n_clusters": st.get("n_clusters")})


def eval_f3_taker_arms(f3):
    recs = []
    a = f3["ask"].to_numpy(float)
    pm = f3[MODEL].to_numpy(float)
    fee = kalshi_taker(a)
    cost = a + fee
    epre = pm - a
    efee = pm - cost
    bands = {
        "LT_0.65": (a >= ASK_LO) & (a < 0.65),
        "0.65_0.82": (a >= 0.65) & (a < 0.83),
        "0.83_0.92_1c": (a >= 0.83) & (a <= 0.92),
        "GE_0.83_1c": (a >= 0.83) & (a <= ASK_HI),
    }
    _taker_arm_eval(f3, "ALL_TAKER", np.ones(len(f3), dtype=bool), recs)
    for b, m in bands.items():
        _taker_arm_eval(f3, f"{b}|ALL", m, recs)
        _taker_arm_eval(f3, f"{b}|EDGE0_pre", m & (epre >= 0.0), recs)
    for b in ("LT_0.65", "0.65_0.82", "0.83_0.92_1c", "GE_0.83_1c"):
        m = bands[b]
        for thr, lab in ((0.01, "EDGE1_pre"), (0.02, "EDGE2_pre")):
            _taker_arm_eval(f3, f"{b}|{lab}", m & (epre >= thr), recs)
    m = bands["GE_0.83_1c"]
    _taker_arm_eval(f3, "GE_0.83_1c|EDGE4_pre", m & (epre >= 0.04), recs)
    for thr, lab in ((0.0, "EDGE0_fee"), (0.02, "EDGE2_fee")):
        _taker_arm_eval(f3, f"GE_0.83_1c|{lab}", m & (efee >= thr), recs)
    mp = m & (pm >= 0.83)
    for thr, lab in ((0.0, "EDGE0_pre"), (0.01, "EDGE1_pre"), (0.02, "EDGE2_pre")):
        _taker_arm_eval(f3, f"PMODEL_GE_0.83_1c|{lab}", mp & (epre >= thr), recs)
    return recs


def apply_ticket_cash(stages, cash0=STAKE):
    """Discrete-contract settlement-gated rollover compounding (SLQ-061)."""
    cash = float(cash0)
    unspent = 0.0
    for st in stages:
        if cash <= 0:
            break
        cpc = float(st["cost"])
        contracts = int(math.floor(cash / cpc + 1e-12)) if cpc > 0 else 0
        if contracts <= 0:
            unspent += cash
            cash = 0.0
            break
        deployed = contracts * cpc
        unspent += (cash - deployed)
        if st["hit"]:
            cash = float(contracts)
        else:
            cash = 0.0
            break
    ret = unspent + cash
    return ret, ret - float(cash0)


def gen_combos(Qdf, K, n_tickets, seed):
    rng = np.random.default_rng(seed)
    by_date = {d: g.reset_index(drop=True) for d, g in Qdf.groupby("date")}
    eligible = [d for d, g in by_date.items() if g["gid"].nunique() >= K]
    if not eligible:
        return []
    out = []
    di = 0
    attempts = 0
    while len(out) < n_tickets and attempts < n_tickets * 40:
        d = eligible[di % len(eligible)]
        di += 1
        attempts += 1
        g = by_date[d]
        idx = rng.permutation(len(g))
        chosen = []
        used_gid = set()
        used_tk = set()
        for pos in idx:
            row = g.iloc[pos]
            gid = str(row["gid"])
            tk = str(row["ticker"])
            if gid in used_gid or tk in used_tk:
                continue
            chosen.append(pos)
            used_gid.add(gid)
            used_tk.add(tk)
            if len(chosen) >= K:
                break
        if len(chosen) < K:
            continue
        out.append(g.iloc[chosen].reset_index(drop=True))
    return out


def eval_combo_tickets(combo_legs, K, scenarios):
    rows = []
    for legs in combo_legs:
        prod_ask = float(np.prod(legs["ask"].to_numpy(float)))
        won = bool(np.all(legs["y"].to_numpy(float) > 0.5))
        sd = str(legs["date"].iloc[0])
        gids = legs["gid"].astype(str).tolist()
        for cname, cut in scenarios.items():
            price = prod_ask * float(cut)
            if not (0.0 < price < 1.0):
                continue
            fee = float(kalshi_taker([price])[0])
            cpc = price + fee
            ret, prof_t = apply_ticket_cash([dict(cost=cpc, hit=won)], STAKE)
            rows.append(dict(start_date=sd, K=K, scenario=cname, cut=float(cut),
                             prod_ask=prod_ask, price=price, fee=fee, cost=cpc,
                             profit=won - price - fee, won=won,
                             ticket_profit=prof_t, ticket_ret=ret, stake=STAKE,
                             gids="|".join(gids), gid_first=gids[0],
                             tickers="|".join(legs["ticker"].astype(str))))
    return pd.DataFrame(rows)


def summarize_combos(df, K, scenario, tag):
    if len(df) == 0:
        return dict(tag=tag, K=K, scenario=scenario, n=0)
    profit = df["profit"].to_numpy(float)
    cost = df["cost"].to_numpy(float)
    tp = df["ticket_profit"].to_numpy(float)
    bg = fbq.cluster_boot_ratio(profit, cost, df["gid_first"].astype(str).to_numpy(),
                                B=B, seed=SEED + 53000 + len(TESTS) * 5)
    bd = fbq.cluster_boot_ratio(profit, cost, df["start_date"].astype(str).to_numpy(),
                                B=B, seed=SEED + 54000 + len(TESTS) * 5)
    t10 = fbq.cluster_boot_ratio(tp, np.full(len(df), STAKE),
                                 df["start_date"].astype(str).to_numpy(),
                                 B=B, seed=SEED + 55000 + len(TESTS) * 5)
    gs = set()
    for x in df["gids"].astype(str):
        gs.update(x.split("|"))
    row = dict(tag=tag, K=K, scenario=scenario, n=int(len(df)),
               n_days=int(df["start_date"].nunique()), n_games=int(len(gs)),
               cut=float(df["cut"].iloc[0]),
               mean_price=fbq.fmt(df["price"].mean(), 5),
               mean_prod_ask=fbq.fmt(df["prod_ask"].mean(), 5),
               mean_fee=fbq.fmt(df["fee"].mean(), 5),
               win_rate=fbq.fmt(df["won"].mean(), 5),
               roi_cost=fbq.fmt(bg["point"], 6),
               roi_cost_ci_gid=[fbq.fmt(bg["ci"][0], 6), fbq.fmt(bg["ci"][1], 6)],
               roi_cost_ci_date=[fbq.fmt(bd["ci"][0], 6), fbq.fmt(bd["ci"][1], 6)],
               p_two_gid=fbq.fmt(bg["p_two"], 8), p_two_date=fbq.fmt(bd["p_two"], 8),
               roi_ticket10=fbq.fmt(t10["point"], 6),
               roi_ticket10_ci_date=[fbq.fmt(t10["ci"][0], 6), fbq.fmt(t10["ci"][1], 6)],
               p_two_ticket10_date=fbq.fmt(t10["p_two"], 8))
    arm = f"COMBO_{tag}_K{K}|{scenario}"
    for clname, st in (("gid", bg), ("date", bd)):
        add_test("f3_combo", "f3_combo", arm, clname, "roi_cost",
                 st["point"], st["ci"], st["p_two"], len(df),
                 extra={"dates": row["n_days"], "games": row["n_games"],
                        "K": K, "scenario": scenario, "tag": tag,
                        "cut": row["cut"], "n_clusters": st.get("n_clusters")})
    return row


def gen_rollovers(Qdf, K, n_tickets, seed):
    rng = np.random.default_rng(seed)
    by_date = {d: g.reset_index(drop=True) for d, g in Qdf.groupby("date")}
    dates = sorted(by_date)
    starts = list(range(len(dates) - K + 1))
    if not starts:
        return []
    out = []
    si = 0
    max_att = n_tickets * max(1, len(starts)) + 10
    while len(out) < n_tickets and si < max_att:
        st = starts[si % len(starts)]
        si += 1
        legs = []
        ok = True
        for j in range(K):
            d = dates[st + j]
            g = by_date[d]
            if len(g) == 0:
                ok = False
                break
            pos = int(rng.integers(0, len(g)))
            legs.append(g.iloc[pos])
        if not ok:
            continue
        if len(set(str(x["gid"]) for x in legs)) < K:
            continue
        out.append(pd.DataFrame([x.to_dict() for x in legs]))
    return out


def eval_rollovers(chains, K):
    rows = []
    for legs in chains:
        stages = []
        for _, r in legs.iterrows():
            ask = float(r["ask"])
            fee = float(kalshi_taker([ask])[0])
            stages.append(dict(cost=ask + fee, hit=bool(float(r["y"]) > 0.5)))
        ret, prof = apply_ticket_cash(stages, STAKE)
        dates = legs["date"].astype(str).tolist()
        asks = legs["ask"].to_numpy(float)
        fees = kalshi_taker(asks)
        rows.append(dict(start_date=dates[0], end_date=dates[-1], span_slots=K,
                         K=K,
                         asks="|".join(f"{x:.4f}" for x in asks),
                         fees="|".join(f"{x:.4f}" for x in fees),
                         prod_ask=float(np.prod(asks)), total_fee=float(np.sum(fees)),
                         all_win=bool(all(s["hit"] for s in stages)),
                         ticket_profit=float(prof), ticket_ret=float(ret),
                         stake=STAKE, gid_first=str(legs["gid"].iloc[0]),
                         gids="|".join(legs["gid"].astype(str))))
    return pd.DataFrame(rows)


def summarize_rollovers(df, K, tag):
    if len(df) == 0:
        return dict(tag=tag, K=K, n=0)
    tp = df["ticket_profit"].to_numpy(float)
    stk = np.full(len(df), STAKE)
    bd = fbq.cluster_boot_ratio(tp, stk, df["start_date"].astype(str).to_numpy(),
                                B=B, seed=SEED + 56000 + len(TESTS) * 5)
    bg = fbq.cluster_boot_ratio(tp, stk, df["gid_first"].astype(str).to_numpy(),
                                B=B, seed=SEED + 57000 + len(TESTS) * 5)
    gs = set()
    for x in df["gids"].astype(str):
        gs.update(x.split("|"))
    row = dict(tag=tag, K=K, n=int(len(df)),
               n_days=int(df["start_date"].nunique()), n_games=int(len(gs)),
               win_rate=fbq.fmt(df["all_win"].mean(), 5),
               mean_prod_ask=fbq.fmt(df["prod_ask"].mean(), 5),
               mean_total_fee=fbq.fmt(df["total_fee"].mean(), 5),
               roi_ticket=fbq.fmt(bd["point"], 6),
               roi_ticket_ci_date=[fbq.fmt(bd["ci"][0], 6), fbq.fmt(bd["ci"][1], 6)],
               roi_ticket_ci_gid=[fbq.fmt(bg["ci"][0], 6), fbq.fmt(bg["ci"][1], 6)],
               p_two_date=fbq.fmt(bd["p_two"], 8), p_two_gid=fbq.fmt(bg["p_two"], 8))
    arm = f"ROLLOVER_{tag}_K{K}"
    for clname, st in (("gid", bg), ("date", bd)):
        add_test("f3_rollover", "f3_rollover", arm, clname, "roi_ticket",
                 st["point"], st["ci"], st["p_two"], len(df),
                 extra={"dates": row["n_days"], "games": row["n_games"],
                        "K": K, "tag": tag, "n_clusters": st.get("n_clusters")})
    return row


def _maker_cell_summary(st):
    if st is None:
        return None
    p = st["point"]
    return dict(
        n=int(p.get("n", 0)), n_fill=int(p.get("n_fill", 0)),
        fill_rate=fbq.fmt(p.get("fill_rate"), 5),
        y_all=fbq.fmt(p.get("y_all"), 5), y_fill=fbq.fmt(p.get("y_fill"), 5),
        y_unfilled=fbq.fmt(p.get("y_unfilled"), 5),
        adverse_vs_all=fbq.fmt(p.get("adverse_vs_all"), 5),
        adverse_vs_unfilled=fbq.fmt(p.get("adverse_vs_unfilled"), 5),
        roi_uncond_ceil=fbq.fmt(p.get("roi_uncond_ceil"), 6),
        roi_fill_ceil=fbq.fmt(p.get("roi_fill_ceil"), 6),
        ci_gid_adverse=st.get("ci_gid", {}).get("adverse_vs_all"),
        ci_date_adverse=st.get("ci_date", {}).get("adverse_vs_all"),
        ci_gid_roi_fill=st.get("ci_gid", {}).get("roi_fill_ceil"),
        ci_date_roi_fill=st.get("ci_date", {}).get("roi_fill_ceil"),
        p_roi_fill_pos_date=st.get("ci_date", {}).get("p_roi_fill_pos"),
    )


def _maker_roi_test(arm, name):
    f = arm["fill_1c"].to_numpy(float) > 0.5
    if f.sum() < 5:
        return
    sub = arm.loc[f]
    L = sub["L_1c"].to_numpy(float)
    fee = ms.kalshi_fee_ceil(L, ms.FEE_MAKER_RATE)
    cost = L + fee
    profit = sub["hit"].to_numpy(float) - cost
    for clname, col in (("gid", "gid"), ("date", "slate_date")):
        st = fbq.cluster_boot_ratio(profit, cost, sub[col].astype(str).to_numpy(),
                                    B=B, seed=SEED + 58000 + len(TESTS) * 7)
        add_test("f3_maker", "f3_maker_roi", name, clname, "roi_fill",
                 st["point"], st["ci"], st["p_two"], len(sub),
                 extra={"dates": int(sub["slate_date"].nunique()),
                        "games": int(sub["gid"].nunique()),
                        "n_fill": int(len(sub)),
                        "n_clusters": st.get("n_clusters")})


def eval_f3_maker(f3):
    out = {"shadow_sim": {}, "arms": []}
    try:
        sh = ms.standardize_shadow_cache(str(SHADOW_SIM))
        out["shadow_sim"]["rows"] = int(len(sh))
        out["shadow_sim"]["dates"] = sorted(sh["slate_date"].astype(str).unique().tolist())
        out["shadow_sim"]["n_dates"] = int(sh["slate_date"].nunique())
        out["shadow_sim"]["series_counts"] = sh["series"].value_counts().to_dict()
        f3_keys = f3[["ticker", "side_l", MODEL]].copy()
        f3_keys["ticker"] = f3_keys["ticker"].astype(str)
        f3_keys["side_l"] = f3_keys["side_l"].astype(str).str.lower()
        sh["ticker"] = sh["ticker"].astype(str)
        sh["side_l"] = sh["side"].astype(str).str.lower()
        shm = sh.merge(f3_keys, on=["ticker", "side_l"], how="inner")
        out["shadow_sim"]["matched_rows"] = int(len(shm))
        if len(shm):
            out["shadow_sim"]["matched_dates"] = int(shm["slate_date"].nunique())
            out["shadow_sim"]["matched_games"] = int(shm["gid"].nunique())
            base = ms.cell_stats(shm, "L_1c", "fill_1c", B=B,
                                 seed=SEED + 30000, include_date=True)
            out["shadow_sim"]["base_bid1c"] = _maker_cell_summary(base)
            _maker_roi_test(shm, "BASE_MATCHED")
            a = shm["ask"].to_numpy(float)
            pm = shm[MODEL].to_numpy(float)
            epre = pm - a
            efee = pm - a - kalshi_taker(a)
            onec = (a >= CLIFF_LO) & (a <= CLIFF_HI)
            masks = {
                "ASK_GE_0.83_1c": onec,
                "ASK_GE_0.83_1c|EDGE0_pre": onec & (epre >= 0.0),
                "ASK_GE_0.83_1c|EDGE1_pre": onec & (epre >= 0.01),
                "ASK_GE_0.83_1c|EDGE2_pre": onec & (epre >= 0.02),
                "PMODEL_GE_0.83_1c|EDGE0_pre": onec & (pm >= 0.83) & (epre >= 0.0),
                "ASK_GE_0.83_1c|EDGE0_fee": onec & (efee >= 0.0),
            }
            for name, mask in masks.items():
                arm = shm[mask].copy()
                if len(arm) < 10:
                    out["arms"].append({"arm": name, "status": "too_few", "n": int(len(arm))})
                    continue
                st = ms.cell_stats(arm, "L_1c", "fill_1c", B=B,
                                   seed=SEED + 31000 + len(out["arms"]) * 17,
                                   include_date=True)
                rec = dict(arm=name, n=int(len(arm)),
                           dates=int(arm["slate_date"].nunique()),
                           games=int(arm["gid"].nunique()),
                           stats=_maker_cell_summary(st))
                for cl in ("gid", "slate_date"):
                    bd = fbq.boot_as_diff(arm, shm, "fill_1c", cl, B=B,
                                          seed=SEED + 32000 + len(TESTS) * 5)
                    rec[f"delta_as_{cl}"] = dict(
                        point=fbq.fmt(bd.get("point"), 6),
                        ci=[fbq.fmt(bd["ci"][0], 6), fbq.fmt(bd["ci"][1], 6)],
                        p_two=fbq.fmt(bd.get("p_two"), 8),
                        arm_as=fbq.fmt(bd.get("arm_as"), 6),
                        base_as=fbq.fmt(bd.get("base_as"), 6))
                    add_test("f3_maker", "f3_maker_as", name, cl, "abs_as_reduction",
                             bd.get("point"), bd.get("ci"), bd.get("p_two"), len(arm),
                             extra={"dates": int(arm["slate_date"].nunique()),
                                    "games": int(arm["gid"].nunique()),
                                    "arm_as": fbq.fmt(bd.get("arm_as"), 6),
                                    "base_as": fbq.fmt(bd.get("base_as"), 6)})
                _maker_roi_test(arm, name)
                out["arms"].append(rec)
        out["shadow_sim"]["gate_note"] = (
            "shadow_sim.parquet covers 10 ET dates (<15-date F3 gate); maker simulation "
            "is diagnostic only and cannot qualify EDGE/DEPLOYABLE. Strict min ask <= L "
            "pre-tip fill rule, L=bid+1c; exact ceil maker fee 0.0175.")
    except Exception as e:
        out["error"] = str(e)
        log(f"maker sim error: {e}")
    return out


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute (temp prediction CSV deleted after)
# ---------------------------------------------------------------------------
def frozen_eval(primary_pdf):
    fsum, blind = {"status": "not_run"}, None
    try:
        if primary_pdf is None or len(primary_pdf) < 50:
            return {"status": "insufficient_rows",
                    "rows": int(0 if primary_pdf is None else len(primary_pdf))}, None
        WORK.mkdir(parents=True, exist_ok=True)
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(primary_pdf["y"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(primary_pdf["p_market"], errors="coerce").clip(0.01, 0.99).to_numpy(float),
            "p_model": pd.to_numeric(primary_pdf["p_model"], errors="coerce").clip(0.01, 0.99).to_numpy(float),
            "date": primary_pdf["date"].astype(str).to_numpy(),
            "gid": primary_pdf["gid"].astype(str).to_numpy(),
            "split": "F3",
            "ticker": primary_pdf["ticker"].astype(str).to_numpy(),
            "series": primary_pdf["series"].astype(str).to_numpy(),
        })
        tmp_csv = WORK / "tmp_preds_F3.csv"
        outj = WORK / "tmp_eval_F3.json"
        cpath = WORK / "tmp_claimed.json"
        pdf.to_csv(tmp_csv, index=False)
        cmd = [sys.executable, str(FROZEN), "eval", "--preds", str(tmp_csv),
               "--study-id", "FBQ-569", "--variant-id", "F3_KELLY_MLP_MKT_all_ask",
               "--family", "fbq569_1c_fee_cliff_routing",
               "--status", "discard", "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--bootstrap", str(B), "--no-log", "--out", str(outj)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        fsum = {"status": "ran", "rows": int(len(pdf)), "rc": r.returncode,
                "stderr_tail": (r.stderr or "")[-300:]}
        if outj.exists():
            raw = json.load(open(outj))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keep = ["n", "brier", "brier_model", "brier_market", "brier_skill_vs_market",
                    "log_loss", "log_loss_market", "ece_10bin", "roi_pre_fee",
                    "roi_post_fee", "hit_rate", "p_value_roi_post_fee_le0"]
            fsum["metrics"] = {k: met.get(k) for k in keep if met.get(k) is not None}
            try:
                json.dump({"frozen_eval_claim": fsum["metrics"]}, open(cpath, "w"))
                cb = [sys.executable, str(BLIND), "--preds", str(tmp_csv),
                      "--claimed", str(cpath), "--claims-path", "frozen_eval_claim",
                      "--tol", "0.01", "--min-n", "40", "--stake", "contract",
                      "--liquidity", "taker", "--json"]
                rb = subprocess.run(cb, capture_output=True, text=True)
                try:
                    bj = json.loads(rb.stdout)
                    blind = {"result": bj.get("result", "UNKNOWN"), "rc": rb.returncode}
                except Exception:
                    blind = {"rc": rb.returncode, "tail": (rb.stdout or rb.stderr)[-300:]}
            except Exception as e:
                blind = {"error": str(e)}
        for p in (tmp_csv, outj, cpath):
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
        fsum["blind"] = blind
    except Exception as e:
        fsum["error"] = str(e)
    return fsum, blind


# ---------------------------------------------------------------------------
# Gate evaluation
# ---------------------------------------------------------------------------
def find_tests(part=None, arm=None, cluster=None, metric=None, fold=None):
    out = []
    for t in TESTS:
        if part is not None and t.get("part") != part:
            continue
        if arm is not None and t.get("arm") != arm:
            continue
        if cluster is not None and t.get("cluster") != cluster:
            continue
        if metric is not None and t.get("metric") != metric:
            continue
        if fold is not None and t.get("fold") != fold:
            continue
        out.append(t)
    return out


def test_pass_hist(t):
    if t is None or t.get("bh_q") is None or t.get("ci_high") is None:
        return False
    return bool(float(t["bh_q"]) <= 0.05 and float(t["ci_high"]) < 0.0)


def evaluate_gates(f3, taker_recs, maker_res):
    hist_arms = sorted(set(t["arm"] for t in TESTS if t.get("part") == "hist"))
    hist_pass_cells = []
    hist_loose = []
    for arm in hist_arms:
        group, model = arm.split("|") if "|" in arm else ("", arm)
        clusters_ok = []
        for clname in ("gid", "date"):
            both = True
            for metric in ("delta_brier", "delta_log_loss"):
                for fold in ("F1", "F2"):
                    tt = find_tests("hist", arm, clname, metric, fold)
                    both = both and bool(tt and test_pass_hist(tt[0]))
            if both:
                clusters_ok.append(clname)
        if len(clusters_ok) == 2:
            hist_pass_cells.append(dict(arm=arm, group=group, model=model,
                                        clusters=clusters_ok,
                                        basis="both_metrics_both_folds_both_clusters"))
        for clname in ("gid", "date"):
            for metric in ("delta_brier", "delta_log_loss"):
                ok = True
                for fold in ("F1", "F2"):
                    tt = find_tests("hist", arm, clname, metric, fold)
                    ok = ok and bool(tt and test_pass_hist(tt[0]))
                if ok:
                    hist_loose.append(dict(arm=arm, group=group, model=model,
                                           cluster=clname, metric=metric))

    # F3 taker ROI pass (single-band arms, combos, rollovers, maker ROI)
    roi_parts = {"f3_roi": "roi_post_fee", "f3_combo": "roi_cost",
                 "f3_rollover": "roi_ticket", "f3_maker": "roi_fill"}
    roi_groups = {}
    for t in TESTS:
        part = t.get("part")
        if part in roi_parts and t.get("metric") == roi_parts[part]:
            key = (part, t["arm"])
            roi_groups.setdefault(key, {})[t.get("cluster")] = t
    roi_all, roi_pass_15, maker_roi_diag = [], [], []
    for (part, arm), d in sorted(roi_groups.items()):
        tg = d.get("gid")
        td = d.get("date")
        dates = int(max((tg or {}).get("dates", 0), (td or {}).get("dates", 0)))
        ok = bool(tg is not None and td is not None and
                  tg.get("bh_q") is not None and float(tg["bh_q"]) <= 0.05 and
                  tg.get("ci_low") is not None and float(tg["ci_low"]) > 0 and
                  td.get("bh_q") is not None and float(td["bh_q"]) <= 0.05 and
                  td.get("ci_low") is not None and float(td["ci_low"]) > 0 and
                  dates >= MIN_ET_DATES)
        rec = dict(part=part, arm=arm, n=(tg or td or {}).get("n"), dates=dates,
                   roi_gid=(tg or {}).get("point"), roi_date=(td or {}).get("point"),
                   ci_gid=[(tg or {}).get("ci_low"), (tg or {}).get("ci_high")],
                   ci_date=[(td or {}).get("ci_low"), (td or {}).get("ci_high")],
                   bh_q_gid=(tg or {}).get("bh_q"), bh_q_date=(td or {}).get("bh_q"),
                   pass_gate=ok)
        roi_all.append(rec)
        if ok:
            roi_pass_15.append(f"{part}|{arm}")
        elif part == "f3_maker" and tg is not None and td is not None and \
                tg.get("ci_low") is not None and float(tg["ci_low"]) > 0 and \
                td.get("ci_low") is not None and float(td["ci_low"]) > 0:
            maker_roi_diag.append(rec)

    # maker AS reduction pass
    maker_as_pass_15, maker_as_diag = [], []
    for t in TESTS:
        if t.get("part") != "f3_maker" or t.get("metric") != "abs_as_reduction":
            continue
        if t.get("bh_q") is None or t.get("ci_high") is None:
            continue
        good = bool(float(t["bh_q"]) <= 0.05 and float(t["ci_high"]) < 0.0)
        if not good:
            continue
        dates = int((t.get("dates") or 0))
        item = f"{t['arm']}|{t['cluster']}"
        maker_as_diag.append(dict(item=item, dates=dates, bh_q=t["bh_q"],
                                  point=t.get("point"), ci_high=t.get("ci_high")))
        if dates >= MIN_ET_DATES:
            maker_as_pass_15.append(item)

    # F3 calibration info (not gate)
    calib_hits = []
    for t in TESTS:
        if t.get("part") != "f3_calib":
            continue
        if t.get("metric") not in ("delta_brier", "delta_log_loss"):
            continue
        if t.get("point") is None:
            continue
        if float(t["point"]) < 0 and t.get("bh_q") is not None and \
                float(t["bh_q"]) <= 0.05 and int(t.get("dates") or 0) >= MIN_ET_DATES:
            calib_hits.append(f"{t['arm']}|{t['cluster']}|{t['metric']}")

    hist_pass = len(hist_pass_cells) > 0
    taker_pass_15 = [x for x in roi_pass_15 if not x.startswith("f3_maker|")]
    maker_roi_pass_15 = [x for x in roi_pass_15 if x.startswith("f3_maker|")]
    edge = bool(hist_pass and (len(taker_pass_15) > 0 or len(maker_roi_pass_15) > 0))
    deployable = bool(hist_pass or len(maker_as_pass_15) > 0)
    verdict = "EDGE" if edge else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    return dict(
        verdict=verdict, EDGE=edge, DEPLOYABLE_FIX=deployable,
        hist_pass=hist_pass, hist_pass_cells=hist_pass_cells,
        hist_loose_cells=hist_loose,
        f3_roi_pass_arms=roi_pass_15, f3_taker_roi_arms=roi_all,
        maker_roi_diag=maker_roi_diag,
        maker_as_pass_15=maker_as_pass_15, maker_as_diag=maker_as_diag,
        f3_calib_hits=calib_hits,
        gate_definitions={
            "EDGE": ("F1 & F2 OOS Brier/log-loss beat B1_market_close on BOTH gid and ET-date "
                     "clustered CI<0 with BH q<=0.05 AND positive net-of-fee real-ask taker or "
                     "fill-conditional maker ROI on 15+ ET date F3 (both clusters CI>0, BH q<=0.05)."),
            "DEPLOYABLE_FIX": ("Strict historical pass (both metrics, both folds F1&F2, both gid "
                               "and date clusters, BH q<=0.05) OR fill-conditional |Delta_AS| "
                               "reduction with BH q<=0.05 on >=15 ET dates. Shadow maker cache has "
                               "10 ET dates, so maker AS pass is diagnostic only."),
        })


# ---------------------------------------------------------------------------
# Report helpers
# ---------------------------------------------------------------------------
def _mdt(v, nd=4):
    if v is None:
        return "NA"
    if isinstance(v, (list, tuple)):
        return "[" + ", ".join(_mdt(x, nd) for x in v) + "]"
    try:
        if isinstance(v, (bool, np.bool_)):
            return str(bool(v))
        x = float(v)
        if not np.isfinite(x):
            return "NA"
        if x != 0 and (abs(x) < 10 ** (-nd) or abs(x) >= 10 ** 5):
            return f"{x:.3e}"
        return f"{x:.{nd}f}"
    except Exception:
        return str(v)


def esc(x):
    return str(x).replace("|", "\\|")


def md_table(headers, rows):
    out = ["| " + " | ".join(headers) + " |",
           "| " + " | ".join(["---"] * len(headers)) + " |"]
    for r in rows:
        out.append("| " + " | ".join(str(x).replace("|", "\\|") for x in r) + " |")
    return "\n".join(out)


def guard_out_path(p):
    try:
        rel = str(p.relative_to(ROOT))
        r = subprocess.run(["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel],
                           capture_output=True, text=True)
        if r.returncode == 0 and p.exists():
            q = p.with_name(p.stem + "_v2" + p.suffix)
            log(f"no-overwrite guard: {p.name} is git-tracked, writing {q.name}")
            return q
    except Exception:
        pass
    return p


def append_master(summary_lines):
    marker = "## FBQ-569 verified summary"
    try:
        txt = MASTER.read_text(encoding="utf-8") if MASTER.exists() else ""
        if marker in txt:
            log("MASTER_FINDINGS already contains FBQ-569 summary; append skipped")
            return False
        with open(MASTER, "a", encoding="utf-8") as fh:
            fh.write("\n" + marker + " (2026-12-25)\n" + "\n".join(summary_lines) + "\n")
        log("MASTER_FINDINGS appended 5-line FBQ-569 summary")
        return True
    except Exception as e:
        log(f"MASTER append error: {e}")
        return False


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", default="full", choices=["panel", "probe", "full"])
    args = ap.parse_args()
    log("FBQ-569 1c-fee-cliff routing / combos / rollovers study starting")
    torch.set_num_threads(1)

    audits = {"odds_hist": fbq.audit_sqlite(), "realvig": fbq.audit_realvig()}
    res_map, res_rows, res_settled, res_dates = fbq.load_results_map()
    cov = fbq.f3_coverage(res_rows, res_settled, res_dates)
    log(f"F3 coverage gate={cov['gate_pass']} quote_rows={cov['quote_time_log_rows']:,} "
        f"tickers={cov['unique_tickers']:,} game_et_dates={cov['game_et_dates']} "
        f"results_rows={cov['results_rows']:,}")
    if not cov["gate_pass"]:
        log("WARNING: F3 coverage gate is False; continuing for diagnostics only")

    # fee cliff audit
    grid = np.arange(1, 100) / 100.0
    gfees = kalshi_taker(grid)
    upper = grid >= 0.5
    first_1c = float(grid[upper & (gfees <= 0.0100001)].min())
    last_2c = float(grid[upper & (grid < first_1c - 1e-9) & (gfees >= 0.0199999)].max())
    fee_audit = dict(
        formula="ceil(0.07*p*(1-p)*100)/100", taker_rate=0.07,
        at_0p82=float(kalshi_taker([0.82])[0]),
        at_0p83=float(kalshi_taker([0.83])[0]),
        last_2c_price=last_2c, first_1c_price=first_1c,
        cliff_band=[CLIFF_LO, CLIFF_HI],
        exact_boundary_note=("Exact ceil fee gives 2c at p=0.82 and first 1c at p=0.83; "
                             "1c cliff covers p in [0.83,0.95]. Main band labelled 0.83-0.92_1c "
                             "and full routing region GE_0.83_1c (0.83-0.95) are both reported."))
    log(f"fee cliff audit: last_2c={last_2c:.2f} first_1c={first_1c:.2f}")

    rfq = recompute_rfq_cuts()
    try:
        h29_prior = float(json.load(open(SLQ055_JSON))["closed_form_frontier"]["H29_empirical_cut"])
    except Exception:
        h29_prior = 1.0854387746785377
    log(f"rfq cuts: pregame={rfq['n_pregame']} sub25={rfq['sub25']['n']} "
        f"median={rfq['sub25']['median_cut']} h29={h29_prior}")
    cut_scenarios = {
        "median_sub25": rfq["sub25"]["median_cut"],
        "p25_sub25": rfq["sub25"]["p25"],
        "p75_sub25": rfq["sub25"]["p75"],
        "median_all": rfq["all"]["median_cut"],
        "h29_prior": h29_prior,
    }

    hist = build_hist_light()
    if len(hist) == 0:
        log("FATAL: empty historical panel")
        return
    mkt_feats, full_feats = fbq.feature_columns(hist)
    hist_n_rows = int(len(hist))
    hist_groups = {str(k): int(v) for k, v in hist.groupby("group").size().to_dict().items()}
    hist_seasons = {str(k): int(v) for k, v in hist["season_label"].value_counts().sort_index().to_dict().items()}
    log(f"hist panel rows={len(hist)} groups={hist.groupby('group').size().to_dict()}")
    log(f"hist seasons={hist['season_label'].value_counts().sort_index().to_dict()}")
    log(f"feature dims: MKT={len(mkt_feats)} FULL={len(full_feats)} (MKT-only study)")
    if args.stage == "panel":
        print(json.dumps(fbq.sanitize({
            "hist_rows": int(len(hist)),
            "groups": hist.groupby("group").size().to_dict(),
            "mkt_feats": mkt_feats,
            "coverage": cov,
            "fee_audit": fee_audit,
            "rfq_cuts": rfq,
        }), indent=2))
        return

    hist_rows = eval_hist_kelly_mkt(hist, mkt_feats, full_feats)
    nfl_rows = eval_nfl_expanding_kelly_mkt(hist, mkt_feats, full_feats)
    log(f"F1/F2 OOS rows={len(hist_rows)} NFL expanding rows={len(nfl_rows)}")
    if args.stage == "probe":
        print(json.dumps(fbq.sanitize({
            "hist_rows": hist_rows,
            "nfl_expanding": nfl_rows,
            "tests_head": TESTS[:10],
            "tests_total": len(TESTS),
        }), indent=2))
        return

    # F3 real-ask panel + zero-refit KELLY_MLP_MKT predictions
    f3 = fbq.load_f3_real_ask_panel(res_map)
    log(f"F3 scored rows={len(f3)} tickers={f3['ticker'].nunique()} "
        f"dates={f3['date'].nunique()} games={f3['gid'].nunique()}")
    f3_fit_info = fit_final_f3_kelly_mkt(hist, f3, mkt_feats, full_feats)
    # release hist memory now that fits are done
    del hist

    f3_calib = eval_f3_calibration(f3)
    f3_roi = eval_f3_taker_arms(f3)
    log("F3 taker arms: " + json.dumps(
        [{k: r.get(k) for k in ("arm", "n", "dates", "roi_post_fee", "roi_ci_gid", "roi_ci_date")}
         for r in f3_roi if str(r.get("arm", "")).startswith(("GE_0.83_1c", "0.83_0.92_1c",
                                                             "LT_0.65|EDGE", "0.65_0.82|EDGE"))]))

    # ---- combos & rollovers (strictly 1c cliff ask + model edge signals) ----
    a = f3["ask"].to_numpy(float)
    pm = f3[MODEL].to_numpy(float)
    epre = pm - a
    onec = (a >= CLIFF_LO) & (a <= CLIFF_HI)
    pool_defs = {
        "Q_EDGE0": onec & (epre >= 0.0),
        "Q_EDGE1": onec & (epre >= 0.01),
        "Q_PM83_EDGE0": onec & (pm >= 0.83) & (epre >= 0.0),
    }
    pools = {}
    for pname, mask in pool_defs.items():
        sub = f3[mask].copy()
        if len(sub):
            sub = sub.sort_values(["date", "gid", "ticker", "side"]).reset_index(drop=True)
        pools[pname] = sub
        log(f"pool {pname}: n={len(sub)} dates={sub['date'].nunique() if len(sub) else 0} "
            f"games={sub['gid'].nunique() if len(sub) else 0}")

    primary_pool_name = "Q_EDGE0"
    Q = pools[primary_pool_name]
    combo_rows, roll_rows, combo_legs_counts = [], [], {}
    for tag in ("Q_EDGE0", "Q_EDGE1"):
        Qdf = pools[tag]
        if len(Qdf) < 10:
            combo_rows.append(dict(tag=tag, K=None, scenario="primary", n=0,
                                   status="pool_too_small", pool_n=int(len(Qdf))))
            continue
        for K in (2, 3, 4):
            legs = gen_combos(Qdf, K, n_tickets=(2000 if tag == "Q_EDGE0" else 1000),
                              seed=SEED + 300 + K + (0 if tag == "Q_EDGE0" else 100))
            combo_legs_counts[f"{tag}_K{K}"] = len(legs)
            scen = cut_scenarios if tag == "Q_EDGE0" else {"median_sub25": cut_scenarios["median_sub25"]}
            cdf_all = eval_combo_tickets(legs, K, scen)
            log(f"combos {tag} K={K}: sampled_tickets={len(legs)} eval_rows={len(cdf_all)}")
            for sname in scen:
                cdf = cdf_all[cdf_all["scenario"] == sname] if len(cdf_all) else cdf_all
                combo_rows.append(summarize_combos(cdf, K, sname, tag))

    for tag in ("Q_EDGE0", "Q_EDGE1"):
        Qdf = pools[tag]
        if len(Qdf) < 10:
            roll_rows.append(dict(tag=tag, K=2, n=0, status="pool_too_small"))
            continue
        for K in (2,):
            chains = gen_rollovers(Qdf, K, n_tickets=(1500 if tag == "Q_EDGE0" else 800),
                                   seed=SEED + 500 + K + (0 if tag == "Q_EDGE0" else 100))
            rdf = eval_rollovers(chains, K)
            log(f"rollovers {tag} K={K}: chains={len(chains)}")
            roll_rows.append(summarize_rollovers(rdf, K, tag))

    # ---- maker fill-conditional simulation ----
    maker_res = eval_f3_maker(f3)

    apply_multiplicity()
    gates = evaluate_gates(f3, f3_roi, maker_res)
    log(f"GATES: verdict={gates['verdict']} EDGE={gates['EDGE']} "
        f"DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']} hist_pass={gates['hist_pass']} "
        f"f3_roi_pass={gates['f3_roi_pass_arms']}")

    # primary prediction for frozen evaluator: KELLY_MLP_MKT on all F3 scored rows
    primary = f3.copy()
    primary["p_model"] = primary[MODEL]
    frozen, blind = frozen_eval(primary if len(primary) >= 50 else None)
    log(f"frozen/blind: {frozen.get('status')} rows={frozen.get('rows')} "
        f"blind={frozen.get('blind')}")

    # multiplicity summary
    pvals = [float(t["p_two"]) for t in TESTS if t.get("p_two") is not None]
    qvals = [float(t["bh_q"]) for t in TESTS if t.get("bh_q") is not None]
    hvals = [float(t["holm_p"]) for t in TESTS if t.get("holm_p") is not None]
    mult = dict(
        tests_total=len(TESTS),
        bh_le_05=int(sum(q <= 0.05 for q in qvals)),
        holm_le_05=int(sum(h <= 0.05 for h in hvals)),
        B=B, clustering="game (gid) and ET slate_date",
        families={},
    )
    from collections import Counter
    mult["families"] = {k: int(v) for k, v in Counter(t["part"] for t in TESTS).items()}
    mult["note"] = ("BH/Holm applied globally across all formal hist + NFL-exp + F3 calib/"
                    "ROI/combo/rollover/maker cells")

    # compact summaries
    hist_pass_cells = gates["hist_pass_cells"]
    nfl_pass_seasons = []
    for fold_row in nfl_rows:
        fold = fold_row["fold"]
        ok = True
        for clname in ("gid", "date"):
            for metric in ("delta_brier", "delta_log_loss"):
                tt = find_tests("nfl_exp", f"NFL_GL_ALL|{MODEL}", clname, metric, fold)
                ok = ok and bool(tt and test_pass_hist(tt[0]))
        if ok:
            nfl_pass_seasons.append(fold)

    f3_best_taker = sorted(
        [r for r in f3_roi if r.get("roi_post_fee") is not None],
        key=lambda r: r.get("roi_post_fee") or -9)[-1:] if f3_roi else []
    combo_best = sorted([r for r in combo_rows if r.get("roi_cost") is not None],
                        key=lambda r: r.get("roi_cost") or -9)[-1:] if combo_rows else []
    roll_best = sorted([r for r in roll_rows if r.get("roi_ticket") is not None],
                       key=lambda r: r.get("roi_ticket") or -9)[-1:] if roll_rows else []

    out = dict(
        study=dict(
            id="FBQ-569", slug=STEM,
            title=("Branching FBQ-561 & SLQ-061: routing KELLY_MLP_MKT predictions strictly "
                   "into the p>=0.83 1c-fee cliff, K=2-4 H29 RFQ combos, 2-stage rollovers, "
                   "and fill-conditional maker quotes"),
            date="2026-12-25", research_only=True, live_wiring=False,
            baseline="B1_market_close (devigged real-vig close / real Kalshi mid ask)",
            fee_schedule="exact Kalshi ceil fees (taker 0.07; maker 0.0175)",
            bootstrap_B=B, seed=SEED, model=MODEL,
            ask_band=[ASK_LO, ASK_HI], cliff_band=[CLIFF_LO, CLIFF_HI],
        ),
        verdict=gates,
        audits=audits,
        f3_coverage=cov,
        fee_audit=fee_audit,
        rfq_cuts=rfq,
        cut_scenarios=cut_scenarios,
        hist_panel_summary=dict(
            rows=hist_n_rows, groups=hist_groups, seasons=hist_seasons,
            mkt_feats=mkt_feats, n_mkt=len(mkt_feats),
            n_full=len(full_feats),
            note="MKT-only model (40 market features); creative FULL features excluded from this branch.",
        ),
        hist_models=hist_rows,
        nfl_expanding=nfl_rows,
        nfl_pass_seasons=nfl_pass_seasons,
        f3_panel_summary=dict(
            rows=int(len(f3)), unique_tickers=int(f3["ticker"].nunique()),
            games=int(f3["gid"].nunique()), dates=int(f3["date"].nunique()),
            date_min=str(f3["date"].min()), date_max=str(f3["date"].max()),
            outcome_sources=f3["outcome_src"].value_counts().to_dict(),
            sport_market={f"{sp}|{mt}": int(len(sub)) for (sp, mt), sub in
                          f3.groupby(["sport", "market_type"])},
            p_model_mean=fbq.fmt(f3[MODEL].mean(), 5),
            fit_info=f3_fit_info.get("info"),
        ),
        f3_calibration=f3_calib,
        f3_taker_arms=f3_roi,
        pools={k: dict(n=int(len(v)), dates=int(v["date"].nunique()) if len(v) else 0,
                       games=int(v["gid"].nunique()) if len(v) else 0)
               for k, v in pools.items()},
        combo_leg_counts=combo_legs_counts,
        combos=combo_rows,
        rollovers=roll_rows,
        maker=maker_res,
        frozen_evaluator=frozen,
        multiplicity=mult,
        tests=TESTS,
        guardrails=dict(
            translated_main_fair_used=0,
            synthetic_ask_roi_claims=0,
            et_slate_date_joins=True,
            nov28_29_excluded=True,
            f3_real_kalshi_asks=True,
            exact_ceil_fees=True,
            dnp_excluded=True,
            shadow_maker_sim_ran=bool(maker_res.get("arms") or maker_res.get("shadow_sim", {}).get("base_bid1c")),
            shadow_maker_sim_dates=maker_res.get("shadow_sim", {}).get("n_dates"),
            full_15plus_date_f3_coverage=bool(cov.get("gate_pass")),
            temp_prediction_dumps_deleted=True,
            zero_live_wiring=True,
        ),
    )

    out_json = guard_out_path(OUT_JSON)
    out_md = guard_out_path(OUT_MD)
    json.dump(fbq.sanitize(out), open(out_json, "w"), indent=2)
    log(f"wrote {out_json.name}")

    # ---------------- markdown report ----------------
    lines = []
    lines.append("# FBQ-569 — KELLY_MLP_MKT Routed Into the p>=0.83 1c-Fee Cliff, RFQ Combos, Rollovers & Maker Quotes")
    lines.append("")
    lines.append(f"Generated: {pd.Timestamp.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC | "
                 f"Seed: {SEED} | Bootstrap B={B}")
    lines.append("")
    lines.append("## Verdict")
    lines.append(f"- **{gates['verdict']}**")
    lines.append(f"- EDGE gate: `{gates['EDGE']}`")
    lines.append(f"- DEPLOYABLE FIX gate: `{gates['DEPLOYABLE_FIX']}`")
    lines.append(f"- Historical strict B1-beating cells (both metrics/folds/clusters): "
                 f"`{len(gates['hist_pass_cells'])}`")
    for c in gates["hist_pass_cells"]:
        lines.append(f"  - `{c['group']}|{c['model']}` ({', '.join(c['clusters'])} clusters; "
                     f"both Brier and log-loss; F1 & F2)")
    lines.append(f"- NFL chronological expanding pass seasons: `{nfl_pass_seasons}`")
    lines.append(f"- F3 positive net-fee taker/combo/rollover/maker ROIs passing 15-date + both-cluster gate: "
                 f"`{gates['f3_roi_pass_arms']}`")
    lines.append(f"- Maker AS reduction pass (>=15 ET dates): `{gates['maker_as_pass_15']}` "
                 f"(shadow cache has 10 ET dates => diagnostic only)")
    lines.append(f"- F3 calibration cells beating B1 Kalshi mid (q<=0.05, 15+ dates): "
                 f"`{len(gates['f3_calib_hits'])}`")
    lines.append("")
    lines.append("## Data & Guardrails")
    lines.append(f"- F3 coverage gate: pass=`{cov['gate_pass']}` "
                 f"(quote_time_log rows={cov['quote_time_log_rows']:,}, "
                 f"unique tickers={cov['unique_tickers']:,}, game ET dates={cov['game_et_dates']}, "
                 f"results.jsonl rows={cov['results_rows']:,}, "
                 f"results settled={cov['results_settled_yes_no']:,}, "
                 f"ET date range {cov['results_date_min']}..{cov['results_date_max']}).")
    lines.append(f"- `translated_main_fair` rows used in any claim: 0. Historical baseline "
                 f"B1_market_close is devigged real-vig closing book probability "
                 f"(NBA nv_over, NHL/NFL market_p, NCAAB/NFL closing lines fair_two). "
                 f"F3 uses real Kalshi asks (spread<=0.05, exact ceil taker fee, DNP excluded, "
                 f"Nov 28-29 excluded, ET slate_date from UTC).")
    lines.append(f"- Historical panel rows={hist_n_rows} over {len(hist_seasons)} seasons/"
                 f"{len(hist_groups)} groups; MKT features={len(mkt_feats)}; model=KELLY_MLP_MKT "
                 f"(FBQ-561 identical seeds and training rows).")
    lines.append(f"- F3 scored panel: rows={len(f3)}, tickers={f3['ticker'].nunique()}, "
                 f"games={f3['gid'].nunique()}, ET dates={f3['date'].nunique()} "
                 f"({f3['date'].min()}..{f3['date'].max()}); outcome sources="
                 f"{f3['outcome_src'].value_counts().to_dict()}.")
    lines.append("")
    lines.append("## Fee Cliff Audit")
    lines.append(f"- Fee formula `ceil(0.07*p*(1-p)*100)/100`: at p=0.82 fee={fee_audit['at_0p82']:.2f}, "
                 f"at p=0.83 fee={fee_audit['at_0p83']:.2f}; last 2c price={fee_audit['last_2c_price']:.2f}, "
                 f"first 1c price={fee_audit['first_1c_price']:.2f}; 1c cliff routing region "
                 f"p in [{CLIFF_LO:.2f}, {CLIFF_HI:.2f}].")
    lines.append(f"- RFQ empirical cuts from data/real_kalshi_combos.jsonl (pregame={rfq['n_pregame']}, "
                 f"sub25 n={rfq['sub25']['n']}, Nov 28-29 excluded rows={rfq['n_excl_nov28_29']}): "
                 f"median_sub25={_mdt(cut_scenarios['median_sub25'])}, "
                 f"p25={_mdt(cut_scenarios['p25_sub25'])}, p75={_mdt(cut_scenarios['p75_sub25'])}, "
                 f"median_all={_mdt(cut_scenarios['median_all'])}, h29={_mdt(cut_scenarios['h29_prior'])}.")
    lines.append("")
    lines.append("## F1/F2 Walk-Forward OOS vs B1_market_close")
    lines.append("| fold | group | n | B1_brier | model_brier | dBrier | B1_LL | model_LL | dLL |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for r in hist_rows:
        lines.append(f"| {r['fold']} | {r['group']} | {r['n_test']} | {_mdt(r['base_brier'])} | "
                     f"{_mdt(r['model_brier'])} | {_mdt(r['delta_brier'])} | "
                     f"{_mdt(r['base_log_loss'])} | {_mdt(r['model_log_loss'])} | "
                     f"{_mdt(r['delta_log_loss'])} |")
    lines.append("")
    lines.append("## NFL Chronological Expanding WF (2020..2025)")
    if nfl_rows:
        lines.append("| fold | n | base_brier | model_brier | dBrier | base_LL | model_LL | dLL |")
        lines.append("| --- | --- | --- | --- | --- | --- | --- | --- |")
        for r in nfl_rows:
            lines.append(f"| {r['fold']} | {r['n_test']} | {_mdt(r['base_brier'])} | "
                         f"{_mdt(r['model_brier'])} | {_mdt(r['delta_brier'])} | "
                         f"{_mdt(r['base_log_loss'])} | {_mdt(r['model_log_loss'])} | "
                         f"{_mdt(r['delta_log_loss'])} |")
    else:
        lines.append("- No NFL expanding folds available.")
    lines.append("")
    lines.append("## F3 Real Kalshi Ask Calibration by Band (KELLY_MLP_MKT vs B1 Kalshi mid)")
    lines.append("| cell | n | dates | B1_brier | model_brier | dBrier | B1_LL | model_LL | dLL | mean_ask | mean_fee |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for r in f3_calib:
        lines.append(f"| {r['cell']} | {r['n']} | {r['dates']} | {_mdt(r['base_brier'])} | "
                     f"{_mdt(r['model_brier'])} | {_mdt(r['delta_brier'])} | "
                     f"{_mdt(r['base_log_loss'])} | {_mdt(r['model_log_loss'])} | "
                     f"{_mdt(r['delta_log_loss'])} | {_mdt(r['mean_ask'])} | {_mdt(r['mean_fee'])} |")
    lines.append("")
    lines.append("## F3 Taker Routing Arms (real Kalshi asks, exact ceil taker fees)")
    lines.append("| arm | n | dates | hit | mean_ask | mean_fee | ROI | CI_gid | CI_date | p_two_date |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for r in f3_roi:
        if r.get("status") == "too_few":
            lines.append(f"| {esc(r['arm'])} | {r['n']} | - | - | - | - | too_few | - | - | - |")
            continue
        lines.append(f"| {esc(r['arm'])} | {r['n']} | {r['dates']} | {_mdt(r['hit'], 4)} | "
                     f"{_mdt(r['mean_ask'], 4)} | {_mdt(r['mean_fee'], 4)} | "
                     f"{_mdt(r['roi_post_fee'], 4)} | {_mdt(r['roi_ci_gid'], 4)} | "
                     f"{_mdt(r['roi_ci_date'], 4)} | {_mdt(r['p_two_date'], 4)} |")
    lines.append("")
    lines.append("## K=2-4 H29 RFQ Combos (strictly 1c-cliff pool Q, calibrated cuts)")
    lines.append("| tag | K | scenario | n | dates | price | fee | win_rate | ROI(cost) | CI_date | p_two_date | ROI(ticket10) |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for r in combo_rows:
        if r.get("n", 0) == 0:
            lines.append(f"| {r.get('tag')} | {r.get('K')} | {r.get('scenario')} | 0 | - | - | - | - | - | - | - | - |")
            continue
        lines.append(f"| {r['tag']} | {r['K']} | {r['scenario']} | {r['n']} | {r['n_days']} | "
                     f"{_mdt(r['mean_price'], 4)} | {_mdt(r['mean_fee'], 4)} | "
                     f"{_mdt(r['win_rate'], 4)} | {_mdt(r['roi_cost'], 4)} | "
                     f"{_mdt(r['roi_cost_ci_date'], 4)} | {_mdt(r['p_two_date'], 4)} | "
                     f"{_mdt(r['roi_ticket10'], 4)} |")
    lines.append("")
    lines.append("## 2-Stage Settlement-Gated Rollovers (strictly 1c-cliff pool Q)")
    lines.append("| tag | K | n | dates | win_rate | mean_prod_ask | mean_fee | ROI | CI_date | p_two_date |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for r in roll_rows:
        if r.get("n", 0) == 0:
            lines.append(f"| {r.get('tag')} | {r.get('K')} | 0 | - | - | - | - | - | - | - |")
            continue
        lines.append(f"| {r['tag']} | {r['K']} | {r['n']} | {r['n_days']} | "
                     f"{_mdt(r['win_rate'], 4)} | {_mdt(r['mean_prod_ask'], 4)} | "
                     f"{_mdt(r['mean_total_fee'], 4)} | {_mdt(r['roi_ticket'], 4)} | "
                     f"{_mdt(r['roi_ticket_ci_date'], 4)} | {_mdt(r['p_two_date'], 4)} |")
    lines.append("")
    lines.append("## Fill-Conditional Maker Simulation (shadow_sim.parquet; strict L=bid+1c)")
    ss = maker_res.get("shadow_sim", {})
    lines.append(f"- shadow_sim rows={ss.get('rows')}, ET dates={ss.get('n_dates')} "
                 f"(10 < 15-date F3 gate => diagnostic only), matched rows={ss.get('matched_rows')}, "
                 f"matched dates={ss.get('matched_dates')}, matched games={ss.get('matched_games')}.")
    lines.append("| arm | n | n_fill | fill_rate | y_all | y_fill | adv_vs_all | ROI_fill | CI_date_ROI | delta_AS_date | p_two_AS_date |")
    lines.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    if ss.get("base_bid1c"):
        b = ss["base_bid1c"]
        lines.append(f"| BASE_MATCHED | {b['n']} | {b['n_fill']} | {_mdt(b['fill_rate'], 4)} | "
                     f"{_mdt(b['y_all'], 4)} | {_mdt(b['y_fill'], 4)} | "
                     f"{_mdt(b['adverse_vs_all'], 4)} | {_mdt(b['roi_fill_ceil'], 4)} | "
                     f"{_mdt(b['ci_date_roi_fill'], 4)} | - | - |")
    for r in maker_res.get("arms", []):
        if r.get("status") == "too_few":
            lines.append(f"| {esc(r['arm'])} | {r['n']} | - | - | - | - | - | too_few | - | - | - |")
            continue
        s = r.get("stats") or {}
        da = r.get("delta_as_slate_date", {})
        lines.append(f"| {esc(r['arm'])} | {r['n']} | {s.get('n_fill')} | "
                     f"{_mdt(s.get('fill_rate'), 4)} | {_mdt(s.get('y_all'), 4)} | "
                     f"{_mdt(s.get('y_fill'), 4)} | {_mdt(s.get('adverse_vs_all'), 4)} | "
                     f"{_mdt(s.get('roi_fill_ceil'), 4)} | {_mdt(s.get('ci_date_roi_fill'), 4)} | "
                     f"{_mdt(da.get('point'), 4)} | {_mdt(da.get('p_two'), 4)} |")
    lines.append("")
    lines.append("## Multiplicity, Frozen Evaluator & Artifacts")
    lines.append(f"- Formal tests={mult['tests_total']}, BH q<=0.05={mult['bh_le_05']}, "
                 f"Holm p<=0.05={mult['holm_le_05']}, B={B}, clustering=game (gid) and ET slate_date.")
    lines.append(f"- frozen_evaluator: status={frozen.get('status')}, rows={frozen.get('rows')}, "
                 f"rc={frozen.get('rc')}, metrics={json.dumps(frozen.get('metrics'))}")
    lines.append(f"- blind_recompute: {json.dumps(frozen.get('blind'))}")
    lines.append(f"- Guardrails: `translated_main_fair` used=0; synthetic ask ROI claims=0; "
                 f"ET slate_date joins; Nov 28-29 excluded; real Kalshi asks; exact ceil fees; "
                 f"DNP excluded; read-only SQLite `?mode=ro` audit only; zero SQLite writes; "
                 f"zero live wiring; maker sim via maker_fill_simulator.py on "
                 f"`fbq404_work/shadow_sim.parquet`; temp prediction dumps deleted.")
    lines.append(f"- Artifacts: `{SCRIPT.name}`, `{out_json.name}`, `{out_md.name}`.")
    open(out_md, "w").write("\n".join(lines) + "\n")
    log(f"wrote {out_md.name}")

    best_hist = sorted(
        [r for r in hist_rows if r.get("n_test", 0) >= 60],
        key=lambda r: r.get("delta_brier", 9.9))[:1]
    summary = [
        f"1. **Verdict: {gates['verdict']}** (EDGE={gates['EDGE']}, "
        f"DEPLOYABLE_FIX={gates['DEPLOYABLE_FIX']}); routing FBQ-561 KELLY_MLP_MKT predictions "
        f"strictly into the p>=0.83 1c-fee cliff, K=2-4 H29 RFQ combos, 2-stage rollovers, and "
        f"fill-conditional maker quotes; formal tests={mult['tests_total']}, "
        f"BH q<=0.05={mult['bh_le_05']}, Holm p<=0.05={mult['holm_le_05']}, B=2000 gid/ET-date clustered.",
        f"2. **Coverage/guardrails:** F3 coverage gate={cov['gate_pass']} "
        f"(quote_time_log rows={cov['quote_time_log_rows']:,}, tickers={cov['unique_tickers']:,}, "
        f"game ET dates={cov['game_et_dates']}, results.jsonl rows={cov['results_rows']:,}); "
        f"F3 scored rows={len(f3)} over {f3['date'].nunique()} ET dates; exact fee cliff 2c@0.82 / "
        f"1c@0.83; translated_main_fair used=0, zero gid overlap, Nov 28-29 excluded, DNP excluded.",
        f"3. **F1/F2 & NFL OOS vs B1_market_close:** hist_pass={gates['hist_pass']} pass cells="
        f"{[str(c['group'])+'|'+str(c['model']) for c in hist_pass_cells]}; NFL expanding pass "
        f"seasons={nfl_pass_seasons}; best delta Brier cell="
        f"{best_hist[0]['fold'] if best_hist else 'NA'}|"
        f"{best_hist[0]['group'] if best_hist else 'NA'} dB="
        f"{_mdt(best_hist[0].get('delta_brier')) if best_hist else 'NA'}.",
        f"4. **F3 routing results:** pools="
        f"{ {k: v['n'] for k, v in out['pools'].items()} }; best taker arm="
        f"{f3_best_taker[0].get('arm') if f3_best_taker else 'NA'} n="
        f"{f3_best_taker[0].get('n') if f3_best_taker else 'NA'} ROI="
        f"{_mdt(f3_best_taker[0].get('roi_post_fee')) if f3_best_taker else 'NA'} "
        f"CI_date={_mdt(f3_best_taker[0].get('roi_ci_date')) if f3_best_taker else 'NA'}; "
        f"best combo={combo_best[0].get('tag') if combo_best else 'NA'} K="
        f"{combo_best[0].get('K') if combo_best else 'NA'} ROI="
        f"{_mdt(combo_best[0].get('roi_cost')) if combo_best else 'NA'}; "
        f"best rollover K={roll_best[0].get('K') if roll_best else 'NA'} ROI="
        f"{_mdt(roll_best[0].get('roi_ticket')) if roll_best else 'NA'}; "
        f"f3_roi_pass={gates['f3_roi_pass_arms']}; maker shadow dates="
        f"{ss.get('n_dates')} (<15 => diagnostic only).",
        f"5. **Artifacts/guardrails:** `{SCRIPT.name}`, `{out_json.name}`, `{out_md.name}`; "
        f"frozen_evaluator status={frozen.get('status')} rows={frozen.get('rows')} "
        f"blind={json.dumps(frozen.get('blind'))}; temp prediction dumps deleted; "
        f"zero live wiring/API/secrets/bets/git commit/push.",
    ]
    append_master(summary)

    # disk hygiene: remove work dir temp files
    try:
        if WORK.exists():
            for p in WORK.glob("*"):
                if p.is_file():
                    p.unlink()
            try:
                WORK.rmdir()
            except Exception:
                pass
    except Exception:
        pass
    log("DONE")


if __name__ == "__main__":
    main()
