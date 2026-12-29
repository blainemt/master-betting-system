# Edge Research Cycle — 2026-12-28 0615 PT

**Lane:** Freebuff research routine (paused-routine offload)  
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB; full game and 1Q/1H/1P period markets  
**Data cutoff:** all cited evaluation evidence is dated **on or before 2026-12-26**; Dec 27–28 results are not used as evaluation data  
**Mode:** research and analysis only. No bets, no RFQs, no live-model edits, no recorder or process changes, no SQLite opened, no credentials read, no git commit or push.  
**Rules in play:** protected props stay on for Kalshi parlays; Dabble slips remain exactly 16 legs; stakes are in dollars; nothing goes live without Blaine's explicit yes.

**Companion ledger:** `research/freebuff_runs/00_LLMR_edge_research_20261228_0615_variant_ledger.csv` — 37 variant rows including mirrors.

---

## 1. Bottom line

**No new candidate earns a promotion or an `EDGE=True` label from this cycle.**

- The existing evidence base still has **0 theories that passed OOS** (Edge Scout leaderboard, Dec 9 snapshot: 50 rows — 0 Passed OOS, 7 Promising-needs OOS, 15 In test, 9 Idea, 15 Failed, 4 Retired; Dec 26 refresh found no pass).
- The live forward tracker (Dec 27 report, 33,880 legs / 980 games, Dec 3–27) remains negative after fee: **ROI -2.70% [-3.35%, -2.03%]** all legs and **-3.02% [-5.32%, -0.71%]** on model-edge legs. The model Brier is worse than the ask by **+0.003725 [+0.002465, +0.005094]**.
- The all-time audit found **0 PAPER_TEST_READY** candidates, with the closest 10 near-misses all failing at least one of: real-ask replication, RFQ haircut, multiplicity, prior-season confirmation, or post-hoc selection.
- This cycle **nominates 5 research-only screens / frozen forward-shadow specs** (no bets) and **kills 8 apparent winners as false positives or RFQ-negative ticket structures**.

### Verdict summary

| Verdict | Candidates |
|---|---|
| **NOMINATE: frozen forward shadow only** | ER-01 NBA 1H TEAMTOTAL YES 85–90c; ER-02 NBA 1Q TOTAL NO 80–85c; ER-11 E8 public over/star bias; ER-12 E9 recency overreaction; ER-15 T18 sharp-weighted consensus holdout |
| **WATCH (not ready, no new claim)** | ER-03 NBA KXNBAREB YES 3.5–4.5; ER-08 NHL KXNHLPTS NO 1.5; ER-09 NBA KXNBA3PT YES 0.5; ER-13 E11 national TV; ER-16 copula joint pricing; ER-17 domain/time-to-resolution calibration; ER-18 E20 stacked signals; ER-23 NBA period high-price arm |
| **KILL** | ER-04 period corr stack; ER-05 period total basis; ER-06 NBA 2H total overlay; ER-07 NCAAB extreme alt 100% slice; ER-10 NBA AST small-n slice; ER-20 pooled NBA 1Q total NO; ER-21 NHL 1P YES; ER-22 NBA 1H TEAMTOTAL YES 90–95c |
| **DATA GATE (no test possible)** | ER-14 NFL first-game-back (needs snap data); ER-19 period vs sharp fair (no multi-season history); ER-24 MLB period; ER-25 NCAAF period |

**One-line mechanism read:** the only price-level patterns with positive point estimates are narrow **85–90c real-ask floor slices in Kalshi period and NBA rebound props**, and they fail multiplicity, prior-season confirmation, or RFQ takeover. The period correlation effect is real (~1.06x joint lift) but already priced, and the RFQ haircut consumes the rest. No safe floor, protected prop, winning-side alternate, or extreme tail total currently has a certified per-leg edge above the executable ask after fee.

---

## 2. Evidence state used for this cycle

### 2.1 Leaderboard baseline

From `research/edge_scout/LEADERBOARD.md` (Dec 9 snapshot, with later refresh notes):

- **Standard:** executable Kalshi ask + exact taker fee `ceil(0.07 * p * (1-p) * 100) / 100` (or Dabble 0.5345 per-leg break-even); fresh games after freeze; game-clustered CIs; one look unless preregistered; multiple-comparison count stated.
- **E1 Failed** (wide-book NBA legs): final OOS Dec 23, n=442 / 58 games, hit 0.7036 vs ask 0.7851, ROI **-11.67%** [-18.04%, -4.83%].
- **E2 Failed** (combo maker cut): OOS n=110 fills / 39 waves, median all-in maker cut **1.6539x** [1.4292, 1.9716]; median fill/fair 0.605; realized Dec 9–22 settled 1 win in 102, **-$152.73 on $159.39 (-95.8% ROI)**.
- **E3 Failed** (late-news lag): 60s shadow retest OOS, n=47 events, **-4.91c/contract** [-5.24c, -4.47c], 0/47 net positive.
- **E4 In test** (model+market blend): pooled n=135 / 45 games, hit-ask **-0.0743** [-0.1496, -0.0093], ROI -9.3%; true-blend n=42 CI includes 0.
- **E6 Failed** (NO props ask >=75c): OOS ROI **-2.49%** [-4.41, -0.62]; forward 0.95+ band hit-ask -2.8pp.
- **E10 Failed** (favorite-longshot): every Kalshi price bucket negative after fee; forward 0.95+ **-3.1%** ROI, hit-ask -0.028 [-0.053, -0.007].
- **T19 Failed** (pooled model-vs-price): 7,134 live-only legs / 257 games, hit 83.39% vs ask 84.48%, ROI **-2.26%**.
- **Promising-needs OOS:** E7 (bear strength, in test), T10 (flip coin-flip YES to NO NBA PRA; no cell >=14 forward days), T18 (book-split/sharp consensus), T20/T21/T22 (NBA under on high lines; Dabble feed HTTP 403 since Dec 18), T28 (form feature, model-only).
- **T9 (NBA 1Q total NO .65–.85):** in-sample +7.43pp, forward **-8.57pp on 2 days**, Bonferroni p 1.0 at m=3,198; Exp 203 .70–.85 forward **-1.69pp**.

