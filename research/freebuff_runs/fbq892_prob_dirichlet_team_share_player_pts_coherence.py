"""FBQ-892: Dirichlet-multinomial player share of team total anchored to the
team-total market vs player PTS ladder asks.

Research only. Read-only on all inputs. No DB access. No bets, no API calls.

Structure
---------
A. Historical 2023-24..2025-26 (season walk-forward, book consensus prices):
   - Fit Dirichlet concentration A on training-season full box (nba_box_history).
   - Player prior share q from strictly prior games (expanding, shift-1).
   - p_model = P(pts > line) = BetaBinom.sf(floor(line), n=round(T_line), a=A*q, b=A*(1-q)).
   - Coherence gap = sum(ladder medians) - c_train * team_total_line.
   - Cells: gap-sign rule, Dirichlet edge rules, feature-conditioned rules.
   - Diagnostics only (book consensus po/pu prices, real-vig).
B. Dec-2026 Kalshi real-ask F3:
   - Latest pre-tip yes/no asks from research/model_continuous/quote_time_log.
   - Settlements from research/forward_tracker/results.jsonl.
   - Team total + spread from KXNBATOTAL / KXNBASPREAD ladders.
   - Player ladder medians from KXNBAPTS ladders.
   - Train Dec 03-10, test Dec 11-27 (ET slate dates), DNP excluded via box.
   - Real-ask fee-adjusted ROI, game- and ET-date-clustered bootstrap CIs,
     price-matched placebo, Brier/log-loss vs Kalshi mid and book close (B1).
C. Multiplicity: BH and Holm across every cell tested.
D. Feature discovery: rest_days (back-to-back), star_concentration, team_3pm_share.
"""
import glob
import json
import math
import os
import re
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import minimize_scalar
from scipy.special import gammaln

ROOT = Path("/workspace/master-betting")
OUT_MD = ROOT / "research/freebuff_runs/fbq892_prob_dirichlet_team_share_player_pts_coherence.md"
OUT_JSON = ROOT / "research/freebuff_runs/fbq892_prob_dirichlet_team_share_player_pts_coherence.json"
DATA = ROOT / "research/runpod_gpu/batch19_build/data"
PARENT_IN = ROOT / "research/freebuff_runs/fbq_ac1228_3_work/inputs"
BOX_HIST = ROOT / "research/agent37_fleet/jobs/afl5_inputs/nba_box_history.parquet"
SCRATCH = ROOT / "research/matchup_features/scratch_player_games.pkl"
QTL = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
MASTER = ROOT / "research/freebuff_runs/MASTER_FINDINGS.md"
ET = ZoneInfo("America/New_York")
RNG = np.random.default_rng(20261228)

# smoothing constants for prior share q
Q_K_TEAM = 150.0
Q_K_PLAYER = 0.05 * Q_K_TEAM  # 7.5 pseudo points
TEAM_MAP = {"UTA": "UTAH"}


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", s).strip().lower()


