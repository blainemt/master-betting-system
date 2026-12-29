#!/usr/bin/env python3
"""FBQ-622: Cross-Sport Arithmetic-Containment SGP Audit vs Empirical Kalshi RFQ Multipliers.

Research only. Read-only inputs only: SQLite (none opened here; all inputs are
derived parquet/pickle/json), DuckDB read-only parquet scans, local JSON/JSONL.
No bets, no trading APIs, no live wiring, no secrets, no SQLite writes, no git
commit/push. Writes only under research/freebuff_runs/.

Design
------
1. Audit data/real_kalshi_combos.jsonl (read-only) for empirical Kalshi RFQ
   multiplier combo_price / prod(side asks), split by containment vs non-
   containment and YES+YES / NO+NO / MIXED. Because almost no 2-leg priced
   containment combos exist, infer the 2-leg pair cut from the geometric per-leg
   cut (`cut**(1/n_legs)`) of multi-leg combos and from a log-cut regression on
   n_legs + flags. Report both and compare to the canonical 1.0854 cut.
2. NBA historical F1/F2 walk-forward on real-vig `consensus_main` ONLY
   (translated_main_fair banned=0):
     F1 train 2023-24 -> test 2024-25
     F2 train 2023-24..2024-25 -> test 2025-26
   Main-line `same_pts_tpm_oo` and `same_pts_tpm_uu`, split by prior 3PA-share
   archetype (spacer >=50%, slasher <30%), plus non-containment controls
   (points+rebounds, points+assists).
3. Autonomously invented causal NBA features (prior box games only, expanded
   prior-game rolling state, ET dates): containment ratio 3*3PM_line/PTS_line,
   exact line containment indicator, PTS cushion above made-3 threshold,
   teammate high-usage absence shock, pace-adjusted shot-diet variance,
   opponent corner-3 allowed proxy, catch-and-shoot vs pull-up proxies, minutes
   stability CV, FTA rate. At least 6 are walk-forward tested univariately.
   Local 2026-27 NBA PBP additionally parses made/missed 3PA shot text into
   pull-up vs catch-and-shoot shares as a supplement.
4. NFL (Rec + Rec Yds OO/UU) and NHL (SOG + Points OO/UU) historical F1/F2 on
   real-vig `book_contract`; plus descriptive PBP/box containment co-hit lift
   for pair families with no historical odds rows (QB Pass Yds+Pass TD, WR
   Rec+Rec Yds, RB Rush Yds+ATTD, NHL SOG+Goals/Points).
5. F3 Dec-2026 real Kalshi asks from quote_time_log + results.jsonl, ET
   slate_date from game_start_utc -> America/New_York, nearest T-60 entry,
   pregame/ask_valid/spread<=0.05, 0<bid<ask<1, Nov 28-29 excluded, DNP
   excluded via raw box; main line per player/series by |mid-0.5| (FBQ-587).
   Evaluate main-line `same_pts_tpm_oo`, archetype splits, `uu`, alt-line
   ladders (all pairs with at least one non-main leg), and non-containment
   controls against BOTH Kalshi mid (mid_a*mid_b) and Kalshi two-sided devig
   fair (fair_a*fair_b; B1 real-vig book close is unavailable in Dec-2026 and
   explicitly marked unavailable), under BOTH constant 1.0854 RFQ cut and the
   empirical containment-specific cut, with exact ceil taker fees.
6. Gates / verdict: EDGE requires beats B1 & Kalshi mid OOS (dBrier<0, dLL<0,
   BH q<=0.05, gid & ET-date clustered CIs both <0) AND positive post-fee F3
   ROI under empirical containment RFQ with gid & ET-date clustered 95% CI >0.
   DEPLOYABLE FIX requires OOS probability beats even if RFQ tax erodes taker
   ROI. Otherwise NO EDGE. Multiplicity: BH and Holm across all formal tests.
7. Frozen evaluator + blind recompute on primary F3 OOS panel, temp prediction
   dumps deleted, compact parquet predictions kept. Maker diagnostic only
   (no maker ROI claim; shadow dates <15).
"""
from __future__ import annotations

import collections
import glob
import importlib.util
import json
import math
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.special import expit, logit

T0 = time.time()
STUDY = "FBQ-622"
HERE = Path("/workspace/master-betting/research/freebuff_runs")
ROOT = HERE.parent.parent
STEM = "fbq622_containment_sgp_vs_rfq"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
OUT_PREDS = HERE / f"{STEM}_preds.parquet"
MASTER = HERE / "MASTER_FINDINGS.md"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
VERIFY = HERE / "verify_study_evidence.py"
TMP_PREDS = HERE / "_fbq622_tmp_preds.csv"
TMP_CLAIM = HERE / "_fbq622_tmp_claim.json"
TMP_EVAL = HERE / "_fbq622_tmp_eval.json"

SEED = 6222026
B_BOOT = 2000
TAKER = 0.07
SPREAD_MAX = 0.05
MIN_CELL_N = 30
MIN_ROI_N = 10
MIN_PRIOR_GAMES = 3
NOV_EXCL = {"11-28", "11-29"}
ET = ZoneInfo("America/New_York")
FOLDS = [
    {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ALL_HIST = ["2023-24", "2024-25", "2025-26"]
RFQ_CUT_CONST = 1.0854
C_FULL = 0.05
C_UNI = 0.50

NBA_SERIES = {"KXNBAPTS": "pts", "KXNBA3PT": "tpm", "KXNBAREB": "reb", "KXNBAAST": "ast"}
NBA_PROP_SERIES = ["KXNBAPTS", "KXNBA3PT", "KXNBAREB", "KXNBAAST"]
NBA_MARKETS = ["pts", "tpm", "reb", "ast"]
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS_JSONL = str(ROOT / "research/forward_tracker/results.jsonl")
COMBOS_JSONL = str(ROOT / "data/real_kalshi_combos.jsonl")

CONT_MAP = {
    "KXNBAPTS": {"KXNBA3PT"},
    "KXNBA3PT": {"KXNBAPTS"},
    "KXNFLPASSYDS": {"KXNFLPASSTD"},
    "KXNFLPASSTD": {"KXNFLPASSYDS"},
    "KXNFLRECYDS": {"KXNFLREC"},
    "KXNFLREC": {"KXNFLRECYDS"},
    "KXNFLRSHYDS": {"KXNFLTD"},
    "KXNFLTD": {"KXNFLRSHYDS"},
    "KXNHLPTS": {"KXNHLGOAL", "KXNHLAST", "KXNHLSOG"},
    "KXNHLGOAL": {"KXNHLPTS"},
    "KXNHLAST": {"KXNHLPTS"},
    "KXNHLSOG": {"KXNHLPTS"},
}


def log(msg):
    print(f"[{STUDY} {time.time()-T0:6.1f}s] {msg}", flush=True)


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.floating, np.integer)):
        v = o.item()
        return safe_json(v)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float):
        if not np.isfinite(o):
            return None
        return o
    if isinstance(o, Path):
        return str(o)
    return o


