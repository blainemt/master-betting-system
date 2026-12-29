#!/usr/bin/env python3
"""GH-031: Injury status-change / news-arrival features vs Kalshi ask drift.

Research only. Read-only inputs (derived CSV/parquet under AGENT37_INPUT_DIR).
Walk-forward: train ET slate 2026-12-03..12-10, test 2026-12-11..12-27.
Ask-only recalibration (logit) vs ask+injury/news features, date-clustered
bootstrap CIs, BH/Holm over the pre-registered feature grid, time-matched
placebo, taker ROI with exact ceil fee (no maker claim; FBQ-400 shadow_sim
adverse-selection reported separately as a guardrail).

Pre-registered features (as-of quote_time, UTC -> ET slate_date):
  injury_churn_6h, any_starter_out_at_quote (contracted-player Out + starter
  proxy from box history), news_to_quote_minutes (latest status-change event
  for either team), lineup_confirmed_flag (lineup run started_at <= quote).
"""
import json
import math
import os
import re
from pathlib import Path

import numpy as np
import pandas as pd

INPUT_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", "research/freebuff_runs/gh031_work/input_clean"))
if not (INPUT_DIR / "results_compact.csv").exists() and (INPUT_DIR / "input_clean" / "results_compact.csv").exists():
    INPUT_DIR = INPUT_DIR / "input_clean"
OUTPUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", "research/freebuff_runs/gh031_work/out_local"))
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(20261228)

TEAM_NAME2ABBR = {
    "Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN",
    "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE",
    "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET",
    "Golden State Warriors": "GSW", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
    "Los Angeles Clippers": "LAC", "LA Clippers": "LAC", "Los Angeles Lakers": "LAL",
    "Memphis Grizzlies": "MEM", "Miami Heat": "MIA", "Milwaukee Bucks": "MIL",
    "Minnesota Timberwolves": "MIN", "New Orleans Pelicans": "NOP", "New York Knicks": "NYK",
    "Oklahoma City Thunder": "OKC", "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI",
    "Phoenix Suns": "PHX", "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC",
    "San Antonio Spurs": "SAS", "Toronto Raptors": "TOR", "Utah Jazz": "UTA",
    "Washington Wizards": "WAS",
}
# Kalshi three-letter codes observed in tickers (superset; validated by counts).
TEAM_CODES = set(TEAM_NAME2ABBR.values()) | {"GS", "PHO", "UTAH", "SA", "NO", "NY", "OKLA"}

def taker_fee(p):
    p = np.clip(np.asarray(p, dtype=float), 0, 1)
    return np.ceil(0.07 * p * (1 - p) * 100 - 1e-12) / 100.0

def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))

def sigmoid(x):
    return 1 / (1 + np.exp(-np.asarray(x, dtype=float)))

def brier(y, p):
    return float(np.mean((np.asarray(y) - np.asarray(p)) ** 2))

