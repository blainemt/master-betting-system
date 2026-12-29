#!/usr/bin/env python3
"""CLA-008 shared helpers.

READ-ONLY. In-memory DuckDB over parquet / JSONL only. Never opens a .db / .sqlite file
(checkpoint.sqlite included). Writes nothing unless a script is given --out.

STATUS: UNTESTED DRAFT. The authoring session could not execute Python (headless permission
denial), so nothing here has been run. Run q00_env.py first; expect small fixes.

Conventions
-----------
Timestamps in the dataset are ISO strings ("2026-12-20T22:55:36Z"); they are parsed to naive UTC.
Two-sided quote orientation ("A" side):
  h2h      A = home team wins
  spreads  A = home team covers handicap pt_a   (home_margin + pt_a > 0)
  totals   A = Over pt_a
p_a is the proportional no-vig probability of side A; ovr is the overround (q_a + q_b - 1).
"""
import duckdb
import numpy as np

ROOT = "/workspace/master-betting"
OA = ROOT + "/data/odds_api_historical"
FT_LOG = ROOT + "/research/forward_tracker/log.jsonl"
FT_RES = ROOT + "/research/forward_tracker/results.jsonl"
TSF = "%Y-%m-%dT%H:%M:%SZ"
SEED = 20261226

SHARP = "pinnacle"
SHARP2 = ("circasports", "betonlineag", "lowvig", "matchbook")
RETAIL = ("draftkings", "fanduel", "betmgm", "williamhill_us", "betrivers", "fanatics", "bovada", "espnbet")

# SD of (result - closing number). All [P] assumed; q04 re-estimates them from results.
SIGMA = {
    ("nba", "spreads"): 12.0, ("nba", "totals"): 18.0,
    ("ncaab", "spreads"): 11.0, ("ncaab", "totals"): 17.0,
    ("nfl", "spreads"): 12.5, ("nfl", "totals"): 13.5,
    ("ncaaf", "spreads"): 16.0, ("ncaaf", "totals"): 17.0,
}


def connect():
    c = duckdb.connect(":memory:")
    c.execute("SET threads TO 4")
    c.execute("CREATE MACRO imp(a) AS CASE WHEN a < 0 THEN (-a) / ((-a) + 100.0) "
              "WHEN a > 0 THEN 100.0 / (a + 100.0) END")
    c.execute(f"CREATE MACRO pts(s) AS try_strptime(s, '{TSF}')")
    # hive_partitioning=false: every file already carries its own sport / kind columns.
    c.execute(f"""CREATE VIEW gs AS
        SELECT sport, phase, event_id, home_team, away_team, bookmaker, market, outcome,
               CAST(point AS DOUBLE) AS point, CAST(price AS DOUBLE) AS price,
               snapshot_ts AS snap_raw, requested_date,
               pts(snapshot_ts) AS snap_ts, pts(commence_time) AS tip_ts,
               pts(market_last_update) AS quote_ts
        FROM read_parquet('{OA}/game_snapshots/sport=*/snap_*.parquet',
                          union_by_name=true, hive_partitioning=false)""")
    c.execute(f"""CREATE VIEW tg AS
        SELECT sport, event_id, role, snapshot_ts AS snap_raw, requested_date,
               pts(commence_time) AS tip_sched
        FROM read_parquet('{OA}/targets/sport=*/game_snapshot_targets.parquet',
                          union_by_name=true, hive_partitioning=false)
        WHERE snapshot_ts IS NOT NULL""")
    c.execute(f"""CREATE VIEW ev AS
        SELECT sport, event_id, home_team, away_team, pts(commence_time) AS tip_ts
        FROM read_parquet('{OA}/events/sport=*/events.parquet',
                          union_by_name=true, hive_partitioning=false)""")
    c.execute(f"""CREATE VIEW eo AS
        SELECT sport, phase, kind, event_id, home_team, away_team, bookmaker, market, outcome, player,
               CAST(point AS DOUBLE) AS point, CAST(price AS DOUBLE) AS price,
               pts(snapshot_ts) AS snap_ts, pts(commence_time) AS tip_ts,
               pts(market_last_update) AS quote_ts
        FROM read_parquet('{OA}/event_odds/sport=*/kind=*/*.parquet',
                          union_by_name=true, hive_partitioning=false)
        WHERE market IS NOT NULL""")
    return c


