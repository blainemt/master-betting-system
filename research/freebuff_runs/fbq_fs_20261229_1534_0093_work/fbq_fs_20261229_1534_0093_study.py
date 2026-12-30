#!/usr/bin/env python3
"""FBQ-FS-20261229-1534-0093 -- 1q 1h mispricing (ALL): new walk-forward variants.

Research only. Read-only derived inputs. No DB writes, no bets, no APIs, no live edits.
Runs on Agent37 Tier 2 (reads AGENT37_INPUT_DIR, writes AGENT37_OUTPUT_DIR).

Family 1q_1h_mispricing; prior runs tested high/low price bands (70-97c), spread/lag
conditionals, adjacent strikes, full-game open-line parity, half-quarter median
coherence, and low/tail bands. This run proposes NEW predeclared real-ask variants:

  P1_rest_ctx          : early 85-90c legs split by pre-tip schedule rest
                         (b2b rest<=1 vs rest>=2; short rest<=2 vs rested>=3).
                         Team rest for TEAMTOTAL/SPREAD/WINNER; game min rest for TOTAL.
  P2_tip_slot_ctx      : early 85-90c legs split by ET tip slot (<=18:30 vs >18:30)
                         and ET weekend vs weekday.
  P3_variance_dist_ctx : FBQ-516 flavoured cross-sport early-period variance scaling:
                         NBA same-game ladder-implied sigma_1H vs sigma_1Q residual from
                         sqrt(t) scaling: log(sigma_1H/sigma_1Q) - 0.5*ln(2); train-median
                         split on NBA 1H/1Q TOTAL and 1H TEAMTOTAL 85-90c legs.
  P4_tt_sum_basis_ctx  : NBA same-game 1H home+away TEAMTOTAL implied-median sum vs 1H
                         TOTAL implied median basis (internal cross-market consistency,
                         NOT full-game opening-line parity); train-median split.
  P5_open_share_ctx    : implied period median / full-game OPENING total share, train-
                         median split, on NBA 1H TOTAL and NHL 1P TOTAL 85-90c legs
                         (new cells vs prior NBA 1H TEAMTOTAL / 1Q TOTAL parity).
  P6_boundary_nearmiss : narrow boundary near-miss bands 82-85c and 90-92c just outside
                         the 85-90c target window, both sides, exact same-ticker inverse.

Plus MA-01 reproduction (NBA 1H TEAMTOTAL YES 85-90c), 85-90 base cell reproduction,
strict walk-forward near-miss selector (train-only top-8), calibration table, logistic
calibration diagnostic (price-only vs price+context), leakage checks, BH ledger.

Guardrails: real Kalshi bid/ask only; no synthetic/zero-vig ask; exact Kalshi taker
fee ceil(0.07*p*(1-p)*100)/100 per contract; ET event dates via tip_ts UTC -> ET;
max date 2026-12-26; Nov 28-29 excluded; spread <= 5c; quote_ts < tip_ts;
3 expanding ET-date OOS folds; thresholds fitted on train dates <= 2026-11-30 only.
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
STUDY = "FBQ-FS-20261229-1534-0093"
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
NR_BANDS = [("82-85", 0.82, 0.85), ("90-92", 0.90, 0.92)]
MONTHS = {"JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
          "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12"}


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
    # Schedule/rest context + full-game OPENING line context
    # ------------------------------------------------------------------
    cg = pd.read_parquet(CONSENSUS)
    cg = cg[cg["sport"].isin(["NBA", "NHL"]) & (cg["et_date"] >= "2024-10-01")
            & (cg["et_date"] <= MAX_DATE)].copy()
    cg["pair"] = [tuple(sorted((h, a))) for h, a in zip(cg["home_code"], cg["away_code"])]
    cg_games = cg.drop_duplicates(["sport", "et_date", "home_code", "away_code"]).copy()
    open_map = {(r.sport, r.et_date, r.pair): float(r.open_total)
                for r in cg_games.itertuples() if pd.notna(r.open_total)}
    open_sp_map = {(r.sport, r.et_date, r.pair): float(r.open_home_spread)
                   for r in cg_games.itertuples() if pd.notna(r.open_home_spread)}

    # team schedule rest days (strictly prior game dates)
    tg = []
    for r in cg_games.itertuples():
        tg.append((r.sport, r.et_date, r.home_code))
        tg.append((r.sport, r.et_date, r.away_code))
    sch = pd.DataFrame(tg, columns=["sport", "et_date", "team"]).drop_duplicates()
    sch = sch.sort_values(["sport", "team", "et_date"])
    sch["prev"] = sch.groupby(["sport", "team"])["et_date"].shift(1)
    sch["rest"] = (pd.to_datetime(sch["et_date"]) - pd.to_datetime(sch["prev"])).dt.days
    rest_map = sch.set_index(["sport", "et_date", "team"])["rest"].to_dict()

    ev_teams = (df[df["team"].notna() & (df["team"] != "TIE")]
                .groupby(["sport", "event_date", "game_key"])["team"]
                .apply(lambda s: tuple(sorted(set(s)))).to_dict())

    # game event date map
    game_info = df.drop_duplicates("game_key").set_index("game_key")[["sport", "event_date"]].to_dict("index")

    # join coverage diagnostic
    game_rows = df[["sport", "game_key"]].drop_duplicates().copy()
    game_rows["event_date"] = game_rows["game_key"].map(lambda k: game_info[k]["event_date"])
    game_rows["pair"] = [ev_teams.get((r.sport, r.event_date, r.game_key)) for r in game_rows.itertuples()]
    game_rows["open_total"] = [open_map.get((r.sport, r.event_date, r.pair), np.nan) for r in game_rows.itertuples()]
    join_diag = dict(
        n_games=int(len(game_rows)),
        n_games_with_pair=int(game_rows["pair"].map(lambda x: len(x) if x else 0).eq(2).sum()),
        n_games_open_total=int(game_rows["open_total"].notna().sum()),
        open_total_join_share=float(game_rows["open_total"].notna().mean()),
        context_lines="opening consensus lines only; event ET date via tip_ts UTC -> America/New_York",
    )
    log(f"open/schedule join diag={join_diag}")

    # rest per df row: team rest for team-specific markets, game-min rest for TOTAL
    def row_rest(r):
        if pd.notna(r.team) and r.team != "TIE":
            return rest_map.get((r.sport, r.event_date, r.team), np.nan)
        pr = ev_teams.get((r.sport, r.event_date, r.game_key))
        if pr:
            vals = [rest_map.get((r.sport, r.event_date, tt), np.nan) for tt in pr]
            vals = [v for v in vals if pd.notna(v)]
            return float(min(vals)) if vals else np.nan
        return np.nan

    df["rest_days"] = [row_rest(r) for r in df.itertuples()]
    df["b2b_label"] = np.where(df["rest_days"] <= 1, "b2b",
                               np.where(df["rest_days"] >= 2, "rest2p", ""))
    df["short_label"] = np.where(df["rest_days"] <= 2, "short",
                                 np.where(df["rest_days"] >= 3, "rested", ""))
    tip_et = pd.to_datetime(df["tip_ts"], unit="s", utc=True).dt.tz_convert("America/New_York")
    tip_hr = tip_et.dt.hour + tip_et.dt.minute / 60.0
    df["tip_label"] = np.where(tip_hr <= 18.5, "early", "late")
    df["weekend_label"] = np.where(tip_et.dt.dayofweek.isin([5, 6]), "weekend", "weekday")

    # ------------------------------------------------------------------
    # Ladder-implied levels and dispersion (NBA TOTAL; NHL 1P TOTAL)
    # ------------------------------------------------------------------
    nba_tot = df[(df["sport"] == "NBA") & (df["mtype"] == "TOTAL")]
    sig_rows, med_rows = [], []
    for (gk, per), g in nba_tot.groupby(["game_key", "period"]):
        if len(g) < 4:
            continue
        k25 = ladder_level(g, 0.25)
        k75 = ladder_level(g, 0.75)
        med = ladder_level(g, 0.5)
        sig_rows.append(dict(game_key=gk, period=per,
                             sigma=((k25 - k75) / (2 * 0.67448975))
                             if (np.isfinite(k25) and np.isfinite(k75) and k25 > k75) else np.nan,
                             med=med))
    sigdf = pd.DataFrame(sig_rows)
    if len(sigdf):
        ps = sigdf.pivot_table(index="game_key", columns="period", values="sigma")
        pm = sigdf.pivot_table(index="game_key", columns="period", values="med")
    else:
        ps, pm = pd.DataFrame(), pd.DataFrame()

    var_map, med_1h_map, med_1q_map = {}, {}, {}
    if "1Q" in ps.columns and "1H" in ps.columns:
        for gk in ps.index:
            s1q, s1h = ps.loc[gk, "1Q"], ps.loc[gk, "1H"]
            if np.isfinite(s1q) and np.isfinite(s1h) and s1q > 0 and s1h > 0:
                var_map[gk] = float(math.log(s1h / s1q) - 0.5 * math.log(2.0))
    if "1H" in pm.columns:
        for gk in pm.index:
            if np.isfinite(pm.loc[gk, "1H"]):
                med_1h_map[gk] = float(pm.loc[gk, "1H"])
    if "1Q" in pm.columns:
        for gk in pm.index:
            if np.isfinite(pm.loc[gk, "1Q"]):
                med_1q_map[gk] = float(pm.loc[gk, "1Q"])

    # NBA 1H team-total implied medians per (game, team) -> sum basis vs 1H TOTAL median
    tt_rows = []
    ht = df[(df["sport"] == "NBA") & (df["mtype"] == "TEAMTOTAL") & (df["period"] == "1H")]
    for (gk, team), g in ht.groupby(["game_key", "team"]):
        if len(g) >= 3 and pd.notna(team) and team != "TIE":
            med = ladder_level(g, 0.5)
            if np.isfinite(med):
                tt_rows.append(dict(game_key=gk, team=team, med=float(med)))
    tt_med = pd.DataFrame(tt_rows)
    ttsum_map = {}
    if len(tt_med):
        for gk, g in tt_med.groupby("game_key"):
            if g["team"].nunique() == 2 and gk in med_1h_map:
                ttsum_map[gk] = float(g["med"].sum() - med_1h_map[gk])

    # NHL 1P TOTAL implied median -> open share
    nhl_1p = df[(df["sport"] == "NHL") & (df["mtype"] == "TOTAL") & (df["period"] == "1P")]
    med_1p_map = {}
    for gk, g in nhl_1p.groupby("game_key"):
        if len(g) >= 3:
            med = ladder_level(g, 0.5)
            if np.isfinite(med):
                med_1p_map[gk] = float(med)

    # open total per game (event-date join)
    def game_open_total(gk):
        gi = game_info.get(gk)
        if not gi:
            return np.nan
        pr = ev_teams.get((gi["sport"], gi["event_date"], gk))
        return open_map.get((gi["sport"], gi["event_date"], pr), np.nan)

    df["var_dist_val"] = df["game_key"].map(var_map)
    df["ttsum_basis_val"] = np.where(
        (df["sport"] == "NBA") & (df["period"] == "1H")
        & (df["mtype"].isin(["TEAMTOTAL", "TOTAL"])),
        df["game_key"].map(ttsum_map), np.nan)
    open_tot = df["game_key"].map(lambda k: game_open_total(k))
    share_val = np.full(len(df), np.nan)
    nba1h_mask = ((df["sport"] == "NBA") & (df["period"] == "1H") & (df["mtype"] == "TOTAL")).to_numpy()
    nhl1p_mask = ((df["sport"] == "NHL") & (df["period"] == "1P") & (df["mtype"] == "TOTAL")).to_numpy()
    med_1h_series = df["game_key"].map(med_1h_map).to_numpy(float)
    med_1p_series = df["game_key"].map(med_1p_map).to_numpy(float)
    ot_arr = open_tot.to_numpy(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        share_val[nba1h_mask] = med_1h_series[nba1h_mask] / ot_arr[nba1h_mask]
        share_val[nhl1p_mask] = med_1p_series[nhl1p_mask] / ot_arr[nhl1p_mask]
    df["open_share_val"] = share_val

    ctx_diag = dict(
        event_date_min=str(df["event_date"].min()), event_date_max=str(df["event_date"].max()),
        rest_coverage=float(df["rest_days"].notna().mean()),
        rest_dist={str(int(k)): int(v) for k, v in df["rest_days"].value_counts().sort_index().items() if pd.notna(k)},
        var_dist_games=int(len(var_map)), ttsum_basis_games=int(len(ttsum_map)),
        med_1h_games=int(len(med_1h_map)), med_1p_nhl_games=int(len(med_1p_map)),
        open_share_nba1h_nonnull=int(np.isfinite(share_val[nba1h_mask]).sum()),
        open_share_nhl1p_nonnull=int(np.isfinite(share_val[nhl1p_mask]).sum()),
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

    counts = dict(rest_ctx=0, tip_slot_ctx=0, variance_dist_ctx=0, tt_sum_basis_ctx=0,
                  open_share_ctx=0, boundary_nearmiss=0)

    # ------------------------------------------------------------------
    # P1 rest_ctx
    # ------------------------------------------------------------------
    for (sp, per, mt) in TARGETS:
        for side in ["YES", "NO"]:
            g0 = prim[(prim["sport"] == sp) & (prim["period"] == per)
                      & (prim["mtype"] == mt) & (prim["side"] == side)]
            for lab_col, labs, cut in [("b2b_label", ["b2b", "rest2p"], "b2b"),
                                       ("short_label", ["short", "rested"], "short")]:
                for lab in labs:
                    gg = g0[g0[lab_col] == lab]
                    key = f"{sp}|{per}|{mt}|85-90|{side}|rest_{lab}"
                    rec = add_variant("P1_rest_ctx", "rest_ctx", key, gg,
                                      note=f"schedule rest split {cut}: {lab}")
                    if rec:
                        counts["rest_ctx"] += 1
    log(f"P1 rest_ctx={counts['rest_ctx']}")

    # ------------------------------------------------------------------
    # P2 tip slot / weekend context
    # ------------------------------------------------------------------
    for (sp, per, mt) in TARGETS:
        for side in ["YES", "NO"]:
            g0 = prim[(prim["sport"] == sp) & (prim["period"] == per)
                      & (prim["mtype"] == mt) & (prim["side"] == side)]
            for lab_col, labs, cut in [("tip_label", ["early", "late"], "tip_slot"),
                                       ("weekend_label", ["weekend", "weekday"], "weekend")]:
                for lab in labs:
                    gg = g0[g0[lab_col] == lab]
                    key = f"{sp}|{per}|{mt}|85-90|{side}|{cut}_{lab}"
                    rec = add_variant("P2_tip_slot_ctx", "tip_slot_ctx", key, gg,
                                      note=f"ET tip context {cut}: {lab}")
                    if rec:
                        counts["tip_slot_ctx"] += 1
    log(f"P2 tip_slot_ctx={counts['tip_slot_ctx']}")

    # ------------------------------------------------------------------
    # P3 variance distortion context (train-median split)
    # ------------------------------------------------------------------
    var_targets = [("NBA", "1H", "TOTAL"), ("NBA", "1Q", "TOTAL"), ("NBA", "1H", "TEAMTOTAL")]
    var_thr_diag = {}
    for (sp, per, mt) in var_targets:
        g0 = prim[(prim["sport"] == sp) & (prim["period"] == per) & (prim["mtype"] == mt)]
        g0 = g0[g0["var_dist_val"].notna()]
        tr = g0[g0["et_date"] <= TRAIN_END]
        if len(tr) < 20:
            continue
        thr = float(tr["var_dist_val"].median())
        var_thr_diag[f"{sp}|{per}|{mt}"] = dict(
            train_n=int(len(tr)), train_median=thr,
            all_joined=int(len(g0)), all_n=int(len(prim[(prim["sport"] == sp) & (prim["period"] == per)
                                                         & (prim["mtype"] == mt)])))
        for side in ["YES", "NO"]:
            gs = g0[g0["side"] == side]
            for lab, mask in [("var_high", gs["var_dist_val"] >= thr),
                              ("var_low", gs["var_dist_val"] < thr)]:
                gg = gs[mask]
                key = f"{sp}|{per}|{mt}|85-90|{side}|{lab}"
                rec = add_variant("P3_variance_dist_ctx", "variance_dist_ctx", key, gg,
                                  note=f"non-sqrt(t) sigma_1H/sigma_1Q log residual thr={thr:.4f}")
                if rec:
                    counts["variance_dist_ctx"] += 1
    log(f"P3 variance_dist_ctx={counts['variance_dist_ctx']} diag={var_thr_diag}")

    # ------------------------------------------------------------------
    # P4 team-sum vs 1H TOTAL internal basis context
    # ------------------------------------------------------------------
    ttsum_targets = [("NBA", "1H", "TEAMTOTAL"), ("NBA", "1H", "TOTAL")]
    ttsum_thr_diag = {}
    for (sp, per, mt) in ttsum_targets:
        g0 = prim[(prim["sport"] == sp) & (prim["period"] == per) & (prim["mtype"] == mt)]
        g0 = g0[g0["ttsum_basis_val"].notna()]
        tr = g0[g0["et_date"] <= TRAIN_END]
        if len(tr) < 20:
            continue
        thr = float(tr["ttsum_basis_val"].median())
        ttsum_thr_diag[f"{sp}|{per}|{mt}"] = dict(
            train_n=int(len(tr)), train_median=thr, all_joined=int(len(g0)))
        for side in ["YES", "NO"]:
            gs = g0[g0["side"] == side]
            for lab, mask in [("basis_high", gs["ttsum_basis_val"] >= thr),
                              ("basis_low", gs["ttsum_basis_val"] < thr)]:
                gg = gs[mask]
                key = f"{sp}|{per}|{mt}|85-90|{side}|{lab}"
                rec = add_variant("P4_tt_sum_basis_ctx", "tt_sum_basis_ctx", key, gg,
                                  note=f"sum(home,away 1H TEAMTOTAL med)-1H TOTAL med thr={thr:.2f}")
                if rec:
                    counts["tt_sum_basis_ctx"] += 1
    log(f"P4 tt_sum_basis_ctx={counts['tt_sum_basis_ctx']} diag={ttsum_thr_diag}")

    # ------------------------------------------------------------------
    # P5 open-line share context (new cells NBA 1H TOTAL, NHL 1P TOTAL)
    # ------------------------------------------------------------------
    share_targets = [("NBA", "1H", "TOTAL"), ("NHL", "1P", "TOTAL")]
    share_thr_diag = {}
    for (sp, per, mt) in share_targets:
        g0 = prim[(prim["sport"] == sp) & (prim["period"] == per) & (prim["mtype"] == mt)]
        g0 = g0[g0["open_share_val"].notna()]
        tr = g0[g0["et_date"] <= TRAIN_END]
        if len(tr) < 20:
            continue
        thr = float(tr["open_share_val"].median())
        share_thr_diag[f"{sp}|{per}|{mt}"] = dict(
            train_n=int(len(tr)), train_median=thr, all_joined=int(len(g0)))
        for side in ["YES", "NO"]:
            gs = g0[g0["side"] == side]
            for lab, mask in [("share_high", gs["open_share_val"] >= thr),
                              ("share_low", gs["open_share_val"] < thr)]:
                gg = gs[mask]
                key = f"{sp}|{per}|{mt}|85-90|{side}|{lab}"
                rec = add_variant("P5_open_share_ctx", "open_share_ctx", key, gg,
                                  note=f"implied period median / full-game opening total thr={thr:.4f}")
                if rec:
                    counts["open_share_ctx"] += 1
    log(f"P5 open_share_ctx={counts['open_share_ctx']} diag={share_thr_diag}")

    # ------------------------------------------------------------------
    # P6 narrow boundary near-miss bands + exact inverse
    # ------------------------------------------------------------------
    for (sp, per, mt) in TARGETS:
        for side in ["YES", "NO"]:
            gbase = legs_early[(legs_early["sport"] == sp) & (legs_early["period"] == per)
                               & (legs_early["mtype"] == mt) & (legs_early["side"] == side)]
            for blab, lo, hi in NR_BANDS:
                gg = gbase[(gbase["price"] >= lo) & (gbase["price"] < hi)]
                key = f"{sp}|{per}|{mt}|{blab}|{side}|nearmiss_boundary"
                rec = add_variant("P6_boundary_nearmiss", "boundary_nearmiss", key, gg,
                                  note=f"narrow boundary near-miss band {blab} just outside 85-90")
                if rec:
                    counts["boundary_nearmiss"] += 1
    log(f"P6 boundary_nearmiss={counts['boundary_nearmiss']}")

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
    # BH over all formal new variants P1-P6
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
    # Strict walk-forward near-miss selector on P6 boundary cells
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
                    paired_date_p=pm["paired_date_p"], in_primary_bh=False, note="train-only top-8 selector",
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
        pool = prim.copy()
        pool_tr = pool[pool["et_date"] <= TRAIN_END]
        pool_oos = pool[pool["fold"] != ""]
        # features on combined
        def build_X(data, fit_stats=None):
            lprice = np.log(np.clip(data["price"].to_numpy(float), 1e-4, 1 - 1e-4)
                            / (1.0 - np.clip(data["price"].to_numpy(float), 1e-4, 1 - 1e-4)))
            lprice = (lprice - fit_stats["lp_mu"]) / fit_stats["lp_sd"]
            rest_short = (data["rest_days"].to_numpy(float) <= 2).astype(float)
            weekend = (data["weekend_label"].to_numpy() == "weekend").astype(float)
            var_z = zfit(data["var_dist_val"].to_numpy(float), fit_stats["var_raw"])
            tts_z = zfit(data["ttsum_basis_val"].to_numpy(float), fit_stats["tts_raw"])
            sh_z = zfit(data["open_share_val"].to_numpy(float), fit_stats["sh_raw"])
            X_base = np.column_stack([np.ones(len(data)), lprice])
            X_ctx = np.column_stack([np.ones(len(data)), lprice, rest_short, weekend, var_z, tts_z, sh_z])
            return X_base, X_ctx
        lp_all = np.log(np.clip(pool_tr["price"].to_numpy(float), 1e-4, 1 - 1e-4)
                        / (1.0 - np.clip(pool_tr["price"].to_numpy(float), 1e-4, 1 - 1e-4)))
        fit_stats = dict(
            lp_mu=float(np.mean(lp_all)), lp_sd=float(np.std(lp_all, ddof=1)) or 1.0,
            var_raw=pool_tr["var_dist_val"].to_numpy(float),
            tts_raw=pool_tr["ttsum_basis_val"].to_numpy(float),
            sh_raw=pool_tr["open_share_val"].to_numpy(float),
        )
        Xtr_b, Xtr_c = build_X(pool_tr, fit_stats)
        Xoo_b, Xoo_c = build_X(pool_oos, fit_stats)
        ytr = pool_tr["y"].to_numpy(float)
        yoo = pool_oos["y"].to_numpy(float)
        b0, _ = logistic_fit(Xtr_b, ytr)
        b1, cov1 = logistic_fit(Xtr_c, ytr)
        p0 = 1.0 / (1.0 + np.exp(-np.clip(Xoo_b @ b0, -30, 30)))
        p1 = 1.0 / (1.0 + np.exp(-np.clip(Xoo_c @ b1, -30, 30)))
        brier0 = float(np.mean((p0 - yoo) ** 2))
        brier1 = float(np.mean((p1 - yoo) ** 2))
        se_tt = float(np.sqrt(cov1[4, 4])) if cov1.shape[0] > 4 else float("nan")
        z_tt = float(b1[4] / se_tt) if se_tt and se_tt > 0 else float("nan")
        cal_model = dict(
            n_train=int(len(pool_tr)), n_oos=int(len(pool_oos)),
            brier_price_only=brier0, brier_price_plus_context=brier1,
            delta_brier=float(brier1 - brier0),
            context_coefs={k: float(v) for k, v in zip(
                ["intercept", "logit_price_z", "rest_short", "weekend",
                 "var_dist_z", "ttsum_basis_z", "open_share_z"], b1)},
            ttsum_basis_z=z_tt,
            ttsum_basis_p=float(2 * stats.norm.sf(abs(z_tt))) if np.isfinite(z_tt) else None,
        )
    except Exception as e:
        cal_model = dict(error=str(e))
    log(f"calibration model={cal_model}")

    formal_sorted = sorted(formal, key=lambda r: r["roi_oos"], reverse=True)
    top_oos = formal_sorted[:12]
    top_t = sorted(formal, key=lambda r: r["t_oos"], reverse=True)[:10]
    nr_formal = [r for r in formal if r["family"] == "boundary_nearmiss"]
    nr_top = sorted(nr_formal, key=lambda r: r["roi_oos"], reverse=True)[:10]

    results = dict(
        study=STUDY,
        family="1q_1h_mispricing",
        verdict="NO DEPLOYABLE EDGE" if not any(r["certified_winner"] for r in formal) else "REVIEW",
        edge=bool(any(r["certified_winner"] for r in formal)),
        deployable_fix=False,
        generated_utc=pd.Timestamp.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        guardrails=dict(
            source="research/strategy_lab/leg_selection_grid_data/periods/snapshots.json + mk_*.json (read-only)",
            real_asks_only=True, synthetic_ask_used=False, maker_roi_claim=False,
            fee="exact Kalshi taker ceil(0.07*p*(1-p)*100)/100 per contract",
            et_slate_date="loader et_date from close_time UTC -> America/New_York; context join event date via tip_ts UTC -> America/New_York",
            max_date=MAX_DATE, excluded_dates=sorted(NOV_EXCL),
            spread_filter="bid-ask <= 0.05",
            folds=[dict(id=f[0], train_end=f[1], test_start=f[2], test_end=f[3]) for f in FOLDS],
            primary_bh_family="all new P1-P6 formal variants, OOS date-cluster p-values",
            certification_rule="BH q<=0.05, OOS date-t>=3, n>=50, dates>=10, OOS ROI>0, >=2/3 positive folds, positive train ROI",
            thresholds="train-only (<=2026-11-30) medians for var_dist / ttsum_basis / open_share; deterministic pre-tip labels for rest/tip/weekend",
        ),
        data_checks=dict(
            raw_rows=int(n_raw), raw_dates=raw_dates, spread_le_5c_rows=int(len(df)),
            early_legs_rows=int(len(legs_early)),
            quote_ts_lt_tip_ts_all=bool((data_all["quote_ts"] < data_all["tip_ts"]).all()),
            bid_le_ask_all=bool((data_all["bid"] <= data_all["ask"]).all()),
            nov_28_29_rows_present=nov_rows,
            min_date=str(data_all["et_date"].min()),
            max_date=str(data_all["et_date"].max()),
        ),
        context_diagnostics=dict(join=join_diag, **ctx_diag,
                                 var_dist_thresholds=var_thr_diag,
                                 ttsum_thresholds=ttsum_thr_diag,
                                 open_share_thresholds=share_thr_diag),
        new_variant_counts=counts,
        n_formal_new_variants=len(formal),
        bh_q_le_005=int(sum(1 for r in formal if r["bh_q"] <= 0.05)),
        certified_winners=int(sum(1 for r in formal if r["certified_winner"])),
        ma01_reproduction=ma01,
        top_new_oos=top_oos,
        top_new_t=top_t,
        all_new_formal=formal_sorted,
        boundary_nearmiss_top=nr_top,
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
    lines.append(f"Formal variants: {len(formal)} | BH q<=0.05: {results['bh_q_le_005']} | "
                 f"certified winners: {results['certified_winners']}")
    lines.append(f"Counts: {counts}")
    lines.append("")
    lines.append("## Top OOS variants")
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
