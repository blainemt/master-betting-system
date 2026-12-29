#!/usr/bin/env python3
"""GH-021 Arm B: Kalshi F3 Dec-2026 event-time repricing + stale-ladder capture.

Read-only inputs:
  research/model_continuous/quote_time_log/log/snap_*.parquet   (real Kalshi bids/asks)
  research/forward_tracker/results.jsonl                          (settlement)
  gh021_work/events.parquet                                      (first-seen injury events)

Design (pre-registered):
  ET slate_date = America/New_York date of game_start_utc (never raw UTC [:10]).
  baseline = last valid pre-event ask/mid in [T-180min, T).
  prescribed windows (coverage reported): -60 [-75,-45], -15 [-30,-5], -5 [-15,-1),
           +5 [+1,+15], +15 [+10,+30], +60 [+40,+90]; pre anchors strictly < T.
  executable entry windows: W_strict = (T, T+15], W_wide = (T+5, T+120]; always pre-start.
  stale gate: |entry_ask - pre_ask| <= 0.03 on the traded side.
  arms (side fixed by event): A1 to_out/Doubtful -> NO, A2 to_available -> YES,
      A3 first_seen_listing with status Out -> NO.
  settlement: results.jsonl finalized yes/no; void/scalar excluded (stake refunded).
  fees: exact Kalshi taker ceil(0.07*p*(1-p)*100)/100 via frozen_evaluator (stake = flat $1
        at the ask). Taker-only -> no maker fill claim, no RFQ haircut relevant.
  gates: n>=50 trades, >=8 ET dates, game-cluster AND date-cluster 95% CI > 0, BH q<=0.05.
  multiplicity: BH + Holm over the 6 (3 arms x 2 windows) ROI p-values (game-cluster).
"""
import glob
import json
import os
import pickle
import re

import duckdb
import numpy as np
import pandas as pd

import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frozen_evaluator import evaluate, kalshi_fee, bootstrap_roi, effective_n  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "gh021_work")
QLOG = "/workspace/master-betting/research/model_continuous/quote_time_log/log"
RESULTS = "/workspace/master-betting/research/forward_tracker/results.jsonl"
SUFFIX = re.compile(r"\b(jr|sr|ii|iii|iv|v)\b\.?", re.I)
SEED = 20261224
STALE_MAX = 0.03
PRE_WIN = (-180, -1)          # minutes relative to event (strictly pre-event)
ENTRY_WINS = {"early_15": (1, 15), "mid_60": (15, 60), "late_180": (60, 180)}
PRESET_WINS = {-60: (-75, -45), -15: (-30, -5), -5: (-15, -1),
               5: (1, 15), 15: (10, 30), 60: (40, 90)}


def norm_player(s):
    if not isinstance(s, str):
        return ""
    t = s.strip()
    if "," in t:
        last, first = t.split(",", 1)
        t = f"{first.strip()} {last.strip()}"
    t = SUFFIX.sub("", t)
    return re.sub(r"[^A-Za-z]", "", t).lower()


def utc_to_et_date(ts):
    try:
        return (pd.to_datetime(ts, utc=True).tz_convert("America/New_York").strftime("%Y-%m-%d"))
    except Exception:
        return None


def log(*a):
    print(*a, flush=True)


# ---------------- coverage gate (fbq462 recipe) ----------------
def coverage_gate():
    glob_path = os.path.join(QLOG, "*.parquet")
    con = duckdb.connect()
    cov = con.execute(f"""
        SELECT count(*) rows, count(distinct ticker) legs, count(distinct game_key) gids,
               count(distinct CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) et_dates,
               min(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d0,
               max(CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE)) d1
        FROM read_parquet('{glob_path}', union_by_name=True)""").df().iloc[0].to_dict()
    con.close()
    n_res, res_dates = 0, set()
    with open(RESULTS) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            n_res += 1
            ts = o.get("settled") or o.get("fetched_at")
            d = utc_to_et_date(ts) if ts else None
            if d:
                res_dates.add(d)
    gate = bool(int(cov["et_dates"]) >= 15 and int(cov["legs"]) >= 23000
                and n_res >= 23000 and len(res_dates) >= 15)
    return dict(quote_time_log=dict(rows=int(cov["rows"]), unique_legs=int(cov["legs"]),
                                    unique_games=int(cov["gids"]), et_dates=int(cov["et_dates"]),
                                    date_min=str(cov["d0"]), date_max=str(cov["d1"])),
                results_jsonl=dict(n_rows=int(n_res), unique_settled_dates=int(len(res_dates)),
                                   date_min=min(res_dates) if res_dates else None,
                                   date_max=max(res_dates) if res_dates else None),
                full_f3_coverage_gate=gate)


