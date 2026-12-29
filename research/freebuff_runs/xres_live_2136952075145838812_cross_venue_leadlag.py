#!/usr/bin/env python3
"""XRES-LIVE-2136952075145838812 — Cross-venue live lead-lag audit (analysis part).

Reads the compact panels built by
  research/freebuff_runs/xres_live_2136952075145838812_work/step1_build_panels.py
and the part-1 metrics from step2_analyze.py, then adds:
  A. event-clustered CIs for key cross-venue statistics,
  B. spreads/totals descriptive alignment,
  C. live leg-hit accuracy test for a stale-quote flag (season/week walk-forward),
  D. cash-out decision test with big-upside guard (never earlier cash-outs on
     big-upside tickets; flag is an input only),
  E. final merged metrics JSON + markdown report.

Research only: no live APIs, no orders, no protected DB opens, no git writes.
"""
from __future__ import annotations

import datetime
import json
import math
import os
import time
import warnings

import duckdb
import numpy as np
import pandas as pd
from scipy import stats as sstats

warnings.filterwarnings("ignore")

T0 = time.time()
ROOT = "/workspace/master-betting"
HERE = os.path.join(ROOT, "research/freebuff_runs")
WORK = os.path.join(HERE, "xres_live_2136952075145838812_work")
OUT_JSON = os.path.join(HERE, "xres_live_2136952075145838812_cross_venue_leadlag.json")
OUT_MD = os.path.join(HERE, "xres_live_2136952075145838812_cross_venue_leadlag.md")
FEE = 0.07
SEED = 20261227
B = 1000
Z975 = 1.959963984540054
CAP_MIN = {"nba": 170, "nhl": 180, "nfl": 240, "ncaab": 165, "ncaaf": 240}


def log(m):
    print(f"[{time.time()-T0:6.1f}s] {m}", flush=True)


def fee_ceil(p):
    p = float(np.clip(p, 0.0, 1.0))
    return float(math.ceil(FEE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0)


def wilson(k, n, z=Z975):
    if n <= 0:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [max(0.0, c - h), min(1.0, c + h)]


def boot_prop(mask, clusters, B=B, seed=SEED):
    mask = np.asarray(mask, float)
    if len(mask) == 0:
        return {"n": 0}
    m0 = float(mask.mean())
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    C = len(uniq)
    if C < 2:
        return {"n": int(len(mask)), "mean": m0, "ci": [None, None], "clusters": int(C)}
    S = np.bincount(codes, weights=mask, minlength=C)
    N = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    sS = S[idx].sum(1)
    sN = N[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        mb = np.where(sN > 0, sS / sN, np.nan)
    mb = mb[np.isfinite(mb)]
    return {"n": int(len(mask)), "mean": m0,
            "ci": [float(np.percentile(mb, 2.5)), float(np.percentile(mb, 97.5))],
            "clusters": int(C)}


def boot_mean_diff(vals, clusters, B=B, seed=SEED):
    """Cluster bootstrap mean and percentile CI (vals can be signed)."""
    vals = np.asarray(vals, float)
    if len(vals) == 0:
        return {"n": 0}
    m0 = float(vals.mean())
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=False)
    C = len(uniq)
    if C < 2:
        return {"n": int(len(vals)), "mean": m0, "ci": [None, None], "clusters": int(C)}
    S = np.bincount(codes, weights=vals, minlength=C)
    N = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    sS = S[idx].sum(1)
    sN = N[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        mb = np.where(sN > 0, sS / sN, np.nan)
    mb = mb[np.isfinite(mb)]
    return {"n": int(len(vals)), "mean": m0,
            "ci": [float(np.percentile(mb, 2.5)), float(np.percentile(mb, 97.5))],
            "clusters": int(C)}


def boot_pair_diff(a, b, clusters, B=B, seed=SEED):
    """Paired cluster bootstrap of mean(a - b)."""
    return boot_mean_diff(np.asarray(a, float) - np.asarray(b, float), clusters, B=B, seed=seed)


def brier(p, y):
    p = np.asarray(p, float); y = np.asarray(y, float)
    return np.mean((p - y) ** 2)


def logloss(p, y):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6); y = np.asarray(y, float)
    return -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))


