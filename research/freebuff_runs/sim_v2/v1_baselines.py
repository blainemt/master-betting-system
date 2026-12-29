#!/usr/bin/env python3
"""V1 static Gaussian / Dirichlet baseline functions (NBA) + V1-style NFL Gaussian baseline.

NBA V1 equations are carried over from research/game_sim/sim_nba.py (the original V1 baseline)
so the side-by-side benchmark compares V2's state machine to the exact V1 architecture.
NFL did not have a V1 simulator in research/game_sim; a V1-style static final-score Gaussian
+ independent Gaussian player draws baseline is defined here for the side-by-side comparison.
"""
import math
import numpy as np
import pandas as pd
from sim_v2_nba import fit_game_params, shrink_feat, norm_team, MK_MAP

BETAS = {"pts": (0.16, 0.05), "reb": (0.07, 0.09), "ast": (0.12, 0.11), "tpm": (0.14, 0.07)}


def fit_blowout(tg, q1, train_seasons):
    q = q1[(q1.season.isin(train_seasons)) & (q1.valid_game == 1) & (q1.full_minutes.between(5, 44))].copy()
    q["game_id"] = q["game_id"].astype(str)
    tm = tg[tg.season.isin(train_seasons)][["game_id", "team", "margin"]].drop_duplicates(["game_id", "team"])
    tm["game_id"] = tm["game_id"].astype(str)
    q = q.merge(tm, on=["game_id", "team"], how="left", suffixes=("", "_tg"))
    if "margin" not in q.columns:
        q["margin"] = q.get("margin_tg")
    elif "margin_tg" in q.columns:
        q["margin"] = q["margin"].fillna(q["margin_tg"])
    q = q.dropna(subset=["margin", "full_minutes"])
    q["abs_m"] = q["margin"].abs()
    base = q.groupby("player_id")["full_minutes"].transform("mean")
    q["ratio"] = q["full_minutes"] / base.clip(lower=4)
    out = {}
    for is_st, name in [(1, "starter"), (0, "bench")]:
        s = q[q.starter == is_st]
        if len(s) < 50:
            out[name] = {"T": 18.0, "k": 0.008 if is_st else 0.003, "n": int(len(s))}
            continue
        best = None
        for T in np.arange(10, 27, 2):
            x = np.maximum(0, s["abs_m"].to_numpy(float) - T)
            y = s["ratio"].to_numpy(float) - 1.0
            if is_st:
                k = float(max(0.0, min(0.05, -np.sum(x * y) / max(np.sum(x * x), 1e-9))))
                pred = -k * x
            else:
                k = float(max(0.0, min(0.03, np.sum(x * y) / max(np.sum(x * x), 1e-9))))
                pred = k * x
            sse = float(np.sum((y - pred) ** 2))
            if best is None or sse < best[0]:
                best = (sse, float(T), k)
        out[name] = {"T": best[1], "k": best[2], "n": int(len(s))}
    return out


def blow_factor(path, is_home, starter_flag, blow):
    m = path["margin"] if is_home else -path["margin"]
    abs_m = np.maximum(np.abs(path["m3"] if is_home else -path["m3"]), np.abs(m))
    if starter_flag >= 0.5:
        b = blow["starter"]
        return np.clip(1.0 - b["k"] * np.maximum(0.0, abs_m - b["T"]), 0.40, 1.0)
    b = blow["bench"]
    return np.clip(1.0 + b["k"] * np.maximum(0.0, abs_m - b["T"]), 1.0, 1.35)


def var_ratio_from_legs(train_legs):
    d = train_legs[(train_legs.side == "YES") & train_legs.f_mean.notna() & train_legs.f_sd.notna()
                   & train_legs.actual.notna() & (train_legs.f_sd > 0)]
    out = {}
    for mkt, g in d.groupby("market"):
        r = float(np.mean((g.actual - g.f_mean) ** 2) / max(np.mean(g.f_sd ** 2), 1e-9))
        out[mkt] = float(np.clip(r, 0.45, 2.5))
    for mkt in ["pts", "reb", "ast", "tpm"]:
        out.setdefault(mkt, 1.0)
    return out