def build_feat(c):
    """feat: one row per (sport, event, snapshot, book, featured market), pregame, two-sided only.
    fr: feat joined to its role(s) (open / t60 / close) through the targets table."""
    c.execute("""CREATE OR REPLACE TABLE feat AS
    WITH o AS (
      SELECT sport, event_id, snap_raw, snap_ts, tip_ts, quote_ts, bookmaker, market, point,
             imp(price) AS q,
             CASE WHEN market = 'totals' THEN CASE outcome WHEN 'Over' THEN 'A' WHEN 'Under' THEN 'B' END
                  WHEN outcome = home_team THEN 'A'
                  WHEN outcome = away_team THEN 'B' END AS side
      FROM gs
      WHERE market IN ('h2h', 'spreads', 'totals') AND price IS NOT NULL AND snap_ts < tip_ts
    ), g AS (
      SELECT sport, event_id, snap_raw, bookmaker, market,
             min(snap_ts) AS snap_ts, min(tip_ts) AS tip_ts, max(quote_ts) AS quote_ts,
             max(CASE WHEN side = 'A' THEN point END) AS pt_a,
             max(CASE WHEN side = 'B' THEN point END) AS pt_b,
             max(CASE WHEN side = 'A' THEN q END) AS q_a,
             max(CASE WHEN side = 'B' THEN q END) AS q_b,
             count(*) AS n_out
      FROM o WHERE side IS NOT NULL
      GROUP BY sport, event_id, snap_raw, bookmaker, market
    )
    SELECT *, q_a + q_b - 1 AS ovr, q_a / (q_a + q_b) AS p_a,
           date_diff('second', quote_ts, snap_ts) AS quote_age_s,
           date_diff('second', snap_ts, tip_ts) / 60.0 AS mins_to_tip
    FROM g
    WHERE n_out = 2 AND q_a IS NOT NULL AND q_b IS NOT NULL
      AND (market = 'h2h' OR (market = 'totals' AND pt_a = pt_b)
           OR (market = 'spreads' AND pt_a = -pt_b))""")
    c.execute("""CREATE OR REPLACE TABLE fr AS
        SELECT f.*, t.role FROM feat f
        JOIN tg t ON f.sport = t.sport AND f.event_id = t.event_id AND f.snap_raw = t.snap_raw""")


def build_lad(c):
    """lad: alternate spread / total rungs, two-sided, proportional no-vig.
    key_pt = total line, or HOME handicap (away quotes are flipped to the home handicap).
    p_a = P(Over key_pt) or P(home_margin + key_pt > 0)."""
    c.execute("""CREATE OR REPLACE TABLE lad AS
    WITH o AS (
      SELECT sport, kind, event_id, bookmaker, market, snap_ts, tip_ts, imp(price) AS q,
             CASE WHEN market = 'alternate_totals' THEN point
                  WHEN outcome = home_team THEN point
                  WHEN outcome = away_team THEN -point END AS key_pt,
             CASE WHEN market = 'alternate_totals' THEN CASE outcome WHEN 'Over' THEN 'A' WHEN 'Under' THEN 'B' END
                  WHEN outcome = home_team THEN 'A'
                  WHEN outcome = away_team THEN 'B' END AS side
      FROM eo
      WHERE market IN ('alternate_spreads', 'alternate_totals') AND price IS NOT NULL AND point IS NOT NULL
        AND snap_ts < tip_ts
    ), g AS (
      SELECT sport, kind, event_id, bookmaker, market, key_pt,
             min(snap_ts) AS snap_ts, min(tip_ts) AS tip_ts,
             max(CASE WHEN side = 'A' THEN q END) AS q_a,
             max(CASE WHEN side = 'B' THEN q END) AS q_b,
             count(*) AS n_out
      FROM o WHERE side IS NOT NULL AND key_pt IS NOT NULL
      GROUP BY sport, kind, event_id, bookmaker, market, key_pt
    )
    SELECT *, q_a + q_b - 1 AS ovr, q_a / (q_a + q_b) AS p_a
    FROM g WHERE n_out = 2 AND q_a IS NOT NULL AND q_b IS NOT NULL""")


def show(c, title, sql, max_rows=200):
    print("\n## " + title)
    try:
        df = c.sql(sql).df()
        print(df.to_string(index=False, max_rows=max_rows))
        return df
    except Exception as e:  # keep going so one bad query does not hide the rest
        print("QUERY FAILED:", type(e).__name__, e)
        return None


def power_devig(qa, qb, iters=60):
    """Power method: find k with qa^k + qb^k = 1. Returns no-vig P(A)."""
    qa, qb = np.asarray(qa, float), np.asarray(qb, float)
    lo, hi = np.full_like(qa, 0.5), np.full_like(qa, 4.0)
    for _ in range(iters):
        k = (lo + hi) / 2
        s = qa ** k + qb ** k
        lo = np.where(s >= 1, k, lo)
        hi = np.where(s < 1, k, hi)
    k = (lo + hi) / 2
    return qa ** k / (qa ** k + qb ** k)


def boot_ratio(num, den, clusters, B=2000, seed=SEED, chunk=100):
    """Cluster bootstrap of sum(num) / sum(den). Returns (estimate, lo95, hi95, n_clusters)."""
    import pandas as pd
    d = pd.DataFrame({"n": np.asarray(num, float), "d": np.asarray(den, float),
                      "c": np.asarray(clusters)}).groupby("c", sort=False).sum()
    n, dd = d["n"].to_numpy(), d["d"].to_numpy()
    m = len(n)
    if m < 5 or dd.sum() == 0:
        return (float(n.sum() / dd.sum()) if dd.sum() else float("nan"), float("nan"), float("nan"), m)
    rng = np.random.default_rng(seed)
    est = []
    for _ in range(0, B, chunk):
        idx = rng.integers(0, m, size=(chunk, m))
        est.append(n[idx].sum(1) / dd[idx].sum(1))
    est = np.concatenate(est)[:B]
    return float(n.sum() / dd.sum()), float(np.nanquantile(est, 0.025)), float(np.nanquantile(est, 0.975)), m
