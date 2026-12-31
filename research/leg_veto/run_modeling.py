#!/usr/bin/env python3
"""
GB-219 Stage 2 & 3: Walk-Forward Miss-Veto / Re-Pricing Meta-Model & Forward-Only Recalibration.
- Strictly time-ordered walk-forward validation on PRE-HOLDOUT (< 2026-12-28) ONLY.
- Holdout (2026-12-28 to 2027-02-25) is NEVER touched.
- Logs every tested variant to research/leg_veto/multiple_testing_ledger.jsonl with Benjamini-Hochberg FDR check.
"""
import collections
import datetime
import json
import math
from pathlib import Path

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, GradientBoostingClassifier
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
from sklearn.preprocessing import StandardScaler

ROOT = Path("/workspace/master-betting")
DATA_PATH = ROOT / "research/leg_veto/pre_holdout_ge85.jsonl"
LEDGER_PATH = ROOT / "research/leg_veto/multiple_testing_ledger.jsonl"

def load_pre_holdout():
    rows = []
    with open(DATA_PATH) as f:
        for line in f:
            r = json.loads(line)
            if r["game_date"] < "2026-12-28":
                rows.append(r)
    rows.sort(key=lambda r: (r["game_date"], r["ticker"], r["side"]))
    return rows

def logit(p):
    p = min(max(float(p), 1e-4), 1.0 - 1e-4)
    return math.log(p / (1.0 - p))

def sigmoid(x):
    return 1.0 / (1.0 + math.exp(-max(min(float(x), 30.0), -30.0)))

def extract_features(r):
    mp = float(r["model_p"])
    ask = float(r["side_ask"]) if r.get("side_ask") is not None else mp
    edge = mp - ask
    is_yes = 1.0 if r["side"] == "yes" else 0.0
    is_no = 1.0 - is_yes
    sp = r["sport"]
    mc = r["market_cat"]
    st = r["stat"]
    prot = 1.0 if r.get("protected") else 0.0
    is_prop = 1.0 if mc == "player_prop" else 0.0
    is_total = 1.0 if mc == "total" else 0.0
    is_spread = 1.0 if mc == "spread" else 0.0
    is_tt = 1.0 if mc == "team_total" else 0.0
    is_nfl_rush = 1.0 if "RSHYDS" in (r.get("series") or "") else 0.0
    is_ncaab = 1.0 if sp == "NCAAB" else 0.0
    is_nba = 1.0 if sp == "NBA" else 0.0
    is_nhl = 1.0 if sp == "NHL" else 0.0
    is_nfl = 1.0 if sp == "NFL" else 0.0
    is_ncaab_total = 1.0 if (sp == "NCAAB" and mc == "total") else 0.0
    is_nba_spread = 1.0 if (sp == "NBA" and mc == "spread") else 0.0
    is_unprot_yes_prop = 1.0 if (is_prop and is_yes and not prot) else 0.0
    inj = 1.0 if r.get("had_inj_flag") else 0.0
    inj_yes = inj * is_yes
    inj_no = inj * is_no
    alt = 1.0 if r.get("altitude") else 0.0
    b2b = 1.0 if r.get("any_b2b") else 0.0
    pm = r.get("proj_minutes")
    low_min_yes = 1.0 if (pm is not None and pm < 28.0 and is_yes) else 0.0
    hi_min_no = 1.0 if (pm is not None and pm >= 34.0 and is_no) else 0.0
    sg = float(r.get("max_same_game_legs") or 1.0)
    ms_pred = 1.0 if r.get("model_source_cat") == "predictions_json" else 0.0
    return [
        mp, logit(mp), ask, logit(ask), edge, max(0.0, edge),
        1.0 if ask < 0.85 else 0.0,
        1.0 if edge > 0.05 else 0.0,
        is_yes, is_prop, is_total, is_spread, is_tt,
        is_ncaab, is_nba, is_nhl, is_nfl,
        is_ncaab_total, is_nba_spread, is_nfl_rush,
        prot, is_unprot_yes_prop,
        inj_yes, inj_no, alt, b2b,
        low_min_yes, hi_min_no,
        min(sg, 5.0), ms_pred,
    ]

