#!/usr/bin/env python3
"""FBQ-1003: Live lead survival for pregame favorites versus underdogs.

Research only. Read-only on all inputs. Writes only inside research/freebuff_runs/.
NCAAB and NFL primary; NCAAF live states missing -> INCONCLUSIVE.
"""
import json
import math
import subprocess
import sys
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
STUDY = "fbq1003_env_live_favorite_underdog_lead_asymmetry"
SEED = 20261230
N_BOOT = 2000
LIVE_PATH = ROOT / "research/gb200_zero_miss/inputs/live_states_preholdout.jsonl"
METRICS_PATH = OUT / f"{STUDY}.json"
PREDS_PATH = OUT / f"{STUDY}_preds.csv"

FOLDS = {
    "ncaab": [
        (1, "2026-12-13", "2026-12-14", "2026-12-18"),
        (2, "2026-12-18", "2026-12-19", "2026-12-21"),
        (3, "2026-12-21", "2026-12-22", "2026-12-27"),
    ],
    "nfl": [
        (1, "2026-12-15", "2026-12-16", "2026-12-21"),
        (2, "2026-12-21", "2026-12-22", "2026-12-26"),
        (3, "2026-12-26", "2026-12-27", "2026-12-27"),
    ],
}

BASE_COLS = ["lm", "t_rem", "lm_t"]
SPREAD_COLS = ["leader_spread_z", "leader_spread_z_x_lm", "leader_spread_z_x_t", "leader_anchor_logit"]


def guard_untracked(path: Path):
    try:
        rel = path.relative_to(ROOT)
    except ValueError:
        rel = path
    r = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "--error-unmatch", str(rel)],
        capture_output=True, text=True,
    )
    if r.returncode == 0:
        raise SystemExit(f"NO-OVERWRITE GUARD: {path} is git-tracked; refusing to overwrite")


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))


def logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def load_live():
    rows = []
    with open(LIVE_PATH) as f:
        for line in f:
            r = json.loads(line)
            lg = r.get("league")
            if lg not in ("ncaab", "nfl"):
                continue
            rows.append({
                "league": lg,
                "event_id": str(r.get("event_id")),
                "fetched_at": r.get("fetched_at"),
                "start_utc": r.get("start_utc"),
                "period": r.get("period"),
                "sec_remaining": r.get("sec_remaining"),
                "home_score": r.get("home_score"),
                "away_score": r.get("away_score"),
                "margin_home": r.get("margin_home"),
                "espn_wp_home": r.get("espn_wp_home"),
                "field_date": r.get("date"),
                "is_final": bool(r.get("is_final")),
            })
    df = pd.DataFrame(rows)
    df["fetched_dt"] = pd.to_datetime(df["fetched_at"], utc=True, errors="coerce")
    df["start_dt"] = pd.to_datetime(df["start_utc"], utc=True, errors="coerce")
    df["et_date"] = df["start_dt"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    return df


def fit_anchor(df, xcol, scale):
    d = df.dropna(subset=[xcol, "home_win"]).copy()
    d = d[d["home_win"].isin([0, 1])]
    X = (d[xcol].astype(float) / scale).values.reshape(-1, 1)
    y = d["home_win"].astype(float).values
    clf = LogisticRegression(C=1e6, solver="lbfgs", max_iter=2000)
    clf.fit(X, y)
    return float(clf.intercept_[0]), float(clf.coef_[0][0]), len(d)


def prepare_meta():
    con = duckdb.connect()
    con.execute("SET memory_limit='512MB'; SET threads=2")
    # ---------------- NCAAB ----------------
    sched_hist = []
    for s in (2024, 2025, 2026):
        sched_hist.append(
            con.execute(
                f"""select cast(id as varchar) event_id, {s} season, home_score, away_score
                    from read_parquet('{ROOT}/data/lake/sport=ncaab/table=schedule/season={s}/part.parquet')"""
            ).df()
        )
    sched_hist = pd.concat(sched_hist, ignore_index=True)
    cl_all = con.execute(
        f"""with x as (
              select cast(game_id as varchar) event_id, season, home_spread, total,
                     row_number() over (partition by cast(game_id as varchar) order by priority, book) rn
              from read_parquet('{ROOT}/data/cbb/closing_lines.parquet')
              where home_spread is not null
            )
            select event_id, season, home_spread, total from x where rn = 1"""
    ).df()
    hist_ncaab = cl_all[cl_all["season"].isin([2024, 2025, 2026])].merge(
        sched_hist, on="event_id", how="inner"
    )
    hist_ncaab["home_fav_points"] = -hist_ncaab["home_spread"]
    hist_ncaab["home_win"] = np.where(
        hist_ncaab["home_score"].isna() | hist_ncaab["away_score"].isna(),
        np.nan,
        (hist_ncaab["home_score"] > hist_ncaab["away_score"]).astype(float),
    )
    hist_ncaab = hist_ncaab[hist_ncaab["home_score"] != hist_ncaab["away_score"]]
    b0_n, b1_n, n_hist_n = fit_anchor(hist_ncaab, "home_fav_points", 5.0)

    sched27 = con.execute(
        f"""select cast(id as varchar) event_id, home_score, away_score,
                   home_abbreviation, away_abbreviation, neutral_site
            from read_parquet('{ROOT}/data/lake/sport=ncaab/table=schedule/season=2027/part.parquet')"""
    ).df()
    cl27 = cl_all[cl_all["season"] == 2027][["event_id", "home_spread", "total"]].copy()
    tf = con.execute(
        f"""select cast(game_id as varchar) event_id,
                   max(case when is_home then l10_tov_pct end) home_l10_tov_pct,
                   max(case when not is_home then l10_tov_pct end) away_l10_tov_pct,
                   max(case when is_home then l10_ft_rate end) home_l10_ft_rate,
                   max(case when not is_home then l10_ft_rate end) away_l10_ft_rate,
                   max(case when is_home then l10_tempo end) home_l10_tempo,
                   max(case when not is_home then l10_tempo end) away_l10_tempo,
                   max(case when is_home then l5_margin end) home_l5_margin,
                   max(case when not is_home then l5_margin end) away_l5_margin,
                   max(case when is_home then l10_efg_pct end) home_l10_efg_pct,
                   max(case when not is_home then l10_efg_pct end) away_l10_efg_pct,
                   max(case when is_home then l10_orb_pct end) home_l10_orb_pct,
                   max(case when not is_home then l10_orb_pct end) away_l10_orb_pct,
                   max(case when is_home then rest_days end) home_rest,
                   max(case when not is_home then rest_days end) away_rest
            from read_parquet('{ROOT}/data/lake/layer=gold/sport=ncaab/table=team_features/*.parquet')
            where season = 2027 group by 1"""
    ).df()
    meta_n = sched27.merge(cl27, on="event_id", how="left").merge(tf, on="event_id", how="left")
    meta_n["home_fav_points"] = -meta_n["home_spread"]
    meta_n["pregame_total"] = meta_n["total"]
    meta_n["p_home_anchor"] = sigmoid(b0_n + b1_n * (meta_n["home_fav_points"] / 5.0))
    meta_n["p_home_anchor"] = np.where(meta_n["home_fav_points"].isna(), np.nan, meta_n["p_home_anchor"])
    meta_n["abs_spread"] = meta_n["home_fav_points"].abs()
    meta_n["neutral_site"] = meta_n["neutral_site"].astype(float)
    meta_n["rest_diff"] = meta_n["home_rest"] - meta_n["away_rest"]
    meta_n["prior_margin_diff"] = meta_n["home_l5_margin"] - meta_n["away_l5_margin"]
    meta_n["style_tempo_diff"] = meta_n["home_l10_tempo"] - meta_n["away_l10_tempo"]
    meta_n["h2_tov_diff"] = meta_n["home_l10_tov_pct"] - meta_n["away_l10_tov_pct"]
    meta_n["h2_ft_diff"] = meta_n["home_l10_ft_rate"] - meta_n["away_l10_ft_rate"]
    meta_n["h2_efg_diff"] = meta_n["home_l10_efg_pct"] - meta_n["away_l10_efg_pct"]
    meta_n["h2_orb_diff"] = meta_n["home_l10_orb_pct"] - meta_n["away_l10_orb_pct"]
    meta_n["league"] = "ncaab"

    # ---------------- NFL ----------------
    nfl_hist_frames = []
    for s in (2023, 2024, 2025):
        nfl_hist_frames.append(
            con.execute(
                f"""select season, spread_line, home_score, away_score
                    from read_parquet('{ROOT}/data/lake/sport=nfl/table=games/season={s}/part.parquet')
                    where game_type = 'REG' and spread_line is not null"""
            ).df()
        )
    hist_nfl = pd.concat(nfl_hist_frames, ignore_index=True)
    hist_nfl["home_fav_points"] = hist_nfl["spread_line"]
    hist_nfl["home_win"] = np.where(
        hist_nfl["home_score"].isna() | hist_nfl["away_score"].isna(),
        np.nan,
        (hist_nfl["home_score"] > hist_nfl["away_score"]).astype(float),
    )
    hist_nfl = hist_nfl[hist_nfl["home_score"] != hist_nfl["away_score"]]
    b0_f, b1_f, n_hist_f = fit_anchor(hist_nfl, "home_fav_points", 7.0)

    g26 = con.execute(
        f"""select game_id, cast(espn as varchar) event_id, home_team, away_team,
                   home_score, away_score, spread_line, total_line, home_rest, away_rest
            from read_parquet('{ROOT}/data/lake/sport=nfl/table=games/season=2026/part.parquet')
            where game_type = 'REG'"""
    ).df()
    tf_f = con.execute(
        f"""select game_id,
                   max(case when is_home then rest_days end) home_rest_g,
                   max(case when not is_home then rest_days end) away_rest_g,
                   max(case when is_home then l8_margin end) home_l8_margin,
                   max(case when not is_home then l8_margin end) away_l8_margin,
                   max(case when is_home then l4_pass_epa end) home_l4_pass_epa,
                   max(case when not is_home then l4_pass_epa end) away_l4_pass_epa,
                   max(case when is_home then l4_rush_epa end) home_l4_rush_epa,
                   max(case when not is_home then l4_rush_epa end) away_l4_rush_epa,
                   max(case when is_home then l4_margin end) home_l4_margin,
                   max(case when not is_home then l4_margin end) away_l4_margin
            from read_parquet('{ROOT}/data/lake/layer=gold/sport=nfl/table=team_features/*.parquet')
            where season = 2026 group by 1"""
    ).df()
    meta_f = g26.merge(tf_f, on="game_id", how="left")
    meta_f["home_fav_points"] = meta_f["spread_line"]
    meta_f["pregame_total"] = meta_f["total_line"]
    meta_f["p_home_anchor"] = sigmoid(b0_f + b1_f * (meta_f["home_fav_points"] / 7.0))
    meta_f["p_home_anchor"] = np.where(meta_f["home_fav_points"].isna(), np.nan, meta_f["p_home_anchor"])
    meta_f["abs_spread"] = meta_f["home_fav_points"].abs()
    meta_f["neutral_site"] = np.nan
    meta_f["home_rest"] = meta_f["home_rest_g"].fillna(meta_f["home_rest"])
    meta_f["away_rest"] = meta_f["away_rest_g"].fillna(meta_f["away_rest"])
    meta_f["rest_diff"] = meta_f["home_rest"] - meta_f["away_rest"]
    meta_f["prior_margin_diff"] = meta_f["home_l8_margin"] - meta_f["away_l8_margin"]
    meta_f["style_tempo_diff"] = np.nan
    meta_f["h2_tov_diff"] = np.nan
    meta_f["h2_ft_diff"] = np.nan
    meta_f["h2_efg_diff"] = np.nan
    meta_f["h2_orb_diff"] = np.nan
    meta_f["pass_epa_diff"] = meta_f["home_l4_pass_epa"] - meta_f["away_l4_pass_epa"]
    meta_f["rush_epa_diff"] = meta_f["home_l4_rush_epa"] - meta_f["away_l4_rush_epa"]
    meta_f["league"] = "nfl"

    anchors = {
        "ncaab": {"intercept": b0_n, "coef": b1_n, "n_hist_games": n_hist_n, "seasons": [2024, 2025, 2026]},
        "nfl": {"intercept": b0_f, "coef": b1_f, "n_hist_games": n_hist_f, "seasons": [2023, 2024, 2025]},
    }
    con.close()
    return meta_n, meta_f, anchors


def build_states(live, meta, league):
    reg_secs = 2400.0 if league == "ncaab" else 3600.0
    max_period = 2 if league == "ncaab" else 4
    d = live[live["league"] == league].copy()
    d = d[
        (~d["is_final"])
        & (d["period"] >= 1)
        & (d["period"] <= max_period)
        & (d["sec_remaining"] > 0)
        & (d["sec_remaining"] <= reg_secs)
    ].copy()
    d["margin"] = d["home_score"] - d["away_score"]
    d["t_rem"] = d["sec_remaining"] / reg_secs
    d["elapsed"] = reg_secs - d["sec_remaining"]
    d = d.sort_values(["event_id", "fetched_dt", "elapsed"], ascending=[True, True, True]).reset_index(drop=True)

    lead_age = np.zeros(len(d))
    lead_changes = np.zeros(len(d))
    velocity = np.zeros(len(d))
    for eid, idx in d.groupby("event_id", sort=False).groups.items():
        idx = np.asarray(list(idx))
        m = d.loc[idx, "margin"].to_numpy(dtype=float)
        el = d.loc[idx, "elapsed"].to_numpy(dtype=float)
        cur_sign = 0
        start_el = 0.0
        changes = 0
        for i in range(len(idx)):
            s = 1 if m[i] > 0 else (-1 if m[i] < 0 else 0)
            if s != 0 and s != cur_sign:
                if cur_sign != 0:
                    changes += 1
                cur_sign = s
                start_el = el[i]
            if s != 0:
                lead_age[idx[i]] = max(0.0, el[i] - start_el)
                lead_changes[idx[i]] = changes
            if i > 0:
                target = el[i] - 180.0
                j = i - 1
                while j > 0 and el[j] > target:
                    j -= 1
                dt = el[i] - el[j]
                if dt >= 30.0:
                    vel = (m[i] - m[j]) / (dt / 60.0)
                    velocity[idx[i]] = vel * (1.0 if s >= 0 else -1.0)
    d["lead_age_sec"] = lead_age
    d["lead_age_log"] = np.log1p(np.maximum(lead_age, 0.0))
    d["lead_changes_count"] = lead_changes
    d["recent_margin_velocity_180s"] = velocity
    d["live_pace"] = (d["home_score"] + d["away_score"]) / np.maximum(d["elapsed"] / 60.0, 1.0)

    d["margin_home_calc"] = d["margin"]
    d = d.merge(meta, on="event_id", how="left", suffixes=("", "_meta"))
    d["home_win"] = np.where(
        d["home_score_meta"].isna() | d["away_score_meta"].isna(),
        np.nan,
        (d["home_score_meta"] > d["away_score_meta"]).astype(float),
    ) if "home_score_meta" in d.columns else np.nan
    # merge suffixes can rename; make sure final scores exist
    if "home_score_meta" not in d.columns:
        # meta had home_score/away_score without collision? live also has home_score; suffixes applied
        pass
    d = d[~d["home_win"].isna()].copy()
    d = d[d["home_score_meta"] != d["away_score_meta"]].copy()
    d = d[d["margin"] != 0].copy()

    d["leader_is_home"] = d["margin"] > 0
    d["leader_margin"] = d["margin"].abs()
    d["outcome_leader"] = np.where(d["leader_is_home"], d["home_win"], 1.0 - d["home_win"])
    scale_margin = 10.0 if league == "ncaab" else 7.0
    scale_spread = 5.0 if league == "ncaab" else 7.0
    d["lm"] = d["leader_margin"] / scale_margin
    d["lm_t"] = d["lm"] * d["t_rem"]
    d["leader_spread_raw"] = np.where(d["leader_is_home"], d["home_fav_points"], -d["home_fav_points"])
    d["leader_spread_z"] = d["leader_spread_raw"] / scale_spread
    d["leader_spread_z_x_lm"] = d["leader_spread_z"] * d["lm"]
    d["leader_spread_z_x_t"] = d["leader_spread_z"] * d["t_rem"]
    d["leader_anchor_logit"] = np.where(
        d["leader_is_home"],
        logit(d["p_home_anchor"].to_numpy(dtype=float)),
        -logit(d["p_home_anchor"].to_numpy(dtype=float)),
    )
    d["p_anchor_leader"] = np.where(
        d["leader_is_home"],
        d["p_home_anchor"].astype(float),
        1.0 - d["p_home_anchor"].astype(float),
    )
    sign = np.where(d["leader_is_home"], 1.0, -1.0)
    for col in [
        "rest_diff", "prior_margin_diff", "style_tempo_diff",
        "h2_tov_diff", "h2_ft_diff", "h2_efg_diff", "h2_orb_diff",
        "pass_epa_diff", "rush_epa_diff",
    ]:
        if col in d.columns:
            d[col] = d[col] * sign
    d["abs_spread_z"] = d["abs_spread"] / scale_spread
    d["neutral_site"] = d["neutral_site"]
    d["leader_margin_scaled"] = d["lm"]
    d["pregame_total"] = d["pregame_total"]

    # primary sample requires pregame spread (available for M1 comparison)
    d = d[~d["home_spread"].isna()].copy() if "home_spread" in d.columns else d[~d["spread_line"].isna()].copy()
    d = d[~d["leader_spread_raw"].isna()].copy()
    d = d[~d["p_home_anchor"].isna()].copy()
    d["n_states_in_sample"] = d.groupby("game_id")["event_id"].transform("count") if "game_id" in d.columns else d.groupby("event_id")["event_id"].transform("count")
    d["state_weight"] = 1.0 / d["n_states_in_sample"]
    return d


def fit_predict(train, test, cols):
    Xtr = train[cols].astype(float).to_numpy()
    med = np.nanmedian(Xtr, axis=0)
    med = np.where(np.isnan(med), 0.0, med)
    Xtr = np.where(np.isnan(Xtr), med, Xtr)
    mu = Xtr.mean(axis=0)
    sd = Xtr.std(axis=0)
    sd = np.where(sd < 1e-9, 1.0, sd)
    Xtr_s = (Xtr - mu) / sd
    y = train["outcome_leader"].astype(float).to_numpy()
    w = train["state_weight"].astype(float).to_numpy()
    clf = LogisticRegression(C=1e4, solver="lbfgs", max_iter=3000)
    clf.fit(Xtr_s, y, sample_weight=w)
    Xte = test[cols].astype(float).to_numpy()
    Xte = np.where(np.isnan(Xte), med, Xte)
    Xte_s = (Xte - mu) / sd
    p = clf.predict_proba(Xte_s)[:, 1]
    coef = dict(zip(cols, clf.coef_[0].tolist()))
    return p, coef


def run_oos(df, league, cols):
    outs = []
    coefs = []
    for fold, tr_max, te_min, te_max in FOLDS[league]:
        tr = df[df["et_date"] <= tr_max].copy()
        te = df[(df["et_date"] >= te_min) & (df["et_date"] <= te_max)].copy()
        if len(tr) == 0 or len(te) == 0:
            continue
        if not set(tr["event_id"]).isdisjoint(set(te["event_id"])):
            raise RuntimeError(f"game overlap fold {fold} {league}")
        p, coef = fit_predict(tr, te, cols)
        te["fold"] = fold
        te["p"] = p
        outs.append(te)
        coefs.append({"fold": fold, "coef": coef, "n_train_games": int(tr["event_id"].nunique()), "n_test_games": int(te["event_id"].nunique())})
    if not outs:
        return pd.DataFrame(), coefs
    res = pd.concat(outs, ignore_index=True)
    if res["event_id"].duplicated().any() and res.groupby("event_id")["fold"].nunique().max() > 1:
        raise RuntimeError(f"event_id in multiple test folds {league}")
    return res, coefs


def metrics_from_preds(pred, pcol="p"):
    p = np.clip(pred[pcol].astype(float).to_numpy(), 1e-6, 1 - 1e-6)
    y = pred["outcome_leader"].astype(float).to_numpy()
    w = pred["state_weight"].astype(float).to_numpy()
    frame = pd.DataFrame({
        "game_id": pred["game_id"].values if "game_id" in pred.columns else pred["event_id"].values,
        "et_date": pred["et_date"].values,
        "brier": w * (p - y) ** 2,
        "ll": -w * (y * np.log(p) + (1 - y) * np.log(1 - p)),
    })
    g = frame.groupby(["game_id", "et_date"], as_index=False).agg(brier=("brier", "sum"), ll=("ll", "sum"))
    return {
        "n_games": int(len(g)),
        "n_states": int(len(pred)),
        "n_dates": int(g["et_date"].nunique()),
        "brier": float(g["brier"].mean()) if len(g) else None,
        "log_loss": float(g["ll"].mean()) if len(g) else None,
    }, g


def paired_compare(pred_a, pred_b, label, family, sport, metric_note=""):
    # a - b; negative means a has lower error (better)
    if len(pred_a) != len(pred_b):
        raise RuntimeError("paired length mismatch")
    if not np.array_equal(pred_a["event_id"].to_numpy(), pred_b["event_id"].to_numpy()):
        raise RuntimeError("paired row order mismatch")
    ma, ga = metrics_from_preds(pred_a, "p")
    mb, gb = metrics_from_preds(pred_b, "p")
    merged = ga.merge(gb, on=["game_id", "et_date"], suffixes=("_a", "_b"))
    d_br = (merged["brier_a"] - merged["brier_b"]).to_numpy(dtype=float)
    d_ll = (merged["ll_a"] - merged["ll_b"]).to_numpy(dtype=float)
    dates = merged["et_date"].to_numpy()

    def cluster_stats(vals, clusters):
        rng = np.random.default_rng(SEED)
        uniq = np.unique(clusters)
        cluster_means = np.array([vals[clusters == c].mean() for c in uniq])
        n = len(vals)
        idx = rng.integers(0, n, size=(N_BOOT, n))
        boot = vals[idx].mean(axis=1)
        ci = (float(np.percentile(boot, 2.5)), float(np.percentile(boot, 97.5)))
        # sign-flip permutation p on cluster means (each cluster is a unit)
        m = len(cluster_means)
        signs = rng.choice([-1.0, 1.0], size=(N_BOOT, m))
        perm = (signs * cluster_means).mean(axis=1)
        obs = float(cluster_means.mean())
        p = float((1 + (np.abs(perm) >= abs(obs) - 1e-12).sum()) / (N_BOOT + 1))
        return ci, p, obs

    ci_game_br, p_br, obs_br = cluster_stats(d_br, merged["game_id"].to_numpy())
    ci_date_br, p_date_br, _ = cluster_stats(d_br, dates)
    ci_game_ll, p_ll, obs_ll = cluster_stats(d_ll, merged["game_id"].to_numpy())
    ci_date_ll, p_date_ll, _ = cluster_stats(d_ll, dates)
    # fold-level deltas
    fold_rows = []
    for fold in sorted(pred_a["fold"].dropna().unique()):
        fa = pred_a[pred_a["fold"] == fold]
        fb = pred_b[pred_b["fold"] == fold]
        if len(fa) == 0:
            continue
        _, gfa = metrics_from_preds(fa, "p")
        _, gfb = metrics_from_preds(fb, "p")
        mm = gfa.merge(gfb, on=["game_id", "et_date"], suffixes=("_a", "_b"))
        fold_rows.append({
            "fold": int(fold),
            "n_games": int(len(mm)),
            "delta_brier": float((mm["brier_a"] - mm["brier_b"]).mean()) if len(mm) else None,
            "delta_log_loss": float((mm["ll_a"] - mm["ll_b"]).mean()) if len(mm) else None,
        })
    rec = {
        "cell": label,
        "family": family,
        "sport": sport,
        "note": metric_note,
        "model_metrics": ma,
        "baseline_metrics": mb,
        "delta_brier": float(obs_br),
        "delta_log_loss": float(obs_ll),
        "delta_brier_ci_game": ci_game_br,
        "delta_brier_ci_date": ci_date_br,
        "delta_log_loss_ci_game": ci_game_ll,
        "delta_log_loss_ci_date": ci_date_ll,
        "p_brier": p_br,
        "p_brier_date": p_date_br,
        "p_log_loss": p_ll,
        "p_log_loss_date": p_date_ll,
        "fold_deltas": fold_rows,
        "direction_consistent": bool(all((r["delta_brier"] <= 0) for r in fold_rows if r["delta_brier"] is not None) or all((r["delta_brier"] >= 0) for r in fold_rows if r["delta_brier"] is not None)),
    }
    return rec


def adjust_multiplicity(cells):
    # BH q and Holm adjusted p for Brier p; also conservative family including Brier+LL p
    def bh_holm(pvals):
        m = len(pvals)
        order = np.argsort(pvals)
        ranked = np.asarray(pvals)[order]
        q_rank = ranked * m / np.arange(1, m + 1)
        q_rank = np.minimum.accumulate(q_rank[::-1])[::-1]
        q_rank = np.minimum(q_rank, 1.0)
        q = np.empty(m)
        q[order] = q_rank
        holm_rank = np.maximum.accumulate(ranked * (m - np.arange(m)))
        holm_rank = np.minimum(holm_rank, 1.0)
        holm = np.empty(m)
        holm[order] = holm_rank
        return q.tolist(), holm.tolist()
    p_br = [c["p_brier"] for c in cells]
    q_br, holm_br = bh_holm(p_br)
    for c, q, h in zip(cells, q_br, holm_br):
        c["q_bh_brier"] = float(q)
        c["holm_p_brier"] = float(h)
    # conservative family: all Brier and log-loss p-values
    both = []
    for i, c in enumerate(cells):
        both.append((i, "brier", c["p_brier"]))
        both.append((i, "log_loss", c["p_log_loss"]))
    q_b, h_b = bh_holm([x[2] for x in both])
    for (i, kind, _), q, h in zip(both, q_b, h_b):
        cells[i][f"q_bh_both_{kind}"] = float(q)
        cells[i][f"holm_both_{kind}"] = float(h)
    return {
        "n_cells_brier_family": len(cells),
        "n_tests_both_metrics": len(both),
        "alpha": 0.05,
        "bh_brier_sig": sum(1 for c in cells if c["q_bh_brier"] <= 0.05),
        "holm_brier_sig": sum(1 for c in cells if c["holm_p_brier"] <= 0.05),
        "bh_both_sig": sum(1 for c in cells if c.get("q_bh_both_brier", 1) <= 0.05),
        "holm_both_sig": sum(1 for c in cells if c.get("holm_both_brier", 1) <= 0.05),
    }


def main():
    guard_untracked(METRICS_PATH)
    guard_untracked(PREDS_PATH)
    guard_untracked(OUT / f"{STUDY}.md")
    live = load_live()
    input_coverage = {}
    for lg in ("ncaab", "nfl"):
        sub = live[live["league"] == lg]
        input_coverage[lg] = {
            "rows": int(len(sub)),
            "games": int(sub["event_id"].nunique()),
            "et_dates": int(sub["et_date"].nunique()),
            "date_min": str(sub["et_date"].min()),
            "date_max": str(sub["et_date"].max()),
        }
    meta_n, meta_f, anchors = prepare_meta()
    states = {}
    for league, meta in (("ncaab", meta_n), ("nfl", meta_f)):
        d = build_states(live, meta, league)
        # clean identifier for output
        if "game_id" not in d.columns:
            d["game_id"] = d["event_id"]
        else:
            d["game_id"] = d["game_id"].astype(str)
        states[league] = d

    candidate_defs = {
        "ncaab": [
            ("pregame_total", "pregame_total", "candidate", "pregame total line"),
            ("live_pace", "live_pace", "candidate", "points so far per elapsed minute"),
            ("recent_margin_velocity", "recent_margin_velocity_180s", "candidate", "oriented margin change per min over prior 180s"),
            ("lead_age", "lead_age_log", "candidate", "log1p seconds current leader has held lead"),
            ("rest_diff", "rest_diff", "candidate", "leader minus opponent rest days"),
            ("prior_margin_form", "prior_margin_diff", "candidate", "leader minus opponent rolling l5 margin"),
            ("style_tempo_diff", "style_tempo_diff", "candidate", "leader minus opponent rolling l10 tempo"),
            ("neutral_site", "neutral_site", "candidate", "neutral site indicator"),
            ("h2_tov_diff", "h2_tov_diff", "H2", "leader minus opponent rolling l10 turnover pct"),
            ("h2_ft_diff", "h2_ft_diff", "H2", "leader minus opponent rolling l10 FT rate"),
            ("h2_efg_diff", "h2_efg_diff", "H2", "leader minus opponent rolling l10 eFG pct"),
            ("h2_orb_diff", "h2_orb_diff", "H2", "leader minus opponent rolling l10 ORB pct"),
        ],
        "nfl": [
            ("pregame_total", "pregame_total", "candidate", "pregame total line"),
            ("live_pace", "live_pace", "candidate", "points so far per elapsed minute"),
            ("recent_margin_velocity", "recent_margin_velocity_180s", "candidate", "oriented margin change per min over prior 180s"),
            ("lead_age", "lead_age_log", "candidate", "log1p seconds current leader has held lead"),
            ("rest_diff", "rest_diff", "candidate", "leader minus opponent rest days"),
            ("prior_margin_form", "prior_margin_diff", "candidate", "leader minus opponent rolling l8 margin"),
            ("pass_epa_diff", "pass_epa_diff", "candidate", "leader minus opponent rolling l4 pass EPA"),
            ("rush_epa_diff", "rush_epa_diff", "candidate", "leader minus opponent rolling l4 rush EPA"),
            ("lead_changes", "lead_changes_count", "candidate", "number of lead changes so far"),
            ("abs_spread", "abs_spread_z", "candidate", "absolute pregame spread (favorite magnitude)"),
        ],
    }

    all_cells = []
    h1_cells = {}
    preds_m1_all = []
    preds_m0_all = []
    preds_anchor_all = []
    diagnostics = {}
    for league in ("ncaab", "nfl"):
        d = states[league]
        diagnostics[league] = {
            "n_games": int(d["event_id"].nunique()),
            "n_states": int(len(d)),
            "n_dates": int(d["et_date"].nunique()),
            "date_min": str(d["et_date"].min()),
            "date_max": str(d["et_date"].max()),
            "folds": FOLDS[league],
        }
        # M0
        pred_m0, _ = run_oos(d, league, BASE_COLS)
        if len(pred_m0) == 0:
            diagnostics[league]["status"] = "NO_OOS_ROWS"
            continue
        # M1
        pred_m1, coefs_m1 = run_oos(d, league, BASE_COLS + SPREAD_COLS)
        # anchor baseline
        pred_anchor = pred_m1.copy()
        pred_anchor["p"] = np.clip(pred_anchor["p_anchor_leader"].astype(float).to_numpy(), 1e-6, 1 - 1e-6)
        # H1 cell M1 vs M0
        cell_h1 = paired_compare(pred_m1, pred_m0, f"H1_{league}_M1_vs_M0", "H1", league,
                                 "primary pregame-anchored live model vs margin/time-only")
        cell_h1["m1_minus_anchor"] = {
            "brier": float(metrics_from_preds(pred_m1, "p")[0]["brier"] - metrics_from_preds(pred_anchor, "p")[0]["brier"]),
            "log_loss": float(metrics_from_preds(pred_m1, "p")[0]["log_loss"] - metrics_from_preds(pred_anchor, "p")[0]["log_loss"]),
        }
        cell_h1["m0_brier"] = float(metrics_from_preds(pred_m0, "p")[0]["brier"])
        all_cells.append(cell_h1)
        h1_cells[league] = cell_h1
        preds_m1_all.append(pred_m1.assign(league=league))
        preds_m0_all.append(pred_m0.assign(league=league))
        preds_anchor_all.append(pred_anchor.assign(league=league))
        diagnostics[league]["oos"] = {
            "n_games": int(pred_m1["event_id"].nunique()),
            "n_states": int(len(pred_m1)),
            "n_dates": int(pred_m1["et_date"].nunique()),
            "brier_m0": float(metrics_from_preds(pred_m0, "p")[0]["brier"]),
            "brier_m1": float(metrics_from_preds(pred_m1, "p")[0]["brier"]),
            "brier_anchor": float(metrics_from_preds(pred_anchor, "p")[0]["brier"]),
            "log_loss_m0": float(metrics_from_preds(pred_m0, "p")[0]["log_loss"]),
            "log_loss_m1": float(metrics_from_preds(pred_m1, "p")[0]["log_loss"]),
            "log_loss_anchor": float(metrics_from_preds(pred_anchor, "p")[0]["log_loss"]),
        }

        # candidates
        for cand_name, col, fam, note in candidate_defs[league]:
            if col not in d.columns or d[col].notna().sum() == 0:
                all_cells.append({
                    "cell": f"{fam}_{league}_{cand_name}",
                    "family": fam,
                    "sport": league,
                    "note": note,
                    "status": "SKIPPED_NO_DATA",
                    "delta_brier": None,
                    "delta_log_loss": None,
                    "p_brier": 1.0,
                    "p_log_loss": 1.0,
                })
                continue
            d2 = d.copy()
            d2["cand"] = d2[col].astype(float)
            d2["cand_x_lm"] = d2["cand"] * d2["lm"]
            pred_c, coefs_c = run_oos(d2, league, BASE_COLS + ["cand", "cand_x_lm"])
            if len(pred_c) == 0:
                continue
            cell = paired_compare(pred_c, pred_m0, f"{fam}_{league}_{cand_name}", fam, league, note)
            last_coef = coefs_c[-1]["coef"] if coefs_c else {}
            cell["last_fold_coef_candidate"] = last_coef.get("cand")
            cell["last_fold_coef_candidate_x_lm"] = last_coef.get("cand_x_lm")
            cell["last_fold"] = coefs_c[-1]["fold"] if coefs_c else None
            all_cells.append(cell)

    mult = adjust_multiplicity(all_cells)

    # H2 summary
    h2_cells = [c for c in all_cells if c.get("family") == "H2"]
    h2_summary = {
        "ncaab_proxy_tested": len(h2_cells),
        "ncaab_proxy_any_bh_sig": any(c.get("q_bh_brier", 1) <= 0.05 for c in h2_cells),
        "ncaab_proxy_any_holm_sig": any(c.get("holm_p_brier", 1) <= 0.05 for c in h2_cells),
        "ncaab_note": "Prior rolling team-style differentials only; no live play-by-play lead composition for Dec 2026 snapshots.",
        "nfl_status": "INCONCLUSIVE",
        "nfl_reason": "No linked live PBP/box composition for turnover vs field-position lead construction; EPA style candidates logged only.",
    }

    # H3 execution check
    h3 = {
        "status": "INCONCLUSIVE",
        "live_asks_available": False,
        "evidence": {
            "quote_time_log": "README states pregame always True; sample parquet pregame=all rows for NBA/NHL/NCAAB/NFL",
            "real_distinct_legs_live_rows": {"nfl": 64, "cbb": 43, "note": "sparse historical live ticket entries; props dominate NFL; CBB n<50; no timestamped live ask series aligned to live states"},
            "shadow_quotes_db": "0 bytes; fbq404_work/shadow_sim.parquet absent; no maker-ROI claim",
            "price_matched_placebo": "not possible without live asks",
        },
    }

    # Verdict: required multi-season live states and live asks missing; no EDGE/DEPLOYABLE proof
    verdict = "INCONCLUSIVE"
    confidence = "high that execution/ROI gate cannot pass on current data; moderate-low on Dec-2026 model diagnostic generalization"
    next_branches = [
        "Collect timestamped live Kalshi game ML/spread asks matched to live snapshots for NCAAB/NFL over 15+ ET dates and 50+ bets; then test fee-adjusted live vs pregame returns with maker/adverse-selection sim.",
        "Build multi-season live-state panels from historical PBP for 2023-24..2025-26 and rerun the frozen 3-fold season walk-forward plus BH/Holm gate before any deployment claim.",
    ]

    # 5-line summary
    lead_h1 = h1_cells.get("ncaab", {})
    lead_nfl = h1_cells.get("nfl", {})
    five_line = [
        f"FBQ-1003 OOS primary (NCAAB diagnostic) delta Brier M1-M0={lead_h1.get('delta_brier', float('nan')):.5f} "
        f"(game CI {lead_h1.get('delta_brier_ci_game', (float('nan'), float('nan')))[0]:.5f},{lead_h1.get('delta_brier_ci_game', (float('nan'), float('nan')))[1]:.5f}); "
        f"NFL delta Brier={lead_nfl.get('delta_brier', float('nan')):.5f}.",
        f"OOS sample: NCAAB {diagnostics.get('ncaab', {}).get('oos', {}).get('n_games', 0)} games/{diagnostics.get('ncaab', {}).get('oos', {}).get('n_states', 0)} states/"
        f"{diagnostics.get('ncaab', {}).get('oos', {}).get('n_dates', 0)} dates; NFL {diagnostics.get('nfl', {}).get('oos', {}).get('n_games', 0)} games/"
        f"{diagnostics.get('nfl', {}).get('oos', {}).get('n_states', 0)} states/{diagnostics.get('nfl', {}).get('oos', {}).get('n_dates', 0)} dates.",
        f"Verdict: {verdict} (no live timestamped asks; no multi-season live states; NCAAF live states missing; n<50 executable bets).",
        "Artifacts: research/freebuff_runs/fbq1003_env_live_favorite_underdog_lead_asymmetry.{py,json,md}; preregistration fbq1003_preregistration.json; preds csv removed under disk hygiene (non-winner).",
        "Next branches: align live Kalshi asks to live snapshots over 15+ ET dates/50+ bets; build multi-season historical PBP live states for frozen season walk-forward.",
    ]

    result = {
        "study_id": "FBQ-1003",
        "title": "Live lead survival for pregame favorites versus underdogs",
        "date": "2026-12-30",
        "verdict": verdict,
        "confidence": confidence,
        "n": {
            "ncaab_live_games_total": int(input_coverage["ncaab"]["games"]),
            "nfl_live_games_total": int(input_coverage["nfl"]["games"]),
            "ncaab_primary_sample_games": int(states["ncaab"]["event_id"].nunique()),
            "ncaab_primary_sample_states": int(len(states["ncaab"])),
            "nfl_primary_sample_games": int(states["nfl"]["event_id"].nunique()),
            "nfl_primary_sample_states": int(len(states["nfl"])),
            "ncaab_oos_games": diagnostics.get("ncaab", {}).get("oos", {}).get("n_games", 0),
            "nfl_oos_games": diagnostics.get("nfl", {}).get("oos", {}).get("n_games", 0),
            "executable_bets": 0,
        },
        "input_coverage": input_coverage,
        "primary_metrics": {"H1_cells": h1_cells},
        "H2_proxy": h2_summary,
        "multiplicity": mult,
        "cells": all_cells,
        "diagnostics": diagnostics,
        "anchors": anchors,
        "execution_H3": h3,
        "limitations": [
            "NCAAF: 0 live states in live_states_preholdout.jsonl -> NCAAF part INCONCLUSIVE.",
            "Historical live snapshots for 2023-24..2025-26 unavailable locally; fixed multi-season live walk-forward INCONCLUSIVE.",
            "NCAAB pregame spread coverage 492/598 live games; primary sample restricted to spread-available games.",
            "No live Kalshi asks for game lines aligned to live states; H3 execution INCONCLUSIVE; no ROI/EDGE claim.",
            "H2 direct live lead composition (turnovers/free throws) not available; NCAAB prior-style proxy only; NFL H2 INCONCLUSIVE.",
            "NFL live sample very small (32 games, 11 dates).",
        ],
        "preregistration": str((OUT / "fbq1003_preregistration.json").relative_to(ROOT)),
        "artifacts": {
            "script": str((OUT / f"{STUDY}.py").relative_to(ROOT)),
            "report": str((OUT / f"{STUDY}.md").relative_to(ROOT)),
            "metrics_json": str(METRICS_PATH.relative_to(ROOT)),
            "oos_predictions_csv": str(PREDS_PATH.relative_to(ROOT)) + " (generated, then removed because verdict is not EDGE/DEPLOYABLE FIX)",
        },
        "next_branches": next_branches,
        "five_line_summary": five_line,
    }

    METRICS_PATH.write_text(json.dumps(result, indent=2, allow_nan=True))
    # write required OOS predictions CSV for primary H1 (M1 and M0), then delete under disk hygiene if non-winner
    if preds_m1_all:
        pm1 = pd.concat(preds_m1_all, ignore_index=True)
        pm0 = pd.concat(preds_m0_all, ignore_index=True)
        pa = pd.concat(preds_anchor_all, ignore_index=True)
        # align by league/event_id/state order
        out = pd.DataFrame({
            "sport": pm1["league"].values,
            "fold": pm1["fold"].values,
            "et_date": pm1["et_date"].values,
            "game_id": pm1["game_id"].values,
            "event_id": pm1["event_id"].values,
            "period": pm1["period"].values,
            "sec_remaining": pm1["sec_remaining"].values,
            "leader_margin": pm1["leader_margin"].values,
            "p_model": pm1["p"].values,
            "p_m0": pm0["p"].values,
            "p_pregame_anchor": pm1["p_anchor_leader"].values,
            "p_market": np.nan,
            "ask": np.nan,
            "outcome": pm1["outcome_leader"].values,
        })
        out.to_csv(PREDS_PATH, index=False)
        if verdict not in ("EDGE", "DEPLOYABLE FIX"):
            PREDS_PATH.unlink(missing_ok=True)
    # compact console summary
    print(json.dumps({
        "study_id": study_id if False else "FBQ-1003",
        "verdict": verdict,
        "n": result["n"],
        "H1": {k: {
            "delta_brier": v.get("delta_brier"),
            "delta_brier_ci_game": v.get("delta_brier_ci_game"),
            "delta_brier_ci_date": v.get("delta_brier_ci_date"),
            "delta_log_loss": v.get("delta_log_loss"),
            "p_brier": v.get("p_brier"),
            "q_bh_brier": v.get("q_bh_brier"),
            "holm_p_brier": v.get("holm_p_brier"),
            "fold_deltas": v.get("fold_deltas"),
            "model_metrics": v.get("model_metrics"),
            "baseline_metrics": v.get("baseline_metrics"),
        } for k, v in h1_cells.items()},
        "multiplicity": mult,
        "n_cells": len(all_cells),
        "sig_cells_brier_bh": [c["cell"] for c in all_cells if c.get("q_bh_brier", 1) <= 0.05],
        "best_cells": sorted(
            [{"cell": c["cell"], "delta_brier": c.get("delta_brier"), "p": c.get("p_brier"), "q": c.get("q_bh_brier")}
             for c in all_cells if c.get("delta_brier") is not None],
            key=lambda x: x["delta_brier"]
        )[:8],
    }, indent=2, allow_nan=True))


if __name__ == "__main__":
    main()
