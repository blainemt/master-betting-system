# Deepest corners: structure, not leg picks (Ideas Bot run 56, Dec 2 2026 ~10:50 PM PT)

Paper only. No RFQs, no bets, no daemon/DB/order-endpoint access. Pre-check scripts and outputs: `research/ideas/run56_precheck/` (build_quotes.py, nested_pairs.py, maker_family.py, ladder_maker_tax.py, pair_pack_sim.py and their JSON). Every number below was read or computed from a file named next to it. IDEA-56 labels: anything under 14 days is TOO SHORT. Nov 28-29 outcomes were not used to fit or choose anything (quotes from Nov 29 are used as quotes only, they are not outcomes).

## Lead with the counterargument

There is still no proven after-fee +EV way to win large Kalshi parlays. Dec 2 forced batch: 0 for 18, stake $18.9531 (combos ledger, STATE run 55). Exp 145 says that result was the expected one (P(all 18 lose) 0.73-0.82) and that the legs were not the problem (78 observed misses vs 85.7 expected at ask). So the problem is structure, and the structure numbers below are worse than most of our ticket EV printouts admit.

**The single biggest structural fact (computed tonight): the combo maker, not the legs, takes most of the money at big payouts.**
- 36 real fills with `filled_pct_of_posted` and `posted_mult` in `data/real_kalshi_combos.jsonl` (Nov 29-Dec 2): log(fill/posted) = 0.768 - 0.220 x log(posted). Fill share falls from about 0.91 at 50x posted to 0.47 at 1000x and 0.33 at 5000x.
- On 190 RFQs in `research/bankroll_scaling/safe_leg_requote_log.jsonl` with leg lists, posted multiple and a best quote (the file now has 381 rows, not 182): log(best/posted) on log(posted) and n_legs: slope on log posted -0.260 (source-clustered 95% CI -0.383 to -0.146), per-leg coefficient +0.0018 (CI -0.0052 to +0.0085), R2 0.52. With the payout held fixed, leg count adds nothing. The maker prices the payout, not the legs. (Exp 114 found the same thing for IDEA-151: only log_posted cleared the bar.)
- Exp 145's "1000x" rungs are POSTED multiples. At the fill curve, a REAL 1000x needs about 2,631x posted (fill share 0.38). Exp 94 after-fee fill share at 1000-2500x posted: holdout median 0.216, train 0.352 (`exp94_rfq_quotes_results.json`).
- Combined with the Exp 145 pass arm (model p >= .80, ask .70-.85: hit .799 / ask .809 = 0.9877 per leg, no leg fee inside a combo), per-$1 expected return by REAL rung, before the combo fee: 50x 0.70, 100x 0.55, 250x 0.39, 500x 0.31, 750x 0.27, 1000x 0.24. The daily six-rung $1 ladder returns about $2.46 of every $6 on these inputs (`run56_precheck/ladder_maker_tax.json`). If `filled_pct_of_posted` is before the combo fee (likely; Exp 94 after-fee medians run about 0.93-0.94 of before-fee), take roughly another 6-7% off.
- What this means for structure: changing which legs you pick (floor, no floor, long shots) moves only the leg factor (Exp 145: posted-1000x fee-free retained 0.82-0.91 without the floor, 0.56-0.81 with it). The maker factor (0.38-0.47) is the same whichever legs you choose. So an edge has to come from (1) dependence the maker does not charge for, (2) paying the maker at low multiples (short tickets, rolled), or (3) being the maker. Everything else only cuts cost.

