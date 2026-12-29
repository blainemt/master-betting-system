#!/usr/bin/env python3
"""Build compact real-Kalshi Dec-2026 panels + period panel + sharp book fair panel.
Research only. Read-only inputs; writes only inside research/freebuff_runs/sharp_struct_work/.
"""
import os, json, re, glob, unicodedata, datetime, warnings
import numpy as np
import pandas as pd
import duckdb

warnings.filterwarnings("ignore")
ROOT = "/workspace/master-betting"
WORK = os.path.join(ROOT, "research/freebuff_runs/sharp_struct_work")
IN = os.path.join(WORK, "inputs")
os.makedirs(IN, exist_ok=True)

QTL_GLOB = os.path.join(ROOT, "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
B19D = os.path.join(ROOT, "research/runpod_gpu/batch19_build/data")
BOOK = os.path.join(B19D, "book_game_snapshots_dec.parquet")

PRO_TEAMS = {
 "NBA": ["ATL","BOS","BKN","CHA","CHI","CLE","DAL","DEN","DET","GSW","HOU","IND","LAC","LAL","MEM","MIA","MIL","MIN","NOP","NYK","OKC","ORL","PHI","PHX","POR","SAC","SAS","TOR","UTA","WAS"],
 "NHL": ["ANA","BOS","BUF","CGY","CAR","CHI","COL","CBJ","DAL","DET","EDM","FLA","LA","MIN","MTL","NSH","NJ","NYI","NYR","OTT","PHI","PIT","SJ","SEA","STL","TB","TOR","UTA","VAN","VGK","WSH","WPG"],
 "NFL": ["ARI","ATL","BAL","BUF","CAR","CHI","CIN","CLE","DAL","DEN","DET","GB","HOU","IND","JAC","KC","LV","LAC","LAR","MIA","MIN","NE","NO","NYG","NYJ","PHI","PIT","SF","SEA","TB","TEN","WAS"],
}
# canonical -> team_games codes (team_games uses NBA GSW/NOP/NYK/SAS/UTA/WAS; NHL LA/NJ/SJ/TB; NFL JAC/LAR/WAS)
TEAM_ALIAS = {
 "NBA": {"GS":"GSW","NO":"NOP","NY":"NYK","SA":"SAS","UTAH":"UTA","WSH":"WAS"},
 "NHL": {"LAK":"LA","NJD":"NJ","SJS":"SJ","TBL":"TB","ARZ":"ARI"},
 "NFL": {"JAX":"JAC","LA":"LAR","WSH":"WAS"},
}
NBA_FULL = {
 "Atlanta Hawks":"ATL","Boston Celtics":"BOS","Brooklyn Nets":"BKN","Charlotte Hornets":"CHA",
 "Chicago Bulls":"CHI","Cleveland Cavaliers":"CLE","Dallas Mavericks":"DAL","Denver Nuggets":"DEN",
 "Detroit Pistons":"DET","Golden State Warriors":"GSW","Houston Rockets":"HOU","Indiana Pacers":"IND",
 "Los Angeles Clippers":"LAC","Los Angeles Lakers":"LAL","Memphis Grizzlies":"MEM","Miami Heat":"MIA",
 "Milwaukee Bucks":"MIL","Minnesota Timberwolves":"MIN","New Orleans Pelicans":"NOP","New York Knicks":"NYK",
 "Oklahoma City Thunder":"OKC","Orlando Magic":"ORL","Philadelphia 76ers":"PHI","Phoenix Suns":"PHX",
 "Portland Trail Blazers":"POR","Sacramento Kings":"SAC","San Antonio Spurs":"SAS","Toronto Raptors":"TOR",
 "Utah Jazz":"UTA","Washington Wizards":"WAS"}
NFL_FULL = {
 "Arizona Cardinals":"ARI","Atlanta Falcons":"ATL","Baltimore Ravens":"BAL","Buffalo Bills":"BUF",
 "Carolina Panthers":"CAR","Chicago Bears":"CHI","Cincinnati Bengals":"CIN","Cleveland Browns":"CLE",
 "Dallas Cowboys":"DAL","Denver Broncos":"DEN","Detroit Lions":"DET","Green Bay Packers":"GB",
 "Houston Texans":"HOU","Indianapolis Colts":"IND","Jacksonville Jaguars":"JAC","Kansas City Chiefs":"KC",
 "Las Vegas Raiders":"LV","Los Angeles Chargers":"LAC","Los Angeles Rams":"LAR","Miami Dolphins":"MIA",
 "Minnesota Vikings":"MIN","New England Patriots":"NE","New Orleans Saints":"NO","New York Giants":"NYG",
 "New York Jets":"NYJ","Philadelphia Eagles":"PHI","Pittsburgh Steelers":"PIT","San Francisco 49ers":"SF",
 "Seattle Seahawks":"SEA","Tampa Bay Buccaneers":"TB","Tennessee Titans":"TEN","Washington Commanders":"WAS"}
NHL_FULL = {
 "Anaheim Ducks":"ANA","Boston Bruins":"BOS","Buffalo Sabres":"BUF","Calgary Flames":"CGY",
 "Carolina Hurricanes":"CAR","Chicago Blackhawks":"CHI","Colorado Avalanche":"COL","Columbus Blue Jackets":"CBJ",
 "Dallas Stars":"DAL","Detroit Red Wings":"DET","Edmonton Oilers":"EDM","Florida Panthers":"FLA",
 "Los Angeles Kings":"LA","Minnesota Wild":"MIN","Montréal Canadiens":"MTL","Montreal Canadiens":"MTL",
 "Nashville Predators":"NSH","New Jersey Devils":"NJ","New York Islanders":"NYI","New York Rangers":"NYR",
 "Ottawa Senators":"OTT","Philadelphia Flyers":"PHI","Pittsburgh Penguins":"PIT","San Jose Sharks":"SJ",
 "Seattle Kraken":"SEA","St Louis Blues":"STL","St. Louis Blues":"STL","Tampa Bay Lightning":"TB",
 "Toronto Maple Leafs":"TOR","Utah Hockey Club":"UTA","Utah Mammoth":"UTA","Vancouver Canucks":"VAN",
 "Vegas Golden Knights":"VGK","Washington Capitals":"WSH","Winnipeg Jets":"WPG"}

def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z0-9 ]", " ", s).strip()

