"""Build strictly causal (shift(1), mutation_test_max_diff == 0.0) CoS-065 Track 2A
NBA Tail-Bust / Ceiling-Hazard & Floor-Hazard feature parquet (2023-24 .. 2025-26).

Keyed by (gid, pid) with ET slate_date. Namespace: th_nba_* (0% nulls).
Incorporates all 3 CoS-065 pillars + NBA Specialist Track 1B specs (commit 3a394186c):
  - Right-tail & left-tail empirical distribution stats (PTS, REB, AST, 3PM, PRA):
    mean20, std20, max10, p90_20, p95_exp, skew20, discrete NegBin Fano (var/mean),
    spike15/20, last_spike, min10, p10_20, p05_exp, dud50, zero_rate20, cv20, downside_sd20,
    stat_per36_prior, foul_out_rate20, low_min_tail_rate20.
  - Teammate-out elasticity & starter/bench role-flip volatility:
    vac_min/usg/ast/reb_prevg (deduplicated prior-game missing rotation minutes proxy),
    vac_elast_{min,usg,ast,pts}, prior_start_rate, starter_flip_rate10, starter_promo_prevg,
    min_surge_l5, min_range10, min_p90_m_p10, role_promo_spike_risk, low_sample_flag.
  - Pregame game-script tail proxies:
    team_spread, abs_spread, pregame_total, blowout_prob_proxy (sigma=14.2), blowout_min_sens,
    bench_garbage_spike_rate, tight_spread_flag (|spread|<=3.5), ot_risk_proxy,
    close_min_share, team/opp prior pace, plus explicit interactions.
"""
import gc, json, math, os
import numpy as np
import pandas as pd

BASE = "/workspace/master-betting"
OUT_DIR = os.path.dirname(os.path.abspath(__file__))


def _norm_cdf(x):
    return 0.5 * (1.0 + np.vectorize(math.erf)(x / math.sqrt(2.0)))


def load_espn_pregame_odds():
    rows = []
    path = f"{BASE}/research/matchup_features/phase5_player_perf/cache/espn.jsonl"
    with open(path) as f:
        for line in f:
            r = json.loads(line)
            gid = str(r["gid"])
            od = [
                o for o in r.get("odds", [])
                if o.get("prov") and "live" not in o["prov"].lower()
                and str(o.get("pid", "0")).isdigit() and int(o["pid"]) < 1000
            ]
            sp = [o["spread"] for o in od if isinstance(o.get("spread"), (int, float))]
            to = [o["total"] for o in od if isinstance(o.get("total"), (int, float)) and o["total"] > 150]
            rows.append({
                "gid": gid,
                "spread_home": float(np.median(sp)) if sp else np.nan,
                "total_pre": float(np.median(to)) if to else np.nan,
            })
    return pd.DataFrame(rows)


def _group_bounds(df, cols):
    """Return start/end indices for each contiguous group in a pre-sorted DataFrame."""
    codes = np.zeros(len(df), dtype=np.int64)
    for c in cols:
        codes = codes * 1000003 + pd.factorize(df[c], sort=False)[0]
    chg = np.flatnonzero(np.r_[True, codes[1:] != codes[:-1], True])
    return chg[:-1], chg[1:]


