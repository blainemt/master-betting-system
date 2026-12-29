#!/usr/bin/env python3
"""FBQ-139: stack FBQ-111's 2-parameter discrete-Weibull duration weight on the thin-market
gate localised by FBQ-106 (NHL). Walk-forward by season; primary evaluation = OOS pooled.

Research only. Read-only on parquet inputs; writes only under research/freebuff_runs/.
Reuses FBQ-092 (panel builder, logistic hazard, bootstrap, BH/Holm) and FBQ-111
(discrete Weibull fit, market-offset logistic) helpers by import. No SQLite access.
"""
import json
import os
import sys
import time

import numpy as np
import pandas as pd

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)
import fbq092_discrete_hazard_role_persistence_weights as m092  # noqa: E402
import fbq111_analytic_toi_regime_survival_curve as m111  # noqa: E402

STUDY = "FBQ-139"
STEM = "fbq139_closed_form_duration_thin_market_stack"
WORK = os.path.join(BASE, "fbq139_work")
PRED_DIR = os.path.join(WORK, "preds")
os.makedirs(PRED_DIR, exist_ok=True)
SEED = 20261217
BOOT_B = 1000
EXCL_DATES = {"2026-11-28", "2026-11-29"}
FOLDS = [("F1", ["2023-24"], "2024-25"),
         ("F2", ["2023-24", "2024-25"], "2025-26"),
         ("F3", ["2023-24", "2024-25", "2025-26"], "2026-27")]

# ---------------------------------------------------------------- PRE-REGISTRATION (fixed before test-season run)
PREREG = {
    "study": STUDY,
    "data": "NHL main-line contracts (points, sog) joined to fs_nhl_dataset TOI panel via FBQ-092 builders",
    "folds": [{"fold": f, "train": tr, "test": te} for f, tr, te in FOLDS],
    "excluded_dates": sorted(EXCL_DATES),
    "thin_market_rule": "thin = books <= median(books over the TRAIN rows of that fold); liquid = books > median",
    "variants": {
        "market_only": "market_p (no fitted terms)",
        "baseline_ew": "market-offset logistic, FBQ-092 EW form features, all train rows (comparator)",
        "logistic_hazard_092": "as baseline_ew + FBQ-092 logistic-hazard S terms, all train rows, ungated",
        "weibull_2p_ungated": "as baseline_ew + FBQ-111 2p discrete-Weibull S terms, all train rows, ungated",
        "ew_thin_gated": "CONTROL: EW features fit on thin train rows only; thin test rows use it, liquid rows use baseline_ew",
        "logistic_thin_gated": "FBQ-092 logistic S fit on thin train rows only; thin test rows; liquid rows = baseline_ew",
        "weibull_thin_gated": "PRIMARY: FBQ-111 2p Weibull S fit on thin train rows only; thin test rows; liquid rows = baseline_ew",
        "weibull_thin_plainoffset": "SENSITIVITY: as weibull_thin_gated but liquid rows = market_p (plain offset)",
    },
    "primary_variant": "weibull_thin_gated",
    "gate": {
        "G1": "point dBrier vs baseline_ew < 0 in EVERY fold F1, F2, F3",
        "G2": "pooled reproduction share = pooled dBrier(primary) / pooled dBrier(logistic_hazard_092) >= 0.80 (FBQ-111 definition)",
        "G3": "pooled dBrier vs baseline_ew 95% game-clustered CI upper bound < 0 AND BH q <= 0.05 over all registered tests",
    },
    "verdicts": {
        "EDGE": "requires post-fee ROI > 0 on executable (non-proxy) prices with clustered CI lower > 0, n>=50, BH q<=0.05, blind_recompute PROMOTE_OK; impossible here because historical prices are book proxies",
        "DEPLOYABLE FIX": "G1 and G2 and G3 all pass (calibration change only)",
        "NO EDGE": "otherwise",
    },
    "multiplicity": "BH and Holm over every test registered in this script (all variants, slices, metrics, incl. discarded)",
    "bootstrap": "game- and date-clustered percentile CIs, B=1000",
    "forward_check": "Dec 1-16 2026 kalshi_ask NHL panel planned; see report for the covariate availability check",
}

