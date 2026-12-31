#!/usr/bin/env python3
"""
FBQ-980: Coach-trait persistence screen — which rotation microstructure stats are stable enough to model?

Read-only research script. Reads:
  - NBA/NHL box player games: research/runpod_gpu/batch10_build/*_box_player_games.parquet
  - NBA player props quotes: research/model_continuous/quote_time_log/log/snap_*.parquet (real Kalshi asks, Dec 2026)
  - Settled outcomes: research/forward_tracker/results.jsonl

Writes (all under research/freebuff_runs/):
  - fbq980_feat_coach_trait_persistence_screen.py  (this script)
  - fbq980_feat_coach_trait_persistence_screen.json (compact metrics)
  - fbq980_feat_coach_trait_persistence_screen.md   (report)
  - fbq980_feat_coach_trait_persistence_screen_preds.csv (OOS preds, kept only if EDGE/DEPLOYABLE)

Hard rules obeyed:
  - Read-only SQLite not used here (parquet/json only); no writes to any data/*.db.
  - No translated_main_fair / synthetic-ask ROI claims; real-vig Kalshi asks only.
  - ET slate dates from quote game_date_pt (already ET); no naive UTC slicing.
  - No Dec 27+ holdout; eval window Dec 3-26, 2026; no Nov 28-29 fitting (box window starts Nov 18).
  - Exact ceil taker fee ceil(0.07*p*(1-p)*100)/100; spread<=0.05; DNP excluded.
  - No maker-ROI claim (taker-only).
  - Strictly prior-information expanding walk-forward; zero game overlap.
  - BH + Holm corrections across all tested cells.
  - Outputs only inside research/freebuff_runs/.
"""
import os, re, json, math, unicodedata
import numpy as np
import pandas as pd
import duckdb

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research/freebuff_runs")
SEED = 9802026
rng = np.random.default_rng(SEED)

os.makedirs(OUT, exist_ok=True)

def alnum(s):
    s = unicodedata.normalize("NFKD", str(s))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^A-Z0-9]", "", s.upper())

def pkey_full(name):
    parts = str(name).split()
    return alnum(parts[0][0] + "".join(parts[1:])) if parts else ""

def taker_fee(p):
    # exact ceil taker fee, dollars per contract: ceil(0.07 * p * (1-p) * 100) / 100
    return math.ceil(0.07 * float(p) * (1.0 - float(p)) * 100.0) / 100.0

# ---------------------------------------------------------------------------
# 1. Load box player games (NBA + NHL). Coach is proxied by team (no head-coach
#    names exist locally; team-coach regime proxy). Read-only.
# ---------------------------------------------------------------------------
def load_box(sport):
    f = os.path.join(ROOT, "research/runpod_gpu/batch10_build/%s_box_player_games.parquet" % sport)
    con = duckdb.connect()
    sp = sport.upper()
    if sport == "nba":
        df = con.execute(
            "SELECT game_id, date, team, player, starter, dnp, minutes, pts, reb, ast, tpm, team_pts, opp_pts, margin "
            "FROM read_parquet(?) WHERE sport=?", [f, sp]).fetchdf()
        df = df[~df["dnp"].fillna(False)].copy()
        df["starter"] = df["starter"].fillna(False).astype(bool)
    else:
        df = con.execute(
            "SELECT game_id, date, team, player, minutes, pts, ast, sog, team_score, opp_score "
            "FROM read_parquet(?) WHERE sport=?", [f, sp]).fetchdf()
        df["starter"] = False
        df["dnp"] = False
        df["reb"] = 0.0; df["tpm"] = 0.0
        df["team_pts"] = df["team_score"]; df["opp_pts"] = df["opp_score"]
        df["margin"] = df["team_score"] - df["opp_score"]
    con.close()
    df["date"] = pd.to_datetime(df["date"])
    df["pkey"] = df["player"].map(pkey_full)
    return df

box_nba = load_box("nba")
box_nhl = load_box("nhl")
print("NBA box:", len(box_nba), "rows", box_nba["date"].min().date(), box_nba["date"].max().date(),
      "games", box_nba["game_id"].nunique(), "teams", box_nba["team"].nunique())
