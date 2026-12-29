#!/usr/bin/env python3
"""XRES-037 analysis: L2-realism fill models, post-fill markouts, selective-fill bias,
adverse-selection haircut schedule, walk-forward folds, candidate gate.

Reads only the derived parquet panel written by build_panel.py (no SQLite access).
Writes new files only under research/freebuff_runs/xres037_work/.
"""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
WORK = ROOT / "research/freebuff_runs/xres037_work"
SIM_PATH = ROOT / "research/freebuff_runs/maker_fill_simulator.py"

spec = importlib.util.spec_from_file_location("mfs", SIM_PATH)
mfs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mfs)

B_BOOT = 2000
SEED = 20261225
DELTA = 0.05  # candidate threshold: model_p - mid >= 5c (pre-registered)
F1_END, F2_END = "2026-12-10", "2026-12-17"
BANDS = [("0-20", 0, 20), ("20-40", 20, 40), ("40-60", 40, 60), ("60-80", 60, 80), ("80-100", 80, 100)]
rng = np.random.default_rng(SEED)


def band_of(mid_c):
    out = np.full(len(mid_c), "NA", dtype=object)
    for name, lo, hi in BANDS:
        m = (mid_c >= lo) & (mid_c < hi) if hi < 100 else (mid_c >= lo) & (mid_c <= hi)
        out[m] = name
    return out


def fold_of(d):
    return np.where(d <= F1_END, "F1", np.where(d <= F2_END, "F2", "F3"))


def cluster_boot(codes, C, mats, stat_fn, B=B_BOOT):
    """mats: dict name -> per-row float array. stat_fn(dict of (B,) arrays) -> (B,) stat."""
    names = list(mats)
    C = int(np.max(codes)) + 1
    M = np.vstack([np.bincount(codes, weights=mats[k], minlength=C) for k in names]).T
    idx = rng.integers(0, C, size=(B, C))
    S = {k: M[:, j][idx].sum(1) for j, k in enumerate(names)}
    with np.errstate(divide="ignore", invalid="ignore"):
        return stat_fn(S)


def ci(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) < 20:
        return [None, None]
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def p_le0(draws):
    d = np.asarray(draws, float)
    d = d[np.isfinite(d)]
    if len(d) == 0:
        return None
    return float((np.sum(d <= 0) + 1) / (len(d) + 1))


