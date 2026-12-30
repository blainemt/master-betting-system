#!/usr/bin/env python3
"""Round 605 off-box scoring worker: fresh multi-season NBA `game_snapshots`
closing-spread walk-forward (comparator = closing bookmaker consensus on the
NBA spread, NOT a Kalshi price).

Inputs (AGENT37_INPUT_DIR):
  - panel_605.parquet (outcome-free event-level panel from preflight_605.py)
  - nba_outcomes_599.parquet (gid,date,home,away,hs,as_,srcs; earlier round)
  - nba_spread_prior_legs_605.csv (prior settled NBA KXNBASPREAD tickers,
    settlement-rule validation ONLY)

Validates the spread settlement rule on prior settled NBA spread legs, joins
final scores to the panel, fits per-fold baseline/challenger logistic models
for the 3 pre-registered looks, bootstraps by game cluster, and writes
result.json, panel_605_scored.csv.gz, test_preds_605.csv, meta_605.json to
AGENT37_OUTPUT_DIR.
"""
from __future__ import annotations

import json
import os
import re
import time
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

EPS = 1e-6
SEED = 20261325
B_BOOT = 2000
SAMPLE_ID = "oa_hist_nba_gamesnap_spreads_wf_2024_2026"
LOOKS = [
    ("look1_abs_line_close", "abs_line_close"),
    ("look2_line_dispersion", "line_disp_close"),
    ("look3_whole_line", "line_is_whole_close"),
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
    """Validate the Kalshi NBA spread cover rule on prior settled legs.
    y = 1 iff (team_score - opp_score) > line; compare to Kalshi result."""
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
        team = m.group(3)
        team = KALSHI_ALIAS.get(team, team)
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
        line = float(r.line)
        margin = (ts - os_) - line
        if abs(margin) < 1e-9:
            push += 1
            continue
        y_derived = int(margin > 0)
        y_stored = 1 if str(r.result) == "yes" else 0
        covered += 1
        if y_derived == y_stored:
            agree += 1
        else:
            mism.append({"ticker": t, "gid": gid, "team": team, "line": line,
                         "hs": float(row["hs"]), "as_": float(row["as_"]),
                         "derived_y": y_derived, "stored_y": y_stored})
    return {
        "available": True, "rows": int(len(legs)), "covered": int(covered),
        "agree_y": int(agree), "mismatches": len(mism), "mismatch_sample": mism[:10],
        "unparsed": int(miss_parse), "unmatched_game": int(miss_game), "push": int(push),
        "date_range": [str(legs["game_date_pt"].min()), str(legs["game_date_pt"].max())],
    }


def join_outcomes(ev: pd.DataFrame, IN: Path):
    oc = pd.read_parquet(IN / "nba_outcomes_599.parquet",
                         columns=["gid", "date", "home", "away", "hs", "as_"])
    oc["gid"] = oc["gid"].astype(str)
    oc["match_date"] = oc["date"].astype(str).str[:10]
    # cross-source conflict rule already applied in round 599; re-check per gid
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
    # ambiguous ties: same event -> multiple distinct gids with identical best sort key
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
    # NBA spread cover outcome: y = 1 iff (home_score - away_score) + line_home_close > 0
    kept["cover_margin"] = (kept["hs"] - kept["as_"]) + kept["line_home_close"]
    pushes = kept[kept["cover_margin"].abs() < 1e-9].copy()
    kept = kept[kept["cover_margin"].abs() >= 1e-9].copy()
    kept["y"] = (kept["cover_margin"] > 0).astype(int)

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
                         "line_home_close": float(r.line_home_close)}
                        for r in pushes.head(15).itertuples()],
        "panel_events": int(len(kept)),
        "unmatched_events": int(len(unmatched)),
        "unmatched_sample": [{"event_id": str(r.event_id), "pt_date": str(r.pt_date),
                              "home": str(r.home_team), "away": str(r.away_team),
                              "home_name": str(r.home_team), "away_name": str(r.away_team)}
                             for r in unmatched.head(15).itertuples()],
        "n_multi_game_windows": int((kept["n_games_in_window"] > 1).sum()),
        "matched_by_season_panel": {str(k): int(v) for k, v in kept["season"].value_counts().sort_index().items()},
        "y_ones": int(kept["y"].sum()),
    }
    keep_cols = ["event_id", "gid", "pt_date", "utc_date", "home_team", "away_team", "hk", "ak",
                 "hs", "as_", "cover_margin", "y", "season", "has_two_snapshots",
                 "n_snapshots_qual", "n_books_all", "quote_age_h",
                 "p_close", "p_open", "line_home_close", "line_home_open", "line_move",
                 "abs_line_close", "line_is_whole_close", "disp_close", "line_disp_close",
                 "nbooks_modal_close", "nbooks_close", "pin_line_close", "p_pin_close",
                 "pin_on_modal_close", "line_gap_pin_close", "open_snapshot_ts",
                 "close_snapshot_ts", "commence_time"]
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
    ev = pd.read_parquet(IN / "panel_605.parquet")
    val = validate_prior(IN)
    total_mism = int(val.get("mismatches", 0)) if val.get("available") else 0
    if total_mism:
        raise SystemExit(f"settlement mapper validation FAILED: {total_mism} mismatches: {val}")
    print("validate_prior", json.dumps({k: v for k, v in val.items() if k != "mismatch_sample"}), flush=True)
    d, join_rep = join_outcomes(ev, IN)
    print("join", json.dumps({k: v for k, v in join_rep.items()
                              if k not in ("unmatched_sample", "push_sample", "duplicate_match_gid_removed")}), flush=True)
    d.to_csv(OUT / "panel_605_scored.csv.gz", index=False, compression="gzip")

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
    pd.concat(pred_parts, ignore_index=True).to_csv(OUT / "test_preds_605.csv", index=False)
    (OUT / "meta_605.json").write_text(json.dumps({
        "join_report": join_rep, "settlement_validation": val,
        "factor_corr_with_y": corr_y, "seasons": results["seasons"],
        "date_range_pt": results["date_range_pt"], "panel_rows": results["panel_rows"]}, indent=2))
    print("elapsed_sec", round(time.time() - t0, 2), flush=True)


if __name__ == "__main__":
    main()