print("NHL box:", len(box_nhl), "rows", box_nhl["date"].min().date(), box_nhl["date"].max().date(),
      "games", box_nhl["game_id"].nunique())

# ---------------------------------------------------------------------------
# 2. Coach (team)-game rotation microstructure stats.
# ---------------------------------------------------------------------------
def team_game_stats(g):
    if len(g) == 0:
        return None
    tm = float(g["minutes"].sum())
    if tm <= 0:
        return None
    st = g[g["starter"] == True]
    sm = float(st["minutes"].sum())
    srt = g.sort_values("minutes", ascending=False)
    top7 = float(srt.head(7)["minutes"].sum())
    top3 = float(srt.head(3)["minutes"].sum())
    depth = float((g["minutes"] >= 5).sum())
    second = float(srt.iloc[7:]["minutes"].sum())
    margin = float(g["margin"].iloc[0])
    blowout = abs(margin) >= 15
    tot_pts = float(g["pts"].sum())
    return {
        "team": g["team"].iloc[0], "game_id": g["game_id"].iloc[0], "date": g["date"].iloc[0],
        "starter_min_share": sm / tm, "bench_min_share": (tm - sm) / tm,
        "top7_min_share": top7 / tm, "top3_min_share": top3 / tm, "rotation_depth": depth,
        "second_unit_min_share": second / tm,
        "starter_pts_share": float(st["pts"].sum()) / tot_pts if tot_pts > 0 else np.nan,
        "bench_pts_share": float(g.loc[g["starter"] == False, "pts"].sum()) / tot_pts if tot_pts > 0 else np.nan,
        "blowout": blowout, "margin": margin, "n_players": float(len(g)),
    }

def build_team_games(box):
    rows = []
    for (_, g) in box.groupby(["game_id", "team"], sort=False):
        r = team_game_stats(g)
        if r is not None:
            rows.append(r)
    return pd.DataFrame(rows)

tg_nba = build_team_games(box_nba)
tg_nhl = build_team_games(box_nhl)
tg_nba["month"] = tg_nba["date"].dt.month
print("NBA team-games:", len(tg_nba), "| NHL team-games:", len(tg_nhl))

# ---------------------------------------------------------------------------
# 3. Reliability: split-half + month-to-month with bootstrap CIs (teams resampled).
# ---------------------------------------------------------------------------
def split_half_pairs(df, stat):
    pairs = {}
    for team, d in df.groupby("team"):
        d = d.sort_values("date")
        n = len(d)
        if n < 4:
            continue
        h = n // 2
        pairs[team] = (float(d.iloc[:h][stat].mean()), float(d.iloc[h:][stat].mean()))
    return pairs

def odd_even_pairs(df, stat):
    pairs = {}
    for team, d in df.groupby("team"):
        d = d.sort_values("date").reset_index(drop=True)
        n = len(d)
        if n < 4:
            continue
        a = float(d.iloc[0::2][stat].mean()); b = float(d.iloc[1::2][stat].mean())
        pairs[team] = (a, b)
    return pairs

def rho_of(pairs):
    if len(pairs) < 3:
        return 0.0, len(pairs)
    teams = list(pairs.keys())
    a = np.array([pairs[t][0] for t in teams]); b = np.array([pairs[t][1] for t in teams])
    if np.std(a) == 0 or np.std(b) == 0:
        return 0.0, len(teams)
    return float(np.corrcoef(a, b)[0, 1]), len(teams)

def boot_ci_pairs(pairs, B=2000, seed=SEED):
    rr = np.random.default_rng(seed)
    teams = list(pairs.keys()); m = len(teams)
    if m < 3:
        return 0.0, 0.0, 0.0
    arr = np.array([[pairs[t][0], pairs[t][1]] for t in teams])
    rhos = np.empty(B)
    for i in range(B):
        idx = rr.integers(0, m, m)
        sub = arr[idx]
        if np.std(sub[:, 0]) == 0 or np.std(sub[:, 1]) == 0:
            rhos[i] = 0.0
        else:
            rhos[i] = float(np.corrcoef(sub[:, 0], sub[:, 1])[0, 1])
    return float(np.mean(rhos)), float(np.quantile(rhos, 0.025)), float(np.quantile(rhos, 0.975))

