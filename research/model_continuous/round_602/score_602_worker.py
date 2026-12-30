#!/usr/bin/env python3
"""Round 602 Agent37 worker: fresh multi-season NFL `game_snapshots`
closing-spread walk-forward (comparator = closing bookmaker consensus, NOT a
Kalshi price).

Reads the uploaded NFL snapshot tape under AGENT37_INPUT_DIR/sport=nfl/,
`nfl_games.csv` under AGENT37_INPUT_DIR/, and prior NFL settled-leg CSVs
under AGENT37_INPUT_DIR/ (legs_dec24.csv, legs_dec28_qtl_nfl_yes.csv) for
settlement-mapper validation. Builds the event-level closing-spread consensus
panel, joins final scores, validates the settlement mapper on prior settled
NFL legs, fits per-fold baseline and challenger logistic models for the 3
pre-registered looks, bootstraps by game cluster, and writes result.json,
panel_602.csv.gz, test_preds_602.csv and meta_602.json to AGENT37_OUTPUT_DIR.
Light memory (reads file by file).
"""
from __future__ import annotations

import glob
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd

EPS = 1e-6
SEED = 20261320
B_BOOT = 2000
SAMPLE_ID = "oa_hist_nfl_gamesnap_spreads_wf_2024_2026"
LOOKS = [
    ("look1_market_move", "move_abs"),
    ("look2_cross_book_dispersion", "disp_close"),
    ("look3_sharp_consensus_gap", "sharp_gap"),
]

NFL_TM = {'Arizona Cardinals': 'ARI', 'Atlanta Falcons': 'ATL', 'Baltimore Ravens': 'BAL', 'Buffalo Bills': 'BUF',
          'Carolina Panthers': 'CAR', 'Chicago Bears': 'CHI', 'Cincinnati Bengals': 'CIN', 'Cleveland Browns': 'CLE',
          'Dallas Cowboys': 'DAL', 'Denver Broncos': 'DEN', 'Detroit Lions': 'DET', 'Green Bay Packers': 'GB',
          'Houston Texans': 'HOU', 'Indianapolis Colts': 'IND', 'Jacksonville Jaguars': 'JAX',
          'Kansas City Chiefs': 'KC', 'Las Vegas Raiders': 'LV', 'Los Angeles Chargers': 'LAC',
          'Los Angeles Rams': 'LA', 'Miami Dolphins': 'MIA', 'Minnesota Vikings': 'MIN',
          'New England Patriots': 'NE', 'New Orleans Saints': 'NO', 'New York Giants': 'NYG',
          'New York Jets': 'NYJ', 'Philadelphia Eagles': 'PHI', 'Pittsburgh Steelers': 'PIT',
          'Seattle Seahawks': 'SEA', 'San Francisco 49ers': 'SF', 'Tampa Bay Buccaneers': 'TB',
          'Tennessee Titans': 'TEN', 'Washington Commanders': 'WAS'}


def sigmoid(z):
    out = np.empty_like(z, dtype=float)
    pos = z >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-z[pos]))
    ez = np.exp(z[~pos])
    out[~pos] = ez / (1.0 + ez)
    return out


def logit(p):
    pc = np.clip(p, EPS, 1.0 - EPS)
    return np.log(pc / (1.0 - pc))


def imp(p):
    p = pd.to_numeric(p, errors="coerce")
    return np.where(p < 0, -p / (100.0 - p), 100.0 / (p + 100.0))


def fit_logistic(X, y, maxiter=100, tol=1e-9):
    X = X.astype(float)
    y = y.astype(float)
    n, k = X.shape
    beta = np.zeros(k)
    ridge = np.full(k, 1e-6)
    ridge[0] = 0.0
    it = 0
    for it in range(1, maxiter + 1):
        eta = X @ beta
        p = sigmoid(eta)
        w = p * (1.0 - p)
        g = X.T @ (y - p) - ridge * beta
        H = (X * w[:, None]).T @ X + np.diag(ridge)
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H, g, rcond=None)[0]
        scale = 1.0
        nll0 = float(np.sum(np.logaddexp(0.0, eta) - y * eta))
        while scale > 1e-4:
            bn = beta + scale * step
            en = X @ bn
            nlln = float(np.sum(np.logaddexp(0.0, en) - y * en))
            if nlln <= nll0 + 1e-12:
                break
            scale *= 0.5
        beta = beta + scale * step
        if np.max(np.abs(scale * step)) < 1e-12 and np.max(np.abs(g)) < tol:
            break
    eta = X @ beta
    p = sigmoid(eta)
    g = X.T @ (y - p) - ridge * beta
    return beta, float(np.max(np.abs(g))), it


