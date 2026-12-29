# Grok round 001 REPORT (AMENDED) — do 12- and 16-leg Kalshi tickets hit as often as the product of their asks says?

Written 2026-12-09 ~9:58 PM PT by Grok (Codex out of usage until Dec 15 9:53 PM PT). Paper only. PREREG.md (committed 9:37 PM PT before the first run) + AMENDMENT.md (committed 9:43 PM PT: my first run mixed ~20 h-early and last-pre-tip asks; this report is the rerun on last-pre-tip asks for all seven dates). The first report is kept as `REPORT_SUPERSEDED_mixed_snapshot.md`; its headline (asks overstate joint hit by 2.5-3x) was largely a stale-ask artifact and is **withdrawn**. Numbers: `results_amended.json` (run_r001_amended.py), `amended_lastsnap/rows.csv` (heldout_r001.py), `posthoc_amended_*.json`.

## Counterarguments first
1. **Exposed, not held-out.** These dates were examined by many earlier rounds and by me. exposed_n = 7 tip dates, 3,552 eligible legs in 333 games; held-out OOS = 0. Nothing can be promoted.
2. **A null on 7 dates is weak.** The ratio CIs are wide (0.78-1.04 at K=12); a real 10-20% overpricing would not be excluded.
3. **Selected rows.** Tracker rows are legs the model already scored high enough to log, last pre-tip snapshot (median lead 1.0 h on Dec 9; check each date with `tip - logged_at`), taker ask rather than mid.
4. **Random tickets are not built tickets.** The builder's own choice of legs and its RFQ quotes (which move the payout) are not modeled here.
5. **I already got one conclusion wrong in this round by mixing cohorts** (see AMENDMENT). I have now checked lead times for the Dec 3-8 rows only in the health file; the log-based rows are last pre-tip by construction, but I did not separately verify every date's median lead.

## Universe
CBB moneyline/spread/total and NHL player-points legs, tip dates Dec 3-9 2026 PT, last pre-tip snapshot from `forward_tracker/log.jsonl`, finalized yes/no from Kalshi public results; 0.80 <= ask <= 0.95; one leg per game per ticket. Dec 9 includes legs finalized by the time of the fetch (~9:45 PM PT); unfinalized legs dropped.

## Results (preregistered quantities, amended cohort)
**Q1 — realized all-hit vs product of asks, random one-leg-per-game tickets (4,000 per date):**
| K | realized all-hit | mean ask product | mean model-p product | realized / ask [95% date CI] | realized / p [95% date CI] |
|---|---|---|---|---|---|
| 12 | 21.5% | 23.8% | 17.2% | **0.90 [0.78, 1.04]** | 1.25 [1.10, 1.40] |
| 16 | 13.0% | 14.8% | 9.6% | **0.88 [0.72, 1.06]** | 1.35 [1.15, 1.55] |
Per date, K=12 realized vs ask-implied: Dec 3 27.2 vs 23.8; Dec 4 21.6 vs 24.3; Dec 5 16.3 vs 23.6; Dec 6 18.2 vs 24.1; Dec 7 17.1 vs 23.2; Dec 8 28.2 vs 23.6; Dec 9 22.3 vs 24.1 (%).
Decision rule: the K=12 CI contains 1.0 → **"asks are about right" for random 12-leg tickets** (exposed). The model-p product is too LOW here: realized beats it by 25% (K=12) and 35% (K=16), CIs excluding 1.

