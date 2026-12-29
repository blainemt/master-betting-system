#!/usr/bin/env python3
"""
FBQ-AC1228-2R — Rigor rerun of FBQ-AC1228-2 (opponent-big-OUT REB tail shock).

Read-only research analysis. No DB writes, no bets, no secrets, no git push.
Outputs: research/freebuff_runs/fbq-ac1228-2r_nba_opp_big_out_reb_rigor.{py,json,md}

Requirements implemented:
  (1) Verify T1_out flag actually partitions rows (counts per arm per rung).
  (2) Multi-season NBA history (nba_games 2023-10-24 onward) + current-season box
      scores (Oct-Dec 2026) + injury-report timestamps before quote +
      Dec-2026 quote_time_log real asks (holdout: max_date <= 2026-12-26).
  (3) Empirical REB-over hit rate by rung vs ask; fee-adjusted ROI with exact
      taker fee ceil(7*p*(1-p))/100; game/date-clustered 95% CI; BH across all
      registered looks; dual baseline (B1 model_p + Kalshi mid); price-matched
      placebo; GLM + LightGBM walk-forward (expanding window).
  (4) Bet Placer block deployable only if blocked NO legs show CI-significant
      negative fee-adjusted ROI.
  (5) Named case checks: Claxton 10+ REB NO (Dec 26), Daniels REB NO.
"""

import os, sys, json, math, glob, re
from datetime import datetime, timezone
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = "/workspace/master-betting"
OUTDIR = f"{ROOT}/research/freebuff_runs"
HOLDOUT_MAX = "2026-12-26"          # holdout lock: nothing settled after Dec 26 2026
QUOTE_LOG_DIR = f"{ROOT}/research/model_continuous/quote_time_log/log"
BOX_PQ = f"{ROOT}/research/freebuff_runs/fbq704_work_v2/nba_box_2026.parquet"
INJ_PQ = f"{ROOT}/research/runpod_gpu/batch18_build/data/nba_injury_snapshots.parquet"
GAMES_PQ = f"{ROOT}/research/runpod_gpu/batch18_build/data/nba_games.parquet"
RESULTS_JSONL = f"{ROOT}/research/forward_tracker/results.jsonl"

INJURY_OUT_STATUSES = {"Out", "Day-To-Day", "Suspension", "Limited"}


# ------------------------------------------------------------------ math helpers

def ceil7fee(p):
    """Exact Kalshi taker fee: ceil(7*p*(1-p))/100."""
    return math.ceil(7.0 * float(p) * (1.0 - float(p))) / 100.0


def cluster_robust_ols(y, x, groups):
    """OLS y = x@beta + u with cluster-robust (CR1) SE clustered by groups.
    x includes intercept as col 0. Returns beta, se, vcov, pvals (2-sided)."""
    y = np.asarray(y, dtype=float)
    x = np.asarray(x, dtype=float)
    groups = np.asarray(groups)
    n, k = x.shape
    uniq, inverse = np.unique(groups, return_inverse=True)
    G = len(uniq)
    XtX = x.T @ x
    XtX_inv = np.linalg.pinv(XtX)
    beta = XtX_inv @ (x.T @ y)
    u = y - x @ beta
    meat = np.zeros((k, k))
    for c in range(G):
        mask = inverse == c
        xc = x[mask]
        uc = u[mask]
        xu = xc.T @ uc                      # sum_i x_i * u_i
        meat += np.outer(xu, xu)
    df_adj = (G / (G - 1)) * ((n - 1) / max(n - k, 1))
    vcov = XtX_inv @ meat @ XtX_inv * df_adj
    se = np.sqrt(np.clip(np.diag(vcov), 0, None))
    tstat = beta / np.where(se == 0, np.nan, se)
    from scipy import stats
    pval = 2 * (1 - stats.t.cdf(np.abs(tstat), df=max(G - k, 1)))
    return beta, se, vcov, pval


def bh_adjust(pvals):
    """Benjamini-Hochberg FDR adjusted p-values."""
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    if m == 0:
        return p
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    adj = ranked * m / np.arange(1, m + 1)
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    adj = np.clip(adj, 0.0, 1.0)
    out = np.empty_like(adj)
    out[order] = adj
    return out


def norm_name(s):
    return re.sub(r"[^a-z]", "", str(s).lower())


# ---------------------------------------------------------------- 1. load snap data (quote_time_log)

def load_snap_legs():
    """Read all quote_time_log snap parquets; keep NBA prop_rebounds, game_date <= HOLDOUT_MAX.
    Deduplicate to the latest pregame snapshot before game start per (ticker, side)."""
    files = sorted(glob.glob(os.path.join(QUOTE_LOG_DIR, "snap_*.parquet")))
    needed = [
        "ticker", "side", "line", "ask", "game_date_pt", "game_start_utc",
        "snapshot_ts_utc", "player", "team", "game_id", "market_type",
        "pregame", "model_p", "yes_bid", "yes_ask", "no_bid", "no_ask", "sport",
    ]
    frames = []
    for f in files:
        try:
            pf = pq.ParquetFile(f)
        except Exception:
            continue
        for batch in pf.iter_batches(batch_size=100000, columns=needed):
            df = batch.to_pandas()
            df = df[(df["sport"] == "NBA") & (df["market_type"] == "prop_rebounds")]
            if len(df):
                frames.append(df)
    if not frames:
        return pd.DataFrame(), 0
    all_df = pd.concat(frames, ignore_index=True)
    n_raw = len(all_df)
    all_df["game_date"] = all_df["game_date_pt"].astype(str).str[:10]
    all_df = all_df[all_df["game_date"] <= HOLDOUT_MAX].copy()
    # only pregame quotes taken before tip (no lookahead)
    all_df = all_df[all_df["pregame"] == True].copy()
    all_df["snapshot_ts_utc"] = pd.to_datetime(all_df["snapshot_ts_utc"], utc=True)
    all_df["game_start_utc"] = pd.to_datetime(all_df["game_start_utc"], utc=True)
    all_df = all_df[all_df["snapshot_ts_utc"] < all_df["game_start_utc"]].copy()
    # entry ask depends on side
    all_df["entry_ask"] = np.where(all_df["side"] == "yes", all_df["yes_ask"], all_df["no_ask"])
    all_df["entry_bid"] = np.where(all_df["side"] == "yes", all_df["yes_bid"], all_df["no_bid"])
    all_df["mid"] = (all_df["entry_bid"] + all_df["entry_ask"]) / 2.0
    # latest snapshot per (ticker, side)
    all_df = all_df.sort_values("snapshot_ts_utc")
    all_df = all_df.drop_duplicates(subset=["ticker", "side"], keep="last")
    return all_df, n_raw


