#!/usr/bin/env python3
"""
GB-219 Stage 2B: Compact Meta-Model + Calibrated Blend Tradeoff Table (92/95/97/99% targets)
& Export of Pure-Python Pre-Holdout-Fitted Parameters to research/leg_veto/model_params_v1.json.
Strictly Pre-Holdout (< 2026-12-28) ONLY.
"""
import datetime
import json
import math
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score

ROOT = Path("/workspace/master-betting")
DATA_PATH = ROOT / "research/leg_veto/pre_holdout_ge85.jsonl"
LEDGER_PATH = ROOT / "research/leg_veto/multiple_testing_ledger.jsonl"
PARAMS_PATH = ROOT / "research/leg_veto/model_params_v1.json"

def logit(p):
    p = min(max(float(p), 1e-4), 1.0 - 1e-4)
    return math.log(p / (1.0 - p))

def compact_features(r):
    mp = float(r["model_p"])
    ask = float(r["side_ask"]) if r.get("side_ask") is not None else mp
    edge_pos = max(0.0, mp - ask)
    is_yes = 1.0 if r["side"] == "yes" else 0.0
    is_prop = 1.0 if r["market_cat"] == "player_prop" else 0.0
    prot = 1.0 if r.get("protected") else 0.0
    is_ncaab_tot_yes = 1.0 if (r["sport"] == "NCAAB" and r["market_cat"] == "total" and is_yes) else 0.0
    is_nfl_rush = 1.0 if "RSHYDS" in (r.get("series") or "") else 0.0
    is_unprot_yes_prop = 1.0 if (is_prop and is_yes and not prot) else 0.0
    inj_yes = 1.0 if (r.get("had_inj_flag") and is_yes) else 0.0
    return [logit(mp), logit(ask), edge_pos, is_ncaab_tot_yes, is_nfl_rush, is_unprot_yes_prop, inj_yes]

COMPACT_NAMES = ["logit_mp", "logit_ask", "pos_edge", "is_ncaab_tot_yes", "is_nfl_rush", "is_unprot_yes_prop", "inj_yes"]

def compute_ece(y_true, p_pred, bins=None):
    if bins is None:
        bins = [(0.0, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.01)]
    y_true = np.asarray(y_true)
    p_pred = np.asarray(p_pred)
    n = len(y_true)
    ece = 0.0
    out = []
    for lo, hi in bins:
        m = (p_pred >= lo) & (p_pred < hi)
        cnt = int(m.sum())
        if cnt == 0: continue
        acc = float(y_true[m].mean())
        conf = float(p_pred[m].mean())
        ece += (cnt / n) * abs(acc - conf)
        out.append((f"{lo:.2f}-{hi:.2f}", cnt, acc, conf, acc - conf))
    return ece, out

