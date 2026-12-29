#!/usr/bin/env python3
"""Exact v3 filter waterfall counts for C5 and G3 Pinnacle match counts.
Strictly read-only. Never opens master.db, pm.db, snapshots.db, -wal/-shm, or :8787.
Never reads settlement outcomes for game_date_pt >= 2026-12-27.
"""
import glob
import json
import os
import re
from collections import Counter, defaultdict
import duckdb

ROOT = "/workspace/master-betting"
QTL_GLOB = f"{ROOT}/research/model_continuous/quote_time_log/log/snap_*.parquet"
QTL_MANIFEST = f"{ROOT}/research/model_continuous/quote_time_log/log/manifest.jsonl"
RESULTS_PATH = f"{ROOT}/research/forward_tracker/results.jsonl"
ODDS_SNAP_ROOT = f"{ROOT}/data/odds_api_historical/game_snapshots"

con = duckdb.connect()
con.execute("PRAGMA memory_limit='2GB'")
con.execute("PRAGMA threads=2")

# Verify snapshot count & date boundary
print("=== 1. RAW SNAPSHOT PARQUET COUNTS ===")
raw = con.execute(f"""
SELECT
  COUNT(*) AS rows,
  COUNT(DISTINCT snapshot_id) AS snaps,
  COUNT(DISTINCT ticker) AS tickers,
  COUNT(DISTINCT game_key) AS games,
  COUNT(DISTINCT game_date_pt) AS dates,
  MIN(snapshot_id) AS min_snap,
  MAX(snapshot_id) AS max_snap,
  SUM(CASE WHEN pregame IS DISTINCT FROM true THEN 1 ELSE 0 END) AS non_pregame,
  SUM(CASE WHEN series LIKE '%PROT%' OR ticker LIKE '%PROT%' THEN 1 ELSE 0 END) AS prot_rows,
  SUM(CASE WHEN game_date_pt >= '2026-12-27' THEN 1 ELSE 0 END) AS ge_dec27_rows
FROM read_parquet('{QTL_GLOB}', union_by_name=true)
""").fetchone()
print("RAW ALL:", dict(zip(
    ["rows","snaps","tickers","games","dates","min_snap","max_snap","non_pregame","prot_rows","ge_dec27_rows"], raw)))

# Also check if any PROT tickers exist in <= 2026-12-26
prot_detail = con.execute(f"""
SELECT sport, series, COUNT(DISTINCT ticker) AS tickers, COUNT(*) AS rows
FROM read_parquet('{QTL_GLOB}', union_by_name=true)
WHERE (series LIKE '%PROT%' OR ticker LIKE '%PROT%') AND game_date_pt <= '2026-12-26'
GROUP BY 1, 2
""").fetchall()
print("PROT ROWS (<=2026-12-26):", prot_detail)

# Build the T-60 table with ties -> EARLIER quote (snapshot_ts_utc ASC, snapshot_id ASC)
# Filters tracked step-by-step on game_date_pt <= '2026-12-26'
con.execute(f"""
CREATE TEMP TABLE base_le26 AS
SELECT
  snapshot_id, snapshot_ts_utc, sport, series, market_type, event_ticker, game_key,
  ticker, kalshi_title, yes_sub_title, line, strike_type, game_id,
  game_start_utc, game_date_pt, start_source, minutes_to_tip, pregame,
  yes_bid, yes_ask, no_bid, no_ask, side, bid, ask, mid, player, team,
  (ask - bid) AS spread,
  (bid > 0 AND ask >= bid AND ask < 1) AS valid_pair,
  (series LIKE '%PROT%' OR ticker LIKE '%PROT%') AS is_prot
FROM read_parquet('{QTL_GLOB}', union_by_name=true)
WHERE game_date_pt <= '2026-12-26'
""")