FULL2CODE = {
 "NBA": {norm_name(k): v for k, v in NBA_FULL.items()},
 "NFL": {norm_name(k): v for k, v in NFL_FULL.items()},
 "NHL": {norm_name(k): v for k, v in NHL_FULL.items()},
}
def norm_team(sport, c):
    c = str(c or "").strip().upper()
    return TEAM_ALIAS.get(sport, {}).get(c, c)

MONTHS = {m: i for i, m in enumerate(["JAN","FEB","MAR","APR","MAY","JUN","JUL","AUG","SEP","OCT","NOV","DEC"], 1)}
def parse_event_date(ev):
    m = re.match(r"^(\d{2})([A-Z]{3})(\d{2})", str(ev))
    if not m:
        return None
    yy, mon, dd = m.groups()
    return f"{2000+int(yy):04d}-{MONTHS[mon]:02d}-{int(dd):02d}"

def split_token(tok, sport):
    codes = set(PRO_TEAMS.get(sport, []))
    for k in range(2, len(str(tok)) - 1):
        a, b = str(tok)[:k], str(tok)[k:]
        if a in codes and b in codes:
            return a, b
    return None, None

def extract_event(ticker):
    p = str(ticker).split("-")
    if len(p) < 2:
        return None, None
    ev = p[1]
    return parse_event_date(ev), ev[7:]

