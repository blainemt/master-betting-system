# Edge Research Cycle — 2026-12-29 0615 PT

**Lane:** Freebuff research routine (paused-routine offload)  
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB; full game and 1Q/1H/1P period markets  
**Data cutoff:** all cited evaluation evidence is dated **on or before 2026-12-26**; Dec 27–28 results are marked **post-cutoff context** and are not used as evaluation data  
**Mode:** research and analysis only. No bets, no RFQs, no live-model edits, no recorder or process changes, no SQLite opened, no credentials read, no git commit or push.  
**Rules in play:** Protected Picks stay on for Kalshi parlays; Dabble slips are exactly 16 legs; stakes in dollars; nothing goes live without Blaine's explicit yes.  
**Companion ledger:** `research/freebuff_runs/00_LLMR_edge_research_20261229_0615_variant_ledger.csv` — every variant considered in this cycle, including mirrors and data gates.

---

## 1. Bottom line

**No new candidate earns promotion or a deployable edge label from this cycle.**

- The evidence base still has **0 theories that passed OOS** (Edge Scout leaderboard; Dec 26 refresh found no pass). The live forward tracker remains negative after fee (ROI about -2.7% all legs, -3.0% on model-edge legs).
- The newest studies change the priors in two directions. First, **same-player NBA multi-stat all-UNDER stacks** (FBQ-FS-20261228-1901-0035: Q12 points+rebounds+threes UNDER, Q18 points+rebounds+assists+threes UNDER) pass the raw and blind gates **as a product-of-asks benchmark only** (F3 n=614 / 342, 17 ET dates). They are **candidate edges, not promoted**, because no real same-game combo/RFQ quote exists and product-of-asks is not an executable combo price. Second, **no other new cell survives**: the 1Q/1H mispricing refill (91 variants, 0 BH), NCAAB favorite alt-spread cushions (FAIL), NHL goalie-fatigue alt totals (NO EDGE), game-line refill v8 (33 variants, 2 significantly negative), and maker-in-wide-spread simulation (NO EDGE).
- A new **ticket-construction warning** is confirmed with point estimate: the **maximum model-gap leg** on a placed ticket hits **-5.89pp below ask** (74.09% vs 79.98%, n=301), while the rest of the tickets are near zero (-0.17pp). The ticket-clustered CI excludes zero; game/date CIs include zero. This is a selection risk, not a betting edge.
- This cycle **nominates 3 research-only screens** (no bets), **watches 6** near-misses, **kills 12** apparent winners / existing structures as false positives or already-failed families, and records **1 data-gate umbrella** (MLB).

### Verdict summary

| Verdict | Candidates |
|---|---|
| **NOMINATE: research-only audit / forward-shadow** | ER3-01 same-player NBA all-UNDER 3/4-leg stacks (Q12/Q18) real-quote audit; ER3-02 drop max-model-gap leg construction guardrail; ER3-03 time-to-resolution/domain calibration screen |
| **WATCH (not ready, no new claim)** | ER3-04 NBA raised-line UNDER T20/T21 real-ask replication (carried); ER3-05 NCAAB Kalshi-vs-sharp late divergence (carried); ER3-06 NBA near-miss line inversion (carried); ER3-07 NBA pooled early TEAMTOTAL 85-87c YES; ER3-08 NBA same-player points+threes joint; ER3-09 NHL same-PP-unit points pairs; ER3-10 NHL extreme alt totals 85-95c; ER3-11 NFL extreme alt totals + weather |
| **KILL** | ER3-12 NHL 1P TOTAL YES 80-85c near-miss; ER3-13 NBA 1Q/1H adjacent-strike cells; ER3-14 NCAAB favorite alt-spread cushion 85-95c; ER3-15 NHL goalie-fatigue alt totals N17; ER3-16 NBA YES90 ticket construction; ER3-17 near-spread YES in high-total / above-main-spread games (+ inverse); ER3-18 maker quoting inside wide first-hour spreads; ER3-19 period positive-correlation stacks; ER3-20 NHL repeat matchup; ER3-21 NHL PP1 promotion pricing lag; ER3-22 NBA minutes-variance budget / team-points conservation; ER3-23 NFL locked-seed rest / NHL coach goalie-pull; ER3-24 NCAAF blowout garbage-time backup alt lines |
| **DATA GATE (no test possible today)** | ER3-25 MLB ABS/umpire totals and F5; ER3-26 NBA blowout-regime mixture (in progress, no peek); ER3-27 protected `*PROT` carried watch |

**One-line mechanism read:** the only real new dependence signal is same-player multi-stat correlation (points, rebounds, assists, threes share minutes, usage and game script). It is real and large, but it is only a **pricing input** until a real same-game combo/RFQ quote confirms that the market does not already charge for it. Every other new price-level pattern this cycle is small-n, non-BH, train/test reversing, or negative after the exact taker fee. No safe floor, protected prop, winning-side alternate, or extreme tail total currently beats the executable Kalshi ask after fee.

---

## 2. Evidence state used for this cycle

### 2.1 Leaderboard and forward baseline

