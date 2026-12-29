#!/usr/bin/env python3
"""Independent CoS-087 / CoS-064 Adversarial Audit of FBQ-587 and FBQ-623."""
import gc
import json
import math
import pathlib
import re
from collections import Counter, defaultdict

import numpy as np
import pandas as pd

REPO = pathlib.Path("/workspace/master-betting")
OUT_DIR = REPO / "research/model_researcher/cos087_fbq587_fbq623_triage_2026-12-25"
SEED = 20261225
B_BOOT = 2000


def ceil_taker_fee(ask: np.ndarray) -> np.ndarray:
    a = np.asarray(ask, dtype=float)
    return np.ceil(7.0 * a * (1.0 - a) - 1e-12) / 100.0


def brier(y: np.ndarray, p: np.ndarray) -> float:
    return float(np.mean((p - y) ** 2))


def logloss(y: np.ndarray, p: np.ndarray) -> float:
    pc = np.clip(p, 1e-6, 1.0 - 1e-6)
    return float(-np.mean(y * np.log(pc) + (1.0 - y) * np.log(1.0 - pc)))


def cluster_boot_ci(vals: np.ndarray, clusters: np.ndarray, B: int = B_BOOT, seed: int = SEED):
    """Clustered bootstrap mean and 95% percentile CI."""
    rng = np.random.default_rng(seed)
    uniq, inv = np.unique(clusters, return_inverse=True)
    n_c = len(uniq)
    if n_c < 2:
        m = float(np.mean(vals))
        return {"mean": m, "ci95": [m, m], "p_le0": float(m <= 0), "p_ge0": float(m >= 0), "n_clusters": int(n_c)}
    c_sums = np.bincount(inv, weights=vals, minlength=n_c)
    c_cnts = np.bincount(inv, minlength=n_c).astype(float)
    idx = rng.integers(0, n_c, size=(B, n_c))
    boot_means = c_sums[idx].sum(axis=1) / c_cnts[idx].sum(axis=1)
    lo, hi = np.percentile(boot_means, [2.5, 97.5])
    return {
        "mean": float(np.mean(vals)),
        "ci95": [float(lo), float(hi)],
        "p_le0": float((np.sum(boot_means <= 0.0) + 1) / (B + 1)),
        "p_ge0": float((np.sum(boot_means >= 0.0) + 1) / (B + 1)),
        "n_clusters": int(n_c),
    }


def cluster_boot_roi_ci(y: np.ndarray, cost: np.ndarray, clusters: np.ndarray, B: int = B_BOOT, seed: int = SEED):
    """Clustered bootstrap for total-stake-weighted ROI = sum(y - cost) / sum(cost)."""
    rng = np.random.default_rng(seed)
    uniq, inv = np.unique(clusters, return_inverse=True)
    n_c = len(uniq)
    pnl = y - cost
    point = float(pnl.sum() / cost.sum()) if cost.sum() > 0 else 0.0
    if n_c < 2:
        return {"roi": point, "ci95": [point, point], "p_le0": float(point <= 0), "n_clusters": int(n_c)}
    c_pnl = np.bincount(inv, weights=pnl, minlength=n_c)
    c_cost = np.bincount(inv, weights=cost, minlength=n_c)
    idx = rng.integers(0, n_c, size=(B, n_c))
    b_roi = c_pnl[idx].sum(axis=1) / np.maximum(c_cost[idx].sum(axis=1), 1e-12)
    lo, hi = np.percentile(b_roi, [2.5, 97.5])
    return {
        "roi": point,
        "ci95": [float(lo), float(hi)],
        "p_le0": float((np.sum(b_roi <= 0.0) + 1) / (B + 1)),
        "n_clusters": int(n_c),
    }


