#!/usr/bin/env python3
"""Round 619 Agent37 worker: fresh never-scored multi-season NCAAB
`alternate_spreads` closing-ladder walk-forward on the odds_api_historical
close_alts tape (comparator = closing bookmaker consensus DEVIGGED home-cover
probability, NOT a Kalshi price).

Inputs (AGENT37_INPUT_DIR):
  panel_619.parquet                          outcome-free rung panel from preflight_619.py
  games.parquet                              data/cbb/games.parquet (all seasons)
  legs_*.csv                                 four prior settled NCAAB leg CSVs (mapper validation)

Outcome rule (frozen): home covers rung L iff hs + L > as_; exact pushes
(|hs + L - as_| < 1e-9) dropped; y = 1(cover). Team-name matcher and orientation
handling are the round 601 NCAAB matcher.

Looks (zero refit):
  look1_rung_distance          factor rung_distance = |rung - main_rung|, all rows
  look2_cross_book_dispersion  factor disp (std across books ddof=1), n_books>=2
  look3_whole_number_rung      factor is_whole_rung (rung is an integer), all rows

Baseline per fold (training rows only): logistic MLE
  y ~ 1 + logit(p_raw) + z_rung   (z_rung train-standardized)
Challenger: baseline + z(factor) with training-only mean/sd.

Folds: fold 1 train season 2024 -> test season 2025; fold 2 train 2024+2025 ->
test season 2026. Season = year if pt month >= 8 else year - 1.

Writes result.json, test_preds_619.csv, panel_619_scored.csv.gz, meta_619.json
to AGENT37_OUTPUT_DIR.
"""
from __future__ import annotations

import json
import os
import re
import time
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

EPS = 1e-6
SEED = 20261931
B_BOOT = 2000
LOOKS = [
    ("look1_rung_distance", "rung_distance"),
    ("look2_cross_book_dispersion", "disp"),
    ("look3_whole_number_rung", "is_whole_rung"),
]
SAMPLE_ID = "oa_hist_ncaab_alt_spreads_microstructure_wf_2025_2027"

ABBR = {
    "st": "state", "univ": "university", "intl": "international",
    "cal": "california", "csu": "cal state", "fiu": "florida international",
    "gw": "george washington", "sfsu": "san francisco state",
    "sbu": "st bonaventure", "ut": "texas", "utsa": "texas san antonio",
    "unlv": "nevada las vegas", "umbc": "maryland baltimore county",
    "uic": "illinois chicago", "siu": "southern illinois",
    "smiss": "southern mississippi", "umkc": "kansas city",
    "pitt": "pittsburgh",
}
STOP = {"at", "vs", "and", "of", "the"}


def tokens(x):
    x = str(x).lower().replace("&", " and ").replace("&amp;", " and ")
    x = x.replace("'", "").replace(".", " ").replace("-", " ")
    x = re.sub(r"[^a-z0-9 ]", " ", x)
    x = x.replace("ole miss", "mississippi")
    flat = []
    for t in x.split():
        t = ABBR.get(t, t)
        flat.extend(t.split())
    return [t for t in flat if t and t not in STOP]


def tscore(ta, tb):
    s = set(ta)
    t = set(tb)
    if not s or not t:
        return 0.0
    inter = len(s & t)
    if inter == 0:
        return 0.0
    return max(inter / min(len(s), len(t)), inter / len(s | t))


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


def design(d, z_rung):
    L = logit(d["p_raw"].to_numpy(float))
    return np.column_stack([np.ones(len(d)), L, z_rung])


def terciles_desc(xt, y_te, p_raw_te, pb):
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
            "hit_cover": float(y_te[m].mean()),
            "mean_p_raw": float(p_raw_te[m].mean()),
            "mean_p_base": float(pb[m].mean()),
        }
    return desc


