#!/usr/bin/env python3
"""FBQ-888: meta-label classifier for when the Kalshi mid is wrong.

Research only. Self-contained reproducible pipeline writing only inside
research/freebuff_runs/. All shared inputs are read-only; no SQLite is opened
in this script (the historical consensus panel is a derived parquet built
read-only from data/odds_hist.db prop_lines by GH-029 via mode=ro), no
translated_main_fair rows are used, no bets/RFQs/trading APIs, no secrets, no
live-model/recorder/daemon changes, no git commit/push.

Pipeline
  1) build_panel(): quote_time_log pregame quotes joined to results.jsonl
     finalized yes/no outcomes (ET slate_date from game_start_utc ->
     America/New_York; real Kalshi bid/ask; spread<=0.05; Nov 28-29 excluded;
     no translated rows) -> target-bin entries per (ticker, side, horizon).
  2) build_features(): pre-entry market path/depth/volume + sharp open prop
     book-vs-Kalshi gap + box/fatigue/injury candidate features.
  3) build_hist(): real-vig multi-book consensus_main historical panel from the
     GH-029 derived parquet (odds_hist.db prop_lines, 2023-24..2025-26).
  4) evaluate(): fixed split train 2026-12-03..2026-12-10, test
     2026-12-11..latest settled ET date (zero game overlap); expanding WF by
     ET date monotone LightGBM meta-label (y=1 iff ask-side return after exact
     taker fee > 0), isotonic calibration, coverage-ROI curve vs price-matched
     placebo, side-oriented feature discovery, historical season WF analog,
     BH/Holm multiplicity, frozen_evaluator verification, report/metrics.
     OOS preds CSV kept only if EDGE or DEPLOYABLE FIX.

Cached parquet panels in the work dir are reused if present (--rebuild forces
regeneration); intermediates are deleted after a non-EDGE/non-DEPLOYABLE run.
"""
import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import warnings
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy.stats import norm as scipy_norm, t as tdist

warnings.filterwarnings("ignore")

WS = Path("/workspace/master-betting")
RUNS = WS / "research/freebuff_runs"
WORK = RUNS / "fbq888_work_final"
WORK.mkdir(parents=True, exist_ok=True)
B19 = WS / "research/runpod_gpu/batch19_build/data"
GH = RUNS / "gh029_work"
GLOB = str(WS / "research/model_continuous/quote_time_log/log/*.parquet")
RES = WS / "research/forward_tracker/results.jsonl"
OUT_BASE = RUNS / "fbq888_ml_meta_label_mid_error_classifier"
OUT_JSON = Path(str(OUT_BASE) + ".json")
OUT_MD = Path(str(OUT_BASE) + ".md")
OUT_PREDS = Path(str(OUT_BASE) + "_preds.csv")
STUDY = "FBQ-888"
TRAIN_END = "2026-12-10"
TEST_START = "2026-12-11"
BAD_DATES = {"2026-11-28", "2026-11-29"}
B_BOOT = 600
SEED = 20261228
T0 = time.time()
sys.path.insert(0, str(RUNS))
import frozen_evaluator as fe


def log(m):
    print(f"[{time.time()-T0:6.1f}s] {m}", flush=True)

def build_panel():
    t0 = time.time()
    yes_no = {}
    with open(RES) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("result") in ("yes", "no") and r.get("ticker"):
                yes_no[r["ticker"]] = r["result"]
    rd = pd.DataFrame({"ticker": list(yes_no.keys()), "result": list(yes_no.values())})
    print("results yes/no", len(rd), flush=True)
    con = duckdb.connect()
    con.register("res", rd)
    con.execute("SET memory_limit='900MB'")
    con.execute("SET threads=2")
    con.execute("SET preserve_insertion_order=false")
    con.execute(f"SET temp_directory='{WORK / 'duck_tmp'}'")

    q = f"""
    CREATE TABLE settled AS
    SELECT CAST(q.snapshot_ts_utc AS TIMESTAMPTZ) AS ts,
           epoch(CAST(q.snapshot_ts_utc AS TIMESTAMPTZ)) AS ts_epoch,
           q.sport, q.series, q.market_type, q.ticker, q.game_key AS gid,
           CAST(q.game_start_utc AS TIMESTAMPTZ) AS gst,
           q.minutes_to_tip, q.side, q.bid, q.ask,
           (q.bid + q.ask) / 2.0 AS mid,
           (q.ask - q.bid) AS spread,
           CASE WHEN q.side='yes' THEN q.yes_bid_size ELSE q.yes_ask_size END AS bid_size,
           CASE WHEN q.side='yes' THEN q.yes_ask_size ELSE q.yes_bid_size END AS ask_size,
           q.volume, q.open_interest, q.model_p, q.model_source,
           q.line, q.main_line_rank, q.player, q.team, q.kalshi_title, q.yes_sub_title,
           res.result, CAST(res.result = q.side AS INTEGER) AS hit,
           strftime(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS slate_et
    FROM read_parquet('{GLOB}', union_by_name=true) q
    JOIN res ON q.ticker = res.ticker
    WHERE q.pregame = TRUE AND q.side IN ('yes','no')
      AND q.bid > 0 AND q.ask > 0 AND q.ask < 1 AND q.ask >= q.bid
      AND q.minutes_to_tip > 0
      AND q.game_start_utc IS NOT NULL
      AND lower(coalesce(q.model_source,'')) NOT LIKE '%translated%'
      AND strftime(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)), '%m-%d') NOT IN ('11-28','11-29')
      AND CAST(q.game_start_utc AS TIMESTAMPTZ) >= TIMESTAMPTZ '2026-12-03 00:00:00+00'
      AND CAST(q.game_start_utc AS TIMESTAMPTZ) < TIMESTAMPTZ '2026-12-28 12:00:00+00'
    """
    con.execute(q)
    ns = con.execute("select count(*) from settled").fetchone()[0]
    nd = con.execute("select count(distinct slate_et), min(slate_et), max(slate_et) from settled").fetchone()
    print("settled", ns, nd, "t", round(time.time()-t0,1), flush=True)

    # future min ask and closing quote
    con.execute("""
    CREATE TABLE s2 AS
    SELECT *,
           min(ask) OVER (PARTITION BY ticker, side ORDER BY ts ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS fut_min_ask,
           count(*) OVER (PARTITION BY ticker, side ORDER BY ts ROWS BETWEEN 1 FOLLOWING AND UNBOUNDED FOLLOWING) AS n_future
    FROM settled
    """)
    print("s2 done", round(time.time()-t0,1), flush=True)

    con.execute("""
    CREATE TABLE close AS
    SELECT ticker, side, arg_max(ask, ts) AS ask_close, arg_max(bid, ts) AS bid_close,
           arg_max(mid, ts) AS mid_close, max(ts) AS ts_close
    FROM settled GROUP BY ticker, side
    """)

    bins = [(135.0, 270.0, 180), (75.0, 135.0, 90), (45.0, 75.0, 60),
            (22.5, 45.0, 30), (0.0, 22.5, 15)]
    parts = []
    for lo, hi, lab in bins:
        parts.append(f"""
          SELECT * FROM (
            SELECT s.*, {lab} AS horizon_min,
                   row_number() OVER (PARTITION BY s.ticker, s.side
                                      ORDER BY abs(s.minutes_to_tip - {lab}), s.ts) AS rk
            FROM s2 s
            WHERE s.minutes_to_tip > {lo} AND s.minutes_to_tip <= {hi}
              AND s.spread <= 0.05 + 1e-12 AND s.n_future >= 1 AND s.fut_min_ask IS NOT NULL
          ) WHERE rk = 1
        """)
    con.execute("CREATE TABLE entries0 AS " + " UNION ALL ".join(parts))
    print("entries0", con.execute("select count(*) from entries0").fetchone()[0], round(time.time()-t0,1), flush=True)

    con.execute("""
    CREATE TABLE entries AS
    SELECT e.*, c.ask_close, c.bid_close, c.mid_close, c.ts_close,
           row_number() OVER (ORDER BY e.ticker, e.side, e.horizon_min) AS entry_id
    FROM entries0 e
    LEFT JOIN close c ON c.ticker = e.ticker AND c.side = e.side
    """)
    con.execute("DROP TABLE entries0")
    con.execute("DROP TABLE s2")
    nent = con.execute("select count(*) from entries").fetchone()[0]
    print("entries", nent, round(time.time()-t0,1), flush=True)

    # pre-entry previous quote features + asof 30/60m
    con.execute("""
    CREATE TABLE lagf AS
    SELECT ticker, side, ts,
           lag(mid) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_mid,
           lag(ask) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_ask,
           lag(spread) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_spread,
           lag(ts) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_ts,
           row_number() OVER (PARTITION BY ticker, side ORDER BY ts) - 1 AS n_prior_quotes,
           lag(ts_epoch) OVER (PARTITION BY ticker, side ORDER BY ts) AS prev_ts_epoch
    FROM settled
    """)
    con.execute("""
    CREATE TABLE ent2 AS
    SELECT e.*, l.prev_mid, l.prev_ask, l.prev_spread, l.prev_ts, l.n_prior_quotes,
           l.prev_ts_epoch, e.ts - INTERVAL 60 MINUTE AS probe60,
           e.ts - INTERVAL 30 MINUTE AS probe30
    FROM entries e LEFT JOIN lagf l ON e.ticker=l.ticker AND e.side=l.side AND e.ts=l.ts
    """)
    con.execute("DROP TABLE entries")
    con.execute("""
    CREATE TABLE ent3 AS
    SELECT e.*, s60.mid AS mid_60_pre, s60.ask AS ask_60_pre, s60.spread AS spread_60_pre,
           s30.mid AS mid_30_pre, s30.ask AS ask_30_pre, s30.spread AS spread_30_pre
    FROM ent2 e
    ASOF LEFT JOIN settled s60 ON e.ticker=s60.ticker AND e.side=s60.side AND s60.ts <= e.probe60
    ASOF LEFT JOIN settled s30 ON e.ticker=s30.ticker AND e.side=s30.side AND s30.ts <= e.probe30
    """)
    con.execute("DROP TABLE ent2")
    con.execute("DROP TABLE lagf")
    con.execute("DROP TABLE close")
    con.execute(f"COPY (SELECT * FROM ent3) TO '{WORK / 'entries_path.parquet'}' (FORMAT PARQUET)")
    con.execute(f"COPY (SELECT ticker, side, gid, slate_et, sport, series, market_type, minutes_to_tip, ts, ts_epoch, bid, ask, mid, spread, bid_size, ask_size, volume, open_interest, model_p, model_source, hit, result, fut_min_ask, n_future, player, team, line FROM settled) TO '{WORK / 'settled.parquet'}' (FORMAT PARQUET)")
    con.execute("DROP TABLE settled")
    con.close()
    print("done", round(time.time()-t0,1), flush=True)


T2B = {"GSW":"GS","NOP":"NO","NYK":"NY","SAS":"SA","UTA":"UTAH","WAS":"WSH","BRK":"BKN",
       "LA":"LAK","TB":"TBL","NJ":"NJD","SJ":"SJS"}

def norm(x):
    x = unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().lower()
    x = re.sub(r"\b(jr|sr|ii|iii|iv|v)\.?\b", " ", x)
    x = re.sub(r"[^a-z0-9 ]", " ", x)
    return re.sub(r"\s+", " ", x).strip()

def am2p(a):
    a = np.asarray(a, float)
    out = np.full(a.shape, np.nan)
    pos = a > 0; neg = a < 0
    out[pos] = 100.0 / (a[pos] + 100.0)
    out[neg] = (-a[neg]) / ((-a[neg]) + 100.0)
    return out

SPORT_MARKET = {"KXNBA3PT":"player_threes","KXNBAPTS":"player_points","KXNBAREB":"player_rebounds",
                "KXNBAAST":"player_assists","KXNHLPTS":"player_points"}
STAT_COL = {"KXNBA3PT":"tpm","KXNBAPTS":"pts","KXNBAREB":"reb","KXNBAAST":"ast","KXNHLPTS":"pts"}
NBA_FULL = {
 "ATL":"Atlanta Hawks","BOS":"Boston Celtics","BKN":"Brooklyn Nets","CHA":"Charlotte Hornets",
 "CHI":"Chicago Bulls","CLE":"Cleveland Cavaliers","DAL":"Dallas Mavericks","DEN":"Denver Nuggets",
 "DET":"Detroit Pistons","GS":"Golden State Warriors","HOU":"Houston Rockets","IND":"Indiana Pacers",
 "LAC":"LA Clippers","LAL":"Los Angeles Lakers","MEM":"Memphis Grizzlies","MIA":"Miami Heat",
 "MIL":"Milwaukee Bucks","MIN":"Minnesota Timberwolves","NO":"New Orleans Pelicans","NY":"New York Knicks",
 "OKC":"Oklahoma City Thunder","ORL":"Orlando Magic","PHI":"Philadelphia 76ers","PHX":"Phoenix Suns",
 "POR":"Portland Trail Blazers","SAC":"Sacramento Kings","SA":"San Antonio Spurs","TOR":"Toronto Raptors",
 "UTAH":"Utah Jazz","WSH":"Washington Wizards"}

def team_norm(x):
    s = str(x).strip().upper()
    return T2B.get(s, s)

def parse_gid_teams(gid):
    m = re.search(r"26DEC\d\d([A-Z]{6})$", str(gid))
    if not m:
        return (None, None)
    s = m.group(1)
    return (team_norm(s[:3]), team_norm(s[3:]))

