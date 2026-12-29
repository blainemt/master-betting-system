"""
Architecture C1: Joint Correlated Game-Script Monte Carlo Simulator for NBA Player Props.

Incorporates NBA Specialist PBP stint/scheme domain specs (commit ecfa649fb):
  - Layer 1 (Team Game-Script): Fat-tailed Student-t final team margin around pre-tip
      team_spread_proxy (empirical SD ~14.18), probabilistic Overtime when |margin_reg|<=3,
      and correlated game pace.
  - Layer 2 (Conditional Player Minutes):
      * Non-linear asymmetric Q4 blowout cutoff (ecfa649fb): close games keep full Q4 minutes;
        leading by 15-19 cuts starter Q4 min (~-1.5m), leading 20-24 cuts (~-2.8m), leading 25+
        cuts (~-4.5m); trailing teams pull starters earlier (~1.25x cutoff severity). Bench
        players absorb garbage-time expansion. Scale calibrated strictly on training fold.
      * Pure LEFT-TAIL foul-trouble cascade (ecfa649fb): per-minute foul hazard lambda=pf36/36
        -> Gamma(6, 36/pf36) foul-out stopping-time truncation min(min_uncond, T_6), NOT a
        flat mean-minutes penalty.
  - Layer 3 (Conditional Per-Minute Rate & Overdispersed Count): Gamma-Poisson (NegBin)
      integer stat draws coupled to simulated pace & simulated minutes, vectorized in
      float32 across M=2000 draws per row in memory-lean batches (< 20 MB peak RAM).
"""
import gc
import numpy as np
import pandas as pd
from scipy.stats import t as student_t, nbinom
from scipy.optimize import minimize

STATS = ["pts", "reb", "ast", "tpm"]


def _q4_blowout_curve(margin_signed: np.ndarray) -> np.ndarray:
    """
    Non-linear asymmetric Q4 starter minutes loss curve from NBA Specialist ecfa649fb:
      Close (|m| < 12): 0
      Leading 15-19: ~1.53 min lost; Leading 20-24: ~2.79 min lost; Leading 25+: up to 4.55 min lost.
      Trailing (m < -12): pulls starters earlier (~1.22x severity, shifting onset down by ~2 pts).
    Returns non-negative minutes-cut basis (to be scaled by train-fit slope).
    """
    abs_m = np.abs(margin_signed)
    # Effective blowout depth: trailing teams pull earlier (shift threshold from 12 -> 10)
    is_trailing = (margin_signed < 0).astype(np.float32)
    eff_m = abs_m + np.float32(2.0) * is_trailing
    # Smooth piecewise non-linear Q4 cutoff matching ecfa649fb landmarks:
    # 0 below 12, ramps to 1.53 at 17, 2.79 at 22, saturates smoothly near 5.0 at 30+
    cut = (
        np.float32(1.53) * np.clip((eff_m - np.float32(12.0)) / np.float32(5.0), np.float32(0.0), np.float32(1.0))
        + np.float32(1.26) * np.clip((eff_m - np.float32(17.0)) / np.float32(5.0), np.float32(0.0), np.float32(1.0))
        + np.float32(1.80) * np.clip((eff_m - np.float32(22.0)) / np.float32(8.0), np.float32(0.0), np.float32(1.0))
    )
    return cut