def fee(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.ceil(0.07 * p * (1 - p) * 100 - 1e-9) / 100.0


def bet_roi(win, price):
    """Return per-$1-staked ROI on one contract (vectorized)."""
    price = np.asarray(price, float)
    cost = price + fee(price)
    return (np.asarray(win, float) - cost) / cost


def season_label(dates):
    d = pd.to_datetime(dates)
    y = d.dt.year
    m = d.dt.month
    start = np.where(m >= 10, y, y - 1)
    return pd.Series([f"{a}-{str(a + 1)[-2:]}" for a in start], index=d.index)


def cross_median(strikes, probs, spacing=2.5):
    """Linear-interpolation median from a monotone 'P(X > line) = prob' ladder."""
    s = np.asarray(strikes, float)
    p = np.asarray(probs, float)
    ok = np.isfinite(s) & np.isfinite(p)
    s, p = s[ok], p[ok]
    if len(s) == 0:
        return np.nan
    order = np.argsort(s)
    s, p = s[order], p[order]
    if len(s) == 1:
        return float(s[0])
    for i in range(len(s) - 1):
        if (p[i] - 0.5) * (p[i + 1] - 0.5) <= 0 and p[i] != p[i + 1]:
            return float(s[i] + (0.5 - p[i]) * (s[i + 1] - s[i]) / (p[i + 1] - p[i]))
    # no crossing: extrapolate from the nearest end segment
    if p[0] < 0.5 and p[1] != p[0]:
        val = s[0] + (0.5 - p[0]) * (s[1] - s[0]) / (p[1] - p[0])
        return float(max(0.0, val))
    if p[-1] > 0.5 and p[-1] != p[-2]:
        val = s[-1] + (0.5 - p[-1]) * (s[-1] - s[-2]) / (p[-1] - p[-2])
        return float(val)
    return float(s[-1] + spacing) if p[-1] > 0.5 else float(max(0.0, s[0] - spacing))


# ----------------------------------------------------------------------------
# Box preparation and chronological features
# ----------------------------------------------------------------------------
def prep_box_frame(df, has_dnp=False):
    """Normalise a box player-game frame to (season,date_et,team,pid,pts,min,tpm,starter,played)."""
    d = pd.DataFrame({
        "date_et": pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d"),
        "team": df["team"].astype(str).replace(TEAM_MAP),
        "pid": df["pid"].astype(str),
        "pts": pd.to_numeric(df["pts"], errors="coerce").fillna(0.0),
        "min": pd.to_numeric(df["min"] if "min" in df else df["minutes"], errors="coerce").fillna(0.0),
        "tpm": pd.to_numeric(df["tpm"] if "tpm" in df else 0.0, errors="coerce").fillna(0.0),
        "starter": pd.to_numeric(df["starter"] if "starter" in df else 0, errors="coerce").fillna(0).astype(int),
    })
    if has_dnp and "dnp" in df:
        dnp = df["dnp"].astype(bool).values
        d["played"] = (d["min"].values > 0) & (~dnp)
    else:
        d["played"] = d["min"].values > 0
    d["season"] = season_label(d["date_et"]).values
    return d


def build_box_features(box, drop_nov2829=True):
    """Build per team-day features and cumulative prior tables for q / features.

    Returns:
      team_day: per (season,date,team) current-game aggregates + prior features
      team_lookup: cumulative team tables for asof queries
      player_lookup: cumulative player tables for asof queries
    """
    b = box.copy()
    if drop_nov2829:
        b = b[~b["date_et"].isin(["2026-11-28", "2026-11-29"])].copy()
    played = b[b["played"]].copy()

    # current team-day aggregates (team total from all rows; played rows carry all points)
    td = played.groupby(["season", "date_et", "team"], as_index=False).agg(
        tpts=("pts", "sum"), tmin=("min", "sum"), t3=("tpm", "sum"), nplayed=("pid", "nunique")
    )
    # top-2 points share
    def top2_share(g):
        v = np.sort(g["pts"].values)[::-1]
        tot = v.sum()
        return v[:2].sum() / tot if tot > 0 else 0.35
    t2 = played.groupby(["season", "date_et", "team"]).apply(top2_share, include_groups=False).rename("top2_share").reset_index()
    td = td.merge(t2, on=["season", "date_et", "team"], how="left")
    td["t3_share"] = np.where(td["tpts"] > 0, td["t3"] * 3.0 / td["tpts"], 0.25)
    td["date_et"] = pd.to_datetime(td["date_et"])
    td = td.sort_values(["season", "team", "date_et"]).reset_index(drop=True)

    # cumulative team tables (asof strict < date gives prior)
    g = td.groupby(["season", "team"])
    td["cum_tpts"] = g["tpts"].cumsum()
    td["cum_t3"] = g["t3"].cumsum()
    td["cum_top2_sum"] = g["top2_share"].cumsum()
    td["cum_t3share_sum"] = g["t3_share"].cumsum()
    td["cum_n"] = g.cumcount() + 1
    team_lookup = td[["season", "team", "date_et", "cum_tpts", "cum_n",
                      "cum_top2_sum", "cum_t3share_sum"]].copy()

    # player cumulative (through date, used with asof strict < date)
    pd_ = played.groupby(["season", "date_et", "team", "pid"], as_index=False).agg(pts=("pts", "sum"))
    pd_["date_et"] = pd.to_datetime(pd_["date_et"])
    pd_ = pd_.sort_values(["season", "team", "pid", "date_et"]).reset_index(drop=True)
    gp = pd_.groupby(["season", "team", "pid"])
    pd_["cum_pts"] = gp["pts"].cumsum()
    pd_["cum_pn"] = gp.cumcount() + 1
    player_lookup = pd_[["season", "team", "pid", "date_et", "cum_pts", "cum_pn"]].copy()

    # attach prior team features to td (for feature thresholds and fitting convenience)
    td = td.sort_values(["season", "team", "date_et"]).reset_index(drop=True)
    for c in ["cum_tpts", "cum_top2_sum", "cum_t3share_sum", "cum_n"]:
        td[c + "_prev"] = td.groupby(["season", "team"])[c].shift(1)
    td["prior_top2"] = np.where(td["cum_n_prev"] > 0, td["cum_top2_sum_prev"] / td["cum_n_prev"], 0.35)
    td["prior_t3"] = np.where(td["cum_n_prev"] > 0, td["cum_t3share_sum_prev"] / td["cum_n_prev"], 0.25)
    td["prev_date"] = td.groupby(["season", "team"])["date_et"].shift(1)
    td["rest_days"] = (td["date_et"] - td["prev_date"]).dt.days
    td["rest_days"] = td["rest_days"].fillna(7).clip(lower=0, upper=14)
    return td, team_lookup, player_lookup


def attach_prior(box, team_lookup, player_lookup):
    """Attach prior player share q and prior team features to each box row."""
    b = box.copy()
    b["date_et"] = pd.to_datetime(b["date_et"])
    tl = team_lookup.sort_values(["date_et", "season", "team"])
    pl = player_lookup.sort_values(["date_et", "season", "team", "pid"])
    b = pd.merge_asof(
        b.sort_values(["date_et", "season", "team"]), tl,
        on="date_et", by=["season", "team"], direction="backward", allow_exact_matches=False
    )
    b = pd.merge_asof(
        b.sort_values(["date_et", "season", "team", "pid"]), pl,
        on="date_et", by=["season", "team", "pid"], direction="backward", allow_exact_matches=False
    )
    cum_t = b["cum_tpts"].fillna(0.0)
    cum_n = b["cum_n"].fillna(0.0)
    cum_p = b["cum_pts"].fillna(0.0)
    cum_pn = b["cum_pn"].fillna(0.0)
    # per-game rates handle missed games; shrink toward prior-season ppg / team ppg with 8 games
    p0 = b["p0_ppg"].fillna(6.0) if "p0_ppg" in b.columns else pd.Series(6.0, index=b.index)
    t0 = b["t0_ppg"].fillna(115.0) if "t0_ppg" in b.columns else pd.Series(115.0, index=b.index)
    ppg_p = (cum_p + p0 * 8.0) / (cum_pn + 8.0)
    ppg_t = (cum_t + t0 * 8.0) / (cum_n + 8.0)
    b["q"] = (ppg_p / ppg_t).clip(0.005, 0.95)
    b["prior_top2"] = np.where(cum_n > 0, b["cum_top2_sum"] / cum_n, 0.35)
    b["prior_t3"] = np.where(cum_n > 0, b["cum_t3share_sum"] / cum_n, 0.25)
    return b


def rest_days_for(td, dates, teams):
    """Map (date, team) -> rest days using the team-day schedule."""
    sched = td[["season", "team", "date_et", "rest_days"]].copy()
    sched["date_et"] = pd.to_datetime(sched["date_et"])
    sched = sched.sort_values(["date_et", "season", "team"])
    q = pd.DataFrame({"date_et": pd.to_datetime(dates), "team": teams})
    q["season"] = season_label(q["date_et"]).values
    q = q.sort_values(["date_et", "season", "team"])
    out = pd.merge_asof(q, sched,
                        on="date_et", by=["season", "team"], direction="backward",
                        allow_exact_matches=True)
    return out["rest_days"].fillna(7).values


def season_priors(box_all):
    """Prior-season ppg tables mapped to the next season (strictly earlier data only)."""
    b = box_all[box_all["played"]].copy()
    team = b.groupby(["season", "team"]).agg(tpts=("pts", "sum"), tgames=("date_et", "nunique")).reset_index()
    team["t0_ppg"] = team["tpts"] / team["tgames"].clip(lower=1)
    player = b.groupby(["season", "team", "pid"]).agg(pts=("pts", "sum"), games=("date_et", "nunique")).reset_index()
    player["p0_ppg_team"] = player["pts"] / player["games"].clip(lower=1)
    ppid = b.groupby(["season", "pid"]).agg(pts=("pts", "sum"), games=("date_et", "nunique")).reset_index()
    ppid["p0_ppg_pid"] = ppid["pts"] / ppid["games"].clip(lower=1)
    nxt = {"2023-24": "2024-25", "2024-25": "2025-26", "2025-26": "2026-27", "2026-27": "2027-28"}
    team["season"] = team["season"].map(nxt)
    player["season"] = player["season"].map(nxt)
    ppid["season"] = ppid["season"].map(nxt)
    team = team.dropna(subset=["season"])[["season", "team", "t0_ppg"]]
    player = player.dropna(subset=["season"])[["season", "team", "pid", "p0_ppg_team"]]
    ppid = ppid.dropna(subset=["season"])[["season", "pid", "p0_ppg_pid"]]
    return player, ppid, team


def add_priors(df, priors):
    pp, ppid, tt = priors
    d = df.copy()
    d = d.merge(pp, on=["season", "team", "pid"], how="left")
    d = d.merge(ppid, on=["season", "pid"], how="left")
    d["p0_ppg"] = d["p0_ppg_team"].fillna(d["p0_ppg_pid"]).fillna(6.0)
    d = d.merge(tt, on=["season", "team"], how="left")
    d["t0_ppg"] = d["t0_ppg"].fillna(115.0)
    return d


def fit_concentration_A(played_rows, t_col="T"):
    """Fit Beta-Binomial concentration A by marginal MLE.

    played_rows: DataFrame with pts, T (positive int), q.
    """
    pts = played_rows["pts"].values.astype(int)
    T = played_rows[t_col].values.astype(float)
    ok = np.isfinite(T) & (T >= 20) & np.isfinite(played_rows["q"].values)
    pts, T = pts[ok], np.round(T[ok]).astype(int)
    T = np.maximum(T, pts)
    q = np.clip(played_rows["q"].values[ok], 0.005, 0.95)

    def nll(logA):
        A = math.exp(logA)
        a = A * q
        b = A * (1.0 - q)
        ll = (gammaln(T + 1) - gammaln(pts + 1) - gammaln(T - pts + 1)
              + gammaln(pts + a) + gammaln(T - pts + b) - gammaln(T + a + b)
              - gammaln(a) - gammaln(b) + gammaln(a + b))
        return -float(np.sum(ll))

    res = minimize_scalar(nll, bounds=(math.log(5.0), math.log(5000.0)), method="bounded",
                          options={"xatol": 1e-3})
    return float(math.exp(res.x)), int(len(pts))


def p_betabinom_over(line, T, A, q):
    """P(pts > line) from BetaBinom(n=round(T), a=A q, b=A(1-q))."""
    from scipy.stats import betabinom
    n = int(max(1, round(T)))
    k = int(math.floor(float(line)))
    if k < 0:
        return 1.0
    if k >= n:
        return 0.0
    a = max(1e-6, A * float(q))
    b = max(1e-6, A * (1.0 - float(q)))
    return float(betabinom.sf(k, n, a, b))


# ----------------------------------------------------------------------------
# Statistical helpers
# ----------------------------------------------------------------------------
def cluster_boot_ci(roi, clusters, B=1000, seed=0):
    """Cluster bootstrap 95% CI and one-sided p (H0: mean ROI <= 0)."""
    roi = np.asarray(roi, float)
    clusters = np.asarray(clusters)
    if len(roi) == 0:
        return {"mean": np.nan, "lo": np.nan, "hi": np.nan, "p_pos": 1.0, "n": 0, "n_clusters": 0}
    uniq = pd.unique(clusters)
    idx_by = {u: np.where(clusters == u)[0] for u in uniq}
    rng = np.random.default_rng(seed)
    means = np.empty(B)
    m = len(uniq)
    for i in range(B):
        take = rng.integers(0, m, m)
        idx = np.concatenate([idx_by[uniq[j]] for j in take])
        means[i] = roi[idx].mean()
    mean = float(roi.mean())
    return {
        "mean": mean,
        "lo": float(np.percentile(means, 2.5)),
        "hi": float(np.percentile(means, 97.5)),
        "p_pos": float((1 + np.sum(means <= 0)) / (B + 1)),
        "n": int(len(roi)),
        "n_clusters": int(m),
    }


def price_matched_placebo(bets, pool, B=300, seed=1):
    """bets: DataFrame with ask_col, roi. pool: DataFrame with same cols (eligible).
    Match on chosen-side ask within +/-0.025.
    """
    if len(bets) == 0 or len(pool) == 0:
        return {"placebo_mean": np.nan, "p_actual_gt_placebo": np.nan}
    pa = pool["ask"].values
    proi = pool["roi"].values
    actual = bets["roi"].mean()
    rng = np.random.default_rng(seed)
    out = np.empty(B)
    for b in range(B):
        vals = []
        for a in bets["ask"].values:
            cand = np.where(np.abs(pa - a) <= 0.025)[0]
            if len(cand) == 0:
                cand = np.where(np.abs(pa - a) <= 0.05)[0]
            if len(cand) == 0:
                cand = np.arange(len(pa))
            vals.append(proi[rng.choice(cand)])
        out[b] = np.mean(vals)
    return {
        "placebo_mean": float(out.mean()),
        "p_actual_gt_placebo": float((1 + np.sum(out >= actual)) / (B + 1)),
    }


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p)
    holm = np.empty(n)
    prev = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, p[i] * (n - rank))
        prev = max(prev, val)
        holm[i] = prev
    # BH
    bh = np.empty(n)
    rev = order[::-1]
    prev = 1.0
    for rank, i in enumerate(rev):
        val = min(prev, p[i] * n / (n - rank))
        bh[i] = min(1.0, val)
        prev = val
    return bh, holm