# =========================== 1. Sharp consensus game fair ===========================
def build_sharp_game():
    print("[1] building sharp Dec-2026 game consensus", flush=True)
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'; SET threads=1;")
    q = f"""
    WITH raw AS (
      SELECT UPPER(sport) AS sport,
             strftime(timezone('America/New_York', CAST(commence_time AS TIMESTAMPTZ)), '%Y-%m-%d') AS slate,
             event_id, snapshot_ts, home_team, away_team, bookmaker, market, outcome,
             CAST(point AS DOUBLE) AS point,
             CASE WHEN CAST(price AS DOUBLE) > 0 THEN 100.0/(CAST(price AS DOUBLE)+100.0)
                  ELSE (-CAST(price AS DOUBLE))/((-CAST(price AS DOUBLE))+100.0) END AS imp,
             CAST(lead_h AS DOUBLE) AS lead_h
      FROM read_parquet('{BOOK}')
      WHERE sport IN ('nba','nfl','nhl') AND price IS NOT NULL AND point IS NOT NULL OR
            (sport IN ('nba','nfl','nhl') AND price IS NOT NULL AND market='h2h')
    ),
    prep AS (
      SELECT *, CASE market WHEN 'h2h' THEN 'moneyline' ELSE market END AS mkt,
             CASE WHEN market='spreads' THEN ABS(point) ELSE COALESCE(point, 0) END AS line_key
      FROM raw
    ),
    sums AS (
      SELECT event_id, snapshot_ts, bookmaker, mkt, line_key, SUM(imp) AS sum_imp, COUNT(*) AS n_out,
             MIN(lead_h) AS lead_h
      FROM prep GROUP BY 1,2,3,4,5
    ),
    devig AS (
      SELECT p.sport, p.slate, p.event_id, p.snapshot_ts, p.home_team, p.away_team, p.bookmaker,
             p.mkt, p.line_key, p.outcome, p.point, p.imp / s.sum_imp AS fair, p.lead_h
      FROM prep p JOIN sums s USING(event_id, snapshot_ts, bookmaker, mkt, line_key)
      WHERE s.n_out = 2
    ),
    latest AS (
      SELECT *, ROW_NUMBER() OVER (PARTITION BY event_id, mkt, line_key, bookmaker, outcome
                                   ORDER BY lead_h ASC, snapshot_ts DESC) AS rn
      FROM devig
    )
    SELECT sport, slate, home_team, away_team, mkt, line_key,
           CASE WHEN mkt='moneyline' THEN outcome
                WHEN mkt='totals' THEN LOWER(outcome)
                WHEN mkt='spreads' THEN outcome END AS outcome,
           point,
           MEDIAN(fair) AS fair_prob, COUNT(*) AS n_books, AVG(lead_h) AS lead_h
    FROM latest WHERE rn = 1
    GROUP BY 1,2,3,4,5,6,7,8
    """
    df = con.execute(q).fetchdf()
    con.close()
    # normalize team codes
    def map_team(row, col):
        sp = row["sport"]
        return FULL2CODE.get(sp, {}).get(norm_name(row[col]), None)
    df["home_code"] = df.apply(lambda r: map_team(r, "home_team"), axis=1)
    df["away_code"] = df.apply(lambda r: map_team(r, "away_team"), axis=1)
    # map outcome for spreads/h2h (full team names) to code
    def map_out(row):
        if row["mkt"] == "totals":
            return row["outcome"]
        return FULL2CODE.get(row["sport"], {}).get(norm_name(row["outcome"]), None)
    df["out_code"] = df.apply(map_out, axis=1)
    df = df[df["home_code"].notna() & df["away_code"].notna()].copy()
    df = df[df["slate"] <= "2026-12-26"].copy()
    df = df[["sport","slate","home_code","away_code","mkt","line_key","point","outcome","out_code",
             "fair_prob","n_books","lead_h"]]
    out = os.path.join(IN, "sharp_dec_game.parquet")
    df.to_parquet(out, index=False)
    print("   sharp rows", len(df), "dates", df.slate.nunique(),
          "by mkt", df.mkt.value_counts().to_dict(), flush=True)

