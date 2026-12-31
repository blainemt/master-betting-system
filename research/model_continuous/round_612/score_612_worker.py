#!/usr/bin/env python3
"""Round 612 off-box scoring worker: fresh multi-season NFL `game_snapshots`
closing-total walk-forward with strictly-prior rest / schedule facts
(comparator = closing bookmaker consensus on the NFL game total, NOT a Kalshi
price).

Inputs (AGENT37_INPUT_DIR):
  - panel_612.parquet (outcome-free event-level panel from preflight_612.py)
  - nfl_games.csv (NFL games: scores, gameday, rest, div_game)
  - legs_dec24.csv, legs_dec28_qtl_nfl_yes.csv, legs_dec27_qtl_late_games_yes.csv
    (prior settled NFL leg sets; settlement-rule validation ONLY)

Joins final scores to the panel, derives strictly-prior rest factors from
same-season completion dates, reads `div_game` schedule metadata, fits
per-fold baseline/challenger logistic models for the 3 pre-registered looks,
bootstraps by game cluster, and writes result.json, panel_612_scored.csv.gz,
test_preds_612.csv, meta_612.json to AGENT37_OUTPUT_DIR.
"""
from __future__ import annotations

import json
import os
import re
import time
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd

EPS = 1e-6
SEED = 20261333
B_BOOT = 2000
SAMPLE_ID = "oa_hist_nfl_gamesnap_totals_rest_div_wf_2024_2027"
LOOKS = [
    ("look1_min_rest", "min_rest"),
    ("look2_rest_diff", "rest_diff"),
    ("look3_div_game", "div_game"),
]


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


def load_nfl_games(IN: Path):
    g = pd.read_csv(IN / "nfl_games.csv")
    g = g[g["season"].isin([2024, 2025, 2026])].copy()
    g["hs"] = pd.to_numeric(g["home_score"], errors="coerce")
    g["as_"] = pd.to_numeric(g["away_score"], errors="coerce")
    g["gd"] = g["gameday"].astype(str).str[:10]
    g = g[g["gd"].notna() & (g["gd"] != "None") & g["hs"].notna() & g["as_"].notna()].copy()
    g["gid_s"] = g["game_id"].astype(str)
    g["home_s"] = g["home_team"].astype(str)
    g["away_s"] = g["away_team"].astype(str)
    g["season"] = g["season"].astype(int)
    g["div_game"] = pd.to_numeric(g["div_game"], errors="coerce")
    agg = g.groupby("gid_s").agg(hs_n=("hs", "nunique"), as_n=("as_", "nunique"))
    conflict = sorted(agg[(agg.hs_n > 1) | (agg.as_n > 1)].index.astype(str).tolist())
    g = g[~g["gid_s"].isin(set(conflict))].copy()
    g = g.sort_values(["gid_s", "gd", "home_s", "away_s"]).drop_duplicates("gid_s", keep="first")
    by_pair = defaultdict(list)
    for r in g.itertuples(index=False):
        by_pair[(r.home_s, r.away_s)].append((r.gd, r.gid_s, float(r.hs), float(r.as_),
                                              float(r.div_game) if pd.notna(r.div_game) else np.nan))
    return by_pair, conflict, int(len(g)), g


def join_outcomes(ev: pd.DataFrame, by_pair, conflict, n_src_games, IN: Path, ev_season_name="season"):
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
        for gd, gid, hs, as_, dv in by_pair.get((r.hk, r.ak), []):
            dg = date.fromisoformat(gd)
            dpt = abs((dg - d0).days)
            dut = abs((dg - du).days)
            dmin = min(dpt, dut)
            if dmin <= 1:
                cands.append((dmin, dpt, dut, gd, gid, hs, as_, dv))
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
            "div_game_row": float(best[7]) if best[7] == best[7] else np.nan,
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
    # NFL total outcome: total_points = hs + as_; y = 1(Over) iff total > line
    matched["total_points"] = matched["hs"] + matched["as_"] + 0.0
    matched["total_margin"] = matched["total_points"] - matched["line_total_close"]
    pushes = matched[matched["total_margin"].abs() < 1e-9].copy()
    matched = matched[matched["total_margin"].abs() >= 1e-9].copy()
    matched["y"] = (matched["total_margin"] > 0).astype(int)
    matched["div_game"] = matched["div_game_row"]
    report = {
        "nfl_csv_season_counts_all": {str(int(k)): int(v) for k, v in
                                      pd.read_csv(IN / "nfl_games.csv")["season"].value_counts().sort_index().items()},
        "nfl_csv_completed_rows_2024_2026": int(n_src_games),
        "score_conflict_gids": conflict,
        "events_in_panel_pre_join": int(len(ev)),
        "unmapped_team_events": int(unmapped),
        "unmatched_events": int(unmatched),
        "ambiguous_events": int(ambiguous),
        "unmatched_sample": unmatched_sample,
        "ambiguous_sample": ambiguous_sample,
        "matched_events_pre_dedupe": int(n_before),
        "duplicate_match_gid_events_dropped": int(n_before - len(matched) - len(pushes)),
        "duplicate_match_gid_removed": dup_report,
        "push_events_dropped": int(len(pushes)),
        "push_sample": [{"event_id": str(r.event_id), "gid": str(r.match_gid),
                         "pt_date": str(r.pt_date), "home": str(r.home_team),
                         "away": str(r.away_team), "hs": float(r.hs), "as_": float(r.as_),
                         "line_total_close": float(r.line_total_close)}
                        for r in pushes.head(15).itertuples()],
        "panel_events": int(len(matched)),
        "matched_events": int(n_before),
        "n_multi_game_windows": int((matched["n_games_in_window"] > 1).sum()),
        "matched_by_season": {str(k): int(v) for k, v in matched["season"].value_counts().sort_index().items()},
        "y_ones": int(matched["y"].sum()),
    }
    out = matched.copy()
    out["gid"] = out["match_gid"].astype(str)
    return out.reset_index(drop=True), report


