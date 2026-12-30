#!/usr/bin/env python3
"""Round 599 Agent37 worker: fresh multi-season NBA `game_snapshots` closing
moneyline walk-forward with a NEW consensus-path factor family (signed
open-to-close move, book-count change, dispersion change). Comparator =
closing bookmaker consensus, NOT a Kalshi price.

Reads the uploaded compact extract `AGENT37_INPUT_DIR/nba_h2h_extract.parquet`
and the compact enriched outcome table `nba_outcomes_599.parquet` under
AGENT37_INPUT_DIR/. Builds the event-level closing moneyline consensus panel,
joins final scores, fits per-fold baseline and challenger logistic models for
the 3 pre-registered looks, bootstraps by game cluster, and writes result.json,
panel_599.csv.gz, test_preds_599.csv and meta_599.json to AGENT37_OUTPUT_DIR.
"""
from __future__ import annotations

import json
import os
import time
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

EPS = 1e-6
SEED = 20261307
B_BOOT = 2000
LOOKS = [
    ("look1_move_signed", "move_signed"),
    ("look2_nbooks_delta", "nbooks_delta"),
    ("look3_disp_change", "disp_change"),
]

NBA_TM = {
    "Atlanta Hawks": "ATL", "Boston Celtics": "BOS", "Brooklyn Nets": "BKN",
    "Charlotte Hornets": "CHA", "Chicago Bulls": "CHI", "Cleveland Cavaliers": "CLE",
    "Dallas Mavericks": "DAL", "Denver Nuggets": "DEN", "Detroit Pistons": "DET",
    "Golden State Warriors": "GS", "Houston Rockets": "HOU", "Indiana Pacers": "IND",
    "Los Angeles Clippers": "LAC", "Los Angeles Lakers": "LAL", "Memphis Grizzlies": "MEM",
    "Miami Heat": "MIA", "Milwaukee Bucks": "MIL", "Minnesota Timberwolves": "MIN",
    "New Orleans Pelicans": "NO", "New York Knicks": "NY", "Oklahoma City Thunder": "OKC",
    "Orlando Magic": "ORL", "Philadelphia 76ers": "PHI", "Phoenix Suns": "PHX",
    "Portland Trail Blazers": "POR", "Sacramento Kings": "SAC", "San Antonio Spurs": "SA",
    "Toronto Raptors": "TOR", "Utah Jazz": "UTAH", "Washington Wizards": "WSH",
}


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
    p = IN / "nba_h2h_extract.parquet"
    if not p.exists():
        raise SystemExit(f"missing extract {p}")
    d = pd.read_parquet(p)
    rows_extract = int(len(d))
    d = d[d["market"].astype(str) == "h2h"].copy()
    d["snapshot_ts"] = pd.to_datetime(d["snapshot_ts"], utc=True, errors="coerce")
    d["commence_time"] = pd.to_datetime(d["commence_time"], utc=True, errors="coerce")
    d = d[d["snapshot_ts"].notna() & d["commence_time"].notna()]
    d = d[d["snapshot_ts"] < d["commence_time"]]
    d["imp"] = imp(d["price"])
    d = d[np.isfinite(d["imp"]) & (d["imp"] > 0) & (d["imp"] < 1)].copy()
    is_home = (d["outcome"].astype(str) == d["home_team"].astype(str)).to_numpy()
    is_away = (d["outcome"].astype(str) == d["away_team"].astype(str)).to_numpy()
    mask = is_home | is_away
    d = d[mask].copy()
    d["side"] = np.where(is_home[mask] & ~is_away[mask], "Home", "Away")
    piv = d.pivot_table(
        index=["event_id", "bookmaker", "snapshot_ts", "home_team", "away_team", "commence_time"],
        columns="side", values="imp", aggfunc="mean").reset_index()
    piv = piv.dropna(subset=["Home", "Away"])
    piv["p_home"] = piv["Home"] / (piv["Home"] + piv["Away"])
    bk = piv[np.isfinite(piv["p_home"]) & (piv["p_home"] > 0) & (piv["p_home"] < 1)].copy()

    agg = bk.groupby(["event_id", "snapshot_ts"]).agg(
        p_med=("p_home", "median"),
        nbooks=("bookmaker", "nunique"),
        disp=("p_home", lambda v: v.std(ddof=1) if len(v) >= 2 else np.nan),
        home_team=("home_team", "first"), away_team=("away_team", "first"),
        commence_time=("commence_time", "first"),
    ).reset_index()
    pin = bk[bk["bookmaker"].astype(str).str.lower() == "pinnacle"].groupby(
        ["event_id", "snapshot_ts"])["p_home"].mean().reset_index().rename(columns={"p_home": "p_pin"})
    agg = agg.merge(pin, on=["event_id", "snapshot_ts"], how="left")

    qual = agg[agg["nbooks"] >= 3].sort_values(["event_id", "snapshot_ts"]).copy()
    n_qual = qual.groupby("event_id").size().rename("n_snapshots_qual").reset_index()
    n_snap_raw = bk.groupby("event_id")["snapshot_ts"].nunique().rename("n_snapshots_all_pre").reset_index()
    n_books_all = bk.groupby("event_id")["bookmaker"].nunique().rename("n_books_all").reset_index()
    rng = qual.groupby("event_id")["p_med"].agg(["max", "min", "count"]).reset_index()
    rng["p_range"] = np.where(rng["count"] >= 2, rng["max"] - rng["min"], np.nan)
    rng = rng[["event_id", "p_range"]]

    close = qual.groupby("event_id").tail(1).copy()
    open_ = qual.groupby("event_id").head(1).copy()
    close = close.rename(columns={"snapshot_ts": "close_snapshot_ts", "p_med": "p_close",
                                  "disp": "disp_close", "nbooks": "nbooks_close", "p_pin": "p_pin_close"})
    open_ = open_.rename(columns={"snapshot_ts": "open_snapshot_ts", "p_med": "p_open",
                                  "disp": "disp_open", "nbooks": "nbooks_open", "p_pin": "p_pin_open"})
    ev = close[["event_id", "close_snapshot_ts", "p_close", "nbooks_close", "disp_close",
                "p_pin_close", "home_team", "away_team", "commence_time"]].copy()
    ev = ev.merge(open_[["event_id", "open_snapshot_ts", "p_open", "nbooks_open", "disp_open"]],
                  on="event_id", how="left")
    ev = ev.merge(n_qual, on="event_id", how="left").merge(n_snap_raw, on="event_id", how="left").merge(
        n_books_all, on="event_id", how="left").merge(rng, on="event_id", how="left")
    ev["has_two_snapshots"] = ev["open_snapshot_ts"] < ev["close_snapshot_ts"]
    ev["quote_age_h"] = (ev["commence_time"] - ev["close_snapshot_ts"]).dt.total_seconds() / 3600.0
    ev["move"] = logit(ev["p_close"]) - logit(ev["p_open"])
    ev["move_abs"] = ev["move"].abs()
    ev["sharp_gap"] = logit(ev["p_close"]) - logit(ev["p_pin_close"])
    two = ev["has_two_snapshots"]
    ev["move_signed"] = np.where(two, ev["move"], np.nan)
    ev["nbooks_delta"] = np.where(two, ev["nbooks_close"] - ev["nbooks_open"], np.nan)
    ev["disp_change"] = np.where(two, ev["disp_close"] - ev["disp_open"], np.nan)
    ev["pt_date"] = ev["commence_time"].dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    ev["utc_date"] = ev["commence_time"].dt.strftime("%Y-%m-%d")
    pt = pd.to_datetime(ev["pt_date"])
    ev["season"] = np.where(pt.dt.month >= 8, pt.dt.year, pt.dt.year - 1).astype(int)
    ev["hk"] = ev["home_team"].map(NBA_TM)
    ev["ak"] = ev["away_team"].map(NBA_TM)
    meta = {
        "extract_rows": rows_extract,
        "book_snapshot_rows": int(len(bk)),
        "events_close_ge3books": int(len(ev)),
        "events_two_snapshots": int(ev["has_two_snapshots"].sum()),
        "events_p_range_nonmissing": int(ev["p_range"].notna().sum()),
        "seasons": {str(k): int(v) for k, v in ev["season"].value_counts().sort_index().items()},
        "date_range_pt": [str(ev["pt_date"].min()), str(ev["pt_date"].max())],
        "n_books": int(bk["bookmaker"].nunique()),
    }
    return ev, meta