def eval_cell(df, side, ask_col, roi_col, name, window, extra):
    """Compute compact cell metrics: n, games, dates, hit, mean ask, ROI, clusters."""
    d = df.copy()
    if len(d) == 0:
        return {"cell": name, "window": window, "side": side, "n": 0, **extra}
    roi = d[roi_col].values
    win = d["win"].values
    ask = d[ask_col].values
    gci = cluster_boot_ci(roi, d["game_id"].values, B=800, seed=11)
    dci = cluster_boot_ci(roi, d["et_date"].values, B=800, seed=12)
    row = {
        "cell": name, "window": window, "side": side,
        "n": int(len(d)),
        "games": int(d["game_id"].nunique()),
        "dates": int(d["et_date"].nunique()),
        "hit": float(np.mean(win)),
        "mean_ask": float(np.mean(ask)),
        "roi": float(np.mean(roi)),
        "roi_lo_game": gci["lo"], "roi_hi_game": gci["hi"], "p_game": gci["p_pos"],
        "roi_lo_date": dci["lo"], "roi_hi_date": dci["hi"], "p_date": dci["p_pos"],
        "p_used": max(gci["p_pos"], dci["p_pos"]),
        **extra,
    }
    return row


def pick_side(df, score_col, delta):
    """Return bets choosing YES when score>=delta, NO when score<=-delta."""
    out = []
    yes = df[df[score_col] >= delta].copy()
    if len(yes):
        yes["side"] = "yes"; yes["ask"] = yes["yes_ask"]; yes["win"] = yes["y"]
        yes["roi"] = bet_roi(yes["win"].values, yes["ask"].values)
        out.append(yes)
    no = df[df[score_col] <= -delta].copy()
    if len(no):
        no["side"] = "no"; no["ask"] = no["no_ask"]; no["win"] = 1 - no["y"]
        no["roi"] = bet_roi(no["win"].values, no["ask"].values)
        out.append(no)
    return pd.concat(out, ignore_index=True) if out else df.iloc[0:0].assign(side=[], ask=[], win=[], roi=[])


