#!/usr/bin/env python3
import glob, json, re, datetime as dt
from collections import Counter, defaultdict
import duckdb

ROOT = "/workspace/master-betting"
QTL_GLOB = f"{ROOT}/research/model_continuous/quote_time_log/log/snap_*.parquet"
ODDS_SNAP_ROOT = f"{ROOT}/data/odds_api_historical/game_snapshots"

con = duckdb.connect()
con.execute("PRAGMA memory_limit='2GB'")
con.execute("PRAGMA threads=2")

# 1. Check the 29 'PROT' tickers in KXNHLPTS!
print("=== 1. CHECK 'PROT' SUBSTRING MATCHES IN quote_time_log ===")
prots = con.execute(f"""
SELECT DISTINCT sport, series, ticker, kalshi_title, player
FROM read_parquet('{QTL_GLOB}', union_by_name=true)
WHERE (series LIKE '%PROT%' OR ticker LIKE '%PROT%') AND game_date_pt <= '2026-12-26'
ORDER BY ticker
""").fetchall()
print(f"count={len(prots)}")
for p in prots[:15]:
    print(" ", p)

# 2. Check all columns / markets in Pinnacle game_snapshots AND check if NHL/NFL/NCAAB match cleanly
con.execute(f"""
CREATE TEMP TABLE t60 AS
WITH ranked AS (
  SELECT snapshot_id, snapshot_ts_utc, sport, series, market_type, event_ticker, game_key,
         ticker, kalshi_title, yes_sub_title, line, game_start_utc, game_date_pt,
         minutes_to_tip, pregame, bid, ask, mid, (ask - bid) AS spread, side,
         ROW_NUMBER() OVER (
           PARTITION BY ticker, side
           ORDER BY ABS(minutes_to_tip - 60) ASC, snapshot_ts_utc ASC, snapshot_id ASC
         ) AS rn
  FROM read_parquet('{QTL_GLOB}', union_by_name=true)
  WHERE game_date_pt <= '2026-12-26'
    AND pregame = true
    AND bid > 0 AND ask >= bid AND ask < 1
    AND minutes_to_tip BETWEEN 45 AND 75
    AND market_type IN ('moneyline','spread','total')
)
SELECT * EXCLUDE (rn) FROM ranked WHERE rn = 1 AND spread <= 0.10
""")

def norm_txt(s):
    if not s: return ""
    # strip accents roughly (Montréal -> montreal)
    s = s.lower().replace("é", "e").replace("è", "e").replace("á", "a").replace("ö", "o").replace("ü", "u")
    return re.sub(r"[^a-z0-9]+", " ", s).strip()

def parse_iso(s):
    if not s: return None
    return dt.datetime.fromisoformat(s.replace("Z", "+00:00"))

