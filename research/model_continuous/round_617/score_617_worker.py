#!/usr/bin/env python3
"""Round 617 Agent37 worker: fresh never-scored multi-season (2024-25 and
2025-26 seasons) NBA + NHL `alternate_spreads` closing-ladder walk-forward on
the odds_api_historical close_alts tape (comparator = closing bookmaker
consensus DEVIGGED home-cover probability, NOT a Kalshi price).

Inputs (AGENT37_INPUT_DIR):
  panel_617.parquet            outcome-free rung panel from preflight_617.py
  outcomes_full_617.parquet    (sport, gid, date, home, away, hs, as_)
  val_nba_games.parquet        score-table validation source (NBA)
  val_nhl_panel598.csv.gz      score-table validation source (NHL)

Outcome rule (frozen): home covers rung L iff hs + L > as_; exact pushes
(|hs + L - as_| < 1e-9) dropped; y = 1(cover).

Looks (zero refit):
  look1_rung_distance          factor rung_distance = |rung - main_rung|, all rows
  look2_cross_book_dispersion  factor disp (std across books ddof=1), n_books>=2
  look3_whole_number_rung      factor is_whole_rung = 1(integer rung), all rows

Baseline per fold (training rows only): logistic MLE
  y ~ 1 + logit(p_raw) + z_rung + I(sport == nhl)   (z_rung train-standardized)
Challenger: baseline + z(factor) with training-only mean/sd.

Writes result.json, test_preds_617.csv, panel_617_scored.csv.gz, meta_617.json
to AGENT37_OUTPUT_DIR.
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
SEED = 20261741
B_BOOT = 2000
SPORTS = ("nba", "nhl")
LOOKS = [
    ("look1_rung_distance", "rung_distance"),
    ("look2_cross_book_dispersion", "disp"),
    ("look3_whole_number_rung", "is_whole_rung"),
]
SAMPLE_ID = "oa_hist_alt_spreads_microstructure_multi_season_wf_2024_2026"

NBA_NAME2ABBR = {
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
NHL_TM = {'Anaheim Ducks': 'ANA', 'Boston Bruins': 'BOS', 'Buffalo Sabres': 'BUF',
          'Calgary Flames': 'CGY', 'Carolina Hurricanes': 'CAR', 'Chicago Blackhawks': 'CHI',
          'Colorado Avalanche': 'COL', 'Columbus Blue Jackets': 'CBJ', 'Dallas Stars': 'DAL',
          'Detroit Red Wings': 'DET', 'Edmonton Oilers': 'EDM', 'Florida Panthers': 'FLA',
          'Los Angeles Kings': 'LAK', 'Minnesota Wild': 'MIN', 'Montréal Canadiens': 'MTL',
          'Nashville Predators': 'NSH', 'New Jersey Devils': 'NJD', 'New York Islanders': 'NYI',
          'New York Rangers': 'NYR', 'Ottawa Senators': 'OTT', 'Philadelphia Flyers': 'PHI',
          'Pittsburgh Penguins': 'PIT', 'San Jose Sharks': 'SJS', 'Seattle Kraken': 'SEA',
          'St Louis Blues': 'STL', 'Tampa Bay Lightning': 'TBL', 'Toronto Maple Leafs': 'TOR',
          'Utah Mammoth': 'UTA', 'Utah Hockey Club': 'UTA', 'Vancouver Canucks': 'VAN',
          'Vegas Golden Knights': 'VGK', 'Washington Capitals': 'WSH', 'Winnipeg Jets': 'WPG'}
TEAM_MAP = {"nba": NBA_NAME2ABBR, "nhl": NHL_TM}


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
    nhl = (d["sport"].astype(str).to_numpy() == "nhl").astype(float)
    return np.column_stack([np.ones(len(d)), L, z_rung, nhl])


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
            "hit_over": float(y_te[m].mean()),
            "mean_p_raw": float(p_raw_te[m].mean()),
            "mean_p_base": float(pb[m].mean()),
        }
    return desc


def run_look(d, look_name, factor, rng):
    d = d.reset_index(drop=True)
    pt = d["pt_date"].astype(str).to_numpy()
    y = d["y"].to_numpy(float)
    x = d[factor].to_numpy(float)
    p_raw = d["p_raw"].to_numpy(float)
    gid = (d["sport"].astype(str) + ":" + d["gid"].astype(str)).to_numpy()
    sp_all = d["sport"].astype(str).to_numpy()

    p_base = np.full(len(d), np.nan)
    p_chal = np.full(len(d), np.nan)
    fold_of_row = np.zeros(len(d), dtype=int)
    coefs, base_coefs = [], []
    fits_ok = True
    max_grad = 0.0

    folds = [
        (1, pt < "2025-09-01", (pt >= "2025-09-01") & (pt <= "2025-12-31")),
        (2, pt < "2026-01-01", (pt >= "2026-01-01") & (pt < "2026-09-01")),
    ]
    for fold_id, tr, te in folds:
        tr = np.asarray(tr, dtype=bool)
        te = np.asarray(te, dtype=bool)
        assert tr.sum() > 0 and te.sum() > 0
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
            "z_rung": float(b_base[2]), "is_nhl": float(b_base[3])},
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
            "is_nhl": float(b[3]), f"z_{factor}": float(b[4])},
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
    by_sport = {}
    sp_te = sp_all[idx]
    for sp in SPORTS:
        m = sp_te == sp
        if m.sum() == 0:
            continue
        by_sport[sp] = {"n": int(m.sum()), "games": int(len(np.unique(g_te[m]))),
                        "brier_base": brier(pb[m], y_te[m]),
                        "brier_chal": brier(pc[m], y_te[m]),
                        "dBrier": float(np.mean(db[m])),
                        "dLogLoss": float(np.mean(dl[m])),
                        "hit_over": float(np.mean(y_te[m])),
                        "mean_p_raw": float(np.mean(p_raw_te[m]))}

    res = {
        "factor": factor,
        "panel_rows": int(len(d)), "panel_games": int(d.groupby(["sport", "gid"]).ngroups),
        "n": int(len(y_te)), "games": int(len(np.unique(g_te))),
        "brier_base": brier(pb, y_te), "brier_chal": brier(pc, y_te),
        "brier_p_raw": brier(p_raw_te, y_te),
        "dBrier": float(np.mean(db)), "dBrier_ci": [lo, hi], "dBrier_raw_p": pval,
        "ll_base": logloss(pb, y_te), "ll_chal": logloss(pc, y_te),
        "dLogLoss": float(np.mean(dl)), "dLogLoss_ci": [lo_ll, hi_ll], "dLogLoss_raw_p": p_ll,
        "hit_over": float(np.mean(y_te)),
        "mean_p_base": float(np.mean(pb)), "mean_p_chal": float(np.mean(pc)),
        "mean_p_raw": float(np.mean(p_raw_te)),
        "by_fold": by_fold,
        "by_sport": by_sport,
        "both_folds_same_sign": bool(by_fold["1"]["dBrier"] * by_fold["2"]["dBrier"] > 0),
        "baseline_coefs": base_coefs,
        "look_coefs": coefs,
        "fits_ok": bool(fits_ok),
        "max_abs_grad": float(max_grad),
        "descriptive_terciles": terciles_desc(xt, y_te, p_raw_te, pb),
    }
    preds = pd.DataFrame({
        "look": look_name, "gid": g_te, "sport": sp_te, "fold": fold_of_row[idx],
        "pt_date": pt[idx], "rung": d.loc[idx, "rung"].to_numpy(float),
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


def join_outcomes(panel, outcomes):
    by_pair = defaultdict(list)
    for r in outcomes.itertuples(index=False):
        by_pair[(str(r.sport), str(r.home), str(r.away))].append(
            (str(r.date), str(r.gid), float(r.hs), float(r.as_)))
    ev = panel.drop_duplicates(["sport", "event_id"]).copy()
    rep = {"events_in_panel": int(len(ev)), "matched": 0, "unmatched": 0,
           "ambiguous": 0, "unmapped": 0,
           "by_sport": {sp: {"matched": 0, "unmatched": 0, "ambiguous": 0, "unmapped": 0}
                        for sp in SPORTS},
           "unmatched_sample": []}
    match = {}
    for r in ev.itertuples(index=False):
        sp = str(r.sport)
        mp = TEAM_MAP[sp]
        hk = mp.get(str(r.home_team))
        ak = mp.get(str(r.away_team))
        if hk is None or ak is None:
            rep["unmapped"] += 1
            rep["by_sport"][sp]["unmapped"] += 1
            continue
        d_pt = date.fromisoformat(str(r.pt_date))
        d_utc = date.fromisoformat(str(r.utc_date))
        cands = []
        for gd, gid, hs, as_ in by_pair.get((sp, hk, ak), []):
            dg = date.fromisoformat(gd)
            dp = abs((dg - d_pt).days)
            dc = abs((dg - d_utc).days)
            if min(dp, dc) <= 1:
                cands.append((min(dp, dc), dp, dc, gd, gid, hs, as_))
        if not cands:
            rep["unmatched"] += 1
            rep["by_sport"][sp]["unmatched"] += 1
            if len(rep["unmatched_sample"]) < 25:
                rep["unmatched_sample"].append({"sport": sp, "event_id": str(r.event_id),
                                                "pt_date": str(r.pt_date), "home": hk, "away": ak,
                                                "home_name": str(r.home_team),
                                                "away_name": str(r.away_team)})
            continue
        cands.sort()
        best = cands[0]
        ties = [c for c in cands if c[:4] == best[:4] and c[4] != best[4]]
        if ties:
            rep["ambiguous"] += 1
            rep["by_sport"][sp]["ambiguous"] += 1
            continue
        rep["matched"] += 1
        rep["by_sport"][sp]["matched"] += 1
        match[(sp, str(r.event_id))] = {"gid": best[4], "match_date": best[3],
                                        "hs": best[5], "as_": best[6]}
    keys = list(match.keys())
    meta = pd.DataFrame([{"sport": k[0], "event_id": k[1], **match[k]} for k in keys])
    out = panel.merge(meta, on=["sport", "event_id"], how="left")
    return out, rep


def validate_scores(outcomes, IN):
    val = {}
    try:
        nv = pd.read_parquet(_find(IN, "val_nba_games.parquet")).rename(
            columns={"home_score": "hs_v", "away_score": "as_v"})
        nv["gid"] = nv["gid"].astype(str)
        a = outcomes[outcomes["sport"] == "nba"].copy()
        a["gid"] = a["gid"].astype(str)
        m = a.merge(nv[["gid", "hs_v", "as_v"]], on="gid", how="inner")
        val["nba_vs_batch19_games"] = {
            "compared": int(len(m)),
            "agree": int(((m["hs"] == m["hs_v"]) & (m["as_"] == m["as_v"])).sum()),
            "mismatches": int(((m["hs"] != m["hs_v"]) | (m["as_"] != m["as_v"])).sum()),
        }
    except Exception as e:  # pragma: no cover
        val["nba_vs_batch19_games"] = {"available": False, "error": str(e)}
    try:
        hv = pd.read_csv(_find(IN, "val_nhl_panel598.csv.gz"), usecols=["gid", "hs", "as_"])
        hv["gid"] = hv["gid"].astype(str)
        hv = hv.drop_duplicates("gid").rename(columns={"hs": "hs_v", "as_": "as_v"})
        b = outcomes[outcomes["sport"] == "nhl"].copy()
        b["gid"] = b["gid"].astype(str)
        m2 = b.merge(hv, on="gid", how="inner")
        val["nhl_vs_round598_panel"] = {
            "compared": int(len(m2)),
            "agree": int(((m2["hs"] == m2["hs_v"]) & (m2["as_"] == m2["as_v"])).sum()),
            "mismatches": int(((m2["hs"] != m2["hs_v"]) | (m2["as_"] != m2["as_v"])).sum()),
        }
    except Exception as e:  # pragma: no cover
        val["nhl_vs_round598_panel"] = {"available": False, "error": str(e)}
    return val


def main():
    t0 = time.time()
    IN = Path(os.environ.get("AGENT37_INPUT_DIR", "."))
    OUT = Path(os.environ.get("AGENT37_OUTPUT_DIR", "./out"))
    OUT.mkdir(parents=True, exist_ok=True)
    panel = pd.read_parquet(_find(IN, "panel_617.parquet"))
    outcomes = pd.read_parquet(_find(IN, "outcomes_full_617.parquet"))
    outcomes["gid"] = outcomes["gid"].astype(str)
    panel["event_id"] = panel["event_id"].astype(str)
    panel["sport"] = panel["sport"].astype(str)
    panel["pt_date"] = panel["pt_date"].astype(str)
    panel["utc_date"] = panel["utc_date"].astype(str)
    for c in ("rung", "p_raw", "n_books", "disp", "overround_mean", "ladder_len",
              "main_rung", "rung_distance", "is_whole_rung", "logit_p"):
        panel[c] = pd.to_numeric(panel[c], errors="coerce")
    panel = panel[(panel["p_raw"] > 0) & (panel["p_raw"] < 1)].copy()

    val = validate_scores(outcomes, IN)
    for k, v in val.items():
        if v.get("mismatches", 0) != 0:
            raise SystemExit(f"score-table validation FAILED: {k}: {v}")

    joined, rep = join_outcomes(panel, outcomes)
    matched = joined[joined["gid"].notna()].copy()
    matched["hs"] = pd.to_numeric(matched["hs"], errors="coerce")
    matched["as_"] = pd.to_numeric(matched["as_"], errors="coerce")
    matched["margin"] = matched["hs"] + matched["rung"] - matched["as_"]
    n_pushes = int((matched["margin"].abs() < 1e-9).sum())
    d = matched[matched["margin"].abs() >= 1e-9].copy()
    d["y"] = (d["margin"] > 0).astype(int)
    rep["matched_panel_rows_before_push"] = int(len(matched))
    rep["pushes_dropped"] = n_pushes
    rep["settled_panel_rows"] = int(len(d))
    rep["settled_events"] = int(d.groupby(["sport", "event_id"]).ngroups)
    rep["unique_gids"] = int(d["gid"].nunique())
    gc = d.groupby(["sport", "gid"])["event_id"].nunique()
    rep["multi_event_gids"] = int((gc > 1).sum())
    rep["y_ones"] = int(d["y"].sum())
    rep["y_mean"] = float(d["y"].mean())
    rep["by_sport_rows"] = {sp: int((d["sport"] == sp).sum()) for sp in SPORTS}
    rep["by_sport_events"] = {sp: int(d[d["sport"] == sp].groupby("event_id").ngroups)
                              for sp in SPORTS}
    rep["by_sport_gids"] = {sp: int(d[d["sport"] == sp]["gid"].nunique()) for sp in SPORTS}
    rep["pt_date_range"] = [str(d["pt_date"].min()), str(d["pt_date"].max())]
    rep["months_pt"] = {str(k): int(v) for k, v in
                        d["pt_date"].str[:7].value_counts().sort_index().items()}
    rep["rung_desc"] = {"min": float(d["rung"].min()), "max": float(d["rung"].max()),
                        "mean": float(d["rung"].mean())}
    rep["p_raw_desc"] = {"mean": float(d["p_raw"].mean()), "sd": float(d["p_raw"].std(ddof=1)),
                         "median": float(d["p_raw"].median())}
    print("join_report", json.dumps({k: v for k, v in rep.items() if k != "unmatched_sample"}),
          flush=True)

    corr_y = {}
    for _, factor in LOOKS:
        sub = d[d[factor].notna()]
        cc = float(sub[factor].corr(sub["y"]))
        corr_y[f"pooled:{factor}"] = cc
        assert abs(cc) < 0.25, (factor, cc)
        for sp in SPORTS:
            s2 = sub[sub["sport"] == sp]
            cc2 = float(s2[factor].corr(s2["y"]))
            corr_y[f"{sp}:{factor}"] = cc2
            assert abs(cc2) < 0.25, (factor, sp, cc2)

    results = {
        "sample_id": SAMPLE_ID,
        "panel_rows": int(len(d)),
        "panel_events": rep["settled_events"],
        "panel_games": rep["unique_gids"],
        "folds_definition": [
            {"fold": 1, "train": "pt_date < 2025-09-01 (season 2024-25)",
             "test": "2025-09-01..2025-12-31 (2025-26 first half)"},
            {"fold": 2, "train": "pt_date < 2026-01-01 (2024-25 + 2025 Sep-Dec)",
             "test": "2026-01-01..2026-08-31 (2025-26 second half)"},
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
    pd.concat(pred_parts, ignore_index=True).to_csv(OUT / "test_preds_617.csv", index=False)
    d.to_csv(OUT / "panel_617_scored.csv.gz", index=False, compression="gzip")
    meta = {"join_report": rep, "settlement_validation": val, "sample_id": SAMPLE_ID,
            "worker_seconds": round(time.time() - t0, 1)}
    (OUT / "meta_617.json").write_text(json.dumps(meta, indent=2))
    print("elapsed_sec", round(time.time() - t0, 2), flush=True)


if __name__ == "__main__":
    main()