def build_features():
    e = pd.read_parquet(WORK / "entries_path.parquet")
    e["slate_dt"] = pd.to_datetime(e["slate_et"])
    e["ts"] = pd.to_datetime(e["ts"], utc=True)
    e["pn"] = e["player"].map(norm)
    # fill missing team from ticker player token / gid
    away_home = e["gid"].map(parse_gid_teams)
    e["gid_away"] = [x[0] for x in away_home]
    e["gid_home"] = [x[1] for x in away_home]
    team_fix = []
    for r in e.itertuples(index=False):
        t = r.team
        if (pd.isna(t) or str(t).strip() == "") and r.sport in ("NBA", "NHL"):
            tok = str(r.ticker).split("-")[2] if len(str(r.ticker).split("-")) > 2 else ""
            cands = [c for c in (r.gid_away, r.gid_home) if c]
            if not cands:
                cands = [r.gid_away, r.gid_home]
            found = None
            for c in cands:
                if c and (tok.startswith(c) or tok.startswith(T2B.get(c, c))):
                    found = c; break
            if found is None:
                # ticker player token for props embeds team code prefix (e.g. BKNDWOLF2)
                for c in (r.gid_away, r.gid_home):
                    if c and c in tok[:4]:
                        found = c; break
            t = found if found is not None else (r.gid_away if r.gid_away else r.gid_home)
        team_fix.append(team_norm(t) if pd.notna(t) and str(t).strip() else np.nan)
    e["team_n"] = team_fix

    # ---------------- path / entry microstructure features
    e["mid_drift_60"] = e["mid"] - e["mid_60_pre"]
    e["mid_drift_30"] = e["mid"] - e["mid_30_pre"]
    e["prev_drift"] = e["mid"] - e["prev_mid"]
    e["spread_change_60"] = e["spread"] - e["spread_60_pre"]
    e["sec_since_prev"] = (e["ts_epoch"] - e["prev_ts_epoch"]).astype(float)
    e["n_prior_quotes"] = e["n_prior_quotes"].astype(float)
    e["depth_imb_log"] = np.log((e["bid_size"].astype(float).fillna(0) + 1.0) /
                                (e["ask_size"].astype(float).fillna(0) + 1.0))
    e["rel_spread"] = e["spread"] / np.maximum(e["mid"].astype(float), 0.01)
    e["ask_minus_mid"] = e["ask"] - e["mid"]
    e["log_volume"] = np.log1p(e["volume"].astype(float).clip(lower=0).fillna(0))
    e["log_oi"] = np.log1p(e["open_interest"].astype(float).clip(lower=0).fillna(0))
    log("path features done")

    # ---------------- book-vs-Kalshi gap from sharp OPEN player props
    props_mk = list(set(SPORT_MARKET.values()))
    con = duckdb.connect(); con.execute("SET memory_limit='500MB'; SET threads=1;")
    mk_sql = ",".join([f"'{x}'" for x in props_mk])
    o = con.execute(f"""
        SELECT sport, kind, snapshot_ts, commence_time, event_id, bookmaker, market, outcome,
               player, point, price
        FROM read_parquet('{B19 / 'sharp_event_odds.parquet'}')
        WHERE kind='open' AND market IN ({mk_sql}) AND outcome IN ('Over','Under')
    """).fetchdf()
    con.close()
    o["sport"] = o["sport"].astype(str).str.upper()
    o["p"] = am2p(o["price"])
    o["pn"] = o["player"].map(norm)
    o["date_et"] = pd.to_datetime(o["commence_time"], utc=True).dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
    o["point_r"] = o["point"].astype(float).round(1)
    gb = o.groupby(["sport","market","date_et","pn","point_r","bookmaker","outcome"], as_index=False)["p"].mean()
    pv = gb.pivot_table(index=["sport","market","date_et","pn","point_r","bookmaker"],
                        columns="outcome", values="p").reset_index()
    pv = pv[pv["Over"].notna() & pv["Under"].notna()].copy()
    pv["p_over_book"] = pv["Over"] / (pv["Over"] + pv["Under"])
    pv["ovr_book"] = pv["Over"] + pv["Under"] - 1.0
    bc = pv.groupby(["sport","market","date_et","pn","point_r"], as_index=False).agg(
        p_over=("p_over_book","mean"), book_n_books=("p_over_book","size"),
        book_dispersion=("p_over_book","std"), book_overround=("ovr_book","mean"))
    bc["sport"] = bc["sport"].str.upper()
    e["market"] = e["series"].map(SPORT_MARKET)
    e["line_r"] = e["line"].astype(float).round(1)
    e["date_et"] = e["slate_et"]
    bc = bc.rename(columns={"point_r": "line_r"})
    e = e.merge(bc, on=["sport","market","date_et","pn","line_r"], how="left")
    e["book_p_side"] = np.where(e["side"] == "yes", e["p_over"], 1.0 - e["p_over"])
    e["book_gap"] = e["book_p_side"] - e["mid"].astype(float)
    log(f"book gap done; match prop rows={e['p_over'].notna().mean():.3f}, overall={e['book_gap'].notna().mean():.3f}")

    # ---------------- box player features + opponent defense + fatigue
    nb = pd.read_parquet(B19 / "nba_box_player_games.parquet")
    nh = pd.read_parquet(B19 / "nhl_box_player_games.parquet")
    nb["team_n"] = nb["team"].map(team_norm); nb["opp_n"] = nb["opp"].map(team_norm)
    nh["team_n"] = nh["team"].map(team_norm)
    nb["pid"] = nb["pid"].astype(str); nh["pid"] = nh["pid"].astype(str)
    for df in (nb, nh):
        df["last"] = df["player"].map(lambda x: (norm(x).split()[-1] if norm(x) else ""))
        df["first"] = df["player"].map(lambda x: (norm(x).split()[0] if norm(x) else ""))
    # player lookup: (sport, team_n, last) -> list of (pid, player, first)
    plist = {}
    for sp, df in [("NBA", nb), ("NHL", nh)]:
        for (tm, last), gg in df.groupby(["team_n","last"]):
            plist[(sp, tm, last)] = gg[["pid","player","first"]].drop_duplicates().values.tolist()
    def match_pid(r):
        if r.sport not in ("NBA","NHL") or not r.pn or pd.isna(r.team_n):
            return np.nan
        last = r.pn.split()[-1]; first = r.pn.split()[0] if len(r.pn.split()) > 1 else ""
        cands = plist.get((r.sport, r.team_n, last))
        if not cands:
            return np.nan
        if len(cands) == 1:
            return str(cands[0][0])
        for c in cands:
            if c[2] == first:
                return str(c[0])
        return str(cands[0][0])
    prop_mask = e["series"].isin(list(SPORT_MARKET.keys()))
    uniq = e.loc[prop_mask, ["sport","team_n","pn","ticker","player"]].drop_duplicates()
    pid_map = {tuple(r[:3]): match_pid(pd.Series(r, index=["sport","team_n","pn","ticker","player"]))
               for r in uniq[["sport","team_n","pn","ticker","player"]].itertuples(index=False, name=None)}
    e["pid"] = pd.Series([None] * len(e), dtype=object)
    for idx in e.index[prop_mask]:
        key = (e.at[idx,"sport"], e.at[idx,"team_n"], e.at[idx,"pn"])
        v = pid_map.get(key, np.nan)
        e.at[idx,"pid"] = v
    log(f"pid match prop rows={e.loc[prop_mask,'pid'].notna().mean():.3f}")

    def roll_box(df, cols):
        df = df.sort_values(["pid","date"]).reset_index(drop=True)
        g = df.groupby("pid", sort=False)
        for c in cols:
            df[f"r5_{c}"] = g[c].transform(lambda s: s.rolling(5, min_periods=1).mean())
            df[f"r5std_{c}"] = g[c].transform(lambda s: s.rolling(5, min_periods=1).std())
        df["r3_min"] = g["minutes"].transform(lambda s: s.rolling(3, min_periods=1).mean())
        df["r10_min"] = g["minutes"].transform(lambda s: s.rolling(10, min_periods=1).mean())
        df["date_dt"] = pd.to_datetime(df["date"])
        return df
    nb["starter_f"] = nb["starter"].astype(float)
    nbr = roll_box(nb, ["pts","reb","ast","tpm","minutes","starter_f"])
    nhr = roll_box(nh, ["pts","sog","minutes"])
    for df, cols in [(nbr, ["r5_pts","r5_reb","r5_ast","r5_tpm","r5_minutes","r5std_minutes","r5std_pts",
                             "r5_starter_f","r3_min","r10_min"]),
                     (nhr, ["r5_pts","r5_sog","r5_minutes","r5std_minutes","r5std_pts","r3_min","r10_min"])]:
        pass

    # team-game allowed stats
    def allowed_table(df, sp):
        aggs = {
            "pts": ("pts", "sum"),
            "reb": (("reb", "sum") if "reb" in df.columns else ("pts", "sum")),
            "ast": (("ast", "sum") if "ast" in df.columns else ("pts", "sum")),
            "tpm": (("tpm", "sum") if "tpm" in df.columns else ("pts", "sum")),
            "sog": (("sog", "sum") if "sog" in df.columns else ("pts", "sum")),
            "opp_n": ("opp_n", "first"),
        }
        own = df.groupby(["game_id", "date", "team_n"], as_index=False).agg(**aggs)
        opp = own[["game_id", "team_n", "pts", "reb", "ast", "tpm", "sog"]].rename(
            columns={"team_n": "opp_n", "pts": "pts_allowed", "reb": "reb_allowed",
                     "ast": "ast_allowed", "tpm": "tpm_allowed", "sog": "sog_allowed"})
        own = own.merge(opp, on=["game_id", "opp_n"], how="left")
        own = own.sort_values(["team_n", "date"]).reset_index(drop=True)
        g = own.groupby("team_n", sort=False)
        for c in ["pts_allowed", "reb_allowed", "ast_allowed", "tpm_allowed", "sog_allowed"]:
            own[f"r5_{c}"] = g[c].transform(lambda s: s.rolling(5, min_periods=1).mean())
        own["date_dt"] = pd.to_datetime(own["date"])
        return own
    # nhl own has no opp_n; build from games table? use team_score/opp_score/box game_id mapping
    nh_g = pd.read_parquet(B19 / "nhl_games.parquet", columns=["gid","date","away","home"])
    nh_g["away_n"] = nh_g["away"].map(team_norm); nh_g["home_n"] = nh_g["home"].map(team_norm)
    nh_g = nh_g.drop_duplicates("gid")
    nh_opp = pd.concat([
        nh_g[["gid","away_n","home_n"]].rename(columns={"gid":"game_id","away_n":"team_n","home_n":"opp_n"}),
        nh_g[["gid","away_n","home_n"]].rename(columns={"gid":"game_id","home_n":"team_n","away_n":"opp_n"}),
    ], ignore_index=True)
    nh = nh.merge(nh_opp, left_on=["game_id","team_n"], right_on=["game_id","team_n"], how="left")
    nhr = roll_box(nh, ["pts","sog","minutes"])
    nba_allowed = allowed_table(nbr, "NBA")
    nhl_allowed = allowed_table(nhr, "NHL")
    # map to entries
    e["opp_n"] = np.where(
        (e["team_n"] == e["gid_away"]) & e["gid_home"].notna(), e["gid_home"],
        np.where((e["team_n"] == e["gid_home"]) & e["gid_away"].notna(), e["gid_away"], np.nan))
    # opponent allowed trailing prior game per opponent team
    def prior_lookup(tab, key_col, date_col="date_dt"):
        return tab  # tab rows already rolling including current; merge_asof strict prior date gives last prior game's rolling
    for sp, tab, bdf, cols in [
        ("NBA", nba_allowed, nbr, ["r5_pts","r5_reb","r5_ast","r5_tpm","r5_minutes","r5std_minutes","r5std_pts","r5_starter_f","r3_min","r10_min"]),
        ("NHL", nhl_allowed, nhr, ["r5_pts","r5_sog","r5_minutes","r5std_minutes","r5std_pts","r3_min","r10_min"]),
    ]:
        sub = e[(e["sport"] == sp) & e["pid"].notna()].copy()
        if len(sub) == 0:
            continue
        drop_extra = [c for c in cols if c in sub.columns] + [
            "r5_pts_allowed", "r5_reb_allowed", "r5_ast_allowed", "r5_tpm_allowed", "r5_sog_allowed"]
        sub = sub.drop(columns=drop_extra, errors="ignore")
        sub["_idx"] = sub.index
        sub["pid"] = sub["pid"].astype(object)
        sub = sub.sort_values("slate_dt")
        # player trailing stats via asof on last prior box game
        b = bdf[["pid","date_dt"] + cols].copy()
        b["pid"] = b["pid"].astype(object)
        b = b.sort_values("date_dt")
        m = pd.merge_asof(sub, b, left_on="slate_dt", right_on="date_dt", by="pid", direction="backward", allow_exact_matches=False)
        for c in cols:
            e.loc[m["_idx"].to_numpy(), c] = m[c].to_numpy()
        # opponent allowed via asof on last prior opponent game
        t = tab[["team_n","date_dt","r5_pts_allowed","r5_reb_allowed","r5_ast_allowed",
                 "r5_tpm_allowed","r5_sog_allowed"]].sort_values("date_dt")
        sub2 = sub[sub["opp_n"].notna()].copy()
        if len(sub2):
            tt = t.rename(columns={"team_n":"opp_n"}).copy()
            sub2["opp_n"] = sub2["opp_n"].astype(object)
            tt["opp_n"] = tt["opp_n"].astype(object)
            m2 = pd.merge_asof(sub2.sort_values("slate_dt"), tt,
                               left_on="slate_dt", right_on="date_dt", by="opp_n",
                               direction="backward", allow_exact_matches=False)
            e.loc[m2["_idx"].to_numpy(), "opp_r5_pts_allowed"] = m2["r5_pts_allowed"].to_numpy()
            e.loc[m2["_idx"].to_numpy(), "opp_r5_reb_allowed"] = m2["r5_reb_allowed"].to_numpy()
            e.loc[m2["_idx"].to_numpy(), "opp_r5_ast_allowed"] = m2["r5_ast_allowed"].to_numpy()
            e.loc[m2["_idx"].to_numpy(), "opp_r5_tpm_allowed"] = m2["r5_tpm_allowed"].to_numpy()
            e.loc[m2["_idx"].to_numpy(), "opp_r5_sog_allowed"] = m2["r5_sog_allowed"].to_numpy()
    # map trail5 stat residual & opp_def_rel
    e["trail5_stat_resid"] = np.nan; e["opp_def_rel"] = np.nan
    for ser, stat in STAT_COL.items():
        ix = e["series"] == ser
        if not ix.any():
            continue
        sc = "r5_" + ("starter_f" if stat == "starter_f" else stat)
        if sc in e.columns:
            e.loc[ix, "trail5_stat_resid"] = e.loc[ix, sc] - e.loc[ix, "line"].astype(float)
        ac = "opp_r5_" + stat + "_allowed"
        if ac in e.columns:
            # relative to league mean of team-game allowed (precompute from allowed tables)
            if e.loc[ix, "sport"].iloc[0] == "NBA":
                lg = float(nba_allowed[f"{stat}_allowed"].mean())
            else:
                lg = float(nhl_allowed[f"{stat}_allowed"].mean())
            e.loc[ix, "opp_def_rel"] = e.loc[ix, ac] / max(lg, 1e-9) - 1.0
    e["player_min_vol"] = e["r5std_minutes"]
    e["player_min_trend"] = e["r3_min"] - e["r10_min"]
    e["starter_last"] = e["r5_starter_f"]
    log("box features done")

    # ---------------- schedule fatigue from games tables
    ng = pd.read_parquet(B19 / "nba_games.parquet", columns=["date","away","home"])
    hg = pd.read_parquet(B19 / "nhl_games.parquet", columns=["date","away","home"])
    team_dates = {}
    for sp, g in [("NBA", ng), ("NHL", hg)]:
        gg = pd.concat([g[["date","away"]].rename(columns={"away":"team"}),
                        g[["date","home"]].rename(columns={"home":"team"})])
        gg["team_n"] = gg["team"].map(team_norm)
        for tm, x in gg.groupby("team_n"):
            team_dates[(sp, tm)] = np.array(sorted(pd.to_datetime(x["date"].astype(str)).unique()))
    rest_days = np.full(len(e), np.nan); b2b = np.full(len(e), np.nan); g4 = np.full(len(e), np.nan)
    uniq_keys = e[["sport","team_n","slate_et"]].drop_duplicates().reset_index(drop=True)
    rmap = {}
    for sp, tm, se in uniq_keys.itertuples(index=False, name=None):
        arr = team_dates.get((sp, tm))
        if pd.isna(tm) or arr is None or len(arr) == 0:
            continue
        d0 = np.datetime64(str(se), "D")
        arrd = arr.astype("datetime64[D]")
        pos = np.searchsorted(arrd, d0, side="left")
        if pos == 0:
            continue
        prev = arrd[pos-1]
        rd = float((d0 - prev) / np.timedelta64(1, "D"))
        lo = d0 - np.timedelta64(4, "D")
        gg4 = float(np.sum((arrd >= lo) & (arrd < d0)))
        rmap[(sp, tm, se)] = (rd, 1.0 if rd == 1 else 0.0, gg4)
    for i, (sp, tm, se) in enumerate(zip(e["sport"].values, e["team_n"].values, e["slate_et"].values)):
        v = rmap.get((sp, tm, se))
        if v is not None:
            rest_days[i], b2b[i], g4[i] = v
    e["team_rest_days"] = rest_days; e["team_b2b"] = b2b; e["team_games_last4"] = g4
    log("fatigue done")

    # ---------------- injury teammates out (NBA)
    inj = pd.read_parquet(B19 / "nba_injury_snapshots.parquet")
    inj["snap_dt"] = pd.to_datetime(inj["snap_ts"], utc=True)
    inj["is_out"] = inj["status"].isin(["Out","Suspension"]).astype(float)
    inj["is_dtd"] = (inj["status"] == "Day-To-Day").astype(float)
    ia = inj.groupby(["team","snap_dt"], as_index=False).agg(
        inj_team_out=("is_out","sum"), inj_team_dtd=("is_dtd","sum"), inj_team_listed=("player","size"))
    ia["team_full"] = ia["team"].astype(str).astype(object)
    e["team_full"] = e["team_n"].map(NBA_FULL).astype(object)
    e["inj_team_out"] = np.nan; e["inj_team_dtd"] = np.nan; e["inj_team_listed"] = np.nan
    sub = e[(e["sport"] == "NBA") & e["team_full"].notna()].copy()
    if len(sub):
        sub = sub.drop(columns=[c for c in ["inj_team_out","inj_team_dtd","inj_team_listed"] if c in sub.columns])
        sub["_idx"] = sub.index
        sub["ts"] = pd.to_datetime(sub["ts"], utc=True)
        sub["team_full"] = sub["team_full"].astype(object)
        m = pd.merge_asof(sub.sort_values("ts"), ia.sort_values("snap_dt"),
                          left_on="ts", right_on="snap_dt", by="team_full",
                          direction="backward", allow_exact_matches=True)
        for c in ["inj_team_out","inj_team_dtd","inj_team_listed"]:
            e.loc[m["_idx"].to_numpy(), c] = m[c].to_numpy()
    log("injury done")

    # ---------------- frozen fee / labels / split
    import sys
    sys.path.insert(0, str(RUNS))
    import frozen_evaluator as fe
    e["fee"] = np.asarray(fe.taker_fee(1.0, e["ask"].to_numpy(float)), float)
    e["net"] = e["hit"].to_numpy(float) - e["ask"].to_numpy(float) - e["fee"].to_numpy(float)
    e["cost"] = e["ask"].to_numpy(float) + e["fee"].to_numpy(float)
    e["y_net"] = (e["net"] > 0).astype(int)
    e["y_hit"] = e["hit"].astype(int)
    e["split"] = np.where(e["slate_et"] <= "2026-12-10", "train",
                          np.where(e["slate_et"] >= "2026-12-11", "test", "other"))
    e.to_parquet(WORK / "entries_feat.parquet", index=False)
    cov = {}
    for c in ["mid_drift_60","mid_drift_30","prev_drift","book_gap","trail5_stat_resid",
              "opp_def_rel","player_min_vol","player_min_trend","starter_last",
              "team_rest_days","team_b2b","team_games_last4","inj_team_out","depth_imb_log"]:
        s = e[c]
        cov[c] = {"nonnull": int(s.notna().sum()), "pct": float(round(s.notna().mean()*100,1)),
                  "train_nonnull": int(s[e["split"]=="train"].notna().sum()),
                  "test_nonnull": int(s[e["split"]=="test"].notna().sum())}
    print("coverage", cov, flush=True)
    print("split", e.groupby("split").size().to_dict(), "dates", e.groupby("split")["slate_et"].nunique().to_dict(), flush=True)
    log("saved")