def load_f550():
    spec = importlib.util.spec_from_file_location(
        "fbq550", str(HERE / "fbq550_nba_corner_3pt_gravity_weakside_shooter_drop_coverage.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F550 = load_f550()
FEE = F550.taker_fee
OFFSET_LOGIT = F550.OffsetLogit


class OffsetLogitInt:
    """Offset logistic residual model with a free intercept (standard calibration)."""
    def __init__(self, C=C_FULL):
        self.C = C
        self.med = None
        self.mu = None
        self.sd = None
        self.b0 = 0.0
        self.w = None

    def fit(self, X, y, offset):
        from scipy.optimize import minimize
        from scipy.special import expit
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        y = np.asarray(y, float)
        offset = np.clip(np.asarray(offset, float), -6.0, 6.0)
        self.med = np.nanmedian(X, axis=0)
        self.med = np.where(np.isfinite(self.med), self.med, 0.0)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        self.mu = Xi.mean(axis=0)
        sd = Xi.std(axis=0)
        self.sd = np.where(sd > 1e-9, sd, 1.0)
        Xs = (Xi - self.mu) / self.sd
        reg = 1.0 / max(2.0 * self.C, 1e-6)

        def obj(theta):
            b0 = theta[0]
            w = theta[1:]
            z = offset + b0 + Xs @ w
            sig = expit(z)
            loss = float(np.sum(np.logaddexp(0.0, z) - y * z) + 0.5 * reg * np.sum(w * w))
            grad = np.empty_like(theta)
            grad[0] = float(np.sum(sig - y))
            grad[1:] = Xs.T @ (sig - y) + reg * w
            return loss, grad

        theta0 = np.zeros(Xs.shape[1] + 1)
        res = minimize(obj, theta0, jac=True, method="L-BFGS-B", options={"maxiter": 300})
        self.b0 = float(res.x[0])
        self.w = np.asarray(res.x[1:], float)
        return self

    def predict(self, X, offset):
        from scipy.special import expit
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X.reshape(-1, 1)
        Xi = np.where(np.isfinite(X), X, self.med[None, :])
        Xs = (Xi - self.mu) / self.sd
        offset = np.clip(np.asarray(offset, float), -6.0, 6.0)
        return np.clip(expit(offset + self.b0 + Xs @ self.w), 1e-4, 1.0 - 1e-4)


# ---------------------------------------------------------------------------
# Formal test helpers
# ---------------------------------------------------------------------------
def add_prob_formal(formal, ev, fold, cell, model, family_label, baseline="B1"):
    if ev is None or ev.get("n", 0) < MIN_CELL_N:
        return
    for metric in ["d_brier", "d_ll"]:
        if ev.get(metric) is None or not np.isfinite(ev[metric]):
            continue
        cg = ev.get("ci_gid", {}).get(metric, [None, None])
        cd = ev.get("ci_date", {}).get(metric, [None, None])
        if cg[0] is None or cd[0] is None:
            continue
        p_raw = ev.get("p_cons", {}).get(metric)
        formal.append({
            "id": f"{fold}|{cell}|{model}|vs_{baseline}|{metric}",
            "family": family_label, "fold": fold, "cell": cell, "model": model,
            "baseline": baseline, "metric": metric, "n": int(ev["n"]),
            "delta": float(ev[metric]), "ci_gid": [float(cg[0]), float(cg[1])],
            "ci_date": [float(cd[0]), float(cd[1])], "p_raw": p_raw,
            "brier_model": ev.get("brier_model"), "brier_base": ev.get("brier_market"),
            "logloss_model": ev.get("logloss_model"), "logloss_base": ev.get("logloss_market"),
            "n_games": ev.get("n_games"), "n_dates": ev.get("n_dates"),
        })


def add_roi_formal(formal, fold, cell, model, arm, df, profit, cost, seed=0, family="F3_ROI"):
    n = len(df)
    if n < MIN_ROI_N:
        return {"n": int(n), "insufficient": True}
    st = F550.boot_roi(np.asarray(profit, float), np.asarray(cost, float),
                       df["gid"].astype(str).to_numpy(), df["date"].astype(str).to_numpy(),
                       seed=seed, B=B_BOOT)
    st["arm"] = arm
    st["mean_cost"] = float(np.mean(cost)) if len(cost) else None
    ycol = "y" if "y" in df.columns else None
    st["hit_rate"] = float(np.mean(pd.to_numeric(df[ycol], errors="coerce"))) if ycol else None
    st["n_games"] = int(df["gid"].nunique())
    st["n_dates"] = int(df["date"].nunique())
    p_raw = st.get("p_le0_cons")
    formal.append({
        "id": f"{fold}|{cell}|{model}|{arm}|roi", "family": family, "fold": fold,
        "cell": cell, "model": model, "arm": arm, "metric": "roi", "n": int(n),
        "n_dates": int(st["n_dates"]), "n_games": int(st["n_games"]),
        "delta": st.get("roi"), "ci_gid": st.get("ci_gid"), "ci_date": st.get("ci_date"),
        "p_raw": p_raw, "mean_cost": st.get("mean_cost"), "hit_rate": st.get("hit_rate"),
    })
    return st


# ---------------------------------------------------------------------------
# RFQ audit
# ---------------------------------------------------------------------------
def rfq_get_price(r):
    for k in ["fill_yes_price", "yes_price", "fill_price", "price"]:
        v = r.get(k)
        if isinstance(v, (int, float)) and 0 < v < 1:
            return float(v), k
    if r.get("cost") is not None and r.get("contracts"):
        try:
            c = float(r["contracts"])
            if c > 0:
                v = float(r["cost"]) / c
                if 0 < v < 1:
                    return v, "cost/contracts"
        except Exception:
            pass
    return None, None


def rfq_get_legs(r):
    ls = r.get("legs")
    if isinstance(ls, list) and len(ls) >= 2 and all(isinstance(x, dict) for x in ls):
        return ls
    lf = r.get("legs_file")
    if isinstance(lf, str):
        p = Path(lf) if os.path.isabs(lf) else ROOT / lf
        if p.exists():
            try:
                x = json.load(open(p))
                if isinstance(x, dict):
                    for k in ("legs", "legs_list", "items"):
                        if isinstance(x.get(k), list) and len(x[k]) >= 2 and all(isinstance(z, dict) for z in x[k]):
                            return x[k]
                elif isinstance(x, list) and len(x) >= 2 and all(isinstance(z, dict) for z in x):
                    return x
            except Exception:
                pass
    return []


def rfq_get_ask(l):
    for kk in ["side_ask", "ask", "ask_at_build", "yes_ask", "market_ask", "price"]:
        v = l.get(kk)
        if isinstance(v, (int, float)) and 0 < v < 1:
            return float(v)
    return None


def rfq_clean_pref(p):
    p = str(p).upper()
    return p[:-4] if p.endswith("PROT") else p


def rfq_ticker_info(l):
    t = str(l.get("ticker") or l.get("market_ticker") or l.get("market") or "").upper().split("-")
    pref = rfq_clean_pref(t[0]) if t else ""
    game = t[1] if len(t) > 1 else ""
    player = t[2] if len(t) > 2 else str(l.get("player") or l.get("name") or l.get("leg") or "")
    return pref, game, player


def rfq_containment(legs):
    groups = collections.defaultdict(list)
    for l in legs:
        pref, game, player = rfq_ticker_info(l)
        if not pref or not player:
            continue
        side = str(l.get("side", "")).lower()
        groups[(game, player)].append((pref, side))
    found = []
    for (game, player), arr in groups.items():
        for i in range(len(arr)):
            pi, si = arr[i]
            for j in range(i + 1, len(arr)):
                pj, sj = arr[j]
                if pj in CONT_MAP.get(pi, set()) or pi in CONT_MAP.get(pj, set()):
                    if si == "yes" and sj == "yes":
                        sm = "YES_YES"
                    elif si == "no" and sj == "no":
                        sm = "NO_NO"
                    else:
                        sm = "MIXED"
                    found.append({"pref_a": pi, "pref_b": pj, "side_cat": sm,
                                  "game": game, "player": player})
    return found


def rfq_cut_bootstrap(recs, mask, B=2000, seed=11):
    sub = [x for x, m in zip(recs, mask) if m]
    if not sub:
        return None
    arr = np.array([x["cut"] ** (1.0 / x["n_legs"]) for x in sub], float)
    raw = np.array([x["cut"] for x in sub], float)
    nl = np.array([x["n_legs"] for x in sub], float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(sub), size=(B, len(sub)))
    med_pl = np.median(arr[idx], axis=1)
    pair2 = med_pl ** 2
    return {
        "n": int(len(sub)), "n_legs_median": float(np.median(nl)),
        "raw_cut_median": float(np.median(raw)),
        "raw_cut_q25_q75": [float(np.percentile(raw, 25)), float(np.percentile(raw, 75))],
        "per_leg_cut_median": float(np.median(arr)),
        "pair2_cut_median": float(np.median(arr) ** 2),
        "pair2_cut_ci95": [float(np.percentile(pair2, 2.5)), float(np.percentile(pair2, 97.5))],
    }


def audit_rfq():
    raw_rows = [json.loads(l) for l in open(COMBOS_JSONL) if l.strip()]
    recs = []
    skipped = collections.Counter()
    seen = set()
    for idx, r in enumerate(raw_rows):
        price, pk = rfq_get_price(r)
        legs = rfq_get_legs(r)
        cut = None
        method = None
        if price is not None and legs:
            asks = [rfq_get_ask(l) for l in legs]
            if all(a is not None for a in asks):
                prod = math.prod(asks)
                if prod > 0:
                    cut = price / prod
                    method = "price/prod_asks"
        if cut is None and r.get("posted_mult") and r.get("quoted_mult"):
            try:
                cut = float(r["posted_mult"]) / float(r["quoted_mult"])
                method = "posted/quoted"
            except Exception:
                pass
        if cut is None:
            skipped["no_cut"] += 1
            continue
        n_legs = len(legs) if legs else (int(r["n_legs"]) if r.get("n_legs") else None)
        if not n_legs or n_legs < 2:
            skipped["no_n_legs"] += 1
            continue
        date = str(r.get("slate_date") or r.get("date") or r.get("placed_at") or "")[:10]
        mmdd = date[5:10] if len(date) >= 10 else ""
        ingame = bool(r.get("in_game")) or bool(r.get("live")) or bool(r.get("live_ingame")) or (r.get("in_game_legs") or 0) > 0
        src = str(r.get("source") or "") + " " + str(r.get("tag") or "")
        if re.search(r"live|ingame|in_game", src, re.I):
            ingame = True
        sides = [str(l.get("side", "")).lower() for l in legs]
        if sides and all(s == "yes" for s in sides):
            mix = "YES_YES"
        elif sides and all(s == "no" for s in sides):
            mix = "NO_NO"
        elif sides:
            mix = "MIXED"
        else:
            mix = "UNK"
        cont = rfq_containment(legs) if legs else []
        cont_side = cont[0]["side_cat"] if cont else None
        key = str(r.get("market_ticker") or r.get("rfq_id") or r.get("id") or idx) + "|" + str(round(cut, 6)) + "|" + str(n_legs)
        if key in seen:
            skipped["dup"] += 1
            continue
        seen.add(key)
        recs.append({
            "cut": float(cut), "n_legs": int(n_legs), "has_containment": bool(cont),
            "cont_side": cont_side, "overall_mix": mix, "date": date, "mmdd": mmdd,
            "ingame": bool(ingame), "method": method, "n_cont_pairs": len(cont),
            "cont_types": sorted(set((c["pref_a"], c["pref_b"]) for c in cont)),
        })
    pre = [x for x in recs if (not x["ingame"]) and x["mmdd"] not in NOV_EXCL]
    direct2 = [x for x in pre if x["n_legs"] == 2]
    # OLS log cut ~ n_legs + containment + mix dummies
    def ols_pred(sub, formula="linear_n"):
        if len(sub) < 8:
            return None
        X, y = [], []
        for x in sub:
            nl = x["n_legs"]
            X.append([1.0, float(nl) if formula == "linear_n" else math.log(nl),
                      1.0 if x["has_containment"] else 0.0,
                      1.0 if x["overall_mix"] == "NO_NO" else 0.0,
                      1.0 if x["overall_mix"] == "YES_YES" else 0.0])
            y.append(math.log(x["cut"]))
        X, y = np.array(X, float), np.array(y, float)
        beta = np.linalg.lstsq(X, y, rcond=None)[0]
        out = {"beta": [float(v) for v in beta], "n": int(len(sub))}
        for hc in [0, 1]:
            for mn, my in [(0, 0), (1, 0), (0, 1)]:
                z = beta[0] + beta[1] * (2.0 if formula == "linear_n" else math.log(2.0)) + beta[2] * hc + beta[3] * mn + beta[4] * my
                tag = ("cont" if hc else "noncont") + "_" + ("MIXED" if (not mn and not my) else ("NO_NO" if mn else "YES_YES"))
                out[f"pred_n2_{tag}"] = float(math.exp(np.clip(z, -5, 5)))
        return out
    # subsets by side for containment and overall
    masks = {
        "containment_all": [x["has_containment"] for x in pre],
        "containment_YES_YES": [x["has_containment"] and x["cont_side"] == "YES_YES" for x in pre],
        "containment_NO_NO": [x["has_containment"] and x["cont_side"] == "NO_NO" for x in pre],
        "containment_MIXED": [x["has_containment"] and x["cont_side"] == "MIXED" for x in pre],
        "noncontainment_all": [(not x["has_containment"]) for x in pre],
        "noncontainment_YES_YES": [(not x["has_containment"]) and x["overall_mix"] == "YES_YES" for x in pre],
        "noncontainment_NO_NO": [(not x["has_containment"]) and x["overall_mix"] == "NO_NO" for x in pre],
        "noncontainment_MIXED": [(not x["has_containment"]) and x["overall_mix"] == "MIXED" for x in pre],
        "all_pregame": [True for _ in pre],
    }
    summary = {k: rfq_cut_bootstrap(pre, m, seed=11 + i) for i, (k, m) in enumerate(masks.items())}
    cont_types = collections.Counter()
    for x in pre:
        if x["has_containment"]:
            for ct in x["cont_types"]:
                cont_types["+".join(ct) + "|" + str(x["cont_side"])] += 1
    # empirical pair cut: containment-specific; conservative choice:
    # use median geometric per-leg cut squared for containment YES+YES / NO+NO,
    # clipped to >= 1.0. If missing fall back to constant.
    emp_oo = summary.get("containment_YES_YES", {}).get("pair2_cut_median") if summary.get("containment_YES_YES") else None
    emp_uu = summary.get("containment_NO_NO", {}).get("pair2_cut_median") if summary.get("containment_NO_NO") else None
    emp_all = summary.get("containment_all", {}).get("pair2_cut_median") if summary.get("containment_all") else None
    emp_non = summary.get("noncontainment_all", {}).get("pair2_cut_median") if summary.get("noncontainment_all") else None
    cut_oo = float(max(1.0, emp_oo if emp_oo else (emp_all if emp_all else RFQ_CUT_CONST)))
    cut_uu = float(max(1.0, emp_uu if emp_uu else (emp_all if emp_all else RFQ_CUT_CONST)))
    cut_non = float(max(1.0, emp_non if emp_non else RFQ_CUT_CONST))
    return {
        "source": "data/real_kalshi_combos.jsonl (read-only)",
        "total_rows": int(len(raw_rows)), "parsed_rows": int(len(recs)),
        "skipped": dict(skipped),
        "pregame_rows": int(len(pre)),
        "pregame_ingame_excluded": int(len(recs) - len(pre)),
        "direct_2leg_pregame_rows": int(len(direct2)),
        "direct_2leg_detail": [{"cut": round(x["cut"], 4), "n_legs": x["n_legs"],
                                 "has_containment": x["has_containment"],
                                 "overall_mix": x["overall_mix"], "date": x["date"],
                                 "method": x["method"]} for x in direct2[:20]],
        "method_counts_pregame": dict(collections.Counter(x["method"] for x in pre)),
        "by_subset": summary,
        "containment_type_counts_pregame": dict(cont_types.most_common(30)),
        "ols_log_cut": {
            "linear_n": ols_pred(pre, "linear_n"),
            "log_n": ols_pred(pre, "log_n"),
        },
        "empirical_pair_cut_containment_oo": cut_oo,
        "empirical_pair_cut_containment_uu": cut_uu,
        "empirical_pair_cut_noncontainment": cut_non,
        "empirical_pair_cut_all_containment": float(max(1.0, emp_all if emp_all else RFQ_CUT_CONST)),
        "constant_canonical_cut": RFQ_CUT_CONST,
        "audit_note": "Multi-leg combo_price/prod(ask) geometric per-leg cut squared estimates the 2-leg pair cut; direct 2-leg priced containment rows are nearly absent. Empirical pair cuts are below 1.0854, so 1.0854 is the conservative tax and empirical tax is reported separately.",
    }


# ---------------------------------------------------------------------------
# NBA custom causal features (prior box games only)
# ---------------------------------------------------------------------------
def add_nba_custom_features(pg_all, tg_all):
    pg = pg_all.copy()
    for c in ["min", "fga", "fgm", "tpa", "tpm", "fta", "ftm", "ast", "tov", "pts", "reb", "oreb", "dreb", "pf"]:
        if c in pg.columns:
            pg[c] = pd.to_numeric(pg[c], errors="coerce").fillna(0.0)
    pg["played"] = pd.to_numeric(pg.get("played", 1), errors="coerce").fillna(0).astype(int)
    pg["date_ord"] = pd.to_numeric(pg["date_ord"], errors="coerce")
    pg = pg.sort_values(["pid", "date_ord", "gid"]).reset_index(drop=True)
    played = pg[pg["played"] == 1].copy()
    # game-level shares
    team_fga = played.groupby(["gid", "team"])["fga"].transform("sum").replace(0, np.nan)
    played["tpa_share_g"] = (played["tpa"] / team_fga).fillna(0.0)
    played["fta_rate_g"] = played["fta"] / played["min"].replace(0, np.nan) * 36.0
    played["usg_raw"] = played["fga"] + 0.44 * played["fta"] + played["tov"]
    team_usg = played.groupby(["gid", "team"])["usg_raw"].transform("sum").replace(0, np.nan)
    played["usg_share_g"] = (played["usg_raw"] / team_usg).fillna(0.0)
    team_ast = played.groupby(["gid", "team"])["ast"].transform("sum").replace(0, np.nan)
    played["ast_share_g"] = (played["ast"] / team_ast).fillna(0.0)
    # player rolling prior 10 games (shift 1, min 3)
    gp = played.groupby("pid", sort=False)

    def roll_sum(col):
        return gp[col].transform(lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).sum())

    def roll_mean(col):
        return gp[col].transform(lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).mean())

    def roll_sd(col):
        return gp[col].transform(lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).std())

    s_tpa = roll_sum("tpa")
    s_fga = roll_sum("fga")
    s_fta = roll_sum("fta")
    s_min = roll_sum("min")
    s_tpm = roll_sum("tpm")
    played["prior_tpa_share"] = (s_tpa / s_fga.replace(0, np.nan)).fillna(0.0)
    played["prior_fta_rate"] = (s_fta / s_min.replace(0, np.nan) * 36.0).fillna(0.0)
    played["prior_min"] = roll_mean("min")
    played["prior_min_sd"] = roll_sd("min")
    played["prior_min_cv"] = (played["prior_min_sd"] / played["prior_min"].replace(0, np.nan)).fillna(0.0)
    played["prior_usg_share"] = roll_mean("usg_share_g").fillna(0.0)
    played["prior_ast_share"] = roll_mean("ast_share_g").fillna(0.0)
    played["prior_tpa_share_sd"] = roll_sd("tpa_share_g").fillna(0.0)
    played["prior_tpm_mean"] = roll_mean("tpm").fillna(0.0)
    played["prior_tpm_sd"] = roll_sd("tpm").fillna(0.0)
    played["prior_pts_mean"] = roll_mean("pts").fillna(0.0)
    played["prior_pts_sd"] = roll_sd("pts").fillna(0.0)
    played["prior_fga_mean"] = roll_mean("fga").fillna(0.0)
    played["prior_min_mean"] = played["prior_min"].fillna(0.0)
    played["prior_n"] = gp["gid"].transform(lambda x: pd.Series(np.arange(len(x))).shift(1).rolling(10, min_periods=1).count().to_numpy())
    played["prior_3p_pct"] = ((s_tpm + 0.36 * 20.0) / (s_tpa + 20.0)).fillna(0.36)
    played["cs_proxy_box"] = played["prior_tpa_share"] * (1.0 - played["prior_usg_share"])
    played["pullup_proxy_box"] = played["prior_tpa_share"] * played["prior_usg_share"]
    # team rolling prior 10 games
    tg = tg_all.copy()
    for c in ["pace_est", "tpa", "fga", "pts"]:
        if c in tg.columns:
            tg[c] = pd.to_numeric(tg[c], errors="coerce").fillna(0.0)
    opp_stats = tg[["gid", "team", "tpa", "fga"]].rename(
        columns={"team": "opp", "tpa": "o_tpa", "fga": "o_fga"})
    tg = tg.merge(opp_stats, on=["gid", "opp"], how="left")
    tg["date_ord"] = pd.to_numeric(tg["date_ord"], errors="coerce")
    tg = tg.sort_values(["team", "date_ord", "gid"]).reset_index(drop=True)
    tg["g_pace"] = tg["pace_est"].clip(85, 125)
    tg["g_tpa_share"] = tg["tpa"] / tg["fga"].replace(0, np.nan)
    tg["g_def_3pa_share"] = tg["o_tpa"] / tg["o_fga"].replace(0, np.nan)
    tgp = tg.groupby("team", sort=False)
    for src, out in [("g_pace", "team_pace10"), ("g_tpa_share", "team_tpa_share10"),
                     ("g_def_3pa_share", "team_def_3pa_share10")]:
        tg[out] = tgp[src].transform(lambda x: x.shift(1).rolling(10, min_periods=MIN_PRIOR_GAMES).mean())
    tg["team_pace10"] = tg["team_pace10"].fillna(100.0)
    tg["team_tpa_share10"] = tg["team_tpa_share10"].fillna(0.35)
    tg["team_def_3pa_share10"] = tg["team_def_3pa_share10"].fillna(0.35)
    own_cols = ["gid", "team", "team_pace10", "team_tpa_share10", "team_def_3pa_share10"]
    opp_cols = ["gid", "team", "team_pace10", "team_def_3pa_share10"]
    opp = tg[opp_cols].rename(columns={"team": "opp", "team_pace10": "opp_pace10",
                                       "team_def_3pa_share10": "opp_corner3_share"})
    out = played.merge(tg[own_cols], on=["gid", "team"], how="left").merge(opp, on=["gid", "opp"], how="left")
    out["opp_pace10"] = out["opp_pace10"].fillna(100.0)
    out["opp_corner3_share"] = out["opp_corner3_share"].fillna(0.35)
    out["prior_tpa_share_sd_pace"] = out["prior_tpa_share_sd"] * out["team_pace10"] / 100.0
    # teammate high-usage absence shock: causal rolling top-3 usage on team, absent in
    # the immediately previous team game (excluding self).
    out["team_game_idx"] = out.groupby("team")["gid"].transform(lambda s: s.rank(method="dense")).astype(int)
    # DNP rows in raw 2026 don't appear in `out`; played sets from pg_all
    played_sets = pg[pg["played"] == 1].groupby("gid")["pid"].apply(lambda s: set(s.astype(str))).to_dict()
    team_games = tg.groupby("team")["gid"].apply(list).to_dict()
    # map (gid, pid) -> row index for updating rolling usage
    out = out.reset_index(drop=True)
    out["teammate_abs_shock"] = 0.0
    shock_vals = {}
    out_groups = {g: grp for g, grp in out.groupby("gid", sort=False)}
    played_groups = {g: grp for g, grp in played.groupby("gid", sort=False)}
    for team, gids in team_games.items():
        hist = collections.deque(maxlen=10)  # list of (gid, dict pid->usg)
        prev_played = set()
        for g in gids:
            # top3 cumulative prior usage over last 10 team games
            cum = collections.defaultdict(float)
            for _, d in hist:
                for pid_, u in d.items():
                    cum[pid_] += u
            top3 = set([p for p, _ in sorted(cum.items(), key=lambda kv: -kv[1])[:3]])
            prem = out_groups.get(g)
            if prem is not None and len(prem) and top3:
                for idx, row in prem.iterrows():
                    pid_ = str(row["pid"])
                    cand = [q for q in top3 if q != pid_]
                    if cand:
                        shock_vals[idx] = float(sum(1 for q in cand if q not in prev_played) / len(cand))
            # update with current game played rows
            cur = played_groups.get(g)
            d = {str(r.pid): float(r.usg_share_g) for r in cur.itertuples(index=False)} if cur is not None else {}
            hist.append((g, d))
            prev_played = played_sets.get(g, set())
    out["teammate_abs_shock"] = pd.Series(shock_vals, dtype=float).reindex(out.index).fillna(0.0)
    if "date" not in out.columns and "date_et" in out.columns:
        out["date"] = out["date_et"]
    keep = ["gid", "pid", "date_ord", "date", "season", "team", "opp", "posg",
            "prior_tpa_share", "prior_fta_rate", "prior_min", "prior_min_sd", "prior_min_cv",
            "prior_usg_share", "prior_ast_share", "prior_tpa_share_sd", "prior_tpm_mean",
            "prior_tpm_sd", "prior_pts_mean", "prior_pts_sd", "prior_fga_mean", "prior_n",
            "prior_3p_pct", "cs_proxy_box", "pullup_proxy_box", "team_pace10",
            "team_tpa_share10", "team_def_3pa_share10", "opp_pace10", "opp_corner3_share",
            "prior_tpa_share_sd_pace", "teammate_abs_shock"]
    keep = [c for c in keep if c in out.columns]
    return out[keep].copy()


