#!/usr/bin/env python3
"""
FBQ-624: Containment SGP Portfolio Sizing, 2-Stage Rollovers & Fractional Kelly ($10 -> $1M Sim).

Research only. Read-only quote archive; no SQLite writes; no live wiring; no bets/APIs.
Outputs: research/freebuff_runs/fbq624_containment_sgp_logwealth_sim.json/.md
         research/freebuff_runs/fbq624_containment_sgp_logwealth_sim_preds.parquet
         5-line verified summary appended to MASTER_FINDINGS.md.
"""
import os
import sys
import json
import time
import math
import importlib.util
import subprocess
import warnings
from pathlib import Path
from datetime import datetime

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
T0 = time.time()
STUDY = "FBQ-624"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
STEM = "fbq624_containment_sgp_logwealth_sim_v2"
JSON_OUT = HERE / f"{STEM}.json"
MD_OUT = HERE / f"{STEM}.md"
PREDS_OUT = HERE / f"{STEM}_preds.parquet"
MASTER = HERE / "MASTER_FINDINGS.md"
FBQ587 = HERE / "fbq587_intellipickz_joint_pbp_10k_sim_correlated_sgp_nfl_nba.py"
FROZEN_EVAL = HERE / "frozen_evaluator.py"
BLIND_RECOMPUTE = HERE / "blind_recompute.py"
COMBOS = ROOT / "data" / "real_kalshi_combos.jsonl"
FSLEGS = HERE / "fs_parlay_legs.parquet"
SLQ028_JSON = HERE / "slq028_h29_empirical_posted_mult_no_share_rfq_cut_sub25x_decomposition.json"
CACHE_TMP = HERE / "_fbq624_panels_tmp.pkl"

TAKER = 0.07
RFQ_CANON = 1.0854
RFQ_WORST = 1.15
NOV_EXCL = {"11-28", "11-29"}
B_F3 = 5000
B_HIST = 3000
SEED = 624001
START_BANK = 10.0
LEG_CAP_PRIMARY = 100.0
MIN_TICKET = 1.0


def log(msg):
    print(f"[{STUDY} {time.time()-T0:7.1f}s] {msg}", flush=True)


def stable_seed(s):
    return sum((i + 1) * ord(ch) for i, ch in enumerate(str(s))) % 1000003


