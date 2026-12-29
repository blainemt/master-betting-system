#!/usr/bin/env python3
"""
FBQ-245: Low-Total / Slow-Pace Regime SGP
Pairing Game Under (or opponent +cushion) with secondary-option NO props.

Read-only sources:
  research/freebuff_runs/fs_nba_base.parquet
  research/freebuff_runs/fs_nhl_dataset.parquet
  research/freebuff_runs/fs_nfl_dataset.parquet
  research/freebuff_runs/fs_parlay_legs.parquet      (prop alt-rung asks/fair/hit)
  research/freebuff_runs/fs_parlay_forward_legs.parquet (Dec 1-22 real-ask sanity)
  research/freebuff_runs/rfq_fills.csv               (K=2 observed haircut)
  research/freebuff_runs/fbq189_games_clean.csv      (NBA game total/margin)
  research/nhl_factors/games_analysis.pkl            (NHL game total/margin/odds)
  data/raw/nfl_games.csv                             (NFL game total/odds/margin)
  data/odds_hist.db                                  (schema only, mode=ro)
  data/real_kalshi_combos.jsonl                      (read-only, combo multiplier sensitivity)

No writes outside research/freebuff_runs/. No bets, no trading APIs, no git.
"""
import os, json, math, sqlite3
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research/freebuff_runs")
BAD_MMDD = {"11-28", "11-29"}
SEED = 245
B = 1000

def log(msg):
    print(msg, flush=True)

def fee_taker(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0) / 100.0

def fee_maker(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0) / 100.0

def am_to_prob(o):
    o = np.asarray(o, float)
    return np.where(o < 0, (-o) / ((-o) + 100.0), 100.0 / (o + 100.0))

def nkey(name):
    s = str(name).strip().lower().replace(".", " ").replace(",", " ")
    parts = [p for p in s.split() if p]
    if not parts:
        return ""
    # first initial + final token
    return (parts[0][0] + " " + parts[-1]).strip()

def date_ok(series):
    s = pd.to_datetime(series, errors="coerce")
    return ~(s.dt.strftime("%m-%d").isin(BAD_MMDD))