def run_look(d, look_name, factor, rng):
    d = d.reset_index(drop=True)
    y = d["y"].to_numpy(float)
    x = d[factor].to_numpy(float)
    p_raw = d["p_raw"].to_numpy(float)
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
        rung_tr = d.loc[tr, "rung"].to_numpy(float)
        rung_mu = float(rung_tr.mean())
        rung_sd = float(rung_tr.std(ddof=0))
        assert np.isfinite(rung_sd) and rung_sd > 0
        z_rung = (d["rung"].to_numpy(float) - rung_mu) / rung_sd

        Xtr_base = design(d.loc[tr], z_rung[tr])
        Xte_base = design(d.loc[te], z_rung[te])
        b_base, g_base, it_base = fit_logistic(Xtr_base, y[tr])
        max_grad = max(max_grad, g_base)
        if g_base > 1e-4:
            fits_ok = False
        base_coefs.append({"fold": fold_id, "coef": {
            "const": float(b_base[0]), "logit_p": float(b_base[1]),
            "z_rung": float(b_base[2])},
            "rung_mu_train": rung_mu, "rung_sd_train": rung_sd,
            "max_abs_grad": g_base, "iters": it_base, "n_train": int(tr.sum())})
        p_base[te] = sigmoid(Xte_base @ b_base)

        Xtr = np.column_stack([Xtr_base, z[tr]])
        Xte = np.column_stack([Xte_base, z[te]])
        b, g, it = fit_logistic(Xtr, y[tr])
        max_grad = max(max_grad, g)
        if g > 1e-4:
            fits_ok = False
        coefs.append({"fold": fold_id, "coef": {
            "const": float(b[0]), "logit_p": float(b[1]), "z_rung": float(b[2]),
            f"z_{factor}": float(b[3])},
            "factor_mu_train": mu, "factor_sd_train": sd,
            "rung_mu_train": rung_mu, "rung_sd_train": rung_sd,
            "max_abs_grad": g, "iters": it, "n_train": int(tr.sum())})
        p_chal[te] = sigmoid(Xte @ b)

    idx = np.where(fold_of_row > 0)[0]
    assert np.isfinite(p_base[idx]).all() and np.isfinite(p_chal[idx]).all()
    y_te = y[idx]; pb = p_base[idx]; pc = p_chal[idx]
    g_te = gid[idx]; xt = x[idx]; p_raw_te = p_raw[idx]

    db = (pc - y_te) ** 2 - (pb - y_te) ** 2
    dl = (-(y_te * np.log(np.clip(pc, 1e-12, 1 - 1e-12)) + (1 - y_te) * np.log(np.clip(1 - pc, 1e-12, 1 - 1e-12)))
          + (y_te * np.log(np.clip(pb, 1e-12, 1 - 1e-12)) + (1 - y_te) * np.log(np.clip(1 - pb, 1e-12, 1 - 1e-12))))
    lo, hi, pval = cluster_boot(db, g_te, rng)
    lo_ll, hi_ll, p_ll = cluster_boot(dl, g_te, rng)

    by_fold = {}
    for f in (1, 2):
        m = fold_of_row[idx] == f
        by_fold[str(f)] = {"n": int(m.sum()),
                           "n_games": int(len(np.unique(g_te[m]))),
                           "brier_base": brier(pb[m], y_te[m]),
                           "brier_chal": brier(pc[m], y_te[m]),
                           "dBrier": float(np.mean(db[m])),
                           "dLogLoss": float(np.mean(dl[m]))}

    res = {
        "factor": factor,
        "panel_rows": int(len(d)), "panel_games": int(d["gid"].nunique()),
        "n": int(len(y_te)), "games": int(len(np.unique(g_te))),
        "brier_base": brier(pb, y_te), "brier_chal": brier(pc, y_te),
        "brier_p_raw": brier(p_raw_te, y_te),
        "dBrier": float(np.mean(db)), "dBrier_ci": [lo, hi], "dBrier_raw_p": pval,
        "ll_base": logloss(pb, y_te), "ll_chal": logloss(pc, y_te),
        "dLogLoss": float(np.mean(dl)), "dLogLoss_ci": [lo_ll, hi_ll], "dLogLoss_raw_p": p_ll,
        "hit_cover": float(np.mean(y_te)),
        "mean_p_base": float(np.mean(pb)), "mean_p_chal": float(np.mean(pc)),
        "mean_p_raw": float(np.mean(p_raw_te)),
        "by_fold": by_fold,
        "both_folds_same_sign": bool(by_fold["1"]["dBrier"] * by_fold["2"]["dBrier"] > 0),
        "baseline_coefs": base_coefs,
        "look_coefs": coefs,
        "fits_ok": bool(fits_ok),
        "max_abs_grad": float(max_grad),
        "descriptive_terciles": terciles_desc(xt, y_te, p_raw_te, pb),
    }
    preds = pd.DataFrame({
        "look": look_name, "gid": g_te, "fold": fold_of_row[idx],
        "pt_date": d.loc[idx, "pt_date"].astype(str).to_numpy(),
        "rung": d.loc[idx, "rung"].to_numpy(float),
        "y": y_te.astype(int), "p_raw": p_raw_te, f"factor_{factor}": xt,
        "p_base": pb, "p_chal": pc,
    })
    return res, preds