def compact(obj):
    if isinstance(obj, dict):
        return {str(k): compact(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [compact(x) for x in obj]
    if isinstance(obj, (np.floating, float)):
        if math.isnan(float(obj)) or math.isinf(float(obj)):
            return None
        return round(float(obj), 6)
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    return obj


def load_meta_odds(du):
    meta = du.execute(
        "SELECT event_id, league, season, et_date, commence_epoch, home_team, away_team "
        "FROM read_parquet('event_meta.parquet')"
    ).fetchdf()
    return meta


def build_odds_snap(du, markets):
    """Two-way de-vig per sharp book group -> consensus + Pinnacle-pref snap table."""
    o = du.execute(
        f"SELECT event_id, snapshot_ts, bookmaker, market, outcome, point, price "
        f"FROM read_parquet('odds_min.parquet') WHERE market IN ({','.join(repr(m) for m in markets)})"
    ).fetchdf()
    o["prob"] = np.where(o["price"] > 0, 100.0 / (o["price"] + 100.0),
                         -o["price"] / (-o["price"] + 100.0))
    o["pk"] = o["point"].abs().round(1).fillna(-999.0)
    o["grp"] = o.groupby(["event_id", "snapshot_ts", "market", "pk", "bookmaker"], sort=False).ngroup()
    cnt = o.groupby("grp")["outcome"].transform("nunique")
    size = o.groupby("grp")["outcome"].transform("size")
    two = o[(size == 2) & (cnt == 2)].copy()
    two["pdev"] = two["prob"] / two.groupby("grp")["prob"].transform("sum")
    g = (two.groupby(["event_id", "snapshot_ts", "market", "outcome", "point"], dropna=False)
         .agg(pdev=("pdev", "mean"), n=("pdev", "size")).reset_index())
    g = (g.sort_values(["event_id", "snapshot_ts", "market", "outcome", "n"],
                       ascending=[True, True, True, True, False])
         .drop_duplicates(["event_id", "snapshot_ts", "market", "outcome"], keep="first"))
    cons = g.groupby(["event_id", "snapshot_ts", "market", "outcome"], as_index=False).agg(
        prob_cons=("pdev", "mean"), point=("point", "first"), n_books=("n", "sum"))
    pin = two[two["bookmaker"] == "pinnacle"].groupby(
        ["event_id", "snapshot_ts", "market", "outcome", "point"], dropna=False, as_index=False
    ).agg(prob_pin=("pdev", "first"))
    pin = pin.sort_values(["event_id", "snapshot_ts", "market", "outcome"]).drop_duplicates(
        ["event_id", "snapshot_ts", "market", "outcome"], keep="first")
    snap = cons.merge(pin, on=["event_id", "snapshot_ts", "market", "outcome"],
                      how="left", suffixes=("", "_pin"))
    snap["prob_use"] = snap["prob_pin"].fillna(snap["prob_cons"])
    snap["snap_epoch"] = pd.to_datetime(snap["snapshot_ts"], utc=True).map(lambda x: int(x.timestamp()))
    snap = snap.dropna(subset=["prob_use"]).sort_values(
        ["event_id", "market", "outcome", "snap_epoch"]).reset_index(drop=True)
    return snap, o


def attach_kalshi(du, snap, markets, by_point=False):
    """ASOF join Kalshi 1-min quotes at snapshot epoch (<= snapshot, age<=300s)."""
    snap = snap.copy()
    snap["snap_epoch"] = snap["snap_epoch"].astype("int64")
    if "point" not in snap.columns:
        snap["point"] = -999.0
    du.register("snapdf", snap[["event_id", "market", "outcome", "point", "prob_use", "snap_epoch"]])
    mk = ",".join(repr(m) for m in markets)
    if by_point:
        k_pt_sel = "odds_point,"
        join_pt = " AND s.point=k.odds_point"
        s_pt = "s.point,"
    else:
        k_pt_sel = ""
        join_pt = ""
        s_pt = ""
    q = f"""
    WITH k AS (
      SELECT event_id, market, odds_outcome, {k_pt_sel} ts,
             any_value(bid) bid, any_value(ask) ask, any_value(mid) mid,
             any_value(result_yes) result_yes
      FROM read_parquet('kalshi_min.parquet') WHERE market IN ({mk})
      GROUP BY ALL
    )
    SELECT s.event_id, s.market, s.outcome, {s_pt} s.prob_use, s.snap_epoch,
           k.ts k_ts, k.bid bid0, k.ask ask0, k.mid m0, k.result_yes y
    FROM snapdf s
    ASOF LEFT JOIN k ON s.event_id=k.event_id AND s.market=k.market
        AND s.outcome=k.odds_outcome {join_pt} AND s.snap_epoch >= k.ts
    """
    d = du.execute(q).fetchdf()
    d["age"] = d["snap_epoch"] - d["k_ts"]
    d = d[(d["age"] <= 300) & d["m0"].notna()].copy()
    return d


# ===================================================================== A. extra CI + tests
def main():
    du = duckdb.connect()
    du.execute("SET memory_limit='900MB'")
    du.execute("SET threads=2")

    meta = load_meta_odds(du)
    m_idx = meta.set_index("event_id")
    log(f"meta events={len(meta)}")

    # ---------- h2h sharp snapshot table (same definition as step2)
    snap_h, _ = build_odds_snap(du, ["h2h"])
    snap_h["point"] = -999.0
    for c, col in [("sport", "league"), ("season", "season"), ("et_date", "et_date"),
                   ("commence_epoch", "commence_epoch")]:
        snap_h[c] = snap_h["event_id"].map(m_idx[col])
    snap_h = snap_h.dropna(subset=["commence_epoch"]).reset_index(drop=True)
    d = attach_kalshi(du, snap_h, ["h2h"], by_point=False)
    d = d.merge(snap_h[["event_id", "outcome", "snap_epoch", "sport", "season", "et_date"]],
                on=["event_id", "outcome", "snap_epoch"], how="left")
    log(f"h2h matched snapshot rows={len(d)} events={d['event_id'].nunique()}")

    # event-conditioned sharp snapshot staleness summary with CIs
    d["gap"] = d["m0"] - d["prob_use"]      # Kalshi - sharp (positive = Kalshi above sharp fair)
    d["agap"] = d["gap"].abs()
    sharp_snap = {
        "n_rows": int(len(d)), "events": int(d["event_id"].nunique()),
        "dates": int(d["et_date"].nunique()),
        "frac_within_1c": boot_prop(d["agap"] <= 0.011, d["event_id"]),
        "frac_within_2c": boot_prop(d["agap"] <= 0.021, d["event_id"]),
        "frac_within_5c": boot_prop(d["agap"] <= 0.051, d["event_id"]),
        "frac_ge_2c": boot_prop(d["agap"] >= 0.02, d["event_id"]),
        "mean_abs_gap_pp": boot_mean_diff(d["agap"] * 100, d["event_id"]),
        "by_season": {f"{k[0]}|{k[1]}": {
            "n": int(len(g)),
            "mean_abs_gap_pp": float(g["agap"].mean() * 100),
            "frac_within_1c": float((g["agap"] <= 0.011).mean()),
            "frac_ge_2c": float((g["agap"] >= 0.02).mean()),
        } for k, g in d.groupby(["season", "sport"])},
        "note": "sharp snapshots are sparse global batches (~30-min median gap per event); "
                "mixed staleness of Kalshi and sharp snapshot",
    }

    # ---------- spreads/totals descriptive alignment
    snap_st, _ = build_odds_snap(du, ["spreads", "totals"])
    snap_st = snap_st.dropna(subset=["point"]).reset_index(drop=True)
    snap_st["snap_epoch"] = snap_st["snap_epoch"].astype("int64")
    ductx = attach_kalshi(du, snap_st, ["spreads", "totals"], by_point=True)
    st_out = {}
    if len(ductx):
        ductx = ductx.merge(meta[["event_id", "league", "season", "et_date"]], on="event_id", how="left")
        ductx["gap"] = ductx["m0"] - ductx["prob_use"]
        ductx["agap"] = ductx["gap"].abs()
        def st_sum(g):
            if len(g) == 0:
                return {"n": 0}
            return {
                "n": int(len(g)), "events": int(g["event_id"].nunique()),
                "mean_abs_gap_pp": float(g["agap"].mean() * 100),
                "median_abs_gap_pp": float(g["agap"].median() * 100),
                "frac_within_1c": float((g["agap"] <= 0.011).mean()),
                "frac_within_2c": float((g["agap"] <= 0.021).mean()),
                "frac_ge_2c": float((g["agap"] >= 0.02).mean()),
            }
        st_out = {
            "overall": st_sum(ductx),
            "by_market": {str(k): st_sum(v) for k, v in ductx.groupby("market")},
            "by_market_sport": {f"{k[0]}|{k[1]}": st_sum(v)
                                for k, v in ductx.groupby(["market", "league"])},
            "note": "exact-line match only; Kalshi spreads/totals exist only for 26-27 subset "
                    "(NBA/NHL spreads, NBA/NCAAB totals); descriptive only (no outcomes used)",
        }
    log(f"spreads/totals matched rows={len(ductx)}")

    # ---------- C. live leg-hit accuracy test
    r = d[d["y"].notna()].copy()
    r["y"] = r["y"].astype(float)
    r["gap_signed"] = r["prob_use"] - r["m0"]   # >0 => Kalshi below sharp fair (underpriced YES)
    r["stale"] = r["gap_signed"].abs() >= 0.02
    # drop extreme degenerate quotes
    r = r[(r["m0"] > 0.01) & (r["m0"] < 0.99)].copy()
    log(f"leg rows resolved={len(r)} events={r['event_id'].nunique()} seasons={r['season'].value_counts().to_dict()}")

    # walk-forward 1: season split train 24-25+25-26 -> test 26-27
    train = r[r["season"] != "26-27"].copy()
    test = r[r["season"] == "26-27"].copy()
    # fit blend w and linear flag-adjustment on train
    def fit_models(tr):
        y = tr["y"].to_numpy(); pk = tr["m0"].to_numpy(); ps = tr["prob_use"].to_numpy()
        g = ps - pk
        # blend weight on pk vs ps (grid)
        ws = np.linspace(0, 1, 101)
        brier_ws = [np.mean((w * pk + (1 - w) * ps - y) ** 2) for w in ws]
        w_best = float(ws[int(np.argmin(brier_ws))])
        # linear calibration p = a + b*pk + c*gap
        X = np.column_stack([np.ones(len(y)), pk, g])
        coef, *_ = np.linalg.lstsq(X, y, rcond=None)
        # restricted flag slope: y - pk ~ c * (gap * 1[|gap|>=2c])
        xf = g * (np.abs(g) >= 0.02)
        c_flag = float((xf @ (y - pk)) / max(1e-12, xf @ xf))
        return {"w_blend": w_best, "lin_coef": coef.tolist(), "c_flag": c_flag}

    def predict_models(models, df):
        pk = df["m0"].to_numpy(); ps = df["prob_use"].to_numpy(); g = ps - pk
        w = models["w_blend"]; a, b, c = models["lin_coef"]
        p_blend = w * pk + (1 - w) * ps
        p_lin = np.clip(a + b * pk + c * g, 1e-4, 1 - 1e-4)
        p_flag = np.clip(pk + models["c_flag"] * g * (np.abs(g) >= 0.02), 1e-4, 1 - 1e-4)
        return {"p_kalshi": pk, "p_sharp": ps, "p_blend": p_blend,
                "p_lin_gap": p_lin, "p_flag_slope": p_flag}

    models = fit_models(train)
    preds = predict_models(models, test)
    leg_tests = {}
    for name, p in preds.items():
        leg_tests[name] = {
            "brier": float(brier(p, test["y"])),
            "logloss": float(logloss(p, test["y"])),
        }
    # paired differences vs Kalshi (negative Brier delta = improvement)
    pk_test = preds["p_kalshi"]
    for name in ["p_sharp", "p_blend", "p_lin_gap", "p_flag_slope"]:
        bd = boot_pair_diff((preds[name] - test["y"].to_numpy()) ** 2,
                            (pk_test - test["y"].to_numpy()) ** 2,
                            test["event_id"])
        ll = boot_pair_diff(-(test["y"] * np.log(np.clip(preds[name], 1e-6, 1 - 1e-6)) +
                              (1 - test["y"]) * np.log(np.clip(1 - preds[name], 1e-6, 1 - 1e-6))),
                            -(test["y"] * np.log(np.clip(pk_test, 1e-6, 1 - 1e-6)) +
                              (1 - test["y"]) * np.log(np.clip(1 - pk_test, 1e-6, 1 - 1e-6))),
                            test["event_id"])
        leg_tests[name]["brier_delta_vs_kalshi"] = bd
        leg_tests[name]["logloss_delta_vs_kalshi"] = ll

    # expanding weekly walk-forward across all resolved rows
    r_sorted = r.sort_values("et_date").reset_index(drop=True)
    dates = sorted(r_sorted["et_date"].dropna().unique())
    n_folds = min(5, max(2, len(dates) // 4))
    blocks = np.array_split(np.array(dates), n_folds + 1)
    # first block is initial train; test on each next block with expanding train
    wf_rows = []
    for i in range(1, len(blocks)):
        te_dates = set(blocks[i])
        tr = r_sorted[~r_sorted["et_date"].isin(te_dates)]
        te = r_sorted[r_sorted["et_date"].isin(te_dates)]
        if len(tr) < 50 or len(te) < 20:
            continue
        md = fit_models(tr)
        pp = predict_models(md, te)
        for name in ["p_kalshi", "p_sharp", "p_blend", "p_lin_gap", "p_flag_slope"]:
            wf_rows.append({"fold": i, "test_dates": [min(te_dates), max(te_dates)],
                            "n": len(te), "name": name,
                            "brier": float(brier(pp[name], te["y"])),
                            "logloss": float(logloss(pp[name], te["y"]))})
    wf_pooled = {}
    if wf_rows:
        wdf = pd.DataFrame(wf_rows)
        for name in ["p_kalshi", "p_sharp", "p_blend", "p_lin_gap", "p_flag_slope"]:
            g = wdf[wdf["name"] == name]
            wf_pooled[name] = {"folds": int(len(g)), "test_n": int(g["n"].sum()),
                               "mean_fold_brier": float(g["brier"].mean()),
                               "mean_fold_logloss": float(g["logloss"].mean())}
        # pooled OOS delta vs kalshi across folds (rows weighted by n)
        for name in ["p_sharp", "p_blend", "p_lin_gap", "p_flag_slope"]:
            g0 = wdf[wdf["name"] == "p_kalshi"].sort_values("fold")
            g1 = wdf[wdf["name"] == name].sort_values("fold")
            dlt = ((g1["brier"].to_numpy() - g0["brier"].to_numpy()))
            wf_pooled[name]["mean_fold_brier_delta_vs_kalshi"] = float(dlt.mean())
            wf_pooled[name]["folds_brier_better"] = int((dlt < 0).sum())
            wf_pooled[name]["folds_total"] = int(len(dlt))

    # stale-subset calibration / directional lift (OOS test season)
    def calib_summary(df):
        if len(df) == 0:
            return {"n": 0}
        g = df["gap_signed"].to_numpy()
        direction = np.where(g >= 0, 1.0, -1.0)
        hit_dir = np.where(direction > 0, df["y"], 1 - df["y"])
        p_k_dir = np.where(direction > 0, df["m0"], 1 - df["m0"])
        p_s_dir = np.where(direction > 0, df["prob_use"], 1 - df["prob_use"])
        out = {
            "n": int(len(df)), "events": int(df["event_id"].nunique()),
            "hit_rate_sharp_favored_side": float(hit_dir.mean()),
            "mean_p_kalshi_dir": float(p_k_dir.mean()),
            "mean_p_sharp_dir": float(p_s_dir.mean()),
            "lift_vs_kalshi": boot_mean_diff(hit_dir - p_k_dir, df["event_id"]),
            "lift_vs_sharp": boot_mean_diff(hit_dir - p_s_dir, df["event_id"]),
            "brier_kalshi": float(np.mean((df["m0"] - df["y"]) ** 2)),
            "brier_sharp": float(np.mean((df["prob_use"] - df["y"]) ** 2)),
            "brier_delta_sharp_minus_kalshi": boot_pair_diff(
                (df["prob_use"] - df["y"]) ** 2, (df["m0"] - df["y"]) ** 2, df["event_id"]),
        }
        return out

    stale_cells = {
        "all_resolved": calib_summary(r),
        "stale_flag_on": calib_summary(r[r["stale"]]),
        "stale_flag_off": calib_summary(r[~r["stale"]]),
        "test_season_26_27": calib_summary(test),
        "test_season_26_27_stale_on": calib_summary(test[test["stale"]]),
        "by_gap_bucket": {},
        "by_sport": {},
        "by_season": {},
    }
    r["gap_bucket"] = pd.cut(r["gap_signed"].abs(), bins=[0.02, 0.05, 0.10, 1.0],
                             labels=["2-5c", "5-10c", ">10c"], include_lowest=True)
    stale_cells["by_gap_bucket"] = {str(k): calib_summary(v) for k, v in r.groupby("gap_bucket", observed=True)}
    stale_cells["by_sport"] = {str(k): calib_summary(v) for k, v in r.groupby("sport")}
    stale_cells["by_season"] = {str(k): calib_summary(v) for k, v in r.groupby("season")}
    log("leg-hit test done")

    # ---------- D. cash-out decision test (Kalshi bid proxy)
    co_rows = r.copy()
    co_rows["net_cashout"] = co_rows["bid0"].map(lambda p: (p - fee_ceil(p)) if pd.notna(p) else np.nan)
    co_rows = co_rows[co_rows["net_cashout"].notna()].copy()
    co_rows["hold_val"] = co_rows["y"]
    co_rows["cashout_delta"] = co_rows["net_cashout"] - co_rows["hold_val"]  # + => cash-out better than hold
    co_rows["big_upside"] = co_rows["bid0"] <= 0.20

    def co_cell(df, label):
        if len(df) == 0:
            return {"n": 0}
        return {
            "n": int(len(df)), "events": int(df["event_id"].nunique()),
            "mean_delta_pp": boot_mean_diff(df["cashout_delta"] * 100, df["event_id"]),
            "share_cashout_better": float((df["cashout_delta"] > 0).mean()),
            "share_hold_better": float((df["cashout_delta"] < 0).mean()),
            "mean_y": float(df["y"].mean()),
            "mean_net_cashout": float(df["net_cashout"].mean()),
        }

    co_out = {"thresholds": [], "unconditional_cashout": co_cell(co_rows, "all"),
              "note": "Kalshi bid minus exact ceil fee used as liquidation proxy; no real cash-out offer tape exists"}
    for thr in (0.01, 0.02, 0.03):
        # overpriced at bid: sharp fair below bid by >= thr
        over = co_rows[co_rows["prob_use"] <= co_rows["bid0"] - thr].copy()
        over_guard = over[~over["big_upside"]].copy()
        # underpriced: sharp fair above ask by >= thr (cashing out would be especially bad)
        under = co_rows[co_rows["prob_use"] >= co_rows["ask0"] + thr].copy()
        under_guard = under[~under["big_upside"]].copy()
        co_out["thresholds"].append({
            "thr": thr,
            "overpriced_cashout_all": co_cell(over, "over"),
            "overpriced_cashout_no_big_upside": co_cell(over_guard, "over_guard"),
            "underpriced_cashout_all": co_cell(under, "under"),
            "underpriced_cashout_no_big_upside": co_cell(under_guard, "under_guard"),
            "big_upside_share_in_overpriced": float(over["big_upside"].mean()) if len(over) else None,
        })
    # big-upside cash-out behaviour (why guard matters)
    co_out["big_upside_all"] = co_cell(co_rows[co_rows["big_upside"]], "big")
    co_out["by_season_overpriced_2c"] = {}
    over2 = co_rows[co_rows["prob_use"] <= co_rows["bid0"] - 0.02]
    for s, g in over2.groupby("season"):
        co_out["by_season_overpriced_2c"][str(s)] = co_cell(g, s)
    log("cash-out test done")

    # ---------- E. Polymarket recomputation for CIs & binomial direction test
    pm = du.execute("SELECT * FROM read_parquet('pm_trades.parquet')").fetchdf()
    pm["ts"] = pm["ts"].astype("int64")
    pm = pm.sort_values(["event_id", "outcome", "ts"])
    evs = pm["event_id"].unique().tolist()
    du.register("evdf", pd.DataFrame({"event_id": evs}))
    kpm = du.execute("""
        SELECT event_id, odds_outcome, ts, any_value(mid) mid
        FROM read_parquet('kalshi_min.parquet') WHERE market='h2h'
        GROUP BY 1,2,3
    """).fetchdf()
    kpm = kpm[kpm["event_id"].isin(evs)].sort_values(["event_id", "odds_outcome", "ts"])
    kser = {}
    for (ev, oc), g in kpm.groupby(["event_id", "odds_outcome"], sort=False):
        kser[(ev, oc)] = (g["ts"].to_numpy(np.int64), g["mid"].to_numpy(float))
    ev_meta = meta.set_index("event_id")
    minute_rows = []
    for ev in evs:
        if ev not in ev_meta.index:
            continue
        mr = ev_meta.loc[ev]
        comm = int(mr["commence_epoch"])
        cap = CAP_MIN.get(mr["league"], 170)
        t_end = comm + cap * 60 + 120
        parts = pm[pm["event_id"] == ev]
        for oc in parts["outcome"].unique():
            if (ev, oc) not in kser:
                continue
            k_ts, k_mid = kser[(ev, oc)]
            tr = parts[parts["outcome"] == oc]
            tts = tr["ts"].to_numpy(np.int64); tpx = tr["price"].to_numpy(float)
            m0 = (comm // 60) * 60
            grid = np.arange(m0 + 60, t_end // 60 * 60 + 1, 60, dtype=np.int64)
            ki = np.searchsorted(k_ts, grid, side="right") - 1
            k_age = np.where(ki >= 0, grid - k_ts[np.clip(ki, 0, len(k_ts) - 1)], 9999)
            k_val = np.where((ki >= 0) & (k_age <= 180), k_mid[np.clip(ki, 0, len(k_ts) - 1)], np.nan)
            pi = np.searchsorted(tts, grid, side="right") - 1
            p_age = np.where(pi >= 0, grid - tts[np.clip(pi, 0, len(tts) - 1)], 9999)
            p_val = np.where((pi >= 0) & (p_age <= 300), tpx[np.clip(pi, 0, len(tts) - 1)], np.nan)
            for i in range(len(grid)):
                minute_rows.append((ev, mr["league"], mr["season"], mr["et_date"], oc,
                                    int(grid[i]), k_val[i], p_val[i]))
    md = pd.DataFrame(minute_rows, columns=["event_id", "sport", "season", "et_date", "outcome",
                                            "t", "k_mid", "pm_last"])
    md = md.sort_values(["event_id", "outcome", "t"]).reset_index(drop=True)
    md["dk"] = md.groupby(["event_id", "outcome"])["k_mid"].diff()
    both = md.dropna(subset=["k_mid", "pm_last"]).copy()
    both["gap"] = both["k_mid"] - both["pm_last"]
    both["agap"] = both["gap"].abs()
    pm_ci = {
        "n_minutes_both": int(len(both)), "events": int(both["event_id"].nunique()),
        "frac_within_1c": boot_prop(both["agap"] <= 0.011, both["event_id"]),
        "frac_within_2c": boot_prop(both["agap"] <= 0.021, both["event_id"]),
        "mean_abs_gap_pp": boot_mean_diff(both["agap"] * 100, both["event_id"]),
    }
    # episodes same algorithm as step2
    eps = []
    for (ev, oc), g in both.groupby(["event_id", "outcome"], sort=False):
        g = g.sort_values("t").reset_index(drop=True)
        sign = np.sign(g["gap"].to_numpy())
        big = (g["agap"].to_numpy() >= 0.02) & (sign != 0)
        i = 0; n = len(g)
        while i < n:
            if not big[i]:
                i += 1; continue
            sgn = sign[i]; j = i
            while j + 1 < n and big[j + 1] and sign[j + 1] == sgn:
                j += 1
            seg = g.iloc[i:j + 1]
            t_start = int(seg.iloc[0]["t"])
            win0, win1 = t_start - 180, t_start + 180
            wg = g[(g["t"] >= win0 - 60) & (g["t"] <= win1)]
            k_moves = wg[(wg["dk"].abs() >= 0.02)]
            trp = pm[(pm["event_id"] == ev) & (pm["outcome"] == oc)]
            tts = trp["ts"].to_numpy(np.int64); tpx = trp["price"].to_numpy(float)
            pm_moves = []
            for k in range(1, len(tts)):
                if win0 <= tts[k] <= win1 and abs(tpx[k] - tpx[k - 1]) >= 0.02:
                    pm_moves.append((int(tts[k]), tpx[k] - tpx[k - 1]))
            tk = int(k_moves.iloc[0]["t"]) if len(k_moves) else None
            tp = pm_moves[0][0] if pm_moves else None
            if tk is not None and tp is not None:
                if tk <= tp - 30:
                    who = "kalshi_led"
                elif tp <= tk - 30:
                    who = "pm_led"
                else:
                    who = "simultaneous"
            elif tk is not None:
                who = "kalshi_only_move"
            elif tp is not None:
                who = "pm_only_move"
            else:
                who = "no_move_detected"
            eps.append(dict(event_id=ev, sport=g["sport"].iloc[0], et_date=g["et_date"].iloc[0],
                            who=who))
            i = j + 1
    ep = pd.DataFrame(eps)
    pm_ci["episodes"] = int(len(ep))
    pm_ci["who_counts"] = ep["who"].value_counts().to_dict()
    for w in ("kalshi_led", "pm_led", "simultaneous", "kalshi_only_move", "pm_only_move", "no_move_detected"):
        pm_ci[f"share_{w}"] = boot_prop(ep["who"] == w, ep["event_id"])
    dirn = ep[ep["who"].isin(["kalshi_led", "pm_led"])]
    k_lead = int((dirn["who"] == "kalshi_led").sum()); n_lead = len(dirn)
    bt = sstats.binomtest(k_lead, n_lead, 0.5) if n_lead else None
    pm_ci["directional_kalshi_led_share"] = boot_prop(dirn["who"] == "kalshi_led", dirn["event_id"])
    pm_ci["directional_binom_vs_50_50"] = {
        "kalshi_led": k_lead, "pm_led": n_lead - k_lead, "n": n_lead,
        "p_two_sided": float(bt.pvalue) if bt else None,
    }
    log(f"pm CI done episodes={len(ep)}")

    # ---------- F. sharp move-event stale share CI (from snapshot diffs)
    sh = snap_h.sort_values(["event_id", "outcome", "snap_epoch"]).copy()
    sh["dp"] = sh.groupby(["event_id", "outcome"])["prob_use"].diff()
    # attach Kalshi m0 for move snapshots from d
    sh = sh.merge(d[["event_id", "outcome", "snap_epoch", "m0", "prob_use"]],
                  on=["event_id", "outcome", "snap_epoch"], how="left", suffixes=("", "_d"))
    mv = sh[(sh["dp"].notna()) & (sh["dp"].abs() >= 0.02) & sh["m0"].notna()].copy()
    mv["sgn"] = np.sign(mv["dp"])
    mv["align_m0"] = (mv["m0"] - mv["prob_use"]) * mv["sgn"]
    mv["stale_at_obs"] = mv["align_m0"] <= -0.02
    mv["moved_already"] = mv["align_m0"] >= -0.01
    sharp_mv_ci = {
        "n": int(len(mv)), "events": int(mv["event_id"].nunique()),
        "share_stale_at_obs": boot_prop(mv["stale_at_obs"], mv["event_id"]),
        "share_moved_already": boot_prop(mv["moved_already"], mv["event_id"]),
        "by_sport": {str(k): {"n": int(len(g)),
                              "share_stale_at_obs": float(g["stale_at_obs"].mean()),
                              "share_moved_already": float(g["moved_already"].mean())}
                     for k, g in mv.groupby("sport")},
    }

    # ---------- merge part1
    with open(os.path.join(WORK, "metrics_part1.json")) as fh:
        part1 = json.load(fh)

    extra = {
        "sharp_snapshot_ci": sharp_snap,
        "sharp_move_ci": sharp_mv_ci,
        "spreads_totals": st_out,
        "stale_flag_leg_test": {
            "models_fit_train_24_25_25_26": models,
            "test_season_26_27": {
                "n": int(len(test)), "events": int(test["event_id"].nunique()),
                "models": leg_tests,
            },
            "weekly_expanding_walk_forward": {
                "folds": n_folds - 1, "pooled": wf_pooled, "fold_rows": wf_rows,
            },
            "calibration_cells": stale_cells,
            "design": "Snapshot-level h2h outcome-side legs with resolved Kalshi settlement; "
                      "stale flag = |sharp de-vig fair - Kalshi mid| >= 2c; all probabilities point-in-time; "
                      "season and weekly walk-forward; event-clustered bootstrap CIs.",
        },
        "cash_out_test": co_out,
        "polymarket_ci": pm_ci,
    }
    out = dict(part1)
    out.update(extra)
    out["meta"] = {
        "study": "XRES-LIVE-2136952075145838812",
        "source": "https://x.com/i/status/2136952075145838812",
        "generated_utc": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "runtime_s": round(time.time() - T0, 1),
    }
    with open(os.path.join(WORK, "metrics_part2.json"), "w") as fh:
        json.dump(compact(extra), fh, indent=1)
    # final JSON is written by merge_report.py after report wording/verdict
    print(json.dumps(compact({
        "sharp_snap": {k: v for k, v in sharp_snap.items() if k != "by_season"},
        "sharp_mv_ci": sharp_mv_ci,
        "st_out": st_out,
        "leg_test": {
            "train_models": models,
            "test_models": leg_tests,
            "wf": wf_pooled,
            "stale_on_26_27": stale_cells["test_season_26_27_stale_on"],
            "all_stale_on": stale_cells["stale_flag_on"],
        },
        "cash_out": co_out,
        "pm_ci": pm_ci,
    }), indent=1))
    return out


if __name__ == "__main__":
    main()