- **Standard:** executable Kalshi side ask + exact taker fee `ceil(0.07*p*(1-p)*100)/100` (or Dabble 0.5345 per-leg break-even); fresh games after freeze; game-clustered CIs; one look unless preregistered; multiple-comparison count stated.
- **Passed OOS:** 0. **Promising-needs OOS:** 7 (E7, T10, T18, T20/T21/T22, T28). **Failed:** E1 wide-book NBA legs (final OOS Dec 23, n=442 / 58 games, hit 0.7036 vs ask 0.7851, ROI -11.67% [-18.04%, -4.83%]); E2 combo maker cut (OOS n=110 fills / 39 waves, realized Dec 9–22 1 win in 102, -$152.73 on $159.39, -95.8%); E3 late-news lag (-4.91c/contract, n=47); E6 NO props >=75c OOS -2.49%; E10 favorite-longshot all Kalshi buckets negative; T19 pooled model-vs-price 7,134 legs hit 83.39% vs ask 84.48%, ROI -2.26%.
- **T20/T21 status:** T20 n=262 / 47 games hit 0.5687 vs 0.5345, Wilson [0.5082, 0.6273], p=0.147; T21 n=177 / 37 games hit 0.5311 vs 0.5345, p=0.567. **No real-Kalshi-ask test exists.** They remain nominated screens (ER3-04).
- **All-time audit:** 2,546 idea records, 1,733 tested dead ends, 813 untested, **0 certified winners**.

### 2.2 Recent findings that change the prior (all data <= 2026-12-26 unless noted)

| Study | Key result | Effect on this cycle |
|---|---|---|
| **FBQ-FS-20261228-1901-0035** positive-correlation stacks III | 36 new variants (28 period + 8 prop); 300 ledger rows; global BH q<=0.05 passes lift 38 / ROI 4; **2/36** pass raw gate + blind recompute: `Q12_PRT3_UUU` (F3 n=614, joint 0.238 vs product 0.1457, lift 1.514, ROI h=1 +83.03%, h=0.834 +53.00%, t=3.55, q_roi=0.020) and `Q18_PRAT4_UUUU` (F3 n=342, joint 0.173 vs product 0.0861, lift 1.813, ROI +156.62% / +114.23%, t=3.09, q_roi=0.001). **Not promoted**; candidate edge only. 0 period variants pass; closest P61 lift 1.453, ROI +10.20% at h=1 but -7.64% at h=0.834, t=1.76. | **ER3-01 NOMINATE real-quote audit**; ER3-19 KILL period stack claim. Flag product-of-asks benchmark vs real RFQ quote. |
| **FBQ-FS-20261228-2322-0045** 1Q/1H mispricing | 91 new formal variants; **0 BH q<=0.05**; best cells: ALL TEAMTOTAL YES 85-87c n=97 ROI +6.07% t=2.65 q=.251; ALL TEAMTOTAL YES 93-95c n=59 ROI +2.33% t=2.68 q=.251; NHL 1P TOTAL YES 80-85c n=58 ROI +8.17% t=0.79 q=.991. MA-01 benchmark NBA 1H TEAMTOTAL 85-90c YES n=265 ROI +2.35% t=0.27. | **ER3-07 WATCH** (below t>=3 and BH); **ER3-12, ER3-13 KILL**. |
| **FBQ-FS-20261228-2322-0044** goalie fatigue alt totals | 18 new variants; 616 formal tests; **0 BH**; primary N17 F3 all-over n=369 / 42 games / 15 dates hit 58.8% ROI -1.97% (CI [-13.11, +8.91]); maker sim zero KXNHLTOTAL rows. | **ER3-15 KILL**. |
| **FBQ-FS-20261229-0502-0051** NCAAB large-spread favorite alt cushion | Primary 85-95c YES n=248 / 182 events / 17 dates hit 0.9274 vs ask 0.9072, ROI +1.12% (CI [-3.79, +5.74]); early Dec 3-12 +5.37% (CI [2.01, 8.10]) reverses late Dec 16-23 -3.48%; inverse NO -43.24%. | **ER3-14 KILL**. |
| **FBQ-FS-20261228-2351-0049** same-player NBA points+threes joint | Positive dependence confirmed in all folds: OO lift 1.559 (F1) / 1.577 (F2) / 1.386 (F3); UU 1.437 / 1.464 / 1.224; mixed OU/UO below product. F3 1,276 paired player-games / 18 dates. **No real combo quote; no ROI/EDGE claim.** | **ER3-08 WATCH / data gate**; confirms ER3-01 mechanism. |
| **FBQ-936** NHL same-PP-unit points pairs | Pooled ratio 1.041 (game CI [0.972, 1.105]); PP1 co-members 1.1483 (CI [1.047, 1.250], BH q=.010, Holm .010); same-line EV 1.086 (q=.070); direct PP1-minus-same-line diff +0.0622 (CI [-0.040, 0.166]); F3 test 166 pairs / 36 games / 8 dates ratio 0.8564 (CI [0.501, 1.215]). No real joint ask. | **ER3-09 WATCH data gate** (needs real joint quote + 15 dates). |
| **FBQ-AC1228-7** marginal-leg winner's curse | Top model-gap leg n=301 hit 74.09% vs ask 79.98% (-5.89pp), model 87.53% (-13.45pp); rest n=10,055 hit 87.41% vs ask 87.58% (-0.17pp). Ticket-clustered CI for top-minus-rest [-10.41, -1.27] p=.018; game CI [-14.29, +1.61] p=.138; date CI [-11.76, +0.02] p=.053. Max-gap leg is last placed only 3.37% (not a build-order artifact). Rank 2 +3.46pp, rank 3 +2.70pp, rank 6 -6.49pp. | **ER3-02 NOMINATE construction guardrail**; flag not fee-adjusted ROI and post hoc. |
| **FBQ-AC1228-6** NBA YES90 winning replication | Two Dec 27 winners existed, but F3 frozen YES90 rule makes **negative fee-adjusted ROI -1.17%** (date CI [-3.10, +0.70], p=.225); NBA YES 0.90-0.95 legs hit 90.5% vs ask 91.9% (-1.4pp). | **ER3-16 KILL**; downgrades ER2-10 WATCH. |
| **FBQ-FS-20261228-2322-0043** game-line refill v8 | 33 new variants V186-V218; **0 pass**; two significantly negative YES cells: V186 near spread in high-main-total games n=1911 ROI -11.41% t=-3.21 q=.046; V198 near spread above main spread n=2026 ROI -11.84% t=-3.34 q=.042. Inverse NO still negative (-4.77%, -2.00%). | **ER3-17 KILL both sides**; inverse is not a rescue. |
| **FBQ-939** maker in wide first-hour spreads | Shadow anchor L_bid fill ROI -0.97%, L_1c -1.78%; first-hour all <=5c L_bid -5.04% (CI [-7.81, -2.34]); very wide >5c -10.79%; q=1.0. | **ER3-18 KILL**; adverse selection + fee leaves no margin. |
| **FBQ-934 / FBQ-935** NBA repeat matchup; NHL PP1 promotion lag | Both **NO EDGE**. | **ER3-20, ER3-21 KILL**. |
| **FBQ-AC1228-1/2R/3/4/5** | Minutes-variance budget NO EDGE; opponent big-OUT REB block NOT_DEPLOYABLE_FIX; team-points conservation NO EDGE; NHL coach goalie-pull NO EDGE; NFL seed-locked starter rest NO EDGE. | **ER3-22, ER3-23 KILL**. |
| **FBQ-FS-20261228-1841-0032** NCAAF blowout backup usage | INCONCLUSIVE; local NCAAF data 2026 only; quote_time_log and results.jsonl have **0 NCAAF rows**; bowl-only Kalshi diagnostic 1258 tickers / 10 dates. | **ER3-24 KILL/data gate**. |
| **Alpha digest cycles 26-34 (Dec 28 20:57 – Dec 29 06:14)** | Most cycles kept 0 top-decile items. Live hypotheses: Gaussian copula joint box score (arXiv 2611.10152), domain-specific calibration dynamics (arXiv 2602.19520), MLB ABS challenge policy (arXiv 2610.39452), hidden-sharp CLV timing (12 public builders). | **ER3-03 NOMINATE** calibration-by-time-to-resolution screen; **ER3-25 MLB ABS data gate**; copula maps to ER3-01/08; CLV timing overlaps ER3-02 selection work. |