def _find(IN, name):
    for base in (IN, Path("."), Path("/home/node/agent37-job")):
        if (base / name).exists():
            return base / name
        hits = list(base.rglob(name))
        if hits:
            return hits[0]
    raise FileNotFoundError(name)


def validate_prior(allg):
    files = [
        ("r589_dec28_residual", "legs_dec28_qtl_ncaab_residual.csv"),
        ("r591_dec28_tracker", "legs_dec28_qtl_ncaab_tracker.csv"),
        ("r596_dec28_residual_nonchalk", "legs_dec28_ncaab_residual_nonchalk_yes.csv"),
        ("r555_dec18_23", "legs_dec18_19_21_22_23_qtl_ncaab_nfl_residual.csv"),
    ]
    res = {}
    for name, fn in files:
        try:
            path = _find(Path(os.environ.get("AGENT37_INPUT_DIR", ".")), fn)
        except FileNotFoundError:
            res[name] = {"available": False}
            continue
        d = pd.read_csv(path)
        if "sport" in d.columns:
            d = d[d["sport"].astype(str).str.upper() == "NCAAB"]
        d = d[d["y"].notna()]
        total = len(d)
        covered = 0
        covered_by_market = defaultdict(int)
        agree_sv = 0
        agree_y = 0
        mism = []
        miss_codes = 0
        miss_games = 0
        stat_missing = 0
        for r in d.itertuples(index=False):
            gid = str(r.game_id)
            if gid not in allg.index:
                miss_games += 1
                continue
            row = allg.loc[gid]
            if pd.isna(row["home_score"]) or pd.isna(row["away_score"]):
                miss_games += 1
                continue
            mk = str(getattr(r, "market", getattr(r, "market_type", ""))).lower()
            hs = float(row["home_score"])
            as_ = float(row["away_score"])
            if mk == "total":
                sv = hs + as_
                line = float(r.line)
                y = int(sv > line)
            else:
                code = re.sub(r"\d+$", "", str(r.ticker).split("-")[-1])
                hab = str(row["home_abbr"])
                aab = str(row["away_abbr"])
                if code not in (hab, aab):
                    miss_codes += 1
                    continue
                team = as_ if code == aab else hs
                opp = hs if code == aab else as_
                line = float(r.line) if pd.notna(r.line) else None
                if mk == "spread":
                    sv = team - opp
                    y = int(sv > line)
                else:
                    sv = team
                    y = int(team > opp)
            covered += 1
            covered_by_market[mk] += 1
            if pd.isna(r.stat_value):
                stat_missing += 1
            elif abs(sv - float(r.stat_value)) < 1e-9:
                agree_sv += 1
            else:
                mism.append({"ticker": str(r.ticker), "kind": "stat_value",
                             "got": sv, "stored": float(r.stat_value)})
            if y == int(r.y):
                agree_y += 1
            else:
                mism.append({"ticker": str(r.ticker), "kind": "y",
                             "got": y, "stored": int(r.y)})
        res[name] = {
            "available": True, "rows_settled": int(total), "covered": int(covered),
            "covered_by_market": dict(covered_by_market),
            "uncovered_team_code_not_direct_abbr": int(miss_codes),
            "uncovered_game_missing": int(miss_games),
            "agree_stat_value": int(agree_sv), "agree_y": int(agree_y),
            "stat_value_missing_stored": int(stat_missing),
            "mismatches": len(mism), "mismatch_sample": mism[:10],
        }
    total_m = sum(v.get("mismatches", 0) for v in res.values() if v.get("available"))
    res["_total_mismatches"] = int(total_m)
    res["_any_available"] = bool(any(v.get("available") for v in res.values()))
    return res


def load_games(IN):
    g = pd.read_parquet(_find(IN, "games.parquet"))
    g["gid"] = g["game_id"].astype(str)
    g["gd"] = pd.to_datetime(g["start_utc"], utc=True).dt.tz_convert(
        "America/Los_Angeles").dt.strftime("%Y-%m-%d")
    g["hs"] = pd.to_numeric(g["home_score"], errors="coerce")
    g["as_"] = pd.to_numeric(g["away_score"], errors="coerce")
    allg = g.drop_duplicates("gid").set_index("gid")
    sc = g[g["season"].isin([2025, 2026, 2027])].copy()
    sc = sc[(sc["state"] == "post") & (sc["final"] == True)]
    sc = sc[sc["hs"].notna() & sc["as_"].notna()].copy()
    by_date = defaultdict(list)
    for r in sc.itertuples(index=False):
        ht = [tokens(r.home_name), tokens(r.home_display)]
        at = [tokens(r.away_name), tokens(r.away_display)]
        by_date[r.gd].append((str(r.game_id), r.gd, ht, at, float(r.hs), float(r.as_)))
    return by_date, len(sc), allg