### 2.2 Recent findings that change the prior

- **Dec 27 nightly deep (real asks, Dec 3–27 tracker):** ALL `n=33,880 / 980 games`, Brier model 0.132278 vs ask 0.128553, ROI **-2.70%**; by sport NBA **-2.83%**, NCAAB **-2.64%**, NHL **-2.13%**. Edge legs (model p > ask + fee) still **-3.02%** [-5.32%, -0.71%]. Dec 27 single day: 29 tickets, 2 won, +$432.48; the slate result came from two winners and does not test calibration.
- **PAPER_TEST_READY / ALL_TIME_IDEAS_INVENTORY (Dec 28 06:37 UTC):** 2,546 deduplicated idea records, **1,733 tested dead ends**, **813 untested/high-leverage**, **0 certified winners**. Top near-miss is NBA KXNBAREB YES line 3.5–4.5 ask 85–90c (n=96, hit 95.8%, ask .884, ROI +7.30%, date-clustered t=3.31, BH q=.0378, train +5.7% / test +8.3%) — but it is a post-hoc pick from 351 formal tests, adjacent lines are not positive, prior-season real-vig hit is only 87.45% vs ~89.2% break-even, and RFQ ticket haircut turns k=3–12 negative (**-1.7% to -8.2%**).
- **Period-market study (MA-01/02/03):** 49 ET dates, 79,340 real Kalshi period snapshots; 173 formal variants; **0 BH-certified winners**. Best cells are listed in §3.
- **Recent Dec 28 studies:** NBA minutes-variance budget — NO EDGE; NBA opponent-big-OUT REB tail shock — small positive ask shift but no certified edge (0.0071 → 0.0077 fee-adjusted; extreme-REB-NO block only); NBA team-points conservation lock — NO EDGE (best cluster t -1.08); NHL coach/goalie-pull — no certified edge; NFL locked-seed starter rest — mechanism real (starter snap share -35.9pp, played rate -31pp), tradable prop mispricing **NOT certified** (4 seed-locked prop legs in 2023–25; BH q=1.0; placebo p=0.36/0.34).
- **Alpha digest Dec 27–28:** all items are PENDING AUDIT, not evidence. Relevant stubs: Gaussian copula joint box-score distribution; domain-specific prediction-market calibration dynamics; ParlayMarket pairwise belief-state AMM; historical backtesting tool; graph encoding for NBA salary (not a betting signal).

---

## 3. Candidate assessments

Each candidate lists: mechanism, existing evidence / near-miss line, inverse mirror, false-positive risk, data needed, leak-free walk-forward design, and verdict.

### ER-01 — NBA 1H TEAMTOTAL YES, ask 85–90c (safe floor)

- **Mechanism:** high-probability 1H team-total YES legs may be systematically underpriced because the market anchors on full-game team totals and the pregame ask at the 85–90c band does not fully reflect late first-half scoring environment (pace, rest, weak defense).
- **Existing evidence:** `fbq_ee2_early_resolution_yes_no_floors_ceilings.md`: real Kalshi pregame asks, n=305, 179 games, 34 ET dates, mean ask 0.8706, hit **90.49%**, hit-price **+3.44pp**, exact-fee ROI **+2.81%**, 2c-slippage ROI +0.48%, date-clustered t=1.10, BH q=1.0 (63 formal period variants), train +6.82% / test +2.10%.
- **Near-miss line:** the 85–90c band barely clears after fee; the **90–95c** band (ER-22) has hit 94.4% vs ask 91.6%, ROI +1.97%, t=-0.27, q=.997, test +1.8% — not a second independent signal.
- **Inverse mirror:** 1H TEAMTOTAL NO at ~90–95c. If YES barely hits 90.5%, the complement hits 9.5%; the NO ask at ~0.93–0.95 already reflects that. No free mirror edge; test NO separately only if a paired-prereg looks for overpricing, expect negative after fee.
- **False-positive risk:** high. Selected from many period cells; t < 2; single 49-date season; no prior-season F3 replication; live RFQ or slippage erases most of +2.81% (slip2c +0.48%).
- **Data needed:** existing real-ask period panel; prior-season 1H team-total history (not currently on disk per coverage table); settlement results; exact fee.
- **Walk-forward test design:** split at 2026-12-01 (23 train / 26 test dates); freeze rule `NBA 1H TEAMTOTAL YES, ask 0.85–0.90, spread<=0.05`; score every settled leg at the last pre-tip ask with exact fee and 1c/2c slippage; date-clustered t and bootstrap CI; BH across the pre-registered period-floor family; require test-period ROI > 0, date-cluster CI lower > 0, and n>=300 / 15+ dates. Report paired over/under mirror.
- **Verdict:** **NOMINATE — frozen forward shadow only.** Not ready for paper promotion; maintain as one pre-registered period floor cell.

### ER-02 — NBA 1Q TOTAL NO, ask 80–85c (period floor)