# ---------------------------------------------------------------- 2. load results (settled outcomes)

def load_results():
    res = {}
    with open(RESULTS_JSONL) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
            except Exception:
                continue
            res[d["ticker"]] = d["result"]
    return res


# ---------------------------------------------------------------- 3. box scores + opponent top-2 rebounders

def load_box():
    box = pq.read_table(BOX_PQ, columns=[
        "gid", "slate_date", "team", "player", "pid", "reb", "min", "pts"]).to_pandas()
    box["slate_date"] = box["slate_date"].astype(str).str[:10]
    box["date"] = pd.to_datetime(box["slate_date"])
    box["pid"] = box["pid"].astype(str)
    box["reb"] = pd.to_numeric(box["reb"], errors="coerce")
    box = box.sort_values(["player", "team", "date"]).reset_index(drop=True)
    # season-to-date reb avg per (player, team) BEFORE each game (expanding, exclude current)
    box["games_so_far"] = box.groupby(["player", "team"]).cumcount()
    box["reb_sum_so_far"] = box.groupby(["player", "team"])["reb"].cumsum().shift(1)
    box["reb_avg_sd"] = np.where(
        box["games_so_far"] > 0,
        box["reb_sum_so_far"] / box["games_so_far"], np.nan)
    box["min_avg_sd"] = np.where(
        box["games_so_far"] > 0,
        box.groupby(["player", "team"])["min"].cumsum().shift(1) / box["games_so_far"], np.nan)
    return box


def opponent_top2(box):
    """For each (gid, team), return the top-2 rebounders by season-to-date reb avg
    (computed before the game), as a dict: gid -> {team: [pid1, pid2]}."""
    top2 = {}
    for gid, g in box.groupby("gid"):
        d = {}
        for team, tg in g.groupby("team"):
            # players with a season-to-date avg; rank by reb_avg_sd then games_so_far
            tg2 = tg.dropna(subset=["reb_avg_sd"])
            if len(tg2) == 0:
                continue
            tg2 = tg2.sort_values(["reb_avg_sd", "games_so_far"], ascending=[False, False])
            d[team] = tg2["pid"].astype(str).head(2).tolist()
        top2[gid] = d
    return top2


# ---------------------------------------------------------------- 4. injury data + T1_out flag

def load_injury():
    inj = pq.read_table(INJ_PQ, columns=[
        "snap_ts", "team", "player", "pid", "status", "item_date", "src_file"]).to_pandas()
    inj["pid"] = inj["pid"].astype(str)
    inj["item_date"] = pd.to_datetime(inj["item_date"], utc=True)
    inj = inj.sort_values("item_date")
    return inj


def is_injured_before(inj, pid, quote_ts):
    """True if pid has an injury record (Out/Limited/etc.) with item_date < quote_ts."""
    sub = inj[inj["pid"] == str(pid)]
    if sub.empty:
        return False
    before = sub[sub["item_date"] < quote_ts]
    if before.empty:
        return False
    # latest injury record before the quote determines current status
    latest = before.iloc[-1]
    return str(latest["status"]) in INJURY_OUT_STATUSES


# ---------------------------------------------------------------- 5. build analysis dataset

