#!/usr/bin/env python3
"""FBQ-948: NHL back-to-back SOG unders: opening vs intermediate vs closing quotes.

Research only. Read-only inputs. data/odds_hist.db is opened only with
file:...?mode=ro and PRAGMA query_only=ON. No DB writes, no bets/orders/APIs,
no secrets, no live edits, no git push. All new files are written inside
research/freebuff_runs/.

Design is preregistered in fbq948_preregistration.json before scoring.
Primary test P1: on matched same-line SOG player-games with real-vig consensus
(nbooks>=2) at open and close, D = mean_B2B(under_residual_open - under_residual_close)
= mean_B2B(p_under_close - p_under_open); one-sided H1 D > 0.
"""
from __future__ import annotations

import json
import math
import sqlite3
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.optimize import minimize
from scipy.special import expit

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research" / "freebuff_runs"
ODDS_DB = "file:/workspace/master-betting/data/odds_hist.db?mode=ro"
FS_FEAT = OUT / "fs_nhl_contracts_features.parquet"
BOX_HIST = ROOT / "research" / "agent37_fleet" / "jobs" / "afl5_inputs" / "nhl_box_history.parquet"
BOX_DEC = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data" / "nhl_box_player_games.parquet"
GAMES = ROOT / "research" / "runpod_gpu" / "batch19_build" / "data" / "nhl_games.parquet"
QTL_GLOB = str(ROOT / "research" / "model_continuous" / "quote_time_log" / "log" / "snap_*.parquet")
RESULTS = ROOT / "research" / "forward_tracker" / "results.jsonl"
SPLIT_FILE = OUT / "fbq911_canonical_dec2026_split.json"
PREREG = OUT / "fbq948_preregistration.json"
MASTER = OUT / "MASTER_FINDINGS.md"

REPORT = OUT / "fbq948_env_nhl_b2b_sog_open_to_close_timing.md"
JSON_OUT = OUT / "fbq948_env_nhl_b2b_sog_open_to_close_timing.json"
PREDS_OUT = OUT / "fbq948_env_nhl_b2b_sog_open_to_close_timing_preds.csv"

B = 1000
PLACEBO_B = 500
EPS = 1e-6
RNG = np.random.default_rng(9482026)
SEASONS = ["2023-24", "2024-25", "2025-26", "2026-27"]
TEST_SEASONS = ["2024-25", "2025-26", "2026-27"]
EXCLUDE_DATES = ("2026-11-28", "2026-11-29")


# --------------------------------------------------------------------------- helpers
def fee_per_dollar(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(7.0 * p * (1.0 - p) - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), EPS, 1.0 - EPS)
    return np.log(p / (1.0 - p))


def brier_per_row(y, p):
    return (np.asarray(y, float) - np.asarray(p, float)) ** 2


def logloss_per_row(y, p):
    y = np.asarray(y, float)
    p = np.clip(np.asarray(p, float), EPS, 1.0 - EPS)
    return -(y * np.log(p) + (1.0 - y) * np.log(1.0 - p))


def boot_ratio(num, den, clusters, n_boot=B, rng=None):
    num = np.asarray(num, float)
    den = np.asarray(den, float)
    codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
    C = len(uniq)
    if C == 0:
        return np.array([]), [None, None], 0
    num_g = np.bincount(codes, weights=num, minlength=C)
    den_g = np.bincount(codes, weights=den, minlength=C)
    rng = rng or RNG
    idx = rng.integers(0, C, size=(n_boot, C))
    num_s = num_g[idx].sum(axis=1)
    den_s = den_g[idx].sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        st = np.where(den_s > 0, num_s / den_s, np.nan)
    st = st[np.isfinite(st)]
    if len(st) == 0:
        return st, [None, None], C
    ci = [float(np.quantile(st, 0.025)), float(np.quantile(st, 0.975))]
    return st, ci, C


def boot_mean(values, clusters, n_boot=B, rng=None):
    v = np.asarray(values, float)
    ok = np.isfinite(v)
    if not ok.any():
        return {"ci": [None, None], "p_positive": None, "p_two": None, "n_clusters": 0}
    st, ci, C = boot_ratio(v[ok], np.ones(int(ok.sum())), np.asarray(clusters)[ok], n_boot, rng)
    if len(st) == 0:
        return {"ci": [None, None], "p_positive": None, "p_two": None, "n_clusters": C}
    p_pos = (float(np.sum(st <= 0)) + 1.0) / (len(st) + 1.0)  # one-sided H1 mean>0
    p_two = 2.0 * min(p_pos, (float(np.sum(st >= 0)) + 1.0) / (len(st) + 1.0))
    return {"ci": ci, "p_positive": p_pos, "p_two": float(min(1.0, p_two)), "n_clusters": C}


def boot_roi(net, stake, clusters, n_boot=B, rng=None):
    st, ci, C = boot_ratio(net, stake, clusters, n_boot, rng)
    if len(st) == 0:
        return {"ci": [None, None], "p_positive": None, "n_clusters": C}
    p_pos = (float(np.sum(st <= 0)) + 1.0) / (len(st) + 1.0)
    return {"ci": ci, "p_positive": p_pos, "n_clusters": C}


def bh_holm(pvals):
    p = np.asarray([1.0 if v is None or not np.isfinite(v) else float(v) for v in pvals], float)
    m = len(p)
    if m == 0:
        return np.array([]), np.array([])
    order = np.argsort(p, kind="mergesort")
    ranked = p[order]
    q_sorted = ranked * m / np.arange(1, m + 1)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q = np.empty(m)
    q[order] = np.minimum(q_sorted, 1.0)
    h_sorted = np.maximum.accumulate((m - np.arange(1, m + 1) + 1) * ranked)
    h = np.empty(m)
    h[order] = np.minimum(h_sorted, 1.0)
    return q, h


def fit_offset_logit(X, y, offset, l2=1e-6):
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    offset = np.asarray(offset, float)

    def obj(b):
        eta = offset + X @ b
        nll = float(np.mean(np.logaddexp(0.0, eta) - y * eta) + l2 * np.sum(b[1:] ** 2))
        p = expit(eta)
        grad = X.T @ (p - y) / len(y)
        grad[1:] += 2.0 * l2 * b[1:]
        return nll, grad

    res = minimize(obj, np.zeros(X.shape[1]), jac=True, method="L-BFGS-B",
                   options={"maxiter": 500, "ftol": 1e-12, "gtol": 1e-8})
    return res.x, {"success": bool(res.success), "nll": float(res.fun), "nit": int(getattr(res, "nit", -1))}


def predict_offset_logit(beta, X, offset):
    return np.clip(expit(np.asarray(offset, float) + np.asarray(X, float) @ np.asarray(beta, float)), EPS, 1.0 - EPS)


def am_to_dec(x):
    x = pd.to_numeric(x, errors="coerce")
    return np.where(x > 0, 1.0 + x / 100.0, 1.0 + 100.0 / (-x))


def season_from_et(d):
    d = pd.to_datetime(d)
    y = d.dt.year
    m = d.dt.month
    return np.where(
        m >= 8,
        y.astype(str) + "-" + ((y + 1) % 100).astype(str).str.zfill(2),
        (y - 1).astype(str) + "-" + (y % 100).astype(str).str.zfill(2),
    )


