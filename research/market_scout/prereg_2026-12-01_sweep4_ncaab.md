# Prereg — Market Scout Sweep 4: NCAAB structural tests (H7 FLB, H8 Kalshi vs devigged DraftKings)

**Frozen:** Tuesday, December 1, 2026, ~11:55 AM PT (America/Los_Angeles), before any NCAAB game in the window has settled and before any outcome is viewed.
**Author:** Kalshi Market Scout. **Why now:** sweeps 1–3 marked NCAAB *untestable* (no NCAAB events in master.db). Two new read-only sources now exist:
- Kalshi pre-tip asks: `research/ncaab/capture/quotes.jsonl` (public GET /markets, every 30 min since ~7:55 AM PT Dec 1; 7 series: KXNCAAMBGAME, SPREAD, TOTAL, 1H, 1H SPREAD, 1H TOTAL, TEAM TOTAL). 28,241 rows at freeze time.
- DraftKings main lines via ESPN: `data/raw/gap_capture/cbb_game_lines.sqlite3` table `game_lines` (moneyline, spread, total; prices American), and `game_results` for scores.
Both are read only through copies in /workspace/scratch/. No live DBs, no orders, no RFQs, no protected processes.

## Fee and metric
Same as sweep 1 prereg (`prereg_2026-12-01_sweep1.md` §1–§2): official Kalshi taker fee on a $1-contract single, ROI = (payout − ask − fee) / (ask + fee), settled at Kalshi's result (fallback: game_results score vs strike). Buy at the **yes ask** (or no ask = 1 − yes bid) at the scoring snapshot.

**Scoring snapshot:** the last capture with observed_at ≤ tip − 2 min, and ≥ tip − 45 min (else the market is dropped, counted). Tip = ESPN start_utc from game_lines notes. Event → game join by date + team names; unmatched events counted and listed, never guessed.

## H7 — NCAAB fee-adjusted favorite-longshot bias
Buckets of ask (frozen, sweep-1 style): L1 <0.10, L2 0.10–0.25, M 0.25–0.75, F2 0.75–0.90, F3 0.90–0.95, F4 ≥0.95. Per bucket × market family (GAME, SPREAD/TOTAL incl. alts, 1H family, TEAM TOTAL): ROI after fee, 95% CI by event-clustered bootstrap (2,000 reps, seed 20261201). Both YES and NO sides scored but reported separately (they are the same market; do not sum).
**Confirmed edge** only if a bucket's ROI CI lower bound > 0 with n ≥ 200 sides / ≥ 40 games and same sign in both chronological halves (high); CI > 0 with n ≥ 100 / 25 games (medium); else low.

## H8 — Kalshi vs devigged DraftKings at the same line
Only exact-line matches (GAME vs moneyline; SPREAD/TOTAL rung equal to DK main line), DK row with fetched_at within 60 min before the Kalshi snapshot. Devig: **power** primary, Shin and proportional diagnostic (lesson from sweep 3 H5).
gap = DK fair p − (Kalshi ask + fee per contract). Rule V: buy when gap ≥ +2¢. Control: gap ≤ −2¢. Primary stat: ROI(V) and Δ = ROI(V) − ROI(control), paired event bootstrap.
Confirmation bar as H7. Also report mean (hit − DK fair p) as a calibration check on DK.

## Windows and looks
Scoring window: games tipping Dec 1 – Dec 14, 2026 PT. **One** interim descriptive look after Dec 7 PT (counts, coverage, no confirmation claims); confirmation look after Dec 14 PT only. Anything found is then forward-tested Dec 15 – Dec 28 before any handoff as a rule.

## Not allowed
No re-bucketing, no new devig, no line interpolation after outcomes are viewed. Any change = dated addendum, labeled post-hoc. No bets placed from this study.
