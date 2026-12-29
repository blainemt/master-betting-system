> SUPERSEDED. This is the original round 001 report, which mixed ~20 h-early asks (Dec 3-8) with last-pre-tip asks (Dec 9). See REPORT.md and AMENDMENT.md. Kept unedited otherwise.

# Grok round 001 REPORT — joint-hit calibration of 12/16-leg high-ask Kalshi tickets

Written 2026-12-09 ~9:42 PM PT by Grok (Codex out of usage until Dec 15 9:53 PM PT). Paper only. PREREG: `PREREG.md` (commit made before `run_r001.py` ran). Numbers are from `results.json` (run_r001.py, seed 20261209, 4,000 random tickets per date per K, 5,000 date-bootstrap draws) and `posthoc_results.json` / `posthoc_askbands.json` (post-hoc, labelled). Nothing promoted, nothing changed live.

## Counterarguments first (all stand)
1. **Exposed, not held-out.** Every outcome here was already seen by earlier rounds or by me (Dec 9 CBB legs were scored by MR-46/MR-47 tonight). exposed_n = 7 dates / 1,934 eligible legs / 326 games; held-out OOS = 0.
2. **Seven dates.** Date-bootstrap on 7 clusters is crude. Dec 5 alone is ~121 of ~326 eligible games.
3. **Selected rows, last pre-tip snapshot, buy-side ask.** The tracker keeps legs where the model p was already >= ~.70, the snapshot is median ~0.8 h before tip, and `ask` is the price you pay, not a mid. Some of the shortfall below is the spread, not a mis-priced probability.
4. **A random 12-leg ticket from the pool is not what the builder builds.** The builder also picks its own legs and gets quotes that differ from the leg asks.
5. **My preregistered Q3 dispersion metric is misspecified** (within-date variance across random draws measures sampling of legs, not common shocks). Its 1.29 [1.09, 1.50] must NOT be read as evidence of co-movement; I replaced it with a clearly post-hoc date-level z test below.

## Universe
CBB moneyline / spread / total and NHL player-points legs, tip dates Dec 3 to Dec 9 2026 (Dec 3-8 from the nightly health rows; Dec 9 finalized legs only, 773 of 811, with 37 unfinalized SJ@LA / Hawaii-Hilo legs and 1 scalar dropped). Eligible: 0.80 <= ask <= 0.95. One leg per game per ticket.

## Results (preregistered)
**Q1 — realized all-hit versus the product of asks, random one-leg-per-game tickets:**
| K | realized all-hit | mean product of asks | mean product of model p | realized / ask-product [95% date CI] | realized / p-product [95% date CI] |
|---|---|---|---|---|---|
| 12 | 9.3% | 23.0% | 11.7% | **0.40 [0.18, 0.67]** | 0.79 [0.41, 1.14] |
| 16 | 4.3% | 14.2% | 5.9% | **0.31 [0.09, 0.58]** | 0.74 [0.26, 1.16] |
Per-date realized vs ask-implied (K=12): Dec 3 17.5% vs 19.2%; Dec 4 2.9% vs 25.6%; Dec 5 6.1% vs 22.9%; Dec 6 2.2% vs 23.8%; Dec 7 6.3% vs 19.6%; Dec 8 6.1% vs 25.8%; Dec 9 23.8% vs 24.4%.
Preregistered decision rule: CI entirely below 1 for K=12, so **"asks overstate the joint hit probability" (exposed, low-to-moderate confidence)**. The model p product is closer (CI includes 1) because the model p is lower than the ask in this band.

**Q2 — expected-miss bias per ticket (observed minus expected misses), mean over dates [CI]:**
- Random tickets K=12: vs asks +0.82 [+0.40, +1.21]; vs model p +0.35 [+0.02, +0.68]. K=16: vs asks +1.13 [+0.57, +1.65]; vs p +0.50 [+0.06, +0.94].
- Frozen rule tickets K=12 (one per date): R_ask misses minus ask-expected +0.52 [-0.31, +1.35] (3 of 7 tickets hit all 12 legs; misses per day 2,1,0,2,3,0,0; leg hit share 90.5%); R_model +0.84 [+0.06, +1.60] vs ask and +1.21 [+0.48, +1.94] vs its own p (1 of 7 all-hit, hit share 85.7%); R_gap (6 dates) +0.41 [-0.44, +1.29] vs ask, +1.25 [+0.33, +2.18] vs p (0 of 6 all-hit, hit share 81.9%).
- K=16 is the same picture: R_ask 2 of 7 all-hit (90.2% hit share), R_model 0 of 7 (84.8%), R_gap 0 of 6 (82.3%).
So the legs the model likes most relative to the ask (R_gap) and the legs with highest model p (R_model) did worse than the legs with the highest ask (R_ask) on these dates, and the model is overconfident on its own top picks (+1.2 misses per 12 legs vs its p). Seven tickets per rule cannot rank rules; the leg hit shares are the usable numbers and the CIs on them are wide.
**Q4 — leg count:** ratio at K=12 minus ratio at K=16 = +0.095 [+0.072, +0.123] (date bootstrap on the same dates): adding 4 legs cost a further ~10 points of ratio, i.e. each extra leg loses more than its ask implies.
**Q3 — dispersion:** reported but misspecified (see counterargument 5); no conclusion drawn.

