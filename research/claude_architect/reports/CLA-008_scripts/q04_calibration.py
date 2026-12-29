#!/usr/bin/env python3
"""CLA-008 q04: calibration of book no-vig prices on 80-95% alternate rungs. UNTESTED DRAFT. Read-only.

Run:  python3 research/claude_architect/reports/CLA-008_scripts/q04_calibration.py --results PATH [--teammap CSV]

The Odds API dataset holds NO outcomes. --results is a parquet or CSV built by Freebuff from read-only
exports (never from a live .db) with columns:
    sport, home_team, away_team, game_date, home_score, away_score            (game_date = US local date)
  or, when Odds API ids are already attached:
    sport, event_id, home_score, away_score
--teammap (optional CSV: sport, source_name, odds_api_name) renames results teams to Odds API names.
The join fails closed: it aborts when fewer than 95% of dataset events with a ladder are matched.

Pre-registered primary endpoint: hit - no_vig on favourite-side rungs in [0.80, 0.95), consensus of
>= 2 books, proportional de-vig, event-clustered bootstrap (B=2000, seed 20261226). Everything else is secondary.
"""
import argparse
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cla008_common import boot_ratio, build_feat, build_lad, connect, power_devig, show  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("--results", required=True)
ap.add_argument("--teammap")
ap.add_argument("--min-match", type=float, default=0.95)
a = ap.parse_args()

c = connect()
build_feat(c)
build_lad(c)
reader = "read_parquet" if a.results.endswith(".parquet") else "read_csv_auto"
c.execute(f"CREATE TABLE res_raw AS SELECT * FROM {reader}('{a.results}')")
cols = {r[0] for r in c.sql("DESCRIBE res_raw").fetchall()}
c.execute("CREATE MACRO nrm(x) AS regexp_replace(lower(strip_accents(x)), '[^a-z0-9]', '', 'g')")

if "event_id" in cols:
    c.execute("""CREATE TABLE res AS SELECT sport, event_id, CAST(home_score AS DOUBLE) AS hs,
                 CAST(away_score AS DOUBLE) AS aws FROM res_raw WHERE home_score IS NOT NULL""")
else:
    if a.teammap:
        c.execute(f"CREATE TABLE tm AS SELECT * FROM read_csv_auto('{a.teammap}')")
    else:
        c.execute("CREATE TABLE tm(sport VARCHAR, source_name VARCHAR, odds_api_name VARCHAR)")
    c.execute("""CREATE TABLE res AS
        WITH r AS (
          SELECT r.sport, CAST(r.game_date AS DATE) AS gd,
                 nrm(coalesce(h.odds_api_name, r.home_team)) AS hn, nrm(coalesce(w.odds_api_name, r.away_team)) AS an,
                 CAST(r.home_score AS DOUBLE) AS hs, CAST(r.away_score AS DOUBLE) AS aws
          FROM res_raw r
          LEFT JOIN tm h ON h.sport = r.sport AND h.source_name = r.home_team
          LEFT JOIN tm w ON w.sport = r.sport AND w.source_name = r.away_team
          WHERE r.home_score IS NOT NULL),
        m AS (
          SELECT e.sport, e.event_id, r.hs, r.aws, count(*) OVER (PARTITION BY e.sport, e.event_id) AS k
          FROM ev e JOIN r ON r.sport = e.sport AND r.hn = nrm(e.home_team) AND r.an = nrm(e.away_team)
               -- US slate date: tip in UTC minus 11 h (ET minus the 6 h slate offset used in CLA-006 section 4.1)
               AND r.gd = CAST(e.tip_ts - INTERVAL 11 HOUR AS DATE))
        SELECT sport, event_id, hs, aws FROM m WHERE k = 1""")

cov = c.sql("""SELECT l.sport, count(DISTINCT l.event_id) AS ladder_events,
                      count(DISTINCT r.event_id) AS matched
               FROM lad l LEFT JOIN res r USING (sport, event_id)
               WHERE l.kind IN ('close', 'close_alts') GROUP BY 1 ORDER BY 1""").df()
cov["share"] = cov["matched"] / cov["ladder_events"]
print("## Outcome match coverage\n" + cov.to_string(index=False))
bad = cov[cov["share"] < a.min_match]
if len(bad):
    print(f"\nFAIL CLOSED: match rate below {a.min_match:.0%} for {list(bad['sport'])}. "
          "Fix names (--teammap) before reading any calibration number.")
    c.execute("DELETE FROM res WHERE sport IN (SELECT unnest(?))", [list(bad["sport"])])

show(c, "S. Re-estimated SD of result minus Pinnacle closing number (replaces the [P] sigmas)", """
    SELECT f.sport, f.market, count(*) AS games,
           round(stddev_samp(CASE WHEN f.market = 'spreads' THEN (r.hs - r.aws) + f.pt_a
                                  ELSE (r.hs + r.aws) - f.pt_a END), 2) AS sd,
           round(avg(CASE WHEN f.market = 'spreads' THEN (r.hs - r.aws) + f.pt_a
                          ELSE (r.hs + r.aws) - f.pt_a END), 3) AS mean_error
    FROM fr f JOIN res r USING (sport, event_id)
    WHERE f.role = 'close' AND f.bookmaker = 'pinnacle' AND f.market IN ('spreads', 'totals')
    GROUP BY 1, 2 ORDER BY 1, 2""")