FEAT_NAMES = [
    "model_p", "logit_mp", "side_ask", "logit_ask", "edge", "pos_edge",
    "ask_lt_85", "edge_gt_5pp",
    "is_yes", "is_prop", "is_total", "is_spread", "is_tt",
    "is_ncaab", "is_nba", "is_nhl", "is_nfl",
    "is_ncaab_total", "is_nba_spread", "is_nfl_rush",
    "prot", "unprot_yes_prop",
    "inj_yes", "inj_no", "altitude", "b2b",
    "low_min_yes", "hi_min_no",
    "same_game_legs", "ms_predictions_json",
]

def compute_ece(y_true, p_pred, bins=None):
    if bins is None:
        bins = [(0.0, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.01)]
    y_true = np.asarray(y_true)
    p_pred = np.asarray(p_pred)
    n = len(y_true)
    ece = 0.0
    band_stats = []
    for lo, hi in bins:
        mask = (p_pred >= lo) & (p_pred < hi)
        cnt = int(mask.sum())
        if cnt == 0:
            continue
        acc = float(y_true[mask].mean())
        conf = float(p_pred[mask].mean())
        ece += (cnt / n) * abs(acc - conf)
        band_stats.append((f"{lo:.2f}-{hi:.2f}", cnt, acc, conf, acc - conf))
    return ece, band_stats

def two_prop_z_pvalue(hits_a, n_a, hits_b, n_b):
    if n_a == 0 or n_b == 0:
        return 1.0
    p1 = hits_a / n_a
    p2 = hits_b / n_b
    p_pool = (hits_a + hits_b) / (n_a + n_b)
    se = math.sqrt(max(1e-12, p_pool * (1 - p_pool) * (1 / n_a + 1 / n_b)))
    z = (p1 - p2) / se
    # two-sided normal p-value
    return math.erfc(abs(z) / math.sqrt(2.0))