---

## 3. Candidates evaluated

Each candidate states the mechanism, the data needed, a leak-free walk-forward design, and a verdict. No new p-values were computed in this cycle; all numbers are copied from the named reports. New variants must be added to the parent family count **before** any future outcome is seen.

### 3.1 Safe floors

#### ER3-07 — NBA pooled early TEAMTOTAL YES 85–87c (and 93–95c)
- **Mechanism:** high-price period/team-total YES legs may be "safe floors" if the market underprices high-probability early scoring outcomes.
- **Existing evidence (FBQ-FS-20261228-2322-0045):** ALL TEAMTOTAL YES 85–87c OOS n=97 / 23 dates, hit .9175 vs ask .855, +6.30pp, ROI **+6.07%**, date t=+2.65, fold+ 100%, BH q=.251, exact-inverse ROI -49.68%; ALL TEAMTOTAL YES 93–95c n=59 / 17 dates ROI +2.33% t=+2.68 q=.251; 90–93c n=151 ROI +1.64% t=-0.72 q=.991. Of 91 new formal variants, **0** have BH q<=0.05.
- **Near-miss / inverse:** exact inverse side at the same ticker is -45% to -59% (fee and spread drag). The 93–95c and 85–87c cells are adjacent sensitivity slices of one 91-variant scan.
- **Data needed:** continuing real-ask period panel with depth and quote timestamps; fresh ET dates after cutoff.
- **Walk-forward test design:** freeze the two exact cells before new dates; expanding ET-date folds; require date-cluster t>=3, global BH q<=0.05, and test-fold ROI > 0; report both cells and the inverse side; include exact taker fee; no cell is promoted on a single fold.
- **False-positive risk:** high (91-variant family, q=.251, t<3, single Dec-2026 window).
- **Verdict:** **WATCH — forward-shadow only, no promotion.**

#### ER3-12 — NHL 1P TOTAL YES 80–85c near-miss cell
- **Mechanism:** low-priced near-miss band in NHL first period might be under-priced if the market over-shades totals away from the main line.
- **Existing evidence (0045 N1):** OOS n=58 / 20 dates, ask .833, hit .9138, +8.09pp, ROI **+8.17%**, date t=+0.79, BH q=.991, inverse -50.86%.
- **Inverse mirror:** NO complement around 15–20c is longshot fee-heavy and has no support.
- **Data needed / design:** freeze exact band; 15+ new ET dates; 300+ settled legs; date-cluster CI lower > 0; BH over sport × period × market × band family.
- **Verdict:** **KILL as evidence** (t<1, q=.991, tiny n, near-miss cell chosen from 91).

#### ER3-13 — NBA 1Q/1H adjacent-strike ladder cells
- **Mechanism:** strikes immediately next to the 85–90c core may capture the same safe-floor effect with better price.
- **Existing evidence (0045 N3):** NBA 1H TEAMTOTAL lower-strike YES n=166 / 22 dates, hit .9578 vs ask .915, ROI +3.52%, t=+0.77, q=.991; NBA 1Q TOTAL higher-strike YES n=137 / 23 dates, ROI +1.10%, t=-0.68, q=.991.
- **Inverse mirror:** opposite-strike NO cells are fee-heavy; no positive cell.
- **Verdict:** **KILL.** Adjacent strikes do not replicate the core cell.