# ---------------------------------------------------------------------------
# 1. REAL KALSHI RFQ COMBOS AUDIT (data/real_kalshi_combos.jsonl)
# ---------------------------------------------------------------------------
def audit_real_kalshi_rfq():
    path = REPO / "data/real_kalshi_combos.jsonl"
    rows = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        rows.append(json.loads(line))

    pregame_rows = []
    exact_2leg_pregame = []
    same_player_pts_tpm_2leg = []
    same_player_containment_any = []

    for r in rows:
        in_game = r.get("in_game_legs") or 0
        note = str(r.get("note") or "").lower()
        is_live = (in_game > 0) or ("in-game" in note) or ("live" in note and "pregame" not in note)

        # Load legs
        legs = r.get("legs")
        if not legs and r.get("legs_file"):
            lf = REPO / r["legs_file"]
            if lf.exists():
                try:
                    data = json.loads(lf.read_text())
                    if isinstance(data, list):
                        legs = data
                    elif isinstance(data, dict):
                        legs = data.get("legs") or data.get("selected_legs") or data.get("markets") or []
                except Exception:
                    legs = []
        legs = legs or []
        n_legs = len(legs) if legs else (r.get("n_legs") or 0)

        # Normalize legs to list of dicts
        legs = [lg for lg in legs if isinstance(lg, dict)]
        n_legs = len(legs) if legs else (r.get("n_legs") or 0)
        # Compute prod_ask if available
        prod_ask = r.get("prod_ask") or r.get("indep_ask") or r.get("product_ask")
        if prod_ask is None and legs:
            asks = []
            for lg in legs:
                a = lg.get("side_ask") or lg.get("ask") or lg.get("price") or lg.get("market_ask") or lg.get("yes_ask") or lg.get("ask_p")
                if a is not None:
                    a = float(a)
                    if a > 1.0:
                        a /= 100.0
                    if 0 < a < 1:
                        asks.append(a)
            if len(asks) == len(legs) and len(asks) > 0:
                prod_ask = float(np.prod(asks))

        # Combo unit price (pre-fee)
        cost = r.get("cost")
        contracts = r.get("contracts")
        combo_price = r.get("combo_price") or r.get("price")
        if combo_price is None and cost is not None and contracts and float(contracts) > 0:
            combo_price = float(cost) / float(contracts)

        # Check same-player PTS+3PM or other containment in legs
        # Parse tickers like KXNBAPTS-26DEC25MIABOS-MIAGIANNIS-20
        by_player_game = defaultdict(set)
        for lg in legs:
            t = str(lg.get("ticker") or lg.get("market_ticker") or "")
            parts = t.split("-")
            if len(parts) >= 3:
                series = parts[0]
                game = parts[1]
                player = parts[2]
                by_player_game[(game, player)].add(series)

        n_pts_tpm_pairs = 0
        n_any_same_player_pairs = 0
        for (g, p), ser in by_player_game.items():
            if len(ser) >= 2:
                n_any_same_player_pairs += len(ser) * (len(ser) - 1) // 2
            if "KXNBAPTS" in ser and "KXNBA3PT" in ser:
                n_pts_tpm_pairs += 1
            if "KXNBAPTSPROT" in ser and "KXNBA3PTPROT" in ser:
                n_pts_tpm_pairs += 1

        rec = {
            "id": r.get("id"),
            "placed_at": r.get("placed_at"),
            "is_live": is_live,
            "n_legs": n_legs,
            "combo_price": combo_price,
            "prod_ask": prod_ask,
            "raw_cut": (combo_price / prod_ask) if (combo_price and prod_ask and prod_ask > 0) else None,
            "n_pts_tpm_pairs": n_pts_tpm_pairs,
            "n_any_same_player_pairs": n_any_same_player_pairs,
        }
        if not is_live and rec["raw_cut"] is not None:
            pregame_rows.append(rec)
            if n_legs == 2:
                exact_2leg_pregame.append(rec)
                if n_pts_tpm_pairs > 0:
                    same_player_pts_tpm_2leg.append(rec)
            if n_pts_tpm_pairs > 0:
                same_player_containment_any.append(rec)

    df = pd.DataFrame(pregame_rows)
    out = {
        "total_jsonl_rows": len(rows),
        "pregame_with_prod_ask_and_price": len(pregame_rows),
        "exact_2leg_pregame_count": len(exact_2leg_pregame),
        "exact_2leg_pregame_rows": exact_2leg_pregame,
        "exact_2leg_same_player_pts_tpm_count": len(same_player_pts_tpm_2leg),
        "any_n_legs_with_pts_tpm_pair_count": len(same_player_containment_any),
    }
    if len(df) > 0:
        out["n_legs_quantiles_all_pregame"] = {
            "min": int(df["n_legs"].min()),
            "p25": float(df["n_legs"].quantile(0.25)),
            "median": float(df["n_legs"].median()),
            "p75": float(df["n_legs"].quantile(0.75)),
            "max": int(df["n_legs"].max()),
        }
        has_sp = df[df["n_pts_tpm_pairs"] > 0]
        no_sp = df[df["n_pts_tpm_pairs"] == 0]
        out["with_pts_tpm_pair_summary"] = {
            "n": int(len(has_sp)),
            "median_n_legs": float(has_sp["n_legs"].median()) if len(has_sp) else None,
            "min_n_legs": int(has_sp["n_legs"].min()) if len(has_sp) else None,
            "median_raw_cut": float(has_sp["raw_cut"].median()) if len(has_sp) else None,
        }
        out["without_pts_tpm_pair_summary"] = {
            "n": int(len(no_sp)),
            "median_n_legs": float(no_sp["n_legs"].median()) if len(no_sp) else None,
            "min_n_legs": int(no_sp["n_legs"].min()) if len(no_sp) else None,
            "median_raw_cut": float(no_sp["raw_cut"].median()) if len(no_sp) else None,
        }
        # Show smallest combos (n_legs <= 10)
        small = df[df["n_legs"] <= 10].sort_values("n_legs")
        out["small_combos_le10_legs"] = small[["n_legs", "combo_price", "prod_ask", "raw_cut", "n_pts_tpm_pairs", "n_any_same_player_pairs"]].to_dict(orient="records")
    return out


