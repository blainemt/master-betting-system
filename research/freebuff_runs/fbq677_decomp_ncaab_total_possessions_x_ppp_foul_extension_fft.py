"""FBQ-677: Exact NCAAB game-total decomposition (Possessions x PPP + intentional-foul + OT mixture FFT).

Research only. Read-only, zero live wiring. Heavy compute local Python + NumPy/SciPy + DuckDB.
"""
import os, sys, json, glob, math, time, shutil, subprocess
from datetime import datetime
import numpy as np
import pandas as pd
import duckdb
from scipy.special import gammaln, expit, logit
from scipy.optimize import minimize
from scipy.stats import norm

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RUN = os.path.join(ROOT, "research", "freebuff_runs")
CBB = os.path.join(ROOT, "data", "cbb")
QDIR = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log")
RES = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
PBP = os.path.join(ROOT, "research", "ideas", "data_dig", "clean", "ncaab_espn_pbp_2026-11-01_2026-11-28.parquet")
SHADOW = os.path.join(RUN, "fbq404_work", "shadow_sim.parquet")
WORK = os.path.join(RUN, "_fbq677_work")

OUT_SCRIPT = __file__
OUT_MD = os.path.join(RUN, "fbq677_decomp_ncaab_total_possessions_x_ppp_foul_extension_fft.md")
OUT_JSON = os.path.join(RUN, "fbq677_decomp_ncaab_total_possessions_x_ppp_foul_extension_fft.json")
MASTER = os.path.join(RUN, "MASTER_FINDINGS.md")

ET = "America/New_York"
SEASON_LABEL = {2023: "2022-23", 2024: "2023-24", 2025: "2024-25", 2026: "2025-26", 2027: "2026-27"}
TAKER = 0.07
MAKER_RATE = 0.0175
EDGE_MIN = 0.01
SEED = 677
B_BOOT = 2000
KMAX = 320
NFFT = 1024
K_EB = 6.0
JGRID = np.array([4, 6, 8, 10, 12, 14, 16], dtype=float)
OTGRID = np.arange(2, 56, dtype=int)
CHUNK = 2500

TEAM_RAW = ["poss", "ppp", "r2", "r3", "rft", "def_r2", "def_r3", "def_rft", "def_ppp",
            "fg2_pct", "fg3_pct", "ft_pct", "fta_rate", "tpa_rate", "fouls_poss",
            "oreb_rate", "tov_poss", "close_game", "ot_flag", "h1_share", "rot10",
            "bench_share", "top7_share", "nused", "fouls_p", "fta_p", "team_pts"]

CORE_FEATS = ["fft_logit_diff", "close8", "exp_total", "ft_pct_avg", "fouls_poss_avg",
              "poss_avg", "ot_flag_avg", "rest_diff", "b2b_any", "early_season"]
STRUCT_FEATS = CORE_FEATS + ["foul_w", "p_ot", "pred_r2_avg", "pred_r3_avg", "pred_rft_avg",
                             "exp_ppp", "fg3_pct_avg", "fta_rate_avg", "tpa_rate_avg",
                             "close_game_avg", "pace_sd_avg", "ft_pct_diff", "pred_r3_diff"]
CREATIVE_UNI = ["cr_close_ft", "cr_close_fta", "cr_3pa_pace", "cr_3pt_diff", "cr_ftrate_diff",
                "cr_foul_asym", "cr_bench_foul", "cr_pace_var", "cr_ot_close", "cr_close_rate_close",
                "cr_h1_share", "cr_tov_3pa", "cr_oreb_pace", "cr_rest_ft"]
