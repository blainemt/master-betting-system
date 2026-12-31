"""FBQ-1008: NHL ZIP/ZINB vs Poisson/NB2 walk-forward study.
Reads panel.parquet, legs_fs.parquet, legs_kalshi.parquet from AGENT37_INPUT_DIR (or local work dir).
Writes compact metrics JSON and (only for priced legs) predictions to output dir.
"""
import os, json, math, time
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import gammaln, digamma, expit, gammainc
from scipy.stats import nbinom

IN_DIR = os.environ.get("AGENT37_INPUT_DIR", os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.environ.get("AGENT37_OUTPUT_DIR", IN_DIR)

RNG = np.random.default_rng(20261230)
START = time.time()

FEATS_COUNT = [
    "toi_mean10", "shifts_mean10", "ppg_mean10", "sog_mean10", "pts_mean10",
    "assists_mean10", "goals_mean10", "zero_sog_rate10", "zero_pts_rate10",
    "blocked_mean10", "hits_mean10", "pim_mean10", "giveaways_mean10", "takeaways_mean10",
    "faceoff_pct10", "pp_usage_per_toi10", "rest_days", "b2b", "is_home", "pos_D", "pos_C",
    "team_xgf10", "team_hd_for10", "team_goals_for10", "team_sog_for10",
    "opp_xga10", "opp_hd_against10", "opp_sog_against10", "opp_goals_against10",
    "opp_goalie_savepct10",
]
FEATS_GATE = [
    "toi_mean10", "shifts_mean10", "ppg_mean10", "pp_usage_per_toi10",
    "zero_sog_rate10", "zero_pts_rate10", "sog_mean10", "pts_mean10",
    "gp_prior_clip", "pos_D", "pos_C", "is_home",
]
# candidate discovery variables (>=5 extra candidate vars from local PBP/moneypuck)
CANDIDATES = [
    "blocked_mean10", "hits_mean10", "pim_mean10", "giveaways_mean10", "takeaways_mean10",
    "faceoff_pct10", "rest_days", "b2b", "is_home", "pp_usage_per_toi10",
    "zero_sog_rate10", "zero_pts_rate10", "team_hd_for10", "team_sog_for10",
    "opp_hd_against10", "opp_goals_against10", "opp_goalie_savepct10",
]


def _find(name):
    cands = [os.path.join(IN_DIR, name), os.path.join(IN_DIR, "agent_input", name),
             os.path.join(IN_DIR, "fbq1008_work", name), name]
    for c in cands:
        if os.path.exists(c):
            return c
    import glob
    hits = glob.glob(os.path.join(IN_DIR, "**", name), recursive=True)
    if hits:
        return hits[0]
    raise FileNotFoundError(name + " not found under " + IN_DIR)


def load():
    panel = pd.read_parquet(_find("panel.parquet"))
    fs = pd.read_parquet(_find("legs_fs.parquet"))
    ks = pd.read_parquet(_find("legs_kalshi.parquet"))
    panel["gp_prior_clip"] = panel["gp_prior"].clip(0, 20).astype(float)
    fs["gp_prior_clip"] = fs["gp_prior"].clip(0, 20).astype(float)
    ks["gp_prior_clip"] = ks["gp_prior"].clip(0, 20).astype(float)
    return panel, fs, ks


def prep_matrix(df, cols, med=None, mean=None, std=None):
    X = df[cols].apply(pd.to_numeric, errors="coerce").astype(float)
    if med is None:
        med = X.median()
        mean = X.mean()
        std = X.std().replace(0, 1.0)
    X = X.fillna(med)
    Xs = ((X - mean) / std).values
    return Xs, med, mean, std


class Model:
    def __init__(self, kind, p_c, p_g, c_idx, g_idx, c_med, c_mean, c_std, g_med, g_mean, g_std):
        self.kind = kind
        self.p_c = p_c; self.p_g = p_g
        self.c_idx = c_idx; self.g_idx = g_idx
        self.c_med = c_med; self.c_mean = c_mean; self.c_std = c_std
        self.g_med = g_med; self.g_mean = g_mean; self.g_std = g_std
        self.theta = None
        self.converged = False
        self.nll = None
        self.message = ""
        self.c_names = None
        self.g_names = None

    def _split(self, df):
        Xc = df[self.c_names].apply(pd.to_numeric, errors="coerce").fillna(self.c_med)
        Xc = ((Xc - self.c_mean) / self.c_std).values
        Xc = np.column_stack([np.ones(len(Xc)), Xc])
        if self.kind in ("poisson", "nb2"):
            Xg = np.zeros((len(df), 0))
        else:
            Xg = df[self.g_names].apply(pd.to_numeric, errors="coerce").fillna(self.g_med)
            Xg = ((Xg - self.g_mean) / self.g_std).values
            Xg = np.column_stack([np.ones(len(Xg)), Xg])
        return Xc, Xg

    def fit(self, df, y):
        self.c_names = self.c_idx; self.g_names = self.g_idx
        Xc, Xg = self._split(df)
        y = np.asarray(y, dtype=float)
        has_zero_gate = self.kind in ("zip", "zinb")
        has_alpha = self.kind in ("nb2", "zinb")
        pc = Xc.shape[1]; pg = Xg.shape[1]

        def unpack(theta):
            b = theta[:pc]
            off = pc
            if has_zero_gate:
                g = theta[off:off + pg]; off += pg
            else:
                g = None
            la = theta[off] if has_alpha else None
            return b, g, la

        def nll_grad(theta):
            b, g, la = unpack(theta)
            eta = np.clip(Xc @ b, -8, 8)
            mu = np.exp(eta)
            n = len(y)
            if has_alpha:
                alpha = math.exp(np.clip(la, -5, 3))
                r = 1.0 / alpha
            if not has_zero_gate:
                if self.kind == "poisson":
                    nll = np.mean(mu - y * eta)
                    d_eta = (mu - y) / n
                    gb = Xc.T @ d_eta + 1e-4 * b
                    return float(nll), np.concatenate([gb])
                else:
                    # NB2
                    nll_i = (r + y) * np.log(r + mu) - y * eta
                    # constants omitted (independent of params except r via gammaln)
                    nll = np.mean(-(gammaln(y + r) - gammaln(r)) + nll_i - r * math.log(r) + 0.5 * 1e-4 * np.sum(b * b))
                    d_eta = (mu * (r + y) / (r + mu) - y) / n
                    # d nll / d r
                    d_r = (-digamma(y + r) + digamma(r) + np.log((r + mu) / r)
                           - mu / (r + mu) + y / (r + mu)) / n
                    d_la = float(np.sum(d_r) * (-r))
                    gb = Xc.T @ d_eta + 1e-4 * b
                    return float(nll), np.concatenate([gb, [d_la]])
            else:
                pi = expit(np.clip(Xg @ g, -30, 30))
                if self.kind == "zip":
                    p0 = np.exp(-mu)
                    nll_nb = mu - y * eta
                    d_eta_pos = mu - y
                else:
                    alpha = math.exp(np.clip(la, -5, 3))
                    r = 1.0 / alpha
                    p0 = np.exp(-r * np.log1p(alpha * mu))
                    nll_nb = -(gammaln(y + r) - gammaln(r)) + (r + y) * np.log(r + mu) - y * eta - r * math.log(r)
                    d_eta_pos = mu * (r + y) / (r + mu) - y
                zero = (y == 0)
                # y>0
                nll_pos = -np.log(1 - pi + 1e-300) + nll_nb
                # y==0: P = pi + (1-pi)*p0
                P0 = pi + (1 - pi) * p0
                nll_zero = -np.log(P0 + 1e-300)
                nll_i = np.where(zero, nll_zero, nll_pos)
                reg = 0.5 * 1e-4 * np.sum(b * b) + 0.5 * 1e-4 * np.sum(g * g)
                nll = np.mean(nll_i) + reg
                d_g = np.empty(n)
                d_g = np.where(zero,
                               -(1 / (P0 + 1e-300)) * (1 - p0) * pi * (1 - pi),
                               pi)
                d_eta = np.where(zero,
                                 -(1 / (P0 + 1e-300)) * (1 - pi) * (-p0 * mu) if self.kind == "zip"
                                 else -(1 / (P0 + 1e-300)) * (1 - pi) * (-p0 * r * mu / (r + mu)),
                                 d_eta_pos)
                gb = Xc.T @ (d_eta / n) + 1e-4 * b
                gg = Xg.T @ (d_g / n) + 1e-4 * g
                out = [gb, gg]
                if has_alpha:
                    d_la_pos = (-r * (-digamma(y + r) + digamma(r) + np.log((r + mu) / r)
                                      - mu / (r + mu) + y / (r + mu)))
                    d_la_zero = -(1 / (P0 + 1e-300)) * (1 - pi) * (
                        p0 * r * (np.log1p(mu / r) - mu / (r + mu)))
                    d_la = np.where(zero, d_la_zero, d_la_pos)
                    out.append(np.array([np.sum(d_la) / n]))
                return float(nll), np.concatenate(out)

        if self.kind in ("poisson", "nb2"):
            theta0 = np.zeros(pc)
        else:
            theta0 = np.zeros(pc + pg)
        theta0[0] = math.log(max(np.mean(y), 0.05) + 0.05)
        if has_zero_gate:
            theta0[pc] = -1.0
        if has_alpha:
            theta0 = np.concatenate([theta0, [0.0]])
        bounds = [(None, None)] * len(theta0)
        if has_alpha:
            bounds[-1] = (-5.0, 3.0)
        res = minimize(nll_grad, theta0, jac=True, method="L-BFGS-B", bounds=bounds,
                       options={"maxiter": 300, "ftol": 1e-8, "gtol": 1e-4})
        self.theta = res.x
        b, g, la = unpack(res.x)
        self.b = b
        if has_zero_gate:
            self.g = g
        self.log_alpha = float(la) if has_alpha else None
        self.alpha = float(math.exp(np.clip(self.log_alpha, -5, 3))) if has_alpha else 0.0
        self.converged = bool(res.success)
        self.message = str(res.message)
        self.nll = float(res.fun)
        return self

    def predict_components(self, df):
        Xc, Xg = self._split(df)
        eta = np.clip(Xc @ self.b, -8, 8)
        mu = np.exp(eta)
        if self.kind in ("poisson", "nb2"):
            pi = np.zeros(len(df))
        else:
            pi = expit(np.clip(Xg @ self.g, -30, 30))
        return mu, pi

    def p_over(self, df, line):
        mu, pi = self.predict_components(df)
        k = np.floor(np.asarray(line, dtype=float)).astype(int)
        if self.kind == "poisson":
            return gammainc(k + 1, mu)
        if self.kind == "nb2":
            r = 1.0 / self.alpha
            p = r / (r + mu)
            return nbinom.sf(k, r, p)
        if self.kind == "zip":
            return (1 - pi) * gammainc(k + 1, mu)
        # zinb
        r = 1.0 / self.alpha
        p = r / (r + mu)
        return (1 - pi) * nbinom.sf(k, r, p)


def fit_variant(kind, df, y, cols_c, cols_g, use_gate):
    c_names = cols_c if use_gate else cols_c
    g_names = cols_g if use_gate else []
    m = Model(kind, len(cols_c), len(g_names), cols_c, g_names, None, None, None, None, None, None)
    Xc = df[cols_c]
    m.c_med = Xc.apply(pd.to_numeric, errors="coerce").median()
    m.c_mean = Xc.apply(pd.to_numeric, errors="coerce").fillna(m.c_med).mean()
    m.c_std = Xc.apply(pd.to_numeric, errors="coerce").fillna(m.c_med).std().replace(0, 1.0)
    if use_gate:
        Xg = df[cols_g]
        m.g_med = Xg.apply(pd.to_numeric, errors="coerce").median()
        m.g_mean = Xg.apply(pd.to_numeric, errors="coerce").fillna(m.g_med).mean()
        m.g_std = Xg.apply(pd.to_numeric, errors="coerce").fillna(m.g_med).std().replace(0, 1.0)
    m.fit(df, y)
    return m


def eval_events(df, p_over, outcome, p_mkt, ask, fair):
    eps = 1e-6
    p = np.clip(p_over, eps, 1 - eps)
    pm = np.clip(p_mkt, eps, 1 - eps)
    y = outcome.astype(float)
    brier = (p - y) ** 2
    ll = -(y * np.log(p) + (1 - y) * np.log(1 - p))
    llm = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    bm = (pm - y) ** 2
    return {
        "n": int(len(df)),
        "brier": float(np.mean(brier)),
        "brier_market": float(np.mean(bm)),
        "d_brier": float(np.mean(brier - bm)),
        "logloss": float(np.mean(ll)),
        "logloss_market": float(np.mean(llm)),
        "d_logloss": float(np.mean(ll - llm)),
        "brier_arr": brier - bm,
        "ll_arr": ll - llm,
    }


def paired_p(diff):
    # normal-approx paired t-test on per-event differences
    n = len(diff)
    if n < 2:
        return 1.0
    sd = float(np.std(diff, ddof=1))
    if sd == 0:
        return 1.0
    t = float(np.mean(diff) / (sd / math.sqrt(n)))
    from scipy.stats import norm
    return float(2 * norm.sf(abs(t)))


def cluster_boot_ci(frame, value_col, cluster_col, n_boot=1000):
    vals = frame[value_col].values.astype(float)
    cl = frame[cluster_col].astype(str).values
    _, inv = np.unique(cl, return_inverse=True)
    K = int(inv.max()) + 1
    sums = np.bincount(inv, weights=vals, minlength=K)
    cnts = np.bincount(inv, minlength=K).astype(float)
    picks = RNG.integers(0, K, size=(n_boot, K))
    num = sums[picks].sum(axis=1)
    den = cnts[picks].sum(axis=1)
    out = num / den
    return [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))]


