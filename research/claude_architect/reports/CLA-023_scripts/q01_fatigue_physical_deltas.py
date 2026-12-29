#!/usr/bin/env python3
"""CLA-023 q01 -- raw physical fatigue deltas (estimand E1), within player-season.

STATUS: DRAFT, NEVER EXECUTED. Written in a session where Python execution was
denied, so nothing here has been run. Column names are taken from other scripts'
source (fbq359 BASE_COLS, fbq414 bcols), NOT from the parquet itself. Step 0
prints the real schema and aborts if a required column is missing: fix the
names before trusting any output.

Read-only: DuckDB in-memory over parquet. Opens no SQLite DB. Writes nothing.

Usage (from repo root):
    python3 research/claude_architect/reports/CLA-023_scripts/q01_fatigue_physical_deltas.py
"""
import sys

import duckdb

BASE = "/workspace/master-betting/research/freebuff_runs/fs_nba_base.parquet"
REQUIRED = [
    "gid", "pid", "date_et", "season", "stat", "home", "actual", "min",
    "rest_days", "b2b", "three_in_four", "four_in_six",
    "altitude_visitor", "travel_miles", "tz_shift",
]
REGIMES = {
    "b2b": "b2b = 1",
    "three_in_four": "three_in_four = 1",
    "four_in_six": "four_in_six = 1",
    "altitude_visitor": "altitude_visitor = 1",
    "cross_country": "travel_miles >= 1500 and rest_days <= 1",
    "east_tz2": "tz_shift >= 2",
}
EXCLUDE_DATES = "('2026-11-28', '2026-11-29')"  # house rule

con = duckdb.connect(":memory:")

# --- Step 0: schema check -------------------------------------------------
cols = [r[0] for r in con.execute(f"describe select * from read_parquet('{BASE}')").fetchall()]
print("columns:", cols)
missing = [c for c in REQUIRED if c not in cols]
if missing:
    sys.exit(f"ABORT: missing columns {missing}; fix REQUIRED/REGIMES before running.")

con.execute(f"""
    create view b as
    select * from read_parquet('{BASE}')
    where cast(date_et as varchar) not in {EXCLUDE_DATES}
""")

# --- Step 1: leak / sanity assertions --------------------------------------
# One row per (gid, pid, stat); the tz sign convention must be eastward-positive
# for east_tz2 to mean what the report says -- check it against a known trip.
dup = con.execute("""
    select count(*) from (select gid, pid, stat from b group by 1, 2, 3 having count(*) > 1)
""").fetchone()[0]
print("duplicate (gid, pid, stat) keys:", dup)
print(con.execute("""
    select season, count(distinct gid) games, count(distinct pid) players,
           avg(cast(b2b as double)) b2b_rate,
           avg(cast(three_in_four as double)) r3in4,
           avg(cast(four_in_six as double)) r4in6,
           avg(cast(altitude_visitor as double)) alt_vis
    from b group by 1 order by 1
""").fetchdf().to_string())

# --- Step 2: within player-season demeaned deltas ---------------------------
# beta_R = mean over regime rows of (y - player-season mean of y on NON-regime rows).
# Players need >= 5 games in each state within the season. SE is clustered by
# date_et via the between-date variance of date-level means (conservative, simple).
# Outcomes available from this file: minutes, and `actual` per stat (and per-36).
OUTCOMES = {
    "min": "min",
    "actual": "actual",
    "actual_per36": "case when min > 0 then actual * 36.0 / min end",
}

rows = []
for rname, rexpr in REGIMES.items():
    for oname, oexpr in OUTCOMES.items():
        q = f"""
        with x as (
            select pid, season, stat, date_et, ({rexpr}) as r, ({oexpr}) as y
            from b where min > 0
        ),
        base as (
            select pid, season, stat,
                   avg(y) filter (where not r) as y0,
                   count(*) filter (where not r) as n0,
                   count(*) filter (where r) as n1
            from x where y is not null group by 1, 2, 3
        ),
        d as (
            select x.stat, x.date_et, x.y - base.y0 as dy
            from x join base using (pid, season, stat)
            where x.r and base.n0 >= 5 and base.n1 >= 5 and x.y is not null
        ),
        by_date as (
            select stat, date_et, avg(dy) as m, count(*) as n from d group by 1, 2
        )
        select stat,
               sum(m * n) / sum(n) as beta,
               stddev_samp(m) / sqrt(count(*)) as se_date,
               sum(n) as n_rows, count(*) as n_dates
        from by_date group by 1 order by 1
        """
        for stat, beta, se, n_rows, n_dates in con.execute(q).fetchall():
            rows.append((rname, oname, stat, beta, se, n_rows, n_dates))

print(f"\n{'regime':18s} {'outcome':13s} {'stat':8s} {'beta':>9s} {'95% CI':>22s} {'n':>8s} {'dates':>6s}")
for rname, oname, stat, beta, se, n_rows, n_dates in rows:
    if beta is None or se is None:
        continue
    lo, hi = beta - 1.96 * se, beta + 1.96 * se
    print(f"{rname:18s} {oname:13s} {str(stat):8s} {beta:9.3f} [{lo:9.3f},{hi:9.3f}] {int(n_rows):8d} {int(n_dates):6d}")

# --- Not covered here (needs box-level splits; see report section 3.1 / T1) --
# eFG%, 3P%, 3PA/36, OREB/DREB and P(dnp | regime) need fga/fgm/tpa/tpm/dnp,
# which are not in the column list above. Source them from player_features.pkl
# or the ESPN box JSON, confirm the schema, then add binomial GLMs with
# player-season fixed effects as specified in estimand E1.
print("\nNOTE: shooting-efficiency and DNP estimands are NOT computed by this draft.")