# =========================== 2. Kalshi Dec main panel ===========================
def build_kalshi_main():
    print("[2] building Kalshi Dec-2026 pregame panel", flush=True)
    con = duckdb.connect()
    con.execute("SET memory_limit='450MB'; SET threads=1;")
    pt_hour = "EXTRACT(hour FROM timezone('America/Los_Angeles', CAST(snapshot_ts_utc AS TIMESTAMPTZ))) + EXTRACT(minute FROM timezone('America/Los_Angeles', CAST(snapshot_ts_utc AS TIMESTAMPTZ)))/60.0"
    q = f"""
    WITH raw AS (
      SELECT ticker, side, sport, series, market_type, event_ticker, game_key, player, team,
             line, game_start_utc, snapshot_id, snapshot_ts_utc, snapshot_ts_pt, minutes_to_tip,
             bid, ask, yes_bid_size AS bid_size, yes_ask_size AS ask_size, volume, open_interest, injury_status,
             strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS slate_date,
             {pt_hour} AS pt_hour,
             CASE WHEN minutes_to_tip >= 1440 THEN '24h+'
                  WHEN minutes_to_tip >= 360  THEN '6-24h'
                  WHEN minutes_to_tip >= 60   THEN '1-6h'
                  ELSE '0-1h' END AS win
      FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE snapshot_id < '20261227' AND pregame=true AND ask_valid=true AND minutes_to_tip > 0
        AND sport IN ('NBA','NHL','NFL')
        AND bid IS NOT NULL AND ask IS NOT NULL AND bid > 0 AND ask > 0 AND ask < 1
    ),
    ranked AS (
      SELECT *,
        ROW_NUMBER() OVER (PARTITION BY ticker, side
          ORDER BY CASE WHEN minutes_to_tip <= 120 THEN 0 ELSE 1 END, minutes_to_tip ASC, snapshot_ts_utc DESC, snapshot_id DESC) rn_main,
        ROW_NUMBER() OVER (PARTITION BY ticker, side, win
          ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC, snapshot_id DESC) rn_win,
        ROW_NUMBER() OVER (PARTITION BY ticker, side
          ORDER BY minutes_to_tip DESC, snapshot_ts_utc ASC, snapshot_id ASC) rn_first
      FROM raw
    ),
    main AS (
      SELECT ticker, side, sport, series, market_type, event_ticker, game_key, player, team, line,
             game_start_utc, slate_date, snapshot_ts_utc, minutes_to_tip, bid, ask, bid_size, ask_size,
             volume, open_interest, injury_status, win AS win_main
      FROM ranked WHERE rn_main = 1
    ),
    agg AS (
      SELECT ticker, side,
        MAX(CASE WHEN rn_win=1 AND win='0-1h' THEN ask END) AS ask_0_1,
        MAX(CASE WHEN rn_win=1 AND win='0-1h' THEN bid END) AS bid_0_1,
        MAX(CASE WHEN rn_win=1 AND win='1-6h' THEN ask END) AS ask_1_6,
        MAX(CASE WHEN rn_win=1 AND win='1-6h' THEN bid END) AS bid_1_6,
        MAX(CASE WHEN rn_win=1 AND win='6-24h' THEN ask END) AS ask_6_24,
        MAX(CASE WHEN rn_win=1 AND win='6-24h' THEN bid END) AS bid_6_24,
        MAX(CASE WHEN rn_win=1 AND win='24h+' THEN ask END) AS ask_24p,
        MAX(CASE WHEN rn_win=1 AND win='24h+' THEN bid END) AS bid_24p,
        MAX(CASE WHEN rn_first=1 THEN ask END) AS first_ask,
        MAX(CASE WHEN rn_first=1 THEN minutes_to_tip END) AS first_mtt,
        MIN(CASE WHEN pt_hour >= 0.5 AND pt_hour < 4.5 THEN ask END) AS overnight_min_ask,
        MAX(CASE WHEN pt_hour >= 0.5 AND pt_hour < 4.5 THEN ask END) AS overnight_max_ask,
        COUNT(CASE WHEN pt_hour >= 0.5 AND pt_hour < 4.5 THEN 1 END) AS n_overnight
      FROM ranked GROUP BY 1,2
    ),
    ov AS (
      SELECT ticker, side,
        MAX(CASE WHEN rn_e=1 THEN ask END) AS overnight_first_ask,
        MAX(CASE WHEN rn_l=1 THEN ask END) AS overnight_last_ask
      FROM (
        SELECT ticker, side, ask,
          ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip DESC, snapshot_ts_utc ASC) rn_e,
          ROW_NUMBER() OVER (PARTITION BY ticker, side ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) rn_l
        FROM raw WHERE pt_hour >= 0.5 AND pt_hour < 4.5
      ) GROUP BY 1,2
    )
    SELECT m.*, a.ask_0_1, a.bid_0_1, a.ask_1_6, a.bid_1_6, a.ask_6_24, a.bid_6_24,
           a.ask_24p, a.bid_24p, a.first_ask, a.first_mtt, a.overnight_min_ask, a.overnight_max_ask,
           a.n_overnight, o.overnight_first_ask, o.overnight_last_ask
    FROM main m
    LEFT JOIN agg a ON m.ticker=a.ticker AND m.side=a.side
    LEFT JOIN ov o ON m.ticker=a.ticker AND m.side=a.side
    WHERE m.slate_date <= '2026-12-26'
    """
    df = con.execute(q).fetchdf()
    con.close()
    print("   kalshi main rows", len(df), "tickers", df.ticker.nunique(),
          "dates", df.slate_date.nunique(), "sports", df.sport.value_counts().to_dict(), flush=True)
    return df

