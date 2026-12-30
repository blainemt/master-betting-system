#!/usr/bin/env python3
"""Round 601 Agent37 worker: fresh NCAAB `game_snapshots` closing-total
walk-forward (comparator = closing bookmaker consensus, NOT a Kalshi price).

Reads the uploaded compact extract `AGENT37_INPUT_DIR/ncaab_totals_extract.parquet`
(or `sport=ncaab/` directory), `games.parquet` under AGENT37_INPUT_DIR/, and the
prior NCAAB settled-leg CSVs under AGENT37_INPUT_DIR/legs_*.csv for
settlement-mapper validation. Builds the event-level closing-total consensus
panel, joins final scores, validates the settlement mapper on prior settled
NCAAB legs, fits per-fold baseline and challenger logistic models for the 3
pre-registered looks, bootstraps by game cluster, and writes result.json,
panel_601.csv.gz, test_preds_601.csv and meta_601.json to AGENT37_OUTPUT_DIR.
Light memory (reads file by file).
"""
from __future__ import annotations

import glob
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
SEED = 20261315
B_BOOT = 2000
SAMPLE_ID = "oa_hist_ncaab_gamesnap_totals_wf_2025_2027"
LOOKS = [
    ("look1_close_overround", "overround_close"),
    ("look2_market_move_abs", "move_abs"),
    ("look3_cross_book_dispersion", "disp_close"),
]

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
    src = IN / "sport=ncaab"
    extract = IN / "ncaab_totals_extract.parquet"
    files = sorted(glob.glob(str(src / "*.parquet")))
    if not files and extract.exists():
        files = [str(extract)]
    if not files:
        raise SystemExit(f"no parquet files under {src} or {extract}")
    cols = ["snapshot_ts", "commence_time", "event_id", "home_team", "away_team",
            "bookmaker", "outcome", "point", "price"]
    parts = []
    rows_total = 0
    rows_tot = 0
    for f in files:
        if "ncaab_totals_extract" in f:
            d = pd.read_parquet(f)
            rows_total += int(len(d))
            rows_tot += int(len(d))
        else:
            d = pd.read_parquet(f, columns=cols + ["market"])
            rows_total += int(len(d))
            if len(d) == 0:
                continue
            d = d[d["market"].astype(str) == "totals"].copy()
            rows_tot += int(len(d))
        if len(d) == 0:
            continue
        d["snapshot_ts"] = pd.to_datetime(d["snapshot_ts"], utc=True, errors="coerce")
        d["commence_time"] = pd.to_datetime(d["commence_time"], utc=True, errors="coerce")
        d = d[d["snapshot_ts"].notna() & d["commence_time"].notna()]
        d = d[d["snapshot_ts"] < d["commence_time"]]
        if len(d) == 0:
            continue
        d["imp"] = imp(d["price"])
        d["point"] = pd.to_numeric(d["point"], errors="coerce")
        d = d[np.isfinite(d["imp"]) & (d["imp"] > 0) & (d["imp"] < 1) & d["point"].notna()]
        d["outcome"] = d["outcome"].astype(str)
        d = d[d["outcome"].isin(["Over", "Under"])]
        if len(d) == 0:
            continue
        piv = d.pivot_table(
            index=["event_id", "bookmaker", "snapshot_ts", "home_team", "away_team", "commence_time"],
            columns="outcome", values=["imp", "point"], aggfunc="mean")
        if len(piv) == 0:
            continue
        piv.columns = [f"{a}_{b}" for a, b in piv.columns]
        need = ["imp_Over", "imp_Under", "point_Over", "point_Under"]
        if any(c not in piv.columns for c in need):
            continue
        piv = piv.dropna(subset=need).reset_index()
        piv = piv[(piv["point_Over"] - piv["point_Under"]).abs() <= 1e-6].copy()
        if len(piv) == 0:
            continue
        piv["p_over"] = piv["imp_Over"] / (piv["imp_Over"] + piv["imp_Under"])
        piv["overround"] = piv["imp_Over"] + piv["imp_Under"] - 1.0
        parts.append(piv[["event_id", "bookmaker", "snapshot_ts", "home_team", "away_team",
                          "commence_time", "point_Over", "p_over", "overround"]])
    bk = pd.concat(parts, ignore_index=True)
    bk = bk[np.isfinite(bk["p_over"]) & (bk["p_over"] > 0) & (bk["p_over"] < 1)].copy()

    recs = []
    for (eid, ts), g in bk.groupby(["event_id", "snapshot_ts"], sort=False):
        vc = g["point_Over"].value_counts()
        maxc = int(vc.max())
        modal = float(sorted(vc[vc == maxc].index.tolist())[0])
        gm = g[g["point_Over"] == modal]
        n = int(len(gm))
        if n < 3:
            continue
        po = gm["p_over"].to_numpy(float)
        ov = gm["overround"].to_numpy(float)
        pin_rows = gm[gm["bookmaker"].astype(str).str.lower() == "pinnacle"]
        recs.append({
            "event_id": eid, "snapshot_ts": ts,
            "home_team": g["home_team"].iloc[0], "away_team": g["away_team"].iloc[0],
            "commence_time": g["commence_time"].iloc[0],
            "line_total": modal,
            "p_med": float(np.median(po)),
            "overround_med": float(np.median(ov)),
            "nbooks": n,
            "nbooks_all_snap": int(g["bookmaker"].nunique()),
            "disp": float(np.std(po, ddof=1)) if n >= 2 else np.nan,
            "p_pin": float(pin_rows["p_over"].iloc[0]) if len(pin_rows) else np.nan,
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
        "p_pin": "p_pin_close", "line_total": "line_close",
        "pin_on_modal": "pin_on_modal_close",
        "nbooks_all_snap": "nbooks_all_close_snap"}).copy()
    op = open_[["event_id", "snapshot_ts", "p_med", "overround_med", "nbooks", "line_total"]].rename(columns={
        "snapshot_ts": "open_snapshot_ts", "p_med": "p_open", "overround_med": "overround_open",
        "nbooks": "nbooks_open", "line_total": "line_close_open"}).copy()
    ev = ev.merge(op, on="event_id", how="left")
    ev = ev.merge(n_qual, on="event_id", how="left").merge(n_snap_raw, on="event_id", how="left").merge(
        n_books_all, on="event_id", how="left")
    ev["has_two_snapshots"] = ev["open_snapshot_ts"] < ev["close_snapshot_ts"]
    ev["quote_age_h"] = (ev["commence_time"] - ev["close_snapshot_ts"]).dt.total_seconds() / 3600.0
    two = ev["has_two_snapshots"]
    ev["move"] = np.where(two, logit(ev["p_close"]) - logit(ev["p_open"]), np.nan)
    ev["move_abs"] = np.abs(ev["move"])
    ev["sharp_gap"] = logit(ev["p_close"]) - logit(ev["p_pin_close"])
    ev["line_move"] = np.where(two, ev["line_close"] - ev["line_close_open"], np.nan)
    ev["pt_date"] = ev["commence_time"].dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    ev["utc_date"] = ev["commence_time"].dt.strftime("%Y-%m-%d")
    pt = pd.to_datetime(ev["pt_date"])
    ev["season"] = np.where(pt.dt.month >= 8, pt.dt.year, pt.dt.year - 1).astype(int)

    build_meta = {
        "files": len(files),
        "rows_total": rows_total,
        "rows_totals_pregame": rows_tot,
        "book_snapshot_rows": int(len(bk)),
        "events_close_ge3_modal_books": int(len(ev)),
        "events_two_qual_snapshots": int(ev["has_two_snapshots"].sum()),
        "events_pin_on_modal_close": int(ev["pin_on_modal_close"].fillna(False).sum()),
        "events_close_snap_ge3_total_books": int((ev["nbooks_all_close_snap"] >= 3).sum()),
        "months_pt": {str(k): int(v) for k, v in ev["pt_date"].str[:7].value_counts().sort_index().items()},
        "seasons": {str(k): int(v) for k, v in ev["season"].value_counts().sort_index().items()},
        "date_range_pt": [str(ev["pt_date"].min()), str(ev["pt_date"].max())],
        "n_books": int(bk["bookmaker"].nunique()),
        "events": ev,  # temporary; dropped before json write
    }
    return ev, build_meta


