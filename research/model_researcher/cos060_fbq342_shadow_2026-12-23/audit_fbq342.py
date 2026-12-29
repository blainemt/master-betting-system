#!/usr/bin/env python3
"""CoS-060 / MR-71: forensic audit + clean zero-refit real-Kalshi-ask shadow
validation of FBQ-342 (continuous hierarchical EB shrinkage of the
ask-absorption beta haircut), commit 9515b9cee.

Research only. Inputs opened read-only:
  - research/freebuff_runs/fbq342_* (script/json), fs_parlay_legs.parquet,
    fs_parlay_forward_legs.parquet
  - research/forward_tracker/log.jsonl, results.jsonl
No SQLite opened. No live daemons/DBs/engine files touched. 0 live wiring.
Writes only into this directory.
"""
from __future__ import annotations

import gc
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
FR = ROOT / "research/freebuff_runs"
OUT = ROOT / "research/model_researcher/cos060_fbq342_shadow_2026-12-23"
sys.path.insert(0, str(FR))
sys.path.insert(0, str(ROOT / "research/model_researcher/cos059_and_specialist_reviews_2026-12-23"))

SEED = 20261223
B = 2000
LAMBDAS = [0.0, 0.25, 0.5, 0.75, 1.0]


def fee_ceil(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return np.ceil(np.round(7.0 * a * (1.0 - a), 6) - 1e-9) / 100.0


def fee_cont(a):
    a = np.clip(np.asarray(a, float), 0.0, 1.0)
    return 0.07 * a * (1.0 - a)


def brier(y, p):
    return (np.asarray(p, float) - np.asarray(y, float)) ** 2


def ll(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def ece(y, p, bins=10):
    y = np.asarray(y, float); p = np.asarray(p, float)
    if len(y) == 0:
        return None
    idx = np.minimum((p * bins).astype(int), bins - 1)
    e = 0.0
    for b in range(bins):
        m = idx == b
        if m.any():
            e += m.mean() * abs(p[m].mean() - y[m].mean())
    return float(e)


# ---------------------------------------------------------------------------
# Part 1: forensic audit of FBQ-342
# ---------------------------------------------------------------------------
def forensic():
    import fbq342_hierarchical_eb_shrinkage_ask_absorption_beta_haircut as F
    j = json.load(open(FR / "fbq342_hierarchical_eb_shrinkage_ask_absorption_beta_haircut.json"))
    src = (FR / "fbq342_hierarchical_eb_shrinkage_ask_absorption_beta_haircut.py").read_text()
    out = {}

    # (a) ask == fair proxies
    d = pd.read_parquet(FR / "fs_parlay_legs.parquet",
                        columns=["sport", "season", "ask", "fair", "price_source"])
    d["eq"] = np.abs(d.ask - d.fair) < 1e-9
    out["historical_ask_eq_fair"] = {
        f"{s}|{ps}|{se}": dict(n=int(len(g)), share_ask_eq_fair=round(float(g["eq"].mean()), 4),
                               mean_ask_minus_fair=round(float((g.ask - g.fair).mean()), 4))
        for (s, ps, se), g in d.groupby(["sport", "season", "price_source"])}
    f = pd.read_parquet(FR / "fs_parlay_forward_legs.parquet",
                        columns=["sport", "season", "ask", "fair", "date"])
    f["eq"] = np.abs(f.ask - f.fair) < 1e-9
    f = f[(f.date.astype(str).str[:10] >= "2026-12-01")]
    out["forward_F3_ask_eq_fair"] = {
        f"{s}|{se}": dict(n=int(len(g)), share_ask_eq_fair=round(float(g["eq"].mean()), 4))
        for (s, se), g in f.groupby(["sport", "season"])}
    del d, f; gc.collect()

    # (b) X_fwd indexing
    out["X_fwd_check"] = dict(
        f3_call_passes_Xte_fwd=('forward_meta=meta_fwd, Xte_fwd=X_fwd' in src),
        f3_branch_uses_Xte_fwd=("Xte = Xte_fwd[idx_te]" in src),
        note="FBQ-342 passes X_fwd into run_group_fold for F3 (the FBQ-316 line-570 bug is not present).")

    # (c) lookahead checks: recompute F3 maps and compare
    X_full, X_common, meta, fcols, sm, mm = F.load_historical()
    del X_full, X_common; gc.collect()
    hist_df = pd.DataFrame({"sport": meta["sport"], "date": meta["date"], "cell": meta["cell"],
                            "e": meta["p_prior"] - meta["fair"], "m": meta["ask"] - meta["fair"],
                            "y": meta["y"]})
    valid = (np.isfinite(hist_df["e"]) & np.isfinite(hist_df["m"])).to_numpy()
    hist_df = hist_df[valid].reset_index(drop=True)
    repro = {}
    maps = {}
    for g, sl in [("NBA", ["NBA"]), ("NHL", ["NHL"]), ("POOLED", ["NBA", "NHL"])]:
        mask = (hist_df["sport"].isin(sl)).to_numpy()
        eb_beta, _, _, _, _ = F.build_eb_maps(hist_df, mask, "beta")
        ref = j["f3_forward_reduced"][g + "|F3"]["beta_cells_eb_train"]
        keys = sorted(set(ref) & set(eb_beta))
        repro[g] = dict(n_cells=len(eb_beta), n_ref=len(ref),
                        max_abs_diff=float(max(abs(ref[k] - eb_beta[k]) for k in keys)))
        maps[g] = eb_beta
    out["f3_eb_map_reproduction"] = repro
    out["hist_max_date"] = str(meta["date"].max())
    out["beta_sign_by_sport_F3_pooled"] = {}
    for c, v in maps["POOLED"].items():
        sp = c.split("|")[0]
        out["beta_sign_by_sport_F3_pooled"].setdefault(sp, []).append(round(v, 4))
    out["beta_sign_by_sport_F3_pooled"] = {
        sp: dict(n=len(v), n_negative=int(sum(x < 0 for x in v)), min=min(v), max=max(v))
        for sp, v in out["beta_sign_by_sport_F3_pooled"].items()}

    # lambda selection & deployable cells
    lam = {}
    for k, v in list(j["folds"].items()) + list(j["f3_forward_reduced"].items()):
        lam[k] = v["lambda_sel"]
    out["lambda_selected"] = lam
    out["gates"] = j["gates"]
    out["multiplicity"] = j["multiplicity"]

    # duplicate score tests across ask_mode (score does not depend on ask)
    tests = j["tests"]
    sd = [t for t in tests if t["kind"] == "score_delta"]
    keyf = lambda t: (t["group"], t["fold"], t["calibrator"], t["metric"], t["cluster"])
    hist = {keyf(t): t["estimate"] for t in sd if t["ask_mode"] == "historical"}
    stre = {keyf(t): t["estimate"] for t in sd if t["ask_mode"] == "stress"}
    dup = sum(1 for k in hist if k in stre and hist[k] == stre[k])
    out["score_tests_duplicated_across_ask_mode"] = dict(n_hist=len(hist), n_identical=dup)

    # deployable cell detail: NFL temperature
    nfl = {}
    for r in j["roi"]:
        if r["group"] == "NFL" and r["calibrator"] == "temperature" and r["fee_schedule"] == "taker":
            nfl[f"{r['fold']}|{r['ask_mode']}|{r['strategy']}"] = dict(roi=r["roi"], n=r["selected_n"],
                                                                        lam=r["lambda_used"])
    out["nfl_temperature_taker_roi"] = nfl
    dep = j["gates"]["deployable_fix_cells"]
    holm_dep = []
    for t in tests:
        if t["kind"] == "score_delta" and t["group"] == "NFL" and t["calibrator"] == "temperature":
            holm_dep.append(dict(fold=t["fold"], metric=t["metric"], cluster=t["cluster"],
                                 est=t["estimate"], bh_q=t.get("bh_q"), holm_p=t.get("holm_p")))
    out["nfl_temperature_score_tests"] = holm_dep
    out["deployable_cells"] = [dict(group=c["group"], calibrator=c["calibrator"], ask_mode=c["ask_mode"]) for c in dep]

    # bias_EB usage
    out["bias_eb_used_in_haircut"] = src.count('bias_eb') > 3
    out["bias_eb_occurrences"] = [l.strip() for l in src.splitlines() if "bias_eb" in l]

    # depends on M2?
    out["m2_dependence"] = dict(
        p_model_source="res['p']['m2_monotonic_lgbm'][calibrator]  (eval_combo)",
        lambda_tuned_on="M2 predictions on cal split",
        beta_maps_depend_on_m2=False,
        note="beta_EB maps come from p_prior (FBQ-220 rolling prior) vs fair/ask and are M2-independent; "
             "but every FBQ-342 p_model, lambda and gate is evaluated on FBQ-316 M2 outputs.")
    # F3 forward banding uses f_p_model instead of the prior
    out["f3_cell_banding_uses_f_p_model"] = 'pp = pd.to_numeric(f["f_p_model"]' in src
    del meta, hist_df; gc.collect()
    return out, maps, F


# ---------------------------------------------------------------------------
# Part 2: real-ask shadow
# ---------------------------------------------------------------------------
def family_of(sport, market):
    s = str(sport).upper(); m = str(market).lower()
    if s == "NBA":
        return {"player_points": "PTS", "player_rebounds": "REB", "player_assists": "AST",
                "player_threes": "3PM"}.get(m, "Other")
    if s == "NHL":
        if m in ("player_shots_on_goal",):
            return "SOG"
        if m in ("player_points", "player_goals", "player_assists"):
            return "Goals/Points"
        return "Other"
    return "Other"


def band_of(p):
    p = np.asarray(p, float)
    return np.select([p < 0.20, p < 0.50, p < 0.80], ["<0.20", "0.20-0.50", "0.50-0.80"], default=">=0.80")


def boot_weights(codes, C, rng):
    return rng.multinomial(C, np.full(C, 1.0 / C), size=B).astype(np.float64)


def ci_mean(v, codes, C, W):
    s = np.bincount(codes, weights=v, minlength=C)
    n = np.bincount(codes, minlength=C).astype(float)
    bs = (W @ s) / np.maximum(W @ n, 1e-12)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p_two = min(1.0, 2.0 * min((np.sum(bs <= 0) + 1) / (B + 1), (np.sum(bs >= 0) + 1) / (B + 1)))
    return float(lo), float(hi), float(p_two)


def roi_of(net, stake):
    return float(net.sum() / stake.sum()) if stake.sum() > 0 else None


def ci_roi(net, stake, codes, C, W):
    if stake.sum() <= 0:
        return None, None, None
    bn = W @ np.bincount(codes, weights=net, minlength=C)
    bd = W @ np.bincount(codes, weights=stake, minlength=C)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = np.where(bd > 1e-12, bn / bd, np.nan)
    r = r[np.isfinite(r)]
    if len(r) == 0:
        return None, None, None
    lo, hi = np.percentile(r, [2.5, 97.5])
    p_le0 = float((np.sum(r <= 0) + 1) / (len(r) + 1))
    return float(lo), float(hi), p_le0


def ci_roi_diff(n1, s1, n2, s2, codes, C, W):
    if s1.sum() <= 0 or s2.sum() <= 0:
        return None, None, None
    a = W @ np.bincount(codes, weights=n1, minlength=C); b = W @ np.bincount(codes, weights=s1, minlength=C)
    c = W @ np.bincount(codes, weights=n2, minlength=C); d = W @ np.bincount(codes, weights=s2, minlength=C)
    with np.errstate(invalid="ignore", divide="ignore"):
        r = np.where((b > 1e-12) & (d > 1e-12), a / b - c / d, np.nan)
    r = r[np.isfinite(r)]
    if len(r) == 0:
        return None, None, None
    lo, hi = np.percentile(r, [2.5, 97.5])
    p_two = min(1.0, 2.0 * min((np.sum(r <= 0) + 1) / (len(r) + 1), (np.sum(r >= 0) + 1) / (len(r) + 1)))
    return float(lo), float(hi), float(p_two)


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    if n == 0:
        return [], []
    order = np.argsort(p)
    bh = np.minimum.accumulate((p[order] * n / np.arange(1, n + 1))[::-1])[::-1]
    holm = np.maximum.accumulate(p[order] * (n - np.arange(n)))
    q = np.empty(n); h = np.empty(n)
    for rank, pos in enumerate(order):
        q[pos] = min(1.0, bh[rank]); h[pos] = min(1.0, holm[rank])
    return q.tolist(), h.tolist()


def haircut(p, fair, beta, lam):
    b = np.where(np.isfinite(beta), beta, 0.0)
    return np.clip(p - lam * b * np.maximum(0.0, p - fair), 1e-6, 1 - 1e-6)


def main():
    results = dict(study="CoS-060 FBQ-342 shadow audit", seed=SEED, B=B,
                   fee="taker ceil(7*ask*(1-ask))/100 cents; continuous 0.07*ask*(1-ask) alongside")
    print("forensic...", flush=True)
    fo, maps, F = forensic()
    results["forensic"] = fo

    from ft_load import load_ft
    m, audit = load_ft()
    results["forward_tracker_audit"] = audit
    m = m[m["model_p"].notna() & m["cal_p"].notna()].reset_index(drop=True)
    n = len(m)
    y = m["y"].to_numpy(float)
    ask = m["ask"].to_numpy(float)
    mid = m["mid"].to_numpy(float)
    mp = m["model_p"].to_numpy(float)
    cp = m["cal_p"].to_numpy(float)
    sport = m["sport"].to_numpy()
    fam = np.array([family_of(s, k) for s, k in zip(sport, m["market"])], dtype=object)
    pooled_map = maps["POOLED"]

    def beta_for(pband_src):
        cells = [f"{s}|{fa}|{sd}|{b}" for s, fa, sd, b in zip(sport, fam, m["side"], band_of(pband_src))]
        beta = np.array([pooled_map.get(c, np.nan) for c in cells], float)
        return cells, beta

    # primary banding: raw model_p (FBQ-342 F3 banded forward rows by f_p_model)
    cells_m, beta_m = beta_for(mp)
    cells_c, beta_c = beta_for(cp)
    cover = {}
    for sp in sorted(set(sport)):
        msk = sport == sp
        cover[sp] = dict(n=int(msk.sum()), share_cell_mapped_modelp_band=round(float(np.isfinite(beta_m[msk]).mean()), 4),
                         share_beta_negative=round(float((beta_m[msk] < 0).mean()), 4),
                         mean_beta=round(float(np.nanmean(beta_m[msk])), 4) if np.isfinite(beta_m[msk]).any() else None)
    results["cell_coverage_dec3_22"] = cover
    results["unmapped_cells"] = sorted(set(c for c, b in zip(cells_m, beta_m) if not np.isfinite(b)))

    # clusters
    dcode, duniq = pd.factorize(m["date"].astype(str), sort=True)
    gcode, guniq = pd.factorize(m["gid"].astype(str), sort=True)
    Cd, Cg = len(duniq), len(guniq)
    rng = np.random.default_rng(SEED)
    Wd = boot_weights(dcode, Cd, rng)
    Wg = boot_weights(gcode, Cg, rng)
    results["n_rows"] = n; results["n_dates"] = Cd; results["n_games"] = Cg

    # lambda variants (zero-refit, pre-Dec-3 choices from FBQ-342 JSON)
    lam_f3 = fo["lambda_selected"]
    variants = {}
    # V1: FBQ-342's own F3 (Dec-2026) zero-refit lambda, per sport, for each calibrator
    for cal in ["temperature", "beta"]:
        lam_row = np.array([lam_f3.get(f"{s}|F3", {}).get(cal, lam_f3["POOLED|F3"][cal]) for s in sport], float)
        variants[f"F3lambda_{cal}"] = lam_row
    # V2: lambda from last walk-forward fold F2 (temperature), per sport where available else pooled
    lam_row = np.array([lam_f3.get(f"{s}|F2", {}).get("temperature", lam_f3["POOLED|F2"]["temperature"]) for s in sport], float)
    variants["F2lambda_temperature"] = lam_row
    # V3: full haircut lambda=1 (mechanism upper bound)
    variants["lambda1"] = np.ones(n)
    results["lambda_variants_desc"] = {
        "F3lambda_temperature": "FBQ-342 F3 zero-refit lambda for temperature calibrator (per sport group)",
        "F3lambda_beta": "FBQ-342 F3 zero-refit lambda for beta calibrator (per sport group)",
        "F2lambda_temperature": "FBQ-342 F2 lambda for temperature calibrator (NBA 1.0, NHL 0.0)",
        "lambda1": "lambda=1 full EB haircut regardless of tuning"}
    results["lambda_variant_values_by_sport"] = {
        k: {sp: float(v[sport == sp][0]) for sp in sorted(set(sport))} for k, v in variants.items()}

    preds = {"raw_model_p": mp, "live_cal_p": cp, "ask": ask, "mid": mid}
    for base, p0, beta in [("raw_model_p", mp, beta_m), ("live_cal_p", cp, beta_c)]:
        for vk, lam_row in variants.items():
            b = np.where(np.isfinite(beta), beta, 0.0)
            preds[f"EB_{base}|{vk}|fair=mid"] = np.clip(p0 - lam_row * b * np.maximum(0.0, p0 - mid), 1e-6, 1 - 1e-6)
            preds[f"EB_{base}|{vk}|fair=ask"] = np.clip(p0 - lam_row * b * np.maximum(0.0, p0 - ask), 1e-6, 1 - 1e-6)

    # rolling-date causal lambda sensitivity (lambda chosen on strictly earlier Dec dates)
    dates_sorted = list(duniq)
    roll = {}
    for base, p0, beta in [("raw_model_p", mp, beta_m), ("live_cal_p", cp, beta_c)]:
        padj = p0.copy()
        chosen = {}
        b = np.where(np.isfinite(beta), beta, 0.0)
        cost = ask + fee_ceil(ask)
        for i, dt in enumerate(dates_sorted):
            if i < 3:
                chosen[str(dt)] = 0.0
                continue
            prior = np.isin(m["date"].astype(str).to_numpy(), dates_sorted[:i])
            best = (-1e9, 0.0)
            for lam in LAMBDAS:
                pa = np.clip(p0 - lam * b * np.maximum(0.0, p0 - mid), 1e-6, 1 - 1e-6)
                sel = prior & (pa > cost)
                if sel.sum() == 0:
                    continue
                r = (y[sel] - cost[sel]).sum() / cost[sel].sum()
                if r > best[0] + 1e-15:
                    best = (r, lam)
            chosen[str(dt)] = best[1]
            cur = m["date"].astype(str).to_numpy() == dt
            padj[cur] = np.clip(p0[cur] - best[1] * b[cur] * np.maximum(0.0, p0[cur] - mid[cur]), 1e-6, 1 - 1e-6)
        preds[f"EB_{base}|rolling_causal_lambda|fair=mid"] = padj
        roll[base] = chosen
    results["rolling_causal_lambda_by_date"] = roll

    # ---------------- evaluation ----------------
    price_band = np.select([ask < 0.35, ask < 0.50, ask < 0.60, ask < 0.70, ask < 0.80],
                           ["<0.35", "0.35-0.50", "0.50-0.60", "0.60-0.70", "0.70-0.80"], default=">=0.80")
    slices = {"ALL": np.ones(n, bool)}
    for sp in sorted(set(sport)):
        slices[f"sport={sp}"] = sport == sp
    slices["sport=NBA+NHL"] = np.isin(sport, ["NBA", "NHL"])
    for sp in ["NBA", "NHL"]:
        for mk in sorted(set(m["market"][sport == sp])):
            slices[f"sport={sp}|market={mk}"] = (sport == sp) & (m["market"].to_numpy() == mk)
    for pb in sorted(set(price_band)):
        slices[f"ask_band={pb}"] = price_band == pb
    for sd in ["YES", "NO"]:
        slices[f"side={sd}"] = m["side"].to_numpy() == sd

    fee_c = fee_ceil(ask); fee_k = fee_cont(ask)
    cost_c = ask + fee_c; cost_k = ask + fee_k

    score_rows = []
    roi_rows = []
    tests = []
    base_of = lambda k: "raw_model_p" if "raw_model_p" in k else ("live_cal_p" if "live_cal_p" in k else None)

    for sname, smask in slices.items():
        if smask.sum() == 0:
            continue
        idx = np.where(smask)[0]
        # local clusters
        ldc, ldu = pd.factorize(pd.Series(dcode[idx]), sort=True)
        lgc, lgu = pd.factorize(pd.Series(gcode[idx]), sort=True)
        Cdl, Cgl = len(ldu), len(lgu)
        rs = np.random.default_rng(SEED + 17 * (list(slices).index(sname) + 1))
        Wd = boot_weights(ldc, Cdl, rs)
        Wg = boot_weights(lgc, Cgl, rs)
        for pname, p in preds.items():
            row = dict(slice=sname, predictor=pname, n=int(len(idx)),
                       brier=float(brier(y[idx], p[idx]).mean()), log_loss=float(ll(y[idx], p[idx]).mean()),
                       ece=ece(y[idx], p[idx]), mean_p=float(p[idx].mean()), hit=float(y[idx].mean()))
            b0 = base_of(pname) if pname.startswith("EB_") else None
            if b0:
                pb_ = preds[b0]
                for met, fn in [("brier", brier), ("log_loss", ll)]:
                    dv = fn(y[idx], p[idx]) - fn(y[idx], pb_[idx])
                    row[f"delta_{met}_vs_{b0}"] = float(dv.mean())
                    for cl, codes, C, W in [("game", lgc, Cgl, Wg), ("date", ldc, Cdl, Wd)]:
                        lo, hi, pv = ci_mean(dv, codes, C, W)
                        row[f"delta_{met}_vs_{b0}_{cl}_ci"] = [lo, hi]
                        if sname in ("ALL", "sport=NBA", "sport=NHL", "sport=NBA+NHL", "sport=NCAAB"):
                            tests.append(dict(kind=f"score_{met}", slice=sname, predictor=pname, cluster=cl,
                                              estimate=float(dv.mean()), ci=[lo, hi], p=pv))
                row[f"delta_ece_vs_{b0}"] = (row["ece"] - ece(y[idx], pb_[idx])) if row["ece"] is not None else None
                row["share_changed_vs_base"] = float((np.abs(p[idx] - pb_[idx]) > 1e-12).mean())
                row["share_p_increased"] = float((p[idx] > pb_[idx] + 1e-12).mean())
            # market deltas vs mid for baselines
            if pname in ("raw_model_p", "live_cal_p"):
                for met, fn in [("brier", brier), ("log_loss", ll)]:
                    dv = fn(y[idx], p[idx]) - fn(y[idx], mid[idx])
                    row[f"delta_{met}_vs_mid"] = float(dv.mean())
                    for cl, codes, C, W in [("game", lgc, Cgl, Wg), ("date", ldc, Cdl, Wd)]:
                        lo, hi, pv = ci_mean(dv, codes, C, W)
                        row[f"delta_{met}_vs_mid_{cl}_ci"] = [lo, hi]
            score_rows.append(row)

            # ROI: trade when p > ask + fee (ceil fee selection is primary)
            for fname, cost in [("ceil", cost_c), ("cont", cost_k)]:
                sel = p[idx] > cost[idx]
                net = np.where(sel, y[idx] - cost[idx], 0.0)
                stk = np.where(sel, cost[idx], 0.0)
                rr = dict(slice=sname, predictor=pname, fee=fname, n_sel=int(sel.sum()),
                          n_games_sel=int(len(np.unique(lgc[sel]))) if sel.any() else 0,
                          n_dates_sel=int(len(np.unique(ldc[sel]))) if sel.any() else 0,
                          roi=roi_of(net, stk), hit_sel=float(y[idx][sel].mean()) if sel.any() else None,
                          mean_ask_sel=float(ask[idx][sel].mean()) if sel.any() else None,
                          pnl_per_contract=float(net.sum() / sel.sum()) if sel.any() else None)
                if sel.any():
                    for cl, codes, C, W in [("game", lgc, Cgl, Wg), ("date", ldc, Cdl, Wd)]:
                        lo, hi, pv = ci_roi(net, stk, codes, C, W)
                        rr[f"{cl}_ci"] = [lo, hi]
                        if fname == "ceil" and sname in ("ALL", "sport=NBA", "sport=NHL", "sport=NBA+NHL"):
                            tests.append(dict(kind="roi_abs", slice=sname, predictor=pname, cluster=cl,
                                              estimate=rr["roi"], ci=[lo, hi], p=pv))
                if b0:
                    pb_ = preds[b0]
                    sel0 = pb_[idx] > cost[idx]
                    net0 = np.where(sel0, y[idx] - cost[idx], 0.0)
                    stk0 = np.where(sel0, cost[idx], 0.0)
                    rr["base_n_sel"] = int(sel0.sum()); rr["base_roi"] = roi_of(net0, stk0)
                    rr["n_removed"] = int((sel0 & ~sel).sum()); rr["n_added"] = int((sel & ~sel0).sum())
                    if sel.any() and sel0.any():
                        rr["roi_diff_vs_base"] = rr["roi"] - rr["base_roi"]
                        for cl, codes, C, W in [("game", lgc, Cgl, Wg), ("date", ldc, Cdl, Wd)]:
                            lo, hi, pv = ci_roi_diff(net, stk, net0, stk0, codes, C, W)
                            rr[f"roi_diff_{cl}_ci"] = [lo, hi]
                            if fname == "ceil" and sname in ("ALL", "sport=NBA", "sport=NHL", "sport=NBA+NHL"):
                                tests.append(dict(kind="roi_diff", slice=sname, predictor=pname, cluster=cl,
                                                  estimate=rr["roi_diff_vs_base"], ci=[lo, hi], p=pv))
                roi_rows.append(rr)
        gc.collect()

    # multiplicity within this shadow study, separate families by kind
    for kind in sorted(set(t["kind"] for t in tests)):
        sub = [t for t in tests if t["kind"] == kind and t["p"] is not None]
        q, h = bh_holm([t["p"] for t in sub])
        for t, qq, hh in zip(sub, q, h):
            t["bh_q"] = qq; t["holm_p"] = hh
    q, h = bh_holm([t["p"] for t in tests if t["p"] is not None])
    for t, qq, hh in zip([t for t in tests if t["p"] is not None], q, h):
        t["bh_q_all_family"] = qq; t["holm_p_all_family"] = hh
    results["multiplicity"] = dict(n_tests=len(tests),
                                   by_kind={k: sum(1 for t in tests if t["kind"] == k) for k in set(t["kind"] for t in tests)},
                                   note="BH/Holm within kind, plus across all shadow tests")
    results["scores"] = score_rows
    results["roi"] = roi_rows
    results["tests"] = tests

    def san(o):
        if isinstance(o, dict):
            return {str(k): san(v) for k, v in o.items()}
        if isinstance(o, (list, tuple)):
            return [san(v) for v in o]
        if isinstance(o, (np.bool_, bool)):
            return bool(o)
        if isinstance(o, (int, np.integer)):
            return int(o)
        if isinstance(o, (float, np.floating)):
            v = float(o)
            return round(v, 8) if math.isfinite(v) else None
        return o
    json.dump(san(results), open(OUT / "results.json", "w"), indent=1, default=str)
    print("done", flush=True)


if __name__ == "__main__":
    main()