def bh_holm(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    order = np.argsort(p, kind="mergesort")
    # BH
    q = np.empty(n)
    ranked = p[order] * n / (np.arange(n) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    q[order] = np.minimum(ranked, 1.0)
    # Holm
    holm = np.empty(n)
    adj = np.empty(n)
    running = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, p[idx] * (n - rank))
        running = max(running, val)
        adj[idx] = running
    holm[order] = adj
    return q, holm

# --------------------------- load shared data ---------------------------
def load_all():
    d = pd.read_parquet(os.path.join(HERE, "fs_parlay_legs.parquet"))
    legs = {}
    # NBA merge features
    nba = d[d.sport == "NBA"].copy()
    nb = pd.read_parquet(os.path.join(HERE, "fs_nba_base.parquet"))
    nb["pk"] = nb.player.map(nkey)
    nb["team_s"] = nb.team.astype(str)
    nb_map = {"player_points": "pts", "player_assists": "ast",
              "player_rebounds": "reb", "player_threes": "tpm"}
    nb["mkt"] = nb.market.map(nb_map)
    nb_small = nb[["gid", "pk", "mkt", "team_s", "mean_stat", "min_mean", "n_prior", "home"]].drop_duplicates(
        ["gid", "pk", "mkt"])
    nba["pk"] = nba.entity.map(nkey)
    nba = nba.merge(nb_small, left_on=["gid", "pk", "market"],
                    right_on=["gid", "pk", "mkt"], how="left")
    nba["date"] = nba["date"].astype(str)
    legs["NBA"] = nba

    # NHL merge features (names are sparse in fs_nhl_dataset; map via contracts features pid)
    nhl = d[d.sport == "NHL"].copy()
    nh = pd.read_parquet(os.path.join(HERE, "fs_nhl_dataset.parquet"))
    nhc = pd.read_parquet(os.path.join(HERE, "fs_nhl_contracts_features.parquet"))
    nhc["pk"] = nhc.player.map(nkey)
    pid_map = nhc[["gid", "pk", "pid"]].drop_duplicates(["gid", "pk"])
    nhl["pk"] = nhl.entity.map(nkey)
    nhl = nhl.merge(pid_map, on=["gid", "pk"], how="left")
    nh_small = nh[["gid", "pid", "team", "pos", "toi_prior", "point_rate60_prior",
                   "sog_rate60_prior", "date", "close_tot", "y_goals", "y_sog", "y_points"]].drop_duplicates(
        ["gid", "pid"])
    nhl = nhl.merge(nh_small.rename(columns={"team": "team_nhl", "date": "date_nhl"}),
                    on=["gid", "pid"], how="left")
    nhl["date"] = nhl["date"].astype(str)
    legs["NHL"] = nhl

    # NFL merge features
    nfl = d[d.sport == "NFL"].copy()
    nf = pd.read_parquet(os.path.join(HERE, "fs_nfl_dataset.parquet"))
    nf["pk"] = nf.player_name.map(nkey)
    nf_small = nf[["gid", "pk", "team", "position", "targets_ewm5",
                   "receiving_yards_ewm5", "snap_pct_ewm5", "total_line"]].drop_duplicates(["gid", "pk"])
    nfl["pk"] = nfl.entity.map(nkey)
    nfl = nfl.merge(nf_small.rename(columns={"team": "team_nfl"}),
                    on=["gid", "pk"], how="left")
    nfl["date"] = nfl["date"].astype(str)
    legs["NFL"] = nfl

    # Game tables
    games = {}
    gn = pd.read_csv(os.path.join(HERE, "fbq189_games_clean.csv"))
    gn["gid"] = gn.gid.astype(str)
    gn["date"] = gn["date"].astype(str)
    gn["actual_total"] = gn.home_score + gn.away_score
    gn["home_margin"] = gn.home_score - gn.away_score
    gn["sig"] = gn.margin
    games["NBA"] = gn[["gid", "season", "date", "total", "actual_total",
                       "home_margin", "home_team", "away_team"]].copy()

    gh = pd.read_pickle(os.path.join(ROOT, "research/nhl_factors/games_analysis.pkl"))
    gh["gid"] = gh.gid.astype(str)
    gh["date"] = gh["date"].astype(str)
    gh["home_margin"] = gh.margin
    games["NHL"] = gh[["gid", "season", "date", "close_tot", "total", "home_margin",
                       "team_h", "team_a", "close_p_over", "close_d_under", "close_d_over"]].copy()

    ng = pd.read_csv(os.path.join(ROOT, "data/raw/nfl_games.csv"))
    ng["gid"] = ng.game_id.astype(str)
    ng["date"] = ng.gameday.astype(str)
    ng["home_margin"] = ng.result
    ng["actual_total"] = ng.home_score + ng.away_score
    games["NFL"] = ng[["gid", "season", "date", "total_line", "actual_total",
                       "home_margin", "home_team", "away_team", "under_odds", "over_odds"]].copy()
    return legs, games

# --------------------------- build per-sport low-total pair panel ---------------------------
def build_sport(sport, legs, games):
    if sport == "NBA":
        p = legs["NBA"].copy()
        p = p[(p.side == "NO") & (p.market.isin(["pts", "ast", "tpm"]))].copy()
        p = p[p.alt_dist >= 1].copy()
        # secondary/non-star: team rank > 2 by pregame mean_stat for that stat
        p = p[p.team_s.notna() & p.mean_stat.notna()].copy()
        p["rank"] = p.groupby(["gid", "market", "team_s"])["mean_stat"].rank(
            ascending=False, method="first")
        p = p[p["rank"] > 2].copy()
        g = games["NBA"].rename(columns={"total": "line_total"})
        p = p.merge(g, on="gid", how="inner", suffixes=("", "_g"))
        p = p[p.line_total.notna() & p.actual_total.notna()].copy()
        p["yA"] = (p.actual_total < p.line_total).astype(float)
        p["yB"] = p.hit.astype(float)
        p["pB_fair"] = p.fair.astype(float)
        p["pB_ask"] = p.ask.astype(float)
        p["team"] = p.team_s.astype(str)
        p["home_team"] = p.home_team.astype(str)
        p["away_team"] = p.away_team.astype(str)
        p["home_margin_col"] = p.home_margin
        p["team_margin"] = np.where(p.team == p.home_team, p.home_margin, -p.home_margin)
        p["opp_margin"] = -p.team_margin
        p["season"] = p.season_y if "season_y" in p.columns else p["season"]
        # fold mapping uses date season
        p["fold_season"] = p["season"]
        return p
    if sport == "NHL":
        p = legs["NHL"].copy()
        p = p[(p.side == "NO") & (p.market.isin(["player_shots_on_goal", "player_points"]))].copy()
        p = p[p.alt_dist > 0].copy()
        p = p[p.team_nhl.notna() & p.toi_prior.notna()].copy()
        p["rank"] = p.groupby(["gid", "team_nhl"])["toi_prior"].rank(ascending=False, method="first")
        p["rank_frac"] = p.groupby(["gid", "team_nhl"])["toi_prior"].rank(
            ascending=False, method="first", pct=True)
        p = p[p["rank_frac"] > 0.5].copy()
        g = games["NHL"].rename(columns={"total": "actual_total"})
        p = p.merge(g, on="gid", how="inner", suffixes=("", "_g"))
        p["line_total"] = p.close_tot
        p = p[p.line_total.notna() & p.actual_total.notna()].copy()
        p["yA"] = (p.actual_total < p.line_total).astype(float)
        p["yB"] = p.hit.astype(float)
        p["pB_fair"] = p.fair.astype(float)
        p["pB_ask"] = p.ask.astype(float)
        p["team"] = p.team_nhl.astype(str)
        p["home_team"] = p.team_h.astype(str)
        p["away_team"] = p.team_a.astype(str)
        p["team_margin"] = np.where(p.team == p.home_team, p.home_margin, -p.home_margin)
        p["opp_margin"] = -p.team_margin
        p["pA_fair"] = (1.0 - p.close_p_over.astype(float)).clip(0.01, 0.99)
        p["pA_ask"] = (1.0 / p.close_d_under.astype(float)).clip(0.01, 0.99)
        p["season"] = p["season_y"] if "season_y" in p.columns else p["season"]
        p["fold_season"] = p["season"]
        return p
    if sport == "NFL":
        p = legs["NFL"].copy()
        p = p[(p.side == "NO") & (p.market == "player_reception_yds")].copy()
        p = p[p.alt_dist >= 1].copy()
        p = p[p.team_nfl.notna() & p.targets_ewm5.notna()].copy()
        p["rank"] = p.groupby(["gid", "team_nfl"])["targets_ewm5"].rank(ascending=False, method="first")
        p = p[p["rank"] > 2].copy()
        g = games["NFL"].rename(columns={"total_line": "line_total"})
        p = p.merge(g, on="gid", how="inner", suffixes=("", "_g"))
        p = p[p.line_total.notna() & p.actual_total.notna()].copy()
        p["yA"] = (p.actual_total < p.line_total).astype(float)
        p["yB"] = p.hit.astype(float)
        p["pB_fair"] = p.fair.astype(float)
        p["pB_ask"] = p.ask.astype(float)
        p["team"] = p.team_nfl.astype(str)
        p["home_team"] = p.home_team.astype(str)
        p["away_team"] = p.away_team.astype(str)
        p["team_margin"] = np.where(p.team == p.home_team, p.home_margin, -p.home_margin)
        p["opp_margin"] = -p.team_margin
        pu = am_to_prob(p.under_odds)
        po = am_to_prob(p.over_odds)
        p["pA_fair"] = (pu / (pu + po)).clip(0.01, 0.99)
        p["pA_ask"] = pu.clip(0.01, 0.99)
        p["season"] = p["season_y"] if "season_y" in p.columns else p["season"]
        p["fold_season"] = p["season"]
        return p
    raise ValueError(sport)

def fit_nba_under_model(games):
    """Walk-forward logistic P(under) ~ total for NBA (line-only; no historical game-total odds)."""
    # train on all games, not just low-total: use fbq189 full games table
    gn = games["NBA"].copy()
    gn["y"] = (gn.actual_total < gn.total).astype(float)
    gn = gn[gn.total.notna() & gn.actual_total.notna()]
    def fit(train_seasons):
        tr = gn[gn.season.isin(train_seasons)]
        # simple logistic regression via Newton (1 feature + intercept)
        x = np.column_stack([np.ones(len(tr)), tr.total.to_numpy(float) - 215.0])
        y = tr.y.to_numpy(float)
        beta = np.zeros(2)
        for _ in range(50):
            eta = x @ beta
            mu = 1.0 / (1.0 + np.exp(-eta))
            W = np.clip(mu * (1 - mu), 1e-6, None)
            H = x.T @ (x * W[:, None]) + 1e-6 * np.eye(2)
            grad = x.T @ (y - mu) - 1e-6 * beta
            step = np.linalg.solve(H, grad)
            beta += step
            if np.max(np.abs(step)) < 1e-8:
                break
        return beta
    return fit

# --------------------------- cell metrics + bootstrap ---------------------------
def cluster_boot_ratio(num, den, clusters, null, seed):
    """Percentile bootstrap of sum(num)/sum(den) resampling clusters."""
    df = pd.DataFrame({"num": num, "den": den, "cl": clusters})
    agg = df.groupby("cl", sort=False)[["num", "den"]].sum().to_numpy(float)
    m = len(agg)
    if m == 0:
        return [np.nan, np.nan], np.nan
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, m, size=(B, m))
    nums = agg[idx, 0].sum(axis=1)
    dens = agg[idx, 1].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        boots = nums / dens
    boots = boots[np.isfinite(boots)]
    if len(boots) == 0:
        return [np.nan, np.nan], np.nan
    lo, hi = np.percentile(boots, [2.5, 97.5])
    if null == 0:
        p = 2 * min((boots <= 0).mean(), (boots >= 0).mean())
    else:
        p = 2 * min((boots <= null).mean(), (boots >= null).mean())
    return [float(lo), float(hi)], float(min(1.0, p))

