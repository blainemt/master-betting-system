# Exp 229 results (ran as Exp 228; renumbered after a number collision): scout #238 spread width, independent pre-period slice (written 6:20 AM PT Dec 9 2026; paper only)
Spec exp229_SPEC_scout238_backoos.md (was exp228_*) (sha256 d378ff80...52e6, locked 6:05 AM before extraction). Data: data/snapshots.db kalshi_ladder_snapshot (read-only), NBA/NHL/NFL props + NBA/NFL/NHL spreads/totals, games starting Oct 21 - Dec 2 PT (start_utc < Dec 3 00:00Z; no overlap with the scout's Dec 4-9 settle days). Last snapshot 0-3h before start, side mid >= .75. Results: Kalshi public GET by event (2,805 events, 0 errors); 1,175 scalar (DNP) settlements excluded. n 62,743 legs, 503 games, 33 dates. Game- and date-cluster bootstrap B 2000.

| cell | n | games | hit-mid pp [game CI] | truth pos | e at ask after fee pp [game CI] |
|---|---|---|---|---|---|
| WIDE >=3c | 25,155 | 502 | +0.44 [-0.02, +0.91] | 0.58 | -2.88 [-3.36, -2.37] |
| TIGHT 1-2c | 37,588 | 503 | -0.26 [-0.81, +0.32] | 0.32 | -1.66 [-2.24, -1.12] |
| spread >=5c | 10,521 | 452 | +0.15 [-0.56, +0.88] | 0.52 | -4.68 [-5.43, -3.95] |
| mid .75-.85 wide | 8,257 | 478 | +0.64 [-0.31, +1.55] | 0.60 | -3.66 [-4.57, -2.76] |
| mid .85-.93 wide | 9,158 | 486 | +0.91 [+0.29, +1.53] | 0.66 | -2.44 [-3.06, -1.79] |
| NBA wide | 18,098 | 234 | +0.82 [+0.25, +1.37] | 0.64 | -2.81 |
| NHL wide | 5,256 | 214 | -1.08 [-2.17, +0.01] | 0.26 | -3.80 |
| NFL wide | 1,801 | 54 | +1.12 [-0.42, +2.66] | 0.84 | -0.89 [-2.55, +0.67] |
| WIDE halves | 13,053 / 12,102 | | +0.20 / +0.71 | | -3.50 / -2.21 |

VERDICT (pre-stated rule): INCONCLUSIVE. WIDE +0.44 is above the +0.3 kill line but below the +0.8 replicate line, CI touches 0, truth sits 0.58 of the way from bid to ask (scout 0.85). Scout's big cells shrink: >=5c +4.2 -> +0.15, mid .75-.85 wide +3.5 -> +0.64. NHL wide goes the other way (-1.08). No bet: every cell loses at the ask after fees, and wide books lose MORE at the ask (-2.88) than tight (-1.66). m cells 22.