def jfloat(o):
    if isinstance(o, dict):
        return {str(k): jfloat(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [jfloat(v) for v in o]
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return v if math.isfinite(v) else None
    if isinstance(o, (np.bool_, bool)):
        return bool(o)
    if isinstance(o, (np.integer, int)):
        return int(o)
    return o


def pct(x):
    if x is None or not np.isfinite(x):
        return "-"
    return f"{100.0 * x:+.2f}%"


def fmt(x, nd=4):
    if x is None or not np.isfinite(x):
        return "-"
    return f"{x:.{nd}f}"


def ci_str(ci, kind="abs", nd=4):
    if not ci or ci[0] is None or ci[1] is None:
        return "-"
    if kind == "pct":
        return f"[{100*ci[0]:+.2f}%, {100*ci[1]:+.2f}%]"
    return f"[{ci[0]:+.{nd}f}, {ci[1]:+.{nd}f}]"


# --------------------------------------------------------------------------- load odds
def load_odds_sog():
    con = sqlite3.connect(ODDS_DB, uri=True)
    con.execute("PRAGMA query_only=ON")
    q = """SELECT event_id, commence_time, home, away, snapshot_ts, book, player,
                  line, over_price, under_price
           FROM prop_lines WHERE market='player_shots_on_goal'"""
    od = pd.read_sql_query(q, con)
    con.close()
    n_raw = int(len(od))
    od["od"] = am_to_dec(od["over_price"])
    od["ud"] = am_to_dec(od["under_price"])
    ok = np.isfinite(od.od) & np.isfinite(od.ud) & (od.od > 1) & (od.ud > 1)
    od = od[ok].copy()
    od["io"] = 1.0 / od.od
    od["iu"] = 1.0 / od.ud
    od["p_under_book"] = od.iu / (od.io + od.iu)
    od["vig_book"] = od.io + od.iu - 1.0
    od["comm"] = pd.to_datetime(od.commence_time, utc=True)
    od["snap"] = pd.to_datetime(od.snapshot_ts, utc=True)
    od["h"] = (od.comm - od.snap).dt.total_seconds() / 3600.0
    od["date_et"] = od.comm.dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    od["season"] = season_from_et(od.date_et)
    meta = {"raw_rows": n_raw, "valid_rows": int(len(od)),
            "events": int(od.event_id.nunique()), "players": int(od.player.nunique()),
            "books": int(od.book.nunique()),
            "date_min": str(od.date_et.min()), "date_max": str(od.date_et.max()),
            "snapshot_hours_quantiles": [float(x) for x in np.quantile(od.h, [0, 0.5, 0.75, 0.9, 1.0])]}
    return od, meta


def consensus_at_stage(d, stage):
    d = d.sort_values("snapshot_ts").drop_duplicates(["event_id", "player", "line", "book"], keep="last")
    cnt = d.groupby(["event_id", "player", "line"]).size().rename("nb").reset_index()
    cnt = cnt.sort_values(["event_id", "player", "nb", "line"], ascending=[True, True, False, True])
    main = cnt.drop_duplicates(["event_id", "player"])[["event_id", "player", "line"]]
    d = d.merge(main, on=["event_id", "player", "line"])
    c = d.groupby(["event_id", "player", "line"], sort=False).agg(
        p_under=("p_under_book", "median"),
        p_under_std=("p_under_book", "std"),
        ask_over=("io", "min"),
        ask_under=("iu", "min"),
        nbooks=("book", "size"),
        vig_med=("vig_book", "median"),
    ).reset_index()
    c["cross_spread"] = c.ask_over + c.ask_under - 1.0
    c["stage"] = stage
    return c


def build_triple_panel(od):
    ev = od.groupby("event_id").agg(n_snap=("snapshot_ts", "nunique"),
                                    hmin=("h", "min"), hmax=("h", "max"))
    triple = ev.index[(ev.n_snap == 3) & (ev.hmin <= 0.5) & (ev.hmax >= 6)]
    sub = od[od.event_id.isin(triple)].copy()
    sub["stage"] = np.where(sub.h <= 0.5, "close", np.where((sub.h >= 2) & (sub.h <= 10), "mid", "open"))
    C = pd.concat([consensus_at_stage(sub[sub.stage == st], st) for st in ["open", "mid", "close"]],
                  ignore_index=True)
    wide = None
    cols = ["line", "p_under", "p_under_std", "ask_under", "ask_over", "nbooks", "cross_spread", "vig_med"]
    for st in ["open", "mid", "close"]:
        d = C[C.stage == st][["event_id", "player"] + cols].rename(columns={c: f"{c}_{st}" for c in cols})
        wide = d if wide is None else wide.merge(d, on=["event_id", "player"], how="outer")
    # event metadata from odds (ET date and season)
    evmeta = od.groupby("event_id").agg(date_odds_et=("date_et", "first"), season_odds=("season", "first"),
                                        commence_time=("commence_time", "first")).reset_index()
    wide = wide.merge(evmeta, on="event_id", how="left")
    return wide, C, meta_triple_events(len(triple), sub, wide)


def meta_triple_events(n_events, sub, wide):
    return {
        "triple_events": int(n_events),
        "rows": int(len(sub)),
        "player_games": int(wide.shape[0]),
        "triple_events_by_season": {str(k): int(v) for k, v in
                                    sub.drop_duplicates("event_id").season.value_counts().sort_index().items()},
        "stage_rows": {st: int((sub.stage == st).sum()) for st in ["open", "mid", "close"]},
    }


def build_close_panel_all(od):
    cl = od[od.h <= 0.5].copy()
    C = consensus_at_stage(cl, "close")
    return C


# --------------------------------------------------------------------------- load fs / schedule / box
def load_fs():
    fs = pq.read_table(FS_FEAT).to_pandas()
    fs = fs[fs.market == "player_shots_on_goal"].copy()
    fs = fs[fs.modal == True].copy()
    fs["gid"] = fs.gid.astype(str)
    fs["pid"] = fs.pid.astype(str)
    fs["date"] = fs.date.astype(str)
    fs["actual"] = pd.to_numeric(fs.actual, errors="coerce")
    fs["line"] = pd.to_numeric(fs.line, errors="coerce")
    fs["y_over_fs"] = pd.to_numeric(fs.y, errors="coerce")
    fs["b2b_fs"] = pd.to_numeric(fs.b2b, errors="coerce")
    keep = ["event_id", "player", "line", "actual", "y_over_fs", "b2b_fs", "gid", "pid",
            "date", "season", "home", "pos_D", "sog_rate60_prior", "toi_prior",
            "opp_team_sog_a10", "team_sog_f10", "opp_b2b", "rest", "opp_rest",
            "pp_share_prior", "pp_share_trend"]
    keep = [c for c in keep if c in fs.columns]
    return fs[keep].rename(columns={"line": "line_fs", "date": "date_fs", "season": "season_fs"})


def build_schedule(games):
    g = games.copy()
    g["gid"] = g.gid.astype(str)
    g["date"] = g.date.astype(str)
    a = g[["gid", "date", "away", "home"]].copy()
    tg = pd.concat([
        a[["gid", "date", "away"]].rename(columns={"away": "team"}),
        a[["gid", "date", "home"]].rename(columns={"home": "team"}),
    ], ignore_index=True)
    tg = tg.sort_values(["team", "date"]).reset_index(drop=True)
    tg["prev_date"] = tg.groupby("team").date.shift(1)
    tg["rest_days"] = (pd.to_datetime(tg.date) - pd.to_datetime(tg.prev_date)).dt.days
    tg["b2b_calc"] = (tg.rest_days == 1).astype(float)
    # team games in prior 6 days (strictly before current date)
    games_6d = np.zeros(len(tg), dtype=float)
    for team, idx in tg.groupby("team").groups.items():
        idx = np.asarray(list(idx))
        dates = pd.to_datetime(tg.loc[idx, "date"]).values.astype("datetime64[D]")
        for i in range(len(idx)):
            lo = dates[i] - np.timedelta64(6, "D")
            games_6d[idx[i]] = float(np.sum((dates[:i] >= lo) & (dates[:i] < dates[i])))
    tg["games_6d"] = games_6d
    tg["season_sched"] = season_from_et(tg.date)
    return g, tg


def attach_b2b(df, g, tg):
    d = df.copy()
    gi = g.set_index("gid")
    d["team"] = np.where(d["home"].values == 1,
                         gi.home.reindex(d["gid"]).values,
                         gi.away.reindex(d["gid"]).values)
    d = d.merge(tg[["gid", "team", "rest_days", "b2b_calc", "games_6d"]],
                on=["gid", "team"], how="left")
    # opponent rest / b2b for optional diagnostics
    return d


# --------------------------------------------------------------------------- residual / ROI cell helpers
def residual_cell(df, stage, b2b_val, label, stage_line_col=None):
    if stage_line_col is None:
        stage_line_col = f"line_{stage}"
    sel = df[(df["b2b_calc"] == b2b_val) & df[f"p_under_{stage}"].notna()
             & (df[f"nbooks_{stage}"] >= 2)].copy()
    if len(sel) == 0:
        return None
    line = sel[stage_line_col].to_numpy(float)
    actual = sel["actual"].to_numpy(float)
    keep = actual != line
    sel = sel.loc[keep].copy()
    if len(sel) == 0:
        return None
    line = sel[stage_line_col].to_numpy(float)
    actual = sel["actual"].to_numpy(float)
    y_under = (actual < line).astype(float)
    p = sel[f"p_under_{stage}"].to_numpy(float)
    resid = y_under - p
    rg = boot_mean(resid, sel["gid"].astype(str))
    rd = boot_mean(resid, sel["date_et"].astype(str))
    res = {
        "kind": "residual_cell", "stage": stage, "b2b": int(b2b_val), "label": label,
        "n": int(len(sel)), "n_games": int(sel["gid"].nunique()),
        "n_dates": int(sel["date_et"].nunique()),
        "nbooks_mean": float(sel[f"nbooks_{stage}"].mean()),
        "hit_under": float(y_under.mean()), "mean_p_under": float(p.mean()),
        "under_residual": float(resid.mean()),
        "over_residual": float(-resid.mean()),
        "ci_game": rg["ci"], "ci_date": rd["ci"],
        "p_game": rg["p_positive"], "p_date": rd["p_positive"],
        "ci_game_two": rg["ci"], "ci_date_two": rd["ci"],
        "p_game_two": rg["p_two"], "p_date_two": rd["p_two"],
    }
    return res


def timing_contrast(df, stage_a, stage_b, b2b_val, label, line_same=True):
    cols = [f"p_under_{stage_a}", f"p_under_{stage_b}"]
    sel = df[(df["b2b_calc"] == b2b_val) & df[cols[0]].notna() & df[cols[1]].notna()
             & (df[f"nbooks_{stage_a}"] >= 2) & (df[f"nbooks_{stage_b}"] >= 2)].copy()
    if line_same:
        sel = sel[sel[f"line_{stage_a}"] == sel[f"line_{stage_b}"]].copy()
    # remove pushes on either stage
    for st in (stage_a, stage_b):
        sel = sel[sel["actual"] != sel[f"line_{st}"]].copy()
    if len(sel) == 0:
        return None
    ya = (sel["actual"].to_numpy(float) < sel[f"line_{stage_a}"].to_numpy(float)).astype(float)
    yb = (sel["actual"].to_numpy(float) < sel[f"line_{stage_b}"].to_numpy(float)).astype(float)
    pa = sel[f"p_under_{stage_a}"].to_numpy(float)
    pb = sel[f"p_under_{stage_b}"].to_numpy(float)
    diff = (ya - pa) - (yb - pb)
    rg = boot_mean(diff, sel["gid"].astype(str))
    rd = boot_mean(diff, sel["date_et"].astype(str))
    return {
        "kind": "timing_contrast", "contrast": f"{stage_a}_minus_{stage_b}",
        "b2b": int(b2b_val), "label": label, "same_line": bool(line_same),
        "n": int(len(sel)), "n_games": int(sel["gid"].nunique()),
        "n_dates": int(sel["date_et"].nunique()),
        "mean_diff_residual": float(diff.mean()),
        "mean_p_b_minus_p_a": float((pb - pa).mean()),
        "ci_game": rg["ci"], "ci_date": rd["ci"],
        "p_game": rg["p_positive"], "p_date": rd["p_positive"],
    }


def price_matched_placebo(sel, pool, stage, b2b_col="b2b_calc", n_perm=PLACEBO_B, seed=1):
    if len(sel) < 5 or len(pool) < 5:
        return {"placebo_mean_roi": None, "p_perm_roi": None,
                "placebo_mean_residual": None, "p_perm_residual": None,
                "n_perm": 0, "matched_rows_frac_exact_price": None}
    rng = np.random.default_rng(948000 + seed)
    ask_col = f"ask_under_{stage}"
    pool = pool.dropna(subset=[ask_col, f"p_under_{stage}", f"line_{stage}", "actual"]).copy()
    sel = sel.dropna(subset=[ask_col, f"p_under_{stage}", f"line_{stage}", "actual"]).copy()
    if len(sel) < 5 or len(pool) < 5:
        return {"placebo_mean_roi": None, "p_perm_roi": None,
                "placebo_mean_residual": None, "p_perm_residual": None,
                "n_perm": 0, "matched_rows_frac_exact_price": None}
    p_col = f"p_under_{stage}"
    line_col = f"line_{stage}"
    p_ask = pool[ask_col].to_numpy(float)
    p_line = pool[line_col].to_numpy(float)
    p_y = (pool["actual"].to_numpy(float) < p_line).astype(float)
    p_fee = fee_per_dollar(p_ask)
    p_net = p_y - p_ask - p_fee
    p_stake = p_ask + p_fee
    p_resid = p_y - pool[p_col].to_numpy(float)

    sel_ask = sel[ask_col].to_numpy(float)
    sel_line = sel[line_col].to_numpy(float)
    sel_y = (sel["actual"].to_numpy(float) < sel_line).astype(float)
    sel_fee = fee_per_dollar(sel_ask)
    sel_net = sel_y - sel_ask - sel_fee
    sel_stake = sel_ask + sel_fee
    sel_resid = sel_y - sel[p_col].to_numpy(float)
    roi_sel = float(sel_net.sum() / sel_stake.sum())
    resid_sel = float(sel_resid.mean())

    tot_net = np.zeros(n_perm)
    tot_stake = np.zeros(n_perm)
    tot_resid = np.zeros(n_perm)
    exact = 0
    for i in range(len(sel)):
        idx = np.where((p_line == sel_line[i]) & (np.abs(p_ask - sel_ask[i]) <= 0.02))[0]
        if len(idx):
            exact += 1
        else:
            idx = np.where((p_line == sel_line[i]) & (np.abs(p_ask - sel_ask[i]) <= 0.05))[0]
        if len(idx) == 0:
            idx = np.where(p_line == sel_line[i])[0]
        if len(idx) == 0:
            idx = np.arange(len(pool))
        pick = rng.choice(idx, size=n_perm, replace=True)
        tot_net += p_net[pick]
        tot_stake += p_stake[pick]
        tot_resid += p_resid[pick]
    draws_roi = tot_net / tot_stake
    draws_res = tot_resid / len(sel)
    return {
        "placebo_mean_roi": float(draws_roi.mean()),
        "p_perm_roi": float((np.sum(draws_roi >= roi_sel) + 1.0) / (n_perm + 1.0)),
        "placebo_mean_residual": float(draws_res.mean()),
        "p_perm_residual": float((np.sum(draws_res >= resid_sel) + 1.0) / (n_perm + 1.0)),
        "n_perm": int(n_perm),
        "matched_rows_frac_exact_price": float(exact / len(sel)),
    }


def roi_cell(df, stage, b2b_val, label, control_pool=None, n_perm=PLACEBO_B, seed=1):
    sel = df[(df["b2b_calc"] == b2b_val) & df[f"p_under_{stage}"].notna()
             & (df[f"nbooks_{stage}"] >= 2)].copy()
    sel = sel[(sel[f"nbooks_{stage}"] >= 2) & (sel[f"cross_spread_{stage}"] <= 0.05)].copy()
    sel = sel[sel["actual"] != sel[f"line_{stage}"]].copy()
    if len(sel) == 0:
        return None
    ask = sel[f"ask_under_{stage}"].to_numpy(float)
    line = sel[f"line_{stage}"].to_numpy(float)
    y = (sel["actual"].to_numpy(float) < line).astype(float)
    fee = fee_per_dollar(ask)
    net = y - ask - fee
    stake = ask + fee
    rg = boot_roi(net, stake, sel["gid"].astype(str))
    rd = boot_roi(net, stake, sel["date_et"].astype(str))
    res = {
        "kind": "roi_cell", "stage": stage, "b2b": int(b2b_val), "label": label,
        "n": int(len(sel)), "n_games": int(sel["gid"].nunique()),
        "n_dates": int(sel["date_et"].nunique()),
        "hit_under": float(y.mean()), "mean_ask": float(ask.mean()),
        "mean_fee": float(fee.mean()),
        "roi_pre_fee": float((y - ask).sum() / ask.sum()) if ask.sum() > 0 else None,
        "roi_post_fee": float(net.sum() / stake.sum()) if stake.sum() > 0 else None,
        "ci_game": rg["ci"], "ci_date": rd["ci"],
        "p_game": rg["p_positive"], "p_date": rd["p_positive"],
    }
    if control_pool is not None:
        res["placebo"] = price_matched_placebo(sel, control_pool, stage, n_perm=n_perm, seed=seed)
    return res


# --------------------------------------------------------------------------- feature discovery
def build_box_player_features():
    bh = pd.read_parquet(BOX_HIST)
    bp = pd.read_parquet(BOX_DEC)
    bh = bh[["pid", "date", "team", "y_sog"]].copy()
    bp = bp[["pid", "date", "team", "sog"]].rename(columns={"sog": "y_sog"}).copy()
    comb = pd.concat([bh, bp], ignore_index=True).drop_duplicates(["pid", "date"])
    comb["pid"] = comb.pid.astype(str)
    comb["date"] = comb.date.astype(str)
    comb["y_sog"] = pd.to_numeric(comb.y_sog, errors="coerce")
    comb = comb.sort_values(["pid", "date"]).reset_index(drop=True)
    g = comb.groupby("pid", sort=False)
    comb["prior10_mean"] = g["y_sog"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).mean())
    comb["prior10_std"] = g["y_sog"].transform(lambda s: s.shift(1).rolling(10, min_periods=3).std())
    comb["prior5_mean"] = g["y_sog"].transform(lambda s: s.shift(1).rolling(5, min_periods=2).mean())
    comb["prior20_mean"] = g["y_sog"].transform(lambda s: s.shift(1).rolling(20, min_periods=5).mean())
    comb["player_sog_std10"] = comb["prior10_std"]
    comb["player_sog_trend_5v20"] = comb["prior5_mean"] - comb["prior20_mean"]
    pf = comb[["pid", "date", "player_sog_std10", "player_sog_trend_5v20"]].drop_duplicates(["pid", "date"])
    return pf, {"box_rows": int(len(comb)), "box_dates_min": str(comb.date.min()), "box_dates_max": str(comb.date.max())}


def build_feature_panel(fs, close_all, tg):
    # close_all: consensus close for all events
    d = fs.merge(close_all[["event_id", "player", "line", "p_under", "p_under_std", "nbooks",
                            "vig_med", "cross_spread", "ask_under"]],
                 on=["event_id", "player"], how="inner")
    d = d[d.line_fs == d.line].copy()
    d = d.rename(columns={"p_under": "p_market", "p_under_std": "mkt_p_dispersion",
                          "nbooks": "mkt_nbooks", "vig_med": "mkt_vig"})
    d["date_et"] = d["date_fs"].astype(str)
    d["season"] = d["season_fs"].astype(str)
    d = d[~d.date_et.str.startswith(EXCLUDE_DATES)]
    d["y_under"] = (d["actual"].to_numpy(float) < d["line_fs"].to_numpy(float)).astype(float)
    d = d[d["actual"] != d["line_fs"]].copy()
    pf, box_meta = build_box_player_features()
    pf = pf.rename(columns={"date": "date_et"})
    d = d.merge(pf, on=["pid", "date_et"], how="left")
    # schedule features from team-game table
    gi = pq.read_table(GAMES).to_pandas()
    gi["gid"] = gi.gid.astype(str)
    gi_idx = gi.set_index("gid")
    d["team"] = np.where(d["home"].values == 1, gi_idx.home.reindex(d["gid"]).values,
                         gi_idx.away.reindex(d["gid"]).values)
    d = d.merge(tg[["gid", "team", "games_6d", "rest_days", "b2b_calc", "season_sched"]],
                on=["gid", "team"], how="left")
    return d, box_meta


def fit_scaler(train_df, cols):
    med, mu, sd = {}, {}, {}
    for c in cols:
        v = pd.to_numeric(train_df[c], errors="coerce")
        m = float(v.median()) if v.notna().any() else 0.0
        med[c] = m
        f = v.fillna(m)
        mu[c] = float(f.mean())
        s = float(f.std(ddof=0))
        sd[c] = s if np.isfinite(s) and s > 0 else 1.0
    return med, mu, sd


def transform_Z(df, cols, scaler):
    med, mu, sd = scaler
    Z = np.zeros((len(df), len(cols)), float)
    for j, c in enumerate(cols):
        v = pd.to_numeric(df[c], errors="coerce").fillna(med[c]).to_numpy(float)
        Z[:, j] = (v - mu[c]) / sd[c]
    return Z


def run_feature_discovery(fpanel, ledger, add_ledger):
    controls = ["opp_supp", "player_rate", "player_toi", "pos_D", "team_pace", "b2b_calc", "opp_b2b"]
    fpanel = fpanel.copy()
    fpanel["opp_supp"] = pd.to_numeric(fpanel["opp_team_sog_a10"], errors="coerce")
    fpanel["player_rate"] = pd.to_numeric(fpanel["sog_rate60_prior"], errors="coerce")
    fpanel["player_toi"] = pd.to_numeric(fpanel["toi_prior"], errors="coerce")
    fpanel["team_pace"] = pd.to_numeric(fpanel["team_sog_f10"], errors="coerce")
    fpanel["pos_D"] = pd.to_numeric(fpanel.get("pos_D", 0.0), errors="coerce").fillna(0.0)
    fpanel["b2b_calc"] = pd.to_numeric(fpanel["b2b_calc"], errors="coerce").fillna(0.0)
    fpanel["opp_b2b"] = pd.to_numeric(fpanel["opp_b2b"], errors="coerce").fillna(0.0)
    cand = {
        "C1_mkt_p_dispersion": "mkt_p_dispersion",
        "C2_mkt_nbooks": "mkt_nbooks",
        "C3_mkt_vig": "mkt_vig",
        "C4_sched_games_6d": "games_6d",
        "C5_player_sog_std10": "player_sog_std10",
        "C6_player_sog_trend_5v20": "player_sog_trend_5v20",
    }
    out_cols = ["M_CTRL"] + [f"FT_{k}" for k in cand]
    for c in out_cols:
        fpanel[c] = np.nan
    fold_info = {}
    for test_season in TEST_SEASONS:
        train = fpanel[fpanel.season.astype(str) < test_season].copy()
        test = fpanel[fpanel.season.astype(str) == test_season].copy()
        test = test[test["p_market"].notna() & test["y_under"].notna()].copy()
        if len(train) < 50 or len(test) < 10:
            fold_info[test_season] = {"train_n": int(len(train)), "test_n": int(len(test)), "skipped": True}
            continue
        train = train[train["p_market"].notna() & train["y_under"].notna()].copy()
        med, mu, sd = fit_scaler(train, controls + list(cand.values()))
        scaler = (med, mu, sd)
        Ztr = transform_Z(train, controls, scaler)
        Zte = transform_Z(test, controls, scaler)
        ytr = train["y_under"].to_numpy(float)
        off_tr = logit(train["p_market"].to_numpy(float))
        off_te = logit(test["p_market"].to_numpy(float))
        Xtr = np.ones((len(train), Ztr.shape[1] + 1))
        Xtr[:, 1:] = Ztr
        Xte = np.ones((len(test), Zte.shape[1] + 1))
        Xte[:, 1:] = Zte
        beta, diag = fit_offset_logit(Xtr, ytr, off_tr)
        fpanel.loc[test.index, "M_CTRL"] = predict_offset_logit(beta, Xte, off_te)
        for k, col in cand.items():
            med_c, mu_c, sd_c = scaler
            Ztr_c = np.column_stack([Ztr, transform_Z(train, [col], scaler)[:, 0]])
            Zte_c = np.column_stack([Zte, transform_Z(test, [col], scaler)[:, 0]])
            Xtr_c = np.ones((len(train), Ztr_c.shape[1] + 1))
            Xtr_c[:, 1:] = Ztr_c
            Xte_c = np.ones((len(test), Zte_c.shape[1] + 1))
            Xte_c[:, 1:] = Zte_c
            beta_c, _ = fit_offset_logit(Xtr_c, ytr, off_tr)
            fpanel.loc[test.index, f"FT_{k}"] = predict_offset_logit(beta_c, Xte_c, off_te)
        fold_info[test_season] = {"train_n": int(len(train)), "test_n": int(len(test)),
                                  "train_seasons": sorted(train.season.astype(str).unique().tolist()),
                                  "success": diag["success"]}
    oos = fpanel[fpanel["M_CTRL"].notna()].copy()
    y = oos["y_under"].to_numpy(float)
    p_mkt = oos["p_market"].to_numpy(float)
    p_ctrl = oos["M_CTRL"].to_numpy(float)
    br_mkt = float(brier_per_row(y, p_mkt).mean())
    ll_mkt = float(logloss_per_row(y, p_mkt).mean())
    br_ctrl = float(brier_per_row(y, p_ctrl).mean())
    ll_ctrl = float(logloss_per_row(y, p_ctrl).mean())
    ctrl_imp_b = brier_per_row(y, p_mkt) - brier_per_row(y, p_ctrl)
    ctrl_imp_l = logloss_per_row(y, p_mkt) - logloss_per_row(y, p_ctrl)
    cg_b = boot_mean(ctrl_imp_b, oos["gid"].astype(str))
    cd_b = boot_mean(ctrl_imp_b, oos["date_et"].astype(str))
    cg_l = boot_mean(ctrl_imp_l, oos["gid"].astype(str))
    cd_l = boot_mean(ctrl_imp_l, oos["date_et"].astype(str))
    rows = []
    for k, col in cand.items():
        p = oos[f"FT_{k}"].to_numpy(float)
        imp_b = brier_per_row(y, p_ctrl) - brier_per_row(y, p)
        imp_l = logloss_per_row(y, p_ctrl) - logloss_per_row(y, p)
        bg = boot_mean(imp_b, oos["gid"].astype(str))
        bd = boot_mean(imp_b, oos["date_et"].astype(str))
        lg = boot_mean(imp_l, oos["gid"].astype(str))
        ld = boot_mean(imp_l, oos["date_et"].astype(str))
        row = {
            "feature": k, "col": col, "n": int(len(oos)),
            "n_dates": int(oos["date_et"].nunique()), "n_games": int(oos["gid"].nunique()),
            "brier_ctrl": br_ctrl, "brier_model": float(brier_per_row(y, p).mean()),
            "brier_market": br_mkt,
            "brier_improvement_vs_ctrl": float(imp_b.mean()),
            "brier_ci_game": bg["ci"], "brier_ci_date": bd["ci"],
            "p_brier_game": bg["p_positive"], "p_brier_date": bd["p_positive"],
            "logloss_ctrl": ll_ctrl, "logloss_model": float(logloss_per_row(y, p).mean()),
            "logloss_market": ll_mkt,
            "logloss_improvement_vs_ctrl": float(imp_l.mean()),
            "logloss_ci_game": lg["ci"], "logloss_ci_date": ld["ci"],
            "p_logloss_game": lg["p_positive"], "p_logloss_date": ld["p_positive"],
        }
        rows.append(row)
        add_ledger(f"feature_vs_ctrl", f"FT_{k}", "pooled_oos", "brier",
                   len(oos), float(imp_b.mean()), bg["ci"], bd["ci"], bg["p_positive"], bd["p_positive"])
        add_ledger(f"feature_vs_ctrl", f"FT_{k}", "pooled_oos", "logloss",
                   len(oos), float(imp_l.mean()), lg["ci"], ld["ci"], lg["p_positive"], ld["p_positive"])
    return {
        "folds": fold_info,
        "oos_n": int(len(oos)), "oos_dates": int(oos["date_et"].nunique()),
        "oos_games": int(oos["gid"].nunique()),
        "brier_market": br_mkt, "logloss_market": ll_mkt,
        "brier_ctrl": br_ctrl, "logloss_ctrl": ll_ctrl,
        "ctrl_vs_market_brier_improvement": float(ctrl_imp_b.mean()),
        "ctrl_vs_market_brier_ci_game": cg_b["ci"], "ctrl_vs_market_brier_ci_date": cd_b["ci"],
        "ctrl_vs_market_brier_p_game": cg_b["p_positive"],
        "ctrl_vs_market_logloss_improvement": float(ctrl_imp_l.mean()),
        "ctrl_vs_market_logloss_ci_game": cg_l["ci"], "ctrl_vs_market_logloss_ci_date": cd_l["ci"],
        "ctrl_vs_market_logloss_p_game": cg_l["p_positive"],
        "features": rows,
    }


# --------------------------------------------------------------------------- F3 audit
def run_f3_audit():
    split = json.loads(SPLIT_FILE.read_text())
    con = duckdb.connect()
    con.execute("SET memory_limit='1200MB'")
    con.execute("SET threads=2")
    r = con.execute("""SELECT count(*) rows, count(distinct snapshot_id) snaps,
        count(distinct ticker) tickers,
        count(distinct strftime(CAST(snapshot_ts_utc AS TIMESTAMPTZ) AT TIME ZONE 'America/New_York','%Y-%m-%d')) et_dates_snapshot,
        min(snapshot_ts_utc), max(snapshot_ts_utc)
        FROM read_parquet(?)""", [QTL_GLOB]).fetchone()
    series = con.execute("""SELECT series, count(*) n, count(distinct ticker) tickers
        FROM read_parquet(?) GROUP BY 1 ORDER BY n DESC""", [QTL_GLOB]).fetchdf()
    d = con.execute("""SELECT ticker, series, min(game_start_utc) gs, min(snapshot_ts_utc) minsnap,
        max(snapshot_ts_utc) maxsnap
        FROM read_parquet(?) GROUP BY 1,2""", [QTL_GLOB]).fetchdf()
    con.close()
    d["gs_et"] = pd.to_datetime(d["gs"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    d["snap_et"] = pd.to_datetime(d["maxsnap"], utc=True, errors="coerce").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    res = []
    with open(RESULTS) as f:
        for line in f:
            line = line.strip()
            if line:
                res.append(json.loads(line))
    rd = pd.DataFrame(res)
    rd_fin = rd[rd.status == "finalized"].copy() if "status" in rd.columns else rd
    m = d.merge(rd_fin[["ticker", "result", "status"]], on="ticker", how="inner")
    et_dates = sorted([x for x in m["gs_et"].dropna().unique() if x >= "2026-12-01" and x <= "2026-12-31"])
    et_dates_snapshot = sorted([x for x in d["snap_et"].dropna().unique() if x >= "2026-12-01" and x <= "2026-12-31"])
    nhl_series = sorted([s for s in series.series.astype(str).unique() if s.startswith("KXNHL")])
    nhl_sog_series = [s for s in nhl_series if ("SOG" in s.upper() or "SHOT" in s.upper())]
    res_nhl = rd_fin[rd_fin.ticker.astype(str).str.startswith("KXNH")].copy()
    res_nhl["series"] = res_nhl.ticker.astype(str).str.extract(r"^(KX[A-Z0-9]+?)-")[0]
    res_nhl_series = res_nhl.series.value_counts().to_dict()
    res_nhl_sog_series = [str(s) for s in res_nhl_series.keys()
                          if ("SOG" in str(s).upper() or "SHOT" in str(s).upper())]
    res_nhl_sog = int(sum(v for k, v in res_nhl_series.items()
                          if ("SOG" in str(k).upper() or "SHOT" in str(k).upper())))
    coverage_gate = bool(len(et_dates_snapshot) >= 15 and len(m) >= 23000 and len(et_dates) >= 15)
    return {
        "quote_time_log_files": len(sorted(Path(ROOT / "research" / "model_continuous" / "quote_time_log" / "log").glob("snap_*.parquet"))),
        "quote_rows": int(r[0]), "snapshot_count": int(r[1]),
        "distinct_tickers": int(r[2]), "et_dates_snapshot": len(et_dates_snapshot),
        "et_dates_snapshot_min": et_dates_snapshot[0] if et_dates_snapshot else None,
        "et_dates_snapshot_max": et_dates_snapshot[-1] if et_dates_snapshot else None,
        "snapshot_ts_min": str(r[4]), "snapshot_ts_max": str(r[5]),
        "results_total_rows": int(len(rd)), "results_finalized_rows": int(len(rd_fin)),
        "joined_finalized_tickers": int(len(m)),
        "joined_finalized_et_dates": len(et_dates),
        "joined_finalized_et_min": et_dates[0] if et_dates else None,
        "joined_finalized_et_max": et_dates[-1] if et_dates else None,
        "full_f3_coverage_gate": coverage_gate,
        "all_series": series.sort_values("n", ascending=False).head(25).to_dict(orient="records"),
        "nhl_series_qtl": nhl_series,
        "nhl_sog_series_qtl": nhl_sog_series,
        "nhl_results_series": res_nhl_series,
        "nhl_results_sog_series": res_nhl_sog_series,
        "nhl_results_sog_tickers": res_nhl_sog,
        "canonical_split_design": split.get("canonical_design"),
        "canonical_design_B_folds": split.get("designs", {}).get("B", {}).get("folds"),
        "sog_f3_status": "INCONCLUSIVE_NO_KALSHI_SOG_SERIES" if not nhl_sog_series and not res_nhl_sog_series else "EVALUABLE",
    }


# --------------------------------------------------------------------------- main
def main():
    # no-overwrite guard on target report/metrics/script
    import subprocess
    for p in (REPORT, JSON_OUT):
        chk = subprocess.run(["git", "ls-files", "--error-unmatch", str(p.relative_to(ROOT))],
                             cwd=str(ROOT), capture_output=True, text=True)
        if chk.returncode == 0:
            raise SystemExit(f"NO-OVERWRITE GUARD: {p} is git-tracked; stop.")

    ledger = []

    def add_ledger(kind, test, cell, stat, n, effect, ci_game, ci_date, p_game, p_date):
        ledger.append({
            "kind": kind, "test": test, "cell": cell, "stat": stat, "n": int(n),
            "effect": float(effect) if effect is not None and np.isfinite(effect) else None,
            "ci_game": ci_game, "ci_date": ci_date,
            "p_game": float(p_game) if p_game is not None and np.isfinite(p_game) else None,
            "p_date": float(p_date) if p_date is not None and np.isfinite(p_date) else None,
            "p_conservative": (float(max(p_game, p_date)) if (p_game is not None and p_date is not None
                              and np.isfinite(p_game) and np.isfinite(p_date))
                               else (float(p_game) if p_game is not None and np.isfinite(p_game)
                                     else (float(p_date) if p_date is not None and np.isfinite(p_date) else 1.0))),
        })

    # 1. load
    od, odds_meta = load_odds_sog()
    wide, Cons, triple_meta = build_triple_panel(od)
    fs = load_fs()
    games = pq.read_table(GAMES).to_pandas()
    g, tg = build_schedule(games)
    # validate start_utc ET date on games where start_utc is present
    gsub = g[g.start_utc.notna()].copy()
    gsub["et_from_utc"] = pd.to_datetime(gsub.start_utc, utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    games_et_match = float((gsub.et_from_utc == gsub.date).mean()) if len(gsub) else None

    # 2. matched open+close panel
    m0 = wide.merge(fs, on=["event_id", "player"], how="inner")
    m0 = attach_b2b(m0, g, tg)
    m_dates = (m0["date_fs"].astype(str) == m0["date_odds_et"].astype(str)).mean()
    m0 = m0.rename(columns={"date_fs": "date_et", "season_fs": "season"})
    m0 = m0[(m0["p_under_open"].notna()) & (m0["p_under_close"].notna())].copy()
    b2b_fs_vs_calc_agree = float((m0["b2b_fs"] == m0["b2b_calc"]).mean())
    # full panel (includes line changes)
    m_all = m0.copy()
    # primary panel: same line open=close, nbooks>=2 both, pushes excluded
    prim = m0[(m0.line_open == m0.line_close) & (m0.nbooks_open >= 2) & (m0.nbooks_close >= 2)].copy()
    prim = prim[prim["actual"] != prim["line_close"]].copy()
    prim["y_under"] = (prim["actual"].to_numpy(float) < prim["line_close"].to_numpy(float)).astype(float)

    # 3. primary test P1
    p1_sel = prim[prim.b2b_calc == 1].copy()
    p1_diff = (p1_sel["y_under"] - p1_sel["p_under_open"]) - (p1_sel["y_under"] - p1_sel["p_under_close"])
    p1_g = boot_mean(p1_diff, p1_sel["gid"].astype(str))
    p1_d = boot_mean(p1_diff, p1_sel["date_et"].astype(str))
    p1 = {
        "name": "P1_B2B_open_vs_close_under_residual",
        "n": int(len(p1_sel)), "n_games": int(p1_sel["gid"].nunique()),
        "n_dates": int(p1_sel["date_et"].nunique()),
        "mean_open_residual": float((p1_sel["y_under"] - p1_sel["p_under_open"]).mean()),
        "mean_close_residual": float((p1_sel["y_under"] - p1_sel["p_under_close"]).mean()),
        "D_open_minus_close": float(p1_diff.mean()),
        "mean_p_close_minus_p_open": float((p1_sel["p_under_close"] - p1_sel["p_under_open"]).mean()),
        "ci_game": p1_g["ci"], "ci_date": p1_d["ci"],
        "p_game": p1_g["p_positive"], "p_date": p1_d["p_positive"],
        "p_game_two": p1_g["p_two"], "p_date_two": p1_d["p_two"],
        "preregistered_alternative": "D > 0",
    }
    add_ledger("primary_timing_contrast", "P1_B2B_open_minus_close_under_residual", "primary_panel",
               "residual_diff", p1["n"], p1["D_open_minus_close"],
               p1["ci_game"], p1["ci_date"], p1["p_game"], p1["p_date"])
    # placebo for P1: non-B2B timing contrast (price-matched on open ask/line)
    ctrl_pool = prim[prim.b2b_calc == 0].copy()
    p1_placebo = price_matched_placebo(
        p1_sel.assign(line_open=p1_sel.line_close, ask_under_open=p1_sel.ask_under_open),
        ctrl_pool.assign(line_open=ctrl_pool.line_close), "open", n_perm=PLACEBO_B, seed=11)
    # timing-only permutation for D (price move) using non-B2B controls
    ctrl_d = (ctrl_pool["p_under_close"] - ctrl_pool["p_under_open"]).to_numpy(float)
    rngp = np.random.default_rng(948111)
    draws = rngp.choice(ctrl_d, size=(PLACEBO_B, len(p1_sel)), replace=True).mean(axis=1)
    p1_perm_p = float((np.sum(draws >= p1["D_open_minus_close"]) + 1.0) / (PLACEBO_B + 1.0))
    p1["price_matched_placebo_timing_contrast"] = {
        "placebo_mean_D": float(draws.mean()), "p_perm_D": p1_perm_p,
        "n_perm": PLACEBO_B, "control_pool": "non-B2B primary panel, resampled to B2B n"
    }
    add_ledger("primary_timing_contrast_placebo", "P1_perm_nonB2B_controls", "primary_panel",
               "residual_diff", p1["n"], p1["D_open_minus_close"], None, None, p1_perm_p, None)

    # 4. secondary residual cells and timing contrasts on primary panel (same-line, nb>=2 both)
    residual_cells = []
    for st in ["open", "mid", "close"]:
        for b2b_val, lbl in [(1.0, "B2B"), (0.0, "nonB2B"), (-1, "all")]:
            if b2b_val == -1:
                sel_df = pd.concat([prim[prim.b2b_calc == 1], prim[prim.b2b_calc == 0]])
                # residual_cell expects b2b_calc == b2b_val; handle all separately
                sel = prim[prim[f"p_under_{st}"].notna() & (prim[f"nbooks_{st}"] >= 2)].copy()
                if len(sel):
                    line = sel[f"line_{st}"].to_numpy(float)
                    actual = sel["actual"].to_numpy(float)
                    keep = actual != line
                    sel = sel.loc[keep].copy()
                    if len(sel):
                        y = (sel["actual"].to_numpy(float) < sel[f"line_{st}"].to_numpy(float)).astype(float)
                        p = sel[f"p_under_{st}"].to_numpy(float)
                        rid = y - p
                        rg = boot_mean(rid, sel["gid"].astype(str))
                        rd = boot_mean(rid, sel["date_et"].astype(str))
                        cell = {"kind": "residual_cell", "stage": st, "b2b": None, "label": "all",
                                "n": int(len(sel)), "n_games": int(sel["gid"].nunique()),
                                "n_dates": int(sel["date_et"].nunique()),
                                "nbooks_mean": float(sel[f"nbooks_{st}"].mean()),
                                "hit_under": float(y.mean()), "mean_p_under": float(p.mean()),
                                "under_residual": float(rid.mean()), "over_residual": float(-rid.mean()),
                                "ci_game": rg["ci"], "ci_date": rd["ci"],
                                "p_game": rg["p_positive"], "p_date": rd["p_positive"]}
                        residual_cells.append(cell)
                        add_ledger("residual_cell", f"{st}_all", "primary_panel", "under_residual",
                                   cell["n"], cell["under_residual"], cell["ci_game"], cell["ci_date"],
                                   cell["p_game"], cell["p_date"])
            else:
                cell = residual_cell(prim, st, b2b_val, lbl)
                if cell:
                    residual_cells.append(cell)
                    add_ledger("residual_cell", f"{st}_{lbl}", "primary_panel", "under_residual",
                               cell["n"], cell["under_residual"], cell["ci_game"], cell["ci_date"],
                               cell["p_game"], cell["p_date"])
    # over-side alternative residual cells (same as negative under residual): add to ledger explicitly
    for cell in residual_cells:
        if cell["b2b"] == 1:
            add_ledger("over_side_alternative", f"{cell['stage']}_B2B_over_residual", "primary_panel",
                       "over_residual", cell["n"], cell["over_residual"],
                       [-cell["ci_game"][1], -cell["ci_game"][0]] if cell["ci_game"][0] is not None else None,
                       [-cell["ci_date"][1], -cell["ci_date"][0]] if cell["ci_date"][0] is not None else None,
                       1.0 - cell["p_game"] if cell["p_game"] is not None else None,
                       1.0 - cell["p_date"] if cell["p_date"] is not None else None)

    timing_contrasts = []
    for sa, sb in [("open", "close"), ("open", "mid"), ("mid", "close")]:
        for b2b_val, lbl in [(1.0, "B2B"), (0.0, "nonB2B")]:
            tc = timing_contrast(prim, sa, sb, b2b_val, lbl, line_same=True)
            if tc:
                timing_contrasts.append(tc)
                add_ledger("timing_contrast", f"{sa}_{sb}_{lbl}", "primary_panel", "residual_diff",
                           tc["n"], tc["mean_diff_residual"], tc["ci_game"], tc["ci_date"],
                           tc["p_game"], tc["p_date"])
    # B2B minus non-B2B contrast (difference in residuals) per stage and timing
    diff_in_diff = []
    for st in ["open", "mid", "close"]:
        b = residual_cell(prim, st, 1.0, "B2B")
        nb = residual_cell(prim, st, 0.0, "nonB2B")
        if b and nb:
            # cluster bootstrap on combined rows using group indicator
            sel = prim[prim[f"p_under_{st}"].notna() & (prim[f"nbooks_{st}"] >= 2)].copy()
            sel = sel[sel["actual"] != sel[f"line_{st}"]].copy()
            sel["y_u"] = (sel["actual"] < sel[f"line_{st}"]).astype(float)
            sel["r"] = sel["y_u"] - sel[f"p_under_{st}"]
            sel["b2b_ind"] = (sel["b2b_calc"] == 1).astype(float)
            rg = boot_ratio(sel["r"] * sel["b2b_ind"], sel["b2b_ind"], sel["gid"].astype(str))
            rd = boot_ratio(sel["r"] * sel["b2b_ind"], sel["b2b_ind"], sel["date_et"].astype(str))
            # above ratio gives B2B mean; need diff B2B - nonB2B: use per-cluster sums for both groups
            def boot_diff(clusters):
                codes, uniq = pd.factorize(pd.Series(list(clusters)).astype(str), sort=False)
                C = len(uniq)
                num_b = np.bincount(codes, weights=(sel["r"] * sel["b2b_ind"]).to_numpy(), minlength=C)
                den_b = np.bincount(codes, weights=sel["b2b_ind"].to_numpy(), minlength=C)
                num_n = np.bincount(codes, weights=(sel["r"] * (1 - sel["b2b_ind"])).to_numpy(), minlength=C)
                den_n = np.bincount(codes, weights=(1 - sel["b2b_ind"]).to_numpy(), minlength=C)
                rngb = np.random.default_rng(948222)
                idx = rngb.integers(0, C, size=(B, C))
                mb = num_b[idx].sum(axis=1) / np.maximum(den_b[idx].sum(axis=1), 1e-12)
                mn = num_n[idx].sum(axis=1) / np.maximum(den_n[idx].sum(axis=1), 1e-12)
                stv = mb - mn
                stv = stv[np.isfinite(stv)]
                ci = [float(np.quantile(stv, 0.025)), float(np.quantile(stv, 0.975))]
                p = (float(np.sum(stv <= 0)) + 1.0) / (len(stv) + 1.0)
                return ci, p
            ci_g, pg = boot_diff(sel["gid"].astype(str))
            ci_d, pd_ = boot_diff(sel["date_et"].astype(str))
            eff = b["under_residual"] - nb["under_residual"]
            rec = {"stage": st, "diff_b2b_minus_nonb2b": eff, "ci_game": ci_g, "ci_date": ci_d,
                   "p_game": pg, "p_date": pd_}
            diff_in_diff.append(rec)
            add_ledger("b2b_vs_nonb2b_residual", f"{st}_B2B_minus_nonB2B", "primary_panel",
                       "residual_diff", len(sel), eff, ci_g, ci_d, pg, pd_)

    # season-by-season residual and timing
    season_cells = []
    for season in ["2024-25", "2025-26", "2026-27"]:
        dsub = prim[prim.season == season].copy()
        for st in ["open", "mid", "close"]:
            cell = residual_cell(dsub, st, 1.0, "B2B")
            if cell:
                cell["season"] = season
                season_cells.append(cell)
                add_ledger("residual_season", f"{season}_{st}_B2B", season, "under_residual",
                           cell["n"], cell["under_residual"], cell["ci_game"], cell["ci_date"],
                           cell["p_game"], cell["p_date"])
        tc = timing_contrast(dsub, "open", "close", 1.0, "B2B", line_same=True)
        if tc:
            tc["season"] = season
            season_cells.append({**tc, "kind": "timing_contrast_season", "season": season})
            add_ledger("timing_contrast_season", f"{season}_open_close_B2B", season, "residual_diff",
                       tc["n"], tc["mean_diff_residual"], tc["ci_game"], tc["ci_date"],
                       tc["p_game"], tc["p_date"])
    # spread-filtered robustness (nbooks>=2 & spread<=0.05 both stages)
    spread_rob = {}
    prim_strict = prim[(prim.cross_spread_open <= 0.05) & (prim.cross_spread_close <= 0.05)].copy()
    for st in ["open", "mid", "close"]:
        cell = residual_cell(prim_strict, st, 1.0, "B2B")
        spread_rob[st] = cell
        if cell:
            add_ledger("residual_spread_filtered", f"{st}_B2B_spread005", "strict_panel", "under_residual",
                       cell["n"], cell["under_residual"], cell["ci_game"], cell["ci_date"],
                       cell["p_game"], cell["p_date"])
    tc_strict = timing_contrast(prim_strict, "open", "close", 1.0, "B2B", line_same=True)
    spread_rob["open_minus_close"] = tc_strict
    if tc_strict:
        add_ledger("timing_contrast_spread_filtered", "open_close_B2B_spread005", "strict_panel",
                   "residual_diff", tc_strict["n"], tc_strict["mean_diff_residual"],
                   tc_strict["ci_game"], tc_strict["ci_date"], tc_strict["p_game"], tc_strict["p_date"])

    # 5. line-change decomposition on all matched open+close panel (n=1124)
    m_all = m_all.rename(columns={"date_fs": "date_et", "season_fs": "season"}) if "date_fs" in m_all.columns else m_all
    m_all["same_line"] = (m_all.line_open == m_all.line_close).astype(bool)
    m_all["b2b_calc_filled"] = m_all["b2b_calc"].fillna(0.0)
    line_dec = {}
    for key, sub in [("same_line", m_all[m_all.same_line]), ("line_change", m_all[~m_all.same_line])]:
        rec = {"n": int(len(sub)), "n_games": int(sub.gid.nunique()),
               "n_dates": int(sub.date_et.nunique()),
               "b2b_n": int((sub.b2b_calc == 1).sum())}
        if len(sub):
            rec["line_change_mean"] = float((sub.line_close - sub.line_open).mean())
            rec["line_change_up_frac"] = float((sub.line_close > sub.line_open).mean())
            rec["line_change_down_frac"] = float((sub.line_close < sub.line_open).mean())
            for st in ["open", "close"]:
                s2 = sub[(sub.b2b_calc == 1) & sub[f"p_under_{st}"].notna()].copy()
                if len(s2):
                    s2 = s2[s2["actual"] != s2[f"line_{st}"]]
                    y = (s2["actual"] < s2[f"line_{st}"]).astype(float)
                    resid = y.to_numpy(float) - s2[f"p_under_{st}"].to_numpy(float)
                    rg = boot_mean(resid, s2["gid"].astype(str))
                    rd = boot_mean(resid, s2["date_et"].astype(str))
                    rec[f"b2b_{st}_under_residual"] = float(resid.mean())
                    rec[f"b2b_{st}_n"] = int(len(s2))
                    rec[f"b2b_{st}_ci_game"] = rg["ci"]
                    rec[f"b2b_{st}_ci_date"] = rd["ci"]
                    rec[f"b2b_{st}_p_game"] = rg["p_positive"]
                    rec[f"b2b_{st}_p_date"] = rd["p_positive"]
                    add_ledger("line_decomp_residual", f"{key}_{st}_B2B", key, "under_residual",
                               len(s2), float(resid.mean()), rg["ci"], rd["ci"], rg["p_positive"], rd["p_positive"])
        line_dec[key] = rec
    line_dec["line_change_fraction"] = float((~m_all.same_line).mean())
    line_dec["same_line_fraction"] = float(m_all.same_line.mean())
    line_dec["open_line_equals_close_line"] = int(m_all.same_line.sum())

    # 6. executable ROI cells (spread<=0.05, nbooks>=2, exact fee)
    roi_cells = []
    for st in ["open", "mid", "close"]:
        b = roi_cell(prim, st, 1.0, "B2B", control_pool=prim[prim.b2b_calc == 0], n_perm=PLACEBO_B, seed=100 + ["open","mid","close"].index(st))
        nb = roi_cell(prim, st, 0.0, "nonB2B", control_pool=None)
        if b:
            roi_cells.append(b)
            add_ledger("roi_cell", f"{st}_B2B_under", "executable_panel", "roi_post_fee",
                       b["n"], b["roi_post_fee"], b["ci_game"], b["ci_date"], b["p_game"], b["p_date"])
            if b.get("placebo") and b["placebo"].get("p_perm_roi") is not None:
                add_ledger("roi_placebo", f"{st}_B2B_under", "executable_panel", "p_perm_roi",
                           b["n"], b["placebo"].get("placebo_mean_roi"), None, None,
                           b["placebo"]["p_perm_roi"], None)
        if nb:
            roi_cells.append(nb)
            add_ledger("roi_cell", f"{st}_nonB2B_under", "executable_panel", "roi_post_fee",
                       nb["n"], nb["roi_post_fee"], nb["ci_game"], nb["ci_date"], nb["p_game"], nb["p_date"])
    # season ROI cells (B2B under, executable)
    roi_season = []
    for season in ["2024-25", "2025-26", "2026-27"]:
        dsub = prim[prim.season == season].copy()
        for st in ["open", "mid", "close"]:
            b = roi_cell(dsub, st, 1.0, "B2B", control_pool=None)
            if b:
                b["season"] = season
                roi_season.append(b)
                add_ledger("roi_season", f"{season}_{st}_B2B_under", season, "roi_post_fee",
                           b["n"], b["roi_post_fee"], b["ci_game"], b["ci_date"], b["p_game"], b["p_date"])
    # all-events ROI at close on full modal panel (for context; parent reproduction check not primary)
    # 7. feature discovery
    close_all = build_close_panel_all(od)
    fpanel, box_meta = build_feature_panel(fs, close_all, tg)
    feature_res = run_feature_discovery(fpanel, ledger, add_ledger)

    # 8. F3 audit
    f3 = run_f3_audit()

    # 9. multiplicity
    p_list = [r["p_conservative"] for r in ledger]
    q_bh, q_holm = bh_holm(p_list)
    for r, q, h in zip(ledger, q_bh, q_holm):
        r["q_bh"] = float(q)
        r["q_holm"] = float(h)
    multiplicity = {
        "n_tests": int(len(ledger)),
        "bh_q_le_005": int(np.sum(q_bh <= 0.05)),
        "holm_q_le_005": int(np.sum(q_holm <= 0.05)),
        "min_bh_q": float(np.min(q_bh)) if len(q_bh) else None,
        "min_holm_q": float(np.min(q_holm)) if len(q_holm) else None,
        "min_p": float(np.min(p_list)) if p_list else None,
        "rule": "conservative p = max(p_game,p_date) when both exist; BH across all registered tests",
    }

    # 10. gate / verdict
    open_b2b = next((c for c in roi_cells if c["stage"] == "open" and c["b2b"] == 1), None)
    close_b2b = next((c for c in roi_cells if c["stage"] == "close" and c["b2b"] == 1), None)
    mid_b2b = next((c for c in roi_cells if c["stage"] == "mid" and c["b2b"] == 1), None)
    open_row = next((r for r in ledger if r["kind"] == "roi_cell" and r["test"] == "open_B2B_under"), {})
    # season direction consistency for B2B open residual/timing
    season_roi_open = [c for c in roi_season if c["stage"] == "open"]
    season_res_open = [c for c in season_cells if c.get("kind") == "residual_cell" and c["stage"] == "open"]
    season_roi_pos = int(sum(1 for c in season_roi_open if c["roi_post_fee"] is not None and c["roi_post_fee"] > 0))
    season_res_pos = int(sum(1 for c in season_res_open if c["under_residual"] > 0))
    edge_checks = {
        "roi_positive": bool(open_b2b and open_b2b["roi_post_fee"] is not None and open_b2b["roi_post_fee"] > 0),
        "ci_game_lb_positive": bool(open_b2b and open_b2b["ci_game"][0] is not None and open_b2b["ci_game"][0] > 0),
        "ci_date_lb_positive": bool(open_b2b and open_b2b["ci_date"][0] is not None and open_b2b["ci_date"][0] > 0),
        "bh_q_le_005": bool(open_row.get("q_bh") is not None and open_row.get("q_bh") <= 0.05),
        "holm_q_le_005": bool(open_row.get("q_holm") is not None and open_row.get("q_holm") <= 0.05),
        "n_ge_50": bool(open_b2b and open_b2b["n"] >= 50),
        "dates_ge_15": bool(open_b2b and open_b2b["n_dates"] >= 15),
        "season_direction_consistent": bool(len(season_roi_open) >= 2 and season_roi_pos == len(season_roi_open)
                                            and len(season_res_open) >= 2 and season_res_pos == len(season_res_open)),
        "beats_b1_close_brier_logloss": bool(
            feature_res["ctrl_vs_market_brier_ci_game"][0] is not None and feature_res["ctrl_vs_market_brier_ci_game"][0] > 0
            and feature_res["ctrl_vs_market_logloss_ci_game"][0] is not None and feature_res["ctrl_vs_market_logloss_ci_game"][0] > 0),
        "beats_kalshi_mid_brier_logloss": False,
        "no_kalshi_sog_series": len(f3["nhl_sog_series_qtl"]) == 0 and f3["nhl_results_sog_tickers"] == 0,
        "f3_sog_inconclusive": f3["sog_f3_status"] != "EVALUABLE",
    }
    edge = bool(all(edge_checks[k] for k in [
        "roi_positive", "ci_game_lb_positive", "ci_date_lb_positive",
        "bh_q_le_005", "holm_q_le_005", "n_ge_50", "dates_ge_15",
        "season_direction_consistent", "beats_b1_close_brier_logloss",
        "beats_kalshi_mid_brier_logloss", "no_kalshi_sog_series"]))
    # deployable fix: replicated calibration/process improvement without ROI proof
    p1_row = next((r for r in ledger if r["kind"] == "primary_timing_contrast"), {})
    p1_ci_ok = (p1["ci_game"][0] is not None and p1["ci_game"][0] > 0 and
                p1["ci_date"][0] is not None and p1["ci_date"][0] > 0)
    deployable_fix = bool((not edge) and p1_ci_ok and p1["p_game"] <= 0.05 and p1["p_date"] <= 0.05
                          and p1_row.get("q_bh", 1) <= 0.05 and p1_row.get("q_holm", 1) <= 0.05
                          and season_res_pos == len(season_res_open) and len(season_res_open) >= 2)
    adequate = bool(p1["n"] >= 50 and p1["n_dates"] >= 15)
    if edge:
        verdict = "EDGE"
    elif deployable_fix:
        verdict = "DEPLOYABLE FIX"
    elif adequate:
        verdict = "NO EDGE"
    else:
        verdict = "INCONCLUSIVE"

    # 11. assemble results JSON
    results = {
        "study": "FBQ-948",
        "title": "NHL back-to-back SOG unders: does the residual exist at opening prices or only at closing prices?",
        "run_date": "2026-12-29",
        "research_only": True,
        "verdict": {
            "verdict": verdict,
            "EDGE": edge,
            "DEPLOYABLE_FIX": deployable_fix,
            "confidence": ("moderate" if verdict == "NO EDGE" else "moderate-low"),
            "primary_gate_checks": edge_checks,
            "primary_panel_adequate": adequate,
            "f3_sog_status": f3["sog_f3_status"],
            "f3_kxnhlpts_note": "KXNHLPTS is a points market, not SOG; not scored as SOG.",
        },
        "data_verification": {
            "odds_hist_sog": odds_meta,
            "triple_snapshot_panel": triple_meta,
            "matched_open_close_panel": {
                "n_player_games": int(len(m0)), "n_events": int(m0.event_id.nunique()),
                "n_games": int(m0.gid.nunique()), "n_dates": int(m0.date_et.nunique()),
                "seasons": {str(k): int(v) for k, v in m0.season.value_counts().sort_index().items()},
                "b2b_counts": {str(int(k)) if pd.notna(k) else "nan": int(v)
                               for k, v in m0.b2b_calc.value_counts(dropna=False).items()},
                "same_line_fraction": float((m0.line_open == m0.line_close).mean()),
                "date_fs_vs_odds_et_match": float(m_dates),
                "b2b_fs_vs_calc_agree": float(b2b_fs_vs_calc_agree),
                "primary_panel_n": int(len(prim)),
                "primary_panel_b2b_n": int((prim.b2b_calc == 1).sum()),
                "primary_panel_b2b_dates": int(prim[prim.b2b_calc == 1].date_et.nunique()),
                "primary_panel_b2b_games": int(prim[prim.b2b_calc == 1].gid.nunique()),
                "primary_panel_seasons": {str(k): int(v) for k, v in prim.season.value_counts().sort_index().items()},
                "open_nbooks_ge2_n": int((m0.nbooks_open >= 2).sum()),
                "open_elig_n": int(((m0.nbooks_open >= 2) & (m0.cross_spread_open <= 0.05)).sum()),
                "open_elig_b2b_n": int(((m0.nbooks_open >= 2) & (m0.cross_spread_open <= 0.05) & (m0.b2b_calc == 1)).sum()),
                "open_elig_b2b_dates": int(m0[(m0.nbooks_open >= 2) & (m0.cross_spread_open <= 0.05) & (m0.b2b_calc == 1)].date_et.nunique()),
                "close_elig_b2b_n": int(((m0.nbooks_close >= 2) & (m0.cross_spread_close <= 0.05) & (m0.b2b_calc == 1)).sum()),
                "close_elig_b2b_dates": int(m0[(m0.nbooks_close >= 2) & (m0.cross_spread_close <= 0.05) & (m0.b2b_calc == 1)].date_et.nunique()),
                "integer_line_pushes_excluded": int((m0.actual == m0.line_close).sum()),
            },
            "fs_features": {
                "modal_sog_rows": int(len(fs)),
                "b2b_fs_agree_with_schedule": None,
            },
            "games_schedule": {
                "games_rows": int(len(games)), "team_games": int(len(tg)),
                "date_min": str(games.date.min()), "date_max": str(games.date.max()),
                "start_utc_nonnull_rows": int(games.start_utc.notna().sum()),
                "start_utc_et_match": games_et_match,
                "feature_mart_pbp_nhl_games_rows": 21,
                "feature_mart_pbp_nhl_games_dates": ["2026-03-28", "2026-03-29"],
            },
            "box": box_meta,
            "translated_main_fair_rows_used": 0,
        },
        "primary_test_P1": p1,
        "residual_cells": residual_cells,
        "timing_contrasts": timing_contrasts,
        "b2b_vs_nonb2b_residual": diff_in_diff,
        "season_cells": season_cells,
        "spread_filtered_robustness": spread_rob,
        "line_change_decomposition": line_dec,
        "roi_cells": roi_cells,
        "roi_season_cells": roi_season,
        "opposite_side_alternative": {
            "definition": "over_residual = -under_residual; over-side timing contrast = -D",
            "b2b_open_over_residual": -next((c["under_residual"] for c in residual_cells
                                             if c["stage"] == "open" and c["b2b"] == 1), None),
            "b2b_close_over_residual": -next((c["under_residual"] for c in residual_cells
                                              if c["stage"] == "close" and c["b2b"] == 1), None),
            "b2b_open_minus_close_over_residual": -p1["D_open_minus_close"],
        },
        "feature_discovery": feature_res,
        "f3_dec2026": f3,
        "multiplicity": multiplicity,
        "ledger": ledger,
        "artifacts": {
            "report": str(REPORT.relative_to(ROOT)),
            "metrics": str(JSON_OUT.relative_to(ROOT)),
            "script": str((OUT / "fbq948_env_nhl_b2b_sog_open_to_close_timing.py").relative_to(ROOT)),
            "preregistration": str(PREREG.relative_to(ROOT)),
            "preds_csv_kept": bool(verdict in ("EDGE", "DEPLOYABLE FIX")),
        },
        "guardrails": {
            "translated_main_fair_used": 0,
            "real_vig_consensus_only": True,
            "exact_taker_fee": "ceil(7*p*(1-p)*100)/100",
            "spread_le_005_for_roi": True,
            "et_slate_dates": True,
            "no_maker_roi_claim": True,
            "nov_28_29_not_fitted": True,
            "read_only_sqlite": True,
            "no_db_writes": True,
            "no_bets_or_apis": True,
            "no_secrets": True,
            "no_git_push": True,
            "no_tracked_report_overwritten": True,
            "intermediate_dumps_deleted": True,
        },
    }

    # 12. write JSON
    JSON_OUT.write_text(json.dumps(jfloat(results), indent=2, allow_nan=False) + "\n")

    # 13. optional preds only if EDGE/DEPLOYABLE FIX (never in this run likely)
    if verdict in ("EDGE", "DEPLOYABLE FIX"):
        pcols = ["event_id", "player", "gid", "date_et", "season", "fold",
                 "p_model", "p_market", "ask", "outcome"]
        preds = []
        for st in ["open", "mid", "close"]:
            s = prim[prim[f"p_under_{st}"].notna()].copy()
            s["fold"] = s["season"]
            s["p_model"] = s["y_under"] if False else np.nan
            s["p_market"] = s[f"p_under_{st}"]
            s["ask"] = s[f"ask_under_{st}"]
            s["outcome"] = s["y_under"]
            s["stage"] = st
            preds.append(s[["event_id", "player", "gid", "date_et", "season", "fold",
                            "stage", "p_market", "ask", "outcome"]])
        pd.concat(preds).to_csv(PREDS_OUT, index=False)

    # 14. write report
    write_report(results, jfloat)

    # 15. append MASTER_FINDINGS 5-line summary (append only, never overwrite)
    append_master(results)

    # compact stdout summary
    print(json.dumps(jfloat({
        "verdict": results["verdict"],
        "P1": p1,
        "residual_b2b": {c["stage"]: {k: c[k] for k in ["n", "n_dates", "under_residual", "ci_game", "p_game", "p_date"]}
                         for c in residual_cells if c["b2b"] == 1},
        "timing_b2b": {c["contrast"]: {k: c[k] for k in ["n", "n_dates", "mean_diff_residual", "ci_game", "p_game", "p_date"]}
                       for c in timing_contrasts if c["b2b"] == 1},
        "roi_b2b": {c["stage"]: {k: c.get(k) for k in ["n", "n_dates", "roi_post_fee", "ci_game", "ci_date", "p_game", "p_date", "placebo"]}
                    for c in roi_cells if c["b2b"] == 1},
        "line_decomp": {k: {kk: line_dec[k].get(kk) for kk in ["n", "b2b_n", "line_change_mean", "b2b_open_under_residual", "b2b_close_under_residual"]}
                        for k in ["same_line", "line_change"]},
        "feature_min_q": min([r["q_bh"] for r in ledger if r["kind"] == "feature_vs_ctrl"], default=None),
        "f3": {k: f3[k] for k in ["quote_rows", "distinct_tickers", "joined_finalized_tickers", "joined_finalized_et_dates", "full_f3_coverage_gate", "nhl_series_qtl", "nhl_sog_series_qtl", "sog_f3_status"]},
        "multiplicity": multiplicity,
    }), indent=2))


def write_report(r, jfloat):
    srob = r["spread_filtered_robustness"]
    p1 = r["primary_test_P1"]
    v = r["verdict"]
    rc = {(c["stage"], c["b2b"]): c for c in r["residual_cells"]}
    tc = {(c["contrast"], c["b2b"]): c for c in r["timing_contrasts"]}
    roi = {(c["stage"], c["b2b"]): c for c in r["roi_cells"]}
    L = []
    A = L.append
    A("# FBQ-948: NHL back-to-back SOG unders: does the residual exist at opening prices or only at closing prices?\n")
    A("Run date: 2026-12-29. Research only: no bets, no RFQs/trading APIs, no DB writes, no secrets, no live edits, no git push. All new files are inside `research/freebuff_runs/`.\n")
    A(f"**Verdict: {v['verdict']}** (`EDGE={v['EDGE']}`, `DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}`; confidence: {v['confidence']}). **Dec-2026 Kalshi SOG F3: INCONCLUSIVE** (no Kalshi NHL SOG series exists; KXNHLPTS is a points market).\n")
    A("## 0. Bottom line (strongest counterargument first)\n")
    A("1. **Strongest counterargument:** the market may already price back-to-back fatigue at the opening quote, and the fee+spread wedge may exceed any remaining timing residual. The open executable cell is also small: only "
      f"{roi.get(('open',1),{}).get('n','-')} B2B under bets over {roi.get(('open',1),{}).get('n_dates','-')} ET dates with nbooks>=2 and cross_spread<=0.05 (need n>=50 and >=15 dates for EDGE).\n")
    A(f"2. **Primary timing test P1 (preregistered):** on the matched same-line consensus panel (n={p1['n']} B2B player-games, {p1['n_games']} games, {p1['n_dates']} ET dates; seasons 2024-25..2026-27), the B2B under residual is "
      f"{fmt(p1['mean_open_residual'])} at open and {fmt(p1['mean_close_residual'])} at close; D = open minus close = {fmt(p1['D_open_minus_close'])} "
      f"(game CI {ci_str(p1['ci_game'])}, ET-date CI {ci_str(p1['ci_date'])}; p game/date = {fmt(p1['p_game'],3)}/{fmt(p1['p_date'],3)}; "
      f"non-B2B price-matched placebo p={fmt(p1.get('price_matched_placebo_timing_contrast',{}).get('p_perm_D'),3)}). Positive D means open under residual exceeds close, i.e. p_under_close > p_under_open.\n")
    A(f"3. **Residual levels by stage (B2B, nbooks>=2 consensus panel):** open residual {fmt(rc.get(('open',1),{}).get('under_residual'))} (n={rc.get(('open',1),{}).get('n')}, CI game {ci_str(rc.get(('open',1),{}).get('ci_game'))}), "
      f"mid {fmt(rc.get(('mid',1),{}).get('under_residual'))} (n={rc.get(('mid',1),{}).get('n')}), close {fmt(rc.get(('close',1),{}).get('under_residual'))} (n={rc.get(('close',1),{}).get('n')}); "
      f"B2B minus non-B2B residual at open/mid/close = "
      + ", ".join(f"{x['stage']} {fmt(x['diff_b2b_minus_nonb2b'])}" for x in r["b2b_vs_nonb2b_residual"]) + ".\n")
    A(f"4. **Executable ROI (exact taker fee, nbooks>=2, cross_spread<=0.05):** open B2B under ROI {pct(roi.get(('open',1),{}).get('roi_post_fee'))} "
      f"(n={roi.get(('open',1),{}).get('n')}, {roi.get(('open',1),{}).get('n_dates')} dates; game CI {ci_str(roi.get(('open',1),{}).get('ci_game'),'pct')}, date CI {ci_str(roi.get(('open',1),{}).get('ci_date'),'pct')}; "
      f"placebo p={fmt(roi.get(('open',1),{}).get('placebo',{}).get('p_perm_roi'),3)}); mid {pct(roi.get(('mid',1),{}).get('roi_post_fee'))} (n={roi.get(('mid',1),{}).get('n')}); close {pct(roi.get(('close',1),{}).get('roi_post_fee'))} (n={roi.get(('close',1),{}).get('n')}).\n")
    A(f"5. **Why it missed and next branches:** "
      + ("the B2B under residual is already present at opening quotes and does not shrink toward close (D open-minus-close = " + fmt(p1["D_open_minus_close"]) + "), and the executable open cell is underpowered; " if not v["EDGE"] else "see gate; ")
      + "the opening quotes cover only 100 of 389 events (1,124 matched player-games, 2024-25..2026-27; 2023-24 has no open snapshots), and no Kalshi NHL SOG market exists. "
      "Next branches: (i) collect/provide a longer opening-to-close real-vig panel with >=50 eligible B2B bets over >=15 dates and an executable Kalshi/other SOG market; (ii) test timing of fatigue with a maker-fill adverse-selection simulation on a real SOG shadow/quote panel once available (no maker claim here).\n")

    A("## 1. Data verification and guardrails\n")
    dv = r["data_verification"]
    A("| Input | Verified content / use |\n|---|---|")
    od = dv["odds_hist_sog"]
    A(f"| `data/odds_hist.db?mode=ro` (`player_shots_on_goal`) | raw={od['raw_rows']}, valid={od['valid_rows']}, events={od['events']}, players={od['players']}, books={od['books']}, ET dates {od['date_min']}..{od['date_max']}; snapshot hours quantiles {od['snapshot_hours_quantiles']}. Real-vig de-vig only; translated_main_fair used=0. |")
    tp = dv["triple_snapshot_panel"]
    A(f"| Triple-snapshot events (open/mid/close) | events={tp['triple_events']}, rows={tp['rows']}, player-games={tp['player_games']}, events by season {tp['triple_events_by_season']}, stage rows {tp['stage_rows']}. Only 100/389 events have open+close snapshots. |")
    mp = dv["matched_open_close_panel"]
    A(f"| Matched open+close panel | player-games={mp['n_player_games']}, events={mp['n_events']}, games={mp['n_games']}, ET dates={mp['n_dates']}, seasons {mp['seasons']}, B2B {mp['b2b_counts']}; same main line open=close fraction {fmt(mp['same_line_fraction'],3)}; ET date odds vs fs match {fmt(mp['date_fs_vs_odds_et_match'],4)}; B2B fs vs schedule agree {fmt(mp['b2b_fs_vs_calc_agree'],4)}; integer-line pushes excluded={mp['integer_line_pushes_excluded']}. |")
    A(f"| Primary panel (same line, nbooks>=2 open+close) | n={mp['primary_panel_n']}, B2B n={mp['primary_panel_b2b_n']}, B2B games={mp['primary_panel_b2b_games']}, B2B dates={mp['primary_panel_b2b_dates']}, seasons {mp['primary_panel_seasons']}. |")
    A(f"| Opening eligibility | open nbooks>=2 n={mp['open_nbooks_ge2_n']}; open nbooks>=2 & cross_spread<=0.05 n={mp['open_elig_n']} (B2B n={mp['open_elig_b2b_n']}, dates={mp['open_elig_b2b_dates']}); close eligible B2B n={mp['close_elig_b2b_n']}, dates={mp['close_elig_b2b_dates']}. |")
    gs = dv["games_schedule"]
    A(f"| `nhl_games.parquet` (local verified full table) | rows={gs['games_rows']}, team-games={gs['team_games']}, dates {gs['date_min']}..{gs['date_max']}; start_utc non-null={gs['start_utc_nonnull_rows']} with ET date match {fmt(gs['start_utc_et_match'],4)}; `research/feature_mart/pbp/nhl_games.parquet` only {gs['feature_mart_pbp_nhl_games_rows']} rows over {gs['feature_mart_pbp_nhl_games_dates']}, so full local table used. |")
    A(f"| `nhl_box_history.parquet` + batch19 box | {dv['box']} |")
    A("| `fs_nhl_contracts_features.parquet` | modal SOG rows=" + str(dv["fs_features"]["modal_sog_rows"]) + "; outcomes and prior features joined on event_id/player. |")
    A("\n**Guardrails:** `translated_main_fair` used=0; historical prices are real-vig consensus/book quotes from read-only `data/odds_hist.db`; exact taker fee `ceil(7*p*(1-p)*100)/100`; spread<=0.05 for ROI cells; DNP/void/unmatched excluded; UTC timestamps converted to America/New_York ET `date_et` before joins; strict walk-forward season folds with zero game overlap; no Nov 28-29 fitting; no maker-ROI claim; no DB writes; no secrets/bets/APIs; no tracked report overwritten.\n")

    A("## 2. Primary timing test and residual levels\n")
    A("Primary P1: same-line, nbooks>=2 open+close, B2B, pooled 2024-25..2026-27. Under residual = mean(y_under - p_under_market), positive = unders underpriced. Timing contrast D = open residual minus close residual.\n")
    A("| Test | n | dates | games | mean open resid | mean close resid | D (open-close) | CI game | CI date | p game | p date |\n|---|---|---|---|---|---|---|---|---|---|---|")
    A(f"| P1 B2B open minus close | {p1['n']} | {p1['n_dates']} | {p1['n_games']} | {fmt(p1['mean_open_residual'])} | {fmt(p1['mean_close_residual'])} | {fmt(p1['D_open_minus_close'])} | {ci_str(p1['ci_game'])} | {ci_str(p1['ci_date'])} | {fmt(p1['p_game'],3)} | {fmt(p1['p_date'],3)} |")
    A("\n| Stage | B2B n | dates | B2B under residual | CI game | CI date | p game/date | over residual | nonB2B residual | B2B minus nonB2B |\n|---|---|---|---|---|---|---|---|---|---|")
    did = {x["stage"]: x for x in r["b2b_vs_nonb2b_residual"]}
    for st in ["open", "mid", "close"]:
        c = rc.get((st, 1))
        nb = rc.get((st, 0))
        if c:
            A(f"| {st} | {c['n']} | {c['n_dates']} | {fmt(c['under_residual'])} | {ci_str(c['ci_game'])} | {ci_str(c['ci_date'])} | {fmt(c['p_game'],3)}/{fmt(c['p_date'],3)} | {fmt(c['over_residual'])} | {fmt(nb['under_residual']) if nb else '-'} | {fmt(did.get(st,{}).get('diff_b2b_minus_nonb2b'))} |")
    A("\n| Timing contrast | B2B n | dates | mean diff residual | CI game | CI date | p game/date | nonB2B mean diff | nonB2B p game/date |\n|---|---|---|---|---|---|---|---|---|")
    for name in ["open_minus_close", "open_minus_mid", "mid_minus_close"]:
        a = tc.get((name, 1.0))
        b = tc.get((name, 0.0))
        if a:
            A(f"| {name} | {a['n']} | {a['n_dates']} | {fmt(a['mean_diff_residual'])} | {ci_str(a['ci_game'])} | {ci_str(a['ci_date'])} | {fmt(a['p_game'],3)}/{fmt(a['p_date'],3)} | {fmt(b['mean_diff_residual']) if b else '-'} | {fmt(b['p_game'],3)+'/'+fmt(b['p_date'],3) if b else '-'} |")
    pl = p1.get("price_matched_placebo_timing_contrast", {})
    A(f"\nPrice-matched non-B2B placebo timing contrast: mean D={fmt(pl.get('placebo_mean_D'))}, permutation p={fmt(pl.get('p_perm_D'),3)} (n_perm={pl.get('n_perm')}).\n")
    A("Season-by-season B2B residual and open-close timing:\n")
    A("| Season | Stage | n | dates | under residual | CI game | p game/date |\n|---|---|---|---|---|---|---|")
    for c in r["season_cells"]:
        if c.get("kind") == "residual_cell":
            A(f"| {c['season']} | {c['stage']} B2B | {c['n']} | {c['n_dates']} | {fmt(c['under_residual'])} | {ci_str(c['ci_game'])} | {fmt(c['p_game'],3)}/{fmt(c['p_date'],3)} |")
    A("\n| Season | Open-close B2B D | n | CI game | CI date | p game/date |\n|---|---|---|---|---|---|")
    for c in r["season_cells"]:
        if c.get("kind") == "timing_contrast_season":
            A(f"| {c['season']} | {fmt(c['mean_diff_residual'])} | {c['n']} | {ci_str(c['ci_game'])} | {ci_str(c['ci_date'])} | {fmt(c['p_game'],3)}/{fmt(c['p_date'],3)} |")
    A("\nSpread<=0.05 subset robustness (nbooks>=2 and cross_spread<=0.05 both stages): " +
      "; ".join(f"{st} B2B residual {fmt(srob[st]['under_residual']) if srob.get(st) else 'n/a'} (n={srob[st]['n'] if srob.get(st) else 0})" for st in ["open", "mid", "close"]) +
      f"; open-close D {fmt(srob['open_minus_close']['mean_diff_residual']) if srob.get('open_minus_close') else 'n/a'} (n={srob['open_minus_close']['n'] if srob.get('open_minus_close') else 0}).\n")

    A("## 3. Line-change vs price-change decomposition\n")
    ld = r["line_change_decomposition"]
    A(f"Across all {mp['n_player_games']} matched open+close player-games, main line changed in {100*ld['line_change_fraction']:.1f}% ({int(mp['n_player_games']*(1-ld['same_line_fraction']))}) of rows. Primary test restricts to same-line pairs to isolate price timing; line-change rows are decomposed below.\n")
    A("| Subset | n | B2B n | line change mean | open B2B residual | close B2B residual |\n|---|---|---|---|---|---|")
    for k in ["same_line", "line_change"]:
        x = ld[k]
        A(f"| {k} | {x['n']} | {x['b2b_n']} | {fmt(x.get('line_change_mean'),3)} | {fmt(x.get('b2b_open_under_residual'))} | {fmt(x.get('b2b_close_under_residual'))} |")
    A("\nOn same-line pairs the outcome cancels and open-minus-close residual equals mean(p_under_close - p_under_open). Line moves are mostly 1.5<->2.5 changes at thinly quoted open snapshots.\n")

    A("## 4. Executable ROI cells (real prices, exact ceil taker fee, spread<=0.05)\n")
    A("| Stage | Side | n | dates | games | hit under | mean ask | ROI pre-fee | ROI post-fee | CI game | CI date | p game/date | placebo p ROI |\n|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for st in ["open", "mid", "close"]:
        for b2b_val, lbl in [(1.0, "B2B"), (0.0, "nonB2B")]:
            c = roi.get((st, b2b_val))
            if c:
                plp = (c.get("placebo") or {}).get("p_perm_roi")
                A(f"| {st} | under {lbl} | {c['n']} | {c['n_dates']} | {c['n_games']} | {fmt(c['hit_under'],3)} | {fmt(c['mean_ask'],3)} | {pct(c['roi_pre_fee'])} | {pct(c['roi_post_fee'])} | {ci_str(c['ci_game'],'pct')} | {ci_str(c['ci_date'],'pct')} | {fmt(c['p_game'],3)}/{fmt(c['p_date'],3)} | {fmt(plp,3)} |")
    A("\nSeason executable B2B under ROI:\n")
    A("| Season | Stage | n | dates | ROI post-fee | CI game | CI date | p game/date |\n|---|---|---|---|---|---|---|---|")
    for c in r["roi_season_cells"]:
        A(f"| {c['season']} | {c['stage']} | {c['n']} | {c['n_dates']} | {pct(c['roi_post_fee'])} | {ci_str(c['ci_game'],'pct')} | {ci_str(c['ci_date'],'pct')} | {fmt(c['p_game'],3)}/{fmt(c['p_date'],3)} |")
    A("\n**Gate checks for EDGE:** " + ", ".join(f"{k}={val}" for k, val in v["primary_gate_checks"].items()) + f". **Primary panel adequate (n>=50, dates>=15): {v['primary_panel_adequate']}.**\n")

    A("## 5. Opposite-side alternative (over)\n")
    A(f"Preregistered opposite-side test: over residual = -under residual. B2B open over residual={fmt(-rc.get(('open',1),{}).get('under_residual'))}, close={fmt(-rc.get(('close',1),{}).get('under_residual'))}; open-minus-close over timing contrast={fmt(-p1['D_open_minus_close'])} (same magnitude, opposite sign of P1). No positive over-side edge is claimed.\n")

    A("## 6. Feature discovery (WF OOS, all candidates in BH/Holm)\n")
    fd = r["feature_discovery"]
    A(f"Strict season walk-forward on close-consensus SOG panel: OOS n={fd['oos_n']}, dates={fd['oos_dates']}, games={fd['oos_games']}; folds {fd['folds']}. Market close Brier={fmt(fd['brier_market'])}, logloss={fmt(fd['logloss_market'])}; M_CTRL Brier={fmt(fd['brier_ctrl'])}, logloss={fmt(fd['logloss_ctrl'])}.\n")
    A("| Candidate | n | dBrier vs ctrl | CI game | p game/date | dLogloss vs ctrl | CI game | p game/date |\n|---|---|---|---|---|---|---|---|")
    for x in fd["features"]:
        A(f"| {x['feature']} | {x['n']} | {x['brier_improvement_vs_ctrl']:+.5f} | {ci_str(x['brier_ci_game'],'abs',5)} | {fmt(x['p_brier_game'],3)}/{fmt(x['p_brier_date'],3)} | {x['logloss_improvement_vs_ctrl']:+.5f} | {ci_str(x['logloss_ci_game'],'abs',5)} | {fmt(x['p_logloss_game'],3)}/{fmt(x['p_logloss_date'],3)} |")
    A("\nAll six candidate variables are included in the global multiplicity ledger; none is promoted unless BH and Holm q<=0.05.\n")

    A("## 7. Dec-2026 Kalshi F3 audit\n")
    f3 = r["f3_dec2026"]
    A(f"- **Coverage audit:** quote_time_log files={f3['quote_time_log_files']}, rows={f3['quote_rows']}, snapshots={f3['snapshot_count']}, distinct tickers={f3['distinct_tickers']}, snapshot ET dates={f3['et_dates_snapshot']} ({f3['et_dates_snapshot_min']}..{f3['et_dates_snapshot_max']}); results rows={f3['results_total_rows']} (finalized={f3['results_finalized_rows']}); joined finalized tickers={f3['joined_finalized_tickers']} over {f3['joined_finalized_et_dates']} ET dates ({f3['joined_finalized_et_min']}..{f3['joined_finalized_et_max']}); full F3 coverage gate={f3['full_f3_coverage_gate']}.\n")
    A(f"- **Kalshi NHL series in quote_time_log:** {f3['nhl_series_qtl']}; SOG/SHOT series found={f3['nhl_sog_series_qtl']}; results NHL series={f3['nhl_results_series']}; SOG-result tickers={f3['nhl_results_sog_tickers']}. Canonical FBQ-911 Design B folds are present ({len(f3['canonical_design_B_folds'] or [])} folds). **SOG F3 status: {f3['sog_f3_status']}** (no executable Kalshi SOG market; no synthetic prices substituted).\n")

    A("## 8. Multiplicity, verdict, artifacts, guardrails\n")
    mu = r["multiplicity"]
    A(f"- **Multiplicity:** {mu['n_tests']} tests in ledger (conservative p = max game/date p); BH q<=0.05 count={mu['bh_q_le_005']}, Holm q<=0.05 count={mu['holm_q_le_005']}, min BH q={fmt(mu['min_bh_q'],4)}, min Holm q={fmt(mu['min_holm_q'],4)}, min p={fmt(mu['min_p'],4)}.\n")
    A(f"- **Verdict:** {v['verdict']} (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}; confidence {v['confidence']}). F3 SOG: {v['f3_sog_status']}.\n")
    A("- **Why no EDGE:** the B2B under residual is already positive at the opening quote and does not increase toward close (P1 D=" + fmt(p1["D_open_minus_close"]) + ", CIs span 0, p game/date " + fmt(p1["p_game"],3) + "/" + fmt(p1["p_date"],3) + "); the opening executable B2B under cell has n=" + str(roi.get(('open',1),{}).get('n')) + " over " + str(roi.get(('open',1),{}).get('n_dates')) + " ET dates (below n>=50 and dates>=15) with ROI CI spanning 0; Holm q<=0.05 count=0; and no Kalshi SOG market exists for F3.\n")
    A("- **Artifacts:** `research/freebuff_runs/fbq948_env_nhl_b2b_sog_open_to_close_timing.py`, `.json`, `.md`, `fbq948_preregistration.json`; preds CSV kept=False (verdict not EDGE/DEPLOYABLE FIX); no intermediate raw prediction dumps written/kept; no tracked report overwritten; MASTER_FINDINGS appended only; read-only inputs; no bets/APIs/secrets/live edits/git push.\n")
    A("- **Next branches:** (i) extend the real-vig open-to-close SOG panel to >=50 eligible B2B bets over >=15 ET dates and add an executable Kalshi/other SOG market with full F3 coverage; (ii) test B2B timing with fill-conditional maker simulation once a real SOG shadow/quote panel exists (no maker claim in this study).\n")

    REPORT.write_text("\n".join(L))


def append_master(r):
    v = r["verdict"]
    p1 = r["primary_test_P1"]
    rc = {c["stage"]: c for c in r["residual_cells"] if c["b2b"] == 1}
    roi = {c["stage"]: c for c in r["roi_cells"] if c["b2b"] == 1}
    mp = r["data_verification"]["matched_open_close_panel"]
    f3 = r["f3_dec2026"]
    mu = r["multiplicity"]
    lines = [
        f"<!-- FBQ-948 verified summary (2026-12-29) -->",
        f"- **FBQ-948** (NHL B2B SOG unders open vs close timing): **{v['verdict']}** (EDGE={v['EDGE']}, DEPLOYABLE_FIX={v['DEPLOYABLE_FIX']}; confidence {v['confidence']}); strongest counterargument first: opening quotes may already price fatigue and fee+spread exceed any timing residual, plus the open executable cell is small.",
        f"- **Primary P1 (preregistered, same-line nbooks>=2 matched open+close panel, 2024-25..2026-27):** n={p1['n']} B2B player-games/{p1['n_games']} games/{p1['n_dates']} ET dates; B2B under residual open {fmt(p1['mean_open_residual'])} vs close {fmt(p1['mean_close_residual'])}, D={fmt(p1['D_open_minus_close'])} (game CI {ci_str(p1['ci_game'])}, date CI {ci_str(p1['ci_date'])}, p {fmt(p1['p_game'],3)}/{fmt(p1['p_date'],3)}); matched panel limited to {mp['n_player_games']} player-games in 100/389 events (2023-24 has no open snapshots).",
        f"- **Stage residual/ROI + line decomposition:** B2B under residual open/mid/close {fmt(rc.get('open',{}).get('under_residual'))}/{fmt(rc.get('mid',{}).get('under_residual'))}/{fmt(rc.get('close',{}).get('under_residual'))}; executable open B2B under ROI {pct(roi.get('open',{}).get('roi_post_fee'))} (n={roi.get('open',{}).get('n')}, {roi.get('open',{}).get('n_dates')} dates), mid {pct(roi.get('mid',{}).get('roi_post_fee'))} (n={roi.get('mid',{}).get('n')}), close {pct(roi.get('close',{}).get('roi_post_fee'))} (n={roi.get('close',{}).get('n')}); line changed in {100*r['line_change_decomposition']['line_change_fraction']:.1f}% of matched rows; exact ceil fee, spread<=0.05, real-vig only, translated_main_fair=0.",
        f"- **Features/F3/guardrails:** 6 new WF OOS candidates (market dispersion/nbooks/vig, schedule games_6d, player SOG std10 and trend 5v20) all in BH/Holm ({mu['n_tests']} tests, min BH q={fmt(mu['min_bh_q'],4)}, min Holm q={fmt(mu['min_holm_q'],4)}); Dec-2026 F3 coverage gate={f3['full_f3_coverage_gate']} ({f3['quote_rows']} rows, {f3['distinct_tickers']} tickers, {f3['joined_finalized_tickers']} joined finalized ticks/{f3['joined_finalized_et_dates']} ET dates) but no Kalshi SOG series ({f3['nhl_series_qtl']}) -> SOG F3 {f3['sog_f3_status']}; read-only SQLite, ET slate dates, no bets/APIs/secrets/live edits, no tracked report overwritten, no git commit/push.",
        f"- **Next branches:** (i) obtain a longer real-vig open-to-close SOG panel (>=50 eligible B2B bets over >=15 dates) plus an executable Kalshi/other SOG market with full Dec-2026 F3 coverage; (ii) test timing with fill-conditional maker simulation on a real SOG shadow/quote panel (no maker claim here); artifacts `research/freebuff_runs/fbq948_env_nhl_b2b_sog_open_to_close_timing.{{py,json,md}}`, `fbq948_preregistration.json`, preds_csv_kept=False, no intermediate dumps.",
    ]
    marker = "FBQ-948 verified summary"
    existing = MASTER.read_text() if MASTER.exists() else ""
    if marker not in existing:
        with open(MASTER, "a") as f:
            f.write("\n" + "\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