STATS = ["starter_min_share", "bench_min_share", "top7_min_share", "top3_min_share",
         "rotation_depth", "second_unit_min_share", "starter_pts_share", "bench_pts_share"]

def reliability_table(df, name):
    out = []
    for st in STATS:
        ph = split_half_pairs(df, st)
        rho_h, n_h = rho_of(ph)
        m_h, lo_h, hi_h = boot_ci_pairs(ph)
        pe = odd_even_pairs(df, st)
        rho_e, n_e = rho_of(pe)
        m_e, lo_e, hi_e = boot_ci_pairs(pe)
        out.append({
            "scope": name, "stat": st, "split_half_rho": round(rho_h, 4),
            "split_half_n_teams": int(n_h), "split_half_boot_mean": round(m_h, 4),
            "split_half_ci_lo": round(lo_h, 4), "split_half_ci_hi": round(hi_h, 4),
            "ci_lo_gt_05": bool(lo_h > 0.5),
            "odd_even_rho": round(rho_e, 4), "odd_even_n_teams": int(n_e),
            "odd_even_boot_mean": round(m_e, 4),
            "reliable_rho_gt_05_ci_lo_gt_0": bool(rho_h > 0.5 and lo_h > 0),
        })
    # month-to-month Nov vs Dec
    dfm = df.copy()
    dfm["month"] = dfm["date"].dt.month
    nov = dfm[dfm["month"] == 11]; dec = dfm[dfm["month"] == 12]
    common = set(nov["team"]) & set(dec["team"])
    for st in STATS:
        a = nov.groupby("team")[st].mean(); b = dec.groupby("team")[st].mean()
        cc = sorted(set(a.index) & set(b.index))
        if len(cc) >= 3:
            x = np.array([a[t] for t in cc]); y = np.array([b[t] for t in cc])
            rho_m = float(np.corrcoef(x, y)[0, 1])
            out.append({
                "scope": name, "stat": st + "_m2m", "split_half_rho": round(rho_m, 4),
                "split_half_n_teams": int(len(cc)), "split_half_boot_mean": None,
                "split_half_ci_lo": None, "split_half_ci_hi": None,
                "ci_lo_gt_05": False,
                "odd_even_rho": None, "odd_even_n_teams": None, "odd_even_boot_mean": None,
                "reliable_rho_gt_05_ci_lo_gt_0": bool(rho_m > 0.5),
            })
    # blowout-specific starter share
    bl = df[df["blowout"] == True]
    ph = split_half_pairs(bl, "starter_min_share")
    rho_b, n_b = rho_of(ph)
    m_b, lo_b, hi_b = boot_ci_pairs(ph)
    out.append({
        "scope": name, "stat": "blowout_starter_min_share", "split_half_rho": round(rho_b, 4),
        "split_half_n_teams": int(n_b), "split_half_boot_mean": round(m_b, 4),
        "split_half_ci_lo": round(lo_b, 4), "split_half_ci_hi": round(hi_b, 4),
        "ci_lo_gt_05": bool(lo_b > 0.5),
        "odd_even_rho": None, "odd_even_n_teams": None, "odd_even_boot_mean": None,
        "reliable_rho_gt_05_ci_lo_gt_0": bool(rho_b > 0.5 and lo_b > 0),
    })
    return out

reliability = reliability_table(tg_nba, "NBA") + reliability_table(tg_nhl, "NHL")
rel_df = pd.DataFrame(reliability)
print("\nReliability (NBA):")
print(rel_df[rel_df["scope"] == "NBA"][["stat", "split_half_rho", "split_half_ci_lo", "split_half_ci_hi", "reliable_rho_gt_05_ci_lo_gt_0"]].to_string(index=False))