def brier(p, y):
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    pc = np.clip(p, 1e-12, 1.0 - 1e-12)
    return float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc)))


def cluster_boot(d, gids, rng, B=B_BOOT):
    df = pd.DataFrame({"g": gids, "d": d})
    agg = df.groupby("g", sort=True)["d"].agg(["sum", "count"])
    sums = agg["sum"].to_numpy()
    cnts = agg["count"].to_numpy()
    m = len(sums)
    idx = rng.integers(0, m, size=(B, m))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p_ge = (1 + np.sum(bs >= 0.0)) / (B + 1)
    p_le = (1 + np.sum(bs <= 0.0)) / (B + 1)
    return float(lo), float(hi), float(min(1.0, 2.0 * min(p_ge, p_le)))


def terciles_desc(xt, y_te, p_close_te, pb):
    finite = np.isfinite(xt)
    terc = np.array(["missing"] * len(xt), dtype=object)
    cuts = [None, None]
    if finite.sum() > 0:
        q1, q2 = np.quantile(xt[finite], [1 / 3, 2 / 3])
        terc[finite] = np.where(xt[finite] <= q1, "low", np.where(xt[finite] <= q2, "mid", "high"))
        cuts = [float(q1), float(q2)]
    desc = {"cuts": cuts, "terciles": {}}
    for t in ("low", "mid", "high"):
        m = terc == t
        if m.sum() == 0:
            continue
        desc["terciles"][t] = {
            "n": int(m.sum()),
            "mean_factor": float(np.nanmean(xt[m])),
            "hit": float(y_te[m].mean()),
            "mean_p_close": float(p_close_te[m].mean()),
            "mean_p_base": float(pb[m].mean()),
        }
    return desc