- **Mechanism:** first-quarter totals are noisier than full-game totals and open at wider spreads; the NO side at 80–85c may benefit from public over-bias on early scoring and from favorite-longshot structure at the period level.
- **Existing evidence:** `fbq_ee2...`: n=250, 46 ET dates, mean ask 0.823, hit **86.4%**, hit-price **+4.10pp**, exact-fee ROI **+3.11%**, slip2c +1.08%, date-clustered t=1.85, BH q=.659, train +6.8% / test **-0.5%**.
- **Near-miss line:** hit-price is +4.1pp but the test period flips slightly negative; the pooled 80–95c cell (ER-20) n=867, ROI +0.90%, t=1.83, q=.659, test **-2.4%**. T9's earlier .65–.85 lead failed forward (-8.57pp on 2 days).
- **Inverse mirror:** NBA 1Q TOTAL YES at ~80–85c is the complement (~13.6% hit at implied ~17.7c); longshot fee makes it worse. No mirror promotion.
- **False-positive risk:** high. BH q=.659; train/test sign flip; 1 of 63 period looks; single-season window.
- **Data needed:** same period panel; prior-season 1Q totals.
- **Walk-forward design:** same as ER-01; one frozen look after 15 new ET dates or 300 settled NO legs; pre-register the 80–85c band only (not post-hoc rungs); report the paired YES side and the pooled 80–95c cell; kill if test ROI <= 0 or CI lower <= 0.
- **Verdict:** **NOMINATE — frozen forward shadow with explicit false-positive flag.** Low confidence; not a bet.

### ER-03 — NBA KXNBAREB YES line 3.5–4.5, ask 85–90c (near-miss leader)

- **Mechanism:** 4+ rebounds for rotation players is a high-probability floor; the market may shade the 85–90c alt-line ask too high relative to actual hit rate, especially around line 3.5–4.5.
- **Existing evidence:** `PAPER_TEST_READY.md` / FBQ-WIN85: real-ask F3 Dec-2026, n=96, 70 games, 17 dates, mean ask 0.884, hit **95.8%**, exact-fee ROI **+7.30%**, date-clustered t=3.31, BH q=.0378, train +5.7% / test +8.3% (test n=60).
- **Near-miss / contradiction:** prior-season real-vig outcome-only hit **87.45%** (n=1,960; 86.3% / 86.9% / 89.1% by season) vs ~89.2% fee break-even; adjacent lines 1.5/5.5/7.5 are not positive; it is a post-hoc slice from 351 formal tests with 22 BH hits (5 certified, all subsets of this slice); RFQ ticket haircut makes k=3–12 **-1.7% to -8.2%**.
- **Inverse mirror:** NO line 3.5–4.5 (0–3 rebounds) hit ~4.2% and is priced as a longshot; fee-dominated, no edge. Do not promote "fade the floor" from a barely-hit line.
- **False-positive risk:** **very high** as a standalone rule. The only defensible use is as a forward-shadow single-leg observation with a prereg line and no ticket stacking.
- **Data needed:** real-ask F3 rows, prior-season closing alt lines, RFQ quote history for k>=3 (already shows negative).
- **Walk-forward design:** freeze `KXNBAREB YES 3.5–4.5, ask 0.85–0.90, spread<=0.05` on Dec 27+ forward slates; one look at >=150 new settled legs / 15 dates; exact fee + 1c/2c slippage; date-clustered t; BH over the 4-line family (1.5/3.5/5.5/7.5) not just the winning slice; report single-leg and k=3/5/12 ticket ROI using empirical RFQ haircut; fail if CI lower <= 0 or any adjacent line is negative.
- **Verdict:** **WATCH — forward-shadow only; do not treat as PAPER_TEST_READY.** Flag as probable selection false positive until a fresh-season, line-family test replicates.

### ER-04 — Correlated period stack: NBA/NCAAB 1H total NO + 1Q total NO (MA-03)

- **Mechanism:** 1H total and 1Q total are mechanically correlated (Q1 is part of H1); independent leg pricing plus a small positive correlation could make a same-game NO+NO stack mispriced.
- **Existing evidence:** `PAPER_TEST_READY.md` MA-03: n=302, 302 games, 46 ET dates, mean product of asks 0.7749, joint hit **84.77%**, lift **1.057**, ROI at 0% RFQ haircut **+7.06%**, t=2.14 (not >=3), BH q=.084, train +8.24% / test +5.77%. Break-even RFQ haircut 0.932; empirical haircut **0.834–0.862** turns ROI to **-10.38% to -7.44%**. The report also notes real correlation exists (~1.06x) but the listed product already prices it.
- **Near-miss line:** the 1.057 lift is real but far too small to pay the RFQ haircut at k>=2.
- **Inverse mirror:** 1H YES + 1Q YES stack is lower probability and longshot-fee heavy; same haircut. No.
- **False-positive risk:** moderate for the standalone leg correlation; low for the ticket claim because the haircut clearly kills it.
- **Data needed:** real-ask period panel; RFQ quote/ haircut distribution; correlation estimate.
- **Walk-forward design:** if revisited, use only real pre-tip Kalshi asks, apply empirical RFQ haircut by leg count, compare against independent-ask product and against native combo quote where available; pre-register k=2 same-period stack and BH across period pairs; require ROI > 0 after haircut.
- **Verdict:** **KILL as parlay ticket structure.** Record correlation finding (1.06x) in ledger for pricing only.

### ER-05 — Period total basis: 1H total vs Q1+Q2, delta >= 0.10 (MA-02)

- **Mechanism:** the listed 1H total can diverge from the sum of Q1 and Q2 totals; bet the cheaper side when the basis exceeds 0.10.
- **Existing evidence:** n=182 events, 44 dates, mean price 0.507, hit 57.69%, exact-fee ROI **+9.47%**, t=2.05, BH q=.185, train +16.0% / test +3.7%; the delta=0.25 arm train +12.8% → test **+0.03%**; 2H-vs-Q3+Q4 cells negative.
- **Near-miss line:** positive ROI but non-BH, test decay, and an inverse family negative.
- **Inverse mirror:** opposite total side and 2H-vs-Q3+Q4 basis; the latter is negative, which is the reason to suspect the first is noise.
- **False-positive risk:** high: post-hoc threshold (0.10/0.25), modest t, single-season 49-date window, asymmetry with negative 2H family.
- **Data needed:** full period quote history; exact spread and ask; settlement.
- **Walk-forward design:** pre-register one threshold before Dec 27 data; use chronological date split; BH across both halves and all periods; require date-cluster t>=3 and test ROI > 0; no post-hoc delta selection.
- **Verdict:** **KILL / false positive.** No further work unless the 2H mirror turns positive in a prereg test.

