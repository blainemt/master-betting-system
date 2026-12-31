#!/usr/bin/env python3
"""Round 608 off-box scoring worker: fresh multi-season NBA `game_snapshots`
closing-total walk-forward with strictly-prior scoring-form context factors
(comparator = closing bookmaker consensus on the NBA game total, NOT a Kalshi
price).

Inputs (AGENT37_INPUT_DIR):
  - panel_608.parquet (outcome-free event-level panel from preflight_608.py)
  - nba_outcomes_599.parquet (gid,date,home,away,hs,as_,srcs; earlier round)
  - nba_spread_prior_legs_605.csv (prior settled NBA KXNBASPREAD tickers,
    outcome-table score sanity validation ONLY)

Joins final scores to the panel, derives strictly-prior team scoring-form
factors, fits per-fold baseline/challenger logistic models for the 3
pre-registered looks, bootstraps by game cluster, and writes result.json,
panel_608_scored.csv.gz, test_preds_608.csv, meta_608.json to
AGENT37_OUTPUT_DIR.
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

import numpy as np
import pandas as pd

EPS = 1e-6
SEED = 20261329
B_BOOT = 2000
SAMPLE_ID = "oa_hist_nba_gamesnap_totals_form_wf_2024_2026"
LOOKS = [
    ("look1_total_vs_form10", "total_vs_form10"),
    ("look2_form_momentum", "form_momentum"),
    ("look3_h2h_total_gap", "h2h_total_gap"),
]
KALSHI_ALIAS = {"UTA": "UTAH"}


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


def validate_prior(IN: Path):
    """Sanity-check the outcome score table against prior settled Kalshi NBA
    spread legs (y = 1 iff (team_score - opp_score) > line; compare to Kalshi
    result). This validates the score table, NOT the totals rule."""
    leg_p = IN / "nba_spread_prior_legs_605.csv"
    oc_p = IN / "nba_outcomes_599.parquet"
    res = {"available": False}
    if not (leg_p.exists() and oc_p.exists()):
        return res
    legs = pd.read_csv(leg_p, dtype={"ticker": str, "gid": str, "result": str})
    oc = pd.read_parquet(oc_p, columns=["gid", "date", "home", "away", "hs", "as_"])
    oc["gid"] = oc["gid"].astype(str)
    oc = oc.drop_duplicates("gid").set_index("gid")
    covered = agree = 0
    miss_parse = miss_game = push = 0
    mism = []
    for r in legs.itertuples(index=False):
        t = str(r.ticker)
        m = re.match(r"^KXNBASPREAD-(\d{2}[A-Z]{3}\d{2})([A-Z]{6})-([A-Z]+)\d+$", t)
        if not m:
            miss_parse += 1
            continue
        team = KALSHI_ALIAS.get(m.group(3), m.group(3))
        gid = str(r.gid)
        if gid not in oc.index:
            miss_game += 1
            continue
        row = oc.loc[gid]
        if team == str(row["home"]):
            ts, os_ = float(row["hs"]), float(row["as_"])
        elif team == str(row["away"]):
            ts, os_ = float(row["as_"]), float(row["hs"])
        else:
            miss_parse += 1
            continue
        margin = (ts - os_) - float(r.line)
        if abs(margin) < 1e-9:
            push += 1
            continue
        y_derived = int(margin > 0)
        y_stored = 1 if str(r.result) == "yes" else 0
        covered += 1
        if y_derived == y_stored:
            agree += 1
        else:
            mism.append({"ticker": t, "gid": gid, "team": team, "line": float(r.line),
                         "derived_y": y_derived, "stored_y": y_stored})
    return {
        "available": True, "rows": int(len(legs)), "covered": int(covered),
        "agree_y": int(agree), "mismatches": len(mism), "mismatch_sample": mism[:10],
        "unparsed": int(miss_parse), "unmatched_game": int(miss_game), "push": int(push),
        "date_range": [str(legs["game_date_pt"].min()), str(legs["game_date_pt"].max())],
        "note": "validates nba_outcomes_599 score table on prior NBA spread legs; totals rule itself has no prior KXNBATOTAL leg set",
    }


def season_of(dates):
    dt = pd.to_datetime(dates)
    return np.where(dt.dt.month >= 8, dt.dt.year, dt.dt.year - 1).astype(int)


def join_outcomes(ev: pd.DataFrame, IN: Path):
    oc = pd.read_parquet(IN / "nba_outcomes_599.parquet",
                         columns=["gid", "date", "home", "away", "hs", "as_"])
    oc["gid"] = oc["gid"].astype(str)
    oc["match_date"] = oc["date"].astype(str).str[:10]
    g = oc.groupby("gid").agg(nh=("hs", "nunique"), na=("as_", "nunique"),
                              nd=("match_date", "nunique"))
    conflict = sorted(g[(g.nh > 1) | (g.na > 1) | (g.nd > 1)].index.tolist())
    oc = oc[~oc["gid"].isin(conflict)].copy()
    oc = oc.sort_values(["match_date", "gid"]).drop_duplicates("gid").reset_index(drop=True)
    src = oc.rename(columns={"home": "o_home", "away": "o_away"})

    pool = ev.merge(src, left_on=["hk", "ak"], right_on=["o_home", "o_away"], how="left")
    pool["d_pt"] = (pd.to_datetime(pool["match_date"]) - pd.to_datetime(pool["pt_date"])).abs().dt.days
    pool["d_utc"] = (pd.to_datetime(pool["match_date"]) - pd.to_datetime(pool["utc_date"])).abs().dt.days
    pool["d_min"] = pool[["d_pt", "d_utc"]].min(axis=1)
    kept = pool[pool["d_min"].notna() & (pool["d_min"] <= 1)].copy()
    kept["n_games_in_window"] = kept.groupby("event_id")["event_id"].transform("size")
    kept = kept.sort_values(["event_id", "d_min", "d_pt", "d_utc", "match_date", "gid"]).drop_duplicates("event_id")
    n_before_dedupe = int(len(kept))
    kept = kept.sort_values(
        ["gid", "n_snapshots_qual", "n_books_all", "event_id"],
        ascending=[True, False, False, True], kind="mergesort")
    dup_removed = kept[kept.duplicated("gid", keep="first")].copy()
    kept = kept.drop_duplicates("gid", keep="first")
    duplicate_report = [{"gid": str(r.gid), "event_id": str(r.event_id),
                         "pt_date": str(r.pt_date), "home": str(r.home_team),
                         "away": str(r.away_team), "n_snapshots_qual": int(r.n_snapshots_qual),
                         "n_books_all": int(r.n_books_all)}
                        for r in dup_removed.itertuples()]
    unmatched = ev[~ev["event_id"].isin(kept["event_id"])]
    # NBA total outcome: total_points = hs + as_; y = 1(over) iff total > line
    kept["total_points"] = kept["hs"] + kept["as_"] + 0.0
    kept["total_margin"] = kept["total_points"] - kept["line_total_close"]
    pushes = kept[kept["total_margin"].abs() < 1e-9].copy()
    kept = kept[kept["total_margin"].abs() >= 1e-9].copy()
    kept["y"] = (kept["total_margin"] > 0).astype(int)
    # match_date season for prior-form lookups
    kept["match_season"] = season_of(kept["match_date"])

    report = {
        "outcomes_rows": int(len(oc)), "outcome_conflict_gids": conflict,
        "events_in_panel_pre_join": int(len(ev)),
        "matched_events": int(len(kept) + len(pushes)),
        "matched_events_pre_dedupe": n_before_dedupe,
        "duplicate_match_gid_events_dropped": int(n_before_dedupe - len(kept) - len(pushes)),
        "duplicate_match_gid_removed": duplicate_report,
        "push_events_dropped": int(len(pushes)),
        "push_sample": [{"event_id": str(r.event_id), "gid": str(r.gid),
                         "pt_date": str(r.pt_date), "home": str(r.home_team),
                         "away": str(r.away_team), "hs": float(r.hs), "as_": float(r.as_),
                         "line_total_close": float(r.line_total_close)}
                        for r in pushes.head(15).itertuples()],
        "panel_events": int(len(kept)),
        "unmatched_events": int(len(unmatched)),
        "unmatched_sample": [{"event_id": str(r.event_id), "pt_date": str(r.pt_date),
                              "home": str(r.home_team), "away": str(r.away_team)}
                             for r in unmatched.head(15).itertuples()],
        "n_multi_game_windows": int((kept["n_games_in_window"] > 1).sum()),
        "matched_by_season_panel": {str(k): int(v) for k, v in kept["season"].value_counts().sort_index().items()},
        "y_ones": int(kept["y"].sum()),
    }

    # ---------- strictly-prior team scoring-form factors ----------
    all_g = oc[["gid", "match_date", "home", "away", "hs", "as_"]].copy()
    all_g["gid"] = all_g["gid"].astype(str)
    all_g["date_s"] = all_g["match_date"].astype(str).str[:10]
    all_g["season"] = season_of(all_g["date_s"])
    all_g["g_total"] = (all_g["hs"] + all_g["as_"]).astype(float)
    long_rows = []
    for side, opp_side in (("home", "away"), ("away", "home")):
        t = all_g[["date_s", "season", "g_total", "gid"]].copy()
        t["team"] = all_g[side].astype(str).to_numpy()
        t["opp"] = all_g[opp_side].astype(str).to_numpy()
        long_rows.append(t)
    lg = pd.concat(long_rows, ignore_index=True).sort_values(
        ["team", "season", "date_s", "gid"], kind="mergesort")
    # group into per-(team, season) arrays sorted ascending by (date, gid);
    # deterministic tie-break for the 7 team-date duplicate rows in outcomes
    team_hist = {}
    for (tm, sn), g in lg.groupby(["team", "season"], sort=False):
        g = g.sort_values(["date_s", "gid"], kind="mergesort")
        team_hist[(tm, sn)] = (g["date_s"].to_numpy(), g["g_total"].to_numpy(float))
    # head-to-head prior totals per unordered pair (sorted by date, gid)
    h2h_hist = {}
    for r in all_g.itertuples(index=False):
        pair = tuple(sorted((str(r.home), str(r.away))))
        h2h_hist.setdefault(pair, []).append((r.date_s, str(r.gid), float(r.g_total)))
    for k in h2h_hist:
        h2h_hist[k].sort()

    f_f10, f_mom, f_h2h = [], [], []
    cov = {"f10": 0, "mom": 0, "h2h": 0}
    for r in kept.itertuples(index=False):
        d = str(r.pt_date)
        sn = int(r.season)
        line = float(r.line_total_close)
        h, a = str(r.hk), str(r.ak)

        def prior_vals(team):
            if (team, sn) not in team_hist:
                return np.array([], dtype=float)
            ds, vs = team_hist[(team, sn)]
            m = ds < d
            return vs[m]

        vh, va = prior_vals(h), prior_vals(a)
        if len(vh) >= 5 and len(va) >= 5:
            mh = float(np.mean(vh[-10:]))
            ma = float(np.mean(va[-10:]))
            f_f10.append(line - 0.5 * (mh + ma))
            cov["f10"] += 1
        else:
            f_f10.append(np.nan)
        if len(vh) >= 10 and len(va) >= 10:
            def mom(v):
                last5 = float(np.mean(v[-5:]))
                prev = float(np.mean(v[-15:-5]))
                return last5 - prev
            f_mom.append(0.5 * (mom(vh) + mom(va)))
            cov["mom"] += 1
        else:
            f_mom.append(np.nan)
        pair = tuple(sorted((h, a)))
        hh = [tot for ds, _g, tot in h2h_hist.get(pair, []) if ds < d]
        if len(hh) >= 2:
            f_h2h.append(line - float(np.mean(hh)))
            cov["h2h"] += 1
        else:
            f_h2h.append(np.nan)
    kept["total_vs_form10"] = f_f10
    kept["form_momentum"] = f_mom
    kept["h2h_total_gap"] = f_h2h
    report["factor_coverage"] = cov
    report["factor_coverage_note"] = "counts of matched panel games with non-missing strictly-prior factor"

    keep_cols = ["event_id", "gid", "pt_date", "utc_date", "match_date", "home_team", "away_team", "hk", "ak",
                 "hs", "as_", "total_points", "total_margin", "y", "season",
                 "has_two_snapshots", "n_snapshots_qual", "n_books_all", "quote_age_h",
                 "p_close", "p_open", "line_total_close", "line_total_open", "line_move",
                 "line_is_whole_close", "disp_close", "overround_close", "line_disp_close",
                 "nbooks_modal_close", "nbooks_close", "pin_line_close", "p_pin_close",
                 "pin_on_modal_close", "sharp_gap", "open_snapshot_ts",
                 "close_snapshot_ts", "commence_time",
                 "total_vs_form10", "form_momentum", "h2h_total_gap"]
    out = kept[keep_cols].copy()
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
        "baseline_coefs": base_coefs, "look_coefs": coefs,
        "fits_ok": bool(fits_ok), "max_abs_grad": float(max_grad),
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
    ev = pd.read_parquet(IN / "panel_608.parquet")
    val = validate_prior(IN)
    total_mism = int(val.get("mismatches", 0)) if val.get("available") else 0
    if total_mism:
        raise SystemExit(f"outcome score validation FAILED: {total_mism} mismatches: {val}")
    print("validate_prior", json.dumps({k: v for k, v in val.items() if k != "mismatch_sample"}), flush=True)
    d, join_rep = join_outcomes(ev, IN)
    print("join", json.dumps({k: v for k, v in join_rep.items()
                              if k not in ("unmatched_sample", "push_sample", "duplicate_match_gid_removed")}), flush=True)
    d.to_csv(OUT / "panel_608_scored.csv.gz", index=False, compression="gzip")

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
                              "mean_line_total_close": float(g["line_total_close"].mean())}
                     for k, g in d.groupby("season")},
        "date_range_pt": [str(d["pt_date"].min()), str(d["pt_date"].max())],
        "folds_definition": [
            {"fold": 1, "train": "season 2024", "test": "season 2025"},
            {"fold": 2, "train": "seasons 2024+2025", "test": "season 2026 (completed matched games as of PREREG)"}],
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
    pd.concat(pred_parts, ignore_index=True).to_csv(OUT / "test_preds_608.csv", index=False)
    (OUT / "meta_608.json").write_text(json.dumps({
        "join_report": join_rep, "settlement_validation": val,
        "factor_corr_with_y": corr_y, "seasons": results["seasons"],
        "date_range_pt": results["date_range_pt"], "panel_rows": results["panel_rows"]}, indent=2))
    print("elapsed_sec", round(time.time() - t0, 2), flush=True)


if __name__ == "__main__":
    main()
