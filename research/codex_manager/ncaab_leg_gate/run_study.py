"""Read-only preregistered evaluation for scout-2026-12-02-161:
NCAAB leg gate — model vs market-normal calibration.
Fits ONLY on 2024-2026 regular games; evaluates 2026-27 (full and clean post-Dec-2 slice).
Never modifies data/cbb/ or research/cbb/. Zero Kalshi calls. Zero live DB access.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import norm

REPO = Path("/workspace/master-betting")
sys.path.insert(0, str(REPO / "research" / "cbb"))
import model as cbb_model  # read-only import

DATA = REPO / "data" / "cbb"
OUT = REPO / "research" / "codex_manager" / "ncaab_leg_gate"
OUT.mkdir(parents=True, exist_ok=True)


def wilson_ci(k: int, n: int, z: float = 1.959963984540054):
    if n == 0:
        return [None, None]
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / denom
    return [float(max(0.0, center - half)), float(min(1.0, center + half))]


def log_loss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())


def brier(p, y):
    p = np.asarray(p, float)
    y = np.asarray(y, float)
    return float(((p - y) ** 2).mean())


def ols_with_cluster_se(X, y, clusters):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    Xd = np.column_stack([np.ones(len(X)), X])
    b = np.linalg.lstsq(Xd, y, rcond=None)[0]
    r = y - Xd @ b
    XtX_inv = np.linalg.inv(Xd.T @ Xd)
    se_ols = np.sqrt(np.diag(XtX_inv) * np.var(r, ddof=Xd.shape[1]))
    # CR0/CR1 date-cluster SE
    uniq = np.unique(clusters)
    G = len(uniq)
    meat = np.zeros((Xd.shape[1], Xd.shape[1]))
    for c in uniq:
        m = (clusters == c)
        sc = Xd[m].T @ r[m]
        meat += np.outer(sc, sc)
    dof = (G / max(G - 1, 1)) * ((len(y) - 1) / max(len(y) - Xd.shape[1], 1))
    cov_cl = dof * (XtX_inv @ meat @ XtX_inv)
    se_cl = np.sqrt(np.diag(cov_cl))
    return b, se_ols, se_cl, float(np.std(r))


def eval_rule(df, p_col, mask, name, n_days):
    sub = df.loc[mask].copy()
    n = int(len(sub))
    if n == 0:
        return dict(rule=name, n_eligible=0, n_days=int(n_days), eligible_per_day=0.0)
    p = sub[p_col].to_numpy(float)
    y = (sub["margin"].to_numpy(float) > 0).astype(float)
    fav_home = p >= 0.5
    p_fav = np.where(fav_home, p, 1.0 - p)
    y_fav = np.where(fav_home, y, 1.0 - y)
    k = int(round(y_fav.sum()))
    hit = float(y_fav.mean())
    pred = float(p_fav.mean())
    bins = {}
    for lo, hi in [(0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.01)]:
        bm = (p_fav >= lo) & (p_fav < hi)
        bn = int(bm.sum())
        lbl = f"[{lo:.2f},{min(hi,1.0):.2f}{']' if hi>1 else ')'}"
        if bn > 0:
            bk = int(round(y_fav[bm].sum()))
            bins[lbl] = dict(
                n=bn,
                pred=round(float(p_fav[bm].mean()), 4),
                obs=round(float(y_fav[bm].mean()), 4),
                gap=round(float(y_fav[bm].mean() - p_fav[bm].mean()), 4),
                wilson_95=[round(x, 4) for x in wilson_ci(bk, bn)],
            )
        else:
            bins[lbl] = dict(n=0)
    return dict(
        rule=name,
        n_eligible=n,
        n_days=int(n_days),
        eligible_per_day=round(n / max(n_days, 1), 2),
        hits=k,
        hit_rate=round(hit, 4),
        wilson_95=[round(x, 4) for x in wilson_ci(k, n)],
        mean_pred=round(pred, 4),
        cal_gap_obs_minus_pred=round(hit - pred, 4),
        exp_misses_per_20=round(20.0 * (1.0 - pred), 3),
        obs_misses_per_20=round(20.0 * (1.0 - hit), 3),
        bins=bins,
    )


def date_cluster_boot_diff(df, mask_x, p_col_x, mask_a, p_col_a, B=4000, seed=20261223):
    # Paired date-cluster bootstrap of hit_rate(X) - hit_rate(A)
    days = np.sort(df["game_day"].unique())
    day_to_stats = {}
    y_home = (df["margin"].to_numpy(float) > 0).astype(float)
    px = df[p_col_x].to_numpy(float)
    pa = df[p_col_a].to_numpy(float)
    yx = np.where(px >= 0.5, y_home, 1.0 - y_home)
    ya = np.where(pa >= 0.5, y_home, 1.0 - y_home)
    mx = np.asarray(mask_x, bool)
    ma = np.asarray(mask_a, bool)
    gday = df["game_day"].to_numpy()
    kx_arr = np.zeros(len(days))
    nx_arr = np.zeros(len(days))
    ka_arr = np.zeros(len(days))
    na_arr = np.zeros(len(days))
    for i, d in enumerate(days):
        dm = gday == d
        mxd = dm & mx
        mad = dm & ma
        kx_arr[i] = yx[mxd].sum()
        nx_arr[i] = mxd.sum()
        ka_arr[i] = ya[mad].sum()
        na_arr[i] = mad.sum()
    if nx_arr.sum() == 0 or na_arr.sum() == 0:
        return dict(diff=None, ci_95=[None, None], p_gt_0=None, p_ge_002=None, n_days=len(days))
    obs_diff = (kx_arr.sum() / nx_arr.sum()) - (ka_arr.sum() / na_arr.sum())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(days), size=(B, len(days)))
    nx_b = nx_arr[idx].sum(axis=1)
    na_b = na_arr[idx].sum(axis=1)
    ok = (nx_b > 0) & (na_b > 0)
    diffs = (kx_arr[idx][ok].sum(axis=1) / nx_b[ok]) - (ka_arr[idx][ok].sum(axis=1) / na_b[ok])
    lo, hi = np.quantile(diffs, [0.025, 0.975])
    return dict(
        diff=round(float(obs_diff), 4),
        ci_95=[round(float(lo), 4), round(float(hi), 4)],
        p_gt_0=round(float((diffs > 0).mean()), 4),
        p_ge_002=round(float((diffs >= 0.02).mean()), 4),
        n_days=int(len(days)),
        B=int(ok.sum()),
    )


def evaluate_cohort(df, label):
    df = df.copy()
    df = df[df["margin"] != 0].copy()  # safety; basketball has no ties
    n_games = int(len(df))
    n_days = int(df["game_day"].nunique())
    y = (df["margin"].to_numpy(float) > 0).astype(float)
    b, se_ols, se_cl, resid_sd = ols_with_cluster_se(
        df[["mean_margin", "close_margin"]].to_numpy(float),
        df["margin"].to_numpy(float),
        df["game_day"].to_numpy(),
    )
    pm = df["p_model"].to_numpy(float)
    pc = df["p_close"].to_numpy(float)
    pb = df["p_blend"].to_numpy(float)
    mask_A = np.maximum(pm, 1.0 - pm) >= 0.80
    mask_B = np.maximum(pc, 1.0 - pc) >= 0.80
    mask_C = ((pm >= 0.80) & (pc >= 0.80)) | ((pm <= 0.20) & (pc <= 0.20))
    mask_D = np.maximum(pb, 1.0 - pb) >= 0.80

    # For Rule C, both agree on favorite direction, so p_close and p_model share side.
    # Evaluate Rule C calibration against both p_model (what model claimed) and p_close (market-normal).
    resA = eval_rule(df, "p_model", mask_A, "A_model_ge_80", n_days)
    resB = eval_rule(df, "p_close", mask_B, "B_close_norm_ge_80", n_days)
    resC_vs_close = eval_rule(df, "p_close", mask_C, "C_both_ge_80_pred_close", n_days)
    resC_vs_model = eval_rule(df, "p_model", mask_C, "C_both_ge_80_pred_model", n_days)
    resD = eval_rule(df, "p_blend", mask_D, "D_blend_w15_ge_80", n_days)

    nA = resA["n_eligible"]
    for r in (resA, resB, resC_vs_close, resC_vs_model, resD):
        r["eligible_pct_of_A"] = round(100.0 * r["n_eligible"] / nA, 1) if nA else None

    diff_CA = date_cluster_boot_diff(df, mask_C, "p_close", mask_A, "p_model")
    diff_BA = date_cluster_boot_diff(df, mask_B, "p_close", mask_A, "p_model")
    diff_DA = date_cluster_boot_diff(df, mask_D, "p_blend", mask_A, "p_model")

    # Also no_ties sensitivity for model vs close
    pm_nt = df["p_model_noties"].to_numpy(float)
    pc_nt = df["p_close_noties"].to_numpy(float)
    mask_A_nt = np.maximum(pm_nt, 1.0 - pm_nt) >= 0.80
    mask_C_nt = ((pm_nt >= 0.80) & (pc_nt >= 0.80)) | ((pm_nt <= 0.20) & (pc_nt <= 0.20))

    # Disagreements where model says >=0.80 but close <0.80 (dropped by gate C)
    mask_dropped = mask_A & (~mask_C)
    res_dropped = eval_rule(df, "p_model", mask_dropped, "A_only_dropped_by_C", n_days)

    # Disagreements where close says >=0.80 but model <0.80 (missed by A, included in B)
    mask_B_only = mask_B & (~mask_C)
    res_B_only = eval_rule(df, "p_close", mask_B_only, "B_only_not_in_A", n_days)

    return dict(
        cohort=label,
        n_games=n_games,
        n_days=n_days,
        date_min=str(df["game_day"].min()) if n_games else None,
        date_max=str(df["game_day"].max()) if n_games else None,
        ols_margin=dict(
            intercept=round(float(b[0]), 4),
            b_model=round(float(b[1]), 4),
            b_model_se_ols=round(float(se_ols[1]), 4),
            b_model_se_date_cluster=round(float(se_cl[1]), 4),
            b_close=round(float(b[2]), 4),
            b_close_se_ols=round(float(se_ols[2]), 4),
            b_close_se_date_cluster=round(float(se_cl[2]), 4),
            resid_sd=round(resid_sd, 4),
        ),
        close_resid_sd=round(float((df["margin"] - df["close_margin"]).std()), 4),
        model_resid_sd=round(float((df["margin"] - df["mean_margin"]).std()), 4),
        overall_scores=dict(
            ll_model=round(log_loss(pm, y), 5),
            ll_close=round(log_loss(pc, y), 5),
            ll_blend_w15=round(log_loss(pb, y), 5),
            brier_model=round(brier(pm, y), 5),
            brier_close=round(brier(pc, y), 5),
            brier_blend_w15=round(brier(pb, y), 5),
        ),
        rules=dict(
            A=resA,
            B=resB,
            C_vs_close=resC_vs_close,
            C_vs_model=resC_vs_model,
            D=resD,
            A_only_dropped_by_C=res_dropped,
            B_only_not_in_A=res_B_only,
        ),
        paired_diffs_date_cluster=dict(
            C_minus_A=diff_CA,
            B_minus_A=diff_BA,
            D_minus_A=diff_DA,
        ),
        noties_sensitivity=dict(
            n_A=int(mask_A_nt.sum()),
            n_C=int(mask_C_nt.sum()),
            hit_A=round(float(np.where(pm_nt[mask_A_nt] >= 0.5, y[mask_A_nt], 1 - y[mask_A_nt]).mean()), 4) if mask_A_nt.any() else None,
            hit_C=round(float(np.where(pc_nt[mask_C_nt] >= 0.5, y[mask_C_nt], 1 - y[mask_C_nt]).mean()), 4) if mask_C_nt.any() else None,
        ),
    )


def main():
    print("=== STEP 1: Repro scout diag on oos_predictions.parquet (2025+2026) ===", flush=True)
    oos = pd.read_parquet(DATA / "oos_predictions.parquet")
    oos_r = oos[oos.final & oos.margin.notna() & oos.home_spread.notna() & (oos.min_games >= 5)].copy()
    oos_r["close_margin"] = -oos_r["home_spread"].astype(float)
    sd_oos_repro = float((oos_r["margin"] - oos_r["close_margin"]).std())
    b_r, se_r, _, _ = ols_with_cluster_se(
        oos_r[["mean_margin", "close_margin"]].to_numpy(float),
        oos_r["margin"].to_numpy(float),
        oos_r["game_day"].to_numpy(),
    )
    repro = dict(
        n=int(len(oos_r)),
        close_resid_sd=round(sd_oos_repro, 4),
        model_resid_sd=round(float((oos_r["margin"] - oos_r["mean_margin"]).std()), 4),
        b_model=round(float(b_r[1]), 4),
        b_model_se=round(float(se_r[1]), 4),
        b_close=round(float(b_r[2]), 4),
        b_close_se=round(float(se_r[2]), 4),
        ll_model=round(log_loss(oos_r["p_home_win"], (oos_r["margin"] > 0).astype(float)), 5),
        ll_close=round(log_loss(norm.cdf(oos_r["close_margin"] / sd_oos_repro), (oos_r["margin"] > 0).astype(float)), 5),
    )
    print("repro:", json.dumps(repro), flush=True)

    print("=== STEP 2: Fit sd_close and sd_blend strictly on 2024-2026 regular games ===", flush=True)
    cal_all = json.loads((DATA / "production_calibration.json").read_text())
    cal = cal_all["targets"]["margin"]
    feat_saved = pd.read_parquet(DATA / "features.parquet")
    cl = pd.read_parquet(DATA / "closing_lines.parquet")[["game_id", "season", "book", "phase", "home_spread", "fetched_at"]]
    cl = cl[cl.home_spread.notna()].copy()

    train = feat_saved[feat_saved.season.isin([2024, 2025, 2026]) & feat_saved.final & feat_saved.margin.notna() & (feat_saved.min_games >= 5)].copy()
    train = train.merge(cl[["game_id", "home_spread"]], on="game_id", how="inner")
    train["close_margin"] = -train["home_spread"].astype(float)
    train["mean_margin"] = cal["intercept"] + cal["slope"] * train["raw_margin"].astype(float)
    train["blend_margin"] = 0.15 * train["mean_margin"] + 0.85 * train["close_margin"]
    sd_model = float(cal["residual_groups"]["regular"]["sd"])
    sd_close = float((train["margin"] - train["close_margin"]).std())
    sd_blend = float((train["margin"] - train["blend_margin"]).std())
    fit_params = dict(
        train_seasons=[2024, 2025, 2026],
        train_n_regular_with_close=int(len(train)),
        train_by_season={int(k): int(v) for k, v in train.groupby("season").size().items()},
        cal_intercept=cal["intercept"],
        cal_slope=cal["slope"],
        sd_model_regular=sd_model,
        sd_close_2024_2026=sd_close,
        w_blend_fixed=0.15,
        sd_blend_2024_2026=sd_blend,
        model_cal_train_n=cal_all["n_games"],
        model_cal_train_seasons=cal_all["training_seasons"],
    )
    # Check close residual sd by |close| bin on 2024-2026 (diagnostic only, held flat!)
    train["cbin"] = pd.cut(train["close_margin"].abs(), [0, 3, 6, 9, 12, 15, 20, 60])
    fit_params["train_close_sd_by_abs_spread"] = {
        str(k): dict(n=int(g.size), sd=round(float(g.std()), 3))
        for k, g in (train["margin"] - train["close_margin"]).groupby(train["cbin"], observed=True)
    }
    print("fit_params:", json.dumps({k: v for k, v in fit_params.items() if k != "train_close_sd_by_abs_spread"}), flush=True)

    print("=== STEP 3: Read-only 2026-27 RatingEngine extension through 2026-12-22 ===", flush=True)
    games = pd.read_parquet(DATA / "games.parquet")
    players = pd.read_parquet(DATA / "participation.parquet")
    engine = cbb_model.RatingEngine(games, players)
    asof = "2026-12-22"
    rows_2027 = []
    for season in [2023, 2024, 2025, 2026, 2027]:
        sg = games[(games.season == season) & (games.game_day <= asof)]
        if season < 2027:
            end_day = (pd.Timestamp(asof) + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
            engine.previous = engine.fit(int(season), end_day, sg[sg.final])
            print(f"  fitted end-of-season {season} (n_final={int(sg.final.sum())})", flush=True)
        else:
            for day, today in sg.groupby("game_day", sort=True):
                before = sg[(sg.game_day < day) & sg.final]
                rating = engine.fit(int(season), day, before)
                for game in today.itertuples(index=False):
                    rows_2027.append(dict(game_id=game.game_id, **engine.predict(rating, game)))
            print(f"  predicted season 2027 rows={len(rows_2027)} through {asof}", flush=True)

    ext27 = games[games.season == 2027].merge(pd.DataFrame(rows_2027), on="game_id", how="inner", validate="one_to_one")
    ext27["margin"] = ext27["home_score"] - ext27["away_score"]

    # Parity check against saved data/cbb/features.parquet through 2026-12-01
    saved27 = feat_saved[(feat_saved.season == 2027) & (feat_saved.game_day <= "2026-12-01")][["game_id", "raw_margin", "min_games"]]
    chk = saved27.merge(ext27[["game_id", "raw_margin", "min_games"]], on="game_id", suffixes=("_saved", "_ext"))
    max_rm_diff = float((chk["raw_margin_saved"] - chk["raw_margin_ext"]).abs().max())
    max_mg_diff = int((chk["min_games_saved"] - chk["min_games_ext"]).abs().max())
    parity = dict(n_compared=int(len(chk)), max_abs_raw_margin_diff=max_rm_diff, max_abs_min_games_diff=max_mg_diff)
    print("parity_check_vs_features_parquet:", json.dumps(parity), flush=True)

    # Merge closing_lines for 2027
    cl27 = cl[cl.season == 2027][["game_id", "book", "home_spread", "fetched_at"]]
    # Check closing_all_books limitation
    cab = pd.read_parquet(DATA / "closing_all_books.parquet")
    cab_info = dict(
        total_rows=int(len(cab)),
        phases=cab["phase"].value_counts().to_dict(),
        books_2027=cab[cab.season == 2027]["book"].value_counts().to_dict(),
        note="All rows have phase='explicit_close'; no separate opening phase exists. DraftKings - Live Odds excluded.",
    )
    # Also compute earliest non-live line in closing_all_books for 2027 if any differs from closing_lines
    cab27_pre = cab[(cab.season == 2027) & (cab.book != "DraftKings - Live Odds") & cab.home_spread.notna()].copy()
    cab27_pre = cab27_pre.sort_values("fetched_at").drop_duplicates("game_id", keep="first")
    diff_lines = cab27_pre[["game_id", "home_spread"]].merge(cl27[["game_id", "home_spread"]], on="game_id", suffixes=("_earliest", "_primary"))
    n_diff_earliest = int((diff_lines["home_spread_earliest"] != diff_lines["home_spread_primary"]).sum())
    cab_info["n_2027_earliest_pre_vs_primary_diff"] = n_diff_earliest

    df27 = ext27[ext27.final & ext27.margin.notna() & (ext27.min_games >= 5)].merge(cl27, on="game_id", how="inner")
    df27["close_margin"] = -df27["home_spread"].astype(float)
    df27["mean_margin"] = cal["intercept"] + cal["slope"] * df27["raw_margin"].astype(float)
    df27["blend_margin"] = 0.15 * df27["mean_margin"] + 0.85 * df27["close_margin"]
    df27["p_model"] = norm.cdf(df27["mean_margin"] / sd_model)
    df27["p_close"] = norm.cdf(df27["close_margin"] / sd_close)
    df27["p_blend"] = norm.cdf(df27["blend_margin"] / sd_blend)
    df27["p_model_noties"] = cbb_model.gt_probability(df27["mean_margin"].to_numpy(), sd_model, 0, no_ties=True)
    df27["p_close_noties"] = cbb_model.gt_probability(df27["close_margin"].to_numpy(), sd_close, 0, no_ties=True)

    # Also build train (2024-2026) descriptive reference using same fitted SDs (clearly marked in-sample!)
    train["p_model"] = norm.cdf(train["mean_margin"] / sd_model)
    train["p_close"] = norm.cdf(train["close_margin"] / sd_close)
    train["p_blend"] = norm.cdf(train["blend_margin"] / sd_blend)
    train["p_model_noties"] = cbb_model.gt_probability(train["mean_margin"].to_numpy(), sd_model, 0, no_ties=True)
    train["p_close_noties"] = cbb_model.gt_probability(train["close_margin"].to_numpy(), sd_close, 0, no_ties=True)

    print("=== STEP 4: Evaluate cohorts ===", flush=True)
    cohorts = dict(
        full_2026_27=evaluate_cohort(df27, "full_2026_27 (primary holdout)"),
        clean_post_dec2=evaluate_cohort(df27[df27["game_day"] >= "2026-12-03"], "clean_post_dec2 (unseen by Dec 2 scout)"),
        early_to_dec1=evaluate_cohort(df27[df27["game_day"] <= "2026-12-01"], "early_to_dec1 (matches Dec 2 scout N=455)"),
        in_sample_2024_2026=evaluate_cohort(train, "in_sample_2024_2026 (reference only)"),
    )

    # Kill rule verdict on primary full_2026_27 AND clean_post_dec2
    def kill_check(c):
        diff = c["paired_diffs_date_cluster"]["C_minus_A"]["diff"]
        pct_A = c["rules"]["C_vs_close"]["eligible_pct_of_A"]
        kill_lift = (diff is None) or (diff < 0.02)
        kill_vol = (pct_A is None) or (pct_A < 20.0)
        verdict = "KILL" if (kill_lift or kill_vol) else "PASS_GATE"
        reasons = []
        if kill_lift:
            reasons.append(f"C-A lift {diff} < +0.0200 (+2.0 pp)")
        if kill_vol:
            reasons.append(f"C volume {pct_A}% < 20.0% of A")
        if not reasons:
            reasons.append(f"C-A lift {diff:+.4f} >= +0.0200 AND C volume {pct_A:.1f}% >= 20.0%")
        return dict(verdict=verdict, lift_C_minus_A=diff, eligible_pct_of_A=pct_A, reasons=reasons)

    verdicts = dict(
        primary_full_2026_27=kill_check(cohorts["full_2026_27"]),
        clean_post_dec2=kill_check(cohorts["clean_post_dec2"]),
    )

    # Also compute books breakdown in 2026-27
    books_2027 = {str(k): int(v) for k, v in df27["book"].value_counts().items()}
    # Count raw 2026-27 games excluded for min_games < 5 or missing close
    n_ext27_final = int((ext27.final & ext27.margin.notna()).sum())
    n_ext27_reg = int((ext27.final & ext27.margin.notna() & (ext27.min_games >= 5)).sum())

    out = dict(
        prereg_commit="de4c01bd1",
        asof_game_day=asof,
        n_definitions_tried=4,
        hyperparams_tuned=0,
        repro_oos_2025_2026=repro,
        fit_params_2024_2026=fit_params,
        parity_check_vs_features_parquet=parity,
        closing_all_books_check=cab_info,
        sample_accounting_2027=dict(
            final_games_total=n_ext27_final,
            final_regular_min_games_ge_5=n_ext27_reg,
            final_regular_with_close=int(len(df27)),
            clean_post_dec2_with_close=int((df27["game_day"] >= "2026-12-03").sum()),
            books_2027=books_2027,
        ),
        verdicts=verdicts,
        cohorts=cohorts,
        nba_nhl_repeat="NOT_AVAILABLE (research/gamelines_rebuild_2026_11_04 contains only finals/, no walk-forward contracts with spread columns)",
    )
    (OUT / "results.json").write_text(json.dumps(out, indent=2))
    print("=== VERDICTS ===", flush=True)
    print(json.dumps(verdicts, indent=2), flush=True)
    for k in ["full_2026_27", "clean_post_dec2"]:
        c = cohorts[k]
        print(f"--- {k}: n={c['n_games']} days={c['n_days']} ({c['date_min']}..{c['date_max']}) ---")
        print("  OLS:", c["ols_margin"])
        print("  Scores:", c["overall_scores"])
        for rk in ["A", "B", "C_vs_close", "D", "A_only_dropped_by_C", "B_only_not_in_A"]:
            r = c["rules"][rk]
            print(f"  {rk}: n={r.get('n_eligible')} ({r.get('eligible_per_day')}/d, {r.get('eligible_pct_of_A')}% of A) hit={r.get('hit_rate')} {r.get('wilson_95')} pred={r.get('mean_pred')} gap={r.get('cal_gap_obs_minus_pred')} miss/20 exp={r.get('exp_misses_per_20')} obs={r.get('obs_misses_per_20')}")
        print("  Diffs:", c["paired_diffs_date_cluster"])


if __name__ == "__main__":
    main()
