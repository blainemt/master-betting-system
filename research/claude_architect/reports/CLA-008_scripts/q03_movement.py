#!/usr/bin/env python3
"""CLA-008 q03: open -> T-60 -> close movement and sharp/soft lead-lag. UNTESTED DRAFT. Read-only.

Run:  python3 research/claude_architect/reports/CLA-008_scripts/q03_movement.py

Limits that the output must be read with:
  * 'open' is a fixed T-24h (T-96h football) snapshot, not the true opener.
  * Phase 2 has no T-60 role outside football; T-60 exists for all sports only in the Dec 15-26 window.
  * Snapshots are on a 5-minute grid and each book's quote has its own age (see q01 table 8),
    so lead-lag below ~10 minutes is not identified here.
"""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cla008_common import SEED, SIGMA, boot_ratio, build_feat, build_lad, connect, show  # noqa: E402

c = connect()
build_feat(c)
c.execute("CREATE OR REPLACE TABLE sig(sport VARCHAR, market VARCHAR, slope DOUBLE)")
c.executemany("INSERT INTO sig VALUES (?, ?, ?)", [(s, m, 0.3989 / v) for (s, m), v in SIGMA.items()])

# Restate every quote at one reference number per event-market (Pinnacle's closing line, else the median line)
c.execute("""CREATE OR REPLACE TABLE ref AS
    SELECT sport, event_id, market,
           coalesce(max(CASE WHEN bookmaker = 'pinnacle' AND role = 'close' THEN pt_a END), median(pt_a)) AS pt_ref
    FROM fr WHERE market <> 'h2h' GROUP BY 1, 2, 3""")
c.execute("""CREATE OR REPLACE TABLE peq AS
    SELECT f.sport, f.event_id, f.role, f.market, f.bookmaker, f.pt_a, f.quote_age_s, f.mins_to_tip,
           CASE WHEN f.market = 'h2h' OR f.pt_a = r.pt_ref THEN f.p_a
                WHEN f.market = 'spreads' THEN f.p_a + s.slope * (r.pt_ref - f.pt_a)
                WHEN f.market = 'totals'  THEN f.p_a - s.slope * (r.pt_ref - f.pt_a) END AS pe
    FROM fr f
    LEFT JOIN ref r ON r.sport = f.sport AND r.event_id = f.event_id AND r.market = f.market
    LEFT JOIN sig s ON s.sport = f.sport AND s.market = f.market""")
c.execute("""CREATE OR REPLACE TABLE wide AS
    SELECT sport, event_id, market, bookmaker,
           max(CASE WHEN role = 'open' THEN pe END) AS pe_open,
           max(CASE WHEN role = 't60' THEN pe END) AS pe_t60,
           max(CASE WHEN role = 'close' THEN pe END) AS pe_close,
           max(CASE WHEN role = 'open' THEN pt_a END) AS pt_open,
           max(CASE WHEN role = 't60' THEN pt_a END) AS pt_t60,
           max(CASE WHEN role = 'close' THEN pt_a END) AS pt_close
    FROM peq GROUP BY 1, 2, 3, 4""")

show(c, "M1. Pinnacle move sizes (pp of no-vig probability at the closing number; points for the line)", """
    SELECT sport, market, count(*) AS events,
           round(avg(abs(pe_close - pe_open)) * 100, 2) AS mad_open_close_pp,
           round(quantile_cont(abs(pe_close - pe_open), 0.9) * 100, 2) AS p90_open_close_pp,
           round(avg(CASE WHEN abs(pe_close - pe_open) >= 0.02 THEN 1.0 ELSE 0 END), 3) AS share_ge_2pp,
           round(avg(CASE WHEN abs(pe_close - pe_open) >= 0.05 THEN 1.0 ELSE 0 END), 3) AS share_ge_5pp,
           round(avg(abs(pe_t60 - pe_open)) * 100, 2) AS mad_open_t60_pp,
           round(avg(abs(pe_close - pe_t60)) * 100, 2) AS mad_t60_close_pp,
           round(avg(abs(pt_close - pt_open)), 3) AS mean_abs_line_move_pts,
           round(avg(CASE WHEN abs(pt_close - pt_open) >= 1.0 THEN 1.0 ELSE 0 END), 3) AS share_line_move_ge_1pt
    FROM wide WHERE bookmaker = 'pinnacle' AND pe_open IS NOT NULL AND pe_close IS NOT NULL
    GROUP BY 1, 2 ORDER BY 1, 2""")

show(c, "M2. Share of the open->close Pinnacle move that is done by T-60 (events with |move| >= 2 pp)", """
    SELECT sport, market, count(*) AS events,
           round(median((pe_t60 - pe_open) / (pe_close - pe_open)), 3) AS med_share_done_by_t60,
           round(corr(pe_t60 - pe_open, pe_close - pe_t60), 3) AS corr_early_late
    FROM wide WHERE bookmaker = 'pinnacle' AND pe_t60 IS NOT NULL AND abs(pe_close - pe_open) >= 0.02
    GROUP BY 1, 2 ORDER BY 1, 2""")

# ---- M3: who closes the gap? beta_soft = share of the (Pinnacle - book) gap at time s that the BOOK closes by e;
#          beta_pin  = share that PINNACLE gives back. Pinnacle leads if beta_soft >> beta_pin.
df = c.sql("""
    SELECT b.sport, b.market, b.bookmaker, b.event_id,
           b.pe_open AS b_open, b.pe_t60 AS b_t60, b.pe_close AS b_close,
           p.pe_open AS p_open, p.pe_t60 AS p_t60, p.pe_close AS p_close
    FROM wide b JOIN wide p ON p.sport = b.sport AND p.event_id = b.event_id AND p.market = b.market
                           AND p.bookmaker = 'pinnacle'
    WHERE b.bookmaker IN ('draftkings','fanduel','betmgm','williamhill_us','betrivers','fanatics','bovada',
                          'circasports','betonlineag','lowvig')""").df()

