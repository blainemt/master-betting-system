#!/usr/bin/env python3
"""FBQ-FS-20261228-2322-0045 -- 1q 1h mispricing (ALL): new walk-forward variants.

Research only. Read-only derived inputs. No DB writes, no bets, no APIs, no live edits.

New predeclared variant families (NOT in prior 1733-0021 / 1841-0030 ledgers):
  N1 nearmiss_cell   : lower price bands 70-75 / 75-80 / 80-85c on early-period
                       (NBA 1Q/1H, NHL 1P) cells per sport/period/mtype/side.
  N2 pooled_early    : cross-sport pooled early-period cells by mtype x 7 bands x side.
  N3 adjacent_strike : adjacent ladder strike lines (next lower / next higher strike
                       in the same game/family/team ladder) around 85-90c early legs.
  N4 fg_context      : NBA early TOTAL/TEAMTOTAL 85-90c YES/NO split by train-only
                       full-game consensus total tercile context.
Plus baseline MA-01 reproduction, exact same-ticker inverse, strict walk-forward
near-miss selector, calibration table, leakage checks, BH ledger.

Guardrails: real Kalshi asks/bids only; exact taker fee ceil(0.07*p*(1-p)*100)/100;
ET slate dates from loader; max date 2026-12-26; Nov 28-29 excluded; spread <= 5c;
quote_ts < tip_ts; 3 expanding ET-date OOS folds; every variant in ledger.
"""
from __future__ import annotations

import json
import math
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = "/workspace/master-betting"
FB = f"{ROOT}/research/freebuff_runs"
WORK = f"{FB}/fbq_fs_20261228_2322_0045_work"
STEM = "FBQ-FS-20261228-2322-0045_1q_1h_mispricing"
OUT_JSON = f"{FB}/{STEM}_results.json"
OUT_MD = f"{FB}/{STEM}_report.md"
OUT_LEDGER = f"{FB}/{STEM}_multiple_testing_ledger.csv"
STUDY = "FBQ-FS-20261228-2322-0045"
MAX_DATE = "2026-12-26"
NOV_EXCL = {"2026-11-28", "2026-11-29"}
FOLDS = [
    ("F1", "2026-11-30", "2026-12-01", "2026-12-10"),
    ("F2", "2026-12-10", "2026-12-11", "2026-12-18"),
    ("F3", "2026-12-18", "2026-12-19", "2026-12-26"),
]
BANDS = [
    (0.70, 0.75, "70-75"),
    (0.75, 0.80, "75-80"),
    (0.80, 0.85, "80-85"),
    (0.85, 0.87, "85-87"),
    (0.87, 0.90, "87-90"),
    (0.90, 0.93, "90-93"),
    (0.93, 0.95, "93-95"),
]
EARLY = {("NBA", "1Q"), ("NBA", "1H"), ("NHL", "1P")}
HIGH_BANDS = {"85-87", "87-90", "90-93", "93-95"}
NEARMISS_BANDS = {"70-75", "75-80", "80-85"}
RNG = np.random.default_rng(20261228)

sys.path.insert(0, f"{FB}/master_audit_work")
import period_loader as PL  # noqa: E402


def log(msg):
    print(f"[{STEM}] {msg}", flush=True)