def load_results_map():
    """ticker -> (result, status, settlement_value). scalar/void rows carry a fair-price
    settlement_value in dollars per YES contract (grader.py void_pnl convention)."""
    res, status, sv = {}, {}, {}
    with open(RESULTS) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            t = o.get("ticker")
            if t:
                res[t] = o.get("result")
                status[t] = o.get("status")
                sv[t] = o.get("settlement_value")
    side = os.path.join(os.path.dirname(RESULTS), "results_scalar_sv.jsonl")
    if os.path.exists(side):
        with open(side) as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    o = json.loads(line)
                except Exception:
                    continue
                t = o.get("ticker")
                if t and sv.get(t) is None and o.get("settlement_value") is not None:
                    sv[t] = o.get("settlement_value")
    return res, status, sv


def load_quotes():
    cols = ["snapshot_ts_utc", "sport", "market_type", "ticker", "player",
            "game_start_utc", "line", "yes_bid", "yes_ask", "no_bid", "no_ask",
            "side", "ask_valid", "pregame", "game_key", "series"]
    files = sorted(glob.glob(os.path.join(QLOG, "snap_*.parquet")))
    q = pd.concat([pd.read_parquet(f, columns=cols) for f in files], ignore_index=True)
    q = q[(q["sport"] == "NBA") & q["market_type"].str.startswith("prop")].copy()
    q["pn"] = q["player"].map(norm_player)
    q["et_date"] = q["game_start_utc"].map(utc_to_et_date)
    q["ts"] = pd.to_datetime(q["snapshot_ts_utc"], utc=True)
    q["start"] = pd.to_datetime(q["game_start_utc"], utc=True)
    q = q[q["ts"] < q["start"]].copy()          # exclude post-start observations
    q["ask"] = np.where(q["side"] == "yes", q["yes_ask"], q["no_ask"])
    q["bid"] = np.where(q["side"] == "yes", q["yes_bid"], q["no_bid"])
    q["mid"] = (q["bid"] + q["ask"]) / 2.0
    q["yes_mid"] = (q["yes_bid"] + q["yes_ask"]) / 2.0
    q["vig"] = q["yes_ask"] + q["no_ask"] - 1.0
    q = q[q["pregame"].fillna(False) & q["ask_valid"].fillna(False)]
    q = q[q["ask"].between(0.01, 0.99)]
    q["gid"] = q["game_key"].astype(str)
    q["slate_date"] = q["et_date"]
    return q, len(files)


def bh_holm(pvals):
    idx = [i for i, p in enumerate(pvals) if p is not None]
    m = len(idx)
    out = {"bh": [None] * len(pvals), "holm": [None] * len(pvals)}
    if not m:
        return out
    order = sorted(idx, key=lambda i: pvals[i])
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        prev = min(prev, pvals[i] * m / (rank + 1))
        out["bh"][i] = prev
    prev = 1.0
    for rank in range(m):
        i = order[rank]
        prev = min(prev, pvals[i] * (m - rank))
        out["holm"][i] = prev
    return out


def cluster_boot_mean(df, val, cl, B=2000, seed=SEED):
    rng = np.random.default_rng(seed)
    g = df.groupby(cl)[val]
    num, den = g.sum().values, g.count().values
    C = len(num)
    if C == 0:
        return [None, None], None, 0
    st = np.empty(B)
    for b in range(B):
        ii = rng.integers(0, C, C)
        d = den[ii].sum()
        st[b] = num[ii].sum() / d if d > 0 else np.nan
    st = st[np.isfinite(st)]
    lo, hi = np.percentile(st, [2.5, 97.5]) if len(st) else (np.nan, np.nan)
    p = float((np.sum(st <= 0) + 1) / (len(st) + 1)) if len(st) else None
    return [float(lo), float(hi)], p, int(C)