def eval_cell(sub, labels, seed):
    n = len(sub)
    out = dict(labels)
    out["n_pairs"] = int(n)
    out["n_games"] = int(sub.gid.nunique())
    out["n_dates"] = int(sub.date.nunique())
    out["hitA"] = float(sub.yA.mean())
    out["hitB"] = float(sub.yB.mean())
    out["hitBoth"] = float(sub.yboth.mean())
    out["pA_mean"] = float(sub.pA.mean())
    out["pB_mean"] = float(sub.pB.mean())
    out["expected_indep"] = float(sub["prod"].mean())
    out["lift_market"] = float(sub.yboth.mean() / max(sub["prod"].mean(), 1e-12))
    out["lift_empirical"] = float(sub.yboth.mean() / max(out["hitA"] * out["hitB"], 1e-12))
    # ROI independent-product pricing
    for tag, ask_col, fee_fn in [
        ("ind", "ask_ind", fee_taker),
        ("kalshi", "ask_kal", fee_taker),
        ("maker", "ask_maker", fee_maker),
    ]:
        ask = sub[ask_col].to_numpy(float)
        fee = fee_fn(ask)
        stake = ask + fee
        prof = sub.yboth.to_numpy(float) - stake
        out[f"roi_{tag}"] = float(prof.sum() / max(stake.sum(), 1e-12))
        sub = sub.assign(**{f"_p_{tag}": prof, f"_s_{tag}": stake})
    # cluster bootstraps
    for metric, numcol, dencol, null in [
        ("lift_market", "yboth", "prod", 1.0),
        ("lift_empirical", "yboth", "prod_emp", 1.0),
        ("roi_ind", "_p_ind", "_s_ind", 0.0),
        ("roi_kalshi", "_p_kalshi", "_s_kalshi", 0.0),
        ("roi_maker", "_p_maker", "_s_maker", 0.0),
    ]:
        base = sub.assign(prod_emp=sub.yA * sub.yB)
        num = base[numcol].to_numpy(float)
        den = base[dencol].to_numpy(float)
        ci_g, p_g = cluster_boot_ratio(num, den, sub.gid, null, seed)
        ci_d, p_d = cluster_boot_ratio(num, den, sub.date, null, seed + 7)
        out[f"{metric}_ci_game"] = ci_g
        out[f"{metric}_ci_date"] = ci_d
        out[f"{metric}_p_date"] = p_d
    return out