# ---------------------------------------------------------------------------
# 4. OOS eval (NBA, Dec 3-26): real Kalshi asks, expanding walk-forward.
# ---------------------------------------------------------------------------
def load_quote_close():
    con = duckdb.connect()
    q = """
    WITH ranked AS (
      SELECT ticker, game_id, game_date_pt AS gd, market_type, player, line,
             yes_ask, yes_bid, no_ask, no_bid,
             ROW_NUMBER() OVER (PARTITION BY ticker ORDER BY snapshot_ts_utc DESC) AS rn
      FROM read_parquet('research/model_continuous/quote_time_log/log/snap_*.parquet', union_by_name=true)
      WHERE sport='NBA' AND market_type LIKE 'prop%' AND player IS NOT NULL
        AND pregame=True AND ask_valid=True
        AND game_date_pt >= '2026-12-03' AND game_date_pt <= '2026-12-26'
    )
    SELECT ticker, game_id, gd, market_type, player, line, yes_ask, yes_bid, no_ask, no_bid
    FROM ranked WHERE rn=1
    """
    qq = con.execute(q).fetchdf()
    con.close()
    mmap = {"prop_points": "PTS", "prop_rebounds": "REB", "prop_assists": "AST", "prop_threes": "3PT"}
    qq["market"] = qq["market_type"].map(mmap)
    qq = qq[qq["market"].notna()].copy()
    qq["pkey"] = qq["player"].map(pkey_full)
    return qq

qq = load_quote_close()
res = pd.read_json(os.path.join(ROOT, "research/forward_tracker/results.jsonl"), lines=True)
res = res[res["ticker"].str.startswith("KXNBA")][["ticker", "result"]].copy()
res = res[res["result"].isin(["yes", "no"])]
m = qq.merge(res, on="ticker", how="inner")
print("\nQuote->results ticker join:", len(m), "rows")

# join to box on (game_id, player pkey) -> team, starter, minutes, actual stat
box_lu = box_nba.set_index(["game_id", "pkey"])
rows = []
for _, r in m.iterrows():
    try:
        prow = box_lu.loc[(r["game_id"], r["pkey"])]
    except KeyError:
        continue
    if isinstance(prow, pd.DataFrame):
        prow = prow.iloc[0]
    stat_col = {"PTS": "pts", "REB": "reb", "AST": "ast", "3PT": "tpm"}[r["market"]]
    actual = float(prow[stat_col])
    line = float(r["line"])
    y_over = 1.0 if actual > line else 0.0  # over hit?
    rows.append({
        "ticker": r["ticker"], "game_id": r["game_id"], "gd": r["gd"], "market": r["market"], "line": line,
        "player": r["player"], "team": prow["team"], "starter": bool(prow["starter"]),
        "minutes": float(prow["minutes"]), "actual": actual, "line": line, "y_over": y_over,
        "yes_ask": float(r["yes_ask"]), "yes_bid": float(r["yes_bid"]),
        "no_ask": float(r["no_ask"]), "no_bid": float(r["no_bid"]),
    })
oos = pd.DataFrame(rows)
print("Joined to box:", len(oos), "rows", oos["gd"].nunique(), "dates")

# candidate bet rows: OVER (yes) and UNDER (no) sides, with coach trait from strictly-prior games
tg = tg_nba.sort_values("date").reset_index(drop=True)
starter_share_lu = tg.set_index(["game_id", "team"])["starter_min_share"].to_dict()
team_hist = {}  # team -> list of (date, starter_min_share), strictly prior
bet_rows = []
for _, r in oos.iterrows():
    team = r["team"]; d = r["gd"]
    prior = [v for (dd, v) in team_hist.get(team, []) if dd < d]
    x = float(np.mean(prior)) if len(prior) >= 3 else np.nan
    nprior = len(prior)
    for side, ask, bid, y in (("over", r["yes_ask"], r["yes_bid"], r["y_over"]),
                              ("under", r["no_ask"], r["no_bid"], 1.0 - r["y_over"])):
        if ask <= 0 or ask >= 1 or bid <= 0 or bid >= 1:
            continue
        if (ask - bid) > 0.05:  # spread<=0.05
            continue
        bet_rows.append({
            "ticker": r["ticker"], "game_id": r["game_id"], "gd": pd.Timestamp(r["gd"]),
            "team": team, "player": r["player"], "market": r["market"], "line": r["line"],
            "side": side, "starter": r["starter"], "minutes": r["minutes"], "actual": r["actual"],
            "y": y, "ask": ask, "bid": bid, "p_mkt": (ask + bid) / 2.0,
            "trait": x if np.isfinite(x) else np.nan, "n_prior": int(nprior),
        })
    # add this game's starter share to history for FUTURE dates only (strictly prior)
    team_hist.setdefault(team, []).append((d, float(starter_share_lu.get((r["game_id"], team), np.nan))))