def sim_v1_nba_paths(rng, N, exp_h, exp_a, params):
    sd = params["sd_team"]
    a = params["a_pace"]
    alpha = params["alpha_q"]
    zp = rng.standard_normal(N)
    zh = rng.standard_normal(N)
    za = rng.standard_normal(N)
    b = math.sqrt(max(0.0, 1.0 - a * a))
    tot_h = np.maximum(exp_h + sd * (a * zp + b * zh), 55.0)
    tot_a = np.maximum(exp_a + sd * (a * zp + b * za), 55.0)
    sh_h = rng.dirichlet([alpha] * 4, size=N)
    sh_a = rng.dirichlet([alpha] * 4, size=N)
    qh = np.rint(tot_h[:, None] * sh_h)
    qa = np.rint(tot_a[:, None] * sh_a)
    H = qh.sum(1)
    A = qa.sum(1)
    ot_h = np.zeros(N)
    ot_a = np.zeros(N)
    ties = H == A
    guard = 0
    while ties.any() and guard < 10:
        k = int(ties.sum())
        add_h = np.rint(rng.normal(11.0, 4.0, k))
        add_a = np.rint(rng.normal(11.0, 4.0, k))
        idx = np.where(ties)[0]
        ot_h[idx] += add_h
        ot_a[idx] += add_a
        H[idx] += add_h
        A[idx] += add_a
        ties = H == A
        guard += 1
    margin = H - A
    q1h = qh[:, 0]
    q1a = qa[:, 0]
    h1h = qh[:, 0] + qh[:, 1]
    h1a = qa[:, 0] + qa[:, 1]
    m3 = qh[:, :3].sum(1) - qa[:, :3].sum(1)
    return {
        "H": H, "A": A, "total": H + A, "margin": margin,
        "q1_home": q1h, "q1_away": q1a, "q1_total": q1h + q1a, "q1_margin": q1h - q1a,
        "h1_home": h1h, "h1_away": h1a, "h1_total": h1h + h1a, "h1_margin": h1h - h1a,
        "q2_home": qh[:, 1], "q2_away": qa[:, 1], "q3_home": qh[:, 2], "q3_away": qa[:, 2],
        "q4_home": qh[:, 3], "q4_away": qa[:, 3], "m3": m3, "zp": zp,
        "z_home": (H - exp_h) / max(sd, 1e-6), "z_away": (A - exp_a) / max(sd, 1e-6),
        "exp_h": exp_h, "exp_a": exp_a,
    }


def simulate_v1_player_stat(rng, N, path, m, sd, min_mean, min_sd, starter_flag, blow, mkt,
                            team_is_home, vr_scale):
    if not np.isfinite(m) or not np.isfinite(sd) or sd <= 0:
        return None
    b_s, b_p = BETAS.get(mkt, (0.12, 0.05))
    f_blow = blow_factor(path, team_is_home, starter_flag, blow)
    sigma_min = float(np.clip((min_sd / max(min_mean, 1.0)) if (np.isfinite(min_sd) and np.isfinite(min_mean) and min_mean > 0) else 0.12, 0.0, 0.35))
    zmin = rng.normal(0, sigma_min, N)
    min_factor = np.clip(f_blow * (1.0 + zmin), 0.25, 1.5)
    if team_is_home:
        z_score = path["z_home"]
    else:
        z_score = path["z_away"]
    shared = min_factor * (1.0 + b_s * z_score + b_p * path["zp"])
    mean_adj = m * shared
    total_sd = sd * math.sqrt(vr_scale)
    shared_var = (m * b_s) ** 2 + (m * b_p) ** 2 + (0.15 * m * sigma_min) ** 2
    resid_sd = math.sqrt(max(total_sd ** 2 - shared_var, (0.28 * total_sd) ** 2))
    X = mean_adj + rng.normal(0, 1, N) * resid_sd * np.sqrt(np.clip(min_factor, 0.25, 1.3))
    return X, min_factor


def v1_minutes_paths(rng, N, path, min_mean, min_sd, starter_flag, blow, team_is_home):
    f_blow = blow_factor(path, team_is_home, starter_flag, blow)
    sigma_min = float(np.clip((min_sd / max(min_mean, 1.0)) if (np.isfinite(min_sd) and np.isfinite(min_mean) and min_mean > 0) else 0.12, 0.0, 0.35))
    return np.clip(f_blow * (1.0 + rng.normal(0, sigma_min, N)), 0.25, 1.5) * min_mean


def prep_v1_nba(data, train_seasons):
    params = fit_game_params(data["tg"][data["tg"].season.isin(train_seasons)])
    blow = fit_blowout(data["tg"], data["hist_q1"], train_seasons)
    vr = var_ratio_from_legs(data["hist_legs"][data["hist_legs"].season.isin(train_seasons)])
    return params, blow, vr
