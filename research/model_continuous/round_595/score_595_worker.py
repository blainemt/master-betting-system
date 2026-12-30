"""Round 595 Agent37 worker: fresh multi-season NFL `game_snapshots` closing
moneyline walk-forward (comparator = closing bookmaker consensus, NOT a Kalshi
price).

Reads the uploaded NFL snapshot tape under AGENT37_INPUT_DIR/sport=nfl/ and
`nfl_games.csv` under AGENT37_INPUT_DIR/. Builds the event-level closing
moneyline consensus panel, joins final scores, fits per-fold baseline and
challenger logistic models for the 3 pre-registered looks, bootstraps by game
cluster, and writes result.json, panel_595.csv.gz, test_preds.csv and
meta_595.json to AGENT37_OUTPUT_DIR. Light memory (reads file by file).
"""
from __future__ import annotations

import glob
import json
import os
import time
from pathlib import Path

import numpy as np
import pandas as pd

EPS = 1e-6
SEED = 20261305
B_BOOT = 2000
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
            "bookmaker", "market", "outcome", "price"]
    parts = []
    rows_total = 0
    rows_h2h = 0
    for f in files:
        d = pd.read_parquet(f, columns=cols)
        rows_total += int(len(d))
        if len(d) == 0:
            continue
        d = d[d["market"].astype(str) == "h2h"].copy()
        if len(d) == 0:
            continue
        rows_h2h += int(len(d))
        d["snapshot_ts"] = pd.to_datetime(d["snapshot_ts"], utc=True, errors="coerce")
        d["commence_time"] = pd.to_datetime(d["commence_time"], utc=True, errors="coerce")
        d = d[d["snapshot_ts"].notna() & d["commence_time"].notna()]
        d = d[d["snapshot_ts"] < d["commence_time"]]
        if len(d) == 0:
            continue
        d["imp"] = imp(d["price"])
        d = d[np.isfinite(d["imp"]) & (d["imp"] > 0) & (d["imp"] < 1)]
        is_home = d["outcome"].astype(str) == d["home_team"].astype(str)
        is_away = d["outcome"].astype(str) == d["away_team"].astype(str)
        d = d[is_home | is_away].copy()
        if len(d) == 0:
            continue
        d["side"] = np.where(d["outcome"].astype(str) == d["home_team"].astype(str), "Home", "Away")
        piv = d.pivot_table(index=["event_id", "bookmaker", "snapshot_ts", "home_team", "away_team", "commence_time"],
                            columns="side", values="imp", aggfunc="mean").reset_index()
        piv = piv.dropna(subset=["Home", "Away"])
        if len(piv) == 0:
            continue
        piv["p_home"] = piv["Home"] / (piv["Home"] + piv["Away"])
        parts.append(piv[["event_id", "bookmaker", "snapshot_ts", "home_team", "away_team",
                           "commence_time", "p_home"]])
    bk = pd.concat(parts, ignore_index=True)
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
    n_snap_raw = bk.groupby("event_id")["snapshot_ts"].nunique().rename("n_snapshots_all_pre").reset_index()
    n_books_all = bk.groupby("event_id")["bookmaker"].nunique().rename("n_books_all").reset_index()
    qual = agg[agg["nbooks"] >= 3].sort_values(["event_id", "snapshot_ts"]).copy()
    n_qual = qual.groupby("event_id").size().rename("n_snapshots_qual").reset_index()
    close = qual.groupby("event_id").tail(1).copy()
    open_ = qual.groupby("event_id").head(1).copy()
    close = close.rename(columns={"snapshot_ts": "close_snapshot_ts", "p_med": "p_close",
                                  "disp": "disp_close", "nbooks": "nbooks_close", "p_pin": "p_pin_close"})
    open_ = open_.rename(columns={"snapshot_ts": "open_snapshot_ts", "p_med": "p_open",
                                  "nbooks": "nbooks_open", "p_pin": "p_pin_open"})
    ev = close[["event_id", "close_snapshot_ts", "p_close", "nbooks_close", "disp_close",
                "p_pin_close", "home_team", "away_team", "commence_time"]].copy()
    ev = ev.merge(open_[["event_id", "open_snapshot_ts", "p_open", "nbooks_open"]], on="event_id", how="left")
    ev = ev.merge(n_qual, on="event_id", how="left").merge(n_snap_raw, on="event_id", how="left").merge(
        n_books_all, on="event_id", how="left")
    ev["has_two_snapshots"] = ev["open_snapshot_ts"] < ev["close_snapshot_ts"]
    ev["quote_age_h"] = (ev["commence_time"] - ev["close_snapshot_ts"]).dt.total_seconds() / 3600.0
    ev["move"] = logit(ev["p_close"]) - logit(ev["p_open"])
    ev["move_abs"] = ev["move"].abs()
    ev["sharp_gap"] = logit(ev["p_close"]) - logit(ev["p_pin_close"])
    ev["pt_date"] = ev["commence_time"].dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    ev["utc_date"] = ev["commence_time"].dt.strftime("%Y-%m-%d")
    pt = pd.to_datetime(ev["pt_date"])
    ev["season"] = np.where(pt.dt.month >= 8, pt.dt.year, pt.dt.year - 1).astype(int)
    ev["hk"] = ev["home_team"].map(NFL_TM)
    ev["ak"] = ev["away_team"].map(NFL_TM)
    meta = {
        "files": len(files), "rows_total": rows_total, "rows_h2h_pregame": rows_h2h,
        "book_snapshot_rows": int(len(bk)), "events_close_ge3books": int(len(ev)),
        "events_two_snapshots": int(ev["has_two_snapshots"].sum()),
    }
    return ev, meta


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
    # post-preflight correction: one row per matched NFL game. If two Odds API
    # event_ids match the same nfl_games game, keep the event with the most
    # qualifying pregame snapshots, then the most books, then smallest event_id.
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
    ties = kept[kept["hs"] == kept["as_"]].copy()
    kept = kept[kept["hs"] != kept["as_"]].copy()
    kept["y"] = (kept["hs"] > kept["as_"]).astype(int)
    report = {
        "nfl_csv_season_counts_all": all_rows,
        "nfl_csv_completed_rows_2024_2026": int(len(nf)),
        "score_conflict_gids": sorted(conflict),
        "events_in_panel_pre_join": int(len(ev)),
        "matched_events": int(len(kept) + len(ties)),
        "matched_events_pre_dedupe": n_before_dedupe,
        "duplicate_match_gid_events_dropped": int(n_before_dedupe - len(kept) - len(ties)),
        "duplicate_match_gid_removed": duplicate_report,
        "ties_dropped": int(len(ties)),
        "tie_games": [str(x) for x in ties["match_gid"].astype(str)],
        "panel_events": int(len(kept)),
        "unmatched_events": int(len(unmatched)),
        "unmatched_sample": [{"event_id": str(r.event_id), "pt_date": str(r.pt_date),
                              "home": str(r.home_team), "away": str(r.away_team)}
                             for r in unmatched.head(15).itertuples()],
        "ambiguous_events": 0,
        "n_multi_game_windows": int((kept["n_games_in_window"] > 1).sum()),
        "matched_by_season": {str(k): int(v) for k, v in kept["match_season"].value_counts().sort_index().items()},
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
    else:
        report["r593_cross_check"] = {"game_id": "2026_16_NYG_DET", "found_rows": int(len(row593))}
    keep_cols = ["event_id", "match_gid", "match_season", "n_games_in_window", "pt_date", "utc_date",
                 "home_team", "away_team", "hk", "ak", "hs", "as_", "y",
                 "p_close", "p_open", "nbooks_close", "nbooks_open", "disp_close", "p_pin_close",
                 "sharp_gap", "move", "move_abs", "quote_age_h",
                 "n_snapshots_all_pre", "n_snapshots_qual", "open_snapshot_ts", "close_snapshot_ts",
                 "commence_time"]
    out = kept[keep_cols].copy()
    out["gid"] = out["match_gid"].astype(str)
    out["season"] = out["match_season"].astype(int)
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
    d, join_rep = join_outcomes(ev, IN)
    print("join", {k: v for k, v in join_rep.items() if k != "unmatched_sample"}, flush=True)
    d["pt_date"] = d["pt_date"].astype(str)
    for c in ("p_close", "p_open", "disp_close", "sharp_gap", "move_abs", "quote_age_h"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    assert ((d["p_close"] > 0) & (d["p_close"] < 1)).all()
    assert set(d["y"].unique()) <= {0, 1}
    assert d["event_id"].is_unique and d["gid"].is_unique
    d.to_csv(OUT / "panel_595.csv.gz", index=False, compression="gzip")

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
        "folds_definition": [
            {"fold": 1, "train": "season 2024", "test": "season 2025"},
            {"fold": 2, "train": "seasons 2024+2025", "test": "season 2026 (completed matched games as of PREREG)"}],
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
    pd.concat(pred_parts, ignore_index=True).to_csv(OUT / "test_preds.csv", index=False)
    (OUT / "meta_595.json").write_text(json.dumps({
        "build_meta": build_meta, "join_report": join_rep,
        "factor_corr_with_y": corr_y, "seasons": results["seasons"],
        "date_range_pt": results["date_range_pt"]}, indent=2))
    print("elapsed_sec", round(time.time() - t0, 2), flush=True)


if __name__ == "__main__":
    main()