def stats(tbl, where="1=1", label=""):
    r = con.execute(f"""
    SELECT COUNT(*) AS rows, COUNT(DISTINCT ticker) AS mkts,
           COUNT(DISTINCT game_key) AS games, COUNT(DISTINCT game_date_pt) AS dates
    FROM {tbl} WHERE {where}
    """).fetchone()
    print(f"  {label:<52s} rows={r[0]:>9,}  mkts={r[1]:>7,}  games={r[2]:>5,}  dates={r[3]:>3}")
    return r

print("\n=== 2. C5 v3 FILTER WATERFALL (<= 2026-12-26, quote_time_log) ===")
stats("base_le26", "1=1", "0) All rows game_date_pt <= 2026-12-26")
stats("base_le26", "pregame = true", "1) pregame == True")
stats("base_le26", "pregame = true AND NOT is_prot", "2) no Protected (*PROT) markets")
stats("base_le26", "pregame = true AND NOT is_prot AND valid_pair", "3) valid paired (0 < bid <= ask < 1)")

# Dedupe T-60 [45,75], ties -> EARLIER quote
def build_window(name, target, lo, hi):
    con.execute(f"""
    CREATE TEMP TABLE {name}_raw AS
    SELECT *,
      ROW_NUMBER() OVER (
        PARTITION BY ticker, side
        ORDER BY ABS(minutes_to_tip - {target}) ASC, snapshot_ts_utc ASC, snapshot_id ASC
      ) AS rn
    FROM base_le26
    WHERE pregame = true AND NOT is_prot AND valid_pair
      AND minutes_to_tip BETWEEN {lo} AND {hi}
    """)
    con.execute(f"CREATE TEMP TABLE {name} AS SELECT * EXCLUDE (rn) FROM {name}_raw WHERE rn = 1")

build_window("t60", 60, 45, 75)
build_window("t15", 15, 5, 25)
build_window("t120", 120, 100, 140)

stats("t60", "1=1", "4) T-60 [45,75] deduped (ties: earlier)")
stats("t60", "spread <= 0.10", "5) spread <= 0.10 (10c or less)")
stats("t60", "spread <= 0.10 AND sport IN ('NBA','NCAAB','NHL')", "6) C5 sports only (NBA, NCAAB, NHL; excl NFL)")

# Check by sport at step 5/6
print("\n--- Step 5 by sport (T-60 [45,75], valid, no-PROT, spread<=0.10) ---")
for r in con.execute("""
SELECT sport, COUNT(*) AS rows, COUNT(DISTINCT ticker) AS mkts,
       COUNT(DISTINCT game_key) AS games, COUNT(DISTINCT game_date_pt) AS dates,
       MIN(game_date_pt), MAX(game_date_pt)
FROM t60 WHERE spread <= 0.10
GROUP BY 1 ORDER BY 1
""").fetchall():
    print(" ", r)

# Load forward_tracker/results.jsonl strictly for tickers in t60 (all have game_date_pt <= 2026-12-26!)
t60_tickers = {r[0] for r in con.execute("SELECT DISTINCT ticker FROM t60").fetchall()}
res_rows = []
with open(RESULTS_PATH) as f:
    for line in f:
        line = line.strip()
        if not line: continue
        d = json.loads(line)
        tk = d.get("ticker")
        if tk not in t60_tickers: continue
        res_rows.append((
            tk,
            d.get("result"),
            d.get("status"),
            d.get("kalshi_status"),
            d.get("settle_kind"),
            float(d["settlement_value"]) if d.get("settlement_value") is not None else None,
        ))
# Dedupe results by ticker (keep last)
res_map = {}
for row in res_rows:
    res_map[row[0]] = row

con.execute("CREATE TEMP TABLE ft_res (ticker VARCHAR, result VARCHAR, status VARCHAR, kalshi_status VARCHAR, settle_kind VARCHAR, settlement_value DOUBLE)")
if res_map:
    con.executemany("INSERT INTO ft_res VALUES (?,?,?,?,?,?)", list(res_map.values()))