def build_panel(IN: Path):
    src = IN / "sport=nfl"
    files = sorted(glob.glob(str(src / "*.parquet")))
    if not files:
        raise SystemExit(f"no parquet files under {src}")
    cols = ["snapshot_ts", "commence_time", "event_id", "home_team", "away_team",
            "bookmaker", "market", "outcome", "point", "price"]
    parts = []
    rows_total = 0
    rows_spread = 0
    for f in files:
        d = pd.read_parquet(f, columns=cols)
        rows_total += int(len(d))
        if len(d) == 0:
            continue
        d = d[d["market"].astype(str) == "spreads"].copy()
        if len(d) == 0:
            continue
        rows_spread += int(len(d))
        d["snapshot_ts"] = pd.to_datetime(d["snapshot_ts"], utc=True, errors="coerce")
        d["commence_time"] = pd.to_datetime(d["commence_time"], utc=True, errors="coerce")
        d = d[d["snapshot_ts"].notna() & d["commence_time"].notna()]
        d = d[d["snapshot_ts"] < d["commence_time"]]
        if len(d) == 0:
            continue
        d["imp"] = imp(d["price"])
        d["point"] = pd.to_numeric(d["point"], errors="coerce")
        d = d[np.isfinite(d["imp"]) & (d["imp"] > 0) & (d["imp"] < 1) & d["point"].notna()]
        is_home = d["outcome"].astype(str) == d["home_team"].astype(str)
        is_away = d["outcome"].astype(str) == d["away_team"].astype(str)
        d = d[is_home | is_away].copy()
        if len(d) == 0:
            continue
        d["side"] = np.where(is_home & ~is_away, "Home", "Away")
        piv = d.pivot_table(
            index=["event_id", "bookmaker", "snapshot_ts", "home_team", "away_team", "commence_time"],
            columns="side", values=["imp", "point"], aggfunc="mean")
        if len(piv) == 0:
            continue
        piv.columns = [f"{a}_{b}" for a, b in piv.columns]
        need = ["imp_Home", "imp_Away", "point_Home", "point_Away"]
        if any(c not in piv.columns for c in need):
            continue
        piv = piv.dropna(subset=need).reset_index()
        piv = piv[(piv["point_Home"] + piv["point_Away"]).abs() <= 1e-6].copy()
        if len(piv) == 0:
            continue
        piv["p_home"] = piv["imp_Home"] / (piv["imp_Home"] + piv["imp_Away"])
        piv["overround"] = piv["imp_Home"] + piv["imp_Away"] - 1.0
        parts.append(piv[["event_id", "bookmaker", "snapshot_ts", "home_team", "away_team",
                           "commence_time", "point_Home", "p_home", "overround"]])
    bk = pd.concat(parts, ignore_index=True)
    bk = bk[np.isfinite(bk["p_home"]) & (bk["p_home"] > 0) & (bk["p_home"] < 1)].copy()

    recs = []
    for (eid, ts), g in bk.groupby(["event_id", "snapshot_ts"], sort=False):
        vc = g["point_Home"].value_counts()
        maxc = int(vc.max())
        modal = float(sorted(vc[vc == maxc].index.tolist())[0])
        gm = g[g["point_Home"] == modal]
        n = int(len(gm))
        if n < 3:
            continue
        ph = gm["p_home"].to_numpy(float)
        ov = gm["overround"].to_numpy(float)
        pin_rows = gm[gm["bookmaker"].astype(str).str.lower() == "pinnacle"]
        recs.append({
            "event_id": eid, "snapshot_ts": ts,
            "home_team": g["home_team"].iloc[0], "away_team": g["away_team"].iloc[0],
            "commence_time": g["commence_time"].iloc[0],
            "line_home": modal,
            "p_med": float(np.median(ph)),
            "overround_med": float(np.median(ov)),
            "nbooks": n,
            "nbooks_all_snap": int(g["bookmaker"].nunique()),
            "disp": float(np.std(ph, ddof=1)) if n >= 2 else np.nan,
            "p_pin": float(pin_rows["p_home"].iloc[0]) if len(pin_rows) else np.nan,
            "pin_on_modal": bool(len(pin_rows) > 0),
        })
    q = pd.DataFrame(recs)
    if len(q) == 0:
        raise SystemExit("no qualifying >=3-book modal-line snapshots")
    q = q.sort_values(["event_id", "snapshot_ts"])

    n_snap_raw = bk.groupby("event_id")["snapshot_ts"].nunique().rename("n_snapshots_all_pre").reset_index()
    n_books_all = bk.groupby("event_id")["bookmaker"].nunique().rename("n_books_all").reset_index()
    n_qual = q.groupby("event_id").size().rename("n_snapshots_qual").reset_index()
    close = q.groupby("event_id").tail(1).copy()
    open_ = q.groupby("event_id").head(1).copy()

    ev = close.rename(columns={
        "snapshot_ts": "close_snapshot_ts", "p_med": "p_close", "disp": "disp_close",
        "overround_med": "overround_close", "nbooks": "nbooks_close",
        "p_pin": "p_pin_close", "line_home": "line_home_close",
        "pin_on_modal": "pin_on_modal_close",
        "nbooks_all_snap": "nbooks_all_close_snap"}).copy()
    op = open_[["event_id", "snapshot_ts", "p_med", "overround_med", "nbooks", "line_home"]].rename(columns={
        "snapshot_ts": "open_snapshot_ts", "p_med": "p_open", "overround_med": "overround_open",
        "nbooks": "nbooks_open", "line_home": "line_home_open"}).copy()
    ev = ev.merge(op, on="event_id", how="left")
    ev = ev.merge(n_qual, on="event_id", how="left").merge(n_snap_raw, on="event_id", how="left").merge(
        n_books_all, on="event_id", how="left")
    ev["has_two_snapshots"] = ev["open_snapshot_ts"] < ev["close_snapshot_ts"]
    ev["quote_age_h"] = (ev["commence_time"] - ev["close_snapshot_ts"]).dt.total_seconds() / 3600.0
    two = ev["has_two_snapshots"]
    ev["move"] = np.where(two, logit(ev["p_close"]) - logit(ev["p_open"]), np.nan)
    ev["move_abs"] = np.abs(ev["move"])
    ev["sharp_gap"] = logit(ev["p_close"]) - logit(ev["p_pin_close"])
    ev["line_move"] = np.where(two, ev["line_home_close"] - ev["line_home_open"], np.nan)
    ev["pt_date"] = ev["commence_time"].dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    ev["utc_date"] = ev["commence_time"].dt.strftime("%Y-%m-%d")
    pt = pd.to_datetime(ev["pt_date"])
    ev["season"] = np.where(pt.dt.month >= 8, pt.dt.year, pt.dt.year - 1).astype(int)
    ev["hk"] = ev["home_team"].map(NFL_TM)
    ev["ak"] = ev["away_team"].map(NFL_TM)

    build_meta = {
        "files": len(files),
        "rows_total": rows_total,
        "rows_spreads_pregame": rows_spread,
        "book_snapshot_rows": int(len(bk)),
        "events_close_ge3_modal_books": int(len(ev)),
        "events_two_qual_snapshots": int(ev["has_two_snapshots"].sum()),
        "events_pin_on_modal_close": int(ev["pin_on_modal_close"].fillna(False).sum()),
        "months_pt": {str(k): int(v) for k, v in ev["pt_date"].str[:7].value_counts().sort_index().items()},
        "seasons": {str(k): int(v) for k, v in ev["season"].value_counts().sort_index().items()},
        "date_range_pt": [str(ev["pt_date"].min()), str(ev["pt_date"].max())],
        "n_books": int(bk["bookmaker"].nunique()),
    }
    return ev, build_meta