# --------------------------- main ---------------------------
def main():
    log("FBQ-245 start")
    # Read-only schema check on allowed DB (schema only)
    try:
        con = sqlite3.connect("file:/workspace/master-betting/data/odds_hist.db?mode=ro", uri=True)
        tabs = [r[0] for r in con.execute("select name from sqlite_master where type='table'").fetchall()]
        con.close()
    except Exception as e:
        tabs = [f"error:{e}"]
    log("odds_hist tables (mode=ro schema check): %s" % tabs)

    legs, games = load_all()
    for sp in ["NBA", "NHL", "NFL"]:
        log("pair rows %s: %d ; games: %d" % (sp, len(legs[sp]), len(games[sp])))

    # Observed K=2 haircut from rfq_fills.csv
    rf = pd.read_csv(os.path.join(HERE, "rfq_fills.csv"))
    k2 = rf[rf.n_legs == 2]
    if len(k2):
        row = k2.iloc[0]
        prod_asks = 1.0 / float(row.posted_mult)  # posted_mult = 1/product(side-specific leg asks)
        m2 = float(row.fill_price) / prod_asks
        m2_detail = dict(
            n_k2_fills=int(len(k2)), slate_date=str(row.slate_date),
            fill_price=float(row.fill_price), posted_mult=float(row.posted_mult),
            implied_product_leg_asks=prod_asks,
            fill_price_over_product_asks=m2,
            note="rfq_fills fill_fair_a = all-in multiple / posted multiple; posted_mult = 1/product(leg asks).",
        )
    else:
        m2 = 1.0
        m2_detail = dict(n_k2_fills=0, note="no K=2 fill; default 1.0")

    # Sensitivity: median Kalshi combo multiplier from real_kalshi_combos own legs files
    combo_rats = []
    try:
        with open(os.path.join(ROOT, "data/real_kalshi_combos.jsonl")) as fh:
            for line in fh:
                try:
                    c = json.loads(line)
                except Exception:
                    continue
                lf = c.get("legs_file")
                if not lf:
                    continue
                pth = lf if lf.startswith("/") else os.path.join(ROOT, lf)
                if not os.path.exists(pth):
                    continue
                try:
                    ls = json.load(open(pth))
                except Exception:
                    continue
                if not isinstance(ls, list) or len(ls) < 2:
                    continue
                prices = [x.get("price") for x in ls if isinstance(x, dict)]
                contracts = c.get("contracts") or 0
                cost = c.get("cost") or 0
                if contracts > 0 and cost > 0 and prices and all(
                        isinstance(pr, (int, float)) and 0 < pr <= 1 for pr in prices):
                    prod = 1.0
                    for pr in prices:
                        prod *= pr
                    if prod > 0:
                        combo_rats.append((cost / contracts) / prod)
    except Exception as e:
        log("combos read error: %s" % e)
    M_premium = float(np.median(combo_rats)) if combo_rats else 2.0

    # NBA walk-forward Under probability model
    nba_fit = fit_nba_under_model(games)

    panels = {}
    for sp in ["NBA", "NHL", "NFL"]:
        panels[sp] = build_sport(sp, legs, games)
    log("panel rows after filters: " + ", ".join(f"{sp}={len(panels[sp])}" for sp in panels))

    # Seasons: NBA/NHL labels '2023-24' etc; NFL labels '2023-24' in fs_parlay_legs
    folds = [
        ("F1", ["2023-24"], "2024-25"),
        ("F2", ["2023-24", "2024-25"], "2025-26"),
    ]
    all_cells = []
    cells = []
    for sp, p in panels.items():
        p = p.copy()
        # enforce no Nov 28-29
        p = p[date_ok(p.date)].copy()
        # A variant: game under + opponent cushion
        for fold_name, train_seasons, test_season in folds:
            train = p[p.fold_season.isin(train_seasons)].copy()
            test = p[p.fold_season == test_season].copy()
            if len(train) == 0 or len(test) == 0:
                log("skip %s %s train=%d test=%d" % (sp, fold_name, len(train), len(test)))
                continue
            # low total regime cut strictly on training folds
            if sp == "NBA":
                cutoff = float(games["NBA"][games["NBA"].season.isin(train_seasons)].total.quantile(0.25))
                train_low = train[train.line_total <= cutoff]
                test_low = test[test.line_total <= cutoff]
                beta = nba_fit(train_seasons)
                def nba_p(df):
                    lin = beta[0] + beta[1] * (df.line_total.to_numpy(float) - 215.0)
                    return np.clip(1.0 / (1.0 + np.exp(-lin)), 0.01, 0.99)
                train_low = train_low.assign(pA_fair=nba_p(train_low))
                train_low["pA_ask"] = train_low.pA_fair
                test_low = test_low.assign(pA_fair=nba_p(test_low))
                test_low["pA_ask"] = test_low.pA_fair
                cutoff_desc = f"NBA q25 total <= {cutoff:.1f}"
            elif sp == "NHL":
                cutoff = 5.5
                train_low = train[train.line_total <= cutoff]
                test_low = test[test.line_total <= cutoff]
                cutoff_desc = "NHL total <= 5.5"
            else:
                cutoff = 40.5
                train_low = train[train.line_total <= cutoff]
                test_low = test[test.line_total <= cutoff]
                cutoff_desc = "NFL total <= 40.5"
            if len(test_low) == 0:
                log("no low-total test rows %s %s" % (sp, fold_name))
                continue
            # opponent cushion A leg: k per sport
            k_cush = 1.5 if sp == "NHL" else 3.5
            for df in (train_low, test_low):
                df["yA_cush"] = (df.opp_margin > -k_cush).astype(float)
            # walk-forward pA for cushion: train empirical hit rate
            pA_cush_train = float(train_low.yA_cush.mean()) if len(train_low) else 0.5
            pA_cush_train = min(max(pA_cush_train, 0.01), 0.99)
            test_low["pA_cush_fair"] = pA_cush_train
            test_low["pA_cush_ask"] = pA_cush_train

            groups = test_low.groupby("market", sort=True)
            for mkt, sub in groups:
                for a_var in ["game_under", "opp_cushion"]:
                    s = sub.copy()
                    if a_var == "game_under":
                        s["yA"] = s["yA"].astype(float)
                        s["pA"] = s.pA_fair.astype(float)
                        askA = s.pA_ask.astype(float)
                    else:
                        s["yA"] = s.yA_cush.astype(float)
                        s["pA"] = s.pA_cush_fair.astype(float)
                        askA = s.pA_cush_ask.astype(float)
                    s["yB"] = s.yB.astype(float)
                    s["pB"] = s.pB_fair.astype(float)
                    s["yboth"] = s.yA * s.yB
                    s["prod"] = s.pA * s.pB
                    s["ask_ind"] = np.clip(askA.to_numpy(float) * s.pB_ask.to_numpy(float), 0.005, 0.995)
                    s["ask_kal"] = np.clip(s.ask_ind.to_numpy(float) * m2, 0.005, 0.995)
                    s["ask_maker"] = s.ask_ind.to_numpy(float)
                    s["ask_premium"] = np.clip(s.ask_ind.to_numpy(float) * M_premium, 0.005, 0.995)
                    labels = dict(sport=sp, fold=fold_name, test_season=test_season,
                                  A_variant=a_var, market=mkt, regime=cutoff_desc,
                                  k_cushion=(k_cush if a_var == "opp_cushion" else None))
                    cell = eval_cell(s, labels, SEED)
                    # premium sensitivity ROI
                    askp = s.ask_premium.to_numpy(float)
                    feep = fee_taker(askp)
                    profp = s.yboth.to_numpy(float) - askp - feep
                    cell["roi_premium_mult"] = float(profp.sum() / max((askp + feep).sum(), 1e-12))
                    all_cells.append(cell)
                    log("cell %s %s %s %-16s n=%d lift=%.3f ROI_kal=%.4f ROI_ind=%.4f" % (
                        sp, fold_name, a_var, mkt, cell["n_pairs"], cell["lift_market"],
                        cell["roi_kalshi"], cell["roi_ind"]))
            cells.append(dict(sport=sp, fold=fold_name, cutoff=cutoff, cutoff_desc=cutoff_desc,
                              n_train_low=int(len(train_low)), n_test_low=int(len(test_low)),
                              n_train_pairs=int(len(train)), n_test_pairs=int(len(test)),
                              k_cushion=k_cush))

    # Multiplicity corrections across all cells (per metric family)
    cells_df = pd.DataFrame(all_cells)
    if len(cells_df):
        for metric in ["lift_market", "lift_empirical", "roi_ind", "roi_kalshi", "roi_maker"]:
            pcol = f"{metric}_p_date"
            pv = cells_df[pcol].fillna(1.0).to_numpy(float)
            q, holm = bh_holm(pv)
            cells_df[f"{metric}_q_bh"] = q
            cells_df[f"{metric}_q_holm"] = holm

    # Gate checks
    gate = {}
    edge_cells = []
    deploy_cells = []
    if len(cells_df):
        df = cells_df
        keys = ["sport", "A_variant", "market"]
        for key, g in df.groupby(keys):
            if set(g.fold) >= {"F1", "F2"}:
                r1 = g[g.fold == "F1"].iloc[0]
                r2 = g[g.fold == "F2"].iloc[0]
                for metric in ["roi_ind", "roi_kalshi"]:
                    ci1 = r1[f"{metric}_ci_date"]
                    ci2 = r2[f"{metric}_ci_date"]
                    q1 = r1[f"{metric}_q_bh"]
                    q2 = r2[f"{metric}_q_bh"]
                    ok = (r1[metric] > 0 and r2[metric] > 0 and
                          ci1[0] is not None and ci1[0] > 0 and ci2[0] is not None and ci2[0] > 0 and
                          r1[f"{metric}_ci_game"][0] > 0 and r2[f"{metric}_ci_game"][0] > 0 and
                          q1 <= 0.05 and q2 <= 0.05)
                    if ok:
                        edge_cells.append(dict(dict(zip(keys, key)), metric=metric,
                                               F1_roi=r1[metric], F2_roi=r2[metric],
                                               F1_q=q1, F2_q=q2))
                # deployable lift
                l1, l2 = r1["lift_market"], r2["lift_market"]
                cg1, cg2 = r1["lift_market_ci_game"], r2["lift_market_ci_game"]
                cd1, cd2 = r1["lift_market_ci_date"], r2["lift_market_ci_date"]
                if (l1 > 1.10 and l2 > 1.10 and cg1[0] > 1.05 and cg2[0] > 1.05 and
                        cd1[0] > 1.05 and cd2[0] > 1.05):
                    deploy_cells.append(dict(dict(zip(keys, key)),
                                             F1_lift=l1, F2_lift=l2,
                                             F1_ci_game=cg1, F2_ci_game=cg2,
                                             F1_ci_date=cd1, F2_ci_date=cd2))
        # also BH on lift p? q already computed
        gate["EDGE"] = bool(edge_cells)
        gate["DEPLOYABLE_FIX"] = bool(deploy_cells)
        gate["EDGE_cells"] = edge_cells
        gate["DEPLOYABLE_FIX_cells"] = deploy_cells
        gate["verdict"] = "EDGE" if gate["EDGE"] else (
            "DEPLOYABLE FIX" if gate["DEPLOYABLE_FIX"] else "NO EDGE")

    # Zero-refit Dec 1-22 real-ask secondary sanity check (forward legs)
    fwd_summary = {}
    try:
        fwd = pd.read_parquet(os.path.join(HERE, "fs_parlay_forward_legs.parquet"))
        fwd = fwd[(fwd.side == "NO") & (fwd.date >= "2026-12-01") & (fwd.date <= "2026-12-22")].copy()
        # only sports where game total outcome is available for 2026-27: NHL via games_analysis is sparse;
        # use fs_nhl_dataset derived game goals + close_tot for 2026-27 (NHL); NBA 2026-27 game totals unavailable.
        fwd_nhl = fwd[fwd.sport == "NHL"]
        fwd_summary["forward_dec_rows_by_sport_market"] = (
            fwd.groupby(["sport", "market"]).size().to_dict())
        fwd_summary["forward_dec_rows_by_sport_market"] = {f"{k[0]}|{k[1]}": int(v) for k, v in fwd_summary["forward_dec_rows_by_sport_market"].items()}
        fwd_summary["note"] = ("Dec 1-22 2026 zero-refit forward legs are available for NBA/NHL "
                               "(fs_parlay_forward_legs.parquet), but 2026-27 game-total outcome/price "
                               "tables are not available for NBA and are sparse for NHL in allowed derived "
                               "sources; forward execution check not estimable without new data.")
        fwd_summary["n_nhl_dec_N0"] = int(len(fwd_nhl))
    except Exception as e:
        fwd_summary = {"error": str(e)}

    # Assemble outputs
    results = {
        "study": "FBQ-245",
        "title": "Low-Total / Slow-Pace Regime SGP: Game Under / Opponent +Cushion x Secondary NO Props",
        "generated": pd.Timestamp.now().isoformat(),
        "verdict": gate.get("verdict", "NO EDGE"),
        "gate": gate,
        "folds": [
            {"name": "F1", "train": ["2023-24"], "test": "2024-25"},
            {"name": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
            {"name": "F3", "test": "2026-27 YTD", "status": "not estimable for primary historical protocol (no full-season prop panel with 2026-27 game totals)"},
        ],
        "excluded_dates": ["11-28", "11-29"],
        "sources": {
            "prop_panel": "research/freebuff_runs/fs_parlay_legs.parquet",
            "nba_features": "research/freebuff_runs/fs_nba_base.parquet",
            "nhl_features": "research/freebuff_runs/fs_nhl_dataset.parquet",
            "nfl_features": "research/freebuff_runs/fs_nfl_dataset.parquet",
            "nba_game_totals": "research/freebuff_runs/fbq189_games_clean.csv",
            "nhl_game_totals": "research/nhl_factors/games_analysis.pkl",
            "nfl_game_totals": "data/raw/nfl_games.csv",
            "rfq_fills": "research/freebuff_runs/rfq_fills.csv",
            "combos": "data/real_kalshi_combos.jsonl",
            "odds_hist_db": "data/odds_hist.db (mode=ro schema check only)",
        },
        "k2_haircut": m2_detail,
        "k2_haircut_multiplier_used": m2,
        "combo_premium_sensitivity_multiplier": M_premium,
        "combo_premium_sensitivity_n": len(combo_rats),
        "fee_formula": "taker ceil(0.07*p*(1-p)*100)/100; maker stress ceil(0.0175*p*(1-p)*100)/100",
        "regime_cells": cells,
        "cells": cells_df.to_dict("records") if len(cells_df) else all_cells,
        "forward_sanity_check": fwd_summary,
        "multiplicity": {
            "n_cells": int(len(cells_df)),
            "BH_Holm_tested_metrics": ["lift_market", "lift_empirical", "roi_ind", "roi_kalshi", "roi_maker"],
            "alpha": 0.05,
            "p_value_source": "date-clustered bootstrap (B=1000) two-sided",
        },
        "limitations": [
            "odds_hist.db has player props only, no game totals or final scores; game total/margin outcomes came from existing derived game tables.",
            "NBA game-total closing odds are not present locally; NBA Under fair probability is a walk-forward logistic model on closing total line, used as both pA and ask proxy.",
            "NFL/NHL game Under prices use closing total odds (vig-inclusive ask for NFL under_odds, NHL close_d_under).",
            "Opponent +cushion leg has no historical alt-spread ask locally; pA proxy is the training-fold low-total empirical cushion hit rate.",
            "Only one K=2 RFQ fill exists in rfq_fills.csv; observed multiplier is fill_price / implied product of leg asks (~0.999).",
            "No 2-leg combos exist in real_kalshi_combos.jsonl; premium sensitivity uses median multiplier across available 4-96 leg combos.",
            "F3 2026-27 YTD not estimable on the full historical protocol; Dec 1-22 forward legs lack matching 2026-27 game-total outcomes.",
        ],
    }
    with open(os.path.join(HERE, "fbq245_low_total_inverse_cushion_no_sgp.json"), "w") as fh:
        json.dump(results, fh, indent=2, default=str)

    # Markdown report
    L = []
    L.append("# FBQ-245: Low-Total / Slow-Pace Regime SGP")
    L.append("")
    L.append(f"**Verdict: {results['verdict']}** | generated {results['generated']}")
    L.append("")
    L.append("Hypothesis: in structurally low-total / slow-pace games, pairing game Under (or opponent +cushion) "
             "with secondary/non-star NO prop alt rungs has joint-hit lift beating Kalshi combo pricing and fees.")
    L.append("")
    L.append("## 1. Data and method")
    L.append("- Prop alt-rung panel: `fs_parlay_legs.parquet` (NO side, alt rungs, ask/fair/hit).")
    L.append("- Player roles (pregame, no outcome leakage): NBA team rank >2 by prior mean stat; NHL bottom half of team skaters by prior TOI; NFL team rank >2 by prior targets.")
    L.append("- Low-total regime (cutoffs fit only on training folds): NBA bottom-quartile pregame total (`<=` train q25); NHL total <=5.5; NFL total <=40.5.")
    L.append("- A leg variants: (a) game Under at closing total; (b) opponent +cushion (+1.5 NHL, +3.5 NBA/NFL).")
    L.append("- Folds: F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26. Nov 28-29 excluded. F3 2026-27 not estimable (no full-season 2026-27 prop+game-total panel).")
    L.append(f"- Observed K=2 haircut from `rfq_fills.csv`: multiplier **{m2:.4f}** (n_K2={m2_detail.get('n_k2_fills')}). "
             f"Combo-premium sensitivity multiplier (median across combos legs files): {M_premium:.3f} (n={len(combo_rats)}).")
    L.append("- Fee formulas: taker `ceil(0.07*p*(1-p)*100)/100`; maker stress `ceil(0.0175*p*(1-p)*100)/100`.")
    L.append("- Multiplicity: BH and Holm across all cells, per metric; bootstrap B=1000 game- and date-clustered.")
    L.append("")
    L.append("## 2. OOS cell results")
    L.append("")
    L.append("| Sport | Fold | A leg | Market | n pairs | games | hitA | hitB | hitBoth | expected | lift | lift CI(game) | lift CI(date) | ROI ind | ROI K2 | ROI K2 CI(date) | q_BH(ROI K2) |")
    L.append("|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|---:|")
    for _, r in cells_df.sort_values(["sport", "fold", "A_variant", "market"]).iterrows():
        L.append(
            f"| {r.sport} | {r.fold} | {r.A_variant} | {r.market} | {int(r.n_pairs)} | {int(r.n_games)} | "
            f"{r.hitA:.3f} | {r.hitB:.3f} | {r.hitBoth:.3f} | {r.expected_indep:.3f} | "
            f"{r.lift_market:.3f} | [{r.lift_market_ci_game[0]:.3f}, {r.lift_market_ci_game[1]:.3f}] | "
            f"[{r.lift_market_ci_date[0]:.3f}, {r.lift_market_ci_date[1]:.3f}] | "
            f"{100*r.roi_ind:+.2f}% | {100*r.roi_kalshi:+.2f}% | "
            f"[{100*r.roi_kalshi_ci_date[0]:+.2f}%, {100*r.roi_kalshi_ci_date[1]:+.2f}%] | {r.roi_kalshi_q_bh:.3f} |")
    L.append("")
    L.append("## 3. Gate checks")
    L.append(f"- EDGE: **{gate.get('EDGE')}** (positive post-fee OOS ROI with date-clustered CI > 0 at K=2 haircut, both F1 and F2, BH q<=0.05).")
    L.append(f"- DEPLOYABLE FIX: **{gate.get('DEPLOYABLE_FIX')}** (lift >1.10x and clustered CI >1.05x in both F1 and F2).")
    L.append(f"- Rule: **{results['verdict']}**.")
    if edge_cells:
        L.append(f"- EDGE cells: {json.dumps(edge_cells)}")
    if deploy_cells:
        L.append(f"- DEPLOYABLE cells: {json.dumps(deploy_cells)}")
    L.append("")
    L.append("## 4. Regime coverage")
    for c in cells:
        L.append(f"- {c['sport']} {c['fold']}: {c['cutoff_desc']}; train low-total legs={c['n_train_low']}, test low-total legs={c['n_test_low']}")
    L.append("")
    L.append("## 5. Limitations")
    for lim in results["limitations"]:
        L.append(f"- {lim}")
    L.append("")
    L.append(f"Forward Dec 1-22 sanity: {fwd_summary.get('note')}")
    L.append("")
    with open(os.path.join(HERE, "fbq245_low_total_inverse_cushion_no_sgp.md"), "w") as fh:
        fh.write("\n".join(L))

    # concise cell summary csv? Not needed; keep JSON compact. Print headline.
    log("VERDICT: %s" % results["verdict"])
    log("K2 multiplier %.4f ; cells=%d" % (m2, len(cells_df)))
    if len(cells_df):
        print(cells_df[["sport", "fold", "A_variant", "market", "n_pairs", "lift_market",
                        "roi_ind", "roi_kalshi", "roi_kalshi_q_bh"]].to_string())
    return results

if __name__ == "__main__":
    main()