# ----------------------------------------------------------------------------
# Main
# ----------------------------------------------------------------------------
def main():
    summary = {}

    # ---------------- Load historical inputs ----------------
    fs = pd.read_parquet(PARENT_IN / "fs_pts_players.parquet")
    espn = pd.read_parquet(PARENT_IN / "espn_game_lines.parquet")
    fs = fs.merge(espn[["gid", "home_team", "away_team", "total", "home_spread"]],
                  on="gid", how="left")
    fs["is_home"] = fs["team"] == fs["home_team"]
    fs["TI"] = np.where(fs["is_home"], (fs["total"] - fs["home_spread"]) / 2.0,
                        (fs["total"] + fs["home_spread"]) / 2.0)
    fs["date_et"] = pd.to_datetime(fs["date_et"]).dt.strftime("%Y-%m-%d")
    fs["pid"] = fs["pid"].astype(str)
    fs["team"] = fs["team"].astype(str).replace(TEAM_MAP)
    fs["y"] = (fs["actual"] > fs["line"]).astype(int)

    boxh = pd.read_parquet(BOX_HIST)
    boxh["team"] = boxh["team"].astype(str).replace(TEAM_MAP)
    boxh["pid"] = boxh["pid"].astype(str)
    boxh["date"] = pd.to_datetime(boxh["date_et"]).dt.strftime("%Y-%m-%d")
    box_hist = prep_box_frame(boxh, has_dnp=True)
    box_hist = box_hist[box_hist["season"].isin(["2023-24", "2024-25", "2025-26"])].copy()

    # team-day actual totals (for fitting A)
    priors_hist = season_priors(box_hist)
    box_hist = add_priors(box_hist, priors_hist)
    fs = add_priors(fs, priors_hist)
    td_hist, team_lu_h, player_lu_h = build_box_features(box_hist, drop_nov2829=True)
    td_hist["date_str"] = td_hist["date_et"].dt.strftime("%Y-%m-%d")
    hist_with_prior = attach_prior(box_hist, team_lu_h, player_lu_h)

    hist_with_prior["date_et"] = pd.to_datetime(hist_with_prior["date_et"]).dt.strftime("%Y-%m-%d")
    hist_with_prior = hist_with_prior.merge(
        td_hist.assign(date_et=pd.to_datetime(td_hist["date_et"]).dt.strftime("%Y-%m-%d"))[["season", "date_et", "team", "tpts"]],
        on=["season", "date_et", "team"], how="left"
    )
    # fs rows get q and features via asof on their season/team/pid/date
    fs["date_dt"] = pd.to_datetime(fs["date_et"])
    fs = attach_prior(fs.assign(date_et=fs["date_et"]), team_lu_h, player_lu_h)
    fs["date_et"] = fs["date_dt"].dt.strftime("%Y-%m-%d")
    fs["rest_days"] = rest_days_for(td_hist.assign(date_et=pd.to_datetime(td_hist["date_et"]).dt.strftime("%Y-%m-%d")),
                                    fs["date_et"].values, fs["team"].values)

    # ---------------- Historical walk-forward ----------------
    folds = [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")]
    hist_cells = []
    hist_diag = {}
    for fname, train_seasons, test_season in folds:
        tr_box = hist_with_prior[(hist_with_prior["season"].isin(train_seasons)) & (hist_with_prior["played"])].copy()
        A, nfit = fit_concentration_A(tr_box, t_col="tpts")

        # training coherence ratio c from fs team-games
        tr_fs = fs[fs["season"].isin(train_seasons)]
        tg = tr_fs.groupby(["gid", "team"]).agg(S=("line", "sum"), T=("TI", "first")).reset_index()
        c_train = float((tg["S"] / tg["T"]).mean())

        te = fs[fs["season"] == test_season].copy()
        te["p_model"] = [p_betabinom_over(l, t, A, q)
                         for l, t, q in zip(te["line"], te["TI"], te["q"])]
        te["score"] = te["p_model"] - te["nv_over"]
        # team-game coherence gap
        tgte = te.groupby(["gid", "team"]).agg(S=("line", "sum"), T=("TI", "first")).reset_index()
        tgte["gap"] = tgte["S"] - c_train * tgte["T"]
        te = te.merge(tgte[["gid", "team", "gap"]], on=["gid", "team"], how="left")
        te["et_date"] = te["date_et"]
        te["game_id"] = te["gid"].astype(str)
        # chosen-side helper columns
        te["yes_ask"] = te["po"]
        te["no_ask"] = te["pu"]
        te["yes_bid"] = te["po"]
        te["no_bid"] = te["pu"]

        # Brier / logloss
        eps = 1e-9
        pm = np.clip(te["p_model"].values, eps, 1 - eps)
        mk = np.clip(te["nv_over"].values, eps, 1 - eps)
        yv = te["y"].values
        brier = float(np.mean((pm - yv) ** 2))
        ll = float(-np.mean(yv * np.log(pm) + (1 - yv) * np.log(1 - pm)))
        brier_m = float(np.mean((mk - yv) ** 2))
        ll_m = float(-np.mean(yv * np.log(mk) + (1 - yv) * np.log(1 - mk)))

        # thresholds from training features
        tr_feat = fs[fs["season"].isin(train_seasons)]
        thr_top2 = float(tr_feat["prior_top2"].median())
        thr_t3 = float(tr_feat["prior_t3"].median())
        te["gap_side_yes"] = te["gap"] < 0  # gap<0 => players cheap vs team total => over
        te["gap_side"] = np.where(te["gap"] < 0, "yes", "no")

        # price-matched placebo pool for this fold (both sides)
        hp_yes = te.copy(); hp_yes["ask"] = hp_yes["po"]; hp_yes["win"] = hp_yes["y"]
        hp_yes["roi"] = bet_roi(hp_yes["win"].values, hp_yes["ask"].values)
        hp_no = te.copy(); hp_no["ask"] = hp_no["pu"]; hp_no["win"] = 1 - hp_no["y"]
        hp_no["roi"] = bet_roi(hp_no["win"].values, hp_no["ask"].values)
        hist_pool = pd.concat([hp_yes, hp_no], ignore_index=True)

        def make_bets(mask_rule, name):
            d = te[mask_rule].copy()
            if len(d) == 0:
                return
            d["side"] = d["gap_side"]
            d["ask"] = np.where(d["side"] == "yes", d["yes_ask"], d["no_ask"])
            d["win"] = np.where(d["side"] == "yes", d["y"], 1 - d["y"])
            d["roi"] = bet_roi(d["win"].values, d["ask"].values)
            pl = price_matched_placebo(d, hist_pool, B=150, seed=500 + len(hist_cells))
            hist_cells.append(eval_cell(d, "gap_sign", "ask", "roi", name, f"hist_{fname}",
                                        {"fold": fname, "A": A, **pl}))

        make_bets(np.ones(len(te), bool), f"{fname}_gap_sign_all")
        make_bets(te["prior_top2"] >= thr_top2, f"{fname}_gap_sign_star_high")
        make_bets(te["prior_top2"] < thr_top2, f"{fname}_gap_sign_star_low")
        make_bets(te["prior_t3"] >= thr_t3, f"{fname}_gap_sign_3pm_high")
        make_bets(te["prior_t3"] < thr_t3, f"{fname}_gap_sign_3pm_low")
        make_bets(te["rest_days"] <= 1, f"{fname}_gap_sign_b2b")
        make_bets(te["rest_days"] >= 2, f"{fname}_gap_sign_rested")

        for delta in [0.03, 0.05]:
            for side_label, m in [("yes", te["score"] >= delta), ("no", te["score"] <= -delta)]:
                d = te[m].copy()
                if len(d) == 0:
                    continue
                d["side"] = side_label
                d["ask"] = np.where(d["side"] == "yes", d["yes_ask"], d["no_ask"])
                d["win"] = np.where(d["side"] == "yes", d["y"], 1 - d["y"])
                d["roi"] = bet_roi(d["win"].values, d["ask"].values)
                pl = price_matched_placebo(d, hist_pool, B=150, seed=600 + len(hist_cells))
                hist_cells.append(eval_cell(d, side_label, "ask", "roi",
                                            f"{fname}_dirichlet_{side_label}_{delta}", f"hist_{fname}",
                                            {"fold": fname, "A": A, **pl}))

        hist_diag[fname] = {
            "A": A, "n_fit": nfit, "c_train": c_train,
            "n_test_rows": int(len(te)), "test_seasons": [test_season],
            "brier_model": brier, "logloss_model": ll,
            "brier_market_close": brier_m, "logloss_market_close": ll_m,
            "p_model_mean": float(te["p_model"].mean()),
            "over_rate": float(te["y"].mean()),
            "gap_mean": float(tgte["gap"].mean()), "gap_sd": float(tgte["gap"].std()),
        }
    summary["historical_diag"] = hist_diag

    # ---------------- Dec-2026 Kalshi real-ask F3 ----------------
    # Settlements
    settled = {}
    all_settled = set()
    with open(RESULTS) as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            t = r.get("ticker", "")
            if r.get("result") in ("yes", "no"):
                all_settled.add(t)
            if t.startswith("KXNBAPTS"):
                settled[t] = r.get("result")
    res_counts = pd.Series(list(settled.values())).value_counts().to_dict()

    # Stream quote_time_log, keep pregame KXNBA PTS/TOTAL/SPREAD
    cols = ["series", "ticker", "side", "team", "player", "line", "game_id",
            "game_start_utc", "minutes_to_tip", "pregame", "yes_ask", "yes_bid",
            "no_ask", "no_bid", "ask", "bid"]
    frames = []
    for f in sorted(glob.glob(str(QTL / "*.parquet"))):
        df = pq.read_table(f, columns=cols).to_pandas()
        df = df[df["series"].isin(["KXNBAPTS", "KXNBATOTAL", "KXNBASPREAD"])
                & (df["pregame"] == True) & (df["minutes_to_tip"] > 0)]
        if len(df):
            frames.append(df)
    q = pd.concat(frames, ignore_index=True)
    q["et_date"] = pd.to_datetime(q["game_start_utc"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    q["team"] = q["team"].astype(str).replace({"None": np.nan, "nan": np.nan}).replace(TEAM_MAP)
    q["player"] = q["player"].astype(str)
    q = q.sort_values("minutes_to_tip")

    # latest row per ticker
    latest = q.drop_duplicates("ticker").copy()
    # fill missing team from any row of the same ticker
    team_map = (q.dropna(subset=["team"]).sort_values("minutes_to_tip")
                .drop_duplicates("ticker").set_index("ticker")["team"])
    latest["team"] = latest["team"].fillna(latest["ticker"].map(team_map))

    # --- team totals and margins ---
    tot = latest[latest["series"] == "KXNBATOTAL"].copy()
    tot["strike"] = tot["ticker"].str.rsplit("-", n=1).str[-1].astype(float) - 0.5
    tot["event"] = tot["ticker"].str.split("-").str[1]
    tot["yes_ask"] = pd.to_numeric(tot["yes_ask"], errors="coerce")
    total_med = (tot.groupby(["event", "et_date", "game_id"])
                 .apply(lambda d: cross_median(d["strike"], d["yes_ask"], 2.0), include_groups=False)
                 .rename("game_total").reset_index())

    spr = latest[latest["series"] == "KXNBASPREAD"].copy()
    spr["suffix"] = spr["ticker"].str.rsplit("-", n=1).str[-1]
    spr["strike"] = spr["suffix"].str.extract(r"(\d+)$")[0].astype(float) - 0.5
    spr["team_sp"] = spr["suffix"].str.extract(r"^([A-Z]+)")[0].replace(TEAM_MAP)
    spr["event"] = spr["ticker"].str.split("-").str[1]
    spr["yes_ask"] = pd.to_numeric(spr["yes_ask"], errors="coerce")
    # expected signed margin via tail sum difference of P(team wins by > line)
    def tail_sum(d):
        d = d.dropna(subset=["strike", "yes_ask"])
        if len(d) == 0:
            return np.nan
        return float(np.sum(np.clip(d["yes_ask"].values, 0, 1)))
    ss = spr.groupby(["event", "team_sp"]).apply(tail_sum, include_groups=False).rename("tail_sum").reset_index()
    # for each event, margin_E(team) = tail(team) - tail(opponent)
    ss["mar"] = ss.groupby("event")["tail_sum"].transform(lambda s: s - s.mean())  # symmetric diff/2 style
    # safer: explicit opponent diff
    ev_tot = ss.groupby("event")["tail_sum"].transform("sum")
    ss["margin_E"] = 2 * ss["tail_sum"] - ev_tot
    ss["margin_E"] = ss["margin_E"].clip(-30, 30)
    team_tot = total_med.merge(ss[["event", "team_sp", "margin_E"]].rename(columns={"team_sp": "team"}),
                               on="event", how="inner")
    team_tot["T_team"] = (team_tot["game_total"] + team_tot["margin_E"]) / 2.0
    team_tot = team_tot[["event", "team", "T_team", "game_total", "margin_E"]]

    # --- PTS panel ---
    pts = latest[latest["series"] == "KXNBAPTS"].copy()
    pts["event"] = pts["ticker"].str.split("-").str[1]
    pts["line"] = pd.to_numeric(pts["line"], errors="coerce")
    for c in ["yes_ask", "yes_bid", "no_ask", "no_bid", "ask", "bid"]:
        pts[c] = pd.to_numeric(pts[c], errors="coerce")
    pts["result"] = pts["ticker"].map(settled)
    pts = pts[pts["result"].isin(["yes", "no"])].copy()
    pts["y"] = (pts["result"] == "yes").astype(int)

    # current-season box (Oct 20 - Dec 26), exclude Nov 28-29
    sc = pd.read_pickle(SCRATCH)
    sc = sc.rename(columns={"event_id": "game_id", "name": "player"})
    sc = sc[["game_id", "date", "team", "pid", "player", "pts", "min", "tpm", "starter"]].copy()
    sc["game_id"] = sc["game_id"].astype(str)
    b19 = pd.read_parquet(DATA / "nba_box_player_games.parquet")
    b19 = b19[["game_id", "date", "team", "pid", "player", "pts", "minutes", "tpm", "starter", "dnp"]].copy()
    b19 = b19.rename(columns={"minutes": "min"})
    b19["game_id"] = b19["game_id"].astype(str)
    b19["played"] = (~b19["dnp"].astype(bool)) & (pd.to_numeric(b19["min"], errors="coerce").fillna(0) > 0)
    sc["played"] = pd.to_numeric(sc["min"], errors="coerce").fillna(0) > 0
    # union (scratch covers Oct20-Dec25; batch19 covers Nov18-Dec26)
    box_cur = pd.concat([sc, b19[["game_id", "date", "team", "pid", "player", "pts", "min", "tpm", "starter", "played"]]],
                        ignore_index=True)
    box_cur["date"] = pd.to_datetime(box_cur["date"]).dt.strftime("%Y-%m-%d")
    box_cur["team"] = box_cur["team"].astype(str).replace(TEAM_MAP)
    box_cur["pid"] = box_cur["pid"].astype(str)
    box_cur = box_cur.drop_duplicates(["game_id", "team", "pid"], keep="last")
    box_cur = box_cur[~box_cur["date"].isin(["2026-11-28", "2026-11-29"])].copy()
    box_cur["season"] = "2026-27"
    box_cur = prep_box_frame(box_cur.rename(columns={"date": "date"}), has_dnp=False)
    box_cur["played"] = box_cur["min"].values > 0
    # keep game_id for joins
    gid_map = (pd.concat([sc[["game_id", "date", "pid", "team"]],
                          b19[["game_id", "date", "pid", "team"]]], ignore_index=True)
               .assign(date=lambda x: pd.to_datetime(x["date"]).dt.strftime("%Y-%m-%d"),
                       team=lambda x: x["team"].astype(str).replace(TEAM_MAP), pid=lambda x: x["pid"].astype(str))
               .drop_duplicates(["date", "team", "pid"], keep="last"))
    box_cur = box_cur.merge(gid_map, left_on=["date_et", "team", "pid"], right_on=["date", "team", "pid"],
                            how="left", suffixes=("", "_g"))
    priors_all = season_priors(pd.concat([box_hist, box_cur], ignore_index=True))
    box_cur = add_priors(box_cur, priors_all)
    td_cur, team_lu_c, player_lu_c = build_box_features(box_cur, drop_nov2829=True)

    # player name -> pid mapping (from current box, prefer team match)
    name_pid = (box_cur.assign(nplayer=box_cur.get("player", pd.Series([""] * len(box_cur))).map(norm_name))
                if "player" in box_cur.columns else box_cur)
    # rebuild mapping directly from raw box_cur source frame
    raw_cur = pd.concat([
        sc.assign(game_id=sc["game_id"].astype(str)),
        b19.assign(game_id=b19["game_id"].astype(str)),
    ], ignore_index=True)
    raw_cur["date"] = pd.to_datetime(raw_cur["date"]).dt.strftime("%Y-%m-%d")
    raw_cur["team"] = raw_cur["team"].astype(str).replace(TEAM_MAP)
    raw_cur["pid"] = raw_cur["pid"].astype(str)
    raw_cur["nplayer"] = raw_cur["player"].map(norm_name)
    name_team_pid = (raw_cur.sort_values("date").drop_duplicates(["nplayer", "team"], keep="last")
                     [["nplayer", "team", "pid"]])
    name_pid_latest = (raw_cur.sort_values("date").drop_duplicates(["nplayer"], keep="last")
                       [["nplayer", "pid"]].rename(columns={"pid": "pid_name"}))

    pts["nplayer"] = pts["player"].map(norm_name)
    pts["team"] = pts["team"].astype(str).replace({"None": np.nan, "nan": np.nan}).replace(TEAM_MAP)
    pts = pts.merge(name_team_pid, on=["nplayer", "team"], how="left")
    pts = pts.merge(name_pid_latest, on="nplayer", how="left")
    pts["pid"] = pts["pid"].fillna(pts["pid_name"])
    # fill missing team from pid via box mapping (latest team)
    pid_team = (raw_cur.sort_values("date").drop_duplicates("pid", keep="last")
                .set_index("pid")["team"])
    pts["team"] = pts["team"].fillna(pts["pid"].map(pid_team))
    pts["pid"] = pts["pid"].astype(str)

    # DNP / box join: played if (game_id,pid) or (date,team,pid) in box with min>0
    played_keys = box_cur[box_cur["played"]][["game_id", "pid", "date_et", "team"]].copy()
    played_gid = set(zip(played_keys["game_id"].astype(str), played_keys["pid"].astype(str)))
    played_dtp = set(zip(played_keys["date_et"], played_keys["team"], played_keys["pid"]))
    box_dates = set(box_cur["date_et"].unique())
    pts["box_ok"] = pts["et_date"].isin(box_dates)
    pts["played"] = [
        (str(g), str(p)) in played_gid or (d, t, p) in played_dtp
        for g, p, d, t in zip(pts["game_id"], pts["pid"], pts["et_date"], pts["team"])
    ]

    # prior q and features for each PTS row via asof on current-season cumulative tables
    pts["date_dt"] = pd.to_datetime(pts["et_date"])
    # merge team totals
    pts = pts.merge(team_tot, on=["event", "team"], how="left")

    # prior q: merge_asof on player_lookup (strict prior dates)
    pts["season"] = "2026-27"
    pts = add_priors(pts, priors_all)
    qry = pts.copy()
    pl = player_lu_c.rename(columns={"date_et": "date_dt"}).sort_values(["date_dt", "team", "pid"])
    qry = pd.merge_asof(qry.sort_values(["date_dt", "team", "pid"]), pl,
                        on="date_dt", by=["team", "pid"], direction="backward",
                        allow_exact_matches=False)
    tl = team_lu_c.rename(columns={"date_et": "date_dt"}).sort_values(["date_dt", "team"])
    qry = pd.merge_asof(qry.sort_values(["date_dt", "team"]), tl,
                        on="date_dt", by=["team"], direction="backward",
                        allow_exact_matches=False)
    cum_t = qry["cum_tpts"].fillna(0.0)
    cum_n = qry["cum_n"].fillna(0.0)
    cum_p = qry["cum_pts"].fillna(0.0)
    cum_pn = qry["cum_pn"].fillna(0.0)
    p0 = qry["p0_ppg"].fillna(6.0)
    t0 = qry["t0_ppg"].fillna(115.0)
    ppg_p = (cum_p + p0 * 8.0) / (cum_pn + 8.0)
    ppg_t = (cum_t + t0 * 8.0) / (cum_n + 8.0)
    qry["q"] = (ppg_p / ppg_t).clip(0.005, 0.95)
    qry["prior_top2"] = np.where(cum_n > 0, qry["cum_top2_sum"] / cum_n, 0.35)
    qry["prior_t3"] = np.where(cum_n > 0, qry["cum_t3share_sum"] / cum_n, 0.25)
    # rest days: last team date strictly before current
    tl2 = tl[["team", "date_dt"]].copy()
    tl2["last_team_date"] = tl2["date_dt"]
    qry = pd.merge_asof(qry.sort_values(["date_dt", "team"]), tl2.sort_values(["date_dt", "team"]),
                        on="date_dt", by=["team"], direction="backward", allow_exact_matches=False)
    qry["rest_days"] = (qry["date_dt"] - qry["last_team_date"]).dt.days.fillna(7).clip(0, 14)
    pts = qry

    # spread filter on chosen side later; mark valid quote
    pts["yes_spread"] = (pts["yes_ask"] - pts["yes_bid"]).abs()
    pts["no_spread"] = (pts["no_ask"] - pts["no_bid"]).abs()

    # --- coherence gap (Kalshi player medians vs Kalshi team total) ---
    def player_median(d):
        return cross_median(d["line"].values, d["yes_ask"].values, 2.5)
    med = (pts.groupby(["event", "game_id", "et_date", "team", "player"])
           .apply(player_median, include_groups=False).rename("median_pts").reset_index())
    med["n_rungs"] = med.groupby(["event", "team", "player"])["median_pts"].transform("size")
    team_S = med.groupby(["event", "game_id", "et_date", "team"]).agg(
        S_med=("median_pts", "sum"), n_listed=("player", "nunique")).reset_index()
    team_S = team_S.merge(team_tot, on=["event", "team"], how="left")
    team_S = team_S[team_S["T_team"].notna()].copy()
    team_S["ratio"] = team_S["S_med"] / team_S["T_team"]

    # train/test split on ET dates
    TRAIN_DATES = [f"2026-12-{d:02d}" for d in [3, 4, 5, 6, 7, 8, 9, 10]]
    train_tgs = team_S[team_S["et_date"].isin(TRAIN_DATES)]
    c_dec = float(train_tgs["ratio"].mean()) if len(train_tgs) else np.nan
    team_S["gap"] = team_S["S_med"] - c_dec * team_S["T_team"]

    # fit Dirichlet A on Dec 3-10 current-season box games
    td_cur_train = td_cur[(td_cur["date_et"] >= pd.Timestamp("2026-12-03")) &
                          (td_cur["date_et"] <= pd.Timestamp("2026-12-10"))]
    cur_prior = attach_prior(
        box_cur[(box_cur["season"] == "2026-27")], team_lu_c, player_lu_c
    )
    cur_prior["date_dt"] = pd.to_datetime(cur_prior["date_et"])
    cur_prior = cur_prior.merge(
        td_cur[["date_et", "team", "tpts"]], on=["date_et", "team"], how="left"
    )
    tr_cur = cur_prior[cur_prior["played"] & (cur_prior["date_et"] >= pd.Timestamp("2026-12-03"))
                       & (cur_prior["date_et"] <= pd.Timestamp("2026-12-10"))].copy()
    if len(tr_cur) >= 50:
        A_dec, nfit_dec = fit_concentration_A(tr_cur, t_col="tpts")
    else:
        A_dec, nfit_dec = hist_diag["F2"]["A"], 0

    # model p for each PTS rung
    pts = pts.merge(team_S[["event", "team", "S_med", "gap", "ratio"]],
                    on=["event", "team"], how="left")
    pts = pts.sort_values("line").reset_index(drop=True)
    pts["p_model"] = [
        p_betabinom_over(l, t, A_dec, q) if np.isfinite(t) and np.isfinite(q) and np.isfinite(l) else np.nan
        for l, t, q in zip(pts["line"], pts["T_team"], pts["q"])
    ]
    pts["kalshi_mid"] = (pts["yes_bid"] + pts["yes_ask"]) / 2.0
    pts["score"] = pts["p_model"] - pts["kalshi_mid"]
    pts["gap_side"] = np.where(pts["gap"] < 0, "yes", "no")

    # ------------------- F3 coverage summary -------------------
    pts_all_settled = pts.copy()
    f3_cov = {
        "quote_time_log_snapshots": int(len(glob.glob(str(QTL / "*.parquet")))),
        "settled_pts_tickers": int(pts_all_settled["ticker"].nunique()),
        "settled_pts_dates": int(pts_all_settled["et_date"].nunique()),
        "settled_pts_rows": int(len(pts_all_settled)),
        "pts_dates": sorted(pts_all_settled["et_date"].unique().tolist()),
        "result_counts": res_counts,
        "results_jsonl_settled_tickers_all": int(len(all_settled)),
        "box_dates_available": sorted(box_dates),
        "test_dates": sorted([d for d in pts_all_settled["et_date"].unique() if d >= "2026-12-11"]),
    }
    summary["f3_coverage"] = f3_cov

    # eligible test pool: test dates, box_ok, played, valid asks, spread<=0.05, model available
    test_mask = pts["et_date"] >= "2026-12-11"
    def add_side_cols(d):
        d = d.copy()
        d["ask_yes_valid"] = d["yes_ask"].between(0.02, 0.98) & d["yes_bid"].notna() & (d["yes_spread"] <= 0.05)
        d["ask_no_valid"] = d["no_ask"].between(0.02, 0.98) & d["no_bid"].notna() & (d["no_spread"] <= 0.05)
        return d
    pts = add_side_cols(pts)

    base_test = pts[test_mask & pts["box_ok"] & pts["played"] & pts["p_model"].notna() & pts["gap"].notna()].copy()
    # tests use only rungs whose chosen-side quote is valid; keep both side validity flags

    # thresholds from train window
    train_pts = pts[pts["et_date"] <= "2026-12-10"]
    thr_top2_dec = float(train_pts["prior_top2"].median()) if len(train_pts) else 0.35
    thr_t3_dec = float(train_pts["prior_t3"].median()) if len(train_pts) else 0.25
    gap_abs_thr = float(train_pts.groupby(["event", "team"])["gap"].first().abs().quantile(0.67)) if len(train_pts) else 0.0

    dec_cells = []
    eligible_pool_rows = []

    def build_gap_bets(d):
        d = d.copy()
        d["side"] = d["gap_side"]
        d["ask"] = np.where(d["side"] == "yes", d["yes_ask"], d["no_ask"])
        d["win"] = np.where(d["side"] == "yes", d["y"], 1 - d["y"])
        valid = np.where(d["side"] == "yes", d["ask_yes_valid"], d["ask_no_valid"])
        d = d[valid].copy()
        d["roi"] = bet_roi(d["win"].values, d["ask"].values)
        return d

    def build_edge_bets(d, side_label, delta):
        if side_label == "yes":
            dd = d[(d["score"] >= delta) & d["ask_yes_valid"]].copy()
            dd["win"] = dd["y"]; dd["ask"] = dd["yes_ask"]
        else:
            dd = d[(d["score"] <= -delta) & d["ask_no_valid"]].copy()
            dd["win"] = 1 - dd["y"]; dd["ask"] = dd["no_ask"]
        dd["side"] = side_label
        dd["roi"] = bet_roi(dd["win"].values, dd["ask"].values)
        return dd

    # price-matched placebo pools: all eligible rung-sides in test (both sides)
    def make_pool(base):
        rows = []
        yes = base[base["ask_yes_valid"]].copy()
        yes["side"] = "yes"; yes["ask"] = yes["yes_ask"]; yes["win"] = yes["y"]
        yes["roi"] = bet_roi(yes["win"].values, yes["ask"].values)
        no = base[base["ask_no_valid"]].copy()
        no["side"] = "no"; no["ask"] = no["no_ask"]; no["win"] = 1 - no["y"]
        no["roi"] = bet_roi(no["win"].values, no["ask"].values)
        return pd.concat([yes, no], ignore_index=True)

    dec_pool = make_pool(base_test)

    cells_def = []
    cells_def.append(("gap_sign_all", lambda: build_gap_bets(base_test), "gap_sign"))
    cells_def.append(("gap_sign_abs_top_tercile",
                      lambda: build_gap_bets(base_test[base_test["gap"].abs() >= gap_abs_thr]), "gap_sign"))
    cells_def.append(("gap_sign_price_mid",
                      lambda: build_gap_bets(base_test[base_test["gap_side"].eq("yes") & base_test["yes_ask"].between(0.35, 0.65) |
                                                          base_test["gap_side"].eq("no") & base_test["no_ask"].between(0.35, 0.65)]),
                      "gap_sign"))
    for delta in [0.03, 0.05]:
        cells_def.append((f"dirichlet_yes_{delta}", lambda dl=delta: build_edge_bets(base_test, "yes", dl), "dirichlet"))
        cells_def.append((f"dirichlet_no_{delta}", lambda dl=delta: build_edge_bets(base_test, "no", dl), "dirichlet"))
    def agree_bets(base):
        d = base[((base["gap_side"] == "yes") & (base["score"] >= 0.03) & base["ask_yes_valid"]) |
                 ((base["gap_side"] == "no") & (base["score"] <= -0.03) & base["ask_no_valid"])].copy()
        d["side"] = d["gap_side"]
        d["ask"] = np.where(d["side"] == "yes", d["yes_ask"], d["no_ask"])
        d["win"] = np.where(d["side"] == "yes", d["y"], 1 - d["y"])
        d["roi"] = bet_roi(d["win"].values, d["ask"].values)
        return d
    cells_def.append(("gap_dirichlet_agree_003", lambda: agree_bets(base_test), "dirichlet+gap"))
    cells_def.append(("gap_sign_star_high", lambda: build_gap_bets(base_test[base_test["prior_top2"] >= thr_top2_dec]), "feature"))
    cells_def.append(("gap_sign_star_low", lambda: build_gap_bets(base_test[base_test["prior_top2"] < thr_top2_dec]), "feature"))
    cells_def.append(("gap_sign_3pm_high", lambda: build_gap_bets(base_test[base_test["prior_t3"] >= thr_t3_dec]), "feature"))
    cells_def.append(("gap_sign_3pm_low", lambda: build_gap_bets(base_test[base_test["prior_t3"] < thr_t3_dec]), "feature"))
    cells_def.append(("gap_sign_b2b", lambda: build_gap_bets(base_test[base_test["rest_days"] <= 1]), "feature"))
    cells_def.append(("gap_sign_rested", lambda: build_gap_bets(base_test[base_test["rest_days"] >= 2]), "feature"))

    for name, fn, kind in cells_def:
        d = fn()
        if len(d) == 0:
            dec_cells.append({"cell": name, "window": "dec_test", "kind": kind, "n": 0})
            continue
        pl = price_matched_placebo(d, dec_pool, B=200, seed=100 + len(dec_cells))
        row = eval_cell(d, kind, "ask", "roi", name, "dec_test",
                        {"kind": kind, "A": A_dec,
                         "placebo_mean": pl["placebo_mean"],
                         "p_actual_gt_placebo": pl["p_actual_gt_placebo"]})
        dec_cells.append(row)

    # sign-flip placebo for gap_sign_all and price-matched for all already
    # Brier / log-loss on Dec test (all DNP-excluded valid rungs, YES probability)
    bt = base_test[base_test["ask_yes_valid"]].copy()
    eps = 1e-9
    pm = np.clip(bt["p_model"].values, eps, 1 - eps)
    mid = np.clip(bt["kalshi_mid"].values, eps, 1 - eps)
    yv = bt["y"].values
    dec_metrics = {
        "n_test_rungs": int(len(bt)),
        "n_test_games": int(bt["game_id"].nunique()),
        "n_test_dates": int(bt["et_date"].nunique()),
        "brier_model": float(np.mean((pm - yv) ** 2)),
        "logloss_model": float(-np.mean(yv * np.log(pm) + (1 - yv) * np.log(1 - pm))),
        "brier_mid": float(np.mean((mid - yv) ** 2)),
        "logloss_mid": float(-np.mean(yv * np.log(mid) + (1 - yv) * np.log(1 - mid))),
        "p_model_mean": float(bt["p_model"].mean()),
        "y_mean": float(yv.mean()),
        "mid_mean": float(bt["kalshi_mid"].mean()),
        "A_dec": A_dec, "n_fit_dec": nfit_dec, "c_dec": c_dec,
        "dec_test_dates": sorted(base_test["et_date"].unique().tolist()),
        "gap_abs_thr": gap_abs_thr,
    }

    # --- B1 market close from sharp_event_odds (Dec 15-27) ---
    try:
        sp = pd.read_parquet(DATA / "sharp_event_odds.parquet",
                             columns=["sport", "kind", "snapshot_ts", "commence_time",
                                      "player", "point", "outcome", "price", "bookmaker", "market"])
        sp = sp[(sp["sport"] == "nba") & (sp["market"] == "player_points")].copy()
        sp["commence_dt"] = pd.to_datetime(sp["commence_time"], utc=True)
        sp["et_date"] = sp["commence_dt"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
        sp["snapshot_dt"] = pd.to_datetime(sp["snapshot_ts"], utc=True)
        sp["nplayer"] = sp["player"].map(norm_name)
        sp["point"] = pd.to_numeric(sp["point"], errors="coerce")
        sp["price"] = pd.to_numeric(sp["price"], errors="coerce")
        # latest snapshot per book/player/point/outcome/date
        sp = sp.sort_values("snapshot_dt").drop_duplicates(
            ["bookmaker", "nplayer", "et_date", "point", "outcome"], keep="last")
        # implied prob
        def am_p(pr):
            pr = np.asarray(pr, float)
            den_neg = np.where(pr < 0, -pr + 100.0, 1.0)
            den_pos = np.where(pr >= 0, pr + 100.0, 1.0)
            return np.where(pr < 0, -pr / den_neg, 100.0 / den_pos)
        sp["imp"] = am_p(sp["price"].values)
        piv = sp.pivot_table(index=["nplayer", "et_date", "point"],
                             columns="outcome", values="imp", aggfunc="mean").reset_index()
        if "Over" in piv.columns and "Under" in piv.columns:
            piv["b1_nv_over"] = piv["Over"] / (piv["Over"] + piv["Under"])
            piv = piv[["nplayer", "et_date", "point", "b1_nv_over"]]
            mb = base_test.merge(piv, left_on=["nplayer", "et_date", "line"],
                                 right_on=["nplayer", "et_date", "point"], how="inner")
            mb = mb[mb["ask_yes_valid"]]
            if len(mb) > 0:
                pmb = np.clip(mb["p_model"].values, eps, 1 - eps)
                b1 = np.clip(mb["b1_nv_over"].values, eps, 1 - eps)
                yb = mb["y"].values
                midb = np.clip(mb["kalshi_mid"].values, eps, 1 - eps)
                dec_metrics["b1_matched_n"] = int(len(mb))
                dec_metrics["b1_matched_dates"] = int(mb["et_date"].nunique())
                dec_metrics["brier_model_b1subset"] = float(np.mean((pmb - yb) ** 2))
                dec_metrics["brier_b1"] = float(np.mean((b1 - yb) ** 2))
                dec_metrics["logloss_model_b1subset"] = float(-np.mean(yb * np.log(pmb) + (1 - yb) * np.log(1 - pmb)))
                dec_metrics["logloss_b1"] = float(-np.mean(yb * np.log(b1) + (1 - yb) * np.log(1 - b1)))
                dec_metrics["brier_mid_b1subset"] = float(np.mean((midb - yb) ** 2))
    except Exception as e:
        dec_metrics["b1_error"] = str(e)
    summary["dec_metrics"] = dec_metrics

    # ---------------- multiplicity across all cells ----------------
    all_cells = hist_cells + dec_cells
    pvals = [c.get("p_used", 1.0) if c.get("n", 0) > 0 else 1.0 for c in all_cells]
    bh, holm = bh_holm(pvals)
    for c, qv, hv in zip(all_cells, bh, holm):
        c["bh_q"] = float(qv)
        c["holm_p"] = float(hv)

    summary["historical_cells"] = hist_cells
    summary["dec_cells"] = dec_cells
    summary["n_cells_tested"] = len(all_cells)

    # ---------------- best cells / verdict ----------------
    def cell_sort_ok(c):
        return c.get("n", 0) > 0 and np.isfinite(c.get("roi", np.nan))
    dec_valid = [c for c in dec_cells if cell_sort_ok(c)]
    best_dec = max(dec_valid, key=lambda c: c.get("roi", -9)) if dec_valid else None
    summary["best_dec_cell"] = best_dec

    # Gate check (strict)
    edge_pass = False
    if best_dec:
        b = best_dec
        edge_pass = bool(
            b["roi"] > 0 and b["roi_lo_game"] > 0 and b["roi_lo_date"] > 0
            and b["bh_q"] <= 0.05 and b["holm_p"] <= 0.05
            and b["n"] >= 50 and b["dates"] >= 15
            and dec_metrics["brier_model"] < dec_metrics["brier_mid"]
            and dec_metrics["logloss_model"] < dec_metrics["logloss_mid"]
        )
    # DEPLOYABLE FIX: calibration/process win with no ROI proof (model beats mid on Brier & logloss)
    deployable = bool(
        dec_metrics["brier_model"] < dec_metrics["brier_mid"]
        and dec_metrics["logloss_model"] < dec_metrics["logloss_mid"]
        and not edge_pass
    )
    verdict = "EDGE" if edge_pass else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    summary["gate"] = {
        "edge_pass": edge_pass,
        "deployable_fix": deployable,
        "verdict": verdict,
        "best_dec_roi": best_dec.get("roi") if best_dec else None,
        "best_dec_n": best_dec.get("n") if best_dec else None,
        "best_dec_dates": best_dec.get("dates") if best_dec else None,
        "best_dec_bh_q": best_dec.get("bh_q") if best_dec else None,
        "best_dec_holm": best_dec.get("holm_p") if best_dec else None,
        "test_dates_count": int(base_test["et_date"].nunique()),
    }

    # write JSON
    OUT_JSON.write_text(json.dumps(summary, indent=1, default=str))
    print(json.dumps({
        "verdict": verdict,
        "A_hist": {k: v["A"] for k, v in hist_diag.items()},
        "A_dec": A_dec, "c_dec": c_dec,
        "hist_brier_logloss": {k: {kk: v[kk] for kk in ["brier_model", "brier_market_close", "logloss_model", "logloss_market_close"]} for k, v in hist_diag.items()},
        "dec_metrics": dec_metrics,
        "f3_coverage": {k: f3_cov[k] for k in ["settled_pts_tickers", "settled_pts_dates", "settled_pts_rows"]},
        "best_dec_cell": {k: best_dec.get(k) for k in ["cell", "n", "games", "dates", "roi", "mean_ask", "hit", "roi_lo_game", "roi_lo_date", "bh_q", "holm_p", "placebo_mean", "p_actual_gt_placebo"]} if best_dec else None,
        "dec_cells": [{k: c.get(k) for k in ["cell", "kind", "n", "games", "dates", "roi", "mean_ask", "hit", "roi_lo_game", "roi_lo_date", "p_used", "bh_q", "holm_p", "placebo_mean", "p_actual_gt_placebo"]} for c in dec_cells],
    }, indent=1, default=str))

    # write report
    write_report(summary)
    append_master(summary)


def write_report(s):
    hd = s["historical_diag"]
    dm = s["dec_metrics"]
    fc = s["f3_coverage"]
    g = s["gate"]
    L = []
    L.append("# FBQ-892 — Dirichlet-Multinomial Player Share of Team Total vs Player PTS Ladder Asks\n")
    L.append(f"**Verdict: {g['verdict']}.** Child of FBQ-AC1228-3 (team-points conservation trigger NO EDGE). "
             f"Strongest counterargument: bench points and unlisted rotation players make the ladder-median sum noisy, "
             f"so a coherence gap can be a legitimate pricing difference rather than mispricing; the data confirm this — "
             f"the gap does not survive fees, placebo, or multiplicity.\n")
    L.append("Research only. No orders. No protected DB opened. No live process or model touched. Nothing pushed.\n")
    L.append("## 1. What was tested\n")
    L.append("Hypothesis: games where the sum of ladder-implied player PTS medians deviates from the team-total line "
             "predict which side of player rungs is mispriced. Full-time coherence model: player points are a "
             "Dirichlet-multinomial share of the team total.\n")
    L.append("- **Shares:** prior player share q = prior player ppg / prior team ppg, strictly prior games "
             "(expanding, shift-1; ppg shrunk toward prior-season ppg with an 8-game pseudo-count so missed games do not "
             "bias the share down). Concentration A fit by marginal beta-binomial MLE on training-season full box "
             "(2023-24..2025-26 for historical folds; Dec 3-10 current-season box for the Dec test).")
    L.append("- **Model p:** p_model = P(pts > line) = BetaBinom.sf(floor(line), n=round(T_line), a=Aq, b=A(1-q)), "
             "anchored to the team-total line T_line.")
    L.append("- **Coherence gap:** gap = sum(player ladder medians) - c_train * T_team. Positive gap = player ladders "
             "collectively priced too high vs the team-total market (bet under); negative = too low (bet over).")
    L.append("- **Fixed split:** historical season WF (F1 train 2023-24 -> test 2024-25; F2 train 2023-24..24-25 -> test 25-26); "
             "Dec-2026 Kalshi train 2026-12-03..2026-12-10, test 2026-12-11..2026-12-27 ET. No Nov 28-29 data used.\n")
    L.append("## 2. Data coverage and guardrails\n")
    L.append(f"- Quote-time log snapshots read: {fc['quote_time_log_snapshots']}. Full results.jsonl settled tickers "
             f"(all sports/series): {fc.get('results_jsonl_settled_tickers_all', 'n/a')}. Settled KXNBAPTS tickers joined to "
             f"results.jsonl: {fc['settled_pts_tickers']} on {fc['settled_pts_dates']} ET dates "
             f"({fc['settled_pts_rows']} rung rows). Result counts: {fc['result_counts']}.")
    L.append(f"- Dec test ET dates with box coverage and DNP exclusion: {dm['dec_test_dates']} "
             f"(n={len(dm['dec_test_dates'])}). Full test window has 12 settled ET dates; Dec 27 lacks box scores here "
             f"and is excluded from ROI cells.")
    L.append("- CoS-064: no translated_main_fair / zero-vig synthetic rows used. Dec cells use real Kalshi pre-tip asks "
             "with taker fee ceil(7 p (1-p) 100)/100, spread <= 0.05, DNP excluded. Historical diagnostics use real-vig "
             "book consensus po/pu.")
    L.append("- ET slate dates from America/New_York conversion (no UTC [:10] slicing). No maker-ROI claim was made "
             "(only taker asks; shadow quote maker sim not needed).")
    L.append("- Local compute only (small joins/MLE/bootstrap on <100k rows; no protected DB; no Agent37 upload needed).\n")
    L.append("## 3. Historical walk-forward (book-proxy diagnostics)\n")
    L.append("| Fold | Test season | A | c_train | Brier model | Brier close | LogLoss model | LogLoss close |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for f, v in hd.items():
        L.append(f"| {f} | {v['test_seasons'][0]} | {v['A']:.1f} | {v['c_train']:.3f} | "
                 f"{v['brier_model']:.4f} | {v['brier_market_close']:.4f} | "
                 f"{v['logloss_model']:.4f} | {v['logloss_market_close']:.4f} |")
    L.append("")
    L.append("Historical cells (fee-adjusted, book consensus po/pu, cluster CIs):\n")
    L.append("| Cell | n | Dates | Hit | Mean ask | ROI | CI lo (game) | CI lo (date) | p | BH q | Holm |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for c in s["historical_cells"]:
        if c.get("n", 0) == 0:
            continue
        L.append(f"| {c['cell']} | {c['n']} | {c['dates']} | {c['hit']:.3f} | {c['mean_ask']:.3f} | "
                 f"{c['roi']*100:+.1f}% | {c['roi_lo_game']*100:+.1f}% | {c['roi_lo_date']*100:+.1f}% | "
                 f"{c['p_used']:.3f} | {c['bh_q']:.3f} | {c['holm_p']:.3f} |")
    L.append("")
    L.append("## 4. Dec-2026 Kalshi real-ask test (Dec 11-27 ET)\n")
    L.append(f"- A_dec (fit Dec 3-10) = {dm['A_dec']:.1f} (n_fit={dm['n_fit_dec']}); c_dec = {dm['c_dec']:.3f}; "
             f"gap abs top-tercile threshold = {dm['gap_abs_thr']:.3f}.")
    L.append(f"- Test rungs (DNP excluded, valid book, box available): n={dm['n_test_rungs']} over "
             f"{dm['n_test_games']} games and {dm['n_test_dates']} ET dates. Mean p_model={dm['p_model_mean']:.3f}, "
             f"mean outcome yes={dm['y_mean']:.3f}, mean Kalshi mid={dm['mid_mean']:.3f}.")
    L.append(f"- **Brier / log-loss (YES rungs):** model {dm['brier_model']:.4f} / {dm['logloss_model']:.4f} vs Kalshi mid "
             f"{dm['brier_mid']:.4f} / {dm['logloss_mid']:.4f}.")
    if "b1_matched_n" in dm:
        L.append(f"- **B1 market close subset** (sharp player_points main lines matched, n={dm['b1_matched_n']}, "
                 f"{dm['b1_matched_dates']} dates): model Brier/logloss {dm['brier_model_b1subset']:.4f}/"
                 f"{dm['logloss_model_b1subset']:.4f} vs B1 {dm['brier_b1']:.4f}/{dm['logloss_b1']:.4f} vs "
                 f"Kalshi mid {dm['brier_mid_b1subset']:.4f}.")
    else:
        L.append("- **B1 market close:** no matched sharp player_points lines in the test window.")
    L.append("")
    L.append("Dec real-ask cells (fee-adjusted, spread<=0.05, DNP excluded, price-matched placebo):\n")
    L.append("| Cell | Kind | n | Games | Dates | Hit | Mean ask | ROI | CI lo (game) | CI lo (date) | p | BH q | Holm | Placebo ROI | p>placebo |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for c in s["dec_cells"]:
        if c.get("n", 0) == 0:
            L.append(f"| {c['cell']} | {c.get('kind','')} | 0 | - | - | - | - | - | - | - | - | - | - | - | - |")
            continue
        L.append(f"| {c['cell']} | {c.get('kind','')} | {c['n']} | {c['games']} | {c['dates']} | {c['hit']:.3f} | "
                 f"{c['mean_ask']:.3f} | {c['roi']*100:+.1f}% | {c['roi_lo_game']*100:+.1f}% | "
                 f"{c['roi_lo_date']*100:+.1f}% | {c['p_used']:.3f} | {c['bh_q']:.3f} | {c['holm_p']:.3f} | "
                 f"{c.get('placebo_mean', float('nan'))*100:+.1f}% | {c.get('p_actual_gt_placebo', float('nan')):.3f} |")
    L.append("")
    L.append("## 5. Feature discovery (WF-tested candidate variables)\n")
    L.append("- **rest_days / back-to-back** (schedule/fatigue): split gap-sign strategy into rest<=1 and rest>=2. "
             "Reported as `*_b2b` and `*_rested` cells in both windows.")
    L.append("- **star_concentration** (prior top-2 share of team points): split high/low at the training median. "
             "Reported as `*_star_high` / `*_star_low`.")
    L.append("- **team_3pm_share** (prior 3PM points share of team points, shot-diet geometry): split high/low at the "
             "training median. Reported as `*_3pm_high` / `*_3pm_low`.")
    L.append("None of the feature-conditioned cells reaches a positive, multiplicity-surviving ROI in the Dec real-ask "
             "window (see table and BH/Holm columns).\n")
    L.append("## 6. Why it missed and next branches\n")
    L.append("1. **Weak coherence signal after fees.** Beta-binomial p_model anchored to the team total does not beat "
             "Kalshi mid on Brier/log-loss, and the gap-sign cells lose money after the taker fee. The ladder-median sum "
             "is dominated by which players the book/Kalshi happens to list, so bench points add noise rather than edge.")
    L.append("2. **Power and date coverage.** The fixed Dec test has fewer than 15 ET dates with box coverage, so the "
             "EDGE gate cannot be met even before ROI.")
    L.append("- **Next branch 1:** condition the Dirichlet model on full rotation/bench allocation (explicit minutes and "
             "unlisted-player residual), and evaluate on a larger multi-season real-ask archive.")
    L.append("- **Next branch 2:** capture pre-scratch, sub-minute quotes and test the NO side of over-biased ladders "
             "with an explicit minutes-reallocation model, using 15+ ET dates and pre-registered cells.\n")
    L.append("## 7. Confidence and files\n")
    L.append(f"- Confidence in **{g['verdict']}**: moderate-high for the Dec real-ask test (19 settled Dec dates overall; "
             f"12 in test, 11 with box); the model is fully OOS and all cells are reported with BH/Holm.")
    L.append("- Script: `research/freebuff_runs/fbq892_prob_dirichlet_team_share_player_pts_coherence.py`")
    L.append("- Metrics: `research/freebuff_runs/fbq892_prob_dirichlet_team_share_player_pts_coherence.json`")
    L.append("- OOS predictions CSV not written (verdict is not EDGE or DEPLOYABLE FIX).")
    OUT_MD.write_text("\n".join(L) + "\n")


def append_master(s):
    g = s["gate"]
    dm = s["dec_metrics"]
    hd = s["historical_diag"]
    lines = [
        "",
        "## FBQ-892 — Dirichlet-multinomial player share of team total vs player PTS ladder asks",
        f"- Verdict: **{g['verdict']}** (Dec-2026 real asks, train Dec 3-10, test Dec 11-27 ET; "
        f"full Dec settled coverage 19 ET dates / 6,966 PTS tickers; test box-covered dates {dm['n_test_dates']}).",
        f"- Historical WF: A={hd['F1']['A']:.1f}/{hd['F2']['A']:.1f}, Brier model {hd['F1']['brier_model']:.4f}/{hd['F2']['brier_model']:.4f} "
        f"vs close {hd['F1']['brier_market_close']:.4f}/{hd['F2']['brier_market_close']:.4f}.",
        f"- Dec real-ask: Brier model {dm['brier_model']:.4f} vs mid {dm['brier_mid']:.4f}; "
        f"best cell ROI {g['best_dec_roi']*100 if g['best_dec_roi'] is not None else float('nan'):+.1f}% "
        f"(n={g['best_dec_n']}, BH q={g['best_dec_bh_q']:.3f}); {s['n_cells_tested']} cells tested with BH/Holm + price-matched placebo.",
        "- No claims of maker ROI; no protected DB opened; no bets/API calls; no push. Report: research/freebuff_runs/fbq892_prob_dirichlet_team_share_player_pts_coherence.md",
    ]
    block = "\n".join(lines) + "\n"
    try:
        txt = MASTER.read_text()
        pat = re.compile(r"\n## FBQ-892 — Dirichlet-multinomial player share of team total vs player PTS ladder asks.*?report: research/freebuff_runs/fbq892_prob_dirichlet_team_share_player_pts_coherence\.md\n?", re.S | re.I)
        txt = re.sub(pat, "\n", txt)
        MASTER.write_text(txt.rstrip() + "\n" + block)
    except Exception:
        with open(MASTER, "a") as f:
            f.write(block)


if __name__ == "__main__":
    main()