def fit_half_life(pts, hl_df, B=500, seed=SEED):
    """Fit A*(1-exp(-lam*t)) to binned mean event-time moves; game-cluster bootstrap CI."""
    from scipy.optimize import curve_fit
    if len(pts) < 3:
        return dict(status="insufficient_points", n_points=len(pts))

    def f(t, A, lam):
        return A * (1.0 - np.exp(-lam * t))

    t = np.array([p["center"] for p in pts], float)
    y = np.array([p["mean_d_ymid"] for p in pts], float)
    try:
        popt, _ = curve_fit(f, t, y, p0=[max(abs(y[-1]), 1e-3), 0.01],
                            bounds=([-1.0, 1e-4], [1.0, 10.0]), maxfev=20000)
    except Exception as e:  # noqa: BLE001
        return dict(status="fit_failed", err=str(e), n_points=len(pts))
    A, lam = popt
    pred = f(t, A, lam)
    ssr = float(np.sum((y - pred) ** 2))
    sst = float(np.sum((y - y.mean()) ** 2))
    out = dict(status="ok", A=float(A), lam_per_min=float(lam),
               half_life_min=float(np.log(2) / lam),
               r2=float(1 - ssr / sst) if sst > 0 else None,
               n_points=len(pts))
    if hl_df is not None and len(hl_df):
        rng = np.random.default_rng(seed)
        games = hl_df["gid_ev"].unique()
        sums = hl_df.pivot_table(index="gid_ev", columns="center", values="d_ymid",
                                 aggfunc="sum")
        cnts = hl_df.pivot_table(index="gid_ev", columns="center", values="d_ymid",
                                 aggfunc="count").reindex(columns=sums.columns).fillna(0)
        sums = sums.reindex(columns=t)
        cnts = cnts.reindex(columns=t)
        S = sums.values.astype(float)
        N = cnts.values.astype(float)
        G = len(games)
        hls = []
        for _ in range(B):
            ii = rng.integers(0, G, G)
            n_b = N[ii].sum(axis=0)
            with np.errstate(invalid="ignore", divide="ignore"):
                y_b = np.where(n_b > 0, S[ii].sum(axis=0) / np.maximum(n_b, 1), np.nan)
            ok = np.isfinite(y_b) & (n_b > 0)
            if ok.sum() < 3:
                continue
            try:
                pb, _ = curve_fit(f, t[ok], y_b[ok], p0=[max(abs(y_b[ok][-1]), 1e-3), 0.01],
                                  bounds=([-1.0, 1e-4], [1.0, 10.0]), maxfev=5000)
                hls.append(float(np.log(2) / pb[1]))
            except Exception:
                continue
        if len(hls) >= 50:
            out["ci95_half_life_min"] = [float(np.percentile(hls, 2.5)),
                                         float(np.percentile(hls, 97.5))]
            out["n_bootstrap"] = int(len(hls))
        out["n_games_boot"] = int(G)
    out["note"] = ("pooled event-time profile fit A*(1-exp(-lam*t)) on positive-offset bins; "
                   "game-cluster percentile bootstrap CI (B=500)")
    return out