# Check how many t60 tickers are in ft_res by sport & market_type!
print("\n--- Settlement coverage of T-60 (spread<=0.10) from forward_tracker/results.jsonl ---")
for r in con.execute("""
SELECT t.sport, t.market_type,
       COUNT(DISTINCT t.ticker) AS t60_mkts,
       COUNT(DISTINCT CASE WHEN r.ticker IS NOT NULL THEN t.ticker END) AS in_results,
       COUNT(DISTINCT CASE WHEN r.result IN ('yes','no') THEN t.ticker END) AS binary_settled,
       COUNT(DISTINCT CASE WHEN r.result = 'scalar' AND r.settlement_value IS NOT NULL THEN t.ticker END) AS scalar_with_val,
       COUNT(DISTINCT CASE WHEN r.result = 'scalar' AND r.settlement_value IS NULL THEN t.ticker END) AS scalar_no_val,
       COUNT(DISTINCT CASE WHEN r.ticker IS NOT NULL AND r.result NOT IN ('yes','no','scalar') THEN t.ticker END) AS other_res
FROM t60 t
LEFT JOIN ft_res r ON t.ticker = r.ticker
WHERE t.spread <= 0.10
GROUP BY 1, 2 ORDER BY 1, 2
""").fetchall():
    print(" ", r)

# Build post-settlement table (binary OR scalar WITH settlement_value)
con.execute("""
CREATE TEMP TABLE t60_settled AS
SELECT t.*, r.result, r.status AS res_status, r.settle_kind, r.settlement_value
FROM t60 t
LEFT JOIN ft_res r ON t.ticker = r.ticker
WHERE t.spread <= 0.10 AND t.sport IN ('NBA','NCAAB','NHL')
  AND (r.result IN ('yes','no') OR (r.result = 'scalar' AND r.settlement_value IS NOT NULL))
""")
stats("t60_settled", "1=1", "7) + settled in results.jsonl (incl scalar w/ val)")
# Also check exact counts dropped at step 7
print("\n--- Step 7 dropped ticker breakdown (NBA/NCAAB/NHL, spread<=0.10) ---")
for r in con.execute("""
SELECT
  CASE
    WHEN r.ticker IS NULL THEN 'missing_from_results_jsonl'
    WHEN r.result = 'scalar' AND r.settlement_value IS NULL THEN 'scalar_void_no_settlement_value'
    WHEN r.result = 'scalar' AND r.settlement_value IS NOT NULL THEN 'KEPT_scalar_with_value'
    WHEN r.result IN ('yes','no') THEN 'KEPT_binary'
    ELSE 'other'
  END AS bucket,
  COUNT(DISTINCT t.ticker) AS mkts,
  COUNT(*) AS rows
FROM t60 t
LEFT JOIN ft_res r ON t.ticker = r.ticker
WHERE t.spread <= 0.10 AND t.sport IN ('NBA','NCAAB','NHL')
GROUP BY 1 ORDER BY 2 DESC
""").fetchall():
    print(" ", r)

# Note: check one player-stat-game counts once!
# For props, group by (game_key, series, player); for game lines, each ticker is distinct line (still check!)
con.execute("""
CREATE TEMP TABLE t60_psg AS
WITH ranked AS (
  SELECT *,
    CASE WHEN market_type LIKE 'prop_%' THEN
      ROW_NUMBER() OVER (
        PARTITION BY game_key, series, COALESCE(player, kalshi_title), side
        ORDER BY ABS(mid - 0.5) ASC, line ASC, ticker ASC
      )
    ELSE 1 END AS psg_rn
  FROM t60_settled
)
SELECT * EXCLUDE (psg_rn) FROM ranked WHERE psg_rn = 1
""")
stats("t60_psg", "1=1", "8) + 1 prop line per player-stat-game (settled)")

