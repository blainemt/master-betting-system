# PREREG — joint-probability model for same-game / cross-game leg combos vs fill price + fees (PAPER / RESEARCH ONLY)
Frozen 2026-12-01 ~20:15 PT by Model Researcher, before any model fit, any outcome-based number, or any look at Nov 21-27 outcomes.
Ask: Blaine (Dec 1 7:33 PM PT, relayed by Grok Bot): "find how to win large parlays". Strategy Lab owns research/strategy_lab/LARGE_PARLAY_EDGE.md
(combo price vs ask product, quote spreads, 93-99c legs, NCAAB, tiny-price fees). That file did not exist when this was frozen. This study does NOT redo those;
it scores a JOINT-PROBABILITY MODEL only. No bets, no RFQs, no production change. Paper only. Not touching R_prod, FITTED_MARKUP, Bet Placer, sizing.

## Question
Is there ANY leg set whose model joint probability q exceeds the real fill price plus fees, out of sample, with a CI that excludes the no-edge value?
Base case (declared now): low confidence an edge exists. Prior evidence: same-game all-hit ~ product of asks (Exp 71, Blindspots), copula rho ~0.015 no log-loss gain,
stored model_joint worse than ask product (Exp 85), top-edge legs overconfident (Exp 80). This is a falsification attempt with an honest power statement.

## Data (frozen copies, sha256 prefixes in the results file)
- U1 legs universe: research/mass_search/data/k_legs.parquet, copied to /workspace/scratch/large_parlay_joint/k_legs_frozen.parquet. 67,704 rows, days 2026-11-06..11-29 (20 days),
  fields ask, model_p, y, game, direction, blowout_high, proj_min, injury. Props only (More/Less) used for synthetic combos; SPREAD/TOTAL rows (YES/NO) excluded from U1
  because the correlation sign is undefined. One side per ticker (the stored side).
- U2 real tickets: /workspace/scratch/large_parlay_joint/sweep2_legs_frozen.json (Market Scout sweep 2: 264 real combo tickers, each leg's official result and last 1-min candle ask within
  30 min before the first fill) joined to data/real_kalshi_combos.jsonl order rows by market_ticker for fill price = sum(cost)/sum(contracts), fees = sum(fees)/sum(contracts).
  Ticket date = PT date of first fill. Tickets with a scalar/unsettled leg or a leg with no candle ask are dropped and counted.
- Splits (both universes, by date PT): TRAIN = before 2026-11-21. TEST = 2026-11-21..2026-11-27. BARRED = 2026-11-28 and 11-29: never in fit, never in selection, never in a verdict;
  reported once, separately, labelled exposed-descriptive. Nov 30 / Dec 1 outcomes are not used.
- Model-p neutralization: any leg with model_p <= 0.001 or >= 0.999 (NBA Out-zeroed pmf artifact, SL2_EXP90) uses base p = ask for the model-p arm; count printed.
- Sealed NCAAB shadow cohort and Nov 28-29 paper-trial leg_grades are not opened.

## Base leg probabilities
- B0: p = ask (raw). Primary baseline. (Two-sided devig impossible: only traded-side ask is stored.)
- B1: logit recalibration, logit(p) = a + b*logit(ask), fit by logistic regression on TRAIN legs, separate (a,b) per league (U1) / pooled (U2).
- B2 (U1 only): neutralized model_p.

## Dependence models (all closed-form by Gauss-Hermite, 48 nodes; no MC)
Latent Z_i = s_i*sqrt(r_x)*F_day + s_i*sqrt(r_g - r_x)*G_game + sqrt(1-r_g)*e_i; leg i hits iff Z_i > c_i, c_i = Phi^-1(1 - p_i). s_i = +1 for More/YES(over-type), -1 for Less/NO (under-type)
so a pace/blowout factor makes overs and unders move oppositely. U2 has no direction metadata: s_i = +1 for all legs (unsigned; noted).
- D0: independence (r_x = r_g = 0).
- D1: r_g per league (U1) / pooled (U2), r_x pooled, fit by pairwise log-likelihood of leg-pair outcomes on TRAIN (same-game pairs -> r_g, cross-game same-day pairs -> r_x), grid 0..0.6 step 0.005, r_g >= r_x >= 0.
  Pairs: all distinct-player same-game pairs, cross-game pairs sampled <= 300k (seed 20261201).
- D2 (U1 only): D1 but r_g split by game-level blowout_high flag (True/False; games with None excluded from the split and use the league value). The pregame blowout proxy.
  Pace and injury have no clean pregame feature in k_legs beyond this flag and the injury string, so pace is NOT separately tested; injury is reported descriptively only
  (hit - ask by injury status, game-clustered CI), not as a dependence term, because the injury string is confounded with the Out-zero artifact.