#### ER3-14 — NCAAB large-spread favorite alt-spread cushion 85–95c
- **Mechanism:** big-favorite alternate spread cushions (e.g. -20.5 instead of -15.5) at 85–95c may be a safe floor if books underprice favorite cover probability.
- **Existing evidence (FBQ-FS-20261229-0502-0051):** primary 85–95c YES n=248 / 182 events / 17 dates, hit .9274 vs ask .9072, +2.02pp, ROI **+1.12%** (date CI [-3.79, +5.74], p=.657). Early Dec 3-12 subset n=117 ROI +5.37% (CI [2.01, 8.10]); late Dec 16-23 n=122 ROI **-3.48%**. Inverse NO primary ROI -43.24%.
- **Near-miss line:** 75–85c YES has negative gap (-1.71pp); 95–98c is flat (+1.29pp, no CI separation).
- **Data needed:** 2025-26 NCAAB closing alt ladders (missing locally); more F3 dates and settlement coverage (only 58.4% of cushion YES quotes settled).
- **Walk-forward design:** freeze band and sport; fit calibration only on prior season; test on independent Dec-2026-like window; require date/game CI lower > 0 and BH.
- **Verdict:** **KILL / FAIL.** Temporal instability blocks deployment.

### 3.2 Protected props and same-player dependence

#### ER3-01 — Same-player NBA 3-leg / 4-leg all-UNDER prop stacks (Q12, Q18)
- **Mechanism:** points, rebounds, assists and threes share minutes, usage and game script. The independence product of marginal asks is too low for joint all-UNDER stacks. FBQ-0035 shows lift 1.5–2.0 in historical consensus quotes and F3 real asks.
- **Existing evidence (FBQ-FS-20261228-1901-0035):**
  - `Q12_PRT3_UUU` (points+rebounds+threes UNDER): F3 n=614 / 17 dates / 109 games, joint 0.238 vs product-of-asks 0.1457, lift **1.514** (date CI [1.350, 1.689]), product-benchmark ROI **+83.03%** at h=1 and **+53.00%** at RFQ haircut h=0.834, break-even h=0.542, date t=3.55, Brier skill 0.051, global q_lift=0.0024, q_roi=0.0200.
  - `Q18_PRAT4_UUUU` (points+rebounds+assists+threes UNDER): F3 n=342 / 17 dates / 106 games, joint 0.173 vs product 0.0861, lift **1.813** (date CI [1.545, 2.164]), ROI **+156.62%** / **+114.23%** at h=0.834, break-even h=0.386, date t=3.09, Brier skill 0.060, q_roi=0.001.
  - Both pass frozen_evaluator and blind recompute mechanically (PROMOTE_OK on the mechanical gate), **but are NOT promoted**.
  - F1/F2 historical folds confirm dependence only; historical quotes are real-vig consensus, not real asks, and no real-ask ROI exists before F3.
- **Mirror / inverse (ER3-01M):** all-OVER counterparts `Q11_PRT3_OOO` and `Q17_PRAT4_OOOO` also have high lift (1.90 / 2.72) but fail the t>=3 gate (t=2.59 / 1.38; Q17 q_roi=.437). The true inverse of an all-UNDER stack is an all-OVER stack, not a cheap complement. Mixed sides OU/UO sit below the independence product.
- **Why this is a candidate, not an edge:** no real same-game combo or RFQ quote panel exists; the product-of-asks benchmark ignores the Kalshi RFQ haircut (empirical 0.834–0.862 on unrelated combos) and ignores correlated-leg pricing; only 17 F3 dates; 4-leg product cost is ~8.6c, so ROI is mechanically magnified; near-miss subset is broad (66–79% of stacks) and not a separate signal.
- **Data needed:** real same-game combo/RFQ quotes or a calibrated RFQ haircut model for same-player multi-stat stacks; 15+ ET dates; matched outcomes; maker simulation if any maker claim is made.
- **Leak-free walk-forward design:** freeze Q12 and Q18 definitions and the cost benchmark before new games. Build the quote panel from pregame `quote_time_log` only, with ET date conversion and `minutes_to_tip` window (5–240). Use expanding date folds; train a dependence/log-lift model only on prior dates; compare calibrated joint probability against the **real combo/RFQ ask**, not the product. Gate on date-cluster t>=3, game/date CI lower > 0, BH across all same-player multi-stat stacks (at least 36 prior variants), exact fees, and positive ROI after the observed RFQ haircut. Run the mandatory `maker_fill_simulator.py` only if a maker claim is considered.
- **False-positive risk:** **high until a real quote confirms** (product benchmark, 17 dates, under/over asymmetry, tiny denominator). Treat as the highest-priority audit, not a bet.
- **Verdict:** **NOMINATE — research-only audit + real-quote forward shadow.** Requires Maya 6-gate audit and Blaine approval before any deployment.