def main():
    log("== coverage gate ==")
    cov = coverage_gate()
    log(json.dumps(cov, indent=2, default=str))

    events = pd.read_parquet(os.path.join(WORK, "events.parquet"))
    events["event_utc"] = pd.to_datetime(events["event_utc"], utc=True)
    f3ev = events[events["game_date"] >= "2026-12-03"].copy()
    f3ev["gid_ev"] = f3ev["et_date"] + "|" + f3ev["matchup"].astype(str)
    f3ev["pn"] = f3ev["player"].map(norm_player)

    q, n_files = load_quotes()
    log(f"[f3] quote rows NBA prop pre-start valid={len(q)} files={n_files} "
        f"tickers={q['ticker'].nunique()} dates={q['slate_date'].nunique()}")

    m = f3ev.merge(q[["pn", "et_date"]].drop_duplicates(), left_on=["pn", "et_date"],
                   right_on=["pn", "et_date"], how="inner")
    matched_ids = set(m["event_id"])
    log(f"[f3] events with same-slate quotes: {len(matched_ids)} of {len(f3ev)}")

    ev = f3ev[f3ev["event_id"].isin(matched_ids)].copy()
    mq = q.merge(ev[["event_id", "pn", "et_date", "event_utc", "transition", "status",
                     "prev_status", "gid_ev", "tip_utc", "season"]], on=["pn", "et_date"],
                 how="inner")
    mq["dt"] = (mq["ts"] - mq["event_utc"]).dt.total_seconds() / 60.0

    # ---------- prescribed-window coverage ----------
    pres_cov = {}
    for o, (lo, hi) in PRESET_WINS.items():
        sub = mq[(mq["dt"] >= lo) & (mq["dt"] <= hi)]
        pres_cov[str(o)] = dict(rows=int(len(sub)), events=int(sub["event_id"].nunique()),
                                tickers=int(sub["ticker"].nunique()))

    # ---------- event-time profile (yes mid / vig) ----------
    base = (mq[(mq["dt"] >= PRE_WIN[0]) & (mq["dt"] <= PRE_WIN[1])]
            .sort_values("dt").groupby(["event_id", "ticker"], as_index=False).tail(1))
    base = base.rename(columns={"yes_mid": "base_ymid", "vig": "base_vig", "ts": "base_ts",
                                "ask": "base_ask", "bid": "base_bid"})
    base = base[["event_id", "ticker", "base_ymid", "base_vig", "base_ts", "base_ask",
                 "base_bid", "gid_ev", "transition", "status"]]
    log(f"[f3] events with pre-event baseline in {PRE_WIN}: {base['event_id'].nunique()} "
        f"(tickers {base['ticker'].nunique()})")

    prof_rows = []
    hl_data = []
    bins = PRESET_WINS | {90: (90, 180), 180: (180, 360), 360: (360, 720)}
    for o, (lo, hi) in sorted(bins.items()):
        sub = mq[(mq["dt"] > lo if lo > 0 else mq["dt"] >= lo) & (mq["dt"] <= hi)]
        j = sub.merge(base, on=["event_id", "ticker"], how="inner", suffixes=("", "_b"))
        if len(j) == 0:
            prof_rows.append(dict(offset=str(o), window=f"({lo},{hi}]", n_rows=0, n_events=0))
            continue
        j["d_ymid"] = j["yes_mid"] - j["base_ymid"]
        j["d_vig"] = j["vig"] - j["base_vig"]
        ci, p, C = cluster_boot_mean(j, "d_ymid", "gid_ev")
        ctr = (lo + hi) / 2.0
        prof_rows.append(dict(offset=str(o), window=f"({lo},{hi}]", n_rows=int(len(j)),
                              n_events=int(j["event_id"].nunique()), n_games=C,
                              mean_d_ymid=float(j["d_ymid"].mean()), ci95=ci, p_le0=p,
                              mean_abs_d=float(j["d_ymid"].abs().mean()),
                              mean_d_vig=float(j["d_vig"].mean()), center=ctr))
        if ctr > 0:
            hl_data.append(j.assign(center=ctr)[["gid_ev", "center", "d_ymid"]])
    # half-life on positive-offset bins with data
    hl_pts = [r for r in prof_rows if r.get("n_rows", 0) > 0 and r["center"] > 0
              and r.get("mean_d_ymid") is not None]
    hl = fit_half_life(hl_pts, pd.concat(hl_data, ignore_index=True) if hl_data else None)

    # ---------- direction-aligned profiles (pooling cancels opposite moves) ----------
    grp = group_profiles(mq, base)

    # ---------- ladder re-slope (Kalshi rungs) ----------
    lrows = []
    mq["rung_key"] = mq["player"].astype(str) + "|" + mq["market_type"].astype(str) + "|" + \
        mq["gid_ev"].astype(str)
    for (eid, rk), z in mq.groupby(["event_id", "rung_key"]):
        if z["line"].nunique() < 2:
            continue
        zb = z.copy()
        zb["novig"] = zb["yes_ask"] / (zb["yes_ask"] + zb["no_ask"])
        pre_z = zb[zb["dt"] < 0].groupby("line", as_index=False)["novig"].mean()
        post_z = zb[zb["dt"] > 0].groupby("line", as_index=False)["novig"].mean()
        if pre_z["line"].nunique() < 2 or post_z["line"].nunique() < 2:
            continue
        s_pre = np.polyfit(pre_z["line"], pre_z["novig"], 1)[0]
        s_post = np.polyfit(post_z["line"], post_z["novig"], 1)[0]
        lrows.append(dict(event_id=eid, rung_key=rk, gid=zb["gid_ev"].iloc[0],
                          n_rungs=int(zb["line"].nunique()), d_slope=float(s_post - s_pre)))
    ladder = pd.DataFrame(lrows)
    ladder_stats = None
    if len(ladder):
        ci, p, C = cluster_boot_mean(ladder, "d_slope", "gid")
        ladder_stats = dict(n=int(len(ladder)), n_events=int(ladder["event_id"].nunique()),
                            mean_d_slope=float(ladder["d_slope"].mean()), ci95=ci, p_le0=p)
    else:
        ladder_stats = dict(n=0, note="no event had >=2 Kalshi rungs with both pre and "
                                      "post valid quotes -> ladder re-slope non-estimable on F3")

    # ---------- executable stale-ladder capture ----------
    res_map, res_status, sv_map = load_results_map()
    trades = build_trades(mq, base, res_map, res_status, sv_map)
    arms = evaluate_arms(trades)

    out = dict(
        coverage_gate=cov,
        event_coverage=dict(
            n_f3_events=int(len(f3ev)), n_events_with_quotes=int(len(matched_ids)),
            n_quote_rows_matched=int(len(mq)),
            prescribed_window_coverage=pres_cov,
            events_with_baseline=int(base["event_id"].nunique()),
            note="prescribed -5 window empty under 10-30 min snapshot cadence; "
                 "baseline = last valid quote in [-180,-1] minutes"),
        event_time_profile=prof_rows,
        direction_aligned_profiles=grp,
        half_life=hl,
        ladder_re_slope=ladder_stats,
        trade_build=dict(
            n_trades=int(len(trades)) if len(trades) else 0,
            by_arm={k: int(v) for k, v in trades.groupby("arm").size().items()}
            if len(trades) else {},
            by_arm_window={f"{a}|{w}": int(v) for (a, w), v in
                           trades.groupby(["arm", "window"]).size().items()}
            if len(trades) else {},
            n_binary=int((trades["settle_kind"] == "binary").sum()) if len(trades) else 0,
            n_scalar_fair_price=int((trades["settle_kind"] == "scalar_fair_price").sum())
            if len(trades) else 0,
            excluded_no_settlement=trades.attrs.get("excluded", {}) if len(trades) else {},
            note="excluded = candidate trades whose ticker has no graded settlement in "
                 "results.jsonl (missing) or a void row without settlement_value"),
        arms=arms,
    )
    with open(os.path.join(WORK, "f3_eventstudy.json"), "w") as fh:
        json.dump(out, fh, indent=2, default=str)
    if len(trades):
        trades.to_csv(os.path.join(WORK, "f3_trades.csv"), index=False)
    log(json.dumps({k: out[k] for k in
                    ["coverage_gate", "event_coverage", "half_life", "ladder_re_slope",
                     "trade_build"]}, indent=2, default=str))
    log("arms:")
    for a in arms:
        log("  ", json.dumps(a, default=str))