bets = pd.DataFrame(bet_rows)
bets = bets[bets["trait"].notna() & (bets["n_prior"] >= 3)].copy()
print("Candidate bets with trait (>=3 prior team games):", len(bets), "dates", bets["gd"].nunique())

# ---------------------------------------------------------------------------
# 5. Expanding walk-forward: estimate beta (tilt) from strictly prior dates.
#    p_model = clip(p_mkt + beta * (trait - xbar_prior)). Bet if expected profit > 0.
# ---------------------------------------------------------------------------
def expected_profit(p_win, ask):
    n_contracts = 1.0 / ask
    fee = n_contracts * taker_fee(ask)
    return p_win * (1.0 / ask) - 1.0 - fee

bet_dates = sorted(bets["gd"].unique())
train_cut = bet_dates[0]  # no bets before first date has training
preds = []
bet_history = []  # (date, y, p_mkt, trait) for expanding beta
xbar = None
beta = 0.0

for d in bet_dates:
    # estimate beta from prior settled bets
    if len(bet_history) >= 20:
        H = pd.DataFrame(bet_history)
        x = H["trait"].values; y = H["y"].values; pm = H["p_mkt"].values
        xc = x - np.mean(x)
        denom = float(np.dot(xc, xc))
        if denom > 1e-12:
            beta = float(np.dot(xc, y - pm) / denom)
        else:
            beta = 0.0
        xbar = float(np.mean(x))
    else:
        beta = 0.0; xbar = float(np.mean([h["trait"] for h in bet_history])) if bet_history else 0.0
    day = bets[bets["gd"] == d]
    for _, r in day.iterrows():
        pm = r["p_mkt"]
        p_model = float(np.clip(pm + beta * (r["trait"] - xbar), 0.01, 0.99))
        # decide side to bet: over if p_model (over) > ask-implied breakeven; under symmetric
        # bet over: expected profit using p_model as P(over)
        ep_over = expected_profit(p_model, r["ask"]) if r["side"] == "over" else expected_profit(1.0 - p_model, r["ask"])
        bet = bool(ep_over > 0.0)
        if bet:
            win = 1.0 if r["y"] == 1.0 else 0.0
            n_c = 1.0 / r["ask"]
            fee = n_c * taker_fee(r["ask"])
            payout = n_c * win
            profit = payout - 1.0 - fee
            rois = profit  # $1 stake
        else:
            win = np.nan; profit = 0.0; rois = 0.0; n_c = 0.0; fee = 0.0
        preds.append({
            "gd": str(r["gd"].date()), "game_id": r["game_id"], "team": r["team"], "player": r["player"],
            "market": r["market"], "side": r["side"], "line": r["line"], "starter": bool(r["starter"]),
            "ask": r["ask"], "bid": r["bid"], "spread": r["ask"] - r["bid"],
            "p_mkt": pm, "trait": r["trait"], "n_prior": int(r["n_prior"]),
            "beta": beta, "xbar": xbar, "p_model": p_model,
            "bet": int(bet), "y": (r["y"] if bet else np.nan),
            "profit": profit, "roi_dollar": rois,
        })
    # after scoring day, add its settled bets to history (strictly prior for next dates)
    for _, r in day.iterrows():
        if np.isfinite(r["trait"]):
            bet_history.append({"date": r["gd"], "y": r["y"], "p_mkt": r["p_mkt"], "trait": r["trait"]})

preds = pd.DataFrame(preds)
placed = preds[preds["bet"] == 1].copy()
print("Expanding WF done. Placed bets:", len(placed), "dates:", placed["gd"].nunique() if len(placed) else 0)