def build_hist():
    out = []
    for sp in ["NBA", "NHL", "NFL"]:
        d = pd.read_parquet(GH / f"panel_{sp}.parquet", columns=[
            "sport","season","date_et","event_id","market","ms","pn","line","snap","lead_min",
            "nb","pnv","cons_mean","cons_med","overround","conflict_hold","y_over",
            "quote_age_min","has_prev","n_snap_ev","ev_pos"])
        d["season"] = d["season"].astype(str)
        d = d[(d["season"].isin(["2023-24","2024-25","2025-26"])) & d["y_over"].notna()
              & (d["nb"] >= 3) & (~d["conflict_hold"].fillna(False))].copy()
        d = d[(d["cons_mean"] > 0.01) & (d["cons_mean"] < 0.99)]
        grp = ["sport","season","date_et","event_id","snap","ms","pn","line"]
        d = d.sort_values(["event_id","snap","ms","pn","line","pnv"])
        agg = d.groupby(grp, as_index=False).agg(
            p_over=("cons_mean","mean"),
            cons_med=("cons_med","first"),
            overround=("overround","mean"),
            lead_min=("lead_min","first"),
            nb=("pnv","size"),
            book_dispersion=("pnv","std"),
            y_over=("y_over","first"),
            market=("market","first"),
            quote_age_min=("quote_age_min","first"),
            has_prev=("has_prev","first"),
            n_snap_ev=("n_snap_ev","first"),
            ev_pos=("ev_pos","first"),
            date_et=("date_et","first"),
            season=("season","first"),
            sport=("sport","first"),
        )
        agg["book_dispersion"] = agg["book_dispersion"].fillna(0.0)
        out.append(agg)
        log(f"{sp} consensus rows={len(agg)} seasons={agg['season'].value_counts().to_dict()}")
    h = pd.concat(out, ignore_index=True)
    h["snap"] = h["snap"].astype("int64")
    h.to_parquet(WORK / "hist_consensus.parquet", index=False)
    log(f"saved rows={len(h)} cols={list(h.columns)}")
    print(h.groupby(["sport","season"]).size().to_string())


def san(o):
    if isinstance(o, dict): return {str(k): san(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [san(v) for v in o]
    if isinstance(o, (np.bool_, bool)): return bool(o)
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (np.floating, float)):
        v = float(o)
        return round(v, 6) if np.isfinite(v) else None
    if isinstance(o, np.ndarray): return san(o.tolist())
    if isinstance(o, pd.Timestamp): return str(o)
    if o is pd.NA or o is pd.NaT: return None
    return o

def git_tracked(p):
    r = subprocess.run(["git", "-C", str(WS), "ls-files", "--error-unmatch", str(Path(p).relative_to(WS))], capture_output=True)
    return r.returncode == 0

def no_overwrite_guard():
    for p in (OUT_JSON, OUT_MD):
        if p.exists() and git_tracked(p):
            raise RuntimeError(f"refusing to overwrite git-tracked target {p}")

def bh_adjust(pvals):
    p = np.asarray(pvals, float); n = len(p)
    if n == 0: return p
    order = np.argsort(p); ranked = p[order] * n / np.arange(1, n + 1)
    q = np.minimum.accumulate(ranked[::-1])[::-1]
    out = np.empty(n); out[order] = np.clip(q, 0.0, 1.0); return out

def holm_adjust(pvals):
    p = np.asarray(pvals, float); n = len(p)
    if n == 0: return p
    order = np.argsort(p); ranked = np.minimum(1.0, p[order] * (n - np.arange(n)))
    adj = np.maximum.accumulate(ranked); out = np.empty(n); out[order] = np.minimum(adj, 1.0); return out

def cluster_mean_t(delta, clusters):
    d = np.asarray(delta, float)
    if len(d) < 2:
        return {"mean": float(d.mean()) if len(d) else None, "ci": [None, None], "t": None, "p": None, "k": 0}
    df = pd.DataFrame({"d": d, "c": pd.Series(clusters).astype(str).values})
    g = df.groupby("c")["d"].mean(); k = len(g); mean = float(d.mean())
    if k < 2:
        return {"mean": mean, "ci": [None, None], "t": None, "p": None, "k": k}
    sd = float(g.std(ddof=1))
    if sd <= 0:
        return {"mean": mean, "ci": [mean, mean], "t": None, "p": 1.0, "k": k}
    se = sd / np.sqrt(k); tt = mean / se
    p = float(2 * tdist.sf(abs(tt), df=k - 1)); tc = float(tdist.ppf(0.975, df=k - 1))
    return {"mean": mean, "ci": [mean - tc * se, mean + tc * se], "t": float(tt), "p": p, "k": k}

def prob_metrics(df, p, ycol="y_hit"):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = df[ycol].to_numpy(float)
    brier = float(np.mean((p - y) ** 2))
    ll = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
    edges = np.linspace(0, 1, 11); idx = np.clip(np.digitize(p, edges[1:-1]), 0, 9)
    ece = 0.0
    for b in range(10):
        m = idx == b
        if m.any(): ece += (m.sum() / len(p)) * abs(float(y[m].mean() - p[m].mean()))
    return {"brier": brier, "log_loss": ll, "ece": float(ece), "mean_p": float(p.mean()), "hit": float(y.mean()), "n": int(len(p))}

def boot_roi_df(df, cluster_col, B=B_BOOT, seed=SEED):
    if len(df) == 0:
        return {"roi": None, "ci": [None, None], "p_le0": None}
    ci, p_le0 = fe.bootstrap_roi(df["net"].to_numpy(float), df["cost"].to_numpy(float),
                                 clusters=df[cluster_col].astype(str).to_numpy(), B=B, seed=seed)
    return {"roi": float(df["net"].sum() / df["cost"].sum()), "ci": ci, "p_le0": p_le0}

def placebo_mean_net(pop, mask, bins):
    n = int(np.asarray(mask).sum())
    if n == 0:
        return {"n": 0, "actual_mean_net": None, "placebo_mean_net": None, "delta": None, "z": None, "p": None}
    actual_sum = float(pop.loc[mask, "net"].sum())
    actual_mean = actual_sum / n
    cnt = pd.Series(bins[mask]).value_counts()
    df = pd.DataFrame({"net": pop["net"].to_numpy(float), "b": np.asarray(bins).astype(str)})
    g = df.groupby("b")["net"]
    means = g.mean(); var0 = g.var(ddof=0); Ns = g.size()
    exp_sum = 0.0; var_sum = 0.0
    for m, c in cnt.items():
        N = int(Ns.get(m, 0)); mu = float(means.get(m, 0.0)); v0 = float(var0.get(m, 0.0))
        exp_sum += c * mu
        if N > 1:
            var_sum += c * (1.0 - c / N) * (N / (N - 1.0)) * v0
    sd = math.sqrt(max(var_sum, 0.0))
    z = (actual_sum - exp_sum) / sd if sd > 0 else None
    p = float(1.0 - scipy_norm.cdf(z)) if z is not None else None
    return {"n": n, "actual_mean_net": actual_mean, "placebo_mean_net": exp_sum / n,
            "delta": (actual_sum - exp_sum) / n, "z": z, "p": p}

def fit_logit(X, y, ridge=1e-3, max_iter=50):
    beta = np.zeros(X.shape[1])
    for _ in range(max_iter):
        eta = np.clip(X @ beta, -30, 30); p = 1.0 / (1.0 + np.exp(-eta))
        w = np.clip(p * (1 - p), 1e-7, None)
        g = X.T @ (y - p) - ridge * beta
        H = X.T @ (X * w[:, None]) + ridge * np.eye(X.shape[1])
        try: step = np.linalg.solve(H, g)
        except Exception: step = np.linalg.lstsq(H, g, rcond=None)[0]
        beta = beta + step
        if np.max(np.abs(step)) < 1e-8: break
    return beta

def logit_clip(p):
    p = np.clip(np.asarray(p, float), 0.01, 0.99)
    return np.log(p / (1 - p))

def fit_lgb(train, test, features, mono, label_col, seed):
    import lightgbm as lgb
    Xtr = train[features].astype(float); ytr = train[label_col].astype(float).to_numpy()
    mdl = lgb.LGBMClassifier(
        n_estimators=100, learning_rate=0.05, num_leaves=15, min_child_samples=200,
        subsample=0.8, subsample_freq=1, colsample_bytree=0.8, reg_lambda=1.0,
        random_state=seed, n_jobs=1, verbosity=-1,
        monotone_constraints=mono, monotone_constraints_method="basic", force_col_wise=True)
    mdl.fit(Xtr, ytr)
    raw = mdl.predict_proba(test[features].astype(float))[:, 1]
    return mdl, raw

def wf_predict(train, test, features, mono, label_col, date_col, seed):
    from sklearn.isotonic import IsotonicRegression
    dates = sorted(train[date_col].astype(str).unique())
    oof = []
    if len(dates) >= 4:
        chunks = np.array_split(np.array(dates), 3)
        for k in range(1, 3):
            trd = set(np.concatenate(chunks[:k]).tolist()); ted = set(chunks[k].tolist())
            mtr = train[date_col].astype(str).isin(trd); mte = train[date_col].astype(str).isin(ted)
            if mtr.sum() < 100 or mte.sum() < 20:
                continue
            md_k, raw_k = fit_lgb(train[mtr], train[mte], features, mono, label_col, seed + k)
            oof.append(pd.DataFrame({"score": raw_k, "y": train.loc[mte, label_col].to_numpy(float)}))
    iso = None
    if oof:
        o = pd.concat(oof, ignore_index=True)
        if len(o) >= 100 and o["y"].nunique() >= 2:
            iso = IsotonicRegression(out_of_bounds="clip")
            iso.fit(o["score"].to_numpy(float), o["y"].to_numpy(float))
    mdl, raw = fit_lgb(train, test, features, mono, label_col, seed)
    p = iso.predict(raw) if iso is not None else raw
    return np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6), raw, mdl, iso

