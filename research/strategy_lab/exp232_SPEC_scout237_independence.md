# Exp 232 SPEC (exploratory, hash-locked before running; written 7:58 AM PT Dec 9 2026) — scout #237 leg-independence back-OOS

PAPER ONLY. Read-only. No new formal prereg (exploratory spec per cycle step 6).

Hypothesis (scout-2026-12-09-237): >=80% near-tip Kalshi legs are about independent (same-game cross-line corr +0.002; NBA +0.006, NHL +0.060, CBB -0.039; cross-game same-day +0.0001; daily shocks within 2 se) on Dec 3-8 forward-tracker legs. So product-of-mids prices >=80% parlays correctly; scout proposes +0.06 NHL same-game adjustment.

Why it matters: Blaine's tickets are 20-60 leg parlays of >=80% legs. Positive same-game or slate-level dependence makes the parlay hit rate deviate from the leg product (fat tails: more all-hit and more blow-up nights).

Holdout (independent of scout window, chronologically EARLIER, so back-OOS not forward): research/strategy_lab/exp229_data/neartip_snapshots.json (Exp 229 extraction from data/snapshots.db kalshi_ladder_snapshot, latest snapshot per ticker with lead 0-6h, Oct 21-Dec 1 2026, NBA/NHL/NFL; no CBB) with outcomes from exp229_data/event_results.jsonl (Kalshi public GET, status finalized, result yes/no).

Legs: for each ticker, side = YES or NO whose mid ((bid+ask)/2 of that side) is in [0.80, 0.99); requires bid and ask present, 0 < lead_h <= 6, finalized yes/no result. y = 1 if result == side. Residual r = y - mid. vx = mean mid*(1-mid) over legs. Game = event_id. Date = start_utc converted to America/Los_Angeles date.

Metrics (mirror scout237_leg_cofailure.py):
- M1 same-game pairs whose ticker prefix (ticker minus last '-' token) differs: approx corr = mean(rx*ry)/vx; all leagues, nba, nhl, nfl. 95% CI by game-cluster bootstrap (1,000 reps, seed 232). Also joint hit vs product of mids (pp) (M4).
- V-237a strict: additionally drop pairs whose third ticker token (player/team token) matches (same player across stat series).
- V-237b: M1 restricted to legs with side spread <= 6c.
- M2 cross-game same-day pairs: approx corr on all legs (exact, via per-day sums: sum over pairs = ((sum r)^2 - sum r^2)/2 minus same-game pairs), 95% CI by date-cluster bootstrap.
- M3 daily shocks: per date with n >= 50, z = (hit - mean mid)/sqrt(mean mid(1-mid)/n); report max |z|, days with |z|>3, sum z^2 vs chi-square df = n_days (p-value).

Decision rules (from scout's own stated test, fixed now):
- Independence REPLICATES iff M1 all-league |corr| < 0.03, M2 corr <= +0.01, and no day |z| > 3.
- Independence KILLED iff M2 corr > +0.01 with date-cluster CI lower > 0, or any day |z| > 3.
- NHL +0.06 same-game adjustment SUPPORTED iff NHL M1 corr >= +0.03 with game-cluster CI lower > 0 over >= 150 games; else NOT SUPPORTED.
- NBA: same rule as NHL (descriptive for sign). NFL: descriptive only (not in scout). CBB: not testable (no CBB in holdout).
Caveats fixed in advance: mid not ask; one snapshot per ticker; ladder rungs of the same player-stat share a prefix and are excluded, but same player across different stat series is included in M1 (hence V-237a).

m: 18 cells (M1 x4, V-237a x4, V-237b x4, M4 x4, M2 1, M3 1). m 3,843 -> 3,861.
Script: exp232_scout237_independence.py. Outputs exp232_scout237_independence_results.json / .md.
