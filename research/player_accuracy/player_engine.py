"""PPA two-stage NBA player-performance engine + full-season walk-forward benchmark.

Stage 1  minutes_model.MinutesModel -> E[MIN], SD[MIN]
Stage 2  LightGBM Poisson per-minute rate (offset log(MIN)) with EB-style multi-window rates, teammate-out
         redistribution (pregame-known), offensive/defensive scheme proxies and player x scheme interactions.
         Distribution: NB2 count | minutes, integrated over MIN ~ N(E,SD) (Gauss-Hermite) -> P(stat >= k).
Residual logit(p) = logit(p_market) + f(z), L2-penalised, fit only on earlier out-of-sample seasons.
Benchmarks: A market (consensus no-vig main line), B baseline (30-game mean NB2), C two-stage standalone,
D market-residual. Folds: 2023-24H1->2023-24H2 (residual warm-up only), 2023-24->2024-25,
2023-24..2024-25->2025-26, 2023-24..2025-26 -> Dec 1-16 2026 Kalshi real asks (zero refit).
"""
import json, os, re, subprocess, sys, unicodedata
import numpy as np, pandas as pd, lightgbm as lgb
from scipy import stats as st, optimize
import features as fe
from minutes_model import MinutesModel

OUT = os.path.dirname(os.path.abspath(__file__))
FR = "/workspace/master-betting/research/freebuff_runs"
STATS = fe.STATS
RNG = np.random.default_rng(20261217)
RP = dict(objective="poisson", learning_rate=0.04, num_leaves=31, min_data_in_leaf=200, feature_fraction=0.8,
          bagging_fraction=0.8, bagging_freq=1, lambda_l2=5.0, verbose=-1, seed=20261217, num_threads=1)
GH_X, GH_W = np.polynomial.hermite_e.hermegauss(9); GH_W = GH_W / GH_W.sum()


def fit_rate(tr, stat, feats):
    ds = lgb.Dataset(tr[feats], tr[stat], init_score=np.log(tr["min"].clip(lower=0.5)))
    return lgb.train(RP, ds, 500)


def rate_pred(m, X, feats):
    return np.exp(m.predict(X[feats], raw_score=True))


def mix_sf(k, rate, emin, sdmin, r):
    """P(Y >= k) with Y|m ~ NB2(mean=rate*m, r), m ~ N(emin, sdmin) clipped [0.5,48]."""
    out = np.zeros(len(rate))
    for x, w in zip(GH_X, GH_W):
        m = np.clip(emin + x * sdmin, 0.5, 48); mu = np.maximum(rate * m, 1e-6)
        out += w * st.nbinom.sf(k - 1, r, r / (r + mu))
    return np.clip(out, 1e-4, 1 - 1e-4)


def mix_pmf(y, rate, emin, sdmin, r):
    out = np.zeros(len(rate))
    for x, w in zip(GH_X, GH_W):
        m = np.clip(emin + x * sdmin, 0.5, 48); mu = np.maximum(rate * m, 1e-6)
        out += w * st.nbinom.pmf(y, r, r / (r + mu))
    return np.maximum(out, 1e-12)


def fit_r(y, rate, emin, sdmin):
    grid = np.array([1, 2, 3, 5, 8, 12, 20, 35, 60, 120, 300])
    ll = [np.log(mix_pmf(y, rate, emin, sdmin, r)).sum() for r in grid]
    return float(grid[int(np.argmax(ll))])


def fit_r_simple(y, mu):
    grid = np.array([1, 2, 3, 5, 8, 12, 20, 35, 60, 120, 300])
    ll = [st.nbinom.logpmf(y, r, r / (r + np.maximum(mu, 1e-6))).sum() for r in grid]
    return float(grid[int(np.argmax(ll))])