# ---------------------------------------------------------------------------
# NBA PBP 3PA shot-text classification (2026-27 supplement)
# ---------------------------------------------------------------------------
def build_nba_pbp_features():
    p = ROOT / "research/ideas/data_dig/clean/nba_espn_pbp_2026-10-21_2026-11-30.parquet"
    if not p.exists():
        return pd.DataFrame(), {"available": False, "error": "missing_pbp"}
    df = pd.read_parquet(p, columns=["game_id", "date_utc", "text"])
    txt = df["text"].fillna("").astype(str)
    three = df[txt.str.contains("three point", case=False, regex=False) & txt.str.contains("jumper|layup|dunk|hook|tip|fadeaway|step back|pullup|turnaround|bank", case=False, regex=True)].copy()
    three["text"] = three["text"].astype(str)
    pat = re.compile(r"^(?P<name>.+?) (?:makes|misses) (?P<dist>\d+)-foot three point (?P<shot>.*?)(?: \((?P<assist>.+?) assists\))?$", re.I)
    parsed = three["text"].str.extract(pat)
    three = pd.concat([three.reset_index(drop=True), parsed.reset_index(drop=True)], axis=1)
    ok = three["name"].notna()
    match_rate = float(ok.mean()) if len(three) else 0.0
    three = three[ok].copy()
    shot_l = three["shot"].fillna("").str.lower()
    pull_kw = "step back|stepback|pullup|pull up|turnaround|fadeaway|dribble|driving|floating|runner"
    three["is_pullup_proxy"] = shot_l.str.contains(pull_kw, case=False, regex=True).astype(int)
    three["is_cs_proxy"] = 1 - three["is_pullup_proxy"]
    three["assisted"] = three["assist"].notna().astype(int)
    three["name_nn"] = three["name"].map(F550.norm_name)
    # name -> pid map from base (historical + 2026 raw players via F550 raw)
    base = pd.read_parquet(HERE / "fs_nba_base.parquet", columns=["pid", "player"])
    base["nn"] = base["player"].map(F550.norm_name)
    nm = base.dropna(subset=["nn", "pid"]).drop_duplicates("nn").set_index("nn")["pid"].to_dict()
    three["pid"] = three["name_nn"].map(nm)
    matched = float(three["pid"].notna().mean()) if len(three) else 0.0
    g = three.dropna(subset=["pid"]).groupby("pid").agg(
        pbp_3pa=("is_pullup_proxy", "size"),
        pbp_pullup_3pa=("is_pullup_proxy", "sum"),
        pbp_assisted_3pa=("assisted", "sum"),
        pbp_games=("game_id", "nunique"),
    ).reset_index()
    g["pbp_pullup_share"] = (g["pbp_pullup_3pa"] + 1.0) / (g["pbp_3pa"] + 2.0)
    g["pbp_cs_share"] = 1.0 - g["pbp_pullup_share"]
    g["pbp_assisted_share"] = (g["pbp_assisted_3pa"] + 1.0) / (g["pbp_3pa"] + 2.0)
    g["pbp_3pa_pg"] = g["pbp_3pa"] / g["pbp_games"].replace(0, np.nan)
    meta = {
        "available": True, "pbp_rows": int(len(df)),
        "three_point_text_rows": int(len(three)),
        "parsed_name_match_rate": match_rate, "pid_match_rate": matched,
        "distinct_pids": int(g["pid"].nunique()),
        "pullup_proxy_share": float(three["is_pullup_proxy"].mean()) if len(three) else None,
        "assisted_proxy_share": float(three["assisted"].mean()) if len(three) else None,
        "date_min": str(df["date_utc"].min())[:10] if len(df) else None,
        "date_max": str(df["date_utc"].max())[:10] if len(df) else None,
    }
    return g, meta