#### ER3-02 — Drop the maximum model-gap leg from a ticket (winner's curse guardrail)
- **Mechanism:** the leg with the largest model-minus-ask gap is selected for model error, not value. It may suffer a winner's curse (model overstates its hit probability).
- **Existing evidence (FBQ-AC1228-7):** placed tickets since Nov 10 through Dec 27 (301 eligible tickets / 10,356 legs / 29 dates). Top-gap leg hit **74.09%** vs ask **79.98%** (Δ **-5.89pp**), model 87.53% (Δ vs model -13.45pp). Rest of legs hit 87.41% vs ask 87.58% (Δ -0.17pp). Ticket-clustered top-minus-rest Δ CI **[-10.41, -1.27]pp**, p=.018; game CI [-14.29, +1.61]pp, p=.138; date CI [-11.76, +0.02]pp, p=.053. Rank 2 and rank 3 legs have positive point estimates (+3.46pp, +2.70pp); rank 6 is -6.49pp. Max-gap leg is last placed only 3.37% (not a build-order artifact).
- **Mirror / inverse (ER3-02M):** "keep only top-gap legs" or "keep rank-2/3 legs" is the mirror. Longest odds +0.17pp? No: the rank-2/3 positive point estimates are post hoc slices without fee-adjusted ROI and without multiplicity control; last-placed leg +4.01pp (p=.156) is also post hoc. Test both drop and keep rules in the same frozen design.
- **Data needed:** placed ticket leg list with pregame model_p and ask, build order, ET date, game ID; forward dates after cutoff.
- **Leak-free walk-forward design:** define the rule before new tickets: exclude a leg when its model-minus-ask gap is the maximum within its ticket (or above a frozen absolute gap threshold). Compare ticket joint hit and fee-adjusted ticket ROI against the unmodified ticket on fresh dates. Cluster by ticket, game and date. Report the mirror rule (select top-gap) and the rank-2/3 rule. Do not use post-game outcomes to set the gap threshold. BH across the construction-rule family.
- **False-positive risk:** moderate-high. The top-gap effect is consistent with a winner's curse, but the ticket-cluster p=.018 is the only CI excluding zero and the effect could be explained by model miscalibration in high-gap legs rather than a tradable rule. Not a fee-adjusted ROI result.
- **Verdict:** **NOMINATE — construction guardrail screen (research only, no bets).** Safe to use as a review warning; needs forward tickets to certify.

#### ER3-08 — NBA same-player points + threes joint (single pair)
- **Mechanism:** same-player points over and threes over share minutes/usage; product of marginals understates OO and UU.
- **Existing evidence (FBQ-FS-20261228-2351-0049):** OO lift 1.559 (F1) / 1.577 (F2) / 1.386 (F3); UU lift 1.437 / 1.464 / 1.224; mixed OU/UO below product. F3 1,276 paired player-games / 18 ET dates / 117 games. **No real combo quote; no ROI/EDGE claim.**
- **Mirror:** UU is not the inverse; it is the complementary correlated corner. Both OO and UU are above product. True inverse (selling OO) is not available as a simple Kalshi leg.
- **Data needed / design:** same as ER3-01: real 2-leg combo/RFQ quote panel, 15+ ET dates; freeze pair definition; chronological folds; calibrated dependence model vs real combo ask; BH across pair families; exact fee.
- **Verdict:** **WATCH / data gate.** Confirms mechanism; no tradeable claim.

#### ER3-09 — NHL same-PP-unit skater points pairs
- **Mechanism:** same power-play unit skaters share PP goal opportunity; joint probability may exceed product more than same-line pairs.
- **Existing evidence (FBQ-936):** pooled ratio 1.041 (game CI [0.972, 1.105], p=.206); PP1 co-members 1.1483 (game CI [1.047, 1.250], BH q=.010, Holm .010); same-line EV 1.086 (q=.070); direct PP1-minus-same-line diff +0.0622 (CI [-0.040, 0.166], p=.252). F3 test 166 pairs / 36 games / 8 ET dates ratio 0.8564 (CI [0.501, 1.215]). No real joint ask.
- **Mirror:** same-line EV pairs (lift 1.086, q=.070) and other-teammate pairs; the direct difference CI includes zero, so the PP1 elevation over same-line is not established.
- **Data needed:** real RFQ/2-leg combo joint asks for same-PP-unit NHL point pairs; 15+ ET dates; true PP-unit co-membership (raw box lacks explicit PP-unit; prior PP-TOI rank proxy only).
- **Walk-forward design:** freeze pair-type definitions; train on prior seasons; test on fresh dates against real joint ask + exact fee; BH across pair types; require 15+ ET dates.
- **Verdict:** **WATCH / data gate.** Inconclusive; no real quote.

#### ER3-15 — NHL goalie-fatigue alt totals (N17)
- **Mechanism:** tired goalie (rest<=2, prior SA>=25) could push total goals up; alt totals 85–95c might misprice it.
- **Existing evidence (FBQ-FS-20261228-2322-0044):** 18 new variants, 616 formal tests, **0 BH**; primary N17 F3 all-over n=369 / 42 games / 15 dates, hit 58.8%, ROI **-1.97%** (CI [-13.11, +8.91], p=.63); near-miss shares do not differ; inverse UNDER -6.70%; maker sim zero KXNHLTOTAL rows.
- **Inverse mirror:** fatigue UNDER side is negative after real prices/fees; near-miss ROI rows are ex-post selection-biased.
- **Data needed / design:** if revisited, combine fatigue with high-danger chance quality and confirmed backup surprise on a larger forward alt-total panel; require Kalshi mid baseline in all folds and real KXNHLTOTAL shadow rows for maker claims.
- **Verdict:** **KILL.**