def add_rest_factors(d: pd.DataFrame, all_g: pd.DataFrame):
    """Strictly-prior rest factors from same-season completion dates only.
    all_g: deduped completed games (gid_s, gd, home_s, away_s, season)."""
    team_dates = defaultdict(list)
    for r in all_g.itertuples(index=False):
        team_dates[(str(r.home_s), int(r.season))].append((r.gd, str(r.gid_s)))
        team_dates[(str(r.away_s), int(r.season))].append((r.gd, str(r.gid_s)))
    for k in team_dates:
        team_dates[k] = sorted(set(team_dates[k]))
    min_rest, rest_diff = [], []
    for r in d.itertuples(index=False):
        D_str = str(r.match_date)
        D = date.fromisoformat(D_str)
        cur_gid = str(r.gid)
        season = int(r.season)

        def rest(team):
            prior = [gd for gd, gid in team_dates.get((str(team), season), [])
                     if gid != cur_gid and gd < D_str]
            if not prior:
                return None
            last = date.fromisoformat(max(prior))
            return min((D - last).days, 14)

        rh = rest(r.hk)
        ra = rest(r.ak)
        if rh is None or ra is None:
            min_rest.append(np.nan)
            rest_diff.append(np.nan)
        else:
            min_rest.append(float(min(rh, ra)))
            rest_diff.append(float(rh - ra))
    d = d.copy()
    d["min_rest"] = min_rest
    d["rest_diff"] = rest_diff
    cov = {
        "min_rest": int(d["min_rest"].notna().sum()),
        "rest_diff": int(d["rest_diff"].notna().sum()),
        "div_game": int(d["div_game"].notna().sum()),
        "panel_rows": int(len(d)),
    }
    return d, cov


def validate_prior(IN: Path):
    """Validate the totals/spread settlement rule on prior settled NFL legs."""
    files = [
        ("r540_dec24", IN / "legs_dec24.csv"),
        ("r593_dec28", IN / "legs_dec28_qtl_nfl_yes.csv"),
        ("r611_dec27", IN / "legs_dec27_qtl_late_games_yes.csv"),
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
        if "sport" in d.columns:
            d = d[d["sport"].astype(str).str.lower() == "nfl"].copy()
        total = len(d)
        covered = 0
        covered_by_market = {}
        miss_parse = 0
        miss_game = 0
        skipped_other = 0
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
            ALIAS = {"JAC": "JAX", "LAR": "LA", "WSH": "WAS", "LVR": "LV",
                     "SFO": "SF", "TAM": "TB", "NWE": "NE", "GNB": "GB",
                     "KAN": "KC", "NOR": "NO", "SD": "LAC", "ARZ": "ARI",
                     "CLV": "CLE", "HST": "HOU", "BLT": "BAL"}
            away_code = ALIAS.get(teams[:3], teams[:3])
            home_code = ALIAS.get(teams[3:], teams[3:])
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
                tcode = ALIAS.get(suffix[:3], suffix[:3])
                if tcode not in (home_code, away_code):
                    miss_parse += 1
                    continue
                team = hs if tcode == home_code else as_
                opp = as_ if tcode == home_code else hs
                y = int((team - opp) > line)
            else:
                skipped_other += 1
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
            "skipped_other": int(skipped_other),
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
    ev = pd.read_parquet(IN / "panel_612.parquet")
    by_pair, conflict, n_src_games, all_g = load_nfl_games(IN)
    val = validate_prior(IN)
    total_mism = sum(v.get("mismatches", 0) for v in val.values() if v.get("available"))
    if total_mism:
        raise SystemExit(f"settlement-rule validation FAILED: {total_mism} mismatches: {val}")
    print("validate_prior", json.dumps(val), flush=True)
    d, join_rep = join_outcomes(ev, by_pair, conflict, n_src_games, IN)
    print("join", json.dumps({k: v for k, v in join_rep.items()
                              if k not in ("unmatched_sample", "ambiguous_sample", "push_sample",
                                           "duplicate_match_gid_removed", "nfl_csv_season_counts_all")}), flush=True)
    d, cov = add_rest_factors(d, all_g)
    join_rep["factor_coverage"] = cov
    d.to_csv(OUT / "panel_612_scored.csv.gz", index=False, compression="gzip")

    corr_y = {}
    for _, factor in LOOKS:
        sub = d[d[factor].notna()]
        assert len(sub) > 0, factor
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
                              "mean_line_total_close": float(g["line_total_close"].mean())}
                     for k, g in d.groupby("season")},
        "date_range_pt": [str(d["pt_date"].min()), str(d["pt_date"].max())],
        "folds_definition": [
            {"fold": 1, "train": "season 2024 (Sep 2024-Feb 2025)", "test": "season 2025 (Sep 2025-Feb 2026)"},
            {"fold": 2, "train": "seasons 2024+2025", "test": "season 2026 (Sep 2026-Dec 2026 partial)"}],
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
    pd.concat(pred_parts, ignore_index=True).to_csv(OUT / "test_preds_612.csv", index=False)
    (OUT / "meta_612.json").write_text(json.dumps({
        "join_report": join_rep, "settlement_validation": val,
        "factor_corr_with_y": corr_y, "seasons": results["seasons"],
        "date_range_pt": results["date_range_pt"], "panel_rows": results["panel_rows"]}, indent=2))
    print("elapsed_sec", round(time.time() - t0, 2), flush=True)


if __name__ == "__main__":
    main()
