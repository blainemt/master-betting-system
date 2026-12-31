#!/usr/bin/env python3
"""Round 616 independent off-box verifier.

Re-derives the join counts, y rule (Over iff hs+as > closing modal total line,
pushes dropped), the three pre-registered factors (form_total, rest_diff,
line_level), folds, all fits/predictions, every Brier/log-loss value,
bootstrap CIs/p-values, Holm p, shape flags, leakage guards and ledger rows.
Reads panel_616_scored.csv.gz, test_preds_616.csv, result.json, meta_616.json,
ledger_rows_616.json, ncaaf_schedule_outcomes_616.parquet and
cfb_games_validation_616.parquet from AGENT37_INPUT_DIR.
"""
from __future__ import annotations

import json
import os
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

IN = Path(os.environ["AGENT37_INPUT_DIR"]) if os.environ.get("AGENT37_INPUT_DIR") else Path(".")
OUT = Path(os.environ["AGENT37_OUTPUT_DIR"]) if os.environ.get("AGENT37_OUTPUT_DIR") else Path(".")
SAMPLE_ID = "oa_hist_ncaaf_gamesnap_totals_form_rest_line_wf_2024_2027"
SEED = 20261641
B_BOOT = 2000
LOOKS = [
    ("look1_form_total", "form_total"),
    ("look2_rest_diff", "rest_diff"),
    ("look3_line_level", "line_level"),
]
GUARDS = {"look1_form_total": 0.25, "look2_rest_diff": 0.25, "look3_line_level": 0.25}
EXPECT_N = {"look1_form_total": 1660, "look2_rest_diff": 1660, "look3_line_level": 1845}
EXPECT_PANEL = 2748
EXPECT_SEASONS = {"2024": 903, "2025": 929, "2026": 916}
EXPECT_Y_ONES = 1387
EXPECT_PRE_JOIN = 2812
EXPECT_UNMATCHED = 34
EXPECT_DUP = 1
EXPECT_PUSHES = 29
EXPECT_COVERAGE = {"form_total": 2465, "rest_diff": 2465, "line_level": 2748}
checks = []


def chk(name, cond, detail=""):
    checks.append({"name": name, "pass": bool(cond), "detail": str(detail)})


def _find(name):
    for base in (IN, Path("."), Path("/home/node/agent37-job")):
        if (base / name).exists():
            return base / name
        hits = list(base.rglob(name))
        if hits:
            return hits[0]
    raise FileNotFoundError(name)


def sigmoid(z):
    out = np.empty_like(z, dtype=float)
    pos = z >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-z[pos]))
    ez = np.exp(z[~pos])
    out[~pos] = ez / (1.0 + ez)
    return out


def logit(p):
    pc = np.clip(p, 1e-6, 1.0 - 1e-6)
    return np.log(pc / (1.0 - pc))


def fit_logistic(X, y, maxiter=100, tol=1e-9):
    X = X.astype(float)
    y = y.astype(float)
    n, k = X.shape
    beta = np.zeros(k)
    ridge = np.full(k, 1e-6)
    ridge[0] = 0.0
    for it in range(1, maxiter + 1):
        eta = X @ beta
        p = sigmoid(eta)
        w = p * (1.0 - p)
        g = X.T @ (y - p) - ridge * beta
        H = (X * w[:, None]).T @ X + np.diag(ridge)
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        scale = 1.0
        nll0 = float(np.sum(np.logaddexp(0.0, eta) - y * eta))
        while scale > 1e-4:
            bn = beta + scale * step
            en = X @ bn
            nlln = float(np.sum(np.logaddexp(0.0, en) - y * en))
            if nlln <= nll0 + 1e-12:
                break
            scale *= 0.5
        beta = beta + scale * step
        if np.max(np.abs(scale * step)) < 1e-12 and np.max(np.abs(g)) < tol:
            break
    eta = X @ beta
    p = sigmoid(eta)
    g = X.T @ (y - p) - ridge * beta
    return beta, float(np.max(np.abs(g)))


def brier(p, y):
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    pc = np.clip(p, 1e-12, 1.0 - 1e-12)
    return float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc)))


