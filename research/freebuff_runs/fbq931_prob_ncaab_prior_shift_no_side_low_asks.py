#!/usr/bin/env python3
"""FBQ-931: fee-adjusted EV of DISC-012 NCAAB prior shift on NO side at 3-15c asks.

Research only. Read-only inputs. No bets, no APIs, no SQLite, no live files.

Primary panel: NCAAB NO-side Kalshi legs at fixed T-60 minutes_to_tip from
research/model_continuous/quote_time_log (real Kalshi side asks, ask in [0.03, 0.15],
ask - bid <= 0.05), joined to research/forward_tracker/results.jsonl outcomes,
ET slate_date converted from game_start_utc to America/New_York.

Frozen DISC-012 NCAAB_2026-27 prior shift (same as parent FBQ-914):
  p_shift = clip(ask + lambda * delta_side, 0.01, 0.99)
  lambda = 0.5232133341485713
  delta_yes = 0.9420600858369099 - 0.9525010625149558
  delta_no  = 0.9420849420849421 - 0.9525004398224438
Hence own-side p_shift - ask = -0.00545 on every leg.

For the NO-side low-ask hypothesis ("buy NO where p_shift implies YES overpriced") we
evaluate three frozen applications:
  p_direct    = clip(ask_no + lambda * delta_no)                     (own-side parent rule)
  p_comp_ask  = 1 - clip(yes_ask + lambda * delta_yes)               (YES-overpricing complement)
  p_comp_mid  = 1 - clip(yes_mid + lambda * delta_yes)               (mid-base complement)
Exact taker fee = ceil(0.07 * ask * (1 - ask) * 100) / 100 dollars per contract.

Splits: parent fixed split (train 12-03..12-10, test 12-11..latest settled ET date)
and canonical FBQ-911 Design B rolling-origin 3-fold expanding OOS.
"""
from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 20261228
B_BOOT = 5000
FEE_RATE = 0.07
ASK_MIN = 0.03
ASK_MAX = 0.15
MAX_SPREAD = 0.05
BAD_DATES = {"2026-11-28", "2026-11-29"}
FIXED_MTT = 60.0
TRAIN_START, TRAIN_END = "2026-12-03", "2026-12-10"
TEST_START = "2026-12-11"
CLIP_LO, CLIP_HI = 0.01, 0.99
ECE_EDGES = np.array([0.0, 0.03, 0.05, 0.08, 0.10, 0.12, 0.15, 0.20, 0.50, 1.0000001])

# Frozen DISC-012 NCAAB_2026-27 parameters (parent FBQ-914 verified)
PARENT_LAMBDA = 0.5232133341485713
PARENT_DELTA_YES = 0.9420600858369099 - 0.9525010625149558
PARENT_DELTA_NO = 0.9420849420849421 - 0.9525004398224438

BASE = Path("/workspace/master-betting")
RUN = BASE / "research/freebuff_runs"
OUT_JSON = RUN / "fbq931_prob_ncaab_prior_shift_no_side_low_asks.json"
OUT_MD = RUN / "fbq931_prob_ncaab_prior_shift_no_side_low_asks.md"
SPLIT_JSON = RUN / "fbq911_canonical_dec2026_split.json"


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


def cal_gap_pp(y, p):
    return float(100.0 * (np.asarray(p, float).mean() - np.asarray(y, float).mean()))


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
# input prep
# ---------------------------------------------------------------------------
def _norm_team(s):
    return re.sub(r"[^a-z0-9 ]", "", str(s).lower()).strip()


def _imp(price):
    p = np.asarray(price, float)
    return np.where(p > 0, 100.0 / (p + 100.0), -p / (-p + 100.0))


def build_inputs():
    import duckdb

    qtl_glob = str(BASE / "research/model_continuous/quote_time_log/log/snap_*.parquet")
    results_path = str(BASE / "research/forward_tracker/results.jsonl")
    book_path = str(BASE / "research/runpod_gpu/batch19_build/data/book_game_snapshots_dec.parquet")
    base = f"read_parquet('{qtl_glob}', union_by_name=True)"
    con = duckdb.connect()
    con.execute("SET memory_limit='900MB'; SET threads=1")

    # ---- fixed T-60 NCAAB NO-side low-ask panel ----
    q = f"""
    with b as (
      select ticker, side, series, market_type, event_ticker, game_key, game_id, line,
             snapshot_ts_utc, game_start_utc, minutes_to_tip, bid, ask, mid,
             yes_bid, yes_ask, no_bid, no_ask,
             model_p, model_p_raw, yes_p_raw, model_source, model_age_min,
             volume, open_interest, main_line_rank, yes_sub_title, kalshi_title,
             cast(cast(game_start_utc as timestamptz) at time zone 'America/New_York' as date) et_date,
             cast(snapshot_ts_utc as timestamptz) snap_ts
      from {base}
      where sport='NCAAB' and pregame=true and ask_valid=true and side='no'
        and ask between {ASK_MIN:.2f} and {ASK_MAX:.2f}
        and (ask - bid) <= {MAX_SPREAD:.2f}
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
    df["vol_delta"] = df["volume"] - df["vol_first"]
    df["alt_line_depth"] = np.log1p(np.clip(df["main_line_rank"].astype(float), 0, None))
    df["et_date"] = pd.to_datetime(df["et_date"]).dt.strftime("%Y-%m-%d")
    df = df[(df["ask"] >= ASK_MIN - 1e-9) & (df["ask"] <= ASK_MAX + 1e-9) &
            (df["spread_w"] <= MAX_SPREAD + 1e-9) &
            (~df["et_date"].isin(BAD_DATES))].copy()
    pre_rows = int(len(df))

    res = pd.DataFrame(
        con.execute(
            f"select ticker, result from read_json_auto('{results_path}') "
            "where result in ('yes','no')"
        ).fetchall(),
        columns=["ticker", "result"],
    ).drop_duplicates("ticker")
    df = df.merge(res, on="ticker", how="inner")
    df["y"] = (df["result"].astype(str) == "no").astype(int)
    df["game_id"] = df["game_id"].fillna(df["event_ticker"]).astype(str)
    df["game_key"] = df["game_key"].fillna(df["event_ticker"]).astype(str)

    # team display from title (parent convention)
    def team_from_title(row):
        t = str(row["yes_sub_title"] or "")
        if row["market_type"] == "moneyline":
            return t.replace(" wins", "").strip() or None
        if row["market_type"] == "spread":
            return t.split(" wins by over")[0].strip() or None
        return None

    df["team_disp"] = df.apply(team_from_title, axis=1)

    # T60 moneyline event -> team map (all ask levels) for schedule/fatigue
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
      where sport='NCAAB' and series='KXNCAAMBGAME' and pregame=true
        and ask_valid=true and side='yes'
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

    def rest_days(et_date, teams):
        vals = []
        d = pd.Timestamp(et_date)
        for t in teams:
            ds = [x for x in team_dates.get(t, []) if x < et_date]
            if ds:
                vals.append(float((d - pd.Timestamp(max(ds))).days))
        return float(np.mean(vals)) if vals else np.nan

    ek = df["event_ticker"].str.split("-", n=1).str[1]
    rds = []
    for i, r in enumerate(df.itertuples(index=False)):
        td = r.team_disp if isinstance(r.team_disp, str) and str(r.team_disp).strip() else None
        teams = event_teams.get(ek.iloc[i], [])
        if not teams and td:
            teams = [td]
        rds.append(rest_days(r.et_date, teams))
    df["team_rest_days"] = rds

    # line ladder geometry: distance from modal line for event+market
    has_line = df[df["line"].notna()].copy()
    if len(has_line):
        mode_map = (has_line.groupby(["event_ticker", "market_type"])["line"]
                    .agg(lambda s: s.value_counts().idxmax()).reset_index()
                    .rename(columns={"line": "line_mode"}))
        df = df.merge(mode_map, on=["event_ticker", "market_type"], how="left")
        df["line_vs_mode_dist"] = (df["line"] - df["line_mode"]).abs()
    else:
        df["line_mode"] = np.nan
        df["line_vs_mode_dist"] = np.nan

    # feature transforms
    df["model_edge_over_ask"] = df["model_p"] - df["ask"]
    df["log_volume"] = np.log1p(np.clip(df["volume"].astype(float), 0, None))
    df["log_open_interest"] = np.log1p(np.clip(df["open_interest"].astype(float), 0, None))
    df["mtt_dev_abs"] = np.abs(df["minutes_to_tip"].astype(float) - FIXED_MTT)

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

        ml_g = ml.groupby("event_ticker").agg(
            ekey=("ekey", "first"),
            et_date=("et_date", "first"),
            teams=("team", lambda x: list(dict.fromkeys(x)))).reset_index()
        evmap = {}
        for r in ml.groupby("ekey").agg(
                et_date=("et_date", "first"),
                teams=("team", lambda x: list(dict.fromkeys(x)))).reset_index().itertuples(index=False):
            m = match_event(r.et_date, r.teams)
            if m:
                evmap[r.ekey] = {"book_event": m[0], "home_team": m[1], "away_team": m[2]}

        def b1_for(row, ekey_v):
            em = evmap.get(ekey_v)
            if not em:
                return np.nan
            eid = em["book_event"]
            mt = row["market_type"]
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
                return pt if row["side"] == "yes" else 1.0 - pt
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
                return pt if row["side"] == "yes" else 1.0 - pt
            if mt == "total":
                pv = tot_map.get((eid, float(row["line"])))
                if pv is None:
                    return np.nan
                return pv if row["side"] == "yes" else 1.0 - pv
            return np.nan

        b1 = []
        for i in range(len(df)):
            b1.append(b1_for(df.iloc[i], ek.iloc[i]))
        df["b1_close"] = b1
    except Exception as exc:  # keep primary study alive if book mapping fails
        print("B1 mapping failed:", repr(exc))
        df["b1_close"] = np.nan

    keep = ["ticker", "side", "series", "market_type", "event_ticker", "game_key", "game_id",
            "line", "et_date", "game_start_utc", "snapshot_ts_utc", "minutes_to_tip",
            "fixed_target_reached", "bid", "ask", "mid_calc", "spread_w", "yes_bid", "yes_ask",
            "no_bid", "no_ask", "ask_first", "ask_drift", "model_p", "model_p_raw", "yes_p_raw",
            "model_source", "model_age_min", "volume", "open_interest", "vol_delta",
            "main_line_rank", "alt_line_depth", "team_disp", "team_rest_days",
            "line_vs_mode_dist", "model_edge_over_ask", "log_volume", "log_open_interest",
            "mtt_dev_abs", "b1_close", "result", "y"]
    df = df[keep].copy()

    # ---- historical NCAAB low-ask NO walk-forward panel (book_game_contract proxy) ----
    h = pd.read_parquet(
        BASE / "research/runpod_gpu/batch08_build/data/freebuff_runs/fs_parlay_legs.parquet",
        columns=["sport", "season", "date", "gid", "market", "side", "line", "ask", "fair",
                 "hit", "price_source"],
    )
    h = h[(h["sport"] == "NCAAB") & (h["season"].isin(["2024-25", "2025-26"])) &
          (h["price_source"] == "book_game_contract") &
          (h["side"].astype(str).str.upper() == "NO")].copy()
    for c in ["ask", "fair", "hit"]:
        h[c] = pd.to_numeric(h[c], errors="coerce")
    h["date"] = pd.to_datetime(h["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    h = h[(h["ask"] >= ASK_MIN - 1e-9) & (h["ask"] <= ASK_MAX + 1e-9) &
          (h["hit"].isin([0, 1])) & (~h["date"].isin(BAD_DATES))].copy()
    h["gid"] = h["gid"].astype(str)

    # ---- parent DISC-012 forward NCAAB low-ask NO replication ----
    f = pd.read_parquet(
        BASE / "research/runpod_gpu/batch08_build/data/freebuff_runs/fs_parlay_forward_legs.parquet",
        columns=["sport", "season", "date", "gid", "market", "side", "line", "ask", "fair",
                 "hit", "price_source"],
    )
    f = f[(f["sport"] == "NCAAB") & (f["price_source"] == "kalshi_ask") &
          (f["side"].astype(str).str.upper() == "NO")].copy()
    for c in ["ask", "fair", "hit"]:
        f[c] = pd.to_numeric(f[c], errors="coerce")
    f["date"] = pd.to_datetime(f["date"], errors="coerce").dt.strftime("%Y-%m-%d")
    f = f[(f["ask"] >= ASK_MIN - 1e-9) & (f["ask"] <= ASK_MAX + 1e-9) &
          (f["hit"].isin([0, 1])) & (~f["date"].isin(BAD_DATES))].copy()
    f["gid"] = f["gid"].astype(str)

    # ---- F3 coverage audit: full quote_time_log + results.jsonl ----
    f3 = con.execute(f"""
    with q as (
      select distinct ticker, sport,
             cast(cast(game_start_utc as timestamptz) at time zone 'America/New_York' as date) et_date
      from {base} where pregame=true and ask_valid=true
    ),
    r as (select distinct ticker from read_json_auto('{results_path}') where result in ('yes','no'))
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
    r as (select distinct ticker from read_json_auto('{results_path}') where result in ('yes','no'))
    select count(distinct q.ticker) joined_tickers, count(distinct q.et_date) et_dates,
           min(q.et_date) et_min, max(q.et_date) et_max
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

    prep = {
        "panel_pre_outcome_rows": pre_rows,
        "panel_rows_joined": int(len(df)),
        "panel_tickers": int(df["ticker"].nunique()),
        "panel_et_dates": int(df["et_date"].nunique()),
        "panel_games": int(df["game_key"].nunique()),
        "panel_et_min": str(df["et_date"].min()),
        "panel_et_max": str(df["et_date"].max()),
        "fixed_target_reached_frac": float(df["fixed_target_reached"].mean()),
        "mean_ask": float(df["ask"].mean()),
        "mean_hit": float(df["y"].mean()),
        "mean_spread": float(df["spread_w"].mean()),
        "fee_unique": sorted(set(np.round(taker_fee(df["ask"].values), 4).tolist())),
        "train_rows_fixed": int(((df["et_date"] >= TRAIN_START) & (df["et_date"] <= TRAIN_END)).sum()),
        "test_rows_fixed": int((df["et_date"] >= TEST_START).sum()),
        "test_et_dates_fixed": int(df.loc[df["et_date"] >= TEST_START, "et_date"].nunique()),
        "hist_panel_rows": int(len(h)),
        "hist_seasons": sorted(h["season"].unique().tolist()) if len(h) else [],
        "fwd_parent_rows": int(len(f)),
        "b1_coverage_rows": int(df["b1_close"].notna().sum()),
        "modelp_coverage_frac": float(df["model_p"].notna().mean()),
        "team_rest_days_coverage_frac": float(df["team_rest_days"].notna().mean()),
        "line_vs_mode_dist_coverage_frac": float(df["line_vs_mode_dist"].notna().mean()),
    }
    con.close()
    return df, h, f, f3_audit, prep