class Engine:
    def fit(self, tr):
        tr = tr.dropna(subset=["min_ewm10"]).sort_values("date")
        self.mm = MinutesModel().fit(tr)
        cut = tr.date.iloc[len(tr) // 2]; a, b = tr[tr.date < cut], tr[tr.date >= cut]
        mm_in = MinutesModel().fit(a); eb, sb = mm_in.predict(b)
        self.rm, self.r = {}, {}
        for s in STATS:
            f = fe.rate_feats(s)
            rin = rate_pred(fit_rate(a, s, f), b, f)
            self.r[s] = fit_r(b[s].values, rin, eb, sb)
            self.rm[s] = fit_rate(tr, s, f)
        return self

    def predict(self, X):
        P = pd.DataFrame(index=X.index)
        P["e_min"], P["sd_min"] = self.mm.predict(X)
        for s in STATS:
            P[f"rate_{s}"] = rate_pred(self.rm[s], X, fe.rate_feats(s))
            P[f"e_{s}"] = P[f"rate_{s}"] * P.e_min
        return P

    def sf(self, P, stat, k):
        return mix_sf(np.asarray(k, float), P[f"rate_{stat}"].values, P.e_min.values, P.sd_min.values, self.r[stat])


def logit(p):
    p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))


def sig(z):
    return 1 / (1 + np.exp(-z))


RES_FEATS = ["d_logit", "d_min", "star_x_spread", "bench_x_spread", "b2b", "share_out_usg", "tail_z", "x_scheme"]


class Residual:
    """logit(p) = logit(p_mkt) + b0 + z.b, L2 penalty lam*|b|^2 (heavy), standardised z."""

    def __init__(self, lam=2000.0):
        self.lam = lam

    def fit(self, Z, off, y):
        self.mu, self.sd = Z.mean(0), Z.std(0) + 1e-9; Zs = (Z - self.mu) / self.sd
        X = np.column_stack([np.ones(len(Zs)), Zs])

        def f(b):
            z = off + X @ b; p = sig(z)
            ll = -(y * np.log(np.clip(p, 1e-12, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-12, 1))).sum()
            g = X.T @ (p - y); pen = self.lam * (b[1:] ** 2).sum(); gp = np.r_[0, 2 * self.lam * b[1:]]
            return ll + pen, g + gp
        self.b = optimize.minimize(f, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B").x
        return self

    def predict(self, Z, off):
        Zs = (Z - self.mu) / self.sd; return sig(off + np.column_stack([np.ones(len(Zs)), Zs]) @ self.b)


def blend_w(pm, pc, y):
    X = np.column_stack([np.ones(len(y)), logit(pm), logit(pc)])

    def f(b):
        p = sig(X @ b); return -(y * np.log(p + 1e-12) + (1 - y) * np.log(1 - p + 1e-12)).sum(), X.T @ (p - y)
    b = optimize.minimize(f, np.array([0, 1, 0.0]), jac=True, method="L-BFGS-B").x
    return dict(a=float(b[0]), b_market=float(b[1]), b_model=float(b[2]), w_model=float(b[2] / (b[1] + b[2])))


def brier(p, y): return (p - y) ** 2
def ll(p, y): p = np.clip(p, 1e-4, 1 - 1e-4); return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def cluster_ci(diff, gid, reps=1000):
    df = pd.DataFrame({"d": diff, "g": gid}).groupby("g").d.agg(["sum", "count"])
    s, c = df["sum"].values, df["count"].values; n = len(s)
    idx = RNG.integers(0, n, (reps, n)); bs = s[idx].sum(1) / c[idx].sum(1)
    return float(diff.mean()), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))


def norm_name(x):
    x = unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().lower()
    x = re.sub(r"[.'\-]", " ", x); x = re.sub(r"\b(jr|sr|ii|iii|iv)\b", " ", x)
    return re.sub(r"\s+", " ", x).strip()