def _fast_tail_stats_for_stat(x, starts, ends, win_s=10, win_l=20, min_spike_floor=0.5):
    """Strictly causal .shift(1) tail stats in pure numpy over pre-sorted group slices."""
    n = len(x)
    out = {k: np.full(n, np.nan, dtype=np.float64) for k in [
        "mean20", "std20", "max10", "p90_20", "p95_exp", "skew20", "fano20",
        "spike15_20", "spike20_20", "last_spike",
        "min10", "p10_20", "p05_exp", "dud50_20", "zero_rate20", "cv20", "downside_sd20",
    ]}
    for s, e in zip(starts, ends):
        m = e - s
        if m <= 1:
            continue
        arr = x[s:e]
        sp15_hist = np.zeros(m, dtype=np.float64)
        sp20_hist = np.zeros(m, dtype=np.float64)
        dud_hist = np.zeros(m, dtype=np.float64)
        zero_hist = (arr == 0.0).astype(np.float64)
        for i in range(1, m):
            lo_s = max(0, i - win_s)
            lo_l = max(0, i - win_l)
            ws = arr[lo_s:i]
            wl = arr[lo_l:i]
            we = arr[:i]
            cnt = len(wl)
            mu = float(wl.mean())
            out["mean20"][s + i] = mu
            out["max10"][s + i] = float(ws.max())
            out["min10"][s + i] = float(ws.min())
            if cnt >= 2:
                var = float(wl.var(ddof=0))
                sd = math.sqrt(var)
                out["std20"][s + i] = sd
                denom = max(mu, 0.1)
                out["fano20"][s + i] = min(var / denom, 25.0)
                out["cv20"][s + i] = min(sd / denom, 4.0)
                # Downside semideviation
                d = np.minimum(wl - mu, 0.0)
                out["downside_sd20"][s + i] = math.sqrt(float(np.mean(d * d)))
                if cnt >= 5 and sd > 1e-9:
                    z = (wl - mu) / sd
                    out["skew20"][s + i] = float(np.clip(np.mean(z * z * z), -4.0, 4.0))
            if cnt >= 3:
                out["p90_20"][s + i] = float(np.percentile(wl, 90))
                out["p10_20"][s + i] = float(np.percentile(wl, 10))
                out["p95_exp"][s + i] = float(np.percentile(we, 95))
                out["p05_exp"][s + i] = float(np.percentile(we, 5))
            # Update causal spike/dud indicator for observation i-1 using ONLY mean prior to i-1
            if i >= 2:
                prev_mu = out["mean20"][s + i - 1]
                prev_x = arr[i - 1]
                sp15_hist[i - 1] = 1.0 if (prev_mu > 0 and prev_x >= 1.5 * max(prev_mu, min_spike_floor)) else 0.0
                sp20_hist[i - 1] = 1.0 if (prev_mu > 0 and prev_x >= 2.0 * max(prev_mu, min_spike_floor)) else 0.0
                dud_hist[i - 1] = 1.0 if (prev_x <= 0.5 * prev_mu or prev_x == 0.0) else 0.0
                out["last_spike"][s + i] = sp15_hist[i - 1]
                out["spike15_20"][s + i] = float(sp15_hist[lo_l:i].mean())
                out["spike20_20"][s + i] = float(sp20_hist[lo_l:i].mean())
                out["dud50_20"][s + i] = float(dud_hist[lo_l:i].mean())
                out["zero_rate20"][s + i] = float(zero_hist[lo_l:i].mean())
    return out