# ---------------------------------------------------------------------------
# 2. AUDIT FBQ-587 JSON + BASELINE + BREAK-EVEN RFQ CUT
# ---------------------------------------------------------------------------
def audit_fbq587():
    j = json.loads((REPO / "research/freebuff_runs/fbq587_intellipickz_joint_pbp_10k_sim_correlated_sgp_nfl_nba.json").read_text())
    f3 = j.get("f3", {})
    primary = j.get("primary_f3_panel", {})
    gates = j.get("gates", {})
    hist = j.get("nba_hist_folds", {})

    # Extract same_pts_tpm_oo across F1, F2, F3
    summary = {
        "verdict": j.get("verdict"),
        "n_formal_tests": j.get("n_formal_tests"),
        "multiplicity": j.get("multiplicity"),
        "gates": gates,
        "rfq_cut_assumed": j.get("config", {}).get("rfq_cut_lt25"),
        "primary_f3_panel": primary,
        "frozen_evaluator_metrics": j.get("frozen_evaluator", {}).get("metrics"),
        "shadow_maker": j.get("shadow_maker"),
    }

    # Check F3 ROI details for same_pts_tpm_oo
    f3_roi_cells = []
    if isinstance(f3, dict):
        for k, v in f3.items():
            if "roi" in k.lower() and isinstance(v, (dict, list)):
                f3_roi_cells.append((k, v))
    summary["f3_keys"] = list(f3.keys()) if isinstance(f3, dict) else []
    if isinstance(f3, dict) and "roi" in f3:
        summary["f3_roi_same_pts_tpm"] = [
            r for r in (f3["roi"] if isinstance(f3["roi"], list) else list(f3["roi"].values()))
            if "same_pts_tpm" in str(r)
        ]
    elif isinstance(f3, dict) and "rfq_roi" in f3:
        summary["f3_rfq_roi"] = f3["rfq_roi"]

    # Extract formal tests for same_pts_tpm_oo
    ft = j.get("formal_tests", [])
    summary["same_pts_tpm_formal_tests"] = [
        r for r in ft if "same_pts_tpm" in str(r.get("cell", "")) or "same_pts_tpm" in str(r.get("family", ""))
    ][:20]
    return summary