# ---- rung outcomes, favourite-side orientation
d = c.sql("""
    SELECT l.sport, l.market, l.event_id, l.bookmaker, l.key_pt, l.q_a, l.q_b, l.p_a,
           CASE WHEN l.market = 'alternate_totals' THEN (r.hs + r.aws) - l.key_pt
                ELSE (r.hs - r.aws) + l.key_pt END AS z
    FROM lad l JOIN res r USING (sport, event_id)
    WHERE l.kind IN ('close', 'close_alts')""").df()
d = d[d["z"] != 0].copy()  # pushes removed
d["y_a"] = (d["z"] > 0).astype(float)
d["p_pow"] = power_devig(d["q_a"].to_numpy(), d["q_b"].to_numpy())


def orient(df, pcol):
    fav = df[pcol] >= 0.5
    return np.where(fav, df[pcol], 1 - df[pcol]), np.where(fav, df["y_a"], 1 - df["y_a"])


BANDS = [(0.75, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 1.001), (0.80, 0.95)]


def table(df, pcol, label):
    pf, yf = orient(df, pcol)
    print(f"\n## {label}\nsport market band n_rows events mean_p hit hit-p [95% CI]")
    for (sport, market), idx in df.groupby(["sport", "market"]).groups.items():
        loc = df.index.get_indexer(idx)
        for lo, hi in BANDS:
            m = loc[(pf[loc] >= lo) & (pf[loc] < hi)]
            if len(m) < 200:
                continue
            est = boot_ratio(yf[m] - pf[m], np.ones(len(m)), df["event_id"].to_numpy()[m])
            print(f"{sport} {market} {lo:.2f}-{min(hi, 1):.2f} {len(m)} {est[3]} "
                  f"{pf[m].mean():.4f} {yf[m].mean():.4f} {est[0] * 100:+.2f}pp [{est[1] * 100:+.2f},{est[2] * 100:+.2f}]")


cons = (d.groupby(["sport", "market", "event_id", "key_pt"], as_index=False)
          .agg(p_a=("p_a", "mean"), p_pow=("p_pow", "mean"), y_a=("y_a", "first"), n_books=("bookmaker", "count")))
cons = cons[cons["n_books"] >= 2].reset_index(drop=True)
table(cons, "p_a", "C1 (PRIMARY). Consensus (>=2 books), proportional de-vig")
table(cons, "p_pow", "C2. Consensus, power de-vig (sensitivity)")

# one rung per event-market-side, nearest to 0.875, so that deep ladders do not dominate
pf, _ = orient(cons, "p_a")
cons["pf"], cons["fav_a"] = pf, cons["p_a"] >= 0.5
one = cons[(cons["pf"] >= 0.80) & (cons["pf"] < 0.95)].copy()
one["dist"] = (one["pf"] - 0.875).abs()
one = one.sort_values("dist").groupby(["sport", "market", "event_id", "fav_a"], as_index=False).first()
table(one.reset_index(drop=True), "p_a", "C3. One rung per event-market-side (nearest 0.875), proportional")

for book in ("draftkings", "fanduel", "betmgm", "williamhill_us", "betrivers", "fanatics", "bovada",
             "circasports", "betonlineag"):
    b = d[d["bookmaker"] == book].reset_index(drop=True)
    if len(b) >= 1000:
        table(b, "p_a", f"C4. Single book: {book}, proportional")

# ---- main-line proper scores: Pinnacle close vs retail consensus close, paired on the same events
ml = c.sql("""
    WITH x AS (
      SELECT f.sport, f.market, f.event_id,
             max(CASE WHEN f.bookmaker = 'pinnacle' THEN f.p_a END) AS p_pin,
             avg(CASE WHEN f.bookmaker IN ('draftkings','fanduel','betmgm','williamhill_us','betrivers','fanatics')
                      THEN f.p_a END) AS p_ret
      FROM fr f WHERE f.role = 'close' AND f.market = 'h2h' GROUP BY 1, 2, 3)
    SELECT x.*, CASE WHEN r.hs > r.aws THEN 1.0 WHEN r.hs < r.aws THEN 0.0 END AS y
    FROM x JOIN res r USING (sport, event_id) WHERE p_pin IS NOT NULL AND p_ret IS NOT NULL""").df().dropna()
print("\n## C5. Moneyline close: Brier(Pinnacle) - Brier(retail consensus), negative favours Pinnacle")
for sport, g in ml.groupby("sport"):
    dif = (g["p_pin"] - g["y"]) ** 2 - (g["p_ret"] - g["y"]) ** 2
    est = boot_ratio(dif.to_numpy(), np.ones(len(g)), g["event_id"].to_numpy())
    print(f"{sport} n={len(g)} dBrier={est[0]:+.6f} [{est[1]:+.6f},{est[2]:+.6f}]")