def load_games(IN: Path):
    g = pd.read_parquet(IN / "games.parquet")
    g["gid"] = g["game_id"].astype(str)
    g["gd"] = pd.to_datetime(g["start_utc"], utc=True).dt.tz_convert(
        "America/Los_Angeles").dt.strftime("%Y-%m-%d")
    allg = g.drop_duplicates("gid").set_index("gid")
    sc = g[g["season"].isin([2025, 2027])].copy()
    sc = sc[(sc["state"] == "post") & (sc["final"] == True)]
    sc = sc[sc["home_score"].notna() & sc["away_score"].notna()].copy()
    by_date = defaultdict(list)
    for r in sc.itertuples(index=False):
        ht = [tokens(r.home_name), tokens(r.home_display)]
        at = [tokens(r.away_name), tokens(r.away_display)]
        by_date[r.gd].append((str(r.game_id), r.gd, ht, at,
                              float(r.home_score), float(r.away_score)))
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


def validate_prior(allg, IN: Path):
    files = [
        ("r589_dec28_residual", IN / "legs_dec28_qtl_ncaab_residual.csv"),
        ("r591_dec28_tracker", IN / "legs_dec28_qtl_ncaab_tracker.csv"),
        ("r596_dec28_residual_nonchalk", IN / "legs_dec28_ncaab_residual_nonchalk_yes.csv"),
        ("r555_dec18_23", IN / "legs_dec18_19_21_22_23_qtl_ncaab_nfl_residual.csv"),
    ]
    res = {}
    for name, path in files:
        if not path.exists():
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
    return res


