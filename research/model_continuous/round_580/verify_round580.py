#!/usr/bin/env python3
"""Independent verification for round 580 (fresh 2026-27 sharp tape alternate
player-prop ladder walk-forward). Re-derives counts, folds, panel integrity,
outcome rule, baseline/challenger fits and predictions, Brier/log-loss
arithmetic, game-cluster bootstrap CI/raw-p, Holm adjustment, shape flags,
ledger rows and leakage guards from the saved panel and test predictions."""
from __future__ import annotations

import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
IN = Path(os.environ["AGENT37_INPUT_DIR"]) if os.environ.get("AGENT37_INPUT_DIR") else ROOT
OUT = Path(os.environ["AGENT37_OUTPUT_DIR"]) if os.environ.get("AGENT37_OUTPUT_DIR") else ROOT
SAMPLE_ID = "sharp_player_ladders_microstructure_singlewf_2026"
SEED = 20261280
B_BOOT = 2000
MARKETS = [
    "nba_player_points_alternate", "nba_player_rebounds_alternate",
    "nba_player_assists_alternate", "nba_player_threes_alternate",
    "nfl_player_pass_yds_alternate", "nfl_player_reception_yds_alternate",
    "nfl_player_receptions_alternate", "nfl_player_rush_yds_alternate",
    "nhl_player_shots_on_goal_alternate",
]
REF_MARKET = "nba_player_points_alternate"
MARKET_DUMMIES = [m for m in MARKETS if m != REF_MARKET]
LOOKS = [
    ("look1_tail_curvature", "logit_sq"),
    ("look2_cross_book_dispersion", "disp"),
    ("look3_ladder_depth", "ladder_len"),
]
EXPECT = {
    "look1_tail_curvature": dict(factor="logit_sq", n=55871, games=121, fold1=31262, fold2=24609, panel_rows=81817),
    "look2_cross_book_dispersion": dict(factor="disp", n=47692, games=121, fold1=26523, fold2=21169, panel_rows=70294),
    "look3_ladder_depth": dict(factor="ladder_len", n=55871, games=121, fold1=31262, fold2=24609, panel_rows=81817),
}
FOLDS = [
    (1, "2026-12-18", "2026-12-19", "2026-12-22"),
    (2, "2026-12-22", "2026-12-23", "2026-12-26"),
]
checks = []


def chk(name, cond, detail=""):
    checks.append({"name": name, "pass": bool(cond), "detail": str(detail)})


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


def cluster_boot(d, gids, rng):
    df = pd.DataFrame({"g": gids, "d": d})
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


def sm_label(d):
    return (d["sport"].astype(str) + "_" + d["market"].astype(str)).to_numpy()


def design(d, sm, point_mu, point_sd):
    L = logit(d["p_raw"].to_numpy(float))
    point = d["point"].to_numpy(float)
    cols = [np.ones(len(d)), L]
    zp = np.array([(point[i] - point_mu[sm[i]]) / point_sd[sm[i]] for i in range(len(d))], dtype=float)
    cols.append(zp)
    for m in MARKET_DUMMIES:
        cols.append((sm == m).astype(float))
    return np.column_stack(cols)