def logloss(y, p):
    p = np.clip(np.asarray(p, dtype=float), 1e-9, 1 - 1e-9)
    y = np.asarray(y, dtype=float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def bh_holm(pvals):
    """BH adjusted q and Holm adjusted p for a dict name->p."""
    names = list(pvals)
    ps = np.array([pvals[n] for n in names], dtype=float)
    m = len(ps)
    order = np.argsort(ps)
    ranked = ps[order]
    bh = ranked * m / (np.arange(1, m + 1))
    bh = np.minimum.accumulate(bh[::-1])[::-1]
    bh = np.clip(bh, 0, 1)
    holm = ranked * (m - np.arange(m))
    holm = np.maximum.accumulate(holm)
    holm = np.clip(holm, 0, 1)
    out = {}
    for i, idx in enumerate(order):
        out[names[idx]] = {"p_raw": float(ranked[i]), "q_BH": float(bh[i]), "p_Holm": float(holm[i])}
    return out

def parse_ticker(t):
    """Return (datecode, away3, home3, suffix) or Nones."""
    try:
        parts = t.split("-")
        seg = parts[1]  # e.g. 26DEC08BOSATL
        datecode, teams = seg[:7], seg[7:13]
        suffix = parts[2] if len(parts) > 2 else ""
        return datecode, teams[:3], teams[3:6], suffix
    except Exception:
        return None, None, None, ""

def surname_from_suffix(suffix):
    # Kalshi player code = TEAM(3) + FIRST-INITIAL(1) + LASTNAME + JERSEY#
    # e.g. BOSPGEORGE13 -> GEORGE, DENJMURRAY27 -> MURRAY
    s = re.sub(r"[^A-Z]", "", str(suffix).upper())
    if len(s) > 4 and s[:3] in TEAM_CODES:
        s = s[4:]
    s = re.sub(r"(JR|SR|III|II|IV)$", "", s)
    return s if s else None

def main():
    meta = {"input_dir": str(INPUT_DIR)}
    # ---- results ---------------------------------------------------------
    res = pd.read_csv(INPUT_DIR / "results_compact.csv")
    res_fin = res[res["status"] == "finalized"].copy()
    res_fin = res_fin[res_fin["result"].isin(["yes", "no"])]
    result_map = dict(zip(res_fin["ticker"], res_fin["result"]))
    meta["results_finalized"] = int(len(res_fin))

    # ---- injury timeline / events ---------------------------------------
    inj = pd.read_csv(INPUT_DIR / "injury_timeline.csv", parse_dates=["file_ts_utc", "injury_date_utc"])
    inj["abbr"] = inj["team_name"].map(TEAM_NAME2ABBR)
    meta["injury_rows"] = int(len(inj))
    meta["injury_files"] = int(inj["file_ts_utc"].nunique())
    inj = inj.dropna(subset=["abbr"]).sort_values(["file_ts_utc", "abbr", "athlete_id"])
    # status-change events between consecutive snapshots per (abbr, athlete)
    inj["prev_status"] = inj.groupby(["abbr", "athlete_id"])["status"].shift(1)
    ev_status = inj[inj["prev_status"].notna() & (inj["prev_status"] != inj["status"])].copy()
    # presence-flip events: athlete enters/leaves the injured list for a team
    # between consecutive snapshots (ESPN statuses are sticky; entry = news,
    # exit = cleared/returned). Union with status changes, deduped.
    flip_rows = []
    for abbr, g in inj.groupby("abbr"):
        snaps = sorted(g["file_ts_utc"].unique())
        prev = None
        for ts in snaps:
            cur = set(g.loc[g["file_ts_utc"] == ts, "athlete_id"].astype(str))
            if prev is not None:
                for aid in cur.symmetric_difference(prev):
                    flip_rows.append({"event_ts": ts, "abbr": abbr, "athlete_id": aid})
            prev = cur
    ev_flip = pd.DataFrame(flip_rows)
    ev_parts = []
    if len(ev_status):
        ev_parts.append(ev_status.rename(columns={"file_ts_utc": "event_ts"})[["event_ts", "abbr", "athlete_id"]])
    if len(ev_flip):
        ev_parts.append(ev_flip[["event_ts", "abbr", "athlete_id"]])
    ev = (pd.concat(ev_parts, ignore_index=True).drop_duplicates()
          if ev_parts else pd.DataFrame(columns=["event_ts", "abbr", "athlete_id"]))
    # as-of state tables: keep full timeline for merge_asof-like lookup via searchsorted
    inj_ts = inj["file_ts_utc"].values.astype("datetime64[ns]").astype(np.int64)
    ev_by_team = {}
    for abbr, g in ev.groupby("abbr"):
        ev_by_team.setdefault(abbr, []).append(g["event_ts"].values.astype("datetime64[ns]").astype(np.int64))
    for abbr in ev_by_team:
        ev_by_team[abbr] = np.sort(np.concatenate(ev_by_team[abbr]))
    all_ev_ts = np.sort(ev["event_ts"].values.astype("datetime64[ns]").astype(np.int64)) if len(ev) else np.array([], dtype=np.int64)
    ev_ts_by_team_name = {}
    # state lookup structures: per abbr, sorted rows
    state_by_team = {}
    for abbr, g in inj.groupby("abbr"):
        state_by_team[abbr] = (
            g["file_ts_utc"].values.astype("datetime64[ns]").astype(np.int64),
            g["last_name_upper"].astype(str).values,
            g["status"].astype(str).values,
        )
    meta["status_change_events"] = int(len(ev))

    lineup = pd.read_csv(INPUT_DIR / "lineup_times.csv", parse_dates=["started_at_utc", "finished_at_utc"])
    lineup_ts = np.sort(lineup["started_at_utc"].values.astype("datetime64[ns]").astype(np.int64)) if len(lineup) else np.array([], dtype=np.int64)
    lineup_day_ts = {str(d): int(t) for d, t in zip(lineup["day"], lineup["started_at_utc"].values.astype("datetime64[ns]").astype(np.int64))}

    # ---- box: starter proxy + DNP ----------------------------------------
    box = pd.read_parquet(INPUT_DIR / "nba_box_player_games.parquet")
    games = pd.read_parquet(INPUT_DIR / "nba_games.parquet")
    box["lname"] = box["player"].astype(str).str.upper().str.split().str[-1].str.replace(r"[^A-Z]", "", regex=True)
    box["date"] = pd.to_datetime(box["date"])
    starter_keys = set(zip(box.loc[box["starter"] == True, "team"].astype(str), box.loc[box["starter"] == True, "lname"].astype(str)))
    dnp_keys = set()  # (game_id, lname)
    try:
        dnp_keys = set(zip(box.loc[box["dnp"] == True, "game_id"].astype(str), box.loc[box["dnp"] == True, "lname"].astype(str)))
    except Exception:
        pass
    game_key2gid = {}
    try:
        gg = games.copy()
        gg["date"] = pd.to_datetime(gg["date"]).dt.strftime("%Y-%m-%d")
        for _, r in gg.iterrows():
            game_key2gid[(str(r["date"]), str(r["away"]), str(r["home"]))] = str(r["gid"])
            game_key2gid[(str(r["date"]), str(r["home"]), str(r["away"]))] = str(r["gid"])
    except Exception:
        pass

    # ---- snapshots --------------------------------------------------------
    snap = pd.read_parquet(INPUT_DIR / "kalshi_pregame_snapshots.parquet")
    meta["snapshots_rows_total"] = int(len(snap))
    snap = snap[(snap["sport"] == "NBA") & (snap["pregame"] == True)].copy()
    snap["quote_time"] = pd.to_datetime(snap["snapshot_id"], format="%Y%m%dT%H%MZ", utc=True, errors="coerce")
    snap["game_start"] = pd.to_datetime(snap["game_start_utc"], utc=True, errors="coerce")
    miss = snap["quote_time"].isna()
    snap.loc[miss, "quote_time"] = snap.loc[miss, "game_start"] - pd.to_timedelta(snap.loc[miss, "minutes_to_tip"], unit="m")
    snap["slate_date"] = snap["game_start"].dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    snap["spread"] = snap["ask"] - snap["bid"]
    snap["result"] = snap["ticker"].map(result_map)
    parsed = snap["ticker"].map(parse_ticker)
    snap["away_code"] = [p[1] for p in parsed]
    snap["home_code"] = [p[2] for p in parsed]
    snap["suffix"] = [p[3] for p in parsed]
    snap["surname"] = snap["suffix"].map(surname_from_suffix)
    snap["y"] = np.where(snap["side"] == "yes", (snap["result"] == "yes").astype(float),
                         (snap["result"] == "no").astype(float))
    snap["fee"] = taker_fee(snap["ask"].values)
    snap["pnl_taker"] = snap["y"] * 1.0 - snap["ask"] - snap["fee"]
    snap["cost_taker"] = snap["ask"] + snap["fee"]

    f = snap[(snap["spread"] <= 0.05) & (snap["ask"] >= 0.05) & (snap["ask"] <= 0.97)
             & snap["result"].notna() & (snap["slate_date"] >= "2026-12-03") & (snap["slate_date"] <= "2026-12-27")].copy()
    meta["panel_rows_after_filters"] = int(len(f))
    meta["panel_settled_et_dates"] = int(f["slate_date"].nunique())
    meta["panel_tickers"] = int(f["ticker"].nunique())
    meta["series_counts"] = f["series"].value_counts().head(15).to_dict()
    meta["unmatched_team_code_frac"] = float(((~f["away_code"].isin(TEAM_CODES)) | (~f["home_code"].isin(TEAM_CODES))).mean())

    # ---- features (as-of quote_time) --------------------------------------
    qt = f["quote_time"].values.astype("datetime64[ns]").astype(np.int64)
    churn = np.zeros(len(f)); news_min = np.full(len(f), 1440.0)
    team_out = np.zeros(len(f)); player_out = np.zeros(len(f)); has_player = np.zeros(len(f))
    ev_all = all_ev_ts
    times_by_team = {a: v[0] for a, v in state_by_team.items()}
    for abbr in set(f["away_code"]) & set(state_by_team):
        pass  # vectorised below per team-pair via searchsorted on events
    # churn + news delta per row (searchsorted on team event arrays)
    away = f["away_code"].astype(str).values; home = f["home_code"].astype(str).values
    for i in range(len(f)):
        c = 0; latest = None
        for ab in (away[i], home[i]):
            arr = ev_by_team.get(ab)
            if arr is not None and len(arr):
                hi = int(np.searchsorted(arr, qt[i], side="right"))
                lo = int(np.searchsorted(arr, qt[i] - 6 * 3600 * 10**9, side="right"))
                c += hi - lo
                if hi > 0:
                    latest = arr[hi - 1] if latest is None else max(latest, arr[hi - 1])
        churn[i] = c
        if latest is not None:
            news_min[i] = min((qt[i] - latest) / 6e10, 1440.0)
    f["injury_churn_6h"] = churn
    f["news_to_quote_minutes"] = news_min
    # team-level Out counts + contracted-player Out (as-of state per team)
    surnames = f["surname"].astype(object).values
    for abbr, (ts_arr, names_arr, status_arr) in state_by_team.items():
        # rows where this team is away or home; use latest snapshot <= qt per row via searchsorted on unique ts
        uniq_ts = np.unique(ts_arr)
        idx_by_ts = {}
        # build per-ts dict lazily only for needed timestamps (vectorised cheaps: iterate unique quote snapshots)
        mask = (away == abbr) | (home == abbr)
        if not mask.any():
            continue
        # for each distinct quote_time in mask, state = rows at largest ts <= qt
        qvals = np.unique(qt[mask])
        pos = np.searchsorted(uniq_ts, qvals, side="right") - 1
        for qv, p in zip(qvals, pos):
            if p < 0:
                continue
            rows_m = mask & (qt == qv)
            sel = ts_arr == uniq_ts[p]
            outs = int((status_arr[sel] == "Out").sum())
            team_out[rows_m] += 0 if (away[rows_m][0] == abbr and home[rows_m][0] == abbr) else outs
            # player Out: surname matches an Out athlete on this team (or either team handled per abbr loop)
            sn = surnames[rows_m]
            out_names = set(names_arr[sel & (status_arr == "Out")].tolist())
            for j, idx in enumerate(np.where(rows_m)[0]):
                s = surnames[idx]
                if s:
                    has_player[idx] = 1.0
                    if s in out_names:
                        player_out[idx] = 1.0
    f["team_out_count"] = team_out
    f["player_out"] = player_out
    f["has_player"] = has_player
    # starter proxy: Out player who has ever started in box history (any date < slate handled coarsely by full-history set)
    f["any_starter_out_at_quote"] = np.where(
        f["has_player"] == 1,
        np.where((f["player_out"] == 1) & f.apply(lambda r: (str(r["away_code"]) if str(r["surname"]) else "", str(r["surname"]))[0] != "", axis=1), 1.0, 0.0),
        0.0)
    # refine starter proxy with box set (team from suffix prefix)
    def _starter(row):
        if row["player_out"] != 1 or not row["surname"]:
            return 0.0
        suf = re.sub(r"[^A-Z]", "", str(row["suffix"]).upper())
        team = suf[:3] if len(suf) >= 3 else ""
        return 1.0 if (team, str(row["surname"])) in starter_keys else 0.0
    f["any_starter_out_at_quote"] = f.apply(_starter, axis=1)
    f["lineup_confirmed_flag"] = [1.0 if (str(d) in lineup_day_ts and lineup_day_ts[str(d)] <= int(t)) else 0.0
                                  for d, t in zip(f["slate_date"], qt)]
    f["logit_ask"] = logit(f["ask"].values)
    f["log_news_minutes"] = np.log1p(f["news_to_quote_minutes"].values)
    f["minutes_to_tip_bin"] = pd.qcut(f["minutes_to_tip"], 10, labels=False, duplicates="drop")

    # DNP exclusion (best effort via games date+teams -> gid -> box dnp)
    dnp_mask = np.zeros(len(f), dtype=bool)
    if game_key2gid and dnp_keys:
        keys = list(zip(f["slate_date"].astype(str), f["away_code"].astype(str), f["home_code"].astype(str)))
        for i, k in enumerate(keys):
            gid = game_key2gid.get(k)
            s = surnames[i]
            if gid and s and (gid, s) in dnp_keys:
                dnp_mask[i] = True
    meta["dnp_excluded"] = int(dnp_mask.sum())
    f = f[~dnp_mask].copy()
    meta["panel_rows_after_dnp"] = int(len(f))
    meta["feature_means"] = {c: float(f[c].mean()) for c in
                             ["injury_churn_6h", "any_starter_out_at_quote", "news_to_quote_minutes",
                              "lineup_confirmed_flag", "team_out_count", "player_out", "has_player"]}
    meta["surname_match_frac"] = float((f["has_player"] == 1).mean())

    # ---- walk-forward fit/test ---------------------------------------------
    train = f[(f["slate_date"] >= "2026-12-03") & (f["slate_date"] <= "2026-12-10")].copy()
    test = f[(f["slate_date"] >= "2026-12-11") & (f["slate_date"] <= "2026-12-27")].copy()
    meta["train_rows"] = int(len(train)); meta["test_rows"] = int(len(test))
    meta["train_dates"] = sorted(train["slate_date"].unique().tolist())
    meta["test_dates"] = sorted(test["slate_date"].unique().tolist())

    from sklearn.linear_model import LogisticRegression
    def fit_predict(tr, te, cols):
        m = LogisticRegression(C=1.0, max_iter=1000)
        m.fit(tr[cols].values, tr["y"].values)
        return m.predict_proba(te[cols].values)[:, 1], m

    grids = {
        "ask_only": ["logit_ask"],
        "plus_churn": ["logit_ask", "injury_churn_6h"],
        "plus_starter_out": ["logit_ask", "any_starter_out_at_quote"],
        "plus_news_minutes": ["logit_ask", "log_news_minutes"],
        "plus_lineup": ["logit_ask", "lineup_confirmed_flag"],
        "full": ["logit_ask", "injury_churn_6h", "any_starter_out_at_quote", "log_news_minutes", "lineup_confirmed_flag", "team_out_count"],
    }
    results = {"raw_ask": {"brier": brier(test["y"], test["ask"]), "logloss": logloss(test["y"], test["ask"])}}
    preds = {}
    models = {}
    for name, cols in grids.items():
        p, m = fit_predict(train, test, cols)
        preds[name] = p; models[name] = m
        results[name] = {"brier": brier(test["y"], p), "logloss": logloss(test["y"], p),
                         "coef": [float(c) for c in m.coef_[0]], "intercept": float(m.intercept_[0])}
    # taker ROI (buy when model p > ask + fee breakeven approx: p*(1) - ask - fee > 0)
    for name in ["ask_only", "full"]:
        p = preds[name]
        ev = p - test["ask"].values - test["fee"].values
        sel = ev > 0
        pnl = float(test["pnl_taker"].values[sel].sum()) if sel.any() else 0.0
        cost = float(test["cost_taker"].values[sel].sum()) if sel.any() else 0.0
        results[name]["taker_roi"] = {"n_bets": int(sel.sum()), "pnl": pnl, "cost": cost,
                                      "roi": (pnl / cost if cost > 0 else None)}
    # baseline taker always-buy contracted side at ask
    results["raw_ask"]["taker_roi_always_buy"] = float(test["pnl_taker"].sum() / test["cost_taker"].sum())

    # date-clustered bootstrap for delta logloss (feature model - ask_only)
    dates = np.array(sorted(test["slate_date"].unique()))
    by_date = {d: np.where(test["slate_date"].values == d)[0] for d in dates}
    y_te = test["y"].values
    def boot_delta(pa, pb, B=1000):
        d_l, d_b = [], []
        la = np.array([-(y * math.log(max(pp, 1e-9)) + (1 - y) * math.log(max(1 - pp, 1e-9))) for y, pp in zip(y_te, pa)])
        lb = np.array([-(y * math.log(max(pp, 1e-9)) + (1 - y) * math.log(max(1 - pp, 1e-9))) for y, pp in zip(y_te, pb)])
        ba = (y_te - pa) ** 2; bb = (y_te - pb) ** 2
        for _ in range(B):
            samp = rng.choice(dates, size=len(dates), replace=True)
            idx = np.concatenate([by_date[d] for d in samp])
            d_l.append(float(lb[idx].mean() - la[idx].mean()))
            d_b.append(float(bb[idx].mean() - ba[idx].mean()))
        return (float(np.mean(d_l)), float(np.percentile(d_l, 2.5)), float(np.percentile(d_l, 97.5)),
                float(np.mean(d_b)), float(np.percentile(d_b, 2.5)), float(np.percentile(d_b, 97.5)))

    pvals = {}
    boot = {}
    for name in ["plus_churn", "plus_starter_out", "plus_news_minutes", "plus_lineup", "full"]:
        ml, lo_l, hi_l, mb, lo_b, hi_b = boot_delta(preds["ask_only"], preds[name], B=1000)
        boot[name] = {"d_logloss_mean": ml, "d_logloss_ci95": [lo_l, hi_l], "d_brier_mean": mb, "d_brier_ci95": [lo_b, hi_b]}
        # two-sided bootstrap p (fraction crossing 0) -> normal approx on mean/se
        se = (hi_l - lo_l) / (2 * 1.96) if hi_l > lo_l else 1e-9
        from math import erf, sqrt
        z = abs(ml) / se if se > 0 else 0.0
        pvals[name] = float(1 - erf(z / sqrt(2)))
    boot_adj = bh_holm(pvals)
    for k in boot:
        boot[k].update(boot_adj[k])

    # placebo: permute features within (slate_date x minutes decile) on test, apply full model
    feat_cols = ["injury_churn_6h", "any_starter_out_at_quote", "log_news_minutes", "lineup_confirmed_flag", "team_out_count"]
    placebo_deltas = []
    te_p = test.copy().reset_index(drop=True)
    full_model = models["full"]
    base_ll = logloss(y_te, preds["full"])
    grp = te_p.groupby(["slate_date", "minutes_to_tip_bin"]).indices
    for _ in range(100):
        tp = te_p.copy()
        for _, idxs in grp.items():
            if len(idxs) > 1:
                tp.iloc[idxs, [tp.columns.get_loc(c) for c in feat_cols]] = tp.iloc[rng.permutation(idxs)][feat_cols].values
        pp = full_model.predict_proba(tp[["logit_ask"] + feat_cols].values)[:, 1]
        placebo_deltas.append(logloss(y_te, pp))
    placebo = {"full_logloss": base_ll, "placebo_logloss_mean": float(np.mean(placebo_deltas)),
               "placebo_logloss_p95": float(np.percentile(placebo_deltas, 95)),
               "ask_only_logloss": results["ask_only"]["logloss"]}

    # drift: median |ask change to next snapshot same ticker| post-event (<=30m) vs far
    f_sorted = f.sort_values(["ticker", "quote_time"]).copy()
    f_sorted["next_ask"] = f_sorted.groupby(["ticker", "side"])["ask"].shift(-1)
    f_sorted["abs_drift"] = (f_sorted["next_ask"] - f_sorted["ask"]).abs()
    drift = {}
    for lab, m in [("news<=30m", f_sorted["news_to_quote_minutes"] <= 30),
                   ("news_31-360m", (f_sorted["news_to_quote_minutes"] > 30) & (f_sorted["news_to_quote_minutes"] <= 360)),
                   ("news>360m", f_sorted["news_to_quote_minutes"] > 360)]:
        sub = f_sorted[m]
        drift[lab] = {"n": int(sub["abs_drift"].notna().sum()),
                      "median_abs_drift": float(sub["abs_drift"].median()) if sub["abs_drift"].notna().any() else None,
                      "mean_abs_drift": float(sub["abs_drift"].mean()) if sub["abs_drift"].notna().any() else None}

    # maker guardrail (FBQ-400 shadow_sim): fill-conditional adverse selection, NO maker ROI claimed
    maker = {}
    try:
        sh = pd.read_parquet(INPUT_DIR / "shadow_sim.parquet")
        maker["n"] = int(len(sh))
        maker["hit_rate_all"] = float(sh["hit"].mean())
        for col in ["fill_at_L", "fill_at_L_plus_1c"]:
            if col in sh:
                sub = sh[sh[col] == True]
                maker[col] = {"fill_rate": float(sh[col].mean()), "n_fill": int(len(sub)),
                              "E_y_fill": float(sub["hit"].mean()) if len(sub) else None,
                              "adverse_sel_pp": float((sub["hit"].mean() - sh["hit"].mean()) * 100) if len(sub) else None}
    except Exception as e:
        maker["error"] = str(e)

    out = {"meta": meta, "results": results, "bootstrap": boot, "multiplicity": boot_adj,
           "placebo": placebo, "drift": drift, "maker_guardrail": maker,
           "verdict_inputs": {"test_logloss_full_vs_askonly": results["full"]["logloss"] - results["ask_only"]["logloss"],
                              "test_brier_full_vs_askonly": results["full"]["brier"] - results["ask_only"]["brier"]}}
    (OUTPUT_DIR / "gh031_results.json").write_text(json.dumps(out, indent=2, default=str))
    print(json.dumps({"train": len(train), "test": len(test), "test_dates": len(dates),
                      "full_ll": results["full"]["logloss"], "askonly_ll": results["ask_only"]["logloss"],
                      "full_brier": results["full"]["brier"], "askonly_brier": results["ask_only"]["brier"]}, indent=2))

if __name__ == "__main__":
    main()