def match_event(home_team, away_team, pt_date, utc_date, by_date):
    th = tokens(home_team)
    ta = tokens(away_team)
    d0 = date.fromisoformat(pt_date)
    cands = []
    for k in (-1, 0, 1):
        dd = (d0 + timedelta(days=k)).isoformat()
        for gid, gd, hlist, alist, hs, as_ in by_date.get(dd, []):
            sh = max(tscore(th, x) for x in hlist)
            sa = max(tscore(ta, x) for x in alist)
            so = max(tscore(th, x) for x in alist)
            sao = max(tscore(ta, x) for x in hlist)
            sc_or = min(sh, sa)
            sc_re = min(so, sao)
            if max(sc_or, sc_re) >= 0.5:
                sc = max(sc_or, sc_re)
                dpt = abs((date.fromisoformat(gd) - d0).days)
                dut = abs((date.fromisoformat(gd) - date.fromisoformat(utc_date)).days)
                cands.append((sc, min(dpt, dut), dpt, dut,
                              "oriented" if sc_or >= sc_re else "reversed",
                              gid, gd, hs, as_))
    if not cands:
        return None, 0
    cands.sort(key=lambda t: (-t[0], t[1], t[2], t[3], t[5]))
    best = cands[0]
    ties = [c for c in cands if c[0] == best[0] and c[1] == best[1]
            and c[2] == best[2] and c[3] == best[3] and c[5] != best[5]]
    if ties:
        return None, len(ties)
    return best, 0


def join_outcomes(panel, by_date):
    ev = panel.drop_duplicates(["sport", "event_id"]).copy()
    rep = {"events_in_panel": int(len(ev)), "matched": 0, "unmatched": 0,
           "ambiguous": 0, "unmatched_sample": [], "ambiguous_sample": []}
    recs = []
    for r in ev.itertuples(index=False):
        best, nties = match_event(str(r.home_team), str(r.away_team),
                                  str(r.pt_date), str(r.utc_date), by_date)
        if best is None:
            if nties > 0:
                rep["ambiguous"] += 1
                if len(rep["ambiguous_sample"]) < 10:
                    rep["ambiguous_sample"].append({"event_id": str(r.event_id),
                                                    "pt_date": str(r.pt_date),
                                                    "home": str(r.home_team),
                                                    "away": str(r.away_team)})
            else:
                rep["unmatched"] += 1
                if len(rep["unmatched_sample"]) < 25:
                    rep["unmatched_sample"].append({"event_id": str(r.event_id),
                                                    "pt_date": str(r.pt_date),
                                                    "home": str(r.home_team),
                                                    "away": str(r.away_team)})
            continue
        rep["matched"] += 1
        sc, mdd, dpt, dut, orient, gid, gd, hs_g, as_g = best
        if orient == "reversed":
            hs_odds, as_odds = as_g, hs_g
        else:
            hs_odds, as_odds = hs_g, as_g
        recs.append({"event_id": str(r.event_id), "gid": gid, "match_date": gd,
                     "match_orientation": orient,
                     "hs": float(hs_odds), "as_": float(as_odds)})
    meta = pd.DataFrame(recs)
    joined = panel.merge(meta, on="event_id", how="left")
    return joined, rep