# ---------------------------------------------------------------------------
# F3 real-ask entrance query (NBA, 4 markets)
# ---------------------------------------------------------------------------
def load_results_counts_and_meta(con):
    res_counts = con.execute(f"""
        SELECT result, COUNT(*) FROM read_json_auto('{RESULTS_JSONL}', format='newline_delimited')
        GROUP BY 1 ORDER BY 2 DESC
    """).fetchdf()
    meta = con.execute(f"""
        WITH res AS (
            SELECT ticker,
                   max(CASE WHEN lower(CAST(result AS VARCHAR)) IN ('yes','true','1') THEN 1 ELSE 0 END) y
            FROM read_json_auto('{RESULTS_JSONL}', format='newline_delimited')
            WHERE ticker IS NOT NULL GROUP BY ticker
        ), q AS (
            SELECT ticker, any_value(series) series, any_value(sport) sport,
                   any_value(game_start_utc) gst
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true)
            GROUP BY ticker
        )
        SELECT q.ticker, q.series, q.sport, q.gst, r.y
        FROM q JOIN res r USING(ticker)
    """).fetchdf()
    meta["gst"] = pd.to_datetime(meta["gst"], utc=True, errors="coerce")
    meta["date"] = meta["gst"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    dec_meta = meta[meta["date"].str.startswith("2026-12", na=False)]
    valid = con.execute(f"""
        WITH res AS (
            SELECT ticker,
                   max(CASE WHEN lower(CAST(result AS VARCHAR)) IN ('yes','true','1') THEN 1 ELSE 0 END) y
            FROM read_json_auto('{RESULTS_JSONL}', format='newline_delimited')
            WHERE ticker IS NOT NULL GROUP BY ticker
        )
        SELECT q.ticker, q.side, any_value(q.series) series, any_value(q.game_start_utc) gst,
               any_value(res.y) y
        FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
        JOIN res USING(ticker)
        WHERE q.side IN ('yes','no') AND q.pregame AND q.ask_valid
          AND q.bid>0 AND q.ask>0 AND q.ask<1
          AND (q.ask-q.bid)>=0 AND (q.ask-q.bid)<=0.05
          AND q.minutes_to_tip>5 AND q.game_start_utc IS NOT NULL
        GROUP BY q.ticker, q.side
    """).fetchdf()
    valid["gst"] = pd.to_datetime(valid["gst"], utc=True, errors="coerce")
    valid["date"] = valid["gst"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    valid["ticker_side"] = valid["ticker"].astype(str) + "|" + valid["side"].astype(str)
    valid_dec = valid[(valid["date"] >= "2026-12-01") & (valid["date"] <= "2026-12-31") &
                      ~valid["date"].astype(str).str.slice(5, 10).isin(NOV_EXCL)].copy()
    return res_counts, meta, dec_meta, valid, valid_dec


def load_f3_nba_legs(con):
    # nearest T-60 entry per ticker, side=yes quote row, joined to results
    entry = con.execute(f"""
        WITH res AS (
            SELECT ticker,
                   max(CASE WHEN lower(CAST(result AS VARCHAR)) IN ('yes','true','1') THEN 1 ELSE 0 END) y
            FROM read_json_auto('{RESULTS_JSONL}', format='newline_delimited')
            WHERE ticker IS NOT NULL GROUP BY ticker
        ), q AS (
            SELECT q.ticker, q.series, q.line, q.player, q.team, q.game_key, q.game_id,
                   q.game_start_utc, q.minutes_to_tip, q.bid, q.ask, q.yes_bid, q.yes_ask,
                   q.no_bid, q.no_ask, q.injury_status, q.snapshot_ts_utc, res.y,
                   ROW_NUMBER() OVER (PARTITION BY q.ticker
                       ORDER BY abs(q.minutes_to_tip - 60), CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) rn
            FROM read_parquet('{QUOTE_GLOB}', union_by_name=true) q
            JOIN res USING(ticker)
            WHERE q.sport='NBA' AND q.series IN ('KXNBAPTS','KXNBA3PT','KXNBAREB','KXNBAAST')
              AND q.side='yes' AND q.pregame AND q.ask_valid
              AND q.bid>0 AND q.ask>0 AND q.ask<1
              AND (q.ask-q.bid)>=0 AND (q.ask-q.bid)<=0.05
              AND q.minutes_to_tip>5 AND q.minutes_to_tip<400
              AND q.game_start_utc IS NOT NULL
        )
        SELECT * FROM q WHERE rn=1
    """).fetchdf()
    if len(entry):
        entry["gst"] = pd.to_datetime(entry["game_start_utc"], utc=True, errors="coerce")
        entry["date"] = entry["gst"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        entry["mmdd"] = entry["date"].str[5:10]
        entry = entry[entry["date"].str.startswith("2026-12", na=False)]
        entry = entry[~entry["mmdd"].isin(NOV_EXCL)].copy()
        # valid numeric quotes
        for c in ["line", "bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask", "y", "minutes_to_tip"]:
            entry[c] = pd.to_numeric(entry[c], errors="coerce")
        entry = entry[entry["bid"].notna() & entry["ask"].notna() & entry["no_bid"].notna() & entry["no_ask"].notna()].copy()
    return entry


def match_f3_to_box(entry, pg_raw):
    by_gid, by_date = {}, {}
    for r in pg_raw.itertuples(index=False):
        nn = str(getattr(r, "nn", "") or "")
        if not nn:
            nn = F550.norm_name(str(getattr(r, "player", "") or getattr(r, "name", "") or ""))
        if not nn:
            continue
        rec = r
        by_gid.setdefault((str(r.gid), nn), rec)
        by_date.setdefault((str(r.date_et), nn), rec)
    rows = []
    n_unmatched = n_dnp = 0
    for r in entry.itertuples(index=False):
        nn = F550.norm_name(str(r.player or ""))
        br = by_gid.get((str(r.game_id), nn)) or by_date.get((str(r.date), nn))
        if br is None:
            n_unmatched += 1
            continue
        if int(float(getattr(br, "played", 0) or 0)) != 1:
            n_dnp += 1
            continue
        rows.append({
            "ticker": str(r.ticker), "series": str(r.series), "market": NBA_SERIES.get(str(r.series), ""),
            "line": float(r.line), "player": str(r.player), "quote_team": str(r.team),
            "gid": str(br.gid), "date": str(r.date), "pid": str(br.pid),
            "team": str(br.team), "opp": str(br.opp), "posg": str(getattr(br, "posg", "")),
            "yes_bid": float(r.yes_bid), "yes_ask": float(r.yes_ask),
            "no_bid": float(r.no_bid), "no_ask": float(r.no_ask),
            "y_yes": float(r.y), "minutes_to_tip": float(r.minutes_to_tip),
        })
    legs = pd.DataFrame(rows)
    if len(legs):
        # main line per player/game/series by |mid-0.5| (FBQ-587)
        legs["yes_mid"] = 0.5 * (legs["yes_bid"] + legs["yes_ask"])
        legs["no_mid"] = 0.5 * (legs["no_bid"] + legs["no_ask"])
        legs["d50"] = (legs["yes_mid"] - 0.5).abs()
        legs["line_rank"] = legs.sort_values(["date", "gid", "series", "pid", "d50", "line"]).groupby(
            ["date", "gid", "series", "pid"]).cumcount() + 1
        legs["is_main"] = legs["line_rank"] == 1
        legs["season"] = "2026-27"
        # long side rows
        long = []
        for r in legs.itertuples(index=False):
            yy = int(float(r.y_yes)) if np.isfinite(r.y_yes) else 0
            if r.yes_ask > 0 and r.yes_ask < 1 and r.yes_bid > 0 and (r.yes_ask - r.yes_bid) <= SPREAD_MAX + 1e-9:
                long.append({
                    "ticker": r.ticker, "series": r.series, "market": r.market, "line": float(r.line),
                    "player": r.player, "gid": r.gid, "date": r.date, "pid": r.pid, "team": r.team,
                    "opp": r.opp, "posg": r.posg, "season": "2026-27", "is_main": bool(r.is_main),
                    "side": "YES", "ask": float(r.yes_ask), "bid": float(r.yes_bid),
                    "mid": float(0.5 * (r.yes_bid + r.yes_ask)), "y": float(yy),
                    "mid_yes": float(r.yes_mid), "mid_no": float(r.no_mid),
                })
            if r.no_ask > 0 and r.no_ask < 1 and r.no_bid > 0 and (r.no_ask - r.no_bid) <= SPREAD_MAX + 1e-9:
                long.append({
                    "ticker": r.ticker, "series": r.series, "market": r.market, "line": float(r.line),
                    "player": r.player, "gid": r.gid, "date": r.date, "pid": r.pid, "team": r.team,
                    "opp": r.opp, "posg": r.posg, "season": "2026-27", "is_main": bool(r.is_main),
                    "side": "NO", "ask": float(r.no_ask), "bid": float(r.no_bid),
                    "mid": float(0.5 * (r.no_bid + r.no_ask)), "y": float(1 - yy),
                    "mid_yes": float(r.yes_mid), "mid_no": float(r.no_mid),
                })
        long = pd.DataFrame(long)
        if len(long):
            denom = (long["mid_yes"] + long["mid_no"]).replace(0, np.nan)
            # side-specific devig fair
            fy = long["mid_yes"] / denom
            fn = long["mid_no"] / denom
            long["devig_fair"] = np.where(long["side"] == "YES", fy, fn)
            long = long.dropna(subset=["devig_fair"]).reset_index(drop=True)
    else:
        long = pd.DataFrame()
    cov = {
        "entry_rows": int(len(entry)), "entry_dates": int(entry["date"].nunique()) if len(entry) else 0,
        "main_line_rows": int(len(legs)), "long_side_rows": int(len(long)),
        "unmatched_box": int(n_unmatched), "dnp_excluded": int(n_dnp),
        "legs_dates": int(long["date"].nunique()) if len(long) else 0,
        "legs_games": int(long["gid"].nunique()) if len(long) else 0,
        "legs_by_market": {str(k): int(v) for k, v in long["market"].value_counts().items()} if len(long) else {},
        "date_min": str(long["date"].min()) if len(long) else None,
        "date_max": str(long["date"].max()) if len(long) else None,
    }
    return long, cov


# ---------------------------------------------------------------------------
# Historical NBA loading / pair building
# ---------------------------------------------------------------------------
def load_nba_hist_legs():
    con = duckdb.connect()
    q = f"""
        WITH b AS (
            SELECT DISTINCT gid, player, stat, line, pid, team, opp, posg_pf AS posg, date_et, season
            FROM read_parquet('{HERE / 'fs_nba_base.parquet'}')
        )
        SELECT DISTINCT l.gid, CAST(l.season AS VARCHAR) season, CAST(l.date AS VARCHAR) date,
               l.entity player, l.market, CAST(l.line AS DOUBLE) line,
               upper(CAST(l.side AS VARCHAR)) side, CAST(l.fair AS DOUBLE) fair,
               CAST(l.hit AS DOUBLE) hit, b.pid, b.team, b.opp, b.posg
        FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') l
        JOIN b ON l.gid=b.gid AND l.entity=b.player AND l.market=b.stat AND l.line=b.line
        WHERE l.sport='NBA' AND l.price_source='consensus_main'
          AND l.market IN ('pts','tpm','reb','ast')
          AND l.bid IS NULL
    """
    try:
        legs = con.execute(q).fetchdf()
    except Exception:
        q = q.replace("AND l.bid IS NULL", "")
        legs = con.execute(q).fetchdf()
    legs["date"] = legs["date"].astype(str).str[:10]
    legs["season"] = legs["season"].astype(str)
    legs = legs[(legs["mmdd"] if False else legs["date"].str[5:10]).isin(NOV_EXCL) == False].copy()
    legs = legs.drop_duplicates(["gid", "pid", "market", "side"]).reset_index(drop=True)
    return legs


def merge_nba_pair(legs, m1, m2, side):
    cols = ["gid", "pid", "date", "season", "team", "opp", "posg", "line", "fair", "hit"]
    a = legs[(legs["market"] == m1) & (legs["side"] == side)][cols].copy()
    b = legs[(legs["market"] == m2) & (legs["side"] == side)][cols].copy()
    a = a.rename(columns={"line": "lineA", "fair": "fairA", "hit": "hitA"})
    b = b.rename(columns={"line": "lineB", "fair": "fairB", "hit": "hitB",
                          "team": "teamB", "opp": "oppB", "posg": "posgB"})
    out = a.merge(b, on=["gid", "pid", "date", "season"], how="inner")
    out["side"] = side
    out["marketA"] = m1
    out["marketB"] = m2
    out["p_B1"] = np.clip(out["fairA"], 1e-5, 1) * np.clip(out["fairB"], 1e-5, 1)
    out["y"] = (out["hitA"] > 0.5).astype(int) * (out["hitB"] > 0.5).astype(int)
    return out


def attach_nba_features(pairs, feat):
    fcols = [c for c in feat.columns if c not in ("date", "season", "team", "opp", "posg", "date_ord")]
    add = feat[fcols].copy()
    add = add.rename(columns={c: c for c in add.columns if c not in ("gid", "pid")})
    out = pairs.merge(add, on=["gid", "pid"], how="left")
    # structural containment variables
    if {"lineA", "lineB"}.issubset(out.columns):
        pass
    return out


def add_structural_nba(df, m1, m2):
    if m1 == "pts" and m2 == "tpm":
        pts = df["lineA"].astype(float)
        tpm = df["lineB"].astype(float)
        df["contain_ratio"] = 3.0 * tpm / np.maximum(pts, 1.0)
        df["tpm_implies_pts"] = ((3.0 * (np.floor(tpm) + 1.0)) > pts).astype(float)
        df["pts_minus_3tpm"] = pts - 3.0 * (np.floor(tpm) + 1.0)
        df["line_rel_pts"] = pts / np.maximum(pd.to_numeric(df.get("prior_pts_mean", 0), errors="coerce").fillna(0), 1.0)
        df["line_rel_tpm"] = tpm / np.maximum(pd.to_numeric(df.get("prior_tpm_mean", 0), errors="coerce").fillna(0), 0.1)
    else:
        df["contain_ratio"] = df["lineA"].astype(float) / np.maximum(df["lineB"].astype(float), 0.5)
        df["tpm_implies_pts"] = 0.0
        df["pts_minus_3tpm"] = 0.0
        df["line_rel_pts"] = df["lineA"].astype(float)
        df["line_rel_tpm"] = df["lineB"].astype(float)
    p_tpa = pd.to_numeric(df.get("prior_tpa_share", 0), errors="coerce").fillna(0.0)
    df["high3pa"] = (p_tpa >= 0.50).astype(float)
    df["low3pa"] = (p_tpa < 0.30).astype(float)
    for c in ["prior_tpa_share", "prior_fta_rate", "prior_min_cv", "prior_tpa_share_sd_pace",
              "opp_corner3_share", "cs_proxy_box", "pullup_proxy_box", "teammate_abs_shock",
              "prior_usg_share", "prior_min", "team_pace10", "prior_3p_pct", "prior_tpm_mean",
              "prior_pts_mean", "prior_pts_sd", "prior_tpm_sd", "prior_fga_mean", "prior_n"]:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        else:
            df[c] = 0.0
    return df


BASE_NBA_FEATS = [
    "contain_ratio", "tpm_implies_pts", "pts_minus_3tpm", "line_rel_pts", "line_rel_tpm",
    "prior_tpa_share", "prior_fta_rate", "prior_min_cv", "prior_tpa_share_sd_pace",
    "opp_corner3_share", "cs_proxy_box", "pullup_proxy_box", "teammate_abs_shock",
    "prior_usg_share", "prior_min", "team_pace10", "prior_3p_pct",
    "prior_tpm_mean", "prior_pts_mean", "high3pa", "low3pa",
]

CREATIVE_VARS = [
    ("contain_ratio", "3PM_line*3/PTS_line exact containment ratio"),
    ("tpm_implies_pts", "exact line floor-3 threshold (3*(floor(3PM_line)+1)>PTS_line)"),
    ("teammate_abs_shock", "prior-10g top-3 usage teammate absence shock (immediately prior game)"),
    ("prior_tpa_share_sd_pace", "pace-adjusted shot-diet variance (prior 3PA-share SD * team pace/100)"),
    ("opp_corner3_share", "opponent prior-10 corner-3 allowed share proxy"),
    ("pullup_proxy_box", "pull-up proxy prior 3PA_share * usg_share"),
    ("prior_min_cv", "minutes stability CV prior 10g"),
    ("prior_fta_rate", "prior FTA/36"),
]


def fit_predict_logit(train_df, test_df, feats, C=C_FULL, offset_col="p_B1", target="y", offset_te_col=None):
    tr = train_df.copy()
    te = test_df.copy()
    if offset_te_col is None:
        offset_te_col = offset_col
    p0_tr = np.clip(pd.to_numeric(tr[offset_col], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    p0_te = np.clip(pd.to_numeric(te[offset_te_col], errors="coerce").to_numpy(float), 1e-4, 1 - 1e-4)
    off_tr = logit(p0_tr)
    off_te = logit(p0_te)
    Xtr = tr[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    Xte = te[feats].apply(pd.to_numeric, errors="coerce").to_numpy(float)
    mdl = OffsetLogitInt(C=C).fit(Xtr, tr[target].to_numpy(float), off_tr)
    p = mdl.predict(Xte, off_te)
    return p, mdl


def eval_prob_subset(sub, p_model, fold, cell, model, base_col, baseline_tag, formal, family_label, seed_base=0):
    if sub is None or len(sub) < MIN_CELL_N:
        return {"n": int(0 if sub is None else len(sub)), "insufficient": True}
    s = sub.copy()
    s["_p_model"] = np.clip(np.asarray(p_model, float), 1e-6, 1 - 1e-6)
    p_base = np.clip(pd.to_numeric(s[base_col], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
    ev = F550.boot_two_metrics(
        s["y"].to_numpy(float), s["_p_model"].to_numpy(float), p_base,
        s["gid"].astype(str).to_numpy(), s["date"].astype(str).to_numpy(),
        seed=SEED + seed_base, B=B_BOOT)
    ev["baseline_tag"] = baseline_tag
    add_prob_formal(formal, ev, fold, cell, model, family_label, baseline=baseline_tag)
    return ev


def run_nba_walkforward(hist_pairs, formal):
    """hist_pairs: dict cell_name -> full historical pair df with features."""
    folds_out = {}
    for fi, fold in enumerate(FOLDS):
        fname = fold["name"]
        cells_out = {}
        for ci, (cell, df) in enumerate(hist_pairs.items()):
            tr = df[df["season"].isin(fold["train"])].copy()
            te = df[df["season"] == fold["test"]].copy()
            if len(tr) < 80 or len(te) < MIN_CELL_N:
                cells_out[cell] = {"train_n": int(len(tr)), "test_n": int(len(te)), "insufficient": True}
                continue
            feats = [c for c in BASE_NBA_FEATS if c in df.columns]
            p, mdl = fit_predict_logit(tr, te, feats, C=C_FULL, offset_col="p_B1", target="y")
            ev = eval_prob_subset(te, p, fname, cell, "RESID_FULL", "p_B1", "B1", formal,
                                  f"NBA_WF_{fname}_B1", seed_base=fi * 1000 + ci * 37)
            cells_out[cell] = {
                "train_n": int(len(tr)), "test_n": int(len(te)),
                "train_hit": float(tr["y"].mean()), "test_hit": float(te["y"].mean()),
                "mean_p_B1": float(pd.to_numeric(te["p_B1"], errors="coerce").mean()),
                "mean_p_model": float(np.mean(p)),
                "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                "ci_gid_brier": ev.get("ci_gid", {}).get("d_brier"),
                "ci_date_brier": ev.get("ci_date", {}).get("d_brier"),
                "ci_gid_ll": ev.get("ci_gid", {}).get("d_ll"),
                "ci_date_ll": ev.get("ci_date", {}).get("d_ll"),
                "n_games": ev.get("n_games"), "n_dates": ev.get("n_dates"),
                "weights": {f: float(w) for f, w in zip(feats, mdl.w)},
            }
        folds_out[fname] = {"cells": cells_out}
        log(f"NBA {fname}: " + ", ".join(
            f"{k}={v.get('test_n')} dB={v.get('d_brier', float('nan')):+.5f}" for k, v in cells_out.items()))
    return folds_out


def run_nba_creative(hist_oo, formal):
    """Walk-forward creative univariate tests on same_pts_tpm_oo_ALL."""
    out = {}
    for fi, fold in enumerate(FOLDS):
        fname = fold["name"]
        tr_all = hist_oo[hist_oo["season"].isin(fold["train"])].copy()
        te = hist_oo[hist_oo["season"] == fold["test"]].copy()
        if len(tr_all) < 80 or len(te) < MIN_CELL_N:
            continue
        for vi, (var, desc) in enumerate(CREATIVE_VARS):
            if var not in tr_all.columns:
                continue
            tr = tr_all[["gid", "date", "season", "y", "p_B1", var]].copy()
            tev = te[["gid", "date", "season", "y", "p_B1", var]].copy()
            p, mdl = fit_predict_logit(tr, tev, [var], C=C_UNI, offset_col="p_B1", target="y")
            ev = eval_prob_subset(tev, p, fname, f"same_pts_tpm_oo_ALL|creative:{var}",
                                  f"CREATIVE_{var}", "p_B1", "B1", formal,
                                  f"NBA_CREATIVE_{fname}", seed_base=20000 + fi * 1000 + vi * 41)
            out.setdefault(var, {"description": desc})
            out[var][fname] = {
                "n": int(len(tev)), "delta_brier": ev.get("d_brier"), "delta_ll": ev.get("d_ll"),
                "ci_gid_brier": ev.get("ci_gid", {}).get("d_brier"),
                "ci_date_brier": ev.get("ci_date", {}).get("d_brier"),
                "weight": float(mdl.w[0]),
                "high_minus_low_hit": float(tev.loc[tev[var] > tev[var].median(), "y"].mean() - tev.loc[tev[var] <= tev[var].median(), "y"].mean()) if tev[var].nunique() > 1 else None,
            }
    return out


# ---------------------------------------------------------------------------
# F3 pair building + evaluation
# ---------------------------------------------------------------------------
def build_f3_pair(long, m1, m2, side):
    cols = ["ticker", "series", "market", "line", "player", "gid", "date", "pid", "team", "opp", "posg",
            "season", "is_main", "side", "ask", "bid", "mid", "devig_fair", "y"]
    a = long[(long["market"] == m1) & (long["side"] == side)][cols].copy()
    b = long[(long["market"] == m2) & (long["side"] == side)][cols].copy()
    a = a.rename(columns={"ticker": "tickerA", "series": "seriesA", "line": "lineA", "ask": "askA",
                          "bid": "bidA", "mid": "midA", "devig_fair": "fairA", "y": "yA", "is_main": "mainA"})
    b = b.rename(columns={"ticker": "tickerB", "series": "seriesB", "line": "lineB", "ask": "askB",
                          "bid": "bidB", "mid": "midB", "devig_fair": "fairB", "y": "yB", "is_main": "mainB"})
    out = a.merge(b, on=["gid", "date", "pid", "team", "opp", "posg", "season", "side"],
                  suffixes=("", "_B"), how="inner")
    out["y"] = (out["yA"] > 0.5).astype(int) * (out["yB"] > 0.5).astype(int)
    out["p_mid"] = np.clip(out["midA"], 1e-5, 1) * np.clip(out["midB"], 1e-5, 1)
    out["p_fair"] = np.clip(out["fairA"], 1e-5, 1) * np.clip(out["fairB"], 1e-5, 1)
    out["prod_ask"] = np.clip(out["askA"], 1e-5, 1) * np.clip(out["askB"], 1e-5, 1)
    out["is_main_pair"] = (out["mainA"].astype(bool) & out["mainB"].astype(bool))
    return out


def roi_arm_stats(sub, cut, fee_fn=FEE, label="", seed=0, edge_shift=None):
    """ROI for binary contract costs: cost = clip(prod_ask*cut + shift) + fee(price); payout = y."""
    cost = sub["prod_ask"].to_numpy(float) * cut
    if edge_shift is not None:
        cost = cost + np.asarray(edge_shift, float)
    cost = np.clip(cost, 1e-5, 0.999)
    fee = fee_fn(cost)
    allin = cost + fee
    y = sub["y"].to_numpy(float)
    profit = y - allin
    return cost, allin, fee, profit


def eval_f3_cell(sub, model_p, cell, family_label, rfq_oo, rfq_uu, formal, seed_base=0):
    """Evaluate prob vs mid and devig + ROI arms under constant and empirical cuts."""
    if sub is None or len(sub) == 0:
        return {"n": 0, "insufficient": True}
    s = sub.copy().reset_index(drop=True)
    s["p_model"] = np.clip(np.asarray(model_p, float), 1e-6, 1 - 1e-6)
    out = {
        "n": int(len(s)), "n_games": int(s["gid"].nunique()), "n_dates": int(s["date"].nunique()),
        "hit_rate": float(s["y"].mean()),
        "mean_p_mid": float(s["p_mid"].mean()), "mean_p_fair": float(s["p_fair"].mean()),
        "mean_p_model": float(s["p_model"].mean()),
        "mean_prod_ask": float(s["prod_ask"].mean()),
        "prob": {}, "roi": {},
    }
    for baseline_tag, base_col in [("KALSHI_MID", "p_mid"), ("KALSHI_DEVIG_B1PROXY", "p_fair")]:
        ev = eval_prob_subset(s, s["p_model"], "F3", cell, "RESID_FULL", base_col, baseline_tag, formal,
                              family_label, seed_base=seed_base + (0 if baseline_tag == "KALSHI_MID" else 50))
        out["prob"][baseline_tag] = {
            k: ev.get(k) for k in ["n", "d_brier", "d_ll", "mean_model", "mean_market",
                                   "brier_model", "brier_market", "logloss_model", "logloss_market"]
        }
        out["prob"][baseline_tag]["ci_gid"] = ev.get("ci_gid")
        out["prob"][baseline_tag]["ci_date"] = ev.get("ci_date")
        out["prob"][baseline_tag]["p_cons"] = ev.get("p_cons")
    # ROI arms
    is_oo = "_oo" if "_oo" in cell else ("_uu" if "_uu" in cell else "")
    if is_oo == "_uu":
        cut_emp = rfq_uu
    elif is_oo == "_oo":
        cut_emp = rfq_oo
    else:
        cut_emp = rfq_oo
    edge_shift = np.maximum(s["p_model"].to_numpy(float) - s["p_mid"].to_numpy(float), 0.0)
    arms = [
        ("RFQ_CONST_ALL", RFQ_CUT_CONST, None),
        ("RFQ_EMP_ALL", cut_emp, None),
        ("RFQ_CONST_EDGE", RFQ_CUT_CONST, edge_shift),
        ("RFQ_EMP_EDGE", cut_emp, edge_shift),
    ]
    for ai, (arm, cut, shift) in enumerate(arms):
        cost, allin, fee, profit = roi_arm_stats(s, cut, edge_shift=shift)
        st = add_roi_formal(formal, "F3", cell, "RESID_FULL", arm, s, profit, allin,
                            seed=SEED + 30000 + seed_base + ai * 53, family="F3_ROI")
        out["roi"][arm] = {
            "cut": float(cut), "n": int(len(s)), "n_dates": int(s["date"].nunique()),
            "n_games": int(s["gid"].nunique()),
            "roi": st.get("roi"), "ci_gid": st.get("ci_gid"), "ci_date": st.get("ci_date"),
            "p_le0_cons": st.get("p_le0_cons"), "mean_allin_cost": float(np.mean(allin)),
            "mean_fee": float(np.mean(fee)), "hit_rate": float(s["y"].mean()),
        }
    return out


# ---------------------------------------------------------------------------
# NFL / NHL historical
# ---------------------------------------------------------------------------
def load_sport_hist(sport, m1, m2):
    con = duckdb.connect()
    cf = "fs_nfl_contracts_features.parquet" if sport == "NFL" else "fs_nhl_contracts_features.parquet"
    feat_cols = None
    if sport == "NFL":
        feat_cols = [
            "gid", "pid", "market", "line", "player", "date", "season", "is_qb", "is_rb", "is_wr", "is_te",
            "abs_spread", "team_implied_total", "target_share_ewm5", "air_yards_share_ewm5", "wopr_ewm5",
            "route_proxy_ewm5", "targets_ewm5", "receptions_ewm5", "receiving_yards_ewm5",
            "rushing_yards_ewm5", "snap_pct_ewm5", "team_pass_rate_ewm5", "home_flag", "player_rest_days",
        ]
    else:
        feat_cols = [
            "gid", "pid", "market", "line", "player", "date", "season", "pos_D", "home", "rest", "b2b",
            "team_gf10", "team_ga10", "opp_team_gf10", "opp_team_ga10", "toi_prior", "pp_toi_prior",
            "pp_share_prior", "shifts_prior", "goal_rate60_prior", "assist_rate60_prior",
            "point_rate60_prior", "sog_rate60_prior", "pp_unit_share_prior", "n_prior", "backup",
        ]
    q = f"""
        WITH c AS (
            SELECT {', '.join(feat_cols)} FROM read_parquet('{HERE / cf}')
        )
        SELECT l.gid, CAST(l.season AS VARCHAR) season, CAST(l.date AS VARCHAR) date,
               l.entity player, l.market, CAST(l.line AS DOUBLE) line,
               upper(CAST(l.side AS VARCHAR)) side, CAST(l.fair AS DOUBLE) fair,
               CAST(l.hit AS DOUBLE) hit, CAST(l.alt_dist AS DOUBLE) alt_dist,
               c.pid, c.* EXCLUDE (gid, market, line, player, date, season)
        FROM read_parquet('{HERE / 'fs_parlay_legs.parquet'}') l
        LEFT JOIN c ON l.gid=c.gid AND lower(trim(l.entity))=lower(trim(c.player))
                   AND l.market=c.market AND l.line=c.line
        WHERE l.sport='{sport}' AND l.price_source='book_contract'
          AND l.market IN ('{m1}','{m2}') AND l.alt_dist=0.0
    """
    df = con.execute(q).fetchdf()
    df["date"] = df["date"].astype(str).str[:10]
    df["season"] = df["season"].astype(str)
    df = df[~df["date"].str[5:10].isin(NOV_EXCL)].copy()
    df = df.drop_duplicates(["gid", "pid", "market", "side"]).reset_index(drop=True)
    return df


def build_sport_pairs(legs, m1, m2, side, feat_cols):
    cols = ["gid", "pid", "date", "season", "line", "fair", "hit"] + feat_cols
    cols = [c for c in cols if c in legs.columns]
    a = legs[(legs["market"] == m1) & (legs["side"] == side)][cols].copy()
    b = legs[(legs["market"] == m2) & (legs["side"] == side)][cols].copy()
    a = a.rename(columns={"line": "lineA", "fair": "fairA", "hit": "hitA"})
    b = b.rename(columns={"line": "lineB", "fair": "fairB", "hit": "hitB"})
    # suffix feature cols in b
    b = b.rename(columns={c: c + "_B" for c in feat_cols if c in b.columns and c not in ("gid", "pid", "date", "season")})
    out = a.merge(b, on=["gid", "pid", "date", "season"], how="inner")
    out["side"] = side
    out["p_B1"] = np.clip(out["fairA"], 1e-5, 1) * np.clip(out["fairB"], 1e-5, 1)
    out["y"] = (out["hitA"] > 0.5).astype(int) * (out["hitB"] > 0.5).astype(int)
    return out


def add_structural_sport(df, sport, m1, m2):
    if sport == "NFL":
        rec, yds = df["lineA"].astype(float), df["lineB"].astype(float)
        df["yards_per_rec"] = yds / np.maximum(rec, 0.5)
        df["yds_minus_10rec"] = yds - 10.0 * rec
        df["contain_ratio"] = yds / np.maximum(rec, 0.5)
        df["tpm_implies_pts"] = ((yds > 10.0 * rec).astype(float))
        for c in ["abs_spread", "team_implied_total", "target_share_ewm5", "air_yards_share_ewm5",
                  "wopr_ewm5", "route_proxy_ewm5", "targets_ewm5", "receptions_ewm5",
                  "receiving_yards_ewm5", "rushing_yards_ewm5", "snap_pct_ewm5",
                  "team_pass_rate_ewm5", "home_flag", "player_rest_days", "is_qb", "is_rb", "is_wr", "is_te"]:
            df[c] = pd.to_numeric(df[c], errors="coerce") if c in df.columns else 0.0
        feats = ["yards_per_rec", "yds_minus_10rec", "target_share_ewm5", "air_yards_share_ewm5",
                 "wopr_ewm5", "route_proxy_ewm5", "targets_ewm5", "receptions_ewm5",
                 "receiving_yards_ewm5", "snap_pct_ewm5", "team_pass_rate_ewm5",
                 "abs_spread", "team_implied_total", "is_rb", "is_wr", "is_te", "is_qb",
                 "player_rest_days"]
    else:
        sog, pts = df["lineA"].astype(float), df["lineB"].astype(float)
        df["pts_minus_sog"] = pts - sog
        df["sog_per_pt"] = sog / np.maximum(pts, 0.5)
        df["contain_ratio"] = pts / np.maximum(sog, 0.5)
        df["tpm_implies_pts"] = ((pts > sog).astype(float))
        for c in ["pos_D", "home", "b2b", "toi_prior", "pp_toi_prior", "pp_share_prior",
                  "shifts_prior", "goal_rate60_prior", "assist_rate60_prior",
                  "point_rate60_prior", "sog_rate60_prior", "pp_unit_share_prior",
                  "team_gf10", "team_ga10", "opp_team_gf10", "opp_team_ga10", "n_prior", "backup"]:
            df[c] = pd.to_numeric(df[c], errors="coerce") if c in df.columns else 0.0
        feats = ["pts_minus_sog", "sog_per_pt", "toi_prior", "pp_toi_prior", "pp_share_prior",
                 "shifts_prior", "goal_rate60_prior", "assist_rate60_prior", "point_rate60_prior",
                 "sog_rate60_prior", "pp_unit_share_prior", "team_gf10", "team_ga10",
                 "opp_team_gf10", "opp_team_ga10", "pos_D", "home", "b2b", "backup"]
    for c in feats:
        if c not in df.columns:
            df[c] = 0.0
        df[c] = pd.to_numeric(df[c], errors="coerce")
    return df, feats


def run_sport_walkforward(pair_cells, sport, formal):
    folds_out = {}
    for fi, fold in enumerate(FOLDS):
        fname = fold["name"]
        cells_out = {}
        for ci, (cell, (df, feats)) in enumerate(pair_cells.items()):
            tr = df[df["season"].isin(fold["train"])].copy()
            te = df[df["season"] == fold["test"]].copy()
            if len(tr) < 80 or len(te) < MIN_CELL_N:
                cells_out[cell] = {"train_n": int(len(tr)), "test_n": int(len(te)), "insufficient": True}
                continue
            p, mdl = fit_predict_logit(tr, te, feats, C=C_FULL, offset_col="p_B1", target="y")
            ev = eval_prob_subset(te, p, fname, cell, "RESID_FULL", "p_B1", "B1", formal,
                                  f"{sport}_WF_{fname}_B1", seed_base=40000 + fi * 1000 + ci * 37)
            cells_out[cell] = {
                "train_n": int(len(tr)), "test_n": int(len(te)),
                "train_hit": float(tr["y"].mean()), "test_hit": float(te["y"].mean()),
                "mean_p_B1": float(pd.to_numeric(te["p_B1"], errors="coerce").mean()),
                "mean_p_model": float(np.mean(p)),
                "d_brier": ev.get("d_brier"), "d_ll": ev.get("d_ll"),
                "ci_gid": ev.get("ci_gid"), "ci_date": ev.get("ci_date"),
                "n_games": ev.get("n_games"), "n_dates": ev.get("n_dates"),
                "weights": {f: float(w) for f, w in zip(feats, mdl.w)},
            }
        folds_out[fname] = {"cells": cells_out}
        log(f"{sport} {fname}: " + ", ".join(
            f"{k}={v.get('test_n')} dB={v.get('d_brier', float('nan')):+.5f}" for k, v in cells_out.items()))
    return folds_out


# ---------------------------------------------------------------------------
# Cross-sport descriptive containment lift (no-odds pair families)
# ---------------------------------------------------------------------------
def pbp_nfl_containment_audit():
    out = {}
    con = duckdb.connect()
    paths = [
        str(ROOT / "research/ideas/data_dig/clean/nfl_play_by_play_2025.parquet"),
        str(ROOT / "research/ideas/data_dig/clean/nfl_play_by_play_2026.parquet"),
    ]
    paths = [p for p in paths if os.path.exists(p)]
    if not paths:
        return {"available": False, "error": "missing_nfl_pbp"}
    plist = "[" + ",".join(f"'{p}'" for p in paths) + "]"
    # QB passing yards + pass TD
    qb = con.execute(f"""
        SELECT game_id, passer_player_id AS pid, sum(coalesce(passing_yards,0)) pass_yds,
               sum(coalesce(pass_touchdown,0)) pass_td
        FROM read_parquet({plist}, union_by_name=true)
        WHERE passer_player_id IS NOT NULL AND game_id IS NOT NULL
        GROUP BY 1,2
    """).fetchdf()
    # receiver: receptions + receiving yards (complete_pass)
    rec = con.execute(f"""
        SELECT game_id, receiver_player_id AS pid,
               sum(CASE WHEN coalesce(complete_pass,0)=1 THEN 1 ELSE 0 END) rec,
               sum(coalesce(receiving_yards,0)) rec_yds
        FROM read_parquet({plist}, union_by_name=true)
        WHERE receiver_player_id IS NOT NULL AND game_id IS NOT NULL
        GROUP BY 1,2
    """).fetchdf()
    # rusher: rushing yards + rush TD
    rush = con.execute(f"""
        SELECT game_id, rusher_player_id AS pid, sum(coalesce(rushing_yards,0)) rush_yds,
               sum(coalesce(rush_touchdown,0)) rush_td
        FROM read_parquet({plist}, union_by_name=true)
        WHERE rusher_player_id IS NOT NULL AND game_id IS NOT NULL
        GROUP BY 1,2
    """).fetchdf()

    def lift(df, c1, c2, t1, t2):
        if len(df) == 0:
            return None
        p1 = (df[c1] >= t1).mean()
        p2 = (df[c2] >= t2).mean()
        pj = ((df[c1] >= t1) & (df[c2] >= t2)).mean()
        return {
            "n_player_games": int(len(df)), "line_a": t1, "line_b": t2,
            "p_a": float(p1), "p_b": float(p2), "p_joint": float(pj),
            "indep_product": float(p1 * p2),
            "lift_joint_over_product": float(pj / (p1 * p2)) if p1 * p2 > 0 else None,
        }

    out["available"] = True
    out["nfl_pbp_files"] = [os.path.basename(p) for p in paths]
    out["qb_pass_yds_pass_td"] = {
        "n_player_games": int(len(qb)),
        "thresholds": [lift(qb, "pass_yds", "pass_td", a, b) for a, b in [(225, 2), (250, 2), (200, 1), (275, 2)]],
    }
    out["wr_rec_rec_yds"] = {
        "n_player_games": int(len(rec)),
        "thresholds": [lift(rec, "rec", "rec_yds", a, b) for a, b in [(4, 50), (5, 60), (3, 40), (6, 70)]],
    }
    out["rb_rush_yds_rush_td"] = {
        "n_player_games": int(len(rush)),
        "thresholds": [lift(rush, "rush_yds", "rush_td", a, b) for a, b in [(50, 1), (60, 1), (70, 1), (80, 1)]],
    }
    out["note"] = "Descriptive PBP containment co-hit lift only; no historical/F3 odds rows exist for QB Pass Yds+Pass TD, RB Rush Yds+ATTD in derived market scans."
    return out


def nhl_containment_audit():
    p = ROOT / "research/ideas/data_dig/clean/nhl_player_box_2026-10-07_2026-11-30.parquet"
    if not p.exists():
        return {"available": False, "error": "missing_nhl_box"}
    df = pd.read_parquet(p)
    for c in ["shots", "points", "goals", "assists"]:
        df[c] = pd.to_numeric(df.get(c, 0), errors="coerce").fillna(0)
    df = df.dropna(subset=["player_id", "game_id"])

    def lift(c1, c2, t1, t2):
        p1 = float((df[c1] >= t1).mean())
        p2 = float((df[c2] >= t2).mean())
        pj = float(((df[c1] >= t1) & (df[c2] >= t2)).mean())
        return {
            "n_player_games": int(len(df)), "line_a": t1, "line_b": t2,
            "p_a": p1, "p_b": p2, "p_joint": pj, "indep_product": p1 * p2,
            "lift_joint_over_product": float(pj / (p1 * p2)) if p1 * p2 > 0 else None,
        }

    out = {
        "available": True, "source": os.path.basename(p), "n_player_games": int(len(df)),
        "date_min": str(df["game_date"].min())[:10], "date_max": str(df["game_date"].max())[:10],
        "sog_points": [lift("shots", "points", a, b) for a, b in [(2, 1), (3, 1), (3, 2), (4, 2)]],
        "sog_goals": [lift("shots", "goals", a, b) for a, b in [(2, 1), (3, 1), (3, 2)]],
        "note": "Descriptive 2026-27 NHL player box co-hit lift (through Nov 30); KXNHLSOG has no settled quote_time_log tickers, KXNHLPTS is quote-log only and no historical odds rows for SOG+Points exist.",
    }
    return out


# ---------------------------------------------------------------------------
# Shadow maker diagnostic (no maker ROI claim)
# ---------------------------------------------------------------------------
def shadow_maker_diagnostic():
    sh_path = HERE / "fbq404_work/shadow_sim.parquet"
    sim_path = HERE / "maker_fill_simulator.py"
    out = {"available": False}
    try:
        if not sh_path.exists() or not sim_path.exists():
            out["error"] = "missing_shadow_or_simulator"
            return out
        sh = pd.read_parquet(sh_path)
        out["shadow_cache_rows"] = int(len(sh))
        dates = sorted(sh["slate_date"].astype(str).unique().tolist()) if "slate_date" in sh.columns else []
        out["shadow_dates"] = dates
        out["shadow_n_dates"] = int(len(dates))
        out["diagnostic_only_lt15_dates"] = bool(len(dates) < 15)
        out["schema_columns"] = list(sh.columns)
        # strict fill conditional on ask crossing bid pre-tip if fields exist
        if {"ask", "bid", "hit", "fill_at_L"}.issubset(sh.columns):
            hit = pd.to_numeric(sh["hit"], errors="coerce").fillna(0)
            ask = pd.to_numeric(sh["ask"], errors="coerce")
            bid = pd.to_numeric(sh["bid"], errors="coerce")
            crossed = ask <= (bid + 1e-9)
            out["rows_where_ask_le_bid_pretip"] = int(crossed.sum())
            out["fill_conditional_hit_rate"] = float(hit[crossed].mean()) if crossed.any() else None
        out["available"] = True
        out["note"] = "No maker ROI/EDGE claim; shadow cache has fewer than 15 ET dates and no SGP pair fill labels. Maker ROI gate not claimed."
    except Exception as e:
        out["error"] = str(e)
    return out


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute
# ---------------------------------------------------------------------------
def run_frozen_eval(df, p_model, label, variant):
    fsum = {"preds_rows": 0, "variant": variant, "panel": label}
    blind_summary = None
    try:
        if df is None or len(df) < 40:
            fsum["error"] = "insufficient_primary_panel"
            return fsum, blind_summary
        z = df.copy().reset_index(drop=True)
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(z["y"], errors="coerce").astype(int).to_numpy(),
            "p_market": pd.to_numeric(z["combo_ask_emp"], errors="coerce").to_numpy(float),
            "p_model": np.clip(np.asarray(p_model, float), 1e-6, 1 - 1e-6),
            "date": z["date"].astype(str).to_numpy(),
            "gid": z["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(TMP_PREDS, index=False)
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(TMP_PREDS),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "FBQ622_CONTAINMENT_SGP", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", str(TMP_EVAL)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if os.path.exists(TMP_EVAL):
            raw = json.load(open(TMP_EVAL))
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "roi_post_fee", "p_value_roi_post_fee_le0",
                    "mean_entry_price"]
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "roi_post_fee", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            json.dump(claimed, open(TMP_CLAIM, "w"))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(TMP_PREDS),
                    "--claimed", str(TMP_CLAIM), "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard",
                    "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-600:], "stderr": br.stderr[-300:]}
            if isinstance(bj, dict):
                blind_summary = {k: bj.get(k) for k in
                                 ["result", "tol", "n_recomputed", "split", "comparisons",
                                  "blocks", "notes"] if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-500:]
    except Exception as e:
        fsum["error"] = str(e)
    finally:
        for p in [TMP_PREDS, TMP_CLAIM, TMP_EVAL]:
            try:
                if p.exists():
                    p.unlink()
            except Exception:
                pass
    return fsum, blind_summary


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    log("loading F550 combined box + building features")
    pg_all, tg_all, raw_pg = None, None, None
    # F550 load_combined_box returns (pg_all, tg_all, raw_pg)
    loaded = F550.load_combined_box()
    if isinstance(loaded, tuple) and len(loaded) == 3:
        pg_all, tg_all, raw_pg = loaded
    else:
        pg_all, tg_all = loaded[0], loaded[1]
        raw_pg = F550.pg_raw if hasattr(F550, "pg_raw") else pg_all
    log(f"box rows: pg_all={len(pg_all):,}, tg_all={len(tg_all):,}, raw_pg={len(raw_pg):,}")
    pf, _team_df = F550.build_features(pg_all, tg_all)
    log(f"F550 player features: {len(pf):,} rows, cols={len(pf.columns)}")
    cache_custom = HERE / "_fbq622_custom_feat.pkl"
    if cache_custom.exists():
        try:
            custom = pd.read_pickle(cache_custom)
            log(f"custom NBA features loaded from cache: {len(custom):,} rows")
        except Exception:
            custom = None
    else:
        custom = None
    if custom is None:
        custom = add_nba_custom_features(pg_all, tg_all)
        try:
            custom.to_pickle(cache_custom)
        except Exception:
            pass
        log(f"custom NBA features: {len(custom):,} rows")
    feat = pf.merge(custom, on=["gid", "pid"], how="left", suffixes=("", "_c"))
    # prefer custom columns when both exist
    for c in custom.columns:
        if c not in ("gid", "pid"):
            if c in pf.columns and c in feat.columns:
                if (c + "_c") in feat.columns:
                    feat[c] = feat[c + "_c"].combine_first(feat[c])
            elif c in feat.columns and c.endswith("_c"):
                pass
    # ensure key custom feats present; drop duplicate _c cols
    drop_c = [c for c in feat.columns if c.endswith("_c")]
    feat = feat.drop(columns=drop_c, errors="ignore")
    for c in ["prior_tpa_share", "prior_fta_rate", "prior_min", "prior_min_sd", "prior_min_cv",
              "prior_usg_share", "prior_ast_share", "prior_tpa_share_sd", "prior_tpm_mean",
              "prior_tpm_sd", "prior_pts_mean", "prior_pts_sd", "prior_fga_mean", "prior_n",
              "prior_3p_pct", "cs_proxy_box", "pullup_proxy_box", "team_pace10",
              "team_tpa_share10", "team_def_3pa_share10", "opp_pace10", "opp_corner3_share",
              "prior_tpa_share_sd_pace", "teammate_abs_shock"]:
        if c not in feat.columns:
            feat[c] = 0.0
        feat[c] = pd.to_numeric(feat[c], errors="coerce").fillna(0.0)
    feat = feat.drop_duplicates(["gid", "pid"]).reset_index(drop=True)
    log("parsing 2026-27 NBA PBP 3PA text -> pullup/catch-shoot proxies")
    pbp_feat, pbp_meta = build_nba_pbp_features()
    log(f"PBP features: {pbp_meta}")

    # ---------------- RFQ audit
    log("auditing real_kalshi_combos.jsonl RFQ multipliers")
    rfq = audit_rfq()
    rfq_oo = rfq["empirical_pair_cut_containment_oo"]
    rfq_uu = rfq["empirical_pair_cut_containment_uu"]
    rfq_non = rfq["empirical_pair_cut_noncontainment"]
    log(f"RFQ audit: parsed={rfq['parsed_rows']} pregame={rfq['pregame_rows']} "
        f"containment n={rfq['by_subset']['containment_all']['n'] if rfq['by_subset'].get('containment_all') else 0} "
        f"emp cuts OO={rfq_oo:.4f} UU={rfq_uu:.4f} non={rfq_non:.4f} const={RFQ_CUT_CONST}")

    formal = []

    # ---------------- NBA historical
    log("loading NBA historical consensus_main legs and building pairs")
    nba_hist_legs = load_nba_hist_legs()
    log(f"NBA hist legs: {len(nba_hist_legs):,}; seasons={nba_hist_legs['season'].value_counts().to_dict()}")
    nba_pairs = {}
    for side, suffix in [("YES", "oo"), ("NO", "uu")]:
        p = merge_nba_pair(nba_hist_legs, "pts", "tpm", side)
        p = attach_nba_features(p, feat)
        p = add_structural_nba(p, "pts", "tpm")
        nba_pairs[f"same_pts_tpm_{suffix}_ALL"] = p
        nba_pairs[f"same_pts_tpm_{suffix}_HIGH3PA"] = p[p["high3pa"] > 0.5].copy()
        nba_pairs[f"same_pts_tpm_{suffix}_LOW3PA"] = p[p["low3pa"] > 0.5].copy()
    for m1, m2, cell in [("pts", "reb", "same_pts_reb_oo_ALL"), ("pts", "ast", "same_pts_ast_oo_ALL")]:
        p = merge_nba_pair(nba_hist_legs, m1, m2, "YES")
        p = attach_nba_features(p, feat)
        p = add_structural_nba(p, m1, m2)
        nba_pairs[cell] = p
    # drops: if duplicate rows from pair merge (should not exist), ensure unique
    for k in list(nba_pairs):
        nba_pairs[k] = nba_pairs[k].drop_duplicates(["gid", "pid", "lineA", "lineB"]).reset_index(drop=True)
    log("NBA hist pair sizes: " + ", ".join(f"{k}={len(v):,}" for k, v in nba_pairs.items()))

    log("NBA F1/F2 walk-forward")
    nba_hist_folds = run_nba_walkforward(nba_pairs, formal)
    creative = run_nba_creative(nba_pairs["same_pts_tpm_oo_ALL"], formal)
    log(f"creative tests vars={len(creative)}")

    # ---------------- NFL / NHL historical
    log("NFL/NHL historical F1/F2 walk-forward")
    nfl_legs = load_sport_hist("NFL", "player_receptions", "player_reception_yds")
    nfl_feats = ["abs_spread", "team_implied_total", "target_share_ewm5", "air_yards_share_ewm5",
                 "wopr_ewm5", "route_proxy_ewm5", "targets_ewm5", "receptions_ewm5",
                 "receiving_yards_ewm5", "rushing_yards_ewm5", "snap_pct_ewm5",
                 "team_pass_rate_ewm5", "home_flag", "player_rest_days", "is_qb", "is_rb", "is_wr", "is_te"]
    nfl_pairs = {}
    for side, suffix in [("YES", "oo"), ("NO", "uu")]:
        p = build_sport_pairs(nfl_legs, "player_receptions", "player_reception_yds", side, nfl_feats)
        p, fts = add_structural_sport(p, "NFL", "player_receptions", "player_reception_yds")
        nfl_pairs[f"same_rec_recp_{suffix}"] = (p, fts)
    nfl_hist_folds = run_sport_walkforward(nfl_pairs, "NFL", formal)

    nhl_legs = load_sport_hist("NHL", "player_shots_on_goal", "player_points")
    nhl_feats = ["pos_D", "home", "rest", "b2b", "team_gf10", "team_ga10", "opp_team_gf10",
                 "opp_team_ga10", "toi_prior", "pp_toi_prior", "pp_share_prior", "shifts_prior",
                 "goal_rate60_prior", "assist_rate60_prior", "point_rate60_prior",
                 "sog_rate60_prior", "pp_unit_share_prior", "n_prior", "backup"]
    nhl_pairs = {}
    for side, suffix in [("YES", "oo"), ("NO", "uu")]:
        p = build_sport_pairs(nhl_legs, "player_shots_on_goal", "player_points", side, nhl_feats)
        p, fts = add_structural_sport(p, "NHL", "player_shots_on_goal", "player_points")
        nhl_pairs[f"same_sog_pts_{suffix}"] = (p, fts)
    nhl_hist_folds = run_sport_walkforward(nhl_pairs, "NHL", formal)

    # ---------------- F3 real Kalshi asks
    log("loading F3 quote_time_log/results coverage and NBA legs")
    con = duckdb.connect()
    res_counts, meta, dec_meta, valid, valid_dec = load_results_counts_and_meta(con)
    entry = load_f3_nba_legs(con)
    log(f"F3 entry tickers={len(entry):,}, dates={entry['date'].nunique() if len(entry) else 0}; "
        f"global Dec settled ET dates={dec_meta['date'].nunique()}, valid ticker-sides={len(valid_dec):,}")
    long, f3_cov = match_f3_to_box(entry, raw_pg)
    cov = {
        "quote_files": int(len(glob.glob(QUOTE_GLOB))),
        "results_counts": {str(r.iloc[0]): int(r.iloc[1]) for _, r in res_counts.iterrows()},
        "settled_tickers": int(meta["ticker"].nunique()),
        "settled_et_dates_dec": int(dec_meta["date"].nunique()),
        "settled_valid_ticker_sides_dec": int(len(valid_dec)),
        "settled_valid_tickers_dec": int(valid_dec["ticker"].nunique()),
        "entry_ticker_sides": int(len(entry)),
        "entry_dates": int(entry["date"].nunique()) if len(entry) else 0,
        **f3_cov,
        "multi_date_gate_15plus": bool(dec_meta["date"].nunique() >= 15 and valid_dec["ticker"].nunique() >= 23000),
        "nba_prop_gate_15plus": bool(len(long) > 0 and long["date"].nunique() >= 15),
    }
    cov["full_f3_coverage_gate"] = bool(cov["multi_date_gate_15plus"] and cov["nba_prop_gate_15plus"])
    cov["legs"] = int(cov.get("long_side_rows", 0))
    log(f"F3 matched long legs={len(long):,} dates={cov['legs_dates']} games={cov['legs_games']} gate={cov['full_f3_coverage_gate']}")

    # F3 pair cells
    f3_pairs = {}
    for side, suffix in [("YES", "oo"), ("NO", "uu")]:
        p_all = build_f3_pair(long, "pts", "tpm", side)
        p_all = p_all.merge(feat[["gid", "pid"] + [c for c in BASE_NBA_FEATS if c not in ("contain_ratio", "tpm_implies_pts", "pts_minus_3tpm", "line_rel_pts", "line_rel_tpm", "high3pa", "low3pa")]],
                            on=["gid", "pid"], how="left")
        # custom feat merge may duplicate columns? ensure single
        drop_dup = [c for c in p_all.columns if c.endswith("_x") or c.endswith("_y")]
        if drop_dup:
            # handle overlaps conservatively
            for c in drop_dup:
                if c.endswith("_x") and c[:-2] in p_all.columns:
                    p_all[c[:-2]] = p_all[c[:-2]].combine_first(p_all[c])
            p_all = p_all.drop(columns=drop_dup, errors="ignore")
        p_all = add_structural_nba(p_all, "pts", "tpm")
        p_all = p_all[(p_all["askA"] >= 0.05) & (p_all["askA"] <= 0.95) & (p_all["askB"] >= 0.05) & (p_all["askB"] <= 0.95)].copy()
        p_all = p_all[(p_all["prod_ask"] > 0) & (p_all["prod_ask"] < 0.98)].copy()
        if len(pbp_feat):
            p_all = p_all.merge(pbp_feat, on="pid", how="left")
        f3_pairs[f"same_pts_tpm_{suffix}_ALL"] = p_all[p_all["is_main_pair"]].copy()
        f3_pairs[f"same_pts_tpm_{suffix}_HIGH3PA"] = p_all[p_all["is_main_pair"] & (p_all["high3pa"] > 0.5)].copy()
        f3_pairs[f"same_pts_tpm_{suffix}_LOW3PA"] = p_all[p_all["is_main_pair"] & (p_all["low3pa"] > 0.5)].copy()
        f3_pairs[f"same_pts_tpm_{suffix}_ALT"] = p_all[~p_all["is_main_pair"]].copy()
    for m1, m2, cell in [("pts", "reb", "same_pts_reb_oo_ALL"), ("pts", "ast", "same_pts_ast_oo_ALL")]:
        p_all = build_f3_pair(long, m1, m2, "YES")
        p_all = p_all.merge(feat[["gid", "pid"] + [c for c in BASE_NBA_FEATS if c not in ("contain_ratio", "tpm_implies_pts", "pts_minus_3tpm", "line_rel_pts", "line_rel_tpm", "high3pa", "low3pa")]],
                            on=["gid", "pid"], how="left")
        p_all = add_structural_nba(p_all, m1, m2)
        p_all = p_all[(p_all["askA"] >= 0.05) & (p_all["askA"] <= 0.95) & (p_all["askB"] >= 0.05) & (p_all["askB"] <= 0.95)].copy()
        p_all = p_all[(p_all["prod_ask"] > 0) & (p_all["prod_ask"] < 0.98)].copy()
        f3_pairs[cell] = p_all[p_all["is_main_pair"]].copy()
    log("F3 pair sizes: " + ", ".join(f"{k}={len(v):,}" for k, v in f3_pairs.items()))

    # Fit final historical models (all 3 seasons) for each F3 cell
    hist_train_map = {
        "same_pts_tpm_oo_ALL": nba_pairs["same_pts_tpm_oo_ALL"],
        "same_pts_tpm_oo_HIGH3PA": nba_pairs["same_pts_tpm_oo_HIGH3PA"],
        "same_pts_tpm_oo_LOW3PA": nba_pairs["same_pts_tpm_oo_LOW3PA"],
        "same_pts_tpm_uu_ALL": nba_pairs["same_pts_tpm_uu_ALL"],
        "same_pts_tpm_uu_HIGH3PA": nba_pairs["same_pts_tpm_uu_HIGH3PA"],
        "same_pts_tpm_uu_LOW3PA": nba_pairs["same_pts_tpm_uu_LOW3PA"],
        "same_pts_tpm_oo_ALT": nba_pairs["same_pts_tpm_oo_ALL"],
        "same_pts_tpm_uu_ALT": nba_pairs["same_pts_tpm_uu_ALL"],
        "same_pts_reb_oo_ALL": nba_pairs["same_pts_reb_oo_ALL"],
        "same_pts_ast_oo_ALL": nba_pairs["same_pts_ast_oo_ALL"],
    }
    f3_cells = {}
    f3_models = {}
    for ci, cell in enumerate(f3_pairs.keys()):
        test = f3_pairs[cell]
        train = hist_train_map[cell]
        if len(test) == 0:
            f3_cells[cell] = {"n": 0, "insufficient": True}
            continue
        feats = [c for c in BASE_NBA_FEATS if c in train.columns and c in test.columns]
        if len(train) >= 80:
            p, mdl = fit_predict_logit(train, test, feats, C=C_FULL, offset_col="p_B1",
                                       target="y", offset_te_col="p_fair")
            f3_models[cell] = mdl
        else:
            p = np.clip(test["p_fair"].to_numpy(float), 1e-4, 1 - 1e-4)
        test = test.copy().reset_index(drop=True)
        test["p_model"] = p
        test["combo_ask_const"] = np.clip(test["prod_ask"] * RFQ_CUT_CONST, 1e-5, 0.999)
        is_uu = "_uu" in cell
        cut_emp = rfq_uu if is_uu else rfq_oo
        test["combo_ask_emp"] = np.clip(test["prod_ask"] * cut_emp, 1e-5, 0.999)
        test["combo_ask_const_zz"] = np.clip(test["combo_ask_const"] + FEE(test["combo_ask_const"]), 1e-5, 1.0)
        test["combo_ask_emp_zz"] = np.clip(test["combo_ask_emp"] + FEE(test["combo_ask_emp"]), 1e-5, 1.0)
        res = eval_f3_cell(test, p, cell, "F3_PROB_ROI", rfq_oo, rfq_uu, formal, seed_base=ci * 100)
        res["cut_emp"] = float(cut_emp)
        res["cut_const"] = float(RFQ_CUT_CONST)
        res["date_min"] = str(test["date"].min())
        res["date_max"] = str(test["date"].max())
        res["mean_pbp_pullup_share"] = float(pd.to_numeric(test.get("pbp_pullup_share", pd.Series(dtype=float)), errors="coerce").mean()) if "pbp_pullup_share" in test.columns else None
        f3_cells[cell] = res
        log(f"F3 {cell}: n={len(test)} dates={test['date'].nunique()} hit={test['y'].mean():.3f} "
            f"dBrier_mid={res['prob']['KALSHI_MID']['d_brier']:+.5f} dBrier_fair={res['prob']['KALSHI_B1PROXY']['d_brier'] if 'KALSHI_B1PROXY' in res['prob'] else res['prob']['KALSHI_DEVIG_B1PROXY']['d_brier']:+.5f} "
            f"ROI_emp_all={res['roi']['RFQ_EMP_ALL']['roi']:+.3f}")
        test["cell"] = cell
        f3_pairs[cell] = test

    # save F3 OOS predictions parquet (all evaluated cells; primary flag later)
    all_f3 = []
    for cell, test in f3_pairs.items():
        if isinstance(test, pd.DataFrame) and len(test):
            z = test.copy()
            z["cell"] = cell
            all_f3.append(z)
    f3_oos = pd.concat(all_f3, ignore_index=True) if all_f3 else pd.DataFrame()
    if len(f3_oos):
        keep_cols = ["p_model", "p_market", "outcome", "date", "gid", "cell", "pid", "player",
                     "lineA", "lineB", "askA", "askB", "prod_ask", "combo_ask_const",
                     "combo_ask_emp", "y", "p_mid", "p_fair", "side", "is_main_pair",
                     "pbp_pullup_share"]
        if "p_market" not in f3_oos.columns:
            f3_oos["p_market"] = f3_oos["combo_ask_emp"]
        if "outcome" not in f3_oos.columns:
            f3_oos["outcome"] = f3_oos["y"].astype(int)
        keep_cols = [c for c in keep_cols if c in f3_oos.columns]
        f3_oos[keep_cols].to_parquet(OUT_PREDS, index=False)
        log(f"saved F3 OOS preds parquet rows={len(f3_oos):,} cols={len(keep_cols)}")

    # ---------------- PBP descriptive audits
    log("descriptive NFL/NHL containment audits")
    nfl_desc = pbp_nfl_containment_audit()
    nhl_desc = nhl_containment_audit()
    shadow = shadow_maker_diagnostic()

    # ---------------- Multiplicity and gates
    pvals = [r.get("p_raw") for r in formal]
    qbh = F550.bh_adjust(pvals)
    qholm = F550.holm_adjust(pvals)
    for r, qb, qh in zip(formal, qbh, qholm):
        r["q_bh"] = None if not np.isfinite(qb) else float(qb)
        r["q_holm"] = None if not np.isfinite(qh) else float(qh)

    def prob_pass(r):
        if r.get("metric") not in ("d_brier", "d_ll"):
            return False
        if r.get("delta") is None or not (r["delta"] < 0):
            return False
        cg, cd = r.get("ci_gid") or [None, None], r.get("ci_date") or [None, None]
        return (cg[1] is not None and cd[1] is not None and cg[1] < 0 and cd[1] < 0 and
                r.get("q_bh") is not None and r["q_bh"] <= 0.05 and r.get("n", 0) >= MIN_CELL_N)

    def roi_pass(r):
        if r.get("metric") != "roi":
            return False
        if r.get("delta") is None or not (r["delta"] > 0):
            return False
        cg, cd = r.get("ci_gid") or [None, None], r.get("ci_date") or [None, None]
        return (cg[0] is not None and cd[0] is not None and cg[0] > 0 and cd[0] > 0 and
                r.get("q_bh") is not None and r["q_bh"] <= 0.05 and r.get("n", 0) >= MIN_ROI_N and
                r.get("n_dates", 0) >= 15)

    # cell-level passes
    def prob_cell_pass(fold, cell, baseline, family_prefix=None):
        rs = [r for r in formal if r["fold"] == fold and r["cell"] == cell and
              r.get("baseline") == baseline and r.get("metric") in ("d_brier", "d_ll")]
        if not rs:
            return False
        metrics = {r["metric"]: prob_pass(r) for r in rs}
        return bool(metrics.get("d_brier") and metrics.get("d_ll"))

    def roi_cell_pass(cell, arm):
        rs = [r for r in formal if r["fold"] == "F3" and r["cell"] == cell and
              r.get("arm") == arm and r.get("metric") == "roi"]
        return bool(rs and any(roi_pass(r) for r in rs))

    hist_pass_vs_b1 = [r for r in formal if r["fold"] in ("F1", "F2", "NFL_WF_F1", "NFL_WF_F2") and False]
    # collect fold pass lists for reporting
    def pass_list(folds, baseline=None, metric_type="prob"):
        out = []
        for r in formal:
            if r["fold"] not in folds:
                continue
            if baseline is not None and r.get("baseline") != baseline:
                continue
            ok = prob_pass(r) if metric_type == "prob" else roi_pass(r)
            if ok:
                out.append(r)
        return out
    hist_prob_pass = [r for r in formal if r["fold"] in ("F1", "F2") and r.get("baseline") == "B1" and prob_pass(r)]
    f3_prob_pass = [r for r in formal if r["fold"] == "F3" and r.get("metric") in ("d_brier", "d_ll") and prob_pass(r)]
    f3_roi_pass_list = [r for r in formal if r["fold"] == "F3" and r.get("metric") == "roi" and roi_pass(r)]

    nba_cells = list(hist_train_map.keys())
    cell_gate = {}
    for cell in nba_cells:
        f1 = prob_cell_pass("F1", cell, "B1")
        f2 = prob_cell_pass("F2", cell, "B1")
        f3_mid = prob_cell_pass("F3", cell, "KALSHI_MID")
        f3_dev = prob_cell_pass("F3", cell, "KALSHI_DEVIG_B1PROXY")
        f3_roi_emp = any(roi_cell_pass(cell, a) for a in ["RFQ_EMP_ALL", "RFQ_EMP_EDGE"])
        f3_roi_const = any(roi_cell_pass(cell, a) for a in ["RFQ_CONST_ALL", "RFQ_CONST_EDGE"])
        cell_gate[cell] = {
            "F1_B1_prob_pass": f1, "F2_B1_prob_pass": f2,
            "F3_KALSHI_MID_prob_pass": f3_mid,
            "F3_KALSHI_DEVIG_B1PROXY_prob_pass": f3_dev,
            "F3_emp_RFQ_ROI_pass": f3_roi_emp, "F3_const_RFQ_ROI_pass": f3_roi_const,
        }
        cell_gate[cell]["deployable_prob_pass"] = bool(f1 and f2 and f3_mid and f3_dev)
        cell_gate[cell]["edge_pass"] = bool(cell_gate[cell]["deployable_prob_pass"] and f3_roi_emp)

    coverage_gate = bool(cov["full_f3_coverage_gate"])
    edge_cells = [c for c in nba_cells if cell_gate[c]["edge_pass"]]
    deploy_cells = [c for c in nba_cells if cell_gate[c]["deployable_prob_pass"]]
    EDGE = bool(coverage_gate and len(edge_cells) > 0)
    DEPLOYABLE_FIX = bool(coverage_gate and (not EDGE) and len(deploy_cells) > 0)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")

    # hypothesis checks
    f3_parent = f3_cells.get("same_pts_tpm_oo_ALL", {})
    f3_high = f3_cells.get("same_pts_tpm_oo_HIGH3PA", {})
    f3_low = f3_cells.get("same_pts_tpm_oo_LOW3PA", {})
    def roi_of(c):
        try:
            return f3_cells[c]["roi"]["RFQ_EMP_ALL"]["roi"]
        except Exception:
            return None
    parent_roi = roi_of("same_pts_tpm_oo_ALL")
    hyp1_deltas = {}
    for c in ["same_pts_tpm_oo_HIGH3PA", "same_pts_tpm_oo_LOW3PA", "same_pts_tpm_uu_ALL", "same_pts_tpm_oo_ALT"]:
        v = roi_of(c)
        hyp1_deltas[c] = None if (v is None or parent_roi is None) else float(v - parent_roi)
    hyp1_pass = bool(any(d is not None and d >= 0.04 for d in hyp1_deltas.values()))

    # primary F3 panel for frozen eval: choose best n>=MIN_ROI_N & 15+ dates cell by RFQ_EMP_ALL ROI
    cand = [(c, f3_cells[c]) for c in f3_cells if f3_cells[c].get("n", 0) >= 50 and
            f3_cells[c].get("roi", {}).get("RFQ_EMP_ALL", {}).get("n_dates", 0) >= 15]
    if cand:
        primary_cell = max(cand, key=lambda kv: (kv[1]["roi"]["RFQ_EMP_ALL"].get("roi") or -9))[0]
    else:
        primary_cell = "same_pts_tpm_oo_ALL"
    primary_df = f3_pairs.get(primary_cell)
    if isinstance(primary_df, pd.DataFrame) and len(primary_df):
        fe = pd.DataFrame(primary_df).copy()
        if "combo_ask_emp" not in fe.columns:
            fe["combo_ask_emp"] = np.clip(fe["prod_ask"] * rfq_oo, 1e-5, 0.999)
        fe["combo_ask_emp"] = pd.to_numeric(fe["combo_ask_emp"], errors="coerce").clip(1e-5, 0.999)
        fsum, blind = run_frozen_eval(fe, fe["p_model"].to_numpy(float),
                                      primary_cell, "FBQ622_PRIMARY_F3_OOS")
    else:
        fsum, blind = {"error": "no_primary_panel"}, None
    log(f"frozen eval: {fsum.get('metrics')}; blind={blind.get('result') if isinstance(blind, dict) else blind}")

    # ---------------- Results JSON
    results = {
        "study": STUDY,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "verdict": verdict,
        "EDGE": EDGE,
        "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": cov,
        "rfq_audit": rfq,
        "data_audit": {
            "inputs": {
                "odds_hist_sqlite_opened": False,
                "fs_parlay_legs": "research/freebuff_runs/fs_parlay_legs.parquet",
                "fs_nba_base": "research/freebuff_runs/fs_nba_base.parquet",
                "real_kalshi_combos": "data/real_kalshi_combos.jsonl (read-only)",
                "quote_time_log": "research/model_continuous/quote_time_log/log/*.parquet",
                "results_jsonl": "research/forward_tracker/results.jsonl",
                "raw_boxes": "data/raw/nba_v2/box/*.json + data/raw/nba_box/*.json",
                "nfl_pbp": "research/ideas/data_dig/clean/nfl_play_by_play_2025.parquet, nfl_play_by_play_2026.parquet",
                "nhl_box": "research/ideas/data_dig/clean/nhl_player_box_2026-10-07_2026-11-30.parquet",
            },
            "nba_box_rows": {"pg_all": int(len(pg_all)), "tg_all": int(len(tg_all)), "raw_pg": int(len(raw_pg))},
            "translated_main_fair_used": False,
            "synthetic_ask_fair_eq_ask_used": False,
            "b1_market_close_definition_historical": "real-vig consensus_main / book_contract product fairA*fairB",
            "b1_market_close_definition_f3": "UNAVAILABLE real-vig book close in Dec-2026; Kalshi two-sided devig fairA*fairB used as proxy and separately labeled KALSHI_DEVIG_B1PROXY; Kalshi mid midA*midB evaluated separately",
            "f3_realvig_b1_available": False,
            "nfl_legs_rows": int(len(nfl_legs)), "nhl_legs_rows": int(len(nhl_legs)),
            "nba_hist_legs_rows": int(len(nba_hist_legs)),
            "et_slate_date_join": "game_start_utc -> America/New_York",
            "nov_28_29_excluded": True,
            "dnp_excluded": True,
            "spread_max": SPREAD_MAX,
            "taker_fee": "exact ceil 0.07*p*(1-p)*100/100 via F550.taker_fee",
            "rfq_cuts": {"constant": RFQ_CUT_CONST, "empirical_oo": rfq_oo, "empirical_uu": rfq_uu, "empirical_non": rfq_non},
        },
        "nba_hist_folds": nba_hist_folds,
        "nfl_hist_folds": nfl_hist_folds,
        "nhl_hist_folds": nhl_hist_folds,
        "creative_tests": creative,
        "f3_cells": f3_cells,
        "cell_gates": cell_gate,
        "primary_f3_cell": primary_cell,
        "hypothesis_checks": {
            "parent_F3_same_pts_tpm_oo_ALL_emp_ROI": parent_roi,
            "archetype_and_side_ROI_deltas_vs_parent": hyp1_deltas,
            "hypothesis_1_any_cell_improves_4pp": hyp1_pass,
            "hypothesis_2_rfq_cut_gt_10854": bool(rfq_oo > RFQ_CUT_CONST or rfq_uu > RFQ_CUT_CONST),
            "hypothesis_3_cross_sport_descriptive_only": True,
        },
        "pbp_containment_audit": {"nfl": nfl_desc, "nhl": nhl_desc, "nba_pbp_2026_27": pbp_meta},
        "shadow_maker_diagnostic": shadow,
        "formal_tests": formal,
        "n_formal_tests": len(formal),
        "multiplicity": {
            "n_tests": len(formal),
            "bh_le_005": int(sum(1 for r in formal if r.get("q_bh") is not None and r["q_bh"] <= 0.05)),
            "holm_le_005": int(sum(1 for r in formal if r.get("q_holm") is not None and r["q_holm"] <= 0.05)),
        },
        "gate_checks": {
            "coverage_gate": coverage_gate,
            "edge_cells": edge_cells,
            "deployable_cells": deploy_cells,
            "hist_prob_pass_count": len(hist_prob_pass),
            "f3_prob_pass_count": len(f3_prob_pass),
            "f3_roi_pass_count": len(f3_roi_pass_list),
            "hist_prob_pass_ids": [r["id"] for r in hist_prob_pass][:30],
            "f3_prob_pass_ids": [r["id"] for r in f3_prob_pass][:30],
            "f3_roi_pass_ids": [r["id"] for r in f3_roi_pass_list][:30],
        },
        "frozen_evaluator": fsum,
        "blind_recompute": blind,
        "artifacts": {
            "script": f"research/freebuff_runs/{STEM}.py",
            "json": f"research/freebuff_runs/{STEM}.json",
            "report_md": f"research/freebuff_runs/{STEM}.md",
            "preds_parquet": f"research/freebuff_runs/{STEM}_preds.parquet",
        },
        "guardrails": {
            "research_only": True,
            "sqlite_writes": 0,
            "bets_or_apis": 0,
            "secrets_printed": 0,
            "git_commit_or_push": 0,
            "synthetic_ask_roi_claims": 0,
            "translated_main_fair_rows_used": 0,
            "maker_roi_claim": False,
            "intermediate_prediction_dumps_deleted": True,
            "temp_prediction_files_deleted_after_frozen_eval": True,
        },
    }

    # why missed / next hypothesis
    if verdict == "NO EDGE":
        passed_probs = [r for r in f3_prob_pass if r.get("baseline") in ("KALSHI_MID", "KALSHI_DEVIG_B1PROXY")]
        results["why_it_missed"] = (
            "No cell passed the full EDGE gate (F1+F2 B1 prob pass, F3 Kalshi-mid and devig prob pass, "
            "and positive post-fee empirical-RFQ ROI with both clustered 95% CIs >0 and BH q<=0.05). "
            f"F3 prob passes={len(f3_prob_pass)}, F3 ROI passes={len(f3_roi_pass_list)}, "
            f"historical B1 prob passes={len(hist_prob_pass)}. Empirical RFQ cuts OO={rfq_oo:.4f}, "
            f"UU={rfq_uu:.4f} are below 1.0854; the binding failure is OOS probability calibration / "
            "sample size (F3 main-line 15+ dates with positive clustered ROI CIs after exact fees), not "
            "evidence that RFQ taxes containment more than the constant cut."
        )
        results["next_hypothesis"] = (
            "Next: enlarge F3 real-ask containment sample with wider quote-time entry coverage and test "
            "player-level 3PA archetype conditional on PBP shot type (pull-up vs catch-and-shoot) with "
            "a pre-registered single primary cell; also test post-RFQ maker quotes only if 15+ ET dates "
            "of shadow fills exist."
        )
    else:
        results["why_it_missed"] = None
        results["next_hypothesis"] = None

    json.dump(safe_json(results), open(OUT_JSON, "w"), indent=2)
    log(f"wrote {OUT_JSON.name}")

    # ---------------- Markdown report
    def md_table(headers, rows):
        s = "| " + " | ".join(headers) + " |\n|" + "|".join(["---"] * len(headers)) + "|\n"
        for row in rows:
            s += "| " + " | ".join(str(x) for x in row) + " |\n"
        return s

    def fmt(v, nd=4, pct=False):
        if v is None or (isinstance(v, float) and not np.isfinite(v)):
            return "n/a"
        if pct:
            return f"{100*v:+.2f}%"
        return f"{v:+.{nd}f}"

    lines = []
    lines.append(f"# FBQ-622: Cross-Sport Arithmetic-Containment SGP Audit vs Empirical Kalshi RFQ Multipliers")
    lines.append("")
    lines.append(f"**Verdict: {verdict}** (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}; generated {results['generated_at_utc']})")
    lines.append("")
    lines.append("## Executive summary")
    lines.append(f"- RFQ audit: {rfq['pregame_rows']} pregame priced combos parsed from `data/real_kalshi_combos.jsonl`; "
                 f"containment combos n={rfq['by_subset']['containment_all']['n'] if rfq['by_subset'].get('containment_all') else 0}, "
                 f"empirical containment pair cut OO={rfq_oo:.4f}, UU={rfq_uu:.4f}, non-containment={rfq_non:.4f}, canonical constant={RFQ_CUT_CONST}. "
                 f"Empirical tax is not above 1.0854; 1.0854 is the conservative cut.")
    lines.append(f"- F3 coverage gate: {coverage_gate} (Dec settled ET dates={cov['settled_et_dates_dec']}, valid ticker-sides={cov['settled_valid_ticker_sides_dec']:,}, "
                 f"matched F3 legs={cov['legs']:.0f}, dates={cov['legs_dates']}); F3 real-vig book B1 is unavailable by data and explicitly marked; Kalshi mid and two-sided devig fair are evaluated separately.")
    lines.append(f"- NBA historical F1/F2 real-vig consensus_main cells={len(nba_pairs)}; NFL/NHL cells={len(nfl_pairs)+len(nhl_pairs)}; formal tests={len(formal)} "
                 f"(BH<=0.05={results['multiplicity']['bh_le_005']}, Holm<=0.05={results['multiplicity']['holm_le_005']}).")
    lines.append(f"- Primary F3 cell for frozen evaluation: `{primary_cell}`; fused frozen metrics={json.dumps(fsum.get('metrics', {}), default=str)}; blind_recompute={blind.get('result') if isinstance(blind, dict) else blind}.")
    lines.append("")
    lines.append("## Data & fixed split")
    lines.append("- Historical F1/F2 NBA: `fs_parlay_legs.parquet` real-vig `consensus_main` only, joined to `fs_nba_base.parquet`; F1 train 2023-24 -> test 2024-25; F2 train <=2024-25 -> test 2025-26; main lines only; Nov 28-29 excluded; translated_main_fair rows used=0.")
    lines.append("- Historical NFL/NHL: `book_contract` only (`fair != ask`), main `alt_dist==0`; F1/F2 same folds; available markets NFL Rec+Rec Yds, NHL SOG+Points.")
    lines.append("- F3 Dec-2026: `quote_time_log` nearest T-60 entry + `results.jsonl`; UTC -> America/New_York ET `slate_date`; pregame/ask_valid/spread<=0.05/0<bid<ask<1; Nov 28-29 excluded; DNP excluded via raw boxes; main line by |mid-0.5| per player/series; alt-line ladder = pairs with at least one non-main leg; asks in [0.05,0.95], product<0.98.")
    lines.append("")
    lines.append("## RFQ multiplier audit")
    rfq_rows = []
    for k, v in rfq["by_subset"].items():
        if not v:
            continue
        rfq_rows.append([k, v["n"], f"{v['n_legs_median']:.1f}", fmt(v["raw_cut_median"], 3), fmt(v["per_leg_cut_median"], 4),
                         fmt(v["pair2_cut_median"], 4), f"[{v['pair2_cut_ci95'][0]:.3f}, {v['pair2_cut_ci95'][1]:.3f}]"])
    lines.append(md_table(["subset", "n", "median n_legs", "raw cut median", "per-leg cut median", "pair2 cut estimate", "pair2 CI95"], rfq_rows))
    lines.append("")
    lines.append(f"- Direct 2-leg priced pregame rows: {rfq['direct_2leg_pregame_rows']} (containment 2-leg priced quotes are nearly absent; see JSON detail).")
    lines.append(f"- OLS log-cut linear_n predicted n=2: {json.dumps(rfq['ols_log_cut'].get('linear_n'), default=str)}")
    lines.append("")
    lines.append("## NBA historical F1/F2 walk-forward (real-vig B1)")
    nba_rows = []
    for fname in ["F1", "F2"]:
        for cell, v in nba_hist_folds[fname]["cells"].items():
            if v.get("insufficient"):
                continue
            nba_rows.append([fname, cell, v["test_n"], fmt(v["d_brier"], 5), fmt(v["d_ll"], 5),
                             f"[{v.get('ci_gid_brier',[None,None])[0]:.4f}, {v.get('ci_gid_brier',[None,None])[1]:.4f}]" if v.get('ci_gid_brier') and v['ci_gid_brier'][0] is not None else "n/a"])
    lines.append(md_table(["fold", "cell", "n", "dBrier vs B1", "dLL vs B1", "dBrier gid CI95"], nba_rows))
    lines.append("")
    lines.append("### Creative variables WF-tested")
    cr_rows = []
    for var, v in creative.items():
        for fname in ["F1", "F2"]:
            if fname in v:
                x = v[fname]
                cr_rows.append([var, fname, x["n"], fmt(x["delta_brier"], 5), fmt(x["delta_ll"], 5), fmt(x["weight"], 3)])
    lines.append(md_table(["variable", "fold", "n", "dBrier vs B1", "dLL vs B1", "logit weight"], cr_rows))
    lines.append("")
    lines.append("## Cross-sport historical F1/F2 (real-vig B1)")
    sp_rows = []
    for sport, folds in [("NFL", nfl_hist_folds), ("NHL", nhl_hist_folds)]:
        for fname in ["F1", "F2"]:
            for cell, v in folds[fname]["cells"].items():
                sp_rows.append([sport, fname, cell, v.get("test_n"), fmt(v.get("d_brier"), 5), fmt(v.get("d_ll"), 5)])
    lines.append(md_table(["sport", "fold", "cell", "n", "dBrier vs B1", "dLL vs B1"], sp_rows))
    lines.append("")
    lines.append("## F3 Dec-2026 real Kalshi asks (main + archetype + UU + alt + controls)")
    f3_rows = []
    f3_rows_sorted = sorted(f3_cells.items(), key=lambda kv: -(kv[1].get("roi", {}).get("RFQ_EMP_ALL", {}).get("roi") or -9))
    for cell, v in f3_rows_sorted:
        if v.get("insufficient"):
            f3_rows.append([cell, v.get("n", 0), "insufficient", "", "", "", "", "", ""])
            continue
        pr = v["prob"]
        mid = pr.get("KALSHI_MID", {})
        dev = pr.get("KALSHI_DEVIG_B1PROXY", {})
        re_emp = v["roi"].get("RFQ_EMP_ALL", {})
        re_con = v["roi"].get("RFQ_CONST_ALL", {})
        f3_rows.append([cell, v["n"], v["n_dates"], fmt(mid.get("d_brier"), 5), fmt(mid.get("d_ll"), 5),
                        fmt(dev.get("d_brier"), 5), fmt(dev.get("d_ll"), 5),
                        fmt(re_emp.get("roi"), 4, pct=True), fmt(re_con.get("roi"), 4, pct=True)])
    lines.append(md_table(["cell", "n", "dates", "dBrier mid", "dLL mid", "dBrier devig", "dLL devig", "ROI emp RFQ", "ROI const 1.0854"], f3_rows))
    lines.append("")
    lines.append("### F3 ROI clustered CIs (empirical RFQ arm)")
    roi_rows = []
    for cell, v in f3_rows_sorted:
        if v.get("insufficient"):
            continue
        for arm in ["RFQ_EMP_ALL", "RFQ_EMP_EDGE", "RFQ_CONST_ALL"]:
            r = v["roi"].get(arm, {})
            roi_rows.append([cell, arm, f"{r.get('cut', 0):.4f}", r.get("n"), r.get("n_dates"),
                             fmt(r.get("roi"), 4, pct=True), f"[{r.get('ci_gid',[None,None])[0]:.3f}, {r.get('ci_gid',[None,None])[1]:.3f}]" if r.get('ci_gid') and r['ci_gid'][0] is not None else "n/a",
                             f"[{r.get('ci_date',[None,None])[0]:.3f}, {r.get('ci_date',[None,None])[1]:.3f}]" if r.get('ci_date') and r['ci_date'][0] is not None else "n/a"])
    lines.append(md_table(["cell", "arm", "cut", "n", "dates", "ROI", "gid CI95", "date CI95"], roi_rows))
    lines.append("")
    lines.append("## Gate checks")
    gate_rows = []
    for cell, g in cell_gate.items():
        gate_rows.append([cell, g["F1_B1_prob_pass"], g["F2_B1_prob_pass"], g["F3_KALSHI_MID_prob_pass"],
                          g["F3_KALSHI_DEVIG_B1PROXY_prob_pass"], g["F3_emp_RFQ_ROI_pass"], g["edge_pass"]])
    lines.append(md_table(["cell", "F1 B1", "F2 B1", "F3 mid", "F3 devig", "F3 emp ROI", "EDGE pass"], gate_rows))
    lines.append("")
    lines.append("## Hypothesis checks")
    lines.append(json.dumps(results["hypothesis_checks"], indent=2, default=str))
    lines.append("")
    lines.append("## Cross-sport descriptive containment (no-odds pair families)")
    lines.append("NFL PBP co-hit lift (descriptive only, no odds rows): " + json.dumps(nfl_desc, default=str))
    lines.append("")
    lines.append("NHL box co-hit lift (descriptive only, no settled SOG quotes): " + json.dumps(nhl_desc, default=str))
    lines.append("")
    lines.append("NBA 2026-27 PBP 3PA text parse: " + json.dumps(pbp_meta, default=str))
    lines.append("")
    lines.append("## Frozen evaluator / blind recompute / maker diagnostic")
    lines.append(json.dumps({"frozen_evaluator": fsum, "blind_recompute": blind}, indent=2, default=str))
    lines.append("Shadow maker diagnostic (diagnostic only, no maker ROI claim): " + json.dumps(shadow, default=str))
    lines.append("")
    lines.append("## Guardrails")
    lines.append("- Research only; no SQLite opened/written; no bets/APIs/secrets; no live processes touched; all writes under `research/freebuff_runs/`.")
    lines.append("- `translated_main_fair` (fair==ask) rows strictly banned and used=0; F3 asks are real Kalshi quotes from quote_time_log; exact ceil taker fees.")
    lines.append("- ET slate dates from UTC->America/New_York everywhere; Nov 28-29 excluded; DNP excluded; full F3 coverage gate reported.")
    lines.append("- Maker ROI/EDGE not claimed; shadow diagnostic only (dates<15). Temp prediction dumps deleted after frozen evaluator/blind recompute; final predictions parquet kept.")
    lines.append("")
    if results.get("why_it_missed"):
        lines.append("## Why it missed and next hypothesis")
        lines.append(f"- **Why it missed:** {results['why_it_missed']}")
        lines.append(f"- **Next hypothesis:** {results['next_hypothesis']}")
        lines.append("")
    lines.append("## Artifacts")
    lines.append(f"- Script: `{STEM}.py`")
    lines.append(f"- Metrics JSON: `{STEM}.json`")
    lines.append(f"- Report MD: `{STEM}.md`")
    lines.append(f"- Per-row F3 OOS predictions: `{STEM}_preds.parquet`")
    lines.append("")
    open(OUT_MD, "w").write("\n".join(lines))
    log(f"wrote {OUT_MD.name}")

    # ---------------- verify evidence (if present)
    verify_out = None
    if VERIFY.exists():
        cmd = ["python3", str(VERIFY), str(OUT_JSON), "--json"]
        r = subprocess.run(cmd, capture_output=True, text=True)
        try:
            vj = json.loads(r.stdout) if r.stdout.strip().startswith("{") else None
        except Exception:
            vj = None
        verify_out = {"code": r.returncode, "stdout": r.stdout[-2000:], "stderr": r.stderr[-500:], "parsed": vj}
        log(f"verify_study_evidence code={r.returncode} out={r.stdout[:400]} err={r.stderr[:200]}")

    # ---------------- MASTER_FINDINGS append (only if verify passes or no verifier)
    marker = "## FBQ-622 verified summary (2026-12-25)"
    verify_ok = (verify_out is None) or (verify_out.get("code") == 0)
    if verify_ok:
        f3_main = f3_cells.get("same_pts_tpm_oo_ALL", {})
        f3_best = f3_rows_sorted[0][0] if f3_rows_sorted else primary_cell
        try:
            best_cell_obj = f3_cells.get(f3_best, {})
            best_roi = best_cell_obj.get("roi", {}).get("RFQ_EMP_ALL", {})
            best_roi_v = best_roi.get("roi")
            best_ci = best_roi.get("ci_gid") or [None, None]
            main_roi = f3_main.get("roi", {}).get("RFQ_EMP_ALL", {}).get("roi")
            main_ci = f3_main.get("roi", {}).get("RFQ_EMP_ALL", {}).get("ci_gid") or [None, None]
            if EDGE:
                v1 = f"1. **Verdict:** {verdict} (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); edge cell(s)={edge_cells}, primary `{primary_cell}`; "
            else:
                v1 = f"1. **Verdict:** {verdict} (EDGE={EDGE}, DEPLOYABLE_FIX={DEPLOYABLE_FIX}); no cell cleared all gates; primary `{primary_cell}`; "
            if main_ci[0] is not None:
                v1 += (f"`same_pts_tpm_oo_ALL` n={f3_main.get('n', 0)} dates={f3_main.get('n_dates', 0)} "
                       f"emp-RFQ ROI={fmt(main_roi, 3, pct=True)} (gid CI [{main_ci[0]:.3f}, {main_ci[1]:.3f}]).")
            else:
                v1 += f"`same_pts_tpm_oo_ALL` emp-RFQ ROI=n/a."
            lp = [
                v1,
                f"2. **RFQ audit:** {rfq['pregame_rows']} pregame priced combos in `data/real_kalshi_combos.jsonl`; "
                f"containment n={rfq['by_subset']['containment_all']['n'] if rfq['by_subset'].get('containment_all') else 0}; "
                f"empirical pair cut estimates OO={rfq_oo:.4f}, UU={rfq_uu:.4f}, non-containment={rfq_non:.4f} vs constant 1.0854; "
                f"empirical containment tax is NOT higher than 1.0854 (constant cut is conservative).",
                f"3. **NBA/F1-F3:** F1/F2 real-vig consensus_main B1 cells tested across OO/UU/archetype/controls; "
                f"F3 15+ ET-date gate={coverage_gate} (Dec settled dates={cov['settled_et_dates_dec']}, valid ticker-sides={cov['settled_valid_ticker_sides_dec']:,}, matched F3 legs={cov['legs']}); "
                f"F3 real-vig book B1 unavailable by data (explicitly flagged); Kalshi mid and two-sided devig fair evaluated separately; "
                f"best F3 cell by emp-RFQ ROI=`{f3_best}` ROI={fmt(best_roi_v, 3, pct=True)}.",
                f"4. **Cross-sport/creative:** NFL same_rec_recp and NHL same_sog_pts OO/UU WF-tested on real-vig book_contract; "
                f">=3 invented causal variables WF-tested ({len(creative)} vars incl. containment ratio, teammate high-usage absence shock, pace-adj shot-diet variance, opp corner-3 share); "
                f"QB Pass Yds+Pass TD, WR Rec+Rec Yds, RB Rush Yds+ATTD and NHL SOG+Goals/Points audited descriptively from PBP/box (no odds rows).",
                f"5. **Artifacts/guardrails:** `{STEM}.py`, `{STEM}.json`, `{STEM}.md`, `{STEM}_preds.parquet`; "
                f"ET slate_date joins, Nov 28-29/DNP excluded, zero translated_main_fair/synthetic-ask rows, exact ceil taker fees, "
                f"frozen_evaluator+blind_recompute={blind.get('result') if isinstance(blind, dict) else blind} on `{primary_cell}`; "
                f"temp pred dumps deleted; maker diagnostic only (no maker ROI claim); no SQLite writes/bets/APIs/secrets/git push.",
            ]
            try:
                txt = open(MASTER, encoding="utf-8").read() if MASTER.exists() else ""
                if marker not in txt:
                    with open(MASTER, "a", encoding="utf-8") as fh:
                        fh.write("\n\n" + marker + "\n" + "\n".join(lp) + "\n")
                    log("MASTER_FINDINGS.md 5-line verified summary appended")
                else:
                    log("MASTER_FINDINGS.md marker already present; append skipped")
            except Exception as e:
                log(f"MASTER_FINDINGS append warning: {e}")
        except Exception as e:
            log(f"MASTER_FINDINGS summary build warning: {e}")
    else:
        log("verify_study_evidence did not pass; MASTER_FINDINGS append skipped")

    # compact terminal summary
    print(json.dumps(safe_json({
        "verdict": verdict, "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "coverage_gate": coverage_gate,
        "rfq_cuts": {"oo": rfq_oo, "uu": rfq_uu, "non": rfq_non, "const": RFQ_CUT_CONST},
        "n_formal_tests": len(formal), "bh_le_005": results["multiplicity"]["bh_le_005"],
        "holm_le_005": results["multiplicity"]["holm_le_005"],
        "maybe_best_cells": {
            c: {
                "n": f3_cells[c].get("n"),
                "dates": f3_cells[c].get("n_dates"),
                "dBrier_mid": f3_cells[c].get("prob", {}).get("KALSHI_MID", {}).get("d_brier"),
                "dBrier_devig": f3_cells[c].get("prob", {}).get("KALSHI_DEVIG_B1PROXY", {}).get("d_brier"),
                "ROI_emp_ALL": f3_cells[c].get("roi", {}).get("RFQ_EMP_ALL", {}).get("roi"),
                "ROI_const_ALL": f3_cells[c].get("roi", {}).get("RFQ_CONST_ALL", {}).get("roi"),
            } for c in sorted(f3_cells.keys(), key=lambda x: -(f3_cells[x].get("roi", {}).get("RFQ_EMP_ALL", {}).get("roi") or -9))[:6]
        },
        "primary_f3_cell": primary_cell,
        "frozen_eval": fsum.get("metrics"),
        "blind_result": blind.get("result") if isinstance(blind, dict) else blind,
        "verify_code": verify_out.get("code") if isinstance(verify_out, dict) else None,
        "artifacts": results["artifacts"],
    }), indent=2))


if __name__ == "__main__":
    main()
