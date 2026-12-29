#!/usr/bin/env python3
"""FBQ-670: Kalshi NBA Spread vs Total vs Moneyline Internal Arbitrage &
Cross-Market No-Vig Basis on Dec-2026 F3.

Research only.  Read-only inputs:
  - research/model_continuous/quote_time_log/log/*.parquet (real Kalshi bids/asks)
  - data/raw/nba_box/*.json (box scores; UTC timestamps converted to ET dates)
  - data/game_lines.db opened ONLY via URI "file:...?mode=ro" (DraftKings pregame
    sharp reference lines for NBA 2026-27; never written)
  - research/forward_tracker/results.jsonl (F3 coverage gate only)
  - research/freebuff_runs/fbq404_work/shadow_sim.parquet via maker_fill_simulator.py
  - research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv
    (historical NBA residual sigma only)

No DB writes, no live processes/APIs, no bets, no credential reads, no
translated_main_fair rows.  All outputs stay under research/freebuff_runs/.
"""
from __future__ import annotations

import datetime as dt
import glob
import json
import math
import os
import sqlite3
import sys
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import norm

ROOT = "/workspace/master-betting"
OUT_DIR = os.path.join(ROOT, "research/freebuff_runs")
WORK_DIR = os.path.join(OUT_DIR, "fbq670_work")
QUOTE_GLOB = os.path.join(ROOT, "research/model_continuous/quote_time_log/log/*.parquet")
BOX_GLOB = os.path.join(ROOT, "data/raw/nba_box/*.json")
GAME_LINES_DB = os.path.join(ROOT, "data/game_lines.db")
RESULTS_JL = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
SHADOW_SIM = os.path.join(ROOT, "research/freebuff_runs/fbq404_work/shadow_sim.parquet")
HIST_CSV = os.path.join(
    ROOT, "research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv"
)
sys.path.insert(0, OUT_DIR)
import maker_fill_simulator as mfs  # noqa: E402

ET = ZoneInfo("America/New_York")
MAIN_SERIES = ("KXNBAGAME", "KXNBASPREAD", "KXNBATOTAL")
SPREAD_MAX = 0.05
WINDOW_LO, WINDOW_HI = 5.0, 120.0  # T-120m to T-5m
B_BOOT = 2000
SEED = 670
TEAM_CODE_TO_BOX = {
    "GSW": "GS", "NOP": "NO", "NYK": "NY", "SAS": "SA", "UTA": "UTAH", "WAS": "WSH",
    "ATL": "ATL", "BKN": "BKN", "BOS": "BOS", "CHA": "CHA", "CHI": "CHI", "CLE": "CLE",
    "DAL": "DAL", "DEN": "DEN", "DET": "DET", "HOU": "HOU", "IND": "IND", "LAC": "LAC",
    "LAL": "LAL", "MEM": "MEM", "MIA": "MIA", "MIL": "MIL", "MIN": "MIN", "OKC": "OKC",
    "ORL": "ORL", "PHI": "PHI", "PHX": "PHX", "POR": "POR", "SAC": "SAC", "TOR": "TOR",
}


def log(msg):
    print(msg, flush=True)


def am2p(o):
    o = pd.to_numeric(o, errors="coerce")
    return np.where(o < 0, -o / (-o + 100.0), 100.0 / (o + 100.0))