def load_outcomes(IN: Path):
    g = pd.read_parquet(IN / "nba_outcomes_599.parquet")
    g["hs"] = pd.to_numeric(g["hs"], errors="coerce")
    g["as_"] = pd.to_numeric(g["as_"], errors="coerce")
    g["gd"] = g["date"].astype(str).str[:10]
    g = g[g["gd"].notna() & g["hs"].notna() & g["as_"].notna()].copy()
    g["gid_s"] = g["gid"].astype(str)
    g["home_s"] = g["home"].astype(str)
    g["away_s"] = g["away"].astype(str)
    agg = g.groupby("gid_s").agg(hs_n=("hs", "nunique"), as_n=("as_", "nunique"),
                                 home_n=("home_s", "nunique"), away_n=("away_s", "nunique"))
    conflict = sorted(agg[(agg.hs_n > 1) | (agg.as_n > 1) | (agg.home_n > 1) | (agg.away_n > 1)].index.astype(str).tolist())
    g = g[~g["gid_s"].isin(set(conflict))].copy()
    g = g.sort_values(["gid_s", "gd", "home_s", "away_s"]).drop_duplicates("gid_s", keep="first")
    by_pair = defaultdict(list)
    for r in g.itertuples(index=False):
        by_pair[(r.home_s, r.away_s)].append((r.gd, r.gid_s, float(r.hs), float(r.as_),
                                              str(getattr(r, "srcs", ""))))
    return by_pair, conflict, int(len(g))


