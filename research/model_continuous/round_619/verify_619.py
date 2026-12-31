#!/usr/bin/env python3
"""Round 619 independent off-box verifier.

Re-derives from the raw outcome-free extract and `games.parquet`:
  - the devigged consensus rung table (book-pair devig, median across books,
    n_books, dispersion, mean overround, ladder_len, main_rung,
    rung_distance, is_whole_rung)
  - the outcome join (round 601 NCAAB team-name matcher, +/-1 day window,
    orientation swap, tie rules, duplicate-gid event drop)
  - the home-cover rule, pushes and y
  - fold counts, fits/predictions, every Brier/log-loss value, game-cluster
    bootstrap CIs/p-values, Holm p, shape flags, leakage guards and ledger rows.

Reads from AGENT37_INPUT_DIR:
  alt_spreads_619_extract.parquet, outcomes_identity_619.parquet (optional),
  games.parquet, legs_*.csv, panel_619.parquet, panel_619_scored.csv.gz,
  test_preds_619.csv, result.json, meta_619.json, ledger_rows_619.json
"""
from __future__ import annotations

import json
import os
import re
from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

IN = Path(os.environ["AGENT37_INPUT_DIR"]) if os.environ.get("AGENT37_INPUT_DIR") else Path(".")
OUT = Path(os.environ["AGENT37_OUTPUT_DIR"]) if os.environ.get("AGENT37_OUTPUT_DIR") else Path(".")
SAMPLE_ID = "oa_hist_ncaab_alt_spreads_microstructure_wf_2025_2027"
SEED = 20261931
B_BOOT = 2000
LOOKS = [
    ("look1_rung_distance", "rung_distance"),
    ("look2_cross_book_dispersion", "disp"),
    ("look3_whole_number_rung", "is_whole_rung"),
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
checks = []


def chk(name, cond, detail=""):
    checks.append({"name": name, "pass": bool(cond), "detail": str(detail)})


def _find(name):
    for base in (IN, Path("."), Path("/home/node/agent37-job")):
        if (base / name).exists():
            return base / name
        hits = list(base.rglob(name))
        if hits:
            return hits[0]
    raise FileNotFoundError(name)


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
    pc = np.clip(p, 1e-6, 1.0 - 1e-6)
    return np.log(pc / (1.0 - pc))


def fit_logistic(X, y, maxiter=100, tol=1e-9):
    X = X.astype(float)
    y = y.astype(float)
    n, k = X.shape
    beta = np.zeros(k)
    ridge = np.full(k, 1e-6)
    ridge[0] = 0.0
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
    return beta, float(np.max(np.abs(g)))


def brier(p, y):
    return float(np.mean((p - y) ** 2))


def logloss(p, y):
    pc = np.clip(p, 1e-12, 1.0 - 1e-12)
    return float(-np.mean(y * np.log(pc) + (1 - y) * np.log(1 - pc)))


def cluster_boot(d, gids, rng):
    df = pd.DataFrame({"g": gids, "d": d})
    agg = df.groupby("g", sort=True)["d"].agg(["sum", "count"])
    sums = agg["sum"].to_numpy()
    cnts = agg["count"].to_numpy()
    m = len(sums)
    idx = rng.integers(0, m, size=(B_BOOT, m))
    bs = sums[idx].sum(axis=1) / cnts[idx].sum(axis=1)
    lo, hi = np.percentile(bs, [2.5, 97.5])
    p_ge = (1 + np.sum(bs >= 0.0)) / (B_BOOT + 1)
    p_le = (1 + np.sum(bs <= 0.0)) / (B_BOOT + 1)
    return float(lo), float(hi), float(min(1.0, 2.0 * min(p_ge, p_le)))


def design(d, z_rung):
    L = logit(d["p_raw"].to_numpy(float))
    return np.column_stack([np.ones(len(d)), L, z_rung])


def rebuild_consensus():
    raw = pd.read_parquet(_find("alt_spreads_619_extract.parquet"))
    raw["price"] = pd.to_numeric(raw["price"], errors="coerce")
    raw["point"] = pd.to_numeric(raw["point"], errors="coerce")
    p = raw["price"].to_numpy(float)
    imp = np.where(p < 0, -p / (100.0 - p), 100.0 / (p + 100.0))
    ok = np.isfinite(imp) & (imp > 0) & (imp < 1)
    raw = raw[ok].copy()
    raw["imp"] = imp[ok]
    raw["L"] = np.where(raw["side"].astype(str).to_numpy() == "home",
                        raw["point"].to_numpy(float), -raw["point"].to_numpy(float))
    keys = ["sport", "event_id", "home_team", "away_team", "pt_date",
            "commence_time", "bookmaker", "L"]
    g = raw.groupby(keys + ["side"], as_index=False)["imp"].mean()
    h = g[g["side"] == "home"][keys + ["imp"]].rename(columns={"imp": "imp_h"})
    a = g[g["side"] == "away"][keys + ["imp"]].rename(columns={"imp": "imp_a"})
    bp = h.merge(a, on=keys, how="inner")
    bp = bp[(bp["imp_h"] > 0) & (bp["imp_a"] > 0)].copy()
    bp["p_book"] = bp["imp_h"] / (bp["imp_h"] + bp["imp_a"])
    bp["overround"] = bp["imp_h"] + bp["imp_a"] - 1.0
    n_pairs = int(len(bp))
    ck = ["sport", "event_id", "home_team", "away_team", "pt_date", "commence_time", "L"]
    grp = bp.groupby(ck, as_index=False)
    con = grp.agg(p_raw=("p_book", "median"), n_books=("bookmaker", "nunique"),
                  overround_mean=("overround", "mean")).reset_index(drop=True)
    tmp = bp.groupby(ck)["p_book"].agg(["size", "mean", "std"]).reset_index()
    tmp = tmp.rename(columns={"size": "n_pb", "mean": "mean_pb", "std": "std_pb"})
    con = con.merge(tmp, on=ck, how="left")
    con["disp"] = np.where(con["n_books"] >= 2, con["std_pb"], np.nan)
    con = con.drop(columns=["n_pb", "mean_pb", "std_pb"])
    con = con.rename(columns={"L": "rung"})
    con = con[(con["p_raw"] > 0) & (con["p_raw"] < 1)].copy()
    con["logit_p"] = logit(con["p_raw"].to_numpy(float))
    con["ladder_len"] = con.groupby(["sport", "event_id"])["rung"].transform("size")
    con["utc_date"] = pd.to_datetime(con["commence_time"], utc=True).dt.strftime("%Y-%m-%d")
    kk = con[["sport", "event_id", "rung", "p_raw"]].copy()
    kk["ad"] = (kk["p_raw"] - 0.5).abs()
    kk["ar"] = kk["rung"].abs()
    kk = kk.sort_values(["sport", "event_id", "ad", "ar", "rung"])
    mn = kk.groupby(["sport", "event_id"], as_index=False).head(1)[
        ["sport", "event_id", "rung"]].rename(columns={"rung": "main_rung"})
    con = con.merge(mn, on=["sport", "event_id"], how="left")
    con["rung_distance"] = (con["rung"] - con["main_rung"]).abs()
    con["is_whole_rung"] = (np.abs(con["rung"] - np.round(con["rung"])) < 1e-6).astype(int)
    return con, n_pairs


def load_games():
    g = pd.read_parquet(_find("games.parquet"))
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
    return by_date, allg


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


def rejoin(con, by_date):
    ev = con.drop_duplicates(["sport", "event_id"]).copy()
    rep = {"events_in_panel": int(len(ev)), "matched": 0, "unmatched": 0,
           "ambiguous": 0}
    recs = []
    for r in ev.itertuples(index=False):
        best, nties = match_event(str(r.home_team), str(r.away_team),
                                  str(r.pt_date), str(r.utc_date), by_date)
        if best is None:
            if nties > 0:
                rep["ambiguous"] += 1
            else:
                rep["unmatched"] += 1
            continue
        rep["matched"] += 1
        sc, mdd, dpt, dut, orient, gid, gd, hs_g, as_g = best
        if orient == "reversed":
            hs_odds, as_odds = as_g, hs_g
        else:
            hs_odds, as_odds = hs_g, as_g
        recs.append({"sport": str(r.sport), "event_id": str(r.event_id), "gid": gid,
                     "match_date": gd, "match_orientation": orient,
                     "hs": float(hs_odds), "as_": float(as_odds)})
    meta = pd.DataFrame(recs)
    joined = con.merge(meta, on=["sport", "event_id"], how="left")
    matched = joined[joined["gid"].notna()].copy()
    cnt = matched.groupby("event_id").size().rename("n_rows").reset_index()
    cnt = cnt.merge(matched[["event_id", "gid"]].drop_duplicates(), on="event_id")
    by_gid = cnt.sort_values(["gid", "n_rows", "event_id"], ascending=[True, False, True])
    keep_ev = set(by_gid.groupby("gid").head(1)["event_id"])
    dropped = sorted(set(cnt["event_id"]) - keep_ev)
    rep["duplicate_gid_events_dropped"] = int(len(dropped))
    rep["reversed_orientation_events"] = int(
        (matched[matched["event_id"].isin(keep_ev)]
         .groupby("event_id")["match_orientation"].first() == "reversed").sum())
    joined = joined[~(joined["event_id"].isin(set(dropped)) & joined["gid"].notna())].copy()
    return joined, rep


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
            path = _find(fn)
        except FileNotFoundError:
            res[name] = {"available": False}
            continue
        d = pd.read_csv(path)
        if "sport" in d.columns:
            d = d[d["sport"].astype(str).str.upper() == "NCAAB"]
        d = d[d["y"].notna()]
        total = len(d)
        covered = agree_sv = agree_y = miss_codes = miss_games = stat_missing = 0
        mism = 0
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
                y = int(sv > float(r.line))
            else:
                code = re.sub(r"\d+$", "", str(r.ticker).split("-")[-1])
                if code not in (str(row["home_abbr"]), str(row["away_abbr"])):
                    miss_codes += 1
                    continue
                team = as_ if code == str(row["away_abbr"]) else hs
                opp = hs if code == str(row["away_abbr"]) else as_
                line = float(r.line) if pd.notna(r.line) else None
                if mk == "spread":
                    sv = team - opp
                    y = int(sv > line)
                else:
                    sv = team
                    y = int(team > opp)
            covered += 1
            if pd.isna(r.stat_value):
                stat_missing += 1
            elif abs(sv - float(r.stat_value)) < 1e-9:
                agree_sv += 1
            else:
                mism += 1
            if y == int(r.y):
                agree_y += 1
            else:
                mism += 1
        res[name] = {"available": True, "rows_settled": int(total),
                     "covered": int(covered), "agree_stat_value": int(agree_sv),
                     "agree_y": int(agree_y), "mismatches": int(mism),
                     "stat_value_missing_stored": int(stat_missing)}
    return res


def main():
    res = json.loads(_find("result.json").read_text())
    meta_file = json.loads(_find("meta_619.json").read_text())
    panel = pd.read_csv(_find("panel_619_scored.csv.gz"))
    try:
        preds = pd.read_csv(_find("test_preds_619.csv.gz"))
    except FileNotFoundError:
        preds = pd.read_csv(_find("test_preds_619.csv"))
    by_date, allg = load_games()
    panel["event_id"] = panel["event_id"].astype(str)
    panel["gid"] = panel["gid"].astype(str)
    panel["sport"] = panel["sport"].astype(str)
    panel["pt_date"] = panel["pt_date"].astype(str)
    preds["gid"] = preds["gid"].astype(str)
    preds["look"] = preds["look"].astype(str)

    con, n_pairs = rebuild_consensus()
    joined, rep = rejoin(con, by_date)
    matched = joined[joined["gid"].notna()].copy()
    matched["hs"] = pd.to_numeric(matched["hs"], errors="coerce")
    matched["as_"] = pd.to_numeric(matched["as_"], errors="coerce")
    matched["margin"] = matched["hs"] + matched["rung"] - matched["as_"]
    n_pushes = int((matched["margin"].abs() < 1e-9).sum())
    re_panel = matched[matched["margin"].abs() >= 1e-9].copy()
    re_panel["y"] = (re_panel["margin"] > 0).astype(int)
    dpt = pd.to_datetime(re_panel["pt_date"])
    re_panel["season"] = np.where(dpt.dt.month >= 8, dpt.dt.year, dpt.dt.year - 1).astype(int)

    chk("sample_id", res["sample_id"] == SAMPLE_ID, res.get("sample_id"))
    chk("looks_registered_3", res["looks_registered"] == 3)
    chk("promotion_false", res["promotion"] is False)
    chk("counts_zero_real_kalshi", res["counts"]["exposed_real_kalshi_comparisons"] == 0)
    chk("counts_zero_prospective", res["counts"]["prospective_legs"] == 0)
    chk("counts_zero_heldout", res["counts"]["held_out_oos"] == 0)
    chk("counts_zero_clock", res["counts"]["clock_snapshots"] == 0)
    chk("counts_zero_promotions", res["counts"]["promotions"] == 0)
    chk("fits_ok", res["fits_ok"] is True)
    chk("max_abs_grad", res["max_abs_grad"] <= 1e-4, res["max_abs_grad"])

    chk("extract_rows", len(pd.read_parquet(_find("alt_spreads_619_extract.parquet"),
                                            columns=["sport"])) == 2022511)
    chk("consensus_rungs", len(con) == 456702, len(con))
    chk("events_panel", con.groupby(["sport", "event_id"]).ngroups == 13372)
    chk("book_pairs", n_pairs == 1010789, n_pairs)
    chk("panel_rows_repro", len(re_panel) == len(panel), (len(re_panel), len(panel)))
    chk("panel_events", panel["event_id"].nunique() == re_panel["event_id"].nunique())
    chk("panel_unique_keys", int(panel.duplicated(["event_id", "rung"]).sum()) == 0)
    chk("panel_unique_gids", int(panel["gid"].nunique()) == 13343, panel["gid"].nunique())
    chk("panel_y_binary", set(np.unique(panel["y"].astype(int))) == {0, 1})
    chk("panel_y_rule",
        np.array_equal((panel["hs"].to_numpy(float) + panel["rung"].to_numpy(float) >
                        panel["as_"].to_numpy(float)).astype(int),
                       panel["y"].to_numpy(int)))
    chk("panel_no_pushes",
        bool((panel["hs"].to_numpy(float) + panel["rung"].to_numpy(float) !=
              panel["as_"].to_numpy(float)).all()))
    chk("panel_y_ones", int(panel["y"].sum()) == int(re_panel["y"].sum()) == 221553,
        (int(panel["y"].sum()), int(re_panel["y"].sum())))

    jr = res["join_report"]
    chk("join_events", jr["events_in_panel"] == 13372)
    chk("join_matched", jr["matched"] == rep["matched"] == 13349, (jr["matched"], rep["matched"]))
    chk("join_unmatched", jr["unmatched"] == rep["unmatched"] == 5, (jr["unmatched"], rep["unmatched"]))
    chk("join_ambiguous", jr["ambiguous"] == rep["ambiguous"] == 18, (jr["ambiguous"], rep["ambiguous"]))
    chk("join_dup_gid_dropped", jr["duplicate_gid_events_dropped"] ==
        rep["duplicate_gid_events_dropped"] == 6, jr["duplicate_gid_events_dropped"])
    chk("join_reversed_events", jr["reversed_orientation_events"] ==
        rep["reversed_orientation_events"] == 344,
        (jr["reversed_orientation_events"], rep["reversed_orientation_events"]))
    chk("join_pushes", jr["pushes_dropped"] == n_pushes == 3375, (jr["pushes_dropped"], n_pushes))
    chk("join_settled_rows", jr["settled_panel_rows"] == len(panel) == len(re_panel) == 452425)
    chk("join_settled_events", jr["settled_events"] == re_panel["event_id"].nunique() == 13343)
    chk("join_unique_gids", jr["unique_gids"] == re_panel["gid"].nunique() == 13343)
    chk("join_y_ones", jr["y_ones"] == int(re_panel["y"].sum()))
    chk("join_by_season_rows", jr["by_season_rows"] ==
        {str(int(k)): int(v) for k, v in re_panel["season"].value_counts().sort_index().items()},
        jr["by_season_rows"])
    chk("join_by_season_gids", jr["by_season_gids"] ==
        {str(int(k)): int(v) for k, v in
         re_panel.groupby("season")["gid"].nunique().sort_index().items()})
    chk("join_date_range", jr["pt_date_range"] ==
        [str(re_panel["pt_date"].min()), str(re_panel["pt_date"].max())])
    chk("meta_join_equal", meta_file["join_report"]["matched"] == rep["matched"] and
        meta_file["join_report"]["unmatched"] == rep["unmatched"] and
        meta_file["join_report"]["pushes_dropped"] == n_pushes and
        meta_file["join_report"]["settled_panel_rows"] == len(panel))

    # settlement-mapper validation re-run
    vr = validate_prior(allg)
    rv = res["settlement_validation"]
    chk("val_total_mismatches_0", rv["_total_mismatches"] == 0)
    chk("val_any_available", rv["_any_available"] is True)
    for name in ("r589_dec28_residual", "r591_dec28_tracker",
                 "r596_dec28_residual_nonchalk", "r555_dec18_23"):
        a = vr[name]
        b = rv[name]
        chk(f"val_{name}_available", a.get("available") is True and b.get("available") is True)
        for k in ("rows_settled", "covered", "agree_stat_value", "agree_y",
                  "mismatches", "stat_value_missing_stored"):
            chk(f"val_{name}_{k}", a[k] == b[k], (a[k], b[k]))
        chk(f"val_{name}_mism_0", a["mismatches"] == 0)
    total_cov = sum(v["covered"] for v in vr.values() if v.get("available"))
    total_sv = sum(v["agree_stat_value"] for v in vr.values() if v.get("available"))
    total_y = sum(v["agree_y"] for v in vr.values() if v.get("available"))
    chk("val_total_covered", total_cov == 1504, total_cov)
    chk("val_total_agree_sv", total_sv == 1491, total_sv)
    chk("val_total_agree_y", total_y == 1504, total_y)
    chk("meta_val_mism_0", meta_file["settlement_validation"]["_total_mismatches"] == 0)

    # frozen preflight panel agreement
    pf = pd.read_parquet(_find("panel_619.parquet"))
    pf["event_id"] = pf["event_id"].astype(str)
    pf["sport"] = pf["sport"].astype(str)
    chk("pf_rows", len(pf) == 456702 == len(con), (len(pf), len(con)))
    cm = con.merge(pf, on=["sport", "event_id", "rung"], suffixes=("_re", "_pf"))
    chk("pf_keys_equal", len(cm) == len(pf) == len(con), (len(cm), len(pf), len(con)))
    max_pdiff = float(np.max(np.abs(cm["p_raw_re"] - cm["p_raw_pf"])))
    chk("pf_p_raw_close", max_pdiff < 1e-6, max_pdiff)
    chk("pf_n_books_equal",
        bool(np.array_equal(cm["n_books_re"].to_numpy(int), cm["n_books_pf"].to_numpy(int))))
    chk("pf_ladder_len_equal",
        bool(np.array_equal(cm["ladder_len_re"].to_numpy(int), cm["ladder_len_pf"].to_numpy(int))))
    for c in ("disp", "overround_mean", "logit_p"):
        a1 = pd.to_numeric(cm[c + "_re"], errors="coerce").to_numpy(float)
        b1 = pd.to_numeric(cm[c + "_pf"], errors="coerce").to_numpy(float)
        both = np.isfinite(a1) & np.isfinite(b1)
        od = float(np.max(np.abs(a1[both] - b1[both]))) if both.any() else 0.0
        chk(f"pf_close_{c}",
            bool(np.array_equal(np.isfinite(a1), np.isfinite(b1))) and od < 1e-6, od)
    kpf = pf[["sport", "event_id", "rung", "p_raw"]].copy()
    kpf["ad"] = (kpf["p_raw"] - 0.5).abs()
    kpf["ar"] = kpf["rung"].abs()
    kpf = kpf.sort_values(["sport", "event_id", "ad", "ar", "rung"])
    mnf = kpf.groupby(["sport", "event_id"], as_index=False).head(1)[
        ["sport", "event_id", "rung"]].rename(columns={"rung": "mr_rule"})
    pfev = pf.drop_duplicates(["sport", "event_id"])[
        ["sport", "event_id", "main_rung"]].merge(mnf, on=["sport", "event_id"])
    chk("pf_main_rung_rule",
        bool(np.array_equal(pfev["main_rung"].to_numpy(float),
                            pfev["mr_rule"].to_numpy(float))))
    chk("pf_rung_distance_rule",
        float(np.max(np.abs(pf["rung_distance"] -
                            (pf["rung"] - pf["main_rung"]).abs()))) < 1e-9)
    chk("pf_is_whole_rule",
        bool(np.array_equal(pf["is_whole_rung"].astype(int),
                            (np.abs(pf["rung"] - np.round(pf["rung"])) < 1e-6).astype(int))))
    chk("pf_logit_rule",
        float(np.max(np.abs(logit(pf["p_raw"].to_numpy(float)) -
                            pf["logit_p"].to_numpy(float)))) < 1e-9)

    # scored panel matches frozen preflight panel on factor columns
    mmpf = panel.merge(pf[[
        "event_id", "rung", "p_raw", "n_books", "disp", "overround_mean",
        "ladder_len", "main_rung", "rung_distance", "is_whole_rung", "logit_p"]],
        on=["event_id", "rung"], suffixes=("", "_pf"))
    chk("scored_matches_pf_keys", len(mmpf) == len(panel), (len(mmpf), len(panel)))
    for c in ("p_raw", "n_books", "overround_mean", "ladder_len", "main_rung",
              "rung_distance", "is_whole_rung", "logit_p"):
        a1 = pd.to_numeric(mmpf[c], errors="coerce").to_numpy(float)
        b1 = pd.to_numeric(mmpf[c + "_pf"], errors="coerce").to_numpy(float)
        dd = float(np.max(np.abs(a1 - b1))) if len(a1) else 0.0
        chk(f"scored_matches_pf_{c}", dd < 1e-6, dd)

    # row-level agreement with independent outcome-joined reconstruction
    mm = panel.merge(re_panel, on=["event_id", "rung"], suffixes=("", "_r"))
    chk("row_match_keys", len(mm) == len(panel), (len(mm), len(panel)))
    for c in ("p_raw", "n_books", "overround_mean", "ladder_len", "is_whole_rung",
              "logit_p", "hs", "as_", "y"):
        a1 = pd.to_numeric(mm[c], errors="coerce").to_numpy(float)
        b1 = pd.to_numeric(mm[c + "_r"], errors="coerce").to_numpy(float)
        both = np.isfinite(a1) & np.isfinite(b1)
        if c in ("n_books", "ladder_len", "is_whole_rung", "y"):
            okc = bool(np.array_equal(a1[both], b1[both]))
            det = float(np.max(np.abs(a1[both] - b1[both]))) if both.any() else 0.0
        else:
            tol = 1e-5 if c == "p_raw" else 1e-6
            det = float(np.max(np.abs(a1[both] - b1[both]))) if both.any() else 0.0
            okc = bool(np.array_equal(both, np.isfinite(a1))) and det < tol
        chk(f"row_match_{c}", okc, det)
    d1 = pd.to_numeric(mm["disp"], errors="coerce").to_numpy(float)
    d2 = pd.to_numeric(mm["disp_r"], errors="coerce").to_numpy(float)
    chk("row_match_disp_pattern",
        bool(np.array_equal(np.isfinite(d1), np.isfinite(d2))), "")
    bothd = np.isfinite(d1) & np.isfinite(d2)
    ddet = float(np.max(np.abs(d1[bothd] - d2[bothd]))) if bothd.any() else 0.0
    chk("row_match_disp", ddet < 1e-6, ddet)
    chk("panel_disp_missing_rule",
        bool(((panel["n_books"] >= 2) == panel["disp"].notna()).all()))

    # leakage guards
    for look_name, factor in LOOKS:
        sub = panel[panel[factor].notna()]
        cc = float(sub[factor].corr(sub["y"]))
        chk(f"corr_y_guard_{factor}", abs(cc) < 0.25, cc)
        chk(f"corr_y_reported_res_{factor}",
            abs(cc - res["factor_corr_with_y"][f"pooled:{factor}"]) < 1e-9,
            (cc, res["factor_corr_with_y"][f"pooled:{factor}"]))

    total_pred_rows = int(sum(res["looks"][ln]["n"] for ln, _ in LOOKS))
    chk("preds_rows_total", len(preds) == total_pred_rows, (len(preds), total_pred_rows))
    chk("test_rows_total_across_looks", res["test_rows_total_across_looks"] == total_pred_rows)
    chk("counts_rows_match",
        res["counts"]["exposed_bookmaker_close_proxy_rows"] == total_pred_rows)

    for i, (look_name, factor) in enumerate(LOOKS):
        x = res["looks"][look_name]
        chk(f"{look_name}_factor", x["factor"] == factor)
        look_panel = panel[panel[factor].notna()].reset_index(drop=True)
        chk(f"{look_name}_panel_rows", x["panel_rows"] == len(look_panel),
            (x["panel_rows"], len(look_panel)))
        tp = look_panel[look_panel["season"].astype(int).isin([2025, 2026])].reset_index(drop=True)
        chk(f"{look_name}_n", len(tp) == x["n"], (len(tp), x["n"]))
        chk(f"{look_name}_games", tp["gid"].nunique() == x["games"],
            (tp["gid"].nunique(), x["games"]))
        sub = preds[preds["look"] == look_name].reset_index(drop=True)
        chk(f"{look_name}_preds_rows", len(sub) == x["n"])
        chk(f"{look_name}_preds_gid_align",
            np.array_equal(sub["gid"].to_numpy(), tp["gid"].to_numpy()))
        chk(f"{look_name}_preds_y_align",
            np.array_equal(sub["y"].to_numpy(int), tp["y"].to_numpy(int)))
        chk(f"{look_name}_preds_factor_align",
            np.max(np.abs(sub[f"factor_{factor}"].to_numpy(float) -
                           tp[factor].to_numpy(float))) < 1e-12)

        p_base = np.full(len(tp), np.nan)
        p_chal = np.full(len(tp), np.nan)
        maxg = 0.0
        for fid in (1, 2):
            if fid == 1:
                trm = (look_panel["season"].astype(int) == 2024).to_numpy()
                te_m = (tp["season"].astype(int) == 2025).to_numpy()
            else:
                trm = look_panel["season"].astype(int).isin([2024, 2025]).to_numpy()
                te_m = (tp["season"].astype(int) == 2026).to_numpy()
            x_all = look_panel[factor].to_numpy(float)
            mu = float(np.mean(x_all[trm]))
            sd = float(np.std(x_all[trm], ddof=0))
            chk(f"{look_name}_f{fid}_sd_pos", sd > 0 and np.isfinite(mu))
            z_tr = (x_all[trm] - mu) / sd
            z_te = (tp.loc[te_m, factor].to_numpy(float) - mu) / sd
            rung_tr = look_panel.loc[trm, "rung"].to_numpy(float)
            rmu = float(rung_tr.mean()); rsd = float(rung_tr.std(ddof=0))
            zr_tr = (look_panel.loc[trm, "rung"].to_numpy(float) - rmu) / rsd
            zr_te = (tp.loc[te_m, "rung"].to_numpy(float) - rmu) / rsd
            Xtr_b = design(look_panel.loc[trm], zr_tr)
            Xte_b = design(tp.loc[te_m], zr_te)
            ytr_b = look_panel.loc[trm, "y"].to_numpy(float)
            b_b, g_b = fit_logistic(Xtr_b, ytr_b)
            maxg = max(maxg, g_b)
            p_base[te_m] = sigmoid(Xte_b @ b_b)
            Xtr = np.column_stack([Xtr_b, z_tr])
            Xte = np.column_stack([Xte_b, z_te])
            b_c, g_c = fit_logistic(Xtr, ytr_b)
            maxg = max(maxg, g_c)
            p_chal[te_m] = sigmoid(Xte @ b_c)
            lc = x["look_coefs"][fid - 1]
            bc = x["baseline_coefs"][fid - 1]
            chk(f"{look_name}_f{fid}_train_n", lc["n_train"] == int(trm.sum()),
                (lc["n_train"], int(trm.sum())))
            chk(f"{look_name}_f{fid}_factor_mu", abs(lc["factor_mu_train"] - mu) < 1e-12)
            chk(f"{look_name}_f{fid}_factor_sd", abs(lc["factor_sd_train"] - sd) < 1e-12)
            chk(f"{look_name}_f{fid}_rung_mu", abs(lc["rung_mu_train"] - rmu) < 1e-12)
            chk(f"{look_name}_f{fid}_rung_sd", abs(lc["rung_sd_train"] - rsd) < 1e-12)
            chk(f"{look_name}_f{fid}_base_rung_mu", abs(bc["rung_mu_train"] - rmu) < 1e-12)
            chk(f"{look_name}_f{fid}_coef_const", abs(lc["coef"]["const"] - b_c[0]) < 1e-8)
            chk(f"{look_name}_f{fid}_coef_factor",
                abs(lc["coef"][f"z_{factor}"] - b_c[3]) < 1e-8)
            chk(f"{look_name}_f{fid}_base_coef_logit",
                abs(bc["coef"]["logit_p"] - b_b[1]) < 1e-8)
        chk(f"{look_name}_reported_grad", maxg <= 1e-4, maxg)
        chk(f"{look_name}_base_repro",
            np.max(np.abs(p_base - sub["p_base"].to_numpy(float))) < 1e-9,
            np.max(np.abs(p_base - sub["p_base"].to_numpy(float))))
        chk(f"{look_name}_chal_repro",
            np.max(np.abs(p_chal - sub["p_chal"].to_numpy(float))) < 1e-9,
            np.max(np.abs(p_chal - sub["p_chal"].to_numpy(float))))
        yt = sub["y"].to_numpy(float)
        chk(f"{look_name}_brier_base", abs(brier(p_base, yt) - x["brier_base"]) < 1e-12)
        chk(f"{look_name}_brier_chal", abs(brier(p_chal, yt) - x["brier_chal"]) < 1e-12)
        chk(f"{look_name}_brier_p_raw",
            abs(brier(sub["p_raw"].to_numpy(float), yt) - x["brier_p_raw"]) < 1e-12)
        db = (p_chal - yt) ** 2 - (p_base - yt) ** 2
        chk(f"{look_name}_dBrier", abs(float(np.mean(db)) - x["dBrier"]) < 1e-12)
        dl = (-(yt * np.log(np.clip(p_chal, 1e-12, 1 - 1e-12)) +
                (1 - yt) * np.log(np.clip(1 - p_chal, 1e-12, 1 - 1e-12)))
              + (yt * np.log(np.clip(p_base, 1e-12, 1 - 1e-12)) +
                 (1 - yt) * np.log(np.clip(1 - p_base, 1e-12, 1 - 1e-12))))
        chk(f"{look_name}_dLogLoss", abs(float(np.mean(dl)) - x["dLogLoss"]) < 1e-12)
        rng = np.random.default_rng(SEED + i + 1)
        lo, hi, pv = cluster_boot(db, sub["gid"].astype(str).to_numpy(), rng)
        chk(f"{look_name}_ci_lo", abs(lo - x["dBrier_ci"][0]) < 1e-12,
            (lo, x["dBrier_ci"][0]))
        chk(f"{look_name}_ci_hi", abs(hi - x["dBrier_ci"][1]) < 1e-12,
            (hi, x["dBrier_ci"][1]))
        chk(f"{look_name}_raw_p", abs(pv - x["dBrier_raw_p"]) < 1e-12,
            (pv, x["dBrier_raw_p"]))
        lo2, hi2, pv2 = cluster_boot(dl, sub["gid"].astype(str).to_numpy(), rng)
        chk(f"{look_name}_ll_ci_lo", abs(lo2 - x["dLogLoss_ci"][0]) < 1e-12)
        chk(f"{look_name}_ll_ci_hi", abs(hi2 - x["dLogLoss_ci"][1]) < 1e-12)
        chk(f"{look_name}_ll_raw_p", abs(pv2 - x["dLogLoss_raw_p"]) < 1e-12)
        fold_te = sub["fold"].to_numpy(int)
        for fid in (1, 2):
            m = fold_te == fid
            chk(f"{look_name}_f{fid}_n", x["by_fold"][str(fid)]["n"] == int(m.sum()))
            chk(f"{look_name}_f{fid}_games",
                x["by_fold"][str(fid)]["n_games"] == int(sub.loc[m, "gid"].nunique()))
            chk(f"{look_name}_f{fid}_dBrier",
                abs(x["by_fold"][str(fid)]["dBrier"] - float(np.mean(db[m]))) < 1e-12)
        chk(f"{look_name}_same_sign_flag",
            x["both_folds_same_sign"] ==
            bool(x["by_fold"]["1"]["dBrier"] * x["by_fold"]["2"]["dBrier"] > 0))
        dt = x["descriptive_terciles"]
        chk(f"{look_name}_terc_n_total",
            sum(v["n"] for v in dt["terciles"].values()) == x["n"])
        chk(f"{look_name}_fits_ok", x["fits_ok"] is True)
        chk(f"{look_name}_grad_reported", x["max_abs_grad"] <= 1e-4, x["max_abs_grad"])

    looks = res["looks"]
    names = sorted(looks, key=lambda n: looks[n]["dBrier_raw_p"])
    m = 3
    running = 0.0
    holm = {}
    for j, n in enumerate(names):
        adj = min(1.0, (m - j) * looks[n]["dBrier_raw_p"])
        running = max(running, adj)
        holm[n] = running
    for n in names:
        x = looks[n]
        chk(f"holm_{n}", abs(holm[n] - x["dBrier_holm_p"]) < 1e-12)
        exp_shape = bool(x["dBrier"] < 0 and x["dBrier_ci"][1] < 0 and
                         holm[n] < 0.05 and x["both_folds_same_sign"])
        chk(f"shape_{n}", exp_shape == x["meets_shape_criterion"],
            x["meets_shape_criterion"])
        chk(f"ci_guard_{n}", x["ci_guard_adjusted"] is False)
        chk(f"ci_contains_effect_{n}",
            x["dBrier_ci"][0] < x["dBrier"] < x["dBrier_ci"][1])
    chk("shape_count_consistent",
        res["n_shape_met"] == sum(1 for x in looks.values() if x["meets_shape_criterion"]))

    rows = [json.loads(L) for L in (IN / "ledger_rows_619.json").read_text().splitlines()
            if L.strip()]
    chk("ledger_rows_3", len(rows) == 3, len(rows))
    chk("ledger_all_sample", all(rw["sample_id"] == SAMPLE_ID for rw in rows))
    variants = {rw["variant"]: rw for rw in rows}
    for look_name, _ in LOOKS:
        var = look_name + "_dBrier_vs_baseline"
        chk(f"ledger_row_{look_name}", var in variants)
        if var in variants:
            rw = variants[var]
            x = looks[look_name]
            chk(f"ledger_effect_{look_name}", abs(rw["effect"] - x["dBrier"]) < 1e-15)
            chk(f"ledger_n_{look_name}", rw["n"] == x["n"])
            chk(f"ledger_round_{look_name}", rw["round"] == "619")

    n_pass = sum(c["pass"] for c in checks)
    summary = {"checks_total": len(checks), "checks_pass": int(n_pass),
               "checks_fail": int(len(checks) - n_pass),
               "failed": [c for c in checks if not c["pass"]]}
    (OUT / "verification.json").write_text(json.dumps({"summary": summary, "checks": checks}, indent=2))
    print(json.dumps(summary, indent=2))
    assert n_pass == len(checks), "verification failed"
    print(f"ALL {len(checks)} VERIFICATION CHECKS PASS")


if __name__ == "__main__":
    main()