# ---------------------------------------------------------------------------
# 3. INDEPENDENT RECOMPUTATION OF FBQ-623 PREDS + REALISTIC SGP BASELINE
# ---------------------------------------------------------------------------
def audit_fbq623():
    j = json.loads((REPO / "research/freebuff_runs/fbq623_discrete_decomposition_pmf_copula.json").read_text())
    preds = pd.read_parquet(REPO / "research/freebuff_runs/fbq623_discrete_decomposition_pmf_copula_preds.parquet")

    # 3a. Verify ALL 8 families across F1, F2, F3 vs p_market (= pA*pB!)
    fam_rows = []
    for (fold, fam, arm), sub in preds.groupby(["fold", "family", "arm"]):
        if arm != "YY":
            continue
        y = sub["outcome"].to_numpy(float)
        pm = sub["p_model"].to_numpy(float)
        pc = sub["p_creative"].to_numpy(float)
        pb = sub["p_market"].to_numpy(float)
        db = brier(y, pm) - brier(y, pb)
        dl = logloss(y, pm) - logloss(y, pb)
        db_cre = brier(y, pc) - brier(y, pb)
        fam_rows.append({
            "fold": fold,
            "family": fam,
            "n": int(len(sub)),
            "n_games": int(sub["gid"].nunique()),
            "n_dates": int(sub["date"].nunique()),
            "hit_rate": float(y.mean()),
            "mean_p_market_indep": float(pb.mean()),
            "mean_p_model": float(pm.mean()),
            "implied_corr_lift_actual": float(y.mean() / pb.mean()) if pb.mean() > 0 else None,
            "implied_corr_lift_model": float(pm.mean() / pb.mean()) if pb.mean() > 0 else None,
            "dBrier_vs_pA_times_pB": db,
            "dLL_vs_pA_times_pB": dl,
            "dBrier_creative_vs_pA_times_pB": db_cre,
        })

    # 3b. Focus on same_pts_tpm_oo (YY and NN) across F1, F2, F3, F3_ALT
    focus = {}
    for fold in sorted(preds["fold"].unique()):
        for arm in ["YY", "NN"]:
            sub = preds[(preds["fold"] == fold) & (preds["family"] == "same_pts_tpm_oo") & (preds["arm"] == arm)]
            if len(sub) == 0:
                continue
            y = sub["outcome"].to_numpy(float)
            pm = sub["p_model"].to_numpy(float)
            pb = sub["p_market"].to_numpy(float)
            gid = sub["gid"].astype(str).to_numpy()
            dt = sub["date"].astype(str).to_numpy()

            db_arr = (pm - y) ** 2 - (pb - y) ** 2
            pc_m = np.clip(pm, 1e-6, 1 - 1e-6)
            pc_b = np.clip(pb, 1e-6, 1 - 1e-6)
            dl_arr = -(y * np.log(pc_m) + (1 - y) * np.log(1 - pc_m)) + (y * np.log(pc_b) + (1 - y) * np.log(1 - pc_b))

            focus[f"{fold}|{arm}"] = {
                "n": int(len(sub)),
                "n_games": int(sub["gid"].nunique()),
                "n_dates": int(sub["date"].nunique()),
                "hit_rate": float(y.mean()),
                "mean_p_indep": float(pb.mean()),
                "mean_p_model": float(pm.mean()),
                "actual_over_indep_ratio": float(y.mean() / pb.mean()),
                "model_over_indep_ratio": float(pm.mean() / pb.mean()),
                "brier_model": brier(y, pm),
                "brier_indep": brier(y, pb),
                "dBrier_gid_boot": cluster_boot_ci(db_arr, gid, B=B_BOOT, seed=SEED),
                "dBrier_date_boot": cluster_boot_ci(db_arr, dt, B=B_BOOT, seed=SEED + 1),
                "dLL_gid_boot": cluster_boot_ci(dl_arr, gid, B=B_BOOT, seed=SEED + 2),
                "dLL_date_boot": cluster_boot_ci(dl_arr, dt, B=B_BOOT, seed=SEED + 3),
            }

    # 3c. Extract F3 ROI & break-even RFQ multiplier from FBQ-623 JSON and FBQ-622 preds (which has askA, askB!)
    # Also check FBQ-623 JSON folds -> F3 -> roi
    f3_json_roi = {}
    if "folds" in j and "F3" in j["folds"]:
        f3_block = j["folds"]["F3"]
        for k in ["roi", "roi_cells", "rfq_roi", "families"]:
            if k in f3_block:
                f3_json_roi[k] = f3_block[k]
        f3_json_roi["keys"] = list(f3_block.keys())


    # 3d. OOS 1-parameter correlated SGP baseline (M_train learned strictly on prior fold(s))
    f1_yy = preds[(preds["fold"] == "F1") & (preds["family"] == "same_pts_tpm_oo") & (preds["arm"] == "YY")]
    f2_yy = preds[(preds["fold"] == "F2") & (preds["family"] == "same_pts_tpm_oo") & (preds["arm"] == "YY")]
    f3_yy = preds[(preds["fold"] == "F3") & (preds["family"] == "same_pts_tpm_oo") & (preds["arm"] == "YY")]
    m_f1 = float(f1_yy["outcome"].mean() / f1_yy["p_market"].mean())
    m_f12 = float(pd.concat([f1_yy, f2_yy])["outcome"].mean() / pd.concat([f1_yy, f2_yy])["p_market"].mean())

    def eval_vs_const_corr(df_ev, mult_train, seed_off):
        y_e = df_ev["outcome"].to_numpy(float)
        pm_e = df_ev["p_model"].to_numpy(float)
        pc_e = df_ev["p_creative"].to_numpy(float)
        pb_e = df_ev["p_market"].to_numpy(float)
        p_cc = np.clip(pb_e * mult_train, 1e-6, 1.0 - 1e-6)
        g_e = df_ev["gid"].astype(str).to_numpy()
        d_e = df_ev["date"].astype(str).to_numpy()
        db_cc = (pm_e - y_e) ** 2 - (p_cc - y_e) ** 2
        ll_m = -(y_e * np.log(np.clip(pm_e, 1e-6, 1 - 1e-6)) + (1 - y_e) * np.log(1 - np.clip(pm_e, 1e-6, 1 - 1e-6)))
        ll_c = -(y_e * np.log(p_cc) + (1 - y_e) * np.log(1 - p_cc))
        dl_cc = ll_m - ll_c
        return {
            "n": int(len(df_ev)),
            "mult_train": mult_train,
            "dBrier_vs_oos_const_corr_date": cluster_boot_ci(db_cc, d_e, B=B_BOOT, seed=SEED + seed_off),
            "dBrier_vs_oos_const_corr_gid": cluster_boot_ci(db_cc, g_e, B=B_BOOT, seed=SEED + seed_off + 1),
            "dLL_vs_oos_const_corr_date": cluster_boot_ci(dl_cc, d_e, B=B_BOOT, seed=SEED + seed_off + 2),
        }

    oos_const_corr_baseline = {
        "F2_using_F1_mult": eval_vs_const_corr(f2_yy, m_f1, 200),
        "F3_using_F1F2_mult": eval_vs_const_corr(f3_yy, m_f12, 210),
    }

    # Extract paired delta vs FBQ-587 10k-sim
    paired_vs_587 = j.get("paired_delta_vs_fbq587_10k_sim", {})

    return {
        "verdict": j.get("verdict"),
        "EDGE": j.get("EDGE"),
        "DEPLOYABLE_FIX": j.get("DEPLOYABLE_FIX"),
        "n_formal_tests": j.get("n_formal_tests"),
        "multiplicity": j.get("multiplicity"),
        "gates": j.get("gates"),
        "dispersion_tau": j.get("dispersion_tau"),
        "exact_decomposition_audit": j.get("exact_decomposition_audit"),
        "shadow_maker": j.get("shadow_maker"),
        "primary_f3_panel": j.get("primary_f3_panel"),
        "all_families_yy": fam_rows,
        "same_pts_tpm_focus": focus,
        "oos_const_corr_baseline": oos_const_corr_baseline,
        "paired_vs_587_keys": list(paired_vs_587.keys())[:10] if isinstance(paired_vs_587, dict) else [],
        "paired_vs_587_same_pts_tpm": {
            k: v for k, v in paired_vs_587.items() if "same_pts_tpm" in k
        } if isinstance(paired_vs_587, dict) else {},
        "f3_json_roi_keys": f3_json_roi.get("keys", []),
    }