# Same step 8 BEFORE settlement filter (to see pure quote_time_log geometry)
con.execute("""
CREATE TEMP TABLE t60_all_psg AS
WITH ranked AS (
  SELECT *,
    CASE WHEN market_type LIKE 'prop_%' THEN
      ROW_NUMBER() OVER (
        PARTITION BY game_key, series, COALESCE(player, kalshi_title), side
        ORDER BY ABS(mid - 0.5) ASC, line ASC, ticker ASC
      )
    ELSE 1 END AS psg_rn
  FROM t60
  WHERE spread <= 0.10 AND sport IN ('NBA','NCAAB','NHL')
)
SELECT * EXCLUDE (psg_rn) FROM ranked WHERE psg_rn = 1
""")
stats("t60_all_psg", "1=1", "6b) 1 prop line per player-stat-game (ALL T-60, pre-settle)")

# Full v3 66-cell / 132-cell-side counts (NBA props POOLED!)
# Price bands (symmetric 6 bands on mid):
# b00_10: (0, 0.10), b10_25: [0.10, 0.25), b25_50: [0.25, 0.50), b50_75: [0.50, 0.75), b75_90: [0.75, 0.90), b90_100: [0.90, 1.00)
def cell_summary(tbl, title):
    print(f"\n--- C5 v3 132 cell-side grid ({title}) ---")
    rows = con.execute(f"""
    SELECT
      sport,
      CASE WHEN market_type LIKE 'prop_%' THEN 'prop_pooled' ELSE market_type END AS mtype,
      side,
      CASE
        WHEN mid < 0.10 THEN 'b00_10'
        WHEN mid < 0.25 THEN 'b10_25'
        WHEN mid < 0.50 THEN 'b25_50'
        WHEN mid < 0.75 THEN 'b50_75'
        WHEN mid < 0.90 THEN 'b75_90'
        ELSE 'b90_100'
      END AS band,
      COUNT(DISTINCT game_key) AS games,
      COUNT(DISTINCT game_date_pt) AS dates,
      COUNT(*) AS n_rows
    FROM {tbl}
    GROUP BY 1, 2, 3, 4
    """).fetchall()
    by_sm = defaultdict(lambda: [0, 0, 0]) # clears, total_present, max_games
    clears_total = 0
    for sp, mt, sd, bd, g, d, n in rows:
        ok = (g >= 60 and d >= 12)
        if ok: clears_total += 1
        by_sm[(sp, mt)][0] += int(ok)
        by_sm[(sp, mt)][1] += 1
        by_sm[(sp, mt)][2] = max(by_sm[(sp, mt)][2], g)
    print(f"  TOTAL CLEARING (>=60g & >=12d): {clears_total} / 132 (present cell-sides: {len(rows)})")
    for (sp, mt), (ok, pres, mx) in sorted(by_sm.items()):
        print(f"    {sp:<6s} {mt:<12s}: {ok:>2}/12 clear (present={pres:>2}, max_games={mx})")

cell_summary("t60_all_psg", "BEFORE settlement filter, spread<=0.10, 1 prop/player-stat-game")
cell_summary("t60_settled", "AFTER results.jsonl settle filter, spread<=0.10, ALL prop lines")
cell_summary("t60_psg",     "AFTER results.jsonl settle filter, spread<=0.10, 1 prop/player-stat-game")

# Also check T-60 without psg dedupe and without settlement (for direct comparison with Grok Bot's 21:05 table!)
con.execute("CREATE TEMP TABLE t60_c5_spread AS SELECT * FROM t60 WHERE spread <= 0.10 AND sport IN ('NBA','NCAAB','NHL')")
cell_summary("t60_c5_spread", "BEFORE settlement filter, spread<=0.10, ALL prop lines")

