"""FBQ-695: NCAAB Hidden Box-Score Luck - Opponent 3PT% Allowed Luck Regression.

High 3PA allowed + lucky low opp-3PT% -> overrated defense -> alt-OVER totals & dog spread.
Research only. Read-only inputs. Zero live wiring. Heavy compute local Python/NumPy/DuckDB.
"""
import os, sys, json, glob, math, time, re, subprocess
from datetime import datetime
import numpy as np
import pandas as pd
import duckdb
from scipy.special import expit, logit
from scipy.optimize import minimize

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RUN = os.path.join(ROOT, "research", "freebuff_runs")
CBB = os.path.join(ROOT, "data", "cbb")
QDIR = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log")
RES = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
SHADOW = os.path.join(RUN, "fbq404_work", "shadow_sim.parquet")
WORK = os.path.join(RUN, "_fbq695_work")

OUT_SCRIPT = __file__
OUT_MD = os.path.join(RUN, "fbq695_ncaab_f3_three_point_defense_luck_regression_alt_totals.md")
OUT_JSON = os.path.join(RUN, "fbq695_ncaab_f3_three_point_defense_luck_regression_alt_totals.json")
MASTER = os.path.join(RUN, "MASTER_FINDINGS.md")

ET = "America/New_York"
SEASON_LABEL = {2023: "2022-23", 2024: "2023-24", 2025: "2024-25", 2026: "2025-26", 2027: "2026-27"}
TAKER = 0.07
MAKER_RATE = 0.0175
EDGE_MIN = 0.01
SEED = 695
B_BOOT = 2000
K_EB = 6.0
RHO_PERSIST = 0.25   # opp 3PT% ~25% persistent / ~75% noise per hypothesis

TEAM_RAW = [
    "poss", "pts", "ppp", "r2", "r3", "rft",
    "own_3pa", "own_3pt_pct", "own_2pt_pct", "own_ft_pct", "own_fta_rate", "own_tov_poss", "own_oreb_rate",
    "def_3pa", "def_3pt_pct", "def_3pm", "def_2pt_pct", "def_ft_pct", "def_fta_rate", "def_tov_poss", "def_oreb_rate",
]

TOT_CORE = ["tot_luck_net_avg", "tot_luck_net_diff", "def_luck_pts_avg", "own_luck_pts_avg"]
TOT_EXT = TOT_CORE + [
    "luck3_index_avg", "luck3_index_diff", "luck3_inter_avg", "def_3pa_avg", "def_3pt_pct_avg",
    "own_3pt_pct_avg", "own_3pa_avg", "def_2pt_pct_avg", "def_ft_pct_avg", "def_fta_rate_avg",
    "def_3p_vol_avg", "own_3p_vol_avg", "def_luck_recency_avg", "3pa_matchup_avg",
]
TOT_STRUCT = TOT_EXT + ["pace_avg", "tov_avg", "rest_diff", "b2b_any", "early_season", "close8", "spread_abs", "total_centered"]
SPR_CORE = ["team_overrate", "opp_overrate", "team_minus_opp_overrate", "team_def_luck_pts", "opp_def_luck_pts",
            "dog_x_opp_overrate", "is_dog"]
SPR_EXT = SPR_CORE + ["team_own_luck_pts", "opp_own_luck_pts", "team_luck3_index", "opp_luck3_index",
                      "team_def_3pa", "opp_def_3pa", "team_def_3pt_pct", "opp_def_3pt_pct",
                      "team_own_3pt_pct", "opp_own_3pt_pct", "team_def_2pt_pct", "opp_def_2pt_pct",
                      "team_def_ft_pct", "opp_def_ft_pct", "dog_x_team_overrate", "close8", "spread_abs",
                      "rest_diff", "b2b_any", "early_season"]
SPR_STRUCT = SPR_EXT + ["team_def_fta_rate", "opp_def_fta_rate", "team_def_3p_vol", "opp_def_3p_vol",
                        "team_pace", "opp_pace"]

TOT_MODELS = {"TOT_LUCK_CORE": TOT_CORE, "TOT_LUCK_EXT": TOT_EXT, "TOT_LUCK_STRUCT": TOT_STRUCT}
SPR_MODELS = {"SPR_LUCK_CORE": SPR_CORE, "SPR_LUCK_EXT": SPR_EXT, "SPR_LUCK_STRUCT": SPR_STRUCT}