def settle_kalshi(df):
    print("[3] settling Kalshi Dec panel", flush=True)
    res = {}
    with open(RESULTS) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                r = json.loads(line)
            except Exception:
                continue
            t = r.get("ticker"); v = r.get("result")
            if t and v in ("yes", "no"):
                res[t] = v
    # score games
    ALIAS = {"NBA": {"GS":"GSW","NO":"NOP","NY":"NYK","SA":"SAS","UTAH":"UTA","WSH":"WAS"},
             "NFL": {"JAX":"JAC","LA":"LAR"}, "NHL": {"LAK":"LA","NJD":"NJ","SJS":"SJ","TBL":"TB"}}
    games = {}
    def add_games(sport, dfg, dcol, acol, hcol, sa_col, sh_col):
        for r in dfg.itertuples(index=False):
            d = str(getattr(r, dcol))[:10]
            if not ("2026-12-03" <= d <= "2026-12-26"):
                continue
            a = str(getattr(r, acol)); h = str(getattr(r, hcol))
            sa = getattr(r, sa_col); sh = getattr(r, sh_col)
            if pd.isna(sa) or pd.isna(sh):
                continue
            a = ALIAS.get(sport, {}).get(a, a); h = ALIAS.get(sport, {}).get(h, h)
            games[(sport, d, a + h)] = (a, h, float(sa), float(sh))
    add_games("NBA", pd.read_parquet(os.path.join(B19D, "nba_games.parquet")), "date", "away", "home", "away_score", "home_score")
    add_games("NFL", pd.read_parquet(os.path.join(B19D, "nfl_games.parquet")), "gameday", "away_team", "home_team", "away_score", "home_score")
    add_games("NHL", pd.read_parquet(os.path.join(B19D, "nhl_games.parquet")), "date", "away", "home", "away_score", "home_score")
    game_mask = df.series.str.contains("TOTAL|SPREAD|GAME", regex=True)
    g = df[game_mask].copy()
    score_added = 0; miss = 0
    for i, row in g.iterrows():
        t = row["ticker"]
        if t in res:
            continue
        sp = str(row["sport"]).upper(); sr = row["series"]
        parts = t.split("-")
        if len(parts) < 3:
            continue
        ev = parts[1]; suf = parts[2]
        d = parse_event_date(ev)
        tok = ev[7:] if ev else None
        key = (sp, d, tok)
        if key not in games:
            miss += 1; continue
        a, h, sa, sh = games[key]
        tot = sa + sh
        line = float(row["line"]) if pd.notna(row["line"]) else None
        rv = None
        if "TOTAL" in sr:
            if line is None: continue
            rv = "yes" if tot > line else "no"
        elif "SPREAD" in sr:
            team = re.sub(r"\d+$", "", suf)
            if line is None: continue
            if team == a: margin = sa - sh
            elif team == h: margin = sh - sa
            else: continue
            rv = "yes" if margin > line else "no"
        elif "GAME" in sr:
            team = suf
            if team == a: rv = "yes" if sa > sh else "no"
            elif team == h: rv = "yes" if sh > sa else "no"
            else: continue
        if rv:
            res[t] = rv; score_added += 1
    df["result"] = df["ticker"].map(res)
    df = df[df["result"].notna()].copy()
    df["hit"] = (df["side"].astype(str).str.lower() == df["result"]).astype(int)
    print("   settled rows", len(df), "score-settled tickers", score_added, "unmatched game tickers", miss,
          "dates", df.slate_date.nunique(), flush=True)
    return df

