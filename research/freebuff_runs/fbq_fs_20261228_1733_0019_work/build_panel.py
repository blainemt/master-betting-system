#!/usr/bin/env python3
"""FBQ-FS-20261228-1733-0019 — build the pre-tip game-line entry panel.

Research only. Read-only inputs. All outputs stay under
research/freebuff_runs/fbq_fs_20261228_1733_0019_work/.

One entry row per game-line ticker at a single common per-game pre-tip snapshot
(minutes_to_tip closest to 60 inside (10, 120]) using ONLY real Kalshi yes/no
bid/ask fields (never translated_main_fair, never a synthetic ask).

ET slate_date is always America/New_York date of game_start_utc (never a raw
UTC [:10] slice).

Ladder buckets (model-free, from the quote log's own main_line_rank, which is
ordered by |mid - 0.5| within game x market x snapshot):
  main : rank == 1            (the market's main line)
  near : rank 2..5            (near-miss rungs, +/-1..2 ladder steps)
  far  : rank >= 6            (deep ladder rungs)

Outcomes:
  NCAAB            -> forward_tracker/results.jsonl (canonical settlement)
  NBA/NHL/NFL      -> box scores / nfl_games.csv with UTC -> ET conversion,
                      cross-checked against matchup_rating_work/panel_games.parquet

Model probabilities (leak-free):
  sigma_hist   : margin/total dispersion fit on games strictly BEFORE 2026-12-01
  model_p_hist : normal ladder model anchored on the game's rank-1 rung mid at
                 entry, scaled by sigma_hist
  sigma_kalshi : one-parameter dispersion implied by the entry ladder itself
  model_p_log  : live model_p only when model_status == 'ok' AND
                 model_generated_utc <= snapshot_ts_utc
"""
from __future__ import annotations

import glob
import json
import math
import re
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
FR = ROOT / "research/freebuff_runs"
WORK = FR / "fbq_fs_20261228_1733_0019_work"
QTL = ROOT / "research/model_continuous/quote_time_log/log"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
PANEL_GAMES = FR / "matchup_rating_work/panel_games.parquet"
TEAM_GAMES = FR / "matchup_rating_work/team_games.parquet"
CONSENSUS = FR / "matchup_rating_work/consensus_games.parquet"
CBB_LINES = ROOT / "data/cbb/closing_lines.parquet"
CBB_GAMES = ROOT / "data/cbb/games.parquet"
NFL_GAMES = ROOT / "data/raw/nfl_games.csv"
NBA_BOX = ROOT / "data/raw/nba_box/*.json"
NHL_BOX = ROOT / "data/raw/nhl_box/*.json"

ET = ZoneInfo("America/New_York")
MIN_DATE = "2026-12-03"
MAX_DATE = "2026-12-26"
FIT_CUTOFF = "2026-12-01"
NOV_EXCL = {"2026-11-28", "2026-11-29"}
SNAP_GLOB = str(QTL / "snap_*.parquet")

SPORT_CODE = {
    "NBA": {"ATL": "ATL", "BOS": "BOS", "BKN": "BKN", "CHA": "CHA", "CHI": "CHI",
            "CLE": "CLE", "DAL": "DAL", "DEN": "DEN", "DET": "DET", "GSW": "GS",
            "HOU": "HOU", "IND": "IND", "LAC": "LAC", "LAL": "LAL", "MEM": "MEM",
            "MIA": "MIA", "MIL": "MIL", "MIN": "MIN", "NOP": "NO", "NYK": "NY",
            "OKC": "OKC", "ORL": "ORL", "PHI": "PHI", "PHX": "PHX", "POR": "POR",
            "SAC": "SAC", "SAS": "SA", "TOR": "TOR", "UTA": "UTAH", "WAS": "WSH"},
    "NHL": {"ANA": "ANA", "BOS": "BOS", "BUF": "BUF", "CGY": "CGY", "CAR": "CAR",
            "CHI": "CHI", "COL": "COL", "CBJ": "CBJ", "DAL": "DAL", "DET": "DET",
            "EDM": "EDM", "FLA": "FLA", "LA": "LAK", "MIN": "MIN", "MTL": "MTL",
            "NSH": "NSH", "NJ": "NJD", "NYI": "NYI", "NYR": "NYR", "OTT": "OTT",
            "PHI": "PHI", "PIT": "PIT", "SJ": "SJS", "SEA": "SEA", "STL": "STL",
            "TB": "TBL", "TOR": "TOR", "UTA": "UTA", "VAN": "VAN", "VGK": "VGK", "WSH": "WSH",
            "WPG": "WPG"},
    "NFL": {"ARI": "ARI", "ATL": "ATL", "BAL": "BAL", "BUF": "BUF", "CAR": "CAR",
            "CHI": "CHI", "CIN": "CIN", "CLE": "CLE", "DAL": "DAL", "DEN": "DEN",
            "DET": "DET", "GB": "GB", "HOU": "HOU", "IND": "IND", "JAC": "JAX",
            "KC": "KC", "LV": "LV", "LAC": "LAC", "LAR": "LA", "MIA": "MIA",
            "MIN": "MIN", "NE": "NE", "NO": "NO", "NYG": "NYG", "NYJ": "NYJ",
            "PHI": "PHI", "PIT": "PIT", "SF": "SF", "SEA": "SEA", "TB": "TB",
            "TEN": "TEN", "WAS": "WAS"},
}