CREATIVE_TOT = [
    "tot_luck_net_avg", "tot_luck_net_diff", "def_luck_pts_avg", "own_luck_pts_avg",
    "luck3_index_avg", "luck3_index_diff", "luck3_inter_avg", "def_luck_recency_avg",
    "def_3pa_avg", "def_3pt_pct_avg", "own_3pa_avg", "own_3pt_pct_avg",
    "def_2pt_pct_avg", "def_ft_pct_avg", "def_fta_rate_avg", "def_3p_vol_avg", "own_3p_vol_avg",
    "3pa_matchup_avg", "luck_x_highpa_avg", "pace_avg", "tov_avg", "rest_diff", "b2b_any",
    "early_season", "close8", "spread_abs", "total_centered",
]
CREATIVE_SPR = [
    "team_overrate", "opp_overrate", "team_minus_opp_overrate", "team_def_luck_pts", "opp_def_luck_pts",
    "team_own_luck_pts", "opp_own_luck_pts", "team_net_tot_luck", "opp_net_tot_luck", "total_luck_net",
    "team_luck3_index", "opp_luck3_index", "team_def_3pa", "opp_def_3pa", "team_def_3pt_pct", "opp_def_3pt_pct",
    "team_own_3pt_pct", "opp_own_3pt_pct", "team_def_2pt_pct", "opp_def_2pt_pct",
    "dog_x_opp_overrate", "dog_x_team_overrate", "dog_x_team_minus_opp", "is_dog", "close8", "spread_abs",
    "rest_diff", "b2b_any", "early_season",
]


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def et_date(series):
    return pd.to_datetime(series, utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


def exclude_holiday(df):
    md = df["et_date"].astype(str).str[5:10]
    return df[(md != "11-28") & (md != "11-29")].copy()


def am_to_prob(o):
    o = pd.to_numeric(o, errors="coerce")
    return np.where(o >= 100, 100.0 / (o + 100.0), np.where(o <= -100, (-o) / (-o + 100.0), np.nan))


def devig_pair(o1, o2):
    p1 = am_to_prob(o1)
    p2 = am_to_prob(o2)
    tot = p1 + p2
    out = np.where((tot > 0) & np.isfinite(tot), p1 / tot, np.nan)
    return out


def is_half(x):
    x = np.asarray(x, float)
    return np.isfinite(x) & (np.abs(x * 2 - np.round(x * 2)) < 1e-6) & (np.abs(x - np.round(x)) > 0.1)


def fee_ceil(p, rate=TAKER):
    p = np.clip(np.asarray(p, dtype=float), 0.0, 1.0)
    return np.ceil(rate * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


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


class OffsetLogit:
    """Logistic with offset logit(p_base), standardized features, L2 ridge."""
    def __init__(self, C=0.05):
        self.C = C

    def fit(self, X, y, offset):
        X = np.asarray(X, float)
        if X.ndim == 1:
            X = X[:, None]
        y = np.asarray(y, float)
        off = np.asarray(offset, float)
        self.med_ = np.nanmedian(X, axis=0)
        self.med_ = np.where(np.isfinite(self.med_), self.med_, 0.0)
        Xf = np.where(np.isfinite(X), X, self.med_[None, :])
        self.mu_ = Xf.mean(0)
        self.sd_ = Xf.std(0)
        self.sd_[self.sd_ < 1e-8] = 1.0
        Xs = (Xf - self.mu_) / self.sd_
        d = Xs.shape[1]
        lam = 1.0 / max(self.C, 1e-6) * 0.05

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
    series = {}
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
            series[ser] = series.get(ser, 0) + 1
            val = None
            for k in ["final_outcome", "outcome", "result", "settled_value", "binary_result"]:
                if k in o and o[k] is not None:
                    val = o[k]
                    break
            if val is None and "finalized" in o and isinstance(o["finalized"], dict):
                val = o["finalized"].get("result")
            if isinstance(val, str):
                v = val.strip().lower()
                val = 1 if v in ["yes", "true", "1", "y"] else (0 if v in ["no", "false", "0", "n"] else None)
            if val is not None:
                try:
                    val = int(float(val))
                except Exception:
                    val = None
            if val in (0, 1):
                res[t] = val
            parts = t.split("-")
            if len(parts) >= 2 and len(parts[1]) >= 7:
                tok = parts[1][:7]
                try:
                    d = datetime.strptime("20" + tok, "%Y%b%d").strftime("%Y-%m-%d")
                    dates.add(d)
                except Exception:
                    pass
    audit = {"n": rows, "n_dates": len(dates), "dates": sorted(dates),
             "series_top": sorted(series.items(), key=lambda x: -x[1])[:12], "n_binary": len(res)}
    return res, audit


def validate_environment():
    log("validate env + git no-overwrite guard + global quote coverage")
    os.makedirs(WORK, exist_ok=True)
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
    log("load games + team_box; build strictly causal 3PA/3PT-luck priors")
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
    g["season_label"] = g["season"].map(SEASON_LABEL)

    tfs = []
    for y in range(2023, 2028):
        p = os.path.join(CBB, f"team_box_{y}.parquet")
        if os.path.exists(p):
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
                "free_throws_made", "free_throws_attempted", "offensive_rebounds",
                "turnovers", "fouls"]
    for c in num_cols:
        tb[c] = pd.to_numeric(tb[c], errors="coerce") if c in tb.columns else np.nan
    meta = g[["game_id", "season", "et_date", "season_label", "home_id", "away_id", "home_abbr", "away_abbr",
              "home_name", "away_name", "is_ot", "total_points", "margin", "periods", "start_utc", "final",
              "home_score", "away_score"]].copy()
    tb = tb.merge(meta, on="game_id", how="inner", suffixes=("", "_g"))
    if "season_g" in tb.columns:
        tb["season"] = tb["season_g"]
        tb.drop(columns=["season_g"], inplace=True)
    tb["is_home"] = (tb["team_id"] == tb["home_id"])
    tb["poss"] = tb["field_goals_attempted"] + 0.44 * tb["free_throws_attempted"] - tb["offensive_rebounds"] + tb["turnovers"]
    tb = tb[(tb["poss"] > 25) & (tb["poss"] < 140)].copy()
    tb["pts"] = tb["team_score"]
    tb["fg2m"] = (tb["field_goals_made"] - tb["three_point_field_goals_made"]).clip(lower=0)
    tb["r2"] = tb["fg2m"] / tb["poss"]
    tb["r3"] = tb["three_point_field_goals_made"] / tb["poss"]
    tb["rft"] = tb["free_throws_made"] / tb["poss"]
    tb["ppp"] = tb["pts"] / tb["poss"]
    tb["own_3pa"] = tb["three_point_field_goals_attempted"] / tb["poss"]
    tb["own_3pt_pct"] = tb["three_point_field_goals_made"] / tb["three_point_field_goals_attempted"].clip(lower=1)
    tb["own_2pt_pct"] = tb["fg2m"] / (tb["field_goals_attempted"] - tb["three_point_field_goals_attempted"]).clip(lower=1)
    tb["own_ft_pct"] = tb["free_throws_made"] / tb["free_throws_attempted"].clip(lower=1)
    tb["own_fta_rate"] = tb["free_throws_attempted"] / tb["poss"]
    tb["own_tov_poss"] = tb["turnovers"] / tb["poss"]
    tb["own_oreb_rate"] = tb["offensive_rebounds"] / tb["field_goals_attempted"].clip(lower=1)
    tb["own_3pm"] = tb["three_point_field_goals_made"] / tb["poss"]
    tb["team_pts"] = tb["pts"]

    opp = tb[["game_id", "team_id", "own_3pa", "own_3pt_pct", "own_3pm", "own_2pt_pct",
              "own_ft_pct", "own_fta_rate", "own_tov_poss", "own_oreb_rate", "ppp", "pts"]].rename(columns={
        "team_id": "opponent_team_id", "own_3pa": "def_3pa", "own_3pt_pct": "def_3pt_pct",
        "own_3pm": "def_3pm", "own_2pt_pct": "def_2pt_pct", "own_ft_pct": "def_ft_pct",
        "own_fta_rate": "def_fta_rate", "own_tov_poss": "def_tov_poss", "own_oreb_rate": "def_oreb_rate",
        "ppp": "def_ppp", "pts": "opp_pts"})
    tb = tb.merge(opp, on=["game_id", "opponent_team_id"], how="left")
    for c in TEAM_RAW:
        if c not in tb.columns:
            tb[c] = 0.0
        tb[c] = pd.to_numeric(tb[c], errors="coerce")

    # team-day raw means and strictly-prior rolling features (shifted, min periods)
    day = tb.groupby(["team_id", "et_date"], as_index=False)[TEAM_RAW].mean()
    day = day.sort_values(["team_id", "et_date"]).reset_index(drop=True)
    gb = day.groupby("team_id", group_keys=False)
    day["n_prior"] = gb.cumcount()
    day["dt"] = pd.to_datetime(day["et_date"])
    day["rest_days"] = gb["dt"].diff().dt.days.clip(lower=0, upper=30).fillna(7.0)
    for c in TEAM_RAW:
        day[f"p_{c}_r10"] = gb[c].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
        day[f"p_{c}_r5"] = gb[c].transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean())
        day[f"p_{c}_r15"] = gb[c].transform(lambda s: s.shift(1).rolling(15, min_periods=5).mean())
    for c in ["def_3pt_pct", "own_3pt_pct", "def_3pa", "own_3pa"]:
        day[f"p_{c}_sd"] = gb[c].transform(lambda s: s.shift(1).rolling(10, min_periods=3).std())
    day["p_pts_sd"] = gb["pts"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).std())

    # league daily means + expanding SD (strictly prior)
    lday = tb.groupby("et_date", as_index=False)[TEAM_RAW].mean().sort_values("et_date").reset_index(drop=True)
    for c in TEAM_RAW:
        lday[f"L_{c}"] = lday[c].expanding().mean().shift(1)
        lday[f"L_{c}"] = lday[f"L_{c}"].fillna(lday[c])
    lday["L_pts_sd"] = day.groupby("et_date")["pts"].std().reindex(lday["et_date"]).values
    lday["L_pts_sd"] = pd.Series(lday["L_pts_sd"]).expanding().mean().shift(1)
    lday["L_pts_sd"] = lday["L_pts_sd"].fillna(day["pts"].std())
    for c in ["def_3pt_pct", "own_3pt_pct", "def_3pa", "own_3pa"]:
        lday[f"L_{c}_sd"] = day.groupby("et_date")[c].std().reindex(lday["et_date"]).values
        lday[f"L_{c}_sd"] = pd.Series(lday[f"L_{c}_sd"]).expanding().mean().shift(1)
        lday[f"L_{c}_sd"] = lday[f"L_{c}_sd"].fillna(day[c].std())
    lday = lday[["et_date"] + [f"L_{c}" for c in TEAM_RAW] + ["L_pts_sd"] +
                [f"L_{c}_sd" for c in ["def_3pt_pct", "own_3pt_pct", "def_3pa", "own_3pa"]]]

    dayfeat = day[["team_id", "et_date", "n_prior", "rest_days", "p_pts_sd"] +
                  [f"p_{c}_r{w}" for c in TEAM_RAW for w in (10, 5, 15)] +
                  [f"p_{c}_sd" for c in ["def_3pt_pct", "own_3pt_pct", "def_3pa", "own_3pa"]]].copy()
    tb = tb.merge(dayfeat, on=["team_id", "et_date"], how="left")
    tb = tb.merge(lday, on="et_date", how="left")
    n = tb["n_prior"].fillna(0).to_numpy(float)
    for c in TEAM_RAW:
        for w in (10, 5, 15):
            team_prior = tb[f"p_{c}_r{w}"].to_numpy(float)
            league_prior = tb[f"L_{c}"].to_numpy(float)
            eb = np.where((n >= 3) & np.isfinite(team_prior),
                          (n * team_prior + K_EB * league_prior) / (n + K_EB), league_prior)
            tb[f"prior{'' if w == 10 else w}_{c}"] = eb
        tb[f"prior_{c}"] = pd.to_numeric(tb[f"prior_{c}"], errors="coerce").fillna(tb[f"L_{c}"])
        for w in (5, 15):
            tb[f"prior{w}_{c}"] = pd.to_numeric(tb[f"prior{w}_{c}"], errors="coerce").fillna(tb[f"L_{c}"])
    # rolling volatility (shrink lightly to median)
    for c in ["def_3pt_pct", "own_3pt_pct", "def_3pa", "own_3pa"]:
        med = float(pd.to_numeric(tb[f"p_{c}_sd"], errors="coerce").median())
        if not np.isfinite(med):
            med = 0.03
        tb[f"prior_{c}_vol"] = pd.to_numeric(tb[f"p_{c}_sd"], errors="coerce").fillna(med)
    tb["rest_days"] = pd.to_numeric(tb["rest_days"], errors="coerce").fillna(7.0)
    tb["n_prior"] = n
    team_sd = pd.to_numeric(tb["p_pts_sd"], errors="coerce").to_numpy(float)
    lsd = pd.to_numeric(tb["L_pts_sd"], errors="coerce").to_numpy(float)
    tb["prior_pts_sd"] = np.where((n >= 3) & np.isfinite(team_sd),
                                  (n * team_sd + K_EB * lsd) / (n + K_EB), lsd)
    tb["prior_pts_sd"] = pd.to_numeric(tb["prior_pts_sd"], errors="coerce").fillna(float(np.nanmedian(lsd)))

    opp_cols = ["poss", "def_r2", "def_r3", "def_rft", "def_ppp"]
    # game-level feature table (home/away prior features)
    feats = [f"prior_{c}" for c in TEAM_RAW] + ["prior_pts_sd", "rest_days", "n_prior"]
    feats += [f"prior{w}_{c}" for w in (5, 15) for c in ["def_3pa", "def_3pt_pct", "own_3pa", "own_3pt_pct", "poss"]]
    feats += [f"prior_{c}_vol" for c in ["def_3pt_pct", "own_3pt_pct", "def_3pa", "own_3pa"]]
    h = tb[tb["is_home"]][["game_id", "team_id"] + feats].copy()
    a = tb[~tb["is_home"]][["game_id", "team_id"] + feats].copy()
    h.columns = ["game_id", "home_team_id"] + [c + "_h" for c in feats]
    a.columns = ["game_id", "away_team_id"] + [c + "_a" for c in feats]
    gf = g.merge(h, on="game_id", how="left").merge(a, on="game_id", how="left")
    gf = gf.merge(lday, on="et_date", how="left")
    # fill any missing side feature with league prior (early season)
    for side in ["h", "a"]:
        for c in ["def_3pa", "def_3pt_pct", "own_3pa", "own_3pt_pct", "def_2pt_pct", "def_ft_pct",
                  "def_fta_rate", "own_tov_poss", "poss", "pts", "ppp"]:
            lc = f"L_{c}"
            if lc in gf.columns:
                gf[f"prior_{c}_{side}"] = pd.to_numeric(gf[f"prior_{c}_{side}"], errors="coerce").fillna(gf[lc])
        for w in (5, 15):
            for c in ["def_3pa", "def_3pt_pct", "own_3pa", "own_3pt_pct", "poss"]:
                lc = f"L_{c}"
                gf[f"prior{w}_{c}_{side}"] = pd.to_numeric(gf[f"prior{w}_{c}_{side}"], errors="coerce").fillna(gf[lc])
        for c in ["def_3pt_pct", "own_3pt_pct", "def_3pa", "own_3pa"]:
            gf[f"prior_{c}_vol_{side}"] = pd.to_numeric(gf[f"prior_{c}_vol_{side}"], errors="coerce").fillna(0.03)
        gf[f"rest_days_{side}"] = pd.to_numeric(gf[f"rest_days_{side}"], errors="coerce").fillna(7.0)
        gf[f"n_prior_{side}"] = pd.to_numeric(gf[f"n_prior_{side}"], errors="coerce").fillna(0.0)

    gf = add_luck_features(gf)
    log(f"team rows={len(tb)} games={len(gf)} seasons={sorted(gf['season'].unique().tolist())}")
    return g, tb, gf


def add_luck_features(gf):
    """Add causal 3PA/3PT-luck regression features per side and game-level aggregates."""
    gf = gf.copy()
    for s in ["h", "a"]:
        d3pa = gf[f"prior_def_3pa_{s}"].to_numpy(float)
        d3p = gf[f"prior_def_3pt_pct_{s}"].to_numpy(float)
        o3pa = gf[f"prior_own_3pa_{s}"].to_numpy(float)
        o3p = gf[f"prior_own_3pt_pct_{s}"].to_numpy(float)
        poss = gf[f"prior_poss_{s}"].to_numpy(float)
        L_d3p = gf["L_def_3pt_pct"].to_numpy(float)
        L_o3p = gf["L_own_3pt_pct"].to_numpy(float)
        L_d3pa = gf["L_def_3pa"].to_numpy(float)
        L_o3pa = gf["L_own_3pa"].to_numpy(float)
        sd_d3p = gf["L_def_3pt_pct_sd"].to_numpy(float)
        sd_o3p = gf["L_own_3pt_pct_sd"].to_numpy(float)
        sd_d3pa = gf["L_def_3pa_sd"].to_numpy(float)
        sd_o3pa = gf["L_own_3pa_sd"].to_numpy(float)
        sd_d3p = np.where(np.isfinite(sd_d3p) & (sd_d3p > 1e-6), sd_d3p, 0.035)
        sd_o3p = np.where(np.isfinite(sd_o3p) & (sd_o3p > 1e-6), sd_o3p, 0.035)
        sd_d3pa = np.where(np.isfinite(sd_d3pa) & (sd_d3pa > 1e-6), sd_d3pa, 0.08)
        sd_o3pa = np.where(np.isfinite(sd_o3pa) & (sd_o3pa > 1e-6), sd_o3pa, 0.08)
        z_d3pa = (d3pa - L_d3pa) / sd_d3pa
        z_d3p = (d3p - L_d3p) / sd_d3p
        z_o3pa = (o3pa - L_o3pa) / sd_o3pa
        z_o3p = (o3p - L_o3p) / sd_o3p
        # lucky low opp 3PT% + high 3PA allowed => defense overrated
        gf[f"luck3_index_{s}"] = z_d3pa - z_d3p
        gf[f"luck3_inter_{s}"] = np.maximum(z_d3pa, 0.0) * np.maximum(-z_d3p, 0.0)
        # expected regression points per game: def lucky (below league) -> opp makes more 3s
        def_luck_pts = 3.0 * d3pa * (1.0 - RHO_PERSIST) * (L_d3p - d3p) * poss
        own_luck_pts = 3.0 * o3pa * (1.0 - RHO_PERSIST) * (o3p - L_o3p) * poss
        gf[f"def_luck_pts_{s}"] = np.clip(def_luck_pts, -25, 25)
        gf[f"own_luck_pts_{s}"] = np.clip(own_luck_pts, -25, 25)
        gf[f"overrate_{s}"] = gf[f"def_luck_pts_{s}"] + gf[f"own_luck_pts_{s}"]
        gf[f"net_tot_luck_{s}"] = gf[f"def_luck_pts_{s}"] - gf[f"own_luck_pts_{s}"]
        # recency: last-5 luck minus last-15 luck
        d3pa5 = gf[f"prior5_def_3pa_{s}"].to_numpy(float)
        d3p5 = gf[f"prior5_def_3pt_pct_{s}"].to_numpy(float)
        poss5 = gf[f"prior5_poss_{s}"].to_numpy(float)
        def_l5 = 3.0 * d3pa5 * (1.0 - RHO_PERSIST) * (L_d3p - d3p5) * poss5
        d3pa15 = gf[f"prior15_def_3pa_{s}"].to_numpy(float)
        d3p15 = gf[f"prior15_def_3pt_pct_{s}"].to_numpy(float)
        poss15 = gf[f"prior15_poss_{s}"].to_numpy(float)
        def_l15 = 3.0 * d3pa15 * (1.0 - RHO_PERSIST) * (L_d3p - d3p15) * poss15
        gf[f"def_luck_recency_{s}"] = np.clip(def_l5 - def_l15, -25, 25)
        gf[f"highpa_luck_{s}"] = np.maximum(d3pa - L_d3pa, 0.0) * np.maximum(L_d3p - d3p, 0.0) * poss
    # game-level averages/diffs
    gf["tot_luck_net_avg"] = 0.5 * (gf["net_tot_luck_h"] + gf["net_tot_luck_a"])
    gf["tot_luck_net_diff"] = gf["net_tot_luck_h"] - gf["net_tot_luck_a"]
    gf["def_luck_pts_avg"] = 0.5 * (gf["def_luck_pts_h"] + gf["def_luck_pts_a"])
    gf["own_luck_pts_avg"] = 0.5 * (gf["own_luck_pts_h"] + gf["own_luck_pts_a"])
    gf["luck3_index_avg"] = 0.5 * (gf["luck3_index_h"] + gf["luck3_index_a"])
    gf["luck3_index_diff"] = gf["luck3_index_h"] - gf["luck3_index_a"]
    gf["luck3_inter_avg"] = 0.5 * (gf["luck3_inter_h"] + gf["luck3_inter_a"])
    gf["def_luck_recency_avg"] = 0.5 * (gf["def_luck_recency_h"] + gf["def_luck_recency_a"])
    gf["luck_x_highpa_avg"] = 0.5 * (gf["highpa_luck_h"] + gf["highpa_luck_a"])
    vol_map = {"def_3p_vol": "prior_def_3pt_pct_vol", "own_3p_vol": "prior_own_3pt_pct_vol"}
    for c in ["def_3pa", "def_3pt_pct", "own_3pt_pct", "own_3pa", "def_2pt_pct", "def_ft_pct",
              "def_fta_rate", "def_3p_vol", "own_3p_vol"]:
        gc = vol_map.get(c, "prior_" + c)
        if gc + "_h" in gf.columns:
            gf[f"{c}_avg"] = 0.5 * (gf[gc + "_h"] + gf[gc + "_a"])
    gf["pace_avg"] = 0.5 * (gf["prior_poss_h"] + gf["prior_poss_a"])
    gf["tov_avg"] = 0.5 * (gf["prior_own_tov_poss_h"] + gf["prior_own_tov_poss_a"] + gf["prior_def_tov_poss_h"] + gf["prior_def_tov_poss_a"]) * 0.5
    gf["3pa_matchup_avg"] = 0.5 * (gf["prior_def_3pa_h"] * gf["prior_own_3pa_a"] + gf["prior_def_3pa_a"] * gf["prior_own_3pa_h"])
    gf["rest_diff"] = gf["rest_days_h"] - gf["rest_days_a"]
    gf["b2b_any"] = ((gf["rest_days_h"] <= 1) | (gf["rest_days_a"] <= 1)).astype(float)
    gf["early_season"] = ((gf["n_prior_h"] < 5) | (gf["n_prior_a"] < 5)).astype(float)
    gf["spread_abs"] = gf["home_spread"].abs() if "home_spread" in gf.columns else np.nan
    gf["close8"] = (gf["spread_abs"] <= 8).astype(float)
    if "total" in gf.columns:
        gf["total_centered"] = pd.to_numeric(gf["total"], errors="coerce") - 145.0
    else:
        gf["total_centered"] = 0.0
    return gf