### ER-06 — NBA 2H total 17.5 vs spread-implied fair (MA-02 overlay)

- **Mechanism:** 2H total 17.5 line vs a spread-implied fair value; tail overlay may be mispriced if the market uses stale full-game totals.
- **Existing evidence:** n=102, 26 dates, mean cost 0.555, mean payoff 0.657, post-fee ROI **+12.28%**, t=1.89, p=.035 one-sided, **BH q=1.0 across 93 overlay cells**; selected post hoc; no RFQ/depth test.
- **Inverse mirror:** opposite overlay side (under) should be checked symmetrically; no independent positive evidence.
- **False-positive risk:** very high: 93 cells, post-hoc tail thresholds, t<2, single season.
- **Data needed:** overlay panel, real asks both sides, depth.
- **Walk-forward design:** freeze one overlay rule with threshold and side before new dates; BH over all 93+ cells; require CI lower > 0 and test-period ROI > 0.
- **Verdict:** **KILL as false positive; keep as descriptive watchlist only.**

### ER-07 — NCAAB KXNCAAMBSPREAD YES extreme alt 90–96c

- **Mechanism:** extreme alternate spreads for big favorites may offer high-probability YES at 90–96c.
- **Existing evidence:** n=58, 49 games, 15 dates, mean ask 0.949, hit **100% (58/58)**, ROI +4.38%, t=19.16, BH q=1.4e-9, train +4.9% / test +4.0%.
- **Near-miss line:** zero misses in 58 legs; one miss erases ~18 wins at 95c; zero variance makes t meaningless; tail selected after scanning 291 tests; no independent season validation; outside 85–95c core.
- **Inverse mirror:** NO at 4–10c is a longshot with fee drag; 0 misses gives it no support.
- **False-positive risk:** **certain false-positive shape unless replicated** — small n, all-hit sample, post-hoc tail.
- **Data needed:** multi-season NCAAB extreme-alt outcomes and real asks; prior seasons.
- **Walk-forward design:** freeze alt spread band and sport; look only at new-season independent legs with >=300 settled / 30+ dates; exact fee and slippage; report Wilson lower bound and date-clustered CI; one miss should be modeled explicitly.
- **Verdict:** **KILL as evidence; do not nominate.** Reopen only with multi-season data and n>=300.

### ER-08 — NHL KXNHLPTS NO line 1.5, ask 80–85c

- **Mechanism:** NHL player points under 2 (NO 1.5) at 80–85c may benefit from low-scoring environment and star-player defensive attention.
- **Existing evidence:** `PAPER_TEST_READY.md`: n=416, ROI **+3.8%** post-fee, BH q=.348; T14 notes NHL points NO ask>=.90 hit .8435 vs ask .9485 (-10.50pp, n=850 / 175 games, TEST 2025-26).
- **Near-miss line:** positive point estimate but q=.348 and wide-margin failure at the 90c+ band.
- **Inverse mirror:** KXNHLPTS YES 1.5 is the complement; low price longshot, fee-heavy.
- **False-positive risk:** moderate-high: within fee/spread noise, model previously overconfident on NHL NO high band.
- **Data needed:** real-ask F3 NHL points ladder, prior-season lines, settlement.
- **Walk-forward design:** prereg 80–85c NO band only; chronological train/test; BH across price bands and player points family; require test ROI > 0 and date-cluster CI lower > 0; include RFQ haircut for tickets.
- **Verdict:** **WATCH.** Not enough evidence; no promotion.

### ER-09 — NBA KXNBA3PT YES line 0.5, ask 85–90c

- **Mechanism:** "player makes at least 1 three" is a high-probability floor; ask 85–90c may underprice high-volume shooters.
- **Existing evidence:** n=210, ROI **+4.2%** post-fee, BH q=.111; no forward-season replication.
- **Near-miss line:** q=.111; the 0.5 three line is structurally efficient and heavily traded.
- **Inverse mirror:** KXNBA3PT NO 0.5 (0 threes) is the rare complement at longshot price; fee drag makes it worse.
- **False-positive risk:** high: selection within 351 formal tests; single season; no prior-year confirmation.
- **Data needed:** prior-season real-vig 3PT outcomes; real asks; player-level minutes/role prior.
- **Walk-forward design:** freeze line and ask band; chronological folds by season; include role/minutes strata; BH over stat x line x band family; require CI lower > 0 on test season.
- **Verdict:** **WATCH.** Not enough evidence.

### ER-10 — NBA KXNBAAST YES line 3.5–4.5, ask 85–90c

- **Mechanism:** 4+ assists floor for primary playmakers; same floor mechanism as ER-03.
- **Existing evidence:** n=71, ROI +6.1% post-fee, BH q=.228.
- **Near-miss line:** n=71 and q=.228; not replicated.
- **Inverse mirror:** NO under 4 assists is complement/longshot.
- **False-positive risk:** very high from small n.
- **Data needed / design:** same as ER-03 with AST family; require n>=300 and line-family test.
- **Verdict:** **KILL (small-n).** Do not advance without independent replication.

### ER-11 — E8 public over/star bias: unders on popular players (NBA/NHL)