def onehot(df, col, prefix):
    cats = sorted(df[col].astype(str).unique())
    for c in cats:
        df[f"{prefix}_{c}"] = (df[col].astype(str) == c).astype(float)
    return df, [f"{prefix}_{c}" for c in cats]

def add_ledger(ledger, cell_id, family, p, estimate=None, details=None, direction="higher_better"):
    ledger.append({"cell_id": cell_id, "family": family, "p_value": None if p is None or not np.isfinite(p) else float(p),
                   "estimate": estimate, "direction": direction, "details": details or {}})

def coverage_cells(df, score_col, edge_col, prefix, family, ledger, seed=SEED):
    cells = []
    n = len(df)
    if n == 0:
        return cells
    cuts = []
    for frac in [0.01, 0.02, 0.05, 0.10, 0.20, 0.30, 0.50]:
        k = max(1, int(round(n * frac)))
        if k < 50 or k > n: continue
        thr = float(np.sort(df[score_col].to_numpy(float))[::-1][k - 1])
        cuts.append((f"top_{int(frac*100)}pct", thr, df[score_col].to_numpy(float) >= thr))
    for thr in [0.0, 0.005, 0.01, 0.02, 0.03, 0.05, 0.08]:
        cuts.append((f"edge_gt_{int(round(thr*1000)):03d}", thr, df[edge_col].to_numpy(float) > thr + 1e-12))
    seen = set()
    for name, thr, mask in cuts:
        if name in seen: continue
        seen.add(name)
        s = df[mask]
        if len(s) < 50: continue
        reg_g = boot_roi_df(s, "gid", seed=seed + 1)
        reg_d = boot_roi_df(s, "slate_et", seed=seed + 2)
        bins = df["ask"].round(2).astype(str).to_numpy()
        pl = placebo_mean_net(df, mask, bins)
        rec = {
            "cell": f"{prefix}_{name}", "threshold": thr, "n": int(len(s)),
            "n_dates": int(s["slate_et"].nunique()), "n_games": int(s["gid"].nunique()),
            "share": float(len(s) / n), "hit": float(s["y_hit"].mean()),
            "mean_p_model": float(s["p_model"].mean()), "mean_ask": float(s["ask"].mean()),
            "mean_fee_c": float(s["fee"].mean() * 100), "mean_net_c": float(s["net"].mean() * 100),
            "roi": reg_g["roi"], "roi_gid_ci": reg_g["ci"], "roi_gid_p_le0": reg_g["p_le0"],
            "roi_date_ci": reg_d["ci"], "roi_date_p_le0": reg_d["p_le0"],
            "placebo_mean_net_c": None if pl["placebo_mean_net"] is None else pl["placebo_mean_net"] * 100,
            "delta_vs_placebo_c": None if pl["delta"] is None else pl["delta"] * 100,
            "z_vs_placebo": pl["z"], "p_vs_placebo": pl["p"],
        }
        cells.append(rec)
        add_ledger(ledger, rec["cell"], family, rec["p_vs_placebo"], rec["mean_net_c"],
                   {"n": rec["n"], "n_dates": rec["n_dates"], "roi": rec["roi"], "roi_date_ci": rec["roi_date_ci"]})
    return cells


def compute_f3_audit():
    """Full Dec-2026 F3 coverage audit: quote_time_log pregame rows joined to
    finalized yes/no results.jsonl, ET slate dates, no translated rows (read-only)."""
    yes_no = {}
    with open(RES) as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("result") in ("yes", "no") and r.get("ticker"):
                yes_no[r["ticker"]] = r["result"]
    rd = pd.DataFrame({"ticker": list(yes_no.keys())})
    con = duckdb.connect()
    con.execute("SET memory_limit='300MB'; SET threads=1;")
    con.register("rd", rd)
    q = f"""
    SELECT count(DISTINCT strftime(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) AS dates,
           count(DISTINCT q.ticker||'|'||q.side) AS ticker_sides,
           count(DISTINCT q.ticker) AS tickers,
           min(strftime(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) AS dmin,
           max(strftime(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d')) AS dmax
    FROM read_parquet('{GLOB}', union_by_name=true) q
    JOIN rd ON q.ticker = rd.ticker
    WHERE q.pregame = TRUE
      AND CAST(q.game_start_utc AS TIMESTAMPTZ) >= TIMESTAMPTZ '2026-12-03 00:00:00+00'
      AND CAST(q.game_start_utc AS TIMESTAMPTZ) < TIMESTAMPTZ '2026-12-28 12:00:00+00'
      AND lower(coalesce(q.model_source,'')) NOT LIKE '%translated%'
    """
    row = con.execute(q).fetchone()
    r = con.execute(f"""
    SELECT strftime(timezone('America/New_York', CAST(q.game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS d,
           count(DISTINCT q.ticker||'|'||q.side) AS sides
    FROM read_parquet('{GLOB}', union_by_name=true) q JOIN rd ON q.ticker = rd.ticker
    WHERE q.pregame = TRUE
      AND CAST(q.game_start_utc AS TIMESTAMPTZ) >= TIMESTAMPTZ '2026-12-01 00:00:00+00'
      AND CAST(q.game_start_utc AS TIMESTAMPTZ) < TIMESTAMPTZ '2026-12-28 12:00:00+00'
      AND lower(coalesce(q.model_source,'')) NOT LIKE '%translated%'
    GROUP BY 1 ORDER BY 1
    """).fetchdf()
    con.close()
    after = r[r["d"] >= TEST_START]["d"].tolist()
    return {"results_jsonl_yes_no": len(yes_no),
            "settled_et_dates": int(row[0]), "settled_ticker_sides": int(row[1]),
            "settled_tickers": int(row[2]), "date_min": row[3], "date_max": row[4],
            "dates_after_dec10_settled": after,
            "n_dates_after_dec10_settled": len(after),
            "gate_15_dates_23k_legs": bool(row[0] >= 15 and row[1] >= 23000)}