def join_outcomes(ev: pd.DataFrame, IN: Path):
    nf = pd.read_csv(IN / "nfl_games.csv")
    all_rows = {str(k): int(v) for k, v in nf["season"].astype(str).value_counts().items()}
    nf = nf[nf["season"].isin([2024, 2025, 2026]) & nf["away_score"].notna() &
            nf["home_score"].notna()].copy()
    nf["home_score"] = pd.to_numeric(nf["home_score"], errors="coerce")
    nf["away_score"] = pd.to_numeric(nf["away_score"], errors="coerce")
    nf = nf[nf["home_score"].notna() & nf["away_score"].notna()].copy()
    g = nf.groupby("game_id").agg(hs_n=("home_score", "nunique"), as_n=("away_score", "nunique"))
    conflict = set(g[(g.hs_n > 1) | (g.as_n > 1)].index.astype(str))
    nf = nf[~nf["game_id"].astype(str).isin(conflict)].copy()
    src = pd.DataFrame({
        "match_gid": nf["game_id"].astype(str),
        "match_date": nf["gameday"].astype(str).str[:10],
        "home": nf["home_team"].astype(str),
        "away": nf["away_team"].astype(str),
        "hs": nf["home_score"].astype(float),
        "as_": nf["away_score"].astype(float),
        "match_season": nf["season"].astype(int),
    }).sort_values(["match_date", "match_gid"]).drop_duplicates("match_gid").reset_index(drop=True)

    pool = ev.merge(src, left_on=["hk", "ak"], right_on=["home", "away"], how="left")
    pool["d_pt"] = (pd.to_datetime(pool["match_date"]) - pd.to_datetime(pool["pt_date"])).abs().dt.days
    pool["d_utc"] = (pd.to_datetime(pool["match_date"]) - pd.to_datetime(pool["utc_date"])).abs().dt.days
    pool["d_min"] = pool[["d_pt", "d_utc"]].min(axis=1)
    kept = pool[pool["d_min"].notna() & (pool["d_min"] <= 1)].copy()
    kept["n_games_in_window"] = kept.groupby("event_id")["event_id"].transform("size")
    kept = kept.sort_values(["event_id", "d_pt", "d_utc", "match_date", "match_gid"]).drop_duplicates("event_id")
    kept["match_season"] = kept["match_season"].astype(int)
    n_before_dedupe = int(len(kept))
    kept = kept.sort_values(
        ["match_gid", "n_snapshots_qual", "n_books_all", "event_id"],
        ascending=[True, False, False, True], kind="mergesort")
    dup_removed = kept[kept.duplicated("match_gid", keep="first")].copy()
    kept = kept.drop_duplicates("match_gid", keep="first")
    duplicate_report = [{"match_gid": str(r.match_gid), "event_id": str(r.event_id),
                         "pt_date": str(r.pt_date), "home": str(r.home_team),
                         "away": str(r.away_team), "n_snapshots_qual": int(r.n_snapshots_qual),
                         "n_books_all": int(r.n_books_all)}
                        for r in dup_removed.itertuples()]
    unmatched = ev[~ev["event_id"].isin(kept["event_id"])]

    # Home spread outcome: cover_margin = (home_score - away_score) + line_home_close
    kept["cover_margin"] = (kept["hs"] - kept["as_"]) + kept["line_home_close"]
    pushes = kept[kept["cover_margin"].abs() < 1e-9].copy()
    kept = kept[kept["cover_margin"].abs() >= 1e-9].copy()
    kept["y"] = (kept["cover_margin"] > 0).astype(int)

    report = {
        "nfl_csv_season_counts_all": all_rows,
        "nfl_csv_completed_rows_2024_2026": int(len(nf)),
        "score_conflict_gids": sorted(conflict),
        "events_in_panel_pre_join": int(len(ev)),
        "matched_events": int(len(kept) + len(pushes)),
        "matched_events_pre_dedupe": n_before_dedupe,
        "duplicate_match_gid_events_dropped": int(n_before_dedupe - len(kept) - len(pushes)),
        "duplicate_match_gid_removed": duplicate_report,
        "push_events_dropped": int(len(pushes)),
        "push_sample": [{"event_id": str(r.event_id), "match_gid": str(r.match_gid),
                         "pt_date": str(r.pt_date), "home": str(r.home_team),
                         "away": str(r.away_team), "hs": float(r.hs), "as_": float(r.as_),
                         "line_home_close": float(r.line_home_close)}
                        for r in pushes.head(15).itertuples()],
        "panel_events": int(len(kept)),
        "unmatched_events": int(len(unmatched)),
        "unmatched_sample": [{"event_id": str(r.event_id), "pt_date": str(r.pt_date),
                              "home": str(r.home_team), "away": str(r.away_team)}
                             for r in unmatched.head(15).itertuples()],
        "n_multi_game_windows": int((kept["n_games_in_window"] > 1).sum()),
        "matched_by_season_panel": {str(k): int(v) for k, v in kept["match_season"].value_counts().sort_index().items()},
        "y_ones": int(kept["y"].sum()),
    }
    row593 = nf[nf["game_id"].astype(str) == "2026_16_NYG_DET"]
    if len(row593) == 1:
        r = row593.iloc[0]
        report["r593_cross_check"] = {
            "game_id": "2026_16_NYG_DET", "home": str(r["home_team"]), "away": str(r["away_team"]),
            "hs": float(r["home_score"]), "as_": float(r["away_score"]),
            "matches_round593_score_DET17_NYG10": bool(float(r["home_score"]) == 17.0 and float(r["away_score"]) == 10.0),
        }
    elif len(row593) > 1:
        report["r593_cross_check"] = {"game_id": "2026_16_NYG_DET", "found_rows": int(len(row593))}
    else:
        report["r593_cross_check"] = {"game_id": "2026_16_NYG_DET", "found_rows": 0}

    keep_cols = ["event_id", "match_gid", "match_season", "n_games_in_window", "pt_date", "utc_date",
                 "home_team", "away_team", "hk", "ak", "hs", "as_", "cover_margin", "y",
                 "p_close", "p_open", "line_home_close", "line_home_open", "line_move",
                 "nbooks_close", "nbooks_open", "disp_close", "overround_close", "overround_open",
                 "p_pin_close", "pin_on_modal_close", "sharp_gap", "move", "move_abs",
                 "quote_age_h", "has_two_snapshots", "n_snapshots_all_pre", "n_snapshots_qual",
                 "n_books_all", "nbooks_all_close_snap", "open_snapshot_ts", "close_snapshot_ts",
                 "commence_time", "season"]
    out = kept[keep_cols].copy()
    out["gid"] = out["match_gid"].astype(str)
    out["season"] = out["match_season"].astype(int)
    return out.reset_index(drop=True), report