def roi_for_contracts(rows, p_over):
    """rows: contract-level priced legs (each has side YES/NO, ask, outcome_side, line)."""
    # outcome_side: 1 if side wins
    p_side = np.where(rows["side"].str.upper() == "YES", p_over, 1 - p_over)
    ask = rows["ask"].astype(float).values
    fee = np.ceil(0.07 * ask * (1 - ask) * 100 - 1e-9) / 100.0
    cost = ask + fee
    edge = p_side - cost
    take = edge > 0.02
    out = rows[["game_id", "date", "fold", "market", "line", "side"]].copy()
    out["take"] = take
    out["p_model"] = p_side
    out["ask"] = ask
    out["fee"] = fee
    out["cost"] = cost
    out["win"] = rows["win"].values
    sel = out[take].copy()
    if len(sel) == 0:
        return sel, {"n_bets": 0, "roi": None, "n_dates": 0, "n_games": 0}
    # dedupe: at most one contract per leg per side is already unique; avoid both sides same market?
    sel["profit"] = np.where(sel["win"] == 1, 1.0 - sel["cost"], -sel["cost"])
    roi = float(sel["profit"].sum() / sel["cost"].sum())
    summ = {
        "n_bets": int(len(sel)),
        "roi": roi,
        "n_dates": int(sel["date"].nunique()),
        "n_games": int(sel["game_id"].nunique()),
        "mean_cost": float(sel["cost"].mean()),
        "win_rate": float(sel["win"].mean()),
    }
    return sel, summ