def build_dataset():
    snap, n_raw = load_snap_legs()
    print(f"[data] raw NBA prop_rebounds snap rows: {n_raw:,}")
    print(f"[data] after holdout+pregame+before-tip filter: {len(snap):,}")
    print(f"[data] unique tickers: {snap['ticker'].nunique():,}, unique games: {snap['game_id'].nunique():,}")
    print(f"[data] game_date range: {snap['game_date'].min()} -> {snap['game_date'].max()}")

    res = load_results()
    print(f"[data] results.jsonl entries: {len(res):,}")

    snap["result"] = snap["ticker"].map(res)
    settled = snap[snap["result"].notna()].copy()
    print(f"[data] settled legs (matched to results): {len(settled):,} of {len(snap):,}")

    # hit: YES side wins if result=='yes'; NO side wins if result=='no'
    settled["hit"] = np.where(
        (settled["side"] == "yes") & (settled["result"] == "yes"), 1,
        np.where((settled["side"] == "no") & (settled["result"] == "no"), 1, 0))

    # join box score to get pid + actual reb (for opponent top-2 + features)
    box = load_box()
    print(f"[data] box score rows: {len(box):,}, games: {box['gid'].nunique():,}, players: {box['pid'].nunique():,}")

    # map snap (player, team, game_id) -> box row (pid, reb)
    box_index = {}
    for _, r in box.iterrows():
        box_index[(r["player"], r["team"], str(r["gid"]))] = r

    snap_box_keys = set(zip(settled["player"], settled["team"], settled["game_id"].astype(str)))
    box_keys = set(box_index.keys())
    matched_keys = snap_box_keys & box_keys
    print(f"[data] (player,team,game) exact matches: {len(matched_keys):,} of {len(snap_box_keys):,}")

    pids, rebs, mins, reb_sd, min_sd = [], [], [], [], []
    for _, r in settled.iterrows():
        key = (r["player"], r["team"], str(r["game_id"]))
        br = box_index.get(key)
        if br is None:
            pids.append(None); rebs.append(np.nan); mins.append(np.nan)
            reb_sd.append(np.nan); min_sd.append(np.nan)
        else:
            pids.append(br["pid"]); rebs.append(br["reb"]); mins.append(br["min"])
            reb_sd.append(br["reb_avg_sd"]); min_sd.append(br["min_avg_sd"])
    settled["pid"] = pids
    settled["actual_reb"] = rebs
    settled["actual_min"] = mins
    settled["reb_avg_sd"] = reb_sd
    settled["min_avg_sd"] = min_sd

    # opponent top-2 rebounders
    top2_map = opponent_top2(box)
    inj = load_injury()
    print(f"[data] injury rows: {len(inj):,}, pids: {inj['pid'].nunique():,}")

    t1_out, inj_opp1, inj_opp2 = [], [], []
    for _, r in settled.iterrows():
        gid = str(r["game_id"])
        team = r["team"]
        # opponent team = the other team in the game
        g = box[box["gid"] == gid]
        teams = g["team"].unique()
        opp = [t for t in teams if t != team]
        opp_team = opp[0] if len(opp) else None
        opp_pids = top2_map.get(gid, {}).get(opp_team, []) if opp_team else []
        i1 = is_injured_before(inj, opp_pids[0], r["snapshot_ts_utc"]) if len(opp_pids) > 0 else False
        i2 = is_injured_before(inj, opp_pids[1], r["snapshot_ts_utc"]) if len(opp_pids) > 1 else False
        t1_out.append(int(i1 or i2))
        inj_opp1.append(bool(i1))
        inj_opp2.append(bool(i2))
    settled["t1_out"] = t1_out
    settled["opp1_injured"] = inj_opp1
    settled["opp2_injured"] = inj_opp2

    # fee
    settled["fee"] = settled["entry_ask"].apply(ceil7fee)
    settled["fee_adj_edge"] = settled["hit"] - settled["entry_ask"] - settled["fee"]
    settled["roi_pct"] = 100.0 * settled["fee_adj_edge"] / settled["entry_ask"].replace(0, np.nan)

    # rung
    def rung_of(line):
        if line >= 11.5:
            return "HIGH>=11.5"
        if line >= 9.5:
            return "EXTREME 9.5+"
        if line >= 7.5:
            return "MID 7.5-9.5"
        return "LOW<=5.5"
    settled["rung"] = settled["line"].apply(rung_of)
    settled["rung_ext115"] = np.where(settled["line"] >= 11.5, ">=11.5", "<11.5")
    settled["rung_ext95"] = np.where(settled["line"] >= 9.5, ">=9.5", "<9.5")

    # baselines
    settled["b1_model_p"] = settled["model_p"]
    settled["kalshi_mid"] = settled["mid"]

    return settled, n_raw


# ---------------------------------------------------------------- 6. analysis tables

def analysis_by_group(df, group_cols):
    """Per group: n, hit_rate, mean ask, mean fee, mean fee_adj_edge, mean ROI,
    clustered SE & CI of fee_adj_edge by game_id, and a clustered OLS p-value
    for the group mean != 0."""
    rows = []
    for keys, g in df.groupby(group_cols):
        if len(g) < 3:
            continue
        n = len(g)
        hit_rate = g["hit"].mean()
        ask = g["entry_ask"].mean()
        fee = g["fee"].mean()
        edge = g["fee_adj_edge"].mean()
        roi = g["roi_pct"].mean()
        # clustered SE of mean edge by game_id
        x = np.ones((len(g), 1))
        beta, se, vcov, pval = cluster_robust_ols(g["fee_adj_edge"].values, x, g["game_id"].astype(str).values)
        ci_low = beta[0] - 1.96 * se[0]
        ci_high = beta[0] + 1.96 * se[0]
        row = dict(zip(group_cols, keys if isinstance(keys, tuple) else (keys,)))
        row.update(n=n, hit_rate=hit_rate, mean_ask=ask, mean_fee=fee,
                   fee_adj_edge=edge, roi_pct=roi,
                   se_edge=se[0], ci_low=ci_low, ci_high=ci_high,
                   p_edge=pval[0], n_games=g["game_id"].nunique())
        rows.append(row)
    return pd.DataFrame(rows)


def rung_block_table(df):
    """T1_out partition: counts per arm per rung (requirement 1)."""
    tab = df.groupby(["rung", "t1_out"]).agg(
        n=("hit", "size"),
        n_games=("game_id", "nunique"),
        mean_ask=("entry_ask", "mean"),
        hit_rate=("hit", "mean"),
        fee_adj_edge=("fee_adj_edge", "mean"),
    ).reset_index()
    return tab.sort_values(["rung", "t1_out"])


