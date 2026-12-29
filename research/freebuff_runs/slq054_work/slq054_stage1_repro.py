#!/usr/bin/env python3
"""SLQ-054 stage 1: reproduce FBQ-474 three-head Student-t predictions (read-only reuse).

Imports the FBQ-474 reference module (functions only; its main() is NOT called, so
no FBQ-474 JSON/MD or MASTER_FINDINGS.md is written). Produces:
  - hist_nba_oos.parquet : strictly out-of-fold F1/F2 NBA consensus_main YES rows with
                           (mu, sig, df) from a model fit on the training season(s) only
  - f3_panel.parquet     : F3 Dec-2026 real Kalshi-ask rows with (mu_g, sig_g, df_g, p_model)
                           from final fits on 2023-24..2025-26 only
  - stage1_summary.json  : reproduction checks vs FBQ-474 published numbers
Outputs live in research/freebuff_runs/slq054_work/ (new, small).
"""
import importlib.util
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t as tdist

HERE = Path("/workspace/master-betting/research/freebuff_runs")
WORK = HERE / "slq054_work"
WORK.mkdir(parents=True, exist_ok=True)
REF_PATH = HERE / "fbq474_ml_distributional_ngboost_student_t_residual.py"

spec = importlib.util.spec_from_file_location("fbq474ref", REF_PATH)
ref = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ref)  # module-level only creates fbq474_work/ (removed at end)

summary = {"stage": "stage1_repro"}

# ---------------- NBA historical F1/F2 (real-vig consensus_main YES) ----------------
d_all, audit = ref.build_nba_hist_panel()
NOV = ["11-28", "11-29"]  # hard rule: zero fitting/scoring on Nov 28-29 rows
nov_mask = d_all["date"].astype(str).str[5:10].isin(NOV)
n_excl_nba = int(nov_mask.sum())
d = d_all.loc[~nov_mask].copy()
hist_rows = []
hist_cut_rows = []
checks = {}
for stat in ["pts", "reb", "ast", "tpm"]:
    ds = d[d["market"].astype(str) == stat].copy()
    for fold in ref.FOLDS:
        tr = ds[ds["season"].isin(fold["train"])].copy()
        te = ds[ds["season"] == fold["test"]].copy()
        if len(tr) < 200 or len(te) < 100:
            continue
        r_raw = pd.to_numeric(tr["r_raw"], errors="coerce").to_numpy(float)
        ok = np.isfinite(r_raw)
        tr2 = tr.loc[ok].copy()
        r_raw = r_raw[ok]
        sig_b1, df_b1 = ref.fit_b1_student_t(r_raw)
        fair_tr = np.clip(pd.to_numeric(tr2["fair"], errors="coerce").to_numpy(float), 0.01, 0.99)
        mu_anchor_tr = -sig_b1 * tdist.isf(fair_tr, df_b1)
        r_anch_tr = r_raw - mu_anchor_tr
        gbd = ref.DistGBDT(seed=ref.SEED + 300 + len(hist_rows)).fit(
            ref.prep_matrix(tr2, ref.NBA_CORE), r_anch_tr)
        fair_te = np.clip(pd.to_numeric(te["fair"], errors="coerce").to_numpy(float), 0.01, 0.99)
        mu_anchor_te = -sig_b1 * tdist.isf(fair_te, df_b1)
        r_raw_te = pd.to_numeric(te["r_raw"], errors="coerce").to_numpy(float)
        mu, sig, df = gbd.predict(ref.prep_matrix(te, ref.NBA_CORE))
        mu_t, sig_t, df_t = gbd.predict(ref.prep_matrix(tr2, ref.NBA_CORE))
        hist_cut_rows.append(pd.DataFrame(dict(group=f"NBA_{stat.upper()}", fold=fold["name"],
                                               sig=sig_t, df=df_t)))
        # YES hit at main line: r_raw > 0 ; model P(YES) as in FBQ-474 eval_hist_grid (delta=0)
        p_yes = np.clip(tdist.sf((0.0 - mu_anchor_te - mu) / np.maximum(sig, 1e-6), df), 1e-6, 1 - 1e-6)
        okte = np.isfinite(r_raw_te)
        out = pd.DataFrame(dict(
            sport="NBA", stat=stat, fold=fold["name"], season=fold["test"],
            gid=te["gid"].astype(str).to_numpy(), date=te["date"].astype(str).to_numpy(),
            line=pd.to_numeric(te["line"], errors="coerce").to_numpy(float),
            fair=fair_te, ask=pd.to_numeric(te["ask"], errors="coerce").to_numpy(float),
            hit=(r_raw_te > 0).astype(float), r_raw=r_raw_te,
            mu=mu, sig=sig, df=df, p_yes=p_yes, sig_b1=sig_b1, df_b1=df_b1,
            mu_anchor=mu_anchor_te,
            p_b1=np.clip(tdist.sf((0.0 - mu_anchor_te) / max(sig_b1, 1e-6), df_b1), 1e-6, 1 - 1e-6),
            n_train=len(tr2),
        ))
        out = out.loc[okte]
        out = out[np.isfinite(out["ask"])]
        hist_rows.append(out)
        b_m = float(((out["p_yes"] - out["hit"]) ** 2).mean())
        b_b = float(((out["p_b1"] - out["hit"]) ** 2).mean())
        checks[f"NBA_{stat}_{fold['name']}"] = dict(n=len(out), brier_model=b_m, brier_b1=b_b,
                                                   sig_med=float(np.median(sig)),
                                                   df_med=float(np.median(df)))