print("\n## M3. Gap-closure regressions through the origin, event-clustered bootstrap (B=2000)")
print("sport market book window n_events beta_soft [95% CI] beta_pin [95% CI] placebo_beta_soft")
rng = np.random.default_rng(SEED)
for (sport, market, book), g in df.groupby(["sport", "market", "bookmaker"]):
    for s, e in (("open", "close"), ("open", "t60"), ("t60", "close")):
        d = g.dropna(subset=[f"b_{s}", f"b_{e}", f"p_{s}", f"p_{e}"])
        if len(d) < 100:
            continue
        gap = (d[f"p_{s}"] - d[f"b_{s}"]).to_numpy()
        y_soft = (d[f"b_{e}"] - d[f"b_{s}"]).to_numpy()
        y_pin = (d[f"p_{e}"] - d[f"p_{s}"]).to_numpy()
        bs = boot_ratio(gap * y_soft, gap * gap, d["event_id"].to_numpy())
        bp = boot_ratio(-gap * y_pin, gap * gap, d["event_id"].to_numpy())
        perm = rng.permutation(gap)  # placebo: gaps reassigned to random events
        pl = float((perm * y_soft).sum() / (perm * perm).sum())
        print(f"{sport} {market} {book} {s}->{e} n={bs[3]} "
              f"beta_soft={bs[0]:+.3f} [{bs[1]:+.3f},{bs[2]:+.3f}] "
              f"beta_pin={bp[0]:+.3f} [{bp[1]:+.3f},{bp[2]:+.3f}] placebo={pl:+.3f}")

# ---- M4: denser path from every pregame snapshot an event happens to appear in (free by-product of the bulk calls)
show(c, "M4. Pinnacle h2h absolute move per hour by time-to-tip bucket (all pregame snapshots)", """
    WITH s AS (
      SELECT sport, event_id, snap_ts, mins_to_tip, p_a,
             lag(p_a) OVER w AS p_prev, lag(snap_ts) OVER w AS ts_prev
      FROM feat WHERE bookmaker = 'pinnacle' AND market = 'h2h'
      WINDOW w AS (PARTITION BY sport, event_id ORDER BY snap_ts))
    SELECT sport, CASE WHEN mins_to_tip > 720 THEN 'a >12h' WHEN mins_to_tip > 180 THEN 'b 3-12h'
                       WHEN mins_to_tip > 60 THEN 'c 1-3h' ELSE 'd <1h' END AS bucket,
           count(*) AS intervals, count(DISTINCT event_id) AS events,
           round(sum(abs(p_a - p_prev)) * 100 / (sum(date_diff('second', ts_prev, snap_ts)) / 3600.0), 3) AS abs_pp_per_hour,
           round(avg(CASE WHEN abs(p_a - p_prev) >= 0.02 THEN 1.0 ELSE 0 END), 4) AS share_interval_jump_ge_2pp
    FROM s WHERE p_prev IS NOT NULL GROUP BY 1, 2 ORDER BY 1, 2""")

show(c, "M4b. Snapshots per event available for path analysis (pregame, Pinnacle h2h present)", """
    WITH n AS (SELECT sport, event_id, count(DISTINCT snap_raw) AS k FROM feat
               WHERE bookmaker = 'pinnacle' AND market = 'h2h' GROUP BY 1, 2)
    SELECT sport, count(*) AS events, round(avg(k), 2) AS mean_snaps, median(k) AS med_snaps,
           round(avg(CASE WHEN k >= 5 THEN 1.0 ELSE 0 END), 3) AS share_ge_5 FROM n GROUP BY 1 ORDER BY 1""")

# ---- M5: alternate-rung movement open -> close (Dec 15-26 window only; US books, no Pinnacle)
build_lad(c)
show(c, "M5. Alt-rung no-vig move, open ladder -> close ladder, same book and rung, by favourite band", """
    WITH j AS (
      SELECT o.sport, o.market, o.bookmaker, o.event_id, greatest(k.p_a, 1 - k.p_a) AS pf, k.p_a - o.p_a AS d,
             date_diff('second', o.snap_ts, o.tip_ts) / 3600.0 AS open_lead_h
      FROM lad o JOIN lad k USING (sport, event_id, bookmaker, market, key_pt)
      WHERE o.kind = 'open' AND k.kind = 'close')
    SELECT sport, market, CASE WHEN pf < 0.8 THEN 'a <0.80' WHEN pf < 0.9 THEN 'b 0.80-0.90' ELSE 'c 0.90+' END AS band,
           count(*) AS rungs, count(DISTINCT event_id) AS events, round(avg(open_lead_h), 1) AS mean_open_lead_h,
           round(avg(abs(d)) * 100, 2) AS mad_pp, round(quantile_cont(abs(d), 0.9) * 100, 2) AS p90_pp,
           round(avg(CASE WHEN abs(d) >= 0.027 THEN 1.0 ELSE 0 END), 3) AS share_ge_fee_hurdle
    FROM j GROUP BY 1, 2, 3 ORDER BY 1, 2, 3""")
print("\nfee hurdle 2.7 pp = fee 0.9c + half-spread 0.75c + 1c margin at an 85c rung (CLA-006 section 5.3).")
