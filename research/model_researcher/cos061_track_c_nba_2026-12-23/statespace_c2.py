"""
Architecture C2: Causal Player-Trajectory Dynamic Linear State-Space (Kalman)
+ Regime-Shift + Empirical-Bayes Hierarchical Model for NBA Player Props.

Strictly causal: for any game on date_et, predictions use ONLY completed games
with date < date_et. Zero lookahead. Memory-lean (O(N_rows) float64/float32).
"""
import numpy as np
import pandas as pd
from scipy.stats import nbinom
from scipy.optimize import minimize

STATS = ["pts", "reb", "ast", "tpm"]


def _nbinom_sf_ge(k: np.ndarray, mu: np.ndarray, var: np.ndarray) -> np.ndarray:
    """Exact discrete P(X >= k) for Negative-Binomial(mean=mu, variance=var > mu)."""
    mu = np.maximum(mu, 1e-4)
    # Ensure variance strictly exceeds mean for NegBin parameterization
    excess = np.maximum(var - mu, 1e-4 * mu + 1e-5)
    r = (mu * mu) / excess
    r = np.clip(r, 0.05, 500.0)
    p = r / (r + mu)
    # P(X >= k) = 1 - P(X <= k - 1) = sf(k - 1)
    k_minus_1 = np.maximum(k - 1, -1)
    probs = np.where(k <= 0, 1.0, nbinom.sf(k_minus_1, r, p))
    return np.clip(probs, 1e-4, 1.0 - 1e-4)