## Combo universe (U1, synthetic paper combos, deterministic, seed 20261201)
Per day, from legs with 0.55 <= ask <= 0.90 and a distinct (player, stat family) per combo, one rung per player-stat:
- SG-k, k = 2,3,4: all legs from one game. XG-k, k = 2,5,10: legs from k distinct games the same day (if the day has fewer than k games, type skipped that day).
- CL-k, k = 8,16: clustered stacks, 4 legs from each of k/4 games (like the real stacks).
- 300 combos per (day, type). Large parlay = k >= 5 (XG-5, XG-10, CL-8, CL-16).
Combos overlap in legs/games, so effective n is far below the combo count; CIs are DAY-clustered bootstrap (B=2000, seed 20261201) and TOO SHORT is declared whenever n_days < 14 (TEST has 7).

## Fill price + fees for the edge flag
fill_hat = prod(ask) * M(bucket), bucket by leg count {<=5, 6-10, 11-20, 21+}, M = median of fill/prod(ask) over TRAIN real tickets in U2 (printed with n per bucket). Fee = 7% of cost
(COMBO_FEE in engine/parlay_rules.py, cross-checked against train fees/cost). Break-even rule: flag a combo iff q_model > fill_hat * 1.07. Counterfactuals shown, never used as the verdict:
fair-fill (M=1, fee 0) and M=1 with fee.

## Metrics
1. Joint scoring on TEST (U1): Brier and log loss of the combo all-hit indicator for each (B,D) arm vs the ask product (B0,D0); difference with day-clustered CI. Also calibration ratio sum(y)/sum(q).
   By type and by large (k>=5) vs small.
2. Flagged-set: n flagged, expected hits sum(q_model), observed hits, realized paper ROI per $ staked at fill_hat*1.07 per combo, day-clustered CI; n_hits < 20 -> labelled UNDERPOWERED.
3. U2 real tickets (TEST and TRAIN-descriptive): ticket-level expected wins under D0/D1 and fill-implied vs actual wins; legset-level (ticket x game, size>=2) all-hit Brier D0 vs D1, game-clustered CI;
   counts: settled tickets, same-game vs cross-game-only tickets, tickets with >=5 legs, >=40 legs, 750x+ (fill <= 1/750).
4. Leg-level favorite-longshot (FLB) descriptive: hit - ask by ask bin on U1 (ask <.2, .2-.5, .5-.8, .8-.9) and U2 (.5-.8, .8-.9, .9-.95, .95-.99), TRAIN and TEST, game-clustered CI.
5. Power: number of independent tickets needed to detect a +10% ROI at 1.5x, 100x, 750x, 1000x payouts (analytic, no data).

## Decision rule
Promote nothing. A "finding" is reported only if (a) a model arm beats the ask product on TEST joint log loss with a day-clustered CI excluding 0, or (b) a flagged set has realized ROI CI excluding 0 on TEST with >= 20 hits.
Otherwise the result is "no edge detected / underpowered". Nov 28-29 never change the verdict. No tuning after TEST is opened; one TEST look only (script refuses a second look via a stamp file).
Confidence statements: high / moderate / low / unknown. Counterargument stated up front: with ~7 TEST days and 4 real wins in the whole real history, the test cannot reject a modest edge; absence of CI-excluding-0 is not evidence of no edge.

## Addendum 1 (frozen 2026-12-01 ~20:35 PT; before any model fit or outcome-based statistic was computed)
Only prices/fill ratios and column inventories had been looked at (U2 train fill/ask-product medians, k_legs columns). Refinements, none touch TEST or BARRED outcomes:
- U2 signs (supersedes "unsigned"): s_i = -1 for side 'no' on prop/TOTAL/TEAMTOTAL/1H-total series (under-type), +1 otherwise (yes legs and all GAME/SPREAD legs).
- Pair-fit exclusions (U2): drop pairs in the same series AND same event where the series is GAME/SPREAD/TOTAL/TEAMTOTAL/1H-type, or where the entity (ticker part 3 with trailing digits removed) is equal
  (nested rungs of one player/team market). U1: drop same-player pairs.
- B1 and the correlation fits use TRAIN legs inside the combo ask band (0.55 <= ask <= 0.90 for U1; U2 uses all asks 0.5-0.99 present in tickets).
- Fee for the flag = 0.07 * fill_hat (cost), per engine COMBO_FEE; M(bucket) from U2 TRAIN tickets whose legs all have candle asks and that have order rows (n per bucket printed; buckets with n < 10 borrow the next lower bucket's M).
- Stages: `fit` (TRAIN only) writes params.json and prints them; `test` runs ONCE (stamp file) and writes results.json including a separate barred section.