**Conflict flag (Blaine's 10:01 PM order: every leg calibrated model p >= .80, plus $1 tickets at 50x, 100x, 250x, 500x, 750x and 1000x every day):** ideas 184, 186 and 190 say the 250x+ rungs, as single tickets, pay the steepest maker tax we have measured. They are included as tests, not as reasons to break the rule.

## Which ideas could produce edge vs which only cut cost

- Could produce edge (plausible, unproven): 185 (same-player pairs the maker does not charge for), 188 (stale quotes after leg moves), 193 (live combos), 197 (being the maker).
- Cost reduction only: 184, 186, 187, 189, 190, 191, 192, 195, 196.
- Long shots or no data yet: 194, 198.

## The 15, ranked by how testable they are on data we already have (1 = testable today)

### 1. IDEA-2026-12-02-184: Full-ticket honest EV per real rung = fill share(posted) x product(hit/ask) x combo fee, printed for Blaine's daily ladder
- Mechanism: the maker's fill share depends almost entirely on the posted multiple (computed above). Every ticket EV we print today leaves out the maker factor (Exp 145: "the combo price cannot be priced offline"), so EV prints overstate big rungs by 2-4x.
- Test: fit fill share on log posted with leave-one-session-out (36 fills plus Exp 94's 119 RFQ rounds), with an after-fee version. For each real rung (50-1000x) and each construction (floor, no floor, NHL NO, pair-packed per 185), print posted needed, legs, fill share, fee-free product(hit/ask) from the Exp 143/145 cells, P(win), and EV per $1.
- Data: HAVE. `data/real_kalshi_combos.jsonl` (36 rows with both fields), `exp94_rfq_quotes_results.json`, `exp145_idea181/183_results.json`.
- Pre-check (done): the fit and the rung table above. Real 1000x: posted 2,631, 37.1 legs at ask .809, fill 0.380, leg factor 0.632, EV 0.240 before fee, P(win) 0.00024.
- Success metric: a frozen per-rung EV table with leave-one-session-out error under 0.10 on log fill share, attached to every receipt (extends IDEA-171).
- Risk: 36 fills over 4 nights (TOO SHORT for a stable curve); session effects are large (residual x0.60 for Nov 29 noon NBA, x1.26 for Nov 29 1 AM NFL).
- Counterargument: it is bookkeeping, not edge. It cannot make money; it can only stop us from thinking the 1000x rung is anywhere near fair.
- Confidence: HIGH that the maker factor at real 1000x is below 0.5; MODERATE on 0.38 itself.
- Dedupe: C1.7 (fills shrink with posted), Exp 94 (fill share by band, required joint lift), Exp 114/IDEA-151 (only log posted matters), IDEA-171 (offset EV on receipts). New: putting it in real-payout units, combining it with the Exp 145 leg factor, and the daily-ladder dollar figure.

### 2. IDEA-2026-12-02-185: Pair-pack long tickets: exactly two same-direction legs per player from different stat families (NN or YY), never YN
- Mechanism: Exp 132 (`exp132_samegame_corr_results.json`, ask .50-.94, Nov 6-27, 125 games): NBA same-player pairs, joint hit / product of asks: NN 1.060 (37,400 pairs), YY 1.053 (24,200), YN 0.887. That is ABOVE the ask product, so the pair beats the posted price. The maker does not charge for it: on 190 RFQs, same-player pairs per leg adds +0.198 to log fill share (source-clustered CI -0.506 to +1.599, i.e. no measurable charge), after controlling for log posted. Same-team sets with different players show no lift (B2: m=2 1.003, m=4 0.998, m=6 0.912), so pairs should stack across players roughly independently.
- Pre-check (done, `pair_pack_sim.py`, k_legs NBA, Nov 6-27, 17 days, day bootstrap, exposed in-sample): 18-leg NO tickets at ask .75-.94, 9 same-player pairs: realized all-hit / ask product 1.018 [0.768, 1.290] vs 0.669 [0.401, 0.975] for 18 legs on 18 different players. At ask .80-.94: 1.015 [0.723, 1.369] vs 0.452 [0.251, 0.694]. 10-leg NO: 0.978 vs 0.789. 10-leg YES: 0.953 vs 0.886. The gap points the right way in all four, but the CIs overlap and the one-per-player arm looks too low (it is noisy and includes same-game co-misses).
- Test: Strategy Lab reruns it properly: game-clustered bootstrap, ask-matched arms, Exp 145 late-window holdout (Nov 17-27, 11 days, TOO SHORT label), families x side x band, pairs per ticket 3-15. Then forward-freeze from Dec 3 on paper legs (needs 14 nights). Put it on the real-rung table from idea 184.
- Data: HAVE for the backtest (`research/mass_search/data/k_legs.parquet`); forward needs graded leg snapshots after Nov 29 (none with model_p yet, per the MR reliability README).
- Success metric: pair-packed all-hit / ask product >= 1.10 with a game-clustered 95% lower bound > 1.0 on the late window, and a pair-minus-single gap > 0 on 14 forward nights. Break-even at posted <50x needs the ratio above about 1/0.93-1/0.977 (Exp 94 after-fee fill share <50x: train 0.93, holdout 0.977).
- Risk: exposed sample (Exp 132 already used Nov 6-27); pairs from the same game may co-fail on blowouts (Exp 132 blowflag NN 1.005); the maker may start pricing it once we lean on it; same-player pairs limit the pool to players with two listed families in the band.
- Counterargument: the realized ratio for pair-packed tickets is about 1.0, not 1.1. It may only remove the per-leg shortfall rather than add edge, and at 250x+ the maker factor (0.38-0.56) still swamps it. On its own it probably makes 10-20x tickets near fair, not 1000x tickets profitable.
- Confidence: MODERATE (55%) that pair-packing beats one-leg-per-player tickets out of sample; LOW (20%) that it clears the maker tax above 50x.
- Dedupe: IDEA-023 (testing: correlation density, same-player same-direction pairs). Exp 132 verified the pair lifts. IDEA-140 (lost: YN interval legs). IDEA-133 (lost: same-game, different players). New: (a) tonight's maker-side check (the maker does not charge for pairs), (b) a ticket-level pre-check with the effect in ask-product units, (c) the rule "exactly 2 per player, across many players", tied to the real-rung EV.

### 3. IDEA-2026-12-02-186: Same-night rolled chain: buy the big multiple as 2-3 short tickets across start windows instead of one long ticket
- Mechanism: the maker's fill share is about 0.93-0.98 after fee below 50x posted (Exp 94 <50x) and 0.22-0.35 at 1000-2500x. Three stages of about 10x real, each about 0.95, keep about 0.86 of the payout; one real 1000x ticket keeps about 0.38 (idea 184). The leg factor and P(win) are the same either way (same legs, all must hit). The combo fee is charged three times, but at P around 0.1 per stage the fee is 0.07 x 0.9, about 6.3% of stake per stage, versus about 7% once at long-shot P. That roughly cancels; check it exactly.
- Test: from Dec 1-2 pool snapshots (pool.json tips) and schedules, count nights with 2-3 windows at least 2.5 h apart (early CBB/NBA 4 PM PT, NBA 7 PM PT, West late games). Price chain vs single with the idea 184 curve and Exp 145 cells. Include a stake-roll mechanics note: stage 2 can only be bought after stage 1 settles, and settlement lag is measured from `settled_time` in the combos ledger.
- Data: HAVE (pool snapshots, combos `settled_time`, tips in requote legs, Exp 94).
- Success metric: chain EV / single EV >= 1.5 at real 250x+ on at least 50% of the last 14 nights' slates, with settlement lag under the window gap on 90% of nights.
- Risk: settlement lag (Kalshi combos settle after the last leg finalizes; lag unknown per series); fewer legs per stage means each stage depends on one window's slate; partial fills at stage 2.
- Counterargument: IDEA-026 (staged rolling) was scored lost earlier, and Exp 7's staged/long median was 0.92 (STATE run 41). The extra fee and the lag may eat the gain. It also conflicts with the "one $1 ticket per rung per day" order: a chained 1000x is one $1 entry that rolls.
- Confidence: MODERATE (60%) the maker-tax saving is real and above 1.5x at 1000x; LOW on how often it is feasible on one night.
- Dedupe: IDEA-026 (lost), IDEA-141 (sent: roll across nights), IDEA-008 (front-load). New: same-night windows (no overnight roll), sized with tonight's fill curve in real-payout units.

### 4. IDEA-2026-12-02-187 (Grok Bot bet 1, reframed): The maker does not price leg families, so "legs the maker underprices" = legs whose fee-free hit/ask is >= 1. Rank combo legs on that, not on r with the single-leg fee
- Mechanism: per-family maker coefficients on 190 RFQs are unstable (for example REB x1.07, AST x0.83, NBA total x0.76 per leg; 157 of 190 RFQs come from Nov 29 alone), and once posted is controlled the per-leg term is about 0. So the maker charges the same for every leg family, and any family with hit >= ask is underpriced by the maker in effect. Inside a combo there is no per-leg fee, but the Exp 143 cost table and the Exp 145 ILP use r with the leg fee included (`retained` vs `retained_no_leg_fee`: posted 1000x no floor 0.68-0.74 vs 0.82-0.91).
- Test: rebuild the Exp 143 cost-per-log-multiplier table on fee-free hit/ask and rerun the ILP, so the table ranks legs for combos rather than singles. MR adds fee-free hit/ask to the reliability table by family x side x band.
- Data: HAVE (k_legs, Exp 143/145 scripts; reliability results.csv has hit-minus-ask per cell).
- Pre-check (MR reliability results.csv, >= .80 served, Nov 6-27): hit-minus-ask NBA points YES +0.69 pts, 3PM YES +0.30, rebounds NO +0.21, NHL points NO +0.48; all CIs span 0. PRA NO -9.58 hit-minus-p and 3PM NO -4.41 vs ask are the clear "maker overcharges us" families (avoid).
- Success metric: the fee-free ILP picks a different leg mix in at least 3 of 7 Dec 2 pools, with a fee-free leg factor at least 0.03 higher at posted 250x+.
- Risk: the ranking is still leg selection on an exposed sample; 345 Exp 143 cells, 2 with CIs above 0, both negative forward.
- Counterargument: if every family is within about 1 pt of the ask, reranking moves the leg factor a few percent while the maker factor is 0.38-0.47. It cuts cost; it is not an edge.
- Confidence: HIGH that the fee-free metric is the right one for combo legs; LOW that any family is truly above 1.
- Dedupe: IDEA-012 (maker-implied legs), 020 (whitelist), 151 (lost), 152 (h(ask)), 178 (cost per log-mult). New: dropping the single-leg fee from the combo cost table; the maker-blindness evidence.

### 5. IDEA-2026-12-02-188 (Grok Bot bet 2): Combo quotes lag leg moves, so re-RFQ the same legs when the posted multiple has just jumped
- Mechanism: if the maker's quote is sticky (tick-quantized or slow), then when leg asks move against us the posted multiple falls but the quote does not, and our fill share rises.
- Pre-check (done, requote log): 33 RFQ pairs with identical leg sets requoted within 0-12.9 min (median 4.0). Later vs earlier best quote: 10 better, 12 equal, 11 worse, median ratio 1.000. In 14 of those pairs the posted multiple moved (x0.976 to x1.150 within 1.1-6.8 min). The quote stayed exactly flat in 6 of 14, and moved the same way as posted in 5 of the other 8. Max/min dispersion on identical legs: median 1.10, 11 of 33 pairs at >= 1.10.
- Test: with the per-leg asks at each RFQ time (IDEA-155 fields), regress log(quote ratio) on log(posted ratio) across identical-leg requotes. Elasticity well below 1 means sticky. Then simulate the rule "requote only after posted fell by 5%+".
- Data: PARTIAL. n=14 offline; more needs live quote-only RFQs, which Strategy Lab cannot send (IDEA-154 parked for the same reason).
- Success metric: elasticity of quote to posted < 0.5 with CI below 1 over 50+ identical-leg requotes, and a simulated rule gain > 5% in fill share.
- Risk: leg moves are information (injury news). A sticky quote after a real move means we are buying the leg the market just found out about.
- Counterargument: 6 of 14 flat quotes is what tick quantization plus noise looks like; 10/12/11 better/equal/worse says requoting is a coin flip, not a lag.
- Confidence: LOW (25%).
- Dedupe: IDEA-002/130 (quote shopping, best-of-N, inconclusive), 154 (news latency, parked), 054 (tick). New: identical-leg pairs where posted moved, used as a direct test of quote stickiness.

### 6. IDEA-2026-12-02-189: Quote-quality gate: skip any quote below 0.75x the fill curve for its posted multiple, and re-RFQ later
- Mechanism: at the same posted multiple, fill share differs across sessions by about 2x (session mean residuals x0.60 to x1.26 on the 36 fills; Dec 2 forced 18 fills x1.02). If session quality persists for minutes to hours, waiting beats taking a bad session.
- Test: residuals vs session, hour, sport mix, n_quotes (96 rows) and slate size on 190 RFQs plus 36 fills; simulate "accept only if residual > -0.29 (x0.75)".
- Data: HAVE (quotes); the counterfactual later quote is only observed when we re-RFQ'd.
- Success metric: the gate raises mean fill share by >= 10% while skipping <= 30% of tickets on leave-one-session-out.
- Risk: 8 sessions; Exp 114 found hours_to_first and n_legs null.
- Counterargument: IDEA-130 (best-of-N) leaned dead at 70%. A gate is only worth anything if bad sessions are predictable.
- Confidence: LOW-MODERATE.
- Dedupe: 130, 135 (hour/weekday, parked), 151, 164. New: the gate is relative to the posted-based curve, not to raw PCT.

### 7. IDEA-2026-12-02-190: Kill-list: covering tickets (the same core with a split leg on YES in one ticket and NO in another, or many tickets covering outcomes) lose to the core ticket under this maker curve
- Mechanism: splitting a core of posted Mc on a leg at price p creates tickets at Mc/p and Mc/(1-p). Each pays a lower fill share (slope -0.22: at p=0.5 each is 2^-0.22 = 0.86 of the core's share), and the covered outcome returns exactly the core payout. So covering costs about 14% at p=.5 and more at extreme p, plus two fees.
- Test: arithmetic on the idea 184 curve, checked on nested-pair quotes (below).
- Data: HAVE.
- Success metric: confirm that cover/core < 1 for all p in .1-.9 using the fitted curve and its CI; close the "cover many outcomes" family.
- Risk: none (a kill test).
- Counterargument: a cover can make sense only if one maker misprices one side, which would show up as a fill share above 1. On 190 RFQs PCT > 1 occurred 17 times, and Exp 120 found after-fee PCT >= 1 in 2/65.
- Confidence: HIGH that covering is negative.
- Dedupe: IDEA-139 (split ticket, lost), 021 (killer-leg hedge), 140 (interval legs). New: the general cover arithmetic under a concave maker.

### 8. IDEA-2026-12-02-191: Filler legs are taxed: an added leg costs about 12% of its price-implied payout gain at quote (answer to IDEA-001's question with existing pairs)
- Pre-check (done, `nested_pairs.py`): 90 RFQ pairs where set B = set A plus one leg. Quote ratio / posted ratio: median 0.879. Added leg posted price median 0.760. Only 11 of 90 pairs had the quote rise more than the leg's price, 2 of 90 by more than 10%. The top cases are tick jumps (yes price 0.0013 to 0.0008, 769x to 1250x). The fill curve alone predicts about 0.94 for a 1.32x posted step.
- Test: Strategy Lab confirms on Exp 31 pairs and these 90 pairs, split by added-leg ask band (.90+ vs others), and scores IDEA-001.
- Data: HAVE (requote log; all 90 pairs come from Nov 29 sessions).
- Success metric: IDEA-001 scored: added-leg quote gain >= leg price in >= 30% of pairs (bar) or not.
- Risk: one night (Nov 29); ticker-only matching (side not checked for string-only legs).
- Counterargument: it matches what Exp 114 already implies; mostly a confirmation.
- Confidence: MODERATE.
- Dedupe: IDEA-001 (testing), 030/054 (tick). This is the test of IDEA-001, not a new hypothesis.

### 9. IDEA-2026-12-02-192: Tick-boundary targeting at quotes below 0.2c: aim the posted multiple so the maker's quote rounds in our favour
- Mechanism: at quotes near 0.001, one tick (0.0001) is 8-10% of the payout. The nested-pair outliers (x1.43, x1.19) are tick jumps.
- Test: on the 190 RFQs, look at the quote yes price vs posted near tick boundaries: is there a posted range where quotes cluster one tick higher?
- Data: HAVE (quotes); identification is weak.
- Success metric: a posted-to-tick rule that raises median fill share by >= 5% on held-out sessions.
- Risk/counterargument: IDEA-054: tick ratios confirmed but a flat one-tick credit was not supported. Probably noise.
- Confidence: LOW (15%). Cost only.
- Dedupe: IDEA-030 (lost), 054 (inconclusive). New: framing it as a posted target rather than a leg drop.

### 10. IDEA-2026-12-02-193: Live in-game combos may be the one place the maker is slow: both live fills sat far above the fill curve
- Mechanism: live leg prices move fast; a maker quoting combos on moving legs may lag more than pregame.
- Pre-check: the two live fills in the combos ledger (Nov 29 live500x, posted 759.7, fill 1.012; live40plus, posted 2461, fill 0.581) have residuals x2.03 and x1.50 against the curve. n=2.
- Test: combos ledger `in_game` rows plus requote `nov29_live*` RFQs (12 rows): fill residual live vs pregame, and leg outcome vs ask at fill (IDEA-045's clock-aware model is needed for live p).
- Data: THIN (2 fills, about 12 RFQs, one night).
- Success metric: live residual > +0.3 log with CI > 0 on 10+ live fills across 5+ nights.
- Risk: in-play legs had their own losses (IDEA-116); latency risk; a clock-blind live model (IDEA-045).
- Counterargument: two fills on one night. The generosity may be pricing in information we do not have.
- Confidence: LOW.
- Dedupe: IDEA-047 (live vs pregame markup, testing), 116, 128. New: the fill-curve residual as the metric.

### 11. IDEA-2026-12-02-194: Game-script stacks: team total NO plus that team's top two scorers' points NO (and the mirror YES)
- Mechanism: same-team multi-player sets show no lift (Exp 132 B2), but a team total and its scorers share one cause (team scoring). The maker does not charge for dependence (idea 185 check), so the lift would be unpriced.
- Test: join NBA team-total results to player points NO on the same team and day; joint hit / ask product.
- Data: PARTIAL. k_legs has no NBA team totals or game lines (MR README). The Dec 2 snapshot (`exp145_dec02_leg_results_snapshot.json`, 371 markets) is one day. Needs a team-total candle history; check `data/` file names only, without recursive search.
- Success metric: triple lift >= 1.10 vs ask product with CI > 1 over 14+ days.
- Risk: team totals are game lines (Exp 73 losses at .50-.85); IDEA-094 used the book rho prior.
- Counterargument: Kalshi may already price team totals tightly against props (C3.8 ladders coherent).
- Confidence: LOW-MODERATE.
- Dedupe: IDEA-009, 094, 095, 100, 133. New: the specific team-total-plus-own-scorers NN triple, framed by maker blindness.

### 12. IDEA-2026-12-02-195: Sell timing on live long tickets: cash out at the moment the combo YES bid beats the fair value of the remaining legs, and order leg resolution so the risky legs finish first
- Mechanism: once early legs have hit, the remaining joint is short and fairly priced by singles. If the combo bid uses a stale or generous mark, selling locks in value.
- Pre-check: the combos ledger has 8 `close` rows (e.g. Nov 28 CFB 25-leg sold at yes 0.0009 x 10,000 contracts, fee $0.6295, P&L +$0.8808). There is no bid history and no remaining-leg fair value at close time.
- Test: needs a combo bid snapshot every 10 min for open tickets plus single-leg asks (paper watcher, read-only market data). Offline only the Exp 74 counterfactual exists.
- Data: NO (bid series do not exist).
- Success metric: bid / fair(remaining) > 1.05 on >= 20% of snapshots over 14 nights.
- Risk: survivorship (Exp 74 sold what was dying).
- Counterargument: IDEA-126 was parked for exactly this missing data.
- Confidence: LOW.
- Dedupe: IDEA-006, 008, 099, 108, 126. New: tying sell timing to front-loaded leg order on one watcher.

### 13. IDEA-2026-12-02-196: Settlement quirks: GTD/Questionable legs settle scalar near the pregame price, so they are a cheap refund, never an edge. Price them as "probability of scalar x (fair - ask)"
- Mechanism: product-of-values on void legs is verified (IDEA-134 won); Exp 136 measured the leak at about 0.26 pp per leg. Scalar legs cost a little, not a ticket.
- Test: count scalar outcomes per injury tag at quote time (Dec 2: 3 ticket-legs, one Towns AST leg across the 3 Cb tickets); expected cost per leg by tag.
- Data: PARTIAL (Exp 136/143 graded sides; injury tag in k_legs `injury`).
- Success metric: a per-tag cost table; drop tags costing > 1 pp per leg.
- Risk/counterargument: our void rate is 0.55% vs a 3.43% pool rate, so the money at stake is tiny. This mostly closes Blaine's angle (c).
- Confidence: HIGH that it is not an edge source.
- Dedupe: IDEA-007, 134, 136, 179. Mostly a restatement with a cost framing; kept because Blaine asked for angle (c).

### 14. IDEA-2026-12-02-197: Be the maker on combos: find out if a retail account can answer RFQs or rest a combo bid. That is the only way to collect the 0.22 log-mult tax instead of paying it
- Mechanism: the maker keeps about 53-62% of the payout at real 500-1000x (idea 184). If retail can quote, the tax is the prize, minus adverse selection.
- Test: documentation read-only (Kalshi API docs for RFQ/quote creation and MVE market limit orders); no orders, no quotes, no RFQs. Then estimate adverse selection with Exp 94's whole-book A/E.
- Data: NO (docs only; no NO-side combo book exists, per IDEA-137).
- Success metric: a yes/no on access, and if yes, a paper adverse-selection estimate.
- Risk: account rules; capital needs; toxic flow.
- Counterargument: IDEA-027 and 137 closed this as unmeasurable; makers probably need institutional access.
- Confidence: UNKNOWN on access; LOW on profit.
- Dedupe: IDEA-016, 027, 033, 137. New: sizing the prize with tonight's curve.

### 15. IDEA-2026-12-02-198: Cross-category legs: put a near-certain non-sports leg (weather, economics) into MVECROSSCATEGORY combos if its fee-free hit/ask is above 1
- Mechanism: the maker prices posted only, so any leg with hit/ask > 1 helps whatever its category. Low-frequency series may be less efficient (C1.3).
- Test: none offline. Needs settled candle histories for the candidate series.
- Data: NO.
- Success metric: a series with fee-free hit/ask >= 1.01, CI > 1, over 100+ settled markets.
- Risk: combos may not allow those series; low liquidity.
- Counterargument: favorite-longshot on deep NO at 90-98c was refuted (C1.5); near-certain legs add little posted multiple.
- Confidence: LOW.
- Dedupe: none found in IDEAS.md for non-sports legs; C1.3 relates.

## Top 5 queue (testability x plausibility)
1. 185 pair-packing -> Strategy Lab
2. 184 honest per-rung EV with maker curve -> Strategy Lab
3. 186 same-night rolled chain -> Strategy Lab
4. 187 fee-free combo leg ranking (Grok bet 1) -> Model Researcher (extend the reliability table with fee-free hit/ask and pair cells)
5. 188 stale-quote elasticity (Grok bet 2) -> Strategy Lab (offline n=14 only; forward needs an RFQ-cleared agent)

The 3 best for Strategy Lab and Grok Bot tonight: 185, 184, 186.