ALL_VARIANTS = ["market_only", "baseline_ew", "logistic_hazard_092", "weibull_2p_ungated",
                "ew_thin_gated", "logistic_thin_gated", "weibull_thin_gated", "weibull_thin_plainoffset"]
PRIMARY = "weibull_thin_gated"
REF_092 = "logistic_hazard_092"
REF_EW = "baseline_ew"


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def unclamped_ratio_ci(num, den, clusters, seed, B=BOOT_B):
    """Cluster bootstrap percentile CI for sum(num)/sum(den). Denominator may be negative
    (m092.boot_cluster_ratio clamps it to >0 and is therefore not used here)."""
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    C = len(uniq)
    sn = np.bincount(codes, weights=num, minlength=C)
    sd = np.bincount(codes, weights=den, minlength=C)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    draws = sn[idx].sum(axis=1) / sd[idx].sum(axis=1)
    return [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))]


def r6(x):
    try:
        return round(float(x), 6)
    except Exception:
        return None


def load_contracts():
    c = pd.read_parquet(os.path.join(BASE, "fs_nhl_contracts_features.parquet"))
    c["date"] = c["date"].astype(str)
    c = c[~c["date"].isin(EXCL_DATES)].copy()
    c = c[c["stat"].isin(["points", "sog"])].copy()
    c = c[np.isfinite(c["over_decimal"].astype(float)) & (c["over_decimal"].astype(float) > 1.0)].copy()
    return c


def build_fold(panel, haz_cols, contracts, train_seasons, test_season):
    trm_pg = panel["season"].isin(train_seasons).to_numpy()
    train_obs = trm_pg & panel["event"].notna().to_numpy()
    base_event = float(panel.loc[train_obs, "event"].mean())
    # FBQ-092 logistic hazard (12 coefficients)
    S_log, _, hmeta = m092.fit_hazard_predict(panel, haz_cols, trm_pg, "gid", "date")
    # FBQ-111 discrete Weibull (2 params), fit on train-season observed regime durations only
    t_tr = panel.loc[train_obs, "time_in_regime"].to_numpy(dtype=float)
    ev_tr = panel.loc[train_obs, "event"].to_numpy(dtype=float)
    wei = m111.fit_weibull(t_tr, ev_tr)
    log_a, log_beta = wei["_theta"]
    cont = m111.weibull_cont(panel["time_in_regime"].to_numpy(dtype=float), log_a, log_beta)
    cont = np.where(panel["regime"].notna().to_numpy(), cont, 1.0 - base_event)
    S_wei = np.clip(cont, 1e-6, 1.0 - 1e-6)

    base = m092.build_nhl_rows(panel, S_log, contracts)
    key = panel[["pid", "gid"]].copy()
    key["pid_s"] = key["pid"].astype(str)
    key["gid_s"] = key["gid"].astype(str)
    key["S_log_p"] = S_log
    key["S_wei_p"] = S_wei
    key = key.drop(columns=["pid", "gid"]).drop_duplicates(["pid_s", "gid_s"])
    base = base.merge(key, on=["pid_s", "gid_s"], how="left", validate="many_to_one")
    if base["S_wei_p"].isna().any():
        raise RuntimeError("missing Weibull S merge")
    base = base.reset_index(drop=True)
    x_wei = base["S_wei_p"].astype(float).fillna(1.0 - base_event).clip(0.02, 0.995)
    frame_log = base.copy()
    frame_log["x_S"] = base["S_log_p"].astype(float).fillna(1.0 - base_event).clip(0.02, 0.995)
    frame_log["x_S_shrink"] = frame_log["x_S"] * (frame_log["form_recent5"] - frame_log["form_longrun"])
    frame_wei = base.copy()
    frame_wei["x_S"] = x_wei
    frame_wei["x_S_shrink"] = x_wei * (frame_wei["form_recent5"] - frame_wei["form_longrun"])

    trm = base["season"].isin(train_seasons).to_numpy()
    tem = (base["season"] == test_season).to_numpy()
    med_books = float(np.median(base.loc[trm, "books"].astype(float)))
    thin = (base["books"].astype(float) <= med_books).to_numpy()
    meta = {"fold": None, "train_seasons": train_seasons, "test_season": test_season,
            "n_train": int(trm.sum()), "n_test": int(tem.sum()),
            "n_train_thin": int((trm & thin).sum()), "n_test_thin": int((tem & thin).sum()),
            "books_median_train": med_books, "base_event": r6(base_event),
            "logistic_092": {"n_obs": hmeta.get("n_obs") if isinstance(hmeta, dict) else None},
            "weibull_2p": {k: v for k, v in wei.items() if not k.startswith("_")}}
    return {"base": base, "frame_log": frame_log, "frame_wei": frame_wei,
            "trm": trm, "tem": tem, "thin": thin, "meta": meta}


