#!/usr/bin/env python3
"""CLA-008 q05: Kalshi quotes and our model vs book no-vig prices, Dec 15-26 2026. UNTESTED DRAFT. Read-only.

Run:  python3 research/claude_architect/reports/CLA-008_scripts/q05_kalshi_join.py

Kalshi side: research/forward_tracker/log.jsonl (last pre-tip row per leg: ask, bid, model_p, cal_p) and
results.jsonl (settlement). Book side: the Dec 15-26 featured snapshots and close ladders.
The Odds API dataset itself contains no Kalshi rows.

Timing caveat, stated in every table header: ladders exist only at close (about T-4 min), which is LATER
than the Kalshi quote. Ladder-based gaps therefore use book information the Kalshi quote could not have
had. Only the moneyline T-60 comparison is free of look-ahead. No trading claim may rest on K4.

Scope: moneyline / spread / total legs, plus NBA and NHL player props. Event mapping fails closed.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cla008_common import FT_LOG, FT_RES, boot_ratio, build_feat, build_lad, connect, show  # noqa: E402

NBA = {"ATL": "Atlanta Hawks", "BOS": "Boston Celtics", "BKN": "Brooklyn Nets", "CHA": "Charlotte Hornets",
       "CHI": "Chicago Bulls", "CLE": "Cleveland Cavaliers", "DAL": "Dallas Mavericks", "DEN": "Denver Nuggets",
       "DET": "Detroit Pistons", "GSW": "Golden State Warriors", "HOU": "Houston Rockets", "IND": "Indiana Pacers",
       "LAC": "Los Angeles Clippers", "LAL": "Los Angeles Lakers", "MEM": "Memphis Grizzlies", "MIA": "Miami Heat",
       "MIL": "Milwaukee Bucks", "MIN": "Minnesota Timberwolves", "NOP": "New Orleans Pelicans",
       "NYK": "New York Knicks", "OKC": "Oklahoma City Thunder", "ORL": "Orlando Magic",
       "PHI": "Philadelphia 76ers", "PHX": "Phoenix Suns", "POR": "Portland Trail Blazers",
       "SAC": "Sacramento Kings", "SAS": "San Antonio Spurs", "TOR": "Toronto Raptors", "UTA": "Utah Jazz",
       "WAS": "Washington Wizards", "GS": "Golden State Warriors", "NO": "New Orleans Pelicans",
       "NY": "New York Knicks", "SA": "San Antonio Spurs", "PHO": "Phoenix Suns", "WSH": "Washington Wizards"}
NHL = {"ANA": "Anaheim Ducks", "BOS": "Boston Bruins", "BUF": "Buffalo Sabres", "CGY": "Calgary Flames",
       "CAR": "Carolina Hurricanes", "CHI": "Chicago Blackhawks", "COL": "Colorado Avalanche",
       "CBJ": "Columbus Blue Jackets", "DAL": "Dallas Stars", "DET": "Detroit Red Wings", "EDM": "Edmonton Oilers",
       "FLA": "Florida Panthers", "LAK": "Los Angeles Kings", "LA": "Los Angeles Kings", "MIN": "Minnesota Wild",
       "MTL": "Montreal Canadiens", "NSH": "Nashville Predators", "NJD": "New Jersey Devils",
       "NJ": "New Jersey Devils", "NYI": "New York Islanders", "NYR": "New York Rangers", "OTT": "Ottawa Senators",
       "PHI": "Philadelphia Flyers", "PIT": "Pittsburgh Penguins", "SJS": "San Jose Sharks", "SJ": "San Jose Sharks",
       "SEA": "Seattle Kraken", "STL": "St Louis Blues", "TBL": "Tampa Bay Lightning", "TB": "Tampa Bay Lightning",
       "TOR": "Toronto Maple Leafs", "UTA": "Utah Mammoth", "VAN": "Vancouver Canucks",
       "VGK": "Vegas Golden Knights", "WSH": "Washington Capitals", "WPG": "Winnipeg Jets"}

c = connect()
build_feat(c)
build_lad(c)
c.execute("CREATE MACRO nrm(x) AS regexp_replace(replace(lower(strip_accents(x)), 'state', 'st'), '[^a-z0-9]', '', 'g')")
c.execute("CREATE MACRO pnm(x) AS regexp_replace(regexp_replace(lower(strip_accents(x)), "
          "'\\s+(jr|sr|ii|iii|iv)\\.?$', ''), '[^a-z]', '', 'g')")
c.execute("CREATE TABLE abbr(sport VARCHAR, ab VARCHAR, full_name VARCHAR)")
c.executemany("INSERT INTO abbr VALUES (?, ?, ?)",
              [("nba", k, v) for k, v in NBA.items()] + [("nhl", k, v) for k, v in NHL.items()])

# ---- Kalshi legs: last pre-tip row per leg
c.execute(f"""CREATE TABLE kl AS
    SELECT * FROM (
      SELECT sport, market, CAST(threshold AS DOUBLE) AS thr, player, team, teams, ticker, event, side, leg,
             CAST(model_p AS DOUBLE) AS model_p, CAST(ask AS DOUBLE) AS ask, CAST(bid AS DOUBLE) AS bid,
             CAST(fee AS DOUBLE) AS fee,
             CAST(tip AS TIMESTAMPTZ) AT TIME ZONE 'UTC' AS tip_utc,
             CAST(logged_at AS TIMESTAMPTZ) AT TIME ZONE 'UTC' AS logged_utc,
             split_part(teams, '@', 1) AS away_k, split_part(teams, '@', 2) AS home_k,
             regexp_extract(split_part(ticker, '-', 3), '^([A-Z]+)', 1) AS team_code,
             regexp_replace(split_part(ticker, '-', 2), '^[0-9]{{2}}[A-Z]{{3}}[0-9]{{2}}', '') AS event_code,
             row_number() OVER (PARTITION BY leg ORDER BY logged_at DESC) AS rn
      FROM read_json_auto('{FT_LOG}', format='newline_delimited', sample_size=-1)
      WHERE src = 'live')
    WHERE rn = 1 AND tip_utc >= TIMESTAMP '2026-12-15 08:00:00'""")

# ---- event mapping (fail closed): same sport, tips within 30 min, both team names agree
c.execute("""CREATE TABLE kev AS SELECT DISTINCT sport, event, away_k, home_k, tip_utc FROM kl""")
c.execute("""CREATE TABLE emap AS
    WITH cand AS (
      SELECT k.sport, k.event, e.event_id,
             (nrm(e.home_team) = nrm(coalesce(ah.full_name, k.home_k))
              OR (ah.full_name IS NULL AND starts_with(nrm(e.home_team), nrm(k.home_k)))) AS home_ok,
             (nrm(e.away_team) = nrm(coalesce(aa.full_name, k.away_k))
              OR (aa.full_name IS NULL AND starts_with(nrm(e.away_team), nrm(k.away_k)))) AS away_ok
      FROM kev k
      JOIN ev e ON e.sport = k.sport AND abs(date_diff('second', e.tip_ts, k.tip_utc)) <= 1800
      LEFT JOIN abbr ah ON ah.sport = k.sport AND ah.ab = k.home_k
      LEFT JOIN abbr aa ON aa.sport = k.sport AND aa.ab = k.away_k),
    ok AS (SELECT sport, event, event_id, count(*) OVER (PARTITION BY sport, event) AS k
           FROM cand WHERE home_ok AND away_ok)
    SELECT sport, event, event_id FROM ok WHERE k = 1""")
show(c, "K0. Event mapping coverage (need >= 0.95 per sport before any table below is read)", """
    SELECT k.sport, count(*) AS kalshi_events, count(m.event_id) AS mapped,
           round(count(m.event_id) * 1.0 / count(*), 3) AS share
    FROM kev k LEFT JOIN emap m USING (sport, event) GROUP BY 1 ORDER BY 1""")
show(c, "K0b. Unmapped Kalshi events (first 40): add aliases, never guess", """
    SELECT k.sport, k.event, k.away_k, k.home_k, k.tip_utc FROM kev k LEFT JOIN emap m USING (sport, event)
    WHERE m.event_id IS NULL ORDER BY 1, 5 LIMIT 40""")

# ---- book rungs at close: ladder consensus plus the main line, US books (no Pinnacle in ladders)
c.execute("""CREATE TABLE rungs AS
    SELECT sport, event_id, replace(market, 'alternate_', '') AS mkt, key_pt, avg(p_a) AS p_a, count(*) AS n_books
    FROM (SELECT sport, event_id, market, key_pt, p_a FROM lad WHERE kind IN ('close', 'close_alts')
          UNION ALL
          SELECT sport, event_id, market, pt_a, p_a FROM fr
          WHERE role = 'close' AND market IN ('spreads', 'totals') AND bookmaker <> 'pinnacle')
    GROUP BY 1, 2, 3, 4""")
c.execute("""CREATE TABLE ml AS
    SELECT sport, event_id, role,
           max(CASE WHEN bookmaker = 'pinnacle' THEN p_a END) AS p_home_pin,
           avg(CASE WHEN bookmaker IN ('draftkings','fanduel','betmgm','williamhill_us','betrivers','fanatics')
                    THEN p_a END) AS p_home_ret,
           max(CASE WHEN bookmaker = 'pinnacle' THEN snap_ts END) AS pin_snap_ts
    FROM fr WHERE market = 'h2h' AND role IN ('t60', 'close') GROUP BY 1, 2, 3""")
c.execute("""CREATE TABLE props AS
    SELECT sport, event_id, replace(market, '_alternate', '') AS mkt, pnm(player) AS pkey, point,
           median(imp(price)) AS q_over_raw, count(*) AS n_books
    FROM eo WHERE kind = 'close' AND player IS NOT NULL AND outcome = 'Over' AND price IS NOT NULL
      AND snap_ts < tip_ts GROUP BY 1, 2, 3, 4, 5""")

# ---- p_yes from books for each Kalshi leg, then oriented to the leg's side
c.execute("""CREATE TABLE j AS
    WITH y AS (
      SELECT k.*, m.event_id,
             ends_with(k.event_code, k.team_code) AS is_home,
             CASE
               WHEN k.market = 'moneyline' THEN
                    CASE WHEN ends_with(k.event_code, k.team_code) THEN c1.p_home_pin ELSE 1 - c1.p_home_pin END
               WHEN k.market = 'total' THEN rt.p_a
               WHEN k.market = 'spread' AND ends_with(k.event_code, k.team_code) THEN rh.p_a
               WHEN k.market = 'spread' THEN 1 - ra.p_a
               WHEN k.market LIKE 'player_%' THEN pr.q_over_raw END AS book_yes,
             CASE WHEN k.market = 'moneyline' THEN
                    CASE WHEN ends_with(k.event_code, k.team_code) THEN t1.p_home_pin ELSE 1 - t1.p_home_pin END
                  END AS pin_yes_t60,
             t1.pin_snap_ts AS t60_ts,
             CASE WHEN k.market LIKE 'player_%' THEN 'raw_vig_in' ELSE 'no_vig' END AS book_kind
      FROM kl k
      JOIN emap m ON m.sport = k.sport AND m.event = k.event
      LEFT JOIN ml c1 ON c1.sport = k.sport AND c1.event_id = m.event_id AND c1.role = 'close'
      LEFT JOIN ml t1 ON t1.sport = k.sport AND t1.event_id = m.event_id AND t1.role = 't60'
      LEFT JOIN rungs rt ON k.market = 'total' AND rt.sport = k.sport AND rt.event_id = m.event_id
                         AND rt.mkt = 'totals' AND rt.key_pt = k.thr
      LEFT JOIN rungs rh ON k.market = 'spread' AND rh.sport = k.sport AND rh.event_id = m.event_id
                         AND rh.mkt = 'spreads' AND rh.key_pt = -k.thr
      LEFT JOIN rungs ra ON k.market = 'spread' AND ra.sport = k.sport AND ra.event_id = m.event_id
                         AND ra.mkt = 'spreads' AND ra.key_pt = k.thr
      LEFT JOIN props pr ON k.market LIKE 'player_%' AND pr.sport = k.sport AND pr.event_id = m.event_id
                         AND pr.mkt = k.market AND pr.pkey = pnm(k.player) AND pr.point = k.thr - 0.5)
    SELECT y.*, (ask + bid) / 2 AS mid,
           CASE WHEN side = 'yes' THEN book_yes ELSE 1 - book_yes END AS book_side,
           CASE WHEN side = 'yes' THEN pin_yes_t60 ELSE 1 - pin_yes_t60 END AS pin_side_t60,
           r.result
    FROM y LEFT JOIN read_json_auto('{res}', format='newline_delimited') r USING (ticker)""".format(res=FT_RES))

BAND = """CASE WHEN mid < 0.75 THEN 'a <0.75' WHEN mid < 0.80 THEN 'b 0.75-0.80' WHEN mid < 0.85 THEN 'c 0.80-0.85'
               WHEN mid < 0.90 THEN 'd 0.85-0.90' WHEN mid < 0.95 THEN 'e 0.90-0.95' ELSE 'f 0.95+' END"""

show(c, "K1. Rung coverage: share of mapped Kalshi legs with a book price at the same rung", """
    SELECT sport, market, count(*) AS legs, round(avg(CASE WHEN book_side IS NOT NULL THEN 1.0 ELSE 0 END), 3) AS share
    FROM j GROUP BY 1, 2 ORDER BY 1, 2""")

show(c, "K2. Kalshi mid minus book price at close (LOOK-AHEAD on the book side; props are vig-in raw)", f"""
    SELECT sport, market, book_kind, {BAND} AS band, count(*) AS legs, count(DISTINCT event_id) AS events,
           round(avg(mid) * 100, 2) AS kalshi_mid, round(avg(book_side) * 100, 2) AS book,
           round(avg(mid - book_side) * 100, 2) AS mean_gap_pp, round(avg(abs(mid - book_side)) * 100, 2) AS mad_pp,
           round(avg(CASE WHEN abs(mid - book_side) >= 0.03 THEN 1.0 ELSE 0 END), 3) AS share_ge_3pp,
           round(avg(ask - bid) * 100, 2) AS kalshi_spread_c
    FROM j WHERE book_side IS NOT NULL AND ask BETWEEN 0.02 AND 0.99
    GROUP BY 1, 2, 3, 4 ORDER BY 1, 2, 4""", max_rows=400)

show(c, "K3. CLEAN (no look-ahead): Pinnacle T-60 moneyline vs Kalshi quotes logged AFTER that snapshot", f"""
    SELECT sport, {BAND} AS band, count(*) AS legs, count(DISTINCT event_id) AS events,
           round(avg(mid - pin_side_t60) * 100, 2) AS mean_gap_pp,
           round(avg(abs(mid - pin_side_t60)) * 100, 2) AS mad_pp,
           round(avg(date_diff('second', t60_ts, logged_utc)) / 60.0, 1) AS kalshi_minus_pin_min
    FROM j WHERE market = 'moneyline' AND pin_side_t60 IS NOT NULL AND logged_utc >= t60_ts
    GROUP BY 1, 2 ORDER BY 1, 2""")

# ---- K4: calibration on settled legs, common set, event-clustered
d = c.sql("""SELECT sport, market, event_id, side, mid, ask, fee, model_p, book_side, book_kind,
                    CASE WHEN result = side THEN 1.0 WHEN result IN ('yes', 'no') THEN 0.0 END AS y
             FROM j WHERE book_side IS NOT NULL AND model_p IS NOT NULL""").df().dropna(subset=["y"])
print("\n## K4. Settled legs, Kalshi mid in [0.80, 0.95): hit minus each forecast, and Brier differences")
print("sport market n events hit mid ask book model | Brier(book)-Brier(mid) [CI] | Brier(model)-Brier(mid) [CI]")
z = d[(d["mid"] >= 0.80) & (d["mid"] < 0.95)]
for (sport, market), g in z.groupby(["sport", "market"]):
    if len(g) < 200:
        continue
    ev_ = g["event_id"].to_numpy()
    one = np.ones(len(g))
    bb = boot_ratio(((g["book_side"] - g["y"]) ** 2 - (g["mid"] - g["y"]) ** 2).to_numpy(), one, ev_)
    bm = boot_ratio(((g["model_p"] - g["y"]) ** 2 - (g["mid"] - g["y"]) ** 2).to_numpy(), one, ev_)
    print(f"{sport} {market} n={len(g)} ev={bb[3]} hit={g['y'].mean():.4f} mid={g['mid'].mean():.4f} "
          f"ask={g['ask'].mean():.4f} book={g['book_side'].mean():.4f} model={g['model_p'].mean():.4f} | "
          f"{bb[0]:+.5f} [{bb[1]:+.5f},{bb[2]:+.5f}] | {bm[0]:+.5f} [{bm[1]:+.5f},{bm[2]:+.5f}]")

print("\n## K5. DIAGNOSTIC ONLY (book side is later than the Kalshi quote): buy at ask when book - ask - fee >= tau")
for tau in (0.0, 0.01, 0.02, 0.03):
    t = d[(d["book_kind"] == "no_vig") & (d["book_side"] - d["ask"] - d["fee"] >= tau) & (d["ask"] >= 0.75)]
    if len(t) < 50:
        print(f"tau={tau:.2f} n={len(t)} (too few)")
        continue
    pnl = (t["y"] - t["ask"] - t["fee"]).to_numpy()
    est = boot_ratio(pnl, (t["ask"] + t["fee"]).to_numpy(), t["event_id"].to_numpy())
    print(f"tau={tau:.2f} n={len(t)} events={est[3]} hit={t['y'].mean():.4f} ask={t['ask'].mean():.4f} "
          f"ROI={est[0] * 100:+.2f}% [{est[1] * 100:+.2f},{est[2] * 100:+.2f}]")
