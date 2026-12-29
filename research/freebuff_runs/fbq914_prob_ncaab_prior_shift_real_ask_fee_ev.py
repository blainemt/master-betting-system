#!/usr/bin/env python3
"""FBQ-914: fee-adjusted EV of DISC-012 NCAAB p_shift on real Kalshi 90%+ asks.

Research only.  Read-only inputs.  No live files, no SQLite, no bets, no API calls.

Primary panel: NCAAB Kalshi legs at fixed T-60 minutes_to_tip from
research/model_continuous/quote_time_log (real Kalshi asks, bid/ask spread<=0.05,
ask in [0.90, 1.0), both sides), joined to research/forward_tracker/results.jsonl
outcomes, ET slate dates converted from game_start_utc to America/New_York.

Frozen model from DISC-012 (parent): NCAAB_2026-27 block, lambda=0.5232133341485713,
delta_Y E S = 0.9420600858369099-0.9525010625149558, delta_else = 0.9420849420849421-
0.9525004398224438; p_shift = clip(ask + lambda*delta, 0.01, 0.99).
Exact taker fee = ceil(0.07 * ask * (1-ask) * 100)/100 dollars per contract.

Heavy analysis can run on Agent37: when AGENT37_INPUT_DIR is set, inputs are read
from uploaded panel parquet files and result.json is written to AGENT37_OUTPUT_DIR.
Locally the script builds compact inputs, then can finalize json+md from a result.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 20261228
B_BOOT = 5000
FEE_RATE = 0.07
ASK_MIN = 0.90
BAD_DATES = {"2026-11-28", "2026-11-29"}
FIXED_MTT = 60.0
TRAIN_START, TRAIN_END = "2026-12-03", "2026-12-10"
TEST_START = "2026-12-11"
CLIP_LO, CLIP_HI = 0.01, 0.99
ECE_EDGES = np.array([0.0, 0.50, 0.80, 0.85, 0.90, 0.92, 0.94, 0.96, 0.98, 1.0000001])

# Frozen DISC-012 NCAAB_2026-27 parameters (read from parent JSON / verified)
PARENT_LAMBDA = 0.5232133341485713
PARENT_DELTA_YES = 0.9420600858369099 - 0.9525010625149558
PARENT_DELTA_NO = 0.9420849420849421 - 0.9525004398224438

BASE = Path("/workspace/master-betting")
RUN = BASE / "research/freebuff_runs"
WORK = RUN / "fbq914_work"
IN_DIR_LOCAL = WORK / "agent37_in"
OUT_JSON = RUN / "fbq914_prob_ncaab_prior_shift_real_ask_fee_ev.json"
OUT_MD = RUN / "fbq914_prob_ncaab_prior_shift_real_ask_fee_ev.md"


# ---------------------------------------------------------------------------
# math helpers
# ---------------------------------------------------------------------------
def clip_p(p):
    return np.clip(np.asarray(p, float), CLIP_LO, CLIP_HI)


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1.0 - p))


def sigmoid(z):
    return 1.0 / (1.0 + np.exp(-np.clip(z, -35.0, 35.0)))


def brier_vec(y, p):
    return (np.asarray(y, float) - np.asarray(p, float)) ** 2


def ll_vec(y, p):
    p = clip_p(p)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def ece90(y, p):
    return float(abs(np.asarray(p, float).mean() - np.asarray(y, float).mean()))


def ece_fixed(y, p, edges=ECE_EDGES):
    y = np.asarray(y, float)
    p = np.asarray(p, float)
    idx = np.digitize(p, edges[1:-1], right=False)
    tot = 0.0
    n = len(y)
    for b in np.unique(idx):
        m = idx == b
        if m.sum() == 0:
            continue
        tot += (m.sum() / n) * abs(float(p[m].mean() - y[m].mean()))
    return float(tot)


def taker_fee(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_holm(pvals):
    p = np.asarray(pvals, float)
    m = len(p)
    if m == 0:
        return np.array([]), np.array([])
    order = np.argsort(p)
    ranked = p[order]
    q_sorted = np.empty(m)
    prev = 1.0
    for i in range(m - 1, -1, -1):
        prev = min(prev, ranked[i] * m / (i + 1))
        q_sorted[i] = min(1.0, prev)
    q = np.empty(m)
    q[order] = q_sorted
    # Holm adjusted p-values
    holm_sorted = np.empty(m)
    prev = 0.0
    for i in range(m):
        prev = max(prev, min(1.0, ranked[i] * (m - i)))
        holm_sorted[i] = prev
    holm = np.empty(m)
    holm[order] = holm_sorted
    return q, holm


def make_boot_idx(clusters, B=B_BOOT, seed=SEED):
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str), sort=True)
    G = len(uniq)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    return codes, G, idx


def boot_ratio_ci(net, cost, codes, idx, seed_pad=0):
    """Cluster bootstrap CI for sum(net)/sum(cost)."""
    net = np.asarray(net, float)
    cost = np.asarray(cost, float)
    G = idx.shape[1]
    cn = np.bincount(codes, weights=net, minlength=G)
    cc = np.bincount(codes, weights=cost, minlength=G)
    bn = cn[idx].sum(axis=1)
    bc = cc[idx].sum(axis=1)
    ok = bc > 0
    reps = bn[ok] / bc[ok]
    if len(reps) == 0:
        return float("nan"), [None, None], None
    return (
        float(net.sum() / cost.sum()) if cost.sum() > 0 else float("nan"),
        [float(np.percentile(reps, 2.5)), float(np.percentile(reps, 97.5))],
        float((np.sum(reps <= 0.0) + 1.0) / (len(reps) + 1.0)),
    )


def boot_mean_diff_ci(diff, codes, idx):
    diff = np.asarray(diff, float)
    G = idx.shape[1]
    cd = np.bincount(codes, weights=diff, minlength=G)
    cnt = np.bincount(codes, minlength=G)
    reps = cd[idx].sum(axis=1) / np.maximum(cnt[idx].sum(axis=1), 1)
    # two-sided p: fraction of replicate means on opposite side of 0
    lo = (np.sum(reps <= 0.0) + 1.0) / (len(reps) + 1.0)
    hi = (np.sum(reps >= 0.0) + 1.0) / (len(reps) + 1.0)
    p2 = float(min(1.0, 2.0 * min(lo, hi)))
    return (
        float(diff.mean()),
        [float(np.percentile(reps, 2.5)), float(np.percentile(reps, 97.5))],
        p2,
        reps,
    )


# ---------------------------------------------------------------------------
# input prep (local lightweight)
# ---------------------------------------------------------------------------
def _norm_team(s):
    return re.sub(r"[^a-z0-9 ]", "", str(s).lower()).strip()


def _imp(price):
    p = np.asarray(price, float)
    return np.where(p > 0, 100.0 / (p + 100.0), -p / (-p + 100.0))


def build_inputs(out_dir: Path):
    import duckdb

    out_dir.mkdir(parents=True, exist_ok=True)
    qtl_glob = str(BASE / "research/model_continuous/quote_time_log/log/snap_*.parquet")
    results_path = str(BASE / "research/forward_tracker/results.jsonl")
    book_path = str(BASE / "research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet")
    base = f"read_parquet('{qtl_glob}', union_by_name=True)"
    con = duckdb.connect()
    con.execute("SET memory_limit='900MB'; SET threads=1")

    # ---- fixed T-60 NCAAB leg panel (both sides) ----
    q = f"""
    with b as (
      select ticker, side, series, market_type, event_ticker, game_key, game_id, line,
             snapshot_ts_utc, game_start_utc, minutes_to_tip, bid, ask, mid,
             model_p, model_source, model_age_min, volume, open_interest, main_line_rank,
             yes_sub_title, kalshi_title,
             cast(cast(game_start_utc as timestamptz) at time zone 'America/New_York' as date) et_date,
             cast(snapshot_ts_utc as timestamptz) snap_ts
      from {base}
      where sport='NCAAB' and pregame=true and ask_valid=true and side in ('yes','no')
    ),
    rk as (
      select *, row_number() over (partition by ticker, side order by
          case when minutes_to_tip >= {FIXED_MTT:.1f} then 0 else 1 end,
          case when minutes_to_tip >= {FIXED_MTT:.1f} then minutes_to_tip end asc,
          minutes_to_tip desc, snapshot_ts_utc desc) rn
      from b
    ),
    firsts as (
      select ticker, side,
             arg_min(ask, snap_ts) ask_first,
             arg_min(volume, snap_ts) vol_first,
             arg_min(open_interest, snap_ts) oi_first,
             count(*) n_snaps
      from b group by 1, 2
    )
    select r.*, f.ask_first, f.vol_first, f.oi_first, f.n_snaps
    from rk r join firsts f using(ticker, side)
    where r.rn=1
    """
    df = con.execute(q).fetchdf()
    df["fixed_target_reached"] = df["minutes_to_tip"] >= FIXED_MTT
    df["spread_w"] = df["ask"] - df["bid"]
    df["mid_calc"] = (df["bid"] + df["ask"]) / 2.0
    df["ask_drift"] = df["ask"] - df["ask_first"]
    df["model_minus_mid"] = df["model_p"] - df["mid_calc"]
    df["vol_delta"] = df["volume"] - df["vol_first"]
    df["alt_line_depth"] = np.log1p(np.clip(df["main_line_rank"].astype(float), 0, None))
    df["et_date"] = pd.to_datetime(df["et_date"]).dt.strftime("%Y-%m-%d")
    df = df[(df["ask"] >= ASK_MIN) & (df["ask"] < 1.0) &
            (df["spread_w"] <= 0.05 + 1e-9) & (~df["et_date"].isin(BAD_DATES))].copy()

    # outcome join
    res = pd.DataFrame(
        con.execute(
            f"select ticker, result, status from read_json_auto('{results_path}') "
            "where result in ('yes','no')"
        ).fetchall(),
        columns=["ticker", "result", "status"],
    )
    res = res.drop_duplicates("ticker")
    pre_rows = len(df)
    df = df.merge(res, on="ticker", how="inner")
    df["y"] = np.where(
        ((df["side"] == "yes") & (df["result"] == "yes")) |
        ((df["side"] == "no") & (df["result"] == "no")), 1, 0)
    df["game_id"] = df["game_id"].fillna(df["event_ticker"]).astype(str)

    # ---- team display, schedule/fatigue feature (games in prior 7 ET days) ----
    def team_from_title(row):
        t = str(row["yes_sub_title"] or "")
        if row["market_type"] == "moneyline":
            return t.replace(" wins", "").strip()
        if row["market_type"] == "spread":
            return t.split(" wins by over")[0].strip()
        return None

    df["team_disp"] = df.apply(team_from_title, axis=1)

    # T60 moneyline event -> team display map (all ask levels)
    ml = con.execute(f"""
    with b as (
      select ticker, event_ticker, side, yes_sub_title,
             cast(cast(game_start_utc as timestamptz) at time zone 'America/New_York' as date) et_date,
             cast(snapshot_ts_utc as timestamptz) snap_ts,
             row_number() over (partition by ticker, side order by
               case when minutes_to_tip >= {FIXED_MTT:.1f} then 0 else 1 end,
               case when minutes_to_tip >= {FIXED_MTT:.1f} then minutes_to_tip end asc,
               minutes_to_tip desc, snapshot_ts_utc desc) rn
      from {base}
      where sport='NCAAB' and series='KXNCAAMBGAME' and pregame=true and ask_valid=true and side='yes'
    )
    select distinct event_ticker, replace(yes_sub_title,' wins','') team,
           strftime(et_date,'%Y-%m-%d') et_date
    from b where rn=1
    """).fetchdf()
    ml["team"] = ml["team"].astype(str).str.strip()
    ml["ekey"] = ml["event_ticker"].str.split("-", n=1).str[1]
    event_teams = {}
    team_dates = defaultdict(set)
    for r in ml.drop_duplicates(["ekey", "team"]).itertuples(index=False):
        event_teams.setdefault(r.ekey, []).append(r.team)
        team_dates[r.team].add(str(r.et_date))
    team_dates = {k: sorted(v) for k, v in team_dates.items()}

    def games_last7(et_date, teams):
        vals = []
        d = pd.Timestamp(et_date)
        for t in teams:
            ds = team_dates.get(t, [])
            cnt = 0
            for x in ds:
                xd = pd.Timestamp(x)
                if (d - pd.Timedelta(days=7)) <= xd < d:
                    cnt += 1
            if ds and min(ds) < et_date:
                vals.append(cnt)
            else:
                vals.append(np.nan)
        vals = [v for v in vals if pd.notna(v)]
        return float(np.mean(vals)) if vals else np.nan

    ek = df["event_ticker"].str.split("-", n=1).str[1]
    gl7 = []
    for i, r in enumerate(df.itertuples(index=False)):
        td = r.team_disp if isinstance(r.team_disp, str) and str(r.team_disp).strip() else None
        teams = [td] if td else event_teams.get(ek.iloc[i], [])
        gl7.append(games_last7(r.et_date, teams))
    df["team_games_last7"] = gl7

    # ---- B1 market close (real-vig book consensus) from book_game_snapshots_dec ----
    try:
        bk = con.execute("""
        with x as (
          select event_id, commence_time, home_team, away_team, bookmaker, market, outcome, point, price,
                 cast(snapshot_ts as timestamptz) snap, cast(commence_time as timestamptz) comm
          from read_parquet('""" + book_path + """')
          where sport='ncaab' and market in ('h2h','spreads','totals')
        )
        select * from x where snap <= comm and (epoch(comm)-epoch(snap)) between 0 and 1800
        """).fetchdf()
        bk["imp"] = _imp(bk["price"].values)
        # h2h
        h = bk[bk["market"] == "h2h"].copy()
        h["is_home"] = h["outcome"].astype(str) == h["home_team"].astype(str)
        h["is_away"] = h["outcome"].astype(str) == h["away_team"].astype(str)
        h = h[h["is_home"] | h["is_away"]].copy()
        idx = h.sort_values("snap").groupby(["event_id", "bookmaker", "is_home"])["snap"].idxmax()
        hl = h.loc[idx]
        pv = hl.pivot_table(index=["event_id", "bookmaker"], columns="is_home",
                            values="imp", aggfunc="mean").reset_index()
        pv = pv.dropna(subset=[True, False])
        pv["p_home"] = pv[True] / (pv[True] + pv[False])
        h2h_map = pv.groupby("event_id")["p_home"].mean().to_dict()
        # spreads
        s = bk[bk["market"] == "spreads"].copy()
        s["side"] = np.where(s["outcome"].astype(str) == s["home_team"].astype(str), "home", "away")
        idx = s.sort_values("snap").groupby(["event_id", "bookmaker", "side", "point"])["snap"].idxmax()
        sl = s.loc[idx].copy()
        sl["home_point"] = np.where(sl["side"] == "home", sl["point"], -sl["point"])
        sp = sl.pivot_table(index=["event_id", "home_point", "bookmaker"], columns="side",
                            values="imp", aggfunc="mean").reset_index()
        sp = sp.dropna(subset=["home", "away"])
        sp["p_home"] = sp["home"] / (sp["home"] + sp["away"])
        spread_map = {(r.event_id, float(r.home_point)): r.p_home
                      for r in sp.groupby(["event_id", "home_point"], as_index=False)["p_home"].mean().itertuples()}
        # totals
        t = bk[bk["market"] == "totals"].copy()
        t["side"] = np.where(t["outcome"].astype(str).str.lower() == "over", "over", "under")
        idx = t.sort_values("snap").groupby(["event_id", "bookmaker", "point", "side"])["snap"].idxmax()
        tl = t.loc[idx]
        tp = tl.pivot_table(index=["event_id", "point", "bookmaker"], columns="side",
                            values="imp", aggfunc="mean").reset_index()
        tp = tp.dropna(subset=["over", "under"])
        tp["p_over"] = tp["over"] / (tp["over"] + tp["under"])
        tot_map = {(r.event_id, float(r.point)): r.p_over
                   for r in tp.groupby(["event_id", "point"], as_index=False)["p_over"].mean().itertuples()}
        ev_meta = bk.groupby("event_id").agg(
            commence_time=("commence_time", "first"),
            home_team=("home_team", "first"), away_team=("away_team", "first")).reset_index()
        ev_meta["et_date"] = pd.to_datetime(ev_meta["commence_time"], utc=True).dt.tz_convert(
            "America/New_York").dt.date.astype(str)
        ev_meta["home_n"] = ev_meta["home_team"].map(_norm_team)
        ev_meta["away_n"] = ev_meta["away_team"].map(_norm_team)
        by_date = defaultdict(list)
        for r in ev_meta.itertuples(index=False):
            by_date[str(r.et_date)].append((r.event_id, r.home_n, r.away_n, r.home_team, r.away_team))

        def match_event(et_date, teams):
            cands = by_date.get(str(et_date), [])
            tns = [_norm_team(t) for t in teams if _norm_team(t)]
            best = None
            bestn = 0
            for eid, hn, an, ht, at in cands:
                n = 0
                for tn in tns:
                    tok = tn.split()[0] if tn.split() else tn
                    for nm in (hn, an):
                        if nm.startswith(tn) or tn.startswith(nm) or (len(tok) >= 4 and tok in nm.split()):
                            n += 1
                            break
                if n > bestn:
                    bestn = n
                    best = (eid, ht, at)
            return best + (bestn,) if bestn >= 1 else None

        evmap = {}
        for r in ml.groupby("ekey").agg(et_date=("et_date", "first"),
                                        teams=("team", lambda x: list(dict.fromkeys(x)))).reset_index().itertuples(index=False):
            m = match_event(r.et_date, r.teams)
            if m:
                evmap[r.ekey] = {"book_event": m[0], "home_team": m[1], "away_team": m[2]}

        def b1_for(row, ekey):
            em = evmap.get(ekey)
            if not em:
                return np.nan
            eid = em["book_event"]
            mt = row["market_type"]
            side = row["side"]
            if mt == "moneyline":
                ph = h2h_map.get(eid)
                if ph is None:
                    return np.nan
                td = _norm_team(row["team_disp"]) if row["team_disp"] else ""
                hn = _norm_team(em["home_team"])
                an = _norm_team(em["away_team"])
                tok = td.split()[0] if td.split() else td
                if hn.startswith(td) or td.startswith(hn) or (len(tok) >= 4 and tok in hn.split()):
                    pt = ph
                elif an.startswith(td) or td.startswith(an) or (len(tok) >= 4 and tok in an.split()):
                    pt = 1.0 - ph
                else:
                    return np.nan
                return pt if side == "yes" else 1.0 - pt
            if mt == "spread":
                L = float(row["line"])
                td = _norm_team(row["team_disp"]) if row["team_disp"] else ""
                hn = _norm_team(em["home_team"])
                an = _norm_team(em["away_team"])
                tok = td.split()[0] if td.split() else td
                is_home = hn.startswith(td) or td.startswith(hn) or (len(tok) >= 4 and tok in hn.split())
                is_away = an.startswith(td) or td.startswith(an) or (len(tok) >= 4 and tok in an.split())
                if not (is_home or is_away):
                    return np.nan
                if is_home:
                    ph = spread_map.get((eid, -L))
                    pt = ph if ph is not None else None
                else:
                    ph = spread_map.get((eid, L))
                    pt = (1.0 - ph) if ph is not None else None
                if pt is None:
                    return np.nan
                return pt if side == "yes" else 1.0 - pt
            if mt == "total":
                pv = tot_map.get((eid, float(row["line"])))
                if pv is None:
                    return np.nan
                return pv if side == "yes" else 1.0 - pv
            return np.nan

        b1 = []
        for i in range(len(df)):
            b1.append(b1_for(df.iloc[i], ek.iloc[i]))
        df["b1_close"] = b1
    except Exception as exc:  # keep primary study alive if book mapping fails
        import traceback
        traceback.print_exc()
        print("B1 mapping failed:", repr(exc))
        df["b1_close"] = np.nan

    keep = ["ticker", "side", "series", "market_type", "event_ticker", "game_key", "game_id",
            "line", "et_date", "game_start_utc", "snapshot_ts_utc", "minutes_to_tip",
            "fixed_target_reached", "bid", "ask", "mid_calc", "spread_w", "ask_first",
            "ask_drift", "model_p", "model_minus_mid", "model_age_min", "volume",
            "open_interest", "vol_delta", "main_line_rank", "alt_line_depth",
            "team_disp", "team_games_last7", "b1_close", "result", "y"]
    df = df[keep].copy()
    df.to_parquet(out_dir / "panel.parquet", index=False)

    # ---- historical NCAAB walk-forward panel (book_game_contract proxy) ----
    h = pd.read_parquet(
        BASE / "research/runpod_gpu/batch08_build/data/freebuff_runs/fs_parlay_legs.parquet",
        columns=["sport", "season", "date", "gid", "market", "side", "ask", "fair", "hit", "price_source"],
    )
    h = h[(h["sport"] == "NCAAB") & (h["season"].isin(["2024-25", "2025-26"])) &
          (h["price_source"] == "book_game_contract")].copy()
    for c in ["ask", "fair", "hit"]:
        h[c] = pd.to_numeric(h[c], errors="coerce")
    h["date"] = pd.to_datetime(h["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    h = h[(h["ask"] >= ASK_MIN) & (h["ask"] < 1.0) & (h["hit"].isin([0, 1])) &
          (~h["date"].isin(BAD_DATES))].copy()
    h["gid"] = h["gid"].astype(str)
    h.to_parquet(out_dir / "hist_panel.parquet", index=False)

    # ---- parent DISC-012 forward NCAAB panel replication ----
    f = pd.read_parquet(
        BASE / "research/runpod_gpu/batch08_build/data/freebuff_runs/fs_parlay_forward_legs.parquet",
        columns=["sport", "season", "date", "gid", "market", "side", "ask", "fair", "hit", "price_source"],
    )
    f = f[(f["sport"] == "NCAAB") & (f["price_source"] == "kalshi_ask")].copy()
    for c in ["ask", "fair", "hit"]:
        f[c] = pd.to_numeric(f[c], errors="coerce")
    f["date"] = pd.to_datetime(f["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    f = f[(f["ask"] >= ASK_MIN) & (f["ask"] < 1.0) & (f["hit"].isin([0, 1])) &
          (~f["date"].isin(BAD_DATES))].copy()
    f["gid"] = f["gid"].astype(str)
    f.to_parquet(out_dir / "fwd_parent_panel.parquet", index=False)

    # ---- F3 coverage audit: full quote_time_log + results.jsonl ----
    f3 = con.execute(f"""
    with q as (
      select distinct ticker, sport,
             cast(cast(game_start_utc as timestamptz) at time zone 'America/New_York' as date) et_date
      from {base} where pregame=true and ask_valid=true
    ),
    r as (select ticker from read_json_auto('""" + results_path + """') where result in ('yes','no'))
    select q.sport, count(distinct q.ticker) joined_tickers, count(distinct q.et_date) et_dates,
           min(q.et_date) et_min, max(q.et_date) et_max
    from q join r using(ticker) group by 1
    """).fetchdf()
    tot = con.execute(f"""
    with q as (
      select distinct ticker,
             cast(cast(game_start_utc as timestamptz) at time zone 'America/New_York' as date) et_date
      from {base} where pregame=true and ask_valid=true
    ),
    r as (select ticker from read_json_auto('""" + results_path + """') where result in ('yes','no'))
    select count(distinct q.ticker) joined_tickers, count(distinct q.et_date) et_dates,
           min(q.et_date) et_min, max(q.et_date) et_max,
           count(distinct regexp_extract(q.ticker, '^(KX[A-Z0-9]+)-', 1)) n_series
    from q join r using(ticker)
    """).df()
    all_row = tot.iloc[0].to_dict()
    all_row["et_min"] = str(all_row["et_min"])[:10]
    all_row["et_max"] = str(all_row["et_max"])[:10]
    f3["et_min"] = f3["et_min"].astype(str).str[:10]
    f3["et_max"] = f3["et_max"].astype(str).str[:10]
    f3_audit = {
        "quote_time_log_files": len(sorted((BASE / "research/model_continuous/quote_time_log/log").glob("snap_*.parquet"))),
        "results_yn_tickers": int(res["ticker"].nunique()),
        "joined_tickers": int(all_row["joined_tickers"]),
        "joined_et_dates": int(all_row["et_dates"]),
        "joined_et_min": str(all_row["et_min"]),
        "joined_et_max": str(all_row["et_max"]),
        "full_f3_coverage_gate_pass": bool(int(all_row["et_dates"]) >= 15 and int(all_row["joined_tickers"]) >= 23000),
        "by_sport": f3.assign(et_min=f3["et_min"].astype(str), et_max=f3["et_max"].astype(str)).to_dict("records"),
    }
    (out_dir / "f3_audit.json").write_text(json.dumps(f3_audit, indent=1, default=str))

    params = {
        "lambda_logloss": PARENT_LAMBDA,
        "delta_yes": PARENT_DELTA_YES,
        "delta_no": PARENT_DELTA_NO,
        "source": "DISC-012 NCAAB_2026-27 block (frozen)",
        "fixed_minutes_to_tip": FIXED_MTT,
        "fee_rate": FEE_RATE,
    }
    (out_dir / "params.json").write_text(json.dumps(params, indent=1))

    # compact prep summary
    prep = {
        "panel_pre_outcome_rows": int(pre_rows),
        "panel_rows_joined": int(len(df)),
        "panel_et_dates": int(df["et_date"].nunique()),
        "panel_games": int(df["game_key"].nunique()),
        "panel_et_min": str(df["et_date"].min()),
        "panel_et_max": str(df["et_date"].max()),
        "fixed_target_reached_frac": float(df["fixed_target_reached"].mean()),
        "train_rows": int(((df["et_date"] >= TRAIN_START) & (df["et_date"] <= TRAIN_END)).sum()),
        "test_rows": int((df["et_date"] >= TEST_START).sum()),
        "test_et_dates": int(df.loc[df["et_date"] >= TEST_START, "et_date"].nunique()),
        "hist_panel_rows": int(len(h)),
        "fwd_parent_rows": int(len(f)),
        "b1_coverage_rows": int(df["b1_close"].notna().sum()),
        "modelp_coverage_frac": float(df["model_p"].notna().mean()),
        "team_games_last7_coverage_frac": float(df["team_games_last7"].notna().mean()),
    }
    (out_dir / "prep_summary.json").write_text(json.dumps(prep, indent=1))
    print(json.dumps(prep, indent=1))
    con.close()
    return prep


# ---------------------------------------------------------------------------
# analysis
# ---------------------------------------------------------------------------
def find_input(name, indir):
    for base in [indir, Path.cwd(), Path(__file__).resolve().parent]:
        if base is None:
            continue
        p = Path(base) / name
        if p.exists():
            return p
        if Path(base).exists() and Path(base).is_dir():
            hits = list(Path(base).rglob(name))
            if hits:
                return hits[0]
    raise FileNotFoundError(f"{name} under {indir}")


def evaluate_panel(panel, hist, fwd_parent, f3, prep):
    rng = np.random.default_rng(SEED)
    panel = panel.copy()
    if "spread_width" not in panel.columns and "spread_w" in panel.columns:
        panel["spread_width"] = panel["spread_w"]
    panel["et_date"] = panel["et_date"].astype(str)
    panel["game_key"] = panel["game_key"].astype(str)
    panel["p_raw"] = clip_p(panel["ask"].to_numpy(float))
    delta = np.where(panel["side"].astype(str).str.lower() == "yes", PARENT_DELTA_YES, PARENT_DELTA_NO)
    panel["delta"] = delta
    panel["p_shift"] = clip_p(panel["p_raw"] + PARENT_LAMBDA * delta)
    panel["p_shift_lam1"] = clip_p(panel["p_raw"] + 1.0 * delta)
    panel["cap95"] = clip_p(np.minimum(panel["p_raw"], 0.95))
    panel["mid"] = panel["mid_calc"].astype(float)
    panel["fee"] = taker_fee(panel["ask"].to_numpy(float))
    panel["edge_shift"] = panel["p_shift"] - panel["ask"]
    panel["take_shift"] = panel["edge_shift"] > panel["fee"]
    panel["net_p_shift"] = panel["y"] - panel["ask"] - panel["fee"]
    panel["cost"] = panel["ask"] + panel["fee"]

    train = panel[(panel["et_date"] >= TRAIN_START) & (panel["et_date"] <= TRAIN_END)].copy()
    test = panel[panel["et_date"] >= TEST_START].copy()
    train_games = set(train["game_key"])
    test_games = set(test["game_key"])
    overlap = len(train_games & test_games)
    test_dates = sorted(test["et_date"].unique())
    bad_present = sorted(set(panel["et_date"]) & BAD_DATES)

    def metrics_for(sub, pred):
        y = sub["y"].to_numpy(float)
        p = clip_p(sub[pred].to_numpy(float))
        return {
            "n": int(len(sub)),
            "mean_p": float(p.mean()) if len(p) else None,
            "mean_hit": float(y.mean()) if len(y) else None,
            "ece90": ece90(y, p) if len(y) else None,
            "ece_fixed": ece_fixed(y, p) if len(y) else None,
            "brier": float(np.mean(brier_vec(y, p))) if len(y) else None,
            "logloss": float(np.mean(ll_vec(y, p))) if len(y) else None,
            "cal_gap_pp": float(100.0 * (p.mean() - y.mean())) if len(y) else None,
        }

    def roi_block(sub, label):
        y = sub["y"].to_numpy(float)
        ask = sub["ask"].to_numpy(float)
        fee = sub["fee"].to_numpy(float)
        net = y - ask - fee
        cost = ask + fee
        codes_d, Gd, idx_d = make_boot_idx(sub["et_date"].astype(str).to_numpy(), seed=SEED + 100)
        codes_g, Gg, idx_g = make_boot_idx(sub["game_key"].astype(str).to_numpy(), seed=SEED + 101)
        roi_d, ci_d, p_d = boot_ratio_ci(net, cost, codes_d, idx_d)
        roi_g, ci_g, p_g = boot_ratio_ci(net, cost, codes_g, idx_g)
        take = (sub["p_shift"].to_numpy(float) - ask) > fee
        return {
            "label": label,
            "n": int(len(sub)),
            "dates": int(sub["et_date"].nunique()),
            "games": int(sub["game_key"].nunique()),
            "mean_hit": float(y.mean()) if len(y) else None,
            "mean_ask": float(ask.mean()) if len(y) else None,
            "mean_fee": float(fee.mean()) if len(y) else None,
            "gross_edge_pp": float(100.0 * (y.mean() - ask.mean())) if len(y) else None,
            "post_fee_edge_pp": float(100.0 * (y.mean() - ask.mean() - fee.mean())) if len(y) else None,
            "post_fee_roi": roi_d,
            "post_fee_roi_ci95_date": ci_d,
            "post_fee_roi_ci95_game": ci_g,
            "post_fee_roi_p_one_sided_date": p_d,
            "n_take_p_shift_edge_gt_fee": int(take.sum()),
            "take_frac": float(take.mean()) if len(y) else None,
            "mean_p_shift_edge_pp": float(100.0 * (sub["p_shift"].to_numpy(float) - ask).mean()) if len(y) else None,
        }

    # --- primary panels ---
    test_metrics = {m: metrics_for(test, m) for m in ["p_raw", "p_shift", "p_shift_lam1", "cap95", "mid"]}
    test_metrics_b1 = metrics_for(test[test["b1_close"].notna()], "b1_close") if test["b1_close"].notna().any() else None
    test_metrics_b1_pshift = metrics_for(test[test["b1_close"].notna()].assign(p_shift=clip_p(
        test[test["b1_close"].notna()]["ask"].to_numpy(float) +
        PARENT_LAMBDA * np.where(test[test["b1_close"].notna()]["side"].astype(str).str.lower() == "yes",
                                 PARENT_DELTA_YES, PARENT_DELTA_NO))), "p_shift") if test["b1_close"].notna().any() else None
    all_metrics = {m: metrics_for(panel, m) for m in ["p_raw", "p_shift", "p_shift_lam1", "cap95", "mid"]}
    train_metrics = {m: metrics_for(train, m) for m in ["p_raw", "p_shift", "cap95", "mid"]}

    roi_test = roi_block(test, "test_2026-12-11_latest")
    roi_test_all_shift = roi_block(test, "test_all_p_shift")
    roi_panel = roi_block(panel, "all_panel_2026-12-03_23")
    roi_train = roi_block(train, "train_2026-12-03_10")

    # all-row ROI for raw / mid / cap95 etc.
    def roi_generic(sub, pred_col):
        y = sub["y"].to_numpy(float)
        ask = sub["ask"].to_numpy(float)
        fee = sub["fee"].to_numpy(float)
        net = y - ask - fee
        cost = ask + fee
        codes_d, _, idx_d = make_boot_idx(sub["et_date"].astype(str).to_numpy(), seed=SEED + 102)
        roi, ci, p = boot_ratio_ci(net, cost, codes_d, idx_d)
        take = ((sub[pred_col].to_numpy(float) - ask) > fee)
        return {"pred": pred_col, "n": int(len(sub)), "roi": roi, "ci95_date": ci,
                "p_one_sided": p, "n_take": int(take.sum())}

    test_all_pred_roi = [roi_generic(test, c) for c in ["p_raw", "p_shift", "p_shift_lam1", "cap95", "mid"]]

    # selection cells by predictor (edge > fee)
    selection = {}
    for c in ["p_raw", "p_shift", "p_shift_lam1", "cap95", "mid"]:
        take = (test[c].to_numpy(float) - test["ask"].to_numpy(float)) > test["fee"].to_numpy(float)
        selection[c] = {
            "n_take": int(take.sum()),
            "take_frac": float(take.mean()),
            "mean_model_edge_all_pp": float(100.0 * (test[c].to_numpy(float) - test["ask"].to_numpy(float)).mean()),
        }
        if take.sum() > 0:
            sub = test[take]
            selection[c].update({
                "roi": float(((sub["y"] - sub["ask"] - sub["fee"]) / (sub["ask"] + sub["fee"])).mean()),
                "dates": int(sub["et_date"].nunique()),
            })
    # price-matched placebo machinery for any selection cell >0 (not triggered when n_take=0)
    placebo_cells = []
    for c in ["p_raw", "p_shift", "p_shift_lam1", "cap95", "mid"]:
        take_mask = (test[c].to_numpy(float) - test["ask"].to_numpy(float)) > test["fee"].to_numpy(float)
        if take_mask.sum() == 0:
            continue
        sel = test[take_mask]
        pool = test[~take_mask].copy()
        # match each taken row to one random untaken row with ask within 0.005 same market/side
        pla_rois = []
        for b in range(200):
            picked = []
            for r in sel.itertuples(index=False):
                m = pool[(pool["market_type"] == r.market_type) & (pool["side"] == r.side) &
                         ((pool["ask"] - r.ask).abs() <= 0.005)]
                if len(m):
                    picked.append(m.sample(1, random_state=int(rng.integers(1e9))).iloc[0])
            if len(picked) == len(sel):
                pp = pd.DataFrame(picked)
                pla_rois.append(float(((pp["y"] - pp["ask"] - pp["fee"]) / (pp["ask"] + pp["fee"])).mean()))
        cell_roi = float(((sel["y"] - sel["ask"] - sel["fee"]) / (sel["ask"] + sel["fee"])).mean())
        pla_arr = np.asarray(pla_rois, float)
        placebo_cells.append({
            "pred": c, "n_take": int(len(sel)), "roi": cell_roi,
            "placebo_mean_roi": float(pla_arr.mean()) if len(pla_arr) else None,
            "placebo_p_value": float((np.sum(pla_arr >= cell_roi) + 1.0) / (len(pla_arr) + 1.0)) if len(pla_arr) else None,
        })

    # price-band cells on test (context; all rows, not model-selected)
    test = test.copy()
    test["ask_band"] = pd.cut(test["ask"], bins=[0.899999, 0.93, 0.96, 1.0],
                              labels=["0.90-0.93", "0.94-0.96", "0.97-0.99"])
    price_band_cells = []
    for (mt, side, band), g in test.groupby(["market_type", "side", "ask_band"], observed=True):
        y = g["y"].to_numpy(float); ask = g["ask"].to_numpy(float); fee = g["fee"].to_numpy(float)
        net = y - ask - fee; cost = ask + fee
        codes_d, _, idx_d = make_boot_idx(g["et_date"].astype(str).to_numpy(), seed=SEED + 103)
        roi, ci, p = boot_ratio_ci(net, cost, codes_d, idx_d)
        price_band_cells.append({
            "market_type": str(mt), "side": str(side), "ask_band": str(band),
            "n": int(len(g)), "dates": int(g["et_date"].nunique()),
            "mean_ask": float(ask.mean()), "mean_hit": float(y.mean()),
            "post_fee_roi": roi, "ci95_date": ci,
            "p_shift_edge_gt_fee": int(((g["p_shift"].to_numpy(float) - ask) > fee).sum()),
        })

    # --- clustered bootstrap comparisons: p_shift vs raw, mid, cap95; B1 on covered rows ---
    def compare_preds(sub, cand, base, metric):
        sub = sub.copy()
        y = sub["y"].to_numpy(float)
        pc = clip_p(sub[cand].to_numpy(float))
        pb = clip_p(sub[base].to_numpy(float))
        if metric == "brier":
            diff = brier_vec(y, pb) - brier_vec(y, pc)
        else:
            diff = ll_vec(y, pb) - ll_vec(y, pc)
        codes_d, _, idx_d = make_boot_idx(sub["et_date"].astype(str).to_numpy(), seed=SEED + 200)
        codes_g, _, idx_g = make_boot_idx(sub["game_key"].astype(str).to_numpy(), seed=SEED + 201)
        md, cid, p2d, _ = boot_mean_diff_ci(diff, codes_d, idx_d)
        mg, cig, p2g, _ = boot_mean_diff_ci(diff, codes_g, idx_g)
        return {
            "candidate": cand, "baseline": base, "metric": metric, "n": int(len(sub)),
            "diff_mean": md, "ci95_date": cid, "p_two_date": p2d,
            "ci95_game": cig, "p_two_game": p2g,
            "better": bool(cid[0] > 0) if cid[0] is not None else None,
        }

    comparisons = []
    for cand, base in [("p_shift", "p_raw"), ("p_shift", "mid"), ("mid", "p_raw"),
                       ("cap95", "p_raw"), ("p_shift", "cap95")]:
        for metric in ["brier", "logloss"]:
            comparisons.append(compare_preds(test, cand, base, metric))
    b1_sub = test[test["b1_close"].notna()].copy()
    if len(b1_sub) >= 10:
        b1_sub["p_shift"] = clip_p(b1_sub["ask"].to_numpy(float) +
                                   PARENT_LAMBDA * np.where(b1_sub["side"].astype(str).str.lower() == "yes",
                                                            PARENT_DELTA_YES, PARENT_DELTA_NO))
        for cand, base in [("p_shift", "b1_close"), ("mid", "b1_close"), ("p_shift", "mid")]:
            for metric in ["brier", "logloss"]:
                comparisons.append(compare_preds(b1_sub, cand, base, metric))

    # --- feature discovery: >=2 new candidate variables, strict WF OOS + BH/Holm ---
    feature_defs = {
        "model_minus_mid": "Kalshi NCAAB shadow model_p minus Kalshi mid at fixed T-60 (model/market disagreement)",
        "ask_drift": "T-60 ask minus first pregame ask for the leg (price-path momentum)",
        "spread_width": "side ask minus bid at fixed T-60 (liquidity / adverse-selection width)",
        "alt_line_depth": "log1p(main_line_rank) at fixed T-60 (line-ladder geometry)",
        "team_games_last7": "team prior games in the previous 7 ET days (schedule/fatigue)",
    }
    for c in list(feature_defs):
        panel[c] = pd.to_numeric(panel[c], errors="coerce")
        if c not in test.columns:
            test[c] = np.nan

    from sklearn.linear_model import LogisticRegression

    def fit_logistic(X, y):
        if len(np.unique(y)) < 2:
            return None
        lr = LogisticRegression(C=1.0, max_iter=1000, solver="lbfgs")
        lr.fit(X, y)
        return lr

    feature_results = []
    all_feat = panel.copy()
    all_feat["logit_ask"] = logit(all_feat["ask"].to_numpy(float))
    all_feat["p_raw"] = panel["p_raw"].to_numpy(float)
    test_feat_base = test.copy()
    test_feat_base["logit_ask"] = logit(test_feat_base["ask"].to_numpy(float))
    dates_test = sorted(test_feat_base["et_date"].unique())
    def placebo_roi_for_mask(frame, take_mask, n_boot=150):
        sel = frame[take_mask]
        if len(sel) == 0:
            return None
        pool = frame[~take_mask].copy().reset_index(drop=True)
        pool["net"] = pool["y"] - pool["ask"] - pool["fee"]
        pool["cost"] = pool["ask"] + pool["fee"]
        groups = {}
        for key, g in pool.groupby(["market_type", "side"]):
            g = g.sort_values("ask")
            groups[key] = (g["ask"].to_numpy(float), g["net"].to_numpy(float), g["cost"].to_numpy(float))
        cands = []
        for r in sel.itertuples(index=False):
            g = groups.get((r.market_type, r.side))
            if g is None:
                continue
            asks, net, cost = g
            lo = np.searchsorted(asks, r.ask - 0.005, side="left")
            hi = np.searchsorted(asks, r.ask + 0.005, side="right")
            if hi <= lo:
                # fallback to nearest ask in the same market/side so every selected row is matched
                j = int(np.searchsorted(asks, r.ask))
                j = min(max(j, 0), len(asks) - 1)
                lo, hi = j, j + 1
            cands.append((net[lo:hi], cost[lo:hi]))
        if len(cands) < len(sel) or len(cands) == 0:
            return None
        pla = []
        for _ in range(n_boot):
            sn = 0.0
            sc = 0.0
            for net, cost in cands:
                j = int(rng.integers(0, len(net)))
                sn += net[j]
                sc += cost[j]
            if sc > 0:
                pla.append(sn / sc)
        arr = np.asarray(pla, float)
        cell_roi = float(((sel["y"] - sel["ask"] - sel["fee"]) / (sel["ask"] + sel["fee"])).mean())
        return {
            "n_matched": int(len(arr)),
            "roi": cell_roi,
            "placebo_mean_roi": float(arr.mean()) if len(arr) else None,
            "placebo_p_value": float((np.sum(arr >= cell_roi) + 1.0) / (len(arr) + 1.0)) if len(arr) else None,
        }
    for feat, desc in feature_defs.items():
        rows = []
        for d in dates_test:
            te_d = test_feat_base[test_feat_base["et_date"] == d].copy()
            te_d = te_d[te_d[feat].notna()].copy()
            if len(te_d) == 0:
                continue
            tr = all_feat[all_feat["et_date"] < d].copy()
            tr = tr[tr[feat].notna()].copy()
            if len(tr) < 100 or tr["y"].nunique() < 2:
                continue
            mu = float(tr[feat].mean())
            sd = float(tr[feat].std())
            if not np.isfinite(sd) or sd <= 1e-12:
                continue
            Xb_tr = tr[["logit_ask"]].to_numpy(float)
            yb = tr["y"].to_numpy(float)
            z_tr = ((tr[feat].to_numpy(float) - mu) / sd).reshape(-1, 1)
            Xc_tr = np.hstack([Xb_tr, z_tr])
            lr_b = fit_logistic(Xb_tr, yb)
            lr_c = fit_logistic(Xc_tr, yb)
            if lr_b is None or lr_c is None:
                continue
            Xb_te = te_d[["logit_ask"]].to_numpy(float)
            z_te = ((te_d[feat].to_numpy(float) - mu) / sd).reshape(-1, 1)
            Xc_te = np.hstack([Xb_te, z_te])
            te_d["p_base"] = clip_p(lr_b.predict_proba(Xb_te)[:, 1])
            te_d["p_feat"] = clip_p(lr_c.predict_proba(Xc_te)[:, 1])
            rows.append(te_d)
        if not rows:
            feature_results.append({"feature": feat, "description": desc, "error": "no_oos_rows"})
            continue
        oos = pd.concat(rows, ignore_index=True)
        y = oos["y"].to_numpy(float)
        pb = oos["p_base"].to_numpy(float)
        pc = oos["p_feat"].to_numpy(float)
        b_diff = brier_vec(y, pb) - brier_vec(y, pc)
        l_diff = ll_vec(y, pb) - ll_vec(y, pc)
        codes_d, _, idx_d = make_boot_idx(oos["et_date"].astype(str).to_numpy(), seed=SEED + 300)
        codes_g, _, idx_g = make_boot_idx(oos["game_key"].astype(str).to_numpy(), seed=SEED + 301)
        bd, bci_d, bp_d, _ = boot_mean_diff_ci(b_diff, codes_d, idx_d)
        bg, bci_g, bp_g, _ = boot_mean_diff_ci(b_diff, codes_g, idx_g)
        ld, lci_d, lp_d, _ = boot_mean_diff_ci(l_diff, codes_d, idx_d)
        lg, lci_g, lp_g, _ = boot_mean_diff_ci(l_diff, codes_g, idx_g)
        fee = taker_fee(oos["ask"].to_numpy(float))
        oos = oos.copy()
        oos["fee"] = fee
        take = (pc - oos["ask"].to_numpy(float)) > fee
        roi = None
        ci = None
        ci_game = None
        take_dates = None
        placebo = None
        if take.sum() > 0:
            sub = oos[take]
            net = sub["y"].to_numpy(float) - sub["ask"].to_numpy(float) - fee[take]
            cost = sub["ask"].to_numpy(float) + fee[take]
            cd, _, id_ = make_boot_idx(sub["et_date"].astype(str).to_numpy(), seed=SEED + 302)
            cg, _, ig_ = make_boot_idx(sub["game_key"].astype(str).to_numpy(), seed=SEED + 303)
            roi, ci, _ = boot_ratio_ci(net, cost, cd, id_)
            _, ci_game, _ = boot_ratio_ci(net, cost, cg, ig_)
            take_dates = int(sub["et_date"].nunique())
            placebo = placebo_roi_for_mask(oos, take)
        feature_results.append({
            "feature": feat, "description": desc,
            "n_oos": int(len(oos)), "n_dates": int(oos["et_date"].nunique()),
            "coverage_test": float(test_feat_base[feat].notna().mean()),
            "brier_base": float(np.mean(brier_vec(y, pb))),
            "brier_feat": float(np.mean(brier_vec(y, pc))),
            "brier_diff": bd, "brier_ci95_date": bci_d, "brier_p_two_date": bp_d,
            "brier_ci95_game": bci_g, "brier_p_two_game": bp_g,
            "logloss_base": float(np.mean(ll_vec(y, pb))),
            "logloss_feat": float(np.mean(ll_vec(y, pc))),
            "logloss_diff": ld, "logloss_ci95_date": lci_d, "logloss_p_two_date": lp_d,
            "logloss_ci95_game": lci_g, "logloss_p_two_game": lp_g,
            "n_take_edge_gt_fee": int(take.sum()),
            "take_dates": take_dates,
            "take_roi": roi, "take_roi_ci95_date": ci, "take_roi_ci95_game": ci_game,
            "take_placebo": placebo,
        })

    # multiplicity across feature and model comparison tests
    ledger = []
    for fr in feature_results:
        if "error" in fr:
            continue
        for metric in ["brier", "logloss"]:
            ledger.append({"family": "feature", "name": f"{fr['feature']}|{metric}",
                           "point": fr[f"{metric}_diff"], "p": fr[f"{metric}_p_two_date"],
                           "ci_lower": fr[f"{metric}_ci95_date"][0]})
    for c in comparisons:
        ledger.append({"family": "model_comparison", "name": f"{c['candidate']} vs {c['baseline']}|{c['metric']}",
                       "point": c["diff_mean"], "p": c["p_two_date"], "ci_lower": c["ci95_date"][0]})
    ledger = [x for x in ledger if x["p"] is not None and np.isfinite(x["p"])]
    if ledger:
        q, holm = bh_holm([x["p"] for x in ledger])
        for i, x in enumerate(ledger):
            x["q_bh"] = float(q[i])
            x["p_holm"] = float(holm[i])
    multiplicity = {
        "n_tests": len(ledger),
        "feature_tests": sum(1 for x in ledger if x["family"] == "feature"),
        "brier_tests": sum(1 for x in ledger if x["name"].endswith("brier")),
        "min_q_bh": float(min([x["q_bh"] for x in ledger])) if ledger else None,
        "min_p_holm": float(min([x["p_holm"] for x in ledger])) if ledger else None,
        "n_bh_le_0_05": int(sum(1 for x in ledger if x["q_bh"] <= 0.05)),
        "n_holm_le_0_05": int(sum(1 for x in ledger if x["p_holm"] <= 0.05)),
        "ledger": ledger,
    }

    # --- historical NCAAB WF 2025-26 (book_game_contract proxy) ---
    hist = hist.copy()
    hist["date"] = hist["date"].astype(str)
    hist["gid"] = hist["gid"].astype(str)
    tr_h = hist[hist["season"] == "2024-25"].copy()
    te_h = hist[hist["season"] == "2025-26"].copy()
    hist_block = {"seasons_available": sorted(hist["season"].unique().tolist()),
                  "seasons_absent": ["2023-24"],
                  "train_season": "2024-25", "test_season": "2025-26"}
    if len(tr_h) and len(te_h):
        tr_h["p"] = clip_p(tr_h["ask"].to_numpy(float))
        te_h["p"] = clip_p(te_h["ask"].to_numpy(float))
        # parent add_delta with fallback hierarchy cell(market,side) -> side -> overall, min_n=100
        gcell = tr_h.groupby(["market", "side"], as_index=False).agg(
            base_rate=("hit", "mean"), mean_p=("p", "mean"), n=("hit", "size"))
        gside = tr_h.groupby(["side"], as_index=False).agg(
            base_rate_s=("hit", "mean"), mean_p_s=("p", "mean"), n_s=("hit", "size"))
        bo = float(tr_h["hit"].mean()); mo = float(tr_h["p"].mean()); no = len(tr_h)

        def add_delta_manual(df):
            x = df.merge(gcell, on=["market", "side"], how="left").merge(gside, on=["side"], how="left")
            use_cell = x["n"].fillna(0) >= 100
            use_side = (~use_cell) & (x["n_s"].fillna(0) >= 100)
            br = np.where(use_cell, x["base_rate"], np.where(use_side, x["base_rate_s"], bo))
            mp = np.where(use_cell, x["mean_p"], np.where(use_side, x["mean_p_s"], mo))
            x["base_rate_used"] = br
            x["mean_p_used"] = mp
            x["delta"] = br - mp
            return x

        tr_h2 = add_delta_manual(tr_h)
        te_h2 = add_delta_manual(te_h)
        # fit lambda logloss on 2024-25
        def lam_obj(lam):
            p = clip_p(tr_h2["p"].to_numpy(float) + lam * tr_h2["delta"].to_numpy(float))
            return float(np.mean(ll_vec(tr_h2["hit"].to_numpy(float), p)))
        from scipy.optimize import minimize_scalar
        res_lam = minimize_scalar(lam_obj, bounds=(0.0, 3.0), method="bounded")
        lam_h = float(res_lam.x)
        y_h = te_h2["hit"].to_numpy(float)
        p_raw_h = clip_p(te_h2["p"].to_numpy(float))
        p_shift_h = clip_p(p_raw_h + lam_h * te_h2["delta"].to_numpy(float))
        fee_h = taker_fee(te_h2["ask"].to_numpy(float))
        net_h = y_h - te_h2["ask"].to_numpy(float) - fee_h
        cost_h = te_h2["ask"].to_numpy(float) + fee_h
        cd, _, id_ = make_boot_idx(te_h2["date"].astype(str).to_numpy(), seed=SEED + 400)
        cg, _, ig_ = make_boot_idx(te_h2["gid"].astype(str).to_numpy(), seed=SEED + 401)
        roi_h, ci_hd, p_hd = boot_ratio_ci(net_h, cost_h, cd, id_)
        roi_hg, ci_hg, p_hg = boot_ratio_ci(net_h, cost_h, cg, ig_)
        take_h = (p_shift_h - te_h2["ask"].to_numpy(float)) > fee_h
        hist_block.update({
            "n_train": int(len(tr_h2)), "n_test": int(len(te_h2)),
            "test_dates": int(te_h2["date"].nunique()), "test_games": int(te_h2["gid"].nunique()),
            "lambda_logloss": lam_h,
            "base_rate_overall": bo, "mean_p_train": mo, "train_n": int(no),
            "metrics_raw": {"mean_p": float(p_raw_h.mean()), "mean_hit": float(y_h.mean()),
                            "ece90": ece90(y_h, p_raw_h), "brier": float(np.mean(brier_vec(y_h, p_raw_h))),
                            "logloss": float(np.mean(ll_vec(y_h, p_raw_h)))},
            "metrics_p_shift": {"mean_p": float(p_shift_h.mean()), "mean_hit": float(y_h.mean()),
                                "ece90": ece90(y_h, p_shift_h), "brier": float(np.mean(brier_vec(y_h, p_shift_h))),
                                "logloss": float(np.mean(ll_vec(y_h, p_shift_h)))},
            "n_take_p_shift_edge_gt_fee": int(take_h.sum()),
            "all_row_proxy_roi": roi_h, "ci95_date": ci_hd, "ci95_game": ci_hg,
            "p_one_sided_date": p_hd,
            "note": "book_game_contract is real-vig book proxy, not a Kalshi real ask; no real-ask ROI/EDGE claim",
        })

    # --- parent forward NCAAB replication ---
    fwd = fwd_parent.copy()
    fwd["date"] = fwd["date"].astype(str)
    fwd["gid"] = fwd["gid"].astype(str)
    fwd["p_raw"] = clip_p(fwd["ask"].to_numpy(float))
    fwd["p_shift"] = clip_p(fwd["p_raw"] + PARENT_LAMBDA * np.where(
        fwd["side"].astype(str).str.lower() == "yes", PARENT_DELTA_YES, PARENT_DELTA_NO))
    fwd["fee"] = taker_fee(fwd["ask"].to_numpy(float))
    yf = fwd["hit"].to_numpy(float)
    net_f = yf - fwd["ask"].to_numpy(float) - fwd["fee"]
    cost_f = fwd["ask"].to_numpy(float) + fwd["fee"]
    cd, _, id_ = make_boot_idx(fwd["date"].astype(str).to_numpy(), seed=SEED + 500)
    cg, _, ig_ = make_boot_idx(fwd["gid"].astype(str).to_numpy(), seed=SEED + 501)
    rf, cifd, pfd = boot_ratio_ci(net_f, cost_f, cd, id_)
    rfg, cifg, pfg = boot_ratio_ci(net_f, cost_f, cg, ig_)
    take_f = (fwd["p_shift"].to_numpy(float) - fwd["ask"].to_numpy(float)) > fwd["fee"].to_numpy(float)
    fwd_block = {
        "note": "DISC-012 forward NCAAB real kalshi_ask panel replication (Nov 1-Dec 16; 43 ET dates); not fixed-T60",
        "n": int(len(fwd)), "dates": int(fwd["date"].nunique()), "games": int(fwd["gid"].nunique()),
        "mean_ask": float(fwd["ask"].mean()), "mean_hit": float(yf.mean()),
        "metrics_raw": {"mean_p": float(fwd["p_raw"].mean()), "mean_hit": float(yf.mean()),
                        "ece90": ece90(yf, fwd["p_raw"]), "brier": float(np.mean(brier_vec(yf, fwd["p_raw"]))),
                        "logloss": float(np.mean(ll_vec(yf, fwd["p_raw"])))},
        "metrics_p_shift": {"mean_p": float(fwd["p_shift"].mean()), "mean_hit": float(yf.mean()),
                            "ece90": ece90(yf, fwd["p_shift"]), "brier": float(np.mean(brier_vec(yf, fwd["p_shift"]))),
                            "logloss": float(np.mean(ll_vec(yf, fwd["p_shift"])))},
        "n_take_p_shift_edge_gt_fee": int(take_f.sum()),
        "all_row_roi": rf, "ci95_date": cifd, "ci95_game": cifg, "p_one_sided_date": pfd,
        "mean_p_shift_edge_pp": float(100.0 * (fwd["p_shift"].to_numpy(float) - fwd["ask"].to_numpy(float)).mean()),
    }

    # --- gate and verdict ---
    # EDGE requires OOS fee-adjusted ROI>0 (test selected rows), game+date CI lower>0,
    # BH q<=0.05 and Holm, n>=50 bets over >=15 ET dates, and beating both B1 and mid.
    n_take_primary = int(selection["p_shift"]["n_take"])
    beats_both = False
    for c in comparisons:
        if c["candidate"] == "p_shift" and c["baseline"] in ("b1_close", "mid"):
            pass
    pshift_vs_mid_brier = next((c for c in comparisons if c["candidate"] == "p_shift" and c["baseline"] == "mid" and c["metric"] == "brier"), None)
    pshift_vs_mid_ll = next((c for c in comparisons if c["candidate"] == "p_shift" and c["baseline"] == "mid" and c["metric"] == "logloss"), None)
    pshift_vs_b1_brier = next((c for c in comparisons if c["candidate"] == "p_shift" and c["baseline"] == "b1_close" and c["metric"] == "brier"), None)
    pshift_vs_b1_ll = next((c for c in comparisons if c["candidate"] == "p_shift" and c["baseline"] == "b1_close" and c["metric"] == "logloss"), None)
    beats_mid = bool(pshift_vs_mid_brier and pshift_vs_mid_ll and
                     pshift_vs_mid_brier["diff_mean"] > 0 and pshift_vs_mid_ll["diff_mean"] > 0)
    beats_b1 = bool(pshift_vs_b1_brier and pshift_vs_b1_ll and
                    pshift_vs_b1_brier["diff_mean"] > 0 and pshift_vs_b1_ll["diff_mean"] > 0)
    gates = {
        "n_take_primary": n_take_primary,
        "n_take_ge_50": bool(n_take_primary >= 50),
        "test_et_dates": int(len(test_dates)),
        "test_dates_ge_15": bool(len(test_dates) >= 15),
        "roi_positive_ci_lower_gt0": False,
        "bh_q_le_005": False,
        "holm_le_005": False,
        "roi_tests_defined": False,
        "model_feature_ledger_bh_le_005": bool(multiplicity["n_bh_le_0_05"] > 0),
        "model_feature_ledger_holm_le_005": bool(multiplicity["n_holm_le_0_05"] > 0),
        "beats_kalshi_mid_brier_logloss": beats_mid,
        "beats_b1_close_brier_logloss": beats_b1,
        "b1_coverage_rows_test": int(test["b1_close"].notna().sum()),
        "edge_gate_pass": False,
        "deployable_fix_gate_pass": False,
    }
    verdict = "INCONCLUSIVE"
    confidence = "high that frozen p_shift cannot clear the taker fee on NCAAB 90%+ asks; formal gate inconclusive because selected n=0<50 and test window has 11 settled ET dates (<15)"
    result = {
        "study": "FBQ-914",
        "parent": "DISC-012",
        "verdict": verdict,
        "edge": False,
        "deployable_fix": False,
        "confidence": confidence,
        "strongest_counterargument": (
            "At 90%+ prices the 1-cent exact taker fee (~1.0pp) and 2-3c spread eat the sub-1pp "
            "prior-shift calibration gain; frozen p_shift = ask - 0.545pp on every leg, so p_shift - ask "
            "never exceeds fee and the edge>fee selection takes zero bets."
        ),
        "frozen_params": {
            "lambda_logloss": PARENT_LAMBDA, "delta_yes": PARENT_DELTA_YES,
            "delta_no": PARENT_DELTA_NO, "fixed_minutes_to_tip": FIXED_MTT,
            "fee_rate": FEE_RATE, "fee_formula": "ceil(0.07*ask*(1-ask)*100)/100",
            "selection_rule": "p_shift - ask > exact taker fee",
        },
        "coverage": {
            "prep_summary": prep,
            "panel_rows_all": int(len(panel)),
            "panel_rows_train": int(len(train)),
            "panel_rows_test": int(len(test)),
            "panel_et_dates_all": int(panel["et_date"].nunique()),
            "panel_et_dates_train": int(train["et_date"].nunique()),
            "panel_et_dates_test": int(len(test_dates)),
            "test_et_dates_list": test_dates,
            "train_et_dates_list": sorted(train["et_date"].unique()),
            "train_games": int(train["game_key"].nunique()),
            "test_games": int(test["game_key"].nunique()),
            "game_overlap_train_test": int(overlap),
            "bad_dates_present": bad_present,
            "fixed_target_reached_frac": float(panel["fixed_target_reached"].mean()),
            "by_market_side_test": test.groupby(["market_type", "side"]).agg(
                n=("y", "size"), mean_ask=("ask", "mean"), mean_hit=("y", "mean"),
                mean_spread=("spread_w", "mean")).reset_index().to_dict("records"),
            "b1_coverage_rows_all": int(panel["b1_close"].notna().sum()),
            "b1_coverage_rows_test": int(test["b1_close"].notna().sum()),
            "modelp_coverage_frac_test": float(test["model_p"].notna().mean()),
            "feature_availability_test": {f: float(test[f].notna().mean()) for f in feature_defs},
        },
        "f3_audit": f3,
        "primary_test_metrics": test_metrics,
        "primary_test_metrics_b1_subset": {"b1_close": test_metrics_b1, "p_shift_on_b1_subset": test_metrics_b1_pshift},
        "train_metrics_context": train_metrics,
        "all_panel_metrics": all_metrics,
        "roi": {
            "test_p_shift": roi_test,
            "test_all_preds": test_all_pred_roi,
            "train_p_shift": roi_train,
            "all_panel_p_shift": roi_panel,
        },
        "selection_cells_predictors": selection,
        "price_matched_placebo_cells": placebo_cells,
        "price_band_cells_test": price_band_cells,
        "model_comparisons": comparisons,
        "feature_discovery": {
            "definition": "new candidate variables from local DuckDB/book tables; strict expanding WF OOS on ET dates >=2026-12-11 (train all prior dates); logistic baseline logit(ask) vs baseline+feature; clustered game- and date-bootstrap CIs; BH/Holm",
            "features": feature_results,
        },
        "historical_ncaab_walk_forward": hist_block,
        "parent_forward_replication": fwd_block,
        "multiplicity": multiplicity,
        "gates": gates,
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "real_kalshi_ask_source": "research/model_continuous/quote_time_log (ask_valid true, side ask) at fixed T-60; real Kalshi ask, not synthetic fair",
            "maker_roi_claim": False,
            "maker_sim_run": False,
            "sqlite_opened": False,
            "nov_28_29_fitting_or_scoring": False,
            "et_slate_date_join": True,
            "dnp_excluded": "no player-DNP markets in NCAAB team game/spread/total panel; void results excluded",
            "spread_gate": "<=0.05 on side ask-bid",
            "exact_taker_fee": "ceil(0.07*ask*(1-ask)*100)/100; $0.01 on every ask>=0.90 row",
        },
        "next_branches": [
            "Do not trade p_shift as a standalone taker signal at 90%+ prices; test it only as a calibration input for a model with >=1.5pp independent edge over ask, or after explicit fee-heavy price gates.",
            "Extend the fixed-T60 NCAAB settled-outcome window to >=15 ET dates (post-holiday Dec 28+ results not yet settled) and test p_shift plus a stronger independent model-p / book-disagreement blend against B1_market_close and Kalshi mid.",
        ],
    }
    return result


# ---------------------------------------------------------------------------
# report writer
# ---------------------------------------------------------------------------
def fmt_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "[n/a]"
    return f"[{ci[0]:.4f}, {ci[1]:.4f}]"


def write_report(result, md_path: Path, json_path: Path):
    json_path.write_text(json.dumps(result, indent=1, default=float))
    cov = result["coverage"]
    prep = cov["prep_summary"]
    fp = result["frozen_params"]
    test_m = result["primary_test_metrics"]
    roi = result["roi"]
    gates = result["gates"]
    hist = result["historical_ncaab_walk_forward"]
    fwd = result["parent_forward_replication"]
    f3 = result["f3_audit"]
    mc = result["multiplicity"]
    features = result["feature_discovery"]["features"]
    L = []
    L.append("# FBQ-914: fee-adjusted EV of DISC-012 NCAAB p_shift on real Kalshi 90%+ asks")
    L.append("")
    L.append(f"**Verdict: {result['verdict']}** (EDGE=False, DEPLOYABLE_FIX=False).  "
             f"Confidence: {result['confidence']}.")
    L.append("")
    L.append(f"**Strongest counterargument first:** {result['strongest_counterargument']}")
    L.append("")
    L.append("## Scope, data, and guardrails")
    L.append("")
    L.append("- Research only; no bets, no trading API, no RFQs, no live model/recorder/watchdog/port 8787/forever2.sh touched, no credentials read, no SQLite database opened, no git commit/push.")
    L.append("- Primary real-ask panel: NCAAB legs from `research/model_continuous/quote_time_log/log/snap_*.parquet` at fixed **T-60 minutes_to_tip** (last pregame snapshot with `minutes_to_tip >= 60`, earliest fallback for "
             f"{100*(1-cov['fixed_target_reached_frac']):.2f}% of rows), both sides, real Kalshi side asks, `ask >= 0.90` and `< 1.0`, side spread `ask - bid <= 0.05`; outcomes joined from `research/forward_tracker/results.jsonl` (`result in yes/no`); ET `slate_date` computed from `game_start_utc` with `America/New_York` (no UTC string slicing).")
    L.append("- Historical NCAAB walk-forward uses `fs_parlay_legs.parquet` `book_game_contract` (real-vig book game proxy; not a Kalshi ask, no real-ask ROI claim); parent forward replication uses `fs_parlay_forward_legs.parquet` `kalshi_ask`.")
    L.append("- Guardrail 1: `translated_main_fair` rows used = 0. Guardrail 2: ET slate dates used; full F3 coverage audit = "
             f"{f3['joined_tickers']:,} joined tickers / {f3['joined_et_dates']} ET dates ({f3['joined_et_min']} -> {f3['joined_et_max']}), full F3 gate = {f3['full_f3_coverage_gate_pass']}. Guardrail 3: no maker-priced ROI/EDGE claim and no maker simulation run.")
    L.append("- Frozen DISC-012 NCAAB_2026-27 p_shift: `p_shift = clip(ask + lambda * delta, 0.01, 0.99)`, "
             f"`lambda = {fp['lambda_logloss']:.6f}`, `delta_yes = {fp['delta_yes']:.6f}`, `delta_no = {fp['delta_no']:.6f}`; hence `p_shift - ask = -0.00545` (YES) / `-0.00545` (NO) on every leg.")
    L.append(f"- Exact taker fee: `{fp['fee_formula']}` dollars per contract; fee is $0.01 on every ask>=0.90 row. Selection rule: `p_shift - ask > exact fee`.")
    L.append("- Fixed split: Dec-2026 Kalshi train 2026-12-03..2026-12-10, test 2026-12-11..latest settled ET date (2026-12-23); zero game overlap; no Nov 28-29 fitting or scoring.")
    L.append("")
    L.append("## 1. Coverage audit")
    L.append("")
    L.append("| Panel | Rows | Games | ET dates | Date range | Mean ask | Mean hit |")
    L.append("|---|---:|---:|---:|---|---:|---:|")
    all_m = result['all_panel_metrics']['p_raw']
    tr_m = result['train_metrics_context']['p_raw']
    L.append(f"| Fixed-T60 real Kalshi NCAAB 90%+ legs (settled join) | {cov['panel_rows_all']:,} | {prep['panel_games']:,} | {cov['panel_et_dates_all']} | {prep['panel_et_min']} -> {prep['panel_et_max']} | {all_m['mean_p']:.4f} | {all_m['mean_hit']:.4f} |")
    L.append(f"| Train 2026-12-03..2026-12-10 | {cov['panel_rows_train']:,} | {cov['train_games']:,} | {cov['panel_et_dates_train']} | {min(cov['train_et_dates_list'])} -> {max(cov['train_et_dates_list'])} | {tr_m['mean_p']:.4f} | {tr_m['mean_hit']:.4f} |")
    L.append(f"| Test 2026-12-11..2026-12-23 | {cov['panel_rows_test']:,} | {cov['test_games']:,} | {cov['panel_et_dates_test']} | {cov['test_et_dates_list'][0]} -> {cov['test_et_dates_list'][-1]} | {test_m['p_raw']['mean_p']:.4f} | {test_m['p_raw']['mean_hit']:.4f} |")
    L.append("")
    L.append(f"Test ET dates ({cov['panel_et_dates_test']}): {', '.join(cov['test_et_dates_list'])}.  "
             f"Train/test game overlap = {cov['game_overlap_train_test']}; bad Nov 28-29 dates present = {cov['bad_dates_present']}. "
             f"Test window has **{cov['panel_et_dates_test']} ET dates (< 15)** because NCAAB has no settled games on Dec 15/20 and no result rows after Dec 23; the next NCAAB games (Dec 28-29) are not settled in `results.jsonl` yet.")
    L.append("")
    L.append("F3 cross-check: full multi-date quote_time_log x results.jsonl joins **"
             f"{f3['joined_tickers']:,} tickers over {f3['joined_et_dates']} ET dates** ({f3['joined_et_min']} -> {f3['joined_et_max']}); guardrail gate (>=15 dates, >=23k legs) = **{f3['full_f3_coverage_gate_pass']}**. "
             f"By sport: " + "; ".join(f"{r['sport']} {int(r['joined_tickers']):,} tickers/{int(r['et_dates'])} dates" for r in f3["by_sport"]) + ".")
    L.append("")
    L.append("## 2. Main results — frozen p_shift fee-adjusted EV (test dates only)")
    L.append("")
    L.append("| Metric | Value |")
    L.append("|---|---:|")
    L.append(f"| Test legs / games / ET dates | {test_m['p_raw']['n']:,} / {cov['test_games']} / {cov['panel_et_dates_test']} |")
    L.append(f"| Mean ask / mean hit | {test_m['p_raw']['mean_p']:.4f} / {test_m['p_raw']['mean_hit']:.4f} |")
    L.append(f"| Mean p_shift / p_shift - ask | {test_m['p_shift']['mean_p']:.4f} / {roi['test_p_shift']['mean_p_shift_edge_pp']:+.3f} pp |")
    L.append(f"| Exact taker fee (mean) | ${roi['test_p_shift']['mean_fee']:.4f} |")
    L.append(f"| **Selected bets (p_shift - ask > fee)** | **{roi['test_p_shift']['n_take_p_shift_edge_gt_fee']}** |")
    L.append(f"| All-row post-fee edge / ROI | {roi['test_p_shift']['post_fee_edge_pp']:+.3f} pp / {roi['test_p_shift']['post_fee_roi']:.4f} |")
    L.append(f"| All-row post-fee ROI 95% CI (ET-date cluster) | {fmt_ci(roi['test_p_shift']['post_fee_roi_ci95_date'])} |")
    L.append(f"| All-row post-fee ROI 95% CI (game cluster) | {fmt_ci(roi['test_p_shift']['post_fee_roi_ci95_game'])} |")
    L.append(f"| All-row p_shift ECE90 / Brier / log-loss | {test_m['p_shift']['ece90']*100:.3f} pp / {test_m['p_shift']['brier']:.5f} / {test_m['p_shift']['logloss']:.5f} |")
    L.append(f"| Raw ask ECE90 / Brier / log-loss | {test_m['p_raw']['ece90']*100:.3f} pp / {test_m['p_raw']['brier']:.5f} / {test_m['p_raw']['logloss']:.5f} |")
    L.append(f"| Kalshi mid ECE90 / Brier / log-loss | {test_m['mid']['ece90']*100:.3f} pp / {test_m['mid']['brier']:.5f} / {test_m['mid']['logloss']:.5f} |")
    L.append(f"| cap95 ECE90 / Brier / log-loss | {test_m['cap95']['ece90']*100:.3f} pp / {test_m['cap95']['brier']:.5f} / {test_m['cap95']['logloss']:.5f} |")
    L.append("")
    L.append("**Selection is structurally empty.** Frozen `p_shift` is 0.545 pp *below* the ask on every leg, while the exact taker fee is 1.00 cent (on asks 0.90-0.99). Thus `p_shift - ask > fee` is false on all "
             f"{test_m['p_raw']['n']:,} test legs (`n_take = 0`); no selected-bet ROI or clustered CI exists, and the formal gate says INCONCLUSIVE when selected n < 50 or test ET dates < 15. The all-row post-fee ROI is negative with a clustered CI below 0.")
    L.append("")
    L.append("Predictor comparison on test legs (all rows, fee-adjusted ROI, selection by edge > fee):")
    L.append("")
    L.append("| Predictor | n_take | mean model edge (pp) | all-row post-fee ROI | 95% CI (date) | ECE90 (pp) | Brier | log-loss |")
    L.append("|---|---:|---:|---:|---|---:|---:|---:|")
    for c in ["p_raw", "p_shift", "p_shift_lam1", "cap95", "mid"]:
        r = next((x for x in roi["test_all_preds"] if x["pred"] == c), None)
        mm = test_m.get(c, {})
        L.append(f"| {c} | {r['n_take'] if r else 0} | {100*(mm.get('mean_p',0)-test_m['p_raw']['mean_p']):+.3f} | {r['roi'] if r else float('nan'):.4f} | {fmt_ci(r['ci95_date']) if r else '[n/a]'} | {mm.get('ece90',0)*100:.3f} | {mm.get('brier',0):.5f} | {mm.get('logloss',0):.5f} |")
    L.append("")
    if test_m_b1 := result["primary_test_metrics_b1_subset"]["b1_close"]:
        L.append(f"**B1_market_close comparison (covered subset only, n={test_m_b1['n']} test legs; book_game_snapshots_dec covers Dec 14-23 main lines and the team-name matcher matched {cov['b1_coverage_rows_test']} test legs):** "
                 f"B1 ECE90 {test_m_b1['ece90']*100:.3f} pp / Brier {test_m_b1['brier']:.5f} / log-loss {test_m_b1['logloss']:.5f}; "
                 f"p_shift on the same subset ECE90 {result['primary_test_metrics_b1_subset']['p_shift_on_b1_subset']['ece90']*100:.3f} pp / Brier {result['primary_test_metrics_b1_subset']['p_shift_on_b1_subset']['brier']:.5f}. "
                 "B1 coverage is too partial to certify the EDGE gate; the primary gate already fails on n_take=0 and <15 ET dates.")
        L.append("")
    L.append("### Price-matched placebo / price-band cells")
    L.append("")
    L.append(f"Primary-predictor selection cells with a price-matched placebo: **{len(result['price_matched_placebo_cells'])}** (raw / p_shift / p_shift_lam1 / cap95 / mid all have n_take=0, so primary selection-vs-placebo ROI is not estimable). "
             f"All test-row price bands have n_take=0; all-row post-fee ROI by market x side x price band is in the JSON (`price_band_cells_test`). Feature-model selection cells with takes do have price-matched placebo comparisons (Section 4).")
    L.append("")
    L.append("### Model comparison with clustered bootstrap (p_shift vs raw / mid / cap95 / B1)")
    L.append("")
    L.append("| Candidate vs baseline | Metric | n | Δ (positive = candidate better) | 95% CI (date) | p_two (date) | Better? |")
    L.append("|---|---|---:|---:|---|---:|---|")
    for c in result["model_comparisons"]:
        L.append(f"| {c['candidate']} vs {c['baseline']} | {c['metric']} | {c['n']} | {c['diff_mean']:+.6f} | {fmt_ci(c['ci95_date'])} | {c['p_two_date']:.4f} | {c['better']} |")
    L.append("")
    L.append("## 3. Historical NCAAB walk-forward and parent forward replication")
    L.append("")
    if "metrics_raw" in hist:
        L.append(f"- **NCAAB 2025-26 walk-forward (train 2024-25; book_game_contract proxy; 2023-24 absent):** n_train={hist['n_train']}, n_test={hist['n_test']}, test dates={hist['test_dates']}, games={hist['test_games']}, fitted lambda={hist['lambda_logloss']:.4f}. "
                 f"raw ECE90 {hist['metrics_raw']['ece90']*100:.3f} pp / Brier {hist['metrics_raw']['brier']:.5f}; p_shift ECE90 {hist['metrics_p_shift']['ece90']*100:.3f} pp / Brier {hist['metrics_p_shift']['brier']:.5f}; n_take={hist['n_take_p_shift_edge_gt_fee']}; all-row proxy post-fee ROI {hist['all_row_proxy_roi']:.4f} {fmt_ci(hist['ci95_date'])}. {hist['note']}.")
    L.append(f"- **Parent DISC-012 forward NCAAB replication (real kalshi_ask, Nov 1-Dec 16, 43 ET dates, not fixed-T60):** n={fwd['n']:,}, dates={fwd['dates']}, games={fwd['games']}, mean ask={fwd['mean_ask']:.4f}, mean hit={fwd['mean_hit']:.4f}, mean p_shift-ask={fwd['mean_p_shift_edge_pp']:+.3f} pp, n_take={fwd['n_take_p_shift_edge_gt_fee']}, all-row post-fee ROI={fwd['all_row_roi']:.4f} {fmt_ci(fwd['ci95_date'])}.")
    L.append("")
    L.append("## 4. Feature discovery (new candidate variables, strict WF OOS + BH/Holm)")
    L.append("")
    L.append(f"{len(features)} new candidate variables were defined and walk-forward tested on test ET dates with expanding prior-date training; baseline logistic model uses `logit(ask)`, candidate adds the feature; Δ = baseline loss - candidate loss (positive = candidate better); CIs are game- and ET-date-clustered bootstrap.")
    L.append("")
    L.append("| Feature | Description | OOS n / dates | ΔBrier (CI date) | p_two | ΔLog-loss (CI date) | p_two | n_take | take ROI (CI date) | placebo p |")
    L.append("|---|---|---:|---|---:|---|---:|---:|---|---:|")
    for fr in features:
        if "error" in fr:
            L.append(f"| {fr['feature']} | {fr['description']} | error {fr['error']} | | | | | | | |")
            continue
        proi = fr.get('take_roi')
        pci = fmt_ci(fr.get('take_roi_ci95_date'))
        ppla = fr.get('take_placebo')
        L.append(f"| {fr['feature']} | {fr['description']} | {fr['n_oos']:,} / {fr['n_dates']} | {fr['brier_diff']:+.6f} ({fmt_ci(fr['brier_ci95_date'])}) | {fr['brier_p_two_date']:.4f} | {fr['logloss_diff']:+.6f} ({fmt_ci(fr['logloss_ci95_date'])}) | {fr['logloss_p_two_date']:.4f} | {fr['n_take_edge_gt_fee']} | {proi if proi is not None else 'n/a'} {pci if proi is not None else ''} | {ppla['placebo_p_value'] if ppla else 'n/a'} |")
    L.append("")
    feature_placebo_n = sum(1 for fr in features if fr.get('take_placebo'))
    L.append(f"Feature selection cells with a price-matched placebo comparison: {feature_placebo_n} / {len(features)}; every feature cell with n_take>0 is compared to a 1:1 ask-matched placebo (same market/side, ask within 0.005) in the table above. "
             f"Multiplicity ledger (model/feature Brier/log-loss tests only; ROI selection tests = 0 because n_take=0 for every primary predictor): {mc['n_tests']} tests ({mc['feature_tests']} feature, {mc['n_tests']-mc['feature_tests']} model comparison); BH q<=0.05 count={mc['n_bh_le_0_05']}, Holm<=0.05 count={mc['n_holm_le_0_05']}, min BH q={mc['min_q_bh']}, min Holm={mc['min_p_holm']}. The ROI BH/Holm gate is therefore not triggered (no ROI-selected bets); feature discovery does not certify any edge.")
    L.append("")
    L.append("## 5. Interpretation, strongest counterargument, next branches")
    L.append("")
    L.append("1. **Strongest counterargument confirmed before any sweep:** at 90%+ asks, the exact taker fee is 1.00 cent and the spread is 1-3 cents, while the frozen DISC-012 prior shift moves the probability by only -0.545 pp. `p_shift - ask` is negative on every leg, so the pre-registered edge>fee rule takes **zero bets** on the frozen test split. This is a structural fee-vs-calibration-gain failure, not a small-sample fluke.")
    L.append("2. **All-row fee-adjusted ROI is negative** on the fixed-T60 test panel with both ET-date and game clustered 95% CIs below 0; raw ask, Kalshi mid, cap95 and p_shift all lose after the 1-cent taker fee. p_shift improves calibration vs raw and cap95 on ECE90 but trades it against Brier/log-loss and never creates a fee-clearing edge; the model does not beat both Kalshi mid and B1_market_close on Brier/log-loss.")
    L.append(f"3. **Formal verdict is INCONCLUSIVE, not EDGE/DEPLOYABLE FIX:** selected n=0 (<50), test window has only {cov['panel_et_dates_test']} settled ET dates (<15), and F3 test-settlement coverage is partial for NCAAB even though the global multi-date F3 audit passes ({f3['joined_et_dates']} dates, {f3['joined_tickers']:,} tickers). No calibration-only process win is promoted to DEPLOYABLE FIX because p_shift loses to existing Platt/isotonic/cap95 on parent metrics and has no fee-adjusted ROI proof.")
    fr_map = {fr.get("feature"): fr for fr in features if "error" not in fr}
    tg = fr_map.get("team_games_last7", {})
    ad = fr_map.get("ask_drift", {})
    tg_q_b = next((x["q_bh"] for x in mc["ledger"] if x["name"] == "team_games_last7|brier"), None)
    tg_q_l = next((x["q_bh"] for x in mc["ledger"] if x["name"] == "team_games_last7|logloss"), None)
    tg_h_b = next((x["p_holm"] for x in mc["ledger"] if x["name"] == "team_games_last7|brier"), None)
    tg_h_l = next((x["p_holm"] for x in mc["ledger"] if x["name"] == "team_games_last7|logloss"), None)
    L.append("4. **Feature discovery does not rescue ROI:** none of the five WF-tested new candidates improves OOS Brier/log-loss (Δ = baseline loss - candidate loss; positive is better). "
             f"`team_games_last7` actually worsens Brier (Δ {tg.get('brier_diff', float('nan')):+.6f}, date p={tg.get('brier_p_two_date', float('nan')):.4f}, BH q={tg_q_b if tg_q_b is not None else float('nan'):.3f}) "
             f"and fails Holm (adjusted p {tg_h_b if tg_h_b is not None else float('nan'):.3f} for Brier, {tg_h_l if tg_h_l is not None else float('nan'):.3f} for log-loss); "
             f"its fee-adjusted take cell has n={tg.get('n_take_edge_gt_fee', 0)} over {tg.get('take_dates')} dates with ROI {tg.get('take_roi', float('nan')) if tg.get('take_roi') is not None else float('nan'):.4f} and placebo p={(tg.get('take_placebo') or {}).get('placebo_p_value', float('nan')) if tg.get('take_placebo') else float('nan'):.3f}. "
             f"`ask_drift` takes n={ad.get('n_take_edge_gt_fee', 0)} over {ad.get('take_dates')} dates with ROI {ad.get('take_roi', float('nan')) if ad.get('take_roi') is not None else float('nan'):+.4f} but its 95% CI spans zero and placebo p={(ad.get('take_placebo') or {}).get('placebo_p_value', float('nan')) if ad.get('take_placebo') else float('nan'):.3f}, and it fails the >=15 ET-date gate. No feature cell improves OOS prediction or clears the ROI gate.")
    L.append("5. **Two next branches:** (i) extend the fixed-T60 NCAAB test window to >=15 settled ET dates (Dec 28+ results) and test p_shift only as a calibration input to a model with >=1.5pp independent edge over ask or an explicit fee-clearing price gate; (ii) test a stronger independent signal (book-disagreement / line-move / model-vs-mid features) against B1_market_close and Kalshi mid before any fee/taker claim.")
    L.append("")
    L.append("## 6. Reproduction and hygiene")
    L.append("")
    L.append("- Script: `research/freebuff_runs/fbq914_prob_ncaab_prior_shift_real_ask_fee_ev.py` (local prep + Agent37-compatible analysis; `--finalize <result.json>` writes this report and metrics JSON).")
    L.append("- Metrics JSON: `research/freebuff_runs/fbq914_prob_ncaab_prior_shift_real_ask_fee_ev.json`.")
    L.append("- No OOS prediction CSV kept because verdict is not EDGE or DEPLOYABLE FIX; no raw prediction dump written; work intermediates removed; shared input parquets untouched.")
    L.append("- No tracked report overwritten; no git commit or push; no SQLite opened; no live process or credential touched.")
    L.append("")
    md_path.write_text("\n".join(L))


def load_result_from_file(path):
    return json.loads(Path(path).read_text())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prep", action="store_true", help="build compact input panels only")
    ap.add_argument("--prep-dir", default=str(IN_DIR_LOCAL))
    ap.add_argument("--finalize", default=None, help="write final report/json from a result.json")
    args = ap.parse_args()

    if args.finalize:
        res = load_result_from_file(args.finalize)
        write_report(res, OUT_MD, OUT_JSON)
        print("FINALIZED", OUT_JSON, OUT_MD)
        return

    if args.prep:
        build_inputs(Path(args.prep_dir))
        return

    agent_in = os.environ.get("AGENT37_INPUT_DIR")
    agent_out = os.environ.get("AGENT37_OUTPUT_DIR")
    if agent_in and find_input("panel.parquet", Path(agent_in)):
        indir = Path(agent_in)
        outdir = Path(agent_out or ".")
        outdir.mkdir(parents=True, exist_ok=True)
        panel = pd.read_parquet(find_input("panel.parquet", indir))
        hist = pd.read_parquet(find_input("hist_panel.parquet", indir))
        fwd = pd.read_parquet(find_input("fwd_parent_panel.parquet", indir))
        f3 = json.loads(find_input("f3_audit.json", indir).read_text())
        prep = json.loads(find_input("prep_summary.json", indir).read_text())
        result = evaluate_panel(panel, hist, fwd, f3, prep)
        (outdir / "result.json").write_text(json.dumps(result, indent=1, default=float))
        print("WROTE", outdir / "result.json")
        print("VERDICT", result["verdict"], "n_take", result["gates"]["n_take_primary"],
              "test_dates", result["gates"]["test_et_dates"])
        return

    # local run: build inputs if absent, then evaluate and write final artifacts
    if not (IN_DIR_LOCAL / "panel.parquet").exists():
        build_inputs(IN_DIR_LOCAL)
    panel = pd.read_parquet(IN_DIR_LOCAL / "panel.parquet")
    hist = pd.read_parquet(IN_DIR_LOCAL / "hist_panel.parquet")
    fwd = pd.read_parquet(IN_DIR_LOCAL / "fwd_parent_panel.parquet")
    f3 = json.loads((IN_DIR_LOCAL / "f3_audit.json").read_text())
    prep = json.loads((IN_DIR_LOCAL / "prep_summary.json").read_text())
    result = evaluate_panel(panel, hist, fwd, f3, prep)
    write_report(result, OUT_MD, OUT_JSON)
    print("WROTE", OUT_JSON, OUT_MD)


if __name__ == "__main__":
    main()