## Post-hoc (labelled exploratory, not preregistered)
- Leg-level in the 0.80–0.95 band, game-averaged hit minus ask by tip date (n games): Dec 3 -0.6pp (36), Dec 4 -11.3 (22), Dec 5 -8.5 (121), Dec 6 -13.4 (38), Dec 7 -5.5 (16), Dec 8 -9.1 (52), Dec 9 -0.1 (41). Standardized z by date: -0.11, -1.71, -2.92, -2.62, -0.66, -2.12, -0.02; mean z^2 = 3.3 where about 1 is expected if games were independent, so misses cluster by date (a shared-shock pattern like Dec 8's NCAAB overs), consistent with the 0.31–0.40 ratios above. Seven dates only.
- By ask sub-band (hit vs ask, game-clustered 95% CI of mean gap): 0.80–0.86: 78.8% vs 82.7% [-7.9, +0.6]pp (257 games); 0.86–0.90: 84.3% vs 87.4% [-7.7, +0.1]pp (243); 0.90–0.93: 83.7% vs 91.0% [-13.1, -4.0]pp (213); 0.93–0.95: 86.3% vs 94.0% [-11.7, -4.5]pp (251). The shortfall is largest at the highest asks. Model p there averages 86.2% and 87.9%, much closer to the hit rate.
- By segment (hit minus ask): CBB total YES -10.5pp (409 legs, 203 games), CBB spread YES -9.5pp (81), CBB spread NO -4.7pp (597, 252 games), NHL points NO -3.6pp (534, 50 games), CBB total NO -0.5pp (249). Dec 9 was the good day: spread NO +2.0pp, total NO +4.2pp, total YES -6.0pp.

## Interpretation (blunt)
- The Kalshi asks on legs priced 0.80–0.95 have, in this selected 7-date sample, hit about 5–8 points less often than priced at the top end, and legs on the same date fail together. A 12-leg ticket priced at the product of asks (about 23%) behaved like about 9%. That matches why 34–77-leg tickets lost on Dec 8 and a 7-leg ticket paying 2.0x lost on Dec 9. The model p is the more cautious number in this band; it is not an edge, since it also sat above the realized rate on R_model/R_gap tickets.
- It does NOT show that big tickets can't win: it shows the ask-product overprices them here by a factor of ~2.5 (12 legs) to ~3.3 (16 legs). Legs that fail should be treated as selection failures: the repeated failing legs are CBB totals YES (Dec 5, Dec 8), CBB spread NO at 0.93+ (the MARQ50 miss), and NHL points NO on busy slates.
- Hypothesis for the held-out test (frozen now, see PREREG): ticket value should be computed from the ask product times about 0.4, not at face value; target-multiple choices (10x–50x) should be sized against that haircut.

## Held-out follow-up (frozen)
Starting with Dec 10 tip dates and ending Dec 16 (tracker rows logged pre-tip, rules unchanged): rerun `run_r001.py` logic on those dates. Pass condition for "ask-product overstates joint hit" holding out of sample: date-bootstrap CI of realized/ask-product for K=12 entirely below 1.0 on >= 5 held-out dates. `../heldout_r001.py` automates the extraction, Kalshi results fetch and scoring for a date range.

## Counts
Exposed: 7 dates, 1,934 eligible legs. Held-out OOS: 0. Models/policies promoted: 0. Factor coefficients fitted: 0. Real Kalshi comparisons newly scored: 773 Dec 9 legs (leg-level in ../../grok_dec09_scoring/) + the ticket-level pool above.

VERDICT_SUMMARY: SUPPORTED-EXPOSED — 12-leg random tickets from 0.80–0.95-ask tracker legs hit all legs 9.3% vs 23.0% implied by the ask product (ratio 0.40 [0.18, 0.67] over 7 dates) and 16-leg tickets 4.3% vs 14.2% (0.31 [0.09, 0.58]), 0 held-out OOS and 0 promotions; confidence: low-to-moderate (7 dates, selected tracker rows, exposed)
