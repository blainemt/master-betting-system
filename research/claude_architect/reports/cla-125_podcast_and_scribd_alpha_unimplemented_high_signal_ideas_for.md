# CLA-125 — Podcast and Scribd Alpha: Unimplemented High-Signal Ideas for Leg Accuracy

**Author:** Claude Architect (first run: Worker 5; verified, corrected and extended on the re-run by Worker 2) · **Date:** 2026-12-26 (PST) · **Status:** research / spec / prototype only

**Scope held:** the six core sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). No production code edited, no SQLite database opened, no bets, no RFQs, no daemon touched, nothing committed or pushed, no secrets read. Every number comes from JSON, JSONL, CSV or markdown files already in the repo.

**Tooling caveat (read first):** this runner refuses the Python interpreter and DuckDB, so every calculation was done with inline `jq`. The prototype module in `CLA-125_scripts/cla125_quote_quality.py` is **written but not executed**; its test vectors were worked out by hand. The `jq` programs behind each table are in `CLA-125_scripts/README.md`.

**Re-run note (Worker 2, started 10:02 PM PT).** The first run was cut off by a provider lockout seconds after its last edit, so this run re-executed the program behind every table in section 4 and the ledger counts in section 2.2 before changing anything.

- Sections 4.1–4.9 reproduce to every printed digit.
- Sections 4.10 and 4.11 had been computed with unrounded tercile cuts that were not saved. Their tables now use the rounded cuts printed in the text, so they match the programs in the README. This moved up to 41 rows between neighbouring cells and no estimate by more than 0.4 points; neither conclusion changed.
- One count was explained wrongly and is corrected: the leg-level tables in 4.4 hold 104 legs at 5c or more, not 106 (two legs were also placed at a tighter width on another ticket). The bottom line now quotes the 104.
- Added: a sixth podcast study the first draft missed (FBQ-745, section 2.2); a screen of the unextracted Scribd batch 8 (section 2.6); a second file with no missing-bid rule and a field-naming mismatch between the gate and the placer (section 6.1); a reliability table for the mid by probability band in three sports (section 4.12).
- Not changed: the ranking and every specification in section 6.

---

## 1. Bottom line

1. **One idea in the two corpora moves leg hit probability on our own data, and it is only half implemented.** Both corpora say a wide bid-ask quote is not a probability (a prediction-market episode: a 1c gap is a good read, a 10c gap is not; Scribd item S04-06: drop "wrapper" quotes). On 13,215 real Kalshi NBA legs, legs asked at 85c or more with a quote 8c or wider hit **62.4%** against a mean ask of **93.5%** (141 legs, 14 dates; −31.1 points, date-clustered SE 6.2). The mid was 67.5%. Our production calibrated probability said 87–91% for those legs, because it follows the ask.
2. **The gate already caps width at 4c, and this data supports the cap.** The cap entered `preplacement_gate.py` on Dec 25. Before that, on Dec 17–23, we placed 104 legs whose recorded width was 5c or more; they hit **81.7%** against a 90.0% ask. 72 of the 104 were Protected (`*PROT`) series.
3. **Two gaps remain.** (a) The width check only runs when a bid, mid or spread is supplied with the leg; I found no rule that fails a leg with none of them in the gate, the placer or the pre-bet audit, and only 25% of rows in the placed-leg ledger carry a recorded width. (b) Protected books are wider than standard books: 72 of the 134 placed Protected legs with a recorded width were over the cap. Protected stays mandatory on YES player props, so the response is to pick a different player whose Protected quote is inside the cap, and to shadow-test anchoring a Protected leg on its standard twin's mid (section 6.3).
4. **Inside the cap, the mid is the right anchor and the ask is about half a width too high, in every sport we can measure.** NBA, NCAAB and NHL legs at 3–4c width hit 1.4, 1.4 and 2.1 points under their ask and within 0.5 points of their mid. Walk-forward on NBA (12 test dates, 10,964 legs) the mid beats the production probability by 0.0014 Brier (SE 0.0005), and all of that gain sits in legs 5c or wider.
5. **In NCAAB the production probability loses to the mid at every width** (Brier 0.0811 against 0.0759 at 1–2c, 4,376 legs, 19 dates; difference −0.0052, SE 0.0006). This repeats CLA-103's finding; it is listed here because the corpora's "anchor on the market" items point at the same fix and it is not wired.
6. **Six corpus claims were tested here and add nothing beyond the price or the model.** Against real Kalshi prices: hit streaks over the last 20 games, "skip games with many questionables", ranking floors by cushion in standard deviations, a pregame blowout minutes haircut, and NHL opponent penalty kill for first-unit power-play skaters (its sign reversed between Dec 3–13 and Dec 14–21). Against the model only: NFL depth of target as a guide to choosing receptions floors over yardage floors. The streak claim itself replicates (18–19 of 20 → 90.6%, 20 of 20 → 96.9% next game), but Kalshi asks already contain it.
7. **Our NBA projection matches the best public benchmark quoted in the corpus.** For players projected at 17–23 points, 55% of games land within 5 and 16% miss by more than 10 (the podcast: about half, and one in six). Minutes error is 4.30 (podcast: about 4.5). Knowing true minutes would cut the points miss by 15.5% (podcast: 14.8%). There is no cheap accuracy gain left in the mean projection.
8. **The corpora are close to exhausted for leg accuracy.** 63 of 157 podcast ideas have been tested (all NO EDGE), 94 are marked not testable, and 33 of the 54 rows in one ledger hold an episode title instead of a claim. Of the 94, five are testable on files we hold: four were tested here (sit risk after a return: 13.3% against 7.2%, z = 1.8; the two penalty-kill rows; depth of target as a proxy for the air-yard row) and one (travel and time zones) was already covered by CLA-023. A sixth podcast study outside the ledgers (FBQ-745, five hypotheses from five episodes) is also closed: four were tested on two earlier seasons or on 13,982 settled Kalshi NBA tickers and none passed, including a round-number proxy for NFL contract incentives. Scribd batch 8 has no extraction file; a title screen of its 139 chunks with 32 opened (section 2.6) found 44 chunks on out-of-scope sports and no chunk about a player prop or a tail total in our six sports.
9. **No price-based evidence for NFL, NCAAF or MLB.** The leg panels hold no 85c-plus rows with a mid for those sports. The one NFL test here is against the model; everything else proposed for those sports is a specification, not a finding.

**Recommended order of work:** (1) fail closed on a missing bid and log the quote class for every candidate leg; (2) rank on the mid; (3) shadow the Protected twin anchor; (4) the recent-return flag and the Week 18 context log (6.4, 6.5); (5) stop mining these corpora for leg-accuracy ideas: the batch 8 screen found none, and the two unfinished podcast studies (poker and decision science; same-game correlation) are not aimed at single-leg accuracy.

---

## 2. What was reviewed

### 2.1 Inputs

| Input | Size | How it was read |
|---|---|---|
| Podcast idea ledgers, `research/discovery/podcast_alpha/freebuff_extracts/*.jsonl` | 157 ideas in 5 ledgers | every row |
| Hand-parsed pricing episodes, `2026-12-25_pricing_math_podcasts.md` | 30 episodes, 8 synthesised ideas | full |
| Triage of those 8 ideas, `2026-12-26_podcast_ideas_triage.md` | 8 verdicts | full |
| Deep crawl summary, `2026-12-25_deep_multi_genre_crawl.md` | 343 episodes, 9 cross-genre ideas | full |
| Scribd sweep, `research/discovery/scribd_docs/2026-12-25_pdf_and_scribd_alpha.md` | 1 PDF, 16 documents, 5 "worth testing" items | full |
| Scribd extractions, `research/freebuff_runs/scribd_b0{1..7}_extraction.json` | 222 items | the 28 NEW items and the high-impact PARTIAL items |
| Predecessor report CLA-035 | sizing, variance, de-vig, microstructure | sections 1–5 |
| Child-study summaries in `research/freebuff_runs/MASTER_FINDINGS.md` | FBQ-666, 697, 701, 702, 717, 724, 726 | summaries |
| Sixth podcast study, `research/freebuff_runs/fbq745_podcast_alpha_batch_d20007492d957119_quant_hypothesis_extraction_and_wf.md` (added on the re-run) | 5 episodes, 5 hypotheses, 76 formal tests | sections 1–5 |
| Podcast theme index, `research/discovery/podcast_alpha/analysis/theme_summary.md` (added on the re-run) | 343 episodes under 5 themes | full; it lists episodes, not claims |
| Scribd batch 8, `research/discovery/scribd_docs/corpus/freebuff_batches/batch_08.md` (added on the re-run) | 139 chunks from 121 documents; no extraction file | all 139 titles; 19 chunks at about 2,000 characters, 13 at about 420 |

Not read: the raw transcript and document stores (`episodes.jsonl.gz`, `scribd_docs.jsonl.gz`) are gzip files this runner cannot open. I worked from the extraction ledgers, as CLA-035 did.

CLA-035 covered sizing, variance estimators, de-vig and market microstructure. This brief covers the remaining question: which ideas could raise the true hit probability of a leg, or fix the probability we attach to it.

### 2.2 Podcast ledgers by status