def add_kalshi_features(df):
    print("[4] adding structural features to Kalshi Dec panel", flush=True)
    # --- event parse & teams ---
    parsed = df["ticker"].map(extract_event)
    df["ev_date"] = [p[0] for p in parsed]
    df["ev_token"] = [p[1] for p in parsed]
    # ensure slate_date uses ET date of game_start_utc (already)
    df["team_k"] = [norm_team(sp, t) for sp, t in zip(df["sport"], df["team"])]
    # split away/home
    aw, hm = [], []
    for sp, tok in zip(df["sport"], df["ev_token"]):
        a, h = split_token(tok, sp)
        aw.append(norm_team(sp, a) if a else None)
        hm.append(norm_team(sp, h) if h else None)
    df["away"] = aw; df["home"] = hm
    # team/opp per row
    team_col = []
    opp_col = []
    for i, r in df.iterrows():
        sp = r["sport"]; sr = str(r["series"])
        a, h = r["away"], r["home"]
        if "TOTAL" in sr:
            team_col.append(None); opp_col.append(None)
        elif "SPREAD" in sr or ("GAME" in sr and "GAME" in sr and not r["player"] == r["player"] if False else False):
            suf = r["ticker"].split("-")[-1]
            tmk = norm_team(sp, re.sub(r"\d+$", "", suf))
            team_col.append(tmk)
            opp_col.append(h if tmk == a else (a if tmk == h else None))
        elif "GAME" in sr:
            suf = r["ticker"].split("-")[-1]
            tmk = norm_team(sp, re.sub(r"\d+$", "", suf))
            team_col.append(tmk)
            opp_col.append(h if tmk == a else (a if tmk == h else None))
        else:
            tmk = r["team_k"]
            team_col.append(tmk)
            opp_col.append(h if tmk == a else (a if tmk == h else None))
    df["row_team"] = team_col; df["row_opp"] = opp_col
    df["is_home"] = [1 if (r["row_team"] is not None and r["row_team"] == r["home"]) else 0 for _, r in df.iterrows()]

    # --- schedule from team_games ---
    tg = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/matchup_rating_work/team_games.parquet"),
                         columns=["sport","et_date","team","opp","rest","b2b"])
    tg = tg[tg.sport.isin(["NBA","NHL","NFL"])].drop_duplicates(["sport","et_date","team"]).copy()
    tg["et_date"] = tg["et_date"].astype(str).str[:10]
    tg_keys = {}
    for r in tg.itertuples(index=False):
        tg_keys[(r.sport, r.et_date, r.team)] = (r.rest, r.b2b, r.opp)
    rest_col, b2b_col, opp_rest_col, opp_b2b_col = [], [], [], []
    for r in df.itertuples(index=False):
        sp, d = r.sport, r.slate_date
        rt = tg_keys.get((sp, d, r.row_team)) if r.row_team else None
        op = tg_keys.get((sp, d, r.row_opp)) if r.row_opp else None
        if rt is None and r.home:
            rt = tg_keys.get((sp, d, r.home))
        if op is None and r.away:
            op = tg_keys.get((sp, d, r.away))
        rest_col.append(rt[0] if rt else np.nan)
        b2b_col.append(rt[1] if rt else np.nan)
        opp_rest_col.append(op[0] if op else np.nan)
        opp_b2b_col.append(op[1] if op else np.nan)
    df["rest"] = rest_col; df["b2b"] = b2b_col
    df["opp_rest"] = opp_rest_col; df["opp_b2b"] = opp_b2b_col
    alt_set = {"NBA": {"DEN","UTA"}, "NHL": {"COL","UTA"}, "NFL": {"DEN"}}
    df["venue_altitude"] = [1 if (sp in alt_set and isinstance(h, str) and h in alt_set[sp]) else 0
                            for sp, h in zip(df["sport"], df["home"])]
    df["is_visitor_altitude"] = ((df["venue_altitude"] == 1) & (df["is_home"] == 0) & (df["row_team"].notna())).astype(int)

    # --- NHL goalie backup flags (Dec 2026 panel unique team/date) ---
    nhl_p = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/fs_nhl_work/panel.parquet"),
                            columns=["date_et","team","backup","opp_backup"])
    nhl_p["date_et"] = nhl_p["date_et"].astype(str).str[:10]
    nhl_p["team"] = nhl_p["team"].map(lambda c: norm_team("NHL", c))
    nhl_g = nhl_p.drop_duplicates(["date_et","team"]).set_index(["date_et","team"])
    own_bk, opp_bk, home_bk, away_bk = [], [], [], []
    for r in df.itertuples(index=False):
        if r.sport != "NHL":
            own_bk.append(np.nan); opp_bk.append(np.nan); home_bk.append(np.nan); away_bk.append(np.nan); continue
        t = r.row_team; op = r.row_opp
        own = nhl_g["backup"].get((r.slate_date, t), np.nan) if t else np.nan
        opp = nhl_g["backup"].get((r.slate_date, op), np.nan) if op else np.nan
        if pd.isna(own) and r.home:
            own = nhl_g["backup"].get((r.slate_date, r.home), np.nan)
        if pd.isna(opp) and r.away:
            opp = nhl_g["backup"].get((r.slate_date, r.away), np.nan)
        own_bk.append(own); opp_bk.append(opp)
        home_bk.append(nhl_g["backup"].get((r.slate_date, r.home), np.nan) if r.home else np.nan)
        away_bk.append(nhl_g["backup"].get((r.slate_date, r.away), np.nan) if r.away else np.nan)
    df["own_backup_goalie"] = own_bk; df["opp_backup_goalie"] = opp_bk
    df["home_backup_goalie"] = home_bk; df["away_backup_goalie"] = away_bk

    # --- NBA high-usage teammate out (pre-tip injury snapshots + prior usage) ---
    inj = pd.read_parquet(os.path.join(B19D, "nba_injury_snapshots.parquet"))
    inj["team_k"] = inj["team"].map(lambda x: FULL2CODE["NBA"].get(norm_name(x), None))
    inj["snap_ts"] = pd.to_datetime(inj["snap_ts"], utc=True, errors="coerce")
    inj["pid"] = inj["pid"].astype(str)
    nf = pd.read_parquet(os.path.join(ROOT, "research/freebuff_runs/ext007_work/nba_feat.parquet"),
                         columns=["pid","date_et","season","adv_usg10","adv_min10","prior_min_mean10"])
    nf = nf[nf.season == "2026-27"].copy()
    nf["pid"] = nf["pid"].astype(str)
    nf["date_et"] = nf["date_et"].astype(str).str[:10]
    nf = nf.sort_values(["pid","date_et"])
    # forward last-known usage to each date
    dates = pd.date_range("2026-11-20", "2026-12-27").strftime("%Y-%m-%d")
    usage = {}
    nf_g = nf.groupby("pid")
    for pid, g in nf_g:
        gd = g[["date_et","adv_usg10","adv_min10"]].drop_duplicates("date_et").sort_values("date_et")
        arr_d = gd["date_et"].tolist(); arr_u = gd["adv_usg10"].tolist(); arr_m = gd["adv_min10"].tolist()
        j = -1
        for d in dates:
            while j + 1 < len(arr_d) and arr_d[j + 1] < d:
                j += 1
            if j >= 0:
                usage[(pid, d)] = (arr_u[j], arr_m[j])
    # name -> pid map for props matching (injury + box)
    name2pid = {}
    for r in inj.itertuples(index=False):
        if r.player and r.pid:
            name2pid.setdefault(norm_name(r.player), r.pid)
    try:
        box = pd.read_parquet(os.path.join(B19D, "nba_box_player_games.parquet"), columns=["pid","player"])
        for r in box.drop_duplicates("pid").itertuples(index=False):
            if r.player and r.pid:
                name2pid.setdefault(norm_name(r.player), str(r.pid))
    except Exception:
        pass
    # game times for NBA Kalshi events
    game_times = {}
    for r in df[df.sport == "NBA"].drop_duplicates("game_key").itertuples(index=False):
        try:
            gt = pd.Timestamp(r.game_start_utc)
            game_times[r.game_key] = gt.tz_convert("UTC") if gt.tzinfo else gt.tz_localize("UTC")
        except Exception:
            pass
    # per (slate_date, team_code) high-usage out count and pid set
    hu_out = {}
    out_pids = {}
    for (sp, d, team, home, away), sub in df[df.sport == "NBA"].groupby(["sport","slate_date","row_team","home","away"], dropna=False):
        pass
    # simpler: iterate teams per date using Kalshi NBA game keys
    nba_rows = df[df.sport == "NBA"]
    for gk, grp in nba_rows.groupby("game_key"):
        d = grp["slate_date"].iloc[0]; home = grp["home"].iloc[0]; away = grp["away"].iloc[0]
        tip = game_times.get(gk)
        if tip is None:
            continue
        for tcode in [home, away]:
            if not tcode:
                continue
            sub = inj[(inj.team_k == tcode) & (inj.snap_ts <= tip - pd.Timedelta(minutes=5)) &
                      (inj.snap_ts >= tip - pd.Timedelta(hours=40))]
            if len(sub) == 0:
                continue
            latest = sub.sort_values("snap_ts").groupby("pid").tail(1)
            outs = latest[latest["status"].astype(str).str.lower() == "out"]
            s = set()
            for r in outs.itertuples(index=False):
                u = usage.get((str(r.pid), d))
                if u is not None and (not pd.isna(u[0])) and u[0] >= 25.0 and (not pd.isna(u[1])) and u[1] >= 20.0:
                    s.add(str(r.pid))
            hu_out[(d, tcode)] = len(s)
            out_pids[(d, tcode)] = s
    df["team_hu_out_count"] = [hu_out.get((r.slate_date, r.row_team), np.nan) if r.row_team else np.nan for r in df.itertuples(index=False)]
    self_out = []
    for r in df.itertuples(index=False):
        if r.sport != "NBA" or not r.row_team or (r.player is None) or (str(r.player) == "nan"):
            self_out.append(0); continue
        pid = name2pid.get(norm_name(r.player))
        s = out_pids.get((r.slate_date, r.row_team), set())
        self_out.append(1 if (pid and pid in s) else 0)
    df["self_hu_out"] = self_out
    df["tm_hu_out_teammates"] = np.where(df["team_hu_out_count"].notna(),
                                         np.maximum(df["team_hu_out_count"].fillna(0) - df["self_hu_out"], 0), np.nan)

    # --- sharp consensus fair join for game markets ---
    try:
        sh = pd.read_parquet(os.path.join(IN, "sharp_dec_game.parquet"))
        # h2h map
        h2h = sh[sh.mkt == "moneyline"].copy()
        h2h_map = {}
        for r in h2h.itertuples(index=False):
            h2h_map[(r.sport, r.slate, r.home_code, r.away_code, r.out_code)] = (r.fair_prob, r.n_books, r.lead_h)
        tot = sh[sh.mkt == "totals"].copy()
        tot_map = {}
        for r in tot.itertuples(index=False):
            tot_map[(r.sport, r.slate, r.home_code, r.away_code, float(r.line_key), r.outcome)] = (r.fair_prob, r.n_books, r.lead_h)
        spr = sh[sh.mkt == "spreads"].copy()
        spr_map = {}
        for r in spr.itertuples(index=False):
            # outcome team point (e.g., -3.5 fav, +3.5 dog); store by team and abs line
            spr_map[(r.sport, r.slate, r.home_code, r.away_code, r.out_code, round(float(r.point), 1))] = (r.fair_prob, r.n_books, r.lead_h)
        sharp_fair = []; sharp_n = []; sharp_lead = []
        for r in df.itertuples(index=False):
            f = np.nan; nb = np.nan; lh = np.nan
            sr = str(r.series); sp = r.sport; sl = r.slate_date; h = r.home; a = r.away
            side = str(r.side).lower()
            if "TOTAL" in sr and pd.notna(r.line):
                oc = "over" if side == "yes" else "under"
                v = tot_map.get((sp, sl, h, a, round(float(r.line), 1), oc))
                if v: f, nb, lh = v
            elif "SPREAD" in sr and pd.notna(r.line):
                suf = str(r.ticker).split("-")[-1]
                tm = norm_team(sp, re.sub(r"\d+$", "", suf))
                key = (sp, sl, h, a, tm, round(-float(r.line), 1))
                v = spr_map.get(key)
                if v:
                    f, nb, lh = v
                    if side == "no":
                        f = 1.0 - f
            elif "GAME" in sr and "GAME" in sr and not ("SPREAD" in sr or "TOTAL" in sr):
                suf = str(r.ticker).split("-")[-1]
                tm = norm_team(sp, re.sub(r"\d+$", "", suf))
                v = h2h_map.get((sp, sl, h, a, tm))
                if v:
                    f, nb, lh = v
                    if side == "no":
                        f = 1.0 - f
            sharp_fair.append(f); sharp_n.append(nb); sharp_lead.append(lh)
        df["sharp_fair"] = sharp_fair; df["sharp_n_books"] = sharp_n; df["sharp_lead_h"] = sharp_lead
    except Exception as e:
        print("   sharp join failed:", e, flush=True)
        df["sharp_fair"] = np.nan; df["sharp_n_books"] = np.nan; df["sharp_lead_h"] = np.nan

    # movement fields
    df["ask_move_24p_to_main"] = df["ask"] - df["ask_24p"]
    df["ask_move_first_to_main"] = df["ask"] - df["first_ask"]
    df["overnight_delta"] = df["overnight_last_ask"] - df["overnight_first_ask"]
    df["fee"] = np.ceil(0.07 * df["ask"] * (1.0 - df["ask"]) * 100.0 - 1e-12) / 100.0
    return df