# Sensitivity windows counts (spread <= 0.10)
print("\n--- Sensitivity windows (valid, no-PROT, spread<=0.10, ties: earlier) ---")
for wname in ["t15", "t120"]:
    for r in con.execute(f"""
    SELECT sport, COUNT(*) AS rows, COUNT(DISTINCT ticker) AS mkts,
           COUNT(DISTINCT game_key) AS games, COUNT(DISTINCT game_date_pt) AS dates
    FROM {wname} WHERE spread <= 0.10
    GROUP BY 1 ORDER BY 1
    """).fetchall():
        print(f"  {wname}: {r}")

# Check manifest.jsonl for open counts of logged series (3-date listing check)
print("\n=== 3. MANIFEST.JSONL LISTING CHECK ===")
with open(QTL_MANIFEST) as f:
    ms = [json.loads(l) for l in f if l.strip()]
sample_m = ms[-1]
print("last manifest snapshot:", sample_m.get("snapshot_id"), "n_kalshi_markets_fetched:", sample_m.get("notes", {}).get("n_kalshi_markets_fetched"))
print("coverage_by_sport_market keys sample:", list(sample_m.get("coverage_by_sport_market", {}).keys())[:5])
print("has per-logged-series open count?", any("open" in k.lower() for k in sample_m.get("notes", {}).keys()))
print("notes keys:", sorted(sample_m.get("notes", {}).keys()))

# Check NBA ML band breakdown at T-60 (all snapshots, spread<=0.10)
print("\n--- NBA ML bands (T-60, spread<=0.10, live quote_time_log) ---")
for r in con.execute("""
SELECT side,
  CASE
    WHEN mid < 0.10 THEN 'b00_10'
    WHEN mid < 0.25 THEN 'b10_25'
    WHEN mid < 0.50 THEN 'b25_50'
    WHEN mid < 0.75 THEN 'b50_75'
    WHEN mid < 0.90 THEN 'b75_90'
    ELSE 'b90_100'
  END AS band,
  COUNT(DISTINCT game_key) AS games, COUNT(DISTINCT game_date_pt) AS dates
FROM t60 WHERE sport='NBA' AND market_type='moneyline' AND spread<=0.10
GROUP BY 1, 2 ORDER BY 1, 2
""").fetchall():
    print(" ", r)