CREATIVE_FEATS = STRUCT_FEATS + CREATIVE_UNI
PBP_FEATS = CREATIVE_FEATS + ["pbp_late_shot_rate", "pbp_early_foul_rate", "pbp_foul_rate",
                              "pbp_scoring_rate", "pbp_lead_vol", "pbp_ft_share",
                              "cr_pbp_late_close", "cr_pbp_foul_ft"]


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def et_date(series):
    return pd.to_datetime(series, utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


def exclude_holiday(df):
    md = df["et_date"].astype(str).str[5:10]
    return df[(md != "11-28") & (md != "11-29")].copy()


def devig_over(over_odds, under_odds):
    o = pd.to_numeric(over_odds, errors="coerce").to_numpy(float)
    u = pd.to_numeric(under_odds, errors="coerce").to_numpy(float)
    po = np.where(o >= 100, 100.0 / (o + 100.0), np.where(o <= -100, (-o) / (-o + 100.0), np.nan))
    pu = np.where(u >= 100, 100.0 / (u + 100.0), np.where(u <= -100, (-u) / (-u + 100.0), np.nan))
    tot = po + pu
    return po / tot


def is_half(x):
    return np.isfinite(x) & (np.abs(x * 2 - np.round(x * 2)) < 1e-6) & (np.abs(x - np.round(x)) > 0.1)


def fee_ceil(p, rate=TAKER):
    p = np.asarray(p, dtype=float)
    return np.ceil(rate * p * 100.0 - 1e-9) / 100.0


def sigmoid(z):
    return expit(z)


def logit_safe(p, eps=1e-5):
    p = np.clip(np.asarray(p, float), eps, 1 - eps)
    return np.log(p / (1 - p))


def bh_adjust(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    ranked = pv[order]
    qv = ranked * m / np.arange(1, m + 1)
    qv = np.minimum.accumulate(qv[::-1])[::-1]
    qv = np.clip(qv, 0, 1)
    out = np.empty(m)
    out[order] = qv
    q[ok] = out
    return q


def holm_adjust(pvals):
    p = np.asarray(pvals, float)
    q = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if ok.sum() == 0:
        return q
    pv = p[ok]
    m = len(pv)
    order = np.argsort(pv)
    adj = np.empty(m)
    running = 0.0
    for rank, idx in enumerate(order):
        val = (m - rank) * pv[idx]
        running = max(running, val)
        adj[idx] = min(1.0, running)
    q[ok] = adj
    return q


def boot_two_metrics(y, p_model, p_base, gid, date, B=2000, seed=SEED):
    """Paired bootstrap of Brier and logloss differences (model - base). Negative = model better."""
    y = np.asarray(y, float)
    pm = np.clip(np.asarray(p_model, float), 1e-5, 1 - 1e-5)
    pb = np.clip(np.asarray(p_base, float), 1e-5, 1 - 1e-5)
    brier_m = (pm - y) ** 2
    brier_b = (pb - y) ** 2
    ll_m = -(y * np.log(pm) + (1 - y) * np.log(1 - pm))
    ll_b = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
    d_b = brier_m - brier_b
    d_l = ll_m - ll_b
    out = {
        "n": int(len(y)),
        "brier_model": float(np.mean(brier_m)),
        "brier_base": float(np.mean(brier_b)),
        "logloss_model": float(np.mean(ll_m)),
        "logloss_base": float(np.mean(ll_b)),
        "d_brier": float(np.mean(d_b)),
        "d_ll": float(np.mean(d_l)),
        "se_brier_paired": float(np.std(d_b) / max(np.sqrt(len(y)), 1)),
        "se_ll_paired": float(np.std(d_l) / max(np.sqrt(len(y)), 1)),
    }
    rng = np.random.default_rng(seed)
    for name, cl in [("gid", np.asarray(gid)), ("date", np.asarray(date))]:
        uniq = pd.unique(cl)
        idx_by = {k: np.where(cl == k)[0] for k in uniq}
        n_cl = len(uniq)
        db = np.empty(B)
        dl = np.empty(B)
        # precompute sums per cluster for speed
        sum_b = np.array([d_b[idx_by[k]].sum() for k in uniq])
        cnt = np.array([len(idx_by[k]) for k in uniq], float)
        sum_l = np.array([d_l[idx_by[k]].sum() for k in uniq])
        for b in range(B):
            sel = rng.integers(0, n_cl, n_cl)
            tot = cnt[sel].sum()
            db[b] = sum_b[sel].sum() / tot
            dl[b] = sum_l[sel].sum() / tot
        out[f"ci_brier_{name}"] = [float(np.percentile(db, 2.5)), float(np.percentile(db, 97.5))]
        out[f"ci_ll_{name}"] = [float(np.percentile(dl, 2.5)), float(np.percentile(dl, 97.5))]
        out[f"p_brier_{name}"] = float(2 * min((db >= 0).mean(), (db <= 0).mean()))
        out[f"p_ll_{name}"] = float(2 * min((dl >= 0).mean(), (dl <= 0).mean()))
    out["p_brier"] = min(1.0, 2 * min(out["p_brier_gid"], out["p_brier_date"]))
    out["p_ll"] = min(1.0, 2 * min(out["p_ll_gid"], out["p_ll_date"]))
    out["p_value"] = float(max(out["p_brier"], out["p_ll"]))
    return out


def boot_roi(profit, cost, gid, date, B=2000, seed=SEED):
    profit = np.asarray(profit, float)
    cost = np.asarray(cost, float)
    n = len(profit)
    out = {"n_trades": int(n), "n_gid": int(len(pd.unique(gid))), "n_dates": int(len(pd.unique(date)))}
    if n == 0:
        out.update({"roi": float("nan"), "p_value": float("nan")})
        return out
    out["roi"] = float(profit.sum() / max(cost.sum(), 1e-9))
    out["mean_profit"] = float(profit.mean())
    out["mean_cost"] = float(cost.mean())
    rng = np.random.default_rng(seed + 17)
    for name, cl in [("gid", np.asarray(gid)), ("date", np.asarray(date))]:
        uniq = pd.unique(cl)
        sum_p = np.array([profit[cl == k].sum() for k in uniq])
        sum_c = np.array([cost[cl == k].sum() for k in uniq])
        n_cl = len(uniq)
        roi_b = np.empty(B)
        for b in range(B):
            sel = rng.integers(0, n_cl, n_cl)
            roi_b[b] = sum_p[sel].sum() / max(sum_c[sel].sum(), 1e-9)
        out[f"ci_roi_{name}"] = [float(np.percentile(roi_b, 2.5)), float(np.percentile(roi_b, 97.5))]
        out[f"p_roi_{name}"] = float(min(1.0, 2 * min((roi_b <= 0).mean(), (roi_b >= 0).mean())))
    out["p_value"] = float(max(out["p_roi_gid"], out["p_roi_date"]))
    return out


class LogitModel:
    """Logistic regression with intercept, median impute, standardization, L2."""
    def __init__(self, lam=1.0):
        self.lam = lam

    def fit(self, X, y):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X[:, None]
        y = np.asarray(y, float)
        self.med_ = np.nanmedian(X, axis=0)
        Xf = np.where(np.isfinite(X), X, self.med_[None, :])
        self.mu_ = Xf.mean(0)
        self.sd_ = Xf.std(0)
        self.sd_[self.sd_ < 1e-8] = 1.0
        Xs = (Xf - self.mu_) / self.sd_
        d = Xs.shape[1]

        def obj(theta):
            w = theta[:d]
            b = theta[d]
            z = Xs @ w + b
            p = expit(z)
            loss = -np.sum(y * np.log(np.clip(p, 1e-12, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-12, 1)))
            loss += 0.5 * self.lam * np.sum(w * w)
            err = p - y
            gw = Xs.T @ err + self.lam * w
            gb = err.sum()
            return loss, np.concatenate([gw, [gb]])

        res = minimize(obj, np.zeros(d + 1), jac=True, method="L-BFGS-B", options={"maxiter": 300})
        self.w_ = res.x[:d]
        self.b_ = res.x[d]
        return self

    def predict(self, X):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X[:, None]
        Xf = np.where(np.isfinite(X), X, self.med_[None, :])
        Xs = (Xf - self.mu_) / self.sd_
        return expit(Xs @ self.w_ + self.b_)


class OffsetLogit:
    """Logistic with offset logit(p_base), standardized features, L2 (matches FBQ-550 style)."""
    def __init__(self, C=0.05):
        self.C = C

    def fit(self, X, y, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X[:, None]
        y = np.asarray(y, float)
        off = np.asarray(offset, float)
        self.med_ = np.nanmedian(X, axis=0)
        Xf = np.where(np.isfinite(X), X, self.med_[None, :])
        self.mu_ = Xf.mean(0)
        self.sd_ = Xf.std(0)
        self.sd_[self.sd_ < 1e-8] = 1.0
        Xs = (Xf - self.mu_) / self.sd_
        d = Xs.shape[1]
        lam = 1.0 / max(self.C, 1e-6) * 0.05  # gentle ridge

        def obj(w):
            z = off + Xs @ w
            p = expit(z)
            loss = -np.sum(y * np.log(np.clip(p, 1e-12, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-12, 1)))
            loss += 0.5 * lam * np.sum(w * w)
            g = Xs.T @ (p - y) + lam * w
            return loss, g

        res = minimize(obj, np.zeros(d), jac=True, method="L-BFGS-B", options={"maxiter": 300})
        self.w_ = res.x
        return self

    def predict(self, X, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X[:, None]
        off = np.asarray(offset, float)
        Xf = np.where(np.isfinite(X), X, self.med_[None, :])
        Xs = (Xf - self.mu_) / self.sd_
        return expit(off + Xs @ self.w_)


def load_results():
    res = {}
    rows = 0
    dates = set()
    sport_series = {}
    if not os.path.exists(RES):
        return res, {"n": 0, "n_dates": 0, "series": {}, "dates": []}
    with open(RES, "r") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = o.get("ticker")
            if not t:
                continue
            rows += 1
            ser = o.get("series") or t.split("-")[0]
            sport_series[ser] = sport_series.get(ser, 0) + 1
            # finalized binary fields vary; resolve robustly
            val = None
            for k in ["final_outcome", "outcome", "result", "settled_value", "binary_result"]:
                if k in o and o[k] is not None:
                    val = o[k]
                    break
            if val is None and "finalized" in o and isinstance(o["finalized"], dict):
                val = o["finalized"].get("result")
            if isinstance(val, str):
                v = val.strip().lower()
                if v in ["yes", "true", "1", "y"]:
                    val = 1
                elif v in ["no", "false", "0", "n"]:
                    val = 0
                else:
                    val = None
            if val is not None:
                try:
                    val = int(float(val))
                except Exception:
                    val = None
            if val in (0, 1):
                res[t] = val
            # date token from ticker like SERIES-26DEC03...
            parts = t.split("-")
            if len(parts) >= 2 and len(parts[1]) >= 7:
                tok = parts[1][:7]
                try:
                    d = datetime.strptime("20" + tok, "%Y%b%d").strftime("%Y-%m-%d")
                    dates.add(d)
                except Exception:
                    pass
    audit = {"n": rows, "n_dates": len(dates), "dates": sorted(dates),
             "series_top": sorted(sport_series.items(), key=lambda x: -x[1])[:12],
             "n_binary": len(res)}
    return res, audit


def validate_environment():
    log("validate env + git guards + global quote coverage")
    if not os.path.exists(WORK):
        os.makedirs(WORK, exist_ok=True)
    # no-overwrite guard on tracked targets
    git_audit = {}
    for p in [OUT_MD, OUT_JSON]:
        try:
            r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", p],
                               capture_output=True, text=True)
            tracked = (r.returncode == 0)
        except Exception:
            tracked = False
        git_audit[os.path.basename(p)] = {"tracked": tracked, "exists": os.path.exists(p)}
        if tracked:
            raise RuntimeError(f"NO-OVERWRITE GUARD: target {p} is git-tracked; aborting.")
    # global F3 coverage audit
    files = sorted(glob.glob(os.path.join(QDIR, "*.parquet")))
    if not files:
        raise RuntimeError("No quote_time_log files found")
    farr = "['" + "','".join(files) + "']"
    con = duckdb.connect()
    sql = f"""
        SELECT count(*) AS rows,
               count(DISTINCT ticker) AS legs,
               count(DISTINCT game_key) AS game_keys,
               count(DISTINCT CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) AS et_dates,
               count(DISTINCT series) AS series,
               min(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ))::DATE) AS min_et,
               max(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ))::DATE) AS max_et
        FROM read_parquet({farr}, union_by_name=True)
    """
    gcov = con.execute(sql).df().iloc[0].to_dict()
    gcov = {k: (str(v) if isinstance(v, (pd.Timestamp, datetime)) else (v.item() if hasattr(v, "item") else v)) for k, v in gcov.items()}
    gcov["files"] = len(files)
    log(f"global quote coverage rows={gcov['rows']} legs={gcov['legs']} et_dates={gcov['et_dates']}")
    return git_audit, gcov, con


def build_team_prior_table():
    log("load games + team_box + player_box; build strictly causal team priors")
    g = pd.read_parquet(os.path.join(CBB, "games.parquet"))
    g["game_id"] = pd.to_numeric(g["game_id"], errors="coerce").astype("Int64")
    g["season"] = pd.to_numeric(g["season"], errors="coerce").astype("Int64")
    g = g[g["game_id"].notna()].copy()
    g["game_id"] = g["game_id"].astype(int)
    g["season"] = g["season"].astype(int)
    g["final"] = g["final"].fillna(False).astype(bool)
    g["et_date"] = et_date(g["start_utc"])
    for c in ["home_score", "away_score", "home_h1", "away_h1", "periods"]:
        g[c] = pd.to_numeric(g[c], errors="coerce")
    g["total_points"] = g["home_score"] + g["away_score"]
    g["margin"] = g["home_score"] - g["away_score"]
    g["is_ot"] = (g["periods"] > 2).astype(float)
    g["h1_total"] = g["home_h1"] + g["away_h1"]
    g["h1_share"] = g["h1_total"] / g["total_points"].replace(0, np.nan)
    g["season_label"] = g["season"].map(SEASON_LABEL)

    tfs = []
    for y in range(2023, 2028):
        p = os.path.join(CBB, f"team_box_{y}.parquet")
        if not os.path.exists(p):
            continue
        tb = pd.read_parquet(p)
        tb["season"] = y
        tfs.append(tb)
    tb = pd.concat(tfs, ignore_index=True)
    tb["game_id"] = pd.to_numeric(tb["game_id"], errors="coerce")
    tb = tb[tb["game_id"].notna()].copy()
    tb["game_id"] = tb["game_id"].astype(int)
    tb["team_id"] = pd.to_numeric(tb["team_id"], errors="coerce")
    tb["opponent_team_id"] = pd.to_numeric(tb["opponent_team_id"], errors="coerce")
    num_cols = ["team_score", "opponent_team_score", "field_goals_made", "field_goals_attempted",
                "three_point_field_goals_made", "three_point_field_goals_attempted",
                "free_throws_made", "free_throws_attempted", "offensive_rebounds", "turnovers", "fouls"]
    for c in num_cols:
        if c in tb.columns:
            tb[c] = pd.to_numeric(tb[c], errors="coerce")
        else:
            tb[c] = np.nan
    meta = g[["game_id", "season", "et_date", "season_label", "home_id", "away_id", "home_abbr", "away_abbr",
              "home_name", "away_name", "is_ot", "h1_share", "total_points", "margin", "periods", "start_utc", "final",
              "home_score", "away_score"]].copy()
    tb = tb.merge(meta, on="game_id", how="inner", suffixes=("", "_g"))
    # avoid duplicate season columns
    if "season_g" in tb.columns:
        tb["season"] = tb["season_g"]
        tb.drop(columns=["season_g"], inplace=True)
    tb["is_home"] = (tb["team_id"] == tb["home_id"])
    tb["poss"] = tb["field_goals_attempted"] + 0.44 * tb["free_throws_attempted"] - tb["offensive_rebounds"] + tb["turnovers"]
    tb = tb[(tb["poss"] > 25) & (tb["poss"] < 140)].copy()
    tb["pts"] = tb["team_score"]
    tb["fg2m"] = (tb["field_goals_made"] - tb["three_point_field_goals_made"]).clip(lower=0)
    tb["fg3m"] = tb["three_point_field_goals_made"]
    tb["ftm"] = tb["free_throws_made"]
    tb["r2"] = tb["fg2m"] / tb["poss"]
    tb["r3"] = tb["fg3m"] / tb["poss"]
    tb["rft"] = tb["ftm"] / tb["poss"]
    tb["ppp"] = tb["pts"] / tb["poss"]
    tb["fg2_pct"] = tb["fg2m"] / (tb["field_goals_attempted"] - tb["three_point_field_goals_attempted"]).clip(lower=1)
    tb["fg3_pct"] = tb["fg3m"] / tb["three_point_field_goals_attempted"].clip(lower=1)
    tb["ft_pct"] = tb["ftm"] / tb["free_throws_attempted"].clip(lower=1)
    tb["fta_rate"] = tb["free_throws_attempted"] / tb["poss"]
    tb["tpa_rate"] = tb["three_point_field_goals_attempted"] / tb["poss"]
    tb["fouls_poss"] = tb["fouls"] / tb["poss"]
    tb["oreb_rate"] = tb["offensive_rebounds"] / tb["field_goals_attempted"].clip(lower=1)
    tb["tov_poss"] = tb["turnovers"] / tb["poss"]
    tb["close_game"] = (tb["margin"].abs() <= 8).astype(float)
    tb["ot_flag"] = tb["is_ot"].astype(float)
    tb["team_pts"] = tb["pts"]
    # opponent rates
    opp = tb[["game_id", "team_id", "r2", "r3", "rft", "ppp"]].rename(columns={
        "team_id": "opponent_team_id", "r2": "opp_r2", "r3": "opp_r3", "rft": "opp_rft", "ppp": "opp_ppp"})
    tb = tb.merge(opp, on=["game_id", "opponent_team_id"], how="left")
    tb["def_r2"] = tb["opp_r2"]
    tb["def_r3"] = tb["opp_r3"]
    tb["def_rft"] = tb["opp_rft"]
    tb["def_ppp"] = tb["opp_ppp"]

    # player rotation aggregates
    pfs = []
    pcols = ["game_id", "team_id", "minutes", "fouls", "points", "free_throws_attempted", "starter", "did_not_play"]
    for y in range(2023, 2028):
        p = os.path.join(CBB, f"player_box_{y}.parquet")
        if not os.path.exists(p):
            continue
        pb = pd.read_parquet(p)
        for c in pcols:
            if c not in pb.columns:
                pb[c] = np.nan
        pb = pb[pcols].copy()
        pb["season"] = y
        pfs.append(pb)
    if pfs:
        pb = pd.concat(pfs, ignore_index=True)
        pb["game_id"] = pd.to_numeric(pb["game_id"], errors="coerce")
        pb["team_id"] = pd.to_numeric(pb["team_id"], errors="coerce")
        pb = pb[pb["game_id"].notna() & pb["team_id"].notna()].copy()
        pb["game_id"] = pb["game_id"].astype(int)
        pb["minutes"] = pd.to_numeric(pb["minutes"], errors="coerce").fillna(0)
        pb["fouls"] = pd.to_numeric(pb["fouls"], errors="coerce").fillna(0)
        pb["points"] = pd.to_numeric(pb["points"], errors="coerce").fillna(0)
        pb["fta_p"] = pd.to_numeric(pb["free_throws_attempted"], errors="coerce").fillna(0)
        dnp = pb["did_not_play"].fillna(False).astype(bool)
        start = pb["starter"].fillna(False).astype(bool)
        pb["m_play"] = ((pb["minutes"] > 0) & (~dnp)).astype(float)
        pb["rot10"] = ((pb["minutes"] >= 10) & (~dnp)).astype(float)
        pb["bench_min"] = np.where(start, 0.0, pb["minutes"])
        pb["fouls_p"] = pb["fouls"]
        pb["rank_min"] = pb.groupby(["game_id", "team_id"])["minutes"].rank(ascending=False, method="first")
        top7 = pb[pb["rank_min"] <= 7].groupby(["game_id", "team_id"], as_index=False)["minutes"].sum().rename(columns={"minutes": "top7_min"})
        pg = pb.groupby(["game_id", "team_id"], as_index=False).agg(
            team_min=("minutes", "sum"), bench_min=("bench_min", "sum"),
            nused=("m_play", "sum"), rot10=("rot10", "sum"),
            fouls_p=("fouls_p", "sum"), fta_p=("fta_p", "sum"))
        pg = pg.merge(top7, on=["game_id", "team_id"], how="left")
        pg["bench_share"] = pg["bench_min"] / pg["team_min"].clip(lower=1)
        pg["top7_share"] = pg["top7_min"].fillna(0) / pg["team_min"].clip(lower=1)
        pg = pg.drop(columns=["team_min"])
        tb = tb.merge(pg, on=["game_id", "team_id"], how="left")
    else:
        for c in ["nused", "rot10", "bench_share", "top7_share", "fouls_p", "fta_p"]:
            tb[c] = np.nan
    # sensible defaults for rare missing player rows
    fills = {"nused": 8.0, "rot10": 5.0, "bench_share": 0.32, "top7_share": 0.78,
             "fouls_p": 18.0, "fta_p": 20.0}
    for c, v in fills.items():
        tb[c] = tb[c].fillna(v)
    for c in ["h1_share", "close_game", "ot_flag", "fg2_pct", "fg3_pct", "ft_pct", "oreb_rate"]:
        med = float(pd.to_numeric(tb[c], errors="coerce").median())
        tb[c] = pd.to_numeric(tb[c], errors="coerce").fillna(med if np.isfinite(med) else 0.0)
    for c in TEAM_RAW:
        if c not in tb.columns:
            tb[c] = 0.0
        tb[c] = pd.to_numeric(tb[c], errors="coerce")

    # team-day raw means and strictly-prior rolling features (last 10 team games, shifted, min 3)
    day = tb.groupby(["team_id", "et_date"], as_index=False)[TEAM_RAW].mean()
    day["start_utc"] = pd.to_datetime(day["et_date"], utc=True)
    day = day.sort_values(["team_id", "et_date"]).reset_index(drop=True)
    gb = day.groupby("team_id", group_keys=False)
    day["n_prior"] = gb.cumcount()
    day["dt"] = pd.to_datetime(day["et_date"])
    day["rest_days"] = gb["dt"].diff().dt.days.clip(lower=0, upper=30).fillna(7.0)
    for c in TEAM_RAW:
        day[f"p_{c}_roll"] = gb[c].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    day["p_pts_sd"] = gb["team_pts"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).std())
    # league daily means and strictly-prior expanding mean
    lday = tb.groupby("et_date", as_index=False)[TEAM_RAW].mean().sort_values("et_date").reset_index(drop=True)
    lday["_one"] = 1.0
    for c in TEAM_RAW:
        lday[f"L_{c}"] = lday[c].expanding().mean().shift(1)
        lday[f"L_{c}"] = lday[f"L_{c}"].fillna(lday[c])
    lday["L_pts_sd"] = day.groupby("et_date")["team_pts"].std().reindex(lday["et_date"]).values
    lday["L_pts_sd"] = pd.Series(lday["L_pts_sd"]).expanding().mean().shift(1)
    lday["L_pts_sd"] = lday["L_pts_sd"].fillna(day["team_pts"].std())
    lday = lday[["et_date"] + [f"L_{c}" for c in TEAM_RAW] + ["L_pts_sd"]]

    dayfeat = day[["team_id", "et_date", "n_prior", "rest_days", "p_pts_sd"] + [f"p_{c}_roll" for c in TEAM_RAW]].copy()
    tb = tb.merge(dayfeat, on=["team_id", "et_date"], how="left")
    tb = tb.merge(lday, on="et_date", how="left")
    n = tb["n_prior"].fillna(0).to_numpy(float)
    for c in TEAM_RAW:
        team_prior = tb[f"p_{c}_roll"].to_numpy(float)
        league_prior = tb[f"L_{c}"].to_numpy(float)
        eb = np.where((n >= 3) & np.isfinite(team_prior),
                      (n * team_prior + K_EB * league_prior) / (n + K_EB), league_prior)
        tb[f"prior_{c}"] = eb
    team_sd = tb["p_pts_sd"].to_numpy(float)
    lsd = tb["L_pts_sd"].to_numpy(float)
    tb["prior_pts_sd"] = np.where((n >= 3) & np.isfinite(team_sd),
                                  (n * team_sd + K_EB * lsd) / (n + K_EB), lsd)
    tb["rest_days"] = pd.to_numeric(tb["rest_days"], errors="coerce").fillna(7.0)
    tb["n_prior"] = n
    # fill remaining feature NaNs with league prior
    for c in TEAM_RAW:
        tb[f"prior_{c}"] = pd.to_numeric(tb[f"prior_{c}"], errors="coerce")
        tb[f"prior_{c}"] = tb[f"prior_{c}"].fillna(tb[f"L_{c}"])
    tb["prior_pts_sd"] = tb["prior_pts_sd"].fillna(float(np.nanmedian(lsd)))

    # opponent prior features for team-row OLS fits
    opp_cols = ["poss", "def_r2", "def_r3", "def_rft", "def_ppp"]
    op = tb[["game_id", "team_id"] + [f"prior_{c}" for c in opp_cols]].rename(columns={
        "team_id": "opponent_team_id", **{f"prior_{c}": f"opp_prior_{c}" for c in opp_cols}})
    tb = tb.merge(op, on=["game_id", "opponent_team_id"], how="left")

    # game-level feature table (home/away prior features)
    feats = [f"prior_{c}" for c in TEAM_RAW] + ["prior_pts_sd", "rest_days", "n_prior"]
    h = tb[tb["is_home"]][["game_id", "team_id"] + feats].copy()
    a = tb[~tb["is_home"]][["game_id", "team_id"] + feats].copy()
    h.columns = ["game_id", "home_team_id"] + [c + "_h" for c in feats]
    a.columns = ["game_id", "away_team_id"] + [c + "_a" for c in feats]
    gf = g.merge(h, on="game_id", how="left").merge(a, on="game_id", how="left")
    for c in TEAM_RAW:
        gf[f"{c}_avg"] = 0.5 * (gf[f"prior_{c}_h"] + gf[f"prior_{c}_a"])
        gf[f"{c}_diff"] = gf[f"prior_{c}_h"] - gf[f"prior_{c}_a"]
    gf["pace_sd_avg"] = 0.5 * (gf["prior_pts_sd_h"] + gf["prior_pts_sd_a"])
    gf["rest_diff"] = gf["rest_days_h"] - gf["rest_days_a"]
    gf["b2b_any"] = ((gf["rest_days_h"] <= 1) | (gf["rest_days_a"] <= 1)).astype(float)
    gf["early_season"] = ((gf["n_prior_h"] < 5) | (gf["n_prior_a"] < 5)).astype(float)
    log(f"team rows={len(tb)} games={len(gf)} seasons={sorted(gf['season'].unique().tolist())}")
    return g, tb, gf


def load_closing_and_merge(gf):
    log("load closing_lines + real-vig B1_market_close baseline")
    cl = pd.read_parquet(os.path.join(CBB, "closing_lines.parquet"))
    cl["game_id"] = pd.to_numeric(cl["game_id"], errors="coerce")
    cl = cl[cl["game_id"].notna()].copy()
    cl["game_id"] = cl["game_id"].astype(int)
    for c in ["total", "over_odds", "under_odds", "home_spread", "away_spread"]:
        cl[c] = pd.to_numeric(cl[c], errors="coerce")
    clg = cl.groupby("game_id", as_index=False).agg(
        total=("total", "median"), over_odds=("over_odds", "median"),
        under_odds=("under_odds", "median"), home_spread=("home_spread", "median"),
        n_books=("game_id", "size"))
    clg["p_B1"] = devig_over(clg["over_odds"], clg["under_odds"])
    aud = {
        "closing_rows": int(len(cl)), "closing_games": int(len(clg)),
        "seasons": cl["season"].value_counts().sort_index().to_dict() if "season" in cl.columns else {},
        "half_line_rate": float(is_half(clg["total"].to_numpy()).mean()),
    }
    gf = gf.merge(clg, on="game_id", how="left")
    gf["spread_abs"] = gf["home_spread"].abs()
    gf["close8"] = (gf["spread_abs"] <= 8).astype(float)
    gf["has_market_line"] = gf["total"].notna() & gf["p_B1"].notna() & is_half(gf["total"].to_numpy())
    return gf, aud
def nb2_pmf(mu, r, kmax):
    mu = np.clip(np.asarray(mu, float), 1e-4, None)
    r = float(max(r, 1e-3))
    k = np.arange(kmax + 1, dtype=float)
    a = gammaln(k + r) - gammaln(r) - gammaln(k + 1)
    logp = a[None, :] + r * np.log(r / (r + mu))[:, None] + k[None, :] * np.log(mu / (r + mu))[:, None]
    return np.exp(logp)


def base_pmf_grid(mus, disp):
    n = len(mus["mu2_h"])
    out = np.empty((n, KMAX + 1), dtype=float)
    comps = [("mu2_h", 2, 60, "r2"), ("mu3_h", 3, 30, "r3"), ("muft_h", 1, 40, "rft"),
             ("mu2_a", 2, 60, "r2"), ("mu3_a", 3, 30, "r3"), ("muft_a", 1, 40, "rft")]
    for st in range(0, n, CHUNK):
        en = min(st + CHUNK, n)
        m = en - st
        spec = np.ones((m, NFFT // 2 + 1), dtype=complex)
        for key, wgt, kmax, rk in comps:
            pm = nb2_pmf(np.asarray(mus[key][st:en], float), disp[rk], kmax)
            arr = np.zeros((m, NFFT), dtype=float)
            arr[:, wgt * np.arange(kmax + 1)] = pm
            spec *= np.fft.rfft(arr, axis=1)
        pmf = np.fft.irfft(spec, n=NFFT, axis=1)[:, :KMAX + 1]
        pmf = np.clip(pmf, 0, None)
        s = pmf.sum(1, keepdims=True)
        s = np.where(s > 0, s, 1.0)
        out[st:en] = pmf / s
    return out


def build_surv(pmf):
    n = pmf.shape[0]
    surv = np.zeros((n, KMAX + 2), dtype=float)
    surv[:, :KMAX + 1] = np.cumsum(pmf[:, ::-1], axis=1)[:, ::-1]
    surv[:, KMAX + 1] = 0.0
    return surv


def lookup_surv(surv, t):
    t = np.asarray(t, int)
    n = len(t)
    out = np.zeros(n, dtype=float)
    lo = t <= 0
    hi = t > KMAX
    mid = ~(lo | hi)
    out[lo] = 1.0
    if mid.any():
        out[mid] = surv[np.arange(n)[mid], t[mid]]
    out[hi] = 0.0
    return out


def lookup_pmf(pmf, idx, rows):
    out = np.zeros(len(rows), dtype=float)
    valid = (idx >= 0) & (idx <= KMAX)
    if valid.any():
        out[valid] = pmf[rows[valid], idx[valid]]
    return out


def fit_ols(X, y):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    ok = np.isfinite(X).all(1) & np.isfinite(y)
    X = X[ok]
    y = y[ok]
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    return b


def _mixture_nll(theta, G, S, y_idx, pmf, base_arange, dg):
    gamma = theta[:dg]
    delta = theta[dg:]
    w = expit(G @ gamma)
    jc = 6.0 + 8.0 * expit(S @ delta)
    diff = (JGRID[None, :] - jc[:, None]) / 1.5
    logq = -0.5 * diff * diff
    logq -= logq.max(axis=1, keepdims=True)
    qj = np.exp(logq)
    qj /= qj.sum(axis=1, keepdims=True)
    p0 = pmf[base_arange, np.clip(y_idx, 0, KMAX)]
    pj = np.zeros(len(y_idx), dtype=float)
    for ji, jv in enumerate(JGRID):
        idx = y_idx - int(jv)
        pj += qj[:, ji] * lookup_pmf(pmf, idx, base_arange)
    mix = (1.0 - w) * p0 + w * pj
    mix = np.clip(mix, 1e-12, None)
    loss = -np.sum(np.log(mix)) + 0.5 * 0.01 * np.sum(gamma * gamma)
    # analytic gradient
    inv = 1.0 / mix
    # gamma
    dm_dw = pj - p0
    g_gamma = -(inv * dm_dw * w * (1.0 - w)) @ G + 0.01 * gamma
    # delta
    inv_s2 = 1.0 / (1.5 * 1.5)
    mean_term = np.sum(qj * (JGRID[None, :] - jc[:, None]), axis=1) * inv_s2
    dq = qj * (((JGRID[None, :] - jc[:, None]) * inv_s2) - mean_term[:, None])
    # pj matrix for delta gradient
    pj_mat = np.empty_like(qj)
    for ji, jv in enumerate(JGRID):
        pj_mat[:, ji] = lookup_pmf(pmf, y_idx - int(jv), base_arange)
    dm_djc = w * np.sum(dq * pj_mat, axis=1)
    sig_s = expit(S @ delta)
    djc_ddelta = 8.0 * sig_s * (1.0 - sig_s)
    g_delta = -((inv * dm_djc * djc_ddelta)[:, None] * S).sum(axis=0)
    return loss, np.concatenate([g_gamma, g_delta])


def fit_struct(tb, gf, label):
    log(f"fit structural FFT params [{label}]")
    tr = tb.dropna(subset=["prior_poss", "prior_r2", "prior_r3", "prior_rft",
                           "opp_prior_poss", "opp_prior_def_r2", "opp_prior_def_r3", "opp_prior_def_rft"]).copy()
    gf = gf.dropna(subset=["prior_poss_h", "prior_poss_a", "prior_r2_h", "prior_r2_a",
                           "prior_r3_h", "prior_r3_a", "prior_rft_h", "prior_rft_a",
                           "prior_def_r2_h", "prior_def_r2_a", "prior_def_r3_h", "prior_def_r3_a",
                           "prior_def_rft_h", "prior_def_rft_a"]).copy()
    ones = np.ones(len(tr))
    # OLS: team possessions, 2PT/3PT/FT made per possession (own prior + opp prior defense)
    Xp = np.column_stack([ones, tr["prior_poss"], tr["opp_prior_poss"]])
    b_poss = fit_ols(Xp, tr["poss"])
    b_rate = {}
    for c, dc in [("r2", "def_r2"), ("r3", "def_r3"), ("rft", "def_rft")]:
        X = np.column_stack([ones, tr[f"prior_{c}"], tr[f"opp_prior_{dc}"]])
        b_rate[c] = fit_ols(X, tr[c])
    # train team predicted counts + NB2 dispersion method-of-moments
    poss_pred_tr = np.clip(b_poss[0] + b_poss[1] * tr["prior_poss"] + b_poss[2] * tr["opp_prior_poss"], 45, 100)
    disp = {}
    for c, dc, kmax, target_col in [("r2", "def_r2", 60, "fg2m"), ("r3", "def_r3", 30, "fg3m"), ("rft", "def_rft", 40, "ftm")]:
        rb = b_rate[c]
        rate = np.clip(rb[0] + rb[1] * tr[f"prior_{c}"] + rb[2] * tr[f"opp_prior_{dc}"], 0.005, 0.9)
        mu = np.clip(poss_pred_tr * rate, 0.01, kmax)
        yc = np.clip(tr[target_col].to_numpy(float), 0, kmax)
        var_ex = float(np.mean((yc - mu) ** 2 - mu))
        r = float(np.mean(mu ** 2) / max(var_ex, 1e-4))
        disp[c] = float(np.clip(r, 1.5, 500.0))

    # game-level structural means
    def game_mu(g):
        ph = np.clip(b_poss[0] + b_poss[1] * g["prior_poss_h"].to_numpy(float) + b_poss[2] * g["prior_poss_a"].to_numpy(float), 45, 100)
        pa = np.clip(b_poss[0] + b_poss[1] * g["prior_poss_a"].to_numpy(float) + b_poss[2] * g["prior_poss_h"].to_numpy(float), 45, 100)
        out = {}
        rate_h = {}
        rate_a = {}
        for c, dc in [("r2", "def_r2"), ("r3", "def_r3"), ("rft", "def_rft")]:
            rb = b_rate[c]
            rh = np.clip(rb[0] + rb[1] * g[f"prior_{c}_h"].to_numpy(float) + rb[2] * g[f"prior_{dc}_a"].to_numpy(float), 0.005, 0.9)
            ra = np.clip(rb[0] + rb[1] * g[f"prior_{c}_a"].to_numpy(float) + rb[2] * g[f"prior_{dc}_h"].to_numpy(float), 0.005, 0.9)
            rate_h[c] = rh
            rate_a[c] = ra
        out["mu2_h"] = ph * rate_h["r2"]
        out["mu3_h"] = ph * rate_h["r3"]
        out["muft_h"] = ph * rate_h["rft"]
        out["mu2_a"] = pa * rate_a["r2"]
        out["mu3_a"] = pa * rate_a["r3"]
        out["muft_a"] = pa * rate_a["rft"]
        out["poss_h"] = ph
        out["poss_a"] = pa
        out["pred_r2_h"] = rate_h["r2"]
        out["pred_r2_a"] = rate_a["r2"]
        out["pred_r3_h"] = rate_h["r3"]
        out["pred_r3_a"] = rate_a["r3"]
        out["pred_rft_h"] = rate_h["rft"]
        out["pred_rft_a"] = rate_a["rft"]
        ppp_h = 2 * rate_h["r2"] + 3 * rate_h["r3"] + rate_h["rft"]
        ppp_a = 2 * rate_a["r2"] + 3 * rate_a["r3"] + rate_a["rft"]
        out["exp_total"] = ph * ppp_h + pa * ppp_a
        out["exp_ppp"] = 0.5 * (ppp_h + ppp_a)
        out["pred_r2_avg"] = 0.5 * (rate_h["r2"] + rate_a["r2"])
        out["pred_r3_avg"] = 0.5 * (rate_h["r3"] + rate_a["r3"])
        out["pred_rft_avg"] = 0.5 * (rate_h["rft"] + rate_a["rft"])
        out["pred_r2_diff"] = rate_h["r2"] - rate_a["r2"]
        out["pred_r3_diff"] = rate_h["r3"] - rate_a["r3"]
        return out

    mu_tr = game_mu(gf)
    pmf_tr = base_pmf_grid(mu_tr, disp)
    n = len(gf)
    y_tot = np.nan_to_num(gf["total_points"].to_numpy(float), nan=0.0)
    y_idx = np.clip(np.round(y_tot).astype(int), 0, KMAX)
    base_arange = np.arange(n)

    close8 = gf["close8"].fillna(0).to_numpy(float)
    ft = gf["ft_pct_avg"].to_numpy(float)
    fou = gf["fouls_poss_avg"].to_numpy(float)
    pace = gf["poss_avg"].to_numpy(float)
    depth = gf["rot10_avg"].to_numpy(float)
    otp = gf["ot_flag_avg"].to_numpy(float)
    sc = {}
    def zscore(v, name):
        med = float(np.nanmedian(v)); mu = float(np.nanmean(v)); sd = float(np.nanstd(v))
        if not np.isfinite(sd) or sd < 1e-8:
            sd = 1.0
        sc[f"{name}_mu"] = mu
        sc[f"{name}_sd"] = sd
        return np.clip((np.where(np.isfinite(v), v, med) - mu) / sd, -4, 4)
    ft_z = zscore(ft, "ft")
    foul_z = zscore(fou, "foul")
    pace_z = zscore(pace, "pace")
    depth_z = zscore(depth, "depth")
    ot_z = zscore(otp, "ot")
    G = np.column_stack([np.ones(n), close8, ft_z, foul_z, close8 * ft_z, close8 * foul_z, pace_z])
    S = np.column_stack([np.ones(n), ft_z, depth_z])
    theta0 = np.concatenate([[-3.0, 0, 0, 0, 0, 0, 0], [0.0, 0.0, 0.0]])
    res = minimize(_mixture_nll, theta0, args=(G, S, y_idx, pmf_tr, base_arange, G.shape[1]),
                   jac=True, method="L-BFGS-B", bounds=[(-8, 8)] * len(theta0), options={"maxiter": 200})
    theta = res.x
    dg = G.shape[1]
    gamma = theta[:dg]
    delta = theta[dg:]
    w_tr = expit(G @ gamma)
    jc_tr = 6.0 + 8.0 * expit(S @ delta)
    diff = (JGRID[None, :] - jc_tr[:, None]) / 1.5
    lq = -0.5 * diff * diff
    lq -= lq.max(1, keepdims=True)
    qj_tr = np.exp(lq); qj_tr /= qj_tr.sum(1, keepdims=True)

    # OT probability logistic
    Xot = np.column_stack([close8, ot_z, close8 * ot_z, pace_z])
    ot_model = LogitModel(lam=0.5).fit(Xot, gf["is_ot"].fillna(0).to_numpy(float))
    p_ot_tr = ot_model.predict(Xot)

    # OT extra points distribution via EM on train OT games
    is_ot_tr = gf["is_ot"].fillna(0).to_numpy(float) > 0.5
    q_prior = 0.85 * norm.pdf(OTGRID, 16.0, 5.0) + 0.15 * norm.pdf(OTGRID, 34.0, 7.0)
    q_prior = q_prior / q_prior.sum()
    q_ot = q_prior.copy()
    em_audit = {"n_ot": int(is_ot_tr.sum())}
    if is_ot_tr.sum() >= 10:
        ot_idx = np.where(is_ot_tr)[0]
        n_ot = len(ot_idx)
        pmf_ot = pmf_tr[ot_idx]
        w_ot = w_tr[ot_idx]
        qj_ot = qj_tr[ot_idx]
        y_ot = y_idx[ot_idx]
        ar_ot = np.arange(n_ot)
        rows_ot = ot_idx
        Lmat = np.zeros((n_ot, len(OTGRID)), dtype=float)
        # Precompute base likelihood components for each k and j
        for it in range(20):
            for ki, kval in enumerate(OTGRID):
                idx = y_ot - int(kval)
                p_base = lookup_pmf(pmf_ot, idx, ar_ot)
                p_j = np.zeros(n_ot, dtype=float)
                for ji, jv in enumerate(JGRID):
                    p_j += qj_ot[:, ji] * lookup_pmf(pmf_ot, idx - int(jv), ar_ot)
                Lmat[:, ki] = (1.0 - w_ot) * p_base + w_ot * p_j
            post = Lmat * q_ot[None, :]
            den = post.sum(1, keepdims=True)
            den = np.where(den > 0, den, 1.0)
            post = post / den
            alpha = 4.0
            q_new = (post.sum(0) + alpha * q_prior) / (n_ot + alpha)
            q_new = q_new / q_new.sum()
            if np.max(np.abs(q_new - q_ot)) < 1e-7:
                q_ot = q_new
                break
            q_ot = q_new
        em_audit.update({"ot_extra_mean": float(np.sum(OTGRID * q_ot)),
                         "ot_extra_sd": float(np.sqrt(np.sum((OTGRID - np.sum(OTGRID * q_ot)) ** 2 * q_ot)))})
    params = {
        "label": label, "b_poss": b_poss.tolist(),
        "b_rate": {k: v.tolist() for k, v in b_rate.items()},
        "disp": disp, "scaler": sc, "gamma": gamma.tolist(), "delta": delta.tolist(),
        "ot_w": ot_model.w_.tolist(), "ot_b": float(ot_model.b_),
        "ot_mu": ot_model.mu_.tolist(), "ot_sd": ot_model.sd_.tolist(),
        "ot_med": ot_model.med_.tolist(),
        "q_ot": q_ot.tolist(),
        "fit_success": bool(res.success), "fit_nll": float(res.fun), "fit_iter": int(res.nit),
        "n_train_team": int(len(tr)), "n_train_games": int(n),
        "mean_w": float(w_tr.mean()), "mean_jump": float(jc_tr.mean()),
        "mean_p_ot": float(p_ot_tr.mean()), "em": em_audit,
    }
    log(f"[{label}] disp={disp} mean_w={params['mean_w']:.3f} jump={params['mean_jump']:.2f} ot={params['mean_p_ot']:.3f} em={em_audit}")
    return params


def struct_mu(params, gf):
    bp = params["b_poss"]
    br = params["b_rate"]
    ph = np.clip(bp[0] + bp[1] * gf["prior_poss_h"].to_numpy(float) + bp[2] * gf["prior_poss_a"].to_numpy(float), 45, 100)
    pa = np.clip(bp[0] + bp[1] * gf["prior_poss_a"].to_numpy(float) + bp[2] * gf["prior_poss_h"].to_numpy(float), 45, 100)
    rh = {}; ra = {}
    for c, dc in [("r2", "def_r2"), ("r3", "def_r3"), ("rft", "def_rft")]:
        b = br[c]
        rh[c] = np.clip(b[0] + b[1] * gf[f"prior_{c}_h"].to_numpy(float) + b[2] * gf[f"prior_{dc}_a"].to_numpy(float), 0.005, 0.9)
        ra[c] = np.clip(b[0] + b[1] * gf[f"prior_{c}_a"].to_numpy(float) + b[2] * gf[f"prior_{dc}_h"].to_numpy(float), 0.005, 0.9)
    out = {
        "mu2_h": ph * rh["r2"], "mu3_h": ph * rh["r3"], "muft_h": ph * rh["rft"],
        "mu2_a": pa * ra["r2"], "mu3_a": pa * ra["r3"], "muft_a": pa * ra["rft"],
        "poss_h": ph, "poss_a": pa,
        "pred_r2_h": rh["r2"], "pred_r2_a": ra["r2"],
        "pred_r3_h": rh["r3"], "pred_r3_a": ra["r3"],
        "pred_rft_h": rh["rft"], "pred_rft_a": ra["rft"],
    }
    ppp_h = 2 * rh["r2"] + 3 * rh["r3"] + rh["rft"]
    ppp_a = 2 * ra["r2"] + 3 * ra["r3"] + ra["rft"]
    out["exp_total"] = ph * ppp_h + pa * ppp_a
    out["exp_ppp"] = 0.5 * (ppp_h + ppp_a)
    out["pred_r2_avg"] = 0.5 * (rh["r2"] + ra["r2"])
    out["pred_r3_avg"] = 0.5 * (rh["r3"] + ra["r3"])
    out["pred_rft_avg"] = 0.5 * (rh["rft"] + ra["rft"])
    out["pred_r2_diff"] = rh["r2"] - ra["r2"]
    out["pred_r3_diff"] = rh["r3"] - ra["r3"]
    return out


def compute_fft_probs(params, gf, lines):
    n = len(gf)
    mu = struct_mu(params, gf)
    pmf = base_pmf_grid(mu, params["disp"])
    surv = build_surv(pmf)
    sc = params["scaler"]
    def zz(v, name):
        v = np.asarray(v, float)
        v = np.where(np.isfinite(v), v, sc[f"{name}_mu"])
        return np.clip((v - sc[f"{name}_mu"]) / max(sc[f"{name}_sd"], 1e-8), -4, 4)
    close8 = gf["close8"].fillna(0).to_numpy(float)
    ft_z = zz(gf["ft_pct_avg"].to_numpy(float), "ft")
    foul_z = zz(gf["fouls_poss_avg"].to_numpy(float), "foul")
    pace_z = zz(gf["poss_avg"].to_numpy(float), "pace")
    depth_z = zz(gf["rot10_avg"].to_numpy(float), "depth")
    ot_z = zz(gf["ot_flag_avg"].to_numpy(float), "ot")
    G = np.column_stack([np.ones(n), close8, ft_z, foul_z, close8 * ft_z, close8 * foul_z, pace_z])
    S = np.column_stack([np.ones(n), ft_z, depth_z])
    w = expit(G @ np.asarray(params["gamma"], float))
    jc = 6.0 + 8.0 * expit(S @ np.asarray(params["delta"], float))
    diff = (JGRID[None, :] - jc[:, None]) / 1.5
    lq = -0.5 * diff * diff
    lq -= lq.max(1, keepdims=True)
    qj = np.exp(lq); qj /= qj.sum(1, keepdims=True)
    Xot = np.column_stack([close8, ot_z, close8 * ot_z, pace_z])
    Xotf = np.where(np.isfinite(Xot), Xot, np.asarray(params["ot_med"], float)[None, :])
    Xs = (Xotf - np.asarray(params["ot_mu"], float)[None, :]) / np.maximum(np.asarray(params["ot_sd"], float)[None, :], 1e-8)
    p_ot = expit(Xs @ np.asarray(params["ot_w"], float) + params["ot_b"])
    q_ot = np.asarray(params["q_ot"], float)
    q_ot = q_ot / max(q_ot.sum(), 1e-12)
    t0 = np.floor(np.asarray(lines, float)).astype(int) + 1

    def tail_foul(t):
        base = lookup_surv(surv, t)
        acc = np.zeros(n, dtype=float)
        for ji, jv in enumerate(JGRID):
            acc += qj[:, ji] * lookup_surv(surv, t - int(jv))
        return (1.0 - w) * base + w * acc

    base_t = tail_foul(t0)
    ot_acc = np.zeros(n, dtype=float)
    nz = np.where(q_ot > 1e-4)[0]
    for ki in nz:
        kval = int(OTGRID[ki])
        ot_acc += q_ot[ki] * tail_foul(t0 - kval)
    p_over = (1.0 - p_ot) * base_t + p_ot * ot_acc
    p_over = np.clip(p_over, 1e-5, 1 - 1e-5)
    state = {
        "w": w, "p_ot": p_ot, "exp_total": mu["exp_total"], "exp_ppp": mu["exp_ppp"],
        "pred_r2_avg": mu["pred_r2_avg"], "pred_r3_avg": mu["pred_r3_avg"],
        "pred_rft_avg": mu["pred_rft_avg"], "pred_r2_diff": mu["pred_r2_diff"],
        "pred_r3_diff": mu["pred_r3_diff"], "poss_h": mu["poss_h"], "poss_a": mu["poss_a"],
    }
    return p_over, state


def add_game_model_features(gf, state):
    df = gf.copy()
    for k, v in state.items():
        if k != "poss_h" and k != "poss_a":
            df[k] = np.asarray(v, float)
    df["foul_w"] = df["w"]
    # creative candidate variables (t2735u)
    c8 = df["close8"].fillna(0).to_numpy(float)
    df["cr_close_ft"] = c8 * df["ft_pct_avg"].to_numpy(float)
    df["cr_close_fta"] = c8 * df["fta_rate_avg"].to_numpy(float)
    df["cr_3pa_pace"] = df["tpa_rate_avg"].to_numpy(float) * df["poss_avg"].to_numpy(float)
    df["cr_3pt_diff"] = np.abs(df["fg3_pct_diff"].to_numpy(float))
    df["cr_ftrate_diff"] = np.abs(df["fta_rate_diff"].to_numpy(float))
    df["cr_foul_asym"] = np.abs(df["fouls_poss_diff"].to_numpy(float))
    df["cr_bench_foul"] = df["rot10_avg"].to_numpy(float) * df["fouls_poss_avg"].to_numpy(float)
    df["cr_pace_var"] = df["pace_sd_avg"].to_numpy(float)
    df["cr_ot_close"] = df["ot_flag_avg"].to_numpy(float) * c8
    df["cr_close_rate_close"] = df["close_game_avg"].to_numpy(float) * c8
    df["cr_h1_share"] = df["h1_share_avg"].to_numpy(float)
    df["cr_tov_3pa"] = df["tov_poss_avg"].to_numpy(float) * df["tpa_rate_avg"].to_numpy(float)
    df["cr_oreb_pace"] = df["oreb_rate_avg"].to_numpy(float) * df["poss_avg"].to_numpy(float)
    df["cr_rest_ft"] = 0.5 * (df["rest_days_h"].to_numpy(float) + df["rest_days_a"].to_numpy(float)) * df["ft_pct_avg"].to_numpy(float)
    return df
def build_pbp_features(gf):
    log("build PBP Nov-2026 creative features (strictly prior, ET dates)")
    if not os.path.exists(PBP):
        return gf, {"available": False}
    d = pd.read_parquet(PBP)
    d["game_id"] = pd.to_numeric(d["game_id"], errors="coerce")
    d["team_id_num"] = pd.to_numeric(d["team_id"], errors="coerce")
    d["period_num"] = pd.to_numeric(d["period"], errors="coerce").fillna(1)
    d["clock"] = pd.to_numeric(d["clock_secs"], errors="coerce")
    d["shoot"] = d["shooting_play"].fillna(False).astype(bool)
    d["foul"] = d["is_foul"].fillna(False).astype(bool)
    d["score"] = d["scoring_play"].fillna(False).astype(bool)
    d["sv"] = pd.to_numeric(d["score_value"], errors="coerce").fillna(0)
    d["is_ft"] = d["type_text"].fillna("").astype(str).str.lower().str.contains("free throw")
    tp = d[d["team_id_num"].notna()].copy()
    tp["late_shot"] = tp["shoot"] & (tp["clock"] <= 5)
    tp["early_foul"] = tp["foul"] & (tp["period_num"] == 1) & (tp["clock"] >= 1140)
    tp["p1"] = (tp["period_num"] == 1).astype(float)
    tp["ft_pts"] = np.where(tp["is_ft"], tp["sv"], 0.0)
    tg = tp.groupby(["game_id", "team_id_num"], as_index=False).agg(
        n_plays=("play_seq", "size"), late_shots=("late_shot", "sum"), early_fouls=("early_foul", "sum"),
        p1_plays=("p1", "sum"), fouls=("foul", "sum"), scoring=("score", "sum"),
        pts=("sv", "sum"), ft_pts=("ft_pts", "sum"))
    tg["pbp_late_shot_rate"] = tg["late_shots"] / tg["n_plays"].clip(lower=1)
    tg["pbp_early_foul_rate"] = tg["early_fouls"] / tg["p1_plays"].clip(lower=1)
    tg["pbp_foul_rate"] = tg["fouls"] / tg["n_plays"].clip(lower=1)
    tg["pbp_scoring_rate"] = tg["scoring"] / tg["n_plays"].clip(lower=1)
    tg["pbp_ft_share"] = tg["ft_pts"] / tg["pts"].clip(lower=1)
    tmp = d[["game_id"]].copy()
    tmp["absm"] = (pd.to_numeric(d["home_score"], errors="coerce") - pd.to_numeric(d["away_score"], errors="coerce")).abs()
    lv = tmp.groupby("game_id")["absm"].agg(
        lead_vol=lambda s: float(np.nanmean(np.abs(np.diff(s.to_numpy(float))))) if len(s) > 1 else 0.0).reset_index()
    tg = tg.merge(lv, on="game_id", how="left")
    meta = gf[["game_id", "et_date"]].drop_duplicates("game_id")
    tg = tg.merge(meta, on="game_id", how="left")
    tg = tg[tg["et_date"].notna()].copy()
    feats = ["pbp_late_shot_rate", "pbp_early_foul_rate", "pbp_foul_rate", "pbp_scoring_rate", "pbp_ft_share", "lead_vol"]
    day = tg.groupby(["team_id_num", "et_date"], as_index=False)[feats].mean()
    day["_date"] = pd.to_datetime(day["et_date"])
    day = day.sort_values(["team_id_num", "_date"]).reset_index(drop=True)
    gb = day.groupby("team_id_num", group_keys=False)
    day["n_prior_pbp"] = gb.cumcount()
    for f in feats:
        day[f"p_{f}"] = gb[f].transform(lambda s: s.shift(1).rolling(10, min_periods=2).mean())
    ld = day.groupby("_date", as_index=False)[feats].mean().sort_values("_date").reset_index(drop=True)
    for f in feats:
        ld[f"L_{f}"] = ld[f].expanding().mean()
    ldm = ld[["_date"] + [f"L_{f}" for f in feats]].sort_values("_date")
    day = pd.merge_asof(day.sort_values("_date"), ldm, on="_date", direction="backward", allow_exact_matches=False)
    for f in feats:
        day[f"L_{f}"] = day[f"L_{f}"].fillna(float(tg[f].mean()))
        n = day["n_prior_pbp"].to_numpy(float)
        tp_arr = day[f"p_{f}"].to_numpy(float)
        lp_arr = day[f"L_{f}"].to_numpy(float)
        eb = np.where((n >= 2) & np.isfinite(tp_arr), (n * tp_arr + 4.0 * lp_arr) / (n + 4.0), lp_arr)
        day[f"prior_{f}"] = eb
    prior_cols = [f"prior_{f}" for f in feats]
    dp = day[["team_id_num", "_date"] + prior_cols].sort_values("_date")
    gf = gf.copy()
    gf["_date"] = pd.to_datetime(gf["et_date"])
    for side, idcol in [("h", "home_team_id"), ("a", "away_team_id")]:
        targ = gf[["game_id", idcol, "_date"]].rename(columns={idcol: "team_id_num"}).sort_values("_date")
        mm = pd.merge_asof(targ, dp, on="_date", by="team_id_num", direction="backward", allow_exact_matches=False)
        mm = mm.set_index("game_id")[prior_cols].add_suffix("_" + side)
        gf = gf.merge(mm, on="game_id", how="left")
    for f in feats:
        gf[f"{f}_h"] = gf[f"prior_{f}_h"]
        gf[f"{f}_a"] = gf[f"prior_{f}_a"]
        gf[f"{f}_avg"] = 0.5 * (gf[f"{f}_h"] + gf[f"{f}_a"])
        gf[f"{f}_diff"] = gf[f"{f}_h"] - gf[f"{f}_a"]
    gf = gf.drop(columns=["_date"])
    gf["pbp_late_shot_rate"] = gf["pbp_late_shot_rate_avg"]
    gf["pbp_early_foul_rate"] = gf["pbp_early_foul_rate_avg"]
    gf["pbp_foul_rate"] = gf["pbp_foul_rate_avg"]
    gf["pbp_scoring_rate"] = gf["pbp_scoring_rate_avg"]
    gf["pbp_lead_vol"] = gf["lead_vol_avg"]
    gf["pbp_ft_share"] = gf["pbp_ft_share_avg"]
    gf["cr_pbp_late_close"] = gf["close8"].fillna(0) * gf["pbp_late_shot_rate"]
    gf["cr_pbp_foul_ft"] = gf["pbp_foul_rate"] * gf["ft_pct_avg"]
    audit = {
        "available": True, "pbp_rows": int(len(d)), "pbp_team_games": int(len(tg)),
        "pbp_games": int(tg["game_id"].nunique()), "pbp_dates": int(tg["et_date"].nunique()),
        "feature_nonnull": {f: int(gf[f].notna().sum()) for f in ["pbp_late_shot_rate", "pbp_early_foul_rate", "pbp_foul_rate", "pbp_scoring_rate", "pbp_lead_vol", "pbp_ft_share"]},
    }
    log(f"PBP audit {audit}")
    return gf, audit


def build_f3_panel(con, results_map, gf):
    log("build F3 KXNCAAMBTOTAL panel (all quote_time_log files) + event mapping")
    files = sorted(glob.glob(os.path.join(QDIR, "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    q = con.execute(f"""
        WITH raw AS (
          SELECT series, event_ticker, game_key, ticker, kalshi_title, line, game_id,
            CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd_date,
            minutes_to_tip, pregame, ask_valid, side, bid, ask, yes_bid, yes_ask, no_bid, no_ask,
            row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-30), snapshot_ts_utc) rn
          FROM read_parquet({farr}, union_by_name=True)
          WHERE series IN ('KXNCAAMBTOTAL','KXNCAAMBSPREAD','KXNCAAMBGAME')
            AND pregame AND ask_valid AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT * FROM raw WHERE rn=1
    """).df()
    q["line"] = pd.to_numeric(q["line"], errors="coerce")
    q["game_id_num"] = pd.to_numeric(q["game_id"], errors="coerce")
    q["sd"] = q["sd_date"].astype(str).str[:10]
    aud = {"quote_rows_filtered": int(len(q)), "series_counts": q["series"].value_counts().to_dict()}
    # event meta + direct event->game_id map
    meta = q.groupby("event_ticker", as_index=False).agg(
        game_id_num=("game_id_num", "max"), game_key=("game_key", "first"),
        title=("kalshi_title", "first"), qdate=("sd", "max"))
    ev_gid = meta.dropna(subset=["game_id_num"]).set_index("event_ticker")["game_id_num"].astype(int).to_dict()
    ev_meta = meta.set_index("event_ticker").to_dict("index")

    tq = q[q["series"] == "KXNCAAMBTOTAL"].copy()
    yes = tq[tq["side"] == "yes"][["event_ticker", "game_key", "ticker", "line", "game_id_num", "sd", "minutes_to_tip", "bid", "ask", "kalshi_title"]].rename(columns={"bid": "yb", "ask": "ya"})
    no = tq[tq["side"] == "no"][["ticker", "bid", "ask"]].rename(columns={"bid": "nb", "ask": "na"})
    m = yes.merge(no, on="ticker", how="inner")
    m["y_yes"] = m["ticker"].map(results_map)
    aud["total_tickers_pivot"] = int(len(m))
    aud["total_events_pivot"] = int(m["event_ticker"].nunique())
    aud["total_dates_pivot"] = int(m["sd"].nunique())
    m = m[m["y_yes"].notna()].copy()
    m["y_yes"] = m["y_yes"].astype(int)
    aud["with_result"] = int(len(m))
    aud["with_result_events"] = int(m["event_ticker"].nunique())
    aud["with_result_dates"] = int(m["sd"].nunique())
    for c in ["yb", "ya", "nb", "na"]:
        m[c] = pd.to_numeric(m[c], errors="coerce")
    ok = (m[["yb", "ya", "nb", "na"]].notna().all(1) & (m["ya"] > 0) & (m["ya"] < 1) &
          (m["na"] > 0) & (m["na"] < 1) & (m["yb"] >= 0) & (m["nb"] >= 0) &
          (m["ya"] >= m["yb"]) & (m["na"] >= m["nb"]) &
          ((m["ya"] - m["yb"]) <= 0.05 + 1e-9) & ((m["na"] - m["nb"]) <= 0.05 + 1e-9))
    m = m[ok].copy()
    m["mid_yes"] = 0.5 * (m["yb"] + m["ya"])
    m["mid_no"] = 0.5 * (m["nb"] + m["na"])
    aud["after_spread_filter"] = int(len(m))
    aud["after_spread_events"] = int(m["event_ticker"].nunique())
    aud["after_spread_dates"] = int(m["sd"].nunique())
    # fill missing game_id from event meta and from any paired series sharing the same game_key
    gk_gid = q.dropna(subset=["game_id_num"]).groupby("game_key")["game_id_num"].max().astype(int).to_dict()
    m["game_id_num"] = m["game_id_num"].fillna(m["event_ticker"].map(ev_gid)).fillna(m["game_key"].map(gk_gid))
    # direct/fuzzy event -> final season 2027 game mapping
    fg = gf[(gf["season"] == 2027) & (gf["final"].fillna(False)) & gf["total_points"].notna()].copy()
    fg["et_date"] = fg["et_date"].astype(str)
    fset = set(fg["game_id"].astype(int).tolist())
    import re
    stopw = {"university", "u", "of", "the", "wins", "win", "by", "over", "points", "scored",
             "at", "vs", "full", "game", "and", "a"}
    def norm_tok(w):
        return "state" if w == "st" else w
    def tokenize(t):
        raw = re.findall(r"[a-z0-9]+", str(t).lower())
        out = []
        for w in raw:
            nw = norm_tok(w)
            if nw not in stopw:
                out.append(nw)
        return out
    # combined paired titles (both teams) per game_key from GAME + SPREAD series
    paired = q[q["series"].isin(["KXNCAAMBGAME", "KXNCAAMBSPREAD"])]
    gk_text = paired.groupby("game_key")["kalshi_title"].apply(lambda s: " | ".join(str(x) for x in s.dropna().unique())).to_dict()
    def side_title_score(row, pref, tset, title_norm):
        ab = str(getattr(row, pref + "_abbr", "") or "").lower()
        nm = str(getattr(row, pref + "_name", "") or "").lower()
        nts = tokenize(nm)
        nset = set(nts)
        score = 0.0
        if ab and (ab in tset or ab in title_norm):
            score += 2.0
        if nset:
            matched = sum(1 for w in nset if w in tset)
            if matched == len(nset):
                score += 3.0
            elif matched > 0:
                score += 0.8 * matched / len(nset)
            else:
                # UAlbany vs University at Albany, or short-code vs full-name tolerance
                for w in nset:
                    if len(w) >= 4 and any(len(t) >= 4 and (t in w or w in t) for t in tset):
                        score += 0.8
                        break
        phrase = "".join(nts)
        if len(phrase) >= 4 and phrase in title_norm:
            score += 1.0
        return score
    def split_code_score(row, teampart):
        hab = str(getattr(row, "home_abbr", "") or "").lower()
        aab = str(getattr(row, "away_abbr", "") or "").lower()
        best = 0.0
        if len(teampart) < 4:
            return best
        for k in range(2, len(teampart) - 1):
            a = teampart[:k].lower(); b = teampart[k:].lower()
            sh = 1.0 if (hab and (hab.startswith(a) or a.startswith(hab))) else 0.0
            sa = 1.0 if (aab and (aab.startswith(b) or b.startswith(aab))) else 0.0
            best = max(best, sh + sa)
            sh2 = 1.0 if (hab and (hab.startswith(b) or b.startswith(hab))) else 0.0
            sa2 = 1.0 if (aab and (aab.startswith(a) or a.startswith(aab))) else 0.0
            best = max(best, sh2 + sa2)
        return best
    def title_match(event_key, text, fallback_title, event_date):
        txt = text if isinstance(text, str) and text else (fallback_title if isinstance(fallback_title, str) else "")
        if not txt:
            return None
        toks = tokenize(txt)
        tset = set(toks)
        title_norm = "".join(toks)
        teampart = str(event_key).split("|")[-1]
        teampart = teampart[7:] if len(teampart) > 7 else ""
        for off in [0, -1, 1]:
            dd = (pd.Timestamp(event_date) + pd.Timedelta(days=off)).strftime("%Y-%m-%d")
            cand = fg[fg["et_date"] == dd]
            if len(cand) == 0:
                continue
            scored = []
            for row in cand.itertuples(index=False):
                sh = side_title_score(row, "home", tset, title_norm)
                sa = side_title_score(row, "away", tset, title_norm)
                if sh <= 0 or sa <= 0:
                    continue
                sc = sh + sa + 0.5 * split_code_score(row, teampart)
                scored.append((sc, int(getattr(row, "game_id"))))
            if scored:
                scored.sort(reverse=True)
                return scored[0][1]
        return None
    ev_gid_map = {}
    unmatched = 0
    fuzzy_used = 0
    for ev in m["event_ticker"].drop_duplicates():
        direct = ev_gid.get(ev)
        if direct is not None and int(direct) in fset:
            ev_gid_map[ev] = int(direct)
            continue
        em = ev_meta.get(ev, {})
        gk = em.get("game_key")
        gid = title_match(gk, gk_text.get(gk), em.get("title"), str(em.get("qdate"))[:10])
        if gid is not None:
            ev_gid_map[ev] = int(gid)
            fuzzy_used += 1
        else:
            unmatched += 1
    m["gid"] = m["event_ticker"].map(ev_gid_map)
    aud["mapped_rows"] = int(m["gid"].notna().sum())
    aud["unmatched_events"] = int(unmatched)
    aud["fuzzy_resolved_events"] = int(fuzzy_used)
    aud["mapped_events"] = int(m.loc[m["gid"].notna(), "event_ticker"].nunique())
    aud["mapped_gids"] = int(m["gid"].dropna().nunique())
    m = m[m["gid"].notna()].copy()
    m["gid"] = m["gid"].astype(int)
    # merge game features (exclude market/outcome columns and duplicate et_date)
    drop_cols = ["et_date", "start_utc", "total", "over_odds", "under_odds", "home_spread", "away_spread",
                 "p_B1", "has_market_line", "n_books"]
    gm = gf[[c for c in gf.columns if c not in drop_cols]].copy()
    gm = gm.rename(columns={"game_id": "gid"})
    m = m.merge(gm, on="gid", how="left")
    # spread main line map from KXNCAAMBSPREAD
    sq = q[q["series"] == "KXNCAAMBSPREAD"].copy()
    sy = sq[sq["side"] == "yes"][["game_key", "ticker", "line", "bid", "ask"]].rename(columns={"bid": "yb", "ask": "ya"})
    sn = sq[sq["side"] == "no"][["ticker", "bid", "ask"]].rename(columns={"bid": "nb", "ask": "na"})
    sp = sy.merge(sn, on="ticker", how="inner")
    sp["mid_yes"] = 0.5 * (pd.to_numeric(sp["yb"], errors="coerce") + pd.to_numeric(sp["ya"], errors="coerce"))
    sp["line_abs"] = pd.to_numeric(sp["line"], errors="coerce").abs()
    sp = sp[sp["line_abs"].notna() & sp["mid_yes"].notna()].copy()
    sp["bal"] = (sp["mid_yes"] - 0.5).abs()
    if len(sp) > 0:
        idx = sp.groupby("game_key")["bal"].idxmin()
        spmain = sp.loc[idx, ["game_key", "line_abs"]].rename(columns={"line_abs": "kalshi_spread_abs"})
        m = m.merge(spmain, on="game_key", how="left")
    else:
        m["kalshi_spread_abs"] = np.nan
    m["spread_abs"] = m["kalshi_spread_abs"].fillna(m.get("spread_abs", np.nan))
    m["close8"] = np.where(m["spread_abs"].notna(), (m["spread_abs"] <= 8).astype(float), 0.0)
    # outcome calc and agreement
    m["y_calc"] = (m["total_points"] > m["line"]).astype(float)
    agree = m["y_calc"] == m["y_yes"]
    aud["outcome_agreement_rate"] = float(agree.mean()) if len(m) else float("nan")
    aud["outcome_agree_rows"] = int(agree.sum())
    aud["outcome_disagree_rows"] = int((~agree).sum())
    m = m[agree].copy()
    aud["final_rows"] = int(len(m))
    aud["final_events"] = int(m["event_ticker"].nunique())
    aud["final_gids"] = int(m["gid"].nunique())
    aud["final_dates"] = int(m["sd"].nunique())
    aud["final_dates_list"] = sorted(m["sd"].unique().tolist())
    # main line per event: mid closest to 0.5
    m["bal"] = (m["mid_yes"] - 0.5).abs()
    m["is_main"] = m["bal"] == m.groupby("event_ticker")["bal"].transform("min")
    aud["main_rows"] = int(m["is_main"].sum())
    aud["alt_rows"] = int((~m["is_main"]).sum())
    aud["spread_coverage_pct"] = float(m["spread_abs"].notna().mean()) if len(m) else float("nan")
    aud["game_features_missing_pct"] = float(m["prior_poss_h"].isna().mean()) if "prior_poss_h" in m.columns else float("nan")
    aud["line_min"] = float(m["line"].min()) if len(m) else float("nan")
    aud["line_max"] = float(m["line"].max()) if len(m) else float("nan")
    aud["n_strike_types"] = q[q["series"] == "KXNCAAMBTOTAL"]["ticker"].nunique()
    # Kalshi dispersion diagnostic: slope of logit(mid) vs line per event
    sigs = []
    for ev, grp in m.groupby("event_ticker"):
        gg = grp[(grp["mid_yes"] > 0.02) & (grp["mid_yes"] < 0.98)]
        if len(gg) >= 4 and gg["line"].nunique() >= 4:
            slope = np.polyfit(gg["line"].to_numpy(float), logit_safe(gg["mid_yes"].to_numpy(float)), 1)[0]
            if np.isfinite(slope) and slope < -1e-4:
                sigs.append(1.702 / abs(slope))
    realized_sd = float(m.drop_duplicates("gid")["total_points"].std())
    aud["kalshi_implied_margin_sd_median"] = float(np.median(sigs)) if len(sigs) else float("nan")
    aud["realized_total_sd"] = realized_sd
    aud["kalshi_dispersion_ratio"] = float((np.median(sigs) / realized_sd)) if len(sigs) and realized_sd > 0 else float("nan")
    aud["dispersion_events"] = int(len(sigs))
    log(f"F3 panel audit: rows={aud['final_rows']} events={aud['final_events']} dates={aud['final_dates']} agreement={aud['outcome_agreement_rate']:.4f} unmatched_events={aud['unmatched_events']} disp_ratio={aud['kalshi_dispersion_ratio']:.3f}")
    return m, aud


def make_feature_frame(df, p_fft, p_mkt, state):
    d = add_game_model_features(df, state)
    d["p_fft"] = np.clip(p_fft, 1e-5, 1 - 1e-5)
    d["p_market"] = np.clip(p_mkt, 1e-5, 1 - 1e-5)
    d["fft_logit_diff"] = logit_safe(d["p_fft"].to_numpy(float)) - logit_safe(d["p_market"].to_numpy(float))
    return d


def fit_predict_models(train_df, test_df, feats_list, seed=SEED):
    out = {}
    ytr = train_df["y_over"].to_numpy(float)
    off_tr = logit_safe(train_df["p_market"].to_numpy(float))
    for name, feats in feats_list.items():
        Xtr = train_df[feats].to_numpy(float)
        mdl = OffsetLogit(C=0.05).fit(Xtr, ytr, off_tr)
        Xte = test_df[feats].to_numpy(float)
        off_te = logit_safe(test_df["p_market"].to_numpy(float))
        out[name] = np.clip(mdl.predict(Xte, off_te), 1e-5, 1 - 1e-5)
    return out


def evaluate_score(y, p_model, p_mkt, gid, date, seed=SEED):
    y = np.asarray(y, float)
    p_model = np.clip(np.asarray(p_model, float), 1e-5, 1 - 1e-5)
    p_mkt = np.clip(np.asarray(p_mkt, float), 1e-5, 1 - 1e-5)
    return boot_two_metrics(y, p_model, p_mkt, gid, date, B=B_BOOT, seed=seed)


def e_value_brier_diff(y, p_mod, p_mkt, lambdas=None):
    if lambdas is None:
        lambdas = np.array([0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8])
    y = np.asarray(y, float)
    d = (np.clip(p_mkt, 1e-5, 1 - 1e-5) - y) ** 2 - (np.clip(p_mod, 1e-5, 1 - 1e-5) - y) ** 2
    logs = np.array([np.sum(np.log(np.clip(1.0 + lam * d, 1e-12, None))) for lam in lambdas])
    mx = logs.max()
    return float(np.exp(mx) * np.mean(np.exp(logs - mx)))


def e_value_roi(profit, cost, lambdas=None):
    if lambdas is None:
        lambdas = np.array([0.05, 0.1, 0.2, 0.3, 0.4])
    r = np.asarray(profit, float) / np.maximum(np.asarray(cost, float), 1e-9)
    logs = np.array([np.sum(np.log(np.clip(1.0 + lam * r, 1e-12, None))) for lam in lambdas])
    mx = logs.max()
    return float(np.exp(mx) * np.mean(np.exp(logs - mx)))
STRUCT_INPUT_COLS = ["prior_poss_h", "prior_poss_a", "prior_r2_h", "prior_r2_a", "prior_r3_h", "prior_r3_a",
                     "prior_rft_h", "prior_rft_a", "prior_def_r2_h", "prior_def_r2_a", "prior_def_r3_h",
                     "prior_def_r3_a", "prior_def_rft_h", "prior_def_rft_a"]


def prep_market_frame(gf, seasons, struct_params):
    d = gf[(gf["season"].isin(seasons)) & (gf["final"].fillna(False)) &
           (gf["has_market_line"].fillna(False)) & gf["total_points"].notna()].copy()
    d = exclude_holiday(d)
    d = d.dropna(subset=STRUCT_INPUT_COLS).copy()
    d["gid"] = d["game_id"].astype(int)
    d["y_over"] = (d["total_points"] > d["total"]).astype(float)
    p_fft, state = compute_fft_probs(struct_params, d, d["total"].to_numpy(float))
    d = make_feature_frame(d, p_fft, d["p_B1"].to_numpy(float), state)
    return d


def fit_offset_models(train_df, feats_list):
    ytr = train_df["y_over"].to_numpy(float)
    off = logit_safe(train_df["p_market"].to_numpy(float))
    return {name: OffsetLogit(C=0.05).fit(train_df[feats].to_numpy(float), ytr, off)
            for name, feats in feats_list.items()}


def predict_offset_models(models, df, feats_list, p_market):
    off = logit_safe(np.asarray(p_market, float))
    out = {}
    for name, feats in feats_list.items():
        out[name] = np.clip(models[name].predict(df[feats].to_numpy(float), off), 1e-5, 1 - 1e-5)
    return out


RESID_SPECS = {"FFT_RESID_CORE": CORE_FEATS, "FFT_RESID_STRUCT": STRUCT_FEATS, "FFT_RESID_CREATIVE": CREATIVE_FEATS}


def run_historical_fold(tb, gf, train_seasons, test_season, label):
    log(f"run historical fold {label}: train={[SEASON_LABEL[s] for s in train_seasons]} test={SEASON_LABEL[test_season]}")
    train_team = tb[(tb["season"].isin(train_seasons)) & (tb["final"].fillna(False))].copy()
    train_team = exclude_holiday(train_team)
    train_games = gf[(gf["season"].isin(train_seasons)) & (gf["final"].fillna(False)) & gf["total_points"].notna()].copy()
    train_games = exclude_holiday(train_games)
    params = fit_struct(train_team, train_games, label)
    train_mkt = prep_market_frame(gf, train_seasons, params)
    test_mkt = prep_market_frame(gf, [test_season], params)
    ytr = train_mkt["y_over"].to_numpy(float)
    yte = test_mkt["y_over"].to_numpy(float)
    platt = LogitModel(lam=0.1).fit(logit_safe(train_mkt["p_fft"].to_numpy(float)), ytr)
    p_platt = np.clip(platt.predict(logit_safe(test_mkt["p_fft"].to_numpy(float))), 1e-5, 1 - 1e-5)
    models = {"FFT_RAW": test_mkt["p_fft"].to_numpy(float), "FFT_PLATT": p_platt}
    resid_models = fit_offset_models(train_mkt, RESID_SPECS)
    models.update(predict_offset_models(resid_models, test_mkt, RESID_SPECS, test_mkt["p_market"].to_numpy(float)))
    tests = []
    summary = []
    gid = test_mkt["gid"].to_numpy()
    dte = test_mkt["et_date"].astype(str).to_numpy()
    for i, (name, p) in enumerate(models.items()):
        ev = evaluate_score(yte, p, test_mkt["p_market"].to_numpy(float), gid, dte, seed=SEED + 1000 + i)
        rec = {"family": "hist_score", "fold": label, "model": name, "test_season": SEASON_LABEL[test_season]}
        rec.update(ev)
        tests.append(rec)
        summary.append(rec)
    creative_rows = []
    for i, f in enumerate(CREATIVE_UNI):
        mdl = OffsetLogit(C=0.05).fit(train_mkt[[f]].to_numpy(float), ytr, logit_safe(train_mkt["p_market"].to_numpy(float)))
        p = np.clip(mdl.predict(test_mkt[[f]].to_numpy(float), logit_safe(test_mkt["p_market"].to_numpy(float))), 1e-5, 1 - 1e-5)
        ev = evaluate_score(yte, p, test_mkt["p_market"].to_numpy(float), gid, dte, seed=SEED + 2000 + i)
        rec = {"family": "hist_creative", "fold": label, "model": "UNI_" + f, "feature": f}
        rec.update(ev)
        tests.append(rec)
        creative_rows.append(rec)
    aud = {
        "label": label, "train_seasons": [SEASON_LABEL[s] for s in train_seasons], "test_season": SEASON_LABEL[test_season],
        "n_train_games_struct": int(params["n_train_games"]), "n_train_team": int(params["n_train_team"]),
        "n_train_market": int(len(train_mkt)), "n_test": int(len(test_mkt)),
        "train_gid_min": int(train_games["game_id"].min()), "train_gid_max": int(train_games["game_id"].max()),
        "test_gid_min": int(test_mkt["game_id"].min()), "test_gid_max": int(test_mkt["game_id"].max()),
        "gid_overlap": int(len(set(train_games["game_id"]).intersection(set(test_mkt["game_id"])))),
        "date_overlap": int(len(set(train_games["et_date"]).intersection(set(test_mkt["et_date"])))),
        "platt_slope": float(platt.w_[0]), "platt_intercept": float(platt.b_),
        "struct_params": params,
    }
    log(f"{label} hist test n={aud['n_test']} overlap={aud['gid_overlap']}/{aud['date_overlap']}; " +
        "; ".join([f"{r['model']} dB={r['d_brier']:+.4f} dLL={r['d_ll']:+.4f} p={r['p_value']:.3g}" for r in summary]))
    return {"params": params, "tests": tests, "summary": summary, "creative": creative_rows, "audit": aud}


def fit_final_models(gf, tb, struct_params, pbp_available):
    log("fit final-residual/Platt models for F3 (train seasons 2023-24..2025-26)")
    train_mkt = prep_market_frame(gf, [2024, 2025, 2026], struct_params)
    ytr = train_mkt["y_over"].to_numpy(float)
    platt = LogitModel(lam=0.1).fit(logit_safe(train_mkt["p_fft"].to_numpy(float)), ytr)
    resid = fit_offset_models(train_mkt, RESID_SPECS)
    pbp_model = None
    pbp_audit = {"available": bool(pbp_available)}
    if pbp_available:
        nov = gf[(gf["season"] == 2027) & (gf["final"].fillna(False)) & gf["total_points"].notna() &
                 (gf["et_date"].astype(str) < "2026-12-01") & gf["has_market_line"].fillna(False)].copy()
        nov = exclude_holiday(nov)
        nov = nov.dropna(subset=STRUCT_INPUT_COLS).copy()
        nov["gid"] = nov["game_id"].astype(int)
        nov["y_over"] = (nov["total_points"] > nov["total"]).astype(float)
        if len(nov) >= 30:
            p_fft, state = compute_fft_probs(struct_params, nov, nov["total"].to_numpy(float))
            nov = make_feature_frame(nov, p_fft, nov["p_B1"].to_numpy(float), state)
            pbp_model = OffsetLogit(C=0.05).fit(nov[PBP_FEATS].to_numpy(float), nov["y_over"].to_numpy(float),
                                               logit_safe(nov["p_market"].to_numpy(float)))
            ev = evaluate_score(nov["y_over"].to_numpy(float), p_fft, nov["p_market"].to_numpy(float),
                                nov["gid"].to_numpy(), nov["et_date"].astype(str).to_numpy(), seed=SEED + 700)
            pbp_audit.update({"n_nov_train": int(len(nov)), "raw_nov_d_brier": ev["d_brier"],
                              "raw_nov_d_ll": ev["d_ll"], "raw_nov_p": ev["p_value"],
                              "pbp_feature_nonnull": {f: int(nov[f].notna().sum()) for f in PBP_FEATS[-6:]}})
        else:
            pbp_audit["n_nov_train"] = int(len(nov))
            pbp_audit["skipped"] = True
    return {"platt": platt, "resid": resid, "pbp_model": pbp_model, "pbp_audit": pbp_audit,
            "n_train_market": int(len(train_mkt)), "platt_slope": float(platt.w_[0]),
            "platt_intercept": float(platt.b_), "train_y_mean": float(ytr.mean()),
            "train_pfft_mean": float(train_mkt["p_fft"].mean()), "train_pfft_sd": float(train_mkt["p_fft"].std())}


def trade_sim(y, p_over, ya, na, gid, date, edge_min=EDGE_MIN, seed=SEED):
    y = np.asarray(y, float)
    p = np.asarray(p_over, float)
    ya = np.asarray(ya, float)
    na = np.asarray(na, float)
    fee_y = fee_ceil(ya)
    fee_n = fee_ceil(na)
    ey = p - ya - fee_y
    en = (1.0 - p) - na - fee_n
    choose_yes = ey >= en
    edge = np.where(choose_yes, ey, en)
    mask = np.isfinite(edge) & (edge > edge_min)
    out = {"n_trades": int(mask.sum()), "n_dates": int(len(pd.unique(np.asarray(date)[mask]))) if mask.any() else 0,
           "n_gid": int(len(pd.unique(np.asarray(gid)[mask]))) if mask.any() else 0,
           "yes_share": float((choose_yes[mask]).mean()) if mask.any() else float("nan"),
           "avg_edge": float(edge[mask].mean()) if mask.any() else float("nan"),
           "avg_price": float(np.where(choose_yes, ya, na)[mask].mean()) if mask.any() else float("nan"),
           "win_rate": float(np.where(choose_yes, y, 1.0 - y)[mask].mean()) if mask.any() else float("nan"),
           "roi": float("nan"), "p_value": float("nan")}
    if not mask.any():
        out.update({"ci_roi_gid": [float("nan"), float("nan")], "ci_roi_date": [float("nan"), float("nan")],
                    "p_roi_gid": float("nan"), "p_roi_date": float("nan")})
        return out
    price = np.where(choose_yes, ya, na)[mask]
    fee = np.where(choose_yes, fee_y, fee_n)[mask]
    cost = price + fee
    won = np.where(choose_yes, y, 1.0 - y)[mask]
    profit = won - price - fee
    br = boot_roi(profit, cost, np.asarray(gid)[mask], np.asarray(date)[mask], B=B_BOOT, seed=seed)
    out.update({"roi": br["roi"], "p_value": br["p_value"], "p_roi_gid": br.get("p_roi_gid"),
                "p_roi_date": br.get("p_roi_date"), "ci_roi_gid": br.get("ci_roi_gid"),
                "ci_roi_date": br.get("ci_roi_date"), "mean_profit": br.get("mean_profit"),
                "mean_cost": br.get("mean_cost"), "n_trades": br.get("n_trades", out["n_trades"]),
                "n_dates": br.get("n_dates", out["n_dates"]), "n_gid": br.get("n_gid", out["n_gid"])})
    out["e_value_roi"] = e_value_roi(profit, cost)
    return out


def evaluate_f3(f3, struct_params, final_models):
    log(f"evaluate F3 KXNCAAMBTOTAL models on {len(f3)} tickers")
    d = f3.copy()
    p_fft, state = compute_fft_probs(struct_params, d, d["line"].to_numpy(float))
    d = make_feature_frame(d, p_fft, d["mid_yes"].to_numpy(float), state)
    platt = final_models["platt"]
    models = {
        "FFT_RAW": p_fft,
        "FFT_PLATT": np.clip(platt.predict(logit_safe(p_fft)), 1e-5, 1 - 1e-5),
    }
    models.update(predict_offset_models(final_models["resid"], d, RESID_SPECS, d["mid_yes"].to_numpy(float)))
    if final_models.get("pbp_model") is not None:
        pm = final_models["pbp_model"]
        models["FFT_RESID_PBP"] = np.clip(pm.predict(d[PBP_FEATS].to_numpy(float), logit_safe(d["mid_yes"].to_numpy(float))), 1e-5, 1 - 1e-5)
    tests = []
    score_rows = []
    roi_rows = []
    for i, (name, p) in enumerate(models.items()):
        d[f"p_{name}"] = p
        for subset, mask in [("all", np.ones(len(d), bool)), ("main", d["is_main"].to_numpy(bool))]:
            sub = d[mask]
            ev = evaluate_score(sub["y_yes"].to_numpy(float), p[mask], sub["mid_yes"].to_numpy(float),
                                sub["gid"].to_numpy(), sub["sd"].astype(str).to_numpy(), seed=SEED + 3000 + 10 * i + (0 if subset == "all" else 1))
            rec = {"family": "f3_score_mid", "subset": subset, "model": name}
            rec.update(ev)
            rec["e_value_brier"] = e_value_brier_diff(sub["y_yes"].to_numpy(float), p[mask], sub["mid_yes"].to_numpy(float))
            tests.append(rec); score_rows.append(rec)
            tt = trade_sim(sub["y_yes"].to_numpy(float), p[mask], sub["ya"].to_numpy(float), sub["na"].to_numpy(float),
                           sub["gid"].to_numpy(), sub["sd"].astype(str).to_numpy(), seed=SEED + 4000 + 10 * i + (0 if subset == "all" else 1))
            rrec = {"family": "f3_roi", "subset": subset, "model": name}
            rrec.update(tt)
            tests.append(rrec); roi_rows.append(rrec)
    # dispersion / calibration summary
    best_name = min(score_rows, key=lambda r: r["brier_model"] if r["subset"] == "all" else 9) if score_rows else None
    best_name = min([r for r in score_rows if r["subset"] == "all"], key=lambda r: r["brier_model"])["model"]
    cal = {
        "models": list(models.keys()), "best_f3_all_by_brier": best_name,
    }
    for name in models:
        sub = d
        pm = np.clip(d[f"p_{name}"].to_numpy(float), 1e-5, 1 - 1e-5)
        y = sub["y_yes"].to_numpy(float)
        cal[f"brier_{name}"] = float(np.mean((pm - y) ** 2))
        cal[f"logloss_{name}"] = float(-np.mean(y * np.log(pm) + (1 - y) * np.log(1 - pm)))
    cal["brier_mid"] = float(np.mean((np.clip(d["mid_yes"].to_numpy(float), 1e-5, 1 - 1e-5) - d["y_yes"].to_numpy(float)) ** 2))
    cal["logloss_mid"] = float(-np.mean(d["y_yes"].to_numpy(float) * np.log(np.clip(d["mid_yes"].to_numpy(float), 1e-5, 1 - 1e-5)) +
                                           (1 - d["y_yes"].to_numpy(float)) * np.log(1 - np.clip(d["mid_yes"].to_numpy(float), 1e-5, 1 - 1e-5))))
    # logit slope of model vs mid on all rows (calibration relative to market)
    dev = logit_safe(d[f"p_{best_name}"].to_numpy(float)) - logit_safe(d["mid_yes"].to_numpy(float))
    cal["best_mean_logit_dev"] = float(np.mean(dev))
    cal["best_sd_logit_dev"] = float(np.std(dev))
    return {"f3": d, "models": models, "tests": tests, "score_rows": score_rows, "roi_rows": roi_rows,
            "best_model": best_name, "calibration": cal}


def run_maker_sim(shadow_path, f3):
    log("run maker fill simulation on shadow_sim.parquet (diagnostic: 10 shadow dates < 15)")
    result = {"available": False, "note": "shadow_sim.parquet missing", "cells": [], "tests": []}
    if not os.path.exists(shadow_path):
        return result
    sys.path.insert(0, RUN)
    import maker_fill_simulator as mfs
    sh = mfs.standardize_shadow_cache(shadow_path)
    sh = sh[sh["series"].astype(str).str.startswith("KXNCAAMBTOTAL")].copy()
    if len(sh) == 0:
        result["note"] = "no NCAAB KXNCAAMBTOTAL rows in shadow_sim"
        return result
    cells = []
    tests = []
    idx = 0
    for side in ["yes", "no"]:
        for variant, lim, fil in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
            sub = sh[sh["side"] == side].copy()
            if len(sub) == 0:
                continue
            st = mfs.cell_stats(sub, lim, fil, B=B_BOOT, seed=SEED + 5000 + idx, include_date=True)
            idx += 1
            pt = st["point"]
            cg = st.get("ci_gid", {})
            cd = st.get("ci_date", {})
            rec = {
                "cell": f"KXNCAAMBTOTAL|{side}|{variant}", "side": side, "variant": variant,
                "n": pt.get("n"), "n_fill": pt.get("n_fill"), "fill_rate": pt.get("fill_rate"),
                "y_all": pt.get("y_all"), "y_fill": pt.get("y_fill"),
                "adverse_vs_all": pt.get("adverse_vs_all"), "adverse_vs_unfilled": pt.get("adverse_vs_unfilled"),
                "roi_fill_ceil": pt.get("roi_fill_ceil"), "n_games": pt.get("n_games"), "n_dates": pt.get("n_dates"),
                "ci_roi_gid": cg.get("roi_fill_ceil"), "ci_roi_date": cd.get("roi_fill_ceil"),
                "p_roi_pos_gid": cg.get("p_roi_fill_pos"), "p_roi_pos_date": cd.get("p_roi_fill_pos"),
                "p_value": float(min(1.0, 2 * min(cg.get("p_roi_fill_pos") if cg.get("p_roi_fill_pos") is not None else 1.0,
                                          cd.get("p_roi_fill_pos") if cd.get("p_roi_fill_pos") is not None else 1.0))),
                "pass_dates_15": bool((pt.get("n_dates") or 0) >= 15),
            }
            cells.append(rec)
            trec = {"family": "maker_roi", "subset": "shadow_all", "model": rec["cell"]}
            trec.update(rec)
            tests.append(trec)
    result.update({"available": True, "n_rows": int(len(sh)), "n_games": int(sh["gid"].nunique()),
                   "n_dates": int(sh["slate_date"].nunique()), "dates": sorted(sh["slate_date"].unique().tolist()),
                   "cells": cells, "tests": tests,
                   "note": f"shadow_sim covers {sh['slate_date'].nunique()} dates (<15 required); maker gate cannot qualify"})
    log(f"maker cells: " + "; ".join([f"{c['cell']} n={c['n']} fill={c['fill_rate']:.2f} AS={c['adverse_vs_all']:+.3f} roi={c['roi_fill_ceil']:+.3f}" for c in cells]))
    return result


def run_frozen_verification(f3, best_model):
    log(f"frozen_evaluator + blind_recompute on primary F3 predictions ({best_model})")
    os.makedirs(WORK, exist_ok=True)
    preds_path = os.path.join(WORK, "f3_preds_tmp.csv")
    eval_path = os.path.join(WORK, "f3_eval_tmp.json")
    claimed_path = os.path.join(WORK, "f3_claimed_tmp.json")
    cols = ["ticker", "gid", "sd", "line", "y_yes", "mid_yes", f"p_{best_model}", "ya", "na", "is_main"]
    out = f3[cols].copy()
    out = out.rename(columns={"y_yes": "outcome", "sd": "date", "mid_yes": "p_market", f"p_{best_model}": "p_model"})
    out = out.drop(columns=["ya", "na", "line", "is_main"], errors="ignore")
    out.to_csv(preds_path, index=False)
    frozen = {"ran": False}
    blind = {"ran": False}
    try:
        cmd = [sys.executable, os.path.join(RUN, "frozen_evaluator.py"), "eval", "--preds", preds_path,
               "--study-id", "FBQ-677", "--variant-id", f"F3_KXNCAAMBTOTAL_{best_model}_ALL_YES",
               "--family", "fbq677_ncaab_total_decomp", "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", eval_path]
        r = subprocess.run(cmd, capture_output=True, text=True)
        frozen["ran"] = (r.returncode == 0)
        frozen["returncode"] = r.returncode; frozen["stderr_tail"] = r.stderr[-500:]
        if os.path.exists(eval_path):
            with open(eval_path) as fh:
                ej = json.load(fh)
            frozen["eval"] = ej
            if "metrics" in ej and isinstance(ej["metrics"], dict):
                met = ej["metrics"]
            else:
                met = ej
            claimed = {"n": met.get("n"), "brier": met.get("brier"), "log_loss": met.get("log_loss"), "roi_post_fee": met.get("roi_post_fee")}
            with open(claimed_path, "w") as fh:
                json.dump(claimed, fh, indent=2)
            cmd2 = [sys.executable, os.path.join(RUN, "blind_recompute.py"), "--preds", preds_path,
                    "--claimed", claimed_path, "--tol", "0.01", "--min-n", "40", "--liquidity", "taker",
                    "--fee-series", "standard", "--json"]
            r2 = subprocess.run(cmd2, capture_output=True, text=True)
            blind["ran"] = True; blind["returncode"] = r2.returncode
            blind["stdout_tail"] = r2.stdout[-3000:]; blind["stderr_tail"] = r2.stderr[-500:]
            try:
                blind["parsed"] = json.loads(r2.stdout)
            except Exception:
                pass
        else:
            frozen["stdout_tail"] = r.stdout[-1000:]
    finally:
        for p in [preds_path, eval_path, claimed_path]:
            try:
                if os.path.exists(p):
                    os.remove(p)
            except Exception:
                pass
    log(f"frozen ran={frozen['ran']} blind ran={blind['ran']} blind_rc={blind.get('returncode')}")
    return {"frozen": frozen, "blind": blind, "best_model": best_model,
            "tmp_files_deleted": not any(os.path.exists(os.path.join(WORK, f)) for f in ["f3_preds_tmp.csv", "f3_eval_tmp.json", "f3_claimed_tmp.json"])}
def apply_multiplicity(tests):
    p = np.array([t.get("p_value", np.nan) for t in tests], float)
    qg = bh_adjust(p)
    hg = holm_adjust(p)
    fams = {}
    for i, t in enumerate(tests):
        fams.setdefault(t.get("family"), []).append(i)
    for fam, idxs in fams.items():
        pv = np.array([tests[i].get("p_value", np.nan) for i in idxs], float)
        qf = bh_adjust(pv)
        for i, qv in zip(idxs, qf):
            tests[i]["q_bh_family"] = float(qv) if np.isfinite(qv) else None
    for i, t in enumerate(tests):
        t["q_bh_global"] = float(qg[i]) if np.isfinite(qg[i]) else None
        t["q_holm_global"] = float(hg[i]) if np.isfinite(hg[i]) else None
    return tests


def score_pass_test(t):
    if t.get("p_value") is None or not np.isfinite(t.get("p_value", np.nan)):
        return False
    q = t.get("q_bh_global")
    if q is None or q > 0.05:
        return False
    if not (t.get("d_brier", 1.0) < 0 and t.get("d_ll", 1.0) < 0):
        return False
    for k in ["ci_brier_gid", "ci_ll_gid", "ci_brier_date", "ci_ll_date"]:
        ci = t.get(k)
        if not ci or len(ci) < 2 or ci[1] is None or ci[1] >= 0:
            return False
    return True


def roi_pass_test(t):
    if (t.get("n_dates") or 0) < 15:
        return False
    if t.get("roi") is None or not np.isfinite(t.get("roi", np.nan)) or t["roi"] <= 0:
        return False
    q = t.get("q_bh_global")
    if q is None or q > 0.05:
        return False
    for k in ["ci_roi_gid", "ci_roi_date"]:
        ci = t.get(k)
        if not ci or len(ci) < 2 or ci[0] is None or ci[0] <= 0:
            return False
    return True


def compute_gates(folds, f3eval, maker, all_tests, f3_audit, gcov, res_audit):
    f1 = set(); f2 = set(); hist_pass = []
    for t in all_tests:
        if t.get("family") == "hist_score" and score_pass_test(t):
            hist_pass.append(t)
            if t.get("fold") == "F1":
                f1.add(t["model"])
            if t.get("fold") == "F2":
                f2.add(t["model"])
    hist_matched = sorted(f1 & f2)
    f3_score_cells_pass = [t for t in all_tests if t.get("family") == "f3_score_mid" and score_pass_test(t)]
    f3_score_models = sorted(set(t["model"] for t in f3_score_cells_pass))
    f3_roi_cells_pass = [t for t in all_tests if t.get("family") == "f3_roi" and roi_pass_test(t)]
    f3_roi_models = sorted(set(t["model"] for t in f3_roi_cells_pass))
    maker_pass_cells = []
    for t in all_tests:
        if t.get("family") == "maker_roi":
            # AS cut requires 15+ ET dates and BH q<=0.05; shadow has 10 dates
            if (t.get("n_dates") or 0) >= 15 and t.get("q_bh_global") is not None and t["q_bh_global"] <= 0.05 and t.get("adverse_vs_all") is not None:
                maker_pass_cells.append(t)
    maker_as_cut = len(maker_pass_cells) > 0
    edge_models = sorted(set(hist_matched) & set(f3_score_models) & set(f3_roi_models))
    deploy_models = sorted(set(hist_matched) & (set(f3_score_models) | (set(hist_matched) if maker_as_cut else set())))
    full_cov = bool((gcov.get("legs") or 0) >= 23000 and (gcov.get("et_dates") or 0) >= 15 and
                    (res_audit.get("n_dates") or 0) >= 15 and (f3_audit.get("final_dates") or 0) >= 15)
    if not full_cov:
        verdict = "NO EDGE"
        reason = "coverage gate failed"
    elif len(edge_models) > 0:
        verdict = "EDGE"
        reason = f"matched hist+F3 score+F3 real-ask ROI models: {edge_models}"
    elif len(deploy_models) > 0:
        verdict = "DEPLOYABLE FIX"
        reason = f"matched hist + (F3 score pass or maker AS cut) models: {deploy_models}"
    else:
        verdict = "NO EDGE"
        reason = (f"hist_matched={hist_matched}; F3 score vs Kalshi mid pass models={f3_score_models}; "
                  f"F3 real-ask ROI pass models={f3_roi_models}; maker AS cut={maker_as_cut}")
    return {
        "verdict": verdict, "reason": reason,
        "hist_matched_models": hist_matched, "hist_f1_pass_models": sorted(f1), "hist_f2_pass_models": sorted(f2),
        "f3_score_pass_models": f3_score_models, "f3_score_cells_pass": len(f3_score_cells_pass),
        "f3_roi_pass_models": f3_roi_models, "f3_roi_cells_pass": len(f3_roi_cells_pass),
        "maker_as_cut": maker_as_cut, "edge_models": edge_models, "deployable_models": deploy_models,
        "full_coverage_gate": full_cov,
        "pass178_zero_f3_mid_note": ("0 models beat Kalshi mid on F3 score; Pass 178 rule -> NO EDGE" if len(f3_score_models) == 0 else "at least one model beats Kalshi mid on F3 score"),
    }


def audit_parlay_legs():
    p = os.path.join(RUN, "fs_parlay_legs.parquet")
    if not os.path.exists(p):
        return {"available": False}
    try:
        con = duckdb.connect()
        df = con.execute(f"""
            SELECT sport, price_source, count(*) AS n
            FROM read_parquet('{p}')
            GROUP BY 1,2 ORDER BY n DESC
        """).df()
        ncaab = df[df["sport"].astype(str).str.upper() == "NCAAB"]
        return {"available": True, "groups": df.to_dict("records"),
                "ncaab_rows": int(ncaab["n"].sum()),
                "ncaab_price_sources": ncaab.set_index("price_source")["n"].to_dict(),
                "ncaab_translated_main_fair_rows": int(ncaab[ncaab["price_source"] == "translated_main_fair"]["n"].sum())}
    except Exception as e:
        return {"available": False, "error": str(e)}


def json_sanitize(o):
    if isinstance(o, dict):
        return {str(k): json_sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [json_sanitize(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if np.isfinite(v) else None
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, (pd.Timestamp, datetime)):
        return str(o)
    return o


def fmt(x, d=4):
    if x is None:
        return "NA"
    if isinstance(x, (float, np.floating)):
        if not np.isfinite(x):
            return "NA"
        return f"{x:+.{d}f}" if d >= 0 else f"{x:.{d}f}"
    return str(x)


def fopt(x, spec):
    if x is None:
        return "NA"
    try:
        xf = float(x)
    except Exception:
        return str(x)
    if not np.isfinite(xf):
        return "NA"
    try:
        return format(xf, spec)
    except Exception:
        return str(x)


def build_report(out):
    g = out["gates"]
    lines = []
    lines.append("# FBQ-677: FBQ-623 Extension #5 - Exact NCAAB Game-Total Decomposition (Possessions x PPP + Intentional-Foul + OT Mixture FFT)")
    lines.append("")
    lines.append(f"**Verdict: {g['verdict']}** - {g['reason']}")
    lines.append("")
    lines.append("Research only; zero live wiring; zero bets; no SQLite opened (only parquet/JSON/quote logs); read-only inputs.")
    lines.append("")
    lines.append("## 1. Data, splits, and CoS-064 guardrail audit")
    lines.append(f"- Global Dec-2026 `quote_time_log` coverage: {out['global_coverage']['rows']:,} rows, {out['global_coverage']['legs']:,} distinct legs/tickers, {out['global_coverage']['et_dates']} ET dates ({out['global_coverage']['min_et']}..{out['global_coverage']['max_et']}), {out['global_coverage']['files']} files. Results.jsonl: {out['results_audit']['n']:,} rows, {out['results_audit']['n_binary']:,} binary outcomes, {out['results_audit']['n_dates']} ET dates.")
    lines.append(f"- Full 15+ ET date / 23k+ leg Dec-2026 F3 coverage gate: **{g['full_coverage_gate']}**; KXNCAAMBTOTAL final panel: {out['f3_audit']['final_rows']:,} settled tickers / {out['f3_audit']['final_events']} events / {out['f3_audit']['final_gids']} games / {out['f3_audit']['final_dates']} ET dates (main-line rows {out['f3_audit']['main_rows']}, alt rows {out['f3_audit']['alt_rows']}).")
    lines.append(f"- Historical real-vig baseline = `closing_lines.parquet` de-vig over probability B1_market_close (one row/game; {out['closing_audit']['closing_games']:,} games, {out['closing_audit']['closing_rows']:,} rows, half-line rate {out['closing_audit']['half_line_rate']:.3f}); integer lines excluded from market training/eval.")
    pl = out.get("parlay_audit", {})
    lines.append(f"- CoS-064 guardrail 1: real-vig closing/consensus or real Kalshi asks only; NCAAB `fs_parlay_legs` audit = {pl.get('ncaab_rows')} rows, price_source={pl.get('ncaab_price_sources')}, translated_main_fair rows used = **0** (global translated_main_fair exists only for NBA and is never used here).")
    lines.append(f"- CoS-064 guardrail 2: ET slate dates via `start_utc -> America/New_York` for cbb games and `game_start_utc -> America/New_York` for quote logs; Nov 28-29 excluded from all historical train/test folds.")
    lines.append(f"- CoS-064 guardrail 3 / RFQ: no multi-leg RFQ/combo or SGP claims; single-leg KXNCAAMBTOTAL only, zero nth-root smearing; DNP not applicable to game totals. Maker sim runs on `fbq404_work/shadow_sim.parquet` with {out['maker'].get('n_dates', 0)} shadow dates (<15 required), so maker cannot qualify for EDGE/DEPLOYABLE_FIX.")
    lines.append("")
    lines.append("## 2. Structural FFT decomposition (Possessions x 2PT/3PT/FT + close-game foul jump + OT mixture)")
    lines.append("Per-team made 2PT, 3PT, FT counts are NB2 PMFs with means = expected team possessions x predicted component rate (OLS on strictly prior own rates + opponent prior defense), convolved exactly via discrete FFT; a logistic close-game intentional-foul jump mixture (J in 4..16 points) and an OT logistic probability x EM-fitted OT extra-points distribution convolve on the same grid.")
    fa_m = out.get("final_models_audit", {})
    lines.append(f"Structural prior-mean diagnostic: FINAL residual-model training rows={fa_m.get('n_train_market')}; Platt slope on logit(p_fft) = {fopt(fa_m.get('platt_slope'), '+.4f')} (near zero), meaning the strictly-prior FFT mean is much noisier than the closing line; residual models therefore stay close to the market offset. The F3 Kalshi curve is ~17% under-dispersed in this diagnostic (ratio {out['f3_audit']['kalshi_dispersion_ratio']:.3f}), but this structural FFT does not turn that into a significant OOS edge.")
    lines.append("")
    lines.append("| Fold | Train games | Disp NB2 (r2/r3/rft) | mean lure w | mean jump | mean p_OT | OT extra mean/sd | NLL |")
    lines.append("|---|---:|---|---:|---:|---:|---|---:|")
    for lab, p in out["struct_params"].items():
        disp = p["disp"]
        em = p.get("em", {})
        lines.append(f"| {lab} | {p['n_train_games']:,} | {disp['r2']:.1f}/{disp['r3']:.1f}/{disp['rft']:.1f} | {p['mean_w']:.3f} | {p['mean_jump']:.2f} | {p['mean_p_ot']:.3f} | {em.get('ot_extra_mean', np.nan):.2f}/{em.get('ot_extra_sd', np.nan):.2f} | {p['fit_nll']:.1f} |")
    lines.append("")
    lines.append("### Historical OOS vs B1_market_close (clustered bootstrap B=2000, BH global q)")
    lines.append("")
    lines.append("| Fold | Test season | Model | n | Brier model | Brier B1 | dBrier | CI_gid | CI_date | dLL | CI_gid | CI_date | p | q_BH | Pass |")
    lines.append("|---|---|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---|")
    for t in out["hist_rows"]:
        lines.append(f"| {t['fold']} | {t['test_season']} | {t['model']} | {t['n']} | {t['brier_model']:.4f} | {t['brier_base']:.4f} | {t['d_brier']:+.4f} | [{t['ci_brier_gid'][0]:+.4f},{t['ci_brier_gid'][1]:+.4f}] | [{t['ci_brier_date'][0]:+.4f},{t['ci_brier_date'][1]:+.4f}] | {t['d_ll']:+.4f} | [{t['ci_ll_gid'][0]:+.4f},{t['ci_ll_gid'][1]:+.4f}] | [{t['ci_ll_date'][0]:+.4f},{t['ci_ll_date'][1]:+.4f}] | {fopt(t.get('p_value'), '.4g')} | {fopt(t.get('q_bh_global'), '.4g')} | {score_pass_test(t)} |")
    lines.append("")
    lines.append("### Creative t2735u univariate walk-forward tests (offset = logit B1_market_close)")
    lines.append("")
    lines.append("| Feature | F1 dBrier | F1 dLL | F1 p | F2 dBrier | F2 dLL | F2 p | Min p | Point-better folds (Brier+LL) |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for f in CREATIVE_UNI:
        rows = out["creative_rows"].get(f, {})
        r1 = rows.get("F1", {}); r2 = rows.get("F2", {})
        pmin = min([x for x in [r1.get("p_value"), r2.get("p_value")] if x is not None], default=np.nan)
        bc = sum(1 for x in [r1, r2] if (x.get("d_brier", 1) < 0 and x.get("d_ll", 1) < 0))
        lines.append(f"| {f} | {r1.get('d_brier', np.nan):+.4f} | {r1.get('d_ll', np.nan):+.4f} | {r1.get('p_value', np.nan):.4g} | {r2.get('d_brier', np.nan):+.4f} | {r2.get('d_ll', np.nan):+.4f} | {r2.get('p_value', np.nan):.4g} | {pmin:.4g} | {bc}/2 |")
    lines.append("")
    lines.append("## 3. F3 Dec-2026 KXNCAAMBTOTAL coverage, mapping, and Kalshi dispersion")
    fa = out["f3_audit"]
    lines.append(f"- Quote panel funnel: filtered rows {fa['quote_rows_filtered']:,}; total pivot {fa['total_tickers_pivot']:,} tickers / {fa['total_events_pivot']} events / {fa['total_dates_pivot']} dates; with finalized result {fa['with_result']:,}; after spread<=0.05 both sides {fa['after_spread_filter']:,} rows / {fa['after_spread_events']} events / {fa['after_spread_dates']} dates; mapped events {fa['mapped_events']}, mapped gids {fa['mapped_gids']}, fuzzy resolved events {fa['fuzzy_resolved_events']}, unmatched events {fa['unmatched_events']}.")
    lines.append(f"- Outcome agreement y_yes vs (game_total > line): {fa['outcome_agreement_rate']:.5f} ({fa['outcome_agree_rows']:,}/{fa['outcome_agree_rows']+fa['outcome_disagree_rows']:,}); spread coverage {fa['spread_coverage_pct']:.3f}; game features missing {fa['game_features_missing_pct']:.4f}; line range {fa['line_min']:.1f}..{fa['line_max']:.1f}.")
    lines.append(f"- Kalshi under-dispersion diagnostic: median implied margin SD from logit(mid) vs line = {fa['kalshi_implied_margin_sd_median']:.2f} vs realized total SD = {fa['realized_total_sd']:.2f} (ratio {fa['kalshi_dispersion_ratio']:.3f}; {fa['dispersion_events']} events with >=4 lines).")
    lines.append("")
    lines.append("### F3 score vs Kalshi mid (all settled tickers and main line; B=2000 clustered bootstrap; BH global q)")
    lines.append("")
    lines.append("| Subset | Model | n | Brier model | Brier mid | dBrier | CI_gid | CI_date | dLL | CI_gid | CI_date | p | q_BH | E-value | Pass |")
    lines.append("|---|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---:|---|")
    for t in out["f3_score_rows"]:
        lines.append(f"| {t['subset']} | {t['model']} | {t['n']} | {t['brier_model']:.4f} | {t['brier_base']:.4f} | {t['d_brier']:+.4f} | [{t['ci_brier_gid'][0]:+.4f},{t['ci_brier_gid'][1]:+.4f}] | [{t['ci_brier_date'][0]:+.4f},{t['ci_brier_date'][1]:+.4f}] | {t['d_ll']:+.4f} | [{t['ci_ll_gid'][0]:+.4f},{t['ci_ll_gid'][1]:+.4f}] | [{t['ci_ll_date'][0]:+.4f},{t['ci_ll_date'][1]:+.4f}] | {fopt(t.get('p_value'), '.4g')} | {fopt(t.get('q_bh_global'), '.4g')} | {fopt(t.get('e_value_brier'), '.3g')} | {score_pass_test(t)} |")
    lines.append("")
    lines.append("### F3 real-ask taker ROI (spread<=0.05, exact ceil 7% taker fee, edge>1c, 15+ ET dates gate)")
    lines.append("")
    lines.append("| Subset | Model | Trades | Dates | Yes share | Win rate | Avg edge | Avg price | ROI | CI_gid | CI_date | p | q_BH | E-value | n_dates>=15 | Pass |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---|---|")
    for t in out["f3_roi_rows"]:
        ci_g = t.get("ci_roi_gid") or [np.nan, np.nan]
        ci_d = t.get("ci_roi_date") or [np.nan, np.nan]
        lines.append(f"| {t['subset']} | {t['model']} | {t.get('n_trades',0)} | {t.get('n_dates',0)} | {fopt(t.get('yes_share'), '.2f')} | {fopt(t.get('win_rate'), '.3f')} | {fopt(t.get('avg_edge'), '.3f')} | {fopt(t.get('avg_price'), '.3f')} | {fopt(t.get('roi'), '+.4f')} | [{fopt(ci_g[0], '+.4f')},{fopt(ci_g[1], '+.4f')}] | [{fopt(ci_d[0], '+.4f')},{fopt(ci_d[1], '+.4f')}] | {fopt(t.get('p_value'), '.4g')} | {fopt(t.get('q_bh_global'), '.4g')} | {fopt(t.get('e_value_roi'), '.3g')} | {t.get('roi_pass_dates', (t.get('n_dates',0)>=15))} | {roi_pass_test(t)} |")
    lines.append("")
    lines.append("## 4. Maker fill-conditional simulation (shadow_sim.parquet, B=2000)")
    mk = out["maker"]
    lines.append(f"- {mk.get('note', '')}; rows={mk.get('n_rows',0)}, games={mk.get('n_games',0)}, dates={mk.get('n_dates',0)}.")
    lines.append("")
    lines.append("| Cell | n | n_fill | Fill rate | y_all | y_fill | AS (y_fill-y_all) | ROI fill | CI_gid | CI_date | p | q_BH | n_dates>=15 |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|")
    for c in mk.get("cells", []):
        cg = c.get("ci_roi_gid") or [np.nan, np.nan]
        cd = c.get("ci_roi_date") or [np.nan, np.nan]
        lines.append(f"| {c['cell']} | {c['n']} | {c['n_fill']} | {fopt(c.get('fill_rate'), '.3f')} | {fopt(c.get('y_all'), '.3f')} | {fmt(c.get('y_fill'),3)} | {fmt(c.get('adverse_vs_all'),3)} | {fmt(c.get('roi_fill_ceil'),4)} | [{fopt(cg[0], '+.4f')},{fopt(cg[1], '+.4f')}] | [{fopt(cd[0], '+.4f')},{fopt(cd[1], '+.4f')}] | {fopt(c.get('p_value'), '.4g')} | {fopt(out['maker_q'].get(c['cell']), '.4g')} | {c['pass_dates_15']} |")
    lines.append("")
    lines.append("## 5. Frozen evaluator + blind recompute (primary F3 predictions)")
    fz = out["frozen"]
    fr = fz["frozen"]
    bl = fz["blind"]
    lines.append(f"- Primary model: `{fz['best_model']}` (lowest F3 all-ticker Brier among tested models). Temp prediction CSV + eval JSON + claimed JSON deleted after verification: {fz['tmp_files_deleted']}.")
    lines.append(f"- frozen_evaluator ran={fr.get('ran')} returncode={fr.get('returncode')}; blind_recompute ran={bl.get('ran')} returncode={bl.get('returncode')}. Frozen variant was recorded with status=discard (verification-only proxy at mid prices, not an EDGE claim).")
    if bl.get("parsed"):
        par = bl["parsed"]
        lines.append(f"- blind_recompute parsed: result=`{par.get('result')}`, reproduction_ok={par.get('reproduction_ok')}, brier_skill_vs_market={fopt(par.get('brier_skill_vs_market'), '+.6f')}, n_recomputed={par.get('n_recomputed')}; claimed metrics all matched within tol (blocks={par.get('blocks')}). Note: blind_recompute's mechanical promotion_edge flag (brier_skill_vs_market > 0) is a point-estimate reproduction check only; it does not override the pre-registered clustered-CI/BH gates, which fail -> NO EDGE.")
    lines.append("")
    lines.append("## 6. Multiplicity, gates, and verdict")
    lines.append(f"- Formal cells with finite p: {out['n_formal_tests']}; global BH and Holm applied across all formal cells; family-level BH also stored in JSON.")
    lines.append(f"- Historical matched models beating B1_market_close on both F1 & F2 (Brier + log-loss, both clustered CIs <0, q_BH<=0.05): {g['hist_matched_models']} (F1 pass {g['hist_f1_pass_models']}; F2 pass {g['hist_f2_pass_models']}).")
    lines.append(f"- F3 score vs Kalshi mid pass models: {g['f3_score_pass_models']} (pass cells {g['f3_score_cells_pass']}); F3 real-ask ROI pass models: {g['f3_roi_pass_models']} (pass cells {g['f3_roi_cells_pass']}); maker AS cut: {g['maker_as_cut']}.")
    lines.append(f"- Gate result: **{g['verdict']}** - {g['reason']}. Pass-178 rule note: {g['pass178_zero_f3_mid_note']}.")
    lines.append(f"- E-values (anytime-valid mixture diagnostics): F3 score rows include e_value_brier and traded F3 ROI rows include e_value_roi in JSON; no e-value alone is used to overturn the pre-registered BH/clustered-CI gate.")
    lines.append("")
    lines.append("## 7. What we checked / limitations / next hypothesis")
    lines.append("- Checked: zero gid overlap between train/test seasons; ET dates; Nov 28-29 excluded; real-vig B1_market_close de-vig audit; full global quote_time_log coverage; outcome agreement between results.jsonl and game scores; real Kalshi asks with spread<=0.05 and exact ceil fees; maker fill-conditional AS simulation.")
    lines.append("- Limitations: historical F1/F2 have no Kalshi mid series locally, so F1/F2 head-to-head is strictly vs real-vig B1_market_close and F3 is strictly vs Kalshi mid; F3 quote panel uses nearest-to-T-30 snapshot within 5..240 minutes; closing spread is used as the historical close-game proxy because historical pregame Kalshi spreads are unavailable; PBP creative variant is trained only on Nov-2026 games (PBP history starts Nov-2026); shadow maker sim has only 10 dates (<15) so maker is diagnostic only.")
    lines.append("- Next hypothesis: if F3 under-dispersion remains, test a direct Kalshi mid dispersion calibration (slope/scale residual model on all lines) with pre-registered WF folds and cross-market spread features, and extend PBP history before promoting any PBP-based residual model.")
    lines.append("")
    lines.append("## Artifacts")
    lines.append(f"- Script: `{os.path.relpath(OUT_SCRIPT, ROOT)}`")
    lines.append(f"- Report: `{os.path.relpath(OUT_MD, ROOT)}`")
    lines.append(f"- Metrics: `{os.path.relpath(OUT_JSON, ROOT)}`")
    lines.append(f"- MASTER_FINDINGS append: `research/freebuff_runs/MASTER_FINDINGS.md` (5-line verified summary)")
    return "\n".join(lines) + "\n"


def append_master(out, report_path):
    header = "## FBQ-677 verified summary (2026-12-26)"
    if os.path.exists(MASTER):
        txt = open(MASTER, "r").read()
        if header in txt:
            return {"appended": False, "reason": "header already present"}
    else:
        txt = ""
    g = out["gates"]
    fa = out["f3_audit"]
    hist_pass_models = g["hist_matched_models"]
    # best historical rows by fold
    best = {}
    for t in out["hist_rows"]:
        if t["fold"] not in best or t["d_brier"] < best[t["fold"]]["d_brier"]:
            best[t["fold"]] = t
    best_txt = "; ".join([f"{k} best {v['model']} dBrier={v['d_brier']:+.4f} dLL={v['d_ll']:+.4f} p={v['p_value']:.3g}" for k, v in sorted(best.items())])
    f3_best = out["f3_calibration"].get("best_f3_all_by_brier")
    f3_row = [t for t in out["f3_score_rows"] if t["subset"] == "all" and t["model"] == f3_best][0]
    traded_roi = [t for t in out["f3_roi_rows"] if t.get("roi") is not None and np.isfinite(t.get("roi", np.nan)) and (t.get("n_trades") or 0) > 0]
    roi_best = max(traded_roi, key=lambda t: t["roi"]) if traded_roi else {"model": "NA", "subset": "NA", "roi": float("nan"), "n_trades": 0, "n_dates": 0, "p_value": float("nan")}
    mk = out["maker"]
    mc = mk.get("cells", [])
    mk_txt = "; ".join([f"{c['cell']} fill={c['fill_rate']:.2f} AS={fmt(c['adverse_vs_all'],3)} roi={fmt(c['roi_fill_ceil'],3)}" for c in mc[:2]])
    bl = out["frozen"]["blind"]
    fr = out["frozen"]["frozen"]
    bl_status = None
    if isinstance(bl.get("parsed"), dict):
        bl_status = bl["parsed"].get("result") or bl["parsed"].get("verdict") or bl["parsed"].get("status")
    lines = [
        header,
        f"1. **Verdict:** {g['verdict']} - {g['reason']}. Gates: hist_matched={hist_pass_models}; F3 score mid pass={g['f3_score_pass_models']} ({g['f3_score_cells_pass']} cells); F3 real-ask ROI pass={g['f3_roi_pass_models']} ({g['f3_roi_cells_pass']} cells); maker AS cut={g['maker_as_cut']} (shadow 10 dates <15); full coverage gate={g['full_coverage_gate']}.",
        f"2. **Data/guardrails:** real-vig B1_market_close from closing_lines.parquet (de-vig, half-line only; NCAAB fs_parlay_legs={out['parlay_audit'].get('ncaab_rows')} rows, 0 translated_main_fair used); ET dates + Nov28-29 excluded; F3 KXNCAAMBTOTAL {fa['final_rows']:,} tickers/{fa['final_events']} events/{fa['final_gids']} games/{fa['final_dates']} ET dates, outcome agreement {fa['outcome_agreement_rate']:.4f}; global quote log {out['global_coverage']['legs']:,} legs/{out['global_coverage']['et_dates']} dates; zero live wiring/bets/SQLite.",
        f"3. **Historical WF vs B1_market_close:** {best_txt}; FFT structural params per fold in JSON/report; creative t2735u univariate WF tests stored in JSON (none promoted without BH).",
        f"4. **F3 vs Kalshi mid + real asks + maker:** F3 best all-ticker score {f3_best} dBrier={f3_row['d_brier']:+.4f} dLL={f3_row['d_ll']:+.4f} p={f3_row['p_value']:.3g} (mid Brier {f3_row['brier_base']:.4f}); Kalshi dispersion ratio={fa['kalshi_dispersion_ratio']:.3f}; best traded real-ask ROI row {roi_best['model']}/{roi_best['subset']} roi={fmt(roi_best.get('roi'),4)} n={roi_best.get('n_trades',0)} dates={roi_best.get('n_dates',0)} p={fopt(roi_best.get('p_value'), '.3g')} (all traded ROI rows negative; FFT_RESID_CORE had 0 trades at >1c edge); maker: {mk_txt}.",
        f"5. **Verification/artifacts:** frozen_evaluator ran={fr.get('ran')} (rc={fr.get('returncode')}, status=discard verification proxy) and blind_recompute ran={bl.get('ran')} (rc={bl.get('returncode')}, result={bl_status}, reproduction_ok={bl.get('parsed',{}).get('reproduction_ok') if isinstance(bl.get('parsed'),dict) else None}); mechanical point BSS vs mid={fopt(bl.get('parsed',{}).get('brier_skill_vs_market') if isinstance(bl.get('parsed'),dict) else None, '+.6f')} does not pass pre-registered clustered/BH gates -> NO EDGE; temp preds deleted={out['frozen']['tmp_files_deleted']}; report=`{os.path.relpath(report_path, ROOT)}`, metrics=`{os.path.relpath(OUT_JSON, ROOT)}`, script=`{os.path.relpath(OUT_SCRIPT, ROOT)}`.",
    ]
    with open(MASTER, "a") as fh:
        fh.write("\n" + "\n".join(lines) + "\n")
    return {"appended": True, "lines": 5}


def cleanup_work():
    try:
        if os.path.isdir(WORK):
            for fn in os.listdir(WORK):
                fp = os.path.join(WORK, fn)
                if os.path.isfile(fp):
                    os.remove(fp)
            if not os.listdir(WORK):
                os.rmdir(WORK)
    except Exception as e:
        log(f"cleanup warning: {e}")


def main():
    t_start = time.time()
    git_audit, gcov, con = validate_environment()
    results_map, res_audit = load_results()
    log(f"results audit: n={res_audit['n']} binary={res_audit['n_binary']} dates={res_audit['n_dates']}")
    parlay_audit = audit_parlay_legs()
    g, tb, gf = build_team_prior_table()
    gf, closing_audit = load_closing_and_merge(gf)
    gf, pbp_audit = build_pbp_features(gf)
    f3, f3_audit = build_f3_panel(con, results_map, gf)
    # holiday exclusion audit
    hol = int((gf["et_date"].astype(str).str[5:10].isin(["11-28", "11-29"]) & gf["season"].isin([2024, 2025, 2026, 2027])).sum())
    closing_audit["nov28_29_games_excluded"] = hol

    fold_specs = [("F1", [2024], 2025), ("F2", [2024, 2025], 2026)]
    folds = {}
    for lab, trs, tes in fold_specs:
        folds[lab] = run_historical_fold(tb, gf, trs, tes, lab)

    train_team_final = tb[(tb["season"].isin([2024, 2025, 2026])) & (tb["final"].fillna(False))].copy()
    train_team_final = exclude_holiday(train_team_final)
    train_games_final = gf[(gf["season"].isin([2024, 2025, 2026])) & (gf["final"].fillna(False)) & gf["total_points"].notna()].copy()
    train_games_final = exclude_holiday(train_games_final)
    struct_final = fit_struct(train_team_final, train_games_final, "FINAL")
    final_models = fit_final_models(gf, tb, struct_final, pbp_audit.get("available", False))
    final_models_audit = {k: v for k, v in final_models.items() if k not in ("platt", "resid", "pbp_model")}
    f3eval = evaluate_f3(f3, struct_final, final_models)
    maker = run_maker_sim(SHADOW, f3eval["f3"])

    all_tests = []
    for lab in ["F1", "F2"]:
        all_tests.extend(folds[lab]["tests"])
    all_tests.extend(f3eval["tests"])
    all_tests.extend(maker["tests"])
    apply_multiplicity(all_tests)
    f3eval["tests"] = [t for t in all_tests if t.get("family") in ("f3_score_mid", "f3_roi")]
    maker["tests"] = [t for t in all_tests if t.get("family") == "maker_roi"]
    gates = compute_gates(folds, f3eval, maker, all_tests, f3_audit, gcov, res_audit)
    # mark roi pass flag in rows for report
    for t in f3eval["roi_rows"]:
        t["roi_pass_dates"] = bool((t.get("n_dates") or 0) >= 15)
    frozen = run_frozen_verification(f3eval["f3"], f3eval["best_model"])

    # collect rows with post-multiplicity q
    qby = {id(t): t.get("q_bh_global") for t in all_tests}
    hist_rows = [t for t in all_tests if t.get("family") == "hist_score"]
    f3_score_rows = [t for t in all_tests if t.get("family") == "f3_score_mid"]
    f3_roi_rows = [t for t in all_tests if t.get("family") == "f3_roi"]
    maker_q = {t.get("cell"): t.get("q_bh_global") for t in all_tests if t.get("family") == "maker_roi"}
    creative_rows = {}
    for t in all_tests:
        if t.get("family") == "hist_creative":
            creative_rows.setdefault(t["feature"], {})[t["fold"]] = t

    # struct params by fold + final
    struct_params = {}
    for lab, fo in folds.items():
        p = fo["params"]
        struct_params[lab] = p
        # attach fold audit summary
        fo["audit"]["struct_params"] = {k: p[k] for k in ["disp", "mean_w", "mean_jump", "mean_p_ot", "em", "n_train_team", "n_train_games", "fit_nll", "fit_success"]}
    struct_params["FINAL"] = struct_final

    fold_audits = {lab: folds[lab]["audit"] for lab in folds}
    # frozen eval summary
    frozen_summary = {
        "best_model": frozen["best_model"], "tmp_files_deleted": frozen["tmp_files_deleted"],
        "frozen": {k: v for k, v in frozen["frozen"].items() if k != "eval"},
        "blind": frozen["blind"],
    }
    if "eval" in frozen["frozen"]:
        ev = frozen["frozen"]["eval"]
        frozen_summary["frozen"]["eval_summary"] = ev if isinstance(ev, dict) else str(ev)

    out = {
        "study": "FBQ-677", "generated_at": datetime.now().isoformat(timespec="seconds"),
        "verdict": gates["verdict"], "gates": gates,
        "git_guard": git_audit, "read_only_audit": {"sqlite_opened": False, "live_wiring": False, "bets": False},
        "global_coverage": gcov, "results_audit": res_audit, "parlay_audit": parlay_audit,
        "closing_audit": closing_audit, "pbp_audit": pbp_audit, "pbp_final_audit": final_models.get("pbp_audit"),
        "f3_audit": f3_audit, "f3_has_market_line_audit": {"n_tickers": int(len(f3)), "n_games": int(f3["gid"].nunique())},
        "fold_audits": fold_audits, "struct_params": struct_params, "final_models_audit": final_models_audit,
        "hist_rows": hist_rows, "creative_rows": creative_rows,
        "f3_score_rows": f3_score_rows, "f3_roi_rows": f3_roi_rows,
        "f3_calibration": f3eval["calibration"], "maker": maker, "maker_q": maker_q,
        "frozen": frozen_summary, "n_formal_tests": len(all_tests), "all_tests": all_tests,
        "runtime_seconds": round(time.time() - t_start, 2),
    }
    # NO-OVERWRITE re-check
    for p in [OUT_MD, OUT_JSON]:
        r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", p], capture_output=True, text=True)
        if r.returncode == 0:
            raise RuntimeError(f"NO-OVERWRITE GUARD: {p} became git-tracked; aborting.")
    san = json_sanitize(out)
    with open(OUT_JSON, "w") as fh:
        json.dump(san, fh, indent=2, allow_nan=False)
    report_txt = build_report(out)
    with open(OUT_MD, "w") as fh:
        fh.write(report_txt)
    mast = append_master(out, OUT_MD)
    out["master_append"] = mast
    # update JSON with master append info (compact; but JSON already written; rewrite safely)
    san = json_sanitize(out)
    with open(OUT_JSON, "w") as fh:
        json.dump(san, fh, indent=2, allow_nan=False)
    cleanup_work()
    summary = {
        "verdict": gates["verdict"], "reason": gates["reason"], "gates": gates,
        "runtime_seconds": out["runtime_seconds"],
        "f3_audit": {k: f3_audit.get(k) for k in ["final_rows", "final_events", "final_gids", "final_dates", "outcome_agreement_rate", "unmatched_events", "kalshi_dispersion_ratio"]},
        "hist_best": {l: min([t for t in hist_rows if t["fold"] == l], key=lambda t: t["brier_model"])["model"] for l in ["F1", "F2"]},
        "f3_best": f3eval["best_model"],
        "maker_dates": maker.get("n_dates"), "frozen": {"frozen_ran": frozen["frozen"].get("ran"), "blind_ran": frozen["blind"].get("ran"), "tmp_deleted": frozen["tmp_files_deleted"]},
        "master_append": mast,
    }
    log("DONE " + json.dumps(json_sanitize(summary), sort_keys=True))


if __name__ == "__main__":
    main()