| Ledger | Category | Ideas | Tested, no edge | Marked not testable |
|---|---|---:|---:|---:|
| FBQ-697 | sharp betting and pricing | 24 | 18 | 6 |
| FBQ-698 | analytics and scheme | 25 | 10 | 15 |
| FBQ-699 | quant trading and market making | 32 | 20 | 12 |
| FBQ-701 | injury and workload | 22 | 6 | 16 |
| FBQ-702 | standings and incentives | 54 | 9 | 45 |
| **Total** | | **157** | **63** | **94** |

FBQ-700 (poker and decision science, 36 episodes) has an empty work folder and FBQ-740 (same-game correlations: blocks/fouls, running-back split, quarterback rushing) has a script but no result file in `research/freebuff_runs/` (checked again at 10:10 PM PT). Scribd batch 8 (139 chunks) has no extraction file; section 2.6 screens it. All three were open when CLA-035 was written.

**FBQ-745 (not in the five ledgers).** A sixth podcast batch of five episodes produced five hypotheses, tested the same day. Of 76 formal tests none passed its multiplicity correction and the study's verdict is NO EDGE. In its tables a positive Brier change means the hypothesis did worse than the baseline.

| Hypothesis | Sport | Data | Result |
|---|---|---|---|
| H1 quarterback rushing overs fall as the team's win probability rises | NFL | 350 and 371 quarterback main-line rows in two test seasons | Brier +0.0004 and +0.0001 against the market close (worse). No settled Kalshi NFL prop legs exist to test on |
| H2 late-season props near a round-number season total are mispriced (a proxy for contract incentives) | NFL | 1,097–2,437 rows per market per test season (receiving yards, receptions, rushing yards) | worse than the market close in the first test season in all three markets; between −0.0002 and +0.0005 in the second, none significant |
| H3 shop across RFQ replies | all | 198 multi-quote RFQs, no legs joined to results | not testable |
| H4 fee-aware recalibration of the fair price | NBA | 13,982 settled Kalshi tickers, 17 dates | Brier +0.0003 against the Kalshi mid (worse). A 0.0003 gain against the book consensus in two earlier seasons did not survive the correction |
| H5 momentum, reversal and volatility shrinkage on the pre-game quote path | NBA | the same 13,982 tickers | Brier +0.0007, +0.0014 and +0.0029 against the mid (all worse) |

H2 bears on idea 13 below (Week 18 incentives): the one test that needs no threshold table has been run and found nothing. H5 agrees with section 4.2: the last pre-game mid is the forecast to beat, and rules built on the quote path lose to it.

### 2.3 Quality problems in the FBQ-702 ledger

33 of its 54 rows carry no claim. The `claim_paraphrase` field is the episode title followed by a stock phrase ("coaching/rotation/motivation claim relevant to player usage…"). They are rows 022 through 054, counted by matching that phrase. Five of them are nevertheless marked tested (023, 024, 033, 035, 038). Several are also filed under the wrong sport or feature:

| Row | Episode title in the claim field | Filed as |
|---|---|---|
| FBQ702-029 | a basketball free-agency interview | NFL coaching decision regime |
| FBQ702-033 | a basketball interview | NFL late-season nothing-to-play-for, "tested" |
| FBQ702-035, 038 | two college football playoff shows | NFL late-season nothing-to-play-for, "tested" |
| FBQ702-044 | an NFL contract news reaction | NBA/NCAAB rotation regime |

These rows should not be counted as ideas. With them removed the ledger holds 21 real ideas (4 tested), and the podcast total is 124, of which 58 are tested.

### 2.4 The 94 "not testable" ideas by blocker

The grouping is mine, made by reading each row's `feature_definition`; the counts sum to 94.

| Blocker | Rows | Examples | Can we unblock it? |
|---|---:|---|---|
| No claim in the row (2.3) | 28 | FBQ-702 rotation, coaching-decision and pick-ownership rows that hold only a title | no; delete |
| Needs tracking or charting data we do not hold | 12 | NBA ball-screen coverage (FBQ698-014..017); NFL single-high, third-down coverage, shadow corners, pass-block win rate, play action (FBQ698-004, 005, 007, 011, 012); college coverage and pass rush (024, 025); MLB positioning (023) | not from files on disk |
| Needs a hand-built ledger | 17 | NFL contract incentives, NBA draft-pick ownership and deadline regime, bowl opt-out counts (FBQ702-001..004, 007, 009..018, 020, 021) | yes, small manual tables (6.5, 6.7) |
| Medical, rehab or other unobservable detail | 14 | FBQ701-007, 009..012, 014..022 | no |
| Account, regulatory, public-handle or market-making data | 16 | FBQ697-021..024 and the 12 FBQ-699 rows | outside this brief |
| No settled prices for the market | 2 | NFL key-number rows FBQ697-019, 020 | addressed separately by FBQ-769 |
| **Testable on files we hold despite the label** | **5** | FBQ701-008 re-absence after return (tested in 4.9); FBQ701-013 travel and time zones (schedule data; covered by CLA-023); FBQ698-008 air-yard versus target share (proxy tested in 4.11); FBQ698-020 and 021 opponent penalty kill × power-play share (tested in 4.10) | done here |

### 2.5 Scribd items that bear on leg accuracy

Of 222 extracted items, 28 are NEW against `MASTER_FINDINGS.md`. 140 items (batches S02–S07) carry no category field, so the screen below was done by reading descriptions.

| Item | Idea | Status before this brief |
|---|---|---|
| S04-06 | drop quotes whose width is so large the mid carries no information | **not tested** (CLA-035 item C5). Tested here, section 4.1 |
| S04-05, B05-02 | price-controlled edge regression | FBQ-724 and CLA-035: edge coefficient not above zero |
| B01-27 | split-half reliability and shrinkage | FBQ-727 NO EDGE |
| B05-09, S03-14 | tier-mixture strength priors; Skellam jumps | FBQ-726 NO EDGE |
| S07-09 | Yeo–Johnson dynamic ratings | FBQ-727 NO EDGE |
| S02-04, S04-04 | Bayesian model averaging with Occam's window | not tested; no reason to expect gain while the model loses to the mid |
| S03-13 | entropy-penalised and adaptive-bin calibrators | conjectural in the source; CLA-116 found refits hurt prices |
| B01-01 | LKJ prior on metric correlations | FBQ-707 queued |
| B01-18, B01-28 | exposure-offset count models; score-state shot rates | queued (GH-015) or covered (CLA-030) |
| Sweep items 1, 2, 3, 5 | market-decorrelation objective, ensemble-disagreement haircut, player noise floor, margin ranking | FBQ-666 NO EDGE, all four in one study |
| Sweep item 4 | standardised-residual post-mortem | built (`MASTER_FINDINGS.md` line 2266; CLA-098 pipeline) |

The remaining NEW items are microstructure (covered in CLA-035), out-of-scope sports, or not testable (expert belief networks).

### 2.6 Scribd batch 8 (screened on the re-run)

Batch 8 is the only Scribd batch with no extraction file. This is a screen, not an extraction. I classified all 139 chunks by title, opened 19 at about 2,000 characters each (every chunk whose title named one of our sports or a betting market) and opened 13 untitled ones at about 420 characters to classify them. The grouping is mine; the counts sum to 139.

| Group | Chunks | What they are | Leg-accuracy content |
|---|---:|---|---|
| Out-of-scope sports | 44 | soccer expected-goals and match models, tennis, cricket, volleyball, esports | excluded by the brief |
| Options, trading, market microstructure | 25 | binary and American options, FX market making, order imbalance, portfolio risk | none; microstructure was covered in CLA-035 |
| Copulas | 7 | textbook copula chapters | dependence between legs, not single-leg accuracy; owned by CLA-087 and the copula studies in `research/freebuff_runs/` |
| Generic machine learning | 16 | bagging, boosting, random forests, unrelated applications | none |
| Coaching, rules, tactics | 21 | pick-and-roll coverage guides, playbooks, drills, EuroLeague endgame play types; two chunks are unreadable (character-substituted text) | the play-type items need tracking data we do not hold (same blocker as idea 21) |
| General betting-market texts | 16 | value-betting primers, bookmaker solvency, sentiment bias, exchange trading tips | one testable claim: follow the direction of the price graph. FBQ-745 H5 tested momentum and reversal on Kalshi quotes and both lost to the mid |
| Core-sport quantitative models | 6 | an NFL game-outcome classifier's feature list; an NFL analytics book preface; a logistic team rating mapped to a spread; a state-space athlete rating with a spline transform; event-based TrueSkill for hockey; Bradley–Terry with intransitivity for baseball | all six are team or rating models for game outcomes. None addresses a player-prop rung or a tail total. The rating-transform idea repeats S07-09 (FBQ-727, NO EDGE) |
| Other | 4 | poker mathematics, game theory, a hackathon write-up, a cognitive-science paper | none |

The batch 8 chunk of the college football market-efficiency paper is its introduction; other chunks of that paper sat in batches 1, 4 and 6, and the batch 1 and batch 4 extraction files carry items from it.

**Batch 8 adds no unimplemented idea for leg hit probability.** A full extraction would be worth running only for its microstructure and copula chunks, and those belong to other briefs.

---

## 3. Status of every corpus idea that targets leg hit probability

"Tested here" means section 4 of this report.