def join_outcomes(ev: pd.DataFrame, by_pair, conflict, n_src_games):
    rows = []
    unmatched = 0
    ambiguous = 0
    unmapped = 0
    unmatched_sample = []
    ambiguous_sample = []
    for r in ev.itertuples(index=False):
        if not isinstance(r.hk, str) or not isinstance(r.ak, str):
            unmapped += 1
            if len(unmatched_sample) < 20:
                unmatched_sample.append({"event_id": str(r.event_id), "pt_date": str(r.pt_date),
                                         "home": str(r.home_team), "away": str(r.away_team),
                                         "reason": "unmapped_team"})
            continue
        d0 = date.fromisoformat(r.pt_date)
        du = date.fromisoformat(r.utc_date)
        cands = []
        for gd, gid, hs, as_, srcs in by_pair.get((r.hk, r.ak), []):
            dg = date.fromisoformat(gd)
            dpt = abs((dg - d0).days)
            dut = abs((dg - du).days)
            dmin = min(dpt, dut)
            if dmin <= 1:
                cands.append((dmin, dpt, dut, gd, gid, hs, as_, srcs))
        if not cands:
            unmatched += 1
            if len(unmatched_sample) < 20:
                unmatched_sample.append({"event_id": str(r.event_id), "pt_date": str(r.pt_date),
                                         "home": str(r.hk), "away": str(r.ak)})
            continue
        cands.sort(key=lambda t: (t[0], t[1], t[2], t[3], t[4]))
        best = cands[0]
        ties = [c for c in cands if c[0] == best[0] and c[1] == best[1] and c[2] == best[2]
                and c[3] == best[3] and c[4] != best[4]]
        if ties:
            ambiguous += 1
            if len(ambiguous_sample) < 20:
                ambiguous_sample.append({"event_id": str(r.event_id), "pt_date": str(r.pt_date),
                                         "home": str(r.hk), "away": str(r.ak),
                                         "gids": [c[4] for c in [best] + ties]})
            continue
        rows.append({
            "event_id": str(r.event_id), "match_gid": str(best[4]), "match_date": best[3],
            "d_min": int(best[0]), "d_pt": int(best[1]), "d_utc": int(best[2]),
            "hs": float(best[5]), "as_": float(best[6]),
            "outcome_srcs": str(best[7]),
            "n_games_in_window": int(len({c[4] for c in cands})),
        })
    m = ev.reset_index(drop=True).merge(pd.DataFrame(rows), on="event_id", how="left")
    matched = m[m["match_gid"].notna()].copy()
    n_before = int(len(matched))
    matched = matched.sort_values(
        ["match_gid", "n_snapshots_qual", "n_books_all", "event_id"],
        ascending=[True, False, False, True], kind="mergesort")
    dup_removed = matched[matched.duplicated("match_gid", keep="first")].copy()
    matched = matched.drop_duplicates("match_gid", keep="first").copy()
    dup_report = [{"match_gid": str(r.match_gid), "event_id": str(r.event_id),
                   "pt_date": str(r.pt_date), "home": str(r.home_team),
                   "away": str(r.away_team)} for r in dup_removed.itertuples()]
    ties = matched[np.isclose(matched["hs"], matched["as_"], atol=1e-9)].copy()
    matched = matched[~np.isclose(matched["hs"], matched["as_"], atol=1e-9)].copy()
    matched["y"] = (matched["hs"] > matched["as_"]).astype(int)
    report = {
        "outcome_rows": int(n_src_games),
        "score_conflict_gids": conflict,
        "events_in_panel_pre_join": int(len(ev)),
        "unmapped_team_events": int(unmapped),
        "unmatched_events": int(unmatched),
        "ambiguous_events": int(ambiguous),
        "matched_events_pre_dedupe": int(n_before),
        "duplicate_match_gid_events_dropped": int(n_before - len(matched) - len(ties)),
        "duplicate_match_gid_removed": dup_report,
        "ties_dropped": int(len(ties)),
        "tie_games": sorted(ties["match_gid"].astype(str).tolist())[:20],
        "panel_events": int(len(matched)),
        "matched_events": int(n_before),
        "n_multi_game_windows": int((matched["n_games_in_window"] > 1).sum()),
        "matched_by_season": {str(k): int(v) for k, v in matched["season"].value_counts().sort_index().items()},
        "y_ones": int(matched["y"].sum()),
        "unmatched_sample": unmatched_sample,
        "ambiguous_sample": ambiguous_sample,
    }
    keep_cols = ["event_id", "match_gid", "match_date", "n_games_in_window", "pt_date", "utc_date",
                 "home_team", "away_team", "hk", "ak", "hs", "as_", "y",
                 "p_close", "p_open", "nbooks_close", "nbooks_open", "disp_close", "disp_open",
                 "p_pin_close", "sharp_gap", "move", "move_abs", "move_signed", "nbooks_delta",
                 "disp_change", "quote_age_h", "p_range",
                 "n_snapshots_all_pre", "n_snapshots_qual", "n_books_all",
                 "open_snapshot_ts", "close_snapshot_ts", "commence_time", "season", "outcome_srcs"]
    out = matched[keep_cols].copy()
    out["gid"] = out["match_gid"].astype(str)
    out["season"] = out["season"].astype(int)
    return out.reset_index(drop=True), report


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
        "y": y_te.astype(int), "p_close": p_close_te, f"factor_{factor}": xt,
        "p_base": pb, "p_chal": pc,
    })
    return res, preds