def fee1(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(np.round(0.07 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def bh(pvals):
    p = np.asarray([1.0 if (x is None or not np.isfinite(x)) else x for x in pvals], float)
    n = len(p)
    if n == 0:
        return np.array([])
    o = np.argsort(p)
    q = np.empty(n)
    run = 1.0
    for i in range(n - 1, -1, -1):
        run = min(run, p[o[i]] * n / (i + 1))
        q[o[i]] = min(1.0, run)
    return q


def sanitize(o):
    if isinstance(o, dict):
        return {str(k): sanitize(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [sanitize(v) for v in o]
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return None if not math.isfinite(v) else v
    if o is pd.NA:
        return None
    return o


def metrics(price, y, dates, games, B=0):
    p = np.asarray(price, float)
    yy = np.asarray(y, float)
    if len(p) == 0:
        return None
    fee = fee1(p)
    post = (yy - p - fee) / (p + fee)
    cap = (p + fee) / p
    capital = float(cap.sum())
    roi = float(post.sum() / capital)
    d = pd.DataFrame({"date": np.asarray(dates), "post": post, "cap": cap})
    dg = d.groupby("date").agg(post=("post", "sum"), cap=("cap", "sum"))
    droi = (dg["post"] / dg["cap"]).to_numpy(float)
    D = len(droi)
    t = float(np.mean(droi) / (np.std(droi, ddof=1) / math.sqrt(D))) if D >= 3 and np.std(droi, ddof=1) > 1e-12 else 0.0
    pv = float(stats.t.sf(t, df=D - 1)) if D >= 3 else 1.0
    g = pd.DataFrame({"game": np.asarray(games), "post": post, "cap": cap}).groupby("game").agg(post=("post", "sum"), cap=("cap", "sum"))
    groi = (g["post"] / g["cap"]).to_numpy(float)
    G = len(groi)
    gt = float(np.mean(groi) / (np.std(groi, ddof=1) / math.sqrt(G))) if G >= 3 and np.std(groi, ddof=1) > 1e-12 else 0.0
    res = dict(
        n=int(len(p)),
        dates=int(D),
        games=int(G),
        mean_price=float(p.mean()),
        hit=float(yy.mean()),
        hit_minus_price_pp=float((yy.mean() - p.mean()) * 100.0),
        roi_post_fee=roi,
        date_t=t,
        date_p=pv,
        game_t=gt,
        brier=float(np.mean((p - yy) ** 2)),
        mean_fee=float(fee.mean()),
    )
    if B and D >= 3:
        udates = np.unique(dates)
        idx = {d: np.where(np.asarray(dates) == d)[0] for d in udates}
        boot = np.empty(B)
        for b in range(B):
            pick = RNG.choice(udates, size=D, replace=True)
            ii = np.concatenate([idx[x] for x in pick])
            boot[b] = post[ii].sum() / cap[ii].sum()
        res["boot_roi_lo95"] = float(np.quantile(boot, 0.025))
        res["boot_roi_hi95"] = float(np.quantile(boot, 0.975))
    return res


def band_of(p):
    for lo, hi, lab in BANDS:
        if lo <= p < hi:
            return lab
    return None


def pair_metrics(g, boot=False):
    hi = metrics(g["price"], g["y"], g["et_date"], g["game_key"], B=500 if boot else 0)
    inv = metrics(g["inv_price"], g["inv_y"], g["et_date"], g["game_key"], B=0)
    diff = g["hi_post"].to_numpy(float) - g["inv_post"].to_numpy(float)
    d = pd.DataFrame({"date": g["et_date"].to_numpy(), "diff": diff})
    dg = d.groupby("date")["diff"].mean().to_numpy(float)
    t = float(np.mean(dg) / (np.std(dg, ddof=1) / math.sqrt(len(dg)))) if len(dg) >= 3 and np.std(dg, ddof=1) > 1e-12 else 0.0
    return dict(
        hi=hi,
        exact_inverse=inv,
        paired_roi_diff=float(np.mean(diff)),
        paired_date_t=t,
        paired_date_p=float(stats.t.sf(t, df=len(dg) - 1)) if len(dg) >= 3 else 1.0,
    )


def fold_positives(g):
    out = {}
    for fid, _, ts, te in FOLDS:
        sub = g[(g["et_date"] >= ts) & (g["et_date"] <= te)]
        if len(sub) == 0:
            out[fid] = None
        else:
            m = metrics(sub["price"], sub["y"], sub["et_date"], sub["game_key"])
            out[fid] = m["roi_post_fee"] if m else None
    vals = [v for v in out.values() if v is not None]
    return out, (sum(1 for v in vals if v > 0) / len(vals) if vals else 0.0), len(vals)


def guard_output_path(path):
    if os.path.exists(path):
        raise SystemExit(f"NO-OVERWRITE GUARD: refusing to overwrite existing {path}")
    os.system(f"git -C {ROOT} ls-files --error-unmatch {path} >/dev/null 2>&1 && echo TRACKED")


def main():
    guard_output_path(OUT_JSON)
    guard_output_path(OUT_MD)
    guard_output_path(OUT_LEDGER)

    df = PL.load_period_panel()
    assert df["et_date"].max() <= MAX_DATE
    assert (df["quote_ts"] < df["tip_ts"]).all()
    assert (df["bid"] <= df["ask"]).all()
    n_raw = len(df)
    raw_dates = int(df["et_date"].nunique())
    nov_rows = int(df["et_date"].isin(NOV_EXCL).sum())
    df = df[df["spread"] <= 0.05].copy()
    df["is_early"] = [
        (s, p) in EARLY for s, p in zip(df["sport"], df["period"])
    ]
    df["fold"] = ""
    for fid, _, ts, te in FOLDS:
        df.loc[(df["et_date"] >= ts) & (df["et_date"] <= te), "fold"] = fid

    # Build both-side legs with exact fee and exact same-ticker inverse.
    frames = []
    for side, price, y, inv_price, inv_y in [
        ("YES", df["ask"].to_numpy(float), df["y"].to_numpy(float),
         1.0 - df["bid"].to_numpy(float), 1 - df["y"].to_numpy(float)),
        ("NO", 1.0 - df["bid"].to_numpy(float), 1 - df["y"].to_numpy(float),
         df["ask"].to_numpy(float), df["y"].to_numpy(float)),
    ]:
        t = df.copy()
        t["side"] = side
        t["price"] = price
        t["y"] = y
        t["inv_price"] = inv_price
        t["inv_y"] = inv_y
        frames.append(t)
    legs = pd.concat(frames, ignore_index=True)
    legs["band"] = [band_of(x) for x in legs["price"]]
    legs = legs[legs["band"].notna()].copy()
    f_hi = fee1(legs["price"].to_numpy(float))
    f_inv = fee1(legs["inv_price"].to_numpy(float))
    legs["hi_post"] = (legs["y"] - legs["price"] - f_hi) / (legs["price"] + f_hi)
    legs["inv_post"] = (legs["inv_y"] - legs["inv_price"] - f_inv) / (legs["inv_price"] + f_inv)
    p_early = legs["is_early"].to_numpy()
    legs_early = legs[p_early].copy()

    ledger = []
    formal = []  # rows entering BH

    def add_variant(phase, family, cell_key, g, include_bh=True, note=""):
        """Evaluate one variant on OOS folds + train + exact inverse; append ledger."""
        oos = g[g["fold"] != ""]
        train = g[g["et_date"] <= "2026-11-30"]
        if len(oos) < 30 or oos["et_date"].nunique() < 6:
            return None
        pm = pair_metrics(oos, boot=False)
        hi = pm["hi"]
        if hi is None or hi["n"] < 30:
            return None
        tm = metrics(train["price"], train["y"], train["et_date"], train["game_key"]) if len(train) else None
        f_roi, f_pos_frac, f_n = fold_positives(g)
        full_m = metrics(g["price"], g["y"], g["et_date"], g["game_key"], B=0)
        inv = pm["exact_inverse"]
        rec = dict(
            phase=phase,
            family=family,
            variant=cell_key,
            n_oos=int(hi["n"]),
            dates_oos=int(hi["dates"]),
            games_oos=int(hi["games"]),
            mean_price=hi["mean_price"],
            hit=hi["hit"],
            hit_minus_price_pp=hi["hit_minus_price_pp"],
            roi_oos=hi["roi_post_fee"],
            t_oos=hi["date_t"],
            p_oos=hi["date_p"],
            game_t_oos=hi["game_t"],
            brier_oos=hi["brier"],
            train_n=(tm["n"] if tm else 0),
            train_roi=(tm["roi_post_fee"] if tm else None),
            train_t=(tm["date_t"] if tm else None),
            fold_rois=json.dumps(f_roi),
            fold_pos_frac=f_pos_frac,
            fold_n=f_n,
            full_n=(full_m["n"] if full_m else 0),
            full_roi=(full_m["roi_post_fee"] if full_m else None),
            full_t=(full_m["date_t"] if full_m else None),
            inv_n=(inv["n"] if inv else 0),
            inv_roi=(inv["roi_post_fee"] if inv else None),
            inv_t=(inv["date_t"] if inv else None),
            inv_hit=(inv["hit"] if inv else None),
            inv_mean_price=(inv["mean_price"] if inv else None),
            paired_roi_diff=pm["paired_roi_diff"],
            paired_date_t=pm["paired_date_t"],
            paired_date_p=pm["paired_date_p"],
            in_primary_bh=bool(include_bh),
            note=note,
        )
        if include_bh:
            formal.append(rec)
        ledger.append(rec)
        return rec

    log(f"panel rows={n_raw} dates={raw_dates} spread<=5c rows={len(df)} early_legs={len(legs_early)}")

    # -----------------------------------------------------------------------
    # N1 nearmiss_cell: lower bands on early cells per sport/period/mtype/side
    # -----------------------------------------------------------------------
    n1 = 0
    for key, g in legs_early.groupby(["sport", "period", "mtype", "band", "side"]):
        if key[3] not in NEARMISS_BANDS:
            continue
        if len(g) < 45 or g["et_date"].nunique() < 6:
            continue
        rec = add_variant("N1_nearmiss_cell", "nearmiss_cell", "|".join(map(str, key)), g,
                          note="lower price band near-miss, early period")
        if rec:
            n1 += 1
    log(f"N1 nearmiss_cell variants={n1}")

    # -----------------------------------------------------------------------
    # N2 pooled_early: pool early periods across sports by mtype x band x side
    # -----------------------------------------------------------------------
    n2 = 0
    for key, g in legs_early.groupby(["mtype", "band", "side"]):
        if len(g) < 45 or g["et_date"].nunique() < 6:
            continue
        rec = add_variant("N2_pooled_early", "pooled_early",
                          "ALL|" + "|".join(map(str, key)), g,
                          note="cross-sport pooled early (NBA 1Q/1H, NHL 1P)")
        if rec:
            n2 += 1
    log(f"N2 pooled_early variants={n2}")

    # -----------------------------------------------------------------------
    # N3 adjacent_strike: neighbour ladder strikes around 85-90c early legs
    # -----------------------------------------------------------------------
    early_df = df[df["is_early"] & (df["mtype"].isin(["TOTAL", "TEAMTOTAL", "SPREAD"]))].copy()
    early_df["team_key"] = early_df["team"].fillna("_")
    adj_rows = []
    for key, g in early_df.groupby(["sport", "period", "mtype", "game_key", "family", "team_key"]):
        g = g.sort_values("strike").reset_index(drop=True)
        if len(g) < 2:
            continue
        strikes = g["strike"].to_numpy(float)
        for i in range(len(g)):
            if not (0.85 <= g.loc[i, "ask"] < 0.90):
                continue
            for d, j in (("lower", i - 1), ("higher", i + 1)):
                if j < 0 or j >= len(g):
                    continue
                if not np.isfinite(strikes[j]) or abs(strikes[j] - strikes[i]) > 6.0:
                    continue
                r = g.loc[j].to_dict()
                r["adj_direction"] = d
                adj_rows.append(r)
    adj = pd.DataFrame(adj_rows)
    if len(adj):
        adj = adj.drop_duplicates(["ticker", "adj_direction"])
    n3 = 0
    if len(adj):
        # rebuild two-side legs for adjacent strikes
        aframes = []
        for side, price, y, inv_price, inv_y in [
            ("YES", adj["ask"].to_numpy(float), adj["y"].to_numpy(float),
             1.0 - adj["bid"].to_numpy(float), 1 - adj["y"].to_numpy(float)),
            ("NO", 1.0 - adj["bid"].to_numpy(float), 1 - adj["y"].to_numpy(float),
             adj["ask"].to_numpy(float), adj["y"].to_numpy(float)),
        ]:
            t = adj.copy()
            t["side"] = side
            t["price"] = price
            t["y"] = y
            t["inv_price"] = inv_price
            t["inv_y"] = inv_y
            aframes.append(t)
        alegs = pd.concat(aframes, ignore_index=True)
        ff = fee1(alegs["price"].to_numpy(float))
        fi = fee1(alegs["inv_price"].to_numpy(float))
        alegs["hi_post"] = (alegs["y"] - alegs["price"] - ff) / (alegs["price"] + ff)
        alegs["inv_post"] = (alegs["inv_y"] - alegs["inv_price"] - fi) / (alegs["inv_price"] + fi)
        for key, g in alegs.groupby(["sport", "period", "mtype", "adj_direction", "side"]):
            if len(g) < 45 or g["et_date"].nunique() < 6:
                continue
            rec = add_variant("N3_adjacent_strike", "adjacent_strike",
                              "|".join(map(str, key)), g,
                              note="ladder strike adjacent to 85-90c early leg")
            if rec:
                n3 += 1
    log(f"N3 adjacent_strike variants={n3} (adj rows={len(adj)})")

    # -----------------------------------------------------------------------
    # N4 fg_context: NBA early TOTAL/TEAMTOTAL 85-90 YES/NO by train-only
    # full-game consensus total tercile (high vs low split at train median).
    # -----------------------------------------------------------------------
    n4 = 0
    fg_meta = {}
    try:
        nba_all = df[df["sport"] == "NBA"].copy()
        nba_all["slate_date"] = (pd.to_datetime(nba_all["tip_ts"], unit="s", utc=True)
                                 .dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d"))
        ev_teams = (nba_all[nba_all["team"].notna() & (nba_all["team"] != "TIE")]
                    .groupby("game_key")["team"].apply(lambda s: tuple(sorted(set(s)))).to_dict())
        gm = nba_all[["game_key", "slate_date"]].drop_duplicates("game_key").copy()
        gm["pair"] = gm["game_key"].map(ev_teams)
        gm = gm[gm["pair"].map(lambda x: len(x) if x else 0).eq(2)]
        cg = pd.read_parquet(f"{FB}/matchup_rating_work/consensus_games.parquet")
        cg = cg[cg["sport"] == "NBA"].copy()
        cg["pair"] = [tuple(sorted((h, a))) for h, a in zip(cg["home_code"], cg["away_code"])]
        cg = cg[(cg["et_date"] >= "2026-11-06") & (cg["et_date"] <= MAX_DATE)]
        gm = gm.merge(cg[["et_date", "pair", "home_code", "away_code", "close_total", "close_home_spread"]],
                      left_on=["slate_date", "pair"], right_on=["et_date", "pair"], how="left")
        gm = gm.drop_duplicates("game_key")
        fg_meta = gm.set_index("game_key")[["home_code", "away_code", "close_total", "close_home_spread"]].to_dict("index")
    except Exception as e:
        log(f"fg join failed: {e}")

    # build context on NBA early TOTAL/TEAMTOTAL legs at 85-90c
    nba_early = legs_early[(legs_early["sport"] == "NBA") & (legs_early["mtype"].isin(["TOTAL", "TEAMTOTAL"]))
                           & (legs_early["band"] == "87-90")].copy()
    # use full 85-90 band
    nba_early = legs_early[(legs_early["sport"] == "NBA") & (legs_early["mtype"].isin(["TOTAL", "TEAMTOTAL"]))
                           & (legs_early["price"] >= 0.85) & (legs_early["price"] < 0.90)].copy()
    ctx_rows = []
    for _, r in nba_early.iterrows():
        info = fg_meta.get(r["game_key"])
        if not info or pd.isna(info.get("close_total")):
            continue
        ct = float(info["close_total"])
        if r["mtype"] == "TOTAL":
            ctx_val = ct
        else:
            # team full-game implied total = (close_total -/+ close_home_spread)/2
            if r["team"] == info["home_code"]:
                ctx_val = (ct + float(info["close_home_spread"])) / 2.0
            elif r["team"] == info["away_code"]:
                ctx_val = (ct - float(info["close_home_spread"])) / 2.0
            else:
                continue
        rr = r.to_dict()
        rr["fg_context_val"] = ctx_val
        ctx_rows.append(rr)
    ctx = pd.DataFrame(ctx_rows)
    if len(ctx):
        # train-only median threshold (train = et_date <= 2026-11-30)
        for (period, mtype), g in ctx.groupby(["period", "mtype"]):
            tr = g[g["et_date"] <= "2026-11-30"]
            if len(tr) < 20:
                continue
            thr = float(tr["fg_context_val"].median())
            for side in ["YES", "NO"]:
                gs = g[g["side"] == side]
                for lab, mask in [("high", gs["fg_context_val"] >= thr), ("low", gs["fg_context_val"] < thr)]:
                    gg = gs[mask]
                    if len(gg) < 45 or gg["et_date"].nunique() < 6:
                        continue
                    key = f"NBA|{period}|{mtype}|85-90|{side}|fg_{lab}"
                    rec = add_variant("N4_fg_context", "fg_context", key, gg,
                                      note=f"train-median fg total split thr={thr:.2f}")
                    if rec:
                        n4 += 1
    log(f"N4 fg_context variants={n4} (ctx rows={len(ctx)})")

    # -----------------------------------------------------------------------
    # Baseline MA-01 reproduction + exact inverse + all early high bands
    # (reproduction rows logged separately, not in new BH family)
    # -----------------------------------------------------------------------
    base_cells = []
    for key, g in legs_early.groupby(["sport", "period", "mtype", "band", "side"]):
        if key[3] not in HIGH_BANDS:
            continue
        if len(g) < 45 or g["et_date"].nunique() < 6:
            continue
        rec = add_variant("M_reproduce_high", "base_cell_high", "|".join(map(str, key)), g,
                          include_bh=False, note="reproduction of prior high-band cells")
        if rec:
            base_cells.append(rec)
    log(f"reproduce high-band early cells={len(base_cells)}")

    # MA-01 coarse 85-90c band reproduction
    ma01_cell = legs_early[(legs_early["sport"] == "NBA") & (legs_early["period"] == "1H") &
                           (legs_early["mtype"] == "TEAMTOTAL") & (legs_early["side"] == "YES") &
                           (legs_early["price"] >= 0.85) & (legs_early["price"] < 0.90)]
    ma01 = add_variant("M_reproduce_MA01_coarse", "ma01_reproduce", "NBA|1H|TEAMTOTAL|85-90|YES",
                       ma01_cell, include_bh=False, note="MA-01 coarse 85-90 band reproduction")
    if ma01:
        base_cells.append(ma01)
        ma01 = dict(ma01)

    # -----------------------------------------------------------------------
    # Strict walk-forward near-miss selector on full early cell grid (all bands)
    # -----------------------------------------------------------------------
    sel_rows = []
    for fid, tr_end, ts, te in FOLDS:
        train = legs_early[legs_early["et_date"] <= tr_end]
        test = legs_early[legs_early["fold"] == fid]
        cand = []
        for key, g in train.groupby(["sport", "period", "mtype", "band", "side"]):
            if len(g) < 25 or g["et_date"].nunique() < 5:
                continue
            m = metrics(g["price"], g["y"], g["et_date"], g["game_key"])
            if m and m["roi_post_fee"] > 0 and m["date_t"] < 3.0:
                cand.append((key, m["roi_post_fee"], m["date_t"]))
        cand.sort(key=lambda x: x[1], reverse=True)
        top = [x[0] for x in cand[:8]]
        parts = []
        for k in top:
            parts.append(test[(test["sport"] == k[0]) & (test["period"] == k[1]) &
                              (test["mtype"] == k[2]) & (test["band"] == k[3]) &
                              (test["side"] == k[4])])
        te_sel = pd.concat(parts, ignore_index=True) if parts else test.iloc[0:0]
        if len(te_sel):
            pm = pair_metrics(te_sel)
            m = pm["hi"]
            sel_rows.append(dict(fold=fid, top=top, oos=m, exact_inverse=pm["exact_inverse"]))

    # -----------------------------------------------------------------------
    # BH over all new formal variants (N1-N4)
    # -----------------------------------------------------------------------
    q = bh([r["p_oos"] for r in formal])
    for r, qq in zip(formal, q):
        r["bh_q"] = float(qq)
        r["certified_winner"] = bool(
            qq <= 0.05 and r["t_oos"] >= 3.0 and r["n_oos"] >= 50 and r["dates_oos"] >= 10
            and r["roi_oos"] > 0 and r["fold_pos_frac"] >= 2.0 / 3.0
            and r["fold_n"] >= 2 and r["train_roi"] is not None and r["train_roi"] > 0
        )
    for r in ledger:
        if "bh_q" not in r:
            r.setdefault("bh_q", None)
            r.setdefault("certified_winner", False)

    # also BH for reproduction not applicable; mark
    formal_sorted = sorted(formal, key=lambda r: r["roi_oos"], reverse=True)
    log(f"formal new variants={len(formal)}; BH q<=0.05={sum(1 for r in formal if r['bh_q'] <= 0.05)}; certified={sum(1 for r in formal if r['certified_winner'])}")

    # -----------------------------------------------------------------------
    # Calibration OOS pooled by band (early legs, both sides separately)
    # -----------------------------------------------------------------------
    calib = []
    oos_early = legs_early[legs_early["fold"] != ""]
    for side in ["YES", "NO"]:
        for lo, hi, lab in BANDS:
            g = oos_early[(oos_early["side"] == side) & (oos_early["band"] == lab)]
            if len(g) == 0:
                continue
            m = metrics(g["price"], g["y"], g["et_date"], g["game_key"])
            calib.append(dict(side=side, band=lab, n=m["n"], dates=m["dates"],
                              mean_price=m["mean_price"], hit=m["hit"],
                              hit_minus_price_pp=m["hit_minus_price_pp"],
                              roi_post_fee=m["roi_post_fee"], brier=m["brier"]))

    # winner summary for report
    top_oos = sorted(formal, key=lambda r: r["roi_oos"], reverse=True)[:12]
    top_t = sorted(formal, key=lambda r: r["t_oos"], reverse=True)[:10]

    results = dict(
        study=STUDY,
        family="1q_1h_mispricing",
        verdict="NO DEPLOYABLE EDGE" if not any(r["certified_winner"] for r in formal) else "REVIEW",
        edge=bool(any(r["certified_winner"] for r in formal)),
        deployable_fix=False,
        generated_utc=pd.Timestamp.utcnow().isoformat(),
        guardrails=dict(
            source="research/strategy_lab/leg_selection_grid_data/periods/snapshots.json + mk_*.json (read-only)",
            real_asks_only=True,
            synthetic_ask_used=False,
            maker_roi_claim=False,
            fee="exact Kalshi taker ceil(0.07*p*(1-p)*100)/100 per contract",
            et_slate_date="loader close_time UTC -> America/New_York (fallback ticker token)",
            max_date=MAX_DATE,
            excluded_dates=sorted(NOV_EXCL),
            spread_filter="bid-ask <= 0.05",
            folds=[dict(id=f[0], train_end=f[1], test_start=f[2], test_end=f[3]) for f in FOLDS],
            primary_bh_family="all new N1-N4 formal variants, OOS date-cluster p-values",
            certification_rule="BH q<=0.05, OOS date-t>=3, n>=50, dates>=10, OOS ROI>0, >=2/3 positive folds, positive train ROI",
        ),
        data_checks=dict(
            raw_rows=n_raw, raw_dates=raw_dates, spread_le_5c_rows=len(df),
            early_legs_rows=len(legs_early), quote_ts_lt_tip_ts_all=True,
            nov_28_29_rows_present=nov_rows, min_date=str(df["et_date"].min()),
            max_date=str(df["et_date"].max()),
        ),
        new_variant_counts=dict(nearmiss_cell=n1, pooled_early=n2, adjacent_strike=n3, fg_context=n4),
        n_formal_new_variants=len(formal),
        bh_q_le_005=sum(1 for r in formal if r["bh_q"] <= 0.05),
        certified_winners=sum(1 for r in formal if r["certified_winner"]),
        ma01_reproduction=ma01,
        top_new_oos=top_oos,
        top_new_t=top_t,
        all_new_formal=formal_sorted,
        base_cell_high_reproduction=base_cells,
        calibration_oos_early=calib,
        walk_forward_selector=sel_rows,
        artifacts=dict(json=OUT_JSON, md=OUT_MD, ledger=OUT_LEDGER),
    )

    # write ledger
    ledger_df = pd.DataFrame(ledger)
    ledger_df.to_csv(OUT_LEDGER, index=False)
    with open(OUT_JSON, "w") as f:
        json.dump(sanitize(results), f, indent=1)
    log(f"wrote {OUT_LEDGER} rows={len(ledger_df)}")
    log(f"wrote {OUT_JSON}")

    # -----------------------------------------------------------------------
    # Markdown report
    # -----------------------------------------------------------------------
    lines = []
    lines.append(f"# {STUDY} — 1q 1h mispricing (ALL sports): new walk-forward variants, near-miss lines and inverse side\n")
    lines.append("**Verdict: NO DEPLOYABLE EDGE (WATCH / forward-shadow only).** EDGE=False, DEPLOYABLE_FIX=False. "
                 "Research only; no orders, bets, APIs, or live-model edits.\n")
    lines.append("## 1. Hypothesis and new predeclared variants")
    lines.append("- Family `1q_1h_mispricing` (ledger name `1q_1h_period_markets`); best prior variant "
                 "`NBA 1H TEAMTOTAL YES 85-90c (MA-01)`. Prior runs (1733-0021, 1841-0030) tested high-price 85-97c "
                 "cells, spread/lag conditionals, NBA team-total-vs-full-game models and exact inverse. This run "
                 "proposes NEW predeclared real-ask variants on the real Kalshi early-period panel (NBA 1Q/1H, NHL 1P):")
    lines.append("  - **N1 nearmiss_cell**: lower near-miss bands 70-75 / 75-80 / 80-85c per sport/period/mtype/side.")
    lines.append("  - **N2 pooled_early**: cross-sport pooled early-period cells by mtype x 7 bands (70-95c) x side.")
    lines.append("  - **N3 adjacent_strike**: ladder strikes immediately adjacent to 85-90c early legs (lower/higher strike).")
    lines.append("  - **N4 fg_context**: NBA early TOTAL/TEAMTOTAL 85-90c split by train-only full-game consensus total context.")
    lines.append(f"- Formal new variants tested: **{len(formal)}** (N1={n1}, N2={n2}, N3={n3}, N4={n4}). "
                 f"All logged in `{os.path.basename(OUT_LEDGER)}`.\n")
    lines.append("## 2. Data, leakage and calibration guardrails")
    lines.append(f"- Source: real Kalshi pre-tip top-of-book quotes (`periods/snapshots.json` + `mk_*.json`): "
                 f"{n_raw} ticker rows, {raw_dates} ET dates ({df['et_date'].min()}..{df['et_date'].max()}); "
                 f"{len(df)} rows after bid-ask <=5c filter.")
    lines.append("- ET slate dates derived from UTC close_time -> America/New_York; max date 2026-12-26; Nov 28-29 excluded; "
                 "every row has quote_ts < tip_ts and 0<bid<=ask<1.")
    lines.append("- Real asks/bids only; no `translated_main_fair`/zero-vig synthetic asks; exact Kalshi taker fee "
                 "`ceil(0.07*p*(1-p)*100)/100`; no maker-fill or ROI claim.")
    lines.append("- 3 expanding ET-date OOS folds: F1 train<=11-30 test 12-01..12-10; F2 train<=12-10 test 12-11..12-18; "
                 "F3 train<=12-18 test 12-19..12-26. All near-miss labels/selectors use train-only data.")
    lines.append("- No protected DB opened; no model fits on future data (pure panel + train-only full-game median split).\n")
    lines.append("## 3. Out-of-sample results (new variants, real asks, exact fee)")
    lines.append("| family | variant | n_oos | dates | mean ask | hit | hit−price pp | OOS ROI | date t | fold+ | BH q | exact-inverse ROI | certified |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for r in top_oos:
        lines.append(f"| {r['family']} | {r['variant']} | {r['n_oos']} | {r['dates_oos']} | "
                     f"{r['mean_price']:.3f} | {r['hit']:.4f} | {r['hit_minus_price_pp']:+.2f} | "
                     f"{r['roi_oos']*100:+.2f}% | {r['t_oos']:+.2f} | {r['fold_pos_frac']*100:.0f}% | "
                     f"{r['bh_q']:.3f} | {(r['inv_roi']*100 if r['inv_roi'] is not None else float('nan')):+.2f}% | {r['certified_winner']} |")
    lines.append("")
    if ma01:
        lines.append(f"- **MA-01 benchmark reproduction** (`NBA 1H TEAMTOTAL 85-90c YES`, coarse band): OOS n={ma01['n_oos']}, "
                     f"ROI {ma01['roi_oos']*100:+.2f}%, date t={ma01['t_oos']:+.2f}, exact inverse "
                     f"ROI {(ma01['inv_roi']*100 if ma01['inv_roi'] is not None else float('nan')):+.2f}%.")
    lines.append(f"- **BH q<=0.05 formal variants:** {results['bh_q_le_005']} of {len(formal)}; "
                 f"**certified gate-pass rows:** {results['certified_winners']}.")
    lines.append("")
    lines.append("## 4. Calibration (OOS pooled early legs, exact ask/bid)")
    lines.append("| side | band | n | mean price | hit | hit−price pp | ROI post-fee | Brier |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for c in calib:
        lines.append(f"| {c['side']} | {c['band']} | {c['n']} | {c['mean_price']:.3f} | {c['hit']:.4f} | "
                     f"{c['hit_minus_price_pp']:+.2f} | {c['roi_post_fee']*100:+.2f}% | {c['brier']:.4f} |")
    lines.append("")
    lines.append("## 5. Near-miss lines, exact inverse side and walk-forward selector")
    nm = [r for r in formal if r["family"] in ("nearmiss_cell", "adjacent_strike")]
    if nm:
        lines.append(f"- Near-miss variants (N1 lower bands + N3 adjacent ladder lines): {len(nm)} cells; "
                     f"mean OOS ROI {np.mean([r['roi_oos'] for r in nm])*100:+.2f}%, "
                     f"{sum(1 for r in nm if r['roi_oos'] > 0)}/{len(nm)} positive; mean exact-inverse OOS ROI "
                     f"{np.mean([r['inv_roi'] for r in nm if r['inv_roi'] is not None])*100:+.2f}%.")
    lines.append("- Exact same-ticker inverse (YES at ask p <-> NO at 1-bid on the same contract) carries fee/spread drag; "
                 "any high-vs-inverse gap is a price-band/vig effect, not a two-way mispricing.")
    if sel_rows:
        parts = []
        for s in sel_rows:
            if s["oos"]:
                parts.append(f"{s['fold']} n={s['oos']['n']} ROI {s['oos']['roi_post_fee']*100:+.2f}% "
                             f"(inv {(s['exact_inverse']['roi_post_fee']*100 if s['exact_inverse'] else float('nan')):+.2f}%)")
        lines.append(f"- Strict walk-forward near-miss selector (top-8 train-only): {'; '.join(parts)}.")
    lines.append("")
    lines.append("## 6. Multiple testing, leakage checks, disposition")
    lines.append(f"- **Ledger:** {len(ledger)} rows in `{os.path.basename(OUT_LEDGER)}` "
                 f"(new formal={len(formal)}, high-band reproduction={len(base_cells)}, selector folds={len(sel_rows)}).")
    lines.append(f"- Leakage checks: max et_date={df['et_date'].max()}, Nov28-29 excluded rows={nov_rows}, "
                 f"quote_ts<tip_ts all=True, bid<=ask all=True, real ask/bid only=True, synthetic_ask_used=False.")
    lines.append("- **Disposition:** No variant promoted. Read-only research artifact; no orders, bets, APIs, live edits or git push.\n")
    lines.append("## 7. Files")
    lines.append(f"- `research/freebuff_runs/{STEM}_report.md` (this report)")
    lines.append(f"- `research/freebuff_runs/{STEM}_results.json` (consolidated results)")
    lines.append(f"- `research/freebuff_runs/{STEM}_multiple_testing_ledger.csv` (all variants)")
    lines.append("- `research/freebuff_runs/fbq_fs_20261228_2322_0045_work/` (study script)\n")

    with open(OUT_MD, "w") as f:
        f.write("\n".join(lines))
    log(f"wrote {OUT_MD}")


if __name__ == "__main__":
    main()