def predict_variants(fd):
    base, fl, fw = fd["base"], fd["frame_log"], fd["frame_wei"]
    trm, tem, thin = fd["trm"], fd["tem"], fd["thin"]
    ew_cols = m092.variant_cols("nhl", "ew")
    hz_cols = m092.variant_cols("nhl", "ew_hazard")
    te_df = base.loc[tem]
    thin_t = thin[tem]
    preds = {}
    preds["market_only"] = te_df["market_p"].astype(float).to_numpy().copy()
    p_ew, _ = m111.fit_predict_save(base.loc[trm], te_df, ew_cols, "market_p")
    preds["baseline_ew"] = p_ew
    p_lu, _ = m111.fit_predict_save(fl.loc[trm], fl.loc[tem], hz_cols, "market_p")
    preds["logistic_hazard_092"] = p_lu
    p_wu, _ = m111.fit_predict_save(fw.loc[trm], fw.loc[tem], hz_cols, "market_p")
    preds["weibull_2p_ungated"] = p_wu

    trm_thin = trm & thin

    def gated(frame, cols, liquid):
        tr = frame.loc[trm_thin]
        te_thin = frame.loc[tem][thin_t]
        p_thin, _ = m111.fit_predict_save(tr, te_thin, cols, "market_p")
        out = np.asarray(liquid, float).copy()
        out[thin_t] = p_thin
        return out

    preds["ew_thin_gated"] = gated(base, ew_cols, p_ew)
    preds["logistic_thin_gated"] = gated(fl, hz_cols, p_ew)
    preds["weibull_thin_gated"] = gated(fw, hz_cols, p_ew)
    preds["weibull_thin_plainoffset"] = gated(fw, hz_cols, te_df["market_p"].astype(float).to_numpy())
    return preds