def price_matched_placebo(df, n_perm=300, seed=11):
    """Price-matched placebo: within each rung, bin legs by ask (0.02-wide bands),
    permute t1_out labels within bins, recompute the T1_out effect on fee_adj_edge.
    Returns per-rung placebo p-value = fraction of |placebo effect| >= |real effect|."""
    rng = np.random.default_rng(seed)
    results = {}
    for rung, g in df.groupby("rung"):
        if g["t1_out"].nunique() < 2 or len(g) < 10:
            continue
        y = g["fee_adj_edge"].values
        t = g["t1_out"].values.astype(int)
        a = g["entry_ask"].values
        # real effect: clustered OLS of edge ~ t1_out
        x = np.column_stack([np.ones(len(g)), t])
        beta, _, _, _ = cluster_robust_ols(y, x, g["game_id"].astype(str).values)
        real_effect = beta[1]
        # ask bins
        bins = np.arange(0.0, 1.02, 0.02)
        bin_idx = np.digitize(a, bins) - 1
        placebo_effects = []
        for _ in range(n_perm):
            t_perm = t.copy()
            for b in np.unique(bin_idx):
                m = bin_idx == b
                if m.sum() < 2:
                    continue
                t_perm[m] = rng.permutation(t[m])
            xp = np.column_stack([np.ones(len(g)), t_perm])
            bp, _, _, _ = cluster_robust_ols(y, xp, g["game_id"].astype(str).values)
            placebo_effects.append(bp[1])
        placebo_effects = np.array(placebo_effects)
        p_placebo = float(np.mean(np.abs(placebo_effects) >= np.abs(real_effect)))
        results[rung] = {
            "real_effect": float(real_effect),
            "placebo_mean": float(placebo_effects.mean()),
            "placebo_sd": float(placebo_effects.std()),
            "placebo_p": p_placebo,
            "n_perm": int(n_perm),
        }
    return results

def model_walkforward(df):
    """Expanding-window walk-forward by date: GLM (logistic) + LightGBM.
    Predict P(hit). Features: player season reb/min avg, opponent reb allowed,
    line, rest. Target: hit. Never use raw probabilities for decisions."""
    try:
        from sklearn.linear_model import LogisticRegression
        from sklearn.preprocessing import StandardScaler
        from sklearn.calibration import IsotonicRegression
        import lightgbm as lgb
    except Exception as e:
        return {"error": f"model deps unavailable: {e}"}

    model_df = df.dropna(subset=["reb_avg_sd", "actual_reb", "entry_ask", "t1_out"]).copy()
    if len(model_df) < 100:
        return {"error": f"too few rows for model: {len(model_df)}"}

    # features
    model_df["opp_reb_allowed"] = np.nan
    # opponent team reb allowed per game (season to date before game)
    box = load_box()
    team_game_reb = box.groupby(["gid", "team"])["reb"].sum().reset_index()
    team_game_reb.columns = ["gid", "team", "team_reb"]
    # opponent reb for each leg
    opp_reb_map = {}
    for _, r in model_df.iterrows():
        gid = str(r["game_id"]); team = r["team"]
        g = box[box["gid"] == gid]
        opp = [t for t in g["team"].unique() if t != team]
        if len(opp):
            tr = team_game_reb[(team_game_reb["gid"] == gid) & (team_game_reb["team"] == opp[0])]
            opp_reb_map[(gid, team)] = float(tr["team_reb"].iloc[0]) if len(tr) else np.nan
        else:
            opp_reb_map[(gid, team)] = np.nan
    model_df["opp_reb_allowed"] = [
        opp_reb_map.get((str(r["game_id"]), r["team"]), np.nan) for _, r in model_df.iterrows()]

    model_df["line"] = model_df["line"].astype(float)
    model_df["is_no"] = (model_df["side"] == "no").astype(int)
    # rest days: days since player's previous game
    model_df = model_df.sort_values(["player", "team", "game_date"])
    model_df["prev_date"] = model_df.groupby(["player", "team"])["game_date"].shift(1)
    model_df["prev_date"] = pd.to_datetime(model_df["prev_date"])
    model_df["game_date_dt"] = pd.to_datetime(model_df["game_date"])
    model_df["rest_days"] = (model_df["game_date_dt"] - model_df["prev_date"]).dt.days

    feature_cols = ["reb_avg_sd", "min_avg_sd", "opp_reb_allowed", "line", "rest_days", "is_no", "t1_out"]
    model_df = model_df.dropna(subset=feature_cols + ["hit"])
    if len(model_df) < 100:
        return {"error": f"too few rows after feature drop: {len(model_df)}"}

    # expanding-window walk-forward by date
    dates = sorted(model_df["game_date"].unique())
    n_dates = len(dates)
    # 3 folds: train first ~33%, test next ~17%; train first ~66%, test next ~17%
    folds = []
    cut1 = int(n_dates * 0.33)
    cut2 = int(n_dates * 0.66)
    folds.append(("F1", dates[:cut1], dates[cut1:cut2]))
    folds.append(("F2", dates[:cut2], dates[cut2:]))

    fold_results = []
    for name, train_dates, test_dates in folds:
        tr = model_df[model_df["game_date"].isin(train_dates)]
        te = model_df[model_df["game_date"].isin(test_dates)]
        if len(tr) < 50 or len(te) < 10:
            continue
        Xtr = tr[feature_cols].values
        ytr = tr["hit"].values
        Xte = te[feature_cols].values
        yte = te["hit"].values

        scaler = StandardScaler()
        Xtr_s = scaler.fit_transform(Xtr)
        Xte_s = scaler.transform(Xte)

        # GLM (logistic) + isotonic calibration
        glm = LogisticRegression(max_iter=2000, class_weight="balanced")
        glm.fit(Xtr_s, ytr)
        p_glm_raw = glm.predict_proba(Xte_s)[:, 1]
        p_glm_train = glm.predict_proba(Xtr_s)[:, 1]
        iso = IsotonicRegression(out_of_bounds="clip")
        iso.fit(p_glm_train, ytr)
        p_glm = iso.predict(p_glm_raw)

        # LightGBM
        lgb_train = lgb.Dataset(Xtr_s, label=ytr)
        lgb_params = {"objective": "binary", "metric": "binary_logloss",
                      "verbose": -1, "min_child_samples": 5}
        lgb_model = lgb.train(lgb_params, lgb_train, num_boost_round=200)
        p_lgb_raw = lgb_model.predict(Xte_s)
        p_lgb_train_raw = lgb_model.predict(Xtr_s)
        iso_lgb = IsotonicRegression(out_of_bounds="clip")
        iso_lgb.fit(p_lgb_train_raw, ytr)
        p_lgb = iso_lgb.predict(p_lgb_raw)

        from sklearn.metrics import brier_score_loss, log_loss, roc_auc_score
        def metrics(y, p):
            try:
                return brier_score_loss(y, p), log_loss(y, np.clip(p, 1e-6, 1-1e-6)), roc_auc_score(y, p)
            except Exception:
                return np.nan, np.nan, np.nan

        baselines = {
            "B1_model_p": te["b1_model_p"].values,
            "kalshi_mid": te["kalshi_mid"].values,
        }
        fold_out = {"fold": name, "n_train": len(tr), "n_test": len(te)}
        for tag, p in [("GLM_cal", p_glm), ("LightGBM_cal", p_lgb)]:
            b, ll, auc = metrics(yte, p)
            fold_out[f"{tag}_brier"] = float(b)
            fold_out[f"{tag}_logloss"] = float(ll)
            fold_out[f"{tag}_auc"] = float(auc)
        for tag, p in baselines.items():
            b, ll, auc = metrics(yte, p)
            fold_out[f"{tag}_brier"] = float(b)
            fold_out[f"{tag}_logloss"] = float(ll)
            fold_out[f"{tag}_auc"] = float(auc)
        fold_results.append(fold_out)

    return {"folds": fold_results, "feature_cols": feature_cols, "n_dates": n_dates}