- **Mechanism:** public bettors over-bet overs and star players; book/Dabble/Kalshi prices on popular-player unders may still be shaded too high, so the under side hits above price. The mirror is overs on unpopular players or stars (the public side), which should be worse if the bias is real.
- **Existing evidence:** leaderboard E8: descriptive only, no price test. Dabble pick_log Nov 15–Dec 7, model 60–80% legs: NBA unders n=3,281 hit 61.4% vs model 66.0%; overs n=788 hit 56.2% vs model 64.8%; NHL unders n=2,072 hit 65.3% vs model 67.3%; overs n=592 hit 59.0% vs 62.7%. All above the 52.9% 16-leg break-even, but this compares to model, **not price**.
- **Near-miss / counter-evidence:** E10 favorite-longshot failed across Kalshi buckets; E1 wide-book NBA legs lost -11.67%; pooled forward tracker -2.2%. "Fade the public" has no prereg rule.
- **Inverse mirror:** test paired over-vs-under at the same line and popularity tier; do not run only the under side.
- **False-positive risk:** high if popularity is defined post hoc; model miscalibration could explain descriptive gap; need actual ask and no-vig price.
- **Data needed:** star/popularity definition (top-N usage/points or pick share), real Kalshi/Dabble prices, paired over/under same line, all six sports where props exist (NBA/NHL/NFL/MLB; NCAAB/NCAAF limited).
- **Walk-forward design:** define popularity only from strictly prior-season or prior-week data; screen on book quotes 2023–25 (train), hold out 2026–27; regress hit-minus-no-vig on `under x popular` with player and line fixed effects; freeze the best cell; forward test on Kalshi asks with exact fee; BH over popularity tiers x sports x sides; require hit-price CI lower > 0 and ROI > 0 on fresh dates.
- **Verdict:** **NOMINATE — low-cost screen and prereg forward shadow.** This is an under-tested mechanism and the best new research lead in this cycle.

### ER-12 — E9 recency overreaction after outlier games (NBA/NHL)

- **Mechanism:** after an outlier game (huge scoring or blowout), the next line/price over-adjusts; the opposite side (reversal) hits above price. Mirror: momentum continuation (bet same direction) if the market under-reacts.
- **Existing evidence:** leaderboard E9: not tested. `edge_lib` already builds as-of prev-game relative surprise, last-3 vs last-20 form ratio, over/under streak columns from `data/engine/quotes_nba.pkl`; related negative `research/nba_factors/RESULTS.md`: 0/38 situational factors surviving vs closing lines.
- **Near-miss:** none yet; T23 (bounce/letdown after 20+ margin) failed (adjusted gap +0.98pp [-0.24, +2.19] for bounce; letdown +0.15pp; bar 2.5pp not met; minutes effect real ~+1.9 min but not hit vs price).
- **Inverse mirror:** prereg both reversal and continuation; a reversal edge and a momentum edge cannot both be true.
- **False-positive risk:** high given 0/38 situational factor history; per-player props have low signal-to-noise; need BH across all cells.
- **Data needed:** book quotes 2023–25 and 2026–27, as-of features, Kalshi/Dabble real prices, closing no-vig.
- **Walk-forward design:** screen only on prior seasons (2023–25) with chronological folds; pre-register threshold and direction before 2026–27 holdout; freeze the rule; forward test last pre-tip ask + exact fee; date-clustered CIs; BH over sports x stat x direction; kill if test ROI <= 0 or CI includes 0.
- **Verdict:** **NOMINATE — low-cost screen, expect null.** The data columns already exist, so this is cheap to test without heavy compute.

### ER-13 — E11 national-TV public-money effect (NBA/NFL/NHL)

- **Mechanism:** nationally televised games attract more public money and may be priced worse (over/under bias).
- **Existing evidence:** untested; no file found. Data needed: broadcast flag from ESPN scoreboard; screen national vs non-national residual vs closing line and Dabble hit rate.
- **Inverse mirror:** test both over and under, and favorite vs underdog; a public-over effect and a public-under effect are both possible.
- **False-positive risk:** high; post-hoc TV flags and small slates.
- **Walk-forward design:** freeze broadcast mapping before season; screen on historical book data; hold out 2026–27; BH across sports and sides; require hit-price CI lower > 0.
- **Verdict:** **WATCH (low priority).** Low prior; requires broadcast data work.

### ER-14 — T24 NFL first game back from injury (NHL part failed)

- **Mechanism:** decayed snap/TOI history overstates a returning player's role in the first game back. For NFL, returning starters may see reduced snap share; the under on yardage/reception props may hit above price; mirror is teammate/backup over.
- **Existing evidence:** NHL G1 back n=203/155 games, actual TOI 14.13 vs projected 14.25, residual **-0.12 min [-0.49, +0.28]** (-0.8%); G2 back +0.41 [-0.00, +0.84]; normal +0.10; live Dabble overs n=45 hit 60.0% vs raw 55.9%, unders n=51 64.7% vs 62.3%, CIs wide include 0. **NHL closed.** NFL part not done (snap data not reached).
- **Near-miss / mirror:** NHL residual is tiny and CI includes 0; NFL mechanism may be larger because snap counts matter more.
- **False-positive risk:** moderate; injury designation timing and role are noisy.
- **Data needed:** NFL snap-count panel (2013–2025), injury status (missed >=3 games), opponent, role, real-vig consensus prop lines (2023–25), no translated_main_fair.
- **Walk-forward design:** strict season-expanding folds (2023→2024, 2023–24→2025); player-level residual vs prior 5-game role; dual baseline (pregame no-injury model and closing consensus); BH across stat types; per-leg hit vs real-vig ask + exact fee as conservative fee sensitivity (Kalshi NFL prop asks absent); require residual > 0.5 line and CI excluding 0 before freeze.
- **Verdict:** **NOMINATE only if NFL snap data are on disk; otherwise data gate.** Do not revive NHL from T24.

### ER-15 — T18 sharp-weighted consensus floor calibration (NBA)