class StateSpaceC2:
    """
    Causal game-by-game Kalman state-space filter tracking:
      - Latent minutes state m_t with posterior variance P_{m,t}
      - Latent per-minute rate state r_{s,t} with posterior variance P_{r,s,t}
      - Latent foul-rate state pf36_t
    with adaptive regime-shift innovation jumps Q_t on:
      team_change, starter_change, absence (>7d), new_season, and surprise innovation.
    """

    def __init__(self, seed: int = 20261223):
        self.seed = seed
        self.priors = {}          # (posg, starter) -> {m_mu, m_var, r_mu[s], r_var[s], pf36_mu}
        self.global_prior = {}
        self.min_params = {}      # phi_m, Q_m, R_m, w_team, w_starter, w_abs, w_season, w_surp, cov_beta
        self.rate_params = {}     # per stat: phi_r, Q_r, R_r, alpha_disp, cov_beta
        self.fitted = False

    def _fit_priors(self, pg_train: pd.DataFrame):
        """Fit empirical-Bayes hierarchical priors by (posg_pf, starter_pf) strictly on train."""
        g = pg_train
        self.global_prior = {
            "m_mu": float(g["min_actual"].mean()),
            "m_var": float(max(g["min_actual"].var(), 16.0)),
            "pf36_mu": float(np.clip((g["pf_actual"] / np.maximum(g["min_actual"], 1.0) * 36.0).median(), 1.5, 5.0)),
        }
        for s in STATS:
            if s in g.columns:
                r = g[s] / np.maximum(g["min_actual"], 1.0)
                self.global_prior[f"r_mu_{s}"] = float(r.mean())
                self.global_prior[f"r_var_{s}"] = float(max(r.var(), 1e-4))

        self.priors = {}
        for (posg, st), sub in g.groupby(["posg_pf", "starter_pf"]):
            if len(sub) < 20:
                continue
            d = {
                "m_mu": float(sub["min_actual"].mean()),
                "m_var": float(max(sub["min_actual"].var(), 12.0)),
                "pf36_mu": float(np.clip((sub["pf_actual"] / np.maximum(sub["min_actual"], 1.0) * 36.0).median(), 1.5, 5.5)),
            }
            for s in STATS:
                if s in sub.columns:
                    r = sub[s] / np.maximum(sub["min_actual"], 1.0)
                    d[f"r_mu_{s}"] = float(r.mean())
                    d[f"r_var_{s}"] = float(max(r.var(), 1e-4))
            self.priors[(str(posg), int(st))] = d

    def _get_prior(self, posg: str, starter: int) -> dict:
        return self.priors.get((str(posg), int(starter)), self.global_prior)

    def _run_filter_core(self, pg: pd.DataFrame, params_m: dict, params_r: dict) -> pd.DataFrame:
        """
        Run strictly causal Kalman filter over unique player-games sorted by (date_et, gid).
        Processes date-by-date so same-day games never leak into each other.
        Returns DataFrame indexed identically to pg with pre-tip latent posteriors.
        """
        n = len(pg)
        m_pred = np.empty(n, dtype=np.float64)
        m_var = np.empty(n, dtype=np.float64)
        pf36_pred = np.empty(n, dtype=np.float64)
        n_obs_arr = np.empty(n, dtype=np.int32)
        regime_jump_arr = np.empty(n, dtype=np.float64)

        r_pred = {s: np.empty(n, dtype=np.float64) for s in STATS}
        r_var = {s: np.empty(n, dtype=np.float64) for s in STATS}

        # Player state dictionary: player_key -> state dict
        states = {}

        phi_m = params_m["phi_m"]
        Q_m = params_m["Q_m"]
        R_m = params_m["R_m"]
        w_team = params_m["w_team"]
        w_starter = params_m["w_starter"]
        w_abs = params_m["w_abs"]
        w_season = params_m["w_season"]
        w_surp = params_m["w_surp"]

        # Extract numpy arrays for fast iteration
        dates = pg["date_et"].values
        pkeys = pg["player_norm"].values
        teams = pg["team"].values
        starters = pg["starter_pf"].values.astype(np.int32)
        posgs = pg["posg_pf"].values
        seasons = pg["season"].values if "season" in pg.columns else np.full(n, "2026-27")
        mins_act = pg["min_actual"].values.astype(np.float64)
        pfs_act = pg["pf_actual"].values.astype(np.float64)
        stat_act = {s: (pg[s].values.astype(np.float64) if s in pg.columns else np.full(n, np.nan)) for s in STATS}

        # Precompute ordinal days for fast gap_days calculation
        ord_days = pd.to_datetime(pg["date_et"]).values.astype("datetime64[D]").astype(np.int64)

        # Group indices by date_et (pg is already sorted by date_et)
        unique_dates, start_idx = np.unique(dates, return_index=True)
        # np.unique returns sorted unique_dates; build date blocks
        order = np.argsort(dates, kind="mergesort")
        sorted_dates = dates[order]
        boundaries = np.flatnonzero(np.concatenate(([True], sorted_dates[1:] != sorted_dates[:-1], [True])))

        for b_i in range(len(boundaries) - 1):
            idx_block = order[boundaries[b_i]:boundaries[b_i + 1]]

            # 1. PREDICT step for all players on this date (strictly using prior state!)
            updates = []
            for idx in idx_block:
                pk = pkeys[idx]
                posg = str(posgs[idx])
                st_flag = int(starters[idx])
                tm = str(teams[idx])
                seas = str(seasons[idx])
                oday = int(ord_days[idx])
                prior = self._get_prior(posg, st_flag)

                if pk not in states:
                    # Initialize from hierarchical empirical-Bayes prior
                    mp = prior["m_mu"]
                    mv = prior["m_var"]
                    pfp = prior["pf36_mu"]
                    rp_d = {s: prior[f"r_mu_{s}"] for s in STATS}
                    rv_d = {s: prior[f"r_var_{s}"] for s in STATS}
                    n_obs = 0
                    q_mult = 1.0
                else:
                    st = states[pk]
                    n_obs = st["n_obs"]
                    gap = oday - st["last_day"]
                    team_chg = 1.0 if tm != st["last_team"] else 0.0
                    start_chg = 1.0 if st_flag != st["last_starter"] else 0.0
                    abs_flag = 1.0 if (gap > 7 and seas == st["last_season"]) else 0.0
                    seas_chg = 1.0 if seas != st["last_season"] else 0.0
                    surp = min(4.0, st["last_z_min_sq"])

                    q_mult = 1.0 + w_team * team_chg + w_starter * start_chg + w_abs * abs_flag + w_season * seas_chg + w_surp * surp

                    # Mean-reverting transition toward role prior (stronger pull if starter/team/season changed)
                    eff_phi_m = phi_m * (0.70 if (start_chg > 0 or team_chg > 0 or seas_chg > 0) else 1.0)
                    mp = eff_phi_m * st["m"] + (1.0 - eff_phi_m) * prior["m_mu"]
                    mv = (eff_phi_m ** 2) * st["m_var"] + Q_m * q_mult
                    pfp = 0.90 * st["pf36"] + 0.10 * prior["pf36_mu"]

                    rp_d = {}
                    rv_d = {}
                    for s in STATS:
                        pr = params_r[s]
                        eff_phi_r = pr["phi_r"] * (0.85 if (team_chg > 0 or seas_chg > 0) else 1.0)
                        rp_d[s] = eff_phi_r * st[f"r_{s}"] + (1.0 - eff_phi_r) * prior[f"r_mu_{s}"]
                        rv_d[s] = (eff_phi_r ** 2) * st[f"r_var_{s}"] + pr["Q_r"] * q_mult

                m_pred[idx] = mp
                m_var[idx] = mv
                pf36_pred[idx] = pfp
                n_obs_arr[idx] = n_obs
                regime_jump_arr[idx] = q_mult
                for s in STATS:
                    r_pred[s][idx] = rp_d[s]
                    r_var[s][idx] = rv_d[s]

                updates.append((idx, pk, tm, st_flag, seas, oday, mp, mv, pfp, rp_d, rv_d, n_obs))

            # 2. UPDATE step AFTER the entire date's games complete (strictly causal)
            for (idx, pk, tm, st_flag, seas, oday, mp, mv, pfp, rp_d, rv_d, n_obs) in updates:
                m_y = mins_act[idx]
                if not np.isfinite(m_y) or m_y <= 0:
                    continue
                # Minutes Kalman update
                innov_m = m_y - mp
                S_m = mv + R_m
                K_m = mv / S_m
                m_new = float(np.clip(mp + K_m * innov_m, 4.0, 44.0))
                mv_new = float(max((1.0 - K_m) * mv, 1.0))
                z_min_sq = (innov_m * innov_m) / max(S_m, 4.0)

                # Foul rate update
                pf_y = pfs_act[idx]
                if np.isfinite(pf_y):
                    obs_pf36 = np.clip(pf_y / max(m_y, 6.0) * 36.0, 0.0, 10.0)
                    w_pf = min(0.25, m_y / 140.0)
                    pf_new = float(np.clip((1.0 - w_pf) * pfp + w_pf * obs_pf36, 1.0, 6.5))
                else:
                    pf_new = pfp

                new_st = {
                    "m": m_new,
                    "m_var": mv_new,
                    "pf36": pf_new,
                    "last_day": oday,
                    "last_team": tm,
                    "last_starter": st_flag,
                    "last_season": seas,
                    "last_z_min_sq": float(z_min_sq),
                    "n_obs": n_obs + 1,
                }
                # Per-minute rate Kalman updates with heteroskedastic minutes-weighted obs variance
                for s in STATS:
                    y_s = stat_act[s][idx]
                    rp = rp_d[s]
                    rv = rv_d[s]
                    if np.isfinite(y_s):
                        pr = params_r[s]
                        obs_r = y_s / max(m_y, 1.0)
                        # Heteroskedastic observation noise: shorter minutes = noisier rate observation
                        R_eff = pr["R_r"] * (30.0 / max(m_y, 4.0))
                        K_r = rv / (rv + R_eff)
                        r_new = float(np.clip(rp + K_r * (obs_r - rp), 1e-4, 2.5))
                        rv_new = float(max((1.0 - K_r) * rv, 1e-6))
                    else:
                        r_new, rv_new = rp, rv
                    new_st[f"r_{s}"] = r_new
                    new_st[f"r_var_{s}"] = rv_new

                states[pk] = new_st

        out = pd.DataFrame({
            "c2_m_pred": m_pred,
            "c2_m_var": m_var,
            "c2_pf36": pf36_pred,
            "c2_n_obs": n_obs_arr,
            "c2_q_mult": regime_jump_arr,
        }, index=pg.index)
        for s in STATS:
            out[f"c2_r_{s}"] = r_pred[s]
            out[f"c2_r_var_{s}"] = r_var[s]
        return out

    def fit(self, df_train: pd.DataFrame, pg_train: pd.DataFrame):
        """
        Fit all C2 parameters strictly on the training fold:
          1. Hierarchical empirical-Bayes priors by (posg, starter)
          2. Minutes & rate Kalman parameters (tuned on train prequential error)
          3. Schedule/matchup covariate adjustments & NB overdispersion per stat
        """
        self._fit_priors(pg_train)

        # Default well-grounded NBA Kalman parameters, then tune Q/R on train prequential MSE
        best_m = {
            "phi_m": 0.96, "Q_m": 2.2, "R_m": 28.0,
            "w_team": 4.0, "w_starter": 6.0, "w_abs": 3.0, "w_season": 5.0, "w_surp": 0.35,
        }
        # Small grid search over (Q_m, R_m) on train prequential minutes MSE
        best_r_init = {
            "pts": {"phi_r": 0.985, "Q_r": 0.0005, "R_r": 0.032},
            "reb": {"phi_r": 0.985, "Q_r": 0.0002, "R_r": 0.010},
            "ast": {"phi_r": 0.985, "Q_r": 0.0002, "R_r": 0.008},
            "tpm": {"phi_r": 0.985, "Q_r": 0.00008, "R_r": 0.0035},
        }

        best_mse = 1e18
        for qm in (1.2, 2.5, 4.5):
            for rm in (20.0, 32.0, 48.0):
                cand = dict(best_m, Q_m=qm, R_m=rm)
                st_df = self._run_filter_core(pg_train, cand, best_r_init)
                mask = st_df["c2_n_obs"].values >= 3
                if mask.sum() > 100:
                    mse = float(np.mean((pg_train["min_actual"].values[mask] - st_df["c2_m_pred"].values[mask]) ** 2))
                    if mse < best_mse:
                        best_mse = mse
                        best_m = cand

        # Run once with best_m and tune per-stat rate Q_r/R_r via prequential rate MSE
        self.min_params = best_m
        self.rate_params = {}
        for s in STATS:
            best_s_mse = 1e18
            best_pr = dict(best_r_init[s])
            for scale in (0.5, 1.0, 2.0):
                cand_r = dict(best_r_init)
                cand_r[s] = {
                    "phi_r": best_r_init[s]["phi_r"],
                    "Q_r": best_r_init[s]["Q_r"] * scale,
                    "R_r": best_r_init[s]["R_r"],
                }
                st_df = self._run_filter_core(pg_train, best_m, cand_r)
                mask = (st_df["c2_n_obs"].values >= 3) & (pg_train["min_actual"].values >= 12.0)
                if mask.sum() > 100 and s in pg_train.columns:
                    obs_r = pg_train[s].values[mask] / pg_train["min_actual"].values[mask]
                    mse = float(np.mean((obs_r - st_df[f"c2_r_{s}"].values[mask]) ** 2))
                    if mse < best_s_mse:
                        best_s_mse = mse
                        best_pr = cand_r[s]
            self.rate_params[s] = best_pr

        # Run full filter on pg_train to fit schedule/matchup covariates and NB overdispersion
        st_train = self._run_filter_core(pg_train, self.min_params, self.rate_params)
        pg_keyed = pd.concat([pg_train[["gid", "player_norm"]], st_train], axis=1)
        tr = df_train.merge(pg_keyed, on=["gid", "player_norm"], how="left")

        # Fit minutes schedule/blowout shift on train
        X_m = np.column_stack([
            np.ones(len(tr)),
            tr["b2b"].fillna(0).values,
            tr["three_in_four"].fillna(0).values,
            np.maximum(0.0, tr["blowout_proxy"].fillna(0).values - 8.0) * tr["starter_pf"].fillna(1).values,
            np.maximum(0.0, tr["blowout_proxy"].fillna(0).values - 8.0) * (1.0 - tr["starter_pf"].fillna(1).values),
        ])
        y_m_resid = tr["min_actual"].values - tr["c2_m_pred"].values
        # Ridge solve
        lam = 50.0 * np.eye(X_m.shape[1])
        lam[0, 0] = 1.0
        beta_m = np.linalg.solve(X_m.T @ X_m + lam, X_m.T @ y_m_resid)
        self.min_params["cov_beta"] = beta_m.tolist()

        # Fit per-stat matchup multiplier and NB overdispersion alpha strictly on train
        for s in STATS:
            sub = tr[tr["stat"] == s]
            if len(sub) < 50:
                self.rate_params[s]["cov_beta"] = [0.0, 0.0, 0.0, 0.0]
                self.rate_params[s]["alpha_disp"] = 0.05
                continue
            m_adj = np.clip(sub["c2_m_pred"].values + (
                beta_m[0]
                + beta_m[1] * sub["b2b"].fillna(0).values
                + beta_m[2] * sub["three_in_four"].fillna(0).values
                + beta_m[3] * np.maximum(0.0, sub["blowout_proxy"].fillna(0).values - 8.0) * sub["starter_pf"].fillna(1).values
                + beta_m[4] * np.maximum(0.0, sub["blowout_proxy"].fillna(0).values - 8.0) * (1.0 - sub["starter_pf"].fillna(1).values)
            ), 4.0, 44.0)
            mu_raw = np.maximum(m_adj * sub[f"c2_r_{s}"].values, 0.1)
            y_act = sub["actual"].values
            # Log-linear matchup adjustment: log(pace/100), log(dvp), home, b2b
            X_r = np.column_stack([
                np.ones(len(sub)),
                np.log(np.clip(sub["pace_game"].fillna(100.0).values / 100.0, 0.85, 1.15)),
                np.log(np.clip(sub["dvp_stat"].fillna(1.0).values, 0.70, 1.35)),
                sub["home"].fillna(0).values,
            ])
            # Fit (cov_beta, alpha_disp) via exact Negative-Binomial count MLE on actual integer stats
            y_int = np.maximum(np.round(y_act), 0).astype(np.int64)
            r_hat = sub[f"c2_r_{s}"].values
            v_state = (r_hat ** 2) * sub["c2_m_var"].values + (m_adj ** 2) * sub[f"c2_r_var_{s}"].values

            def _count_nll(theta):
                b = theta[:4]
                alpha = np.exp(np.clip(theta[4], -7.0, 0.5))
                mu = np.clip(mu_raw * np.exp(np.clip(X_r @ b, -0.45, 0.45)), 0.05, 80.0)
                var = mu + alpha * (mu ** 2) + 0.5 * v_state
                excess = np.maximum(var - mu, 1e-4 * mu + 1e-5)
                r_nb = np.clip((mu * mu) / excess, 0.1, 500.0)
                p_nb = r_nb / (r_nb + mu)
                ll = -np.mean(nbinom.logpmf(y_int, r_nb, p_nb))
                reg = 1e-3 * float(np.sum(b ** 2))
                return float(ll + reg)

            res = minimize(_count_nll, np.array([0.0, 0.3, 0.3, 0.0, -3.0]), method="BFGS", options={"maxiter": 60})
            self.rate_params[s]["cov_beta"] = res.x[:4].tolist()
            self.rate_params[s]["alpha_disp"] = float(np.exp(np.clip(res.x[4], -7.0, 0.5)))

        self.fitted = True
        return self

    def filter_history(self, pg_all: pd.DataFrame) -> pd.DataFrame:
        """Run the fitted causal Kalman filter over a full player-game history table."""
        assert self.fitted, "Call fit() first"
        st_df = self._run_filter_core(pg_all, self.min_params, self.rate_params)
        return pd.concat([pg_all[["gid", "date_et", "player_norm"]].reset_index(drop=True), st_df.reset_index(drop=True)], axis=1)

    def predict_from_states(self, df: pd.DataFrame) -> np.ndarray:
        """
        Compute P(X >= threshold_int) for each row of df (which must already have c2_* columns merged).
        """
        assert self.fitted, "Call fit() first"
        beta_m = self.min_params["cov_beta"]
        probs = np.full(len(df), 0.5, dtype=np.float64)

        b2b = df["b2b"].fillna(0).values if "b2b" in df.columns else np.zeros(len(df))
        t34 = df["three_in_four"].fillna(0).values if "three_in_four" in df.columns else np.zeros(len(df))
        bp = df["blowout_proxy"].fillna(0).values if "blowout_proxy" in df.columns else np.zeros(len(df))
        stf = df["starter_pf"].fillna(1).values if "starter_pf" in df.columns else np.ones(len(df))
        pace = df["pace_game"].fillna(100.0).values if "pace_game" in df.columns else np.full(len(df), 100.0)
        dvp = df["dvp_stat"].fillna(1.0).values if "dvp_stat" in df.columns else np.ones(len(df))
        home = df["home"].fillna(0).values if "home" in df.columns else np.zeros(len(df))

        m_adj_all = np.clip(
            df["c2_m_pred"].values
            + beta_m[0]
            + beta_m[1] * b2b
            + beta_m[2] * t34
            + beta_m[3] * np.maximum(0.0, bp - 8.0) * stf
            + beta_m[4] * np.maximum(0.0, bp - 8.0) * (1.0 - stf),
            4.0, 44.0
        )

        for s in STATS:
            mask = (df["stat"].values == s)
            if not np.any(mask):
                continue
            pr = self.rate_params[s]
            b = np.array(pr["cov_beta"])
            alpha = pr["alpha_disp"]
            m_adj = m_adj_all[mask]
            r_hat = df.loc[mask, f"c2_r_{s}"].values
            m_v = df.loc[mask, "c2_m_var"].values
            r_v = df.loc[mask, f"c2_r_var_{s}"].values

            X_r = np.column_stack([
                np.ones(mask.sum()),
                np.log(np.clip(pace[mask] / 100.0, 0.85, 1.15)),
                np.log(np.clip(dvp[mask], 0.70, 1.35)),
                home[mask],
            ])
            mu = np.clip(m_adj * r_hat * np.exp(np.clip(X_r @ b, -0.5, 0.5)), 0.05, 80.0)
            v_state = (r_hat ** 2) * m_v + (m_adj ** 2) * r_v
            var = mu + alpha * (mu ** 2) + 0.5 * v_state
            k = df.loc[mask, "threshold_int"].values
            probs[mask] = _nbinom_sf_ge(k, mu, var)

        return probs