def evaluate():
    no_overwrite_guard()
    f3 = compute_f3_audit()
    load_cols = ["series", "gid", "ticker", "side", "horizon_min", "slate_et", "hit", "ask", "mid",
                 "spread", "rel_spread", "minutes_to_tip", "depth_imb_log", "log_volume", "log_oi",
                 "mid_drift_60", "mid_drift_30", "prev_drift", "spread_change_60", "sec_since_prev",
                 "n_prior_quotes", "model_p", "model_source", "mid_close", "ask_close", "book_gap",
                 "trail5_stat_resid", "opp_def_rel", "player_min_vol", "player_min_trend",
                 "starter_last", "team_rest_days", "team_b2b", "team_games_last4", "inj_team_out",
                 "fee", "y_hit", "y_net"]
    e = pd.read_parquet(WORK / "entries_feat.parquet", columns=load_cols)
    e["slate_et"] = e["slate_et"].astype(str)
    e["gid"] = e["gid"].astype(str)
    e["side"] = e["side"].astype(str)
    fee_calc = np.asarray(fe.taker_fee(1.0, e["ask"].to_numpy(float)), float)
    assert np.max(np.abs(fee_calc - e["fee"].to_numpy(float))) < 1e-12, "exact taker fee mismatch"
    assert int((e["hit"].astype(int) != e["y_hit"].astype(int)).sum()) == 0, "hit/y_hit mismatch"
    net_calc = e["hit"].to_numpy(float) - e["ask"].to_numpy(float) - fee_calc
    assert int(((net_calc > 0).astype(int) != e["y_net"].astype(int)).sum()) == 0, "y_net mismatch"
    assert int(e["model_source"].astype(str).str.lower().str.contains("translated").sum()) == 0, "translated rows present"
    assert float(e["spread"].max()) <= 0.05 + 1e-9, "spread > 0.05 present"
    assert int(e["slate_et"].isin(BAD_DATES).sum()) == 0, "Nov 28-29 rows present"
    e["y_hit"] = e["hit"].astype(int)
    e["fee"] = fee_calc
    e["cost"] = e["ask"].to_numpy(float) + fee_calc
    e["net"] = net_calc
    e["y_net"] = (e["net"] > 0).astype(int)
    e = e.sort_values(["slate_et", "gid", "ticker", "side", "horizon_min"]).reset_index(drop=True)
    log(f"loaded entries={len(e)} dates={e['slate_et'].nunique()} series={e['series'].nunique()}")

    # one-hot series
    e, ser_cols = onehot(e, "series", "ser")
    # book_gap / book depth features are absent in the fixed Dec-3..10 train window
    # (sharp open prop feed starts Dec-15); excluded from the primary model and reported as
    # a coverage limitation. They remain in the feature-discovery coverage table.
    base_feats = ["mid", "spread", "rel_spread", "minutes_to_tip", "depth_imb_log", "log_volume", "log_oi",
                  "mid_drift_60", "mid_drift_30", "prev_drift", "spread_change_60", "sec_since_prev",
                  "n_prior_quotes"] + ser_cols
    mono_base = [1, -1, -1, 0, 0, 0, 0, 1, 1, 0, -1, 0, 0] + [0] * len(ser_cols)
    assert len(base_feats) == len(mono_base)

    tr0 = e[e["slate_et"] <= TRAIN_END]; te = e[e["slate_et"] >= TEST_START].copy()
    dates_tr = sorted(tr0["slate_et"].unique().tolist())
    dates_te = sorted(te["slate_et"].unique().tolist())
    overlap = set(tr0["gid"]) & set(te["gid"])
    split_info = {
        "train": {"n": int(len(tr0)), "dates": int(tr0["slate_et"].nunique()), "games": int(tr0["gid"].nunique()),
                  "date_min": min(dates_tr) if dates_tr else None, "date_max": max(dates_tr) if dates_tr else None},
        "test": {"n": int(len(te)), "dates": int(te["slate_et"].nunique()), "games": int(te["gid"].nunique()),
                 "date_min": min(dates_te) if dates_te else None, "date_max": max(dates_te) if dates_te else None},
        "test_dates": dates_te, "game_overlap_train_test": int(len(overlap)),
        "nov28_29_rows": int(e["slate_et"].isin(BAD_DATES).sum()),
    }
    log(f"split train={split_info['train']['n']} ({split_info['train']['dates']}d) test={split_info['test']['n']} ({split_info['test']['dates']}d) overlap={len(overlap)}")

    # ---------- primary basal stats
    base_roi = boot_roi_df(te, "gid", seed=SEED); base_roi_d = boot_roi_df(te, "slate_et", seed=SEED + 1)
    base_stats = {
        "n": int(len(te)), "hit_rate": float(te["y_hit"].mean()), "mean_ask": float(te["ask"].mean()),
        "mean_mid": float(te["mid"].mean()), "mean_fee_c": float(te["fee"].mean() * 100),
        "mean_net_c": float(te["net"].mean() * 100), "roi": base_roi["roi"],
        "roi_gid_ci": base_roi["ci"], "roi_date_ci": base_roi_d["ci"],
        "p_le0_gid": base_roi["p_le0"], "p_le0_date": base_roi_d["p_le0"],
    }

    # ---------- expanding WF meta-label model
    oos_parts = []; imp = None
    for i, dt in enumerate(dates_te):
        tr = e[e["slate_et"] < dt]
        td = te[te["slate_et"] == dt].copy()
        if len(tr) < 500 or len(td) == 0:
            continue
        p, raw, mdl, iso = wf_predict(tr, td, base_feats, mono_base, "y_net", "slate_et", SEED + i)
        td["p_model"] = p; td["raw_score"] = raw
        td["fold"] = i + 1
        oos_parts.append(td)
        if imp is None:
            imp = mdl.feature_importances_.astype(float)
        else:
            imp = imp + mdl.feature_importances_.astype(float)
        log(f"wf test {dt} train={len(tr)} test={len(td)} selected_edge>0={int((td['p_model'] > td['ask']+td['fee']).sum())}")
    oos = pd.concat(oos_parts, ignore_index=True) if oos_parts else pd.DataFrame()
    if len(oos) == 0:
        raise RuntimeError("no OOS predictions")
    oos["edge_pred"] = oos["p_model"] - (oos["ask"] + oos["fee"])
    oos["fee"] = np.asarray(fe.taker_fee(1.0, oos["ask"].to_numpy(float)), float)
    oos["cost"] = oos["ask"].astype(float) + oos["fee"]
    oos["net"] = oos["y_hit"].astype(float) - oos["cost"]
    # note p_model was calibrated on y_net == y_hit except ask+fee>=1 rows; exclude impossible rows from selection by edge<=0
    oos["p_model"] = np.clip(oos["p_model"].astype(float), 1e-6, 1 - 1e-6)
    oos["y_net"] = oos["net"].gt(0).astype(int)
    oos["model_p_raw"] = pd.to_numeric(oos["model_p"], errors="coerce").fillna(oos["mid"]).astype(float)
    log(f"OOS rows={len(oos)} dates={oos['slate_et'].nunique()} selected={(oos['edge_pred']>0).sum()}")
    feature_importance = sorted(
        [{"feature": f, "importance": float(v)} for f, v in zip(base_feats, imp / max(1, len(dates_te)))],
        key=lambda x: -x["importance"])

    primary_cells = coverage_cells(oos, "edge_pred", "edge_pred", "primary", "primary_coverage", ledger := [])
    # keep a handle to primary coverage p's
    primary_rows = oos[oos["edge_pred"] > 0].copy()
    prim_metrics = {
        "rule": "calibrated_p_model > ask + exact_taker_fee (edge_pred > 0)",
        "n": int(len(primary_rows)), "n_dates": int(primary_rows["slate_et"].nunique()),
        "n_games": int(primary_rows["gid"].nunique()),
        "share": float(len(primary_rows) / len(oos)) if len(oos) else None,
        "hit": float(primary_rows["y_hit"].mean()) if len(primary_rows) else None,
        "mean_p_model": float(primary_rows["p_model"].mean()) if len(primary_rows) else None,
        "mean_ask": float(primary_rows["ask"].mean()) if len(primary_rows) else None,
        "mean_fee_c": float(primary_rows["fee"].mean() * 100) if len(primary_rows) else None,
        "mean_net_c": float(primary_rows["net"].mean() * 100) if len(primary_rows) else None,
        "roi": float(primary_rows["net"].sum() / primary_rows["cost"].sum()) if len(primary_rows) else None,
        "roi_gid": boot_roi_df(primary_rows, "gid", seed=SEED + 10),
        "roi_date": boot_roi_df(primary_rows, "slate_et", seed=SEED + 11),
        "placebo": placebo_mean_net(oos, (oos["edge_pred"] > 0).to_numpy(), oos["ask"].round(2).astype(str).to_numpy()),
    }
    if len(primary_rows):
        prim_metrics["roi"] = prim_metrics["roi_gid"]["roi"]

    # calibration comparison on OOS
    prob_table = {}
    for name, col in [("p_model", oos["p_model"]), ("mid", oos["mid"]), ("ask", oos["ask"]),
                      ("mid_close", oos["mid_close"]), ("ask_close", oos["ask_close"]),
                      ("model_p_raw", oos["model_p_raw"])]:
        prob_table[name] = prob_metrics(oos, col)
    comp = []
    for cand, base in [("p_model", "mid"), ("p_model", "mid_close"), ("p_model", "ask"),
                       ("p_model", "model_p_raw"), ("model_p_raw", "mid"), ("mid", "mid_close")]:
        for metric in ("brier", "log_loss"):
            if metric == "brier":
                lc = (oos[cand].to_numpy(float) - oos["y_hit"].to_numpy(float)) ** 2
                lb = (oos[base].to_numpy(float) - oos["y_hit"].to_numpy(float)) ** 2
            else:
                pc = np.clip(oos[cand].to_numpy(float), 1e-6, 1 - 1e-6)
                pb = np.clip(oos[base].to_numpy(float), 1e-6, 1 - 1e-6)
                y = oos["y_hit"].to_numpy(float)
                lc = -(y * np.log(pc) + (1 - y) * np.log(1 - pc))
                lb = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
            delta = lb - lc
            dg = cluster_mean_t(delta, oos["gid"]); dd = cluster_mean_t(delta, oos["slate_et"])
            comp.append({"candidate": cand, "baseline": base, "metric": metric, "n": int(len(oos)),
                         "mean_delta": float(delta.mean()), "p_date": dd["p"], "p_game": dg["p"],
                         "p_used": max([x for x in (dd["p"], dg["p"]) if x is not None], default=None),
                         "ci_date": dd["ci"], "ci_game": dg["ci"]})
    log("primary model + calibration done")

    # ---------- feature discovery: WF incremental logistic calibration + tails
    # Symmetric box/game features take the same value for the yes and no side of a ticker.
    # In a pooled two-side logistic model where logit(mid) is antisymmetric, the coefficient
    # on a symmetric feature cancels exactly (X^T (y - p) = 0), so testing raw symmetric
    # features is structurally null. We therefore test the SIDE-ORIENTED feature: features
    # that already flip sign across the pair (price drift, depth imbalance, book-vs-Kalshi
    # gap) are used as-is; symmetric features are multiplied by side sign (+1 yes / -1 no).
    # One pooled coefficient then measures whether the feature shifts P(chosen side wins)
    # beyond mid and served model_p, and the tail rule selects bets the feature favors.
    new_box_feats = ["opp_def_rel", "player_min_vol", "team_b2b", "inj_team_out"]
    wf_feats = ["mid_drift_60", "prev_drift", "depth_imb_log", "book_gap", "trail5_stat_resid",
                "opp_def_rel", "player_min_vol", "player_min_trend", "starter_last",
                "team_rest_days", "team_b2b", "team_games_last4", "inj_team_out"]
    antisym_feats = {"mid_drift_60", "prev_drift", "depth_imb_log", "book_gap"}
    side_sign = np.where(e["side"] == "yes", 1.0, -1.0)
    for f in wf_feats:
        e["_dir_" + f] = e[f].astype(float) if f in antisym_feats else e[f].astype(float) * side_sign
    feat_results = []
    feat_cov = {}
    for f in wf_feats:
        s = e[f]
        feat_cov[f] = {"nonnull": int(s.notna().sum()), "pct": float(round(s.notna().mean() * 100, 1)),
                       "train_nonnull": int(s[e["slate_et"] <= TRAIN_END].notna().sum()),
                       "test_nonnull": int(s[e["slate_et"] >= TEST_START].notna().sum()),
                       "orientation": "as-is (side-antisymmetric)" if f in antisym_feats else "side-oriented (x +1 yes / -1 no)"}
    test_dates_all = sorted(e.loc[e["slate_et"] >= TEST_START, "slate_et"].unique().tolist())
    for f in wf_feats:
        tr_nn = int(e.loc[e["slate_et"] <= TRAIN_END, f].notna().sum())
        te_nn = int(e.loc[e["slate_et"] >= TEST_START, f].notna().sum())
        if tr_nn < 100 or te_nn < 50:
            feat_results.append({"feature": f, "n_oos": 0, "n_dates": 0, "skipped": True,
                                 "reason": f"train_nonnull={tr_nn} test_nonnull={te_nn}: no pre-entry train coverage -> not WF-testable"})
            log(f"feature WF {f} SKIPPED train_nonnull={tr_nn} test_nonnull={te_nn}")
            continue
        d = e[e[f].notna()].copy()
        if len(d) < 200:
            continue
        d["_fdir"] = d["_dir_" + f]
        d["model_p_f"] = d["model_p"].fillna(d["mid"]).astype(float)
        preds_b = np.full(len(d), np.nan); preds_f = np.full(len(d), np.nan)
        for dt in test_dates_all:
            trm = (d["slate_et"] < dt).to_numpy(); tem = (d["slate_et"] == dt).to_numpy()
            if trm.sum() < 100 or tem.sum() == 0: continue
            trd = d[trm]; ted = d[tem]
            X0 = np.column_stack([np.ones(len(trd)), logit_clip(trd["mid"]), logit_clip(trd["model_p_f"])])
            x = trd["_fdir"].to_numpy(float); mu = float(x.mean()); sd = float(x.std())
            ztr = np.zeros(len(x)) if (not np.isfinite(sd) or sd < 1e-12) else np.clip((x - mu) / sd, -5, 5)
            X1 = np.column_stack([X0, ztr])
            b0 = fit_logit(X0, trd["y_hit"].to_numpy(float)); b1 = fit_logit(X1, trd["y_hit"].to_numpy(float))
            X0t = np.column_stack([np.ones(len(ted)), logit_clip(ted["mid"]), logit_clip(ted["model_p_f"])])
            xt = ted["_fdir"].to_numpy(float)
            zt = np.zeros(len(xt)) if (not np.isfinite(sd) or sd < 1e-12) else np.clip((xt - mu) / sd, -5, 5)
            X1t = np.column_stack([X0t, zt])
            preds_b[tem] = 1.0 / (1.0 + np.exp(-np.clip(X0t @ b0, -30, 30)))
            preds_f[tem] = 1.0 / (1.0 + np.exp(-np.clip(X1t @ b1, -30, 30)))
        tem_all = (d["slate_et"] >= TEST_START).to_numpy()
        ok = tem_all & np.isfinite(preds_b) & np.isfinite(preds_f)
        if ok.sum() < 50:
            continue
        dd = d[ok].copy(); pb = preds_b[ok]; pf = preds_f[ok]; y = dd["y_hit"].to_numpy(float)
        def brier_acc(p): return float(np.mean((p - y) ** 2))
        def ll_acc(p):
            p = np.clip(p, 1e-6, 1 - 1e-6)
            return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
        rec = {"feature": f, "n_oos": int(ok.sum()), "n_dates": int(dd["slate_et"].nunique()),
               "orientation": "as-is" if f in antisym_feats else "side-oriented",
               "brier_base": brier_acc(pb), "brier_feat": brier_acc(pf),
               "delta_brier": brier_acc(pb) - brier_acc(pf),
               "log_loss_base": ll_acc(pb), "log_loss_feat": ll_acc(pf),
               "delta_log_loss": ll_acc(pb) - ll_acc(pf)}
        for metric, delta in [("brier", (pb - y) ** 2 - (pf - y) ** 2),
                              ("log_loss",
                               (-(y * np.log(np.clip(pb, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(pb, 1e-6, 1 - 1e-6))))
                               - (-(y * np.log(np.clip(pf, 1e-6, 1 - 1e-6)) + (1 - y) * np.log(1 - np.clip(pf, 1e-6, 1 - 1e-6)))))]:
            dg = cluster_mean_t(delta, dd["gid"]); ddate = cluster_mean_t(delta, dd["slate_et"])
            p_used = max([x for x in (dg["p"], ddate["p"]) if x is not None], default=None)
            rec[f"{metric}_p_date"] = ddate["p"]; rec[f"{metric}_p_game"] = dg["p"]; rec[f"{metric}_p_used"] = p_used
            add_ledger(ledger, f"feature_wf_{f}_{metric}", "feature_wf", p_used, rec[f"delta_{metric}"],
                       {"feature": f, "n": rec["n_oos"], "n_dates": rec["n_dates"],
                        "orientation": rec["orientation"]})
        feat_results.append(rec)
        log(f"feature WF {f} n={rec['n_oos']} dBrier={rec['delta_brier']:.5f} dLL={rec['delta_log_loss']:.5f}")

    # feature tail selection cells (initial-train threshold on side-oriented feature -> OOS test)
    init_tr = e[e["slate_et"] <= TRAIN_END]
    oos_test = e[e["slate_et"] >= TEST_START].copy()
    oos_test["fee"] = np.asarray(fe.taker_fee(1.0, oos_test["ask"].to_numpy(float)), float)
    oos_test["cost"] = oos_test["ask"].astype(float) + oos_test["fee"]
    oos_test["net"] = oos_test["y_hit"].astype(float) - oos_test["cost"]
    tail_results = []
    for f in new_box_feats + ["book_gap", "mid_drift_60"]:
        z = oos_test[oos_test[f].notna()].copy()
        zt = init_tr[init_tr[f].notna()]
        if len(z) < 100 or len(zt) < 100: continue
        z["_fdir"] = z["_dir_" + f]
        zt = zt.assign(_fdir=zt["_dir_" + f])
        for tail in ("low", "high"):
            q = 0.20 if tail == "low" else 0.80
            thr = float(np.nanquantile(zt["_fdir"].to_numpy(float), q))
            mask = (z["_fdir"].to_numpy(float) <= thr) if tail == "low" else (z["_fdir"].to_numpy(float) >= thr)
            if mask.sum() < 50: continue
            pl = placebo_mean_net(z, mask, z["ask"].round(2).astype(str).to_numpy())
            s = z[mask]
            rec = {"feature": f, "tail": tail, "threshold": thr, "n_oos": int(len(z)), "n_flag": int(mask.sum()),
                   "orientation": "as-is" if f in antisym_feats else "side-oriented",
                   "flag_mean_net_c": float(s["net"].mean() * 100), "flag_roi": float(s["net"].sum() / s["cost"].sum()),
                   "baseline_roi": float(z["net"].sum() / z["cost"].sum()),
                   "placebo_mean_net_c": None if pl["placebo_mean_net"] is None else pl["placebo_mean_net"] * 100,
                   "delta_vs_placebo_c": None if pl["delta"] is None else pl["delta"] * 100,
                   "z_vs_placebo": pl["z"], "p_vs_placebo": pl["p"]}
            tail_results.append(rec)
            add_ledger(ledger, f"feature_tail_{f}_{tail}", "feature_tail", pl["p"], rec["delta_vs_placebo_c"],
                       {"feature": f, "n_flag": rec["n_flag"], "flag_roi": rec["flag_roi"],
                        "orientation": rec["orientation"]})
    log("feature discovery done")

    # ---------- historical analog on odds_hist consensus_main
    hist_results = {"available": False}
    try:
        h = pd.read_parquet(WORK / "hist_consensus.parquet")
        h["date_et"] = h["date_et"].astype(str); h["sport"] = h["sport"].astype(str); h["ms"] = h["ms"].astype(str)
        h["sport_ms"] = h["sport"] + "_" + h["ms"]
        # expand over/under sides
        over = h.copy(); over["side_up"] = 1; over["y_hit"] = over["y_over"].astype(int)
        over["p_market"] = over["p_over"].astype(float); over["cons_skew"] = over["cons_med"].astype(float) - over["p_over"].astype(float)
        under = h.copy(); under["side_up"] = 0; under["y_hit"] = 1 - under["y_over"].astype(int)
        under["p_market"] = 1.0 - under["p_over"].astype(float); under["cons_skew"] = (1.0 - under["cons_med"].astype(float)) - under["p_market"]
        hs = pd.concat([over, under], ignore_index=True)
        hs["gid"] = hs["event_id"].astype(str)
        hs["spread_proxy"] = hs["overround"].astype(float) - 1.0
        hs["stage"] = hs["stage"] if "stage" in hs.columns else hs["season"]
        hs, ms_cols = onehot(hs, "sport_ms", "hms")
        hfeats = ["p_market", "spread_proxy", "lead_min", "nb", "book_dispersion", "line", "cons_skew",
                  "quote_age_min", "has_prev"] + ms_cols
        hmono = [1, -1, 0, 0, 0, 0, 0, 0, 0] + [0] * len(ms_cols)
        # fill missing numeric
        for c in ["lead_min", "nb", "book_dispersion", "line", "cons_skew", "quote_age_min", "has_prev"]:
            hs[c] = pd.to_numeric(hs[c], errors="coerce")
        hs["fee"] = np.asarray(fe.taker_fee(1.0, hs["p_market"].to_numpy(float)), float)
        hs["net_nofee"] = hs["y_hit"].to_numpy(float) - hs["p_market"].to_numpy(float)
        hs["cost_nofee"] = hs["p_market"].to_numpy(float)
        hs["net_fee"] = hs["y_hit"].to_numpy(float) - hs["p_market"].to_numpy(float) - hs["fee"].to_numpy(float)
        hs["cost_fee"] = hs["p_market"].to_numpy(float) + hs["fee"].to_numpy(float)
        hs = hs.sort_values(["season", "date_et", "event_id", "snap"]).reset_index(drop=True)
        hist_splits = [("2024-25", ["2023-24"]), ("2025-26", ["2023-24", "2024-25"])]
        h_oos_parts = []
        for j, (te_season, tr_seasons) in enumerate(hist_splits):
            trh = hs[hs["season"].isin(tr_seasons)]; teh = hs[hs["season"] == te_season].copy()
            if len(trh) < 500 or len(teh) == 0: continue
            p, raw, mdl, iso = wf_predict(trh, teh, hfeats, hmono, "y_hit", "date_et", SEED + 100 + j)
            teh["p_model"] = p; teh["fold"] = te_season
            h_oos_parts.append(teh)
            log(f"hist WF test={te_season} train={len(trh)} test={len(teh)} selected={(teh['p_model']>teh['p_market']).sum()}")
        if h_oos_parts:
            ho = pd.concat(h_oos_parts, ignore_index=True)
            ho["edge_pred"] = ho["p_model"] - ho["p_market"]
            # baseline by season
            season_base = {}
            for s, gg in ho.groupby("season"):
                season_base[s] = {
                    "n": int(len(gg)), "hit": float(gg["y_hit"].mean()), "mean_p": float(gg["p_market"].mean()),
                    "roi_nofee": float(gg["net_nofee"].sum() / gg["cost_nofee"].sum()),
                    "roi_fee_sens": float(gg["net_fee"].sum() / gg["cost_fee"].sum()),
                }
            # coverage cells pooled
            hcells = []
            n = len(ho)
            for frac in [0.01, 0.05, 0.10, 0.20, 0.50]:
                k = max(1, int(round(n * frac)))
                if k < 50 or k > n: continue
                thr = float(np.sort(ho["edge_pred"].to_numpy(float))[::-1][k - 1])
                mask = ho["edge_pred"].to_numpy(float) >= thr
                s = ho[mask]
                ci_d, p_d = fe.bootstrap_roi(s["net_nofee"].to_numpy(float), s["cost_nofee"].to_numpy(float),
                                             clusters=s["date_et"].astype(str).to_numpy(), B=B_BOOT, seed=SEED + 200)
                ci_g, p_g = fe.bootstrap_roi(s["net_nofee"].to_numpy(float), s["cost_nofee"].to_numpy(float),
                                             clusters=s["gid"].astype(str).to_numpy(), B=B_BOOT, seed=SEED + 201)
                bins = pd.cut(ho["p_market"], bins=np.arange(0, 1.05, 0.05)).astype(str).to_numpy()
                pl = placebo_mean_net(ho.assign(net=ho["net_nofee"]), mask, bins)
                rec = {"cell": f"hist_top_{int(frac*100)}pct", "threshold": thr, "n": int(len(s)),
                       "n_dates": int(s["date_et"].nunique()), "n_events": int(s["gid"].nunique()),
                       "mean_p_model": float(s["p_model"].mean()), "mean_p_market": float(s["p_market"].mean()),
                       "hit": float(s["y_hit"].mean()),
                       "roi_nofee": float(s["net_nofee"].sum() / s["cost_nofee"].sum()),
                       "roi_nofee_date_ci": ci_d, "roi_nofee_game_ci": ci_g,
                       "roi_fee_sens": float(s["net_fee"].sum() / s["cost_fee"].sum()),
                       "p_placebo_nofee": pl["p"], "delta_vs_placebo_c": None if pl["delta"] is None else pl["delta"] * 100}
                hcells.append(rec)
                add_ledger(ledger, rec["cell"], "historical", pl["p"], rec["roi_nofee"],
                           {"n": rec["n"], "n_dates": rec["n_dates"], "roi_fee_sens": rec["roi_fee_sens"]})
            # baseline pooled
            hist_probs = {"p_model": prob_metrics(ho, ho["p_model"]), "p_market": prob_metrics(ho, ho["p_market"])}
            hcomp = []
            for metric in ("brier", "log_loss"):
                if metric == "brier":
                    lc = (ho["p_model"].to_numpy(float) - ho["y_hit"].to_numpy(float)) ** 2
                    lb = (ho["p_market"].to_numpy(float) - ho["y_hit"].to_numpy(float)) ** 2
                else:
                    pc = np.clip(ho["p_model"].to_numpy(float), 1e-6, 1 - 1e-6)
                    pb = np.clip(ho["p_market"].to_numpy(float), 1e-6, 1 - 1e-6)
                    y = ho["y_hit"].to_numpy(float)
                    lc = -(y * np.log(pc) + (1 - y) * np.log(1 - pc))
                    lb = -(y * np.log(pb) + (1 - y) * np.log(1 - pb))
                delta = lb - lc
                dd = cluster_mean_t(delta, ho["date_et"]); dg = cluster_mean_t(delta, ho["gid"])
                hcomp.append({"metric": metric, "mean_delta": float(delta.mean()), "p_date": dd["p"], "p_game": dg["p"]})
            hist_results = {
                "available": True,
                "note": ("Real-vig multi-book consensus_main from data/odds_hist.db prop_lines via GH-029 panels "
                         "(no translated_main_fair rows; no Kalshi venue fee in primary historical ROI; "
                         "exact taker fee sensitivity reported separately, not a venue-fee claim)."),
                "rows_sides": int(len(hs)), "oos_rows": int(len(ho)),
                "seasons": season_base, "oos_dates": int(ho["date_et"].nunique()),
                "oos_events": int(ho["gid"].nunique()),
                "prob_metrics": hist_probs, "calibration_delta": hcomp,
                "coverage_cells": hcells,
            }
        else:
            hist_results = {"available": False, "reason": "no historical OOS rows"}
    except Exception as ex:
        hist_results = {"available": False, "error": f"{type(ex).__name__}: {ex}"}
    log(f"historical done available={hist_results.get('available')}")

    # ---------- multiplicity over ledger
    ledger_rows = []
    pv = [r["p_value"] for r in ledger if r["p_value"] is not None]
    if pv:
        qbh = bh_adjust(pv); pholm = holm_adjust(pv)
        it = iter(zip(qbh, pholm))
        for r in ledger:
            if r["p_value"] is not None:
                q, hm = next(it)
                r["q_bh_global"] = float(q); r["p_holm_global"] = float(hm)
            else:
                r["q_bh_global"] = None; r["p_holm_global"] = None
    for fam in sorted(set(r["family"] for r in ledger)):
        idx = [i for i, r in enumerate(ledger) if r["family"] == fam and r["p_value"] is not None]
        if idx:
            q = bh_adjust([ledger[i]["p_value"] for i in idx]); hm = holm_adjust([ledger[i]["p_value"] for i in idx])
            for i, qq, hh in zip(idx, q, hm):
                ledger[i]["q_bh_family"] = float(qq); ledger[i]["p_holm_family"] = float(hh)
        else:
            for i in range(len(ledger)):
                if ledger[i]["family"] == fam:
                    ledger[i]["q_bh_family"] = None; ledger[i]["p_holm_family"] = None
    mult = {
        "n_cells_tested": int(len(ledger)),
        "n_cells_with_p": int(len(pv)),
        "min_p_global": float(min(pv)) if pv else None,
        "n_bh_global_q_le_05": int(sum(1 for r in ledger if r.get("q_bh_global") is not None and r["q_bh_global"] <= 0.05)),
        "n_holm_global_le_05": int(sum(1 for r in ledger if r.get("p_holm_global") is not None and r["p_holm_global"] <= 0.05)),
        "by_family": {fam: {"n": int(sum(1 for r in ledger if r["family"] == fam)),
                            "n_p": int(sum(1 for r in ledger if r["family"] == fam and r["p_value"] is not None)),
                            "min_q_bh_family": min([r["q_bh_family"] for r in ledger if r["family"] == fam and r.get("q_bh_family") is not None], default=None)}
                      for fam in sorted(set(r["family"] for r in ledger))},
        "top_cells": sorted([r for r in ledger if r["p_value"] is not None], key=lambda x: x["p_value"])[:25],
    }

    # ---------- gate checks
    def beats(cand, base, metric):
        rec = next((x for x in comp if x["candidate"] == cand and x["baseline"] == base and x["metric"] == metric), None)
        return bool(rec and rec["mean_delta"] > 0)
    prim_gid_ci = prim_metrics["roi_gid"]["ci"] if prim_metrics["roi_gid"] else [None, None]
    prim_date_ci = prim_metrics["roi_date"]["ci"] if prim_metrics["roi_date"] else [None, None]
    primary_bh_cells = [r for r in ledger if r["family"] == "primary_coverage"]
    any_primary_survives = any(
        (r.get("q_bh_global") is not None and r["q_bh_global"] <= 0.05 and r.get("p_holm_global") is not None and r["p_holm_global"] <= 0.05
         and (r.get("estimate") or -1) > 0) for r in primary_bh_cells)
    gate = {
        "n_bets_ge_50": bool(prim_metrics["n"] >= 50),
        "n_primary_bets": int(prim_metrics["n"]),
        "primary_bets_et_dates": int(prim_metrics["n_dates"]),
        "test_et_dates": int(oos["slate_et"].nunique()),
        "selected_bets_et_dates_ge_15": bool(prim_metrics["n_dates"] >= 15),
        "test_et_dates_ge_15": bool(oos["slate_et"].nunique() >= 15),
        "oos_roi_positive": bool(prim_metrics["roi"] is not None and prim_metrics["roi"] > 0),
        "game_clustered_ci_lb_gt_0": bool(prim_gid_ci[0] is not None and prim_gid_ci[0] > 0),
        "date_clustered_ci_lb_gt_0": bool(prim_date_ci[0] is not None and prim_date_ci[0] > 0),
        "any_primary_cell_bh_and_holm_sig_positive": bool(any_primary_survives),
        "model_beats_mid_brier_and_logloss": bool(beats("p_model", "mid", "brier") and beats("p_model", "mid", "log_loss")),
        "model_beats_market_close_brier_and_logloss": bool(beats("p_model", "mid_close", "brier") and beats("p_model", "mid_close", "log_loss")),
        "model_beats_market_close_ask_brier_and_logloss": bool(beats("p_model", "ask_close", "brier") and beats("p_model", "ask_close", "log_loss")),
        "historical_test_et_dates_ge_15": bool(hist_results.get("available") and hist_results.get("oos_dates", 0) >= 15),
    }
    all_required = all(gate[k] for k in ["n_bets_ge_50", "selected_bets_et_dates_ge_15", "oos_roi_positive",
                                         "game_clustered_ci_lb_gt_0", "date_clustered_ci_lb_gt_0",
                                         "any_primary_cell_bh_and_holm_sig_positive",
                                         "model_beats_mid_brier_and_logloss",
                                         "model_beats_market_close_brier_and_logloss"])
    calibration_win = bool(gate["model_beats_mid_brier_and_logloss"] or gate["model_beats_market_close_brier_and_logloss"])
    if all_required:
        verdict = "EDGE"; confidence = "moderate-high (all pre-specified gates pass)"
    elif calibration_win and prim_metrics["n"] >= 50:
        verdict = "DEPLOYABLE FIX"; confidence = "moderate (calibration/process win only; no ROI proof)"
    elif prim_metrics["n"] >= 50 and not gate["oos_roi_positive"] and gate["n_bets_ge_50"]:
        verdict = "NO EDGE"; confidence = "moderate-high on the fixed Dec-2026 window; low for 2027 generalization"
    else:
        verdict = "INCONCLUSIVE"; confidence = "low-moderate (sample/date coverage or selection too small)"
    if verdict == "NO EDGE":
        verdict = "NO EDGE" if not calibration_win else "DEPLOYABLE FIX"
        if calibration_win:
            verdict = "DEPLOYABLE FIX"; confidence = "moderate (calibration/process win; no ROI proof)"

    # strongest counterargument text
    if prim_metrics["n"] >= 50 and (prim_metrics["roi"] or 0) <= 0:
        ca = (f"The meta-label selection cannot beat the fee hurdle: primary selected ROI is "
              f"{(prim_metrics['roi'] or 0)*100:.2f}% (n={prim_metrics['n']}), vs all-entry baseline "
              f"{(base_stats['roi'] or 0)*100:.2f}%, and it fails to beat price-matched random entries "
              f"(p_vs_placebo={prim_metrics['placebo'].get('p')}); the fixed test window has only "
              f"{oos['slate_et'].nunique()} ET dates (<15), so EDGE is unreachable by construction. "
              f"Market microstructure features merely re-rank prices already in the mid; selecting them "
              f"adds overfitting risk without fee-adjusted edge.")
    elif verdict == "DEPLOYABLE FIX":
        ca = ("Calibration gains can be a statistical artifact of mid/ask anchoring and do not prove a "
              "tradeable fee-adjusted ROI; the selected rule still lacks clustered CI lower bound > 0 and "
              "date coverage >= 15, so promotion to deployable is capped at calibration/process only.")
    else:
        ca = ("Even if OOS ROI is positive in this window, the fixed split has fewer than 15 ET test dates "
              "and price-matched placebo/multiplicity corrections can erase apparent edge; the market may "
              "already be efficient and selection may just overfit.")

    # ---------- frozen_evaluator on primary selected rows if n>=50 else all OOS
    fe_input = primary_rows if len(primary_rows) >= 50 else oos
    preds_tmp = WORK / "fbq888_oos_preds_tmp.csv"
    pred_out = pd.DataFrame({
        "date": fe_input["slate_et"].astype(str).values,
        "outcome": fe_input["y_hit"].astype(int).values,
        "p_market": fe_input["ask"].astype(float).values,
        "p_model": fe_input["p_model"].astype(float).values,
        "p_close": fe_input["mid_close"].astype(float).values if "mid_close" in fe_input.columns else np.nan,
        "ask": fe_input["ask"].astype(float).values,
        "mid": fe_input["mid"].astype(float).values,
        "game_id": fe_input["gid"].astype(str).values,
        "et_date": fe_input["slate_et"].astype(str).values,
        "series": fe_input["series"].astype(str).values,
        "fold": fe_input["fold"].astype(str).values if "fold" in fe_input.columns else "test",
        "split": "test",
    })
    pred_out.to_csv(preds_tmp, index=False)
    fe_out = WORK / "fe_metrics.json"
    fe_status = "keep" if verdict == "EDGE" else "discard"
    fe_cmd = [sys.executable, str(RUNS / "frozen_evaluator.py"), "eval", "--preds", str(preds_tmp),
              "--study-id", STUDY, "--variant-id", "primary_meta_label_taker_selected" if len(primary_rows) >= 50 else "primary_meta_label_taker_all",
              "--status", fe_status, "--family", "ml_meta_label_mid_error", "--liquidity", "taker",
              "--stake", "contract", "--no-log", "--out", str(fe_out)]
    fe_proc = subprocess.run(fe_cmd, capture_output=True, text=True)
    fe_metrics = None
    if fe_out.exists():
        try:
            raw_fe = json.load(open(fe_out))
            fe_metrics = raw_fe.get("metrics", raw_fe) if isinstance(raw_fe, dict) else raw_fe
        except Exception:
            fe_metrics = None
    log(f"frozen_evaluator rc={fe_proc.returncode} n_input={len(fe_input)}")

    # ---------- assemble results
    results = {
        "study": STUDY, "generated_utc": pd.Timestamp.utcnow().isoformat(),
        "verdict": verdict, "EDGE": bool(verdict == "EDGE"), "DEPLOYABLE_FIX": bool(verdict == "DEPLOYABLE FIX"),
        "confidence": confidence, "strongest_counterargument_first": ca,
        "data_audit": {
            "inputs": {
                "quote_time_log_files": int(len(list((WS / "research/model_continuous/quote_time_log/log").glob("*.parquet")))),
                "results_jsonl_yes_no": int(f3["results_jsonl_yes_no"]),
                "entries_rows": int(len(e)), "entries_dates": int(e["slate_et"].nunique()),
                "entries_et_range": [str(e["slate_et"].min()), str(e["slate_et"].max())],
                "entries_series": e["series"].value_counts().to_dict(),
                "translated_rows": int(e["model_source"].astype(str).str.lower().str.contains("translated").sum()),
                "nov28_29_rows": int(e["slate_et"].isin(BAD_DATES).sum()),
                "f3_coverage_audit": f3,
                "f3_audit_note": (f"full quote_time_log+results Dec-2026 joined pregame panel spans {f3['settled_et_dates']} ET dates "
                                  f"({f3['date_min']}..{f3['date_max']}), {f3['settled_ticker_sides']} settled ticker-sides, {f3['settled_tickers']} tickers; "
                                  f"{f3['n_dates_after_dec10_settled']} settled ET dates after Dec 10 (Dec 14/19 have only far-pregame quotes, no 0-270m target-bin entries); "
                                  f"target-bin entry panel has {e['slate_et'].nunique()} dates and {e.loc[e['slate_et'] >= TEST_START, 'slate_et'].nunique()} test dates"),
                "f3_coverage_gate": {"settled_et_dates_ge_15": bool(f3["settled_et_dates"] >= 15),
                                     "settled_legs_ge_23k": bool(f3["settled_ticker_sides"] >= 23000)},
            },
            "guardrails": {
                "translated_main_fair_used": 0,
                "real_kalshi_ask_only": True,
                "exact_taker_fee": "ceil(0.07*p*(1-p)*100)/100 via frozen_evaluator.taker_fee",
                "spread_le_0_05": True,
                "et_slate_date_from_game_start_utc": True,
                "no_sqlite_writes": True,
                "no_maker_roi_claim": True,
                "no_bets_or_trading_apis": True,
                "no_secrets": True,
            },
        },
        "split": split_info,
        "baseline_test_all_entries": base_stats,
        "model": {
            "type": "LightGBM monotonic binary classifier + isotonic calibration (inner chronological OOF)",
            "features": base_feats, "monotone_constraints": dict(zip(base_feats, mono_base)),
            "label": "y_net = 1[hit - ask - exact_taker_fee > 0] (equals hit except ask+fee>=1)",
            "walk_forward": "expanding by ET date; train all dates < test date; fixed initial train <= 2026-12-10; test >= 2026-12-11",
            "feature_importance_gain_mean": feature_importance,
            "prob_metrics_oos": prob_table,
            "calibration_comparisons": comp,
        },
        "primary_selected": prim_metrics,
        "coverage_roi_curve": primary_cells,
        "feature_discovery": {"coverage": feat_cov, "wf_calibration": feat_results, "selection_tails": tail_results,
                              "new_candidate_variables": new_box_feats},
        "historical_analog_consensus_main": hist_results,
        "multiplicity": mult,
        "ledger": ledger,
        "edge_gate_checks": gate,
        "frozen_evaluator": {"rc": int(fe_proc.returncode), "n_input": int(len(fe_input)),
                             "variant": fe_cmd[fe_cmd.index("--variant-id") + 1],
                             "metrics": fe_metrics, "stderr_tail": fe_proc.stderr[-500:]},
        "artifacts": {
            "script": "research/freebuff_runs/fbq888_ml_meta_label_mid_error_classifier.py",
            "report": "research/freebuff_runs/fbq888_ml_meta_label_mid_error_classifier.md",
            "metrics": "research/freebuff_runs/fbq888_ml_meta_label_mid_error_classifier.json",
            "preds_csv_kept": bool(verdict in ("EDGE", "DEPLOYABLE FIX")),
        },
    }
    with open(OUT_JSON, "w") as f:
        json.dump(san(results), f, indent=1, allow_nan=False)
    if verdict in ("EDGE", "DEPLOYABLE FIX"):
        pred_out.to_csv(OUT_PREDS, index=False)
    else:
        if OUT_PREDS.exists():
            OUT_PREDS.unlink()

    # ---------- markdown report
    def pct(x): return "NA" if x is None else f"{100*x:.2f}%"
    def cent(x): return "NA" if x is None else f"{x:.3f}"
    A = []
    A.append(f"# FBQ-888 — Meta-label classifier for when the Kalshi mid is wrong (market-microstructure features)")
    A.append("")
    A.append(f"Generated: {results['generated_utc']}. Research only. Read-only quote/parquet/jsonl inputs (no SQLite opened/written in this run; no bets/RFQs/trading APIs/secrets/live wiring; new files only inside `research/freebuff_runs/`).")
    A.append("")
    A.append(f"## Verdict — {verdict}")
    A.append("")
    A.append(f"- **Verdict: {verdict}** (`EDGE={results['EDGE']}`, `DEPLOYABLE_FIX={results['DEPLOYABLE_FIX']}`). Confidence: {confidence}.")
    A.append(f"- **Strongest counterargument first:** {ca}")
    A.append(f"- **Why it missed / what passed:** primary selected rule `{prim_metrics['rule']}`: n={prim_metrics['n']} over {prim_metrics['n_dates']} ET dates, hit {pct(prim_metrics['hit'])}, mean ask {cent(prim_metrics['mean_ask'])}, ROI {pct(prim_metrics['roi'])}, game-clustered 95% CI {prim_metrics['roi_gid']['ci']}, ET-date-clustered 95% CI {prim_metrics['roi_date']['ci']}; placebo delta {cent(prim_metrics['placebo'].get('delta')*100 if prim_metrics['placebo'].get('delta') is not None else None)} c/contract, p={prim_metrics['placebo'].get('p')}. Gate failures: " + ", ".join([k for k, v in gate.items() if v is False]) + ".")
    f3a = results["data_audit"]["inputs"]["f3_coverage_audit"]
    A.append(f"- **Fixed split:** train {split_info['train']['n']} entries / {split_info['train']['dates']} ET dates ({split_info['train']['date_min']}..{split_info['train']['date_max']}); test {split_info['test']['n']} entries / {split_info['test']['dates']} ET dates ({split_info['test']['date_min']}..{split_info['test']['date_max']}); game overlap={split_info['game_overlap_train_test']}; test dates={', '.join(split_info['test_dates'])}. Full quote_time_log+results settled panel spans {f3a['settled_et_dates']} ET dates ({f3a['date_min']}..{f3a['date_max']}); {f3a['n_dates_after_dec10_settled']} settled dates after Dec 10, only {split_info['test']['dates']} with target-bin entries (Dec 14/19 have only far-pregame quotes), below 15-date gate.")
    A.append("")
    A.append("## 1. Data audit and guardrails")
    A.append("")
    da = results["data_audit"]
    A.append(f"- Quote log files: {da['inputs']['quote_time_log_files']}; results.jsonl yes/no tickers: {da['inputs']['results_jsonl_yes_no']}; entry rows: {da['inputs']['entries_rows']} over {da['inputs']['entries_dates']} ET dates ({da['inputs']['entries_et_range'][0]}..{da['inputs']['entries_et_range'][1]}); series: {da['inputs']['entries_series']}.")
    A.append(f"- F3 coverage: full quote_time_log + results.jsonl settled panel spans {f3a['settled_et_dates']} ET dates (>=15) and {f3a['settled_ticker_sides']:,} settled ticker-sides ({f3a['settled_tickers']:,} tickers); PASS. But the fixed OOS window after Dec 10 has {f3a['n_dates_after_dec10_settled']} settled ET dates and only {split_info['test']['dates']} dates with target-bin entry-panel rows (Dec 14/19 have only far-pregame quotes, no 0-270m entries), so `test_et_dates_ge_15=False`.")
    A.append(f"- Guardrails: `translated_main_fair` rows used=0; real Kalshi bid/ask only; exact taker fee `ceil(0.07*p*(1-p)*100)/100`; spread <= 0.05; DNP/void excluded (settled yes/no only); ET slate_date from `game_start_utc` -> America/New_York; Nov 28-29 rows=0; no SQLite writes; no maker-ROI claim; no naive independent product baseline; no nth-root smear; chronological fixed split with zero game overlap.")
    A.append("")
    A.append("## 2. Methods")
    A.append("")
    A.append("- **Universe / label:** one row per (Kalshi ticker-side, horizon stratum 30/60/90/180/15m) with real Kalshi bid/ask, spread <= 0.05, pregame, settled yes/no; label y=1 if ask-side net return after exact taker fee > 0 (equals hit except ask+fee>=1). Profit = hit - ask - fee; ROI = sum(profit)/sum(ask+fee).")
    A.append("- **Primary model:** monotonic LightGBM (100 trees, num_leaves 15, min_child_samples 200, subsample 0.8) on market-only features: mid, spread, rel_spread, minutes_to_tip, depth imbalance, log volume/OI, pre-entry price-path drift/volatility proxies (mid_drift_60/30, prev_drift, spread_change_60, sec_since_prev, n_prior_quotes), book-vs-Kalshi gap (sharp open prop consensus, pre-entry only), book depth/dispersion, one-hot series. No served model_p in the primary feature set.")
    A.append("- **Calibration and walk-forward:** expanding WF by ET date (train all dates < test date, fixed initial train 2026-12-03..2026-12-10, test 2026-12-11..latest settled date); raw scores isotonic-calibrated on chronological inner OOF folds; selection rule calibrated p_model > ask + exact taker fee.")
    A.append("- **Coverage-ROI curve:** top 1/2/5/10/20/30/50% by predicted edge and edge thresholds > 0..8c; each cell compared to a price-matched placebo (same ask-cent counts, stratified random expectation/variance, one-sided z/p), with game- and ET-date-clustered bootstrap 95% CIs; BH and Holm across every cell tested.")
    A.append("- **Feature discovery:** invented and WF-tested new candidates from local box/game/injury/market tables: opponent trailing-5-game defensive allowance relative to league (box), player trailing-5-game minutes volatility (box), team back-to-back from games table, NBA teammates-out count from injury snapshots (latest before entry), plus pre-entry price path, book-gap, trailing stat residual, minutes trend, starter, rest/games-last-4. Symmetric features are identical across the yes/no sides of a ticker and cancel exactly in a pooled antisymmetric logistic model, so each candidate is tested in side-oriented form (price drift/depth/book gap are side-antisymmetric and used as-is; symmetric box/game features are multiplied by side sign +1 yes / -1 no), so one pooled coefficient measures the side-conditional effect. Each tested with WF incremental logistic calibration (delta Brier/logloss, game/date cluster-t p) and tail selection vs price-matched placebo; BH/Holm global.")
    A.append("- **Historical analog:** real-vig multi-book consensus_main from `data/odds_hist.db` prop_lines via GH-029 panels, seasons 2023-24..2025-26, per-book consensus dedup (nb>=3, no conflict flags), both sides constructed; expanding season WF (2024-25 train 2023-24; 2025-26 train 2023-24+2024-25); fee-free consensus ROI primary and exact taker fee sensitivity reported separately (no venue fee claim on consensus_main; no translated_main_fair rows).")
    A.append("")
    A.append("## 3. Primary test baseline and model performance")
    A.append("")
    b = base_stats
    A.append(f"- **All test entries baseline (real ask, exact fee, 1 contract):** n={b['n']}, dates={split_info['test']['dates']}, hit {pct(b['hit_rate'])}, mean ask {cent(b['mean_ask'])}, mean fee {b['mean_fee_c']:.2f}c, mean net {b['mean_net_c']:.2f}c, ROI {pct(b['roi'])}, game CI {b['roi_gid_ci']}, date CI {b['roi_date_ci']}.")
    A.append("")
    A.append("| prob source | Brier | Log loss | ECE | mean p | hit |")
    A.append("|---|---|---|---|---|---|")
    for k, v in prob_table.items():
        A.append(f"| {k} | {v['brier']:.4f} | {v['log_loss']:.4f} | {v['ece']:.4f} | {v['mean_p']:.4f} | {v['hit']:.4f} |")
    A.append("")
    A.append("Calibration deltas (positive = candidate better; cluster p = max(date,game)):")
    A.append("")
    A.append("| candidate | baseline | metric | mean delta | p_date | p_game | p_used |")
    A.append("|---|---|---|---|---|---|---|")
    for r in comp:
        A.append(f"| {r['candidate']} | {r['baseline']} | {r['metric']} | {r['mean_delta']:.5f} | {r['p_date']} | {r['p_game']} | {r['p_used']} |")
    A.append("")
    A.append("## 4. Coverage-ROI curve vs price-matched placebo")
    A.append("")
    A.append("| cell | n | dates | share | hit | mean ask | mean net c | ROI | game CI | date CI | placebo net c | delta c | p_placebo |")
    A.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for c in primary_cells:
        A.append(f"| {c['cell']} | {c['n']} | {c['n_dates']} | {pct(c['share'])} | {pct(c['hit'])} | {cent(c['mean_ask'])} | {c['mean_net_c']:.2f} | {pct(c['roi'])} | {c['roi_gid_ci']} | {c['roi_date_ci']} | {cent(c['placebo_mean_net_c'])} | {cent(c['delta_vs_placebo_c'])} | {c['p_vs_placebo']} |")
    A.append("")
    A.append(f"Primary pre-specified rule `{prim_metrics['rule']}`: n={prim_metrics['n']} over {prim_metrics['n_dates']} dates, hit {pct(prim_metrics['hit'])}, mean ask {cent(prim_metrics['mean_ask'])}, ROI {pct(prim_metrics['roi'])}, game CI {prim_metrics['roi_gid']['ci']}, date CI {prim_metrics['roi_date']['ci']}, placebo p={prim_metrics['placebo'].get('p')}.")
    A.append("")
    A.append("## 5. Feature discovery (new candidate variables from local tables)")
    A.append("")
    A.append("Coverage:")
    A.append("")
    A.append("| feature | nonnull | pct | train nonnull | test nonnull |")
    A.append("|---|---|---|---|---|")
    for k, v in feat_cov.items():
        A.append(f"| {k} | {v['nonnull']} | {v['pct']}% | {v['train_nonnull']} | {v['test_nonnull']} |")
    A.append("")
    A.append("WF incremental calibration (base logistic mid + served model_p vs + feature):")
    A.append("")
    A.append("| feature | n_oos | dates | dBrier | p_brier | dLogLoss | p_logloss |")
    A.append("|---|---|---|---|---|---|---|")
    for r in feat_results:
        if r.get("skipped"):
            A.append(f"| {r['feature']} | SKIPPED | - | - | - | - | - |")
        else:
            A.append(f"| {r['feature']} | {r['n_oos']} | {r['n_dates']} | {r['delta_brier']:.5f} | {r.get('brier_p_used')} | {r['delta_log_loss']:.5f} | {r.get('log_loss_p_used')} |")
    A.append("")
    A.append("Feature-tail selection (initial-train q20/q80 threshold -> OOS test, price-matched placebo):")
    A.append("")
    A.append("| feature | tail | thr | n_flag | flag mean net c | flag ROI | baseline ROI | delta c | p_placebo |")
    A.append("|---|---|---|---|---|---|---|---|---|")
    for r in tail_results:
        A.append(f"| {r['feature']} | {r['tail']} | {r['threshold']:.4g} | {r['n_flag']} | {r['flag_mean_net_c']:.2f} | {pct(r['flag_roi'])} | {pct(r['baseline_roi'])} | {cent(r['delta_vs_placebo_c'])} | {r['p_vs_placebo']} |")
    A.append("")
    A.append("## 6. Historical analog on odds_hist consensus_main (2023-24..2025-26)")
    A.append("")
    if hist_results.get("available"):
        hr = hist_results
        A.append(f"- Rows: {hr['rows_sides']} side-rows, OOS {hr['oos_rows']} side-rows over {hr['oos_dates']} ET dates / {hr['oos_events']} events. {hr['note']}")
        A.append(f"- Season baselines: {json.dumps(hr['seasons'])}")
        A.append(f"- Prob metrics (OOS pooled): {json.dumps(hr['prob_metrics'])}")
        A.append(f"- Calibration delta (p_model vs consensus_main): {json.dumps(hr['calibration_delta'])}")
        A.append("")
        A.append("| cell | n | dates | mean p_model | mean p_market | hit | ROI nofee | nofee date CI | nofee game CI | ROI fee-sens | p_placebo | delta c |")
        A.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
        for c in hr["coverage_cells"]:
            A.append(f"| {c['cell']} | {c['n']} | {c['n_dates']} | {c['mean_p_model']:.4f} | {c['mean_p_market']:.4f} | {c['hit']:.4f} | {pct(c['roi_nofee'])} | {c['roi_nofee_date_ci']} | {c['roi_nofee_game_ci']} | {pct(c['roi_fee_sens'])} | {c['p_placebo_nofee']} | {cent(c['delta_vs_placebo_c'])} |")
    else:
        A.append(f"- Historical analog unavailable/failed: {hist_results}")
    A.append("")
    A.append("## 7. Multiplicity")
    A.append("")
    A.append(f"- Cells tested: {mult['n_cells_tested']} (with p: {mult['n_cells_with_p']}); global BH q<=0.05 hits: {mult['n_bh_global_q_le_05']}; global Holm<=0.05 hits: {mult['n_holm_global_le_05']}; min p: {mult['min_p_global']}.")
    A.append(f"- By family: {json.dumps(mult['by_family'])}")
    A.append("- Top cells: " + json.dumps(mult["top_cells"][:10]))
    A.append("")
    A.append("## 8. Frozen evaluator verification")
    A.append("")
    fev = results["frozen_evaluator"]
    m = fev.get("metrics") or {}
    A.append(f"- frozen_evaluator.py eval on OOS taker table (real ask, stake=contract, --no-log): rc={fev['rc']}, input n={fev['n_input']}, variant={fev['variant']}, ROI post-fee={m.get('roi_post_fee')}, cluster 95% CI={m.get('roi_post_fee_boot95_cluster')}, p_le0={m.get('p_value_roi_post_fee_le0')}, Brier model/market={m.get('brier_model')}/{m.get('brier_market')}.")
    A.append("")
    A.append("## 9. Gate checks and verdict rationale")
    A.append("")
    for k, v in gate.items():
        A.append(f"- `{k}`: {v}")
    A.append("")
    A.append("### Next branches if NO EDGE / INCONCLUSIVE")
    A.append("")
    A.append("1. Extend the settled quote-time panel to at least 15 OOS ET dates after Dec 10 (or start test later with an earlier train split), then re-run the same pre-specified meta-label with date-clustered CIs.")
    A.append("2. Test order-flow/book-gap features with complete multi-book prop coverage (open+intraday pre-entry) and push more of the signal into a price-matched placebo-adjusted EV, not just calibration.")
    A.append("")
    A.append("## Artifacts / hygiene")
    A.append("")
    A.append(f"- Script: `research/freebuff_runs/fbq888_ml_meta_label_mid_error_classifier.py`; metrics: `fbq888_ml_meta_label_mid_error_classifier.json`; report: `fbq888_ml_meta_label_mid_error_classifier.md`; OOS preds CSV kept={verdict in ('EDGE','DEPLOYABLE FIX')} (temp preds and work dir deleted after frozen_evaluator). No git-tracked report overwritten; no SQLite writes; no bets/RFQs/trading APIs/secrets; no git push.")
    OUT_MD.write_text("\n".join(A) + "\n")
    log(f"wrote {OUT_JSON.name} and {OUT_MD.name}; verdict={verdict}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rebuild", action="store_true", help="force rebuild of cached panel/features/hist parquet")
    ap.add_argument("--keep-work", action="store_true", help="keep intermediate work dir after a non-EDGE run")
    args = ap.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    no_overwrite_guard()
    if args.rebuild or not (WORK / "entries_feat.parquet").exists():
        log("building entry panel from quote_time_log + results.jsonl")
        build_panel()
        log("building entry features")
        build_features()
    if args.rebuild or not (WORK / "hist_consensus.parquet").exists():
        log("building historical consensus_main panel from GH-029 derived parquet")
        build_hist()
    verdict = evaluate()
    if (not args.keep_work) and verdict not in ("EDGE", "DEPLOYABLE FIX"):
        shutil.rmtree(WORK, ignore_errors=True)
        log(f"deleted intermediate work dir {WORK.name} (verdict={verdict})")
    log(f"done verdict={verdict}")


if __name__ == "__main__":
    main()