- **Mechanism:** book-split/sharp-weighted consensus may correct Kalshi floor-leg overpricing; scout #208/#209 claimed ~+1.2pp less overpricing on off-above floors and ~0.5–1e-4 Brier gain per leg.
- **Existing evidence:** exploratory own data 2023–25, not preregistered; IDEA-244 Kalshi-vs-book 3pp gap lost on live legs. No OOS.
- **Near-miss:** scout effect is small and rating was low-medium; the required n (>=10,000 legs for Brier) is high.
- **Inverse mirror:** legs where sharp consensus disagrees in the opposite direction should be worse if the signal is real.
- **False-positive risk:** high without preregistration; book consensus often equals market anchor.
- **Data needed:** 2026–27 Kalshi floor-leg outcomes with real asks; sharp-weighted consensus; real_kalshi_combos legs allowed only as separate gated rows; no translated_main_fair ROI.
- **Walk-forward design:** hold out 2026–27 only; freeze consensus formula and threshold before scoring; chronological; BH across sport x price band; require n>=10,000 and hit-ask CI lower > 0.
- **Verdict:** **NOMINATE — data holdout; no edge until it passes.** Tiny expected effect.

### ER-16 — Copula joint box-score distribution (alpha digest CAND-20261227)

- **Mechanism:** model the joint distribution of points/rebounds/assists with a Gaussian or two-tier Bayesian copula; use it to price same-player cross-stat legs or same-game correlated tickets more accurately than independent products.
- **Existing evidence:** `parlay_correlation_study.md`: NBA same-player points+threes aligned +11% joint (phi +0.49); teammates/opponents |phi| <= 0.04; RFQ fill/fair drops with same-game concentration (coef -0.124 per max legs/game). FBQ-013 same-player correlation vs RFQ tax. None is a standalone leg-hit edge.
- **Near-miss / false-positive:** correlation is real but the market already prices much of it; E2 maker cut and RFQ haircut dominate any ticket uplift.
- **Inverse mirror:** if the market overprices correlated pairs, the mirror is an anti-correlation/NO construction; test both.
- **Data needed:** box-score player-game panels, real asks, RFQ quotes, settlement.
- **Walk-forward design:** proper-scoring comparison of joint copula vs independent baseline on held-out seasons; then executable test with real-vig consensus ask and real Kalshi asks separately; report single-leg and joint ticket ROI with RFQ haircut; BH over stat pairs.
- **Verdict:** **WATCH as pricing model, not a leg-hit edge.** Do not nominate without real-ask evidence.

### ER-17 — Domain-specific calibration vs time-to-resolution (alpha digest CAND-20261227)

- **Mechanism:** prediction-market calibration varies with event domain, time-to-resolution, and price level; Kalshi 85–99c legs may be systematically over/under-confident depending on hours to tip and sport.
- **Existing evidence:** Kalshi price buckets are negative after fee (E10); forward tracker 95+ band hit-ask **-2.8pp**, ROI -3.1%; E6 NO >=75c -2.49%.
- **False-positive risk:** very high; any new slicing by time-to-tip is another multiple-testing axis; the paper's calibration gains may not beat fees or bid-ask.
- **Walk-forward design:** pre-register time buckets and price bands; chronological dates; BH over all cells; use real ask + exact fee; require hit-ask CI lower > 0 after fee.
- **Verdict:** **WATCH — high false-positive risk; likely already priced.** No new claim.

### ER-18 — E20 stacked full-season signals

- **Mechanism:** combine under + ZINB agree + Exp 231 veto + same-player pairs as singles or Dabble 2–3 leg slips without RFQ.
- **Existing evidence:** descriptive 2025–26 NBA tail proxy: under + ZINB agree n=20,089 / 428 games, taker ROI +0.47% [-0.27, +1.23], 0% maker +1.27% [+0.52, +2.04]; 3pp veto +3.24% [+1.51, +4.62] — opposite sign to Exp 231 on real asks. Queued ESS-003; proxy-only cannot pass.
- **Inverse mirror:** vetoed legs should underperform if the veto is real; test both.
- **False-positive risk:** high: translated_main_fair/proxy pricing and unregistered stacked selection; maker claim requires adverse-selection simulation.
- **Data needed:** real Kalshi F3 asks + outcomes (multi-date), real-vig consensus; maker simulation only via `maker_fill_simulator.py` on shadow_sim.parquet if any maker claim.
- **Walk-forward design:** full-season walk-forward with real-price transfer; pre-register stack rules; BH across stack variants; exact fee; date-clustered CI; no maker-ROI claim without fill-conditional adverse-selection sim.
- **Verdict:** **WATCH — queued; no real-ask edge.**

### ER-19 — E18 period markets vs sharp-book fair value

- **Mechanism:** 1Q/1H/1P Kalshi markets have wide spreads (two-sided median 12c NBA 1H, 13c 1Q, 5.5c NHL 1P, 6c NCAAB 1H, 2c NFL 1H vs 1c game spread); sharp-book fair might sit inside the spread.
- **Existing evidence:** live scan Dec 16; **no multi-season period-market history** in research parquets; ESS-002 queued.
- **Data needed:** multi-season period quote history on both Kalshi and sharp-book sides; outcomes for 1Q/1H/1P; current panel covers Dec 2026 only.
- **Walk-forward design:** step-0 inventory; freeze cross-book fair method; if no history, do not test; collect forward quotes first.
- **Verdict:** **DATA GATE — no test possible today.** Do not claim an edge from quote width alone.

### ER-20 to ER-23 — Period-matrix cells killed or watched