def kalshi_taker_fee(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def kalshi_maker_fee(p):
    p = np.clip(np.asarray(p, float), 0.0, 1.0)
    return np.ceil(0.0175 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def cluster_boot_ratio(pnl, cost, clusters, B=B_BOOT, seed=SEED):
    """Game-clustered bootstrap for ratio sum(pnl)/sum(cost) and mean(pnl)."""
    pnl = np.asarray(pnl, float)
    cost = np.asarray(cost, float)
    cl = np.asarray(clusters, dtype=object)
    codes, uniq = pd.factorize(cl, sort=False)
    C = len(uniq)
    if C < 2 or len(pnl) == 0:
        return dict(n=int(len(pnl)), n_clusters=int(C), roi=None, roi_ci=[None, None],
                    p_roi_pos=None, mean_pnl=None, mean_pnl_ci=[None, None],
                    p_mean_pos=None)
    P = np.bincount(codes, weights=pnl, minlength=C)
    K = np.bincount(codes, weights=cost, minlength=C)
    N = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, C, size=(B, C))
    Pb = P[idx].sum(1)
    Kb = K[idx].sum(1)
    Nb = N[idx].sum(1)
    with np.errstate(divide="ignore", invalid="ignore"):
        roib = np.where(Kb > 0, Pb / Kb, np.nan)
        mb = np.where(Nb > 0, Pb / Nb, np.nan)
    roib = roib[np.isfinite(roib)]
    mb = mb[np.isfinite(mb)]
    res = dict(
        n=int(len(pnl)), n_clusters=int(C),
        roi=float(pnl.sum() / cost.sum()) if cost.sum() > 0 else None,
        roi_ci=[float(np.percentile(roib, 2.5)), float(np.percentile(roib, 97.5))] if len(roib) > 1 else [None, None],
        p_roi_pos=float((np.sum(roib <= 0.0) + 1.0) / (len(roib) + 1.0)) if len(roib) else None,
        mean_pnl=float(pnl.mean()),
        mean_pnl_ci=[float(np.percentile(mb, 2.5)), float(np.percentile(mb, 97.5))] if len(mb) > 1 else [None, None],
        p_mean_pos=float((np.sum(mb <= 0.0) + 1.0) / (len(mb) + 1.0)) if len(mb) else None,
    )
    return res


def load_box_and_results():
    """Load ESPN box scores (UTC->ET dates) + game_lines results fallback."""
    box = {}
    team_names = {}
    for f in glob.glob(BOX_GLOB):
        try:
            d = json.load(open(f))
            gid = str(d["id"])
            ts = dt.datetime.fromisoformat(d["date"].replace("Z", "+00:00"))
            et_date = ts.astimezone(ET).date().isoformat()
            teams = {}
            for p in d["players"]:
                ab = p["team"]["abbreviation"]
                nm = p["team"]["displayName"]
                tot = p["statistics"][0]["totals"]
                pts = float(tot[1]) if len(tot) > 1 and tot[1] not in ("", "-", None) else None
                teams[ab] = pts
                team_names[nm] = ab
            box[gid] = dict(et_date=et_date, teams=teams)
        except Exception:
            continue
    # Read-only game_lines.db: events/results map + scores fallback
    con = sqlite3.connect(f"file:{GAME_LINES_DB}?mode=ro", uri=True)
    ev = pd.read_sql_query(
        "SELECT event_key, source_event_id, game_date, home, away FROM game_events WHERE sport='NBA' AND season=2026",
        con,
    )
    res = pd.read_sql_query(
        "SELECT event_key, home_score, away_score FROM game_results", con
    )
    con.close()
    ev["source_event_id"] = ev.source_event_id.astype(str)
    res = res.set_index("event_key")
    ev["home_score"] = ev.event_key.map(res.home_score)
    ev["away_score"] = ev.event_key.map(res.away_score)
    gid_meta = {}
    for r in ev.itertuples(index=False):
        gid_meta[r.source_event_id] = dict(
            event_key=r.event_key, game_date=str(r.game_date),
            home_full=r.home, away_full=r.away,
            home_score=r.home_score, away_score=r.away_score,
        )
    # add fallback scores where box missing and map names to abbreviations
    for gid, m in list(gid_meta.items()):
        home_ab = team_names.get(m["home_full"])
        away_ab = team_names.get(m["away_full"])
        m["home_ab"] = home_ab
        m["away_ab"] = away_ab
        if gid not in box and home_ab and away_ab and pd.notna(m["home_score"]):
            box[gid] = dict(et_date=m["game_date"], teams={home_ab: float(m["home_score"]), away_ab: float(m["away_score"])})
        elif gid in box:
            # fill any missing team score from results
            if home_ab and away_ab and pd.notna(m["home_score"]):
                box[gid]["teams"].setdefault(home_ab, float(m["home_score"]))
                box[gid]["teams"].setdefault(away_ab, float(m["away_score"]))
    return box, gid_meta, team_names


def load_historical_sigmas():
    df = pd.read_csv(HIST_CSV)
    d = df.dropna(subset=["home_spread", "total", "home_score", "away_score"]).copy()
    d["res_m"] = (d.home_score - d.away_score) + d.home_spread
    d["res_t"] = (d.home_score + d.away_score) - d.total
    rm = np.sort((d.res_m - d.res_m.mean()).to_numpy(float))
    rt = np.sort((d.res_t - d.res_t.mean()).to_numpy(float))
    return float(d.res_m.std()), float(d.res_t.std()), int(len(d)), rm, rt


def ecdf_vals(sorted_r, x):
    n = len(sorted_r)
    x = np.asarray(x, float)
    # linear-interpolated empirical CDF on centered residuals
    grid = (np.arange(n) + 0.5) / n
    return np.interp(x, sorted_r, grid, left=0.0, right=1.0)


def load_kalshi():
    con = duckdb.connect()
    q = f"""
    SELECT series, ticker, side, snapshot_id, snapshot_ts_utc, game_id, game_key, event_ticker,
           line, bid, ask, yes_bid, yes_ask, no_bid, no_ask, minutes_to_tip,
           game_start_utc, yes_sub_title, kalshi_title
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True)
    WHERE series IN ('KXNBAGAME','KXNBASPREAD','KXNBATOTAL')
      AND pregame AND ask_valid AND bid>0 AND ask>0 AND ask<1
      AND (ask-bid)>=0 AND (ask-bid)<= {SPREAD_MAX}
      AND minutes_to_tip>0 AND game_start_utc IS NOT NULL
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["snapshot_ts"] = pd.to_datetime(df.snapshot_ts_utc, utc=True)
    df["game_start"] = pd.to_datetime(df.game_start_utc, utc=True)
    df["sd"] = df.game_start.dt.tz_convert("America/New_York").dt.date.astype(str)
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    for c in ["bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask", "minutes_to_tip", "yes_bid"]:
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["gid"] = df.game_id.astype(str)
    df = df.sort_values(["ticker", "side", "snapshot_ts", "snapshot_id"]).reset_index(drop=True)
    # future minimum ask over strictly later pregame snapshots (strict simulator rule)
    g = df.groupby(["ticker", "side"], sort=False)
    revmin = g["ask"].transform(lambda s: s.iloc[::-1].cummin().iloc[::-1])
    df["future_min_ask"] = g["ask"].transform(lambda s: s.shift(-1))
    # fix: revmin shifted -1 within group
    df["future_min_ask"] = g["ask"].transform(lambda s: s.iloc[::-1].cummin().iloc[::-1].shift(-1))
    # if last of group, revmin>=ask itself; set last -> NaN
    last_mask = ~g.cumcount(ascending=False).gt(0)
    df.loc[last_mask, "future_min_ask"] = np.nan
    return df


def add_outcomes(panel, box, gid_meta):
    # team code from ticker suffix
    code = panel["ticker"].str.extract(r"-([A-Za-z]+)\d*$")[0]
    panel["team_code"] = code
    panel["team_box"] = code.map(TEAM_CODE_TO_BOX)
    # home/away abbreviations per game
    home_ab = {gid: m.get("home_ab") for gid, m in gid_meta.items()}
    away_ab = {gid: m.get("away_ab") for gid, m in gid_meta.items()}
    pts_home = {}
    pts_away = {}
    ok_date = {}
    for gid, b in box.items():
        m = gid_meta.get(gid, {})
        hab, aab = m.get("home_ab"), m.get("away_ab")
        if hab is None or aab is None:
            # infer from box teams if two teams
            if len(b["teams"]) == 2:
                hab, aab = list(b["teams"].keys())
        pts_home[gid] = b["teams"].get(hab)
        pts_away[gid] = b["teams"].get(aab)
        ok_date[gid] = b.get("et_date")
    panel["pts_home"] = panel.gid.map(pts_home)
    panel["pts_away"] = panel.gid.map(pts_away)
    panel["home_ab"] = panel.gid.map(home_ab)
    panel["away_ab"] = panel.gid.map(away_ab)
    # outcome yes for the ticker (yes side)
    pts_team = np.where(panel.team_box == panel.home_ab, panel.pts_home,
                        np.where(panel.team_box == panel.away_ab, panel.pts_away, np.nan))
    pts_opp = np.where(panel.team_box == panel.home_ab, panel.pts_away,
                       np.where(panel.team_box == panel.away_ab, panel.pts_home, np.nan))
    panel["pts_team"] = pts_team
    panel["pts_opp"] = pts_opp
    yes = np.full(len(panel), np.nan)
    m_ml = panel.series == "KXNBAGAME"
    yes[m_ml] = (pts_team[m_ml] > pts_opp[m_ml]).astype(float)
    m_sp = panel.series == "KXNBASPREAD"
    yes[m_sp] = (pts_team[m_sp] - pts_opp[m_sp] > panel.line[m_sp].to_numpy(float)).astype(float)
    m_tot = panel.series == "KXNBATOTAL"
    tot = panel.pts_home + panel.pts_away
    yes[m_tot] = (tot[m_tot] > panel.line[m_tot].to_numpy(float)).astype(float)
    # if pts missing -> NaN
    missing = panel.pts_home.isna() | panel.pts_away.isna()
    yes[missing.to_numpy()] = np.nan
    panel["yes_outcome"] = yes
    panel["hit"] = np.where(panel.side == "yes", panel.yes_outcome, 1.0 - panel.yes_outcome)
    return panel


def load_sharp():
    con = sqlite3.connect(f"file:{GAME_LINES_DB}?mode=ro", uri=True)
    ev = pd.read_sql_query(
        "SELECT event_key, source_event_id, game_date, home, away FROM game_events WHERE sport='NBA' AND season=2026",
        con,
    )
    ln = pd.read_sql_query(
        """SELECT event_key, market, line, home_price, away_price, over_price, under_price,
                  is_open, fetched_at, closing_status
           FROM game_lines
           WHERE sport='NBA' AND season=2026 AND is_open=0""",
        con,
    )
    con.close()
    ln["fetched_at"] = pd.to_datetime(ln.fetched_at, utc=True)
    ln = ln.sort_values(["event_key", "market", "fetched_at", "closing_status"])
    ln = ln.drop_duplicates(["event_key", "market", "fetched_at"], keep="first")
    ev["source_event_id"] = ev.source_event_id.astype(str)
    ev_map = dict(zip(ev.source_event_id, ev.event_key))
    return ev, ev_map, ln


def prepare_sharp(ln, gid_meta, panel):
    ln = ln.copy()
    ln["gid"] = ln.event_key.map({m["event_key"]: k for k, m in gid_meta.items()})  # event_key -> gid
    # tip time from panel (Kalshi game_start_utc)
    tip_by_gid = panel.groupby("gid")["game_start"].min()
    ln["tip_ts"] = ln.gid.map(tip_by_gid)
    ln["mtt_dk"] = (ln.tip_ts - ln.fetched_at).dt.total_seconds() / 60.0
    ln = ln[ln.mtt_dk > 0].copy()
    ln = ln.sort_values(["gid", "market", "fetched_at"]).reset_index(drop=True)
    # devig probabilities
    for market in ["moneyline", "spread", "total"]:
        m = ln.market == market
        if market == "moneyline":
            ph = am2p(ln.loc[m, "home_price"])
            pa = am2p(ln.loc[m, "away_price"])
            ln.loc[m, "p_home_nv"] = ph / (ph + pa)
            ln.loc[m, "p_away_nv"] = 1.0 - ln.loc[m, "p_home_nv"]
        elif market == "spread":
            ph = am2p(ln.loc[m, "home_price"])
            pa = am2p(ln.loc[m, "away_price"])
            ln.loc[m, "p_home_nv"] = ph / (ph + pa)
            ln.loc[m, "p_away_nv"] = 1.0 - ln.loc[m, "p_home_nv"]
        else:
            po = am2p(ln.loc[m, "over_price"])
            pu = am2p(ln.loc[m, "under_price"])
            ln.loc[m, "p_over_nv"] = po / (po + pu)
            ln.loc[m, "p_under_nv"] = 1.0 - ln.loc[m, "p_over_nv"]
    # line/prob changes vs previous pregame snapshot
    g = ln.groupby(["gid", "market"], sort=False)
    ln["prev_line"] = g["line"].shift(1)
    ln["prev_prob"] = g["p_home_nv"].shift(1)
    ln.loc[ln.market == "total", "prev_prob"] = g["p_over_nv"].shift(1)
    ln["dline"] = ln.line - ln.prev_line
    ln["dprob"] = ln.p_home_nv - ln.prev_prob
    ln.loc[ln.market == "total", "dprob"] = ln.loc[ln.market == "total", "p_over_nv"] - ln.loc[ln.market == "total", "prev_prob"]
    ln["sharp_move"] = ((ln.dline.notna() & (ln.dline != 0)) | (ln.dprob.abs() >= 0.02)).fillna(False)
    # time since most recent sharp line/prob move within game-market
    ln["last_move_ts"] = ln["fetched_at"].where(ln["sharp_move"]).groupby([ln["gid"], ln["market"]]).ffill()
    ln["sharp_move_age_min"] = (ln["fetched_at"] - ln["last_move_ts"]).dt.total_seconds() / 60.0
    return ln


def merge_sharp(panel, ln, gid_meta, sigma_m, sigma_t, res_m_sorted, res_t_sorted):
    """Attach causal latest sharp snapshot <= Kalshi snapshot and sharp fair."""
    out = []
    for market, series in [("moneyline", "KXNBAGAME"), ("spread", "KXNBASPREAD"), ("total", "KXNBATOTAL")]:
        kd = panel[panel.series == series].sort_values("snapshot_ts").copy()
        ld = ln[ln.market == market].sort_values("fetched_at").copy()
        ld = ld.rename(columns={
            "line": "dk_line", "home_price": "dk_home_price", "away_price": "dk_away_price",
            "over_price": "dk_over_price", "under_price": "dk_under_price",
            "p_home_nv": "dk_p_home_nv", "p_over_nv": "dk_p_over_nv",
            "fetched_at": "dk_fetched_at", "mtt_dk": "dk_mtt", "sharp_move": "dk_sharp_move",
            "dline": "dk_dline", "dprob": "dk_dprob", "sharp_move_age_min": "dk_sharp_move_age_min",
            "event_key": "dk_event_key", "gid": "dk_gid",
        })
        parts = []
        for gid, g in kd.groupby("gid", sort=False):
            l = ld[ld.dk_gid == gid].sort_values("dk_fetched_at")
            if len(l) == 0:
                continue
            gg = pd.merge_asof(
                g.sort_values("snapshot_ts"), l, left_on="snapshot_ts", right_on="dk_fetched_at",
                direction="backward", tolerance=pd.Timedelta("36h"),
            )
            parts.append(gg)
        if not parts:
            continue
        gg = pd.concat(parts, ignore_index=True)
        out.append(gg)
    df = pd.concat(out, ignore_index=True) if out else pd.DataFrame()
    if len(df) == 0:
        return df
    # map home/away abbreviations into df
    df["home_ab"] = df.gid.map({g: m.get("home_ab") for g, m in gid_meta.items()})
    df["away_ab"] = df.gid.map({g: m.get("away_ab") for g, m in gid_meta.items()})
    df["team_box"] = df.team_code.map(TEAM_CODE_TO_BOX)
    # sharp fair yes probability by series
    p_yes = np.full(len(df), np.nan)
    # moneyline
    m = (df.series == "KXNBAGAME") & df.dk_p_home_nv.notna()
    is_home = df.team_box == df.home_ab
    p_yes[m] = np.where(is_home[m], df.dk_p_home_nv[m], 1.0 - df.dk_p_home_nv[m])
    # spread: empirical residual shift matching DK home-cover no-vig at DK line
    m = (df.series == "KXNBASPREAD") & df.dk_p_home_nv.notna() & df.dk_line.notna()
    if m.any():
        p_hc = np.clip(df.dk_p_home_nv[m].to_numpy(float), 1e-4, 1 - 1e-4)
        s = df.dk_line[m].to_numpy(float)
        c_m = -np.quantile(res_m_sorted, 1.0 - p_hc)
        L = df.line[m].to_numpy(float)
        ih = is_home[m].to_numpy()
        p_home_gt = 1.0 - ecdf_vals(res_m_sorted, L + s - c_m)
        p_away_gt = ecdf_vals(res_m_sorted, -L + s - c_m)
        p_yes[m] = np.where(ih, p_home_gt, p_away_gt)
    # total: empirical residual shift matching DK over no-vig at DK line
    m = (df.series == "KXNBATOTAL") & df.dk_p_over_nv.notna() & df.dk_line.notna()
    if m.any():
        p_ov = np.clip(df.dk_p_over_nv[m].to_numpy(float), 1e-4, 1 - 1e-4)
        t = df.dk_line[m].to_numpy(float)
        c_t = -np.quantile(res_t_sorted, 1.0 - p_ov)
        L = df.line[m].to_numpy(float)
        p_yes[m] = 1.0 - ecdf_vals(res_t_sorted, L - t - c_t)
    df["p_sharp_yes"] = np.clip(p_yes, 1e-6, 1 - 1e-6)
    df["p_sharp_side"] = np.where(df.side == "yes", df.p_sharp_yes, 1.0 - df.p_sharp_yes)
    # exact direct DK no-vig match flags (no residual-shape model needed)
    exact = np.zeros(len(df), dtype=bool)
    exact[df.series == "KXNBAGAME"] = True
    m_sp = df.series == "KXNBASPREAD"
    fav_exact = m_sp & (
        ((df.team_box == df.home_ab) & (df.dk_line < 0) & (np.abs(df.dk_line) == df.line))
        | ((df.team_box == df.away_ab) & (df.dk_line > 0) & (np.abs(df.dk_line) == df.line))
    )
    exact[fav_exact] = True
    tot_exact = (df.series == "KXNBATOTAL") & (df.line == df.dk_line)
    exact[tot_exact] = True
    df["exact_sharp"] = exact
    df["sharp_age_min"] = (df.snapshot_ts - df.dk_fetched_at).dt.total_seconds() / 60.0
    df["sharp_move_recent"] = (
        (df.dk_sharp_move_age_min <= 60.0)
        & (df.dk_mtt >= WINDOW_LO)
        & (df.dk_mtt <= WINDOW_HI)
        & (df.sharp_age_min <= 240.0)
    )
    return df


def build_pairs(df):
    """Internal coherence dominance pairs at each game/snapshot (settled games)."""
    d = df[df.yes_outcome.notna() & (df.series.isin(MAIN_SERIES))].copy()
    # keep only one row per ticker/side/snapshot (already unique)
    rows = []
    for (gid, snap, sd), g in d.groupby(["gid", "snapshot_id", "sd"], sort=False):
        # quick maps
        ml = {}
        sp = {}
        tot = {}
        for r in g.itertuples(index=False):
            rec = dict(ask=r.ask, bid=r.bid, mid=0.5 * (r.bid + r.ask), hit=r.hit, side=r.side)
            if r.series == "KXNBAGAME":
                ml.setdefault(r.team_code, {}).setdefault(r.side, rec)
            elif r.series == "KXNBASPREAD":
                if pd.notna(r.line):
                    sp.setdefault(r.team_code, {}).setdefault(float(r.line), {}).setdefault(r.side, rec)
            elif r.series == "KXNBATOTAL":
                if pd.notna(r.line):
                    tot.setdefault(float(r.line), {}).setdefault(r.side, rec)
        def add_pair(kind, sac, side_a_rec, sbc, side_b_rec, payoff, extra=None):
            # buy contract A (superset YES) + contract B (subset NO)
            a = side_a_rec
            b = side_b_rec
            if a is None or b is None:
                return
            cost = a["ask"] + b["ask"]
            fee = float(kalshi_taker_fee(a["ask"]) + kalshi_taker_fee(b["ask"]))
            cost_net = cost + fee
            profit = payoff - cost_net
            rows.append(dict(kind=kind, gid=gid, snapshot_id=snap, slate_date=sd,
                             ask1=a["ask"], ask2=b["ask"], cost=cost, fee=fee,
                             cost_net=cost_net, payoff=payoff, profit=profit,
                             roi=profit / cost_net if cost_net > 0 else np.nan,
                             viol_pre=cost < 1.0, viol_post=cost_net < 1.0,
                             **(extra or {})))
        # P4 ML two-team same game: both team yes (exhaustive; payoff=1)
        codes = sorted(ml.keys())
        if len(codes) == 2:
            a = ml[codes[0]].get("yes")
            b = ml[codes[1]].get("yes")
            if a is not None and b is not None:
                add_pair("ML_TWO_TEAM", a["ask"], a, b["ask"], b, 1.0)
        # P1 ML vs spread line 1.5 same team
        for code, sdct in sp.items():
            if code not in ml:
                continue
            mly = ml[code].get("yes")
            spn = sdct.get(1.5, {}).get("no")
            if mly is not None and spn is not None:
                # payoff 2 if team wins by exactly 1 (margin in (0,1]) else 1
                pass
        # P2 spread adjacent rungs per team
        for code, lines in sp.items():
            ts = sorted(lines.keys())
            for lo, hi in zip(ts[:-1], ts[1:]):
                a = lines[lo].get("yes")
                b = lines[hi].get("no")
                if a is None or b is None:
                    continue
                # payoff 2 if lo < margin_team <= hi
                # get margin team from data? use hit logic requires team outcome
                pass
    # second pass with actual outcomes: compute payoff using stored team margin
    return rows


def build_pairs_full(df, gid_panel_margin):
    """Build dominance pairs with realized payoff from team margins/totals."""
    d = df[df.yes_outcome.notna() & (df.series.isin(MAIN_SERIES))].copy()
    rows = []
    for (gid, snap, sd), g in d.groupby(["gid", "snapshot_id", "sd"], sort=False):
        # team margins and total from outcomes
        first = g.iloc[0]
        if pd.isna(first.pts_home) or pd.isna(first.pts_away):
            continue
        margin_home = float(first.pts_home - first.pts_away)
        total_pts = float(first.pts_home + first.pts_away)
        home_ab, away_ab = first.home_ab, first.away_ab
        ml, sp, tot = {}, {}, {}
        for r in g.itertuples(index=False):
            rec = dict(ask=float(r.ask), bid=float(r.bid), mid=0.5 * (float(r.bid) + float(r.ask)),
                       hit=float(r.hit), side=r.side)
            if r.series == "KXNBAGAME":
                ml.setdefault(r.team_code, {}).setdefault(r.side, rec)
            elif r.series == "KXNBASPREAD":
                if pd.notna(r.line):
                    sp.setdefault(r.team_code, {}).setdefault(float(r.line), {}).setdefault(r.side, rec)
            elif r.series == "KXNBATOTAL":
                if pd.notna(r.line):
                    tot.setdefault(float(r.line), {}).setdefault(r.side, rec)

        def add_pair(kind, a, b, payoff, extra=None):
            if a is None or b is None:
                return
            cost = a["ask"] + b["ask"]
            fee = float(kalshi_taker_fee(a["ask"]) + kalshi_taker_fee(b["ask"]))
            cost_net = cost + fee
            profit = payoff - cost_net
            rows.append(dict(kind=kind, gid=gid, snapshot_id=snap, slate_date=sd,
                             ask1=a["ask"], ask2=b["ask"], cost=cost, fee=fee,
                             cost_net=cost_net, payoff=payoff, profit=profit,
                             roi=profit / cost_net if cost_net > 0 else np.nan,
                             viol_pre=cost < 1.0, viol_post=cost_net < 1.0,
                             **(extra or {})))
        # P4 ML two-team yes+yes (exhaustive, payoff 1)
        codes = sorted(ml.keys())
        if len(codes) == 2:
            a, b = ml[codes[0]].get("yes"), ml[codes[1]].get("yes")
            add_pair("ML_TWO_TEAM", a, b, 1.0)
        # P1 ML yes + spread line1.5 no, per team; payoff 2 if that team wins by exactly 1
        for code, sdct in sp.items():
            mly = ml.get(code, {}).get("yes")
            spn = sdct.get(1.5, {}).get("no")
            if mly is None or spn is None:
                continue
            margin_team = margin_home if code == home_ab else -margin_home
            payoff = 2.0 if (margin_team > 0 and margin_team <= 1.0) else 1.0
            add_pair("ML_VS_SPREAD_1P5", mly, spn, payoff)
        # P2 adjacent spread rungs per team
        for code, lines in sp.items():
            ts = sorted(lines.keys())
            margin_team = margin_home if code == home_ab else -margin_home
            for lo, hi in zip(ts[:-1], ts[1:]):
                a = lines[lo].get("yes")
                b = lines[hi].get("no")
                if a is None or b is None:
                    continue
                payoff = 2.0 if (margin_team > lo and margin_team <= hi) else 1.0
                add_pair("SPREAD_ADJ", a, b, payoff, extra=dict(line_lo=lo, line_hi=hi, team=code))
        # P3 adjacent total rungs
        tlines = sorted(tot.keys())
        for lo, hi in zip(tlines[:-1], tlines[1:]):
            a = tot[lo].get("yes")  # over lo
            b = tot[hi].get("no")   # under/not over hi
            if a is None or b is None:
                continue
            payoff = 2.0 if (total_pts > lo and total_pts <= hi) else 1.0
            add_pair("TOTAL_ADJ", a, b, payoff, extra=dict(line_lo=lo, line_hi=hi))
    return pd.DataFrame(rows)


def fit_normal_ladder(lines, qs):
    """Fit q = P(margin > line) = 1-Phi((line-mu)/sig) on a spread ladder."""
    lines = np.asarray(lines, float)
    qs = np.clip(np.asarray(qs, float), 1e-4, 1 - 1e-4)
    n = len(lines)
    if n < 3:
        return None
    from scipy.optimize import minimize
    mu0 = float(np.sum(lines * (1 - qs)) / max(np.sum(1 - qs), 1e-9))
    sp = max(float(np.std(lines)), 1.0)
    def sse(th):
        mu, ls = th[0], th[1]
        s = math.exp(ls)
        if not np.isfinite(s) or s <= 1e-3:
            return 1e6
        p = 1.0 - norm.cdf((lines - mu) / s)
        return float(np.sum((p - qs) ** 2))
    best = None
    for ls0 in np.log(np.array([sp * 0.5, sp, sp * 2.0])):
        r = minimize(sse, [mu0, ls0], method="Nelder-Mead", options=dict(maxiter=400, xatol=1e-4, fatol=1e-8))
        if best is None or r.fun < best.fun:
            best = r
    mu, ls = best.x
    s = math.exp(ls)
    if not np.isfinite(s) or s <= 1e-3:
        return None
    return dict(mu=float(mu), sigma=float(s), rms=float(math.sqrt(best.fun / n)))


def internal_ml_spread_basis(df):
    """Kalshi ML no-vig home win prob vs Kalshi spread-ladder implied P(home win)."""
    d = df[df.yes_outcome.notna() & (df.series.isin(MAIN_SERIES))].copy()
    rows = []
    for (gid, snap, sd), g in d.groupby(["gid", "snapshot_id", "sd"], sort=False):
        first = g.iloc[0]
        home_ab, away_ab = first.home_ab, first.away_ab
        # ML mids by team
        ml = {}
        for r in g[g.series == "KXNBAGAME"].itertuples(index=False):
            if r.side == "yes" and pd.notna(r.bid) and pd.notna(r.ask):
                ml[r.team_code] = 0.5 * (r.bid + r.ask)
        code_home = next((c for c in ml if TEAM_CODE_TO_BOX.get(c) == home_ab), None)
        code_away = next((c for c in ml if TEAM_CODE_TO_BOX.get(c) == away_ab), None)
        if code_home is None or code_away is None:
            continue
        p_home_ml = ml[code_home] / (ml[code_home] + ml[code_away])
        # fit home spread ladder
        hs = g[(g.series == "KXNBASPREAD") & (g.team_code == code_home) & (g.side == "yes") & g.line.notna()]
        hs = hs.drop_duplicates("line").sort_values("line")
        if len(hs) >= 3:
            fit = fit_normal_ladder(hs.line.to_numpy(float), (0.5 * (hs.bid + hs.ask)).to_numpy(float))
            if fit:
                # P(win) = P(margin > 0.5)
                p_home_spread = 1.0 - norm.cdf((0.5 - fit["mu"]) / fit["sigma"])
                rows.append(dict(gid=gid, snapshot_id=snap, slate_date=sd,
                                 p_home_ml=float(p_home_ml),
                                 p_home_spread=float(p_home_spread),
                                 internal_basis=float(p_home_ml - p_home_spread),
                                 ladder_rms=fit["rms"], n_rungs=int(len(hs))))
    return pd.DataFrame(rows)


def shadow_sim_benchmark():
    """Run FBQ-400 reusable simulator on shadow_sim.parquet for AS benchmark."""
    s = pd.read_parquet(SHADOW_SIM)
    s = mfs.standardize_shadow_cache(SHADOW_SIM)
    cells = {}
    all_bands = [("<35", 0.0, 0.35)] + list(mfs.ASK_BANDS) + [(">=95", 0.95, 1.01)]
    for lab, lo, hi in all_bands:
        x = s[(s["ask"] >= lo) & (s["ask"] < hi)]
        if len(x) == 0:
            continue
        for lcol, fcol, vlab in [("L_bid", "fill_bid", "bid"), ("L_1c", "fill_1c", "bid1c")]:
            o = mfs.cell_stats(x, lcol, fcol, B=500, seed=SEED, include_date=False)
            p = o["point"]
            cells[f"{lab}|{vlab}"] = dict(
                n=p["n"], n_fill=p["n_fill"], fill_rate=p["fill_rate"],
                y_all=p["y_all"], y_fill=p["y_fill"], adverse_vs_all=p["adverse_vs_all"],
                adverse_vs_unfilled=p["adverse_vs_unfilled"],
                roi_fill_ceil=p["roi_fill_ceil"],
            )
    # NBA-only overall
    for lcol, fcol, vlab in [("L_bid", "fill_bid", "bid"), ("L_1c", "fill_1c", "bid1c")]:
        x = s[s.sport == "NBA"]
        o = mfs.cell_stats(x, lcol, fcol, B=500, seed=SEED, include_date=False)
        p = o["point"]
        cells[f"NBA_ALL|{vlab}"] = dict(
            n=p["n"], n_fill=p["n_fill"], fill_rate=p["fill_rate"],
            y_all=p["y_all"], y_fill=p["y_fill"], adverse_vs_all=p["adverse_vs_all"],
            roi_fill_ceil=p["roi_fill_ceil"],
        )
    return cells


GUARDRAIL_AS_FLOOR = -0.0081  # conservative FBQ-400 shadow band AS floor (pp)
STRESS_AS = -0.0219          # worst-case strategy-wide fill AS haircut (pp)


def guardrail_as(as_v):
    return min(float(as_v) if as_v is not None else 0.0, GUARDRAIL_AS_FLOOR)


def ask_band_label(ask):
    a = float(ask)
    if a < 0.35:
        return "<35"
    if a < 0.65:
        return "35-65"
    if a < 0.80:
        return "65-80"
    if a < 0.95:
        return "80-95"
    return ">=95"


def shadow_as_for_band(cells, ask_band, variant):
    if ask_band is not None:
        key = f"{ask_band}|{variant}"
        if key in cells and cells[key].get("adverse_vs_all") is not None:
            return float(cells[key]["adverse_vs_all"]), key
    key = f"NBA_ALL|{variant}"
    if key in cells and cells[key].get("adverse_vs_all") is not None:
        return float(cells[key]["adverse_vs_all"]), key
    return None, None


def arm_metrics(df_arm, label, price_col="ask", fee_fn=kalshi_taker_fee, maker=False):
    """Compute realized net EV/ROI + cluster bootstrap for a trade arm."""
    d = df_arm.dropna(subset=["hit", "p_sharp_side", price_col]).copy()
    if len(d) == 0:
        return dict(label=label, n=0, games=0, dates=0)
    px = d[price_col].to_numpy(float)
    hit = d["hit"].to_numpy(float)
    fee = fee_fn(px)
    cost = px + fee
    pnl = hit - cost
    roi = pnl / cost
    boot = cluster_boot_ratio(pnl, cost, d["gid"].to_numpy(), B=B_BOOT, seed=SEED)
    out = dict(
        label=label, n=int(len(d)), games=int(d.gid.nunique()), dates=int(d.slate_date.nunique()),
        price_mean=float(px.mean()), hit_rate=float(hit.mean()),
        gross_pnl_mean=float((hit - px).mean()),
        fee_mean=float(fee.mean()),
        net_pnl_mean=float(pnl.mean()),
        net_roi=float(roi.mean()),
        roi_ratio=float(pnl.sum() / cost.sum()) if cost.sum() > 0 else None,
        boot=boot,
        raw_basis_mean=float((d["p_sharp_side"] - px).mean()),
        mid_basis_mean=float((d["p_sharp_side"] - d["mid_side"]).mean()) if "mid_side" in d else None,
        half_spread_mean=float((px - d["mid_side"]).mean()) if "mid_side" in d else None,
        residual_hit_sharp=float((hit - d["p_sharp_side"]).mean()),
        sharp_move_share=float(d["sharp_move_recent"].mean()) if "sharp_move_recent" in d else None,
    )
    if maker:
        out["fill_rate"] = float(d["fill"].mean())
        out["n_fill"] = int(d["fill"].sum())
        filled = d["fill"].astype(bool).to_numpy()
        if filled.sum() > 0:
            out["y_fill"] = float(hit[filled].mean())
            out["y_all"] = float(hit.mean())
            out["adverse_vs_all_actual"] = float(hit[filled].mean() - hit.mean())
            pnl_f = pnl[filled]; cost_f = cost[filled]
            boot_f = cluster_boot_ratio(pnl_f, cost_f, d.loc[d["fill"].astype(bool), "gid"].to_numpy(), B=B_BOOT, seed=SEED)
            out["fill_boot"] = boot_f
            out["fill_roi_point"] = float(pnl_f.sum() / cost_f.sum()) if cost_f.sum() > 0 else None
            out["fill_net_pnl_mean"] = float(pnl_f.mean())
    return out


def main():
    os.makedirs(WORK_DIR, exist_ok=True)
    t0 = dt.datetime.now()
    log("Loading box scores + game results ...")
    box, gid_meta, team_names = load_box_and_results()
    sigma_m, sigma_t, n_hist, res_m_sorted, res_t_sorted = load_historical_sigmas()
    log(f"box games={len(box)}, sigma_margin={sigma_m:.3f}, sigma_total={sigma_t:.3f}, hist_n={n_hist}")

    log("Loading Kalshi quote_time_log (all pregame snapshots for future-ask) ...")
    allq = load_kalshi()
    log(f"all Kalshi main panels rows={len(allq):,} tickers={allq.ticker.nunique():,} games={allq.gid.nunique()}")

    # exact Dec-2026 F3 NBA main-market coverage (all pregame snapshots, settled/quoted)
    allq = add_outcomes(allq, box, gid_meta)
    quoted_cov = allq.groupby("series").agg(
        rows=("ticker", "size"), tickers=("ticker", "nunique"), games=("gid", "nunique"),
        dates=("sd", "nunique"), date_min=("sd", "min"), date_max=("sd", "max"),
    ).reset_index().to_dict("records")
    all_gids = allq[["gid", "game_key", "sd", "game_start"]].drop_duplicates()
    settled_gids = allq[allq.yes_outcome.notna()][["gid", "game_key", "sd"]].drop_duplicates()
    log(f"quoted games={all_gids.gid.nunique()} dates={all_gids.sd.nunique()} ({all_gids.sd.min()}..{all_gids.sd.max()})")
    log(f"outcome-settled games={settled_gids.gid.nunique()} dates={settled_gids.sd.nunique()} ({settled_gids.sd.min()}..{settled_gids.sd.max()})")

    # Panel in T-120m..T-5m window (copy, keep future_min_ask attached)
    panel = allq[(allq.minutes_to_tip >= WINDOW_LO) & (allq.minutes_to_tip <= WINDOW_HI)].copy()
    panel["mid_side"] = 0.5 * (panel.bid + panel.ask)
    panel["slate_date"] = panel["sd"]
    log(f"window panel rows={len(panel):,} tickers={panel.ticker.nunique():,} games={panel.gid.nunique()} dates={panel.sd.nunique()}")

    # Load sharp DraftKings reference
    log("Loading sharp DraftKings pregame snapshots (read-only game_lines.db) ...")
    ev, ev_map, ln = load_sharp()
    ln = prepare_sharp(ln, gid_meta, panel)
    log(f"sharp snapshots pregame={len(ln):,} games={ln.gid.nunique()} dates={sorted(ln.gid.map(panel.drop_duplicates('gid').set_index('gid').sd.to_dict()).dropna().unique())}")
    merged = merge_sharp(panel, ln, gid_meta, sigma_m, sigma_t, res_m_sorted, res_t_sorted)
    merged = add_outcomes(merged, box, gid_meta)
    # ensure mid_side exists after merge
    if "mid_side" not in merged.columns:
        merged["mid_side"] = 0.5 * (merged.bid + merged.ask)
    merged["slate_date"] = merged["sd"]
    log(f"sharp-merger rows={len(merged):,} with_sharp={merged.p_sharp_yes.notna().sum():,} "
        f"settled={merged.hit.notna().sum():,} games={merged.gid.nunique()} dates={merged.sd.nunique()}")

    # basis decomposition (YES-oriented ticker snapshots, one row per ticker/side=yes)
    y = merged[(merged.side == "yes") & merged.p_sharp_yes.notna() & merged.hit.notna()].copy()
    y["basis_mid_yes"] = y.mid_side - y.p_sharp_yes  # Kalshi mid minus sharp fair (positive = rich)
    y["half_spread"] = y.ask - y.mid_side
    basis_rows = []
    for ser, g in y.groupby("series"):
        basis_rows.append(dict(
            series=ser, n=int(len(g)), games=int(g.gid.nunique()), dates=int(g.sd.nunique()),
            mean_basis=float(g.basis_mid_yes.mean()),
            mean_abs_basis=float(g.basis_mid_yes.abs().mean()),
            mean_half_spread=float(g.half_spread.mean()),
            mean_ask_edge_yes=float((g.p_sharp_yes - g.ask).mean()),
            mean_ask_edge_yes_abs=float((g.p_sharp_yes - g.ask).abs().mean()),
            mean_taker_fee=float(kalshi_taker_fee(g.ask.to_numpy(float)).mean()),
        ))
    # all securities
    basis_all = dict(
        n=int(len(y)), games=int(y.gid.nunique()), dates=int(y.sd.nunique()),
        mean_basis=float(y.basis_mid_yes.mean()),
        mean_abs_basis=float(y.basis_mid_yes.abs().mean()),
        mean_half_spread=float(y.half_spread.mean()),
    )
    log("Basis diagnostics (YES ticker mid - sharp fair):")
    for r in basis_rows:
        log(f"  {r['series']}: n={r['n']} games={r['games']} mean_basis={r['mean_basis']:+.4f} "
            f"mean|basis|={r['mean_abs_basis']:.4f} half_spread={r['mean_half_spread']:.4f} "
            f"ask_edge={r['mean_ask_edge_yes']:+.4f} fee={r['mean_taker_fee']:.4f}")

    # Internal Kalshi ML vs spread-ladder basis
    log("Internal Kalshi ML vs spread-ladder coherence basis ...")
    intern = internal_ml_spread_basis(merged)
    if len(intern):
        intern_summary = dict(
            n=int(len(intern)), games=int(intern.gid.nunique()), dates=int(intern.slate_date.nunique()),
            mean_basis=float(intern.internal_basis.mean()),
            mean_abs_basis=float(intern.internal_basis.abs().mean()),
            p95_abs=float(intern.internal_basis.abs().quantile(0.95)),
            mean_ladder_rms=float(intern.ladder_rms.mean()),
        )
    else:
        intern_summary = dict(n=0)
    log(f"  internal ML-vs-spread n={intern_summary.get('n')} mean={intern_summary.get('mean_basis')} abs={intern_summary.get('mean_abs_basis')}")

    # Internal dominance pairs
    log("Internal coherence dominance pairs ...")
    pairs = build_pairs_full(merged, None)
    pair_summary = []
    if len(pairs):
        for kind, g in pairs.groupby("kind"):
            boot = cluster_boot_ratio(g.profit.to_numpy(float), g.cost_net.to_numpy(float), g.gid.to_numpy(), B=B_BOOT, seed=SEED)
            pair_summary.append(dict(
                kind=kind, n=int(len(g)), games=int(g.gid.nunique()), dates=int(g.slate_date.nunique()),
                mean_cost=float(g.cost.mean()), mean_cost_net=float(g.cost_net.mean()),
                mean_fee=float(g.fee.mean()), mean_payoff=float(g.payoff.mean()),
                mean_profit=float(g.profit.mean()),
                roi=float(g.profit.sum() / g.cost_net.sum()),
                roi_gid_ci=boot["roi_ci"], p_roi_pos=boot["p_roi_pos"],
                viol_pre=int(g.viol_pre.sum()), viol_post=int(g.viol_post.sum()),
                viol_pre_share=float(g.viol_pre.mean()), viol_post_share=float(g.viol_post.mean()),
            ))
            log(f"  {kind}: n={len(g)} games={g.gid.nunique()} cost={g.cost.mean():.4f} "
                f"cost_net={g.cost_net.mean():.4f} profit={g.profit.mean():+.4f} ROI={g.profit.sum()/g.cost_net.sum():+.4f} "
                f"viol_pre={g.viol_pre.sum()} viol_post={g.viol_post.sum()}")
    else:
        log("  no pairs")

    # Shadow simulator benchmark
    log("Running maker_fill_simulator on shadow_sim.parquet ...")
    shadow_cells = shadow_sim_benchmark()
    for k, v in shadow_cells.items():
        log(f"  shadow {k}: n={v['n']} n_fill={v['n_fill']} AS={v.get('adverse_vs_all')} roi={v.get('roi_fill_ceil')}")

    # Build per ticker-snapshot candidate (choose side with max net edge after taker fee)
    log("Building candidate side selection + execution arms ...")
    m = merged[merged.p_sharp_side.notna() & merged.hit.notna()].copy()
    m["taker_fee"] = kalshi_taker_fee(m.ask)
    m["edge_gross"] = m.p_sharp_side - m.ask
    m["edge_net_fee"] = m.edge_gross - m.taker_fee
    # pick best side per ticker/snapshot
    idx = m.groupby(["ticker", "snapshot_id"])["edge_net_fee"].idxmax()
    cand = m.loc[idx].copy()
    cand["mid_side"] = 0.5 * (cand.bid + cand.ask)
    # attach future_min_ask already in merged? merge_sharp preserved columns from panel incl future_min_ask
    # passive limits
    cand["L_bid"] = mfs.passive_limit(cand.bid.to_numpy(float), cand.ask.to_numpy(float), "bid")
    cand["L_1c"] = mfs.passive_limit(cand.bid.to_numpy(float), cand.ask.to_numpy(float), "bid1c")
    fma = cand.future_min_ask.to_numpy(float)
    cand["fill_bid"] = (fma <= cand.L_bid.to_numpy(float) + 1e-9).astype(int)
    cand["fill_1c"] = (fma <= cand.L_1c.to_numpy(float) + 1e-9).astype(int)
    cand["maker_fee_bid"] = kalshi_maker_fee(cand.L_bid.to_numpy(float))
    cand["maker_fee_1c"] = kalshi_maker_fee(cand.L_1c.to_numpy(float))
    cand["edge_maker_bid"] = cand.p_sharp_side - cand.L_bid - cand.maker_fee_bid
    cand["edge_maker_1c"] = cand.p_sharp_side - cand.L_1c - cand.maker_fee_1c

    arms = []
    # Taker arms by threshold and sharp-move condition
    for move_only in [False, True]:
        base = cand[cand.sharp_move_recent] if move_only else cand
        # unconditional descriptive arm (all candidate rows, no edge floor)
        if len(base):
            label = f"TAKER|{'sharpmove' if move_only else 'all'}|ALLROWS"
            arms.append(arm_metrics(base.copy(), label, price_col="ask", fee_fn=kalshi_taker_fee, maker=False))
        for thr in [0.0, 0.01, 0.02, 0.03]:
            sel = base[base.edge_net_fee >= thr].copy()
            if len(sel) == 0:
                continue
            label = f"TAKER|{'sharpmove' if move_only else 'all'}|netthr{thr:.2f}"
            arms.append(arm_metrics(sel, label, price_col="ask", fee_fn=kalshi_taker_fee, maker=False))
    # all rows mean (descriptive; no selection)
    # Maker arms: bid / bid1c, sharp-move and all, threshold on edge_maker (before shadow AS)
    maker_arms = []
    for move_only in [False, True]:
        base = cand[cand.sharp_move_recent] if move_only else cand
        if len(base):
            for lcol, fcol, fcol_fee, lname in [
                ("L_bid", "fill_bid", "maker_fee_bid", "bid"),
                ("L_1c", "fill_1c", "maker_fee_1c", "bid1c"),
            ]:
                sel = base.copy(); sel["fill"] = sel[fcol].astype(bool)
                as_vals = [shadow_as_for_band(shadow_cells, ask_band_label(a), lname)[0] or 0.0 for a in sel.ask]
                sel["shadow_as"] = as_vals
                out = arm_metrics(sel, f"MAKER|{'sharpmove' if move_only else 'all'}|{lname}|ALLROWS",
                                  price_col=lcol, fee_fn=kalshi_maker_fee, maker=True)
                out["shadow_as_mean"] = float(sel.shadow_as.mean())
                sel["shadow_guardrail_as"] = sel.shadow_as.map(guardrail_as)
                out["net_ev_with_shadow_as"] = float((sel.p_sharp_side - sel[lcol] - sel[fcol_fee] + sel.shadow_as).mean())
                out["net_ev_no_as"] = float((sel.p_sharp_side - sel[lcol] - sel[fcol_fee]).mean())
                out["net_ev_with_guardrail_as"] = float((sel.p_sharp_side - sel[lcol] - sel[fcol_fee] + sel.shadow_guardrail_as).mean())
                out["net_ev_with_stress_as"] = float((sel.p_sharp_side - sel[lcol] - sel[fcol_fee] + STRESS_AS).mean())
                maker_arms.append(out)
        for lcol, fcol, fcol_fee, lname in [
            ("L_bid", "fill_bid", "maker_fee_bid", "bid"),
            ("L_1c", "fill_1c", "maker_fee_1c", "bid1c"),
        ]:
            for thr in [0.0, 0.01, 0.02]:
                sel = base[(base["p_sharp_side"] - base[lcol] - base[fcol_fee]) >= thr].copy()
                if len(sel) == 0:
                    continue
                sel["fill"] = sel[fcol].astype(bool)
                # shadow AS applied by band
                as_vals = []
                for r in sel.itertuples(index=False):
                    as_v, _ = shadow_as_for_band(shadow_cells, ask_band_label(r.ask), lname)
                    as_vals.append(as_v if as_v is not None else 0.0)
                sel["shadow_as"] = as_vals
                out = arm_metrics(sel, f"MAKER|{'sharpmove' if move_only else 'all'}|{lname}|thr{thr:.2f}",
                                  price_col=lcol, fee_fn=kalshi_maker_fee, maker=True)
                out["shadow_as_mean"] = float(sel.shadow_as.mean())
                sel["shadow_guardrail_as"] = sel.shadow_as.map(guardrail_as)
                out["net_ev_with_shadow_as"] = float((sel.p_sharp_side - sel[lcol] - sel[fcol_fee] + sel.shadow_as).mean())
                out["net_ev_no_as"] = float((sel.p_sharp_side - sel[lcol] - sel[fcol_fee]).mean())
                out["net_ev_with_guardrail_as"] = float((sel.p_sharp_side - sel[lcol] - sel[fcol_fee] + sel.shadow_guardrail_as).mean())
                out["net_ev_with_stress_as"] = float((sel.p_sharp_side - sel[lcol] - sel[fcol_fee] + STRESS_AS).mean())
                maker_arms.append(out)
    # Print concise arm summaries
    log("Taker arms:")
    for a in arms:
        if a.get("n", 0) > 0:
            log(f"  {a['label']}: n={a['n']} games={a['games']} dates={a['dates']} price={a['price_mean']:.4f} "
                f"hit={a['hit_rate']:.4f} raw={a['raw_basis_mean']:+.4f} fee={a['fee_mean']:.4f} "
                f"netEV={a['net_pnl_mean']:+.4f} ROI={a['net_roi']:+.4f} ROIratio={a['roi_ratio']:+.4f} "
                f"CI={[round(x,4) if x is not None else None for x in a['boot']['roi_ci']]}")
    log("Maker arms:")
    for a in maker_arms:
        if a.get("n", 0) > 0:
            log(f"  {a['label']}: n={a['n']} n_fill={a.get('n_fill')} fill_rate={a.get('fill_rate'):.4f} "
                f"y_fill={a.get('y_fill')} y_all={a.get('hit_rate'):.4f} AS_actual={a.get('adverse_vs_all_actual')} "
                f"shadowAS={a['shadow_as_mean']:+.4f} net_noAS={a['net_ev_no_as']:+.4f} net_withAS={a['net_ev_with_shadow_as']:+.4f} "
                f"fillROI={a.get('fill_roi_point')} CI={[round(x,4) if x is not None else None for x in (a.get('fill_boot',{}).get('roi_ci') or [None,None])]}")

    # Taker realized decomposition (all panel rows, selected candidates threshold 0)
    sel0 = cand[cand.edge_net_fee >= 0.0].copy()
    if len(sel0) == 0:
        sel0 = cand.copy()
    decomp = dict(
        n=int(len(sel0)), games=int(sel0.gid.nunique()), dates=int(sel0.slate_date.nunique()),
        mean_mid_edge=float((sel0.p_sharp_side - sel0.mid_side).mean()),
        mean_half_spread=float((sel0.ask - sel0.mid_side).mean()),
        mean_taker_fee=float(kalshi_taker_fee(sel0.ask.to_numpy(float)).mean()),
        mean_residual_hit_minus_sharp=float((sel0.hit - sel0.p_sharp_side).mean()),
        mean_realized_net_pnl=float((sel0.hit - sel0.ask - kalshi_taker_fee(sel0.ask.to_numpy(float))).mean()),
        mean_raw_ask_edge=float((sel0.p_sharp_side - sel0.ask).mean()),
        mean_net_edge_model=float((sel0.p_sharp_side - sel0.ask - kalshi_taker_fee(sel0.ask.to_numpy(float))).mean()),
        mean_shadow_as_bid=float(np.nanmean([shadow_as_for_band(shadow_cells, ('35-65' if 0.35 <= a < 0.65 else '65-80' if 0.65 <= a < 0.80 else '80-95' if 0.80 <= a < 0.95 else None), 'bid')[0] or 0.0 for a in sel0.ask.to_numpy(float)])),
        mean_shadow_as_bid1c=float(np.nanmean([shadow_as_for_band(shadow_cells, ('35-65' if 0.35 <= a < 0.65 else '65-80' if 0.65 <= a < 0.80 else '80-95' if 0.80 <= a < 0.95 else None), 'bid1c')[0] or 0.0 for a in sel0.ask.to_numpy(float)])),
    )
    log("Decomposition (selected taker candidates, edge_net_fee>=0):")
    log("  " + json.dumps({k: round(v, 4) if isinstance(v, float) else v for k, v in decomp.items()}))

    # Decomposition by series across ALL settled side rows (not selection-biased)
    allm = merged[merged.p_sharp_yes.notna() & merged.hit.notna()].copy()
    allm["mid_side"] = 0.5 * (allm.bid + allm.ask)
    allm["taker_fee"] = kalshi_taker_fee(allm.ask.to_numpy(float))
    allm["L_bid"] = mfs.passive_limit(allm.bid.to_numpy(float), allm.ask.to_numpy(float), "bid")
    allm["L_1c"] = mfs.passive_limit(allm.bid.to_numpy(float), allm.ask.to_numpy(float), "bid1c")
    allm["maker_fee_bid"] = kalshi_maker_fee(allm.L_bid.to_numpy(float))
    allm["maker_fee_1c"] = kalshi_maker_fee(allm.L_1c.to_numpy(float))
    fma_all = allm.future_min_ask.to_numpy(float)
    allm["fill_bid"] = (fma_all <= allm.L_bid.to_numpy(float) + 1e-9).astype(int)
    allm["fill_1c"] = (fma_all <= allm.L_1c.to_numpy(float) + 1e-9).astype(int)
    allm["shadow_as_bid"] = [shadow_as_for_band(shadow_cells, ask_band_label(a), "bid")[0] or 0.0 for a in allm.ask]
    allm["shadow_as_bid1c"] = [shadow_as_for_band(shadow_cells, ask_band_label(a), "bid1c")[0] or 0.0 for a in allm.ask]
    allm["shadow_gr_bid"] = allm.shadow_as_bid.map(guardrail_as)
    allm["shadow_gr_bid1c"] = allm.shadow_as_bid1c.map(guardrail_as)
    decomp_by_series = []
    for ser, g in allm.groupby("series"):
        row = dict(
            series=ser, n=int(len(g)), games=int(g.gid.nunique()), dates=int(g.sd.nunique()),
            mean_mid_edge=float((g.p_sharp_side - g.mid_side).mean()),
            mean_half_spread=float((g.ask - g.mid_side).mean()),
            mean_taker_fee=float(g.taker_fee.mean()),
            mean_taker_raw_ask_edge=float((g.p_sharp_side - g.ask).mean()),
            mean_taker_net_model=float((g.p_sharp_side - g.ask - g.taker_fee).mean()),
            mean_realized_net=float((g.hit - g.ask - g.taker_fee).mean()),
            mean_residual_hit_sharp=float((g.hit - g.p_sharp_side).mean()),
            maker_bid_raw_basis=float((g.p_sharp_side - g.L_bid).mean()),
            maker_bid_fee=float(g.maker_fee_bid.mean()),
            maker_bid_shadow_as=float(g.shadow_as_bid.mean()),
            maker_bid_net_ev=float((g.p_sharp_side - g.L_bid - g.maker_fee_bid + g.shadow_as_bid).mean()),
            maker_bid1c_raw_basis=float((g.p_sharp_side - g.L_1c).mean()),
            maker_bid1c_fee=float(g.maker_fee_1c.mean()),
            maker_bid1c_shadow_as=float(g.shadow_as_bid1c.mean()),
            maker_bid1c_net_ev=float((g.p_sharp_side - g.L_1c - g.maker_fee_1c + g.shadow_as_bid1c).mean()),
            maker_bid_fill_rate=float(g.fill_bid.mean()),
            maker_bid1c_fill_rate=float(g.fill_1c.mean()),
            maker_bid_net_guardrail_as=float((g.p_sharp_side - g.L_bid - g.maker_fee_bid + g.shadow_gr_bid).mean()),
            maker_bid1c_net_guardrail_as=float((g.p_sharp_side - g.L_1c - g.maker_fee_1c + g.shadow_gr_bid1c).mean()),
            maker_bid_net_stress_as=float((g.p_sharp_side - g.L_bid - g.maker_fee_bid + STRESS_AS).mean()),
            maker_bid1c_net_stress_as=float((g.p_sharp_side - g.L_1c - g.maker_fee_1c + STRESS_AS).mean()),
        )
        decomp_by_series.append(row)
    log("Decomposition by series (all settled side rows):")
    for r in decomp_by_series:
        log(f"  {r['series']}: n={r['n']} mid_edge={r['mean_mid_edge']:+.4f} half={r['mean_half_spread']:.4f} "
            f"taker_fee={r['mean_taker_fee']:.4f} taker_net={r['mean_taker_net_model']:+.4f} realized={r['mean_realized_net']:+.4f} "
            f"maker_bid_netAS={r['maker_bid_net_ev']:+.4f} maker_bid1c_netAS={r['maker_bid1c_net_ev']:+.4f} "
            f"maker_bid_GR={r['maker_bid_net_guardrail_as']:+.4f} maker_bid1c_GR={r['maker_bid1c_net_guardrail_as']:+.4f} "
            f"maker_bid_stress={r['maker_bid_net_stress_as']:+.4f} maker_bid1c_stress={r['maker_bid1c_net_stress_as']:+.4f}")
    # exact-direct sharp subset (no residual-shape model)
    exact_m = merged[merged.exact_sharp & merged.p_sharp_yes.notna() & merged.hit.notna()]
    exact_summary = dict(n=int(len(exact_m)), games=int(exact_m.gid.nunique()), dates=int(exact_m.sd.nunique()))
    if len(exact_m):
        yex = exact_m[exact_m.side == "yes"]
        exact_summary.update(
            mean_basis_yes=float((yex.mid_side - yex.p_sharp_yes).mean()),
            mean_abs_basis_yes=float((yex.mid_side - yex.p_sharp_yes).abs().mean()),
            mean_ask_edge_yes=float((yex.p_sharp_yes - yex.ask).mean()),
        )
        for ser, g in exact_m.groupby("series"):
            exact_summary[f"n_{ser}"] = int(len(g))
    log("Exact direct-DK subset: " + json.dumps({k: round(v,4) if isinstance(v,float) else v for k,v in exact_summary.items()}))
    # sharp-move diagnostics
    sm = merged[merged.sharp_move_recent & merged.p_sharp_yes.notna() & merged.hit.notna()]
    sm_summary = dict(rows=int(len(sm)), tickers=int(sm.ticker.nunique()) if len(sm) else 0,
                      games=int(sm.gid.nunique()) if len(sm) else 0,
                      dates=int(sm.sd.nunique()) if len(sm) else 0)
    if len(sm):
        ys = sm[sm.side == "yes"]
        sm_summary.update(
            mean_basis_yes=float((ys.mid_side - ys.p_sharp_yes).mean()),
            mean_abs_basis_yes=float((ys.mid_side - ys.p_sharp_yes).abs().mean()),
            mean_ask_edge_yes=float((ys.p_sharp_yes - ys.ask).mean()),
        )
    log("Sharp-move recent diagnostics: " + json.dumps({k: round(v,4) if isinstance(v,float) else v for k,v in sm_summary.items()}))
    # F3 global gate (quote_time_log + results.jsonl)
    log("Checking global F3 quote_time_log + results.jsonl coverage gate ...")
    res_map = {}
    with open(RESULTS_JL) as fh:
        for line in fh:
            try:
                r = json.loads(line)
                if r.get("ticker") and str(r.get("result", "")).lower() in ("yes", "no"):
                    res_map[r["ticker"]] = str(r["result"]).lower()
            except Exception:
                continue
    con = duckdb.connect()
    rd = pd.DataFrame({"ticker": list(res_map), "result": list(res_map.values())})
    con.register("res_yesno_670", rd)
    qg = f"""
    SELECT count(DISTINCT t.ticker||'|'||t.side) AS legs, count(DISTINCT t.ticker) AS tickers,
           count(DISTINCT timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE) AS dates
    FROM read_parquet('{QUOTE_GLOB}', union_by_name=True) t
    JOIN res_yesno_670 r USING(ticker)
    WHERE t.side IN ('yes','no') AND t.pregame AND t.ask_valid
      AND t.bid>0 AND t.ask>0 AND t.ask<1 AND (t.ask-t.bid)>=0 AND (t.ask-t.bid)<= {SPREAD_MAX}
      AND t.minutes_to_tip>0 AND t.game_start_utc IS NOT NULL
      AND timezone('America/New_York', CAST(t.game_start_utc AS TIMESTAMPTZ))::DATE
          BETWEEN DATE '2026-12-01' AND DATE '2026-12-31'
    """
    gate = con.execute(qg).fetchdf().to_dict("records")[0]
    con.close()
    gate["gate_15_dates_23k_legs"] = bool(gate["dates"] >= 15 and gate["legs"] >= 23000)
    log(f"  global F3 quote_time_log+results: {gate}")

    # Outcome validation against game_results for box-covered games
    val_rows = []
    for gid, m in gid_meta.items():
        if gid in box and pd.notna(m.get("home_score")):
            hab, aab = m.get("home_ab"), m.get("away_ab")
            if hab and aab and box[gid]["teams"].get(hab) is not None:
                hs = box[gid]["teams"].get(hab); as_ = box[gid]["teams"].get(aab)
                val_rows.append(abs(hs - float(m["home_score"])) + abs(as_ - float(m["away_score"])))
    validation = dict(n_games=int(len(val_rows)), max_abs_diff=float(max(val_rows)) if val_rows else None,
                      n_mismatch=int(sum(1 for v in val_rows if v > 0)))

    # Assemble outputs
    out = dict(
        study="FBQ-670",
        title="Kalshi NBA Spread vs Total vs Moneyline Internal Arbitrage & Cross-Market No-Vig Basis on Dec-2026 F3",
        generated_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        inputs=dict(
            quote_time_log=QUOTE_GLOB, results_jsonl=RESULTS_JL,
            box_scores=BOX_GLOB, game_lines_db="data/game_lines.db?mode=ro",
            shadow_sim=SHADOW_SIM, hist_csv=HIST_CSV,
            sigma_margin=sigma_m, sigma_total=sigma_t, hist_n=n_hist,
        ),
        coverage=dict(
            quoted_by_series=quoted_cov,
            quoted_games=int(all_gids.gid.nunique()), quoted_dates=int(all_gids.sd.nunique()),
            quoted_date_min=str(all_gids.sd.min()), quoted_date_max=str(all_gids.sd.max()),
            quoted_dates_list=sorted(all_gids.sd.unique().tolist()),
            settled_games=int(settled_gids.gid.nunique()), settled_dates=int(settled_gids.sd.nunique()),
            settled_date_min=str(settled_gids.sd.min()), settled_date_max=str(settled_gids.sd.max()),
            settled_dates_list=sorted(settled_gids.sd.unique().tolist()),
            window_rows=int(len(panel)), window_tickers=int(panel.ticker.nunique()),
            window_games=int(panel.gid.nunique()), window_dates=int(panel.sd.nunique()),
            window_dates_list=sorted(panel.sd.unique().tolist()),
            sharp_merged_rows=int(len(merged)),
            sharp_merged_with_sharp=int(merged.p_sharp_yes.notna().sum()),
            sharp_merged_settled=int(merged.hit.notna().sum()),
            sharp_games=int(ln.gid.nunique()),
            sharp_snapshots_in_window=int(ln[(ln.mtt_dk >= WINDOW_LO) & (ln.mtt_dk <= WINDOW_HI)].shape[0]),
            sharp_move_snapshots_in_window=int(ln[(ln.mtt_dk >= WINDOW_LO) & (ln.mtt_dk <= WINDOW_HI) & ln.sharp_move].shape[0]),
            global_f3_gate=gate,
            outcome_validation_gt=validation,
        ),
        basis=dict(by_series=basis_rows, all=basis_all),
        internal_ml_vs_spread=intern_summary,
        internal_pairs=pair_summary,
        shadow_sim_cells=shadow_cells,
        taker_arms=arms,
        maker_arms=maker_arms,
        decomposition=decomp,
        decomposition_by_series=decomp_by_series,
        exact_sharp_summary=exact_summary,
        sharp_move_summary=sm_summary,
        runtime_s=round((dt.datetime.now() - t0).total_seconds(), 1),
    )
    out_json = os.path.join(OUT_DIR, "fbq670_kalshi_nba_spread_total_cross_market_no_vig_basis.json")
    with open(out_json, "w") as fh:
        json.dump(out, fh, indent=1, default=str)
    log(f"wrote {out_json} runtime={out['runtime_s']}s")
    return out


if __name__ == "__main__":
    main()