| # | Idea | Corpus source | Sport | Status | Result |
|---|---|---|---|---|---|
| 1 | Wide quote is not a probability | prediction-market episode (hand-parsed #9); Scribd S04-06; ladder episode (#3) on one-way rungs | all | 4c cap in gate since Dec 25; **tested here** | ask fails badly at 8c+; gaps in 1.3 |
| 2 | Anchor on the market, model only vetoes | Scribd S04-05, B05-02; NBA trading episode (#21); prop-projection episode (#1) | all | FBQ-724, CLA-035, CLA-103; **re-tested here by sport** | mid beats production probability in NCAAB; tie in NBA and NHL inside the cap |
| 3 | Over the line in k of last 20 games | prop-projection episode (#1) | NBA | **tested here** | base rate replicates; no information beyond ask |
| 4 | Skip games with many questionable players | NBA trading episode (#21) | NBA | **tested here** | no effect; sign is opposite |
| 5 | Rank floors by cushion in player standard deviations | Scribd PDF items 1 and 5 | NBA | FBQ-666 on history; **tested here on real asks** | no gain; sign is opposite |
| 6 | Blowouts cut starter minutes | prop-projection episode (#1) | NBA | CLA-021, CLA-053, CLA-117; **replicated here** | −4.3 minutes after the fact; −1.3 at pregame spread 10+ (67 starter-games) |
| 7 | Volume × regressed conversion points model | prop-projection episode (#1) | NBA | FBQ-744 NO EDGE; **benchmarks checked here** | our projection already matches the quoted error profile |
| 8 | Injury and ejection left spike; Protected settlement | ladder episode (#3); Protected-product episode (#14) | NBA | FBQ-742 failed closed (4 dates of Protected quotes); **tail checked here** | conditional on playing, the left tail is thin (4.7) |
| 9 | Return-to-play minutes ramp | FBQ701-001..004 | NBA | FBQ-701, FBQ-717 NO EDGE | priced |
| 10 | Re-absence in the games after a return | FBQ701-008 | NBA | marked not testable; **tested here** | 13.3% against 7.2% sit rate, z = 1.8 |
| 11 | Older stars and back-to-backs | FBQ701-005, 006 | NBA | FBQ-701 NO EDGE | priced |
| 12 | Late-season motivation, tanking, rest | FBQ697-004..006; FBQ702-005, 006, 008, 019 | NBA, NFL | FBQ-697, FBQ-702 NO EDGE | priced |
| 13 | Week 18 contract incentives | FBQ702-004, 009, 010, 011; FBQ-745 H2 | NFL | no threshold ledger; a round-number proxy was tested in FBQ-745 on two seasons | proxy: no gain over the market close; exact thresholds untested; spec 6.5 |
| 14 | Man/zone and coverage-shell splits | FBQ698-001..003 | NFL | FBQ-698 NO EDGE; CLA-027, CLA-118 | priced |
| 15 | Air-yard share minus target share | FBQ698-008 | NFL | marked not testable; **proxy tested here** (player depth of target, against the model) | no effect on receptions or yardage floors (4.11) |
| 16 | Opponent backup goalie | FBQ698-018, 019; NHL episode (#15) | NHL | FBQ-698 NO EDGE; CLA-110 | one backup is harmless |
| 17 | Opponent penalty kill × power-play share | FBQ698-020, 021 | NHL | marked not testable; **tested here** on the CLA-120 leg extract | sign reverses between date blocks (4.10) |
| 18 | Key-number mass | simulator episode (#2); FBQ697-019, 020 | NFL, NCAAF | FBQ-743 (bowl and late-season adjustment: NO EDGE); FBQ-769 (NFL key-number margin model: recorded as a deployable calibration fix with no return claim; college extension inconclusive) | an NFL fix exists outside this brief; no separate bowl adjustment |
| 19 | Bowl opt-out count, non-linear | FBQ702-012..021 | NCAAF | CLA-029, CLA-062 hold who-sat labels | owner CLA-062 |
| 20 | Draft-pick ownership after the deadline | FBQ702-020 | NBA | no pick ledger; not relevant before February | spec 6.7 |
| 21 | Ball-screen coverage matchups | FBQ698-014..017 | NBA | needs play-type tracking we do not hold | parked |
| 22 | Platoon × defensive positioning; workload | FBQ698-023; FBQ701-022 | MLB | off-season; CLA-063 and CLA-070 pre-builds | parked to Opening Day 2027 |
| 23 | Quarterback rushing falls as win probability rises | FBQ-745 H1 | NFL | FBQ-745, two test seasons | no gain over the market close |
| 24 | Read the direction of the pre-game quote path (momentum or reversal) | FBQ-745 H5; exchange-trading primer in Scribd batch 8 | NBA | FBQ-745 on 13,982 settled Kalshi tickers | loses to the last mid |

Ideas about combo pricing, quote timing, cash-out and sizing are outside this brief (CLA-035, FBQ-739, FBQ-741).

---

## 4. New backtests

**Data.** Unless stated, the panel is `CLA-053_scripts/nba_panel_box.jsonl`: 13,215 real Kalshi NBA player-prop legs (points 3,470, rebounds 3,744, assists 2,581, threes 3,420), 17 dates from Dec 3 to Dec 25 2026, one row per ticker and side at the last tracker quote before tip (median 45–53 minutes before tip). Each row has the selected-side bid and ask, the raw model probability, the production calibrated probability, the settled result and prior-game features. All features are from games before the leg's game.

**Method.** "hit − ask" is the mean of (result − ask) in points. Standard errors are clustered by date (CR1). With 12–19 clusters the errors are themselves noisy; read anything under 2.5 SE as indicative. No test here uses a fitted parameter except 4.2, which is walk-forward.

**Selection.** These are tracked legs, not placed legs, except in 4.4.

### 4.1 Quote width and the reliability of the ask

Width = ask − bid on the selected side, in cents. Panel counts: 10,466 legs at 1–2c, 1,949 at 3–4c, 416 at 5–7c, 384 at 8c or more.

Legs with ask ≥ 0.85:

| Width | Legs | Hit % | Ask % | Mid % | Hit − ask (SE) | Hit − mid (SE) | Brier, ask | Brier, mid | Brier, production |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 1c | 3,220 | 90.0 | 90.3 | 89.8 | −0.3 (0.5) | +0.2 (0.5) | 0.0890 | 0.0890 | 0.0889 |
| 2c | 1,931 | 91.1 | 91.4 | 90.4 | −0.3 (0.6) | +0.7 (0.6) | 0.0796 | 0.0796 | 0.0795 |
| 3–4c | 1,079 | 90.5 | 91.8 | 90.1 | −1.3 (1.2) | +0.3 (1.2) | 0.0852 | 0.0851 | 0.0851 |
| 5–7c | 225 | 89.3 | 92.4 | 89.6 | −3.1 (3.0) | −0.3 (3.0) | 0.0943 | 0.0934 | 0.0942 |
| 8c+ | 141 | **62.4** | **93.5** | 67.5 | **−31.1 (6.2)** | −5.1 (3.6) | 0.3371 | 0.1717 | 0.2871 |

Legs with ask < 0.85:

| Width | Legs | Hit % | Ask % | Mid % | Hit − ask (SE) | Hit − mid (SE) |
|---|---:|---:|---:|---:|---:|---:|
| 1c | 3,797 | 75.1 | 75.3 | 74.8 | −0.3 (0.7) | +0.2 (0.7) |
| 2c | 1,518 | 75.4 | 76.7 | 75.7 | −1.3 (1.4) | −0.3 (1.4) |
| 3–4c | 870 | 75.3 | 76.7 | 75.1 | −1.4 (1.6) | +0.2 (1.6) |
| 5–7c | 191 | 76.4 | 76.6 | 73.7 | −0.1 (1.9) | +2.7 (1.9) |
| 8c+ | 243 | 65.4 | 75.5 | 64.4 | −10.1 (2.5) | +1.1 (2.3) |

The 8c+ cell at ask ≥ 0.85, split by side and by half of the sample (H1 = through Dec 14):

| Side | Half | Legs | Dates | Hit % | Ask % | Bid % | Mid % | Production % | Raw model % |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NO | H1 | 41 | 6 | 46.3 | 93.2 | 30.7 | 62.0 | 87.1 | 45.9 |
| NO | H2 | 49 | 6 | 67.3 | 93.5 | 59.7 | 76.6 | 91.1 | 75.4 |
| YES | H1 | 25 | 6 | 64.0 | 93.6 | 28.0 | 60.8 | 87.1 | 43.7 |
| YES | H2 | 26 | 5 | 76.9 | 94.1 | 36.5 | 65.3 | 89.0 | 54.7 |

Reading:

- Through 4c the ask is high by roughly half the width and the mid is unbiased. This agrees with CLA-103.
- At 8c or more the ask is a resting quote that nobody would pay near; the true probability is near the mid or below it. The effect appears on both sides and in both halves, and such quotes occur on 14 of the 17 dates (88 hits in 141 legs).
- The production probability stays within 2–7 points of the ask in that cell while the raw model and the bid both say the leg is far from 90%. A leg ranked on the production probability would look like a 90% leg and hit about 62%.
- The 5–7c cell is too small to separate from the 3–4c cell (−3.1, SE 3.0). Section 4.3 adds 116 NBA and 358 NCAAB legs at that width.

### 4.2 Walk-forward: which point between bid and ask is the probability

Rule family: p = ask − θ·(ask − bid), θ in {0, 0.25, 0.5, 0.75, 1}. For each test date, θ is chosen to minimise Brier on all earlier dates; the first five dates are training only. θ = 0.5 is the mid.

The chosen θ was 0.75 on every one of the 12 test dates.

| Forecast, 12 test dates, 10,964 legs | Brier |
|---|---:|
| Raw model | 0.13964 |
| Ask | 0.13799 |
| Production calibrated probability | 0.13730 |
| Walk-forward θ | 0.13600 |
| Mid | **0.13587** |

| Paired Brier difference | Mean | Clustered SE | t (11 df) |
|---|---:|---:|---:|
| Mid − production | −0.00143 | 0.00054 | −2.6 |
| Walk-forward θ − production | −0.00131 | 0.00060 | −2.2 |
| Mid − ask | −0.00212 | 0.00083 | −2.6 |

Where the gain comes from (ask ≥ 0.85, test dates):

| Subset | Legs | Brier, production | Brier, mid | Difference (SE) |
|---|---:|---:|---:|---:|
| Width under 5c | 5,165 | 0.08607 | 0.08607 | +0.00001 (0.00012) |
| Width 5c or more | 322 | 0.15686 | 0.12444 | −0.03242 (0.01256) |

Inside the cap the production probability and the mid are indistinguishable for NBA. The whole advantage of the mid is in the legs the cap is meant to remove. So for NBA the mid is a simpler anchor with no cost, and it is the safe one whenever a leg slips past the width check.

### 4.3 Other sports

Source: `CLA-090_scripts/legs_fl.jsonl` (last pre-tip ask and mid per tracked leg; width inferred as 2 × (ask − mid)); legs with last ask ≥ 0.85. This file holds no rows wider than 7c, and the four NHL legs at 5–7c (all hit) are left out of both tables.

| Sport | Width | Legs | Dates | Hit % | Ask % | Mid % | Hit − ask (SE) | Hit − mid (SE) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | 1–2c | 4,846 | 17 | 90.2 | 90.7 | 90.0 | −0.5 (0.4) | +0.2 (0.4) |
| NBA | 3–4c | 1,091 | 17 | 90.3 | 91.7 | 90.1 | −1.4 (0.8) | +0.2 (0.8) |
| NBA | 5–7c | 116 | 12 | 88.8 | 92.1 | 89.6 | −3.3 (1.5) | −0.8 (1.5) |
| NCAAB | 1–2c | 4,376 | 19 | 91.4 | 92.5 | 91.7 | −1.1 (0.5) | −0.3 (0.5) |
| NCAAB | 3–4c | 2,512 | 19 | 92.0 | 93.4 | 91.7 | −1.4 (0.7) | +0.3 (0.7) |
| NCAAB | 5–7c | 358 | 17 | 91.9 | 93.7 | 91.2 | −1.8 (1.5) | +0.7 (1.5) |
| NHL | 1–2c | 784 | 14 | 89.8 | 89.7 | 89.0 | +0.1 (1.3) | +0.8 (1.3) |
| NHL | 3–4c | 164 | 12 | 89.0 | 91.1 | 89.5 | −2.1 (2.4) | −0.5 (2.4) |

Production probability against the mid, same legs (`CLA-103_scripts/panel_trk.jsonl`):

| Sport | Width | Legs | Hit % | Mid % | Production % | Brier, production | Brier, mid | Mid − production (SE) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | 1–2c | 4,846 | 90.2 | 90.0 | 90.2 | 0.0873 | 0.0874 | +0.00005 (0.00006) |
| NBA | 3–4c | 1,091 | 90.3 | 90.1 | 91.1 | 0.0866 | 0.0866 | 0.00000 (0.00027) |
| NBA | 5c+ | 116 | 88.8 | 89.6 | 91.3 | 0.0983 | 0.0973 | −0.00103 (0.00056) |
| NCAAB | 1–2c | 4,376 | 91.4 | 91.7 | 89.3 | 0.0811 | 0.0759 | **−0.00524 (0.00063)** |
| NCAAB | 3–4c | 2,512 | 92.0 | 91.7 | 90.2 | 0.0755 | 0.0720 | **−0.00353 (0.00051)** |
| NCAAB | 5c+ | 358 | 91.9 | 91.2 | 89.4 | 0.0758 | 0.0730 | −0.00284 (0.00199) |
| NHL | 1–2c | 784 | 89.8 | 89.0 | 90.2 | 0.0917 | 0.0919 | +0.00015 (0.00053) |
| NHL | 3–4c | 164 | 89.0 | 89.5 | 91.2 | 0.0966 | 0.0960 | −0.00065 (0.00111) |

- The half-width bias of the ask is the same in all three sports.
- In NCAAB the production probability is about 2 points too low and loses to the mid by a wide margin at every width.
- NFL, NCAAF and MLB: neither file has rows at ask ≥ 0.85 with both a mid and a production probability, so nothing can be said.

### 4.4 Placed legs

Source: `research/loss_autopsy/legs_all.jsonl`, unique by ticker, side and slate date, settled hit or miss, rows with a recorded width. Only 2,132 of the ledger's 8,440 rows (25%) carry a width.

| Recorded width | Legs | Dates | Sports | Hit % | Ask % | Hit − ask (SE) |
|---|---:|---:|---|---:|---:|---:|
| 1–2c | 1,096 | 7 | NBA 574, NCAAB 261, NHL 258, NFL 3 | 84.9 | 85.4 | −0.6 (1.2) |
| 3–4c | 210 | 7 | NBA 136, NCAAB 61, NHL 12, NFL 1 | 83.3 | 88.1 | −4.8 (2.8) |
| 5–7c | 99 | 4 | NBA 96, NFL 3 | 80.8 | 90.0 | −9.2 (1.5) |
| 8c+ | 5 | 1 | NBA 5 | 100 | 91.4 | not estimable |

By Protected status:

| Series | Width | Legs | Dates | Hit % | Ask % | Mid % (ask − width/2) | Hit − ask | Hit − mid |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Standard | 1–2c | 1,086 | 7 | 84.7 | 85.4 | 84.6 | −0.6 | +0.1 |
| Standard | 3–4c | 158 | 6 | 83.5 | 87.6 | 86.0 | −4.1 | −2.5 |
| Standard | 5c+ | 32 | 3 | 78.1 | 89.1 | 86.3 | −11.0 | −8.2 |
| Protected | 1–2c | 10 | 2 | 100 | 91.0 | 90.1 | +9.0 | +9.9 |
| Protected | 3–4c | 52 | 2 | 82.7 | 89.7 | 87.9 | −7.0 | −5.2 |
| Protected | 5c+ | 72 | 2 | 83.3 | 90.5 | 87.7 | −7.1 | −4.4 |

The Protected rows come from two dates (Dec 21 and Dec 23), so a clustered error cannot be estimated; treated as independent, 72 legs at 83.3% against 90.5% is about 2 SE.

The two tables above hold 104 legs at 5c or more (85 hit, 81.7%; mean ask 90.0%; 72 Protected). Counting every leg that was placed at least once at a recorded width of 5c or more gives 106, all on Dec 17–23: two legs were also placed on another ticket at a tighter recorded width, and the tables represent each leg by one row. Of the 106: 86 hit (81.1%); 91 were YES legs (73 hit, mean ask 90.0%); 74 were in Protected series; 38 of the 104 with a recorded lead time were placed after tip.

Ticket view, Dec 17–23: 17 tickets have any recorded width; 15 of them held at least one leg at 5c or more, 7.7 such legs per ticket on average (116 of 627 ticket-legs). Those legs missed 18.1% of the time (21 of 116) against 11.7% (60 of 511) for the other legs on the same tickets. All 15 tickets had at least one miss (5.4 on average) and none was lost to the wide legs alone. For scale: 7.7 legs all hit with probability 0.199 at 81.1% each and 0.422 at 89.4% each (the tight-quote rate at the same ask), a factor of 2.1.

Timing: the constant `OOS_MAX_SPREAD = 0.04` first appears in commit `ee0e5e7d3` (Dec 25, 2:30 PM PT). Every wide placed leg above predates it. The ledger records no widths at all after Dec 23, so it cannot show the cap at work.

### 4.5 Hit streak over the last 20 games

Claim (prop-projection episode): a player over a line in 18 of his last 20 games goes over 86% of the time next game; 20 of 20, 92%.

Replication on 2026-27 box scores (`CLA-053_scripts/box_rows.jsonl`; fixed rung ladders for points, rebounds, assists, threes; player-games with 20 prior games; 7,326 rung-rows):

| Prior hits of 20 | 14 | 15 | 16 | 17 | 18 | 19 | 20 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rung-rows | 168 | 178 | 221 | 187 | 244 | 237 | 320 |
| Next-game hit % | 67.9 | 77.5 | 81.4 | 78.1 | 88.9 | 92.4 | 96.9 |

Our rates run higher than the podcast's, probably because a fixed ladder includes rungs far below a star's average; the speaker drew his own lines.

Does it add to the Kalshi ask? Legs with at least 15 prior games; "share" is the share of the last 20 in which the leg's own side would have won.

| Side, ask band | Share < 75% | 75–85% | 85–95% | 95–99% | 100% |
|---|---|---|---|---|---|
| YES, 85–93c | −2.1 (4.9), n 90 | +0.6 (2.1), n 292 | −0.3 (1.0), n 576 | +0.6 (1.9), n 91 | −0.4 (2.3), n 143 |
| YES, 93c+ | n 18 (wide quotes) | −1.5 (4.6), n 28 | −2.9 (2.5), n 180 | −2.9 (2.7), n 49 | −0.5 (1.6), n 111 |
| NO, 85–93c | −6.5 (2.6), n 116 | −1.3 (1.6), n 405 | −0.7 (0.8), n 1,099 | −2.1 (2.2), n 187 | −0.1 (2.2), n 253 |
| NO, 93c+ | n 16 (wide quotes) | −0.3 (3.1), n 72 | −3.1 (1.8), n 575 | −0.3 (1.6), n 190 | +0.3 (0.7), n 535 |

Cells show hit − ask in points (SE). There is no gradient. A 20-of-20 YES floor at 93c+ hits 94.6% against a 95.1% ask. The streak is priced. The one consistent pattern is at the bottom: NO legs whose side won under 75% of the last 20 run below their ask (−6.5, SE 2.6, and −2.2 against the mid), which matches the ceiling veto already specified in CLA-053.

### 4.6 Games with many questionable players

Claim (NBA trading episode): skip games with many questionables. Test: number of rotation players (10-game minutes ≥ 15) shown day-to-day 90 minutes before tip, both teams, from `CLA-114_scripts/avail_h.jsonl`, joined to panel legs by game (75 games, 12 dates).

| Side | Day-to-day players in game | Games | Legs | Hit % | Ask % | Hit − ask (SE) | Hit − mid (SE) | Brier, mid |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| YES | 0 | 35 | 1,489 | 79.4 | 82.1 | −2.7 (1.3) | −1.4 (1.3) | 0.1562 |
| YES | 1 | 25 | 1,118 | 83.3 | 82.0 | +1.2 (1.1) | +2.8 (1.2) | 0.1324 |
| YES | 2+ | 15 | 610 | 83.1 | 82.5 | +0.7 (1.6) | +2.3 (1.7) | 0.1329 |
| NO | 0 | 35 | 2,796 | 82.3 | 83.8 | −1.5 (0.9) | −0.1 (0.8) | 0.1342 |
| NO | 1 | 25 | 2,024 | 83.0 | 84.4 | −1.4 (0.8) | 0.0 (0.7) | 0.1287 |
| NO | 2+ | 15 | 1,080 | 85.0 | 84.1 | +0.9 (1.9) | +2.3 (1.9) | 0.1184 |

Legs in games with two or more day-to-day players were not worse; they were slightly better and the mid was better calibrated there. By 90 minutes before tip the price has the uncertainty in it (CLA-114 found Kalshi reprices 10–20 minutes after a status change). CLA-123 found the same on its own panel today (day-to-day teammates: NO legs +0.9, SE 1.2; YES legs +2.4, SE 1.1). Do not build this veto.

### 4.7 Projection benchmarks from the prop-projection episode

One row per player-game from the panel.

| Benchmark quoted in the episode | Episode | Ours | n |
|---|---:|---:|---:|
| Projected about 20 points: share of games within 5 | about 50% | 55.4% | 186 |
| Same: share missing by more than 10 | about 1 in 6 (16.7%) | 16.1% | 186 |
| Average minutes miss | about 4.5 | 4.30 (bias +0.19); last-20 mean alone 4.52 | 1,058 |
| Points miss, model minutes → true minutes | 5.35 → 4.56 (−14.8%) | 5.03 → 4.25 (−15.5%) | 1,078 |
| Starter minutes in games decided by 20+ | about −3 | −4.25 against forecast | 65 |
| Starter minutes in games decided by 5 or fewer | about +2 | +0.87 against forecast | 131 |

Pregame version of the blowout effect (starters, forecast minutes ≥ 28): actual minus forecast minutes is −0.47 at a spread under 5 (252), +0.32 at 5–9.5 (163) and −1.33 at 10 or more (67 starter-games). Too small and too thin to act on; CLA-117 reached the same conclusion with on-floor data.

Width of the raw forecast distribution (standardised miss = (actual − mean) / SD):

| Market | Player-games | SD of standardised miss | Inside ±1 SD (nominal 68%) | Inside ±1.645 SD (nominal 90%) | Below −1.645 SD (nominal 5%) | Above +1.645 SD (nominal 5%) |
|---|---:|---:|---:|---:|---:|---:|
| Points | 1,078 | 0.91 | 74.0% | 95.0% | 0.7% | 4.3% |
| Rebounds | 1,046 | 0.89 | 75.1% | 94.0% | 1.0% | 5.1% |
| Assists | 925 | 0.95 | 71.1% | 93.5% | 0.5% | 5.9% |
| Threes | 921 | 0.95 | 72.3% | 94.0% | 0.0% | 6.0% |

Among players who played, a result more than 1.645 SD below the projection happens in 0–1% of games, not 5%. The raw model's symmetric tail therefore understates YES floors: on YES legs at ask ≥ 0.85 inside 4c the raw model says 86.0% and they hit 89.8% (+3.9, SE 0.7). The price already has this right (hit − ask −0.1, SE 0.8). The left-spike idea from the ladder episode is correct in one respect: the floor risk that remains is not a bad game by an active player, it is the player not finishing or not playing, which is what Protected covers.

### 4.8 Cushion in standard deviations

Claim (Scribd PDF): prefer floors whose projection clears the rung by a large margin relative to the player's own SD. YES legs, ask ≥ 0.85, width under 5c; cushion = (mean − (rung − 0.5)) / SD. No such leg had a cushion of 1.5 or more.

| Cushion | Legs | Hit % | Ask % | Raw model % | Hit − ask (SE) | Hit − model (SE) |
|---|---:|---:|---:|---:|---:|---:|
| Under 1.0 | 822 | 89.1 | 88.0 | 80.5 | +1.1 (1.3) | +8.5 (1.3) |
| 1.0 to 1.5 | 1,089 | 90.4 | 91.5 | 90.1 | −1.1 (0.8) | +0.4 (0.7) |

Larger cushion did not mean a better leg at its price; the difference runs the other way (−2.2 points, about 1.5 SE). FBQ-666 found the same on historical lines. Do not rank on cushion.

### 4.9 Sitting out again soon after a return

Idea FBQ701-008, short-term form. Rotation players (10-game minutes ≥ 15) from `CLA-114_scripts/avail_h.jsonl`; player-games where he played his team's previous game.

| State | Player-games | Dates | Sat | Sit rate | Of the sits, shown "not listed" 90 min before tip |
|---|---:|---:|---:|---:|---:|
| Within 3 games of returning from 3+ missed games | 105 | 26 | 14 | 13.3% | 4 |
| All others | 3,829 | 39 | 276 | 7.2% | 28 |

Difference 6.1 points, independent-sample SE 3.3, z = 1.8. Suggestive, not established. A sit is not a miss, but it voids the leg, which shrinks a Kalshi ticket and breaks a 16-leg Dabble slip. Section 6.4 specifies the shadow flag.

### 4.10 NHL opponent penalty kill for first-unit power-play skaters

Ideas FBQ698-020 and 021. Source: `CLA-120_scripts/kl.jsonl`, written by another worker during this session: 2,136 graded real Kalshi NHL points legs (Dec 3–21, 14 dates) with first-unit power-play status and the opponent's as-of penalty-kill expected goals against per 60. I used the joined legs with width (ask − bid) under 5c: 2,002 legs, of which 1,961 are NO legs. In that file the field `w` is the win flag, not the width. To put YES and NO legs on one scale, "over" means the skater reaches the points rung; the over residual is the over outcome minus the over probability implied by the mid. The penalty-kill cuts are 6.56 and 6.96, the rounded full-sample terciles of a pre-game feature; no outcome enters them.

| Skater | Opponent penalty kill | Legs | Over residual against mid (SE) |
|---|---|---:|---:|
| First unit | tight | 294 | −3.4 (2.4) |
| First unit | middle | 259 | −1.5 (3.4) |
| First unit | leaky | 268 | +1.9 (3.3) |
| Others | tight | 383 | +0.3 (2.7) |
| Others | middle | 394 | −0.9 (1.7) |
| Others | leaky | 404 | 0.0 (2.0) |

Pooled, the direction matches the claim for first-unit skaters (+5.3 points from tight to leaky, about 1.3 SE). By block it does not hold:

| First-unit skaters | Tight | Middle | Leaky |
|---|---|---|---|
| Dec 3–13 (10 dates) | −6.3 (2.2), n 229 | +0.7 (3.5), n 208 | +5.3 (3.6), n 218 |
| Dec 14–21 (4 dates) | +6.6 (3.4), n 65 | −10.7 (6.5), n 51 | −13.2 (4.2), n 50 |

The sign reverses in the second block, the same pattern CLA-120 reported for opponent even-strength defence on these legs. Inside tiers of even-strength defence (CLA-120's cuts, 2.0975 and 2.2126) the penalty-kill gradient is not consistent either (tight tier: −3.3, −8.2, −2.9; leaky tier: −6.1, +3.4, +6.5). Closed; re-open only with a full season of legs.

### 4.11 NFL depth of target and the choice between receptions and yardage floors

Idea FBQ698-008 says a receiver whose target share exceeds his air-yard share is a short-area volume player, which should favour receptions floors over yardage floors. The exact share difference needs team air yards; as a proxy I used the player's prior average depth of target, already on `CLA-118_scripts/j.jsonl` (walk-forward rung probabilities for 2022–2026, written by another worker today). Rows are floor rungs with model probability ≥ 0.80; terciles of depth of target are cut within position (wide receivers at 9.6 and 12.2 yards, tight ends at 5.8 and 7.4); residual = hit − model probability; errors are clustered by week (82–88 weeks). There are no receiving prices on disk, so this is a test against the model, not the market.

| Market | Position | Short | Middle | Deep |
|---|---|---|---|---|
| Receptions floors | WR | +0.2 (0.8), n 2,314 | −0.9 (0.9), n 2,016 | −0.3 (1.2), n 1,087 |
| Receptions floors | TE | +0.6 (1.6), n 488 | +0.7 (1.5), n 606 | −1.2 (1.8), n 443 |
| Yardage floors | WR | +0.2 (0.8), n 2,011 | −0.4 (0.8), n 2,313 | 0.0 (0.8), n 1,787 |
| Yardage floors | TE | +2.5 (2.0), n 258 | +5.7 (1.6), n 374 | −0.1 (2.0), n 358 |

For wide receivers every cell is within 1 point of zero: the model's floors are calibrated across depth of target, and short-area receivers show neither an advantage on receptions floors nor a deficit on yardage floors. One tight-end cell stands out (middle depth, yardage floors, +5.7), but it is the middle tercile, not an end, so it does not support the idea; it is noted for whoever next refits the tight-end yardage model. The exact share-difference feature stays untested and low priority (6.6).

### 4.12 Reliability of the mid by probability band (added on the re-run)

Sections 4.1–4.3 group legs by width. This table groups them by the probability the rule in 6.1 would rank on: the mid of a quote inside the cap, for legs whose mid is 80c or more. NBA rows come from the CLA-053 panel (width under 5c); NCAAB and NHL rows from the CLA-103 panel (inferred width 4c or less). It was one pass over 17 cells and no cell is left out. Errors are clustered by date.

| Sport | Mid band | Legs | Dates | Mid % | Production % | Hit % | Hit − mid (SE) | Hit − production (SE) | Brier, mid | Brier, production |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 80–85c | 2,147 | 17 | 82.4 | 82.8 | 80.5 | −2.0 (0.9) | −2.3 (0.9) | 0.1572 | 0.1573 |
| NBA | 85–88c | 1,494 | 17 | 86.4 | 86.8 | 88.4 | +2.0 (1.0) | +1.7 (1.0) | 0.1027 | 0.1027 |
| NBA | 88–91c | 1,629 | 17 | 89.3 | 89.7 | 90.2 | +0.9 (0.6) | +0.6 (0.6) | 0.0881 | 0.0878 |
| NBA | 91–94c | 1,419 | 17 | 92.3 | 92.7 | 92.3 | 0.0 (0.7) | −0.4 (0.8) | 0.0709 | 0.0708 |
| NBA | 94–97c | 958 | 17 | 95.2 | 95.6 | 94.8 | −0.4 (0.7) | −0.8 (0.7) | 0.0493 | 0.0493 |
| NBA | 97c+ | 202 | 17 | 97.4 | 97.8 | 97.0 | −0.3 (1.0) | −0.7 (1.0) | 0.0288 | 0.0289 |
| NCAAB | 80–85c | 1,340 | 19 | 82.4 | 82.5 | 81.9 | −0.5 (0.9) | −0.5 (1.1) | 0.1477 | 0.1537 |
| NCAAB | 85–88c | 1,099 | 19 | 86.3 | 84.9 | 85.4 | −0.9 (0.9) | +0.5 (0.9) | 0.1249 | 0.1318 |
| NCAAB | 88–91c | 1,295 | 19 | 89.3 | 87.5 | 89.2 | −0.2 (0.7) | +1.7 (0.7) | 0.0965 | 0.1019 |
| NCAAB | 91–94c | 1,570 | 18 | 92.2 | 90.1 | 92.3 | +0.1 (0.7) | +2.2 (0.8) | 0.0710 | 0.0744 |
| NCAAB | 94–97c | 1,467 | 19 | 95.3 | 92.4 | 95.4 | +0.1 (0.6) | +2.9 (0.5) | 0.0439 | 0.0489 |
| NCAAB | 97c+ | 1,058 | 19 | 97.5 | 94.7 | 97.8 | +0.3 (0.6) | +3.1 (0.6) | 0.0213 | 0.0247 |
| NHL | 80–85c | 357 | 14 | 82.6 | 84.6 | 89.4 | +6.8 (1.9) | +4.8 (1.9) | 0.0999 | 0.0976 |
| NHL | 85–88c | 264 | 14 | 86.4 | 88.0 | 87.1 | +0.7 (2.5) | −0.9 (2.5) | 0.1124 | 0.1129 |
| NHL | 88–91c | 287 | 14 | 89.4 | 90.7 | 90.9 | +1.6 (1.6) | +0.2 (1.6) | 0.0819 | 0.0816 |
| NHL | 91–94c | 241 | 13 | 92.2 | 93.2 | 90.0 | −2.2 (2.0) | −3.1 (2.0) | 0.0898 | 0.0902 |
| NHL | 94–97c | 60 | 13 | 94.5 | 95.0 | 93.3 | −1.2 (3.2) | −1.7 (3.2) | 0.0624 | 0.0627 |

Reading:

- **NBA.** From 88c up the mid is within 1 point of the hit rate in every band. The two largest gaps (−2.0 at 80–85c, +2.0 at 85–88c) sit in neighbouring bands with opposite signs and are each about 2 SE, which 17 cells produce by chance. The production probability scores the same Brier as the mid in every band. The raw model (not shown) is 2.4–4.1 points below the mid in every band.
- **NCAAB.** The mid is within 1 point and 1 SE of the hit rate in all six bands. The production probability is 1.7–3.1 points too low from 88c up and has the worse Brier in every band.
- **NHL.** Four of five bands are within 2.2 points. The 80–85c band hit 89.4% against a mid of 82.6% (+6.8, SE 1.9). That is one cell of 17 at 3.6 SE with 14 date clusters. I report it and do not act on it; it is worth one look by the NHL owner when more dates exist.
- This table is the baseline for the reliability check required in 6.2.

---

## 5. Ranking of the unimplemented ideas

Score = evidence on our own data × legs affected per slate × ease. "Evidence" is graded only on tests against real prices.

| Rank | Idea | Evidence | Legs affected | Effort | Decision |
|---:|---|---|---|---|---|
| 1 | Fail closed on a missing bid; log quote class for every candidate | strong for the cap itself (4.1, 4.4); the gap is a code-path fact in two files (gate line 1327 comment: "when bid or mid is supplied"; placer docstring: "Legs without the field are not judged here") | unknown until logged; 75% of ledger rows have no width | hours | specify now (6.1) |
| 2 | Rank on the mid, not the ask-anchored probability | strong in NCAAB (−0.0052 Brier, 8 SE); neutral in NBA and NHL inside the cap; large outside it | every leg | hours | shadow, then switch (6.2) |
| 3 | Protected twin anchor and different-player rule for wide Protected books | moderate: 124 Protected legs at 3c+ hit 83.1% against asks near 90%; two dates | every Protected YES leg | a day | shadow (6.3) |
| 4 | Recent-return availability flag | weak: 13.3% against 7.2%, z = 1.8 | a few players per slate | hours | shadow tie-break (6.4) |
| 5 | NFL Week 18 incentive ledger | exact thresholds: none possible before the slate, 20–40 players a year. Round-number proxy: tested in FBQ-745, no gain | one slate a season | manual table | context log only (6.5) |
| 6 | NBA pick-ownership regime | none; not relevant before February | late-season NBA | manual table | park (6.7) |
| 7 | Bowl opt-out count | owned by CLA-062 | current bowl slate | — | no new work |
| 8 | MLB ideas | none; off-season | — | — | park to Opening Day 2027 |

**Do not build** (tested against real prices, no signal): last-20 hit streak as a positive filter, questionable-count game veto, cushion ranking, pregame blowout minutes haircut, NHL penalty-kill matchup for first-unit skaters (unstable sign), and any further mean-projection rework aimed at Kalshi legs. Tested against the model only, also no signal: depth of target as a receptions-versus-yardage selector.

---

## 6. Specifications

Common rules for every item: research and shadow only; no stake changes (a shadow row risks $0; if an item is promoted it changes which legs are chosen, not the dollars per ticket); every Kalshi parlay keeps Protected Picks enabled; `*PROT` stays on every YES player prop; Dabble slips stay at exactly 16 legs; when a leg is rejected the replacement is a **different player at the same rung class**, never a tighter rung on the same player, and the same applies when a ceiling rung is at its exposure cap.

### 6.1 Quote-quality rule (rank 1)

**Feature definitions** (selected side, dollars per $1 contract):

| Feature | Definition |
|---|---|
| `bid`, `ask` | best bid and ask for the side bought. For a NO leg from a YES book: NO ask = 1 − YES bid, NO bid = 1 − YES ask |
| `width_c` | round((ask − bid) × 100) |
| `quote_class` | `tight` ≤ 2c; `ok` 3–4c; `wide` 5–7c; `wrapper` ≥ 8c; `unknown` if bid or ask is missing; `bad` unless 0 < bid ≤ ask < 1 |
| `p_rank` | (bid + ask) / 2; null for `unknown` and `bad` |
| `prod_minus_rank` | production calibrated probability − `p_rank` |

**Thresholds.** 4c is the existing cap and stays. 8c marks the class where the ask failed by 31 points. The 5–7c class under-hit its ask by 3.1 (NBA panel), 3.3 (NBA tracked), 1.8 (NCAAB) and 9.2 (placed) points; it stays blocked.

**Rule.**

```
for leg in candidate_legs:
    q = quote_class(leg.bid, leg.ask)
    if q in ("tight", "ok"):
        leg.p_rank = mid(leg)                 # used for ranking and ticket probability
        keep(leg)
    elif q == "unknown":
        reject(leg, "oos_missing_bid")        # NEW: today this path is not checked
    else:                                     # wide, wrapper, bad
        reject(leg, "oos_spread_exceeds_4c")  # existing behaviour
    if rejected(leg):
        repl = best_candidate(same sport, same market family, same rung class,
                              player != leg.player, quote_class in ("tight", "ok"),
                              exposure_cap_ok)
        # never: same player at a tighter rung
```

Where it would go, for whoever implements it (I changed nothing): `research/live_snipe/preplacement_gate.py`, function `_oos_hard_leg_checks` (lines 1136–1160) and the pre-check block at lines 1327–1341, as the file stood at the time of this report. Both test width only inside `if bid is not None` / `elif mid is not None`.

Read again on the re-run (gate unchanged: 4,060 lines, last commit `093b45bf6`):

- `_oos_hard_leg_checks` returns without a failure when the ask is missing, and records no failure when bid, `mid` and `spread` are all missing. The pre-check block does fail a missing ask (`oos_calibration_missing_ask`) but not a missing bid.
- The placer has its own check: `check_leg_status_and_spread` in `scripts/place_combo.py` (lines 1428–1452; last commit `6773dda26`, Dec 26 6:13 PM PT). Its cap is 10c (`MAX_LEG_SPREAD`), not 4c, and its docstring says legs without the field are not judged.
- The pre-bet audit (`research/preflight/prebet_audit.py`) reads the bid only for its 99c maker check. I found no missing-bid rule there.
- **The two files read a bare `bid` field differently on NO legs.** The gate's `leg_side_bid` (line 930) takes `side_bid`, `bid`, `market_bid` or `best_bid` as the selected-side bid without looking at the side. The placer ignores a bare `bid` on a NO leg because it treats that field as the YES bid. If a NO leg ever reaches the gate carrying the YES bid in `bid`, the gate computes a width of 86c for a 93c NO ask and blocks it: a false block, not a false pass. Whoever implements the missing-bid rule should write `side_bid` in one place and have both checks read only that field.

I did not trace what each caller attaches to a leg, so whether a leg with no bid reaches these checks in practice is still open. The shadow log below answers it.

**Prototype:** `CLA-125_scripts/cla125_quote_quality.py` (`quote_class`, `anchor_probability`, `evaluate_leg`, eight test vectors). Not executed. Its `bid` and `ask` inputs must already be selected-side values; raw YES-book values go in `yes_bid` and `yes_ask`.

**Shadow output schema** — one JSON line per candidate leg per audit, appended to `research/shadow/cla125_quote_quality.jsonl`:

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla125.quote_quality.v1` |
| `audit_ts` | ISO 8601, PT | when the quote was read; must be before placement and before tip unless `live` is true |
| `slate_date` | date | ET slate date |
| `ticket_tag` | string or null | ticket the leg was a candidate for |
| `ticker`, `side`, `sport` | string | leg identity |
| `is_prot` | bool | Protected series |
| `live` | bool | quote read after tip |
| `bid`, `ask` | number or null | selected side |
| `width_c` | int or null | |
| `quote_class` | enum | tight, ok, wide, wrapper, unknown, bad |
| `twin_ticker`, `twin_bid`, `twin_ask`, `twin_class` | | standard twin of a Protected leg (6.3) |
| `p_prod` | number or null | production calibrated probability at audit |
| `p_model` | number or null | raw model probability |
| `p_rank` | number or null | mid, or twin anchor |
| `anchor_src` | enum | own_mid, std_twin_mid, max_own_twin |
| `action` | enum | pass, block_width, block_missing_bid, shadow_only_prot_twin |
| `placed` | bool | whether the live system placed the leg |
| `replacement_ticker` | string or null | what the rule would have used instead |
| `result` | 0, 1, null | filled by grading; null for void |
| `void_reason` | string or null | DNP, Protected refund, cancelled |

**Promotion criteria for the missing-bid block** (pre-registered; this is a safety rule, so the bar is operational, not statistical):

1. Seven consecutive slates of shadow rows with no schema errors.
2. Share of final-ticket legs with `quote_class = unknown`. If under 5%, promote the block. If over 20%, the fault is upstream (the quote snapshot is not carrying the bid) and the fix belongs there first.
3. On every shadow slate the builder can still fill each Kalshi ticket and each 16-leg Dabble slip from `tight` and `ok` legs using different-player replacements. If it cannot on more than one slate in seven, report the shortfall by market family before promoting.

**Kill rule:** none for the cap itself. Re-open the 4c threshold only if, after 30 dates, legs at 5–7c show hit − mid above −1 point with a clustered upper bound above zero in every sport.

### 6.2 Mid as the ranking probability (rank 2)

**Definition.** `p_rank` = mid of the selected-side quote at audit time. The raw model and the production calibrated probability remain logged and may veto; they do not raise a leg above its mid.

**Evidence to date:** section 4.2 and 4.3. CLA-123, run in parallel today on the same tracked legs, reports the same ordering inside placed tickets: within-ticket concordance 0.593 for the fresh mid, 0.568 for the placement ask and 0.544 for the calibrated model.

**Walk-forward test (shadow rows from 6.1, no fitting):** per sport, per slate date, Brier and log loss of `p_rank` and `p_prod` on graded legs with `quote_class` in (tight, ok); paired difference with date-clustered CR1 error; hit rate and mean forecast by decile for calibration.

**Promotion criteria:**

| Sport | Rule |
|---|---|
| NCAAB | at least 15 new dates and 5,000 graded legs; Brier(mid) − Brier(production) below zero with the clustered 95% upper bound below zero. The existing 19 dates already meet this; the new dates are a confirmation, not a search |
| NBA, NHL | non-inferiority: upper 95% bound of Brier(mid) − Brier(production) below +0.0002 over at least 15 new dates |
| NFL, NCAAF, MLB | no rule until at least 15 dates and 1,000 graded legs with a mid exist; until then use the mid by default, since nothing supports the alternative |

**Kill rule:** revert in a sport if over any 15-date window the mid is worse than the production probability with the clustered lower bound above zero.

**Dabble.** Dabble has no order book. Where a Dabble leg has a Kalshi twin, anchor on the twin's mid only if the twin's `quote_class` is tight or ok; otherwise use the sharp-book de-vigged probability (CLA-111), and if neither exists mark the leg unanchored and prefer a different player. Three unanchored legs each overstated by 7 points (0.90 believed, 0.83 true) cut a slip's survival to 78% of what was believed.

### 6.3 Protected twin anchor (rank 3)

**Problem.** Protected YES legs are mandatory, their books are wider (54% of placed Protected legs with a recorded width were over 4c), and wide Protected legs hit 4–5 points under their own mid on the two dates we have. CLA-123 separately measured the Protected ask at 1.2c above the standard sibling's on average, and placed YES props (Protected and standard alike) at about 2 points under the fresh mid.

**Definitions.**

| Feature | Definition |
|---|---|
| `twin_ticker` | the same contract in the standard series: strip `PROT` from the series prefix (`KXNBAREBPROT-…` → `KXNBAREB-…`) |
| `p_twin` | mid of the twin's selected-side quote, only if the twin is tight or ok |
| `p_rank` (Protected YES) | max(own mid, `p_twin`) when both books are tight or ok; `p_twin` when only the twin is; null otherwise |

A Protected leg pays in every state the standard leg pays, so its probability cannot be below the twin's; the max enforces that.

**Operating rule now (no code change needed):** when the wanted player's Protected quote is over the cap, choose a different player whose Protected quote is inside it. Do not drop Protected and do not move to a tighter rung.

**Shadow test:** log both books for every Protected YES candidate (`action = shadow_only_prot_twin` when the own book is over the cap and the twin is usable). After grading compare three forecasts on those legs: own ask, own mid, `p_twin`.

**Promotion criteria for allowing a Protected leg up to 7c wide when its twin is inside the cap:** at least 15 dates and 300 graded Protected YES legs in that class; hit − `p_twin` between −2 and +2 points with the clustered 95% interval inside ±4; Brier(`p_twin`) below Brier(own mid) with the upper bound below zero. Until all three hold, the 4c cap applies to Protected books unchanged.

**Kill rule:** if hit − `p_twin` is below −3 points with the upper bound below zero, the twin does not rescue wide Protected books; close the question and keep the cap.

### 6.4 Recent-return availability flag (rank 4)

**Feature.** `recent_return` = 1 if, in the player's last three games played, any was his first game after missing three or more consecutive team games. Inputs: team schedule and box minutes before the leg's game (the construction used in CLA-058 `pg2.jsonl`).

**Use in shadow:** tie-break only. Between two candidates of the same rung class and `p_rank` within 1 point, prefer the one with `recent_return = 0`. For Dabble 16-leg slips log how many legs carry the flag.

**Test:** outcome = void by DNP. Compare void rates by flag with date-clustered errors; separately check hit − mid on flagged legs that did play (FBQ-717 says the minutes ramp is priced, so the expectation is zero).

**Promotion:** at least 400 flagged player-games (about four times today's 105) with the sit-rate difference at or above 4 points and a clustered lower bound above zero. **Kill:** difference under 2 points at 400.

### 6.4b NHL opponent penalty kill × power-play share (closed)

**Status:** tested in 4.10 after this design was written, using first-unit status in place of `pp_share`; the sign reversed between date blocks, so the idea is closed. The design is kept only so that a re-test after a full season uses the same definitions.

**Features** (all from games before the leg's game; sources `CLA-068_scripts/games.jsonl` for team power-play seconds and player power-play points, `feat.jsonl` for prior power-play time):

| Feature | Definition |
|---|---|
| `pp_share` | player power-play time ÷ team power-play time over the team's prior 10 games |
| `opp_pk_ga60` | power-play goals the opponent allowed per 60 minutes short-handed over its prior 15 games, shrunk toward the league rate with 30 minutes of pseudo-time |
| `x_pk` | `pp_share` × (`opp_pk_ga60` − league rate) ÷ league rate |

**Legs:** Kalshi NHL points 1+ YES with `p_rank` ≥ 0.80 and quote class tight or ok.

**Model and test:** logit P(hit) = a + b·logit(`p_rank`) + c·`x_pk`, expanding-window fit by date, date-clustered errors; report hit rate and mean `p_rank` by tercile of `x_pk`, Brier and log loss with and without the term.

**Promotion:** c above zero with the clustered 95% interval excluding zero on out-of-fold dates, Brier gain at least 0.0005, and the top tercile hitting at least 3 points above its mid. **Power:** detecting a 5-point difference between two arms near an 88% base rate needs about 1,130 legs per arm at a design effect of 1.7 (3 points: about 3,130). The tracked panel holds 952 NHL legs at 85c+ over 14 dates in total, so this needs roughly a full season of logging. **Kill:** top-minus-bottom tercile under 2 points at 1,000 legs per arm.

### 6.5 NFL Week 18 incentive ledger (rank 5)

History cannot test the exact claim: no threshold table exists locally and each season supplies 20–40 players. The nearest test that needs no table, how close a player's season total is to a round number from Week 15 on, was run in FBQ-745 on two test seasons (1,097–2,437 rows per market) and did not beat the market close (section 2.2). Thirty legs at an 85% base rate have a standard error of 6.5 points, so the idea cannot be certified in one season. Treat it as logged context.

**Ledger** (`research/shadow/cla125_nfl_incentives_2026.csv`, entered by hand from public reporting before the slate, each row with a source and capture time):

`player, team, stat, threshold, season_to_date, needed, bonus_usd, team_state, source_url, captured_at_pt`

`team_state` ∈ {must_win, seed_locked, eliminated, playing_for_seed}.

**Features:** `need_ratio` = `needed` ÷ the player's mean of that stat over his last four games; `reachable` = 0 < `need_ratio` ≤ 1.25.

**Shadow log:** for each reachable row, the Kalshi YES rung at or just below `needed`, its quote class and mid, and the result. Also log every starter on a `seed_locked` or `eliminated` team as a rest-risk row (FBQ-702 found those flags priced; the log is for the post-mortem, not a signal).

**Rule:** no automatic boost and no veto exemption. **Review:** after the slate, hit rate against mid for reachable rows, reported with its exact binomial interval.

### 6.6 NFL air-yard share minus target share (low priority)

**Status:** a proxy (player depth of target) was tested in 4.11 against the model and showed nothing for wide receivers. The exact feature below is still untested; given the proxy result and FBQ-659, do not prioritise it.

Marked not testable in FBQ698-008, but `data/raw/nfl_week_2020..2025.csv` and the 2026 backfill carry targets and air yards per player-week.

| Feature | Definition |
|---|---|
| `tgt_share_4` | player targets ÷ team targets, prior 4 games |
| `air_share_4` | player air yards ÷ team air yards, prior 4 games |
| `short_area` | `tgt_share_4` − `air_share_4` |

**Hypothesis:** at equal model probability, high `short_area` players hit receptions floors more often and yardage floors less often.

**Test:** on `CLA-081_scripts/preds.jsonl` (walk-forward rung probabilities 2022–2026), join `short_area`; for receptions and receiving-yards floor rungs with model probability ≥ 0.80, regress hit on logit(model probability) and `short_area` with week-clustered errors, fit on seasons before the test season.

**Caveats:** there are almost no NFL receiving prices on disk (alternates exist for 20 games), so this is a test against the model, not the market; and FBQ-659's depth-of-target conditioning was NO EDGE. **Promotion to a shadow tie-break:** coefficient of the expected sign in each of the last three test seasons and a pooled week-clustered interval excluding zero. **Kill:** sign flips in any season.

### 6.7 Parked

- **NBA pick ownership after the deadline (FBQ702-020).** Needs a 30-row table (team, owns own first-round pick, protection). Not relevant before February 2027. When built, test starter minutes and YES floors for lottery-position teams against the mid.
- **Bowl opt-outs.** CLA-062 owns the who-sat labels and the specification.
- **MLB.** No legs until Opening Day 2027; CLA-063 and CLA-070 hold the pre-builds.
- **NBA ball-screen coverage.** Requires play-type tracking that is not on disk.

---

## 7. Test protocol used and required

1. Features use only information stamped before the leg's game, and quotes read before tip unless the row is marked live.
2. Splits are chronological. The only fitted quantity in this report (θ in 4.2) was chosen on earlier dates for each test date.
3. Every table reports sample size; errors are clustered by slate date; hit rate, mean forecast and Brier are reported together.
4. A feature is judged against the price (hit − mid, or a coefficient next to logit of the mid), not against the raw model.
5. Any future claim that a challenger beats the market-close baseline in the Freebuff scripts must first pass a gradient check on that baseline (the Student-t fitter fault recorded in CLA-032).
6. About twenty subgroup looks were taken in section 4. The width result is 5 SE in its main cell and holds in two halves and on both sides, with the half-width bias repeated in three sports; the smaller results (4.6, 4.8, 4.9, 4.10, 4.11) would not survive a multiplicity correction and are reported as nulls or leads.

---

## 8. Limits of this report

- **NBA dominates.** The width, streak, questionable and cushion tests are NBA. The half-width result extends to NCAAB and NHL, one test uses NHL legs and one uses NFL model rows; nothing is measured against prices for NFL, NCAAF or MLB. The 8c-plus failure of the ask is measured in NBA only, because the other panels hold no quotes that wide.
- **Tracked, not placed.** Sections 4.1–4.3 and 4.5–4.8 use tracked legs at the last pre-tip quote. Placement happens earlier and through combo quotes; section 4.4 is the only placed-leg evidence and only a quarter of its rows carry a width.
- **Protected evidence is two dates.** The −7 point result for Protected legs is a lead.
- **Missing-bid path.** I read the two width blocks in the gate and searched the file for a missing-bid failure and found none. I did not trace every caller, so a caller may always supply a bid. The shadow log in 6.1 settles it.
- **The gate file changes during the day.** Line numbers refer to `research/live_snipe/preplacement_gate.py` at 4,060 lines, last commit `093b45bf6` (Dec 26, 5:50 PM PT), with no uncommitted changes when checked at the end of this session.
- **Raw corpora not re-read.** Counts and claims come from the extraction ledgers. Speaker claims are quoted from auto-captions via the Dec 25 summary and are the speakers' own, not verified facts.
- **Prototype not run.** The interpreter was refused again on the re-run. I traced the eight vectors and the two ticker checks through the code by hand a second time and they agree, but the module still needs one execution before use.
- **Coverage gaps carried forward.** Scribd batch 8 was screened by title with 32 of 139 chunks opened (2.6); that is weaker than the item-by-item extraction batches 1–7 received. The poker and decision-science podcast batch and the same-game correlation study still have no result file.
- **What the re-run did and did not check.** Re-executed and matched: every table in 4.1–4.9, the ledger counts in 2.2, and the file state behind the line numbers. Re-executed and replaced with reproducible values: 4.10 and 4.11. Not re-derived: the blocker grouping in 2.4 and the Scribd item statuses in 2.5, which rest on the first run's reading of the ledgers. FBQ-745's numbers are quoted from its own report and were not recomputed.

---

## 9. Files

| File | Content |
|---|---|
| `research/claude_architect/reports/cla-125_podcast_and_scribd_alpha_unimplemented_high_signal_ideas_for.md` | this report |
| `research/claude_architect/reports/CLA-125_scripts/README.md` | the `jq` programs behind sections 4.1–4.12 and the batch 8 screen, with inputs and the re-run log |
| `research/claude_architect/reports/CLA-125_scripts/cla125_quote_quality.py` | prototype for 6.1–6.3, not executed |

Inputs reused from earlier briefs: `CLA-053_scripts/nba_panel_box.jsonl`, `CLA-053_scripts/box_rows.jsonl`, `CLA-090_scripts/legs_fl.jsonl`, `CLA-103_scripts/panel_trk.jsonl`, `CLA-114_scripts/avail_h.jsonl`, `CLA-118_scripts/j.jsonl`, `CLA-120_scripts/kl.jsonl`, `research/loss_autopsy/legs_all.jsonl`.