def main():
    t0 = time.time()
    IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
    OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./out"))
    OUT.mkdir(parents=True, exist_ok=True)
    panel = pd.read_parquet(_find(IN, "panel_619.parquet"))
    by_date, n_sc_games, allg = load_games(IN)

    val = validate_prior(allg)
    if val["_total_mismatches"] != 0:
        raise SystemExit(f"settlement-mapper validation FAILED: {json.dumps(val)[:1500]}")
    if not val["_any_available"]:
        raise SystemExit("settlement-mapper validation: no prior leg CSV available")

    panel["event_id"] = panel["event_id"].astype(str)
    panel["sport"] = panel["sport"].astype(str)
    panel["pt_date"] = panel["pt_date"].astype(str)
    panel["utc_date"] = panel["utc_date"].astype(str)
    for c in ("rung", "p_raw", "n_books", "disp", "overround_mean", "ladder_len",
              "main_rung", "rung_distance", "is_whole_rung", "logit_p"):
        panel[c] = pd.to_numeric(panel[c], errors="coerce")
    panel = panel[(panel["p_raw"] > 0) & (panel["p_raw"] < 1)].copy()

    joined, rep = join_outcomes(panel, by_date)
    matched = joined[joined["gid"].notna()].copy()
    # dedupe multiple events matching the same game_id: keep event with most rows
    cnt = matched.groupby("event_id").size().rename("n_rows").reset_index()
    gmap = matched[["event_id", "gid"]].drop_duplicates()
    cnt = cnt.merge(gmap, on="event_id")
    by_gid = cnt.sort_values(["gid", "n_rows", "event_id"],
                             ascending=[True, False, True])
    keep_ev = set(by_gid.groupby("gid").head(1)["event_id"])
    dup_dropped = sorted(set(cnt["event_id"]) - keep_ev)
    matched = matched[matched["event_id"].isin(keep_ev)].copy()
    rep["duplicate_gid_events_dropped"] = int(len(dup_dropped))
    rep["duplicate_gid_events_dropped_sample"] = dup_dropped[:15]
    rep["reversed_orientation_events"] = int((matched.groupby("event_id")["match_orientation"]
                                              .first() == "reversed").sum())

    matched["hs"] = pd.to_numeric(matched["hs"], errors="coerce")
    matched["as_"] = pd.to_numeric(matched["as_"], errors="coerce")
    matched["margin"] = matched["hs"] + matched["rung"] - matched["as_"]
    n_pushes = int((matched["margin"].abs() < 1e-9).sum())
    d = matched[matched["margin"].abs() >= 1e-9].copy()
    d["y"] = (d["margin"] > 0).astype(int)
    d["gid"] = d["gid"].astype(str)
    dpt = pd.to_datetime(d["pt_date"])
    d["season"] = np.where(dpt.dt.month >= 8, dpt.dt.year, dpt.dt.year - 1).astype(int)

    rep["matched_panel_rows_before_push"] = int(len(matched))
    rep["pushes_dropped"] = n_pushes
    rep["settled_panel_rows"] = int(len(d))
    rep["settled_events"] = int(d["event_id"].nunique())
    rep["unique_gids"] = int(d["gid"].nunique())
    rep["y_ones"] = int(d["y"].sum())
    rep["y_mean"] = float(d["y"].mean())
    rep["by_season_rows"] = {str(int(k)): int(v) for k, v in d["season"].value_counts().sort_index().items()}
    rep["by_season_gids"] = {str(int(k)): int(v) for k, v in
                             d.groupby("season")["gid"].nunique().sort_index().items()}
    rep["pt_date_range"] = [str(d["pt_date"].min()), str(d["pt_date"].max())]
    rep["rung_desc"] = {"min": float(d["rung"].min()), "max": float(d["rung"].max()),
                        "mean": float(d["rung"].mean())}
    rep["p_raw_desc"] = {"mean": float(d["p_raw"].mean()), "sd": float(d["p_raw"].std(ddof=1)),
                         "median": float(d["p_raw"].median())}
    print("join_report", json.dumps({k: v for k, v in rep.items()
                                      if k not in ("unmatched_sample", "ambiguous_sample")}),
          flush=True)

    corr_y = {}
    for _, factor in LOOKS:
        sub = d[d[factor].notna()]
        cc = float(sub[factor].corr(sub["y"]))
        corr_y[f"pooled:{factor}"] = cc
        assert abs(cc) < 0.25, (factor, cc)
    corr_y["pooled:logit_p~y"] = float(logit(d["p_raw"]).corr(d["y"]))

    results = {
        "sample_id": SAMPLE_ID,
        "panel_rows": int(len(d)),
        "panel_events": rep["settled_events"],
        "panel_games": rep["unique_gids"],
        "folds_definition": [
            {"fold": 1, "train": "season 2024 (Nov24-Apr25)", "test": "season 2025 (Nov25-Apr26)"},
            {"fold": 2, "train": "seasons 2024+2025", "test": "season 2026 (Nov26-Dec26)"},
        ],
        "join_report": rep,
        "settlement_validation": val,
        "factor_corr_with_y": corr_y,
        "looks": {},
        "fits_ok": True,
        "max_abs_grad": 0.0,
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
    pd.concat(pred_parts, ignore_index=True).to_csv(OUT / "test_preds_619.csv", index=False)
    d.to_csv(OUT / "panel_619_scored.csv.gz", index=False, compression="gzip")
    meta = {"join_report": rep, "settlement_validation": val, "sample_id": SAMPLE_ID,
            "worker_seconds": round(time.time() - t0, 1)}
    (OUT / "meta_619.json").write_text(json.dumps(meta, indent=2))
    print("elapsed_sec", round(time.time() - t0, 2), flush=True)


if __name__ == "__main__":
    main()