def validate_prior(IN: Path):
    """Validate settlement rule on prior settled NFL spread/total legs."""
    files = [
        ("r540_dec24", IN / "legs_dec24.csv"),
        ("r593_dec28", IN / "legs_dec28_qtl_nfl_yes.csv"),
    ]
    nf = pd.read_csv(IN / "nfl_games.csv")
    nf = nf[nf["season"].isin([2024, 2025, 2026]) & nf["home_score"].notna() &
            nf["away_score"].notna()].copy()
    nf["home_score"] = pd.to_numeric(nf["home_score"], errors="coerce")
    nf["away_score"] = pd.to_numeric(nf["away_score"], errors="coerce")
    nf["gameday"] = pd.to_datetime(nf["gameday"], errors="coerce")
    res = {}
    for name, path in files:
        if not path.exists():
            res[name] = {"available": False}
            continue
        d = pd.read_csv(path)
        total = len(d)
        covered = 0
        covered_by_market = {}
        miss_parse = 0
        miss_game = 0
        agree_y = 0
        mism = []
        for r in d.itertuples(index=False):
            ticker = str(r.ticker)
            series = str(getattr(r, "series", getattr(r, "market", "")))
            col_market = getattr(r, "market", None)
            if isinstance(col_market, str) and col_market in ("spread", "total"):
                mk = col_market
            elif "TOTAL" in ticker or "TOTAL" in series:
                mk = "total"
            elif "SPREAD" in ticker or "SPREAD" in series:
                mk = "spread"
            else:
                mk = "other"
            m = re.match(r"^[A-Z]+-(\d{2}[A-Z]{3}\d{2})([A-Z]{6})-([A-Z0-9]+)$", ticker)
            if not m:
                miss_parse += 1
                continue
            dstr, teams, suffix = m.group(1), m.group(2), m.group(3)
            try:
                dt = datetime.strptime(dstr, "%y%b%d").date()
            except Exception:
                miss_parse += 1
                continue
            away_code, home_code = teams[:3], teams[3:]
            cand = nf[(nf["home_team"].astype(str) == home_code) &
                      (nf["away_team"].astype(str) == away_code)].copy()
            if len(cand) == 0:
                miss_game += 1
                continue
            cand["dd"] = (cand["gameday"].dt.date - dt).abs().map(lambda x: x.days if pd.notna(x) else 999)
            cand = cand[cand["dd"] <= 1].sort_values(["dd"])
            if len(cand) == 0:
                miss_game += 1
                continue
            row = cand.iloc[0]
            hs = float(row["home_score"])
            as_ = float(row["away_score"])
            line = float(r.line)
            if mk == "total":
                y = int((hs + as_) > line)
            elif mk == "spread":
                tcode = suffix[:3]
                if tcode not in (home_code, away_code):
                    miss_parse += 1
                    continue
                team = hs if tcode == home_code else as_
                opp = as_ if tcode == home_code else hs
                y = int((team - opp) > line)
            else:
                miss_parse += 1
                continue
            covered += 1
            covered_by_market[mk] = covered_by_market.get(mk, 0) + 1
            if y == int(r.y):
                agree_y += 1
            else:
                mism.append({"ticker": ticker, "market": mk, "line": line,
                             "hs": hs, "as_": as_, "derived_y": y, "stored_y": int(r.y)})
        res[name] = {
            "available": True, "rows": int(total), "covered": int(covered),
            "covered_by_market": covered_by_market,
            "unparsed": int(miss_parse), "unmatched_game": int(miss_game),
            "agree_y": int(agree_y), "mismatches": len(mism), "mismatch_sample": mism[:10],
        }
    return res