# ---------------------------------------------------------------------------
# 4. BREAK-EVEN RFQ MULTIPLIER & CORRELATION-AWARE SGP PRICER STRESS TEST
#    Using FBQ-622 preds (which retains exact F3 askA, askB, prod_ask, p_mid, y, pid, gid, date!)
# ---------------------------------------------------------------------------
def audit_rfq_sensitivity_on_f3():
    p622 = pd.read_parquet(REPO / "research/freebuff_runs/fbq622_containment_sgp_vs_rfq_preds.parquet")
    out = {"cells": list(p622["cell"].unique()), "results": {}}

    for cell in ["same_pts_tpm_oo_ALL", "same_pts_tpm_oo_HIGH3PA", "same_pts_tpm_uu_ALL"]:
        sub = p622[p622["cell"] == cell].copy()
        if len(sub) == 0:
            continue
        # Restrict to main pairs and all pairs
        for label, df in [("all_pairs", sub), ("main_pairs_only", sub[sub["is_main_pair"] == True])]:
            if len(df) == 0:
                continue
            y = df["y"].to_numpy(float)
            prod_ask = df["prod_ask"].to_numpy(float)
            p_mid = df["p_mid"].to_numpy(float)
            p_model = df["p_model"].to_numpy(float)
            gid = df["gid"].astype(str).to_numpy()
            dt = df["date"].astype(str).to_numpy()

            # Compute exact implied correlation multiplier
            actual_mult_vs_mid = float(y.mean() / p_mid.mean()) if p_mid.mean() > 0 else None
            actual_mult_vs_ask = float(y.mean() / prod_ask.mean()) if prod_ask.mean() > 0 else None
            model_mult_vs_mid = float(p_model.mean() / p_mid.mean()) if p_mid.mean() > 0 else None

            # Test ROI across RFQ multiplier grid M
            grid = {}
            for m_name, mult in [
                ("M=1.0854 (SLQ-028 cross-game)", 1.0854),
                ("M=1.1522 (FBQ-624 <25x median)", 1.1522),
                ("M=1.2500 (mild SGP corr)", 1.2500),
                ("M=1.3500 (moderate SGP corr)", 1.3500),
                ("M=fair_zero_vig (E[p_model]/E[p_mid])", model_mult_vs_mid or 1.40),
                ("M=fair_plus_5pct_vig", (model_mult_vs_mid or 1.40) * 1.05),
            ]:
                cask = np.clip(prod_ask * mult, 0.01, 0.98)
                cost = cask + ceil_taker_fee(cask)
                # Filter to positive EV bets according to p_model > cost (and also all rows)
                ev_mask = p_model > cost
                r_all_gid = cluster_boot_roi_ci(y, cost, gid, B=B_BOOT, seed=SEED)
                r_all_dt = cluster_boot_roi_ci(y, cost, dt, B=B_BOOT, seed=SEED + 10)
                if ev_mask.sum() >= 10:
                    r_ev_gid = cluster_boot_roi_ci(y[ev_mask], cost[ev_mask], gid[ev_mask], B=B_BOOT, seed=SEED + 20)
                    r_ev_dt = cluster_boot_roi_ci(y[ev_mask], cost[ev_mask], dt[ev_mask], B=B_BOOT, seed=SEED + 30)
                else:
                    r_ev_gid = {"roi": None, "n": int(ev_mask.sum())}
                    r_ev_dt = {"roi": None, "n": int(ev_mask.sum())}
                grid[m_name] = {
                    "mult": float(mult),
                    "mean_combo_ask": float(cask.mean()),
                    "mean_cost_post_fee": float(cost.mean()),
                    "all_rows_roi_gid": r_all_gid,
                    "all_rows_roi_date": r_all_dt,
                    "ev_gt0_n": int(ev_mask.sum()),
                    "ev_gt0_roi_gid": r_ev_gid,
                    "ev_gt0_roi_date": r_ev_dt,
                }

            # Exact break-even multiplier M_be where all-rows post-fee ROI = 0
            lo, hi = 0.5, 3.0
            for _ in range(50):
                mid_m = 0.5 * (lo + hi)
                cask = np.clip(prod_ask * mid_m, 0.01, 0.98)
                cost = cask + ceil_taker_fee(cask)
                roi = float((y - cost).sum() / cost.sum())
                if roi > 0:
                    lo = mid_m
                else:
                    hi = mid_m
            m_be = 0.5 * (lo + hi)

            # Realistic correlation-aware SGP market baseline: p_sgp_mkt = clip(p_mid * model_mult_vs_mid, 1e-4, 1-1e-4)
            # (Even simpler: calibrate a 1-parameter constant multiplier on F1/F2 or use exact ratio)
            p_corr_mkt = np.clip(p_mid * (model_mult_vs_mid or 1.0), 1e-4, 1.0 - 1e-4)
            db_vs_indep = (p_model - y) ** 2 - (p_mid - y) ** 2
            db_vs_corr = (p_model - y) ** 2 - (p_corr_mkt - y) ** 2

            out["results"][f"{cell}|{label}"] = {
                "n": int(len(df)),
                "n_players": int(df["pid"].nunique()) if "pid" in df.columns else None,
                "n_games": int(df["gid"].nunique()),
                "n_dates": int(df["date"].nunique()),
                "hit_rate": float(y.mean()),
                "mean_p_mid_indep": float(p_mid.mean()),
                "mean_prod_ask": float(prod_ask.mean()),
                "mean_p_model": float(p_model.mean()),
                "actual_mult_vs_mid": actual_mult_vs_mid,
                "actual_mult_vs_ask": actual_mult_vs_ask,
                "model_mult_vs_mid": model_mult_vs_mid,
                "breakeven_rfq_mult_all_rows": float(m_be),
                "dBrier_vs_indep_date_boot": cluster_boot_ci(db_vs_indep, dt, B=B_BOOT, seed=SEED + 50),
                "dBrier_vs_const_corr_date_boot": cluster_boot_ci(db_vs_corr, dt, B=B_BOOT, seed=SEED + 51),
                "roi_sensitivity": grid,
            }
    return out