print("\n=== 2. G3 PINNACLE MATCH COUNTS (FIXED INDICES, game lines only, <= 2026-12-26) ===")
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
      AND market IN ('h2h','spreads','totals')
    """).fetchall()
    pin_events = defaultdict(list)
    mk_counts = Counter()
    ev_meta = {}
    for ev, comm, ht, at, mk, pt, sts, mlu, blu in pin_rows:
        pin_events[ev].append((mk, pt, parse_iso(sts), parse_iso(mlu), parse_iso(blu)))
        mk_counts[mk] += 1
        if ev not in ev_meta:
            ev_meta[ev] = (parse_iso(comm), norm_txt(ht), norm_txt(at), ht, at)
    ev_list = [(m[0], ev, m[1], m[2]) for ev, m in ev_meta.items() if m[0]]

    k_rows = con.execute(f"""
    SELECT game_key, event_ticker, game_date_pt, game_start_utc, snapshot_ts_utc,
           market_type, ticker, line, kalshi_title, yes_sub_title
    FROM t60
    WHERE sport = '{sp_up}' AND side = 'yes'
    """).fetchall()
    k_games = defaultdict(list)
    for r in k_rows:
        k_games[r[0]].append(r)

    matched_games = {}
    for gk, rows in k_games.items():
        gstart = parse_iso(rows[0][3])
        if not gstart: continue
        ml_subs = sorted({norm_txt(r[9]) for r in rows if r[5] == 'moneyline' and r[9]})
        any_title = " ".join(norm_txt(r[8]) for r in rows[:6])
        cands = []
        for pts, ev, htn, atn in ev_list:
            if abs((pts - gstart).total_seconds()) > 6 * 3600:
                continue
            score = 0
            ht_norm = htn.replace(" state", " st")
            at_norm = atn.replace(" state", " st")
            if ml_subs:
                for s in ml_subs:
                    s_alt = s.replace(" st", " state")
                    # handle "los angeles l" / "new york r" / "montreal" / "utah" / "tampa bay"
                    if s and (s in htn or s in atn or s in ht_norm or s in at_norm or s_alt in htn or s_alt in atn):
                        score += 2
                    else:
                        toks = [t for t in s.split() if len(t) >= 3]
                        if toks and (all(t in htn for t in toks) or all(t in atn for t in toks)):
                            score += 2
            if score < 4:
                h_words = [w for w in htn.split() if len(w) >= 4]
                a_words = [w for w in atn.split() if len(w) >= 4]
                if h_words and a_words and any(w in any_title for w in h_words) and any(w in any_title for w in a_words):
                    score = max(score, 3)
            if score >= 3:
                cands.append((score, abs((pts - gstart).total_seconds()), ev))
        if cands:
            cands.sort(key=lambda x: (-x[0], x[1]))
            matched_games[gk] = cands[0][2]

    m_map = {'moneyline': 'h2h', 'spread': 'spreads', 'total': 'totals'}
    stats = {}
    for mt in ['moneyline', 'spread', 'total']:
        stats[mt] = dict(k_mkts=0, k_games=set(), pin_mkts=0, pin_games=set(), pin_dates=set(),
                         pin_60m_games=set(), exact_mkts=0, exact_games=set(), exact_dates=set(),
                         exact_60m_games=set(), lags=[])
    for gk, rows in k_games.items():
        ev = matched_games.get(gk)
        for r in rows:
            mt = r[5]; k_ts = parse_iso(r[4]); k_line = r[7]; gdate = r[2]
            s = stats[mt]
            s['k_mkts'] += 1; s['k_games'].add(gk)
            if not ev: continue
            om = m_map[mt]
            elig = [p for p in pin_events[ev] if p[0] == om and p[2] and p[2] <= k_ts]
            if not elig: continue
            best_ts = max(p[2] for p in elig)
            lag_min = (k_ts - best_ts).total_seconds() / 60.0
            s['pin_mkts'] += 1; s['pin_games'].add(gk); s['pin_dates'].add(gdate); s['lags'].append(lag_min)
            if lag_min <= 60:
                s['pin_60m_games'].add(gk)
            # Also check exact line match at latest eligible snapshot (spreads/totals) or ML
            if mt == 'moneyline':
                s['exact_mkts'] += 1; s['exact_games'].add(gk); s['exact_dates'].add(gdate)
                if lag_min <= 60: s['exact_60m_games'].add(gk)
            elif k_line is not None:
                pts_at_best = {round(abs(float(p[1])), 3) for p in elig if p[2] == best_ts and p[1] is not None}
                if round(abs(float(k_line)), 3) in pts_at_best:
                    s['exact_mkts'] += 1; s['exact_games'].add(gk); s['exact_dates'].add(gdate)
                    if lag_min <= 60: s['exact_60m_games'].add(gk)

    print(f"\n  {sp_up}: Pinnacle events={len(pin_events)}, rows={len(pin_rows):,}, markets={dict(mk_counts)}")
    print(f"    Kalshi T-60 games={len(k_games)}, matched_to_Pinnacle_event={len(matched_games)}")
    # Show up to 3 unmatched samples if > 0
    unm = [gk for gk in sorted(k_games) if gk not in matched_games]
    if unm:
        print(f"    unmatched sample ({len(unm)}): {[(u, k_games[u][0][9]) for u in unm[:4]]}")
    for mt in ['moneyline', 'spread', 'total']:
        s = stats[mt]
        lg = sorted(s['lags'])
        med = round(lg[len(lg)//2], 1) if lg else None
        p90 = round(lg[int(len(lg)*0.9)], 1) if lg else None
        print(f"    {mt:<10s}: k={s['k_mkts']:>5,}m/{len(s['k_games']):>3}g | pin<=k: {s['pin_mkts']:>5,}m/{len(s['pin_games']):>3}g/{len(s['pin_dates']):>2}d (<=60m:{len(s['pin_60m_games']):>3}g) | exact_line: {s['exact_mkts']:>4,}m/{len(s['exact_games']):>3}g/{len(s['exact_dates']):>2}d (<=60m:{len(s['exact_60m_games']):>3}g) | lag_min med/p90={med}/{p90}")