def build_periods():
    print("[5] building period panel", flush=True)
    d = pd.read_parquet(os.path.join(ROOT, "research/edge_breakthrough_dec16/periods_legs.parquet"))
    d["gamedate"] = pd.to_datetime(d["gamedate"]).dt.strftime("%Y-%m-%d")
    d = d[d["gamedate"] <= "2026-12-26"].copy()
    keep = ["ticker","event","strike","suffix","bid","ask","y","quote_ts","tip","date","sport","period",
            "mtype","gamedate","gid","side","ask_s","bid_s","hit","band"]
    d = d[keep].copy()
    d["fee"] = np.ceil(0.07 * d["ask_s"].astype(float) * (1.0 - d["ask_s"].astype(float)) * 100.0 - 1e-12) / 100.0
    d.to_parquet(os.path.join(IN, "periods_dec.parquet"), index=False)
    print("   periods rows", len(d), "games", d.gid.nunique(), "dates", d.gamedate.nunique(),
          "sports", d.sport.value_counts().to_dict(), flush=True)

if __name__ == "__main__":
    build_sharp_game()
    df = build_kalshi_main()
    df = settle_kalshi(df)
    df = add_kalshi_features(df)
    keep = ["ticker","side","sport","series","market_type","event_ticker","game_key","player","team",
            "line","slate_date","game_start_utc","snapshot_ts_utc","minutes_to_tip","win_main",
            "bid","ask","bid_size","ask_size","volume","open_interest","injury_status",
            "ask_0_1","bid_0_1","ask_1_6","bid_1_6","ask_6_24","bid_6_24","ask_24p","bid_24p",
            "first_ask","first_mtt","overnight_min_ask","overnight_max_ask","n_overnight",
            "overnight_first_ask","overnight_last_ask","overnight_delta",
            "ask_move_24p_to_main","ask_move_first_to_main","fee",
            "away","home","row_team","row_opp","is_home","rest","b2b","opp_rest","opp_b2b",
            "venue_altitude","is_visitor_altitude","own_backup_goalie","opp_backup_goalie",
            "home_backup_goalie","away_backup_goalie","team_hu_out_count","self_hu_out",
            "tm_hu_out_teammates","sharp_fair","sharp_n_books","sharp_lead_h","result","hit"]
    keep = [c for c in keep if c in df.columns]
    out = os.path.join(IN, "kalshi_dec_main.parquet")
    df[keep].to_parquet(out, index=False)
    build_periods()
    print("[done] outputs:", os.listdir(IN), flush=True)