def main():
    F = pd.read_pickle("/tmp/ppa_F.pkl") if os.path.exists("/tmp/ppa_F.pkl") else fe.build()[0]
    names = pd.read_pickle("/tmp/ppa_names.pkl") if os.path.exists("/tmp/ppa_names.pkl") else fe.build()[1]
    F = F.dropna(subset=["min_ewm10"]).copy()
    base = pd.read_parquet(f"{FR}/fs_nba_base.parquet", columns=["gid", "pid", "date_et", "season", "stat", "line",
                           "nv_over", "po", "pu", "actual", "mean_stat", "sd_stat"])
    base["gid"] = base.gid.astype(np.int64); base["pid"] = base.pid.astype(np.int64)
    folds = [("2023-24H2", F[(F.season == "2023-24") & (F.date < "2024-01-15")], F[(F.season == "2023-24") & (F.date >= "2024-01-15")]),
             ("2024-25", F[F.season == "2023-24"], F[F.season == "2024-25"]),
             ("2025-26", F[F.season.isin(["2023-24", "2024-25"])], F[F.season == "2025-26"]),
             ("2026-27", F[F.season.isin(["2023-24", "2024-25", "2025-26"])], F[F.season == "2026-27"])]
    allpred, engines, stat_rows, decomp_rows, rvals = [], {}, [], [], {}
    for name, tr, te in folds:
        print("fold", name, len(tr), len(te), flush=True)
        eng = Engine().fit(tr); engines[name] = eng; rvals[name] = eng.r
        P = eng.predict(te); P = pd.concat([te[["gid", "pid", "date", "season", "team", "min", "min_ewm10", "starter_lag",
                          "abs_spread", "star_x_spread", "bench_x_spread", "b2b", "three_in_four", "share_out_usg",
                          "out_usg_known", "out_min_known", "star_out_usg_known", "out_min_oracle", "role_change",
                          "op_pace", "op_def_pts100", "op_def_3par", "x_3pa_opp3par", "x_reb_oppreb", "x_ast_oppast",
                          "x_pts_opppts", "x_tpm_opp3pm"] + STATS + [f"r_{s}_20" for s in STATS]], P], axis=1)
        P["fold"] = name; allpred.append(P)
        if name == "2023-24H2":
            continue
        # raw stat accuracy + minutes/rate decomposition
        y = te["min"].values
        for lab, pr in [("baseline_min_ewm10", te.min_ewm10.values), ("stage1_minutes", P.e_min.values)]:
            stat_rows.append(dict(fold=name, target="MIN", model=lab, n=len(y), mae=float(np.abs(pr - y).mean()),
                                  rmse=float(np.sqrt(((pr - y) ** 2).mean())), r2=float(1 - ((pr - y) ** 2).sum() / ((y - y.mean()) ** 2).sum())))
        for s in STATS:
            y = te[s].values; mn = te["min"].values.clip(0.5)
            preds = {"baseline_ewm10min_x_ewm20rate": te.min_ewm10.values * te[f"r_{s}_20"].values,
                     "twostage_pred_min_x_pred_rate": P[f"e_{s}"].values,
                     "oracle_min_x_pred_rate": mn * P[f"rate_{s}"].values,
                     "pred_min_x_oracle_rate": P.e_min.values * y / mn}
            for lab, pr in preds.items():
                pr = np.nan_to_num(pr)
                stat_rows.append(dict(fold=name, target=s.upper(), model=lab, n=len(y), mae=float(np.abs(pr - y).mean()),
                                      rmse=float(np.sqrt(((pr - y) ** 2).mean())), r2=float(1 - ((pr - y) ** 2).sum() / ((y - y.mean()) ** 2).sum())))
            e_tot = ((preds["twostage_pred_min_x_pred_rate"] - y) ** 2).mean()
            e_rate = ((preds["oracle_min_x_pred_rate"] - y) ** 2).mean()   # error left when minutes are known
            e_min = ((np.nan_to_num(preds["pred_min_x_oracle_rate"]) - y) ** 2).mean()  # error left when rate is known
            decomp_rows.append(dict(fold=name, stat=s.upper(), mse_total=e_tot, mse_if_minutes_known=e_rate,
                                    mse_if_rate_known=e_min, minutes_share_of_mse=1 - e_rate / e_tot,
                                    rate_share_of_mse=1 - e_min / e_tot))
    PR = pd.concat(allpred, ignore_index=True)
    pd.DataFrame(stat_rows).to_csv(f"{OUT}/eval_stat_accuracy.csv", index=False)
    pd.DataFrame(decomp_rows).to_csv(f"{OUT}/eval_minutes_vs_rate_decomposition.csv", index=False)

    # ---------------- main-line probability benchmark ----------------
    b = base.merge(PR, on=["gid", "pid"], how="inner", suffixes=("", "_pr"))
    b = b[b.actual != b.line].copy()
    b["y"] = (b.actual > b.line).astype(float)
    b["k"] = np.floor(b.line) + 1
    b["p_A"] = b.nv_over
    b["p_C"] = np.nan; b["p_B"] = np.nan
    rB = {}
    for name in ["2023-24H2", "2024-25", "2025-26"]:
        eng = engines[name]
        for s in STATS:
            m = (b.fold == name) & (b.stat == s)
            sub = b[m]
            b.loc[m, "p_C"] = eng.sf(sub, s, sub.k.values)
            trb = base[(base.stat == s) & (pd.to_datetime(base.date_et) < sub.date.min())].dropna(subset=["mean_stat"])
            if len(trb) < 500:
                trb = base[(base.stat == s)].dropna(subset=["mean_stat"]).head(3000)  # warm-up fold only
            r = fit_r_simple(trb.actual.values, trb.mean_stat.values); rB[(name, s)] = r
            mu = np.maximum(sub.mean_stat.fillna(sub[f"e_{s}"]).values, 1e-3)
            b.loc[m, "p_B"] = np.clip(st.nbinom.sf(sub.k.values - 1, r, r / (r + mu)), 1e-4, 1 - 1e-4)
    # residual features
    b["d_logit"] = logit(b.p_C) - logit(b.p_A)
    b["d_min"] = b.e_min - b.min_ewm10
    b["tail_z"] = 0.0
    for s in STATS:
        m = b.stat == s; b.loc[m, "tail_z"] = (b.loc[m, "line"] - b.loc[m, f"e_{s}"]) / np.sqrt(b.loc[m, f"e_{s}"] + 1)
        xs = {"pts": "x_pts_opppts", "reb": "x_reb_oppreb", "ast": "x_ast_oppast", "tpm": "x_tpm_opp3pm"}[s]
        b.loc[m, "x_scheme"] = (b.loc[m, xs] - b.loc[m, xs].mean()) / (b.loc[m, xs].std() + 1e-9)
    b[RES_FEATS] = b[RES_FEATS].fillna(0.0)
    b["p_D"] = np.nan; wrows = []
    for name, trn in [("2024-25", ["2023-24H2"]), ("2025-26", ["2023-24H2", "2024-25"])]:
        tr = b[b.fold.isin(trn)]; te = b.fold == name
        for s in STATS:
            t1 = tr[tr.stat == s]; m = te & (b.stat == s)
            R = Residual().fit(t1[RES_FEATS].values, logit(t1.p_A.values), t1.y.values)
            b.loc[m, "p_D"] = R.predict(b.loc[m, RES_FEATS].values, logit(b.loc[m, "p_A"].values))
            wtr = blend_w(t1.p_A.values, t1.p_C.values, t1.y.values)
            wte = blend_w(b.loc[m, "p_A"].values, b.loc[m, "p_C"].values, b.loc[m, "y"].values)
            wB = blend_w(t1.p_A.values, t1.p_B.values, t1.y.values)
            wrows.append(dict(fold=name, stat=s.upper(), w_C_fit_on_prior_seasons=wtr["w_model"],
                              w_C_fit_in_test_season=wte["w_model"], w_B_fit_on_prior_seasons=wB["w_model"],
                              resid_coefs=dict(zip(["b0"] + RES_FEATS, np.round(R.b, 4).tolist()))))
    pd.DataFrame(wrows).to_csv(f"{OUT}/eval_blend_weights.csv", index=False)
    ev = b[b.fold.isin(["2024-25", "2025-26"])].copy()
    brows = []
    for fold in ["2024-25", "2025-26", "pooled"]:
        for s in STATS + ["all"]:
            m = np.ones(len(ev), bool)
            if fold != "pooled": m &= (ev.fold == fold).values
            if s != "all": m &= (ev.stat == s).values
            e = ev[m]; y = e.y.values
            row = dict(fold=fold, stat=s.upper(), n=int(m.sum()), n_games=int(e.gid.nunique()),
                       brier_A=float(brier(e.p_A, y).mean()), ll_A=float(ll(e.p_A.values, y).mean()))
            for M in "BCD":
                for met, fn in [("brier", brier), ("ll", ll)]:
                    d = fn(e[f"p_{M}"].values, y) - fn(e.p_A.values, y)
                    mu, lo, hi = cluster_ci(d, e.gid.values, 500)
                    row[f"d{met}_{M}_vs_A"] = mu; row[f"d{met}_{M}_lo"] = lo; row[f"d{met}_{M}_hi"] = hi
            brows.append(row)
    pd.DataFrame(brows).to_csv(f"{OUT}/eval_prob_benchmark.csv", index=False)
    # ---------------- Mission 1.2 slices ----------------
    ev["slice_teammate_out"] = np.where(ev.star_out_usg_known >= 15, "star_teammate_out_known",
                               np.where(ev.out_min_known > 0, "role_teammate_out_known", "full_strength_known"))
    ev["slice_blowout"] = pd.cut(ev.abs_spread, [-1, 4, 8.5, 11.5, 99], labels=["close<4", "4-8.5", "8.5-11.5", ">=11.5"]).astype(str)
    ev["slice_rest"] = np.where(ev.b2b == 1, "b2b", np.where(ev.three_in_four == 1, "3in4", "rested"))
    ev["slice_role"] = np.where(ev.role_change >= 6, "role_change>=6min", np.where(ev.starter_lag == 1, "starter", "bench"))
    q = ev.op_pace.quantile([0.1, 0.9]).values
    ev["slice_opp_pace"] = np.where(ev.op_pace <= q[0], "opp_pace_bottom10", np.where(ev.op_pace >= q[1], "opp_pace_top10", "mid"))
    ev["slice_tail"] = np.where(ev.p_A.between(0.4, 0.6), "median_line(0.4-0.6)", "tail_line")
    ev["slice_oracle_surprise_out"] = np.where(ev.out_min_oracle - ev.out_min_known >= 15, "surprise_absence(oracle)", "none")
    srows = []
    for sc in [c for c in ev.columns if c.startswith("slice_")]:
        for v, e in ev.groupby(sc):
            if len(e) < 300: continue
            y = e.y.values; row = dict(slice=sc, value=v, n=len(e), brier_A=float(brier(e.p_A, y).mean()))
            for M in "BCD":
                d = brier(e[f"p_{M}"].values, y) - brier(e.p_A.values, y)
                mu, lo, hi = cluster_ci(d, e.gid.values, 300)
                row[f"dbrier_{M}"] = mu; row[f"dbrier_{M}_lo"] = lo; row[f"dbrier_{M}_hi"] = hi
            srows.append(row)
    pd.DataFrame(srows).to_csv(f"{OUT}/eval_error_slices.csv", index=False)
    ev.to_pickle("/tmp/ppa_ev.pkl"); b.to_pickle("/tmp/ppa_b.pkl")

    # ---------------- Dec 1-16 2026 Kalshi forward (zero refit) ----------------
    fw = pd.read_parquet(f"{FR}/fs_parlay_forward_legs.parquet")
    fw = fw[(fw.sport == "NBA") & fw.market.isin(["points", "rebounds", "assists", "threes"]) &
            (fw.date >= "2026-12-01") & (fw.date <= "2026-12-16")].copy()
    smap = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes": "tpm"}
    fw["stat"] = fw.market.map(smap); fw["nk"] = fw.entity.map(norm_name)
    nm = names.assign(nk=names.name.map(norm_name)).drop_duplicates("nk")
    fw = fw.merge(nm[["nk", "pid"]], on="nk", how="left")
    p26 = PR[PR.fold == "2026-27"].copy(); p26["date"] = p26.date.dt.strftime("%Y-%m-%d")
    fw = fw.merge(p26, on=["pid", "date"], how="left", suffixes=("", "_g"))
    n_legs = len(fw); fw = fw.dropna(subset=["e_min"]).copy()
    eng = engines["2026-27"]
    fw["k"] = np.ceil(fw.line - 1e-9)  # Kalshi "N+" => stat >= N
    fw["p_yes_C"] = np.nan
    for s in STATS:
        m = fw.stat == s
        if m.any(): fw.loc[m, "p_yes_C"] = eng.sf(fw[m], s, fw.loc[m, "k"].values)
    fw["actual_yes"] = (fw.apply(lambda r: r[r.stat], axis=1) >= fw.k).astype(int)
    fw["y"] = fw.hit.astype(int)
    conv = float(((fw.side == "YES") == (fw.actual_yes == fw.y)).mean())
    fw["p_C"] = np.where(fw.side == "YES", fw.p_yes_C, 1 - fw.p_yes_C)
    fw["p_B"] = fw.f_p_model
    fw["p_A"] = fw.ask
    pm_yes = np.where(fw.side == "YES", fw.ask, 1 - fw.ask)
    fw["d_logit"] = logit(fw.p_yes_C) - logit(pm_yes); fw["d_min"] = fw.e_min - fw.min_ewm10
    fw["tail_z"] = 0.0; fw["x_scheme"] = 0.0
    for s in STATS:
        m = fw.stat == s
        fw.loc[m, "tail_z"] = (fw.loc[m, "line"] - fw.loc[m, f"e_{s}"]) / np.sqrt(fw.loc[m, f"e_{s}"] + 1)
        xs = {"pts": "x_pts_opppts", "reb": "x_reb_oppreb", "ast": "x_ast_oppast", "tpm": "x_tpm_opp3pm"}[s]
        hb = b[b.stat == s][xs]; fw.loc[m, "x_scheme"] = (fw.loc[m, xs] - hb.mean()) / (hb.std() + 1e-9)
    fw[RES_FEATS] = fw[RES_FEATS].fillna(0.0)
    fw["p_yes_D"] = np.nan
    trD = b[b.fold.isin(["2023-24H2", "2024-25", "2025-26"])]
    for s in STATS:
        t1 = trD[trD.stat == s]; m = (fw.stat == s).values
        if not m.any(): continue
        R = Residual().fit(t1[RES_FEATS].values, logit(t1.p_A.values), t1.y.values)
        fw.loc[m, "p_yes_D"] = R.predict(fw.loc[m, RES_FEATS].values, logit(pm_yes[m]))
    fw["p_D"] = np.where(fw.side == "YES", fw.p_yes_D, 1 - fw.p_yes_D)
    fwd = dict(n_legs_total=n_legs, n_legs_matched=len(fw), convention_check_yes_ge_line=conv)
    for M in "ABCD":
        p = fw[f"p_{M}"].values; ok = ~np.isnan(p)
        fwd[f"brier_{M}"] = float(brier(p[ok], fw.y.values[ok]).mean()); fwd[f"ll_{M}"] = float(ll(p[ok], fw.y.values[ok]).mean()); fwd[f"n_{M}"] = int(ok.sum())
    for M in "BCD":
        ok = fw[f"p_{M}"].notna().values
        mu, lo, hi = cluster_ci(brier(fw[f"p_{M}"].values[ok], fw.y.values[ok]) - brier(fw.p_A.values[ok], fw.y.values[ok]), fw.gid.values[ok], 500)
        fwd[f"dbrier_{M}_vs_ask"] = [mu, lo, hi]
    fwd["dec_stat_mae"] = {s: dict(model=float(np.abs(p26[f"e_{s}"] - p26[s]).mean()),
                                   baseline=float(np.nanmean(np.abs(p26.min_ewm10 * p26[f"r_{s}_20"] - p26[s]))))
                           for s in STATS}
    fwd["dec_min_mae"] = dict(model=float(np.abs(p26.e_min - p26["min"]).mean()), baseline=float(np.abs(p26.min_ewm10 - p26["min"]).mean()))
    fw.to_pickle("/tmp/ppa_fw.pkl")
    json.dump(dict(forward=fwd, r_dispersion={k: v for k, v in rvals.items()}), open(f"{OUT}/_stage_out.json", "w"), indent=2, default=float)
    print(json.dumps(fwd, indent=1, default=float))


if __name__ == "__main__":
    main()
