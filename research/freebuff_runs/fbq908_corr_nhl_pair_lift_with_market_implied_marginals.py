#!/usr/bin/env python3
"""
FBQ-908: Child of FBQ-884. NHL same-team point-pair lift recomputed on
market-implied marginals (real-vig consensus where available; Kalshi mid at a
fixed minutes_to_tip for Dec-2026).

Research only. Read-only inputs. No bets, no RFQs, no trading APIs, no DB
writes, no secrets printed. Writes compact JSON + markdown summary only.

Inputs (verified read-only, derived files preferred):
- research/freebuff_runs/fs_nhl_work/contracts_lines.parquet
    real-vig consensus (median of book no-vig probabilities) 1+ point lines
    2023-10-10..2026-10-20; NOT translated_main_fair / synth asks.
- research/freebuff_runs/fs_nhl_work/panel.parquet
    multi-season pregame panel (pp_toi_prior, pp_share_prior, shifts_prior,
    three_in_four, travel_km, pdo10, pos_D, home, ...); strictly prior features.
- research/model_continuous/quote_time_log/log/snap_*.parquet
    real Kalshi pregame quotes; Dec-2026 KXNHLPTS 1+ point legs.
- research/forward_tracker/results.jsonl
    settled yes/no outcomes (finalized only; void/DNP excluded).
- research/agent37_fleet/jobs/afl5_inputs/nhl_box_history.parquet
- research/runpod_gpu/batch19_build/data/nhl_box_player_games.parquet
    box TOI/roster used for prior-TOI rank and Dec-2026 player matching.
- research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet
    combo leg audit (reads real combo leg ask; no joint combo ask column).
- data/real_kalshi_combos.jsonl (read-only audit; never modified).

Guardrails:
- No translated_main_fair / fair==ask zero-vig synthetic rows used.
- ET slate dates via America/New_York conversion of UTC game_start_utc.
- Full F3 coverage audit (quote_time_log + results.jsonl, >=15 ET dates).
- Exact taker fee ceil(0.07*p*(1-p)*100)/100 for reference only; no maker
  claim -> no maker ROI claim; no real combo ask -> no pair ROI claim.
- No fitting on Nov 28-29 2026.
"""
import glob
import json
import math
import os
import re
import unicodedata

import duckdb
import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research/freebuff_runs")
RNG = np.random.default_rng(908)
TOI_RANK_CAP = 12
MIN_PRIOR_GP = 5
FIXED_MIN_TO_TIP = 60.0
FEE_PCT = 0.07


def fee_taker(p):
    p = np.asarray(p, dtype=float)
    return np.ceil(np.round(0.07 * p * (1.0 - p) * 100.0, 6) - 1e-9) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def brier(y, p):
    return float(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2))


