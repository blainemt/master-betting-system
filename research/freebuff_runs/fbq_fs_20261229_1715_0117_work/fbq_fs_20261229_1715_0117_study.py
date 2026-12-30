#!/usr/bin/env python3
"""FBQ-FS-20261229-1715-0117 -- 1q 1h mispricing (ALL): new walk-forward variants.

Research only. Read-only derived inputs. No DB writes, no bets, no APIs, no live edits.
Runs on Agent37 Tier 2 (reads AGENT37_INPUT_DIR, writes AGENT37_OUTPUT_DIR).

Family 1q_1h_mispricing (ledger name 1q_1h_period_markets); best prior variant
NBA 1H TEAMTOTAL YES 85-90c (MA-01). Prior family runs tested price bands 70-97c,
pooled mtype x band x side, adjacent strikes, opening full-game line context,
half-quarter 1H~1Q median coherence, fine spread/lag bins, tail bands, schedule
rest, tip slot/weekend, variance-scaling residual, team-sum basis, open share,
and boundary near-miss bands 82-85 / 90-92.

This run proposes NEW predeclared real-ask variants (Q1-Q6):

  Q1 half_split_skew   : NBA same-game log(med_1H_TOTAL / med_2H_TOTAL) implied
                         first-half vs second-half total skew; train-median split on
                         NBA 1H TOTAL and NBA 1H TEAMTOTAL 85-90c legs, both sides.
  Q2 tt_ratio_skew     : NBA same-game log(home 1H TEAMTOTAL median / away 1H TEAMTOTAL
                         median) implied team strength split; train-median split on
                         NBA 1H TEAMTOTAL 85-90c legs, both sides.
  Q3 period_sum_open   : NBA market-implied (med_1H_TOTAL + med_2H_TOTAL - opening
                         consensus full-game total) period-sum vs opener residual;
                         train-median split on NBA 1H TOTAL and 1H TEAMTOTAL 85-90c legs.
  Q4 ladder_width_ctx  : game-level median quoted bid-ask spread of the same-game
                         period TOTAL ladder (market width, distinct from own-leg spread
                         bins); train-median split on NBA 1H TOTAL, NBA 1Q TOTAL and
                         NHL 1P TOTAL 85-90c legs, both sides.
  Q5 home_away_ctx     : NBA 1H TEAMTOTAL 85-90c legs split by home team vs away team
                         (deterministic event role, distinct from opening-line favourite
                         role tested in prior N5).
  Q6 boundary_nearmiss_ext : NEW narrow near-miss bands 80-82c and 92-95c just outside
                         the 85-90c target window, both sides, exact same-ticker inverse.

Plus reproductions (base 85-90 cells, MA-01, prior boundary near-miss bands 82-85 /
90-92), strict walk-forward near-miss selector on the extended boundary grid,
calibration table, logistic calibration diagnostic (price-only vs price+context),
leakage checks, and BH multiple-testing ledger over all new formal variants.

Guardrails: real Kalshi bid/ask only; no synthetic/zero-vig ask; exact Kalshi taker
fee ceil(0.07*p*(1-p)*100)/100 per contract; ET event dates via tip_ts UTC -> ET;
max date 2026-12-26; Nov 28-29 excluded; spread <= 5c; quote_ts < tip_ts;
3 expanding ET-date OOS folds; thresholds fitted on train dates <= 2026-11-30 only.
No maker claims, so no maker-fill simulator is used.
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

IN_DIR = Path(os.environ.get(
    "AGENT37_INPUT_DIR",
    "/workspace/master-betting/research/freebuff_runs/fbq_fs_20261228_2322_0045_v2_work/agent37_input",
))
OUT_DIR = Path(os.environ.get(
    "AGENT37_OUTPUT_DIR",
    str(Path(__file__).resolve().parent / "agent37_out"),
))
OUT_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(IN_DIR))
import period_loader as PL  # noqa: E402

PL.PERIOD_DIR = str(IN_DIR / "periods")
CONSENSUS = IN_DIR / "consensus_games.parquet"
STUDY = "FBQ-FS-20261229-1715-0117"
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
EARLY = {("NBA", "1Q"), ("NBA", "1H"), ("NHL", "1P")}
TARGETS = [
    ("NBA", "1H", "TEAMTOTAL"),
    ("NBA", "1H", "TOTAL"),
    ("NBA", "1Q", "TOTAL"),
    ("NHL", "1P", "TOTAL"),
]
NR_BANDS = [
    ("80-82", 0.80, 0.82),
    ("82-85", 0.82, 0.85),
    ("90-92", 0.90, 0.92),
    ("92-95", 0.92, 0.95),
]
NR_NEW = {"80-82", "92-95"}
NR_REPRO = {"82-85", "90-92"}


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


def metrics(price, y, dates, games):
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
    return dict(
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


def ladder_level(g, target):
    """Strike where ladder mid probability crosses target."""
    g = g.sort_values("strike")
    s = g["strike"].to_numpy(float)
    m = ((g["bid"].to_numpy(float) + g["ask"].to_numpy(float)) / 2.0)
    ok = np.isfinite(s) & np.isfinite(m)
    s, m = s[ok], m[ok]
    if len(s) < 2:
        return float("nan")
    for i in range(len(s)):
        if abs(m[i] - target) < 1e-9:
            return float(s[i])
    for i in range(len(s) - 1):
        if (m[i] - target) * (m[i + 1] - target) < 0 and abs(m[i + 1] - m[i]) > 1e-12:
            return float(s[i] + (target - m[i]) * (s[i + 1] - s[i]) / (m[i + 1] - m[i]))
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

    # ET event date from tip timestamp UTC -> America/New_York (guardrail; no raw UTC slicing)
    df["event_date"] = (pd.to_datetime(df["tip_ts"], unit="s", utc=True)
                        .dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d"))
    df["is_early"] = [(s, p) in EARLY for s, p in zip(df["sport"], df["period"])]
    df["fold"] = ""
    for fid, _, ts, te in FOLDS:
        df.loc[(df["et_date"] >= ts) & (df["et_date"] <= te), "fold"] = fid

    # ------------------------------------------------------------------
    # Full-game opening consensus lines + home/away map
    # ------------------------------------------------------------------
    cg = pd.read_parquet(CONSENSUS)
    cg = cg[cg["sport"].isin(["NBA", "NHL"]) & (cg["et_date"] >= "2024-10-01")
            & (cg["et_date"] <= MAX_DATE)].copy()
    cg["pair"] = [tuple(sorted((h, a))) for h, a in zip(cg["home_code"], cg["away_code"])]
    cg_games = cg.drop_duplicates(["sport", "et_date", "home_code", "away_code"]).copy()
    open_map = {}
    home_map = {}
    for r in cg_games.itertuples():
        if pd.notna(r.open_total):
            open_map[(r.sport, r.et_date, r.pair)] = float(r.open_total)
        home_map[(r.sport, r.et_date, frozenset((r.home_code, r.away_code)))] = r.home_code

    ev_teams = (df[df["team"].notna() & (df["team"] != "TIE")]
                .groupby(["sport", "event_date", "game_key"])["team"]
                .apply(lambda s: tuple(sorted(set(s)))).to_dict())
    game_info = df.drop_duplicates("game_key").set_index("game_key")[["sport", "event_date"]].to_dict("index")

    game_rows = df[["sport", "game_key"]].drop_duplicates().copy()
    game_rows["event_date"] = game_rows["game_key"].map(lambda k: game_info[k]["event_date"])
    game_rows["pair"] = [ev_teams.get((r.sport, r.event_date, r.game_key)) for r in game_rows.itertuples()]
    game_rows["home_team"] = [home_map.get((r.sport, r.event_date, frozenset(r.pair)))
                              if (r.pair and len(r.pair) == 2) else None for r in game_rows.itertuples()]
    game_rows["open_total"] = [open_map.get((r.sport, r.event_date, r.pair), np.nan) for r in game_rows.itertuples()]
    join_diag = dict(
        n_games=int(len(game_rows)),
        n_games_with_pair=int(game_rows["pair"].map(lambda x: len(x) if x else 0).eq(2).sum()),
        n_games_home_mapped=int(game_rows["home_team"].notna().sum()),
        n_games_open_total=int(game_rows["open_total"].notna().sum()),
        open_total_join_share=float(game_rows["open_total"].notna().mean()),
        context_lines="opening consensus lines only; event ET date via tip_ts UTC -> America/New_York",
    )
    log(f"open/home join diag={join_diag}")

    # ------------------------------------------------------------------
    # Ladder-implied levels: NBA TOTAL medians (1Q/1H/2H), TEAMTOTAL medians,
    # game-level ladder width maps (Q1-Q4 features)
    # ------------------------------------------------------------------
    nba_tot = df[(df["sport"] == "NBA") & (df["mtype"] == "TOTAL")]
    med_rows = []
    for (gk, per), g in nba_tot.groupby(["game_key", "period"]):
        if len(g) < 4:
            continue
        med = ladder_level(g, 0.5)
        if np.isfinite(med):
            med_rows.append(dict(game_key=gk, period=per, med=float(med)))
    meddf = pd.DataFrame(med_rows)
    med_map = {"1Q": {}, "1H": {}, "2H": {}}
    if len(meddf):
        for per in ["1Q", "1H", "2H"]:
            sub = meddf[meddf["period"] == per]
            med_map[per] = {r.game_key: float(r.med) for r in sub.itertuples()}

    # NBA 1H TEAMTOTAL implied medians per (game, team)
    tt_rows = []
    ht = df[(df["sport"] == "NBA") & (df["mtype"] == "TEAMTOTAL") & (df["period"] == "1H")]
    for (gk, team), g in ht.groupby(["game_key", "team"]):
        if len(g) >= 3 and pd.notna(team) and team != "TIE":
            med = ladder_level(g, 0.5)
            if np.isfinite(med):
                tt_rows.append(dict(game_key=gk, team=str(team), med=float(med)))
    tt_med = pd.DataFrame(tt_rows)
    tt_team_map = {}
    if len(tt_med):
        for r in tt_med.itertuples():
            tt_team_map.setdefault(r.game_key, {})[r.team] = float(r.med)

    # Q1 half_split_skew = log(med_1H / med_2H); Q3 period_sum_open = 1H+2H - open_total
    half_skew_map, period_sum_map = {}, {}
    gk_meta = {r.game_key: (r.sport, r.event_date, r.home_team, r.open_total)
               for r in game_rows.itertuples()}
    for gk, info in gk_meta.items():
        m1h = med_map["1H"].get(gk, np.nan)
        m2h = med_map["2H"].get(gk, np.nan)
        if np.isfinite(m1h) and np.isfinite(m2h) and m1h > 0 and m2h > 0:
            half_skew_map[gk] = float(math.log(m1h / m2h))
        ot = info[3]
        if np.isfinite(m1h) and np.isfinite(m2h) and pd.notna(ot) and float(ot) > 0:
            period_sum_map[gk] = float(m1h + m2h - float(ot))

    # Q2 tt_ratio_skew = log(home_tt_median / away_tt_median)
    tt_ratio_map = {}
    for gk, teams in tt_team_map.items():
        info = gk_meta.get(gk)
        if not info:
            continue
        home = info[2]
        if home is None or len(teams) != 2 or home not in teams:
            continue
        other = [t for t in teams if t != home]
        if len(other) != 1:
            continue
        mh, ma = teams[home], teams[other[0]]
        if mh > 0 and ma > 0:
            tt_ratio_map[gk] = float(math.log(mh / ma))

    # Q4 game-level ladder width (median quoted bid-ask spread across same-game TOTAL ladder)
    width_map = {}
    for (sp, per) in [("NBA", "1H"), ("NBA", "1Q"), ("NHL", "1P")]:
        ss = df[(df["sport"] == sp) & (df["period"] == per) & (df["mtype"] == "TOTAL")]
        for gk, g in ss.groupby("game_key"):
            if len(g) >= 3:
                width_map[(sp, per, gk)] = float(np.median(g["spread"].to_numpy(float)))

    df["half_skew_val"] = df["game_key"].map(half_skew_map)
    df["period_sum_val"] = df["game_key"].map(period_sum_map)
    df["tt_ratio_val"] = df["game_key"].map(tt_ratio_map)
    df["ladder_width_val"] = [width_map.get((s, p, k), np.nan)
                             for s, p, k in zip(df["sport"], df["period"], df["game_key"])]
    df["game_home_team"] = df["game_key"].map(lambda k: gk_meta.get(k, (None, None, None, None))[2])
    df["is_home_team"] = np.where(
        (df["team"].notna()) & (df["team"] != "TIE") & (df["game_home_team"].notna()),
        (df["team"].astype(str) == df["game_home_team"].astype(str)), False)

    ctx_diag = dict(
        event_date_min=str(df["event_date"].min()), event_date_max=str(df["event_date"].max()),
        half_split_games=int(len(half_skew_map)),
        tt_ratio_games=int(len(tt_ratio_map)),
        period_sum_games=int(len(period_sum_map)),
        ladder_width_games=int(len(width_map)),
        home_team_games=int(game_rows["home_team"].notna().sum()),
        half_split_nonnull=int(df["half_skew_val"].notna().sum()),
        period_sum_nonnull=int(df["period_sum_val"].notna().sum()),
        tt_ratio_nonnull=int(df["tt_ratio_val"].notna().sum()),
        ladder_width_nonnull=int(df["ladder_width_val"].notna().sum()),
    )
    log(f"context diag={ctx_diag}")

    # ------------------------------------------------------------------
    # Build both-side early legs with exact same-ticker inverse
    # ------------------------------------------------------------------
    early_df = df[df["is_early"]].copy()
    frames = []
    for side, price, y, inv_price, inv_y in [
        ("YES", early_df["ask"].to_numpy(float), early_df["y"].to_numpy(float),
         1.0 - early_df["bid"].to_numpy(float), 1 - early_df["y"].to_numpy(float)),
        ("NO", 1.0 - early_df["bid"].to_numpy(float), 1 - early_df["y"].to_numpy(float),
         early_df["ask"].to_numpy(float), early_df["y"].to_numpy(float)),
    ]:
        t = early_df.copy()
        t["side"] = side
        t["price"] = price
        t["y"] = y
        t["inv_price"] = inv_price
        t["inv_y"] = inv_y
        frames.append(t)
    legs = pd.concat(frames, ignore_index=True)
    legs["band"] = [band_of(x) for x in legs["price"]]
    f_hi = fee1(legs["price"].to_numpy(float))
    f_inv = fee1(legs["inv_price"].to_numpy(float))
    legs["hi_post"] = (legs["y"] - legs["price"] - f_hi) / (legs["price"] + f_hi)
    legs["inv_post"] = (legs["inv_y"] - legs["inv_price"] - f_inv) / (legs["inv_price"] + f_inv)
    legs_early = legs.copy()
    log(f"panel rows={n_raw} dates={raw_dates} spread<=5c rows={len(df)} early_legs={len(legs_early)}")

    prim = legs_early[(legs_early["price"] >= 0.85) & (legs_early["price"] < 0.90)].copy()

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
            in_primary_bh=bool(include_bh), note=note,
        )
        if include_bh:
            formal.append(rec)
        ledger.append(rec)
        return rec

    counts = dict(half_split_skew=0, tt_ratio_skew=0, period_sum_open_ctx=0,
                  ladder_width_ctx=0, home_away_ctx=0, boundary_nearmiss_ext=0)
    thr_diag = {}

    def ctx_variants(phase, family, feat_col, targets, labels, note_prefix):
        for (sp, per, mt) in targets:
            g0 = prim[(prim["sport"] == sp) & (prim["period"] == per)
                      & (prim["mtype"] == mt)].copy()
            g0 = g0[g0[feat_col].notna()]
            tr = g0[g0["et_date"] <= TRAIN_END]
            if len(tr) < 20:
                thr_diag[f"{family}|{sp}|{per}|{mt}"] = dict(
                    train_n=int(len(tr)), all_joined=int(len(g0)),
                    train_median=None, skipped="train_n<20")
                continue
            thr = float(tr[feat_col].median())
            thr_diag[f"{family}|{sp}|{per}|{mt}"] = dict(
                train_n=int(len(tr)), all_joined=int(len(g0)), train_median=thr,
                all_n=int(len(prim[(prim["sport"] == sp) & (prim["period"] == per)
                                   & (prim["mtype"] == mt)])))
            hi_lab, lo_lab = labels
            for side in ["YES", "NO"]:
                gs = g0[g0["side"] == side]
                for lab, mask in [(hi_lab, gs[feat_col] >= thr), (lo_lab, gs[feat_col] < thr)]:
                    gg = gs[mask]
                    key = f"{sp}|{per}|{mt}|85-90|{side}|{lab}"
                    rec = add_variant(phase, family, key, gg,
                                      note=f"{note_prefix} thr={thr:.4f} train-median split")
                    if rec:
                        counts[family] += 1

    # Q1 half_split_skew
    ctx_variants("Q1_half_split_skew", "half_split_skew", "half_skew_val",
                 [("NBA", "1H", "TOTAL"), ("NBA", "1H", "TEAMTOTAL")],
                 ("half_high", "half_low"),
                 "log(med_1H_TOTAL/med_2H_TOTAL)")
    log(f"Q1 half_split_skew={counts['half_split_skew']}")

    # Q2 tt_ratio_skew
    ctx_variants("Q2_tt_ratio_skew", "tt_ratio_skew", "tt_ratio_val",
                 [("NBA", "1H", "TEAMTOTAL")],
                 ("ttratio_high", "ttratio_low"),
                 "log(home/away 1H TEAMTOTAL implied median)")
    log(f"Q2 tt_ratio_skew={counts['tt_ratio_skew']}")

    # Q3 period_sum_open_ctx
    ctx_variants("Q3_period_sum_open_ctx", "period_sum_open_ctx", "period_sum_val",
                 [("NBA", "1H", "TOTAL"), ("NBA", "1H", "TEAMTOTAL")],
                 ("psum_high", "psum_low"),
                 "med_1H_TOTAL+med_2H_TOTAL-open_total")
    log(f"Q3 period_sum_open_ctx={counts['period_sum_open_ctx']}")

    # Q4 ladder_width_ctx
    ctx_variants("Q4_ladder_width_ctx", "ladder_width_ctx", "ladder_width_val",
                 [("NBA", "1H", "TOTAL"), ("NBA", "1Q", "TOTAL"), ("NHL", "1P", "TOTAL")],
                 ("width_high", "width_low"),
                 "game-level median quoted bid-ask spread of period TOTAL ladder")
    log(f"Q4 ladder_width_ctx={counts['ladder_width_ctx']}")

    # Q5 home_away_ctx (NBA 1H TEAMTOTAL)
    for side in ["YES", "NO"]:
        g0 = prim[(prim["sport"] == "NBA") & (prim["period"] == "1H")
                  & (prim["mtype"] == "TEAMTOTAL") & (prim["side"] == side)
                  & (prim["team"].notna()) & (prim["team"] != "TIE")
                  & (prim["game_home_team"].notna())]
        for lab, mask in [("home", g0["is_home_team"]), ("away", ~g0["is_home_team"])]:
            gg = g0[mask]
            key = f"NBA|1H|TEAMTOTAL|85-90|{side}|{lab}"
            rec = add_variant("Q5_home_away_ctx", "home_away_ctx", key, gg,
                              note=f"deterministic home/away event role: {lab}")
            if rec:
                counts["home_away_ctx"] += 1
    thr_diag["home_away_ctx|NBA|1H|TEAMTOTAL"] = dict(
        all_joined=int(len(prim[(prim["sport"] == "NBA") & (prim["period"] == "1H")
                                & (prim["mtype"] == "TEAMTOTAL")
                                & (prim["team"].notna()) & (prim["team"] != "TIE")
                                & (prim["game_home_team"].notna())])),
        train_n=None, train_median=None)
    log(f"Q5 home_away_ctx={counts['home_away_ctx']}")

    # Q6 boundary near-miss extended bands (NEW: 80-82, 92-95; reproductions: 82-85, 90-92)
    nr_repro = []
    for (sp, per, mt) in TARGETS:
        for side in ["YES", "NO"]:
            gbase = legs_early[(legs_early["sport"] == sp) & (legs_early["period"] == per)
                               & (legs_early["mtype"] == mt) & (legs_early["side"] == side)]
            for blab, lo, hi in NR_BANDS:
                gg = gbase[(gbase["price"] >= lo) & (gbase["price"] < hi)]
                key = f"{sp}|{per}|{mt}|{blab}|{side}|nearmiss_boundary"
                is_new = blab in NR_NEW
                phase = "Q6_boundary_nearmiss_ext" if is_new else "M_reproduce_nearmiss"
                fam_out = "boundary_nearmiss_ext" if is_new else "boundary_nearmiss_repro"
                rec = add_variant(phase, fam_out, key, gg, include_bh=is_new,
                                  note=f"narrow boundary near-miss band {blab} just outside 85-90")
                if rec:
                    if is_new:
                        counts["boundary_nearmiss_ext"] += 1
                    else:
                        nr_repro.append(rec)
    log(f"Q6 boundary_nearmiss_ext={counts['boundary_nearmiss_ext']} repro={len(nr_repro)}")

    # ------------------------------------------------------------------
    # Reproduction: base 85-90 cells + MA-01
    # ------------------------------------------------------------------
    base_repro = []
    for (sp, per, mt) in TARGETS:
        for side in ["YES", "NO"]:
            gg = prim[(prim["sport"] == sp) & (prim["period"] == per)
                      & (prim["mtype"] == mt) & (prim["side"] == side)]
            key = f"{sp}|{per}|{mt}|85-90|{side}"
            rec = add_variant("M_reproduce_85_90", "base_cell_85_90", key, gg,
                              include_bh=False, note="85-90 reproduction of prior base cells")
            if rec:
                base_repro.append(rec)
    ma01_cell = prim[(prim["sport"] == "NBA") & (prim["period"] == "1H")
                     & (prim["mtype"] == "TEAMTOTAL") & (prim["side"] == "YES")]
    ma01 = add_variant("M_MA01_reproduce", "ma01_reproduce",
                       "NBA|1H|TEAMTOTAL|85-90|YES", ma01_cell, include_bh=False,
                       note="MA-01 coarse 85-90 band reproduction")
    log(f"repro base={len(base_repro)} ma01={'yes' if ma01 else 'no'}")

    # ------------------------------------------------------------------
    # BH over all formal new variants Q1-Q6
    # ------------------------------------------------------------------
    q = bh([r["p_oos"] for r in formal])
    for r, qq in zip(formal, q):
        r["bh_q"] = float(qq)
        r["certified_winner"] = bool(
            qq <= 0.05 and r["t_oos"] >= 3.0 and r["n_oos"] >= 50 and r["dates_oos"] >= 10
            and r["roi_oos"] > 0 and r["fold_pos_frac"] >= 2.0 / 3.0 and r["fold_n"] >= 2
            and r["train_roi"] is not None and r["train_roi"] > 0
        )
    for r in ledger:
        if "bh_q" not in r:
            r["bh_q"] = None
            r["certified_winner"] = False
    log(f"formal new={len(formal)} BH q<=0.05={sum(1 for r in formal if r['bh_q'] <= 0.05)} "
        f"certified={sum(1 for r in formal if r['certified_winner'])}")

    # ------------------------------------------------------------------
    # Strict walk-forward near-miss selector on extended boundary grid
    # ------------------------------------------------------------------
    sel_rows = []
    nr_grid = []
    for (sp, per, mt) in TARGETS:
        for side in ["YES", "NO"]:
            for blab, lo, hi in NR_BANDS:
                nr_grid.append((sp, per, mt, blab, side, lo, hi))
    for fid, tr_end, ts, te in FOLDS:
        train_all = legs_early[legs_early["et_date"] <= tr_end]
        test_all = legs_early[legs_early["fold"] == fid]
        cand = []
        for (sp, per, mt, blab, side, lo, hi) in nr_grid:
            gtr = train_all[(train_all["sport"] == sp) & (train_all["period"] == per)
                            & (train_all["mtype"] == mt) & (train_all["side"] == side)
                            & (train_all["price"] >= lo) & (train_all["price"] < hi)]
            if len(gtr) < 25 or gtr["et_date"].nunique() < 5:
                continue
            m = metrics(gtr["price"], gtr["y"], gtr["et_date"], gtr["game_key"])
            if m and m["roi_post_fee"] > 0 and m["date_t"] < 3.0:
                cand.append(((sp, per, mt, blab, side, lo, hi), m["roi_post_fee"], m["date_t"]))
        cand.sort(key=lambda x: x[1], reverse=True)
        top = cand[:8]
        parts = []
        for k, _, _ in top:
            sp, per, mt, blab, side, lo, hi = k
            parts.append(test_all[(test_all["sport"] == sp) & (test_all["period"] == per)
                                  & (test_all["mtype"] == mt) & (test_all["side"] == side)
                                  & (test_all["price"] >= lo) & (test_all["price"] < hi)])
        te_sel = pd.concat(parts, ignore_index=True) if parts else test_all.iloc[0:0]
        if len(te_sel):
            pm = pair_metrics(te_sel)
            row = dict(fold=fid, top=[f"{k[0]}|{k[1]}|{k[2]}|{k[3]}|{k[4]}" for k, _, _ in top],
                       oos=pm["hi"], exact_inverse=pm["exact_inverse"])
            sel_rows.append(row)
            m = pm["hi"]
            if m:
                ledger.append(dict(
                    phase="W_selector", family="boundary_nearmiss_selector",
                    variant=f"selector|{fid}", n_oos=m["n"], dates_oos=m["dates"],
                    games_oos=m["games"], mean_price=m["mean_price"], hit=m["hit"],
                    hit_minus_price_pp=m["hit_minus_price_pp"], roi_oos=m["roi_post_fee"],
                    t_oos=m["date_t"], p_oos=m["date_p"], game_t_oos=m["game_t"],
                    brier_oos=m["brier"], train_n=0, train_roi=None, train_t=None,
                    fold_rois=None, fold_pos_frac=None, fold_n=None, full_n=m["n"],
                    full_roi=m["roi_post_fee"], full_t=m["date_t"],
                    inv_n=(pm["exact_inverse"]["n"] if pm["exact_inverse"] else 0),
                    inv_roi=(pm["exact_inverse"]["roi_post_fee"] if pm["exact_inverse"] else None),
                    inv_t=(pm["exact_inverse"]["date_t"] if pm["exact_inverse"] else None),
                    inv_hit=(pm["exact_inverse"]["hit"] if pm["exact_inverse"] else None),
                    inv_mean_price=(pm["exact_inverse"]["mean_price"] if pm["exact_inverse"] else None),
                    paired_roi_diff=pm["paired_roi_diff"], paired_date_t=pm["paired_date_t"],
                    paired_date_p=pm["paired_date_p"], in_primary_bh=False,
                    note="train-only top-8 selector on extended boundary grid",
                    bh_q=None, certified_winner=False))
    log(f"selector folds={len(sel_rows)}")

    # ------------------------------------------------------------------
    # Calibration OOS pooled early legs by band and side
    # ------------------------------------------------------------------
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

    # ------------------------------------------------------------------
    # Logistic calibration diagnostic: price-only vs price+context (train fit, OOS)
    # ------------------------------------------------------------------
    def zfit(vals, tr_vals):
        v = np.asarray(vals, float)
        mu = float(np.nanmean(tr_vals))
        sd = float(np.nanstd(tr_vals, ddof=1)) or 1.0
        v = np.where(np.isfinite(v), v, mu)
        return (v - mu) / sd

    cal_model = {}
    try:
        pool = prim[(prim["sport"] == "NBA") & (prim["period"] == "1H")
                    & (prim["mtype"].isin(["TOTAL", "TEAMTOTAL"]))
                    & prim["half_skew_val"].notna() & prim["period_sum_val"].notna()].copy()
        pool_tr = pool[pool["et_date"] <= TRAIN_END]
        pool_oos = pool[pool["fold"] != ""]
        if len(pool_tr) >= 50 and len(pool_oos) >= 50:
            h_mu, h_sd = float(pool_tr["half_skew_val"].mean()), float(pool_tr["half_skew_val"].std(ddof=1)) or 1.0
            p_mu, p_sd = float(pool_tr["period_sum_val"].mean()), float(pool_tr["period_sum_val"].std(ddof=1)) or 1.0
            def mat(d, use_ctx):
                lp = np.log(np.clip(d["price"].to_numpy(float), 1e-4, 1 - 1e-4)
                            / (1 - np.clip(d["price"].to_numpy(float), 1e-4, 1 - 1e-4)))
                X = [np.ones(len(d)), lp]
                if use_ctx:
                    X.append((d["half_skew_val"].to_numpy(float) - h_mu) / h_sd)
                    X.append((d["period_sum_val"].to_numpy(float) - p_mu) / p_sd)
                return np.column_stack(X)
            Xtr0, Xte0 = mat(pool_tr, False), mat(pool_oos, False)
            b0, _ = logistic_fit(Xtr0, pool_tr["y"].to_numpy(float))
            p0 = 1.0 / (1.0 + np.exp(-np.clip(Xte0 @ b0, -30, 30)))
            brier0 = float(np.mean((p0 - pool_oos["y"].to_numpy(float)) ** 2))
            Xtr1, Xte1 = mat(pool_tr, True), mat(pool_oos, True)
            b1, cov1 = logistic_fit(Xtr1, pool_tr["y"].to_numpy(float))
            p1 = 1.0 / (1.0 + np.exp(-np.clip(Xte1 @ b1, -30, 30)))
            brier1 = float(np.mean((p1 - pool_oos["y"].to_numpy(float)) ** 2))
            se = np.sqrt(np.diag(cov1))
            z_half = float(b1[2] / se[2]) if se[2] > 0 else 0.0
            z_psum = float(b1[3] / se[3]) if se[3] > 0 else 0.0
            cal_model = dict(
                train_n=int(len(pool_tr)), oos_n=int(len(pool_oos)),
                price_only_brier=brier0, price_plus_context_brier=brier1,
                brier_delta=brier1 - brier0,
                z_half_split=z_half, p_half_split=float(2 * stats.norm.sf(abs(z_half))),
                z_period_sum=z_psum, p_period_sum=float(2 * stats.norm.sf(abs(z_psum))),
                context_note="pooled NBA 1H TOTAL+TEAMTOTAL 85-90c legs; half_skew + period_sum_open standardized on train",
            )
    except Exception as e:
        cal_model = dict(error=str(e))
    log(f"calibration model={cal_model}")

    # ------------------------------------------------------------------
    # Summaries and output
    # ------------------------------------------------------------------
    formal_sorted = sorted(formal, key=lambda r: r["roi_oos"], reverse=True)
    top_oos = formal_sorted[:12]
    top_t = sorted(formal, key=lambda r: r["t_oos"], reverse=True)[:12]
    nr_formal = [r for r in formal if r["family"] == "boundary_nearmiss_ext"]
    nr_top = sorted(nr_formal, key=lambda r: r["roi_oos"], reverse=True)
    all_nearmiss_rows = [r for r in ledger if "nearmiss" in r["phase"].lower() or r["family"].startswith("boundary_nearmiss")]

    results = dict(
        study=STUDY,
        family="1q_1h_mispricing",
        generated_utc=pd.Timestamp.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        verdict="NO DEPLOYABLE EDGE" if not any(r["certified_winner"] for r in formal) else "REVIEW",
        edge=bool(any(r["certified_winner"] for r in formal)),
        deployable_fix=False,
        guardrails=dict(
            source="research/strategy_lab/leg_selection_grid_data/periods/snapshots.json + mk_*.json (read-only)",
            real_asks_only=True,
            synthetic_ask_used=False,
            maker_roi_claim=False,
            fee="exact Kalshi taker ceil(0.07*p*(1-p)*100)/100 per contract",
            et_slate_date="loader et_date from close_time UTC -> America/New_York; context join event date via tip_ts UTC -> America/New_York",
            max_date=MAX_DATE,
            excluded_dates=sorted(NOV_EXCL),
            spread_filter="bid-ask <= 0.05",
            folds=[dict(id=fid, train_end=tr, test_start=ts, test_end=te)
                   for fid, tr, ts, te in FOLDS],
            primary_bh_family="all new formal Q1-Q6 variants, OOS date-cluster p-values",
            certification_rule="BH q<=0.05, OOS date-t>=3, n>=50, dates>=10, OOS ROI>0, >=2/3 positive folds, positive train ROI",
            thresholds="train-only (<=2026-11-30) medians for half_split_skew / tt_ratio_skew / period_sum_open / ladder_width; deterministic pre-tip home/away role",
        ),
        data_checks=dict(
            raw_rows=int(n_raw), raw_dates=int(raw_dates),
            spread_le_5c_rows=int(len(df)), early_legs_rows=int(len(legs_early)),
            quote_ts_lt_tip_ts_all=bool((data_all["quote_ts"] < data_all["tip_ts"]).all()),
            bid_le_ask_all=bool((data_all["bid"] <= data_all["ask"]).all()),
            nov_28_29_rows_present=int(nov_rows),
            min_date=str(data_all["et_date"].min()),
            max_date=str(data_all["et_date"].max()),
        ),
        context_diagnostics=dict(join=join_diag, **ctx_diag, thresholds=thr_diag),
        new_variant_counts=counts,
        n_formal_new_variants=len(formal),
        bh_q_le_005=int(sum(1 for r in formal if r["bh_q"] <= 0.05)),
        certified_winners=int(sum(1 for r in formal if r["certified_winner"])),
        ma01_reproduction=ma01,
        top_new_oos=top_oos,
        top_new_t=top_t,
        all_new_formal=formal_sorted,
        boundary_nearmiss_ext_top=nr_top,
        boundary_nearmiss_repro=nr_repro,
        all_nearmiss_rows=all_nearmiss_rows,
        base_cell_85_90_reproduction=base_repro,
        calibration_oos_early=calib,
        calibration_model=cal_model,
        walk_forward_selector=sel_rows,
        ledger_rows=ledger,
    )
    (OUT_DIR / "result.json").write_text(json.dumps(sanitize(results), indent=1))
    ledger_df = pd.DataFrame(ledger)
    ledger_df.to_csv(OUT_DIR / "multiple_testing_ledger.csv", index=False)
    log(f"wrote result.json ledger rows={len(ledger_df)}")

    # concise summary.md
    lines = []
    lines.append(f"# {STUDY} Agent37 result summary")
    lines.append(f"Formal new variants: {len(formal)} | BH q<=0.05: {results['bh_q_le_005']} | "
                 f"certified winners: {results['certified_winners']}")
    lines.append(f"Counts: {counts}")
    lines.append("")
    lines.append("## Top OOS new variants")
    lines.append("| family | variant | n | dates | mean ask | hit | gap pp | ROI | t | q | inv ROI |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in top_oos:
        lines.append(
            f"| {r['family']} | {r['variant']} | {r['n_oos']} | {r['dates_oos']} | "
            f"{r['mean_price']:.3f} | {r['hit']:.4f} | {r['hit_minus_price_pp']:+.2f} | "
            f"{r['roi_oos']*100:+.2f}% | {r['t_oos']:+.2f} | {r['bh_q']:.3g} | "
            f"{(r['inv_roi']*100 if r['inv_roi'] is not None else float('nan')):+.2f}% |")
    lines.append("")
    lines.append("## Calibration OOS early")
    lines.append("| side | band | n | mean price | hit | gap pp | ROI | brier |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for c in calib:
        lines.append(
            f"| {c['side']} | {c['band']} | {c['n']} | {c['mean_price']:.3f} | "
            f"{c['hit']:.4f} | {c['hit_minus_price_pp']:+.2f} | {c['roi_post_fee']*100:+.2f}% | "
            f"{c['brier']:.4f} |")
    (OUT_DIR / "summary.md").write_text("\n".join(lines) + "\n")
    print("DONE", results["verdict"], "variants", len(formal),
          "winners", results["certified_winners"], flush=True)
    for r in top_oos[:8]:
        print(f"  {r['variant']} n={r['n_oos']} roi={r['roi_oos']*100:+.2f}% "
              f"t={r['t_oos']:+.2f} q={r['bh_q']:.3g}", flush=True)


if __name__ == "__main__":
    main()