def main():
    res = {
        "real_kalshi_rfq_audit": audit_real_kalshi_rfq(),
        "fbq587_audit": audit_fbq587(),
        "fbq623_audit": audit_fbq623(),
        "f3_rfq_sensitivity": audit_rfq_sensitivity_on_f3(),
    }
    gc.collect()
    (OUT_DIR / "results.json").write_text(json.dumps(res, indent=2, default=str))

    # Print compact executive summary
    rfq = res["real_kalshi_rfq_audit"]
    print("=== 1. REAL KALSHI RFQ AUDIT ===")
    print(json.dumps({k: v for k, v in rfq.items() if k != "small_combos_le10_legs"}, indent=2))
    print("small_combos_le10_legs count:", len(rfq.get("small_combos_le10_legs", [])))
    for sc in rfq.get("small_combos_le10_legs", [])[:8]:
        print(" ", sc)

    print("\n=== 2. FBQ-587 SUMMARY ===")
    f587 = res["fbq587_audit"]
    print("verdict:", f587["verdict"], "rfq_cut_assumed:", f587["rfq_cut_assumed"])
    print("gates:", json.dumps(f587["gates"], indent=2)[:800])
    print("primary_f3_panel:", json.dumps(f587["primary_f3_panel"], indent=2)[:800])

    print("\n=== 3. FBQ-623 ALL 8 FAMILIES (YY) ===")
    for r in res["fbq623_audit"]["all_families_yy"]:
        if r["fold"] in ("F1", "F2", "F3"):
            print(f"{r['fold']:3s} {r['family']:16s} n={r['n']:5d} hit={r['hit_rate']:.4f} indep={r['mean_p_market_indep']:.4f} mod={r['mean_p_model']:.4f} ratio={r['implied_corr_lift_actual']:.3f} dBrier={r['dBrier_vs_pA_times_pB']:+.5f}")

    print("\n=== 4. FBQ-623 same_pts_tpm_oo FOCUS ===")
    for k, v in res["fbq623_audit"]["same_pts_tpm_focus"].items():
        print(f"{k:10s} n={v['n']:5d} g={v['n_games']:4d} d={v['n_dates']:3d} hit={v['hit_rate']:.4f} indep={v['mean_p_indep']:.4f} mod={v['mean_p_model']:.4f} act/ind={v['actual_over_indep_ratio']:.3f} dB_dt={v['dBrier_date_boot']['mean']:+.5f} CI={v['dBrier_date_boot']['ci95']}")

    print("\n=== 5. F3 RFQ MULTIPLIER SENSITIVITY ===")
    for k, v in res["f3_rfq_sensitivity"]["results"].items():
        print(f"\n--- {k} (n={v['n']}, players={v['n_players']}, games={v['n_games']}, dates={v['n_dates']}) ---")
        print(f"  hit={v['hit_rate']:.4f}, prod_ask={v['mean_prod_ask']:.4f}, p_mid={v['mean_p_mid_indep']:.4f}, p_model={v['mean_p_model']:.4f}")
        print(f"  actual/mid={v['actual_mult_vs_mid']:.4f}, model/mid={v['model_mult_vs_mid']:.4f}, BREAKEVEN_M={v['breakeven_rfq_mult_all_rows']:.4f}")
        print(f"  dBrier vs indep: {v['dBrier_vs_indep_date_boot']['mean']:+.5f} CI={v['dBrier_vs_indep_date_boot']['ci95']}")
        print(f"  dBrier vs const-corr: {v['dBrier_vs_const_corr_date_boot']['mean']:+.5f} CI={v['dBrier_vs_const_corr_date_boot']['ci95']}")
        for mn, mv in v["roi_sensitivity"].items():
            ra = mv["all_rows_roi_date"]
            re_ = mv["ev_gt0_roi_date"]
            print(f"    {mn:40s} M={mv['mult']:.4f} all_ROI={ra['roi']:+.4f} dtCI={ra['ci95']} | EV>0(n={mv['ev_gt0_n']}) ROI={re_.get('roi')}")


if __name__ == "__main__":
    main()