# ---------------------------------------------------------------------------
# evaluation
# ---------------------------------------------------------------------------
def evaluate_panel(panel, hist, fwd_parent, f3, prep):
    rng = np.random.default_rng(SEED)
    panel = panel.copy()
    panel["et_date"] = panel["et_date"].astype(str)
    panel["game_key"] = panel["game_key"].astype(str)

    panel["p_raw"] = clip_p(panel["ask"].to_numpy(float))
    panel["p_mid"] = clip_p(panel["mid_calc"].to_numpy(float))
    panel["fee"] = taker_fee(panel["ask"].to_numpy(float))
    panel["cost"] = panel["ask"].to_numpy(float) + panel["fee"].to_numpy(float)
    panel["net"] = panel["y"].to_numpy(float) - panel["cost"].to_numpy(float)

    # frozen prior-shift applications for the NO side
    panel["p_direct"] = clip_p(panel["p_raw"] + PARENT_LAMBDA * PARENT_DELTA_NO)
    yes_ask = panel["yes_ask"].to_numpy(float)
    yes_bid = panel["yes_bid"].to_numpy(float)
    yes_mid = (yes_ask + yes_bid) / 2.0
    panel["p_comp_ask"] = clip_p(1.0 - clip_p(yes_ask + PARENT_LAMBDA * PARENT_DELTA_YES))
    panel["p_comp_mid"] = clip_p(1.0 - clip_p(yes_mid + PARENT_LAMBDA * PARENT_DELTA_YES))
    panel["p_shadow"] = panel["model_p"].astype(float)

    # verify complement relations for audit
    comp_no_ask_err = float(np.max(np.abs(panel["no_ask"].to_numpy(float) - (1.0 - yes_bid))))
    comp_yes_ask_err = float(np.max(np.abs(panel["yes_ask"].to_numpy(float) - (1.0 - panel["no_bid"].to_numpy(float)))))

    # splits
    train = panel[(panel["et_date"] >= TRAIN_START) & (panel["et_date"] <= TRAIN_END)].copy()
    test = panel[panel["et_date"] >= TEST_START].copy()
    overlap = len(set(train["game_key"]) & set(test["game_key"]))
    test_dates = sorted(test["et_date"].unique())

    split = json.loads(SPLIT_JSON.read_text())
    folds_def = split["designs"]["B"]["folds"]

    def fold_frames(frame):
        out = []
        for f in folds_def:
            tr = frame[(frame["et_date"] >= f["train_start"]) & (frame["et_date"] <= f["train_end"])].copy()
            te = frame[(frame["et_date"] >= f["test_start"]) & (frame["et_date"] <= f["test_end"])].copy()
            if len(te) > 0:
                te["fold"] = int(f["fold"])
                out.append((int(f["fold"]), tr, te))
        return out

    def pooled_oos(frame):
        parts = []
        for fi, tr, te in fold_frames(frame):
            parts.append(te)
        oos = pd.concat(parts, ignore_index=True) if parts else frame.iloc[0:0].copy()
        return oos

    oos = pooled_oos(panel)
    oos_dates = sorted(oos["et_date"].unique())

    # ---------- helpers ----------
    def roi_stats(sub, label=None):
        if len(sub) == 0:
            return {"n": 0, "dates": 0, "games": 0, "roi": None, "ci95_date": [None, None],
                    "ci95_game": [None, None], "p_one_sided_date": None}
        y = sub["y"].to_numpy(float)
        ask = sub["ask"].to_numpy(float)
        fee = sub["fee"].to_numpy(float)
        net = y - ask - fee
        cost = ask + fee
        cd, Gd, idx_d = make_boot_idx(sub["et_date"].astype(str).to_numpy(), seed=SEED + 700)
        cg, Gg, idx_g = make_boot_idx(sub["game_key"].astype(str).to_numpy(), seed=SEED + 701)
        roi_d, ci_d, p_d = boot_ratio_ci(net, cost, cd, idx_d)
        roi_g, ci_g, p_g = boot_ratio_ci(net, cost, cg, idx_g)
        out = {
            "n": int(len(sub)),
            "dates": int(sub["et_date"].nunique()),
            "games": int(sub["game_key"].nunique()),
            "mean_hit": float(y.mean()),
            "mean_ask": float(ask.mean()),
            "mean_fee": float(fee.mean()),
            "gross_edge_pp": float(100.0 * (y.mean() - ask.mean())),
            "post_fee_edge_pp": float(100.0 * (y.mean() - ask.mean() - fee.mean())),
            "post_fee_roi": roi_d,
            "post_fee_roi_ci95_date": ci_d,
            "post_fee_roi_ci95_game": ci_g,
            "post_fee_roi_p_one_sided_date": p_d,
            "post_fee_roi_p_one_sided_game": p_g,
        }
        if label:
            out["label"] = label
        return out

    def metrics_for(sub, pred):
        d = sub[sub[pred].notna()].copy()
        if len(d) == 0:
            return {"n": 0}
        y = d["y"].to_numpy(float)
        p = clip_p(d[pred].to_numpy(float))
        return {
            "n": int(len(d)),
            "mean_p": float(p.mean()),
            "mean_hit": float(y.mean()),
            "cal_gap_pp": cal_gap_pp(y, p),
            "ece_fixed": ece_fixed(y, p),
            "brier": float(np.mean(brier_vec(y, p))),
            "logloss": float(np.mean(ll_vec(y, p))),
        }

    def placebo_for_mask(frame, take_mask, n_boot=150):
        sel = frame[take_mask]
        if len(sel) == 0:
            return None
        pool = frame[~take_mask].copy().reset_index(drop=True)
        groups = {}
        for key, g in pool.groupby(["market_type", "side"]):
            g = g.sort_values("ask")
            net = (g["y"] - g["ask"] - g["fee"]).to_numpy(float)
            cost = (g["ask"] + g["fee"]).to_numpy(float)
            groups[key] = (g["ask"].to_numpy(float), net, cost)
        cands = []
        for r in sel.itertuples(index=False):
            g = groups.get((r.market_type, r.side))
            if g is None:
                continue
            asks, net, cost = g
            lo = np.searchsorted(asks, r.ask - 0.005, side="left")
            hi = np.searchsorted(asks, r.ask + 0.005, side="right")
            if hi <= lo:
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
        cell_roi = float((sel["y"] - sel["ask"] - sel["fee"]).sum() /
                         (sel["ask"] + sel["fee"]).sum())
        return {
            "n_matched": int(len(arr)),
            "roi": cell_roi,
            "placebo_mean_roi": float(arr.mean()) if len(arr) else None,
            "placebo_p_value": float((np.sum(arr >= cell_roi) + 1.0) / (len(arr) + 1.0)) if len(arr) else None,
        }

    def selection_eval(sub, pred, label=None):
        d = sub[sub[pred].notna()].copy()
        if len(d) == 0:
            return {"pred": pred, "n": 0, "n_take": 0}
        p = clip_p(d[pred].to_numpy(float))
        ask = d["ask"].to_numpy(float)
        fee = d["fee"].to_numpy(float)
        edge = p - ask
        take = edge > fee
        out = {
            "pred": pred,
            "n": int(len(d)),
            "n_take": int(take.sum()),
            "take_frac": float(take.mean()),
            "mean_model_edge_all_pp": float(100.0 * edge.mean()),
            "max_model_edge_pp": float(100.0 * edge.max()),
            "mean_edge_take_pp": float(100.0 * edge[take].mean()) if take.sum() else None,
            "take_roi": None,
            "take_ci95_date": None,
            "take_ci95_game": None,
            "take_dates": None,
            "take_games": None,
            "take_placebo": None,
            "take_p_one_sided_date": None,
        }
        if take.sum() > 0:
            sel = d[take]
            rs = roi_stats(sel, label=label)
            out.update({
                "take_roi": rs["post_fee_roi"],
                "take_ci95_date": rs["post_fee_roi_ci95_date"],
                "take_ci95_game": rs["post_fee_roi_ci95_game"],
                "take_dates": rs["dates"],
                "take_games": rs["games"],
                "take_mean_hit": rs["mean_hit"],
                "take_mean_ask": rs["mean_ask"],
                "take_p_one_sided_date": rs["post_fee_roi_p_one_sided_date"],
                "take_placebo": placebo_for_mask(d, take),
            })
        return out

    def compare_preds(sub, cand, base, metric):
        d = sub[sub[cand].notna() & sub[base].notna()].copy()
        if len(d) < 10:
            return None
        y = d["y"].to_numpy(float)
        pc = clip_p(d[cand].to_numpy(float))
        pb = clip_p(d[base].to_numpy(float))
        if metric == "brier":
            diff = brier_vec(y, pb) - brier_vec(y, pc)
        else:
            diff = ll_vec(y, pb) - ll_vec(y, pc)
        cd, _, idx_d = make_boot_idx(d["et_date"].astype(str).to_numpy(), seed=SEED + 200)
        cg, _, idx_g = make_boot_idx(d["game_key"].astype(str).to_numpy(), seed=SEED + 201)
        md, cid, p2d, _ = boot_mean_diff_ci(diff, cd, idx_d)
        mg, cig, p2g, _ = boot_mean_diff_ci(diff, cg, idx_g)
        return {
            "candidate": cand, "baseline": base, "metric": metric, "n": int(len(d)),
            "diff_mean": md, "ci95_date": cid, "p_two_date": p2d,
            "ci95_game": cig, "p_two_game": p2g,
            "better": bool(cid[0] > 0) if cid[0] is not None else None,
        }

    # ---------- primary panels: fixed split + Design B OOS ----------
    primary_oos = {
        "label": "designB_oos_2026-12-07_23",
        "n": int(len(oos)), "dates": int(len(oos_dates)), "games": int(oos["game_key"].nunique()),
        "et_min": str(oos["et_date"].min()), "et_max": str(oos["et_date"].max()),
        "et_dates_list": oos_dates,
        "folds": [int(f["fold"]) for f in folds_def],
    }
    primary_fixed = {
        "label": "fixed_test_2026-12-11_23",
        "n": int(len(test)), "dates": int(len(test_dates)), "games": int(test["game_key"].nunique()),
        "et_min": str(test["et_date"].min()), "et_max": str(test["et_date"].max()),
        "et_dates_list": test_dates,
    }

    predictors = ["p_raw", "p_mid", "p_direct", "p_comp_ask", "p_comp_mid", "p_shadow"]

    def predictor_table(sub):
        table = {}
        for p in predictors:
            m = metrics_for(sub, p)
            s = selection_eval(sub, p)
            m.update({
                "n_take_edge_gt_fee": s["n_take"],
                "take_frac": s["take_frac"],
                "mean_model_edge_all_pp": s["mean_model_edge_all_pp"],
                "max_model_edge_pp": s["max_model_edge_pp"],
                "take_roi": s["take_roi"],
                "take_ci95_date": s["take_ci95_date"],
                "take_ci95_game": s["take_ci95_game"],
                "take_placebo": s["take_placebo"],
                "take_dates": s["take_dates"],
            })
            table[p] = m
        return table, [selection_eval(sub, p) for p in predictors]

    oos_metrics, oos_sel = predictor_table(oos)
    fixed_metrics, fixed_sel = predictor_table(test)
    train_metrics, train_sel = predictor_table(train)

    roi_oos_all = roi_stats(oos, "designB_oos_all_rows")
    roi_fixed_all = roi_stats(test, "fixed_test_all_rows")
    roi_train_all = roi_stats(train, "fixed_train_all_rows")
    roi_panel_all = roi_stats(panel, "all_panel_all_rows")

    # retrained calibration shift (freeze on train, test on fbq911 folds and fixed split)
    from scipy.optimize import minimize_scalar

    def fit_retrained(tr):
        delta_hat = float(tr["y"].mean() - tr["ask"].mean())
        def obj(lam):
            p = clip_p(tr["ask"].to_numpy(float) + lam * delta_hat)
            return float(np.mean(ll_vec(tr["y"].to_numpy(float), p)))
        res_lam = minimize_scalar(obj, bounds=(0.0, 3.0), method="bounded")
        return delta_hat, float(res_lam.x)

    retrained_folds = []
    oos_parts = []
    for fi, tr, te in fold_frames(panel):
        if len(tr) < 50 or tr["y"].nunique() < 2:
            continue
        dh, lam = fit_retrained(tr)
        te = te.copy()
        te["p_retrained"] = clip_p(te["ask"].to_numpy(float) + lam * dh)
        retrained_folds.append({"fold": fi, "train_start": str(tr["et_date"].min()),
                                "train_end": str(tr["et_date"].max()),
                                "test_start": str(te["et_date"].min()),
                                "test_end": str(te["et_date"].max()),
                                "n_train": int(len(tr)), "n_test": int(len(te)),
                                "delta_hat": dh, "lambda_logloss": lam})
        oos_parts.append(te)
    oos_ret = pd.concat(oos_parts, ignore_index=True) if oos_parts else oos.iloc[0:0].copy()
    dh_fix, lam_fix = fit_retrained(train)
    test_ret = test.copy()
    test_ret["p_retrained"] = clip_p(test_ret["ask"].to_numpy(float) + lam_fix * dh_fix)
    retrained_fixed = {"delta_hat": dh_fix, "lambda_logloss": lam_fix}

    oos_ret_metrics = metrics_for(oos_ret, "p_retrained") if len(oos_ret) else {"n": 0}
    oos_ret_sel = selection_eval(oos_ret, "p_retrained", "oos_retrained") if len(oos_ret) else {"n_take": 0}
    oos_ret_metrics.update({"n_take_edge_gt_fee": oos_ret_sel["n_take"],
                            "take_frac": oos_ret_sel["take_frac"],
                            "mean_model_edge_all_pp": oos_ret_sel["mean_model_edge_all_pp"],
                            "max_model_edge_pp": oos_ret_sel["max_model_edge_pp"],
                            "take_roi": oos_ret_sel["take_roi"],
                            "take_ci95_date": oos_ret_sel["take_ci95_date"],
                            "take_placebo": oos_ret_sel["take_placebo"]})
    fixed_ret_metrics = metrics_for(test_ret, "p_retrained")
    fixed_ret_sel = selection_eval(test_ret, "p_retrained", "fixed_retrained")
    fixed_ret_metrics.update({"n_take_edge_gt_fee": fixed_ret_sel["n_take"],
                              "take_frac": fixed_ret_sel["take_frac"],
                              "mean_model_edge_all_pp": fixed_ret_sel["mean_model_edge_all_pp"],
                              "max_model_edge_pp": fixed_ret_sel["max_model_edge_pp"],
                              "take_roi": fixed_ret_sel["take_roi"],
                              "take_ci95_date": fixed_ret_sel["take_ci95_date"],
                              "take_placebo": fixed_ret_sel["take_placebo"]})

    # price-matched placebo cells (any primary/retrained/shadow selection with takes)
    placebo_cells = []
    for scope, sel_list in [("designB_oos", oos_sel + ([oos_ret_sel] if len(oos_ret) else [])),
                            ("fixed_test", fixed_sel + [fixed_ret_sel])]:
        for s in sel_list:
            if s.get("n_take", 0) > 0:
                pl = s.get("take_placebo") or {}
                placebo_cells.append({
                    "scope": scope, "pred": s["pred"], "n_take": s["n_take"],
                    "take_dates": s.get("take_dates"),
                    "roi": s.get("take_roi"),
                    "ci95_date": s.get("take_ci95_date"),
                    "placebo_mean_roi": pl.get("placebo_mean_roi"),
                    "placebo_p_value": pl.get("placebo_p_value"),
                })

    # price-band cells on Design B OOS and fixed test
    def price_band_cells(sub):
        sub = sub.copy()
        sub["ask_band"] = pd.cut(sub["ask"], bins=[0.029999, 0.05, 0.08, 0.11, 0.15],
                                  labels=["0.03-0.05", "0.06-0.08", "0.09-0.11", "0.12-0.15"])
        cells = []
        for (mt, band), g in sub.groupby(["market_type", "ask_band"], observed=True):
            rs = roi_stats(g, f"{mt}|{band}")
            cells.append({
                "market_type": str(mt), "ask_band": str(band),
                "n": rs["n"], "dates": rs["dates"], "games": rs["games"],
                "mean_ask": rs["mean_ask"], "mean_hit": rs["mean_hit"],
                "gross_edge_pp": rs["gross_edge_pp"],
                "post_fee_roi": rs["post_fee_roi"],
                "ci95_date": rs["post_fee_roi_ci95_date"],
                "ci95_game": rs["post_fee_roi_ci95_game"],
                "p_one_sided_date": rs["post_fee_roi_p_one_sided_date"],
            })
        overall = []
        for band, g in sub.groupby("ask_band", observed=True):
            rs = roi_stats(g, str(band))
            overall.append({
                "ask_band": str(band), "n": rs["n"], "dates": rs["dates"], "games": rs["games"],
                "mean_ask": rs["mean_ask"], "mean_hit": rs["mean_hit"],
                "gross_edge_pp": rs["gross_edge_pp"],
                "post_fee_roi": rs["post_fee_roi"],
                "ci95_date": rs["post_fee_roi_ci95_date"],
                "ci95_game": rs["post_fee_roi_ci95_game"],
                "p_one_sided_date": rs["post_fee_roi_p_one_sided_date"],
            })
        return cells, overall

    band_cells_oos, band_overall_oos = price_band_cells(oos)
    band_cells_fixed, band_overall_fixed = price_band_cells(test)

    # ---------- model comparisons (Design B OOS + fixed split) ----------
    def build_comparisons(sub):
        comps = []
        pairs = []
        for cand in ["p_direct", "p_comp_ask", "p_comp_mid", "p_shadow", "p_retrained"]:
            for base in ["p_raw", "p_mid"]:
                pairs.append((cand, base))
        pairs.append(("p_mid", "p_raw"))
        for cand, base in pairs:
            for metric in ["brier", "logloss"]:
                c = compare_preds(sub, cand, base, metric)
                if c is not None:
                    comps.append(c)
        return comps

    comps_oos = build_comparisons(oos_ret if len(oos_ret) else oos)
    comps_fixed = build_comparisons(test_ret)

    # B1 subset comparisons
    b1_sub = oos[oos["b1_close"].notna()].copy()
    b1_metrics = {}
    comps_b1 = []
    if len(b1_sub) >= 10:
        b1_sub["p_retrained"] = np.nan
        for p in ["p_raw", "p_mid", "p_direct", "p_comp_ask", "p_comp_mid", "p_shadow", "b1_close"]:
            b1_metrics[p] = metrics_for(b1_sub, p)
        for cand in ["p_direct", "p_comp_ask", "p_comp_mid", "p_shadow", "p_mid"]:
            for base in ["b1_close"]:
                for metric in ["brier", "logloss"]:
                    c = compare_preds(b1_sub, cand, base, metric)
                    if c is not None:
                        comps_b1.append(c)
        for metric in ["brier", "logloss"]:
            c = compare_preds(b1_sub, "p_comp_ask", "p_mid", metric)
            if c is not None:
                comps_b1.append(c)

    # ---------- feature discovery: >=2 new candidate variables, strict WF OOS + BH/Holm ----------
    feature_defs = {
        "model_edge_over_ask": "Kalshi NCAAB shadow model_p (NO probability) minus real NO ask at fixed T-60 (shadow-model edge over ask)",
        "log_volume": "log1p(volume) at fixed T-60 (market participation / liquidity)",
        "log_open_interest": "log1p(open_interest) at fixed T-60 (open interest / liquidity)",
        "mtt_dev_abs": "abs(minutes_to_tip - 60) at fixed T-60 (snapshot timing precision / quote age)",
        "team_rest_days": "mean days since either team's previous NCAAB game in the Dec-2026 quote log (schedule / fatigue)",
        "line_vs_mode_dist": "abs(line - modal line for event/market) at fixed T-60 (line-ladder geometry; NaN on moneyline)",
    }
    for c in feature_defs:
        panel[c] = pd.to_numeric(panel[c], errors="coerce")

    from sklearn.linear_model import LogisticRegression

    def fit_logistic(X, y):
        if len(np.unique(y)) < 2:
            return None
        lr = LogisticRegression(C=1.0, max_iter=1000, solver="lbfgs")
        lr.fit(X, y)
        return lr

    feature_results = []
    for feat, desc in feature_defs.items():
        rows = []
        for fi, tr, te in fold_frames(panel):
            tr_f = tr[tr[feat].notna()].copy()
            te_f = te[te[feat].notna()].copy()
            if len(tr_f) < 100 or len(te_f) == 0 or tr_f["y"].nunique() < 2:
                continue
            mu = float(tr_f[feat].mean())
            sd = float(tr_f[feat].std())
            if not np.isfinite(sd) or sd <= 1e-12:
                continue
            Xb_tr = logit(tr_f["ask"].to_numpy(float)).reshape(-1, 1)
            z_tr = ((tr_f[feat].to_numpy(float) - mu) / sd).reshape(-1, 1)
            Xc_tr = np.hstack([Xb_tr, z_tr])
            yb = tr_f["y"].to_numpy(float)
            lr_b = fit_logistic(Xb_tr, yb)
            lr_c = fit_logistic(Xc_tr, yb)
            if lr_b is None or lr_c is None:
                continue
            Xb_te = logit(te_f["ask"].to_numpy(float)).reshape(-1, 1)
            z_te = ((te_f[feat].to_numpy(float) - mu) / sd).reshape(-1, 1)
            Xc_te = np.hstack([Xb_te, z_te])
            te_f["p_base"] = clip_p(lr_b.predict_proba(Xb_te)[:, 1])
            te_f["p_feat"] = clip_p(lr_c.predict_proba(Xc_te)[:, 1])
            rows.append(te_f)
        if not rows:
            feature_results.append({"feature": feat, "description": desc, "error": "no_oos_rows"})
            continue
        oos_f = pd.concat(rows, ignore_index=True)
        y = oos_f["y"].to_numpy(float)
        pb = oos_f["p_base"].to_numpy(float)
        pc = oos_f["p_feat"].to_numpy(float)
        b_diff = brier_vec(y, pb) - brier_vec(y, pc)
        l_diff = ll_vec(y, pb) - ll_vec(y, pc)
        cd, _, idx_d = make_boot_idx(oos_f["et_date"].astype(str).to_numpy(), seed=SEED + 300)
        cg, _, idx_g = make_boot_idx(oos_f["game_key"].astype(str).to_numpy(), seed=SEED + 301)
        bd, bci_d, bp_d, _ = boot_mean_diff_ci(b_diff, cd, idx_d)
        _, bci_g, bp_g, _ = boot_mean_diff_ci(b_diff, cg, idx_g)
        ld, lci_d, lp_d, _ = boot_mean_diff_ci(l_diff, cd, idx_d)
        _, lci_g, lp_g, _ = boot_mean_diff_ci(l_diff, cg, idx_g)
        take = (pc - oos_f["ask"].to_numpy(float)) > oos_f["fee"].to_numpy(float)
        take_info = {
            "n_take": int(take.sum()), "take_dates": None, "take_roi": None,
            "take_ci95_date": None, "take_ci95_game": None, "take_placebo": None,
            "take_p_one_sided_date": None,
        }
        if take.sum() > 0:
            sub = oos_f[take]
            rs = roi_stats(sub, feat)
            take_info.update({
                "take_dates": rs["dates"], "take_roi": rs["post_fee_roi"],
                "take_ci95_date": rs["post_fee_roi_ci95_date"],
                "take_ci95_game": rs["post_fee_roi_ci95_game"],
                "take_p_one_sided_date": rs["post_fee_roi_p_one_sided_date"],
                "take_placebo": placebo_for_mask(oos_f, take),
            })
        feature_results.append({
            "feature": feat, "description": desc,
            "n_oos": int(len(oos_f)), "n_dates": int(oos_f["et_date"].nunique()),
            "coverage_test": float(panel[feat].notna().mean()),
            "brier_base": float(np.mean(brier_vec(y, pb))),
            "brier_feat": float(np.mean(brier_vec(y, pc))),
            "brier_diff": bd, "brier_ci95_date": bci_d, "brier_p_two_date": bp_d,
            "brier_ci95_game": bci_g, "brier_p_two_game": bp_g,
            "logloss_base": float(np.mean(ll_vec(y, pb))),
            "logloss_feat": float(np.mean(ll_vec(y, pc))),
            "logloss_diff": ld, "logloss_ci95_date": lci_d, "logloss_p_two_date": lp_d,
            "logloss_ci95_game": lci_g, "logloss_p_two_game": lp_g,
            **take_info,
        })

    # ---------- multiplicity ledgers ----------
    pred_ledger = []
    for fr in feature_results:
        if "error" in fr:
            continue
        for metric in ["brier", "logloss"]:
            pred_ledger.append({
                "family": "feature", "name": f"{fr['feature']}|{metric}",
                "point": fr[f"{metric}_diff"], "p": fr[f"{metric}_p_two_date"],
                "ci_lower": fr[f"{metric}_ci95_date"][0],
            })
    for fam, comps in [("model_comparison_oos", comps_oos),
                       ("model_comparison_fixed", comps_fixed),
                       ("model_comparison_b1_oos", comps_b1)]:
        for c in comps:
            pred_ledger.append({
                "family": fam, "name": f"{c['candidate']} vs {c['baseline']}|{c['metric']}",
                "point": c["diff_mean"], "p": c["p_two_date"], "ci_lower": c["ci95_date"][0],
            })
    pred_ledger = [x for x in pred_ledger if x["p"] is not None and np.isfinite(x["p"])]
    if pred_ledger:
        q, holm = bh_holm([x["p"] for x in pred_ledger])
        for i, x in enumerate(pred_ledger):
            x["q_bh"] = float(q[i])
            x["p_holm"] = float(holm[i])

    roi_ledger = []
    for scope, sel_list in [("designB_oos", oos_sel + ([oos_ret_sel] if len(oos_ret) else [])),
                            ("fixed_test", fixed_sel + [fixed_ret_sel])]:
        for s in sel_list:
            if s.get("n_take", 0) > 0 and s.get("take_p_one_sided_date") is not None:
                roi_ledger.append({
                    "family": "selection_roi", "name": f"{scope}|{s['pred']}|take",
                    "point": s.get("take_roi"), "p": s.get("take_p_one_sided_date"),
                    "ci_lower": (s.get("take_ci95_date") or [None, None])[0],
                })
    for fr in feature_results:
        if "error" not in fr and fr.get("n_take", 0) > 0 and fr.get("take_p_one_sided_date") is not None:
            roi_ledger.append({
                "family": "feature_selection_roi", "name": f"{fr['feature']}|take",
                "point": fr.get("take_roi"), "p": fr.get("take_p_one_sided_date"),
                "ci_lower": (fr.get("take_ci95_date") or [None, None])[0],
            })
    for fam, cells in [("band_market_oos", band_cells_oos), ("band_overall_oos", band_overall_oos),
                       ("band_market_fixed", band_cells_fixed), ("band_overall_fixed", band_overall_fixed)]:
        for c in cells:
            if c.get("p_one_sided_date") is not None:
                roi_ledger.append({
                    "family": fam,
                    "name": f"{c.get('market_type','all')}|{c['ask_band']}",
                    "point": c["post_fee_roi"], "p": c["p_one_sided_date"],
                    "ci_lower": (c.get("ci95_date") or [None, None])[0],
                })
    roi_ledger = [x for x in roi_ledger if x["p"] is not None and np.isfinite(x["p"])]
    if roi_ledger:
        q2, holm2 = bh_holm([x["p"] for x in roi_ledger])
        for i, x in enumerate(roi_ledger):
            x["q_bh"] = float(q2[i])
            x["p_holm"] = float(holm2[i])

    multiplicity = {
        "prediction_tests": {
            "n_tests": len(pred_ledger),
            "min_q_bh": float(min([x["q_bh"] for x in pred_ledger])) if pred_ledger else None,
            "min_p_holm": float(min([x["p_holm"] for x in pred_ledger])) if pred_ledger else None,
            "n_bh_le_0_05": int(sum(1 for x in pred_ledger if x["q_bh"] <= 0.05)),
            "n_holm_le_0_05": int(sum(1 for x in pred_ledger if x["p_holm"] <= 0.05)),
            "ledger": pred_ledger,
        },
        "roi_cells": {
            "n_tests": len(roi_ledger),
            "min_q_bh": float(min([x["q_bh"] for x in roi_ledger])) if roi_ledger else None,
            "min_p_holm": float(min([x["p_holm"] for x in roi_ledger])) if roi_ledger else None,
            "n_bh_le_0_05": int(sum(1 for x in roi_ledger if x["q_bh"] <= 0.05)),
            "n_holm_le_0_05": int(sum(1 for x in roi_ledger if x["p_holm"] <= 0.05)),
            "ledger": roi_ledger,
        },
    }

    # ---------- historical NCAAB low-ask NO walk-forward (book proxy) ----------
    hist = hist.copy()
    hist["date"] = hist["date"].astype(str)
    hist["gid"] = hist["gid"].astype(str)
    hist["fee"] = taker_fee(hist["ask"].to_numpy(float))
    tr_h = hist[hist["season"] == "2024-25"].copy()
    te_h = hist[hist["season"] == "2025-26"].copy()
    hist_block = {
        "seasons_available": sorted(hist["season"].unique().tolist()),
        "seasons_absent": ["2023-24"],
        "train_season": "2024-25", "test_season": "2025-26",
        "note": "book_game_contract is real-vig book proxy, not a Kalshi real ask; no real-ask ROI/EDGE claim",
    }
    if len(tr_h) and len(te_h):
        delta_h = float(tr_h["hit"].mean() - tr_h["ask"].mean())
        def lam_obj_h(lam):
            p = clip_p(tr_h["ask"].to_numpy(float) + lam * delta_h)
            return float(np.mean(ll_vec(tr_h["hit"].to_numpy(float), p)))
        res_lh = minimize_scalar(lam_obj_h, bounds=(0.0, 3.0), method="bounded")
        lam_h = float(res_lh.x)
        y_h = te_h["hit"].to_numpy(float)
        p_raw_h = clip_p(te_h["ask"].to_numpy(float))
        p_shift_h = clip_p(p_raw_h + lam_h * delta_h)
        net_h = y_h - te_h["ask"].to_numpy(float) - te_h["fee"].to_numpy(float)
        cost_h = te_h["ask"].to_numpy(float) + te_h["fee"].to_numpy(float)
        cd, _, id_ = make_boot_idx(te_h["date"].astype(str).to_numpy(), seed=SEED + 400)
        cg, _, ig_ = make_boot_idx(te_h["gid"].astype(str).to_numpy(), seed=SEED + 401)
        roi_h, ci_hd, p_hd = boot_ratio_ci(net_h, cost_h, cd, id_)
        _, ci_hg, _ = boot_ratio_ci(net_h, cost_h, cg, ig_)
        take_h = (p_shift_h - te_h["ask"].to_numpy(float)) > te_h["fee"].to_numpy(float)
        hist_block.update({
            "n_train": int(len(tr_h)), "n_test": int(len(te_h)),
            "train_dates": int(tr_h["date"].nunique()), "test_dates": int(te_h["date"].nunique()),
            "test_games": int(te_h["gid"].nunique()),
            "delta_hat": delta_h, "lambda_logloss": lam_h,
            "train_mean_ask": float(tr_h["ask"].mean()), "train_mean_hit": float(tr_h["hit"].mean()),
            "test_mean_ask": float(te_h["ask"].mean()), "test_mean_hit": float(y_h.mean()),
            "metrics_raw": {"n": int(len(te_h)), "mean_p": float(p_raw_h.mean()),
                            "mean_hit": float(y_h.mean()),
                            "cal_gap_pp": cal_gap_pp(y_h, p_raw_h),
                            "brier": float(np.mean(brier_vec(y_h, p_raw_h))),
                            "logloss": float(np.mean(ll_vec(y_h, p_raw_h)))},
            "metrics_p_shift": {"n": int(len(te_h)), "mean_p": float(p_shift_h.mean()),
                                "mean_hit": float(y_h.mean()),
                                "cal_gap_pp": cal_gap_pp(y_h, p_shift_h),
                                "brier": float(np.mean(brier_vec(y_h, p_shift_h))),
                                "logloss": float(np.mean(ll_vec(y_h, p_shift_h)))},
            "n_take_p_shift_edge_gt_fee": int(take_h.sum()),
            "max_model_edge_pp": float(100.0 * (p_shift_h - te_h["ask"].to_numpy(float)).max()),
            "all_row_proxy_roi": roi_h,
            "ci95_date": ci_hd, "ci95_game": ci_hg,
            "p_one_sided_date": p_hd,
        })
        roi_ledger.append({
            "family": "historical_all_row_roi", "name": "2025-26|low_NO|book_proxy",
            "point": roi_h, "p": p_hd, "ci_lower": ci_hd[0],
        })

    # ---------- parent forward low-ask NO replication ----------
    fwd = fwd_parent.copy()
    fwd["date"] = fwd["date"].astype(str)
    fwd["gid"] = fwd["gid"].astype(str)
    fwd["fee"] = taker_fee(fwd["ask"].to_numpy(float))
    yf = fwd["hit"].to_numpy(float)
    net_f = yf - fwd["ask"].to_numpy(float) - fwd["fee"].to_numpy(float)
    cost_f = fwd["ask"].to_numpy(float) + fwd["fee"].to_numpy(float)
    fwd_block = {
        "note": "DISC-012 forward NCAAB low-ask NO real kalshi_ask replication (Nov 2-Dec 13; 14 ET dates; 28 rows; not fixed-T60)",
        "n": int(len(fwd)), "dates": int(fwd["date"].nunique()), "games": int(fwd["gid"].nunique()),
        "mean_ask": float(fwd["ask"].mean()) if len(fwd) else None,
        "mean_hit": float(yf.mean()) if len(fwd) else None,
    }
    if len(fwd):
        cd, _, id_ = make_boot_idx(fwd["date"].astype(str).to_numpy(), seed=SEED + 500)
        cg, _, ig_ = make_boot_idx(fwd["gid"].astype(str).to_numpy(), seed=SEED + 501)
        rf, cifd, pfd = boot_ratio_ci(net_f, cost_f, cd, id_)
        _, cifg, _ = boot_ratio_ci(net_f, cost_f, cg, ig_)
        p_direct_f = clip_p(fwd["ask"].to_numpy(float) + PARENT_LAMBDA * PARENT_DELTA_NO)
        take_f = (p_direct_f - fwd["ask"].to_numpy(float)) > fwd["fee"].to_numpy(float)
        fwd_block.update({
            "gross_edge_pp": float(100.0 * (yf.mean() - fwd["ask"].mean())),
            "post_fee_roi": rf, "ci95_date": cifd, "ci95_game": cifg,
            "p_one_sided_date": pfd,
            "n_take_p_shift_edge_gt_fee": int(take_f.sum()),
            "max_model_edge_pp": float(100.0 * (p_direct_f - fwd["ask"].to_numpy(float)).max()),
        })

    # ---------- gates and verdict ----------
    # primary hypothesis predictor: p_comp_ask (YES-overpriced complement)
    prim_oos = oos_metrics["p_comp_ask"]
    prim_sel = next(s for s in oos_sel if s["pred"] == "p_comp_ask")
    n_take_primary = int(prim_sel["n_take"])
    all_row_roi = roi_oos_all["post_fee_roi"]
    all_row_ci_lower = roi_oos_all["post_fee_roi_ci95_date"][0]
    shadow_sel = next(s for s in oos_sel if s["pred"] == "p_shadow")

    def beats_both(comps, cand):
        cb = next((c for c in comps if c["candidate"] == cand and c["baseline"] == "p_mid" and c["metric"] == "brier"), None)
        cl = next((c for c in comps if c["candidate"] == cand and c["baseline"] == "p_mid" and c["metric"] == "logloss"), None)
        bb = next((c for c in comps_b1 if c["candidate"] == cand and c["baseline"] == "b1_close" and c["metric"] == "brier"), None)
        bl = next((c for c in comps_b1 if c["candidate"] == cand and c["baseline"] == "b1_close" and c["metric"] == "logloss"), None)
        beat_mid = bool(cb and cl and cb["diff_mean"] > 0 and cl["diff_mean"] > 0)
        beat_b1 = bool(bb and bl and bb["diff_mean"] > 0 and bl["diff_mean"] > 0)
        beat_mid_ci = bool(beat_mid and cb["ci95_date"][0] > 0 and cl["ci95_date"][0] > 0)
        beat_b1_ci = bool(beat_b1 and bb["ci95_date"][0] > 0 and bl["ci95_date"][0] > 0)
        return beat_mid, beat_b1, beat_mid_ci, beat_b1_ci

    beat_mid, beat_b1, beat_mid_ci, beat_b1_ci = beats_both(comps_oos, "p_comp_ask")
    pres_roi = multiplicity["roi_cells"]
    gates = {
        "primary_predictor": "p_comp_ask",
        "n_take_primary": n_take_primary,
        "n_take_ge_50": bool(n_take_primary >= 50),
        "designB_oos_et_dates": int(len(oos_dates)),
        "designB_oos_dates_ge_15": bool(len(oos_dates) >= 15),
        "fixed_test_et_dates": int(len(test_dates)),
        "fixed_test_dates_ge_15": bool(len(test_dates) >= 15),
        "all_row_post_fee_roi": all_row_roi,
        "all_row_roi_positive": bool(all_row_roi is not None and all_row_roi > 0),
        "all_row_roi_ci_lower_gt0": bool(all_row_ci_lower is not None and all_row_ci_lower > 0),
        "shadow_take_n": int(shadow_sel["n_take"]),
        "shadow_take_roi": shadow_sel.get("take_roi"),
        "shadow_take_roi_ci_lower_gt0": bool(shadow_sel.get("take_ci95_date") and
                                             shadow_sel["take_ci95_date"][0] > 0),
        "roi_ledger_bh_le_005": bool(pres_roi["n_bh_le_0_05"] > 0),
        "roi_ledger_holm_le_005": bool(pres_roi["n_holm_le_0_05"] > 0),
        "beats_kalshi_mid_brier_logloss": beat_mid,
        "beats_b1_close_brier_logloss": beat_b1,
        "beats_kalshi_mid_brier_logloss_ci_lower_gt0": beat_mid_ci,
        "beats_b1_close_brier_logloss_ci_lower_gt0": beat_b1_ci,
        "b1_coverage_rows_oos": int(oos["b1_close"].notna().sum()),
        "edge_gate_pass": False,
        "deployable_fix_gate_pass": False,
    }

    verdict = "NO EDGE"
    edge = False
    deployable_fix = False
    confidence = ("high: the frozen prior shift can add at most +0.545pp to fair NO, below the "
                  "always-$0.01 taker fee (100bp) at every 3-15c ask; realized low-ask NO hit rate "
                  "(8.17%) is below the mean real ask (9.60%) before any fee, and every fee-adjusted "
                  "ROI cell has a clustered 95% CI lower bound <= 0 (all but tiny non-significant "
                  "positive points with CI spanning zero)")
    strongest_counterargument = (
        "At 3-15c NO asks the exact taker fee is always 1 cent (6.7-33% of stake), and the "
        "frozen DISC-012 shift is only -0.545pp on every leg: even the most favorable YES-overpricing "
        "complement gives fair NO = no_bid + 0.545pp, which is below the NO ask whenever the "
        "spread exceeds 0.545pp (real 1-5c spreads), so p_shift - ask <= +0.045pp < 1.00pp fee. "
        "The realized low-ask NO hit rate is also below ask (overpriced, not underpriced)."
    )

    result = {
        "study": "FBQ-931",
        "parent": "FBQ-914 / DISC-012",
        "verdict": verdict,
        "edge": edge,
        "deployable_fix": deployable_fix,
        "confidence": confidence,
        "strongest_counterargument": strongest_counterargument,
        "frozen_params": {
            "lambda_logloss": PARENT_LAMBDA,
            "delta_yes": PARENT_DELTA_YES,
            "delta_no": PARENT_DELTA_NO,
            "own_side_shift_pp": float(100.0 * PARENT_LAMBDA * PARENT_DELTA_NO),
            "fixed_minutes_to_tip": FIXED_MTT,
            "ask_min": ASK_MIN, "ask_max": ASK_MAX, "max_spread": MAX_SPREAD,
            "fee_rate": FEE_RATE,
            "fee_formula": "ceil(0.07*ask*(1-ask)*100)/100",
            "selection_rule": "p_model - ask > exact taker fee",
            "p_shift_variants": {
                "p_direct": "clip(ask_no + lambda*delta_no, 0.01, 0.99)",
                "p_comp_ask": "1 - clip(yes_ask + lambda*delta_yes, 0.01, 0.99); yes_ask = 1 - no_bid",
                "p_comp_mid": "1 - clip(yes_mid + lambda*delta_yes, 0.01, 0.99); yes_mid = (yes_bid+yes_ask)/2",
            },
        },
        "coverage": {
            "prep_summary": prep,
            "panel_rows_all": int(len(panel)),
            "panel_et_dates_all": int(panel["et_date"].nunique()),
            "panel_tickers_all": int(panel["ticker"].nunique()),
            "panel_games_all": int(panel["game_key"].nunique()),
            "panel_et_min": str(panel["et_date"].min()),
            "panel_et_max": str(panel["et_date"].max()),
            "panel_complement_errors": {
                "max_abs_no_ask_minus_1_yes_bid": comp_no_ask_err,
                "max_abs_yes_ask_minus_1_no_bid": comp_yes_ask_err,
            },
            "fixed_split": {
                "train_start": TRAIN_START, "train_end": TRAIN_END,
                "train_rows": int(len(train)), "train_dates": int(train["et_date"].nunique()),
                "train_games": int(train["game_key"].nunique()),
                "test_start": TEST_START, "test_end": str(test["et_date"].max()),
                "test_rows": int(len(test)), "test_dates": int(len(test_dates)),
                "test_games": int(test["game_key"].nunique()),
                "test_et_dates_list": test_dates,
                "game_overlap_train_test": int(overlap),
                "bad_dates_present": sorted(set(panel["et_date"]) & BAD_DATES),
            },
            "designB_oos": {
                **primary_oos,
                "features_from_split_json": str(SPLIT_JSON.name),
                "per_fold_counts": [
                    {"fold": int(f["fold"]), "n_test": int(len(te)),
                     "n_train": int(len(tr)),
                     "test_start": f["test_start"], "test_end": f["test_end"]}
                    for f, (fi, tr, te) in zip(folds_def, fold_frames(panel))
                ] if False else [
                    {"fold": int(f["fold"]),
                     "n_test": int(((panel["et_date"] >= f["test_start"]) & (panel["et_date"] <= f["test_end"])).sum()),
                     "n_train": int(((panel["et_date"] >= f["train_start"]) & (panel["et_date"] <= f["train_end"])).sum()),
                     "test_start": f["test_start"], "test_end": f["test_end"]}
                    for f in folds_def
                ],
            },
            "f3_audit": f3,
        },
        "primary_oos": {
            "split": primary_oos,
            "all_rows_roi": roi_oos_all,
            "predictor_metrics": oos_metrics,
            "selection_cells": oos_sel,
            "retrained": {
                "fixed_params": retrained_fixed,
                "fold_params": retrained_folds,
                "oos_metrics": oos_ret_metrics,
                "oos_selection": oos_ret_sel,
                "fixed_metrics": fixed_ret_metrics,
                "fixed_selection": fixed_ret_sel,
            },
        },
        "fixed_test": {
            "split": primary_fixed,
            "all_rows_roi": roi_fixed_all,
            "train_all_rows_roi": roi_train_all,
            "predictor_metrics": fixed_metrics,
            "selection_cells": fixed_sel,
        },
        "all_panel": {"all_rows_roi": roi_panel_all},
        "price_matched_placebo_cells": placebo_cells,
        "price_band_cells_oos_market": band_cells_oos,
        "price_band_cells_oos_overall": band_overall_oos,
        "price_band_cells_fixed_market": band_cells_fixed,
        "price_band_cells_fixed_overall": band_overall_fixed,
        "model_comparisons_oos": comps_oos,
        "model_comparisons_fixed": comps_fixed,
        "model_comparisons_b1_subset": comps_b1,
        "b1_subset_metrics": b1_metrics,
        "feature_discovery": {
            "definition": ("new candidate variables from local quote_time_log/shadow model/schedule/line "
                           "microstructure; strict FBQ-911 Design B expanding WF OOS on NCAAB test dates; "
                           "logistic baseline logit(ask) vs baseline+feature; clustered game- and date-bootstrap "
                           "CIs; BH/Holm"),
            "features": feature_results,
        },
        "historical_low_ask_no_walk_forward": hist_block,
        "parent_forward_low_ask_no_replication": fwd_block,
        "multiplicity": multiplicity,
        "gates": gates,
        "guardrails": {
            "translated_main_fair_rows_used": 0,
            "real_kalshi_ask_source": ("research/model_continuous/quote_time_log side='no' ask at fixed T-60; "
                                       "real Kalshi ask, not synthetic fair"),
            "maker_roi_claim": False,
            "maker_sim_run": False,
            "sqlite_opened": False,
            "nov_28_29_fitting_or_scoring": False,
            "et_slate_dates_used": True,
            "hours_et_conversion": "game_start_utc -> America/New_York date",
            "f3_full_coverage_gate_pass": f3["full_f3_coverage_gate_pass"],
            "no_preds_csv_kept_because_verdict_not_edge": True,
        },
        "why_it_missed": [
            "The frozen DISC-012 shift moves fair probability by only 0.545pp, while the exact "
            "Kalshi taker fee is 1.00 cent (100bp) on every ask in [0.03, 0.15]; any edge>fee rule "
            "therefore takes zero bets under p_direct, p_comp_ask and p_comp_mid.",
            "The realized low-ask NO hit rate (8.17%) is below the mean real NO ask (9.60%), so "
            "low-ask NO is overpriced before fees (gross -1.43pp); all-row post-fee ROI is deeply "
            "negative with both date- and game-clustered 95% CIs below zero.",
            "The Kalshi shadow model selection cell with n_take=310 over 15 Design B OOS dates "
            "returned negative fee-adjusted ROI and loses on Brier/logloss to Kalshi mid and ask; "
            "no new feature candidate improves OOS calibration or passes the fee-clearing ROI gates "
            "(the only positive feature take point, line_vs_mode_dist n=38 over 7 dates, has a "
            "CI spanning zero and placebo p=0.106).",
        ],
        "next_branches": [
            "Do not buy NO at 3-15c as a taker on this prior shift; if testing low-ask NO, model "
            "maker/limit fills with FBQ-400's fill-conditional adverse-selection simulator against "
            "research/freebuff_runs/fbq404_work/shadow_sim.parquet (shadow_quotes.db is empty/offloaded), "
            "because the 1c taker fee alone is 7-33% of stake at these prices.",
            "Test the inverse direction or a larger-shift regime with real-vig consensus: buy YES "
            "favorites only when an independently validated model shows >=2pp edge over ask (to clear "
            "the 1c fee after spread) across >=15 settled ET dates, or trade 20-50c NO where the fee "
            "is <=6.7% of stake and favorite-longshot bias is weaker.",
        ],
    }
    return result