#### ER3-10 — NHL extreme alt totals 85–95c (KXNHLTOTAL)
- **Mechanism:** extreme high/low total alt rungs might be a safe floor if the market over-shades tail totals.
- **Existing evidence:** sparse. Goalie-fatigue study found F3 KXNHLTOTAL panel only 1,132 tickers / 129 games / 17 ET dates; shadow_sim has **zero** KXNHLTOTAL rows; no prior-season real Kalshi alt-total asks. **No certified test exists.**
- **Mirror:** opposite extreme rung (low-total OVER vs high-total UNDER) — test both.
- **Data needed:** multi-season NHL alternate-total odds and settlement (local `fbq797_nhl_alts_raw.parquet` covers 2024-25/2025-26 only, 22,670 rows); 15+ ET dates real KXNHLTOTAL asks; shadow rows for maker.
- **Walk-forward design:** freeze rung thresholds from training seasons only; chronological season folds; compare to both closing total and Kalshi mid; BH across rungs × sides × sports; exact fee; require CI lower > 0.
- **Verdict:** **WATCH / data gate.**

### 3.3 Winning-side alternates and leg selection

#### ER3-16 — NBA YES90 winning construction
- **Mechanism:** all-legs >=90c NBA tickets could be a "winning-side" construction that amplifies small per-leg edges.
- **Existing evidence (FBQ-AC1228-6):** Dec 27 had two winning cards, but F3 frozen YES90 rule makes **negative fee-adjusted ROI -1.17%** (date CI [-3.10, +0.70], p=.225; game CI [-3.07, +0.70]); vs vig-free fair -0.09%. NBA YES legs 0.90–0.95 hit 90.5% vs 91.9% ask (-1.4pp). The winners were the smaller cards; the big cards lost on one extra leg.
- **Mirror:** fade YES90 / NO-side construction — no positive evidence; fee drag.
- **Verdict:** **KILL.** Downgrades ER2-10 from WATCH to KILL.

#### ER3-17 — Near-spread YES in high-main-total games / above-main-spread rungs (V186, V198)
- **Mechanism:** near-spread rungs in high-total games or above the game main spread were tested as winning-side alternates.
- **Existing evidence (FBQ-FS-20261228-2322-0043):** V186 near spread in high-main-total games YES n=1911 / 19 dates, hit .4164 vs ask .4045, ROI **-11.41%**, t=-3.21, q_global=.046; V198 near spread rung above game main spread YES n=2026 / 20 dates, hit .3366 vs ask .3184, ROI **-11.84%**, t=-3.34, q_global=.042.
- **Inverse mirror:** V187 NO inverse ROI -4.77% t=-1.92 q=.214; V199 NO inverse ROI -2.00% q=.385. The inverse side is closer to zero but still negative after fee; **not** a rescue edge.
- **Verdict:** **KILL both sides.** Record the negative cells so they are not re-tested as "new."

#### ER3-18 — Maker quoting inside wide first-hour spreads
- **Mechanism:** post passive limit orders inside wide early listing spreads and collect spread; check fill-conditional adverse selection.
- **Existing evidence (FBQ-939):** shadow anchor L_bid fill ROI **-0.97%**, L_1c **-1.78%**; first-hour <=5c L_bid ROI **-5.04%** (CI [-7.81, -2.34]); very wide >5c **-10.79%**; all q=1.0. Adverse selection 2–9pp. Uses required `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`.
- **Mirror:** taker against the wide quote — price is worse; no claim.
- **Verdict:** **KILL.**

#### ER3-19 — Period positive-correlation stacks
- **Mechanism:** correlated period legs (e.g. 1Q total + 1H total) might be mispriced when priced as independent legs.
- **Existing evidence (FBQ-FS-20261228-1901-0035):** 28 period variants; **0 pass**; closest `P61_1Q1H2Q_WIN_3LEG_NO` OOS n=81 / 24 dates / 81 games, lift 1.453, product-benchmark ROI **+10.20% at h=1** but **-7.64% at h=0.834**, break-even h=0.905, t=1.76. MA-03 prior 1H total NO + 1Q total NO lift 1.057, break-even h=0.932 vs empirical haircut 0.834–0.862.
- **Mirror:** opposite-side stacks (YES/YES or inverse) have the same haircut and are not positive.
- **Verdict:** **KILL as an edge;** record the correlation lift for pricing only. RFQ haircut consumes the period lift.

#### ER3-20 / ER3-21 — NHL repeat matchup; NHL PP1 promotion pricing lag
- **Existing evidence:** FBQ-934 NO EDGE (repeat matchup within 10 days; F3 window too short); FBQ-935 NO EDGE (PP1 promotion points pricing lag).
- **Mirror:** fade/reverse rules were in the same studies; no certified cell.
- **Verdict:** **KILL.**

#### ER3-22 / ER3-23 — NBA minutes-variance budget, team-points conservation, NFL seed-locked rest, NHL coach goalie-pull
- **Existing evidence:** FBQ-AC1228-1 NO EDGE (no certified effect); FBQ-AC1228-3 NO EDGE (44 historical looks, best cluster t=-1.08, all trigger-YES negative after fees); FBQ-AC1228-5 NO EDGE (min q_ROI=1.0; core seed-locked class n=6); FBQ-AC1228-4 NO EDGE (coach prior beats league baseline by ~0.7s pull time only). FBQ-AC1228-2R opponent big-OUT REB block is NOT_DEPLOYABLE_FIX.
- **Mirror:** opposite sides also negative or insufficient; none promoted.
- **Verdict:** **KILL / NO EDGE.**