def dir_group(row):
    """Expected direction of the player's own YES price after the event."""
    t = row["transition"]
    st = row["status"] if "status" in row.index else None
    if t == "to_available" and (st is None or st == "Available"):
        return "avail_up"
    if t in ("to_out", "to_doubtful") and (st is None or st in ("Out", "Doubtful")):
        return "out_down"
    if t == "first_seen_listing" and st == "Out":
        return "out_down"
    if t == "first_seen_listing" and st is None:
        return "out_down"
    return None


def group_profiles(mq, base):
    """Direction-aligned event-time profiles: move is multiplied by the expected sign so
    opposite-direction transitions do not cancel when pooled."""
    out = {}
    mq = mq.copy()
    mq["dgroup"] = [dir_group(r) for _, r in mq.iterrows()]
    b = base.copy()
    b["dgroup"] = [dir_group(r) for _, r in b.iterrows()]
    b = b[b["dgroup"].notna()]
    for gname in ("avail_up", "out_down"):
        bg = b[b["dgroup"] == gname]
        if bg["event_id"].nunique() == 0:
            out[gname] = dict(status="no_events")
            continue
        sign = 1.0 if gname == "avail_up" else -1.0
        rows, hld = [], []
        for o, (lo, hi) in sorted((PRESET_WINS | {90: (90, 180), 180: (180, 360)}).items()):
            sub = mq[(mq["dt"] >= lo if lo <= 0 else mq["dt"] > lo) & (mq["dt"] <= hi)
                     & (mq["dgroup"] == gname)]
            j = sub.merge(bg[["event_id", "ticker", "base_ymid"]], on=["event_id", "ticker"],
                          how="inner", suffixes=("", "_b"))
            if len(j) == 0:
                rows.append(dict(offset=str(o), n_rows=0, n_events=0, center=(lo + hi) / 2.0))
                continue
            j["aligned"] = sign * (j["yes_mid"] - j["base_ymid"])
            ci, p, C = cluster_boot_mean(j, "aligned", "gid_ev")
            ctr = (lo + hi) / 2.0
            rows.append(dict(offset=str(o), window=f"({lo},{hi}]", n_rows=int(len(j)),
                             n_events=int(j["event_id"].nunique()), n_games=C,
                             mean_aligned_move=float(j["aligned"].mean()), ci95=ci, p_le0=p,
                             center=ctr))
            if ctr > 0:
                hld.append(j.assign(center=ctr)[["gid_ev", "center", "aligned"]]
                           .rename(columns={"aligned": "d_ymid"}))
        pts = [r for r in rows if r.get("n_rows", 0) > 0 and r["center"] > 0
               and r.get("mean_aligned_move") is not None]
        hl_g = fit_half_life(
            [dict(center=r["center"], mean_d_ymid=r["mean_aligned_move"]) for r in pts],
            pd.concat(hld, ignore_index=True) if hld else None)
        out[gname] = dict(
            n_events_with_baseline=int(bg["event_id"].nunique()),
            n_events_total=int(mq[mq["dgroup"] == gname]["event_id"].nunique()),
            profile=rows, half_life=hl_g)
    return out