# === 4. G3 PINNACLE MATCH COUNTS (game lines only, <= 2026-12-26) ===
print("\n=== 4. G3 PINNACLE MATCH COUNTS (game lines only, <= 2026-12-26) ===")
# Team normalization helpers
TEAM_ALIASES = {
    # NBA
    'ATL': 'atlanta hawks', 'BOS': 'boston celtics', 'BKN': 'brooklyn nets', 'BRK': 'brooklyn nets',
    'CHA': 'charlotte hornets', 'CHI': 'chicago bulls', 'CLE': 'cleveland cavaliers',
    'DAL': 'dallas mavericks', 'DEN': 'denver nuggets', 'DET': 'detroit pistons',
    'GSW': 'golden state warriors', 'GS': 'golden state warriors', 'HOU': 'houston rockets',
    'IND': 'indiana pacers', 'LAC': 'los angeles clippers', 'LAL': 'los angeles lakers',
    'MEM': 'memphis grizzlies', 'MIA': 'miami heat', 'MIL': 'milwaukee bucks',
    'MIN': 'minnesota timberwolves', 'NOP': 'new orleans pelicans', 'NO': 'new orleans pelicans',
    'NYK': 'new york knicks', 'NY': 'new york knicks', 'OKC': 'oklahoma city thunder',
    'ORL': 'orlando magic', 'PHI': 'philadelphia 76ers', 'PHX': 'phoenix suns', 'PHO': 'phoenix suns',
    'POR': 'portland trail blazers', 'SAC': 'sacramento kings', 'SAS': 'san antonio spurs',
    'SA': 'san antonio spurs', 'TOR': 'toronto raptors', 'UTA': 'utah jazz', 'UTAH': 'utah jazz',
    'WAS': 'washington wizards', 'WSH': 'washington wizards',
    # NHL
    'ANA': 'anaheim ducks', 'BOS': 'boston bruins', 'BUF': 'buffalo sabres',
    'CAR': 'carolina hurricanes', 'CBJ': 'columbus blue jackets', 'CGY': 'calgary flames',
    'CHI': 'chicago blackhawks', 'COL': 'colorado avalanche', 'DAL': 'dallas stars',
    'DET': 'detroit red wings', 'EDM': 'edmonton oilers', 'FLA': 'florida panthers',
    'LA': 'los angeles kings', 'LAK': 'los angeles kings', 'MIN': 'minnesota wild',
    'MTL': 'montreal canadiens', 'MON': 'montreal canadiens', 'NJ': 'new jersey devils',
    'NJD': 'new jersey devils', 'NSH': 'nashville predators', 'NAS': 'nashville predators',
    'NYI': 'new york islanders', 'NYR': 'new york rangers', 'OTT': 'ottawa senators',
    'PHI': 'philadelphia flyers', 'PIT': 'pittsburgh penguins', 'SEA': 'seattle kraken',
    'SJ': 'san jose sharks', 'SJS': 'san jose sharks', 'STL': 'st louis blues',
    'TB': 'tampa bay lightning', 'TBL': 'tampa bay lightning', 'TOR': 'toronto maple leafs',
    'UTA': 'utah hockey club', 'UTAH': 'utah hockey club', 'VAN': 'vancouver canucks',
    'VGK': 'vegas golden knights', 'LV': 'vegas golden knights', 'WPG': 'winnipeg jets',
    'WSH': 'washington capitals', 'WAS': 'washington capitals',
    # NFL
    'ARI': 'arizona cardinals', 'ATL': 'atlanta falcons', 'BAL': 'baltimore ravens',
    'BUF': 'buffalo bills', 'CAR': 'carolina panthers', 'CHI': 'chicago bears',
    'CIN': 'cincinnati bengals', 'CLE': 'cleveland browns', 'DAL': 'dallas cowboys',
    'DEN': 'denver broncos', 'DET': 'detroit lions', 'GB': 'green bay packers', 'GNB': 'green bay packers',
    'HOU': 'houston texans', 'IND': 'indianapolis colts', 'JAX': 'jacksonville jaguars',
    'KC': 'kansas city chiefs', 'LAC': 'los angeles chargers', 'LAR': 'los angeles rams',
    'LV': 'las vegas raiders', 'LVR': 'las vegas raiders', 'MIA': 'miami dolphins',
    'MIN': 'minnesota vikings', 'NE': 'new england patriots', 'NWE': 'new england patriots',
    'NO': 'new orleans saints', 'NYG': 'new york giants', 'NYJ': 'new york jets',
    'PHI': 'philadelphia eagles', 'PIT': 'pittsburgh steelers', 'SEA': 'seattle seahawks',
    'SF': 'san francisco 49ers', 'SFO': 'san francisco 49ers', 'TB': 'tampa bay buccaneers',
    'TEN': 'tennessee titans', 'WAS': 'washington commanders', 'WSH': 'washington commanders',
}
def norm_txt(s):
    if not s: return ""
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()

def kalshi_team_names(title, mtype):
    # Extract matchup names from Kalshi title when possible, e.g. "Orlando at Charlotte" or "Team wins by..."
    if not title: return None
    return title