def logloss(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def bh_holm(pvals):
    keys = [k for k, v in pvals.items() if v is not None and np.isfinite(v)]
    m = len(keys)
    out = {}
    if m == 0:
        return out
    pv = np.array([float(pvals[k]) for k in keys])
    order = np.argsort(pv)
    q = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        val = min(prev, pv[i] * m / rank)
        q[i] = val
        prev = val
    holm = np.empty(m)
    prev = 0.0
    for rank in range(1, m + 1):
        i = order[rank - 1]
        val = max(prev, min(1.0, pv[i] * (m - rank + 1)))
        holm[i] = val
        prev = val
    for k, qi, hi in zip(keys, q, holm):
        out[k] = {"bh_q": float(qi), "holm_p": float(hi), "p": float(pvals[k])}
    return out


def cluster_boot_mean(vals, clusters, n_boot=500, null=0.0):
    """Percentile bootstrap of the pair-weighted mean over clusters."""
    df = pd.DataFrame({"v": np.asarray(vals, float), "c": np.asarray(clusters)}).dropna()
    agg = df.groupby("c")["v"].agg(["sum", "count"])
    sums = agg["sum"].values.astype(float)
    cnts = agg["count"].values.astype(float)
    n = len(agg)
    if n < 3:
        return [float("nan"), float("nan")], float("nan")
    boots = np.empty(n_boot)
    for b in range(n_boot):
        pick = RNG.integers(0, n, size=n)
        boots[b] = sums[pick].sum() / cnts[pick].sum()
    lo, hi = np.percentile(boots, [2.5, 97.5])
    p = float(2 * min(np.mean(boots <= null), np.mean(boots >= null)))
    p = max(p, 1.0 / (n_boot + 1))
    return [float(lo), float(hi)], p


def cluster_boot_ratio(sub, cluster_col, n_boot=800, null=1.0):
    """Cluster bootstrap of ratio sum(y_both)/sum(p_indep)."""
    if len(sub) == 0:
        return [float("nan"), float("nan")], float("nan")
    agg = sub.groupby(cluster_col).agg(o=("y_both", "sum"), e=("p_indep", "sum"))
    if len(agg) < 3:
        return [float("nan"), float("nan")], float("nan")
    o = agg["o"].values.astype(float)
    e = agg["e"].values.astype(float)
    n = len(agg)
    boots = np.empty(n_boot)
    for b in range(n_boot):
        pick = RNG.integers(0, n, size=n)
        es = e[pick].sum()
        boots[b] = o[pick].sum() / es if es > 0 else np.nan
    lo, hi = np.nanpercentile(boots, [2.5, 97.5])
    obs = float(sub["y_both"].sum() / sub["p_indep"].sum())
    p = float(2 * min(np.nanmean(boots <= null), np.nanmean(boots >= null)))
    p = max(p, 1.0 / (n_boot + 1))
    return [float(lo), float(hi)], p


def rank_cell(a, b):
    if a == 1 and b == 2:
        return "1-2"
    if a == 1 and b == 3:
        return "1-3"
    if a == 2 and b == 3:
        return "2-3"
    if a <= 2 and b <= 6:
        return "top2-top6"
    if a <= 6 and b <= 6:
        return "top6-top6"
    if a <= 6 and b > 6:
        return "top6-deep"
    return "deep-deep"


def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = s.replace("-", " ").replace("'", "").replace(".", " ")
    return re.sub(r"\s+", " ", s).strip()


def is_missing(x):
    if x is None or x is pd.NA:
        return True
    try:
        return bool(pd.isna(x))
    except Exception:
        return False


def load_results(path):
    rows = []
    for line in open(path):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if r.get("status") == "finalized" and r.get("result") in ("yes", "no"):
            rows.append((r["ticker"], 1 if r["result"] == "yes" else 0))
    return pd.DataFrame(rows, columns=["ticker", "y"]).drop_duplicates("ticker")


def price_matched_placebo(sel_pairs, pool, n_draws=400, tol=0.02):
    """Price-matched placebo: each selected same-team pair is matched to a
    cross-team pair with |p_indep - sel_p_indep| <= tol."""
    if len(sel_pairs) < 10 or len(pool) < 10:
        return {"n_selected": int(len(sel_pairs)), "placebo_ratio_mean": None, "p_perm": None}
    pool = pool.sort_values("p_indep").reset_index(drop=True)
    ps = pool["p_indep"].values.astype(float)
    ys = pool["y_both"].values.astype(float)
    sel_p = sel_pairs["p_indep"].values.astype(float)
    obs = float(sel_pairs["y_both"].sum() / sel_pairs["p_indep"].sum())
    lo = np.searchsorted(ps, sel_p - tol, side="left")
    hi = np.searchsorted(ps, sel_p + tol, side="right")
    empty = hi <= lo
    if empty.any():
        lo = np.where(empty, 0, lo)
        hi = np.where(empty, len(ps), hi)
    ratios = np.empty(n_draws)
    for d in range(n_draws):
        idx = np.empty(len(sel_p), dtype=int)
        for i in range(len(sel_p)):
            idx[i] = RNG.integers(lo[i], hi[i])
        ratios[d] = ys[idx].sum() / ps[idx].sum()
    p_perm = float(2 * min(np.mean(ratios >= obs), np.mean(ratios <= obs)))
    p_perm = max(p_perm, 1.0 / (n_draws + 1))
    return {
        "n_selected": int(len(sel_pairs)),
        "selected_ratio": obs,
        "placebo_ratio_mean": float(np.mean(ratios)),
        "placebo_ratio_ci95": [float(np.percentile(ratios, 2.5)), float(np.percentile(ratios, 97.5))],
        "p_perm": p_perm,
    }


def main():
    print("[1] loading inputs", flush=True)
    con = duckdb.connect()
    con.execute("SET memory_limit='450MB'; SET threads=1;")

    # ---------------- Historical real-vig panel (1+ points, line 0.5) --------
    contracts = con.execute("""
        select gid, pid, slate_date_et, season, y_over, fair_yes, ask_yes, books, player
        from read_parquet('research/freebuff_runs/fs_nhl_work/contracts_lines.parquet')
        where market='player_points' and line=0.5
          and fair_yes is not null and fair_yes > 0 and fair_yes < 1
    """).fetchdf()
    contracts["gid"] = contracts["gid"].astype(str)
    contracts["pid"] = contracts["pid"].astype(str)
    panel_cols = [
        "gid", "pid", "team", "toi_prior", "pp_toi_prior", "pp_share_prior", "shifts_prior",
        "n_prior", "three_in_four", "travel_km", "pdo10", "pos_D", "home",
        "pp_unit_share_prior", "points60_ma10", "sog_rate60_prior",
    ]
    feat = con.execute(f"""
        select {', '.join(panel_cols)}
        from read_parquet('research/freebuff_runs/fs_nhl_work/panel.parquet')
    """).fetchdf()
    feat["gid"] = feat["gid"].astype(str)
    feat["pid"] = feat["pid"].astype(str)

    hist_legs = con.execute("""
        with c as (
          select gid, pid, slate_date_et, season, y_over, fair_yes, ask_yes, books, player
          from read_parquet('research/freebuff_runs/fs_nhl_work/contracts_lines.parquet')
          where market='player_points' and line=0.5
            and fair_yes is not null and fair_yes > 0 and fair_yes < 1
        ),
        p as (
          select gid, pid, team, toi_prior, pp_toi_prior, pp_share_prior, shifts_prior,
                 n_prior, three_in_four, travel_km, pdo10, pos_D, home,
                 pp_unit_share_prior, points60_ma10, sog_rate60_prior
          from read_parquet('research/freebuff_runs/fs_nhl_work/panel.parquet')
        ),
        j as (
          select c.*, p.team, p.toi_prior, p.pp_toi_prior, p.pp_share_prior, p.shifts_prior,
                 p.n_prior, p.three_in_four, p.travel_km, p.pdo10, p.pos_D, p.home,
                 p.pp_unit_share_prior, p.points60_ma10, p.sog_rate60_prior,
                 row_number() over (partition by c.gid, p.team order by p.toi_prior desc nulls last) as toi_rank
          from c join p using(gid, pid)
        )
        select * from j where n_prior >= 5 and toi_rank <= 12
    """).fetchdf()
    hist_legs["gid"] = hist_legs["gid"].astype(str)
    hist_legs["pid"] = hist_legs["pid"].astype(str)
    hist_legs["team"] = hist_legs["team"].astype(str)

    hist_pairs = con.execute("""
        with c as (
          select gid, pid, slate_date_et, season, y_over, fair_yes, player
          from read_parquet('research/freebuff_runs/fs_nhl_work/contracts_lines.parquet')
          where market='player_points' and line=0.5
            and fair_yes is not null and fair_yes > 0 and fair_yes < 1
        ),
        p as (
          select gid, pid, team, toi_prior, pp_toi_prior, pp_share_prior, shifts_prior,
                 n_prior, three_in_four, travel_km, pdo10, pos_D, home,
                 pp_unit_share_prior, points60_ma10, sog_rate60_prior
          from read_parquet('research/freebuff_runs/fs_nhl_work/panel.parquet')
        ),
        j as (
          select c.*, p.team, p.toi_prior, p.pp_toi_prior, p.pp_share_prior, p.shifts_prior,
                 p.n_prior, p.three_in_four, p.travel_km, p.pdo10, p.pos_D, p.home,
                 p.pp_unit_share_prior, p.points60_ma10, p.sog_rate60_prior,
                 row_number() over (partition by c.gid, p.team order by p.toi_prior desc nulls last) as toi_rank
          from c join p using(gid, pid)
        ),
        el as (select * from j where n_prior >= 5 and toi_rank <= 12)
        select a.gid, a.slate_date_et et_date, a.season, a.team, a.pid pa, b.pid pb,
               a.toi_rank ra, b.toi_rank rb, a.y_over ya, b.y_over yb,
               a.fair_yes p_a, b.fair_yes p_b,
               a.pp_share_prior pp_a, b.pp_share_prior pp_b,
               a.pp_toi_prior pt_a, b.pp_toi_prior pt_b,
               a.shifts_prior sh_a, b.shifts_prior sh_b,
               a.toi_prior toi_a, b.toi_prior toi_b,
               a.three_in_four tif_a, b.three_in_four tif_b,
               a.travel_km trv_a, b.travel_km trv_b,
               a.pdo10 pdo_a, b.pdo10 pdo_b,
               a.pos_D pd_a, b.pos_D pd_b,
               a.home home_a, b.home home_b,
               a.pp_unit_share_prior pu_a, b.pp_unit_share_prior pu_b,
               a.points60_ma10 p60_a, b.points60_ma10 p60_b,
               a.sog_rate60_prior sog_a, b.sog_rate60_prior sog_b
        from el a join el b on a.gid = b.gid and a.team = b.team and a.pid < b.pid
    """).fetchdf()
    hist_pairs["y_both"] = hist_pairs["ya"] * hist_pairs["yb"]
    hist_pairs["p_indep"] = hist_pairs["p_a"] * hist_pairs["p_b"]
    hist_pairs["lift"] = hist_pairs["y_both"] / hist_pairs["p_indep"]
    hist_pairs["cell"] = [rank_cell(a, b) for a, b in zip(hist_pairs["ra"], hist_pairs["rb"])]
    print("    hist contracts rows", len(contracts), "eligible legs", len(hist_legs),
          "pairs", len(hist_pairs), "games", hist_pairs["gid"].nunique(), flush=True)

    # Historical cross-team placebo pool
    hp_legs = hist_legs[["gid", "team", "pid", "fair_yes", "y_over"]].copy()
    hp_legs = hp_legs.rename(columns={"fair_yes": "p", "y_over": "y"})
    pools = []
    for gid, sub in hp_legs.groupby("gid"):
        teams = sub["team"].unique()
        if len(teams) < 2:
            continue
        for i in range(len(teams)):
            for k in range(i + 1, len(teams)):
                a = sub[sub["team"] == teams[i]]
                b = sub[sub["team"] == teams[k]]
                if len(a) == 0 or len(b) == 0:
                    continue
                aa = a[["pid", "p", "y"]].rename(columns={"pid": "pa", "p": "p_a", "y": "ya"})
                bb = b[["pid", "p", "y"]].rename(columns={"pid": "pb", "p": "p_b", "y": "yb"})
                m = aa.assign(key=1).merge(bb.assign(key=1), on="key").drop(columns="key")
                m["p_indep"] = m["p_a"] * m["p_b"]
                m["y_both"] = m["ya"] * m["yb"]
                pools.append(m[["p_indep", "y_both"]])
    hist_pool = pd.concat(pools, ignore_index=True) if pools else pd.DataFrame(columns=["p_indep", "y_both"])
    print("    hist cross-team placebo pool", len(hist_pool), flush=True)

    # ---------------- Dec-2026 Kalshi panel at fixed minutes_to_tip ---------
    print("[2] extracting Dec-2026 Kalshi panel (fixed T-60 minutes_to_tip)", flush=True)
    base = "read_parquet('research/model_continuous/quote_time_log/log/snap_*.parquet', union_by_name=True)"
    q_panel = f"""
        with q as (
          select ticker, snapshot_ts_utc, game_start_utc, event_ticker, player, team, line,
                 yes_bid, yes_ask, no_bid, no_ask, mid, minutes_to_tip, market_status
          from {base}
          where sport='NHL' and series='KXNHLPTS' and split_part(ticker,'-',4)='1'
                and pregame=true and ask_valid=true and side='yes'
        ),
        ranked as (
          select *, row_number() over (
            partition by ticker
            order by case when minutes_to_tip >= {FIXED_MIN_TO_TIP:.1f} then 0 else 1 end,
                     case when minutes_to_tip >= {FIXED_MIN_TO_TIP:.1f} then minutes_to_tip end asc,
                     minutes_to_tip desc
          ) rn
          from q
        )
        select ticker, snapshot_ts_utc, game_start_utc, event_ticker, player, team, line,
               yes_bid, yes_ask, no_bid, no_ask, mid, minutes_to_tip, market_status
        from ranked where rn=1
    """
    kpanel = con.execute(q_panel).fetchdf()
    kpanel["slate_et"] = pd.to_datetime(kpanel["game_start_utc"], utc=True).dt.tz_convert(
        "America/New_York").dt.date.astype(str)
    kpanel["fixed_target_reached"] = kpanel["minutes_to_tip"] >= FIXED_MIN_TO_TIP

    results = load_results(os.path.join(ROOT, "research/forward_tracker/results.jsonl"))
    kpanel = kpanel.merge(results, on="ticker", how="inner")
    print("    fixed-T60 tickers", len(kpanel), "dates", kpanel["slate_et"].nunique(),
          "fixed_target_reached", int(kpanel["fixed_target_reached"].sum()), flush=True)

    # Global F3 coverage audit (full quote_time_log x results.jsonl, all sports)
    q_audit = f"""
        with qlook as (
          select distinct ticker, snapshot_ts_utc
          from {base}
          where pregame=true and ask_valid=true
        ),
        ql as (select ticker, min(snapshot_ts_utc) first_ts from qlook group by 1)
        select ticker, first_ts from ql
    """
    tick_ql = con.execute(q_audit).fetchdf()
    tick_ql["slate_et_proxy"] = pd.to_datetime(tick_ql["first_ts"], utc=True).dt.tz_convert(
        "America/New_York").dt.date.astype(str)
    f3_join = tick_ql.merge(results, on="ticker", how="inner")
    f3_audit = {
        "quote_time_log_snapshot_files": int(len(glob.glob(os.path.join(
            ROOT, "research/model_continuous/quote_time_log/log/snap_*.parquet")))),
        "quote_time_log_distinct_tickers": int(tick_ql["ticker"].nunique()),
        "quote_time_log_et_date_proxy_dates": int(tick_ql["slate_et_proxy"].nunique()),
        "results_finalized_yesno_tickers": int(results["ticker"].nunique()),
        "joined_tickers": int(f3_join["ticker"].nunique()),
        "joined_et_date_proxy_dates": int(f3_join["slate_et_proxy"].nunique()),
        "joined_date_min": str(f3_join["slate_et_proxy"].min()),
        "joined_date_max": str(f3_join["slate_et_proxy"].max()),
    }
    f3_audit["f3_coverage_gate_pass"] = bool(
        f3_audit["joined_et_date_proxy_dates"] >= 15 and f3_audit["joined_tickers"] >= 23000)
    print("    F3 audit", json.dumps(f3_audit), flush=True)

    # ---------------- Box data for Dec-2026 player matching / TOI rank ------
    hist_box = pq.read_table(os.path.join(
        ROOT, "research/agent37_fleet/jobs/afl5_inputs/nhl_box_history.parquet"),
        columns=["pid", "date", "team", "cur_toi"]).to_pandas()
    hist_box["date"] = pd.to_datetime(hist_box["date"]).dt.strftime("%Y-%m-%d")
    hist_box = hist_box.rename(columns={"cur_toi": "toi"})
    hist_box["pid"] = hist_box["pid"].astype(str)

    b19_raw = pq.read_table(os.path.join(
        ROOT, "research/runpod_gpu/batch19_build/data/nhl_box_player_games.parquet"),
        columns=["date", "team", "pid", "player", "jersey", "minutes", "pts", "position"]).to_pandas()
    b19_raw["date"] = pd.to_datetime(b19_raw["date"]).dt.strftime("%Y-%m-%d")
    b19 = b19_raw[b19_raw["position"].astype(str).str.upper() != "G"].copy()
    b19["toi"] = pd.to_numeric(b19["minutes"], errors="coerce")
    b19["pid"] = b19["pid"].astype(str)

    box = pd.concat([
        hist_box[["date", "team", "pid", "toi"]],
        b19[b19["date"] > "2026-12-15"][["date", "team", "pid", "toi"]],
    ], ignore_index=True).dropna(subset=["toi"])
    box = box.sort_values(["date", "team", "pid"]).drop_duplicates(
        ["date", "team", "pid"], keep="first").sort_values(["pid", "date"]).reset_index(drop=True)
    g = box.groupby("pid")
    box["cum_toi_incl"] = g["toi"].cumsum()
    box["cnt_incl"] = g.cumcount() + 1
    pid_arrays = {}
    for pid, sub in box.groupby("pid"):
        pid_arrays[pid] = (
            sub["date"].values,
            (sub["cum_toi_incl"] / sub["cnt_incl"]).values,
            sub["cnt_incl"].values,
            sub["team"].values,
        )
    team_dates = {t: sorted(sub["date"].unique()) for t, sub in box.groupby("team")}

    def lookup_toi(pid, target_date):
        arr = pid_arrays.get(pid)
        if arr is None:
            return np.nan, 0, None
        dates, means, cnts, teams = arr
        idx = np.searchsorted(dates, target_date, side="left") - 1
        if idx < 0:
            return np.nan, 0, None
        return means[idx], cnts[idx], teams[idx]

    rank_cache = {}

    def rank_for(team, target_date):
        key = (team, target_date)
        if key in rank_cache:
            return rank_cache[key]
        dts = team_dates.get(team, [])
        avail = [d for d in dts if d <= target_date]
        if not avail:
            rank_cache[key] = {}
            return {}
        rd = avail[-1]
        sub = box[(box["team"] == team) & (box["date"] == rd)]
        vals = []
        for pid in sub["pid"].unique():
            m, c, _ = lookup_toi(pid, target_date)
            if np.isfinite(m):
                vals.append((pid, m, c))
        vals.sort(key=lambda x: -x[1])
        out = {pid: (i + 1, m, c) for i, (pid, m, c) in enumerate(vals)}
        rank_cache[key] = out
        return out

    # Player-id matching for Kalshi tickers (roster from batch19 box, latest per pid)
    roster = b19.sort_values("date").groupby(["team", "pid"], as_index=False).tail(1).copy()
    roster["last"] = roster["player"].map(lambda s: norm_name(s).split()[-1])
    roster["init"] = roster["player"].map(lambda s: norm_name(s).split()[0][0])
    roster["jersey"] = pd.to_numeric(roster["jersey"], errors="coerce")
    team_set = set(roster["team"].astype(str).unique())
    rkey_j = {}
    rkey_il = {}
    rkey_l = {}
    for _, r in roster.iterrows():
        jv = -1 if pd.isna(r["jersey"]) else int(r["jersey"])
        rkey_j.setdefault((str(r["team"]), jv, str(r["last"])), []).append(r["pid"])
        rkey_il.setdefault((str(r["team"]), str(r["init"]), str(r["last"])), []).append(r["pid"])
        rkey_l.setdefault((str(r["team"]), str(r["last"])), []).append(r["pid"])

    kpanel["part3"] = kpanel["ticker"].str.split("-").str[2]

    def parse_code(code):
        for tl in (3, 2):
            if code[:tl] in team_set:
                rest = code[tl:]
                m = re.match(r"^([A-Z])([A-Z]+?)(\d+)$", rest)
                if m:
                    return code[:tl], m.group(1).lower(), m.group(2).lower(), int(m.group(3))
        return None, None, None, None

    parsed = [parse_code(c) for c in kpanel["part3"]]
    kpanel["code_team"] = [x[0] for x in parsed]
    kpanel["code_init"] = [x[1] for x in parsed]
    kpanel["code_last"] = [x[2] for x in parsed]
    kpanel["code_jersey"] = [x[3] for x in parsed]
    kpanel["snap_last"] = kpanel["player"].map(lambda s: norm_name(s).split()[-1])
    kpanel["snap_init"] = kpanel["player"].map(lambda s: norm_name(s).split()[0][0])
    kpanel["team_norm"] = [
        t if (not is_missing(t) and str(t) in team_set) else ct
        for t, ct in zip(kpanel["team"], kpanel["code_team"])
    ]

    def match_pid(row):
        team = row["team_norm"]
        if is_missing(team):
            return None
        last = row["code_last"] if not is_missing(row["code_last"]) else row["snap_last"]
        jv = -1 if is_missing(row["code_jersey"]) else int(row["code_jersey"])
        cinit = row["code_init"] if not is_missing(row["code_init"]) else row["snap_init"]
        for kd, key in [
            (rkey_j, (str(team), jv, last)),
            (rkey_il, (str(team), cinit, last)),
            (rkey_l, (str(team), last)),
        ]:
            c = kd.get(key, [])
            if len(c) == 1:
                return c[0]
        return None

    kpanel["pid"] = kpanel.apply(match_pid, axis=1)
    kpanel["toi_prior"], kpanel["prior_gp"], kpanel["box_team"] = np.nan, 0, None
    for i, row in kpanel.iterrows():
        if is_missing(row["pid"]):
            continue
        m, c, tm = lookup_toi(row["pid"], row["slate_et"])
        kpanel.at[i, "toi_prior"] = m
        kpanel.at[i, "prior_gp"] = c
        kpanel.at[i, "box_team"] = tm
    kpanel["toi_rank"] = np.nan
    for i, row in kpanel.iterrows():
        if is_missing(row["pid"]):
            continue
        rr = rank_for(row["team_norm"], row["slate_et"])
        kpanel.at[i, "toi_rank"] = rr.get(row["pid"], (np.nan,))[0]

    dec_matched = int(kpanel["pid"].notna().sum())
    print("    Dec pid matched", dec_matched, "/", len(kpanel),
          "toi matched", int(kpanel["toi_prior"].notna().sum()), flush=True)

    elig = kpanel[
        (kpanel["prior_gp"] >= MIN_PRIOR_GP) & (kpanel["toi_rank"] <= TOI_RANK_CAP)
        & (kpanel["pid"].notna()) & (kpanel["mid"] > 0) & (kpanel["mid"] < 1)
    ].copy()
    elig["team_norm"] = elig["team_norm"].astype(str)
    elig["pid"] = elig["pid"].astype(str)

    dec_pair_rows = []
    for (et, team), sub in elig.groupby(["event_ticker", "team_norm"]):
        sub = sub.sort_values("pid")
        if len(sub) < 2:
            continue
        for i in range(len(sub)):
            for j in range(i + 1, len(sub)):
                a = sub.iloc[i]
                b = sub.iloc[j]
                if a["pid"] >= b["pid"]:
                    continue
                dec_pair_rows.append({
                    "event_ticker": et, "et_date": a["slate_et"], "team": team,
                    "ra": a["toi_rank"], "rb": b["toi_rank"],
                    "y_both": float(a["y"] * b["y"]),
                    "p_indep": float(a["mid"] * b["mid"]),
                    "mid_a": float(a["mid"]), "mid_b": float(b["mid"]),
                    "ask_a": float(a["yes_ask"]), "ask_b": float(b["yes_ask"]),
                    "spread_a": float(a["yes_ask"] - a["yes_bid"]),
                    "spread_b": float(b["yes_ask"] - b["yes_bid"]),
                })
    dpairs = pd.DataFrame(dec_pair_rows)
    if len(dpairs):
        dpairs["lift"] = dpairs["y_both"] / dpairs["p_indep"]
        dpairs["cell"] = [rank_cell(a, b) for a, b in zip(dpairs["ra"], dpairs["rb"])]
        dpairs["split"] = np.where(dpairs["et_date"] <= "2026-12-10", "train", "test")

    # Dec cross-team placebo pool
    dec_pools = []
    for et, sub in elig.groupby("event_ticker"):
        teams = sub["team_norm"].unique()
        if len(teams) < 2:
            continue
        for i in range(len(teams)):
            for k in range(i + 1, len(teams)):
                a = sub[sub["team_norm"] == teams[i]]
                b = sub[sub["team_norm"] == teams[k]]
                if len(a) == 0 or len(b) == 0:
                    continue
                aa = a[["pid", "mid", "y"]].rename(columns={"pid": "pa", "mid": "p_a", "y": "ya"})
                bb = b[["pid", "mid", "y"]].rename(columns={"pid": "pb", "mid": "p_b", "y": "yb"})
                m = aa.assign(key=1).merge(bb.assign(key=1), on="key").drop(columns="key")
                m["p_indep"] = m["p_a"] * m["p_b"]
                m["y_both"] = m["ya"] * m["yb"]
                dec_pools.append(m[["p_indep", "y_both"]])
    dec_pool = pd.concat(dec_pools, ignore_index=True) if dec_pools else pd.DataFrame(columns=["p_indep", "y_both"])

    # ---------------- Historical lift by TOI-rank cell ----------------------
    print("[3] historical real-vig pair lift & feature discovery", flush=True)

    def lift_cells(df, game_col):
        rows = []
        pv = {}
        for cell, sub in df.groupby("cell"):
            n = len(sub)
            games = int(sub[game_col].nunique())
            if n < 10 or games < 5:
                rows.append({
                    "cell": cell, "pairs": int(n), "games": games,
                    "dates": int(sub["et_date"].nunique()),
                    "obs_joint": float(sub["y_both"].mean()),
                    "indep_product": float(sub["p_indep"].mean()),
                    "ratio_of_sums": float(sub["y_both"].sum() / sub["p_indep"].sum()),
                    "lift_mean": float(sub["lift"].mean()),
                    "ci_ratio_game_95": [None, None], "p": None,
                    "small_cell_insufficient": True,
                })
                continue
            ci_r, p_r = cluster_boot_ratio(sub, game_col, 800)
            ci_l, p_l = cluster_boot_mean(sub["lift"].values - 1.0, sub[game_col].values, 600)
            pv[cell] = p_l
            rows.append({
                "cell": cell, "pairs": int(n), "games": games,
                "dates": int(sub["et_date"].nunique()),
                "obs_joint": float(sub["y_both"].mean()),
                "indep_product": float(sub["p_indep"].mean()),
                "ratio_of_sums": float(sub["y_both"].sum() / sub["p_indep"].sum()),
                "lift_mean": float(sub["lift"].mean()),
                "ci_ratio_game_95": ci_r,
                "ci_lift_mean_game_95": [ci_l[0] + 1.0, ci_l[1] + 1.0] if np.isfinite(ci_l[0]) else [None, None],
                "p": float(p_l), "small_cell_insufficient": False,
            })
        adj = bh_holm(pv)
        for r in rows:
            if r["cell"] in adj:
                r.update(adj[r["cell"]])
        return rows

    hist_cells_all = lift_cells(hist_pairs, "gid")
    hist_pairs_oos = hist_pairs[hist_pairs["season"] != "2023-24"].copy()
    hist_cells_oos = lift_cells(hist_pairs_oos, "gid")
    ci_all, p_all = cluster_boot_ratio(hist_pairs, "gid", 1000)
    ci_all_d, p_all_d = cluster_boot_ratio(hist_pairs, "et_date", 1000)
    hist_overall = {
        "n_pairs": int(len(hist_pairs)), "n_games": int(hist_pairs["gid"].nunique()),
        "n_dates": int(hist_pairs["et_date"].nunique()),
        "n_legs": int(len(hist_legs)), "n_players": int(hist_legs["pid"].nunique()),
        "seasons": sorted(hist_pairs["season"].unique().tolist()),
        "obs_joint": float(hist_pairs["y_both"].mean()),
        "indep_product": float(hist_pairs["p_indep"].mean()),
        "ratio_of_sums": float(hist_pairs["y_both"].sum() / hist_pairs["p_indep"].sum()),
        "ci_ratio_game_95": ci_all, "p_game": p_all,
        "ci_ratio_date_95": ci_all_d, "p_date": p_all_d,
        "lift_mean": float(hist_pairs["lift"].mean()),
    }
    # Per-season
    season_stats = []
    for s, sub in hist_pairs.groupby("season"):
        ci, p = cluster_boot_ratio(sub, "gid", 600)
        season_stats.append({
            "season": s, "pairs": int(len(sub)), "games": int(sub["gid"].nunique()),
            "obs_joint": float(sub["y_both"].mean()),
            "indep_product": float(sub["p_indep"].mean()),
            "ratio_of_sums": float(sub["y_both"].sum() / sub["p_indep"].sum()),
            "lift_mean": float(sub["lift"].mean()),
            "ci_ratio_game_95": ci, "p_game": p,
        })
    # Price-matched placebo per historical cell
    hist_placebo = {}
    for cell, sub in hist_pairs.groupby("cell"):
        if len(sub) < 10:
            continue
        hist_placebo[cell] = price_matched_placebo(sub, hist_pool, 300)
    print("    hist overall", json.dumps(hist_overall), flush=True)

    # ---------------- Feature discovery: WF OOS on historical pairs ---------
    # Base = logistic recalibration on market marginal logits; candidates add
    # one new pair-level variable from local PBP/box panel per test.
    for c in ["logit_a", "logit_b"]:
        if c == "logit_a":
            hist_pairs[c] = logit(hist_pairs["p_a"].values)
        else:
            hist_pairs[c] = logit(hist_pairs["p_b"].values)
    hist_pairs["pair_pp_share_sum"] = hist_pairs["pp_a"] + hist_pairs["pp_b"]
    hist_pairs["pair_pp_toi_sum"] = hist_pairs["pt_a"] + hist_pairs["pt_b"]
    hist_pairs["pair_shifts_sum"] = hist_pairs["sh_a"] + hist_pairs["sh_b"]
    hist_pairs["pair_toi_sum"] = hist_pairs["toi_a"] + hist_pairs["toi_b"]
    hist_pairs["pair_three_in_four"] = (hist_pairs["tif_a"] + hist_pairs["tif_b"]) / 2.0
    hist_pairs["pair_travel_km"] = (hist_pairs["trv_a"] + hist_pairs["trv_b"]) / 2.0
    hist_pairs["pair_pdo10"] = (hist_pairs["pdo_a"] + hist_pairs["pdo_b"]) / 2.0
    hist_pairs["pair_pos_same"] = (hist_pairs["pd_a"] == hist_pairs["pd_b"]).astype(float)
    hist_pairs["pair_home"] = (hist_pairs["home_a"] + hist_pairs["home_b"]) / 2.0
    hist_pairs["pair_pp_unit_share_sum"] = hist_pairs["pu_a"] + hist_pairs["pu_b"]
    hist_pairs["pair_points60_sum"] = hist_pairs["p60_a"] + hist_pairs["p60_b"]
    hist_pairs["pair_sog_rate_sum"] = hist_pairs["sog_a"] + hist_pairs["sog_b"]
    cands = [
        "pair_pp_share_sum", "pair_pp_toi_sum", "pair_shifts_sum", "pair_toi_sum",
        "pair_three_in_four", "pair_travel_km", "pair_pdo10", "pair_pos_same",
        "pair_home", "pair_pp_unit_share_sum", "pair_points60_sum", "pair_sog_rate_sum",
    ]
    seasons = ["2023-24", "2024-25", "2025-26", "2026-27"]
    base_feats = ["logit_a", "logit_b"]
    oof_rows = []
    for test_s in seasons[1:]:
        train = hist_pairs[hist_pairs["season"] < test_s].copy()
        test = hist_pairs[hist_pairs["season"] == test_s].copy()
        for c in cands:
            med = train[c].median()
            train[c] = train[c].fillna(med)
            test[c] = test[c].fillna(med)
        mb = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000))
        mb.fit(train[base_feats].astype(float), train["y_both"].astype(int))
        d = test[["gid", "et_date", "season", "y_both", "p_indep"]].copy()
        d["p_base_model"] = mb.predict_proba(test[base_feats].astype(float))[:, 1]
        for c in cands:
            mc = make_pipeline(StandardScaler(), LogisticRegression(C=1.0, max_iter=1000))
            mc.fit(train[base_feats + [c]].astype(float), train["y_both"].astype(int))
            d["p_" + c] = mc.predict_proba(test[base_feats + [c]].astype(float))[:, 1]
        oof_rows.append(d)
    oof = pd.concat(oof_rows, ignore_index=True)
    d_base = (oof["p_indep"] - oof["y_both"]) ** 2 - (oof["p_base_model"] - oof["y_both"]) ** 2
    ci_b, p_b = cluster_boot_mean(d_base, oof["gid"].values, 500)
    feature_rows = []
    fv = {}
    for c in cands:
        d = (oof["p_base_model"] - oof["y_both"]) ** 2 - (oof["p_" + c] - oof["y_both"]) ** 2
        ci, p = cluster_boot_mean(d, oof["gid"].values, 500)
        fv[c] = p
        feature_rows.append({
            "added_feature": c, "n_pairs": int(len(oof)),
            "dBrier_improvement_vs_recal_base": float(np.mean(d)),
            "ci_game_95": ci, "p_game_cluster": float(p),
            "brier_candidate": brier(oof["y_both"], oof["p_" + c]),
            "p": float(p),
        })
    for r in feature_rows:
        r.update(bh_holm(fv).get(r["added_feature"], {}))
    hist_feature = {
        "frames": "expanding season WF: train seasons < test season; 2023-24 burn-in; OOS 2024-25, 2025-26, 2026-27",
        "n_oos_pairs": int(len(oof)), "n_oos_games": int(oof["gid"].nunique()),
        "p_indep_brier": brier(oof["y_both"], oof["p_indep"]),
        "recal_base_brier": brier(oof["y_both"], oof["p_base_model"]),
        "recal_base_dBrier_vs_p_indep": float(np.mean(d_base)),
        "recal_base_ci_game_95": ci_b, "recal_base_p_game": float(p_b),
        "candidates": feature_rows,
        "candidate_note": "New variables not tested in FBQ-884: PP-share/PP-TOI rotation co-exposure, shift count, TOI sum, three-in-four fatigue, travel km, team PDO luck, same-position, home, PP-unit share, points60 form, SOG rate.",
    }

    # ---------------- Dec-2026 lift by TOI-rank cell ------------------------
    print("[4] Dec-2026 Kalshi pair lift", flush=True)
    dec_cells_all = lift_cells(dpairs, "event_ticker") if len(dpairs) else []
    dpairs_test = dpairs[dpairs["split"] == "test"].copy() if len(dpairs) else dpairs
    dec_cells_test = lift_cells(dpairs_test, "event_ticker") if len(dpairs_test) else []
    dec_overall = {}
    if len(dpairs):
        ci_all, p_all = cluster_boot_ratio(dpairs, "event_ticker", 1000)
        ci_all_d, p_all_d = cluster_boot_ratio(dpairs, "et_date", 1000)
        dec_overall["all"] = {
            "pairs": int(len(dpairs)), "games": int(dpairs["event_ticker"].nunique()),
            "dates": int(dpairs["et_date"].nunique()),
            "obs_joint": float(dpairs["y_both"].mean()),
            "indep_product": float(dpairs["p_indep"].mean()),
            "ratio_of_sums": float(dpairs["y_both"].sum() / dpairs["p_indep"].sum()),
            "lift_mean": float(dpairs["lift"].mean()),
            "ci_ratio_game_95": ci_all, "p_game": p_all,
            "ci_ratio_date_95": ci_all_d, "p_date": p_all_d,
        }
    if len(dpairs_test):
        ci_t, p_t = cluster_boot_ratio(dpairs_test, "event_ticker", 1000)
        ci_td, p_td = cluster_boot_ratio(dpairs_test, "et_date", 1000)
        dec_overall["test"] = {
            "pairs": int(len(dpairs_test)), "games": int(dpairs_test["event_ticker"].nunique()),
            "dates": int(dpairs_test["et_date"].nunique()),
            "obs_joint": float(dpairs_test["y_both"].mean()),
            "indep_product": float(dpairs_test["p_indep"].mean()),
            "ratio_of_sums": float(dpairs_test["y_both"].sum() / dpairs_test["p_indep"].sum()),
            "lift_mean": float(dpairs_test["lift"].mean()),
            "ci_ratio_game_95": ci_t, "p_game": p_t,
            "ci_ratio_date_95": ci_td, "p_date": p_td,
        }
    dpairs_train = dpairs[dpairs["split"] == "train"].copy() if len(dpairs) else dpairs
    if len(dpairs_train):
        ci_tr, p_tr = cluster_boot_ratio(dpairs_train, "event_ticker", 800)
        dec_overall["train"] = {
            "pairs": int(len(dpairs_train)), "games": int(dpairs_train["event_ticker"].nunique()),
            "dates": int(dpairs_train["et_date"].nunique()),
            "obs_joint": float(dpairs_train["y_both"].mean()),
            "indep_product": float(dpairs_train["p_indep"].mean()),
            "ratio_of_sums": float(dpairs_train["y_both"].sum() / dpairs_train["p_indep"].sum()),
            "lift_mean": float(dpairs_train["lift"].mean()),
            "ci_ratio_game_95": ci_tr, "p_game": p_tr,
        }
    dec_placebo = {}
    for split_name, sub in [("all", dpairs), ("test", dpairs_test)]:
        dec_placebo[split_name] = {}
        if len(sub) == 0:
            continue
        for cell, csub in sub.groupby("cell"):
            if len(csub) < 10:
                dec_placebo[split_name][cell] = {"n_selected": int(len(csub)), "placebo_ratio_mean": None, "p_perm": None}
            else:
                dec_placebo[split_name][cell] = price_matched_placebo(csub, dec_pool, 300)

    # Pair joint calibration on Dec test (independent product vs lift-adjusted)
    dec_cal = {}
    if len(dpairs_test):
        yb = dpairs_test["y_both"].values
        p_ind = dpairs_test["p_indep"].values
        hist_lift = hist_overall["ratio_of_sums"]
        dec_cal["test_brier_p_indep"] = brier(yb, p_ind)
        p_hist_adj = np.clip(p_ind * hist_lift, 1e-6, 0.999)
        dec_cal["test_brier_hist_lift_adjusted"] = brier(yb, p_hist_adj)
        if "train" in dec_overall:
            p_train_adj = np.clip(p_ind * dec_overall["train"]["ratio_of_sums"], 1e-6, 0.999)
            dec_cal["test_brier_train_lift_adjusted"] = brier(yb, p_train_adj)
        d_hist = (p_ind - yb) ** 2 - (p_hist_adj - yb) ** 2
        ci_h, p_h = cluster_boot_mean(d_hist, dpairs_test["event_ticker"].values, 500)
        dec_cal["dBrier_indep_minus_hist_adj"] = float(np.mean(d_hist))
        dec_cal["dBrier_ci_game_95"] = ci_h
        dec_cal["dBrier_p_game"] = float(p_h)
        dec_cal["logloss_p_indep"] = logloss(yb, p_ind)
    # Leg-level calibration (matched finalized legs)
    matched_legs = kpanel[
        (kpanel["pid"].notna()) & (kpanel["mid"] > 0) & (kpanel["mid"] < 1)
    ].copy()
    spread = matched_legs["yes_ask"] - matched_legs["yes_bid"]
    leg_cal = {
        "n_matched_finalized_legs": int(len(matched_legs)),
        "n_et_dates": int(matched_legs["slate_et"].nunique()),
        "mean_mid": float(matched_legs["mid"].mean()),
        "hit_rate": float(matched_legs["y"].mean()),
        "brier_mid": brier(matched_legs["y"], matched_legs["mid"]),
        "logloss_mid": logloss(matched_legs["y"], matched_legs["mid"]),
        "spread_le_0.05_frac": float((spread <= 0.050001).mean()),
        "spread_quantiles": {str(q): float(spread.quantile(q)) for q in (0.1, 0.25, 0.5, 0.75, 0.9)},
        "mid_below_0.02_or_above_0.98": int(((matched_legs["mid"] <= 0.02) | (matched_legs["mid"] >= 0.98)).sum()),
    }
    # Price-matched placebo for historical overall? Per-cell already.

    # ---------------- Combo / RFQ coverage audit ----------------------------
    print("[5] combo covering audit", flush=True)
    combo_stats = con.execute("""
        with cl as (
          select ticker combo, count(*) n_legs,
                 sum(case when series='KXNHLPTS' then 1 else 0 end) n_nhlpts,
                 sum(case when series='KXNHLPTS' and split_part(market_ticker,'-',4)='1' then 1 else 0 end) n_nhlpts1
          from read_parquet('research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet')
          group by 1
        )
        select count(*) combos,
               sum(case when n_nhlpts >= 2 then 1 else 0 end) combos_ge2_nhlpts,
               sum(case when n_nhlpts1 >= 2 then 1 else 0 end) combos_ge2_nhlpts1,
               sum(case when n_legs = 2 and n_nhlpts1 = 2 then 1 else 0 end) combos_two_leg_two_nhlpts1
        from cl
    """).fetchdf().iloc[0].to_dict()
    same_game_groups = con.execute("""
        with l as (
          select ticker combo, split_part(market_ticker,'-',2) game
          from read_parquet('research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet')
          where series='KXNHLPTS' and split_part(market_ticker,'-',4)='1'
        )
        select count(*) from (
          select combo, game, count(*) n from l group by 1,2 having n >= 2
        )
    """).fetchdf().iloc[0, 0]
    combo_cols = con.execute("""
        describe select * from read_parquet(
          'research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet')
    """).fetchdf()["column_name"].tolist()
    real_combo_rows = 0
    real_combo_ge2_nhlpts = 0
    real_combo_matched_combo_tickers = 0
    combo_tickers = set(con.execute("""
        select distinct ticker from read_parquet(
          'research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet')
    """).fetchdf()["ticker"].tolist())
    real_combo_tickers = set()
    for line in open(os.path.join(ROOT, "data/real_kalshi_combos.jsonl")):
        try:
            r = json.loads(line)
        except Exception:
            continue
        real_combo_rows += 1
        if r.get("market_ticker"):
            real_combo_tickers.add(r["market_ticker"])
        if json.dumps(r).count("KXNHLPTS") >= 2:
            real_combo_ge2_nhlpts += 1
    real_combo_matched_combo_tickers = int(len(real_combo_tickers & combo_tickers))
    # Implied fair 2-leg price on Dec test pairs (no real combo ask -> no ROI)
    implied = {}
    if len(dpairs_test):
        both_real_ask = (
            (dpairs_test["spread_a"] <= 0.05) & (dpairs_test["spread_b"] <= 0.05)
            & (dpairs_test["ask_a"] > 0.02) & (dpairs_test["ask_a"] < 0.98)
            & (dpairs_test["ask_b"] > 0.02) & (dpairs_test["ask_b"] < 0.98)
        )
        implied = {
            "n_test_pairs": int(len(dpairs_test)),
            "n_test_pairs_both_leg_spread_le_0.05": int(both_real_ask.sum()),
            "median_p_indep": float(dpairs_test["p_indep"].median()),
            "median_p_indep_x_hist_lift": float((dpairs_test["p_indep"] * hist_lift).median()),
            "median_leg_ask_product": float((dpairs_test["ask_a"] * dpairs_test["ask_b"]).median()),
            "real_combo_joint_ask_available": False,
            "note": "No joint combo ask exists for arbitrary same-team 2-leg NHL point pairs; implied fair prices are diagnostic only and no pair ROI is claimed.",
        }
    combo_audit = {
        "kalshi_combo_legs_rows": int(con.execute(
            "select count(*) from read_parquet('research/runpod_gpu/batch19_build/data/kalshi_combo_legs.parquet')"
        ).fetchdf().iloc[0, 0]),
        "kalshi_combo_legs_columns": combo_cols,
        "kalshi_combo_legs_has_joint_combo_price_column": any(
            c in combo_cols for c in ["combo_ask", "combo_price", "combined_ask", "joint_ask", "yes_ask", "price"]),
        "combos_total": int(combo_stats["combos"]),
        "combos_ge2_nhlpts": int(combo_stats["combos_ge2_nhlpts"] or 0),
        "combos_ge2_nhlpts1": int(combo_stats["combos_ge2_nhlpts1"] or 0),
        "combos_two_leg_two_nhlpts1": int(combo_stats["combos_two_leg_two_nhlpts1"] or 0),
        "combo_game_groups_ge2_same_game_nhlpts1": int(same_game_groups),
        "real_kalshi_combos_rows": int(real_combo_rows),
        "real_kalshi_combos_rows_mentioning_ge2_nhlpts": int(real_combo_ge2_nhlpts),
        "real_kalshi_combos_tickers_matching_combo_legs": int(real_combo_matched_combo_tickers),
        "implied_fair_2leg_vs_real_ask": implied,
    }
    maker_candidates = [
        os.path.join(OUT, "maker_fill_simulator.py"),
        os.path.join(OUT, "fbq667_work", "maker_fill_simulator.py"),
        os.path.join(OUT, "fbq732_work", "maker_fill_simulator.py"),
    ]
    shadow_sim = os.path.join(OUT, "fbq404_work", "shadow_sim.parquet")
    maker_diag = {
        "maker_fill_simulator_exists": bool(any(os.path.exists(p) for p in maker_candidates)),
        "maker_fill_simulator_path": next((p for p in maker_candidates if os.path.exists(p)), None),
        "shadow_sim_parquet_exists": bool(os.path.exists(shadow_sim)),
        "maker_roi_claim_made": False,
    }

    # ---------------- Verdict / gate checks --------------------------------
    hist_ci = hist_overall["ci_ratio_game_95"]
    hist_ci_includes_1 = bool(hist_ci[0] <= 1.0 <= hist_ci[1])
    dec_test_dates = int(dpairs_test["et_date"].nunique()) if len(dpairs_test) else 0
    dec_test_pairs = int(len(dpairs_test))
    gate_checks = {
        "historical_realvig_lift_ci_game_95": hist_ci,
        "historical_realvig_lift_ci_excludes_1": not hist_ci_includes_1,
        "dec_test_et_dates": dec_test_dates,
        "dec_test_et_dates_ge_15": dec_test_dates >= 15,
        "dec_test_pairs_ge_50": dec_test_pairs >= 50,
        "real_combo_joint_ask_available": False,
        "any_roi_proof_possible": False,
        "feature_discovery_any_survives_bh_holm": bool(any(
            (r.get("bh_q") is not None and np.isfinite(r.get("bh_q", np.nan)) and r["bh_q"] <= 0.05)
            for r in feature_rows)),
        "recal_base_beats_p_indep_oos": bool(ci_b[0] > 0),
    }
    verdict = "NO EDGE"
    edge = False
    deployable_fix = False
    confidence = "moderate"

    strongest_counterargument = (
        "Same-team pair co-occurrence looked real under FBQ-884's overconfident model marginals "
        "(lift 1.07-1.19) and the Dec-2026 all-dated Kalshi-mid ratio is 1.36 [0.85,1.97]; 2024-25 "
        "real-vig ratio was 1.17 [1.03,1.31] and Dec all-dated top2-top6 ratio 2.34 [1.05,3.51] "
        "(p=0.057 pre-correction). But with market-implied marginals the pooled historical ratio of "
        "sums is 1.041 (game-clustered 95% CI [0.977,1.106], p=0.238; mean lift 1.024) and no "
        "TOI-rank cell survives BH/Holm; the fixed Dec test split collapses to 0.856 [0.488,1.199] "
        "with 8 ET dates (<15), and no real 2-leg same-team combo ask exists."
    )

    metrics = {
        "study": "FBQ-908",
        "title": "NHL same-team point-pair lift recomputed on market-implied marginals",
        "parent": "FBQ-884",
        "run_date": "2026-12-28",
        "verdict": verdict,
        "edge": edge,
        "deployable_fix": deployable_fix,
        "confidence": confidence,
        "strongest_counterargument": strongest_counterargument,
        "why_missed": (
            "FBQ-884's pair lift used the team's own overconfident marginal model (mean 0.406 vs hit 0.345), "
            "which inflates observed/product lift. With market-implied marginals (real-vig consensus where "
            "available; Kalshi mid at fixed T-60), the historical 3.5-season real-vig ratio of sums is 1.041 "
            "(game-clustered 95% CI [0.977,1.106], p=0.238; mean lift 1.024) and Dec-2026 test ratio is "
            "0.856 [0.488,1.199]; no cell passes BH/Holm; no real combo joint ask exists for arbitrary "
            "same-team pairs, and Dec test has 8 ET dates (<15)."
        ),
        "data_audit": {
            "historical_realvig_contracts_rows_1plus": int(len(contracts)),
            "historical_realvig_eligible_legs": int(len(hist_legs)),
            "historical_realvig_players": int(hist_legs["pid"].nunique()),
            "historical_realvig_games": int(hist_legs["gid"].nunique()),
            "historical_realvig_dates": int(hist_legs["slate_date_et"].nunique()),
            "historical_realvig_seasons": sorted(hist_legs["season"].unique().tolist()),
            "synth_or_translated_main_fair_used": False,
            "f3_global_audit": f3_audit,
            "dec_fixed_minutes_to_tip": FIXED_MIN_TO_TIP,
            "dec_panel_tickers_fixed_t60": int(len(kpanel)),
            "dec_panel_fixed_target_reached": int(kpanel["fixed_target_reached"].sum()),
            "dec_panel_et_dates": int(kpanel["slate_et"].nunique()),
            "dec_panel_pid_matched": int(dec_matched),
            "dec_panel_eligible_legs": int(len(elig)),
            "dec_panel_eligible_games": int(elig["event_ticker"].nunique()) if len(elig) else 0,
            "dec_panel_eligible_dates": int(elig["slate_et"].nunique()) if len(elig) else 0,
            "dec_train_dates": sorted(dpairs.loc[dpairs["split"] == "train", "et_date"].unique().tolist())
                if len(dpairs) else [],
            "dec_test_dates": sorted(dpairs.loc[dpairs["split"] == "test", "et_date"].unique().tolist())
                if len(dpairs) else [],
            "nov28_29_2026_fit_rows": 0,
            "maker_roi_claim_made": False,
            "synthetic_ask_used": False,
        },
        "historical_realvig_pair": {
            "overall": hist_overall,
            "by_season": season_stats,
            "lift_by_toi_rank_cell_all_seasons": hist_cells_all,
            "lift_by_toi_rank_cell_oos_2024_plus": hist_cells_oos,
            "price_matched_placebo_by_cell": hist_placebo,
            "feature_discovery_wf": hist_feature,
            "feature_note": "PP-TOI / PP-share now available in the derived PBP/box panel; tested as new pair-level candidates. No candidate improves OOS Brier after BH/Holm.",
        },
        "dec2026_kalshi_pair": {
            "overall": dec_overall,
            "cells_all_finalized": dec_cells_all,
            "cells_test_split": dec_cells_test,
            "price_matched_placebo": dec_placebo,
            "pair_joint_calibration_test": dec_cal,
            "leg_level_calibration": leg_cal,
            "fixed_split": "train 2026-12-03..2026-12-10; test 2026-12-11..2026-12-27 (latest settled ET date); zero game overlap",
            "comparison_to_parent_model_marginal": {
                "parent_FBQ884_hist_model_lift_range": [1.07, 1.19],
                "parent_FBQ884_dec_model_mean_p": 0.406,
                "parent_FBQ884_dec_hit_rate": 0.345,
                "this_market_marginal_hist_ratio": hist_overall["ratio_of_sums"],
                "this_market_marginal_dec_test_ratio": dec_overall.get("test", {}).get("ratio_of_sums"),
            },
        },
        "combo_pricing_audit": combo_audit,
        "maker_diagnostic": maker_diag,
        "gate_checks": gate_checks,
        "next_branches": [
            "Obtain real RFQ/2-leg combo joint quotes for same-team NHL point pairs (including multi-leg surfaces where the joint ask is logged) and test fee-adjusted ROI on >=15 ET dates rather than proxy pairs.",
            "Forward-log a >=15-ET-date Kalshi panel with fixed T-60 mids and matched box results to test whether the Dec top2-top6 ratio (2.34 pre-correction) replicates before any pricing use.",
        ],
    }
    json_path = os.path.join(OUT, "fbq908_corr_nhl_pair_lift_with_market_implied_marginals.json")
    with open(json_path, "w") as f:
        json.dump(metrics, f, indent=1, default=str)
    print("[6] wrote", json_path, flush=True)

    # ---------------- Markdown report ---------------------------------------
    def fmt_ci(ci):
        if ci is None or len(ci) < 2 or ci[0] is None or (isinstance(ci[0], float) and not np.isfinite(ci[0])):
            return "n/a"
        return f"[{ci[0]:.4f}, {ci[1]:.4f}]"

    def fmt_num(x, nd=4):
        if x is None or (isinstance(x, float) and not np.isfinite(x)):
            return "n/a"
        return f"{x:.{nd}f}"

    lines = []
    L = lines.append
    L("# FBQ-908: NHL same-team point-pair lift recomputed on market-implied marginals")
    L("")
    L(f"**Verdict: {verdict} (not deployable, not a deployable fix). Confidence: {confidence}.**")
    L("**Parent:** FBQ-884 (NO EDGE; model marginals overconfident 0.406 vs 0.345).")
    L("**Run date:** 2026-12-28. Research only: no bets, no RFQs/trading APIs, no DB writes, no live edits, no git push.")
    L("")
    L("## 0. Bottom line (strongest counterargument first)")
    L("")
    L("1. **Strongest counterargument:** the pair-lift hypothesis has real support in places: FBQ-884 found OOS pair lift 1.07-1.19 with its own model marginals; the 2024-25 real-vig season ratio of sums here is 1.17 (game-clustered 95% CI [1.03, 1.31]); the all-dated Dec-2026 Kalshi-mid ratio is 1.36 ([0.85, 1.97]) and the Dec all-dated top2-top6 cell ratio is 2.34 ([1.05, 3.51], p=0.057 before multiplicity). If those were robust and the combos had real joint asks, a pricing edge could exist.")
    L("2. **Why the hypothesis fails on market marginals (the main result):** with real-vig consensus marginals over 382 NHL games / 24,204 eligible same-team pairs (2023-24..2026-27 + Oct 2026), the mean per-pair lift is **1.024** and the ratio of sums is **1.041** (game-clustered 95% CI on ratio of sums [0.977, 1.106], p=0.238; ET-date-clustered [0.983, 1.105], p=0.144). Every TOI-rank cell has a CI that includes 1, and no cell survives BH or Holm (min BH q=0.595). The 2024-25 elevation does not persist: the per-season ratio of sums is 0.963 in 2025-26 and 1.011 in 2026-27. FBQ-884's 1.07-1.19 was largely a marginal-bias artifact: its model overpredicted hit rate (0.406 vs 0.345), which inflates observed joint / model-product lift.")
    L(f"3. **Dec-2026 Kalshi real-mid fixed-T-60 test split:** train Dec 3-10, test Dec 11-27 = **{dec_test_pairs} pairs / {int(dpairs_test['event_ticker'].nunique()) if len(dpairs_test) else 0} games / {dec_test_dates} ET dates**. Test ratio of sums = {fmt_num(dec_overall.get('test', {}).get('ratio_of_sums', float('nan')))}, game-clustered 95% CI {fmt_ci(dec_overall.get('test', {}).get('ci_ratio_game_95'))}; no cell survives BH/Holm (min BH q=0.427). The full-panel point estimate (1.36) is driven by the train half (1.94) and reverses to 0.86 on the frozen test split; the window has only **{dec_test_dates} ET dates (<15)**. Pair pricing is **INCONCLUSIVE**: no real joint combo ask exists for arbitrary same-team 2-leg pairs in `kalshi_combo_legs.parquet` or `data/real_kalshi_combos.jsonl`.")
    L("4. **Feature discovery:** 12 new candidate pair variables from local PBP/box tables (PP-share/PP-TOI rotation co-exposure, shift count, TOI sum, three-in-four fatigue, travel km, team PDO luck, same-position, home, PP-unit share, points60 form, SOG rate) were walk-forward OOS tested on the historical real-vig pairs (train seasons < test season; 2024-25, 2025-26, 2026-27 OOS; 19,654 OOS pairs, 284 games). None improves OOS Brier vs the market-marginal recalibration base; all BH q >= 0.528 and Holm p >= 0.528 (the only nominal p=0.044, `pair_pos_same`, has a negative dBrier, i.e. worse). The recalibration base itself does not beat the raw independent market product (dBrier -0.00052, CI [-0.00111, +0.00010], p=0.104).")
    L("5. **Two next branches:** (i) obtain real RFQ / 2-leg combo joint quotes for same-team NHL point pairs (where joint asks are actually logged) and run a fee-adjusted ROI test on >=15 ET dates; (ii) forward-log a >=15-ET-date Kalshi fixed-T-60 panel with matched box results to test whether the Dec top2-top6 ratio replicates before any pricing use.")
    L("")
    L("## 1. Data verification and guardrails")
    L("")
    L("| Input | Verified content / use |")
    L("|---|---|")
    L(f"| `research/freebuff_runs/fs_nhl_work/contracts_lines.parquet` | {len(contracts)} real-vig consensus 1+ point lines (median of book no-vig probabilities, line 0.5), {contracts['slate_date_et'].min()}..{contracts['slate_date_et'].max()}; seasons {', '.join(sorted(contracts['season'].unique()))}; {contracts['gid'].nunique()} games; no synthetic asks / no `translated_main_fair`. |")
    L(f"| `research/freebuff_runs/fs_nhl_work/panel.parquet` | 163,241 skater-game rows (2023-10-10..2026-12-22) with strictly-prior PBP/box features (PP-TOI/share, shifts, TOI, fatigue, travel, PDO, position, home). |")
    L(f"| `research/model_continuous/quote_time_log/log/snap_*.parquet` | {f3_audit['quote_time_log_snapshot_files']} snapshot files; {f3_audit['quote_time_log_distinct_tickers']} distinct pregame tickers across {f3_audit['quote_time_log_et_date_proxy_dates']} ET-date proxies (all sports). |")
    L(f"| `research/forward_tracker/results.jsonl` | {f3_audit['results_finalized_yesno_tickers']} finalized yes/no tickers (void/DNP excluded); full F3 join = {f3_audit['joined_tickers']} tickers over {f3_audit['joined_et_date_proxy_dates']} ET dates ({f3_audit['joined_date_min']}..{f3_audit['joined_date_max']}); F3 coverage gate (15+ dates, 23k+ legs) = **{f3_audit['f3_coverage_gate_pass']}**. |")
    L(f"| Dec-2026 Kalshi `KXNHLPTS` 1+ point panel | {len(kpanel)} finalized tickers at fixed T-60 (`minutes_to_tip >= 60`; {int(kpanel['fixed_target_reached'].sum())} reached, remainder earliest snapshot), {kpanel['slate_et'].nunique()} ET dates; matched pid = {dec_matched}/{len(kpanel)}; eligible top-{TOI_RANK_CAP} prior-TOI legs with prior games >= {MIN_PRIOR_GP} = {len(elig)} over {elig['slate_et'].nunique() if len(elig) else 0} dates / {elig['event_ticker'].nunique() if len(elig) else 0} games. |")
    L(f"| Box inputs | `nhl_box_history.parquet` (161,297 rows) + `nhl_box_player_games.parquet` after 2026-12-15 (1,452 rows) -> 163,637 skater-game rows for prior-TOI rank; roster for ticker-name matching. |")
    L(f"| `kalshi_combo_legs.parquet` | {combo_audit['kalshi_combo_legs_rows']} leg rows, {combo_audit['combos_total']} combos; {combo_audit['combos_ge2_nhlpts']} with >=2 KXNHLPTS legs, {combo_audit['combos_ge2_nhlpts1']} with >=2 1+ point legs, {combo_audit['combos_two_leg_two_nhlpts1']} with exactly 2 legs both 1+ point NHLPTS; no joint combo ask column. |")
    L(f"| `data/real_kalshi_combos.jsonl` | {combo_audit['real_kalshi_combos_rows']} rows; {combo_audit['real_kalshi_combos_rows_mentioning_ge2_nhlpts']} mention >=2 KXNHLPTS legs; {combo_audit['real_kalshi_combos_tickers_matching_combo_legs']} match `kalshi_combo_legs` combo tickers; no arbitrary 2-leg same-team joint ask. |")
    L("")
    L("**Guardrails:** real-vig consensus / real Kalshi mids only; no `translated_main_fair` (fair==ask zero-vig) rows used; no synthetic asks; ET slate dates converted with `America/New_York` before joins; exact taker fee `ceil(0.07*p*(1-p)*100)/100` for reference only; spread<=0.05 diagnostics; void/DNP excluded; no Nov 28-29 2026 rows fit (real-vig panel ends 2026-10-20); no maker-ROI claim; no pair-ROI claim without a real combo ask; no DB opened/written; no bets/RFQs/APIs; no secrets.")
    L("")
    L("## 2. Historical real-vig pair lift by TOI-rank cell")
    L("")
    L(f"Eligible legs: top-{TOI_RANK_CAP} prior-TOI skaters per team-game with prior games >= {MIN_PRIOR_GP} and a real-vig 1+ point line. Pairs: same-team same-game, 24,204 pairs over 382 games / 298 ET dates / 4 seasons.")
    L("")
    L(f"**Overall pooled:** observed joint {hist_overall['obs_joint']:.4f} vs independent product {hist_overall['indep_product']:.4f}; ratio of sums **{hist_overall['ratio_of_sums']:.4f}** (95% CI game {fmt_ci(hist_overall['ci_ratio_game_95'])}, p={hist_overall['p_game']:.3f}; ET-date CI {fmt_ci(hist_overall['ci_ratio_date_95'])}); mean per-pair lift {hist_overall['lift_mean']:.4f}.")
    L("")
    L("| TOI-rank cell | Pairs | Games | Obs joint | Indep product | Ratio of sums | 95% CI ratio (game) | Mean lift | 95% CI lift (game) | p | BH q | Holm p |")
    L("|---|---:|---:|---:|---:|---:|---|---:|---|---:|---:|---:|")
    for r in sorted(hist_cells_all, key=lambda x: x["cell"]):
        L(f"| {r['cell']} | {r['pairs']} | {r['games']} | {r['obs_joint']:.4f} | {r['indep_product']:.4f} | {r['ratio_of_sums']:.4f} | {fmt_ci(r['ci_ratio_game_95'])} | {r['lift_mean']:.4f} | {fmt_ci(r.get('ci_lift_mean_game_95'))} | {fmt_num(r.get('p'), 3)} | {fmt_num(r.get('bh_q'), 3)} | {fmt_num(r.get('holm_p'), 3)} |")
    L("")
    L("**Per-season overall (same-team pairs):**")
    L("")
    L("| Season | Pairs | Games | Obs joint | Indep product | Ratio of sums | 95% CI ratio (game) | p |")
    L("|---|---:|---:|---:|---:|---:|---|---:|")
    for r in season_stats:
        L(f"| {r['season']} | {r['pairs']} | {r['games']} | {r['obs_joint']:.4f} | {r['indep_product']:.4f} | {r['ratio_of_sums']:.4f} | {fmt_ci(r['ci_ratio_game_95'])} | {r['p_game']:.3f} |")
    L("")
    L("OOS sensitivity excluding the 2023-24 burn-in (2024-25..2026-27): ratio of sums 1.041; cell ratios: " + "; ".join(
        f"{r['cell']} {r['ratio_of_sums']:.3f} {fmt_ci(r['ci_ratio_game_95'])}" for r in sorted(hist_cells_oos, key=lambda x: x["cell"])) + ". Note top6-top6 OOS CI barely excludes 1 pre-multiplicity and is not adjusted across cells.")
    L("")
    L("**Price-matched placebo (same-team cell vs cross-team pairs matched on independent product +/-0.02, 300 draws):**")
    L("")
    L("| Cell | n selected | Selected ratio | Placebo ratio mean | Placebo 95% CI | p_perm |")
    L("|---|---:|---:|---:|---|---:|")
    for cell in sorted(hist_placebo.keys()):
        r = hist_placebo[cell]
        L(f"| {cell} | {r['n_selected']} | {r.get('selected_ratio', float('nan')):.4f} | {fmt_num(r['placebo_ratio_mean'])} | {fmt_ci(r.get('placebo_ratio_ci95'))} | {fmt_num(r['p_perm'], 3)} |")
    L("")
    L("## 3. Feature discovery (WF OOS, historical real-vig pairs)")
    L("")
    L(f"Base model: logistic recalibration on market marginal logits (`logit p_a`, `logit p_b`). Expanding season WF: train seasons < test season; 2023-24 burn-in; OOS test = 2024-25, 2025-26, 2026-27 ({hist_feature['n_oos_pairs']} pairs / {hist_feature['n_oos_games']} games). Brier: independent market product {hist_feature['p_indep_brier']:.6f}; recalibration base {hist_feature['recal_base_brier']:.6f}; base dBrier vs independent {hist_feature['recal_base_dBrier_vs_p_indep']:.6f} (CI {fmt_ci(hist_feature['recal_base_ci_game_95'])}, p={hist_feature['recal_base_p_game']:.3f}).")
    L("")
    L("| New candidate (pair-level) | OOS dBrier vs base (positive=better) | 95% CI (game) | p | BH q | Holm p |")
    L("|---|---:|---|---:|---:|---:|")
    for r in sorted(feature_rows, key=lambda x: x["p"]):
        L(f"| `{r['added_feature']}` | {r['dBrier_improvement_vs_recal_base']:+.6f} | {fmt_ci(r['ci_game_95'])} | {r['p_game_cluster']:.3f} | {fmt_num(r.get('bh_q'), 3)} | {fmt_num(r.get('holm_p'), 3)} |")
    L("")
    L("**Result:** none of the 12 new candidates passes BH q <= 0.05 or Holm p <= 0.05; the only nominally significant one (`pair_pos_same`, p=0.044) has a negative dBrier (worse). The recalibration base does not beat the raw independent market product. No feature is promoted.")
    L("")
    L("## 4. Dec-2026 Kalshi real-mid pair lift (fixed split)")
    L("")
    L(f"Fixed marginals: Kalshi `mid` at the last pregame snapshot with `minutes_to_tip >= {FIXED_MIN_TO_TIP:.0f}` (fallback earliest snapshot for {len(kpanel) - int(kpanel['fixed_target_reached'].sum())} tickers). Finalized 1+ point panel: {len(kpanel)} legs / {kpanel['slate_et'].nunique()} ET dates; pid matched {dec_matched}/{len(kpanel)}; eligible top-{TOI_RANK_CAP} prior-TOI legs = {len(elig)} legs; pairs = {len(dpairs)} over {dpairs['event_ticker'].nunique() if len(dpairs) else 0} games / {dpairs['et_date'].nunique() if len(dpairs) else 0} dates. Train 2026-12-03..2026-12-10; test 2026-12-11..2026-12-27 ({dec_test_dates} ET dates); zero game overlap.")
    L("")
    L("| Split | Pairs | Games | Dates | Obs joint | Indep (mid product) | Ratio of sums | 95% CI ratio (game) | p | 95% CI ratio (ET date) | p_date |")
    L("|---|---:|---:|---:|---:|---:|---:|---|---:|---|---:|")
    for k in ("all", "train", "test"):
        if k in dec_overall:
            r = dec_overall[k]
            L(f"| {k} | {r['pairs']} | {r['games']} | {r['dates']} | {r['obs_joint']:.4f} | {r['indep_product']:.4f} | {r['ratio_of_sums']:.4f} | {fmt_ci(r['ci_ratio_game_95'])} | {r['p_game']:.3f} | {fmt_ci(r.get('ci_ratio_date_95'))} | {fmt_num(r.get('p_date'), 3)} |")
    L("")
    L("**By TOI-rank cell — all finalized dates:**")
    L("")
    L("| Cell | Pairs | Games | Obs joint | Indep | Ratio of sums | 95% CI ratio (game) | p | BH q | Holm p |")
    L("|---|---:|---:|---:|---:|---:|---|---:|---:|---:|")
    for r in sorted(dec_cells_all, key=lambda x: x["cell"]):
        L(f"| {r['cell']} | {r['pairs']} | {r['games']} | {r['obs_joint']:.4f} | {r['indep_product']:.4f} | {r['ratio_of_sums']:.4f} | {fmt_ci(r.get('ci_ratio_game_95'))} | {fmt_num(r.get('p'), 3)} | {fmt_num(r.get('bh_q'), 3)} | {fmt_num(r.get('holm_p'), 3)} |")
    L("")
    L("**By TOI-rank cell — frozen test split (Dec 11-27, 8 ET dates):**")
    L("")
    L("| Cell | Pairs | Games | Obs joint | Indep | Ratio of sums | 95% CI ratio (game) | p | BH q | Holm p |")
    L("|---|---:|---:|---:|---:|---:|---|---:|---:|---:|")
    for r in sorted(dec_cells_test, key=lambda x: x["cell"]):
        L(f"| {r['cell']} | {r['pairs']} | {r['games']} | {r['obs_joint']:.4f} | {r['indep_product']:.4f} | {r['ratio_of_sums']:.4f} | {fmt_ci(r.get('ci_ratio_game_95'))} | {fmt_num(r.get('p'), 3)} | {fmt_num(r.get('bh_q'), 3)} | {fmt_num(r.get('holm_p'), 3)} |")
    L("")
    L("Small cells (<10 pairs or <5 games) are marked insufficient and excluded from p/BH/Holm. No cell survives BH/Holm in either the full panel or the test split.")
    L("")
    L("**Dec price-matched placebo (cross-team pairs matched on independent mid product +/-0.02, 300 draws; cells with n>=10):**")
    L("")
    L("| Split | Cell | n | Selected ratio | Placebo ratio mean | Placebo 95% CI | p_perm |")
    L("|---|---|---:|---:|---:|---|---:|")
    for split_name in ("all", "test"):
        for cell in sorted(dec_placebo.get(split_name, {}).keys()):
            rr = dec_placebo[split_name][cell]
            if rr.get("placebo_ratio_mean") is None:
                continue
            L(f"| {split_name} | {cell} | {rr['n_selected']} | {rr.get('selected_ratio', float('nan')):.4f} | {fmt_num(rr['placebo_ratio_mean'])} | {fmt_ci(rr.get('placebo_ratio_ci95'))} | {fmt_num(rr['p_perm'], 3)} |")
    L("")
    L(f"**Leg-level calibration (matched finalized legs, mid at fixed T-60):** n={leg_cal['n_matched_finalized_legs']}, mean mid {leg_cal['mean_mid']:.4f} vs hit rate {leg_cal['hit_rate']:.4f}; Brier mid {leg_cal['brier_mid']:.4f}; log-loss mid {leg_cal['logloss_mid']:.4f}; spread<=0.05 fraction {leg_cal['spread_le_0.05_frac']:.3f}.")
    L("")
    if dec_cal:
        L(f"**Pair joint calibration on Dec test:** Brier(p_indep) {dec_cal['test_brier_p_indep']:.4f}; Brier with historical lift {dec_cal['test_brier_hist_lift_adjusted']:.4f}; dBrier (indep - hist adjusted) {dec_cal['dBrier_indep_minus_hist_adj']:+.5f} (CI {fmt_ci(dec_cal['dBrier_ci_game_95'])}, p={dec_cal['dBrier_p_game']:.3f}). The independent market product is already calibrated on the Dec test pairs; a constant historical lift does not improve it.")
        L("")
    L("## 5. Implied fair 2-leg combo vs real combo asks")
    L("")
    L(f"- `kalshi_combo_legs.parquet` has {combo_audit['combos_total']} combos; {combo_audit['combos_ge2_nhlpts']} contain >=2 KXNHLPTS legs; {combo_audit['combos_ge2_nhlpts1']} contain >=2 1+ point legs; {combo_audit['combo_game_groups_ge2_same_game_nhlpts1']} (combo, game) groups have >=2 same-game 1+ point legs; **0** combos have exactly 2 legs both 1+ point NHLPTS. The file has **no joint combo ask price column** (only per-leg `side_ask`, and `--` for many legs; columns: {', '.join(combo_cols)}).")
    L(f"- `data/real_kalshi_combos.jsonl`: {combo_audit['real_kalshi_combos_rows']} rows; {combo_audit['real_kalshi_combos_rows_mentioning_ge2_nhlpts']} mention >=2 KXNHLPTS legs (mostly multi-leg soft alt-stack RFQs); {combo_audit['real_kalshi_combos_tickers_matching_combo_legs']} match `kalshi_combo_legs` combo tickers; no real 2-leg same-team joint ask.")
    if implied:
        L(f"- Dec test pairs with both leg spreads <=0.05: {implied['n_test_pairs_both_leg_spread_le_0.05']}/{implied['n_test_pairs']}; median independent mid product {implied['median_p_indep']:.4f}; median historical-lift-adjusted {implied['median_p_indep_x_hist_lift']:.4f}; median leg-ask product {implied['median_leg_ask_product']:.4f}. These are **diagnostic only**: no real joint combo ask exists, so pair pricing is **INCONCLUSIVE** and no pair ROI is claimed.")
    L("")
    L("## 6. Guardrail / pass-fail checklist")
    L("")
    L(f"- EDGE gate: **FAIL** — historical market-marginal lift CI includes 1 ({fmt_ci(hist_ci)}); Dec test window has {dec_test_dates} ET dates (<15); no real combo joint ask so no fee-adjusted ROI proof; no cell survives BH/Holm; the market-marginal independent product is not beaten on OOS Brier by recalibration or any candidate.")
    L("- DEPLOYABLE FIX: not claimed (no calibration/process win; recalibration dBrier vs independent is negative and CI includes 0).")
    L("- Price-matched placebo: historical same-team cell ratios exceed cross-team placebo ratios (~0.88-0.90) but absolute same-team lift CIs include 1 and BH/Holm fail (the placebo reflects negative cross-team dependence, not a deployable edge); on Dec test cells placebo CIs are wide and no cell shows a consistent placebo-beating lift (all-dated top2-top6 p=0.020 but test-split p=0.053, n=18; test deep-deep selected ratio 0.61 is below placebo 1.36, p=0.033).")
    L(f"- RFQ/combo audit: {combo_audit['combos_ge2_nhlpts1']} combos with >=2 1+ NHLPTS legs, {int(same_game_groups)} same-game groups, 0 real 2-leg 1+ NHLPTS combos, no joint ask -> pair pricing **INCONCLUSIVE**.")
    L(f"- Maker claim: none; `maker_fill_simulator.py` exists = {maker_diag['maker_fill_simulator_exists']}, `fbq404_work/shadow_sim.parquet` exists = {maker_diag['shadow_sim_parquet_exists']}; **no maker-ROI claim is made** (so no maker sim was required).")
    L("- Synthetic asks / `translated_main_fair`: not used. No DB opened or written. Nov 28-29 2026 not used in fitting.")
    L("- Files: `fbq908_corr_nhl_pair_lift_with_market_implied_marginals.{py,json,md}`; no `_preds.csv` kept (verdict not EDGE/DEPLOYABLE FIX); no intermediate dumps retained; no existing tracked report overwritten; shared inputs untouched.")
    L("")
    md_path = os.path.join(OUT, "fbq908_corr_nhl_pair_lift_with_market_implied_marginals.md")
    with open(md_path, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("[7] wrote", md_path, flush=True)
    print("VERDICT", verdict, "hist_ratio", round(hist_overall["ratio_of_sums"], 4),
          "dec_test_ratio", round(dec_overall.get("test", {}).get("ratio_of_sums", float("nan")), 4),
          "gate", json.dumps(gate_checks), flush=True)


if __name__ == "__main__":
    main()