def build_features(pf_in, tg_in, odds_df):
    pf = pf_in.copy()
    tg = tg_in.copy()
    pf["gid"] = pf["gid"].astype(str)
    pf["pid"] = pf["pid"].astype(str)
    tg["gid"] = tg["gid"].astype(str)
    pf["date"] = pd.to_datetime(pf["date"])
    tg["date"] = pd.to_datetime(tg["date"])

    for c in ["starter", "min", "pts", "reb", "ast", "tpm", "fga", "fta", "tov", "pf", "margin"]:
        pf[c] = pd.to_numeric(pf[c], errors="coerce").fillna(0.0)
    pf["pra"] = pf["pts"] + pf["reb"] + pf["ast"]
    pf["usg_raw"] = pf["fga"] + 0.44 * pf["fta"] + pf["tov"]

    pf = pf.sort_values(["pid", "season", "date", "gid"]).reset_index(drop=True)
    starts, ends = _group_bounds(pf, ["pid", "season"])

    n = len(pf)
    n_prior = np.zeros(n, dtype=np.float64)
    for s, e in zip(starts, ends):
        n_prior[s:e] = np.arange(e - s, dtype=np.float64)
    pf["n_prior_p"] = n_prior
    pf["th_nba_low_sample_flag"] = (n_prior < 10.0).astype(float)

    # Pillar 1: Empirical right-tail & left-tail distribution stats (PTS, REB, AST, 3PM, PRA)
    min_arr = pf["min"].values.astype(np.float64)
    # Prior cumulative minutes for per-36 rates
    gp = pf.groupby(["pid", "season"], sort=False)
    prior_min_cum = gp["min"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0).values

    for st in ("pts", "reb", "ast", "tpm", "pra"):
        arr = pf[st].values.astype(np.float64)
        res = _fast_tail_stats_for_stat(arr, starts, ends, win_s=10, win_l=20)
        for k, v in res.items():
            pf[f"th_nba_{st}_{k}"] = v
        prior_st_cum = gp[st].transform(lambda s: s.shift(1).cumsum()).fillna(0.0).values
        pf[f"th_nba_{st}_per36_prior"] = np.where(prior_min_cum >= 20.0, 36.0 * prior_st_cum / np.maximum(prior_min_cum, 1.0), np.nan)

    # Minutes, foul-out, min_surge_l5, starter/bench role-flip volatility (strictly shift(1))
    pf_arr = pf["pf"].values.astype(np.float64)
    st_arr = pf["starter"].values.astype(np.float64)
    m_mean20 = np.full(n, np.nan); m_mean5 = np.full(n, np.nan); m_exp = np.full(n, np.nan)
    m_range10 = np.full(n, np.nan); m_p90_p10 = np.full(n, np.nan); m_p90 = np.full(n, np.nan)
    foul_r = np.full(n, np.nan); low_m_r = np.full(n, np.nan)
    st_rate = np.full(n, np.nan); st_flip = np.full(n, np.nan); st_promo_prev = np.zeros(n)

    for s, e in zip(starts, ends):
        m = e - s
        if m <= 1:
            continue
        ma = min_arr[s:e]; pfa = (pf_arr[s:e] >= 5.0).astype(np.float64); sta = st_arr[s:e]
        flips = np.zeros(m, dtype=np.float64)
        flips[1:] = (sta[1:] != sta[:-1]).astype(np.float64)
        low_m_hist = np.zeros(m, dtype=np.float64)
        for i in range(1, m):
            lo20 = max(0, i - 20); lo10 = max(0, i - 10); lo5 = max(0, i - 5)
            w20 = ma[lo20:i]; w10 = ma[lo10:i]; w5 = ma[lo5:i]; we = ma[:i]
            mu20 = float(w20.mean())
            m_mean20[s + i] = mu20
            m_mean5[s + i] = float(w5.mean())
            m_exp[s + i] = float(we.mean())
            m_range10[s + i] = float(w10.max() - w10.min())
            if len(w20) >= 3:
                p90 = float(np.percentile(w20, 90)); p10 = float(np.percentile(w20, 10))
                m_p90[s + i] = p90; m_p90_p10[s + i] = p90 - p10
            if len(w20) >= 2:
                foul_r[s + i] = float(pfa[lo20:i].mean())
            st_rate[s + i] = float(sta[:i].mean())
            st_flip[s + i] = float(flips[lo10:i].mean())
            if i >= 2:
                prev_mu = m_mean20[s + i - 1]
                low_m_hist[i - 1] = 1.0 if (prev_mu >= 12.0 and ma[i - 1] <= 0.65 * prev_mu) else 0.0
                low_m_r[s + i] = float(low_m_hist[lo20:i].mean())
                # Strictly causal prior-game starter promotion proxy: started last game while prior start rate < 0.50
                st_promo_prev[s + i] = 1.0 if (sta[i - 1] >= 0.5 and float(sta[:i - 1].mean()) < 0.50) else 0.0

    pf["th_nba_min_mean20"] = m_mean20
    pf["th_nba_min_surge_l5"] = m_mean5 - m_exp
    pf["th_nba_foul_out_rate20"] = foul_r
    pf["th_nba_low_min_tail_rate20"] = low_m_r
    pf["th_nba_prior_start_rate"] = st_rate
    pf["th_nba_starter_flip_rate10"] = st_flip
    pf["th_nba_starter_promo_prevg"] = st_promo_prev
    pf["th_nba_min_range10"] = np.clip(m_range10, 0.0, 48.0)
    pf["th_nba_min_p90_m_p10"] = np.clip(m_p90_p10, 0.0, 48.0)
    bench_prior = np.clip(1.0 - np.nan_to_num(st_rate, nan=0.5), 0.0, 1.0)
    pf["th_nba_role_promo_spike_risk"] = bench_prior * np.maximum(0.0, np.nan_to_num(m_p90 - m_mean20, nan=0.0))

    # Pillar 2: Deduplicated prior-game team vacated rotation minutes/usage/ast/reb + player elasticity
    pf["_p_min_r10"] = gp["min"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean()).fillna(0.0)
    pf["_p_usg_r10"] = gp["usg_raw"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean()).fillna(0.0)
    pf["_p_ast_r10"] = gp["ast"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean()).fillna(0.0)
    pf["_p_reb_r10"] = gp["reb"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).mean()).fillna(0.0)

    tm_act = pf.groupby(["gid", "team", "season", "date"], as_index=False).agg(
        act_min=("_p_min_r10", "sum"),
        act_usg=("_p_usg_r10", "sum"),
        act_ast=("_p_ast_r10", "sum"),
        act_reb=("_p_reb_r10", "sum"),
    ).sort_values(["team", "season", "date", "gid"]).reset_index(drop=True)
    gtm = tm_act.groupby(["team", "season"], sort=False)
    for k, dft in [("min", 240.0), ("usg", 115.0), ("ast", 25.0), ("reb", 43.0)]:
        exp_k = gtm[f"act_{k}"].transform(lambda s: s.shift(1).rolling(10, min_periods=1).max()).fillna(dft)
        tm_act[f"vac_{k}_g"] = np.maximum(0.0, exp_k - tm_act[f"act_{k}"])
        tm_act[f"th_nba_vac_{k}_prevg"] = gtm[f"vac_{k}_g"].shift(1).fillna(0.0)

    pf = pf.merge(
        tm_act[["gid", "team", "vac_min_g", "th_nba_vac_min_prevg", "th_nba_vac_usg_prevg",
                "th_nba_vac_ast_prevg", "th_nba_vac_reb_prevg"]],
        on=["gid", "team"], how="left"
    )

    pf = pf.sort_values(["pid", "season", "date", "gid"]).reset_index(drop=True)
    is_hv = (pf["vac_min_g"].fillna(0.0) >= 30.0).astype(float)
    pf["_hv_cnt"] = is_hv
    for st, src in [("min", "min"), ("usg", "usg_raw"), ("ast", "ast"), ("pts", "pts")]:
        pf[f"_hv_{st}"] = pf[src] * is_hv
        pf[f"_lv_{st}"] = pf[src] * (1.0 - is_hv)
    gp2 = pf.groupby(["pid", "season"], sort=False)
    hv_n = gp2["_hv_cnt"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0)
    lv_n = (pf["n_prior_p"] - hv_n).clip(lower=0.0)
    for st in ("min", "usg", "ast", "pts"):
        hv_m = gp2[f"_hv_{st}"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0) / np.maximum(hv_n, 1.0)
        lv_m = gp2[f"_lv_{st}"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0) / np.maximum(lv_n, 1.0)
        pf[f"th_nba_vac_elast_{st}"] = np.where((hv_n >= 1) & (lv_n >= 1), (hv_n / (hv_n + 4.0)) * (hv_m - lv_m), 0.0)

    # Pillar 3: Game-script tail proxies (blowout, OT, pace, total)
    is_blow = (pf["margin"].abs() >= 15.0).astype(float)
    is_close = (pf["margin"].abs() <= 6.0).astype(float)
    pf["_bl_cnt"] = is_blow; pf["_cl_cnt"] = is_close
    pf["_bl_min"] = pf["min"] * is_blow; pf["_cl_min"] = pf["min"] * is_close
    pf["_bg_sp"] = (is_blow * (pf["min"] >= pf["th_nba_min_mean20"].fillna(20.0) + 5.0)).astype(float)
    gp3 = pf.groupby(["pid", "season"], sort=False)
    bl_n = gp3["_bl_cnt"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0)
    cl_n = gp3["_cl_cnt"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0)
    bl_min = gp3["_bl_min"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0) / np.maximum(bl_n, 1.0)
    cl_min = gp3["_cl_min"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0) / np.maximum(cl_n, 1.0)
    pf["th_nba_blowout_min_sens"] = np.where((bl_n >= 2) & (cl_n >= 2), (bl_n / (bl_n + 5.0)) * (bl_min - cl_min), 0.0)
    pf["th_nba_bench_garbage_spike_rate"] = np.where(
        bl_n >= 2, gp3["_bg_sp"].transform(lambda s: s.shift(1).cumsum()).fillna(0.0) / np.maximum(bl_n, 1.0), 0.0
    )
    pf["th_nba_close_min_share"] = np.where(cl_n >= 2, cl_min / 48.0, pf["th_nba_min_mean20"].fillna(20.0) / 48.0)

    for c in ["fga", "fta", "oreb", "tov"]:
        tg[c] = pd.to_numeric(tg[c], errors="coerce").fillna(0.0)
    tg["poss_est"] = tg["fga"] + 0.44 * tg["fta"] - tg["oreb"] + tg["tov"]
    tg = tg.sort_values(["team", "season", "date", "gid"]).reset_index(drop=True)
    tg["pace_prior15"] = tg.groupby(["team", "season"], sort=False)["poss_est"].transform(
        lambda s: s.shift(1).rolling(15, min_periods=2).mean()
    )
    pmap = tg[["gid", "team", "pace_prior15"]].drop_duplicates(["gid", "team"])
    pf = pf.merge(pmap.rename(columns={"pace_prior15": "th_nba_team_pace_prior15"}), on=["gid", "team"], how="left")
    pf = pf.merge(pmap.rename(columns={"team": "opp", "pace_prior15": "th_nba_opp_pace_prior15"}), on=["gid", "opp"], how="left")

    pf = pf.merge(odds_df[["gid", "spread_home", "total_pre"]].drop_duplicates("gid"), on="gid", how="left")
    pf["th_nba_team_spread"] = np.where(pf["home"] == 1, pf["spread_home"], -pf["spread_home"])
    pf["th_nba_team_spread"] = pf["th_nba_team_spread"].fillna(0.0)
    pf["th_nba_abs_spread"] = pf["th_nba_team_spread"].abs()
    pf["th_nba_pregame_total"] = pf["total_pre"].fillna(225.0)
    abs_sp = pf["th_nba_abs_spread"].values
    pf["th_nba_blowout_prob_proxy"] = (1.0 - _norm_cdf((15.0 - abs_sp) / 14.2)) + _norm_cdf((-15.0 - abs_sp) / 14.2)
    pf["th_nba_tight_spread_flag"] = (pf["th_nba_abs_spread"] <= 3.5).astype(float)
    pf["th_nba_ot_risk_proxy"] = np.exp(-abs_sp / 5.0)

    pf["th_nba_team_pace_prior15"] = pf["th_nba_team_pace_prior15"].fillna(99.0)
    pf["th_nba_opp_pace_prior15"] = pf["th_nba_opp_pace_prior15"].fillna(99.0)
    pf["th_nba_pace_env"] = 0.5 * (pf["th_nba_team_pace_prior15"] + pf["th_nba_opp_pace_prior15"])

    for c in [c for c in pf.columns if c.startswith("th_nba_")]:
        if pf[c].isna().any():
            med = float(pf[c].median()) if pf[c].notna().any() else 0.0
            pf[c] = pf[c].fillna(med)

    # Game-script interaction terms
    pf["th_nba_ix_blowout_x_sens"] = pf["th_nba_blowout_prob_proxy"] * pf["th_nba_blowout_min_sens"]
    pf["th_nba_ix_spread_x_starter_prior"] = pf["th_nba_abs_spread"] * pf["th_nba_prior_start_rate"]
    pf["th_nba_ix_spread_x_bench_garbage"] = pf["th_nba_abs_spread"] * pf["th_nba_bench_garbage_spike_rate"]
    pf["th_nba_ix_ot_x_close_min"] = pf["th_nba_ot_risk_proxy"] * pf["th_nba_close_min_share"]
    pf["th_nba_ix_ot_x_ast_fano"] = pf["th_nba_ot_risk_proxy"] * pf["th_nba_ast_fano20"]
    pf["th_nba_ix_ot_x_pts_p90"] = pf["th_nba_ot_risk_proxy"] * pf["th_nba_pts_p90_20"]
    pf["th_nba_ix_pace_x_ast_fano"] = (pf["th_nba_pace_env"] - 99.0) * pf["th_nba_ast_fano20"]
    pf["th_nba_ix_total_x_pts_p90"] = (pf["th_nba_pregame_total"] - 225.0) * pf["th_nba_pts_p90_20"]
    pf["th_nba_ix_total_x_tpm_fano"] = (pf["th_nba_pregame_total"] - 225.0) * pf["th_nba_tpm_fano20"]

    pf["slate_date"] = pf["date"].dt.strftime("%Y-%m-%d")
    th_cols = sorted([c for c in pf.columns if c.startswith("th_nba_")])
    keep = ["gid", "pid", "slate_date", "season", "team", "opp", "n_prior_p"] + th_cols
    return pf[keep].reset_index(drop=True), th_cols


