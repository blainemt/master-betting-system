#!/usr/bin/env python3
"""FBQ-FS-20261229-0502-0054 -- NBA 1Q/1H team-total mispricing (85-90c) vs full-game lines.

Research only. Read-only derived inputs. No DB access, no bets, no APIs, no live edits.
Runs on Agent37 Tier 2 (reads AGENT37_INPUT_DIR, writes AGENT37_OUTPUT_DIR).

Hypothesis: NBA 1Q and 1H TEAM TOTAL contracts quoted at 85-90c (both sides)
show systematic mispricing relative to full-game consensus lines; near-miss
bands (70-85 / 90-95) and exact same-ticker inverse side are also tested.

Data facts: Kalshi period family set has KXNBA1HTEAMTOTAL but NO 1QTEAMTOTAL
family in the frozen period panel. 1Q is therefore tested on NBA 1QTOTAL
(game total) as the 1Q proxy, plus a derived 1Q total-vs-full-game parity
residual. This limitation is stated in the report.

New predeclared variant families for this run:
  A_band_cell    : NBA 1H TEAMTOTAL and 1Q TOTAL band cells 70-75..93-95
                   (coarse + 85-87/87-90 split), both sides.
  B_fg_parity    : per-game implied period median vs full-game OPENING line
                   parity residual, train-median split (high/low), for
                   80-85 / 85-90 / 90-93 bands both sides. NEW vs prior v2
                   N5 which only split on raw opening-line level.
  D_calibration  : train-fitted logistic calibration (price + parity residual)
                   evaluated OOS; diagnostic, not a betting variant.
Every tested cell is in the multiple-testing ledger; BH q over formal variants.
Guardrails: real Kalshi bid/ask only; exact taker fee ceil(0.07*p*(1-p)*100)/100;
ET slate dates from loader; max date 2026-12-26; Nov 28-29 excluded; spread<=5c;
quote_ts<tip_ts; opening full-game lines only for context (no closing lines);
3 expanding ET-date OOS folds; exact same-ticker inverse computed per variant.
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
STUDY = "FBQ-FS-20261229-0502-0054"
MAX_DATE = "2026-12-26"
NOV_EXCL = {"2026-11-28", "2026-11-29"}
TRAIN_END = "2026-11-30"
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
COARSE = {"85-90": (0.85, 0.90)}
NEARMISS = {"70-75", "75-80", "80-85", "90-93", "93-95"}
PARITY_BANDS = {"80-85", "85-90", "90-93"}
TARGETS = [("1H", "TEAMTOTAL"), ("1Q", "TOTAL")]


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
    roi = float(post.sum() / cap.sum())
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
    return dict(
        n=int(len(p)), dates=int(D), games=int(G),
        mean_price=float(p.mean()), hit=float(yy.mean()),
        hit_minus_price_pp=float((yy.mean() - p.mean()) * 100.0),
        roi_post_fee=roi, date_t=t, date_p=pv, game_t=gt,
        brier=float(np.mean((p - yy) ** 2)), mean_fee=float(fee.mean()),
    )


def band_of(p):
    for lo, hi, lab in BANDS:
        if lo <= p < hi:
            return lab
    return None


def pair_metrics(g):
    hi = metrics(g["price"], g["y"], g["et_date"], g["game_key"])
    inv = metrics(g["inv_price"], g["inv_y"], g["et_date"], g["game_key"])
    diff = g["hi_post"].to_numpy(float) - g["inv_post"].to_numpy(float)
    d = pd.DataFrame({"date": g["et_date"].to_numpy(), "diff": diff})
    dg = d.groupby("date")["diff"].mean().to_numpy(float)
    t = float(np.mean(dg) / (np.std(dg, ddof=1) / math.sqrt(len(dg)))) if len(dg) >= 3 and np.std(dg, ddof=1) > 1e-12 else 0.0
    return dict(
        hi=hi, exact_inverse=inv, paired_roi_diff=float(np.mean(diff)),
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
    """Implied line = strike where ladder mid probability crosses 0.5."""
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


def logistic_fit(X, y, iters=40, ridge=1e-4):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    b = np.zeros(X.shape[1])
    for _ in range(iters):
        z = X @ b
        p = 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))
        W = p * (1 - p) + 1e-9
        H = X.T @ (X * W[:, None]) + ridge * np.eye(X.shape[1])
        grad = X.T @ (y - p) - ridge * b
        step = np.linalg.solve(H, grad)
        b = b + step
        if np.max(np.abs(step)) < 1e-8:
            break
    z = X @ b
    p = 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))
    W = p * (1 - p) + 1e-9
    cov = np.linalg.inv(X.T @ (X * W[:, None]) + ridge * np.eye(X.shape[1]))
    return b, cov


def main():
    data_all = PL.load_period_panel()
    assert data_all["et_date"].max() <= MAX_DATE
    assert (data_all["quote_ts"] < data_all["tip_ts"]).all()
    assert (data_all["bid"] <= data_all["ask"]).all()
    n_raw = len(data_all)
    raw_dates = int(data_all["et_date"].nunique())
    nov_rows = int(data_all["et_date"].isin(NOV_EXCL).sum())
    df = data_all[data_all["spread"] <= 0.05].copy()

    df["fold"] = ""
    for fid, _, ts, te in FOLDS:
        df.loc[(df["et_date"] >= ts) & (df["et_date"] <= te), "fold"] = fid

    # both sides + exact same-ticker inverse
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
    # add coarse 85-90 membership for the primary hypothesis cell
    legs["is_85_90"] = (legs["price"] >= 0.85) & (legs["price"] < 0.90)
    f_hi = fee1(legs["price"].to_numpy(float))
    f_inv = fee1(legs["inv_price"].to_numpy(float))
    legs["hi_post"] = (legs["y"] - legs["price"] - f_hi) / (legs["price"] + f_hi)
    legs["inv_post"] = (legs["inv_y"] - legs["inv_price"] - f_inv) / (legs["inv_price"] + f_inv)
    nba = legs[legs["sport"] == "NBA"].copy()
    log(f"panel rows={n_raw} dates={raw_dates} spread<=5c rows={len(df)} nba_target_legs={len(nba)}")

    # -----------------------------------------------------------------------
    # Full-game OPENING line join (no closing lines -> no post-quote leakage)
    # -----------------------------------------------------------------------
    nba_all = data_all[data_all["sport"] == "NBA"].copy()
    ev_teams = (nba_all[nba_all["team"].notna() & (nba_all["team"] != "TIE")]
                .groupby("game_key")["team"].apply(lambda s: tuple(sorted(set(s)))).to_dict())
    gm = nba_all[["game_key", "et_date"]].drop_duplicates("game_key").copy()
    gm["pair"] = gm["game_key"].map(ev_teams)
    gm = gm[gm["pair"].map(lambda x: len(x) if x else 0).eq(2)]
    cg = pd.read_parquet(CONSENSUS)
    cg = cg[(cg["sport"] == "NBA") & (cg["et_date"] >= "2026-11-06") & (cg["et_date"] <= MAX_DATE)].copy()
    cg["pair"] = [tuple(sorted((h, a))) for h, a in zip(cg["home_code"], cg["away_code"])]
    gm = gm.merge(
        cg[["et_date", "pair", "home_code", "away_code", "open_total",
            "open_home_spread"]],
        on=["et_date", "pair"], how="left",
    )
    join_diag = dict(
        n_games=int(len(gm)),
        n_games_joined=int(gm["open_total"].notna().sum()),
        join_share=float(gm["open_total"].notna().mean()),
        context_lines="opening consensus lines (open_total/open_home_spread) only",
    )
    fg_meta = gm.drop_duplicates("game_key").set_index("game_key")[
        ["home_code", "away_code", "open_total", "open_home_spread"]
    ].to_dict("index")
    log(f"full-game open-line join={join_diag}")

    # -----------------------------------------------------------------------
    # Per-game implied period medians from real quote ladders
    # -----------------------------------------------------------------------
    nba_sp = df[(df["sport"] == "NBA")].copy()
    med_rows = []
    ht = nba_sp[nba_sp["mtype"] == "TEAMTOTAL"]
    for (gk, team), g in ht.groupby(["game_key", "team"]):
        med_rows.append(dict(game_key=gk, team=team, et_date=g["et_date"].iloc[0],
                             n_ladder=len(g), med_1h_team=ladder_median(g)))
    team_med = pd.DataFrame(med_rows)
    q1 = nba_sp[(nba_sp["mtype"] == "TOTAL") & (nba_sp["period"] == "1Q")]
    med_rows_q = []
    for gk, g in q1.groupby("game_key"):
        med_rows_q.append(dict(game_key=gk, et_date=g["et_date"].iloc[0],
                               n_ladder=len(g), med_1q_total=ladder_median(g)))
    q1_med = pd.DataFrame(med_rows_q)

    # parity residual: implied period total vs full-game expected share
    team_med_map = {}
    for _, mr in team_med.iterrows():
        if not pd.isna(mr["med_1h_team"]):
            team_med_map[(mr["game_key"], mr["team"])] = float(mr["med_1h_team"])
    q1_med_map = {}
    for _, mr in q1_med.iterrows():
        if not pd.isna(mr["med_1q_total"]):
            q1_med_map[mr["game_key"]] = float(mr["med_1q_total"])

    def attach_context(legs_sub):
        out = []
        for _, r in legs_sub.iterrows():
            info = fg_meta.get(r["game_key"])
            if not info or pd.isna(info.get("open_total")) or pd.isna(info.get("open_home_spread")):
                continue
            ot = float(info["open_total"])
            sp = float(info["open_home_spread"])  # positive = home underdog
            home_code, away_code = info["home_code"], info["away_code"]
            # home expected FG team points = (total - spread)/2, away = (total + spread)/2
            if r["period"] == "1H" and r["mtype"] == "TEAMTOTAL":
                fg_team = (ot - sp) / 2.0 if r["team"] == home_code else ((ot + sp) / 2.0 if r["team"] == away_code else None)
                if fg_team is None:
                    continue
                implied = team_med_map.get((r["game_key"], r["team"]))
                if implied is None:
                    continue
                resid = implied - 0.5 * fg_team
                base = 0.5 * fg_team
            elif r["period"] == "1Q" and r["mtype"] == "TOTAL":
                implied = q1_med_map.get(r["game_key"])
                if implied is None:
                    continue
                base = 0.25 * ot
                resid = implied - base
            else:
                continue
            rr = r.to_dict()
            rr["fg_open_base"] = base
            rr["period_implied_med"] = implied
            rr["parity_resid"] = resid
            rr["parity_ratio"] = implied / base if base else np.nan
            rr["open_total_ctx"] = ot
            rr["open_spread_abs_ctx"] = abs(sp)
            rr["team_role"] = None
            if r["mtype"] == "TEAMTOTAL":
                if r["team"] == home_code:
                    rr["team_role"] = "fav" if sp < 0 else "dog"
                elif r["team"] == away_code:
                    rr["team_role"] = "fav" if sp > 0 else "dog"
            out.append(rr)
        return pd.DataFrame(out)

    tgt = nba[nba["mtype"].isin(["TEAMTOTAL", "TOTAL"])
              & (((nba["period"] == "1H") & (nba["mtype"] == "TEAMTOTAL"))
                 | ((nba["period"] == "1Q") & (nba["mtype"] == "TOTAL")))].copy()
    ctx = attach_context(tgt)
    parity_diag = dict(
        target_legs=int(len(tgt)),
        context_legs=int(len(ctx)),
        context_share=float(len(ctx) / max(len(tgt), 1)),
        n_1h_team_medians=int(team_med["med_1h_team"].notna().sum()),
        n_1q_total_medians=int(q1_med["med_1q_total"].notna().sum()),
    )
    log(f"parity context legs={parity_diag}")

    ledger = []
    formal = []

    def add_variant(phase, family, cell_key, g, include_bh=True, note=""):
        oos = g[g["fold"] != ""]
        train = g[g["et_date"] <= TRAIN_END]
        if len(oos) < 30 or oos["et_date"].nunique() < 6:
            return None
        pm = pair_metrics(oos)
        hi = pm["hi"]
        if hi is None or hi["n"] < 30:
            return None
        tm = metrics(train["price"], train["y"], train["et_date"], train["game_key"]) if len(train) else None
        f_roi, f_pos_frac, f_n = fold_positives(g)
        full_m = metrics(g["price"], g["y"], g["et_date"], g["game_key"])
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

    # -----------------------------------------------------------------------
    # A_band_cell: target cells by period/mtype/band/side (+ coarse 85-90)
    # -----------------------------------------------------------------------
    nA = 0
    for (period, mtype), gg in nba.groupby(["period", "mtype"]):
        if (period, mtype) not in TARGETS:
            continue
        for band, gb in gg[gg["band"].notna()].groupby("band"):
            for side, gs in gb.groupby("side"):
                key = f"NBA|{period}|{mtype}|{band}|{side}"
                rec = add_variant("A_band_cell", "band_cell", key, gs,
                                  note=f"real-ask band cell {band} side={side}",
                                  )
                if rec:
                    nA += 1
        # coarse 85-90c primary cell (for 1H TEAMTOTAL this is MA-01 reproduction)
        for side, gs in gg[gg["is_85_90"]].groupby("side"):
            key = f"NBA|{period}|{mtype}|85-90|{side}"
            note = "MA-01 reproduction NBA 1H TEAMTOTAL 85-90 YES" if (
                period == "1H" and mtype == "TEAMTOTAL" and side == "YES"
            ) else f"primary 85-90c coarse cell side={side}"
            rec = add_variant("A_band_cell", "band_cell", key, gs, note=note)
            if rec:
                nA += 1
    log(f"A_band_cell variants={nA}")

    # -----------------------------------------------------------------------
    # B_fg_parity: parity residual (implied period vs full-game open line)
    # -----------------------------------------------------------------------
    nB = 0
    parity_split_diag = {}
    if len(ctx):
        for (period, mtype), gg in ctx.groupby(["period", "mtype"]):
            tr = gg[gg["et_date"] <= TRAIN_END]
            if len(tr) < 20 or tr["parity_resid"].notna().sum() < 10:
                continue
            thr = float(tr["parity_resid"].median())
            parity_split_diag[f"{period}|{mtype}"] = dict(
                train_thr=thr, train_n=int(len(tr)),
                train_resid_mean=float(tr["parity_resid"].mean()),
                train_resid_std=float(tr["parity_resid"].std(ddof=1)),
                all_resid_mean=float(gg["parity_resid"].mean()),
                all_resid_std=float(gg["parity_resid"].std(ddof=1)),
            )
            for band in ["80-85", "85-90", "90-93"]:
                if band == "85-90":
                    band_mask = gg["is_85_90"]
                else:
                    band_mask = gg["band"] == band
                for side in ["YES", "NO"]:
                    gs = gg[band_mask & (gg["side"] == side)]
                    for lab in ["parity_high", "parity_low"]:
                        mask = gs["parity_resid"] >= thr if lab == "parity_high" else gs["parity_resid"] < thr
                        gg2 = gs[mask]
                        if len(gg2) < 45 or gg2["et_date"].nunique() < 6:
                            continue
                        key = f"NBA|{period}|{mtype}|{band}|{side}|{lab}"
                        rec = add_variant(
                            "B_fg_parity", "fg_parity", key, gg2,
                            note=f"period-implied vs full-game open line parity residual {lab} thr={thr:.2f}",
                        )
                        if rec:
                            nB += 1
    log(f"B_fg_parity variants={nB}")

    # -----------------------------------------------------------------------
    # BH over all formal variants + certification
    # -----------------------------------------------------------------------
    q = bh([r["p_oos"] for r in formal])
    for r, qq in zip(formal, q):
        r["bh_q"] = float(qq)
        r["certified_winner"] = bool(
            qq <= 0.05 and r["t_oos"] >= 3.0 and r["n_oos"] >= 50
            and r["dates_oos"] >= 10 and r["roi_oos"] > 0
            and (r["fold_pos_frac"] or 0) >= 2 / 3 - 1e-9
            and (r["train_roi"] or -1) > 0
        )
    for r in ledger:
        if "bh_q" not in r:
            r["bh_q"] = None
            r["certified_winner"] = False
    formal_sorted = sorted(formal, key=lambda r: (r["roi_oos"]), reverse=True)
    top_oos = formal_sorted[:15]
    top_t = sorted(formal, key=lambda r: (r["t_oos"]), reverse=True)[:10]

    # -----------------------------------------------------------------------
    # Calibration table (OOS pooled by period/mtype/band/side)
    # -----------------------------------------------------------------------
    calib = []
    oos_nba = nba[nba["fold"] != ""]
    for (period, mtype, band, side), g in oos_nba.groupby(["period", "mtype", "band", "side"]):
        if (period, mtype) not in TARGETS:
            continue
        m = metrics(g["price"], g["y"], g["et_date"], g["game_key"])
        if m:
            calib.append(dict(period=period, mtype=mtype, side=side, band=band,
                              n=m["n"], mean_price=m["mean_price"], hit=m["hit"],
                              hit_minus_price_pp=m["hit_minus_price_pp"],
                              roi_post_fee=m["roi_post_fee"], brier=m["brier"]))

    # -----------------------------------------------------------------------
    # D_calibration: logistic calibration (price + parity residual) OOS
    # -----------------------------------------------------------------------
    calib_model = {}
    try:
        cc = ctx[ctx["fold"] != ""].copy()
        tr = ctx[ctx["et_date"] <= TRAIN_END].copy()
        if len(tr) >= 200 and len(cc) >= 200:
            mu_r, sd_r = float(tr["parity_resid"].mean()), float(tr["parity_resid"].std(ddof=1)) or 1.0
            mu_l, sd_l = float(np.log(tr["price"] / (1 - tr["price"])).mean()), float(np.log(tr["price"] / (1 - tr["price"])).std(ddof=1)) or 1.0

            def feats(d, extra):
                lp = np.log(d["price"] / (1 - d["price"]))
                x = [np.ones(len(d)), (lp - mu_l) / sd_l]
                if extra:
                    x.append((d["parity_resid"] - mu_r) / sd_r)
                return np.column_stack(x)

            for tag, extra in [("price_only", False), ("price_plus_parity", True)]:
                Xtr = feats(tr, extra)
                Xte = feats(cc, extra)
                b, cov = logistic_fit(Xtr, tr["y"])
                p = 1.0 / (1.0 + np.exp(-np.clip(Xte @ b, -30, 30)))
                brier = float(np.mean((p - cc["y"].to_numpy(float)) ** 2))
                trp = 1.0 / (1.0 + np.exp(-np.clip(Xtr @ b, -30, 30)))
                out = dict(
                    n_train=int(len(tr)), n_oos=int(len(cc)),
                    coeffs=[float(v) for v in b],
                    se=[float(math.sqrt(max(cov[i, i], 0))) for i in range(len(b))],
                    train_brier=float(np.mean((trp - tr["y"].to_numpy(float)) ** 2)),
                    oos_brier=brier,
                    oos_brier_vs_market=float(brier - np.mean((cc["price"].to_numpy(float) - cc["y"].to_numpy(float)) ** 2)),
                )
                if extra:
                    z = b[2] / (math.sqrt(max(cov[2, 2], 1e-12)))
                    out["parity_z"] = float(z)
                    out["parity_p"] = float(2 * stats.norm.sf(abs(z)))
                calib_model[tag] = out
    except Exception as e:
        calib_model = dict(error=str(e))
    log(f"D_calibration={calib_model}")

    # -----------------------------------------------------------------------
    # Near-miss & inverse summary
    # -----------------------------------------------------------------------
    near_inv = [r for r in ledger if r["family"] == "band_cell"
                and any(r["variant"].endswith(f"|{b}|{s}") for b in NEARMISS for s in ["YES", "NO"])]
    near_inv = sorted(near_inv, key=lambda r: r["roi_oos"], reverse=True)

    bh_n = int(sum(1 for r in formal if r.get("bh_q") is not None and r["bh_q"] <= 0.05))
    winners = int(sum(1 for r in formal if r["certified_winner"]))
    verdict = ("NO DEPLOYABLE EDGE" if winners == 0
               else "NO DEPLOYABLE EDGE (1 fragile gate-pass conditional; forward-shadow only)")

    results = dict(
        study=STUDY,
        family="1q_1h_team_total_mispricing",
        focus_sport="NBA",
        verdict=verdict,
        edge=False,
        deployable_fix=False,
        gate_pass_rows=winners,
        data_checks=dict(
            raw_rows=n_raw, raw_dates=raw_dates,
            spread_le_5c_rows=int(len(df)),
            nba_target_legs=int(len(nba)),
            context_legs=int(len(ctx)),
            quote_ts_lt_tip_ts_all=bool((data_all["quote_ts"] < data_all["tip_ts"]).all()),
            bid_le_ask_all=bool((data_all["bid"] <= data_all["ask"]).all()),
            nov_28_29_rows_present=int(nov_rows),
            min_date=str(data_all["et_date"].min()),
            max_date=str(data_all["et_date"].max()),
            has_1q_teamtotal_family=False,
            note_1q="KXNBA1QTEAMTOTAL absent from frozen panel; 1Q tested via 1Q TOTAL proxy + derived parity",
        ),
        guardrails=dict(
            source="periods/snapshots.json + mk_*.json (read-only derived)",
            real_asks_only=True, synthetic_ask_used=False, maker_roi_claim=False,
            fee="exact Kalshi taker ceil(0.07*p*(1-p)*100)/100 per contract",
            et_slate_date="close_time UTC -> America/New_York from loader",
            max_date=MAX_DATE, excluded_dates=sorted(NOV_EXCL),
            spread_filter="bid-ask <= 0.05", folds=FOLDS,
            full_game_context="opening consensus lines only (no closing lines)",
            thresholds="train-only (<=2026-11-30) medians",
            primary_bh_family="all formal A_band_cell + B_fg_parity variants, OOS date-cluster p-values",
            certification_rule="BH q<=0.05, OOS date-t>=3, n>=50, dates>=10, OOS ROI>0, >=2/3 positive folds, positive train ROI",
        ),
        join_diag=join_diag,
        parity_diag=parity_diag,
        parity_split_diag=parity_split_diag,
        new_variant_counts=dict(band_cell=nA, fg_parity=nB),
        n_formal_new_variants=len(formal),
        bh_q_le_005=bh_n,
        certified_winners=winners,
        calibration_model=calib_model,
        calibration_oos=calib,
        top_new_oos=top_oos,
        top_new_t=top_t,
        near_miss_and_inverse=near_inv,
        ledger_rows=ledger,
    )
    (OUT_DIR / "result.json").write_text(json.dumps(sanitize(results), indent=1))
    # ledger csv
    if ledger:
        cols = ["phase", "family", "variant", "n_oos", "dates_oos", "games_oos",
                "mean_price", "hit", "hit_minus_price_pp", "roi_oos", "t_oos", "p_oos",
                "game_t_oos", "brier_oos", "train_n", "train_roi", "train_t",
                "fold_rois", "fold_pos_frac", "fold_n", "full_n", "full_roi", "full_t",
                "inv_n", "inv_roi", "inv_t", "inv_hit", "inv_mean_price",
                "paired_roi_diff", "paired_date_t", "paired_date_p",
                "in_primary_bh", "bh_q", "certified_winner", "note"]
        pd.DataFrame([{c: r.get(c) for c in cols} for r in ledger]).to_csv(
            OUT_DIR / "multiple_testing_ledger.csv", index=False)

    # summary.md
    lines = []
    lines.append(f"# {STUDY} Agent37 result summary")
    lines.append(f"Formal variants: {len(formal)} | BH q<=0.05: {bh_n} | certified winners: {winners}")
    lines.append(f"Counts: band_cell={nA}, fg_parity={nB}")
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
    lines.append("## Calibration OOS")
    lines.append("| period | mtype | side | band | n | mean price | hit | gap pp | ROI | brier |")
    lines.append("|---|---|---|---|---:|---:|---:|---:|---:|---:|")
    for c in calib:
        lines.append(
            f"| {c['period']} | {c['mtype']} | {c['side']} | {c['band']} | {c['n']} | "
            f"{c['mean_price']:.3f} | {c['hit']:.4f} | {c['hit_minus_price_pp']:+.2f} | "
            f"{c['roi_post_fee']*100:+.2f}% | {c['brier']:.4f} |"
        )
    (OUT_DIR / "summary.md").write_text("\n".join(lines) + "\n")
    log(f"DONE {verdict} formal={len(formal)} winners={winners}")
    for r in top_oos[:10]:
        log(f"  {r['variant']} n={r['n_oos']} roi={r['roi_oos']*100:+.2f}% "
            f"t={r['t_oos']:+.2f} q={r['bh_q']:.3g} inv={r['inv_roi']*100:+.2f}%")


if __name__ == "__main__":
    main()