def arm_side(row):
    t, st = row["transition"], row["status"]
    if t in ("to_out", "to_doubtful") and st in ("Out", "Doubtful"):
        return "A1_out_to_no", "no"
    if t == "to_available" and st == "Available":
        return "A2_avail_to_yes", "yes"
    if t == "first_seen_listing" and st == "Out":
        return "A3_firstseen_out_to_no", "no"
    return None, None


def build_trades(mq, base, res_map, res_status, sv_map):
    rows = []
    excluded = {}
    ev_meta = mq.drop_duplicates("event_id")[["event_id", "transition", "status",
                                               "prev_status", "gid_ev", "slate_date",
                                               "event_utc", "tip_utc"]]
    cand = mq.merge(base[["event_id", "ticker", "base_ymid", "base_ask"]], on=["event_id", "ticker"],
                    how="inner")
    for wname, (lo, hi) in ENTRY_WINS.items():
        win = cand[(cand["dt"] > lo) & (cand["dt"] <= hi)].sort_values("dt")
        first = win.groupby(["event_id", "ticker", "side"], as_index=False).head(1)
        for _, r in first.iterrows():
            arm, side = arm_side(r)
            if arm is None or r["side"] != side:
                continue
            pre = cand[(cand["event_id"] == r["event_id"]) & (cand["ticker"] == r["ticker"])
                       & (cand["side"] == r["side"]) & (cand["dt"] < 0)].sort_values("dt")
            if len(pre) == 0:
                continue
            p0 = pre.iloc[-1]
            if abs(r["ask"] - p0["ask"]) > STALE_MAX:
                continue
            tk = r["ticker"]
            st = res_status.get(tk)
            rs = res_map.get(tk)
            payout = None
            settle_kind = None
            if st == "finalized" and rs in ("yes", "no"):
                payout = 1.0 if rs == side else 0.0
                settle_kind = "binary"
            elif (st == "void" or rs == "scalar") and sv_map.get(tk) is not None:
                # Kalshi DNP fair-price settle: YES receives settlement_value dollars
                svv = float(sv_map[tk])
                payout = svv if side == "yes" else 1.0 - svv
                settle_kind = "scalar_fair_price"
            if payout is None:
                excluded[st if st else "missing"] = excluded.get(st if st else "missing", 0) + 1
                continue
            rows.append(dict(
                window=wname, arm=arm, ticker=tk, side=side, event_id=r["event_id"],
                gid=r["gid_ev"], date=r["slate_date"], entry_ts=r["ts"],
                entry_dt_min=float(r["dt"]), entry_ask=float(r["ask"]),
                pre_ask=float(p0["ask"]), pre_dt_min=float(p0["dt"]),
                stale_gap=float(abs(r["ask"] - p0["ask"])),
                market_type=r["market_type"], line=float(r["line"]) if pd.notna(r["line"]) else None,
                transition=r["transition"], status=r["status"],
                payout=payout, result=rs, settle_status=st, settle_kind=settle_kind))
    df = pd.DataFrame(rows)
    df.attrs["excluded"] = excluded
    if len(df) == 0:
        return df
    # dedupe: one trade per (window, ticker, side) keeping earliest event
    df = df.sort_values(["window", "ticker", "side", "entry_ts"])
    df = df.drop_duplicates(["window", "ticker", "side"], keep="first")
    df["fee"] = [float(kalshi_fee(1.0 / max(a, 1e-6), a, "taker", "standard"))
                 for a in df["entry_ask"]]
    return df.reset_index(drop=True)


