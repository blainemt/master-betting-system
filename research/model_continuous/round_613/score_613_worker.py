#!/usr/bin/env python3
"""Round 613 off-box scoring worker: fresh multi-season NHL `game_snapshots`
closing-spread (puck-line) walk-forward with cross-market moneyline and
away-team time-zone shift factors (comparator = closing bookmaker consensus
on the NHL puck line, NOT a Kalshi price).

Inputs (AGENT37_INPUT_DIR):
  - panel_613.parquet (outcome-free event-level panel from preflight_613.py)
  - nhl_games.parquet (completed NHL games: gid,date,home,away,home_score,away_score)
  - nhl_prior_panel_598.csv (round-598 settled h2h panel: gid,hs,as_,y; score-table
    sanity validation ONLY)

Joins final scores to the panel, derives strictly-prior away-team time-zone
shift, fits per-fold baseline/challenger logistic models for the 3
pre-registered looks, bootstraps by game cluster, and writes result.json,
panel_613_scored.csv.gz, test_preds_613.csv, meta_613.json to AGENT37_OUTPUT_DIR.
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
SEED = 20261337
B_BOOT = 2000
SAMPLE_ID = "oa_hist_nhl_gamesnap_spreads_crossmarket_tz_wf_2025_2027"
LOOKS = [
    ("look1_h2h_home_prob", "h2h_home_logit"),
    ("look2_h2h_move", "ml_move"),
    ("look3_away_tz_shift", "away_tz_shift"),
]
GUARDS = {
    "look1_h2h_home_prob": 0.70,   # pregame moneyline probability: moderate corr with y expected
    "look2_h2h_move": 0.25,
    "look3_away_tz_shift": 0.25,
}
TZ_OFFSET = {
    # standard-time UTC offsets (DST ignored; deterministic, public geography)
    "ANA": -8, "BOS": -5, "BUF": -5, "CAR": -5, "CBJ": -5, "CGY": -7, "CHI": -6,
    "COL": -7, "DAL": -6, "DET": -5, "EDM": -7, "FLA": -5, "LAK": -8, "MIN": -6,
    "MTL": -5, "NJD": -5, "NSH": -6, "NYI": -5, "NYR": -5, "OTT": -5, "PHI": -5,
    "PIT": -5, "SEA": -8, "SJS": -8, "STL": -6, "TBL": -5, "TOR": -5, "UTA": -7,
    "VAN": -8, "VGK": -8, "WSH": -5, "WPG": -6,
}


def sigmoid(z):
    out = np.empty_like(z, dtype=float)
    pos = z >= 0
    out[pos] = 1.0 / (1.0 + np.exp(-z[pos]))
    ez = np.exp(z[~pos])
    out[~pos] = ez / (1.0 + ez)
    return out


def logit(p):
    p = np.asarray(p, dtype=float)
    pc = np.clip(p, EPS, 1.0 - EPS)
    return np.log(pc / (1.0 - pc))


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


def nhl_season(gd):
    d = date.fromisoformat(gd)
    return d.year if d.month >= 8 else d.year - 1


def load_nhl_games(IN: Path):
    g = pd.read_parquet(IN / "nhl_games.parquet")
    g["hs"] = pd.to_numeric(g["home_score"], errors="coerce")
    g["as_"] = pd.to_numeric(g["away_score"], errors="coerce")
    g["gd"] = g["date"].astype(str).str[:10]
    g = g[g["gd"].notna() & (g["gd"] != "None") & g["hs"].notna() & g["as_"].notna()].copy()
    g["gid_s"] = g["gid"].astype(str)
    g["home_s"] = g["home"].astype(str)
    g["away_s"] = g["away"].astype(str)
    agg = g.groupby("gid_s").agg(hs_n=("hs", "nunique"), as_n=("as_", "nunique"))
    conflict = sorted(agg[(agg.hs_n > 1) | (agg.as_n > 1)].index.astype(str).tolist())
    g = g[~g["gid_s"].isin(set(conflict))].copy()
    g = g.sort_values(["gid_s", "gd", "home_s", "away_s"]).drop_duplicates("gid_s", keep="first")
    by_pair = defaultdict(list)
    for r in g.itertuples(index=False):
        by_pair[(r.home_s, r.away_s)].append((r.gd, r.gid_s, float(r.hs), float(r.as_)))
    return by_pair, conflict, int(len(g)), g


def join_outcomes(ev: pd.DataFrame, by_pair, conflict, n_src_games):
    rows = []
    unmatched = ambiguous = unmapped = 0
    unmatched_sample, ambiguous_sample = [], []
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
        for gd, gid, hs, as_ in by_pair.get((r.hk, r.ak), []):
            dg = date.fromisoformat(gd)
            dpt = abs((dg - d0).days)
            dut = abs((dg - du).days)
            dmin = min(dpt, dut)
            if dmin <= 1:
                cands.append((dmin, dpt, dut, gd, gid, hs, as_))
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
    # spread outcome: home_line = line_home_close (home handicap); cover margin = hs + line - as_
    matched["spread_margin"] = matched["hs"] + matched["line_home_close"] - matched["as_"]
    pushes = matched[matched["spread_margin"].abs() < 1e-9].copy()
    matched = matched[matched["spread_margin"].abs() >= 1e-9].copy()
    matched["y"] = (matched["spread_margin"] > 0).astype(int)
    report = {
        "nhl_games_completed_rows": int(n_src_games),
        "score_conflict_gids": conflict,
        "events_in_panel_pre_join": int(len(ev)),
        "unmapped_team_events": int(unmapped),
        "unmatched_events": int(unmatched),
        "ambiguous_events": int(ambiguous),
        "matched_events_pre_dedupe": int(n_before),
        "duplicate_match_gid_events_dropped": int(n_before - len(matched) - len(pushes)),
        "duplicate_match_gid_removed": dup_report,
        "push_events_dropped": int(len(pushes)),
        "push_sample": [{"event_id": str(r.event_id), "gid": str(r.match_gid),
                         "pt_date": str(r.pt_date), "home": str(r.home_team),
                         "away": str(r.away_team), "hs": float(r.hs), "as_": float(r.as_),
                         "line_home_close": float(r.line_home_close)}
                        for r in pushes.head(15).itertuples()],
        "panel_events": int(len(matched)),
        "matched_events": int(n_before),
        "n_multi_game_windows": int((matched["n_games_in_window"] > 1).sum()),
        "matched_by_season": {str(k): int(v) for k, v in matched["season"].value_counts().sort_index().items()},
        "y_ones": int(matched["y"].sum()),
        "unmatched_sample": unmatched_sample,
        "ambiguous_sample": ambiguous_sample,
    }
    keep_cols = ["event_id", "match_gid", "match_date", "n_games_in_window", "pt_date", "utc_date",
                 "home_team", "away_team", "hk", "ak", "hs", "as_", "line_home_close", "spread_margin",
                 "y", "season", "has_two_snapshots", "n_snapshots_qual",
                 "n_books_all", "quote_age_h", "p_close", "p_open", "line_home_open",
                 "line_move", "line_is_whole_close", "disp_close",
                 "overround_close", "line_disp_close", "nbooks_modal_close", "nbooks_close",
                 "pin_line_close", "p_pin_close", "pin_on_modal_close", "sharp_gap",
                 "p_ml_close", "p_ml_open", "ml_move", "ml_has_two",
                 "ml_n_snapshots_qual", "ml_nbooks_close", "ml_disp_close", "h2h_spread_logit_gap",
                 "open_snapshot_ts", "close_snapshot_ts", "commence_time"]
    out = matched[keep_cols].copy()
    out["gid"] = out["match_gid"].astype(str)
    out["season"] = out["season"].astype(int)
    return out.reset_index(drop=True), report


def add_factors(d: pd.DataFrame, all_g: pd.DataFrame):
    """Pre-registered factors.
    - h2h_home_logit: logit(p_ml_close) from the outcome-free panel (NaN if no h2h close).
    - ml_move: panel ml_move (NaN if <2 distinct qualifying h2h snapshots).
    - away_tz_shift: strictly-prior same-season away-team time-zone shift in hours
      (tz of current host team - tz of the away team's previous same-season game's
      host team; positive = traveling east / losing hours)."""
    d = d.copy()
    d["h2h_home_logit"] = np.where(
        d["p_ml_close"].notna(), logit(d["p_ml_close"].fillna(0.5)), np.nan)
    # previous same-season game for each team (strictly prior date, current gid excluded)
    team_games = defaultdict(list)  # team -> list of (gd, gid_s, host_s, season)
    season_of_game = {}
    for r in all_g.itertuples(index=False):
        gd = str(r.gd)
        gid = str(r.gid_s)
        s = nhl_season(gd)
        season_of_game[gid] = s
        team_games[str(r.home_s)].append((gd, gid, str(r.home_s), s))
        team_games[str(r.away_s)].append((gd, gid, str(r.home_s), s))
    for k in team_games:
        team_games[k] = sorted(set(team_games[k]))
    tz_shift = []
    cov_tz = 0
    for r in d.itertuples(index=False):
        D_str = str(r.match_date)
        cur_gid = str(r.gid)
        D = date.fromisoformat(D_str)
        s_cur = nhl_season(D_str)
        away = str(r.ak)
        home = str(r.hk)
        prior = [(gd, gid, host) for gd, gid, host, s in team_games.get(away, [])
                 if gid != cur_gid and gd < D_str and s == s_cur]
        if not prior or home not in TZ_OFFSET:
            tz_shift.append(np.nan)
            continue
        prior.sort()
        prev_host = prior[-1][2]
        if prev_host not in TZ_OFFSET:
            tz_shift.append(np.nan)
            continue
        tz_shift.append(float(TZ_OFFSET[home] - TZ_OFFSET[prev_host]))
        cov_tz += 1
    d["away_tz_shift"] = tz_shift
    cov = {
        "h2h_home_logit": int(d["h2h_home_logit"].notna().sum()),
        "ml_move": int(d["ml_move"].notna().sum()),
        "away_tz_shift": int(d["away_tz_shift"].notna().sum()),
        "panel_rows": int(len(d)),
    }
    return d, cov


def validate_prior(IN: Path, all_g: pd.DataFrame):
    """Sanity-check the nhl_games score table against the round-598 settled NHL
    h2h panel (each row: gid, hs, as_, y = home win). Validates the score table
    (not the spread rule)."""
    p = IN / "nhl_prior_panel_598.csv"
    res = {"available": False}
    if not p.exists():
        return res
    pr = pd.read_csv(p)
    pr["gid"] = pr["gid"].astype(str)
    gm = all_g[["gid_s", "hs", "as_"]].copy()
    gm["gid"] = gm["gid_s"].astype(str)
    gm = gm.drop_duplicates("gid").set_index("gid")
    covered = agree = miss_game = 0
    mism = []
    for r in pr.itertuples(index=False):
        gid = str(r.gid)
        if gid not in gm.index:
            miss_game += 1
            continue
        row = gm.loc[gid]
        covered += 1
        ok_scores = (abs(float(row["hs"]) - float(r.hs)) < 1e-9
                     and abs(float(row["as_"]) - float(r.as_)) < 1e-9)
        ok_y = int(float(r.hs) > float(r.as_)) == int(r.y)
        if ok_scores and ok_y:
            agree += 1
        else:
            mism.append({"gid": gid, "prior_hs": float(r.hs), "prior_as": float(r.as_),
                         "table_hs": float(row["hs"]), "table_as": float(row["as_"]),
                         "prior_y": int(r.y)})
    return {
        "available": True, "rows": int(len(pr)), "covered": int(covered),
        "agree": int(agree), "mismatches": len(mism), "mismatch_sample": mism[:10],
        "unmatched_game": int(miss_game),
        "note": "validates nhl_games score table vs round-598 settled h2h games; spread rule itself has no prior KXNH spread leg set",
    }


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
        "baseline_coefs": base_coefs, "look_coefs": coefs,
        "fits_ok": bool(fits_ok), "max_abs_grad": float(max_grad),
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
    ev = pd.read_parquet(IN / "panel_613.parquet")
    by_pair, conflict, n_src_games, all_g = load_nhl_games(IN)
    val = validate_prior(IN, all_g)
    total_mism = int(val.get("mismatches", 0)) if val.get("available") else 0
    if total_mism:
        raise SystemExit(f"score-table validation FAILED: {total_mism} mismatches: {val}")
    print("validate_prior", json.dumps({k: v for k, v in val.items() if k != "mismatch_sample"}), flush=True)
    d, join_rep = join_outcomes(ev, by_pair, conflict, n_src_games)
    print("join", json.dumps({k: v for k, v in join_rep.items()
                              if k not in ("unmatched_sample", "ambiguous_sample",
                                           "duplicate_match_gid_removed", "push_sample")}), flush=True)
    d, cov = add_factors(d, all_g)
    join_rep["factor_coverage"] = cov
    d.to_csv(OUT / "panel_613_scored.csv.gz", index=False, compression="gzip")

    corr_y = {}
    for look_name, factor in LOOKS:
        sub = d[d[factor].notna()]
        assert len(sub) > 0, factor
        cc = float(sub[factor].corr(sub["y"]))
        corr_y[f"pooled:{factor}"] = cc
        guard = GUARDS[look_name]
        assert abs(cc) < guard, (factor, cc, guard)
    corr_y["descriptive:p_close_spread"] = float(d["p_close"].corr(d["y"]))
    corr_y["descriptive:p_ml_close"] = float(d.loc[d["p_ml_close"].notna(), "p_ml_close"].corr(
        d.loc[d["p_ml_close"].notna(), "y"]))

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
            {"fold": 1, "train": "season 2024 (Oct 2024-Apr 2025)", "test": "season 2025 (Oct 2025-Apr 2026)"},
            {"fold": 2, "train": "seasons 2024+2025", "test": "season 2026 (Oct 2026-Dec 2026 partial)"}],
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
              "brier_base", round(look_res["brier_base"], 8),
              "brier_chal", round(look_res["brier_chal"], 8),
              "dBrier", round(look_res["dBrier"], 8),
              "CI", [round(v, 8) for v in look_res["dBrier_ci"]],
              "raw_p", round(look_res["dBrier_raw_p"], 5), flush=True)
    print("max_abs_grad", results["max_abs_grad"], "fits_ok", results["fits_ok"], flush=True)
    (OUT / "result.json").write_text(json.dumps(results, indent=2))
    pd.concat(pred_parts, ignore_index=True).to_csv(OUT / "test_preds_613.csv", index=False)
    (OUT / "meta_613.json").write_text(json.dumps({
        "join_report": join_rep, "settlement_validation": val,
        "factor_corr_with_y": corr_y, "seasons": results["seasons"],
        "date_range_pt": results["date_range_pt"], "panel_rows": results["panel_rows"]}, indent=2))
    print("elapsed_sec", round(time.time() - t0, 2), flush=True)


if __name__ == "__main__":
    main()
