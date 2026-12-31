# Ideas Bot - ranked ideas (first run, 2026-11-28)

Source data: `data/real_kalshi_combos.jsonl` (141 lines), `research/strategy_lab/real_legs_graded.json` (2,127 legs, 1,722 graded), `research/strategy_lab/c1_rfq_quotes.json` (275 RFQs), Nov 28 legs files in `data/real_bets/`. Every number is reproducible with `python3 research/ideas/analysis_2026-11-28.py` -> `evidence_2026-11-28.json`, or is quoted from the named file.

Blunt summary: nothing here is a proven edge. The two ideas most likely to make money are execution ideas (quote shopping, safe-leg requote test). The Nov 28 losses mostly show rule-enforcement bugs (gap guard, 75% floor, raw-uncalibrated NHL p) and concentration, not bad luck alone.

| rank | id | title | bucket | priority | confidence | status |
|---|---|---|---|---|---|---|
| 1 | 01 | Safe-leg requote test: does adding a 90%+ leg raise the quote by more than its probability cost? | bankroll | 9 | low (~20% that a repeatable edge exists; ~90% that the test settles the question cheaply) | proposed |
| 2 | 02 | Quote shopping: makers' combo quotes for the same legs differ by up to ~10x, so re-RFQ and take the best | bankroll | 9 | high (~70%) that it raises realized payout per ticket; it is an execution gain, not a forecasting edge | proposed |
| 3 | 03 | Shared-leg exposure cap: one leg or one game may not sit in more than 2 live tickets | bankroll | 8 | moderate (~55%) that it improves ticket-survival without losing EV; ~10% it is an EV edge | proposed |
| 4 | 04 | Enforce the 8-pt model-over-market gap guard in the game-line builder, and shrink team totals | model | 8 | high (~75%) that it removes losing legs; it is hygiene, not a new edge | proposed |
| 5 | 05 | NHL points legs went into real tickets as 'raw-uncalibrated', some below the 75% floor | model | 8 | high (~80%) that fixing it improves leg selection; not a new edge | proposed |
| 6 | 06 | Cash-out rule: sell big tickets when the YES bid beats the fair value of the remaining legs | bankroll | 7 | moderate (~35%) that bids sometimes exceed fair remaining value; high that a written rule beats ad-hoc selling | proposed |
| 7 | 07 | Prefer void-if-sits (PROT) series when available | bankroll | 6 | moderate (~45%) | proposed |
| 8 | 08 | Front-load risk: build big tickets so the risky legs resolve first, then cash out | bankroll | 6 | low (~25%) | proposed |
| 9 | 09 | Within-ticket script clustering: price same-game legs with the joint sim, and know which way it cuts | model | 6 | low (~20%) of an edge; high that it fixes joint-probability reporting | proposed |
| 10 | 10 | Rebound rungs as the safe-filler pool | model | 6 | low (~20%) | proposed |
| 11 | 11 | Blacklist test: NBA full-game totals and PRA legs in our tickets hit well below ask | model | 6 | low (~25%) | proposed |
| 12 | 12 | Maker-implied leg probabilities: reverse-engineer what makers think of each leg from our 275 RFQs | model | 5 | low (~15%) | proposed |
| 13 | 13 | Thin-book legs: does ask size predict mispricing? | model | 5 | low (~15%) | proposed |
| 14 | 14 | RFQ timing: do quotes get better or worse as tip approaches? | bankroll | 5 | low (~25%) | proposed |
| 15 | 15 | Use Kalshi mids to grade Dabble/DK Predictions boxes | model | 5 | moderate (~35%) that it improves Dabble picks | proposed |
| 16 | 16 | Resting limit bids on combo markets instead of lifting RFQ quotes | bankroll | 4 | unknown (~10%); feasibility unverified | proposed |
| 17 | 17 | Honest scoreboard: real combo results so far are -21% on the joined subset; size stays at $1 | bankroll | 4 | high (~85%) that $1 flat stays correct until an OOS edge exists | proposed |
| 18 | 18 | Saturday mega-slate effect on maker quotes | bankroll | 3 | low (~10%) | proposed |

## 1. Safe-leg requote test: does adding a 90%+ leg raise the quote by more than its probability cost?  (`IDEA-2026-11-28-01`)
- **Bucket:** bankroll · **Priority:** 9/10 · **Confidence it is real:** low (~20% that a repeatable edge exists; ~90% that the test settles the question cheaply)
- **Hypothesis:** Kalshi combo makers price an added near-certain leg (90%+ heavy ML favourite / soft alt from an unstarted game) at less than its probability cost, so the variant ticket pays more per unit of hit chance than the base.
- **Test:** Matched-quote design, no extra money: for every combo the pipeline already plans, RFQ (1) the base ticket, (2) the IDENTICAL base again 60-120 s later (noise control), (3) 3-5 variants = base + one safe leg S_i (ask a_i >= 0.90, one per new unstarted game). Cancel all non-placed RFQs (HTTP 204, $0). For each variant compute uplift U_i = ln(Q_variant/Q_base) + ln(a_i) (0 = maker charged exactly the leg's ask; >0 = paid us more than its cost). Use the best quote and the median quote separately. Compare U against the noise distribution N = ln(Q_base2/Q_base1). Primary stat: mean U over >=40 variant quotes on >=10 nights, night-clustered bootstrap; also U minus (ask - calibrated p) of the added leg, so a leg that is itself overpriced counts against it. Pre-registered prediction from the existing haircut regression: adding a 0.92 leg raises the fill multiple by ~1.053x vs a fair 1.087x, i.e. U ~ -0.03 (quirk does not exist on average).
- **Data needed:** RFQ quote sets (base, base repeat, variants) -> research/bankroll_scaling/safe_leg_requote_log.jsonl; calibrated p for the safe legs. **Have it?** NO. safe_leg_requote_log.jsonl exists but has 0 lines. The Boise St 92%/1.07x anecdote in the standing orders is not recorded in any repo file I found.
- **Success metric:** Edge if mean U > 0 with night-cluster 95% CI excluding 0 AND U exceeds the base-vs-base noise band; kill if mean U <= 0 after 40 variant quotes.
- **Risk:** Low money risk (RFQs are free; only the normally planned ticket is placed). Main risk is fooling ourselves: picking the best of 4-6 noisy quotes always looks like an uplift.
- **Strongest counterargument:** The only quantitative evidence says the opposite: Strategy Lab's 167-RFQ fit ln(ratio)=1.0204-0.0075*legs+0.126*one_per_game-0.2875*ln(posted) implies the maker haircut grows with every leg and every bit of multiple, so a safe leg should cost us ~3% of payout per unit of probability. An observed 'big raise' is most likely quote noise plus best-of-N selection; the base-repeat control exists to expose exactly that.
- **Evidence:**
  - research/bankroll_scaling/safe_leg_requote_log.jsonl: 0 lines (no data yet).
  - Strategy Lab EXPERIMENT_LOG c1 haircut fit (167 RFQs): -0.0075 per leg, -0.2875 per ln(posted); derived marginal for a 0.92 leg: (1/0.92)^0.7125*e^-0.0075 = 1.053x vs 1.087x fair (my derivation; assumes posted multiple scales with 1/ask).
  - Nov 27 DD ticket note (real_kalshi_combos.jsonl): 9-leg PROT best live quote 718.97x all-in; after adding a 10th leg (LeBron DD YES) the accepted quote was 1,557.69x all-in (2.17x). The added leg's ask is not in the files, so this cannot be scored.
  - Graded legs (real_legs_graded.json via evidence_2026-11-28.json): NBA legs priced 90-95c hit 96.8% vs 92.0% ask (n=221 unique, at or above ask on 14 of 15 nights) - supports using 90-95c NBA legs as fillers, but this is our selected sample.
  - Counter-evidence: PLAYBOOK C1.5 REFUTED 'deep NO at 90-98c' population-wide (NBA -3.81 pp, n=5,481).
- **Dedupe:** New. Standing order Nov 28 3:08 PM asks for the logging; no test design or scoring rule existed. Not in IDEA_QUEUE/backlog.
- **Status:** proposed · queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57) · sent to: -

## 2. Quote shopping: makers' combo quotes for the same legs differ by up to ~10x, so re-RFQ and take the best  (`IDEA-2026-11-28-02`)
- **Bucket:** bankroll · **Priority:** 9/10 · **Confidence it is real:** high (~70%) that it raises realized payout per ticket; it is an execution gain, not a forecasting edge
- **Hypothesis:** Combo RFQ quotes for an identical leg set are highly dispersed across makers and across seconds; systematically collecting several quotes and accepting the best raises the realized multiple at no cost in hit probability.
- **Test:** For every planned ticket, collect all maker quotes over a fixed window (e.g. 3 RFQ rounds over 5 minutes), log every quote, accept the best. Measure best/median and best/first ratios; check whether accepting the best quote changes fill reliability or post-fill cancels. Compare realized all-in multiple vs a 'first acceptable quote' counterfactual.
- **Data needed:** All quotes per RFQ (not just the accepted one), timestamps, maker ids. **Have it?** PARTIAL. c1_rfq_quotes.json has 275 RFQs but the first record shows quotes=[] / n_quotes=0; per-quote dispersion is only in free-text notes.
- **Success metric:** Median best/first quote ratio >= 1.15 over >= 30 tickets with no drop in fill rate.
- **Risk:** Quotes expire while waiting; standing order says never cancel or let an offer expire chasing a higher multiple, so the shopping window must close before the accept, not after.
- **Strongest counterargument:** The maker who quotes highest may be the one who thinks the legs are least likely to hit (adverse selection) - but because the payout is on the same event, a higher quote on identical legs is strictly better for us unless it signals information we should use to drop a leg. Also, the standing 'don't chase a higher multiple' order limits how long we can shop.
- **Evidence:**
  - Nov 27 DD note: the same 9-leg PROT set drew live quotes of 718.97x, 389.47x and 66.82x (~10.8x spread); STD version posted 1,407.8x but live quotes peaked 849.68x.
  - fill_pct_of_posted across 25 placements ranges 0.001 to 7.587 (evidence_2026-11-28.json) - the posted book multiple is a poor guide to the fill.
  - RFQ fill/posted medians: <=5 legs 0.961 (n=9), 6-15 0.892 (29), 16-30 0.823 (56), 31+ 0.41 (59); posted 1000x+ 0.303 (39).
- **Dedupe:** Extends B-MKT-05 (haircut) and C1.7 (fill shrinks with multiple); the within-ticket dispersion and best-of-N policy are new.
- **Status:** proposed · queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57) · sent to: -

## 3. Shared-leg exposure cap: one leg or one game may not sit in more than 2 live tickets  (`IDEA-2026-11-28-03`)
- **Bucket:** bankroll · **Priority:** 8/10 · **Confidence it is real:** moderate (~55%) that it improves ticket-survival without losing EV; ~10% it is an EV edge
- **Hypothesis:** Our 'many overlapping tickets' days are really one big bet: the same handful of legs/games sit in most tickets, so a single miss wipes the day. Capping exposure per leg and per game keeps the overlap benefit Blaine wants (one miss does not sink everything).
- **Test:** Replay Nov 20-28 tickets with an exposure cap (<=2 tickets per leg, <=2 tickets per game, <=50% of a day's stake on any one game); re-build with the next-best eligible legs. Monte Carlo with leg mids (and same-game joint sim) to compare P(>=1 ticket survives), expected payout, and day-level variance vs the actual builds. Go forward-paper first.
- **Data needed:** Ticket legs files (have), leg mids/asks (have), same-game joint sim (exists for game lines). **Have it?** YES for Nov 20-28 (22 Nov 28 tickets with legs files; 324 unique legs).
- **Success metric:** Forward 10 nights: higher share of days with >=1 surviving ticket at equal or better mean P&L per $ than uncapped builds.
- **Risk:** Forcing diversification pushes weaker legs into tickets; can lower each ticket's hit chance.
- **Strongest counterargument:** Overlap does not change any single ticket's EV; with $1 tickets and no proven edge (Exp2: Kelly stakes 0) the binding problem is EV, not variance. Capping may just spread the same negative EV over more weak legs.
- **Evidence:**
  - Nov 28: 'NOT: Orlando wins by over 15.5' was in 4 tickets (GFX5WZ5DM, OOMTJVEE6, UT22HPFNY, YHYNUGQMX) and each settled NO missing on that leg plus Washington team-total over (96.5 in one, 100.5 in three).
  - Nov 28: 'NOT: Mitch Marner 2+ points' was in 3 BIG tickets (74SXE36VH, F3TRKVVK5, DSWEQZLCU) and all three settled NO on that leg alone.
  - Nov 28 (manual CFB tickets): SMU ML was the miss on 5 tickets: AP-7MEYNQDTW lost $12.84 (cash-out attempt found no bids) and 4 others had already been cashed out.
  - Nov 28: 'NOT: Jordan Staal 2+' sat in 5 tickets; 13+ other legs sat in 4 tickets each.
- **Dedupe:** Extends B-MKT-10, X-22 and PLAYBOOK C-R327-OVERLAP (OPEN, no test run). New: concrete builder cap + replay on today's real tickets.
- **Status:** proposed · queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57) · sent to: -

## 4. Enforce the 8-pt model-over-market gap guard in the game-line builder, and shrink team totals  (`IDEA-2026-11-28-04`)
- **Bucket:** model · **Priority:** 8/10 · **Confidence it is real:** high (~75%) that it removes losing legs; it is hygiene, not a new edge
- **Hypothesis:** Legs where our model sits 8+ pts above the ask are model errors, not value; the game-line builder (team-score sims) let them through on Nov 28.
- **Test:** Audit every builder path for the gap flag. Frozen rule: drop legs with p_model - ask >= 0.08. Score on graded legs by night (cluster bootstrap) and forward on Nov 29+ tickets. Separately fit a team-total shrink (blend toward ask) on Oct 21-Nov 22 and test on Nov 25+.
- **Data needed:** Graded legs with p and ask (have, 1,525). **Have it?** YES.
- **Success metric:** Gap>=8 legs keep hitting at or below ask forward; builder rejects them; team-total model Brier no worse than ask.
- **Risk:** Low. Fewer eligible legs on thin slates.
- **Strongest counterargument:** The rule already exists (standing orders, Nov 13); this is an enforcement bug, not an idea. And legs with a big gap hit roughly at their ask, so dropping them saves little if makers already price them at ask - the gain is avoiding false confidence in the joint.
- **Evidence:**
  - Nov 28: 'Washington over 100.5' model_p 0.8614 vs ask 0.71-0.72 (14-15 pt gap) in 3 tickets; 'Over 199.5' ORL@WSH 0.942 vs 0.88 (6 pt) - both from p_method 'team-score sims; min(raw,cal)'.
  - Graded legs by gap (unique, with p and ask): gap>=0.08 n=107 hit 68.2% vs ask 70.3% vs model 84.3%; gap<0 n=721 hit 87.8% vs ask 86.4%.
  - KXNBATEAMTOTAL graded: n=135, hit 79.3%, ask 80.7%, model 84.1%. KXNBATOTAL: n=77, hit 72.7%, ask 79.5%, model 82.3%.
- **Dedupe:** Rule exists in standing orders §3 and PLAYBOOK C2.2; enforcement gap on game-line path is new. Feeds IDEA_QUEUE P2.
- **Status:** proposed · queued for: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d) · sent to: -

## 5. NHL points legs went into real tickets as 'raw-uncalibrated', some below the 75% floor  (`IDEA-2026-11-28-05`)
- **Bucket:** model · **Priority:** 8/10 · **Confidence it is real:** high (~80%) that fixing it improves leg selection; not a new edge
- **Hypothesis:** The NHL points-NO builder used raw model p instead of the NHL blend (0.35 model + 0.65 ask, IDEA_QUEUE P2) and admitted legs under the 75% floor; the raw NHL points model runs ~3.6 pts hot.
- **Test:** Recompute every Nov 28 NHL leg with the P2 blend; count legs that fall below 75% or below ask+fee; re-score the tickets. Wire the BIG builder to reject p < 0.75 after blending.
- **Data needed:** Nov 28 legs files (have), graded NHL legs (have). **Have it?** YES.
- **Success metric:** Zero raw-uncalibrated legs in placed tickets; blended NHL points p Brier <= ask on forward nights.
- **Risk:** Low.
- **Strongest counterargument:** Marner 2+ NO was priced 0.73 and the market was right to price it near there - one leg hitting the 27% side is normal variance, so fixing calibration would not have saved the ticket; it only stops us mislabeling 73% legs as 75%+.
- **Evidence:**
  - Nov 28 legs files: 113 of 324 unique legs carry p_method 'raw-uncalibrated'; 148 have no p_method.
  - 'NOT: Mitch Marner 2+ points' model_p 0.7383, ask 0.73 - below the 75% leg floor - placed in 3 BIG tickets (34/35/36 legs), all lost on it.
  - KXNHLPTS graded legs: n=251, hit 82.5%, ask 82.8%, model 86.1% (model ~3.6 pts hot; ask well calibrated).
- **Dedupe:** Overlaps IDEA_QUEUE P2 (rewire raw-p paths); new evidence: the NHL points path and the floor breach. Send as evidence to P2, not a new queue item.
- **Status:** proposed · queued for: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d) · sent to: -

## 6. Cash-out rule: sell big tickets when the YES bid beats the fair value of the remaining legs  (`IDEA-2026-11-28-06`)
- **Bucket:** bankroll · **Priority:** 7/10 · **Confidence it is real:** moderate (~35%) that bids sometimes exceed fair remaining value; high that a written rule beats ad-hoc selling
- **Hypothesis:** Mid-slate cash-out bids on combo markets are set by makers who may misprice the remaining legs; when bid x contracts exceeds the fair value (product/joint-sim of remaining legs' mids) we should sell.
- **Test:** Every 15-30 min while a combo is open and >=1 leg has resolved: snapshot YES bid, contracts, and mids of unresolved legs; compute fair = contracts x joint(remaining). Log ratio bid/fair. Paper rule: sell when bid/fair >= 1.0 (and always when a single remaining leg carries most of the risk). Grade vs hold.
- **Data needed:** Combo YES bid snapshots + remaining-leg mids over time. **Have it?** NO (only 4 cash-out fills and 1 failed attempt are recorded).
- **Success metric:** Over >=20 snapshot-paired tickets, the rule's realized $ beats hold-to-settle on the same tickets.
- **Risk:** Thin books: AP-7MEYNQDTW found no bids at 2:03 PM PT; selling caps the upside Blaine wants on 750x+ tickets.
- **Strongest counterargument:** Bids embed the maker's margin, so on average selling should be -EV vs holding; the +$40 day is one ticket and survivorship. The rule only pays if bids are noisy enough that some exceed fair value.
- **Evidence:**
  - DAZW37GH3 cashed out 3:57 PM PT for +$40.18 on $5.88 stake; the ticket later settled NO on SMU ML.
  - Four cash-outs total: +$0.88, -$0.22, -$1.40, +$40.18 = +$39.45 on $35.01 stake (close rows).
  - AP-7MEYNQDTW: cash-out attempt found no bids, then lost $12.84 on SMU ML.
- **Dedupe:** Extends B-MKT-12 (partial, lane exists). New: bid vs fair-remaining comparison as the trigger.
- **Status:** proposed · queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57) · sent to: -

## 7. Prefer void-if-sits (PROT) series when available  (`IDEA-2026-11-28-07`)
- **Bucket:** bankroll · **Priority:** 6/10 · **Confidence it is real:** moderate (~45%)
- **Hypothesis:** Protected series (e.g. KXNBA2DPROT, void if the player sits) are quoted close to the standard series, so we get DNP protection almost free.
- **Test:** When both PROT and STD exist, RFQ both with identical legs; compare best quotes and estimate the DNP rate from history; value of protection = P(any DNP) x ticket value.
- **Data needed:** Paired PROT/STD RFQs; historic DNP rate for chosen players. **Have it?** ONE pair (Nov 27 DD note).
- **Success metric:** PROT best quote >= STD best quote x (1 - P(DNP void benefit)) on >=10 pairs.
- **Risk:** Low.
- **Strongest counterargument:** One data point. PROT books are wider (posted 79.1x vs 1,407.8x) and the live STD quote was higher (849.68x vs 718.97x), so the protection is not free - it cost ~15% of payout on that ticket.
- **Evidence:**
  - Nov 27 DD note: PROT 9-leg posted 79.1x, live best 718.97x; STD 9-leg posted 1,407.8x, live best 849.68x.
- **Dedupe:** New (B-MKT-08 covers voids/settlement quirks generally, not PROT vs STD pricing).
- **Status:** proposed · queued for: - · sent to: -

## 8. Front-load risk: build big tickets so the risky legs resolve first, then cash out  (`IDEA-2026-11-28-08`)
- **Bucket:** bankroll · **Priority:** 6/10 · **Confidence it is real:** low (~25%)
- **Hypothesis:** Putting the riskiest legs in the earliest games (and 1H/period legs) means a ticket either dies early (cheap info) or becomes a high-value position with many hours left in which to sell.
- **Test:** Paper: for each real ticket, compute how much of the total miss probability resolved before the last 50% of tip times; compare cash-out value paths (needs IDEA-06 snapshots).
- **Data needed:** Leg tip times (have), cash-out bids (no). **Have it?** PARTIAL.
- **Success metric:** Front-loaded tickets reach a sellable state (bid >= 3x stake) more often at equal hit chance.
- **Risk:** Low; depends on cash-out liquidity, which failed once.
- **Strongest counterargument:** Ordering legs does not change the ticket's hit chance or EV; it only creates an option whose value depends on bids being fair, which IDEA-06 has not shown.
- **Evidence:**
  - CXV4QOBL2 resolved Indiana 1H and Tennessee 1H early, then died on Saint Mary's and Idaho St MLs.
  - DAZW37GH3 sold at +$40.18 while 10 legs were pending.
- **Dedupe:** New.
- **Status:** proposed · queued for: - · sent to: -

## 9. Within-ticket script clustering: price same-game legs with the joint sim, and know which way it cuts  (`IDEA-2026-11-28-09`)
- **Bucket:** model · **Priority:** 6/10 · **Confidence it is real:** low (~20%) of an edge; high that it fixes joint-probability reporting
- **Hypothesis:** 'Dog +15.5' and 'dog team total over' rise and fall together. Positive correlation raises the true joint above the product, so if makers price near-independent the pair is actually good for us - but our joint numbers must reflect it.
- **Test:** For same-game pairs in real tickets, compare joint-sim probability vs product of marginals vs implied maker pricing (RFQ with/without the second leg). Score realized pair hit rates by pair type.
- **Data needed:** Same-game pairs (have), joint sim (exists), paired RFQs (no). **Have it?** PARTIAL.
- **Success metric:** Joint sim Brier beats product on pairs; maker charges less than the joint-sim correlation premium for some pair types.
- **Risk:** Small samples by pair type (PLAYBOOK C7.2: the game is the unit).
- **Strongest counterargument:** The ORL/WAS pair was the right structure (positively correlated) and lost anyway; this is variance, not a correlation error. B-MKT-02 and B-SCI-03 already cover it.
- **Evidence:**
  - ORL@WSH legs in 4 tickets: NOT Orlando by 15.5+ (model 0.8282, ask 0.80-0.82) and Washington over 96.5/100.5 (model 0.9232/0.8614, ask 0.87/0.71-0.72); both missed together.
- **Dedupe:** Mostly covered by B-MKT-02, B-SCI-03, C-R274; adds today's case. Low novelty.
- **Status:** proposed · queued for: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d) · sent to: -

## 10. Rebound rungs as the safe-filler pool  (`IDEA-2026-11-28-10`)
- **Bucket:** model · **Priority:** 6/10 · **Confidence it is real:** low (~20%)
- **Hypothesis:** NBA rebound rungs at 85-95c are slightly underpriced and make the best filler legs.
- **Test:** Out-of-sample on the paper-trial sides (Exp4 data, ~60k sides): REB rungs by ask band, hit minus ask after fee, night-clustered; frozen before looking at Nov 29+.
- **Data needed:** Paper trial sides (have). **Have it?** YES.
- **Success metric:** REB 85-95c hit - ask - fee > 0 with CI excluding 0 on held-out nights.
- **Risk:** Low.
- **Strongest counterargument:** PLAYBOOK C1.1 says the NBA prop mid is calibrated population-wide; our 272 legs are a selected sample, and Exp4 found every ask band loses after fees in train.
- **Evidence:**
  - KXNBAREB graded legs: n=272, hit 89.3% vs ask 85.9%, model 81.3%.
  - 86 of the 221 NBA 90-95c legs are rebounds.
- **Dedupe:** New sub-hypothesis; related to C1.1/C1.4.
- **Status:** proposed · queued for: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d) · sent to: -

## 11. Blacklist test: NBA full-game totals and PRA legs in our tickets hit well below ask  (`IDEA-2026-11-28-11`)
- **Bucket:** model · **Priority:** 6/10 · **Confidence it is real:** low (~25%)
- **Hypothesis:** Our selection of NBA full-game totals and PRA legs is adversely selected (we pick them when the model is wrong).
- **Test:** Frozen rule: exclude KXNBATOTAL and KXNBAPRA legs unless model <= ask; forward paper 10 nights; also check cluster-by-game.
- **Data needed:** Graded legs (have). **Have it?** YES.
- **Success metric:** Excluded legs keep hitting >=4 pts below ask forward.
- **Risk:** Low.
- **Strongest counterargument:** n=77 and n=31 legs from few games; with game clustering this could be one or two blowouts.
- **Evidence:**
  - KXNBATOTAL: n=77, hit 72.7%, ask 79.5%, model 82.3%.
  - KXNBAPRA: n=31, hit 71.0%, ask 78.6%, model 83.0%.
  - KXNBA3PT: n=148, hit 79.1% vs ask 81.6% (consistent with PLAYBOOK C5.5).
- **Dedupe:** 3PT part is C5.5; totals/PRA part is new.
- **Status:** proposed · queued for: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d) · sent to: -

## 12. Maker-implied leg probabilities: reverse-engineer what makers think of each leg from our 275 RFQs  (`IDEA-2026-11-28-12`)
- **Bucket:** model · **Priority:** 5/10 · **Confidence it is real:** low (~15%)
- **Hypothesis:** Makers see more flow than we do. Legs that consistently depress quotes beyond their ask are legs makers know are risky - a new feature.
- **Test:** Regress ln(quote) on leg indicators across all RFQs containing repeated legs (ridge), get per-leg 'maker penalty'; check if penalty predicts leg misses on graded legs beyond ask.
- **Data needed:** All RFQs with leg lists (have 172 linked) and quotes (partial). **Have it?** PARTIAL.
- **Success metric:** Maker penalty adds log-loss improvement over ask on held-out legs.
- **Risk:** Low.
- **Strongest counterargument:** Most legs appear in very few RFQs; the regression will be underdetermined, and maker penalties probably track leg count, not leg identity.
- **Evidence:**
  - c1_rfq_quotes.json: 275 RFQs, 172 linked to legs (Strategy Lab log).
- **Dedupe:** New.
- **Status:** proposed · queued for: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d) · sent to: -

## 13. Thin-book legs: does ask size predict mispricing?  (`IDEA-2026-11-28-13`)
- **Bucket:** model · **Priority:** 5/10 · **Confidence it is real:** low (~15%)
- **Hypothesis:** Legs with tiny ask size (<20 contracts) are stale quotes; they hit differently from their ask than deep legs.
- **Test:** Join graded legs to ask_size/bid_now from legs files; compare hit - ask by depth bucket.
- **Data needed:** ask_size per leg (in Nov 28 legs files; older files vary). **Have it?** PARTIAL.
- **Success metric:** |hit - ask| differs by depth bucket with CI excluding 0.
- **Risk:** Low.
- **Strongest counterargument:** Our builder already filters ask size >= 15 for some tickets, so the thin bucket may be nearly empty.
- **Evidence:**
  - Nov 28 NHL 33-leg note: legs required ask size >= 15; leg records carry ask_size (e.g. 16, 24, 410).
- **Dedupe:** Related to B-MKT-01/07; depth-as-feature is new.
- **Status:** proposed · queued for: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d) · sent to: -

## 14. RFQ timing: do quotes get better or worse as tip approaches?  (`IDEA-2026-11-28-14`)
- **Bucket:** bankroll · **Priority:** 5/10 · **Confidence it is real:** low (~25%)
- **Hypothesis:** Makers widen when uncertainty is high (early) and tighten near tip, or the reverse; there is a best minutes-to-start window for requesting.
- **Test:** For each RFQ, record minutes to earliest leg tip; regress ln(fill/posted) on minutes-to-start controlling for legs and ln(posted).
- **Data needed:** mins_to_start per RFQ (legs files have it), fill ratio (have). **Have it?** PARTIAL (25 placements with posted and fill).
- **Success metric:** Significant time coefficient on >=60 RFQs.
- **Risk:** Low.
- **Strongest counterargument:** Earlier entry also changes leg prices (B-MKT-04 / C8.8 says discovery moves to the open), so timing effects on haircut are confounded with leg-price drift.
- **Evidence:**
  - Nov 28 legs: mins_to_start 55.6 (safe47), 80.5-115.4 (game-line tickets), 175-355 (NHL 33-leg).
- **Dedupe:** B-MKT-04 covers leg entry timing; RFQ-haircut timing is new.
- **Status:** proposed · queued for: - · sent to: -

## 15. Use Kalshi mids to grade Dabble/DK Predictions boxes  (`IDEA-2026-11-28-15`)
- **Bucket:** model · **Priority:** 5/10 · **Confidence it is real:** moderate (~35%) that it improves Dabble picks
- **Hypothesis:** Kalshi NBA prop mids are at least as calibrated as anything we have (C1.1, C8.4); using them as the probability for Dabble/DK picks beats our raw model %.
- **Test:** For past Dabble slips, compare our model % vs Kalshi mid for the same player/stat/line on Brier vs result.
- **Data needed:** Dabble slip history (graded daily per standing orders) + matching Kalshi mids. **Have it?** UNKNOWN - not checked this run.
- **Success metric:** Kalshi-mid Brier < model Brier on matched picks.
- **Risk:** Low.
- **Strongest counterargument:** Dabble lines often do not match Kalshi rungs exactly; interpolation adds error. And standing orders require 'our model' for bet decisions - the mid would have to enter as a model input.
- **Evidence:**
  - Strategy Lab c1: raw model vs ask ΔBrier +0.0120 [+0.0029, +0.0241] on new nights (model worse); anchored formula ties the ask.
- **Dedupe:** New for Dabble.
- **Status:** proposed · queued for: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d) · sent to: -

## 16. Resting limit bids on combo markets instead of lifting RFQ quotes  (`IDEA-2026-11-28-16`)
- **Bucket:** bankroll · **Priority:** 4/10 · **Confidence it is real:** unknown (~10%); feasibility unverified
- **Hypothesis:** Combo markets have their own order books (pipeline mode 'mve_taker_limit_buy' exists); a resting bid below the quote might fill from makers unwinding.
- **Test:** Read-only first: inspect combo market order books after creation (depth, who sells). No orders until feasibility is clear.
- **Data needed:** Combo order-book snapshots. **Have it?** NO.
- **Success metric:** Any fills at better-than-quote prices on paper-tracked books.
- **Risk:** Unfilled orders; standing rule against cancelling placed bets.
- **Strongest counterargument:** A combo market exists only because we requested it; there may be no natural sellers besides the original maker, so resting bids never fill.
- **Evidence:**
  - 17 placements in real_kalshi_combos.jsonl use mode 'mve_taker_limit_buy'.
- **Dedupe:** B-MKT-03 is maker orders on single legs; combo books are new.
- **Status:** proposed · queued for: - · sent to: -

## 17. Honest scoreboard: real combo results so far are -21% on the joined subset; size stays at $1  (`IDEA-2026-11-28-17`)
- **Bucket:** bankroll · **Priority:** 4/10 · **Confidence it is real:** high (~85%) that $1 flat stays correct until an OOS edge exists
- **Hypothesis:** Sizing should not change until a rule beats the ask OOS; Kelly on current evidence says stake ~0.
- **Test:** Keep Exp2 as the sizing gate: scale only after a preregistered rule passes 10+ forward nights with CI > 0 after haircut.
- **Data needed:** Ledger (have). **Have it?** YES.
- **Success metric:** No size increase without a passed gate.
- **Risk:** None.
- **Strongest counterargument:** At $1 minimum stake and a ~$46 balance, 'flat $1' is already ~2% of bankroll per ticket and a 20-ticket day is ~40% at risk; the real sizing risk is ticket count per day, not stake size.
- **Evidence:**
  - Joined placements with an outcome row: 41 tickets, 3 wins, 34 losses, 4 cash-outs; stake $98.06, P&L -$20.63 (evidence_2026-11-28.json).
  - Strategy Lab: leg-graded realized tickets 97, 2 wins, flat ROI -91.3%.
  - Latest balance_after in the jsonl: $45.70 (placed 5:47 PM PT Nov 28) - a logged value, not a live read.
- **Dedupe:** Restates Exp2 / C6.1-C6.2; included only as the daily-risk-budget angle (cap tickets per day).
- **Status:** proposed · queued for: - · sent to: -

## 18. Saturday mega-slate effect on maker quotes  (`IDEA-2026-11-28-18`)
- **Bucket:** bankroll · **Priority:** 3/10 · **Confidence it is real:** low (~10%)
- **Hypothesis:** On huge slates (CFB Saturdays, Thanksgiving) makers quote more conservatively per leg because of shared-shock risk, or more loosely because of volume.
- **Test:** Group RFQ fill/posted by date and slate size; control for legs and ln(posted).
- **Data needed:** RFQ dates (many are null in c1_rfq_quotes.json) and slate size. **Have it?** PARTIAL.
- **Success metric:** Slate-size coefficient CI excludes 0 on >=100 RFQs.
- **Risk:** Low.
- **Strongest counterargument:** Too few distinct dates; any effect is confounded with which sports we bet on those days.
- **Evidence:**
  - c1_rfq_quotes.json first record has date=null.
- **Dedupe:** Related to C-R251-DATE-JOINT (joint shocks), not maker quotes.
- **Status:** proposed · queued for: - · sent to: -


# Run 2 - 2026-11-28 ~8:15 PM PST

Trigger: 3 new settled losses (Lapierre 2+ NO x2, Raddysh 2+ NO), scout late sweep (scout-12..14). No Strategy Lab or Model Researcher feedback on our ideas yet; all 18 earlier ideas still proposed (sending was not available last run).

Blunt summary: still no proven edge. Real combos: 44 settlement rows, 3 wins, -$39.21 on $107.25. Losses are concentrated: 14 of 18 named misses came from 4 shared legs, and 7 of 18 were NHL points NO legs.

Evidence updates to old ideas: IDEA-03 (shared-leg cap) gets the 14-of-18 concentration. IDEA-05 (NHL points calibration): model p for NHL NO 2+ averages 0.875 vs hit 0.838 (n=191, 4 nights), about 3.7 pts overconfident.

## NHL points NO ladder: rung up from NO 2+ to NO 3+ (or drop NO 2+)  (IDEA-2026-11-28-19)
- **Bucket:** bankroll · **Priority:** 8/10 · **Confidence:** moderate (~40%) that NO 3+ keeps beating ask forward; high (~75%) that NO 2+ is at best break-even
- **Hypothesis:** NHL 'NO on 2+ points' legs are our most common filler and our most common ticket-killer, and they do not beat the ask. NO 3+ legs cost less payout per leg but have hit far above ask.
- **Test:** Forward only, no re-tuning: on each NHL night, record every NO 2+ leg the builder would pick and its NO 3+ sibling (same player, same time). Grade both. Compare hit minus ask per leg with a night-clustered bootstrap. Also replay Nov 21-28 tickets with each NO 2+ swapped for NO 3+ and report how many settled tickets would have survived to their next miss.
- **Data needed:** KXNHLPTS asks for both rungs at decision time (legs files hold only the chosen rung; sibling ask must be logged), settlements. Have it? Partly: graded history yes, sibling asks no.
- **Success metric:** NO 3+ hit minus ask > 0 with night-cluster 95% CI excluding 0 over >=8 new NHL nights, AND NO 2+ hit minus ask <= 0. Kill if NO 3+ hit minus ask <= 0 after 8 nights.
- **Risk:** NO 3+ sample is only 33 unique legs on 4 nights (17 on Nov 27), so the gap may be noise. Rung-up lowers payout per leg (avg ask 0.888 vs 0.847), so tickets need more legs for the same multiple.
- **Strongest counterargument:** Overall KXNHLPTS NO is +0.4 pts vs ask (n=224); the 2+ vs 3+ split could be one good night for 3+. FLB theory says NO on longshots should beat ask, so NO 2+ underperforming may just be variance over 4 nights.
- **Evidence:**
  - real_legs_graded.json: NHL NO 2+ n=191 unique, hit 0.838 vs avg ask 0.847, 4 nights (Nov 21 0.79, Nov 25 0.88, Nov 27 0.86, Nov 28 0.89)
  - real_legs_graded.json: NHL NO 3+ n=33, hit 0.970 vs avg ask 0.888 (Nov 21:10, Nov 25:2, Nov 27:17, Nov 28:4)
  - real_kalshi_combos.jsonl settlements: 7 of 18 losses with a named miss died on an NHL points NO leg (Marner 2+ x3, Lapierre 2+ x2, Raddysh 2+, Eichel 3+)

## Leg-category whitelist: build only from categories that beat the ask across many nights  (IDEA-2026-11-28-20)
- **Bucket:** bankroll · **Priority:** 7/10 · **Confidence:** moderate (~35%) that the top categories keep beating ask; high (~70%) that dropping the worst categories cuts losses
- **Hypothesis:** Hit minus ask varies a lot by series and side. A standing league table (series:side, hit vs ask, nights) used as a hard filter will beat picking legs by model edge alone. Generalizes IDEA-10 (rebounds) and IDEA-11 (NBA totals/PRA).
- **Test:** Freeze today's table. Whitelist = categories with hit >= ask on >= 6 nights; blacklist = hit - ask <= -4 pts. Forward paper arm: builder restricted to whitelist vs current builder, same nights. Re-rank only every 7 days using data from before the ranking date.
- **Data needed:** real_legs_graded.json (have), plus Strategy Lab's forward paper harness (c1_forward_paper.py).
- **Success metric:** Whitelist arm per-leg hit minus ask beats current arm by >= 2 pts, night-cluster CI excluding 0, over >= 10 nights; and higher simulated ticket survival at equal payout multiple.
- **Risk:** In-sample: the same data ranks and validates it. Categories with few nights are noise. Fewer eligible legs means smaller tickets or more shared legs.
- **Strongest counterargument:** Category edges tend to close once visible; our legs were model-picked, so the table mixes category effect with model selection.
- **Evidence:**
  - real_legs_graded.json unique graded legs, series:side with n>=25: NBA PTS yes +7.1 pts (n=78, 10 nights), NBA REB yes +4.2 (n=240, 12 nights), NBA AST yes +1.9 (n=126, 11 nights)
  - Worst: NHL TOTAL no -14.2 (n=29, 4 nights), NFL REC YDS yes -12.8 (n=45, 6 nights), NBA TOTAL yes -7.3 (n=50, 8 nights), NHL PTS yes -6.9 (n=27, 6 nights), NBA TOTAL no -6.3 (n=26, 5 nights)

## Killer-leg hedge: when one leg sits in 3+ live tickets, buy a small single-market NO on it  (IDEA-2026-11-28-21)
- **Bucket:** bankroll · **Priority:** 7/10 · **Confidence:** low (~25%) that it improves growth; high (~80%) that it cuts the biggest one-leg wipeouts, at a fee cost
- **Hypothesis:** Our losses are concentrated in a few shared legs. A small NO on the shared leg's single market, sized to refund the combined stake of the tickets it would kill, turns a multi-ticket wipeout into roughly break-even for the cost of that leg's vig. Complements IDEA-03 (exposure cap) for when we still want the leg in many tickets.
- **Test:** Replay Nov 26-28: for every leg in >=3 tickets, hedge cost = S*a/(1-a) at the leg's YES ask a (S = combined stake of those tickets), plus fee. Compare bankroll path and total P&L with and without hedges. Then paper forward for 10 nights.
- **Data needed:** Ticket leg lists (data/real_bets/*_legs.json, have), single-market asks at placement time for shared legs (in legs files for most legs), settlements (have).
- **Success metric:** Across replay + 10 forward nights: max one-night drawdown cut by >= 30% while total P&L falls by less than the summed vig paid. Kill if hedges cost more than they save with no drawdown benefit.
- **Risk:** Hedging a leg the model rates +EV gives back that edge. On heavy favourites the hedge is expensive (cost = S*a/(1-a), about 5.7x S at a=0.85), so it only fits small combined stakes. Fee drag on small sizes.
- **Strongest counterargument:** IDEA-03's cap removes the concentration for free; a hedge only pays when you insist on overlap. If legs are truly +EV, concentration is variance, not loss.
- **Evidence:**
  - real_kalshi_combos.jsonl settlements: 44 rows, 3 won, P&L -$39.21 on $107.25 staked
  - Of 18 losses with a named miss, 14 died on 4 legs: SMU ML (5 tickets), Orlando wins by over 15 (4), Mitch Marner 2+ points NO (3), Hendrix Lapierre 2+ points NO (2)


---

# Run 3 (2026-11-28 ~10:10 PM PST)

**Status updates:** 15 queued ideas marked sent (IDEA-01..06, 09..13, 15, 19..21; outboxes delivered 7:08 PM and 8:17 PM PT). IDEA-07, 08, 14, 16, 17, 18 were never queued and stay proposed. No Strategy Lab or Model Researcher results on our ideas yet.

**Evidence updates (new data since run 2):**
- IDEA-19 (NHL NO ladder), correction: with Nov 28 legs graded, NO 2+ is now hit 0.874 vs ask 0.846 vs model 0.876 (n=285, 4 nights), so the run-2 claim that NO 2+ is below ask no longer holds on this sample. NO 3+ hit 0.963 vs ask 0.898 (n=54). Nov 28 grades are early-settled (selection). Also, NO 3+ legs killed tickets too: Brock Nelson 3+ (2 tickets), Eichel 3+ (1).
- IDEA-03 (shared-leg cap): named misses across settlements: SMU ML killed 5 tickets, Orlando wins by over 15 killed 4, Marner 2+ NO killed 3.
- IDEA-06 / -08 (cash-out, front-load): DAZW37GH3 (19-leg CFB) sold at YES $0.0099 x 5,000 ct after going 9/9 with 10 pending; stake $5.8846, fee $3.4307, P&L +$40.18. It formally settled NO 15 min later on SMU ML. One example, not a rule.
- IDEA-17 (scoreboard): 51 settlement rows, 3 won, settlement P&L -$65.61 on $133.65 staked; 4 cash-out closes sum +$39.45 (cashed tickets settle at $0, no double count). Sum of P&L fields: -$26.16.

## Leg-count optimizer: add a leg only if its hit/ask edge beats the maker markup for that leg  (IDEA-2026-11-28-22)
- **Bucket:** bankroll · **Priority:** 9/10 · **Confidence:** moderate (~55%) that the measured per-leg markup exceeds our per-leg edge beyond ~5-8 legs; low (~20%) that any category earns long tickets
- **Hypothesis:** Each added leg multiplies hit chance by its true p and payout by about 1/ask times the maker haircut for that leg. Expected value per $ moves by (p/ask) x h_k. If the maker haircut per leg is bigger than our per-leg edge, long tickets lose value with every leg, even on legs that beat the ask. The builder currently adds legs to reach a payout target (250x-800x), not to maximize EV.
- **Test:** (1) From c1_rfq_quotes.json fit ln(quoted multiple) minus sum ln(1/ask) against leg count to get the marginal haircut h_k (pair with SCH-P04 refit). (2) From real_legs_graded.json get hit/ask per series:side with night-clustered CI. (3) For each category compute k* = the last leg where CI-lower(p/ask) x h_k > 1. (4) Forward paper arm: same leg pool, tickets capped at k*, vs current builder, same nights.
- **Data needed:** c1_rfq_quotes.json and real_legs_graded.json (have); Strategy Lab forward paper harness (have).
- **Success metric:** Haircut curve fitted with CI; k* table per category. Forward: capped arm has higher simulated EV per $ (hit/ask product x quoted multiple) than current builder over >=10 nights. Kill: no category has CI-lower(p/ask) above the fitted haircut at any k>=3, which means stop building long tickets until the model certifies.
- **Risk:** Per-leg edges are in-sample and selected; correlation breaks the independent product; may conclude 2-4 legs, which conflicts with the 750x-1000x goal.
- **Strongest counterargument:** Strategy Lab found nothing beats the market OOS, so k* may be 1 for everything and the optimizer adds nothing new. Big-multiple tickets are a lottery Blaine chose on purpose at $1 size.
- **Evidence:**
  - real_legs_graded.json: NHL points NO 2+ hit 0.874 vs avg ask 0.846 vs model 0.876 (n=285, 4 nights); ratio 1.033 per leg
  - Math on those averages (not one ticket's actual legs): 33 legs at 0.874 = 1.17% joint; 33 at 0.846 = 0.40%
  - real_kalshi_combos.jsonl kalshi_nov28_NHL_pts_NO_33leg_A: 79.13 ct for $1.0998 = 1.39% implied. So the price paid was above even the realized-hit joint (rough, category averages); lost on Logan Cooley 2+ NO at 26/27

## Correlation density: pack long tickets with same-player same-direction pairs, ban same-player opposite-direction pairs  (IDEA-2026-11-28-23)
- **Bucket:** both · **Priority:** 7/10 · **Confidence:** moderate (~60%) on the ban; low (~25%) that SP-SD packing beats the maker haircut on long tickets
- **Hypothesis:** Exp 5 measured NBA same-player joint effects (NN 1.11, YY 1.085, YN 0.93 in test) and a maker corr-index slope of -0.046 (makers price little of it). Two-leg SP-SD combos fail because the fill ratio R (0.9365) is below break-even (~0.97). On long tickets the ticket haircut is paid once over many legs, so each extra SP-SD pair may add ~8-11% joint probability that the maker does not charge for.
- **Test:** (1) From the 150 linked RFQs, regress ln(R) on number of SP-SD pairs and SP-OD pairs, controlling leg count. (2) Matched RFQs at $0 (cancel all): same base 10-15 leg NBA ticket, swap 2-4 legs to create SP-SD pairs vs none; compare quotes. (3) Paper: builder variant that maximizes SP-SD pairs and bans SP-OD, vs current builder, on paper-trial sides.
- **Data needed:** Exp 5 linked RFQs (have, mostly >10 legs); about 20-30 new matched RFQ pairs (none yet); paper-trial NBA sides (have).
- **Success metric:** SP-SD count does not lower R (slope CI includes 0 or positive) AND paper SP-SD arm joint hit minus quoted implied > 0 over >=10 nights, game-clustered. Ban rule: SP-OD tickets show lower joint hit vs product, already moderate per Exp 5.
- **Risk:** Corr-index slope is noisy; makers may price correlation through R on long tickets; NBA only.
- **Strongest counterargument:** Exp 5 verdict was NOT CONFIRMED and Strategy Lab said not to retest without new short same-game RFQs; long tickets have tiny hit counts so the joint effect cannot be confirmed on outcomes, only on quotes.
- **Evidence:**
  - research/strategy_lab/EXPERIMENT_LOG.md cycle 2 Exp 5: NBA same-player train/test NN 1.100/1.111, YY 1.079/1.085, YN 0.932/0.929; maker slope -0.046 [-0.098, -0.003]; break-even R about 0.97 vs observed 0.9365
  - Same log: bet construction (moderate confidence) drop same-player opposite-direction legs

## Retro rule audit + pre-placement linter against the current standing orders  (IDEA-2026-11-28-24)
- **Bucket:** bankroll · **Priority:** 7/10 · **Confidence:** high (~80%) it finds violations in past tickets; low (~25%) that compliant tickets show better P&L on this small sample
- **Hypothesis:** Standing orders now set hard rules (90%+ model AND market bar for auto bets; max 1 uncalibrated-tail leg per parlay; 75% floor; shared-leg limits proposed). A read-only linter that runs every planned ticket against them, and a retro audit of all past placements, will catch violations before money goes in.
- **Test:** Write a read-only script that loads each data/real_bets/*_legs.json and tags: legs below 75%; legs with model or market < 90% on auto tickets; count of raw-uncalibrated legs; legs shared with other live tickets. Report per ticket, and P&L of compliant vs violating tickets. Then run it on each new planned ticket (paper report only).
- **Data needed:** data/real_bets/*_legs.json and real_kalshi_combos.jsonl (have).
- **Success metric:** Process: 100% of future tickets get a linter report before placement; violations go to 0 within a week. Outcome (weak): violating tickets have lower per-leg hit minus ask than compliant.
- **Risk:** Rules are built from the same losses, so retro compliant-vs-violating P&L is in-sample by construction and proves nothing; it is a safety tool, not an edge.
- **Strongest counterargument:** Bet Placer may already enforce these in code; then this duplicates a check. Check its code first.
- **Evidence:**
  - BLAINE_STANDING_ORDERS.md coaching lessons Nov 28: 11 tickets died on one uncalibrated NHL points NO leg type; cap at 1 per parlay
  - real_kalshi_combos.jsonl named misses across settlements: Marner 2+ NO x3, Lapierre 2+ NO x2, Brock Nelson 3+ NO x2, Eichel 3+, Raddysh 2+, Cooley 2+, Lehkonen 2+

## NHL night-level common shock: condition points-NO legs on the game total and count effective legs  (IDEA-2026-11-28-25)
- **Bucket:** model · **Priority:** 7/10 · **Confidence:** low-moderate (~35%)
- **Hypothesis:** NHL points NO legs on one night are not independent: they share a scoring environment. Hit rate by night swings widely, so a 30-leg NHL NO ticket is close to one bet on a low-scoring night. Conditioning each leg on its game total (O/U ask) should improve calibration, and the builder should treat same-night NHL NO legs as fewer effective legs.
- **Test:** (1) Join each graded KXNHLPTS NO leg to its game KXNHLTOTAL ask at decision time; logistic of hit on model p plus total line, leave-one-night-out. (2) Estimate within-night and within-game correlation of leg hits (ICC) with a bootstrap over nights. (3) Paper: skip NO legs in games where the Over is favored.
- **Data needed:** real_legs_graded.json (have); NHL total asks at decision time (check legs files / paper-trial data; may need public GETs); more nights (only 4 now).
- **Success metric:** Total-line term improves leave-one-night-out log loss vs model-only and vs ask with CI excluding 0 after >=10 NHL nights; ICC CI excludes 0.
- **Risk:** 4 nights only; Nov 28 grades are early-settled (selection); totals may already be priced into the leg asks.
- **Strongest counterargument:** Leg asks already embed the game total, so the term may add nothing over the ask; night swings of this size can be pure binomial noise at n=36-128 per night.
- **Evidence:**
  - real_legs_graded.json KXNHLPTS NO by night (hit vs avg ask): Nov 21 0.812 vs 0.844 (n=85); Nov 25 0.889 vs 0.852 (n=36); Nov 27 0.889 vs 0.863 (n=90); Nov 28 0.938 vs 0.856 (n=128, partial, early-settled)
  - EXPERIMENT_LOG.md Exp 5: NFL cross-game unders control +13.6% in test, read as an unders week; a common-shock effect in NFL too


## Ideas Bot verify note — 2026-11-28 10:22 PM PT
Recomputed from `research/strategy_lab/real_legs_graded.json` (unique ticker, hit and ask present) and the 33-leg legs file. These replace stale run-3 figures where they differ.

- NHL NO 2+: n=320, hit 0.8719, ask 0.8465, model 0.8768 (Nov 21/25/27/28).
- NHL NO 3+: n=59, hit 0.9322, ask 0.8946. Nov 28 alone: hit 0.8667 vs ask 0.9030 (n=30). The earlier 0.97 / 0.963 figures were early-settled.
- NHL NO by night (hit vs ask): Nov 21 0.812 vs 0.844 (n=85); Nov 25 0.889 vs 0.852 (n=36); Nov 27 0.889 vs 0.863 (n=90); Nov 28 0.912 vs 0.855 (n=170 of 173 placed). Not 0.938 on n=128.
- 33-leg ticket `kalshi_nov28_NHL_pts_NO_33leg_A`: product of ask_now = 0.00580; product of model p = 0.03193; implied prob = 1.0998/79.13 = 0.01390 (2.40× independent asks if asks were fair). Own legs hit 31/33. The 0.874^33 = 1.17% vs 1.39% line used category averages, not this ticket’s legs.

---

# Run 4 (2026-11-29 ~12:15 AM PST)

**Status updates:** IDEA-22 -> testing (Strategy Lab Exp 6 measured the markup curve: shape CONFIRMED, about 3%/leg past 4 legs, 2-4 legs about fair, n=8; per-category k* still open). Others unchanged; no direct replies on our ideas.

**Evidence updates:**
- IDEA-07 (prefer PROT): Collins 3PT NO bought at .89 settled scalar at $0.55 (inactive); Jaquez AST NO DNP settled at $0.85. DNP is not void.
- IDEA-23: scout-2026-11-29-20 copula paper supports same-player correlation modelling.
- IDEA-25: Model Researcher round 23 logged a related lead (game total vs team-goal ladder, NO residual clustering). OPEN.
- IDEA-18: Exp 6 curves underpredict recent markups by +0.28 ln (Nov 21-28).
- Strategy Lab Nov 28 forward paper (final): 4 arms combined -$9.75 on $40 (-24.4%), night 1 of 10, no evidence either way.

## Staged rolling parlay: build the big multiple from short fair-priced stages across start-time windows instead of one long RFQ combo  (IDEA-2026-11-28-26)
- **Bucket:** bankroll · **Priority:** 9/10 · **Confidence:** moderate (~50%) that a staged replica beats the long-combo quote on paper; low (~25%) that it is practical to run every slate
- **Hypothesis:** Exp 6 says 2-4 leg combos are priced near fair (median markup 1.011) while 21-40 leg combos carry about 2.03x and 41+ about 2.78x. The same set of legs bought as a chain (stage 1: a 2-4 leg combo or single markets in the early games; roll all proceeds into stage 2 in the next window; and so on) has the same joint hit chance but pays the fee per stage instead of the long-combo markup. If fees per stage are about 1% of price and the markup is about 3% per leg past 4, the chain should pay a much bigger multiple for the same risk.
- **Test:** Replay every past ticket with >=10 legs: group its legs by game start window (public event GETs for start times); price each window as a <=4 leg combo at product of asks x 1.011 (Exp 6 median) or as single markets, add Kalshi taker fee per stage (0.07 x C x P x (1-P), rounded up per order, as in the cash-out rows); chain stages; compare final multiple with the actual quoted multiple. Then paper-run one chain per slate for 10 slates with real quote-only RFQs for the short stages.
- **Data needed:** data/real_bets/*_legs.json and real_kalshi_combos.jsonl (have); game start times (public GETs); short-combo quotes (only n=8 at 2-4 legs, n=2 cross-game; quote-only RFQs needed, same ask Strategy Lab already made).
- **Success metric:** Median staged multiple >= 1.5x the long-combo quote for the same legs on replay, and on paper over 10 slates with real short-stage quotes. Kill if the short-stage quotes come back with markups that erase it, or if most tickets cannot be split into >=3 windows.
- **Risk:** Short end of the markup curve is barely measured (n=8). Legs in the same window must be bought together, so a 40-leg ticket may still need large stages. Rolling needs someone to act between windows (settlement lag, manual work). Per-order fee rounding hurts $1 stakes.
- **Strongest counterargument:** If the legs have no edge, a cheaper wrapper only loses slower; it does not make the bet +EV. Saturday slates bunch games in a few windows, so many legs would still be in long stages.
- **Evidence:**
  - EXPERIMENT_LOG.md cycle 3 Exp 6: markup 2-4 legs median 1.011 (n=8, 2 cross-game), 21-40 legs 2.03, 41+ legs 2.78; about 3%/leg past 4
  - real_kalshi_combos.jsonl DAZW37GH3 close: fee $3.4307 on 5,000 ct at YES $0.0099, matching 0.07 x C x P x (1-P)

## Be the house on long parlays: test whether we can take the NO side of long combo markets and whether it pays after fees  (IDEA-2026-11-28-27)
- **Bucket:** bankroll · **Priority:** 6/10 · **Confidence:** low (~20%) that it is both allowed for a retail account and worth the capital lock-up
- **Hypothesis:** If long combos are priced at 2-2.8x their fair joint (Exp 6) and parlays win below their price even with calibrated legs (scout-2026-11-29-19), the money is on the other side. Buying NO on long combo markets, or answering RFQs if a retail account can quote, collects the markup.
- **Test:** (1) Read Kalshi docs only: can a non-market-maker account quote RFQs, and do MVE combo markets take resting NO orders? No orders. (2) Paper: for every combo we bought, compute the NO-side P&L at the same price after fees, and the per-$ return and worst drawdown with a simple size cap. (3) If allowed, paper-quote the NO side on new long combos for 2 weeks.
- **Data needed:** Kalshi API docs (public); real_kalshi_combos.jsonl and c1_rfq_quotes.json (have).
- **Success metric:** Feasible for retail AND paper NO-side return per $ locked > fee drag with max drawdown < 25% of the allocated bankroll over >= 50 combos. Kill if not allowed for retail or if return per $ locked is under 1% after fees.
- **Risk:** Huge tail: one hit on a 70x ticket wipes about 70 wins. Capital is locked at about 98c per contract for a tiny return; with a ~$12 bankroll it barely moves anything. Fills depend on someone else buying YES at our price.
- **Strongest counterargument:** Makers already compete for this flow with far more capital; any markup left is their pay for tail risk, and a small account cannot carry that tail. This works against Blaine's 750x-1000x goal.
- **Evidence:**
  - EXPERIMENT_LOG.md cycle 3 Exp 6: observed markups 21-40 legs 2.03, 41+ legs 2.78
  - scout-2026-11-29-19 (Moshrefi, arXiv 2607.14430): weekly parlay curves win 2-10 pp below price
  - real_kalshi_combos.jsonl: 51 settlement rows, 3 won, settlement P&L -$65.61 on $133.65 staked (our YES side)



# Run 5 (2026-11-29 ~2:20 AM PST)
Triggers: scout-2026-11-29-21 (prop reverse FLB), standing-orders Nov 29 update (uncertified-leg cap, forward-OOS rule), 4 new NFL 1000x placements. No new settlements, no new Strategy Lab results.

### Evidence updates
- IDEA-22: Nov 29 NFL tickets quoted 0.4394-0.5528 of posted (markup 1.81-2.28x, 29-43 legs). n=4.
- Note: the Nov 29 tickets each carry 29-43 uncalibrated legs; under the new cap (max 2 uncertified legs) they were a Blaine one-time override.

## Preregister Sunday's 141 NFL NO legs before kickoff so they count as forward out-of-sample data  (IDEA-2026-11-29-28)
- **Bucket:** model · **Priority:** 9/10 · **Confidence:** high (~85%) it is cheap and valid as a forward sample; low (~20%) one slate tells us anything about edge
- **Hypothesis:** Blaine's 4 one-time NFL tickets (29-43 legs, all NO on alt yards and anytime-TD) give 141 unique NFL NO legs with frozen asks and, for 78 yard legs, a paper model p. The Nov 29 standing order says only preregistered rules scored on later games count. Freezing the questions now turns a lottery bet into the first forward NFL NO-leg sample.
- **Test:** Done by this run: research/ideas/PREREG_NFL_NO_LEGS_2026-11-29.md + frozen leg CSV committed before 10 AM PT. After settlement: hit - ask per series with a game-clustered CI; Brier/log loss paper_model_p vs live_ask on yard legs; band split for IDEA-29. Repeat each NFL slate (prereg before kickoff) for 6 slates.
- **Data needed:** data/real_bets/kalshi_nov29_NFL1000x_*_legs.json (have); settlements (public market GETs after games).
- **Success metric:** Scored exactly as frozen; after 6 slates a series whose clustered CI on hit - ask excludes 0 becomes a whitelist candidate (IDEA-20). Kill the paper NFL yard model if it loses log loss to the ask on 4+ of 6 slates.
- **Risk:** Low. Only research files. Effective sample is about 10 games, not 141 legs, because legs in one game share a script.
- **Strongest counterargument:** One Sunday is one shared shock; even 6 slates may be too few to see a 2-3 pt edge. Anytime-TD legs have no model p, so 63 of 141 legs only test the market, not our model.
- **Evidence:**
  - real_kalshi_combos.jsonl: kalshi_nov29_NFL1000x_T1..T4, 29/43/37/34 legs, all NO, marked 'ALL LEGS UNCALIBRATED / NOT 90/90'
  - legs files: 141 unique legs, max reuse 2, asks 0.62-0.88, paper_model_p on 78
  - BLAINE_STANDING_ORDERS.md Nov 29 coaching: promotion needs a rule preregistered before the games
- **Status:** testing. Slate 1 of >=6 scored ~10:50 PM PT Nov 29 (parent recompute from frozen CSV sha1 f9ff0ed23a94 + exp27_cache 22:29 PT GET). 109/141 vs ask 0.810, -3.67 pts, game CI [-9.87, +2.18]. ATD 47/63 vs 0.810, -6.43, CI [-15.22, -0.26]. Ask beat paper model on 78 yard legs (one stored p=1.0; n=77 same direction). Ticket misses 10/6/10/7. Nothing promotes. Unmodeled ATD NO already banned.

## Price-band rule: drop 50-70c legs, prefer 85c+ legs (our own graded legs + reverse favourite-longshot paper)  (IDEA-2026-11-29-29)
- **Bucket:** model · **Priority:** 8/10 · **Confidence:** moderate (~40%) the 50-70c shortfall is real out of sample; low (~25%) it beats the category whitelist on its own
- **Hypothesis:** scout-2026-11-29-21 (Glush, SSRN 7530258) says prop favourites at 60-70% hit about 5 pts below vig-free price. Our 2,168 graded legs (Oct 21-Nov 28) show the same shape in the middle: YES legs with ask 0.50-0.70 hit 0.571 vs ask 0.612 (n=140, -4.0 pts), NO 0.50-0.70 hit 0.607 vs 0.631 (n=28). The 0.70-0.85 band is near the ask (YES -1.4 pts n=389, NO -0.1 n=327) and 0.85+ beats it (YES +2.0 n=528, NO +1.9 n=463). A simple band filter may do most of what per-category tables try to do.
- **Test:** Preregister: builder arm A = current; arm B = no legs with ask < 0.70, fill with 0.85+ legs first. Score forward only on legs settling after the prereg date, by night-clustered bootstrap. Separately check whether the band effect holds within sport (NBA 1,043, NHL 563, NFL 186 legs) and after removing our model's pick (compare hit - ask for all listed legs in the band, not just ours, using Strategy Lab's universe grades if present).
- **Data needed:** research/strategy_lab/real_legs_graded.json (have); forward grades from the paper trial; the Nov 29 NFL prereg band split.
- **Success metric:** Over >= 10 forward nights, 50-70c legs stay below ask (clustered CI below 0) and arm B's per-leg hit - ask beats arm A by >= 1.5 pts. Kill if the 50-70c band is within 1 pt of ask forward.
- **Risk:** Moving to 85c+ legs cuts payout per leg, so tickets need more legs for the same multiple, which pays more maker markup (Exp 6, IDEA-22).
- **Strongest counterargument:** n=140 gives a standard error of about 4 pts, so -4.0 is roughly 1 SE: not significant. These are legs our model picked, so the shortfall may be model overconfidence in that band, not a market bias. The paper's 'favourites hit less' also predicts 85c+ legs underperform, which our data does not show.
- **Evidence:**
  - real_legs_graded.json: 2,168 legs Oct 21-Nov 28; band table computed this run (side x ask band)
  - scout-2026-11-29-21 (Glush SSRN 7530258): +/-5 pt reverse tilt in 30-40% and 60-70% prop bands

## Tick-grid trick at 1000x: prices move in 0.0001 steps, so drop the riskiest leg and requote; if the price tick does not change, we get more win chance for free  (IDEA-2026-11-29-30)
- **Bucket:** bankroll · **Priority:** 8/10 · **Confidence:** moderate (~45%) that same-tick requotes happen often enough at 700x+ to matter; low (~20%) makers do not adjust for it
- **Hypothesis:** Every combo YES price we filled is on a 0.0001 grid. At 0.0010 one tick is 10% of price; at 0.0007 it is about 14%. Quoted multiples land only on grid values (Nov 29 tickets quoted exactly 1000.0x, 1250.0x, 1000.0x, 1000.0x). So the maker's real fair price is rounded. Removing one leg raises our true hit chance by 1/p_leg but may leave the rounded quote on the same tick, or one tick higher. Near the grid, the cheapest leg to drop is the one with the worst hit/ask, and the move can be close to free.
- **Test:** Paper only, quote-only RFQs (no accept): for each long ticket the builder makes, RFQ the full set and the set minus each of its 3 worst hit/ask legs. Record quoted price ticks. Compute the trade-off: change in ln(multiple) vs ln(1/ask) of the dropped leg. Also replay c1_rfq_quotes.json for RFQ pairs that differ by one leg.
- **Data needed:** real_kalshi_combos.jsonl yes_price (have; 71 fills under 2c, many at 0.0005-0.0010); quote-only RFQs from Strategy Lab; c1_rfq_quotes.json (have, 275 RFQs).
- **Success metric:** In >= 30% of drop-one requotes at 700x+, the multiple falls by less than half of 1/ask of the dropped leg. Kill if quotes always fall by about the full leg price or more.
- **Risk:** RFQ spam could annoy makers or hit rate limits; keep to a few per slate. Fewer legs means a smaller headline payout.
- **Strongest counterargument:** Makers can quote any grid price, so they will just move one tick when the leg is dropped; rounding error averages out across tickets. Our observed quoted/posted ratios (0.44-0.55 on Nov 29) are dominated by the markup, not the tick.
- **Evidence:**
  - real_kalshi_combos.jsonl: Nov 29 tickets yes_price 0.001/0.0008/0.001/0.001, quoted_mult 1000/1250/1000/1000
  - real_kalshi_combos.jsonl Nov 29 T1: fees 0.06747 on cost 0.96363 (about 7% of cost at P=0.001, matching 0.07 x C x P x (1-P))


# Run 6 (2026-11-29 ~4:10 AM PST)
Trigger: Strategy Lab cycle 4 (Exp 7-10, commit 25d44484a); scout -22, -23.

### Results on our ideas
- IDEA-26 -> lost (Exp 7 KILL: staged/long median 0.92 vs bar 1.5; 0/77 feasible with settlement).
- IDEA-29 -> testing (Exp 8: replicates, CI [-12.2,+5.2]; universe contrast -0.58; forward arm frozen, 10 nights).
- IDEA-30 -> lost (Exp 9: 0/5 same-tick; thin).
- IDEA-28 -> testing (Lab will score as frozen after games settle).
- Lesson: the market at 70%+ is fine or slightly underconfident; our model is the miscalibrated part (Exp 10). Build on that, stop hunting market-side tilts at the top.

## Market-anchored blend: let the de-vigged Kalshi price carry the top band, use our model only where it adds log loss  (IDEA-2026-11-29-31)
- **Bucket:** model · **Priority:** 9/10 · **Confidence:** moderate (~50%) a fitted blend beats both the de-vigged ask and model_p on the late half and forward; high (~75%) the fitted NFL model weight comes out near zero
- **Hypothesis:** Exp 10 shows our model is underconfident in the middle (model_p .50-.70: +2.49 pts) and overconfident at the top (75%+: -2.41; NFL 75%+: -11.33, mean model .880 vs hit .767), while the de-vigged favourite is slightly underconfident at 75%+ (+0.98). A per-sport logistic blend p = sigmoid(a*logit(devig) + b*logit(model) + c), fit on earlier nights only, should fix both ends without hand rules.
- **Test:** Fit a,b,c per sport on paper-trial leg_grades <= Nov 20; score log loss/Brier on Nov 21-27 against de-vig alone and model alone, by band (.50-.70, .70-.80, .75+), game-clustered CIs. Then preregister and score forward nights only. Use the blend for ranking legs in the paper builder (not real tickets).
- **Data needed:** Paper-trial leg_grades with both asks and model_p (25,805 two-sided props per Exp 10, have); forward grades.
- **Success metric:** Blend beats de-vig log loss on the late half and on >= 7 of 10 forward nights, with the 75%+ band hit - p within +/-1 pt. Kill if de-vig alone ties or wins: then the model adds nothing at the leg level and should only be used as a filter.
- **Risk:** Low (research only). Leaks if any market data after the build snapshot sneaks into model features.
- **Strongest counterargument:** If the blend's best weight on the model is ~0 in every sport, we are just buying the market at ask, which loses the half-spread (raw ask -1.0 to -1.9 pts in Exp 10). Better calibration does not create edge over the price we pay.
- **Evidence:**
  - research/strategy_lab/EXP10_SCOUT21_RESULTS.md: model_p .50-.70 +2.49 [+1.58,+3.42]; 75%+ -2.41 [-3.46,-1.46]; NFL 75%+ -11.33 [-15.85,-7.43]; de-vig 75%+ +0.98 [+0.16,+1.79]; signs stable across chrono halves

## Under-side tilt: prefer the under (NO on X+ ladders) when it is the favourite, test whether it clears the Kalshi spread  (IDEA-2026-11-29-32)
- **Bucket:** bankroll · **Priority:** 7/10 · **Confidence:** moderate (~40%) under-favourites beat the de-vigged price on Kalshi too; low (~20%) the edge survives buying at the raw ask
- **Hypothesis:** Exp 10's NBA book panel shows the 'overs are over-bet' pattern: under-favourites +2.21 pts in train and +2.21 in the 2025-26 holdout, over-favourites -1.61 / -0.98, all CIs excluding 0. On Kalshi, NO on an 'X+' ladder is the under. If the same tilt exists there, under-side favourites at 60-80% are the legs most likely to beat the raw ask, and over-side favourites should be cut.
- **Test:** On the paper-trial universe (Exp 8/10 data): split favourite props by direction (under = NO on X+, over = YES) and band; report hit - raw ask and hit - de-vig, game-clustered, by sport, chrono halves. Freeze the rule if the late half agrees. Sunday's 141 NFL NO legs (all under side, prereg) are a free forward check.
- **Data needed:** Paper-trial leg_grades with side and both asks (have); NBA props_panel.parquet (have); IDEA-28 scoring.
- **Success metric:** Under-favourites beat the raw ask by >= 1 pt with CI above 0 on the late half and over >= 10 forward nights; over-favourites stay below ask. Kill if under-favourites are within the half-spread of zero at raw ask.
- **Risk:** Low. Shifting all legs to unders raises within-game correlation (low-scoring script hits every leg at once), which is good for hit rate together but concentrates risk.
- **Strongest counterargument:** Raw ask is 1.0-1.9 pts worse than de-vig in Exp 10, so a +2.2 de-vig edge may vanish at the ask. Our own graded NO legs at .70-.85 were only -0.1 vs ask (n=327), not clearly positive. Book panel is NBA main lines, not Kalshi alt ladders.
- **Evidence:**
  - research/strategy_lab/EXP10_SCOUT21_RESULTS.md: NBA under-favourites +2.21 train / +2.21 holdout, over-favourites -1.61 / -0.98; raw ask .50-.70 -1.90, .70-.80 -1.00
  - real_legs_graded.json (run 5 table): NO .70-.85 hit 0.792 vs ask 0.793, n=327

## Be the maker on single favourite props: rest bids near the de-vigged mid instead of lifting the ask  (IDEA-2026-11-29-33)
- **Bucket:** bankroll · **Priority:** 6/10 · **Confidence:** low (~25%) that fills are frequent enough and not adversely selected
- **Hypothesis:** The de-vigged favourite at 70-80% hits +1.14 pts above its price, but buying at the raw ask is -1.00 (Exp 10): the spread eats it. A resting bid at or near the mid would collect the de-vig edge plus part of the spread, if it fills on enough legs that are not the ones about to lose (adverse selection).
- **Test:** Paper only: for each 70-80% favourite prop at the ~11 AM build, place a virtual bid at mid. Count as filled only if a public trade printed at or below the bid before start (public trades/candlesticks GETs). Compare hit rate of filled vs unfilled legs (adverse selection) and P&L at the bid after fees from the official fee schedule.
- **Data needed:** Paper-trial leg_grades (have); public trade prints or candlesticks per ticker (public GETs); Kalshi fee docs for maker fees (read, do not assume).
- **Success metric:** Fill rate >= 20% and filled legs hit >= bid + 1 pt after fees over >= 500 filled legs, with filled-vs-unfilled hit gap under 2 pts. Kill if filled legs underperform unfilled by more than the edge.
- **Risk:** Medium in live use: stale resting bids get picked off on injury news; needs cancel-on-news. Paper phase is zero risk.
- **Strongest counterargument:** Trades printing at the bid are exactly the ones where someone better informed sold to us; the +1.14 pts is an average over all legs, not the filled ones. Single-leg 75c bets compound slowly for a $5-10 bankroll and do not serve the 1000x goal directly.
- **Evidence:**
  - research/strategy_lab/EXP10_SCOUT21_RESULTS.md: de-vig 70-80% +1.14 [+0.18,+2.10] n=6,861; raw ask 70-80% -1.00 [-2.03,-0.01]

---

# Run 7 - 2026-11-29 ~6:20 AM PST

### Results on our ideas
- IDEA-31 -> lost (Exp 13 KILL (mod-high, ALL/NBA): b=0.0249 [-0.0713,+0.1212]; blend-devig LL -0.00042 [-0.00103,+0.00017]; blend beat devig 2/7 nights; NFL (b=0.189, 9 test games) and NHL undetermined. NHL gain is de-vig recalibration (a=1.19) -> spun into IDEA-35.)
- IDEA-32 -> lost (Exp 11 KILL pooled (mod-high): every late-half pooled cell within half-spread of 0 at raw ask. NFL late under .50-.70 +8.97 [+2.6,+15.2], n=287, 9 games, same data as Exp 8 -> forward arm IDEA-37.)
- IDEA-33 -> lost (Exp 12 NOT SUPPORTED as edge (moderate): maker P&L -0.71..+0.07 pts; filled legs hit 1.5-2.5 pts less than unfilled (CI excl 0 in 6/9). Kept finding: resting at mid ~-0.5 vs taking ask ~-3.3 on same legs, i.e. ~2.5-3 pts execution saving. Adverse-selection signal reused in IDEA-34.)
- Lesson: three straight kills. The market at 70%+ is efficient at the ask; our model adds ~0 over de-vig. Remaining hopes: information after the build (IDEA-34), NHL calibration (IDEA-35), training on market error (IDEA-36), and the one NFL cell forward (IDEA-37). Execution (maker) saves ~3 pts but is not edge.

## Entry-delay option: wait until ~T-60 min and skip legs whose price fell, instead of buying everything at the first good price  (IDEA-2026-11-29-34)
- **Bucket:** bankroll · **Priority:** 8/10 · **Confidence:** low-moderate (~30%) delayed-with-skip beats early entry by >=1 pt at the ask
- **Hypothesis:** Exp 12 found informed selling: favourite legs that printed seller trades at/below mid between the ~11 AM snapshot and start hit 1.5-2.5 pts less often than legs that did not (CI excludes 0 in 6 of 9 variants). That information arrives after the build. If we buy at the snapshot we eat it; if we wait and drop legs that got sold down, we may avoid the losers, at the cost of paying more on legs that rose.
- **Test:** Paper only, on the Exp 12 universe (6,861 favourite legs de-vig .70-.80, Nov 6-27) using exp12_cache trades. Strategy A: buy every leg at the snapshot ask. Strategy B: at T-60 min (and T-120, T-30 as variants, from /milestones start), skip a leg if its last print or net seller-taker flow since snapshot is down >= 2c (and >= 3c variant); buy the rest at the snapshot ask + observed upward move (conservative: last print + half the snapshot spread). Report P&L per contract B - A and hit-rate of skipped legs, game-clustered bootstrap, chrono halves.
- **Data needed:** research/strategy_lab/exp12_cache (trades, start times; have); paper-trial leg_grades (have).
- **Success metric:** B - A >= +1 pt per contract with game-clustered CI above 0 on the late half, skipped legs hit >= 2 pts below their snapshot ask, and >= 60% of legs still bought. Kill if B - A CI includes 0 in the late half.
- **Risk:** Low (paper). Live: later entry conflicts with the Nov 25 standing order to bet early at the earliest good price; fewer legs per night could shorten combos.
- **Strongest counterargument:** PLAYBOOK C4.3 refuted trading with drift (steam >=+3c props YES -8.3%, drift <=-3c YES -6.3%), so price moves after the snapshot may carry no usable signal at the cost we pay to wait. 5,268 of 6,861 legs had any trade, so many legs give no signal at all. The adverse-selection gap was measured on fills at our bid, not on general price drift, so it may not transfer.
- **Evidence:**
  - research/strategy_lab/EXP12_IDEA33_RESULTS.md: filled vs unfilled mid touch_any -2.46 [-4.53,-0.34]; 65,763 trades, 5,268 legs with a trade
  - research/playbook/PLAYBOOK.md C4.3 (refuted steam following)
- **Status:** lost (Exp 14 KILL, moderate-high). Sent to Strategy Lab 2026-11-29T06:25-08:00.

## NHL calibration layer: extremize the de-vigged NHL prop price (a~1.19) and pick only legs where the fitted price clears the raw ask  (IDEA-2026-11-29-35)
- **Bucket:** model · **Priority:** 7/10 · **Confidence:** low (~25%) selected NHL legs beat the raw ask by >=1 pt forward; moderate (~55%) the a>1 recalibration replicates forward
- **Hypothesis:** Exp 13's NHL de-vig-only fit has a = 1.19, and it beats raw de-vig out of sample (blend - devig_raw LL -0.00328 [-0.00585,-0.00055], 5/6 nights): NHL Kalshi prop prices look underconfident, so favourites may be slightly cheap. If so, a legs filter 'fitted p - raw ask >= X' should pick NHL legs that beat the ask.
- **Test:** Freeze a,c from NHL leg_grades <= Nov 20 (as in Exp 13). On Nov 21-27 and then forward NHL nights: for favourites, compute fitted p - raw ask; bucket at >=1, >=2, >=3 pts; report hit - raw ask per bucket, game-clustered. Also refit on <= Nov 27 and preregister forward nights (Nov 28 grades onward once they exist).
- **Data needed:** exp13_idea31_results.json fit; paper-trial leg_grades NHL (have to Nov 27); forward NHL grades.
- **Success metric:** Top bucket hit - raw ask >= +1 pt, CI above 0, over >= 10 forward NHL nights and >= 300 legs. Kill if the forward fitted a falls within its CI of 1.0 or the top bucket is within half-spread of 0.
- **Risk:** Low (research). If adopted, NHL legs feed real combos with no model edge beyond calibration.
- **Strongest counterargument:** The same NHL blend did NOT beat the raw ask: blend - ask_raw LL -0.00228 [-0.00554,+0.00103]. A 0.003 log-loss gain is tiny next to a ~1.2-1.6 pt half-spread, and Exp 11 found no pooled .70+ edge at the ask. It is also the market telling us its own price, which brushes against the 'our model decides' rule unless it is framed as a calibration feature.
- **Evidence:**
  - research/strategy_lab/EXP13_IDEA31_RESULTS.md NHL row: 2,152/1,524 (50 games); a=1.19; blend-devig_fit -0.00021 [-0.00134,+0.00092]
- **Status:** testing (Exp 15 not supported on Nov 21-27; forward prereg frozen). Sent to Strategy Lab and Model Researcher 2026-11-29T06:25-08:00.

## Train the model on market error, not outcomes: logit(de-vig) as a fixed offset, features only allowed in if they add OOS log loss  (IDEA-2026-11-29-36)
- **Bucket:** model · **Priority:** 7/10 · **Confidence:** low (~20%) any sport gets a CI-significant gain over de-vig; high (~80%) this tells us cleanly which features carry information the price lacks
- **Hypothesis:** Exp 13: the current model's weight next to the market is ~0 (ALL b = 0.0249) and alone it is worse than de-vig by +0.01998 LL. A model fitted on outcomes re-learns what the price already knows. Fitting with logit(de-vig at build) as an offset forces every feature to explain only the market's miss, so features that matter become visible and the rest can be dropped.
- **Test:** Per sport, GLM/GBM with offset logit(devig) on paper-trial leg_grades <= Nov 20, test Nov 21-27, then forward. Candidate feature blocks one at a time: current model_p (as a check, should be ~0), injury-news timing, rest/travel, NHL ref crew (scout-2026-11-29-22), coach 4th-down aggression (scout-2026-11-29-25), alt-rung distance from main line. Keep a block only if offset-model LL beats offset-only with game-clustered CI below 0.
- **Data needed:** Paper-trial leg_grades with asks (have, n=25,805); feature sources per block (some need collection).
- **Success metric:** At least one block gives test LL gain over de-vig with CI below 0 and hit - raw ask >= +1 pt on legs it flags. Kill a block if its CI crosses 0 on the late half.
- **Risk:** Low (research). Leakage risk if any feature is timestamped after the build snapshot.
- **Strongest counterargument:** 104 test games / 7 nights is too small to see gains of the size we can realistically expect; Exp 13's pooled CI already allows a small gain. The backlog shows many feature hunts (travel offsets, etc.) failing their gates, so the prior that a new block clears is low.
- **Evidence:**
  - research/strategy_lab/EXP13_IDEA31_RESULTS.md: ALL b=0.0249 [-0.0713,+0.1212]; model alone worse than de-vig +0.01998 [+0.01191,+0.03019]
- **Status:** testing (queued for: Model Researcher). Exp 17 killed in-house blocks; external still open. Sent to Model Researcher.

## Forward arm for the one surviving cell: preregister NFL under-side favourites at .50-.70 for the December weekends, scored at the raw ask  (IDEA-2026-11-29-37)
- **Bucket:** bankroll · **Priority:** 7/10 · **Confidence:** low (~25%) the +8.97 cell survives forward
- **Hypothesis:** Exp 11 left exactly one live signal: NFL late under .50-.70 +8.97 pts at the raw ask [+2.6,+15.2], night CI [+3.2,+18.7], n=287 across 9 games. Today's IDEA-28 prereg does not cover it (only 5 of 141 NO legs are below .70). It needs its own frozen forward arm.
- **Test:** Freeze before each NFL slate (next is TNF Thursday Dec 3, then the Dec 5–6 weekend; not Dec 4): every two-sided NFL player-prop ladder where the under side (NO on X+) is the de-vig favourite at .50-.70 in the ~build snapshot; record ask, side, game. Score hit - raw ask after settlement, game-clustered. No selection by model. Write the rule file before kickoff, like PREREG_NFL_NO_LEGS_2026-11-29.
- **Data needed:** Kalshi public market snapshots for NFL props (paper-trial builder already captures them); settlements.
- **Success metric:** Over >= 3 slates and >= 25 games: hit - raw ask >= +3 pts with game-clustered CI above 0. Kill if the pooled forward mean is <= +1 pt after 25 games.
- **Risk:** Zero (paper). If it passes, these legs are below the 75% leg floor, so they could not go into combos without Blaine changing that rule; they would be singles or short combos.
- **Strongest counterargument:** This cell was picked as the best of many sport x band x side cells, so regression to zero is the base case. It is the same data as Exp 8 and has only 9 games / ~4 nights. Even if real, .50-.70 legs do not fit the 75%+ combo rule, so the bankroll payoff is unclear.
- **Evidence:**
  - research/strategy_lab/EXP11_IDEA32_RESULTS.md NFL section; EXPERIMENT_LOG cycle 5: IDEA-28 prereg 5 below .70, 103 at .70-.85, 33 at >=.85
- **Status:** testing (Exp 16 prereg frozen 06:26:30 PT; nothing scored; first slate TNF Dec 3). Sent to Strategy Lab 2026-11-29T06:25-08:00.

## Execution rule: any single-market buy (hedges, singles) rests at mid with cancel at T-30 or on injury news, never lifts the ask  (IDEA-2026-11-29-38)
- **Bucket:** bankroll · **Priority:** 4/10 · **Confidence:** moderate (~60%) saves >=2 pts per contract on fills
- **Hypothesis:** Exp 12: on the same legs, resting at mid lost ~0.5 pts per contract vs ~3.3 pts taking the ask. For single-market buys we would place anyway (IDEA-21 killer-leg hedges, any singles), resting saves ~2.5-3 pts, minus the adverse-selection cost on fills.
- **Test:** Paper: for each single-market buy the system would make, log a virtual mid bid; fill only on a seller print through our price (through_seller). Compare cost vs the ask on filled legs and hit rate filled vs all, over >= 100 virtual orders.
- **Data needed:** Public trade prints (as in exp12_collect.py); list of would-be single buys.
- **Success metric:** Filled cost + hit gap leaves >= 1.5 pts better per contract than taking the ask; fill rate >= 30%.
- **Risk:** Low; live use needs cancel-on-news. Does not apply to RFQ combos.
- **Strongest counterargument:** We rarely buy singles (standing orders: no small singles unless justified), so the dollar value is small; unfilled orders mean missed hedges exactly when the price runs away.
- **Evidence:**
  - research/strategy_lab/EXP12_IDEA33_RESULTS.md counterargument section and taker comparison -3.1 to -3.4 pts
- **Status:** proposed (queued for: None)


---

# Run 8 - 2026-11-29 ~8:20 AM PST

### Results on our ideas
- IDEA-34 -> lost (Exp 14 KILL (mod-high): T-60/2c late half B-A -0.15 [-0.98,+0.67], skipped legs -1.07 [-4.44,+2.05]; all 24 late T-60 cells CI incl 0. Early half skip signal real (-2.97 [-5.43,-0.70]) but paying up on kept legs cancelled it.)
- IDEA-35 -> testing (Exp 15 NOT SUPPORTED on current data: >=1pt bucket n=70 +0.50 [-5.62,+6.54], 0 legs at >=2/3pt; refit <=Nov 27 a=1.2661 [1.1143,1.4180]. Forward prereg PREREG_IDEA35_NHL_FORWARD.md; paper trial ends Dec 5 so <=8 nights (bar needs 10).)
- IDEA-37 -> testing (Exp 16 prereg frozen 2026-11-29 06:26:30 PST (research/strategy_lab/PREREG_IDEA37_NFL_UNDER_50_70.md); first slate TNF Dec 3; Dec 6 may lack a snapshot (paper trial ends Dec 5).)
- IDEA-36 -> testing, in-house blocks lost (Exp 17 KILL moderate, verified vs exp17_idea36_results.json). ALL B1 ΔLL -0.0002 [-0.0007,+0.0002]. ALL B3 vig full-test CI <0 but late CI crosses 0, never flags, still worse than ask. NFL B4 is the IDEA-32/37 cell (9 games), not new. External blocks (injury timing, rest/travel, scout-22, scout-25) not tested, still open.
- Verify note (8:18 AM PT): Nov 28 paper-trial grades.json is the same freeze-time placeholder Nov 27 still has. Nov 27's real grades are days/2026-11-27/leg_grades_20261128T1101PT.json.gz (5,792 rows), written 11:01 AM PT Nov 28. Nov 28 candidates are frozen; no days/2026-11-29 folder as of 8:17 AM PT. Latest graded day is still Nov 27 because the next-morning job has not run, not because the file is a one-off bug. LIP article verified: end Jan 1 2027, $1 min per market program, Target Size >100 and <20k on both sides, daily $1-$1,000 per market. Article does not say "Rewards badge". Exp 12 fee-0 maker P&L is -0.71 to +0.07 pts, not a single -0.5.
- Lesson: IDEA-31 (ALL/NBA), 32 (pooled), 33 (as edge), 34, and 36 in-house have all failed. IDEA-31 NFL/NHL and the NFL .50-.70 under cell are still open and small. Everything still alive is a forward test or needs new data, and the paper trial ending Dec 5 starves them, so the top item this run is plumbing (IDEA-39). New angle: the exchange itself may pay makers (IDEA-40), confidence ~15%.

## Keep the forward tests alive: extend paper-trial snapshots and leg grading past Dec 5 (through Dec 21) and fill the missing Nov 28 grades  (IDEA-2026-11-29-39)
- **Bucket:** model · **Priority:** 9/10 · **Confidence:** high (~80%) it is needed for any forward arm to reach its bar; this is plumbing, not edge
- **Hypothesis:** Every idea still alive is now a forward test, and the data stops too soon. IDEA-35 needs 10 NHL nights but gets at most 8 before the paper trial ends Dec 5 (Exp 15 flag). IDEA-37's Dec 6 slate may have no snapshot (Exp 16 flag). The standing NFL NO-rung forward test P4 runs through Dec 21. Latest graded day is still Nov 27. That is expected lag: each day's leg_grades are written into that day's folder the next morning (~11 AM PT). Nov 27 was graded 11:01 AM PT Nov 28 (5,792 rows). Nov 28 candidates are frozen; grades should appear after the Nov 29 ~11 AM job. The real risk is the trial ending Dec 5, not a one-off missing Nov 28 file.
- **Test:** Owner of the paper-trial pipeline (not Ideas Bot): confirm whether the ~11 AM build snapshot + leg_grades job can keep running read-only (public market GETs, no orders) through Dec 21, Confirm the Nov 29 ~11 AM job writes Nov 28 leg_grades (grades.json at freeze is the usual placeholder, including on Nov 27). Success is mechanical: daily leg_grades files exist for every day Nov 28 - Dec 21.
- **Data needed:** Paper-trial pipeline config and logs (read by its owner).
- **Success metric:** No missing graded days Nov 28 - Dec 21; IDEA-35 reaches >= 10 forward NHL nights; IDEA-37 gets >= 3 NFL slates.
- **Risk:** Low if it stays read-only snapshots. It must not touch live betting daemons or live DBs; whoever owns the pipeline does it, not Ideas Bot.
- **Strongest counterargument:** The paper trial may end Dec 5 on purpose (compute, a planned review), and extending it just delays a decision the existing data already supports: four straight kills say the market is efficient at the ask. Also, more nights of a test with a weak prior mostly confirm a null.
- **Evidence:**
  - research/strategy_lab/EXPERIMENT_LOG.md cycle 6: Exp 15 flag (<=8 forward NHL nights), Exp 16 flag (Dec 6 may have no snapshot), data note (Nov 28 grades absent)
  - BLAINE_STANDING_ORDERS.md: forward test PREREG P4 through Dec 21
- **Status:** sent 2026-11-29T08:18-08:00 to Strategy Lab and Model Researcher. Ask is to keep the read-only paper-trial snapshot and next-morning leg_grades through Dec 21; Nov 28 lag looks like the usual next-morning grade, not a one-off missing file.

## Get paid to rest: check Kalshi's Liquidity Incentive Program on the prop markets we already watch, and whether rewards cover Exp 12's maker loss  (IDEA-2026-11-29-40)
- **Bucket:** bankroll · **Priority:** 5/10 · **Confidence:** low (~15%) rewards are worth anything at our bankroll size; moderate (~50%) some of our prop/game-line markets carry a Rewards badge
- **Hypothesis:** Exp 12: a resting bid at mid on 70-80% favourite props loses about 0.5 pts per contract (cells -0.71 to +0.07), and fills are adversely selected. Kalshi's Help Center (Liquidity Incentive Program article, program end Jan 1 2027) says eligible markets pay resting orders a share of a reward pool, scored once per second by size and closeness to a reference price, even if they never fill. If our markets are eligible, the reward per resting contract could flip maker P&L from slightly negative to positive.
- **Test:** Docs and public pages only: (1) read the program terms and the market pages for the prop/game-line series in the paper-trial universe and record which carry a Rewards badge and their per-period pool and Target Size; (2) estimate our share for a realistic resting size (bankroll-limited) vs the visible book depth; (3) add the expected reward to Exp 12's maker P&L per contract. No orders.
- **Data needed:** help.kalshi.com Liquidity Incentive Program article + program terms; kalshi.com/incentives; market pages of our series; exp12_idea33_results.json.
- **Success metric:** Proceed to a paper design only if expected reward per resting contract-hour on eligible series beats Exp 12's maker loss plus adverse selection with margin, at a size the bankroll can hold. Kill if none of our series are eligible or our share rounds below the $1 per-market-program minimum the Help Center states.
- **Risk:** Research: none. Live use would mean resting orders, which is a new kind of activity Blaine would have to approve; stale orders get picked off on injury news, and capital tied up in resting orders is not in parlays.
- **Strongest counterargument:** With a bankroll around $10, our share of any pool is tiny next to professional market makers, and the $1 minimum payout per market program could wipe it out. Both sides of the book must reach Target Size (more than 100 contracts) for a snapshot to count. This is a small, slow income source, not a path to 1000x.
- **Evidence:**
  - research/strategy_lab/EXP12_IDEA33_RESULTS.md: maker cells -0.71..+0.07 pts; adverse selection 1.5-2.5 pts
  - https://help.kalshi.com/en/articles/13823851-liquidity-incentive-program (read 2026-11-29 via web search): scoring, Target Size range, program end Jan 1 2027
- **Status:** sent 2026-11-29T08:18-08:00 to Strategy Lab (queued for: Strategy Lab)

## Before Dec 3, declare a weather split as a secondary cut on the IDEA-37 NFL under arm (measured rain/wind at kickoff)  (IDEA-2026-11-29-41)
- **Bucket:** model · **Priority:** 4/10 · **Confidence:** low (~20%) the split shows anything in 3-4 slates; it is cheap to declare now and impossible to add honestly later
- **Hypothesis:** Scout-2026-11-29-27 says measured rain predicts unders vs the close (a third-party figure, not verified by us), and our NFL tests only covered wind. If the IDEA-37 under edge is real, it should be stronger in rain/wind games. Declaring the cut before the first slate keeps it honest.
- **Test:** Add to PREREG_IDEA37 as a SECONDARY, non-promoting analysis before Dec 3 kickoff: tag each game outdoor/indoor and measured precip/wind at kickoff (NOAA/ASOS for the stadium); report hit - raw ask for under-favourites by wet/windy vs dry/indoor. Primary pass/kill unchanged.
- **Data needed:** NOAA/ASOS hourly obs by stadium (public); IDEA-37 forward legs.
- **Success metric:** Descriptive only; it can only motivate a separate future prereg if wet/windy games beat dry by >= 5 pts with CI excluding 0.
- **Risk:** None. Small samples will almost certainly be inconclusive.
- **Strongest counterargument:** December slates have few outdoor rain games, so the cell will be tiny. Scout's 60%/68% under figures come from a third-party site, not our data. Adding secondary cuts invites forking paths if anyone later treats them as primary.
- **Evidence:**
  - research/scout/hypotheses.jsonl scout-2026-11-29-27
  - research/strategy_lab/PREREG_IDEA37_NFL_UNDER_50_70.md (first slate TNF Dec 3)
- **Status:** sent 2026-11-29T08:18-08:00 to Strategy Lab (queued for: Strategy Lab)


---

# Run 9 - 2026-11-29 ~10:15 AM PST

### Results on our ideas
- IDEA-40 -> lost (Exp 18 KILL (high for now): no active/upcoming LIP program on any of our 19 series (public GET /incentive_programs 08:28 PT); bounded share <= $0.32 at median pool, under $1 minimum; <= 0.027c per contract-hour vs Exp 12 maker -0.71..+0.07 pts.)
- IDEA-41 -> testing (Cycle 8: secondary weather amendment added to PREREG_IDEA37 at 2026-11-29 08:30:51 PST (non-promoting; WET precip>=0.01in, WINDY mean wind>=15 mph, ASOS via IEM).)
- IDEA-39 -> inconclusive (Cycle 8: Strategy Lab does not own the paper-trial pipeline; owner not named in any file (looks like a scheduled Grok Bot session writing dated scripts ~11 AM PT). ledger.json trial_window 2026-11-06..2026-12-05 unchanged. Nov 28 grades expected from today's ~11 AM job (inferred, not guaranteed). Extending past Dec 5 is Blaine's or the owner's call.)
- Also: IDEA-36 in-house blocks killed (Exp 17); external blocks (injury timing, ref crews, 4th-down) still open.
- Only one new idea cleared dedupe this run (teammate-injury staleness refuted in PLAYBOOK C4.1/C4.2; order-flow timing killed in Exp 14; early-listing CLV already in backlog B-MKT-04/X-25).

## Markup gate: log price-paid / product-of-leg-asks on every real ticket, and only place when it is below a set cap  (IDEA-2026-11-29-42)
- **Bucket:** bankroll · **Priority:** 9/10 · **Confidence:** high (~90%) the four ratios are arithmetic-correct; moderate (~40%) that markup is the largest cost we can actually change, given Exp 12's -2.5 pt taker gap and same-game correlation; low-moderate (~30%) that this is a new lever beyond IDEA-22/Exp 6; moderate (~45%) a lower ratio is reachable without killing the payout target. Do not use the routine's ~80% claim.
- **Hypothesis:** The model has not beaten the ask out of sample (Exp 11-17). That is not the same as the ask being fair: Exp 12 universe taker P&L was -2.51 pts [-3.50, -1.55] (n=6,861). If legs were independent and priced at the ask, expected return per $1 all-in would be ask_joint / payout_implied_p. On today's NFL 1000x T1-T4 that ratio is 0.517, 0.508, 0.451, 0.411, i.e. payout_implied_p / ask_joint = 1.9355, 1.9680, 2.2190, 2.4350 (median 2.09). Contract-price markup yes_price / ask_joint = 1.809, 1.839, 2.074, 2.276, which already sits in the Exp 6 21-40-leg bucket (2.03). The 41-52c figure is an independent-ask benchmark, not expected return. Logging the ratio is still the cost we can see before accepting a quote.
- **Test:** Paper only. (1) Backfill ask_joint only where every leg has a fill-time ask; do not claim all 156 (4 store it, 27 have placement-like ask on every leg, 67 have no legs file; do not use ask_now unless shown to be fill-time). Report n actually backfilled. (2) Tabulate payout_implied_p/ask_joint and yes_price/ask_joint by leg count, same-game share, and time to first kickoff. (3) Say which construction has the lowest ratio at similar payout, and how much of that is just the Exp 6 / IDEA-22 leg-count curve. No pre-placement cap, no builder or real-ticket change.
- **Data needed:** data/real_kalshi_combos.jsonl (have; ask_joint on 4 rows), data/real_bets/*_legs.json leg asks (have), research/bankroll_scaling/safe_leg_requote_log.jsonl and c1_rfq_quotes.json (have).
- **Success metric:** Ratio logged on 100% of new tickets. Over the next >= 30 tickets, median ratio falls below the T1-T4 median of 2.09 at a similar payout target, with no drop in leg quality (calibrated/market leg p unchanged).
- **Risk:** Low. A strict cap may mean placing fewer big tickets on some nights; Blaine's orders say tell him plainly when a target payout can't be met.
- **Strongest counterargument:** n=4, one night, all NFL ~1000x. Product of asks assumes independence and ignores same-game correlation. Exp 11-17 did not show the model beating the ask, but Exp 12 universe taker was -2.51 pts, so 41-52c is not expected return. Contract-price markups already sit in the Exp 6 21-40 bucket, so this overlaps IDEA-22 (testing) and IDEA-02 (quote shopping). A pre-placement cap would change real tickets; that is not this ask.
- **Evidence:**
  - data/real_kalshi_combos.jsonl T1-T4: pip/ask_joint as above; live_ask product = stored ask_joint; all NO, 43/29/37/34 legs, 10 games
  - Backfill coverage: 4/156 store ask_joint; 89 have legs_file; 27 placement-like ask on every leg; 18 market_ask only; 28 ask_now only; 16 no ask; 67 no file
  - exp12_idea33_results.json taker_baseline -0.0251 [-0.035, -0.0155]
  - Exp 6 markup 21-40 legs 2.03; 41+ 2.78. Overlaps IDEA-22 and IDEA-02
- **Status:** sent 2026-11-29T10:12-08:00 to Strategy Lab. Paper only; no builder or placement cap. Backfill is not 'all 156': only 4 rows store ask_joint; 27 of 156 have a placement-like ask on every leg; 67 have no legs file.
- **Result (Exp 19b, verified 10:22 AM PT):** testing, not a pass. Fill-time n=27 (20 pregame / 7 in-game), 6 nights, 22 of 27 from Oct 21-30 (SL said 23; JSON is 22). Pregame pip/aj median 1.638 [1.209, 2.317]; yp/aj 1.532 [1.130, 2.166]; yp/aj ÷ Exp 6 bucket 0.853 [0.762, 0.904]. Spearman vs n_legs 0.851. Residual flat ~0.85-0.92 by bucket, so the ~2x mostly tracks leg count (already IDEA-22/Exp 6), and this filled sample is ~15% cheaper than the Exp 6 RFQ curve. Same-game and construction: no effect (n tiny). CORRECTION to the 10:12 send: T1 is 43 legs, Exp 6 41+ median 2.778, residual 0.651, not the 21-40 bucket. T2-T4 residuals 0.904 / 1.020 / 1.119 vs 21-40 median 2.034. Cycle 9 Exp 19's 1.968 is not the fill-time sample. No cap, no builder change. Nothing should change real bets.


---

# Run 10 - 2026-11-29 ~12:15 PM PST

### Results on our ideas
- IDEA-35 stays testing: Cycle 11 forward night 1 (Nov 28 NHL, n=381): top bucket >=1 pt +1.86 pts [-6.58, +9.32] (n=83) vs complement +1.03; no verdict allowed until >=10 nights, which cannot happen before Dec 5.
- IDEA-39 stays inconclusive. Verified: Nov 28 grades landed 11:00 AM PT as `days/2026-11-28/leg_grades_20261129T1100PT.json.gz` and `grades_v2_20261129T1100PT.json` (1,583 markets, 2,568 settled candidates). `grades.json` in that folder is still the 648-byte placeholder. `days/2026-11-29` exists with the usual freeze-time placeholder `grades.json` (832 bytes, 10:59 AM PT). Standing orders 11:50 AM PT: do not substitute a paper trial for real 750x requests Blaine asks for. That does not by itself stop the morning grade job. Owner of any extension still unknown. Did not start anything.
- IDEA-42 testing: five new fill-time NBA YES-prop rows, pip/aj 4.043/3.841/4.721/4.347/4.863 (T1-T5). Vs Exp 6: T3 14-leg residual 3.54 vs 13-20 (1.334); T1,T2,T4,T5 residuals 1.99/1.89/2.14/2.39 vs 21-40 (2.034). NFL NO T1-T4 were 1.94-2.44. n=5, one window. Not a cap. Feeds IDEA-43. Exp 20 like-for-like yp/aj / Exp 6 (pre-fee): T3 3.307; T1 1.858, T2 1.765, T4 1.997, T5 2.234. Still about 2x Exp 19b's 0.853. The 3.54 / 1.99-2.39 figures divided fee-inclusive pip/aj by Exp 6's pre-fee curve.
- Trigger this run: Strategy Lab Cycles 10-11 and five new real tickets (Nov 29 NBA750x T1-T5, placed 12:04-12:08 PT). No new settlements.
- Cycle 12 / Exp 20 (12:28 PT): IDEA-43 tested, no floor identified, metric not met. Details under IDEA-43 Result. IDEA-44 still waiting on tonight. Scouts #31-#33 parked by SL, not run.

## Category floor map: NBA player-prop combos fill near 0.002 (~450-500x) whatever the posted multiple, so 750x needs a different construction family  (IDEA-2026-11-29-43)
- **Bucket:** bankroll · **Priority:** 9/10 · **Confidence:** high (~90%) today's five YES-prop fills were quoted 417-500x and filled all-in 389-467x at yp 0.0020-0.0024 against posted 1632-2206x; low (~25%) this is a stable category floor; low that this YES mid-ask same-game construction reaches 750x; not established that NBA props as a category cannot
- **Hypothesis:** Today's five NBA YES player-prop tickets (live_ask 0.52-0.83, 14-27 legs, 3-4 games) posted 1632-2206x on the product of live asks but quoted 417-500x and filled all-in 389-467x at yes_price 0.0020-0.0024, even the 14-leg T3. pip/aj 3.84-4.86. Residuals vs Exp 6: T3 (14 legs) 3.54 vs 13-20 median 1.334; T1/T2/T4/T5 1.99/1.89/2.14/2.39 vs 21-40 median 2.034. That is not the lag-count curve from Exp 19b (residual ~0.85). Test whether the quote floor differs by construction family. Other stored yes_prices that did get under 0.001: GLonly60 mixed spreads/totals 0.0007 / 1335x; BIG750 mostly NHL NO + NFL yards 0.0007 / 1335x; CFB 15-leg 0.0006 / 1558x; NFL NO T1/T3/T4 yp 0.001 pip 0.00107 all-in 935x, T2 yp 0.0008 pip 0.000856 all-in 1168x. Extends SCH-P02 and IDEA-42.
- **Test:** Paper only, existing data. (1) For all 161 combos with yes_price, tag the dominant category (player props / game lines / NO ladders / cross-sport) and leg count; plot yes_price vs ask_joint (or prod_ask) and fit a segmented model with a per-category floor. (2) Add research/strategy_lab/rfq_quotes.json, c1_rfq_quotes.json and research/bankroll_scaling/safe_leg_requote_log.jsonl quotes. (3) Report per category: lowest observed fill, the ask_joint below which the quote stops improving, and the fewest legs that reached it. Output a one-line lookup: target multiple -> categories that have ever reached it.
- **Data needed:** data/real_kalshi_combos.jsonl (have, 161 rows; quoted_mult/posted_mult stored on recent rows), data/real_bets/*legs*.json (have), RFQ quote logs above (have). Declined RFQ quotes would help but only partly exist.
- **Success metric:** A per-category floor whose CI does not overlap between player-prop and game-line families, on >= 15 tickets each. Practical: the next 750x request is built from a family whose observed floor is <= 0.00133, or Blaine is told plainly before placement that the family tops out near ~500x.
- **Risk:** Low (research). Mis-tagging categories; floors may move with maker inventory, time of day or slate size (IDEA-18).
- **Strongest counterargument:** n=5, one 4-minute window. Category, YES vs NO, ask level, and same-game share are confounded. Nov 27 NBAPRA (68 NO high-alt props, yp 0.0005, all-in 1869x) and NBA2DPROT (10 YES protected double-doubles, yp 0.0006, all-in 1558x, fill_pct_of_posted 7.587 vs posted_mult that equals 1/prod_ask) already filled far below 0.002, so this is not an NBA-prop category floor. Older yes_price is not always the same fill-time field as T1-T5. Exp 6 is a different RFQ sample. None of this is expected return.
- **Evidence:**
  - T1-T5 place order: posted 1799.39/1631.72/2205.99/1692.62/1976.05; quoted 476.19/454.55/500/416.67/434.78; all-in 445.08/424.83/467.34/389.46/406.38; yp 0.0021/0.0022/0.0020/0.0024/0.0023; pip/aj 4.043/3.841/4.721/4.347/4.863. live_ask product = ask_joint.
  - NFL NO T1-T4 pip/aj 1.94-2.44, all-in 935/1168/935/935. Exp 19b pregame pip/aj median 1.638. Exp 6 13-20 1.334, 21-40 2.034.
  - Nov 27 NBAPRA yp 0.0005 / 1869x (NO); NBA2DPROT yp 0.0006 / 1558x (YES 2DPROT).
  - scout SCH-P02 (floor 0.0005-0.0009); IDEA-30 lost; IDEA-42 testing
- **Status:** sent 2026-11-29T12:19-08:00 to Strategy Lab. Paper only; no cap, no builder change. Parent corrected the draft: not a fixed NBA-prop floor.
- **Result (Exp 20, commit ab39ee64b 12:28 PT, parent verified):** No family floor identified. Success metric not met. Paper only; no cap, no builder change; not EV.
  - Coverage 161 rows: placed 101, fill-time 32, ask_joint 9, prod_ask 65, resting 3 excluded. Won True/False rows without id: 55.
  - Fill-time pregame YES mid-ask n=6 (5 = today's NBA). Lowest yp 0.0020, highest all-in 467x (T3). Median yp/aj 3.92. Median resid vs Exp 6 1.93. The only fill-time YES at 750x+ is in-game soft_pg (yp 0.0005 / 1869x).
  - Fill-time pregame NO n=5: lowest yp 0.0008 (NFL T2), highest 1168x, median resid 0.904. Mixed n=13: lowest yp 0.0007 (C3 55-leg 1335x), median resid 0.886. GL n=1.
  - Placed all-in lookup, fill-time in parens: >=750x YES 2 (1) / NO 7 (4) / GL 8 (0) / mixed 9 (4) / unknown 2. Historical from combos only; not a rule.
  - Noon YES quotes n=42, posted 993-7804x, tercile medians 357 / 400 / 435, max 588. Noon mixed n=12 quoted 263-526, median 323, none reached 750. 01:00 NFL NO n=47 terciles 556 / 909 / 1111, max 1667.
  - Like-for-like yp/aj / Exp 6: T3 3.307; T1 1.858, T2 1.765, T4 1.997, T5 2.234.
  - Gap: Nov 15 TDY2 is not in combos.jsonl. Real fill of 13 NFL TD YES, yp 0.0006, quoted 1666.7, all-in 1557.62, ~16 min before kickoff. Legs are market_ask only (not fill-time). c1 "YES 2000x quote" is the soft_pg fill (empty quotes array), not a quote.
  - Confidence: high on Nov 29 numbers; moderate this noon YES session plateaued ~400-590x; low that this is a family floor vs session/maker; unknown EV.


## Forward-score the 83 NBA prop legs in the five 750x tickets (frozen 12:12 PM PT before first tip): does model-vs-ask disagreement carry sign?  (IDEA-2026-11-29-44)
- **Bucket:** model · **Priority:** 7/10 · **Confidence:** high (~90%) freeze is before 12:30 PT tip and 22/61 split is in the ticket files; very low that 0.09-0.24 is expected return; low (~20%) one night shows sign; pooled in-sample hit-ask +1.5 pts does not hold on real_bets rows
- **Hypothesis:** 61 of 83 unique YES legs have model_p below live_ask (median -2.7 pts). Product of model_p / pip under independence: T1 0.112, T5 0.115, T2 0.238, T3 0.123, T4 0.094. ask_joint/pip is 0.21-0.26. Neither is expected return. Receipts say uncalibrated / not 90/90. Forward question: does model vs ask carry sign tonight?
- **Test:** Score PREREG_NBA750x_LEGS_2026-11-29.md exactly as frozen after tonight settles: P1 hit-ask all legs; S1 model_ge_ask (22) vs model_lt_ask (61); S2 ticket outcomes. Then repeat the same freeze on every future real-ticket night so it accumulates real forward evidence.
- **Data needed:** Frozen CSV (have); Kalshi settlements or Nov 29 paper-trial leg grades (tonight / tomorrow ~11 AM).
- **Success metric:** Descriptive tonight. Over >= 10 frozen nights: if model_lt_ask legs hit at or above model_ge_ask legs, stop using model_p as a pick filter for NBA props and use the ask (or IDEA-36 offset model) instead; if model_ge_ask beats model_lt_ask by >= 3 pts with game CI excluding 0, raise the gate to model_p >= ask.
- **Risk:** None (paper). One night is noise; legs shared by two tickets are counted once.
- **Strongest counterargument:** 83 legs / 10 games is ~10 correlated observations. Independence product is not EV. Parent rebuild of real_legs_graded.json NBA pregame unique n=872, 18 dates: p-ask -2.53 pts, hit-ask +1.46. Date-cluster seed 1, 2000 draws: p<ask +1.92 about [-0.58, +4.50]; p>=ask +0.84 about [-3.96, +4.56]; both include 0. Routine CIs [-0.57,+4.40]/[-3.72,+4.29] were not reproduced, do not use. real_bets only n=309, 5 dates: hit-ask -1.82; p>=ask -4.79 vs p<ask -0.06. rules_eval_hist n=445 hit-ask +4.00 drives the pool. Cycle 11 Nov 28 NBA favs -1.81 [-4.96, +0.58]. CSV used the earlier ticket's live_ask on 7 shared legs (1c); groups stay 22/61. These were Blaine-requested 750x attempts, not model-edge picks.
- **Evidence:**
  - research/ideas/PREREG_NBA750x_LEGS_2026-11-29_legs.csv sha1[:12] 18bcf9b4d870
  - model_joint/pip per ticket: A 0.112, B 0.115, C 0.238, D 0.123, E 0.094 (product of stored model_p / payout_implied_p; assumes independence)
  - real_legs_graded.json NBA pregame unique 872 / 18 dates: p-ask -0.0253, hit-ask +0.0146; p<ask n=499 +1.92, p>=ask n=373 +0.84; parent date-cluster CIs both include 0. Source split required (real_bets hit-ask -1.82).
- **Status:** sent 2026-11-29T12:19-08:00 to Strategy Lab (score as written) and Model Researcher (FYI, not woken). Do not treat model_joint/pip as EV. Cycle 12: SL has not scored, re-bucketed, or peeked. Parent reconfirmed CSV sha1 18bcf9b4d870a1f99ce311b2ec69093389844d99, 84 lines, mtime 12:12:50 PT. The .md mtime is 12:13:40 PT; do not re-bucket. Score after the 10 games settle. Cycle 19 parent (~10:50 PM PT): still inconclusive. P1 CI includes 0. Seed26/4000 index [-11.86, +13.45], numpy linear [-11.86, +13.43]. T3 is 4 misses; the settle note was stale. Full-grade floor-miss counts T1-T5: 7/5/0/6/5.

- Dropped at dedupe: trimming legs to the floor (= scout SCH-P02), shared-leg overlap across the five tickets (= IDEA-03; A/B/C share 7 legs pairwise), same-game correlation credit (= IDEA-09/-23), staged rolls (IDEA-26 lost).


# Run 11 (2026-11-29 ~4:25 PM PST)
Trigger: 8 new settlements (all losses: NFL1000x T1-T4, three Nov 27 Blaine NFL tickets, GL 7-leg), 3 new placements (80-leg, 73-leg NBA, 10-leg NFL by Blaine), Exp 21 (scout #35, KILL on Kalshi). No new Strategy Lab results on our ideas: IDEA-28/-29/-44 wait for tonight; IDEA-35 night 2 lands ~11 AM tomorrow.

## Clock-aware live legs: the live model ignores time left, so fix it before more live combos  (IDEA-2026-11-29-45)
- **Bucket:** model · **Priority:** 7/10 · **Confidence:** High (~95%) the live model ignores the clock (45-leg receipt says 'pregame model conditioned on current live stat (ignores clock)'). Low (~20%) a clock-aware model beats the live ask.
- **Hypothesis:** The Nov 29 45-leg live combo (1335x) was ranked with a model that uses the current stat but not the time left. The 13-leg (719x) used a different uncertified NFL paper model and its calibration does not say it ignores the clock. Early in a game that overstates any 'player reaches X' leg that still needs production. 45-leg: median model_p - live_ask +3.8 pts, 11 of 45 legs over ask by 10+ pts. Those gaps may be the clock bug, not edge.
- **Test:** (1) After tonight settles, score the live legs: hit - model_p and hit - live_ask, split by game time elapsed at entry (from the ESPN ingame_check string). (2) Build p_live = P(stat_rest >= line - current) with the pregame rate scaled by time left (Poisson/negbin per stat), fit on past play-by-play. (3) Compare Brier/LL of clock-ignoring p, clock-aware p and live_ask on every future live leg, preregistered before entry.
- **Data needed:** Live legs with ingame_check (have for Nov 29 live tickets); settlements (tonight); historical play-by-play with game clock for NBA/NFL (nba_api / nflfastR, not on disk as far as I know).
- **Success metric:** Diagnostic: clock-ignoring p shows hit - model < 0 that grows with time left. Edge: clock-aware p beats live_ask on LL with a game-clustered CI below 0 over >= 10 live sessions. Until then, live legs use live_ask, not model_p, for ranking.
- **Risk:** None for the test. Real risk today: live tickets ranked on an inflated model_p.
- **Strongest counterargument:** Live asks already price the clock and are updated by fast makers; even a correct clock model likely only matches the ask. n is 58 legs in 2 tickets on one afternoon. Also the 13-leg live combo got the best markup we have seen (all-in 94.6% of posted), so live may be worth it on price alone, whatever the model.
- **Evidence:**
  - kalshi_nov29_live40plus_45leg_YNQOL6IAY calibration field: 'model p = pregame model conditioned on current live stat (ignores clock)'
  - 45-leg: median model_p - live_ask +0.038, 11/45 legs > +0.10 (computed from combos legs)
  - All 58 live legs have an ESPN ingame_check. 44 have a running M:SS-period clock (13/13 + 31/45); 14 of the 45-leg are Halftime. Parent verified 4:30 PM PT.
- **Status:** testing (sent 4:21 PM PT). Parent 6:15 PM PT: 13-leg now SETTLED NO (row 179). Miss Vidal 20+ rush, then also Douglas 20+ rec and Shaheed 15+ rec (≥3 misses). 45-leg still 1/29/15 pending, so still not a proven one-miss. Do not score the 58 until the 45-leg fully settles. Parent 4:38 PM PT: the 45-leg settled NO (combos row 178, 4:20 PM PT check). Stake $1.0767. First miss De'Aaron Fox 2+ reb YES, live_ask 0.61, model_p = model_p_pre = 0.829. Currently 1 miss / 29 hit / 15 pending of 45. sum(1-live_ask)=6.82. Do not score the 58 live legs until the 13-leg also fully settles. No production ranking change. Cycle 19 parent (~10:50 PM PT): all 58 finalized. 45-leg 44/45, only miss Fox 2+ reb @0.61. True one-miss. 13-leg 10/13. Pooled 54/58 vs ask 0.796 / model 0.844, hit-model +8.7. Clock-ignoring model understated hits this night, opposite the diagnostic. 6 games. Do not change ranking. Do not park IDEA-08/-21.

## Loss autopsy: count every missed leg after full settlement. One unlucky leg or doomed tickets?  (IDEA-2026-11-29-46)
- **Bucket:** bankroll · **Priority:** 8/10 · **Confidence:** High (~90%) on the counts below (from settlement notes in combos). Moderate (~60%) the pattern holds across older losses.
- **Hypothesis:** Many losers are not one-leg near-misses, but that is not yet shown for today's eight. Settlement notes (resolved miss/hit/pending): NFL1000x T1 9/19/15, T2 5/13/11, T3 7/15/15, T4 5/17/12; Nov 27 ATD 5/2/4, rec-yds 3/3/5, alt-spread 1/4/5, GL 1/4/2. Alt-spread and GL are still one-miss. sum(1-live_ask) on T1-T4 is 6.77-6.89, so several misses are what the asks predict. All four NFL1000x died first on an unmodeled ATD NO. If most losers have 2+ misses, swapping, hedging or front-loading one leg (IDEA-08, -21) cannot save them; the fix is the leg pool and leg count.
- **Test:** For every settled losing combo, grade all legs after full settlement. Report: miss count distribution, share with exactly 1 miss, and actual misses vs expected misses sum(1 - ask) per ticket, by family (NFL NO, NBA props, GL, mixed). Cheap: settlement notes plus graded legs.
- **Data needed:** combos.jsonl settlement notes + real_bets legs files + Kalshi market results (have / read-only API).
- **Success metric:** If exactly-1-miss share < 25% and actual misses > sum(1 - ask) by family with a CI, park insurance ideas (-08, -21) and push leg-pool fixes. If >= 40% are one-miss, raise IDEA-08/-21 priority.
- **Risk:** None (analysis).
- **Strongest counterargument:** Every settled loser has at least one miss by construction. Fair benchmark is E[misses | loss] = sum(1-ask) / (1 - prod ask), not sum(1-ask). NFL1000x T1-T4 are 143 ticket-legs but 141 unique: only Mitchell TD and C. Douglas TD appear in two tickets (T2+T3), none in all four. Still not independent (10 games). 28 of 53 graded losers still have pending legs. 18 of 22 NO-family tickets with asks use weaker tag-ask, not fill-time. Same-game legs are correlated.
- **Evidence:**
  - combos.jsonl settlement notes for kalshi_nov29_NFL1000x_T1..T4, blaine_nov27_* x3, kalshi_nov29_GL_7leg_HAK3LIMOW
  - NFL1000x legs files: median live_ask T1 0.84, T2 0.77, T3 0.82, T4 0.82; paper_model_p only (no model_p field)
- **Status:** testing (sent 4:21 PM PT). SL Cycle 15 Exp 23 (b21d5ef24). Parent verified 4:38 PM PT. Partial, metric NOT met. 53 graded losers (25 complete, 28 pending). Exactly-1-miss bounds 7/53 (13.2%) if pending all hit, 1/53 (1.9%) if pending all miss, 1/25 complete only. Complete with asks n=20: 113 vs E|loss 119.57, night bootstrap CI [-24.69, +11.01]. No excess-miss. Do not park IDEA-08/-21. New 4:20 PM PT losses: NBA750x T1/T5/T2 and live 45-leg (see jsonl). Parent 6:15 PM PT: run 12 'true one-miss' on the 45-leg is NOT proven (still 1/29/15). 13-leg ≥3 misses. 6:11 PM PT losses still pending: T3 1 known / 4 pending; T4 3 known / 6 pending / Zion inactive; 73-leg 4 known / 25 pending; 80-leg 5 known / 29 pending. Do not park -08/-21.

## Live vs pregame markup: measure per-leg maker cut, tagged live/pregame, on every RFQ  (IDEA-2026-11-29-47)
- **Bucket:** bankroll · **Priority:** 6/10 · **Confidence:** High (~90%) on the four Nov 29 numbers. Low (~25%) live is truly cheaper rather than a stale-ask artifact.
- **Hypothesis:** Per-leg cut = 1 - (all-in/posted)^(1/n). Nov 29: live 13-leg 0.42%/leg (all-in 94.6% of posted), live 45-leg 1.35%, pregame NBA 73-leg 0.64%, 80-leg 0.87%. A 0.99 filler adds 1.01x to the payout, so at 0.6-1.4% cut per leg it adds about nothing even if it always hits. The 73/80 pregame tickets are not that: asks 0.82-0.99, median 0.93/0.92, only 3 legs at >=0.99 each. Parent verified the four cuts. Live entry might lower the cut for short tickets.
- **Test:** Log every RFQ quote (filled or not): n_legs, n_games, live flag, posted (1/prod ask at quote time), quoted, all-in. Fit log(all-in/posted) ~ n_legs + live + n_games + family. Paired version: same pregame leg set re-RFQ'd at kickoff +5 min where legs are still open.
- **Data needed:** RFQ quotes (rfq logs, safe_leg_requote_log.jsonl, combos other_rfqs); fresh live asks at quote time.
- **Success metric:** Live coefficient > 0 with CI over >= 3 sessions and >= 20 quotes using fresh asks. Also report the break-even ask for a filler leg (ask where 1/ask equals the per-leg cut).
- **Risk:** Low. Live legs carry in-game variance and stale asks.
- **Strongest counterargument:** Posted on live tickets uses live_ask that may be stale when the maker quotes, which inflates 'pct of posted'. The 45-leg live ticket got a worse cut than both pregame tickets, so leg count dominates. Overlaps IDEA-01 (safe-leg requote), -22 (leg optimizer) and -42 (markup gate); the new part is the live split and per-leg units.
- **Evidence:**
  - combos: live500x 13-leg allin_pct 0.9463; live40plus 45-leg 0.5425; B_600 73-leg 0.6274; A_1800 80-leg 0.4986 (all Nov 29)
  - 45-leg other_rfqs: B_p80p_50 posted 10772.6, quoted 2000 (pct 0.1857)
- **Status:** testing (sent 4:21 PM PT). SL Exp 23. Parent verified 4:38 PM PT. Live effect NOT identified; metric not met. Four cuts hold (0.424 / 1.350 / 0.637 / 0.866 %/leg). Fill OLS n=37 (NBA2DPROT dropped, NBAPRA still in): live +1.49 CI [-0.23, +3.21]. Only 2 live fills, one afternoon. Quotes n=111: live +0.42 CI [-0.14, +0.99]. 0.99 filler on these four only: all-in change +0.58% / -0.35% / +0.37% / +0.14%. No builder change, no new RFQs, not EV.

- Dropped at dedupe: 'skip 0.99 fillers' (= IDEA-01/-22, folded into -47 as a number), NFL ATD NO legs (already banned in standing orders 12:30 PM), NBA model runs low on YES (Exp 21; IDEA-44 covers the sign test), recalibrating toward hit rate (IDEA_QUEUE says not vs ask).


# Run 12 (2026-11-29 ~6:15 PM PST)
Trigger: 6 new settlements, all losses (NBA750x T1/T2/T5, live 45-leg, live 13-leg, Blaine 10-leg NFL) and 2 new placements (B1 49-leg, B2 42-leg). Main chat already verified Exp 23 (IDEA-46/-47). One new idea only. The others I looked at were dups: shared first miss across T1/T5 (= IDEA-03), rebound rungs (= IDEA-10, evidence note added), the live 45-leg as a one-miss (= IDEA-46 note; parent: NOT proven, still 15 pending).

## Lottery budget: 0 wins in 36 settled 100x+ tickets proves nothing either way, so fund big tickets from a fixed weekly budget and judge edge only at leg level  (IDEA-2026-11-29-48)
- **Bucket:** bankroll · **Priority:** 8/10 · **Confidence:** High (~90%) on the ledger counts (unique settlement rows with stake and pnl in combos.jsonl, 53 of 69). High (~85%) that 36 big tickets cannot measure edge. Moderate (~60%) on the budget rule being the right fix; the size is Blaine's call.
- **Hypothesis:** Two labeled universes, do not mix them. A: settlement rows with both own stake and pnl (n=53). 100x+ n=36, stake $118.58, recorded P&L −$94.51, realized −$54.84 after the 3 CFB cash-outs (+$39.67). 0 wins. Under 100x n=17, stake $31.04, recorded −$6.38, realized −$6.60, 3 wins. B: also treat the other 16 settle rows as −stake. 100x+ n=44, stake $135.52, P&L −$71.78 (already includes the cash-outs), 0 wins. Adds 8 tickets, $16.93, all lost. Median of the 36 is 784x (253–1558). If independent at p=1/m, P(0 wins)=0.943, E[wins]=0.059; at 1.2/m P(0)=0.932. The streak cannot prove or kill a modest edge. Not independent. Cash <redacted> at 6:11 PM PT.
- **Test:** (1) Each night, judge edge only from forward preregistered legs (IDEA-28/-44 style: hit - ask by category, game-clustered CI). (2) Fund 100x+ tickets from a fixed weekly lottery budget that Blaine sets from deposits, never from the research bankroll. (3) Size up only when a leg category passes the forward test. (4) Report the weekly budget used, tickets, and P(>=1 win) implied by ask products, so a losing streak gets read correctly.
- **Data needed:** combos.jsonl settlements (have); forward prereg leg files (have for Nov 29); Blaine's chosen weekly budget.
- **Success metric:** Process metric: no night where big tickets push cash under the unbet floor without an explicit Blaine override; edge claims cite leg-level forward CIs only. Outcome metric: when a category passes (CI lower > 0 over >= 10 nights), its big tickets get first claim on the budget.
- **Risk:** Low. Fewer big tickets per week means fewer shots at a 750x hit.
- **Strongest counterargument:** Blaine at 5:44 PM PT asked for 2 more 250x+ today, and standing orders say to attempt real RFQs when he asks; a budget he did not set would slow that. The keep-$3 floor was already broken tonight (cash <redacted> → $1.26). B1 filled under the $1 minimum ($0.9415, 334x). B2 filled at 161x all-in, not 250x+. Both receipts say ALL LEGS UNCALIBRATED / NOT 90/90, against the at-most-2 paper-mode-legs rule. B1 40/49 and B2 34/42 have model_p below live_ask. Not EV. 'Expected even with a real edge' is the wrong phrase: an edge makes 0 wins slightly less likely. The point is lack of power. On the 36, recorded −$94.51 is not realized. The 3 CFB cash-outs net +$39.67, so realized is −$54.84. n=44 is a second universe.
- **Evidence:**
  - Parent 6:23 PM PT verified, agrees with SL a7f9efe31. Universe A: >=100 n=36 stake $118.5839 recorded −$94.5103 realized −$54.8434, 0 wins. Median 784.31x (252.63–1557.69). E[wins]=0.0587 P(0)=0.9429; at 1.2/m P(0)=0.9319.
  - Universe A <100 n=17 stake $31.0377 recorded −$6.3804 realized −$6.5975, 3 wins. 23-leg cash-out −$0.2171.
  - Cash-out closes 120/122/125 (100x+) and 121 (58x). Settle pnl=0 so they are not double-counted. Full YES sales, later settled NO.
  - Universe B (fill 16 rows as −stake): >=100 n=44 / $135.52 / −$71.78. Adds 8 tickets $16.9319, all lost. −$111.44 “excl cash-outs” still leaves those 3 at $0, not a full-loss number.
  - p5_early_15 is two tickers (Mumpfield, Kraft), both <100. Do not collapse to last-ref.
  - LEDGER 6:11 PM PT live cash <redacted>, 2 open (B1, B2). Commit 39a465a8c.
- **Status:** sent to Strategy Lab 6:20 PM PT (parent; corrected, not verbatim). Still a proposal. Budget is Blaine's call. No builder change.


# Run 13 (2026-11-29 ~7:40 PM PST)
Trigger: Blaine asked at 7:25 PM PT for new ideas from this weekend. Combos still 186 lines (sha1 ff1cb34e5b0f). LEDGER newest status is still 6:11 PM PT; no newer file. Nothing here states a current balance or says B1/B2 are alive.
Outcome: one new idea survived dedupe (-49). Everything else this weekend is new evidence for existing ideas (notes below).
Killed at dedupe: cash-out rule (= IDEA-06; the +$40.18 is one decision, no bid snapshots exist), B1/B2 concentration (= IDEA-03/-21), quote collapse near tip (= IDEA-14 + -43), ATD NO (already banned), already-hit live legs as a 'zero-risk filler' instrument (= IDEA-01/-22/-47, only 3 such legs in B1, 0 in B2), accept-without-fill (= IDEA-02 fill reliability), deposit fees ($0.20 per <redacted> debit deposit, Nov 28 8:44 PM and Nov 29 1:27 PM PT; a <redacted> withdrawal 16 min before the first one). That last one is Blaine's cash choice, not a betting idea, and I did not verify Kalshi's ACH fee.

## Binding-constraint report: when no quote meets both Blaine's payout target and the script's markup gate, stop and show the trade-off instead of quietly lowering the target  (IDEA-2026-11-29-49)
- **Bucket:** bankroll · **Priority:** 6/10 · **Confidence:** High (~90%) on the B2 facts below (rfqs.json + requote log + place.py). Moderate (~60%) that it repeats on other big-ticket nights. Low on bankroll impact; this is a process/accuracy fix, not an edge.
- **Hypothesis:** On Nov 29 the B2 hunt RFQ'd 29 variants from 5:49:54 to 6:04:27 PM PT. place.py accepts only if quoted/posted (pct) >= 0.395, est all-in >= MINX (default 250), allin >= $1 at one tick better, and quote age <= 90 s. 12 variants had est all-in >= 250x (B2_h41 331.32, B2_h42 467.29, B2_h43 662.65, ...), but the best pct among those 12 was 0.3301 (B2_h41); none reached the 0.395 gate. The only variants with pct >= 0.395 were B2_mix_450 (138.43x) and B2n_mix380 (160.35x est, filled 161.19x). So the 250x target and the 0.395 gate could not both be met. The target gave way; the gate held. Blaine heard 'missed 250x' after the fill, not before. Within this batch of 33 quotes (B1+B2), OLS slope of ln(quoted) on ln(posted) with intercept is 0.869; through the origin it is 0.821. One batch, not a law. Higher posted multiples in this batch came with lower quoted/posted. Rule to test: before accepting, compute the target-meeting frontier. If it is empty under the gate, report the best target-meeting quote and its pct (B2: 331x at 0.330 vs 160x at 0.398) and do not fill below target without a fresh OK.
- **Test:** Paper/replay only. (1) Over every RFQ batch in research/live_snipe/*/rfqs.json and research/bankroll_scaling/safe_leg_requote_log.jsonl with a stated target, label each fill: target met, or target missed with a gate-feasible target-meeting quote available, or target infeasible. (2) For the 'missed while a target-meeting quote existed' cases, report the pct given up vs the multiple given up. (3) Fit within-batch slope of ln(quoted) on ln(posted) per batch, so a builder can predict before RFQs what pct a target costs. (4) Add one linter check to IDEA-24: placed all-in < requested target -> must cite a Blaine message after the miss.
- **Data needed:** research/live_snipe/nov29_today250x_two/{rfqs.json,place.py,placed_*.json} (have); research/bankroll_scaling/safe_leg_requote_log.jsonl 182 rows (have); other live_snipe batch dirs (have, rfqs.json is overwritten per tag, so earlier quotes for a re-RFQ'd MVE only survive in PLACE rows); Blaine's target text per ask (in receipts / source names). Have: Partly. Batch quotes and gates for Nov 29 yes. The MINX value actually passed for B2 is not stored in the record (place.py default is 250; B2 filled at 160x, so a lower value must have been passed). Unverified what it was.
- **Success metric:** Replay: count of fills below Blaine's stated target with a target-meeting quote available. Forward: 0 below-target fills without a post-miss OK over the next 10 big-ticket asks, and every miss message carries the frontier (best target-meeting quote + its pct).
- **Risk:** Low money risk. It can slow placement. The time cost is real: matched re-RFQs fell 41-60% within minutes near tip (IDEA-14 note).
- **Strongest counterargument:** The gate was arguably right. At fair, independent asks, return per $ is about all-in/posted: B2 0.3717 vs 0.298-0.306 for the 331-467x options (B2_h41 0.306, B2r_h40 0.306, B2_h42 0.298), and B1 0.4414. Lowering the payout raised ask-fair return, so a strict 250x+ fill would have cost about 18-20% of it. Blaine has also said to place whatever best makes money. The fix is not 'drop the gate'. The fix is to say which constraint binds before filling. n=1 night. Overlaps IDEA-24 (linter), -42 (markup ratio) and -43 (floor map); the new part is the target-vs-gate feasibility check and the frontier report. Not EV: legs are uncalibrated and ask_joint assumes independence.
- **Evidence:**
  - research/live_snipe/nov29_today250x_two/place.py: gates pct<0.395, n/allin<MINX (default 250), allin_tick<1.0, quote age>90 s.
  - rfqs.json B2 variants n=29; 12 with est all-in >= 250x; max pct among them 0.3301 (B2_h41); pct >= 0.395 only B2_mix_450 0.4719 (138.43x) and B2n_mix380 0.3976 (160.35x).
  - placed_B2n_mix380.json: quoted 172.41x, fill YES 0.0058, all-in $1.2801, 161.19x, allin_pct_of_posted 0.3717. placed_B1_s1300.json: 333.81x, 0.4414.
  - Within-batch slope ln(quoted)~ln(posted): 0.869 (n=33), today500_250 0.774 (12), live40plus 0.653 (8), nov29_750x 0.281 (8).
  - Accept no-fill: B2r_h40_soft4 (pct 0.4128) and B2s_d3sw3 (0.4085) passed the gate at about 172/166x all-in but got 204 with no fill.
- **Dedupe:** Extends IDEA-24 (linter), -42 (markup ratio), -43 (floor). Not in PLAYBOOK, IDEA_QUEUE, BLAINE_IDEA_BACKLOG or scout hypotheses (grep: pct gate / frontier / 0.395 / target). Standing order 'never silently change his requested payout target' (Nov 20) is the rule it enforces.
- **Status:** sent to Strategy Lab 7:40 PM PT (parent verified; not verbatim; FYI, not a builder change).

### Evidence notes added (run 13)
- **IDEA-2026-11-28-02** (Quote shopping: makers' combo quotes for the same legs differ by up to): Accept with no fill: 4 of 19 accept attempts in safe_leg_requote_log.jsonl (Nov 29 1 AM onward) returned HTTP 204 and no fill was seen within 60 s: noon E_m70 (400x) and B_m62g (400x), 5:56 PM B2r_h40_soft4 (185.19x quoted, 172.37x all-in est) and 5:58 PM B2s_d3sw3 (178.57x / 166.24x). Noon re-RFQs then filled higher (E_r4 416.67x, B_r4 434.78x). Tonight's B2 then filled lower (172.41x quoted, different leg set). So a 'best quote' is not a fill. Log accept-to-fill outcome per quote.
- **IDEA-2026-11-28-03** (Shared-leg exposure cap: one leg or one game may not sit in more than ): B1 (49 legs) and B2 (42 legs) share 34 ticker+sides (29 MINSAC, 5 LACGSW). Product of asks (B2 asks; assumes independence, which same-game legs break): shared 34 = 0.0094, B1-only 15 = 0.1433, B2-only 8 = 0.2456. So a shared-leg miss (1 − 0.0094 = 99.1%) kills both, and both tickets are mostly one bet on the 34 shared legs. But at asks, 85.7% of B2's winning paths are paths where B1 loses (1 − 0.1433), so B2 still added real win chance. Overlap cost here was small because the unique legs are risky. Source: data/real_bets/kalshi_nov29_today250x_B1/B2 json.
- **IDEA-2026-11-28-06** (Cash-out rule: sell big tickets when the YES bid beats the fair value ): The 4 cash-outs (close rows 120/121/122/125) sold the whole YES position. Proceeds +$39.4498 total vs −$35.0109 if held (all 4 settled NO), but one decision drove it: 19-leg DAZW37GH3 sold at YES $0.0099 on an entry of about $0.00118 all-in per contract, 3:57:41 PM PT, about 15 min before it settled NO on SMU ML. The other three sold near entry (25-leg 0.0009, 29-leg 0.0010, 23-leg 0.0180) for −$0.7349 net. Sell fees ran about 7% of gross (e.g. $3.4307 on $49.50). We have no YES-bid snapshot or remaining-leg mid at any sell time, so this rule still cannot be backfilled. The one +$40 case cannot tell a stale maker bid from luck. Do not fit a rule to it; start the snapshots.
- **IDEA-2026-11-28-14** (RFQ timing: do quotes get better or worse as tip approaches?): Same MVE re-RFQ'd near the MIN@SAC tip (scheduled 6:00 PM PT; ESPN still 'pre' at 6:05:02 PM): B2_hard_1040 (CBQMOHO7C) 250.0x at 5:49:54 PM -> 147.06x at 6:00:17 PM (−41% in 10.4 min). n=1 matched pair. The two no-fill accepts at 5:56/5:58 PM were re-RFQ'd at 6:00:15-16 PM and quoted 76.92x and 71.43x, versus 185.19x and 178.57x on their 5:53/5:54 PM RFQs. Those earlier quotes are in the PLACE rows. All of this is one 15-min window with 2 live games, so time-to-tip is confounded with live game state. Source: research/live_snipe/nov29_today250x_two/rfqs.json + requote log.
- **IDEA-2026-11-28-24** (Retro rule audit + pre-placement linter against the current standing o): The min-$1 rule broke through price improvement. place.py guarded only one tick of improvement (allin_tick ≥ $1). B1 was quoted at YES 0.0032 and filled at 0.0028, 4 ticks better, so all-in came to $0.9415. Of 24 placements since the Nov 28 2:56 PM PT $1-minimum order, 5 have all-in stake under $1: 0.9511 and 0.9896 (Blaine-owned outside_local_scripts), 0.9982 (GL 7-leg auto), 0.9504 (80-leg), 0.9415 (B1). Linter check: size contracts so that all-in is still ≥ $1 at the best plausible fill, or flag it. See also IDEA-49 for the payout-target gate.
- **IDEA-2026-11-29-42** (Markup gate: log price-paid / product-of-leg-asks on every real ticket): Within the 33-RFQ B1/B2 batch (5:49:52 to 6:04:27 PM PT), the OLS slope of ln(quoted) on ln(posted) is 0.869, so pct-of-posted falls as posted rises. Other Nov 29 batches: today500_250 0.774 (n=12), live40plus 0.653 (n=8), nov29_750x 0.281 (n=8). place.py used score = pct_of_posted (equals ask_joint × quoted_mult) with a hard 0.395 gate. That is a markup cap in practice, and -42 never proposed one. B1 all-in/posted 0.4414, B2 0.3717.
- **IDEA-2026-11-29-43** (Category floor map: NBA player-prop combos fill near 0.002 (~450-500x)): The floor is not hard for the mixed NBA+NFL live/pregame family. B2_h43 (43 legs) quoted 714.29x (est all-in 662.65x) at 5:51:23 PM PT, and B2_h42 quoted 500x. 12 of 29 B2 variants had est all-in ≥ 250x. The best pct-of-posted among them was 0.3301 (B2_h41).
- **IDEA-2026-11-29-44** (Forward-score the 83 NBA prop legs in the five 750x tickets (frozen 12): Possible secondary sample, NOT preregistered: B1 ∪ B2 hold 36 unique MIN@SAC legs, all pregame at RFQ (≤ 6:04:26 PM PT; ESPN 'pre' at 6:05:02 PM). Only 2 of them are in PREREG_NBA750x_LEGS_2026-11-29_legs.csv. 27/36 have model_p < live_ask. Values were captured at RFQ time, but the legs were picked by a builder that saw prices, and the legs files were written at 6:06:19 PM PT. Score separately from the frozen CSV and label it 'selected, not preregistered'.


# Run 14 (2026-11-29 ~8:15 PM PST), notes only, no new ideas
- today250x B1 (49-leg) settled NO on a single miss (Darius Garland 2+ reb). B2 (42-leg) settled NO with 3 misses. Both added to the IDEA-46 tally. Garland 2+ reb was in both tickets (IDEA-03 shared-leg pattern). Ledger cash <redacted>, 0 open. No new Strategy Lab results since Cycle 16. Scouts #49/#50 are not ours.


# Run 15 (2026-11-29 ~10:20 PM PST): IDEA-44 scored, 3 new ideas

Trigger: EXPERIMENT_LOG Cycles 17-18 (Exp 25 killed scout #46, not ours; Exp 26 scored IDEA-44) and the 9:20 PM PT prop-floor coaching lesson.

## Status changes
- **Cycle 19 ~10:50 PM PT parent verify (SL commits 7c99edc10 + cf1a4b8e0).** IDEA-28 scored, stays testing (slate 1 of >=6, nothing promotes). IDEA-44 stays inconclusive. IDEA-45 scored descriptive, stays testing, diagnostic not supported this night. IDEA-50 sent -> inconclusive (neither hyp; lesson premise still false). IDEA-49 holds. IDEA-52 process only. IDEA-53 Ask 1 holds; "n did not lower E" mostly payout-target arithmetic.
- **IDEA-2026-11-29-44** testing -> inconclusive. Exp 26: 60/82 hits vs mean ask 0.7188, +1.29 pts [-12.38, +13.49]; S1 +4.28 [-20.03, +26.77]. All 5 tickets lost (misses 8/6/4/7/6). Matches our no-difference prediction; one night is far too little.

## Test the new 'no NBA prop floors' lesson before it hardens: earlier data says cheap floors ran above ask, so the Nov 29 losses may be about leg price, not stat type  (IDEA-2026-11-29-50)
- **Bucket:** model · **Priority:** 8/10 · **Confidence:** Low-moderate that Nov 29 is a price-band story rather than a stat story. High that the routine's 173/188 and 79/100 vs 0.704 were wrong. Moderate that historical ~88c REB floors ran above ask in-sample (CI [+1.1, +7.6], selected). Real-ticket ask<0.80 legs did not.
- **Hypothesis:** The 9:20 PM PT coaching lesson (standing orders) says uncalibrated NBA prop YES floors (10+ pts, 2+ reb, 1+ threes) are the main thing sinking big stacks and to favor alt game lines. On the frozen Nov 29 82 legs, rebounds did badly (17/28 vs ask 0.740; 2+ 4/8 vs 0.755, 4+ 4/8 vs 0.729). All PTS legs were 16/18 vs 0.686; that is not "points floors." 5+/10+ floors went 14/14 vs 0.709; the two PTS misses were 15+ and 25+. One night, no CI. In earlier history (real_legs_graded.json, NBA pregame YES, date != Nov 29, ask present, hit in {0,1}): REB floors <=4 173/189 = 0.915 vs ask 0.881 (13 dates; parent date-cluster bootstrap seed 1, 2000 draws CI [+1.1, +7.6] pts). Src mix 136 rules_eval_hist / 49 real_bets / 4 rules_eval_final. PTS <=10 35/43 = 0.814 vs 0.798; 3PT 1+ 80/97 = 0.825 vs 0.834. The routine's "all props with ask <0.80 79/100 vs 0.704" does NOT reproduce: all such legs 146/208 vs 0.698 (CI [-5.9, +5.0]); real_bets 12/26 vs 0.610 (CI [-41.2, +2.4]); rules_eval_hist 102/137 vs 0.708. History REB==2 ask 0.888 (118/127); Nov 29 REB 2+ ask 0.755. The price gap is real. Whether cheap floors "ran above ask" is not supported on real tickets. The standing-order claim that every 250x+ ticket lost on one or two prop floors is false for the five 750x (misses 8/6/4/7/6). Parent-corrected after run 15.
- **Test:** Paper only. (1) On real_legs_graded.json plus the 82 Nov 29 legs, fit hit - ask by stat type x ask band (<0.80, 0.80-0.90, 0.90+) x role (starter / bench, if on disk), game-date cluster bootstrap 2,000 draws, split by src (rules_eval_hist vs real_bets) and report each separately. (2) Head-to-head: same ask band, REB vs PTS vs AST vs 3PT. (3) Forward: score every future real-ticket prop leg under IDEA-52's auto-prereg for 10 NBA nights. Do not change the builder until (3) is in.
- **Data needed:** research/strategy_lab/real_legs_graded.json (have, 2,168 rows); research/ideas/PREREG_NBA750x_LEGS_2026-11-29_legs.csv + research/strategy_lab/exp25_cache/idea44_results_raw.json (have); starter flag / minutes (check on disk).
- **Success metric:** Stat-type effect: within the same ask band, REB floors hit - ask below PTS floors with a cluster CI excluding 0 in both sources -> keep the lesson. If the stat gap disappears once ask band is controlled, rewrite the lesson as a price-band rule (e.g. no floor legs under 0.80 ask in big stacks) instead of a stat ban.
- **Risk:** Low money risk (paper). Risk of arguing against a fresh coaching lesson on in-sample data; rules_eval_hist may be a selected backtest, which inflates history.
- **Strongest counterargument:** History is in-sample and partly selected by earlier rules; Nov 29 is the only fully frozen forward night and it does show REB floors failing. Also the earlier tickets were lower-multiple, so their floors were safer players; a 750x builder may be forced into cheap floors anyway, so a band rule and a stat rule could give the same tickets.
- **Evidence:**
  - real_legs_graded.json counts recomputed run 15 (NBA, pregame, side yes, unique ticker, date != 2026-11-29).
  - Exp 26 / PREREG CSV breakdown by stat (run 15).
  - BLAINE_STANDING_ORDERS.md lesson added 21:21 PT Nov 29 (commit a65642e2b).
- **Dedupe:** Related to IDEA-11 (blacklist totals/PRA), -20 (category whitelist), -29 (price band), -10 (rebound rungs). New: tests the 9:20 PM lesson directly and asks stat-type vs price-band. Not in PLAYBOOK/IDEA_QUEUE/scout (grep prop floor / price band).
- **Status:** sent 2026-11-29T22:30-08:00 to Strategy Lab and Model Researcher (parent-corrected, not verbatim). 173/188 and 79/100 vs 0.704 were not sent. Cycle 19 Exp 27 parent-verified: neither price nor stat hyp supported. In-sample lead only. Series KXNBAREB- REB line<=4 is 173/188 @0.881 +3.89 [+1.62, +8.39]; 173/189 added one KXNBAREBPROT miss. Lesson "one or two" still false. 8 of 14 >=250x settle-note first kills were NBA YES floors; 750x floor-miss counts 7/5/0/6/5. No builder or standing-order change.

## Test whether floor legs miss on minutes, not rate: model low-floor props as a mixture over minutes (blowout risk, minutes volatility, foul trouble)  (IDEA-2026-11-29-51)
- **Bucket:** model · **Priority:** 6/10 · **Confidence:** Low-moderate (~40%) that it improves floor-leg calibration out of sample. Plausible mechanism, no on-disk test yet.
- **Hypothesis:** Untested. A 2+ rebound or 5+ point floor almost always hits if the player plays normal minutes, so misses should cluster in games where minutes collapsed (blowouts, foul trouble, injury exit, role cut). If the model prices floors from a per-minute rate times expected minutes, it underweights the left tail of minutes. A mixture model (P(normal minutes) x P(hit | normal) + P(short minutes) x P(hit | short)), driven by game spread magnitude, the player's L10 minutes spread and bench/starter status, should fix low-floor calibration more than any per-minute feature.
- **Test:** (1) For every missed low-floor leg in real_legs_graded.json + Nov 29 (REB<=4, PTS<=10, AST<=3, 3PT 1+), pull actual minutes and compare with the player's L10 average; report the share of misses with minutes < 70% of L10, vs the same share for hits. (2) If misses are minutes-driven, add |pregame spread| (KXNBAGAME close), L10 minutes coefficient of variation and starter flag to the floor model (or as features on top of the de-vig offset in IDEA-36). Date-split train/test; Brier and log loss on floor legs only.
- **Data needed:** Box-score minutes per player-game (check data/ and odds_hist.db; else a public box-score source); KXNBAGAME prices (Exp 25 cache has hourly candles for Nov 1-28); real_legs_graded.json.
- **Success metric:** Step 1: miss share with short minutes clearly higher than hit share (e.g. 2x). Step 2: OOS Brier gain on floor legs with date-cluster CI excluding 0, and calibration slope closer to 1.
- **Risk:** Data join work; a minutes feature built from post-game minutes leaks, so only pregame inputs (spread, L10 CV, starter flag) may enter the model.
- **Strongest counterargument:** Kalshi floor prices likely already price blowout risk (Exp 25 found close vs T-6h Brier gain ~0, markets are not slow). The gain may be zero against the market even if the mechanism is real.
- **Evidence:**
  - Nov 29 misses that killed today250x B1/B2: Darius Garland 2+ reb, Brandon Ingram 10+ pts (combos.jsonl settlement notes). Parent: these name the missed legs only. No minutes were pulled. Not evidence of a minutes mechanism.
  - Exp 25 cache: KXNBAGAME hourly candles Nov 1-28.
- **Dedupe:** Not in ideas.jsonl; PLAYBOOK has a generic "blowout risk" mention, scout has a CBB blowout claim; no minutes-mixture floor model in IDEA_QUEUE (grep blowout/minutes mixture). Complements IDEA-36.
- **Status:** sent 2026-11-29T22:30-08:00 to Model Researcher (parent-corrected; hypothesis, not a finding). Typo follow-up: Exp 26 CI includes 0. Model Researcher did not run it and will not, as specified: using y to decide whether to fit, and including Nov 29, would peek. Later test would need its own prereg, date-split, Nov 29 held out, SL lane, no production change.

## Standing auto-prereg: freeze every real ticket's legs (ask, model p) before first tip, every night, and keep one pooled scoreboard, so leg-level evidence builds without manual preregs  (IDEA-2026-11-29-52)
- **Bucket:** process · **Priority:** 7/10 · **Confidence:** High (~85%) that it is needed: one night gives CIs of about +/-13 pts. Moderate on the night count below, which is a rough estimate.
- **Hypothesis:** IDEA-44 took a manual freeze and a full cycle to score one night: P1 CI [-12.38, +13.49] on 82 legs / 10 games. Cluster CI half-width shrinks roughly with 1/sqrt(games), so reaching about +/-4 pts needs roughly (13/4)^2 ~ 10x the games: about 100 games, roughly 10 nights like Nov 29 (rough, assumes similar per-game variance). That is only reachable if every night is frozen automatically. Standing orders already require forward preregs for promotion.
- **Test:** Paper only, read-only. A small script (research/, not the engine) runs at T-30 min before each night's first tip and at each placement: copies leg ticker, side, live ask, model p, ticket id and timestamp from data/real_bets/*_legs.json into research/prereg_auto/<date>.csv with a sha1, never edited after. A nightly scorer adds Kalshi results and updates one pooled table: hit - ask overall, by stat x ask band (feeds IDEA-50), and model>=ask vs model<ask (IDEA-44 rule), game-date cluster CIs. Legs placed after first tip are frozen at their own placement time and tagged.
- **Data needed:** data/real_bets/*_legs.json (have); public Kalshi market results (read-only GET, already used in Exp 25/26).
- **Success metric:** Every real-ticket leg from Dec 1 on appears in a frozen file stamped before its game starts (100% coverage). After ~10 NBA nights, report pooled P1 and S1 with CI half-width near +/-4 pts.
- **Risk:** Low. Must not touch live daemons or DBs; reading legs files only. A freeze that misses late-built tickets biases the sample, so coverage must be checked nightly.
- **Strongest counterargument:** Real-ticket legs are chosen by a builder that saw prices, so even a perfect freeze measures our selection, not the market as a whole; and ~10 nights at current pace is 1-2 weeks during which tickets keep going out unproven.
- **Evidence:**
  - Exp 26 results JSON (P1 CI, n=82, 10 games).
  - PREREG_NBA750x_LEGS_2026-11-29.md (manual freeze pattern).
- **Dedupe:** Generalizes IDEA-28/-44 one-off preregs and IDEA-39 (extend snapshots). No auto/standing prereg in PLAYBOOK, IDEA_QUEUE, EXPERIMENT_LOG or scout (grep auto-freeze/standing prereg).
- **Status:** sent 2026-11-29T22:30-08:00 to Strategy Lab (parent-corrected). +/-4 in ~10 nights is a 1/sqrt(n) sketch. Read-only, no daemon. Cycle 19: SL logged as process only. No prereg_auto, no daemon, no Nov 29 backfill.

### Evidence notes added (run 15)
- **IDEA-2026-11-29-44**: Ideas Bot breakdown of the same 82 legs (descriptive, no CIs): REB 17/28 hit vs mean ask 0.740 (-13.3 pts; 2+ reb 4/8, 4+ reb 4/8); PTS 16/18 vs 0.686 (+20.3; 5+ and 10+ floors 14/14); AST 11/14 vs 0.716; 3PT 16/22 vs 0.721. Source: PREREG csv + exp25_cache/idea44_results_raw.json.
- **IDEA-2026-11-29-46**: NBA750x T1-T5 (Exp 26): misses 8/6/4/7/6, none a one-miss. Expected misses at the frozen live asks (sum of 1-ask): T1 6.52, T2 6.33, T3 5.90, T4 6.41, T5 6.52. Actual misses were in line with the asks, so these were not one-unlucky-leg tickets. That is not the same as the parlays being fairly priced. Filled all-in (max_payout/stake) was T1 445.08x, T2 424.83x, T3 467.34x, T4 389.46x, T5 406.38x vs frozen CSV ask-product 1799/1632/2206/1742/1875x and receipt posted_mult 1799.39/1631.72/2205.99/1692.62/1976.05. Independence assumed, not EV.
- **IDEA-2026-11-29-42**: NBA750x T1-T5: frozen CSV group ask products give independence-assumed fair multiples 1799x, 1632x, 2206x, 1742x, 1875x. Receipt live_ask / posted_mult are 1799.39, 1631.72, 2205.99, 1692.62, 1976.05. Filled all-in 445.08, 424.83, 467.34, 389.46, 406.38. Not EV. Proposal: show Blaine expected misses and fair-vs-quoted multiple before every big ticket.
- **IDEA-2026-11-28-10**: Nov 29 frozen 82 NBA legs: rebounds were the worst stat, 17/28 vs mean ask 0.740. But earlier history (real_legs_graded.json, NBA pregame YES, Nov 29 excluded, unique tickers) has REB floors <=4 at 173/189 = 0.915 vs ask 0.881 over 13 dates. Mixed sources (136 rules_eval_hist, 49 real_bets, 4 rules_eval_final), in-sample. Parent date-cluster CI [+1.1, +7.6]. See IDEA-50.
- **IDEA-2026-11-29-29**: Nov 29 frozen 82 NBA legs by ask band (one night, no CIs): 0.50-0.65 9/13 vs 0.568; 0.65-0.75 24/32 vs 0.707; 0.75+ 27/37 vs 0.782. The cheap band ran above ask and the 0.75+ band below it, opposite to this rule on this night.

## Expected-miss label on every hunt: today's 250x+ quotes sat at E[misses]≈5–7 even as leg count went 16 to 81. Paper two-arm: show the min-E[misses] quote beside the payout-target quote.  (IDEA-2026-11-29-53)
- **Bucket:** construction · **Priority:** 8/10 · **Confidence:** High on today's quote-file counts. Low that 250x exists at E[misses]<=2. One day, hunter-selected.
- **Hypothesis:** E[misses]=sum(1-live_ask) does not need independence. On Nov 29 quote files: nov29_750x 8 variants, 16-26 legs, E[misses] 5.76-6.56, all quoted 357-455x, 0 legs with ask>=0.99. today250x_two 33 variants, 40-50 legs, E[misses] 5.01-6.99; the 17 with quoted>=250x were 5.81-6.99; lowest E[misses] 5.01 quoted only 83.33x. 70/1437 asks >=0.99, so those E[misses] are slightly understated. today500_250 12 variants, 45-81 legs, E[misses] 5.53-6.84; quoted>=250 n=9 were 5.69-6.84. live500x 4 variants 4.40-5.56. live40plus quoted>=250 n=6 were 5.66-9.23. Only F_p90only had E[misses]<3: 21 legs, mean ask 0.889, E[misses] 2.33, quoted 12.5x, all-in 11.74x, 1:48 PM PT. NFL1000x T1-T4 filled tickets E[misses] 6.88/6.79/6.89/6.77. Adding legs to hit 40+ or a higher posted multiple did not make the 250x+ arm safer. A ticket with E[misses]<=1 on 40 legs needs mean ask >=0.975. That is not what got built.
- **Test:** Paper, quote-only, no new RFQs, no builder change, no fills. (1) SL confirm the E[misses] table from research/live_snipe/*/rfqs.json. (2) Extend to earlier RFQ logs (c1_rfq_quotes.json, safe_leg_requote_log.jsonl) where every leg has a quote-time ask: E[misses] vs quoted multiple vs n. (3) On the next hunt, log two constructions from the same quote window: Arm S = lowest E[misses] among n>=40 (standing order), Arm X = payout target. Report both quoted/all-in and E[misses] before any accept. Do not use Nov 29 settlements to choose the rule. Success metric: whether any quote has E[misses]<=2 and all-in>=100x, and whether Arm S and Arm X are different tickets. Risk: still not EV; correlation does not change E[misses] but does change P(zero misses).
- **Data needed:** research/live_snipe/*/rfqs.json (have, parent recomputed). c1_rfq_quotes.json and safe_leg_requote_log.jsonl for the extension.
- **Success metric:** Descriptive first. A 250x+ quote with E[misses]<=2 would contradict the 'safety and payout come from the same stack' assumption. Absence on one day does not prove it is impossible.
- **Risk:** Selected by the hunter. Asks of 1.0 understate E[misses]. Quote is not a fill. Not EV.
- **Strongest counterargument:** live40plus C_p75_55 reached E[misses] 9.23 at quoted 2000x, so expected misses are not a constant of Kalshi, only of these hunts. A different family (alt game lines, per the 9:20 PM lesson) might move E[misses] and the quote together. Maker yes-price floor ~0.002 may force ~6 expected misses to reach 250x+ on NBA prop stacks. Overlaps IDEA-22, -42, -43, -49. New fact is the flat E[misses] vs n on today's 250x+ arm.
- **Evidence:**
  - Parent recompute Nov 29 ~10:30 PM PT from research/live_snipe/{nov29_750x,nov29_today250x_two,nov29_today500_250,nov29_live40plus,nov29_live500x}/rfqs.json and data/real_bets/kalshi_nov29_NFL1000x_T*_legs.json. Quote-only. No settlements used to choose this.
- **Dedupe:** Related to IDEA-22 (leg-count vs markup), -42 (markup gate), -43 (yes-price floor), -49 (binding constraint). New: E[misses] did not fall when n rose from 16 to 81 on the 250x+ arm. Not in PLAYBOOK as this measurement.
- **Status:** sent 2026-11-29T22:28-08:00 to Strategy Lab (parent; quote-only, no RFQs, no builder change). Cycle 19 Exp 28 parent-verified. Ask 1 holds. Ask 2: no qualifying quoted>=250 variant had E[misses] < 4.40 (live E_trim 12 legs). Pregame min 5.67. Correction: 154 rows E/ln(posted) median 0.901, corr 0.943. A payout target largely pins E[misses]; n 16 to 81 not lowering E is mostly that arithmetic, not a Kalshi constant. Not EV. Arm S vs Arm X proposal only, not implemented.

## Run 20 (2026-11-30 ~8:40 AM PT)

Trigger: SL Cycle 20 (Exp 29-31) scored scout #61/#69/#70; #70 used IDEA-01 design.

## Tick-quantum credit: near 1000x, adding a leg moves the combo quote by about one tick whatever the leg's price. So a 0.93+ leg added at the tick floor may pay more than its fair cost (the "safe leg jumps the payout" quirk). Test it at quote <=0.0012 only.  (IDEA-2026-11-30-54)
- **Bucket:** construction · **Priority:** 9/10 · **Confidence:** High (~85%) that Nov 29 pair multipliers are tick ratios. Low (~25%) that safe legs get a full tick often enough to be +EV. One night, 3 sources, overlapping pairs.
- **Hypothesis:** Exp 31 pairs (exp31_scout70_results.json, 49 with added ask): quote multiplier m = Q_variant/Q_base lands on small-integer ratios (1.0, 15/14=1.0714, 14/13=1.0769, 1.1, 10/9=1.1111, 9/8=1.125, 1.2) and barely depends on the added leg's ask. OLS of ln(m) on -ln(ask): slope 0.176, intercept 0.069 (a fair maker would give slope 1, intercept 0). Through-origin credit ratio 0.391 (naive pair bootstrap 90% 0.327-0.469, pairs not independent). Example: ask 0.89 leg got m 1.0714 (fair 1.124); ask 0.62 legs got m 1.10-1.17 (fair 1.61). If makers move about one tick (5-11% near 0.0010-0.0020) per added leg, then at the tick floor a leg with ask >=0.92 (fair <1.087) that still earns one tick has U = ln(m)+ln(ask) > 0, while a leg with ask <=0.85 always loses.
- **Test:** Quote-only, folds into IDEA-01 (no extra RFQ budget): when a hunt already sits at quoted yes price <=0.0012, add 3-5 variants = base + one leg with ask >=0.93 from an unstarted game, plus one base repeat. Record ticks moved. Read-only now: SL check (1) share of the 49 m values that equal a ratio of integer ticks of the base quote, (2) ln(m) vs -ln(ask) split by base quote <=0.0012 vs >0.0012 if any lower-multiple pairs exist in c1_rfq_quotes.json / live_snipe rfqs.json. Do not use settlements.
- **Data needed:** exp31_scout70_results.json pairs (have). safe_leg_requote_log.jsonl and research/live_snipe/*/rfqs.json (have). New: >=0.93-ask variant quotes at the tick floor on >=10 nights.
- **Success metric:** Safe-leg variants at quote <=0.0012: mean U > repeat-noise band (beyond +/-1 tick) with CI > 0 over >=10 nights. Read-only check passes if m is tick-ratio in >=90% of pairs and slope of ln m on -ln a stays well below 1.
- **Risk:** More legs means more misses; E[misses] already sits at 5-7 (IDEA-53). Makers may skip quoting or drop a tick on safe legs. One tick of noise on repeat equals the whole effect.
- **Strongest counterargument:** The flat credit may be makers ignoring all but the riskiest legs, so a safe leg could get m=1.0 (zero ticks, U=ln a<0). Several Nov 29 pairs did show m=1.0. Also these pairs are mostly posted-multiple ladder steps, not single safe legs.
- **Evidence:** exp31_scout70_results.json pairs list (m, a, U) and noise_pairs; EXPERIMENT_LOG Cycle 20 C. Regression numbers computed by Ideas Bot run 20 from that JSON.
- **Dedupe:** Extends IDEA-01 (safe-leg requote) with a tick mechanism and a specific regime (quote <=0.0012). Different from IDEA-30 (drop a leg, lost) and scout #70 (Kelly-active rule, not testable). Not in PLAYBOOK or IDEA_QUEUE (grep tick/credit ratio).
- **Status:** testing. SL Exp 35/35b ~8:32-8:39 AM PT Nov 30; parent verified 8:45 AM PT. Tick move is not "about one tick": on the 49, 0 ticks 3 (6.1%), 1 tick 20 (40.8%), 2+ 26 (53.1%, one of those is -2). On the 70: 0/1/2+ = 4/22/44. m=1.0 is exactly 0 ticks. Variant YES on the 49 is 0.0008-0.0032. Still 0 asks >=0.90 on the 49. Other logs: 4 ask>=0.90 pairs. The only floor pair (YES<=0.0012) is live already-hit Allen 8+ REB (cur_stat 8.0), 15/44 then 16/44 shared asks moved, not scoreable. Achiuwa 2+ REB is unstarted ask 0.90 but YES 0.0018, 8/40 asks changed and tc 11000->13000. Green 2+ REB is the only ask/tc-controlled >=0.90 pair (0 ticks, U=-0.030) but it is in-game (1 REB, 1st Q) and YES 0.0018. IDEA-01 bar not met. Do not extrapolate U>0 at the floor. No RFQs. No builder change. See ideas.jsonl result.

## CBB data stale since Nov 3: games.parquet (rebuilt Nov 29) has 212 of 1,568 played 2026-27 games final, and current_predictions.parquet only covers Nov 1-6. Add a freshness gate before any CBB leg or CBB holdout.  (IDEA-2026-11-30-55)
- **Bucket:** model · **Priority:** 9/10 · **Confidence:** High (~95%) on the file facts. Unknown whether the live CBB leg path reads these files (research/college_pregame_2026-11-28/map_markets.py references them; production path not checked).
- **Hypothesis:** data/cbb/coverage.json and games.parquet: season 2027 = 6,070 games, 212 final; of 1,568 games starting before Nov 29, 1,356 still state=pre; last final start 2026-11-04 03:00 UTC (Nov 3 PT). closing_lines.parquet 2027 = 140 DraftKings closes, all fetched Nov 4. current_predictions.parquet (304 rows, written Nov 29 15:18) has start_utc Nov 1 to Nov 6 only. model_config prior_games 8.0, so ratings would still be close to preseason priors with no results after Nov 3. Exp 30 CBB "HOLDOUT 2027" (140 games) is opening weekend only. Three Nov 28 real combos mention CBB in data/real_kalshi_combos.jsonl.
- **Test:** MR: (1) find which file the CBB leg pricer reads at build time and its max final date. (2) Rerun the CBB collector so 2026-27 finals reach yesterday. (3) Add a check: block CBB legs and flag any CBB holdout when max final date < today-2 or finals/played < 0.9. (4) Same check for NBA/NHL/NFL feeds. SL: relabel Exp 30 CBB holdout as "Nov 1-3, 2026 only".
- **Data needed:** data/cbb/*.parquet, coverage.json, closing_coverage.json (have). Collector rerun (MR side).
- **Success metric:** After refresh, 2027 finals roughly equal played games through yesterday. Gate trips on stale data in a dry run. Then score the refreshed CBB model on Nov 4-29 games vs closes (pre-registered, not used to pick bets).
- **Risk:** Low; read and refresh only. Refresh must not touch live daemons or live DBs.
- **Strongest counterargument:** Production CBB legs may come from a different, fresh pipeline (e.g. gamelines_certified), in which case only research holdouts are hurt. CBB is a small share of our tickets.
- **Evidence:** Ideas Bot run 20 reads of data/cbb/coverage.json, closing_coverage.json, games.parquet, current_predictions.parquet, closing_lines.parquet (mtimes Nov 4 / Nov 29).
- **Dedupe:** No staleness note in IDEA_QUEUE, PLAYBOOK, EXPERIMENT_LOG or FINDINGS (grep games.parquet/current_predictions). Not in ideas.jsonl.
- **Status:** testing. Sent to Model Researcher (action) and Strategy Lab (FYI) 8:25 AM PT Nov 30 (action) and Strategy Lab (FYI) 8:25 AM PT Nov 30. Parent verified file counts. current_predictions start_utc is Nov 1 14:30Z-Nov 6 03:30Z (Nov 1-5 PT). Exp 32 CBB holdout is 5,714 of season 2026 plus the same 140, not Nov 1-3 only. Scoreboard JSONs exist through Nov 29. See send_note in ideas.jsonl. MR replied ~8:28 AM PT; parent verified. Research model.py reads the stale parquet. Certified CBB game-line path uses history_snapshot.json max date Nov 4 and should return None when stale; Bet Placer call not traced. Scoreboards already have 1506 STATUS_FINAL gids (1500 in games, 212 post / 1288 still pre, 6 missing). 212 = Nov 1-3 boards only. schedule/box 2027 finals=184. No prepare.py run, no rewrite. No production gate while CURRENT 4 is OPEN. See ideas.jsonl result.

## Holdout label rule: every lab verdict prints the holdout date span and days, not just the season name, and auto-flags holdouts under 14 days.  (IDEA-2026-11-30-56)
- **Bucket:** process · **Priority:** 6/10 · **Confidence:** High (~80%) it prevents misreads like Exp 30 CBB "HOLDOUT 2027" = 3 days. Low cost.
- **Hypothesis:** Exp 30 called 140 CBB games "HOLDOUT 2027"; all are Nov 1-3 (see IDEA-55). Exp 29 TEST was 11 days. A season label hides how thin and how early a holdout is, and early-season samples can flip sign (CBB holdout cells all negative vs all positive in TRAIN).
- **Test:** SL adds date_min, date_max, n_days, n_games to each *_results.json and the log verdict line; flags n_days<14. Back-fill Exp 26-31.
- **Data needed:** Existing results JSONs.
- **Success metric:** 100% of new verdicts carry the span; flagged holdouts are not called confirmed/refuted, only "too short".
- **Risk:** None beyond a little time.
- **Strongest counterargument:** SL already writes n and CIs, and wide CIs already signal thin data; the label may add little.
- **Evidence:** EXPERIMENT_LOG Cycle 20 B; data/cbb games.parquet date check.
- **Dedupe:** Not in PLAYBOOK/IDEA_QUEUE. Related to scout #76 (anytime-valid gates) but simpler.
- **Status:** testing (process rule adopted by SL going forward; Exp 26-31 backfill not done). Parent recomputed windows 8:45 AM PT Nov 30. Exp 30 CBB HO and Exp 32 standing HO: 2026-11-01 to 2026-11-03, 3 days, 140 games, TOO SHORT. Exp 32 as-run HO: 2025-11-03 to 2026-11-03, 150 days, 5,854 (5,714 of 2025-26 + 140), not Nov 1-3 only. Exp 33 as-run AF-late cell: 2025-12-14 to 2026-01-25, 13 days, 32 games, TOO SHORT. Descriptive 2021-26 D=-2.123 (CI from SL exp34 [-4.54, +0.16]). No 2026-27 late HO; week 15 starts Dec 17. No builder change. See ideas.jsonl result.

### Evidence notes added (run 20)
- **IDEA-2026-11-28-01** (testing): Run 20 (Nov 30): SL Cycle 20 Exp 31 scored the design read-only via scout #70: NOT TESTABLE. 70 matched pairs, all Nov 29, 0 added asks >=0.90 (parent: 0.60-0.89, median 0.79). Repeat-base noise sd 0.147 n=16. Bar (>=40 safe variants, >=10 nights) not met. See IDEA-54 for the tick mechanism. SL Exp 35b (parent 8:45 AM PT): still 0 controlled unstarted ask>=0.90 pairs at YES<=0.0012. Allen is already-hit live; Achiuwa unstarted but uncontrolled (asks + tc); Green controlled but in-game, 0 ticks, U=-0.030. Bar still not met. No RFQs.
- **IDEA-2026-11-28-22** (testing): Run 20: Exp 31 pairs (n=49, one night, Ideas Bot banding of exp31_scout70_results.json): mean U by added ask 0.60-0.75 -0.253 (n=18), 0.75-0.82 -0.122 (n=15), 0.82-0.90 -0.092 (n=16). Overall mean U -0.160. If U=-0.16 held, a leg adds EV only when p > ask x e^0.16 ~ 1.17 x ask (ask 0.79 needs p>0.92). Pairs overlap; one night.
- **IDEA-2026-11-29-29** (testing): Run 20: counter-evidence for the 85c+ half. SL Exp 29 (scout #61): k_legs 0.90 rung n=919, 810 hits, hit-ask -1.86 pts [-3.81,-0.05] day-cluster. Ideas Bot split of the same rows: NO side 0.8907 (n=668), YES side 0.8566 (n=251).
- **IDEA-2026-11-28-02** (sent): Run 20: Exp 31 repeat-base pairs: 8/16 identical quote (parent count of N==0; routine said 10/16), most nonzero moves are one tick (+/-0.0953 = 11/10), one -0.53 outlier drives sd 0.147. Requoting the same set mostly lands on the same tick; any best-of-N gain is about one tick, not 10x.
- **IDEA-2026-11-29-36** (testing): Run 20: k_legs ask 0.90 rung (Ideas Bot, in-sample, no CI): legs with model_p in [0.90,0.95] hit 221/253=0.8735 vs model_p in [0.01,0.90] hit 548/619=0.8853. The 619 drops 3 model_p==0 rows; including them, model_p<=0.90 is 549/622=0.8826. Model edge at this rung shows no positive signal. Supports market-offset training; not a test.

## Run 21 (2026-11-30 ~10:20 AM PT): feedback only, no new ideas
- Why no new ideas: the only new results were SL replies on IDEA-54 and IDEA-56. I checked a follow-up (rounding up ticks) on exp35 pairs and it failed (actual <= fair in 48/49), so I did not log it.
- **IDEA-2026-11-30-56** -> won: Run 21: SL Cycle 21 (~08:27-08:40 PT) ADOPTED: any holdout with n_days<14 is TOO SHORT (neither confirmed nor refuted). Applied to Exp 30/32 CBB HO (3 days) and Exp 33 (13 days).
- **IDEA-2026-11-30-54** -> inconclusive: Run 21: SL exp35 confirmed all 70 m are YES-grid ratios, but "about one tick" is wrong: of 49 pairs 0 ticks 3, 1 tick 20, 2+ 26. Only clean safe pair: Green 2+ REB ask 0.97 at YES 0.0018 got 0 ticks (U -0.031). Ideas Bot on exp35 pairs: actual ticks vs fair ticks yes_b*(1-a)/0.0001: through-origin pass-through k=0.365, corr 0.632, actual <= fair in 98% (48/49); act minus round(fair) is -1 in 19/49 and >0 in 1/49. Makers pass about a third of a leg's fair move and round down, so a safe leg whose fair move is under ~1-2 ticks gets nothing. Leaning lost; no tick-floor (<=0.0012) safe-leg pair exists yet.
- **IDEA-2026-11-28-22** -> testing: Run 21: exp35 pairs: maker credit ~0.365 of the leg's fair tick move (n=49, one night, overlapping pairs). Marginal legs near the quote floor buy about a third of their fair payout.
- **IDEA-2026-11-30-55** -> testing: Run 21: no MR reply yet. data/cbb/games.parquet still mtime Nov 29 15:18 at 10:10 AM PT. SL Cycle 21 relabeled the 140-game CBB holdout TOO SHORT. Paper-trial pipeline also stalled: no days/2026-11-30, newest leg_grades Nov 28 night, so IDEA-35 night 2 cannot be scored.

## Run 25 (2026-11-30 ~6:20 PM PT)
Trigger: SL Cycle 25 (Exp 39). IDEA-35 night 2: top bucket n=96 +1.71 pts [-5.98,+8.35], no verdict (2/10 nights). Paper-trial build stopped, so IDEA-35 and EXP21 die inconclusive without a substitute nightly source (Blaine's call). Paper 11-29 big tickets all lost (T500 31W/3L). Two new ideas.

## Fixed look schedule for every forward prereg, plus an audit of past promotions made on nightly 90% LCB re-reads  (IDEA-2026-11-30-57)

- **hypothesis:** Exp 39F (sim, zero edge): re-reading '>=40 games, 90% LCB>0' every night false-promotes 28.5% (NBA) / 31.2% (NHL) within 30 nights vs 10.5% / 11.3% at a single look. Any rule or 'lead' promoted that way since Nov 6 has a ~3x inflated false-positive rate.
- **test:** (1) List every promotion/adoption in EXPERIMENT_LOG and PLAYBOOK (e.g. alt_ladder_v1 leg_prob, min-prob floors, category whitelists). Tag each: single preregistered look vs repeated looks. (2) Re-score each repeated-look item at its first preregistered n only. (3) From now, each forward prereg (IDEA-35, EXP21, IDEA-37) declares its looks up front: one final look, or one interim at half-n with a stricter bar (e.g. 99% LCB), or SL's wide-lambda e-process as a shadow column.
- **data_needed:** EXPERIMENT_LOG.md, PLAYBOOK.md, exp39_scout76_eprocess.py and results.
- **success_metric:** Audit table with every promotion tagged; count of repeated-look promotions that fail at their first preregistered n; all open preregs carry a declared look schedule before their next read.
- **risk:** Low (research only). Could demote a rule that is actually fine.
- **counterargument:** The 30% figure is a simulation on i.i.d. games with a uniform edge and no slate shocks, and SL's prereg Gate B failed only from a mis-tuned lambda grid; real promotions also had other checks (holdouts), so the true inflation may be smaller.
- **confidence:** High (~85%) the audit finds at least one past call made on repeated looks (Exp 39F sim says nightly re-reads ~triple false promotions). Low (~30%) any current rule gets reversed.
- **dedupe:** Not in ideas 01-56 (IDEA-52 auto-prereg and -56 holdout label are different). Builds on scout #76 test; SL flagged wide-lambda e-process as a lead, the audit of past promotions is new.
- **status:** sent to Strategy Lab 6:14 PM PT Nov 30 (parent-verified). Waiting on audit + look schedules.

## Stop reporting raw-model EV on NBA prop tickets: A14's printed EV 1.234 is ~0.96 at the asks. Print ask-anchored EV (leg_prob) and test whether NBA model-over-ask is a fade signal  (IDEA-2026-11-30-58)

- **hypothesis:** Tonight's A14 (14 NBA prop legs) logs model_EV 1.234 because model_joint 0.4415 vs ask_joint 0.3444: the raw model sits above the ask on 12 of 14 legs (mean +1.64 pts/leg). At the asks, EV = 0.3444 x 2.80 filled = ~0.96. BIG44: ask_joint 0.00438 x 173.13 = ~0.76 (model_EV 0.812/0.833). Exp 39C: raw NBA prop model is worse than the ask (Brier +0.01158 [+0.0056,+0.0177], n=5,604, 15 games) and model_p>=.95 legs hit -5.14 pts vs ask (n=50). So the EV number Blaine sees is driven by the part of the model the lab says is worse than the market.
- **test:** (1) In receipts/combos rows, add ev_ask = ask_joint x filled_allin_mult and ev_legprob = prod(promoted leg_prob) x filled_allin_mult next to model_EV; recompute for all 190 combos rows that have legs. (2) Paper only: on graded NBA prop legs (11-28/29 forward plus later), bucket (raw model - ask) and report hit - ask per bucket, game-clustered, preregistered single look at >=40 games. If the top bucket is <=0, use model-over-ask as an exclusion flag in leg selection.
- **data_needed:** data/real_bets receipts (legs with live_ask, model_p), real_kalshi_combos.jsonl, alt_ladder_v1.json, SL forward leg grades (exp39_cache).
- **success_metric:** (1) Every new receipt prints ev_ask and ev_legprob; realized ROI over settled tickets compared against each EV label (whichever is closer wins). (2) Fade test: top model-over-ask bucket hit - ask with 90% CI below 0 at the declared look.
- **risk:** Low. Showing a lower EV may push Blaine off tickets he likes; that is the point if it is honest.
- **counterargument:** The 1.64-pt per-leg gap is small and the 15-game CI is short; the raw model could still be right on rebound rungs specifically (A14 is mostly KXNBAREB), and Exp 39C pooled all NBA props. Also A14's fill at 100.8% of posted is unusually good, so the markup isn't the issue here, the leg probabilities are.
- **confidence:** High (~80%) the raw-model EV label overstates EV on NBA prop tickets. Low-moderate (~35%) NBA model-over-ask legs actually hit below ask (a fade signal).
- **dedupe:** IDEA-42 (price paid / product of asks markup gate) measures maker cut, not which probability the EV uses; IDEA-44 tested model-vs-ask sign on 83 legs (inconclusive) - this re-runs it on the much larger SL forward set with a declared look.
- **status:** sent to Strategy Lab and Model Researcher 6:14 PM PT Nov 30 (parent-verified A14/BIG44 EVs and Exp 39C). Waiting on ev_ask/ev_legprob columns, fade test, and rebound-rung check.


## Run 26 (2026-11-30 ~8:10 PM PT)
Trigger: SL reply on IDEA-57/58 (Exp 41/41b/42). IDEA-58 won (Part A EV numbers confirmed; fade not shown). IDEA-57 inconclusive (no live rule promoted by peeking; look schedules proposed). Three build-on ideas.

## Close the 0.90-0.99 blind spot: k_legs asks stop at 0.90, but our safe legs are bought at 0.79-0.98. Build a graded set of settled 0.90-0.99 legs before trusting any safe-stack rule  (IDEA-2026-11-30-59)

- **hypothesis:** Every safe-leg, min-prob and safe-stack rule (A14 is 9/14 KXNBAREB at mostly 0.9+) rests on data that has no legs above 0.90. Exp 38/39D say >=.80 legs lose ~1-3c after fees, but the 0.90-0.99 band is untested, and that is where the favourite-longshot bias, if any, would sit.
- **test:** (1) Find why k_legs caps at 0.90 (snapshot filter vs source). (2) Read-only: for settled Nov 6-30 NBA/NHL prop markets whose pregame ask (one fixed time, e.g. T-60 from recorder snapshots or the real receipts' live_ask) was 0.90-0.99, grade YES/NO. (3) Report fee-adjusted hit - ask by 0.90-0.93 / 0.93-0.96 / 0.96-0.99 and by category (REB/PTS/3PT/AST), game-clustered, one declared look. Window must pass IDEA-56 (>=14 days).
- **data_needed:** k_legs build code, recorder snapshots or Kalshi read-only GET of settled markets, real receipts' leg asks, fee schedule.
- **success_metric:** A graded 0.90-0.99 table with >=40 games per band. Adopt nothing unless a band's fee-adjusted 90% LCB > 0; otherwise record that safe legs are ~fair at best and price stacks at the ask.
- **risk:** Low (read-only research). Kalshi GET rate limits (SL hit 429 once).
- **counterargument:** At 0.95 a fair leg hits 95 of 100; detecting a 1-pt edge needs thousands of legs and many games, so the answer may be 'no detectable edge' for weeks. Also these legs' value in a combo comes from the maker quote, not the single-leg edge (IDEA-01/-54).
- **confidence:** High (~85%) the gap is real and matters (SL Exp 41: 'k_legs asks top out at 0.90 ... ticket ask range is mostly not covered'). Low (~25%) the new set shows 0.93+ legs beating the ask after fees.
- **dedupe:** IDEA-29 (price band) used our own graded legs, mostly below .90; IDEA-52 freezes real-ticket legs nightly but does not build a market-wide 0.90+ set; IDEA-10 rebound filler pool is a builder idea, not a grading set.
- **status:** testing, sent to Strategy Lab and Model Researcher 8:09 PM PT Nov 30

## Safe-stack tiebreak: at ask >= .85, prefer legs where the raw model is at or below the ask; model-above-ask legs there lost 4.27 pts  (IDEA-2026-11-30-60)

- **hypothesis:** Exp 41 secondary: NBA legs with ask >= .85 and model >= ask+2 hit -4.27 pts vs ask [-8.28,-0.78], n=457, 131 games, vs -1.62 for all NBA legs. If high-ask model-above legs are worse than high-ask model-at/below legs, the builder's habit of choosing legs where the model likes them is backwards in the safe band.
- **test:** Freeze a prereg now: NBA legs ask .85-.99, split d>=+2 vs d<=0. Score on forward SL-graded legs plus IDEA-59's set, one declared look at >=40 games per arm. Report difference (above - at/below) with game-cluster CI.
- **data_needed:** SL forward leg grades, IDEA-59 set, model_p at freeze time.
- **success_metric:** Difference <= -2 pts with 90% CI below 0 -> add as a tiebreak only. Kill if CI covers 0 at the look.
- **risk:** Low; tiebreak only, no new bets.
- **counterargument:** Classic garden of forking paths: one secondary cell out of several, found after the primary was read; the overall top-minus-rest is ~0. Most likely regression to the mean.
- **confidence:** Low (~30%): it is a post-hoc secondary cut and SL found top-minus-rest +0.36 [-1.43,+2.00] overall.
- **dedupe:** Narrows IDEA-58 Part B to the safe band as a selection tiebreak; IDEA-44 was on 750x legs, not high-ask.
- **status:** testing, sent to Strategy Lab 8:09 PM PT Nov 30

## NBA threes model is biased low: where it sits 5+ pts under the ask, it was 8.1 pts too low. Fix the 3PT component's level before it feeds anything  (IDEA-2026-11-30-61)

- **hypothesis:** Exp 42 re-check of rule C5.5: NBA 3PT legs with model >=5 below ask, n=2,790: hit vs ask -1.43 (≈ all NBA), but the model was 8.1 pts too LOW [+5.5,+10.7]. The market was right and the model's 3PT probabilities are systematically low there, which also contaminates model_EV on any ticket with 3PT legs (A14 has 2, BIG44 several).
- **test:** Fit a logit intercept (and slope) shift on NBA 3PT legs Nov 6-21, score Nov 22-29+ log loss and Brier vs raw model and vs ask; flag the window under IDEA-56 (8 days < 14) and extend forward before any adoption.
- **data_needed:** k_legs NBA 3PT with model_p, SL-graded forward legs.
- **success_metric:** Recalibrated 3PT model log loss better than raw with CI excluding 0 on >=14-day holdout; report whether it reaches the ask.
- **risk:** Low. It fixes a label; it does not add a bet.
- **counterargument:** The 8.1-pt gap is a selected subset (model far below ask), so part of it is regression to the market by construction; the leg_prob already shrinks to the ask, so the practical gain may be zero.
- **confidence:** Moderate (~55%) a level/offset fix improves 3PT log loss forward; low (~15%) it creates edge over the ask.
- **dedupe:** Not in 01-58; C5.5 is the existing drop rule, this is a model calibration fix.
- **status:** testing, sent to Model Researcher 8:09 PM PT Nov 30


## Run 27 NCAAB batch

Blaine wants unbounded, testable men's college basketball ideas because he thinks Kalshi NCAAB prices have bigger gaps than NBA. The first counterargument is that this is not the same as having an edge, and the files already cut against a blanket version of the claim.

**Inventory (verified this run, America/Los_Angeles file mtimes):**

- Shared `data/cbb/games.parquet` is still stale (mtime 2026-11-29 3:18 PM PT): season 2027 n=6,070, only 212 finals, last final `game_day` 2026-11-03 (start_utc through 2026-11-04 03:00Z). `current_predictions.parquet` (304 rows) covers start_utc 2026-11-01 to 2026-11-06 only. `closing_lines.parquet` (mtime 2026-11-04 8:35 AM PT) has 17,096 ESPN explicit closes (2024=5,445, 2025=5,763, 2026=5,748, 2027=140 DraftKings, opening weekend). `oos_predictions.parquet` is prior seasons only (2025-2026, game_day 2024-11-04 to 2026-04-06, 12,592 games). Do not run `research/cbb/prepare.py` or rewrite `data/cbb/*`.
- A read-only research derivative, `research/college_pregame_2026-11-28/cbb_games.parquet` (mtime 2026-11-28 1:31 PM PT), has 1,530 2027 finals, game_day 2026-11-01 to 2026-11-28, n_days=28. That is not the shared production table.
- Kalshi CBB candles: `research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet` (mtime 2026-11-28 2:41 PM PT), 323,341 rows (open / T-24h / T-6h / last). CBB last-pregame only: 49,732 tickers, 6,190 games, 171 days, 2025-11-03 to 2026-11-28 PT. Current season live-tier last: 37,871 rows, 1,207 games, 28 days, 2026-11-01 to 2026-11-28. Series in the file: KXNCAAMBGAME, KXNCAAMBSPREAD, KXNCAAMBTOTAL only (plus CFB). Historical SPREAD/TOTAL are a one-rung sample (959 of 47,386 and 958 of 46,603 matched); 111,596 more archived markets were not fetched. No 1H or team-total series in this parquet.
- `data/cbb/kalshi/` is 454 receipt snapshots, game dates 26NOV03 / 26NOV04 / 26NOV29 only, snapshot dates 2026-11-04 and 2026-11-28, prefixes GAME/SPREAD/TOTAL/1H.
- Listing study (2026-11-25 1:52 AM PT, `research/listing_times/api_summary.json`): this-season NCAAB events include moneyline 1,285, total 1,114, spread 1,113, period_total 120, period_spread 114, team_total 46. No NCAAB player-prop family (NBA has 1,339 player-prop events). Recorder / k_legs / master events do not include NCAAB.
- At last pregame candle, current season: GAME median ask-bid 1.00¢ (mean 1.05¢); SPREAD median 2¢ (mean 3.55¢, 69.7% of rungs volume 0); TOTAL median 2¢ (mean 3.41¢, 73.7% volume 0). At official open the same books are wide (GAME mean spread 28.2¢; 89.8% tighter by last). listing_times live snapshot: NCAAB ALL first hour n=24, median 14¢, 0% usable (spread<=6¢ and size>=10) versus NBA ALL first hour n=324, median 5¢, 48.8% usable.
- Existing model vs Kalshi (college_pregame REPORT.md, 2026 retrospective, not a sealed holdout): lost to the midpoint on Brier and log loss in winner, spread, and total. Selected 75%+ spread and total pools lost money after fees. Winner edge cells selected 0 contracts. `research/cbb/validation_gates.json` (2026-11-04) also has no paired OOS edge over the ESPN closing market.
- Real tickets have already used CBB GAME, SPREAD, TOTAL, 1H, and TEAMTOTAL legs (unique tickers in `data/real_bets` on slugs NOV03, NOV04, NOV05, NOV10, NOV28, NOV29). Do not use Nov 29 or Nov 30 settlements to fit or choose a rule.
- No KenPom / Torvik / Barttorvik files are on disk. IDEA-55 (stale CBB path) is already in flight and is not duplicated; several later ideas depend on it.
- IDEA-56 applies to every verdict below. Gate A (nightly 90% LCB re-reads) is flagged where a result could be turned into a promotion.

Cheapest decisive tests first: 62 (is the book even wider?), 63 (how many games are tradeable?), 66 (population hit-ask by band), 64 (open vs usable entry), 65+80 (does the model beat the ask on a sealed window).

## Quote-only: is the NCAAB bid-ask actually wider than the NBA's at the same market age?  (IDEA-2026-11-30-62)

- **bucket:** market · **priority:** 9/10
- **hypothesis:** Blaine thinks Kalshi NCAAB prices have bigger gaps than NBA. If that is true in a usable way, NCAAB yes-ask minus yes-bid, and the share of books that meet spread<=6¢ and ask size>=10, should be worse than NBA at the same family and age bucket. If it is only true at the open, or only on thin alt/period rungs, then 'bigger gaps' is a cost of early entry, not a reason to prefer NCAAB.
- **test:** One quote-only look, no outcomes. Compare NCAAB vs NBA moneyline, spread, total, team total, and period markets on (a) the already-collected listing_times live snapshot (2026-11-25 1:52 AM PT) by age bucket, and (b) last-pregame candles for CBB (have) versus a same-window last-pregame NBA candle set (must be built; college_pregame has no NBA series; recorder/k_legs omit NCAAB so cannot be the CBB side). Report median/mean ask-bid, % usable (spread<=6¢ and size>=10, or volume>0 if size is missing), and game-clustered intervals. Single declared look: freeze the rule now; score once when the window has n_days>=14 and the pre-set n_games. Every verdict prints date_min, date_max, n_days, n_games; n_days<14 is TOO SHORT (IDEA-56). No nightly 90% LCB re-read (Gate A false-promotion is ~28.5% NBA / 31.2% NHL within 30 nights). Do not use Nov 29 or Nov 30 settlements to fit or choose a rule. Do not run research/cbb/prepare.py or rewrite data/cbb/*. Paper only; no RFQs; no builder change.
- **data_needed:** HAVE: research/listing_times/api_summary.json (generated 2026-11-25 1:52 AM PT) and current_slate.json; research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet (CBB last-pregame, current season 2026-11-01 to 2026-11-28 PT, n_days=28). MISSING: a comparable last-pregame NBA candle parquet for KXNBAGAME / KXNBASPREAD / KXNBATOTAL over the same dates. listing_times/price_paths.json is recorder-based and does not include NCAAB (REPORT.md: recorder/k_legs/master events omit NCAAF and NCAAB).
- **success_metric:** A pre-declared comparison, one look: NCAAB minus NBA median ask-bid by family and age, with intervals. Premise holds only if NCAAB is wider in the same family at the same age, not just because NCAAB has more zero-volume alt rungs. No promotion rule. Quote-only; do not use y.
- **risk:** Low. Read-only comparison. The risk is treating a wider book as an edge.
- **counterargument:** The numbers already on disk cut against a blanket 'NCAAB is softer' claim. At last pregame candle in 2026-11-01..11-28, KXNCAAMBGAME median ask-bid is 1.00¢ (mean 1.05¢, 92.3% of tickers have spread<=6¢ and volume>0). Live CBB spreads/totals are wider than that (median 2¢, mean 3.55¢ / 3.41¢) but still not wild at tip. The listing_times snapshot does show a first-hour gap: NCAAB ALL 0-1h n=24, median 14¢, 0% usable, versus NBA ALL 0-1h n=324, median 5¢, 48.8% usable; NCAAB spread 6-12h 27.7% usable versus NBA spread 6-12h 83.6%. NCAAB moneylines that have been listed 2-4 days look like NBA (median 1¢, 86.4% usable, n=140). Wider opening books are a taker cost. The Nov 28 college replay already lost to the Kalshi midpoint in all three CBB cells and lost money after fees on spreads and totals.
- **confidence:** High (~85%) that NCAAB is wider than NBA in the first hours after listing and on period/team-total books. Low (~20%) that the close is also wider on moneylines, where last-pregame CBB median ask-bid is already 1¢. This does not imply an edge.
- **evidence:** 
  - listing_times/api_summary.json live_liquidity, generated_pt 2026-11-25T01:52:44-08:00: NCAAB|ALL|0-1h_old n=24 median spread 14¢, pct usable 0.0; NBA|ALL|0-1h_old n=324 median 5¢, 48.8%; NCAAB|spread|6-12h_old n=451 median 5¢, 27.7%; NBA|spread|6-12h_old n=165 median 2¢, 83.6%; NCAAB|moneyline|2-4d_old n=140 median 1¢, 86.4%; NCAAB|period_total|6-12h_old n=78 median 63¢, 0% usable.
  - kalshi_pregame_prices.parquet, horizon=last, scheduled start 2026-11-01 to 2026-11-28 PT, n_days=28: KXNCAAMBGAME n=2410 tickers, 1205 games, ask-bid mean 0.0105 median 0.0100, vol==0 7.6%; KXNCAAMBSPREAD n=15991, 1166 games, mean 0.0355 median 0.0200, vol==0 69.7%; KXNCAAMBTOTAL n=19470, 1165 games, mean 0.0341 median 0.0200, vol==0 73.7%.
  - research/college_pregame_2026-11-28/REPORT.md: CBB winner/spread/total models lost to Kalshi midpoint on Brier and log loss in the 2026 retrospective; spread 1¢ ROI -9.31% [-14.20, -4.72]; total 1¢ ROI -4.23% [-6.88, -1.56]; winner 1¢-8¢ selected 0 contracts.
  - listing_times/REPORT.md: recorder / k_legs / master events do not include NCAAF or NCAAB.
- **dedupe:** New as a formal NCAAB-vs-NBA book-width test. listing_times already measured NCAAB usability; it did not preregister an NBA comparison at last-pregame close. Not in IDEA-01..61. SCH-P05 is ladder coherence, not width.
- **status:** proposed, queued for Strategy Lab
## How many NCAAB games per day have a tradeable Kalshi book, by family?  (IDEA-2026-11-30-63)

- **bucket:** market · **priority:** 8/10
- **hypothesis:** If NCAAB is going to be a serious ticket source, we need a pre-declared count of how many games per day actually have a tradeable book (spread<=6¢ and volume>0 at a fixed horizon), not just how many events exist. Thin alt rungs can make the ticker count look huge while the usable slate is the main line plus a few rungs.
- **test:** One quote-only look on kalshi_pregame_prices.parquet, horizon last and also t6, current season 2026-11-01 to 2026-11-28 PT (n_days=28). For each series, report unique games/day and tickers/day meeting spread<=6¢ and volume>0, plus the raw event count. Do not use result to choose the threshold; 6¢ is the listing_times usable rule already on file. Extend later to 1H/team-total/period once IDEA-71 exists. Single declared look: freeze the rule now; score once when the window has n_days>=14 and the pre-set n_games. Every verdict prints date_min, date_max, n_days, n_games; n_days<14 is TOO SHORT (IDEA-56). No nightly 90% LCB re-read (Gate A false-promotion is ~28.5% NBA / 31.2% NHL within 30 nights). Do not use Nov 29 or Nov 30 settlements to fit or choose a rule. Do not run research/cbb/prepare.py or rewrite data/cbb/*. Paper only; no RFQs; no builder change.
- **data_needed:** HAVE for GAME/SPREAD/TOTAL last and t6 candles: research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet. HAVE event counts from listing_times/api_summary.json this_season (NCAAB moneyline 1,285 events, spread 1,113, total 1,114, period_total 120, period_spread 114, team_total 46; no player_prop family). MISSING: 1H / team-total / period candles; size at last candle (volume is the proxy).
- **success_metric:** A table with date_min, date_max, n_days, n_games, mean/median games per day tradeable, and the share of rungs that fail the usable rule. No promotion. Quote-only.
- **risk:** Low. The risk is counting all alt rungs as if they were liquid, or using a threshold chosen after seeing y.
- **counterargument:** On the last pregame candle for 2026-11-01..11-28, most games already have at least one usable rung: GAME 1,197 of 1,205 games (mean 42.8 games/day), SPREAD 1,152 of 1,166 (mean 41.1), TOTAL 1,106 of 1,165 (mean 39.5), with spread<=6¢ and volume>0. The thinness is in the ladder (SPREAD 69.7% of rungs have volume 0; median 12 rungs/game) not in 'no book for the game.' Capacity is not the blocker; edge is.
- **confidence:** High (~80%) the last-pregame counts below are right for GAME/SPREAD/TOTAL through Nov 28. Unknown for 1H, team totals, and period markets, which are missing from the candle file. This is a capacity number, not an edge.
- **evidence:** 
  - kalshi_pregame_prices.parquet last, 2026-11-01 to 2026-11-28 PT, n_days=28: GAME 2,410 tickers / 1,205 games, 2 rungs/game, 92.3% tickers tradeable at spread<=6¢ and vol>0, 1,197 games, mean 42.8 games/day (median 43.5, min 2, max 130). SPREAD 15,991 tickers / 1,166 games, 13.7 rungs/game mean, 29.5% tickers tradeable, 1,152 games, mean 41.1/day. TOTAL 19,470 / 1,165, 16.7 rungs/game, 25.7% tradeable, 1,106 games, mean 39.5/day.
  - listing_times/api_summary.json this_season NCAAB: moneyline 1,285 events, total 1,114, spread 1,113, period_total 120, period_spread 114, team_total 46. No NCAAB|player_prop key (NBA has player_prop 1,339 events).
- **dedupe:** New. Complements IDEA-62 (width) with a slate-size count. Not in IDEA-01..61.
- **status:** proposed, queued for Strategy Lab
## Do not buy NCAAB at the open: wait until the book is usable, then compare entry vs last mid  (IDEA-2026-11-30-64)

- **bucket:** timing · **priority:** 8/10
- **hypothesis:** NCAAB spreads and totals often list the day before and are wide at first (listing_times: 0% usable in the first hour; ~25% after 6-12 hours). The standing early-entry preference may be buying the worst book of the day. A wait-until-usable rule (spread<=6¢ and size>=10, or the first hour when that holds) should be tested against buying at official open and against last pregame, on mid move and on fee-adjusted hit-minus-ask.
- **test:** Prereg now. Horizons already in the candle file: open, t24, t6, last. For each GAME/SPREAD/TOTAL contract in a declared window (current-season live-tier through 2026-11-28 for the historical description; a separate forward window after a new custody date for the economic look), compare: (i) mid move open->last, (ii) fee-adjusted hit-ask at open vs at the first horizon that meets spread<=6¢ vs at last. One look, game-clustered CIs, by family. Do not pick the horizon from y. Single declared look: freeze the rule now; score once when the window has n_days>=14 and the pre-set n_games. Every verdict prints date_min, date_max, n_days, n_games; n_days<14 is TOO SHORT (IDEA-56). No nightly 90% LCB re-read (Gate A false-promotion is ~28.5% NBA / 31.2% NHL within 30 nights). Do not use Nov 29 or Nov 30 settlements to fit or choose a rule. Do not run research/cbb/prepare.py or rewrite data/cbb/*. Paper only; no RFQs; no builder change.
- **data_needed:** HAVE open/t24/t6/last in kalshi_pregame_prices.parquet. Current-season open-to-last tightening, quote-only: GAME last-open mean spread change from 0.2817 to 0.0105 (89.8% tighter), SPREAD 0.3031 to 0.0355 (96.6% tighter), TOTAL 0.4824 to 0.0341 (98.5% tighter). MISSING: displayed size at those candles (volume is present; ask size is not). Forward candles after Nov 28 are not in this file (mtime 2026-11-28 2:41 PM PT). Do not use Nov 29-30 settlements to choose the rule.
- **success_metric:** The wait rule's fee-adjusted hit-ask beats open entry with a 90% game-clustered CI excluding 0, on n_days>=14. Also report mid-to-last move so a 'softer open' can be separated from a worse fill. If wait only tightens the spread and does not beat last mid after fees, do not promote early or late entry.
- **risk:** Moderate. Early entry is a standing preference. A bad rule could push us into stale mids or make us miss the only soft quotes. Paper only; do not change Bet Placer while CURRENT 4 is OPEN.
- **counterargument:** Open books are wide because nobody is in them, not because the mid is wrong. By tip, CBB moneylines are already a 1¢ book. If the mid is efficient at every horizon, waiting only reduces overpay on the spread; it does not create edge, and waiting past a true stale open could give up the only gap. The Nov 28 replay used last pregame offers and still lost after fees.
- **confidence:** High (~80%) that first-hour NCAAB books are usually not usable. Low (~20%) that waiting improves after-fee returns versus last mid; early softness can also be the only place a stale mid exists.
- **evidence:** 
  - listing_times/REPORT.md NCAAB: moneylines median ~98h early; spreads/totals the day before, median ~27h, often noon-6 PM PT; 0% met spread<=6¢ and size>=10 in the first hour; only ~25% did after 6-12 hours.
  - api_summary live_liquidity NCAAB|ALL|0-1h_old: n=24, median 14¢, 0.0% usable; 6-12h_old n=1,150, median 6¢, 24.8% usable.
  - kalshi_pregame_prices.parquet current season last vs open, quote-only: GAME open_mean spread 0.2817 vs last 0.0105, tighter on 0.898 of tickers; SPREAD 0.3031 vs 0.0355, tighter 0.966; TOTAL 0.4824 vs 0.0341, tighter 0.985.
- **dedupe:** Extends the Nov 25 listing study into a declared entry-vs-close economic test. Related to IDEA-34 (NBA/NHL T-60 delay) but that is not NCAAB and used a different clock. Standing early-entry order is the thing being tested, not assumed.
- **status:** proposed, queued for Strategy Lab
## Sealed forward test: does the existing CBB model beat the Kalshi ask after fees?  (IDEA-2026-11-30-65)

- **bucket:** model · **priority:** 9/10
- **hypothesis:** The north-star is to beat the Kalshi ask on Brier and log loss, and to have positive fee-adjusted ROI, out of sample, by market (winner, spread, total; later 1H). The Nov 28 college replay is not that test: it is a retrospective on an already-exposed season, midpoints not fills, and no R383 custody. A new, price-free custody window is required.
- **test:** Model Researcher: emit price-free v2 (or v1) forecasts into a custody ledger before looking at that day's Kalshi book (IDEA-80). Strategy Lab grades one look after n_days>=14: model vs mid vs ask on Brier and log loss, game-clustered 90% CIs, and fee-adjusted hit-ask / ROI at ask + rounded 7% taker fee + 1¢, by family. Do not promote on a nightly LCB peek (Gate A). The Nov 28 2026 replay is prior context only, not the holdout. Use research/college_pregame_2026-11-28/cbb_games.parquet (1,530 finals, 2026-11-01..11-28, n_days=28) or a later refresh for results; do not run prepare.py. Single declared look: freeze the rule now; score once when the window has n_days>=14 and the pre-set n_games. Every verdict prints date_min, date_max, n_days, n_games; n_days<14 is TOO SHORT (IDEA-56). No nightly 90% LCB re-read (Gate A false-promotion is ~28.5% NBA / 31.2% NHL within 30 nights). Do not use Nov 29 or Nov 30 settlements to fit or choose a rule. Do not run research/cbb/prepare.py or rewrite data/cbb/*. Paper only; no RFQs; no builder change.
- **data_needed:** HAVE prior (not a holdout): college_pregame REPORT.md 2026 retrospective — CBB winner 1,034 games / 2,016 contracts, Brier model/mid/ask/blend 0.18170 / 0.16125 / 0.16130 / 0.16138; spread 1,140 / 14,238, 0.16634 / 0.14458 / 0.14541 / 0.14844; total 1,145 / 19,008, 0.17603 / 0.16846 / 0.16924 / 0.17119. All mid-minus-model Brier CIs are negative. CBB winner blend LL slightly better than mid but Brier worse; 90% CIs include 0. Spread/total 75%+ pools ROI -5.04% and -4.42%. HAVE model code and features in research/cbb/ and college_pregame. MISSING: committed R383 college custody; shared data/cbb/games.parquet is stale (212 finals, last game_day 2026-11-03, mtime 2026-11-29 3:18 PM PT); current_predictions only start_utc 2026-11-01..11-06; production CBB snapshot in gamelines_certified max date 2026-11-04 (IDEA-55).
- **success_metric:** On the sealed window, mid-minus-model (and ask-minus-model) Brier and log loss 90% game-clustered CIs exclude 0 in the model's favor, n_days>=14, n_games at least the pre-set floor (suggest 200 games per family, or report TOO SHORT / underpowered if not). Economic gate: positive ROI at ask+fee+1¢ with Bonferroni-aware p, same window. None of the Nov 28 cells would have passed.
- **risk:** Low to the bankroll if it stays paper. The research risk is promoting the exposed 2026 replay or a <14-day peek. Gate A applies if anyone re-reads a 90% LCB nightly.
- **counterargument:** We already have a large, honest-enough negative: the independent CBB model lost to the Kalshi mid in all three families, the blends failed at least one score, and selected 75%+ spread and total pools lost money after fees. A 'bigger gap than NBA' does not help if our forecast is worse than the mid. The first job is to stop putting uncertified CBB legs on real tickets (several Nov 3/4/5/10/28 tickets already used them), not to hunt a new feature.
- **confidence:** High (~80%) the Nov 28 retrospective is correctly scored as a loss to the midpoint. Low (~15%) a fresh sealed window will reverse that. This is the actual edge question; book width is not.
- **evidence:** 
  - college_pregame REPORT.md tables '2026 retrospective probability scores' and 'Simulated returns' and 'CBB 75%+ pool'. Decision: do not promote any market. Not a sealed holdout.
  - data/cbb/games.parquet: season 2027 n=6,070, state post=212, final game_day 2026-11-01..11-03, mtime 2026-11-29 15:18 PT. current_predictions.parquet n=304, start_utc 2026-11-01..11-06.
  - research/college_pregame_2026-11-28/cbb_games.parquet mtime 2026-11-28 13:31 PT: season 2027 n=6,076, final=1,530, game_day 2026-11-01..11-28, n_days=28. Read-only derivative; not the shared production table.
  - data/real_bets: unique KXNCAAMB contract-style tickers on file include GAME, SPREAD, TOTAL, 1H, and TEAMTOTAL, game slugs NOV03, NOV04, NOV05, NOV10, NOV28, NOV29. Do not use Nov 29-30 results to pick this rule.
  - research/cbb/validation_gates.json (created 2026-11-04): moneyline/spread/total eligible=false, reason includes no demonstrated paired OOS edge over the closing market (ESPN/book, not Kalshi).
- **dedupe:** This is the CBB instance of the north-star (standing orders Nov 28). Does not replace IDEA-55 (staleness/freshness gate). College_pregame already issued a NOT_GO on the exposed replay; this idea is the sealed forward redo, not a re-slice of that replay.
- **status:** proposed, queued for Model Researcher
## Fee-adjusted hit-minus-ask by price band on last-pregame CBB candles (one look, IDEA-56 labels)  (IDEA-2026-11-30-66)

- **bucket:** market · **priority:** 9/10
- **hypothesis:** Before any 'safe CBB stack' or high-ask filler rule, we need the same fee-adjusted hit-minus-ask table we now have for NBA/NHL props, on CBB game lines, by family and by ask band (including 0.90-0.99). The Nov 28 report gives ROI on model-selected pools, not a population hit-ask by price.
- **test:** One look on kalshi_pregame_prices.parquet, horizon=last, live-tier, scheduled start through 2026-11-28 19:00Z only (exclude Nov 29-30). Side = YES at yes_ask, and a symmetric NO at 1-yes_bid (as the college report did). Fee = rounded 7% taker fee. Bands declared now: 0.05-0.50, 0.50-0.70, 0.70-0.85, 0.85-0.90, 0.90-0.93, 0.93-0.96, 0.96-0.99, plus all. Split by KXNCAAMBGAME / SPREAD / TOTAL. Game-clustered 90% CIs. Print date_min, date_max, n_days, n_games. This is a descriptive population score, not a rule chosen from the same y. A later forward look must be frozen before new candles are used. Single declared look: freeze the rule now; score once when the window has n_days>=14 and the pre-set n_games. Every verdict prints date_min, date_max, n_days, n_games; n_days<14 is TOO SHORT (IDEA-56). No nightly 90% LCB re-read (Gate A false-promotion is ~28.5% NBA / 31.2% NHL within 30 nights). Do not use Nov 29 or Nov 30 settlements to fit or choose a rule. Do not run research/cbb/prepare.py or rewrite data/cbb/*. Paper only; no RFQs; no builder change. Gate A applies if this is re-read nightly as a promotion gate.
- **data_needed:** HAVE: kalshi_pregame_prices.parquet with yes_ask, yes_bid, result, scheduled_start_utc, series, game_id, volume, horizon. Current-season last rows: 37,871 (GAME 2,410 / SPREAD 15,991 / TOTAL 19,470), 1,207 games, 28 days, 2026-11-01..11-28. Full CBB last rows: 49,732 tickers, 6,190 games, 171 days, 2025-11-03..2026-11-28, but historical SPREAD/TOTAL are a thin sample (957 and 956 last rows) and should be reported separately from live-tier. MISSING: 1H/team-total/period; fill size.
- **success_metric:** A published table of fee-adjusted hit-ask by family and band, with CIs and IDEA-56 window labels. Nothing is adopted unless a pre-registered band has 90% LCB>0 on a later sealed window with n_days>=14. The first look itself does not adopt a rule.
- **risk:** Low if it stays descriptive. Medium if someone turns a lucky band into a ticket rule (Gate A). Paper only.
- **counterargument:** Population hit-ask can be negative simply because of the spread and the fee, even when the mid is calibrated. The Nov 28 selected pools already lost 4-9% after fees. A 'safe' 0.90+ CBB favorite may look like the NBA 0.90-0.99 band, which lost 1.3-2.4 pts after fees (IDEA-59). High hit rate is not edge.
- **confidence:** High (~75%) we can score this on the existing candle file through Nov 28. Low (~20%) any band's LCB is above 0 after fees. NBA 0.90-0.99 legs already lost 1.3-2.4 pts after fees (IDEA-59); CBB may be similar or worse.
- **evidence:** 
  - kalshi_pregame_prices.parquet has result in {yes, no} and yes_ask/yes_bid on every last row used above.
  - IDEA-59 / SL Exp 43: 18,826 settled NBA/NHL prop sides ask 0.90-0.99, fee-adjusted hit-ask -1.82 [-2.23, -1.39]; no band LCB>0. That set is not CBB.
  - college_pregame REPORT.md CBB winner market mid 0.9-1.0 bin: 304 contracts, mid 0.959 -> 0.980 observed (descriptive on an exposed season, not a taker-at-ask result).
- **dedupe:** CBB analogue of IDEA-59, on game lines not NBA/NHL props, and on a file that already has 0.90+ asks (yes_ask max is 1.0). Not a re-use of k_legs (k_legs omits NCAAB; asks cap at 0.90).
- **status:** proposed, queued for Strategy Lab
## Favorite-longshot at extreme CBB prices, fee-adjusted, one look  (IDEA-2026-11-30-67)

- **bucket:** market · **priority:** 7/10
- **hypothesis:** If longshots are overpriced or heavy favorites are underpriced on Kalshi CBB, that should show up as fee-adjusted hit-ask in the 0.05-0.15 and 0.85-0.99 bands, by family, not as a story about 'college is soft.'
- **test:** Same candle file and window as IDEA-66 (last, live-tier, through 2026-11-28 only). Pre-declare bands 0.05-0.15, 0.15-0.30, 0.70-0.85, 0.85-0.95, 0.95-0.99. Score fee-adjusted hit-ask, game-clustered CIs, separately for GAME / SPREAD / TOTAL. Do not drop bands after seeing y. One look. Single declared look: freeze the rule now; score once when the window has n_days>=14 and the pre-set n_games. Every verdict prints date_min, date_max, n_days, n_games; n_days<14 is TOO SHORT (IDEA-56). No nightly 90% LCB re-read (Gate A false-promotion is ~28.5% NBA / 31.2% NHL within 30 nights). Do not use Nov 29 or Nov 30 settlements to fit or choose a rule. Do not run research/cbb/prepare.py or rewrite data/cbb/*. Paper only; no RFQs; no builder change. Gate A applies to any later promotion.
- **data_needed:** Same as IDEA-66. HAVE the 2026 exposed mid-calibration bins in college_pregame REPORT.md (context only).
- **success_metric:** A 90% LCB>0 after fees in a pre-declared extreme band, on n_days>=14, n_games meeting the pre-set floor. The exposed 2026 mid bins are not this test.
- **risk:** Medium. Extreme-price stories are a classic post-hoc trap. Paper only.
- **counterargument:** On the exposed 2026 CBB winner mid bins, 0.9-1.0 hit 0.980 vs mid 0.959 (favorites hit more than priced), and 0.0-0.1 hit 0.024 vs mid 0.043 (longshots hit less). That is the opposite of a classic favorite-longshot on the mid, and it is still not a taker-at-ask result. Fees and the ask-bid can erase a mid residual. NBA 0.90-0.99 props already lost after fees (IDEA-59).
- **confidence:** Moderate (~40%) a raw favorite-longshot pattern appears in some bins. Low (~15%) it survives fees and a declared holdout. The exposed mid calibration even runs the other way in the 0.9-1.0 winner bin (0.959 mid, 0.980 observed).
- **evidence:** 
  - college_pregame REPORT.md CBB winner Market mid bins: 0.0-0.1 291 contracts, 0.043 -> 0.024; 0.9-1.0 304, 0.959 -> 0.980. Descriptive, exposed season.
  - PLAYBOOK C1.5 REFUTED 'deep NO at 90-98c' population-wide for NBA (cited in earlier ideas). Do not import that result to CBB without this test.
- **dedupe:** Related to IDEA-29 / C1.5 / IDEA-59 (NBA/NHL price bands), not scored on CBB Kalshi asks. Do not reuse those verdicts.
- **status:** proposed, queued for Strategy Lab
## Kalshi last mid vs DraftKings/ESPN close, by CBB market type and season  (IDEA-2026-11-30-68)

- **bucket:** market · **priority:** 7/10
- **hypothesis:** If Kalshi CBB lags or leads the sportsbook close, the difference between Kalshi last mid (or last ask) and the de-vigged ESPN/DK close should be systematic by family (ML, spread, total) and maybe by liquidity. A gap is only useful if it predicts the Kalshi settlement better than the Kalshi mid itself.
- **test:** Join kalshi_pregame_prices.parquet last mid = (yes_bid+yes_ask)/2 to data/cbb/closing_lines.parquet on game_id for seasons 2024-2026 (5,445 / 5,763 / 5,748 explicit closes) and, separately, the 140 2027 DK closes (game_day Nov 1-3 only; label TOO SHORT). Map strike to home_spread / total / ML. Report mean Kalshi-mid minus book-implied p, by family, with game-clustered CIs. Then, one score: does the book-implied p beat the Kalshi mid on Brier/LL on a pre-declared season split (train 2025, hold out 2026 live-tier, or the reverse), not on 2027's 140. Do not use Nov 29-30. Single declared look: freeze the rule now; score once when the window has n_days>=14 and the pre-set n_games. Every verdict prints date_min, date_max, n_days, n_games; n_days<14 is TOO SHORT (IDEA-56). No nightly 90% LCB re-read (Gate A false-promotion is ~28.5% NBA / 31.2% NHL within 30 nights). Do not use Nov 29 or Nov 30 settlements to fit or choose a rule. Do not run research/cbb/prepare.py or rewrite data/cbb/*. Paper only; no RFQs; no builder change.
- **data_needed:** HAVE: data/cbb/closing_lines.parquet (mtime 2026-11-04 8:35 AM PT): 17,096 explicit closes, seasons 2024=5,445, 2025=5,763, 2026=5,748, 2027=140 all DraftKings. closing_coverage.json matches those counts (2027 missing 72 of 212 finals). HAVE Kalshi last candles, but historical SPREAD/TOTAL coverage is only ~957 events (sampling). MISSING: current-season closes after Nov 3; both-side prices and close timestamps are ESPN-labeled, not a certified last-look clock.
- **success_metric:** Book-implied p beats Kalshi mid on both Brier and LL, 90% game-clustered CI excluding 0, on the declared holdout with n_days>=14. A mean gap alone is not a pass. The 140-game 2027 join is reported and flagged TOO SHORT.
- **risk:** Low. Refreshing 2027 closes must not run prepare.py or rewrite games.parquet. Book lines are context, not Kalshi fills.
- **counterargument:** Kalshi and DK can differ by a few cents of juice and still both be efficient after fees. The college report already lost to the Kalshi mid; beating Kalshi with a DK close would mean we should have used the book, not that our model has an edge. 2027 closes on disk stop at opening weekend.
- **confidence:** High (~70%) we can join 2024-26 ESPN explicit closes to something, but 2026-27 only has 140 DraftKings closes (opening weekend) so a current-season gap test is TOO SHORT unless closes are refreshed. Low (~25%) a stable Kalshi-vs-book gap is tradable after Kalshi fees.
- **evidence:** 
  - closing_coverage.json and closing_lines.parquet season counts as above; 2027 book=DraftKings only, fetched 2026-11-04.
  - college_pregame REPORT.md CBB 2023-26 ESPN no-vig context: winner market Brier/LL 0.17946 / 0.53128 vs v2 0.18876 / 0.55700 (not a Kalshi test).
  - Exp 30 CBB holdout is those same 140 DK games, 2026-11-01..11-03, n_days=3, TOO SHORT (IDEA-56 / Cycle 21).
- **dedupe:** New as a Kalshi-vs-book probability test. Exp 30/32 used ESPN/DK closes against margin, not against Kalshi mids. IDEA-55 already flags stale 2027 closes.
- **status:** proposed, queued for Strategy Lab
## Thin vs liquid CBB rungs: is any mid residual only on zero-volume alts?  (IDEA-2026-11-30-69)

- **bucket:** market · **priority:** 7/10
- **hypothesis:** If 'bigger gaps' live in the alt ladder, fee-adjusted hit-ask or |Kalshi mid - book| should be worse in the lowest volume or widest-spread tercile than in the liquid tercile. If the residual is only on rungs we cannot trade at size, it is not an edge.
- **test:** Prereg terciles now on last-pregame volume (and, separately, ask-bid) within series and date, so the cut is not chosen from y. Score fee-adjusted hit-ask by tercile, game-clustered, live-tier through 2026-11-28, GAME/SPREAD/TOTAL. Report the share of 'edge' that sits in volume==0 rungs. Single declared look: freeze the rule now; score once when the window has n_days>=14 and the pre-set n_games. Every verdict prints date_min, date_max, n_days, n_games; n_days<14 is TOO SHORT (IDEA-56). No nightly 90% LCB re-read (Gate A false-promotion is ~28.5% NBA / 31.2% NHL within 30 nights). Do not use Nov 29 or Nov 30 settlements to fit or choose a rule. Do not run research/cbb/prepare.py or rewrite data/cbb/*. Paper only; no RFQs; no builder change. Gate A applies.
- **data_needed:** HAVE volume, yes_bid, yes_ask, result in kalshi_pregame_prices.parquet. MISSING: ask size. SCH-P05 coherence is a related but different scan.
- **success_metric:** Thin minus liquid fee-adjusted hit-ask 90% CI excludes 0, n_days>=14, and the thin rungs have enough documented depth to take at least the paper unit. If the only residual is volume==0, verdict is no tradable edge.
- **risk:** Medium. Thin rungs invite overfit and unfillable paper edges. Paper only.
- **counterargument:** 70%+ of spread/total rungs have no volume. A model can look great on those rungs and still be unfillable. Near tip, almost every game already has at least one liquid-enough main rung (IDEA-63). Trading the junk ladder is how you pay the spread, not how you beat the mid.
- **confidence:** High (~80%) most SPREAD/TOTAL rungs have volume 0 at last candle (69.7% / 73.7% in 2026-11-01..11-28). Low (~20%) the thin tercile is mispriced in a way that survives fees and displayed depth.
- **evidence:** 
  - Current-season last candles: SPREAD vol==0 69.7%, TOTAL 73.7%, GAME 7.6%. Tradeable (spread<=6¢ and vol>0) share of tickers: 29.5% / 25.7% / 92.3%.
  - listing_times NCAAB period_total 6-12h: n=78, median spread 63¢, 0% usable; team_total 6-12h n=30, median 7¢, 20% usable.
- **dedupe:** CBB-specific version of IDEA-13 (thin-book legs) and SCH-P05 (ladder coherence). Those were not scored on this candle file.
- **status:** proposed, queued for Strategy Lab
## Mid-major and small-conference CBB games: wider books, or actual mid error?  (IDEA-2026-11-30-70)

- **bucket:** market · **priority:** 6/10
- **hypothesis:** Small-conference and mid-major games may have wider Kalshi books and/or worse mid calibration than power-conference games. If the mid is still right, we just pay more juice. If the mid is wrong in a pre-declared direction, that is a testable slice, not a reason to fade every dog.
- **test:** Pre-declare conference groups from data/cbb/games.parquet or the college_pregame cbb_games.parquet (home_conference / away_conference fields exist) before looking at Kalshi y. Suggested split: both teams in a pre-listed high-major set vs not. Score (i) quote-only ask-bid and volume, (ii) fee-adjusted hit-ask on last mid/ask, live-tier 2026-11-01..11-28, then a later forward window. One look, IDEA-56 labels. Do not reuse Exp 32's low/mid/high info tiers as if they were this test. Single declared look: freeze the rule now; score once when the window has n_days>=14 and the pre-set n_games. Every verdict prints date_min, date_max, n_days, n_games; n_days<14 is TOO SHORT (IDEA-56). No nightly 90% LCB re-read (Gate A false-promotion is ~28.5% NBA / 31.2% NHL within 30 nights). Do not use Nov 29 or Nov 30 settlements to fit or choose a rule. Do not run research/cbb/prepare.py or rewrite data/cbb/*. Paper only; no RFQs; no builder change. Gate A applies.
- **data_needed:** HAVE conference fields on games tables. HAVE Kalshi last candles with game_id (string) to join. Use college_pregame cbb_games.parquet for 2026-27 finals through Nov 28 (1,530), not the stale shared games.parquet (212). Exp 32 used closing_lines + games and was NOT CONFIRMED vs book residual variance.
- **success_metric:** Pre-declared small-conference minus power-conference fee-adjusted hit-ask 90% CI excludes 0, n_days>=14, n_games per arm meeting the floor. Width alone is not a pass.
- **risk:** Medium. Conference slices are easy to p-hack. Scout #38 (CBB 20+ dogs) is parked and is not this test.
- **counterargument:** Exp 32 (scout #73, Cycle 21) already tested a CBB low-info residual-variance claim on 11,206 train and 5,854 holdout games versus the book close and was NOT CONFIRMED. A thinner book is the market telling you there is less money, not that the mid is wrong. Scout #38 (20+ point dogs) has no numbers and is parked.
- **confidence:** Moderate (~45%) books are wider or thinner in small conferences. Low (~15%) that is a post-fee edge. Exp 32 already failed a related low-info variance claim versus the book close.
- **evidence:** 
  - EXPERIMENT_LOG Cycle 21: Exp 32 NOT CONFIRMED (moderate confidence). TRAIN 2024-2025 11,206 games; HOLDOUT 2026-2027 5,854 (5,714+140). Log noted it was not checked against Kalshi CBB ML asks + fee.
  - games.parquet / cbb_games.parquet have home_conference and away_conference.
- **dedupe:** Do not restart Exp 32 or scout #38/#73. This is a Kalshi-ask / book-width slice with a pre-declared conference grouping. IDEA-81 is the direct Exp 32-vs-Kalshi retest.
- **status:** proposed, queued for Strategy Lab
## Build a graded candle set for CBB 1H, team-total, and period markets (missing from the Nov 28 file)  (IDEA-2026-11-30-71)

- **bucket:** data · **priority:** 8/10
- **hypothesis:** We already put KXNCAAMB1H and KXNCAAMBTEAMTOTAL legs on real tickets, but the Nov 28 candle file has no KXNCAAMB1H or TEAMTOTAL series, and listing_times shows period books are often unusable (period_total 6-12h: 0% usable, median 63¢). Any claim about 'NCAAB gaps' or model calibration that ignores these families is incomplete, and we should not keep using them as uncertified parlay legs.
- **test:** Strategy Lab: public GET only, same method as college_pregame/candles.py, fetch pregame candles for KXNCAAMB1H, KXNCAAMBTEAMTOTAL, and period spread/total series, plus settlements, into a new read-only parquet under research/ (do not write data/cbb/). Then one descriptive hit-ask table like IDEA-66, through 2026-11-28, and freeze a forward look. Single declared look: freeze the rule now; score once when the window has n_days>=14 and the pre-set n_games. Every verdict prints date_min, date_max, n_days, n_games; n_days<14 is TOO SHORT (IDEA-56). No nightly 90% LCB re-read (Gate A false-promotion is ~28.5% NBA / 31.2% NHL within 30 nights). Do not use Nov 29 or Nov 30 settlements to fit or choose a rule. Do not run research/cbb/prepare.py or rewrite data/cbb/*. Paper only; no RFQs; no builder change.
- **data_needed:** HAVE: listing_times this_season counts — NCAAB period_total 120 events, period_spread 114, team_total 46. HAVE: 454 raw snapshots in data/cbb/kalshi/ including KXNCAAMB1H files, but only game slugs 26NOV03, 26NOV04, 26NOV29 and snapshot dates 2026-11-04 and 2026-11-28 (454 files, not a history). HAVE real-ticket tickers: 12 unique 1H and 2 unique TEAMTOTAL strings in data/real_bets. MISSING: candle history and a graded set for these families. No NCAAB player-prop family in the Nov 25 API summary.
- **success_metric:** A parquet with last-pregame bid/ask/volume/result, n_days and n_games printed, plus a first descriptive hit-ask table. No family is bettable in production until IDEA-65-style gates pass on that family.
- **risk:** Low if it stays a data build. Do not use the new set to place bets. Public GETs only; no authenticated Kalshi trading calls.
- **counterargument:** Period and team-total books may be thin because they are ornamental. Fetching them can waste time versus scoring the full-game file we already have (IDEA-66/65). The 1H snapshots in data/cbb/kalshi/ are two days of receipts, not a research history.
- **confidence:** High (~90%) these series exist on Kalshi and are mostly absent from kalshi_pregame_prices.parquet. High (~85%) they are thinner than full-game books. Unknown whether any has edge.
- **evidence:** 
  - kalshi_pregame_prices.parquet unique series: KXNCAAFGAME/SPREAD/TOTAL and KXNCAAMBGAME/SPREAD/TOTAL only. No 1H or TEAMTOTAL series. 1,070 ticker hits on '1H' are false positives from slugs like HAMPTOWS.
  - data/cbb/kalshi/ 454 files: prefixes KXNCAAMBGAME 166, TOTAL 125, SPREAD 103, 1H 60; unique events 57/55/44/18; game dates only 26NOV03 (11 games), 26NOV04 (10), 26NOV29 (45).
  - listing_times NCAAB period_total 6-12h 0% usable; team_total 6-12h 20% usable, n=30.
  - data/real_bets unique tickers include KXNCAAMB1H-26NOV28LOUCREI-LOU and KXNCAAMBTEAMTOTAL-26NOV10KUUK-KU74.
- **dedupe:** New data gap. research/cbb/score_kalshi.py already knows KXNCAAMB1H for scoring; the historical candle set was not fetched. IDEA-55 is about games.parquet freshness, not this.
- **status:** proposed, queued for Strategy Lab
## When does the CBB preseason prior stop mattering?  (IDEA-2026-11-30-72)

- **bucket:** model · **priority:** 8/10
- **hypothesis:** cbb_efficiency_v1 uses an 8-game efficiency prior and splits residual SD at under 5 prior games (early vs regular). If the market leaves the preseason faster or slower than that, early-season Kalshi error should move with min(home_games, away_games) in a pre-declared way. The question is when the prior stops adding log loss versus a current-season-only rating, scored against the Kalshi ask.
- **test:** After a read-only 2026-27 final-games source is available (college_pregame cbb_games 1,530 finals through Nov 28, or a later MR refresh that does not run prepare.py on the shared tree), fit nothing on Nov 29-30. Pre-declare game-count buckets (0-2, 3-5, 6-8, 9+). Compare v1/v2 (with prior) vs a current-season-only rating vs the Kalshi last mid/ask, Brier/LL and fee-adjusted hit-ask, one look on a window that is not used to pick the buckets. Print IDEA-56 labels. If the only complete 2026-27 window is Nov 1-28, it has n_days=28 but is already exposed in college_pregame work; use it as development and hold a later sealed window (IDEA-80). Single declared look: freeze the rule now; score once when the window has n_days>=14 and the pre-set n_games. Every verdict prints date_min, date_max, n_days, n_games; n_days<14 is TOO SHORT (IDEA-56). No nightly 90% LCB re-read (Gate A false-promotion is ~28.5% NBA / 31.2% NHL within 30 nights). Do not use Nov 29 or Nov 30 settlements to fit or choose a rule. Do not run research/cbb/prepare.py or rewrite data/cbb/*. Paper only; no RFQs; no builder change.
- **data_needed:** HAVE: data/cbb/model_config.json prior_games=8.0, tempo_prior_weight=2.0, retention_floor=0.4, retention_continuity=0.4, unknown_continuity=0.4. HAVE: production_calibration.json train 2024-26 n_games=18,835, margin residual early SD 15.717 n=4,107 vs regular 11.834 n=14,728; total early 18.306 vs 16.878. HAVE: FEATURES.md description of the 8-game prior and early-experience RMSE split (<5 CBB games). HAVE: college_pregame cbb_games 1,530 finals Nov 1-28. STALE: data/cbb/games.parquet 212 finals Nov 1-3; current_predictions Nov 1-6; ratings.csv may not include post-Nov 3 2027 updates (mtime 2026-11-29 15:18 PT, not independently re-counted here). HAVE Kalshi asks for GAME/SPREAD/TOTAL through Nov 28.
- **success_metric:** A pre-declared late bucket where dropping the preseason prior improves ask-relative Brier and LL with a 90% CI excluding 0, n_days>=14, or the opposite: the prior still helps past 8 games. No adoption from development data.
- **risk:** Medium. Early-season ratings are identified from the same games they are tested on if the window is not split. Do not fit on Nov 29-30. Do not rewrite data/cbb.
- **counterargument:** The market knows it is early too; larger residual SD is already in our calibrator. A fancier decay can overfit November noise (non-conference, neutrals, short rosters) and still lose to the Kalshi mid, as v2 already did on the 2026 replay. Nov 1-28 is also the exact window already used in college_pregame, so it is not a sealed holdout.
- **confidence:** High (~70%) early residual SD is larger (production_calibration early margin SD 15.72 vs regular 11.83). Low (~25%) a different prior-decay schedule will beat the Kalshi ask. Cannot be fit on the stale 212-final shared table.
- **evidence:** 
  - production_calibration.json residual_groups early vs regular as above.
  - FEATURES.md: eight-game prior for efficiency, two-game prior for tempo; residual RMSE separated by early experience (CBB <5 prior games).
  - IDEA-55: shared games.parquet last final game_day 2026-11-03, 212 of 1,568 played-through-Nov-28 still not marked final in that file.
- **dedupe:** New. Does not replace IDEA-55. College FEATURES already implement a fixed 8-game prior; this tests when that prior should fade, scored vs Kalshi, not a new feature dump.
- **status:** proposed, queued for Model Researcher
## Test the 40/40/40 returning-minutes and unknown-roster prior against alternatives  (IDEA-2026-11-30-73)

- **bucket:** model · **priority:** 6/10
- **hypothesis:** v1 carries last season at 40% + 40% times known returning-minute share, and uses 40% for an unknown roster, with tempo at 65%. If that blend is wrong, early-season Kalshi winner/spread/total error should fall when a pre-declared alternative (for example 20/60 or a transfer-adjusted continuity) is used, on a sealed window.
- **test:** Pre-declare at most two alternative blends now (do not search). Refit only on seasons 2024-26 boxes, score 2026-27 games with price-free forecasts vs Kalshi last ask/mid after IDEA-80 custody, one look, n_days>=14. Use roster_continuity_2027.csv and snapshots; do not invent transfer lists. Single declared look: freeze the rule now; score once when the window has n_days>=14 and the pre-set n_games. Every verdict prints date_min, date_max, n_days, n_games; n_days<14 is TOO SHORT (IDEA-56). No nightly 90% LCB re-read (Gate A false-promotion is ~28.5% NBA / 31.2% NHL within 30 nights). Do not use Nov 29 or Nov 30 settlements to fit or choose a rule. Do not run research/cbb/prepare.py or rewrite data/cbb/*. Paper only; no RFQs; no builder change.
- **data_needed:** HAVE: model_config.json retention_floor=0.4, retention_continuity=0.4, unknown_continuity=0.4, tempo_retention=0.65. HAVE: data/cbb/roster_continuity_2027.csv and roster_continuity_snapshots.json; rosters_2027.parquet; FEATURES.md rules (historical shares use only players already seen on the current team; no end-of-season roster passed off as preseason). MISSING: a verified transfer/portal table; KenPom or Barttorvik files (none on disk). Shared 2027 box files are incomplete if they follow the 212-final games table; college_pregame workdir claimed 1,528 valid possession boxes through Nov 28.
- **success_metric:** Alternative blend beats the current 40/40/40 on both ask-relative Brier and LL, 90% CI excluding 0, sealed window n_days>=14. No third blend after seeing y.
- **risk:** Medium. Easy to overfit two or three weights on one November. Paper only; no production prior change without the sealed pass.
- **counterargument:** The current prior is already a shrinkage rule. Changing 40% to 30% or 50% will almost always help some slice in sample. The 2026 replay lost to the mid with this prior in place; the mid may already price returning minutes. Scout #32 (returning-starters dog anecdote) has no numbers and was not started.
- **confidence:** Moderate (~40%) roster continuity is a real input. Low (~20%) a different blend beats the Kalshi ask this season. Transfer-heavy 2026-27 rosters can make a 40% carry too sticky or too weak; that is a guess until tested.
- **evidence:** 
  - model_config.json and FEATURES.md preseason/continuity paragraph.
  - data/cbb/roster_continuity_2027.csv exists (mtime 2026-11-29 15:18 PT). roster_continuity_snapshots.json is a 1-element list (not further parsed here).
  - EXPERIMENT_LOG: scout #32 CBB early returning-starters dog, no numbers, not started.
- **dedupe:** Not scout #32. Not IDEA-55. This is a pre-declared blend ablation vs Kalshi, after a freshness/custody fix.
- **status:** proposed, queued for Model Researcher
## KenPom or Torvik preseason ratings as an alternate prior (not on disk today)  (IDEA-2026-11-30-74)

- **bucket:** model · **priority:** 5/10
- **hypothesis:** Public or licensed preseason efficiency ratings (KenPom, Barttorvik/Torvik) may be a better Bayesian starting point than a 40% carry of our own last-season ratings, especially after a high-transfer offseason. That is untested here because no KenPom/Torvik file is in the repo.
- **test:** Only if Model Researcher has a dated, legal, pre-season (or pre-game) snapshot with a clear as-of date: join to our team IDs, replace or blend the v1 prior, and run the same sealed Kalshi ask test as IDEA-72/73/65. If no such file can be obtained without a new collector, park this. Do not use in-season KenPom as if it were a preseason prior. Single declared look: freeze the rule now; score once when the window has n_days>=14 and the pre-set n_games. Every verdict prints date_min, date_max, n_days, n_games; n_days<14 is TOO SHORT (IDEA-56). No nightly 90% LCB re-read (Gate A false-promotion is ~28.5% NBA / 31.2% NHL within 30 nights). Do not use Nov 29 or Nov 30 settlements to fit or choose a rule. Do not run research/cbb/prepare.py or rewrite data/cbb/*. Paper only; no RFQs; no builder change.
- **data_needed:** NOT ON DISK: a repo search for kenpom, barttorvik, torvik, haslametrics, evanmiya returned 0 files (raw/ and .git skipped). HAVE our own ratings.csv (3,990 lines, season/team adjusted offense/defense/tempo, continuity).
- **success_metric:** Same as IDEA-73: sealed ask-relative Brier and LL 90% CI, n_days>=14. A correlation with our ratings is not a pass.
- **risk:** Low if parked for lack of data. Medium if a post-tip rating dump is treated as a preseason prior (leakage).
- **counterargument:** KenPom-style ratings are widely used; Kalshi and the books may already be on them. Importing a better public prior can tie the mid and still lose after fees, the same way our blend tied or lost in the 2026 replay. Without a dated snapshot, this idea is a wish, not a test.
- **confidence:** Unknown (~10%) we can legally and cleanly get a dated preseason snapshot. Low (~20%) it beats our prior versus the Kalshi ask even if we can. Do not scrape a paid site without a source plan.
- **evidence:** 
  - Repo search for kenpom/barttorvik/torvik/haslametrics/evanmiya: 0 files. ratings.csv exists as our internal ratings.
- **dedupe:** New. Do not confuse with our internal ratings.csv. SCH-P13 (abile state-space vs current CBB model) is a different model-class test in IDEA_QUEUE.
- **status:** proposed, queued for Model Researcher
## Rest, back-to-backs, and 3-in-X versus the Kalshi CBB ask  (IDEA-2026-11-30-75)

- **bucket:** model · **priority:** 6/10
- **hypothesis:** Short rest, true back-to-backs, and 3 games in 5 days may move CBB margin or total relative to a rest-naive or rest-already-in-v2 forecast. The market may or may not have this in the mid. The test is incremental log loss versus the Kalshi ask, not a 'fade tired teams' rule.
- **test:** Pre-declare rest features from the schedule (days since last final for each team; B2B = 1 day; 3-in-5 / 4-in-8). v2 already has rest; this test is (a) an incremental 3-in-X flag that FEATURES.md says is not implemented, and (b) whether rest residuals vs the Kalshi mid have the pre-declared sign after v2. Fit on earlier seasons' boxes only; score a sealed 2026-27 Kalshi window (IDEA-80), one look. Neutral-site days still count as games. Single declared look: freeze the rule now; score once when the window has n_days>=14 and the pre-set n_games. Every verdict prints date_min, date_max, n_days, n_games; n_days<14 is TOO SHORT (IDEA-56). No nightly 90% LCB re-read (Gate A false-promotion is ~28.5% NBA / 31.2% NHL within 30 nights). Do not use Nov 29 or Nov 30 settlements to fit or choose a rule. Do not run research/cbb/prepare.py or rewrite data/cbb/*. Paper only; no RFQs; no builder change.
- **data_needed:** HAVE schedules (schedule_2023..2027.parquet) and FEATURES.md ('rest' is in v2; 'explicit short-week/bye or 3-in-5 flags' are not implemented). HAVE college_pregame cbb_games for 2026-27 dates through Nov 28. STALE shared games.parquet. HAVE Kalshi last candles through Nov 28.
- **success_metric:** Incremental feature improves ask-relative Brier and LL, 90% CI excluding 0, sealed n_days>=14. Sign must be the pre-declared one or the test is a two-sided report, not a flipped story.
- **risk:** Medium. November schedules are messy (early tournaments, travel). Easy to overfit. Paper only.
- **counterargument:** v2 already includes rest and still lost to the Kalshi mid. Adding 3-in-X may be double-counting rest. Playbook travel/B2B claims in other sports have failed reused-season replays (e.g. round 617). C-MC6 is still OPEN and is travel, not rest.
- **confidence:** Moderate (~35%) rest is a real variance factor in November. Low (~15%) it beats the Kalshi ask after the v2 rest feature is already in. FEATURES.md says rest is in v2; 3-in-5 is not.
- **evidence:** 
  - FEATURES.md: v2 includes rest; not implemented: explicit short-week/bye or 3-in-5 flags, travel, time zones, altitude, injuries.
- **dedupe:** Not C-MC6 (travel). Not IDEA-41 (NFL weather). New as a Kalshi-ask incremental test of an unimplemented 3-in-X flag.
- **status:** proposed, queued for Model Researcher
## Relative travel and neutral sites versus the Kalshi CBB ask (do not restart C-MC6 as a book-only test)  (IDEA-2026-11-30-76)

- **bucket:** model · **priority:** 5/10
- **hypothesis:** Relative campus-to-venue distance, and both teams traveling to a true neutral, may change winner or total calibration versus our current v2 home/neutral terms. The only useful test is incremental Brier/LL versus the Kalshi ask on a sealed window, both directions pre-registered.
- **test:** If C-MC6's fixed test in research/model_continuous/round_6/ is still the book-side protocol, do not re-audit it. Add a Kalshi-ask arm: pre-declare a relative-distance feature, fit on earlier seasons, score sealed 2026-27 last-ask/mid, one look, both directions, multiplicity noted. Neutral=true is already a field on games tables. Single declared look: freeze the rule now; score once when the window has n_days>=14 and the pre-set n_games. Every verdict prints date_min, date_max, n_days, n_games; n_days<14 is TOO SHORT (IDEA-56). No nightly 90% LCB re-read (Gate A false-promotion is ~28.5% NBA / 31.2% NHL within 30 nights). Do not use Nov 29 or Nov 30 settlements to fit or choose a rule. Do not run research/cbb/prepare.py or rewrite data/cbb/*. Paper only; no RFQs; no builder change.
- **data_needed:** HAVE: games.neutral and FEATURES.md v2 neutral-site handling. PLAYBOOK C-MC6-CBB-RELATIVE-TRAVEL OPEN, research/model_continuous/round_6/. IDEA_QUEUE: BLOCKED — CBB travel calculator only; no fitted candidate or independently custodied eligible cohort in checked sources. Scout #23 (travel) was low value / do not pick. MISSING: a verified campus-to-venue distance table was not re-verified in this pass.
- **success_metric:** Incremental ask-relative Brier and LL 90% CI excludes 0 in the pre-declared direction, sealed n_days>=14. A travel calculator without a custodied cohort remains BLOCKED, not a maybe.
- **risk:** Low if it stays parked until custody exists. Wasted cycles if we re-open C-MC6 without new Kalshi data.
- **counterargument:** v2 already handles neutrals and still lost to the mid. IDEA_QUEUE already marked the travel calculator BLOCKED for lack of a fitted, custodied cohort. Scout #23 was explicitly 'do not pick.' This should wait until IDEA-65/80 are in motion, not jump the queue.
- **confidence:** Low (~20%) this adds anything versus the Kalshi ask. C-MC6 is already OPEN and has no established edge. FEATURES.md already has 'a shrunk team home effect and neutral-site handling' in v2.
- **evidence:** 
  - PLAYBOOK C-MC6-CBB-RELATIVE-TRAVEL [OURS; OPEN]. IDEA_QUEUE: BLOCKED — CBB travel calculator only. Scout #23 do not pick.
  - FEATURES.md: shrunk team home effect and neutral-site handling already in v2; travel distance not implemented.
  - college_pregame current_predictions sample includes neutral=True opening-week games.
- **dedupe:** Parent claim is C-MC6. This is only a Kalshi-ask arm, not a restart of the book-only calculator. Lower priority than IDEA-65/72.
- **status:** proposed, queued for Model Researcher
## Early-season neutral-tournament home-court mispricing (Maui and the rest of November)  (IDEA-2026-11-30-77)

- **bucket:** market · **priority:** 6/10
- **hypothesis:** Early-season neutral tournaments may still be priced with a leftover home-court or with the wrong 'home' team in the ticker. If so, fee-adjusted hit-ask on the listed home (or the listed favorite) should differ from true home games, after v2's neutral term, on a pre-declared tournament list.
- **test:** Pre-declare a tournament/neutral list from schedule/site fields (neutral==True, or a fixed event-name list) before looking at Kalshi y. Score last-pregame GAME (and spread) fee-adjusted hit-ask, listed-home vs true-home regular games, 2026-11-01..11-28 as development, later sealed days as the look. Single declared look: freeze the rule now; score once when the window has n_days>=14 and the pre-set n_games. Every verdict prints date_min, date_max, n_days, n_games; n_days<14 is TOO SHORT (IDEA-56). No nightly 90% LCB re-read (Gate A false-promotion is ~28.5% NBA / 31.2% NHL within 30 nights). Do not use Nov 29 or Nov 30 settlements to fit or choose a rule. Do not run research/cbb/prepare.py or rewrite data/cbb/*. Paper only; no RFQs; no builder change. Gate A applies.
- **data_needed:** HAVE neutral flag and start times. HAVE Kalshi GAME/SPREAD last candles Nov 1-28. HAVE 1,530 finals in the college_pregame workdir for that window. MISSING: a curated named-tournament table was not found in this pass (do not invent one).
- **success_metric:** Pre-declared neutral minus true-home fee-adjusted hit-ask 90% CI excludes 0, sealed n_days>=14. Development on Nov 1-28 is not a pass.
- **risk:** Medium. Most of this season's early tournaments are already in an exposed window. Easy to name the tournament after seeing residuals.
- **counterargument:** v2 already has a shrunk home effect and explicit neutrals, and still lost to the mid on 1,034+ winner games. Kalshi's listed 'home' may just be ticker order. A leftover 3-point HFA would have to show up after fees on a modest number of November neutrals; that sample may stay underpowered.
- **confidence:** Low (~20%) a tradable HFA error remains after v2's neutral flag and the Kalshi mid. November 2026 tournaments are already mostly in the exposed Nov 1-28 window.
- **evidence:** 
  - FEATURES.md: shrunk team home effect and neutral-site handling. model_config home_points=3.2.
  - cbb_games.parquet 2027 finals include neutral games (current_predictions sample starts with Villanova-Notre Dame, neutral=True, 2026-11-01).
- **dedupe:** Not C-MC6 (distance). Not IDEA-76. Not scout conference-tournament revenge (#47), which is a March claim.
- **status:** proposed, queued for Strategy Lab
## Conference-tournament and March Madness mispricings — park until March 2027  (IDEA-2026-11-30-78)

- **bucket:** market · **priority:** 3/10
- **hypothesis:** Conference-tournament auto-bid desperation, seeding-weekend misprices, and NCAA-tournament bracket/game-line gaps may be larger than regular-season NCAAB. That is a seasonal hypothesis. It is not testable as a 2026-27 forward claim until those games exist.
- **test:** Do not run now. Optional: write a March 2027 prereg (market families, auto-bid rule, seeding rule, look date, success metric) and store it under research/ideas/ or a lab prereg path, using only prior-season March as development, with an explicit warning that prior March was not custodied. No peek at 2027 conference-play residuals to rewrite the prereg. Single declared look: freeze the rule now; score once when the window has n_days>=14 and the pre-set n_games. Every verdict prints date_min, date_max, n_days, n_games; n_days<14 is TOO SHORT (IDEA-56). No nightly 90% LCB re-read (Gate A false-promotion is ~28.5% NBA / 31.2% NHL within 30 nights). Do not use Nov 29 or Nov 30 settlements to fit or choose a rule. Do not run research/cbb/prepare.py or rewrite data/cbb/*. Paper only; no RFQs; no builder change.
- **data_needed:** HAVE historical boxes and ESPN closes for prior March in seasons 2024-2026 (closing_lines covers those seasons). HAVE some historical Kalshi GAME/SPREAD/TOTAL (CBB historical GAME last: 9,948 tickers / 4,970 games starting 2025-11-03; historical SPREAD/TOTAL only ~957 events). MISSING: a labeled conference-tournament / NCAA-bracket tag table was not verified here. Scout #47 was PARKED, out of season, no data.
- **success_metric:** A written March 2027 prereg is the only success today. A trading rule is not eligible until that window is scored once, n_days>=14 or a pre-declared tournament-week rule.
- **risk:** Low if parked. High if someone 'preps' March by fitting November residuals. Paper only.
- **counterargument:** Tournament markets are usually sharper, not softer: more public money and more professional attention. Scout #47 (Sippl/Flack tourney revenge) is old, small, and Scout's 54-56% ATS figure was not in the source. Exp 32-style low-info stories already failed on regular-season closes.
- **confidence:** High (~90%) this cannot be tested honestly on a current November window. Unknown whether auto-bid desperation or seeding gaps will exist in March. Do not use last March as if it were a sealed 2027 holdout without a prereg written now.
- **evidence:** 
  - EXPERIMENT_LOG: #47 CBB conference tournament revenge: out of season, no data. PARKED.
  - IDEA_QUEUE scout #47 note: do not pick; 54-56% ATS not in the source.
  - games.parquet 2027 start_utc max 2027-03-08 00:00Z / game_day max 2027-03-07 (schedule is there; results are not).
- **dedupe:** Parent is scout #47, parked. This idea exists so the batch covers the requested topic without pretending we can score it in November.
- **status:** proposed, queued for Strategy Lab
## Finish the unfetched historical CBB alt-rung candles (111,596 matched markets were skipped)  (IDEA-2026-11-30-79)

- **bucket:** data · **priority:** 7/10
- **hypothesis:** The Nov 28 inventory fetched every matched historical CBB winner contract but only one hashed rung per older spread/total event (959 of 47,386 SPREAD, 958 of 46,603 TOTAL), and 111,596 additional matched eligible archived markets were not fetched, mostly CBB alt rungs. Historical last-horizon spreads in that sample are much wider than live-tier, so any 2025-season spread/total calibration that mixes tiers is distorted.
- **test:** Continue the public historical-tier GET, same script as college_pregame, until remaining matched eligible KXNCAAMBSPREAD and KXNCAAMBTOTAL (and GAME if any holes) candles are on disk, or until a pre-declared random sample large enough for 14+ days of 2025-26 is complete. Re-score IDEA-66/65 historical cells as a sensitivity, not as a new holdout. Single declared look: freeze the rule now; score once when the window has n_days>=14 and the pre-set n_games. Every verdict prints date_min, date_max, n_days, n_games; n_days<14 is TOO SHORT (IDEA-56). No nightly 90% LCB re-read (Gate A false-promotion is ~28.5% NBA / 31.2% NHL within 30 nights). Do not use Nov 29 or Nov 30 settlements to fit or choose a rule. Do not run research/cbb/prepare.py or rewrite data/cbb/*. Paper only; no RFQs; no builder change.
- **data_needed:** HAVE the gap documented in college_pregame REPORT.md and INVENTORY.md, and candle_coverage.json. HAVE live-tier current season apparently complete for GAME/SPREAD/TOTAL (2,410 / 15,991 / 19,470 last rows, 28 days). MISSING: the 111,596 unfetched archived markets; 1H/team-total (IDEA-71). Unmatched events remain excluded.
- **success_metric:** A coverage table: remaining unmatched, fetched, and still skipped, by series and season, plus a re-score of historical last-horizon mean ask-bid and hit-ask that is no longer one-rung-per-event. No rule adoption from the backfill.
- **risk:** Low. Time and disk. Public GETs only. Do not mix the backfill into a 'new' OOS claim.
- **counterargument:** Live-tier 2026-27 already has complete GAME/SPREAD/TOTAL candles for 28 days and is the relevant book for trading now. Filling 2025 alts is nice for power, not a prerequisite for IDEA-62/64/66 on the current season. Runtime is why it was stopped last time.
- **confidence:** High (~90%) the historical SPREAD/TOTAL candle sample is incomplete and biased (last-horizon historical spread mean ask-bid 0.260 vs live 0.036). Moderate (~50%) filling it changes a calibration number; it may not change the 'lost to the mid' conclusion.
- **evidence:** 
  - REPORT.md data table: KXNCAAMBSPREAD historical matched 47,386, candles requested 959, not requested 46,427; TOTAL 46,603 / 958 / 45,645; GAME historical 9,950 requested 9,950. 111,596 additional matched eligible archived markets not fetched, mostly CBB alt rungs.
  - last-horizon ask-bid: KXNCAAMBSPREAD historical n=957 mean 0.2599 median 0.1800 vol==0 82.0%; live n=15,991 mean 0.0355 median 0.0200 vol==0 69.7%. TOTAL historical n=956 mean 0.2773 median 0.1500 vs live mean 0.0341 median 0.0200.
- **dedupe:** Documented gap in college_pregame, not previously logged as an Ideas Bot idea. Complements IDEA-71 (missing families) rather than duplicating it.
- **status:** proposed, queued for Strategy Lab
## Custody price-free CBB forecasts (R383 path) and grade a fresh forward sample  (IDEA-2026-11-30-80)

- **bucket:** data · **priority:** 8/10
- **hypothesis:** The college_pregame report's stated next step is the right one: commit price-free forecasts to the R383 custody path before looking at the market, capture synchronized quote sizes, and grade a fresh forward sample. Without that, IDEA-65/72/73 cannot be promoted no matter how pretty a replay looks.
- **test:** Model Researcher: run research/college_pregame_2026-11-28/predict_shadow.py (or the R383 college path if it now exists) for upcoming slates, refuse to overwrite an existing daily freeze, skip games already started, and store a SHA-256 companion. Do not look at that day's Kalshi book before the freeze. Strategy Lab grades after n_days>=14 (IDEA-65). Do not start daemons. Do not run prepare.py on the shared data/cbb tree; if 2026-27 finals are needed, use a read-only workdir or a new path. Single declared look: freeze the rule now; score once when the window has n_days>=14 and the pre-set n_games. Every verdict prints date_min, date_max, n_days, n_games; n_days<14 is TOO SHORT (IDEA-56). No nightly 90% LCB re-read (Gate A false-promotion is ~28.5% NBA / 31.2% NHL within 30 nights). Do not use Nov 29 or Nov 30 settlements to fit or choose a rule. Do not run research/cbb/prepare.py or rewrite data/cbb/*. Paper only; no RFQs; no builder change.
- **data_needed:** HAVE: research/college_pregame_2026-11-28/shadow/ notes in REPORT.md — Nov 28 freeze and a v2 addendum, explicitly 'not an R383 commitment.' HAVE predict_shadow.py. MISSING: research/forecast_custody/ was NBA/NHL as of the college inventory (Nov 27 R383/R384), not college. Shared games.parquet stale (IDEA-55). Production CBB history_snapshot max 2026-11-04.
- **success_metric:** At least 14 days of price-free, hashed CBB forecasts committed before tip, with a later one-look grade vs ask (IDEA-65). A shadow folder that is not in the R383 path is not enough.
- **risk:** Low. The risk is treating the existing Nov 28 shadow as custody, or letting a stale ratings file into the freeze (IDEA-55).
- **counterargument:** Custody does not create edge. If the model keeps losing to the mid, we will have a cleaner negative, which is still useful. If 2026-27 finals and ratings are stale, a freeze today would be a freeze of a broken input.
- **confidence:** High (~85%) there is no committed college R383 ledger today, so no 2026-27 Kalshi result can be called a sealed holdout. This is process, not an edge.
- **evidence:** 
  - college_pregame REPORT.md leakage/promotion section and 'first local freeze is Nov 28; neither is an R383 commitment.' Recommended next step is R383 custody, synchronized quote sizes, fresh forward sample.
  - INVENTORY.md: research/forecast_custody/ contained the Nov 27 R383/R384 NBA/NHL file, not a college custody ledger.
  - IDEA-55 still testing: games.parquet mtime 2026-11-29 15:18 PT, 212 finals.
- **dedupe:** This is the process wrapper for IDEA-65 and for the college report's own next step. Not a new model. IDEA-52 is auto-prereg of real tickets, not CBB forecast custody.
- **status:** proposed, queued for Model Researcher
## Retest Exp 32 information-tier variance against the Kalshi CBB ask, not the book close  (IDEA-2026-11-30-81)

- **bucket:** market · **priority:** 6/10
- **hypothesis:** Exp 32 (scout #73) was NOT CONFIRMED on ESPN/DK closes: low-info teams did not show the claimed extra residual variance in a way that survived the prereg. The log explicitly said it was not checked against Kalshi CBB asks plus fee. That Kalshi arm is still worth one look, because a variance effect can be absent at the book close and present on a thinner exchange, or vice versa.
- **test:** Reuse the Exp 32 prereg's information-tier definition and sign; do not retune on Kalshi y. Join to KXNCAAMBGAME last mid/ask (complete historical+live) and to SPREAD/TOTAL only where live-tier or a completed backfill exists; report coverage. Score fee-adjusted hit-ask and, if the original target was residual variance, the same z^2-style metric on Kalshi-implied margins. Holdout must print IDEA-56 labels. The Exp 32 standing 2027 holdout of 140 games / 3 days stays TOO SHORT and must not be the Kalshi holdout. Prefer 2025-26 live/historical GAME as the declared holdout, or a post-custody 2026-27 window with n_days>=14. Single declared look: freeze the rule now; score once when the window has n_days>=14 and the pre-set n_games. Every verdict prints date_min, date_max, n_days, n_games; n_days<14 is TOO SHORT (IDEA-56). No nightly 90% LCB re-read (Gate A false-promotion is ~28.5% NBA / 31.2% NHL within 30 nights). Do not use Nov 29 or Nov 30 settlements to fit or choose a rule. Do not run research/cbb/prepare.py or rewrite data/cbb/*. Paper only; no RFQs; no builder change. Gate A applies.
- **data_needed:** HAVE: research/strategy_lab/exp32_scout73_results.json and the script docstring prereg; EXPERIMENT_LOG Cycle 21. TRAIN 11,206 games (2024-25), HOLDOUT 5,854 (5,714 of 2026 + 140 of 2027). HAVE KXNCAAMBGAME last candles: 12,358 tickers, 6,175 games, 171 days, 2025-11-03..2026-11-28. SPREAD/TOTAL historical incomplete (IDEA-79).
- **success_metric:** The pre-declared low-vs-high tier effect has a 90% CI excluding 0 on the Kalshi metric, n_days>=14, no retuning. If it fails again, mark this arm lost and stop retrying #73.
- **risk:** Low if it is one look. Medium if the tier definition is quietly changed after seeing Kalshi residuals.
- **counterargument:** The claim already failed on a large book-close sample. Kalshi GAME last books are tight (median 1¢ in the current season), so there may be even less room for a variance edge after fees. A 140-game 2027 holdout is still TOO SHORT.
- **confidence:** Low (~20%) the low-info claim will pass against Kalshi after it failed against the book. Moderate (~50%) the Kalshi arm can be scored at all on GAME (historical GAME candles are the complete series).
- **evidence:** 
  - EXPERIMENT_LOG Cycle 21: Exp 32 NOT CONFIRMED, moderate confidence. 'It has not been checked against Kalshi CBB ML asks + fee.' Exp 30/32 2027 HO 2026-11-01..11-03, n_days=3, n=140, TOO SHORT.
  - exp32_scout73_results.json n_train=11206 n_holdout=5854 holdout_by_season 2026=5714, 2027=140.
- **dedupe:** Direct Kalshi arm of Exp 32 / scout #73, which is already logged as NOT CONFIRMED on book closes. Do not reopen the book test. IDEA-70 is a conference slice, not the Exp 32 tier definition.
- **status:** proposed, queued for Strategy Lab

## Run 27b: dedupe against Model Researcher `cbb_track_2026-11-30`

Read-only check of `research/cbb_track_2026-11-30/` (PREREG.md, REPORT.md, results.json, audit.json, data/coverage.json). Frozen 2026-11-30, paper only. Shared `data/cbb` was not written (they snapshotted 6,100 files, 0 changed). Strategy Lab is already working IDEA-62, 66, 81, then 64/71. No new ideas were added. No messages sent.

**What that track already did (do not ask MR to redo it):**
- Rebuilt a paper-dir games table: season 2027 **1,506 finals** (possessions 1,504) through 2026-11-28 19:00Z, versus 212 in shared `data/cbb/games.parquet` and 1,530 in the college-pregame derivative. We did not copy either file over the shared table.
- Fit a travel/rest residual on top of frozen CBB v2 (haversine miles, log miles, tz-shift, B2B, missing flags; ridge alpha 100; train 17,418 games in seasons 2024-2026 only). Exposed 2026-27 finals n=1,477: margin RMSE 15.13→15.04; total 18.01→18.03 (slightly worse).
- Scored that model against Kalshi last pre-start ask on the same exposed college-pregame contract set (starts through 2026-11-28T19:00Z). Model-minus-ask Brier: winner +0.02283 [+0.01550, +0.02998], spread +0.02214 [+0.01709, +0.02725], total +0.00726 [+0.00385, +0.01072]. Slightly worse than frozen v2. T0 n_ask = 0 → NON-EVIDENCE. No promotion.
- Un-fee-adjusted hit-minus-ask overall: winner −0.00807, spread −0.02387, total −0.02308, plus 0.1-wide ask-band tables in `results.json`. Winner 0.9-1.0: n=325, mean ask 0.960, hit 0.978, model 0.828. This is not fee-adjusted and is not a sealed holdout.
- Liquidity audit of the same candle file we used in run 27, plus `data/cbb/kalshi` snapshots (median spread 0.18, sizes present). Alt rungs are thin (SPREAD/TOTAL median volume 0).
- Their NBA comparison is model-minus-ask Brier versus committed NBA scoreboard rows, not a same-age bid-ask table. They conclude they do not find evidence that NCAAB Kalshi gaps are larger in a usable way than NBA, with high confidence for this model and this exposed sample.

**Alt-line warning:** do not start a new "NCAAB alts are mispriced / thin" idea. Thinness is already measured. The in-sample historical SPREAD/TOTAL cells (one hashed rung per older event, n=936 / 956) show a large apparent model-better-than-ask Brier (−0.0588 / −0.0658) and are correctly labeled NON-EVIDENCE; that is the wide-book sampling bias from IDEA-79, not an edge.

**Still open, after this track:**
- SL: 62 (still needs a formal same-age NBA vs NCAAB book-width table; use MR's audit), 66 (add fees and the tighter 0.90-0.99 bands to MR's already-built un-fee-adjusted table; do not rescore the same y as a first look), 81 (no overlap), then 64 (economic open vs usable vs last) and 71 (1H / team-total / period still missing).
- Also still open on the SL side: 63 (games/day table only), 67 (fees / later window), 68 (2024-26 Kalshi vs book), 69 (hit-ask by volume tercile — the remaining alt-rung test), 70, 77, 79 (backfill, sensitivity only).
- MR: do not rerun 65 or 76 on Nov 1-28. Remaining MR work is 80 (start the already-preregistered shadow capture) and then one sealed T0 look for 65. 72/73 still open after custody. 75: B2B already in the residual and lost; only a 3-in-X flag would be new, and only on a sealed window. 74 still parked (no KenPom file). 78 still parked until March.

Each of IDEA-62..81 now has an `overlap_cbb_track` field in `ideas.jsonl`.

## Run 28 coaching/fatigue alt-lines batch

Logged 2026-11-30 ~9:20 PM PT. Twelve new ideas (IDEA-2026-11-30-82 through IDEA-2026-11-30-93). NBA first, NCAAB second. Topic is alt **game** lines (KXNBASPREAD / KXNBATOTAL / CBB SPREAD / TOTAL) driven by coaching tendencies and player fatigue, not "NCAAB alts are thin" (that remains IDEA-69/71/79). Paper only. Do not use Nov 28-29 PT settlements to fit or choose a rule. Single declared look, IDEA-56 labels, fee-adjusted hit-minus-ask (ask + rounded 7% taker fee + 1¢). Production `R_prod` for `nba|game` is still the ask (`leg_prob.w=0.0` in `data/engine/alt_ladder_v1.json`, verified this run).

**Core counterargument (every idea):** Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). A mean-shifting coaching or fatigue effect that is already in the main number will not misprice the ladder. The real question is whether the tail/shape assumption is wrong.

**Dedupe already applied:** `research/alt_factors_2026-11-30` already preregistered F1-F4 (coaching, fatigue, garbage/blowout, four interactions) with Q-A vs Q-B. These ideas are sharper single-look cuts (how the alt price should move), not a restart of that bundle. MR `cbb_track_2026-11-30` already lost a travel/B2B residual on exposed Nov 1-28; 3-in-X is the only new CBB rest piece; do not rerun travel on that window. IDEA-51 / k_legs / NS1 (0/38 situational prop tests) are player props, not this target. mass-search already sliced basic rest; do not re-slice raw B2B.

### Inventory (on disk, this run)

Verified independently unless noted:

- **NBA scored alt-game rungs:** `research/grok_work/alt_ladder_2026-11-23/rungs_scored.parquet` (mtime 2026-11-23 7:00 PM PT). 15,488 rows. NBA game family: 9,804 rungs, 121 games, 21 dates 2026-10-21..11-22 (SPREAD 4,895 / TOTAL 4,726 / ML 183). TEST ask≥0.75: n=559 rungs, 27 games, PT 2026-11-09..11-22, **n_days=9 (TOO SHORT)**, hit=0.806798 vs mean ask=0.868912. Independently recomputed.
- **Last-ask ladders (audit, not re-counted with unbounded SQL):** `research/alt_factors_2026-11-30/DATA_AUDIT.md` on `data/master.db` pick_log (last snapshot ≥15 min before start, ask in (0.03,0.97)): nba|SPREAD 9,288 rungs / 193 games / 30 PT dates 2026-10-21..11-30 (693 rungs / 15 games on Nov 28-29); nba|TOTAL 8,938 / 186 / 30 (695/15 on Nov 28-29). `data/snapshots.db` `kalshi_ladder_snapshot` (audit): 4,763,236 rows; NBA SPREAD 322,565 snaps / 9,127 tickers / 260 events, fetched 2026-10-21..2026-12-01, starts 2026-10-21..2026-12-02; NBA TOTAL 283,403 / 8,116 / 260. No pre-2026-27 Kalshi alt asks. No KX*TEAMTOTAL in that table.
- **Outcomes:** `data/game_lines.db` `game_results` 284 NBA rows, event_key dates 2026-10-21..11-29 (joined). `game_events` completed=1 is only 72 games through 2026-11-08 — do not use that flag as the finals inventory. Scores exist for the 284.
- **Factor store** `data/nba_factors/` (mtime 2026-10-28 9:02-9:03 AM PT), dates **2023-10-24..2026-10-20**:
  - `team_games.pkl`: 7,390 rows, 133 cols; seasons 2023-2025 n=2,462 each; season 2026 n=4, all dated 2026-10-20 (essentially no 2026-27 regular season). `three_in_four` 1,937 team-rows (26.2%), `b2b` 1,313 (17.8%). Trailing features present: `t_pace`, `t_rot10`, `t_top8share`, `t_bench_share`, `t_pull_when_leading`, `t_pull_when_trailing`, `t_q4_lead_starter_min`, `t_garbage_game`, `t_blowout_game`, `t_fta_drawn`, plus `rest_days`, `travel_miles`, `tz_shift`, `rest_adv`, `altitude_*`. Same-game pace / garbage_secs / margin / pts exist and **must not** be used as pregame features.
  - `player_features.pkl`: 79,146 rows, 176 cols, same date span. Includes `min`, `starter`, `prev_min`, `min_last7`, `rest_days`, `player_days_since`. Among 78,345 played rows (`min>0`): `player_days_since` median 2, p90 5, share ≥7 = 7.90%, share ≥14 = 3.40%.
  - `pbp_team.pkl`: 7,408 rows, 7 cols only (`gid`, `team`, `max_deficit`, `secs_trail10`, `secs_lead10`, `garbage_secs`, `margin_q3`). Same-game aggregates, not event PBP.
- **2026-27 boxes:** `data/raw/nba_box` 147 JSON games, dates 2026-11-11T00:30Z..2026-12-01T01:00Z (PT 2026-11-10 4:30 PM .. 2026-11-30 5:00 PM). **Gap vs Kalshi/results: 2026-10-21 through 2026-11-10.**
- **k_legs:** `research/mass_search/data/k_legs.parquet` (mtime 2026-11-30 8:51 PM PT), 62,442 rows, 2026-11-06..11-28, 19 days (nba 47,230 / nhl 9,588 / nfl 5,624). Almost all player props. SPREAD 640 + TOTAL 460 are **NFL only** (14 games, 2026-11-15..11-27). Not the NBA alt-game-line set. Injury / `proj_min` / `blowout_high` columns are prop fields.
- **g_lines.parquet** (mtime 2026-11-30 8:52 PM PT): 31,912 rows, **NFL book lines only**, 2006-10-01..2026-11-02.
- **quirky PBP / books:** `research/quirky_edges/data/nba_games_pbp.parquet` and `nba_pbp_features.parquet`: 4,920 games, seasons 2022-2025, dates 2022-10-18..2026-04-12, quarter scores and some half FTA, **not** event PBP, **no 2026-27**. `nba_joined.parquet`: 23,773 rows, book lines 2007-10-30..2026-11-23 (not Kalshi alts).
- **Injury reports:** `data/raw/nba_injury_pdf` contains only `ARCHIVED_TO_DRIVE.md`. No local PDFs.
- **NCAAB (secondary):** college-pregame last-pregame candles through 2026-11-28 PT (current season: 28 days, 2026-11-01..11-28). MR paper-dir 2027 finals n=1,506 through 2026-11-28 19:00Z. Shared `data/cbb/games.parquet` still stale (212 2027 post rows, last final game_day 2026-11-03, mtime 2026-11-29 3:18 PM PT). No NCAAB k_legs / recorder / master pick_log. No KenPom/Torvik file. No CBB `t_pull_when_leading` store. T0 n_ask=0 is NON-EVIDENCE.
- **Prop-factor caution:** `research/nba_factors/RESULTS.md` NS1 was 0/38 situational tests vs book closes on **player props**, 2023-24 to 2025-26. Do not re-slice those.

**Missing (do not invent):** event-level NBA (or CBB) PBP with clock, score state, and fouls; 2026-27 official injury PDFs / minutes-restriction log; leak-free 2026-27 trailing NBA features for 2026-10-21..11-10 (box gap); pre-2026-27 Kalshi alt asks; NCAAB player-prop family; a CBB pull-when-leading feature store.

**Cheapest / most decisive first:** 82 (shape of the ladder vs a main-line distribution), 83 (fee-adjusted 75%+ near vs far tails on a window with n_days≥14), 84 (blowout-rest × pull-when-leading on far favorite-cover spreads).

### Does the Kalshi NBA alt ladder already match a Gaussian (or frozen residual SD) around the main line?  (IDEA-2026-11-30-82)
- **Priority:** 1 (cheapest/most decisive first). **Queue:** Strategy Lab. **Status:** proposed. **Confidence:** 7/10 that this is the cheapest and most decisive first test; 4/10 that the current-season ladder is meaningfully mis-shaped versus a main-line distribution. The Nov 23 75%+ cell is only 9 PT days (TOO SHORT) and is not this test.
- **Counterargument first:** Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores.
- **Hypothesis:** If Kalshi prices each NBA alt spread/total rung from the main number plus a fixed shape, then fee-adjusted hit-minus-ask should be roughly flat across rungs once you condition on the main line and the implied distance from it. A real coaching/fatigue edge on alts requires residual mis-shape (wrong variance, skew, or blowout tails), not just a mean shift that is already in the main line. Production R_prod for nba|game is still the ask (leg_prob w=0.0 in data/engine/alt_ladder_v1.json).
- **Test:** Counterargument first: Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. Test: for each NBA game with a scored KXNBASPREAD and/or KXNBATOTAL ladder, recover the main number (closest-to-even spread; total at the quoted main) and compare realized outcomes and last pre-start asks to (a) a Gaussian with SD = frozen historical residual (or the market-implied SD from the ladder if identifiable) and (b) a simple two-piece or skew alternative declared in advance. Plot fee-adjusted hit-minus-ask and reliability by signed distance from the main number (near rungs vs far tails). One look on a window with n_days>=14, games 2026-10-21 through 2026-11-27 PT, excluding Nov 28-29 from the primary call. The already-published TEST ask>=0.75 cell in rungs_scored.parquet (n=559 rungs, 27 games, PT 2026-11-09..11-22, n_days=9, hit=0.8068 vs mean ask=0.8689) is descriptive only and TOO SHORT; do not treat it as this look. Single declared look. Print date_min, date_max, n_days, n_games (IDEA-56: n_days<14 is TOO SHORT). Do not use 2026-11-28 or 2026-11-29 PT settlements to fit or choose the rule. Primary window: leak-free pregame features, last (or last snapshot >=15 min before start) ask in (0.03,0.97). Fee-adjusted metric uses ask + rounded 7% taker fee + 1c. Paper only. No production change from one look. Gate A false-promotion risk still applies.
- **Data needed:** research/grok_work/alt_ladder_2026-11-23/rungs_scored.parquet (verified: 15,488 rows; NBA game family 9,804 rungs, 121 games, 21 dates 2026-10-21..11-22; SPREAD 4,895 / TOTAL 4,726 / ML 183). Last-ask ladders from data/master.db pick_log and/or data/snapshots.db kalshi_ladder_snapshot as inventoried in research/alt_factors_2026-11-30/DATA_AUDIT.md (not re-counted here with unbounded SQL): NBA SPREAD 9,288 rungs / 193 games / 30 PT dates 2026-10-21..11-30; NBA TOTAL 8,938 / 186 / 30; drop Nov 28-29 (audit: 693+695 rungs / 15 games) for the primary window. Outcomes from data/game_lines.db game_results (verified: 284 NBA rows, event_key dates 2026-10-21..11-29). k_legs.parquet is not this set (NBA rows are almost all player props; its 640 SPREAD + 460 TOTAL legs are NFL only, 14 games, 2026-11-15..11-27).
- **Success metric:** Pre-declared: if |fee-adjusted hit-minus-ask| on far tails (e.g. rungs whose implied p differs from the main-line Gaussian by more than a declared cutoff) is no better than on near-main rungs after fees, the shape holds and later coaching/fatigue ideas that only shift the mean should be treated as already priced. A real misshape is a signed, fee-adjusted gap that survives the single look, with n_days>=14 and n_games printed.
- **Risk:** Fitting a shape on the same rungs you score, or promoting a 9-day 75%+ cell. Mixing ML into the alt-spread/total ladder. Using Nov 28-29 to pick the SD. Reading same-game pace/margin as a feature.
- **Evidence:** Independently recomputed from rungs_scored.parquet: TEST split, family=game, league=nba, ask>=0.75: n=559, 27 games, 9 PT dates 2026-11-09..11-22, hit=0.806798, mean ask=0.868912. That is a high-price overprice, not a shape test, and n_days=9 is TOO SHORT. Production nba|game leg_prob w=0.0 verified in data/engine/alt_ladder_v1.json. Factor-store same-game outcomes must not be used as pregame features. research/nba_factors/RESULTS.md already notes a market-anchored distribution is the right starting point for alt strikes; this idea tests whether Kalshi's ladder matches that.
- **Dedupe:** Not a restart of research/alt_factors_2026-11-30 F1-F4 (those are factor families). This is the Q-B shape test those families should run against first. Not IDEA-69 (NCAAB volume terciles). Not k_legs/IDEA-59 (props). Not mass-search rest slices. Not IDEA-51 (prop minute mixture).

### Is the NBA 75%+ alt-rung overprice just juice, or is it worse on far tails than on near-main rungs?  (IDEA-2026-11-30-83)
- **Priority:** 2 (cheapest/most decisive first). **Queue:** Strategy Lab. **Status:** proposed. **Confidence:** 6/10 that a fee-adjusted, n_days>=14 near-vs-far split will be decisive; 3/10 that far tails are worse than juice can explain. The published 9-day cell is not a verdict.
- **Counterargument first:** Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. Separately, a raw hit of 80.7% vs a 86.9% ask on 75%+ rungs can be mostly taker fee; that is not evidence the shape is wrong.
- **Hypothesis:** If the only problem is taker juice on high-priced rungs, fee-adjusted hit-minus-ask should be similar for near-main 75%+ rungs and far-tail 75%+ rungs. If the ladder's tail/shape is wrong, the fee-adjusted miss should be systematically larger (or opposite in sign) on far rungs. That split is the cheap follow-up to IDEA-82.
- **Test:** Counterargument first: Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. High-price overprice can be 7% taker fee + 1c plus ordinary vig, which IDEA-59 already showed on 0.90-0.99 legs in k_legs (mostly props). Test: one fee-adjusted hit-minus-ask table on NBA SPREAD and TOTAL rungs, last pre-start ask in [0.75, 0.97), stratified in advance by distance from the main number (near / mid / far) and by market (spread vs total). Primary window 2026-10-21..11-27 PT, n_days and n_games printed; exclude Nov 28-29 from the call. Build from pick_log/snapshots + game_results so the window can exceed the 9-day rungs_scored TEST slice. Do not reuse the 559-rung TEST cell as the first look; it may appear as a pre-registered descriptive baseline only. Single declared look. Print date_min, date_max, n_days, n_games (IDEA-56: n_days<14 is TOO SHORT). Do not use 2026-11-28 or 2026-11-29 PT settlements to fit or choose the rule. Primary window: leak-free pregame features, last (or last snapshot >=15 min before start) ask in (0.03,0.97). Fee-adjusted metric uses ask + rounded 7% taker fee + 1c. Paper only. No production change from one look. Gate A false-promotion risk still applies.
- **Data needed:** Same scored ladders as IDEA-82. rungs_scored covers only through 2026-11-22 (21 dates, 121 NBA game-family games). pick_log (audit) extends through 2026-11-30 and is the way to get n_days>=14 after dropping Nov 28-29. game_results: 284 NBA finals keys 2026-10-21..11-29. Fee schedule: rounded 7% taker + 1c. Do not use k_legs (NFL SPREAD/TOTAL only; NBA is props).
- **Success metric:** Pre-declared contrast: far-minus-near fee-adjusted hit-minus-ask on 75%+ rungs, with a printed confidence interval, n_days>=14. If the contrast is near zero after fees, treat the 80.7-vs-86.9 figure as juice/short-window noise and do not chase coaching factors on high-price rungs alone.
- **Risk:** Promoting the 9-day TEST cell. Multiple unannounced distance cuts. Mixing props. Using Nov 28-29 or post-start snapshots.
- **Evidence:** Verified TEST ask>=0.75 NBA game: hit 0.806798 vs mean ask 0.868912, n=559, 27 games, 9 days (TOO SHORT). IDEA-59 already won a fee-adjusted high-price loss on k_legs (mostly props); this idea is the same fee question on NBA alt game rungs, split by distance from the main line.
- **Dedupe:** Follow-on to IDEA-82, not a second 75%+ overall test. Not IDEA-59/k_legs. Not IDEA-66 (NCAAB bands). Not F1-F4 factor bundle.

### Favorite blowout-rest (t_pull_when_leading x pregame blowout risk) should compress NBA alt-spread tails  (IDEA-2026-11-30-84)
- **Priority:** 3 (cheapest/most decisive first). **Queue:** Strategy Lab. **Status:** proposed. **Confidence:** 5/10 the mechanism is real in scores; 3/10 it is mispriced on Kalshi alt spreads after you condition on the main line. Trailing features for 2026-27 must be rolled leak-free — the factor store ends 2026-10-20, and nba_box is missing Oct 21-Nov 10.
- **Counterargument first:** Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. Pull-happy coaches may already shorten the main spread, which would automatically cheapen far favorite alts if the shape is right.
- **Hypothesis:** If favorites with a high trailing t_pull_when_leading (and/or low t_q4_lead_starter_min) sit starters once a lead is large, realized margins shrink relative to a constant-effort distribution. If the Kalshi alt-spread ladder is a symmetric (or constant-SD) shape around the main number, far favorite-cover rungs should be overpriced and the opposite dog-cover tails underpriced. Conditioning on the main line is required: if the main spread already shortens for pull-happy coaches, the alts may already be right.
- **Test:** Counterargument first: Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. Test: build a leak-free pregame flag = (favorite's trailing t_pull_when_leading or t_q4_lead_starter_min, lagged) times a pregame P(|margin|>=15) from the frozen main-line / B0 distribution, not from the same-game margin. One look, fee-adjusted hit-minus-ask on far favorite-cover alt-spread rungs (declared distance cut) vs the same rungs in low-pull / low-blowout-risk games. Direction if real: far favorite-cover asks should be too high (hit-ask < 0 after fees). Do not use same-game t_pull_when_leading, garbage_secs, or margin as features. 2026-27 trailing features require a roll-forward from 2025 and from boxes after the Oct 21-Nov 10 gap; if the roll-forward is not leak-free, restrict the look to games where trailing features exist and print the coverage hole. Single declared look. Print date_min, date_max, n_days, n_games (IDEA-56: n_days<14 is TOO SHORT). Do not use 2026-11-28 or 2026-11-29 PT settlements to fit or choose the rule. Primary window uses leak-free pregame (trailing-only) features and last (or last snapshot >=15 min before start) ask in (0.03,0.97). Fee-adjusted metric: ask + rounded 7% taker fee + 1c. Paper only. No production change from one look. Gate A still applies.
- **Data needed:** data/nba_factors/team_games.pkl (verified: 7,390 rows, 133 cols, dates 2023-10-24..2026-10-20, mtime 2026-10-28 09:03 PT; seasons 2023-2025 n=2,462 each, season 2026 n=4 rows all dated 2026-10-20). Trailing columns present: t_pull_when_leading, t_pull_when_trailing, t_q4_lead_starter_min, t_garbage_game, t_blowout_game, t_rot10, t_bench_share, t_top8share, t_pace. Same-game pull/garbage/margin/pace exist and are not pregame features. pbp_team.pkl (7,408 rows; gid, team, max_deficit, secs_trail10, secs_lead10, garbage_secs, margin_q3) is same-game only; lag before use. data/raw/nba_box: 147 JSON games, dates 2026-11-11T00:30Z .. 2026-12-01T01:00Z (gap vs Kalshi/results 2026-10-21..11-10). Alt asks and results as in IDEA-82. Do not use Nov 29-30 / Dec 1 boxes to pick the flag.
- **Success metric:** Fee-adjusted hit-minus-ask gap on far favorite-cover SPREAD rungs, high-pull x high-blowout-risk vs complement, one look, n_days>=14. If the gap is ~0 after conditioning on the main line, the shape already prices starter-pull.
- **Risk:** Leaking same-game pull/garbage. Rolling 2026-27 features through the box gap by inventing minutes. Multiple undeclared tail cuts. Treating F3 as already answered — this is the signed alt-spread-tail cut, not the F3 bundle.
- **Evidence:** team_games trailing pull/garbage columns verified present; store has essentially no 2026-27 regular season (4 rows on 2026-10-20). alt_factors PREREG already defined F3 garbage/blowout risk and t_pull_when_leading in F1 — use those definitions rather than a new feature language, but score the specific far-spread-tail cut. game_results cover 284 NBA games 2026-10-21..11-29 for outcomes.
- **Dedupe:** Sharper than alt_factors F3/F1 (do not re-run the bundle as a first look). Not IDEA-51 / k_legs blowout_high (those are player-prop flags). Not NCAAB thinness.

### Garbage-time minutes should cheapen far NBA Over alts if benches play slower than a constant-effort total  (IDEA-2026-11-30-85)
- **Priority:** 4 (cheapest/most decisive first). **Queue:** Strategy Lab. **Status:** proposed. **Confidence:** 4/10 on direction (garbage can also be sloppy and high-scoring); 3/10 it is mispriced on Kalshi alt totals after conditioning on the main total. Same 2026-27 feature-roll gap as IDEA-84.
- **Counterargument first:** Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. The main total may already be shaded for expected garbage, and garbage scoring can go either way. This is a shape/tail question, not a raw-unders question.
- **Hypothesis:** Pregame blowout risk plus a trailing tendency to play garbage minutes (t_garbage_game, t_pull_when_leading) should move the total distribution, not just the mean, if garbage pace differs from regulation pace. Pre-declared direction: far Over rungs are overpriced (unders relatively more likely) under a constant-effort total. The opposite sign must be treated as a loss for this idea, not a new idea.
- **Test:** Counterargument first: Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. Garbage time is often sloppy, foul-heavy, and can inflate scoring, which would raise totals rather than cheapen Overs. We do not have event-level pace-in-garbage on disk. Test: same leak-free blowout-risk x trailing t_garbage_game / t_pull_when_leading flag as IDEA-84. One look, fee-adjusted hit-minus-ask on far Over TOTAL rungs (declared distance from the main total) vs the complement. Direction if this idea is real: far Over hit-ask < 0 after fees. If the sign flips, report the loss; do not flip the story post hoc. Do not use same-game garbage_secs. Single declared look. Print date_min, date_max, n_days, n_games (IDEA-56: n_days<14 is TOO SHORT). Do not use 2026-11-28 or 2026-11-29 PT settlements to fit or choose the rule. Primary window uses leak-free pregame (trailing-only) features and last (or last snapshot >=15 min before start) ask in (0.03,0.97). Fee-adjusted metric: ask + rounded 7% taker fee + 1c. Paper only. No production change from one look. Gate A still applies.
- **Data needed:** Same as IDEA-84, plus NBA TOTAL rungs (rungs_scored: 4,726 NBA game TOTAL; pick_log audit: 8,938 rungs / 186 games / 30 dates). No event-level PBP for pace-in-garbage; do not invent one from t_fta_drawn or half-game FTA.
- **Success metric:** Fee-adjusted far-Over hit-minus-ask, high-garbage-risk vs complement, one look, n_days>=14, sign pre-declared.
- **Risk:** Sign-flipping after seeing totals. Using same-game garbage_secs. Combining this look with IDEA-84 as an implicit second look on the same games without a pre-declared joint rule.
- **Evidence:** t_garbage_game and t_blowout_game exist as trailing and same-game fields in team_games (same-game not usable pregame). Event-level garbage pace is missing (pbp_team is game-level aggregates). quirky_edges nba_games_pbp.parquet is quarter-score aggregates, seasons 2022-2025, dates 2022-10-18..2026-04-12, 4,920 games — no 2026-27, no clock-level pace.
- **Dedupe:** Paired with IDEA-84 but a different market (TOTAL tails) and a declared sign. Do not re-run alt_factors F3 as a blob. Not late-game fouling (IDEA-91).

### Coach trailing t_pace residual versus the main Kalshi total, then check alt-total rungs  (IDEA-2026-11-30-86)
- **Priority:** 5 (cheapest/most decisive first). **Queue:** Model Researcher. **Status:** proposed. **Confidence:** 5/10 that a residual versus the main total is identifiable historically; 3/10 Kalshi alt totals are wrong after the main total is conditioned on. Mass-search already sliced raw pace-like effects on other targets; this is the residual-plus-alts cut.
- **Counterargument first:** Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. If the main total already includes team pace, alt rungs move automatically and there is no separate coaching-pace edge.
- **Hypothesis:** If a team's trailing t_pace (and opponent t_pace) is not fully in the Kalshi main total, the residual should predict total error and should show up more on far alt-total rungs if variance is also wrong. If the residual is ~0 versus the main total, later pace-by-state ideas have nothing to stand on.
- **Test:** Counterargument first: Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. Pace is one of the first things a main total prices. A raw t_pace correlation with scoring is not an alt-line edge. Test: leak-free trailing t_pace (team + opponent) residualized on the Kalshi main total (or the last even-ish TOTAL rung). Q-A on 2023-10-24..2026-10-20 scores only (factor store window). Q-B one look on 2026-27 games where a leak-free roll-forward of t_pace exists, fee-adjusted hit-minus-ask on TOTAL rungs by residual sign and by distance from the main total. Do not fit the residual on the same 2026-27 asks you score. Single declared look. Print date_min, date_max, n_days, n_games (IDEA-56: n_days<14 is TOO SHORT). Do not use 2026-11-28 or 2026-11-29 PT settlements to fit or choose the rule. Primary window uses leak-free pregame (trailing-only) features and last (or last snapshot >=15 min before start) ask in (0.03,0.97). Fee-adjusted metric: ask + rounded 7% taker fee + 1c. Paper only. No production change from one look. Gate A still applies.
- **Data needed:** team_games.pkl t_pace (trailing) and same-game pace (not a feature), dates through 2026-10-20. 2026-27 t_pace roll-forward needs boxes or a pace feed after 2026-10-20; nba_box starts 2026-11-11 (gap Oct 21-Nov 10). Kalshi TOTAL last asks as in IDEA-82. Book totals in research/quirky_edges/data/nba_joined.parquet (23,773 rows, dates 2007-10-30..2026-11-23) are not Kalshi alts and may be used only as a Q-A diagnostic, not as the success metric.
- **Success metric:** Q-A: residual mean total error signed with t_pace, historical only. Q-B: fee-adjusted hit-minus-ask on Kalshi TOTAL rungs, residual sign x far vs near, one 2026-27 look, n_days>=14. Success requires Q-B, not Q-A alone.
- **Risk:** Using same-game pace. Fitting residual on the scoring window. Calling a book-total result a Kalshi result. Inventing 2026-27 t_pace through the box gap.
- **Evidence:** t_pace is in team_games as a trailing feature. Store ends 2026-10-20. alt_factors F1 already lists t_pace; this idea is the residual-vs-main-total, then alt-rung, cut — not a re-run of F1.
- **Dedupe:** Do not re-run alt_factors F1 as a bundle. Not mass-search player-prop pace slices. Not IDEA-75/76 NCAAB travel/B2B.

### Pace by lead/trail state — blocked for event PBP; only lagged pbp_team aggregates exist  (IDEA-2026-11-30-87)
- **Priority:** 6 (cheapest/most decisive first). **Queue:** Model Researcher. **Status:** proposed. **Confidence:** 2/10 this can be tested cleanly on current data. Event-level lead/trail pace is not on disk. Lagged game-level secs_lead10 / secs_trail10 / garbage_secs are a weak proxy only.
- **Counterargument first:** Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. State-dependent pace may already be averaged into t_pace. Without event PBP we cannot separate it.
- **Hypothesis:** If some teams speed up or slow down specifically when leading or trailing by 10+, that state-dependent pace should warp total and margin tails relative to a constant-pace shape around the main line. We cannot test the clock-level mechanism with files on disk today.
- **Test:** Counterargument first: Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. Even a real lead/trail pace effect is likely already in t_pace and the main total. Honest scope: (1) Declare this mechanism BLOCKED for event-level PBP (no clock-stamped play file, no possession-level pace-by-score-state table). (2) Optional weak proxy, only if pre-registered as such and not advertised as the mechanism test: lag pbp_team.secs_lead10 / secs_trail10 / garbage_secs (7,408 rows; same-game, must lag) as trailing team rates, then one fee-adjusted alt-total (and maybe alt-spread) look as in IDEA-86. quirky quarter scores (4,920 games, 2022-10-18..2026-04-12) are not clock-level pace and do not cover 2026-27. Do not substitute t_fta_drawn or half-game FTA. Single declared look. Print date_min, date_max, n_days, n_games (IDEA-56: n_days<14 is TOO SHORT). Do not use 2026-11-28 or 2026-11-29 PT settlements to fit or choose the rule. Primary window uses leak-free pregame (trailing-only) features and last (or last snapshot >=15 min before start) ask in (0.03,0.97). Fee-adjusted metric: ask + rounded 7% taker fee + 1c. Paper only. No production change from one look. Gate A still applies.
- **Data needed:** WAS MISSING; **now in `research/ideas/data_dig/clean/` for 2026-27** (ESPN 148,026 plays / 299 games, NBA.com 153,832 / 299, clock/score 0 nulls). Prior seasons 2023-24..2025-26 event PBP still not in this folder. Original note: MISSING: event-level NBA PBP with clock and score state for 2023-24 through 2026-27. HAVE: pbp_team.pkl aggregates (max_deficit, secs_trail10, secs_lead10, garbage_secs, margin_q3), same date span as the factor store, same-game only. HAVE: quirky_edges nba_games_pbp.parquet / nba_pbp_features.parquet, 4,920 games, seasons 2022-2025, through 2026-04-12, quarter scores and some half FTA, not event PBP. HAVE: team_games trailing t_pace / t_garbage_game. NOT a substitute.
- **Success metric:** First success is an honest blocked/not-blocked call plus, if the lagged-aggregate proxy is run, a fee-adjusted one-look gap labeled PROXY, not the mechanism. Do not promote a proxy.
- **Risk:** Pretending half-game FTA or t_fta_drawn is lead/trail pace. Using same-game secs_lead10. Filling the missing PBP with an invented scrape in this paper lane.
- **Evidence:** Confirmed: pbp_team has 7 columns and no event rows; quirky PBP files are game-level with quarter scores; alt_factors PREREG already blocked timeout / late-game fouling event PBP. This idea records the same hole for lead/trail pace.
- **Dedupe:** Related to alt_factors F1/F3 but explicitly blocked-or-proxy. Not IDEA-91 (fouling). Not IDEA-86 (average t_pace residual).

### NBA 3-in-4 (not a raw B2B re-slice) on alt-total variance and tails  (IDEA-2026-11-30-88)
- **Priority:** 7 (cheapest/most decisive first). **Queue:** Model Researcher. **Status:** proposed. **Confidence:** 5/10 that 3-in-4 changes scoring variance historically; 3/10 it is mispriced on Kalshi alt totals after the main total and after known B2B shading. Travel is not the test.
- **Counterargument first:** Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. Main totals already shade B2B and short rest. If 3-in-4 is collinear with B2B, this is a dead on-arrival rest re-slice.
- **Hypothesis:** Three games in four nights is the remaining rest flag that is not just B2B. If it fatiguing lowers scoring or raises variance, far Over and/or far cover rungs should be mis-shaped versus a main-line distribution that only knows rest_days or B2B. Direction pre-declared: far Overs are overpriced on 3-in-4 (lower or more compressed scoring). Opposite sign is a loss for this idea.
- **Test:** Counterargument first: Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. Books and Kalshi already shade main totals for B2B. mass-search already sliced basic rest on other targets. MR's NCAAB travel/B2B residual already lost — that is a different league, but the lesson is the same: a raw rest flag often adds nothing once the main number is there. Test: use team_games.three_in_four (verified present) as a leak-free pregame flag, distinct from b2b and rest_days. Q-A on 2023-10-24..2026-10-20 scores (variance and mean total residual vs a main/book total). Q-B one look on 2026-27 Kalshi TOTAL (and optionally SPREAD) rungs, fee-adjusted hit-minus-ask, 3-in-4 vs complement, far vs near tails. Build 2026-27 flags from the schedule (game_events / results keys start 2026-10-21) even though team_games stops 2026-10-20. Do not roll travel_miles as the headline test. Single declared look. Print date_min, date_max, n_days, n_games (IDEA-56: n_days<14 is TOO SHORT). Do not use 2026-11-28 or 2026-11-29 PT settlements to fit or choose the rule. Primary window uses leak-free pregame (trailing-only) features and last (or last snapshot >=15 min before start) ask in (0.03,0.97). Fee-adjusted metric: ask + rounded 7% taker fee + 1c. Paper only. No production change from one look. Gate A still applies.
- **Data needed:** team_games.pkl: three_in_four on 1,937 of 7,390 team-rows (26.2%), b2b on 1,313 (17.8%), rest_days value counts include 0 (B2B) 1,313 and 1 (one day off) 4,586; dates through 2026-10-20. Also travel_miles, tz_shift, rest_adv, altitude_* — available but not this test. 2026-27 schedule/results: game_results 284 NBA games 2026-10-21..11-29; game_events has more rows including future dates through 2026-12-01 (completed=1 only 72 through 2026-11-08 — do not rely on completed=1 for the 284 scored games). Kalshi alt asks as in IDEA-82.
- **Data-dig update 10:15 PM PT Nov 30:** `clean/schedule_rest_flags_2026-27.parquet` — NBA 3-in-4 ET 147/600 (24.5%), B2B 102/600 (17.0%). Flags use only that team's prior start times.
- **Success metric:** Fee-adjusted far-Over (pre-declared) hit-minus-ask, 3-in-4 vs not, one look, n_days>=14, after conditioning on the main total. Q-A alone does not promote.
- **Risk:** Re-slicing B2B and calling it 3-in-4. Rerunning travel. Using rest_days=0 as the flag. Fitting on Nov 28-29.
- **Evidence:** three_in_four exists and is common (26.2% of team-rows). Factor store has no 2026-27 regular season to speak of; flags must come from the schedule. mass-search and alt_factors F2 already include b2b/rest/travel — this idea is only the 3-in-4 increment vs alt tails.
- **Dedupe:** Do not re-run alt_factors F2 (b2b, rest_days, three_in_four, travel, tz, altitude) as a bundle; score only the 3-in-4 increment. Not IDEA-75/76 (NCAAB; MR already lost travel/B2B on Nov 1-28; do not copy that result here as if it were NBA). Not mass-search basic rest. Not g_lines (NFL book lines only).

### Heavy recent minutes by likely NBA starters (min_last7) versus alt-total and alt-spread tails  (IDEA-2026-11-30-89)
- **Priority:** 8 (cheapest/most decisive first). **Queue:** Model Researcher. **Status:** proposed. **Confidence:** 4/10 the minutes-load effect is real in scores; 2/10 it is mispriced on 2026-27 Kalshi alts given the box gap (Oct 21-Nov 10) and the stale factor store (through 2026-10-20).
- **Counterargument first:** Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. Heavy-minute stars may already shorten the main total. A minutes sum that is collinear with t_rot10 / t_top8share adds nothing.
- **Hypothesis:** If likely starters are coming in with a heavy min_last7 load, late-game tightness or slightly lower scoring should show up in total tails (far Overs overpriced) and maybe in compressed margins. This is a roster-level fatigue feature, not a rest_days flag.
- **Test:** Counterargument first: Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. Rotation and minutes are partly planned and may already sit in the main total and in t_rot10 / t_top8share. Test: from player_features.pkl, sum min_last7 (and optionally prev_min) over likely starters, leak-free (prior games only). Q-A on 2023-10-24..2026-10-20. Q-B one look on 2026-27 only where a leak-free join exists. The 2026-27 join is the hard part: player_features ends 2026-10-20; nba_box (147 games) starts 2026-11-11T00:30Z, so opening-night through Nov 10 cannot be filled from local boxes. Do not invent minutes for the gap. If the joinable 2026-27 set has n_days<14, label TOO SHORT and stop. Fee-adjusted hit-minus-ask on far TOTAL Overs (pre-declared) and, secondary, far SPREAD tails. Single declared look. Print date_min, date_max, n_days, n_games (IDEA-56: n_days<14 is TOO SHORT). Do not use 2026-11-28 or 2026-11-29 PT settlements to fit or choose the rule. Leak-free pregame features only; last (or last snapshot >=15 min before start) ask in (0.03,0.97). Fee-adjusted metric: ask + rounded 7% taker fee + 1c. Paper only. No production change from one look. Gate A still applies.
- **Data needed:** player_features.pkl verified: 79,146 rows, 176 cols, dates 2023-10-24..2026-10-20, mtime 2026-10-28 09:02 PT. Columns include min, starter, prev_min, min_last7, rest_days, player_days_since, prev_date. nba_box: 147 JSON games, 2026-11-11T00:30Z..2026-12-01T01:00Z (PT: 2026-11-10 16:30 through 2026-11-30 17:00). Gap Oct 21-Nov 10 versus Kalshi. Do not use k_legs.proj_min (prop projection, not a starter-load feature for game alts). team_games has t_rot10 / t_top8share / t_bench_share as team aggregates — usable as a coarser fallback, declared as such.
- **Data-dig update 10:15 PM PT Nov 30:** 2026-27 NBA minutes are on disk, including the Oct 21–Nov 10 gap: ESPN 7,897 rows / 299 games (6,643 with minutes); gap 4,061 rows (3,412 with minutes). NBA.com boxes 7,913, minutes on all.
- **Success metric:** Fee-adjusted far-Over hit-minus-ask, heavy min_last7 vs complement, one look, only on games with a leak-free minutes join, n_days>=14. Gap games excluded, not imputed.
- **Risk:** Joining same-game minutes. Imputing the Oct 21-Nov 10 gap. Using k_legs.proj_min. Promoting t_rot10 as if it were starter min_last7.
- **Evidence:** min_last7 and prev_min verified in player_features through 2026-10-20. 2026-27 boxes start Nov 11. NS1 in research/nba_factors/RESULTS.md was 0/38 situational tests vs book closes on player props (2023-24 to 2025-26) — do not re-slice those prop tests; this target is alt game lines.
- **Dedupe:** Not IDEA-51 (prop floor minutes). Not NS1 prop situational tests. Not alt_factors F2 unless minutes load was already joinable there — if F2 already includes a minutes-load join, score only the alt-tail cut and do not rebuild the feature.

### Injury-return minute restrictions versus NBA alt totals — historical Q-A only until a 2026-27 return feed exists  (IDEA-2026-11-30-90)
- **Priority:** 9 (cheapest/most decisive first). **Queue:** Model Researcher. **Status:** proposed. **Confidence:** 4/10 a minutes-restriction effect exists historically; 1/10 we can run a 2026-27 Kalshi Q-B today. Local injury PDFs are archived off-box; no current-season official injury report is on disk.
- **Counterargument first:** Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. Known returns are in the main total and in proj_min used for props. player_days_since is a proxy, not a documented cap.
- **Hypothesis:** Players returning after a long absence are often on a minutes cap, which should lower team scoring and maybe compress late-game margins if a star is capped. If that is not in the main total, far Overs should be overpriced on return games.
- **Test:** Counterargument first: Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. Markets price known injuries and expected minutes into the main line. A days-since flag without an actual restriction (many long absences are just rest or healthy returns) is a dirty proxy. Test: Q-A only on player_features 2023-10-24..2026-10-20: among players who played (min>0), player_days_since >= a pre-declared cutoff (7 and/or 14; historical shares 7.9% and 3.4%) versus same-game minutes and versus team total residual. Q-B on 2026-27 Kalshi alt totals is BLOCKED until a leak-free injury/return or official minutes-restriction feed is on disk. data/raw/nba_injury_pdf contains only ARCHIVED_TO_DRIVE.md (no PDFs locally). k_legs.injury and k_legs.proj_min are player-prop fields, not a game-line return feed, and they cover 2026-11-06..11-28 only. Do not invent report scrapes in this paper lane. If a feed appears later, preregister Q-B then; do not sneak it into this look. Single declared look. Print date_min, date_max, n_days, n_games (IDEA-56: n_days<14 is TOO SHORT). Do not use 2026-11-28 or 2026-11-29 PT settlements to fit or choose the rule. Leak-free pregame features only; last (or last snapshot >=15 min before start) ask in (0.03,0.97). Fee-adjusted metric: ask + rounded 7% taker fee + 1c. Paper only. No production change from one look. Gate A still applies.
- **Data needed:** HAVE: player_features.player_days_since (1..730), dates through 2026-10-20; among 78,345 played rows, median 2, p90 5, share>=7 = 7.90%, share>=14 = 3.40%. MISSING for 2026-27 Q-B: official injury PDFs (archived off-box), a minutes-restriction log, and player_features after 2026-10-20. NOT A SUBSTITUTE: k_legs injury labels (Not listed 43,491 / Active 3,415 / Questionable 1,562 / ...) and proj_min (NBA 100% non-null) — those are prop-leg columns.
- **Data-dig update 10:15 PM PT Nov 30:** official NBA injury PDFs 163 files, 41/41 days 2026-10-21..11-30, parsed 13,500 rows (parser imperfect: 791 suffix-first names; wrapped reasons leak). ESPN snapshot is current-only (1,033 rows; NCAAB 0). Clean the parser before a sealed look.
- **Success metric:** Q-A: signed minutes drop and team-total residual on long player_days_since returns, historical only, pre-declared cutoff. Q-B is blocked; a blocked call is a valid result. Do not promote Q-A.
- **Risk:** Treating k_legs.injury as a game-line feature. Scraping injury reports without a prereg. Using same-game minutes to define the restriction. Running Q-B on a handwritten return list.
- **Evidence:** Injury PDF folder is empty except ARCHIVED_TO_DRIVE.md. player_days_since exists only through 2026-10-20. This is recorded as a data hole, not as a 2026-27 edge.
- **Dedupe:** Not IDEA-51. Not k_legs injury slices. Not NS1 stale-news / injury prop tests in research/nba_factors/RESULTS.md. Not IDEA-89 (load among regular rotation players).

### Late-game fouling versus NBA alt totals and margins — blocked; no event-level clock/foul PBP on disk  (IDEA-2026-11-30-91)
- **Priority:** 10 (cheapest/most decisive first). **Queue:** Model Researcher. **Status:** proposed. **Confidence:** 8/10 this is correctly blocked today; 0/10 we can test the mechanism on current files. If PBP arrives later, confidence that Kalshi mis-shapes the foul-game tail is still only 3/10 until a look is run.
- **Counterargument first:** Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. Endgame fouling is standard and is likely already in close-game totals. Without event PBP, any proxy will just rediscover that close games have more FTs.
- **Hypothesis:** Trailing teams that foul late inflate totals (bonus FTs, clock stoppage, extra possessions) and can either stick a margin (FT lead protection) or unstick it (comeback variance). If the Kalshi ladder assumes a constant-pace, no-intentional-foul shape, close-game far Overs and some near-cover spreads would be wrong. We cannot test this without event-level PBP.
- **Test:** Counterargument first: Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. Late-game fouling is a well-known endgame and may already be in the main total and in close-game alt pricing. Test: do not test this mechanism now. Do not substitute t_fta_drawn, half-game FTA from quirky PBP, or Q4 score jumps for intentional fouling. Record the missing data: no clock-stamped foul/free-throw event archive, no timeout log (alt_factors PREREG already blocked timeout and late-game fouling for the same reason). If and only if event-level PBP with clock, score, and foul type is later on disk, preregister a new look: pre-declared close-game filter, fee-adjusted hit-minus-ask on far TOTAL Overs and on near-cover SPREAD rungs. Until then the result is BLOCKED. Single declared look. Print date_min, date_max, n_days, n_games (IDEA-56: n_days<14 is TOO SHORT). Do not use 2026-11-28 or 2026-11-29 PT settlements to fit or choose the rule. Leak-free pregame features only; last (or last snapshot >=15 min before start) ask in (0.03,0.97). Fee-adjusted metric: ask + rounded 7% taker fee + 1c. Paper only. No production change from one look. Gate A still applies.
- **Data needed:** WAS MISSING for 2026-27; **now in `research/ideas/data_dig/clean/`** — ESPN 148,026 plays / 299 games, 14,115 fouls including 190 Personal Take Foul; NBA.com 153,832 plays / 14,308 fouls; clock/score/wallclock 0 nulls. Prior seasons still not in this folder. Original note: MISSING: event-level NBA PBP (clock, score state, foul/FT, intentional-foul flag) for any season that we would join to Kalshi alts. NOT A SUBSTITUTE: team_games.t_fta_drawn (trailing FTA, not late-game fouling); pbp_team (no foul events); quirky nba_games_pbp.parquet half-FTA and quarter scores (2022-10-18..2026-04-12, no 2026-27). HAVE for a future join: Kalshi TOTAL/SPREAD ladders and game_results scores as in IDEA-82.
- **Success metric:** A documented BLOCKED result is the success condition now. A later look, if data arrives, uses fee-adjusted hit-minus-ask on pre-declared close-game alt rungs, one look, n_days>=14.
- **Risk:** Testing t_fta_drawn or Q4 scoring and calling it late-game fouling. Inventing a PBP scrape in this lane. Using Nov 28-29 close games to sketch a rule anyway.
- **Evidence:** alt_factors PREREG already blocked late-game fouling and timeouts for no event PBP; t_fta_drawn is explicitly not that mechanism. Independently confirmed: pbp_team is 7 aggregate columns; quirky files are game-level; no other event PBP table was found in data/nba_factors or research/quirky_edges/data.
- **Dedupe:** Do not reopen alt_factors blocked-no-data as if it were a new test. Not IDEA-85 (garbage minutes). Not IDEA-87 (lead/trail pace).

### NCAAB 3-in-X versus Kalshi alt totals and spreads, on a sealed window only (do not rerun travel/B2B on Nov 1-28)  (IDEA-2026-11-30-92)
- **Priority:** 11 (cheapest/most decisive first). **Queue:** Model Researcher. **Status:** proposed. **Confidence:** 4/10 3-in-X is a real CBB variance/mean effect; 2/10 it is mispriced on Kalshi alts after the main number. MR already lost a travel/B2B residual on the exposed Nov 1-28 window — that window is not a first look for this idea either.
- **Counterargument first:** Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. The CBB model already lost to the Kalshi mid on winner/spread/total in the Nov 28 retrospective. Rest residuals already lost on the same exposed window. 3-in-X has to beat that bar, not a book close.
- **Hypothesis:** A 3-in-X (or 4-in-8) college schedule flag is the only new rest piece left after MR's B2B residual lost. If short-week fatigue changes scoring variance, CBB alt-total (and maybe alt-spread) tails should be wrong relative to a main-line shape. This is not a claim that NCAAB alts are thin — that is already measured.
- **Test:** Counterargument first: Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. MR already fit travel + B2B on frozen CBB v2 and lost on exposed 2026-27 finals (n=1,477; margin RMSE 15.13->15.04, total 18.01->18.03 slightly worse; model-minus-ask Brier worse than v2 on Kalshi last ask through 2026-11-28T19:00Z). A 3-in-X flag that is collinear with B2B will lose the same way. Test: build 3-in-X from the schedule only (do not run research/cbb/prepare.py; do not rewrite data/cbb). Do not fit or choose the flag on Nov 1-28. Primary look is the already-preregistered sealed T0 / R383-custody window (IDEA-80 / cbb_track shadow), fee-adjusted hit-minus-ask on TOTAL and SPREAD last-ask rungs, 3-in-X vs complement, far vs near. Nov 1-28 may be used only as a labeled DESCRIPTIVE check, not the first look. Do not rerun travel on Nov 1-28. Single declared look. Print date_min, date_max, n_days, n_games (IDEA-56: n_days<14 is TOO SHORT). Do not use 2026-11-28 or 2026-11-29 PT settlements to fit or choose the rule. Leak-free pregame features only; last (or last snapshot >=15 min before start) ask in (0.03,0.97). Fee-adjusted metric: ask + rounded 7% taker fee + 1c. Paper only. No production change from one look. Gate A still applies.
- **Data needed:** Schedule/finals: research/cbb_track_2026-11-30 paper-dir 2027 finals n=1,506 (possessions 1,504) through 2026-11-28 19:00Z; college-pregame cbb_games.parquet 1,530 2027 finals, game_day 2026-11-01..11-28, n_days=28. Shared data/cbb/games.parquet is stale (212 2027 post rows, last final game_day 2026-11-03). Kalshi CBB last-pregame candles: current-season SPREAD/TOTAL last rungs exist (Run 27 inventory: SPREAD 1,152 of 1,166 games tradeable at last with vol>0 and spread<=6c is a liquidity fact, not this test; use last ask even on thin rungs but print volume). No KenPom/Torvik file on disk. No NCAAB k_legs / recorder / master pick_log. T0 n_ask=0 on 2026-11-29 00:25:44 PST is NON-EVIDENCE, not a fail.
- **Data-dig update 10:15 PM PT Nov 30:** NCAAB rest flags in `clean/schedule_rest_flags_2026-27.parquet` — 3,168 team-games, B2B 211 (6.7%), 3-in-4 ET 87 (2.7%), 3-in-5 154 (4.9%). PBP/boxes also in this folder. Do not run `research/cbb/prepare.py`; do not rewrite `data/cbb/*`.
- **Success metric:** Fee-adjusted far-rung hit-minus-ask, 3-in-X vs not, one sealed look with n_days>=14 (or wait). A descriptive Nov 1-28 table is not a promotion.
- **Risk:** Rerunning travel/B2B on Nov 1-28 and relabeling it 3-in-X. Using the exposed window as a first look. Promoting T0 n_ask=0. Repeating the thin-alts story.
- **Evidence:** Run 27b dedupe: B2B is in the residual and lost; only 3-in-X is new; do not rerun 65/76 on Nov 1-28. three_in_four is an NBA factor-store column; CBB must be built from the schedule. In-sample historical CBB one-rung SPREAD/TOTAL Brier wins are NON-EVIDENCE (sampling bias).
- **Dedupe:** This is the remaining rest piece of IDEA-75, not a new travel idea, not IDEA-76, not a thinness idea (69/71/79 stay as they are). Not IDEA-88 (NBA). Overlap with cbb_track: use the sealed T0 path, do not rescore the exposed y as a first look.

### NCAAB trailing starter-pull / blowout-bench rates versus alt-spread tails  (IDEA-2026-11-30-93)
- **Priority:** 12 (cheapest/most decisive first). **Queue:** Model Researcher. **Status:** proposed. **Confidence:** 3/10 a trailing CBB pull-when-leading feature can be built from historical player boxes; 2/10 it is mispriced on Kalshi alt spreads after the main number. 2026-27 shared boxes are incomplete; do not run prepare.py.
- **Counterargument first:** Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. CBB blowouts are common and the main spread already has a huge residual SD. Sitting starters may already be in that SD.
- **Hypothesis:** College staffs also sit starters in blowouts, which should compress large margins relative to a constant-effort shape around the main spread. If a leak-free trailing pull-when-leading / starter-minute-when-leading rate can be built from historical boxes, far favorite-cover CBB alt spreads should be overpriced when blowout risk is high.
- **Test:** Counterargument first: Kalshi alt lines are probably priced off the main line plus a distribution assumption (Gaussian or a frozen residual SD). Mean-shifting coaching or fatigue that is already in the main number will not move alt-rung prices relative to that shape. The real question is whether the tail/shape assumption is wrong, not whether the raw effect exists in scores. CBB margins are already wide (exposed v2 margin RMSE ~15). A blowout-tail effect can exist in scores and still be in the main number. Early-season boxes are messy (short rotation samples, exhibition-like games). Test: attempt a leak-free trailing feature from historical CBB player boxes only (do not run research/cbb/prepare.py; do not rewrite data/cbb). If the feature cannot be built without those writes, stop and report BLOCKED / missing files. Do not fit on Nov 1-28. One sealed-window fee-adjusted look on far favorite-cover SPREAD rungs, high trailing-pull x pregame blowout risk vs complement, same custody path as IDEA-92. This is not a thin-ladder idea. Single declared look. Print date_min, date_max, n_days, n_games (IDEA-56: n_days<14 is TOO SHORT). Do not use 2026-11-28 or 2026-11-29 PT settlements to fit or choose the rule. Leak-free pregame features only; last (or last snapshot >=15 min before start) ask in (0.03,0.97). Fee-adjusted metric: ask + rounded 7% taker fee + 1c. Paper only. No production change from one look. Gate A still applies.
- **Data needed:** Need historical CBB player/box minutes to lag; confirm on disk before building (shared data/cbb team/player box coverage is incomplete for 2027 — games.parquet 2027 post n=212, stale mtime 2026-11-29 15:18 PT). MR paper-dir games (1,506 finals through 2026-11-28 19:00Z) may not include player minutes — say so if they do not. Kalshi SPREAD last candles as in Run 27 / cbb_track. No event PBP. No KenPom.
- **Data-dig update 10:15 PM PT Nov 30:** NCAAB event PBP 768,199 plays / 1,573 games and boxes 49,693 rows / 1,580 completed games (35,774 with minutes) are in `data_dig/clean`. Do not run `prepare.py`.
- **Success metric:** If the feature is missing, a blocked/missing-data result. If built leak-free, fee-adjusted far favorite-cover hit-minus-ask, one sealed look, n_days>=14.
- **Risk:** Running prepare.py to "fill" boxes. Using same-game starter minutes. Fitting on Nov 1-28. Turning this into another thin-alts write-up.
- **Evidence:** No CBB equivalent of team_games.t_pull_when_leading was found in the factor store (that store is NBA). Shared 2027 boxes are stale/incomplete. This idea starts with an inventory check, not an assumed feature.
- **Dedupe:** NBA analogue is IDEA-84, not a copy-paste of features. Not IDEA-71/69/79 (period/team-total/thin rungs/backfill). Not IDEA-77/78. Not a cbb_track travel redo.

## Data dig 2026-11-30 evening PT (stream 3 + sports data)

Logged 2026-11-30 ~9:30–10:00 PM PT. Firecrawl used only for source discovery (4 searches, 8 credits). Almost all rows came from free APIs / official PDFs / nflverse (CC BY 4.0). Write target: `research/ideas/data_dig/`. Paper only. No bets, no live DBs, no Kalshi endpoints, did not run `research/cbb/prepare.py`, did not rewrite `data/cbb/*`. Did not use Nov 29–30 settlements to fit or choose a rule.

**Inventory now in `research/ideas/data_dig/clean/` (verified from those files):** ESPN NBA event PBP 148,026 plays / 299 completed games / 2026-10-21T23:00Z..2026-12-01T01:00Z, clock+score+wallclock 0 nulls, 14,115 fouls including 190 Personal Take Fouls; ESPN NBA player boxes 7,897 rows / 299 games including the **151-game box gap** before 2026-11-11T00:30Z (76,034 plays / 4,061 box rows in the gap). Official NBA injury PDFs 163 files, 41/41 days 2026-10-21..11-30, parsed 13,500 rows (parser is imperfect: suffix names and wrapped reasons). ESPN injury snapshot 1,033 rows as-of 2026-12-01T05:25:01Z (NBA 112 / NHL 121 / NFL 800 / NCAAB 0). NHL official PBP 121,899 plays / 383 finished games / 2026-10-07..11-30; boxes 15,320 rows with TOI on all. nflverse 2026 PBP 31,060 plays / 178 games / weeks 1–12 / 2026-09-09..11-29 (do not fit on Nov 29); injuries 3,834; snaps 16,615. Rest flags for NBA/NHL/NFL in `schedule_rest_flags_2026-27.parquet` (NBA 3-in-4 ET 147/600 team-games = 24.5%; B2B 102/600 = 17.0%). NCAAB ESPN PBP 768,199 plays / 1,573 games / 2026-11-01T14:30Z..2026-11-29T03:30Z (57,018 fouls; 7 completed games had no plays); boxes 49,693 rows on all 1,580 completed games (1,395 of them with tip ≥ 2026-11-04Z). NCAAB rest flags: 3-in-4 ET 87/3,168 (2.7%), 3-in-5 154 (4.9%), B2B 211 (6.7%).

**Unblocks:** IDEA-91 and IDEA-87 (NBA event PBP with clock/fouls/score). IDEA-89 (2026-27 minutes, including the Oct 21–Nov 10 gap). IDEA-90 (dated official injury reports; parser needs a cleanup pass before a sealed look). IDEA-88 (2026-27 3-in-4 flags). IDEA-92/93 are unblocked in this folder (schedule, boxes, 3-in-X flags, and PBP for a pull-when-leading construction). Do not run prepare.py or rewrite data/cbb. A sealed look still has to be built leak-free.

**Quant paper tests (see `data_dig/methods.md` and `experiments/results.json`). None promoted.** E1: ask-only logloss 0.51490 beats model-only 0.55088 on 9,804 NBA game rungs, 121 games, 2026-10-21..11-22, n_days=21; test split n_days=9 is TOO SHORT. E2: one-rung-per-game flat $1 pnl −6.72 (roi −0.0556); half Kelly ended at 19.33 / full Kelly at 0.04 from a $1,000 start — do not Kelly-size this `p_model`. E3: de-vig methods tied on prior-season MLs (n=23,508, n_days=3,632). E4: book home-win and over correlation ≈ 0; independence stands.

### Kalshi same-game ML/spread + total joints vs independence, frozen E4 rho  (IDEA-2026-11-30-94)

- **Priority:** 6. **Queue:** Strategy Lab. **Status:** proposed. **Confidence:** 4/10 the book rho carries over; 3/10 a copula adjustment beats independence after fees.
- **Hypothesis:** If home-win and over are essentially uncorrelated, the independence product of Kalshi asks is already the right joint, and a Gaussian copula at the frozen E4 prior rho will not beat it.
- **Test:** Counterargument first: a near-zero book correlation does not imply Kalshi same-game joints are independent, and cover-vs-over is not moneyline-vs-over. Do not estimate rho on the Kalshi sample you then score. Freeze rho at the E4 prior (Pearson 0.0118, plus a rho=0 arm). Pair one predeclared near-main ML or SPREAD rung with one near-main TOTAL rung on the same NBA game, last pregame ask, 2026-10-21..11-22 (or a later sealed window). One look. Four-way / two-leg logloss plus fee-adjusted joint hit-ask (fee = 0.07*a*(1-a)). Print date_min, date_max, n_days, n_games (IDEA-56: n_days<14 is TOO SHORT). Do not use 2026-11-28 or 2026-11-29 PT settlements to fit or choose a rule (and do not use them as a confirmation look). Paper only; no RFQs; no builder change.
- **Data needed:** E4 prior in `research/ideas/data_dig/experiments/results.json`; `rungs_scored.parquet` NBA game family (9,804 rungs, 121 games, 2026-10-21..11-22). Need a predeclared pair rule.
- **Success metric:** Copula wins only if holdout logloss is strictly better than independence, fee-adjusted joint hit-ask is not worse, and n_days>=14. No promotion from this one look.
- **Risk:** Picking the pair after seeing y. Fitting rho on the Kalshi window. Treating a two-rung product as a fillable parlay.
- **Counterargument:** E4 already found rho~0, so this may be a nothing-burger. Real dependence is more likely in same-player props (IDEA-23) or late-game foul/pace states (IDEA-87/91).
- **Evidence:** E4 holdout n=245, n_days=32, 4-way logloss independence=copula=1.25984 at rho=0. No promotion. CORRECTION 2026-11-30 ~10:15 PM PT: `research/quant_models_2026-11-30/REPORT.md` legal k_legs sample (59,874 legs / 261 games, train Nov 6–21, eval Nov 22–27; Nov 28–29 excluded) found pooled same-game miss dispersion D=1.1787, p=0.0925 — the 1.465 figure does **not** hold. Locked train copula rho=0.015; C1/C2 did not beat independence on log loss. Different universe (mostly props) than this game-family test, but a second negative prior. Do not cite 1.465 as a reason to run IDEA-94. Exp 51 closed IDEA-82/83 (ladder ≈ Gaussian; no distance edge).
- **Dedupe:** Not IDEA-23 (same-player copula). Not a restart of parlay_lab walkforward_dependence. Not E4 itself. Overlaps teammate quant_models_2026-11-30 copula (k_legs, rho 0.015, failed) — different universe, same “do not expect a copula win” prior. Adjacent to Exp 47, not a retry of it. Not a retry of IDEA-82/83 (Exp 51 lost).


**Finish 2026-11-30 ~10:15 PM PT:** recount of `clean/` applied to `data_dig/README.md` (gap box minutes are 3,412/4,061, not all 4,061; ESPN box minutes 6,643/7,897). `raw/` packed to `raw_archived.tar.gz` (49M); `data_dig/` is 114M; 29G free on `/workspace`. Papers catalog (`data_dig/papers/CATALOG.md`) lists only documents actually read (quant_models REPORT, Exp 51 log+JSON, this dig's methods/results) — not unread Kelly/Shin PDFs. E1–E4 unchanged, none promoted. **Do not build on 1.465× clustering or an alt-ladder shape/distance edge** (legal-sample D 1.1787, p 0.0925; Exp 51 lost IDEA-82/83). IDEA-94 updated with that correction; still proposed, not sent. Data now on disk unblocks the *collection* gap for IDEA-87/89/90/91/88 and, in this folder only, 92/93 (do not run `prepare.py`). Firecrawl end remainingCredits 51,612 (112 used on the shared team this window; this job's tool results attributed 8; cap 45k not approached).

## Run 29 (2026-11-30 ~10:20 PM PT): results on 62-85, five new ideas (95-99)

Results recorded (from SL Exp 48-54, EXPERIMENT_LOG through line 2873):
- IDEA-62 won as a cost fact (Exp 50): NCAAB less usable than NBA in every family; median spread the same. Not an edge.
- IDEA-64 won on its metric (Exp 53) only because the open book is 18-32c; LAST beats WAIT; every entry loses to the ask.
- IDEA-66 won as a deliverable (Exp 48): CBB GAME -2.02, SPREAD -3.21, TOTAL -3.32 after fees; GAME .93-.99 roughly break-even.
- IDEA-67 lost, IDEA-81 lost (stop retrying #73), IDEA-82/83/84/85 lost (Exp 51/52: alt ladders ~ Gaussian; 75%+ overprice is juice; 85 wrong sign).
- IDEA-71 won as a deliverable (Exp 54): NCAAB 1H/1H spread/1H total/team total lose 3.1-5.4 pts to the ask.
- IDEA-94 left proposed; overlap note vs Exp 47 added.
- A14 and BIG44 settled NO (13/14 and 36/37 resolved); BIG44's 3 misses were all in LAL@HOU (Exp 47). New open ticket: Blaine's 12-leg NFL spreads, Dec 6-7, 467.35x, $0.9726.

New ideas (full fields in ideas.jsonl):
- **IDEA-95** (SL+MR): regress real combo markup on a frozen-copula uplift (rho from Exp 47 TRAIN) to see if the maker charges for same-game correlation. Exp 19's named next step. Conf 4/10.
- **IDEA-96** (SL): forward prereg of a REB/STL/BLK YES <0.80 exclusion (reverses IDEA-10; Exp 45 REB -4.52, STL -4.91, BLK -8.47). Conf 5/10 sign, 3/10 clears CI.
- **IDEA-97** (SL): CBB moneyline .93-.99 as safe filler instead of NBA/NHL .90-.99 props (Exp 43 -1.96 vs Exp 48 +2.13/+0.25, CIs span 0). Conf 5/10 beats props by 1+ pt.
- **IDEA-98** (MR): calibration slope drift (b 0.909 TRAIN -> 0.957 TEST); test season-week dependence before freezing calibrators. Conf 3/10.
- **IDEA-99** (SL): daily mark-to-market and exit-book log on the Dec 6-7 NFL ticket and later early entries (Exp 44: game day more accurate than T-5d). Conf 6/10 useful log, 2/10 edge.

Strongest overall counterargument: every graded family so far loses to the Kalshi ask after fees; these ideas mostly reduce losses (filler choice, exclusions) or test the maker, they do not show a positive edge.


## Run 30 (2026-12-01 ~12:20 AM PT)
- IDEA-95 inconclusive (Exp 57): every sample rejects slope 0, so the maker does not ignore same-game correlation; leans against IDEA-23. Size unresolved (pooled 0.95, fills 3.73, quotes 0.72).
- IDEA-96 and IDEA-97 testing: preregs frozen 22:19 / 22:16 PT Nov 30, forward from Dec 1, one look at 14 days.
- IDEA-99 testing (Exp 58): Q5COT2EIU has no exit bid (empty combo book); fill 0.002 is ~3.9x the product of leg asks 0.000507. Cash-out (IDEA-06) is not available on this combo; any hedge would have to be on legs (IDEA-21).
- New **IDEA-100** (SL): hold leg count fixed and test whether stacked same-game tickets pay extra markup beyond the copula uplift. Conf 3/10.

## Run 31b (2026-12-01 ~3:30 AM PT) region-beta / key numbers
Source: Blaine's nfl__aj reel via Grok Bot. Full note in region_beta_2026-12-01/ (NOTE.md, SIBLINGS.md 16 ideas, PREREG_SL.md). nflverse PBP 2021-25 REG, 1,359 games, late = Q4/OT <=8:00.
- Trailing 4th-down go rate: 35.3% (120/340) down 1-3 vs 72.4% (163/225) down 4-6 vs 68.2% (159/233) down 7-8. Win rate from first late snap 38.0% / 22.1% / 17.9%.
- Reel tactic backwards: up 3 invites a tying FG; up 4 forces TD-or-bust. No declined PAT in 57/57 up-3 TDs.
- **IDEA-101** (SL): key-number mass 3/6/7/8 vs KXNFLSPREAD/TOTAL alt ladder. Conf 3/10.
- **IDEA-102** (SL): late lead-bucket jump 3->4 in live/alt pricing. Conf 3/10.
- **IDEA-103** (SL): non-monotonic scoring mix vs live totals. Conf 2/10.
- Counterargument: Kalshi already bumps 3 and 7 in one snapshot; every family tested loses to the ask; live NFL ask history may not exist (forward capture only).


## Run 32 (2026-12-01 ~4:20 AM PT)
New inputs: API backfill (combos 193 -> 571 lines; 272/272 window tickets, 12 wins, -$629.39 on $836.60; lifetime realized -$2,800.92), SL Exp 59-66.
- IDEA-100 testing: Exp 62 no comparison possible; forward prereg frozen (SL expects CLOSED-NO-DATA).
- IDEA-101 testing (forward prereg, master.db has 200k pregame NFL spread stamps). IDEA-102/103 parked (no live stamps; needs a live poller = owner call).
- IDEA-06 note: 4 cash-outs in the window, all profitable (+$11.65 to +$13.79); sell fees ~$1.4-1.9 each.
- Exp 60/61/66: safe stacks 0/8 vs 2.34 fill-implied; 0/28 40+ alts pass the EV>=1 and misses<1 rule; props beat ask +7.0 pre-fee, game lines do not.

New ideas:
- **IDEA-104** (SL): whole-book actual vs fill-implied wins by type and payout band, all 756 events. Conf 7/10 buildable, 4/10 a band is clearly worse than price.
- **IDEA-105** (SL+MR): forward props-only vs game-line split, hit minus ask after fees, 14-day look. Conf 3/10.
- **IDEA-106** (SL): CFB team-total key-number rungs vs Kalshi ladder, bowls. Conf 2/10.

Strongest counterargument: the book is down ~$2.8k lifetime and every graded family loses to the ask after fees; 104 is a cut list, 105 rests on 8 days that disagree with Exp 43, 106 is small-n.

## Run 33 (2026-12-01 ~6:20 AM PT)
Inputs: combos 571 (unchanged); EXPERIMENT_LOG 3116 (Exp 67-72); scout 135 (#119-#120, not ours); IDEA_QUEUE 1053 (no Ideas items).
Statuses: IDEA-104 won (deliverable: A/E 0.53, 5-50x cut candidate); 105/106 testing (frozen preregs); 64/71 inconclusive (CLOSED-NO-DATA).

### IDEA-2026-12-01-107 — 5-50x autopsy: is the 0-for-65 band bad legs or bad construction?
- **hypothesis**: Exp 67: 5-50x tickets went 0 wins vs 4.45 expected (n 65, P(0|fair)=0.009). Either the legs inside them are overpriced (a leg-type problem that also poisons other bands) or the legs are fine and the joint is (correlation/construction). The fix differs: ban a leg type vs cut the band.
- **test**: Leg-level: for every leg in the 65 5-50x tickets with a fill ask, r=(y-a-0.07a(1-a))*100, game-clustered, vs the same for legs in <5x tickets. Split by leg price band (50-70c, 70-85c, 85c+), prop vs game line, n_legs. Then compare product-of-leg-hit-rates vs ticket win count (construction gap).
- **data_needed**: data/real_kalshi_combos.jsonl, data/real_bets/*_legs.json, exp67_idea104_tickets.json (on disk).
- **success_metric**: Either leg r in 5-50x < leg r in <5x with CI excluding 0 (leg problem -> name the leg type), or leg r similar and realized wins < product of leg hit rates (construction problem). Descriptive; feeds a frozen band rule, not a builder change.
- **risk**: Small n; many 5-50x tickets may lack leg files; overlaps IDEA-2026-11-28 price-band rule (50-70c legs).
- **counterargument**: 0 wins vs 4.45 can be pure bad luck in a band chosen after looking at 5 bands (P(any band 0)/~5 is not 0.009). A leg split this small will likely be inconclusive.
- **confidence**: 4/10 it finds a nameable cause
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-01-108 — Cash-out counterfactual: settle the 14 closed-early tickets as if held
- **hypothesis**: Exp 67 excluded 14 closed-early tickets (8 window, 6 profitable for +$89.19 on $67.02). If held tickets would have won, A/E 0.53 is understated and our cash-out timing cost money; if they would have lost, cash-outs are our one real skill and IDEA-06 should become a rule.
- **test**: For each closed-early ticket, read its legs and each market's final result (public GET or settlement rows already in the ledger). Compute held payout vs cash-out proceeds per ticket; recompute A/E including held outcomes.
- **data_needed**: combos close rows (8 window), Risk's historical GET output (6 closed early), legs files, public market results (read-only GET, no order endpoints).
- **success_metric**: Sum(cash-out proceeds) - Sum(held payout) with per-ticket list; A/E with and without the 14. Promote a cash-out rule only if proceeds beat held on >=10 of 14 AND the sum is positive (still descriptive; n tiny).
- **risk**: 14 tickets is anecdote-level; historical tier legs may be unrecoverable.
- **counterargument**: Cash-outs are sold at the bid with spread, so on average they should lose to holding a fair ticket; 6 profitable sales may just be tickets whose legs were already winning.
- **confidence**: 3/10 it changes any rule; 8/10 it is cheap and closes SL's stated gap
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-01-109 — Mirror of Exp 69: are the 7-15c sides of totals underpriced?
- **hypothesis**: Exp 69 broad universe: NCAAF+NCAAMB totals at 0.85-0.93 hit 0.861 vs ask 0.889, r after fee -3.45 [-5.56,-1.33] (n 1,239). If the favorite side is overpriced by ~3c, the opposite side may be underpriced unless the spread eats it.
- **test**: Same parquet, same last-pregame candle rule: the opposite side of each of those markets (asks ~0.07-0.15). r=(y-a-fee)*100, game- and day-clustered. Report the bid-ask width so we see how much the spread takes.
- **data_needed**: kalshi_pregame_prices.parquet (on disk; read-only).
- **success_metric**: r after fee > 0 with game-clustered CI lower > 0 on the exposed sample, then freeze for a forward look; else lost.
- **risk**: Exposed data; the 1,239 set may already include both sides; longshot legs are not usable in big parlays (Blaine safety bar), so even a win is a singles-only edge.
- **counterargument**: Classic favorite-longshot says longshots are the overpriced side; a -3.45 favorite side plus a 1-2c spread plus fee likely leaves the mirror near zero.
- **confidence**: 2/10
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-01-110 — What makes a blowup game? Explain Exp 69/71 overdispersion with margin surprise
- **hypothesis**: Exp 69: on 40+ leg tickets 5+ miss games are about double expectation (5 vs 2.4) and D=1.19; Exp 71: game-level D 1.51 on 454 games. If those games are the ones where the final margin missed the pregame spread by a lot (blowout -> starters sit, unders/overs flip together), a one-factor game-margin latent explains the dependence and the model can price it pregame.
- **test**: For games with >=2 legs on our tickets: regress misses-minus-expected on |final margin - pregame spread| and on leg mix (starter props, overs vs unders). Then fit a one-factor copula with the factor = margin surprise and check if D drops toward 1 on a held-out week.
- **data_needed**: Exp 71 legsets, legs files, final scores and closing spreads (games parquet / Odds API historical on disk).
- **success_metric**: Margin-surprise factor cuts residual D from ~1.5 to <1.2 on held-out games and improves joint log-loss vs product; else lost.
- **risk**: Margin surprise is post-game; only useful if a pregame proxy (spread size, total, rest) predicts it. Overlaps IDEA minutes-mixture floor idea and Exp 59/71.
- **counterargument**: Exp 47/run-30 copula rho ~0.015 gave no log-loss gain; the overdispersion may be a handful of games (5 vs 2.4) that no pregame feature predicts.
- **confidence**: 3/10
- **queued_for**: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d)


## Run 34 (2026-12-01 ~8:20 AM PT)
Results: IDEA-107 inconclusive (Exp 73 leans legs; game lines 0.50-0.85 lose ~5 pts, CIs touch 0). IDEA-108 inconclusive (hindsight sell beat hold by +$477.91 on 14, survivorship-shaped; IDEA-06 still untested). IDEA-109 lost (Exp 75). IDEA-110 still with MR. IDEA-29 gets partial support from Exp 73.

### IDEA-2026-12-01-111 — Did we buy our game-line legs too early? Own-fill CLV on the Exp 73 legs
- **hypothesis**: Exp 73: 5-50x game-line legs hit 0.702 vs ask 0.740, r -5.09 [-10.85, +0.34] (426 legs), while props were -1.03 and the 0.85+ bands about 0. If game lines were bought hours before start and the price drifted against us, the loss is an entry-timing tax we can avoid by entering at the last pregame candle, not a reason to ban a leg type.
- **test**: For each priced game-line leg in exp73_idea107_legs.json, join the ticket placed_at from data/real_kalshi_combos.jsonl and the leg market last hourly candle ending <= start (public candle GET after settlement per Exp 43, or kalshi_pregame_prices.parquet where covered). CLV = last - fill ask. Report hit-minus-ask and r split by CLV sign and by lead time (<1h, 1-6h, >6h), game-clustered. Props as control.
- **data_needed**: research/strategy_lab/exp73_idea107_legs.json, data/real_kalshi_combos.jsonl (placed_at), public hourly candles or kalshi_pregame_prices.parquet (read-only).
- **success_metric**: Early (>6h) or CLV<0 game-line legs have r CI below the late/CLV>=0 group, and the late group CI covers 0 -> freeze "enter game-line legs within 1h of start" for one forward look. Else lost.
- **risk**: placed_at is the combo fill time; many legs may lack candle history; 34 days of game lines, so cells will be thin.
- **counterargument**: Liquid Kalshi game lines track book closes closely (run 27 note: last-pregame CBB median ask-bid 1c), so CLV is probably small and the -5 pts is pick quality or noise (its CI touches 0).
- **confidence**: 3/10
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-01-112 — NCAAMB totals: does buying 6h early cost extra? Paired t6 vs last on the same sides
- **hypothesis**: Exp 75: NCAAMB 7-15c total sides at t6 r -5.91 [-9.01, -2.11] vs at last -2.48 [-5.41, +0.73]. If early NCAAMB totals are systematically worse, every NCAAMB total leg should be bought at the last pregame candle, never early.
- **test**: kalshi_pregame_prices.parquet: every NCAAMB total side (NCAAF as control) with both a t6 and a last candle. Paired r(t6) - r(last) per side, all price bands, game- and day-clustered; also ask-bid width at t6 vs last.
- **data_needed**: kalshi_pregame_prices.parquet (on disk; read-only).
- **success_metric**: NCAAMB paired difference CI upper < 0 across bands -> standing timing rule (NCAAMB totals at last pregame). Else lost.
- **risk**: Post-hoc on exposed data (t6 was a sensitivity cell); t6 n was about a third of last in Exp 75 (358 vs 1,131); the last candle is not a guaranteed fill price.
- **counterargument**: The t6 vs last gap in Exp 75 compares different market sets; once paired it may vanish. IDEA-97 already moves fillers to last-candle CBB ML, so the decision value may be small.
- **confidence**: 4/10
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-01-113 — Game-line legs at 0.50-0.85: is the loss where our model disagreed with the ask most?
- **hypothesis**: Exp 73: 5-50x game-line legs at 0.50-0.70 r -6.56 and 0.70-0.85 r -4.74 (CIs touch 0). If the loss concentrates where model p sat furthest above the ask, the game-line model is overconfident (winner curse) and should be shrunk toward the ask for game lines. IDEA-58 fade test found model-above-ask NBA prop legs no worse than the rest, so game lines may behave differently.
- **test**: For Exp 73 game-line legs with a stored model p (report coverage first), terciles of (p_model - ask): r and calibration slope per tercile, game-clustered. If gap-driven, fit w in p = ask + w(p_model - ask) on legs before a cutoff date and score held-out log loss after.
- **data_needed**: research/strategy_lab/exp73_idea107_legs.json, data/real_bets/*_legs.json model p fields, settlements.
- **success_metric**: Top-gap tercile r CI below bottom tercile AND fitted w < 0.5 improves held-out log loss vs raw model. Else lost.
- **risk**: Model p may be missing for hand-picked legs; 296 games; overlaps IDEA-61 regression-to-market framing.
- **counterargument**: MR declined IDEA-61 as a ~1 pt production effect; the Exp 73 CIs touch 0, so this may chase noise.
- **confidence**: 3/10
- **queued_for**: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d)

### IDEA-2026-12-01-114 — Freeze Exp 73 candidate: game-line legs 0.50-0.85 vs everything else, one forward look
- **hypothesis**: Exp 73 named a candidate (down-weight game-line legs at 0.50-0.85, forward only). IDEA-29 (drop 50-70c) is testing but does not split game line vs prop; IDEA-105 splits props vs game lines but not by band. Freeze the exact cell now so it is tested out of sample instead of re-sliced.
- **test**: Prereg from Dec 2: every leg on real tickets plus quote-only hunt legs. Cell A = game line at ask 0.50-0.85, cell B = all other legs. r after fee, game-clustered; one look at n_days >= 14 (IDEA-57 schedule).
- **data_needed**: Forward legs files and settlements; public candles for hunt legs.
- **success_metric**: A - B < 0 with CI upper < 0 at the single look -> builder down-weight candidate. Else lost.
- **risk**: Overlaps IDEA-105 and IDEA-29 (multiplicity); hunt legs are not fills.
- **counterargument**: If IDEA-105 frozen split can take this as a secondary readout, a separate prereg adds multiplicity for little gain.
- **confidence**: 3/10 it wins; 7/10 cheap
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)


## Run 35 (2026-12-01 ~10:20 AM PT)

Status updates from SL Exp 77-79 (SL2_IDEAS_111_114_SUMMARY.md): IDEA-111 lost (paid about the close, CLV -0.20; loss is outcomes not price). IDEA-112 won, small (paired d -0.22 [-0.29,-0.13]; 0.85+ band -1.43). IDEA-114 testing (secondary built, GL-MID arm likely empty: 7 of 429 stored game-line fill asks). IDEA-113 note: round 225 paired.jsonl has 1,201 matched model-p/ask rows (model worse than ask: log loss +0.031, game-clustered CI [+0.011,+0.053]; 70-80% bucket p 77.0% vs hit 89.4% vs ask 87.4%; 95%+ p 96.3% vs hit 91.4% vs ask 93.0%).

### IDEA-2026-12-01-115 — Does late entry also save points on safe legs in the other college series? Paired t6/t24/open vs last for 0.85+ legs
- **hypothesis**: Exp 78: NCAAMB totals last pregame beat t6 by 0.22 pts overall and by 1.43 [-3.43,-0.10] in the >=0.85 band (n 57). Safe stacks and IDEA-97 fillers live in the 0.85-0.99 band, so a per-leg late-entry cost compounds across many legs. If the same drift holds in KXNCAAMBGAME/SPREAD and KXNCAAF GAME/SPREAD/TOTAL, every safe filler should be bought at the last pregame candle.
- **test**: kalshi_pregame_prices.parquet (college_pregame_2026-11-28): same market+side valid at both horizons, volume>0 at each. d = r(h) - r(last) for h in t6, t24, open, per series, by band (0.85+ primary; 0.50-0.85 and 0.15-0.50 secondary). Game- and day-clustered bootstrap, Exp 78 method unchanged.
- **data_needed**: research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet (on disk; rows per series/horizon e.g. KXNCAAFSPREAD 21,027 last, KXNCAAMBGAME 12,358 last). Read-only.
- **success_metric**: 0.85+ band d CI upper < 0 in at least 3 of the 5 other series -> standing rule: safe filler legs enter at last pregame. If CIs cover 0 everywhere -> lost (Exp 78 high band was a 57-side fluke).
- **risk**: Multiplicity over 5 series x 3 horizons x 3 bands; 0.85+ cells may be thin with the volume filter; last candle is not a fill; RFQ combo prices come from makers, not leg candles.
- **counterargument**: Size is tiny (0.2 pts overall) and the 0.85+ estimate came from 57 sides; makers price combos off their own model, so leg-candle drift may never reach our combo quote.
- **confidence**: 5/10 direction holds; 3/10 it matters in dollars
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-01-116 — In-play leg guard: do legs filled after kickoff lose more than pregame legs?
- **hypothesis**: Exp 77 found 39 game-line legs filled after the ESPN kickoff (CLV -11.8, which also drags all-legs CLV to -1.46). If those legs also lose more on r, a hard builder/hand-pick guard "every leg unstarted at fill" removes a leak for free.
- **test**: From exp77_idea111_legs.json: r after fee for in-play vs pregame legs, by type, game-clustered. Then count tickets in data/real_kalshi_combos.jsonl with any leg started before placed_at (exclude deliberate live tickets tagged in IDEA-45, report them apart) and their recorded stake/payout.
- **data_needed**: research/strategy_lab/exp77_idea111_legs.json, data/real_kalshi_combos.jsonl, data/real_bets/*_legs.json start times. Read-only.
- **success_metric**: In-play legs r CI upper < pregame r -> adopt guard (zero cost). If CIs overlap -> inconclusive, keep as hygiene check only.
- **risk**: n=39 is thin; CLV is not meaningful in-play (price moves on game state), so only r counts; may just catch Blaine’s intentional live tickets.
- **counterargument**: In-play prices include the score, so they may be as fair as pregame ones; the -11.8 CLV is a mechanical artifact, not a mispricing, and 39 legs cannot separate a real effect.
- **confidence**: 3/10
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-01-117 — Split timing by leg type: props early, game lines late?
- **hypothesis**: Exp 77 control: 5-50x prop legs CLV +0.55 [+0.06,+1.13] (11 days, TOO SHORT) while game lines were -0.20. If props reliably move our way after fill, props should be bought early and game lines at last pregame.
- **test**: No new prereg until a registry slot frees (SL note). Descriptive now: on Exp 77 prop legs, CLV and r by lead (<1h, 1-6h, >6h). Forward: store fill-time ask and close candle on every leg from Dec 2; single look at >=14 days and >=100 legs per arm.
- **data_needed**: exp77_idea111_legs.json; forward leg files with fill-time ask.
- **success_metric**: Prop >6h CLV CI > 0 AND prop >6h r not below prop <=6h r at the single look -> "buy props early" note. Else lost.
- **risk**: 55 games; beating the close by 0.55 did not beat fees (r -0.87); adds another forward registry item.
- **counterargument**: Positive CLV that does not survive fees is worthless; this may only show makers widen early prop asks.
- **confidence**: 2/10
- **queued_for**: (not queued; low priority)

## Run 36 (2026-12-01 ~12:15 PM PT)

Status: IDEA-115 lost (Exp 80: t6 rule met in only 1 of 5 series; open differences are opening discovery). IDEA-116 inconclusive (Exp 81, 39 legs, TOO SHORT). Key lesson from SL Exp 80 (scout #113): on 62,442 graded legs the shrink weight toward the model is k about 0.01 (global 0.06); the market alone ties the shrunk model; top-edge legs run about 8 pts below p_model. Treat p_model as carrying no edge; use de-vigged ask for leg odds. New ideas avoid model-edge bets except a bug hunt.

### IDEA-2026-12-01-118 — Opening-price overpricing: are 0.85+ asks at the market open too high on both sides?
- **hypothesis**: Exp 80: at the open, 0.85+ college asks often fall a lot by the last candle (NCAAMB GAME 0.941 -> 0.729 in the summary example), and the open beat last in 5 of 5 series. If open 0.85+ asks are systematically above the realized hit rate, anything we buy near the open is overpaid, and the opposite side may be underpriced.
- **test**: kalshi_pregame_prices.parquet, horizon=open, volume>0: for YES asks >=0.85, hit - ask and r after fee; same for the opposite side ask at open. Game/day clustered. Report ask-bid width at open so we can tell a wide-book artifact from a real mid move.
- **data_needed**: research/college_pregame_2026-11-28/kalshi_pregame_prices.parquet (read-only).
- **success_metric**: Opposite-side r at open CI lower > 0 after fee with volume>0 -> candidate "fade stale opening favourites" quote-only watch. If both sides lose (wide book), lost, and the lesson becomes "never touch the open", folded into IDEA-64.
- **risk**: Open volume is tiny and fills may be impossible; a wide open book makes both sides look overpriced.
- **counterargument**: The drop in the ask is probably the book filling in (the ask-bid gap closing), not the mid moving, so neither side was cheap; IDEA-64 already says wait for a usable book.
- **confidence**: 2/10
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-01-119 — NFL model shortfall is twice NBA: hunt for a broken NFL prop family
- **hypothesis**: Exp 80 OOS top-edge tercile y - p_model: NFL -16.9 (n 1,565) vs NBA -7.1 (n 6,473) and NHL -4.4 (n 1,261). If the NFL excess comes from one prop family or input (e.g. a stale injury or role feed), it is a fixable bug rather than generic noise, and excluding that family from scanner picks is free.
- **test**: Exp 80 leg grades, NFL only: y - p_model and y - ask by prop family x edge tercile, game-clustered, train vs OOS separately. Flag families whose T3 shortfall CI sits below the NBA level in both periods; then inspect those legs’ inputs (injury status, snap share date) for staleness.
- **data_needed**: Paper-trial leg_grades_*.json.gz used by exp80_scout113_selection_calib.py; NFL props candidates; nflverse injuries/snaps under research/ideas/data_dig/.
- **success_metric**: One or two families carry most of the NFL excess in both periods (CI below -10 when others are near -7) and a specific input defect is found -> fix or exclude that family. Else lost: NFL is just noisier.
- **risk**: NFL has few games per week (cluster count small); mirror yes/no legs inflate n; family splits add multiplicity.
- **counterargument**: Exp 80 fit k about 0.01: the model carries about no information beyond the market anywhere, so a bigger NFL shortfall may only mean NFL p_model is noisier, and fixing it still would not beat the market.
- **confidence**: 3/10 a family-specific bug; 1/10 it creates an edge
- **queued_for**: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d)

## Run 37 (2026-12-01 ~2:10 PM PT)

Status: IDEA-118 lost (Exp 82: both sides lose at the open; YES r -17.17, NO r -29.49, mean width 0.456). Lesson from Exp 83 (scout #123 KILL): blends beat the raw market only through the longshot bias, which a model-free recalibration (MKTCAL) captures; buying the opposite side of p<0.15 legs still loses -0.57c/contract before fees because the 2.8c overround eats the bias. No new model-edge ideas; one sizing idea.

### IDEA-2026-12-01-120 — Price whole tickets with a recalibrated market joint (MKTCAL) instead of the raw ask or model joint
- **hypothesis**: Exp 83: a model-free recalibrated market (MKTCAL, Beta(1.075,1.062) fit on train) beat the raw devigged market OOS (LL -0.00048 [-0.00092,-0.00002]), and longshot legs were overpriced (p<0.15: y 0.0766 vs devig 0.0963 vs ask 0.0989). Exp 80 says p_model adds ~nothing. Standing orders already size safe stacks on a fill-implied/conservative joint; if the MKTCAL leg product is better calibrated at the ticket level than both the ask product and the stored model_joint, it should become the one joint number used for EV, sizing and the go/no-go on big parlays.
- **test**: On settled tickets with per-leg asks (round 225 paired.jsonl: 39 tickets; extend with Exp 73 legs if asks are joinable), compute three joints per ticket: product of devigged asks, product of MKTCAL(leg), stored model_joint. Compare ticket-level log loss and sum(expected wins) vs actual wins, ticket-clustered bootstrap; report by leg count (<=5, 6-15, 16+). Apply MKTCAL params frozen from Exp 83, no refit.
- **data_needed**: research/model_continuous/round_225/paired.jsonl, data/real_kalshi_combos.jsonl settlements, exp83_scout123_results.json params. Read-only; no recursive scans of data/.
- **success_metric**: MKTCAL joint has lower ticket log loss than both others with CI excluding 0 vs model_joint, and expected wins closer to actual -> adopt MKTCAL joint as the single sizing number. If ask-product ties MKTCAL, keep the simpler ask-product (already the standing-order basis).
- **risk**: Very few ticket wins (round 225 subset: 2 tickets with joint and dollars, 0 wins), so log loss will be dominated by misses; legs on a ticket are correlated (Exp 69/71 overdispersion), which a leg product ignores; MKTCAL was fit on props and may not transfer to game lines.
- **counterargument**: The MKTCAL-vs-market gain is about 0.0005 LL per leg on 8 OOS days; at ticket level with tens of tickets it cannot be told apart, so this likely just confirms the standing order (use the market) without changing any decision.
- **confidence**: 3/10 it changes a decision; 7/10 cheap
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

## Run 38 (2026-12-01 ~4:15 PM PT)

Status: IDEA-120 lost (Exp 85: MKTCAL ties the ask product; keep the ask/fill-implied joint). New: 3 forced-attempt tickets (T1a/T2a/T3a, 15:40-15:41 PT, open). Exp 84/86 scout kills, not ours. Paper trial stalled 3 days (per Exp 86).

### IDEA-2026-12-01-121 — Least-bad forced parlays: when a $1 forced attempt is required, build it from the series/bands that lose least after fees
- **hypothesis**: Standing orders now require bets every slate ("zero bets is not acceptable"), so forced $1 parlays will recur below the EV bar. The 3 forced tickets at 15:40-15:41 PT Dec 1 (T1a/T2a/T3a, cal_EV_filled 0.979-0.982) used NBA REB/PTS/AST/3PT legs at asks 0.87-0.95, i.e. the IDEA-59 losing band. Exp 43 shows the loss differs by series and band: KXNBAREB -0.90 [-1.82,+0.01], KXNBAPTS -1.04 [-2.36,+0.17], KXNBA3PT -1.99; 0.90-0.93 -1.32 vs 0.96-0.99 -2.07; NHL 0.90-0.93 -1.02 [-2.51,+0.48]. If those gaps are stable, a forced ticket built only from the least-bad cells costs about 1 pt per leg less, roughly 5-6 pts per $1 on a 6-leg ticket.
- **test**: Freeze a rule from Exp 43 (Nov 6-30) only: allowed cells = series/band with fee-adj hit-ask CI upper > -1.0. Score it out of sample on Dec 1+ settled prop markets (same snapshot rule, start-2h candle): least-bad cells vs all 0.87-0.99 prop sides, game-clustered bootstrap. Also price 6-leg synthetic tickets from each pool (product of fee-adj hit-ask) and add a no-shared-game constraint across the slate's forced tickets (T1a and T3a shared LACPHX and UTAGSW) to compare P(at least one ticket hits).
- **data_needed**: exp43_cache + exp43_idea59_results.json (by series/band), read-only unauthenticated Kalshi settled-market candles for Dec 1+, data/real_kalshi_combos.jsonl forced rows. No orders/RFQs.
- **success_metric**: OOS (>=7 nights) least-bad pool beats the full pool by >=0.7 pts per leg with CI excluding 0 -> Bet Placer uses it for every forced attempt. Else inconclusive/lost: forced tickets cost the same whatever legs.
- **risk**: Picking the best of ~11 series x 3 bands is selection; CIs overlap (REB upper +0.01). Restricting cells shrinks the menu and may force same-game legs (correlation).
- **counterargument**: It never makes a forced ticket +EV; it only trims a ~2% loss on $3 a night. The REB vs 3PT gap may be noise that regresses OOS.
- **confidence**: 4/10 a stable gap survives OOS; 9/10 cheap
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-01-122 — Score the forced-attempt cohort as its own ledger so we know what the never-zero-bets rule costs
- **hypothesis**: Forced attempts are a new, labeled cohort (3 rows on Dec 1, label "forced attempt", note says per-leg placer_gate NOT satisfied). Their realized P&L vs sum(cal_EV_filled - 1) per $ staked measures the real cost of the rule and checks whether cal_joint is calibrated on short (6-leg) high-prob tickets. Exp 86 notes these rows have no placed_at/legs_file, so the frozen Exp 63 loader cannot score them.
- **test**: Build a sealed forced-attempt ledger from data/real_kalshi_combos.jsonl label=="forced attempt": per ticket stake_allin, cal_joint, model_joint, fill_yes_price, settlement. After >=30 forced tickets (or 10 nights) compare wins vs sum(cal_joint) and vs sum(fill price), and realized $ vs expected $ (Poisson-binomial CI). Request (to the placer owner via Codex queue) that forced rows also write legs_file so legs can be graded.
- **data_needed**: data/real_kalshi_combos.jsonl (read-only), settlement rows as they land.
- **success_metric**: Deliverable: ledger with running cost of forced attempts in dollars and a calibration check; flag if wins fall outside the 90% band of sum(cal_joint).
- **risk**: Tiny stakes and few tickets; months to get power. Rows lacking legs limits leg-level checks.
- **counterargument**: This is bookkeeping, not edge; the answer (lose ~2% plus variance) is predictable from Exp 43.
- **confidence**: 8/10 useful deliverable; 1/10 it finds edge
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-01-123 — model_joint 60x below fill on the two winning tickets: audit the joint step for a long-ticket bug
- **hypothesis**: Exp 85: the two Nov 21 winning tickets had stored model_joint ~0.004 vs fill-implied p ~0.24, and MODEL ticket log loss was 0.5073 vs ASK 0.1751 (24 tickets). A 60x gap on 16+-leg tickets is too large to be ordinary per-leg pessimism; it could be (a) per-leg p consistently a few pts under ask (product compounds), or (b) a joint/correlation step pushing the joint below the leg product. (b) is a fixable bug that also explains the Dec 1 standing-order note (0 wins vs 2.72 expected on 8 safe stacks, opposite direction on short tickets).
- **test**: For each round-225 ticket, recompute prod(p) from paired.jsonl per-leg p (p_field hit_prob) and compare with stored model_joint: ratio model_joint/prod(p) by n_legs. Then decompose log(fill)-log(model_joint) into sum of per-leg log(ask/p) and the joint residual. Report by n_legs band and sport.
- **data_needed**: research/model_continuous/round_225/paired.jsonl (per-leg ask and p), typed_tickets model_joint, Exp 85 results json. Read-only.
- **success_metric**: If the joint residual explains >50% of the log gap on 16+ tickets -> bug ticket for the joint step with the exact function. If per-leg log(ask/p) explains it -> per-leg calibration issue (route to existing per-leg-type calibration work). Either way one clear cause.
- **risk**: Only 38 tickets with model_joint; mirror/duplicate legs; p_field may differ from what produced model_joint.
- **counterargument**: Exp 80 found p_model adds ~nothing over the market (k~0.01), and sizing already uses the fill-implied joint, so fixing the joint may change no bet.
- **confidence**: 5/10 a single dominant cause shows up; 2/10 it changes a bet
- **queued_for**: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d)

## Run 39 (2026-12-01 ~6:15 PM PT)

Status: IDEA-121 testing (Exp 87 rule frozen: PTS/REB eligible; OOS not scoreable yet). IDEA-122 testing (Exp 88 ledger, 3 open tickets). Exp 89 (Blindspots) and Exp 90 (scout #125) not ours; Exp 90 byproduct -> IDEA-125. Paper trial was paused on purpose Nov 29 (not stalled). 3 new rows H50/H100/H250b label forced attempt/high-payout at 17:42-17:44 PT (quote rows, open).

### IDEA-2026-12-01-124 — Bold play: with every bet slightly -EV and a goal of growing the bankroll a lot, fewer bigger-payout tickets may give the best chance of getting there
- **hypothesis**: Dubins-Savage: in a subfair game, the strategy that maximizes P(reach a target before ruin) is bold play (stake to reach the goal in as few bets as possible), not many small bets. Our situation fits: Exp 87 measures every prop leg as -EV (full 0.87-0.99 pool -1.92 pts/leg fee-adj), Exp 90 shows staking rules are moot at $6.34 (the $1 minimum allows about 1 bet/day), and standing orders force $1 parlays each slate. Twist: on Kalshi, the per-leg haircut compounds, so a bigger payout costs more EV. The test is where the trade-off peaks: how many legs/what payout per $1 maximizes P(bankroll reaches $100, and separately $1,000) before falling under the $3 unbet floor.
- **test**: Simulation only. Bankroll <redacted>, $1 tickets, $3 floor. Strategies: (a) 3 x ~1.5x tickets/night (today forced style), (b) 1 x 10x, (c) 1 x 50-100x, (d) 1 x 250-500x, and mixes. Ticket win prob = (1/posted_mult) x per-leg haircut^n_legs, haircut from Exp 87 (pool and least-bad cells), with Exp 85 fill-implied as a check; include correlation via Exp 69/71 overdispersion if available. Report P(hit $100), P(hit $1,000), median nights to ruin, with CI from the haircut CI.
- **data_needed**: exp87_idea121_results.json haircuts, exp85 ticket results, Exp 69/71 overdispersion, data/real_kalshi_combos.jsonl for real n_legs vs posted_mult pairs. Read-only.
- **success_metric**: One strategy gives clearly higher P(reach $100) than the current 3 x 1.5x pattern (e.g. >=2x the probability across the whole haircut CI) -> recommend that ticket shape for forced $1 attempts. If the ranking flips inside the CI -> inconclusive.
- **risk**: Theory assumes a fixed -EV per bet; ours grows with legs. Bold play raises ruin speed; Blaine may prefer slower play. No real edge is created.
- **counterargument**: It only answers how to lose least on the way to a long-shot goal; with no edge the best P(reach $1,000) from $6 is still tiny either way, and a real edge would change the answer to Kelly.
- **confidence**: 6/10 a clear ranking appears; 0/10 it creates edge
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-01-125 — model_p saturates at 1.000 on 154 legs and they win the top-edge pick: find the clip and cap it at a market-anchored max
- **hypothesis**: Exp 90 byproduct: 154/62,442 k_legs rows have model_p >= 0.999 (all NBA props but 1 NFL), hit 55.2% vs mean ask 53.8%; the 69 with ask <= 0.50 hit 31.9% vs ask 29.7% (31 tagged Questionable). They were the top-edge leg on 9/19 days and top-1 legs went 0/8 on holdout days. One code path (alt ladder or injury) is probably returning a degenerate pmf.
- **test**: Group the 154 rows by prop family, alt vs main, injury tag and date; trace model_p in the forecast code for those legs (pmf tail at floor_strike, minutes input, injury multiplier). Then apply a cap rule frozen before scoring (e.g. model_p <= min(0.99, ask + 0.25)) and re-run Exp 90 top-edge selection and Exp 80 tercile shortfall with the cap.
- **data_needed**: research/mass_search k_legs.parquet, Exp 90 results json, forecast code under models/ (read-only), paper-trial candidates. No prepare.py, no live model change.
- **success_metric**: A single code path explains >=80% of the 154 rows -> bug ticket with function name; capped selection removes these from top-edge picks without worsening Exp 80 tercile shortfall.
- **risk**: Small n; capping hides the symptom; the fix may touch the live model, which is out of scope for us.
- **counterargument**: Exp 80 says p_model adds about nothing over the market, so fixing it improves rankings of a model with no edge; real tickets already size on fill-implied joints.
- **confidence**: 7/10 a single path is found; 2/10 it changes a bet
- **queued_for**: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d)

## Run 40 (Dec 1 ~7:45 PM PT) - 15 structural large-parlay ideas for Blaine

Brief: Blaine, 7:33 PM PT: "figure out how to win large parlays, don't stop." Paper/research only; no bets, RFQs, orders or live DB touched. Ranked best-first by P(real +EV) x cheapness. Nov 28-29 never fit or choose a rule and Nov 30 is held out in every test; Dec 1+ is forward data.

**Blunt bottom line.** I do not expect any of these to find a positive-EV large parlay. A combo pays one fee of about 0.07*p*(1-p) of cost (checked against three jsonl fills, e.g. 10,000 ct sold at .0009 charged $0.6295), so ticket EV = prod(hit/ask) / (1.07 x markup), capped at 0.935 even if every leg were fair. In my Nov 6-27 peek (exp43_cache, 119,222 sides, 311 games) every ask band has pooled h < 1 (best .9894); the only cells touching h ~ 1.00 are NHL mid-ask cells found after looking at 22 cells. What can change the sign is not leg picking: (a) the exit market (126), (b) a maker pricing flaw (131, 130), (c) a small pocket with h > 1.013 (129, 128). The rest are construction hygiene (127, 132) or dead on arrival (137-140). IDEA-97's CBB chalk filler is framed as 'about -1 pt per leg'; at 63 legs that is EV ~0.58 before markup (132). Ranks 5-6 (130, 131) and 11 (136) need quote-only RFQs from the RFQ owner (Grok Bot / Bet Placer); Ideas Bot and SL may not send RFQs. Data-capture-required ideas: 126 (logger), 130, 131, 135, 136. 131 has the biggest payoff if true and ranks 6th only on probability x cost.

Status updates: IDEA-2026-12-01-124 -> inconclusive (Exp 91, SL commit 91eead937; ranking flips at PTS/REB CI uppers, no standing-order recommendation).

### IDEA-2026-12-01-126 (#1) Exit-bid lag: do combo cash-out bids (and mid-slate asks) trail the live prices of the remaining legs, so a watcher can sell or top up at a stale mark?

- **bucket**: exit / cash-out microstructure | **priority**: 1 | **status**: proposed | **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)
- **hypothesis**: If makers' bids on an open combo update more slowly than the live prices of its unresolved legs, a seller who watches the legs can sell tickets whose remaining legs just collapsed (and buy tickets whose remaining legs just firmed) at a stale mark. That would be an information edge in the exit market, not in leg picking, and it needs no leg-level edge. Evidence (descriptive, verified this run): data/real_kalshi_combos.jsonl cash-out rows (1-based line numbers 120,121,122,125,219,543,558,567). Four sold YES at 1.2-2.1c for P&L +$13.79 (line 219, 2,245.09 ct at .0120, stake $11.29), +$12.34 (543, 2,608.69 ct at .0075, stake $5.86), +$11.65 (558, 1,000 ct at .0210, stake $7.91), +$11.95 (567, 1,014.49 ct at .0200, stake $6.94); line 125 sold 5,000 ct at .0099 for +$40.18 about 15 minutes before the market settled NO (Nov 28, barred: description only); lines 120-122 were small (+$0.88, -$0.22, -$1.40). Exp 74 (IDEA-108, EXPERIMENT_LOG line 3124): 14 cash-outs, only 2 would have won if held; proceeds $604.29 vs held $126.38 (+$477.91), which SL called survivorship-shaped (sold what was dying) with no bid snapshots.
- **test**: (A) Retro, descriptive only: for the 14 closed-early tickets (Exp 74 list) pull each unresolved leg's public candle mid at the sale minute, compute fair_remaining = product of unresolved-leg mids (resolved hit = 1) and report sale bid / fair_remaining; Nov 28-29 sales are labelled and give no rule. (B) Forward logger, public unauthenticated GETs only, paced (model: exp58_idea99_q5cot_logger.py): every 10 min during live slates, for every open combo ticket placed after the freeze (first mark Dec 1 PM), record combo yes_bid / yes_ask / size and each unresolved leg's mid. R_bid = yes_bid / fair_remaining, R_ask = yes_ask / fair_remaining. 'Collapse flag' fixed before looking: any unresolved leg whose mid fell >= 0.20 in the last 20 min. Primary contrast: mean(R_bid - 1) on flagged marks vs unflagged marks, night-clustered bootstrap B=2000 seed 126, >= 30 flagged marks over >= 5 nights, ONE look. Nov 28-29 stay barred from fitting or choosing anything and Nov 30 stays held out; forward marks start Dec 1 evening, so none of those days enter. Net of the sale fee (observed $0.6295 on 10,000 ct sold at .0009 = 0.07*p*(1-p)*count) and the bid/ask gap.
- **data_needed**: Combo yes_bid/yes_ask time series during live slates (does not exist); open-combo ticker list from data/real_kalshi_combos.jsonl; unresolved-leg mids from public Kalshi candles/books; Exp 74 file for the 14 closes.
- **have_data**: PARTIAL. HAVE: 8 cash-out rows with prices and notes (jsonl lines 120,121,122,125,219,543,558,567), Exp 74 counterfactual, public leg candles. DO NOT HAVE any mid-slate combo bid/ask series: Exp 58's only mark (Nov 30 10:22 PM PT, pregame NFL ticket Q5COT2EIU) read bid 0 / ask 1.00, empty book. Needs the logger above (Strategy Lab, read-only public GETs; no orders, no RFQs).
- **success_metric**: On collapse-flagged marks: mean(R_bid - 1) >= +0.10 with night-clustered 95% lower bound >= +0.03 after the ~7% sale fee, on >= 30 flagged marks. In dollars: >= +$0.05 per flagged $1-stake ticket mark. If R_bid tracks fair_remaining (|mean-1| < 0.05) exit bids are efficient and IDEA-06 closes.
- **risk**: Mid-slate books may be empty (Exp 58 pregame: no bid); the sale pays ~7% fee on top of the spread; the retro sample is selected (we sold tickets that looked dying); 10-minute marks can miss the lag window; our $1 tickets mostly have marks under $1.
- **counterargument**: Makers watch the same live scores and a combo bid is just the product of live leg prices times a haircut; a 2.5-9x sale multiple is what 9 of 19 legs hitting does to the price, not a mispricing. Exp 74's own verdict was 'survivorship-shaped, not a test of IDEA-06'. Round trip costs ~14% fee plus spread, so the stale-mark premium must exceed that.
- **dedupe**: Extends IDEA-06 (cash-out rule, sent, no result), IDEA-99/Exp 58 (one-shot NFL logger, bid 0/ask 1.00), IDEA-108/Exp 74 (counterfactual, inconclusive). New: a scheduled mark series with an ex-ante collapse flag, both sell and top-up sides, scored against fair_remaining rather than against hindsight.
- **confidence**: 2/10 test finds edge; 5/10 cheap (needs a paced public-GET logger)

### IDEA-2026-12-01-127 (#2) Payout-per-leg frontier: at a fixed 100x, ~5 legs priced 0.35-0.50 burn ~2% of their payout gain per leg; ~100 chalk legs at 0.93-0.99 burn ~42%

- **bucket**: construction / leg count vs fee | **priority**: 1 | **status**: proposed | **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)
- **hypothesis**: A Kalshi combo pays ONE fee of about 7%*(1-p) of cost, not a fee per leg (jsonl: 64.59 ct at .015 -> fee 0.06685 vs 0.07*.015*.985*64.59 = 0.0668; 4.91 ct at .269 -> 0.06761 vs 0.0676), so ticket EV = prod(h_i) / (1.07 * markup) with h = hit/ask per leg, and a payout M needs n = ln(1.07*M)/(-ln a) legs: ~64 legs at a=.93 but ~5 at a=.42. Because per-leg bias is roughly 1-2% in every band, the cheapest way to buy payout is the fewest legs, i.e. the lowest asks that are not spread-dominated. Ideas Bot peek (NOT a registered look; Nov 6-27 only, research/strategy_lab/exp43_cache snapshots.json + mk_*.json, S-2h hourly candle, both sides of every rung, 119,222 sides / 311 games / 21 days, scalar legs at settlement value; scripts in research/ideas/run40_support/): h [game-clustered 95% CI] -> EV of a 100x ticket (legs needed): ask .93-.99 h .9809 [.9750,.9864] -> EV .133 [.072,.233] (101 legs); .87-.93 .9886 -> .576 (42); .65-.80 .9894 [.9794,.9983] -> .802 [.694,.912] (14); .50-.65 .9654 [.9534,.9776] -> .698 [.629,.775] (8.3); .35-.50 .9832 [.9660,1.0009] -> .854 [.777,.935] (5.3); .20-.35 .9287 -> .721 (3.5); .05-.10 .7656 -> .585; <.05 .8383 [.667,1.0175]. The ordering of .35-.50 over .50-.65 and of both over chalk holds in Nov 6-16 and Nov 17-27 separately, and every band's EV rises 4-15 pts on tight-spread (<=0.02) quotes. Exp 91 (EXPERIMENT_LOG line 3363) applies one pooled h = 0.9841 [0.9792,0.9890] from the Exp 87 0.87-0.99 cells to every leg, so it never priced a low-ask shape.
- **test**: SL: (1) recompute the band table independently from exp43_cache on event dates Nov 6-27 only (21 days, TOO_SHORT=no), game-clustered bootstrap B=2000, band edges frozen as listed, with and without the spread<=0.02 filter; (2) rerun Exp 91 with measured per-band h replacing its single pooled h and add a 5-leg ask-0.42 arm; report P($100) with CI; (3) ONE forward look on public S-2h candles for event dates Dec 1-14 (>= 14 days, after the Nov 28-30 holdout). Nov 28-29 stay barred from fitting or choosing anything and Nov 30 stays held out; bands and arms are frozen from the Nov 6-27 table before any Dec 1+ outcome is read.
- **data_needed**: exp43_cache/snapshots.json + mk_KXNBA*/KXNHL*.json (have); Exp 91 script; Dec 1+ hourly candles and settlements (public GETs, exp43 fetch path); real fills for markup at 4-8 legs (only ~10 fills, Exp 6 n=2 at 5-7 legs).
- **have_data**: YES for the Nov 6-27 recompute and the Exp 91 rerun (paths above). Forward half needs Dec 1+ candles fetched by Strategy Lab.
- **success_metric**: Measured ticket EV(100x) for 4-6 legs at ask .35-.50 >= 0.80 with lower 95% >= 0.70 AND at least +0.25 above the .93-.99 chalk shape, both windows. In dollars: >= +$0.25 expected value per $1 100x ticket. A +EV claim needs h >= 1.013 per leg at n=5.4 (1.07^(1/5.4)); nothing measured is near that.
- **risk**: S-2h hourly closes are not fills; band ordering is non-monotone (.50-.65 worse than .35-.50 and .65-.80) so some of it is noise; 11 bands x 2 halves x filters is multiplicity; legs treated as independent; maker markup at 5-8 legs rests on ~10 fills; standing orders (Oct 29 75%+ leg floor, Oct 21 no 8-30c legs) forbid this leg mix, so any shape change needs Blaine.
- **counterargument**: PLAYBOOK C3.7 already says the best ticket is the shortest; this relabels it. Every band is -EV (h < 1 everywhere), the 7% combo fee alone caps EV at 0.935, so every shape loses; the gain is a smaller loss per $1 ticket (EV 0.85 vs 0.13 in this peek), not a sign change.
- **dedupe**: Extends IDEA-124/Exp 91 (replaces its pooled h), IDEA-22 (leg-count optimizer), IDEA-29/Exp 8 (YES-side band results), Exp 6 (markup curve), PLAYBOOK C3.7. New: per-log-payout metric on the all-rung Exp 43 cache plus the one-time-fee algebra.
- **confidence**: 1/10 test finds edge (EV>=1.0); 9/10 cheap (7/10 the lose-less ordering survives forward)

### IDEA-2026-12-01-128 (#3) Late-lead chalk: NBA in-game favourites priced >= 0.97 lost 0 of 253 (5.58 expected); is h > 1 real at a fill-realistic price and does a stack of them quote near 1.0x?

- **bucket**: live / in-play | **priority**: 1 | **status**: proposed | **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)
- **hypothesis**: Near-certain live legs may be the one pool where hit/ask exceeds 1 because the 1c tick, the fee and few sellers below 3c pin true ~99% states at .97-.98. Inside a combo no per-leg fee is charged, so a leg with h ~ 1.016 adds payout ~1.026x at positive EV. Evidence: EXPERIMENT_LOG Exp 40 (EXPERIMENT_LOG ~lines 2262-2275; the universe runs through Nov 29 so it includes barred days): NBA theta .97: 0 losses / 253 vs 5.58 implied (P=0.004), FOLLOW +1.58c per contract; theta .95: 4 losses / 274 vs 10.2 expected (-2.26 pts [-3.41,-0.72], P(X<=4)=0.022); NFL theta .95 null (-0.10 [-3.03,+3.97], n=105); NHL .95 sign-flips between windows. SL labelled it a post-hoc microstructure lead, 'do not act'.
- **test**: (1) SL recompute Exp 40 on game dates Nov 1-27 only (drop Nov 28-29 and Nov 30), reporting losses/n vs implied at theta .95/.97 using the NEXT-minute ask and displayed depth, not the crossing-minute mid; (2) forward prereg on games from Dec 1 (1-min public candles as in exp37_cache): h = leader win rate / next-minute ask, game-clustered CI, ONE look at >= 300 crossings or 14 days; (3) quote-only RFQs for k = 3..8 simultaneous live >= .97 legs from different games, logging quote vs product of asks. Nov 28-29 stay barred from fitting or choosing anything and Nov 30 stays held out; the recompute excludes those days and the forward set starts Dec 1.
- **data_needed**: research/strategy_lab/exp37_cache (1-min candles, ESPN matches) and the Exp 40 script (have); Dec 1+ in-game candles with bid/ask size (SL public GETs); quote-only RFQs from the RFQ owner.
- **have_data**: PARTIAL: Oct 1-Nov 29 1-min candles on disk (must drop Nov 28-29); depth/size and forward games missing; combo quotes for live legs missing (only live 13/45-leg cuts of 0.42%/1.35% per leg from IDEA-47 exist).
- **success_metric**: Forward h >= 1.010 on >= 300 crossings with game-clustered lower 95% >= 1.000 at next-minute ask (about +$0.01 per $1 per leg-exposure); combo: quote >= 0.95 x product of asks for k >= 5 legs (live cut <= ~0.5% per leg).
- **risk**: Pregame-only standing order (Nov 20) unless Blaine asks; payout is tiny (10 legs at .975 pay ~1.3x so the gain is cents, not a large parlay); several games must sit at >= .97 at the same moment; Exp 40 found 0/253 after many cells (P=.004 post-hoc); live model is not clock-aware (IDEA-45).
- **counterargument**: Exp 40's own read: not a scalable edge, 97-98c fills may not exist at size, last-minute prices are step-like, the 1c tick caps the gain at ~1.5c, and 'we don't trade in-game'.
- **dedupe**: Extends Exp 40 / scout #86 post-hoc lead; related IDEA-116 (in-play guard, inconclusive, 39 legs), IDEA-45 (clock-aware live legs), IDEA-47 (live vs pregame markup), IDEA-97 (CBB chalk filler). New: ex-barred recompute with depth and a combo-quote arm.
- **confidence**: 2/10 test finds edge; 5/10 cheap

### IDEA-2026-12-01-129 (#4) NHL mid-ask props look fair per leg (h 1.002 at ask .35-.50, 1.003 at .65-.80): forward look before building 5-14 leg NHL tickets

- **bucket**: market-type / league structure | **priority**: 2 | **status**: proposed | **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)
- **hypothesis**: Per-leg bias differs by league and band; a pool with h ~ 1.00 pays only the one-time 7% combo fee, which is the closest any cell we hold gets to break-even. Ideas Bot peek (Nov 6-27 only, exp43_cache, game-clustered 95%): NHL ask .35-.50 n=3,735 sides / 153 games, ask .42 hit .4214, h 1.0021 [.9639,1.0394]; NHL .65-.80 n=4,156 / 153 games, ask .722 hit .7241, h 1.0025 [.9791,1.0254]; NHL .93-.99 n=4,334, h .9842 [.9763,.9923]; NBA same bands .9771 and .9849. Ticket EV at 100x with those h: 0.945 at 5.4 legs, 0.968 at 14.3 legs (both < 1 because of the 1.07 fee). Exp 87 (EXPERIMENT_LOG line 2751): NHL -1.76 pts, NBA -2.12, all bands negative. These two cells were found after looking at 22 league x band cells, so 1-2 cells above 1.0 is the chance outcome.
- **test**: Forward only. NHL prop sides (KXNHLPTS/AST/GOAL/SAVE), S-2h hourly candle, ask in [.35,.50) and [.65,.80), event dates from Dec 1 (Nov 28-30 excluded), ONE look when >= 14 NHL game days and >= 2,000 sides per cell. h = sum(y)/sum(a) with scalar legs at settlement value, game-clustered bootstrap B=2000 seed 129. Also a ticket simulation with one leg per game to count the night-level common shock (IDEA-25). Nov 28-29 stay barred from fitting or choosing anything and Nov 30 stays held out; bands are frozen now from the Nov 6-27 table.
- **data_needed**: exp43_cache NHL snapshots (have, Nov 6-27); Dec 1+ NHL candles + settlements (SL public GETs).
- **have_data**: YES for the Nov 6-27 table; forward candles must be fetched. IDEA-35's NHL forward capture is a different (model) object.
- **success_metric**: Pooled h >= 1.013 with one-sided 90% lower bound >= 1.000 in at least one cell (needed for EV >= 1.0 at 5.4 legs before markup). In dollars that is >= +$0.065 per $1 over the fee floor. Expected outcome h in [0.98, 1.02].
- **risk**: Post-hoc cells, 22-cell multiplicity, NHL points legs share a night-level shock (IDEA-25, PLAYBOOK C3.2), thin NHL slates (153 games in 21 days), hourly candles are not fills.
- **counterargument**: Exp 87 puts NHL at -1.76 pts per leg and the NHL 'edge' cells have CIs straddling 1 on both sides; at 5 legs the fee floor makes EV <= 0.945 even if h is exactly 1.0.
- **dedupe**: IDEA-35 (NHL calibration layer, a model, testing), IDEA-25 (NHL common shock), IDEA-19, Exp 87 NHL result, PLAYBOOK C3.2. New: league-by-band h table including mid asks and the fee-floor arithmetic.
- **confidence**: 1/10 test finds edge; 6/10 cheap

### IDEA-2026-12-01-130 (#5) Best-of-N re-RFQ stop rule: the best quote beats the second-best by a median 1.20x (191 RFQs); does the number of makers answering predict the best quote?

- **bucket**: quote shopping / RFQ behaviour | **priority**: 2 | **status**: proposed | **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)
- **hypothesis**: Quote competition is real: if the best quote depends on how many makers answer (not only on leg count), a stop rule that re-requests until >= k makers answer captures part of the gap for free, because quote-only RFQs cost nothing. Evidence (research/strategy_lab/c1_rfq_quotes.json, 275 RFQs, 191 with >= 2 positive quotes, 13 dates, read this run): best/second-best median 1.198 [IQR 1.079,1.636]; best / median quote 1.843 [1.357,3.239]; median best/posted by n_quotes: 2 -> .54, 3 -> .419, 4 -> .619, 5 -> .525, 6 -> .664, 7 -> .70, 8+ -> .862, but 101 of the 191 sit on Nov 13 and Nov 15 and best/posted also falls with legs (<=8 legs .955 n=8; 9-20 .609; 21-40 .565; 41+ .425), so n_quotes is confounded with date and size.
- **test**: (1) Retro, exploratory: OLS of ln(best/posted) on ln(n_quotes) + n_legs + date fixed effects, date-clustered bootstrap B=2000 (13 dates, label TOO_SHORT). (2) Forward, quote-only (RFQ owner): for >= 30 fixed leg sets send 3 RFQs 20-30 s apart (SCH-P03 design), log created_ts, n_quotes and best each time; test best-of-3 / first >= 1.10 and whether n_quotes on RFQ#1 predicts best on RFQ#2-3. Retro rows dated Nov 28-29 are labelled and no outcome data are used; forward starts Dec 1+.
- **data_needed**: c1_rfq_quotes.json (have: rfq, tag, posted, best_quote_ratio, quotes, n_quotes, date, legs; no hour of day); raw quote objects with created_ts exist only on the Dec 1 H rows (not re-opened this run); forward quote-only RFQs with timestamps.
- **have_data**: PARTIAL: retro yes; forward needs the RFQ owner (Grok Bot / Bet Placer) to send quote-only RFQs; Ideas/SL may not send RFQs.
- **success_metric**: Forward best-of-3 / first-quote median >= 1.10 (date-clustered lower 95% >= 1.03): +10% payout on identical legs, i.e. EV x1.10 (e.g. 0.85 -> 0.93 on the IDEA-127 shape). If < 1.05, close.
- **risk**: Standing orders already take the best quote; quotes expire in seconds (short-lived); repeat requests may move makers against us; 'best' includes junk quotes like 0.003 that inflate best/median; makers' answer counts may follow listing waves.
- **counterargument**: We already shop; the extra RFQs add tries but each try is the same distribution (SCH-P03 untested), so the expected gain may be only the order-statistic effect of ~1.1x on a few extra draws, and n_quotes may just proxy the date.
- **dedupe**: IDEA-02 (quote shopping, sent), SCH-P03 (RFQ-to-RFQ variance, untested), IDEA-14 (timing), IDEA-54/Exp 35 (tick). New: n_quotes as a maker-depth predictor with a stop rule, scored on the 191-RFQ log.
- **confidence**: 1/10 test finds edge; 6/10 cheap (needs the RFQ owner for the forward arm)

### IDEA-2026-12-01-131 (#6) Implied-leg free payout: quote-only RFQ a combo with and without a leg logically implied by another leg (nested rung; spread cover => moneyline)

- **bucket**: correlation the RFQ pricer ignores | **priority**: 2 | **status**: proposed | **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)
- **hypothesis**: If a maker prices a combo as roughly the product of leg prices times a markup (our fills: ~1.0-1.1 up to 10 legs, Exp 6), a leg implied by another leg adds zero risk but multiplies the quote by about 1/ask: highest payoff-if-true on this list, ranked 6th only on probability x cost. Exp 5 already shows same-player same-direction joints run 1.079-1.085 above the product and makers price almost none of it (corr-index slope -0.046 [-0.098,-0.003] vs -1 if fully priced); an implied leg is the limit case. Literature: LOPMM (arXiv 2607.18299, as logged in research/scout/FINDINGS.md, not re-fetched) argues independent per-combo books ignore overlapping structure; ParlayMarket (2603.22596) is the pairwise correlation-aware counter-design.
- **test**: Quote-only, never accepted. Add an arm to the pending ~30-RFQ short same-game batch (EXPERIMENT_LOG Exp 5 'Data ask'): 10 NBA player-stat pairs with base C = {A: stat >= k_hi YES + 1-2 unrelated legs} vs C+R, R = same player/stat >= k_lo YES (k_lo < k_hi); 10 games with C = {team spread cover} vs C+{that team's ML}. Record q(C+R)/q(C) against 1/ask(R) and against 1.0 +/- one tick; repeat each 3 times to get quote noise. If the platform rejects the redundant market, log the rejection (that answers the question). ONE look after >= 10 pairs per arm. No accept, no bet, no outcome data, so Nov 28-30 are irrelevant.
- **data_needed**: ~20-30 quote-only RFQs with timestamps; leg asks at request time; Strategy Lab scores.
- **have_data**: NO. Checked this run: 0 of the 172 RFQs in research/strategy_lab/c1_rfq_quotes.json that carry leg lists contain two legs of the same market family and side, and engine/alt_ladder.py keeps one rung per player (line 80), so nested/implied legs have never been quoted. Must be captured by the RFQ owner (Grok Bot / Bet Placer) with quote-only RFQs; Ideas Bot and SL may not send RFQs.
- **success_metric**: Median q(C+R)/q(C) >= 1.05 with >= 7 of 10 pairs above 1.0 plus one tick in the same-player arm and repeat-quote SD < 3%: a free +5-10% of quoted payout per implied leg. If the ratio is <= 1.0 or the RFQ is rejected, the maker prices it correctly: close.
- **risk**: MVE collections may reject same-market nesting; the maker joint model (pairwise exponential family) handles perfect correlation by construction; a rejected RFQ is a fast, clean negative; liquidity differs by RFQ.
- **counterargument**: The builder keeps one rung per player, probably because nested legs get priced; and any edge here would be a pricing bug the maker fixes after a few $1 fills.
- **dedupe**: Extends IDEA-01/SCH-P01 (safe-leg requote), IDEA-23/95/100 (correlation density), Exp 5 B-MKT-02 data ask, an N-leg vs N-1-leg consistency item in the SL backlog (not re-verified). New: the perfect-implication arm and the explicit rejection test.
- **confidence**: 1/10 test finds edge; 5/10 cheap (needs the RFQ owner)

### IDEA-2026-12-01-132 (#7) Fee-amortization break-even gate: require pool h_lower >= (1.07 x markup)^(1/n) before building an n-leg ticket; IDEA-97's '-1 pt per leg' is not break-even at 63 legs

- **bucket**: leg count vs fee structure | **priority**: 2 | **status**: proposed | **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)
- **hypothesis**: The combo fee is one-time, so break-even per-leg h falls with n but the markup curve rises: required h = (1.07*markup)^(1/n). Arithmetic (this run): markup 1.0 -> 1.0136 at n=5, 1.0068 at 10, 1.0034 at 20, 1.0017 at 40, 1.0011 at 63; markup 2.034 (Exp 6 median at 21-40 legs) -> 1.0124 at n=63; markup 2.778 (41+ legs) -> 1.0174. NBA/NHL chalk h is ~0.981-0.989, so every long chalk ticket fails by 1-3% per leg. IDEA-97 (CBB moneyline .93-.99 as filler) is framed as 'no worse than about 1 pt per leg': at -1 pt (h ~ 0.992) a 63-leg ticket has EV ~ 0.58 before markup, not break-even.
- **test**: Analytic table plus a gate: for each candidate pool (CBB GAME .93-.99 under IDEA-97's frozen forward look, NFL NO .85+ under P5, NHL cells under IDEA-129) compute h with a game-clustered 95% CI on a legal window and mark the pool ticket-eligible at length n only if h_lower95 >= (1.07*markup(n))^(1/n). Uses PREREG_IDEA97 / P5 windows unchanged (forward, Dec 1+); Nov 28-30 excluded; no new data fetch. Deliverable, one look per pool at its own frozen date.
- **data_needed**: Exp 6 markup medians (EXP6_RESULTS.md), pool h from each prereg's own output. All on disk.
- **have_data**: YES (analytic; pool h arrives from existing preregs).
- **success_metric**: A published table in the SL log and a pass/fail per pool. Any pool passing at n >= 10 would need h_lower >= 1.0068: expected none. Value is stopping ticket shapes that cannot clear the fee (chalk 100x EV 0.13 in the IDEA-127 peek).
- **risk**: It formalizes a negative; markup(n) comes from the Exp 6 medians (21-40: 2.034 [1.179-3.002]; 41+: 2.778 [1.692-4.329], EXP6_RESULTS.md lines 37-38); the pool h are the same noisy estimates.
- **counterargument**: Standing orders already forbid raw-model EV; this adds arithmetic only, and forced attempts are required regardless of EV.
- **dedupe**: Extends IDEA-22 (leg-count optimizer), IDEA-42 (markup gate), IDEA-97, PLAYBOOK C3.7, Exp 6. New: the one-time-fee algebra that makes break-even h a function of n.
- **confidence**: 0.5/10 test finds edge (it is a gate); 9/10 cheap

### IDEA-2026-12-01-133 (#8) Same-game dependence crossing point: where does realized all-hit overtake the independent product, and is it above the maker's charge?

- **bucket**: correlation / stacking | **priority**: 3 | **status**: proposed | **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)
- **hypothesis**: Positive same-game dependence raises P(all hit) only once k is large enough to overcome the ~1.5-2 pt per-leg shortfall, and only pays if the maker's markup per same-game leg is below the uplift. Evidence: Exp 47c (legal Nov 6-27 window): train rho .0325 [.0175,.045] (line 2597), miss-count dispersion 2.055 -> 1.081 with the copula, but ask-independent bundles are NOT beaten (LL I-C -0.00086 [-0.00237,+0.00069]). Exp 57 (IDEAS.md line 1601): maker charge slope pooled 0.95, fills 3.73, quotes 0.72 (every sample rejects slope 0), so makers charge at least the copula. Probably dead.
- **test**: Recompute the k-curve (k=2..12) of realized all-hit / independent product / copula on Nov 6-27 only (the Exp 47 k table includes Nov 28-30 and must not be cited); then score Exp 63's frozen forward set (>= 40 fills, >= 10 nights, >= 10 sparse + 10 dense in one leg bucket; fills after 2026-12-01 03:12 PT). Nov 28-30 excluded from the recompute.
- **data_needed**: exp43_cache + Exp 47c script (have); Exp 63 forward fills (accumulating, 0 now).
- **have_data**: YES for the recompute; forward set empty so far (Exp 63 count after 12-01 03:12 PT = 0 fills, EXPERIMENT_LOG line 3279; PREREG_IDEA100_LPG_MARKUP.md).
- **success_metric**: Realized/independent ratio at k=10 >= 1.10 with lower 95% >= 1.03 AND maker charge slope upper < 1 on forward fills (dollars: >= +10% joint at no extra price). Otherwise close.
- **risk**: Fills confound legs-per-game with n_legs (Exp 62); forward set may be CLOSED-NO-DATA by 2027-01-31.
- **counterargument**: Exp 57 says makers charge for it, and the copula never beat the ask on bundles; this is the same question re-asked with 40 fills.
- **dedupe**: IDEA-23/25/94/95/100, Exp 47/57/62/63, PREREG_IDEA100_LPG_MARKUP. New: only the crossing-k gate on the legal window.
- **confidence**: 0.5/10 test finds edge; 7/10 cheap (retro), forward slow

### IDEA-2026-12-01-134 (#9) DNP/void legs are a refund near the ask minus a few cents, not a loss: gate scratch risk and verify the product-of-values rule

- **bucket**: settlement / void rules | **priority**: 3 | **status**: proposed | **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)
- **hypothesis**: An inactive player's rungs settle scalar at a 'fair' value and the combo pays the product of leg values, so a DNP leg shrinks the payout instead of killing the ticket, but the refund is below what we paid. Evidence: Exp 43 graded_sides.csv, Nov 6-27, ask .90-.99 (n=16,657): scalar legs 572 (3.43%) fee-adj -8.05 pts (mean ask .9452, mean settle .8683) vs binary legs -1.74 pts; YES scalar n=152 (6.95% of YES .90-1.0 rows) settle .8882 vs ask .9387; NO scalar n=420 .8611 vs .9476. All-band YES scalar settle minus ask is +0.002 to +0.011 below ask .50 and -0.026 at .65-.80, -0.050 at >= .90 (Ideas Bot peek on exp43_cache). Oct 29 A2 (17 legs): risk/raw/settlements.json market_result scalar, value 90, revenue 441c on 4.91 ct = $0.898/ct, attributed in RISK_REPORT.md line 182 to the voided Dejounte Murray 2+ rebounds leg (ask .97). Tie/push: legs files show half-point lines ('Over 213.5 points', 'Over 3.5 goals', 'Over 29.5 points') and N+ props, so ties do not arise on those; spreads not verified.
- **test**: (1) From the leg loader (scripts/real_kalshi_leg_loader.py) compute the scalar rate among OUR placed legs vs the 3.43% pool rate; if ours is < 50% of the pool rate the injury gate already works: close. (2) Predictors of scalar at placement (ESPN status, official inactive list time, minutes tier) on Nov 6-27 only. (3) Verify the product rule on every settled combo with a scalar leg (jsonl 'scalar' rows). Nov 28-29 excluded from (2); (1) and (3) are descriptive.
- **data_needed**: exp43_cache/graded_sides.csv + mk_*.json (have); research/risk settlement pulls (have); receipts for our legs (have, partial).
- **have_data**: YES.
- **success_metric**: Upper bound on the gain from removing every scalar leg: pool r -1.96 -> -1.74 (+0.22 pts/leg), i.e. x1.16 ticket EV at 63 legs (ratio of 1.0023^63). It cannot flip the sign; success = our placed-leg scalar rate >= 2x pool rate (gate is leaking).
- **risk**: Scalar settlement value rule is inferred from 1 combo; gate improvements are small.
- **counterargument**: Injury gating already exists (engine/injury_gate.py); the upper bound is +0.22 pts per leg against a -1.96 pool, so this cannot create edge.
- **dedupe**: IDEA-07 (PROT, below), SCH-P15 (DNP settles at product of values, new), EXPERIMENT_LOG line 176 (SCH-P15 listed as candidate Exp 6). New: the pool-level scalar loss decomposition and the upper bound.
- **confidence**: 0.5/10 test finds edge; 7/10 cheap

### IDEA-2026-12-01-135 (#10) Quote quality by hour and weekday: markup / best-of-quotes by hour-of-week, mega-slate vs thin night

- **bucket**: timing / quote quality | **priority**: 3 | **status**: proposed | **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)
- **hypothesis**: If maker margin varies by hour or weekday (thin overnight listing vs a Saturday slate), a fixed quoting window could be worth several percent of payout. SCH-P12 (research/scout/hypotheses.jsonl, as logged, not re-fetched) cites Kalshi parlay hold swinging 6.6%-12.9% by month (Jan-Apr 2026) and promotion-driven demand. Our own pct_of_posted differences are driven by sport and leg count (Exp 6 markup 2.034 at 21-40 legs, 2.778 at 41+), not separable by hour with the data on hand.
- **test**: Log ts_rfq, n_quotes, best/posted, n_legs, sport for every RFQ (quote-only is fine); fit ln(best/posted) ~ n_legs + sport + hour-of-week bins, date-clustered bootstrap; paired same-leg-set RFQs at two hours. Needs >= 150 RFQs over >= 10 nights. No outcome data, so Nov 28-30 are not a fitting issue.
- **data_needed**: RFQ timestamps with quotes.
- **have_data**: NO. c1_rfq_quotes.json has a date, not an hour (fields: rfq, files, tag, posted, ratio_filled, best_quote_ratio, quotes, n_quotes, placed, legs, date, ratio); created_ts exists only in raw quotes of the Dec 1 H rows (not re-opened). research/live_snipe/rfqs*.json not opened. Capture by the RFQ owner.
- **success_metric**: One window with median best/posted >= 1.15x the pooled median (date-clustered lower 95% > 1.05) after controlling for n_legs; else close.
- **risk**: Confounded by leg count and slate size; few nights; maker mix changes with listing waves.
- **counterargument**: IDEA-14/18 and SCH-P12 are the same idea and have no data after days of being open; a 1.15x window would be arbitraged by makers within weeks.
- **dedupe**: IDEA-14 (RFQ timing), IDEA-18 (Saturday mega-slate), IDEA-47 (live vs pregame markup), SCH-P12. Adds nothing but a pooled log requirement.
- **confidence**: 0.5/10 test finds edge; 3/10 cheap (data capture)

### IDEA-2026-12-01-136 (#11) Protected (void-if-sits) vs standard series: paired quote-only RFQs on identical legs

- **bucket**: settlement / void rules | **priority**: 3 | **status**: proposed | **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)
- **hypothesis**: PROT series refund a scratched player; if the maker prices them near standard series the scratch protection is nearly free. The only pair on file went the wrong way: Nov 27 9-leg PROT best live 718.97x all-in vs STD live best 849.68x (IDEA-07 evidence).
- **test**: 10 paired quote-only RFQs (same legs, PROT vs STD series) from the RFQ owner; compare best quotes; value of protection = P(scratch) x payout using the 3.4% pool scalar rate (IDEA-134). One look at >= 10 pairs. No outcome data, Nov 28-30 irrelevant.
- **data_needed**: Paired RFQs with identical leg lists.
- **have_data**: NO (one pair, Nov 27 note). Capture by the RFQ owner.
- **success_metric**: PROT best quote >= 0.97 x STD best quote on >= 7 of 10 pairs (protection cost < 3% of payout, below the ~3.4% scratch frequency) => dollars: ~+0.4% EV per leg-scratch avoided. Otherwise close.
- **risk**: PROT series exist only for double-doubles and a few props; books are wide and thin.
- **counterargument**: IDEAS.md line 128: on the single pair protection cost ~15% of payout; thin double-double books are wide, so the comparison is noisy.
- **dedupe**: IDEA-07 (prefer PROT, proposed, one pair), IDEA-13 (thin-book legs), SCH-P15.
- **confidence**: 0.5/10 test finds edge; 3/10 cheap (data capture)

### IDEA-2026-12-01-137 (#12) Be the house: whole-book A/E 0.53 means the NO side of our combos wins more than its price, but we have no NO-side book and no capital

- **bucket**: structure / maker side | **priority**: 3 | **status**: proposed | **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)
- **hypothesis**: Exp 67 (EXPERIMENT_LOG lines 3059-3077, barred days excluded): 8 wins vs 15.04 fill-implied across 703 settled tickets, A/E 0.53 (night CI [0.23,0.84]; Poisson [0.23,1.05]), so the counterparty to our YES tickets keeps the margin the maker already charges. The size of the NO-side gross margin was not computed this run. It needs a book we cannot reach: Exp 58's combo book had bid 0 / ask 1.00, and quoting is makers-only.
- **test**: None runnable. Paper arithmetic only: reconcile with IDEA-27 and Exp 67; closing note.
- **data_needed**: A NO-side ask on combo markets (absent) or maker status.
- **have_data**: NO (counterparty access missing).
- **success_metric**: n/a. At a ~$7 bankroll any margin is cents.
- **risk**: Tail loss; capital lock; A/E CI includes 1 on the Poisson interval ([0.23,1.05]).
- **counterargument**: The edge is the maker's, funded by capital we do not have.
- **dedupe**: IDEA-27 (be the house, sent), IDEA-16 (resting combo bids), Exp 67, Exp 58.
- **confidence**: 0/10 test finds edge (DOA at our size); 2/10 cheap

### IDEA-2026-12-01-138 (#13) Favourite-longshot extremes: YES at 1-3c and NO at 97-99c cannot be harvested; fee advantage at extreme prices does not exist inside a combo

- **bucket**: long-shot / favourite bias | **priority**: 3 | **status**: proposed | **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)
- **hypothesis**: Classic FLB says 1-3c longshots are overpriced so NO at 97-99c should be free money. Our data: Ideas Bot peek on exp43_cache Nov 6-27: ask < .05 n=2,466 sides / 300 games, h .8383 [.667,1.0175] (a 2-leg ticket at the CI upper bound is EV 0.968, still < 1); ask >= .99 n=2,423, h .9802 [.9731,.9869]; Exp 87 .96-.99 -2.05 [-2.52,-1.60] (EXPERIMENT_LOG line 2751). Both sides lose to the spread (IDEA-118: open quotes stale/wide, both sides lose). Inside a combo the leg fee 0.07a(1-a) is not charged per leg (one fee 0.07p(1-p) on the combo price), so there is no per-leg fee edge at extremes either.
- **test**: None needed to reject. If wanted: Exp 43-style table on ask < .05 with >= 8,000 sides forward (Dec 1+), one look.
- **data_needed**: exp43_cache (have).
- **have_data**: YES.
- **success_metric**: h(<.05) >= 1.035 (needed for EV >= 1 at 2 legs) with lower 95% >= 1.0: not expected.
- **risk**: 1c ticks and thin books make any extreme-price fill unrealistic.
- **counterargument**: Exp 87 (all bands negative) already closed this; revisiting is cheap but pointless.
- **dedupe**: PLAYBOOK C1, IDEA-67, IDEA-109, Exp 87, IDEA-118.
- **confidence**: 0/10 test finds edge (DOA); 9/10 cheap

### IDEA-2026-12-01-139 (#14) Split one ticket into two, reorder legs, add-on size: no gain, the fee is linear and quotes are flat in size

- **bucket**: quote shopping / RFQ size | **priority**: 3 | **status**: proposed | **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)
- **hypothesis**: Fee = 0.07*p*(1-p)*contracts is linear in contracts (this run: 0.0668 predicted vs 0.06685 charged at 64.59 ct, .015; 0.0676 vs 0.06761 at 4.91 ct, .269; 0.63 vs 0.6295 on the sale of 10,000 ct at .0009), so splitting a ticket changes nothing in cost. The jsonl notes show same-market add-ons (lines 115/116: 2,058.82 and 882.35 ct, both at .0015; 99/100 at .0006 and .0009), so size/tick effects exist but are IDEA-54 territory. Leg order is not a quote input that we log (unverified).
- **test**: None; fee arithmetic and the add-on lines in data/real_kalshi_combos.jsonl.
- **data_needed**: jsonl (have).
- **have_data**: YES.
- **success_metric**: n/a.
- **risk**: Tick rounding on tiny prices is the only thing left (IDEA-54, inconclusive).
- **counterargument**: Overlapping smaller tickets reduce variance (Blaine, Nov 2) but cannot add EV.
- **dedupe**: IDEA-54/30 (tick), IDEA-03 (shared-leg cap), SCH-P01/P02.
- **confidence**: 0/10 test finds edge (DOA); 9/10 cheap

### IDEA-2026-12-01-140 (#15) Interval ('band') legs: YES k-low and NO k-high on the same player/stat

- **bucket**: structural market type | **priority**: 3 | **status**: proposed | **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)
- **hypothesis**: A YES(lo) and NO(hi) pair carves out an interval leg with a cheaper, higher-payout joint. But Exp 5 measured same-player NBA joints at NN 1.100/1.111, YY 1.079/1.085 and YN 0.932/0.929 vs the product: the interval's true probability is ~7% BELOW the product the maker prices, so we would overpay by ~7% before markup.
- **test**: None needed: Exp 5 already scored it; the YN class is the one to ban (EXPERIMENT_LOG: drop same-player opposite-direction legs, about -7% joint).
- **data_needed**: Exp 5 results (have).
- **have_data**: YES.
- **success_metric**: n/a.
- **risk**: None.
- **counterargument**: The opposite construction (same-direction nesting) is IDEA-131, which is the only live piece of this family.
- **dedupe**: IDEA-23 (correlation density, bans same-player opposite-direction pairs), Exp 5.
- **confidence**: 0/10 test finds edge (DOA); 9/10 cheap


## Run 41 (2026-12-01 ~8:15 PM PT)

Status from LARGE_PARLAY_EDGE.md (SL, Exp 92-102): no OOS method with EV > $1 for 50x-1000x found (power-limited: >=50x 1 win vs 2.37 expected). 127/129/132/133/137-140 lost; 128/130 inconclusive; 126/131/135/136 parked (need live data); 134 won (void rule). 125 won (Exp 90 trace: Out -> pmf [1.0] in predict_daily.py lines 128-136).

### IDEA-2026-12-01-141 — Build big payouts by rolling short tickets across nights, not one long ticket; reconcile Exp 7 with Exp 94 and re-run the bold-play sim with the size markup
- **hypothesis**: Exp 94 measured the maker payout share (PCT, net of fee) falling with size: 0.90-0.96 at <=10 legs, 0.61-0.66 at 11-25, 0.24-0.53 at 40+, 0.22-0.35 at >=1000x posted. Arithmetic on those medians: three rolled ~10x tickets reach about 1000x with PCT about 0.96^3 = 0.88, plus three fees of about 0.07(1-P) each (~6.3% per 10x stage), versus a single 1000x ticket at PCT 0.22-0.35. On paper, rolling keeps roughly 2-3x more of the fair payout. Exp 7 killed same-day staging (89% of window boundaries unsettled before the next kickoff; staged/long 0.92), but rolling across NIGHTS avoids the settlement problem. Exp 91 put the bold-play peak at a 63-leg 100x ticket without applying Exp 94 PCT, so it overstates long tickets.
- **test**: (1) Reconcile: why Exp 7 staged/long was 0.92 when Exp 94 PCT says short tickets keep far more. Recompute Exp 7 ratios with Exp 94 PCT by leg count on the same 77 tickets. (2) Rerun the Exp 91 sim with p_win x PCT(n_legs or posted) from Exp 94, adding a rolled arm: night k ticket stake = all of night k-1 payout, 2-4 nights of 5-10x. Report P(reach $100 / $1,000) from the verified bankroll, with the haircut CI and PCT CI.
- **data_needed**: exp94 results (PCT by legs/posted), exp7_idea26_results.json, exp91 sim script, Exp 87 haircuts. Read-only, no RFQs.
- **success_metric**: Rolled arm beats the best single-ticket shape on P(reach $1,000) by >=2x across both the PCT and the haircut CIs -> recommend rolled short tickets for high-payout attempts. If Exp 7 and Exp 94 cannot be reconciled -> flag which measurement is wrong before using either.
- **risk**: PCT medians come from captured quotes (small n at >=1000x); legs still -EV, so more stages compound the haircut; rolling needs a winning ticket each night (operationally fragile).
- **counterargument**: With every leg -EV, rolling only loses more slowly; Exp 7 found per-stage fees compounding enough to make staging worse, so the Exp 94 gap may be a selection artifact of which RFQs got captured.
- **confidence**: 5/10 rolled beats single on paper; 1/10 it makes EV >= 1
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-01-142 — Forced $1 tickets from NCAAB moneyline favorites 93-99.5c instead of NBA props
- **hypothesis**: LARGE_PARLAY_EDGE E3a: the only sign-positive per-leg cell is NCAAB winner favorites 93-99.5c, hit-ask EV +0.3% (2025-26 dev, CI [-0.94,+1.56]) and +1.4% (Nov 2026 holdout, CI [-0.29,+2.58]), versus the NBA prop pool -1.92 pts/leg and the PTS/REB least-bad cells -1.39/-1.14 (Exp 87). A forced $1 parlay of 3-6 such legs (one per game, about 11 games/day) should lose less than today's NBA prop forced tickets, and the short length keeps PCT near 0.96.
- **test**: Freeze now: eligible = NCAAB winner YES at 93-99.5c on the last pregame candle, spread <= 6c, one leg per game. Forward from Dec 2: per-leg fee-adj hit-ask, game-clustered, vs PTS/REB cells on the same nights (public candles + settlements, Exp 43 method). One look at >=14 nights. Also add a Brier/log-loss vs ask check that E3a did not run.
- **data_needed**: Public Kalshi NCAAB winner candles/settlements (read-only), exp95 side table, Exp 87 cells.
- **success_metric**: At 14 nights, NCAAB favorite legs beat PTS/REB legs by >=1 pt/leg with CI excluding 0 -> forced tickets default to NCAAB favorites on nights with enough games. Else keep PTS/REB.
- **risk**: Both E3a CIs include 0; about 11 games/day caps ticket length; ML favorites cluster on the same night (blowout slates); December CBB has more mismatches than conference play.
- **counterargument**: It is still one weak cell; +1.4% may be noise, and forced tickets stay a cost either way.
- **confidence**: 4/10 it holds forward; 8/10 cheap
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-01-143 — Market-vs-injury disagreement alarm: when our injury feed says Out but the NO ask says the player plays, flag the feed as stale before placing
- **hypothesis**: The Exp 90 trace shows all 153 saturated legs were Out-marked players, and the market priced them as playing (the 69 with ask <= 0.50 hit 31.9% vs ask 29.7%). So a big gap between our Out flag and the market price is a strong, free signal that our injury snapshot is stale. CURRENT 15 (false-Out teammates) shows the same defect hurts teammate legs too.
- **test**: On Nov 6-Dec 1 paper-trial legs: for each Out-marked player, the market NO ask on his lowest rung at freeze. Rule frozen before scoring: alarm if NO ask < 0.90. Check against box scores (played or not): precision/recall of the alarm for false-Out, and the teammate-leg hit-ask on alarm days vs non-alarm days.
- **data_needed**: k_legs.parquet model_p/ask/injury tags, dated injury files (exact paths), ESPN boxes under research/ideas/data_dig/, CURRENT 15 outputs. Read-only.
- **success_metric**: Alarm precision >= 80% for false-Out with recall >= 50% -> recommend it as a Bet Placer pre-place check (drop or recompute legs in that game).
- **risk**: Late scratches move the market first too (true Out, market slow), which would be false alarms; small n.
- **counterargument**: CURRENT 15 is already measuring false-Out; this may just repeat it with a market lens, and the fix belongs in the injury feed, not an alarm.
- **confidence**: 6/10 useful check; 2/10 it changes P&L
- **queued_for**: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d)

## Run 42 (2026-12-01 ~10:10 PM PT): Dec 1 settlements (T2a, H50, H100, H250b all NO)

Trigger: 4 new settlements (T2a -1.0149, H50 -1.0357, H100 -1.0491, H250b -1.0339). T1a/T3a not yet settled in combos. No new SL results (EXPERIMENT_LOG unchanged at 3397). Overall settled rows 291, 6 wins. Note: all 8 recorded cash-outs later settled NO formally (sale beat hold every time); already covered by the cash-out counterfactual idea / exp74, not a new idea.

### IDEA-2026-12-01-144 — Expected-burn budget per slate: when a bet is forced, spend the forced dollar on a ~0.98 cal_EV short ticket, not a 0.46-0.70 cal_EV high-payout ticket
- **hypothesis**: Dec 1 receipts: forced 6-leg T1a/T2a/T3a had cal_joint x allin_mult = 0.983 / 0.980 / 0.983 (expected burn ~$0.02 per $1). The three high-payout $1 tickets the same evening had cal_EV 0.697 (H50, 62.17x all-in), 0.573 (H100, 107.29x), 0.475 (H250b, 310.76x): expected burn ~$0.30-$0.53 each, about 15-25x the forced short tickets. All three HP tickets settled NO (P&L -1.0357/-1.0491/-1.0339). If the never-zero-bets rule is the reason to bet, a per-slate cap on expected burn (sum of stake x (1 - cal_EV)) keeps the rule cheap; HP tickets should run only when cal_EV clears a floor.
- **test**: Read-only. From data/real_kalshi_combos.jsonl + data/real_bets receipts, list every placed ticket since Nov 20 with cal_EV at fill, label (forced / high-payout / normal), stake and realized P&L. Report expected burn and realized P&L by label. Then freeze a rule: per-slate expected-burn cap (e.g. $0.15) and HP tickets only if cal_EV >= 0.90; replay which past tickets it would have blocked. Pair with IDEA-122 ledger, do not duplicate it.
- **data_needed**: data/real_kalshi_combos.jsonl, data/real_bets/dec01_*_receipt.json and earlier receipts with cal_joint/allin_mult. No RFQs.
- **success_metric**: Replay shows the cap would have blocked tickets whose summed expected burn is >= 50% of total expected burn while keeping >= 1 ticket per slate. Then propose it to Bet Placer as a forced-attempt cap. Realized P&L is too small-n to judge; judge on expected burn.
- **risk**: Blaine wants big payouts and may accept the burn as lottery cost; cal_EV itself may be wrong (IDEA-123: model_joint far below fill on winners), so a cal_EV floor could block the tickets that actually win.
- **counterargument**: EV per $1 is tiny in dollars either way (about $1.50/night total at most), and Dubins-Savage bold play (IDEA-124) says higher-variance tickets can maximize P(reaching a big target) even at worse EV. Strongest form: a 0.47 cal_EV 311x ticket still has more 'reach $1k' probability than a 0.98 cal_EV 1.5x ticket.
- **confidence**: 7/10 the burn gap is real as computed from cal_joint; 4/10 Blaine accepts a cap on HP tickets
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-01-145 — Same-night game-overlap cap: 5 of 6 Dec 1 tickets shared both LACPHX and UTAGSW; spread tickets across disjoint games to raise P(at least one ticket hits) at equal EV
- **hypothesis**: Dec 1 receipts: T1a, T3a, H50, H100, H250b all contain legs from LACPHX and UTAGSW (only T2a was disjoint). Same-game legs share pace/blowout/minutes shocks, so tickets that share games are positively correlated: one bad game kills several tickets at once. EV is unchanged, but P(>=1 ticket hits per slate) falls. With a ~$6 bankroll and $1 tickets, P(any hit) matters for survival and for the next stake.
- **test**: Read-only paper sim. Use per-leg graded outcomes (lag_grades / k_legs settled legs) for NBA+NHL props Nov 6-Dec 1. For each night, build K=3 tickets of fixed shape two ways from the same eligible pool and similar cal_joint: (a) overlapping (share >= 2 games), (b) game-disjoint. Resample nights (block bootstrap by night) and compare P(>=1 ticket hits) and per-ticket hit-rate correlation. Also measure realized pairwise correlation of ticket outcomes on real same-night tickets in data/real_kalshi_combos.jsonl where legs exist.
- **data_needed**: Graded per-leg outcomes with game ids (lag_grades or k_legs), receipts with leg tickers. No RFQs.
- **success_metric**: Disjoint construction raises P(>=1 hit per slate) by >= 20% relative at equal mean cal_EV with bootstrap CI excluding 0 -> add a game-overlap cap (max 1 shared game between same-night tickets) to Bet Placer construction.
- **risk**: On small slates (3-5 games) disjointness forces worse legs; overlap rule could push tickets into worse series/bands (IDEA-121 cells).
- **counterargument**: Prop legs from the same game are only weakly correlated for different players (IDEA-133 found same-game dependence modest), so the gain may be a few percent and swamped by leg quality. And with near-zero win rates (6 wins in 291 settled), P(any hit) stays tiny either way.
- **confidence**: 6/10 measurable correlation exists; 3/10 the gain is worth the constraint
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-01-146 — Raw-vs-calibrated joint divergence grows with leg count (1.05x at 8 legs, 0.64x at 12, 0.30x at 11 longshot legs): test which one is right on 0.44-0.65 legs before trusting cal_EV on high-payout tickets
- **hypothesis**: Dec 1 HP receipts: model_joint/cal_joint = 0.01183/0.01121 = 1.05 (H50, legs model_p 0.52-0.63), 0.00343/0.00534 = 0.64 (H100, 12 legs 0.56-0.68), 0.000463/0.00153 = 0.30 (H250b, 11 legs 0.44-0.59). Versus ask_joint the raw model was 1.09x / 0.55x / 0.22x. So on the 0.44-0.60 band the calibrator pulls each leg up a lot (geometric ~1.12x per leg on H250b) and the raw model sits well below the market. One of the two is badly wrong in that band. This overlaps IDEA-123 (long-ticket joint bug) but is a per-leg band question: which per-leg p (raw, cal, ask) is best calibrated for NBA 3PT/REB/AST and NHL points legs priced 0.44-0.65?
- **test**: Read-only. Graded legs Nov 6-Dec 1 with ask in 0.40-0.70: per series (KXNBA3PT, KXNBAREB, KXNBAAST, KXNBAPTS, KXNHLPTS), compare log loss/Brier and mean (y - p) for p_raw, p_cal, p_ask; game-clustered bootstrap. Freeze split: train <= Nov 27, OOS >= Nov 29 (exclude Nov 28 per prior holdout notes).
- **data_needed**: k_legs / lag_grades with p_raw, p_cal, ask, outcome, game id. Exact cal mapping used by the HP builder on Dec 1.
- **success_metric**: If p_cal beats p_raw by LL with CI excluding 0 in this band, keep cal and flag raw model as biased low (feeds IDEA-123). If p_ask beats both, HP tickets should be priced on ask/MKTCAL (IDEA-120), and cal_EV should not gate HP tickets. Report y-p per series either way.
- **risk**: Mid-band legs were partly covered by IDEA-129 (NHL mid-ask h ~1.00) and IDEA-61 (NBA 3PT low, parked for 14+ forward days); MR may see it as a rerun.
- **counterargument**: Exp 80 already says p_model adds ~nothing over the market, so the answer is probably 'ask wins' and this just confirms the known; the raw-vs-cal gap could also be a deliberate shrink-to-market design rather than an error.
- **confidence**: 7/10 ask is at least as good as both; 5/10 it changes how HP tickets are gated
- **queued_for**: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d)

## Run 43 (2026-12-02 ~12:10 AM PT)

Feedback: Exp 107 -> IDEA-144 inconclusive (no cal fields before Dec 1). Exp 108 -> IDEA-145 inconclusive (+0.40 relative, CI [0, 1.33]). T1a settled NO (-1.0145), so the forced cohort went 1-2 on Dec 1. New standing order: Blaine wants real 50/100/250x+ tickets, maybe ~30 legs at ~75%.

### IDEA-2026-12-02-147 — Use game-disjoint construction as a free tiebreak now, and freeze the Exp 108 forward look
- **hypothesis**: Exp 108: game-disjoint 3-ticket sets hit at least once on 14/16 nights vs 10/16 for overlapping sets at matched eq_EV (relative +0.40, CI [0.00, 1.33]). The CI touches 0, so it is not proven, but by construction the rule costs no EV. A rule that costs nothing and might help can be a tiebreak before it is proven.
- **test**: (1) Tiebreak only: when two candidate same-night ticket sets are within 0.01 cal_EV, prefer the one with fewer shared games. (2) Freeze the Exp 108 script and seed now; score once Dec 2 onward reaches 14 new nights. Do not re-pick the shape.
- **data_needed**: exp108_idea145_overlap.py, leg_grades going forward. No RFQs.
- **success_metric**: Forward ΔP(>=1 hit) > 0 with CI excluding 0 at 14 new nights. Then promote from tiebreak to a hard cap of max 1 shared game.
- **risk**: On small slates the tiebreak may rarely bind. eq_EV in Exp 108 is a model/ask proxy, not cal_EV.
- **counterargument**: 16 nights is tiny and the lower CI is exactly 0. Same-game player props are weakly correlated (IDEA-133), so the forward look may shrink toward 0. A tiebreak can also creep into a hard rule before the evidence is in.
- **confidence**: 5/10 forward result holds; 9/10 the tiebreak costs ~0 EV
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-148 — Stamp cal_p and cal_EV_filled on every placed receipt (all labels), so burn caps and forced ledgers can ever be scored
- **hypothesis**: Exp 107 could not score IDEA-144 because 0/50 Nov 20-27 tickets carry cal_p, cal_joint or cal_EV_filled, and 20/50 lack a market_joint (6 api_backfill rows have no receipt). Every future ticket-level rule (burn cap, IDEA-122 ledger, IDEA-121 forced cells) hits the same wall unless the receipt stores the numbers at fill.
- **test**: Spec for the placer's receipt (no live change from SL; hand it to the owner of the placer): store per-leg ask, model_p, cal_p, and per-ticket ask_joint, cal_joint, model_joint, allin_mult, cal_EV_filled, label. Backfill offline what can be recomputed from frozen legs for Nov 20-30, and flag the rest as missing.
- **data_needed**: data/real_bets receipts schema, exp107 loader.
- **success_metric**: >=95% of tickets placed from Dec 2 have all fields; Exp 107 re-scorable at 14 nights.
- **risk**: Touches the Bet Placer's output format, so it needs whoever owns it. Ideas Bot and SL must not edit live code.
- **counterargument**: This is plumbing, not research (standing orders say plumbing is not progress). But without it the forced-attempt cost can never be measured.
- **confidence**: 9/10 it unblocks scoring
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-149 — Answer Blaine's '~30 legs of ~75%' ask with existing numbers before building one: 30x0.75 vs 10-12 legs at 0.45-0.60 at the same posted multiplier
- **hypothesis**: Blaine (Dec 1 5:36-5:46 PM) asked for ~30-leg stacks of ~75% legs for 50-250x+. Exp 94 measured the maker payout share (PCT) falling with size: 0.90-0.96 at <=10 legs, 0.61-0.66 at 11-25, 0.24-0.53 at 40+. A 30-leg ticket sits at or past the 11-25 band, so the quote could keep well under the payout that the leg asks imply. Dec 1 HP tickets (8-12 legs at 0.44-0.68) kept 0.64-0.68 of posted. Before placing, the question is which shape keeps more payout per dollar at the same target multiplier.
- **test**: Read-only. From Exp 94 quotes (PCT by n_legs and posted) and Exp 87 per-leg after-fee haircuts by band: expected value per $1 = PCT(n, posted) x prod(h_leg). Compare shapes hitting ~100x and ~250x posted: (a) ~16-20 legs at 0.75, (b) 10-12 legs at 0.55-0.65, (c) 6-8 legs at 0.40-0.50. Report CIs. If quote data are thin at 30 legs, say so and propose quote-only RFQs (no fills) for 3 shapes on one slate.
- **data_needed**: exp94 results, Exp 87 haircut table, IDEA-127 frontier output. Optional quote-only RFQs.
- **success_metric**: One shape beats the others on EV per $1 by >= 0.05 with non-overlapping CIs. That shape becomes the default for Blaine's 50-250x tickets. If none does, tell Blaine the 30x75% shape is no better than the Dec 1 shapes.
- **risk**: Same as IDEA-127 (lost), so it may just restate it. 30-leg quotes are sparse. 0.75 legs sit in the band where Exp 87 haircuts are smaller, which may offset PCT.
- **counterargument**: IDEA-127 already found no payout-per-leg frontier gain. Arithmetic note: 0.75^16 is ~1% (~100x) and 0.75^30 is ~0.018% (~5,600x), so a 30-leg 75% ticket is a ~5,000x ticket, not 50-250x. That alone may settle Blaine's ask.
- **confidence**: 7/10 short shapes keep more payout per $; 8/10 cheap
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

## Run 44 (2026-12-02 ~2:20 AM PT)

Feedback: Exp 112 -> IDEA-147 testing (frozen, 0/14 nights). Exp 110 -> IDEA-148 won as a deliverable (spec + backfill; 0/97 cal fields). Exp 109 -> IDEA-149 inconclusive: all shapes EV<1, max .774, 30@.75 EV .042, ordering not separable. Combos still 583. Scout 138-140 not ours.

### IDEA-2026-12-02-150 — Score the burn cap now on Nov 21-30 with frozen MKTCAL as the cal proxy, instead of waiting 14 nights for receipt cal fields
- **hypothesis**: Exp 107 (IDEA-144) and Exp 110 stalled because 0/97 Nov 20-30 tickets carry cal_joint. But Exp 85 has a frozen MKTCAL (Exp 83, train 11-06..11-20, no refit) that maps asks to calibrated probabilities, and 60/97 of those tickets have ask_joint (per-leg asks). Nov 21-30 is out of sample for that MKTCAL fit, so an MKTCAL joint can stand in for cal_joint today.
- **test**: Read-only. For Nov 21-30 tickets with per-leg asks (exclude Nov 28-29 from the verdict, show apart): MKTCAL_EV_filled = prod(MKTCAL(ask_i)) x allin_mult. Apply the IDEA-144 floor rule as already specified (no re-picking the threshold). Report wins removed, realized dollars removed, expected burn removed, night-clustered CI. Label 'proxy, MKTCAL not the placer cal'.
- **data_needed**: exp85_idea120_mktcal_joint.py (frozen params), exp110 backfill JSON (ask_joint coverage), exp107 loader, data/real_kalshi_combos.jsonl settlements.
- **success_metric**: Floor removes >=50% of expected burn while removing 0 wins, CI on realized dollars saved excludes 0, on the non-barred nights. If yes, use the floor as a paper default until receipts carry real cal fields.
- **risk**: Ask-only joints ignore leg correlation, and MKTCAL is not the placer's cal, so a pass is a proxy pass. Only ~6-8 usable nights.
- **counterargument**: Nights stay TOO SHORT by IDEA-56 rules, so the verdict will likely be inconclusive again. MKTCAL ~ ask, so the floor reduces to an ask-joint floor, which may just restate Exp 109 (all big shapes EV<1).
- **confidence**: 4/10 conclusive; 8/10 cheap (<1 hr)
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-151 — What makes makers keep less? Regress RFQ payout share (PCT) on leg mix, not just n_legs and posted
- **hypothesis**: Exp 109 shows PCT (~.68 at 50-150x, ~.66 at 150-500x) is the main reason every big shape has EV<1. Exp 94 only conditions PCT on n_legs and posted. Makers who can hedge a leg in a deep single market (NBA/NFL game lines, main totals) should need less cushion than for thin player-prop or alt rungs, so leg mix may move PCT at a fixed size.
- **test**: Read-only on the Exp 94 ex-barred rounds (98 rounds, Nov 11-Dec 1). Per round: share of legs that are game lines vs player props, sport mix, number of distinct games, min leg ask, hours to first start. Regress logit(PCT) on these plus n_legs and log(posted). Day-clustered CI; leave-one-day-out check. Nov 28-29 shown apart.
- **data_needed**: exp94_rfq_quotes.py inputs (RFQ rounds with per-leg tickers), market type from ticker prefix, event start times.
- **success_metric**: One leg-mix feature moves PCT by >=0.05 at fixed n_legs/posted, CI excluding 0, same sign in leave-one-day-out. Then a quote-only RFQ pair (same posted, game-line-heavy vs prop-heavy) confirms it on one slate.
- **risk**: 98 rounds over 14 days with correlated features; may overfit. IDEA-43 already showed an NBA-prop floor, so the prop-share effect may be a known category effect.
- **counterargument**: Even +0.05 PCT lifts the best Exp 109 cell from .774 to about .83, still EV<1. This may improve losses, not create an edge. IDEA-14 (timing) and IDEA-43 (category) overlap parts of it.
- **confidence**: 5/10 a feature clears the bar; 2/10 it gets any big shape to EV>=1
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-152 — One haircut curve, not bands: test a smooth h(ask) so shape rankings stop flipping
- **hypothesis**: Exp 109 found the shape ranking flips between pooled h (.9841) and Exp 99 per-band h (b goes from middle to worst). Band estimates are noisy, so construction choices are riding on noise. A 2-parameter smooth curve (e.g. the frozen Exp 83 MKTCAL form, or logistic of hit on logit(ask)) should predict held-out legs at least as well as bands and give stable rankings.
- **test**: Fit on Nov 6-20 legs (no refit after), score held-out Nov 21-27 and Dec 1 legs (Nov 28-29 apart): log loss and Brier for pooled h, banded h, smooth h, game-clustered bootstrap. Then rerun the Exp 109 shape table with the winner.
- **data_needed**: Exp 87/99 leg tables, Exp 83 MKTCAL params, exp109_idea149_shape_ev.py.
- **success_metric**: Smooth h log loss <= banded with CI on the difference including or favoring smooth, and the Exp 109 ranking under smooth h agrees with pooled or banded on held-out bootstrap >=80% of draws. Adopt smooth h as the single construction haircut.
- **risk**: Overlaps IDEA-120 (MKTCAL) and IDEA-123 (raw model biased low); MR may see it as a rerun.
- **counterargument**: All shapes are EV<1 under any h, so a stable ranking among losing shapes may not matter much. Held-out window is TOO SHORT by IDEA-56 rules.
- **confidence**: 6/10 smooth >= banded; 4/10 it changes a decision
- **queued_for**: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d)

## Run 45 (2026-12-02 ~4:15 AM PT)

Feedback: Exp 113 -> IDEA-150 inconclusive (n_days=5; floor blocked 16 confirm + 24 barred HP tickets, all losses, 0 wins removed; the only confirm wins were two ~4x non-HP tickets). Exp 114 -> IDEA-151 lost (only log_posted matters, already known; +0.05 PCT gets no Exp 109 cell to EV 1). IDEA-152 still with MR. Combos still 583.

### IDEA-2026-12-02-153 — Audit the 'too good' receipts first: nov27 NBA2DPROT shows ask_EV 7.09 and proxy EV 6.52 - either a free-money requote quirk or a broken allin_mult that pollutes every ticket score
- **hypothesis**: Exp 113 kept nov27 NBA2DPROT (10 legs) with ask_EV 7.090 and MKTCAL proxy 6.515; it lost -0.9172. A real EV of ~7 per $1 would mean the fill paid ~7x what the leg asks imply, which no Exp 94/109 PCT supports (max PCT ~0.92). Most likely allin_mult, leg asks, or leg count is mis-recorded. If it is real, it is the biggest requote quirk we have seen and must be reproduced.
- **test**: Read-only. For every placed ticket in data/real_kalshi_combos.jsonl + receipts, compute ask_EV = allin_mult x prod(leg ask). List all with ask_EV > 1.5 or < 0.1. For each, re-derive fill multiple from stake/payout (or contracts x price) and recheck leg asks from the legs file and Exp 73 candles at fill time. Classify: data error (which field) vs real.
- **data_needed**: data/real_kalshi_combos.jsonl, data/real_bets/*_legs.json and receipts, exp110 backfill JSON, Exp 73 candles.
- **success_metric**: Every outlier classified. If errors: a list of corrected/excluded ref_ids that Exp 85/107/113 must drop, and re-run their headline numbers. If any is real: the exact leg set and quote path written up for a quote-only reproduction.
- **risk**: Low; read-only. Could turn up nothing beyond one bad row.
- **counterargument**: One ticket in 56 changes no Exp 113 verdict (it was a loss either way). But outliers silently feed every EV, burn and PCT number, and a 7x EV in the data is a red flag that should not be left unexplained.
- **confidence**: 8/10 data error; 1/10 real quirk; 9/10 cheap
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-154 — News-latency on combo makers: RFQ right after an NBA injury-report update, before maker leg prices catch up
- **hypothesis**: Exp 114 says PCT depends on posted payout, not on leg mix, which suggests makers run a fixed markup schedule off their own leg probabilities. If a maker's leg feed lags an official injury-report update (the NBA posts reports at set times; data_dig has 163 dated PDFs Oct 21-Nov 30), a combo RFQ quoted in that window can embed a stale leg price, e.g. a teammate's points over not yet repriced after a starter is ruled Out. The edge would come from timing, not from beating the market's model.
- **test**: Phase 1, read-only: for RFQ rounds in the requote log and Exp 94 data, flag legs whose team had an injury-report change in the prior 0-15 min (from PDF timestamps). Compare the maker-implied leg price (IDEA-12 method) and the single-market ask 15-60 min later against unflagged legs. Phase 2 only if Phase 1 shows a gap: quote-only RFQs (no fills) at the next report times, by an RFQ-cleared agent.
- **data_needed**: research/ideas/data_dig NBA injury PDFs (publish times), requote log / Exp 94 RFQ timestamps with tickers, Exp 73 candles for singles.
- **success_metric**: Flagged legs show maker-implied price drift toward the later single ask of >=2 pts more than unflagged legs, CI excluding 0, game-clustered.
- **risk**: Very few RFQs will fall in a 15-min post-report window; PDF publish time is not the moment news hits (beat writers post earlier). Makers may simply widen or decline after news.
- **counterargument**: Professional makers likely reprice in seconds from the same feeds and widen after news; IDEA-143 found our own injury feed is often the stale one. Expect too few events to score.
- **confidence**: 2/10 a real gap; 6/10 Phase 1 is too thin to score
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-155 — Capture per-leg ask and start time in the requote log too, so Exp 114-style quote studies stop losing a quarter of rounds
- **hypothesis**: Exp 114 lost 30 of 98 rounds to missing features: 26 one-look MS rounds (mostly Dec 1) have only ticker strings in the requote log, so min_ask and hours_to_first are missing, and Dec 1 dropped out of the regression. IDEA-148's spec covers placed receipts, not the requote/RFQ log.
- **test**: Add to the Exp 110 field spec, for the requote log (owner of the RFQ tool, no SL code change to live tools): per-leg ask at quote time, per-leg event start time, quote timestamp, posted multiple, fee-adjusted PCT. Backfill offline from Exp 73 candles where the ticker + timestamp allow it.
- **data_needed**: research/bankroll_scaling/safe_leg_requote_log.jsonl schema, exp114 loader, exp110 spec.
- **success_metric**: >=95% of RFQ rounds from Dec 3 carry all fields; Exp 114 re-runnable at 14 complete-case nights.
- **risk**: Plumbing, needs the RFQ-tool owner.
- **counterargument**: Standing orders say plumbing is not progress, and Exp 114 says leg mix does not move PCT anyway. Value is only for future quote studies (e.g. IDEA-154).
- **confidence**: 9/10 it fixes coverage; 3/10 it changes a decision soon
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

## Run 46 (2026-12-02 ~6:15 AM PT)

Feedback: Exp 115 -> IDEA-153 won (2 addon data errors with double-counted family pnl; NBA2DPROT 7.09 ask_EV is REAL: fill 1557.53x vs posted 219.68, makers 208/667/1667). Exp 116 -> IDEA-155 won (spec extended; 20/30 rounds recoverable). IDEA-154 parked (RFQs barred). Combos still 583.

### IDEA-2026-12-02-156 — Outlier maker quotes are real: measure how often the best quote beats the ask product (PCT>1) and whether 'accept only outliers' is +EV
- **hypothesis**: Exp 115 confirmed nov27 NBA2DPROT (10 NBA legs) filled at 1557.53x all-in against a posted 219.68, with three makers at 208, 667 and 1667. That is a 7.09 ask_EV: one maker was far more generous than the leg asks imply. Exp 109's PCT is a median-type figure; the best-of-makers tail may be much fatter. If PCT_best > 1 shows up regularly in some leg family, a rule 'RFQ, accept only when the best quote beats the ask product by a margin, else walk' turns the maker cut into a maker gift. This builds on IDEA-02 (quote shopping, never scored) with a concrete case.
- **test**: Read-only. All RFQ rounds with >=2 maker quotes (receipts, requote log, Exp 94 rounds; Exp 116 backfill for asks): per round, PCT_best (after fee) = best quote / ask-product multiple, plus best/median quote ratio. Report the share of rounds with PCT_best >= 1.0 and >= 1.2 by leg family (sport, prop vs game line, n_legs band), night-clustered. Then simulate the rule: accept only if PCT_best >= T (T frozen at 1.0 before looking), EV/$1 = PCT_best x h^n with the Exp 87 pool h. Nov 28-29 shown apart.
- **data_needed**: data/real_bets receipts with all maker quotes, safe_leg_requote_log.jsonl, exp94/exp116 outputs, Exp 87 h.
- **success_metric**: >=10% of rounds in one predeclared family have PCT_best >= 1.0 across >=5 nights, and the accept-only rule has mean EV/$1 >= 1.0 with night-clustered CI lower bound > 0.9. Then a quote-only RFQ series (RFQ-cleared agent, no fills) on that family over 14 nights.
- **risk**: Outlier quotes may be one maker's short-lived bug that has since been fixed. A generous quote may signal the maker knows something (e.g. a leg about to be voided or adversely informed), so EV via ask x h may overstate it. NBA2DPROT lost.
- **counterargument**: One case is an anecdote. Exp 114's 2 clipped rounds with PCT>1 out of 98 suggest outliers are rare, maybe ~2%. If walking away from 49 of 50 RFQs is the price, the rule rarely places anything, and a 10-leg 1557x ticket still hits well under 1% of the time.
- **confidence**: 3/10 a family clears the bar; 8/10 cheap
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-157 — Which maker was right? Use big quote disagreements to find legs where one maker (or the ask) is wrong
- **hypothesis**: When makers' quotes for the same leg set differ 3-8x (NBA2DPROT: 208 vs 667 vs 1667), their joint probabilities differ by that factor, so at least one maker disagrees sharply with the ask on some legs. If our model_p sides with the generous maker on the legs that drive the gap, and those legs hit more than their asks, maker disagreement is a cheap label for model-vs-market tests (cf. IDEA-12).
- **test**: Read-only. Rounds with best/worst quote ratio >= 3 (from IDEA-156's table). For each, find legs with the largest model_p - ask gap. Compare those legs' hit - ask against all other graded legs, game-clustered; split by whether the generous maker won the RFQ. Score only legs settled after the round, with outcomes from leg_grades.
- **data_needed**: IDEA-156 round table, leg_grades / k_legs with model_p, ask, outcome.
- **success_metric**: Legs in high-disagreement rounds where model_p > ask hit above ask by >=3 pts, CI excluding 0. Report n honestly; if fewer than 14 nights, call it a frozen forward look.
- **risk**: Very small n; makers' joints include correlation assumptions, so a quote gap may be about correlation, not single legs.
- **counterargument**: Exp 80 found p_model adds ~nothing over the market. Maker disagreement may reflect inventory or correlation models, not leg views, so attributing it to legs is guesswork.
- **confidence**: 2/10 signal; 5/10 too thin to score
- **queued_for**: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d)

### IDEA-2026-12-02-158 — Fix the addon double-count in a research ledger view so lifetime P&L, burn and win counts are right
- **hypothesis**: Exp 115 found addon rows store allin as parent stake / addon stake and carry the whole family's settlement pnl (double-counted with the parent): two nov28 addons ($10.8997 of Exp 113 barred losses) plus the same allin bug on eve_BIG addons 2058ct/882ct. Every P&L summary built on data/real_kalshi_combos.jsonl (e.g. the -629.39 sum over 571 rows that run 32 could not reconcile with the -2800.92 lifetime figure) may be off by these rows.
- **test**: Read-only, in research/ (not the live ledger): build a corrected view keyed by ticket family. Addon allin = true max_payout/stake; family pnl counted once; flag every row with an addon/parent naming pattern. Report lifetime stake, pnl, wins before vs after, and the list of changed ref_ids for the ledger owner.
- **data_needed**: data/real_kalshi_combos.jsonl, receipts, exp115 results.
- **success_metric**: All addon families reconciled (sum of corrected family pnl = Kalshi cash flows where receipts exist); a changed-row list handed to the ledger owner; Exp 85/107/113/114 loaders pointed at the corrected view.
- **risk**: Low; read-only. Family linkage may be ambiguous for some api_backfill rows.
- **counterargument**: Plumbing again, and it changes no strategy verdict so far (Exp 113 confirm did not move). But the lifetime numbers Blaine sees could be wrong by real dollars.
- **confidence**: 8/10 finds more affected rows; 9/10 cheap
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)


## Run 47 (2026-12-02 ~8:20 AM PT)
Status updates: IDEA-156 lost (Exp 120: after-fee PCT_best>=1 in 2/65 rounds, both Nov 11 NBA c1, EV 0.8692/0.7450; TOO SHORT). IDEA-158 won (Exp 121 VIEW: ticket pnl -640.0735 -> -608.6135, 5 wins; plus 65 orphan settlements -114.2227, 2 wins). Learned from Exp 122 (scout 142, not ours): market beats every calibrator by ~3x the best calibrator gain; judge small cohorts on log loss or null-subtracted ECE.

### IDEA-2026-12-02-159 — Find the 2 invisible wins: classify the 65 orphan settlements and reconcile the ledger with Kalshi cash flows
- **hypothesis**: Exp 121 found 65 settlements whose ref_id matches no order in data/real_kalshi_combos.jsonl: stake $159.1081, pnl -$114.2227, and 2 of our 7 lifetime wins. Every study that loads the ledger by order id (Exp 85/104/107/113/114) misses them. If any orphan is a combo (not a single-leg backfill), or the 2 wins are combos, whole-book A/E and payout-band scoreboards (IDEA-104) are off. Run 32 could not reconcile ledger pnl with the -2800.92 lifetime figure; this is the remaining gap after IDEA-158.
- **test**: Read-only, in strategy_lab. For each orphan ref_id: match to research/risk/raw*/fills.json by market_ticker/order_id, tag combo (KXMVE*) vs single, legs, stake, payout, date. List the 2 orphan wins in full. Then sum fills (cost + fee_cost) and settlement revenue from the raw files and compare to the Exp 121 VIEW totals; print the residual and what explains it (deposits, sales/cash-outs, unmatched fills).
- **data_needed**: exp121_idea158_ledger_view.json, data/real_kalshi_combos.jsonl, research/risk/raw/fills.json, raw_live/fills.json, raw_historical/hist_fills.json, any raw settlements file.
- **success_metric**: Every orphan tagged combo/single with a source; the 2 orphan wins identified; ledger-vs-raw-cash residual under $1 or each dollar of it explained. If combos are found, rerun the IDEA-104 scoreboard with them.
- **risk**: Low, read-only. Raw files may not cover all dates (Exp 117 union is 828 fills).
- **counterargument**: Exp 121 says the orphans are mostly single-leg API backfill; Blaine trades parlays only now, so the 2 wins may be old singles that change no parlay verdict. Pure plumbing.
- **confidence**: 6/10 the orphan wins are singles; 9/10 cheap
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-160 — More makers, better best quote? Test whether PCT_best rises with the number of quotes, and what draws more makers
- **hypothesis**: In Exp 120 the only two rounds with after-fee PCT_best >= 1 both had 9 quotes, while the median round had 5 and the median quote never reached 1 (0/65). The best of N independent quotes grows with N (order statistics). If PCT_best climbs with log(n_quotes) after controlling for log_posted (the one Exp 114 feature that met the bar), the lever is not the leg list but how many makers respond, and leg sets/times that draw 8+ makers are the place to look for >1 quotes.
- **test**: Read-only on the Exp 120 round table (159 eligible, 65 primary). Regress after-fee PCT_best on log(n_quotes) + log_posted + n_legs, night-clustered bootstrap, Nov 28-29 apart. Separately model n_quotes on family (NBA c1 vs NFL/NHL/mixed), n_legs, log_posted, minutes to first start. Report mean PCT_best by n_quotes bucket (2-4, 5-7, 8+) with n and nights per bucket.
- **data_needed**: exp120_idea156_results.json and its round inputs (lpe_rfq_dataset, rounds_dataset, RFQ_LADDER_2026-12-01.csv).
- **success_metric**: Slope on log(n_quotes) > 0 with CI excluding 0 after controls, and 8+ quote rounds have mean after-fee PCT_best >= 0.95 across >= 5 nights. Then a frozen quote-only forward look when RFQs are allowed again.
- **risk**: n_quotes is probably confounded with easy NBA c1 sets and one night (Nov 11); 65 primary rounds over 12 nights is TOO SHORT for IDEA-56.
- **counterargument**: IDEA-130 already found the best quote beats the second by only ~1.20x, and IDEA-151 found leg mix does not explain PCT. Even with more makers, the Exp 120 accepts were EV 0.87 and 0.75, below 1. RFQs are barred for SL, so nothing can be confirmed forward soon.
- **confidence**: 3/10 slope is real after controls; 2/10 it gets EV over 1
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-161 — Model CLV instead of outcomes: join paper-trial model_p to later Kalshi prices to get a fast edge signal
- **hypothesis**: Exp 122: the de-vigged Kalshi ask beats every recalibrated model on log loss (-0.02939 vs identity), and 7-day outcome holdouts are TOO SHORT. Outcome tests need many nights; closing-line value needs far fewer, because price moves are less noisy than 0/1 results. Exp 119 found paper_trial has model_p + ask + grade on 21 nights (70,284 rows) but no later price, and the join to later quotes was never built. If prices move toward model_p after the snapshot more often than chance, the model carries information the market adds later, even if it loses on log loss.
- **test**: Read-only. For each paper_trial row, get a later price on the same ticker (Kalshi public candlesticks as fetched in Exp 73/116, or the edge_watch scratch quote table) at the last pregame candle. Score model CLV = sign(model_p - ask_t0) x (mid_close - ask_t0), game-clustered, by sport and price band; exclude model_p >= 0.999 (IDEA-125). Train Nov 6-20, check Nov 21-27, Nov 28-29 apart. Also report whether CLV-positive rows beat the ask on outcome.
- **data_needed**: data/paper_trial_2026-11-06_to_2026-12-05/days, Kalshi public candles (market-data endpoint, no orders), edge_watch scratch copy, leg grades.
- **success_metric**: Mean model CLV > 0 with game-cluster CI excluding 0 on Nov 21-27, same sign in train, in at least one sport; then freeze it as a forward metric for every model change.
- **risk**: Snapshot time per row must be known; a stale snapshot makes CLV look good for free. Candle fetch costs time; public endpoints only.
- **counterargument**: Exp 80 and Exp 122 say the model adds about nothing over the market, so CLV will likely be ~0 or negative. IDEA-111 own-fill CLV lost. CLV also is not profit: a 1-2 pt move does not beat the fee.
- **confidence**: 3/10 positive CLV in some sport; 8/10 the join is buildable
- **queued_for**: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d)


## Run 48 (2026-12-02 ~10:15 AM PT)
Status updates: IDEA-159 won (Exp 123: both orphan wins were duplicates; corrected lifetime pnl -$647.7377, 5 wins, stake $841.0392). IDEA-160 inconclusive (Exp 124: confounded with NBA c1 / Nov 11).

### IDEA-2026-12-02-162 — The ledger covers under a quarter of the money spent: tag the 524 unmatched fills ($2,829.61) and build the true cash scoreboard
- **hypothesis**: Exp 123: raw fills total $3,672.3429 buy+fee over 828 fills, but only $842.7332 maps to tickers in the jsonl VIEW; 524 fills ($2,829.6097) match no ledger ticket. Every win rate, A/E (IDEA-104) and burn figure is computed on the smaller slice. If the unmatched spend is mostly one strategy family (e.g. early singles, live legs, or sells/re-buys), our lifetime verdicts describe the wrong book. The cash identity gives a hard check: lifetime result = balance - deposits (<redacted>) + withdrawals ($396.28).
- **test**: Read-only. Group the 524 unmatched fills by date, series prefix (KXMVE* combo vs single series), action (buy/sell), side and is_taker. Per group: count, buy cost+fee, sell proceeds, settlement revenue joined by ticker. Then check the cash identity against the latest raw balance snapshot and report the residual. Show sell semantics explicitly (Exp 123 says treating 20 NO-side sells as cash-in creates a ~<redacted>k residual, so sells must be decoded before any total is trusted).
- **data_needed**: research/risk/raw*/fills.json, settlements, deposits/withdrawals/balance raw files, exp123_idea159_results.json.
- **success_metric**: Every unmatched fill assigned to a group with a source; cash identity residual under $5 or itemized; a one-line true lifetime P&L for Blaine in dollars, with the ledger slice shown beside it.
- **risk**: Low; read-only. Raw files may stop before the newest fills; balance snapshot time must be stated.
- **counterargument**: Most unmatched spend may be pre-parlay singles and old experiments Blaine no longer runs, so the parlay verdicts stand. Still, Blaine sees lifetime numbers and they are off by thousands of dollars of spend.
- **confidence**: 8/10 most unmatched spend is old singles or sells; 9/10 cheap
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-163 — Ledger says about $193 came back from settlements, Kalshi raw says $52.90: check every ledger win against a real payout
- **hypothesis**: Exp 123 found jsonl-implied settlement revenue of ~$193 versus $52.90 in raw settlements (277 rows, cents/100). If some ledger wins were paid as cash-outs (sells) rather than settlements, the money is real but booked wrong; if not, some recorded wins never paid and the 5-win lifetime count and whole-book A/E 0.53 (IDEA-104/137) are overstated.
- **test**: Read-only. For each jsonl row with pnl > 0 or a payout: find raw settlement revenue and any sell fills on the same ticker. Classify: paid by settlement, paid by sale (cash-out), or no matching cash. Report dollars in each class and list the no-cash rows.
- **data_needed**: data/real_kalshi_combos.jsonl, raw settlements and fills, exp121/exp123 outputs.
- **success_metric**: The ~$140 gap fully itemized; a corrected win count and A/E for IDEA-104 if any win has no cash.
- **risk**: Low. Unit bugs (cents vs dollars, scalar settlements like A2_strong_soft) may explain part of it; Exp 123 already divided by 100.
- **counterargument**: Probably a units or cash-out booking issue, not fake wins, and the dollars are small next to the $3,672 spend.
- **confidence**: 6/10 cash-outs explain most of it; 3/10 at least one win had no cash
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-164 — Freeze the n_quotes question as a forward look: log quote count with every RFQ and test once after 14 nights
- **hypothesis**: Exp 124 could not separate quote count from NBA c1 / Nov 11 (slope 0.1515, CI includes 0), but the 8+ quote bucket averaged 0.738 after-fee PCT versus 0.422 for 2-4, and barred nights (not usable for picking) showed a positive slope. Leg count cuts quote count (-0.118 per leg). Without a frozen forward log this stays confounded forever.
- **test**: Preregister now: slope of after-fee PCT_best on log(n_quotes) with log_posted and n_legs, night-clustered, family fixed effect; one look after 14 RFQ nights. Needs n_quotes, all quote values, family and n_legs per round in the requote log (extends IDEA-155 capture). Quote-only; no fills required.
- **data_needed**: Requote log fields from IDEA-155 plus n_quotes and all maker quotes per round.
- **success_metric**: Slope CI excludes 0 with family fixed effects at the 14-night look.
- **risk**: RFQs are barred for SL; depends on whoever places RFQs logging the fields.
- **counterargument**: Even the 8+ bucket is below 0.95 after fees, so a real slope may still not produce a +EV ticket. Mostly a logging task.
- **confidence**: 3/10 the slope survives family controls
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)


## Run 49 (2026-12-02 ~12:15 PM PT)
Status updates: IDEA-162 won (Exp 126: true lifetime P&L -$2,864.2937 vs ledger slice -$647.7377; balance <redacted> at 6:02 AM PT). IDEA-163 won (Exp 127: no fake wins; gap is $136.18 of cash-outs). IDEA-164 testing (Exp 128 spec). Learned from Exp 125/129 (scout 143, not ours): regime gating killed; model weight over price ~0.05-0.08, not CI-clear on k_legs.

### IDEA-2026-12-02-165 — Stop paying 2% to deposit: 214 of 245 deposits were charged exactly 2% ($59.00), 31 were free
- **hypothesis**: research/risk/raw_live/deposits.json: 245 applied deposits, $3,263.54 total, $59.00 fees. Every fee-paying deposit (214/214) was charged 2% of the amount; 31 deposits ($312, mostly $10, dated 2024-11-24 to 2026-07-30) had fee 0. All rows show type "debit", so the file does not say which method was free. Our best measured leg edges are a point or two at most, so a guaranteed 2% haircut on every top-up is the cheapest loss to remove.
- **test**: Blaine checks the Kalshi deposit screen for a no-fee method (the 31 free deposits show one existed). Read-only follow-up: Risk & Bankroll tags any future deposit fee in RISK_REPORT.
- **data_needed**: research/risk/raw_live/deposits.json (have).
- **success_metric**: Next deposits show fee_cents 0.
- **risk**: None to the model. A no-fee method may be slower to clear.
- **counterargument**: $59 over two years is small next to -$2,864 lifetime; the free method may have been a promo or no longer offered.
- **confidence**: 9/10 the 2% pattern is real (214/214); unknown whether a free method is still available
- **queued_for**: Blaine (via parent chat; no lab test needed)

### IDEA-2026-12-02-166 — Build on winners: autopsy all 8 lifetime wins (incl. the $197 combo on 2026-03-11) against same-night losers
- **hypothesis**: IDEA-104 counts 8 wins vs 15.039 expected over 703 tickets (A/E 0.532). Exp 127 shows two were big historical payouts (+$197 on KXMVECROSSCATEGORY-S2026208B4DE8568-A31F584BCD9, 2026-03-11; a $200 payout per Exp 126). We study losers constantly but never what the winners had in common (leg count, price bands, sport, same-game links, entry time, posted vs fill multiple). If the wins cluster in one construction, that is the strongest real-money lead we have.
- **test**: Read-only. For each of the 8 wins, pull legs from receipts or Kalshi public market data for the ticker (market-data endpoint only), plus n_legs, leg asks, sport/series, same-game pairs, entry-to-start time, fill multiple. Compare with all losers on the same nights and with the whole book. Descriptive only, no rule adopted; list any feature where wins sit outside the loser 90% range.
- **data_needed**: IDEA-104 / Exp 67 scoreboard, hist_fills, receipts, public market data for leg lookups.
- **success_metric**: A table of all 8 wins with full legs; any shared trait flagged and turned into a frozen forward test only if it also explains A/E across nights.
- **risk**: n=8 wins; any pattern is likely noise. Old wins (2024-2026 H1) were built by different scripts.
- **counterargument**: With 8 wins and 695 losses, almost any feature will look different by chance; this is a hypothesis generator, not evidence. Exp 107 (5-50x autopsy) was inconclusive.
- **confidence**: 2/10 a real shared trait; 8/10 cheap
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-167 — Leg-selection pack for 40-leg, 50x-1000x tickets: choose structure by markup, floors by minutes, distinct games, log correlated pairs
- **hypothesis**: LARGE_PARLAY_EDGE: median after-fee maker PCT is 0.96 at <=10 legs, 0.687 at 11-25, 0.573 at 26-39, 0.407 at 40+; per-leg haircut h 0.9841 compounds to 0.527 at 40 legs vs 0.852 at 10. Exp 61: 28 tickets of 40+ legs, 0 wins; Exp 103 chalk ladders 25-40 legs EV 0.35-0.70. So for a given multiple (100x = avg ask 0.891 at 40 legs, 0.63 at 10), fewer mid-priced legs keep far more of the payout. If 40 legs are wanted anyway: one leg per game, floor lines on starters, and tag correlated same-game pairs so they can be scored.
- **test**: Bet Placer builds each night's big tickets as forced attempts at $1 and tags: n_legs, n_distinct_games, leg band, floor-rule pass/fail, correlated-pair count, posted vs fill multiple. SL scores after >=14 nights, game-clustered CIs; compare after-fee PCT and hit rate by n_legs tier and by floor-rule pass.
- **data_needed**: Receipts with legs files and cal fields (Exp 110/116 spec), real_kalshi_combos.jsonl, Exp 94/109 PCT table.
- **success_metric**: Tier-level EV per $1 CI lower bound >= 0.95 on 14+ nights, or at least a documented PCT and hit-rate gap between structures.
- **risk**: $1 tickets, but all measured structures are below EV 1; this is a tagging plan, not an edge. Floor-line rule is untested as a rule.
- **counterargument**: No pool has a demonstrated h > 1 at any n with measured markup (needs lower h ~1.025 at n=40). Choosing structure cannot fix legs that are 1.6 pts overpriced.
- **confidence**: 3/10 any tier reaches EV 1; 8/10 the <=10-leg structure keeps more payout than 40 legs
- **queued_for**: Bet Placer

### IDEA-2026-12-02-168 — Hit-minus-ask by hours-to-start: do chalk legs bought earlier beat the same legs bought near tip?
- **hypothesis**: Same true probability, different ask: if asks of 0.88-0.995 legs drift up toward tip, buying earlier is cheaper per leg even with no signal. PLAYBOOK says price moves carry no usable signal, which is a different question.
- **test**: Use research/strategy_lab/chalk_capture hourly snaps: for each leg, ask at 16h, 8h, 4h, 1h before start, then settled outcome; per-bucket hit-minus-ask and mean ask change, night-clustered.
- **data_needed**: chalk_capture snaps (partial), settlement via public API.
- **success_metric**: Mean ask rises >=1 pt from 8h to 1h with CI excluding 0 on 14+ nights.
- **risk**: Early entry conflicts with waiting for official injury reports; capture is thin.
- **counterargument**: Discovery happens at the open and later moves may be noise or injury news.
- **confidence**: 3/10
- **queued_for**: Bet Placer


## Run 52 (2026-12-02 ~4:20 PM PT)
Status: IDEA-166 lost (Exp 130 NO_SHARED_TRAIT). Inputs: Exp 130, Exp 131 (NHL pts YES, blindspots), combos 591 (8 Dec 2 placements, unsettled).

### IDEA-2026-12-02-169 — NHL points YES at asks .50-.65: is the hole the 1+ point rung on depth skaters (fan YES bias), and is the NO side priced fairly?
- **hypothesis**: Exp 131: NHL pts YES loses after fee only at asks .50-.65 (n=769, -0.0731 [-0.1117,-0.0310]); .65-.80 is ~0 (n=219, +0.0006). If the hole is the '1+ point' rung on non-top-line / non-PP1 skaters, it is a retail 'my guy gets a point' bias, and the mirror NO at 1-bid may be fair or positive.
- **test**: Read-only on mass_search k_legs.parquet (saturated rows removed). Split NHL pts YES .50-.65 legs by line (1+ vs 2+) and by player tier if available (TOI or season points rank from prior games only). Also compute NO-side r = (1-y) - (1-bid) - fee on the same legs where bid exists. Game-clustered bootstrap, Nov 6-27 primary, Nov 28-29 barred. Fold into Exp 131's frozen Dec 2-9 look; no new look.
- **data_needed**: k_legs.parquet (line, bid, ask, y), prior-game NHL TOI/points if on box.
- **success_metric**: One sub-cell (e.g. 1+ rung, depth skaters) carries most of the shortfall with CI excluding 0 in both halves; NO-side r CI includes or exceeds 0.
- **risk**: Exposed sample (CURRENT 17 look rule: count this as a look). Splitting 769 legs invites noise.
- **counterargument**: The .50-.65 band may simply be where most NHL YES legs sit; splitting it again is a forking path. NO side pays the spread, so a YES loss does not make NO a win.
- **confidence**: 4/10 a clean sub-cell; 2/10 NO side is >= 0 after fee
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-170 — Fee rounding audit at $1 stakes: are real per-fill fees above the 0.07*a*(1-a) the lab uses?
- **hypothesis**: Every lab r uses a continuous 0.07*a*(1-a) fee. If Kalshi rounds fees up per order/fill, a $1 ticket split across fills pays more, so real after-fee results are worse than lab numbers at our stake size.
- **test**: Read-only. From the raw fills the lab already parsed for Exp 123/126 (n=828, buy+fee $3,672.3429), compute actual fee / continuous fee per fill and per order, bucketed by order dollars (<$2, $2-10, >$10) and by combo vs single. Report the extra fee in dollars per $1 staked.
- **data_needed**: Raw fill rows with price, count, fee (already on box from Exp 123/126).
- **success_metric**: Ratio by size bucket with CI; if <$2 ratio > 1.1, switch lab fee model to real rounding and tell Bet Placer to fill in one order.
- **risk**: Combo fills may carry no fee or a different fee schedule; then this is a quick null.
- **counterargument**: At $1 stakes the absolute cents are tiny; even a 30% fee overrun is far smaller than the 1-2 pt leg overpricing.
- **confidence**: 5/10 real fees exceed continuous at <$2; 9/10 cheap
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-171 — Print offset EV on every receipt: ticket EV under frozen family x side x band offsets, beside ask EV (build on IDEA-58 win)
- **hypothesis**: Exp 131: Dec 2 tickets Ab/Bb show EV .909/.821 at ask but .555/.471 with all-family offsets. Ask EV hides known family losses. An offset EV printed pre-place would steer forced attempts away from the worst cells.
- **test**: Use exp131 offsets_frozen.json (or Exp 87 series table) as the one frozen offset map. For every Dec 2+ receipt, compute offset EV and ask EV pre-place (paper). After 14+ nights, A/E by offset-EV tercile, night-clustered.
- **data_needed**: Receipts with legs (data/real_bets, real_kalshi_combos.jsonl legs), frozen offsets file.
- **success_metric**: Top-tercile A/E above bottom with CI excluding 0 on 14+ nights; and offset EV closer to realized than ask EV (log score).
- **risk**: Offsets are from Nov 6-29 only; families outside k_legs get 0 offset. Receipts tooling only, no builder gate yet.
- **counterargument**: All 17 cells but a few are negative, so offset EV will rank tickets mostly by leg count, which ask EV already does.
- **confidence**: 4/10
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-172 — NHL points YES: use the model as a skip filter when model_p is well below ask
- **hypothesis**: Exp 131: NHL pts YES model_p mean .5574 vs hit .5531 vs ask .5920; model_p < ask on 76% of legs. The model looks calibrated where the ask is rich, so legs with model_p - ask << 0 should lose most.
- **test**: On k_legs NHL pts YES (saturated rows removed per CURRENT 18), bin model_p - ask (< -0.05, -0.05..0, > 0); r per bin, game-clustered CI; earlier/later halves. Then one frozen forward look with Exp 131 window.
- **data_needed**: k_legs.parquet model_p, ask, y.
- **success_metric**: Bottom bin r below top bin with CI excluding 0 in both halves.
- **risk**: Exposed sample; model_p may itself be anchored to price.
- **counterargument**: IDEA-58 Part B found model-above-ask legs no better than the rest on NBA; the model may add nothing beyond the band.
- **confidence**: 3/10
- **queued_for**: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d)


## Run 53 (2026-12-02 ~6:25 PM PT)

Status updates: IDEA-169 lost (Exp 134 NULL), IDEA-170 lost (Exp 133 KILL), IDEA-171 testing (Exp 135 printed, grade at 14+ nights), IDEA-23 testing (Exp 132 same-player YY 1.099, YN 0.924). IDEA-172 still no MR reply. No Dec 2 settlements yet (601 combos lines).

### IDEA-2026-12-02-173 — Honest EV for the mandated 50-60 leg safe ticket: add IDEA-59 .90-.99 band offsets to the Exp 135 offset map and print the cost before placing
- **hypothesis**: Exp 43: NBA/NHL prop sides at .90-.99 lose 1.32/1.94/2.07 pts after fee by band. Dec 2 AAa (50 legs, 47 at >=.90) has ask EV .849 (filled payout x product of asks, legs independent) but applying the IDEA-59 band offsets gives .347 on all >=.90 legs (.491 if applied to the 28 NBA/NHL legs only). BBa (60 legs): ask EV .580, offset EV .325 (.444 NBA/NHL only). The standing-order safe ticket loses most of its stake to many small per-leg haircuts, not to correlation (Exp 132: h^n is the larger effect).
- **test**: Paper only. (1) Add the IDEA-59 band offsets (and CBB band offsets from IDEA-66 if comparable) to a copy of the frozen offset map; reprint Exp 135 receipts for AAa/BBa/LLa and every later 50-60 leg ticket. (2) For each such ticket, compare offset EV to the offset EV of the fewest-leg rebuild from the same pool that reaches the same posted multiplier (quote-only, no RFQ placement). (3) After 14+ nights, A/E of these tickets vs ask-EV and offset-EV predictions.
- **data_needed**: data/real_kalshi_combos.jsonl legs, exp43_idea59_results.json, exp131 offsets file, IDEA-66 CBB band table.
- **success_metric**: Offset EV printed on every 50-60 leg receipt; fewest-leg rebuild offset EV above the placed ticket on most nights; later A/E closer to offset EV than ask EV.
- **risk**: IDEA-59 offsets come from one snapshot 2h before tip, Nov 6-30; 87% NO sides; CBB legs not graded at .90-.99. Applying them to CBB is an assumption.
- **counterargument**: Blaine ordered the 50-60 leg ticket; printing its cost changes nothing unless he acts on it. Fewer legs at lower asks may carry bigger per-leg losses (lower bands were not all graded), so the rebuild may not help.
- **confidence**: 7/10 the printed cost is large (offset EV well under ask EV); 4/10 the fewest-leg rebuild beats it
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-174 — NHL points side-swap in forced tickets: when an NHL 1+ point leg at .50-.65 is wanted, take NO on that ticker instead of YES
- **hypothesis**: Exp 134 on the same tickets: YES r -0.0731 vs NO at 1-bid r +0.0135 [-0.0269,+0.0530]. Swap difference is about +0.087 per leg in expectation, and NO at ~.465 adds more multiplier per leg than YES at ~.56. Dec 2 Ab had 5 and Bb 6 NHL pts YES legs; LLa had 15 NHL pts legs.
- **test**: Paper. Freeze the swap rule now. In Exp 131 forward window (Dec 2-9, one look on/after Dec 10 06:00 PT), score paired YES vs NO at 1-bid on every NHL 1+ rung at .50-.65, game-clustered. Also recompute Ab/Bb offset EV with swapped legs (quote-only).
- **data_needed**: k_legs NHL pts with bid/ask/y for Dec 2-9; nhl_box; Dec 2 receipts.
- **success_metric**: NO minus YES r > 0 with CI excluding 0 in the forward window; NO r not below -0.02.
- **risk**: NO 1+ legs on the same team are mildly correlated (Exp 132 NN same team 1.031 [0.962,1.104]) and tied to game unders. Forward window is short (8 nights).
- **counterargument**: The NO edge itself is only ~20% likely real (Exp 134); a swap may just move from -7 pts to about fair, which still loses after combo markup. If NHL legs are optional, dropping them beats swapping.
- **confidence**: 6/10 NO beats YES forward; 2/10 NO is positive
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-175 — NHL linemate YES stacks: does same-line correlation beat the combo quote at .65-.80 where single legs are about fair?
- **hypothesis**: A goal by one linemate often gives a point to the other two. If linemate pairs carry most of the NHL same-team lift and the RFQ maker prices near the product of asks, a 2-3 linemate YES stack at .65-.80 (single r +0.0006 [-0.0656,+0.0629], Exp 131) gains the lift.
- **test**: Paper, exposed sample (counts as a look). Tag linemates from nhl_box (same forward line or PP unit by prior-game TOI, the Exp 134 tier code). Pair lift linemate vs non-linemate same-team, .65-.80 and all bands, game-clustered. Then from RFQ logs, markup of same-team NHL stacks vs cross-game stacks of matched leg count.
- **data_needed**: k_legs NHL pts, data/raw/nhl_box (Oct 7-15 missing), RFQ quote logs with legs.
- **success_metric**: Linemate YY lift LCB > 1.10 and same-team stack markup not higher than cross-game.
- **risk**: Small n (Exp 132 NHL YY same-team 1,728 pairs total); line assignments change nightly.
- **counterargument**: RFQ makers likely price same-game correlation; NHL .50-.65 YES already loses 7 pts, so lift only helps at .65-.80 where n=219.
- **confidence**: 3/10
- **queued_for**: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-176 — One-factor game-script model for long-ticket joint probability (replace the pairwise product, unusable beyond ~25 legs)
- **hypothesis**: Exp 132: pairwise-product model CIs explode past ~25 legs ([0.101, 74.6] at 35-50 legs); direct m-set lift is only measured to m=8. Settled tickets show D 1.469 at >=15 legs (p .14) and 1 all-hit of 51 vs 3.57 expected. A per-game latent factor (pace/margin) with loadings per league x family x side should give tight, calibrated joint p for 50-leg tickets.
- **test**: Fit on k_legs Nov 6-27 (saturated rows removed). Validate on Nov 28-29 barred days and Exp 73 settled tickets: predicted vs observed D and all-hit count; log score of ticket joint p vs independence at ask x h.
- **data_needed**: k_legs.parquet, exp73_idea107_legs.json, real_kalshi_combos.jsonl legs.
- **success_metric**: Better ticket log score than independence on held-out data, and CI width at 35-50 legs under 2x.
- **risk**: Few settled long tickets (13 at >=15 legs); the factor may just restate the haircut.
- **counterargument**: Exp 132 puts 90% on the haircut being the larger effect; a correlation model may not change any build decision.
- **confidence**: 3/10 it changes decisions; 6/10 it beats independence on log score
- **queued_for**: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d)


## Run 54 (2026-12-02 ~8:25 PM PT)

Status updates: IDEA-172 lost (Exp 142), IDEA-173 won (Exp 137, deliverable, figures verified), IDEA-174 testing (Exp 138 frozen spec, look Dec 10), IDEA-175 lost (Exp 139). Dec 2: 16 forced tickets settled NO (combos rows 602-617, stake $16.8357).

### IDEA-2026-12-02-177 — Spread-tight gate for .85-.99 legs in forced tickets (ask-bid <= 0.02 at quote time)
- Hypothesis: Exp 140: NBA props NO ask .85-.99 tight(<=0.02) r -0.60 vs wide -3.80, diff +3.21 [+1.95,+4.50] primary, early +4.19 [+2.45,+5.84], late +1.89 [-0.08,+3.91], Nov 30 +6.23; NBA periods NO .85-.99 diff +2.63 [+0.64,+4.46]. Exp 136: NO 3pm+pts with spread<=0.03 r -0.93 vs -1.65 all. On a 30-60 leg ticket, ~3 pts per leg compounds: 0.962^40 (wide, r -3.80) is about 0.21 vs 0.994^40 (tight, r -0.60) about 0.79 (arithmetic, independence).
- Test: (1) Retro, no RFQs: for each Dec 2 receipt (AAa, BBa, LLa etc.) and Exp 73 legs, join quote-time bid/ask, count wide legs, print EV at the Exp 140 tight/wide r. (2) Freeze the gate on paper and score tight-only vs as-built forced tickets for 14+ nights (IDEA-56).
- Data: Quote-time yes_bid/yes_ask per leg (placed_*.json / snapshots), Exp 140 grid cells, leg_selection_grid_data.
- Success: Forward 14+ nights: tight-only legs .85-.99 diff vs wide > 0 with CI excluding 0 in both halves; receipts show >= 1 pt per leg average saving.
- Risk: Pool shrinks; forced 50-60 leg tickets may not fill, pushing builders to lower-ask legs that carry their own cost.
- Counterargument: Tight legs are still negative (-0.60); this cuts a cost, it does not create an edge. Late slice CI touches 0 and barred Nov 28-29 was -0.94.
- Confidence: MODERATE that the cost cut is real (consistent early/late/Nov 30); HIGH that it is not a positive edge.
- Dedupe: No idea, playbook or scout line on a quote-time ask-bid gate (grep). IDEA-62 measured CBB vs NBA width; IDEA-134 is DNP. Builds on Exp 140 finding (2).
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-178 — Rank legs by value lost per unit of log-multiplier, not by hit rate, when building to a target payout
- Hypothesis: A forced ticket buys ln(target multiplier). Each leg contributes ln(1/ask) of multiplier and costs -ln(1+r) of value. Using SL numbers: NBA NO 3pm .85-.99 (r -1.89 pts, mean ask .9325) loses 0.273 per unit of log-multiplier; NBA NO 3pm+pts .85-.99 0.211; NBA NO pts 0.140; NHL pts YES .50-.65 (r -7.31 pts, ask .5605) 0.131. So the chalk we stack to feel safe is up to ~2x more expensive per unit of payout than the coinflip leg we avoid. Matches Exp 137: the fewest-leg rebuild (no .90+ legs) kept ask EV ~1.0 vs 0.49/0.44 offset-adjusted.
- Test: Build a table from Exp 43, 131, 134, 136 and the Exp 140/141 grid: every family x side x ask band with n_days >= 14, r with CI, and cost per log-multiplier with CI (bootstrap). Then re-solve each Dec 2 forced ticket at its posted multiplier minimizing total cost (greedy or ILP, same uniqueness rules), quote-only, and print ask EV, offset EV and leg count vs placed.
- Data: Existing graded cells (r, mean ask, n_days, CI), Dec 2 pools (pool.json, snap 2026-12-02_T1545.json), build3 rules.
- Success: Table published; rebuilt tickets show offset EV at least 0.15 higher than placed on most Dec 2 receipts; then a 14-night paper forward comparison.
- Risk: Bands with few nights get noisy r; ranking can chase noise. Lower-ask legs raise variance and need correlation handling (Exp 132).
- Counterargument: Every cell is negative, so this only picks the least-bad way to lose; cost estimates for some bands are wide (NHL YES CI [-11.27,-3.17] pts). NHL NO at 1-bid has the best number but its CI includes 0 and its NO ask must come from 1-bid, not 1-YES ask.
- Confidence: HIGH on the arithmetic; MODERATE that rankings are stable out of sample.
- Dedupe: IDEA-167 picks a leg-selection pack by average ask; IDEA-53 pins E[misses] by payout. Neither ranks families by -ln(1+r)/ln(1/ask). No grep hits for log-multiplier/cost per.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-179 — Scalar-settlement (DNP) risk score from official injury reports: which legs end scalar, and what does that cost per ticket?
- Hypothesis: Most scalar settlements come from players listed Questionable/GTD or with volatile minutes at quote time; a pre-lock risk score could drop them and recover part of the -7.09 r on those legs.
- Test: Join Exp 136 legs to the parsed official NBA injury PDFs (research/ideas/data_dig, 41 days) and box minutes; logistic model P(scalar) on status at S-2h, prior-game minutes, B2B. Report share of scalar legs captured by top-decile risk and the r of legs a gate would drop.
- Data: Exp 136 leg file with settlement value, data_dig injury PDF parse (13,500 rows, parser imperfect), nba_box minutes.
- Success: Top-decile risk captures >= 50% of scalar legs and dropping them improves r by > 0.3 pts per leg with CI excluding 0.
- Risk: Injury parse is imperfect; scalar events are rare (194), so the model is thin.
- Counterargument: 3.9% of legs times ~6.6 pp is only ~0.26 pp per leg on average, small next to the 1.5-2 pt chalk cost; IDEA-134 says scalar is roughly a refund.
- Confidence: LOW-MODERATE.
- Dedupe: IDEA-134 (won) found void/DNP legs refund near the ask minus a few cents. Exp 136 now shows 194 of 5,008 NO 3pm+pts legs (3.9%) settled scalar and hit 85.9% vs ask 92.6% (r -7.09). The Dec 2 6:30 PM standing order covers new Outs only, not Questionable/GTD.
- Queued for: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d)

### IDEA-2026-12-02-180 — Dec 2 forced batch post-mortem: legs missed per ticket vs expected misses at ask and at band-offset prices
- Hypothesis: If misses per ticket run well above E[misses] at offset-adjusted prices, the joint/offset model still underprices risk on long tickets; if near E, the losses are just the expected cost.
- Test: Per ticket, count legs that lost from settled market results; compute E[misses] at ask, at Exp 43 offsets, and at the Exp 132 correlation. Report observed minus expected and how many tickets missed by 1-2 legs.
- Data: Dec 2 placed_*.json receipts, leg market results, Exp 43 band offsets.
- Success: Printed table for all 16 tickets; flag if mean observed-minus-expected misses > 1 leg.
- Risk: One night, correlated legs; descriptive only (IDEA-56).
- Counterargument: One slate cannot calibrate anything; this is a sanity check, not a test.
- Confidence: LOW (diagnostic).
- Dedupe: Extends IDEA-53 (E[misses] pinned by payout) and IDEA-45 (one-miss). New input: 16 Dec 2 forced high-payout tickets settled NO between 2026-12-03T02:26Z and 03:54Z (6:26-7:54 PM PT), combos rows 602-617, stake sum $16.8357.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)



## Run 55 (2026-12-02 ~10:15 PM PT)

Status updates: IDEA-177 testing (Exp 143 frozen forward spec), IDEA-178 inconclusive (table published, chalk costliest confirmed, re-solve +0.07 not +0.15), IDEA-180 testing (observed misses not computable offline). Last two Dec 2 forced tickets (C3NKZCER7 16 legs, MXN4FWPPZ 51 legs) settled NO 2026-12-03T04:32Z/04:38Z; Dec 2 forced batch 18 of 18 lost. New standing order 10:01 PM PT: model p >= 0.80 per leg, daily 50x-1000x ladder.

Sent 10:14 PM PT: IDEA-181 (priority) and IDEA-183 (low) to Strategy Lab; IDEA-182 (priority) to Model Researcher. Paper only, no RFQs, no live-builder change.

### IDEA-2026-12-02-181 — Test Blaine 10:01 PM rule directly: do legs with model_p >= 0.80 but ask .70-.85 beat their ask?
- Hypothesis: Standing order Dec 2 10:01 PM PT: every leg needs calibrated model p >= 0.80 regardless of Kalshi price (75% is fine). If the model adds information, legs where model_p - ask >= 0.05 in ask .70-.85 should have higher fee-adj r than other legs in the same band. Prior evidence leans no: Exp 142 HIGH-LOW +1.76 [-6.52,+10.10]; Exp 136 model-covered NO 3pm+pts r -3.15 [-5.36,-1.11], worse than the public universe.
- Test: k_legs Nov 6-27 (saturated rows excluded), ask .70-.85, both sides, by league x family: r for (model_p >= 0.80) vs (model_p < 0.80), game-clustered bootstrap; early/late halves; barred Nov 28-29 shown only. Also cost per log-multiplier of the rule-compliant set vs the band.
- Data: research/mass_search/data/k_legs.parquet (model_p, ask, settle), Exp 143 cost table.
- Success: Rule-compliant legs beat same-band others by > 1 pt with CI excluding 0 in both halves; else report the rule as a no-edge constraint.
- Risk: Model p near 0.80 may be miscalibrated (see IDEA-182), so the filter could select noise or saturation artifacts (IDEA-125).
- Counterargument: Every model-vs-ask test so far (IDEA-58, 61, 172) found no reliable model edge over the price; a floor on model p alone may just pick legs the model overrates.
- Confidence: LOW that the rule adds edge; HIGH that the test is cheap and decisive enough to report.
- Dedupe: IDEA-58 (fade: model-above-ask legs no worse than rest), Exp 142 (NHL pts model as skip filter, not supported) and IDEA-31 (market blend, lost) touch model-vs-ask. None tests the new standing rule band: model >= 0.80, Kalshi .70-.85.
- Sent: 10:14 PM PT to Strategy Lab (priority true).
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-182 — Reliability of model_p in the 0.75-0.95 range by league x family x side (is "80% from our model" really 80%?)
- Hypothesis: The new rule trusts model_p >= 0.80. If observed hit rates in model_p 0.80-0.85 / 0.85-0.90 / 0.90-0.95 bins run below the bin mean (overconfidence), the floor lets in legs that are really ~75%.
- Test: k_legs Nov 6-27 plus forward Nov 30+: reliability bins by league x family x side; hit vs mean model_p, ECE, and same for ask in the same bins; game-clustered CIs. Report per-cell shrink factor needed to make model_p 0.80 mean 0.80.
- Data: k_legs.parquet, settled forward legs.
- Success: Published table; any cell with hit < model_p by > 3 pts and CI excluding 0 gets a shrink before the 80% gate.
- Risk: Thin cells per league x family; forward window short (IDEA-56).
- Counterargument: Exp 131 NHL pts model_p .5574 vs hit .5531 was well calibrated mid-range, so the high range may be fine too.
- Confidence: MODERATE that some cells are overconfident at 0.80+.
- Dedupe: IDEA-125 (won) capped saturated model_p = 1.000; IDEA-59 graded the 0.90-0.99 ask set (market side). No reliability table for model_p 0.75-0.95, which the 10:01 PM rule now depends on.
- Sent: 10:14 PM PT to Model Researcher (priority true).
- Queued for: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d)

### IDEA-2026-12-02-183 — Paper only, conflicts with the 80% rule: price a 1000x ticket from ~4 long-shot legs vs ~31 legs at 0.80 using the Exp 143 cost table
- Hypothesis: At equal target 1000x, legs needed: ~31.0 at 0.80, ~42.5 at 0.85, ~4 at 0.18. With band-average costs from Exp 143 (NBA .65-.85 0.084; .05-.30 0.016), value retained is about exp(-0.084*6.91)=0.56 vs exp(-0.016*6.91)=0.90, independent legs. So the floor may cost roughly a third of ticket value at 1000x.
- Test: From the Exp 143 table and Dec 2 pools, quote-only: for each ladder rung 50x-1000x, cheapest-cost construction under (a) 80% model floor and (b) no floor; print EV, leg count, P(win). No RFQ, no placement.
- Data: exp143_idea178_cost_table.csv, Dec 2 pool.json blobs, k_legs model_p.
- Success: Printed comparison table so Blaine can see the cost of the floor in dollars per $1 ticket.
- Risk: Long-shot cells are thin and the per-leg fee in r overstates coinflip/long-shot cost differently than a combo pays; maker quotes on few-leg long-shot combos unknown.
- Counterargument: Blaine wants many-leg high-hit tickets by explicit order; P(win) is ~0.1% either way, and long-shot r CIs are wide. This is information for Blaine, not a recommendation to break the rule.
- Confidence: MODERATE on the direction; LOW on the size.
- Dedupe: IDEA-178 built the cost metric; Exp 143 found .05-.30 legs cheapest (NBA 0.016, NHL 0.011 per log-mult) and chalk dearest. Not proposed as a build rule: Blaine set an 80% model floor at 10:01 PM; this only quantifies what the floor costs.
- Sent: 10:14 PM PT to Strategy Lab (low priority, same message as IDEA-181).
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)


## Run 56 (2026-12-02 ~10:55 PM PT): deepest corners (structure) + variants

File: research/ideas/deepest_corners_2026-12-02.md. Pre-checks: research/ideas/run56_precheck/. Outbox: OUTBOX_2026-12-02_run56_deepest.md (NOT SENT). Paper only.

Status updates: IDEA-181 scored (no-edge constraint, verified); IDEA-182 done (published, verified); IDEA-183 delivered (two summary mismatches: 14:50 pool .743 outside .68-.71; 17:16 pool feasible at 250x/500x under floor); IDEA-180 testing (78 vs 85.7 expected misses, one day TOO SHORT).

### IDEA-2026-12-02-184 — Full-ticket honest EV per REAL rung = fill share(posted) x fee-free product(hit/ask) x combo fee, for Blaine's daily ladder
- Hypothesis: Maker fill share depends on posted multiple only: 36 receipts log(fill/posted)=0.768-0.220 log(posted); 190 RFQs slope -0.260 [-0.383,-0.146], per-leg +0.0018 [-0.0052,+0.0085]. Real 1000x needs ~2,631x posted (fill 0.38); with Exp 145 pass-arm hit/ask 0.9877 per leg, EV per $1 before combo fee: 50x 0.70, 100x 0.55, 250x 0.39, 500x 0.31, 750x 0.27, 1000x 0.24; six-rung ladder ~$2.46 back per $6.
- Test: Fit fill share on log posted with leave-one-session-out (36 fills + Exp 94 rounds), after-fee version; per real rung and construction print posted needed, legs, fill share, fee-free leg factor (Exp 143/145 cells), P(win), EV; attach to receipts.
- Data: HAVE: data/real_kalshi_combos.jsonl (36 rows filled_pct_of_posted+posted_mult), exp94_rfq_quotes_results.json, exp145 results; pre-check research/ideas/run56_precheck/ladder_maker_tax.json
- Success: Frozen per-rung EV table, LOSO error < 0.10 on log fill share, printed on every receipt.
- Risk: 36 fills over 4 nights (TOO SHORT); session residuals x0.60 to x1.26.
- Counterargument: Bookkeeping, not edge; cannot make money, only stops overstating big rungs.
- Confidence: HIGH that maker factor at real 1000x < 0.5; MODERATE on 0.38.
- Dedupe: C1.7, Exp 94 (required joint lift), Exp 114/IDEA-151 (only log posted), IDEA-171. New: real-payout units, combined with Exp 145 leg factor, daily-ladder dollars. Conflicts with the 10:01 PM ladder order (info only).
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-185 — Pair-pack long tickets: exactly two same-direction legs per player from different families (NN/YY), never YN; maker does not charge for it
- Hypothesis: Exp 132 NBA same-player joint/ask-product NN 1.060 (37,400 pairs), YY 1.053, YN 0.887 (ask .50-.94, Nov 6-27). Maker blind: same-player pairs per leg coef on log fill share +0.198 [-0.506,+1.599] after log posted (190 RFQs). Same-team different players no lift (B2 m=2 1.003, m=6 0.912). Pre-check k_legs NBA Nov 6-27, 17 days, day bootstrap: 18-leg NO .75-.94, 9 pairs: all-hit/ask-product 1.018 [0.768,1.290] vs 18 different players 0.669 [0.401,0.975]; .80-.94: 1.015 [0.723,1.369] vs 0.452 [0.251,0.694]; 10-leg NO 0.978 vs 0.789; 10-leg YES 0.953 vs 0.886.
- Test: SL reruns with game-clustered bootstrap, ask-matched arms, late window Nov 17-27 (TOO SHORT label), family x side x band, 3-15 pairs; put on idea 184 real-rung table; forward-freeze from Dec 3 for 14 nights.
- Data: HAVE backtest: research/mass_search/data/k_legs.parquet, exp132_samegame_corr_results.json, run56_precheck/pair_pack_sim.py. Forward graded snapshots with model_p: NO yet.
- Success: Pair-packed ratio >= 1.10 with game-clustered LCB > 1.0 on late window, and pair-minus-single gap > 0 on 14 forward nights.
- Risk: Exposed sample; same-game blowout co-fail (blowflag NN 1.005); maker may adapt; pool limited to players with two families in band.
- Counterargument: Realized ratio ~1.0 not 1.1; may only remove per-leg shortfall; at 250x+ maker factor 0.38-0.56 still dominates.
- Confidence: MODERATE (55%) beats one-per-player OOS; LOW (20%) clears maker tax above 50x.
- Dedupe: IDEA-023 (testing, correlation density), Exp 132, IDEA-140 (lost YN), 133 (lost same-game). New: maker-side blindness check, ticket-level pre-check in ask-product units, 2-per-player rule tied to real-rung EV.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-186 — Same-night rolled chain: buy the big multiple as 2-3 short tickets across start windows instead of one long ticket
- Hypothesis: Exp 94 after-fee fill share <50x posted: train 0.93, holdout 0.977; 1000-2500x: 0.352 / 0.216. Three ~10x stages keep ~0.86 of payout vs ~0.38 for one real 1000x (idea 184). Same legs, same P(win); per-stage fee 0.07(1-P) of stake (~6.3% at P 0.1) vs ~7% once.
- Test: From Dec 1-2 pool snapshots/schedules count nights with 2-3 windows >= 2.5 h apart; price chain vs single with the idea-184 curve and Exp 145 cells; measure combo settlement lag from settled_time.
- Data: HAVE: pool snapshots, combos settled_time, Exp 94.
- Success: Chain EV / single EV >= 1.5 at real 250x+ on >= 50% of last 14 slates, settlement lag < window gap on 90% of nights.
- Risk: Settlement lag; one window's slate per stage; stage-2 partial fills.
- Counterargument: IDEA-026 scored lost; Exp 7 staged median 0.92; conflicts with one-$1-ticket-per-rung order.
- Confidence: MODERATE (60%) the maker-tax saving is > 1.5x at 1000x; LOW on feasibility per night.
- Dedupe: IDEA-026 (lost), 141 (sent, across nights), 008. New: same-night windows sized with tonight's fill curve. Conflict flag with 10:01 PM ladder order.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-187 — Grok bet 1 reframed: maker is blind to leg family, so rank combo legs on fee-free hit/ask (no single-leg fee inside a combo), not on r
- Hypothesis: Per-family maker coefficients unstable (157/190 RFQs from Nov 29) and per-leg term ~0 at fixed posted; Exp 143/145 ILP uses r with leg fee (posted-1000x no-floor retained 0.68-0.74 vs fee-free 0.82-0.91). Reliability >=.80 cells hit-minus-ask: NBA pts YES +0.69, 3PM YES +0.30, reb NO +0.21, NHL pts NO +0.48 (CIs span 0); PRA and 3PM NO below ask.
- Test: MR adds fee-free hit/ask (and same-player pair cells) to the reliability table by family x side x band; SL reruns Exp 143 cost table and Exp 145 ILP on fee-free hit/ask.
- Data: HAVE: k_legs, reliability results.csv, Exp 143/145 scripts.
- Success: Fee-free ILP picks a different mix in >= 3 of 7 Dec 2 pools with leg factor >= +0.03 at posted 250x+.
- Risk: Still leg selection on an exposed sample; Exp 143 2/345 cells CI>0, both negative forward.
- Counterargument: Every family within ~1 pt of ask; moves leg factor a few percent vs maker factor 0.38-0.47. Cost cut, not edge.
- Confidence: HIGH fee-free is the right combo metric; LOW any family truly > 1.
- Dedupe: IDEA-012, 020, 151 (lost), 152, 178. New: dropping leg fee from combo cost table; maker-blindness evidence.
- Queued for: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d)

### IDEA-2026-12-02-188 — Grok bet 2: combo quotes lag leg moves; re-RFQ identical legs when posted multiple just jumped
- Hypothesis: Requote log: 33 identical-leg requote pairs within 0-12.9 min (median 4.0): later vs earlier 10 better/12 equal/11 worse, median 1.000; max/min median 1.10 (11/33 >= 1.10). 14 pairs where posted moved x0.976-x1.150 in 1.1-6.8 min: quote flat in 6/14, same direction in 5 of other 8.
- Test: Regress log(quote ratio) on log(posted ratio) across identical-leg requotes with per-leg asks (IDEA-155 fields); simulate 'requote after posted fell 5%+'.
- Data: PARTIAL: n=14 offline in research/bankroll_scaling/safe_leg_requote_log.jsonl; more needs RFQ-cleared agent.
- Success: Elasticity < 0.5 with CI below 1 over 50+ pairs; simulated rule gain > 5% fill share.
- Risk: Leg moves are information (injury news) - adverse selection.
- Counterargument: Flat quotes look like tick quantization plus noise; 10/12/11 says requoting is a coin flip.
- Confidence: LOW (25%).
- Dedupe: IDEA-002/130 (inconclusive), 154 (parked), 054. New: identical-leg pairs with posted moves as a direct stickiness test.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-189 — Quote-quality gate: skip quotes below 0.75x the posted-based fill curve and re-RFQ later
- Hypothesis: Session mean residuals on 36 fills range x0.60 (Nov 29 noon) to x1.26 (Nov 29 1 AM NFL); Dec 2 18 fills x1.02. If session quality persists, waiting beats a bad session.
- Test: Residual vs session, hour, sport mix, n_quotes, slate size on 190 RFQs + 36 fills; simulate accept-if-residual > -0.29.
- Data: HAVE quotes; counterfactual later quote only where we re-RFQ'd.
- Success: Mean fill share +10% while skipping <= 30% of tickets, leave-one-session-out.
- Risk: 8 sessions; Exp 114 hours_to_first null.
- Counterargument: IDEA-130 leaned dead 70%; only useful if bad sessions are predictable.
- Confidence: LOW-MODERATE.
- Dedupe: 130, 135, 151, 164. New: gate relative to posted-based curve.
- Queued for: not queued

### IDEA-2026-12-02-190 — Kill-list: covering tickets (split leg YES in one, NO in another; many tickets over outcomes) lose to the core ticket under a concave maker
- Hypothesis: Fill share slope -0.22 on log posted: splitting at p=.5 puts each ticket at 2x posted and 2^-0.22=0.86 of the core's share; covered outcome returns the core payout; plus two fees.
- Test: Arithmetic on idea-184 curve with CI; check on nested-pair quotes.
- Data: HAVE.
- Success: Cover/core < 1 for all p in .1-.9; close the family.
- Risk: None (kill test).
- Counterargument: Only a one-sided maker mispricing (PCT>1) could save it: 17/190 RFQs raw, Exp 120 after-fee 2/65.
- Confidence: HIGH that covering is negative.
- Dedupe: IDEA-139 (lost), 021, 140. New: general cover arithmetic under concave maker.
- Queued for: not queued

### IDEA-2026-12-02-191 — Filler legs are taxed ~12%: nested +1-leg RFQ pairs answer IDEA-001
- Hypothesis: 90 pairs (set B = A + 1 leg): quote ratio / posted ratio median 0.879; added-leg price median 0.760; 11/90 gained more than the leg's price, 2/90 by > 10%; top cases are tick jumps (769x->1250x). Curve predicts ~0.94.
- Test: SL confirms on Exp 31 pairs + these 90, split by added-leg band (.90+ vs other); score IDEA-001.
- Data: HAVE: requote log (all 90 pairs Nov 29 sessions); run56_precheck/nested_pairs.json.
- Success: IDEA-001 scored against its bar.
- Risk: One night; ticker-only matching.
- Counterargument: Confirms what Exp 114 implies.
- Confidence: MODERATE.
- Dedupe: IDEA-001 (testing), 030/054. Test of IDEA-001, not a new hypothesis.
- Queued for: not queued

### IDEA-2026-12-02-192 — Tick-boundary targeting: aim posted so sub-0.2c quotes round in our favour
- Hypothesis: Near 0.001 one tick is 8-10% of payout; nested outliers x1.43, x1.19 are tick jumps.
- Test: On 190 RFQs, quote yes price vs posted near tick boundaries.
- Data: HAVE (weak identification).
- Success: Posted-to-tick rule +5% median fill share on held-out sessions.
- Risk: Noise.
- Counterargument: IDEA-054: flat one-tick credit not supported.
- Confidence: LOW (15%).
- Dedupe: IDEA-030 (lost), 054 (inconclusive). New: posted target framing.
- Queued for: not queued

### IDEA-2026-12-02-193 — Live in-game combos: both live fills sat far above the fill curve (x2.03, x1.50)
- Hypothesis: Nov 29 live500x posted 759.7 fill 1.012; live40plus posted 2461 fill 0.581; residuals x2.03, x1.50. n=2.
- Test: Live vs pregame fill residual on combos in_game rows + 12 nov29_live* RFQs; leg outcome vs ask at fill.
- Data: THIN (2 fills, ~12 RFQs, one night).
- Success: Live residual > +0.3 log with CI > 0 on 10+ fills over 5+ nights.
- Risk: In-play legs lost before (IDEA-116); clock-blind live model (IDEA-045).
- Counterargument: Two fills on one night; may price information we lack.
- Confidence: LOW.
- Dedupe: IDEA-047 (testing), 116, 128. New: fill-curve residual as metric.
- Queued for: not queued

### IDEA-2026-12-02-194 — Game-script stacks: team total NO + that team's top two scorers' points NO (and mirror YES)
- Hypothesis: Same-team multi-player sets show no lift, but a team total and its scorers share one cause; the maker does not charge for dependence.
- Test: Join NBA team-total results to same-team player points NO; joint hit / ask product.
- Data: PARTIAL: k_legs has no NBA team totals; Dec 2 snapshot (371 markets) is one day.
- Success: Triple lift >= 1.10 vs ask product, CI > 1, 14+ days.
- Risk: Team totals are game lines (Exp 73 losses).
- Counterargument: Ladders coherent (C3.8); may be priced.
- Confidence: LOW-MODERATE.
- Dedupe: IDEA-009, 094, 095, 100, 133. New: specific team-total + own-scorer NN triple.
- Queued for: not queued

### IDEA-2026-12-02-195 — Sell timing: cash out when combo YES bid beats fair value of remaining legs; front-load risky legs
- Hypothesis: Once early legs hit, the remaining joint is short and fairly priced by singles; a stale or generous bid lets us lock value. Ledger has 8 close rows but no bid history.
- Test: Paper watcher: combo bid snapshot every 10 min on open tickets plus single-leg asks (read-only market data).
- Data: NO (bid series do not exist).
- Success: bid/fair(remaining) > 1.05 on >= 20% of snapshots over 14 nights.
- Risk: Survivorship (Exp 74).
- Counterargument: IDEA-126 parked for this missing data.
- Confidence: LOW.
- Dedupe: IDEA-006, 008, 099, 108, 126. New: tying sell timing to front-loaded order.
- Queued for: not queued

### IDEA-2026-12-02-196 — Settlement quirks: price GTD/Questionable legs as P(scalar) x (fair - ask); a cheap refund, never an edge
- Hypothesis: Product-of-values on void legs verified (IDEA-134); Exp 136 leak ~0.26 pp per leg; Dec 2 had 3 scalar ticket-legs (one Towns AST leg on 3 Cb tickets).
- Test: Scalar outcomes per injury tag at quote time; expected cost per leg by tag.
- Data: PARTIAL (Exp 136/143 graded sides; k_legs injury).
- Success: Per-tag cost table; drop tags costing > 1 pp per leg.
- Risk: Tiny stakes: void rate 0.55% vs pool 3.43%.
- Counterargument: Mostly closes angle (c).
- Confidence: HIGH it is not an edge.
- Dedupe: IDEA-007, 134, 136, 179. Mostly restatement with a cost framing.
- Queued for: not queued

### IDEA-2026-12-02-197 — Be the maker on combos: can retail answer RFQs or rest MVE combo bids? Only way to collect the ~0.22 log-mult tax
- Hypothesis: Maker keeps ~53-62% of payout at real 500-1000x (idea 184). If retail can quote, the tax is the prize minus adverse selection.
- Test: Read-only Kalshi API docs on quote creation and MVE limit orders; no quotes, no RFQs, no orders. Then paper adverse-selection estimate from Exp 94 A/E.
- Data: NO (docs only).
- Success: Yes/no on access; if yes, paper adverse-selection estimate.
- Risk: Account rules, capital, toxic flow.
- Counterargument: IDEA-027/137 closed as unmeasurable; makers may need institutional access.
- Confidence: UNKNOWN access; LOW profit.
- Dedupe: IDEA-016, 027, 033, 137. New: sizing the prize with tonight's curve.
- Queued for: not queued

### IDEA-2026-12-02-198 — Cross-category legs: add near-certain non-sports legs (weather, economics) to MVECROSSCATEGORY combos if fee-free hit/ask > 1
- Hypothesis: Maker prices posted only, so any leg with hit/ask > 1 helps; low-frequency series may be less efficient (C1.3).
- Test: None offline; needs settled candle histories for candidate series.
- Data: NO.
- Success: A series with fee-free hit/ask >= 1.01, CI > 1, 100+ settled markets.
- Risk: Combos may not allow those series; liquidity.
- Counterargument: Deep NO 90-98c refuted (C1.5); near-certain legs add little multiple.
- Confidence: LOW.
- Dedupe: None found for non-sports legs; C1.3 relates.
- Queued for: not queued

### IDEA-2026-12-02-199 — Variant of 180: nightly cumulative forced-ticket leg-miss ledger (Dec 1 batch added, then every night) until n_days >= 14
- Hypothesis: Exp 145 part 3 found Dec 2 forced legs missed less than ask implied (78 vs 85.7) on 1 day; one day is TOO SHORT; adding nights tells whether forced-batch legs are fair or not.
- Test: Run exp145_idea180_dec02_legs.py logic per night on settled forced tickets (Dec 1 T1a-T3a, H50-H250b first): observed vs expected misses at ask/Exp 43/grid, unique-leg z, cumulative with n_days label.
- Data: PARTIAL: Dec 2 snapshot exists; Dec 1 leg results need a public GET by an authorized run.
- Success: Cumulative unique-leg r CI after 14 nights; flag if observed misses exceed ask-expected by z > 2.
- Risk: Selected legs only.
- Counterargument: Legs were fine on Dec 2; may just confirm fair legs.
- Confidence: MODERATE on usefulness.
- Dedupe: IDEA-046, 053, 180. New: cumulative nightly ledger with n_days counter.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-200 — Variant of 181/182: rerun the in-band floor test with family-specific honest floors (3PM NO 0.852, PRA excluded, assists NO 0.831, others 0.80-0.815)
- Hypothesis: Exp 145 found the flat 0.80 floor adds no EV; MR shrink_factors.csv says the flat floor is dishonest on PRA and 3PM NO. An honest floor may still add nothing, but it removes known overconfident legs.
- Test: exp145_idea181_floor_in_band.py with cal replaced by shrink-adjusted p (p_adj=(hit/mean_p)*model_p per cell, fit on early half, scored on late half).
- Data: HAVE: k_legs, reliability shrink_factors.csv.
- Success: Honest-floor pass arm r minus fail arm > +1c with CI > 0 on late half; else confirm no-edge.
- Risk: Shrink fitted on exposed data.
- Counterargument: Exp 145 diff +0.35 [-1.5,+2.1]; likely still nothing.
- Confidence: LOW.
- Dedupe: IDEA-181, 182. New: family floors instead of flat 0.80.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-201 — Variant of Blaine 6:10 PM order + 182: are NO legs on HIGH alt rungs (top third of a ladder) at ask .85-.99 fairer than NO on low rungs?
- Hypothesis: Blaine names NO on high basketball alt lines as core blocks; reliability shows NO 0.90-0.95 bins least reliable on points/rebounds/threes. Rung position may separate the good and bad NO legs.
- Test: k_legs NBA NO ask .85-.99, split by rung_rank/n_rungs (top third vs rest), fee-free hit/ask and r, game-clustered, early/late.
- Data: HAVE: k_legs rung_rank, n_rungs, ask, y.
- Success: Top-third NO hit/ask >= 1.00 with LCB > 0.99 in both halves.
- Risk: Rung position correlates with player role.
- Counterargument: Exp 143 NBA NO .85-.99 cost 0.24 already bad.
- Confidence: LOW-MODERATE.
- Dedupe: IDEA-019, 032, 083, Exp 136. New: rung-position split within the NO .85-.99 band.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-202 — Variant of 183: redo the Exp 145 floor-cost table at REAL payout rungs (posted ~56/137/444/1081/1819/2631) with the fill curve applied
- Hypothesis: Exp 145 rungs are posted multiples; real 1000x needs ~2,631x posted (fill 0.38). Leg counts and feasibility at real rungs are much worse than the table shows.
- Test: exp145_idea183_floor_cost.py with rung targets replaced by posted-equivalents of real 50-1000x and EV = fill(posted) x fee-free leg factor.
- Data: HAVE: exp145 pools, run56_precheck/ladder_maker_tax.json.
- Success: Printed table: legs, feasibility, EV per real rung under floor/no floor/pair-packed.
- Risk: Fill curve thin (36 fills).
- Counterargument: Information only.
- Confidence: HIGH on direction.
- Dedupe: IDEA-183, 184. New: real-payout rungs.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-203 — Variant of 185: YES same-player pairs at ask .55-.75 (fewer legs for the same posted)
- Hypothesis: Exp 132 YY lift 1.053 vs ask product; mid-price YES pairs reach a posted target with about half the legs of .85 NO pairs, so fewer pairs are needed and blowout co-fail exposure is lower.
- Test: pair_pack_sim.py with side yes, ask .55-.75, 3-8 pairs; game-clustered bootstrap; compare to one-per-player.
- Data: HAVE: k_legs.
- Success: Pair-packed ratio >= 1.05 with LCB > 1 on late half.
- Risk: Exp 145 .55-.70 cells r -3.6c; mid YES legs weak.
- Counterargument: 10-leg YES .75-.94 pre-check 0.953 vs 0.886 only.
- Confidence: LOW-MODERATE.
- Dedupe: IDEA-023, 185. New: mid-band YES pair shape.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-204 — Variant of 185: same-player NNN triples (points NO + rebounds NO + assists NO, no PRA)
- Hypothesis: If pairs lift 1.06, a triple on one player may lift more (one minutes shock drives all three), at the cost of one injury killing three legs.
- Test: k_legs NBA: triples of distinct families same player, ask .75-.94; triple joint / ask product; game-clustered CI; scalar risk noted.
- Data: HAVE: k_legs.
- Success: Triple ratio >= 1.10 with LCB > 1.
- Risk: Minutes shock = single point of failure; void risk triples.
- Counterargument: Same-team sets m>=6 lift 0.912.
- Confidence: LOW-MODERATE.
- Dedupe: IDEA-023, 185, Exp 132 B2. New: triple shape.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-205 — Variant of 177 for combos: does mean leg spread (ask-bid) at RFQ time predict the fill-curve residual?
- Hypothesis: If makers quote wide-spread legs off the mid, tickets of tight legs should fill above the curve.
- Test: Join Dec 2 rfq_variant legs (bid, ask) to the 18 Dec 2 fills by tag; regress residual on mean spread and share of spread > 0.02.
- Data: HAVE but thin: safe_leg_requote_log.jsonl dec02_hp_forced rows (legs with bid/ask), combos fills.
- Success: Slope with CI excluding 0; TOO SHORT label (1 day).
- Risk: n=18, one night.
- Counterargument: Makers price posted only (Exp 114).
- Confidence: LOW.
- Dedupe: IDEA-177, 013. New: spread vs maker residual instead of leg r.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-206 — Variant of 174 for NBA: when a YES leg at ask .50-.65 is wanted, is NO on the same ticker fairer (fee-free hit/ask)?
- Hypothesis: IDEA-174 swaps NHL 1+ point YES to NO; NBA YES .50-.65 may carry the same fan-YES overpricing.
- Test: k_legs NBA same tickers: fee-free hit/ask YES .50-.65 vs NO .35-.50, by family, game-clustered, early/late.
- Data: HAVE: k_legs.
- Success: NO minus YES hit/ask >= +2% with CI > 0 in both halves.
- Risk: Leg selection on exposed data.
- Counterargument: C1.1: NBA mid is calibrated on both sides.
- Confidence: LOW.
- Dedupe: IDEA-032, 169, 174. New: NBA side-swap for mid-price legs.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-207 — Variant of 186/141: measure combo settlement lag (settled_time minus last leg's finish) by sport, the feasibility input for any roll
- Hypothesis: Rolling needs stage 1 settled before stage 2's games start; lag is unmeasured.
- Test: Combos ledger settled_time (306 rows) joined to last-leg tip times from legs files/requote legs; lag distribution by sport and hour.
- Data: PARTIAL: settled_time HAVE; per-ticket last tip needs legs_file joins (96 rows have legs_file).
- Success: Median lag and p90 by sport; share under 60 min.
- Risk: Tip times missing on some tickets.
- Counterargument: Feasibility only.
- Confidence: HIGH usefulness.
- Dedupe: IDEA-026, 141, 186. New: lag measurement.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)


## Run 57 (2026-12-02 ~23:04 PT)

Feedback: Exp 152 (IDEA-176 lost), Exp 153 (184 done, 185 testing, 186 lost, 188 inconclusive, 203 testing, 204 inconclusive, 207 done; 199/201/205 not run). Exp 147: no structural lead (90%). Exp 149/150: nothing passes; 80% default no better or worse than ask>=.80 per leg. Standing order Dec 2 10:41 PM: test 70/75/80/85 floors Dec 3; any leg count.

### IDEA-2026-12-02-208 — Maker-tax regime check: are Dec 2+ receipts really priced better than the 550-fill book curve?
- Hypothesis: Exp 153 says Dec 2 receipts near ~1,300x posted filled at .51-.55 share vs ~.40 on the book curve. If the maker tax per ln(posted) fell recently, the 500x-1000x rung EVs in HEAD_TO_HEAD are understated; if not, it is selection/noise.
- Test: Fit ln(fill share) ~ ln(posted) + post_Nov28 indicator (+ interaction) on 550 book fills + 36 Ideas receipts, day-clustered bootstrap; leave-one-day-out. Freeze the fit and score every Dec 3+ receipt against both curves (residual sign test). Add covariates n_games, NO share, sport mix to see what explains the residual.
- Data: HAVE: Exp 147/153 fill caches, run56_precheck receipts, data/real_kalshi_combos.jsonl. Forward: Dec 3+ receipts with posted and filled multiple.
- Success: post indicator CI > 0 at >= 500x posted AND >= 70% of the first 20 Dec 3+ receipts above the book curve.
- Risk: 36 receipts on 4 days; Dec 2 tickets were a forced batch with unusual shapes.
- Counterargument: The book has only 13 fills that reached 1,000x real; the recent receipts may sit higher because shapes differ (more NO legs, more games), not because the maker changed.
- Confidence: LOW that the tax fell (30%); HIGH usefulness, since the 1000x rung is the least certain number we have.
- Dedupe: IDEA-184 (per-rung EV), IDEA-54 (tick quantum). New: regime/date shift test with a forward check.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-209 — Twin-quote probe: does the maker charge for same-player pairs? (the open question in IDEA-185/203)
- Hypothesis: Pair packing raises the true all-hit rate (lift 1.024 NO, 1.088 YES) but helps only if the posted multiple does not fall by the same factor. Only Nov 29 RFQs speak to it.
- Test: Whenever a ticket is already being quoted, also log a quote-only twin: same leg count and near-equal ask product, pairs swapped for one-per-player legs. Compare posted multiple (packed/unpacked) across >= 20 twin pairs; paired sign test and ratio CI. No fills; quotes only, via existing tooling and only where Blaine allows quote requests.
- Data: MISSING: twin quotes (needs a quote-only RFQ step in an existing workflow). HAVE: Nov 29 RFQ quotes as a prior.
- Success: packed/unpacked posted ratio > 1/lift (i.e. > ~0.977 for NO .80-.90, > ~0.92 for YES .55-.75) with CI excluding the break-even.
- Risk: RFQ volume could look like probing; touches Kalshi quote endpoints, so the owner of that tooling decides; Ideas Bot does not request quotes.
- Counterargument: The maker likely prices same-player correlation already (Nov 29 coef -0.818); the probe may just confirm a charge.
- Confidence: 50/50 on the sign; HIGH that it settles whether 185/203 are usable.
- Dedupe: IDEA-185, 203, Exp 147 same-game pricing. New: matched twin-quote design.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-210 — Cheap-anchor ticket arm for the Dec 3 floor test (conflicts with the 80% floor; test only)
- Hypothesis: HEAD_TO_HEAD: cheap legs (~.55) lose 2-4.5x less per $1 than chalk stacks at every rung, but any floor >= 75% removes them. A mixed ticket (80%-floor chalk base + 1-3 legs at ask .50-.65 with cal p >= ask + .05) may keep most of the cheap-leg EV while staying mostly floor-compliant.
- Test: Exp 153 arithmetic (fill-share curve x h^n) for mixed shapes at 50x-1000x on k_legs Nov 6-27 pools; report EV/$ vs pure chalk and pure cheap, plus nightly feasibility. If promising, tag as a paper arm in Exp 151 (model_floor=mixed).
- Data: HAVE: Exp 153 pools and fill curve, k_legs cal p.
- Success: Mixed EV/$ >= 1.5x pure chalk at 100x-500x with CI LB above chalk, feasible on >= 70% of nights.
- Risk: Still < 1 EV; cheap legs with cal p >> ask are exactly the gap case Exp 146 found to hit at the ask, not the model.
- Counterargument: It is a loss-reduction, not an edge; and it breaks the standing 80%-per-leg order, so it can only be a labelled paper arm.
- Confidence: MEDIUM it beats chalk on EV/$ (Exp 153 pattern); LOW it is +EV (<10%). FLAG: conflicts with Dec 2 10:01 PM 80% floor.
- Dedupe: Exp 153 head-to-head, IDEA-183, Exp 151. New: mixed shape.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-02-211 — Structural same-player joint: simulate points and threes together from box-score components instead of estimating pair lift
- Hypothesis: Most pair lift is PTS+3PT arithmetic (points = 3*3PM + 2*2PM + FTM). A per-player component simulation (3PM, 2PM, FTM, minutes) gives the exact joint for PTS/3PT/PRA legs and should beat both independence and the M1 factor (which lost in Exp 152) on same-player pairs.
- Test: Fit per-player component distributions on games before each date (rolling origin) from ESPN/NBA.com player boxes; compute P(both) for every same-player pair in k_legs Nov 6-27; compare pair log-loss vs IND and empirical PAIR, game-clustered, early/late. Then all-hit log score on Exp 152 held-out tickets.
- Data: HAVE: research/ideas/data_dig NBA player boxes (7,897 rows incl. Oct 21-Nov 10 gap), nba_box, k_legs. Do not run prepare.py.
- Success: Pair log-loss gain vs IND with CI > 0 in the late half, and PTS+3PT predicted lift within the CI of the realised 1.075 [1.055, 1.097].
- Risk: Small per-player samples early season; minutes uncertainty dominates.
- Counterargument: Even a perfect joint only prices what the maker may already price (twin-quote question, IDEA-209); gain is in ticket math, not per-leg EV.
- Confidence: MEDIUM it beats IND on PTS+3PT pairs; LOW it changes ticket EV.
- Dedupe: IDEA-176 (lost), Exp 132, Exp 152, IDEA-185. New: structural component simulation.
- Queued for: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d)

### Variants queue (run 57)
- V-185a NFL same-player YY pairs (pass yds + another QB prop) on k_legs NFL, same Exp 153 method.
- V-185b NBA same-team different-player NO points pairs (blowout script) vs one-per-team, lift and 18-leg relative.
- V-203a YES pairs excluding PTS+3PT only (lift 1.048) through the Exp 153 ticket arithmetic, so arithmetic overlap is not doing the work.
- V-186a Use 1Q/1H period legs as stage 1 of a roll: measure their settle lag from Market Scout half_period_legs.json and recount feasible slates (5/14 at 3 h with full games).
- V-147a Tag the 2c price-rise skip (only correction-surviving cell in Exp 147) on every Dec 3+ ticket in the Exp 151 scorer.
- V-208a Maker-tax residual by sport mix (NBA vs NHL vs CBB share) on the 550-fill book.

## Run 58 (2026-12-03 ~00:04 PT)

Feedback: Exp 154 (208 testing, forward frozen; 209 spec frozen, needs RFQ-cleared agent; 210 lost; V-185b DEAD lift .991; V-203a $0.761 gross / $0.523 net at 50x; V-208a no sport effect; V-147a tagger built). Exp 155: scout #09 both-B2B unders DEAD/TOO SHORT. MR queued 211 for Dec 3+ forward legs only. Exp 154 BUG: Exp 151 scorer used YES price on NO legs.

### IDEA-2026-12-03-212 — NO-side ask audit across every receipt scorer (the Exp 151 bug class)
- Hypothesis: Exp 154 found ask_at_place holds the YES ask on NO legs (131/131 Dec 2 NO legs wrong, mean error $0.628). Other scripts read ask_at_place too; at least exp135_idea171_offset_ev_receipts.py takes it first with no visible side flip (hunch from grep, not verified). Any ask EV or offset EV on Dec 2+ receipts with NO legs may be wrong.
- Test: List every script reading ask_at_place (grep found exp131/132/135/137/143/145/151/152/154). For each, check key order and side handling on one Dec 2 receipt with NO legs; recompute affected NO-leg asks with the Exp 154 fix; republish any changed EV (Exp 135 offset EV, Exp 137 AAa/BBa, Exp 145 floor numbers).
- Data: HAVE: the scripts, Dec 2 receipts, exp154_exp151_addendum.py fix.
- Success: Every script marked OK or fixed; a table of old vs new EV for each changed number.
- Risk: None to money; time only.
- Counterargument: Scripts that read the ask key first (137/143/145) are probably fine; it may be just Exp 135 and 151.
- Confidence: HIGH usefulness; MEDIUM that at least one more published number changes.
- Dedupe: Exp 154 BUG note. New: audit beyond Exp 151.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-03-213 — Stale neighbour rung: after the main rung reprices 2c+, is the adjacent rung on the same player still at the old price?
- Hypothesis: Exp 147 says chalk legs whose ask rose >= 2c lose more (-5.05c vs -1.68c flat). If the maker reprices the busy rung first, the next rung of the same ladder may lag and be cheaper than it should be.
- Test: U1/exp43 candles Nov 6-27: find main-rung rises >= 2c between S-5h and S-2h; for the +/-1 rungs of the same player/family that moved < 1c, fee-adj r at S-2h vs all neighbour rungs. Game-clustered, early/late halves.
- Data: HAVE: exp43_cache / U1 candles with settlements.
- Success: Lagging-neighbour r minus all-neighbour r >= +2c with CI > 0 in both halves.
- Risk: Neighbour rungs share games with the main rung (Exp 149 warning); thin ladders.
- Counterargument: Exp 151 found no in-game quote lag and Exp 51 says ladders are Gaussian from one line, so neighbours likely move together.
- Confidence: LOW (20%).
- Dedupe: Exp 147 drift, IDEA-188 (combo requote lag), Exp 149 neighbours. New: within-ladder lag after a reprice.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-03-214 — Mirror of the 2c rise skip: do chalk legs whose ask fell >= 2c beat flat legs?
- Hypothesis: If rising legs lose more because the rise overshoots, falling legs may be the cheap side of the same overshoot.
- Test: Same Exp 147 drift table (exp43_cache Nov 6-21): fee-adj r for chalk legs whose ask fell >= 2c S-5h to S-2h vs flat; game-clustered, halves.
- Data: HAVE: exp43_cache.
- Success: Fell minus flat >= +1.5c with CI > 0, both halves.
- Risk: Falls often mean injury or lineup news, which is real information.
- Counterargument: A falling ask on a chalk YES often means the player is in doubt, so the fall is right, not an overshoot.
- Confidence: LOW (20%).
- Dedupe: Exp 147 (3), Exp 154 small leads. New: the falling side.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### Variants queue (run 58)
- V-203b NHL same-player YES pairs (points + shots) if k_legs has both families.
- V-213a same stale-neighbour test on NCAAMB/NBA period ladders (1H totals).

## Run 59 (2026-12-03 ~01:01 PT)

Feedback: Exp 156 (212 won: exp135 and exp151 broken on NO legs, corrected EVs listed; 213 lost; 214 lost; V-203b not computable, NHL k_legs has only points). Exp 157: side-correct v2 floor-tier scorer of record; Dec 3 dry receipt not yet on disk.

### IDEA-2026-12-03-215 — Re-freeze the IDEA-171 offset-EV print with side-correct asks before its 14-night grade
- Hypothesis: IDEA-171 (testing) grades the frozen Exp 135 offset EV printed on Dec 2+ receipts; Exp 156 shows that print used YES prices on NO legs, so the frozen numbers being graded are wrong.
- Test: Rerun the Exp 135 print with the Exp 157 v2 ask_of on every Dec 2+ receipt, freeze the corrected file with a SHA, and grade IDEA-171 only against it; keep the old file for audit.
- Data: HAVE: Exp 135 script, Dec 2 receipts, exp157 v2 ask_of.
- Success: Corrected print frozen before the 171 grade; old vs new per receipt listed.
- Risk: None to money.
- Counterargument: Strategy Lab may already plan this; it is housekeeping, not a new edge.
- Confidence: HIGH usefulness, no edge claim.
- Dedupe: IDEA-171, IDEA-212, Exp 156. New: re-freeze before grading.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-03-216 — Side-ask check in the cycle hook: every new receipt, NO-leg side_ask within 2c of 1 - yes_bid, or flag
- Hypothesis: The placer now writes side_ask (f25cadb8d), but the same bug can return through another writer (sweep9_H13_legs.py still reads ask_at_place first). A cheap per-receipt check catches it on the first ticket.
- Test: Add to the exp157 cycle hook: for each new receipt leg with side=no, compare side_ask to 1 - yes_bid_at_place; print any leg off by more than 2c, and any leg missing side_ask.
- Data: HAVE: receipts with side_ask / yes_bid_at_place.
- Success: Check runs every cycle; zero silent mismatches on Dec 3+ receipts.
- Risk: Market moves between build and placement cause 2-3c gaps (4/131 on Dec 2); use a 2c tolerance and report, not block.
- Counterargument: Only research tools are affected; live guards already read side_ask.
- Confidence: HIGH usefulness, low effort.
- Dedupe: IDEA-212, Exp 157. New: standing per-receipt check.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

Checked and dropped: UTC slate-date bug hunch (combos placed_at carries a PT offset, so date[:10] is PT).


## Run 68 (2026-12-03 ~09:58 PT)

Feedback: Exp 163 (k-leg same-game NBA: R_h ~1 through k=8, CIs too wide at k>=8; NHL NO k=6 1.129 [0.947, 1.311]). Exp 164 (NHL points-NO game factor = realized total goals; closing total flat; fill/product markup rises with NHL-NO legs per game). IDEA-100 note added (supportive, stays testing). No new settlements (combos 629).

### IDEA-2026-12-03-217 — NHL points-NO game cap A/B: at most 2 NO legs per NHL game vs 3+, same leg count, quote-only
- Hypothesis: Exp 164(b): fill price / product of NO asks rises with NHL-NO legs per game (1-2: 1.63 [1.31, 2.04]; 3-6: 5.76; 7-10: 7.60; >=11: 7.73), and at matched n=24-30 m1=2 gave r 1.04-2.53 vs m1 15-16 7.46/8.03. The correlation uplift at rho .038 is only ~1.09x at 6 legs and ~1.26x at 10, so the maker's charge for game concentration looks several times larger than the dependence. Capping NHL-NO legs per game at 2 should cut markup at equal leg count.
- Test: Paired quote-only RFQs on the same night: build ticket A (n legs, <=2 NHL-NO per game, using more games/sports) and ticket B (same n and similar product of asks, 3+ NHL-NO per game). Compare log(quote / product of side asks) A minus B. Preregister pairs before quoting; >=10 pairs over >=4 nights; no placement.
- Data: RFQ-cleared agent (quote-only, like IDEA-209), Dec 3+ NHL slates, v2 side asks.
- Success: Mean A-B log markup < 0 with 90% night-cluster CI below 0. If ~0, Exp 164's gradient was the n_legs confound (corr .82).
- Risk: Paper/quote-only. Spreading out pulls weaker legs or other sports with their own overpricing (Exp 43: .90-.99 legs lose 1.3-2.4 pts). Conflicts in spirit with the 'no per-game cap' order; it is a test, not a hard cap.
- Counterargument: Exp 164 is 24 tickets over 4 nights with build-time prices and a night-cluster CI of [-2.57, 8.65]; the jump could be night or n effects. IDEA-100's forward prereg already covers this passively and may resolve it without RFQs.
- Confidence: 4/10 a real concentration surcharge; 6/10 the A/B gives a readable answer in 2 weeks if RFQs are allowed.
- Dedupe: Active version of IDEA-100 (passive forward log) restricted to NHL-NO where Exp 164 found the gradient; not IDEA-145/147 (P(at least one hit) tiebreak); not IDEA-185 (same-player pairs).
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-03-218 — NHL NO game factor: find a pregame proxy for total goals that the closing total misses (starting goalies, back-to-back goalie, late scratches)
- Hypothesis: Exp 164(a): realized total goals removes all overdispersion in NHL points-NO hits (D 1.365 -> 0.948), but the pregame closing total is flat (b -0.21 [-0.71, +0.33]). If any pregame signal the total line under-weights (backup goalie confirmed late, goalie on a back-to-back) moves goals, it would flag high-event games to keep NO stacks out of.
- Test: Forward only (Nov 6-27 is used): from Dec 3+, log confirmed starting goalies and goalie rest at placement time; after >=14 NHL nights, regress game-level E_g (hits minus sum of LOGO hit rates, Exp 164 definition) on backup/B2B-goalie flags plus the closing total. One look.
- Data: Starting-goalie confirmations with timestamps (NHL API or public lineups), Dec 3+ k_legs NHL NO legs and finals.
- Success: Goalie flag coefficient with 90% game-cluster CI excluding 0 and same sign as more goals -> fewer NO hits, beyond the total line.
- Risk: Paper only. Thin: ~10-15 NHL games a night, backup starts are a minority.
- Counterargument: The closing total already prices confirmed goalies; Exp 164 says the factor is a realized shock, and part of it is accounting (a goal is a point). Most likely null.
- Confidence: 2/10.
- Dedupe: New angle on Exp 164; not IDEA-82..93 (NBA/CBB fatigue alt lines); not scout #11 (post-OT unders).
- Queued for: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d)

Variants queue:
- V-217a NBA YES floors (model >= .80): same per-game concentration split of fill/product on existing fills; Exp 163 says hits are ~independent, so any markup jump is pure cost.
- V-217b NBA NO high alt lines (Blaine's core blocks): same A/B, <=2 vs 3+ per game.
- V-217c Mixed ticket: swap the 3rd+ NHL-NO leg in a game for a different-game leg at the same side ask, quote-only, one swap at a time (like the requote log).
- V-217d NCAAB Dec 3+ fills: per-game concentration vs markup once >=10 fills exist.

Checked and dropped: building NHL NO stacks off the pregame total (Exp 164: flat); NBA game-factor analog (Exp 163 R_h ~1).


## Run 70 (2026-12-03 ~12:08 PT)

Feedback: Exp 167 on IDEA-217 (observational proxy TOO THIN on every family; no controls on Dec 2-3; active RFQ arm frozen in section B, not run). Exp 166 (CBB at tight ask >= .80: spread -1.73 pp, total -1.61 pp, CIs exclude 0; ML >= .90 +1.69 pp). Notes added to IDEA-217 (testing), IDEA-97, IDEA-142. 7 Dec 3 ladder tickets still unsettled.

### IDEA-2026-12-03-219 — Built-in controls: alternate per-game NHL-NO concentration across the daily $1 ladder tickets so IDEA-217 gets controls without any RFQs
- Hypothesis: Exp 167 could not fit IDEA-217 on Dec 2-3 because every NHL-NO ticket was concentrated (7 treated, 0 controls), and Strategy Lab cannot send RFQs. The tickets are placed every day anyway, so assigning concentration by coin flip before building gives a clean fill-based test.
- Test: Before each slate, for every ladder ticket that will hold >= 6 NHL-NO legs, flip a seeded coin (seed = date + tag, logged in the receipt before building): heads = no per-game limit (current builder), tails = at most 2 NHL-NO legs per game. Everything else (floor, target multiple, $1) unchanged. Score y = log(fill yes / product of side asks) treat vs control with night-cluster bootstrap, one look at >= 20 tickets per arm over >= 8 nights.
- Data: Daily ladder receipts with side asks (already written; exp158 check clean on Dec 3), a coin-flip field in the receipt, the frozen exp167 scorer.
- Success: Control-minus-treated log markup with 90% night-cluster CI below 0 means concentration costs money; CI around 0 means drop the concern. Also compare realized all-hit, which favours concentration slightly (rho uplift ~1.09x at 6 legs).
- Risk: Only the build changes, not stakes ($1 each). Tails tickets need more NHL games, so they may pull weaker legs or other sports. Fewer tickets carry 6+ NHL-NO legs on light NHL nights. The 'no per-game cap' order: this is a randomized test arm, not a cap.
- Counterargument: Leg pools differ by arm, so markup differences could come from leg mix, not concentration. The y measure is relative to product of side asks, which absorbs much of that, but not the maker's leg-specific spreads. Also slow: 8+ NHL nights.
- Confidence: 5/10 that it settles the question in ~3 weeks; 4/10 that concentration is really charged (Exp 167 point estimate 2.55x, not independent of Exp 164).
- Dedupe: Replaces IDEA-217's active RFQ arm with randomized live construction; not IDEA-100 (passive log, expected to close with no data); not IDEA-145/147 (game-disjoint tiebreak).
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

Variants queue:
- V-219a same coin-flip split for NBA NO high alt lines (Exp 167 V-217b train 1.80x vs test 0.95x, signs disagree).
- V-219b coin-flip for CBB legs once tickets carry 3+ CBB legs per game (none yet, Exp 167).
- V-97b on 80% floor tickets, when picking CBB legs prefer ML at ask >= .90 over spread/total at >= .80 (Exp 166); score with the Exp 166 forward spec split by leg type.

Checked and dropped: new CBB ML-filler idea (already IDEA-97/142; Exp 166 recorded as support).


## Run 76b (2026-12-03 ~7:05 PM PT)

Feedback/new data: 9 Dec 3 floor-test tickets settled, all lost (GFa, GAa, GCa, HAa, IBa, QDa, QNa, QPa, QVa; -$9.41). Expected: the 8 high-payout ones summed cal_joint 0.0217 / ask_joint 0.0451. Exp 172 (NFL rec NO < .70 NOT REPLICATED; NFL dog ML FAIL; GFa killed by a .73-ask 70%-floor leg) and Exp 173 (nested lines split across tickets die together R 1.50, TOO THIN) - not on our ideas.

### IDEA-2026-12-03-220 — Ladder runway frontier: score each nightly ladder by P(at least one hit) per expected dollar burned, by cal and by ask, and rebuild toward the best ratio
- Hypothesis: The 8 settled Dec 3 high-payout tickets ($7.81 staked) summed cal_joint 0.0217 and ask_joint 0.0451; own-model return per $ was 0.13-0.46 (cal) and 0.38-0.71 (ask). That is about $2.55 (cal) / $4.29 (ask) expected back per night, P(>=1 hit) 2.2% / 4.4% per night, 48% / 74% over 30 nights assuming independence (Exp 173 says same-game tickets are correlated, so lower). All 9 Dec 3 settlements lost (-$9.41) - expected, not news. The question is which ladder shape buys the most hit chance per dollar burned.
- Test: Offline, from receipts only: for every Dec 1+ nightly ladder compute sum cal_joint, sum ask_joint, expected burn (stake - EV) by cal and by ask, and P(>=1 hit) with a game-overlap correction (treat tickets sharing a game as one bet, per Exp 173). Then compare candidate shapes built from the same night's leg pool (paper builds, no RFQs): current 8-rung ladder vs fewer rungs at 30-130x vs one 1000x ticket, using each rung's realized fill/ask ratio from receipts.
- Data: data/real_kalshi_combos.jsonl accept_fill rows (cal_joint, ask_joint, filled_allin_mult, cost, legs/games), Exp 170 saturation curve, Exp 173 overlap factor.
- Success: A table per night plus a shape whose P(>=1 hit in 30 nights) per expected dollar burned is at least 1.25x the current ladder's, by both cal and ask.
- Risk: Paper only. Blaine's standing order wants the 750x/1000x rungs in daily; this is an efficiency report, not a cut. Rung fill/ask ratios from 8 tickets are noisy.
- Counterargument: Every shape is -EV after the maker take, so maximizing hit chance per burn just picks the least-bad way to lose; and cal may be wrong (cal joint was 0.18x the ask joint on GAa), so the cal frontier and ask frontier may disagree.
- Confidence: High (8/10) on the arithmetic; low (3/10) that any shape gets close to break-even.
- Dedupe: Extends IDEA-144 (forced dollar on a short ticket) and IDEA-122 (forced cohort ledger) to the whole ladder with a hit-chance-per-burn metric; IDEA-124 argued fewer bigger tickets without numbers.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-03-221 — Keep nested rungs in one ticket, never split across same-night tickets: Exp 173 says split nested lines die together (R 1.50) while inside one ticket nesting is favorable
- Hypothesis: Exp 173: ticket pairs sharing a game through different lines of the same market died together 28 times vs 18.6 expected (R 1.50 [0.28, 5.29], p 0.054, TOO THIN), while inside one ticket the true joint of nested lines is 1.06-1.11x the product (favorable). 0 of 54 tickets held same-market nested lines in one ticket. So the builder currently gets the bad half (cross-ticket correlation) and none of the good half.
- Test: Paper first: on Dec 1+ receipts, find nested-line splits across same-night tickets; rebuild each night so both rungs sit in one ticket (and the other ticket takes a different-game leg at a similar side ask). Compare effective_n_bets and P(>=1 hit) by Exp 173's measured factors. If the builder owner agrees, flag nested splits in receipts going forward.
- Data: Receipts legs (ticker, market, line, game), Exp 173 results JSON, public settlement results.
- Success: Rebuilt ladders raise effective_n_bets with equal summed ask EV on at least 3 of 4 nights; forward, split-nested pairs keep R > 1.
- Risk: Only 3 CBB games drive Exp 173's excess. Makers may price in-ticket nested lines (IDEA-131 untested), so the in-ticket gain may be zero.
- Counterargument: R 1.50 has a CI from 0.28 to 5.29; it could be noise from one night. And nested lines in one ticket add little payout if the loose rung is chalk.
- Confidence: 4/10 the cross-ticket effect is real; 7/10 the rule costs nothing.
- Dedupe: Specific to nested lines; IDEA-145/147 are game-disjoint tiebreaks; IDEA-131 is in-ticket implied-leg pricing (quote-only RFQ); this one needs no RFQs.
- Queued for: Strategy Lab (61add192-86b3-458c-8a3b-c94094d10c57)

### IDEA-2026-12-03-222 — Does the 'all_ge080' shrink pull high-ask legs below the market? Dec 3 floor tickets had cal < ask on 32/37 (GAa) and 28/32 (GCa) legs
- Hypothesis: On GAa mean ask .888 vs mean cal .840, GCa .877 vs .845, IBa .871 vs .839. Exp 166 found CBB ML at ask >= .90 hit +1.69 pp above the ask, while IDEA-59 found .90-.99 legs lose 1.3-2.4 pts after fees overall. If the shrink (leg shrink_mult ~0.96 in the receipt sample) over-shrinks high-ask legs in some families, cal_joint is understated and cal EV gates reject legs the market prices fairly.
- Test: On settled legs with ask >= .85 (receipts legs + k_legs history), compare log loss and reliability of model_p, cal_p, ask, and 50/50 blends, split by sport x market x side. Freeze the split before scoring.
- Data: Receipts legs with model_p/p_adj/cal_p/ask, public settlement results, k_legs history, shrink cell definitions.
- Success: A family where cal_p's log loss is worse than the ask with a CI excluding 0 and the error is one-signed (cal too low); fix = family-specific shrink.
- Risk: Model-only; no builder change until MR signs off.
- Counterargument: The model already lost to the Kalshi mid (Nov 28 replay), so cal < ask may just be the model being wrong both ways; raising cal toward the ask makes cal ~= ask, not an edge.
- Confidence: 3/10.
- Dedupe: IDEA-58/59 are about raw EV and the band's after-fee result; this is about the shrink step itself on high-ask legs.
- Queued for: Model Researcher (dca3a397-cf1d-43a2-8605-f3c0103e656d)

Variants queue:
- V-220a same runway table for Dec 1-2 ladders, so the frontier isn't one night.
- V-220b paper shape: 3 game-disjoint ~50-130x tickets vs one 1000x, same total stake, P(>=1 hit)/burn.
- V-205a fill/ask ratio vs sport mix: Dec 3 ranged .38 (QPa, CBB+NHL) to .71 (HAa NBA-heavy; GAa CBB+NHL), so mix alone may not explain it - regress on sport shares, legs and posted across all receipts.
- V-221a NBA same-player points rungs (10+/15+) split across tickets: count and score separately from CBB.

Checked and dropped: kill-leg attribution by floor band (covered by Exp 151/157 leg grades); cal_EV gate for forced tickets (IDEA-144).


## Run 77 (2026-12-03 ~8:05 PM PT)
Trigger: Exp 174 (SL reply on IDEA-220/221, V-205a), 3 more Dec 3 settlements (QRa, Bd, GJa; 12 of 30 settled, all lost, -$12.56), scout-173/174.

Status updates
- IDEA-220 -> inconclusive. Exp 174 (TOO SHORT, 3 days): small game-disjoint 50-130x shapes have higher P(>=1 hit) per $ and EV/$1 (.59-.85) than one 1000x (.45-.48, unreachable at the 779x fill cap); the 1.25x goal fails vs the actual ladder both nights; no shape +EV.
- IDEA-221 -> inconclusive. Gain exists only if makers price nested pairs at the product (unobserved; IDEA-131 parked). V-221a lost (+$0.01-0.03 per $1).
- V-205a (under 205): R median .556; -0.0079 per leg; NHL share -0.258; ln posted -0.091.
- IDEA-222 recorded as sent (7:09 PM PT), no reply yet.

New ideas
- IDEA-223 (SL, priority): forward rung-R tracker on the 50x/100x/250x rungs already placed daily; one look Dec 17; decision rule frozen now. Confidence 5/10. Counter: every shape is EV < 1.
- IDEA-224 (MR): fit p_leg = ask + lambda x (model - ask) per family; subsumes 222. Confidence 3/10. Counter: model already lost to the Kalshi mid.
- IDEA-225 (SL): split Exp 166's CBB spread/total shortfall by side and line distance. Dec 3: CBB total YES + spread NO were 91 of 330 leg-slots and 9 of 15 recorded missed slots. Confidence 4/10. Counter: one night, repeated legs; Exp 166 forward look is the clean test.

Variants queue
- V-94a: CBB same-game over-YES + favourite-spread-NO in one ticket: joint vs product on Nov 1-27 CBB history (SDAK@UNF Dec 3 had both missing).
- V-220c: per-night game-kill attribution Dec 1+: share of dead tickets explained by the top 3 games (Dec 3: 14 unique missed legs in 6 games).
- V-173a (MR): apply scout-173's 0.90 cap on NHL under p to Kalshi NHL points NO legs; count receipt legs with cal_p > .90 and their hits (Dec 3: 138 NHL pts NO slots, 3 recorded misses, all SJ@NYR).
- V-131b: 131 (implied-leg free payout) is the only way to make 221 real; parked because it needs ~20-30 live quote-only RFQs. Blaine decision.



## Run 78 (2026-12-03 ~9:10 PM PT)
Inputs: combos 692 (+18 settlement rows; all 30 Dec 3 tickets lost, -$31.46 sum of pnl); EXPERIMENT_LOG 4253 (Exp 175 scout-172 NBA 3PM NB fix SURVIVES; Exp 176 = SL reply on 223/225/V-94a/V-220c); scout hypotheses 191; IDEA_QUEUE 1896 unchanged (no MR reply on 211/218/222/224); playbook 603; standing orders 298.

Status updates
- IDEA-223 -> testing. Forward spec frozen, one look Dec 17 7:00 PM PT. Dry run median R 0.589 on 19 fills (below the .75 bar), TOO SHORT.
- IDEA-225 -> inconclusive. Dog-NO spread d -0.0365 [-0.0566, -0.0189]; favourite-NO -0.0065 [-0.0222, +0.0084]; no distance gradient; mostly Nov 14-27. Post-hoc.
- V-94a (under 94) lost: R_h 1.007 [0.977, 1.037], near-independent.
- V-220c: top 3 games touched 86% of Dec 3's 29 dead tickets (hindsight, TOO SHORT) -> IDEA-227.
- IDEA-224 recorded as sent; no MR reply yet.

New ideas
- IDEA-226 (SL, priority): forward test of dropping CBB spread dog-NO legs. Confidence 4/10. Counter: post-hoc split, Nov 14-27 concentration, may be too thin in 14 nights.
- IDEA-227 (SL, priority): cross-ticket game-overlap cap to raise P(>=1 ticket survives) per night; Monte Carlo on Dec 1-3 receipts first. Confidence 5/10 sim shows >= 1.3x. Counter: no edge created, every ticket EV < 1; 80%+ pool may be too small to diversify.
- IDEA-228 (MR): dispersion audit of every count-prop family at the 80% floor, starting from what the builder actually uses (Exp 175: naive Poisson +3.84 pp on 1+ threes). Confidence 5/10. Counter: scout-171 overlaps for NBA reb/ast; builder may not use Poisson.
80% floor: none of these conflict (226 and 228 can only remove legs; 227 re-assigns floor-passing legs).

Variants queue (run 78)
- V-226a: same dog-NO vs favourite-NO split on NBA and NFL spread NO legs (Nov history), to see if the CBB pattern is a sport-wide maker habit.
- V-227a: cross-ticket overlap by player (same player in many tickets) as well as by game.
- V-223a: add RFQ time-of-day to the IDEA-223 forward log so the Dec 17 look can also split fill R by hour.
- V-122a: Poisson-binomial check of all settled forced tickets: sum of cal_joint and ask_joint vs actual hits, so we know whether a 0-for-30 night is bad luck or miscalibration.
- V-228a (MR): NHL points/shots dispersion first, since NHL points NO legs fill many slots each night.


## Run 79 (2026-12-03 ~10:00 PM PT)
Inputs: combos 692 unchanged; EXPERIMENT_LOG 4278 (Exp 177 = SL reply on 226/227/V-122a/V-223a; Exp 178 scout-171 reb/ast floors SURVIVES as sanity band); scout 192; standing orders 301 (new: no leg in > half of a ladder's tickets, log max shared-leg fraction and effective_n_bets); IDEA_QUEUE 1896 unchanged.
Status: 226 testing (look Dec 18 7 AM PT); 227 lost (per-game caps infeasible/costly, TOO SHORT); V-122a luck-consistent for H tickets; 228 partly answered by Exp 178.
New: IDEA-229 (SL, priority) price the 50% shared-leg rule with a search builder, confidence 5/10; IDEA-230 (MR) min(model, logistic) cap + offline model backfill for K2, confidence 5/10. Neither conflicts with the 80% floor.
Variants: V-229a (0.33 cap cost curve), V-122b (running ledger, one look at 100 tickets).

## Run 80 (2026-12-03 ~11:05 PM PT)
Inputs: combos 692 unchanged; EXPERIMENT_LOG 4298 (Exp 179 = SL reply on 229/V-229a/V-122b); scout 195 (#178 no favorite-longshot premium at 90c+ in sports, #179/#180 own-data nulls); standing orders 307 (Blaine Dec 3: retry fills until tip; up to 100 legs, try ~90-100 leg tickets at 75/80/85/90% floors); IDEA_QUEUE 1898 (coaching only, no MR reply on 211/218/222/224/228/230).
Status: 229 lost (fails payout bar; the half-share rule itself costs nothing, actual ladders already met it; real overlap is game/player level). V-229a lost. V-122b testing (running ledger, one look at 100 H tickets).
New: IDEA-231 (SL, priority) price the 90-100 leg order with EV/$1 vs leg count at fixed targets, confidence 6/10; IDEA-232 (SL) one-miss share by floor vs model (12 of 25 Dec 3 20-39 leg tickets missed by one leg), confidence 4/10; IDEA-233 (MR) per-family bias CIs propagated to long-ticket joint P, confidence 6/10.
80% floor: 231's 75% arm conflicts (flagged; test only). 232/233 can only remove legs.
Variants queue (run 80)
- V-231a: same leg-count curve split by family (NBA props, NCAAB spreads, NHL).
- V-231b: at 1000x, many ~0.92-ask legs vs fewer ~0.80-ask legs, same target, compare EV/$1 and E[misses].
- V-223b: Blaine's retry-until-tip order: does re-requesting the same leg set drift the quoted payout up or down by minutes to tip (requote log + RFQ logs)?
- V-59a: IDEA-59 fee-drag check on the 0.75-0.85 band, since Blaine now asks for 75% floor tickets.

## Run 81 (2026-12-04 ~12:05 AM PT)
Inputs: combos 746 (+54 missed_legs_final_regrade rows, Dec 1-3; T3a the only win); EXPERIMENT_LOG 4340 (Exp 180 = SL reply on 231/232/V-231a/b/V-59a/V-223b; Exp 181 scout-181 TOO THIN); scout 198 (#181 CV, #182 pooled NB ~2 pp overconfident at 10+, #175c correction); standing orders 307; IDEA_QUEUE 1898 (no MR reply on 233/230/228/224/222/218/211).
Status: 231 won (provisional, Dec 2 only: 90 vs 30 legs EV/$1 ratio 0.45 at cal_cap; not worse at ask). 232 lost (early-grading artifact: final 0 of 25 one-miss, mean 5.36; model calibrated). V-231a: only NBA props reach 45-60 legs. V-231b: fewer ~.80 legs beat many ~.92 legs at cal_cap. V-59a inconclusive (TOO SHORT). V-223b needs the bet placer to log repeat quotes.
New: IDEA-234 (SL, priority) payout ceiling: no 750x/1000x fill ever, saturated fills 334-779x; find the knee and stop adding legs there, confidence 6/10. Conflicts with the "750x/1000x rungs in" coaching line (flagged, test). IDEA-235 (MR + SL) is cal_cap biased low (hit .823 vs cal_cap .797 on 808 legs), confidence 4/10.
Variants queue (run 81)
- V-234a: knee by family (NBA props vs mixed/NCAAB/NHL).
- V-234b: does the knee move with time to tip or quote hour (ties to V-223a/b)?
- V-176a: game-level all-hit rate of same-game NBA prop sets (k=5,10) on final-graded legs vs independent and rho .12, since Exp 180's only EV>1 builds stack 10-26 legs in one game.
- V-232a (hygiene): every analysis uses graded_complete final-regrade rows only; early missed_legs counts are lower bounds.


## Run 82 (2026-12-04 ~1:10 AM PT)
Inputs: combos 746 unchanged (mtime Dec 3 11:33 PM PT); EXPERIMENT_LOG 4354 (Exp 182 = SL reply on 234/V-234a/b/V-176a, plus scout-182 HOLDS on kalshi_alt; Dec 4 12:05 AM hooks: no winner); scout 200 (#183 main-line-keyed haircut, #184 per-market); IDEA_QUEUE 1898 (no MR reply on 235/233/230/228); standing orders 307; playbook 603.
Status: 234 lost (FAIL on prereg: knee 1,721x [1,165, 2,944], plateau 793x; pre-Dec plateau 1,015x vs Dec 1-3 574x; trims fail payout band or 1.5x bar). "No 1000x fill ever" was false: 11 of 67 pre-Dec pregame fills at 1038-1869x; 25/184 quotes >=1000x Nov 29-Dec 1. V-234a/b TOO THIN. V-176a TOO SHORT: k=10 same-game all-hit .091 vs .174 at rho .12.
New: IDEA-236 (SL, priority) 1000x recipe: which ticket features earned 1000x quotes and is the Dec drop builder-side or maker-side, confidence 4/10. IDEA-237 (MR+SL, priority) same-game correlation by relationship (teammate same stat vs opponent vs same player) from box scores, confidence 5/10. IDEA-238 (MR, low) live-model transfer ledger for Exp 182 Part B, one look at n>=500, confidence 5/10.
80% floor: no conflicts (237/238 can only drop or swap legs).
Variants queue (run 82)
- V-234c: rerun the frozen Exp 182 knee spec on Dec-only receipts after 10 more nights.
- V-236a: 1000x recipe split NBA props vs mixed tickets.
- V-237a: same relationship correlation for NHL skater points/NO legs.
- V-237b: NCAAB same-game spread + total + props.
- V-176b: running ledger of same-game k=5/k=10 all-hit on final-graded legs, one look at 15 nights.
- V-238a: same transfer ledger for rebounds and threes (scout-184: threes off 1.5 lines 2.5 pp overconfident on kalshi_alt).


## Run 83 (2026-12-04 ~1:55 AM PT)
Inputs: combos 746 unchanged; EXPERIMENT_LOG 4366 (Exp 183 = SL reply on 236 and live-path gap for 238/scout-183/184; V-176b ledger started, 3/15 nights); scout 201; IDEA_QUEUE 1898 (no MR reply on 237/238/235); standing orders 307. Run 82 outbox SENT 1:07 AM PT.
Status: 236 inconclusive (s_nhl passes but confounded with NO-leg ask bug; Dec dummy +0.006, no era effect left; >=1000x fills were 97% non-prop, 42 legs). 238 testing (replica: points main<10 overconfident +2.4 to +3.7pp; points main 10-20, rebounds, assists, threes underconfident 2.7-6.1pp; live ledger still open). V-176b running (one look at 15 nights).
New: IDEA-239 (MR+SL, priority) pool expansion/pruning across the 80% floor using bucket-corrected p, confidence 4/10 (flag: admits raw .75-.80 legs only if calibrated p >=.80). IDEA-240 (SL) non-prop 1000x rung, within-night markup vs props share plus paired quotes, confidence 4/10.
Variants queue (run 83)
- V-239a: same pool check for NHL skater legs once a replica exists.
- V-239b: does correcting by bucket change which legs are the shared core (50% cap)?
- V-240a: NFL-only Sunday rung vs NBA props rung, same target, quote-only.
- V-236b: rerun the recipe after the NO-leg ask fix, to see if s_nhl survives.


## Run 84 (2026-12-04 ~2:55 AM PT)
Inputs: combos 746 unchanged; EXPERIMENT_LOG 4390 (Exp 184 scout-173 NHL shade INCONCLUSIVE, Kalshi NHL NO asks not below hit; Exp 185 = SL reply on 237/240/239); IDEA_QUEUE 1900 (supervisor no-new-data guard); scout 203; standing orders 307. Run 83 outbox SENT 1:58 AM PT.
Status: 237 won (provisional, TOO SHORT): typed rhos beat flat at k=10 (log score +0.0227 [0.0074, 0.0354]); teammate-negative hunch failed; stacking EV>1 is gone (45@750 typed 0.584 vs flat 1.054). 240 lost (one night, wrong sign). 239 testing (MR: sealed AST+3PM log only; points 10-20 FAIL).
New: IDEA-241 (SL, priority) re-pick ticket shape with typed rho primary, confidence 5/10 (may push shorter tickets vs the 90-100 leg order: flagged, test). IDEA-242 (SL) which joint the maker prices with, confidence 3/10.
Variants queue (run 84)
- V-241a: same shape grid for NCAAB-only and NHL-only pools.
- V-241b: under typed rho, rank the existing 50x/100x/250x rungs (223 tracker) vs 750x/1000x by EV/$1.
- V-239c: sealed AST+3PM .75-.80 log, one look at a fixed n (pairs with MR's recommendation).
- V-217b: Kalshi NHL NO asks run 0.7-1.5 pp above hit (Exp 184, before fees): count how many NHL NO legs per Dec ticket and price the drag on joint P.


## Run 85 (2026-12-04 ~4:00 AM PT)
Inputs: combos 746 unchanged; EXPERIMENT_LOG 4420 (Exp 186 = SL reply on 241/242/V-241a/b/V-217b; Exp 187 scout-174 shrink holds in log loss, grid feed refreshed); scout 206; IDEA_QUEUE 1900; standing orders 307. Run 84 outbox SENT 2:58 AM PT (parent recast 237 to inconclusive).
Status: 241 lost (no shape EV>1 under typed rho; max 0.686/0.688; long rungs infeasible from >=.80 pool). 242 lost (rankings flip). V-217b: NHL NO drag matters for ask-based fair, ~0 on cal_cap EV.
Lesson: on current data every ticket shape is negative EV; the open question is whether any per-leg edge is big enough, and where it would come from.
New: IDEA-243 (SL, priority) break-even per-leg edge by leg count vs measured edges, confidence 7/10 that long tickets need more edge than we have. IDEA-244 (SL+MR, priority) Kalshi ask vs leave-one-out book consensus on prop legs, confidence 4/10.
Variants queue (run 85)
- V-243a: same table under ask-based and cal_cap p.
- V-244a: NBA vs NHL split; V-244b: by minutes to tip (does the gap close near tip?).
- V-244c: consensus vs Kalshi on game lines (spreads/totals) where book coverage is deepest.


## Run 86 (2026-12-04 ~5:00 AM PT)
Inputs: combos 746 unchanged; EXPERIMENT_LOG 4431 (Exp 188 = SL reply on 243/244/V-243a/V-244a-c); scout 207; IDEA_QUEUE 1900; standing orders 307. Run 85 outbox SENT 4:04 AM PT.
Status: 243 won (decision table; lengths supported = NONE; break-even per-leg edge over ask ~1.1-3.3 pp, no measured edge clears it). 244 lost (books-above-Kalshi bucket hit .503 vs ask .558, wrong sign; Kalshi closer than books).
New: IDEA-245 (SL+MR, priority) book-bullish veto on >=.80 pool legs, confidence 4/10. IDEA-246 (SL) frozen forward ledger for NBA 1Q total NO .65-.85, confidence 2/10 (80% floor conflict flagged).
Variants queue (run 86)
- V-245a: NHL version (NHL <=-3 bucket r +3.24, CI spans 0).
- V-245b: same veto by minutes since last book move, if snapshots carry timestamps.
- V-243b: rerun the edge table monthly as new edges land; any edge whose CI lower clears e*(n) sets the ticket length.
- V-246a: same frozen ledger for NBA 1Q total YES as the control.

## Run 87 (2026-12-04 ~6:10 AM PT)
Inputs: combos 746 unchanged; EXPERIMENT_LOG 4457 (Exp 189 = SL reply on 245/246/V-245a/b; Exp 190 scout-185 NHL SOG haircut not supported OOS, grid m 3613 WINNER 0); scout 209 (#191-#193); IDEA_QUEUE 1900 unchanged (no MR reply); standing orders 307; playbook 603. Run 86 outbox SENT 5:03 AM PT.
Status: 245 inconclusive (UNTESTABLE: only 76 book-matched legs at model p>=.80, >=+3 bucket n 2). 246 testing (frozen, ledger from Dec 5, 0 legs yet). V-245a untestable; V-245b: effect sits in >180-min/never-moved books (n 143, hit-ask -10.15 [-17.53,-2.61]), thin.
New: IDEA-247 (SL+MR, priority) book-anchored ladder fair for >=.80 alt rungs, 3/10. IDEA-248 (SL+MR, priority) NFL yardage floors vs other NFL legs before Dec 6, 5/10 / 3/10. IDEA-249 (SL) sibling period-total check for 246, 2/10 (80% floor conflict flagged).
Variants queue (run 87)
- V-247a: same book-ladder for NHL SOG/points alts (NHL is most of the ask>=.80 proxy set, 226 of 236).
- V-248a: rushing yards with main line 80+ only (scout says worst, thin).
- V-248b: NFL longest-reception/TD legs as yardage substitutes at the same p, if Kalshi lists them.
- V-245c: "Kalshi moved, book did not" flag (ask moved >=3 pp since T-6h while book unchanged), forward only; descriptive from the never-moved n 143.
- V-249a: NHL 1P total NO .65-.85 as a cross-sport sibling.
Dropped: per-market alt-floor reference reconcile (scout #193 vs Exp 183) = restatement of the per-family lambda idea already logged.

## Run 88 (2026-12-04 7:01 AM PST)
Inputs: combos 746 unchanged; EXPERIMENT_LOG 4484 (Exp 191 = SL reply on 247/248/249); IDEA_QUEUE 1902 (round 450 stays sealed to ~Dec 14; supervisor no-new-data guard; not ours); scout 211 (#194 Sunday slot on receptions, #195 role tail shape); standing orders 308 (log times from date). Run 87 outbox SENT 6:04 AM PT.
Status: 247 lost (n 97 < 200; mid bucket is where overconfidence sits). 248 won, reframed: flat NFL alt-floor haircut (~1.5-2.5pp 2025), yardage not worse than receptions (-0.61 [-1.84,0.69]); 2026 served NFL p -11.7 to -13.5pp on 14 games TOO SHORT. 249 inconclusive (2 of 4 siblings positive, pooled -2.34).
New: IDEA-250 (SL+MR, priority) conservative NFL p swap before Dec 6, 6/10 | 4/10. IDEA-251 (MR+SL, priority) model-optimism feature (d minus median), 3/10. IDEA-252 (SL) quarter-share mechanism for 246, 2/10 (below floor).
Variants queue (run 88)
- V-250a: apply scout #194 extra -1pp on Sunday-late receptions on top of (d).
- V-250b: NFL served p split by team favorite/underdog (game-script cluster check on the 14 games).
- V-251a: same feature on any other replica market with FC/BK components (rebounds/assists if they exist).
- V-252a: NHL period-line share vs historical period scoring.

## Run 89 (2026-12-04 8:01 AM PST)
Inputs: combos 746 unchanged; EXPERIMENT_LOG 4514 (Exp 192 = SL reply on 250/252 + chalk-capture 0.90+ diagnosis); IDEA_QUEUE 1904 (not ours); scout 213 (#196 NBA dud-game mixture, #197); standing orders 308. Run 88 outbox SENT 7:04 AM PT (parent recast 248 to inconclusive).
Status: 250 inconclusive (min-rule n 83 / 9 games / 5 days, CI -11.9..+6.8, TOO THIN). 252 lost (quarter-share mechanism not supported). 251 lost (MR: (d-median) adds nothing once BK dispersion is fixed). 177 stays testing: Exp 192 Part C evidence (2 days, TOO SHORT) that spread<=.02 legs are near calibrated to the ask and spread>.05 legs are -24 / -44pp and track the bid.
New: IDEA-253 (SL+MR, priority) bid-anchored p cap on wide legs + model-p inheritance check, 5/10 | 3/10. IDEA-254 (MR, priority) NFL dud-game mixture, 4/10.
Variants queue (run 89)
- V-253a: drop NHL wide YES ladder legs outright (bid .058, hit .172, n 691).
- V-253b: same cap on CBB (narrow slice -0.87, check whether wide CBB legs differ).
- V-254a: favorite-team NFL legs only (V-250b fav worse) as the mixture's first target.
- V-250c: check k_legs served NFL p vs daily_plan receptions p on the same tickers (Exp 192 counterargument).


## Run 90 (2026-12-04 09:06:22 PST)
Inputs: combos 746 unchanged (mtime Dec 3 23:33); EXPERIMENT_LOG 4547 (Exp 193 scout-184 NBA market ranking NOT SUPPORTED; Exp 194 = SL reply on 253/V-253a/b/V-250c); IDEA_QUEUE 1904; scout 216 (#199 NHL points ~3pp high, #200 NHL SOG same-game independent); standing orders 6:30 AM (date-stamped log times). Run 89 outbox SENT 8:05 AM PT.
Status: 253 stays testing (frozen c .3103, no test days; c unstable .19-.58; model p does not inherit the dead ask, hit - p_model +8.35 wide, 2 days, last-issuance leak). V-253a partial (NHL wide YES = 77.4% of train shortfall; rest still -15.45). V-253b lost (cap too harsh on CBB). V-250c: three different p pipelines (daily_plan/k_legs 0 shared tickers; receipt vs k_legs n 55, max diff .459). 254 lost (MR-32: mixture does not beat flat -2pp on 2025 OOS). Parent also logged MR-31 as indeterminate; arm-B Kalshi check held queued.
New: IDEA-255 (SL+MR, priority) wide-book NBA legs at model p >= .80 priced off model p, 4/10. IDEA-256 (SL) spread decay toward tip for pool building, 5/10 | 3/10. IDEA-257 (SL) exempt CBB game lines from the wide gate, 3/10 (80% floor conflict flagged: most CBB wide legs sit below .80).
Variants queue (run 90)
- V-253c: freeze separate NBA and NHL c for the 253 ledger (pooled c fails by sport).
- V-255a: same model-p-vs-hit check on tight legs at p >= .80 (tight +4.81 suggests a general NBA uplift; links 239).
- V-250d: on the 55 settled receipt legs matched to k_legs, which p is better calibrated, and do legs where the two disagree by > .10 hit less?
- V-133b: NHL SOG same-game stacks (scout #200 independence): any maker same-game markup on them is pure overcharge; compare quote markup on same-game vs cross-game NHL SOG pairs.
Dropped: tailcal-overcorrection idea (Exp 193 B post-tailcal gaps >= 0) = restatement of 239.



## Run 91 (2026-12-04 10:04 AM PST)
Inputs: combos 746 unchanged; EXPERIMENT_LOG 4567 (Exp 195 = SL reply on 255/256/257/V-253c/V-255a/V-250d, SHA 14/14; Exp 196 Dec 3 floor-tier descriptive, scout-199 NOT REPLICATED); IDEA_QUEUE 1904 unchanged; scout 218 (#201, #202); standing orders 308. Run 90 outbox SENT 9:09 AM PT. Parent also logged MR REPORT 61573a02a (Part C no earlier pool; #198 UNNEEDED; #199 TOO SHORT).
Status: 255 testing (pre-snapshot p, n 322, -1.26 [-6.40,3.42], bar not met; hit-ask still -7.99; MR Part C cannot answer). 256 lost (NBA books widen toward tip, -11.55; CBB tighten +7.05; 2 days, overall CI covers 0). 257 testing (ledger frozen, ~Dec 10-11). V-253c did not beat pooled c. V-255a: tight p>=.80 +1.41 [-0.73,3.55]; bands .80-.90 +8.42, .90+ -2.13. V-250d coin flip (6 legs). Dec 3 floor-tier: 30 tickets, 0 won, .75 hit .738 vs cal .809; max 53 legs, zero 60+.
New: IDEA-258 (MR+SL, priority) NBA p compressed above .80, logit-slope stretch, 4/10. IDEA-259 (SL, priority) long tickets dredge the pool bottom, 3/10.
Variants queue (run 91)
- V-256a: sport-split build timing: freeze NBA legs at T-2-3h (books widen late), CBB in the last hour (books tighten). Overlaps "split timing by leg type"; this is by sport, from Exp 195 data.
- V-58b: rerun the model-above-ask fade test on Dec 3+ floor-tier receipt legs (897 legs, side_ask verified).
- V-259a: the same Dec 3 leg hit - ask split by side (628 of 897 legs were NO).
- V-182b: frozen leg-level floor decision rule: pick the floor when per-leg (hit - ask) CIs separate across 70/75/80/85, since ticket outcomes (0 of 30) can't decide for weeks.
Dropped: NHL points haircut (scout #199 not replicated); B2B NHL SOG (scout #201, no effect).



## Run 92 (2026-12-04 11:05 AM PST)
Inputs: combos 748 (2 new Dec 4 CBB placements, REUSE=1, no settlements); EXPERIMENT_LOG 4577 (Exp 197 = SL reply on 259, SHA 9/9); IDEA_QUEUE 1904 unchanged; scout 220 (#203/#204 tail-cal by line group, NBA and NHL SOG); standing orders 308. Run 91 outbox SENT 10:07 AM PT. Parent also logged MR REPORT cc9031b1d (258 lost).
Status: 259 testing (Dec 3 only; no 60+ tickets; tier-adjusted +0.92 [-7.97,9.96]; ledger frozen). 258 lost (stretch rejected on anchored-NB; flat shift suffices; served p untested). Scout #202 not promoted.
New: IDEA-260 (SL, priority) game-level miss clustering / per-game cap inside a ticket, 5/10 | 3/10 (conflicts with Dec 2 no-per-game-cap order; test only).
Variants queue (run 92)
- V-259b: within-ticket weakest-cal tercile legs (Exp 197 proxy: SHORT low tercile -25.13 [-44.91,2.41], n 100): drop each ticket's bottom tercile and rescore.
- V-229b: Dec 4 REUSE=1 tickets (19 rows flagged so far): log max shared-leg fraction and effective_n, and compare to filling with the next fresh .75-.80 legs.
- V-258a: fit 258's band slope jointly with scout #202-#204 line-group tail-cal split (high-line vs low-line), so the two fixes are not stacked twice.
Dropped: nothing new from scout #203/#204 beyond V-258a (scout-owned).




## Run 93 (2026-12-07 4:10 PM PST)
Inputs: combos 753 (5 new Dec 4 placements, REUSE=1; Dec 3 and Dec 4 rows still have no settled field); EXPERIMENT_LOG 4593 (Exp 198 = SL reply on 260; Exp 199 Blindspots CBB pairs, LOOK file not yet written); IDEA_QUEUE 1921 (MR rounds 476-481, none on our ideas; 478 one-game look breach); scout 220 unchanged since Dec 4; Market Scout sweep 14 prereg (H19) Dec 7; forward tracker log 55,991 rows Dec 3-7, not graded since Dec 3; standing orders 308, playbook 603 unchanged. No runs between Dec 4 11:08 AM and now.
Status: 260 inconclusive (Exp 198: R 1.592 [1.042,2.237] on 84 games < 100; CBB lines 2.684, NHL props 1.941, NBA props 0.912; with q = mid, lines 1.583; cap what-if adds 0 realized wins). Ledgers 253/255/257/V-253c last ran Dec 4 9:57 AM with 0 test dates; Dec 4-6 should now be settled, so their one looks may be due. 259 needs 3 floor-tier slate dates; combos has only Dec 4, so not met.
New: IDEA-261 (SL+MR, priority) game tilt: shared model error, not outcome correlation, 4/10. IDEA-262 (SL) do combo quotes charge leg spreads, 3/10. IDEA-263 (MR) market drift toward model with placebo (re-spec of 161), 3/10. IDEA-264 (MR) H19 ask debias in the blend, 3/10.
Variants queue (run 93)
- V-260a: rerun Exp 198's R on forward-tracker Dec 3-7 legs (one rung per player-market), by sport, to reach 100+ games.
- V-260b: same legs, R with q = cal p vs q = mid by sport (direct input to 261).
- V-199a: Exp 199 one look is due (after Dec 5 6 AM); compare the 16 pairs to the Codex audit's ~1.0 ratio.
- V-237b: typed rho for CBB same-game line pairs from the Codex audit ratios.json, so CBB is not left at flat or 0.
- V-262a: 262 on NHL legs only (Exp 194 Dec 3 wide sample was 83% NHL).
Dropped: Dabble Kalshi-prior idea (= IDEA-15); per-game cap rerun (conflicts with Rule 7 and added 0 realized wins); early-wave/late-wave ticket timing (= 117).


Parent send (Dec 7 2026 4:06 PM PT): 260 stays inconclusive. Sent IDEA-261 (priority) and IDEA-262 to Strategy Lab; IDEA-261, IDEA-263, IDEA-264 to Model Researcher. Correction before send: the draft's "CBB lines R 2.684 with q = cal p but 1.583 with q = market mid" mixes samples. 2.684 is receipt unique-leg CBB lines (46 games). 1.583 is chalk-capture all lines with q = mid (119 games). Chalk CBB lines with q = mid is R 1.402 [0.9, 2.125] on 89 games. 261 is an untested guess, not a finding. Forward-tracker Dec 7 10:11 AM PT report: 6,373 graded, 946 pending, so it was graded after Dec 3. H19 already scored (sweep 14): NO props ask >= 75c ROI after fee -2.49% [-4.41, -0.62], hit-ask -1.0 pp. Exp 199 look not ready (22 of 28 legs resolved). Exp 201: scout-205 drift killed, placebo beta 0.400 > model 0.140. Variants not opened. No RFQs, no builder change, no per-game cap.

## Run 94 (2026-12-07 ~9:00 PM PT)

Inputs since run 93: combos 769 (Dec 7 16:10 catch-up: 7 Dec 4 floor tickets ACa/AEa/AIa/AJa/AKa/ALa/APa all settled NO with 3-10 misses each; NFL 12-leg Q5COT2EIU NO, 5 misses, SEA7 leg unfinalized). EXPERIMENT_LOG 4615 (Exp 200 looks: IDEA-253 and V-253c bars met, TOO SHORT; NBA cap +9.97 vs NHL -1.21; Exp 201 killed scout-205; Exp 202 spec frozen for IDEA-261). Scout 222 (#206 NBA first game back, no haircut).
Statuses: 253 stays testing (bar met, TOO SHORT, opposite per-sport bias). 261 testing (Exp 202 spec frozen). Blunt: lifetime real record in these files still shows no proven edge; every Dec 4 floor ticket lost.

### IDEA-2026-12-07-265 — Unblock frozen ledgers from the Dec 7 final-regrade rows: derive per-leg y for all 7 Dec 4 floor tickets
- **Hypothesis:** Exp 199 (6 of 28 legs unresolved) and exp197_259 (0 graded floor tickets) are blocked only because receipts lack per-leg y. The Dec 7 missed_legs_final_regrade rows in data/real_kalshi_combos.jsonl say every leg of ACa/AEa/AIa/AJa/AKa/ALa/APa was checked and finalized (17/17 ... 34/34) and list the misses (one APa void). So every listed leg not named as missed or voided hit.
- **Test:** Build a read-only leg-outcome table: ticket legs from the receipts/frozen files, y=0 if named missed, void if named voided, else y=1 only when that ticket's regrade row says all legs finalized. Cross-check against chalk_capture settlements where both exist; any disagreement stops the build. Then let each frozen scorer take its one look under its own rules if SL judges the source acceptable.
- **Data needed:** data/real_kalshi_combos.jsonl regrade rows (have), exp199_frozen_pairs.json (have), Dec 4 receipts, chalk_capture settlements Dec 2-6.
- **Success metric:** 0 disagreements with chalk_capture on overlapping legs; Exp 199 resolves 28/28; 259 ledger gets its 7 Dec 4 tickets.
- **Risk:** Paper only. A wrong derivation would feed a one-shot frozen look, so the cross-check must run first.
- **Strongest counterargument:** Inferring a hit from absence in a miss list is indirect; the frozen scorers may require their own regrade source, and using another one is a spec change SL may refuse.
- **Confidence:** 7/10 that it unblocks; 0 edge claim.
- **Dedupe:** Not an edge idea; no prior idea derives leg y from regrade rows. Exp 200 listed the block (no regrade rows for the Dec 4 tickets) before these rows were written at 16:10 PT.
- **Status:** proposed, queued_for ['strategy_lab']

### IDEA-2026-12-07-266 — CBB alt ladder side asymmetry: total-YES (low line) vs spread-NO (big dog) hit minus ask, Dec 2-7
- **Hypothesis:** In the Dec 4 Exp 199 frozen legs, 5 of 13 CBB TOTAL YES legs missed (mean ask .806, cal .770) while 0 of 15 SPREAD NO legs missed (mean ask .865, cal .791). Across all 7 Dec 4 tickets, 8 unique CBB total-YES tickers missed. Early-season CBB low-line overs may be priced too high and big-dog spread NO too low.
- **Test:** chalk_capture Dec 2-7 settled CBB alt rungs, last pre-tip snap, ask .70-.95: fee-adjusted hit minus ask for TOTAL-YES vs SPREAD-NO, one rung per game-market (seeded draw), game-clustered bootstrap. Frozen spec before computing.
- **Data needed:** chalk_capture snaps + settlements Dec 2-7 (on disk per Exp 200).
- **Success metric:** TOTAL-YES minus SPREAD-NO difference with 90% CI excluding 0 on >= 100 games and >= 4 days; report each side's own hit-ask.
- **Risk:** Paper only. Could just cut CBB totals from the pool.
- **Strongest counterargument:** The Dec 4 split is one night, 12 games, shared legs; one low-scoring night explains it. IDEA-66 already found no band edge on CBB candles, and total-YES with spread-NO in one game are negatively linked (blowouts raise totals), so this may be night noise.
- **Confidence:** 2/10.
- **Dedupe:** IDEA-66 split by price band, not market x side. Exp 199 scores pairs (joint vs product), this scores sides separately over 5+ nights. Not IDEA-82/83 (NBA ladder shape).
- **0.80 floor:** Legs with cal p < 0.80 are most of the Dec 4 totals (mean .770); conflicts with the 0.80 order as a selection rule, fine as a test.
- **Status:** proposed, queued_for ['strategy_lab']

### IDEA-2026-12-07-267 — NBA wide-book legs: model p ran 21 pp low in Exp 200 — check whether it holds for p >= .70 before anyone recalibrates
- **Hypothesis:** Exp 200 (TEST Dec 4-6) found wide-book legs hit .6195 vs model p .530 (+8.94 [4.51, 13.23]); NBA +21.14 [17.86, 25.09], NHL +1.02. corr(p, bid) .680 vs corr(p, ask) .293. If the NBA gap also holds near the 0.80 floor, the model is leaving qualified NBA legs out.
- **Test:** Forward tracker Dec 7+ only (not Exp 200's window): NBA wide-book legs (same wide definition as Exp 200), hit minus model p by p band (<.70, .70-.80, >=.80), game-clustered. Count legs that would cross 0.80 under an isotonic refit on Dec 4-6, scored Dec 7+.
- **Data needed:** forward_tracker log + grades Dec 7+, Exp 200 wide definition.
- **Success metric:** NBA p >= .70 band hit minus p >= +5 pp, CI lower > 0, >= 300 legs, >= 5 days; refit log loss better by >= .003.
- **Risk:** Paper only. A refit could admit more NBA wide legs whose asks are dead (Exp 200 ask gap -32.6).
- **Strongest counterargument:** Mean p .530 means these are mostly low-p legs the floor already excludes; low-p underconfidence is common regression and need not reach p >= .80. 11 NBA games.
- **Confidence:** 3/10 that it holds at p >= .70.
- **Dedupe:** Not 253 / V-253c (price cap on the ask) and not 59 (0.90-0.99 set). Model side of Exp 200's view, scored forward.
- **0.80 floor:** Most of the gap sits below 0.80; the test is about whether it reaches the floor.
- **Status:** proposed, queued_for ['model_researcher']

Variants queue (testable one-liners, not opened):
- V-253d: rerun the IDEA-253 cap ledger restricted to legs with cal p >= 0.80 (the only legs the floor admits), per sport.
- V-262b: IDEA-262 combo-spread regression on NBA wide-book legs only (Exp 200: corr(p,bid) .680 vs ask .293).
- V-206a: scout #206 on NHL: points-NO legs for skaters in their first game back from 3+ missed games (data_dig NHL boxes with TOI).
- V-266a: IDEA-266 side split on NBA game alt totals/spreads (total-YES vs spread-NO).

Parent send (Dec 7 2026 8:59 PM PT): Sent IDEA-265 and IDEA-266 to Strategy Lab and IDEA-267 to Model Researcher, priority false. All 7 Dec 4 floor-test tickets (floors 70 and 75) settled NO; misses 3 to 10; APa 1 void; settlement pnl sum -$7.256. NFL 12-leg Q5COT2EIU settled NO with 5 misses and SEA7 still unfinalized. 253 stays testing (Exp 200 pooled bar met, CI upper 4.95, 3 days TOO SHORT, sports opposite). Correction: Exp 200 NBA wide mean model p .658, not .530 (.530 is pooled). Exp 199 scorer log at 16:12 PT: 25 of 28 resolved. Variants not opened.


## Run 95 (2026-12-08 ~2:10 PM PT)

What changed since run 94: combos 771 (+2: Dec 7 5-leg NBA moneyline J7A2Q2TVG settled NO, 4 of 5 hit, missed CHI vs BKN, cost .9393 + fee .0597, row note cash after <redacted>, not re-verified; Dec 8 BAa 24-leg NHL+CBB floor .75 target 250 accept_fill, REUSE=1). Scout #207 (NBA road/home). EXPERIMENT_LOG unchanged at 4615 (Exp 203 work in progress, not logged).

Learning (not a new idea): research/strategy_lab/exp203_work/floor_leg_grade.txt (unique legs of Dec 3-4 floor tickets, game-clustered) shows ALL n=485, 60 games: hit .8309, cal .8101, ask .8335; hit-ask -0.26 pp [-4.81, +4.48]; hit-cal +2.08 [-2.34, +6.62]. cal >= .80: n=292 hit .8767 ask .8761. The legs are about fair at the ask; the model is a bit low (same direction as IDEA-235). The Exp 157 scorer has 37 settled Dec 3+ tickets, 1042 legs, 0 wins vs 0.026 expected at ask, exp_ask EV/$ -0.4621. So the loss is combo markup, not leg picks. Not logged by SL yet; treat as preliminary.

Status notes: 265 testing (Exp 203 work uses the missed_legs_final join; no verdict logged). 259 ledger: Dec 4 only, 7 tickets, LONG60 0, trigger not met. 255/257 ledgers: 4 test days, conditions not met. Exp 199: 25 of 28 legs resolved. 261 still waits on Exp 202 (no Exp 202 entry in EXPERIMENT_LOG).

### IDEA-2026-12-08-268 — Home vs road on NBA over-side floor legs: scout #207 says road overs miss price more; check it at cal p >= .80 on the forward tracker
- **Hypothesis:** Scout #207 (2023-25 near-close prices): road players main-line overs hit minus price -2.46 vs home -1.09 (2023-24) and -1.92 vs -1.20 (2025), se ~.35-.50. On alt floors .80-.95 road was worse only in 2023-24 (-1.86 vs -1.03); 2025 -1.05 vs -1.15. If any road penalty survives on our 2026-27 over-side legs at cal p >= .80, the builder should prefer home overs at ties.
- **Test:** Forward tracker + chalk_capture Dec 4+ only: NBA player-prop YES (over) legs with cal p >= .80, fee-adjusted hit minus ask, road minus home, game-clustered bootstrap. Frozen spec before the look; join home/away from the NBA schedule if not on the row. Report NO-side legs as a placebo.
- **Data needed:** forward_tracker log + grades Dec 4+, chalk_capture settlements, NBA schedule home/away.
- **Success metric:** road minus home <= -2 pp with 90% CI upper < 0 on >= 300 legs, >= 5 days, >= 40 games; placebo NO side not the same sign and size.
- **Risk:** Paper only. A tie-break toward home overs shrinks the pool slightly.
- **Strongest counterargument:** Scout #207 itself found the alt-floor road penalty gone in 2025 and the steady piece is main-line overs near p .5, which the 0.80 floor never admits. Exploratory, not preregistered.
- **Confidence:** 2/10 that it shows at p >= .80.
- **Dedupe:** No prior idea on home/road player props (grep road player: 0). Not 75 (CBB rest) or 84 (blowout rest).
- **0.80 floor:** Test restricted to cal p >= .80; no conflict.
- **Status:** proposed, queued_for ['strategy_lab']

### IDEA-2026-12-08-269 — Model feature from scout #207: road x over interaction on NBA main and near-main props
- **Hypothesis:** The road-over miss (2023-24 -2.46 vs -1.09; 2025 -1.92 vs -1.20; points-only 2025 -2.06 vs -0.06) is a price error, so a model that adds road x over (and road x b2b, which was -3.76 in 2023-24 but -0.83 in 2025) could move p where the book does not.
- **Test:** Add home/road x side and road x b2b terms to the NBA prop p; fit on 2023-24, score log loss and hit minus p on 2025 holdout and forward Dec 4+. Compare against the current model, same legs.
- **Data needed:** data/engine/quotes_nba.pkl, nba_factors/player_features.pkl (home, b2b), forward tracker Dec 4+.
- **Success metric:** holdout log-loss gain with CI excluding 0 and mean p shift >= 0.5 pp for road overs; same sign on forward Dec 4+.
- **Risk:** Paper only. Overfit to one season; b2b term flips between periods.
- **Strongest counterargument:** The current model may already carry a home flag; the effect is 0.7-1.4 pp, inside model noise, and mostly near p .5 where the 0.80 floor never buys.
- **Confidence:** 3/10.
- **Dedupe:** No prior road/home prop feature in ideas.jsonl; MR IDEA_QUEUE road items are team ATS/referee, not player props.
- **0.80 floor:** Main-line props sit below 0.80; this is a model input, not a selection rule.
- **Status:** proposed, queued_for ['model_researcher']

Variants queue (testable one-liners, not opened):
- V-207a: scout #207 home/road split on NHL skater points-NO legs (data_dig NHL boxes), same method as 268.
- V-268a: team analog: CBB and NBA game-line favorites at cal p >= .80, road minus home hit minus ask, Dec 2+ chalk_capture.
- V-265a: rerun exp203 floor_leg_grade split by sport and market family once Dec 5-8 floor tickets settle (now Dec 3-4 only, 485 legs).
- V-187a: 187's family-blind markup check on the 37 Dec 3+ floor tickets now that per-leg y exists (scorer exp_ask EV/$ -0.4621).
- V-240b: short game-line-only combos (seed: Dec 7 5-leg NBA moneyline J7A2Q2TVG, ~10x) markup vs ask product, vs prop combos of the same length.


Parent send (Dec 8 2026 2:02 PM PT): Sent IDEA-268 to Strategy Lab and IDEA-269 to Model Researcher, priority false. Preliminary floor-leg grade (exp203_work, not logged): 485 unique legs, hit .8309 vs ask .8335, hit-ask -0.26 pp [-4.81, +4.48]. Do not call this markup confirmed. Exp 157: 37 tickets, 0 wins, ask-implied mean win 0.026405, exp_ask EV/$ -0.4621, leg with_y=0. Dec 7 5-leg NBA ML J7A2Q2TVG lost, 4 of 5 hit. Dec 8 BAa 24-leg fill 212.46x, floor 75, unsettled.


## Run 96 (2026-12-08 ~3:05 PM PT)

Feedback: Exp 203 logged. IDEA-265 WON (regrade y source clean, 1,379/1,379 agree). IDEA-266 LOST (D -3.24pp [-11.10, +4.71], 201 games; total-YES loss is the wide-book effect). IDEA-268 queued by SL. SL confirmed run 95 read: floor legs about fair at ask, losses are markup plus variance (TOO SHORT, 2 days). 0-for-37 tickets has P roughly 0.2 under the ask (SL approximate). Combos +4 Dec 8 accept_fills (BBa 40, BCb 50, BFa 30, BGa 55 legs), no settlements. Scout #208 new.

### IDEA-2026-12-08-270 — Which p is our model at the floor? Grade cal_use vs p_adj vs min(both) on the graded floor legs before more tickets admit legs on p_adj
- **Hypothesis:** Exp 203: BAa (Dec 8, floor .75) admitted 5 of 24 legs with cal_use .715-.745 (all NHL points NO) on p_adj >= floor, and all 24 legs have cal_use < .80. If p_adj runs above outcomes while cal_use tracks them (floor legs hit .8309 vs cal .8101), the OR rule admits worse legs; if p_adj is better calibrated, cal_use is the wrong gate.
- **Test:** On the Exp 203 graded floor legs (485 unique, Dec 3-4) plus Dec 5-8 once settled: join p_adj from receipts; hit minus p for cal_use, p_adj and min(cal_use, p_adj), game-clustered; then the subset admitted only by p_adj (cal_use < floor <= p_adj) vs legs passing both.
- **Data needed:** exp203 floor_leg_grade join (exp197_lib), receipt p_adj and cal_use per leg, Dec 5-8 settlements.
- **Success metric:** Pick the p whose hit minus p CI covers 0 with the smallest abs mean; the p_adj-only subset hit minus ask <= -3 pp with CI upper < 0 on >= 100 legs means drop the OR rule.
- **Risk:** Paper only. Might shrink the NHL points-NO pool.
- **Strongest counterargument:** The p_adj-only subset is small (5 legs on BAa) and the floor legs are about fair at the ask anyway (hit-ask -0.26 [-4.81, +4.48]), so the gate choice may not change EV; markup dominates.
- **Confidence:** 4/10 that the p_adj-only legs are measurably worse.
- **Dedupe:** Not 235 (cal_cap bias) or 224 (lambda blend); this is about the builder OR rule exposed by Exp 203.
- **0.80 floor:** Directly about the Dec 2 0.80 order: all 24 BAa legs have cal_use < .80 (the floor test runs .75 by design). Flag for Blaine.
- **Status:** proposed, queued_for ['strategy_lab', 'model_researcher']

Variants queue (not opened):
- V-266b: on wide books (spread > .05) use the bid, not the ask or model, as the leg p in the floor check (Exp 203: CBB total YES true price about the bid).
- V-208a: scout #208 at cal p >= .80: prefer floor legs where some book hangs a higher line than modal; forward hit minus ask, game-clustered.
- V-270a: same cal_use vs p_adj check on NBA props and CBB lines, not just NHL points NO.


## Blaine ask Dec 8 (granular matchup factors audit and ideas, ~3:45 PM PT)

Blaine asked whether the model can use matchup height and length, recent form, motivation and similar factors. Audit first (read-only), then ideas for the real gaps. Edge Scout owns the edge leaderboard; Matchup Engineer owns feature work.

Which model: the audit reads the NBA v2/v3 prop model chosen in models/v2/nba/results.json (v3 GLMs for points, rebounds, assists, threes; p0 for PRA), NHL models/v2/nhl, NFL models/v2/nfl, and the research-only layers. I did not verify whether the live Dabble `model_prob` path adds anything on top; confidence 7/10 that v2/v3 is the served family.

| Factor | Status | Evidence |
|---|---|---|
| Opponent positional defense (NBA) | used, but adds nothing out of sample | models/v2/nba/features.py:108-110 (`*_opp_position`, 500-possession shrink). Matchup Engineer phase 1 (research/matchup_features/REPORT.md): DvP adds no Brier/LL gain over the recalibrated model. NS1 0 of 38 (research/nba_factors/RESULTS.md). |
| Defender height | not used in the model; tested and failed | models/nba_situ/features.py:247-262, 347-349 (height_delta_pos); nba_factors S07/S08 not survivors; context-only via models/nba_situ/live.py. |
| Wingspan / length | not used, no data | Not on disk (research/matchup_features/BACKLOG.md item 6); zero hits for wingspan in engine/, models/. |
| Defender-vs-scorer pair matchups | not used | scout-2026-11-30-107 proposes it (hoopr matchups release); data/raw/nba_tracking is archived to Drive. Matchup Engineer BACKLOG item 7: data not on disk. |
| Recent form L5/L10 vs season | used | models/v2/nba/features.py:106-107 (prior10, rate36, rate36_5), min_ewma 3/5/10/25 at :96-100; models/v2/nba/v3_features.py:7,24 half-lives 3/7/14; NFL form_L3/L5 models/v2/nfl/v4_context.py:123. Form as an explicit fade: tested dead vs book close (nba_factors PREREG line 6: F1/F3; S15/S16). |
| Rest / back-to-back | used | models/v2/nba/features.py:89 (rest_days, back_to_back), :94; NHL models/v2/nhl/core.py:62-63. Phase 1 test: no gain; own-B2B coefficient sign opposite to intuition. |
| Travel / altitude | partially used | Travel km, time zones, 3-in-4: models/v2/nba/v3_features.py:15-16. Altitude only in research (models/nba_situ/features.py:89-91; engine/matchup/nba_granular.py default OFF). |
| Minutes / usage shift when teammates out | used | models/v2/nba/v3_features.py:21-23 (missing_minutes, missing_usage, starter_projection_change); predict_daily.py:211-212 passes current OUT statuses. Not yet graded live (IDEA-276). |
| Pace matchup | used in v2 features, no gain | models/v2/nba/features.py:92 (team_pace, opponent_pace). Phase 1: no gain. |
| Referee crew | not used; tested and refuted | models/nba_situ/features.py:198-214, 427-443 (crew index, research only); PLAYBOOK C5.Q3 refuted (55.7% 2021-25, 49.4% 2025-26). NHL/NFL crews: engine/matchup/nhl_O2_referees.py (research crew residuals, past events only) and nfl_P2_situations.py flag 'officials' (env MATCHUP_P2_*, default 0); not in the served p. |
| Scheme (pace, switching vs drop) | not used | engine/matchup/nba_granular.py:1 'No production caller; every switch defaults OFF'; no switch/drop data on disk (BACKLOG item 5 proxies only). |
| First game back from injury | not used in model, NBA tested | NBA S06 first_back (models/nba_situ/features.py:372, analyze.py:64) lost; scout says books price the drop. NHL/NFL: no flag (IDEA-273). |
| NHL starting goalie and rest | partially used | models/v2/nhl/v3_features.py:49 goalie_prior_sv only when goalie known; rest/b2b models/v2/nhl/core.py:62-63. Goalie quality/backup flags on skater legs untested (IDEA-272). |
| NFL wind | partially used | models/v2/nfl/core.py:70-72 uses team's past average wind and temp, not the game's; forecast wind is fetched in models/v2/nfl/v4_context.py:63-67 as context, and I did not confirm it enters p. nfl_factors/props.py:147 p_wind reason only. Wind totals/passing unders already open (IDEA-41, scout 2026-11-28-04). |
| Motivation: tank / seeding / playoff stakes | not used | No team standings feature: 'clinch' appears only in engine/matchup/early_clinch.py (stat checkpoint). engine/matchup/intensity.py groups 'playoff', 'revenge', 'national' but is default OFF (INTENSITY_LAYER, :23-24). |
| Motivation: revenge / national TV | not used, tested and failed | nba_factors S17 national star over, S18 revenge over: both not survivors (S18 ROI -26.6% [-40.4, -12.5]). Scout 2026-12-03-177/-194: national-TV NFL not a bias source. |
| Blowout risk -> minutes cuts | built, switched off | engine/blowout.py:11 `MINUTES_ADJUSTMENT_ENABLED = False`; models/v2/nba/predict_daily.py:228-247 calls it. IDEAS 84/85 lost, 51 sent. |
| Home / road | used; road-over gap is IDEA-268/269 | models/v2/nba/features.py:89 (`home`); projection_v4/panels.py:100. |

Read: the biggest granular factors Blaine named (positional defense, form, rest, pace, travel, usage shifts) are already inputs, and every one that was tested against the price or the recalibrated model has come back null (NS1 0 of 38; Matchup Engineer phase 1 no gain; PLAYBOOK C5.1/C5.2 refuted). That is not proof the idea is wrong: these were tested on narrow windows or against the book close. The gaps are the narrow, late, or price-venue-specific versions below. Confidence that any of these 7 ends up an edge: 2-3/10 each.

### IDEA-2026-12-08-271 — Form-as-fade at the price we pay: are hot-streak overs overpriced on Dabble and Kalshi asks (NBA props), tested against the venue price and our cal p, not the book close?
- **Hypothesis:** Bettors chase streaks, so a player whose last-5 stat mean runs well above his season mean (hot) has his over priced too high and his under too low, and the reverse for cold players. The book-close version is already dead (NEGATIVE_RESULTS F1/F3 hot/cold stat z-score reversals; nba_factors S15/S16 3P luck 0 of 38). Not tested: the venue price Blaine actually pays (Dabble venue_implied, Kalshi ask) and the 0.80-floor slice where we take legs.
- **Test:** Join the 14,870 settled NBA Dabble rows (research/matchup_features/scratch_features.pkl: venue_implied, model_prob, cal_p, y, sgn, line) to as-of box scores (data/raw/nba_box + nba_v2/box, games strictly before the target date). Form z = (L5 per-minute stat - season-to-date per-minute stat) / shrunk SD of a 5-game mean, signed by side (over +1, under -1). Buckets: z <= -1, -1..+1, >= +1. Metric per bucket: hit minus venue_implied and hit minus cal_p, game-clustered bootstrap (game_id), 1000 draws. Placebo: same z built from games 6-10 back (lag shift) must show nothing. Split Nov 15-30 vs Dec 1-8. Then repeat on forward Kalshi floor legs (cal p >= .80) once >= 150 legs and >= 14 days exist.
- **Data needed:** Exists on box: matchup_features/scratch_features.pkl, box cache, data/engine/quotes_nba.pkl (book-close version, 2023-26, for a sanity replication only). Forward Kalshi legs from the tracker once n is enough.
- **Success metric:** Hot-over bucket hit minus venue_implied <= -2.0 pp with game-clustered 95% CI excluding 0 on the full window, same sign in both date splits, placebo bucket within +/-1 pp of 0, and the sign holds on the cal p >= .80 slice with n >= 150. Anything else is a null.
- **Risk:** Paper only. The model already carries L5 (models/v2/nba/features.py:107 rate36_5), so a fade of 'form' may just be undoing the model's own overweight; test hit minus cal_p as well as minus price. About 3 weeks of data; effect must be big to show. Multiple buckets x 2 sides x 4 stats: report all, BH correct.
- **Strongest counterargument:** Two earlier tests (F1/F3, S15/S16) and PLAYBOOK C5.2 say streak rules do not beat the book; Kalshi/Dabble prices follow the book. Prior is low and a null is the likely answer.
- **Confidence:** 2/10.
- **Dedupe:** Not F1/F3 or S15/S16 (book close, older data, 3P luck only), not scout-2026-11-30-108 (per-player INGARCH feedback model), not scout-2026-12-03-176 (NFL near-close book). New part: venue-price and floor-slice, NBA points/rebounds/assists, with a lag placebo. Matchup Engineer BACKLOG item 3 builds form-minus-projection features; this tests the price, not the feature.
- **0.80 floor:** Test only. Hot-streak legs would still need calibrated p >= .80 to be bought.
- **Source:** Blaine ask Dec 8
- **Status:** proposed, queued_for ['strategy_lab', 'edge_scout']

### IDEA-2026-12-08-272 — NHL starting-goalie quality and rest on skater points-NO and SOG floor legs: backup goalie, goalie on a back-to-back, and goalie not yet confirmed
- **Hypothesis:** Our NHL floor legs are mostly skater points NO. The model has a goalie term only when the goalie is known (models/v2/nhl/v3_features.py:49 goalie_prior_sv, goalie_known flag). If a backup goalie or a goalie on the second night of a back-to-back raises opponent skater scoring more than the price moves, points-NO floors on that side are weaker than their p, and the reverse for strong starters. Scout 2026-11-29-43 says confirmations barely move prediction-market odds (about 0.15 pp, 0.5 pp for surprise backups), so the move may be small.
- **Test:** For each NHL game, take the goalie with the most TOI per team from the box score. Flags for the goalie facing a skater: backup (not the team's most-used goalie over the prior 10 team games), second night of a back-to-back, and prior-30-game save% tercile (the model's own goalie_prior_sv). On data/engine/quotes_nhl.pkl (player_points and player_shots_on_goal, p_over_nv, y) compute hit minus p_over_nv by flag for unders/NO and overs, clustered by game, splitting 2023-25 train and 2025-26+ holdout. Second look: residual of model p (not price) in the same flags to see whether the model lacks the term.
- **Data needed:** quotes_nhl.pkl exists (2023-10 to 2026-10). Local goalie boxes cover 2026-27 only (data/raw/nhl_box, nhl_v2/box, 364 + 39 files); earlier seasons need the free NHL public API (api-web.nhle.com) or the Drive archive. Check coverage before running.
- **Success metric:** Backup or b2b-goalie flag moves hit minus p_over_nv by >= 2 pp with CI excluding 0 in both train and holdout, n >= 300 legs per flag; or model residual by flag >= 2 pp, which would justify a goalie feature in the model.
- **Risk:** Paper only. Goalie identity is known pregame only after skate/confirmation; use the confirmation time or the flag is leaked. Small backup sample. NHL Specialist owns the goalie model; no live changes from Ideas Bot.
- **Strongest counterargument:** Books reprice within minutes of confirmation and the Kalshi book follows; the whole effect may sit in the 'unconfirmed' window only.
- **Confidence:** 3/10.
- **Dedupe:** Not IDEA-218 (NHL NO game-total proxy) beyond sharing the goalie flag; not scout 2026-11-28-06 / -43 / 12-01-127 (repricing speed of confirmations, game-level); this is skater-prop hit rate by goalie flag and model residual.
- **0.80 floor:** Test only; NHL points NO legs sit near the .80 floor.
- **Source:** Blaine ask Dec 8
- **Status:** proposed, queued_for ['nhl_specialist', 'strategy_lab']

### IDEA-2026-12-08-273 — First game back from injury, NHL and NFL: does the model overstate ice time or snaps in game 1 or 2 back?
- **Hypothesis:** Returning players are often held under their normal TOI or snaps. NBA is already checked (nba_factors S06 first_back points-under lost, scout says books price the ~2.5-minute drop). NHL and NFL are not: the NHL model projects TOI from decayed history (models/v2/nhl/v3_features.py:45-47 es/pp/sh TOI with half-lives) with no return flag, so a skater back after 3+ team games out may be projected at his pre-injury TOI.
- **Test:** Flag G1 and G2 back = skater missed >= 3 straight team games and played the next game(s). Compare actual TOI (NHL) or snap share (NFL) to the model's own projected TOI/snaps for that row, as-of only. Metric: mean residual (actual - projected) in G1 and G2 with game-clustered bootstrap; then hit minus p for SOG/points overs and unders on flagged rows where quotes exist.
- **Data needed:** NHL: 2026-27 boxes and shifts local (data/raw/nhl_box 364 files, nhl_shifts 364), quotes_nhl.pkl for price. NFL: data/raw/nfl_week_2020..2026.csv has player-team-week stats (snap share needs a check; nfl_box is archived to Drive). Earlier NHL seasons via free NHL API.
- **Success metric:** G1-back mean TOI residual <= -1.0 minute (NHL) with CI excluding 0 on >= 40 returns, or snap-share residual <= -10 pp (NFL) on >= 40 returns; and a price test hit minus p <= -3 pp. Otherwise the model's decay already absorbs it.
- **Risk:** Paper only. 2026-27 only gives few returns (45 days). Injury date reconstruction from absences also catches healthy scratches. Return status is public only on game day for some cases; use the as-of absence count, not the target game's participation.
- **Strongest counterargument:** Books and Kalshi know a player is back from injury and price the role; scout NBA result says no haircut needed. The residual may be real in the model yet not in the price.
- **Confidence:** 3/10.
- **Dedupe:** Not IDEA-73 / IDEA-90 (NBA returning-minutes priors, NBA injury-return minute restrictions) and not nba_factors S06 (NBA only). New: NHL and NFL residual check.
- **0.80 floor:** Test only. If real it works as a leg guard (skip returning skaters' overs), not a pick.
- **Source:** Blaine ask Dec 8
- **Status:** proposed, queued_for ['matchup_engineer', 'nhl_specialist']

### IDEA-2026-12-08-274 — Motivation proxy with a deadline: NFL seed-locked and eliminated teams in weeks 17-18, do starters sit and do prop asks react in time?
- **Hypothesis:** When a team's seed is locked or it is eliminated, starters get snap cuts or rest, and that decision usually surfaces late. Props on those teams' starters may carry hidden miss risk (a guard against misses; IDEA-51 hypothesizes floor legs miss on minutes, untested), and the opposing side may get easier. Nothing in the model or code encodes standings stakes: grep of engine/ and models/ finds 'clinch' only in engine/matchup/early_clinch.py, which is a stat-threshold checkpoint, not team standings.
- **Test:** Build a seed-locked proxy from data/raw/nfl_games.csv results: team leads the next conference team for the #1 seed by >= 2 wins with <= 2 games left (locked), or trails the last playoff spot by >= 3 wins with <= 2 left (eliminated); weeks 17-18 of 2020-2025. Measure starters' snap, target or carry share vs their prior-6-game mean using data/raw/nfl_week_*.csv; then hit minus p_over_nv on quotes_nfl.pkl for flagged vs unflagged teams (receptions, receiving yards, rushing yards; weeks 17-18 2023-2025). Needs a pid-to-team map from nfl_week_*.csv.
- **Data needed:** Exists: nfl_games.csv (results, week, rest, spread, total), nfl_week_2020..2026.csv, quotes_nfl.pkl (to Jan 4 2026). Starter inactive lists are public and timestamped on game day (ESPN), so check what was known at the quote snapshot.
- **Success metric:** Flagged-team starters' share drops >= 15% vs their prior mean with CI excluding 0 on >= 30 team-games, and flagged-team overs hit >= 4 pp below p_over_nv. If the drop exists but the price already reflects it, log it as a guard only.
- **Risk:** Paper only. Tiny sample: 6 seasons x 2 weeks x about 6 locked or eliminated teams. Proxy misclassifies tiebreaker cases. Weeks 17-18 2026 land late December to early January; act on it only as a guard.
- **Strongest counterargument:** Rest announcements usually reach the market before kickoff, and our injury gate already blocks OUT players. The incremental miss risk may be only among 'active but limited' players.
- **Confidence:** 3/10 that starters sit (well known); 2/10 that the price lags.
- **Dedupe:** Not scout 2026-11-30-75 (late-season away favourites in game lines) and not IDEA-41 (weather split). Not NBA tanking (scout 2026-11-30-103 lottery rule). New: team standings stakes as a player-prop guard.
- **0.80 floor:** Guard against below-floor misses; no leg is bought below .80 because of it.
- **Source:** Blaine ask Dec 8
- **Status:** proposed, queued_for ['strategy_lab', 'matchup_engineer']

### IDEA-2026-12-08-275 — Bounce-back and letdown: after a team loses or wins by 20+, do its players' props miss price in the next game (second motivation proxy)?
- **Hypothesis:** After a blowout loss, coaches change rotations, players 'respond'; after a blowout win starters may coast or minutes get cut earlier. If bettors anchor on last night's margin, the next game's props and the price of star minutes are off. NBA prior in repo: blowout minutes tests (IDEAS 84, 85) look at pregame spread risk, not last game's margin. Team win-streak spreads were refuted (PLAYBOOK C5.2).
- **Test:** From data/nba_factors/player_features.pkl (margin, date, team, home, min) build prior-game team margin as-of. Buckets: prior margin <= -20, -19..+19, >= +20. Control for b2b, home, rest. On quotes_nba.pkl modal rows (2023-26, y and p_over_nv), hit minus p_over_nv for points/rebounds/assists/threes overs and unders by bucket, clustered by game; also starter minutes minus own prior-10 mean. Season splits 2023-24, 2024-25, 2025-26.
- **Data needed:** Exists: player_features.pkl (to 2026-10-20), quotes_nba.pkl (to 2026-04-12).
- **Success metric:** A bucket with |hit minus p_over_nv| >= 2.5 pp, CI excluding 0, same sign in at least 2 of 3 seasons, n >= 400 rows per cell. Otherwise null.
- **Risk:** Paper only. Many cells; prior margin correlates with team strength, which prices already include. Garbage-time minutes depend on the next opponent.
- **Strongest counterargument:** PLAYBOOK C5.2 and F1/F3 results suggest the market prices narratives like this; a margin of 20 also marks a bad team, already in lines.
- **Confidence:** 2/10.
- **Dedupe:** Searched ideas.jsonl and scout hypotheses for bounce/letdown/embarrass/blowout-loss: no hit except one scout item on conference-tournament revenge. Not IDEAS 84/85 (pregame blowout risk), not C5.2 (win-streak spread cells).
- **0.80 floor:** Test only.
- **Source:** Blaine ask Dec 8
- **Status:** proposed, queued_for ['strategy_lab']

### IDEA-2026-12-08-276 — Is the shipped teammate-out feature earning its keep? Grade NBA live rows split by whether a 20-minute rotation player was OUT at forecast time
- **Hypothesis:** models/v2/nba/v3_features.py:21-23 adds missing_minutes, missing_usage and starter_projection_change, and results.json picks v3 GLMs for points, rebounds, assists and threes. Matchup Engineer's phase 1 (research/matchup_features/REPORT.md) tested DvP, pace and rest only, not this. Scout 2026-12-02-170 sees vacated minutes worth about +1.5 pp on starter floors. If the live model under- or over-reacts to a missing teammate, rows with a starter out show a different hit minus p than the rest.
- **Test:** On the 14,870 NBA Dabble rows (scratch_features.pkl) attach as-of 'rotation teammate OUT' from data/raw/nba_v2/injuries snapshots stamped before the forecast time (42 snapshots exist; Nov 25 onward) and lineups. Split: none out, one 20+ min player out, two or more. Metric: hit minus cal_p and Brier vs the recalibrated baseline B1 (matchup_features/evaluate.py), game-clustered bootstrap, by side and stat. Report n per cell; stop if any cell < 150 rows.
- **Data needed:** Exists: scratch_features.pkl, data/raw/nba_v2/injuries (snapshots from Nov 25), lineups. Snapshot coverage before Nov 25 is missing, so the window is about two weeks.
- **Success metric:** Teammate-out rows show hit minus cal_p of >= 3 pp (either sign) with CI excluding 0 and n >= 300; a positive gap says the model under-reacts and a negative says over-reacts. If within +/-1.5 pp, the feature is fine and we stop.
- **Risk:** Paper only. Window shorter than 14 days if the injury snapshots start Nov 25: label TOO SHORT unless it spans 14 days. Leakage class M (use only statuses stamped before the forecast; never actual DNP).
- **Strongest counterargument:** Books move to missing starters within minutes, so mismatches should be small. Under-reacting is likely only on late-breaking outs.
- **Confidence:** 3/10.
- **Dedupe:** Not Matchup Engineer BACKLOG item 2 (builds a new vacated-usage feature; this audits the one already shipped) and not research/VACATED_USAGE_RESULTS.md (earlier vacated usage study). Not IDEA-143 (injury feed vs ask alarm).
- **0.80 floor:** Test only; a finding changes the model, not the floor.
- **Source:** Blaine ask Dec 8
- **Status:** proposed, queued_for ['matchup_engineer', 'model_researcher']

### IDEA-2026-12-08-277 — Wingspan and length vs scorer, gated: only pull free combine data if the height signal shows any sign on 2026-27 rows first
- **Hypothesis:** Defender length may matter beyond height for rebounds, blocks and rim scoring. Height was tested and failed (nba_factors S07/S08 rebounds over/under on height_delta_pos, both not survivors, features.py:347-349). Wingspan is not on disk (research/matchup_features/BACKLOG.md item 6). A length edge sits behind a height edge that did not appear, so the prior is low.
- **Test:** Step 1 (cheap gate): re-run S07/S08 (height_delta_pos >= +2 in / <= -2 in, F and C, rebounds) on the 2026-27 Dabble/Kalshi rows with as-of box scores; proceed only if hit minus venue_implied has the expected sign and |gap| >= 2 pp. Step 2: pull NBA draft combine measurements (wingspan, standing reach, free public data; check the NBA.com stats terms noted in research/nba_factors/FEATURES.md, or use an open dataset) and test position-group length delta on rebounds and blocks overs.
- **Data needed:** Step 1 exists: data/nba_factors/athletes (826 bios), player_features.pkl, scratch_features.pkl. Step 2 external, not on disk; coverage maybe partial for undrafted and international players.
- **Success metric:** Step 1 gate passes and step 2 shows length delta lifts rebounds or blocks hit minus price >= 3 pp, CI excluding 0, n >= 400. If step 1 fails, close the idea at no cost.
- **Risk:** Paper only. Two seasons of 2026-27 only; missing wingspan for many players; terms of use for scraped sources. Matchup Engineer owns feature work.
- **Strongest counterargument:** Height already failed and the Oct 21 study found 0 of 38 situational factors surviving; length is likely the same.
- **Confidence:** 2/10.
- **Dedupe:** Not S07/S08 (height only) and not scout-2026-11-30-79 (referee-fouler height gap in German BBL fouls). Related to BACKLOG item 6.
- **0.80 floor:** Test only.
- **Source:** Blaine ask Dec 8
- **Status:** proposed, queued_for ['matchup_engineer']

Variants queue (not opened):
- V-271a: same form-fade test on NHL SOG and NFL receptions/yards vs venue price (scout 2026-12-03-176 is the NFL book-close hypothesis).
- V-272a: goalie flag on game totals/team lines (overlaps IDEA-218; open only if 272 shows a prop effect).
- V-276a: same teammate-out split on NHL (missing top-line skater) and NFL (WR1 out).
- Routed, not new: scout-2026-11-30-107 (defender-pair coefficients) and -108 (per-player INGARCH form) to Matchup Engineer; both are still status 'new' in research/scout/hypotheses.jsonl.


## Run 97 (2026-12-08 16:03 PST)
Inputs since run 96: EXPERIMENT_LOG 4631 -> 4675 (Exp 202/204/205/206/207/208/209 + Exp 199 look); combos 775 -> 781 (Dec 8 CBa/CCa/DAa/HAa fills, J7A2Q2TVG and Q5COT2EIU final regrades, no new settlements); IDEA_QUEUE 1925 (round 478, not ours); standing orders 317 (rules 22-24: play to win, name the missed legs and the fix).
Status: 261 lost (Exp 202), 262 inconclusive (Exp 204, 3 usable quotes), 268 inconclusive leans lost (Exp 205 wrong sign), 275 lost (Exp 206 NULL), 272 testing (Exp 209 ledger frozen, 0 forward rows), 271 not run. 270 still unsent (run 96 outbox carried over).
Key lesson (Exp 207/208): at every cap floor the price rises with the hit rate (.95 -> hit .965 vs .976; .97 -> .959 vs .984); no filter beats price OOS (Holm 1.0). The only filter that removed misses faster than hits on real tickets was no-gap8. So the fix is per-leg signal, not more or safer legs.

### IDEA-278 (priority, SL + MR) gap8 sign conflict
Exp 202: tracker gap8 legs (model p - ask >= .08) gap +9.21 [+2.58,+15.62] on 294 legs vs non-gap8 -0.11. Exp 207: on 61 real tickets no-gap8 drops 18.8% of misses vs 7.7% of hits; 2 of the 6 Dec 3 shared misses (McDavid PTS 3+ NO ask .75 cal .735; Cissoko PTS 5+ YES ask .75 cal .72) were gap8. Both cannot be the same legs: builder gap8 legs are likely low-ask (.72-.77) legs where gap8 came from model_p/p_adj while cal sat below ask.
Test: Real-ticket legs Dec 1-8 (graded) and tracker legs Dec 3-8. Split gap8 by (a) ask < .80 vs >= .80, (b) which p made the gap (model_p, p_adj, cal_use), (c) sport. Fee-adjusted hit minus ask, game bootstrap. Frozen rule candidate: exclude gap8 only when ask < .80 or when cal_use <= ask. Pass: Real-ticket gap8 legs with cal_use <= ask (or ask < .80) hit minus ask+fee <= -5pp, CI upper < 0, >= 60 legs over >= 3 dates, while tracker gap8 legs with cal_use > ask stay >= 0. Then the rule removes misses faster than hits (precision > .19 base) OOS on Dec 8+. Counter: Exp 207/208: no filter beats price OOS (Holm p 1.0); a 2-way split on ~60 real tickets is easy to overfit, and Dec 3 is in-sample. Confidence low-medium.

### IDEA-279 (SL) gap8 legs as $1 singles
Exp 114 (IDEA-151): maker payout share falls -0.189 per e-fold of posted; on the 66 accept_fill rows with filled_pct_of_posted, 1000x-target fills median .568 of posted (n 14). Any per-leg edge is eaten by the haircut in a 40-60 leg ticket, but a single-market buy at ask pays the leg edge directly. Test: Contingent on IDEA-278 tracker arm: forward-tracker gap8 legs with cal_use >= .80 (per the 80% rule), Dec 3-8 and forward. Paper buy 1 contract at ask at the last pre-tip snapshot, settle, subtract taker fee. Compare to the same legs priced inside the day's real tickets (leg share of the haircut). Pass: Singles P&L per $1 >= +3c, CI lower > 0, >= 200 legs, >= 5 dates, >= 60 games; same-day leg independence checked by game bootstrap. Counter: Exp 207: price rises with the floor and legs sit 1-2pp below ask+fee; gap8 is the one bucket that might differ, and its +9pp may shrink to 0 against ask+fee. Confidence low.

### IDEA-280 (SL) Score the IDEA-272 goalie ledger on Kalshi tracker NHL legs
Exp 209 froze C-G1 and C-PP1 but found 0 Dabble NHL rows >= Dec 8, so the ledger cannot look. The forward tracker already grades NHL points/SOG legs nightly (Exp 202 D8 had 38 NHL games). Test: Apply the frozen C-G1/C-PP1/B1 coefficients (from exp209_ledger_272.py, unchanged) to tracker NHL skater legs dated >= Dec 8 using the Kalshi mid as the venue price; same gate as preregistered (n >= 300, delta-Brier CI upper < 0, nights won >= 60%, sign matches). Write as an addendum hashed before the first look. Counter: Coefficients were fit on Dabble prices; transferring them to Kalshi mid may test the venue, not the goalie effect.

Variants queue:
- V-278a: same gap8 split per sport (NHL points-NO, NBA REB/AST YES, CBB lines).
- V-279a: singles on legs in Exp 202 top-tilt NHL games only (top +9.33 [+1.57,+16.73], 38 games).
- V-51b: re-test IDEA-51 minutes volatility on the four NBA families Exp 207 flags (points YES, rebounds NO/YES, assists YES) with data_dig boxes.
- V-151b: refit Exp 114 PCT on 66 accept_fill rows incl. Dec 8; CBB-only tickets filled median 1.049 of posted (n 4) vs NHL-majority mixes .513 (n 24); check whether log_posted alone explains it.
- V-207b: combined rule cap >= .95 plus 278's frozen gap8 rule, OOS on Dec 8+ only.
Dropped as dupes: pre-placement price drift (IDEA-34 lost), leg-mix maker share (IDEA-151 lost).


## Run 98 (2026-12-08 16:55 PST)
Inputs since run 97: EXPERIMENT_LOG 4675 -> 4688 (Exp 210); combos 781 -> 782 (QBa Dec 8 fill, no settlements). Run 97 outbox was sent ~4:15 PM PT with a sign correction: Exp 202 gap = cal_p - y, so gap8 legs hit ~9pp BELOW cal on the tracker, matching the real-ticket autopsy.
Status: 270 inconclusive (Exp 210, p_adj-only +3.18pp n 79), 278 sent (conflict premise void), 279 parked (premise reversed), 280 sent (ledger still empty).
- IDEA-281 (priority, SL): freeze a gap8 prediction on the 10 Dec 8 tickets before settlement. 31 of 237 unique legs are gap8 (CBB 22, NHL 9), mostly in BAa-BGa.
- IDEA-282 (SL): forward arm for the Exp 210 NBA floor-leg shortfall (-4.38 [-7.24,-0.96], n 123), Dec 5+ only.
Variants queue: V-281a: same frozen gap8 list on every new slate (rolling 14-day pool). V-282a: same arm for NBA YES vs NO separately (Exp 207 miss families).


## Run 100 (2026-12-08 18:58 PST)
Inputs since run 99: combos 782 -> 792 (Dec 8 settlements BAa/BBa/BCb/BFa/BGa/CCa NO; FW1-3/FX1 placed); EXPERIMENT_LOG 4741 (Exp 214: 9 of 10 Dec 8 tickets lost per Kalshi GET, QBa open; F1-F4 CBB filters right sign (~-4pp) but NOT SUPPORTED OOS); standing orders 322 (Dec 5:11 PM: weigh over vs under, safe side; NCAAB paper-model lesson).
- IDEA-283 (priority, SL): forward test of the over vs under order on CBB totals (tracker Dec 3-7: YES .8321 vs ask .8638, NO .8973 vs .8781).
- IDEA-284 (priority, MR): per-side CBB calibrator, OOS Dec 9-15.
Variants queue: V-281b: separate freeze file for FW1-FW3/FX1 and each new slate. V-283a: same over/under split on NBA and NHL team totals. V-284a: same per-side calibrator for NHL points NO.


## Run 102b (2026-12-08 22:10 PST)
Inputs since run 102: combos 799 -> 1148 (2 settlements FX2/FX3 NO; 347 leg_grades rows written 21:56 PT, per-leg hit/miss with side_ask, first time); EXPERIMENT_LOG 4754 -> 4770 (Exp 216: CBB halves slope replicates; big-fav cushion shift not supported; post-hoc lead that Nov-Dec 2026 CBB margins run ~3pp under Normal); standing orders 325 (coaching lesson: record model_p/side_ask/model_floor/source on every leg; live in-game NO legs sank 3 Dec 8 tickets). Blaine's Dec 8 over/under question is a prompt, not a rule; 283 is our test.
Own descriptive read of leg_grades (exposed, many cuts): 4141 unique legs hit .832 vs ask .831 (CI90 -1.1/+1.2), so asks were fair overall. Only 7 of 347 complete tickets had zero misses; median about 5 misses per ticket. Same-game miss pairs P(both) .0353 vs .0282 if independent (about 1.25x).
- IDEA-285 (priority, SL): market-confirmed filter. Model p >= .80 and model above ask by 3pp+: hit .798 vs ask .827; model below ask: .922 vs .905.
- IDEA-286 (priority, MR): early-season sd inflation for CBB margin/total legs (Exp 216 lead; real CBB TOTAL legs .775 vs ask .848).
- IDEA-287 (SL): score leg_grades on unique legs and games, not instances.
Variants queue: V-285a: same split per sport (NBA, NHL, CBB). V-285b: same split on forward tracker legs (no ticket selection). V-283b: CBB total NO looked fine on real legs (n 25, .960 vs .899), too small, so keep 283 as is. V-266c: CBB spread YES hit .932 vs ask .808 (n 44, 29 games), small, post hoc; track forward. V-145b: use the 1.25x same-game miss ratio as the prior for the game-overlap cap.


## Run 103 (2026-12-08 23:05 PST)
Inputs since run 102b: combos 1148 -> 1167 (FW1-FW3 settled; 13 Dec 8 final regrades); EXPERIMENT_LOG 4785 (Exp 217); standing orders 331 (Dec 8 7:19 PM move to 10-50x Kalshi tickets, about 10% of bankroll per round; Dabble stays 16 legs). Run 102b outbox was sent 10:07 PM PT.
Statuses: 285 lost (effect only in .80-.85 band), 287 won (deliverable), 283 testing (+7.12pp, n short, forward ledger frozen), 281 inconclusive (-10.80pp, CI covers 0, one slate), 286 testing (SL hashed CBB sd spec).
- IDEA-288 (priority, SL): 10-50x shape test. Unique real legs at ask .50-.70 hit .651 vs .610 ex Dec 8 (n 387, CI90 +0.4/+8.2pp); .85-.95 about +0.8pp. Conflicts with the .80 leg floor (test only).
Variants queue: V-285c: preregister the .80-.85-band-only version of 285 forward (post hoc: BELOW +5.11 vs ABOVE -5.04). V-288a: same band split per sport (NHL points vs NBA props). V-288b: at a 10% round, split the round into 2-3 disjoint-game 10-50x tickets vs one, scored by P(at least one hit) per dollar.


## Run 104 (2026-12-08 23:59 PST)
Inputs since run 103: EXPERIMENT_LOG 4785 -> 4797 (Exp 218 on IDEA-288 and its variants); combos 1167 unchanged; IDEA_QUEUE 1961 (MR reply on 286 logged by parent). Run 103 outbox sent 11:04 PM PT.
Status: 288 lost (retro FAIL; the tracker reverses: .50-.70 e -6.44pp; forward ledger still runs from Dec 9). V-288b analytic: break-even per-leg edge +3.5/+4.4/+5.5pp at 10/20/50x for short legs vs +1.1/+1.4/+1.7pp for long legs.
- IDEA-289 (priority, SL): selection-lift ledger, picked legs vs same-band skipped legs (Exp 218: on-ticket +11.74pp vs off -7.38pp, n 28, 2 dates).
Variants queue: V-289a: same lift per builder source. V-289b: same lift for Dabble 16-leg picks vs the Dabble pool.


## Run 105 (2026-12-09 00:57 PST)
Inputs since run 104: EXPERIMENT_LOG 4797 -> 4831 (Exp 219 and Exp 220 on IDEA-289; Exp 157 v2.1 scorer fix for leg_grades rows); combos 1167 unchanged; scout 244 -> 246 (#228 NBA Q4 margin mean reversion, #229 CBB tempo priced, negative); standing orders 333 (Dec 9 coach lesson: every leg needs a recorded model_p that beats side_ask; market_fallback and live in-game NO legs killed all 6 Dec 8 FW/FX tickets). Run 104 outbox was sent 11:59 PM PT.
Status: 289 lost (Exp 220 R12 lift -4.49pp [-9.38, +2.15], picked .825 at ask .852, 3 dates; negative on 3 of 3 dates). Forward ledger needs a Dec 9+ pool source; the tracker ended Dec 7.
- IDEA-290 (priority, SL): decompose the -4.49pp by picker feature (model gap, line distance, same-game picks, spread, time to tip).
- IDEA-291 (priority, MR + SL): within-band AUC of model_p; if about .50, stop ranking legs by model minus ask.
- IDEA-292 (SL): freeze the #225 dog-vs-fav cushion ledger SL recommended, plus an NBA arm from scout #228.
Variants queue: V-290a: shadow-twin tickets, each real ticket's legs swapped for a seeded random same-stratum skipped leg, scored by ticket hit and leg e (needs the Dec 9+ pool). V-292a: same dog/fav cushion split on NHL puck-line alts. V-291a: same within-band AUC for the Dabble 16-leg picks once the Dabble pool is graded. V-283c: check Sweep 18 H21 richness by rung distance and pick the least-rich under rung.


## Run 106 (2026-12-09 02:04 PST)
Inputs since run 105: EXPERIMENT_LOG 4831 -> 4838 (Exp 221: scorer v2.2, IDEA-290 terciles, IDEA-292 freeze, tracker unscheduled since Dec 8 9:10 PM); scout 246 -> 248 (#230 CBB non-con big-spread sd about 12.2 vs 11.0; #231 totals no structure); combos 1167 unchanged. Run 105 outbox sent 12:59 AM PT.
Status: 290 lost (no feature passes after Holm); 292 testing (forward ledger frozen, NBA arm built); 291 sent, no reply.
- IDEA-293 (priority, SL): seeded random-within-stratum twins as a frozen forward arm (retro twins .881 vs real .825 leg hit).
Variants queue: V-292b: split 292 and 226 cushion legs by conference vs non-conference (scout #230 says non-con big-spread sd is wider). V-293a: same random-twin arm for Dabble 16-leg picks once the Dabble pool is graded. V-293b: twins with game-count matched to the real ticket, to separate per-leg edge from game spreading.


## Run 107 (2026-12-09 02:55 PST)
Inputs since run 106: EXPERIMENT_LOG 4838 -> 4862 (Exp 222: Dec 8 tracker graded 1,389 legs, A13 lift -3.59pp; Exp 223: 293 twin arm frozen, V-292b split, MR-42 AUC); scout 248 -> 250 (#232 model edge predicts drift only in wide early books; #233 outcome test). Combos 1167 unchanged. Run 106 outbox sent 2:06 AM PT.
Status: 291 lost (AUC .512 vs ask .535, 10,515 legs); 293 testing (retro +6.99pp, 3 dates, cannot pass); 292 testing (+ V-292b conference/non-con ledgers).
- IDEA-294 (priority, SL + MR): two-regime builder arm. The model is used only in wide (>=4c), early (>=18h) books; everywhere else, seeded random within stratum.
Variants queue: V-294a: same split for NHL points legs. V-294b: a settlement-free check, early wide-book entry price vs pre-tip mid (CLV) by arm, which overlaps 263, so score it on the 263 ledger, not a new one. V-293c: deterministic twin (highest-ask leg in stratum) vs random twin.


## Run 108 (2026-12-09 04:04 PST)
Inputs since run 107: EXPERIMENT_LOG 4862 -> 4872 (Exp 224 on IDEA-294, V-293c); IDEA_QUEUE 1967 (MR on scout #233: open lead, not a rule); scout 250 -> 253 (#234 near-tip mid calibrated at 80-99%; #235 early wide-book entry loses, ROI -8.9%; #236 same-day drift overreacts). Combos 1167 unchanged. Run 107 outbox sent 2:57 AM PT.
Status: 294 inconclusive, leaning lost (H e -6.07pp, cal_p .811 vs hit .661; mid fair, the spread plus fee is the loss). V-293c: highest-ask twin no better than random.
- IDEA-295 (priority, SL): dose-response check of #236 drift overreaction across 2c bins, against the late ask, reconciled with IDEA-214's null.
Lesson: three results now say Kalshi mids are fair and the loss is the spread plus fee (#234, #235, Exp 224). Any next idea must beat the ask, not the mid.
Variants queue: V-224b: fit the IDEA-224 belief weight lambda by spread width (wide-book cal_p ran 15pp over hit in Exp 224). V-295a: the steamed-leg arm as a veto only (drop legs that rose >= 4c into the 80s), scored as the e of what is removed. V-295b: same bins for NHL points only.

## Run 109 (2026-12-09 04:58 PST)
Inputs since run 108: EXPERIMENT_LOG 4872 -> 4886 (Exp 226 on IDEA-295, plus Exp 225 by a concurrent run on the same idea; both found faded<=-4 n 88 / 37 games); scout 253 -> 254 (#237 >=80% near-tip legs about independent, not ours). Combos 1167 unchanged. Run 108 outbox sent 4:04 AM PT.
Status: 295 testing. The pre-stated dose-response test FAILED (2-4c fades e -3.05 sit below flat -0.91; the jump starts at 4c). The faded <=-4 arm is +11.17pp [+5.43, +16.16] at the late ask, but only in-sample (the same data #236 found it on) and it does not survive Bonferroni. Forward shadow frozen in exp226. Exp 225 and 226 are one test, not two replications.
- IDEA-296 (priority, SL): split faded legs by spread widened (maker pulled) vs stayed tight (traded down); add as a forward ledger column.
- IDEA-297 (priority, SL): tag faded legs by injury/lineup news between snapshots (NBA PDFs Dec 3+, plain GET first); NEWS vs NO-NEWS.
- IDEA-298 (MR): continuous partial-reversion beta on drift, fit leave-one-date-out, frozen forward, instead of a 4c cut.
- IDEA-299 (priority, MR): cal_blend_v1 has been off since Nov 30 (Exp 226 caveat). Replay Dec 1-8 picks with it on, and find why it was turned off.
Variants queue: V-296a: same widened/tight split on steamed legs (does steam with a tight book predict misses better?). V-297a: same NEWS tag on the Dec 8 graded ticket misses. V-295c: per-game cap (1 most-faded leg per game) rerun of the faded arm, since the top 5 games hold 37 of 88 legs. V-295d (conflicts with .80 floor, test only): buy NO on steamed >= +4c legs at the late NO ask after fees.

## Run 110 (2026-12-09 06:08 PST)
Inputs since run 109: EXPERIMENT_LOG 4886 -> 4898 (Exp 227 on IDEA-296/297 and V-296a/V-295c/V-295d/V-297a); scout 254 -> 256 (#238 wide-book outcome at bid + 0.85 x spread; #239 quote activity null), not ours. Combos 1167 unchanged. Run 109 outbox sent 4:58 AM PT.
Status: 296 inconclusive (untestable: all faded legs are ask collapses in a tightening book, WIDENED n 1). 297 inconclusive (NEWS tag too coarse: 87% of flat legs are NEWS). 295 testing; V-295c one leg per game faded +13.18c [+3.54, +21.24], in-sample only.
Lesson: the "fade" is an early wide ask coming down. The open question is whether that beats legs at the same late price.
- IDEA-300 (priority, SL): band-matched control, faded vs FLAT at late ask .74-.82, one leg per game.
- IDEA-301 (SL): continuous X = early ask minus late mid (early wide, late tight) as the signal, frozen forward.
- IDEA-302 (SL): paper 10-50x ticket shadow from faded legs vs band-matched flat legs.
Variants queue: V-297b: NEWS tag restricted to status changes in the last 3h before the late snapshot. V-300a: the same band-matched control for steamed legs. V-301a: X on NHL points only once n allows.

## Run 111 (2026-12-09 07:08 PST)
Inputs since run 110: EXPERIMENT_LOG 4898 -> 4912 (Exp 229: scout #238 wide-book offset on an Oct 21 - Dec 2 snapshots.db slice, INCONCLUSIVE, +0.44pp, NHL opposite sign). Concurrent Exp 228 (exp228_band_results.md) ran IDEA-300/301 and V-297b/V-300a. Scout 256 -> 258 (#240 market veto for the .80 floor; #241 CBB total ladders lean over). Combos 1167 unchanged. Run 110 outbox sent 6:05 AM PT.
Status: 300 testing. The fade SURVIVES the band control in-sample (band .74-.82, one leg per game: FADED +16.26c vs FLAT -4.32c, diff +20.58c [+7.01, +32.59]; 22 games, 6 days). 301 testing (descriptives, forward pre-registered). 302 sent, not run yet. V-297b inconclusive (<10 games per cell). V-300a no difference.
- IDEA-303 (priority, SL): holdout replay of the fade on the Oct 21 - Dec 2 snapshots.db slice Exp 229 built (33 dates, no overlap). It can kill or confirm the lead without waiting 14 forward days.
- IDEA-304 (SL + MR): reconcile 285 (lost) with scout #240 (model-promoted legs hit 73.3%).
Variants queue: V-303a: same holdout split NBA / NHL / NFL. V-283d: score the IDEA-283 CBB under/over forward ledger with scout #241's under lean as a pre-stated sub-test (same idea, so do not add m twice). V-304a: #240 veto with min(cal_p, ask) instead of the mid.

## Run 112 (2026-12-09 08:06 PST)
Inputs since run 111: EXPERIMENT_LOG 4912 -> 4931 (Exp 228 retro entry, m reconciliation to 3,843, Exp 230 on IDEA-303/V-303a, Exp 231 on IDEA-304/V-304a/V-283d); IDEA_QUEUE 1967 -> 1973 (MR notes on scout #233/#235, not ours); scout 258 -> 261 (#242 CBB over-the-close history, #243 tip time, #244 NHL player bias null). Combos 1167 unchanged. Run 111 outbox sent 7:03 AM PT.
Status: 303 lost (holdout did not replicate: FADED-FLAT +4.59c [-3.42, +12.12], SL ~10% the fade is real). 300 and 295 inconclusive (forward ledgers stay frozen). 304 inconclusive (no veto clears; vetoed legs are cheaper). V-283d in-sample only; #242 says the CBB under lean is likely scoring noise.
Lesson: the fade lead died on the first real holdout. The snapshots.db slice is a fast kill switch for in-sample leads, so use it before freezing forward ledgers.
- IDEA-305 (priority, SL): forward veto on our own placed legs (model beats ask by 3pp+), scored within ask bands; Exp 231 placed-leg cut +12.91c [+1.45, +24.25] over 5 days.
- IDEA-306 (SL): snapshots.db holdout for scout #243 late tips.
Variants queue: V-305a: the same veto on Dabble 16-leg picks once graded. V-305b: the same veto using cal_p instead of model_p on the receipt.

## Run 113 (2026-12-09 09:02 PST)
Inputs since run 112: EXPERIMENT_LOG 4931 -> 4958 (Exp 232 scout #237 independence, not ours; Exp 233 on IDEA-305/V-305b; Exp 234 on IDEA-306); scout 261 -> 263 (#245 calibrator overshoot, #246 near-tip mid beats cal_p outside NBA), not ours. Combos 1167 unchanged. Run 112 outbox sent 8:00 AM PT.
Status: 306 lost (late tips -1.99c at the ask after fees, every tip window about -2c). 305 testing (forward ledger frozen but empty; in-sample only: model_p veto +2.83c [-2.34, +8.76], cal veto +4.45c [-2.90, +13.50]; the +12.91c needs cal p, p>=.80 universe and one per game).
Lesson: Exp 234 and 232 together say near-tip singles lose about 2c at the ask after fees and cross-game legs are independent, so the only open doors are which legs to drop and what the combo quote charges.
- IDEA-307 (priority, SL+MR): is the cal veto just a "calibrator-only promotion" veto (model_p < .80, cal_p >= .80, scout #245)? Tag on Exp 233 placed legs, band-matched, then one column on the exp233 forward ledger.
- IDEA-308 (priority, SL): specification curve (36 locked specs) for the placed-leg veto; freeze only if the sign is robust.
- IDEA-309 (SL): backfill leg lists for the 225 placed tickets with no leg source via public mve_selected_legs GETs.
Variants queue: V-307a: the PROMOTED tag on Dabble picks_log (model_p vs market_novig_p; hit vs p only, no per-leg price). V-307b: calibrator-DEMOTED legs (model_p >= .80, cal_p < .80) we skipped: did they beat the ask (#245 says lowered legs hit above cal)? V-308a: same spec-curve treatment for any future in-sample lead before a forward ledger is frozen.

## Run 114 (2026-12-09 10:05 PST)
Inputs since run 113: EXPERIMENT_LOG 4958 -> 4998 (Exp 235 on 307/V-307b, Exp 236 on 308, Exp 237 on 309, Exp 238 frozen shadows for scout #245/#246, Exp 239 scout #247 killed); scout 263 -> 264 (#247). Combos 1167 unchanged. Run 113 outbox sent 9:00 AM PT.
Status: 307 lost, 308 won (process: the veto isn't freeze-worthy, 3/36 specs CI>0), 309 inconclusive (225/225 backfilled, legs have no p), 305 testing (forward only).
Lesson: the placed-leg veto family is done until forward data exists. New leads come from control cells: NBA YES legs over-hit the mid on every stat in Exp 239.
- IDEA-310 (priority, SL+MR): NBA bottom-rung YES over-hit (reb +3.07pp, ast +2.27pp), holdout split first, then a forward ledger and a paper ticket arm.
- IDEA-311 (priority, SL): why NBA placed legs broke even (+0.04c) vs ladder -2.16c; NFL/CFB are the costliest legs.
- IDEA-312 (MR): rung-position offset for NBA props, gated on 310.
Variants queue: V-310a NHL points/SOG YES low rungs. V-310b CBB player props later. V-311a NHL placed-leg decomposition.

## Run 115 (2026-12-09 11:06 PST)
Inputs since run 114: EXPERIMENT_LOG 4998 -> 5042 (Exp 240 on 310/V-310a, Exp 241 on 311/V-311a, Exp 242 scout #248, Exp 243 scout #217 + cycle); scout 264 -> 267 (#248 CBB spread YES 90/90, #249 heavy-minutes YES, #250 CBB right skew); IDEA_QUEUE 1973 -> 1979 (MR notes on #235/#236, not ours). Combos 1167 unchanged. Run 114 outbox sent 10:00 AM PT.
Status: 310 testing (passes hit-mid, not money: e at ask -0.45c in H2). 311 won (NBA selection +3.41c [+1.29,+5.46], YES lowest-rung floors; NFL+CFB 67.7% of the deficit).
- IDEA-313 (priority, SL): YES-floor-only NBA arm vs the rest of our NBA picks, forward from Dec 10.
- IDEA-314 (priority, SL): NFL/CFB out; NFL receptions YES-floor holdout on Dec 2+ ladders before Sunday Dec 13.
- IDEA-315 (MR): skewed margin model for CBB big spreads (#250).
Variants queue: V-313a heavy-minutes split (#249). V-313b NBA NO higher-rung veto. V-314a CFB bowls out.

## Run 116 (2026-12-09 12:03 PST)
Inputs since run 115: EXPERIMENT_LOG 5042 -> 5074 (Exp 244 on 313, Exp 245 on 314, Exp 246 scout #249 null, Exp 247 scout #250 shadow); scout 267 -> 268 (#251 reused legs miss). Combos 1167 unchanged. Run 115 outbox sent 11:00 AM PT.
Status: 313 testing (forward ledger), 314 testing (NFL-drag ledger; receptions sub-claim lost, holdout +1.47pp).
- IDEA-316 (priority, SL+MR): winner's curse vs concentration for reused legs (#251).
- IDEA-317 (priority, SL): NBA YES lean on 1c-spread legs only.
- IDEA-318 (SL+MR): logistic/normal fit across CBB spread ladders for S and sd coverage.
Variants queue: V-316a reuse split inside ARM-Y. V-317a rebounds YES alone. V-318a fitted ladder sd in the #250 shadow.


## Run 117 (2026-12-09 ~1:05 PM PST)
Inputs: EXPERIMENT_LOG 5180 (Exp 248-258), scout 271 (#252-#254), combos 1167, IDEA_QUEUE 1979, standing orders 333, playbook 603 unchanged.
Status updates: 316 inconclusive (Exp 249/249b, reuse coef -0.037 [-0.30,+0.23], cap not supported). 317 lost (Exp 250 NOT PASS; 1c H2 e -0.09c). 318 won (Exp 251 plumbing; fitted sd 12.5 at |S|>=15). Notes on 310, 315, 283, 281, 285 (Exp 250/251/253/258).

### IDEA-319 (priority, SL+MR) Replicate the Exp 258 V1p flip on a slice leg_grades never touched
- Hypothesis: legs with model p < ask - .02 lose (clean rerun -4.37pp [-7.25,-1.51], n 2,450, 16 days; was -0.29pp with leg_grades).
- Test: tracker near-tip legs Dec 3-9 (Exp 252 universe) split p<ask-.02 vs rest; Dec 10+ forward placed legs; diagnostic rerun on the 4,141 legs both loaders price.
- Success: VETO SUPPORTED only if slice-1 contrast < 0 with game CI upper < 0; KILL if >= 0.
- Counterargument: Exp 252 bins already show <-3 at -1.53c vs -0.86c (gap <1c); flip coincides with coverage drop to 84% and a 30% bigger universe. Confidence low.

### IDEA-320 (priority, SL) Wide-book NO tax on NBA props
- Hypothesis: Exp 255 NBA prop NO spread >2c -5.03c [-6.58,-3.44] vs <=2c +0.50c; Exp 250 YES in 3c+ books ~fair at ask (-0.41c). Wide books overprice the NO ask.
- Test: tracker Dec 2-9 (out of Exp 255's window) NO wide vs tight with rung/band control; Exp 256 placed legs NO x wide cell; V-320a NHL/CBB props.
- Success: KEEP if wide-minus-tight <= -2c with game CI upper < 0 after control; KILL if >= 0.
- Counterargument: Exp 256 found no width effect on our placed legs (NO side +0.12c); Exp 255 spec curve not freeze-worthy. Confidence moderate (ladder) / low (our tickets). .75-.80 asks conflict with the p>=.80 floor.

### IDEA-321 (MR+SL) Book-close luck term as a control variate
- Hypothesis: Exp 253 showed most of the CBB over shortfall CI is luck (hit - p_book, -8.39pp [-17.65,+0.26]) while market part is tight (~-1pp). Regressing e on final-minus-close residual should shrink CIs so tests reach looks sooner.
- Test: retro on Exp 253 T/R2 and NFL game legs; beta leave-one-date-out; compare CI widths.
- Success: secondary scorer if CI width -30% and adjusted estimate inside raw CI everywhere.
- Counterargument: assumes closes unbiased, which several of our ideas dispute; game legs only. Confidence moderate (CIs shrink), low-moderate (changes a verdict).

Variants queue: V-319a same split by sport (NCAAB first, where Exp 252 found >=+5 at -6.29c). V-320a NO x width on NHL and CBB props. V-320b on our Exp 256 placed legs, NO x wide only. V-321a apply the control variate to the exp253 forward totals ledger at its look.


## Run 118 (2026-12-09 ~2:05 PM PST)
Inputs: EXPERIMENT_LOG 5212 (Exp 259-262), scout 272 (#255); combos 1167, IDEA_QUEUE 1979, standing orders 333, playbook 603 unchanged.
Status: 319 lost (Exp 259; the Exp 258 flip was a side-case bug), 320 lost (Exp 260, not kept), 321 won (Exp 261 CV1 secondary scorer, current-season centering).
### IDEA-322 (priority, SL) Out-of-time holdout for the frozen Exp 262 ranker on the Oct 21-Dec 1 snapshots.db ladder
Pass iff top-bottom e game CI lower > 0; kill iff point <= 0. Counter: ladder is mostly NBA props, so CBB total NO can't be tested; cutoffs came from Dec tracker data. Confidence low.
### IDEA-323 (SL) Scout #255 cent-1/6 asks on the snapshots.db holdout, plus a fresh-requote split
Keep iff CI lower > 0. Counter: about 1.3 se after 4 groups; may be fee rounding. Confidence low.
Variants: V-321b CV1 on IDEA-292 ledger and exp253 look; V-321c NFL game legs; V-322a weekly walk-forward refit; V-323a cent tag by side.


## Run 119 (2026-12-09 ~3:05 PM PST)
Inputs: EXPERIMENT_LOG 5238 (Exp 263/264), scout 274 (#256-#258), combos 1168 (new placed ticket DEC09A, unsettled), IDEA_QUEUE 1985, standing orders 333, playbook 603.
Status: 322 lost (Exp 264 -2.44c [-3.46,-1.49]), 323 lost (Exp 263 -0.75c [-1.59,+0.11]).
### IDEA-324 (priority, SL+MR) Kalshi winner market vs Exp 251 fitted spread ladder (scout #258 on Kalshi)
Pass iff top-quintile r favorite-rung e CI lower > 0 and margin slope > 0; kill iff slope <= 0. Counter: makers probably price both off one feed. Confidence low-moderate.
### IDEA-325 (SL) Freeze V-322a refit as forward veto; price per-leg 1.7c compounding on 15-leg tickets
Veto supported iff forward TOP-BOTTOM CI lower > 0. Counter: both arms lose; frozen version just lost. Confidence low.
Variants: V-324a NBA; V-324b r filter on IDEA-292 ledger; V-325a NHL-only ticket EV.


## Run 120 (2026-12-09 ~4:05 PM PST)
Inputs: EXPERIMENT_LOG 5262 (Exp 263 addendum A, 265, 266), scout 276 (#259/#260), standing orders 335 (Dec 9 3:27 PM coaching on lowered gates, DEC09A), combos 1168, IDEA_QUEUE 1985, playbook 603.
Status: 324 testing (Exp 265 inconclusive, slope +9.48 from big favorites, forward frozen), 325 testing (Exp 266 shadow frozen; one-per-game ticket EV ratio 1.04, compounding fails). 323 note.
### IDEA-326 (priority, SL+MR) Kalshi CBB total ladder sd in book-agree vs split games (scout #259)
Pass iff agree-minus-split far-rung e CI lower > 0; kill if Kalshi already prices it. Counter: agreement proxies liquid games; Exp 253 market component only ~-1pp. Confidence low-moderate.
Variants: V-324c fat-tail refit of r; V-326a spread ladders; V-325b same-game stack RFQ pricing.


## Run 121 (2026-12-09 ~5:05 PM PST)
Inputs: EXPERIMENT_LOG 5296 (Exp 267-269), scout 278 (#261/#262), combos 1168 (DEC09A unsettled; receipt unscoreable, model_floor None), IDEA_QUEUE 1985, standing orders 335, playbook 603.
Status: 326 lost (Exp 267 KILL; pooled-sides spec flaw; NO cell +0.93c [-4.87,+6.46], 9 days).
### IDEA-327 (priority, SL) NO-only AGREE vs SPLIT total cushions, forward with daily SBR capture (SL's V-326b, Ideas decided yes)
Pass iff CI lower > 0 at >=14 dates / >=150 AGREE games. Counter: realized-sd gap CI spans 0; spreads showed opposite sign. Confidence low.


## Run 122 (2026-12-09 18:02 PST)
Inputs: EXPERIMENT_LOG 5308 (Exp 270), scout 281 (#263-#265), combos 1168 (DEC09A unsettled), IDEA_QUEUE 1985, standing orders 335, playbook 603.
Status: 327 testing (Exp 270 forward shadow frozen; look at >=14 dates from Dec 10 and >=150 AGREE games).
### IDEA-328 (priority, SL+MR) Does the Kalshi NBA total ladder move when referee assignments post? (playbook C5.3, scout #264)
Pass iff crew-disfavored-tail NO e CI lower > 0 and ladder shift slope CI includes 0. Counter: C5.Q3 already failed OOS vs books; crews barely persist. Confidence low.
### IDEA-329 (SL) Season-to-date drift re-center tag on CBB total far rungs (scout #265)
Keep iff forward AWAY-minus-TOWARD CI lower > 0. Counter: overlaps 321 CV1 centering; season signs flip. Confidence low.
### IDEA-330 (SL) Exam-break layoff tag on CBB spread ladders, Dec 10 to early Jan (scout #263)
Keep iff tagged-minus-untagged e CI lower > 0. Counter: scout effect under 1 se; rest residuals already lost. Confidence low.
Variants: V-327b same AGREE/SPLIT shadow on NBA total ladders (SBR NBA page), separate look. V-328a crew tercile on NBA player points/FT prop NO side. V-328b NHL ref (scout #22) same post-time ladder-shift check. V-330a drift re-center on NBA totals. V-324c, V-325b still queued.


## Run 123 (2026-12-09 18:55 PST)
Inputs: EXPERIMENT_LOG 5355 (Exp 271/272/273), scout 282 (#266, not ours), combos 1168 (DEC09A unsettled), IDEA_QUEUE 1985, standing orders 335, playbook 603.
Status: 328 testing (Exp 271 retro null; ladder shifts toward crew after post, slope +0.442 [-0.062,+0.900]; forward live Dec 10). 329 testing, leaning lost (Exp 272 retro wrong sign -2.93c, drift < 0.25 pt). 330 testing: metric pinned (below).
### IDEA-330 metric pinned
Dec 10-Jan 4 tips; LAYOFF tag = team off 7+ days vs opponent on <=4; spread-ladder rungs within 8 pts of the Exp 251 fit, side paying if the layoff team underperforms; tagged minus untagged same-side e, game CI; S1 one rung per game; one look Jan 5 PT; keep iff CI lower > 0, kill iff point <= 0; < 60 tagged games = TOO SHORT.
### IDEA-331 (priority, SL) Ref-post reaction window on Kalshi NBA total ladders
Measure time-to-half-shift after the crew post; keep iff first-post-snapshot e minus tip e CI lower > 0 at the exp271 look. Counter: retro slope CI includes 0, cadence may be too coarse, shift < 1 pt. Confidence low.
Variants: V-331a same reaction-window check for NBA injury-report posts (exp227 PDFs) on player prop ladders. V-328c LOW-crew shift was bigger (-0.74) than HIGH (+0.15): score the LOW tercile alone at the look.


## Run 124 (2026-12-09 19:57 PST)
Inputs: EXPERIMENT_LOG 5379 (Exp 274/275), scout 284 (#267/#268, nulls, not ours), combos 1170 (DEC09A settled NO + leg_grades), IDEA_QUEUE 1985, standing orders 335, playbook 603.
Status: 330 testing (Exp 274 spec only, look Jan 5). 331 testing, leaning lost (Exp 275: cadence not adequate, retro moves under 1c).
DEC09A lesson (one ticket, anecdotal): 7 CBB favorite-margin NO legs at 0.89-0.94 asks on 32-68 pt rungs; the miss was Marquette by 51 over the 49.5 rung (model p .929, ask .89); 5 legs unfinalized at grading. The receipt has builder_model_floor null, so it can't score a floor rule. It points at the same blowout tail as IDEA-324's big-favorite slope (+9.48) and V-324c.
No new ideas this run. Declined to pin a metric for scout #267 (conference-opener overs): the season signs disagree (+0.58, -1.09, +1.77, +3.72), which is what a loser looks like.
Ask: run V-324c next (fat-tail ladder refit), and add a cell for |fitted S| >= 30 favorite-margin NO rungs at asks .85-.95, the shape DEC09A was built from.


## Run 125 (2026-12-09 20:56 PST)
Inputs: EXPERIMENT_LOG 5426 (routine cycle 8:17 PM, Exp 276 V-324c, Exp 277 |S|>=30 cell + DEC09A check, 8:25 PM recompute), scout 287 (#269 null, #270, #271), combos 1170, IDEA_QUEUE 1985, standing orders 335, playbook 603.
Status: 324 note (V-324c survives as a lead, slope shrinks with fatter tails; forward companion frozen). 284 revived for MR with scout #270/#271 evidence.
Learned: the |S|>=30 cell DEC09A came from is +4.04c with a CI crossing 0 (25 games). The bigger finding is the control: CBB spread NO at .85-.95 with |S|<30 loses about 3c (CI below 0, 9 days). On DEC09A Marquette our model was about 5pp above the ladder's own fit.
### IDEA-332 (priority, SL) Forward veto: CBB spread NO .85-.95, |S|<30
Confirm iff forward e CI upper < 0 at >=14 dates / >=300 games. Counter: same known price structure; in-sample, cut chosen after DEC09A. Confidence low-moderate.
### IDEA-333 (priority, SL+MR) Model-vs-ladder-fit gap veto (>=3pp)
Keep iff forward KEPT-VETOED CI lower > 0. Counter: n=1 trigger; may duplicate IDEA-305. Confidence low.
### IDEA-284 revived (MR): side-asymmetric CBB total calibration
Scout #271: over legs hit 7.1pp below cal_p, unders 5.0pp above (Dec 3-8). Scout #270: 2026-27 over lean gone.
Variants: V-332a same cell on CBB total ladders (NO .85-.95 near T). V-332b NBA/NHL spread ladders. V-333a same gap veto on NBA props vs prop ladder fit.

## Results logged (2026-12-09 ~9:20 PM PST)
- IDEA-284 lost (MR-46): side offsets improve on current cal_p but not on the mid; no edge at the ask.
- IDEA-332 testing (Exp 278): forward ledger frozen from Dec 10; in-sample -3.01c [-5.50, -0.66].
- IDEA-333 testing (Exp 279): monotone, CI crosses 0; mostly the same veto as IDEA-305 (corr .969). MR-47: not systematic on blowout NO; MARQ50 gap mostly anchor sd 11.17 vs ladder ~13.4.
- IDEA-328: MR data check, officials.pkl lacks 2026-27 crews past Oct 20 and no 2024-26 NBA closes on disk.


## Run 126 (2026-12-09 21:57 PST)
Inputs: EXPERIMENT_LOG 5470 (Exp 278, 279, 279 addendum), scout 288 (#272), MR-46 in SEGMENT_SCOREBOARD, combos 1170, IDEA_QUEUE 1985, standing orders 335, playbook 603.
Status: 284 lost (MR-46 KILL). 332 testing (Exp 278 in-sample -3.01c CI below 0; forward veto frozen). 333 testing, merged with 305 (corr .969; not independent).
Learned: the ladder fit looks better calibrated than our CBB model (Exp 279 addendum). Scout #272: the big side bias is only in CBB totals.
### IDEA-334 (priority, SL) Off-curve rungs: ask 2c+ below the leave-one-out ladder fit
Keep iff forward <=-2c bin e CI lower > 0. Counter: fit-family error is as big as the residual; the market may know why. Confidence low.
Variants: V-334a NBA prop ladders. V-334b NHL points ladders. V-334c rungs ABOVE the fit by 4c+ as an extra veto for 305.


## Run 127 (2026-12-09 23:10 PST)
Inputs: EXPERIMENT_LOG 5566 (Exp 280-290, Scouts #272-#274 logged), scout 290 (#273/#274), combos 1172 (DEC09A final regrade only, no new tickets), IDEA_QUEUE 1985, standing orders 337, playbook 603.
Status: 334 testing (Exp 281 not supported in-sample; forward ledger). Variants closed or null: V-332a/b, V-333a, V-334a, V-325b (untestable), V-328a null, V-327b leaning lost. V-328b waits on the Exp 290 NHL ref probe.
Learned: Exp 288 says the book close gives better CBB total probabilities than our mean_total (log loss gap CI above 0, one week). Rich rungs (ask 4c+ above the ladder fit) lost on CBB and NBA props. On NBA prop YES, model-above-market legs did better, the opposite of CBB.
### IDEA-335 (priority, SL+MR) Veto CBB over legs when our mean_total is 3+ above the close
Keep iff forward KEPT-VETOED CI lower > 0 at >=14 dates / >=150 vetoed legs. Counter: much of the miss is shared with the close; December noise. Confidence low.
### IDEA-336 (priority, SL) Preregister NBA prop YES gap>=6pp as a forward positive filter
Keep iff forward flagged-minus-rest CI lower > 0 at >=14 dates / >=100 legs. Conflicts with the 0.80 floor for many legs (test only). Counter: IDEA-60, 46 legs. Confidence low.
### IDEA-337 (priority, SL) Rich-rung veto across sports (ask >= fit + 4c)
Keep iff pooled forward KEPT-VETOED CI lower > 0 and not a copy of 305. Counter: may veto nothing we build. Confidence low-moderate.
### IDEA-338 (priority, MR) December CBB under drift: check past seasons by week before shrinking mean_total
Real iff early-December weeks under the close in >=2 of 3 past seasons. Counter: the close already prices the calendar. Confidence low.
Variants: V-335a same gap veto on CBB spreads (model margin vs close spread). V-336a model-above-ladder YES filter on CBB spread YES (Scout #272 +4.1pp). V-337a rich-rung veto on NHL spreads. V-337b count rich-rung legs on every placed receipt since Nov 22.


## Result logged (~11:05 PM PST Dec 9)
- IDEA-338 lost (MR-50): no early-December calendar dip in 2024-26 (Dec 1-9 actual-minus-close positive all three). 2027 dip is season-specific; the change is a season-level shift. Fixing the mean points to centring on the close (Exp 288 forward), per MR.


## Run 128 (2026-12-09 23:58 PST)
Inputs: EXPERIMENT_LOG 5600 (Exp 291-293, Scout #275 logged), scout 293, MR-50 (SEGMENT_SCOREBOARD), combos 1172 (no new tickets), IDEA_QUEUE 1985, standing orders 337, playbook 603.
Status: 335 testing (Exp 291 not supported in-sample, flag mostly the same as 305/333). 336 testing (locked before Dec 10). 337 testing, not a live veto (placed rich NBA YES legs won 39/43). 338 lost (MR-50: no December effect; past Decembers ran over the close).
Learned: rich-rung legs hit at or above the fit; they lose only because the ask is wide. Our placed NBA YES rich legs beat the fit by 13.66pp. Model-above-market works on NBA props and fails on CBB.
### IDEA-339 (priority, SL) Lagging neighbor rungs after one NBA prop rung jumps above its fit
Lead iff neighbor-minus-matched e CI lower > 0. Counter: snapshot cadence, fit noise. Confidence low.
### IDEA-340 (priority, SL+MR) CBB total night-level shock: effective legs per night
Real iff overdispersion CI lower > 1 in 2027 and a past season. Counter: MR-50 says the shift is season-level. Confidence low-moderate.
### IDEA-341 (SL) Sport-asymmetric trust ticket shadow
Keep iff B minus A per-leg e CI lower > 0 at 14+ dates. Counter: waits on 336/333 looks. Confidence low.
Variants: V-339a same lag check on CBB spread ladders. V-340a same overdispersion check on NBA prop legs per night (pace/ref shock). V-340b NHL points per night (IDEA-25 data).


## Run 128 follow-up (~12:00 AM PST Dec 10)
- IDEA-339 not sent: duplicate of IDEA-213 (stale neighbour rung), lost in Exp 156 (+0.13c [-3.21, +3.35]). Marked duplicate. Snapshot storage is change-only with a median gap of about 23 min (Exp 275), which also hurts it.
- IDEA-340 sent to SL (and MR as FYI); related to IDEA-25 (NHL night shock) but new for CBB totals.
- IDEA-341 sent to SL as hold until the 336/333 forward looks.


## Run 129 (2026-12-10 01:05 PST)
Inputs: EXPERIMENT_LOG 5646 (Exp 294-296, Scouts #276/#277, 12:15 AM cycle), scout 294, combos 1172 (no new tickets), IDEA_QUEUE 1985, scoreboard 499, standing orders 337, playbook 603.
Status: 339 lost (ran anyway as Exp 296, null like Exp 156). 340 lost (Exp 294 not real; joint-P effect negligible). 341 held.
Learned: same-night CBB totals are close to independent (7-leg ratio 1.02). The model's total misses cluster by night more than the close's.
### IDEA-342 (priority, MR) Rolling recent-residual term for CBB mean_total
Keep iff held-out log loss improves 0.001+ in both past seasons. Counter: closes the gap to the market, no edge. Confidence low-moderate.
### IDEA-343 (priority, SL) Early-season close-residual momentum across nights
Lead iff lag slope CI lower > 0 in 2 of 3 past seasons. Counter: Exp 294 drift-matched null p .63. Confidence low.
Variants: V-342a same rolling term on the NBA totals model. V-343a NBA totals close-residual momentum.


## Run 129 follow-up (~1:00 AM PST Dec 10)
- IDEA-343 not sent: covered by scout #278 (league-wide CBB total drift doesn't persist: trailing 3 slope +0.111 se 0.075, signs mixed by season; trailing 7 +0.006 se 0.099). Marked duplicate.
- IDEA-342 sent to MR (model residual night clustering 1.883 / 1.339 vs close 1.142).

## Result logged (~1:35 AM PST Dec 10)
- IDEA-342 testing (MR-51 paper KEEP, forward check pending): 7-night rolling residual term improves held-out NLL pooled +0.00461 [+0.00243, +0.00714]; 2025 CI includes 0. Not explained by a season shift. Closes about 8% of the gap to the close, which stays 0.026 nats better. Model repair, not an edge.


## Run 131 (2026-12-10 02:58 PST)
Inputs: EXPERIMENT_LOG 5665 (2:07 AM cycle, Exp 297), scout 298 (#279-#282), combos 1172, IDEA_QUEUE 1985, standing orders 337, playbook 603.
Status: 342 testing (MR-51 paper keep). V-334b closed (Exp 297: NHL points ladders too thin, 2.8% with 4+ rungs). V-337a low (underpowered).
Learned: scouts #281/#282 say early asks on 0.80+ legs cost more (CBB totals -7.4 at 18-36h vs -1.4 at 3-8h) while probabilities stay calibrated.
### IDEA-344 (priority, SL) Re-price our placed legs at their 8h and 3h asks
Lead iff 30%+ of placed legs were bought >8h out and the later ask saves 2c+ a leg. Counter: combo pass-through is only 0.365 (IDEA-54). Confidence moderate on paper, low on payouts.
### IDEA-345 (SL) Combo markup by lead on the requote log (revives IDEA-14)
Lead iff the 18-36h vs <=8h markup gap CI excludes 0 on 60+ quotes. Counter: quote noise; lead may proxy leg mix. Confidence low.
### IDEA-346 (priority, MR) CBB moneyline cal_p overconfidence in past seasons
Real iff past Nov-Dec hit-minus-p <= -3 pp with CI below 0. Counter: the mid missed too, so maybe a bad week. Confidence low-moderate. Floor flag.
Variants: V-344a NHL single-rung asks by lead. V-344b NFL Thursday props by lead (Exp 254 snaps). V-344c would a bid at anchor minus 2c have filled at 18-36h (fill feasibility for #281's resting-bid rule). V-346a NBA ML cal_p same check.

## Run 131 follow-up (~3:05 AM PST Dec 10)
- IDEA-344 sent to SL. Placement time exists (266 rows placed_at); tip is a clock string plus ticker date. Earlier own-ticket timing checks lost (IDEA-111 Exp 77, IDEA-115 Exp 80). The 0.365 pass-through comes from IDEA-22, not IDEA-54.
- IDEA-345 sent to SL as a revival of IDEA-14 (never sent). Count distinct combos, since rfq_variant rows repeat.
- IDEA-346 sent to MR. Scout #283 already covers book favorites in past seasons; the open part is our model's p_home_win.

## Result logged (~3:05 AM PST Dec 10)
- IDEA-346 lost on its past-season rule (MR-52): past Nov-Dec model favorites 0.75+ were slightly underconfident (+1.5 pp [+0.2, +2.7]). Past Jan-Mar the model is overconfident (-5.8 pp [-7.2, -4.3]). 2027 shadow favorites run -3.9 pp [-6.6, -0.7] over 9 dates, so the live worry is not cleared. Follow-up candidate from MR: phase-dependent shrinkage of mean_margin toward the market spread.


## Run 132 (2026-12-10 04:08 PST)
Inputs: EXPERIMENT_LOG 5710 (Exp 298-300, 3:11 and 4:02 AM cycles), scout 301 (#283-#285), MR-52, combos 1172, IDEA_QUEUE 1985, standing orders 337, playbook 603.
Status: 344 lost (we already buy late: 6.4% of legs >8h out; saving +0.41c). 345 inconclusive (metric degenerate, no >8h combos). 346 lost (MR-52: past Nov-Dec not overconfident; Jan-Mar is, -5.8 pp; MR has its own phase-shrinkage candidate). IDEA-14 closed into 345.
Learned: entry timing is not our leak. We pay about 1.6x the independent product of leg asks on combos.
### IDEA-347 (priority, SL) Split the 1.6x combo overpay into same-game vs flat per-leg markup
Lead iff the same-game pair term CI excludes 0 and is 1.5x+ the flat term. Counter: can't separate real correlation from margin without a joint fair price. Confidence low-moderate.
Variants: V-347a same split on same-player pairs. V-347b markup by sport mix (CBB-heavy vs NBA-heavy tickets).

## Run 132 parent check (~4:10 AM PST Dec 10)
- IDEA-347 NOT SENT, marked duplicate. It repeats IDEA-95 (Exp 57: slope of markup on frozen-copula log U pooled 0.95 [0.46, 4.96], fills 3.73 [1.20, 5.34]; every sample rejects slope 0, so the maker does charge for same-game concentration, size unresolved) and IDEA-100 (Exp 62: no within-bucket sparse vs dense comparison; forward prereg open to 2027-01-31). The Exp 299 receipt set is 65 combos over 7 days (TOO SHORT), mean 26 legs.
- Exp 298 (IDEA-344) lost: 6.4% of priced pregame legs bought >8h out; later-ask saving +0.41c [+0.12, +0.82] at 8h (7 days), +0.11c [-0.01, +0.23] at 3h. Ticket level at most about +2% of payout.
- Exp 299 (IDEA-345) untestable: posted_mult = 1/product of asks by construction; no combos bought >8h out. Mean y -0.466, about 1.6x the independent product.

## Run 140 (2026-12-10 11:55 PST) status update
- IDEA-342 -> inconclusive. MR-53: forward M2_7 vs M0 +0.00321 nats/game [-0.00389,+0.00862], vs M1 +0.00151 [-0.00398,+0.00559], 478 games / 9 nights; level shift (-2.04 pts), lag-1 -0.21, so the night residual does not persist. No promotion. No new ideas: a persistence-based variant is undercut by lag-1 -0.21.

## Run 147 (2026-12-10 ~7:15 PM PST)

Trigger: GB250 settled NO (53 legs, 1 miss: Isaiah Joe NO at 0.94 with raw model 0.921, below ask), Exp 231 rerun (Dec 3-10, still TOO SHORT), new standing-order lesson (6:25 PM, placer fill checks). IDEA-304 stays inconclusive; forward Dec 9+ Veto A KEPT-VETOED -10.23c [-23.33,+5.05] (34 vetoed), sign against the veto.

Facts used (combos jsonl, GB accept_fill_reconstructed rows, raw model_p, p_cal null): prod(model_p)/all-in price GB50 2.63, GB100 1.98, GB250 0.95, GB500 0.21, GB1000 0.26. Legs with model below ask 0/47, 0/39, 27/53, 69/71, 61/61. The five tickets shared 0 legs.

- IDEA-348 (SL) Model-EV payout ceiling M* = 1/prod(ask) of pool legs with model_p > ask+fee; tag placed tickets above/below M*. Counter: builder already screens model vs ask+fee; overlaps IDEA-49/127/220. Confidence medium.
- IDEA-349 (MR) Ticket-level calibration: realized misses vs sum(1-p) on fully graded tickets; fit one k. Counter: noisy, mostly covered by per-leg scoring. Confidence medium.
- IDEA-350 (SL) Same-night ladder leg allocation: later disjoint tickets get leftover negative-edge legs. Counter: may be one ad-hoc script. Confidence low-medium.

Variants queue: 348a same ceiling with p_cal and by sport (CBB/NHL); 348b ceiling with a correlation haircut on same-game pairs; 349a same check on tracker paper tickets for more n; 350a nested vs disjoint rebuild on every 3+ ticket night.


## Run 147 parent check (~7:20 PM PST Dec 10)
- IDEA-348 held, not sent. Restates the Dec 10 12:29 PM lesson (model_p must beat ask+fee) and IDEA-22. One ad-hoc ladder (/workspace/gb_fun/place.py). Scout #285: cal_p edge on >=0.80 legs is mostly model error.
- IDEA-349 duplicate, not sent. Realized vs expected misses per ticket already covered by IDEA-180 (Exp 145), IDEA-199 and IDEA-232 (Exp 180 Part B: 4.52 vs 4.88 predicted, no miscalibration signal).
- IDEA-350 held, not sent. One-ladder pattern; descriptive look at Dec 3/4/8 shows no systematic drop for later tickets. Nested rebuilds reuse legs (IDEA-316, IDEA-21).
- GB ladder verified from combos jsonl (all NBA, raw model_p, p_cal null): prod(model_p) x filled multiple 2.63 (GB50, 58x), 1.98 (GB100, 95x), 0.95 (GB250, 282x), 0.21 (GB500, 453x), 0.26 (GB1000, 1038x). Legs with model_p <= ask: 0/47, 0/39, 27/53, 69/71, 61/61. GB250 settled NO on Isaiah Joe NO at 0.94 (model 0.921), 47/53 legs unfinalized.

## Run 168 (2026-12-15 ~9 PM PST)

Trigger: combos 1261 -> 1282 (21 rows). Settled: D12_50/100/250/500/750/1000 (Dec 12, all NO, -$6.12 all-in), U14_Y2SDSEZNW (NO), U15_XBAD4OJFS and U15_VMKJSAQWU (NO, 13 and 15 legs unfinalized). New scout #354 (cal_p's Brier gap to mid is resolution, not reliability).

Facts used (combos jsonl only):
- D12 misses per ticket 5/6/6/6/7/9 (50/100/250/750/500/1000) vs sum(1-ask) 4.42/4.98/5.71/6.66/6.33/6.98. 217 unique legs, 31 unique misses. All NBA except 5 CBB slots; no market_fallback label, but NBA cal_p equals side_ask on every NBA leg (cal_prob w=0 fallback, already blindspots line 1460), so the floor was an ask floor.
- Shared-leg kills: Dosunmu 8+ ast NO (model 0.961, ask 0.92, final 8) in 3 tickets; Hart 2+ ast YES (final 1), KAT 2+ ast YES, Lendeborg 8+ ast NO, Kuminga 25+ NO, DeRozan 4+ ast NO in 2 each. Already IDEA-03/227/229.
- Model-favored legs (model_p - mid >= 3pp, n=37): 7 misses vs 3.99 model-expected, 5.49 mid-expected; agree legs (n=180): 24 vs 24.36 mid. Same direction as scout #354 (NBA n there was 63), same as blindspots 151.
- Price/prod(mid) at fill 1.38-3.06; price/prod(ask) 0.97-1.96. Every D12 ticket failed the logged-only QUOTE_EV_MIN 1.05 gate (quote_ev 0.48-1.03) and was placed. IDEA-173 (won) already prints honest EV; it wasn't binding.
- D12_1000 filled at 51.0% of posted (1038.5x vs 2036.8x) after 4 RFQ runs whose best was 934.6x; fill prices are 0.0001 ticks (0.0088 ... 0.0007). IDEA-30/54, IDEA-43/151/279 cover this.
- Standing-order conflicts on placed legs: CBB p_cal 0.7613 (Marquette; Richmond) and 0.7916 (Utah St. >20.5) sat in D12_50/500/1000, below the 0.80 floor.
- U14/U15: 6 real untracked fills ($12.16 all-in), placer unknown, 181 leg slots with model_p and side_ask null. Forward tracker last logged Dec 14 06:00 PT (cron_logger.log JSONDecodeError; log.jsonl ends mid-line), so scout #354's holdout (tips >= Dec 14) gets no new legs.

### IDEA-351 (SL) Snapshot untracked real fills and score them as a no-model control arm
Counter: plumbing, not edge; 6 tickets too few for weeks. Confidence: high they are unscoreable now, low the arms differ.
### IDEA-352 (SL+MR) Market-type night shocks: night x market ICC of hit - mid; cap a market type's leg share if real
Counter: Exp 229 cross-game same-day corr +0.0002 [-0.0004,+0.0010] bounds it; Dec 12 assists is ~+2 sd on one night. Confidence low (2/10).

Variants queue (one-liners, not logged as ideas):
- V-173b: rerun IDEA-173 honest EV with prod(mid) and make it a paper refusal; count how many placed tickets ever had EV_mid >= 1.
- V-106a: NBA prop integer point mass: implied P(final = X) from adjacent rungs vs box scores on assists/rebounds (7 of 22 D12 NO misses landed exactly on the threshold; not yet compared with any base rate).
- V-354a: scout #354 on real-ticket legs with side_bid (NBA), since the tracker holdout is stalled.
- V-43c: bunching test of accepted fills just above the 50% floor (D12_1000 at 51.0%, K100b at 51.0%).

Dropped as dupes: mid-EV gate (IDEA-173), payout-normalized leg cost (IDEA-127/178, scouts #351/#353), reuse-of-model-favored legs (D12 reuse 1.27 vs 1.37, no support), combo pricing at mid vs ask (IDEA-262).

## Run 168 parent check (~9:15 PM PST Dec 15)
- IDEA-351 held, not sent. Mostly data capture (the idea calls itself plumbing); untracked arm is unrecorded, not no-model; 6 tickets over 2 nights.
- IDEA-352 held, not sent. One night; Exp 232 found no cross-game same-day dependence; assist excess amplified by a reused leg.
- Verified: D12 six tickets stake $6.12, all NO. Price paid / prod(mid) 1.38 to 3.06; vs prod(ask) 0.97 to 1.96. All six gate pass_1_05 false, logged only. NBA cal_p equals side_ask on every D12 NBA leg. CBB legs below 0.80 floor: Marquette 0.761 (D12_50/500/1000), Richmond 0.761 (D12_500/1000), Utah St. over 20.5 0.792 (D12_500); all hit.
- Six Dec 14-15 reconstructed fills, $12.16 all-in, placer unknown, no asks or model p; 3 settled NO.

## Layered extrapolation (2026-12-15 ~9:30-10:00 PM PST)
Trigger: Blaine's Dec 15 9:24-9:31 PM PT remarks about OT736F (relayed by Grok Bot), treated as ideas to test. Full write-up: research/ideas/EXTRAPOLATION_2026-12-15_layered.md.
Verified: U15_EF3OT736F filled 5:26:55 PM PT, 28 legs all NO (12 NBA points DEN@POR, 16 NHL points), $1.498 all-in, $31.91 payout, 21.30x, 1/21.3 = 4.69%. Ledger placer "unknown". No model_p or side_ask on any leg. Tracked chance: 8:45 PM 4.57%, 8:48 14.72%, 8:59 1.55%, 9:13 0.71%, 9:22 8.41%, 9:33 8.58% (16 won, 12 open). Start-of-ticket mid product 3.26%, ask product 4.02%. The 9:13 PM 0.71% was mostly the 7 wide WSH@DAL books priced at the mid (bid-side repricing gives 8.125%) plus DeRozan (17 pts, NO leg ~19.5%). Nothing supports 40-60%.

### IDEA-353 (SL) Live tracker wide-book artifact: price wide/pulled open legs from the last tight quote or box score
History: 147 drops of 50%+ with no new lost leg, 47 recovered within 6 snapshots; Dec 11 16/20 and 17/20 live tickets dropped together at 4:17 and 5:22 PM PT. Counter: fixes a display, not edge; some swings are real. Confidence high for OT736F, low-moderate elsewhere.

### IDEA-354 (SL) Tracker calibration: displayed live chance vs outcomes, raw and corrected
Also count false 100%/won snapshots (Dec 8 7:51 PM PT BSF2ZU, 2DK4L5 showed won, later lost). Counter: a calibrated tracker only repeats the live market. TOO SHORT (8 tracker dates).

### IDEA-355 (SL) Same-game stacks of same-side NO legs on high lines: joint vs product, and maker charge
Counter: IDEA-217 maker charge rises with NHL-NO legs per game; IDEA-133/176 found no joint gain. OT736F paid ~1.17x its product of NO asks. Confidence low.

### IDEA-356 (SL+MR) Cushion vs line for NO legs at ask 0.80-0.95, plus ticket-level check
Counter: mid calibrated (C1.1), scout #354; close to IDEA-201 and IDEA-19. Confidence low.

Dropped as duplicates: model joint vs market (scouts #354/#285/#287, playbook C2); cash-out on tracker lows (IDEA-06/126/195); rebuild untracked fills (IDEA-351); live entry pricing (IDEA-193/47); phase shrinkage (MR-54 DROP); combo overpay split (IDEA-95/100); NHL assists NO low bar (IDEA-19/200).
Not sent to anyone (run instruction: send no messages).

## Run 170 (2026-12-15 ~11:00 PM PST)
Inputs: combos 1314 (line 1310 = U15_352PKOKQD cashout; 1311-1314 leg_grades v2 for U15_XBAD4OJFS/U15_VMKJSAQWU, covered in run 168), EXPERIMENT_LOG 5828 (SL 10:36 PM PT cycle), scout 373 (#356 CFB bowl moves priced by close, #357 early entry costs spread not information).

Status changes:
- IDEA-282 testing -> won. exp212_LOOK_282 ONE LOOK PASS: NBA floor-80 tracker legs Dec 5-13 n 4,131, hit 0.8577 vs ask+fee 0.8897, -3.21pp [-4.34,-2.09]; V-282a YES -1.96, NO -3.80. The idea predicted the shortfall; the warning held. TOO SHORT flag (8 dates).
- Exp 301 (scout #354): INCONCLUSIVE, holdout n 0 (outage). No ideas.jsonl entry is tied to it directly (V-354a was a variant one-liner only); no status change.
- IDEA-126 (parked): history note only, PKOKQD sale data point.

U15_352PKOKQD (verified from combos lines 1276/1310, live_tracker/history, blaine_open_won_learn_2026-12-15.md):
- Untracked fill 5:33 PM PT, 22 legs all KXNBA3PT NO (11 DEN@POR, 11 SAS@CLE), 14 ct at 0.938 + fee 0.0613 = $0.9993, max $14. No model p or ask recorded.
- Study numbers (not recomputed here): pre leg mids 87.2% mean, 79.5% lowest (below 0.80 on market price); mid product 4.80%; fill implied 6.7%. Placement EV at mid ~ 0.048 x 14 = $0.67 per $1.00, so the ticket was about -33% EV at fill at mids. It reached 11/11 because SAS@CLE finished with no shooter at his line; that is variance on fairly priced legs, not evidence of edge. It is the same 22-leg core that lost inside U15_XBAD4OJFS (killed by one NHL 2+ assists NO leg).
- Sale: 10:11:26 PM PT, YES 0.876, fee $0.1065, $12.1575, +$11.1582. Tracker 10:10 PM PT 81.6245% -> hold EV $11.43; sale beat hold-EV by ~$0.73 at that mark (study's 10:25 PM product ~83% -> ~$0.54). Held outcome not in any file. Cash-out rule ideas already exist (IDEA-06 sent, 126 parked, 195 proposed); no new cash-out idea.
- Live tracker shows U15_EF3OT736F and U15_W2OOXWOEE status "sold" from the 10:45 PM PT snapshot (last live 10:36 PM PT at 76.04% / 49.27%). No close rows in combos yet; amounts UNVERIFIED.

### IDEA-357 (SL) Split the confirmed NBA floor shortfall by market x side x ask band and into hit-mid vs ask+fee-mid; test 282's '.85 or leave' remedy on Dec 14+
Counter: IDEA-83 (lost) and scout #234 say it is mostly juice; 32 cells add to m. Confidence moderate on 'mostly spread+fee', low (2/10) any NBA cell clears ask+fee.
### IDEA-358 (SL) Tracker blind spot: 48 of 181 Dec 14-15 real leg slots (NHL assists 31, NBA steals 8, PRA 1, stocks 1, NFL 7) are in series the tracker never logs; both Dec 15 losses died there
Counter: two legs on one night is anecdote; mids are calibrated in general; parent dropped NHL assists low bar as dupe of IDEA-19/200, kept here only for the coverage gap. Confidence high gap exists, low (2/10) mispricing.

Standing-order flags (tests, not rules): NBA cal_p = ask, so the 0.80 floor on NBA legs is an ask floor and LOOK_282 says those legs lose ~3.2pp to ask+fee each. PKOKQD lowest pre leg 79.5% and U15_VMKJSAQWU legs 64.5-79.5% sat below 0.80 on market price.

Variants queue (one-liners, not logged as ideas):
- V-282b: add hit-mid and (ask+fee)-mid columns to the LOOK_282 scorer so every future look shows how much is spread.
- V-357a: scout #357 early-vs-late ask on the LOOK_282 NBA NO set only (is the -3.80pp partly early-ask cost?).
- V-301a: Exp 301 holdout clock restarts Dec 16; count real-ticket CBB 0.80-0.85 legs with side_bid as a stopgap arm (same as V-354a).
- V-356a: scout #356 bowl guard-rail as a shadow check on any CFB bowl legs from Dec 19: p from late Kalshi mid, no opt-out haircut.

Dropped as dupes: cash-out rule / sell timing (IDEA-06/126/195/108); early entry limit at mid (IDEA-16/168/344, scout #357 rule); untracked fills as control arm (IDEA-351); nested ladder reuse of a winning core (IDEA-350); combo markup at fill (IDEA-14/345/197).
Not sent to anyone.

## Run 170 parent check (~11:05 PM PST Dec 15)
- IDEA-357 held, not sent. Likely just spread+fee (IDEA-83 lost, scout #234); 32 cells; forward confirm blocked because the tracker has no near-tip quotes for Dec 14-15.
- IDEA-358 duplicate, not sent. Grok round 017 (523d0e6c6) already preregistered NHL assists NO vs NHL points NO / NBA points / threes at the same price; the rest is tracker coverage.
- Verified: LOOK_282 PASS, NBA floor-80 tracker legs Dec 5-13 n 4,131, 43 games, 8 dates, -3.21pp [-4.34, -2.09]; NO -3.80, YES -1.96; TOO SHORT.
- Verified: U15_352PKOKQD close row: sold 10:11:26 PM PT Dec 15, 14 contracts at $0.876, proceeds $12.1575, stake $0.9993, P&L +$11.1582; 22 legs all KXNBA3PT NO; 11/22 hit, 11 not final, 0 missed at close.

## Run 171 (2026-12-16 ~12 AM PST)

Cash-outs vs settlement (verified from combos 1310, 1315-1319; fees from close rows; Kalshi fee 0.07*C*P*(1-P) reproduces each fee):

| tag | legs | stake $ | sold PT | YES px | fee $ | proceeds $ | held $ (settled YES, all hit) | hold - sold $ | last tracker before sale | Market Scout sell/fair |
|---|---|---|---|---|---|---|---|---|---|---|
| U15_352PKOKQD | 22 | 0.9993 | 10:11:26 PM | 0.876 | 0.1065 | 12.1575 | 14.00 | 1.84 | 81.62% (10:10 PM) | 1.107 |
| U15_EF3OT736F | 28 | 1.4980 | 10:41:45 PM | 0.633 | 0.5189 | 19.6801 | 31.91 | 12.23 | 76.04% (10:36 PM) | 0.913 |
| U15_W2OOXWOEE | 38 | 4.6842 | 10:41:17 PM | 0.395 | 1.6133 | 36.4805 | 96.44 | 59.96 | 49.27% (10:36 PM) | 1.003 |
| total | | 7.18 | | | 2.24 | 68.32 | 142.35 | 74.03 | | |

- Realized +$61.14; held would have been +$135.17. The $74.03 is hindsight. Ex ante the cost was the fee ($2.24) plus any bid discount: on Market Scout's last-trade fair, about $3 net (EF3 below fair, 352 above). On the tracker mids, EF3 and W2OO sold 12.7 and 9.8 pts under the 10:36 PM marks (5 min stale; tracker mids have known wide-book noise, IDEA-353). The two fair estimates disagree by 7-10 pts, so nobody could say at sale time whether the bid was fair.
- Counterargument first: 3 outcomes from one night, two tickets stacked in the same DEN@POR game, so effectively ~2 draws. That's no evidence the sales were wrong. A 0.395 sale that later hits YES is what happens about 40% of the time.
- Seller not recorded (blindspot 2026-12-15). OT736F buy was Blaine's (execution audit addendum).
- XBAD4OJFS v4 33/34 (1 miss), VMKJSAQWU v4 20/24 (4 misses): grades only, both already lost, no idea change.
- Standing orders 353-356 (Dec 15 nightly review): everything Blaine says is an idea to test; idea map is internal. Not cashout lessons. No rule conflict; the new ideas are the bot's own.
- Scout #358 (CBB holiday-break null), #359 (NFL wk15+ bad-team overs), #360 (nested floor arms are one experiment): no new idea from these. #359 belongs with the scout lane; #360 is a scoring note for SL.
- Status: no change. History notes added to IDEA-06, 108, 126, 195 (Dec 15 pairs). Market Scout preregistered H26 (sell/fair at n>=15 or Jan 15 2027), which covers the descriptive half of 126.

### IDEA-359 (SL) Log-growth partial cash-out: sell only the fraction s* that maximizes expected log bankroll at fair p, not all-or-nothing
Counter: no proven edge means Kelly stakes ~0 anyway; p uncertain by 7-10 pts swings s*; a bold-play goal argues for holding. Confidence 6/10 s* is often interior, 2/10 it changes results within a month, 0/10 it creates edge.
### IDEA-360 (SL) Live weakest-leg hedge: buy the opposite side of the 1-2 riskiest open legs as singles instead of selling the combo; compare its cost with sell fee + bid discount
Counter: same-game common shock (W2OO had 38 open legs in one game) isn't covered by one leg; risk may be spread over many 0.95-0.99 legs; late single books are wide. Variant of IDEA-21. Confidence 3/10 overall, 5/10 when one leg holds >50% of remaining miss risk.

Variants queue (one-liners, not logged):
- V-359a: same s* math for pre-game early entries with an exit bid (IDEA-99 NFL tickets).
- V-360a: hedge only legs whose live book is tight (spread <= 0.10), else fall back to sell/hold.
- V-126c: log the combo YES bid next to hit_pct at every tracker refresh (the missing input for 06/126/195/H26/359).
- V-108b: add a held-outcome field to every sold row once its settlement lands (R&G already writes both rows; just join them).

Dropped as dupes: sell when bid > fair (IDEA-06/195, H26); bid-lag (126); held counterfactual (108); fee-aware sell threshold (Market Scout H26 rule); clock-aware live fair for open legs (IDEA-45); same-game NO stack joint vs product (IDEA-355); exit log with actor (blindspot 2026-12-15).
Not sent to anyone.

## Run 171 parent check (~12:10 AM PST Dec 16)
- IDEA-359 held, not sent. Not an edge; Kelly ~0 without edge; bankroll at sale unknown; three sales share legs (EF3/W2OO 12, PKOKQD/W2OO 6).
- IDEA-360 held, not sent. Variant of IDEA-21; W2OO all 38 legs in one game.
- Verified close rows: 352PKOKQD sold $12.1575 (held $14.00), EF3OT736F sold $19.6801 (held $31.91), W2OOXWOEE sold $36.4805 (held $96.44). Sold total $68.32 vs held $142.35, difference $74.03; sell fees $2.24. All three settled YES with every leg hit.


## Run 172 (2026-12-16 ~1:00 AM PST)

Inputs since run 171: combos 1324 unchanged (no new settlements). EXPERIMENT_LOG 5839 (+11: SL 12:11 AM PT cycle; SBR capture still empty, gap8 list still missing, no new LOOK; Step 6 says IDEA-355/356 were already tested by grok rounds 015/014, not rerun). Standing orders 357 (+1: Memory Keeper list of Dec 15 remarks, all ideas to test, not rules). Scout 378 (#361 NHL PP calls fade after Nov, #362 NBA FTA fades; scout lane). New feedback source: research/model_continuous/grok_rounds/INDEX.md rounds 014-026 (Dec 15-16), mostly on the "NO on high alt lines" idea.

Status changes:
- IDEA-355 proposed -> inconclusive (round 015: NBA same-game NO stacks ~independent, K=8 1.021 [0.760, 1.290]).
- IDEA-356 proposed -> inconclusive, leaning lost (round 014: cushion slope +0.02pp/pt [-1.19, +1.21]; 88.9% of .80-.97 NO legs already c>=5).

What the grok rounds say (read, not re-verified): high-alt NO tickets beat implied before markup but all CIs include 1 after the round 021 markup (1.53 [1.38, 1.67] on 236 fills); low rungs dead; rollover loses to flat $1; the NHL big-band edge is same-game correlation, not mispriced legs (round 024 shuffle 2.4-4.5 -> 0.14-0.39); quiet-game and top-line selection don't help (025, 026). The real price of concentrated NHL stacks is unmeasured. That's the main open question, and the main chat already has it queued.

### IDEA-361 (SL) Correlation-aware live ticket chance for NHL-heavy stacks
The tracker multiplies open-leg mids (compute.py: independence assumed). If NHL same-game NO legs share a shock, the tracker reads NHL-heavy tickets too low, which biases sell decisions. Counter: live mids already condition on the score; Dec 15 sold tickets were NBA-heavy, where round 015 found ~independence. Confidence 4/10.
### IDEA-362 (SL) Markup step at 3 vs 4 games
Round 024's markup fit has -0.163 for <=3 games (about 1.18x cheaper) plus +0.0246 per leg-per-game. Check it with game count as a category and matched leg counts; if it's real, shape big tickets to exactly 3 games. Counter: probably a confound; only 6 NHL fills in <=3 games. Variant of IDEA-100. Confidence 3/10.
### IDEA-363 (SL+MR) NHL correlation by relationship: teammates/linemates vs opponents; then team-heavy all-NO stacks
A goal gives points to up to 3 teammates, so within-team NO legs should co-move most. If so, team-heavy stacks get more correlation per leg. Counter: low-event games sink both teams; the maker may price it; DFO line tags are noisy. Variant of IDEA-237/175. Confidence 5/10 split exists, 2/10 it pays after markup.
### IDEA-364 (MR) One family-wise held-out scorecard for the grok sprint
Score every frozen Dec 15-21 held-out claim on Dec 22 with Holm, instead of one at a time. Counter: conservative, the claims aren't independent, and the tracker outage may leave little to score. Applies IDEA-308. Confidence 7/10 most fail.

Variants queue (one-liners, not logged):
- V-363a: same teammate/opponent split for NBA NO stacks (round 015 pooled ~independent; check whether the split hides one).
- V-361a: same correlation factor for CBB same-game totals/spread NO ladders.
- V-362a: look for other markup breaks at leg-count thresholds (25, 50 legs) in the 236 fills.
- V-scout361: NHL PP1 points/assists NO y-ask by month, forward (PP calls fall after Nov per scout #361), before carrying Oct-Dec rates into 2027.
- V-live1: first check whether quote logs hold any live NHL prop/combo quotes; if they do, test entering NHL NO stacks after a 0-0 or low-shot 1st period.
- V-nfl1: NFL analog of the NHL correlation edge: same-game high-alt NO on low-total Sunday games, if Kalshi NFL prop rows exist on disk.

Dropped as dupes: quiet-game selection (round 025/027), drop top line (026), fewer lower-ask legs (022), HY vs CM (023), assists mispricing (017/024), combo markup by legs (021, IDEA-42/47), live hedge/partial sale (360/359 held), bot sergeant (not a betting test; meta-tooling for the main chat).
Floor: IDEA-363 tier-1 legs .80-.88 sit at the 0.80 floor; flag any leg with calibrated p <0.80.


## Run 172 parent check (~1:05 AM PST Dec 16)
- IDEA-361 held, not sent: extension of IDEA-354 (tracker calibration).
- IDEA-362 held, not sent: -0.163 <=3-games term is about 1.8 SE and confounded with leg count (NHL <=3 games: 6 fills, median 9.5 legs vs 29.5); covered by IDEA-95/100/217.
- IDEA-363 held, not sent: relationship split already in IDEA-175/Exp 139 and IDEA-237; 2/10 it pays after markup.
- IDEA-364 held, not sent: process step for Dec 22, not a new idea.


## Run 188 (2026-12-16 ~4:58 PM PST) — Exp 231 rerun feedback

Results on ours (Exp 231, run 4:37 PM PT Dec 16, Dec 3-16, 12 days TOO SHORT):
- IDEA-304 stays inconclusive. Forward Dec 9+ KEPT minus VETOED (one per game): Veto A -0.46c [-7.23,+6.44], Veto B +1.02 [-5.7,+7.98], B-ask +1.21 [-6.35,+8.97]. The pooled B result (+4.94 all legs) is mostly the Dec 2-8 window and price level: vetoed legs ask 73-82c vs 90c kept; at ask .80-.95 Veto A all legs is +0.36c. Placed legs from Nov 30 still show Veto A +12.06c [2.45,21.52] (9 days).
- IDEA-283 leaning lost: forward Dec 9-14 CBB NO minus YES -1.09pp [-8.93,+6.76] (372 legs, 6 days). The +7-8pp in-sample did not carry. No new variants.
- Kept legs in every cell still lose to the near-tip ask: "neither" all legs -1.54c [-2.40,-0.71] (7,346 legs).

### IDEA-365 (SL) Dual-source veto
Veto only when both the pick-log p and tracker cal_p are 3pp+ above the ask. Join: both-flag opg e -6.73c [-17.13,+3.18] (69 games) vs pick_only +4.12, tracker_only +7.12, neither +1.52. Forward test from Dec 17, gap-matched control, single look at 14 days. Counter: 4 days, tiny cells, and both-flag legs are cheaper (78c), the same confound that sank 285/304. Confidence 3/10.

### IDEA-366 (MR) Model self-disagreement as a shrink weight
Pick-log p vs tracker cal_p: corr 0.883, mean abs gap 2.29pp. Bin by gap, check model vs ask log loss per bin, fit a shrink weight on Dec 3-16, score Dec 17+. Counter: the gap is probably just the line moving before tip, which the near-tip ask already prices. Confidence 3/10.

Variants queue (one-liners, not logged):
- V-365a: same dual-source rule with Veto B (market p < .80) instead of the 3pp gap.
- V-365b: split dual-source flags by sport (NBA vs CBB vs NHL) once n allows.
- V-366a: use |cal_p - model_p| (calibrator moved the leg 3pp+, 33% of tracker rows) as the shrink trigger instead of the two-source gap.
- V-kept1: kept legs lose ~1.5c/leg at the near-tip ask in every cell; re-score the same cal_p>=.80 legs at the earliest tracker snapshot to see whether the drag is timing (builds on IDEA-112/114 lead-time work, check those first).

Dropped: more Veto A/B threshold variants (price-level confound, forward ~0); new IDEA-283 variants (forward contrast negative).
Floor: all ideas stay inside cal_p >= .80.

## Run 188 parent check (~5:05 PM PST Dec 16)
- IDEA-365 held, not sent: both-flag -6.73c [-17.13, +3.18], 69 games, 4 days; cheaper legs (78.1c vs 86.9c); single-source vetoes faded forward.
- IDEA-366 held, not sent: no outcome split by the p-source gap; likely line movement already in the ask.
- Verified Exp 231 rerun: forward kept-minus-vetoed A -0.46c [-7.23, +6.44], B +1.02c [-5.70, +7.98]; IDEA-283 forward NO-YES -1.09pp [-8.93, +6.76], 6 days, TOO SHORT.


## Run 189 (2026-12-17 ~9:45 AM PST) — Dec 16 settlements

What settled (data/real_kalshi_combos.jsonl, 19 D16 tickets with leg_grades): stake $74.12, P&L -$67.46, 1 win (D16_LIVE_HI2, 9 legs, +$4.16). 804 graded leg-instances, 485 unique legs. Instance hit 0.872 vs mean ask 0.887. Placed at $2.50-$6 before the Dec 16 10:54 PM $1-until-next-win order.

Learned:
- Leg reuse did not sink the night. 17 fully priced tickets, legs at ask, independent: P(at least one win) 0.5745 with the real shared legs vs 0.5928 if tickets were independent (1.8pp). E[#wins] at ask 0.80; 1 win realized. Nearly all of that chance sat in the 5 shortest tickets (0.341, 0.145, 0.116, 0.087, 0.078); the other 12 were each <= 0.0093.
- Instance counts overstate gaps (IDEA-287 again). LIVE legs: instances 0.746 vs ask 0.805, unique 0.800 vs 0.823 (n 80). NHL points: unique 0.868 vs p_cal 0.911 (29 with p) vs ask 0.886 (n 38). One night, noise-level.
- 395 of 521 modeled leg-instances had p_cal below the ask; those hit 0.896 vs ask 0.911. Evidence for IDEA-348/350 (held), not a new idea.

### IDEA-367 (closed by self-test, lost) Per-leg exposure cap
Overlap penalty on D16 was 1.8pp of P(>=1). With mostly tiny ticket chances, P(>=1) is roughly the sum of ticket chances, so sharing legs barely matters and a cap would force worse legs in. Agrees with Exp 249. Drop per-leg cap variants.

### IDEA-368 (SL) Live-placed legs ledger
D16 live tickets: 80 unique legs, hit 0.800 vs ask 0.823, no model p on any of them. Forward ledger from Dec 17 of every live-placed leg (ask at fill, minutes left, margin, sport), unique legs, one look at >= 300 legs and >= 7 nights. Success: hit minus ask <= -2pp with CI excluding 0 -> live tickets need a model p. Counter: one night, ~a dozen games, well inside noise. Builds on IDEA-238. Conflicts with the p >= 0.80 order (live legs had no calibrated p); this measures that gap. Confidence 3/10.

Variants queue (one-liners, not logged):
- V-368a: same ledger split NHL vs NBA live legs (39 vs 30 unique on D16).
- V-368b: split by ask < .85 vs >= .85 at fill.
- V-348c: per ticket, share of legs with p_cal below ask vs requested multiple (D16: 395/521 instances below ask) — feeds IDEA-348's payout ceiling.
- V-223a: IDEA-223 rung look is due tonight 7:00 PM PT Dec 17; D16 short tickets are in its window.
- NHL points calibration by side on full seasons: already FBQ-033 (real-ask calibration by sport/stat/side), not logged.

Dropped: per-leg and per-player exposure caps (self-test above).



## Run 190 (2026-12-17 ~2:32 PM PST) — SL Exp 303/304, Exp 301 rerun, Dec 17 $1 ladder placements

What changed:
- SL Exp 303 (IDEA-368 -> testing): live-placed legs forward ledger built & wired into run_cycle.sh (gate >=300 unique legs & >=7 PT nights, 14-night full bar). Dec 16 baseline verified: 80 unique live legs hit 0.800 vs last ask 0.8227 (ask<0.85: 45 legs 0.7111 vs 0.7751; ask>=0.85: 35 legs 0.9143 vs 0.8840); margin derived 134/134 and minutes_left 132/134 from live_state_accept.
- SL Exp 304 (IDEA-348 V-348c descriptive): 105 graded real combos (11 days, 2,967 modeled legs, 1,526 below ask = 51.4%). No monotone relation between requested multiple and share of legs with p_cal < side_ask (Spearman rho 0.1271 p=0.196, within-night rho -0.0538 p=0.586, 90% CI [-0.2798, +0.4367]).
- SL IDEA-367 rerun: 17 fully priced D16 tickets gave E[#wins] 0.7723, P(>=1) shared 0.5675 vs independent 0.5818 (1.4pp gap vs Ideas' 1.8pp); same direction (<2pp vs 5pp bar), noted unconfirmed until reconciled.
- SL Exp 301 rerun (scout #354): holdout Dec 16 (n=37, 1 date) hit-cal -0.1283 [-0.2845, +0.0292], hit-mid +0.0093; in-sample ALL (12 dates, n=383) -0.1205 [-0.1674, -0.0745]. Verdict INCONCLUSIVE.
- Dec 17 placements (+7 rows in real_kalshi_combos.jsonl): D17_NFLTD15 (15 legs, 44.6% of posted) and D17_LAD_25..1000 (6 tickets, ~$1 all-in, 109 legs, 100% market-fallback p_cal==side_ask; pct_of_posted 76.6%-87.0% on 25-250x vs 57.2%/52.2% on 500x/1000x).

### IDEA-369 (SL, proposed) Real-combo leg realization by model-gap arm (p_cal >= ask vs p_cal < ask vs market-fallback)
51.4% of modeled real-combo legs in Exp 304 had p_cal < ask, while D17_LAD_* is 100% market-fallback (p_cal == ask). On unique settled combo legs (Nov 11-Dec 16 baseline + Dec 17+ forward ledger), compare hit minus side_ask across (A) p_cal >= ask, (B) p_cal < ask, (C) market-fallback/unmodeled, matched by side_ask decile (date-clustered 90% CI; forward look >=14 nights, >=300 unique legs/arm). Success: >=1.5pp separation with CI excluding 0. Counter: sport-mix and ad-hoc vs builder confounds. Conflicts p>=0.80 rule on arm C (D17_LAD asks 0.63-0.84; measures realized gap, does not endorse <0.80). Confidence 4/10.

### IDEA-370 (MR, proposed) Heteroskedastic NBA spread-margin residual SD: sigma(|spread|, total) on full multi-season walk-forward
Scout #394 saw NBA spread residual SD shrink from 15.22 (|spr|<=4.5) to 14.13 (5-8.5) to 13.04 (>=9). Test log(sigma) = b0 + b1*|spread| + b2*total vs constant-SD Gaussian on full multi-season walk-forward folds (2023-24->2024-25; 2023-24..2024-25->2025-26; 2026-27 YTD secondary; zero gid overlap), scored on p>=0.80 alt-spread rungs (|spr|-8.5..-14.5). Success: OOS Brier & log-loss CI < 0 in both full-season test folds. Counter: 290-game single-season fluke (~1.7 SE) or already priced by Kalshi. Confidence 6/10.

### IDEA-371 (SL, proposed) RFQ auction dynamics & 500x+ maker haircut cliff
On D17_LAD_25..1000, pct_of_posted held 76.6%-87.0% through 250x (13-21 legs) then dropped to 57.2%/52.2% at 500x/1000x (19-21 legs, 11 quotes, ~25s wait). Regress pct_of_posted (n=82) on ln(posted_mult), n_legs, quotes_seen (n=27), and chosen_quote_age_s (n=29) with date-clustered CI to separate auction-timing/competition effects from a 500x+ maker haircut cliff. Success: >=10pp repeatable step controlling for n_legs or >=5pp lift from quote wait/competition. Counter: $0.001 tick-size rounding or maker tail-inventory limits. Confidence 5/10.

### IDEA-372 (SL, proposed) Live NO player-prop game-state split on Exp 303
Piggybacks on Exp 303's derived margin (134/134) and minutes_left (132/134): pre-register secondary split on live NBA/NCAAB NO player props comparing late blowout (|margin|>=15, min<=10, starter benching) vs close crunch-time (|margin|<=6, min<=8, max minutes/fouling/OT) at Exp 303's existing gate (>=300 unique legs, >=7 nights; 14-night full bar). Success: blowout minus close-late >= +4pp (90% CI > 0) or close-late <= -3pp (CI < 0). Counter: live makers already model benching, and thin subgroup n. Conflicts p>=0.80 rule (same as IDEA-368: live legs unmodeled). Confidence 4/10.

Variants queue (one-liners, not logged):
- V-370a (MR): Same heteroskedastic sigma(|spread|, total) full-season walk-forward test ported to NCAAB spreads.
- V-370b (MR): NBA total residual SD as a function of |spread| and total (feeds Scout #393).
- V-369a (SL): Within IDEA-369 arm A (p_cal >= ask), split by sport (NBA vs NHL vs CBB) to check if CBB drives adverse selection.
- V-371a (SL): Compare expected payout per $1 of one 1000x ticket (52.2% of posted) vs two ~30x-100x tickets (76.6%-87.0% of posted) across the 500x+ haircut cliff.
- V-372a (SL): On Exp 303 live ledger, split NHL live legs by empty-net window (minutes_left <= 3, 1 <= |margin| <= 2) vs non-empty-net.


## Run 191 (2026-12-23 ~9:35 AM PST) — Dec 17-22 settlements (0/74, -$174.98), SL Exp 305/306/307/308 & 8 LOOK gates, MR IDEA-370 KILL

What changed:
- Settlements (data/real_kalshi_combos.jsonl lines 1399-1679, Dec 16-22): 74 settled tickets, 0 wins / 74 losses, $174.98 staked, -$174.98 PnL. Near-misses: D21_P87_1000A (80L, 1 miss: Tulsa -10.5 NO), D21_PROT80_50 (37L, 1 miss: Washington -2.5 goals NO). All four Dec 22 D22_TODAY tickets (48-72L) killed by shared single-event NO shocks (Daniel Gafford 1+ threes NO, Cutter Gauthier 1+ assists NO, Will Smith 1+ goals NO).
- Status updates:
  - IDEA-283 -> **lost** (SL exp217_LOOK_IDEA283.json FAIL: CBB totals NO minus YES n_A=405 -1.84pp vs n_B=468 -0.50pp, contrast -1.34pp CI95 [-6.65, +4.01], p=0.6865). Also logged Dec 23 FAIL LOOKs on already-lost IDEA-285 (+0.73pp [-2.23, +3.72]) and IDEA-288 (+1.61pp [-1.16, +4.61]).
  - IDEA-369 -> **testing** (SL Exp 305 wired into run_cycle.sh; baseline Nov 11-Dec 16 n=3,792 unique legs: Arm A p_cal>=ask -2.37pp vs Arm B p_cal<ask +1.09pp [+0.17, +2.31]; decile-matched A-B = -3.55pp [-6.50, -0.84], CBB -12.87pp, NBA -3.33pp, NHL -0.47pp; forward ledger RUNNING).
  - IDEA-370 -> **lost** (MR KILL in idea370_nba_spread_sigma_2026-12-17/RESULTS.md: all 4 preregistered walk-forward gates failed; H1 delta_Brier +0.000034 [-0.000188, +0.000249], H2 -0.000007 [-0.000188, +0.000168]; V-370b KILL. Diagnostic found excess kurtosis 3.37-3.39 and dogs covering +k > favs covering -k across every rung/season).
  - IDEA-371 -> **inconclusive** (SL Exp 306 n=82: smooth log-decay ln_posted_mult -0.0472 absorbs most of drop leaving borderline -5.6pp 500x cliff [-11.6, +0.28]; chosen_quote_age_s +0.19pp/s t=3.92 on n=22; V-371a confirmed +12.4% to +45.3% haircut reduction from splitting 1000x into two sequential 31.6x rollovers).
  - IDEA-372 -> **testing** (pre-registered on Exp 303, RUNNING).
- Other key SL results: Exp 307 (CoS-051 favored-team alt-spread cushions NO EDGE vs real asks; 2x zero-edge rollover decays 0.9615/day); Exp 308 (CoS-058 Hidden Lock 35-70c, 86 tests, 0 WINNER; stale alt-lines after >=3c/+5c main-line move lost -27.39%/-40.48% ROI, broken monotonicity -9.60%, off-curve kinks -11.81%).
- Standing orders (Dec 22 9:29 PM PT): creative bet-improvement, matchup/alt-spread research, and daily $1 high-certainty rollover compounding.

### IDEA-373 (SL, proposed) Same-night staggered time-zone rollover (zero RFQ haircut)
Replace multi-leg RFQ combos (13-48% haircut in Exp 306; ~60% on chalk combos in CoS-052) with sequential same-night single-leg maker-limit orders across staggered tip-off waves (Wave 1: 4:00 PM PT East NBA/NHL game settling ~6:20-6:30 PM PT -> roll payout into Wave 2: 7:00-7:30 PM PT West game). Paper test on Dec 3-22 schedules + quote_time_log + settlement timestamps: measure fraction of nights Wave 1 settles before Wave 2 tip and compare net-of-fee 2-wave maker rollover EV/log-growth vs equivalent RFQ combos and 1-leg/day rollover (with 50%/70%/90% maker fill stress). Success: >=50% eligible nights AND >=+10pp EV over RFQ combo. Counter: settlement lag/OT shrinks Wave-2 window; zero-edge legs still pay ~1.75% maker fee per wave. Confidence 6/10.

### IDEA-374 (SL, proposed) Opposite-side fade / maker-provide on Exp 308 stale & broken alt-line traps
Exp 308 found buying stale alt-lines after >=3c/+5c main-line moves loses -27.39%/-40.48% ROI (n=199/95) and broken monotonicity/off-curve kinks lose -9.60%/-11.81%. On the exact same Exp 308 dataset (1.22M rows, Dec 3-22), test the OPPOSITE side's taker ROI, maker-at-bid+1c ROI, and bid-ask spread width (B=2,000 date/game-clustered 95% CIs, BH). Success: opposite-side ROI > +3% with 95% CI > 0 (or confirm wide spread kills both sides and close M4). Counter: thin-book 20-40c spreads mean both sides lose to overround. Conflicts p>=0.80 rule (diagnostic 30-70c+ microstructure check). Confidence 4/10.

### IDEA-375 (MR, proposed) NBA alt-spread Skew-t / Favorite-Dog Asymmetric Tail Model
Builds on MR's IDEA-370 diagnostic (kurtosis 3.37-3.39 and dogs covering +k > favs covering -k across every rung and season). On the exact IDEA-370 full multi-season walk-forward folds (23-24->24-25; 23-25->25-26; 26-27 YTD secondary; zero event_id overlap), compare constant-SD Gaussian vs Student-t(mu, sigma, df) and Skew-t(mu, sigma, df, lambda) on p>=0.80 alt-spread rungs (k=11.5-14.5), split fav vs dog. Success: OOS delta_Brier 95% CI < 0 and positive LL in both full-season folds + >=50% reduction in fav-vs-dog calibration gap. Counter: mild kurtosis (~df=18-20) may shift tail p by <0.5pp, too small for significant Brier gain. Confidence 5/10.

### IDEA-376 (MR, proposed) Signed (asymmetric) model-vs-ask shrinkage calibrator
Builds on SL Exp 305 (Arm A p_cal>=ask -2.37pp vs Arm B p_cal<ask +1.09pp; decile-matched A-B = -3.55pp, NBA -3.33pp, CBB -12.87pp). Fit piecewise-linear slopes beta_pos * max(0, logit(p_raw)-logit(mkt)) + beta_neg * min(0, logit(p_raw)-logit(mkt)) on full multi-season walk-forward folds (book no-vig anchor) + Dec 2026 real Kalshi asks secondary check. Success: beta_pos < beta_neg (stronger shrinkage on model overoptimism) and OOS Brier/LL 95% CI < 0 in both full-season folds, cutting Arm-A overconfidence >=50% on Dec 2026 asks. Counter: adverse selection may be thin-Kalshi injury lag rather than symmetric sportsbook bias, so static shrinkage could cap true edge. Confidence 6/10.

### IDEA-377 (SL, proposed) Single-event (1+) vs multi-event (3+/4+) NO player-prop tail risk at matched ask (0.85-0.95)
All four Dec 22 D22_TODAY tickets were killed by single-event NO shocks (Gafford 1+ threes NO, Gauthier 1+ assists NO, Will Smith 1+ goals NO). On Dec 3-22 settled NBA/NHL NO props in quote_time_log + results.jsonl (0.85-0.95 ask band, >=18d), compare hit-minus-ask and net-of-fee ROI of threshold==1 NO vs threshold>=3 NO matched by ask decile and stat family (date/game-clustered 95% CIs). Success: threshold>=3 NO beats threshold==1 NO by >=1.5pp (95% CI > 0). Counter: makers already price zero-inflated 1+ NO props and a 93c leg is supposed to miss 7% of the time. Confidence 4/10.

Variants queue (one-liners, not logged):
- V-373a (SL): 3-wave same-night rollover on heavy NBA/NHL slates (4:00 PM -> 5:30 PM -> 7:30 PM PT) — measure historical Wave-1 settlement vs Wave-2 tip-off timing.
- V-373b (SL): Hybrid mini-RFQ + same-night rollover (two 3-leg Wave-1/Wave-2 combos ~3-5x each vs one 6-leg 15-25x RFQ combo) to quantify RFQ haircut saved.
- V-374a (SL): Split Exp 308 opposite-side stale-alt-line fade by NBA vs NHL vs NCAAB and maker vs taker across 35-70c and 70-85c bands.
- V-375a (MR): Port Skew-t / Student-t tail model to NBA alt-totals (V-370b saw c2*total t=+2.78 and positive OOS LL in all 3 folds) and NHL alt-pucklines.
- V-376a (MR): Add YES/NO side and prop-vs-game interaction to signed-gap calibrator (Exp 305 showed CBB -12.87pp, NBA -3.33pp, NHL flat -0.47pp).
- V-377a (SL): Within 1+ threes NO, split by player role (C/PF low-3PA non-shooters vs G/SF bench wings) to see if centers' open trail-3s drive the 1+ NO miss rate.

## Run 192 — 2026-12-23 ~2:35 PM PST (SL Exp 309–314 results & status updates)
- Status updates from SL Exp 309–311: IDEA-373 -> inconclusive (Exp 309: PASSES >=50% feasibility at 11/20 cal / 11/16 = 68.75% slate nights, beats multi-leg RFQ by +11.17pp to +25.94pp and 2-leg RFQ by +5.46pp to +7.85pp [BH q=0.0000, below +10pp gate], but absolute EV stays negative -3.40% ceil / -1.89% exact at 90% maker fill; V-373a HARD FAIL 0/20, V-373b FAIL/TOO SHORT 5/20); IDEA-374 -> lost (Exp 310: 0/26 opposite-side taker cells pass, M4_ALL_UNION -4.75% BH q=0.561, wide 5.0-5.5c spreads kill both sides; close M4); IDEA-377 -> inconclusive (Exp 311: thr==1 NO n=9 TOO SHORT, -34.33pp raw, matched +33.86pp fails BH q=0.096, collapses in 0.80-0.95; thr>=3 NO abs ROI -2.10% ceil taker / -1.18% exact maker; V-377a FAIL).
- Other key SL results: Exp 312 (Kalshi L1 microstructure, 0/24 OOS winners; ONLY significant finding is NBA YES high-OBI trap H1_YES_OBI_HIGH_NBA -16.37% ceil taker ROI, gCI [-27.25%, -5.08%], p=0.001, BH/Holm q=0.024 vs NCAAB +17.14% p=0.077; spreads widen into tip 1.90c->2.21c YES / 2.19c->2.41c NO and late <=15m NO taker ROI -11.58%); Exp 313 (Cross-venue Pinnacle/FanDuel vs Kalshi, 0/24 OOS winners; Kalshi tracks Pinnacle within <=2c, buying Kalshi YES when p_fd_devig - yes_ask >= +3c lost -5.83% overall and -14.84% on KXNBAPTS gCI [-37.91%, -1.62%]); Exp 314 (NFL SNF/MNF >=44: VETO KEEP C08/C09 80%-band alt-OVER -12.55pp/-14.03pp, BH q=0.000/0.005, 6/6 OOS seasons; C15 underdog team-total under +26.28% LEAD unverified on real Kalshi quotes, 0 KXNFLTEAMTOTAL rows on disk; TNF >=44 null -0.27%; 1999-2015 null +0.32 pts).

### IDEA-378 (SL, proposed) Fade the NBA YES High-OBI Retail Bid Wall (buy NO / post passive NO when YES_OBI >= +0.50 on NBA player props) & props-vs-game-lines split
Exp 312's only significant OOS finding was H1_YES_OBI_HIGH_NBA (-16.37% ceil taker ROI, n=212, 84g, gCI [-27.25%, -5.08%], BH/Holm q=0.024), opposite NCAAB (+17.14%, p=0.077). Exp 312 never tested taking the OPPOSITE side (NO) or posting passive NO maker orders when YES_OBI >= +0.50 on NBA props. On shadow_quotes.db + results.jsonl (Exp 312 IS/OOS split + prospective freeze Dec 23+, >=14 OOS nights), score NO taker & passive NO maker (no_bid+1c) ROI when YES_OBI >= +0.50 (all asks and >=0.70/>=0.80 sub-bands) and split NBA player props vs NBA/NCAAB game lines (B=2,000 game-clustered CIs, BH/Holm). Success: NO ROI > +3% (CI > 0, BH q < 0.05) on >=14 OOS nights, or confirm spread kills NO too and promote YES_OBI >= +0.50 as a hard NBA YES veto. Counter: Exp 310 showed wide spreads can kill both sides; OOS only 4-6 nights so far. Flags p>=0.80 conflict on all-ask diagnostic arm (no conflict on >=0.80 sub-band / YES veto). Confidence: moderate (45%) veto / low-moderate (25%) positive NO ROI.

### IDEA-379 (SL+MR, proposed) Cross-League Primetime / Standalone Marquee High-Total Alt-OVER Veto & Underdog Team-Total Residual (NBA & NHL analogue of Exp 314 + real KXNFLTEAMTOTAL capture)
Exp 314 confirmed NFL SNF/MNF >=44 80%-band alt-OVERs collapse -12.55pp/-14.03pp (BH q=0.000/0.005, 6/6 OOS seasons) and underdog team-total under C15 hit +26.28% synthetic-mid (BH q=0.005, unverified on real Kalshi quotes). Test the cross-league mechanism on 2021-26 expanding walk-forward NBA (>=230) and NHL (>=6.5) closes+finals: small-slate/standalone (<=3 games on date or <=2 simultaneous tips) vs large-slate (>=7 games) on total residual, 80%-band alt-OVER gap (line - 12.5 NBA), and fav vs dog team-total residual (game/season-clustered CIs, BH/Holm). Separately add read-only pre-tip KXNFLTEAMTOTAL quote capture for upcoming primetime NFL slates to verify C15. Success: NBA/NHL alt-OVER gap <= -3.0pp (CI < 0, BH q < 0.05, >=4/5 seasons) or clean null keeping the veto NFL-only. Counter: NFL SNF/MNF effect was null pre-2016 (+0.32 pts) and TNF null (-0.27%), so it may be NFL-specific. Fits p>=0.80 floor. Confidence: low-moderate (30%) cross-league / moderate-high (60%) on KXNFLTEAMTOTAL verification.

### IDEA-380 (SL, proposed) Soft-Book vs Exchange Reverse-Arbitrage Veto (fade FanDuel shaded milestone inflation when p_fd_devig - kalshi_yes_ask >= +3c on NBA props)
Exp 313 showed Kalshi tracks Pinnacle within <=2c while buying Kalshi YES when FanDuel de-vigged milestone p >= kalshi_yes_ask + 3c lost -5.83% overall (n=163) and -14.84% on KXNBAPTS (n=63, gCI [-37.91%, -1.62%]). Hypothesis: FanDuel's shaded retail milestone ladder lags sharp Kalshi NO flow, making p_fd_devig - kalshi_yes_ask >= +3c a reverse-arbitrage toxicity signal. On Exp 313's causal shadow_quotes.db dataset + prospective freeze Dec 23+ (>=14 OOS nights), score Kalshi NO taker & passive maker (no_bid+1c) ROI when gap >= +3c/+5c and YES veto lift (B=2,000 game-clustered CIs, BH/Holm). Success: NO ROI > +3% (CI > 0, BH q < 0.05) or YES veto lift >= +2.0pp (CI > 0). Counter: Exp 313 OOS was only 3-4 nights and one-way power de-vig (alpha=1.03) is noisy. Flags p>=0.80 conflict on all-ask arm (no conflict on >=0.80 veto / NO sub-band). Confidence: low-moderate (25-30%).

### IDEA-381 (MR, proposed) Pre-Tip Microstructure Toxicity Feature (delta_spread = spread(T-15m) - spread(T-90m) + YES_OBI) for NBA/NHL Prop Calibration & Early-Rollover Filter
Exp 312 H3 found Kalshi spreads widen into tip (1.90c->2.21c YES, 2.19c->2.41c NO) and late <=15m NO taker ROI falls to -11.58% [-19.40%, -3.39%], while NBA YES_OBI >= +0.50 lost -16.37% (BH/Holm q=0.024). Unlike IDEA-296 (degenerate n=1 on <=-4c faded legs), test continuous delta_spread = spread(T-15m) - spread(T-90m), spread_late, and YES_OBI across ALL pre-tip props as a Glosten-Milgrom toxicity calibrator: logit(y) ~ logit(kalshi_mid) + delta_spread + spread_late + yes_obi (YES/NO unpooled, NBA props vs NCAAB separate; IS Dec 8-13, OOS Dec 14-21 + prospective freeze to >=14 OOS nights / >=2,000 legs). Success: OOS delta_Brier 95% CI < 0 + positive delta_LL vs mid-only baseline, and delta_spread >= +2c veto lifts >=0.80 ROI by >= +1.5pp (CI > 0). Counter: pre-tip spread widening may be mechanical market-wide quote pulling rather than ticker-specific informed flow. Fits p>=0.80 floor. Confidence: moderate (40%) Brier / low-moderate (30%) ROI veto.

Variants queue (one-liners, not logged):
- V-378a (SL): Same retail YES-bid-wall fade (buy NO when YES_OBI >= +0.50) on NHL player props (KXNHLPTS/KXNHLGOAL/KXNHLAST).
- V-378b (SL): Hard defensive veto — block any NBA player-prop YES leg with YES_OBI >= +0.50 even when calibrated model_p >= 0.80.
- V-379a (SL): NBA Christmas Day & single-window marquee games (<=2 simultaneous tips) vs crowded 7:00 PM ET tip windows on 80%-band alt-OVERs.
- V-379b (MR): Add standalone/slate-size (n_games_on_date <= 3) x high-total interaction term to NBA/NFL total residual mean model (mu) on multi-season walk-forward Brier/log-loss.
- V-380a (SL): Same reverse-divergence test using DraftKings / BetMGM one-way milestone ladders vs Kalshi if captured in shadow_quotes.db.
- V-380b (MR): In NBA prop models blending bookmaker priors with Kalshi mid, test penalizing p_fd_devig > kalshi_mid + 3c (or shifting weight to Kalshi mid) on OOS Brier/log-loss.
- V-381a (SL): Pair Exp 309's proven 68.75% 2-wave same-night maker rollover with Exp 312 H3's early-entry (>=90m) non-widened-spread filter (delta_spread <= 0c) to test if removing late-entry toxicity closes the -1.89% exact maker gap.

## Run 193 — 2026-12-24 09:30 AM PST (Post-Exp 315–326, Dec 23 Settlements & Dec 23 Evening Standing Orders)
- **Trigger:** Overnight research + settlement wave: 29 Dec 23 settled tickets (0 wins, -$37.79 — repeated 1Q/1H busts and discrete count NO busts on AST/3PM/REB), SL Exp 315–326 (`EXPERIMENT_LOG.md` 6,236 -> 6,476, `m = 6,246`), MR rounds 515–522 (IDEA-375..381 already updated in `ideas.jsonl` by parent), and Dec 23 evening Standing Orders (Zero-Bust Leg Accuracy `CoS-065`, YES-Alt Side-Flip & NO-Tail Threshold Rule, Zero-Token Python/DuckDB Simulations, Hidden Locks).
- **Key leads built on:** Exp 322 `YES F_no_bust20` in NBA `0.80–0.90` (`+8.30%` closed / `+9.44%` half-open ceil ROI, `n=114/93`, `15d`, `q_bh=0.0024`, `SHADOW_LEAD`); Exp 320/321 resting-bid maker adverse selection (`Delta_AS = -0.60pp..-2.79pp`, `BH q=0.026-0.035`); Exp 324 NFL `HIGH_WIND >=15 mph` 80%-band alt-UNDER (`+6.89pp`, `Holm p=0.0360`, 5/5 modern seasons `+9.65pp`); Exp 323 NCAAB `ANY_OT_SHORT` opposite-sign OVER (`+1.42 pts`, `Holm p=0.0450`, UNDER `-8.24%`); Exp 325 NFL discrete key-number PMF + modern-regime variance.

### IDEA-383 (SL + MR, proposed, priority) Cross-League & Multi-Horizon Floor-Lock (YES F_no_bustK) Expansion + 0.65-0.79 Hidden-Lock Band & Distinct-Game Mini-Rollover
- **Hypothesis:** Exp 322's `YES F_no_bust20` (`+8.30%` ceil ROI, `95.61%` hit, `n=114`, `15d`, `q_bh=0.0024`) covers only `6.4%` of the `0.80-0.90` NBA tape (~7.6 legs/slate) and decays above 90c (`-0.03%`). Empirical zero-bust floor locks should (1) expand in the `0.65-0.79` Hidden-Lock band (flags Dec 2 `p>=0.80` conflict; diagnostic per Dec 23 8:44 AM directive), (2) scale 2-3x volume via `F_max1_bust20` / `F_no_bust15` in `0.80-0.90`, (3) port to NHL (`KXNHLSOG`/`KXNHLPTS`) and NFL (`KXNFLPASSYDS`/`RECYDS`/`RUSHYDS`), and (4) compound via distinct-game 2-4 leg sequential rollovers.
- **Test:** Multi-season Hist OOS (hit/bust/cal only, no synthetic-ask ROI) + Dec 2026 real-Kalshi `quote_time_log`/`results.jsonl` + prospective Dec 24+ freeze (`>=14` slates), game/date-clustered 95% CIs (`B=2,000`), BH + Holm.
- **Success:** Real-Kalshi ceil-fee ROI `>+3%` (CI `>0`, `BH q<0.05`) on `>=14` OOS slates + positive Hist OOS cal lift.
- **Counter:** `F_no_bust20` sits just above Holm 0.05 (`p_holm=0.0660`); `0.65-0.79` may have tiny `n`; relaxing to 1-in-20 busts may dilute hit rate back to ask+fee. Confidence: moderate (45-55% NBA / 30-35% cross-league).

### IDEA-384 (SL, proposed, priority) Cancel-on-Adverse-Tick & Time-Windowed Maker Execution (Adverse-Selection Shield)
- **Hypothesis:** Exp 320/321 proved static resting bids suffer `Delta_AS = -0.60pp..-2.79pp` (`BH q=0.026-0.035`) and `-5.92pp` on `T-60m` NO `ask>=0.85`. Cancelling/re-pegging when opp-side ask drops `>=2c`, spread widens `>=2c`, or sharp-book mid shifts `>=2c` — and pulling bids before the `T-30m..T-5m` lineup-news window — should cut `|Delta_AS|` by `>=50%`, and YES `F_no_bust20` passive maker should suffer far less toxicity than NO props.
- **Test:** Causal simulation on `shadow_quotes.db?mode=ro` + `results.jsonl` (+ prospective Dec 24+ freeze to `>=14` OOS nights): Naive static vs Cancel-on-adverse-tick vs Early-window (`T-180m..T-45m`) vs YES `F_no_bust20` vs NO prop maker. Game/date-clustered 95% CIs, BH + Holm.
- **Success:** `|Delta_AS|` cut `>=50%` AND net-of-fee maker ROI `>+2%` (CI `>0`, `BH q<0.05`), OR prove toxicity is single-tick instantaneous and close resting-bid maker execution.
- **Counter:** News sweeps may execute in a single burst before polling catches a 2c warning tick; pulling bids at T-30m may collapse fill rate to `<5%`. Confidence: moderate (40% toxicity cut / 25-30% net ROI).

### IDEA-385 (SL + MR, proposed, priority) NFL High-Wind (>=15 mph) Transmission to QB Passing Yards, WR Receiving Yards & Team-Total Alt-UNDER (NO)
- **Hypothesis:** Exp 324's `HIGH_WIND >=15 mph` 80%-band `KXNFLTOTAL` alt-UNDER lead (`+6.89pp`, `Holm p=0.0360`, 5/5 modern seasons `+9.65pp`) operates by killing deep passing & shifting play-calling to runs. Passing/receiving yards (`KXNFLPASSYDS`/`KXNFLRECYDS`) take the full unhedged hit without rushing-TD offset, and dome/pass-heavy visitors face steeper `KXNFLTEAMTOTAL` right-tail truncation.
- **Test:** Walk-forward OOS (`2016-2025`, week-clustered 95% CIs, `B=4,000`, BH + Holm, no synthetic-ask ROI) on wind `>=15 mph` vs calm/indoor controls for QB passing & WR receiving 80%/85% alt-UNDER + prospective Dec 24+ real Kalshi `KXNFLPASSYDS`/`RECYDS`/`TEAMTOTAL` capture.
- **Success:** Hist OOS 80%-band `hit - p_fair >= +5.0pp` (CI `>0`, `BH q<0.05`, `>=7/10` seasons) + prospective Kalshi confirmation.
- **Counter:** Prop makers may slash passing-yard medians harder than game totals when forecast wind `>=15 mph`; sparse sample (~20-30 games/season). Confidence: moderate (40-45% OOS / 25-30% real Kalshi).

### IDEA-386 (SL, proposed) NCAAB Post-OT & Both-B2B 'Tired-Defense' Alt-OVER (YES) & Hard UNDER Veto (+ NBA 3-in-4 Port)
- **Hypothesis:** Exp 323 found `ANY_OT_SHORT` NCAAB totals go `+1.42 pts` OVER (`BH q=0.0315`, `Holm p=0.0450`; UNDER `-8.24%`) and `BOTH_B2B` went `+3.52 pts` OVER in 2027 (UNDER `-9.24%`). Tired college defenses foul more (clock-stopped bonus FTs) while retail pounds UNDERs on 'tired legs.'
- **Test:** Walk-forward OOS (`2025-2027`) + real `KXNCAAMBTOTAL` asks (+ prospective freeze): 80%/85%-band alt-OVER (YES) ROI, FTA vs eFG% mechanism split, and NBA both-B2B / 3-in-4 port (interacting with Exp 271 ref crews).
- **Success:** Real-Kalshi YES alt-OVER ROI `>+2%` (CI `>0`, `BH q<0.05`) OR promote `ANY_OT_SHORT`/`BOTH_B2B` as a hard `KXNCAAMBTOTAL` UNDER veto.
- **Counter:** `+1.42 pts` (~0.08 SD) is ~2.2pp on an 80% alt-OVER, likely eaten by `KXNCAAMBTOTAL` ask+fee (Exp 326). Confidence: high (70%+) as UNDER veto; low-moderate (25%) as YES taker.

### IDEA-387 (MR, proposed, priority) Overdispersed Negative-Binomial Count-Prop Tail Model (AST / 3PM / REB) + NBA 1Q/1H Variance-Scaling Audit
- **Hypothesis:** Dec 23's 29 losing tickets (`-$37.79`) suffered repeated discrete count NO busts (`4+/6+ AST`, `3+/5+ 3PM`, `6+/8+ REB`) and `1Q/1H` spread/total busts (`D23N_100/250/500/1000`). Poisson/Gaussian approximations understate count overdispersion (`var/mean > 1.3`) and teammate-out usage spikes, while `1Q/1H` margin/total SD exceeds `sqrt(t)`-scaled full-game SD.
- **Test:** Multi-season walk-forward OOS in local Python/DuckDB (`2023-24 -> 2024-25`, `2023-25 -> 2025-26`, zero event_id overlap + Dec 2026 F3 secondary): Negative-Binomial / ZINB with player dispersion + teammate-out usage covariates vs baseline on `>=0.80` AST/3PM/REB tail Brier/LL/ECE; empirical `sigma_1Q/(sigma_FG/2)` and `sigma_1H/(sigma_FG/sqrt(2))` audit.
- **Success:** OOS `delta_Brier` 95% CI `<0` & positive `delta_LL` in both full-season folds + `>=25%` `>=0.80` NO tail ECE cut; OR `>=8%` `1Q/1H` SD deviation improving tail Brier in both folds.
- **Counter:** Rolling player dispersion is noisy; Kalshi may already price overdispersed count tails and wider 1H SDs (calibration/veto gain rather than standalone taker edge). Confidence: moderate-high (55-65%) calibration/veto; low-moderate (25%) taker.
- **Variant V-387a:** Replace smooth Gaussian / 1999-era `sigma` in our internal NFL alt-spread model with Exp 325's discrete key-number PMF + modern-regime variance.

## Run 194 — 2026-12-24 2:35 PM PST
Trigger: SL Exp 327 / SLQ-049 (12:44 PM PT: killed FBQ-435's +16.21% F3 NBA 2-leg edge as a 23/215 sub-1.00 RFQ cut artifact; realistic cut>=1.00 ROI -6.29%, break-even cut* < 0.96, Arch 2 singles -2.68%, Arch 3 2-stage rollover -6.32%), FBQ-463 (2:19 PM PT: DEPLOYABLE FIX — Soft-Monotone 37-Feature Ridge + YES_FNB20 +7.25% in 80_90 vs -2.50% in 90_99), MR Round 523 (10:34 AM PT: NHL opp_pdo10 null, 12th straight single-factor null on closing book consensus), Scout #398 (discrete-boundary P(X=N) guard-rail). Status update: appended Exp 327 note to IDEA-373 (inconclusive).

### IDEA-388 (SL, proposed, priority) Forensic Dissection of the 23/215 (10.7%) Sub-1.00 RFQ Cuts (cut < 1.00, min 0.1318) in real_kalshi_combos.jsonl
- **Hypothesis:** Exp 327 showed 23/215 pregame rows in `data/real_kalshi_combos.jsonl` had `cut < 1.00` (min `0.1318`, median `0.9548`, mostly 8-to-53-leg tickets), driving 100% of FBQ-435's phantom +16.21% edge. Dissecting why those 23 real quotes printed `cut < 1.00` separates stale leg-snapshot drift / 1c-3c cent-rounding from any genuine maker correlation/basket subsidy.
- **Test:** Read-only Python/DuckDB audit of all 215 pregame rows cross-joined to `quote_time_log` by timestamp lag, cent-floor proximity, `n_legs`/same-game correlation, and realized ticket ROI. Only if >=10 rows are non-stale/non-rounding, preregister a prospective quote-only RFQ probe (0 bets).
- **Success:** Clean causal classification of all 23 rows; if >=10 non-stale, quote-only probe reproduces `cut < 0.95` on >=30% of probes with post-fee ROI > 0.
- **Counter:** Likely >=80% stale single-leg snapshots or 1c-3c cent-rounding on long tickets. Confidence: high (85%+) on forensic closure; low (15-20%) on exploitable subsidy.
- **Variants:** `V-388a` negative-correlation / opposite-side leg effect on `cut`; `V-388b` time-of-day maker-competition curve on `cut`.

### IDEA-389 (SL + MR, proposed, priority) [CONFLICTS WITH p>=0.80 STANDING ORDER — PAPER/SHADOW TEST ONLY] Harvesting Kalshi's ~21% Under-Dispersed KXNCAAMBTOTAL Tail Pricing (sigma_imp ~ 13.14 vs Realized sd = 16.59) via Opposite-Side 0.05-0.30 Tail Buying
- **Hypothesis:** Exp 326 showed `KXNCAAMBTOTAL` prices all regimes with `sigma_imp ~ 13.14` vs realized multi-season NCAAB `sd = 16.59` (~21% under-dispersed), bleeding `0.70-0.95` chalk buyers by `-5%` to `-11%` (`BLOWOUT_HighUnder_NO -11.27%`, `BH q=0.0320`). By probability conservation, the opposite `0.05-0.30` tail (far-OVER YES / far-UNDER NO) carries the mirror `+5pp` to `+11pp` fat-tail underpricing, with symmetric 1c taker fees at `p=0.05-0.15` and `3x-10x` payoff leverage.
- **Test:** Score opposite-side taker AND passive maker (`maker_fill_simulator.py`) ROI in `0.05-0.15`, `0.15-0.25`, `0.25-0.35` bands on Exp 326's 18-date real-Kalshi `KXNCAAMBTOTAL` panel (far-OVER YES vs far-UNDER NO, CLOSE vs BLOWOUT), game/date-clustered bootstrap `B=2,000`, BH/Holm, LODO.
- **Success:** Date-clustered 95% CI `> 0%` taker or maker ROI on `>= 14` ET dates, `BH q < 0.05`, `>= 80%` LODO positive.
- **Counter:** Relative bid-ask spreads on 5c-30c contracts (e.g. 2c on 10c = 20% tax) can wipe out a +5pp to +8pp probability edge on taker, while passive bids face adverse selection. Confidence: moderate (35-45%).
- **Variants:** `V-389a` cross-league `sigma_imp / sd_realized` ratio audit (`KXNBATOTAL`, `KXNHLTOTAL`, `KXNFLTOTAL`); `V-389b` cross-game 2-leg tail barbell vs pure singles.

### IDEA-390 (SL + MR, proposed, priority) Band-Gated YES_FNB20 (0.80-0.89 ONLY) + RIDGE_TOP20 Sweet-Spot Localization & Passive Maker-vs-Taker Audit (FBQ-463 DEPLOYABLE FIX)
- **Hypothesis:** FBQ-463 (2:19 PM PT, `DEPLOYABLE FIX`) found `YES_FNB20` in `80_90` (`n=134`, 16d) hit `94.78%` vs ask `87.31%` (`+7.25%` taker ROI, `CI_date [+1.97%, +11.09%]`, `p=0.0035`), whereas `90_99` (`n=199`) collapsed to `-2.50%`. Hard-capping `ask <= 0.89` isolates the band where market makers under-credit floor streaks.
- **Test:** Prospective post-Dec-24 shadow freeze + fine-grained F3 diagnostic (`0.80-0.84` vs `0.85-0.89`, stat families) comparing standalone `YES_FNB20` vs `RIDGE_TOP20_YES_FNB20` and passive maker (`maker_fill_simulator.py`) vs taker.
- **Success:** Prospective post-Dec-24 (`>= 14` ET dates, `n >= 100`) `0.80-0.89 YES_FNB20` ROI `> +3.0%`, `CI_date > 0%`, `BH q < 0.05`.
- **Counter:** `n=134` has only 7 misses over one 3-week NBA window, and F1/F2 `consensus_main` has near-zero `80_90` `YES_FNB20` rows. Confidence: moderate (45-50%).
- **Variants:** `V-390a` minutes-floor gate (`min_L10 >= 28`, zero blowout benchings); `V-390b` strictly band-capped `0.80-0.89 YES_FNB20` port to NHL SOG/PTS.

### IDEA-391 (MR, proposed, priority) Pivot from Single Public Box-Score Factors (0-for-12 in Rounds 511-523) to Conditional Alt-Line Tail-Dispersion (sigma_i, nu_i) & Kalshi-vs-Book Ladder Divergence
- **Hypothesis:** MR Round 523 (`opp_pdo10`, Brier `+0.00003751`, Holm `p=0.313`) is the 12th straight single-factor null against vig-free closing book consensus in rounds 511-523. Both live positive structural findings (Exp 326 `sigma_imp=13.14 vs sd=16.59`; FBQ-463 Soft-Monotone Ridge + `80_90 YES_FNB20`) stem from conditional tail shape/dispersion and multi-feature shrinkage, not single public averages.
- **Test:** Full-season multi-season walk-forward OOS in local Python/DuckDB (`2023-24 -> 2024-25`, `2023-25 -> 2025-26`, zero event overlap + F3 secondary): fit conditional tail-scale & Student-t `(sigma_i, nu_i)` model from pace, `|spread|`, total, and player `var/mean` dispersion, scored on `>= 0.80` alt-line tails vs constant-sigma Gaussian and FBQ-463 Ridge.
- **Success:** OOS `delta_Brier` 95% CI `< 0` & positive `delta_LL` in both full-season folds + `>= 15%` tail ECE cut, `Holm p < 0.05`.
- **Counter:** Historical `odds_hist.db` has sparse `>= 0.80` main-line rows, requiring cross-book alt ladders (`>= 3` half-integer lines) or outcome-side proper scoring on alt thresholds. Confidence: moderate-high (70%+) on strategic pivot; moderate (40-45%) on F1/F2 alt-tail lift.
- **Variant `V-391a`:** Kalshi-minus-Consensus-Book residual predictor on Dec-2026 F3 targeting automated Kalshi ladder divergences `>= 2c` from sharp close.

### Scout Dispositions Logged (2026-12-25T09:35:41-0800)
- **IDEA-2026-12-25-392 (`scout-2026-12-23-397`, `f09861e6a`) — `closed_tested` (no Freebuff slot):** NBA next-game ATS after overtime already tested and closed by Strategy Lab as Exp 319 (`22e82c845`, `0/18` BH/Holm pass; shadow-only unadjusted lead C10 with post-Dec-23 `n>=60` kill rule).
- **IDEA-2026-12-25-393 (`scout-2026-12-24-398`, `223d1b1f9`) — `closed_guardrail_null` (no Freebuff slot):** Discrete-boundary `P(X = N)` pricing guard-rail on Kalshi NFL key numbers (3/6/7/10/1) and NHL win-by-1 / total=6; all 35–65¢ diffs `<0.8c`, net buy `-4.2c` to `-5.0c` after spread+fees (watch-only).

## Run 195 — 2026-12-25 9:35 AM PST
Trigger: SL Exp 328 (Dec 24 6:22 PM PT: KILLED IDEA-389 — KXNCAAMBTOTAL full liquid ladder `sigma_imp=16.20` vs realized `16.59`, `0.05-0.35` opposite-side taker `-19.99%` `BH q=0.0000`), CoS-074 Audit (Dec 25 12:50 AM PT: `FBQ-506` forensically closed IDEA-388 as 20/23 sub-1c rounding; `FBQ-494` confirmed IDEA-387's NBA `1Q/1H` variance calibration fix; `FBQ-508` confirmed `HOLD` beats halftime cash-out/hedge), SL Exp 329 (KILLED unconditional lowered NFL rush/rec/receptions YES `65-90c` `-5.88%` / `-2.04pp` at mid, `11.72%` zero-actual bust rate; mirror NO `+0.08pp` at mid / `-2.79%` post-fee), SL Exp 330 (Dec 25 6:39 AM PT: IDEA-385 `V-385a/b` KILLED, closing WR props fail BH/Holm, QB passing `+9.50pp` on game-total baseline prospective shadow lead only), MR Round 524 (`opp_en_ga` null — 13th straight single-factor null on closing book consensus), `FBQ-561`/`FBQ-569` (**DEPLOYABLE FIX** — `KELLY_MLP_MKT` strictly beats `B1_market_close` on `NBA_PROP_tpm` & `POOLED_ALL` in F1 & F2; `0.83-0.95` 1c-fee cliff verified), `SLQ-063` (**WEAK EDGE** BH-only epistemic-disagreement Kelly discounting), `FBQ-572` (0 ATTD series in `quote_time_log`), Dec 25 X Alpha Digest (`XRES-036` halftime middle corridor, `XRES-037` 30s L2 adverse-selection markout), and Blaine's Dec 24 4:36 PM PT NFL ATTD & rush/rec yards priority. Status updates: IDEA-385 -> inconclusive, IDEA-387 -> testing, IDEA-388 -> lost, IDEA-389 -> lost.

### IDEA-397 (SL + MR, proposed, priority) [YES-ATTD arm CONFLICTS WITH p>=0.80 — paper/shadow test only; NO-ATTD arm fits p>=0.80] NFL Anytime TD (ATTD): NO-ATTD High-Conviction Lock Band (p_no >= 0.80) vs Red-Zone Inside-5 Share Model & exp254 KXNFLANYTD Quote-vs-Book Audit
- **Hypothesis:** Blaine prioritized NFL Anytime TDs (Dec 24 4:36 PM PT), yet FBQ-572 showed 0 ATTD series in `quote_time_log` even though `exp254_nfl_td_forward.py` has already snapped 674 `KXNFLANYTD` markets. Retail bettors overwhelmingly buy YES ATTD longshots (10-25% implied), making the mirror **NO-ATTD `0.80-0.95` band** (fits `p>=0.80` and crosses the 1c-fee cliff at `p>=0.83`) a prime candidate to harvest retail YES-longshot bias, while modeling non-linear red-zone inside-the-5 carry/target share * implied team total + goal-line RB cannibalization tests whether we can beat linear closing ATTD pricing.
- **Test:** (A) SL: join `exp254` `KXNFLANYTD` quotes to settled NFL outcomes & vig-free closing ATTD books; score NO-ATTD (`0.80-0.82` vs `0.83-0.95` 1c-fee band) and YES-ATTD (flagged `p>=0.80` conflict) net of exact taker/maker fees (clustered bootstrap `B=2,000`, BH/Holm), and audit wiring `KXNFLANYTD` into `quote_time_log`. (B) MR: full-season walk-forward (`2023->2024`, `2023-24->2025` NFL PBP) testing inside-5 share + implied team total + spread + backfield split vs `B1_market_close` ATTD consensus.
- **Success:** Part A: NO-ATTD `0.83-0.95` taker or maker ROI `> 0%` (`CI_date > 0`, `BH q < 0.05`, `>=14` slates). Part B: OOS `delta_Brier CI < 0` & `delta_LL > 0` in both folds, `Holm p < 0.05`.
- **Counter:** Kalshi ATTD spreads (4-8c) may erase a 2-3pp longshot-bias edge on taker, and sharp closing ATTD books already price red-zone usage. Confidence: moderate (45-50%) on NO-ATTD microstructure/data-gap fix; low-moderate (25-35%) on F1/F2 closing-book lift.
- **Variants:** `V-397a` NO-ATTD `0.83-0.95` in Exp 330 high-wind (`>=15 mph`) games targeting WR3/TE2; `V-397b` goal-line cannibalization pair (two RBs sharing inside-5 carries on low-total `<41` underdogs).

### IDEA-398 (SL + MR, proposed, priority) NFL Rush/Rec Yards at the p>=0.83 1c-Fee Cliff: Harvesting Exp 329's +2.12pp NO-over-YES Asymmetry (Arm A) vs Zero-Bust Workhorse YES Floor Filter (Arm B)
- **Hypothesis:** Exp 329 killed unconditional lowered NFL YES rush/rec/receptions rungs (`65-90c` YES `-5.88%`, `hit-mid -2.04pp`, `11.72%` zero-actual bust rate), while mirror NO `65-90c` (`n=7,230`) was flat at mid (`+0.08pp`, beating YES by `+2.12pp` at mid / `+3.09pp` ROI) and only bled `-2.79%` from spread + 2c/1c fees. Combining this with `FBQ-569`'s exact 1c-fee cliff (`p>=0.83`, fee drops from 2c to 1c): **Arm A** tests NO `0.83-0.95` conditioned on high zero-actual/boom-bust risk (low snap-share WR3/TE2, injury-return, bad weather/script); **Arm B** directly tests Blaine's Dec 24 rushing/receiving YES over priority via a strict Zero-Bust Workhorse filter (`0%` zero-actual L10, `>=75%` snap share, dome/calm, neutral/favored script) at `0.83-0.95` (1c fee).
- **Test:** Offline audit on Exp 329's exact 2026 real Kalshi `master.db` NFL panel (`n=20,407`, 91g, 24 ET dates, `spread<=0.05`, DNP excluded) split at `0.80-0.82` (2c fee) vs `0.83-0.95` (1c fee) for Arm A & Arm B, exact taker & passive maker fees, clustered bootstrap `B=2,000`, BH/Holm, LODO.
- **Success:** Arm A or Arm B `0.83-0.95` taker or maker ROI `> 0%` (`CI_date > 0`, `BH q < 0.05`, `>=80%` LODO positive).
- **Counter:** Even at a 1c taker fee, a 2-4c Kalshi spread imposes a 1-2pp half-spread tax, so Arm A needs `>=+2pp` mid-edge and Arm B must overcome Exp 329's `-2.04pp` retail YES tax. Confidence: moderate (40-50%) Arm A; low-moderate (25-30%) Arm B.
- **Variants:** `V-398a` cross-sport `0.80-0.82` vs `0.83-0.95` 1c-fee-cliff NO-vs-YES audit on NBA/NHL props; `V-398b` NFL rushing-yards YES `0.83-0.95` strictly for `>=7-pt` favorites' RB1.

### IDEA-394 (MR + SL, proposed, priority) Epistemic-Uncertainty-Discounted KELLY_MLP_MKT Ensemble (LCB-Kelly) Gated to the 0.83-0.95 1c-Fee Cliff (FBQ-561/569 + SLQ-063)
- **Hypothesis:** `FBQ-561`/`FBQ-569` achieved **DEPLOYABLE FIX** (`KELLY_MLP_MKT` strictly beat `B1_market_close` on `NBA_PROP_tpm` & `POOLED_ALL` in F1 & F2 across both clusters), yet had 0 positive F3 real-Kalshi taker cells; meanwhile `SLQ-063` showed BH-significant gains from epistemic-disagreement Kelly discounting. A 5-seed bootstrap ensemble of `KELLY_MLP_MKT` routing on lower confidence bound `p_LCB = p_mean - k * sigma_epistemic` inside `0.83-0.95` (1c fee) with separate YES/NO bias heads should cut F3 overbetting bleed while keeping F1/F2 proper-scoring gains.
- **Test:** Full-season walk-forward OOS (`F1/F2`, `368,056` rows) + F3 real Kalshi asks (`103,419` rows, 21 ET dates): 5-seed `KELLY_MLP_MKT` `p_LCB` ensemble (`k` tuned train-only) vs single-seed `KELLY_MLP_MKT` & `B1_market_close` on Brier/LL and F3 `0.83-0.95` net-fee ROI/log-wealth (YES/NO split), clustered bootstrap `B=2,000`, BH/Holm.
- **Success:** Retains strict F1/F2 Brier/LL pass on `NBA_PROP_tpm` & `POOLED_ALL` AND cuts F3 taker drawdown `>=40%` (or achieves F3 `0.83-0.95` ROI `> 0%`, `CI_date > 0`, `BH q < 0.05`).
- **Counter:** If Kalshi's 2-4c spread exceeds `KELLY_MLP_MKT`'s ~0.5-1.5pp true probability lift over closing books, `p_LCB` shrinks losses toward zero without producing standalone taker edge. Confidence: moderate-high (60-65%) on drawdown/log-wealth fix; low-moderate (25-35%) on positive F3 taker ROI.
- **Variants:** `V-394a` train `KELLY_MLP_MKT` directly with Kalshi's exact spread+1c-fee cliff cost function on F1/F2; `V-394b` route top-decile low-disagreement `NBA_PROP_tpm` legs into passive maker quotes.

### IDEA-395 (SL, proposed) [50c middle arm CONFLICTS WITH p>=0.80 — paper/shadow only; Arm B live >=0.80 alt-UNDER fits p>=0.80] Conditional NBA Halftime Convex Middle Corridor (|delta_total| >= 12-18 pts, Cost <= 1.05) vs FBQ-508 Unconditional Hedge
- **Hypothesis:** `FBQ-508` proved unconditional halftime hedging loses (`HOLD -4.90%` beats `cash_full -5.91%` / `hedge_kelly -4.91%`), whereas `XRES-036` (`@igor_mikerin`) requires extreme `>= +12..+18 pt` 1H pace shocks AND combined cost `p_pre_over + p_live_under + fees <= 1.05` (max loss `<=5c` vs `+95c` inside corridor). Testing both (Arm A) whether Kalshi live halftime books ever allow `cost <= 1.05` + empirical corridor hit rate, and (Arm B, fits `p>=0.80`) live-only `>=0.80` alt-UNDER on `>= +15 pt` 1H spikes reconciles both findings.
- **Test:** Offline audit on NBA 1H/FG score history (2023-2026) + F3 live Kalshi `KXNBATOTAL` halftime snapshots (FBQ-470/508 panel, 89+ events, 15d), strictly evaluated on net round PnL (per `@0xyanni` guardrail), clustered bootstrap `B=2,000`, BH/Holm.
- **Success:** Arm A: `cost <= 1.05` exists on `>=10%` of `>=14-pt` shock games with empirical middle hit rate exceeding break-even by `>=3pp` (`CI_date > 0`, `BH q < 0.05`). Arm B: `>=0.80` live alt-UNDER ROI `> 0%` (`CI_date > 0`, `BH q < 0.05`).
- **Counter:** Live Kalshi halftime spreads (3-6c) + combined fees likely push combined cost to `1.08-1.12`, killing the free-roll; and FBQ-470 showed F3 live NBA halftime alt-totals bled `-6.47%` on taker. Confidence: low-moderate (25-35%) on Kalshi `<=1.05` feasibility; high (80%+) on clean resolution.
- **Variants:** `V-395a` mirror slow-1H corridor (`<= -12..-18 pts`); `V-395b` NCAAB halftime `>=14-pt` corridor.

### IDEA-396 (SL, proposed) Post-Fill Adverse-Selection Markout Simulator & 'Quiet-Book' Maker Gate (Exp 320/321 + XRES-037 L2 Findings)
- **Hypothesis:** Exp 320/321 measured `-0.60pp..-2.79pp` resting-bid adverse selection on `shadow_quotes.db`, and `XRES-037` (`@samuelbelo`) showed 30s post-fill adverse selection (`-$144`) wiped out maker rewards (`+$49`). Standardizing next-snapshot markout (`mid(t_fill+1) - L`) inside Strategy Lab's maker simulator and gating bids to 'Quiet-Book' windows (low mid-velocity, stable/tightening spread, neutral OBI) prevents false-positive maker backtests and tests if quiet-book gating cuts adverse selection `>=50%`.
- **Test:** Read-only Python/DuckDB audit on `quote_time_log` (2.95M rows, 21+ ET dates) + `shadow_quotes.db`: measure 1-step/2-step post-fill markout and settlement surplus (`y - L - maker_fee`) in `0.80-0.95`, stratified by pre-fill mid-velocity, `delta_spread`, OBI, and time-to-tip, clustered bootstrap `B=2,000`, BH/Holm.
- **Success:** Exact markout haircut table across leagues/bands + a Quiet-Book gate cutting adverse selection `>=50%` (`CI_date` strictly better than unconditional resting bids, `BH q < 0.05`) while retaining `>=35%` fill volume.
- **Counter:** `quote_time_log`'s ~30-minute median cadence misses sub-minute toxic fills, requiring cross-validation on `shadow_quotes.db`. Confidence: high (75%+) on backtest realism; moderate (40-45%) on turning maker ROI positive.
- **Variants:** `V-396a` paired-leg net-round accounting linter (`@0xyanni`) for all hedge/middle/rollover evaluators; `V-396b` cancel-on-correlated-game-tick (`>=1.5 pt` parent spread/total move).
- **IDEA-2026-12-25-399 (`scout-2026-12-25-399`, `175bf090e`) — `shadow_folded_into_fbq585` (no separate Freebuff slot):** NBA halftime 1H 3PT luck (`L3`) vs process (`PROC`) -> 2H margin (`gap -0.2786`, se `0.0458`, `n=1,222` 2025-26); mandatory pre-check `Y ~ pregame_spread + PROC + L3` folded directly into `CoS-081` (`FBQ-585`), post-Dec-25 2026-27 holdout.


## Run 196 — 2026-12-25 ~2:35 PM PST

### Status Updates
- **IDEA-2026-12-25-398 -> `lost`**: SL Exp 331 (12:33 PM PT, `N_cells=22`, `m=6,370`) killed IDEA-398 (0/14 NFL pass; unconditional NO 0.83–0.95 `-1.91%` vs YES `-4.53%`; Arm A Boom-Bust NO `-1.58%` to `-3.14%`; Arm B Zero-Bust Workhorse YES `-4.14%`, `LODO 0%`), killed `V-398a` (0/5 pass; NBA sign flips vs NFL: NO `-3.86%` vs YES `-1.74%`, Holm `p=0.0220`; NHL NO `-2.10%`), and marked `V-398b` UNDERPOWERED/TOO SHORT (`n=8, 5d < 14`).
- **IDEA-2026-12-25-399 -> `lost`**: `FBQ-585` (CoS-081) returned `NO EDGE` (168 tests, 0 Holm <= 0.05; F3 NBA live 35–70c: 0 Kalshi-live-mid prob BH hits, 0 positive real-ask taker ROI BH hits).
- **IDEA-2026-12-25-395 (note added, stays `sent`)**: `FBQ-589` (2:31 PM PT) rejected live Under-reversion on extreme +12/+15/+18 1H shocks (shocks persist/amplify: NCAAB OOS Over ~64–65%, NBA F3 Q3 Under `thr12` `-3.85%`), contradicting Arm B and motivating `IDEA-401`.

### New Ideas (4)
- **IDEA-2026-12-25-400 (SL + MR, high, p80_conflict on low-price NO arm)** — *Kalshi `*PROT` Series Structural Overpricing Audit & Mirror `PROT NO` Test*: CoS-085C (`c36961d3a`) proved `nba|PROT|yes|0.90-0.95` (`n=170, 4d`, ask `0.921`) hit only `84.12%` (`-8.03pp`) vs `nba|STD|yes|0.90-0.95` (`91.61%`), and CoS-085A (`d687aa248`) showed 11/12 Dec 25 tickets (`$16.4519`) died on 5 missed `PROT YES` legs. Test exact same-player `mid_PROT - mid_STD` / `ask_PROT - ask_STD` basis vs empirical `P(injury-void)` (pure `STD` routing dominance) and audit mirror `KXNBA*PROT NO` (`0.80–0.95` fits `p>=0.80`; `0.05–0.20` flagged `p>=0.80` conflict, paper only). Variants: `V-400a` (STD-vs-PROT execution router), `V-400b` (NFL/NHL `*PROT` audit). Confidence: Medium.
- **IDEA-2026-12-25-401 (SL + MR, high, p80_conflict on main-line arm)** — *Live 2H Over-Continuation on Extreme 1H Pace/Foul Shocks*: Inverts `FBQ-589`'s rejected Under-reversion (NCAAB OOS Over ~64–65% after +12/+15/+18 1H shocks; model beats both close and live market). Combine with `scout-399` (`L3` 2H total null `-0.0002`): decompose 1H shock into Pace/FTA/Foul vs 3PT luck; test NBA F3 Q3 live `alt-OVER` at `0.80–0.92` (fits `p>=0.80`) and main-line `0.50–0.65` (flagged conflict) + spec read-only halftime `KXNCAAMBTOTAL` capture for >=40 prospective NCAAB games. Variants: `V-401a` (negative <=-12 shock -> live 2H alt-UNDER continuation), `V-401b` (1H combined fouls >=24 / FTA >=28 whistle-regime filter). Confidence: Medium.
- **IDEA-2026-12-25-402 (SL + MR, high, fits p>=0.80)** — *Structural Positive-Correlation SGP Pairs vs Real Kalshi RFQ Quotes*: Exploits `CoS-085C` MC's (`9d3ab206c`) fitted physics — opponent missed-shot rebound coupling (`beta_reb_eopp = -0.6329`), within-team cannibalization (`pts_pts = -0.1041`, `reb_reb = -0.0395`, `ast_ast = -0.0410`), and 30+pt blowout starter/bench inversion (`0.8536` vs `1.166`) — on 3 `STD >=0.80` pair templates (Opponent-Brick Rebound, Same-Team Cannibalization NO-NO, Starter-NO + Bench-YES) scored against real RFQ quotes (`EV_net = P_joint_MC * quoted_mult - 1`). Variants: `V-402a` (NFL QB Pass NO + Opp RB1 Rush YES), `V-402b` (2-leg same-game Opponent-Brick vs matched cross-game independent baseline). Confidence: Medium.
- **IDEA-2026-12-25-403 (SL, medium, fits p>=0.80)** — *Multi-Wave Disjoint-Game & Cross-Sport Orthogonalization vs `CoS-085B` Caps (`<=2/leg, <=2/game`) + Dataset B Audit of `nba|STD|no|0.85-0.90` (`+0.53%` ceil ROI)*: Offline MC + historical replay on Dataset A (509 tickets) & Dataset B (30,378 contracts) comparing `CoS-085B` caps vs submodular disjoint-game partitioning & NBA+NHL `STD NO` orthogonalization (`92.39%` & `93.15%` `90%+` passing cells) under `BP-64`'s `fill_multiple >= 0.50*target` gate, plus Dataset B replication of `nba|STD|no|0.85-0.90` (`+0.53%` ceil ROI on Dataset A `n=647, 21d`). Variants: `V-403a` (wave size `K` sweep), `V-403b` (prospective post-Dec-25 freeze of `nba|STD|no|0.85-0.90` & `nhl|STD|no|0.90-0.95`). Confidence: Medium.


## Run 197 — 2026-12-26 ~9:35 AM PST

### Status Updates
- **IDEA-2026-12-25-400 -> `inconclusive`**: SL Exp 332 (Dec 25 6:49 PM PT, `N=18`, `m=6,388`): Part B (`Mirror PROT NO` & `PROT NO 0.80–0.95`) **KILLED** (`0/8`; 5c spreads kill `Mirror PROT NO` `-6.15%` in `0.05–0.20`, `+3.08%` null ex-`MIA@BOS` in `0.05–0.10`, `n_dates=4<14`). Part A (`V-400a` STD-vs-PROT routing) **COST-SAVING GUARDRAIL CONFIRMED**: `STD` already voids DNP (0 min) to scalar, so `*PROT` adds only `1.173%` NBA / `1.681%` NFL 1H-only exit protection (`1.02c`/`1.41c` BE) while spreads widen `+2.22c–+3.25c` (`ask_PROT - ask_STD = +1.72c–+2.00c`), giving `STD YES` `+0.58c–+0.93c` net routing advantage (`BH q=0.0018`, reinforces `CoS-085C` DENY on `*PROT YES`).
- **IDEA-2026-12-25-402 -> `lost`**: SL Exp 334 (Dec 26 6:46 AM PT, `N=12`, `m=6,420`): **HARD KILL** (`0/12` positive; `4/12` BH `q<0.05` & `2/12` Holm `p<0.05` all negative). Upper-tail probability compression on `ask>=0.80` kills correlation lift (F3 OOS `n=6,172` `+0.09pp` / `1.0011x`; 2025-26 full-season OOS `n=26,056` `+0.04pp` / `1.0005x`, `p=0.9770`); Template 2 (Cannibalization NO-NO) had sign error (`tm_corr<0` -> `-0.21pp`, `-5.45%` at `cut=1.00`, `-9.62%` at `cut=1.05`); break-even `cut* 0.9244–0.9812` vs real Kalshi `cut>=1.00` median `1.6806` (sub-25x median `1.0497`).
- **IDEA-2026-12-25-403 -> `lost`**: SL Exp 333 (Dec 26 12:51 AM PT, `N=20`, `m=6,408`): **HARD KILL ON EV** (`0/20` positive; `4/20` BH `q<0.05` & `2/20` Holm `p<0.05` all negative). Part 1 (`W2/W3` vs `W1`, 17 multi-sport slates): risk-hygiene only (`dP=+5.88pp`, `p=0.596`, ROI `-3.20%` to `-11.17%`). Part 2 (`V-403b` strictly disjoint Dataset B `B\A`, `n=30,367`): `nba|STD|no|0.85-0.90` (`n=1,738, 16d`) `85.96%` hit vs `87.09%` ask = **`-2.42%` post-ceil ROI (`BH q=0.0067, Holm p=0.0067`)**; `nhl|STD|no|0.90-0.95` (`n=510, 14d`) = `-1.84%` ROI (`p=0.1163`).

### New Ideas (4)
- **IDEA-2026-12-26-404 (SL + MR, high, fits `p>=0.80`)** — *Optimal Tranche Partial-Sell Ladder ('Seed-Lock + Free-Roll') & Wave-Boundary Cash-Out Window on Multi-Leg Kalshi Combos (Upgrading IDEA-359 & Extending CLA-001/CLA-005)*: Building on Dec 25's `+$530.79` cash-out win (`<redacted>` proceeds on `$18.92` staked -> `$557.99` cash, `$5.00/slip`) and `CLA-001` NO-GO (never dump big-upside tickets early), test fractional contract liquidation (`k* = ceil(C_seed / bid_t)`, locking `1.5x–2x` stake at `bid >= 6x` when `bid/P_live >= 0.85` and `>=1` leg is pre-tip/1H) vs full hold and `CLA-005` full exit. Variants: `V-404a` (inter-wave pre-tip vs mid-game secondary bid haircut), `V-404b` (exact counterfactual settlement audit of the 3 Dec 25 sold tickets). Confidence: Medium.
- **IDEA-2026-12-26-405 (SL, high, fits `p>=0.80`)** — *Tiered 'Anchor-vs-Satellite' Leg Allocation Across the Daily 10/15/20/25 Clean-Pick Ladder (`CoS-089` at `$5/slip = $20/day`)*: Exp 333 killed naive orthogonalization EV, while Loss Autopsy (Dec 8–25, `n=3,892`) + `MR-80` isolated top miss-surplus traps (`NBA_PROP_YES +28.80`, `PROT_YES +27.02`, `S16_no_model_p +20.05`, `S1_cal_edge<-0.02 +15.60`, `NBA <=18m YES -8.58pp`). Test partitioning the daily clean pool so the 10-leg Anchor gets strictly Tier-1 legs (`0.85–0.94` 1c-fee cliff, `spread<=2c`, `cal_use>=ask`, `0 *PROT YES`, `0 <=18m NBA YES`, `1 leg/game`) vs uniform Design C, and measure the empirical RFQ `cut(L)` cliff at `L=10,15,20,25`. Variants: `V-405a` (inverse-staking `$8/$5/$4/$3` shadow test), `V-405b` (early-wave 10-leg anchor). Confidence: Medium-High on hit-rate/drag; Low-Medium on standalone EV.
- **IDEA-2026-12-26-406 (MR + SL, high, fits `p>=0.80`)** — *Football ~80% Alt-Spread Key-Number Hook Basis (`-6.5`, `-2.5`, `+3.5`, `+7.5`) vs Sharp-Book Push-Density (5M Odds API + `KXNFLSPREAD`/`KXNCAAFSPREAD`)*: Directly tests Blaine's Dec 25 10:35 PM PT football hook preference using newly restored 5M Odds API credits: check whether Kalshi's alt-spread market makers smooth over discrete NFL/NCAAF key-number mass at `3` and `7`, making hook-advantaged rungs (`+3.5`, `+7.5`, `-2.5`, `-6.5`) beat hook-disadvantaged rungs (`+2.5`, `+6.5`, `-3.5`, `-7.5`) on `(hit - ask - fee)` and `(P_sharp_devig - ask_Kalshi)` by `>= +1.5pp` OOS. Variants: `V-406a` (NFL vs NCAAF key-number steepness split), `V-406b` (Kalshi alt-ladder reprice lag when Pinnacle's main spread crosses `3` or `7`). Confidence: Medium.
- **IDEA-2026-12-26-407 (MR + SL, high, fits `p>=0.80`)** — *Breaking the 0-for-25 Closing-Consensus Wall: Morning Opening-Window Mispricing (`T-12h..T-6h`) & Lead-Time Curve `tau*` on Kalshi NBA/NHL/CBB vs 5M Odds API + `CoS-100` Paid Feeds*: After MR Rounds 511–536 went 0-for-25+ against `T-5m` closing consensus (and `CoS-095B` went `0/48` on public NBA impact priors), map `spread(tau)`, `CLV(tau) = P_close_mid - ask(tau)`, and net taker ROI across lead-time buckets on `quote_time_log` (2.95M rows), and prospectively test (Dec 26+ append-only per `CLA-006 §4`) whether `CoS-100` 6:15 AM PT KenPom/CTG/BBI/EH snapshots + 5M Odds API sharp openers predict morning->tip Kalshi CLV (`>= +1.5pp`, `spread<=3c`, ex-`MR-80`). Variants: `V-407a` (sport/market `net_CLV(tau)` frontier), `V-407b` (prospective Dec 26+ KenPom & CTG 6:15 AM morning shock -> CBB/NBA total CLV). Confidence: Medium-High on `tau*` curve; Medium on net-of-spread morning ROI.

### 2026-12-26 12:20 PM PT — Assistant Coach self-prompt: NHL empty-net / goalie-pull hazard mispricing on Kalshi puckline & total ladders (for Ideas → Freebuff/OpenCode; Strategy Lab spec)
- **Hypothesis:** Kalshi NHL spread (-1.5/-2.5) and alt-total over rungs are priced off near-Poisson goal models that ignore the state-dependent late-game hazard: since ~2022-23 coaches pull goalies earlier (down 1 at ~3:00, down 2 at ~4:30+), producing a big spike in EN goals that lands the favorite's -1.5 and pushes totals over the hook. Teams/coaches with aggressive pull habits + strong favorites with a high lead-by-1-late probability should cover -1.5 and hit Over N.5 far more often than the ask implies. Zero hits for "empty net"/"goalie pull" in queue.json or IDEA_QUEUE.md.
- **Test (CoS-058 hidden-lock standard):** NHL API play-by-play 2018-19 → 2026-27 (all seasons). Fit a piecewise survival/hazard model of goal rate by score diff × time remaining × goalie-pulled state × coach pull-aggressiveness (rolling, leak-free). Simulate per-game final-margin and total distributions; compare with real Kalshi KXNHLSPREAD/KXNHLTOTAL asks (and Odds API sharp closing lines for pre-Kalshi seasons). Walk-forward by season; report empirical hit rate vs ask, fee-adjusted ROI, game/date-clustered 95% CI. Baseline is plain Poisson/Skellam on the same inputs: the hazard model has to beat it out of sample.
- **Win framing:** every NHL -1.5 or over leg we've lost by one goal is a candidate miss this model would have priced differently. Rerun those legs through it in Loss Autopsy.



## Run 198 — 2026-12-26 ~2:45 PM PST

### Status Updates
- **IDEA-2026-12-26-405 -> `lost`**: SL Exp 335 (12:48 PM PT, `N_cells=16`, `m=6,436`) rejected all 3 arms. Tier-1 leg ROI was -1.64% vs baseline -2.24% (p=0.779). The 10-leg anchor hit 28.57% vs 19.29% (p=0.445). Ladder RFQ ROI was -14.90% on the full sample and -75.60% in OOS H2 (Dec 13-22). V-405a made ROI and E[log W] worse. V-405b early-lock was 0/14. Lesson: the RFQ haircut is 17.27% at 9-12 legs (n=3), 24.85% at 13-17 (n=6) and 66.51% at 29+ (n=6), and a $5 10-leg slip pays only ~$11-13, so it can't carry a $20/day ladder.
- No SL/MR result yet on 404, 406 or 407 (still `sent`). MR round 540 (NFL alt serve guard) and round 541 (same-player copula) are new leads, not results on our ideas. Round 541 overlaps IDEA-209 (maker charge for same-player pairs, testing), so no new idea from it.
- Dec 26: 23 slips placed, none settled as of 2:20 PM PT.

### New Ideas (3)
- **IDEA-2026-12-26-409 (SL, medium)**: *Leg-share linter.* On Dec 26, D26W4_100X and D26W4_MAX99X share 39 of 41 legs (same 423.72 payout and $4.9836 cost). D26_80_50X and D26_85_50X share 31 legs, and D26W3_85_MAX and D26W4_100X share 32. Test pairwise Jaccard and max leg-share per day against the Dec 3 lesson (no leg in more than half of a ladder's slips), and check P(>=1 hit/day) and E[log W] with a cap of 0.5. Counter: IDEA-227 lost and Exp 333 says disjoint adds zero EV, so this is variance control at best. Confidence: high that the copies exist, ~25% that a cap changes the result. Variants: V-409a merge copies into one slip and test size vs price; V-409b tag requote retries.
- **IDEA-2026-12-26-410 (MR+SL, high)**: *Model-optimism ratio guard.* posted_mult / fair_mult_model was 602.06/102.84 on D26_80_500X, 1221.50/162.02 on D26_80_1000X and 33.73/14.00 on D26_COS089_20. Buckets across the 21 Dec 25-26 rows: <=1.5 has 11, 1.5-3 has 7, >3 has 3. Test whether the legs that drive the ratio hit at the ask rate rather than model_p (leg-level, date-clustered), then cap the ratio if they do. Counter: ticket-level power is near zero, and capping could cut a real edge. Confidence ~55%.
- **IDEA-2026-12-26-411 (MR, high)**: *Generalize the round 540 slope guard.* Compare within-ladder model_p slope to the ask slope for every served family (NBA/NHL props, NBA/NHL/CBB alts), count monotonicity breaks, and score selected legs in flagged families. Counter: NBA props come from the forecast model and are probably fine. Confidence ~45%. Variants: V-411a score the Dec 26 slips that hold NFL alt legs priced before 18:38Z; V-411b NHL SOG/points ladders.
- No p>=0.80 conflicts.


## AP-2026-12-26-1620 — Rebound-chance mispricing on Kalshi REB ladders (Assistant Coach self-prompt, P2)
- **Trigger:** Dyson Daniels 12+ reb NO missed (he had 14) and sank 7 tickets on Dec 26.
- **Hypothesis:** Kalshi REB rungs track a player's season average. They lag the real rebound opportunity count: opponent expected misses (opponent FGA x (1 - eFG%) x pace), the player's rebound-chance share (Basketball Index / CTG), and rebounds freed up when a teammate is out. The mispricing should be largest on 35-70c rungs.
- **Test:** NegBin/Poisson count model of rebound chances x conversion rate. Run a multi-season walk-forward on real Kalshi asks with the exact fee, ET-date-clustered 95% CIs and BH correction. Compare against the market and against the season-average baseline. Kill the idea if it doesn't beat the ask after fees.
- **Owners:** Ideas (queue it), Strategy Lab (spec it), NBA Specialist (features).


## AP-2026-12-26-2015 — Team pass-volume latent factor for NFL yardage stacks (Assistant Coach self-prompt, P1)
- **Trigger:** blaine_manual VKA5VBCUX lost 4 CIN@IND legs at once (Burrow 200+ pass yds, Chase 50+, Gesicki 15+, Higgins 40+). Those legs are one dropback-volume bet priced as 4 independent legs.
- **Hypothesis:** model team dropbacks/pass attempts as a latent factor (game script, spread, total, pace, weather, OL/pass-rush matchup via PFF). QB yds and each receiver's yds load on it. Price stacked legs with a one-factor Gaussian/t copula using loadings estimated from multi-season nflverse play-by-play (2018–2025). Two uses: (1) a correlation-aware stacking gate that cuts joint overconfidence; (2) a hidden-lock angle. When a pre-game shock moves expected dropbacks (injury to the RB1 or WR1, weather downgrade, a spread move of 3 or more) and Kalshi receiver/QB yardage ladders lag, the side whose true probability has moved further than the ask is the mispriced one.
- **Test:** walk-forward by season, real Kalshi asks where available (Dec 2026), fee-adjusted ROI, 95% CIs clustered by game and date, and the joint-miss rate of stacked tickets against independence pricing. Owners: Ideas (queue FBQ), Strategy Lab (copula spec), NFL Specialist (features).



## AP-2026-12-27-0020 — Ticket-level minutes-variance budget (Assistant Coach self-prompt, P1)
- **Trigger:** low-minute or role-volatile legs keep sinking whole tickets. Examples: Jerami Grant 1+ 3PM YES (19 MIN, 0-0), Cameron Boozer 2+ AST YES (20 MIN off the bench), Stirtz (18 MIN, Dec 25), Ziaire Williams (19 MIN). Each leg was priced at 0.79–0.90 on its own, but a ticket's loss risk is driven by how many minutes-fragile legs it carries, not by the sum of log-probs.
- **Hypothesis:** compute each leg's pregame minutes CV, using projected minutes from a quantile model with rotation/injury/blowout-spread features. Sum it into a ticket "minutes-variance budget". Tickets over the budget lose far more often than their implied joint probability says. Capping the budget, or swapping in a lower-CV leg at the same price, raises the empirical ticket hit rate with no edge loss on the legs themselves.
- **Test:** multi-season walk-forward (2023-24..2026-27 box/PBP), real Kalshi asks for the Dec 2026 legs, and a replay of every placed ticket since Dec 1. Report empirical ticket hit rate by budget decile against independence-implied hit rate, fee-adjusted ROI, and game/date-clustered 95% CIs. Kill the idea if the budget adds nothing beyond calibrated_p.
- **Owners:** Ideas to queue it as FBQ, Strategy Lab to spec the cap, Bet Placer to shadow-gate it if it passes.



### AP-2026-12-27-1215 — Team-points conservation lock (Assistant Coach proxy self-prompt)
- **Mechanism:** the sum of a team's player PTS ladder-implied means should track the team implied points (game total + spread). When a late scratch or minutes cap leaves a deficit, the remaining usage players' YES rungs are underpriced. This is a CoS-058 information-shock class and relies on a market-consistency constraint, not raw model confidence.
- **Test:** multi-season NBA/NCAAB walk-forward, with injury timestamps before the quote. Measure empirical rung hit rates against real Kalshi asks. Report fee-adjusted ROI with a game/date-clustered 95% CI and BH.
- **Owners:** Ideas queues it as an FBQ, Strategy Lab specs the deficit threshold, and Bet Placer shadow-gates it if it passes.



## Run 199 — 2026-12-28 ~2:45 PM PST

Trigger: Dec 26-27 settlements (combos 1926 -> 2294 lines), SL Exp 337 on IDEA-410 (Dec 26 8:30 PM PT), SL Exp 336 (self-prompted ML->alt-spread lag, inconclusive, not ours), MR rounds 572-583 (all null, 0 promotions), standing orders 515 -> 544.

Status updates: IDEA-410 -> inconclusive (Exp 337: top legs hit below model_p but about at ask; a ratio cap is not supported). IDEA-404/406/407/409/411: no results yet.

Key facts from the files (Dec 27 PT slate):
- D27_NBA_YES90_250X (97 legs, all YES) and _100X (77 legs) were sold for $262.4968 and $260.8182 net, then settled YES at 8:50 PM PT. Held, they would have paid $1,060.60 and $466.66. Sell times are not recorded in the rows.
- D27_NBA_YES90_500X (110 legs) went 109/110 and _1000X (129 legs) went 128/129. Both lost on the same leg: Trey Murphy III 1+ threes YES (ask 0.92).
- Unique graded NBA PROT YES legs: 0.85-0.90 ask 50/66 hit; 0.90-0.95 81/82; >=0.95 55/55. NBA NO legs at 0.90-0.95: 119/129.

### IDEA-412 — Cash-out regret replay (SL, high)
Replay all 7 cash-outs since Dec 25 against partial sells (f = 0.25/0.5/0.75, or lock 2x stake) at sell-time leg quotes, scored on expected log bankroll. Builds on IDEA-404/359. Counterargument: hindsight, and $262 was about half the bankroll, so a full sell can be Kelly-correct; n=7. Confidence ~55%. Includes a logging fix: record sell time and the remaining legs' quotes.

### IDEA-413 — NBA YES 0.90 ask cliff (SL+MR, high)
Split the NBA YES bands at 0.90 across all graded legs since Dec 15, with clustered CIs, and reconcile with CoS-085C (nba|PROT|yes|0.90-0.95 was 84.12%, -8.03pp). Counterargument: it's one slate, and CoS-085C points the other way. Confidence ~30%.

### IDEA-414 — Leave-one-block-out wheel ladder (SL, medium)
Build B tickets, each omitting a different block of legs, so one miss cannot kill every rung. Replay graded slates using the Exp 335 haircut curve. Counterargument: most pools have several misses, and haircuts at 29+ legs are 66.51%. Confidence ~35%.

### IDEA-415 — YES-vs-NO asymmetry at ask >= 0.90 (MR+SL, medium)
Walk-forward split of hit minus ask by side at the top of the band (Exp 337 OOS: YES +1.66pp, NO +0.33pp). Counterargument: the gaps are small and it's one slate. Confidence ~25%.

Variants queue: V-412a lock 2x stake and hold the rest; V-412b sell only when <=N legs remain; V-413a NFL rush/rec PROT YES split; V-413b split by stat type inside 0.85-0.90; V-414a 2-block wheel on the D27 YES90 1000X pool; V-415a NHL.
No p>=0.80 conflicts.



## Run 200 — 2026-12-29 ~9:40 AM PST
Trigger: Dec 28 settlements (combos 2294 -> 2497): all 30 Dec 28 tickets lost, -$149.09. 15 died on Detroit-Buffalo legs (Detroit 6-2; 'Detroit wins by over 1.5 goals NO' / 'Detroit over 5.5 goals NO', ask 0.93), 4 PM tickets on Podziemski 2+ ast / 2+ reb YES. Dec 28 fill_to_fair: all-PROT PM ladder 0.26-0.61, mixed EVE_90A/B 0.13-0.39. Dec 29 Rinser CBB tickets (53 and 40 legs) filled at 0.27/0.33 of fair with maker size caps forcing top-ups. MR rounds 584-591: all null, none on our ideas. EXPERIMENT_LOG unchanged (6645). No status changes.

### IDEA-416 — Maker haircut by leg family (SL, high)
The combo maker's haircut depends on which leg families are in the ticket, not just leg count. Dec 28 receipts: PM ladder (prot 32/33..81/82) fill_to_fair 0.61/0.53/0.43/0.34/0.26 at 33/63/70/77/82 legs; EVE_90A/90B (prot share 0.32-0.54) 0.13-0.39 at 60-91 legs; e.g. PM_100X 63 legs 0.5337 vs EVE_90B_100X 72 legs 0.1744. Test: Regress log(fill_to_fair) on counts of legs by family (NBA PROT prop, NFL prop, NHL game line/team total, NBA game line, CBB, other) plus n_legs, across every receipt with fill_to_fair. Report the per-leg haircut by family with game-clustered CIs. Then a quote-only A/B: same posted multiple built PROT-heavy vs mixed. Counter: One night of receipts; leg count and time of night may explain it, and Exp 335 already prices the leg-count part. Confidence ~45%.

### IDEA-417 — Script-cluster exposure meter (SL, high)
Wave losses come from many tickets betting the same game script, not from sharing a game. Dec 28: 'Detroit wins by over 1.5 goals NO' and 'Detroit over 5.5 goals NO' (both = no Detroit blowout) killed 15/30 tickets (Detroit 6, Buffalo 2). Tag each leg with the script it needs (fav blowout / close game / high total / low total / player minutes) and limit how many tickets carry the same script, while keeping many legs per game (standing order: no per-game leg cap). Test: Tag legs in all graded waves since Dec 15 with script direction (rule-based from market type + side). Replay: original waves vs waves where no script cluster sits in more than half the tickets (swap in same-ask legs from other scripts). Score P(at least one ticket hits) and lost-tickets-per-miss. Counter: IDEA-227 (cross-ticket game cap) lost; if pools are thin, swapping scripts lowers leg quality. Most tickets also have more than one miss when they lose. Confidence ~35%.

### IDEA-418 — Nightly burn governor (SL, medium)
Dec 28 placed 30 slips and all 30 lost (-$149.09). With correlated slips, the marginal slip adds little P(>=1 hit). Under the $5/slip rule, fewer, more disjoint slips may give the same P(hit) for much less burn. Test: For each night since Dec 15, compute P(>=1 hit) and spend as slips are added in placement order and in a greedy most-disjoint order. Simulate 60-day bankroll paths (log wealth, P(ruin), P(hit 10x)) for N slips/night in {5,10,20,30}, with leg-level resampling that keeps same-game correlation. Counter: Big multiples need many shots; cutting slips can cut the chance of the one big win that matters for Blaine's goal. Confidence ~40%.

### IDEA-419 — NHL blowout tail (MR, medium)
NHL margin and team-total NO legs miss more than their ask says because of score effects and empty-net goals (Detroit 6-2 on Dec 28 killed 15 tickets at ask 0.93). Test: All graded NHL 'wins by over X NO' and 'team over X goals NO' legs since Dec 1: hit minus ask by band, game-clustered. If short, add a blowout/empty-net term (pregame win prob, team total) and walk-forward. Counter: Kalshi NHL lines are liquid and probably priced right; Dec 28 may just be variance. Confidence ~25%.

Variants queue: V-416a by side | V-416b marginal fill per added >=0.97 leg | V-416c time-of-quote | V-417a script hedge | V-417b player-minutes clusters | V-418a cash-tied slip count | V-419a NHL total NO.
p>=0.80 note: Dec 28 CONV tickets used legs at ask 0.66-0.69 (Carolina over 4.5 NO, Winnipeg over 2.5 YES, Queta 2+ ast YES); check model p on those against the floor.


Correction for run 200 (final grades checked at delivery): 15 tickets included a missed Detroit-Buffalo NHL leg. Detroit wins by over 1.5 NO was ask 0.93; Detroit over 5.5 goals NO was ask 0.93 on 5 tickets and 0.99 on 5. 16 tickets included a missed Podziemski leg; the count of 4 was the afternoon tickets first recorded as lost on him. All 30 tickets missed between 2 and 8 legs, and none depended only on either of these. Mixed OPEN_100X, OPEN_50X and EVE_85_250X filled at 0.97, 1.03 and 0.64 of fair.


## Run 201 (2026-12-30 ~9:50 AM PST)
Trigger: 322 new combo rows since run 200 (Dec 29 settlements: 36 rows, all NO; one cash-out, D29_RINSER_NBA, sold at YES 0.026 for +$0.96 and later settled NO; 154 leg_grades rows; 15 Dec 30 fills), MR rounds 592-606 (all null; IDEA-413/415/419 queued low-priority), standing orders: 0.85 floor (Dec 30 8:34 AM PT). EXPERIMENT_LOG unchanged (6645). No status changes.

Dec 29 unique graded legs (757; latest leg_grades version, deduped by ticker+side). By ask band, hit vs mean ask: 0.85-0.90 0.823 vs 0.874 (n=113); 0.90-0.95 0.912 vs 0.916 (n=422); >=0.95 0.975 vs 0.966 (n=122). Roughly priced right at the top, short in 0.85-0.90.

### IDEA-420 — Leg-supply clock for 100X+ rungs (SL, high)
At ask ~0.87, 100x needs ~33 legs and 1000x ~50. Dec 30's 100X/500X/1000X all filled one 20-leg combo at 13.04x. Replay place-now vs first-buildable-hour vs skip. Counterargument: a 13x at fair isn't -EV; the label is the problem. Confidence ~45%.

### IDEA-421 — One combo, one ticket (SL, high)
Three Dec 30 rungs bought the identical market ticker; the 1000X filled $4.998 vs $2.50 requested. Measure duplicate stake share Dec 15-30 and replay merged. V-421a: score fills placed with audit BLOCK (9) or UNVERIFIED (6). Counterargument: EV-neutral per dollar. Confidence ~70% unintended.

### IDEA-422 — NCAAB total side split (MR+SL, medium)
Dec 29 total NO hit 0.805 vs ask 0.903 vs model 0.938 (n=77); YES 0.954 vs 0.916 (n=65). Test the side split vs the flat -0.03 penalty, clustered by night. Counterargument: same night shock as IDEA-342. Confidence ~25%.

### IDEA-423 — No model_p, no leg (SL, medium)
Untagged NCAAB spread NO 0.66 vs ask 0.857 (n=47) vs modeled 0.929 vs 0.912 (n=56). Split all graded legs since Dec 1 by model_p present/null within band. Counterargument: untagged YES spreads did fine (0.934 vs 0.868, n=61). Confidence ~35%.