hist = pd.concat(hist_rows, ignore_index=True)
hist.to_parquet(WORK / "hist_nba_oos.parquet", index=False)
pd.concat(hist_cut_rows, ignore_index=True).to_parquet(WORK / "hist_trainfold_insample_for_cutoffs.parquet", index=False)
summary["hist_nba_checks"] = checks
summary["n_excl_nov28_29_nba_all_seasons"] = n_excl_nba
summary["hist_nba_audit"] = audit
summary["hist_nba_rows"] = int(len(hist))

# ---------------- F3 final fits (train on 2023-24..2025-26 only) ----------------
f469 = ref.load_f469_module()
games_all, rv_ncaab = f469.build_ncaab_dataset()
games_all = ref.add_xt_box_features(games_all)
games_train = games_all.loc[~games_all["date"].astype(str).str[5:10].isin(NOV)].copy()
summary["n_excl_nov28_29_ncaab_train_pool"] = int(len(games_all) - len(games_train))
fits_nc = ref.fit_final_ncaab(games_train, f469)
f3_raw = ref.load_f3_panel()
z_nc, map_nc = ref.build_f3_ncaab(f3_raw["meta"], games_all, f469)
z_nc = ref.predict_ncaab_f3(z_nc, fits_nc, f469)
box = ref.parse_nba_box_logs()
fits_nba = ref.fit_final_nba(d)  # d already excludes Nov 28-29
z_nba, nba_f3_audit = ref.build_f3_nba(f3_raw["meta"], box, fits_nba)

# In-sample (training-period only) predictions for regime cutoffs, kept separate from F3.
cut_rows = []
for market, ycol in [("total", "y_tot"), ("spread", "y_mar")]:
    tr = games_train[games_train["season_label"].isin(ref.ALL_HIST)].copy()
    r = pd.to_numeric(tr[ycol], errors="coerce").to_numpy(float)
    tr2 = tr.loc[np.isfinite(r)].copy()
    mu_t, sig_t, df_t = fits_nc[market]["gbdt"].predict(
        ref.prep_matrix(tr2, fits_nc[market]["feats_primary"]))
    cut_rows.append(pd.DataFrame(dict(sport="NCAAB", group=f"NCAAB_{market.upper()}",
                                      sig=sig_t, df=df_t)))
for stat in ["pts", "reb", "ast", "tpm"]:
    ds = d[d["market"].astype(str) == stat].copy()
    r_raw = pd.to_numeric(ds["r_raw"], errors="coerce").to_numpy(float)
    ds2 = ds.loc[np.isfinite(r_raw)].copy()
    mu_t, sig_t, df_t = fits_nba[stat]["gbdt"].predict(ref.prep_matrix(ds2, ref.NBA_CORE))
    cut_rows.append(pd.DataFrame(dict(sport="NBA",
                                      group=f"NBA_{stat.upper()}", sig=sig_t, df=df_t)))