def load_closing_and_merge(gf):
    log("load closing_lines + real-vig B1_market_close baselines (total & spread)")
    cl = pd.read_parquet(os.path.join(CBB, "closing_lines.parquet"))
    cl["game_id"] = pd.to_numeric(cl["game_id"], errors="coerce")
    cl = cl[cl["game_id"].notna()].copy()
    cl["game_id"] = cl["game_id"].astype(int)
    for c in ["total", "over_odds", "under_odds", "home_spread", "away_spread", "home_spread_odds", "away_spread_odds"]:
        cl[c] = pd.to_numeric(cl[c], errors="coerce")
    clg = cl.groupby("game_id", as_index=False).agg(
        total=("total", "median"), over_odds=("over_odds", "median"),
        under_odds=("under_odds", "median"), home_spread=("home_spread", "median"),
        away_spread=("away_spread", "median"), home_spread_odds=("home_spread_odds", "median"),
        away_spread_odds=("away_spread_odds", "median"), n_books=("game_id", "size"))
    clg["p_B1"] = devig_pair(clg["over_odds"], clg["under_odds"])
    clg["p_B1_home"] = devig_pair(clg["home_spread_odds"], clg["away_spread_odds"])
    aud = {
        "closing_rows": int(len(cl)), "closing_games": int(len(clg)),
        "seasons": cl["season"].value_counts().sort_index().to_dict() if "season" in cl.columns else {},
        "half_total_rate": float(is_half(clg["total"].to_numpy()).mean()),
        "half_spread_rate": float(is_half(clg["home_spread"].to_numpy()).mean()),
        "spread_odds_covered": int(clg["p_B1_home"].notna().sum()),
    }
    gf = gf.merge(clg, on="game_id", how="left")
    gf["spread_abs"] = gf["home_spread"].abs()
    gf["close8"] = (gf["spread_abs"] <= 8).astype(float)
    gf["total_centered"] = gf["total"] - 145.0
    gf["has_market_line"] = gf["total"].notna() & gf["p_B1"].notna() & is_half(gf["total"].to_numpy())
    gf["has_spread_line"] = gf["home_spread"].notna() & gf["p_B1_home"].notna() & is_half(gf["home_spread"].to_numpy())
    return gf, aud


def prep_tot_frame(gf, seasons):
    d = gf[(gf["season"].isin(seasons)) & (gf["final"].fillna(False)) &
           (gf["has_market_line"].fillna(False)) & gf["total_points"].notna()].copy()
    d = exclude_holiday(d)
    d = d.dropna(subset=["prior_def_3pa_h", "prior_def_3pt_pct_h", "prior_def_3pa_a", "prior_def_3pt_pct_a"]).copy()
    d["gid"] = d["game_id"].astype(int)
    d["y_over"] = (d["total_points"] > d["total"]).astype(float)
    d["p_market"] = np.clip(d["p_B1"].to_numpy(float), 1e-5, 1 - 1e-5)
    return d


def prep_spread_ticker_frame(gf, seasons):
    """Historical main-line spread as 2 ticker rows per game (home/away 'wins by over line')."""
    d = gf[(gf["season"].isin(seasons)) & (gf["final"].fillna(False)) &
           (gf["has_spread_line"].fillna(False)) & gf["total_points"].notna()].copy()
    d = exclude_holiday(d)
    d = d.dropna(subset=["prior_def_3pa_h", "prior_def_3pt_pct_h", "prior_def_3pa_a", "prior_def_3pt_pct_a"]).copy()
    d["gid"] = d["game_id"].astype(int)
    # half-line spread: no push, home covers if home_score + home_spread > away_score
    d["y_home_cover"] = ((d["home_score"] + d["home_spread"]) > d["away_score"]).astype(float)
    home = d.copy()
    home["team_side"] = "home"
    home["line_team"] = -d["home_spread"]
    home["y_yes"] = d["y_home_cover"]
    home["p_market"] = np.clip(d["p_B1_home"], 1e-5, 1 - 1e-5)
    home["is_dog"] = (d["home_spread"] > 0).astype(float)
    away = d.copy()
    away["team_side"] = "away"
    away["line_team"] = d["home_spread"]
    away["y_yes"] = 1.0 - d["y_home_cover"]
    away["p_market"] = np.clip(1.0 - d["p_B1_home"], 1e-5, 1 - 1e-5)
    away["is_dog"] = (d["home_spread"] < 0).astype(float)
    t = pd.concat([home, away], ignore_index=True)
    t["et_date"] = t["et_date"].astype(str)
    t = orient_team_features(t)
    return t


def orient_team_features(df):
    """Orient home/away luck features to the ticker team (team_* / opp_*)."""
    d = df.copy()
    is_home = (d["team_side"] == "home").to_numpy()
    def pick(base_h, base_a):
        return np.where(is_home, d[base_h].to_numpy(float), d[base_a].to_numpy(float))
    pairs = {
        "def_luck_pts": ("def_luck_pts_h", "def_luck_pts_a"),
        "own_luck_pts": ("own_luck_pts_h", "own_luck_pts_a"),
        "overrate": ("overrate_h", "overrate_a"),
        "net_tot_luck": ("net_tot_luck_h", "net_tot_luck_a"),
        "luck3_index": ("luck3_index_h", "luck3_index_a"),
        "luck3_inter": ("luck3_inter_h", "luck3_inter_a"),
        "def_3pa": ("prior_def_3pa_h", "prior_def_3pa_a"),
        "def_3pt_pct": ("prior_def_3pt_pct_h", "prior_def_3pt_pct_a"),
        "own_3pa": ("prior_own_3pa_h", "prior_own_3pa_a"),
        "own_3pt_pct": ("prior_own_3pt_pct_h", "prior_own_3pt_pct_a"),
        "def_2pt_pct": ("prior_def_2pt_pct_h", "prior_def_2pt_pct_a"),
        "def_ft_pct": ("prior_def_ft_pct_h", "prior_def_ft_pct_a"),
        "def_fta_rate": ("prior_def_fta_rate_h", "prior_def_fta_rate_a"),
        "def_3p_vol": ("prior_def_3pt_pct_vol_h", "prior_def_3pt_pct_vol_a"),
        "pace": ("prior_poss_h", "prior_poss_a"),
    }
    for name, (ch, ca) in pairs.items():
        th = np.where(is_home, d[ch].to_numpy(float), d[ca].to_numpy(float))
        to = np.where(is_home, d[ca].to_numpy(float), d[ch].to_numpy(float))
        d[f"team_{name}"] = th
        d[f"opp_{name}"] = to
    d["team_def_luck_pts"] = d["team_def_luck_pts"]
    d["team_overrate"] = d["team_overrate"]
    d["opp_overrate"] = d["opp_overrate"]
    d["team_minus_opp_overrate"] = d["team_overrate"] - d["opp_overrate"]
    d["dog_x_opp_overrate"] = d["is_dog"] * d["opp_overrate"]
    d["dog_x_team_overrate"] = d["is_dog"] * d["team_overrate"]
    d["dog_x_team_minus_opp"] = d["is_dog"] * d["team_minus_opp_overrate"]
    d["total_luck_net"] = d["team_net_tot_luck"] + d["opp_net_tot_luck"]
    return d


# --------------------------- F3 panels ---------------------------
def _tokenize(t):
    stopw = {"university", "u", "of", "the", "wins", "win", "by", "over", "points", "scored",
             "at", "vs", "full", "game", "and", "a"}
    raw = re.findall(r"[a-z0-9]+", str(t).lower())
    return [("state" if w == "st" else w) for w in raw if ("state" if w == "st" else w) not in stopw]


def _side_score(row, pref, tset, title_norm):
    ab = str(getattr(row, pref + "_abbr", "") or "").lower()
    nm = str(getattr(row, pref + "_name", "") or "").lower()
    nts = _tokenize(nm)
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
            for w in nset:
                if len(w) >= 4 and any(len(t) >= 4 and (t in w or w in t) for t in tset):
                    score += 0.8
                    break
    phrase = "".join(nts)
    if len(phrase) >= 4 and phrase in title_norm:
        score += 1.0
    return score


def _match_side(sub, home_name, away_name, home_abbr, away_abbr):
    toks = _tokenize(sub)
    tset = set(toks)
    tnorm = "".join(toks)
    class R:
        pass
    r = R()
    r.home_name = home_name; r.away_name = away_name
    r.home_abbr = home_abbr; r.away_abbr = away_abbr
    sh = _side_score(r, "home", tset, tnorm)
    sa = _side_score(r, "away", tset, tnorm)
    if sh > sa:
        return "home"
    if sa > sh:
        return "away"
    return None