def parse_game_key(sport, gk):
    try:
        body = str(gk).split("|")[1]
        rest = body[7:]
        amap = SPORT_CODE[sport]
        for i in range(2, len(rest) - 1):
            l, r = rest[:i], rest[i:]
            if l in amap and r in amap:
                return (amap[l], amap[r])
        return None
    except Exception:
        return None


def _erf(x):
    """Vectorized Abramowitz-Stegun 7.1.26 erf (abs error < 1.5e-7)."""
    x = np.asarray(x, dtype=float)
    s = np.sign(x)
    a = np.abs(x)
    t = 1.0 / (1.0 + 0.3275911 * a)
    y = 1.0 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t -
                0.284496736) * t + 0.254829592) * t * np.exp(-a * a)
    return s * y


def norm_cdf(x):
    return 0.5 * (1.0 + _erf(np.asarray(x, dtype=float) / math.sqrt(2.0)))


def norm_ppf(p):
    p = min(max(p, 1e-9), 1.0 - 1e-9)
    a = [-3.969683028665376e+01, 2.209460984245205e+02, -2.759285104469687e+02,
         1.383577518672690e+02, -3.066479806614716e+01, 2.506628277459239e+00]
    b = [-5.447609879822406e+01, 1.615858368580409e+02, -1.556989798598866e+02,
         6.680131188771972e+01, -1.328068155288572e+01]
    c = [-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e+00,
         -2.549732539343734e+00, 4.374664141464968e+00, 2.938163982698783e+00]
    d = [7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e+00,
         3.754408661907416e+00]
    pl = 0.02425
    if p < pl:
        q = math.sqrt(-2 * math.log(p))
        return (((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
               ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)
    if p <= 1 - pl:
        q = p - 0.5
        r = q * q
        return (((((a[0] * r + a[1]) * r + a[2]) * r + a[3]) * r + a[4]) * r + a[5]) * q / \
               (((((b[0] * r + b[1]) * r + b[2]) * r + b[3]) * r + b[4]) * r + 1)
    q = math.sqrt(-2 * math.log(1 - p))
    return -(((((c[0] * q + c[1]) * q + c[2]) * q + c[3]) * q + c[4]) * q + c[5]) / \
           ((((d[0] * q + d[1]) * q + d[2]) * q + d[3]) * q + 1)


# ---------------------------------------------------------------------------
# sigma_hist — dispersion fit strictly before FIT_CUTOFF
# ---------------------------------------------------------------------------
def fit_sigma_pro():
    out = {}
    tg = pd.read_parquet(TEAM_GAMES)
    cg = pd.read_parquet(CONSENSUS)
    tg["et_date"] = tg["et_date"].astype(str)
    cg["et_date"] = cg["et_date"].astype(str)
    home = tg[tg["home"] == 1][["sport", "et_date", "team", "margin", "total"]]
    m = home.merge(
        cg[["sport", "et_date", "home_code", "close_home_spread", "close_total"]],
        left_on=["sport", "et_date", "team"], right_on=["sport", "et_date", "home_code"],
        how="inner")
    m = m[m["et_date"] < FIT_CUTOFF]
    for sp, g in m.groupby("sport"):
        rm = (g["margin"] - (-g["close_home_spread"])).to_numpy(float)
        rt = (g["total"] - g["close_total"]).to_numpy(float)
        out[sp] = dict(n=int(len(g)), sigma_margin=float(np.std(rm, ddof=1)),
                       bias_margin=float(np.mean(rm)),
                       sigma_total=float(np.std(rt, ddof=1)),
                       bias_total=float(np.mean(rt)),
                       max_date=str(g["et_date"].max()),
                       source="team_games x consensus_games close lines")
    cl = pd.read_parquet(CBB_LINES).sort_values("fetched_at").drop_duplicates(
        "game_id", keep="last")
    g = pd.read_parquet(CBB_GAMES)[
        ["game_id", "start_utc", "home_score", "away_score"]]
    m = cl.merge(g, on="game_id", how="inner")
    m = m[m["home_score"].notna() & m["away_score"].notna()].copy()
    m["start"] = pd.to_datetime(m["start_utc"], utc=True, errors="coerce")
    m = m[m["start"] < pd.Timestamp(FIT_CUTOFF, tz="UTC")]
    m["hm"] = m["home_score"] - m["away_score"]
    rm = (m["hm"] - (-m["home_spread"])).to_numpy(float)
    rt = ((m["home_score"] + m["away_score"]) - m["total"]).to_numpy(float)
    rm = rm[np.isfinite(rm)]
    rt = rt[np.isfinite(rt)]
    out["NCAAB"] = dict(n=int(len(rm)), sigma_margin=float(np.std(rm, ddof=1)),
                        bias_margin=float(np.mean(rm)),
                        sigma_total=float(np.std(rt, ddof=1)),
                        bias_total=float(np.mean(rt)),
                        max_date=str(m["start"].max().strftime("%Y-%m-%d")),
                        source="data/cbb/closing_lines x data/cbb/games (explicit_close)")
    out["_fit_cutoff"] = FIT_CUTOFF
    out["_note"] = ("sigma fit uses only games strictly before 2026-12-01; "
                    "holdout lock max_date <= 2026-12-26 respected")
    return out


# ---------------------------------------------------------------------------
# outcomes
# ---------------------------------------------------------------------------
def load_results_map():
    res = {}
    with open(RESULTS, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get("ticker") and o.get("result") in ("yes", "no"):
                res[str(o["ticker"])] = 1.0 if o["result"] == "yes" else 0.0
    return res


def load_box_scores():
    scores = {}
    for f in glob.glob(str(NBA_BOX)):
        try:
            o = json.load(open(f))
        except Exception:
            continue
        if len(o.get("players", [])) != 2:
            continue
        try:
            ts = pd.Timestamp(o["date"])
            ts = ts.tz_convert(ET) if ts.tzinfo else ts.tz_localize("UTC").tz_convert(ET)
            d = {str(p["team"]["abbreviation"]).upper(): float(p["statistics"][0]["totals"][1])
                 for p in o["players"]}
        except Exception:
            continue
        if len(d) == 2:
            scores.setdefault("NBA", {})[(ts.strftime("%Y-%m-%d"), frozenset(d))] = d
    for f in glob.glob(str(NHL_BOX)):
        try:
            o = json.load(open(f))
            h, a, st = o.get("homeTeam"), o.get("awayTeam"), o.get("startTimeUTC")
            if not (h and a and st) or h.get("score") is None or a.get("score") is None:
                continue
            ts = pd.Timestamp(st)
            ts = ts.tz_convert(ET) if ts.tzinfo else ts.tz_localize("UTC").tz_convert(ET)
            d = {str(h["abbrev"]).upper(): float(h["score"]),
                 str(a["abbrev"]).upper(): float(a["score"])}
        except Exception:
            continue
        if len(d) == 2:
            scores.setdefault("NHL", {})[(ts.strftime("%Y-%m-%d"), frozenset(d))] = d
    try:
        ng = pd.read_csv(NFL_GAMES)
        ng = ng[(ng["season"] == 2026) & ng["home_score"].notna() &
                ng["away_score"].notna()].copy()
        ng["gd"] = pd.to_datetime(ng["gameday"], errors="coerce").dt.strftime("%Y-%m-%d")
        for r in ng.itertuples(index=False):
            d = {str(r.home_team).upper(): float(r.home_score),
                 str(r.away_team).upper(): float(r.away_score)}
            scores.setdefault("NFL", {})[(str(r.gd), frozenset(d))] = d
    except Exception:
        pass
    return scores


def lookup_scores(scores, sport, sd, pair):
    for d in (str(sd),
              (pd.Timestamp(str(sd)) + pd.Timedelta(days=1)).strftime("%Y-%m-%d"),
              (pd.Timestamp(str(sd)) - pd.Timedelta(days=1)).strftime("%Y-%m-%d")):
        sc = scores.get(sport, {}).get((d, frozenset(pair)))
        if sc is not None:
            return sc
    return None


def grade_ticker(sport, market_type, team, line, sd, pair, scores, ticker):
    if sport == "NCAAB":
        return np.nan  # filled from results map by caller
    team = str(SPORT_CODE.get(sport, {}).get(str(team), str(team)))
    sc = lookup_scores(scores, sport, sd, pair)
    if sc is None:
        return np.nan
    if market_type == "moneyline":
        if team not in sc:
            return np.nan
        ops = [v for k, v in sc.items() if k != team]
        if len(ops) != 1:
            return np.nan
        return 1.0 if sc[team] > ops[0] else (0.0 if sc[team] < ops[0] else np.nan)
    if market_type == "spread":
        if team not in sc:
            return np.nan
        ops = [v for k, v in sc.items() if k != team]
        if len(ops) != 1:
            return np.nan
        return 1.0 if (sc[team] - ops[0]) > float(line) else 0.0
    if market_type == "total":
        return 1.0 if sum(sc.values()) > float(line) else 0.0
    return np.nan


# ---------------------------------------------------------------------------
# entry rows
# ---------------------------------------------------------------------------
def load_entry_rows():
    con = duckdb.connect()
    q = f"""
        SELECT ticker, series, sport, market_type, game_key, line, kalshi_title,
               bid, ask, yes_bid, yes_ask, no_bid, no_ask,
               (ask - bid) AS spread, snapshot_id, snapshot_ts_utc,
               minutes_to_tip, main_line_rank, model_p, model_status, model_source,
               model_generated_utc,
               CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd
        FROM read_parquet('{SNAP_GLOB}')
        WHERE market_type IN ('moneyline','spread','total') AND side='yes'
          AND pregame AND ask_valid AND bid>0 AND ask>0 AND ask<1
          AND (ask-bid)>=0 AND (ask-bid)<=0.05
          AND minutes_to_tip>10 AND minutes_to_tip<=120
          AND game_start_utc IS NOT NULL
          AND CAST(timezone('America/New_York',
                CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) <= '{MAX_DATE}'
          AND CAST(timezone('America/New_York',
                CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) >= '{MIN_DATE}'
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["sd"] = pd.to_datetime(df["sd"]).dt.strftime("%Y-%m-%d")
    df = df[~df["sd"].isin(NOV_EXCL)].copy()
    # keep only snapshots carrying the game's fullest ticker set, then pick the
    # one closest to 60 minutes-to-tip so every ticker of a game shares one clock
    cnt = df.groupby(["game_key", "snapshot_id"]).size().rename("nrows").reset_index()
    df = df.merge(cnt, on=["game_key", "snapshot_id"], how="left")
    mx = df.groupby("game_key")["nrows"].transform("max")
    df = df[df["nrows"] == mx].copy()
    df["dist60"] = (df["minutes_to_tip"] - 60.0).abs()
    df = df.sort_values(["game_key", "dist60", "minutes_to_tip", "snapshot_id"])
    sel = df.drop_duplicates("game_key", keep="first")[["game_key", "snapshot_id"]]
    df = df.merge(sel, on=["game_key", "snapshot_id"], how="inner")
    df = df.sort_values(["game_key", "ticker"]).reset_index(drop=True)
    return df


def _norm_name(s):
    s = str(s).lower()
    s = re.sub(r"[^a-z0-9 ]+", " ", s)
    s = re.sub(r"\s+wins$", "", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def load_ncaab_ml_titles():
    """Distinct NCAAB moneyline (game_key, kalshi_title, ticker, ET slate date).

    Pulled from ALL snapshots (not just the entry snapshot) so every game has
    both team titles available for the name match against data/cbb/games.
    """
    con = duckdb.connect()
    q = f"""
        SELECT DISTINCT game_key, ticker, kalshi_title,
               CAST(timezone('America/New_York',
                     CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS sd
        FROM read_parquet('{SNAP_GLOB}')
        WHERE sport='NCAAB' AND market_type='moneyline' AND side='yes'
          AND kalshi_title IS NOT NULL AND game_start_utc IS NOT NULL
          AND CAST(timezone('America/New_York',
                CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) <= '{MAX_DATE}'
          AND CAST(timezone('America/New_York',
                CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) >= '{MIN_DATE}'
    """
    df = con.execute(q).fetchdf()
    con.close()
    df["sd"] = pd.to_datetime(df["sd"]).dt.strftime("%Y-%m-%d")
    df = df[~df["sd"].isin(NOV_EXCL)].copy()
    df["team"] = [str(t).split("-")[-1] for t in df["ticker"]]
    return df[["game_key", "sd", "kalshi_title", "team"]].drop_duplicates()


def build_ncaab_scores(df, ml_titles):
    """{game_key: {kalshi_team_code: (own_score, opp_score)}} via ML-title match
    against data/cbb/games on the ET slate date (fbq487 build_f3_outcomes pattern).
    """
    g = pd.read_parquet(CBB_GAMES)
    g = g[(g["season"] == 2027) & g["start_utc"].notna() &
          g["home_score"].notna() & g["away_score"].notna()].copy()
    g["sd"] = (pd.to_datetime(g["start_utc"], utc=True)
               .dt.tz_convert(ET).dt.strftime("%Y-%m-%d"))
    g["hkeys"] = [{_norm_name(v) for v in (r.home_abbr, r.home_name, r.home_display)}
                  for r in g.itertuples()]
    g["akeys"] = [{_norm_name(v) for v in (r.away_abbr, r.away_name, r.away_display)}
                  for r in g.itertuples()]
    by_date = {d: x[["home_score", "away_score", "hkeys", "akeys"]]
               for d, x in g.groupby("sd")}

    codes = (df[df["sport"] == "NCAAB"].groupby("game_key")["team"]
             .apply(lambda s: sorted({str(t) for t in s if str(t)})))

    out = {}
    for gk, grp in ml_titles.groupby("game_key"):
        sd = str(grp["sd"].iloc[0])
        cand = by_date.get(sd)
        if cand is None:
            continue
        side = {}
        matched = None
        for r in grp.itertuples():
            nm = _norm_name(r.kalshi_title)
            if not nm:
                continue
            hit = None
            for j, row in enumerate(cand.itertuples(index=False)):
                if nm in row.hkeys:
                    hit = ("H", row); break
                if nm in row.akeys:
                    hit = ("A", row); break
            if hit is None:
                continue
            side_pos, row = hit
            matched = row
            side[str(r.team)] = ((float(row.home_score), float(row.away_score))
                                 if side_pos == "H"
                                 else (float(row.away_score), float(row.home_score)))
        if matched is None:
            continue
        c = codes.get(gk, [])
        if len(side) == 1 and len(c) == 2:
            done = next(iter(side))
            other = [x for x in c if x != done]
            if other:
                a, b = side[done]
                side[other[0]] = (b, a)
        if len(side) == 2:
            out[gk] = side
    return out


def grade_from_scores(mp, market_type, team, line):
    if not mp:
        return np.nan
    if market_type == "moneyline":
        sc = mp.get(str(team))
        if sc is None:
            return np.nan
        if sc[0] > sc[1]:
            return 1.0
        if sc[0] < sc[1]:
            return 0.0
        return np.nan
    if market_type == "spread":
        sc = mp.get(str(team))
        if sc is None or not np.isfinite(pd.to_numeric(line, errors="coerce")):
            return np.nan
        return 1.0 if (sc[0] - sc[1]) > float(line) else 0.0
    if market_type == "total":
        if len(mp) < 2 or not np.isfinite(pd.to_numeric(line, errors="coerce")):
            return np.nan
        vals = list(mp.values())
        tot = vals[0][0] + vals[1][0]
        return 1.0 if tot > float(line) else 0.0
    return np.nan



def add_ladder_fields(df):
    df = df.copy()
    df["line_num"] = pd.to_numeric(df["line"], errors="coerce")
    df["team"] = ""
    sp = df["market_type"] == "spread"
    ml = df["market_type"] == "moneyline"
    df.loc[sp, "team"] = [re.sub(r"\d+$", "", str(t).split("-")[-1])
                          for t in df.loc[sp, "ticker"]]
    df.loc[ml, "team"] = [str(t).split("-")[-1] for t in df.loc[ml, "ticker"]]

    rank = pd.to_numeric(df["main_line_rank"], errors="coerce")
    df["bucket"] = np.where(rank.isna(), "far",
                             np.where(rank <= 1, "main",
                                      np.where(rank <= 5, "near", "far")))
    df.loc[ml, "bucket"] = "main"           # moneyline has no ladder
    df["is_main"] = df["bucket"] == "main"

    depth = np.zeros(len(df), dtype=int)
    for _, idx in df.groupby(["game_key", "market_type", "team"], sort=False).groups.items():
        idx = np.asarray(idx)
        sub = df.loc[idx]
        if sub["market_type"].iloc[0] == "moneyline":
            continue
        lines = sorted(sub["line_num"].dropna().unique())
        if len(lines) < 2:
            continue
        # reference = the sub-team rung whose rank is smallest (or closest to 0.5)
        r = pd.to_numeric(sub["main_line_rank"], errors="coerce").to_numpy(float)
        if np.isfinite(r).any():
            ref_line = float(sub["line_num"].to_numpy(float)[int(np.nanargmin(r))])
        else:
            mid = (sub["yes_bid"].astype(float).to_numpy() +
                   sub["yes_ask"].astype(float).to_numpy()) / 2.0
            ref_line = float(sub["line_num"].to_numpy(float)[int(np.argmin(np.abs(mid - 0.5)))])
        try:
            mi = lines.index(ref_line)
        except ValueError:
            mi = int(np.argmin([abs(l - ref_line) for l in lines]))
        for i, l in zip(idx, sub["line_num"].to_numpy(float)):
            try:
                li = lines.index(float(l))
            except (ValueError, TypeError):
                continue
            depth[i] = int(abs(li - mi))
    df["depth"] = depth
    return df


def ladder_prob(L, sigma, anchor_line, anchor_p):
    if not np.isfinite(sigma) or sigma <= 0 or not np.isfinite(L):
        return np.nan
    p = min(max(float(anchor_p), 0.03), 0.97)
    mu = anchor_line - sigma * norm_ppf(1.0 - p)
    return float(min(max(1.0 - norm_cdf((L - mu) / sigma), 1e-4), 1 - 1e-4))


def fit_sigma_kalshi(sub, anchor_line, anchor_p, sigma_hist):
    L = sub["line_num"].to_numpy(float)
    mid = ((sub["yes_bid"].astype(float) + sub["yes_ask"].astype(float)) / 2.0).to_numpy(float)
    ok = np.isfinite(L) & np.isfinite(mid)
    if ok.sum() < 4 or not np.isfinite(anchor_line) or not np.isfinite(anchor_p):
        return np.nan
    L, mid = L[ok], mid[ok]
    p0 = min(max(float(anchor_p), 0.03), 0.97)
    base = sigma_hist if (np.isfinite(sigma_hist) and sigma_hist > 0) else 5.0
    lo, hi = max(0.4, 0.3 * base), max(3.0 * base, 0.3 * base + 2.0)
    best, best_sse = np.nan, np.inf
    for s in np.arange(lo, hi, max(0.02, (hi - lo) / 300.0)):
        mu = anchor_line - s * norm_ppf(1.0 - p0)
        pred = 1.0 - norm_cdf((L - mu) / s)
        sse = float(np.sum((pred - mid) ** 2))
        if sse < best_sse:
            best_sse, best = sse, float(s)
    return best


def main():
    WORK.mkdir(parents=True, exist_ok=True)
    print("fitting sigma_hist ...")
    sigma = fit_sigma_pro()
    (WORK / "sigma_fit.json").write_text(json.dumps(sigma, indent=1))

    print("loading entry rows ...")
    df = load_entry_rows()
    print("  games with an entry snapshot:", len(df))
    df = add_ladder_fields(df)

    print("grading outcomes ...")
    res_map = load_results_map()
    scores = load_box_scores()
    ml_titles = load_ncaab_ml_titles()
    ncaab_scores = build_ncaab_scores(df, ml_titles)
    pairs = {}
    for r in df[["sport", "game_key", "sd"]].drop_duplicates().itertuples(index=False):
        pairs[(r.sport, r.game_key)] = (
            parse_game_key(r.sport, r.game_key) if r.sport in SPORT_CODE else None)
    yv = []
    ysrc = []
    for r in df.itertuples(index=False):
        if r.sport == "NCAAB":
            mp = ncaab_scores.get(r.game_key)
            if mp:
                yv.append(grade_from_scores(mp, r.market_type, r.team, r.line))
                ysrc.append("cbb")
            else:
                yv.append(res_map.get(r.ticker, np.nan))
                ysrc.append("results")
            continue
        pair = pairs.get((r.sport, r.game_key))
        if pair is None:
            yv.append(np.nan)
            ysrc.append("none")
        else:
            yv.append(grade_ticker(r.sport, r.market_type, r.team, r.line, r.sd,
                                   pair, scores, r.ticker))
            ysrc.append("box")
    df["y"] = np.array(yv, dtype=float)
    df["y_source"] = ysrc

    # NCAAB settlement cross-check: cbb-score grading vs results.jsonl
    ncaab_xcheck = dict(compared=0, agree=0, agreement=None)
    try:
        both = df[(df["sport"] == "NCAAB") & (df["y_source"] == "cbb") &
                  df["y"].notna()].copy()
        both["y_res"] = [res_map.get(t, np.nan) for t in both["ticker"]]
        both = both[both["y_res"].notna()]
        ncaab_xcheck = dict(
            compared=int(len(both)),
            agree=int((both["y"] == both["y_res"]).sum()),
            agreement=float((both["y"] == both["y_res"]).mean()) if len(both) else None,
        )
    except Exception as e:
        ncaab_xcheck = {"error": str(e)}

    # cross-check totals against panel_games where both exist
    xcheck = dict(games_compared=0, total_score_agree=0, agreement=None)
    try:
        pg = pd.read_parquet(PANEL_GAMES).set_index(["sport", "game_key"])
        agree = tot = 0
        for r in df[df["sport"].isin(["NBA", "NHL", "NFL"])].drop_duplicates(
                ["sport", "game_key"]).itertuples(index=False):
            if (r.sport, r.game_key) not in pg.index:
                continue
            pair = pairs.get((r.sport, r.game_key))
            if pair is None:
                continue
            sc = lookup_scores(scores, r.sport, r.sd, pair)
            if not sc:
                continue
            tot += 1
            if abs(sum(sc.values()) - float(pg.loc[(r.sport, r.game_key), "total_score"])) < 1e-6:
                agree += 1
        xcheck = dict(games_compared=tot, total_score_agree=agree,
                      agreement=(agree / tot if tot else None))
    except Exception as e:
        xcheck = {"error": str(e)}

    print("anchoring ladder model ...")
    sigma_hist_map = {k: v.get("sigma_margin") for k, v in sigma.items()
                      if isinstance(v, dict)}
    sigma_tot_map = {k: v.get("sigma_total") for k, v in sigma.items()
                     if isinstance(v, dict)}
    mp_hist = np.full(len(df), np.nan)
    sig_k = np.full(len(df), np.nan)
    df["_i"] = np.arange(len(df))
    for (gk, mt), grp in df.groupby(["game_key", "market_type"], sort=False):
        sp = grp["sport"].iloc[0]
        if mt == "moneyline":
            continue
        r = pd.to_numeric(grp["main_line_rank"], errors="coerce").to_numpy(float)
        if not np.isfinite(r).any():
            continue
        a = grp.iloc[int(np.nanargmin(r))]
        anchor_line = float(a["line_num"])
        anchor_p = (float(a["yes_bid"]) + float(a["yes_ask"])) / 2.0
        sh = (sigma_tot_map if mt == "total" else sigma_hist_map).get(sp)
        sh = float(sh) if sh is not None and np.isfinite(sh) else np.nan
        sk = fit_sigma_kalshi(grp, anchor_line, anchor_p, sh)
        owner = str(a["team"])
        p0 = min(max(anchor_p, 0.03), 0.97)
        mu_owner = anchor_line - (sh * norm_ppf(1.0 - p0) if np.isfinite(sh) else np.nan)
        idxs = grp["_i"].to_numpy()
        teams = grp["team"].to_numpy()
        lines = grp["line_num"].to_numpy(float)
        for i, team, L in zip(idxs, teams, lines):
            sig_k[i] = sk
            if not np.isfinite(sh) or not np.isfinite(L):
                continue
            if mt == "total":
                mp_hist[i] = ladder_prob(L, sh, anchor_line, anchor_p)
            else:
                mu = mu_owner if str(team) == owner else -mu_owner
                mp_hist[i] = float(min(max(1.0 - norm_cdf((L - mu) / sh), 1e-4),
                                       1 - 1e-4))
    df["model_p_hist"] = mp_hist
    df["sigma_kalshi"] = sig_k
    df["sigma_hist"] = [
        float((sigma_tot_map if mt == "total" else sigma_hist_map).get(sp, np.nan))
        for sp, mt in zip(df["sport"], df["market_type"])]
    df["sigma_ratio"] = df["sigma_kalshi"] / df["sigma_hist"]

    gen = pd.to_datetime(df["model_generated_utc"], errors="coerce", utc=True)
    snap = pd.to_datetime(df["snapshot_ts_utc"], errors="coerce", utc=True)
    ok_live = (df["model_status"].astype(str) == "ok") & df["model_p"].notna() & \
              gen.notna() & snap.notna() & (gen <= snap)
    df["model_p_log"] = pd.to_numeric(df["model_p"], errors="coerce").where(ok_live)
    df["live_model_ok"] = ok_live

    keep = ["ticker", "series", "sport", "market_type", "game_key", "sd",
            "line", "line_num", "team", "depth", "bucket", "is_main",
            "bid", "ask", "yes_bid", "yes_ask", "no_bid", "no_ask", "spread",
            "minutes_to_tip", "snapshot_id", "snapshot_ts_utc", "main_line_rank",
            "y", "y_source", "model_p_hist", "sigma_kalshi", "sigma_hist", "sigma_ratio",
            "model_p_log", "live_model_ok", "model_status"]
    out = df[keep].sort_values(["sd", "sport", "game_key", "market_type",
                                "main_line_rank"]).reset_index(drop=True)
    path = WORK / "entry_panel.parquet"
    out.to_parquet(path, index=False)

    meta = dict(
        rows=int(len(out)), games=int(out["game_key"].nunique()),
        dates=int(out["sd"].nunique()), date_min=str(out["sd"].min()),
        date_max=str(out["sd"].max()),
        by_sport=out.groupby("sport").agg(rows=("ticker", "size"),
                                          games=("game_key", "nunique"),
                                          dates=("sd", "nunique")).to_dict("index"),
        by_market=out.groupby("market_type").agg(
            rows=("ticker", "size"), games=("game_key", "nunique")).to_dict("index"),
        by_bucket=out.groupby("bucket").agg(
            rows=("ticker", "size"), games=("game_key", "nunique")).to_dict("index"),
        y_coverage={sp: dict(n=int(g["y"].notna().sum()),
                             cov=round(float(g["y"].notna().mean()), 4))
                    for sp, g in out.groupby("sport")},
        y_coverage_sport_market={
            f"{sp}|{mt}": dict(n=int(len(g)), y=int(g["y"].notna().sum()),
                               cov=round(float(g["y"].notna().mean()), 4))
            for (sp, mt), g in out.groupby(["sport", "market_type"])},
        model_p_hist_coverage=round(float(out["model_p_hist"].notna().mean()), 4),
        sigma_ratio_coverage=round(float(out["sigma_ratio"].notna().mean()), 4),
        panel_games_total_score_crosscheck=xcheck,
        unparsed_game_keys=sorted([gk for (sp, gk), v in pairs.items()
                                   if sp != "NCAAB" and v is None]),
        ncaab_settlement_crosscheck=ncaab_xcheck,
        y_source_counts=out["y_source"].value_counts().to_dict(),
        sigma_fit={k: v for k, v in sigma.items()},
        entry_rule=("one snapshot per game: minutes_to_tip in (10,120] closest to 60; "
                    "side=yes rows only; real Kalshi yes/no bid/ask; spread <= 5c"),
        leakage_guards=dict(
            max_slate_date=str(out["sd"].max()), holdout_max_date=MAX_DATE,
            sigma_fit_cutoff=FIT_CUTOFF,
            live_model_requires_generated_le_snapshot=True,
            n_live_model_ok=int(df["live_model_ok"].sum()),
            synthetic_ask_used=False,
            nov_28_29_excluded=True),
    )
    (WORK / "panel_meta.json").write_text(json.dumps(meta, indent=1, default=str))
    print(json.dumps({k: meta[k] for k in
                      ["rows", "games", "dates", "date_min", "date_max",
                       "by_bucket", "y_coverage", "model_p_hist_coverage",
                       "sigma_ratio_coverage"]}, indent=1, default=str))
    print("xcheck:", xcheck)
    print("wrote", path, path.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