def join_outcomes(ev: pd.DataFrame, by_date, IN: Path, allg):
    rows = []
    unmatched = 0
    ambiguous = 0
    unmatched_sample = []
    ambiguous_sample = []
    for r in ev.itertuples(index=False):
        best, nties = match_event(r.home_team, r.away_team, r.pt_date, r.utc_date, by_date)
        if nties:
            ambiguous += 1
            if len(ambiguous_sample) < 15:
                ambiguous_sample.append({"event_id": str(r.event_id), "pt_date": str(r.pt_date),
                                         "home": str(r.home_team), "away": str(r.away_team),
                                         "nties": int(nties)})
            continue
        if best is None:
            unmatched += 1
            if len(unmatched_sample) < 15:
                unmatched_sample.append({"event_id": str(r.event_id), "pt_date": str(r.pt_date),
                                         "home": str(r.home_team), "away": str(r.away_team)})
            continue
        sc, dmin, dpt, dut, orient, gid, gd, hs, as_ = best
        rows.append({
            "event_id": str(r.event_id), "match_gid": str(gid), "match_date": gd,
            "match_score": float(sc), "match_orientation": orient,
            "hs_g": float(hs), "as_g": float(as_),
            "d_min": int(dmin), "d_pt": int(dpt), "d_utc": int(dut),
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
                   "away": str(r.away_team), "n_snapshots_qual": int(r.n_snapshots_qual),
                   "n_books_all": int(r.n_books_all)} for r in dup_removed.itertuples()]
    g = pd.read_parquet(IN / "games.parquet", columns=["game_id", "home_score", "away_score"])
    g["gid"] = g["game_id"].astype(str)
    gg = g.groupby("gid").agg(hs_n=("home_score", "nunique"), as_n=("away_score", "nunique"))
    conflict = set(gg[(gg.hs_n > 1) | (gg.as_n > 1)].index.astype(str))
    matched = matched[~matched["match_gid"].astype(str).isin(conflict)].copy()

    # Totals are invariant to home/away swap: no orientation swap applied.
    matched["hs"] = matched["hs_g"]
    matched["as_"] = matched["as_g"]
    matched["total_points"] = matched["hs"] + matched["as_"]
    matched["total_close"] = matched["line_close"]
    matched["over_margin"] = matched["total_points"] - matched["total_close"]
    pushes = matched[matched["over_margin"].abs() < 1e-9].copy()
    matched = matched[matched["over_margin"].abs() >= 1e-9].copy()
    matched["y"] = (matched["over_margin"] > 0).astype(int)
    rev = matched["match_orientation"].astype(str) == "reversed"

    report = {
        "events_in_panel_pre_join": int(len(ev)),
        "unmatched_events": int(unmatched),
        "ambiguous_events": int(ambiguous),
        "matched_events": int(n_before),
        "reversed_orientation_events_info_only": int(rev.sum()),
        "duplicate_match_gid_events_dropped": int(n_before - len(matched) - len(pushes)),
        "duplicate_match_gid_removed": dup_report,
        "score_conflict_gids": sorted(conflict),
        "push_events_dropped": int(len(pushes)),
        "push_sample": [{"event_id": str(r.event_id), "match_gid": str(r.match_gid),
                         "pt_date": str(r.pt_date), "total_points": float(r.total_points),
                         "line_close": float(r.total_close)}
                        for r in pushes.head(15).itertuples()],
        "panel_events": int(len(matched)),
        "matched_by_season_panel": {str(k): int(v) for k, v in matched["season"].value_counts().sort_index().items()},
        "matched_by_season_games": {str(k): int(v) for k, v in matched["match_gid"].str.split("_").str[0].value_counts().sort_index().items()},
        "y_ones": int(matched["y"].sum()),
        "unmatched_sample": unmatched_sample,
        "ambiguous_sample": ambiguous_sample,
    }
    keep_cols = ["event_id", "match_gid", "pt_date", "utc_date", "home_team", "away_team",
                 "match_date", "match_orientation", "hs", "as_", "total_points", "total_close",
                 "over_margin", "y", "p_close", "p_open", "line_close", "line_close_open",
                 "line_move", "nbooks_close", "nbooks_open",
                 "disp_close", "overround_close", "overround_open",
                 "p_pin_close", "pin_on_modal_close", "sharp_gap", "move", "move_abs",
                 "quote_age_h", "has_two_snapshots", "n_snapshots_all_pre",
                 "n_snapshots_qual", "n_books_all",
                 "open_snapshot_ts", "close_snapshot_ts", "commence_time", "season"]
    out = matched[keep_cols].copy()
    out["gid"] = out["match_gid"].astype(str)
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
    pt = d["pt_date"].astype(str).to_numpy()

    p_base = np.full(len(d), np.nan)
    p_chal = np.full(len(d), np.nan)
    fold_of_row = np.zeros(len(d), dtype=int)
    coefs, base_coefs = [], []
    fits_ok = True
    max_grad = 0.0

    folds = [
        (1, pt < "2025-01-01", (pt >= "2025-01-01") & (pt < "2025-08-01")),
        (2, pt < "2026-08-01", pt >= "2026-08-01"),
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
        "look": look_name, "gid": g_te, "fold": fold_of_row[idx], "season": d["season"].to_numpy(int)[idx],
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
    build_meta_json = {k: v for k, v in build_meta.items() if k != "events"}
    print("build", build_meta_json, flush=True)
    by_date, n_src_games, allg = load_games(IN)
    val = validate_prior(allg, IN)
    print("validate_prior", json.dumps(val)[:1200], flush=True)
    total_mism = sum(v.get("mismatches", 0) for v in val.values() if v.get("available"))
    if total_mism:
        raise SystemExit(f"settlement mapper validation FAILED: {total_mism} mismatches: {val}")
    d, join_rep = join_outcomes(ev, by_date, IN, allg)
    print("join", {k: v for k, v in join_rep.items() if k not in (
        "unmatched_sample", "ambiguous_sample", "push_sample", "duplicate_match_gid_removed")}, flush=True)
    d["pt_date"] = d["pt_date"].astype(str)
    for c in ("p_close", "p_open", "disp_close", "overround_close", "sharp_gap", "move_abs",
              "quote_age_h", "line_close", "line_move"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    assert ((d["p_close"] > 0) & (d["p_close"] < 1)).all()
    assert set(d["y"].unique()) <= {0, 1}
    assert d["event_id"].is_unique and d["gid"].is_unique
    d.to_csv(OUT / "panel_601.csv.gz", index=False, compression="gzip")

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
                              "mean_line_close": float(g["line_close"].mean())}
                     for k, g in d.groupby("season")},
        "date_range_pt": [str(d["pt_date"].min()), str(d["pt_date"].max())],
        "folds_definition": [
            {"fold": 1, "train": "pt_date < 2025-01-01 (Nov-Dec 2024)", "test": "2025-01-01 <= pt_date < 2025-08-01 (Jan-Apr 2025)"},
            {"fold": 2, "train": "pt_date < 2026-08-01 (full 2024-25)", "test": "pt_date >= 2026-08-01 (Dec 2026 partial)"}],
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
    pd.concat(pred_parts, ignore_index=True).to_csv(OUT / "test_preds_601.csv", index=False)
    (OUT / "meta_601.json").write_text(json.dumps({
        "build_meta": build_meta_json, "join_report": join_rep,
        "settlement_validation": val, "factor_corr_with_y": corr_y,
        "seasons": results["seasons"], "date_range_pt": results["date_range_pt"],
        "panel_rows": results["panel_rows"]}, indent=2))
    print("elapsed_sec", round(time.time() - t0, 2), flush=True)


if __name__ == "__main__":
    main()
