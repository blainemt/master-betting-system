# Exp 217 — leg_grades counting (IDEA-287), market-confirmed filter (IDEA-285) + MR vetoes, one-rung cap, totals NO vs YES (IDEA-283), forward freezes (Strategy Lab; paper only; exploratory)
Written 10:10 PM PT Dec 8 2026. Hash-locked before any outcome is joined by the Exp 217 scripts. No formal prereg; no live change; promotion = report a pass to Grok Bot and Model Researcher.

## Data
- LG = latest row_type leg_grades row per ticker in data/real_kalshi_combos.jsonl (Results & Grading, commit 194518c45). Unique leg = (market_ticker, side) with outcome hit/miss (void/unfinalized excluded).
  ask = first non-null side_ask in file order across that leg's instances (matches the Ideas 4,134 count; 482 unique legs carry differing asks across tickets, reported).
  p = first non-null p_cal, else first non-null model_p. Leg date from the ticker (26MMMdd). Game = ticker segment 2 (date + teams), shared across that game's series.
  Known caveat (Results & Grading): Cb 3GY223V46's Kalshi leg list differs from its placed file; kept, flagged.
- TR = forward tracker (research/forward_tracker/log.jsonl), src live, last pre-tip snapshot per (ticker, side), graded from forward_tracker/results.jsonl (Dec 3-7).
  CBB Dec 8 grades from research/market_scout/sweep17_settlements.jsonl (Kalshi Market Scout's public-GET cache, read-only) are reported SEPARATELY, never pooled into OOS.
  p = cal_p, else model_p. Game = tracker game_id. Book width: tight = spread (ask - bid) <= .03, wide > .03.
- e = y - ask - 0.07*ask*(1-ask). CIs: game-clustered bootstrap B 2000 seed 20261208, 95%. Every result prints date_min, date_max, n_days, n_games, n legs; n_days < 14 = TOO SHORT.

## A. IDEA-287 counting
Print instances (all / graded / graded with side_ask), unique legs (graded / with ask anywhere / with ask on first instance), games and dates, and reconcile against 6,778 / 4,141 (log) and 8,897 / 6,822 / 4,134 (Ideas). Everything below uses unique legs.

## B. IDEA-285 market-confirmed filter (retrospective, post hoc on an exposed sample)
Population: p >= .80 and .80 <= ask < .95. d = p - ask. Arms: BELOW (d < 0) and ABOVE (d >= .03); 0 <= d < .03 excluded from the contrast.
Within-band contrast: bands .80-.85, .85-.90, .90-.95; band contrast = mean e(BELOW) - mean e(ABOVE); pooled = sum over bands with both arms non-empty of w_b * band contrast, w_b = band legs / total. Bootstrap the pooled statistic.
Confound check: report mean ask per arm within each band and the unconditional e by band (favourite-longshot shape).
Run on LG (all dates; Dec 8 shown separately and also excluded), TR Dec 3-7, TR CBB Dec 8 (scout cache).
Pass (for the forward ledger, not met retrospectively unless all hold): pooled contrast >= +3pp, CI lower > 0, >= 400 legs per arm, >= 10 dates.
MR post-hoc vetoes (Dec 8 discovery), tested OOS on dates other than Dec 8:
- V1 (anchored p below ask by > .02): the book-line anchor exists only for Dec 8 CBB legs (MR csv), so V1 is NOT testable OOS. Proxy V1p = p < ask - .02 (calibrated p, not anchored), labelled proxy.
- V2 = model_p - ask > .05.
Each veto on (a) TR CBB spread+total Dec 3-7, ask .70-.95, cal_p >= .75 and (b) LG excluding Dec 8 legs with ask and the needed p: removed n, removed hit vs kept hit, misses dropped / total, hits dropped / total, removed e with CI. One-sided p = share of bootstrap means >= 0. Holm across the B family (IDEA-285 LG, IDEA-285 TR, V1p TR, V1p LG, V2 TR, V2 LG; for IDEA-285 the one-sided p is share of bootstrap contrasts <= 0).
Eval gate: grade.py on rules R285 (drop when cal_p - ask >= .03), V1p (drop when cal_p < ask - .02), V2 (drop when model_p - ask > .05).

## C2. One rung per game-side cap
Group = (game, market family, side). Keep only the safest rung = highest p, tie -> highest ask. Leg level on TR CBB totals Dec 3-7 (cal_p >= .75, ask .70-.95) and on all TR CBB game markets; LG Dec 8 CBB separately. Report kept vs all hit and e, misses/hits removed.
Ticket level on LG: for each graded ticket, apply the cap inside the ticket (drop non-safest rungs of the same group); count tickets whose remaining legs all hit (would have won) vs actual wins, and how many misses the cap removed. Dec 8 tickets reported separately.

## C3. IDEA-283 totals NO vs YES
TR CBB total legs, cal_p >= .80, one rung per game-side = the rung with the lowest cal_p still >= .80 (deepest at floor), tie -> lower ask. e fee-adjusted. Contrast NO - YES, game-clustered. Splits: tight vs wide book. Windows reported separately: Dec 3-7 (the requested ex-Dec-8 check), Dec 8 (scout cache), and forward Dec 9+ (ledger).
Pass (forward): NO - YES >= +3pp, CI lower > 0, >= 300 legs per side, >= 10 dates, >= 80 games, NO e >= 0.
V-283a NBA and NHL team/game totals: the tracker logs no NBA/NHL total markets; LG game-total series for NBA/NHL are reported if present, else NOT TESTABLE.
Overlap: Kalshi Market Scout H20 (sweep 17) already covers NCAAB game-line legs at ask >= .90 and alt-total overs >= .75 with forward H20c Dec 9-22. Their numbers are cited as theirs; this exp does not re-score H20.
Slate-effect check: MR reports Dec 8 ran -5.7 pts vs book totals; the Dec 3-7 split is the ex-Dec-8 check.

## C1 + forward ledgers (from Dec 9; one look each when triggers met)
exp217_forward_ledger.py freezes and scores, on TR legs dated >= 2026-12-09 and LG legs dated >= 2026-12-09:
- F1-F4 exactly as Exp 214 (CBB, cal_p >= .75, ask .70-.95). Trigger: >= 10 dates and >= 300 removed legs per filter. Pass: removed e <= -3pp, CI upper < 0, Holm (over 4) < .05, kept hit above keep-all.
- IDEA-285 as above (TR arm and LG arm), trigger >= 10 dates and >= 400 legs per arm.
- IDEA-283 as above, trigger >= 10 dates, >= 300 legs per side, >= 80 games.
Appends one state row per run; writes exp217_LOOK_<test>.json once.

## D. V-281b and the IDEA-281 Dec 8 look
- exp217_freeze_late.py: separate freeze file for FW1-FW3 and FX1-FX3 (placed after the 4:58 PM frozen Dec 8 list), never overwriting the Dec 8 list. gap8 = model p - side ask >= .08 where model p = model_p, else p when p_source == 'model'; legs with market-fallback or in-game p have no gap8 value. Kalshi public GET status recorded; tickets already settled at freeze are labelled POST-SETTLEMENT (not prospective).
- IDEA-281 look: first run exp211_freeze_gap8.py --grade (expected to find no missed_legs_final_regrade rows); if so, grade from LG per exp211_ADDENDUM_1_leggrades.md (outcome source change disclosed, hashed before the look).

## E. Low priority
- Scout #215 blocked (quotes_nba.pkl offloaded). Scout #222 / #224 overlap notes only. Early-season CBB margin variance: separate spec exp217_cbb_variance_SPEC.md, scored Dec 9+.