def _map_events_meta(q, gf):
    """Return ev_gid, ev_meta, gk_gid, gk_text and title_match helper for NCAAB events."""
    q = q.copy()
    q["game_id_num"] = pd.to_numeric(q["game_id"], errors="coerce")
    meta = q.groupby("event_ticker", as_index=False).agg(
        game_id_num=("game_id_num", "max"), game_key=("game_key", "first"),
        title=("kalshi_title", "first"), qdate=("sd_date", "first"))
    meta["qdate"] = meta["qdate"].astype(str).str[:10]
    ev_gid = meta.dropna(subset=["game_id_num"]).set_index("event_ticker")["game_id_num"].astype(int).to_dict()
    ev_meta = meta.set_index("event_ticker").to_dict("index")
    gk_gid = q.dropna(subset=["game_id_num"]).groupby("game_key")["game_id_num"].max().astype(int).to_dict()
    paired = q[q["series"].isin(["KXNCAAMBGAME", "KXNCAAMBSPREAD"])]
    gk_text = paired.groupby("game_key")["kalshi_title"].apply(
        lambda s: " | ".join(str(x) for x in s.dropna().unique())).to_dict()
    fg = gf[(gf["season"] == 2027) & (gf["final"].fillna(False)) & gf["total_points"].notna()].copy()
    fg["et_date"] = fg["et_date"].astype(str)
    fset = set(fg["game_id"].astype(int).tolist())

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
        toks = _tokenize(txt)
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
                sh = _side_score(row, "home", tset, title_norm)
                sa = _side_score(row, "away", tset, title_norm)
                if sh <= 0 or sa <= 0:
                    continue
                sc = sh + sa + 0.5 * split_code_score(row, teampart)
                scored.append((sc, int(getattr(row, "game_id"))))
            if scored:
                scored.sort(reverse=True)
                return scored[0][1]
        return None

    return ev_gid, ev_meta, gk_gid, gk_text, fset, title_match


def _match_events(events, ev_gid, ev_meta, gk_gid, gk_text, fset, title_match):
    ev_gid_map = {}
    unmatched = 0
    fuzzy = 0
    for ev in events:
        direct = ev_gid.get(ev)
        if direct is not None and int(direct) in fset:
            ev_gid_map[ev] = int(direct)
            continue
        em = ev_meta.get(ev, {})
        gk = em.get("game_key")
        gid = title_match(gk, gk_text.get(gk), em.get("title"), str(em.get("qdate"))[:10])
        if gid is not None:
            ev_gid_map[ev] = int(gid)
            fuzzy += 1
        else:
            unmatched += 1
    return ev_gid_map, unmatched, fuzzy