def main():
    rows = load_pre_holdout()
    dates = sorted(set(r["game_date"] for r in rows))
    X = np.array([extract_features(r) for r in rows], dtype=float)
    y_hit = np.array([r["hit"] for r in rows], dtype=int)
    y_miss = 1 - y_hit
    mp_raw = np.array([r["model_p"] for r in rows], dtype=float)
    ask_raw = np.array([r["side_ask"] if r["side_ask"] is not None else r["model_p"] for r in rows], dtype=float)

    # Walk-forward expanding window by date:
    # Start evaluating once training set has >= 800 legs (so every OOS prediction is strictly forward-only!)
    date_arr = np.array([r["game_date"] for r in rows])
    eval_start_idx = 0
    for d in dates:
        tr_n = int((date_arr < d).sum())
        if tr_n >= 800:
            eval_start_date = d
            break
    eval_dates = [d for d in dates if d >= eval_start_date]
    oos_mask = date_arr >= eval_start_date
    print(f"Walk-forward OOS window: {eval_start_date} to {dates[-1]} ({len(eval_dates)} dates, OOS n={int(oos_mask.sum())}, train_min_n={int((date_arr < eval_start_date).sum())})")

    oos_y_hit = y_hit[oos_mask]
    oos_y_miss = y_miss[oos_mask]
    oos_mp = mp_raw[oos_mask]
    oos_ask = ask_raw[oos_mask]
    oos_rows = [r for r, m in zip(rows, oos_mask) if m]

    print(f"OOS Baseline (raw model_p >= 0.85): n={len(oos_y_hit)}, hits={oos_y_hit.sum()}, hit_rate={oos_y_hit.mean():.4f}, pred={oos_mp.mean():.4f}")

    # Collect OOS predicted P(hit) for each candidate model/calibrator
    preds = {
        "raw_model_p": oos_mp.copy(),
        "raw_side_ask": oos_ask.copy(),
        "blend_50_50": 0.5 * oos_mp + 0.5 * oos_ask,
        "blend_30mp_70ask": 0.3 * oos_mp + 0.7 * oos_ask,
        "iso_mp": np.zeros(len(oos_y_hit)),
        "platt_mp": np.zeros(len(oos_y_hit)),
        "logreg_2f_mp_ask": np.zeros(len(oos_y_hit)),
        "logreg_full_l2": np.zeros(len(oos_y_hit)),
        "logreg_full_strong_reg": np.zeros(len(oos_y_hit)),
        "gbdt_shallow": np.zeros(len(oos_y_hit)),
        "hgb_reg": np.zeros(len(oos_y_hit)),
        "logreg_plus_iso": np.zeros(len(oos_y_hit)),
    }

    # Strict expanding-window walk-forward by game_date
    oos_positions = np.where(oos_mask)[0]
    pos_to_oos = {p: i for i, p in enumerate(oos_positions)}

    for d in eval_dates:
        tr = date_arr < d
        te = date_arr == d
        te_idx = [pos_to_oos[p] for p in np.where(te)[0]]

        X_tr, y_tr = X[tr], y_hit[tr]
        X_te = X[te]
        mp_tr, mp_te = mp_raw[tr], mp_raw[te]
        ask_tr, ask_te = ask_raw[tr], ask_raw[te]

        # 1. Isotonic on model_p
        iso = IsotonicRegression(y_min=0.5, y_max=0.985, out_of_bounds="clip")
        iso.fit(mp_tr, y_tr)
        preds["iso_mp"][te_idx] = iso.predict(mp_te)

        # 2. Platt (Logistic on logit(model_p))
        platt = LogisticRegression(C=1.0)
        platt.fit(X_tr[:, [1]], y_tr)
        preds["platt_mp"][te_idx] = platt.predict_proba(X_te[:, [1]])[:, 1]

        # 3. 2-feature Logistic (logit(model_p) + logit(side_ask))
        lr2 = LogisticRegression(C=1.0)
        lr2.fit(X_tr[:, [1, 3]], y_tr)
        preds["logreg_2f_mp_ask"][te_idx] = lr2.predict_proba(X_te[:, [1, 3]])[:, 1]

        # 4. Full Logistic L2 (C=0.3)
        sc = StandardScaler()
        X_tr_s = sc.fit_transform(X_tr)
        X_te_s = sc.transform(X_te)
        lr_f = LogisticRegression(C=0.3, max_iter=500)
        lr_f.fit(X_tr_s, y_tr)
        p_lrf = lr_f.predict_proba(X_te_s)[:, 1]
        preds["logreg_full_l2"][te_idx] = p_lrf

        # 5. Strong-reg Full Logistic L2 (C=0.08)
        lr_s = LogisticRegression(C=0.08, max_iter=500)
        lr_s.fit(X_tr_s, y_tr)
        p_lrs = lr_s.predict_proba(X_te_s)[:, 1]
        preds["logreg_full_strong_reg"][te_idx] = p_lrs

        # 6. Shallow GBDT
        gb = GradientBoostingClassifier(n_estimators=60, max_depth=2, learning_rate=0.05, min_samples_leaf=30, subsample=0.8, random_state=42)
        gb.fit(X_tr, y_tr)
        preds["gbdt_shallow"][te_idx] = gb.predict_proba(X_te)[:, 1]

        # 7. Regularized HistGradientBoosting
        hgb = HistGradientBoostingClassifier(max_iter=80, max_depth=3, learning_rate=0.04, min_samples_leaf=40, l2_regularization=5.0, random_state=42)
        hgb.fit(X_tr, y_tr)
        preds["hgb_reg"][te_idx] = hgb.predict_proba(X_te)[:, 1]

        # 8. Logreg strong-reg + forward isotonic calibration (fit on training preds via 50/50 time split or clipped)
        iso2 = IsotonicRegression(y_min=0.5, y_max=0.985, out_of_bounds="clip")
        iso2.fit(lr_s.predict_proba(X_tr_s)[:, 1], y_tr)
        preds["logreg_plus_iso"][te_idx] = 0.5 * p_lrs + 0.5 * iso2.predict(p_lrs)

    print("\n=== WALK-FORWARD OOS MODEL COMPARISON (STRICTLY PRE-HOLDOUT) ===")
    print(f"{'Model':<24} {'AUC':>6} {'Brier':>7} {'LogLoss':>8} {'ECE':>7} {'Pred95+':>8} {'Act95+':>8} {'N95+':>5}")
    ledger_entries = []
    now_pt = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for name, p in preds.items():
        auc = roc_auc_score(oos_y_hit, p)
        brier = brier_score_loss(oos_y_hit, p)
        ll = log_loss(oos_y_hit, np.clip(p, 1e-5, 1 - 1e-5))
        ece, bands = compute_ece(oos_y_hit, p)
        m95 = p >= 0.95
        n95 = int(m95.sum())
        pred95 = float(p[m95].mean()) if n95 else float("nan")
        act95 = float(oos_y_hit[m95].mean()) if n95 else float("nan")
        print(f"{name:<24} {auc:>6.4f} {brier:>7.5f} {ll:>8.5f} {ece:>7.4f} {pred95:>7.2%} {act95:>7.2%} {n95:>5}")
        ledger_entries.append({
            "recorded_pt": now_pt,
            "study": "gb219_leg_veto",
            "category": "meta_model_calibrator",
            "variant": name,
            "oos_n": int(len(oos_y_hit)),
            "auc": round(auc, 5),
            "brier": round(brier, 6),
            "log_loss": round(ll, 6),
            "ece": round(ece, 5),
            "n_ge_95": n95,
            "act_ge_95": round(act95, 5) if n95 else None,
            "pred_ge_95": round(pred95, 5) if n95 else None,
        })

    # Calibration before/after detailed band table for best calibrator (logreg_full_strong_reg vs raw_model_p vs logreg_2f_mp_ask)
    for cname in ("raw_model_p", "iso_mp", "logreg_2f_mp_ask", "logreg_full_strong_reg"):
        ece, bands = compute_ece(oos_y_hit, preds[cname], bins=[(0.0, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.01)])
        print(f"\n--- Reliability Table: {cname} (OOS ECE={ece:.4f}) ---")
        for b, cnt, acc, conf, gap in bands:
            print(f"  {b:<12} n={cnt:>4}  actual={acc:>6.2%}  pred={conf:>6.2%}  gap={gap:+.2%}")

    # Tradeoff curve for best meta-model (logreg_full_strong_reg) AND logreg_2f_mp_ask:
    # Target hit rates & % kept / % vetoed
    best_p = preds["logreg_full_strong_reg"]
    print("\n=== VETO TRADEOFF CURVE (OOS, logreg_full_strong_reg) ===")
    print(f"{'P(hit) Floor':<14} {'Kept N':>7} {'Kept%':>7} {'Veto%':>7} {'Hit%':>7} {'Miss%':>7} {'MissCut%':>9} {'p-val':>8}")
    base_hits = int(oos_y_hit.sum())
    base_n = len(oos_y_hit)
    base_misses = base_n - base_hits
    for thr in [0.0, 0.80, 0.85, 0.88, 0.90, 0.91, 0.92, 0.93, 0.94, 0.95, 0.96]:
        keep = best_p >= thr
        kn = int(keep.sum())
        if kn < 15:
            continue
        kh = int(oos_y_hit[keep].sum())
        km = kn - kh
        hr = kh / kn
        veto_pct = 1.0 - kn / base_n
        miss_cut = 1.0 - km / max(1, base_misses)
        pv = two_prop_z_pvalue(kh, kn, base_hits, base_n)
        print(f">= {thr:<10.2f} {kn:>7} {kn/base_n:>6.1%} {veto_pct:>6.1%} {hr:>6.2%} {km/kn:>6.2%} {miss_cut:>8.1%} {pv:>8.4f}")
        ledger_entries.append({
            "recorded_pt": now_pt,
            "study": "gb219_leg_veto",
            "category": "tradeoff_threshold",
            "variant": f"logreg_strong_ge_{thr:.2f}",
            "oos_n": kn,
            "kept_pct": round(kn / base_n, 4),
            "hit_rate": round(hr, 5),
            "p_value": round(pv, 6),
        })

    # Also test simple interpretable HARD RULES on OOS!
    print("\n=== SIMPLE INTERPRETABLE RULES (OOS, PRE-HOLDOUT) ===")
    rules = [
        ("R1_drop_ncaab_total_yes", lambda r: not (r["sport"] == "NCAAB" and r["market_cat"] == "total" and r["side"] == "yes")),
        ("R2_drop_ask_lt_0.85", lambda r: (r["side_ask"] is None or r["side_ask"] >= 0.85)),
        ("R3_drop_edge_gt_7pp", lambda r: (r["edge"] is None or r["edge"] <= 0.07)),
        ("R4_drop_edge_gt_5pp", lambda r: (r["edge"] is None or r["edge"] <= 0.05)),
        ("R5_drop_nfl_rush_yds", lambda r: "RSHYDS" not in (r.get("series") or "")),
        ("R6_drop_nba_spread", lambda r: not (r["sport"] == "NBA" and r["market_cat"] == "spread")),
        ("R7_drop_unprot_yes_prop", lambda r: not (r["market_cat"] == "player_prop" and r["side"] == "yes" and not r["protected"])),
        ("R8_drop_yes_with_inj", lambda r: not (r["market_cat"] == "player_prop" and r["side"] == "yes" and r.get("had_inj_flag"))),
        ("R9_drop_altitude", lambda r: not r.get("altitude")),
        ("R10_combo_ask85_ncaabtot_nflrush", lambda r: (r["side_ask"] is None or r["side_ask"] >= 0.85) and not (r["sport"] == "NCAAB" and r["market_cat"] == "total" and r["side"] == "yes") and "RSHYDS" not in (r.get("series") or "")),
        ("R11_combo_ask85_edge5pp_ncaabtot", lambda r: (r["side_ask"] is None or r["side_ask"] >= 0.85) and (r["edge"] is None or r["edge"] <= 0.05) and not (r["sport"] == "NCAAB" and r["market_cat"] == "total" and r["side"] == "yes")),
        ("R12_ask_ge_0.90_only", lambda r: (r["side_ask"] is not None and r["side_ask"] >= 0.90)),
        ("R13_ask_ge_0.92_only", lambda r: (r["side_ask"] is not None and r["side_ask"] >= 0.92)),
        ("R14_ask_ge_0.94_only", lambda r: (r["side_ask"] is not None and r["side_ask"] >= 0.94)),
    ]

    rule_results = []
    for rname, fn in rules:
        keep_idx = [i for i, r in enumerate(oos_rows) if fn(r)]
        drop_idx = [i for i, r in enumerate(oos_rows) if not fn(r)]
        kn = len(keep_idx)
        dn = len(drop_idx)
        kh = int(oos_y_hit[keep_idx].sum()) if kn else 0
        dh = int(oos_y_hit[drop_idx].sum()) if dn else 0
        dm = dn - dh
        hr_keep = kh / max(1, kn)
        mr_drop = dm / max(1, dn)
        pv = two_prop_z_pvalue(kh, kn, dh, dn) if dn >= 5 else 1.0
        rule_results.append((rname, kn, kn/base_n, hr_keep, dn, mr_drop, pv))

    # Benjamini-Hochberg FDR across all tested rules
    m_tests = len(rule_results)
    order = sorted(range(m_tests), key=lambda i: rule_results[i][6])
    bh_pass = [False] * m_tests
    max_k = -1
    for rank, idx in enumerate(order, 1):
        if rule_results[idx][6] <= 0.05 * rank / m_tests:
            max_k = rank
    if max_k > 0:
        for rank in range(1, max_k + 1):
            bh_pass[order[rank - 1]] = True

    print(f"{'Rule':<34} {'KeepN':>6} {'Keep%':>6} {'KeepHit%':>9} {'DropN':>6} {'DropMiss%':>10} {'p-val':>8} {'BH@.05':>7}")
    for i, (rname, kn, kpct, hr_k, dn, mr_d, pv) in enumerate(rule_results):
        print(f"{rname:<34} {kn:>6} {kpct:>5.1%} {hr_k:>8.2%} {dn:>6} {mr_d:>9.2%} {pv:>8.4f} {str(bh_pass[i]):>7}")
        ledger_entries.append({
            "recorded_pt": now_pt,
            "study": "gb219_leg_veto",
            "category": "hard_rule",
            "variant": rname,
            "oos_kept_n": kn,
            "oos_kept_pct": round(kpct, 4),
            "oos_kept_hit_rate": round(hr_k, 5),
            "oos_dropped_n": dn,
            "oos_dropped_miss_rate": round(mr_d, 5),
            "p_value": round(pv, 6),
            "bh_fdr_05": bh_pass[i],
        })

    # Inspect fitted coefficients of logreg_full_strong_reg on all pre-holdout data
    sc_all = StandardScaler()
    X_all_s = sc_all.fit_transform(X)
    lr_all = LogisticRegression(C=0.08, max_iter=500)
    lr_all.fit(X_all_s, y_hit)
    coefs = sorted(zip(FEAT_NAMES, lr_all.coef_[0]), key=lambda x: x[1])
    print("\n=== TOP LEARNED FEATURE WEIGHTS (P(hit), negative = higher miss risk) ===")
    for fn, w in coefs[:10]:
        print(f"  {fn:<22} {w:+.4f}  (MISS RISK)")
    print("  ...")
    for fn, w in coefs[-8:]:
        print(f"  {fn:<22} {w:+.4f}  (HIT BOOST)")

    # Write multiple-testing ledger
    with open(LEDGER_PATH, "w") as f:
        for e in ledger_entries:
            f.write(json.dumps(e) + "\n")
    print(f"\nLogged {len(ledger_entries)} tested variants to {LEDGER_PATH}")

if __name__ == "__main__":
    main()