def main():
    r = json.loads((IN / "result.json").read_text())
    meta = json.loads((IN / "extract_meta.json").read_text())
    panel = pd.read_csv(IN / "player_ladder_panel_580.csv")
    preds = pd.read_csv(IN / "test_preds.csv")
    panel["sport"] = panel["sport"].astype(str)
    panel["market"] = panel["market"].astype(str)
    panel["event_id"] = panel["event_id"].astype(str)
    panel["pt_date"] = panel["pt_date"].astype(str)
    panel["gid"] = panel["sport"] + ":" + panel["event_id"]
    panel["logit_sq"] = logit(panel["p_raw"].to_numpy(float)) ** 2
    preds["gid"] = preds["gid"].astype(str)
    preds["look"] = preds["look"].astype(str)

    chk("sample_id", r["sample_id"] == SAMPLE_ID)
    chk("looks_registered_3", r["looks_registered"] == 3)
    chk("promotion_false", r["promotion"] is False)
    chk("counts_zero_real_kalshi", r["counts"]["exposed_real_kalshi_comparisons"] == 0)
    chk("counts_zero_prospective", r["counts"]["prospective_legs"] == 0)
    chk("counts_zero_heldout", r["counts"]["held_out_oos"] == 0)
    chk("counts_zero_clock", r["counts"]["clock_snapshots"] == 0)
    chk("counts_zero_promotions", r["counts"]["promotions"] == 0)
    chk("fits_ok", r["fits_ok"] is True)
    chk("max_abs_grad", r["max_abs_grad"] <= 1e-4, r["max_abs_grad"])
    chk("test_rows_total", r["test_rows_total_across_looks"] == 55871 + 47692 + 55871)
    chk("counts_rows_match", r["counts"]["exposed_bookmaker_close_proxy_rows"] == 55871 + 47692 + 55871)

    # panel integrity
    chk("panel_rows", len(panel) == 81817, len(panel))
    chk("panel_events", panel["gid"].nunique() == 183, panel["gid"].nunique())
    chk("panel_sport_market_counts", panel.groupby(["sport", "market"]).size().to_dict() ==
        {("nba", "player_assists_alternate"): 9186, ("nba", "player_points_alternate"): 31229,
         ("nba", "player_rebounds_alternate"): 13546, ("nba", "player_threes_alternate"): 6969,
         ("nfl", "player_pass_yds_alternate"): 1509, ("nfl", "player_reception_yds_alternate"): 5201,
         ("nfl", "player_receptions_alternate"): 2470, ("nfl", "player_rush_yds_alternate"): 2213,
         ("nhl", "player_shots_on_goal_alternate"): 9494},
        panel.groupby(["sport", "market"]).size().to_dict())
    chk("panel_sport_events", panel.groupby("sport")["gid"].nunique().to_dict() == {"nba": 85, "nfl": 22, "nhl": 76})
    chk("panel_unique_keys", int(panel.duplicated(["sport", "event_id", "player", "market", "point"]).sum()) == 0)
    chk("panel_gid_single_date", bool((panel.groupby("gid")["pt_date"].nunique() == 1).all()))
    chk("panel_y_binary", set(np.unique(panel["y"].astype(int))) == {0, 1})
    chk("panel_p_range", bool(((panel["p_raw"] > 0) & (panel["p_raw"] < 1)).all()))
    chk("panel_point_half_integer", bool(np.allclose(panel["point"].to_numpy(float) % 1.0, 0.5)))
    chk("panel_no_ties", bool((panel["actual"].to_numpy(float) != panel["point"].to_numpy(float)).all()))
    chk("panel_y_rule", np.array_equal((panel["actual"].to_numpy(float) > panel["point"].to_numpy(float)).astype(int),
                                       panel["y"].to_numpy(int)))
    chk("panel_disp_missing_rule", bool((panel["disp"].notna().to_numpy() == (panel["nbooks"].to_numpy() >= 2)).all()))
    lad = panel.groupby(["sport", "event_id", "player", "market"])["point"].transform("nunique")
    chk("panel_ladder_len_rule", np.array_equal(lad.to_numpy(int), panel["ladder_len"].to_numpy(int)))
    chk("panel_nbooks_ge1", bool((panel["nbooks"].to_numpy() >= 1).all()))

    # fold counts
    tr1 = panel[panel["pt_date"] <= "2026-12-18"]
    t1 = panel[(panel["pt_date"] >= "2026-12-19") & (panel["pt_date"] <= "2026-12-22")]
    t2 = panel[panel["pt_date"] >= "2026-12-23"]
    chk("fold_train1", len(tr1) == 25946 and tr1["gid"].nunique() == 62, (len(tr1), tr1["gid"].nunique()))
    chk("fold_test1", len(t1) == 31262 and t1["gid"].nunique() == 76, (len(t1), t1["gid"].nunique()))
    chk("fold_test2", len(t2) == 24609 and t2["gid"].nunique() == 45, (len(t2), t2["gid"].nunique()))
    chk("fold_pooled_test", len(t1) + len(t2) == 55871 and len(set(t1["gid"]) | set(t2["gid"])) == 121)
    chk("fold_no_overlap", len(set(tr1["pt_date"]) & set(t1["pt_date"])) == 0 and
        len(set(tr1["gid"]) & set(t1["gid"])) == 0 and len(set(t1["gid"]) & set(t2["gid"])) == 0)

    # meta agreement
    chk("meta_rows", meta["panel_rows"] == 81817)
    chk("meta_games", meta["panel_games"] == 183)
    chk("meta_exclusions", meta["exclusions_total"] == 1439, meta["exclusions_total"])
    chk("meta_excl_reason", meta["exclusions_by_reason"] ==
        {"player_absent": 1237, "dnp_or_empty_stats": 184, "ambiguous_name": 18}, meta["exclusions_by_reason"])
    chk("meta_rung_rows", meta["rung_rows_before_outcome"] == 83256)
    chk("meta_events_before", meta["events_before_outcome"] == 183)
    chk("meta_per_book", meta["per_book_quotes"] == 371177)
    chk("meta_disp_rows", meta["factor_describe"]["disp"]["n"] == 70294)
    chk("meta_rows_by_fold", meta["rows_by_fold_bucket"] ==
        {"train1_le_2026-12-18": 25946, "test1_2026-12-19_to_12-22": 31262, "test2_ge_2026-12-23": 24609})
    chk("meta_games_by_fold", meta["games_by_fold_bucket"] ==
        {"train1_le_2026-12-18": 62, "test1_2026-12-19_to_12-22": 76, "test2_ge_2026-12-23": 45})
    chk("meta_test_look_counts", meta["test_look_counts"] ==
        {"look1_all": {"n": 55871, "games": 121}, "look2_disp": {"n": 47692, "games": 121},
         "look3_all": {"n": 55871, "games": 121}}, meta["test_look_counts"])
    chk("meta_stat_src", meta["stat_src"] == {"nba_box": 60930, "nfl_week_csv": 11393, "nhl_box_parquet": 9494})
    for sp in ("nba", "nfl", "nhl"):
        chk(f"meta_outcome_matched_{sp}", meta["outcome_match"][sp]["matched"] == meta["outcome_match"][sp]["events"])
        chk(f"meta_outcome_unmatched_{sp}", meta["outcome_match"][sp]["unmatched"] == 0)

    # leakage guards
    for c in ("disp", "ladder_len"):
        cc = float(panel[c].corr(panel["y"]))
        chk(f"corr_y_pooled_guard_{c}", abs(cc) < 0.25, cc)
        chk(f"corr_y_pooled_reported_{c}", abs(cc - r["factor_corr_with_y"][f"pooled:{c}"]) < 1e-12, cc)
        for cat in MARKETS:
            subc = panel[(panel["sport"] + "_" + panel["market"]) == cat]
            cc2 = float(subc[c].corr(subc["y"]))
            chk(f"corr_y_{cat}_guard_{c}", abs(cc2) < 0.25, cc2)
            chk(f"corr_y_{cat}_reported_{c}", abs(cc2 - r["factor_corr_with_y"][f"{cat}:{c}"]) < 1e-12)
    chk("corr_y_p_raw", abs(float(panel["p_raw"].corr(panel["y"])) - 0.6680053472771478) < 1e-9)
    lsq = float(panel["logit_sq"].corr(panel["y"]))
    chk("corr_y_logit_sq_reported", abs(lsq - r["factor_corr_with_y"]["pooled:logit_sq"]) < 1e-12)
    chk("corr_logit_sq_vs_logit_p", abs(float(panel["logit_sq"].corr(pd.Series(logit(panel["p_raw"].to_numpy(float)))))
                                           - r["factor_corr_with_y"]["pooled:logit_sq_vs_logit_p"]) < 1e-12)

    chk("preds_rows_total", len(preds) == 55871 + 47692 + 55871, len(preds))

    for i, (look_name, factor) in enumerate(LOOKS):
        ex = EXPECT[look_name]
        x = r["looks"][look_name]
        chk(f"{look_name}_factor", ex["factor"] == factor and x["factor"] == factor)
        look_panel = panel[panel[factor].notna()].reset_index(drop=True)
        tp = look_panel[look_panel["pt_date"] >= "2026-12-19"].reset_index(drop=True)
        chk(f"{look_name}_n", len(tp) == ex["n"] == x["n"], (len(tp), x["n"]))
        chk(f"{look_name}_games", tp["gid"].nunique() == ex["games"] == x["games"])
        chk(f"{look_name}_panel_rows", x["panel_rows"] == ex["panel_rows"] == len(look_panel),
            (x["panel_rows"], ex["panel_rows"], len(look_panel)))
        sub = preds[preds["look"] == look_name].reset_index(drop=True)
        chk(f"{look_name}_preds_rows", len(sub) == ex["n"], len(sub))
        chk(f"{look_name}_preds_gid_align", np.array_equal(sub["gid"].to_numpy(), tp["gid"].to_numpy()))
        chk(f"{look_name}_preds_y_align", np.array_equal(sub["y"].to_numpy(int), tp["y"].to_numpy(int)))
        chk(f"{look_name}_preds_factor_align",
            np.max(np.abs(sub[f"factor_{factor}"].to_numpy(float) - tp[factor].to_numpy(float))) < 1e-12)

        p_base = np.full(len(tp), np.nan)
        p_chal = np.full(len(tp), np.nan)
        maxg = 0.0
        for fid, tr_end, te_start, te_end in FOLDS:
            trm = (look_panel["pt_date"] <= tr_end).to_numpy()
            tem = ((tp["pt_date"] >= te_start) & (tp["pt_date"] <= te_end)).to_numpy()
            chk(f"{look_name}_f{fid}_tr_rows",
                int(trm.sum()) > 0 and int(tem.sum()) == (ex["fold1"] if fid == 1 else ex["fold2"]),
                (int(trm.sum()), int(tem.sum())))
            ytr = look_panel.loc[trm, "y"].to_numpy(float)
            xtr = look_panel.loc[trm, factor].to_numpy(float)
            mu = float(np.nanmean(xtr)); sd = float(np.nanstd(xtr, ddof=0))
            z_all = (look_panel[factor].to_numpy(float) - mu) / sd
            tr_df = look_panel.loc[trm]
            sm_tr = sm_label(tr_df)
            point_mu, point_sd = {}, {}
            for m in MARKET_DUMMIES + [REF_MARKET]:
                v = tr_df[sm_tr == m]["point"].to_numpy(float)
                point_mu[m] = float(np.mean(v))
                point_sd[m] = float(np.std(v, ddof=0))
            Xtr_b = design(tr_df, sm_tr, point_mu, point_sd)
            Xte_b = design(tp.loc[tem], sm_label(tp.loc[tem]), point_mu, point_sd)
            b_b, g_b = fit_logistic(Xtr_b, ytr)
            maxg = max(maxg, g_b)
            p_base[tem] = sigmoid(Xte_b @ b_b)
            te_idx = np.where((look_panel["pt_date"] >= te_start).to_numpy() &
                              (look_panel["pt_date"] <= te_end).to_numpy())[0]
            chk(f"{look_name}_f{fid}_te_align", len(te_idx) == int(tem.sum()))
            Xtr = np.column_stack([Xtr_b, z_all[trm]])
            Xte = np.column_stack([Xte_b, z_all[te_idx]])
            b_c, g_c = fit_logistic(Xtr, ytr)
            maxg = max(maxg, g_c)
            p_chal[tem] = sigmoid(Xte @ b_c)
        chk(f"{look_name}_reported_grad", maxg <= 1e-4, maxg)
        chk(f"{look_name}_base_repro", np.max(np.abs(p_base - sub["p_base"].to_numpy(float))) < 1e-9,
            float(np.max(np.abs(p_base - sub["p_base"].to_numpy(float)))))
        chk(f"{look_name}_chal_repro", np.max(np.abs(p_chal - sub["p_chal"].to_numpy(float))) < 1e-9,
            float(np.max(np.abs(p_chal - sub["p_chal"].to_numpy(float)))))
        yt = sub["y"].to_numpy(float)
        chk(f"{look_name}_brier_base", abs(brier(p_base, yt) - x["brier_base"]) < 1e-12)
        chk(f"{look_name}_brier_chal", abs(brier(p_chal, yt) - x["brier_chal"]) < 1e-12)
        db = (p_chal - yt) ** 2 - (p_base - yt) ** 2
        chk(f"{look_name}_dBrier", abs(float(np.mean(db)) - x["dBrier"]) < 1e-12)
        dl = (-(yt * np.log(np.clip(p_chal, 1e-12, 1 - 1e-12)) + (1 - yt) * np.log(np.clip(1 - p_chal, 1e-12, 1 - 1e-12)))
              + (yt * np.log(np.clip(p_base, 1e-12, 1 - 1e-12)) + (1 - yt) * np.log(np.clip(1 - p_base, 1e-12, 1 - 1e-12))))
        chk(f"{look_name}_dLogLoss", abs(float(np.mean(dl)) - x["dLogLoss"]) < 1e-12)
        rng = np.random.default_rng(SEED + i + 1)
        lo, hi, pv = cluster_boot(db, sub["gid"].astype(str).to_numpy(), rng)
        chk(f"{look_name}_ci_lo", abs(lo - x["dBrier_ci"][0]) < 1e-12, (lo, x["dBrier_ci"][0]))
        chk(f"{look_name}_ci_hi", abs(hi - x["dBrier_ci"][1]) < 1e-12, (hi, x["dBrier_ci"][1]))
        chk(f"{look_name}_raw_p", abs(pv - x["dBrier_raw_p"]) < 1e-12, (pv, x["dBrier_raw_p"]))
        lo2, hi2, pv2 = cluster_boot(dl, sub["gid"].astype(str).to_numpy(), rng)
        chk(f"{look_name}_ll_ci_lo", abs(lo2 - x["dLogLoss_ci"][0]) < 1e-12)
        chk(f"{look_name}_ll_ci_hi", abs(hi2 - x["dLogLoss_ci"][1]) < 1e-12)
        chk(f"{look_name}_ll_raw_p", abs(pv2 - x["dLogLoss_raw_p"]) < 1e-12)
        for fid in (1, 2):
            m = sub["fold"].to_numpy() == fid
            chk(f"{look_name}_fold{fid}_reported", abs(x["by_fold"][str(fid)]["dBrier"] - float(np.mean(db[m]))) < 1e-12)
            chk(f"{look_name}_fold{fid}_n", x["by_fold"][str(fid)]["n"] == int(m.sum()))
        for cat, v in x["by_sport_market"].items():
            m = sub["sport_market"].astype(str).to_numpy() == cat
            chk(f"{look_name}_sm_{cat}_n", v["n"] == int(m.sum()))
            chk(f"{look_name}_sm_{cat}_dBrier", abs(v["dBrier"] - float(np.mean(db[m]))) < 1e-12)
        chk(f"{look_name}_same_sign_flag",
            x["both_folds_same_sign"] == bool(x["by_fold"]["1"]["dBrier"] * x["by_fold"]["2"]["dBrier"] > 0))
        dt = x["descriptive_terciles"]
        chk(f"{look_name}_terc_n_total", sum(v["n"] for v in dt["terciles"].values()) == ex["n"])

    looks = r["looks"]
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
        exp_shape = bool((x["dBrier_ci"][1] < 0 or x["dBrier_ci"][0] > 0)
                         and holm[n] < 0.05 and x["both_folds_same_sign"] and x["dBrier"] < 0)
        chk(f"shape_{n}", exp_shape == x["meets_shape_criterion"], x["meets_shape_criterion"])
        chk(f"ci_guard_{n}", x["ci_guard_adjusted"] is False)
        chk(f"ci_contains_effect_{n}", x["dBrier_ci"][0] < x["dBrier"] < x["dBrier_ci"][1])
    chk("no_shape_met", any(x["meets_shape_criterion"] for x in looks.values()) is False)
    chk("all_holm_ge_005", all(holm[n] >= 0.05 for n in names))

    rows = [json.loads(L) for L in (IN / "ledger_rows_580.json").read_text().splitlines() if L.strip()]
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
            chk(f"ledger_n_{look_name}", rw["n"] == x["n"] == EXPECT[look_name]["n"])
            chk(f"ledger_round_{look_name}", rw["round"] == "580")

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