class GameScriptSimC1:
    def __init__(self, n_draws: int = 2000, batch_size: int = 2000, seed: int = 20261223):
        self.n_draws = n_draws
        self.batch_size = batch_size
        self.seed = seed
        self.script_params = {}
        self.min_params = {}
        self.stat_params = {}
        self.fitted = False

    def fit(self, df_train: pd.DataFrame, pg_train: pd.DataFrame):
        """Fit all 3 generative layers strictly on training fold."""
        # --- LAYER 1: Game-Script (team_spread_proxy -> team margin_actual) ---
        games = df_train.drop_duplicates(["gid", "team"]).copy()
        sp = games["team_spread_proxy"].fillna(0.0).values
        m_act = games["margin_actual"].values
        X_g = np.column_stack([np.ones(len(sp)), sp])
        b_g = np.linalg.lstsq(X_g, m_act, rcond=None)[0]
        resid_m = m_act - (X_g @ b_g)

        df_t, _, scale_t = student_t.fit(resid_m, floc=0.0)
        df_t = float(np.clip(df_t, 3.5, 30.0))
        scale_t = float(np.clip(scale_t, 6.0, 16.0))

        ot_rate_obs = float((pg_train.groupby("gid")["min_actual"].max() > 47.5).mean())
        p_ot_close = float(np.clip(max(ot_rate_obs, 0.05) / 0.18, 0.15, 0.45))

        self.script_params = {
            "b0_margin": float(b_g[0]),
            "b1_margin": float(np.clip(b_g[1], 0.1, 1.5)),
            "df_margin": df_t,
            "scale_margin": scale_t,
            "p_ot_close": p_ot_close,
            "sigma_pace": 0.035,
        }

        # --- LAYER 2: Conditional Player Minutes (non-linear asymmetric Q4 cutoff + b2b) ---
        sub_m = df_train.drop_duplicates(["gid", "player_norm"]).copy()
        m_base = sub_m["min_mean"].fillna(sub_m["min_actual"].mean()).values
        m_y = sub_m["min_actual"].values
        m_signed = sub_m["margin_actual"].values.astype(np.float32)
        st_f = sub_m["starter_pf"].fillna(1).values.astype(np.float64)
        b2b = sub_m["b2b"].fillna(0).values.astype(np.float64)

        q4_cut_basis = _q4_blowout_curve(m_signed).astype(np.float64)
        X_min = np.column_stack([
            np.ones(len(sub_m)),
            q4_cut_basis * st_f,
            q4_cut_basis * (1.0 - st_f),
            b2b,
        ])
        y_min_diff = m_y - m_base
        lam = 25.0 * np.eye(X_min.shape[1])
        lam[0, 0] = 1.0
        beta_min = np.linalg.solve(X_min.T @ X_min + lam, X_min.T @ y_min_diff)
        resid_min = y_min_diff - (X_min @ beta_min)
        sigma_min_resid = float(np.clip(np.std(resid_min), 3.0, 9.0))

        self.min_params = {
            "intercept": float(beta_min[0]),
            "q4_blow_starter_scale": float(min(beta_min[1], -0.25)),
            "q4_blow_bench_scale": float(beta_min[2]),
            "b2b_pen": float(beta_min[3]),
            "ot_starter_boost": 3.5,
            "ot_bench_boost": 1.5,
            "sigma_min_resid": sigma_min_resid,
            "global_min_mean": float(sub_m["min_actual"].mean()),
        }

        # --- LAYER 3: Per-Minute Rate & Overdispersed Count (Gamma-Poisson) per stat ---
        self.stat_params = {}
        for s in STATS:
            sub = df_train[df_train["stat"] == s].copy()
            m_b = sub["min_mean"].fillna(self.min_params["global_min_mean"]).values
            y_b = sub["mean_stat"].fillna(sub["actual"].mean()).values
            r_b = np.clip(y_b / np.maximum(m_b, 4.0), 1e-3, 2.5)
            X_r = np.column_stack([
                np.ones(len(sub)),
                np.log(np.clip(sub["pace_game"].fillna(100.0).values / 100.0, 0.85, 1.15)),
                np.log(np.clip(sub["dvp_stat"].fillna(1.0).values, 0.70, 1.35)),
                sub["home"].fillna(0).values,
            ])
            mu_cond = np.maximum(r_b * sub["min_actual"].values, 0.05)
            y_int = np.maximum(np.round(sub["actual"].values), 0).astype(np.int64)

            def _nb_nll(theta):
                b = theta[:4]
                alpha = np.exp(np.clip(theta[4], -7.0, 0.5))
                mu = np.clip(mu_cond * np.exp(np.clip(X_r @ b, -0.45, 0.45)), 0.05, 80.0)
                r_nb = np.clip(1.0 / max(alpha, 1e-4), 0.15, 500.0)
                p_nb = r_nb / (r_nb + mu)
                ll = -np.mean(nbinom.logpmf(y_int, r_nb, p_nb))
                return float(ll + 1e-3 * float(np.sum(b ** 2)))

            res = minimize(_nb_nll, np.array([0.0, 0.4, 0.4, 0.0, -3.0]), method="BFGS", options={"maxiter": 60})
            self.stat_params[s] = {
                "cov_beta": res.x[:4].tolist(),
                "alpha_disp": float(np.exp(np.clip(res.x[4], -7.0, 0.5))),
                "global_rate": float(np.mean(sub["actual"].values / np.maximum(sub["min_actual"].values, 1.0))),
            }

        self.fitted = True
        return self

    def predict(self, df: pd.DataFrame, use_c2_states: bool = False) -> np.ndarray:
        """
        Run vectorized float32 Monte Carlo simulation in memory-lean batches.
        Returns P(X >= threshold_int) for each row of df.
        """
        assert self.fitted, "Call fit() first"
        n = len(df)
        M = self.n_draws
        probs = np.full(n, 0.5, dtype=np.float64)
        rng = np.random.default_rng(self.seed + (1000 if use_c2_states else 0))

        sp_p = self.script_params
        mp = self.min_params

        spread_arr = df["team_spread_proxy"].fillna(0.0).values.astype(np.float32) if "team_spread_proxy" in df.columns else np.zeros(n, dtype=np.float32)
        pace_arr = df["pace_game"].fillna(100.0).values.astype(np.float32) if "pace_game" in df.columns else np.full(n, 100.0, dtype=np.float32)
        dvp_arr = df["dvp_stat"].fillna(1.0).values.astype(np.float32) if "dvp_stat" in df.columns else np.ones(n, dtype=np.float32)
        home_arr = df["home"].fillna(0.0).values.astype(np.float32) if "home" in df.columns else np.zeros(n, dtype=np.float32)
        b2b_arr = df["b2b"].fillna(0.0).values.astype(np.float32) if "b2b" in df.columns else np.zeros(n, dtype=np.float32)
        st_arr = df["starter_pf"].fillna(1.0).values.astype(np.float32) if "starter_pf" in df.columns else np.ones(n, dtype=np.float32)
        pf36_arr = (df["c2_pf36"].fillna(2.8).values if (use_c2_states and "c2_pf36" in df.columns)
                    else df["p_pf36"].fillna(2.8).values if "p_pf36" in df.columns else np.full(n, 2.8)).astype(np.float32)
        pf36_arr = np.clip(pf36_arr, np.float32(0.8), np.float32(6.5))
        k_arr = df["threshold_int"].values.astype(np.int32)
        stat_arr = df["stat"].values

        if use_c2_states:
            m_base_arr = df["c2_m_pred"].fillna(mp["global_min_mean"]).values.astype(np.float32)
            m_sd_state_arr = np.sqrt(np.clip(df["c2_m_var"].fillna(9.0).values, 1.0, 64.0)).astype(np.float32)
        else:
            m_base_arr = df["min_mean"].fillna(mp["global_min_mean"]).values.astype(np.float32)
            m_sd_state_arr = np.clip(df["min_sd"].fillna(5.0).values, 2.0, 10.0).astype(np.float32) * np.float32(0.35)

        r_base_arr = np.zeros(n, dtype=np.float32)
        r_sd_state_arr = np.zeros(n, dtype=np.float32)
        for s in STATS:
            mask = (stat_arr == s)
            if not np.any(mask):
                continue
            if use_c2_states:
                r_base_arr[mask] = df.loc[mask, f"c2_r_{s}"].fillna(self.stat_params[s]["global_rate"]).values.astype(np.float32)
                r_sd_state_arr[mask] = np.sqrt(np.clip(df.loc[mask, f"c2_r_var_{s}"].fillna(1e-4).values, 1e-6, 0.25)).astype(np.float32)
            else:
                y_b = df.loc[mask, "mean_stat"].fillna(self.stat_params[s]["global_rate"] * mp["global_min_mean"]).values
                r_base_arr[mask] = np.clip(y_b / np.maximum(m_base_arr[mask], 4.0), 1e-3, 2.5).astype(np.float32)
                r_sd_state_arr[mask] = np.float32(0.0)

        for start in range(0, n, self.batch_size):
            end = min(start + self.batch_size, n)
            B = end - start

            # Layer 1: Correlated Game-Script (B, M)
            mu_m = (sp_p["b0_margin"] + sp_p["b1_margin"] * spread_arr[start:end])[:, None]
            df_t = np.float32(sp_p["df_margin"])
            z_m = rng.standard_normal((B, M), dtype=np.float32)
            chi_m = rng.chisquare(df_t, size=(B, M)).astype(np.float32)
            margin_sim = mu_m + np.float32(sp_p["scale_margin"]) * z_m / np.sqrt(chi_m / df_t)
            abs_m_sim = np.abs(margin_sim)

            close_reg = abs_m_sim <= np.float32(3.0)
            ot_flag = (close_reg & (rng.random((B, M), dtype=np.float32) < np.float32(sp_p["p_ot_close"]))).astype(np.float32)

            pace_mult = (
                (pace_arr[start:end, None] / np.float32(100.0))
                * (np.float32(1.0) - np.float32(0.0012) * np.maximum(np.float32(0.0), abs_m_sim - np.float32(15.0))
                   + np.float32(sp_p["sigma_pace"]) * rng.standard_normal((B, M), dtype=np.float32))
            )
            pace_mult = np.clip(pace_mult, np.float32(0.82), np.float32(1.22))

            # Layer 2: Conditional Player Minutes (ecfa649fb non-linear Q4 blowout + pure left-tail foul truncation)
            m_b = m_base_arr[start:end, None]
            st_b = st_arr[start:end, None]

            q4_cut = _q4_blowout_curve(margin_sim)
            blow_adj = q4_cut * (
                st_b * np.float32(mp["q4_blow_starter_scale"])
                + (np.float32(1.0) - st_b) * np.float32(mp["q4_blow_bench_scale"])
            )
            ot_adj = ot_flag * (st_b * np.float32(mp["ot_starter_boost"]) + (np.float32(1.0) - st_b) * np.float32(mp["ot_bench_boost"]))

            tot_m_sd = np.sqrt(np.float32(mp["sigma_min_resid"] ** 2) + m_sd_state_arr[start:end, None] ** 2)
            z_min = rng.standard_normal((B, M), dtype=np.float32)
            chi_min = rng.chisquare(np.float32(6.0), size=(B, M)).astype(np.float32)
            eps_min = (tot_m_sd * np.float32(0.8165)) * z_min / np.sqrt(chi_min / np.float32(6.0))

            min_uncond = (
                m_b
                + np.float32(mp["intercept"])
                + blow_adj
                + ot_adj
                + b2b_arr[start:end, None] * np.float32(mp["b2b_pen"])
                + eps_min
            )
            max_min = np.float32(48.0) + np.float32(5.0) * ot_flag
            min_uncond = np.clip(min_uncond, np.float32(0.0), max_min)

            # Pure LEFT-TAIL foul-out stopping-time truncation (ecfa649fb):
            # Per-minute foul hazard lambda = pf36/36 -> 6th-foul stopping time T_6 ~ Gamma(6, 36/pf36).
            scale_pf = np.float32(36.0) / pf36_arr[start:end, None]
            t6 = rng.gamma(np.float32(6.0), scale_pf, size=(B, M)).astype(np.float32)
            min_sim = np.minimum(min_uncond, t6)
            min_sim = np.clip(min_sim, np.float32(0.0), max_min)

            # Layer 3: Conditional Per-Minute Rate & Overdispersed Count (Gamma-Poisson)
            b_stats = stat_arr[start:end]
            for s in STATS:
                loc_idx = np.flatnonzero(b_stats == s)
                if len(loc_idx) == 0:
                    continue
                sp_s = self.stat_params[s]
                beta_r = sp_s["cov_beta"]
                alpha_s = sp_s["alpha_disp"]
                g_idx = start + loc_idx

                r_b_sub = r_base_arr[g_idx, None]
                if use_c2_states:
                    r_draw = np.maximum(
                        np.float32(1e-4),
                        r_b_sub + r_sd_state_arr[g_idx, None] * rng.standard_normal((len(loc_idx), M), dtype=np.float32),
                    )
                else:
                    r_draw = r_b_sub

                log_mult = (
                    np.float32(beta_r[0])
                    + np.float32(beta_r[1]) * np.log(pace_mult[loc_idx])
                    + np.float32(beta_r[2]) * np.log(np.clip(dvp_arr[g_idx, None], np.float32(0.70), np.float32(1.35)))
                    + np.float32(beta_r[3]) * home_arr[g_idx, None]
                )
                mu_sim = np.clip(r_draw * min_sim[loc_idx] * np.exp(np.clip(log_mult, np.float32(-0.45), np.float32(0.45))), np.float32(1e-4), np.float32(90.0))

                shape_nb = np.float32(np.clip(1.0 / max(alpha_s, 1e-4), 0.25, 250.0))
                lam_draw = rng.gamma(shape_nb, mu_sim / shape_nb).astype(np.float32)
                x_sim = rng.poisson(np.clip(lam_draw, np.float32(1e-5), np.float32(120.0)))

                k_sub = k_arr[g_idx, None]
                hits = np.sum(x_sim >= k_sub, axis=1)
                probs[g_idx] = (hits + 0.5) / (M + 1.0)

            del margin_sim, abs_m_sim, pace_mult, min_uncond, t6, min_sim
            gc.collect()

        return np.clip(probs, 1e-4, 1.0 - 1e-4)