def build_unique_player_games(df: pd.DataFrame) -> pd.DataFrame:
    """Collapse prop-level panel (up to 4 markets per player-game) to unique (gid, player_norm) rows."""
    # Pivot actual stats per (gid, player_norm)
    piv = df.pivot_table(index=["gid", "player_norm"], columns="stat", values="actual", aggfunc="first").reset_index()
    base_cols = ["gid", "date_et", "season", "player_norm", "team", "opp", "home",
                 "starter_pf", "posg_pf", "min_actual", "pf_actual", "margin_actual"]
    base_cols = [c for c in base_cols if c in df.columns]
    meta = df[base_cols].drop_duplicates(["gid", "player_norm"], keep="first")
    pg = meta.merge(piv, on=["gid", "player_norm"], how="left")
    pg = pg.sort_values(["date_et", "gid", "player_norm"]).reset_index(drop=True)
    return pg


if __name__ == "__main__":
    from data_prep import load_historical_panel
    df = load_historical_panel()
    pg = build_unique_player_games(df)
    tr_df = df[df["season"] == "2023-24"].copy()
    tr_pg = pg[pg["season"] == "2023-24"].copy()

    c2 = StateSpaceC2().fit(tr_df, tr_pg)
    st_full = c2.filter_history(pg)

    # Anti-leakage mutation test: corrupt all 2025-26 actuals and verify 2024-25 states are 100% identical
    pg_mut = pg.copy()
    fut_mask = pg_mut["season"] == "2025-26"
    pg_mut.loc[fut_mask, "min_actual"] = 45.0
    for s in STATS:
        pg_mut.loc[fut_mask, s] = 99.0
    st_mut = c2.filter_history(pg_mut)

    past_mask = pg["season"] == "2024-25"
    max_diff = float(np.max(np.abs(st_full.loc[past_mask, "c2_m_pred"].values - st_mut.loc[past_mask, "c2_m_pred"].values)))
    for s in STATS:
        d_s = float(np.max(np.abs(st_full.loc[past_mask, f"c2_r_{s}"].values - st_mut.loc[past_mask, f"c2_r_{s}"].values)))
        max_diff = max(max_diff, d_s)
    print(f"C2 Zero-Leakage Mutation Test max_diff = {max_diff:.12f}")
    assert max_diff == 0.0, f"LEAKAGE DETECTED: {max_diff}"
    print("C2 fit params:", {k: v for k, v in c2.min_params.items() if k != "cov_beta"})
    print("C2 alpha_disp:", {s: round(c2.rate_params[s]["alpha_disp"], 4) for s in STATS})