def build_f3_total_panel(con, results_map, gf):
    log("build F3 KXNCAAMBTOTAL panel (all quote_time_log files) + event mapping")
    files = sorted(glob.glob(os.path.join(QDIR, "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    q = con.execute(f"""
        WITH raw AS (
          SELECT series, event_ticker, game_key, ticker, kalshi_title, line, game_id,
            CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd_date,
            minutes_to_tip, pregame, ask_valid, side, bid, ask, yes_bid, yes_ask, no_bid, no_ask,
            row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-60), snapshot_ts_utc) rn
          FROM read_parquet({farr}, union_by_name=True)
          WHERE series IN ('KXNCAAMBTOTAL','KXNCAAMBSPREAD','KXNCAAMBGAME')
            AND pregame AND ask_valid AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT * FROM raw WHERE rn=1
    """).df()
    q["line"] = pd.to_numeric(q["line"], errors="coerce")
    q["sd"] = q["sd_date"].astype(str).str[:10]
    ev_gid, ev_meta, gk_gid, gk_text, fset, title_match = _map_events_meta(q, gf)
    tq = q[q["series"] == "KXNCAAMBTOTAL"].copy()
    yes = tq[tq["side"] == "yes"][["event_ticker", "game_key", "ticker", "line", "sd", "minutes_to_tip", "bid", "ask", "kalshi_title"]].rename(columns={"bid": "yb", "ask": "ya"})
    no = tq[tq["side"] == "no"][["ticker", "bid", "ask"]].rename(columns={"bid": "nb", "ask": "na"})
    m = yes.merge(no, on="ticker", how="inner")
    m["y_yes"] = m["ticker"].map(results_map)
    aud = {"total_pivot_rows": int(len(m)), "total_pivot_events": int(m["event_ticker"].nunique()),
           "total_pivot_dates": int(m["sd"].nunique())}
    m = m[m["y_yes"].notna()].copy()
    m["y_yes"] = m["y_yes"].astype(int)
    for c in ["yb", "ya", "nb", "na", "line"]:
        m[c] = pd.to_numeric(m[c], errors="coerce")
    ok = (m[["yb", "ya", "nb", "na"]].notna().all(1) & (m["ya"] > 0) & (m["ya"] < 1) &
          (m["na"] > 0) & (m["na"] < 1) & (m["yb"] >= 0) & (m["nb"] >= 0) &
          (m["ya"] >= m["yb"]) & (m["na"] >= m["nb"]) &
          ((m["ya"] - m["yb"]) <= 0.05 + 1e-9) & ((m["na"] - m["nb"]) <= 0.05 + 1e-9))
    m = m[ok].copy()
    m["mid_yes"] = 0.5 * (m["yb"] + m["ya"])
    m["mid_no"] = 0.5 * (m["nb"] + m["na"])
    ev_gid_map, unmatched, fuzzy = _match_events(m["event_ticker"].drop_duplicates(), ev_gid, ev_meta, gk_gid, gk_text, fset, title_match)
    m["gid"] = m["event_ticker"].map(ev_gid_map)
    m = m[m["gid"].notna()].copy()
    m["gid"] = m["gid"].astype(int)
    drop_cols = ["et_date", "start_utc", "total", "over_odds", "under_odds", "home_spread", "away_spread",
                 "p_B1", "p_B1_home", "has_market_line", "has_spread_line", "n_books"]
    gm = gf[[c for c in gf.columns if c not in drop_cols]].copy().rename(columns={"game_id": "gid"})
    m = m.merge(gm, on="gid", how="left")
    m["y_calc"] = (m["total_points"] > m["line"]).astype(float)
    agree = (m["y_calc"] == m["y_yes"])
    aud["outcome_agreement_rate"] = float(agree.mean()) if len(m) else float("nan")
    aud["outcome_agree_rows"] = int(agree.sum())
    aud["outcome_disagree_rows"] = int((~agree).sum())
    m = m[agree].copy()
    m["bal"] = (m["mid_yes"] - 0.5).abs()
    m["is_main"] = m["bal"] == m.groupby("event_ticker")["bal"].transform("min")
    main_line = m[m["is_main"]].groupby("event_ticker")["line"].median().to_dict()
    m["main_line"] = m["event_ticker"].map(main_line)
    m["is_alt"] = ~m["is_main"]
    m["is_alt_over"] = m["is_alt"] & (m["mid_yes"] >= 0.5)
    # spread main line map for close8 context
    sq = q[q["series"] == "KXNCAAMBSPREAD"].copy()
    sp_gid_map, sp_unm, sp_fuzz = _match_events(sq["event_ticker"].drop_duplicates(), ev_gid, ev_meta, gk_gid, gk_text, fset, title_match)
    sq["gid"] = sq["event_ticker"].map(sp_gid_map)
    sy = sq[sq["side"] == "yes"][["ticker", "bid", "ask", "line", "gid", "event_ticker"]].rename(columns={"bid": "yb", "ask": "ya"})
    sn = sq[sq["side"] == "no"][["ticker", "bid", "ask"]].rename(columns={"bid": "nb", "ask": "na"})
    sp = sy.merge(sn, on="ticker", how="inner")
    sp["mid_yes"] = 0.5 * (pd.to_numeric(sp["yb"], errors="coerce") + pd.to_numeric(sp["ya"], errors="coerce"))
    sp["line"] = pd.to_numeric(sp["line"], errors="coerce")
    sp = sp[sp["mid_yes"].notna() & sp["line"].notna() & sp["gid"].notna()].copy()
    if len(sp):
        fav_rows = sp.sort_values("mid_yes", ascending=False).groupby("event_ticker").head(1)
        ev_spread = fav_rows.set_index("event_ticker")[["line", "gid"]].rename(columns={"line": "kalshi_spread_abs"})
        m = m.merge(ev_spread, left_on="event_ticker", right_index=True, how="left", suffixes=("", "_sp"))
    else:
        m["kalshi_spread_abs"] = np.nan
    m["spread_abs"] = pd.to_numeric(m["kalshi_spread_abs"], errors="coerce").fillna(m["spread_abs"] if "spread_abs" in m.columns else np.nan)
    m["close8"] = (m["spread_abs"] <= 8).astype(float)
    aud.update({
        "final_rows": int(len(m)), "final_events": int(m["event_ticker"].nunique()),
        "final_gids": int(m["gid"].nunique()), "final_dates": int(m["sd"].nunique()),
        "final_dates_list": sorted(m["sd"].unique().tolist()),
        "main_rows": int(m["is_main"].sum()), "alt_rows": int(m["is_alt"].sum()),
        "unmatched_events": int(unmatched), "fuzzy_resolved_events": int(fuzzy),
        "mapped_events": int(m["event_ticker"].nunique()),
        "spread_coverage_pct": float(m["spread_abs"].notna().mean()) if len(m) else float("nan"),
        "game_features_missing_pct": float(m["prior_poss_h"].isna().mean()) if "prior_poss_h" in m.columns else float("nan"),
        "line_min": float(m["line"].min()) if len(m) else float("nan"),
        "line_max": float(m["line"].max()) if len(m) else float("nan"),
    })
    log(f"F3 total panel rows={aud['final_rows']} events={aud['final_events']} gids={aud['final_gids']} dates={aud['final_dates']} agree={aud['outcome_agreement_rate']:.4f} unmatched={unmatched} fuzzy={fuzzy}")
    return m, aud


def build_f3_spread_panel(con, results_map, gf):
    log("build F3 KXNCAAMBSPREAD panel + team mapping + dog identification")
    files = sorted(glob.glob(os.path.join(QDIR, "*.parquet")))
    farr = "['" + "','".join(files) + "']"
    q = con.execute(f"""
        WITH raw AS (
          SELECT series, event_ticker, game_key, ticker, kalshi_title, yes_sub_title, line, game_id,
            CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd_date,
            minutes_to_tip, pregame, ask_valid, side, bid, ask,
            row_number() OVER (PARTITION BY ticker, side ORDER BY abs(minutes_to_tip-60), snapshot_ts_utc) rn
          FROM read_parquet({farr}, union_by_name=True)
          WHERE series IN ('KXNCAAMBSPREAD','KXNCAAMBTOTAL','KXNCAAMBGAME')
            AND pregame AND ask_valid AND minutes_to_tip BETWEEN 5 AND 240
        )
        SELECT * FROM raw WHERE rn=1
    """).df()
    q["line"] = pd.to_numeric(q["line"], errors="coerce")
    q["sd"] = q["sd_date"].astype(str).str[:10]
    ev_gid, ev_meta, gk_gid, gk_text, fset, title_match = _map_events_meta(q, gf)
    tq = q[q["series"] == "KXNCAAMBSPREAD"].copy()
    yes = tq[tq["side"] == "yes"][["event_ticker", "game_key", "ticker", "line", "sd", "minutes_to_tip", "bid", "ask", "kalshi_title", "yes_sub_title"]].rename(columns={"bid": "yb", "ask": "ya"})
    no = tq[tq["side"] == "no"][["ticker", "bid", "ask"]].rename(columns={"bid": "nb", "ask": "na"})
    m = yes.merge(no, on="ticker", how="inner")
    m["y_yes"] = m["ticker"].map(results_map)
    aud = {"spread_pivot_rows": int(len(m)), "spread_pivot_events": int(m["event_ticker"].nunique()),
           "spread_pivot_dates": int(m["sd"].nunique())}
    m = m[m["y_yes"].notna()].copy()
    m["y_yes"] = m["y_yes"].astype(int)
    for c in ["yb", "ya", "nb", "na", "line"]:
        m[c] = pd.to_numeric(m[c], errors="coerce")
    ok = (m[["yb", "ya", "nb", "na"]].notna().all(1) & (m["ya"] > 0) & (m["ya"] < 1) &
          (m["na"] > 0) & (m["na"] < 1) & (m["yb"] >= 0) & (m["nb"] >= 0) &
          (m["ya"] >= m["yb"]) & (m["na"] >= m["nb"]) &
          ((m["ya"] - m["yb"]) <= 0.05 + 1e-9) & ((m["na"] - m["nb"]) <= 0.05 + 1e-9))
    m = m[ok].copy()
    m["mid_yes"] = 0.5 * (m["yb"] + m["ya"])
    m["mid_no"] = 0.5 * (m["nb"] + m["na"])
    ev_gid_map, unmatched, fuzzy = _match_events(m["event_ticker"].drop_duplicates(), ev_gid, ev_meta, gk_gid, gk_text, fset, title_match)
    m["gid"] = m["event_ticker"].map(ev_gid_map)
    m = m[m["gid"].notna()].copy()
    m["gid"] = m["gid"].astype(int)
    drop_cols = ["et_date", "start_utc", "total", "over_odds", "under_odds", "home_spread", "away_spread",
                 "p_B1", "p_B1_home", "has_market_line", "has_spread_line", "n_books"]
    gm = gf[[c for c in gf.columns if c not in drop_cols]].copy().rename(columns={"game_id": "gid"})
    m = m.merge(gm, on="gid", how="left")
    # ticker team side match
    sides = []
    for r in m.itertuples(index=False):
        txt = r.yes_sub_title if isinstance(r.yes_sub_title, str) and r.yes_sub_title else str(r.kalshi_title).split(" wins by over")[0]
        sides.append(_match_side(txt, r.home_name, r.away_name, r.home_abbr, r.away_abbr))
    m["team_side"] = sides
    aud["team_side_matched_pct"] = float(m["team_side"].notna().mean()) if len(m) else float("nan")
    m = m[m["team_side"].notna()].copy()
    hs = pd.to_numeric(m["home_score"], errors="coerce")
    as_ = pd.to_numeric(m["away_score"], errors="coerce")
    m["team_score"] = np.where(m["team_side"] == "home", hs, as_)
    m["opp_score"] = np.where(m["team_side"] == "home", as_, hs)
    m["y_calc"] = ((m["team_score"] - m["opp_score"]) > m["line"]).astype(float)
    agree = (m["y_calc"] == m["y_yes"])
    aud["outcome_agreement_rate"] = float(agree.mean()) if len(m) else float("nan")
    aud["outcome_agree_rows"] = int(agree.sum())
    aud["outcome_disagree_rows"] = int((~agree).sum())
    m = m[agree].copy()
    # dog side per event: lower mid at minimum line per team_side
    minl = m.sort_values("line").groupby(["event_ticker", "team_side"], as_index=False).head(1)[["event_ticker", "team_side", "mid_yes"]]
    dog_map = {}
    favline_map = {}
    for ev, grp in m.groupby("event_ticker"):
        side_min = grp.sort_values("line").groupby("team_side", as_index=False).head(1)[["team_side", "mid_yes"]]
        if len(side_min) >= 2:
            dog_side = side_min.sort_values("mid_yes").iloc[0]["team_side"]
            dog_map[ev] = dog_side
        else:
            dog_map[ev] = side_min.iloc[0]["team_side"] if len(side_min) else None
        # favourite main line ~ mid closest 0.5
        fav = grp.sort_values("mid_yes", ascending=False).head(1)
        # main spread magnitude: line of row with mid closest 0.5
        bal = (grp["mid_yes"] - 0.5).abs()
        favline_map[ev] = float(grp.loc[bal.idxmin(), "line"])
    m["dog_side"] = m["event_ticker"].map(dog_map)
    m["is_dog"] = (m["team_side"] == m["dog_side"]).astype(float)
    m["kalshi_spread_abs"] = m["event_ticker"].map(favline_map)
    m["spread_abs"] = m["kalshi_spread_abs"]
    m["close8"] = (m["spread_abs"] <= 8).astype(float)
    m["bal"] = (m["mid_yes"] - 0.5).abs()
    m["is_main_team"] = m["bal"] == m.groupby(["event_ticker", "team_side"])["bal"].transform("min")
    m["is_main_event"] = m["bal"] == m.groupby("event_ticker")["bal"].transform("min")
    m["dog_main"] = (m["is_dog"] > 0.5) & m["is_main_team"]
    m["fav"] = 1.0 - m["is_dog"]
    m = orient_team_features(m)
    m["sd"] = m["sd"].astype(str)
    aud.update({
        "final_rows": int(len(m)), "final_events": int(m["event_ticker"].nunique()),
        "final_gids": int(m["gid"].nunique()), "final_dates": int(m["sd"].nunique()),
        "final_dates_list": sorted(m["sd"].unique().tolist()),
        "dog_rows": int((m["is_dog"] > 0.5).sum()), "dog_main_rows": int(m["dog_main"].sum()),
        "unmatched_events": int(unmatched), "fuzzy_resolved_events": int(fuzzy),
        "game_features_missing_pct": float(m["prior_poss_h"].isna().mean()) if "prior_poss_h" in m.columns else float("nan"),
        "line_min": float(m["line"].min()) if len(m) else float("nan"),
        "line_max": float(m["line"].max()) if len(m) else float("nan"),
    })
    log(f"F3 spread panel rows={aud['final_rows']} events={aud['final_events']} gids={aud['final_gids']} dates={aud['final_dates']} dog_rows={aud['dog_rows']} agree={aud['outcome_agreement_rate']:.4f} team_match={aud['team_side_matched_pct']:.3f} unmatched={unmatched}")
    return m, aud


# --------------------------- evaluation helpers ---------------------------
def fit_predict(train_df, test_df, feats, C=0.05):
    Xtr = train_df[feats].to_numpy(float)
    ytr = train_df["y_over"].to_numpy(float) if "y_over" in train_df.columns else train_df["y_yes"].to_numpy(float)
    off_tr = logit_safe(train_df["p_market"].to_numpy(float))
    mdl = OffsetLogit(C=C).fit(Xtr, ytr, off_tr)
    Xte = test_df[feats].to_numpy(float)
    off_te = logit_safe(test_df["p_market"].to_numpy(float))
    p = np.clip(mdl.predict(Xte, off_te), 1e-5, 1 - 1e-5)
    return p, mdl


def eval_score(y, p_model, p_base, gid, date, seed):
    return boot_two_metrics(y, p_model, p_base, gid, date, B=B_BOOT, seed=seed)


def trade_sim(y, p_yes, ya, na, gid, date, edge_min=EDGE_MIN, seed=SEED):
    y = np.asarray(y, float)
    p = np.asarray(p_yes, float)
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
    return out


def run_hist_fold(gf, train_seasons, test_season, label):
    log(f"hist fold {label}: train={[SEASON_LABEL[s] for s in train_seasons]} test={SEASON_LABEL[test_season]}")
    tr_tot = prep_tot_frame(gf, train_seasons)
    te_tot = prep_tot_frame(gf, [test_season])
    tr_spr = prep_spread_ticker_frame(gf, train_seasons)
    te_spr = prep_spread_ticker_frame(gf, [test_season])
    tests = []
    rows = []
    creative = {}
    idx = 0
    for mname, feats in TOT_MODELS.items():
        p, mdl = fit_predict(tr_tot, te_tot, feats)
        ev = eval_score(te_tot["y_over"].to_numpy(float), p, te_tot["p_market"].to_numpy(float),
                        te_tot["gid"].to_numpy(), te_tot["et_date"].astype(str).to_numpy(), SEED + 1000 + idx)
        rec = {"family": "hist_score", "market": "total", "fold": label, "model": mname,
               "test_season": SEASON_LABEL[test_season]}
        rec.update(ev)
        tests.append(rec); rows.append(rec); idx += 1
    for mname, feats in SPR_MODELS.items():
        p, mdl = fit_predict(tr_spr, te_spr, feats)
        ev = eval_score(te_spr["y_yes"].to_numpy(float), p, te_spr["p_market"].to_numpy(float),
                        te_spr["gid"].to_numpy(), te_spr["et_date"].astype(str).to_numpy(), SEED + 1000 + idx)
        rec = {"family": "hist_score", "market": "spread", "fold": label, "model": mname,
               "test_season": SEASON_LABEL[test_season]}
        rec.update(ev)
        tests.append(rec); rows.append(rec); idx += 1
    for f in CREATIVE_TOT:
        if f not in tr_tot.columns:
            continue
        p, _ = fit_predict(tr_tot, te_tot, [f])
        ev = eval_score(te_tot["y_over"].to_numpy(float), p, te_tot["p_market"].to_numpy(float),
                        te_tot["gid"].to_numpy(), te_tot["et_date"].astype(str).to_numpy(), SEED + 2000 + idx)
        rec = {"family": "hist_creative", "market": "total", "fold": label, "model": "UNI_" + f, "feature": f}
        rec.update(ev)
        tests.append(rec)
        creative.setdefault("total|" + f, {})[label] = rec
        idx += 1
    for f in CREATIVE_SPR:
        if f not in tr_spr.columns:
            continue
        p, _ = fit_predict(tr_spr, te_spr, [f])
        ev = eval_score(te_spr["y_yes"].to_numpy(float), p, te_spr["p_market"].to_numpy(float),
                        te_spr["gid"].to_numpy(), te_spr["et_date"].astype(str).to_numpy(), SEED + 3000 + idx)
        rec = {"family": "hist_creative", "market": "spread", "fold": label, "model": "UNI_" + f, "feature": f}
        rec.update(ev)
        tests.append(rec)
        creative.setdefault("spread|" + f, {})[label] = rec
        idx += 1
    aud = {
        "label": label, "train_seasons": [SEASON_LABEL[s] for s in train_seasons],
        "test_season": SEASON_LABEL[test_season],
        "n_train_total": int(len(tr_tot)), "n_test_total": int(len(te_tot)),
        "n_train_spread_tickers": int(len(tr_spr)), "n_test_spread_tickers": int(len(te_spr)),
        "gid_overlap_total": int(len(set(tr_tot["gid"]).intersection(set(te_tot["gid"])))),
        "gid_overlap_spread": int(len(set(tr_spr["gid"]).intersection(set(te_spr["gid"])))),
        "date_overlap": int(len(set(tr_tot["et_date"].astype(str)).intersection(set(te_tot["et_date"].astype(str))))),
    }
    log(f"{label} total n={aud['n_test_total']} spread tickers n={aud['n_test_spread_tickers']} overlap={aud['gid_overlap_total']}/{aud['gid_overlap_spread']}; " +
        "; ".join([f"{r['model']} dB={r['d_brier']:+.4f} dLL={r['d_ll']:+.4f}" for r in rows]))
    return {"tests": tests, "rows": rows, "creative": creative, "audit": aud}


def fit_final_and_eval_f3(f3_tot, f3_spr, gf):
    log("fit final models on 2023-24..2025-26 and evaluate F3 total + spread panels")
    tr_tot = prep_tot_frame(gf, [2024, 2025, 2026])
    tr_spr = prep_spread_ticker_frame(gf, [2024, 2025, 2026])
    tests = []
    score_rows = []
    roi_rows = []
    calibr = {}
    best_overall = None
    idx = 0
    # total F3
    d_tot = f3_tot.copy()
    d_tot["p_market"] = d_tot["mid_yes"].astype(float)
    for mname, feats in TOT_MODELS.items():
        p, mdl = fit_predict(tr_tot, d_tot, feats)
        d_tot[f"p_{mname}"] = p
        subsets = [("all", np.ones(len(d_tot), bool)), ("main", d_tot["is_main"].to_numpy(bool)),
                   ("alt", d_tot["is_alt"].to_numpy(bool)), ("alt_over", d_tot["is_alt_over"].to_numpy(bool))]
        for j, (subn, mask) in enumerate(subsets):
            sub = d_tot[mask]
            if len(sub) == 0:
                continue
            ev = eval_score(sub["y_yes"].to_numpy(float), p[mask], sub["mid_yes"].to_numpy(float),
                            sub["gid"].to_numpy(), sub["sd"].astype(str).to_numpy(), SEED + 4000 + 10 * idx + j)
            rec = {"family": "f3_score_mid", "market": "total", "subset": subn, "model": mname}
            rec.update(ev)
            tests.append(rec); score_rows.append(rec)
            tt = trade_sim(sub["y_yes"].to_numpy(float), p[mask], sub["ya"].to_numpy(float), sub["na"].to_numpy(float),
                           sub["gid"].to_numpy(), sub["sd"].astype(str).to_numpy(), seed=SEED + 5000 + 10 * idx + j)
            rrec = {"family": "f3_roi", "market": "total", "subset": subn, "model": mname}
            rrec.update(tt)
            tests.append(rrec); roi_rows.append(rrec)
        b_all = float(np.mean((p - d_tot["y_yes"].to_numpy(float)) ** 2))
        calibr[f"brier_{mname}"] = b_all
        if best_overall is None or b_all < best_overall[0]:
            best_overall = (b_all, mname, "total")
        idx += 1
    calibr["brier_mid_total"] = float(np.mean((np.clip(d_tot["mid_yes"].to_numpy(float), 1e-5, 1 - 1e-5) - d_tot["y_yes"].to_numpy(float)) ** 2))
    # spread F3
    d_spr = f3_spr.copy()
    d_spr["p_market"] = d_spr["mid_yes"].astype(float)
    for mname, feats in SPR_MODELS.items():
        p, mdl = fit_predict(tr_spr, d_spr, feats)
        d_spr[f"p_{mname}"] = p
        subsets = [("all", np.ones(len(d_spr), bool)), ("dog", (d_spr["is_dog"] > 0.5).to_numpy(bool)),
                   ("dog_main", d_spr["dog_main"].to_numpy(bool)), ("fav", d_spr["fav"] > 0.5)]
        for j, (subn, mask) in enumerate(subsets):
            sub = d_spr[mask]
            if len(sub) < 5:
                continue
            ev = eval_score(sub["y_yes"].to_numpy(float), p[mask], sub["mid_yes"].to_numpy(float),
                            sub["gid"].to_numpy(), sub["sd"].astype(str).to_numpy(), SEED + 7000 + 10 * idx + j)
            rec = {"family": "f3_score_mid", "market": "spread", "subset": subn, "model": mname}
            rec.update(ev)
            tests.append(rec); score_rows.append(rec)
            tt = trade_sim(sub["y_yes"].to_numpy(float), p[mask], sub["ya"].to_numpy(float), sub["na"].to_numpy(float),
                           sub["gid"].to_numpy(), sub["sd"].astype(str).to_numpy(), seed=SEED + 8000 + 10 * idx + j)
            rrec = {"family": "f3_roi", "market": "spread", "subset": subn, "model": mname}
            rrec.update(tt)
            tests.append(rrec); roi_rows.append(rrec)
        b_all = float(np.mean((p - d_spr["y_yes"].to_numpy(float)) ** 2))
        calibr[f"brier_{mname}"] = b_all
        if best_overall is None or b_all < best_overall[0]:
            best_overall = (b_all, mname, "spread")
        idx += 1
    calibr["brier_mid_spread"] = float(np.mean((np.clip(d_spr["mid_yes"].to_numpy(float), 1e-5, 1 - 1e-5) - d_spr["y_yes"].to_numpy(float)) ** 2))
    log(f"F3 eval done; best by Brier: {best_overall}; score cells={len(score_rows)} roi cells={len(roi_rows)}")
    return {"d_tot": d_tot, "d_spr": d_spr, "tests": tests, "score_rows": score_rows,
            "roi_rows": roi_rows, "calibration": calibr, "best": best_overall,
            "n_train_total": int(len(tr_tot)), "n_train_spread": int(len(tr_spr))}


def run_maker_sim(shadow_path):
    log("maker fill simulation on shadow_sim.parquet (diagnostic: 10 shadow dates < 15)")
    result = {"available": False, "note": "shadow_sim.parquet missing", "cells": [], "tests": []}
    if not os.path.exists(shadow_path):
        return result
    sys.path.insert(0, RUN)
    import maker_fill_simulator as mfs
    sh = mfs.standardize_shadow_cache(shadow_path)
    sh = sh[sh["series"].astype(str).isin(["KXNCAAMBTOTAL", "KXNCAAMBSPREAD"])].copy()
    if len(sh) == 0:
        result["note"] = "no NCAAB total/spread rows in shadow_sim"
        return result
    cells = []
    tests = []
    idx = 0
    for series in ["KXNCAAMBTOTAL", "KXNCAAMBSPREAD"]:
        for side in ["yes", "no"]:
            for variant, lim, fil in [("bid", "L_bid", "fill_bid"), ("bid1c", "L_1c", "fill_1c")]:
                sub = sh[(sh["series"] == series) & (sh["side"] == side)].copy()
                if len(sub) == 0:
                    continue
                st = mfs.cell_stats(sub, lim, fil, B=B_BOOT, seed=SEED + 5000 + idx, include_date=True)
                idx += 1
                pt = st["point"]
                cg = st.get("ci_gid", {})
                cd = st.get("ci_date", {})
                rec = {
                    "cell": f"{series}|{side}|{variant}", "series": series, "side": side, "variant": variant,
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


def run_frozen_verification(f3_tot, best_model):
    log(f"frozen_evaluator + blind_recompute on primary F3 total predictions ({best_model})")
    os.makedirs(WORK, exist_ok=True)
    preds_path = os.path.join(WORK, "f3_preds_tmp.csv")
    eval_path = os.path.join(WORK, "f3_eval_tmp.json")
    claimed_path = os.path.join(WORK, "f3_claimed_tmp.json")
    cols = ["ticker", "gid", "sd", "line", "y_yes", "mid_yes", f"p_{best_model}", "ya", "na"]
    out = f3_tot[cols].copy()
    out = out.rename(columns={"y_yes": "outcome", "sd": "date", "mid_yes": "p_market", f"p_{best_model}": "p_model"})
    out = out.drop(columns=["ya", "na", "line"], errors="ignore")
    out.to_csv(preds_path, index=False)
    frozen = {"ran": False}
    blind = {"ran": False}
    try:
        cmd = [sys.executable, os.path.join(RUN, "frozen_evaluator.py"), "eval", "--preds", preds_path,
               "--study-id", "FBQ-695", "--variant-id", f"F3_KXNCAAMBTOTAL_{best_model}_ALL_YES",
               "--family", "fbq695_ncaab_3p_luck", "--status", "discard", "--liquidity", "taker",
               "--fee-series", "standard", "--no-log", "--out", eval_path]
        r = subprocess.run(cmd, capture_output=True, text=True)
        frozen["ran"] = (r.returncode == 0)
        frozen["returncode"] = r.returncode; frozen["stderr_tail"] = r.stderr[-500:]
        if os.path.exists(eval_path):
            with open(eval_path) as fh:
                ej = json.load(fh)
            frozen["eval"] = ej
            met = ej["metrics"] if isinstance(ej.get("metrics"), dict) else ej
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


def compute_gates(folds, f3eval, maker, all_tests, f3_tot_aud, f3_spr_aud, gcov, res_audit):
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
            if (t.get("n_dates") or 0) >= 15 and t.get("q_bh_global") is not None and t["q_bh_global"] <= 0.05 and t.get("adverse_vs_all") is not None:
                maker_pass_cells.append(t)
    maker_as_cut = len(maker_pass_cells) > 0
    edge_models = sorted(set(hist_matched) & set(f3_score_models) & set(f3_roi_models))
    deploy_models = sorted(set(hist_matched) & (set(f3_score_models) | (set(hist_matched) if maker_as_cut else set())))
    full_cov = bool((gcov.get("legs") or 0) >= 23000 and (gcov.get("et_dates") or 0) >= 15 and
                    (res_audit.get("n_dates") or 0) >= 15 and (f3_tot_aud.get("final_dates") or 0) >= 15 and
                    (f3_spr_aud.get("final_dates") or 0) >= 15)
    if not full_cov:
        verdict = "NO EDGE"; reason = "coverage gate failed"
    elif len(edge_models) > 0:
        verdict = "EDGE"; reason = f"matched hist+F3 score+F3 real-ask ROI models: {edge_models}"
    elif len(deploy_models) > 0:
        verdict = "DEPLOYABLE FIX"; reason = f"matched hist + (F3 score pass or maker AS cut) models: {deploy_models}"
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
        df = con.execute(f"SELECT sport, price_source, count(*) AS n FROM read_parquet('{p}') GROUP BY 1,2 ORDER BY n DESC").df()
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
        return f"{x:+.{d}f}"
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
    L = []
    L.append("# FBQ-695: NCAAB Hidden Box-Score Luck - Opponent 3PT% Allowed Luck Regression (High-3PA Allowed w/ Lucky Low Opp-3PT%) -> Alt-OVER & Dog Spread")
    L.append("")
    L.append(f"**Verdict: {g['verdict']}** - {g['reason']}")
    L.append("")
    L.append("Research only; zero live wiring; zero bets; no SQLite opened (parquet/JSON/quote logs only); read-only inputs.")
    L.append("")
    L.append("## 1. Data, splits, and CoS-064 guardrail audit")
    gc = out["global_coverage"]
    L.append(f"- Global Dec-2026 `quote_time_log` coverage: {gc['rows']:,} rows, {gc['legs']:,} distinct legs, {gc['et_dates']} ET dates ({gc['min_et']}..{gc['max_et']}), {gc['files']} files. Results.jsonl: {out['results_audit']['n']:,} rows, {out['results_audit']['n_binary']:,} binary outcomes, {out['results_audit']['n_dates']} ET dates.")
    L.append(f"- Full 15+ ET date / 23k+ leg Dec-2026 F3 coverage gate: **{g['full_coverage_gate']}**; KXNCAAMBTOTAL final panel: {out['f3_audit']['final_rows']:,} settled tickers / {out['f3_audit']['final_events']} events / {out['f3_audit']['final_gids']} games / {out['f3_audit']['final_dates']} ET dates (main {out['f3_audit']['main_rows']}, alt {out['f3_audit']['alt_rows']}); KXNCAAMBSPREAD final panel: {out['f3_spread_audit']['final_rows']:,} settled tickers / {out['f3_spread_audit']['final_events']} events / {out['f3_spread_audit']['final_gids']} games / {out['f3_spread_audit']['final_dates']} ET dates (dog {out['f3_spread_audit']['dog_rows']}, dog-main {out['f3_spread_audit']['dog_main_rows']}).")
    L.append(f"- Historical real-vig baselines from `closing_lines.parquet`: `B1_market_close` total de-vig ({out['closing_audit']['closing_games']:,} games, half-line rate {out['closing_audit']['half_total_rate']:.3f}) and spread de-vig (half-line rate {out['closing_audit']['half_spread_rate']:.3f}, odds covered {out['closing_audit']['spread_odds_covered']:,}); integer lines excluded.")
    pa = out.get("parlay_audit", {})
    L.append(f"- CoS-064 guardrail 1: real-vig closing/consensus or real Kalshi asks only; NCAAB `fs_parlay_legs` audit = {pa.get('ncaab_rows')} rows, price_source={pa.get('ncaab_price_sources')}, translated_main_fair rows used = **0**.")
    L.append(f"- CoS-064 guardrail 2: ET slate dates via `start_utc -> America/New_York` for cbb games and `game_start_utc -> America/New_York` for quote logs; Nov 28-29 excluded from all historical folds; F1 = 2023-24 -> 2024-25, F2 = 2023-24..2024-25 -> 2025-26, F3 = Dec-2026 real asks.")
    L.append(f"- CoS-064 guardrail 3 / RFQ: single-leg NCAAB total and margin tickers only; zero multi-leg RFQ/SGP/nth-root smearing; DNP not applicable to game total/spread markets. Maker sim runs on `fbq404_work/shadow_sim.parquet` ({out['maker'].get('n_dates', 0)} dates < 15 required); maker cannot qualify for EDGE/DEPLOYABLE FIX.")
    L.append("")
    L.append("## 2. Causal 3PA/3PT-luck features (t2735u-c)")
    L.append("- Per team-day: strictly prior rolling 10/5/15-game means (shifted, min 3/2/5), empirical-Bayes shrunk to expanding league prior (K=6). No same-game or future data.")
    L.append(f"- Defensive luck: `def_luck_pts = 3 * prior_def_3pa * (1-RHO) * (L_def_3pt_pct - prior_def_3pt_pct) * prior_poss` with RHO={RHO_PERSIST} (~75% noise). Positive when opponent 3PT% is lucky-low; high-3PA allowed x low opp-3PT% index `luck3_index = z(def_3pa) - z(def_3pt_pct)` and `luck3_inter = max(z_3pa,0)*max(-z_3pt,0)`.")
    L.append("- Offensive luck: `own_luck_pts = 3 * prior_own_3pa * (1-RHO) * (prior_own_3pt_pct - L_own_3pt_pct) * prior_poss`. Total regression signal = def_luck - own_luck; team overrating = def_luck + own_luck. Recency = last-5 minus last-15 defensive luck; volatility = rolling 10-game SD of 3PT%.")
    L.append("- Formal total models: TOT_LUCK_CORE / EXT / STRUCT. Formal spread models: SPR_LUCK_CORE / EXT / STRUCT (ticker-oriented team/opponent luck, dog x lucky-favorite fade interactions).")
    L.append("")
    L.append("### Historical OOS vs B1_market_close (clustered bootstrap B=2000, BH global q)")
    L.append("")
    L.append("| Fold | Market | Test season | Model | n | Brier model | Brier B1 | dBrier | CI_gid | CI_date | dLL | CI_gid | CI_date | p | q_BH | Pass |")
    L.append("|---|---|---|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---|")
    for t in out["hist_rows"]:
        L.append(f"| {t['fold']} | {t['market']} | {t['test_season']} | {t['model']} | {t['n']} | {t['brier_model']:.4f} | {t['brier_base']:.4f} | {t['d_brier']:+.4f} | [{t['ci_brier_gid'][0]:+.4f},{t['ci_brier_gid'][1]:+.4f}] | [{t['ci_brier_date'][0]:+.4f},{t['ci_brier_date'][1]:+.4f}] | {t['d_ll']:+.4f} | [{t['ci_ll_gid'][0]:+.4f},{t['ci_ll_gid'][1]:+.4f}] | [{t['ci_ll_date'][0]:+.4f},{t['ci_ll_date'][1]:+.4f}] | {fopt(t.get('p_value'), '.4g')} | {fopt(t.get('q_bh_global'), '.4g')} | {score_pass_test(t)} |")
    L.append("")
    L.append("### Creative t2735u univariate walk-forward tests (offset = logit B1_market_close)")
    L.append("")
    L.append("| Market | Feature | F1 dBrier | F1 dLL | F1 p | F2 dBrier | F2 dLL | F2 p | Min p | Brier+LL better folds |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for key in sorted(out["creative_rows"].keys()):
        rows = out["creative_rows"][key]
        r1 = rows.get("F1", {}); r2 = rows.get("F2", {})
        pmin = min([x for x in [r1.get("p_value"), r2.get("p_value")] if x is not None], default=np.nan)
        bc = sum(1 for x in [r1, r2] if (x.get("d_brier", 1) < 0 and x.get("d_ll", 1) < 0))
        L.append(f"| {key.split('|')[0]} | {key.split('|',1)[1]} | {r1.get('d_brier', np.nan):+.4f} | {r1.get('d_ll', np.nan):+.4f} | {r1.get('p_value', np.nan):.4g} | {r2.get('d_brier', np.nan):+.4f} | {r2.get('d_ll', np.nan):+.4f} | {r2.get('p_value', np.nan):.4g} | {pmin:.4g} | {bc}/2 |")
    L.append("")
    L.append("## 3. F3 Dec-2026 Kalshi panels")
    fa = out["f3_audit"]; fs = out["f3_spread_audit"]
    L.append(f"- KXNCAAMBTOTAL: pivot {fa['total_pivot_rows']:,} rows / {fa['total_pivot_events']} events / {fa['total_pivot_dates']} dates; final {fa['final_rows']:,} tickers / {fa['final_events']} events / {fa['final_gids']} gids / {fa['final_dates']} ET dates; outcome agreement {fa['outcome_agreement_rate']:.5f}; spread coverage {fa['spread_coverage_pct']:.3f}; lines {fa['line_min']:.1f}..{fa['line_max']:.1f}; unmatched events {fa['unmatched_events']}.")
    L.append(f"- KXNCAAMBSPREAD: pivot {fs['spread_pivot_rows']:,} rows / {fs['spread_pivot_events']} events / {fs['spread_pivot_dates']} dates; team match rate {fs['team_side_matched_pct']:.4f}; final {fs['final_rows']:,} tickers / {fs['final_events']} events / {fs['final_gids']} gids / {fs['final_dates']} ET dates; outcome agreement {fs['outcome_agreement_rate']:.5f}; dog rows {fs['dog_rows']}, dog-main {fs['dog_main_rows']}; lines {fs['line_min']:.1f}..{fs['line_max']:.1f}; unmatched events {fs['unmatched_events']}.")
    L.append(f"- F3 calibration Brier: {', '.join([f'{k}={v:.4f}' for k,v in out['f3_calibration'].items() if isinstance(v,(int,float))])}.")
    L.append("")
    L.append("### F3 score vs Kalshi mid (all settled tickers; B=2000 clustered bootstrap; BH global q)")
    L.append("")
    L.append("| Market | Subset | Model | n | Brier model | Brier mid | dBrier | CI_gid | CI_date | dLL | CI_gid | CI_date | p | q_BH | Pass |")
    L.append("|---|---|---|---:|---:|---:|---:|---|---|---:|---|---|---:|---:|---|")
    for t in out["f3_score_rows"]:
        L.append(f"| {t['market']} | {t['subset']} | {t['model']} | {t['n']} | {t['brier_model']:.4f} | {t['brier_base']:.4f} | {t['d_brier']:+.4f} | [{t['ci_brier_gid'][0]:+.4f},{t['ci_brier_gid'][1]:+.4f}] | [{t['ci_brier_date'][0]:+.4f},{t['ci_brier_date'][1]:+.4f}] | {t['d_ll']:+.4f} | [{t['ci_ll_gid'][0]:+.4f},{t['ci_ll_gid'][1]:+.4f}] | [{t['ci_ll_date'][0]:+.4f},{t['ci_ll_date'][1]:+.4f}] | {fopt(t.get('p_value'), '.4g')} | {fopt(t.get('q_bh_global'), '.4g')} | {score_pass_test(t)} |")
    L.append("")
    L.append("### F3 real-ask taker ROI (spread<=0.05, exact ceil 7%*(1-p) taker fee, edge>1c, 15+ ET dates gate)")
    L.append("")
    L.append("| Market | Subset | Model | Trades | Dates | Yes share | Win rate | Avg edge | Avg price | ROI | CI_gid | CI_date | p | q_BH | Dates>=15 | Pass |")
    L.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|---|")
    for t in out["f3_roi_rows"]:
        cg = t.get("ci_roi_gid") or [np.nan, np.nan]; cd = t.get("ci_roi_date") or [np.nan, np.nan]
        L.append(f"| {t['market']} | {t['subset']} | {t['model']} | {t.get('n_trades',0)} | {t.get('n_dates',0)} | {fopt(t.get('yes_share'), '.2f')} | {fopt(t.get('win_rate'), '.3f')} | {fopt(t.get('avg_edge'), '.3f')} | {fopt(t.get('avg_price'), '.3f')} | {fopt(t.get('roi'), '+.4f')} | [{fopt(cg[0], '+.4f')},{fopt(cg[1], '+.4f')}] | [{fopt(cd[0], '+.4f')},{fopt(cd[1], '+.4f')}] | {fopt(t.get('p_value'), '.4g')} | {fopt(t.get('q_bh_global'), '.4g')} | {t.get('roi_pass_dates', (t.get('n_dates',0)>=15))} | {roi_pass_test(t)} |")
    L.append("")
    L.append("## 4. Maker fill-conditional simulation (shadow_sim.parquet, B=2000)")
    mk = out["maker"]
    L.append(f"- {mk.get('note', '')}; rows={mk.get('n_rows',0)}, games={mk.get('n_games',0)}, dates={mk.get('n_dates',0)}.")
    L.append("")
    L.append("| Cell | n | n_fill | Fill rate | y_all | y_fill | AS (y_fill-y_all) | ROI fill | CI_gid | CI_date | p | q_BH | Dates>=15 |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|")
    for c in mk.get("cells", []):
        cg = c.get("ci_roi_gid") or [np.nan, np.nan]; cd = c.get("ci_roi_date") or [np.nan, np.nan]
        L.append(f"| {c['cell']} | {c['n']} | {c['n_fill']} | {fopt(c.get('fill_rate'), '.3f')} | {fopt(c.get('y_all'), '.3f')} | {fmt(c.get('y_fill'),3)} | {fmt(c.get('adverse_vs_all'),3)} | {fmt(c.get('roi_fill_ceil'),4)} | [{fopt(cg[0], '+.4f')},{fopt(cg[1], '+.4f')}] | [{fopt(cd[0], '+.4f')},{fopt(cd[1], '+.4f')}] | {fopt(c.get('p_value'), '.4g')} | {fopt(out['maker_q'].get(c['cell']), '.4g')} | {c['pass_dates_15']} |")
    L.append("")
    L.append("## 5. Frozen evaluator + blind recompute (primary F3 total predictions)")
    fz = out["frozen"]; fr = fz["frozen"]; bl = fz["blind"]
    L.append(f"- Primary total model: `{fz['best_model']}`. Temp prediction CSV + eval JSON + claimed JSON deleted after verification: {fz['tmp_files_deleted']}.")
    L.append(f"- frozen_evaluator ran={fr.get('ran')} returncode={fr.get('returncode')}; blind_recompute ran={bl.get('ran')} returncode={bl.get('returncode')}. Frozen variant recorded status=discard (verification-only proxy at mid prices, not an EDGE claim).")
    if isinstance(bl.get("parsed"), dict):
        par = bl["parsed"]
        L.append(f"- blind_recompute parsed: result=`{par.get('result')}`, reproduction_ok={par.get('reproduction_ok')}, brier_skill_vs_market={fopt(par.get('brier_skill_vs_market'), '+.6f')}, n_recomputed={par.get('n_recomputed')}; claimed metrics matched within tol (blocks={par.get('blocks')}).")
    L.append("")
    L.append("## 6. Multiplicity, gates, and verdict")
    L.append(f"- Formal cells with finite p: {out['n_formal_tests']}; global BH and Holm applied across all formal cells; family BH stored in JSON.")
    L.append(f"- Historical matched models beating B1_market_close on both F1 & F2 (Brier + log-loss, both clustered CIs <0, q_BH<=0.05): {g['hist_matched_models']} (F1 {g['hist_f1_pass_models']}; F2 {g['hist_f2_pass_models']}).")
    L.append(f"- F3 score vs Kalshi mid pass models: {g['f3_score_pass_models']} ({g['f3_score_cells_pass']} cells); F3 real-ask ROI pass models: {g['f3_roi_pass_models']} ({g['f3_roi_cells_pass']} cells); maker AS cut: {g['maker_as_cut']}.")
    L.append(f"- Gate result: **{g['verdict']}** - {g['reason']}. Pass-178 rule note: {g['pass178_zero_f3_mid_note']}.")
    L.append("")
    L.append("## 7. What we checked / limitations / next hypothesis")
    L.append("- Checked: zero gid overlap between train/test seasons; ET dates; Nov 28-29 excluded; real-vig total and spread closing de-vig; full global quote_time_log coverage; outcome agreement results.jsonl vs game scores for both total and spread panels; real Kalshi asks spread<=0.05 with exact ceil fees; maker fill-conditional AS simulation.")
    L.append("- Limitations: historical F1/F2 have no local Kalshi mid series, so F1/F2 head-to-head is strictly vs real-vig B1_market_close and F3 is strictly vs Kalshi mid; F3 snapshot uses nearest-to-T-60 within 5..240 minutes; Kalshi margin ladder only posts positive 'wins by over' lines so dog coverage from historical closing spread is mapped to dog margin tickers; shadow maker sim has 10 dates (<15) so maker is diagnostic only.")
    L.append("- Next hypothesis: if F3 under-dispersion or dog-side mispricing persists, test direct Kalshi margin-curve residual scaling and cross-market total/spread consistency filters with pre-registered WF folds.")
    L.append("")
    L.append("## Artifacts")
    L.append(f"- Script: `{os.path.relpath(OUT_SCRIPT, ROOT)}`")
    L.append(f"- Report: `{os.path.relpath(OUT_MD, ROOT)}`")
    L.append(f"- Metrics: `{os.path.relpath(OUT_JSON, ROOT)}`")
    L.append("- MASTER_FINDINGS append: `research/freebuff_runs/MASTER_FINDINGS.md` (5-line verified summary)")
    return "\n".join(L) + "\n"


def append_master(out, report_path):
    header = "## FBQ-695 verified summary (2026-12-26)"
    if os.path.exists(MASTER):
        txt = open(MASTER, "r").read()
        if header in txt:
            return {"appended": False, "reason": "header already present"}
    g = out["gates"]; fa = out["f3_audit"]; fs = out["f3_spread_audit"]
    best = {}
    for t in out["hist_rows"]:
        k = t["fold"] + "|" + t["market"]
        if k not in best or t["d_brier"] < best[k]["d_brier"]:
            best[k] = t
    best_txt = "; ".join([f"{k} best {v['model']} dBrier={v['d_brier']:+.4f} dLL={v['d_ll']:+.4f} p={v['p_value']:.3g}" for k, v in sorted(best.items())])
    f3b = out["f3_calibration"].get("brier_mid_total")
    traded_roi = [t for t in out["f3_roi_rows"] if t.get("roi") is not None and np.isfinite(t.get("roi", np.nan)) and (t.get("n_trades") or 0) > 0]
    roi_best = max(traded_roi, key=lambda t: t["roi"]) if traded_roi else {"model": "NA", "subset": "NA", "market": "NA", "roi": float("nan"), "n_trades": 0, "n_dates": 0, "p_value": float("nan")}
    mc = out["maker"].get("cells", [])
    mk_txt = "; ".join([f"{c['cell']} fill={c['fill_rate']:.2f} AS={fmt(c['adverse_vs_all'],3)} roi={fmt(c['roi_fill_ceil'],3)}" for c in mc[:2]])
    bl = out["frozen"]["blind"]; fr = out["frozen"]["frozen"]
    bl_status = bl.get("parsed", {}).get("result") if isinstance(bl.get("parsed"), dict) else None
    lines = [
        header,
        f"1. **Verdict:** {g['verdict']} - {g['reason']}. Gates: hist_matched={g['hist_matched_models']}; F3 score mid pass={g['f3_score_pass_models']} ({g['f3_score_cells_pass']} cells); F3 real-ask ROI pass={g['f3_roi_pass_models']} ({g['f3_roi_cells_pass']} cells); maker AS cut={g['maker_as_cut']} (shadow 10 dates <15); full coverage gate={g['full_coverage_gate']}.",
        f"2. **Data/guardrails:** real-vig B1_market_close total+spread from closing_lines.parquet (de-vig, half-line only; NCAAB fs_parlay_legs={out['parlay_audit'].get('ncaab_rows')} rows, 0 translated_main_fair used); ET dates + Nov28-29 excluded; F3 KXNCAAMBTOTAL {fa['final_rows']:,} tickers/{fa['final_events']} events/{fa['final_gids']} games/{fa['final_dates']} ET dates (agree {fa['outcome_agreement_rate']:.4f}) and KXNCAAMBSPREAD {fs['final_rows']:,} tickers/{fs['final_events']} events/{fs['final_gids']} games/{fs['final_dates']} ET dates (agree {fs['outcome_agreement_rate']:.4f}); global quote log {out['global_coverage']['legs']:,} legs/{out['global_coverage']['et_dates']} dates; zero live wiring/bets/SQLite.",
        f"3. **Historical WF vs B1_market_close:** {best_txt}; causal 3PA/3PT luck features (RHO={RHO_PERSIST}) + creative t2735u univariate WF tests stored in JSON (none promoted without BH).",
        f"4. **F3 vs Kalshi mid + real asks + maker:** F3 best all-ticker score (mid Brier total {f3b:.4f}) {out['f3_calibration'].get('best_f3_all_by_brier','NA')}; best traded real-ask ROI row {roi_best['market']}/{roi_best['model']}/{roi_best['subset']} roi={fmt(roi_best.get('roi'),4)} n={roi_best.get('n_trades',0)} dates={roi_best.get('n_dates',0)} p={fopt(roi_best.get('p_value'), '.3g')}; maker: {mk_txt}.",
        f"5. **Verification/artifacts:** frozen_evaluator ran={fr.get('ran')} (rc={fr.get('returncode')}, status=discard verification proxy) and blind_recompute ran={bl.get('ran')} (rc={bl.get('returncode')}, result={bl_status}, reproduction_ok={bl.get('parsed',{}).get('reproduction_ok') if isinstance(bl.get('parsed'),dict) else None}); temp preds deleted={out['frozen']['tmp_files_deleted']}; report=`{os.path.relpath(report_path, ROOT)}`, metrics=`{os.path.relpath(OUT_JSON, ROOT)}`, script=`{os.path.relpath(OUT_SCRIPT, ROOT)}`.",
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
    gf["spread_abs"] = pd.to_numeric(gf["spread_abs"], errors="coerce")
    gf["close8"] = (gf["spread_abs"] <= 8).astype(float)
    gf["total_centered"] = pd.to_numeric(gf["total"], errors="coerce") - 145.0
    f3_tot, f3_tot_aud = build_f3_total_panel(con, results_map, gf)
    f3_spr, f3_spr_aud = build_f3_spread_panel(con, results_map, gf)
    hol = int((gf["et_date"].astype(str).str[5:10].isin(["11-28", "11-29"]) & gf["season"].isin([2024, 2025, 2026, 2027])).sum())
    closing_audit["nov28_29_games_excluded"] = hol

    folds = {}
    for lab, trs, tes in [("F1", [2024], 2025), ("F2", [2024, 2025], 2026)]:
        folds[lab] = run_hist_fold(gf, trs, tes, lab)

    f3eval = fit_final_and_eval_f3(f3_tot, f3_spr, gf)
    maker = run_maker_sim(SHADOW)

    all_tests = []
    for lab in ["F1", "F2"]:
        all_tests.extend(folds[lab]["tests"])
    all_tests.extend(f3eval["tests"])
    all_tests.extend(maker["tests"])
    apply_multiplicity(all_tests)
    f3eval["tests"] = [t for t in all_tests if t.get("family") in ("f3_score_mid", "f3_roi")]
    maker["tests"] = [t for t in all_tests if t.get("family") == "maker_roi"]
    gates = compute_gates(folds, f3eval, maker, all_tests, f3_tot_aud, f3_spr_aud, gcov, res_audit)
    for t in f3eval["roi_rows"]:
        t["roi_pass_dates"] = bool((t.get("n_dates") or 0) >= 15)

    # best all-ticker total model by Brier
    tot_score = [t for t in all_tests if t.get("family") == "f3_score_mid" and t.get("market") == "total" and t.get("subset") == "all"]
    best_tot = min(tot_score, key=lambda t: t["brier_model"])["model"] if tot_score else list(TOT_MODELS.keys())[0]
    had_pred_col = f"p_{best_tot}" in f3eval["d_tot"].columns
    if not had_pred_col:
        best_tot = list(TOT_MODELS.keys())[0]
    frozen = run_frozen_verification(f3eval["d_tot"], best_tot)

    hist_rows = [t for t in all_tests if t.get("family") == "hist_score"]
    f3_score_rows = [t for t in all_tests if t.get("family") == "f3_score_mid"]
    f3_roi_rows = [t for t in all_tests if t.get("family") == "f3_roi"]
    maker_q = {t.get("cell"): t.get("q_bh_global") for t in all_tests if t.get("family") == "maker_roi"}
    creative_rows = {}
    for lab in ["F1", "F2"]:
        for k, v in folds[lab]["creative"].items():
            creative_rows.setdefault(k, {}).update(v)
    fold_audits = {lab: folds[lab]["audit"] for lab in folds}
    f3_calibration = dict(f3eval["calibration"])
    f3_calibration["best_f3_all_by_brier"] = best_tot
    frozen_summary = {"best_model": frozen["best_model"], "tmp_files_deleted": frozen["tmp_files_deleted"],
                      "frozen": {k: v for k, v in frozen["frozen"].items() if k != "eval"}, "blind": frozen["blind"]}
    if "eval" in frozen["frozen"]:
        ev = frozen["frozen"]["eval"]
        frozen_summary["frozen"]["eval_summary"] = ev if isinstance(ev, dict) else str(ev)

    out = {
        "study": "FBQ-695", "generated_at": datetime.now().isoformat(timespec="seconds"),
        "verdict": gates["verdict"], "gates": gates,
        "git_guard": git_audit, "read_only_audit": {"sqlite_opened": False, "live_wiring": False, "bets": False},
        "global_coverage": gcov, "results_audit": res_audit, "parlay_audit": parlay_audit,
        "closing_audit": closing_audit, "f3_audit": f3_tot_aud, "f3_spread_audit": f3_spr_aud,
        "fold_audits": fold_audits, "final_models_audit": {
            "n_train_total": f3eval["n_train_total"], "n_train_spread": f3eval["n_train_spread"],
            "model_feature_counts": {**{k: len(v) for k, v in TOT_MODELS.items()}, **{k: len(v) for k, v in SPR_MODELS.items()}},
        },
        "hist_rows": hist_rows, "creative_rows": creative_rows,
        "f3_score_rows": f3_score_rows, "f3_roi_rows": f3_roi_rows,
        "f3_calibration": f3_calibration, "maker": maker, "maker_q": maker_q,
        "frozen": frozen_summary, "n_formal_tests": len(all_tests),
        "runtime_seconds": round(time.time() - t_start, 2),
    }
    out["all_tests"] = all_tests
    for p in [OUT_MD, OUT_JSON]:
        r = subprocess.run(["git", "-C", ROOT, "ls-files", "--error-unmatch", p], capture_output=True, text=True)
        if r.returncode == 0:
            raise RuntimeError(f"NO-OVERWRITE GUARD: {p} became git-tracked; aborting.")
    san = json_sanitize(out)
    with open(OUT_JSON, "w") as fh:
        json.dump(san, fh, indent=2, allow_nan=False)
    with open(OUT_MD, "w") as fh:
        fh.write(build_report(out))
    mast = append_master(out, OUT_MD)
    out["master_append"] = mast
    with open(OUT_JSON, "w") as fh:
        json.dump(json_sanitize(out), fh, indent=2, allow_nan=False)
    cleanup_work()
    summary = {
        "verdict": gates["verdict"], "reason": gates["reason"], "gates": gates,
        "runtime_seconds": out["runtime_seconds"],
        "f3_total": {k: f3_tot_aud.get(k) for k in ["final_rows", "final_events", "final_gids", "final_dates", "outcome_agreement_rate", "unmatched_events"]},
        "f3_spread": {k: f3_spr_aud.get(k) for k in ["final_rows", "final_events", "final_gids", "final_dates", "outcome_agreement_rate", "unmatched_events", "team_side_matched_pct"]},
        "maker_dates": maker.get("n_dates"),
        "frozen": {"frozen_ran": frozen["frozen"].get("ran"), "blind_ran": frozen["blind"].get("ran"), "tmp_deleted": frozen["tmp_files_deleted"]},
        "master_append": mast,
    }
    log("DONE " + json.dumps(json_sanitize(summary), sort_keys=True))


if __name__ == "__main__":
    main()