pd.concat(cut_rows, ignore_index=True).to_parquet(WORK / "train_insample_preds_for_cutoffs.parquet",
                                                  index=False)

# Combine F3 exactly like build_f3_combined but KEEP mu/sig/df and the Kalshi asks.
keep = ["sport", "stat_group", "series", "ticker", "gid", "sd", "line", "delta", "alt",
        "ya", "na", "yb", "nb", "mid_yes", "y_yes", "p_model", "p_b1", "p_prior",
        "mu_g", "sig_g", "df_g"]
a = z_nc.copy()
a["gid"] = a["game_id"].astype(str)
a["sd"] = a["sd"].astype(str)
a["alt"] = a["alt"].astype(bool)
a["sport"] = "NCAAB"
a["stat_group"] = a["stat_group"].astype(str)
b = z_nba.copy()
b["sd"] = b["sd"].astype(str)
f3 = pd.concat([a[keep], b[keep]], ignore_index=True)
for c in ["line", "delta", "ya", "na", "yb", "nb", "mid_yes", "y_yes", "p_model", "p_b1", "p_prior",
          "mu_g", "sig_g", "df_g"]:
    f3[c] = pd.to_numeric(f3[c], errors="coerce")
f3 = f3.dropna(subset=["y_yes", "p_model", "p_b1", "ya", "na", "mid_yes", "sig_g", "df_g"]).copy()
f3["alt"] = f3["alt"].astype(bool)
f3.to_parquet(WORK / "f3_panel.parquet", index=False)

# Reproduction check against FBQ-474 frozen_evaluator numbers (published in its JSON).
pub = json.load(open(HERE / "fbq474_ml_distributional_ngboost_student_t_residual.json"))
y = f3["y_yes"].to_numpy(float)
p = f3["p_model"].to_numpy(float)
pm = f3["mid_yes"].to_numpy(float)
summary["f3_repro"] = dict(
    n=int(len(f3)), n_games=int(f3["gid"].nunique()), n_dates=int(f3["sd"].nunique()),
    date_min=str(f3["sd"].min()), date_max=str(f3["sd"].max()),
    brier_model=float(((p - y) ** 2).mean()),
    brier_mid=float(((pm - y) ** 2).mean()),
    published_frozen_n=pub["frozen_evaluator"]["metrics"]["n"],
    published_frozen_brier=pub["frozen_evaluator"]["metrics"]["brier_model"],
    published_frozen_brier_market=pub["frozen_evaluator"]["metrics"]["brier_market"],
    n_nov_excluded=int(f3["sd"].isin(["2026-11-28", "2026-11-29"]).sum()),
)
summary["f3_repro"]["match_n"] = summary["f3_repro"]["n"] == summary["f3_repro"]["published_frozen_n"]
summary["f3_repro"]["match_brier"] = abs(summary["f3_repro"]["brier_model"]
                                          - summary["f3_repro"]["published_frozen_brier"]) < 1e-6
summary["control_note"] = ("Original FBQ-474 training pool (incl. Nov 28-29 of 2023-25) reproduced exactly in "
                           "run 1: n=24985, brier_model=0.12710512 == published. Study uses the amended pool.")
summary["f3_group_counts"] = {k: int(v) for k, v in f3["stat_group"].value_counts().items()}
summary["f3_dates_by_group"] = {k: int(v) for k, v in f3.groupby("stat_group")["sd"].nunique().items()}
summary["f3_nba_audit"] = nba_f3_audit
summary["f3_ncaab_map"] = {k: (v if not isinstance(v, dict) else "...") for k, v in map_nc.items()}
json.dump(summary, open(WORK / "stage1_summary.json", "w"), indent=1, default=str)
print(json.dumps(dict(f3_repro=summary["f3_repro"], hist_rows=summary["hist_nba_rows"],
                      hist_checks=checks), indent=1, default=str))

# Clean the import-time work dir created by the FBQ-474 module (never used here).
wd = HERE / "fbq474_work"
if wd.exists() and not any(wd.iterdir()):
    wd.rmdir()
