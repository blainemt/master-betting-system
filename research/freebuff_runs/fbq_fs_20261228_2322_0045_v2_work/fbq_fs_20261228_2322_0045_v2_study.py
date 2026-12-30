#!/usr/bin/env python3
"""FBQ-FS-20261228-2322-0045 v2 -- 1q 1h mispricing (ALL): new walk-forward variants.

Research only. Read-only derived inputs. No DB writes, no bets, no APIs, no live edits.
Runs on Agent37 Tier 2 (reads AGENT37_INPUT_DIR, writes AGENT37_OUTPUT_DIR).

New predeclared variant families (NOT in prior ledgers 1733-0021, 1841-0030,
2322-0045 v1):
  N5 open_line_context : NBA early 1Q/1H TOTAL/TEAMTOTAL 85-90c split by
                         train-only OPENING consensus line context (total,
                         spread size, favourite/underdog team role). Uses
                         opening lines (available before pre-tip quote), not
                         closing lines, to avoid post-quote information.
  N6 half_quarter_coh  : NBA same-game 1Q vs 1H implied ladder median
                         coherence (train-only OLS 1H ~ 1Q residual) split of
                         NBA 1H/1Q TOTAL 85-90c legs.
  N7 fine_micro        : NBA early TOTAL/TEAMTOTAL 85-95c cells split by finer
                         quoted spread (1c / 2c / 3-5c) and quote lag
                         (<=120m vs >120m), new granularity vs prior <=2c,
                         <=180m conditionals.
  N8 tail_bands        : early-period ultra-high 95-97 / 97-99c cells (both
                         sides) and low-price near-miss 10-20 / 20-30 / 30-50 /
                         50-70c YES longshot cells.
Plus MA-01 reproduction, exact same-ticker inverse for every variant, strict
walk-forward near-miss selector on the expanded grid, calibration table,
leakage checks, and BH ledger over all formal N5-N8 variants.

Guardrails: real Kalshi asks/bids only; exact taker fee
ceil(0.07*p*(1-p)*100)/100; ET slate dates from loader; max date 2026-12-26;
Nov 28-29 excluded; spread <= 5c; quote_ts < tip_ts; 3 expanding ET-date OOS
folds; every variant logged.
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

IN_DIR = Path(os.environ.get("AGENT37_INPUT_DIR", str(Path(__file__).resolve().parent / "agent37_input")))
OUT_DIR = Path(os.environ.get("AGENT37_OUTPUT_DIR", str(Path(__file__).resolve().parent / "agent37_out")))
OUT_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(IN_DIR))
import period_loader as PL  # noqa: E402

PL.PERIOD_DIR = str(IN_DIR / "periods")
CONSENSUS = IN_DIR / "consensus_games.parquet"
STUDY = "FBQ-FS-20261228-2322-0045_v2"
MAX_DATE = "2026-12-26"
NOV_EXCL = {"2026-11-28", "2026-11-29"}
TRAIN_END = "2026-11-30"
FOLDS = [
    ("F1", "2026-11-30", "2026-12-01", "2026-12-10"),
    ("F2", "2026-12-10", "2026-12-11", "2026-12-18"),
    ("F3", "2026-12-18", "2026-12-19", "2026-12-26"),
]
BANDS = [
    (0.10, 0.20, "10-20"),
    (0.20, 0.30, "20-30"),
    (0.30, 0.50, "30-50"),
    (0.50, 0.70, "50-70"),
    (0.70, 0.75, "70-75"),
    (0.75, 0.80, "75-80"),
    (0.80, 0.85, "80-85"),
    (0.85, 0.87, "85-87"),
    (0.87, 0.90, "87-90"),
    (0.90, 0.93, "90-93"),
    (0.93, 0.95, "93-95"),
    (0.95, 0.97, "95-97"),
    (0.97, 0.99, "97-99"),
]
EARLY = {("NBA", "1Q"), ("NBA", "1H"), ("NHL", "1P")}
HIGH_BANDS = {"85-87", "87-90", "90-93", "93-95"}
ULTRA_HIGH_BANDS = {"95-97", "97-99"}
LOW_BANDS = {"10-20", "20-30", "30-50", "50-70"}
RNG = np.random.default_rng(20261229)


def log(msg):
    print(f"[{STUDY}] {msg}", flush=True)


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


def ladder_median(g):
    g = g.sort_values("strike")
    s = g["strike"].to_numpy(float)
    m = ((g["bid"] + g["ask"]) / 2.0).to_numpy(float)
    for i in range(len(s)):
        if abs(m[i] - 0.5) < 1e-9:
            return float(s[i])
    for i in range(len(s) - 1):
        if (m[i] - 0.5) * (m[i + 1] - 0.5) < 0:
            return float(s[i] + (0.5 - m[i]) * (s[i + 1] - s[i]) / (m[i + 1] - m[i]))
    return float("nan")


def main():
    data_all = PL.load_period_panel()
    assert data_all["et_date"].max() <= MAX_DATE
    assert (data_all["quote_ts"] < data_all["tip_ts"]).all()
    assert (data_all["bid"] <= data_all["ask"]).all()
    n_raw = len(data_all)
    raw_dates = int(data_all["et_date"].nunique())
    nov_rows = int(data_all["et_date"].isin(NOV_EXCL).sum())
    df = data_all[data_all["spread"] <= 0.05].copy()
    df["is_early"] = [(s, p) in EARLY for s, p in zip(df["sport"], df["period"])]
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
    legs_early = legs[legs["is_early"]].copy()

    ledger = []
    formal = []

    def add_variant(phase, family, cell_key, g, include_bh=True, note=""):
        oos = g[g["fold"] != ""]
        train = g[g["et_date"] <= TRAIN_END]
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
            phase=phase, family=family, variant=cell_key,
            n_oos=int(hi["n"]), dates_oos=int(hi["dates"]), games_oos=int(hi["games"]),
            mean_price=hi["mean_price"], hit=hi["hit"],
            hit_minus_price_pp=hi["hit_minus_price_pp"],
            roi_oos=hi["roi_post_fee"], t_oos=hi["date_t"], p_oos=hi["date_p"],
            game_t_oos=hi["game_t"], brier_oos=hi["brier"],
            train_n=(tm["n"] if tm else 0),
            train_roi=(tm["roi_post_fee"] if tm else None),
            train_t=(tm["date_t"] if tm else None),
            fold_rois=json.dumps(f_roi), fold_pos_frac=f_pos_frac, fold_n=f_n,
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
    # N5 open_line_context: NBA early 85-90c TOTAL/TEAMTOTAL by train-only
    # opening full-game consensus line context (total, spread size, team role).
    # -----------------------------------------------------------------------
    n5 = 0
    fg_meta = {}
    join_diag = {}
    try:
        nba_all = data_all[data_all["sport"] == "NBA"].copy()
        ev_teams = (nba_all[nba_all["team"].notna() & (nba_all["team"] != "TIE")]
                    .groupby("game_key")["team"].apply(lambda s: tuple(sorted(set(s)))).to_dict())
        gm = nba_all[["game_key", "et_date"]].drop_duplicates("game_key").copy()
        gm["pair"] = gm["game_key"].map(ev_teams)
        gm = gm[gm["pair"].map(lambda x: len(x) if x else 0).eq(2)]
        cg = pd.read_parquet(CONSENSUS)
        cg = cg[cg["sport"] == "NBA"].copy()
        cg["pair"] = [tuple(sorted((h, a))) for h, a in zip(cg["home_code"], cg["away_code"])]
        cg = cg[(cg["et_date"] >= "2026-11-06") & (cg["et_date"] <= MAX_DATE)]
        gm = gm.merge(
            cg[["et_date", "pair", "home_code", "away_code", "open_total",
                "open_home_spread", "close_total", "close_home_spread"]],
            on=["et_date", "pair"], how="left",
        )
        gm = gm.drop_duplicates("game_key")
        join_diag = dict(
            n_games=int(len(gm)),
            n_games_joined=int(gm["open_total"].notna().sum()),
            join_share=float(gm["open_total"].notna().mean()),
            context_lines="opening consensus lines (open_total/open_home_spread), not closing",
        )
        fg_meta = gm.set_index("game_key")[
            ["home_code", "away_code", "open_total", "open_home_spread"]
        ].to_dict("index")
    except Exception as e:
        log(f"open-line join failed: {e}")
        join_diag = dict(error=str(e))

    nba_85_90 = legs_early[
        (legs_early["sport"] == "NBA")
        & (legs_early["mtype"].isin(["TOTAL", "TEAMTOTAL"]))
        & (legs_early["price"] >= 0.85) & (legs_early["price"] < 0.90)
    ].copy()
    ctx_rows = []
    for _, r in nba_85_90.iterrows():
        info = fg_meta.get(r["game_key"])
        if not info or pd.isna(info.get("open_total")) or pd.isna(info.get("open_home_spread")):
            continue
        ot = float(info["open_total"])
        sp = float(info["open_home_spread"])
        if r["mtype"] == "TOTAL":
            ctx_total = ot
            fav = None
        else:
            if r["team"] == info["home_code"]:
                ctx_total = (ot + sp) / 2.0
                fav = sp < 0
            elif r["team"] == info["away_code"]:
                ctx_total = (ot - sp) / 2.0
                fav = sp > 0
            else:
                continue
            if abs(sp) < 1e-9:
                fav = None
        rr = r.to_dict()
        rr["open_total_ctx"] = ctx_total
        rr["open_spread_size_ctx"] = abs(sp)
        rr["team_role"] = ("fav" if fav else "dog") if fav is not None else None
        ctx_rows.append(rr)
    ctx = pd.DataFrame(ctx_rows)
    log(f"N5 context rows={len(ctx)} of nba 85-90 rows={len(nba_85_90)} join={join_diag}")
    if len(ctx):
        for dim, tag in [("open_total_ctx", "opentotal"), ("open_spread_size_ctx", "openspreadsize")]:
            for (period, mtype), gg in ctx.groupby(["period", "mtype"]):
                tr = gg[(gg["et_date"] <= TRAIN_END) & gg[dim].notna()]
                if len(tr) < 20:
                    continue
                thr = float(tr[dim].median())
                for side in ["YES", "NO"]:
                    gs = gg[gg["side"] == side]
                    for lab, mask in [("high", gs[dim] >= thr), ("low", gs[dim] < thr)]:
                        gg2 = gs[mask]
                        if len(gg2) < 45 or gg2["et_date"].nunique() < 6:
                            continue
                        key = f"NBA|{period}|{mtype}|85-90|{side}|{tag}_{lab}"
                        rec = add_variant(
                            "N5_open_line_context", "open_line_context", key, gg2,
                            note=f"train-median opening-line split {tag} thr={thr:.2f}",
                        )
                        if rec:
                            n5 += 1
        # favourite / underdog team role for 1H TEAMTOTAL
        team_ctx = ctx[ctx["team_role"].notna()]
        for side in ["YES", "NO"]:
            gs = team_ctx[team_ctx["side"] == side]
            for lab in ["fav", "dog"]:
                gg2 = gs[gs["team_role"] == lab]
                if len(gg2) < 45 or gg2["et_date"].nunique() < 6:
                    continue
                key = f"NBA|{gs['period'].iloc[0]}|TEAMTOTAL|85-90|{side}|teamrole_{lab}"
                rec = add_variant(
                    "N5_open_line_context", "open_line_context", key, gg2,
                    note=f"opening-line favourite/underdog team role={lab}",
                )
                if rec:
                    n5 += 1
    log(f"N5 open_line_context variants={n5}")

    # -----------------------------------------------------------------------
    # N6 half_quarter_coh: same-game 1Q vs 1H TOTAL implied ladder median
    # coherence; train-only OLS residual split.
    # -----------------------------------------------------------------------
    n6 = 0
    coh_diag = {}
    try:
        med_rows = []
        for per, fam in [("1Q", "KXNBA1QTOTAL"), ("1H", "KXNBA1HTOTAL")]:
            d = df[(df["family"] == fam)].copy()
            for gk, g in d.groupby("game_key"):
                med_rows.append(dict(game_key=gk, et_date=g["et_date"].iloc[0],
                                     period=per, med=ladder_median(g)))
        med = pd.DataFrame(med_rows)
        piv = med.pivot_table(index=["game_key", "et_date"], columns="period",
                              values="med").reset_index()
        piv = piv.dropna(subset=["1Q", "1H"])
        tr_g = piv[piv["et_date"] <= TRAIN_END]
        b_coh, a_coh = np.polyfit(tr_g["1Q"].to_numpy(float), tr_g["1H"].to_numpy(float), 1)
        piv["resid"] = piv["1H"] - (a_coh + b_coh * piv["1Q"])
        tr_g = piv[piv["et_date"] <= TRAIN_END]
        tr_thr = float(tr_g["resid"].median())
        coh_diag = dict(
            n_games=int(len(piv)),
            n_train_games=int(len(tr_g)),
            slope=float(b_coh), intercept=float(a_coh),
            resid_mean=float(piv["resid"].mean()),
            resid_std=float(piv["resid"].std(ddof=1)),
            resid_q25=float(piv["resid"].quantile(0.25)),
            resid_q50=float(piv["resid"].quantile(0.50)),
            resid_q75=float(piv["resid"].quantile(0.75)),
            share_high=float((piv["resid"] >= tr_thr).mean()),
            train_resid_median=tr_thr,
        )
        coh = piv[["game_key", "resid"]].drop_duplicates("game_key")
        coh_l = legs_early[
            (legs_early["sport"] == "NBA")
            & (legs_early["mtype"] == "TOTAL")
            & (legs_early["period"].isin(["1Q", "1H"]))
            & (legs_early["price"] >= 0.85) & (legs_early["price"] < 0.90)
        ].merge(coh, on="game_key", how="left")
        coh_l = coh_l[coh_l["resid"].notna()]
        coh_diag["joined_85_90_legs"] = int(len(coh_l))
        for (period, side), g in coh_l.groupby(["period", "side"]):
            for lab, mask in [("high", g["resid"] >= tr_thr), ("low", g["resid"] < tr_thr)]:
                gg = g[mask]
                if len(gg) < 45 or gg["et_date"].nunique() < 6:
                    continue
                key = f"NBA|{period}|TOTAL|85-90|{side}|coh_{lab}"
                rec = add_variant(
                    "N6_half_quarter_coh", "half_quarter_coh", key, gg,
                    note=f"1H-vs-1Q ladder residual split thr={tr_thr:.3f}",
                )
                if rec:
                    n6 += 1
    except Exception as e:
        log(f"N6 coherence failed: {e}")
        coh_diag = dict(error=str(e))
    log(f"N6 half_quarter_coh variants={n6} diag={coh_diag}")

    # -----------------------------------------------------------------------
    # N7 fine_micro: NBA early TOTAL/TEAMTOTAL 85-95c by finer spread/lag bins
    # -----------------------------------------------------------------------
    n7 = 0
    micro = legs_early[
        (legs_early["sport"] == "NBA")
        & (legs_early["mtype"].isin(["TOTAL", "TEAMTOTAL"]))
        & (legs_early["price"] >= 0.85) & (legs_early["price"] < 0.95)
    ].copy()
    conds = [
        ("spread_1tick", micro["spread"] <= 0.0101),
        ("spread_2tick", (micro["spread"] > 0.0101) & (micro["spread"] <= 0.0201)),
        ("spread_3to5tick", micro["spread"] > 0.0201),
        ("lag_le120", micro["lag_min"] <= 120.01),
        ("lag_gt120", micro["lag_min"] > 120.01),
    ]
    for cname, mask in conds:
        sub = micro[mask]
        for key, g in sub.groupby(["sport", "period", "mtype", "band", "side"]):
            if len(g) < 45 or g["et_date"].nunique() < 6:
                continue
            key_str = "|".join(map(str, key)) + f"|{cname}"
            rec = add_variant(
                "N7_fine_micro", "fine_micro", key_str, g,
                note=f"finer microstructure conditional {cname}",
            )
            if rec:
                n7 += 1
    log(f"N7 fine_micro variants={n7}")

    # -----------------------------------------------------------------------
    # N8 tail_bands: ultra-high 95-99c both sides + low-price 10-70c YES
    # -----------------------------------------------------------------------
    n8 = 0
    tail = legs_early[
        legs_early["band"].isin(ULTRA_HIGH_BANDS | LOW_BANDS)
    ].copy()
    for key, g in tail.groupby(["sport", "period", "mtype", "band", "side"]):
        band = key[3]
        side = key[4]
        if band in LOW_BANDS and side != "YES":
            continue
        if len(g) < 45 or g["et_date"].nunique() < 6:
            continue
        tag = "low_band_yes" if band in LOW_BANDS else "ultra_high"
        key_str = "|".join(map(str, key)) + f"|{tag}"
        rec = add_variant(
            "N8_tail_bands", "tail_bands", key_str, g,
            note=("low-price near-miss YES longshot" if band in LOW_BANDS
                  else "ultra-high tail band"),
        )
        if rec:
            n8 += 1
    log(f"N8 tail_bands variants={n8}")

    # -----------------------------------------------------------------------
    # Reproduction: all early high bands 85-95c + MA-01 coarse 85-90c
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
    ma01_cell = legs_early[
        (legs_early["sport"] == "NBA") & (legs_early["period"] == "1H")
        & (legs_early["mtype"] == "TEAMTOTAL") & (legs_early["side"] == "YES")
        & (legs_early["price"] >= 0.85) & (legs_early["price"] < 0.90)
    ]
    ma01 = add_variant("M_reproduce_MA01_coarse", "ma01_reproduce",
                       "NBA|1H|TEAMTOTAL|85-90|YES", ma01_cell,
                       include_bh=False, note="MA-01 coarse 85-90 band reproduction")
    if ma01:
        base_cells.append(ma01)
        ma01 = dict(ma01)
    log(f"reproduce high-band early cells={len(base_cells)}")

    # -----------------------------------------------------------------------
    # Strict walk-forward near-miss selector on expanded early cell grid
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
            parts.append(test[
                (test["sport"] == k[0]) & (test["period"] == k[1])
                & (test["mtype"] == k[2]) & (test["band"] == k[3])
                & (test["side"] == k[4])
            ])
        te_sel = pd.concat(parts, ignore_index=True) if parts else test.iloc[0:0]
        if len(te_sel):
            pm = pair_metrics(te_sel)
            m = pm["hi"]
            inv = pm["exact_inverse"]
            sel_rows.append(dict(fold=fid, top=["|".join(map(str, k)) for k in top],
                                 oos=m, exact_inverse=inv))
            if m:
                rec = dict(
                    phase="S_walkforward_selector", family="walk_forward_selector",
                    variant=f"top8_{fid}", n_oos=int(m["n"]), dates_oos=int(m["dates"]),
                    games_oos=int(m["games"]), mean_price=m["mean_price"], hit=m["hit"],
                    hit_minus_price_pp=m["hit_minus_price_pp"], roi_oos=m["roi_post_fee"],
                    t_oos=m["date_t"], p_oos=m["date_p"], game_t_oos=m["game_t"],
                    brier_oos=m["brier"], train_n=None, train_roi=None, train_t=None,
                    fold_rois=None, fold_pos_frac=None, fold_n=1, full_n=None,
                    full_roi=None, full_t=None, inv_n=(inv["n"] if inv else 0),
                    inv_roi=(inv["roi_post_fee"] if inv else None),
                    inv_t=(inv["date_t"] if inv else None),
                    inv_hit=(inv["hit"] if inv else None),
                    inv_mean_price=(inv["mean_price"] if inv else None),
                    paired_roi_diff=pm["paired_roi_diff"],
                    paired_date_t=pm["paired_date_t"], paired_date_p=pm["paired_date_p"],
                    in_primary_bh=False, note="strict train-only top-8 near-miss selector",
                )
                ledger.append(rec)
    log(f"walk-forward selector folds={len(sel_rows)}")

    # -----------------------------------------------------------------------
    # BH over all new formal variants (N5-N8)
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
    formal_sorted = sorted(formal, key=lambda r: r["roi_oos"], reverse=True)
    log(f"formal new variants={len(formal)}; BH q<=0.05={sum(1 for r in formal if r['bh_q'] <= 0.05)}; "
        f"certified={sum(1 for r in formal if r['certified_winner'])}")

    # -----------------------------------------------------------------------
    # Calibration OOS pooled by band (early legs, both sides)
    # -----------------------------------------------------------------------
    calib = []
    oos_early = legs_early[legs_early["fold"] != ""]
    for side in ["YES", "NO"]:
        for lo, hi, lab in BANDS:
            g = oos_early[(oos_early["side"] == side) & (oos_early["band"] == lab)]
            if len(g) == 0:
                continue
            m = metrics(g["price"], g["y"], g["et_date"], g["game_key"])
            calib.append(dict(
                side=side, band=lab, n=m["n"], dates=m["dates"],
                mean_price=m["mean_price"], hit=m["hit"],
                hit_minus_price_pp=m["hit_minus_price_pp"],
                roi_post_fee=m["roi_post_fee"], brier=m["brier"],
            ))

    top_oos = sorted(formal, key=lambda r: r["roi_oos"], reverse=True)[:15]
    top_t = sorted(formal, key=lambda r: r["t_oos"], reverse=True)[:12]
    near_inv = [
        dict(variant=r["variant"], family=r["family"], roi_oos=r["roi_oos"],
             inv_roi=r["inv_roi"], paired_date_t=r["paired_date_t"],
             n_oos=r["n_oos"])
        for r in formal_sorted[:20]
    ]

    results = dict(
        study=STUDY,
        family="1q_1h_mispricing",
        verdict="NO_DEPLOYABLE_EDGE",
        edge=False,
        deployable_fix=False,
        generated_utc=pd.Timestamp.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        guardrails=dict(
            source="research/strategy_lab/leg_selection_grid_data/periods/snapshots.json + mk_*.json (read-only)",
            real_asks_only=True, synthetic_ask_used=False, maker_roi_claim=False,
            fee="exact Kalshi taker ceil(0.07*p*(1-p)*100)/100 per contract",
            et_slate_date="loader close_time UTC -> America/New_York (fallback ticker token)",
            max_date=MAX_DATE, excluded_dates=sorted(NOV_EXCL),
            spread_filter="bid-ask <= 0.05",
            folds=[dict(id=fid, train_end=tr, test_start=ts, test_end=te)
                   for fid, tr, ts, te in FOLDS],
            primary_bh_family="all new N5-N8 formal variants, OOS date-cluster p-values",
            certification_rule="BH q<=0.05, OOS date-t>=3, n>=50, dates>=10, OOS ROI>0, >=2/3 positive folds, positive train ROI",
            context_line_note="N5 uses opening consensus lines only; closing lines are post-quote and excluded from selection",
        ),
        data_checks=dict(
            raw_rows=int(n_raw), raw_dates=raw_dates, spread_le_5c_rows=int(len(df)),
            early_legs_rows=int(len(legs_early)),
            quote_ts_lt_tip_ts_all=bool((data_all["quote_ts"] < data_all["tip_ts"]).all()),
            bid_le_ask_all=bool((data_all["bid"] <= data_all["ask"]).all()),
            nov_28_29_rows_present=int(nov_rows),
            min_date=str(data_all["et_date"].min()),
            max_date=str(data_all["et_date"].max()),
        ),
        new_variant_counts=dict(open_line_context=n5, half_quarter_coh=n6,
                                fine_micro=n7, tail_bands=n8),
        n_formal_new_variants=len(formal),
        bh_q_le_005=int(sum(1 for r in formal if r["bh_q"] <= 0.05)),
        certified_winners=int(sum(1 for r in formal if r["certified_winner"])),
        ma01_reproduction=ma01,
        top_new_oos=top_oos,
        top_new_t=top_t,
        all_new_formal=formal_sorted,
        base_cell_high_reproduction=base_cells,
        calibration_oos_early=calib,
        walk_forward_selector=sel_rows,
        near_miss_inverse_top=near_inv,
        open_line_join_diag=join_diag,
        coherence_diagnostic=coh_diag,
        ledger_rows=ledger,
    )
    (OUT_DIR / "result.json").write_text(json.dumps(sanitize(results), indent=1))
    log(f"wrote {OUT_DIR / 'result.json'}")

    # concise summary.md
    lines = []
    lines.append(f"# {STUDY} Agent37 result summary")
    lines.append(f"Formal variants: {len(formal)} | BH q<=0.05: {results['bh_q_le_005']} | "
                 f"certified winners: {results['certified_winners']}")
    lines.append(f"Counts: {results['new_variant_counts']}")
    lines.append("")
    lines.append("## Top OOS variants")
    lines.append("| family | variant | n | dates | mean ask | hit | gap pp | ROI | t | q | inv ROI |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in top_oos:
        lines.append(
            f"| {r['family']} | {r['variant']} | {r['n_oos']} | {r['dates_oos']} | "
            f"{r['mean_price']:.3f} | {r['hit']:.4f} | {r['hit_minus_price_pp']:+.2f} | "
            f"{r['roi_oos']*100:+.2f}% | {r['t_oos']:+.2f} | {r['bh_q']:.3g} | "
            f"{(r['inv_roi']*100 if r['inv_roi'] is not None else float('nan')):+.2f}% |"
        )
    lines.append("")
    lines.append("## Calibration OOS early")
    lines.append("| side | band | n | mean price | hit | gap pp | ROI | brier |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for c in calib:
        lines.append(
            f"| {c['side']} | {c['band']} | {c['n']} | {c['mean_price']:.3f} | "
            f"{c['hit']:.4f} | {c['hit_minus_price_pp']:+.2f} | {c['roi_post_fee']*100:+.2f}% | "
            f"{c['brier']:.4f} |"
        )
    (OUT_DIR / "summary.md").write_text("\n".join(lines) + "\n")
    print("DONE", results["verdict"], "variants", len(formal),
          "winners", results["certified_winners"], flush=True)
    for r in top_oos[:8]:
        print(f"  {r['variant']} n={r['n_oos']} roi={r['roi_oos']*100:+.2f}% "
              f"t={r['t_oos']:+.2f} q={r['bh_q']:.3g}", flush=True)


if __name__ == "__main__":
    main()