def main():
    E = pd.read_parquet(WORK / "panel_entries.parquet")
    E["fold"] = fold_of(E["slate_et"].astype(str).to_numpy())
    bid = E["bid"].to_numpy(float)
    ask = E["ask"].to_numpy(float)
    mid = E["mid"].to_numpy(float)
    hit = E["hit"].to_numpy(float)
    fmin = E["fut_min_ask"].to_numpy(float)
    gid = E["gid"].astype(str).to_numpy()
    dte = E["slate_et"].astype(str).to_numpy()

    # ---- Fee-aware prices & fills ---------------------------------------
    fee = lambda p: mfs.kalshi_fee_ceil(p, mfs.FEE_MAKER_RATE)
    fee_t = lambda p: mfs.kalshi_fee_ceil(p, mfs.FEE_TAKER_RATE)
    L_B = bid
    L_1c = mfs.passive_limit(bid, ask, "bid1c")
    fill_A = np.ones(len(E), bool)  # naive paper: immediate fill at mid
    fill_B = fmin <= L_B + 1e-9  # touch-cross: ask trades down to our bid
    fill_1c = fmin <= L_1c + 1e-9
    fill_C = fmin <= L_B - 0.01 + 1e-9  # conservative: through our level by >=1c
    pnl_A = hit - mid - fee(mid)
    pnl_B = (hit - L_B - fee(L_B)) * fill_B
    pnl_1c = (hit - L_1c - fee(L_1c)) * fill_1c
    pnl_C = (hit - L_B - fee(L_B)) * fill_C
    E["band"] = band_of(mid * 100.0)
    E["lead_min"] = E["horizon_min"].astype(int)
    E["regime"] = "pregame"  # quote archive is pregame-only (pregame=True on all rows)

    # Markouts for fills (buyer perspective: mid_h - fill price)
    def mk(col):
        v = E[col].to_numpy(float)
        return v

    m5 = E["mid_5m"].to_numpy(float) - L_B
    m30 = E["mid_30m"].to_numpy(float) - L_B
    m60 = E["mid_60m"].to_numpy(float) - L_B
    settle = hit - L_B

    seg_keys = ["sport", "market_type", "band"]
    E["fill_B"] = fill_B.astype(int)
    E["fill_C"] = fill_C.astype(int)
    E["fill_1c"] = fill_1c.astype(int)
    E["pnl_A"] = pnl_A
    E["pnl_B"] = pnl_B
    E["pnl_C"] = pnl_C
    E["L_B"] = L_B
    E["L_1c"] = L_1c

    # ---- Coverage / fold table ------------------------------------------
    cov = (E.groupby(["fold"]).agg(entries=("ticker", "size"), dates=("slate_et", "nunique"),
                                   games=("gid", "nunique"), fills_B=("fill_B", "sum"),
                                   fills_C=("fill_C", "sum")).reset_index())
    cov_sm = (E.groupby(["sport", "market_type"]).agg(entries=("ticker", "size"),
                                                      dates=("slate_et", "nunique"),
                                                      games=("gid", "nunique")).reset_index())
    cov_h = E.groupby("lead_min").size().to_dict()

    # ---- Overall fill-model summary --------------------------------------
    def model_summary(mask, label):
        n = int(mask.sum())
        r = {"label": label, "n_entries": n}
        if n == 0:
            return r
        for nm, f, pnl in [("A_naive_mid", np.ones(len(E), bool), pnl_A),
                           ("B_touch_at_bid", fill_B, pnl_B),
                           ("B1c_touch_at_bid_plus1c", fill_1c, pnl_1c),
                           ("C_strict_through_1c", fill_C, pnl_C)]:
            mm = mask & f
            nf = int(mm.sum())
            r[nm] = {
                "fill_rate": float(nf / n),
                "n_fill": nf,
                "ev_cents_per_fill": float(100 * (pnl_A[mm].mean() if nm.startswith("A") else (pnl_B[mm].mean() if nm.startswith("B_") else (pnl_1c[mm].mean() if nm.startswith("B1c") else pnl_C[mm].mean())))) if nf else None,
            }
        ff = mask & fill_B
        fu = mask & ~fill_B
        r["selective_fill"] = {
            "y_filled_B": float(hit[ff].mean()) if ff.any() else None,
            "y_unfilled_B": float(hit[fu].mean()) if fu.any() else None,
            "y_all": float(hit[mask].mean()),
            "mid_all": float(mid[mask].mean()),
            "adverse_cents_B_hit_minus_mid": float(100 * ((hit[ff] - mid[ff]).mean() - (hit[mask] - mid[mask]).mean())) if ff.any() else None,
            "adverse_cents_B_hit_minus_L": float(100 * ((hit[ff] - L_B[ff]).mean() - (hit[mask] - L_B[mask]).mean())) if ff.any() else None,
            "fill_vs_unfilled_win_pp": float(100 * (hit[ff].mean() - hit[fu].mean())) if ff.any() and fu.any() else None,
        }
        r["markout_fill_B_cents"] = {
            "mid_5m_next_avail": float(100 * np.nanmean(m5[ff])) if ff.any() else None,
            "mid_30m_next_avail": float(100 * np.nanmean(m30[ff])) if ff.any() else None,
            "mid_60m_next_avail": float(100 * np.nanmean(m60[ff])) if ff.any() else None,
            "settle": float(100 * settle[ff].mean()) if ff.any() else None,
        }
        return r

    overall = model_summary(np.ones(len(E), bool), "ALL_entries_spread<=5c")
    by_seg = []
    for (s, m), g in E.groupby(["sport", "market_type"]):
        by_seg.append(model_summary(E.index.isin(g.index), f"{s}|{m}"))
    by_fold = [model_summary((E["fold"] == f).to_numpy(), f"fold_{f}") for f in ["F1", "F2", "F3"]]
    by_lead = [model_summary((E["lead_min"] == l).to_numpy(), f"lead_{l}m") for l in sorted(E["lead_min"].unique())]

    # ---- Haircut schedule (sport x market x band [x lead]) ----------------
    def haircut_cells(keys, B=B_BOOT):
        rows = []
        for gk, g in E.groupby(keys):
            idx = g.index.to_numpy()
            if len(idx) < 50:
                continue
            ff = fill_B[idx]
            fc = fill_C[idx]
            n = len(idx)
            if ff.sum() < 20:
                continue
            ctrl = {
                "A": pnl_A[idx],
                "B": pnl_B[idx],
                "C": pnl_C[idx],
                "fB": fill_B[idx].astype(float),
                "fC": fill_C[idx].astype(float),
                "one": np.ones(n),
                "hitmid": (hit[idx] - mid[idx]) * fill_B[idx],
                "hitmid_all": (hit[idx] - mid[idx]),
                "mid_L": (mid[idx] - L_B[idx]) * fill_B[idx],
                "h": hit[idx] * fill_B[idx],
                "hall": hit[idx],
            }
            pt_A = pnl_A[idx].mean()
            pt_B = pnl_B[idx].sum() / max(ff.sum(), 1)
            pt_C = pnl_C[idx].sum() / max(fc.sum(), 1) if fc.sum() > 0 else np.nan
            mo = {}
            for nm, arr in [("m5", m5), ("m30", m30), ("m60", m60)]:
                v = arr[idx]
                msk = ff & np.isfinite(v)
                mo[nm] = float(100 * v[msk].mean()) if msk.any() else None
            as_cents = 100 * ((hit[idx][ff] - mid[idx][ff]).mean() - (hit[idx] - mid[idx]).mean())
            pi_cents = 100 * (mid[idx][ff] - L_B[idx][ff]).mean()
            haircut_B = 100 * (pt_A - pt_B)
            haircut_C = 100 * (pt_A - pt_C) if np.isfinite(pt_C) else None
            mean_mid = mid[idx].mean()
            # cluster bootstrap of haircut_B (gid & date)
            cg, Cg = pd.factorize(gid[idx])
            cd, Cd = pd.factorize(dte[idx])

            def hb(S):
                return 100 * (S["A"] / S["one"] - S["B"] / np.maximum(S["fB"], 1e-9))

            ci_g = ci(cluster_boot(cg, Cg, {k: ctrl[k] for k in ["A", "B", "fB", "one"]}, hb, B))
            ci_d = ci(cluster_boot(cd, Cd, {k: ctrl[k] for k in ["A", "B", "fB", "one"]}, hb, B))
            rows.append({
                **dict(zip(keys, gk if isinstance(gk, tuple) else (gk,))),
                "n_entries": int(n),
                "n_games": int(len(set(gid[idx]))),
                "n_dates": int(len(set(dte[idx]))),
                "fill_rate_B": float(ff.mean()),
                "fill_rate_C": float(fc.mean()),
                "mean_mid_c": float(100 * mean_mid),
                "paper_EV_A_c": float(100 * pt_A),
                "realistic_EV_B_c": float(100 * pt_B),
                "realistic_EV_C_c": float(100 * pt_C) if np.isfinite(pt_C) else None,
                "haircut_B_c": float(haircut_B),
                "haircut_B_c_ci_gid": ci_g,
                "haircut_B_c_ci_date": ci_d,
                "haircut_B_pct_of_mid": float(100 * haircut_B / (100 * mean_mid)) if mean_mid > 0 else None,
                "haircut_C_c": float(haircut_C) if haircut_C is not None else None,
                "adverse_sel_B_c": float(as_cents),
                "spread_capture_B_c": float(pi_cents),
                "markout_B_c": mo,
                "y_fill_B": float(hit[idx][ff].mean()),
                "y_unfilled_B": float(hit[idx][~ff].mean()) if (~ff).any() else None,
            })
        return rows

    hc_coarse = haircut_cells(["sport", "market_type", "band"])
    hc_lead = haircut_cells(["sport", "market_type", "band", "lead_min"]) if True else []

    # ---- Walk-forward stability of haircut sign ---------------------------
    wf = {}
    for f in ["F1", "F2", "F3"]:
        sub = E[E["fold"] == f]
        if len(sub) < 200:
            continue
        wf[f] = {}
        E_save = E
        tmp = sub
        ids = tmp.index.to_numpy()
        ff = fill_B[ids]
        mu_A = pnl_A[ids].mean()
        mu_B = pnl_B[ids].sum() / max(ff.sum(), 1)
        wf[f] = {"n": int(len(ids)), "fill_rate_B": float(ff.mean()),
                 "paper_EV_A_c": float(100 * mu_A), "realistic_EV_B_c": float(100 * mu_B),
                 "haircut_B_c": float(100 * (mu_A - mu_B)),
                 "adverse_sel_B_c": float(100 * ((hit[ids][ff] - mid[ids][ff]).mean() - (hit[ids] - mid[ids]).mean())),
                 "dates": int(tmp["slate_et"].nunique())}

    # Sign-stability of segment haircut: F1-trained sign vs F2/F3 realized
    stab = []
    seg_fold = {}
    for f in ["F1", "F2", "F3"]:
        sub = E[E["fold"] == f]
        for (s, m, b), g in sub.groupby(["sport", "market_type", "band"]):
            idx = g.index.to_numpy()
            ff = fill_B[idx]
            if len(idx) < 100 or ff.sum() < 20:
                continue
            seg_fold[(f, s, m, b)] = 100 * (pnl_A[idx].mean() - pnl_B[idx].sum() / ff.sum())
    for f_train, f_test in [("F1", "F2"), ("F1", "F3"), ("F2", "F3")]:
        pairs = [(k, v, seg_fold[(f_test,) + k[1:]]) for k, v in seg_fold.items()
                 if k[0] == f_train and (f_test,) + k[1:] in seg_fold]
        if pairs:
            agree = sum(1 for _, a, b in pairs if np.sign(a) == np.sign(b))
            stab.append({"train": f_train, "test": f_test, "n_cells": len(pairs),
                         "sign_agree": int(agree),
                         "corr": float(np.corrcoef([a for _, a, _ in pairs], [b for _, _, b in pairs])[0, 1]) if len(pairs) > 2 else None})

    # ---- Candidate gate: model_p - mid >= DELTA, buy side at L (fills B/C) ----
    cand_mask = (E["model_p"].notna() & ((E["model_p"] - E["mid"]) >= DELTA)).to_numpy()
    cand_rows = []
    for (s, m), g in E[cand_mask].groupby(["sport", "market_type"]):
        idx = g.index.to_numpy()
        for model, fm, pc in [("B_touch_at_bid", fill_B, pnl_B), ("C_strict_through_1c", fill_C, pnl_C)]:
            ii = idx[fm[idx]]
            if len(ii) < 30:
                continue
            c_pnl = pc[ii]
            # B1_market_close: buy same side at last pre-tip ask, taker fee
            ac = E["ask_close"].to_numpy(float)[ii]
            b1 = hit[ii] - ac - fee_t(ac)
            km = pnl_A[ii]  # Kalshi mid paper EV on same entries
            cand_rows.append({
                "sport": s, "market_type": m, "model": model, "n_fills": int(len(ii)),
                "fold_counts": {f: int((E["fold"].to_numpy()[ii] == f).sum()) for f in ["F1", "F2", "F3"]},
                "cand_EV_c_all": float(100 * c_pnl.mean()),
                "B1_close_EV_c_all": float(100 * b1.mean()),
                "kalshi_mid_EV_c_all": float(100 * km.mean()),
                "_ii": ii,
                "_pnl": c_pnl,
                "_b1": b1,
                "_km": km,
                "_g": gid[ii],
                "_d": dte[ii],
                "_f": E["fold"].to_numpy()[ii],
            })
    gate_rows = []
    for r in cand_rows:
        oos = np.isin(r["_f"], ["F2", "F3"])
        if oos.sum() < 30:
            r["_skip"] = True
            continue
        g_codes, gC_ = pd.factorize(r["_g"][oos])
        d_codes, dC_ = pd.factorize(r["_d"][oos])
        cp, b1, km = r["_pnl"][oos], r["_b1"][oos], r["_km"][oos]
        diff_b1 = cp - b1
        diff_km = cp - km

        def mean_of(S):
            return S["x"] / np.maximum(S["n"], 1e-9)

        out = {"sport": r["sport"], "market_type": r["market_type"], "model": r["model"],
               "n_oos_fills": int(oos.sum()),
               "n_oos_games": int(len(set(r["_g"][oos]))),
               "n_oos_dates": int(len(set(r["_d"][oos]))),
               "cand_oos_EV_c": float(100 * cp.mean()),
               "B1_close_oos_EV_c": float(100 * b1.mean()),
               "kalshi_mid_oos_EV_c": float(100 * km.mean()),
               "diff_vs_B1_c": float(100 * diff_b1.mean()),
               "diff_vs_mid_c": float(100 * diff_km.mean())}
        # cluster bootstrap for diff means
        for label, dv in [("b1", diff_b1), ("mid", diff_km)]:
            for cl_name, codes, Cn in [("gid", g_codes, gC_), ("date", d_codes, dC_)]:
                draws = cluster_boot(codes, Cn, {"x": dv, "n": np.ones(len(dv))},
                                     lambda S: S["x"] / np.maximum(S["n"], 1e-9), B=B_BOOT)
                out[f"diff_vs_{label}_ci_{cl_name}"] = [100 * v if v is not None else None for v in ci(draws)]
                out[f"p_diff_vs_{label}_{cl_name}"] = p_le0(draws)
        # absolute OOS EV cluster CI (isolated RNG state so main stream is unchanged)
        state = rng.bit_generator.state
        for cl_name, codes, Cn in [("gid", g_codes, gC_), ("date", d_codes, dC_)]:
            draws = cluster_boot(codes, Cn, {"x": cp, "n": np.ones(len(cp))},
                                 lambda S: S["x"] / np.maximum(S["n"], 1e-9), B=B_BOOT)
            out[f"cand_oos_EV_ci_{cl_name}"] = [100 * v if v is not None else None for v in ci(draws)]
        rng.bit_generator.state = state
        for fname in ["F1", "F2", "F3"]:
            fm = r["_f"] == fname
            out[f"{fname}_EV_c"] = float(100 * r["_pnl"][fm].mean()) if fm.any() else None
        gate_rows.append(out)

    # BH across all candidate cells x both benchmarks x both clusterings (conservative: use max p)
    def bh(pvals):
        p = np.asarray(pvals, float)
        q = np.full(len(p), np.nan)
        ok = np.isfinite(p)
        m = ok.sum()
        if m == 0:
            return q
        order = np.argsort(p[ok])
        ps = p[ok][order]
        qq = ps * m / np.arange(1, m + 1)
        qq = np.minimum.accumulate(qq[::-1])[::-1]
        tmp = np.empty(m)
        tmp[order] = np.minimum(qq, 1.0)
        q[ok] = tmp
        return q

    if gate_rows:
        pvals = [max(g.get("p_diff_vs_b1_gid") or 1.0, g.get("p_diff_vs_b1_date") or 1.0) for g in gate_rows]
        pvals_mid = [max(g.get("p_diff_vs_mid_gid") or 1.0, g.get("p_diff_vs_mid_date") or 1.0) for g in gate_rows]
        q_b1 = bh(pvals)
        q_mid = bh(pvals_mid)
        for g, a, b in zip(gate_rows, q_b1, q_mid):
            g["bh_q_vs_b1_max_clustering"] = float(a)
            g["bh_q_vs_mid_max_clustering"] = float(b)
            beats_b1 = (g["diff_vs_B1_c"] > 0 and g["diff_vs_b1_ci_gid"][0] is not None and
                        g["diff_vs_b1_ci_gid"][0] > 0 and g["diff_vs_b1_ci_date"][0] is not None and
                        g["diff_vs_b1_ci_date"][0] > 0 and a <= 0.05)
            beats_mid = (g["diff_vs_mid_c"] > 0 and g["diff_vs_mid_ci_gid"][0] is not None and
                         g["diff_vs_mid_ci_gid"][0] > 0 and g["diff_vs_mid_ci_date"][0] is not None and
                         g["diff_vs_mid_ci_date"][0] > 0 and b <= 0.05)
            g["passes_both_gate"] = bool(beats_b1 and beats_mid)
            abs_ok = (g["cand_oos_EV_c"] > 0 and g["cand_oos_EV_ci_gid"][0] is not None and
                      g["cand_oos_EV_ci_gid"][0] > 0 and g["cand_oos_EV_ci_date"][0] is not None and
                      g["cand_oos_EV_ci_date"][0] > 0)
            stable = (g.get("F2_EV_c") or 0) > 0 and (g.get("F3_EV_c") or 0) > 0
            g["literal_pass"] = bool(g["passes_both_gate"])
            g["abs_EV_ci_pos"] = bool(abs_ok)
            g["sign_stable_F2_F3"] = bool(stable)
            g["strict_pass"] = bool(g["passes_both_gate"] and abs_ok and stable)
            g["n_oos_fills_ok"] = g["n_oos_fills"] >= 100

    any_pass = any(g.get("strict_pass") and g.get("n_oos_fills_ok") for g in gate_rows)
    verdict = "EDGE / DEPLOYABLE FIX" if any_pass else "NO EDGE"

    # ---- Save tables and JSON -------------------------------------------
    pd.DataFrame(hc_coarse).to_csv(WORK / "haircut_coarse_sport_market_band.csv", index=False)
    pd.DataFrame(hc_lead).to_csv(WORK / "haircut_sport_market_band_lead.csv", index=False)
    pd.DataFrame([{k: v for k, v in g.items()} for g in gate_rows]).to_csv(
        WORK / "candidate_gate_oos.csv", index=False)
    out = {
        "study": "XRES-037",
        "verdict": verdict,
        "gate_rule": "EDGE only if beats B1_market_close AND Kalshi mid OOS (F2+F3) with game & ET-date clustered 95% CI > 0 and BH q<=0.05, plus absolute OOS EV CI > 0 and F2 & F3 positive; else NO EDGE",
        "delta_candidate_c": DELTA * 100,
        "bootstrap_B": B_BOOT,
        "folds": {"F1": f"<= {F1_END}", "F2": f"{F1_END}< d <= {F2_END}", "F3": f"> {F2_END}"},
        "coverage_by_fold": cov.to_dict(orient="records"),
        "coverage_by_sport_market": cov_sm.to_dict(orient="records"),
        "entries_by_lead_min": {int(k): int(v) for k, v in cov_h.items()},
        "fill_models_overall": overall,
        "fill_models_by_sport_market": by_seg,
        "fill_models_by_fold": by_fold,
        "fill_models_by_lead": by_lead,
        "haircut_schedule_sport_market_band": hc_coarse,
        "haircut_schedule_sport_market_band_lead": hc_lead,
        "walk_forward_folds": wf,
        "haircut_sign_stability": stab,
        "candidate_gate_cells": gate_rows,
        "candidate_gate_n_cells": len(gate_rows),
        "candidate_skipped_small_oos": int(sum(1 for r in cand_rows if r.get("_skip"))),
    }
    (WORK / "analysis_summary.json").write_text(json.dumps(out, indent=1, default=float))
    print(json.dumps({"verdict": verdict, "n_entries": len(E), "overall": overall}, default=float)[:3000])
    print("coverage_by_fold", cov.to_dict(orient="records"))
    print("walk_forward", wf)
    print("stab", stab)
    print("gate cells", len(gate_rows), "passes_any", any_pass)


if __name__ == "__main__":
    main()
