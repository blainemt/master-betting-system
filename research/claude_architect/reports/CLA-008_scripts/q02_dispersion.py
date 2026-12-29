#!/usr/bin/env python3
"""CLA-008 q02: Pinnacle vs US books vs ladders, pricing dispersion. UNTESTED DRAFT. Read-only.

Run:  python3 research/claude_architect/reports/CLA-008_scripts/q02_dispersion.py

Part A  featured markets (h2h / spreads / totals) at open, t60, close: every book against Pinnacle.
Part B  alternate spread / total ladders: cross-book dispersion per rung, 80-95% band.
Part C  player props: two-sided main lines across books; raw ladder dispersion for one-sided alternates.

Pinnacle is NOT in event odds (regions=us), so Parts B and C have no Pinnacle anchor until the
follow-up pull in the report (section 6) is done. Part B prints a Pinnacle-main-line cross-check instead.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cla008_common import SIGMA, build_feat, build_lad, connect, show  # noqa: E402

c = connect()
build_feat(c)
build_lad(c)

# slope of P per point at the main line, 0.3989 / sigma  ([P] sigmas; sensitivity only)
c.execute("CREATE OR REPLACE TABLE sig(sport VARCHAR, market VARCHAR, slope DOUBLE)")
c.executemany("INSERT INTO sig VALUES (?, ?, ?)", [(s, m, 0.3989 / v) for (s, m), v in SIGMA.items()])

# ---------------------------------------------------------------- Part A
c.execute("""CREATE OR REPLACE TABLE vs_pin AS
    SELECT b.sport, b.role, b.market, b.bookmaker, b.event_id, b.mins_to_tip,
           b.ovr AS ovr_book, p.ovr AS ovr_pin, b.quote_age_s AS age_book, p.quote_age_s AS age_pin,
           b.pt_a AS pt_book, p.pt_a AS pt_pin, b.p_a AS p_book, p.p_a AS p_pin,
           CASE WHEN b.market = 'h2h' OR b.pt_a = p.pt_a THEN b.p_a - p.p_a END AS dp_same_line,
           CASE WHEN b.market <> 'h2h' THEN b.pt_a - p.pt_a END AS line_gap,
           -- book's price restated at Pinnacle's number (linear, main-line slope), minus Pinnacle
           CASE WHEN b.market = 'h2h' THEN b.p_a - p.p_a
                WHEN b.market = 'spreads' THEN b.p_a - s.slope * (b.pt_a - p.pt_a) - p.p_a
                WHEN b.market = 'totals'  THEN b.p_a + s.slope * (b.pt_a - p.pt_a) - p.p_a END AS dp_equiv
    FROM fr b
    JOIN fr p ON p.sport = b.sport AND p.event_id = b.event_id AND p.snap_raw = b.snap_raw
             AND p.role = b.role AND p.market = b.market AND p.bookmaker = 'pinnacle'
    LEFT JOIN sig s ON s.sport = b.sport AND s.market = b.market
    WHERE b.bookmaker <> 'pinnacle'""")

show(c, "A1. Overround by book / sport / market at close (Pinnacle listed as its own row)", """
    SELECT sport, market, bookmaker, count(*) AS n, round(avg(ovr) * 100, 2) AS mean_ovr_pct,
           round(median(ovr) * 100, 2) AS med_ovr_pct
    FROM fr WHERE role = 'close'
      AND bookmaker IN ('pinnacle','circasports','betonlineag','lowvig','draftkings','fanduel','betmgm',
                        'williamhill_us','betrivers','fanatics','bovada')
    GROUP BY 1, 2, 3 ORDER BY 1, 2, 5""", max_rows=400)

show(c, "A2. No-vig gap to Pinnacle by sport / role / market / book (pp). dp_equiv restates at Pinnacle's line", """
    SELECT sport, role, market, bookmaker, count(*) AS n, count(DISTINCT event_id) AS events,
           round(avg(dp_equiv) * 100, 3) AS mean_pp,
           round(avg(abs(dp_equiv)) * 100, 3) AS mad_pp,
           round(quantile_cont(abs(dp_equiv), 0.9) * 100, 2) AS p90_abs_pp,
           round(avg(CASE WHEN abs(dp_equiv) >= 0.02 THEN 1.0 ELSE 0 END), 4) AS share_ge_2pp,
           round(avg(CASE WHEN abs(dp_equiv) >= 0.03 THEN 1.0 ELSE 0 END), 4) AS share_ge_3pp,
           round(avg(CASE WHEN line_gap <> 0 THEN 1.0 WHEN line_gap = 0 THEN 0 END), 3) AS share_line_differs,
           round(avg(abs(line_gap)), 3) AS mean_abs_line_gap
    FROM vs_pin
    WHERE bookmaker IN ('circasports','betonlineag','lowvig','draftkings','fanduel','betmgm',
                        'williamhill_us','betrivers','fanatics','bovada')
    GROUP BY 1, 2, 3, 4 ORDER BY 1, 3, 2, 8 DESC""", max_rows=600)

show(c, "A3. Same, fresh quotes only (both quotes <= 120 s old): removes feed-latency artefacts", """
    SELECT sport, role, market, count(*) AS n, round(avg(abs(dp_equiv)) * 100, 3) AS mad_pp,
           round(avg(CASE WHEN abs(dp_equiv) >= 0.03 THEN 1.0 ELSE 0 END), 4) AS share_ge_3pp
    FROM vs_pin WHERE age_book <= 120 AND age_pin <= 120
      AND bookmaker IN ('draftkings','fanduel','betmgm','williamhill_us','betrivers','fanatics','bovada')
    GROUP BY 1, 2, 3 ORDER BY 1, 3, 2""")

show(c, "A4. Signed total-line gap vs Pinnacle (book line minus Pinnacle line): do retail books post higher totals?", """
    SELECT sport, role, bookmaker, count(*) AS n, round(avg(line_gap), 3) AS mean_gap_pts,
           round(avg(CASE WHEN line_gap > 0 THEN 1.0 ELSE 0 END), 3) AS share_higher,
           round(avg(CASE WHEN line_gap < 0 THEN 1.0 ELSE 0 END), 3) AS share_lower
    FROM vs_pin WHERE market = 'totals'
      AND bookmaker IN ('draftkings','fanduel','betmgm','williamhill_us','circasports','betonlineag')
    GROUP BY 1, 2, 3 ORDER BY 1, 2, 5 DESC""", max_rows=300)

show(c, "A5. Near pick'em spreads (|Pinnacle line| <= 1.5): raw line gaps overstate disagreement", """
    SELECT sport, role, count(*) AS n, round(avg(abs(line_gap)), 3) AS mean_abs_line_gap,
           round(avg(abs(dp_equiv)) * 100, 3) AS mad_equiv_pp
    FROM vs_pin WHERE market = 'spreads' AND abs(pt_pin) <= 1.5 GROUP BY 1, 2 ORDER BY 1, 2""")

# ---------------------------------------------------------------- Part B
c.execute("""CREATE OR REPLACE TABLE rung AS
    SELECT sport, kind, event_id, market, key_pt, count(*) AS n_books, avg(p_a) AS cons,
           stddev_samp(p_a) AS sd, max(p_a) - min(p_a) AS rng, avg(ovr) AS ovr
    FROM lad GROUP BY 1, 2, 3, 4, 5 HAVING count(*) >= 2""")

BAND = """CASE WHEN greatest(cons, 1 - cons) < 0.75 THEN 'a <0.75'
               WHEN greatest(cons, 1 - cons) < 0.80 THEN 'b 0.75-0.80'
               WHEN greatest(cons, 1 - cons) < 0.85 THEN 'c 0.80-0.85'
               WHEN greatest(cons, 1 - cons) < 0.90 THEN 'd 0.85-0.90'
               WHEN greatest(cons, 1 - cons) < 0.95 THEN 'e 0.90-0.95'
               ELSE 'f 0.95+' END"""

show(c, "B1. Ladder rung counts and cross-book dispersion by favourite-side band", f"""
    SELECT sport, kind, market, {BAND} AS band, count(*) AS rungs, count(DISTINCT event_id) AS events,
           round(avg(n_books), 2) AS mean_books, round(avg(ovr) * 100, 2) AS mean_ovr_pct,
           round(median(sd) * 100, 3) AS med_sd_pp, round(quantile_cont(rng, 0.9) * 100, 2) AS p90_range_pp,
           round(avg(CASE WHEN rng >= 0.03 THEN 1.0 ELSE 0 END), 4) AS share_range_ge_3pp
    FROM rung GROUP BY 1, 2, 3, 4 ORDER BY 1, 2, 3, 4""", max_rows=400)

show(c, "B2. Which books price the favourite side high or low vs the other books? (leave-one-out, 0.80-0.95)", """
    WITH j AS (
      SELECT l.sport, l.market, l.bookmaker, l.event_id,
             (l.p_a - (r.cons * r.n_books - l.p_a) / (r.n_books - 1))
               * CASE WHEN r.cons >= 0.5 THEN 1 ELSE -1 END AS dev_fav
      FROM lad l JOIN rung r USING (sport, kind, event_id, market, key_pt)
      WHERE greatest(r.cons, 1 - r.cons) >= 0.80 AND greatest(r.cons, 1 - r.cons) < 0.95 AND r.n_books >= 3)
    SELECT sport, market, bookmaker, count(*) AS rungs, count(DISTINCT event_id) AS events,
           round(avg(dev_fav) * 100, 3) AS mean_dev_fav_pp, round(avg(abs(dev_fav)) * 100, 3) AS mad_pp
    FROM j GROUP BY 1, 2, 3 ORDER BY 1, 2, 6""", max_rows=300)

show(c, "B3. Rung coverage by book in the 0.80-0.95 band (how deep each book's ladder goes)", """
    SELECT sport, market, bookmaker, count(*) AS rungs, count(DISTINCT event_id) AS events,
           round(count(*) * 1.0 / count(DISTINCT event_id), 1) AS rungs_per_event,
           round(max(greatest(p_a, 1 - p_a)), 3) AS deepest_fair
    FROM lad WHERE greatest(p_a, 1 - p_a) >= 0.80 AND greatest(p_a, 1 - p_a) < 0.95
    GROUP BY 1, 2, 3 ORDER BY 1, 2, 4 DESC""", max_rows=300)

show(c, "B4. Ladder slope: pp of no-vig probability per point, by band (checks the CLA-006 section 5.3 table)", """
    WITH s AS (
      SELECT a.sport, a.market, greatest(a.p_a, 1 - a.p_a) AS pf,
             abs(a.p_a - b.p_a) / abs(a.key_pt - b.key_pt) AS slope
      FROM lad a JOIN lad b USING (sport, kind, event_id, bookmaker, market)
      WHERE b.key_pt - a.key_pt = 1.0)
    SELECT sport, market, CASE WHEN pf < 0.6 THEN '0.50-0.60' WHEN pf < 0.8 THEN '0.60-0.80'
                               WHEN pf < 0.9 THEN '0.80-0.90' ELSE '0.90+' END AS band,
           count(*) AS n, round(median(slope) * 100, 3) AS med_pp_per_point
    FROM s GROUP BY 1, 2, 3 ORDER BY 1, 2, 3""")

show(c, "B5. Ladder at the Pinnacle closing number vs Pinnacle's own no-vig price (kind = close / close_alts)", """
    SELECT l.sport, l.market, l.bookmaker, count(*) AS n,
           round(avg(l.p_a - p.p_a) * 100, 3) AS mean_pp, round(avg(abs(l.p_a - p.p_a)) * 100, 3) AS mad_pp
    FROM lad l
    JOIN fr p ON p.sport = l.sport AND p.event_id = l.event_id AND p.role = 'close' AND p.bookmaker = 'pinnacle'
             AND p.market = replace(l.market, 'alternate_', '') AND p.pt_a = l.key_pt
    WHERE l.kind IN ('close', 'close_alts')
    GROUP BY 1, 2, 3 ORDER BY 1, 2, 6""", max_rows=300)

# ---------------------------------------------------------------- Part C
c.execute("""CREATE OR REPLACE TABLE prop2 AS
    WITH g AS (
      SELECT sport, kind, event_id, bookmaker, market, player, point,
             max(CASE WHEN outcome = 'Over' THEN imp(price) END) AS q_o,
             max(CASE WHEN outcome = 'Under' THEN imp(price) END) AS q_u, count(*) AS n_out
      FROM eo WHERE player IS NOT NULL AND point IS NOT NULL AND price IS NOT NULL
        AND market NOT LIKE '%alternate%' AND outcome IN ('Over', 'Under') AND snap_ts < tip_ts
      GROUP BY ALL)
    SELECT *, q_o / (q_o + q_u) AS p_over, q_o + q_u - 1 AS ovr
    FROM g WHERE n_out = 2 AND q_o IS NOT NULL AND q_u IS NOT NULL""")

show(c, "C1. Main player props: overround and cross-book dispersion at the same player-line", """
    WITH r AS (
      SELECT sport, kind, market, event_id, player, point, count(*) AS n_books,
             stddev_samp(p_over) AS sd, max(p_over) - min(p_over) AS rng, avg(ovr) AS ovr
      FROM prop2 GROUP BY ALL HAVING count(*) >= 2)
    SELECT sport, kind, market, count(*) AS player_lines, count(DISTINCT event_id) AS events,
           round(avg(n_books), 2) AS mean_books, round(avg(ovr) * 100, 2) AS mean_ovr_pct,
           round(median(sd) * 100, 2) AS med_sd_pp, round(quantile_cont(rng, 0.9) * 100, 2) AS p90_range_pp,
           round(avg(CASE WHEN rng >= 0.04 THEN 1.0 ELSE 0 END), 3) AS share_range_ge_4pp
    FROM r GROUP BY 1, 2, 3 ORDER BY 1, 2, 3""", max_rows=300)

show(c, "C2. Sharper US-region books vs retail on the same player-line (Circa, BetOnline minus retail mean)", """
    WITH r AS (
      SELECT sport, market, event_id, player, point,
             avg(CASE WHEN bookmaker IN ('circasports', 'betonlineag') THEN p_over END) AS p_sharp2,
             avg(CASE WHEN bookmaker IN ('draftkings','fanduel','betmgm','williamhill_us','betrivers','fanatics') THEN p_over END) AS p_retail
      FROM prop2 WHERE kind = 'close' GROUP BY ALL)
    SELECT sport, market, count(*) AS n, count(DISTINCT event_id) AS events,
           round(avg(p_sharp2 - p_retail) * 100, 3) AS mean_pp, round(avg(abs(p_sharp2 - p_retail)) * 100, 3) AS mad_pp
    FROM r WHERE p_sharp2 IS NOT NULL AND p_retail IS NOT NULL GROUP BY 1, 2 ORDER BY 1, 2""")

show(c, "C3. Alternate prop ladders (raw implied, vig in): cross-book range per player-rung, 80-95% raw band", """
    WITH r AS (
      SELECT sport, market, event_id, player, point, outcome, count(*) AS n_books,
             avg(imp(price)) AS q, max(imp(price)) - min(imp(price)) AS rng
      FROM eo WHERE market LIKE '%alternate' AND player IS NOT NULL AND price IS NOT NULL AND kind = 'close'
        AND snap_ts < tip_ts
      GROUP BY ALL HAVING count(*) >= 2)
    SELECT sport, market, outcome, count(*) AS rungs, count(DISTINCT event_id) AS events,
           round(avg(n_books), 2) AS mean_books, round(median(rng) * 100, 2) AS med_range_pp,
           round(avg(CASE WHEN rng >= 0.04 THEN 1.0 ELSE 0 END), 3) AS share_range_ge_4pp
    FROM r WHERE q >= 0.80 AND q < 0.95 GROUP BY 1, 2, 3 ORDER BY 1, 2, 3""", max_rows=300)