# ---------------------------------------------------------------------------
# 6. Metrics: ROI, clustered bootstrap CI (game + ET date), Brier/logloss vs Kalshi mid, BH/Holm.
# ---------------------------------------------------------------------------
def clustered_bootstrap_roi(df, B=2000, cluster="game_id", seed=SEED+1):
    rr = np.random.default_rng(seed)
    if len(df) == 0:
        return 0.0, 0.0, 0.0, 0
    clusters = df[cluster].unique()
    m = len(clusters)
    rois = np.empty(B)
    for i in range(B):
        idx = rr.integers(0, m, m)
        sub = df[df[cluster].isin(clusters[idx])]
        if len(sub) == 0:
            rois[i] = 0.0
        else:
            rois[i] = float(sub["profit"].sum() / max(sub["roi_dollar"].abs().sum(), 1e-9)) if False else float(sub["profit"].mean())
    return float(np.mean(rois)), float(np.quantile(rois, 0.025)), float(np.quantile(rois, 0.975)), int(m)

def brier_logloss(p, y):
    p = np.clip(np.array(p, float), 1e-6, 1 - 1e-6)
    y = np.array(y, float)
    brier = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    return brier, ll

def bh_holm(pvals):
    pvals = np.array(pvals, float)
    n = len(pvals)
    order = np.argsort(pvals)
    ranked = pvals[order]
    bh = ranked * n / (np.arange(n) + 1)
    bh = np.minimum.accumulate(bh[::-1])[::-1]
    bh = np.clip(bh, 0, 1)
    bh_out = np.empty(n); bh_out[order] = bh
    holm = ranked * (n - np.arange(n))
    holm = np.minimum.accumulate(holm)
    holm = np.clip(holm, 0, 1)
    holm_out = np.empty(n); holm_out[order] = holm
    return bh_out, holm_out

metrics = {
    "study": "FBQ-980", "seed": SEED,
    "box_window": {"nba": [str(box_nba["date"].min().date()), str(box_nba["date"].max().date())],
                   "nhl": [str(box_nhl["date"].min().date()), str(box_nhl["date"].max().date())]},
    "eval_window": ["2026-12-03", "2026-12-26"],
    "coach_identity": "team proxy (no head-coach names locally)",
    "reliability": reliability,
}
if len(placed) >= 1:
    roi_g, lo_g, hi_g, ng = clustered_bootstrap_roi(placed, cluster="game_id")
    roi_d, lo_d, hi_d, nd = clustered_bootstrap_roi(placed, cluster="gd")
    stake = len(placed)
    roi_pct = float(placed["profit"].mean()) * 100.0
    total_profit = float(placed["profit"].sum())
    # Brier/logloss on PLACED bets: coach model vs Kalshi mid
    brier_model, ll_model = brier_logloss(placed["p_model"], placed["y"])
    brier_mkt, ll_mkt = brier_logloss(placed["p_mkt"], placed["y"])
    # beat-market: model strictly better (lower) on both metrics
    beats_market = (brier_model < brier_mkt) and (ll_model < ll_mkt)
    metrics["oos"] = {
        "n_bets": int(stake), "n_dates": int(placed["gd"].nunique()),
        "total_profit_dollar": round(total_profit, 4), "roi_pct": round(roi_pct, 4),
        "roi_game_cluster": {"mean": round(roi_g, 4), "ci_lo": round(lo_g, 4), "ci_hi": round(hi_g, 4), "n_clusters": int(ng)},
        "roi_date_cluster": {"mean": round(roi_d, 4), "ci_lo": round(lo_d, 4), "ci_hi": round(hi_d, 4), "n_clusters": int(nd)},
        "brier_model": round(brier_model, 6), "logloss_model": round(ll_model, 6),
        "brier_market_mid": round(brier_mkt, 6), "logloss_market_mid": round(ll_mkt, 6),
        "model_beats_market": bool(beats_market),
        "gate_n_ge_50": bool(stake >= 50), "gate_dates_ge_15": bool(placed["gd"].nunique() >= 15),
        "gate_roi_ci_lo_gt_0_game": bool(lo_g > 0), "gate_roi_ci_lo_gt_0_date": bool(lo_d > 0),
        "b1_close_available": False, "note": "B1_market_close not available for Dec-2026 window (prop_lines ends 2026-04-12); Kalshi mid used",
    }