def run_causality_mutation_test(pf, tg, odds_df, out_df, feat_cols):
    max_date = pd.to_datetime(pf["date"]).max()
    max_gids = set(pf.loc[pd.to_datetime(pf["date"]) == max_date, "gid"].astype(str))

    pf_m = pf.copy()
    pf_m.loc[pf_m["gid"].astype(str).isin(max_gids), ["min", "pts", "reb", "ast", "tpm", "fga", "fta", "tov", "pf", "starter", "margin"]] = 999.0
    tg_m = tg.copy()
    tg_m.loc[tg_m["gid"].astype(str).isin(max_gids), ["fga", "fta", "oreb", "tov", "margin"]] = 999.0

    out_m, _ = build_features(pf_m, tg_m, odds_df)
    a = out_df[out_df["gid"].isin(max_gids)].sort_values(["gid", "pid"])[feat_cols].reset_index(drop=True)
    b = out_m[out_m["gid"].isin(max_gids)].sort_values(["gid", "pid"])[feat_cols].reset_index(drop=True)
    max_diff = float(np.nanmax(np.abs(a.values - b.values)))
    assert max_diff == 0.0, f"NBA CAUSALITY MUTATION FAILED: max_diff={max_diff}"
    return {"max_date": str(max_date.date()), "n_mutated_gids": len(max_gids), "n_mutated_rows": len(a), "mutation_test_max_diff": max_diff}