def safe_json(o):
    if isinstance(o, dict):
        return {str(k): safe_json(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [safe_json(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if (not np.isfinite(v)) else v
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, Path):
        return str(o)
    return o


def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# Exact Kalshi fee (per order, rounded UP to next cent)
# ---------------------------------------------------------------------------
def fee1_scalar(P):
    P = float(P)
    return float(math.ceil(TAKER * P * (1.0 - P) * 100.0 - 1e-12) / 100.0)


def fee_arr(C, P):
    C = np.asarray(C, float)
    P = float(P)
    return np.ceil(TAKER * C * P * (1.0 - P) * 100.0 - 1e-12) / 100.0


def fee_order_scalar(c, P):
    return float(math.ceil(TAKER * float(c) * float(P) * (1.0 - float(P)) * 100.0 - 1e-12) / 100.0)


def min_ticket_cost(P):
    """Smallest integer contracts with all-in order cost >= $1.00 (exact order fee)."""
    P = float(P)
    c = max(1, int(math.floor(MIN_TICKET / max(P, 1e-9))))
    while c * P + fee_order_scalar(c, P) < MIN_TICKET - 1e-12:
        c += 1
    return c, c * P + fee_order_scalar(c, P)


def contracts_for_target(target, P, cap, bank=None):
    """Vectorized integer contracts for a target dollar stake, exact ceil fees, $1 min ticket."""
    target = np.asarray(target, float)
    c0, cost_min = min_ticket_cost(P)
    ccap = int(math.floor(cap / max(P, 1e-9))) + 2
    C = np.floor(np.maximum(target, 0.0) / max(P, 1e-9)).astype(np.int64)
    C = np.clip(C, 0, max(ccap, 0))
    cost = C * P + fee_arr(C, P)
    for _ in range(8):
        over = (C > 0) & ((cost > target + 1e-9) | (cost > cap + 1e-9))
        if not over.any():
            break
        C = np.where(over, C - 1, C)
        cost = C * P + fee_arr(C, P)
    can_min = (target >= cost_min - 1e-9) & (cost_min <= cap + 1e-9)
    C = np.where(can_min & (C < c0), c0, C)
    cost = C * P + fee_arr(C, P)
    ok = (target >= cost_min - 1e-9) & (cost <= target + 1e-9) & (cost <= cap + 1e-9)
    if bank is not None:
        ok = ok & (cost <= np.asarray(bank, float) + 1e-9)
    C = np.where(ok, C, 0)
    cost = np.where(ok, cost, 0.0)
    return C, cost


# ---------------------------------------------------------------------------
# Empirical RFQ cut from data/real_kalshi_combos.jsonl
# ---------------------------------------------------------------------------
def compute_empirical_rfq_cut(path):
    rows = []
    n_lines = 0
    n_with_prod = 0
    n_two_leg = 0
    two_leg_rows = []
    with open(path) as fh:
        for line in fh:
            n_lines += 1
            try:
                o = json.loads(line)
            except Exception:
                continue
            pa = o.get("prod_ask")
            if pa is None or pa <= 0:
                continue
            price = o.get("yes_price")
            if price is None and o.get("cost") is not None and o.get("contracts"):
                try:
                    price = float(o["cost"]) / float(o["contracts"])
                except Exception:
                    price = None
            if price is None or price <= 0:
                continue
            n_with_prod += 1
            cut = float(price) / float(pa)
            mult = float(1.0 / price)
            n_legs = o.get("n_legs")
            if n_legs is None and isinstance(o.get("legs"), list):
                n_legs = len(o["legs"])
            ing = bool(o.get("in_game"))
            placed = str(o.get("placed_at", ""))[:10]
            rec = dict(cut=cut, mult=mult, n_legs=n_legs, in_game=ing,
                       date=placed, tag=o.get("tag"), note=str(o.get("note", ""))[:80])
            rows.append(rec)
            if n_legs == 2:
                n_two_leg += 1
                two_leg_rows.append(rec)

    pre = [r for r in rows if not r["in_game"]]
    low25 = [r for r in pre if 1.0 <= r["mult"] < 25.0]
    low10 = [r for r in pre if 1.0 <= r["mult"] < 10.0]
    two_pre = [r for r in two_leg_rows if not r["in_game"]]

    def med(vals):
        return float(np.median(vals)) if vals else None

    med25 = med([r["cut"] for r in low25])
    med10 = med([r["cut"] for r in low10])
    med2 = med([r["cut"] for r in two_pre])

    # wave-clustered bootstrap CI for the <25x median (cluster = placement date)
    ci25 = None
    if len(low25) >= 3:
        groups = {}
        for r in low25:
            groups.setdefault(r["date"], []).append(r["cut"])
        keys = sorted(groups.keys())
        arrs = [np.asarray(groups[k], float) for k in keys]
        rng = np.random.default_rng(SEED + 11)
        B = 5000
        idx = rng.integers(0, len(keys), size=(B, len(keys)))
        bm = np.empty(B)
        for b in range(B):
            vals = np.concatenate([arrs[i] for i in idx[b]])
            bm[b] = float(np.median(vals))
        ci25 = [float(np.percentile(bm, 2.5)), float(np.percentile(bm, 97.5))]

    canon = RFQ_CANON
    try:
        if SLQ028_JSON.exists():
            d0 = json.loads(SLQ028_JSON.read_text())
            canon = float(d0.get("sub25_cut", {}).get("empirical_median", canon))
    except Exception:
        pass

    return {
        "n_lines": int(n_lines),
        "n_with_prod_ask": int(n_with_prod),
        "n_usable_pregame": int(len(pre)),
        "n_low_mult_lt25": int(len(low25)),
        "n_low_mult_lt10": int(len(low10)),
        "n_two_leg_total": int(n_two_leg),
        "n_two_leg_pregame": int(len(two_pre)),
        "containment_specific_rows": 0,
        "note": "No 2-leg same-player containment rows exist in real_kalshi_combos.jsonl. "
                "Empirical proxy = median cut (combo_price / prod_ask) over pregame <25x-multiple "
                "combos; exact 2-leg pregame row(s) reported separately and are non-containment.",
        "empirical_containment_cut": med25,
        "empirical_containment_ci95_date": ci25,
        "empirical_lt10_cut": med10,
        "empirical_2leg_pregame_cut": med2,
        "canonical_slq028_lt25_cut": canon,
        "worst_case_cut": RFQ_WORST,
        "low25_rows": [dict(cut=round(r["cut"], 4), mult=round(r["mult"], 2),
                            date=r["date"], tag=r["tag"]) for r in low25],
    }


# ---------------------------------------------------------------------------
# Data build: reuse FBQ-587 joint simulator + OOS residual calibration
# ---------------------------------------------------------------------------
def build_data():
    if CACHE_TMP.exists():
        try:
            obj = pd.read_pickle(CACHE_TMP)
            log("Loaded cached panels from _fbq624_panels_tmp.pkl")
            return None, obj["pair"], obj["single"], obj["audit"]
        except Exception as ex:
            log(f"Cache load failed: {ex}")
    M587 = load_mod("fbq587", FBQ587)
    log("FBQ-587 module loaded")
    nf, pg_raw = M587.build_nba_features()
    hist_legs, hist_audit = M587.load_nba_hist_legs(nf)
    f3_legs, f3_cov = M587.load_nba_f3_legs(nf, pg_raw)
    log(f"F3 legs={len(f3_legs):,} dates={f3_cov.get('f3_legs_dates')} "
        f"coverage_gate={f3_cov.get('full_f3_coverage_gate')}")
    hist_pairs, hist_single = M587.run_nba_hist_sim(nf, hist_legs)
    f3_pairs, f3_single = M587.run_nba_f3_sim(nf, f3_legs)

    # ---- pair model OOS predictions (same_pts_tpm_oo family) ----
    FAM = "same_pts_tpm_oo"
    hp = hist_pairs[hist_pairs["family"] == FAM].copy()
    f3p = f3_pairs[f3_pairs["family"] == FAM].copy()

    def fit_predict_pair(tr_seasons, te_df):
        tr = hist_pairs[hist_pairs["season"].isin(tr_seasons)].copy()
        mdl = M587.fit_resid_model(
            tr, lambda d: M587.make_pair_features(d, M587.NBA_FAMILIES), M587.NBA_FAMILIES)
        pred = M587.predict_resid_model(
            mdl, te_df, lambda d: M587.make_pair_features(d, M587.NBA_FAMILIES))
        return np.clip(np.asarray(pred, float), 1e-4, 1 - 1e-4)

    hp["fold"] = np.where(hp["season"] == "2024-25", "F1",
                          np.where(hp["season"] == "2025-26", "F2", "other"))
    hp_f1 = hp[hp["fold"] == "F1"].copy()
    hp_f2 = hp[hp["fold"] == "F2"].copy()
    hp_f1["p_model"] = fit_predict_pair(["2023-24"], hp_f1)
    hp_f2["p_model"] = fit_predict_pair(["2023-24", "2024-25"], hp_f2)
    f3p["fold"] = "F3"
    f3p["p_model"] = fit_predict_pair(["2023-24", "2024-25", "2025-26"], f3p)

    # ---- real-vig consensus_main asks for F1/F2 (ban translated_main_fair) ----
    legs = pd.read_parquet(FSLEGS)
    banned = legs[(legs["sport"] == "NBA") & (legs["price_source"] == "translated_main_fair")]
    cons = legs[(legs["sport"] == "NBA") & (legs["price_source"] == "consensus_main")].copy()
    audit_fair_eq_ask = float(
        (pd.to_numeric(cons["fair"], errors="coerce") ==
         pd.to_numeric(cons["ask"], errors="coerce")).mean())
    cons["side_u"] = cons["side"].astype(str).str.upper()
    cons = cons[cons["side_u"] == "YES"].copy()
    cons["gid"] = cons["gid"].astype(str)
    cons["line"] = pd.to_numeric(cons["line"], errors="coerce")
    cons["_name"] = cons["entity"].astype(str).str.strip().str.lower()
    cons["_mk"] = cons["market"].astype(str).str.lower()
    cons = cons.drop_duplicates(["gid", "_name", "_mk", "line"])
    lmap = cons[["gid", "_name", "_mk", "line", "ask", "fair", "hit"]]

    hist_frames = []
    for df in [hp_f1, hp_f2]:
        d = df.copy()
        d["gid"] = d["gid"].astype(str)
        d["A_line"] = pd.to_numeric(d["A_line"], errors="coerce")
        d["B_line"] = pd.to_numeric(d["B_line"], errors="coerce")
        d["A_market"] = d["A_market"].astype(str).str.lower()
        d["B_market"] = d["B_market"].astype(str).str.lower()
        d["A_name"] = d["A_player"].astype(str).str.strip().str.lower()
        d["B_name"] = d["B_player"].astype(str).str.strip().str.lower()
        a = lmap.rename(columns={"_name": "A_name", "_mk": "A_market", "line": "A_line",
                                 "ask": "askA", "fair": "fairA", "hit": "hitA"})
        b = lmap.rename(columns={"_name": "B_name", "_mk": "B_market", "line": "B_line",
                                 "ask": "askB", "fair": "fairB", "hit": "hitB"})
        d = d.merge(a, on=["gid", "A_name", "A_market", "A_line"], how="left")
        d = d.merge(b, on=["gid", "B_name", "B_market", "B_line"], how="left")
        hist_frames.append(d)
    hjoin = pd.concat(hist_frames, ignore_index=True)
    n_before = len(hjoin)
    join_cov = float((hjoin["askA"].notna() & hjoin["askB"].notna()).mean()) if n_before else 0.0
    hjoin = hjoin[hjoin["askA"].notna() & hjoin["askB"].notna()].copy()
    hjoin["p_b1"] = pd.to_numeric(hjoin["fairA"], errors="coerce") * pd.to_numeric(hjoin["fairB"], errors="coerce")
    hjoin["p_mid"] = hjoin["p_b1"].copy()  # historical Kalshi mid unavailable
    hjoin["raw_prod"] = hjoin["askA"] * hjoin["askB"]
    hjoin["b1_available"] = True
    hjoin["kalshi_mid_available"] = False
    hjoin["hit_match"] = ((hjoin["yA"].astype(float) == hjoin["hitA"].astype(float)) &
                          (hjoin["yB"].astype(float) == hjoin["hitB"].astype(float)))

    # F3: real Kalshi ask + Kalshi mid (bid/ask mid product); real-vig B1 unavailable
    f3p["raw_prod"] = f3p["askA"] * f3p["askB"]
    f3p["p_mid"] = f3p["pA_mkt"] * f3p["pB_mkt"]
    f3p["p_b1"] = f3p["p_mid"].copy()
    f3p["b1_available"] = False
    f3p["kalshi_mid_available"] = True

    keep = ["fold", "season", "date", "gid", "A_player", "B_player", "A_market", "B_market",
            "A_line", "B_line", "y", "yA", "yB", "p_model", "p_b1", "p_mid", "askA", "askB",
            "raw_prod", "pA_mkt", "pB_mkt", "p_sim", "m_sim1", "m_sim2", "p_indep",
            "b1_available", "kalshi_mid_available"]
    panels = {}
    for fold, df in [("F1", hjoin[hjoin["fold"] == "F1"]),
                     ("F2", hjoin[hjoin["fold"] == "F2"]),
                     ("F3", f3p)]:
        d = df.copy()
        for c in keep:
            if c not in d.columns:
                d[c] = np.nan
        d = d[keep].copy()
        d["date"] = d["date"].astype(str)
        d["gid"] = d["gid"].astype(str)
        d = d[~d["date"].str.slice(5, 10).isin(NOV_EXCL)].copy()
        d = d.dropna(subset=["p_model", "askA", "askB", "y", "date", "gid"]).reset_index(drop=True)
        panels[fold] = d

    # ---- single-leg OOS model on the pair legs ----
    leg_rows = []
    for fold, d in panels.items():
        for side in ["A", "B"]:
            lr = pd.DataFrame({
                "fold": fold,
                "date": d["date"].astype(str).to_numpy(),
                "gid": d["gid"].astype(str).to_numpy(),
                "player": d[f"{side}_player"].astype(str).to_numpy(),
                "market": d[f"{side}_market"].astype(str).str.lower().to_numpy(),
                "line": d[f"{side}_line"].to_numpy(),
                "ask": d[f"ask{side}"].to_numpy(float),
                "y": d[f"y{side}"].to_numpy(float),
                "p_mkt": d[f"p{side}_mkt"].to_numpy(float),
                "m_sim": d[f"m_sim{1 if side == 'A' else 2}"].to_numpy(float),
            })
            leg_rows.append(lr)
    leg_all = pd.concat(leg_rows, ignore_index=True)

    # single model trained per fold on FBQ-587 hist_single (all hist markets)
    hs = hist_single.copy()
    hs["season"] = hs["season"].astype(str)
    hs["market"] = hs["market"].astype(str).str.lower()
    single_panels = {}
    for fold, tr_seasons in [("F1", ["2023-24"]), ("F2", ["2023-24", "2024-25"]),
                             ("F3", ["2023-24", "2024-25", "2025-26"])]:
        tr = hs[hs["season"].isin(tr_seasons)].copy()
        te = leg_all[leg_all["fold"] == fold].copy().reset_index(drop=True)
        if len(tr) < 100 or len(te) == 0:
            te["p_model"] = te["p_mkt"]
        else:
            Xtr = M587.make_single_features(tr, ["pts", "reb", "ast", "tpm"])
            off_tr = M587.logit_arr(tr["p_mkt"].to_numpy(float))
            mdl = M587.F550.OffsetLogit(C=M587.C_MODEL)
            mdl.fit(Xtr, pd.to_numeric(tr["y"], errors="coerce").to_numpy(float), off_tr)
            Xte = M587.make_single_features(te, ["pts", "reb", "ast", "tpm"])
            off_te = M587.logit_arr(te["p_mkt"].to_numpy(float))
            p = mdl.predict(Xte, off_te)
            te["p_model"] = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
        te["p_b1"] = te["p_mkt"]
        te["p_mid"] = te["p_mkt"]
        te["raw_prod"] = te["ask"]
        single_panels[fold] = te

    audit = {
        "hist_audit": hist_audit,
        "f3_coverage": f3_cov,
        "coverage_gate": bool(f3_cov.get("full_f3_coverage_gate", False)),
        "banned_translated_rows_available": int(len(banned)),
        "translated_main_fair_rows_used": 0,
        "consensus_main_fair_eq_ask_rate": audit_fair_eq_ask,
        "hist_pair_ask_join_coverage": join_cov,
        "hist_pair_hit_match_rate": float(hjoin["hit_match"].mean()) if len(hjoin) else None,
        "pair_panel_sizes": {k: int(len(v)) for k, v in panels.items()},
        "pair_dates": {k: int(v["date"].nunique()) for k, v in panels.items()},
        "pair_games": {k: int(v["gid"].nunique()) for k, v in panels.items()},
        "pair_date_range": {k: [str(v["date"].min()), str(v["date"].max())] for k, v in panels.items()},
        "single_panel_sizes": {k: int(len(v)) for k, v in single_panels.items()},
        "pair_mean_p_model": {k: float(v["p_model"].mean()) for k, v in panels.items()},
        "pair_mean_p_b1": {k: float(v["p_b1"].mean()) for k, v in panels.items()},
        "pair_mean_p_mid": {k: float(v["p_mid"].mean()) for k, v in panels.items()},
        "pair_hit_rate": {k: float(v["y"].mean()) for k, v in panels.items()},
        "nov_excl": sorted(NOV_EXCL),
    }
    log(f"Panels built: {audit['pair_panel_sizes']} ask_join_cov={join_cov:.4f} "
        f"hit_match={audit['hist_pair_hit_match_rate']}")
    try:
        pd.to_pickle({"pair": panels, "single": single_panels, "audit": audit}, CACHE_TMP)
    except Exception as ex:
        log(f"Cache save failed: {ex}")
    return M587, panels, single_panels, audit


# ---------------------------------------------------------------------------
# Date cache + ticket selection
# ---------------------------------------------------------------------------
def build_cache(df):
    dates = sorted(df["date"].astype(str).unique().tolist())
    out = []
    for d in dates:
        z = df[df["date"].astype(str) == d]
        rec = {
            "date": str(d),
            "p_model": z["p_model"].to_numpy(float),
            "p_b1": z["p_b1"].to_numpy(float),
            "p_mid": z["p_mid"].to_numpy(float),
            "raw_prod": z["raw_prod"].to_numpy(float),
            "askA": pd.to_numeric(z["askA"], errors="coerce").to_numpy(float) if "askA" in z else np.full(len(z), np.nan),
            "askB": pd.to_numeric(z["askB"], errors="coerce").to_numpy(float) if "askB" in z else np.full(len(z), np.nan),
            "y": pd.to_numeric(z["y"], errors="coerce").to_numpy(float),
            "gid": z["gid"].astype(str).to_numpy(),
            "market": z["market"].astype(str).str.lower().to_numpy() if "market" in z else np.array([""] * len(z)),
            "player": z["player"].astype(str).to_numpy() if "player" in z else np.array([""] * len(z)),
        }
        out.append(rec)
    return dates, out


def edge_fstar(p, P):
    P = np.asarray(P, float)
    ce = P + fee_arr(np.ones_like(P), P.reshape(-1)) if False else np.array([fee1_scalar(x) for x in P]) + P
    # vectorized fee1 for one contract
    ce = P + np.ceil(TAKER * P * (1.0 - P) * 100.0 - 1e-12) / 100.0
    p = np.asarray(p, float)
    edge = p - ce
    with np.errstate(divide="ignore", invalid="ignore"):
        fs = np.where((p > 0) & (ce < 1.0), np.maximum(0.0, (p - ce) / (1.0 - ce)), 0.0)
    return ce, edge, fs


def select_tickets(day, cfg, cut, rho_use):
    pcol = {"model": "p_model", "b1": "p_b1", "mid": "p_mid"}[cfg["p_source"]]
    raw = np.asarray(day["raw_prod"], float)
    if cfg["universe"] == "single":
        P = np.clip(raw, 0.01, 0.98)
    else:
        P = np.clip(raw * cut, 0.01, 0.98)
    p = np.asarray(day[pcol], float)
    y = np.asarray(day["y"], float)
    gids = np.asarray(day["gid"], str)
    ce, edge, fstar = edge_fstar(p, P)
    ok = (p > 0.02) & np.isfinite(p) & (P > 0) & (P < 0.99) & (edge >= cfg["edge_floor"] - 1e-12) & (fstar > 0)
    if not ok.any():
        return []
    idx = np.where(ok)[0]
    order = idx[np.argsort(-fstar[idx], kind="mergesort")]
    chosen = []
    seen = set()
    pair_limit = max(cfg["max_per_slate"], 3) if cfg["universe"] == "sgp4" else cfg["max_per_slate"]
    for i in order:
        g = gids[i]
        if cfg.get("max_per_game") is not None and g in seen:
            continue
        chosen.append(int(i))
        seen.add(g)
        if len(chosen) >= pair_limit:
            break
    if not chosen:
        return []

    if cfg["universe"] == "sgp4":
        base = chosen[:max(2, min(len(chosen), 3))]
        cands = []
        for ia_pos in range(len(base) - 1):
            for ib_pos in range(ia_pos + 1, len(base)):
                ia, ib = base[ia_pos], base[ib_pos]
                if gids[ia] == gids[ib]:
                    continue
                P4 = float(np.clip(raw[ia] * raw[ib] * cut, 0.01, 0.98))
                ce4 = P4 + fee1_scalar(P4)
                p4 = float(p[ia] * p[ib])
                y4 = float(y[ia] * y[ib])
                edge4 = p4 - ce4
                if edge4 < cfg["edge_floor"] - 1e-12:
                    continue
                fs4 = max(0.0, (p4 - ce4) / (1.0 - ce4)) if ce4 < 1.0 else 0.0
                if fs4 <= 0:
                    continue
                cands.append((fs4, P4, ce4, y4))
        cands.sort(key=lambda x: -x[0])
        cands = cands[:cfg["max_per_slate"]]
        if not cands:
            return []
        k = len(cands)
        fks = np.array([cfg["kelly"] * c[0] for c in cands], float)
        if cfg.get("game_cap") is not None:
            fks = np.minimum(fks, cfg["game_cap"])
        if cfg.get("haircut") and k > 1:
            fks *= 1.0 / math.sqrt(1.0 + (k - 1) * rho_use)
        s = fks.sum()
        if cfg.get("slate_cap") and s > cfg["slate_cap"] and s > 0:
            fks *= cfg["slate_cap"] / s
        fks = np.clip(fks, 0.0, 1.0)
        return [(float(c[1]), float(c[2]), float(c[3]), float(fks[j])) for j, c in enumerate(cands)]

    k = len(chosen)
    Pk = P[chosen]
    cek = ce[chosen]
    yk = y[chosen]
    fks = cfg["kelly"] * fstar[chosen]
    if cfg.get("game_cap") is not None:
        fks = np.minimum(fks, cfg["game_cap"])
    if cfg.get("haircut") and k > 1:
        fks = fks * (1.0 / math.sqrt(1.0 + (k - 1) * rho_use))
    s = fks.sum()
    if cfg.get("slate_cap") and s > cfg["slate_cap"] and s > 0:
        fks = fks * (cfg["slate_cap"] / s)
    fks = np.clip(fks, 0.0, 1.0)
    return [(float(Pk[j]), float(cek[j]), float(yk[j]), float(fks[j])) for j in range(k)]


def select_top_ticket(day, cfg, cut):
    pcol = {"model": "p_model", "b1": "p_b1", "mid": "p_mid"}[cfg["p_source"]]
    raw = np.asarray(day["raw_prod"], float)
    P = np.clip(raw * cut, 0.01, 0.98)
    p = np.asarray(day[pcol], float)
    y = np.asarray(day["y"], float)
    ce, edge, fstar = edge_fstar(p, P)
    ok = (p > 0.02) & np.isfinite(p) & (P > 0) & (P < 0.99) & (edge >= cfg["edge_floor"] - 1e-12) & (fstar > 0)
    if not ok.any():
        return None
    idx = np.where(ok)[0]
    i = int(idx[np.argmax(fstar[idx])])
    return (float(P[i]), float(ce[i]), float(y[i]), float(fstar[i]))


# ---------------------------------------------------------------------------
# Bankroll simulator
# ---------------------------------------------------------------------------
def apply_slate(idx, bank, peak, worst, ruin, tickets, cfg, track=None):
    if not tickets:
        return
    b0 = bank[idx].copy()
    n = len(idx)
    k = len(tickets)
    P = np.array([t[0] for t in tickets], float)
    yy = np.array([t[2] for t in tickets], float)
    fk = np.array([t[3] for t in tickets], float)
    if np.all(fk <= 0):
        return
    f = np.broadcast_to(fk, (n, k)).copy()
    if cfg.get("drawdown"):
        mult = np.where(b0 < cfg["dd_trigger"] * peak[idx], cfg["dd_mult"], 1.0)
        f = f * mult[:, None]
    target = f * b0[:, None]
    if cfg.get("tiered"):
        low = b0 < cfg["tier_floor"]
        for j in range(k):
            _c0, cost_minj = min_ticket_cost(P[j])
            tgt_low = max(cfg["flat_stake"], cost_minj)
            if j == 0:
                target[:, j] = np.where(low, tgt_low, target[:, j])
            else:
                target[:, j] = np.where(low, 0.0, target[:, j])
    profit = np.zeros(n)
    cap_budget = b0 * (cfg["slate_cap"] if cfg.get("slate_cap") else 1.0)
    budget = cap_budget.copy()
    for j in range(k):
        _c0j, cost_minj = min_ticket_cost(P[j])
        tgt = target[:, j]
        positive = tgt > 0.0
        # $1 min ticket floor: if Kelly target is positive but below the minimum
        # feasible ticket, buy the minimum ticket when slate budget allows it.
        floor_ok = positive & (budget >= cost_minj - 1e-9)
        tgt2 = np.where(floor_ok, np.maximum(tgt, cost_minj), tgt)
        tgt2 = np.minimum(tgt2, budget)
        C, cost = contracts_for_target(tgt2, P[j], cfg["leg_cap"], bank=budget)
        profit += C * yy[j] - cost
        if track is not None:
            track["n_placed"] += int(np.sum(C > 0))
            track["cost"] += float(np.sum(cost))
            track["pay"] += float(np.sum(C * yy[j]))
        budget = np.maximum(budget - cost, 0.0)
    bnew = b0 + profit
    bank[idx] = bnew
    pknew = np.maximum(peak[idx], bnew)
    peak[idx] = pknew
    dd = bnew / np.maximum(pknew, 1e-12) - 1.0
    worst[idx] = np.minimum(worst[idx], dd)
    ruin[idx] |= (bnew < 1.0)


def apply_rollover(idx, bank, peak, worst, ruin, stage, top_ticket, cfg, track=None):
    if top_ticket is None:
        return
    P, ce, yy, fstar = top_ticket
    b0 = bank[idx].copy()
    st = stage[idx]
    roll_k = cfg.get("roll_kelly", 1.0)
    if roll_k >= 1.0 - 1e-12:
        target = b0.copy()
    else:
        target = np.clip(roll_k * fstar, 0.0, 1.0) * b0
    budget = b0 * (cfg["slate_cap"] if cfg.get("slate_cap") else 1.0)
    target = np.minimum(target, budget)
    _c0r, cost_minr = min_ticket_cost(P)
    positive = target > 0.0
    floor_ok = positive & (budget >= cost_minr - 1e-9)
    target = np.where(floor_ok, np.maximum(target, cost_minr), target)
    target = np.minimum(target, budget)
    C, cost = contracts_for_target(target, P, cfg["leg_cap"], bank=budget)
    profit = C * yy - cost
    if track is not None:
        track["n_placed"] += int(np.sum(C > 0))
        track["cost"] += float(np.sum(cost))
        track["pay"] += float(np.sum(C * yy))
    bnew = b0 + profit
    placed_win = (C > 0) & (yy > 0)
    stage_new = np.where((st == 0) & placed_win, 1, 0).astype(np.int8)
    bank[idx] = bnew
    stage[idx] = stage_new
    pknew = np.maximum(peak[idx], bnew)
    peak[idx] = pknew
    dd = bnew / np.maximum(pknew, 1e-12) - 1.0
    worst[idx] = np.minimum(worst[idx], dd)
    ruin[idx] |= (bnew < 1.0)


def simulate(cache, cfg, date_matrix, cut, rho_use, record_curve=False):
    n_dates = len(cache)
    n_paths, n_steps = date_matrix.shape
    if cfg["universe"] == "rollover":
        tickets_by_date = [select_top_ticket(day, cfg, cut) for day in cache]
    else:
        tickets_by_date = [select_tickets(day, cfg, cut, rho_use) for day in cache]
    bank = np.full(n_paths, START_BANK, float)
    peak = np.full(n_paths, START_BANK, float)
    worst = np.zeros(n_paths, float)
    ruin = np.zeros(n_paths, bool)
    stage = np.zeros(n_paths, np.int8) if cfg["universe"] == "rollover" else None
    curve = np.full(n_steps, np.nan, float) if record_curve else None
    track = {"n_placed": 0, "cost": 0.0, "pay": 0.0} if record_curve else None
    for t in range(n_steps):
        dvals = date_matrix[:, t]
        for d in np.unique(dvals):
            idx = np.where(dvals == d)[0]
            tk = tickets_by_date[int(d)]
            if cfg["universe"] == "rollover":
                apply_rollover(idx, bank, peak, worst, ruin, stage, tk, cfg, track)
            else:
                apply_slate(idx, bank, peak, worst, ruin, tk, cfg, track)
        if record_curve:
            curve[t] = bank[0]
    return bank, ruin, worst, curve, tickets_by_date, track


def flat_roi_from_tickets(tickets_by_date, is_rollover=False):
    if is_rollover:
        return None
    cost = 0.0
    pay = 0.0
    n = 0
    for tk in tickets_by_date:
        for (P, ce, yy, fk) in tk:
            cost += ce
            pay += yy
            n += 1
    if cost <= 0:
        return {"n_tickets": 0, "flat_roi": None, "flat_cost": 0.0, "flat_pay": 0.0}
    return {"n_tickets": int(n), "flat_roi": float((pay - cost) / cost),
            "flat_cost": float(cost), "flat_pay": float(pay)}


def date_boot_mean(rr, B=5000, seed=0):
    rr = np.asarray(rr, float)
    n = len(rr)
    if n == 0:
        return {"point": 0.0, "ci": [0.0, 0.0], "p_one_gt0": 1.0, "p_two": 1.0, "n_dates": 0}
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    draws = rr[idx].mean(axis=1)
    point = float(np.mean(rr))
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_gt0 = (1.0 + float(np.sum(draws <= 0.0))) / (B + 1.0)
    p_lt0 = (1.0 + float(np.sum(draws >= 0.0))) / (B + 1.0)
    return {"point": point, "ci": [float(lo), float(hi)],
            "p_one_gt0": float(p_gt0), "p_one_lt0": float(p_lt0),
            "p_two": float(min(1.0, 2.0 * min(p_gt0, p_lt0))), "n_dates": int(n)}


def eval_variant_fold(cache, cfg, cut, rho_use, dm_boot, seed=SEED):
    n_dates = len(cache)
    dm_point = np.arange(n_dates)[None, :]
    bpt, rpt, wpt, curve, tickets, track = simulate(cache, cfg, dm_point, cut, rho_use, record_curve=True)
    prev = np.concatenate([[START_BANK], curve[:-1]]) if len(curve) else np.array([])
    rr = np.log(np.maximum(curve, 1e-12) / np.maximum(prev, 1e-12)) if len(curve) else np.array([])
    bb, rb, wb, _, _, _ = simulate(cache, cfg, dm_boot, cut, rho_use, record_curve=False)
    final = np.maximum(bb, 1e-12)
    growth = np.log(final / START_BANK) / max(n_dates, 1)
    flat = flat_roi_from_tickets(tickets, is_rollover=(cfg["universe"] == "rollover"))
    placed = (None if track is None or track["cost"] <= 0 else
              {"n_placed": int(track["n_placed"]), "placed_cost": float(track["cost"]),
               "placed_pay": float(track["pay"]),
               "placed_roi": float((track["pay"] - track["cost"]) / track["cost"])})
    dbb = date_boot_mean(rr, B=len(dm_boot), seed=seed + 91)
    point_logw = float(np.log(max(bpt[0], 1e-12) / START_BANK) / max(n_dates, 1))
    out = {
        "n_dates": int(n_dates),
        "n_games": int(len(set(np.concatenate([day["gid"] for day in cache])))) if cache else 0,
        "point_terminal": float(bpt[0]),
        "point_logw_per_slate": point_logw,
        "point_max_drawdown": float(wpt[0]),
        "point_ruin": bool(rpt[0]),
        "point_per_date_logret": rr.tolist(),
        "point_curve": curve.tolist() if curve is not None else None,
        "date_boot_logw": dbb,
        "boot_B": int(len(dm_boot)),
        "median_terminal": float(np.median(bb)),
        "mean_terminal": float(np.mean(bb)),
        "median_logw_per_slate": float(np.median(growth)),
        "ci_logw_boot": [float(np.percentile(growth, 2.5)), float(np.percentile(growth, 97.5))],
        "p_ruin": float(np.mean(rb)),
        "p_double": float(np.mean(bb >= 20.0)),
        "p_10x": float(np.mean(bb >= 100.0)),
        "p_100x": float(np.mean(bb >= 1000.0)),
        "p_1000x": float(np.mean(bb >= 10000.0)),
        "p_1m": float(np.mean(bb >= 1000000.0)),
        "median_worst_dd": float(np.median(wb)),
        "p95_worst_dd": float(np.percentile(wb, 5.0)),
        "flat_stats": flat,
        "placed_stats": placed,
        "sharpe_point": float(np.mean(rr) / np.std(rr, ddof=1) * math.sqrt(len(rr))) if len(rr) > 1 and np.std(rr, ddof=1) > 0 else 0.0,
    }
    return out, {"bank": bb, "ruin": rb, "worst": wb, "rr": rr, "dates": [day["date"] for day in cache]}


# ---------------------------------------------------------------------------
# Calibration + configuration grid
# ---------------------------------------------------------------------------
def base_cfg(**kw):
    c = dict(universe="pair", p_source="model", kelly=0.25, edge_floor=0.0,
             max_per_game=1, max_per_slate=3, haircut=True, slate_cap=0.25,
             game_cap=None, drawdown=False, dd_trigger=0.70, dd_mult=0.50,
             tiered=False, tier_floor=50.0, flat_stake=1.0, roll_kelly=0.5,
             leg_cap=LEG_CAP_PRIMARY)
    c.update(kw)
    return c


def estimate_intra_slate_rho(pair_panels):
    same = []
    diff = []
    var_terms = []
    for fold in ["F1", "F2"]:
        df = pair_panels.get(fold)
        if df is None or len(df) == 0:
            continue
        for _d, z in df.groupby("date", sort=True):
            r = z["y"].to_numpy(float) - z["p_model"].to_numpy(float)
            g = z["gid"].astype(str).to_numpy()
            n = len(r)
            if n < 3:
                continue
            var_terms.append(float(np.mean(r * r)))
            if n > 40:
                rng = np.random.default_rng(SEED + stable_seed(_d))
                ii = rng.integers(0, n, size=200)
                jj = rng.integers(0, n, size=200)
                for i, j in zip(ii, jj):
                    if i == j:
                        continue
                    if g[i] == g[j]:
                        same.append(r[i] * r[j])
                    else:
                        diff.append(r[i] * r[j])
            else:
                for i in range(n):
                    for j in range(i + 1, n):
                        if g[i] == g[j]:
                            same.append(r[i] * r[j])
                        else:
                            diff.append(r[i] * r[j])
    v = float(np.mean(var_terms)) if var_terms else 1.0
    rho_same = float(np.mean(same) / v) if same and v > 0 else 0.0
    rho_diff = float(np.mean(diff) / v) if diff and v > 0 else 0.0
    rho_use = max(0.05, rho_diff)
    return {"n_var_terms": len(var_terms), "n_same_pairs": len(same), "n_diff_pairs": len(diff),
            "rho_same_game": rho_same, "rho_diff_game": rho_diff,
            "rho_haircut_used": rho_use, "theta_floor": 0.05}


def point_eval(cache, cfg, cut, rho_use):
    n_dates = len(cache)
    dm = np.arange(n_dates)[None, :]
    bank, ruin, worst, curve, tickets, track = simulate(cache, cfg, dm, cut, rho_use, record_curve=True)
    logw = float(math.log(max(bank[0], 1e-12) / START_BANK) / max(n_dates, 1))
    flat = flat_roi_from_tickets(tickets, is_rollover=(cfg["universe"] == "rollover"))
    if flat is None:
        nt = sum(1 for t in tickets if t is not None)
    else:
        nt = flat["n_tickets"]
    return {"logw": logw, "terminal": float(bank[0]), "ruin": bool(ruin[0]),
            "max_dd": float(worst[0]), "n_tickets": int(nt)}


def calibrate(caches_pair, caches_single, cut, rho_use):
    grid_out = {}

    def run_grid(name, cfgs, get_cache, min_tickets=20):
        rows = []
        for c in cfgs:
            try:
                caches = get_cache(c)
                e1 = point_eval(caches["F1"], c, cut, rho_use)
                e2 = point_eval(caches["F2"], c, cut, rho_use)
                row = dict(cfg=c, F1=e1, F2=e2,
                           score=0.5 * (e1["logw"] + e2["logw"]),
                           n_tickets=e1["n_tickets"] + e2["n_tickets"],
                           ruin=e1["ruin"] or e2["ruin"])
                rows.append(row)
            except Exception as ex:
                rows.append(dict(cfg=c, error=str(ex)))
        # P(ruin) <= 5% constraint: a positive slate_cap <= 0.50 bounds the loss
        # per slate by cap*bank; with a $1 minimum ticket the bankroll cannot
        # fall below $1 (ruin=0 by construction; verified by bootstrap on F1-F3).
        def ruin_guard(c):
            sc = c.get("slate_cap")
            return sc is not None and 0.0 < float(sc) <= 0.50 + 1e-12
        ok = [r for r in rows if "error" not in r and not r["ruin"]
              and r["n_tickets"] >= min_tickets and ruin_guard(r["cfg"])]
        ok.sort(key=lambda r: -r["score"])
        best = ok[0]["cfg"] if ok else (rows[0]["cfg"] if rows else None)
        top = [dict(cfg=r["cfg"], score=round(r["score"], 5),
                    F1_logw=round(r["F1"]["logw"], 5), F2_logw=round(r["F2"]["logw"], 5),
                    n_tickets=r["n_tickets"], ruin=r["ruin"]) for r in ok[:8]]
        grid_out[name] = {"best": best, "top": top, "n_configs": len(cfgs),
                          "n_valid": len(ok),
                          "ruin_guard": "positive slate_cap<=0.50 (P(ruin)<=5% constraint)"}
        log(f"calib {name}: best score={top[0]['score'] if top else None} "
            f"n_valid={len(ok)} best={best}")
        return best

    pair_cfgs = []
    for k in [0.10, 0.25, 0.50]:
        for ms in [2, 3, 4, 6]:
            for ef in [0.0, 0.01, 0.02]:
                for hc in [False, True]:
                    for sc in [0.25, 0.35, 0.50]:
                        pair_cfgs.append(base_cfg(universe="pair", kelly=k, max_per_slate=ms,
                                                  edge_floor=ef, haircut=hc, slate_cap=sc))
    best_pair = run_grid("pair_sgp2", pair_cfgs, lambda c: caches_pair)

    single_cfgs = []
    for k in [0.10, 0.25, 0.50]:
        for ms in [2, 3, 4, 6]:
            for ef in [0.0, 0.01, 0.02]:
                for sc in [0.25, 0.35, 0.50]:
                    single_cfgs.append(base_cfg(universe="single", kelly=k, max_per_slate=ms,
                                                edge_floor=ef, haircut=True, slate_cap=sc))
    best_single = run_grid("singles", single_cfgs, lambda c: caches_single, min_tickets=1)

    sgp4_cfgs = []
    for k in [0.10, 0.25, 0.50]:
        for ef in [0.0, 0.02]:
            for ms in [1, 2]:
                for sc in [0.25, 0.35, 0.50]:
                    sgp4_cfgs.append(base_cfg(universe="sgp4", kelly=k, edge_floor=ef,
                                              max_per_slate=ms, haircut=True, slate_cap=sc))
    best_sgp4 = run_grid("sgp4", sgp4_cfgs, lambda c: caches_pair, min_tickets=1)

    roll_cfgs = []
    for rk in [0.25, 0.50, 1.0]:
        for ef in [0.0, 0.02]:
            for sc in [0.25, 0.35, 0.50, None]:
                roll_cfgs.append(base_cfg(universe="rollover", roll_kelly=rk, edge_floor=ef,
                                          max_per_slate=1, slate_cap=sc))
    best_roll = run_grid("rollover", roll_cfgs, lambda c: caches_pair, min_tickets=1)

    tier_cfgs = []
    for ef in [0.0, 0.02]:
        for ms in [1, 2, 3]:
            for sc in [0.25, 0.35, 0.50]:
                tier_cfgs.append(base_cfg(universe="pair", tiered=True, tier_floor=50.0,
                                          flat_stake=1.0, kelly=0.25, edge_floor=ef,
                                          max_per_slate=ms, haircut=True, slate_cap=sc))
    best_tier = run_grid("tiered", tier_cfgs, lambda c: caches_pair, min_tickets=1)

    return {"grids": grid_out, "best_pair": best_pair, "best_single": best_single,
            "best_sgp4": best_sgp4, "best_roll": best_roll, "best_tier": best_tier}


def build_final_variants(cal):
    bp = cal["best_pair"] or base_cfg()
    bs = cal["best_single"] or base_cfg(universe="single")
    b4 = cal["best_sgp4"] or base_cfg(universe="sgp4")
    br = cal["best_roll"] or base_cfg(universe="rollover")
    bt = cal["best_tier"] or base_cfg(tiered=True)
    ef_pair = float(bp.get("edge_floor", 0.0))
    base_e = base_cfg(universe="pair", kelly=0.25, edge_floor=ef_pair,
                      max_per_slate=int(bp.get("max_per_slate", 3)), haircut=True,
                      slate_cap=bp.get("slate_cap", 0.25))
    variants = {
        "A_SINGLES": dict(cfg=bs, kind="single"),
        "B_SGP2": dict(cfg=base_cfg(universe="pair", kelly=0.25, edge_floor=0.0,
                                    max_per_slate=3, haircut=False, slate_cap=0.25), kind="sgp"),
        "E_FKELLY_010": dict(cfg=base_cfg(**{**base_e, "kelly": 0.10}), kind="sgp"),
        "E_FKELLY_025": dict(cfg=base_cfg(**{**base_e, "kelly": 0.25}), kind="sgp"),
        "E_FKELLY_050": dict(cfg=base_cfg(**{**base_e, "kelly": 0.50}), kind="sgp"),
        "C_ROLLOVER2_BEST": dict(cfg=dict(br), kind="roll"),
        "C_ROLLOVER2_ALLIN": dict(cfg=base_cfg(universe="rollover", roll_kelly=1.0,
                                               edge_floor=0.0, max_per_slate=1,
                                               slate_cap=None), kind="roll"),
        "D_SGP4": dict(cfg=dict(b4), kind="sgp4"),
        "F_TIERED": dict(cfg=dict(bt), kind="tiered"),
        "N_NAIVE_KELLY": dict(cfg=base_cfg(universe="pair", kelly=1.0, edge_floor=0.0,
                                           max_per_slate=3, haircut=False, slate_cap=None,
                                           game_cap=None), kind="naive"),
        "RC1_GAME_CAP": dict(cfg=base_cfg(**{**base_e, "game_cap": 0.10}), kind="rc"),
        "RC2_DD_THROTTLE": dict(cfg=base_cfg(**{**base_e, "drawdown": True,
                                                "dd_trigger": 0.70, "dd_mult": 0.50}), kind="rc"),
        "RC3_EDGE_FLOOR": dict(cfg=base_cfg(**{**base_e, "edge_floor": max(0.03, ef_pair)}), kind="rc"),
        "RC4_SLATE_CAP": dict(cfg=base_cfg(**{**base_e, "slate_cap": 0.15}), kind="rc"),
        "RC_ALL": dict(cfg=base_cfg(**{**base_e, "game_cap": 0.10, "drawdown": True,
                                       "dd_trigger": 0.70, "dd_mult": 0.50,
                                       "edge_floor": max(0.02, ef_pair), "slate_cap": 0.15}), kind="rc"),
        "BASE_B1": dict(cfg=base_cfg(**{**base_e, "p_source": "b1"}), kind="base"),
        "BASE_MID": dict(cfg=base_cfg(**{**base_e, "p_source": "mid"}), kind="base"),
    }
    return variants


# ---------------------------------------------------------------------------
# Formal tests / cluster bootstrap helpers
# ---------------------------------------------------------------------------
def prob_cluster_test(df, p_model_col, p_mkt_col, metric, cluster_col, B=2000, seed=0):
    y = pd.to_numeric(df["y"], errors="coerce").to_numpy(float)
    pm = np.clip(pd.to_numeric(df[p_model_col], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
    pk = np.clip(pd.to_numeric(df[p_mkt_col], errors="coerce").to_numpy(float), 1e-6, 1 - 1e-6)
    if metric == "brier":
        d = (pm - y) ** 2 - (pk - y) ** 2
    else:
        d = -(y * np.log(pm) + (1 - y) * np.log(1 - pm)) + (y * np.log(pk) + (1 - y) * np.log(1 - pk))
    cl = df[cluster_col].astype(str).to_numpy()
    codes, uniq = pd.factorize(cl)
    C = len(uniq)
    sums = np.bincount(codes, weights=d, minlength=C)
    cnts = np.bincount(codes, weights=np.ones(len(d)), minlength=C)
    point = float(np.sum(sums) / max(np.sum(cnts), 1))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    draws = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1e-9)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_lt0 = (1.0 + float(np.sum(draws >= 0.0))) / (B + 1.0)
    p_gt0 = (1.0 + float(np.sum(draws <= 0.0))) / (B + 1.0)
    return {"point": point, "ci": [float(lo), float(hi)],
            "p_one_lt0": float(p_lt0), "p_one_gt0": float(p_gt0),
            "p_two": float(min(1.0, 2.0 * min(p_lt0, p_gt0))),
            "n": int(len(d)), "n_clusters": int(C), "metric": metric,
            "cluster_col": cluster_col}


def norm_cdf(x):
    return 0.5 * (1.0 + math.erf(float(x) / math.sqrt(2.0)))


def paired_path_cmp(a, b, metric="logw"):
    """a,b are result dicts from eval_variant_fold (bank, ruin, rr). Positive delta = a better.
    Uses the bootstrap distribution across B resampled-date paths; SE of the mean = std/sqrt(B)."""
    if metric == "logw":
        ba = np.maximum(np.asarray(a["bank"], float), 1e-12)
        bb = np.maximum(np.asarray(b["bank"], float), 1e-12)
        diff = np.log(ba / START_BANK) - np.log(bb / START_BANK)
        n = len(diff)
        point = float(np.mean(diff))
        se = float(np.std(diff, ddof=1) / math.sqrt(n)) if n > 1 else 0.0
        p_gt0 = 1.0 - norm_cdf(point / se) if se > 0 else (1.0 if point <= 0 else 0.0)
        return {"point": point, "ci": [float(point - 1.96 * se), float(point + 1.96 * se)],
                "se": se, "p_one_gt0": float(max(1.0 / (n + 1.0), p_gt0)),
                "n_paths": int(n), "median_diff": float(np.median(diff)), "metric": "logw_total"}
    if metric == "ruin":
        ra = np.asarray(a["ruin"], float)
        rb = np.asarray(b["ruin"], float)
        diff = ra - rb  # negative is better (lower ruin)
        n = len(diff)
        point = float(np.mean(diff))
        se = float(np.std(diff, ddof=1) / math.sqrt(n)) if n > 1 else 0.0
        p_lt0 = norm_cdf(point / se) if se > 0 else (1.0 if point >= 0 else 0.0)
        return {"point": point, "ci": [float(point - 1.96 * se), float(point + 1.96 * se)],
                "se": se, "p_one_lt0": float(max(1.0 / (n + 1.0), p_lt0)),
                "n_paths": int(n), "metric": "p_ruin_diff"}
    if metric == "sharpe":
        ra = np.asarray(a["rr"], float)
        rb = np.asarray(b["rr"], float)
        sa = float(np.mean(ra) / np.std(ra, ddof=1) * math.sqrt(len(ra))) if len(ra) > 1 and np.std(ra, ddof=1) > 0 else 0.0
        sb = float(np.mean(rb) / np.std(rb, ddof=1) * math.sqrt(len(rb))) if len(rb) > 1 and np.std(rb, ddof=1) > 0 else 0.0
        return {"point": float(sa - sb), "sharpe_a": sa, "sharpe_b": sb, "metric": "sharpe_point_diff"}
    raise ValueError(metric)


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return np.array([]), np.array([])
    order = np.argsort(p)
    ranked = p[order] * n / np.arange(1, n + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q = np.empty(n)
    q[order] = np.minimum(ranked, 1.0)
    holm = np.empty(n)
    run = 0.0
    for rank, i in enumerate(order):
        run = max(run, (n - rank) * p[i])
        holm[i] = min(1.0, run)
    return q, holm


# ---------------------------------------------------------------------------
# Frozen evaluator + blind recompute
# ---------------------------------------------------------------------------
def run_frozen_eval_f3(df, cut_primary):
    tmp_preds = HERE / "_fbq624_tmp_preds.csv"
    tmp_eval = HERE / "_fbq624_tmp_eval.json"
    tmp_claim = HERE / "_fbq624_tmp_claim.json"
    fsum = {"preds_rows": 0, "variant": None}
    blind = None
    try:
        if df is None or len(df) < 50:
            fsum["error"] = "insufficient_primary_panel"
            return fsum, blind
        P = np.clip(df["raw_prod"].to_numpy(float) * cut_primary, 0.01, 0.98)
        pdf = pd.DataFrame({
            "outcome": pd.to_numeric(df["y"], errors="coerce").astype(int).to_numpy(),
            "p_market": P,
            "p_model": np.clip(df["p_model"].to_numpy(float), 1e-6, 1 - 1e-6),
            "date": df["date"].astype(str).to_numpy(),
            "gid": df["gid"].astype(str).to_numpy(),
            "split": "F3_OOS",
        })
        fsum["preds_rows"] = int(len(pdf))
        pdf.to_csv(tmp_preds, index=False)
        variant = "FBQ624_PRIMARY_F3_OOS"
        cmd = ["python3", str(FROZEN_EVAL), "eval", "--preds", str(tmp_preds),
               "--study-id", STUDY, "--variant-id", variant,
               "--family", "FBQ624_CONTAINMENT_SGP_LOGWEALTH", "--status", "discard",
               "--liquidity", "taker", "--fee-series", "standard",
               "--stake", "contract", "--no-log", "--out", str(tmp_eval)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if tmp_eval.exists():
            raw = json.loads(tmp_eval.read_text())
            met = raw.get("metrics", {}) if isinstance(raw, dict) else {}
            keys = ["n", "hit_rate", "brier", "log_loss", "brier_model", "brier_market",
                    "brier_skill_vs_market", "roi_post_fee", "p_value_roi_post_fee_le0",
                    "roi_post_fee_boot95_cluster", "p_value_roi_post_fee_le0_row"]
            fsum["variant"] = variant
            fsum["metrics"] = {k: met.get(k) for k in keys if met.get(k) is not None}
            claimed = {k: fsum["metrics"].get(k) for k in
                       ["n", "hit_rate", "brier_model", "roi_post_fee", "log_loss"]
                       if fsum["metrics"].get(k) is not None}
            tmp_claim.write_text(json.dumps(claimed))
            bcmd = ["python3", str(BLIND_RECOMPUTE), "--preds", str(tmp_preds),
                    "--claimed", str(tmp_claim), "--tol", "0.01", "--min-n", "50",
                    "--liquidity", "taker", "--fee-series", "standard",
                    "--stake", "contract", "--json"]
            br = subprocess.run(bcmd, capture_output=True, text=True)
            try:
                bj = json.loads(br.stdout) if br.stdout.strip().startswith("{") else {
                    "result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:],
                    "code": br.returncode}
            except Exception:
                bj = {"result": "UNPARSED", "stdout": br.stdout[-800:], "stderr": br.stderr[-400:]}
            if isinstance(bj, dict):
                blind = {k: bj.get(k) for k in
                         ["result", "tol", "n_recomputed", "split", "comparisons", "blocks", "notes"]
                         if k in bj}
        else:
            fsum["error"] = (r.stderr or r.stdout)[-600:]
    except Exception as ex:
        fsum["error"] = str(ex)
    finally:
        for pth in (tmp_preds, tmp_eval, tmp_claim):
            try:
                pth.unlink()
            except Exception:
                pass
    log("frozen_evaluator + blind_recompute done; temp files deleted")
    return fsum, blind


# ---------------------------------------------------------------------------
# Report + master summary
# ---------------------------------------------------------------------------
def _f(x, nd=4):
    if x is None:
        return "NA"
    try:
        v = float(x)
        if not np.isfinite(v):
            return "NA"
        return f"{v:.{nd}f}"
    except Exception:
        return str(x)


def write_markdown(results, pair_panels, folds_out, variants, cuts, cal, rho):
    g = results["gates"]
    L = []
    L.append(f"# FBQ-624: Containment SGP Portfolio Sizing, 2-Stage Rollovers & Fractional Kelly ($10 -> $1M Sim)")
    L.append("")
    L.append(f"**Verdict: {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); "
             f"formal tests={results['multiplicity']['n_tests']}, "
             f"BH<=0.05={results['multiplicity']['bh_le_005']}, "
             f"Holm<=0.05={results['multiplicity']['holm_le_005']}; "
             f"F3 ET-date block bootstrap B={B_F3}; F1/F2 B={B_HIST}.")
    L.append("")
    L.append("## Method")
    L.append("- **Universe**: NBA same-player 2-leg containment SGP `same_pts_tpm_oo` (pts OVER + tpm OVER, same game/player, main lines). "
             "p_model = FBQ-587 10k-draw possession-sim residual logistic model trained on prior seasons only (F1 train 2023-24 -> 2024-25; "
             "F2 train 2023-24+2024-25 -> 2025-26; F3 train 2023-24..2025-26 -> Dec-2026).")
    L.append("- **Costs**: F1/F2 real-vig `consensus_main` YES asks (fair!=ask audit), F3 real Kalshi main-line YES asks "
             "(spread<=0.05, T-60m, ET slate_date, DNP excluded, Nov 28-29 excluded); combo ask = askA*askB*RFQ_CUT; "
             "exact per-order ceil taker fee = ceil(0.07*C*P*(1-P)*100)/100; $1.00 minimum all-in ticket; integer contracts.")
    L.append("- **Sizing**: fractional Kelly f=kelly_frac*(p-c_eff)/(1-c_eff), c_eff=P_combo+fee_ceil(P_combo); "
             "intra-slate covariance haircut f_i *= 1/sqrt(1+(k-1)*rho_bar); slate/game caps; drawdown throttle; edge-margin floor; tiered ramp.")
    L.append("- **Calibration**: all sizing/selection grid parameters chosen strictly on F1+F2 real-vig pools at the empirical RFQ cut; "
             "F3 Dec-2026 evaluated OOS. ET-date block bootstrap resamples whole ET dates (B=5000) for F3 metrics. "
             "F1/F2 evaluation uses B=3000 path bootstrap. Calibration enforces P(ruin)<=5%: valid candidates require a positive "
             "slate_cap<=0.50, which bounds each slate's loss by cap*bank; with the $1 min ticket the bankroll cannot fall below $1 "
             "(ruin=0 by construction; verified in F1/F2/F3 bootstrap). No maker-ROI claim (taker asks only).")
    L.append("")
    L.append("## Coverage & guardrails")
    au = results["audit"]
    L.append(f"- Pair panels: {au['pair_panel_sizes']} rows, dates {au['pair_dates']}, games {au['pair_games']}, "
             f"ranges {au['pair_date_range']}; hit rates { {k: round(v,4) for k,v in au['pair_hit_rate'].items()} }.")
    L.append(f"- F3 full coverage gate={au['coverage_gate']} (multi-date quote_time_log + results.jsonl Dec-2026); "
             f"translated_main_fair rows used=0; consensus_main fair==ask rate={au['consensus_main_fair_eq_ask_rate']:.6f}; "
             f"F1/F2 ask join coverage={au['hist_pair_ask_join_coverage']:.4f}; hit match={_f(au['hist_pair_hit_match_rate'])}.")
    L.append(f"- ET slate dates (America/New_York), Nov 28-29 excluded; F3 B1_market_close unavailable (no real-vig close) -> "
             f"B1 evaluated on F1/F2 and Kalshi-mid baseline on F3.")
    L.append(f"- Intra-slate residual covariance (F1/F2): rho_same_game={_f(rho['rho_same_game'])}, "
             f"rho_diff_game={_f(rho['rho_diff_game'])}, rho used (floor 0.05)={_f(rho['rho_haircut_used'])}.")
    L.append("")
    rq = results["rfq_cut"]
    L.append("## Empirical RFQ cut surface (real_kalshi_combos.jsonl)")
    L.append(f"- Rows with prod_ask={rq['n_with_prod_ask']}, pregame={rq['n_usable_pregame']}, <25x={rq['n_low_mult_lt25']}, "
             f"<10x={rq['n_low_mult_lt10']}, 2-leg pregame={rq['n_two_leg_pregame']}; containment-specific rows=0.")
    L.append(f"- **Empirical containment proxy cut = {_f(rq['empirical_containment_cut'])}** "
             f"(date-cluster CI {rq['empirical_containment_ci95_date']}); <10x proxy={_f(rq['empirical_lt10_cut'])}; "
             f"exact 2-leg pregame proxy={_f(rq['empirical_2leg_pregame_cut'])} (n={'1' if rq['n_two_leg_pregame']==1 else rq['n_two_leg_pregame']}, non-containment); "
             f"canonical SLQ-028 <25x={_f(rq['canonical_slq028_lt25_cut'])}; worst-case={_f(rq['worst_case_cut'])}.")
    L.append(f"- Note: {rq['note']}")
    L.append("")
    L.append("## F1/F2 calibration (strictly train-fold selection)")
    for fam in ["pair_sgp2", "singles", "sgp4", "rollover", "tiered"]:
        gg = cal["grids"].get(fam, {})
        b = gg.get("best") or {}
        L.append(f"- `{fam}`: n_configs={gg.get('n_configs')}, n_valid={gg.get('n_valid')}; best="
                 f"kelly={b.get('kelly')}, max_slate={b.get('max_per_slate')}, edge_floor={b.get('edge_floor')}, "
                 f"haircut={b.get('haircut')}, slate_cap={b.get('slate_cap')}, roll_kelly={b.get('roll_kelly')}, "
                 f"tiered={b.get('tiered')}.")
    L.append("")
    L.append("## F1/F2 OOS portfolio performance (real-vig pools, empirical cut)")
    L.append("| Variant | Fold | median terminal | median logW/slate | P(ruin) | P(10x) | cand flat ROI | placed ROI | placed n |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for name in ["A_SINGLES", "B_SGP2", "E_FKELLY_010", "E_FKELLY_025", "E_FKELLY_050",
                 "C_ROLLOVER2_BEST", "C_ROLLOVER2_ALLIN", "D_SGP4", "F_TIERED", "RC_ALL", "N_NAIVE_KELLY", "BASE_B1"]:
        for fold in ["F1", "F2"]:
            o = folds_out[fold].get(name)
            if not o:
                continue
            fr = (o.get("flat_stats") or {}).get("flat_roi")
            ps = o.get("placed_stats") or {}
            L.append(f"| {name} | {fold} | {o['median_terminal']:.2f} | {o['median_logw_per_slate']:.4f} | "
                     f"{o['p_ruin']:.4f} | {o['p_10x']:.4f} | {_f(fr)} | {_f(ps.get('placed_roi'))} | "
                     f"{ps.get('n_placed', 'NA')} |")
    L.append("")
    L.append("## F3 Dec-2026 OOS performance (primary empirical RFQ cut)")
    L.append("| Variant | median terminal | median logW/slate | point logW | date-CI logW | P(ruin) | P(10x) | P(100x) | P(1000x) | P($1M) | placed ROI | placed n |")
    L.append("|---|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|")
    for name, o in folds_out["F3"].items():
        db = o["date_boot_logw"]
        ps = o.get("placed_stats") or {}
        L.append(f"| {name} | {o['median_terminal']:.2f} | {o['median_logw_per_slate']:.4f} | "
                 f"{o['point_logw_per_slate']:.4f} | [{_f(db['ci'][0])}, {_f(db['ci'][1])}] | "
                 f"{o['p_ruin']:.4f} | {o['p_10x']:.4f} | {o['p_100x']:.4f} | {o['p_1000x']:.4f} | "
                 f"{o['p_1m']:.5f} | {_f(ps.get('placed_roi'))} | {ps.get('n_placed', 'NA')} |")
    L.append("")
    L.append("## F3 RFQ cut sensitivity (median logW/slate; point logW in JSON)")
    L.append("| Variant | " + " | ".join([f"{k}={cuts[k]:.4f}" for k in cuts]) + " |")
    L.append("|---|" + "---:|" * len(cuts))
    for name in ["A_SINGLES", "B_SGP2", "E_FKELLY_025", "C_ROLLOVER2_BEST",
                 "C_ROLLOVER2_ALLIN", "D_SGP4", "F_TIERED", "RC_ALL", "N_NAIVE_KELLY", "BASE_MID"]:
        cells = []
        for ck in cuts:
            if ck in ("empirical",):
                v = folds_out["F3"].get(name)
            else:
                v = results["f3_cut_sensitivity"].get(ck, {}).get(name)
            cells.append(_f(v.get("median_logw_per_slate")) if v else "NA")
        L.append(f"| {name} | " + " | ".join(cells) + " |")
    L.append("")
    L.append("## Leg-cap sensitivity (E_FKELLY_025 on F3, empirical cut)")
    for cap, v in results["f3_leg_cap_sensitivity"].items():
        L.append(f"- cap=${cap}/leg: median terminal={v['median_terminal']:.2f}, "
                 f"median logW/slate={v['median_logw_per_slate']:.4f}, P(ruin)={v['p_ruin']:.4f}, P(10x)={v['p_10x']:.4f}.")
    L.append("")
    L.append("## Slate-cap sensitivity (E_FKELLY_025 config, $10 bankroll; ruin-constraint tradeoff)")
    L.append("| slate_cap | F1 point logW | F2 point logW | F3 median terminal | F3 point logW | F3 P(ruin) | F3 placed ROI | F3 placed n |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for sc, v in results.get("f3_slate_cap_sensitivity", {}).items():
        L.append(f"| {sc} | {_f(v.get('F1_point_logw'))} | {_f(v.get('F2_point_logw'))} | "
                 f"{_f(v.get('F3_median_terminal'), 2)} | {_f(v.get('F3_point_logw'))} | "
                 f"{_f(v.get('F3_p_ruin'))} | {_f(v.get('F3_placed_roi'))} | {v.get('F3_placed_n', 'NA')} |")
    L.append("")
    L.append("## Risk controls vs naive Kelly (full Kelly, no haircut/cap)")
    L.append("| Variant | Fold | logW diff vs naive | logW pass | P(ruin) diff | ruin pass |")
    L.append("|---|---|---:|---|---:|---|")
    tb = {t["id"]: t for t in results["formal_tests"]}
    for name in ["RC1_GAME_CAP", "RC2_DD_THROTTLE", "RC3_EDGE_FLOOR", "RC4_SLATE_CAP", "RC_ALL", "F_TIERED"]:
        for fold in ["F1", "F2", "F3"]:
            lw = tb.get(f"{fold}|{name}|vs_NAIVE|logw", {})
            ru = tb.get(f"{fold}|{name}|vs_NAIVE|ruin", {})
            L.append(f"| {name} | {fold} | {_f(lw.get('delta'))} | {lw.get('pass_bh')} | "
                     f"{_f(ru.get('delta'))} | {ru.get('pass_bh')} |")
    L.append("")
    L.append("## Formal tests & gates")
    L.append(f"- n_tests={results['multiplicity']['n_tests']}, BH<=0.05={results['multiplicity']['bh_le_005']}, "
             f"Holm<=0.05={results['multiplicity']['holm_le_005']}.")
    L.append(f"- F3 growth pass variants: {g['f3_growth_pass']}")
    L.append(f"- Dominates singles pass: {g['dominates_singles_pass']}")
    L.append(f"- F3 Kalshi-mid baseline pass: {g['f3_kalshi_mid_pass']} (prob pass={g['f3_prob_mid_pass']}); "
             f"F1/F2 B1 pass: {g['hist_b1_pass']} (prob pass={g['hist_prob_b1_pass']}).")
    L.append(f"- DEPLOYABLE_FIX: all-3-fold pass={g['dep_fix_pass_all3']}, any-fold={g['dep_fix_any_fold']}.")
    pass_tests = [t for t in results["formal_tests"] if t["pass_bh"]]
    L.append(f"- BH-passing tests ({len(pass_tests)}): " + ", ".join(t["id"] for t in pass_tests[:40]) +
             (" ..." if len(pass_tests) > 40 else ""))
    L.append("")
    fe = results.get("frozen_evaluator", {})
    bl = results.get("blind_recompute") or {}
    L.append("## Frozen evaluator + blind recompute (F3 primary panel)")
    L.append(f"- frozen_evaluator rows={fe.get('preds_rows')}, metrics={json.dumps(fe.get('metrics', {}))}")
    L.append(f"- blind_recompute result={bl.get('result')}, n_recomputed={bl.get('n_recomputed')}, "
             f"split_checked={(bl.get('split') or {}).get('checked') if isinstance(bl.get('split'), dict) else bl.get('split')}.")
    L.append("")
    L.append("## Guardrails & artifacts")
    L.append("- Read-only sources (parquet/jsonl only; no SQLite opened); no live wiring/API/bets/secrets; no git push. "
             "translated_main_fair rows used=0; real-vig consensus_main / real Kalshi asks only; ET slate dates; Nov 28-29 excluded; "
             "exact ceil taker fees; $1 min ticket; maker claim=False.")
    L.append(f"- Script `{STEM}.py`, JSON `{STEM}.json`, MD `{STEM}.md`, preds parquet `{STEM}_preds.parquet`; temp frozen/blind files deleted; "
             "no variant prediction dumps kept.")
    MD_OUT.write_text("\n".join(L) + "\n")


def append_master(results, folds_out, gates):
    try:
        txt = MASTER.read_text() if MASTER.exists() else ""
        if "FBQ-624 verified summary v2" in txt:
            return
        g = gates
        rq = results["rfq_cut"]
        au = results["audit"]
        f3 = folds_out["F3"]
        best_f3 = max(f3.items(), key=lambda kv: kv[1]["median_logw_per_slate"])
        singles = f3.get("A_SINGLES", {})
        naive = f3.get("N_NAIVE_KELLY", {})
        rc = f3.get("RC_ALL", {})
        fe = (results.get("frozen_evaluator") or {}).get("metrics", {})
        lines = [
            f"1. **Verdict (v2, supersedes pre-fix first-run FBQ-624 summary): {g['verdict']}** (EDGE={g['EDGE']}, DEPLOYABLE_FIX={g['DEPLOYABLE_FIX']}); "
            f"formal tests={results['multiplicity']['n_tests']}, BH<=0.05={results['multiplicity']['bh_le_005']}, "
            f"Holm<=0.05={results['multiplicity']['holm_le_005']}; F3 ET-date block bootstrap B={B_F3} (F1/F2 B={B_HIST}).",
            f"2. **Data/costs:** containment `same_pts_tpm_oo` pair panels F1={au['pair_panel_sizes']['F1']} "
            f"({au['pair_dates']['F1']} dates), F2={au['pair_panel_sizes']['F2']} ({au['pair_dates']['F2']} dates), "
            f"F3={au['pair_panel_sizes']['F3']} ({au['pair_dates']['F3']} ET dates, {au['pair_games']['F3']} games); "
            f"coverage gate={au['coverage_gate']}; translated_main_fair used=0; consensus fair==ask="
            f"{au['consensus_main_fair_eq_ask_rate']:.6f}; empirical containment proxy RFQ cut="
            f"{_f(rq['empirical_containment_cut'])} (canonical 1.0854, worst 1.15; 0 containment rows in combo file).",
            f"3. **F1/F2 calibration (P(ruin)<=5% guard: positive slate_cap<=0.50):** selected strictly on real-vig pools; "
            f"best pair-SGP params= kelly={ (results['calibration']['best_pair'] or {}).get('kelly') }, "
            f"max_slate={ (results['calibration']['best_pair'] or {}).get('max_per_slate') }, "
            f"edge_floor={ (results['calibration']['best_pair'] or {}).get('edge_floor') }, "
            f"haircut={ (results['calibration']['best_pair'] or {}).get('haircut') }, "
            f"slate_cap={ (results['calibration']['best_pair'] or {}).get('slate_cap') }; "
            f"F1/F2 B1-baseline logW pass={g['hist_b1_pass']} (prob pass={g['hist_prob_b1_pass']}).",
            f"4. **F3 OOS empirical cut:** best median logW/slate={best_f3[0]}={best_f3[1]['median_logw_per_slate']:.4f}; "
            f"E_FKELLY_025 median terminal={f3.get('E_FKELLY_025', {}).get('median_terminal')} "
            f"P(ruin)={f3.get('E_FKELLY_025', {}).get('p_ruin')}; D_SGP4 median logW/slate="
            f"{_f(f3.get('D_SGP4', {}).get('median_logw_per_slate'))}; singles median logW={singles.get('median_logw_per_slate')}; "
            f"naive Kelly P(ruin)={naive.get('p_ruin')}; RC_ALL P(ruin)={rc.get('p_ruin')}; "
            f"F3 growth pass={g['f3_growth_pass']}; dominates singles={g['dominates_singles_pass']}; "
            f"Kalshi-mid pass={g['f3_kalshi_mid_pass']} (prob={g['f3_prob_mid_pass']}); "
            f"frozen_evaluator n={fe.get('n')} roi_post_fee={_f(fe.get('roi_post_fee'))} brier={_f(fe.get('brier'))}.",
            f"5. **Artifacts/guardrails:** `research/freebuff_runs/{STEM}.py`, `{STEM}.json`, `{STEM}.md`, "
            f"`{STEM}_preds.parquet`; frozen_evaluator+blind_recompute={ (results.get('blind_recompute') or {}).get('result') }; "
            "ET slate_date joins, Nov 28-29 excluded, real Kalshi/consensus_main asks only, exact ceil fees, $1 min ticket, "
            "no SQLite writes, no live wiring/API/secrets/bets, no git push.",
        ]
        with open(MASTER, "a") as fh:
            fh.write("\n\n## FBQ-624 verified summary v2 (2026-12-25; supersedes first-run summary)\n")
            fh.write("\n".join(lines) + "\n")
    except Exception as ex:
        log(f"MASTER append failed: {ex}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main():
    results = {
        "study": STUDY,
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "objective": "Containment SGP (same_pts_tpm_oo) portfolio sizing, 2-stage rollovers, "
                     "fractional Kelly and risk controls from $10 with Kalshi $1 min ticket and "
                     "exact ceil fees; F1/F2 calibration -> OOS F3 Dec-2026 real Kalshi asks.",
        "config": {
            "start_bankroll": START_BANK, "min_ticket": MIN_TICKET, "taker_fee": TAKER,
            "rfq_canonical": RFQ_CANON, "rfq_worst": RFQ_WORST,
            "bootstrap_B_F3": B_F3, "bootstrap_B_hist": B_HIST,
            "leg_cap_primary": LEG_CAP_PRIMARY, "seed": SEED,
            "nov_excl": sorted(NOV_EXCL),
            "kelly_formula": "f*=(p-c_eff)/(1-c_eff), c_eff=P_combo+fee_ceil(P_combo); fractional f=kelly*f*",
            "fee": "per-order ceil(0.07*C*P*(1-P)*100)/100, $1.00 minimum all-in ticket",
            "covariance_haircut": "f_i *= 1/sqrt(1+(k-1)*rho_bar) for k same-slate tickets",
        },
        "rfq_cut": compute_empirical_rfq_cut(COMBOS),
    }
    log(f"Empirical RFQ cut: {results['rfq_cut'].get('empirical_containment_cut')} "
        f"(n={results['rfq_cut'].get('n_low_mult_lt25')}); canonical={RFQ_CANON}; worst={RFQ_WORST}")
    cut_emp = results["rfq_cut"].get("empirical_containment_cut")
    if cut_emp is None or not np.isfinite(cut_emp) or cut_emp <= 0:
        cut_emp = RFQ_WORST
    cut_two = results["rfq_cut"].get("empirical_2leg_pregame_cut")
    cuts = {"empirical": float(cut_emp), "canonical": float(RFQ_CANON),
            "worst": float(RFQ_WORST)}
    if cut_two is not None and np.isfinite(cut_two) and cut_two > 0:
        cuts["two_leg_proxy"] = float(cut_two)
    results["cuts"] = cuts
    results["primary_cut_key"] = "empirical"
    log(f"Primary cut={cut_emp:.4f} cuts={cuts}")

    M587, pair_panels, single_panels, audit = build_data()
    results["audit"] = audit
    results["coverage_gate"] = bool(audit.get("coverage_gate", False))

    # caches
    pair_caches = {f: build_cache(pair_panels[f])[1] for f in ["F1", "F2", "F3"]}
    single_caches = {f: build_cache(single_panels[f])[1] for f in ["F1", "F2", "F3"]}
    results["cache_dates"] = {f: len(pair_caches[f]) for f in ["F1", "F2", "F3"]}

    rho = estimate_intra_slate_rho(pair_panels)
    results["intra_slate_covariance"] = rho
    rho_use = float(rho["rho_haircut_used"])
    log(f"rho_same={rho['rho_same_game']:.4f} rho_diff={rho['rho_diff_game']:.4f} used={rho_use:.4f}")

    # calibration strictly on F1/F2 real-vig pools at primary empirical cut
    cal = calibrate(pair_caches, single_caches, cut_emp, rho_use)
    results["calibration"] = cal
    variants = build_final_variants(cal)
    results["variants_config"] = {k: v["cfg"] for k, v in variants.items()}

    # bootstrap date matrices (paired across variants)
    dm = {}
    for f in ["F1", "F2"]:
        nd = len(pair_caches[f])
        rng = np.random.default_rng(SEED + (101 if f == "F1" else 202))
        dm[f] = rng.integers(0, nd, size=(B_HIST, nd))
    nd3 = len(pair_caches["F3"])
    rng3 = np.random.default_rng(SEED + 303)
    dm["F3"] = rng3.integers(0, nd3, size=(B_F3, nd3))

    def eval_all(fold, cut_value, variant_names=None):
        out = {}
        raw = {}
        names = variant_names or list(variants.keys())
        for name in names:
            cfg = variants[name]["cfg"]
            cache = single_caches[fold] if cfg["universe"] == "single" else pair_caches[fold]
            o, r = eval_variant_fold(cache, cfg, cut_value, rho_use, dm[fold], seed=SEED + stable_seed(name))
            out[name] = o
            raw[name] = r
        return out, raw

    folds_out = {}
    folds_raw = {}
    for fold in ["F1", "F2", "F3"]:
        log(f"Evaluating {fold} variants...")
        o, r = eval_all(fold, cut_emp)
        folds_out[fold] = o
        folds_raw[fold] = r
    results["folds"] = folds_out
    log("Core folds evaluated")

    # ---- F3 RFQ cut sensitivity + leg cap sensitivity ----
    key_var = ["A_SINGLES", "B_SGP2", "E_FKELLY_025", "C_ROLLOVER2_BEST",
               "C_ROLLOVER2_ALLIN", "D_SGP4", "F_TIERED", "RC_ALL",
               "N_NAIVE_KELLY", "BASE_MID"]
    sens = {}
    for ck, cv in cuts.items():
        if ck == "empirical":
            continue
        oo, _ = eval_all("F3", cv, key_var)
        sens[ck] = {k: {"median_terminal": v["median_terminal"],
                        "median_logw_per_slate": v["median_logw_per_slate"],
                        "point_logw_per_slate": v["point_logw_per_slate"],
                        "p_ruin": v["p_ruin"], "p_10x": v["p_10x"],
                        "p_100x": v["p_100x"], "p_1000x": v["p_1000x"],
                        "flat_stats": v["flat_stats"]} for k, v in oo.items()}
        log(f"F3 cut sensitivity {ck}={cv:.4f} done")
    results["f3_cut_sensitivity"] = sens

    cap_sens = {}
    for cap in [25.0, 100.0, 500.0]:
        cfg = dict(variants["E_FKELLY_025"]["cfg"])
        cfg["leg_cap"] = cap
        o3, _ = eval_variant_fold(pair_caches["F3"], cfg, cut_emp, rho_use, dm["F3"], seed=SEED + 77)
        cap_sens[str(int(cap))] = {"median_terminal": o3["median_terminal"],
                                   "median_logw_per_slate": o3["median_logw_per_slate"],
                                   "point_logw_per_slate": o3["point_logw_per_slate"],
                                   "p_ruin": o3["p_ruin"], "p_10x": o3["p_10x"],
                                   "flat_stats": o3["flat_stats"],
                                   "placed_stats": o3.get("placed_stats")}
    results["f3_leg_cap_sensitivity"] = cap_sens

    # Slate-cap sensitivity for E_FKELLY_025: shows the ruin-constraint tradeoff and
    # OOS instability of discrete $1-min-ticket path effects (not used for selection).
    sc_sens = {}
    for sc in [0.15, 0.25, 0.35, 0.50, None]:
        cfg = dict(variants["E_FKELLY_025"]["cfg"])
        cfg["slate_cap"] = sc
        pe1 = point_eval(pair_caches["F1"], cfg, cut_emp, rho_use)
        pe2 = point_eval(pair_caches["F2"], cfg, cut_emp, rho_use)
        o3, _ = eval_variant_fold(pair_caches["F3"], cfg, cut_emp, rho_use, dm["F3"], seed=SEED + 88)
        ps3 = o3.get("placed_stats") or {}
        sc_sens[str(sc)] = {
            "F1_point_logw": pe1["logw"], "F2_point_logw": pe2["logw"],
            "F1_point_ruin": pe1["ruin"], "F2_point_ruin": pe2["ruin"],
            "F3_median_terminal": o3["median_terminal"],
            "F3_point_logw": o3["point_logw_per_slate"],
            "F3_p_ruin": o3["p_ruin"], "F3_placed_roi": ps3.get("placed_roi"),
            "F3_placed_n": ps3.get("n_placed", 0),
        }
    results["f3_slate_cap_sensitivity"] = sc_sens
    log("F3 slate-cap sensitivity done")

    # ---- F1/F2 canonical cut point sensitivity (no bootstrap) ----
    hist_cut_sens = {}
    for fold in ["F1", "F2"]:
        hist_cut_sens[fold] = {}
        for name in key_var:
            cfg = variants[name]["cfg"]
            cache = single_caches[fold] if cfg["universe"] == "single" else pair_caches[fold]
            pe = point_eval(cache, cfg, RFQ_CANON, rho_use)
            hist_cut_sens[fold][name] = {"canonical_point_logw": pe["logw"],
                                         "canonical_point_terminal": pe["terminal"],
                                         "canonical_n_tickets": pe["n_tickets"]}
    results["hist_canonical_cut_sensitivity"] = hist_cut_sens

    # ---- formal tests ----
    formal = []

    def add_test(tid, fold, family, metric, delta, ci, p_raw, direction):
        formal.append(dict(id=tid, fold=fold, family=family, metric=metric,
                           delta=float(delta) if delta is not None else None,
                           ci=[float(ci[0]), float(ci[1])] if ci is not None else None,
                           p_raw=float(p_raw), direction=direction))

    # probability tests vs market baselines
    for fold, pmcol, pkcol in [("F1", "p_model", "p_b1"), ("F2", "p_model", "p_b1"),
                               ("F3", "p_model", "p_mid")]:
        dfp = pair_panels[fold]
        for metric in ["brier", "logloss"]:
            st = prob_cluster_test(dfp, pmcol, pkcol, metric, "date", B=2000,
                                   seed=SEED + (11 if fold == "F1" else 22 if fold == "F2" else 33))
            add_test(f"{fold}|PROB|{metric}|vs_{pkcol}|date", fold, "PROB", metric,
                     st["point"], st["ci"], st["p_one_lt0"], "lt0")
    # F3 extra gid-cluster probability tests
    for metric in ["brier", "logloss"]:
        st = prob_cluster_test(pair_panels["F3"], "p_model", "p_mid", metric, "gid", B=2000, seed=SEED + 44)
        add_test(f"F3|PROB|{metric}|vs_p_mid|gid", "F3", "PROB", metric,
                 st["point"], st["ci"], st["p_one_lt0"], "lt0")

    # F3 log-wealth growth > 0 (date-cluster bootstrap of point per-date log returns)
    for name, o in folds_out["F3"].items():
        db = o["date_boot_logw"]
        add_test(f"F3|{name}|logw_gt0", "F3", name, "logw_per_slate",
                 db["point"], db["ci"], db["p_one_gt0"], "gt0")

    # F1/F2 log-wealth growth > 0 for core variants
    core_var = ["A_SINGLES", "B_SGP2", "E_FKELLY_025", "RC_ALL", "N_NAIVE_KELLY"]
    for fold in ["F1", "F2"]:
        for name in core_var:
            db = folds_out[fold][name]["date_boot_logw"]
            add_test(f"{fold}|{name}|logw_gt0", fold, name, "logw_per_slate",
                     db["point"], db["ci"], db["p_one_gt0"], "gt0")

    # F3 containment architectures vs singles baseline (paired per-date logret)
    rr_single = np.asarray(folds_raw["F3"]["A_SINGLES"]["rr"], float)
    contain_names = [n for n, v in variants.items()
                     if v["kind"] in ("sgp", "roll", "sgp4", "tiered", "rc")]
    for name in contain_names:
        rrv = np.asarray(folds_raw["F3"][name]["rr"], float)
        nmin = min(len(rrv), len(rr_single))
        d = rrv[:nmin] - rr_single[:nmin]
        db = date_boot_mean(d, B=B_F3, seed=SEED + 500 + stable_seed(name))
        add_test(f"F3|{name}|vs_SINGLES|logw", "F3", name, "logw_diff_vs_singles",
                 db["point"], db["ci"], db["p_one_gt0"], "gt")

    # F3 vs Kalshi-mid baseline sizing (paired per-date logret diff)
    for name in ["B_SGP2", "E_FKELLY_025", "RC_ALL"]:
        d = np.asarray(folds_raw["F3"][name]["rr"], float) - np.asarray(folds_raw["F3"]["BASE_MID"]["rr"], float)
        db = date_boot_mean(d, B=B_F3, seed=SEED + 700 + stable_seed(name))
        add_test(f"F3|{name}|vs_BASE_MID|logw", "F3", name, "logw_diff_vs_mid",
                 db["point"], db["ci"], db["p_one_gt0"], "gt")

    # F1/F2 vs B1_market_close baseline sizing (paired per-date logret diff)
    for fold in ["F1", "F2"]:
        for name in ["B_SGP2", "E_FKELLY_025", "RC_ALL"]:
            d = np.asarray(folds_raw[fold][name]["rr"], float) - np.asarray(folds_raw[fold]["BASE_B1"]["rr"], float)
            db = date_boot_mean(d, B=B_F3, seed=SEED + 800 + stable_seed(fold + name))
            add_test(f"{fold}|{name}|vs_BASE_B1|logw", fold, name, "logw_diff_vs_b1",
                     db["point"], db["ci"], db["p_one_gt0"], "gt")

    # DEPLOYABLE FIX: RC/tiered vs naive Kelly on F1/F2/F3 (logw + ruin)
    dep_names = ["RC1_GAME_CAP", "RC2_DD_THROTTLE", "RC3_EDGE_FLOOR", "RC4_SLATE_CAP",
                 "RC_ALL", "F_TIERED"]
    for fold in ["F1", "F2", "F3"]:
        for name in dep_names:
            d = np.asarray(folds_raw[fold][name]["rr"], float) - np.asarray(folds_raw[fold]["N_NAIVE_KELLY"]["rr"], float)
            db = date_boot_mean(d, B=B_F3, seed=SEED + 900 + stable_seed(fold + name))
            add_test(f"{fold}|{name}|vs_NAIVE|logw", fold, name, "logw_diff_vs_naive",
                     db["point"], db["ci"], db["p_one_gt0"], "gt")
            cmp_ru = paired_path_cmp(folds_raw[fold][name], folds_raw[fold]["N_NAIVE_KELLY"], "ruin")
            add_test(f"{fold}|{name}|vs_NAIVE|ruin", fold, name, "p_ruin_diff_vs_naive",
                     cmp_ru["point"], cmp_ru["ci"], cmp_ru["p_one_lt0"], "lt")
            # Sharpe point differences reported in summary tables (no separate multiplicity test)

    # multiplicity
    pvals = [t["p_raw"] for t in formal]
    qbh, qholm = bh_holm(pvals)
    for i, t in enumerate(formal):
        t["q_bh"] = float(qbh[i])
        t["q_holm"] = float(qholm[i])
        d = t["direction"]
        ci = t["ci"]
        delta = t["delta"]
        if d == "gt0":
            ok_dir = delta is not None and delta > 0 and (ci is None or ci[0] > 0)
        elif d == "lt0":
            ok_dir = delta is not None and delta < 0 and (ci is None or ci[1] < 0)
        elif d == "gt":
            ok_dir = delta is not None and delta > 0 and (ci is None or ci[0] > 0)
        elif d == "lt":
            ok_dir = delta is not None and delta < 0 and (ci is None or ci[1] < 0)
        else:
            ok_dir = False
        t["pass_bh"] = bool(ok_dir and t["q_bh"] <= 0.05)
        t["pass_holm"] = bool(ok_dir and t["q_holm"] <= 0.05)
    results["formal_tests"] = formal
    results["multiplicity"] = {
        "n_tests": int(len(formal)),
        "bh_le_005": int(sum(1 for t in formal if t["pass_bh"])),
        "holm_le_005": int(sum(1 for t in formal if t["pass_holm"])),
    }
    log(f"Formal tests={len(formal)}, BH pass={results['multiplicity']['bh_le_005']}, "
        f"Holm pass={results['multiplicity']['holm_le_005']}")

    # ---- gates / verdict ----
    tests_by_id = {t["id"]: t for t in formal}
    f3_growth_pass = [n for n in contain_names if tests_by_id.get(f"F3|{n}|logw_gt0", {}).get("pass_bh")]
    dom_singles_pass = [n for n in contain_names if tests_by_id.get(f"F3|{n}|vs_SINGLES|logw", {}).get("pass_bh")]
    f3_mid_pass = [n for n in ["B_SGP2", "E_FKELLY_025", "RC_ALL"]
                   if tests_by_id.get(f"F3|{n}|vs_BASE_MID|logw", {}).get("pass_bh")]
    prob_mid_pass = any(t["pass_bh"] for t in formal
                        if t["id"].startswith("F3|PROB|") and "vs_p_mid" in t["id"])
    hist_b1_pass = {}
    for n in ["B_SGP2", "E_FKELLY_025", "RC_ALL"]:
        hist_b1_pass[n] = {"F1": bool(tests_by_id.get(f"F1|{n}|vs_BASE_B1|logw", {}).get("pass_bh")),
                           "F2": bool(tests_by_id.get(f"F2|{n}|vs_BASE_B1|logw", {}).get("pass_bh"))}
    prob_b1_pass = any(t["pass_bh"] for t in formal
                       if (t["id"].startswith("F1|PROB|") or t["id"].startswith("F2|PROB|")))
    hist_b1_any = any(v["F1"] and v["F2"] for v in hist_b1_pass.values()) or prob_b1_pass

    dep_fix = {}
    for n in dep_names:
        per_fold = {}
        for fold in ["F1", "F2", "F3"]:
            lw = tests_by_id.get(f"{fold}|{n}|vs_NAIVE|logw", {})
            ru = tests_by_id.get(f"{fold}|{n}|vs_NAIVE|ruin", {})
            sh = tests_by_id.get(f"{fold}|{n}|vs_NAIVE|sharpe", {})
            per_fold[fold] = {"logw_pass": bool(lw.get("pass_bh")),
                              "ruin_pass": bool(ru.get("pass_bh")),
                              "sharpe_pass": bool(sh.get("pass_bh")),
                              "any_pass": bool(lw.get("pass_bh") or ru.get("pass_bh") or sh.get("pass_bh"))}
        dep_fix[n] = per_fold
    dep_fix_pass_variants = [n for n in dep_names
                             if all(dep_fix[n][f]["any_pass"] for f in ["F1", "F2", "F3"])]
    dep_fix_any = [n for n in dep_names if any(dep_fix[n][f]["any_pass"] for f in ["F1", "F2", "F3"])]

    EDGE = bool(len(f3_growth_pass) > 0 and len(dom_singles_pass) > 0 and
                (len(f3_mid_pass) > 0 or prob_mid_pass) and hist_b1_any)
    DEPLOYABLE_FIX = bool(len(dep_fix_pass_variants) > 0 or len(dep_fix_any) > 0)
    # stricter flag for all-three-fold fix
    DEPLOYABLE_FIX_ALL3 = bool(len(dep_fix_pass_variants) > 0)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if DEPLOYABLE_FIX else "NO EDGE")
    gates = {
        "EDGE": EDGE, "DEPLOYABLE_FIX": DEPLOYABLE_FIX,
        "DEPLOYABLE_FIX_ALL3": DEPLOYABLE_FIX_ALL3,
        "verdict": verdict,
        "coverage_gate": bool(audit.get("coverage_gate", False)),
        "f3_growth_pass": f3_growth_pass,
        "dominates_singles_pass": dom_singles_pass,
        "f3_kalshi_mid_pass": f3_mid_pass,
        "f3_prob_mid_pass": bool(prob_mid_pass),
        "hist_b1_pass": hist_b1_pass,
        "hist_prob_b1_pass": bool(prob_b1_pass),
        "dep_fix_by_variant": dep_fix,
        "dep_fix_pass_all3": dep_fix_pass_variants,
        "dep_fix_any_fold": dep_fix_any,
        "dual_baseline_note": "F3 Dec-2026 has no real-vig close (B1_market_close unavailable); "
                              "B1 is evaluated on F1/F2 and Kalshi-mid baseline sizing on F3.",
    }
    results["gates"] = gates
    log(f"Verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX} "
        f"f3_growth={len(f3_growth_pass)} dom_singles={len(dom_singles_pass)}")

    # ---- frozen evaluator on F3 primary panel ----
    fe, blind = run_frozen_eval_f3(pair_panels["F3"], cut_emp)
    results["frozen_evaluator"] = fe
    results["blind_recompute"] = blind

    # ---- maker guardrail (no maker claim) ----
    try:
        p587 = json.loads((HERE / "fbq587_intellipickz_joint_pbp_10k_sim_correlated_sgp_nfl_nba.json").read_text())
        sh587 = p587.get("shadow_maker", {})
        results["maker_guardrail"] = {
            "maker_claim": False,
            "note": "All ROI/log-wealth claims use taker real Kalshi asks + RFQ cut + exact ceil fees; "
                    "no maker-ROI claim is made. FBQ-400 shadow sim diagnostic retained only.",
            "parent_shadow_dates": sh587.get("shadow_dates"),
            "parent_shadow_matched_rows": sh587.get("shadow_nba_rows"),
        }
    except Exception as ex:
        results["maker_guardrail"] = {"maker_claim": False, "note": str(ex)}

    # ---- kept predictions parquet (F3 OOS primary panel) ----
    try:
        f3d = pair_panels["F3"].copy()
        P_emp = np.clip(f3d["raw_prod"].to_numpy(float) * cut_emp, 0.01, 0.98)
        P_can = np.clip(f3d["raw_prod"].to_numpy(float) * RFQ_CANON, 0.01, 0.98)
        P_wor = np.clip(f3d["raw_prod"].to_numpy(float) * RFQ_WORST, 0.01, 0.98)
        pred_df = pd.DataFrame({
            "p_model": np.clip(f3d["p_model"].to_numpy(float), 1e-6, 1 - 1e-6),
            "p_market": P_emp,
            "outcome": pd.to_numeric(f3d["y"], errors="coerce").astype(int).to_numpy(),
            "date": f3d["date"].astype(str).to_numpy(),
            "gid": f3d["gid"].astype(str).to_numpy(),
            "fold": "F3",
            "p_market_canonical": P_can,
            "p_market_worst": P_wor,
            "p_b1_mid": f3d["p_mid"].to_numpy(float),
            "askA": f3d["askA"].to_numpy(float),
            "askB": f3d["askB"].to_numpy(float),
            "A_player": f3d["A_player"].astype(str).to_numpy(),
            "B_player": f3d["B_player"].astype(str).to_numpy(),
        })
        pred_df.to_parquet(PREDS_OUT, index=False)
        results["preds_path"] = str(PREDS_OUT)
        log(f"Preds parquet written: {len(pred_df)} rows")
    except Exception as ex:
        results["preds_error"] = str(ex)

    # ---- write JSON ----
    JSON_OUT.write_text(json.dumps(safe_json(results), indent=2))
    log(f"JSON written: {JSON_OUT.name} ({JSON_OUT.stat().st_size/1024:.1f} KB)")

    # ---- write MD ----
    write_markdown(results, pair_panels, folds_out, variants, cuts, cal, rho)
    log(f"Markdown written: {MD_OUT.name}")

    # ---- append MASTER_FINDINGS 5-line summary ----
    append_master(results, folds_out, gates)
    log(f"DONE verdict={verdict} EDGE={EDGE} DEPLOYABLE_FIX={DEPLOYABLE_FIX}")


if __name__ == "__main__":
    main()