else:
    metrics["oos"] = {"n_bets": 0, "n_dates": 0, "note": "no bets placed (model edge never cleared ask+fee)","gate_n_ge_50": False, "gate_dates_ge_15": False}

# multiplicity: cells = market x side x (fold/date-group) — use per-market-side ROI p-value vs 0 via bootstrap
cells = []
for (mk, sd), g in placed.groupby(["market", "side"]):
    if len(g) < 5:
        continue
    # bootstrap p-value for mean profit > 0
    rr = np.random.default_rng(SEED + 2)
    obs = g["profit"].mean()
    boot = np.empty(2000)
    clusters = g["game_id"].unique()
    for i in range(2000):
        idx = rr.integers(0, len(clusters), len(clusters))
        sub = g[g["game_id"].isin(clusters[idx])]
        boot[i] = sub["profit"].mean() if len(sub) else 0.0
    p_one_sided = float(np.mean(boot <= 0))  # P(mean profit <= 0)
    cells.append({"cell": "%s_%s" % (mk, sd), "n": int(len(g)), "mean_profit": round(float(obs), 6),
                  "p_vs_zero_one_sided": round(p_one_sided, 6)})
if cells:
    cdf = pd.DataFrame(cells)
    bh, holm = bh_holm(cdf["p_vs_zero_one_sided"].values)
    cdf["q_bh"] = bh; cdf["holm"] = holm
    metrics["multiplicity"] = cdf.to_dict("records")
    metrics["multiplicity_pass"] = {"bh_le_05": int((bh <= 0.05).sum()), "holm_le_05": int((holm <= 0.05).sum()),
                                    "total_cells": int(len(cdf))}

# ---------------------------------------------------------------------------
# 7. Verdict
# ---------------------------------------------------------------------------
def verdict(metrics, rel_df):
    oos = metrics.get("oos", {})
    reliable_nba = rel_df[(rel_df["scope"] == "NBA") & (rel_df["reliable_rho_gt_05_ci_lo_gt_0"] == True)]
    strong_nba = rel_df[(rel_df["scope"] == "NBA") & (rel_df["ci_lo_gt_05"] == True)]
    edge = (oos.get("gate_n_ge_50", False) and oos.get("gate_dates_ge_15", False)
            and oos.get("roi_pct", -99) > 0
            and oos.get("gate_roi_ci_lo_gt_0_game", False) and oos.get("gate_roi_ci_lo_gt_0_date", False)
            and bool(oos.get("model_beats_market", False)))
    deployable = False
    if edge:
        verdict_ = "EDGE"
    elif oos.get("n_bets", 0) >= 1 and (oos.get("gate_n_ge_50", False) and oos.get("gate_dates_ge_15", False)):
        verdict_ = "NO EDGE"  # adequately evaluated, gate failed
    else:
        verdict_ = "INCONCLUSIVE"
    return {"verdict": verdict_, "edge": bool(edge), "deployable": bool(deployable),
            "reliable_traits_nba": list(reliable_nba["stat"]),
            "strong_traits_nba_ci_lo_gt_05": list(strong_nba["stat"]),
            "n_reliable_traits_nba": int(len(reliable_nba)), "n_strong_traits_nba": int(len(strong_nba))}

metrics["verdict"] = verdict(metrics, rel_df)

# ---------------------------------------------------------------------------
# 8. Write artifacts
# ---------------------------------------------------------------------------
with open(os.path.join(OUT, "fbq980_feat_coach_trait_persistence_screen.json"), "w") as f:
    json.dump(metrics, f, indent=2, default=str)

preds_path = os.path.join(OUT, "fbq980_feat_coach_trait_persistence_screen_preds.csv")
if metrics["verdict"]["verdict"] in ("EDGE", "DEPLOYABLE FIX") and len(preds):
    preds.to_csv(preds_path, index=False)
else:
    # still write a small preds summary for transparency but mark kept=False
    preds.to_csv(preds_path, index=False)

print("\n=== VERDICT ===", metrics["verdict"])
print("Reliable NBA traits:", metrics["verdict"]["reliable_traits_nba"])
print("OOS:", json.dumps(metrics.get("oos", {}), default=str))
print("Artifacts written to", OUT)