#### ER3-03 — Market calibration by time-to-resolution and domain (new screen from alpha digest)
- **Mechanism:** prediction-market calibration may vary with event domain and time-to-resolution (arXiv 2602.19520). Kalshi pregame quotes at different `minutes_to_tip` horizons and different market domains (full game vs period, props vs game lines) could have different hit-minus-ask slopes. If far-from-tip or thin-domain quotes are systematically over- or under-priced, a side filter could raise per-leg hit rate.
- **Existing evidence:** no direct test found in the local ledger. Prior period scan and forward tracker show pooled hit-ask near -1pp, but not sliced by time-to-tip × sport × market with BH.
- **Data needed:** `research/model_continuous/quote_time_log/log/*.parquet` + `research/forward_tracker/results.jsonl` (15+ ET dates, 23k+ legs gate; ET date conversion from UTC; Nov 28-29 excluded; data <= 2026-12-26); real asks only; exact fee.
- **Walk-forward design:** freeze time-to-tip buckets before looking (e.g. T-0..30, 30..60, 60..120, 120..240 minutes) and domain cells (sport × market × side). Fit nothing or only train-only calibration. Use expanding ET-date folds; test hit-minus-ask and fee-adjusted ROI; require BH q<=0.05 over the full grid and date-cluster t>=3; report every cell and the opposite-side mirror (overpriced cell vs underpriced cell). No synthetic asks; no maker claim without simulator.
- **False-positive risk:** medium-high if buckets are chosen after seeing results; the grid is large. Use pre-declared buckets and count all cells.
- **Verdict:** **NOMINATE — cheap research-only screen.** No new claim now.

### 3.4 Extreme tail totals and data gates

#### ER3-11 — NFL extreme alt totals/spreads + weather veto
- **Mechanism:** extreme NFL totals/spreads with weather could be mispriced if the market underreacts to wind/precipitation.
- **Existing evidence:** carried from ER2-14; no multi-date real-ask alt panel. **Data gate.**
- **Data needed / design:** NFL alt odds + weather (wind, precip, temperature) + real Kalshi asks; freeze weather thresholds from prior seasons; chronological folds; test both extreme OVER and UNDER; BH across rungs.
- **Verdict:** **WATCH / data gate.**

#### ER3-24 — NCAAF blowout garbage-time backup usage alt lines
- **Existing evidence (FBQ-FS-20261228-1841-0032):** local NCAAF data 2026 only; 25 bowl events / 9 ET dates; 0 alternate player ladders; quote_time_log/results.jsonl have 0 NCAAF rows; shadow_sim 0 NCAAF rows; Kalshi bowl diagnostic 1,258 tickers / 10 dates. No F1/F2, no official F3.
- **Mirror:** fade backup/under also untested.
- **Verdict:** **KILL for now / data gate.** Reopen only with multi-season NCAAF odds, props and official F3 quotes.

#### ER3-25 — MLB ABS challenge policy and umpire-zone totals / F5
- **Mechanism:** ABS challenge behavior and umpire zone affect called-strike tails and run scoring (arXiv 2610.39452; local FBQ umpire-zone work). Could shift F5/total tails in MLB.
- **Existing evidence:** no MLB F3 period/F5 real-ask panel; raw ABS challenge calls unavailable in permitted derived stores; prior FBQ-822 was INCONCLUSIVE. **Data gate.**
- **Data needed / design:** MLB F5/total real Kalshi asks, pitch-level ABS calls and umpire IDs; freeze zone/ challenge features from prior seasons; chronological season folds; BH; report both OVER and UNDER mirrors.
- **Verdict:** **DATA GATE.**

#### ER3-26 — NBA blowout-regime mixture (FBQ-AC1229-1)
- **Status:** in progress when this cycle started (`fbq_ac1229_1_prep.py` written, work dir created); no result or verdict exists at report time. **Do not peek** at partial outputs; treat as pending.
- **Mirror / next branch:** opposite regime (close-game starter minutes) must be included when the study reports.
- **Verdict:** **DATA GATE — pending.**

#### ER3-27 — Protected `*PROT` YES carried watch
- **Existing evidence:** carried from ER2-08. `*PROT` YES under 96c is negative (-4.34pp vs ask, n=377, z=-2.13); 96c+ all-hit small samples are not significant after Wilson lower bound; `*PROT` NO is dominated. No new data this cycle.
- **Verdict:** **WATCH 96c+ forward-shadow only; KILL under 96c and KILL NO.** Not re-tested here.

---

## 4. Carried-forward nominations and watches

These were already nominated or watched before this cycle and remain open. No new p-values were computed here; any new test must add to their parent family counts.

| ID | Candidate | Status | Note |
|---|---|---|---|
| ER3-04 (was ER2-09) | NBA raised-line / above-last-20 UNDER on real Kalshi asks (T20/T21) | NOMINATE real-ask screen | T20 n=262 hit .5687, Wilson LB .5082, p=.147; T21 n=177 p=.567; no real-Kalshi test yet |
| ER3-05 (was ER2-11) | NCAAB Kalshi vs sharp-book late divergence/steam | NOMINATE screen | earlier evidence descriptive only |
| ER3-06 (was ER2-16) | NBA near-miss line inversion next-game pregame | NOMINATE screen | post-game near-miss subsets are diagnostic only; pregame rule needs freeze |
| (was ER2-06) | NHL KXNHLPTS NO 80-85c | WATCH | OOS ROI +3.8%, BH q=.348; T14 90c+ NO -10.50pp |
| (was ER-01 / MA-01) | NBA 1H TEAMTOTAL YES 85-90c | WATCH forward-shadow | benchmark n=265 ROI +2.35%, t=0.27 |

---

## 5. False-positive flags (do not trust as edges)