def bootstrap_roi(sel, cluster_col, n_boot=1000):
    if len(sel) == 0:
        return None
    cl = sel[cluster_col].astype(str).values
    _, inv = np.unique(cl, return_inverse=True)
    K = int(inv.max()) + 1
    prof = sel["profit"].values.astype(float)
    cost = sel["cost"].values.astype(float)
    sums_p = np.bincount(inv, weights=prof, minlength=K)
    sums_c = np.bincount(inv, weights=cost, minlength=K)
    picks = RNG.integers(0, K, size=(n_boot, K))
    num = sums_p[picks].sum(axis=1)
    den = sums_c[picks].sum(axis=1)
    vals = num[den > 0] / den[den > 0]
    if not len(vals):
        return None
    return [float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))]


def placebo_roi(sel, all_contracts, n_boot=2000):
    """Price/date-matched random selection of same n bets from same population."""
    if len(sel) == 0:
        return None
    n = len(sel)
    pool = all_contracts
    # stratify by 5c ask bins and date
    pool_bin = (pool["ask"].astype(float) * 20).round().astype(int)
    sel_bin = (sel["ask"].astype(float) * 20).round().astype(int)
    bins = sel_bin.value_counts().to_dict()
    prof = np.where(pool["win"].values == 1, 1.0 - pool["cost"].values, -pool["cost"].values)
    cost = pool["cost"].values
    sel_days = sel["date"].value_counts(normalize=True)
    tot_p = np.zeros(n_boot); tot_c = np.zeros(n_boot)
    for b, cnt in bins.items():
        cand = np.where(pool_bin.values == b)[0]
        if len(cand) == 0:
            continue
        w = pool.iloc[cand]["date"].map(sel_days).fillna(0.0).values
        if w.sum() <= 0:
            w = np.ones(len(cand))
        w = w / w.sum()
        pick = RNG.choice(cand, size=(n_boot, cnt), replace=True, p=w)
        tot_p += prof[pick].sum(axis=1)
        tot_c += cost[pick].sum(axis=1)
    ok = tot_c > 0
    rois = tot_p[ok] / tot_c[ok]
    rois = rois[:n_boot]
    actual = float(sel["profit"].sum() / sel["cost"].sum())
    return {
        "n_boot": int(len(rois)),
        "placebo_roi_mean": float(rois.mean()) if len(rois) else None,
        "placebo_roi_sd": float(rois.std()) if len(rois) else None,
        "p_placebo_ge": float((rois >= actual).mean()) if len(rois) else None,
    }


