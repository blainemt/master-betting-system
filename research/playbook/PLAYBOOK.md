# The Kalshi Playbook — what we have actually learned (living book draft)

Started Nov 24 2026 8:55 PM PT by Grok (head coach + player), after Blaine: *"come up with unique and true perspectives on your own instead of regurgitating information… iterate on it… to the point where you're so good you could write a book or teach a class"* and *"that's where the model comes in. you take all of this into account and form your own perspective that works."*

**How to read this.** Every claim is falsifiable and carries one status:
- **CONFIRMED** — supported by our own out-of-sample (OOS) or held-out evidence; file / commit / numbers cited.
- **REFUTED** — our evidence says no (power caveats noted).
- **OPEN** — not yet decided; a preregistered test lives in [CLAIMS_TESTS.md](CLAIMS_TESTS.md) under the same ID.

Provenance tags: **[OURS]** = my own synthesis or inference from our data; **[LIT]** = the idea comes from published literature (see `research/PAPERS_REVIEW.md`, `research/methods_literature_2026-11-10.md`, `research/grok_work/sportsbook_psychology_lit_2026-11-22/LIT_REVIEW.md`); **[LIT→OURS]** = literature idea, our own test or twist. No number below is invented; if a number is missing, the claim is OPEN.

**The model is this book's working perspective.** Each CONFIRMED claim maps to a model feature or rule in [MODEL_INTEGRATION.md](MODEL_INTEGRATION.md); it goes live only after the OOS promotion gate defined there. Each OPEN claim has a feature-test spec. The model is judged only by OOS results. Machine-readable registry: [claims.json](claims.json).

Status counts (Nov 24 2026, v1): **CONFIRMED 20 · REFUTED 8 · OPEN 16 · total 44.** (+C5.Q1–Q6 and C8.1–C8.8 added Nov 25; claims.json is the live count.) Codex lane `playbook_claims` and the end of every COACH_AS_BLAINE round update these.

Main evidence files (commit = last commit touching the file at writing time):
| Short name | File | Commit |
|---|---|---|
| NBA-EDGE | research/grok_work/nba_edge_2026-11-24/RESULTS.md | ec400243 |
| MASS | research/mass_search/LEADERBOARD.md, TEST_COUNTS.csv | 58a9824e |
| ALT-LADDER | research/grok_work/alt_ladder_2026-11-23/RESULTS.md | 64f60d12 |
| LEDGER | research/bankroll_scaling/LEDGER.md | 65200c35 |
| PAPER | data/paper_trial_2026-11-06_to_2026-12-05/ledger.json (cumulative) | 3012e924 |
| GROWTH | research/grok_work/growth_plan_2026-11-22/GROWTH_PLAN.md | bf29b8d0 |
| HYPLEDGER | research/grok_work/HYPOTHESIS_LEDGER.md | 6c068ba7 |
| TAILCAL | research/grok_work/tail_calib_2026-11-10/REPORT.md | a4579915 |
| UNDERSEL | research/grok_work/under_overconf_2026-11-10/REPORT.md | 689852a3 |
| QUICKT | research/grok_work/sportsbook_psychology_lit_2026-11-22/QUICK_TESTS_RESULTS.md | 5afe4e20 |
| SGCORR | research/grok_work/samegame_corr/result.json | 4bb5c53b |
| BLAINE-NFL | research/grok_work/blaine_nfl_ml_2026-11-24/REPORT.md | d74c2283 |
| CALBOARD | research/calibration_board.md | 11a10062 |
| LANES | research/codex_buckwild_2026-11-17/lanes/*/round_*/REPORT.md (Nov 24) | various |

---

## Chapter 1 — Where an edge can and cannot live on Kalshi (microstructure, fees, maker vs taker)

My thesis: on the deep, high-frequency Kalshi markets the price is already the best forecast we have, and the only thing a taker pays for is immediacy. An edge therefore has to come from one of three places: (a) markets that repeat too rarely for the price to learn, (b) being the one who *provides* immediacy (maker), or (c) information that arrives after the quote and before the market reacts. Everything we have tested so far lands on the wrong side of that line.

**C1.1 [OURS] On Kalshi NBA player props the bid/ask midpoint *is* the calibrated forecast.**
Falsifier: OOS hit rate differs from the mid by more than ~1 pt in either direction.
Status: **CONFIRMED.** OOS Nov 16–23 (18,244 legs, 51 games): YES hit 41.9% vs mid 41.8%; NO 56.5% vs 56.7%. Recalibrating the Kalshi price barely moves Brier (0.18099 vs 0.18101). [NBA-EDGE §1] QUICKT also found NBA props mean residual vs mid −0.00 pts [95% CI −0.78, +0.77], 34,557 rows / 173 games.

**C1.2 [OURS] The taker's loss on NBA props is the cost of immediacy (half-spread + fee), not a forecasting error — about 2–3¢ per contract.**
Falsifier: taker ROI on a random NBA prop sample is ≥0 or worse than −5¢/contract.
Status: **CONFIRMED.** Every OOS ask band has hit < ask (e.g. 85–90¢ band: hit 83.4% vs ask 87.0%) [NBA-EDGE]. Paper trial: 47,306 candidate legs at one contract each lost $1,504.01 ≈ −3.2¢ per contract [PAPER cumulative, as of Nov 24 11:02 AM PT].

**C1.3 [OURS] Kalshi price efficiency scales with how often a series repeats: high-frequency series (NBA props) show no side bias, low-frequency/new series (NFL props) show YES (over) overpricing.**
Falsifier: across all Kalshi series, |mean residual vs mid| shows no negative relation with markets-per-week / series age.
Status: **OPEN** (test T-C1.3). Supporting pattern only: NFL props mean r −2.48 pts [−4.92, +0.07], 39 games, with the 0.40–0.85 mid bands at about −4.9 pts and p<0.05 [QUICKT]; NBA props −0.00 pts [QUICKT]. The P5 lead (NFL prop NO 15–60¢: +2.87 pp, 90% LCB +0.26, n=3,701 / 39 games; holdout +1.85 pp, LCB −1.16) [GROWTH] is the one live candidate this claim predicts.

**C1.4 [LIT→OURS] The favorite–longshot bias shows up recently on NBA game-line alt rungs (YES 80–97¢ overpriced), but buying NO does not yet harvest it after fees.**
Falsifier: forward NO-side ROI on those rungs is ≤0 over ≥30 fresh games, or YES hit ≥ ask.
Status: **OPEN** (T-C1.4 = existing frozen watch `shadow_gameline_no.py`, games from Nov 25). Evidence so far: YES 80–97¢ hit 81.1% vs 89.0% ask in VAL+HOLD (−10.0% ROI, 90% CI −18% to −3%), but NO pooled −10.4% (CI −32% to +14%) [NBA-EDGE]. ALT-LADDER TEST: NBA game rungs priced 75%+ hit 0.807 vs 0.869 ask (559 rungs / 27 games). Literature origin: the classic racetrack favorite–longshot bias (PAPERS_REVIEW); our twist is that on Kalshi the bias sits on the *favorite* side of alt ladders, the opposite of the racetrack direction.

**C1.5 [OURS] "Deep NO at 90–98¢ is nearly free money."**
Status: **REFUTED.** Per-leg hit − cost: NFL −0.72 pp (n=1,922, 90% LCB −1.78), NBA −3.81 pp (n=5,481), NHL −3.12 pp (n=4,446) [GROWTH §2]. The tiny margin at the top of the ladder is eaten by the fee and by rare blowups.

**C1.6 [OURS] Resting maker orders at or below the mid on NBA props earn positive EV after adverse selection.**
Falsifier: filled orders' hit rate minus fill price ≤ 0 (game-clustered CI), i.e. fills are toxic enough to eat the half-spread.
Status: **OPEN** (T-C1.6; lane `nba_maker` has run 4 rounds, all NEEDS_FORWARD_DATA [LANES]). This is the direct consequence of C1.1 + C1.2: if the mid is right, the half-spread is the prize, and the only question is adverse selection.

**C1.7 [OURS] Kalshi combo (RFQ) fills shrink with the posted multiple: about 98% of posted at 4x, 77% at 10x, 50% at 50x, 43% at 90x, and 12–26% at 2,000x+.**
Falsifier: new real fills at a given multiple land outside these bands consistently.
Status: **CONFIRMED** (27 real fills) [GROWTH §0.4]; Nov 22 T4–T6 posted 2,097–5,441x filled 519–668x [GROWTH §1]; Nov 21 T4 posted 1,922.7x filled 233.69x (13.0%) [LEDGER]. My inference: the RFQ maker is charging for correlation and selection risk we can't see; the haircut is a hurdle that rises faster than the payout.

**C1.8 [OURS] The wider the bid/ask spread, the less informative the mid — so model disagreement is worth most exactly where taking is most expensive (wide markets), which only a maker can exploit.**
Falsifier: mid calibration error does not increase with spread width on OOS NBA/NFL/NHL props.
Status: **OPEN** (T-C1.8). Hint: TAILCAL found high-p overs where the no-vig mid (83.8%) looked cheap vs hit (91.8%), traced to a wide-spread artifact; at the actual ask there was no edge.

---

## Chapter 2 — Why most models fail (overconfidence, selection, leakage)

My thesis: our model is not bad on average — it is bad *where we choose to use it*. Selecting legs because the model loves them selects for the model's errors. And the model's real information is already in the price by the time we can act.

**C2.1 [LIT→OURS] The raw model is overconfident at its extremes: legs it rates 90%+ hit far less than it says.**
Status: **CONFIRMED.** Model ≥0.90 legs (val+holdout): 829 legs, hit 80.2% vs model 94.1% vs ask 80.3% [MASS baseline sims]. The market was right; the model was 14 pts high.