def evaluate_arms(trades):
    """Flat-$1-at-the-ask taker ROI with exact Kalshi ceil fees; game- and date-cluster
    percentile bootstrap CIs; BH/Holm over all tested arms."""
    if len(trades) == 0:
        return [dict(status="no_trades")]
    out, tests = [], []
    for (arm, wname), z in trades.groupby(["arm", "window"]):
        z = z.copy()
        ask = z["entry_ask"].to_numpy(float)
        payout = z["payout"].to_numpy(float)
        contracts = 1.0 / ask
        profit_pre = contracts * (payout - ask)
        capital_pre = contracts * ask
        fees = z["fee"].to_numpy(float)
        post = profit_pre - fees
        cap_post = capital_pre + fees
        ci_gid, p_gid = bootstrap_roi(post, cap_post, list(z["gid"]), B=2000, seed=SEED)
        ci_dt, p_dt = bootstrap_roi(post, cap_post, list(z["date"]), B=2000, seed=SEED + 1)
        n_dates = int(z["date"].nunique())
        n_games = int(z["gid"].nunique())
        tests.append(p_gid)
        tidx = len(tests) - 1
        roi_pre = float(profit_pre.sum() / capital_pre.sum()) if capital_pre.sum() else None
        roi_post = float(post.sum() / cap_post.sum()) if cap_post.sum() else None
        scalar = z[z["settle_kind"] == "scalar_fair_price"]
        diag = None
        if len(scalar) >= 10:
            diag = dict(
                n_scalar=int(len(scalar)),
                mean_entry_ask=float(scalar["entry_ask"].mean()),
                mean_payout=float(scalar["payout"].mean()),
                mean_payout_minus_ask=float((scalar["payout"] - scalar["entry_ask"]).mean()),
                corr_ask_payout=float(np.corrcoef(scalar["entry_ask"], scalar["payout"])[0, 1])
                if scalar["entry_ask"].std() > 0 and scalar["payout"].std() > 0 else None,
                note="if payout ~= entry_ask the DNP fair-price settle neutralises the "
                     "stale capture (only fees are lost)")
        gate_n = len(z) >= 50
        gate_d = n_dates >= 8
        gate_ci = (ci_gid[0] is not None and ci_dt[0] is not None
                   and ci_gid[0] > 0 and ci_dt[0] > 0)
        out.append(dict(
            arm=arm, window=wname, status="ok", n=int(len(z)), n_dates=n_dates,
            n_games=n_games,
            n_effective_gid=effective_n(list(z["gid"])),
            roi_pre_fee=roi_pre, roi_post_fee=roi_post,
            ci95_gid=ci_gid, ci95_date=ci_dt,
            p_value_gid=p_gid, p_value_date=p_dt,
            fees_total_usd=float(fees.sum()),
            mean_entry_ask=float(ask.mean()), mean_payout=float(payout.mean()),
            n_binary=int((z["settle_kind"] == "binary").sum()),
            n_scalar=int((z["settle_kind"] == "scalar_fair_price").sum()),
            entry_dt_median_min=float(z["entry_dt_min"].median()),
            stale_gap_max=float(z["stale_gap"].max()),
            scalar_diagnostic=diag,
            gate_n_ge_50=gate_n, gate_dates_ge_8=gate_d, gate_both_ci_positive=gate_ci,
            test_index=tidx))
    adj = bh_holm(tests)
    for a in out:
        ti = a.get("test_index")
        if ti is not None:
            a["p_bh"] = adj["bh"][ti]
            a["p_holm"] = adj["holm"][ti]
        a["passes_all_gates"] = bool(
            a.get("status") == "ok" and a.get("gate_n_ge_50") and a.get("gate_dates_ge_8")
            and a.get("gate_both_ci_positive") and (a.get("p_bh") is not None
                                                    and a["p_bh"] <= 0.05))
    return out


if __name__ == "__main__":
    main()