def main():
    odds_df = load_espn_pregame_odds()
    pf = pd.read_pickle(f"{BASE}/data/nba_factors/player_features.pkl")
    pf = pf[pf["season"].isin([2023, 2024, 2025])][
        ["gid", "pid", "team", "opp", "home", "date", "season", "starter", "min", "pts", "reb", "ast", "tpm", "fga", "fta", "tov", "pf", "margin"]
    ].copy()
    tg = pd.read_pickle(f"{BASE}/data/nba_factors/team_games.pkl")
    tg = tg[tg["season"].isin([2023, 2024, 2025])][
        ["gid", "team", "date", "season", "fga", "fta", "oreb", "tov", "margin"]
    ].copy()

    out_df, th_cols = build_features(pf, tg, odds_df)
    leak = run_causality_mutation_test(pf, tg, odds_df, out_df, th_cols)

    out_path = os.path.join(OUT_DIR, "nba_tail_hazard.parquet")
    out_df.to_parquet(out_path, index=False)
    null_max = float(out_df[th_cols].isna().mean().max())
    print(f"NBA tail-hazard built: shape={out_df.shape}, n_th_cols={len(th_cols)}, max_null_rate={null_max:.6f}")
    print("Mutation test:", leak)
    del pf, tg, odds_df, out_df
    gc.collect()


if __name__ == "__main__":
    main()