- **ER-20 NBA 1Q TOTAL NO 80–95c pooled:** n=867, 46 dates, ROI +0.90%, t=1.83, q=.659, test -2.4% → **KILL**.
- **ER-21 NHL 1P TOTAL YES 80–85c:** n=92, 35 dates, ROI +2.81%, t=-0.22, q=.997, train -4.3% / test +7.6% → **KILL** (sign unstable).
- **ER-22 NBA 1H TEAMTOTAL YES 90–95c:** n=232, 33 dates, ROI +1.97%, t=-0.27, q=.997 → **KILL**.
- **ER-23 NBA period totals high-price arm (SLQ-059/062):** n=83, 44 games, 15 dates, mean ask 0.8498, hit 93.98%, ROI +9.30%, BH q=.0129, CI [7.4%, 13.8%]; but parent fails Holm (q=.168), bimodal ask composition, only 15 dates / 44 games, leave-one-date-out fragile, no depth → **WATCH diagnostic only, not ready**.

### ER-24 / ER-25 — MLB and NCAAF period gaps

- **MLB:** no local MLB period outcomes or prices; MLB is off-season; data gate. A new season requires F5/period results and real Kalshi asks before any test.
- **NCAAF:** no local early outcomes or period prices; 314 ESPN quarter-line score summaries are diagnostic only; no tradeable real-ask test. Data gate.

---

## 4. Near-miss lines and inverse/mirror registry

A line that barely hit means the opposite side would have easily hit; because Kalshi asks sum above 1 and fees apply to both sides, the complement rarely pays. These mirrors were checked, not assumed:

| Primary line | Primary hit vs ask | Complement (mirror) | Mirror verdict |
|---|---|---|---|
| NBA KXNBAREB YES 3.5–4.5 85–90c | 95.8% vs 88.4c | NO under 4 rebounds (~4.2%) | Fee-heavy longshot; **KILL** |
| NBA 1H TEAMTOTAL YES 85–90c | 90.49% vs 87.06c | NO at ~90–95c (~9.5%) | Price already reflects; **KILL as mirror** |
| NBA 1Q TOTAL NO 80–85c | 86.4% vs 82.3c | YES at ~17.7c (~13.6%) | Longshot fee drag; **KILL** |
| NCAAB spread YES 90–96c | 100% (58/58) vs 94.9c | NO at ~4–10c | One miss erases ~18 wins; **KILL** |
| MA-03 1H NO + 1Q NO | 84.77% vs product 77.49c | 1H YES + 1Q YES | Lower probability, same RFQ haircut; **KILL** |
| NBA 2H total 17.5 overlay | 57.69% (MA-02), +12.28% ROI | opposite overlay side | Symmetric test only; **KILL** |
| NHL KXNHLPTS NO 1.5 80–85c | +3.8% ROI (q=.348) | YES 1.5 rare/longshot | **KILL as mirror** |
| NBA KXNBA3PT YES 0.5 85–90c | +4.2% ROI (q=.111) | NO 0.5 (~0 threes) | Rare, fee-heavy; **KILL as mirror** |
| E8 popular-player UNDERS | descriptive 61.4% vs model 66% (no price) | popular-player OVERS / unpopular over | Test paired; **NOMINATE screen** |
| E9 post-outlier reversal | untested | post-outlier momentum | Test both; **NOMINATE screen** |
| T24 first game back UNDER | NHL residual -0.12 min (CI includes 0) | teammate/backup OVER | Paired NFL test only; **WATCH** |

**"Barely hit" warning:** the strongest-looking hit rates in this cycle (100% NCAAB alt, 95.8% NBA REB, 90.5% NBA 1H team total) are exactly the shape of a **selection false positive**. The complement is not a free winner; it is the same bet with the vig and fee on the other side.

---

## 5. Multiple-testing ledger

Every variant considered in this cycle is recorded in:

`research/freebuff_runs/00_LLMR_edge_research_20261228_0615_variant_ledger.csv`

- **37 variant rows** (24 primary variants + 13 explicit mirror/inverse or family cells), with sport, period/market, side/rule, evidence source, evidence status, verdict, and notes.
- The ledger includes the **173 formal period-market variants** already reported in `PAPER_TEST_READY.md` (63 MA-01 + 101 MA-02 + 9 MA-03) as the parent family count, and the **351 formal tests / 22 BH hits** behind the KXNBAREB near-miss.
- Any future test of ER-01, ER-02, ER-03, ER-11, ER-12, ER-15 must be added to this family count **before** seeing outcomes. No new p-values are claimed here because no new computation was run.

### Variant families touched (no outcome peeking)

| Family | Variants in ledger | Status |
|---|---:|---|
| NBA period floors (1Q/1H) | 8 | 1 nominate-shadow, 1 watch-flag, 4 kill, 2 pooled/overlay kill |
| NHL period floors | 2 | kill |
| Correlated period stacks | 2 | kill |
| NCAAB extreme alt spread | 2 | kill |
| NBA full-game prop floors (REB/3PT/AST) | 6 | 1 watch-shadow, 2 watch, 2 kill, 1 kill small-n |
| NBA 2H overlay | 2 | kill |
| New mechanism screens (E8/E9/E11) | 5 | 2 nominate, 1 watch |
| NFL first-game-back | 2 | nominate-if-data / watch |
| Sharp consensus / period vs sharp | 2 | data holdout / data gate |
| Copula / calibration / stacked signals | 3 | watch |
| MLB / NCAAF period gaps | 2 | data gate |

---

## 6. False-positive flags (do not trust these as edges)