def main():
    rows = []
    with open(DATA_PATH) as f:
        for line in f:
            r = json.loads(line)
            if r["game_date"] < "2026-12-28":
                rows.append(r)
    rows.sort(key=lambda r: (r["game_date"], r["ticker"], r["side"]))

    dates = sorted(set(r["game_date"] for r in rows))
    date_arr = np.array([r["game_date"] for r in rows])
    for d in dates:
        if int((date_arr < d).sum()) >= 800:
            eval_start_date = d
            break
    eval_dates = [d for d in dates if d >= eval_start_date]
    oos_mask = date_arr >= eval_start_date

    X = np.array([compact_features(r) for r in rows], dtype=float)
    y_hit = np.array([r["hit"] for r in rows], dtype=int)
    oos_y = y_hit[oos_mask]
    oos_pos = np.where(oos_mask)[0]
    pos_to_oos = {p: i for i, p in enumerate(oos_pos)}

    p_compact_c1 = np.zeros(len(oos_y))
    p_compact_c03 = np.zeros(len(oos_y))
    p_blend_pen = np.zeros(len(oos_y))

    for d in eval_dates:
        tr = date_arr < d
        te = date_arr == d
        te_idx = [pos_to_oos[p] for p in np.where(te)[0]]

        lr1 = LogisticRegression(C=1.0, max_iter=500)
        lr1.fit(X[tr], y_hit[tr])
        p_compact_c1[te_idx] = lr1.predict_proba(X[te])[:, 1]

        lr03 = LogisticRegression(C=0.3, max_iter=500)
        lr03.fit(X[tr], y_hit[tr])
        p_compact_c03[te_idx] = lr03.predict_proba(X[te])[:, 1]

        # Analytic calibrated blend: 0.30*mp + 0.70*ask with logit penalty for NCAAB total YES & NFL rush & inj_yes
        for idx_local, p_global in zip(te_idx, np.where(te)[0]):
            r = rows[p_global]
            mp = float(r["model_p"])
            ask = float(r["side_ask"]) if r.get("side_ask") is not None else mp
            base = 0.30 * mp + 0.70 * ask
            z = logit(base)
            if r["sport"] == "NCAAB" and r["market_cat"] == "total" and r["side"] == "yes":
                z -= 0.90
            if "RSHYDS" in (r.get("series") or ""):
                z -= 0.70
            if r["market_cat"] == "player_prop" and r["side"] == "yes" and not r.get("protected"):
                z -= 0.15
            if r.get("had_inj_flag") and r["side"] == "yes":
                z -= 0.35
            p_blend_pen[idx_local] = 1.0 / (1.0 + math.exp(-z))

    now_pt = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    new_ledger = []
    for name, p in [
        ("compact_logreg_7f_c1", p_compact_c1),
        ("compact_logreg_7f_c03", p_compact_c03),
        ("calibrated_blend_pen_v1", p_blend_pen),
    ]:
        auc = roc_auc_score(oos_y, p)
        br = brier_score_loss(oos_y, p)
        ll = log_loss(oos_y, np.clip(p, 1e-5, 1 - 1e-5))
        ece, bands = compute_ece(oos_y, p)
        m95 = p >= 0.95
        n95 = int(m95.sum())
        act95 = float(oos_y[m95].mean()) if n95 else float("nan")
        pred95 = float(p[m95].mean()) if n95 else float("nan")
        print(f"{name:<26} AUC={auc:.4f} Brier={br:.5f} LL={ll:.5f} ECE={ece:.4f} 95+: n={n95} act={act95:.2%} pred={pred95:.2%}")
        for b, cnt, acc, conf, gap in bands:
            print(f"    {b:<12} n={cnt:>4} actual={acc:>6.2%} pred={conf:>6.2%} gap={gap:+.2%}")
        new_ledger.append({
            "recorded_pt": now_pt, "study": "gb219_leg_veto", "category": "meta_model_calibrator",
            "variant": name, "oos_n": int(len(oos_y)), "auc": round(auc, 5), "brier": round(br, 6),
            "log_loss": round(ll, 6), "ece": round(ece, 5), "n_ge_95": n95,
            "act_ge_95": round(act95, 5) if n95 else None, "pred_ge_95": round(pred95, 5) if n95 else None,
        })

    # Target hit-rate tradeoff table (92%, 94%, 95%, 97%, 98.5%, 99%) on compact_logreg_7f_c03 AND calibrated_blend_pen_v1
    for mname, p in [("compact_logreg_7f_c03", p_compact_c03), ("calibrated_blend_pen_v1", p_blend_pen)]:
        print(f"\n=== TARGET HIT-RATE TRADEOFF TABLE ({mname}, OOS n={len(oos_y)}) ===")
        print(f"{'Target/Floor':<16} {'KeptN':>6} {'Kept%':>7} {'Veto%':>7} {'Hit%':>7} {'Misses':>7} {'MissCut%':>9}")
        base_m = int((1 - oos_y).sum())
        for thr in [0.00, 0.85, 0.88, 0.90, 0.91, 0.92, 0.93, 0.94, 0.945, 0.95, 0.955, 0.96, 0.965, 0.97]:
            keep = p >= thr
            kn = int(keep.sum())
            if kn < 15: continue
            kh = int(oos_y[keep].sum())
            km = kn - kh
            print(f">= {thr:<12.3f} {kn:>6} {kn/len(oos_y):>6.1%} {1-kn/len(oos_y):>6.1%} {kh/kn:>6.2%} {km:>7} {1-km/base_m:>8.1%}")

    # Fit final compact_logreg_7f_c03 on FULL pre-holdout (< 2026-12-28) and export JSON params
    lr_final = LogisticRegression(C=0.3, max_iter=500)
    lr_final.fit(X, y_hit)
    params = {
        "version": "v1_2026-12-30",
        "trained_on": "pre_holdout_only (< 2026-12-28)",
        "train_n": int(len(y_hit)),
        "train_dates": [dates[0], dates[-1]],
        "holdout_sealed": "2026-12-28 to 2027-02-25 (untouched)",
        "feature_names": COMPACT_NAMES,
        "intercept": float(lr_final.intercept_[0]),
        "coefficients": {fn: round(float(c), 6) for fn, c in zip(COMPACT_NAMES, lr_final.coef_[0])},
        "blend_weights": {"model_p": 0.30, "side_ask": 0.70},
        "recommended_live_rules": [
            {"id": "R1_ncaab_total_yes", "action": "reprice_or_veto", "penalty_logit": -0.90, "oos_drop_miss_rate": 0.2344, "bh_fdr_pass": True},
            {"id": "R2_ask_floor_85", "action": "enforce_ask_ge_0.85", "oos_drop_miss_rate": 0.1818, "bh_fdr_pass": True},
            {"id": "R4_edge_cap_reprice", "action": "shrink_model_p_toward_ask_when_edge_gt_5pp", "oos_drop_miss_rate": 0.1773, "bh_fdr_pass": True},
            {"id": "R7_route_yes_props_to_prot", "action": "prefer_PROT_ticker_for_yes_props", "oos_drop_miss_rate": 0.1302, "bh_fdr_pass": True},
        ],
    }
    with open(PARAMS_PATH, "w") as f:
        json.dump(params, f, indent=2)
    print("\nExported fitted parameters to", PARAMS_PATH)
    print("Coefficients:", params["coefficients"], "intercept:", round(params["intercept"], 4))

    with open(LEDGER_PATH, "a") as f:
        for e in new_ledger:
            f.write(json.dumps(e) + "\n")
    print(f"Appended {len(new_ledger)} variants to {LEDGER_PATH}")

if __name__ == "__main__":
    main()