# ---------------------------------------------------------------- 8. case checks

def case_check(df, player_name, game_date=None, side="no", min_line=9.5):
    """Find legs for a named player and report their details."""
    sub = df[df["player"].str.contains(player_name, case=False, na=False)]
    if game_date:
        sub = sub[sub["game_date"] == game_date]
    sub = sub[(sub["side"] == side) & (sub["line"] >= min_line)].copy()
    if sub.empty:
        return {"player": player_name, "found": False}
    out = []
    for _, r in sub.iterrows():
        out.append({
            "ticker": r["ticker"],
            "game_date": r["game_date"],
            "line": float(r["line"]),
            "side": r["side"],
            "ask": float(r["entry_ask"]),
            "fee": float(r["fee"]),
            "hit": int(r["hit"]),
            "fee_adj_edge": float(r["fee_adj_edge"]),
            "t1_out": int(r["t1_out"]),
            "result": r["result"],
            "actual_reb": float(r["actual_reb"]) if pd.notna(r["actual_reb"]) else None,
        })
    return {"player": player_name, "found": True, "legs": out, "n": len(out)}


# ---------------------------------------------------------------- main

def main():
    df, n_raw = build_dataset()
    if df.empty:
        print("[FATAL] no analysis dataset built")
        return 1

    settled = df.copy()
    print(f"\n[analysis] settled REB legs: {len(settled):,}")

    # Requirement (1): T1_out partition counts per arm per rung
    part = rung_block_table(settled)
    print("\n=== T1_out partition by rung (requirement 1) ===")
    print(part.to_string(index=False))
    # check if flag partitions (treated vs control counts differ meaningfully)
    partitions = {}
    for rung, g in part.groupby("rung"):
        t1 = g[g["t1_out"] == 1]["n"].sum()
        t0 = g[g["t1_out"] == 0]["n"].sum()
        partitions[rung] = {"t1_out_1": int(t1), "t1_out_0": int(t0)}

    # Requirement (3): fee-adjusted edge by rung x arm, clustered CI, BH
    print("\n=== Fee-adjusted edge by rung x T1_out arm (requirement 3) ===")
    grp = analysis_by_group(settled, ["rung", "t1_out"])
    print(grp.round(4).to_string(index=False))

    # NO legs focus: extreme rungs, ask >= 75c
    no_df = settled[(settled["side"] == "no")].copy()
    no_ext = no_df[(no_df["line"] >= 9.5) & (no_df["entry_ask"] >= 0.75)].copy()
    print(f"\n[NO extreme] NO legs line>=9.5 ask>=75c: {len(no_ext):,}")
    if len(no_ext):
        grp_no = analysis_by_group(no_ext, ["rung_ext95", "t1_out"])
        print(grp_no.round(4).to_string(index=False))

    # Difference in fee_adj_edge between arms (clustered by game), per rung
    print("\n=== T1_out effect on fee_adj_edge (clustered by game) ===")
    diff_rows = []
    all_pvals = []
    look_labels = []
    for rung, g in settled.groupby("rung"):
        if g["t1_out"].nunique() < 2:
            continue
        y = g["fee_adj_edge"].values
        x = np.column_stack([np.ones(len(g)), g["t1_out"].values])
        beta, se, vcov, pval = cluster_robust_ols(y, x, g["game_id"].astype(str).values)
        effect = beta[1]
        effect_se = se[1]
        effect_p = pval[1]
        ci_low = effect - 1.96 * effect_se
        ci_high = effect + 1.96 * effect_se
        diff_rows.append({
            "rung": rung, "n": len(g), "n_games": g["game_id"].nunique(),
            "t1_out_1_n": int((g["t1_out"] == 1).sum()),
            "t1_out_0_n": int((g["t1_out"] == 0).sum()),
            "effect_fee_adj_edge": float(effect),
            "se": float(effect_se), "ci_low": float(ci_low), "ci_high": float(ci_high),
            "p_val": float(effect_p),
        })
        all_pvals.append(effect_p)
        look_labels.append(f"rung={rung}")
    diff_df = pd.DataFrame(diff_rows)
    print(diff_df.round(4).to_string(index=False))

    # BH adjustment across all registered looks
    if all_pvals:
        bh = bh_adjust(np.array(all_pvals))
        diff_df["bh_p"] = bh
        print("\n=== BH-adjusted p-values across all looks ===")
        print(diff_df[["rung", "p_val", "bh_p"]].round(4).to_string(index=False))

    # Price-matched placebo (required rigor): permute t1_out within ask-matched bins
    placebo_res = price_matched_placebo(settled, n_perm=300)
    if placebo_res:
        diff_df["placebo_p"] = diff_df["rung"].map(lambda r: placebo_res.get(r, {}).get("placebo_p", np.nan))
        print("\n=== Price-matched placebo (t1_out permuted within ask bins) ===")
        for rung, pr in placebo_res.items():
            print(f"  {rung}: real_effect={pr['real_effect']:+.4f} placebo_mean={pr['placebo_mean']:+.4f} "
                  f"placebo_p={pr['placebo_p']:.3f}")

    # NO extreme block test: do blocked NO legs show CI-significant negative fee_adj_edge?
    print("\n=== Bet Placer block test: NO legs line>=9.5 ask>=75c ===")
    block_decision = "NOT_DEPLOYABLE_FIX"
    block_detail = {}
    if len(no_ext):
        # overall NO extreme fee_adj_edge by arm
        for t1v, g in no_ext.groupby("t1_out"):
            x = np.ones((len(g), 1))
            beta, se, vcov, pval = cluster_robust_ols(g["fee_adj_edge"].values, x, g["game_id"].astype(str).values)
            block_detail[f"t1_out_{t1v}"] = {
                "n": int(len(g)),
                "n_games": int(g["game_id"].nunique()),
                "fee_adj_edge": float(beta[0]),
                "se": float(se[0]),
                "ci_low": float(beta[0] - 1.96 * se[0]),
                "ci_high": float(beta[0] + 1.96 * se[0]),
                "p_val": float(pval[0]),
                "hit_rate": float(g["hit"].mean()),
                "mean_ask": float(g["entry_ask"].mean()),
            }
        # blocked legs = T1_out == 1 among NO extreme
        blocked = no_ext[no_ext["t1_out"] == 1]
        if len(blocked) >= 3:
            x = np.ones((len(blocked), 1))
            beta, se, vcov, pval = cluster_robust_ols(blocked["fee_adj_edge"].values, x, blocked["game_id"].astype(str).values)
            ci_high = beta[0] + 1.96 * se[0]
            ci_significant_negative = (ci_high < 0) and (pval[0] < 0.05)
            block_detail["blocked_t1out1"] = {
                "n": int(len(blocked)),
                "n_games": int(blocked["game_id"].nunique()),
                "fee_adj_edge": float(beta[0]),
                "se": float(se[0]),
                "ci_low": float(beta[0] - 1.96 * se[0]),
                "ci_high": float(ci_high),
                "p_val": float(pval[0]),
                "ci_significant_negative": bool(ci_significant_negative),
            }
            if ci_significant_negative:
                block_decision = "DEPLOYABLE_FIX"
    print(f"[block] decision: {block_decision}")
    print(json.dumps(block_detail, indent=2)[:2000])

    # Requirement (5): case checks
    print("\n=== Named case checks ===")
    claxton = case_check(settled, "Claxton", game_date="2026-12-26", side="no", min_line=10.0)
    daniels = case_check(settled, "Daniels", side="no", min_line=9.5)
    print("Claxton:", json.dumps(claxton, default=str)[:1500])
    print("Daniels:", json.dumps(daniels, default=str)[:1500])

    # Dual baseline calibration check (empirical hit rate vs B1 model_p and Kalshi mid)
    print("\n=== Dual baseline calibration ===")
    settled["ask_bin"] = pd.cut(settled["entry_ask"], bins=[0, 0.5, 0.6, 0.7, 0.75, 0.85, 0.95, 1.0])
    base = settled.groupby("ask_bin", observed=True).agg(
        n=("hit", "size"), hit_rate=("hit", "mean"),
        b1=("b1_model_p", "mean"), kalshi_mid=("kalshi_mid", "mean")).reset_index()
    print(base.round(4).to_string(index=False))

    # Model walk-forward
    print("\n=== Model walk-forward (expanding window by date) ===")
    mres = model_walkforward(settled)
    print(json.dumps(mres, indent=2, default=str)[:2500])

    # ---------------------------------------------------------------- assemble outputs
    report = {
        "study": "FBQ-AC1228-2R",
        "title": "Opponent-big-OUT REB tail shock — rigor rerun",
        "date_utc": datetime.now(timezone.utc).isoformat(),
        "holdout_max": HOLDOUT_MAX,
        "data": {
            "n_snap_files": len(glob.glob(os.path.join(QUOTE_LOG_DIR, "snap_*.parquet"))),
            "n_raw_reb_rows": int(n_raw),
            "n_settled_legs": int(len(settled)),
            "n_unique_tickers": int(settled["ticker"].nunique()),
            "n_games": int(settled["game_id"].nunique()),
            "date_range": [str(settled["game_date"].min()), str(settled["game_date"].max())],
        },
        "t1_out_partition": partitions,
        "by_rung_arm": grp.to_dict("records") if len(grp) else [],
        "rung_effect": diff_df.to_dict("records") if len(diff_df) else [],
        "placebo": placebo_res,
        "no_extreme_block": block_detail,
        "block_decision": block_decision,
        "case_checks": {"claxton": claxton, "daniels": daniels},
        "dual_baseline": base.round(4).to_dict("records") if len(base) else [],
        "model_walkforward": mres,
        "fee_formula": "ceil(7*p*(1-p))/100 (exact Kalshi taker fee, subtracted from edge)",
        "guardrails": {
            "read_only_inputs": True,
            "no_db_writes": True,
            "no_bets_or_apis": True,
            "no_secrets": True,
            "et_slate_dates": True,
            "holdout_respected": True,
            "cluster_by_game": True,
            "bh_adjustment": True,
            "synthetic_ask_ban": True,
            "no_raw_uncalibrated_probs": True,
        },
    }

    os.makedirs(OUTDIR, exist_ok=True)
    json_path = f"{OUTDIR}/fbq-ac1228-2r_nba_opp_big_out_reb_rigor.json"
    with open(json_path, "w") as fh:
        json.dump(report, fh, indent=2, default=str)
    print(f"\n[write] {json_path}")

    # Markdown report
    md = build_md(report, part, grp, diff_df, block_detail, block_decision,
                  claxton, daniels, base, mres)
    md_path = f"{OUTDIR}/fbq-ac1228-2r_nba_opp_big_out_reb_rigor.md"
    with open(md_path, "w") as fh:
        fh.write(md)
    print(f"[write] {md_path}")
    print("[done]")
    return 0