def main():
    t0 = time.time()
    IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
    OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./out"))
    OUT.mkdir(parents=True, exist_ok=True)
    ev, build_meta = build_panel(IN)
    print("build", build_meta, flush=True)
    by_pair, conflict, n_src_games = load_outcomes(IN)
    d, join_rep = join_outcomes(ev, by_pair, conflict, n_src_games)
    print("join", {k: v for k, v in join_rep.items()
                   if k not in ("unmatched_sample", "ambiguous_sample", "duplicate_match_gid_removed")}, flush=True)
    d["pt_date"] = d["pt_date"].astype(str)
    for c in ("p_close", "p_open", "disp_close", "disp_open", "move_signed", "nbooks_delta",
              "disp_change", "disp_close", "sharp_gap", "move_abs", "quote_age_h", "p_range"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    assert ((d["p_close"] > 0) & (d["p_close"] < 1)).all()
    assert set(d["y"].unique()) <= {0, 1}
    assert d["event_id"].is_unique and d["gid"].is_unique
    d.to_csv(OUT / "panel_599.csv.gz", index=False, compression="gzip")

    corr_y = {}
    for _, factor in LOOKS:
        sub = d[d[factor].notna()]
        cc = float(sub[factor].corr(sub["y"]))
        corr_y[f"pooled:{factor}"] = cc
        assert abs(cc) < 0.25, (factor, cc)

    results = {
        "panel_rows": int(len(d)),
        "panel_events": int(d["event_id"].nunique()),
        "panel_games": int(d["gid"].nunique()),
        "seasons": {str(k): int(v) for k, v in d["season"].value_counts().sort_index().items()},
        "season_y": {str(k): {"n": int(len(g)), "ones": int(g["y"].sum()),
                              "mean_p_close": float(g["p_close"].mean())}
                     for k, g in d.groupby("season")},
        "date_range_pt": [str(d["pt_date"].min()), str(d["pt_date"].max())],
        "outcome_srcs_composition": {str(k): int(v) for k, v in d["outcome_srcs"].value_counts().items()},
        "folds_definition": [
            {"fold": 1, "train": "season 2024 (Oct 2024-Jun 2025)", "test": "season 2025 (Oct 2025-Jun 2026)"},
            {"fold": 2, "train": "seasons 2024+2025", "test": "season 2026 (Oct 2026-Dec 2026 partial)"}],
        "build_meta": build_meta,
        "join_report": join_rep,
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
    pd.concat(pred_parts, ignore_index=True).to_csv(OUT / "test_preds_599.csv", index=False)
    (OUT / "meta_599.json").write_text(json.dumps({
        "build_meta": build_meta, "join_report": join_rep, "factor_corr_with_y": corr_y,
        "seasons": results["seasons"], "date_range_pt": results["date_range_pt"],
        "outcome_srcs_composition": results["outcome_srcs_composition"]}, indent=2))
    print("elapsed_sec", round(time.time() - t0, 2), flush=True)


if __name__ == "__main__":
    main()