# Load Pinnacle game_snapshots for Dec 2026 per sport
for sp, sp_up in [("nba", "NBA"), ("nhl", "NHL"), ("nfl", "NFL"), ("ncaab", "NCAAB")]:
    p_glob = f"{ODDS_SNAP_ROOT}/sport={sp}/*.parquet"
    if not glob.glob(p_glob):
        print(f"  {sp_up}: no parquet files")
        continue
    pin_rows = con.execute(f"""
    SELECT event_id, commence_time, home_team, away_team, market, point,
           snapshot_ts, market_last_update, book_last_update
    FROM read_parquet('{p_glob}', union_by_name=true)
    WHERE bookmaker = 'pinnacle'
      AND commence_time >= '2026-12-01' AND commence_time < '2026-12-28'
    """).fetchall()
    # Index Pinnacle events by UTC date (+/- 1 day handled at match) and normalized team pair
    pin_events = defaultdict(list)
    for ev, comm, ht, at, mk, pt, sts, mlu, blu in pin_rows:
        pin_events[ev].append((comm, ht, at, mk, pt, sts, mlu, blu))
    # Print basic Pinnacle availability
    mk_counts = Counter(r[3] for r in pin_rows)
    ev_count = len(pin_events)
    min_comm = min((r[1] for r in pin_rows), default=None)
    max_comm = max((r[1] for r in pin_rows), default=None)
    # Load Kalshi T-60 game-line markets (valid, no-PROT, spread<=0.10, game_date_pt<=2026-12-26)
    k_rows = con.execute(f"""
    SELECT game_key, event_ticker, game_date_pt, game_start_utc, snapshot_ts_utc,
           market_type, ticker, line, kalshi_title, yes_sub_title
    FROM t60
    WHERE sport = '{sp_up}' AND market_type IN ('moneyline','spread','total') AND spread <= 0.10
      AND side = 'yes'
    """).fetchall()
    # Build Pinnacle event lookup by (frozenset normalized home/away, date) AND by commence_time proximity
    # Also build word-set matching for NCAAB (where Kalshi has school names in yes_sub_title / title)
    ev_meta = {}
    for ev, rows in pin_events.items():
        comm, ht, at = rows[0][0], rows[0][1], rows[0][2]
        ev_meta[ev] = (comm, norm_txt(ht), norm_txt(at), ht, at)
    # Group Kalshi games
    k_games = defaultdict(list)
    for r in k_rows:
        k_games[r[0]].append(r)

    # Try matching each Kalshi game to a Pinnacle event within +-6h of game_start_utc
    import datetime as dt
    def parse_iso(s):
        if not s: return None
        return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))

    ev_by_ts = [(parse_iso(m[0]), ev, m[1], m[2], m[3], m[4]) for ev, m in ev_meta.items() if m[0]]
    # Map Kalshi game_key -> matched Pinnacle event_id
    # Extract the two team tokens/names from Kalshi moneyline yes_sub_title or title
    matched_games = {}
    for gk, rows in k_games.items():
        gstart = parse_iso(rows[0][3])
        if not gstart: continue
        # Gather candidate names from title / sub_title
        ml_subs = sorted({norm_txt(r[9]) for r in rows if r[5] == 'moneyline' and r[9]})
        any_title = " ".join(norm_txt(r[8]) for r in rows[:4])
        # Parse event_ticker date+codes: e.g. KXNBAGAME-26DEC15ORLCHA -> ORLCHA
        cands = []
        for pts, ev, htn, atn, htr, atr in ev_by_ts:
            if abs((pts - gstart).total_seconds()) > 6 * 3600:
                continue
            # Match by ml_subs substring/overlap or exact team tokens
            score = 0
            if sp_up != 'NCAAB':
                # Extract 2-4 letter abbreviations from event_ticker suffix (e.g. 26DEC15DALGSW)
                ev_code = gk.split('|')[1][7:] # strip YYMMMDD
                # Check if both htn/atn tokens match any split of ev_code
                ht_toks = set(htn.split()); at_toks = set(atn.split())
                for s in ml_subs:
                    # e.g. "orlando" in "orlando magic"
                    s_toks = set(s.split())
                    if s_toks and (s_toks <= ht_toks or s_toks <= at_toks or s in htn or s in atn):
                        score += 2
                # Fallback: check title tokens
                if score < 4:
                    if any(t in any_title for t in htn.split() if len(t) >= 4) and any(t in any_title for t in atn.split() if len(t) >= 4):
                        score = max(score, 3)
            else:
                # NCAAB: Kalshi moneyline yes_sub_title is usually school name ("Duke", "UConn", "Michigan St.")
                for s in ml_subs:
                    s0 = s.replace(" st", " state")
                    if (s and (s in htn or s in atn)) or (s0 and (s0 in htn or s0 in atn)):
                        score += 2
                # Fallback check tokens in title (e.g. "Alabama wins by...")
                if score < 4:
                    h_head = htn.split()[0] if htn else ""
                    a_head = atn.split()[0] if atn else ""
                    if h_head and a_head and h_head in any_title and a_head in any_title:
                        score = max(score, 3)
            if score >= 3:
                cands.append((score, abs((pts - gstart).total_seconds()), ev))
        if cands:
            cands.sort(key=lambda x: (-x[0], x[1]))
            matched_games[gk] = cands[0][2]

    # Now check market-level matching with Pinnacle snapshot_ts <= kalshi_snapshot_ts_utc!
    # Map Kalshi market_type -> Odds API market
    m_map = {'moneyline': 'h2h', 'spread': 'spreads', 'total': 'totals'}
    res_by_mt = defaultdict(lambda: [0, 0, set(), set(), set(), []]) # k_mkts, pin_le_mkts, pin_le_games, pin_le_dates, exact_line_games, lags_min
    exact_line_mkts = defaultdict(int)
    for gk, rows in k_games.items():
        ev = matched_games.get(gk)
        for r in rows:
            mt = r[5]; k_ts = parse_iso(r[4]); k_line = r[7]; gdate = r[2]
            res_by_mt[mt][0] += 1
            if not ev: continue
            om = m_map[mt]
            # Filter Pinnacle rows for this event & market with snapshot_ts <= k_ts
            eligible = [p for p in pin_events[ev] if p[3] == om and parse_iso(p[5]) <= k_ts]
            if eligible:
                # Latest Pinnacle snapshot <= k_ts
                best_ts = max(parse_iso(p[5]) for p in eligible)
                lag_min = (k_ts - best_ts).total_seconds() / 60.0
                res_by_mt[mt][1] += 1
                res_by_mt[mt][2].add(gk)
                res_by_mt[mt][3].add(gdate)
                res_by_mt[mt][5].append(lag_min)
                # Exact line match for spread/total (or any ML)
                if mt == 'moneyline':
                    exact_line_mkts[mt] += 1
                    res_by_mt[mt][4].add(gk)
                elif k_line is not None:
                    pts_at_best = {abs(float(p[4])) for p in eligible if parse_iso(p[5]) == best_ts and p[4] is not None}
                    if any(abs(abs(float(k_line)) - pt) < 1e-6 for pt in pts_at_best):
                        exact_line_mkts[mt] += 1
                        res_by_mt[mt][4].add(gk)
    print(f"  {sp_up}: Pinnacle events={ev_count} ({min_comm}..{max_comm}), markets={dict(mk_counts)}")
    print(f"    Kalshi T-60 games={len(k_games)}, matched_to_Pinnacle_event={len(matched_games)}")
    for mt in ['moneyline', 'spread', 'total']:
        km, pm, pg, pd_, elg, lags = res_by_mt[mt]
        med_lag = round(sorted(lags)[len(lags)//2], 1) if lags else None
        p90_lag = round(sorted(lags)[int(len(lags)*0.9)], 1) if lags else None
        print(f"    {mt:<10s}: k_mkts={km:>5,}  pin_ts<=k_ts: {pm:>5,} mkts / {len(pg):>4}g / {len(pd_):>2}d  exact_line={exact_line_mkts[mt]:>4} mkts ({len(elg):>3}g)  lag_min(med/p90)={med_lag}/{p90_lag}")