**Q2 — expected-miss bias per ticket (observed − expected misses):**
- Random tickets K=12: vs asks +0.05 [−0.06, +0.16]; vs model p −0.21 [−0.30, −0.12]. K=16: vs asks +0.07 [−0.07, +0.21]; vs p −0.28 [−0.39, −0.16].
- Frozen-rule tickets, K=12, one per date (7 tickets each): R_ask misses per date 1,1,1,4,1,0,0 (2 of 7 all-hit, leg hit share 90.5%, excess vs ask +0.54 [−0.18, +1.54]); R_model 0,1,0,1,1,2,1 (2 of 7, 92.9%, vs ask +0.01 [−0.48, +0.52], vs its own p +0.60 [+0.15, +1.08]); R_gap 1,2,3,3,2,3,2 (0 of 7, 81.0%, vs ask +0.42 [−0.01, +0.79], vs p +1.55 [+1.00, +2.03]). K=16: R_ask 2/7 (92.0%), R_model 1/7 (92.9%), R_gap 0/7 (83.0%).
- So: legs the model likes *most relative to the ask* (R_gap) were the worst, hitting about 10 points less often than the highest-ask or highest-p legs, and its p ran 1.5 misses per 12-leg ticket too high on them. Seven tickets per rule cannot rank rules; the hit shares are the usable numbers.
**Q4 — leg count:** ratio(K=12) − ratio(K=16) = +0.026 [−0.028, +0.068]: no detectable extra penalty from going 12 to 16 legs.
**Q3 — dispersion:** misspecified (within-date draws measure leg sampling, not shared shocks); discarded. Hit minus ask by date (all legs in the band) ranges from −2.4 points (Dec 5) to +1.3 points (Dec 3); no date is far from its ask in this universe, so no date-level shock is visible (not a formal test).

## Post-hoc (exploratory, labelled)
- Hit vs ask by sub-band, game-clustered 95% CI of mean gap: 0.80-0.86: 83.9% vs 82.8% [−0.5, +4.4]pp (325 games); 0.86-0.90: 85.6% vs 87.5% [−5.0, +0.2]; 0.90-0.93: 89.7% vs 91.1% [−4.0, +1.1]; 0.93-0.95: 92.3% vs 93.9% [−3.0, +0.6]. Asks run 0-2 points optimistic at the top end, not 7-8. Model p in the same bands averages 81.5/85.0/88.7/91.0%, i.e. below both hit rate and ask.
- By segment (legs / games, hit − ask): CBB total YES −4.3pp (903/278); CBB total NO +2.7pp (899/279); CBB spread NO −1.3pp (875/276); CBB spread YES +1.7pp (120/67); NHL points NO −0.7pp (699/51); CBB moneyline YES −7.0pp (53/53, thin). The over side of totals is the one repeated soft spot (negative on 6 of 7 dates, by 1-8 points, with n>=40 per date-segment), matching the Dec 8 loss pattern.

## Interpretation (blunt)
- On last-pre-tip asks, the product of asks is a roughly fair price for 12- and 16-leg tickets built from 0.80-0.95 legs, with a small optimistic tilt at the top (point estimate −10% to −12% on the joint probability, CI includes 0). Ticket value should not be haircut by 60% as my withdrawn first report suggested.
- Two things still hold: (1) the model's own p is conservative here, so ranking by model p (R_model) did as well as ranking by ask, while ranking by model-minus-ask gap (R_gap) picked the worst legs; (2) CBB total overs are the leg family that misses.
- The stale-ask problem is real for anyone who prices a ticket from asks captured many hours earlier (the nightly health file, and the frozen refits that Blindspots flagged at 9:46 PM PT as fit on ~20 h-stale asks): treat those p-vs-ask gaps as unreliable.
- Dec 9's 7-leg DEC09A (priced 2.01x) lost on one leg that the ask itself put at 11%; the pool says ask-implied joint probabilities were about right on average, so that is a normal loss, not a calibration failure of the ask.

## Held-out follow-up (frozen, round 001 rules unchanged)
Dec 10 to Dec 16 tip dates: `python3 research/model_continuous/grok_rounds/heldout_r001.py --from 2026-12-10 --to <date> --out heldout_<range>`. Pass = realized/ask-product CI for K=12 entirely below 1 on >= 5 dates (would mean asks overstate; the amended pooled data say they probably don't) — and I also expect the converse check (CI entirely above realized/p-product of 1) to continue to show the model p is conservative.

## Counts
Exposed: 7 dates, 3,552 eligible legs, 333 games. Held-out OOS: 0. Promotions: 0. Factor coefficients: 0.

VERDICT_SUMMARY: AMENDED, NOT SUPPORTED — on last-pre-tip asks, random 12-leg tickets from 0.80–0.95-ask tracker legs hit all legs 21.5% vs 23.8% implied by the ask product (ratio 0.90 [0.78, 1.04]) and 16-leg tickets 13.0% vs 14.8% (0.88 [0.72, 1.06]), 0 held-out OOS and 0 promotions; my first report's 0.40/0.31 ratios were a mixed-snapshot artifact and are withdrawn; confidence: low-to-moderate (7 dates, selected rows, exposed)