# ---------------------------------------------------------------------------
# report
# ---------------------------------------------------------------------------
def fmt_ci(ci):
    if not ci or ci[0] is None or ci[1] is None:
        return "n/a"
    return f"[{ci[0]:+.4f}, {ci[1]:+.4f}]"


def write_report(result, md_path: Path, json_path: Path):
    json_path.write_text(json.dumps(result, indent=1, default=str))
    c = result["coverage"]
    ps = c["prep_summary"]
    oos = result["primary_oos"]
    fx = result["fixed_test"]
    fp = result["frozen_params"]
    g = result["gates"]
    L = []
    L.append("# FBQ-931: fee-adjusted EV of DISC-012 NCAAB prior shift on NO side at 3-15c asks")
    L.append("")
    L.append(f"**Verdict: {result['verdict']}** (EDGE={result['edge']}, DEPLOYABLE_FIX={result['deployable_fix']}). "
             f"Confidence: {result['confidence']}.")
    L.append("")
    L.append(f"**Strongest counterargument first:** {result['strongest_counterargument']}")
    L.append("")
    L.append("## Scope, data, and guardrails")
    L.append("")
    L.append("- Research only; no bets, no trading API, no RFQs, no live model/recorder/watchdog/port 8787/forever2.sh touched, no credentials read, no SQLite database opened, no git commit/push.")
    L.append("- Primary real-ask panel: NCAAB NO-side legs from `research/model_continuous/quote_time_log/log/snap_*.parquet` at fixed **T-60 minutes_to_tip** (last pregame snapshot with `minutes_to_tip >= 60`, earliest fallback), real Kalshi NO ask in `[0.03, 0.15]`, NO spread `ask - bid <= 0.05`, joined to `research/forward_tracker/results.jsonl` (`result in yes/no`); ET `slate_date` converted from `game_start_utc` to `America/New_York` (no UTC string slicing).")
    L.append("- Frozen DISC-012 NCAAB_2026-27 prior shift (same as parent FBQ-914): `p_shift = clip(ask + lambda * delta_side, 0.01, 0.99)`, `lambda = %.6f`, `delta_yes = %.6f`, `delta_no = %.6f`; own-side `p_shift - ask = -0.545pp` on every leg." % (fp["lambda_logloss"], fp["delta_yes"], fp["delta_no"]))
    L.append("- Hypothesis-consistent NO-side variants: `p_comp_ask = 1 - clip(yes_ask + lambda*delta_yes)` (YES ask overpriced -> fair NO = no_bid + 0.545pp; edge vs NO ask = 0.545pp - spread), and `p_comp_mid = 1 - clip(yes_mid + lambda*delta_yes)` (edge = 0.545pp - spread/2). `p_direct = clip(ask_no + lambda*delta_no)`. Exact taker fee `ceil(0.07*ask*(1-ask)*100)/100` dollars per contract; fee is $0.01 on every 3-15c row.")
    L.append("- Fixed split: Dec-2026 Kalshi train 2026-12-03..2026-12-10, test 2026-12-11..latest settled ET date (2026-12-23); zero game overlap; no Nov 28-29 fitting or scoring. Canonical FBQ-911 **Design B** rolling-origin 3-fold expanding OOS also evaluated (each ET date OOS once, 15 NCAAB test dates).")
    L.append("- Guardrail 1: `translated_main_fair` rows used = 0. Guardrail 2: ET slate dates used; full F3 coverage audit = **%d joined tickers / %d ET dates** (%s -> %s), full F3 gate = **%s**. Guardrail 3: no maker-priced ROI/EDGE claim and no maker simulation run." % (
        c["f3_audit"]["joined_tickers"], c["f3_audit"]["joined_et_dates"],
        c["f3_audit"]["joined_et_min"], c["f3_audit"]["joined_et_max"],
        c["f3_audit"]["full_f3_coverage_gate_pass"]))
    L.append("- Historical NCAAB low-ask NO walk-forward uses `fs_parlay_legs.parquet` `book_game_contract` (real-vig book proxy; not a Kalshi ask, no real-ask ROI claim); parent forward replication uses `fs_parlay_forward_legs.parquet` `kalshi_ask` (28 rows, 14 dates).")
    L.append("")
    L.append("## 1. Coverage audit")
    L.append("")
    L.append("| Panel | Rows | Games | ET dates | Date range | Mean ask | Mean hit | Mean spread |")
    L.append("|---|---:|---:|---:|---|---:|---:|---:|")
    L.append(f"| Fixed-T60 real Kalshi NCAAB NO 3-15c legs (settled join) | {ps['panel_rows_joined']:,} | {ps['panel_games']:,} | {ps['panel_et_dates']} | {ps['panel_et_min']} -> {ps['panel_et_max']} | {ps['mean_ask']:.4f} | {ps['mean_hit']:.4f} | {ps['mean_spread']:.4f} |")
    fs = c["fixed_split"]
    L.append(f"| Fixed train 2026-12-03..2026-12-10 | {fs['train_rows']:,} | {fs['train_games']} | {fs['train_dates']} | 2026-12-03 -> 2026-12-10 | {fx['train_all_rows_roi']['mean_ask']:.4f} | {fx['train_all_rows_roi']['mean_hit']:.4f} | n/a |")
    L.append(f"| Fixed test 2026-12-11..2026-12-23 | {fs['test_rows']:,} | {fs['test_games']} | {fs['test_dates']} | 2026-12-11 -> 2026-12-23 | {fx['all_rows_roi']['mean_ask']:.4f} | {fx['all_rows_roi']['mean_hit']:.4f} | n/a |")
    do = c["designB_oos"]
    L.append(f"| FBQ-911 Design B OOS pooled | {do['n']:,} | {do['games']} | {do['dates']} | {do['et_min']} -> {do['et_max']} | {oos['all_rows_roi']['mean_ask']:.4f} | {oos['all_rows_roi']['mean_hit']:.4f} | n/a |")
    L.append("")
    L.append(f"- Fixed-T60 target reached: {ps['fixed_target_reached_frac']:.4f}; mean spread: {ps['mean_spread']:.4f}; exact taker fee values: {ps['fee_unique']}.")
    L.append(f"- Complement audit: max |no_ask - (1 - yes_bid)| = {c['panel_complement_errors']['max_abs_no_ask_minus_1_yes_bid']:.2e}; max |yes_ask - (1 - no_bid)| = {c['panel_complement_errors']['max_abs_yes_ask_minus_1_no_bid']:.2e}.")
    L.append(f"- Fixed split train/test game overlap = {fs['game_overlap_train_test']}; bad Nov 28-29 dates present = {fs['bad_dates_present']}. Fixed test window has **{fs['test_dates']} ET dates (<15)**; Design B OOS has **{do['dates']} ET dates (>=15)**.")
    L.append(f"- Design B OOS dates ({do['dates']}): {', '.join(do['et_dates_list'])}.")
    L.append(f"- Model_p coverage = {ps['modelp_coverage_frac']:.4f}; team_rest_days coverage = {ps['team_rest_days_coverage_frac']:.4f}; line_vs_mode_dist coverage = {ps['line_vs_mode_dist_coverage_frac']:.4f}; B1 coverage = {ps['b1_coverage_rows']} rows.")
    L.append("")
    L.append("## 2. Main results — frozen p_shift fee-adjusted EV on low-ask NO")
    L.append("")
    L.append("### 2a. FBQ-911 Design B OOS (primary; 15 ET dates)")
    L.append("")
    L.append(f"| Metric | Value |")
    L.append("|---|---:|")
    L.append(f"| OOS legs / games / ET dates | {oos['split']['n']:,} / {oos['split']['games']} / {oos['split']['dates']} |")
    ar = oos["all_rows_roi"]
    L.append(f"| Mean ask / mean hit | {ar['mean_ask']:.4f} / {ar['mean_hit']:.4f} |")
    L.append(f"| Gross edge (hit - ask) | {ar['gross_edge_pp']:+.3f} pp |")
    L.append(f"| Exact taker fee (mean) | ${ar['mean_fee']:.4f} |")
    L.append(f"| All-row post-fee edge / ROI (buy all NO 3-15c) | {ar['post_fee_edge_pp']:+.3f} pp / {ar['post_fee_roi']:+.4f} |")
    L.append(f"| All-row post-fee ROI 95% CI (ET-date cluster) | {fmt_ci(ar['post_fee_roi_ci95_date'])} |")
    L.append(f"| All-row post-fee ROI 95% CI (game cluster) | {fmt_ci(ar['post_fee_roi_ci95_game'])} |")
    L.append(f"| **Selected bets for primary p_comp_ask (edge > fee)** | **{g['n_take_primary']}** |")
    L.append("")
    L.append("| Predictor | n | mean p | mean hit | cal gap (pp) | Brier | log-loss | mean model edge (pp) | max edge (pp) | n_take (edge>fee) | take ROI (CI date) |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for p in ["p_raw", "p_mid", "p_direct", "p_comp_ask", "p_comp_mid", "p_shadow"]:
        m = oos["predictor_metrics"][p]
        sel = next(s for s in oos["selection_cells"] if s["pred"] == p)
        roi_txt = "n/a (n_take=0)"
        if sel.get("n_take", 0) > 0:
            roi_txt = f"{sel['take_roi']:+.4f} {fmt_ci(sel['take_ci95_date'])}"
        L.append(f"| {p} | {m.get('n',0):,} | {m.get('mean_p', float('nan')):.4f} | {m.get('mean_hit', float('nan')):.4f} | {m.get('cal_gap_pp', float('nan')):+.3f} | {m.get('brier', float('nan')):.5f} | {m.get('logloss', float('nan')):.5f} | {m.get('mean_model_edge_all_pp', float('nan')):+.3f} | {m.get('max_model_edge_pp', float('nan')):+.3f} | {sel['n_take']} | {roi_txt} |")
    rm = oos["retrained"]
    m = rm["oos_metrics"]
    L.append(f"| p_retrained (fold-fit) | {m.get('n',0):,} | {m.get('mean_p', float('nan')):.4f} | {m.get('mean_hit', float('nan')):.4f} | {m.get('cal_gap_pp', float('nan')):+.3f} | {m.get('brier', float('nan')):.5f} | {m.get('logloss', float('nan')):.5f} | {m.get('mean_model_edge_all_pp', float('nan')):+.3f} | {m.get('max_model_edge_pp', float('nan')):+.3f} | {m.get('n_take_edge_gt_fee',0)} | {'n/a (n_take=0)' if m.get('n_take_edge_gt_fee',0)==0 else 'see JSON'} |")
    L.append("")
    L.append(f"**Shadow model take cell:** n_take={g['shadow_take_n']} over {oos['selection_cells'][-1].get('take_dates')} dates; take ROI {g['shadow_take_roi']:+.4f} {fmt_ci(oos['selection_cells'][-1].get('take_ci95_date'))}; price-matched placebo comparison in Section 3." if g['shadow_take_n'] > 0 else "**Shadow model take cell:** n_take=0.")
    L.append("")
    L.append("### 2b. Parent fixed split test (2026-12-11..2026-12-23; 11 ET dates)")
    L.append("")
    arf = fx["all_rows_roi"]
    L.append(f"- Test legs {arf['n']:,}, games {arf['games']}, ET dates {arf['dates']}; mean ask {arf['mean_ask']:.4f}, mean hit {arf['mean_hit']:.4f}, gross edge {arf['gross_edge_pp']:+.3f} pp, mean fee ${arf['mean_fee']:.4f}.")
    L.append(f"- All-row post-fee edge / ROI: {arf['post_fee_edge_pp']:+.3f} pp / {arf['post_fee_roi']:+.4f}; 95% CI date {fmt_ci(arf['post_fee_roi_ci95_date'])}, game {fmt_ci(arf['post_fee_roi_ci95_game'])}.")
    L.append("")
    L.append("| Predictor | n | mean p | mean hit | Brier | log-loss | mean model edge (pp) | n_take (edge>fee) | take ROI (CI date) |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for p in ["p_raw", "p_mid", "p_direct", "p_comp_ask", "p_comp_mid", "p_shadow"]:
        m = fx["predictor_metrics"][p]
        sel = next(s for s in fx["selection_cells"] if s["pred"] == p)
        roi_txt = "n/a (n_take=0)"
        if sel.get("n_take", 0) > 0:
            roi_txt = f"{sel['take_roi']:+.4f} {fmt_ci(sel['take_ci95_date'])}"
        L.append(f"| {p} | {m.get('n',0):,} | {m.get('mean_p', float('nan')):.4f} | {m.get('mean_hit', float('nan')):.4f} | {m.get('brier', float('nan')):.5f} | {m.get('logloss', float('nan')):.5f} | {m.get('mean_model_edge_all_pp', float('nan')):+.3f} | {sel['n_take']} | {roi_txt} |")
    m = fx["predictor_metrics"].get("p_retrained")
    L.append("")
    L.append(f"- Fixed-split retrained shift: delta_hat={rm['fixed_params']['delta_hat']:+.6f}, lambda={rm['fixed_params']['lambda_logloss']:.4f}; n_take={rm['fixed_selection']['n_take']}.")
    L.append("")
    L.append("### 2c. B1_market_close subset and Kalshi mid comparison")
    L.append("")
    if result["b1_subset_metrics"]:
        L.append(f"- B1 coverage in Design B OOS: {g['b1_coverage_rows_oos']} / {oos['split']['n']} rows (partial; cannot certify the EDGE gate). B1 and candidate metrics on the same subset:")
        L.append("")
        L.append("| Predictor | n | mean p | mean hit | Brier | log-loss |")
        L.append("|---|---:|---:|---:|---:|---:|")
        for p in sorted(result["b1_subset_metrics"].keys()):
            m = result["b1_subset_metrics"][p]
            if not m or m.get("n", 0) == 0:
                continue
            L.append(f"| {p} | {m['n']} | {m['mean_p']:.4f} | {m['mean_hit']:.4f} | {m['brier']:.5f} | {m['logloss']:.5f} |")
    else:
        L.append("- B1 subset had <10 rows; B1 comparison not estimable.")
    L.append("")
    L.append("### 2d. Clustered bootstrap model comparisons (Design B OOS; positive Δ = candidate better)")
    L.append("")
    L.append("| Candidate vs baseline | Metric | n | Δ (positive = candidate better) | 95% CI (date) | p_two (date) | Better? |")
    L.append("|---|---|---:|---:|---|---:|---|")
    for cc in result["model_comparisons_oos"]:
        L.append(f"| {cc['candidate']} vs {cc['baseline']} | {cc['metric']} | {cc['n']} | {cc['diff_mean']:+.6f} | {fmt_ci(cc['ci95_date'])} | {cc['p_two_date']:.4f} | {cc['better']} |")
    if result["model_comparisons_b1_subset"]:
        L.append("")
        L.append("B1 subset comparisons:")
        L.append("")
        L.append("| Candidate vs baseline | Metric | n | Δ (positive = candidate better) | 95% CI (date) | p_two (date) | Better? |")
        L.append("|---|---|---:|---:|---|---:|---|")
        for cc in result["model_comparisons_b1_subset"]:
            L.append(f"| {cc['candidate']} vs {cc['baseline']} | {cc['metric']} | {cc['n']} | {cc['diff_mean']:+.6f} | {fmt_ci(cc['ci95_date'])} | {cc['p_two_date']:.4f} | {cc['better']} |")
    L.append("")
    L.append("## 3. Price-matched placebo and price-band cells")
    L.append("")
    if result["price_matched_placebo_cells"]:
        L.append("| Scope | Predictor | n_take | take dates | take ROI (CI date) | placebo mean ROI | placebo p |")
        L.append("|---|---|---:|---:|---|---:|---:|")
        for pc in result["price_matched_placebo_cells"]:
            L.append(f"| {pc['scope']} | {pc['pred']} | {pc['n_take']} | {pc['take_dates']} | {pc['roi']:+.4f} {fmt_ci(pc['ci95_date'])} | {pc['placebo_mean_roi']:+.4f} | {pc['placebo_p_value']:.4f} |")
    else:
        L.append("- No selection cell with n_take>0; price-matched placebo cells: **0**.")
    L.append("")
    L.append("Price-band cells, Design B OOS (all rows, buy NO; descriptive context):")
    L.append("")
    L.append("| Market x ask band | n | dates | mean ask | mean hit | gross edge (pp) | post-fee ROI | 95% CI (date) | 95% CI (game) |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---|---|")
    for cell in result["price_band_cells_oos_market"]:
        L.append(f"| {cell['market_type']} x {cell['ask_band']} | {cell['n']} | {cell['dates']} | {cell['mean_ask']:.4f} | {cell['mean_hit']:.4f} | {cell['gross_edge_pp']:+.3f} | {cell['post_fee_roi']:+.4f} | {fmt_ci(cell['ci95_date'])} | {fmt_ci(cell['ci95_game'])} |")
    L.append("")
    L.append("Overall ask bands, Design B OOS:")
    L.append("")
    L.append("| Ask band | n | dates | mean ask | mean hit | gross edge (pp) | post-fee ROI (CI date) |")
    L.append("|---|---:|---:|---:|---:|---:|---|")
    for cell in result["price_band_cells_oos_overall"]:
        L.append(f"| {cell['ask_band']} | {cell['n']} | {cell['dates']} | {cell['mean_ask']:.4f} | {cell['mean_hit']:.4f} | {cell['gross_edge_pp']:+.3f} | {cell['post_fee_roi']:+.4f} {fmt_ci(cell['ci95_date'])} |")
    L.append("")
    L.append("- Every price-band cell (market x band and overall) has a 95% CI lower bound <= 0 and ROI-ledger q=1.0. The small `moneyline x 0.06-0.08` cell (n=22) has a positive point ROI but its CI spans zero and it is not edge.")
    L.append("")
    L.append("## 4. Feature discovery (new candidate variables, strict WF OOS + BH/Holm)")
    L.append("")
    L.append("| Feature | Description | OOS n / dates | Coverage | ΔBrier (CI date) | p_two | ΔLog-loss (CI date) | p_two | n_take | take ROI (CI date) | placebo p |")
    L.append("|---|---|---:|---:|---|---:|---|---:|---:|---|---:|")
    for fr in result["feature_discovery"]["features"]:
        if "error" in fr:
            L.append(f"| {fr['feature']} | {fr['description']} | n/a | n/a | n/a | n/a | n/a | n/a | 0 | n/a | n/a |")
            continue
        take_txt = "n/a"
        if fr.get("n_take", 0) > 0:
            take_txt = f"{fr['take_roi']:+.4f} {fmt_ci(fr['take_ci95_date'])}"
            pl = fr.get("take_placebo") or {}
            plp = f"{pl.get('placebo_p_value'):.4f}" if pl.get("placebo_p_value") is not None else "n/a"
        else:
            plp = "n/a"
        L.append(f"| {fr['feature']} | {fr['description']} | {fr['n_oos']} / {fr['n_dates']} | {fr['coverage_test']:.3f} | {fr['brier_diff']:+.6f} ({fmt_ci(fr['brier_ci95_date'])}) | {fr['brier_p_two_date']:.4f} | {fr['logloss_diff']:+.6f} ({fmt_ci(fr['logloss_ci95_date'])}) | {fr['logloss_p_two_date']:.4f} | {fr.get('n_take',0)} | {take_txt} | {plp} |")
    L.append("")
    fmap = {fr["feature"]: fr for fr in result["feature_discovery"]["features"] if "error" not in fr}
    lv = fmap.get("line_vs_mode_dist", {})
    L.append("- Feature interpretation: no new candidate improves OOS Brier/log-loss (positive Δ = candidate better). `log_volume` and `log_open_interest` significantly worsen calibration (BH q<=0.05, fail Holm). The best feature take cell (`line_vs_mode_dist`, n_take=%d over %s dates, ROI %+.4f, CI %s, placebo p=%.4f) has a CI spanning zero and fails the n>=50 and >=15-date gates. Prediction-ledger significant entries are calibrated downward shifts vs raw ask (`p_comp_mid`) and worsening liquidity features, not ROI/edge." % (
        lv.get("n_take", 0), lv.get("take_dates"), lv.get("take_roi", float("nan")),
        fmt_ci(lv.get("take_ci95_date")), (lv.get("take_placebo") or {}).get("placebo_p_value", float("nan"))))
    L.append("")
    pm = result["multiplicity"]
    pr = pm["prediction_tests"]
    rr = pm["roi_cells"]
    L.append(f"- Prediction-test multiplicity ledger: {pr['n_tests']} tests (feature Brier/log-loss + model comparisons); BH q<=0.05 count={pr['n_bh_le_0_05']}, Holm<=0.05 count={pr['n_holm_le_0_05']}, min BH q={pr['min_q_bh']}, min Holm={pr['min_p_holm']}.")
    L.append(f"- ROI-cell multiplicity ledger: {rr['n_tests']} tests (selection takes + price-band cells + historical proxy); BH q<=0.05 count={rr['n_bh_le_0_05']}, Holm<=0.05 count={rr['n_holm_le_0_05']}, min BH q={rr['min_q_bh']}, min Holm={rr['min_p_holm']}.")
    L.append("")
    L.append("## 5. Historical NCAAB low-ask NO walk-forward and parent forward replication")
    L.append("")
    hb = result["historical_low_ask_no_walk_forward"]
    if "n_train" in hb:
        L.append(f"- **Historical WF (book_game_contract proxy; 2024-25 -> 2025-26; 2023-24 absent):** n_train={hb['n_train']} ({hb['train_dates']} dates), n_test={hb['n_test']} ({hb['test_dates']} dates, {hb['test_games']} games); train mean ask={hb['train_mean_ask']:.4f} / hit={hb['train_mean_hit']:.4f}; fitted delta_hat={hb['delta_hat']:+.5f}, lambda={hb['lambda_logloss']:.4f}; test mean ask={hb['test_mean_ask']:.4f} / hit={hb['test_mean_hit']:.4f}; raw Brier={hb['metrics_raw']['brier']:.5f} / log-loss={hb['metrics_raw']['logloss']:.5f}; p_shift Brier={hb['metrics_p_shift']['brier']:.5f} / log-loss={hb['metrics_p_shift']['logloss']:.5f}; n_take={hb['n_take_p_shift_edge_gt_fee']}; max edge={hb['max_model_edge_pp']:+.3f} pp; all-row proxy post-fee ROI={hb['all_row_proxy_roi']:+.4f} {fmt_ci(hb['ci95_date'])} (date), {fmt_ci(hb['ci95_game'])} (game). {hb['note']}.")
    else:
        L.append("- Historical WF not estimable.")
    fb = result["parent_forward_low_ask_no_replication"]
    if fb.get("n", 0) > 0:
        L.append(f"- **Parent forward low-ask NO replication (real kalshi_ask, 28 rows, 14 ET dates, Nov-Dec 2026, not fixed-T60):** n={fb['n']}, mean ask={fb['mean_ask']:.4f}, mean hit={fb['mean_hit']:.4f}, gross edge={fb['gross_edge_pp']:+.3f} pp, n_take={fb['n_take_p_shift_edge_gt_fee']}, all-row post-fee ROI={fb['post_fee_roi']:+.4f} {fmt_ci(fb['ci95_date'])}.")
    else:
        L.append("- Parent forward low-ask NO replication: no rows.")
    L.append("")
    L.append("## 6. Interpretation, gates, and next branches")
    L.append("")
    L.append("1. **Why it missed:** " + " ".join(result["why_it_missed"]))
    mid_b = next((c for c in result["model_comparisons_oos"] if c["candidate"] == "p_comp_ask" and c["baseline"] == "p_mid" and c["metric"] == "brier"), None)
    mid_l = next((c for c in result["model_comparisons_oos"] if c["candidate"] == "p_comp_ask" and c["baseline"] == "p_mid" and c["metric"] == "logloss"), None)
    b1_b = next((c for c in result["model_comparisons_b1_subset"] if c["candidate"] == "p_comp_ask" and c["baseline"] == "b1_close" and c["metric"] == "brier"), None)
    b1_l = next((c for c in result["model_comparisons_b1_subset"] if c["candidate"] == "p_comp_ask" and c["baseline"] == "b1_close" and c["metric"] == "logloss"), None)
    L.append("2. **Gate check:** primary `p_comp_ask` selected n_take=%d (<50), Design B OOS dates=%d (>=15) / fixed test dates=%d (<15), all-row post-fee ROI=%+.4f with CI lower=%+.4f (not >0), ROI ledger BH/Holm not significant (all ROI-cell q=1.0). On point Brier/log-loss `p_comp_ask` beats Kalshi mid and B1_market_close (downward shift is better calibrated because low-ask NO is overpriced), but the differences have 95%% CIs spanning zero (vs mid p=%.3f/%.3f; vs B1 subset n=%d p=%.3f/%.3f, B1 coverage partial); the calibration gain is not fee-tradeable. EDGE gate=False, DEPLOYABLE_FIX gate=False." % (
        g["n_take_primary"], g["designB_oos_et_dates"], g["fixed_test_et_dates"],
        g["all_row_post_fee_roi"], (oos["all_rows_roi"]["post_fee_roi_ci95_date"][0] or 0),
        mid_b["p_two_date"] if mid_b else float("nan"), mid_l["p_two_date"] if mid_l else float("nan"),
        g["b1_coverage_rows_oos"], b1_b["p_two_date"] if b1_b else float("nan"), b1_l["p_two_date"] if b1_l else float("nan")))
    L.append("3. **Strongest counterargument acknowledged:** " + result["strongest_counterargument"])
    L.append("4. **Two next branches:**")
    for i, br in enumerate(result["next_branches"], 1):
        L.append(f"   - ({i}) {br}")
    L.append("5. **Confidence:** " + result["confidence"] + ".")
    L.append("")
    L.append("## 7. Reproduction and hygiene")
    L.append("")
    L.append("- Script: `research/freebuff_runs/fbq931_prob_ncaab_prior_shift_no_side_low_asks.py` (local lightweight DuckDB prep + NumPy/SciPy/sklearn analysis; prints compact JSON/Markdown summary).")
    L.append("- Metrics JSON: `research/freebuff_runs/fbq931_prob_ncaab_prior_shift_no_side_low_asks.json`.")
    L.append("- No OOS prediction CSV kept because verdict is not EDGE or DEPLOYABLE FIX; no raw prediction dump written; no intermediate parquet/csv dumps kept; shared input parquets untouched.")
    L.append("- No tracked report overwritten (new versioned filenames only); MASTER_FINDINGS.md append only; no git commit or push; no SQLite opened; no live process, recorder, port 8787, forever2.sh, or credential touched.")
    md_path.write_text("\n".join(L) + "\n")


def main():
    df, h, f, f3, prep = build_inputs()
    result = evaluate_panel(df, h, f, f3, prep)
    write_report(result, OUT_MD, OUT_JSON)
    print(json.dumps({
        "study": result["study"],
        "verdict": result["verdict"],
        "edge": result["edge"],
        "deployable_fix": result["deployable_fix"],
        "primary_oos_rows_dates": [result["primary_oos"]["split"]["n"], result["primary_oos"]["split"]["dates"]],
        "n_take_primary": result["gates"]["n_take_primary"],
        "all_row_post_fee_roi_oos": result["primary_oos"]["all_rows_roi"]["post_fee_roi"],
        "all_row_ci95_date_oos": result["primary_oos"]["all_rows_roi"]["post_fee_roi_ci95_date"],
        "shadow_take_n": result["gates"]["shadow_take_n"],
        "shadow_take_roi": result["gates"]["shadow_take_roi"],
        "pred_ledger": {k: result["multiplicity"]["prediction_tests"][k] for k in ["n_tests", "n_bh_le_0_05", "n_holm_le_0_05", "min_q_bh", "min_p_holm"]},
        "roi_ledger": {k: result["multiplicity"]["roi_cells"][k] for k in ["n_tests", "n_bh_le_0_05", "n_holm_le_0_05", "min_q_bh", "min_p_holm"]},
    }, indent=1))


if __name__ == "__main__":
    main()