def design(d):
    L = logit(d["p_close"].to_numpy(float))
    return np.column_stack([np.ones(len(d)), L])


def run_look(d, look_name, factor, rng):
    d = d.reset_index(drop=True)
    y = d["y"].to_numpy(float)
    x = d[factor].to_numpy(float)
    p_close = d["p_close"].to_numpy(float)
    gid = d["gid"].astype(str).to_numpy()
    season = d["season"].to_numpy(int)

    p_base = np.full(len(d), np.nan)
    p_chal = np.full(len(d), np.nan)
    fold_of_row = np.zeros(len(d), dtype=int)
    coefs, base_coefs = [], []
    fits_ok = True
    max_grad = 0.0

    folds = [
        (1, season == 2024, season == 2025),
        (2, np.isin(season, [2024, 2025]), season == 2026),
    ]
    for fold_id, tr, te in folds:
        tr = np.asarray(tr, dtype=bool)
        te = np.asarray(te, dtype=bool)
        assert tr.sum() > 0 and te.sum() > 0, (look_name, fold_id, int(tr.sum()), int(te.sum()))
        assert not np.any(tr & te)
        fold_of_row[te] = fold_id
        mu = float(np.nanmean(x[tr]))
        sd = float(np.nanstd(x[tr], ddof=0))
        assert np.isfinite(mu) and np.isfinite(sd) and sd > 0, (look_name, fold_id, mu, sd)
        assert np.isfinite(x[tr]).all() and np.isfinite(x[te]).all()
        z = (x - mu) / sd

        Xtr_base = design(d.loc[tr])
        Xte_base = design(d.loc[te])
        b_base, g_base, it_base = fit_logistic(Xtr_base, y[tr])
        max_grad = max(max_grad, g_base)
        if g_base > 1e-4:
            fits_ok = False
        base_coefs.append({"fold": fold_id, "coef": {
            "const": float(b_base[0]), "logit_p_close": float(b_base[1])},
            "max_abs_grad": g_base, "iters": it_base, "n_train": int(tr.sum()),
            "n_test": int(te.sum())})
        p_base[te] = sigmoid(Xte_base @ b_base)

        Xtr = np.column_stack([Xtr_base, z[tr]])
        Xte = np.column_stack([Xte_base, z[te]])
        b, g, it = fit_logistic(Xtr, y[tr])
        max_grad = max(max_grad, g)
        if g > 1e-4:
            fits_ok = False
        coefs.append({"fold": fold_id, "coef": {
            "const": float(b[0]), "logit_p_close": float(b[1]), f"z_{factor}": float(b[2])},
            "factor_mu_train": mu, "factor_sd_train": sd,
            "max_abs_grad": g, "iters": it, "n_train": int(tr.sum()), "n_test": int(te.sum())})
        p_chal[te] = sigmoid(Xte @ b)

    idx = np.where(fold_of_row > 0)[0]
    assert np.isfinite(p_base[idx]).all() and np.isfinite(p_chal[idx]).all()
    y_te = y[idx]; pb = p_base[idx]; pc = p_chal[idx]
    g_te = gid[idx]; xt = x[idx]; p_close_te = p_close[idx]

    db = (pc - y_te) ** 2 - (pb - y_te) ** 2
    dl = (-(y_te * np.log(np.clip(pc, 1e-12, 1 - 1e-12)) + (1 - y_te) * np.log(np.clip(1 - pc, 1e-12, 1 - 1e-12)))
          + (y_te * np.log(np.clip(pb, 1e-12, 1 - 1e-12)) + (1 - y_te) * np.log(np.clip(1 - pb, 1e-12, 1 - 1e-12))))
    lo, hi, pval = cluster_boot(db, g_te, rng)
    lo_ll, hi_ll, p_ll = cluster_boot(dl, g_te, rng)

    by_fold = {}
    for f in (1, 2):
        m = fold_of_row[idx] == f
        by_fold[str(f)] = {"n": int(m.sum()), "n_games": int(len(np.unique(g_te[m]))),
                           "brier_base": brier(pb[m], y_te[m]),
                           "brier_chal": brier(pc[m], y_te[m]),
                           "dBrier": float(np.mean(db[m])),
                           "dLogLoss": float(np.mean(dl[m])),
                           "hit": float(np.mean(y_te[m])),
                           "mean_p_close": float(np.mean(p_close_te[m]))}

    res = {
        "factor": factor,
        "panel_rows": int(len(d)), "panel_games": int(pd.Series(gid).nunique()),
        "n": int(len(y_te)), "games": int(len(np.unique(g_te))),
        "brier_base": brier(pb, y_te), "brier_chal": brier(pc, y_te),
        "brier_p_close": brier(p_close_te, y_te),
        "dBrier": float(np.mean(db)), "dBrier_ci": [lo, hi], "dBrier_raw_p": pval,
        "ll_base": logloss(pb, y_te), "ll_chal": logloss(pc, y_te),
        "dLogLoss": float(np.mean(dl)), "dLogLoss_ci": [lo_ll, hi_ll], "dLogLoss_raw_p": p_ll,
        "hit": float(np.mean(y_te)),
        "mean_p_base": float(np.mean(pb)), "mean_p_chal": float(np.mean(pc)),
        "mean_p_close": float(np.mean(p_close_te)),
        "by_fold": by_fold,
        "both_folds_same_sign": bool(by_fold["1"]["dBrier"] * by_fold["2"]["dBrier"] > 0),
        "baseline_coefs": base_coefs,
        "look_coefs": coefs,
        "fits_ok": bool(fits_ok),
        "max_abs_grad": float(max_grad),
        "descriptive_terciles": terciles_desc(xt, y_te, p_close_te, pb),
    }
    preds = pd.DataFrame({
        "look": look_name, "gid": g_te, "fold": fold_of_row[idx], "season": season[idx],
        "y": y_te, "p_base": pb, "p_chal": pc, "p_close": p_close_te, "factor": xt,
    })
    return res, preds