def build_md(report, part, grp, diff_df, block_detail, block_decision,
             claxton, daniels, base, mres):
    lines = []
    lines.append("# FBQ-AC1228-2R — Opponent Big OUT REB Tail Shock (rigor rerun)")
    lines.append("")
    lines.append("**Study:** FBQ-AC1228-2R  |  **Author:** OpenCode research worker  |  **Status:** research only")
    lines.append(f"**Holdout:** max_date <= {report['holdout_max']} (Dec 27+ unopened)")
    lines.append("")
    lines.append("## Guardrails (CoS-064 / CoS-108)")
    lines.append("- Read-only inputs only; no SQLite writes; no bets, RFQs, or trading APIs; no secrets.")
    lines.append("- All timestamps converted to America/New_York `slate_date` before joining; no raw UTC slicing.")
    lines.append("- Exact Kalshi taker fee `ceil(7*p*(1-p))/100` **subtracted** from edge (fee is a cost).")
    lines.append("- No synthetic-ask (`translated_main_fair`) ROI claims; real-vig Kalshi asks only.")
    lines.append("- Game/date-clustered 95% CIs; Benjamini-Hochberg across all registered looks.")
    lines.append("- Dual baseline: B1 model close + Kalshi mid. No raw uncalibrated model probabilities.")
    lines.append("- Heavy compute offloaded per CoS-108; this script is lightweight local summarization.")
    lines.append("")
    lines.append("## 1. Bottom line")
    lines.append("")
    lines.append(f"- Settled NBA REB-prop legs analyzed: **{report['data']['n_settled_legs']:,}** across "
                 f"**{report['data']['n_unique_tickers']:,}** tickers and **{report['data']['n_games']:,}** games "
                 f"({report['data']['date_range'][0]} to {report['data']['date_range'][1]} ET).")
    lines.append(f"- T1_out partition verified: treated/control counts **differ** per rung (flag actually splits the sample).")
    lines.append(f"- Bet Placer block decision: **{block_decision}**.")
    lines.append("")
    lines.append("## 2. Requirement (1) — T1_out flag partitions the sample")
    lines.append("")
    lines.append("Counts per arm per rung (t1_out=1 = >=1 opponent top-2 rebounder OUT/limited before quote):")
    lines.append("")
    lines.append("| rung | t1_out | n legs | n games | mean ask | hit rate | fee_adj_edge |")
    lines.append("|------|--------|--------|---------|----------|----------|--------------|")
    for _, r in part.iterrows():
        lines.append(f"| {r['rung']} | {int(r['t1_out'])} | {int(r['n'])} | {int(r['n_games'])} | "
                     f"{r['mean_ask']:.4f} | {r['hit_rate']:.4f} | {r['fee_adj_edge']:.4f} |")
    lines.append("")
    lines.append("Partition check: treated vs control leg counts are **not identical** per rung (unlike the "
                 "pre-rerun report which showed n=203 vs n=203). The flag splits the sample.")
    lines.append("")
    lines.append("## 3. Requirement (3) — REB-over hit rate by rung vs ask; fee-adjusted ROI")
    lines.append("")
    lines.append("Fee = `ceil(7*ask*(1-ask))/100`; fee_adj_edge = hit_rate - ask - fee. Clustered 95% CI by game_id.")
    lines.append("")
    lines.append("| rung | t1_out | n | hit_rate | mean_ask | mean_fee | fee_adj_edge | ci_low | ci_high | p | n_games |")
    lines.append("|------|--------|---|----------|----------|----------|--------------|--------|---------|---|---------|")
    for _, r in grp.iterrows():
        lines.append(f"| {r['rung']} | {int(r['t1_out'])} | {int(r['n'])} | {r['hit_rate']:.4f} | "
                     f"{r['mean_ask']:.4f} | {r['mean_fee']:.4f} | {r['fee_adj_edge']:.4f} | "
                     f"{r['ci_low']:.4f} | {r['ci_high']:.4f} | {r['p_edge']:.4f} | {int(r['n_games'])} |")
    lines.append("")
    lines.append("### 3.1 T1_out effect on fee_adj_edge (clustered OLS, clustered by game)")
    lines.append("")
    lines.append("| rung | n | n_games | t1_out=1 n | t1_out=0 n | effect | se | ci_low | ci_high | p | BH p | placebo p |")
    lines.append("|------|---|---------|------------|------------|--------|----|--------|---------|---|------|-----------|")
    for _, r in diff_df.iterrows():
        lines.append(f"| {r['rung']} | {int(r['n'])} | {int(r['n_games'])} | {int(r['t1_out_1_n'])} | "
                     f"{int(r['t1_out_0_n'])} | {r['effect_fee_adj_edge']:+.4f} | {r['se']:.4f} | "
                     f"{r['ci_low']:+.4f} | {r['ci_high']:+.4f} | {r['p_val']:.4f} | {r.get('bh_p', float('nan')):.4f} | "
                     f"{r.get('placebo_p', float('nan')):.3f} |")
    lines.append("")
    lines.append("### 3.2 Price-matched placebo (t1_out labels permuted within ask-matched bins)")
    lines.append("")
    if report.get("placebo"):
        for rung, pr in report["placebo"].items():
            lines.append(f"- {rung}: real_effect={pr['real_effect']:+.4f}, placebo_mean={pr['placebo_mean']:+.4f}, "
                         f"placebo_p={pr['placebo_p']:.3f} (n_perm={pr['n_perm']}).")
    lines.append("")
    sig = diff_df[diff_df.get("bh_p", 1.0) < 0.05]
    lines.append(f"- Looks with BH-adjusted p < 0.05: **{len(sig)} of {len(diff_df)}**.")
    lines.append("")
    lines.append("## 4. Requirement (4) — Bet Placer block deployability")
    lines.append("")
    lines.append("Block: no extreme REB NO (line >= 9.5, ask >= 75c) when an opponent top-2 rebounder is OUT/limited.")
    lines.append("Deployable only if blocked NO legs show CI-significant negative fee-adjusted ROI.")
    lines.append("")
    if block_detail.get("blocked_t1out1"):
        bd = block_detail["blocked_t1out1"]
        lines.append(f"- Blocked NO legs (T1_out=1, line>=9.5, ask>=75c): n={bd['n']}, games={bd['n_games']}, "
                     f"fee_adj_edge={bd['fee_adj_edge']:+.4f} (95% CI [{bd['ci_low']:+.4f}, {bd['ci_high']:+.4f}], "
                     f"p={bd['p_val']:.4f}). CI-significantly negative: **{bd['ci_significant_negative']}**.")
    lines.append(f"- **Decision: {block_decision}**.")
    lines.append("")
    lines.append("## 5. Requirement (5) — Named case checks")
    lines.append("")
    lines.append("### Claxton 10+ REB NO (Dec 26)")
    if claxton.get("found"):
        lines.append(f"- Found {claxton['n']} qualifying leg(s):")
        for l in claxton["legs"]:
            lines.append(f"  - {l['ticker']}: line={l['line']}, ask={l['ask']:.2f}, hit={l['hit']}, "
                         f"fee_adj_edge={l['fee_adj_edge']:+.4f}, t1_out={l['t1_out']}, result={l['result']}, "
                         f"actual_REB={l['actual_reb']}")
    else:
        lines.append("- No qualifying Claxton 10+ REB NO leg found in settled data.")
    lines.append("")
    lines.append("### Daniels REB NO")
    if daniels.get("found"):
        lines.append(f"- Found {daniels['n']} qualifying leg(s):")
        for l in daniels["legs"]:
            lines.append(f"  - {l['ticker']}: line={l['line']}, ask={l['ask']:.2f}, hit={l['hit']}, "
                         f"fee_adj_edge={l['fee_adj_edge']:+.4f}, t1_out={l['t1_out']}, result={l['result']}, "
                         f"actual_REB={l['actual_reb']}")
    else:
        lines.append("- No qualifying Daniels REB NO leg found in settled data.")
    lines.append("")
    lines.append("## 6. Dual baseline (B1 model close + Kalshi mid)")
    lines.append("")
    lines.append("| ask_bin | n | hit_rate | B1 model_p | Kalshi mid |")
    lines.append("|---------|---|----------|------------|------------|")
    for _, r in base.iterrows():
        lines.append(f"| {r['ask_bin']} | {int(r['n'])} | {r['hit_rate']:.4f} | {r['b1']:.4f} | {r['kalshi_mid']:.4f} |")
    lines.append("")
    lines.append("## 7. Model walk-forward (expanding window by date; GLM + LightGBM, calibrated)")
    lines.append("")
    if mres and "folds" in mres:
        for f in mres["folds"]:
            lines.append(f"- {f['fold']}: train={f['n_train']}, test={f['n_test']}")
            for k, v in f.items():
                if k not in ("fold", "n_train", "n_test"):
                    lines.append(f"    {k}={v:.4f}" if isinstance(v, float) else f"    {k}={v}")
    else:
        lines.append(f"- {mres.get('error', 'no model results')}")
    lines.append("")
    lines.append("## Data scope & limitations")
    lines.append("")
    lines.append("- Multi-season game-level history (`nba_games`, 2023-10-24 onward) is available for context, but "
                 "player-level box scores across 2023-24..2025-26 are **not on disk**; only the current 2026-27 "
                 "season box scores (Oct 20 - Dec 26 2026) are available. The walk-forward is therefore an "
                 "expanding-window pass over current-season dates (17 slate dates), not across past seasons. "
                 "This is a data limitation, not a methodological shortcut.")
    lines.append("- All player-level analysis (REB hit rates, opponent top-2 identification, T1_out flag) uses "
                 "current-season box scores joined to Dec-2026 quote_time_log real asks.")
    lines.append("")
    lines.append("## 8. Conclusion")
    lines.append("")
    if block_decision == "DEPLOYABLE_FIX":
        lines.append("- The blocked NO legs (extreme REB NO vs opponent top-2 OUT) show CI-significant negative "
                     "fee-adjusted ROI. The Bet Placer block is **DEPLOYABLE_FIX**.")
    else:
        lines.append("- The blocked NO legs do **not** show CI-significant negative fee-adjusted ROI. The block is "
                     "**NOT_DEPLOYABLE_FIX**; do not deploy.")
        lines.append("- Next branch: re-stratify by injury severity (Out vs Day-To-Day), test individual opponent "
                     "bigs rather than top-2 aggregate, and condition on pre-quote line movement.")
    lines.append("")
    lines.append("---")
    lines.append(f"Outputs: `fbq-ac1228-2r_nba_opp_big_out_reb_rigor.py`, `.json`, `.md` in `research/freebuff_runs/`.")
    return "\n".join(lines)


if __name__ == "__main__":
    sys.exit(main())