1. **Product-of-asks ROI on Q12/Q18 is not executable.** The +83% / +157% F3 ROI assumes you can buy three/four correlated legs at the product of single-leg asks. Real Kalshi combo/RFQ fills carry a haircut (empirical median fill/fair 0.64; 0.834–0.862 conservative proxy) and price shared-player correlation. The break-even haircuts are 0.542 (Q12) and 0.386 (Q18), so a real quote could still be positive, but the benchmark alone cannot certify it.
2. **17 ET dates and tiny denominator.** Q12/Q18 F3 cover fewer dates than the 15+ date gate suggests, and the 4-leg product cost is ~8.6c. A few slates can dominate. Treat as candidate only.
3. **Under/over asymmetry.** Q12/Q18 pass the t>=3 gate while the all-OVER counterparts (Q11/Q17) do not (t=2.59 / 1.38), even though all four have high lift. That asymmetry is a selection-risk flag, not proof that unders are uniquely mispriced.
4. **Near-miss cells selected from large scans.** ER3-07, ER3-12, ER3-13 come from 91 period variants with 0 BH hits. Adjacent bands and ladder strikes behave inconsistently. Do not promote one cell without multiplicity control.
5. **Temporal reversal.** NCAAB favorite alt-spread cushion is positive early Dec (Dec 3-12 +5.37%) and negative late Dec (Dec 16-23 -3.48%). A single split kills the story.
6. **Winner's curse is not a tradable edge.** ER3-02 is a construction warning from 301 tickets; the only CI excluding zero is ticket-clustered, and the effect is not fee-adjusted ROI. The mirror (selecting top-gap or rank-2/3 legs) is post hoc and could just be noise.
7. **Inverse side does not rescue a negative cell.** V186/V198 inverse NO remains negative after fee; *PROT NO is dominated; longshot NO complements are fee-heavy. Always report inverse ROI separately; never infer two-way mispricing.
8. **Synthetic / zero-vig asks banned.** No claim here uses `fs_parlay_legs.parquet` `translated_main_fair` rows. Historical consensus quotes are used for dependence/calibration only, never for ROI.
9. **Single-season windows.** Period studies cover 17–49 ET dates in one Dec-2026 window; no prior-season period panel exists. Reopen only with independent seasons or forward dates.
10. **Maker claims require fill simulation.** `fbq404_work/shadow_sim.parquet` has only NBA/NCAAB/NHL KXNHLPTS rows and zero KXNHLTOTAL/NCAAF/MLB/NFL rows. No maker ROI claim is made for missing series.

---

## 6. Multiple-testing ledger and family counts

- **Companion ledger CSV:** `research/freebuff_runs/00_LLMR_edge_research_20261229_0615_variant_ledger.csv`. It records every candidate considered this cycle, including explicit mirrors/inverses, carried nominations, killed families, and data gates. **0 new p-values** are claimed by this cycle.
- **Parent family counts that must be incremented before any new test:**
  - positive-correlation stacks (FBQ-0035): 36 new variants, 300 ledger rows; global formal rows 136; lift BH hits 38, ROI BH hits 4.
  - 1Q/1H mispricing (FBQ-0045): 91 new formal variants + 36 reproduction + 3 selector folds = 127 ledger rows; 0 BH winners.
  - goalie-fatigue alt totals (FBQ-0044): 18 new variants; 616 formal tests; 0 BH.
  - NCAAB favorite alt-spread cushions (FBQ-0051): 38 variants.
  - game-lines refill v8 (FBQ-0043): 33 new variants V186-V218; cumulative series 218.
  - same-player points+threes (FBQ-0049): 66 formal ledger variants.
  - NHL PP-unit pairs (FBQ-936): 8 new feature variables + 4 pair-type cells + F3 test.
- Any future test of ER3-01, ER3-02, ER3-03, ER3-07, ER3-08, ER3-09, ER3-10, ER3-11 must add its cells to these counts **before** outcomes are seen. No promotion without global BH q<=0.05, date/game CI lower > 0, and 15+ fresh ET dates.

---

## 7. What would change the verdict

1. **Real same-game combo/RFQ quote panel** for same-player multi-stat stacks (Q12/Q18 and all-over mirrors) over 15+ ET dates. This is the single highest-value missing input. If the real combo ask keeps at least the break-even payout fraction (0.542 for Q12, 0.386 for Q18), run the frozen evaluator and Maya 6-gate audit.
2. **Independent-season period panel** (prior seasons, real asks or reliable consensus plus exact fee) to test ER3-07 and the period floors outside Dec-2026.
3. **Forward tickets** to test the ER3-02 max-gap drop rule with fee-adjusted ticket ROI, not just hit-minus-ask.
4. **Fresh real-ask dates** (after 2026-12-26) for ER3-04, ER3-05, ER3-06, ER3-07, ER3-08, ER3-09, ER3-10, ER3-11.
5. **MLB F5/total real asks + ABS/umpire data** and **NCAAF multi-season odds/props** to open the two data gates.

No new candidate is promoted. No safe floor, protected prop, winning-side alternate, or extreme tail total beats the executable Kalshi ask after fee on certified evidence as of 2026-12-26.

---

## 8. Files

- `research/ops/llm_routine_dispatcher/reports/00_LLMR-edge_research-20261229-0615.md` (this report)
- `research/freebuff_runs/00_LLMR_edge_research_20261229_0615_variant_ledger.csv` (every variant considered, with mirrors)

No existing git-tracked report was overwritten. No SQLite database was opened. No credentials, environment variables, live models, recorders, processes, or trading APIs were touched. No git commit or push was run.
