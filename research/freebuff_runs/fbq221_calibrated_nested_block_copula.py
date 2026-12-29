#!/usr/bin/env python3
"""FBQ-221: prior-fit calibrated marginals with nested/block NBA copulas.

Research-only analysis. Reads derived parquet files and writes only the compact
JSON and Markdown artifacts in research/freebuff_runs. No SQLite or network use.

Primary score is rebuilt using the FBQ-188 V6 CatBoost prior-fit recipe. The
dependence candidates are independence, exchangeable Gaussian, exchangeable
Clayton-on-misses, nested Gaussian (player/team/game/slate), and nested t
(same nested correlation structure; finite nu selected from within-game pairs).
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from scipy.optimize import minimize, minimize_scalar
from scipy.special import ndtr, ndtri
from scipy.stats import chi2, gamma as gamma_dist, norm, t as student_t
from scipy.stats import qmc

HERE = Path(__file__).resolve().parent
OUT_JSON = HERE / "fbq221_calibrated_nested_block_copula.json"
OUT_MD = HERE / "fbq221_calibrated_nested_block_copula.md"
SEED = 22120261222
B_BOOT = 1000
K_GRID = [2, 4, 8, 12, 16, 25]
POOL_GRID = {"P85": 0.85, "P90": 0.90, "P95": 0.95}
FOLDS = {
    "F1": {"train": ["2023-24"], "test": "2024-25"},
    "F2": {"train": ["2023-24", "2024-25"], "test": "2025-26"},
}
BAD_MONTH_DAYS = {"11-28", "11-29"}
FEATURES = [
    "p_prior", "logit_p_prior", "fair", "logit_fair", "ask", "logit_ask",
    "edge_fair_logit", "edge_fair_raw", "edge_ask_logit", "line", "abs_line",
    "alt_dist", "side_yes", "sport_NBA", "sport_NHL", "sport_NFL",
    "mkt_pts", "mkt_reb", "mkt_ast", "mkt_tpm", "mkt_player_receptions",
    "mkt_player_rush_yds", "mkt_player_reception_yds", "mkt_player_points",
    "mkt_player_shots_on_goal", "f_mean", "f_sd", "f_z", "f_ewm5_stat",
    "f_ewm5_usage", "f_toi", "f_rate_prior", "f_rate_prior3", "f_pp_toi",
    "f_pp_share", "f_shifts", "f_pace", "f_dvp", "f_p_pf36", "f_blowout",
    "f_blowout_rate", "f_spread", "f_total", "f_implied", "f_abs_spread",
    "f_wind", "f_temp", "f_rest_days", "f_b2b", "f_travel", "f_n_prior",
    "f_alt_line", "f_prior_over", "f_target_share", "f_wopr", "f_snap",
    "f_route", "f_is_qb", "f_is_rb", "f_is_wr", "f_is_te", "f_backup",
    "f_tempo", "f_pred_tempo", "f_neutral", "f_is_conf", "f_early",
    "f_min_games", "f_home_games", "f_away_games", "f_home_cont",
    "f_away_cont", "f_team_gf10", "f_team_ga10", "f_close_ml", "f_close_tot",
]
FCOLS = [c for c in FEATURES if c.startswith("f_")]
MODELS = ["exchangeable_gaussian", "exchangeable_clayton", "block_gaussian", "nested_student_t"]


def as_jsonable(obj):
    if isinstance(obj, dict):
        return {str(k): as_jsonable(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [as_jsonable(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        return float(obj) if np.isfinite(obj) else None
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    return obj


def ece10(p, y):
    p, y = np.asarray(p, float), np.asarray(y, float)
    edges = np.linspace(0, 1, 11)
    ix = np.clip(np.digitize(p, edges) - 1, 0, 9)
    return float(sum(np.mean(ix == b) * abs(np.mean(y[ix == b]) - np.mean(p[ix == b]))
                     for b in range(10) if np.any(ix == b)))


def enrich_features(d):
    d = d.copy()
    for c in FCOLS:
        if c not in d:
            d[c] = np.nan
    p = np.clip(d.p_prior.to_numpy(float), 1e-4, 1 - 1e-4)
    fair = np.clip(pd.to_numeric(d.fair, errors="coerce").fillna(.5).to_numpy(float), 1e-4, 1-1e-4)
    ask = np.clip(pd.to_numeric(d.ask, errors="coerce").fillna(.5).to_numpy(float), 1e-4, 1-1e-4)
    logit = lambda x: np.log(x / (1 - x))
    d["logit_p_prior"] = logit(p)
    d["logit_fair"] = logit(fair)
    d["logit_ask"] = logit(ask)
    d["edge_fair_logit"] = d.logit_p_prior - d.logit_fair
    d["edge_fair_raw"] = p - fair
    d["edge_ask_logit"] = d.logit_p_prior - d.logit_ask
    d["line"] = pd.to_numeric(d.line, errors="coerce")
    d["abs_line"] = d.line.abs()
    d["side_yes"] = (d.side.astype(str) == "YES").astype(float)
    for sp in ("NBA", "NHL", "NFL"):
        d["sport_" + sp] = (d.sport.astype(str) == sp).astype(float)
    for market in ("pts", "reb", "ast", "tpm", "player_receptions", "player_rush_yds",
                   "player_reception_yds", "player_points", "player_shots_on_goal"):
        d["mkt_" + market] = (d.market.astype(str) == market).astype(float)
    d["hit"] = pd.to_numeric(d.hit, errors="coerce")
    return d


def load_panel():
    legs_path = HERE / "fs_parlay_legs.parquet"
    cols = list(dict.fromkeys([
        "leg_id", "sport", "season", "date", "gid", "entity", "player_key", "market",
        "side", "line", "alt_dist", "ask", "fair", "hit", "price_source", *FCOLS,
    ]))
    legs = pd.read_parquet(legs_path, columns=cols)
    scored = []
    for name in ("fs_parlay_scored_nfl.parquet", "fs_parlay_scored_nhl.parquet",
                 "fs_parlay_part_nba_2023-24_scored.parquet"):
        f = pd.read_parquet(HERE / name, columns=["leg_id", "p_prior"])
        scored.append(f.dropna(subset=["p_prior"]).drop_duplicates("leg_id"))
    prior = pd.concat(scored, ignore_index=True).drop_duplicates("leg_id")
    d = legs[legs.sport.isin(["NBA", "NHL", "NFL"])].merge(prior, on="leg_id", how="left")
    d["p_prior"] = pd.to_numeric(d.p_prior, errors="coerce").astype(float)
    # FBQ-188's explicitly documented NBA 2024-25/2025-26 prior rebuild.
    miss = d.p_prior.isna() & (d.sport == "NBA")
    if miss.any():
        from scipy.stats import norm as normal_dist, poisson
        def nba_prior(row):
            mu = row.f_mean if pd.notna(row.f_mean) else row.line
            sd = row.f_sd if pd.notna(row.f_sd) and row.f_sd > .2 else max(1.0, .45 * max(mu, 1.0))
            if row.market in ("tpm", "player_threes"):
                over = poisson.sf(np.floor(row.line + 1.0).astype(int) - 1, max(mu, .05))
            else:
                over = 1 - normal_dist.cdf((row.line - mu) / sd)
            return over if row.side == "YES" else 1 - over
        d.loc[miss, "p_prior"] = d.loc[miss].apply(nba_prior, axis=1)
    d["date"] = d.date.astype(str)
    d["season"] = d.season.astype(str)
    d["gid"] = d.gid.astype(str)
    bad = d.date.str[5:].isin(BAD_MONTH_DAYS)
    removed = int(bad.sum())
    d = d.loc[~bad & d.p_prior.between(.80, .99) & d.hit.notna()].copy()
    d = enrich_features(d)

    # Map the NBA source's team label onto the historical alt-rung legs.
    base = pd.read_parquet(HERE / "fs_nba_base.parquet",
                           columns=["gid", "date_et", "season", "player", "team"])
    base["date"] = base.date_et.astype(str)
    base["season"] = base.season.astype(str)
    base["player_norm"] = base.player.astype(str).str.strip().str.lower()
    base = base[["gid", "date", "season", "player_norm", "team"]].drop_duplicates()
    base = base.drop_duplicates(["gid", "date", "season", "player_norm"])
    d["entity_norm"] = d.entity.astype(str).str.strip().str.lower()
    nba_mask = d.sport == "NBA"
    mapped = d.loc[nba_mask, ["leg_id", "gid", "date", "season", "entity_norm"]].merge(
        base, left_on=["gid", "date", "season", "entity_norm"],
        right_on=["gid", "date", "season", "player_norm"], how="left")
    team_map = mapped.drop_duplicates("leg_id").set_index("leg_id").team
    d["team"] = d.leg_id.map(team_map)
    d["player_group"] = d.player_key.fillna(d.entity_norm).astype(str)
    d["date"] = d.date.astype(str)
    return d, {"input_rows": int(len(legs)), "excluded_nov28_29": removed,
               "panel_rows": int(len(d)), "nba_team_map_rate": float(d.loc[nba_mask, "team"].notna().mean()),
               "season_counts": d.groupby(["sport", "season"]).size().astype(int).to_dict()}


def make_matrix(train, test):
    tr, te = train[FEATURES].copy(), test[FEATURES].copy()
    for c in FEATURES:
        tr[c] = pd.to_numeric(tr[c], errors="coerce")
        te[c] = pd.to_numeric(te[c], errors="coerce")
    med = tr.median(numeric_only=True)
    return tr.fillna(med).fillna(0).to_numpy(float), te.fillna(med).fillna(0).to_numpy(float)


def train_calibrated_models(d):
    scored, meta, fold_checks = {}, {}, {}
    for fname, split in FOLDS.items():
        tr = d[d.season.isin(split["train"])].copy()
        te = d[d.season == split["test"]].copy()
        overlap = set(tr.gid) & set(te.gid)
        if overlap:
            raise AssertionError(f"{fname} gid overlap={len(overlap)}")
        Xtr, Xte = make_matrix(tr, te)
        # Match FBQ-188 V6 model specification; calibration is strictly train-season fit.
        clf = CatBoostClassifier(iterations=400, depth=5, learning_rate=.05,
                                 l2_leaf_reg=3.0, loss_function="Logloss", verbose=0,
                                 allow_writing_files=False, random_seed=20261221,
                                 thread_count=4)
        t0 = time.time()
        clf.fit(Xtr, tr.hit.to_numpy(int))
        pte = np.clip(clf.predict_proba(Xte)[:, 1], 1e-6, 1-1e-6)
        ptr = np.clip(clf.predict_proba(Xtr)[:, 1], 1e-6, 1-1e-6)
        tr["p_cal"] = ptr
        te["p_cal"] = pte
        scored[fname] = {"train": tr, "test": te}
        pool_ece = {}
        for pool, threshold in POOL_GRID.items():
            mask = te.p_cal >= threshold
            pool_ece[pool] = {"n": int(mask.sum()), "ece_10bin": ece10(pte[mask], te.hit.to_numpy(float)[mask]) if mask.any() else None,
                              "mean_p": float(pte[mask].mean()) if mask.any() else None,
                              "hit_rate": float(te.loc[mask, "hit"].mean()) if mask.any() else None}
        fold_checks[fname] = {"train_n": len(tr), "test_n": len(te), "gid_overlap": len(overlap),
                              "train_seasons": split["train"], "test_season": split["test"],
                              "test_by_sport": te.sport.value_counts().to_dict(), "calibration": pool_ece,
                              "fit_seconds": round(time.time()-t0, 2),
                              "fit_prediction_note": "dependence fitting uses predictions from a model fit on the entire training fold; training p_cal is in-sample, test p_cal is strictly OOS"}
    return scored, fold_checks


def pair_type(row_a, row_b):
    if row_a.gid != row_b.gid:
        return "slate"
    if row_a.player_group == row_b.player_group:
        return "player"
    if pd.notna(row_a.team) and pd.notna(row_b.team) and row_a.team == row_b.team:
        return "team"
    return "game"


def sample_pairs(df, seed, max_each_date=180, max_total=18000):
    rng = np.random.default_rng(seed)
    records = []
    for date, g in df.groupby("date", sort=False):
        if len(g) < 2:
            continue
        arr = g[["p_cal", "hit", "gid", "player_group", "team"]].reset_index(drop=True)
        n = len(arr)
        count = min(max_each_date, n*(n-1)//2)
        # Draw unique unordered pairs without constructing a quadratic full matrix.
        ii = rng.integers(0, n, size=count*4)
        jj = rng.integers(0, n, size=count*4)
        keep = ii < jj
        pairs = np.unique(np.column_stack([ii[keep], jj[keep]]), axis=0)[:count]
        for i, j in pairs:
            a, b = arr.iloc[int(i)], arr.iloc[int(j)]
            typ = pair_type(a, b)
            records.append((float(a.p_cal), float(b.p_cal), int(a.hit), int(b.hit), typ))
    if len(records) > max_total:
        ix = rng.choice(len(records), max_total, replace=False)
        records = [records[i] for i in ix]
    return pd.DataFrame(records, columns=["p1", "p2", "y1", "y2", "type"])


def gaussian_pair_p11(p1, p2, rho, nodes=18):
    z, w = np.polynomial.hermite_e.hermegauss(nodes)
    w = w / w.sum()
    z1, z2 = ndtri(np.clip(1-p1, 1e-9, 1-1e-9)), ndtri(np.clip(1-p2, 1e-9, 1-1e-9))
    sr, se = math.sqrt(max(rho, 0)), math.sqrt(max(1-rho, 1e-8))
    c1 = 1 - ndtr((z1[:, None] - sr*z[None, :])/se)
    c2 = 1 - ndtr((z2[:, None] - sr*z[None, :])/se)
    return (c1*c2) @ w


def pair_nll_gauss(pairs, rho):
    p1, p2 = pairs.p1.to_numpy(float), pairs.p2.to_numpy(float)
    y1, y2 = pairs.y1.to_numpy(int), pairs.y2.to_numpy(int)
    p11 = np.clip(gaussian_pair_p11(p1, p2, rho), 1e-12, 1-1e-12)
    probs = np.where((y1==1)&(y2==1), p11,
             np.where((y1==1)&(y2==0), p1-p11,
             np.where((y1==0)&(y2==1), p2-p11, 1-p1-p2+p11)))
    return float(-np.log(np.clip(probs, 1e-12, 1)).mean())


def fit_gaussian_rho(pairs):
    if len(pairs) < 100:
        return 0.0
    grid = np.linspace(0, .7, 36)
    vals = [pair_nll_gauss(pairs, r) for r in grid]
    best = int(np.argmin(vals))
    lo, hi = max(0, grid[max(best-1, 0)]), min(.95, grid[min(best+1, len(grid)-1)])
    if hi <= lo:
        return float(grid[best])
    res = minimize_scalar(lambda r: pair_nll_gauss(pairs, r), bounds=(lo, hi), method="bounded")
    return float(res.x)


def clayton_pair_p11(p1, p2, theta, m=51):
    if theta <= 1e-5:
        return p1*p2
    q1, q2 = 1-np.asarray(p1), 1-np.asarray(p2)
    u = (np.arange(m)+.5)/m
    w = gamma_dist.ppf(u, 1/theta)
    miss1 = np.exp(-w[None, :] * np.maximum(q1[:, None]**(-theta)-1, 0))
    miss2 = np.exp(-w[None, :] * np.maximum(q2[:, None]**(-theta)-1, 0))
    return np.mean((1-miss1)*(1-miss2), axis=1)


def pair_nll_clayton(pairs, theta):
    p1, p2 = pairs.p1.to_numpy(float), pairs.p2.to_numpy(float)
    y1, y2 = pairs.y1.to_numpy(int), pairs.y2.to_numpy(int)
    p11 = np.clip(clayton_pair_p11(p1, p2, theta), 1e-12, 1-1e-12)
    probs = np.where((y1==1)&(y2==1), p11,
             np.where((y1==1)&(y2==0), p1-p11,
             np.where((y1==0)&(y2==1), p2-p11, 1-p1-p2+p11)))
    return float(-np.log(np.clip(probs, 1e-12, 1)).mean())


def fit_clayton_theta(pairs):
    if len(pairs) < 100:
        return 0.0
    res = minimize_scalar(lambda t: pair_nll_clayton(pairs, t), bounds=(0, 8), method="bounded",
                          options={"xatol": .02})
    return float(res.x)


def t_pair_p11(p1, p2, rho, nu, m=9, gh=9):
    z, wz = np.polynomial.hermite_e.hermegauss(gh)
    wz /= wz.sum()
    u = (np.arange(m)+.5)/m
    scale = np.sqrt(np.clip(chi2.ppf(u, nu)/nu, 1e-8, None))
    t1 = student_t.ppf(np.clip(1-p1, 1e-9, 1-1e-9), nu)
    t2 = student_t.ppf(np.clip(1-p2, 1e-9, 1-1e-9), nu)
    sr, se = math.sqrt(max(rho, 0)), math.sqrt(max(1-rho, 1e-8))
    # integrate common chi-square and correlated normal factor
    out = np.zeros(len(p1))
    for s in scale:
        c1 = 1-ndtr((t1[:, None]*s-sr*z[None, :])/se)
        c2 = 1-ndtr((t2[:, None]*s-sr*z[None, :])/se)
        out += (c1*c2) @ wz / m
    return out


def pair_nll_t(pairs, rho, nu):
    p1, p2 = pairs.p1.to_numpy(float), pairs.p2.to_numpy(float)
    y1, y2 = pairs.y1.to_numpy(int), pairs.y2.to_numpy(int)
    p11 = np.clip(t_pair_p11(p1, p2, rho, nu), 1e-12, 1-1e-12)
    probs = np.where((y1==1)&(y2==1), p11,
             np.where((y1==1)&(y2==0), p1-p11,
             np.where((y1==0)&(y2==1), p2-p11, 1-p1-p2+p11)))
    return float(-np.log(np.clip(probs, 1e-12, 1)).mean())


def fit_nested_parameters(pairs):
    by = {t: pairs[pairs.type == t] for t in ("slate", "game", "team", "player")}
    rho_raw = {t: fit_gaussian_rho(by[t]) for t in by}
    # Constrained composite likelihood for a valid nested random-effects matrix:
    # rho_player >= rho_team >= rho_game >= rho_slate >= 0.
    start = np.sort(np.array([rho_raw[t] for t in ("slate", "game", "team", "player")]))
    if len(pairs):
        def objective(x):
            return sum(len(by[t])*pair_nll_gauss(by[t], float(x[i]))
                       for i, t in enumerate(("slate", "game", "team", "player")) if len(by[t]))
        constraints = [
            {"type": "ineq", "fun": lambda x: x[1]-x[0]},
            {"type": "ineq", "fun": lambda x: x[2]-x[1]},
            {"type": "ineq", "fun": lambda x: x[3]-x[2]},
        ]
        fit = minimize(objective, start, method="SLSQP", bounds=[(0, .95)]*4,
                       constraints=constraints, options={"maxiter": 90, "ftol": 1e-9})
        fitted = fit.x if fit.success and np.all(np.isfinite(fit.x)) else start
    else:
        fitted = np.zeros(4)
    rho = {t: float(fitted[i]) for i, t in enumerate(("slate", "game", "team", "player"))}
    wg = pairs[pairs.type.isin(["game", "team", "player"])].copy()
    if len(wg) >= 100:
        scores = []
        for nu in [2.5, 3, 4, 6, 10, 20, 40, 100]:
            vals = []
            for typ in ("game", "team", "player"):
                sub = by[typ]
                if len(sub):
                    vals.append((len(sub), pair_nll_t(sub, rho[typ], nu)))
            scores.append((sum(n*v for n, v in vals)/sum(n for n, _ in vals), nu))
        nu = float(min(scores)[1])
    else:
        nu = None
    return {"rho": rho, "rho_unconstrained": rho_raw, "nu_within_game": nu,
            "pair_counts": {t: int(len(by[t])) for t in by}}


def sample_bundles(df, seed, reps=6):
    rng = np.random.default_rng(seed)
    out = {}
    for k in K_GRID:
        rows = []
        for date, slate in df.groupby("date", sort=False):
            if len(slate) < k:
                continue
            slate = slate.reset_index(drop=True)
            for _ in range(reps):
                ix = rng.choice(len(slate), size=k, replace=False)
                b = slate.iloc[ix]
                rows.append({"p": b.p_cal.to_numpy(float), "y": b.hit.to_numpy(int),
                             "ask": b.ask.to_numpy(float), "date": str(date),
                             "anchor_gid": str(b.gid.iloc[0]), "gids": b.gid.astype(str).to_numpy(),
                             "teams": b.team.fillna("UNK").astype(str).to_numpy(),
                             "players": b.player_group.astype(str).to_numpy()})
        out[k] = rows
    return out


def sobol_uniform(n, dim, seed):
    power = int(math.ceil(math.log2(max(n, 2))))
    u = qmc.Sobol(d=max(dim, 1), scramble=True, seed=seed).random_base2(power)
    return np.clip(u[:n], 1e-10, 1-1e-10)


def block_score(bundle, rho, family, nu=None, n_sim=256, seed=0):
    p = np.clip(bundle["p"], 1e-7, 1-1e-7)
    k = len(p)
    if family == "independence":
        return float(np.prod(p))
    if family == "exchangeable_gaussian":
        r = float(rho)
        u = sobol_uniform(n_sim, 1, seed)
        z = norm.ppf(u[:, 0])
        cond = 1-ndtr((ndtri(1-p)[None, :] - math.sqrt(r)*z[:, None]) / math.sqrt(max(1-r, 1e-8)))
        return float(np.mean(np.prod(cond, axis=1)))
    if family == "exchangeable_clayton":
        theta = float(rho)
        if theta < 1e-3:
            return float(np.prod(p))
        u = (np.arange(81)+.5)/81
        w = gamma_dist.ppf(u, 1/theta)
        miss = np.exp(-w[:, None] * np.maximum((1-p)[None, :]**(-theta)-1, 0))
        return float(np.mean(np.prod(1-miss, axis=1)))

    r = rho["rho"] if "rho" in rho else rho
    # Each Gaussian factor is shared at its corresponding nested grouping level.
    group_game = np.asarray(bundle["gids"], dtype=str)
    group_team = np.asarray([a + "|" + b for a, b in zip(bundle["gids"], bundle["teams"])])
    group_player = np.asarray([a + "|" + b for a, b in zip(bundle["gids"], bundle["players"])])
    uniq_g, inv_g = np.unique(group_game, return_inverse=True)
    uniq_t, inv_t = np.unique(group_team, return_inverse=True)
    uniq_p, inv_p = np.unique(group_player, return_inverse=True)
    dim = 1 + len(uniq_g) + len(uniq_t) + len(uniq_p) + (1 if family == "nested_student_t" else 0)
    u = sobol_uniform(n_sim, dim, seed)
    z = norm.ppf(u[:, :dim-(1 if family == "nested_student_t" else 0)])
    j = 0
    z_slate = z[:, j:j+1]; j += 1
    z_game = z[:, j:j+len(uniq_g)][:, inv_g]; j += len(uniq_g)
    z_team = z[:, j:j+len(uniq_t)][:, inv_t]; j += len(uniq_t)
    z_player = z[:, j:j+len(uniq_p)][:, inv_p]
    shared = (math.sqrt(max(r["slate"], 0))*z_slate +
              math.sqrt(max(r["game"]-r["slate"], 0))*z_game +
              math.sqrt(max(r["team"]-r["game"], 0))*z_team +
              math.sqrt(max(r["player"]-r["team"], 0))*z_player)
    resid = math.sqrt(max(1-r["player"], 1e-8))
    if family == "nested_student_t":
        nu = max(float(nu or 100), 2.01)
        w = np.sqrt(chi2.ppf(u[:, -1], nu)/nu)
        threshold = student_t.ppf(1-p, nu)
        cond = 1-ndtr((threshold[None, :]*w[:, None]-shared)/resid)
    else:
        threshold = ndtri(1-p)
        cond = 1-ndtr((threshold[None, :]-shared)/resid)
    return float(np.mean(np.prod(np.clip(cond, 1e-14, 1), axis=1)))


def exact_cost(ask, rate):
    ask = np.clip(np.asarray(ask, float), 0, 1)
    fee = np.ceil(rate * ask * (1-ask) * 100 - 1e-9) / 100
    return float(np.prod(ask+fee))


def cluster_boot(delta, clusters, seed):
    delta = np.asarray(delta, float)
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    c = len(uniq)
    if c < 2:
        return {"ci95": [None, None], "p_two_sided": None, "clusters": int(c)}
    sums = np.bincount(codes, weights=delta, minlength=c)
    counts = np.bincount(codes, minlength=c)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, c, size=(B_BOOT, c))
    draws = sums[idx].sum(axis=1)/counts[idx].sum(axis=1)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    mean = float(delta.mean())
    centered = draws - mean
    p = min(1., 2*min((np.sum(centered <= 0)+1)/(B_BOOT+1),
                      (np.sum(centered >= 0)+1)/(B_BOOT+1)))
    return {"ci95": [float(lo), float(hi)], "p_two_sided": float(p), "clusters": int(c)}


def cluster_boot_ratio(hit, cost, clusters, seed):
    hit, cost = np.asarray(hit, float), np.asarray(cost, float)
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    c = len(uniq)
    profit = hit-cost
    point = float(profit.sum()/cost.sum()) if cost.sum() > 0 else None
    if c < 2 or point is None:
        return {"roi": point, "ci95": [None, None], "p_roi_le0": None, "clusters": int(c)}
    p_sum = np.bincount(codes, weights=profit, minlength=c)
    c_sum = np.bincount(codes, weights=cost, minlength=c)
    rng = np.random.default_rng(seed)
    ix = rng.integers(0, c, size=(B_BOOT, c))
    den = c_sum[ix].sum(axis=1)
    draws = p_sum[ix].sum(axis=1)/np.clip(den, 1e-12, None)
    lo, hi = np.percentile(draws, [2.5, 97.5])
    p_le0 = (np.sum(draws <= 0)+1)/(B_BOOT+1)
    return {"roi": point, "ci95": [float(lo), float(hi)],
            "p_roi_le0": float(p_le0), "clusters": int(c)}


def adjust_tests(records):
    vals = np.array([r["p_adjust_input"] for r in records], float)
    m = len(vals)
    order = np.argsort(vals)
    bh = np.empty(m)
    q = vals[order]*m/np.arange(1, m+1)
    for i in range(m-2, -1, -1):
        q[i] = min(q[i], q[i+1])
    bh[order] = np.clip(q, 0, 1)
    holm = np.empty(m)
    h = np.maximum.accumulate(vals[order]*(m-np.arange(m)))
    holm[order] = np.clip(h, 0, 1)
    for i, r in enumerate(records):
        r["q_bh"] = float(bh[i])
        r["p_holm"] = float(holm[i])


def eval_fold_pool(fold, pool, threshold, train, test, seed):
    train = train[(train.sport == "NBA") & (train.p_cal >= threshold)].copy()
    test = test[(test.sport == "NBA") & (test.p_cal >= threshold)].copy()
    train_pairs = sample_pairs(train, seed+1)
    test_bundles = sample_bundles(test, seed+2, reps=3)
    train_bundles = sample_bundles(train, seed+3, reps=1)
    params = fit_nested_parameters(train_pairs)
    all_pairs = train_pairs
    rho_ex = fit_gaussian_rho(all_pairs)
    theta_ex = fit_clayton_theta(all_pairs)
    fitted = {"exchangeable_gaussian": rho_ex, "exchangeable_clayton": theta_ex,
              "block_gaussian": params["rho"], "nested_student_t": params["rho"]}
    train_scores = {}
    for fam, par in fitted.items():
        train_scores[fam] = {}
        for k, bundles in train_bundles.items():
            if bundles:
                pred = [block_score(b, par, fam, params["nu_within_game"], seed=seed+17+i)
                        for i, b in enumerate(bundles)]
                costs = [exact_cost(b["ask"], .07) for b in bundles]
                train_scores[fam][k] = {"pred_mean": float(np.mean(pred)), "cost_mean": float(np.mean(costs)),
                                         "ev": float(np.mean(pred)-np.mean(costs))}
    kstar = {}
    for fam in fitted:
        profitable = [k for k, v in train_scores[fam].items() if v["ev"] > 0]
        kstar[fam] = max(profitable) if profitable else None

    metrics, tests = [], []
    for k, bundles in test_bundles.items():
        if not bundles:
            continue
        y = np.array([int(np.prod(b["y"])) for b in bundles], float)
        dates = np.array([b["date"] for b in bundles], object)
        games = np.array([b["anchor_gid"] for b in bundles], object)
        p_ind = np.array([block_score(b, {}, "independence", seed=seed+i) for i, b in enumerate(bundles)])
        predictions = {"independence": p_ind}
        for fam, par in fitted.items():
            predictions[fam] = np.array([block_score(b, par, fam, params["nu_within_game"], seed=seed+1000+i)
                                         for i, b in enumerate(bundles)])
        cost_taker = np.array([exact_cost(b["ask"], .07) for b in bundles])
        cost_maker = np.array([exact_cost(b["ask"], .0175) for b in bundles])
        fee_roi = {}
        for fee_name, cost in (("taker", cost_taker), ("maker", cost_maker)):
            date_roi = cluster_boot_ratio(y, cost, dates, seed+31+(0 if fee_name == "taker" else 2))
            game_roi = cluster_boot_ratio(y, cost, games, seed+32+(0 if fee_name == "taker" else 2))
            fee_roi[fee_name] = {"date": date_roi, "anchor_game": game_roi}
            p_date = date_roi["p_roi_le0"]
            p_game = game_roi["p_roi_le0"]
            tests.append({"fold": fold, "pool": pool, "k": k,
                          "model": "realized_bundle_roi", "metric": "roi_"+fee_name,
                          "estimate": date_roi["roi"], "ci95_date": date_roi["ci95"],
                          "ci95_anchor_game": game_roi["ci95"], "p_date": p_date,
                          "p_anchor_game": p_game,
                          "p_adjust_input": max(p_date or 1.0, p_game or 1.0)})
        rec = {"fold": fold, "pool": pool, "k": k, "n_bundles": len(bundles),
               "n_dates": len(np.unique(dates)), "n_anchor_games": len(np.unique(games)),
               "observed_all_hit": float(y.mean()), "independence": {
                   "mean_pred": float(p_ind.mean()), "brier": float(np.mean((p_ind-y)**2)),
                   "log_score": float(np.mean(-y*np.log(np.clip(p_ind,1e-12,1))-(1-y)*np.log(np.clip(1-p_ind,1e-12,1)))),
                   "calibration_ratio": float(p_ind.mean()/max(y.mean(),1e-12))},
               "fee_adjusted_roi": fee_roi}
        for fam in fitted:
            p = predictions[fam]
            db = (p-y)**2-(p_ind-y)**2
            dl = (-y*np.log(np.clip(p,1e-12,1))-(1-y)*np.log(np.clip(1-p,1e-12,1))) - (-y*np.log(np.clip(p_ind,1e-12,1))-(1-y)*np.log(np.clip(1-p_ind,1e-12,1)))
            date_b, game_b = cluster_boot(db, dates, seed+11), cluster_boot(db, games, seed+12)
            date_l, game_l = cluster_boot(dl, dates, seed+13), cluster_boot(dl, games, seed+14)
            model_rec = {"mean_pred": float(p.mean()), "brier": float(np.mean((p-y)**2)),
                         "log_score": float(np.mean(-y*np.log(np.clip(p,1e-12,1))-(1-y)*np.log(np.clip(1-p,1e-12,1)))),
                         "calibration_ratio": float(p.mean()/max(y.mean(),1e-12)),
                         "delta_brier_vs_independence": float(db.mean()),
                         "delta_log_score_vs_independence": float(dl.mean()),
                         "delta_brier_ci_date": date_b, "delta_brier_ci_game": game_b,
                         "delta_log_ci_date": date_l, "delta_log_ci_game": game_l,
                         "roi_taker": float(np.sum(y-cost_taker)/np.sum(cost_taker)),
                         "roi_maker": float(np.sum(y-cost_maker)/np.sum(cost_maker))}
            rec[fam] = model_rec
            for metric, delta, dboot, gboot in [("brier", db, date_b, game_b), ("log_score", dl, date_l, game_l)]:
                pdv = dboot["p_two_sided"]
                pgv = gboot["p_two_sided"]
                tests.append({"fold": fold, "pool": pool, "k": k, "model": fam,
                              "metric": metric, "estimate": float(delta.mean()),
                              "ci95_date": dboot["ci95"], "ci95_anchor_game": gboot["ci95"],
                              "p_date": pdv, "p_anchor_game": pgv,
                              "p_adjust_input": max(pdv or 1.0, pgv or 1.0)})
        metrics.append(rec)
    fits = {"dependence_fit": params, "exchangeable_gaussian_rho": rho_ex,
            "exchangeable_clayton_theta": theta_ex, "train_pair_count": len(train_pairs),
            "train_pair_types": train_pairs.type.value_counts().to_dict(),
            "train_ticket_ev_and_kstar": {"by_model": train_scores, "kstar": kstar}}
    # Profitability at each model's train-selected K*, held out without re-selection.
    selected_roi = {}
    for fam, chosen_k in kstar.items():
        candidates = [m for m in metrics if m["k"] == chosen_k] if chosen_k is not None else []
        if candidates:
            selected_roi[fam] = {"kstar": chosen_k,
                                 "roi_taker": candidates[0][fam]["roi_taker"],
                                 "roi_maker": candidates[0][fam]["roi_maker"],
                                 "n_bundles": candidates[0]["n_bundles"]}
        else:
            selected_roi[fam] = {"kstar": None, "roi_taker": None, "roi_maker": None, "n_bundles": 0}
    return metrics, tests, {"fit": fits, "selected_kstar_oos_roi": selected_roi,
                            "n_train_pool_legs": len(train), "n_test_pool_legs": len(test),
                            "marginal_ece_10bin": ece10(test.p_cal.to_numpy(float), test.hit.to_numpy(float)) if len(test) else None,
                            "n_test_dates": int(test.date.nunique()), "n_test_games": int(test.gid.nunique())}


def render_report(result):
    lines = ["# FBQ-221 — Calibrated-marginal nested block copula for NBA lock parlays", "",
             f"Generated: {result['generated_at']}. Verdict: **{result['verdict']}**.", "",
             "## Design and data", "",
             "- Derived parquet only: `fs_parlay_legs.parquet` for outcomes/prices/FBQ-188 features, `fs_nba_base.parquet` for team mapping. No SQLite was opened.",
             "- F1 train 2023-24 → test 2024-25; F2 train 2023-24..2024-25 → test 2025-26. Zero `gid` overlap asserted. Nov 28-29 excluded.",
             "- Prior-fit calibrated marginals: FBQ-188 V6 CatBoost recipe, fit on each training fold only and evaluated OOS; evaluation is NBA only so team/player/game blocks are observed.",
             "- P85/P90/P95 denote thresholds on OOS `p_cal`; K grid = 2,4,8,12,16,25. Three sampled bundles per eligible NBA date and K.",
             "- Correlation candidates: independence; exchangeable Gaussian; exchangeable miss-side Clayton; nested Gaussian random effects; nested Student-t with finite nu selected by within-game pair likelihood.",
             "- NBA team labels are joined from `fs_nba_base.parquet` on game/date/season/player. Any unmatched team pair is categorized as same-game-other-team; observed team-map rate is shown in JSON.",
             "- Dependence training uses fitted-model predictions on the training fold, which are in-sample; test marginals/bundles are OOS. This limits the strictness of dependence-fit calibration, especially F1.",
             "- F3 was not evaluated: the available 2026-27 real-ask records do not have a verified mapping from stored scores/features to FBQ-188 V6 p_cal. `corr_legs.parquet` scores are not silently treated as calibrated prior-fit outputs.", "",
             "## OOS marginal check", "",
             "| Fold | Pool | n | p mean | Hit rate | 10-bin ECE |", "|---|---:|---:|---:|---:|---:|"]
    for fold, f in result["fold_checks"].items():
        for pool, m in f["calibration"].items():
            lines.append(f"| {fold} | {pool} | {m['n']} | {m['mean_p']:.5f} | {m['hit_rate']:.5f} | {m['ece_10bin']:.5f} |" if m["n"] else f"| {fold} | {pool} | 0 | — | — | — |")
    lines += ["", "## Joint all-hit scores", "",
              "Negative delta Brier/log score favors the dependence model. CIs use 1,000 paired cluster-bootstrap replicates by date and anchor game; multiplicity uses the larger of date/game two-sided p-values across every model × metric × fold × pool × K cell.", "",
              "| Fold | Pool | K | n | Model | Pred / realized | Brier | Δ Brier | Date CI | Game CI | Log score | Δ log | Date CI | Game CI | BH q | Holm p |", "|---|---|---:|---:|---|---:|---:|---:|---|---|---:|---:|---|---|---:|---:|"]
    qmap = {(x["fold"],x["pool"],x["k"],x["model"],x["metric"]):x for x in result["hypothesis_tests"]}
    for r in result["metrics"]:
        for fam in MODELS:
            m = r[fam]
            qb = qmap[(r["fold"],r["pool"],r["k"],fam,"brier")]
            ql = qmap[(r["fold"],r["pool"],r["k"],fam,"log_score")]
            fmt = lambda x: "—" if x is None else f"{x:.4f}"
            ci = lambda x: "—" if x is None or x[0] is None else f"[{x[0]:.4f}, {x[1]:.4f}]"
            lines.append(f"| {r['fold']} | {r['pool']} | {r['k']} | {r['n_bundles']} | {fam} | {m['mean_pred']:.5f}/{r['observed_all_hit']:.5f} | {m['brier']:.5f} | {m['delta_brier_vs_independence']:+.5f} | {ci(m['delta_brier_ci_date']['ci95'])} | {ci(m['delta_brier_ci_game']['ci95'])} | {m['log_score']:.5f} | {m['delta_log_score_vs_independence']:+.5f} | {ci(m['delta_log_ci_date']['ci95'])} | {ci(m['delta_log_ci_game']['ci95'])} | {qb['q_bh']:.4f} | {ql['p_holm']:.4f} |")
    lines += ["", "## Train-selected K* and proxy ROI", "",
              "K* is selected within training data as the largest evaluated K with positive modeled all-hit probability minus product of ask-plus-exact-taker-fee cost. ROI is then computed on held-out sampled bundles using actual all-hit outcomes and the exact leg fee before multiplying prices. These are historical book/consensus price proxies, not executable combo asks.", "",
              "| Fold | Pool | Model | K* | OOS n | Taker ROI | Maker ROI |", "|---|---|---|---:|---:|---:|---:|"]
    for fold, pools in result["fold_results"].items():
        for pool, o in pools.items():
            for fam, x in o["selected_kstar_oos_roi"].items():
                taker = "—" if x["roi_taker"] is None else f"{x['roi_taker']:.3%}"
                maker = "—" if x["roi_maker"] is None else f"{x['roi_maker']:.3%}"
                lines.append(f"| {fold} | {pool} | {fam} | {x['kstar'] if x['kstar'] is not None else 'none'} | {x['n_bundles']} | {taker} | {maker} |")
    lines += ["", "### Fee-adjusted OOS ROI at every tested K", "",
              "ROI is outcome-based on the sampled test bundles; it is the same across dependence models because the bundle selection and ask costs are held fixed. Taker/maker fees are calculated per leg using the exact cent-ceiling formula before multiplying effective leg prices. CIs cluster by date and anchor game; BH/Holm cover both fee modes across every fold/pool/K.", "",
              "| Fold | Pool | K | n | Taker ROI | Taker date CI | Taker game CI | Maker ROI | Maker date CI | Maker game CI | Taker q / Holm | Maker q / Holm |",
              "|---|---|---:|---:|---:|---|---|---:|---|---|---:|---:|"]
    for r in result["metrics"]:
        roi = r["fee_adjusted_roi"]
        q_t = qmap[(r["fold"],r["pool"],r["k"],"realized_bundle_roi","roi_taker")]
        q_m = qmap[(r["fold"],r["pool"],r["k"],"realized_bundle_roi","roi_maker")]
        fmt_ci = lambda x: "—" if x is None or x[0] is None else f"[{x[0]:.2%}, {x[1]:.2%}]"
        dt, gm = roi["taker"]["date"], roi["taker"]["anchor_game"]
        dm, mm = roi["maker"]["date"], roi["maker"]["anchor_game"]
        lines.append(f"| {r['fold']} | {r['pool']} | {r['k']} | {r['n_bundles']} | {dt['roi']:.2%} | {fmt_ci(dt['ci95'])} | {fmt_ci(gm['ci95'])} | {dm['roi']:.2%} | {fmt_ci(dm['ci95'])} | {fmt_ci(mm['ci95'])} | {q_t['q_bh']:.3f}/{q_t['p_holm']:.3f} | {q_m['q_bh']:.3f}/{q_m['p_holm']:.3f} |")
    lines += ["", "## Corrections, verdict, and limitations", "",
              f"- {result['multiplicity']['n_tests']} hypothesis cells corrected globally: BH q≤0.05 = {result['multiplicity']['bh_significant']}; Holm p≤0.05 = {result['multiplicity']['holm_significant']}.",
              f"- Improvement gate: {result['gate']['deployable_fix']}; ROI EDGE gate: {result['gate']['edge']}.",
              "- Bootstrap unit for game intervals is the first leg's anchor `gid` in each multi-game bundle; date intervals cluster all bundles on a date. The two intervals are reported separately.",
              "- Frozen evaluator and blind recompute are not applicable to these sampled composite all-hit events: those tools evaluate individual contract prediction rows, while this experiment scores synthetic multi-leg bundle events without executable combo prices. No raw prediction dump was written.",
              "- No deployable conclusion is made where marginal tail ECE is ≥0.005 or either fold is missing.", "",
              "## Artifacts", "",
              "`fbq221_calibrated_nested_block_copula.py`, `.json`, `.md`.", ""]
    return "\n".join(lines)


def main():
    d, source_meta = load_panel()
    scored, fold_checks = train_calibrated_models(d)
    fold_results, metrics_all, tests_all = {}, [], []
    for fold, s in scored.items():
        fold_results[fold] = {}
        for pi, (pool, threshold) in enumerate(POOL_GRID.items()):
            metrics, tests, details = eval_fold_pool(fold, pool, threshold,
                                                     s["train"], s["test"],
                                                     SEED + (0 if fold == "F1" else 10000) + pi*100)
            fold_results[fold][pool] = details
            metrics_all.extend(metrics)
            tests_all.extend(tests)
    adjust_tests(tests_all)
    valid_ece = all(fold_checks[f]["calibration"][p]["ece_10bin"] is not None and
                    fold_checks[f]["calibration"][p]["ece_10bin"] < .005
                    for f in fold_checks for p in POOL_GRID)
    improved = []
    for fam in MODELS:
        passes = True
        for fold in FOLDS:
            for pool in POOL_GRID:
                for metric in ("brier", "log_score"):
                    cells = [x for x in tests_all if x["fold"] == fold and x["pool"] == pool and x["model"] == fam and x["metric"] == metric]
                    # The gate requires every tested K cell to improve with both clustered CIs below zero.
                    passes &= bool(cells) and all(x["estimate"] < 0 and x["ci95_date"][1] is not None and
                                                   x["ci95_date"][1] < 0 and x["ci95_anchor_game"][1] is not None and
                                                   x["ci95_anchor_game"][1] < 0 and x["q_bh"] <= .05 for x in cells)
        if passes:
            improved.append(fam)
    roi_edge = False
    for fold, pools in fold_results.items():
        for pool, info in pools.items():
            for fam, r in info["selected_kstar_oos_roi"].items():
                roi_edge |= r["roi_taker"] is not None and r["roi_taker"] > 0
    bh_n = sum(x["q_bh"] <= .05 for x in tests_all)
    holm_n = sum(x["p_holm"] <= .05 for x in tests_all)
    roi_tests = sum(x["metric"] in ("roi_taker", "roi_maker") for x in tests_all)
    result = {"study_id": "FBQ-221", "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
              "data": source_meta, "fold_checks": fold_checks, "fold_results": fold_results,
              "metrics": metrics_all, "hypothesis_tests": tests_all,
              "multiplicity": {"method": "global BH and Holm; input p=max(date-cluster, anchor-game-cluster)",
                               "n_tests": len(tests_all), "score_tests": len(tests_all)-roi_tests,
                               "roi_tests": roi_tests, "bh_significant": bh_n, "holm_significant": holm_n,
                               "B": B_BOOT},
              "gate": {"marginal_ece_all_pools_below_0_005": valid_ece,
                       "deployable_fix": bool(valid_ece and improved), "passing_models": improved,
                       "edge": bool(roi_edge)},
              "verdict": "DEPLOYABLE FIX" if valid_ece and improved else ("EDGE" if roi_edge else "NO EDGE"),
              "f3": {"status": "not_evaluated", "reason": "no verified mapping from corr_legs/fs_parlay_forward_legs stored score and features to FBQ-188 V6 p_cal"},
              "evaluator": {"frozen_evaluator": "not_applicable: synthetic composite all-hit bundle events, no executable combo contract price", "blind_recompute": "not_applicable: no canonical individual-contract prediction file"},
              "fee_rule": {"taker": "ceil(0.07*p*(1-p)*100)/100", "maker": "ceil(0.0175*p*(1-p)*100)/100"}}
    OUT_JSON.write_text(json.dumps(as_jsonable(result), indent=2, allow_nan=False) + "\n")
    OUT_MD.write_text(render_report(result))
    print(json.dumps({"study_id": result["study_id"], "verdict": result["verdict"],
                      "multiplicity": result["multiplicity"], "artifacts": [OUT_JSON.name, OUT_MD.name]}, indent=2))


if __name__ == "__main__":
    main()