def per_contract_prices(legs, market, fold, stat, p_over, fair_available=True, kalshi=False):
    """Build contract-level rows with win indicator and real ask."""
    d = legs.copy().reset_index(drop=True)
    p_side = np.where(d["side"].str.upper() == "YES", p_over, 1 - p_over)
    win = np.where(d["side"].str.upper() == "YES", d["over"], 1 - d["over"]).astype(float)
    if "result" in d.columns and kalshi:
        win = np.where(d["result"] == "yes", 1.0, 0.0)
        win = np.where(d["side"].str.upper() == "YES", win, 1 - win)
    out = pd.DataFrame({
        "game_id": d["game_id"].values,
        "date": d["game_date"].values,
        "fold": fold,
        "market": market,
        "line": d["line"].values,
        "side": d["side"].values,
        "ask": d["ask"].astype(float).values,
        "fair": d["fair"].astype(float).values if "fair" in d.columns else d["mid"].astype(float).values,
        "over": d["over"].values,
        "win": win,
        "p_side": p_side,
    })
    return out


def main():
    panel, fs, ks = load()
    print("loaded", len(panel), len(fs), len(ks), flush=True)
    EXCL_FIT = {"2026-11-28", "2026-11-29"}
    EXCL_ALL = {"2026-11-28", "2026-11-29", "2026-12-28", "2026-12-29"}

    panel = panel[(panel["is_holdout"] == 0) & (~panel["game_date"].isin(EXCL_ALL))].copy()
    panel = panel[panel["gp_prior"] >= 3].copy()
    panel = panel[panel["game_date"] < "2026-12-28"].copy()

    # fs legs: map season label -> panel season int
    _d = pd.to_datetime(fs["date"])
    _sy = _d.dt.year - (_d.dt.month < 7).astype(int)
    fs["fold_season_int"] = _sy + 1
    fs = fs[fs["gp_prior"] >= 3].copy()
    fs = fs[~fs["date"].isin(EXCL_ALL)].copy()
    ks["fold_season_int"] = 2027
    ks = ks[ks["gp_prior"] >= 3].copy()
    ks = ks[ks["game_date"].notna()].copy()
    ks["spread"] = (ks["yes_ask"] - ks["yes_bid"]).abs()
    ks = ks[(ks["result"].isin(["yes", "no"])) & (ks["y"].notna()) & (ks["spread"] <= 0.05)].copy()

    models = [("poisson", False, False), ("nb2", True, False), ("zip", False, True), ("zinb", True, True)]
    results = {"study": "FBQ-1008", "folds": {}, "tests": [], "candidate_tests": [],
               "discovery_candidates": CANDIDATES, "runs": [], "roi": {}, "pred_rows": []}
    pvals = []  # (label, p)

    stats = {"points": "y_pts", "sog": "y_sog"}
    fold_specs = [
        ("F1_2024-25", 2025, [2022, 2023, 2024]),
        ("F2_2025-26", 2026, [2022, 2023, 2024, 2025]),
        ("F3_2026-27", 2027, [2022, 2023, 2024, 2025, 2026]),
    ]
    use_fs_folds = {"F1_2024-25", "F2_2025-26"}

    for stat_name, ycol in stats.items():
        for fold_name, test_season, train_seasons in fold_specs:
            tr = panel[panel["season"].isin(train_seasons)].copy()
            tr = tr[~tr["game_date"].isin(EXCL_FIT)].copy()
            tr["y"] = tr[ycol].astype(float)
            # priced test legs for this fold
            if fold_name in use_fs_folds:
                te = fs[fs["fold_season_int"] == test_season].copy()
                te = te[te["market"] == ("player_points" if stat_name == "points" else "player_shots_on_goal")].copy()
                te["p_mkt"] = np.where(te["side"].str.upper() == "YES", te["fair"], 1 - te["fair"])
                te["outcome"] = te["over"].astype(float)
                # contract win
                te["win"] = np.where(te["side"].str.upper() == "YES", te["over"], 1 - te["over"])
                te["et_date"] = te["date"]
                te["eval_ok"] = True
                is_kalshi = False
            elif fold_name == "F3_2026-27":
                if stat_name != "points":
                    te = None
                else:
                    te = ks.copy()
                    te["market"] = "player_points"
                    te["date"] = te["game_date"]
                    te["ask"] = te["ask"].astype(float)
                    te["p_mkt"] = te["mid"].astype(float)
                    te["outcome"] = te["over"].astype(float)
                    te["win"] = np.where(te["side"].str.upper() == "YES", (te["result"] == "yes").astype(float), (te["result"] != "yes").astype(float))
                    te["et_date"] = te["date"]
                    te["eval_ok"] = True
                    is_kalshi = True
            else:
                te = None
            if stat_name == "sog" and fold_name == "F3_2026-27":
                te = None

            fold_res = {"fold": fold_name, "stat": stat_name, "test_season": test_season,
                        "train_rows": int(len(tr)), "test_priced_legs": int(len(te)) if te is not None else 0,
                        "models": {}}
            print(f"FIT {stat_name} {fold_name} train={len(tr)} test={0 if te is None else len(te)}", flush=True)

            # fit all models
            fitted = {}
            for kind, has_alpha, has_gate in models:
                t0 = time.time()
                cols_c = FEATS_COUNT
                cols_g = FEATS_GATE
                m = fit_variant(kind, tr, tr["y"].values, cols_c, cols_g, has_gate)
                dt = time.time() - t0
                fitted[kind] = m
                rec = {"kind": kind, "stat": stat_name, "fold": fold_name, "nll": m.nll,
                       "converged": m.converged, "message": m.message, "alpha": m.alpha,
                       "fit_sec": round(dt, 2), "train_rows": int(len(tr)),
                       "intercept_count": float(m.b[0]),
                       "coef_count": {c: float(v) for c, v in zip(m.c_names, m.b[1:])}}
                if has_gate:
                    rec["intercept_gate"] = float(m.g[0])
                    rec["coef_gate"] = {c: float(v) for c, v in zip(m.g_names, m.g[1:])}
                # candidate coefficient tests (count + gate)
                if m.c_names:
                    for j, cname in enumerate(m.c_names):
                        if cname in CANDIDATES:
                            results["candidate_tests"].append({
                                "kind": kind, "stat": stat_name, "fold": fold_name,
                                "var": cname, "part": "count", "coef": float(m.b[j + 1]),
                            })
                if has_gate:
                    for j, cname in enumerate(m.g_names):
                        if cname in CANDIDATES:
                            results["candidate_tests"].append({
                                "kind": kind, "stat": stat_name, "fold": fold_name,
                                "var": cname, "part": "gate", "coef": float(m.g[j + 1]),
                            })
                results["runs"].append(rec)
                print("  ", kind, "nll", round(m.nll, 5), "conv", m.converged, "alpha", round(m.alpha, 3),
                      "sec", round(dt, 1), flush=True)

                if te is None or len(te) == 0:
                    continue
                p_over = m.p_over(te, te["line"].values)
                # event level (unique over event per player/line)
                ev = te.copy()
                ev["p_over"] = p_over
                if is_kalshi:
                    yes = ev[ev["side"].str.upper() == "YES"].copy()
                    ev_u = yes
                    ev_u["p_mkt"] = ev_u["mid"].astype(float)
                    ev_u["outcome"] = ev_u["over"].astype(float)
                else:
                    yes = ev[ev["side"].str.upper() == "YES"].copy()
                    ev_u = yes
                    ev_u["p_mkt"] = ev_u["fair"].astype(float)
                    ev_u["outcome"] = ev_u["over"].astype(float)
                met = eval_events(ev_u, ev_u["p_over"].values, ev_u["outcome"].values,
                                  ev_u["p_mkt"].values, ev_u["ask"].values, ev_u["fair"].values if "fair" in ev_u else ev_u["mid"].values)
                # cluster CIs for d_brier and d_logloss
                ev_u = ev_u.reset_index(drop=True)
                ev_u["db"] = met["brier_arr"]
                ev_u["dl"] = met["ll_arr"]
                ci_b_game = cluster_boot_ci(ev_u, "db", "game_id", 500)
                ci_b_date = cluster_boot_ci(ev_u, "db", "et_date", 500)
                ci_l_game = cluster_boot_ci(ev_u, "dl", "game_id", 500)
                ci_l_date = cluster_boot_ci(ev_u, "dl", "et_date", 500)
                p_b = paired_p(met["brier_arr"])
                p_l = paired_p(met["ll_arr"])
                # main line subset (0.5 for points, 2.5 for SOG)
                ml_line = 0.5 if stat_name == "points" else 2.5
                main = ev_u[ev_u["line"] == ml_line]
                if len(main) > 5:
                    met_main = eval_events(main, main["p_over"].values, main["outcome"].values,
                                           main["p_mkt"].values, main["ask"].values, main["fair"].values if "fair" in main else main["mid"].values)
                    main_row = {k: met_main[k] for k in ["n", "brier", "brier_market", "d_brier", "logloss", "logloss_market", "d_logloss"]}
                else:
                    main_row = None
                res_m = {k: met[k] for k in ["n", "brier", "brier_market", "d_brier", "logloss", "logloss_market", "d_logloss"]}
                res_m.update({
                    "ci_brier_game": ci_b_game, "ci_brier_date": ci_b_date,
                    "ci_ll_game": ci_l_game, "ci_ll_date": ci_l_date,
                    "p_brier": p_b, "p_logloss": p_l, "main_line": main_row,
                })
                fold_res["models"][kind] = res_m
                results["tests"].append({
                    "stat": stat_name, "fold": fold_name, "kind": kind, "metric": "brier",
                    "d": met["d_brier"], "p": p_b, "n": met["n"],
                })
                results["tests"].append({
                    "stat": stat_name, "fold": fold_name, "kind": kind, "metric": "logloss",
                    "d": met["d_logloss"], "p": p_l, "n": met["n"],
                })
                pvals.append((f"{stat_name}|{fold_name}|{kind}|brier", p_b))
                pvals.append((f"{stat_name}|{fold_name}|{kind}|logloss", p_l))

                # ROI at real prices (contract-level, both sides)
                contracts = per_contract_prices(te, stat_name, fold_name, stat_name, p_over,
                                                fair_available=True, kalshi=is_kalshi)
                # spread filter: fs proxy half-spread <=0.05 ; kalshi already filtered
                if not is_kalshi:
                    contracts = contracts[(contracts["ask"] - contracts["fair"]).abs() <= 0.05].copy()
                _ask = contracts["ask"].astype(float).values
                contracts["cost"] = _ask + np.ceil(0.07 * _ask * (1 - _ask) * 100 - 1e-9) / 100.0
                sel, summ = roi_for_contracts_p(contracts, min_edge=0.02)
                if summ["n_bets"] > 0:
                    sel = sel.reset_index(drop=True)
                    sel["profit"] = np.where(sel["win"] == 1, 1.0 - sel["cost"], -sel["cost"])
                    summ["ci_game"] = bootstrap_roi(sel, "game_id", 500)
                    summ["ci_date"] = bootstrap_roi(sel, "date", 500)
                    summ["placebo"] = placebo_roi(sel, contracts, 1000)
                    key = f"{stat_name}|{fold_name}|{kind}"
                    results["roi"][key] = summ
                    if summ["placebo"] and summ["placebo"]["p_placebo_ge"] is not None:
                        pvals.append((f"ROI|{key}", float(summ["placebo"]["p_placebo_ge"])))
                else:
                    results["roi"][f"{stat_name}|{fold_name}|{kind}"] = summ
                # save compact pred rows for this fold/model (priced legs)
                pr = pd.DataFrame({
                    "stat": stat_name, "fold": fold_name, "model": kind,
                    "market": te["market"].values,
                    "line": te["line"].values, "side": te["side"].values,
                    "p_model": p_over if False else np.where(te["side"].str.upper() == "YES", p_over, 1 - p_over),
                    "p_market": (te["fair"].astype(float).values if not is_kalshi else te["mid"].astype(float).values),
                    "ask": te["ask"].astype(float).values,
                    "outcome": te["win"].values,
                    "et_date": te["et_date"].values,
                    "game_id": te["game_id"].values,
                })
                results["pred_rows"].append(pr)

            results["folds"][f"{stat_name}|{fold_name}"] = fold_res
            # free memory
            del fitted, tr
    # multiplicity corrections over all collected p-values (main tests + ROI placebo tests)
    # candidate tests: compute sign-consistency / coefficient z unavailable; build fold sign-test p as diagnostic and include
    cand = pd.DataFrame(results["candidate_tests"])
    cand_summary = []
    if len(cand):
        for (kind, stat, var, part), g in cand.groupby(["kind", "stat", "var", "part"]):
            coefs = g["coef"].values
            # sign-consistency across folds and approximate p via sign test (two-sided binomial)
            k = int(np.sum(coefs > 0)); n = len(coefs)
            from scipy.stats import binomtest, norm
            p_sign = float(binomtest(min(k, n - k), n, 0.5, alternative="two-sided").pvalue) if n > 0 else 1.0
            cand_summary.append({"kind": kind, "stat": stat, "var": var, "part": part,
                                 "n_folds": int(n), "coefs": [float(c) for c in coefs],
                                 "mean_coef": float(np.mean(coefs)), "sign_p": p_sign})
            pvals.append((f"cand|{kind}|{stat}|{var}|{part}", p_sign))
    results["candidate_summary"] = cand_summary

    # BH and Holm on all pvals
    names = [p[0] for p in pvals]
    ps = np.array([p[1] for p in pvals], dtype=float)
    order = np.argsort(ps)
    m = len(ps)
    bh = np.empty(m); holm = np.empty(m)
    prev = 0.0
    for rank, idx in enumerate(order, start=1):
        val = ps[idx] * m / rank
        prev = min(prev, val) if rank > 1 else val
        bh[idx] = min(1.0, val) if rank == 1 else min(1.0, max(prev, val))
    # correct BH monotonic properly: compute q then enforce monotone from largest
    q = ps[order] * m / np.arange(1, m + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    bh[order] = np.minimum(1.0, q)
    for rank, idx in enumerate(order, start=1):
        holm[idx] = min(1.0, ps[idx] * (m - rank + 1))
    holm = np.minimum(1.0, np.maximum.accumulate(holm[order])[np.argsort(order)]) if False else holm
    # enforce holm monotonic
    h_sorted = np.maximum.accumulate(ps[order] * (m - np.arange(1, m + 1) + 1))
    holm[order] = np.minimum(1.0, h_sorted)
    results["multiplicity"] = {
        "n_tests": int(m),
        "bh_pass_005": [names[i] for i in range(m) if bh[i] <= 0.05],
        "holm_pass_005": [names[i] for i in range(m) if holm[i] <= 0.05],
        "min_bh": float(np.min(bh)) if m else None,
        "min_holm": float(np.min(holm)) if m else None,
        "tests": [{"name": names[i], "p": float(ps[i]), "bh_q": float(bh[i]), "holm": float(holm[i])}
                  for i in range(m)],
    }
    # compact preds: concatenate and write
    if results["pred_rows"]:
        pr = pd.concat(results["pred_rows"], ignore_index=True)
        pr.to_csv(os.path.join(OUT_DIR, "oos_predictions.csv"), index=False)
        results["n_pred_rows"] = int(len(pr))
    del results["pred_rows"]
    results["elapsed_sec"] = round(time.time() - START, 1)
    with open(os.path.join(OUT_DIR, "metrics_raw.json"), "w") as f:
        json.dump(results, f, indent=2, default=str)
    print("DONE", results["elapsed_sec"], "sec; tests", m, flush=True)


def roi_for_contracts_p(contracts, min_edge=0.02):
    """contracts has columns p_side, ask, win, game_id, date, fold, market, line, side."""
    d = contracts.copy()
    ask = d["ask"].astype(float).values
    fee = np.ceil(0.07 * ask * (1 - ask) * 100 - 1e-9) / 100.0
    cost = ask + fee
    p_side = d["p_side"].astype(float).values
    take = (p_side - cost) > min_edge
    d["cost"] = cost
    d["fee"] = fee
    d["take"] = take
    sel = d[take].copy()
    if len(sel) == 0:
        return sel, {"n_bets": 0, "roi": None, "n_dates": 0, "n_games": 0}
    sel["profit"] = np.where(sel["win"] == 1, 1.0 - sel["cost"], -sel["cost"])
    summ = {
        "n_bets": int(len(sel)), "roi": float(sel["profit"].sum() / sel["cost"].sum()),
        "n_dates": int(sel["date"].nunique()), "n_games": int(sel["game_id"].nunique()),
        "mean_cost": float(sel["cost"].mean()), "win_rate": float(sel["win"].mean()),
    }
    return sel, summ


if __name__ == "__main__":
    main()