def boot(d, g, rng):
    df = pd.DataFrame({"g": g, "d": d})
    agg = df.groupby("g", sort=True)["d"].agg(["sum", "count"])
    sums = agg["sum"].to_numpy()
    cnts = agg["count"].to_numpy()
    m = len(sums)
    idx = rng.integers(0, m, size=(B_BOOT, m))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p_ge = (1 + np.sum(bs >= 0.0)) / (B_BOOT + 1)
    p_le = (1 + np.sum(bs <= 0.0)) / (B_BOOT + 1)
    return float(lo), float(hi), float(min(1.0, 2.0 * min(p_ge, p_le)))


def main():
    panel = pd.read_csv(_find("panel_616_scored.csv.gz"))
    preds = pd.read_csv(_find("test_preds_616.csv"))
    r = json.loads(_find("result.json").read_text())
    meta = json.loads(_find("meta_616.json").read_text())
    outcomes = pd.read_parquet(_find("ncaaf_schedule_outcomes_616.parquet"))
    valdf = pd.read_parquet(_find("cfb_games_validation_616.parquet"))
    panel["gid"] = panel["gid"].astype(str)
    for c in ("p_close", "p_open", "disp_close", "overround_close", "hs", "as_",
              "line_total_close", "total_points", "total_margin", "rest_diff", "line_level"):
        if c in panel.columns:
            panel[c] = panel[c].astype("float32").astype("float64")
    panel["season"] = panel["season"].astype(int)
    preds["gid"] = preds["gid"].astype(str)

    chk("sample_id", r["sample_id"] == SAMPLE_ID, r.get("sample_id"))
    chk("looks_registered_3", r["looks_registered"] == 3)
    chk("promotion_false", r["promotion"] is False)
    chk("counts_zero_real_kalshi", r["counts"]["exposed_real_kalshi_comparisons"] == 0)
    chk("counts_zero_prospective", r["counts"]["prospective_legs"] == 0)
    chk("counts_zero_heldout", r["counts"]["held_out_oos"] == 0)
    chk("counts_zero_clock", r["counts"]["clock_snapshots"] == 0)
    chk("counts_zero_promotions", r["counts"]["promotions"] == 0)
    chk("fits_ok", r["fits_ok"] is True)
    chk("max_abs_grad", r["max_abs_grad"] <= 1e-4, r["max_abs_grad"])
    TOTAL = int(sum(EXPECT_N.values()))
    chk("test_rows_total", r["test_rows_total_across_looks"] == TOTAL,
        (r["test_rows_total_across_looks"], TOTAL))
    chk("counts_rows_match", r["counts"]["exposed_bookmaker_close_proxy_rows"] == TOTAL)

    chk("panel_rows", len(panel) == EXPECT_PANEL, len(panel))
    chk("panel_events_unique", panel["event_id"].is_unique)
    chk("panel_games_unique", panel["gid"].is_unique)
    chk("panel_y_binary", set(np.unique(panel["y"].astype(int))) == {0, 1})
    chk("panel_p_range", bool(((panel["p_close"] > 0) & (panel["p_close"] < 1)).all()))
    chk("panel_total_points_rule", bool(np.allclose(
        panel["total_points"].to_numpy(float),
        (panel["hs"] + panel["as_"]).to_numpy(float))))
    chk("panel_margin_rule", bool(np.allclose(
        panel["total_margin"].to_numpy(float),
        (panel["total_points"] - panel["line_total_close"]).to_numpy(float))))
    chk("panel_no_pushes", bool((np.abs(panel["total_margin"].to_numpy(float)) >= 1e-9).all()))
    chk("panel_y_rule", np.array_equal(
        (panel["total_margin"] > 0).astype(int), panel["y"].to_numpy(int)))
    chk("panel_y_ones", int(panel["y"].sum()) == EXPECT_Y_ONES, int(panel["y"].sum()))
    chk("panel_seasons", {str(k): int(v) for k, v in panel["season"].value_counts().sort_index().items()}
        == EXPECT_SEASONS, panel["season"].value_counts().to_dict())
    chk("panel_nbooks_ge3", bool((panel["nbooks_close"] >= 3).all()))
    chk("panel_quote_age_nonneg", bool((panel["quote_age_h"] >= 0).all()))
    chk("panel_line_level_eq_close", bool(np.allclose(
        panel["line_level"].to_numpy(float), panel["line_total_close"].to_numpy(float))))
    chk("panel_preds_total_rows", len(preds) == TOTAL, len(preds))
    chk("preds_look_rows", preds["look"].value_counts().to_dict() == EXPECT_N,
        preds["look"].value_counts().to_dict())
    cov = meta["join_report"]["factor_coverage"]
    for f, v in EXPECT_COVERAGE.items():
        chk(f"coverage_{f}", cov[f] == v, (cov[f], v))

    # outcome / factor source agreement against schedule outcomes
    sg = outcomes.copy()
    sg["game_id"] = sg["game_id"].astype(str)
    sg = sg[sg["is_holdout"].fillna(0).astype(int) == 0].copy()
    sg = sg[sg["home_points"].notna() & sg["away_points"].notna()].copy()
    sg = sg.sort_values(["game_id", "pt_date"]).drop_duplicates("game_id", keep="first")
    sg = sg.set_index("game_id")
    m = panel["gid"].map(sg["home_points"].astype(float))
    n = panel["gid"].map(sg["away_points"].astype(float))
    chk("outcome_scores_covered", bool(m.notna().all() and n.notna().all()),
        int(m.notna().sum()))
    chk("outcome_scores_match", bool(np.allclose(panel["hs"].to_numpy(float), m.to_numpy(float))
                                     and np.allclose(panel["as_"].to_numpy(float), n.to_numpy(float))))

    # rest_diff source
    rdh = panel["gid"].map(sg["home_rest_days"].astype(float)).to_numpy(float)
    rda = panel["gid"].map(sg["away_rest_days"].astype(float)).to_numpy(float)
    rd = rdh - rda
    ok_rd = np.allclose(rd[~np.isnan(rd)], panel["rest_diff"].to_numpy(float)[~np.isnan(rd)])
    nan_match = np.array_equal(np.isnan(rd), np.isnan(panel["rest_diff"].to_numpy(float)))
    chk("factor_rest_diff_source", bool(ok_rd and nan_match))

    # form_total independent recomputation from schedule outcomes (strictly prior same-season games)
    hist = defaultdict(list)
    for row in sg.reset_index().itertuples(index=False):
        tot = float(row.home_points) + float(row.away_points)
        hist[(str(row.home_team), int(row.season))].append(
            (str(row.utc_date), str(row.game_id), tot))
        hist[(str(row.away_team), int(row.season))].append(
            (str(row.utc_date), str(row.game_id), tot))
    for k in hist:
        hist[k] = sorted(hist[k], key=lambda x: (x[0], x[1]))
    fv = []
    for row in panel.itertuples(index=False):
        gid = str(row.gid)
        du = str(row.match_utc)
        season = int(row.season)

        def team_form(team):
            prior = [(dt, tot) for dt, g, tot in hist.get((str(team), season), [])
                     if g != gid and dt < du]
            if not prior:
                return None
            return float(np.mean([tot for _, tot in prior[-3:]]))

        fh = team_form(row.hk)
        fa = team_form(row.ak)
        fv.append((fh + fa) / 2.0 if (fh is not None and fa is not None) else np.nan)
    fv = np.asarray(fv, dtype=float)
    pv = panel["form_total"].to_numpy(float)
    ok_form = np.allclose(fv[~np.isnan(fv)], pv[~np.isnan(pv)])
    chk("factor_form_total_source", bool(ok_form and
        np.array_equal(np.isnan(fv), np.isnan(pv))),
        float(np.max(np.abs(fv[~np.isnan(fv)] - pv[~np.isnan(pv)]))))
    chk("factor_form_total_nonnull", int((~np.isnan(pv)).sum()) == EXPECT_COVERAGE["form_total"])

    # independent score-table validation vs games.jsonl
    vdf = valdf.copy()
    vdf["event"] = vdf["event"].astype(str)
    cov = ag = mism = 0
    for row in vdf.itertuples(index=False):
        if not bool(row.completed):
            continue
        if row.home_score is None or row.away_score is None or pd.isna(row.home_score) or pd.isna(row.away_score):
            continue
        gid = str(row.event)
        if gid not in sg.index:
            continue
        cov += 1
        sr = sg.loc[gid]
        if (abs(float(sr["home_points"]) - float(row.home_score)) < 1e-9
                and abs(float(sr["away_points"]) - float(row.away_score)) < 1e-9):
            ag += 1
        else:
            mism += 1
    sv = meta["settlement_validation"]
    chk("val_available", sv.get("available") is True)
    chk("val_covered", sv["covered"] == cov, (sv["covered"], cov))
    chk("val_agree", sv["agree"] == ag, (sv["agree"], ag))
    chk("val_mismatches0", sv["mismatches"] == 0 and mism == 0, (sv["mismatches"], mism))

    jr = meta["join_report"]
    chk("meta_conflicts", jr["score_conflict_gids"] == [])
    chk("meta_events_pre_join", jr["events_in_panel_pre_join"] == EXPECT_PRE_JOIN,
        jr["events_in_panel_pre_join"])
    chk("meta_panel_events", jr["panel_events"] == EXPECT_PANEL, jr["panel_events"])
    chk("meta_matched_events", jr["matched_events"] == EXPECT_PANEL + jr["push_events_dropped"]
        + jr["duplicate_match_gid_events_dropped"], jr["matched_events"])
    chk("meta_conservation", jr["panel_events"] + jr["push_events_dropped"] +
        jr["duplicate_match_gid_events_dropped"] + jr["unmatched_events"] +
        jr["ambiguous_events"] + jr["unmapped_team_events"] ==
        jr["events_in_panel_pre_join"], (jr["panel_events"], jr["unmatched_events"]))
    chk("meta_unmatched", jr["unmatched_events"] == EXPECT_UNMATCHED, jr["unmatched_events"])
    chk("meta_dup_dropped", len(jr["duplicate_match_gid_removed"]) ==
        jr["duplicate_match_gid_events_dropped"] == EXPECT_DUP)
    chk("meta_pushes", jr["push_events_dropped"] == EXPECT_PUSHES, jr["push_events_dropped"])
    chk("meta_unmapped", jr["unmapped_team_events"] == 0, jr["unmapped_team_events"])
    chk("meta_y_ones", jr["y_ones"] == EXPECT_Y_ONES, jr["y_ones"])
    chk("meta_by_season", {str(int(float(k))): int(v) for k, v in jr["matched_by_season"].items()}
        == EXPECT_SEASONS, jr["matched_by_season"])
    chk("meta_panel_rows", meta["panel_rows"] == EXPECT_PANEL, meta["panel_rows"])
    chk("meta_seasons", meta["seasons"] == EXPECT_SEASONS, meta["seasons"])

    # leakage guards + pregame consistency
    L_all = logit(panel["p_close"].to_numpy(float))
    for look_name, factor in LOOKS:
        s = panel[panel[factor].notna()]
        cc = float(s[factor].corr(s["y"]))
        chk(f"leakage_{factor}_corr", abs(cc) < GUARDS[look_name], cc)
        chk(f"result_corr_{factor}", abs(r["factor_corr_with_y"][f"pooled:{factor}"] - cc) < 1e-12)
        ccL = float(s[factor].corr(pd.Series(L_all, index=panel.index).loc[s.index]))
        chk(f"result_pregame_corr_{factor}",
            abs(r["factor_corr_with_y"][f"pregame_logit_p_close:{factor}"] - ccL) < 1e-12)

    looks = r["looks"]
    for i, (look_name, factor) in enumerate(LOOKS):
        x = looks[look_name]
        look_panel = panel[panel[factor].notna()].reset_index(drop=True)
        chk(f"{look_name}_factor", x["factor"] == factor)
        chk(f"{look_name}_panel_rows", x["panel_rows"] == len(look_panel),
            (x["panel_rows"], len(look_panel)))
        chk(f"{look_name}_panel_n", x["n"] == EXPECT_N[look_name] == len(
            look_panel[look_panel["season"].isin([2025, 2026])]), x["n"])
        chk(f"{look_name}_panel_games", x["panel_games"] == int(look_panel["gid"].nunique()))
        tp = look_panel[look_panel["season"].isin([2025, 2026])].reset_index(drop=True)
        pr = preds[preds["look"] == look_name].sort_values("gid").reset_index(drop=True)
        tp = tp.sort_values("gid").reset_index(drop=True)
        chk(f"{look_name}_preds_gid_match", tp["gid"].tolist() == pr["gid"].tolist())
        chk(f"{look_name}_preds_factor_match",
            float(np.max(np.abs(pr[f"factor_{factor}"].to_numpy(float)
                                - tp[factor].to_numpy(float)))) < 1e-9)
        xv = look_panel[factor].to_numpy(float)
        y_all = look_panel["y"].to_numpy(float)
        L = logit(look_panel["p_close"].to_numpy(float))
        season = look_panel["season"].to_numpy(int)
        gid = look_panel["gid"].astype(str).to_numpy()
        p_base = np.full(len(look_panel), np.nan)
        p_chal = np.full(len(look_panel), np.nan)
        my_fold = np.zeros(len(look_panel), dtype=int)
        for fold_id, trm, tem in [
                (1, season == 2024, season == 2025),
                (2, np.isin(season, [2024, 2025]), season == 2026)]:
            trm = np.asarray(trm); tem = np.asarray(tem)
            mu = float(np.mean(xv[trm])); sd = float(np.std(xv[trm], ddof=0))
            z = (xv - mu) / sd
            my_fold[tem] = fold_id
            Xb_tr = np.column_stack([np.ones(int(trm.sum())), L[trm]])
            Xb_te = np.column_stack([np.ones(int(tem.sum())), L[tem]])
            bb, gb = fit_logistic(Xb_tr, y_all[trm])
            chk(f"{look_name}_f{fold_id}_base_grad", gb <= 1e-4, gb)
            p_base[tem] = sigmoid(Xb_te @ bb)
            Xc_tr = np.column_stack([Xb_tr, z[trm]])
            Xc_te = np.column_stack([Xb_te, z[tem]])
            bc, gc = fit_logistic(Xc_tr, y_all[trm])
            chk(f"{look_name}_f{fold_id}_chal_grad", gc <= 1e-4, gc)
            p_chal[tem] = sigmoid(Xc_te @ bc)
            bc_rep = [c for c in x["baseline_coefs"] if c["fold"] == fold_id][0]
            lc_rep = [c for c in x["look_coefs"] if c["fold"] == fold_id][0]
            chk(f"{look_name}_f{fold_id}_coef_base",
                max(abs(bb[0] - bc_rep["coef"]["const"]),
                    abs(bb[1] - bc_rep["coef"]["logit_p_close"])) < 1e-8)
            chk(f"{look_name}_f{fold_id}_coef_chal",
                max(abs(bc[0] - lc_rep["coef"]["const"]),
                    abs(bc[1] - lc_rep["coef"]["logit_p_close"]),
                    abs(bc[2] - lc_rep["coef"][f"z_{factor}"])) < 1e-8)
        idx = np.where(my_fold > 0)[0]
        y_te = y_all[idx]; pb = p_base[idx]; pc = p_chal[idx]
        g_te = gid[idx]; pclose_te = L[idx]
        db = (pc - y_te) ** 2 - (pb - y_te) ** 2
        dl = (-(y_te * np.log(np.clip(pc, 1e-12, 1 - 1e-12)) + (1 - y_te) * np.log(np.clip(1 - pc, 1e-12, 1 - 1e-12)))
              + (y_te * np.log(np.clip(pb, 1e-12, 1 - 1e-12)) + (1 - y_te) * np.log(np.clip(1 - pb, 1e-12, 1 - 1e-12))))
        rng = np.random.default_rng(SEED + i + 1)
        lo, hi, pval = boot(db, g_te, rng)
        lo_ll, hi_ll, p_ll = boot(dl, g_te, rng)
        chk(f"{look_name}_n", x["n"] == len(y_te) == EXPECT_N[look_name])
        chk(f"{look_name}_games", x["games"] == len(np.unique(g_te)))
        chk(f"{look_name}_brier_base", abs(x["brier_base"] - brier(pb, y_te)) < 1e-12)
        chk(f"{look_name}_brier_chal", abs(x["brier_chal"] - brier(pc, y_te)) < 1e-12)
        chk(f"{look_name}_dBrier", abs(x["dBrier"] - float(np.mean(db))) < 1e-12)
        chk(f"{look_name}_ci", max(abs(lo - x["dBrier_ci"][0]), abs(hi - x["dBrier_ci"][1])) < 1e-9,
            (x["dBrier_ci"], [lo, hi]))
        chk(f"{look_name}_raw_p", abs(pval - x["dBrier_raw_p"]) < 1e-9, (x["dBrier_raw_p"], pval))
        chk(f"{look_name}_ll_base", abs(x["ll_base"] - logloss(pb, y_te)) < 1e-12)
        chk(f"{look_name}_ll_chal", abs(x["ll_chal"] - logloss(pc, y_te)) < 1e-12)
        chk(f"{look_name}_dLL", abs(x["dLogLoss"] - float(np.mean(dl))) < 1e-12)
        chk(f"{look_name}_dLL_ci",
            max(abs(lo_ll - x["dLogLoss_ci"][0]), abs(hi_ll - x["dLogLoss_ci"][1])) < 1e-9)
        chk(f"{look_name}_pred_p_base", float(np.max(np.abs(pr["p_base"].to_numpy(float) - pb))) < 1e-9)
        chk(f"{look_name}_pred_p_chal", float(np.max(np.abs(pr["p_chal"].to_numpy(float) - pc))) < 1e-9)
        chk(f"{look_name}_hit", abs(x["hit"] - float(np.mean(y_te))) < 1e-12)
        chk(f"{look_name}_mean_pclose", abs(x["mean_p_close"] - float(np.mean(
            look_panel["p_close"].to_numpy(float)[idx]))) < 1e-12)
        for fid in (1, 2):
            mm = my_fold[idx] == fid
            chk(f"{look_name}_f{fid}_n", x["by_fold"][str(fid)]["n"] == int(mm.sum()))
            chk(f"{look_name}_f{fid}_dBrier",
                abs(x["by_fold"][str(fid)]["dBrier"] - float(np.mean(db[mm]))) < 1e-12)
        chk(f"{look_name}_same_sign_flag",
            x["both_folds_same_sign"] == bool(
                x["by_fold"]["1"]["dBrier"] * x["by_fold"]["2"]["dBrier"] > 0))
        chk(f"{look_name}_fits_ok", x["fits_ok"] is True)
        chk(f"{look_name}_grad_reported", x["max_abs_grad"] <= 1e-4, x["max_abs_grad"])

    names = sorted(looks, key=lambda n: looks[n]["dBrier_raw_p"])
    m = 3
    running = 0.0
    holm = {}
    for i, n in enumerate(names):
        adj = min(1.0, (m - i) * looks[n]["dBrier_raw_p"])
        running = max(running, adj)
        holm[n] = running
    for n in names:
        x = looks[n]
        chk(f"holm_{n}", abs(holm[n] - x["dBrier_holm_p"]) < 1e-12)
        exp_shape = bool(x["dBrier"] < 0 and x["dBrier_ci"][1] < 0 and
                         holm[n] < 0.05 and x["both_folds_same_sign"])
        chk(f"shape_{n}", exp_shape == x["meets_shape_criterion"], x["meets_shape_criterion"])
        chk(f"ci_guard_{n}", x["ci_guard_adjusted"] is False)
        chk(f"ci_contains_effect_{n}", x["dBrier_ci"][0] < x["dBrier"] < x["dBrier_ci"][1])
    chk("shape_count_consistent",
        r["n_shape_met"] == sum(1 for x in looks.values() if x["meets_shape_criterion"]))
    chk("shape_count_zero", r["n_shape_met"] == 0, r["n_shape_met"])

    rows = [json.loads(L) for L in _find("ledger_rows_616.json").read_text().splitlines() if L.strip()]
    chk("ledger_rows_3", len(rows) == 3, len(rows))
    chk("ledger_all_sample", all(rw["sample_id"] == SAMPLE_ID for rw in rows))
    variants = {rw["variant"]: rw for rw in rows}
    for look_name, _ in LOOKS:
        var = look_name + "_dBrier_vs_baseline"
        chk(f"ledger_row_{look_name}", var in variants)
        if var in variants:
            rw = variants[var]
            x = looks[look_name]
            chk(f"ledger_effect_{look_name}", abs(rw["effect"] - x["dBrier"]) < 1e-15)
            chk(f"ledger_n_{look_name}", rw["n"] == x["n"] == EXPECT_N[look_name])
            chk(f"ledger_round_{look_name}", rw["round"] == "616")
            chk(f"ledger_ci_{look_name}", rw["ci"][0] < rw["effect"] < rw["ci"][1])

    n_pass = sum(c["pass"] for c in checks)
    summary = {"checks_total": len(checks), "checks_pass": int(n_pass),
               "checks_fail": int(len(checks) - n_pass),
               "failed": [c for c in checks if not c["pass"]]}
    (OUT / "verification.json").write_text(json.dumps({"summary": summary, "checks": checks}, indent=2))
    print(json.dumps(summary, indent=2))
    assert n_pass == len(checks), "verification failed"
    print(f"ALL {len(checks)} VERIFICATION CHECKS PASS")


if __name__ == "__main__":
    main()