**C2.2 [OURS] A large model-minus-market gap is a flag that the model is missing information, not an edge.**
Falsifier: on held-out dates, big-gap legs hit at or above the model's number.
Status: **CONFIRMED.** Model ≥70%, gap ≥0.10: 286 legs / 24 games, hit 69.9% vs model 82.8% vs market 67.2%, same direction on 4/4 dates [HYPLEDGER]. Independent population: 34 real-ticket legs with gap ≥0.10 hit 50% vs model 0.77 / market 0.65 [HYPLEDGER]. ALT-LADDER TEST: NBA player floors cal 0.870 vs hit 0.744.

**C2.3 [OURS] The overconfidence lives in the *selection*, not the base model (winner's curse).**
Falsifier: unselected legs are as miscalibrated as selected ones.
Status: **CONFIRMED (thin).** Unselected rows calibrated within ~2 pts on both test dates while selected Nov 9 unders over-predicted by 12 pts [UNDERSEL]; unconditional tails (p≥0.85 / ≤0.15) were *not* overconfident (pooled ΔLL +0.003, CI −0.027..+0.050) while the mid-range was worse than market (+0.021, CI +0.002..+0.043) [TAILCAL]. Combined with C2.1 (selected-by-model 90%+ legs miss by 14 pts), the error appears when we filter on the model, not before. Caveat: 2–4 dates.

**C2.4 [LIT→OURS] Out of sample our NBA prop model adds zero information beyond the Kalshi price.**
Status: **CONFIRMED.** Market-anchored blend weight on the model residual −0.003 (95% CI −0.126 to +0.148); blend Brier 0.18100 vs ask 0.18101; raw model 0.18720 (worse) [NBA-EDGE]. Game lines too: Benter blend puts negative weight on our game model (NBA −0.33, NFL −0.40, NHL −0.38) [ALT-LADDER]. Literature origin: Benter's market-blend method; our finding is that the right blend weight here is ~0.

**C2.5 [OURS] Our model's information is real but *leading*: it predicts where the Kalshi price will drift, and that drift is fully absorbed before tip.**
Falsifier: on fresh prospective dates the model-gap → later-price-move slope CI includes 0.
Status: **OPEN** (T-C2.5). Discovery only: slope +0.051 (CI 0.012–0.091), 3,880 rows / 17 games / 3 dates; big-gap moves averaged 1.5¢ vs a 4.5¢ half-spread, so untradable as a taker [HYPLEDGER]. If confirmed, this reconciles C2.4 (no outcome info at decision time) with the model not being worthless: it is early, and early only pays a maker (C1.6).

**C2.6 [OURS] Scraped "published-before-tip" timestamps are not evidence that information was available to us before tip; only our own receipt timestamps count.**
Status: **CONFIRMED.** fc_signals_nba R1: 29 validation NBA picks carried the source's pre-tip flag, 0 had a recorded receipt ≥30 min before tip [LANES: fc_signals_nba/round_1]. fc_signals_allsports R1: 0 NFL historical rows usable. A backtest on backfilled media would have leaked.

---

## Chapter 3 — A theory of alt-parlay construction and correlation

My thesis: a parlay doesn't create edge; it multiplies whatever edge (or cost) each leg carries, then the RFQ maker takes a cut that grows with length. With ~zero leg edge, the best parlay is the shortest one — a single.

**C3.1 [OURS] Same-game NBA prop outcomes are nearly uncorrelated, so same-game stacking is neither the danger nor the opportunity people assume.**
Status: **CONFIRMED** (two samples). Same-team all pairs rho 0.0079 [−0.022, +0.044], 22,097 pairs / 34 games [SGCORR]; ALT-LADDER TRAIN rho game-game 0.003, game-prop −0.007, prop-prop −0.054.

**C3.2 [OURS] Correlation risk is concentrated in low-count stats driven by one shared game state — NHL points unders above all.**
Falsifier: within-game pairwise correlation of NHL points-under outcomes is no higher than NBA prop pairs.
Status: **OPEN** (T-C3.2). Anecdote that motivated it: on Nov 21 one SEA@SJ game sank tickets T6–T10 together; NHL "Less points" legs hit 81% vs 84% ask [LEDGER].

**C3.3 [OURS] A parlay of fairly priced legs compounds the per-leg cost: each added leg makes it worse.**
Status: **CONFIRMED.** Pool model≥.75 & ask≥.75 (4,298 val+holdout legs): single −3.5%, 2-leg −8.8% (cross) / −10.9% (same), 3-leg −13.0% / −12.7%, 4-leg −15.2% / −9.2% [MASS sims]. Real money: 197 settled combos, $2,861.32 staked, $37.29 returned; 0 wins in 58 tickets since Nov 10 [LEDGER]. Real legs were close to fairly priced (Nov 20: 66/76 = 86.8% vs 88.2% ask) — the loss is structure, not picks.

**C3.4 [OURS, creative] Among high-probability legs, same-game combinations hit more often than independence predicts in some stat pairs, so same-game 4-leg tickets lose less than cross-game ones.**
Falsifier: on new OOS days, same-game minus cross-game joint hit (matched on ask product) is ≤0.
Status: **OPEN** (T-C3.4). Hint: 4-leg same-game hit 50.2% vs cross 47.1% (ROI −9.2% vs −15.2%); softest-rung pool 4-leg same 51.1% vs cross 47.3% [MASS sims]. But 2-leg same was *worse* than cross (−10.9% vs −8.8%), so the hint is mixed.

**C3.5 [OURS] "Alting every leg down to its softest 75%+ rung creates edge."**
Status: **REFUTED** on NBA. NBA 75%+ game rungs hit 0.807 vs 0.869 ask in TEST (559 rungs / 27 games); the honest finder found 3 NBA game legs in two weeks [ALT-LADDER]. Softest-rung & model ≥0.80 pool: single −4.3%, 4-leg cross −18.4% [MASS]. Alting moves you into the overpriced part of the ladder (C1.4).

**C3.6 [OURS] NFL game alts priced 75%+ are underpriced.**
Falsifier: forward NFL 75%+ game rungs hit ≤ ask over ≥20 games.
Status: **OPEN** (T-C3.6). TEST: hit 0.898 vs ask 0.858, finder legs 10/10, ROI +24.7% — but only 10–12 games, below the 20-game bar [ALT-LADDER].

**C3.7 [OURS] With no proven leg edge the optimal ticket length is 1; with a leg edge, a parlay pays only if the per-leg (hit/price) ratio beats haircut^(−1/n).**
Status: **CONFIRMED** (arithmetic on measured inputs). From C3.3, singles lose least. Using C1.7's haircuts: a 4-leg 10x ticket (haircut 0.77) needs every leg ~6.7% better than its price just to break even (0.77^(−1/4) ≈ 1.067); an 8-leg 50x ticket (0.50) needs ~9.1% per leg (0.5^(−1/8) ≈ 1.091), before fees. No leg source we have comes close.

**C3.8 [OURS, creative] Cross-market ladder constraints (e.g. 3×threes + rebounds ≤ PRA) leave fee-positive arbitrage on Kalshi NBA props.**
Status: **REFUTED** (one snapshot). R163: 754 triples / 10 games, 0 with positive gross or fee-net floor margin; best −$0.61 per $1 minimum payoff [round_163/REPORT.md, 8c6ffb82]. Kalshi keeps its ladders coherent.

---

## Chapter 4 — When public or narrative information is already priced

My thesis: anything that is in a box score, a schedule, an injury report or a headline is in the Kalshi price by the time a normal bettor can act. Stories feel like edges because they are memorable, not because they are unpriced.

**C4.1 [OURS] "Kalshi NBA prop ladders stay stale after late teammate injury news, so betting into them is +EV."**
Status: **REFUTED** (discovery; validation tiny). Teammate OUT ≤120 min before decision with an unchanged ladder: YES −11.3% (1,592 bets / 35 games), NO −3.5% [NBA-EDGE (a)].

**C4.2 [LIT→OURS] Usage redistribution when a rotation teammate is out is already priced; adding it to the model does not improve OOS forecasts.**
Status: **CONFIRMED.** ≥1 rotation teammate OUT: YES −7.3%, NO −8.6% (16.7k bets / 107 games) [NBA-EDGE (b)]; NBA injury adjustment TEST log-loss change −0.00030, p=0.47 [ALT-LADDER].

**C4.3 [LIT→OURS] "Following late steam (or fading drift) into tip is +EV on Kalshi."**
Status: **REFUTED.** Steam ≥+3¢: props YES −8.3%, NO −13.2%; drift ≤−3¢: YES −6.3%, NO −8.3% [NBA-EDGE (f)].

**C4.4 [LIT→OURS] "Fading (or following) public teams beats the price."**
Status: **REFUTED.** Public teams (LAL/GSW/BOS/NYK/PHI) spread YES: +21.5% in discovery → −57.8% in validation [NBA-EDGE]. Blaine's standing order already treats public % as a model input only.

**C4.5 [OURS] A great-feeling NFL moneyline week is usually exactly what the prices predicted.**
Status: **CONFIRMED** (one week, n=12). Blaine's picks went 9/12; expected wins at Kalshi asks 8.23; P(X≥9) = 0.44 [BLAINE-NFL]. Over his history, unique ML sides 27/48 [BLAINE-NFL] (expected-wins comparison for the full history is pending, see T-C4.5b in CLAIMS_TESTS).

**C4.6 [OURS] At fair prices, cashing out a parlay mid-slate is EV-neutral minus the exit spread: it is a variance tool, not an edge.**
Falsifier: across settled cash-out decisions, sale value minus hold value is significantly positive (or negative) after costs.
Status: **OPEN** (T-C4.6; lane `nba_cashout` 5 rounds, 0 eligible events so far [LANES]). The motivating case is real but is one outcome: Blaine's three Nov 21 tickets sold for +$35.94; held, they'd have returned −$20.72 [BLAINE-NFL].

**C4.7 [OURS] Betting-show and media picks carry information not yet in the Kalshi price *at our receipt time*.**
Falsifier: picks captured ≥30 min pre-tip show no residual vs the mid at capture.
Status: **OPEN** (T-C4.7 = research/firecrawl_sources/PREREG_FIRECRAWL.md, forward from Nov 25).

**C4.8 [OURS] NFL home moneylines lose to the posted price in every era.**
Status: **CONFIRMED** (three chronological splits). Bet every home ML: ROI −3.3% (≤2016), −6.6% (2017–20), −4.2% (2021–25) [BLAINE-NFL H1].

**C4.9 [OURS, contrarian] Betting trends that worked before ~2017 have decayed or flipped since, because the cheap public data that let people find them also let markets price them.**
Falsifier: across the catalogue of historical trends, recent-era ROI is not lower than old-era ROI.
Status: **OPEN** (T-C4.9, fed by research/historical_trends/ when it lands; folder exists but had no results at 8:55 PM PT). Seed case: NFL mid-priced dogs (no-vig 35–50%) +4.0% (≤2016) and +6.5% (2017–20), then −5.4% (2021–25) [BLAINE-NFL H2].

---

## Chapter 5 — Human factors that matter versus folklore

My thesis: the human factors bettors talk about (rest, revenge, streaks, travel) are visible in public data, so they are priced. The ones that might matter are those nobody has *at decision time* — late-released assignments, private workload, and the tastes of the bettors themselves.

**C5.1 [LIT→OURS] "Fading back-to-back / rest-disadvantaged NBA teams or players beats Kalshi."**
Status: **REFUTED.** Props b2b YES −3.3%, NO −12.3%; spread b2b YES +20.6% in discovery (32 games) → −11.1% in validation [NBA-EDGE (c)].

**C5.2 [LIT→OURS] "Streaks, revenge and division rivalries beat Kalshi."**
Status: **REFUTED** (where testable). Win streak ≥3 spread YES +11.8% → −37.8% in validation; losing/winning-streak and division cells all non-significant, mostly negative; revenge too few to test [NBA-EDGE].

**C5.3 [OURS] Human factors that are public before the quote are priced; only information released late (e.g. referee assignments, posted the day of the game) can carry residual value.**
Falsifier: a late-released factor (referee crew foul/pace tendencies) shows no residual vs the Kalshi mid at capture on forward games.
Status: **OPEN** (T-C5.3). Referees were untestable so far (no ref data) [NBA-EDGE].

**C5.4 [LIT→OURS] Travel and recent heavy workload lower NBA prop outcomes beyond what the price reflects.**
Status: **OPEN** (T-C5.4; lane `nba_human`). R1: 16 planned travel tests, 2 testable, 0 BH passes; R2 workload: only 155 rows / 4 games usable [LANES: nba_human].

**C5.5 [OURS, creative] Bettor taste shapes Kalshi ladders: the "1+ threes" rung is overpriced because YES on threes is fun to buy.**
Falsifier: on held-out slates, low-threes rungs (1+/2+) hit at or above the ask.
Status: **OPEN** (T-C5.5). Motivating data: Nov 20 real legs on "1+ threes" hit 22/28 (78.6%) vs 87.2% ask; other rungs 44/48 (91.7%) vs 88.8% [LEDGER].

---

**C5.Q1 [LIT→OURS] Basket choice (offense in front of own bench, Voulgaris MFM #674 / Spilker & Deutscher 2024) still moves NBA half scoring today, but it is a stable team habit that team road half splits already capture, so it is no longer a standalone betting edge.**
Falsifier: with archived/forward 1H/2H lines, games where the visitor habitually flips beat the half lines after controlling for team road half splits.
Status: **CONFIRMED (effect) / edge OPEN.** Flip games: 2H−1H +7.9 pts (2022-25), +5.1 (2025-26); pregame-predicted +7.6/+8.6; but after the visitor's prior road D the flip coefficient is +2.6 (z 2.4) PRIMARY and −0.08 (z≈0) in 2025-26 [research/quirky_edges/REPORT.md §1]. Test: T-C5.Q1.

**C5.Q2 [LIT→OURS] NBA scorekeeper generosity is a persistent arena factor (assists, blocks) that prop markets may not price.**
Falsifier: arena-adjusted visiting-player assist projections do not beat pregame assist prop mids/no-vig on >=150 forward legs (90% LCB).
Status: **OPEN** (factor CONFIRMED: arena assist share r=0.62/0.64 OOS, visitor share r=0.49/0.68, blocks r=0.51/0.50; UTA +5.9, HOU −4.6, IND −4.5 pts of visitor FGM assisted in 2025-26) [research/quirky_edges/results/qs_results.csv]. Test: T-C5.Q2.

**C5.Q3 [OURS] A referee-crew "whistle index" (prior FTA/game of the officials) predicts NBA overs.**
Status: **REFUTED** — passed BH in 2021-25 (55.7%, +6.2% ROI, q=0.051) and failed 2025-26 OOS (49.4%) [quirky_edges QO3]. Consistent with C5.3: crew info is priced now.

**C5.Q4 [OURS] Public structural changes (rule changes, schedule formats, mid-season officiating shifts) are priced within weeks; "the market is slow to adjust" is folklore.**
Status: **CONFIRMED** — NFL dynamic kickoff 2024 (51.6% overs wk1-6), touchback-35 2025 (50.5%), CFB 2023 clock rule (48.5% unders wk1-5), NBA post-ASG 2024 (51.2% unders), MLB 2023 (51.0% overs), cross-sport early-season lag R6 49.1% / OOS 48.6% / holdout 49.9% [quirky_edges R1-R6].

**C5.Q5 [OURS] MLB day game after both teams played at night -> unders.**
Status: **REFUTED** — 53.1% (q=0.18) 2022-24, 55.7% 2025, then 50.5% (−3.7% ROI, n=553) in the 2026 holdout [quirky_edges QO19].

**C5.Q6 [OURS] NBA big spreads (>=13) -> garbage-time overs.**
Status: **OPEN** — 56.2% (p=0.03, q=0.18) 2021-25, 54.3% 2025-26, 8-15 in 2026-27 YTD; older seasons ran the other way (44.8%) [quirky_edges QO10]. Test: T-C5.Q6 (forward 2026-27).

**Book evolution / blind spots (research/book_evolution round 1, Nov 25 2026; prereg 36143f86 + 71d1c3eb)**

**C8.1 [OURS] In 2021–25 every behavioural main-line "blind spot" is priced: steam fades, public-team fades, last-game overreaction, tanking spots, portal-era early-season dogs, and tail totals.**
Status: **CONFIRMED** — 83 preregistered PRIMARY cells (both sides); 0 pass BH; 13/83 positive ROI ≈ chance. Fading 2+ pt steam loses in 9 of 10 sport cells (−4.5% to −15.5%) [research/book_evolution/results/b_all_primary.csv, REPORT.md].

**C8.2 [OURS] NBA prop markets are accurate but expensive: the median overround is ~6.8% and not falling (2023-24 → 2025-26), and the no-vig price overstates overs by 1.3–2.1 pp in every season — a bias smaller than the vig.**
Status: **CONFIRMED** — 441,752 quotes / 13 books; retail unders −3.2% ROI [book_evolution E1, B20]. Consistent with C1.1 (Kalshi mid already calibrated).

**C8.3 [OURS] Sportsbooks price props as copies: the cross-book consensus no-vig is at least as accurate as every individual book; BetMGM is the least accurate in every season and BetOnline the most.**
Status: **CONFIRMED** — log loss vs consensus, game-clustered; BetMGM z=3.5–5.0 worse each season; BetOnline z=−2.0 better (2023-24), tied after [book_evolution E2].

**C8.4 [OURS] On Kalshi NBA props the mid is more accurate than Pinnacle's no-vig price; Pinnacle (and retail) prop prices should not be a model input or benchmark — disagreements mostly mean the book is stale.**
Status: **CONFIRMED** — 2,037 matched rungs / 199 games: log loss Pinnacle − Kalshi +0.0031 (DISC, 90% CI +0.0007..+0.0056) and +0.0043 (OOS, +0.0019..+0.0068); gap weight −0.28; when they differ by ≥5 pp, Pinnacle's side hit 30.1%; P3 bets −11¢/−20¢ per contract [book_evolution/PINNACLE.md].

**C8.5 [LIT→OURS] Pinnacle main lines (ML/spread/total) ≈ Kalshi game-line mids, both sharper than retail; no taker edge either way.**
Falsifier: on ≥150 captured games, either source's log loss is better at 90% CI, or Pinnacle-gap bets beat ask + fee.
Status: **OPEN** (T-C8.5; book_evolution F1). Sources: Unabated market-makers post; Covers Sep 2026 (prediction-market makers lean on Pinnacle feeds).

**C8.6 [OURS] Books lag secular scoring drift at the season level (the over rate tracks the year-over-year scoring change), but catch up within weeks, so only a preseason forecast of the drift could exploit it.**
Falsifier: a preseason-only drift forecast does not beat week 1–2 totals (hit ≤52.4%) over ≥3 seasons × sports.
Status: **OPEN** (lag CONFIRMED: Spearman ρ=0.46, n=103 sport-seasons, p=1e-6; intra-season lag NULL per quirky_edges R6) (T-C8.6; F7).

**C8.7 [OURS] NHL: backing the home team when the road team is on the second night of a back-to-back beats the closing ML.**
Falsifier: forward 2026-27 Kalshi NHL ML at ask + fee on ≥150 games has 90% LCB ≤ 0.
Status: **OPEN** — PRIMARY +4.6% (n=685, p=0.18, not BH), OOS +3.6% (n=197), HOLDOUT +0.9% (n=59) [book_evolution B18]. Likely mechanism: backup goalies, which books price only once confirmed (T-C8.7).

**C8.8 [OURS] Price discovery has migrated toward the open: the share of opening-line error that the close removes roughly doubled in the NBA from 2007–14 to 2015–21 (CBB up; NFL/CFB flat), so late (near-close) bettors sit in the most efficient seat.**
Status: **CONFIRMED (basketball)** — NBA 0.043 → 0.095 pts (z=2.3, p=0.02); CBB 0.057 → 0.078 (p=0.06) [book_evolution E8].



## Chapter 6 — Bankroll and variance for a small account chasing large payouts

My thesis: with a $10 bankroll the binding constraint isn't bet sizing, it's the absence of a verified edge, then the number of independent +EV bets per week and book depth. A 750x ticket is not a path to $1M; a proven edge compounded on many independent bets is the only path, and we don't have one yet.

**C6.1 [OURS] On current evidence $1M (or $100k) is unreachable from ~$12.**
Status: **CONFIRMED** (simulation on measured inputs). 140 configs × 100,000 paths: 0 paths reached $1M or $100k by Feb 2029 [GROWTH §0].

**C6.2 [OURS] The binding constraints are (a) a verified edge, (b) independent +EV bets per week, (c) depth — Kelly fraction barely matters.**
Status: **CONFIRMED** (same simulation). Median top-of-book NO depth on NFL 15–60¢ prop rungs $232; NBA/NHL 10–20× thinner [GROWTH §0.2]. Literature origin for fractional Kelly: Baker–McHale (PAPERS_REVIEW); our finding is that at this scale the minimum order size and depth dominate.

**C6.3 [OURS] A displayed 2,000x+ multiple overstates the real payout by 4–8x, so "lottery" tickets have far worse odds than they look.**
Status: **CONFIRMED.** Fills at 12–26% of posted on 2,097–5,441x posts [GROWTH]; 13.0% on a 1,922.7x post [LEDGER]. Real 500x+ band: 53 tickets, $135.40 staked, $0 returned [LEDGER].

**C6.4 [OURS] The P5 lead (NFL prop NO at 15–60¢) is a real, bettable edge.**
Falsifier: forward Thanksgiving–Dec 21 games give 90% LCB ≤ 0 or fewer than the gate's games.
Status: **OPEN** (T-C6.4 = the existing P5 preregistration, R127 `db2e401a`, sealed until Dec 22 8:00 AM PT; gate ≥40 games and 90% LCB > 0) [GROWTH; SCOREBOARD].

---

## Chapter 7 — Running a research program that doesn't fool itself

My thesis: the program's biggest risk isn't missing an edge, it's "finding" one. And right now the bottleneck is clean, timestamped capture, not ideas.

**C7.1 [OURS] When the market is calibrated at the mid, the taker cost shifts every cell's ROI below zero, so positive discovery winners are rarer than chance predicts — and the few that appear are mostly regime swings.**
Status: **CONFIRMED.** NBA edge push: 1/177 discovery cells at p<0.05 (≈9 expected by chance); 24/177 ROI>0, only 8 of those stayed positive in validation (33%, worse than a coin flip) [NBA-EDGE]. Mass search: 67,317 tests per pass, 0 BH passes, 0 survivors, null-permutation runs also 0 [MASS].

**C7.2 [OURS] The game, not the leg, is the unit of evidence; 47,000 legs from 208 games is closer to 208 observations.**
Status: **CONFIRMED.** Alt spread YES cells were positive in Oct 21–Nov 15 discovery and flipped hard negative in validation (e.g. quote-unchanged ≥120m spread YES +19.7% → −13.5%; home spread YES +14.6% → −53.7%) — one game-outcome regime across ~140 correlated games, not a pricing edge [NBA-EDGE §2].

**C7.3 [OURS, creative] Testing against the *mid* rather than the ask will reveal forecasting skill that taker-ROI tests hide — skill that only maker execution can harvest.**
Falsifier: re-running the mass-search cell grid with (hit − mid) as the statistic, under the same BH/holdout rules, finds 0 surviving cells.
Status: **OPEN** (T-C7.3).

**C7.4 [OURS] Our bottleneck is evidence capture, not ideas.**
Status: **CONFIRMED.** On Nov 24, every one of the 10 Codex lanes' latest reports returned NEEDS_FORWARD_DATA (0 inferential tests run in most) [LANES]; 227 Codex buckwild rounds exist; the calibration board certifies 0 segments for real-money parlays across 5,296,047 rows [CALBOARD]. Implication: the next unit of compute is worth most when spent on receipt-timestamped capture and fills.

---

## Inbox — new claims from rounds (the playbook_claims lane files them into chapters)

**C-R249-HOLIDAY-SIDE [OURS; OPEN].** Holiday-eve home/away pricing residual might change sign as travel disruption and host obligations interact; [two-sided falsifier and forward gate](../codex_buckwild_2026-11-17/round_249/CLAIM_TEST.md).


**C-R246-HOLIDAY-SLATE [OURS; OPEN].** Holiday-eve games may exhibit a stronger or weaker shared total-residual shock than ordinary Wednesdays. Falsifier and future-only protocol: [R246 claim test](../codex_buckwild_2026-11-17/round_246/CLAIM_TEST.md); four exposed historical dates do not establish dependence or a trade.


**C-R243-STATE-TIMING [OURS, OPEN].** A fixed NBA total/spread/team-total conditional-floor margin can move in either direction between T−90 and T−30; the displayed best margin may disappear under native depth. Falsifier and future-only unrun test: [R243 claim test](../codex_buckwild_2026-11-17/round_243/CLAIM_TEST.md). No edge or promotion.

<!-- Rounds append new claims here as: **Cx.y [OURS] claim** / Falsifier / Status: OPEN (T-Cx.y) / added by <lane/round> <date PT> -->

**C7.228 [OURS] Ambiguous sports-stat labels can change apparent forecast skill and returns in either direction if fields are mapped without verified provider semantics.**
Falsifier: on independently settled prospective NHL shots, the authenticated and naive-literal mappings have no replicable difference in classification error, or the predeclared minimum evidence gates fail.
Status: **OPEN** (T-C7.228). R228 left 22/27 shot keys unresolved under its conservative alias rule; this is a parser-assumption warning, not a measured grading error. Test: `research/codex_buckwild_2026-11-17/round_228/PLAYBOOK_CLAIM_PREREG.md`.

- [OURS] **C-R229-SCHEMA:** When a source publishes similarly named shot columns without machine-readable definitions, source-grade discrepancies may be asymmetric rather than random; the direction and magnitude are unknown. Falsifier: on a prospective independently authenticated sample, the paired difference is compatible with zero and/or fails the locked threshold below. Status: OPEN (T-C-R229-SCHEMA); not a model feature. Evidence: R229 found metadata missing in 27 selected keys, which establishes a schema gap only, not a grading error.

**C-R230-REFRESH [OURS] Sequential native-book observations can move a total-ladder conditional-floor margin in either direction relative to the inventory snapshot; stale display is not execution.**
Falsifier: a predeclared forward validation confidence interval includes zero or coverage is inadequate.
Status: **OPEN** (T-C-R230-REFRESH); [future test](../codex_buckwild_2026-11-17/round_230/PLAYBOOK_CLAIM_PREREG.md). R230 provides only three stable negative brackets, not proof of this claim.

**C-R267-PAIR-CONCENTRATION [OURS; OPEN].** Selected same-game pairs can appear to beat a product-of-asks baseline chiefly because one high-concentration slate contributes most pairs, even when that appearance would reverse or vanish across dates. Falsifier and proposed future protocol: [R267 claim test](../codex_buckwild_2026-11-17/round_267/CLAIM_TEST.md). R267 is exposed development, not confirmation or a model feature.

## Revision log
- v1 Nov 24 2026 ~9:30 PM PT — 44 claims (20 CONFIRMED, 8 REFUTED, 16 OPEN). research/literature and research/historical_trends existed but had no results yet; their findings enter via the lane.
- 2026-11-25 ~1:45 AM PT: added C5.Q1–C5.Q6 from research/quirky_edges round 1 (Blaine Nov 24 11:53 PM bench-side video + quirky edges request).
- 2026-11-25 ~12:55 AM PT: added C8.1–C8.8 from research/book_evolution round 1 (Blaine Nov 25 12:32–12:34 AM: what books miss / how books evolved / extrapolate / Pinnacle).

**C-R328-SHORT-REST [OURS; OPEN].** NFL divisional familiarity might shift short-week totals pricing error in either direction relative to nondivisional games. [Falsifier and future protocol](../codex_buckwild_2026-11-17/round_328/CLAIM.md); exposed R328 historical results did not pass correction and no model feature is promoted.

**C-R402-PARTICIPATION [OURS; OPEN].** For player-prop contracts with fractional no-entry resolution, a conditional-on-playing forecast can overstate or understate expected settlement in either direction depending on participation chance and fair-price settlement; excluding scratched players after results can bias a published evaluation. Falsifier and forward protocol: [R402 mapping and preregistration](../codex_buckwild_2026-11-17/round_402/MAPPING.md). No economic effect tested or model feature promoted.

**C-R478-INJURY-LIQUIDITY [OURS; OPEN].** A confirmed late absence interacting with teammates' prior usage-redistribution profile and displayed liquidity may change native floor prices in either direction. No edge is established. [Falsifier and prospective protocol](../codex_buckwild_2026-11-17/round_478/CLAIM_TEST.md).

- **[OURS, OPEN; R479]** Blocking opportunities may predict a winner differently when a rim protector is confirmed active and opponent rim-attempt share is high. Both deterrence and shot-volume selection are plausible. Falsify with pregame-custodied lineup status and prior-only tracking data, a multi-season chronological model comparison, game/date dependence and a separate preregistered native-ask forward test with fees, depth and +1¢ stress. R479's team-box proxy failed; this richer claim was not tested. [Report](../codex_buckwild_2026-11-17/round_479/REPORT.md).


### Inbox — R480: concentrated workloads and weak bench scoring may interact
**Open, [OURS]:** a team with a concentrated minutes distribution and low bench scoring share may have different winner risk than an additive model predicts. Test the frozen interaction against an independently custodied baseline, verified pregame availability and same-side native asks on fresh NBA slates; require replicated OOS predictive and fee-adjusted economic gates before integration. R480 is exposed historical development, not causal or trading proof. [Evidence](../codex_buckwild_2026-11-17/round_480/REPORT.md).

- **R481 proposed claim (OPEN):** When the first home game after a verified long road trip coincides with a visiting opponent on a back-to-back, independently timed late lineup news may change the winner price differently from the same schedule spot without a late lineup change. Test both directions only after preregistration, using complete schedules, independently timestamped prequote lineup news and native price/depth, final settlement, fee and game/date-clustered uncertainty; the R481 historical venue proxy does not test this claim.


- [OURS] **OPEN (R482-bench-absence):** Deep-scoring rotations may change how persistent missing shot volume affects a team’s win chance in either direction; an interaction adds no value if an independently preregistered, time-custodied multi-slate native-market test fails its paired log-loss and after-fee ROI gates. R482 is an exposed developmental replay, not confirmation. [Test sketch](../codex_buckwild_2026-11-17/round_482/CLAIM_TEST.md).

- [OURS] **T-R483-ROTATION (OPEN):** A team's previously observed Q4 starter usage in lopsided versus close games can improve a future starter-workload forecast, but that improvement may coexist with severe season-level miscalibration and no player-price edge. Falsify with independently custodied forward player-contract forecasts that fail both-season improvement in log loss and Brier against a stronger pregame baseline, or fail the full fee-adjusted native-ask gate. R483 is exposed developmental evidence only; see [test specification](CLAIMS_TESTS.md) and [report](../codex_buckwild_2026-11-17/round_483/REPORT.md).

**C-MC6-CBB-RELATIVE-TRAVEL [OURS; OPEN].** A relative campus-to-venue distance feature may improve or worsen CBB winner forecasts; neutral courts require both distances. No result or edge has been established. [Fixed test](../model_continuous/round_6/PREREG.md).

**C-MC7-SHARED-ROUTES [OURS; OPEN].** Prior same-play route overlap may improve or worsen a same-team receiver pair's joint floor forecast. No predictive or market effect was measured. [Test sketch](../model_continuous/round_7/PREREG.md).

**C-MC10-REST-CONCENTRATION [OURS; OPEN].** Given the same total absent shot share and number of high-usage absentees, concentration of officially rest-managed absences may change remaining-teammate points probabilities in either direction. A failed independently custodied native-price comparison would falsify this proposed predictive advantage; no effect or edge was measured. [Test sketch](../model_continuous/round_10/PREREG.md).


**C-MC12-GOALIE-REBOUND-SHOTS [OURS; OPEN].** Prior goalie live-rebound allowance interacting with an opposing skater’s prior rebound-shot share may improve or worsen SOG forecasts beyond an additive baseline. No result or edge has been established. [Test sketch](../model_continuous/round_12/COACH_AS_BLAINE.md).

**MC13-TRANSITION [OURS]** A player’s prior defensive transition exposure interacted with the next opponent’s transition frequency may change points probabilities in either direction beyond additive factors and back-to-back status. Status: **OPEN**; no real-game test. [Protocol](../model_continuous/round_13/PREREG.md).


**MC14-ROLE-REST [OURS; OPEN].** Prior player target or carry concentration interacting with recent short-rest exposure may change later yards forecasts in either direction beyond additive role and rest. This is not measured fatigue. No real-game or market test has run. [Protocol sketch](../model_continuous/round_14/PREREG.md).


### Model continuous round 21 — QB overtime workload and recovery

**OPEN.** The signed interaction of a quarterback’s prior overtime dropback count and recovery time could alter the next-game passing-yards forecast beyond additive components and the existing team overtime flag. No model was fit or tested against a Kalshi price in this round; do not treat this as an edge. [Test plan](../model_continuous/round_21/PREREG.md).


**C-MC23-TOTAL-DISAGREEMENT [OURS; OPEN].** Disagreement between synchronized game and team goal-total markets may predict same-team points-NO residual clustering beyond either price; the sign is unknown and no predictive result or edge exists. See [coach note](../model_continuous/round_23/COACH_AS_BLAINE.md).

**MC24-DISPLACEMENT [OURS] A sport-specific probability switch can change the mix and calibration of another sport selected by a shared optimizer.**
Status: **OPEN** — exposed round 24 motivates the claim but does not establish an independent effect. A later fixed paired replay should compare sport mix and same-side scores by day on untouched pools. No production rule. See `research/model_continuous/round_24/COACH_AS_BLAINE.md`.

**MC25-MARGINAL-DISAGREEMENT [OURS; OPEN].** Same-player opposite-direction dependence may vary with signed model-versus-market marginal disagreement beyond the individual marginals and stat pair. This is an untested claim, not an edge. Round 25 found the fixed 0.93 adjustment worsened both joint scores in exposed data, where individual model scores were also worse than the ask. [Coach note](../model_continuous/round_25/COACH_AS_BLAINE.md).

**MC26-METHOD-LINEAGE [OURS; OPEN].** A grade export without the original probability-method label cannot by itself support calibration claims separated by raw, blended or ask-fallback methods. The round 26 export drops that label; a current-rule replay cannot recover historical provenance. [Test](CLAIMS_TESTS.md#mc26-method-lineage--open-method-provenance).


**MC27-COMPONENT-LOGIC [OURS; OPEN].** Same-game component and aggregate-stat thresholds can logically rule out some joint outcomes if the exact settlement definitions align. Whether a constraint-aware forecast improves measured joint scores remains untested. [Coach note](../model_continuous/round_27/COACH_AS_BLAINE.md).

**T-R519-SIGNED-MINUTES [OURS; OPEN].** A player's signed lead-versus-deficit substitution response, with coach continuity and confirmed availability, may change scoring-floor forecasts beyond an aggregate final-margin minutes proxy in either direction. The R519 absolute-margin replay failed its fixed gate and does not test signed substitution; no economic edge is established. [Report](../codex_buckwild_2026-11-17/round_519/REPORT.md); test sketch in [CLAIMS_TESTS.md](CLAIMS_TESTS.md).

**T-R524-SHOOTING-FOUL-MIX [OURS; OPEN].** Opponent shooting-foul frequency interacting with an offense's free-throw reliance may change efficiency in either direction beyond the two main effects. The R524 all-personal-foul proxy failed and does not test that finer distinction. Before testing, freeze a two-sided, time-ordered multiseason protocol, compare separately against main effects and native executable asks, and reserve a genuinely independent forward cohort; no edge is established. [Report](../codex_buckwild_2026-11-17/round_524/REPORT.md).

### Inbox — R525 shooting residual [OURS], OPEN

A team's recent three-point make residual may either add independent winner information or merely amplify noise already embedded in margin. Falsifier: on a separately preregistered, independently frozen prequote cohort, the direction-agnostic incremental market-anchored log-loss gain fails its date-clustered confidence and multiplicity gates, or native ask plus fees fails the economic lower-bound gate. R525's exposed fixed-reference test worsened prediction; it does not resolve the market-anchored forward claim. See [R525](../codex_buckwild_2026-11-17/round_525/REPORT.md). Status: OPEN / no model integration.

### R526 original open claim — missing foul-drawing output and win pricing

OPEN, not model-integrated: a team's missing prior foul-drawing output, beyond missing shot attempts and prior margin, could improve or worsen NBA winner probabilities, depending on redistribution and opponent adjustment. An exposed historical replay improved a simple baseline; last-game absence is not a confirmed injury and its copied prices were unverified. Test a separately preregistered, independently custodied prospective prequote forecast against verified target-day availability, native exact-side asks/depth and settled outcomes, both signs with game/day dependence and multiplicity correction. [R526](../codex_buckwild_2026-11-17/round_526/REPORT.md).

### Inbox — R546 travel × live playmaking availability [OURS], OPEN

A team's travel-compression effect may differ when its primary playmakers are confirmed available versus absent, even after accounting for travel and lineup main effects; either direction is possible. R546's aggregate historical assists-per-basket proxy failed and does not test confirmed playmaker availability. Before examining outcomes, freeze the identification and both directions on multiple past seasons, then test an independently custodied forward cohort against timestamped native asks, depth and rule-consistent settlements with date clustering and multiplicity correction. No edge or model integration is established. [R546](../codex_buckwild_2026-11-17/round_546/REPORT.md).

### Inbox — R565 rebound-opportunity replacement [OURS], OPEN

Conditional on the same absent scorer's shot volume, the replacement lineup's rebound positioning could shift teammate rebound-floor probability in either direction. Falsifier: a separately frozen, independently custodied forward test fails its paired predictive or fee-adjusted native-price gate. R565's prior-game scorer-vacancy proxy failed; it did not measure replacement lineup or positioning and establishes no edge. [Report](../codex_buckwild_2026-11-17/round_565/REPORT.md).

### Inbox — R572 rebound crash × transition shot location [OURS], OPEN

A team's committed offensive rebound crash may alter an opponent's transition three-point frequency or efficiency in either direction after controlling for possession and lineup composition. The R572 prior-box proxy is not transition tracking and failed its predictive test. Before outcomes are examined, freeze a two-sided multi-season protocol using timestamped lineup and transition play-by-play or tracking, then test incremental predictions against main effects and separately preregister an independently custodied native-ask, depth and settled-outcome cohort with clustered uncertainty and multiplicity correction. No edge or model integration is established. [Report](../codex_buckwild_2026-11-17/round_572/REPORT.md).

### Inbox — R573: asymmetric travel recovery may affect the *variance* of player floors
**Original hypothesis:** after consecutive eastward road travel, recovery uncertainty may widen player scoring distributions even when mean scoring stays fixed; the opposite is possible if coaches stabilize rotations. A paired low-floor/high-floor analysis can distinguish variance from a uniform mean shift. **Test:** preregister fixed matched rungs, exact prior-date schedules and independent player forecasts, then measure both tails on an untouched chronological cohort with game/date clustering and real native asks, fees and positive depth. Do not infer this claim from R573: its two mean-model interactions both failed and its copied-price sample had no coded exposure. Status OPEN. [Evidence](../codex_buckwild_2026-11-17/round_573/REPORT.md).

### Inbox — R581 travel/quote interaction [OURS, OPEN]

**Claim:** For a home team's first game after a long road trip, a late west-to-east return may change active-player floor probabilities, but the market may already incorporate or reverse the effect. **Falsification plan:** before future slates, freeze a participation-aware forecast and a calendar-defined travel feature using confirmed availability and independently timestamped pregame travel/arrival evidence, then compare with exact native two-sided asks and positive depth and final compatible settlements. Test both directions with a date-clustered, multiplicity-adjusted preregistration, fees and +1¢ stress. R581's retrospective fixed-offset proxy did not pass and is not validation of this distinct claim. No promotion. [R581](../codex_buckwild_2026-11-17/round_581/REPORT.md).

### Inbox — R583 early pull × pregame script uncertainty [OURS, OPEN]

A player's recent *period-level* substitution response to large leads may improve or worsen scoring-floor calibration only when a separately frozen pregame game-script distribution predicts elevated blowout risk. The R583 final-margin proxy does not measure this interaction. Falsifier: preregister both directions and compare a fitted interaction with a baseline containing both main effects, on independently frozen active-player forecasts and exact timestamped native asks/depth and compatible final settlement; require clustered uncertainty, project-wide multiplicity, fees and a fresh forward cohort before promotion.

### Inbox — R603 quote depth and injury-news latency [OURS, OPEN]
Hypothesis, both directions: a reduction in displayed depth before an independently timestamped injury announcement predicts faster subsequent teammate-prop repricing, or anticipatory liquidity withdrawal instead leaves slower/staler asks. Test prospectively across fixed news events with pre-news and post-news native exact-side bid/ask/depth receipts, timestamped publication, matched controls and final settlement; preregister event selection, lag window, missing-depth exclusions, date clustering, multiplicity and fees before observing the cohort. A quote snapshot alone is not a fill. OPEN; no claim of profitability.

### Inbox — R605 wide-book model direction by depth [OURS, OPEN]
Hypothesis, both directions: among paired wide NBA player-prop books, substantial displayed depth on the model-favored side predicts improved net performance, or instead marks informed adverse selection. Prospectively freeze model probabilities before quotes and enroll all qualifying pairs with synchronized native asks and depth, fixed news and start-time windows, final contract-compatible settlement, both directions, +1¢ stress, game/date clustering and search-adjusted inference; predefine thresholds and maturity before outcomes. A saved snapshot alone proves neither fill nor edge. OPEN.


### Inbox — R615 missing offensive rebounder and transition defense [OURS, OPEN]

After an offensive-rebound specialist is confirmed absent, a less aggressive replacement may concede fewer transition points even while reducing second chances; the opponent's team total could move in either direction. Falsify with a separately preregistered forward cohort using timestamped target-game availability, earlier lineup and transition play-by-play, prequote custodied forecasts, exact native asks and depth, compatible final settlements, fees, date/game dependence and multiplicity correction. R615's lagged absence proxy failed and is not a test of this distinct claim. No edge or model integration is established. [Report](../codex_buckwild_2026-11-17/round_615/REPORT.md).


### Inbox — width and favorite/longshot asymmetry (round 616)
**OPEN / unverified:** Conditional on a predeclared relative-depth band, the favorite-versus-longshot cost-adjusted paired return may differ between wide and narrow native NBA player-prop books in either direction. **Test:** freeze one eligible ticker per game and depth bands before outcomes; capture simultaneous exact-side sized asks and rules, then score the full matured forward cohort against fees and +1¢ stress using date/game dependence and multiplicity control. Round 616's six copied-price wide observations are insufficient and do not validate execution or this claim.


### Round 617 candidate claim — OPEN [OURS]

On long road trips, the interaction between prior venue distance and a back-to-back may alter scoring-floor probabilities in either direction beyond the separate effects. Falsifier: a preregistered future cohort with prequote forecasts and sized native asks shows no reliable incremental predictive gain, or after-fee ROI fails the fixed gate; cluster by date/game, report both directions and correct for the full test family. Round 617's reused-season replay failed its gate and does not establish the claim; see `round_617/REPORT.md`.


### Round 619 inbox: foul-pressure interaction needs a market test

Candidate claim, not confirmed: an offense's free-throw tendency interacts with its opponent's personal-foul rate in a way that improves NBA total-tail pricing. Falsifier: freeze the interaction and its main-effect baseline before exact native Kalshi total asks, then evaluate both sides with size, final settlement, fees, date dependence and multiplicity. R619's exposed 2024–26 replay failed the predictive gate, so this specific proxy is NOT_GO and is not a live model rule. [Report](../codex_buckwild_2026-11-17/round_619/REPORT.md).


### Inbox — R621: confirmed playmaker scratch × rebounding opportunity [OPEN]

**Claim:** a confirmed pregame absence of a high-assist teammate may change remaining players' rebound distributions, in either direction, after conditioning on minutes, team rebound opportunities and the current market. The R621 lagged box-absence proxy failed and is not a test of a confirmed target-day scratch. **Test:** preregister both signs, freeze participant-specific forecasts before a timestamped news update and native ask with positive displayed side size, grade all eligible DNP/void and settled outcomes, evaluate paired market log loss and fee-adjusted ROI with game/date dependence and multiplicity controls on a fresh cohort. [R621](../codex_buckwild_2026-11-17/round_621/REPORT.md). No integration until the independent promotion gate passes.


### Inbox — R634 news-conditioned one-sided depth shock [OURS, OPEN]

A published injury announcement followed by a bid-depth withdrawal with an unchanged ask may predict subsequent settlement or repricing differently from an otherwise matched no-news depth shock; strategic cancellation can reverse or erase the effect. Test both signs in a prospectively frozen cohort with independently authenticated news time, contemporaneous native bid/ask depth, later settlement, fees and date/game dependence; require the standing independent OOS economic gate. R634 tested price compression without news or both-sided depth and did not establish this claim. See [R634](../codex_buckwild_2026-11-17/round_634/REPORT.md).


### Inbox — R641 confirmed defender scratch × rebound opportunities [OURS, OPEN]

A confirmed absence of the opposing rim protector could increase or decrease a player's rebounds depending on how the substitute changes shot mix and blocked-shot opportunities. Test both directions on a fresh, preregistered cohort with authenticated injury times, prior shot-profile data, forecasts custodied before native sized asks, applicable void rules, final settlement, fees, game/date clustering and multiplicity correction. R641's lagged box-absence proxy failed its developmental gate and is not evidence about this confirmed-absence claim. [Report](../codex_buckwild_2026-11-17/round_641/REPORT.md).


### Inbox — R642 [OURS] stationary-midpoint book contraction may conceal asymmetric execution costs
**OPEN (proposed T-R642):** When the YES book contracts around an unchanged midpoint, apparent NO-side value may disappear once a side-specific size and adverse fill are measured. Falsifier: in a newly frozen, independently timed NBA-points forward cohort, a prespecified contraction rule has a positive, date-clustered lower confidence bound for NO ROI after actual side-specific depth, fee and 1¢ stress, with multiplicity correction and untouched confirmation. R642's exposed copied quotes cannot establish this claim: NO depth is missing. No model integration.



### Inbox — rapid venue displacement versus actual itinerary (R650)

[OURS, OPEN] On short NBA turnarounds, the market may price a team's prior and current venues efficiently while missing trips with an independently verified intervening return home or late-night flight. Test both directions only after timestamping actual itineraries before quotes; compare native ask-plus-fee outcomes and log loss with an otherwise identical venue-only model on a newly frozen prospective cohort. R650's coarse venue proxy failed and provides no evidence for a profitable edge. [R650](../codex_buckwild_2026-11-17/round_650/REPORT.md).


### Inbox — R651 hypothesis for a future independent test

[OURS, OPEN] A defense's pregame foul propensity may moderate how offensive turnover vulnerability changes the value of an NBA winner side, in either direction. R651's FTA-allowed proxy failed on exposed history and is not proof of the mechanism. Test only a newly preregistered, independent cohort with defensively attributed fouls, verified pregame lineups, independently frozen forecasts, exact native sized asks and finality; require the standing fee-adjusted OOS gate before integration. [R651](../codex_buckwild_2026-11-17/round_651/REPORT.md).


### Round 709 — OPEN claim: mismatch becomes useful only at the correct rung

[OURS / untested] An NHL team's tendency to miss shot attempts may change the shape of its team-goal distribution when paired with an opponent historically forcing misses; the effect could reverse because missed attempts are partly shot selection and score-state proxies. The round-709 exposed-season 4+ and 5+ tests failed; that result does not establish causality or a value edge. Before retest, freeze feature construction and prediction timestamps on a new independent slate; require exact native rung, ask, positive displayed size, rules and final settlement, both signs, game/date-clustered uncertainty and multiplicity correction. Status OPEN / NOT WIRED; no pricing or betting recommendation. [Report](../codex_buckwild_2026-11-17/round_709/REPORT.md).


### Round 711 — OPEN claim: reserve turnover interaction

A team's historical reserve turnover burden together with opponent steal rate may improve pregame win forecasts in either direction. R711's reused-season predictive lead is not independent and does not establish executable value. Test on a separately preregistered future cohort with roster-aware prequote custody, native sized asks, compatible settlement, fees, date clustering and wider-search correction; retain OPEN until replicated. [Report](../codex_buckwild_2026-11-17/round_711/REPORT.md).


### Round 733 — OPEN claim: missed-shot location × rebounder role [OURS]

A defender's location-specific rebounding role may interact with an opponent's projected rim-versus-perimeter miss mix in either direction, even when overall missed-shot volume and prior rebound share are already known. R733's aggregate opportunity proxy failed and provides no evidence for this more specific mechanism. Test only on a new preregistered independent cohort using pregame source timestamps, participant/lineup information, exact native sized asks and compatible final settlement, fees, game/date dependence and wider-search correction. OPEN; not wired. [Report](../codex_buckwild_2026-11-17/round_733/REPORT.md).

### Round 734 — OPEN claim: continuity may change the market value of bench scoring [OURS]

Status: OPEN. The R734 historical home-winner interaction failed its preregistered development gate; this does not test whether lineup-confirmed bench continuity changes NBA player or game-line prices. Falsifier: in a separately preregistered future cohort with prequote forecasts and exact-sided sized asks, neither direction improves cost-adjusted predictive and economic performance under the frozen multiplicity and replication gates. [Report](../codex_buckwild_2026-11-17/round_734/REPORT.md).

### Round 736 — OPEN claim: dependence at a compatible team-total ceiling

A settlement-consistent basket of player scoring floors may convey more game-total information than independent leg models when all participating players' floors nearly exhaust the team-total ceiling. This is a research claim, not established pricing inefficiency; voids, overtime, rounding and player participation can break the apparent implication. See the separate proposed test in CLAIMS_TESTS.md.

### Round 743 — OPEN claim: free-throw stoppages × scoring style [OURS]

A team's free-throw stoppages may alter the relationship between an opponent's perimeter shot selection and late-game total tails in either direction, but R743's aggregate FTA-allowed × 3PA-share proxy failed and is not evidence of this mechanism. Falsifier: a separately frozen future cohort with time-resolved possession and substitution data fails its paired predictive or fee-adjusted native-ask replication gates. Status OPEN / not wired. [Report](../codex_buckwild_2026-11-17/round_743/REPORT.md).


### Round 761 — OPEN claim: confirmed reserve shooting vs perimeter contests [OURS]

Actual on-court reserve perimeter attempts against an opponent's location-specific contest profile may change game-line or player-three distributions in either direction. R761's full-game minute-rank × aggregate blocks proxy worsened exposed winner forecasts and is not a test of that specific mechanism. Preregister a fresh cohort with confirmed lineups and timestamped contest data, freeze forecasts before exact native positive-sized asks, grade compatible final settlement including participation, and require fees, dependence, multiplicity and independent OOS economic gates. OPEN; not wired. [Report](../codex_buckwild_2026-11-17/round_761/REPORT.md).


### Inbox — R762: goalie exposure is not enough by itself

**OPEN, [OURS], unconfirmed.** Conditional on a confirmed starter and a timed native ask, test whether shot-volume × goalie-specific pregame save efficiency improves starter-saves probabilities after accounting for both main effects and early-pull risk. Opposite direction is possible from shot quality or tactical adaptation. Require separately frozen prospective observations, final settlement, fees, clustered intervals and multiplicity control. R762's team-history proxy failed both exposed-season gates and does not validate this claim. [Report](../codex_buckwild_2026-11-17/round_762/REPORT.md).


### Round 763 [OURS] — OPEN: rotation concentration and recovery
Prior-game rotation concentration might alter the effect of rapid venue travel on winner probabilities; it could also have no effect or reverse. Falsifier for this fixed proxy: preregistered seasonal replication and a positive date-cluster interval on future data; round 763's exposed 2024–26 developmental proxy failed its gate (pooled gain −.000673 [−.001787,+.000405]) and has no independently priced forward result. See [report](../codex_buckwild_2026-11-17/round_763/REPORT.md).

### Inbox — R771 [OURS]: rotation shock and distributed creation

**OPEN, unconfirmed.** When a confirmed creator is absent, teams' pre-absence assisted-basket share might alter team scoring or winner probabilities in either direction. R771's previous-game missing-shot × historical assist-share proxy produced a tiny gain on exposed history; it does not establish current-day absence, causality or a price edge. Falsify in a separately preregistered, lineup-confirmed forward cohort with forecasts fixed before exact native sized asks and compatible final settlement; require clustered uncertainty, fees, multiplicity and the independent economic promotion gate. [Report](../codex_buckwild_2026-11-17/round_771/REPORT.md).

### Inbox — R787 [OURS]: ball security against measured pressure

**OPEN, unconfirmed.** A team's turnover susceptibility may interact with a specific opponent's measured pressure to change winner probabilities in either direction. R787's historical aggregate turnover/steal proxy produced a tiny gain on repeatedly searched data, without authenticated market evidence; it does not measure defensive assignments. Falsify on a separately preregistered forward cohort with timestamped matchup data and forecasts before sized native asks, authenticated settlement, fee-adjusted economics, date/game dependence and wider-search correction. No model integration. [Report](../codex_buckwild_2026-11-17/round_787/REPORT.md).

### Round 174 — cumulative probability calibration and logical caps (OPEN)
A calibration function that preserves threshold-end behavior may preserve cross-threshold gaps more faithfully than uniform shrink to 50%; this is untested. Round 174 found only an exposed one-date mechanical diagnostic, no joint asks and no basis to promote. Test: `research/playbook/CLAIMS_TESTS.md`, round 174.

### Model continuous round 176 — OPEN claim: conditional contribution within a component interval

For component≥k and PRA<m, estimating the other PRA components conditional on k≤component<m may predict the joint event better or worse than an interval cap. Round 176 found a better interval score but a worse capped-joint score on exposed one-date data; no combo asks. Falsify a fixed conditional model on independently frozen later games with compatible settlement, synchronized forecasts, native joint asks, fees and clustered uncertainty. [Report](../model_continuous/round_176/REPORT.md).

### Model continuous round 177 — remaining PRA allowance (OPEN)

The exact component value may change the chance that the other PRA components fit under the remaining threshold allowance. The pooled conditional rule improved on the raw cap in an exposed one-date replay but trailed a previous uniform-shrink joint; there were no combo asks. Test the allowance model against the pooled rule only on a separately frozen later cohort with compatible settlement, synchronous sized joint asks, fees and clustered uncertainty. No edge or promotion. [Report](../model_continuous/round_177/REPORT.md).

### OPEN — Intermediate-rung mass for same-player joints (round 178)
An interior component threshold may improve the within-interval mass estimate used in a PRA joint forecast. This is untested: freeze an interpolation rule and fit dependence only on earlier games, then compare against uniform allocation and native sized joint asks with costs on an independent later cohort. Round 178's exposed allowance diagnostic does not establish this claim or a tradable edge.


### OPEN — Crowd expectation instability × visitor prior exposure (round 184)
At a given host crowd mean, variability in recent attendance may alter the relationship between visitor prior exposure and the home spread. Direction and value are unknown. Test a fixed prior-only dispersion interaction against an additive control on an independently sealed multi-date cohort with time-custodied inputs, native asks and fees; see `research/model_continuous/round_184/COACH_AS_BLAINE.md`.

### OPEN — Conference familiarity × home-crowd variability (model continuous round 186)
Conference membership may change the association of earlier home-crowd variability with spread outcomes; direction unknown. This is an untested claim. Authenticate game-date membership and prior attendance, and test a frozen interaction versus its additive control on a fresh cohort with timed sized asks and fees. The exposed opponent-record proxy in round 186 does not establish this claim or a betting edge.

### OPEN — Prior direct-contest matchup network (round 189)
Repeated direct contests between returning opponents might predict matchup familiarity beyond team continuity and shared-court overlap; direction and market value are unknown. Round 189 tested only an independent-mixing proxy, which was worse than recorded asks on both proper scores on an exposed cohort. Test actual prior contests with authenticated stints and pregame availability on a newly frozen, priced cohort after fees, with date/game clustering. See `research/model_continuous/round_189/REPORT.md`.

- **OPEN — exposure-adjusted returning matchup contests:** Prior direct blocks per opposing-shot opportunity while the same players shared the court may carry information beyond team-level returning-player continuity; either sign is possible. Round 190 tested only sparse unnormalized blocks and does not establish this claim. A later test needs authenticated stints, prequote availability, a frozen forecast and native sized asks. `research/model_continuous/round_190/REPORT.md`.

### OPEN — Prior post-block shooter adaptation (model continuous round 191)

A returning shooter’s shot-location shift after a prior head-to-head block might contain matchup information in either direction beyond prior shot mix and the raw block count. Untested; round 191 only studied a sparse attempt-adjusted block proxy on exposed games and lost to the ask. Test ordered shot locations, matched stints, confirmed availability and a separately frozen priced cohort. See `research/model_continuous/round_191/COACH_AS_BLAINE.md`.

### OPEN — Scoring-run lineup response × opposing bench shooting (round 192)

Earlier substitutions after opposing scoring runs may interact with the opponent’s bench shooting profile for late-game total tails in either direction. This is untested and round 192 supplies no evidence for the factor. Use authenticated prior stints, independently timed availability and a separately frozen, priced cohort; compare a fixed interaction with an additive baseline. See `research/model_continuous/round_192/COACH_AS_BLAINE.md`.

### Round 195 — [OURS] Game-scenario concentration (OPEN)
Hypothesis: a scenario-concentration penalty may reduce or increase allocation tail losses relative to unpenalized Brier-gradient sizing. Falsifier: a pre-specified, independently frozen later comparison finds no improvement in loss-tail performance after costs, or worse performance. Test sketch and limitations: `research/model_continuous/round_195/COACH.md`; no future cohort is enrolled and no causal or market edge is established.

### Model continuous round 203 — kicker distance concentration and wind sensitivity (OPEN)

The prior kicker success × distance-concentration claim remains OPEN: round 203's selected, exposed player-prop team-kick proxy had a practically inert interaction and was worse than the recorded ask, but does not test kicker-specific team totals. An additional untested claim is that a kicker's prior accuracy in comparable wind may interact with current forecast wind when predicting team totals; either direction is possible. [Report](../model_continuous/round_203/REPORT.md).

### Round 219 — [OURS] Short-yardage context × defensive success (OPEN)

A coach's prior field-goal-range decision may interact with the opposing defense's prior short-yardage success after conditioning on score and yards to gain, in either direction. Falsifier: a fixed interaction fails to improve both forecast scores over additive controls on a sufficiently powered, independently frozen later kicker/team-total cohort. Authenticate coach tenure and prequote decision inputs, compare exact-side sized native asks after fees, and cluster by game/date. This remains untested; the exposed player-prop diagnostic in `research/model_continuous/round_219/REPORT.md` does not establish the claim.

### Round 275 — Timeout response × accumulated travel burden (OPEN, untested)

A coach's prior timeout response to opponent scoring runs may interact with pregame accumulated team travel burden to predict late-game pace and total tails beyond additive effects; either direction is possible. Authenticate earlier timeout sequences, stints, travel and prequote availability; fit fixed interaction and main effects on earlier games and score a separately frozen cohort against additive controls and timed sized native asks after fees, clustering by game and date. No cohort is enrolled and round 275 provides no evidence for this claim. `research/model_continuous/round_275/COACH_AS_BLAINE.md`.

### Round 277 — Foul-to-give use × after-timeout inbound design (OPEN, untested)

A coach's earlier foul-to-give use before a final possession may interact with the opponent's earlier after-timeout inbound scoring design in predicting final-possession points and tight-game total tails; either direction is possible. Authenticate earlier foul context, game clock, possession, coaching tenure and play identity, fit fixed interaction and main effects on earlier games, and score a separately frozen cohort against additive controls and timed sized exact-side asks after fees with game/date clustering. No cohort is enrolled; round 277 supplies no evidence. `research/model_continuous/round_277/COACH_AS_BLAINE.md`.

- OPEN — A pregame midpoint move may convey different information when the moving-side best quote disappears and returns at the same price after a scheduled injury announcement, beyond the individual effects. Round 314 did not observe those events; see `research/model_continuous/round_314/COACH_AS_BLAINE.md` and `CLAIMS_TESTS.md`.

- OPEN — A team's prior post-substitution quick-shot allowance may interact with the opponent's prior attacking response to substitutions; either direction is possible, and dead-ball selection is a confounder. Round 317 did not test this claim. See `research/model_continuous/round_317/COACH_AS_BLAINE.md` and `CLAIMS_TESTS.md`.

### OPEN — substitution after an offensive rebound × opponent second-chance shot locations (round 319)
A defense’s earlier substitution response immediately after offensive rebounds may interact with its opponent’s previous second-chance shot-location mix in scoring tails, in either direction. Authenticate event sequence, lineups, possession continuation, coaching continuity and prequote availability; estimate both main effects and interaction on earlier games, then test a separately frozen later cohort against timed sized exact-side Kalshi asks after fees with game/date clustering and multiple-testing control. Round 319 provides no evidence for this claim. See `research/model_continuous/round_319/COACH_AS_BLAINE.md`.

### OPEN — Defensive-rebound outlet delay × opponent backcourt pressure (round 320)
Historical defensive-rebound outlet delay may interact with opposing backcourt pressure in predicting turnovers and scoring tails; either direction is possible. Authenticate possession and pressure, game state, lineups, coaching and prequote custody, fit main effects and interaction on earlier games, and test a separately frozen later cohort against timed sized exact-side asks after fees with game/date clustering and multiplicity correction. Round 320 does not test this claim. See `research/model_continuous/round_320/COACH_AS_BLAINE.md`.

### OPEN — Coach's challenge lineup response × opponent post-review scoring (round 330)
Prior lineup changes during successful versus unsuccessful challenges may interact with the opponent's prior immediate scoring response after a review. Direction is unknown and review context may confound it. Falsifier: a frozen interaction does not improve both forecast scores over additive controls on an adequately powered, independently frozen future cohort. Round 330 does not test this claim; see `research/model_continuous/round_330/COACH_AS_BLAINE.md` and `CLAIMS_TESTS.md`.

### Round 331 — Review interruption length × free-throw routine (OPEN, untested)
A player's earlier free-throw performance following unusually long video-review stoppages may interact with their prior performance after ordinary dead-ball stoppages, affecting player scoring tails; either sign is possible, and selection into reviewed fouls can confound the association. Authenticate wall-clock review duration, shooter identity, review and foul context, lineup and prequote custody. Fit main effects and interaction on earlier games, then score a separately frozen later cohort against timed, sized exact-side asks after fees with game/date clustering and multiplicity correction. Round 331 provides no evidence for this claim. `research/model_continuous/round_331/COACH_AS_BLAINE.md`.

## 2026-12-02 — Defensive timeout before free throws × shooter routine (OPEN)

A defense’s historical use of timeouts immediately before opponent free throws may interact with shooter-specific response and scoring tails; selection may explain any association. No evidence yet. Authenticate timeout ownership, timing, shooter and foul context, coaching continuity and prequote custody; fit main effects and interaction on earlier games and test a separate future cohort against timed, sized exact-side asks after fees with game/date clustering and multiplicity control. `research/model_continuous/round_332/COACH_AS_BLAINE.md`.

### OPEN — Free-throw substitution × missed-final-attempt rebound (round 333)
Prior substitutions before an opponent’s final free throw may interact with that shooter’s prior missed-final-attempt rate when forecasting rebound or scoring tails. Authenticate ordered events, possession, lineup, coaching continuity and prequote custody; compare earlier-fit main effects and interaction against a separately frozen future cohort with timed sized exact-side asks after fees and game/date clustering. Round 333 supplies no evidence; see `research/model_continuous/round_333/COACH_AS_BLAINE.md`.


### OPEN — Between-attempt substitution and offensive rebounding (round 334)
A defense's historical substitution response after a first missed free throw could interact with the opponent's offensive-rebound success after missed final attempts. Either sign is possible; game-state selection and prior prices may explain an association. Authenticate sequences and lineups, fit earlier games, and evaluate a separately frozen future sample against timed sized exact-side Kalshi asks after costs with game/date clustering and multiplicity control. Round 334 did not test this claim. See `research/model_continuous/round_334/COACH_AS_BLAINE.md`.

### Round 336 — Inbound-screen switching × screener targeting (OPEN, untested)
A defense’s earlier tendency to switch after an inbound screen may interact with its opponent’s earlier rate of targeting the screener in forecasting scoring tails. Authenticate assignments, lineups, inbound location, screen and subsequent action, coach continuity and prequote custody; fit main effects and interaction on earlier games and evaluate a separately frozen later cohort against timed sized exact-side asks after fees, with game/date clustering and multiplicity control. Either sign is possible; game-state and personnel selection can confound the association. Round 336 provides no evidence for this idea. `research/model_continuous/round_336/COACH_AS_BLAINE.md`.

Round 337 OPEN — Same-price depth recovery after depletion may interact with midpoint movement; untested, requires sequenced book/trade data and a separate future cohort. Two-snapshot depletion diagnostic supplies no evidence of recovery. See `research/model_continuous/round_337/COACH_AS_BLAINE.md`.

### OPEN — Adjacent-rung depth disagreement × threshold spacing (round 339)
After a common price move, opposing best-level imbalance across adjacent thresholds may interact with threshold spacing in forecasting relative threshold probabilities; either sign is possible. Authenticate simultaneous sequenced books, game and contract rules and prequote issuance; fit earlier main effects and interaction and test a separately frozen future cohort against timed, sized exact-side asks after fees with game/date clustering and multiplicity control. No cohort enrolled; round 339 did not test this hypothesis. See `research/model_continuous/round_339/COACH_AS_BLAINE.md`.


### Round 340 — Defensive-three-seconds lineup response × technical shooter selection (OPEN, untested)

A team’s prior lineup response to defensive-three-seconds whistles may interact with its opponent’s prior technical free-throw shooter selection when forecasting player scoring tails. Either sign is possible; selection by game state and personnel can confound it. Authenticate whistle, lineup, shooter, roster and coaching continuity and prequote custody; fit both main effects and interaction on earlier games and evaluate a separately frozen future cohort against timed, sized exact-side Kalshi asks after fees, with game/date clustering and multiplicity correction. Round 340 provides no evidence; `research/model_continuous/round_340/COACH_AS_BLAINE.md`.

### Round 366 — Skater changes after disallowed goals × opponent response (OPEN, untested)

After an NHL goal is disallowed, a team's historical skater changes before the ensuing faceoff may interact with the opponent's prior response to that stoppage, in either direction. Faceoff location, review reason, game state, fatigue and selection can confound it, and markets may already price it. Authenticate review outcomes, player changes, faceoff location, possessions and prequote histories; fit main effects and interaction only on earlier games and evaluate a separately frozen later cohort against timed, sized exact-side Kalshi asks after fees with game/date clustering and multiplicity control. No cohort was enrolled and round 366 did not test the hypothesis; `research/model_continuous/round_366/COACH_AS_BLAINE.md`.

### Round 370 — Goalie lost-stick defense × opponent attack (OPEN, untested)

An NHL team's prior defensive response when its goalie loses a stick may interact with the opponent's prior sustained zone pressure after that event, affecting scoring tails in either direction. Goalie skill, delayed penalties, skater fatigue and selection into pressure can confound it. Authenticate lost-stick interval, possession, lineups, recovery or stoppage, shooter opportunities and prequote history; fit earlier main effects and interaction, then score a separately frozen later multi-date cohort against timed, sized exact-side Kalshi asks after fees with game/date clustering and multiplicity control. No cohort or observation was enrolled; `research/model_continuous/round_370/COACH_AS_BLAINE.md`.


### Round 417 — Overtime load × opponent early scoring (OPEN; historical look invalid for inference)
A team's recent overtime exposure may interact with its opponent's prior early-game scoring environment when forecasting college first-half totals, in either direction. Overtime selection, team strength and the market may explain the association. Round 417's 45 reused sides overlap an already repeatedly examined market family and are not evidence. For any later independent test, authenticate period counts and availability, fix main effects and the interaction before games, and compare timed exact-side Kalshi asks after fees with game/date uncertainty and multiplicity control. Do not reuse the Exp 54 archive. See `research/model_continuous/round_417/REPORT.md`.