1. **Post-hoc slice selection:** NBA KXNBAREB 3.5–4.5 (5 of 22 BH hits are subsets of one slice), NBA 2H total 17.5 overlay (93 cells, q=1.0), NCAAB 90–96c alt (291 tests scanned). Selection explains the headline ROI better than mechanism.
2. **Zero variance / all-hit samples:** NCAAB 58/58 at 94.9c gives t=19.16 but one loss removes ~18 wins; a single miss is enough to flip.
3. **Train/test sign flip:** NBA 1Q TOTAL NO 80–85c (train +6.8% → test -0.5%), NHL 1P TOTAL YES 80–85c (train -4.3% → test +7.6%), MA-02 delta 0.25 (train +12.8% → test +0.03%).
4. **Multiplicity:** 173 period formal variants, 0 BH-certified; 351 tests and 22 BH hits behind the REB near-miss; 3,618-cell leg-selection grid earlier.
5. **RFQ haircut ignored:** MA-03 +7.06% at 0% haircut becomes **-7.4% to -10.4%** at empirical haircut 0.834–0.862; the near-miss NBA REB becomes **-1.7% to -8.2%** for k=3–12 tickets.
6. **Prior-season contradiction:** NBA REB 3.5–4.5 prior-season real-vig hit 87.45% vs ~89.2% fee break-even; adjacent lines not positive.
7. **Model-vs-price confusion:** E8 descriptive unders "beat model" but were never priced vs Kalshi/Dabble; T28 form is Brier-only, not hit vs price.
8. **Proxy / synthetic ask risk:** E20 and older studies use translated_main_fair or proxy asks; those cannot support ROI/EDGE claims. No maker-ROI claim is made in this report.
9. **Single-season window:** most period results cover 34–46 ET dates in one Dec-2026 window; no prior-season period panel exists.
10. **Stale-data gap:** NHL/NFL/MLB/NCAAB prop quotes after Dec 8 are thin or absent in derived files; NFL has no player-prop series in `quote_time_log`, and F3 coverage rules must be checked before any conclusion.

---

## 7. Coverage matrix (sports × period)

| Sport | Full game real asks | 1Q/1H/1P real asks | Period outcome coverage | Gate |
|---|---:|---:|---|---|
| NBA | yes (KXNBA props/game) | yes (KXNBA1Q/1H) | 49 ET dates, 79,340 snapshots | testable, single season |
| NHL | yes (KXNHLPTS) | yes (KXNHL1P) | 48 dates, 3,040 primary rows | testable, no player period splits |
| NCAAB | yes (KXNCAAMB) | partial (KXNCAAMB1H) | 18 events / 180 markets, 27 settled | DATA GATE (n<50/15 dates) |
| NFL | game lines yes; **no player-prop series in F3** | none (event odds full-game only) | no quarter scores locally | DATA GATE for periods/props |
| NCAAF | limited | none | 314 ESPN quarter summaries diagnostic | DATA GATE |
| MLB | off-season | none locally | no local period outcomes/prices | DATA GATE |

**Guardrails applied to any proposed test:** ET slate-date joins (never raw UTC `[:10]` on box-score JSONs); multi-date F3 coverage (15+ dates, 23k+ legs where applicable; never single-date `real_kalshi_combos.jsonl`); real-vig `consensus_main` or real Kalshi asks only; exact taker fee `ceil(7*p*(1-p))/100`; any maker-priced claim must use `research/freebuff_runs/maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet` with fill-conditional adverse selection — **no maker claim is made in this cycle**.

---

## 8. Recommended next steps (research only)

1. **Freeze forward-shadow specs** for ER-01, ER-02, ER-03, ER-11, ER-12, ER-15 in the Edge Scout ledger. Record family counts before outcomes. No live or paper stakes.
2. **Run the two cheap screens (ER-11 E8, ER-12 E9)** from existing derived files only; use light compute (<512 MB) and chronological folds. If either survives BH with hit-ask CI lower > 0 on 2026–27 holdout, nominate it for the standard frozen forward test; otherwise close it in `NEGATIVE_RESULTS`.
3. **Fix the data gaps first:** NFL period quotes/outcomes, NCAAF quarter linescores plus period prices, MLB F5/period outcomes and prices, NCAAB 1H settlements. Without these, no test can be priced at the executable ask.
4. **Do not promote any near-miss:** ER-03 remains a forward-shadow watch only; the 85–90c period floors remain watch-with-false-positive-flag. Any promotion requires 15+ dates, n>=300 (or the prereg bar), chronological test-period ROI > 0, date-clustered CI lower > 0, BH q<=0.05 across the full family, and blind recompute; then it still needs Blaine's explicit yes.
5. **Re-run nothing heavy on the control box:** any future large join/sweep must be offloaded to Agent37 per CoS-108; keep local Python light.

---

## 9. Compliance statement

- No SQLite database was opened; only markdown/CSV derived files were read.
- No `data/master.db`, `data/pm.db`, `data/snapshots.db`, `-wal`, or `-shm` file was opened.
- No credentials, environment secrets, live models, recorders, scripts, ports, or processes were touched.
- No bets, orders, RFQs, or Dabble slips were created or modified; no external messages were sent.
- No git commit or push was made.
- All new files are in the allowed research paths: this report and the companion CSV in `research/freebuff_runs/`.
- Evidence is dated on or before 2026-12-26; Dec 27–28 numbers mentioned come only from already-written reports and are labeled as post-cutoff context, not evaluation.

## Appendix A — Inputs read

- `research/edge_scout/LEADERBOARD.md`
- `research/alpha_scanner/ALPHA_DIGEST.md` and `research/alpha_scanner/candidates/CAND-20261228-*.md`
- `research/freebuff_runs/MASTER_FINDINGS.md` (recent summaries and Dec 27–28 entries)
- `research/freebuff_runs/PAPER_TEST_READY.md`
- `research/freebuff_runs/ALL_TIME_IDEAS_INVENTORY.md`
- `research/freebuff_runs/fbq_ee2_early_resolution_yes_no_floors_ceilings.md`
- `research/freebuff_runs/fbq-ac1228-1..5_*.md` (recent study reports)
- `research/nightly_deep_2026-12-28/REPORT.md`
- `research/claude_architect/reports/cla-699..705_*.md` (recent prototypes, read for context; not used as evaluation evidence)