def main():
    t0 = time.time()
    IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
    OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./out"))
    OUT.mkdir(parents=True, exist_ok=True)
    ev, build_meta = build_panel(IN)
    # validate settlement mapper on prior settled NFL legs before reading outcomes
    val = validate_prior(IN)
    total_mism = sum(v.get("mismatches", 0) for v in val.values() if v.get("available"))
    if total_mism:
        raise SystemExit(f"settlement mapper validation FAILED: {total_mism} mismatches: {val}")
    print("validate_prior", json.dumps(val), flush=True)
    d, join_rep = join_outcomes(ev, IN)
    print("join", {k: v for k, v in join_rep.items()
                   if k not in ("unmatched_sample", "push_sample", "duplicate_match_gid_removed")}, flush=True)
    build_meta_json = dict(build_meta)
    d.to_csv(OUT / "panel_602.csv.gz", index=False, compression="gzip")

    for _, factor in LOOKS:
        sub = d[d[factor].notna()]
        assert len(sub) > 0, factor
    corr_y = {}
    for _, factor in LOOKS:
        sub = d[d[factor].notna()]
        cc = float(sub[factor].corr(sub["y"]))
        corr_y[f"pooled:{factor}"] = cc
        assert abs(cc) < 0.25, (factor, cc)

    results = {
        "sample_id": SAMPLE_ID,
        "panel_rows": int(len(d)),
        "panel_events": int(d["event_id"].nunique()),
        "panel_games": int(d["gid"].nunique()),
        "seasons": {str(k): int(v) for k, v in d["season"].value_counts().sort_index().items()},
        "season_y": {str(k): {"n": int(len(g)), "ones": int(g["y"].sum()),
                              "mean_p_close": float(g["p_close"].mean()),
                              "mean_line_home_close": float(g["line_home_close"].mean())}
                     for k, g in d.groupby("season")},
        "date_range_pt": [str(d["pt_date"].min()), str(d["pt_date"].max())],
        "folds_definition": [
            {"fold": 1, "train": "season 2024", "test": "season 2025"},
            {"fold": 2, "train": "seasons 2024+2025", "test": "season 2026 (completed matched games as of PREREG)"}],
        "build_meta": build_meta_json,
        "join_report": join_rep,
        "settlement_validation": val,
        "factor_corr_with_y": corr_y,
        "looks": {},
        "fits_ok": True,
        "max_abs_grad": 0.0,
        "seed_base": SEED,
        "boot_draws": B_BOOT,
    }
    pred_parts = []
    for i, (look_name, factor) in enumerate(LOOKS):
        li = i + 1
        rng = np.random.default_rng(SEED + li)
        sub = d[d[factor].notna()].reset_index(drop=True)
        look_res, preds = run_look(sub, look_name, factor, rng)
        results["looks"][look_name] = look_res
        results["fits_ok"] = bool(results["fits_ok"] and look_res["fits_ok"])
        results["max_abs_grad"] = max(results["max_abs_grad"], look_res["max_abs_grad"])
        pred_parts.append(preds)
        print(look_name, factor, "n", look_res["n"], "games", look_res["games"],
              "dBrier", round(look_res["dBrier"], 8),
              "CI", [round(v, 8) for v in look_res["dBrier_ci"]],
              "raw_p", round(look_res["dBrier_raw_p"], 5), flush=True)
    print("max_abs_grad", results["max_abs_grad"], "fits_ok", results["fits_ok"], flush=True)
    (OUT / "result.json").write_text(json.dumps(results, indent=2))
    pd.concat(pred_parts, ignore_index=True).to_csv(OUT / "test_preds_602.csv", index=False)
    (OUT / "meta_602.json").write_text(json.dumps({
        "build_meta": build_meta_json, "join_report": join_rep,
        "settlement_validation": val, "factor_corr_with_y": corr_y,
        "seasons": results["seasons"], "date_range_pt": results["date_range_pt"],
        "panel_rows": results["panel_rows"]}, indent=2))
    print("elapsed_sec", round(time.time() - t0, 2), flush=True)


if __name__ == "__main__":
    main()