def main():
    t0 = time.time()
    log("loading NHL panel via FBQ-092 builder")
    panel, haz_cols, audit = m092.prepare_nhl()
    contracts = load_contracts()
    log("panel", panel.shape, "contracts", contracts.shape)

    folds_out = {}
    fold_data = {}
    for fname, tr_s, te_s in FOLDS:
        fd = build_fold(panel, haz_cols, contracts, tr_s, te_s)
        fd["meta"]["fold"] = fname
        preds = predict_variants(fd)
        b = fd["base"]
        te = fd["tem"]
        fold_data[fname] = {
            "y": b.loc[te, "y_over"].astype(float).to_numpy(),
            "fair": b.loc[te, "market_p"].astype(float).to_numpy(),
            "price": b.loc[te, "price_over"].astype(float).to_numpy(),
            "gid": b.loc[te, "gid"].astype(str).to_numpy(),
            "date": b.loc[te, "date"].astype(str).to_numpy(),
            "stat": b.loc[te, "stat"].astype(str).to_numpy(),
            "thin": fd["thin"][te],
            "books": b.loc[te, "books"].astype(float).to_numpy(),
            "season": np.array([te_s] * int(te.sum())),
            "preds": preds,
        }
        folds_out[fname] = fd["meta"]
        log(fname, "test n", int(te.sum()), "thin", int(fd["thin"][te].sum()),
            "median books", fd["meta"]["books_median_train"], "wei", fd["meta"]["weibull_2p"].get("q"),
            fd["meta"]["weibull_2p"].get("beta"), round(time.time() - t0, 1), "s")

    # ---------------- pooled stack
    pool = {k: np.concatenate([fold_data[f][k] for f in fold_data]) for k in
            ["y", "fair", "price", "gid", "date", "stat", "thin", "books", "season"]}
    pool["preds"] = {v: np.concatenate([fold_data[f]["preds"][v] for f in fold_data]) for v in ALL_VARIANTS}
    slices = {}
    for f in fold_data:
        slices[f] = {"mask": np.ones(len(fold_data[f]["y"]), bool), "src": f}
    slices["POOLED"] = {"mask": np.ones(len(pool["y"]), bool), "src": "POOLED"}

    def get(slice_name):
        if slice_name in fold_data:
            d = fold_data[slice_name]
            return {k: d[k] for k in ["y", "fair", "price", "gid", "date", "stat", "thin"]} | {"preds": d["preds"]}
        return {k: pool[k] for k in ["y", "fair", "price", "gid", "date", "stat", "thin"]} | {"preds": pool["preds"]}

    tests = []
    variant_metrics = {}
    seed_ctr = [SEED]

    def add_test(name, slice_name, variant, metric, est, ci_g, ci_d, p_use, kind):
        tests.append({"test": name, "slice": slice_name, "variant": variant, "metric": metric,
                      "kind": kind, "estimate": r6(est), "ci95_game": [r6(ci_g[0]), r6(ci_g[1])],
                      "ci95_date": [r6(ci_d[0]), r6(ci_d[1])], "p_raw": p_use})

    for sname in list(fold_data.keys()) + ["POOLED"]:
        d = get(sname)
        y, fair, gid, date = d["y"], d["fair"], d["gid"], d["date"]
        price = d["price"]
        thin = d["thin"]
        base_p = d["preds"][REF_EW]
        for vname in ALL_VARIANTS:
            p = d["preds"][vname]
            br = m092.brier_rows(p, y)
            ll = m092.ll_rows(p, y)
            variant_metrics.setdefault(sname, {})[vname] = {
                "n": int(len(y)), "brier": r6(np.mean(br)), "logloss": r6(np.mean(ll)),
                "roi": m092.summarize_roi(y, price, gid, date, B=BOOT_B, seed=SEED + 7),
                "n_thin": int(thin.sum()),
                "brier_thin": r6(np.mean(br[thin])) if thin.any() else None,
            }
            if vname == "market_only" or vname == REF_EW:
                continue
            for sub, mask in [("all", np.ones(len(y), bool)), ("thin", thin), ("liquid", ~thin)]:
                if mask.sum() == 0:
                    continue
                db = br[mask] - m092.brier_rows(base_p, y)[mask]
                dl = ll[mask] - m092.ll_rows(base_p, y)[mask]
                sb = m092.summarize_mean_delta(db, gid[mask], date[mask], seed=SEED + 100 + len(tests))
                sl = m092.summarize_mean_delta(dl, gid[mask], date[mask], seed=SEED + 900 + len(tests))
                add_test("%s|%s|%s|dBrier_vs_EW|%s" % (sname, vname, sub, "x"), sname, vname,
                         "dBrier_vs_EW_" + sub, sb["delta"], sb["ci95_game"], sb["ci95_date"], sb["p_use"], "brier")
                add_test("%s|%s|%s|dLL_vs_EW" % (sname, vname, sub), sname, vname, "dLL_vs_EW_" + sub,
                         sl["delta"], sl["ci95_game"], sl["ci95_date"], sl["p_use"], "logloss")
            roi = variant_metrics[sname][vname]["roi"]
            add_test("%s|%s|roi_post_fee_proxy" % (sname, vname), sname, vname, "roi_post_fee_proxy",
                     roi["roi_post_fee"], roi["ci95_game"], roi["ci95_date"], roi["p_use"], "roi")

    # Paired diagnostics (registered; used to attribute the gated result, not to pick a winner)
    PAIRS = [("weibull_thin_gated", "ew_thin_gated"),      # Weibull term inside thin markets, same thin train rows
             ("logistic_thin_gated", "ew_thin_gated"),     # FBQ-092 hazard inside thin markets, same thin train rows
             ("weibull_thin_gated", "logistic_thin_gated"),
             ("weibull_2p_ungated", "baseline_ew"),        # FBQ-111 2p ungated vs EW
             ("market_only", "baseline_ew")]               # plain market vs EW on liquid rows (exploratory)
    for sname in list(fold_data.keys()) + ["POOLED"]:
        d = get(sname)
        y, gid, date, thin = d["y"], d["gid"], d["date"], d["thin"]
        for a, b in PAIRS:
            br_a = m092.brier_rows(d["preds"][a], y)
            br_b = m092.brier_rows(d["preds"][b], y)
            for sub, mask in [("all", np.ones(len(y), bool)), ("thin", thin), ("liquid", ~thin)]:
                if mask.sum() == 0:
                    continue
                dd = (br_a - br_b)[mask]
                sb = m092.summarize_mean_delta(dd, gid[mask], date[mask], seed=SEED + 2000 + len(tests))
                add_test("%s|%s|%s|paired_dBrier:%s_minus_%s" % (sname, a, sub, a, b), sname, a,
                         "paired_dBrier_%s_minus_%s_%s" % (a, b, sub), sb["delta"], sb["ci95_game"],
                         sb["ci95_date"], sb["p_use"], "paired")

    # Reproduction share and seasonal stability (pooled point + joint clustered bootstrap)
    pb = pool["preds"]
    gid_p = pool["gid"]
    date_p = pool["date"]
    thin_p = pool["thin"]
    y_p = pool["y"]
    e_base = m092.brier_rows(pb[REF_EW], y_p)
    d_092 = m092.brier_rows(pb[REF_092], y_p) - e_base
    d_pri = m092.brier_rows(pb[PRIMARY], y_p) - e_base
    share_pt = float(d_pri.mean() / d_092.mean())
    share_ci_g = unclamped_ratio_ci(d_pri, d_092, gid_p, SEED + 55)
    share_ci_d = unclamped_ratio_ci(d_pri, d_092, date_p, SEED + 56)
    per_fold_d = {}
    for f in fold_data:
        d = fold_data[f]
        eb = m092.brier_rows(d["preds"][REF_EW], d["y"])
        per_fold_d[f] = {
            "primary": r6(np.mean(m092.brier_rows(d["preds"][PRIMARY], d["y"]) - eb)),
            "logistic_092": r6(np.mean(m092.brier_rows(d["preds"][REF_092], d["y"]) - eb)),
            "weibull_2p_ungated": r6(np.mean(m092.brier_rows(d["preds"]["weibull_2p_ungated"], d["y"]) - eb)),
        }
    seasonal_sd = {v: r6(float(np.std([per_fold_d[f][k] for f in per_fold_d], ddof=1)))
                   for v, k in [("primary", "primary"), ("logistic_092", "logistic_092"),
                                ("weibull_2p_ungated", "weibull_2p_ungated")]}

    # Multiplicity over every registered test
    pvals = [t["p_raw"] for t in tests]
    p_arr, q_bh, holm = m092.bh_holm(pvals)
    for i, t in enumerate(tests):
        t["q_bh"] = r6(q_bh[i])
        t["p_holm"] = r6(holm[i])
        t["p_raw"] = r6(t["p_raw"])
    n_tests = len(tests)

    # Gate evaluation (pre-registered)
    def find(slice_name, variant, metric):
        for t in tests:
            if t["slice"] == slice_name and t["variant"] == variant and t["metric"] == metric:
                return t
        return None

    prim_pooled = find("POOLED", PRIMARY, "dBrier_vs_EW_all")
    g1_folds = {f: find(f, PRIMARY, "dBrier_vs_EW_all")["estimate"] for f in fold_data}
    g1 = all(v is not None and v < 0 for v in g1_folds.values())
    g2 = share_pt >= 0.80
    g3_ci = prim_pooled["ci95_game"][1] < 0
    g3_q = prim_pooled["q_bh"] is not None and prim_pooled["q_bh"] <= 0.05
    g3 = bool(g3_ci and g3_q)
    if g1 and g2 and g3:
        verdict = "DEPLOYABLE FIX"
    else:
        verdict = "NO EDGE"

    res = {
        "study": STUDY, "prereg": PREREG, "folds": folds_out,
        "n_tests": n_tests, "min_q_bh": r6(min(t["q_bh"] for t in tests)),
        "min_p_holm": r6(min(t["p_holm"] for t in tests)),
        "variant_metrics": variant_metrics,
        "per_fold_dBrier_vs_EW": per_fold_d, "seasonal_sd_dBrier": seasonal_sd,
        "reproduction_share_pooled": {"point": r6(share_pt), "ci95_game": [r6(x) for x in share_ci_g],
                                      "ci95_date": [r6(x) for x in share_ci_d],
                                      "definition": "pooled dBrier(primary)/pooled dBrier(logistic_hazard_092), both vs baseline_ew"},
        "gate": {"G1_all_folds_negative": bool(g1), "G1_fold_estimates": g1_folds,
                 "G2_share_ge_0_80": bool(g2), "G3_ci_upper_lt0": bool(g3_ci), "G3_q_le_0_05": bool(g3_q),
                 "G3_pooled_primary_test": prim_pooled},
        "verdict": verdict, "tests": tests,
        "runtime_s": round(time.time() - t0, 1),
    }
    # save row-level predictions
    prim_csv_rows = []
    for vname in ALL_VARIANTS:
        df = pd.DataFrame({
            "outcome": pool["y"].astype(int), "date": pool["date"], "gid": pool["gid"],
            "p_market": pool["price"], "p_model": pool["preds"][vname],
        })
        df.to_csv(os.path.join(PRED_DIR, "%s__%s.csv" % (STEM, vname)), index=False)
    head = pd.DataFrame({
        "outcome": pool["y"].astype(int), "date": pool["date"], "gid": pool["gid"],
        "p_market": pool["price"], "p_model": pool["preds"][PRIMARY],
        "fold_test_season": np.concatenate([fold_data[f]["season"] for f in fold_data]),
        "stat": pool["stat"], "books": pool["books"], "thin": pool["thin"].astype(int),
        "p_market_fair": pool["fair"], "p_baseline_ew": pool["preds"][REF_EW],
        "p_logistic_092": pool["preds"][REF_092],
    })
    head.to_csv(os.path.join(BASE, STEM + "_preds.csv"), index=False)
    with open(os.path.join(BASE, STEM + ".json"), "w") as fh:
        json.dump(res, fh, indent=1, default=lambda o: None)
    log("done; verdict", verdict, "tests", n_tests, "runtime", res["runtime_s"])
    print(json.dumps({"gate": res["gate"], "share": res["reproduction_share_pooled"],
                      "per_fold": per_fold_d, "sd": seasonal_sd, "verdict": verdict}, indent=1, default=str))


if __name__ == "__main__":
    main()
