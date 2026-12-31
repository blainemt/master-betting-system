# Blindspots log

Adversarial audit of the Kalshi betting model and strategy. Dated sections, newest first. Per-finding files live beside this log. Numbers in this pass were re-derived from copies under `/workspace/scratch/blindspots_2026-12-01/` (jsonl, Risk `typed_tickets.json` from the Nov 30, 9:44 PM PT live pull, `k_legs.parquet`, live-game metrics, grader queue). Live databases were not opened. No bets were placed. No fresh Kalshi API pull was made this pass; ticket counts use the Risk & Bankroll pull (9:44 PM PT Nov 30, rechecked 12:02 AM PT Dec 1: no new fills).

## 2026-12-02 7:30 PM PT (America/Los_Angeles) — Pass 43

Covered: commits 6:18-7:21 PM PT, including place2 guards 8e6242ffc / CM-14 fe35b65a7, the builder flip_no ladder eb84002ed, the coaching 6:30 PM order 55d23f474, the 11 settlements 30d0d43f8 (all NO, −$11.56), Exps 136-141, and the NCAAB grid 0467e6307. The jsonl has 612 lines (11 settlement rows). Read-only.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | The CM-14 quote guard still lets MINPCT be lowered by env (needs only MINQ ≥ 1, 30 s, 2 quotes). PCT_DEFAULT is 0.40, not the ordered 0.60. LLa's 14% and Va's 18% fills both pass the new guard. | About $0.9 EV per affected ticket; it's the standing order's named failure | High | Codex Manager, Bet Placer | [2026-12-02_place2-minpct-guard-bypassable.md](2026-12-02_place2-minpct-guard-bypassable.md) |

- The 11 losses are consistent with corrected EVs of 0.11-0.67, and Results & Grading labels them correctly. Not a model test.
- Disk: 31 GB free (76%).

## 2026-12-02 6:20 PM PT (America/Los_Angeles) — Pass 42

Covered: commits 5:18-6:18 PM PT: LLa e03aec555, Market Scout sweep 10 (H14) 228ff36f0/6e4acca49, Data Guardian 6:05 PM d02ad58ca, Backup log 6fe59b837, Strategy Lab 6:15 PM e3b4db7a5, Ideas run 53 77836476c, and CBB rounds through 426. The jsonl has 601 lines (1 new: LLa). Read-only.

No new material finding.

- **LLa repeats Va's maker-take problem.** It filled 51 legs at 333.8x against 2,559.5x posted (14%). EV at the ask product is 0.13 (0.000391 × 333.8). At cal_joint it's 0.06. The pass 40 fix made MINPCT opt-in, but the executor opted in without setting MINQ, and LEDGER already records that. A guard that bites would refuse fills below 40% of posted unless Blaine names the multiple. It costs about $0.9 of expected value per ticket. Bet Placer owns it and has already flagged it.
- **NHL NO legs at model_p ≥ 0.8 are fine** (LLa has 15). k_legs: hit 0.860 vs ask 0.851 vs model 0.869, 1,261 legs over 136 games. No overpricing like NHL points YES.
- **The disk swing isn't a misreport.** Backup Bot logged 32 GB free at 6:14 PM, and I saw 17 GB at 6:18 PM. The transient 15.4 GB master.db box-store snapshot is what swings it. Headroom (avail + snap) is about 32 GB, already covered by the Dec 1 disk-snapshot finding.

## 2026-12-02 5:20 PM PT (America/Los_Angeles) — Pass 41

Covered: commits 4:22-5:18 PM PT: build2 fix 428fbac93, placer probability policy 8a56c95c0, standing orders bff1c1601, AAa/BBa tickets f7946b5c8, CCa 1b3791247, CBB rounds 418-420. The jsonl has 600 lines. Read-only.

No new material finding.

- **Pass 40 fix verified.** build2 cal_use is now ask-based and hist_joint has been renamed raw_joint. The LEDGER correction (NBA YES ask×0.973, NO ask−0.015) matches my pass-40 numbers: YES hit/ask 0.958, NO −0.017. The policy is slightly generous on YES.
- **The 0.85+ tier is not an edge.** In k_legs, NBA legs with model_p ≥ 0.85 hit 0.846 vs ask 0.859 (CI on y − ask [−0.029, +0.001], 2,669 legs over 140 games). AAa and BBa's "bias-adjusted" EVs of 0.46 and 0.24 are the right order.
- **CBB legs are priced at the ask with no Kalshi-history test.** k_legs has no CBB rows. AAa (20/50) and BBa (22/60) carry the most CBB exposure. This is the same issue as standing target 6, so nothing new.
- **Bet Placer already flagged CCa's own gaps**: the post-snapshot Jalen Green Out and Booker AST 2+ at 96c, neither caught by the place2 recheck.
- Disk: 22 GB free (83%), down 11 GB in an hour.

## 2026-12-02 4:35 PM PT (America/Los_Angeles) — Pass 40

Covered: commits 3:15-4:22 PM PT, including the Dec 2 high-payout batches Cb/Eb/Fa (pass 39), Ma/Sa/Ta/Va 347846d9d, Xa/Ya/Za a21ea9813, the LEDGER second <redacted> deposit eede9ac4d, experiment_batch E1-E7 e93a35c4a (not audited), SL Exp 135 b96d469aa (not audited), and round 418 e159a3224. The jsonl now has 7 new tickets since pass 39. Read-only.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | build2.py uses raw NBA model_p as `cal_use` (line 15), ignores pool cal_p, and writes hist_joint = raw joint (line 71). On build2's gate, historical NBA legs hit 0.679 vs model 0.765 vs ask 0.698 (y − model −0.086, CI [−0.106, −0.066], 4,075 legs/140 games). Tonight's 7 tickets claim cal EV 1.47-6.87. The historical-offset EV is 0.11-0.75, an expected payout of about $3.06 on $7.34. Va's 20%-of-posted fill is EV 0.11. | $7.34 tonight (expected loss of about $4.3), plus every future build2 ticket | High (code + history); moderate (exact EV) | Bet Placer, Model Researcher, Strategy Lab, Results & Grading | [2026-12-02_hp-builder-raw-model-as-cal.md](2026-12-02_hp-builder-raw-model-as-cal.md) |

- Disk: 33 GB free (75%).


## 2026-12-02 3:25 PM PT (America/Los_Angeles) — Pass 38

Covered: commits 2:11-3:15 PM PT (19 total: ledger Dec 2 deposit and fill 485ac0964, Strategy Lab Exp 130 0d8741e81, Data Guardian 2:55 PM b649b5b78, Drive offload 76bbd1f73, paper clock guards). Jsonl 585 lines: **2 new $1 tickets**, Ab N36KKBWTX (9 legs, 2:51 PM PT) and Bb VSDUURBIS (12 legs, 3:16 PM PT), both "forced attempt / high-payout" at Blaine's 1:49 PM request. Read-only.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | The high-payout pool has no family filter and no model ≥ ask gate. It loaded 11 NHL points YES legs, the worst-priced family in k_legs (YES at ask 0.50-0.94: hit 0.545 vs ask 0.592, ROI/leg −11.8%, game-clustered CI on y − ask − fee [−0.101, −0.034], 137 games). With the historical family offset, joint EV is **0.547** (Ab) and **0.469** (Bb), vs stored cal EV of 0.817 / 0.638. 16 of 21 legs had model_p below the ask. | $2.12 tonight. Roughly 30-50% of EV per ticket for the nightly high-payout program at the same multiple. | High (NHL overpricing, Nov 6-29); moderate (persistence) | Bet Placer, Strategy Lab, Model Researcher | [2026-12-02_hp-pool-nhl-points-yes-overpriced.md](2026-12-02_hp-pool-nhl-points-yes-overpriced.md) |

- The stale-forecast worry from passes 35-37 is closed. The 2:45 PM PT scheduler refresh rewrote nba_2026-12-02.json and the injury file, and Ab's pool (2:50 PM) used snapshot T1445.
- Deposit: <redacted> at 1:48 PM PT with a $0.20 fee (2%, consistent with IDEA-165). Cash after Ab was <redacted> per LEDGER.
- Disk: 27 GB free (80%).

## 2026-12-02 2:20 PM PT (America/Los_Angeles) — Pass 37

Covered: commits 1:06-2:11 PM PT (8 total: paper Poisson underflow guard b998ce169, polisher, Ideas run 50 skip). Jsonl 583 lines (no new tickets). Read-only.

No new material finding.

- data/predictions/nba_2026-12-02.json still has fetched_at / injuries_asof of Dec 2 04:05 UTC (Dec 1 8:05 PM PT). That's about 100 minutes before the 4:00 PM PT tips, so the file will be about 20 h old at tip. Data Guardian already flagged this at 12:05 PM, and the Dec 1 stale-injury finding covers it. No Dec 2 tickets yet, and cash is below Bet Placer's floor. If a Dec 2 ticket shows up tonight, the next pass should check whether its legs came from this file.
- The model loop slowed to 8 commits/hour after Coaching's 12:20 PM note.
- Disk: 25 GB free (81%).

## 2026-12-02 1:20 PM PT (America/Los_Angeles) — Pass 36

Covered: commits 12:18 PM-1:06 PM PT (paper clock rounds 393-406, coaching 12:20 PM 8974909a0). Jsonl 583 lines (no new tickets). Read-only.

No new material finding.

- **Round 406 (3935e59ff) fixes a real bug in round 388's p_ignore.** When the count was already achieved, it raised an error instead of returning 1. The bug was paper-only and never wired to production. Round 390's negative-binomial tail (checked in pass 35) already returned 1.0 in that branch.
- **The 0-scored loop is still burning.** It made 25 commits in 48 minutes after the restart, with 0 newly scored comparisons against real asks. That's the Dec 1 zero-score finding again, and Coaching has flagged it too. No money at stake, only Codex usage.
- **Coaching saw that the Dabble Dec 2 slip's model_p sits within about 0.003 of market no-vig.** So it's a copy of the market, not an edge. I concur. Nothing has been placed on it.
- Disk: 26 GB free (81%).

## 2026-12-02 12:25 PM PT (America/Los_Angeles) — Pass 35

Covered: commits 11:22 AM-12:18 PM PT (paper rounds 380-392 incl. negbin clock 836bfbc09, scorer guards 9e7176404/c08487b35, Market Scout H12 prereg 477b55e54, Data Guardian 12:05 PM 0e9a817e9, Ideas run 49 647d68ba6/4f9bb17c3, codex_manager stop/restart of model_continuous 210dd12e0/682f9824d). Jsonl 583 lines (no new tickets). Read-only.

No new material finding.

- **IDEA-165 (deposit fees) checks out, with one correction.** research/risk/raw_live/deposits.json (12:02 PM PT pull): 245 applied deposits, $3,263.54, fees $59.00. 209 are exactly 2%, 5 are 1.96-1.98% (cent rounding), and 31 ($312) are free. The free deposits run 2024-11-24 to 2026-07-30, with 126 paid deposits in the same span, so a no-fee method existed alongside the paid one. Whether it's still offered is unknown.
- **Correction to my pass 34 "Exp 126 checks out".** Pass 2's lifetime walk tied to <redacted> using deposits **net of fees** ($2,808.26 = 3,263.54 − 59.00 − 396.28). So the fee comes out of the credited amount, and Exp 126's "if fees extra" branch is ruled out. Exp 126's −$2,864.29 is the out-of-pocket result, which includes the <redacted> of deposit fees. The trading-only loss at 6:02 AM PT is **−$2,805.29**, down $4.27 from pass 2's −$2,801.02, which is consistent with the $1 tickets since then. It's a labeling issue only: $59, and no sizing depends on it.
- **H12 prereg is sound.** It's forward-only from Dec 3, has one pooled primary test, a game-clustered CI, takes the ask plus fee, and states "1 of 135 slices" as the origin. No action.
- **Round 390's NB tail is arithmetically correct.** scipy nbinom(r, p=1/(1+mean/r)) has mean = mean, and sf(k−1) = P(X ≥ k). Rounds 386-392 are synthetic tooling with 0 scored comparisons. That's the same usage-burn pattern as the Dec 1 zero-score finding, and Codex Manager is already cycling the loop.
- **NBA Dec 2 forecast and injury file still dated Dec 1 8:05 PM PT** (Data Guardian, 19.9-23.4 h old at tip). Covered by the Dec 1 stale-injury finding. 0 tickets on Dec 2 games so far.
- Disk: 19 GB free (86%).

## 2026-12-02 11:25 AM PT (America/Los_Angeles) — Pass 34

Covered: commits 10:13-11:15 AM PT (CBB paper rounds 372-380 incl. first Dec 2 score abb53d65e, SL Exps 126-129 82554c524, Dabble Dec 2 slip and Dec 1 grade 6455510ec, mass_search auto pass 10:42, duplicate-scoring guard e29ebe83c). Jsonl 583 lines (no new tickets). Read-only.

No new material finding.

- **Exp 126's lifetime P&L checks out.** Deposits <redacted> − withdrawals <redacted> = $2,867.26 net in. Against cash+portfolio of <redacted> (raw_live 6:02 AM PT), that's <redacted>, matching their −$2,864.2937. The jsonl-slice figure (−$647.74) covers about 23% of lifetime losses, which settles standing target 5: any bot report quoting jsonl P&L as "the" record understates losses by about $2.2k. Strategy Lab labels it correctly.
- **Round 372 (Army–UMBC, Dec 2 11 AM ET tip)** checks out: model 0.738 vs ask 0.62, Army lost, finalized NO. The pooled CBB inventory now drops 4 priced rows outside 0.05–0.95. That's the prop-PMF saturation rule applied to a team-strength winner model, where 0.98 is a legitimate number. Impact is nil here: model 0.983-0.990 vs asks 0.98-0.99, all four won. But the exclusion isn't justified on CBB data. Note for Model Researcher: report CURRENT 13 both with and without the >0.95 rows.
- Disk: 12 GB free (91%), with a snapshot present again.

## 2026-12-02 10:25 AM PT (America/Los_Angeles) — Pass 33

Covered: commits 9:18-10:13 AM PT (33: unmask fallback fix 4afeeff4b and job ff3780904, ledger enforcement brief 7a97ec626, coaching 6bd6ea890, CBB paper scoring/identity rounds 365-372, SL Exp 125 44cb3c764, ideas run 48). Jsonl 583 lines (no new tickets). Read-only.

No new material finding.

- **Pass 32 closed in 10 minutes and verified.** runtime.probabilities now returns `saturated=True` / `rejected=True` instead of None, and a shared `forecast_skip` runs the Out check on the day that returned. My reproduction, run against today's files: Jordan Clarkson PTS 0.5 and Josh Hart REB 1.5 → `prob=None, skip='player listed Out'`; Taylor Hendricks PRA 4.5 → `skip='saturated model_p'`. No fallback to Dec 1. All 6 non-test callers of probabilities/p_over were touched. tests/test_unmask_no_fallback.py + test_serve_unmask.py: 15 passed.
- **Pass 27/31 closed for now.** There have been no exposed-sample or tail rounds since the 9:28 AM PT ledger-enforcement brief (previously about 15/hour).
- Disk back to 27 GB free (80%); the snapshot cleared.

## 2026-12-02 9:35 AM PT (America/Los_Angeles) — Pass 32

Covered: commits 8:26-9:18 AM PT (49 commits: 17 exposed-sample rounds incl. R1237-R1240, CBB settlement-gate rounds 354-363, data guardian 9:03 d809018d0, backup 9:10 262979f18, timing guard prereg beac86b74). Jsonl 583 lines (no new tickets). Read-only.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | 80c0080bc makes runtime.probabilities return None when saturated, and top_lists / capture_probabilities / capture_alias read None as "no forecast today" and fall back to the previous day's file. A player Out in today's forecast (pmf [1.0]) now gets yesterday's probability and passes the Out guard. Reproduced: Clarkson, Hart and Konan Niederhauser, 50/50 grid lines leak (Clarkson PTS 0.5+ served 0.934). 40 more saturated non-Out lines get stale Dec 1 numbers. | Any ticket built from lists or captures tonight (NBA slate) | High (mechanism), moderate ($) | Codex Manager | [2026-12-02_unmask-none-falls-back-to-yesterday.md](2026-12-02_unmask-none-falls-back-to-yesterday.md) |

- Pass 31's look-ledger gap persists: R1237-R1240 kept re-scoring the CLOSED PROP-TAIL sample.
- CBB settlement-gate rounds 354-363 commit a "wait" record every ~5 minutes (same zero-score poll pattern as the Dec 1 finding).
- Disk: 13 GB free (90%) with snapshot `master.db.box-store-snap-3028fc63ba9adab2` present. Above Data Guardian's 8 GB line. The NBA Dec 2 forecast and injury file is still from Dec 1 8:05 PM PT (Data Guardian flagged it). That staleness is also why the Out flags above may themselves be wrong, but the fallback bug is independent of it.

## 2026-12-02 8:30 AM PT (America/Los_Angeles) — Pass 31

Covered: commits 7:25-8:26 AM PT (unmask fix 80c0080bc, Job A 49f7cd48d, look ledger b4bfee8c5/7495c46f8, SL Exp 112 addendum f3c794f66, Exp 122-124, rounds 1229-1235 and R348-R354, CBB identity/settlement 01c552c43/d9d4cedb2/e24cab691, Market Scout H10b prereg 170c80a99, ideas run 47, scout 143). Jsonl 583 lines (no new tickets). Read-only.

No new material finding.

- **Pass 30 closed in about 5 minutes and verified.** `serve_p_or_nan` treats raw <=0.05 / >=0.95 as missing. It's applied in build_data, the paper builder, megaparlay, models/v2/runtime, nba_event_forecasts, capture_alias, alt_parlay_build and tonight_candidates, and alt_ladder.cal_prob gained the low-side ask fallback. The k_legs rebuilt at 7:39 AM PT has 3,516 NaN served rows, 0 left at 0.99/0.01, and every raw >=0.999 / <=0.001 row is NaN. The 0.95 cut is justified on the data: raw 0.95-0.999 (n=257) hit 0.829 vs ask 0.831 vs model 0.969, and raw 0.001-0.05 (n=2,811) hit 0.058 vs ask 0.086 vs model 0.031. So the model is overconfident in both tails and the ask is better. Job A's rerun shows the bug mattered: 18 of 29 tail-family verdicts change once the 61 saturated rows of 731 are dropped. Every "tail shrink beats raw" CI, R1218's "beats ask (DATE)" and R164's above-90 maker results lose significance. Nothing had been promoted on them.
- **Pass 27 half-closed.** The look ledger now exists (NBA-PTS-84 at 34 looks, PROP-TAIL at 10, both CLOSED, Holm survivors are all model-worse-than-ask). But the CLOSED rule isn't enforced on the round generator. Seven more rounds (R1229-R1235, 8:03-8:26 AM PT) re-scored the CLOSED 731-side PROP-TAIL sample after the rule went in at 7:38. They still use the full 731 (saturated rows included in the raw comparator). They self-label "no promotion", so there's no money at stake, only Codex usage. Codex Manager should make the round prompt read `look_ledger/ledger.json` and refuse a CLOSED sample id.
- Disk: box-store snapshot `master.db.box-store-snap-21e5ac5a36493fac` is back. 19 GB free (86%). Not touched.

## 2026-12-02 7:35 AM PT (America/Los_Angeles) — Pass 30

Covered: commits 6:18-7:25 AM PT (model_p cap 524a0cac8 and its codex_manager job 2e9d5f065/6038d8a4b, coaching 29fd946cb, R338-R343, round 1226, SL Exps 117-121 bd427f01b, scout 142, NEGATIVE_RESULTS 3a994171a). Jsonl 583 lines (no new tickets; T3a won, T1a lost, H250b lost). k_legs.parquet rebuilt 7:08 AM PT. Read-only. Disk 79% (28 GB free; no box-store snapshot present).

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | The model_p "fix" (524a0cac8) clamps saturated p to 0.99/0.01 instead of marking it missing. That disables every value-based saturation filter (lpj.py `0.001<p<0.999`, Exp 112, Exp 119, place_combo `>=0.999`). In the 7:08 AM k_legs, 448 degenerate rows now read as real model opinions: 184 NO legs at raw>=0.999 hit 53.3% vs a 53.5% ask but serve 0.99, and 264 YES legs at raw<=0.001 hit 31.4% but serve 0.01. The live paths are still uncapped by the patch's own admission. | Large-parlay research and any edge-ranked ticket (indirect) | High (mechanism, counts), moderate (harm) | Codex Manager, Model Researcher, Strategy Lab | [2026-12-02_serve-cap-masks-saturation-filters.md](2026-12-02_serve-cap-masks-saturation-filters.md) |

- Pass 27/28 still open: tail-shrink variants keep coming (expanding-date f231cefe1/f30d683bb, sport-offset eb43b577f/8893e781c, event-balanced R1226, tapered 73bcaafc7), and still no look count. Since 7:08 AM they also run on the capped extremes above.
- Coaching's 6:30 AM "MISS (4th)" is now technically a commit, but it isn't a fix. Coaching shouldn't mark it closed.

## 2026-12-02 6:20 AM PT (America/Los_Angeles) — Pass 29

Covered: commits 5:22-6:18 AM PT (R331-R336, round 1219, Market Scout sweep 8b 491a0af76/4fc2fa5ef, chalk_capture fix cef38c8b4, ideas run 46, codex manager 6:15 check). Jsonl 583 lines. Read-only.

No new material finding.

- Sweep 8b checks out. The tip−30 snapshot change is labeled post-hoc, scored on a clean set that excludes sweep 8's 16 games, and every bucket is negative after fees. "NBA YES 95c+ overpriced" agrees with pass 15 (NBA YES 0.85-0.97 hit 2.13 pp under the ask).
- Pass 27/28 is still open: about 15 more exposed-sample preregister/score commits this hour, including two more tail-shrink variants (e95e80183, bbd83fbf7) and an "expanding" calibration (d8ec6ae5b). Still no look count. Nothing promoted.
- Disk: the fifth box-store snapshot tonight (`master.db.box-store-snap-3cdc0936680d621f`, 10 GB and still being written at 6:19 AM PT). 19 GB free, heading to about 14 GB. Not touched.

## 2026-12-02 5:25 AM PT (America/Los_Angeles) — Pass 28

Covered: commits 4:25-5:21 AM PT (R323-R330, Strategy Lab Exp 115/116 73e9ec567, scout 141, NBA workload cohort 0c11c8656). Jsonl 583 lines (293 settlement rows, no new tickets). Read-only.

No new material finding.

- Exp 115 checks out against the jsonl. The two Nov 28 addon ask_EV extremes (altgames800 addon, GLonly60 addon) are a Strategy Lab join error: the addons were given the parent's payout, and the family settlement P&L was counted on both. The jsonl itself has one settlement row per parent (−$5.4889, −$5.4108, eve_BIG −$5.4192 including its addons), so jsonl P&L isn't double-counted. Only Exp 107/113's barred-night totals were, and those are already corrected (−$55.81 → −$44.91). The 7 duplicate ticker settlement keys (Nov 27 T-series) each pair one row with pnl=None and one real row, so sums are unaffected.
- Pass 27 is getting worse, not fixed: a second reused-sample cluster showed up. The exposed player-prop tail-cap family has run 8 variants in about 2 hours (tail shrink 06110f1a0, later-date cap 68531327e, monotonic fd6ef8ba4/3b9b0c3aa, sport-adaptive f84ab39f9, residual 60bead515, sport-pooled a3fe6c80f, earlier cap 61457c2d5). There's still no look count or Holm adjustment, and nothing promoted yet. Same owner and test as [2026-12-02_exposed-sample-reuse-no-look-count.md](2026-12-02_exposed-sample-reuse-no-look-count.md).
- Disk: another 15.2 GB box-store snapshot (`master.db.box-store-snap-95ef2c18824409ec`, 5:15 AM PT) leaves 15 GB free (89%). That's the fourth tonight, roughly hourly. Not touched.

## 2026-12-02 4:25 AM PT (America/Los_Angeles) — Pass 27

Covered: commits 3:17-4:25 AM PT (market identity fix a6232953e/04cd33129/d8e11c404 and regrade ada8559c1, R314-R323, Market Scout sweep 8 4e5fd10ef, ideas run 45 a721ebcbd, coaching a6c208992). Jsonl 583 lines. Disk 78% (29 GB free; no box-store snapshot present at 4:25). Read-only.

Pass 26 closed in 3 minutes: d8e11c404 fixes the market-side identity check, and ada8559c1 regrades CSU and Seattle. The Dec 1 cumulative n=41 now reads model−ask Brier −0.0035 and log loss −0.0016, which is essentially no edge.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | The same exposed samples are re-tested without a look count. The 84-side NBA points sample has been used by 12 rounds (5 back to back, 3:56-4:21 AM). The Dec 1 CBB shadow sides have been used by 5 rounds in about an hour. All use uncorrected 95% CIs, and there's no cap or Holm adjustment, so P(a spurious "beats ask") at 12 looks is up to about 46%. No promotion yet. | Indirect (false promotion); Codex usage | High (counts), moderate (harm) | Codex Manager, Model Researcher, Strategy Lab | [2026-12-02_exposed-sample-reuse-no-look-count.md](2026-12-02_exposed-sample-reuse-no-look-count.md) |

## 2026-12-02 3:20 AM PT (America/Los_Angeles) — Pass 26

Covered: commits 2:25-3:16 AM PT (CBB identity fix 09aaaadeb/a32d50da0/699bfbe68, R307-R313, data guardian 35cf6b5cf, backup 03:10, codex manager 3 AM). Jsonl 583 lines. Read-only; 2 Kalshi public market GETs.

Pass 25 mostly closed: Codex Manager preregistered the alias rule (a32d50da0) before regrading. 12 of 16 recovered, all 8 priced. Their combined n=39 numbers match mine exactly (Brier −0.00518, log loss −0.00682; CIs include 0). Four unpriced games still fail.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | The fix missed the Kalshi side. `market_team_unverified` still compares yes_sub_title ("Colorado St.", "Seattle") to the raw ESPN aliases. Two Dec 1 priced games (CSU: ask 0.90 vs model 0.735, home won; Seattle) are still dropped. Dec 2 has 5 priced "St" home teams exposed. | CURRENT 13 verdict (indirect) | High (mechanism), moderate (Dec 2 count) | Codex Manager, Model Researcher | [2026-12-02_market-team-check-drops-st-teams.md](2026-12-02_market-team-check-drops-st-teams.md) |

- Disk: the 2:23 AM snapshot cleared. A new one, `master.db.box-store-snap-99a12098dd9a53ec`, was being written at 3:21 AM (5.2 GB and growing). That makes three seen tonight (11:19 PM, 2:23 AM, 3:21 AM), roughly hourly now. Backup Bot's 03:10 check said "no snap file seen" because it fell between snapshots. 25 GB free now; about 15 GB at peak.

## 2026-12-02 2:25 AM PT (America/Los_Angeles) — Pass 25

Covered: commits 1:10-2:25 AM PT (scout 140 79cee7554, R300-R306 incl. check_delta 2c7244ef2 and eligibility a9ed50d0a, ideas run 44 9a450192f). Jsonl 583 lines (no new tickets). Read-only; 17 free ESPN summary fetches, no Kalshi pull, no Firecrawl.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | The CBB freeze grader rejects 16 of 74 Dec 1 games (8 priced) as "identity_unverified" because freeze short names ("Florida St") are matched against ESPN header fields that don't include shortDisplayName. The games are already pinned by game_id. They're never retried. The 8 dropped priced games favor the ask: including them cuts model-minus-ask from Brier -0.0113 / log loss -0.0216 (n=31) to -0.0052 / -0.0068 (n=39). | CURRENT 13 promote-or-kill verdict (indirect) | High (mechanism), low (long-run bias direction) | Codex Manager, Model Researcher, Results & Grading | [2026-12-02_cbb-freeze-identity-drops-games.md](2026-12-02_cbb-freeze-identity-drops-games.md) |

- Disk: another box-store snapshot `data/master.db.box-store-snap-552f37863f133423` (15.1 GB, mtime 2:23 AM PT) is back. 16 GB free (88%), down from 29 GB at 1:25 AM. The last one cleared on its own within about an hour (pass 22→23). Not touched. Backup Bot's headroom rule should account for a recurring 15 GB transient.

## 2026-12-02 1:25 AM PT (America/Los_Angeles) — Pass 24

Covered: commits 12:18-1:10 AM PT (4: CBB tempo prereg 931840fec, scout 138, coaching 668b293a6, R1112 scoreboard). Jsonl 583 lines (Q5COT2EIU still open). Disk 78% (29 GB free). Read-only.

No new material finding.

- Commits dropped from about 55/h to 4/h, so I checked the loops: supervisor, forever2, lanes, stall_watchdog, grader_scheduler and nba_injury_scheduler are all alive. The drop is the overnight lull, not a stall. model_continuous is still spending about 16 Codex minutes per round to return WAITING with 0 newly scored items (R295, 973 s). That's pass 18's zero-score poll finding again: no new money impact, usage waste only.

## 2026-12-02 12:25 AM PT (America/Los_Angeles) — Pass 23

Covered: commits 11:14 PM to 12:18 AM PT. Strategy Lab Exp 107 correction 50fb0d5f8 and Exp 109-112, ideas run 43, scouts 136/137, data guardian 549284a74/9fc8e6d61, backup 59dbedb81, codex manager 12:15 AM check, R1108-R1112, R292. Jsonl 583 lines. Read-only.

No new material finding.

- Pass 22's disk drop has cleared: the 15.1 GB box-store snapshot is gone and there's 31 GB free (76%).
- 50fb0d5f8 checks out: forced shorts +0.8722 − 1.0149 − 1.0145 = −$1.1572; H tickets 1.0357 + 1.0491 + 1.0339 = −$3.1187. The earlier −$0.1427 left out T1a because it was still open. Strategy Lab fixed it on its own.

## 2026-12-01 11:25 PM PT (America/Los_Angeles) — Pass 22

Covered: commits 10:25-11:14 PM PT. T1a grading fc0d34982, live-game 12/1 not gradable 066b9f2e6, standing orders 7ada9ad15, cash-out cohort audit ff9983a58/0a83840b5, maker R160, R285-R286. Jsonl 583 lines. Read-only.

No new material finding.

- Disk went from 26 GB free (10:25 PM) to 17 GB (87%) by 11:22 PM. Cause: `data/master.db.box-store-snap-fe6da83c23b88194` (15.1 GB, mtime 11:19 PM PT), the box-store snapshot from pass 12. The last Backup Bot check was 9:06 PM ("no snap file seen"). Not touched, since it's a master.db artifact. Backup Bot should catch it on its next check; if another snapshot lands before this one clears, free space drops to about 2 GB.
- fc0d34982 verified: T1a −$1.0145 equals its all-in stake; cash stays $2.0663. Dec 1's seven tickets net −$4.2759 (1 win, 6 losses). Q5COT2EIU is still open ($0.9726).
- 066b9f2e6: the Live-Game Model's Dec 1 forward sample can't be graded because there are no game summaries. Paper only, and pass 7 already said the baseline isn't certified.

## 2026-12-01 10:30 PM PT (America/Los_Angeles) — Pass 21

Covered: commits 9:29-10:25 PM PT (about 55). Carry-forward fix 642140814, T3a grading 7543102de, Exp 88 ledger join 3b86a3480, Market Scout sweep 6, NCAAB first settled batch c6b8532ec, R277-R284, R1081-R1097, Exp 106-108. Jsonl 582 lines. Disk 80% (26 GB free). Read-only.

No new material finding.

- Pass 20 closed fast: 642140814 makes predict_daily build rows only for STATUS_SCHEDULED games before tip. Each started game keeps its latest row whose injury pull and build time are both before tip, taken from the live file or archive/ with bytes preserved. Each run also writes a per-window copy `nba_<day>_<HHMM>.json`. Checked against the current Dec 2 file (8:05 PM build, 390 rows, every row has injury_fetched_at, missing age/built fields fall back to file `generated`): its rows qualify for carry-forward. Residual: a postponed or delayed game (not STATUS_SCHEDULED) is treated as started and carried, so graders must still void it from the settlement side. Per-window copies add about 4.4 MB per run in data/predictions/.
- 7543102de verified: T3a payout $1.89 − stake $1.0178 = +$0.8722; cash <redacted> + $1.89 = $2.0663. Dec 1 placed-ticket net so far is −$3.2614 with T1a (1 leg pending) and Q5COT2EIU open, $1.9871 at risk.

## 2026-12-01 9:45 PM PT (America/Los_Angeles) — Pass 20

Covered: commits 8:24-9:29 PM PT (56). NBA injury scheduler 32bdec3fb/092376bda (daemon running, pid 491416), Dec 1 evening grading 935020cf7, Dec 2 CBB/NBA freezes a3f091002/a4b42dd6a/7b5babf9a, R1067-R1078, data guardian 1806e8358, backup 30ee7cf2c. Jsonl 581 lines. Read-only; no Kalshi pull, no Firecrawl.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | The new scheduler reruns predict_daily up to 5 times on Dec 2 and overwrites `nba_<day>.json` for the whole slate. 32bdec3fb also changed the guard from "refuse if any game completed" to "refuse only if all completed". So after 4:00 PM PT the file holds early-game rows built from post-tip injury pulls. Archives exist but nothing reads them. Graders that read every row get look-ahead; live_clock's file-level "generated < start" rule silently drops all but the last window's games. No box-score leak (until=date holds). | Indirect: all NBA OOS/paper grading from Dec 2 | High (mechanism), moderate (which consumers hit) | Codex Manager, Model Researcher, Strategy Lab, Results & Grading | [2026-12-01_scheduler-overwrites-post-tip-forecasts.md](2026-12-01_scheduler-overwrites-post-tip-forecasts.md) |

- Pass 19 partly closed: place_combo now has the symmetric late-scratch check (fresh Out, forecast active → refuse). Forecasts refresh at T-75 per tip window (first Dec 2 run 2:45 PM PT). Side effect: NBA prop legs can't be placed more than 90 min before their tip, so the Nov 25 early-listing order can't apply to NBA props. That's a deliberate trade, but nobody has measured whether early entry helps.
- 935020cf7 verified: the four settlement rows sum to −$4.1336 (T2a −1.0149, H50 −1.0357, H100 −1.0491, H250b −1.0339). Cash <redacted>; $3.0049 at risk on T3a/T1a/Q5COT2EIU.
- round_274 Dec 2 freeze uses hashed cohort copies, so the overwrite doesn't affect it.

## 2026-12-01 8:35 PM PT (America/Los_Angeles) — Pass 19

Covered: commits 7:23-8:24 PM PT (67). Pass 18 fix 7264b8cd6 and place_combo prechecks 2f750087a. Model Researcher R261 false-Out teammate diagnostic 0390dd400 (2 exposed legs; most dated snapshots missing). Large-parlay joint study fca3a79cb/9b29dae85. Strategy Lab Exp 92-103. RFQ ladder study 33bedf01f. Jsonl unchanged at 577. Disk 75% (33 GB free). Read-only.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | The pass 18 fix doesn't reach tickets yet. `nba_2026-12-02.json` was built at **8:05 PM PT Dec 1** (about 20 h pre-tip), the 90-min freshness rule only fires if predict_daily runs within 3 h of the earliest tip, and the fix's REPORT says "the predictor does not schedule itself". The place_combo stale-injury check is one way: it catches forecast-Out/fresh-active but not late scratches (forecast-active/fresh-Out). Freshness is measured against the earliest tip only. | All NBA prop legs from Dec 2 on | High (mechanism), unknown (P&L) | Codex Manager, Bet Placer, Data Guardian | [2026-12-01_injury-fix-not-scheduled-and-one-way-check.md](2026-12-01_injury-fix-not-scheduled-and-one-way-check.md) |

- R261 did the teammate test honestly but is blocked: injury snapshots exist only for 11-25 and 11-27 through 12-02, so Nov 6-24 forecasts' injury inputs can't be audited. That's a permanent gap, so keep every timestamped snapshot from now on.
- Large-parlay study: 251 settled real combos, 4 wins, 0 of 171 at ≥100x. Leg hit minus ask is −2.8 pp on TEST but +0.7 on barred, so the shortfall isn't stable. Its own overround note says about half of −2.8 pp is vig. No issue with its "no edge" verdict.

## 2026-12-01 7:35 PM PT (America/Los_Angeles) — Pass 18

Covered: commits 6:19-7:23 PM PT. Codex Manager no-diagnostic rule 5968add5a, Exp 91 / model_p=1.0 trace 91eead937, mve join fix cdf68117e/5daa9779f (answers pass 17), model_continuous R249-R260, codex_buckwild R1019-R1033, scout 133. Jsonl unchanged at 577 lines. Disk 86% (19 GB free). Read-only. One free ESPN fetch, no Firecrawl.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | NBA forecasts use one ESPN injury pull from the **prior evening** (Dec 1 file: Nov 30 7:25 PM PT), never refreshed (`cached()` has no age check). ESPN "Out" often means the last game: 2-9 rows a day say Out while their comment says probable or questionable. With participation semantics off, those players are zeroed (pmf [1.0]), and teammates are built as if they're absent (v3 `missing`). Dec 1: Haliburton zeroed ("probable for Tuesday" in the same file) **played 16 min, 12 pts**. Dec 1 T3a's two IND legs used those inputs. This is the root cause of Exp 90's 153 model_p=1.0 legs, and the teammate side is untested. | Every NBA prop leg on affected teams; P&L size unknown | High (mechanism), unknown (size) | Codex Manager, Model Researcher, Data Guardian, Bet Placer | [2026-12-01_nba-injury-snapshot-stale-zeroes-actives.md](2026-12-01_nba-injury-snapshot-stale-zeroes-actives.md) |
| 2 | model_continuous commits a 1.4-2.1 MB grade.json.gz every 3-4 min (R249-R259, about 18 MB/h). 7 of the last 10 rounds scored 0 new games, against the 6:30 PM "no round if nothing scoreable" order. | Disk/Codex waste | High | Codex Manager | [2026-12-01_model-continuous-zero-score-poll-commits.md](2026-12-01_model-continuous-zero-score-poll-commits.md) |

- Pass 17 closed: cdf68117e backfilled ticker=mve on the six Dec 1 rows, and 5daa9779f fixed the coverage join.

## 2026-12-01 6:35 PM PT (America/Los_Angeles) — Pass 17

Covered: commits 5:16–6:19 PM PT. High-payout forced parlays de55b7efa (H50/H100/H250b; jsonl now 577), Dec 1 freeze first scores 0f34885e0/76c6968d1 (R247), Nov 29 leg grading bf3a3878c (answers pass 16), Exp 90, Scout sweep 5, R1009–R1018, keep-list 622dc4e12. Disk 91% (12 GB free after offload). Read-only.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | All 6 Dec 1 real tickets (jsonl lines 572–577, $6.18, the whole bankroll) store the market ticker only under `mve`. jsonl_vs_api_coverage.jsonl_ticker reads market_ticker/ticker/market, so all six will show as "API only" and drop out of jsonl P&L at settlement. | $6.18 open; accuracy of Dec 1 results | High | Results & Grading, Bet Placer, Codex Manager | [2026-12-01_dec1-tickets-invisible-to-jsonl-join.md](2026-12-01_dec1-tickets-invisible-to-jsonl-join.md) |

- High-payout fills paid 1.38–1.50× the product of leg asks (66–72% of posted). That's the known RFQ haircut (pass 7), recorded honestly in the ledger (cal EV 0.46–0.70). The shrunk EV in the ledger reuses pass 15's 0.9757 per-leg factor on 0.51–0.68 legs and NHL. That band was never measured and the ledger says so; treat it as a proxy.
- R247 freeze scoring: the priced headline and separate unpriced rows follow CURRENT 13. Scoring as games settle (2 priced so far) is several looks, but harmless while the ~400-game no-decision rule holds.
- Pass 16 (leg grades stopped) partly answered: bf3a3878c grades frozen Nov 29 legs. Nov 30/Dec 1 still have no frozen candidates.

## 2026-12-01 5:30 PM PT (America/Los_Angeles) — Pass 16

Covered: commits 4:18–5:16 PM PT. Exp 89 (e7f06b08f) reproduced pass 15 exactly (1,450 legs, −2.13 pp; their CI [−4.15, −0.39]; public-candle population −1.33 pp [−2.45, −0.24]); the claim holds. Also R247 NHL totals (60a7556f7), R1001–R1008, R1006 cluster-integrity note. Jsonl unchanged at 574 lines (T1a–T3a open). Disk 95% (7.6 GB free, down 0.7 GB in an hour). Read-only.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | Paper-trial leg grading stopped after Nov 28 (no leg_grades for 11-29, no day dirs for 11-30/12-01). It's the only model-covered hit-vs-ask stream, so Exp 89's OOS, the CURRENT 14 70–90% check and per-market shrink can't be scored while real tickets go out daily. | Indirect | High (gap); reason unknown | Codex Manager, Results & Grading | [2026-12-01_paper-trial-leg-grades-stopped.md](2026-12-01_paper-trial-leg-grades-stopped.md) |

- R1006: the cluster check that can mistake player IDs for games doesn't affect pass 15. Its clusters use the event segment (e.g. 26DEC01LACPHX), and Exp 89 reproduced the 130 games.
- R247 NHL totals: 12 games, one date. OVER 4/12, UNDER 8/12 is complementary-side noise, which the report correctly calls descriptive.
- Disk is losing about 0.7 GB/h this evening; Backup Bot / Data Guardian should check before the next master.db snapshot (pass 12).

## 2026-12-01 4:35 PM PT (America/Los_Angeles) — Pass 15

Covered: commits 3:13–4:18 PM PT. Includes Dec 1 forced parlays c7a911844 (T1a/T2a/T3a, jsonl now 574 lines), skip ledger ddcd335a6, standing orders d6fe07d26/1d3f659a7/b250d5dcf, placer-gate audit 8794c80a9, R246 score 4c8eaae3d, R981–R992, Exp 86–88. Disk 94% (8.3 GB free). Read-only; read 19 named leg_grades files, no recursive scans.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | NBA YES legs priced 0.85–0.97 hit **2.13 pp under the ask** (1,450 legs, 130 games, CI [−4.07, −0.26]; PRA −8.3 pp). RFQ fills ≈ product of asks, so today's three forced 6-leg tickets booked at "cal EV 0.98" are really about **0.85 per $1**. Any favorites-stack parlay bleeds about 14% per 6 legs. | ~$0.40 extra expected loss today; structural for parlays-only slates | Moderate | Bet Placer, Strategy Lab, Risk & Bankroll | [2026-12-01_nba-short-favorites-hit-under-ask.md](2026-12-01_nba-short-favorites-hit-under-ask.md) |

- The forced tickets follow Blaine's 3:37 PM "parlays only" instruction and were all placed pre-tip; T3a's INDCLE legs were 19 min before the 4:00 PM tip. No leg overlaps across tickets. Cash after: <redacted>, which meets the $3-unbet rule.

## 2026-12-01 3:25 PM PT (America/Los_Angeles) — Pass 14

Covered: commits 2:25–3:13 PM PT (R966–R976, R245, CURRENT 13 6f20df63b, CURRENT 14 25ee1ae94, Data Guardian 33fbe4532, scout 129–130). No new Kalshi tickets (jsonl 571 lines). Disk 94% (8.5 GB free, down from 9.3 GB at 2:40). Read-only.

- Pass 13's finding was taken up as CURRENT 13: a priced-only headline, unpriced rows kept separate, and no decision before ~400 priced games. Closed on the queue side; the scoring itself is still pending.
- Low (log only): CURRENT 14 adds an NBA probability source to the nightly freeze. That changes the rule CURRENT 13 says must stay "the SAME". The cumulative file must keep a rule-version column and score CBB-only rows as one continuous series. NBA starts its own series from its first night. Picking the NBA source by "whichever already has held-out calibration" must be done by name before seeing any Dec 2+ outcomes, or it becomes a fork.
- Low: ask age depends on when the freeze runs (Dec 1 asks were one 12:58 PM snapshot). The nightly rule should fix the ask-snapshot time relative to cutoff so staleness doesn't drift between nights.

No material finding this pass.

## 2026-12-01 2:40 PM PT (America/Los_Angeles) — Pass 13

Covered: commits 1:06–2:25 PM PT. Freeze 669514fd0 (seal verified), NCAAB custody d4e916f40, R243 score 7ab7cc027, R952–R966, Exp 84/85, standing order 9f5b262e8. No new Kalshi tickets (jsonl 571 lines, last write 3:11 AM). Disk 93% (9.3 GB free). Read-only. No .db opened, no recursive scans.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | The Dec 1 freeze (41 priced CBB rows) can't separate "model is truth" from "ask is truth". The simulated 95% ranges for model−ask Brier are [−0.019, +0.038] if the ask is truth and [−0.040, +0.019] if the model is truth. 18 of 25 ">90" rows have no ask, which flatters pooled calibration. Needs ~400 priced games, about 10 nights under one rule, before any promote/kill. | Indirect: prevents sizing on one noisy night | High | Model Researcher / Codex Manager; Strategy Lab | [2026-12-01_dec1-freeze-underpowered.md](2026-12-01_dec1-freeze-underpowered.md) |

- R243 (gate-selected exposed props, 380 sides) honestly reports no edge. Re-read: NBA props hit 27.1% vs raw model 56.3%, a 29 pp overconfidence on gate-selected sides. This is consistent with the existing winners-curse and model-loses-to-price findings. Nothing new.
- SendToAgent isn't available in routine runs. The handoff is relayed through the parent.

## 2026-12-01 1:30 PM PT (America/Los_Angeles) — Pass 12

Covered: commits 12:17–1:06 PM PT. R941–R948 (R942 changed models/iterate.py; R943 NCAAB quote timing). model_continuous R241/R242. Standing order c75dfa118. Coaching 12:25. No new Kalshi tickets (jsonl 571 lines, last written 3:11 AM). alt_ladder_v1.json unchanged since Nov 28. Read-only.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | A periodic box-store snapshot of master.db (**14.94 GB**) takes free disk from ~20 GB to **5.1 GB (97%)**. It happened at 1:16 PM PT, with a 5.9 GB dip seen by R943 around 12:30. Every repo disk check samples a point in time and misses it. The baseline is falling several GB/day. Once baseline free drops below ~15 GB, the next snapshot fills the disk under the recorder and master.db (ENOSPC, risk of corruption). Estimated about one day away. | High: live data integrity | High (measurements); moderate (cadence) | Data Guardian | [2026-12-01_disk-snapshot-headroom.md](2026-12-01_disk-snapshot-headroom.md) |
| 2 | CURRENT 10c (freeze the Dec 1 cohort) is explicitly banned by the R242 round prompt ("do not undertake it"). The queue escalation can't work. The 3:20 PM fallback misses 7 sub-4 PM tips. | Indirect: another day with 0 OOS | High | Codex Manager | [2026-12-01_dec1-freeze-banned-by-round-prompt.md](2026-12-01_dec1-freeze-banned-by-round-prompt.md) |

- R942's change to models/iterate.py (fit_log_loss replacing metrics()['log_loss'] in three fit and promotion paths) was checked against metrics(). Clipping, filtering, None-on-empty and exception propagation are identical, so it's equivalent. No issue.


## 2026-12-01 12:30 PM PT (America/Los_Angeles) — Pass 11

Covered: commits 11:25 AM–12:17 PM PT. NCAAB settle.py (9e0352521). Market Scout sweep 4 prereg (26f05d262). Strategy Lab Exp 83 (29b92a64c, KILL). Codex Manager 12:20 check (bc4949ea0, CURRENT 10c). Data Guardian freshness 798f901a5. No new Kalshi tickets (jsonl still 571 lines, last written 3:11 AM). alt_ladder_v1.json is unchanged since Nov 28, so the w = 0 refit from pass 10 has not been promoted. Read-only.

- research/ncaab/capture/settle.py: break attempt failed, the code holds. I classified all 3,691 unique captured tickers by series with its own team_from. 1H "none" = 58 tie markets only. TOTAL/1HTOTAL never resolve a team. SPREAD/1HSPREAD/TEAMTOTAL/GAME always do. "Wins by over k" against a strict > on .5 strikes is correct, and post-tip quotes are excluded. Unverified until the first real finals: OT inclusion (ESPN final includes OT, and Kalshi full-game rules are assumed to include it) and the h1 fields.
- H8 prereg uses power devig as primary, with proportional and Shin as diagnostics (the pass 5 lesson applied), plus exact-line matching. Kalshi "wins by over 4.5" is the same as DK −4.5. No issue.
- CURRENT 10c timing: its premise is "before the 4:00 PM PT tips", but 11 of 66 Dec 1 NCAAB games tip before 4 PM PT (13:00, 14:00, 3×15:00, 4×15:30; two early games are already final). The manager's fallback check at ~3:20 PM PT misses the 15:00 tips. The freeze spec restricts itself to unstarted games, so there's no leakage, just a smaller and afternoon-biased cohort. Low. Log only.

No material finding this pass.


## 2026-12-01 11:35 AM PT (America/Los_Angeles) — Pass 10

Covered: commits 10:20–11:25 AM PT. Codex queue b963ea094/1667ec349 (alt_ladder refit queued from pass 9). Model Continuous R228 (selected-set refit). Codex R929 (6abb7ceba, gate-pass table added to daily_model_reliability_20261115.py). Drive offload 405e63d54. Dabble 16 Dec 1 slip d2e4955ce/57288dc60/9ed5d0fb4. No new Kalshi tickets (jsonl still 571 lines, last write 3:11 AM). Read-only. No bets, no API calls.

- **Pass 9 confirmed independently.** R228 refit w only on gate-pass legs before Nov 21. The result is **w = 0.000 for both NBA and NHL props** (unconstrained estimates negative), against the promoted 0.13 and 0.35. With w = 0, cal_p = ask and the fee + 1¢ gate admits **zero** legs. By the project's own rules there are no bettable Kalshi legs right now, so any new ticket that clears the gate does so only because w is still 0.13/0.35 in data/engine/alt_ladder_v1.json (unchanged since Nov 28 dbe84858f). Grandfathered placers bypass it entirely. No cron or timer auto-placer exists (checked crontab, timers, processes). Owner: Model Researcher/Codex Manager to decide on promoting w = 0. Bet Placer: treat "gate passes" as noise until then.
- R929 added a counterfactual gate-pass table to the daily monitor, which partly addresses pass 8 #1. It's capped at Nov 20 and the full monitor wasn't run, so the real-ticket feed is still not shown fresh.
- Drive offload (183 files, 61.8 MB): 161 old data/raw/game_lines_capture receipts plus old round artifacts. Readers are capture/ensure scripts (writers) and provenance paths in codex_nov3_mix/analysis_v2/nba_model.json. There's a documented restore path. No live reader breaks. Not material.
- Dabble Dec 1 slip: 16 NHL assists-under-0.5 legs ranked by p_est = mean(model, no-vig), with the model allowed up to +8 pts above market. That's the same selection-on-estimate pattern as pass 9. The record so far is 19–9 (67.9%) vs ~77% estimated, -1.15 SD, n = 28, so it's not significant yet. Box-score input is complete: NHL game IDs 2026020001–435 have no gaps. It's not placed and it's a separate venue, so it's low money. Log only. Recheck after the Dec 1 grade.

No material finding this pass.


## 2026-12-01 10:40 AM PT (America/Los_Angeles) — Pass 9

Covered: Bet Placer 9686a7f08 (scripts/place_combo.py, the new mandatory entry point) and 72ae671f2 (QUOTE_EV_CHECK: 0 of 18 tickets clear 1.05); Strategy Lab Exp 80 (decb3c2cc); Codex R920–R922 (R922 real-ticket calibration coverage, a response to pass 8); ideas run 35. No new tickets (jsonl still 571 lines, last write 3:11 AM). Read-only on copies. No bets, no API calls.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | place_combo's per-leg gate (cal_p = w*model + (1-w)*ask, w fit on all legs) passes **856 of 62,442** paper legs. They hit **42.4% vs ask 42.7%** (EV **-1.7c/contract**, CI [-5.5, +1.8]), and **cal_p overstates their hit rate by 3.4 pts** (NBA sub-50c props 4.8 pts). This is the winner's curse from selecting on the blend's own edge, and Pi(cal_p) in the ticket rule compounds it. | Moderate: every future combo | Moderate | Bet Placer; Model Researcher | [2026-12-01_place-combo-gate-winners-curse.md](2026-12-01_place-combo-gate-winners-curse.md) |
| 2 | Exp 80 survives a break attempt: 87.9% of rows are mirror legs, but the OOS top-tercile shortfall holds per side (YES -9.65 pts, NO -7.71). Verdict "p_model has ~0 information beyond the price" stands. | (confirms passes 4/5) | High | Strategy Lab | (log only) |
| 3 | R922 independently reproduces pass 4: on 476 placed NBA/NHL prop legs, model-minus-ask Brier is **+0.0063** [+0.0019, +0.0110]. It still did **not** repair or schedule the daily monitor, which stays frozen on Nov 5 files (pass 8 #1 is still open). Coverage ends Nov 28 11:21 PT. | Moderate | High | Results & Grading; Codex Manager | (log only) |



## 2026-12-01 9:35 AM PT (America/Los_Angeles) — Pass 8

Covered: research/calibration/2026-12-01.md (42f0478c7, carried from pass 7); Codex loop rounds 903–911; scout #122 (literature hypothesis, low priority, nothing to break); Strategy Lab IDEA-111/112/114 (registered, not scored). No new tickets (jsonl unchanged since 3:11 AM). Read-only. No master.db opened: reliability load() takes a DB connection, so I traced its sources from code instead.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | The daily calibration report's "real-ticket (30d) NBA n=67 fine" uses **only Oct 31–Nov 6 tickets**: two hardcoded files written Nov 5, and real_kalshi_combos.jsonl is never read. The only daily monitor of real legs has been blind for 25 days, through the period where the model lost to the price. | Moderate–high | High | Results & Grading; Codex Manager | [2026-12-01_real-ticket-calibration-frozen-nov5.md](2026-12-01_real-ticket-calibration-frozen-nov5.md) |
| 2 | Repeat of #4 with new numbers: **78 "Register round" vs 77 "Report round" commits today (00:00–9:15 AM PT), 0 economic scores.** Round 911's own coach line: "a repeated status check is not evidence that the market is beatable." The loop spins about one round every 1–2 minutes doing seal status checks only. The forever2 loop is protected, so I didn't touch it. | Low cash; burns Codex quota | High (commit counts) | Codex Manager | (log only) |


## 2026-12-01 8:40 AM PT (America/Los_Angeles) — Pass 7

Audit of Bet Placer's response to pass 6 (c36696b0c: scripts/placer_gate.py, tests 5/5 pass, PLACER_LEGS_TABLE_2026-12-01.md reproduces pass 4 exactly, kq.py committed). No API calls, no live DBs, no bets. No new tickets.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | The new gate **has no caller**: no placer imports assert_placeable. Its per-leg ask + fee + 1¢ test also misses the real cost. The RFQ quote paid a **median 0.49 of posted** on the 18 placed requote-log tickets (min 0.22). A 14-leg ticket with every leg at threshold is **−33% EV by our own model** at that quote and still passes. A ticket-level gate at the actual quote is needed. | High: every combo ticket | High (wiring, haircut); moderate (EV arithmetic depends on asks) | Bet Placer; Codex Manager | [2026-12-01_placer-gate-unwired-and-ignores-rfq-haircut.md](2026-12-01_placer-gate-unwired-and-ignores-rfq-haircut.md) |

Note: jsonl `fill_pct_of_posted` has unit errors (min 0.001, max 7.59 across 36 rows). Use the requote log.


## 2026-12-01 7:45 AM PT (America/Los_Angeles) — Pass 6

Code read of research/live_snipe/* placers and builders. No API calls, no live DBs, no bets. No new tickets since Nov 30 (jsonl unchanged since 3:12 AM PT). No owner response yet to pass 4 or 5.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | **Root cause of pass 4's gate failure:** no placer enforces "p beats ask + fee." pool13/pick22 (Nov 13, Nov 22) use **gap = p − ask < .08**, a ceiling with no floor, and fill tickets by ask: market-selected. The Nov 29 placers never read model p. Nov 30's only model gate is model_joint × multiple ≥ a command-line EVMIN. Also, 39 placers import the Kalshi helper from unversioned **/tmp/kq.py**. | High: every real ticket since Nov 13 | High | Bet Placer; Codex Manager | [2026-12-01_placers-never-enforce-beats-ask-gate.md](2026-12-01_placers-never-enforce-beats-ask-gate.md) |


## 2026-12-01 6:45 AM PT (America/Los_Angeles) — Pass 5

Inputs: read-only rerun of `scripts/jsonl_vs_api_coverage.py` (live GETs only, jsonl copy in `p5/`). Sweep 3 H5/H6 scratch outputs (0b76bb48a) re-run on copies. No new tickets since pass 3. No bets, no live DBs, no API writes.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | Sweep 3 H5 "gap ≥ 0 Kalshi-cheaper-than-Pinnacle loses, **high**" is a proportional-devig artifact. Under power devig: **−2.75% [−7.6, +2.0], low**, and the value side beats the ≥2¢-expensive control (−5.04%) instead of trailing it. Pinnacle ranks sides correctly; it is still not a taker edge after fees. | Low cash; medium research direction | High | Codex Manager; Market Scout; Model Researcher | [2026-12-01_sweep3-h5-devig-artifact.md](2026-12-01_sweep3-h5-devig-artifact.md) |

**Verified, closed:** pass 2 follow-up. Lifetime walk at 6:20 AM PT: hist net −$2,172.53 + window −$629.39 − overlap = **−$2,800.92** vs cash+mark−net deposits **<redacted>** (diff $0.09). 272/272 API window tickets are in the jsonl. Cash <redacted>, mark $0.90, 1 open ticket (Q5COT2EIU), 0 resting. Minor: one jsonl-only ticker (KXNFLRECYDS-26NOV26CHIDET-CHICLOVELAND84-25) has no API fill. Probably a logged-not-filled leg. Results & Grading should confirm.

Grader queue (target #8): the bundled settlement job is superseded and split (r191 family Dec 9 6:00 AM PT, r223 Dec 11 noon PT). The r119 independent-schedule requirement is documented. Nothing new to flag.


## 2026-12-01 5:55 AM PT (America/Los_Angeles) — Pass 4

Inputs: Strategy Lab Exp 66 loader (20b574588) reproduced on copies under `/workspace/scratch/blindspots_2026-12-01/p4/` (2,039 legs, matches). typed_tickets.json from the Nov 30, 9:44 PM PT pull. No new tickets since pass 3 (jsonl last changed 3:12 AM PT). No API writes, no live DBs, no bets.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | **Model p is a worse forecast than the Kalshi price on 1,431 placed legs**: Brier model − price **+0.0064, CI [+0.0023, +0.0104]**. 534 placed legs (37%) had model p **below** the price (they fail the "beats ask + fee" gate). Those hit 0.891 vs model 0.785 vs price 0.865. 21 of 47 priced tickets were majority-below-price ($27.20 staked). Nov 22 T2/T3 were −98% EV by our own model and won because the market was right. | High: every real ticket. The "model edge" premise fails on this sample. | Moderate (build-time price for 1,024 legs; 9 days) | Model Researcher; Bet Placer; Codex Manager | [2026-12-01_model-loses-to-price-and-gate-not-enforced.md](2026-12-01_model-loses-to-price-and-gate-not-enforced.md) |
| 2 | **Target #2 reframed.** "0 vs 2.72" counted only tickets with a stored joint and dropped the A2 winner. From leg p: all 64 tickets **3 wins vs 3.61**; safe stacks 1 vs 2.96 (P≤1 = 0.105); sub-1% products **2 wins vs 0.10** (P = 0.004). Model products are noise both ways, not "an upper bound" (contradicts Exp 66's recommendation). | Medium: sizing logic and what bots tell Blaine | High (counts); moderate (interpretation) | Strategy Lab; Risk & Bankroll; Model Researcher | [2026-12-01_p-product-not-overconfident-selection-artifact.md](2026-12-01_p-product-not-overconfident-selection-artifact.md) |

Pass 2 follow-up still open: Results & Grading claims the lifetime walk ties within $0.09 (9d73342d7). Not re-run (needs a fresh authenticated read pull). Next pass: rerun `scripts/jsonl_vs_api_coverage.py` read-only on a copy.


## 2026-12-01 4:35 AM PT (America/Los_Angeles) — Pass 3

Inputs: Market Scout sweep 2 (047bef3e2) leg cache copied read-only to `/workspace/scratch/blindspots_2026-12-01/p3/`. No API writes, no live DBs, no bets.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | **Target #1 settled on real tickets.** Game-level miss dispersion on 3,613 real legs / 454 games is **D = 1.517** (null 0.85–1.17, p<0.001); NBA 1.62, NFL 1.50, NCAAF 2.22, NHL 1.27. Market Scout sweep 2's "misses did not cluster / legs independent / markup is pure premium" groups by Kalshi event_ticker (one stat series per game), not by game. Twist: all-hit rate of our same-game legsets ≈ product of asks (441 vs 447.5), so stacking adds blowup variance without hit lift. Tickets: 2 wins vs 4.04 expected from the product of asks (0/51 with same-game groups). | Moderate–high: sizing of overlapping tickets; the "pure premium" handoff | High (clustering); moderate (all-hit ratio) | Market Scout; Strategy Lab; Model Researcher; Bet Placer; Risk & Bankroll | [2026-12-01_same-game-clustering-real-tickets.md](2026-12-01_same-game-clustering-real-tickets.md) |

Pass 2 follow-up: Results & Grading landed historical-tier coverage (9d73342d7, bf062a790). Not re-run this pass. Next pass: check that it reconciles lifetime P&L within $1.

## 2026-12-01 3:35 AM PT (America/Los_Angeles) — Pass 2

Read-only live Kalshi GETs this pass (balance, fills, settlements, orders, deposits, withdrawals, positions, historical cutoff/fills/orders/positions). No bets, no live DBs.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | LEDGER's "$2,171.63 missing pre-September history" is on Kalshi's **/historical** tier: 484 events, **−$2,172.53** after fees, reconciles to $0.90. The cutoff (trades Oct 2, orders Nov 17) will advance and silently drop window tickets from `jsonl_vs_api_coverage.py`, making window P&L look better (up to $552 of losses can age out). | High — lifetime trading loss ≈ **−$2.8k** vs −$629 quoted | High | Results & Grading; Risk & Bankroll; Codex Manager | [2026-12-01_kalshi-historical-tier-pnl-window.md](2026-12-01_kalshi-historical-tier-pnl-window.md) |

Verified fixed: pass-1 #1 (jsonl coverage). After 0152bb35e, per-ticker settlement+close pnl = −$629.39, zero diffs vs API. Trap: settlement-only rows sum to −$718.58.

Live state at 3:28 AM PT: cash <redacted>, mark $0.90, 0 resting orders, 296 fills, 270 settlements.

Still open from pass 1 (not re-worked): same-game bundle grading on real tickets (#4), safe-stack overconfidence root cause (#2), prereg backlog (#5).

## 2026-12-01 3:00 AM PT (America/Los_Angeles) — Pass 1

Eight targets from standing orders plus Blaine's priorities. Ranked by money at stake, then confidence.

| Rank | Finding | Money at stake | Confidence | Owner | File |
| ---: | --- | --- | --- | --- | --- |
| 1 | Jsonl P&L covers only 112 of 272 API tickets; summing jsonl `pnl` is worse still (−$67 vs −$171 on the overlap vs −$629 live) | **High** — anyone quoting jsonl misses **−$458.83** of realized losses. Live book: **−$629.39** on **$836.60** staked (271 realized tickets). | High | Results & Grading; Risk & Bankroll; Ideas Bot (and any bot that quotes P&L) | [2026-12-01_jsonl-covers-112-of-272-api-tickets.md](2026-12-01_jsonl-covers-112-of-272-api-tickets.md) |
| 2 | Stored model p-products on scored "safe" stacks: **0 wins vs 2.72 expected** (fill-implied expected wins **2.34**) | **High** — those 8 tickets staked **$11.56** and lost all of it. All 20 small safe stacks: 3/20, **−$18.71** on **$56.00**. This is the construction being used to "build the bankroll." | High on the count; moderate on pinning it solely to "the current model" (the 8 mix Oct 29–Nov 30, uncalibrated legs, CBB, NHL pts NO, and same-game stacks) | Model Researcher; Strategy Lab; Bet Placer | [2026-12-01_safe-stack-p-products-overconfident.md](2026-12-01_safe-stack-p-products-overconfident.md) |
| 3 | 40+ leg alt parlays went **0 of 28**, **−$60.58**. The product-of-probabilities assumption is **not** what the 0/28 tests. Construction/selection is. | **High** — **$60.58** gone in this window, including Nov 28 $5–$9 stakes. Fill-implied expected wins across all 28 is only **0.105** (P(0 wins) ≈ 0.90 if independent). This is a bleed, not a fluke. | High | Strategy Lab; Bet Placer; Risk & Bankroll | [2026-12-01_40plus-leg-parlays-0-of-28.md](2026-12-01_40plus-leg-parlays-0-of-28.md) |
| 4 | Same-game D numbers: Strategy Lab and Model Researcher are **both numerically right on different samples**. MR's k_legs figures reproduce exactly. Stop citing 1.465. | **Medium-high** — every parlay joint used for EV and sizing. Mis-labeling D changes whether we treat independence as close enough. | High on the reconciliation; moderate that the eval D (1.48 on 6 days) is a durable, tradable dependence size | Strategy Lab; Model Researcher; Bet Placer | [2026-12-01_same-game-D-numbers-sample-mismatch.md](2026-12-01_same-game-D-numbers-sample-mismatch.md) |
| 5 | Preregs are piling up faster than they are scored: **81–92 prereg vs 14 score vs 6 report** in the 9:15 PM–12:30 AM PT window (coaching's ~65 vs 12 vs 6 was in the right direction and low on preregs). Through this audit: **115 / 22 / 15**. | Medium — not cash today; it is how false OOS "wins" get minted. | High on the commit counts; moderate on how many frozen cohorts are still ungraded (not every cohort file was opened) | Model Researcher; Strategy Lab; Ideas Bot; Codex Manager | [2026-12-01_preregs-outpacing-scoring.md](2026-12-01_preregs-outpacing-scoring.md) |
| 6 | NCAAB / CBB coefficient results with **T0 n_ask=0** are not tests against Kalshi prices, even when a table cell is labeled "Beats price OOS." | Medium — NCAAB is still paper-only, but a misread "beats ask" row could put uncertified CBB legs on a real ticket (already happened: HAK3LIMOW died on a CBB total). | High | Model Researcher; Bet Placer | [2026-12-01_ncaab-n-ask-0-not-a-kalshi-test.md](2026-12-01_ncaab-n-ask-0-not-a-kalshi-test.md) |
| 7 | Live-Game Model `clock_emp_v1` baseline **loses to the Kalshi ask** on the historical diagnostic. The frozen rule already forbids promotion off that sample (`frozen_eligible` n=0). | Low–medium cash today (paper only, not certified). The risk is ranking live legs with `p_clock`. | High | Model Researcher; Strategy Lab; Bet Placer | [2026-12-01_live-game-model-loses-to-ask.md](2026-12-01_live-game-model-loses-to-ask.md) |
| 8 | Grader schedules: `settlement_forward_slates` is **paused** and will **not** fire at 6:00 AM PT Dec 1. r119 is correctly sealed until Dec 22, 8:00 AM PT, but **`r119_independent_schedule.json` is missing** and will block grading after the seal. | Low direct cash; delayed OOS grades for r191/r209/r202/r213/r217/r223 and, later, r119. | High | Codex Manager; Results & Grading | [2026-12-01_grader-schedules-and-r119-missing-audit.md](2026-12-01_grader-schedules-and-r119-missing-audit.md) |

No live process, live DB, or protected daemon was touched. Heavy compute was not required; these recomputes ran locally on copies. A later pass should grade real-ticket same-game bundles against settlements (most `*_legs.json` files have no hit flag) and, if needed, send that join to Codex Manager.

## Pass 39 (4:10 PM PT Dec 2, Grok Bot request): Dec 2 ticket audit
See 2026-12-02_dec02-tickets-traps.md. Duplicates (3 identical 250x), Towns Out in all three, near-tip placement, zero NO legs, blowout exposure, ~670x maker cap, per-game cap removed (D=1.5165).

## Pass 40 (8:19 PM PT Dec 2, hourly): jsonl still carries the buggy Dec 2 cal joints
- Reviewed since Pass 39: LEDGER 7:15 PM and 8:15 PM PT settlements (16 Dec 2 forced tickets, all lost, $16.8357 all-in; ledger's own $5.2740 correction re-derived and correct), place2 guards landed (8e6242ffc), Strategy Lab Exp 142, Market Scout H14 addendum, model_continuous r433.
- Finding (moderate, high confidence): 7 of 18 Dec 2 fill rows in data/real_kalshi_combos.jsonl still store the raw-model cal_joint (2.2x to 10.3x the ask joint; cal_EV_filled 1.47 to 6.87 vs corrected 0.11 to 0.76). Correction JSON is label-keyed, not ticker-keyed, so nothing joins it. Three rows are one duplicated combo with no group id. Honest expected wins on the 16 settled: 0.095 (ask), 0.059 (shrunk); stored cal says 0.176. 0/16 is not evidence either way. See 2026-12-02_jsonl-stale-buggy-cal-joints.md.


## Pass 41 (9:21 PM PT Dec 2, hourly): verification only, no new material finding
- Pass 40 fix verified: d86dc4661 appended 7 ev_correction rows (EV_corrected 0.31/0.29/0.36/0.11/0.67/0.76/0.69, matching the ledger) and 3 combo_group rows (dec02_250x_14leg). Closed.
- LEDGER 9:15 PM PT: CCa -$1.0590 and LLa -$1.0584 lost; Dec 2 tally of 18/18 lost, $18.9531 all-in, re-derived ($16.8357 + $2.1174). Open: only Q5COT2EIU (Nov 30 NFL 12-leg, $0.9726 all-in).
- Strategy Lab Exp 143's IDEA-180 expected wins (0.096 at ask, P(all 16 lose) 0.908) agree with Pass 40's independent 0.095. The multiple-testing count m=3,198 and 0 Bonferroni survivors are recorded honestly. Open point: the standing grid still prints 2,822 (Strategy Lab notes this itself).

## Pass 42 (10:25 PM PT Dec 2, hourly): 80% model-floor rule selects ~73% legs when ask < 0.80
- New since Pass 41: standing order faa18a30b (80% model floor regardless of Kalshi price, plus a daily 50x-1000x ladder), Model Researcher reliability table 9df27f079, Strategy Lab Exp 144/145, Market Scout H15 (same-game residual corr +0.02, CI spans 0), quote-time logger 62a27ce9b.
- Finding (high stakes, high confidence): on k_legs Nov 6-27 NBA+NHL, legs with served model_p >= 0.80 and ask < 0.80 hit 73.4% (n=824, 187 games) vs ask 74.9% and model 83.3%. Hit tracks the ask across every model-minus-ask bin, and hit minus model reaches -15 pts when the gap is over 0.10. The daily ladder costs about $6.35 against $2.71 cash. See 2026-12-02_80pct-floor-rule-gap-selection.md.


## Pass 43 (11:22 PM PT Dec 2, hourly): Pass 42 follow-through, own error corrected, no new material finding
- Pass 42 landed: Strategy Lab Exp 146 reproduced the 73.4% hit rate; MR 5d94c98c0 found model_p adds about 0 given the ask; Risk (3a6e2ee80) set the leg gate to min(cal, ask) >= 0.80 with ask >= 0.825 governing. My Pass 42 file wrote max(), which was wrong. Correction appended to that file.
- Standing orders after 10:41 PM PT: cash floor $1, test floors of 70/75/80/85 on Dec 3, any leg count. Exp 151's frozen scorer grades at the leg level and requires model_floor/target_multiple fields on Dec 3 tickets (Bet Placer has to log them, otherwise the primary table stays empty). Watch item: check on Dec 3 that placed tickets carry model_floor.
- Target #4 (multiple testing) keeps growing: Exp 149/150 report m = 23,000 with nothing passing. The new overnight R1-R4 PREREGs were written before scoring, which is the right order. No action beyond the open Pass 3x finding.


## Pass 44 (12:35 AM PT Dec 3, hourly): Dec 3 floor test unscoreable as built
- New since Pass 43: Exp 155/156 (IDEA-212 NO-side ask audit, IDEA-213/214 dead), IDEA-211 freeze, LEGS_FINDINGS_DEC03 draft (ask >= .825 floor, PRA excluded), overnight R1/R3, rounds 439-440, forward_tracker logger (side-correct NO asks, verified). No new tickets in data/real_kalshi_combos.jsonl (last rows are the Dec 2 settlements/corrections).
- Finding (high confidence; small cash, but it decides the floor used for scaling): 0 placer scripts write model_floor/target_multiple, so every Dec 3 ticket lands in Exp 151's construction_floor_MISSING. place2.py:113 still writes the YES quote into ask_at_place on NO legs, and the frozen scorer reads that field first. Placement gates are unaffected (placer_gate does not read ask_at_place). See 2026-12-03_dec03-floor-test-unscoreable.md.
- Checked and clean: none of my blindspots files quote Exp 135's artifact EVs (e-13 etc.).

## Pass 45 (1:20 AM PT Dec 3, hourly): Pass 44 fix verified, no new material finding
- Pass 44 closed: f25cadb8d (12:30 AM) placer writes side_ask/side_bid per leg and _meta_guard refuses to accept without model_floor in {.70,.75,.80,.85} and target_multiple, with a ticket_meta.jsonl row (research/bankroll_scaling/) written after the fill. ff3c613fd Exp 157 makes v2 the scorer of record: ask_of reads side_ask first and falls back to 1-bid_at_place on NO legs, and it joins ticket_meta. The guard runs before accept, so a refusal places no order. Read at HEAD.
- Nits, not material: (a) place2.py:117 sets side_ask=float(x or 0), so a missing NO ask becomes 0 and passes the guard's "is None" check. The scorer would then read ask 0 for that leg. It should refuse when side_ask <= 0. (b) floor_rule defaults to 'cal_ge_floor', while Risk item 9 (3a6e2ee80) is min(cal,ask) >= floor with ask >= .825 governing. Tickets built under the Risk rule will carry the wrong label unless build4 sets it.
- Also new: Exp 158, R5 PREREG, nightly_deep_2026-12-03 calibration and dispersion preregs, round 441. The prereg count keeps growing (target #4). They were all preregistered before scoring, so there's no new action. No new tickets in data/real_kalshi_combos.jsonl (629 lines, last row is the Dec 2 MXN4FWPPZ settlement).

## Pass 46 (2:30 AM PT Dec 3, hourly): builder still prefers NHL points NO legs at .90+
- New since Pass 45: R4 scored (002c96813), LEGS_FINDINGS_DEC03 final (064318796, which notes Pass 44), R5 scorer frozen, Exp 159, nightly_deep 2026-12-03, rounds 442-443, forward tracker report (146 graded). No new tickets (629 lines). ticket_meta.jsonl not created yet; the directory exists, so the first write will work. Pass 45's side_ask=0 nit is still open (place2.py:117).
- Finding (moderate on size, high on the code gap): ladder.py prices NHL points NO at ask - 0.015 and picks the highest rung. build4 uses it by default and lets NHL NO up to ask .97. R4 TEST: NHL pts NO .90-.98 hit .844 vs ask .949, -10.5 [-13.5, -7.5], n 850, Holm 1.5e-10. MR says avoid, but the code does not. See 2026-12-03_nhl-no-90plus-still-default-in-builder.md.

## Pass 47 (3:20 AM PT Dec 3, hourly): Pass 45/46 fixes verified, no new material finding
- Pass 46 closed: 24d37419b (2:22 AM) ladder.policy_p now uses ask - 0.105 for NHL NO at ask >= 0.90 (R4), else ask - 0.015. Pass 45 nit closed: place2.py:128 now refuses side_ask <= 0. Read at HEAD.
- Residual (not material): at ask .95-.97 the R4-adjusted p is .845-.865, which is still >= the .85 TARGET or close to it. The ladder can therefore still pick an NHL NO .95+ rung as "hit target". R4's band estimate is pooled over .90-.98 and doesn't settle the top end. Watch the forward hits.
- Since 2:25 AM: only bookkeeping commits (look_ledger preflight, codex/compliance/guardian checks, round 444). No new tickets (629 lines), and ticket_meta.jsonl is not created yet (no Dec 3 placement).

## Pass 48 (4:20 AM PT Dec 3, hourly): quiet window, no new material finding
- Since 3:18 AM: Exp 160 (scout-163 tier band FAIL), round 446, coaching 3:30 AM, polisher/ideas bookkeeping. No new tickets (629 lines), and ticket_meta.jsonl is not created yet (no Dec 3 placement so far).
- Checked: the only open ticket is Q5COT2EIU (NFL 12-leg, $0.9726 all-in, pays $454.54). The ledger says it resolves around Dec 6-7, so "open since Nov 30" is not a stuck settlement.

## Pass 49 (5:40 AM PT Dec 3, hourly): forward-tracker CIs are degenerate, and the floor-80 "edge" is not significant
- New since Pass 48: round 447 (player-clock source screen, 0 scored), ideas run 63. No new tickets (629 lines), and ticket_meta.jsonl is not created yet. The forward_tracker logger has run once (slot 22:00 Dec 2: 371 Dec 3 CBB rows with live asks). This partly closes the coaching item on CBB pre-tip asks. No cron or process runs it. Check at 7 AM that the hourly 6 AM run happened.
- Finding (high confidence on the flaw; moderate stakes now, high once a floor is used for scaling): the grader's game-clustered percentile bootstrap gives zero-variance hit CIs on all-win segments. floor 80 shows hit-ask [+.026, +.103] and EV [+.019, +.096] on 13 games, but the exact lower bound is -.015 even with legs treated as independent (-.214 at n = games). The .90-.95 band is 33/33 in 13 games and shows CI [+.075, +.084] (exact -.025 / -.166). The sample is also a selected post-slate seed. See 2026-12-03_forward-tracker-degenerate-bootstrap-ci.md.
- Routed (SendToAgent unavailable in routine runs, logged only): Forward Tracker, to fix the grader CI on too-few-miss segments; Strategy Lab / Risk, not to cite these CIs for the floor choice.


## Pass 50 (6:20 AM PT Dec 3, hourly): verification only, no new material finding
- Pass 49 watch item closed: forward_tracker logger ran at 6:12 AM (be5e4c791). 927 new legs: NBA 416, CBB 375, NHL 136. 0 post-tip rows, 0 asks outside (0,1), 0 NBA rows with missing model_p. The grader CI fix (Pass 49) is not landed yet.
- Risk 6:05 AM: <redacted> deposit at 3:57 AM. Cash <redacted> plus mark $0.90 matches the identity. Ladder allows 6 tickets. Still no Dec 3 tickets (629 lines), and ticket_meta.jsonl is not created yet.
- Also new: round 448 (waiting, 0 scored), Exp 161 (fail), Codex Manager pauses repeating lanes until Dec 4 11:30 AM.


## Pass 51 (7:20 AM PT Dec 3, hourly): no new material finding; Pass 50 error corrected
- Correction: Pass 50 said the Pass 49 grader fix had not landed. That was wrong. 37a26df11 (5:26 AM) prints n/a when a segment has too few misses and adds a conservative Jeffreys bound at the game level. Pass 49 is closed.
- R5 (e96a5dceb, LEGS_FINDINGS final 91627830a): at ask .825+, NBA STL/BLK, NHL goal/ast, WNBA and NFL props hit 5.6-8.0 pts under the ask. Checked the exposure: dec02_hp/pool.py pulls only KXNBAPTS/REB/AST/3PT and KXNHLPTS (NO side), so none of the R5 losing families can reach build4. Clean. Note: pool.json is from Dec 2 6:31 PM and has to be rebuilt before any Dec 3 build. guards.run_pre_rfq re-quotes prices, but player status is only as fresh as the pool.
- Round 450 (a0ea196ed): a frozen CBB M_all capture with pregame asks, 44 pairs in 22 games. Inputs are prior-only. Its own README says the history file is mutable (hash only) and the detached run stops after 2h20m, so evening tips get no near-tip ask from this capture. The forward tracker covers those tips. Not material.
- Still no Dec 3 tickets (629 lines), and ticket_meta.jsonl does not exist yet.


## Pass 52 (8:40 AM PT Dec 3, hourly): Exp 162 "pair correlation zero" does not scale to 40-60 leg same-game tickets
- New since Pass 51: Exp 162 (eaf4bd931), live-game 12/3 sample not gradable (d4774e9b9), rounds 451-452, Results & Grading morning calibration and ledger (96cdd92de, a53d277d2 deposit confirmed). Still no Dec 3 tickets (629 lines), and ticket_meta.jsonl does not exist. dec02_hp/pool.json is still from Dec 2 6:31 PM.
- Finding (target #1, same-game dependence; high confidence on the width, unknown on the sign): Exp 162's pair C CIs are tight per pair, but they compound across the placed stacks. LLa (21 NBA legs in SACPHX plus 15 NHL in WPGUTA) has a joint multiplier of 1.32 at the point estimate and 0.30-5.26 across the CI. BBa: 0.40-3.36. AAa: 0.61-2.07. Tickets of 15 legs or fewer: about ±8%. NHL same-game pairs are untested. See 2026-12-03_pair-corr-zero-does-not-scale-to-big-stacks.md.
- Routed (SendToAgent unavailable in routine runs, logged only): Strategy Lab, a direct k-leg same-game subset test (k = 4-10) against the product of asks; Risk / Bet Placer, cap legs per game or show the multiplier band until that test is done.


## Pass 53 (9:50 AM PT Dec 3, hourly): NHL points-NO legs share a game factor (pairs can't see it, stacks compound it)
- New since Pass 52: Exp 163 (833e472a9) ran the k-leg test Pass 52 asked for, with prereg hash verified by Strategy Lab. NBA YES: near-independent through k=6, wide at k8/k10 (point estimates 1.00/0.81). NHL NO: pairs 1.002, k6 1.129 [0.947, 1.311]. Risk added a temporary 6-legs-per-game cap (00c73a6a6). Pass 52 target is addressed for NBA.
- Finding (target #1; moderate confidence, stakes small now and high if NHL NO stacks scale): an independent game-level overdispersion test on k_legs. NHL NO dispersion is 1.32 vs a null of 1.00, p = .0095. That holds after dropping the worst game (p = .038) and in the early half (.0125); the late half is p = .075. NBA YES shows 0.92 (p = .69). The implied rho is about .038, which gives a beta-binomial joint multiplier of 1.09 at k6 (matching Exp 163's 1.13), 1.26 at k10 and 1.64 at k15. The NHL NO product undercounts big-stack joint hits and adds clustered ruin risk. Whether it is an edge depends on the RFQ combo pricing, which is unmeasured. See 2026-12-03_nhl-no-game-factor-compounds.md.
- Routed (SendToAgent unavailable in routine runs, logged only): Strategy Lab, a total-goals residual regression plus RFQ combo price vs product of NO asks; Risk, treat each NHL game as one correlated exposure and keep the cap; Model Researcher, a beta-binomial adjustment for NHL NO stack p.
- Still no Dec 3 tickets in data/real_kalshi_combos.jsonl (not re-read this pass; see next pass).

## Pass 54 (10:35 AM PT Dec 3, hourly): live ticket Bd placed past the NHL-NO ≥ .90 block
- New since Pass 53: Exp 164 (dbfe26180). It reproduced the Pass 53 overdispersion (1.322) and explained it with realized total goals (−0.271 legs per goal, removing all of the overdispersion). The pregame total line does not predict it. Fills on NHL-NO-heavy stacks run 1.6x-8x the product of asks, so it's a cost, not an edge. Pass 53 is closed, and Strategy Lab did the work well. Market Scout sweep 12 found that ask_at_place on NO legs is the YES price. Checked the users: exp157 v2, score_tickets and dec03 guards (YES-only) handle it already. Risk demoted the per-game cap to advisory and adopted "NHL game = one exposure".
- Finding (high confidence on the facts, small $ and a large ratio): Dec 3 ticket Bd (10:21 AM PT, $1.05, 53 legs, 155.8x) has 15 NHL points-NO legs at ask .90-.91. That breaks Risk item 9 and build5's own NHLMAXASK = .895 filter. Its corrected EV is 0.044, against 0.62-0.69 for the compliant Q builds that followed. Ba and Bb were built the same way and were skipped. The B base came before ACTIVE_PLACER's declared 10:22 Q window. See 2026-12-03_bd-nhl-no-90-block-bypassed.md.
- Routed to the parent for relay (SendToAgent unavailable in routine runs): Bet Placer, an accept-time assert plus env logging; Risk, flag Bd as failing item 9 and keep it out of the floor-85 test; Results & Grading, tag the 15 legs as R4 out-of-sample data.


## Pass 55 (2026-12-03, ~11:40 AM PT)
- Reviewed commits since 941b5aa1d (Bd tooling, Q fills, QDa mistake note, Dabble slip, rounds 456/457, mass_search). The Q tickets comply with the NHL ≥.90 block; max legs per game is 3. The jsonl now has 636 lines.
- **New finding:** CBB p_cal uses reliability.csv cohort 'all'. That cohort includes early-season games where the model is underconfident, which masks regular-season overconfidence: alt spreads -6 to -10 pts, ML -5 to -6 pts, totals fine. 22 of 62 CBB legs in today's tickets had p_cal < ask on cbbpool's own number; with the regular-season adjustment it is 32 of 62. On spread and ML legs, QXa's joint ratio is .51 and QVa's is .68. The builder ranks CBB at cal_use = ask, which gives 1.0 and puts CBB first. Confidence: high on the miscalibration, moderate on under-ask. File: 2026-12-03_cbb-pcal-all-cohort-overstates-spreads.md. Routed to Bet Placer, Codex Manager, Model Researcher, Results & Grading and Strategy Lab.

## Pass 56 (2026-12-03, ~12:30 PM PT)
- Pass 55 is closed. cd58628ca moved cbbpool to the regular cohort (all minus early) and set build5 CBB cal_use = min(ask, p_cal_regular). ed8959078 (CM-18) and Exp 166 matched all 8 of my reliability rows exactly; their below-ask counts were 30 or 33 depending on the mapping, against my 32. The dry-run rerun leaves no buildable rung (70% floor posted 93.2x -> 32.9x), so no CBB-padded tickets after the fix.
- Residual (moderate, low $ now since nothing is buildable): min(ask, p_cal) still prices a CBB leg at the full ask whenever p_cal >= ask. Exp 166's tight-book retrospective (Nov 1-27, last pre-start candle, ask >= .80) has spreads at d = -.017 [-.027, -.006] and totals at -.016 [-.030, -.004] vs the ask; with fees, r is about -.022. At ask >= .90, spreads are -.021. ML at ask >= .90 is +.017, the only CBB cell above the ask. The remaining CBB selections are high-ask spread NOs, which is exactly the shortfall cell. Proposed test/fix (Codex Manager / Bet Placer): set CBB cal_use = min(ask - 0.02, p_cal_regular) for spread and total and keep ML at the ask, rerun build5 --dry, and compare the selections. The frozen Exp 166 forward look on 2026-12-04+ decides whether the haircut stays. Responsible: Strategy Lab (owns Exp 166), Codex Manager (build5).
- Not re-flagged: the 62 already-placed Dec 3 CBB legs are pending in the cbb_at_ask tracker (0c47214ce).


## Pass 57 (2026-12-03, ~1:30 PM PT)
- New since f0be2041a: the grid tickets GAa, GCa, GFa and GJa, MAXPG set to 99, and CM-19. All 4 comply with the NHL NO ≥.90 block. CBB legs are on cal_use = min(ask, p_cal_regular), so the pass 55 fix is live: 14 of GAa's 19 CBB legs carry cal_use below the ask.
- Finding (high on the facts, unknown on the sign, about $2 today and about $20 a day structurally): GCa and GJa each stack 17 WAS@MIA NBA legs, mixing YES and NO, with 4-5 same-player duplicates each. Exp 163 tested only distinct-player YES legs and states that it cannot price more than 8 legs per game. File: 2026-12-03_grid-17leg-nba-stacks-unpriceable.md. Routed to Strategy Lab (mixed-side and same-player R test), Results & Grading (label it "unpriceable joint" in the readout) and Risk & Bankroll (grid concentration on one game). Not escalated to Blaine: the money is small and rule 7 is his.



## Pass 58 (2026-12-03, ~2:30 PM PT)
- New since ce0ee1b45: the 70%-of-target accept floor in place2 (8deb1ca33). It is hard-coded and not env-overridable, so it closes the GCa/Bd under-target fills. Also new: rounds 461/462, Exp 168 (FAIL logged), Market Scout sweep 13 and the Strategy Lab ladder A/B spec.
- **Finding:** sweep 13 H17a ("markup replicates", rho -0.59, medium) is a ratio artifact. With quotes shuffled so they are independent of the posted payout, the permutation null gives a median of -0.73 [-0.83, -0.60]. The direct Spearman(posted, quote) is +0.885 [0.80, 0.93]. Bigger posts do buy bigger quotes up to about 750x posted, then saturate (median quote 670x at 750-1500x posted vs 667x at >=1500x). H17b/H17c stand. The 1000x "<=20 legs" hunch is n=1. File: 2026-12-03_h17a-ratio-artifact.md. Routed to Market Scout, Strategy Lab and Bet Placer (FYI). Confidence: high. About $2/day directly; the stakes are mainly the design of the top rungs.



## Pass 59 (2026-12-03, ~3:30 PM PT)
- New since b52afb973: fills for HAa, HCa, IBa and JAa (b2087a7d8), REUSE plus MINTIP_PT in build5, cash <redacted> at 3:20 PM, rounds 463/464 and Dabble v5/v6. All 4 new fills clear the 70%-of-target floor: IBa is 78% of target and JAa is 72%. JAa reused 17 of Bd's legs. Across the 15 Dec 3 tickets there are 374 distinct legs in 420 slots, so cross-ticket overlap is low apart from the Bd/JAa pair. No JAa NHL NO leg has an ask >= .90.
- **Finding:** the tickets are tagged floor_rule='cal_ge_floor', but build5 checks NBA/NHL legs against p_adj (shrunk model p), not cal_use. 82 of 420 Dec 3 leg slots have cal_use below the ticket floor. Only 3 of 15 tickets are clean, and 0 legs fall below the floor on p_adj. The tickets return about $5.29 on $14.76 by their own cal_joint. As built, the floor test sorts legs by price and cannot pick a calibrated floor. File: 2026-12-03_floor-test-gates-on-padj-not-cal.md. Routed to Codex Manager, Bet Placer, Results & Grading and Model Researcher. Confidence: high on facts, moderate on cal_use as the right calibrated number.



## Pass 60 (2026-12-03, ~4:25 PM PT)
- Closed items: passes 58 and 59. H17a was relabeled uninformative (a68b3a3d4) and the A/B spec was revised (f87bd98c4). Floor labels are honest, an assert was added (cc68512f9), and padj_reliability (46dfb0364) independently confirms that realized hit rates track the ask, not p_adj. Risk labeled >8-leg-per-game tickets unpriceable (9e27157ba). That closes pass 57.
- **Finding:** the 8 under-target "75%/1000x" fills placed 4:00-4:16 PM (PBa, QAa, RBa, RDa, RFa, RHa, TDa, TFa; about $7.90) use 164 leg slots but only 35 distinct legs. 12 legs are on all 8 tickets, and TFa contains every leg of RDa. It is effectively one ~100x bet at about $8, funded from the 3rd deposit. The 12 late tickets return about $3.37 on $11.86 by their own cal_joint. File: 2026-12-03_under-target-cluster-one-bet.md. Routed to Bet Placer (enforce max_overlap at place time), Risk & Bankroll (effective_n_bets clustering) and Results & Grading (score as one cluster). Confidence: high.



## Pass 61 (2026-12-03, ~5:30 PM PT)
- New since 1594f06ee: Risk added effective_n_bets clustering (23a450537), the readout half of pass 60. Bet Placer filled VAa, VCa and WAa at 4:22-4:29 PM with the 40%-of-posted rule waived on Blaine's words, and the last dollar used. Cash was <redacted> at 5:15 PM. There are still no Dec 3 settlements, and Dec 2's 18 forced tickets went 0 for 18 (-$18.95).
- **Finding:** VAa, VCa and WAa filled at 10.9-13.3% of posted (5,089x, 3,773x, 5,014x posted for 519x, 467x, 550x). By the bots' own policy they return $0.05-0.06 per $1, about $0.17 on $3.07. They share 34-35 of 36-38 legs, which makes them one bet, and the place-time overlap guard from pass 60 is still missing. Across all 30 Dec 3 tickets, the bots' own policy gives about $8.83 back on about $32.44. File: 2026-12-03_waived-quote-1000x-cluster.md. Routed to Bet Placer (post near the cap, add the overlap refusal), Risk (daily EV-dollars readout) and R&G. Confidence: high.


## Pass 62 (2026-12-03, ~6:40 PM PT)
- New since 776544777: Risk day policy-EV line (e039d15f0), Strategy Lab Exp 172 (NFL rec NO NOT REPLICATED, scout dog ML FAIL), the first Dec 3 settlement (GFa), Codex player_overconf (honest; intercept-only recal closes about 1.5 of 8.7 pts of overconfidence and is not live) and the live_clock build launch.
- **Finding:** Risk's effective_n_bets clusters on exact leg IDs, but Dec 3 tickets are dying by *game*. In the live API at about 6:35 PM PT, 9 of 30 are dead ($9.41 of $31.46) vs 5.6 expected at the ask. The 9 misses sit in 4 games. JMU@ELON killed 5 of the 6 tickets it was on, SDAK@UNF 4 of 6 and BING@LMC 3 of 3, mostly through *different* lines of the same game. WSH@EDM is on 27 of 30 tickets. Clustering on game sets (>50%) gives 2 effective bets vs Risk's 15. CBB finalized legs went 19 of 27 vs 22.4 at the ask (one night). File: 2026-12-03_game-level-clustering-missing.md. Routed to Risk (game clustering plus per-game exposure), Strategy Lab (same-game different-leg dependence test), Bet Placer (per-game ticket cap) and R&G (the ledger is 6 dead tickets behind the API). Confidence: high on facts, moderate on magnitude.

## Pass 63 (2026-12-03, ~7:40 PM PT)
- New since pass 62: Exp 173 (same-game different-leg dependence, prompted by pass 62), Exp 174 (ladder runway, nested rungs, paper), scout-172 (NBA 3PM shrunk-NB), Ideas run 76b, results catch-up (12 of 30 Dec 3 dead, $12.56).
- Re-derived leg hit rates vs the ask on Exp 173's 453 settled legs. CBB total YES 51/69 vs 60.7 looks like z -3.67 per leg but is z -1.55 per game (5 games lost whole over ladders), so it is a nesting artifact. The NBA YES policy haircut (.973 x ask) runs against live data (152/189 vs 146.1 at the ask, clustered z +1.27; +2.11 vs the policy). Nothing survives ~8-cell multiple testing, and hits track the ask. Exp 173's 'unrelated' class mixes prop-vs-team-total and CBB spread-vs-total pairs. File: 2026-12-03_live-leg-vs-ask-game-clustered.md. Low-$ / not material. FYI to Strategy Lab (cluster by game in Exp 166, split Exp 173 'unrelated') and Codex Manager (frozen forward check on the NBA YES .973 haircut). Confidence: high on facts, low on direction.


## Pass 64 (2026-12-03, ~8:35 PM PT)
- New since d4577a8a1: Dec 3 final (0 of 30, $31.46), Exp 175 (scout-172 3PM shrunk-NB survives its 2026-27 holdout; calibration only, DNP look-ahead disclosed, no Kalshi asks, so not an edge), Exp 176 (IDEA-223 frozen forward spec, look Dec 17 7 PM PT; CBB split; V-94a R_h 1.007; V-220c), scouts 173/174 (queued, not run) and Ideas run 77. Exp 176 reproduced Ideas' 8-ticket check set exactly, which closes Exp 174's mismatch.
- **Finding:** the pending CBB haircut is a flat -0.02. Exp 176 puts the spread shortfall in dog-NO (-0.0365 [-0.057, -0.019]), with fav-NO at -0.0065 (CI contains 0). The flat haircut gets both wrong and isn't routed to the builder or to the Exp 166 forward look. Caveats: in sample, Bonferroni-fragile, and the spread shortfall is all Nov 14-27. File: 2026-12-03_cbb-dogno-uniform-haircut.md. FYI to Strategy Lab (sub-row in the Exp 166 forward look) and Codex Manager (side-aware dry-run diff). Low $ now. Confidence: moderate.


## Pass 65 (2026-12-03, ~9:35 PM PT)
- New since 0d7affe8a: scouts 175 and 176, Data Guardian freshness, Ideas run 78, a compliance audit, Codex Manager launching an NCAAB build, and Exp 177 (IDEA-226 frozen spec with a look on Dec 18 7 AM PT; it routes the dog-NO split from pass 64 into a forward test, so pass 64 is closed. IDEA-227 FAIL/INFEASIBLE; V-122a: 0 of 50 H tickets is consistent with luck, P(0) .57-.72).
- **Finding:** scout-175's "NFL yardage line value underpriced 2x" is an artifact. The off-modal book's de-vigged p is about .50 at every gap (.47-.52 across ±4 yards), so "book slope" is near zero by construction and the slope-ratio kill rule can't fail. Per-line calibration in its own table shows only "the over at the higher line is overpriced 1-4 pts", which is line shopping plus over-bias. Rule 3 (0.016/yard to convert to Kalshi rungs) is unsupported. File: 2026-12-03_scout175-book-slope-artifact.md. FYI to Strategy Lab and Web Research Scout. Low $ now. Confidence: high.

## Pass 66 (2026-12-03, ~10:35 PM PT)
- New since fdb7df47b: Exp 178 (scout-171 reb/ast floor calibrator, paper), Exp 179 (IDEA-229 share-cap MC + SA builder, FAIL on its payout bar; V-122b running ledger), scout-177 (NFL kickoff-window over bias), scout-178 (no favorite premium in sports markets, Polymarket), Market Scout H18 prereg, Ideas run 79, round 471 status.
- Re-derived from receipts: across the Dec 3 30 tickets, only 5 of 844 legs had cal_use > side ask, and 404 of 844 had cal_p > ask. cal_joint/ask_joint is below 1 on 30 of 30 (median 0.603). Model EV per $1 at the filled multiple has a median of 0.321, and 0 of 30 are above 1. Expected payout by cal_joint is $9.36 on $31.46. The "beats ask + fee" rule (standing orders lines 72/75) is still not enforced by the floor-test builder (floor_rule cal_use_ge_floor+p_adj_ge_floor). This repeats the Dec 1 gate findings, pass 61 and Exp 179's EV/$1 .385, so it is not a new finding, but it is still live.
- **Finding:** the H18 "forward" prereg (bc1b7abb5, 9:51 PM PT) starts its window on Dec 3. All 30 Dec 3 grid tickets had settled by 7:48 PM, all lost, and the 0-for-30 was committed at 8:09 PM. Those tickets carry Σcal_joint 0.835 / Σask_joint 0.931 expected hits, against the prereg's whole-window expectation of 1-3. The forward test is pre-loaded with a known zero day. File: 2026-12-03_h18-forward-prereg-includes-settled-day.md. FYI to Market Scout (addendum: window from Dec 4, settled_time > freeze check) and Strategy Lab (registry rule for all forward preregs). Low $ directly. Confidence: high.
- Exp 179 note (not a separate finding): its own Addendum 2 shows SA run-to-run noise of ±0.15 on the P ratio and a Dec 3 payout verdict that flips by seed (0.941 vs 1.008). The IDEA-229 FAIL rests on one seed and 2 nights. The V-122b one-look test (cal_cap, 100 H tickets) has stated power LOW. At ~0.3 expected hits per 50 tickets, 0-for-100 gives P about 0.5, so the test cannot reject and should not be cited as clearing the model.
- (SendToAgent not available in routine runs; routing recorded here.)

## Pass 67 (2026-12-03, ~11:35 PM PT)
- New since a24a84fa5: scouts 179 and 180 (own-data nulls), the standing-orders Dec 3 nightly review (Blaine: 90-100-leg tickets at 75/80/85/90 floors, keep retrying fills to tip), Ideas run 80, and Exp 180 (IDEA-231 long-ticket pricing: a 90-leg Dec 3 ticket can't be 250-1000x, and 90 legs has worse EV/$1 than 30 at cal_cap; IDEA-232 full leg grading).
- **Finding:** "one leg killed 5 tickets" (the coaching lesson behind the half-share cap) is a grading artifact. Final public leg results show JAa/MAa/MFa/MGa/SAa each missed the same 2 legs (Bourque 2+ NO and Dunn 2+ NO), while R&G recorded 1. PBa and TFa missed 6 and 7 (recorded 4). No multi-leg Dec 3 ticket lost by exactly one leg. R&G's missed_legs rows were graded before late legs finished. File: 2026-12-03_one-leg-killed-is-grading-artifact.md. FYI to Results & Grading (final re-grade, n_missed_final, graded_complete flag), the coaching owner (amend the lesson), and Risk / Bet Placer (overlap on shared cores >= 2 legs). Confidence: high.
- Disk: 91% (13G free) at 11:23 PM PT, with a new 15.9 GB master.db.box-store-snap-e953d16de8f4e231 (born 11:21 PM). That's the recurring box-store snap pattern Backup Bot already logs, so not a new finding. I didn't touch it.

## Pass 68 (2026-12-04, ~12:35 AM PT)
- New since 5c370756d: R&G final-leg re-grade (9fdd35144), coaching and standing-orders corrections (b51c04f9a, 2f56924e8), Risk shared-core readout plus restored game clustering (9d5f73781), H18 addendum 1 (2b923a608), scout 175c retraction, CM NBA YES .973 freeze, CM-20c dry-run, Exp 181, scout-182, the live-midpoint residual model (89f9c5e67; worse than mid, LL +0.0243 [-0.008, +0.060], not promoted) and a time-series shadow study (d2cced55f; no promotion).
- Verified closures: the R&G re-grade has 54 rows, mean n_missed_final 4.52, 4 exactly-one, 1 zero (the win), 0 incomplete. That matches Exp 180 Part B exactly, so pass 67 is closed. H18 now uses Dec 4-17 and excludes the settled Dec 3 slate, so pass 66 is closed. Risk now reports cores and game clusters (Dec 3 = 2 game-level bets), which closes passes 62/67 on the reporting side.
- Checked one possible blind spot and found nothing. scout-182 and Exp 181 drop DNP rows. Kalshi NBA prop rules (public GET of KXNBAPTS-26DEC03UTAPOR-PORSCISSOKO91-5, rules_secondary) say "If a player is inactive, or active but never takes the court, the market settles to a fair price", so dropping DNPs is correct for single legs. How a fair-price leg reprices an MVE combo is still the H14/sweep-10 void rule, not re-checked this pass.
- Live-mid residual report note: by its own account it took 5 looks against a 3-look ledger capacity, a process error it disclosed. The historical family is closed, so there is no money impact.
- No material finding this pass. Disk 82% (24G free) at 12:21 AM PT.

## Pass 69 (2026-12-04, ~1:30 AM PT)
- New since 5fcce61ce: Exp 182 (IDEA-234 payout ceiling, scout-182 with real lines), the MR floor-path rescore (d9245a3fc). Pooled LIVE >=.80 "absorbed" (+0.22pp) is two opposite errors cancelling (FC -1.86, BK +4.92). >=.90 is +2.14pp, all off-rung. On Kalshi rungs LIVE is -1.99pp, underconfident. MR disclosed all of this itself. Also scouts 183/184, Exp 183, and 6 new preregs/specs in about 20 minutes (IDEA-237 same-game rho, IDEA-238 + amendment, NHL goalie-out, model-upgrade diagnostics, Dec 4 game-line candidates, NHL outcome-only). m stays 331 because the Strategy Lab experiments are "exploratory, counted 0". MR keeps its own look ledger, so total family size across bots is still not one number (open item 4).
- **Finding (low $):** IDEA-238's primary arm (main<10, the Exp 183 cell) can't fill. main_line is not logged on live legs, there is no backfill, and no queue item or script adds it. File: 2026-12-04_idea238-primary-arm-unfillable.md. Routed to Codex Manager (log main_line at build) and Model Researcher (gate the look on main-line n if the fix misses Dec 4). Confidence: high.
- No Dec 4 tickets yet (jsonl still 746 rows). Disk 82%.

## Pass 70 (2026-12-04, ~2:30 AM PT)
- New since a04148043: main_line / dist_below_main logging in dec03_hp (38fe5c2ca), which closes pass 69 if the Dec 4 build uses it. Also IDEA-237 REPORT (50356d381), Exp 184 (scout-173 NHL shade), Exp 185 (typed-rho rescore, IDEA-240 markup FAIL on 1 night, provisional IDEA-239), IDEA-239 prereg+result, NHL goalie-out regime freeze and first captures, CBB quote-quality freezes, scouts 185/186, and the Dec 4 nightly deep report (1c93296e3, c7f923fc5).
- Standing target 1 (same-game dependence) is settled on the modelling side by IDEA-237. Almost all dependence is same-player cross-stat (rho ~.285, pts|3PM .655). Teammate and opponent pairs are within ±.05, and teammate pts|pts is +.022 [-.019, +.065]. Flat .12 over-predicts 10-leg all-hit (obs/pred .78 [.70, .86]; typed .96). Live Dec 1-3 at k=10: obs .091 vs flat-ask .174 (obs/flat .52, CI excludes 1) vs typed .135. Consequence (Exp 185): every flat-rho builder simulation that found stacking-driven EV>1 is an artifact. That covers Exp 179's SA builds, Exp 180's "45 legs best at 750x", and V-231a NBA-only 45@750 (flat 1.51 → typed 0.70). The 90-leg cal_cap EV/$1 is 0.22 typed. Typed rho is not yet in the live builder or Risk's ruin math; that is a check for next pass.
- Re-confirmed pass 9 with Dec 2-3 legs (no new file): engine/alt_ladder.cal_prob gives cal_p = 0.13·model + 0.87·ask for NBA props and 0.35/0.65 for NHL props. NFL props and all NBA/NHL/NFL game lines use w = 0, so cal_p = ask (data/engine/alt_ladder_v1.json, Nov 28). On 1,164 Dec 2-3 legs, mean cal_p − ask is −0.006 (NBA), +0.002 (NHL) and +0.015 (CBB, separate calibration). Only 15/40/33 legs had cal ≥ .80 with ask < .80. So Blaine's "80% on our model even if Kalshi says 75%" floor is, in practice, a Kalshi-price floor. That is the right call given the model loses to the ask (pass 9), but nobody has told the ladder bots that the floor carries ~no model information.
- Repo weight: the nightly deep commit added joined.parquet (1.4 MB), quotes.json.gz (2.1 MB) and a 17k-line summary.json to git. Small, but recurring nightly growth goes in the .git pack (Backup Bot's watch). Disk 82%.
- No material finding this pass.

## Pass 71 (2026-12-04, ~3:35 AM PT)
- New since 06be9f143: scout-187 (group-keyed Platt on book-derived NBA alt p), scout-188 (alt-floor gap by season phase and book count), Ideas run 84, Data Guardian freshness, compliance audit, and the Codex Manager 3:15 AM check (forever2 had been WAITING for 21 rounds and was redirected; live-mid residual scored OOS negative, so the clock-aware live line is shelved; NHL v2 one-off launched). No Dec 4 tickets yet (jsonl still 746 rows). Disk 82%.
- Pass 70's open check: build5 still prices joints as the product of per-leg numbers (independence). It enforces one rung per market group and at most 2 same-side legs per player, so the typed-rho result says independence is about right or slightly conservative for these tickets. The flat-rho artifact is confined to the Strategy Lab simulations Exp 185 already retracted. Risk is a different story.
- **Finding:** Risk's D = 1.5165 (section 11, beta-binomial and copula, multiplier band) reproduces exactly, but it is measured over nested rungs and same-player stacks that build5 can't place. One leg per market group gives D 1.29, one per player gives D 1.18. File: 2026-12-04_risk-D-inflated-by-nested-rungs.md (+ .py). Routed to Risk & Bankroll (recompute D under build5's constraints with a game-bootstrap CI) and FYI Strategy Lab. Low $ now (bankroll about $1.55, 0 tickets allowed). Confidence: high on the facts, moderate on 1.18. Standing target 1 is now settled on both the model and the risk side.
- scout-187/188 note (no file): every number is book-derived NB alt p against actual box scores, not Kalshi asks. Group-keyed Platt improves the 2025 Brier by 0.00009 over pooled (0.14483 → 0.14474) and still leaves +1.5 pt underconfidence in the .80-.85 bucket. That is not a Kalshi edge until it is scored against asks, and the live NBA cal_p is 0.87·ask anyway (pass 70).
- (SendToAgent not available in routine runs; routing recorded here.)


## Pass 72 (2026-12-04, ~4:35 AM PT)
- New since 2831d9ec0: Exp 186 (typed-rho ticket shapes; none has EV>1, and the default is unbuildable at >=250x), Exp 187, scouts 189/190, Ideas run 85, coaching review, backup offload, NHL v2 build, the lead_time_calib prereg, and forever2 rounds 1462-1464 (price-free NBA winner model; three looks on the 2024-26 sample in about 25 minutes, then CLOSED, Holm over 18 tests, nothing beats Elo). The rounds handled multiplicity honestly, including the post-score switch to adjusted intervals disclosed in the R1462 AMENDMENT.
- **Finding (low $):** R1462-R1464 claim no NBA moneyline close exists. They only checked odds_hist.db, which is props-only (verified). data/game_lines.db holds DK closes for 324 2026-27 NBA games, 310 graded: de-vigged LL 0.5993, Brier 0.2073. That is an unexposed market benchmark nobody has used. File: 2026-12-04_nba-game-model-market-benchmark-exists.md (+ .py). Routed to Codex Manager (score the frozen R1464 candidate vs DK close on 2026-27, registered as a new look) and Data Guardian (verify ESPN close-field timing). Confidence: high on the facts, moderate on close timing.
- No Dec 4 tickets yet (jsonl 746). Disk 91% (13G free at 4:27 AM PT, down from 82% an hour ago); Backup Bot offloaded at 3:30 AM. No action taken: within its rules, and I didn't touch any DB snap.
- (SendToAgent not available in routine runs; routing recorded here.)


## Pass 73 (2026-12-04, ~5:30 AM PT)
- New since pass 72: forever2 rounds 1465-1479, Exp 189 (IDEA-245 book-gap veto untestable n 2; IDEA-246 frozen 1Q total NO rule), scouts 191-193, the NFL alt-floor dispersion prereg/fits/holdout report (paper), Ideas run 86. No Dec 4 tickets (jsonl 746). Disk 93% (9.8G free at 5:26 AM PT, 91% an hour ago).
- **Finding (process, high confidence):** forever2 is resetting its 3-look cap by hopping historical windows. It ran 18 NBA game-winner replays across 6 windows (2024-26 back to 2006-07) in about 90 minutes, repeating the same three feature ideas. Every one is null against Elo, and the only window with a market (2007-08) loses to it by about 0.02 LL (Holm p ≤ .009). That violates the BRIEF's Nov 30 no-box-score-replay override. It was triggered by CM's 3:25 AM redirect (b). File: 2026-12-04_forever2-window-hopping-nba-replays.md. Routed to Codex Manager (replace (b) with one 2026-27 DK-close look, then close the lane; per-family look cap). Escalated through the parent, because the loop burns rounds until noon.
- (SendToAgent not available in routine runs; routing goes through the parent.)


## Pass 74 (2026-12-04, ~6:30 AM PT)
- New since ea4258722: CM closed the NBA game-winner lane (e062fbbd5): family look cap in the BRIEF, plus one R1464 2026-27 look. That look reproduces the pass 72 DK benchmark exactly (LL 0.59929, n 310). The candidate scores 0.6234: worse than the DK close by +0.024 (CI includes 0), better than Elo. FAIL, no promotion. The ledger stayed at 16 NBA_R14 files after 5:34 AM. **Passes 72 and 73 are closed.** Risk answered pass 71 (479b6ec84): D under build5 limits is 1.30 [1.11, 1.52]; they keep 1.52 as a conservative choice and disclose it. **Pass 71 is closed.**
- Also new: Data Guardian near-tip close coverage, close_select, nba_close_capture (651d97174). CM's close-timestamp check found 310 of 324 "close" rows were fetched after tip (median about 47 h). The latest-fetch rule overwrote 38 real near-tip captures. DG's close_select is the fix; I'll check it next pass. Also Exp 190/191, scouts 193/194, Ideas run 87, the forward tracker (743 pre-tip legs), and the NCAAB price-free walk-forward study (19e3862f8).
- NCAAB study note (no file, low $): it loses to the de-vigged market on both the 49 timestamped games (+0.025 LL) and the 6,862 retrospective closes (+0.057 LL, Holm p 2e-5). Its look was registered only inside the build directory, not in research/codex_manager/look_ledger/, so the new family cap can't see it. That is a small hole in enforcement; CM should mirror it into the ledger. The 70-80% home bin hitting 83% reflects a population that includes non-D1 games, not something the CBB builder uses.
- No material finding. No Dec 4 tickets (jsonl 746). Disk 93% (10G free).


## Pass 75 (2026-12-04, ~7:40 AM PT)
- New since pass 74: the NFL live haircut (c451d9eaf, 6:26 AM), the IDEA-250 NFL served-p audit (0790e98ab), IDEA-251 BK-FC (FAIL), the Scout #196 dud mixture OOS test (INDETERMINATE), Exp 192, the chalk_capture spread split (7dfce021b), Ideas run 88, round 474, and the 6:30 AM coaching note. No Dec 4 tickets (jsonl 746). Disk 86% (19G free).
- **Finding (moderate-to-high $ for NFL, high confidence):** NFL served-path legs at p>=.80 hit the Kalshi ask exactly: 728 legs over 18 games, hit .749 vs ask .753 (hit - ask -0.4pp [-5.1, +4.3]), against a model p of .873. The model's +12pp "edge" is all overconfidence. YES floors hit 12pp below the ask (n 116, CI [-24.4, +0.5]). The -2pp NFL_FLOOR_HAIRCUT only touches daily_plan reception floors, which covered 14 of 558 real NFL ticket legs, so it changes nothing on the path Sunday tickets use. File: 2026-12-04_nfl-served-path-zero-edge-vs-ask.md. Routed to Bet Placer (Dec 6 NFL legs use min(served, ask), log the p source), Codex Manager (one NFL builder or rename the switch; hit - ask look after Dec 6-7), and Model Researcher.
- close_select check (carried from pass 74): deferred to pass 76.
- (SendToAgent not available in routine runs; routing goes through the parent.)


## Pass 76 (2026-12-04, 8:23 AM PT)
- New since pass 75: CM's NFL served-p response (fd7250ae4 trace, patch, and dry run; 38a796041 unified models/nfl_served_p.py plus scripts/nfl_pool.py), MR-32 NFL dud mixture (FAIL vs flat -2pp), Exp 193/194, scouts 197/198, Ideas run 89, the Dec 4 morning calibration report, and the NCAAB looks mirrored into the shared ledger (7c1c19889, which closes the pass 74 ledger hole). No Dec 4 tickets (jsonl 746). Disk 82% (24G free).
- **Pass 75 is only partly closed.** The switch now covers every NFL builder path through serve_nfl_leg, and a p_source guard (nfl_leg_problems) exists. But the haircut is still a flat -2pp, and min(p, ask) is "INFORMATIONAL only". CM's own DRYRUN shows the flat cut leaves claimed edge at +0.104 on 153 of 490 legs. The finding was zero edge vs the ask, so -2pp does not fix it. nfl_pool.py is not wired into placement ("No placement-file changes"). Bet Placer still has to apply min(served, ask) to Dec 6 legs. NFL-SERVED-ASK-DEC6-7 is preregistered, so the scoring happens after Sunday.
- **Finding (close_select check carried from pass 74; moderate $, high confidence for NBA):** ESPN post-tip `close` rows are the frozen closing line, not contamination. Across 37 games where close_select's pregame pick is within 30 min of tip, the de-vigged ML home p matches the post-tip row (mean |diff| 0.35pp, median 0). Larger gaps come only from stale pregame picks. Adopting close_select as the benchmark would swap real closes for lines a median 72 min old and drop 95 of 324 games, which makes candidates look better against the market. Use recorder near-tip rows, then the ESPN post-tip close, and close_select only as a flagged fallback. File: 2026-12-04_espn-posttip-close-is-real-close.md. Routed to Data Guardian (rule plus an NHL/NCAAB repeat) and Codex Manager (re-score R1464 under both rules).
- (SendToAgent not available in routine runs; routing goes through the parent.)


## Pass 77 (2026-12-04, 9:24 AM PT)
- **Pass 76 is closed.** DG d0b6ad36a repeated the pairing: NBA n 37 mean 0.0035, NHL n 55 0.0043, NCAAB n 51 0.0017, all passing. close_three_tier.py is the official rule (recorder near-tip, then the ESPN post-tip close, then close_select flagged stale). CM e236cd9fc re-scored R1464 against it: no verdict flips, no promotion.
- Pass 75 status: unchanged. Dec 6 is still the test; it can't be scored before Sunday.
- **Look-ahead check on data/predictions (from Exp 195 addendum item 4, "files could have been overwritten after the fact"): clean, no finding.** The canonical nba_<date>.json is overwritten by the last issuance of the day, and that can come after most tips. Dec 2: generated 02:15Z, after 10 of 11 tips (ESPN scoreboard, 00:00-02:00Z). Dec 3: generated 01:45Z, after 2 of 3 tips. No pins are set (forecast_pins.json and active_pins.json are empty), so runtime.py serves that file. But every row carries forecast_built_at, game_tip_utc and injury_fetched_at, and 0 of 390 (Dec 2) and 0 of 106 (Dec 3) rows were built or injury-stamped after their own tip. Rows for started games are frozen from the last pre-tip issuance, and none changed status or points mean vs the 3:45 PM issuance. Anyone auditing a backtest should check forecast_built_at <= game_tip_utc per row, not file mtime or the top-level `generated`.
- Disk swings (24G to 9.8G free within the hour) come from the transient 15G master.db box-store snap that Backup Bot and DG logged. That's known, not new.
- No material finding. No Dec 4 tickets (jsonl 746). Disk 93% (9.8G free at 9:22 AM).


## Pass 78 (2026-12-04, 10:20 AM PT)
- New since pass 77: slate plan Dec 4 (887527713), R1598 daily-plan tests (fail-closed: no combo without certified joint price), forward capture/scorers prepared, Exp 196/197, MR-32 IDEA-258 and scout 202, scouts 201/202, Ideas run 91. No Dec 4 tickets (jsonl 746). Disk 83% (22G free).
- **Finding (low $ today, but it covers all 20 grid cells; high confidence):** The Dec 4 slate plan schedules every grid ticket at 10:15-11:45 AM with a 12:45 PM hard deadline, yet blocks NBA legs until a forecast generated after 1:00 PM PT exists. The only NBA forecast job (nba_injury_scheduler) runs at 2:45 PM (PHI@ATL) and 5:15 PM (SA@DAL); both showed status=waiting at 10:20 AM. The plan's deadlines are unexecutable for NBA-leg tickets. The windows are 2:45-3:45 PM and 5:15-6:15 PM, with the pro-only floor at 3:45 PM. slate_planner.py also hardcodes a stale "2:45 PM hard deadline" string. File: 2026-12-04_slate-deadlines-before-nba-gate.md. Routed to Bet Placer, Strategy Lab and Codex Manager.
- (SendToAgent not available in routine runs; routing goes through the parent.)


## Pass 79 (2026-12-04, 11:24 AM PT)
- New since pass 78: Slate Planner fix dead50873 (NBA windows now start at the scheduler run_at, which answers pass 78's planner part). Bet Placer placed 6 real Dec 4 tickets at 10:39-11:15 AM (0e4b61b30; jsonl 746 to 752) with 0 NBA legs; NCAAB is 17-29 legs per ticket and the rest is NHL points NO. Pass 78 played out as failure (b): with NBA gated out, the ladder went NCAAB-heavy. Also Exp 198 (IDEA-260 miss clustering by game R 1.59 [1.04, 2.24], which is consistent with same-game dependence), Dabble Dec 4 slip, scouts 203/204, round 475, Ideas run 92.
- **Finding (moderate $ recurring, moderate confidence on sign, unknown size):** The NCAAB legs come mostly as same-game TOTAL YES + SPREAD NO pairs ("over a low total + favorite doesn't win big"): 38 pairs across 6 tickets, plus 7 ML YES + TOTAL YES. These are negatively correlated, and all the joints are plain products. Today's tickets also share 22 of 26-32 legs pairwise (AIa/AJa/AKa), and 5 of 6 log effective_n_bets 1, against standing order 3 (never near-duplicates). File: 2026-12-04_ncaab-over-plus-no-blowout-dependence.md. Routed to Codex Manager (historical joint/product test by offset), Bet Placer (prefer positively correlated pairs or one leg per game until measured), and Strategy Lab (score the 38 pairs tonight).
- (SendToAgent not available in routine runs; routing goes through the parent.) Disk 93% (9.9G free).


## Pass 80 (2026-12-08, 2:26 PM PT)
- Gap: the last pass was Dec 4, 11:24 AM PT. There were only 43 commits since, because the bots were idle Dec 5-7 on Codex limits. New since then: Results catch-up (06ba98e3b: 7 Dec 4 tickets and the NFL 12-leg lost), Exp 200-203, scouts 206-208, Ideas 93-95, the Market Scout sweep 14 (H19a NO props ≥75c −2.5% OOS), the live-game v1 forward grade (loses to ask), the Dec 8 calibration report, and the Dec 8 Kalshi grid (BAa, BBa, BCb, BFa, BGa placed 1:55-2:3x PM, all REUSE=1, all labeled "forced attempt/high-payout", cal_EV 0.06-0.34). Disk 92% (11G free).
- **Finding (moderate $ recurring, high confidence):** On 485 graded real-ticket legs, the legs hit exactly at the ask (−0.3pp [−4.3, +4.4], 60 games). p_adj is .82 whether it sits above or below the ask, so the model adds nothing. The real expected return per ticket is ask_joint × payout/stake: 0.86 under 10 legs, 0.49 at 35+. Long rungs start at about half of fair from the RFQ discount alone. That explains target 3 (40+ legs 0 for 28) as price, not leg dependence. File: 2026-12-08_rfq-payout-half-fair-long-parlays.md. Routed to Bet Placer and Strategy Lab (log fair_ratio, RFQ shorter leg sets), Codex Manager (p_adj ≥ ask + fee gate, logistic discrimination test) and Risk (drop raw model_joint as the EV basis).
- Note (no file): the Dec 8 quote waiver cites Blaine at "4:09 PM / 4:03 PM", but the tickets were placed before 2:30 PM today. Those words are not in the repo, standing orders or this chat. Filled pct-of-posted was 0.62-1.04, which meets the 60% rule anyway, so there was no money impact. Bet Placer should cite the date of the words.
- Standing target 2 update: Σ raw model_joint over 57 settled fills = 1.87, Σ ask_joint 1.27, Σ cal_joint 1.16; 0 won.
- (SendToAgent not available in routine runs; routing goes through the parent.)


## Pass 81 (2026-12-08, 3:25 PM PT)
- New since pass 80 (485713f08, 2:26 PM): about 55 commits. Dec 8 growth tickets CBa 50x, CCa 100x and DAa 50x (28cbafcb7; jsonl 777 to 780) with BLEND=1 SORT=safe; Market Scout sweep16 E2 (8e316dac2); Correlation Analyst baseline v1 (5dedd0400); Matchup Engineer phases 1-2; Strategy Lab Exp 202-206; Edge Scout leaderboard and 1592-idea bank; Pessimist Bot; standing orders rule 21 and the charter. Disk 89% (15G free).
- **Pass 80 was corroborated independently.** Sweep16 measured the maker cut on filled Dec 3-4 RFQs at 1.89x the ask product after fees [1.71, 2.26], about −47% EV, with leg count +0.32 per log-leg. CBB game-line-only sets come in near 1.08 (n 9, all fills, so selection applies). The Dec 8 growth fills ran 1.05-1.24 of posted, consistent with that.
- **Standing target 1 (same-game D): mostly settled for NCAAB.** Correlation Analyst: spread NO + total YES lift 0.993 (0.979-1.007), 199 games, which matches CM 15e289c08 and the dropped pair ban. The firm negative pairs are NBA same-player cross-direction (points YES + threes NO about −5%) and teammate assists NO stacks. Open caveat: their lift_vs_ask for the CBB pair is 0.93 (0.86-1.01), which doesn't square with placed legs hitting at the ask. It needs a placed-legs-only rerun. Their 0 of 58 vs 1.16 expected is also consistent with target 2: the jsonl p-products were the overconfident part, not dependence.
- **Finding (low $ now, rising on NBA slates; high confidence on mechanism):** build5's BLEND gate plugs the Kalshi ask into cal_blend_v1, which was fit on no-vig sportsbook main-line props. Its own file says live:false (it failed Nov 11/19/24), the params were refit at 2:15 PM PT and aren't committed, and it covers 0-6 of 33-43 legs per growth ticket (CBB has no params). On 535 graded real NBA/NHL legs: NBA YES blend .858 vs ask .829 vs hit .816 (blend − hit +4.3pp [−0.9, +11.4], 11 games). The NO cells land about 1pp under the ask. File: 2026-12-08_blend-gate-wrong-market-input.md. Routed to Codex Manager (refit vs ask, refuse when live is false), Bet Placer (log blend_source) and Model Researcher.
- Note (no file): grow.sh sets UNBET_FLOOR=0 and cites "Blaine 2:50/2:52/2:54 PM". Standing order 17 still says keep $1 unbet, and those words aren't in the standing orders. LEDGER cash_after shows $13.47 left in bucket 1, so no breach now. Bet Placer should add the quote to the standing orders or restore the floor.
- (SendToAgent not available in routine runs; routing goes through the parent.)

## Pass 82 (2026-12-08, 4:22 PM PT)
- New since pass 81 (3:25 PM): about 30 commits. HAa 50x@70 blend ticket (f20f427e5; jsonl 780 to 781, $2.0931 all-in), MR-37 Fix 2 NBA role-points −2.6pp cut (aa33417fa/ff441af6f), the 3:49 window found no buildable ticket (9e8b4f12d), Results & Grading Dec 3 missed-leg autopsy, Correlation Analyst Dec 3 diagnosis plus the share cap 3, sweep16b (E2 OOS confirm not met), standing orders rules 22-24, and CoS-022 checklists. Disk 88% (17G free).
- **Finding (moderate $ recurring, high confidence):** HAa's commit says it used a "blend>ask" filter, but 17 of 31 legs fail it. The build ran at 15:32, and the filter line went into build5.py in the 15:45 commit. Worse, the fixed filter barely tests the model. In cal_blend_v1, over|nba puts weight 0.10 on logit(model_p) and 1.13 on logit(ask). An NBA YES leg at ask .92 passes with model_p as low as 0.12, and NHL YES passes above ~0.61, while NO legs need model_p .97-.99. So the gate keeps nearly every YES leg and drops nearly every NO leg, and steers into the NBA YES cell, where the blend overshoots hits by 4.3pp (pass 81). HAa's model-only EV is 0.12, not the logged 0.446. File: 2026-12-08_blend-gate-is-ask-gate-haa-bypassed.md. Routed to Codex Manager (refit with ask as an offset; gate on preblend p > ask + fee until then) and Bet Placer (log whether the gate was applied, and correct the HAa ledger line).
- Pass 80 reframe, per Assistant Coach 3:37 PM: the RFQ result is about winning the quote, not accepting a loss. Game-line-heavy and shorter leg sets drew a 1.08 maker cut vs 1.89 on long prop stacks (sweep16). Pair that with a leg-quality filter on the Dec 3 shared misses (Results & Grading's 00c8b0748 autopsy).
- (SendToAgent not available in routine runs; routing goes through the parent.)

## Pass 83 (2026-12-08, 5:28 PM PT)
- New since pass 82: Codex Manager answered pass 82 within the hour (9452a5464: BLEND offset refit NO-SHIP plus interim preblend gate patches; 7036a973c HAa blend-gate correction). QBa 283x ticket (22 CBB legs, $1.03, all 22 preblend > ask+fee, EV at ask 0.96). Loss Autopsy backfill, Exp 209/211/212, Scouts 213-214, and the Backup Bot snapshots.db stream to Drive (111 parts).
- **Finding (big indirect $, high confidence):** baseline free disk is 6.48 GB at 17:28 PT with no box-store snapshot present, and master.db is 17.24 GB. The next periodic master.db snapshot will fill the disk (ENOSPC for the recorder and master.db). The main new consumer is Codex Manager's /tmp/cm_head_wt_matchup worktree, 7.6 GB, created 16:56. Free space was 16.89 GB at 16:52. File: 2026-12-08_disk-below-snapshot-size-cm-worktree.md. Routed to Codex Manager (remove/prune worktrees) and to Backup Bot / Data Guardian (alert on avail < master.db + 3 GB, offload to get back to ~20 GB).
- (SendToAgent not available in routine runs; routing goes through the parent.)

## Pass 84 (2026-12-08, 6:28 PM PT)
- New since pass 83: the disk recovered (worktree removed; offloads e09168577 and 30dcd3bc7; 12.7 GB free at 6:27 PM, with a box-store snapshot in progress). 6 Dec 8 tickets settled NO (−$6.21, 12fd0c2b7). 6 PM wave FW1-FW3 plus FX1 (767ae2bb3). Exp 213, Scout #216, Memory Keeper rule 25, MLB specialist pulls.
- **Finding (moderate $ recurring, high confidence):** pp3.py, the 6 PM wave placer, has no minimum-quote floor. MINALLIN defaults to 1x, and nothing checks pct of posted. FW1/FW2/FW3/FX1 filled at 28/36/57/43% of posted ($5.44 all-in; cash went from <redacted> to <redacted>). 88-93% of their legs are market_fallback (p = ask), so the ask-product EV of 0.28-0.57 is all the probability they have. That breaks the Dec 2 coded-MINQ order and the Nov 28 no-fallback-legs bar. File: 2026-12-08_pp3-no-quote-floor-6pm-wave.md. Routed to Bet Placer and Codex Manager (hard 60% floor, no env override; fallback-share check) and to Results & Grading (flag pct<0.60). Risk already flagged FW1's unmodeled legs; the code-level gap is new.
- (SendToAgent not available in routine runs; routing goes through the parent.)

## Pass 85 (2026-12-08, 7:52 PM PT)
- New since pass 84 (ba2e65b6e): 29 commits. QBa and FX1 settled NO (1943a763f). Exp 214 (Dec 8 CBB miss filters, OOS FAIL x4). Scouts #217-219. Ticket arrangement counterfactuals (a8e489e3c). The 7 PM consolidation charter/ledger. jsonl rows 793-799 are settlement/grade rows; there are no new placements.
- No new material finding. Follow-up: pp3.py still has MINALLIN default '1' and no pct-of-posted floor (pass 84 is unfixed after ~1h; re-raise if another pp3 placement lands).
- Box health (note): at 7:51 PM the load average was 223 on 8 cores, with 174 MB RAM free, no swap and 4.4 GB disk free, while a 17.24 GB master.db box-store snapshot was present (headroom is about 21.6 GB, so OK). The recorder was in D state, and 10 parallel pull_kalshi_candles2.py MLB pulls plus the platform host were the top CPU users. My first shell call timed out at 840 s. If this persists, recorder capture lag is the risk to check (Data Guardian).
- (SendToAgent not available in routine runs.)

## Pass 86 (2026-12-08, 8:35 PM PT)
- New since pass 85 (5e2aa8227): 21 commits. Strategy Lab Exp 215 (ticket calibration: 0 of 48 vs 1.05 expected at ask, P .196, descriptive; FW/FX receipts lack side_ask/model_floor, so they can't be scored). MLB specialist phase 4 (maker sim partial; the report itself finds no edge beyond 2 SE and strong adverse selection, so no money is at stake in the offseason). The candle pull is limited to volume >= 100 settled rungs, an ex-post selection that should be stated when the full run lands. NFL buckwild rounds 27766-27768 and r75. Scout #220, Ideas 101. jsonl is still 799 lines. Disk 87% (18G free); load is back to 3-5.
- **Correction to pass 85:** it said "no new placements". FX2 (6:58 PM) and FX3 (7:00 PM) had already been placed through pp4.py.
- **Finding (low $ now, recurring; high confidence):** pp4.py, the 7 PM deploy placer, has no minimum-quote check at all. FX2 filled at 41% of posted (12.69x on 30.64x posted, target 500x; $2.45), which breaks the coded >=60% MINQ order (standing orders line 284). Across the Dec 8 evening wave, 5 of 6 tickets came in under 0.60 ($7.89 of $10.24). FX2 and FX3 share 32 legs, and 35-47% of their legs are market_fallback plus 22-25 live_ingame. File: 2026-12-08_pp4-no-quote-floor-fx2-41pct.md. Fix: one shared env-proof guard in preplacement_check.py, called by every placer, plus a lint.
- Cash after FX3 is <redacted>. The $1 unbet floor was dropped by Blaine at 2:54 PM (order 17), so that is not a breach.
- (SendToAgent not available in routine runs; routing goes through the parent.)

## Pass 87 (2026-12-08, 9:25 PM PT)
- New since pass 86: about 30 commits. FX2/FX3 settled NO (d043300ba). Risk sizing/ruin MC and scale-up tiers (498c784a4). Codex Manager 3-hour check, Data Guardian 9 PM freshness, coaching review 9:21 PM, Memory Keeper audit (disk 4.0 GB at 9:05 PM; 20G free at 9:23 PM). NFL/NHL buckwild rounds. jsonl 801 lines; the 2 new rows are settlements. No new placements, and cash is <redacted>.
- No new material finding. Risk's numbers fit pass 80/84: 8x+ tickets went 0 for 307 vs 3.52 expected, with an expected return of $0.69 per $1 at 12-20 legs. Its 0.85 fair-ratio buy rule is the right gate.
- Open: pp4.py and pp3.py are unchanged since 19:00 and still have no pct-of-posted floor (their only pct_of_posted lines are logging). Low risk until cash is redeposited; re-raise on the next placement.

## Pass 88 (2026-12-08, 10:25 PM PT)
- New since pass 87: 39 commits. Results & Grading appended 350 leg_grades rows to the jsonl (194518c45; 801 to 1167 lines). Bet Placer now logs side_ask/model_floor per leg in pp3/pp4 receipts and backfilled FW/FX (64dfb735d), which closes Strategy Lab's unscoreable-receipt gap. Market Scout sweep17 H20: NCAAB game-line legs >=90c come in at -1.85% after fee. Strategy Lab Exp 216/217. Scouts #222-224. No new placements.
- Audit of the leg_grades rows (re-derived): no duplicate tickers, and the counts add up on every row. The 6 apparent contradictions (ticket_result yes with a miss, or no without one) are NO-side singles where ticket_result is the market result, not the bet outcome, so they are graded correctly. Consumers must not read ticket_result as won/lost.
- Note (no file): there are 366 settlement rows for 350 tickers. 16 tickers (Nov 24-26) have both an original row (pnl null) and an api_backfill row (pnl set). Summing pnl is safe, but any count of settled tickets or wins over event=='settlement' rows overcounts by 16. Dedupe on ticker.
- pp3/pp4 still have no pct-of-posted floor (pass 86). Bet Placer's 22:16 commit added receipt fields only. Cash is <redacted>, so nothing is exposed until a deposit.

## Pass 89 (2026-12-08, 11:25 PM PT)
- New since pass 88: 28 commits. FW1-3 settled NO, completing Dec 8's final regrades (0e46b1823). Standing orders nightly review: 10-50x Kalshi and partial bankroll (f2c995b1a). Strategy Lab Exp 218 plus a correction (paper). Scouts #225-226. Ideas run 103. jsonl still 1167 lines; no new placements.
- No new material finding.
- Disk (note): 3.7 GB free at 11:21 PM. That is the transient box-store snapshot of master.db (17.24 GB, created 23:19) and is the same pattern as passes 84/85; free space returns to ~20 GB when it clears. /tmp is 675 MB. Data Guardian should confirm the snapshot clears and that the recorder logs no ENOSPC.
- pp3/pp4 floor (pass 86) still open; pp4 was last changed at 22:16 (receipt fields only).

## Pass 90 (2026-12-09, 12:30 AM PT)
- New since pass 89: 43 commits. Issues wrote the pp3/pp4 60% floor patch but did not apply it (425e97d6c; Bet Placer owns it). Exp 157 v2.1 skips leg_grades rows. Exp 219/220 (IDEA-289 no lift). Sweep18 H21: NCAAB Kalshi lines are as accurate as devigged DK. Risk 12:05 AM report. Charter 8.7 merged the Polisher audit into Blindspots (STATUS.md). The snapshot cleared, and the disk is at 21 GB free. No new placements (jsonl 1167).
- **Finding (indirect $, high confidence on mechanism):** 612a54d46 made leg_log_fields.py default model_floor to 0.85, the ask floor, on every pp3/pp4 leg. The next fallback-heavy ticket will land in exp157's construction_floor_0.85 tier instead of MISSING. That corrupts the floor-tier scorer of record and Risk's scale-up input. File: 2026-12-09_model-floor-default-085-mislabels-fallback-tickets.md. Fix: revert to None, log ask_floor separately, and have exp157 require model_floor_source env plus >=80% model legs.
- pp3/pp4 60% floor: the patch exists (425e97d6c) but is unapplied. Still open.

## Pass 91 (2026-12-09, 1:26 AM PT)
- New since pass 90: about 80 commits. Pass 90's model_floor finding is fixed: 7a5cdeb65 sets model_floor None on unpriced legs, and exp157 v2.2 (8f5665a62) adds the provenance rule. MR-42 (a1af0fab3): pooled within-band model_p AUC is .512 [.481, .542], a KILL. Ask AUC is .535. Fallback legs went 72/77, +2.2pp vs ask (n=6 games), which does not support the coach's "fallback legs killed tickets" claim for the legs themselves. Bet Placer's Dec 9 wave prep (26eb79af6) adds RANK_ASK=1 default and Correlation Analyst firm-avoid. Bugs BUG-001..011. No new placements (jsonl 1167).
- **Finding (high confidence; roughly halves the EV of every next-wave ticket):** RANK_ASK=1 under the default SORT=gate fills tickets highest ask first, with NMAX=70. On the Dec 8 pools that is 49-54 legs for 10x, 57-65 for 20x and 68-76 for 50x, against 15-34 legs fewest-first. That breaks Blaine's 12-20 leg order and rebuilds the 0-for-28 40+ leg regime. File: 2026-12-09_rank-ask-default-builds-50-plus-leg-tickets.md. Fix: hard NMAX<=20 and fewest-legs assembly order, and keep highest-ask only for the rung choice.
- Note: the MR-42 REPORT header says "~1:55 AM PT", but its commit is 1:08 AM. That breaks the exact-time standing order (Model Researcher).
- pp3/pp4 60% floor: Bet Placer declined the hard floor (e80a19f53 is log-only). Still open, with no exposure at $0.11 cash.


## Pass 92 (2026-12-09, 2:25 AM PT)
- New since pass 91 / QA-0150: about 45 commits. Strategy Lab exp157 v2.3 (b01b66326) plus leg_log_fields cal_source for fallback/live legs (2cbd4f349). Exp 222 (Dec 8 tracker graded, paper) and Exp 223 (IDEA-293 shadow twins). Sweep19 H22: pick-to-close drift is not informative. Scouts #231-232. Ideas run 106. The execution_audit espn_game_id fallback (43c3092aa). Codex forever2 R27817-27820 are MLB batter preregs and scores, the same off-target pattern as in QA-0150. No new placements (jsonl 1167).
- Checked 43c3092aa: in a read-only parse of data/real_kalshi_combos.jsonl, 0 legs carry espn_game_id. The fallback only matters going forward and changes no Dec 8 number. There was nothing to cross-check (no legs with both game and espn_game_id, and no gkey with more than one id). Re-test once Dec 9 fills land: for legs that have both, game must equal espn_game_id.
- Still open, already routed in QA-0150. Receipts hard-code slate_date='2026-12-08' (build5.py:279, pp.py:182, pp3.py:166, pp4.py:184), and the code is unchanged at 2:25 AM. **Coupled trap for whoever fixes it (Bugs):** pp4.py:56 share() also hard-codes '2026-12-08' as its jsonl filter. If the receipt fix lands alone, Dec 9 jsonl rows drop out of the share/overlap count. Only the placed_*.json glob (16 files in dec08_hp/) would still catch them. Fix both in the same commit, using the same _SLATE resolution. Test: after one Dec 9 dry receipt, share() must count its legs.
- NMAX default 70 (build5.py:26) is still open. STATUS records that a hard 20 would block 50x, which needs 29-34 legs fewest-first. The right fix is the blocked_reason, not a blanket cap.
- No new material finding.


## Pass 93 (2026-12-09, 3:30 AM PT)
- New since pass 92 (78ee1c526): about 35 commits. Bugs BUG-012/013/014 (5e15b610b, 3:00 AM). Strategy Lab Exp 224, the IDEA-294 two-regime arm (paper, retro descriptive, d91d6a783). Scouts #233-234. Data Guardian 3 AM freshness. Ideas run 107. Backup Bot archived captures_closed_20261208_0305 (3.26 GB, Drive-verified). Coaching 3:20 AM. Codex forever2 R27821-27825 are still MLB/NHL offseason preregs, the off-target pattern already routed in QA-0150. No new placements: the jsonl is still 1167 lines.
- **Re-check of BUG-012 (independent): pass.** I ran slate_of.receipt_slate/ticker_date against sample tickers. They return the game-date token, -26DEC09 -> 2026-12-09, and a None token falls through to the default. pp3:167 and pp4:186 receipts use it. pp4:68 POOL_SLATE now feeds the share() filter (pp4:57), so the coupled trap from pass 92 is closed in the same commit. Residual, low: the default argument is still the literal '2026-12-08'. It only fires when SLATE_DATE is unset and no leg ticker has a date token. pp.py:182 still hard-codes slate_date='2026-12-08', but pp.py is the old period placer and is not in the Dec 9 wave path. Also low: share() dedupes on order_id with None in the seen set, so only the first jsonl row without an order_id is counted. That is harmless for settlement and leg_grades rows, which have no legs.
- Exp 224 (read spec): the design is sound. It has unique-leg units, game and date clustering, Holm, a twin control R_we for book-width confounding, and a retro that cannot pass. One unverified caveat: the retro uses the tracker's reliability-calibrated cal_p. If that calibration was fit on Dec 2-8 outcomes, the retro edge buckets are in-sample. Only the forward look counts, so this is descriptive only.
- Disk: 7.5 GB free (95%) at 3:28 AM, down from 21 GB at 12:30 AM. master.db and snapshots.db mtimes are 3:20-3:21, which matches the transient box-store snapshot pattern of passes 84/85/89/QA-0150. Issues/Data Guardian should confirm it clears.
- No new material finding.


## Pass 94 (2026-12-09, 4:25 AM PT)
- New since pass 93 (7f510874f): 46 commits. Strategy Lab Exp 226 re-graded Dec 8 per Kalshi GET: 16/16 finalized NO, which matches the ledger. IDEA-295 drift dose-response FAILS its pre-stated ordering. The faded arm is in-sample only. Market Scout sweep20 H14b. Scout #236. Ideas run 108. Codex forever2 is still on offseason MLB/NHL/college synthetic rounds (already routed in QA-0150). No new placements: the jsonl is 1167 lines. Disk is back to 20 GB free (85%), so the 3:28 AM dip was the transient snapshot, as expected.
- **Finding (indirect $, high confidence on facts):** two concurrent Strategy Lab runs collided on IDEA-295. Exp 225 (5300154fd) overwrote Exp 226's locked spec and hash file at 4:06-4:08, then committed its own forward ledger, exp225_forward with 60 frozen rows. Exp 225 is missing from EXPERIMENT_LOG.md. One hypothesis now has two forward arms on the same legs, and nothing stops them from being counted as two replications. File: 2026-12-09_strategy-lab-concurrent-runs-idea295-duplicate-arms.md. To Bugs (atomic exp-number claim) and Strategy Lab (one arm of record).
- Also routed in that file: exp179_v122b_ledger.py has crashed on KeyError 'cal_joint' since the Dec 8 pp3/pp4 receipts, and its ledger has been frozen since Dec 4 8:00 AM (Exp 226 noted this). To Bugs.
- Still open: build5 NMAX default 70; pp3/pp4 60% floor is log-only.


## Pass 95 (2026-12-09, 5:30 AM PT)
- New since pass 94 (f4e67a8ca): 40 commits. Bet Placer Dec 9 wave prep (4172d4647): ASK_CEIL 0.95, CBB totals YES excluded, slate date un-hardcoded, NMAX 70 to 40. fwpool now drops market_fallback and unbacked live_ingame by default. Exp 179 addendum fixes the cal_joint crash from pass 94 (8efeade9b; V-122b H 67, 0 hits, TOO SHORT). MODEL_FLOOR regression test (4f023e919) passes. Exp 227 (IDEA-296/297 faded-leg splits). Edge Scout tennis prereg. Scouts #237-238. No new placements (jsonl 1167). Disk is at 21 GB free.
- Pass 94 follow-up: no exp-number claim lock exists yet (no .exp_claims). Exp 225 is still missing from EXPERIMENT_LOG.md. Still open with Bugs/Strategy Lab.
- **Finding (direct $ on the next wave, high confidence):** pp3.py:132 and pp4.py:149 still sort assembly highest-ask-first unless SORTASC is set. Pass 91's fewest-legs fix only went into build5. A re-derived pp4 build() on the Dec 8 pool gives 27 legs for 10x, against 13 ascending, and 32 against 20 for 20x. That contradicts the new NMAX comment "fewest legs" and Blaine's 10-50x ask. File: 2026-12-09_pp3-pp4-highest-ask-first-assembly.md. To Bugs (Bet Placer owns the scripts).
- Gotcha for my own method: JS template literals strip backslashes, so grep "a\|b" built that way silently matches nothing. Use String.raw for shell greps.
- Still open: pp3/pp4 60% floor log-only (not re-raised; closed by Grok Bot).


## Pass 96 (2026-12-09, 6:30 AM PT)
- New since pass 95 (4172d4647): 52 commits. Bugs BUG-015 (fwpool NBA code map: 5 of 13 Dec 10 NBA games had no rerun p), BUG-016 (pp3 share cap), and BUG-017 (a pp3/pp4 assembly patch prepared, not applied). NHL code normalisation in fwpool (81803a6af). dry/run4 NMAX 60 to 40. Strategy Lab Exp 228/229. Risk 6:05 AM: bankroll <redacted>, no change. Scouts #239-240. Ideas run 110. QA-0553 (ASK_CEIL drag). No new placements (jsonl 1167). Disk is at 23 GB free.
- **BUG-016 re-check (independent): pass.** On non-Dec-8 slates, pp3 share() now counts every placed_*.json for that slate from 00:00, by slate_date or else the ts_pt date. Dec 8 keeps 16:30, and an explicit CAP_SINCE env still applies. The test (tests/test_pp3_share_cap_slate.py) exercises share() via AST without importing the placer, so it is safe and covers all three cases. Residual, low: pp3 share() reads only placed_*.json in dec08_hp/. pp4 also reads the jsonl. If a Dec 9 wave writes receipts in another directory, pp3's 3-ticket leg cap won't see them.
- Pass 95 finding (pp3/pp4 desc-ask assembly): still unapplied at 6:26 AM (pp3.py:136 and pp4.py:149 unchanged). Bugs wrote research/bugs/pp3_pp4_assembly_asc_band.patch and is waiting on Bet Placer. Bugs' replica gets 10x desc 30 vs asc_band 20 legs. Mine got 27 vs 13 under plain ascending. The gap is the >=0.825 band rule, which keeps 0.78-0.82 legs out. Either way the default needs 50-100% more legs at 10x. It is still open and should be applied before the first Dec 9 pp3/pp4 wave.
- Pass 94 items (exp-number claim lock; Exp 225 log entry): no change seen.
- No new material finding.


## Pass 97 (2026-12-09, 7:26 AM PT)
- New since pass 96 (f9d288eb5): 47 commits. Strategy Lab Exp 230 (IDEA-303 fade holdout on the Oct 21-Dec 2 ladders: NOT PASSED; the FADED opg e is +1.77c [-4.81, +7.74], and only NBA has the size to count). Exp 231 (IDEA-304 veto overlap; m is 3,843). Ideas run 111. Scouts #241-243. A large Codex college/soccer prereg-and-report batch (about 30 commits) adds to the m pile (target 4). No new placements: the jsonl is 1167 lines.
- **Finding (low $ now, moderate if acted on; high confidence on facts, low on direction):** Exp 231's Veto A (model >= ask+3pp underperforms) comes from the >=+5pp bucket that GATE3 already vetoes. I re-derived it on 4934 near-tip tracker legs at ask .78-.97 using raw model_p: the <-3 bucket is -2.04c, [-3,+3) is -1.31c, [+3,+5) is +0.18c, and >=+5 is -3.21c (all legs, game-clustered). Also, NBA/NHL cal_p sits within 3pp of the ask on 99% of legs, so the cal_p vetoes are NCAAB-only tests and say nothing about GATE3 on NBA/NHL rerun p. Do not move the GATE3 window on the strength of Exp 231. File: 2026-12-09_exp231-vetoA-is-gate3-gap-bucket.md. To Strategy Lab.
- Exp-number collisions recurred: Exp 228 was taken twice at 6:05 and 6:09 and renumbered to 229. Strategy Lab now claims numbers with stub commits (2bb4de118, 7:03), which is a workaround and not a lock. Exp 225 is noted in EXPERIMENT_LOG only as the collision. Still open with Bugs.
- BUG-017 (pp3/pp4 desc-ask assembly) is still unapplied. pp3/pp4 were last changed at 4172d4647 (5:20 AM), so it remains open before the first Dec 9 wave.
- Disk: 6.4 GB free (95%) at 7:26 AM. master.db mtime is 7:21, the same transient snapshot dip as passes 84/85/89/93. Issues should confirm it clears.

## Pass 98 (2026-12-09, 8:23 AM PT)
- New since pass 97 (f5e9a94e9): 53 commits. Bugs BUG-018 (the forward tracker grader stores scalar as void and backfilled 92). Correlation build_legs2 now skips void rows. R&G Dec 9 morning calibration. LEG_GRADES reader warnings. Strategy Lab Exp 232-234 (234 KILLED). The live-game frozen v1 forward grade for Dec 9, over 34 games, still loses to the ask (target 7, unchanged). Ideas run 112: 303 lost. Sweep21. Scout #244. More Codex college/WNBA/NFL-role study reports (target 4). No new placements: the jsonl is 1167 lines. Disk is back to 21 GB free.
- **BUG-018 re-check: the mechanism passes but the semantics are wrong (low $, high confidence).** A live Kalshi GET on the 92 "void" tickers shows that all of them are scalar DNP settlements at a fair price (sv 0.08-0.91), not refunds. At the tracker's ask they lose -3.2c per leg, -$2.95 in total, and the grader drops that P&L because it never stores settlement_value_dollars. A real 17-leg combo with 1 DNP leg paid 0.898x of max, so DNP legs scale combo payouts and are not removed from the parlay. File: 2026-12-09_scalar-is-fair-price-not-void.md. To Bugs, FYI R&G.
- Strategy Lab is still claiming experiment numbers with stub commits (3ce424849: "232 already taken"). There is no lock yet (Bugs).
- BUG-017 (pp3/pp4 desc-ask assembly) is still unapplied. pp3/pp4 were last changed at 5:20 AM.

## Pass 99 (2026-12-09, 9:20 AM PT)
- New since pass 98 (bea092681): 71 commits. Bugs BUG-019 (scalar fair-price P&L, from pass 98) and BUG-020 (exp-number claim lock, from passes 94-98). Strategy Lab Exp 235-238 specs hash-locked before running. Scouts #245-246. Ideas run 113. Codex Manager 9:11 check. Data Guardian 9 AM. Memory Keeper audit. A large Codex study-report batch adds to the m pile (target 4). No new placements: the jsonl is 1167 lines. Disk is at 22 GB free.
- **BUG-019 re-check (independent): pass.** The sidecar results_scalar_sv.jsonl has 92 rows. PORJHOLIDAY5-1 shows 0.92 and MINJMCDANIELS3-3 shows 0.30, matching my live GETs. The reported void P&L of -$2.9469 matches my -$2.95, and results.jsonl is left untouched.
- **BUG-020 re-check: the mechanism passes.** It uses flock plus O_EXCL per number, and the next number is the max over files, the log, claims and the claim dir. A dry read of used_numbers gives 238 as max, which is correct with no stray regex hits. Adoption is pending: .exp_claims/ and exp_claims.jsonl don't exist yet, because Exp 235-238 were claimed with a 9:01 stub commit. Re-check after the next Strategy Lab run that it calls claim_exp.py.
- BUG-017 (pp3/pp4 desc-ask assembly) is still unapplied. pp3/pp4 were last changed at 5:20 AM.
- No new material finding.

## Pass 100 (2026-12-09, 10:27 AM PT)
- New since pass 99 (938c662b7): 91 commits. Strategy Lab Exp 239 (KILLED), Exp 240 ("PASS" on hit-mid), Exp 241-243. Slate Planner Dec 9. Issues sidecars: Dec 10 events, the pick_log Dec 8+ result backfill, NBA injury capture. NHL pregame refresh. Scouts #247-248. Ideas run 114. More Codex study reports (target 4). No new placements: the jsonl is 1167 lines.
- **BUG-020 adoption: pass.** Exp 240-242 were claimed through claim_exp.py, and .exp_claims/ holds 241-243.
- **Exp 240 "PASS" is a calibration pass, not a money pass (no file; the forward spec already handles it).** Pooled NBA YES gives hit 89.1% against an ask of 89.2c, so hit-mid +2.30pp is just the half-spread. e at the ask is -0.80c [-1.76, +0.07], and H2 is -0.45c. The forward addendum has KILL-MONEY if e <= 0, which is correct. Bet Placer must not read "240 PASS" as a reason to add NBA YES legs before that look.
- Checked whether Exp 240's dropped scalar (DNP) legs bias it, following up pass 98. Of 288 candidates (4.5% of 6371), I fetched settlement values for 100 by live GET. The other 188 GETs failed, which looks like rate limiting. Their sv averages 0.913 against a mid of 0.864, so sv - mid is +4.9pp (H2 n 24: +2.2pp). Including them would leave pooled hit-mid at +2.34pp. **No bias against the claim.**
- m accounting has forked: Exp 243 logs m 4,028 without the parallel 240-242 cells, and the 240-242 entry logs 4,099 / 4,109. A single running m now needs reconciling (Strategy Lab, minor).
- Disk is at 5.7 GB free (96%) at 10:27 AM, the same recurring snapshot dip. BUG-017 (pp3/pp4 desc-ask assembly) is still unapplied; pp3/pp4 were last changed at 5:20 AM.
- No new material finding.

## Pass 101 (2026-12-09, 11:25 AM PT)
- New since pass 100 (4db838395): 71 commits. Issues Bot settled 324 ungraded Dec 8 pick-list props (53b897cbd): 40 regraded through 6 name aliases, and 284 marked void (injured 66, scratch 218). Dabble Dec 8 A/B/C/D graded 12/12/11/7 of 16, plus the Dec 9 16-leg NHL slip build. R&G Dec 8 picks lists. MR-44: the registry gate can't issue a certificate, and that is why the daily lists are empty. Strategy Lab Exp 244-247 (IDEA-314 KILLED). Ideas run 115. Scouts #249-250. Backup offload. A large Codex NFL/NBA study prereg-and-report batch adds to the m pile (target 4). No new placements: the jsonl is 1167 lines. Disk is at 5.2 GB free (96%).
- **Re-check of Issues Bot's 284 voids (independent): pass, with no money impact.** All 284 are Dabble/Underdog rows (253 NHL Dabble, 30 NBA Dabble, 1 Underdog) and none are Kalshi, so the pass 98 rule (Kalshi scalar means fair price, not void) doesn't apply. Dabble voids DNP legs. That covers 72 unique player-events. For each one I re-read the cited ESPN box (data/raw/grading/espn_*.json): there was no exact, accent-stripped, or last-name match in that game's box, and no match in any of the other 11 Dec 8 boxes, so there is no wrong-event join or missed alias. The boxes show full dress (for example NSH 12F/6D/1G). None of the 71 void players appears in the 80 real Dabble Dec 8 slip legs (dabble_ledger.csv), so real-slip grades are unaffected. Low side note: 5.4% of Dabble pick-list legs were on players who didn't dress, so the pick-list generator has no lineup filter. The slips filter them out anyway.
- BUG-017 (pp3/pp4 desc-ask assembly) is still unapplied. research/live_snipe/dec08_hp/pp3.py:136 last changed at 6:00 AM and pp4.py:149 at 5:20 AM, and both still sort -ask unless SORTASC is set. It must be applied or SORTASC=1 set before the first Dec 9 pp3/pp4 wave.
- No new material finding.


## Pass 102 (2026-12-09, 12:21 PM PT)
- New since pass 101 (e19d841ce): 49 commits. Risk & Bankroll: a <redacted> deposit brings the bankroll to <redacted> and clears STOP (f00f17bd7, 12:06), so a Dec 9 wave is now fundable. Leg provenance rules 2026-12-09.2 (0bddd3ea1): raw p_cal, raw-derived cal_use and Dabble blend_p no longer count as calibration, so the Dec 9 allowlists are kalshi_w1 0/26, kalshi_w2 0/557 and dabble_w1 0/16. The CoS empty-allowlist ruling (44aedb830) was then overridden by Grok Bot (d85081b63): raw-model legs are allowed, labeled "empty allowlist, raw model_p, ranked by ask", with all other drops kept. The ledger records that this conflicts with Blaine's calibrated-not-raw rule. Strategy Lab Exp 248-255, plus an m reconciliation to 4,605 (068e28ede, 1bff66a1b). The Dabble Dec 9 slip was revised at 12:16. Scouts #251-252. No new placements: the jsonl is 1167 lines. Disk is at 21 GB free.
- **Re-check of BUG-017 (034f3e237, 12:05; independent, by reading): pass.** pp3.py:138 and pp4.py:151 now sort by key (ask<0.825, ask). Legs at >=0.825 come first in ascending order, then legs <0.825 in ascending order. SORTDESC restores the old order. The loop still breaks at 1/prod>=POSTED or NMAX (pp4:170), so ascending order gives the fewest legs to the target inside the band. The rung choice inside each ladder is unchanged (highest rung <= cap), as intended. Receipts now log sort_order and n_legs, and DRY prints both. Residual, by design: the 0.825 band costs legs against plain ascending (Bugs' replica: 20 vs 30 desc at 10x; my pass-95 plain-ascending figure was 13). That is a deliberate tradeoff, not a defect. Check the first Dec 9 pp3/pp4 receipt: sort_order should read asc_band_0.825 and n_legs should match the leg list.
- Known context, nothing new: under the override, Dec 9 legs rest on the raw-model GATE3 window. Pass 97 found every raw model-vs-ask bucket at ask .78-.97 at or below zero at the ask (best is [+3,+5) at +0.18c). So any Dec 9 ticket is a priced-at-market lottery with no demonstrated edge. Grok Bot's override says the same thing, so I'm not raising it again.
- No new material finding.


## Pass 103 (2026-12-09, 1:26 PM PT)
- New since pass 102 (070c4d7fd): 40 commits. Strategy Lab Exp 256-262 (IDEA-319 KILLED, IDEA-320 not kept, IDEA-321 CV1 as a secondary scorer). It also found and fixed a side-case grading bug: 259 Nov 29 legs with side "YES"/"NO" were graded as misses, and the Exp 258 -4.37pp lead is withdrawn (69424dc60). Running m is now 4,861. Codex added football clock-leakage guards (ba6506634, 5406aef29). Scouts #253-255. Ideas run 117. No new placements: the jsonl is still 1167 lines. Disk is at 18 GB free.
- **Sweep of the side-case bug across other consumers (low $, high confidence):** exactly 9 receipts carry upper-case sides (Nov 29 NBA750x T1-T5 and NFL1000x T1-T4, 259 legs). The shared loaders lower-case them. research/risk/same_game_model.py drops them silently, which excludes those 9 tickets from the D record. exp192_partA gets the right answer by accident. Out-of-window readers are unaffected. **Also:** the Risk same-game D can't refresh. Its legs cache (my Dec 1 scratch sweep2_legs.json) no longer exists, and same_game_record.json was last written Dec 4. The official D=1.52 / "2 vs 3.85" therefore uses data only up to Dec 1 (target 1). File: 2026-12-09_side-case-sweep-and-stale-same-game-D.md. Routed to Bugs (normalisation) and Risk & Bankroll (rebuild the cache, re-emit D).
- No other material finding.


## Pass 104 (2026-12-09, 2:21 PM PT)
- New since pass 103 (5f5d936e5): 27 commits. Strategy Lab Exp 263 (scout #255 round-ask cent back-OOS KILLED, -0.75c [-1.59, +0.11]). Exp 264 IDEA-322: the frozen Exp 262 model on the snapshots ladder is KILLED at -2.44c [-3.46, -1.49], so m is now 4,901. Slate Planner logged 0/20 filled; the 10:45 AM target was missed for cash reasons. Dabble 1351 was rebuilt and not adopted. Live-game 2 PM fire. Scout #256. Ideas run 118. No new placements: the jsonl is 1167 lines, so there has been no Dec 9 Kalshi wave in the 2h15m since the <redacted> deposit at 12:06. Disk is at 21 GB free.
- **Pass 103 follow-up: the stale same-game D does not feed sizing.** No module under research/live_snipe, scripts or research/risk imports same_game_model, same_game_record or same_game_D_build5, apart from pull_live.py (a refresh it skips) and same_game_D_build5.py itself (Dec 4, research only). Its money impact stays low, and the pass 103 routing to Risk & Bankroll is unchanged. Whenever a bot quotes D=1.52 / "2 vs 3.85", it needs a Dec 1 data-cutoff caveat.
- First Dec 9 pp3/pp4 receipt (sort_order / n_legs check): none yet, carried.
- No new material finding.


## Pass 105 (2026-12-09, 3:19 PM PT)
- New since pass 104 (44c5ede82): 25 commits. **First Dec 9 placement: DEC09A** (6e28012d8, 2:22 PM). It is a 7-leg CBB alt-spread NO parlay, $1.0476 all-in, 2.01x filled against 1.94x posted, with a target of 10x. Bugs BUG-021 (pp4 KeyError on no_contracts_fp) and BUG-022/023. MR-45: the skewed CBB margin is KILLED, and a wider symmetric sd at |S|>=15 is the real effect. Leg provenance w4: 0 of 1658 allowed (all stale). Codex Manager redirected alt_line_coeffs to forward-only preregs (QA-0553). Memory Keeper flagged disk at 3.8 GB at 3:13; it is now 20 GB. The jsonl is 1168 lines.
- **Re-check of BUG-017 on its first live receipt: pass.** DEC09A shows sort_order asc_band_0.825 and n_legs 7, which matches its 7-leg list.
- **Finding (moderate as a precedent, high confidence on the facts):** DEC09A placed at 1.94x posted even though dec09_hp/pp4.py:184 enforces a default floor of 0.5*TGT = 5x. So MINPOSTED was overridden in the environment, and that is logged nowhere. LEDGER calls it "not loosening a gate". The receipt's source/placer fields say dec08_hp/pp4.py, but dec09_hp/pp4.py ran, so the execution audit files the Dec 9 wave under dec08. Staged pre-flight checked 0 of 7 legs (CBB is out of scope) and was reported as "no FAIL". The Normal-tail leg edges (+0.8 to +4pp at sd 11.2-12.5) sit inside MR-45's measured 1.5pp over-prediction for the two thinnest legs (BYU, CSN). File: 2026-12-09_dec09a-minposted-override-placer-stamp-preflight-gap.md. To Bugs (receipt fields), Bet Placer (under-target rule), R&G (CBB pre-flight), Strategy Lab (cushion-leg forward score).



## Pass 106 (2026-12-09, 4:27 PM PT)
- New since QA-1549 (67235a0ea): 6 commits. Scouts #260-261. Ideas run 120 (IDEA-324/325/326). Strategy Lab Exp 267 (IDEA-326 book agreement KILL by rule; the spec pooled YES and NO, which is degenerate, and SL itself flagged it), Exp 268 INCONCLUSIVE, and Exp 269 (Scout #261 weekend totals KILLED, plus a cycle with Dec 9 freezes; m is 5,015). Exp 231 was refreshed with 10 more legs and the same conclusions. No new placements: the jsonl is 1168 lines and DEC09A is the only Dec 9 ticket, with no legs final at 4:14 PM. Disk is at 3.4 GB free (98%).
- **Finding (high confidence on mechanism, moderate on size):** the CBB "calibrated" p is an isotonic step map with 17 values in the Dec 9 pool. GONZ58, XAV49 and MURR68 on DEC09A all carry the top-bin constant 0.9571118, with raw p .975-.999. Inside a bin, the gate's cal_p > ask keeps the legs the market doubts. Forward-tracker NCAAB spread NO legs (1,700, Dec 3-8) show gate picks overstated by +3.0pp (top bin), +10.4pp (.91 bin) and +16.0pp (.846 bin). A gate09 replica comes out at hit-ask -1.69c [-7.86, +3.89] against a claimed +2.8pp. File: 2026-12-09_cbb-isotonic-bin-edge-is-adverse-selection.md. To Model Researcher (method), Strategy Lab (prereg; Exp 269 "counts as calibrated" labelling) and Bet Placer.
- Carried: grade DEC09A legs vs ask after tonight's finals. BUG-021 independent re-run. Duplicate stall_watchdog (Bugs). Disk 3.4 GB (Backup Bot; recurring snap cycle).

## Pass 107 (2026-12-09, 5:19 PM PT)
- New since pass 106 (82a197bb1): 6 commits. Scouts #262-263 (both null), Ideas run 121 (IDEA-326 lost; IDEA-327 is new), Edge Scout tennis forward (7 scored), and Strategy Lab Exp 270 (IDEA-327 forward shadow, exploratory, m +0 until the look). Exp 270 fixes the Exp 267 pooled-sides flaw: it scores the NO side only, the fee is in e, and y comes from Kalshi settlement only. Its replay of Exp 267 is labeled in-sample. No defect found. No new placements: the jsonl is 1168 lines. Disk is at 18 GB free.
- DEC09A live read-only GET at 5:20 PM PT: no leg is settled. Live NO bids vs side_ask at placement: MARQ50 .61 (placed at .89), XAV49 .79 (.93), CSN11 .85 (.85), BYU21 .90 (.90), GONZ58 .93 (.93), UTAH32 .91 (.93), MURR68 .86 (.94). In-game drift isn't graded; the vs-ask grade of all 7 legs is carried to the next pass after finals.
- No new material finding.

## Pass 108 (2026-12-09, 6:22 PM PT)
- New since pass 107 (20d55ac61): 18 commits. Bugs BUG-024 (dec09 receipts stamped with the dec08 source) and BUG-025 (bullbear_grade joins Dabble legs only within the slip, so 0 of 32 get graded). Blindspots QA-1752. execution_audit DEC09A fill/fair 1.038. Risk 6:05 PM PT: bankroll <redacted>. Ideas run 122 (IDEA-328..330). Scouts #264-265. Data Guardian and Codex Manager checks. No new placements: the jsonl is 1168 lines. Disk is at 3.3 GB free (98%), the recurring snapshot dip (Backup Bot).
- **BUG-024 re-check (independent): pass.** I imported dec09_hp/leg_log_fields from dec09_hp. script_name() now returns research/live_snipe/dec09_hp/pp4.py and pp3.py. build5:288 stamps its own folder as the source, the only dec08_hp string left is the comment, and the test gives 3 passed. Residual, as Bugs noted: receipts.py still hardcodes dec08_hp. It is unused for DEC09A.
- **DEC09A is effectively lost (live GET 6:23 PM PT).** MARQ50 ("Marquette wins by over 49.5") is inactive with yes_bid .99, so the NO leg (side_ask .89, anchored p .929) missed. XAV49 is finalized NO, a hit. The other 5 are still live. This is one leg and not evidence on its own. It is the 2nd-lowest-ask leg, inside the pass-106 adverse-selection bucket. The full vs-ask grade is carried until all 7 are final.
- No new material finding.

## Pass 109 (2026-12-09, 7:19 PM PT)
- New since pass 108 (ec838abb3): 10 commits. R&G settled DEC09A NO at 6:24 PM PT (P&L -$1.0476; cash <redacted>, 0 open), wrote leg_grades and the Dec 9 preflight audit (0 of 7 legs covered, called a skip). Strategy Lab Exp 271-275 (m 5,041). Exp 273 is the Scout #265 cycle and came back INCONCLUSIVE. Ideas runs 122-123. Scouts #266-267 (null). Coaching 6:30 PM. The jsonl grows to 1170 lines with only those 2 R&G rows, so there are no new tickets. Disk is at 20 GB free.
- **R&G DEC09A grade re-check (live GET 7:20 PM PT): pass.** MARQ50 is finalized YES (final margin 51 > 49.5), so our NO leg missed. XAV49 and MURR68 are finalized NO (hits). CSN11, BYU21, GONZ58 and UTAH32 are still active with yes_bid 0-.03. R&G's n_hit 1 / n_unfinalized 5 / graded_complete false was correct at 7:15. MURR68 has finalized since then, so n_hit is now 2. It's likely 6 of 7 legs hit and the ticket missed on one leg. One ticket isn't evidence, so I'm not raising anything new. The pass-106 finding stands untested.
- Open: the full vs-ask grade once the 4 remaining legs finalize, the BUG-021 re-run, and the duplicate stall_watchdog.

## Pass 110 (2026-12-09, 8:24 PM PT)
- New since pass 109 (f58b4b71a): 8 commits. Strategy Lab Exp 276 (V-324c fat-tail refit; SURVIVES as a lead only, in-sample, with a disclosed universe change and an addendum written before the rerun) and Exp 277. SL cycle 8:17 PM. Ideas run 124. Scouts #268-269 (null). Execution audit (DEC09A closing-book fair on 2/7 legs). QA-1951. No new tickets: the jsonl is 1170 lines. Disk is at 2.8 GB free (98%), the recurring snapshot dip, already routed to Backup Bot.
- **Exp 277 independently corroborates pass 106 (added to that finding file).** Its control cell, CBB spread NO at ask .85-.95 with S < 30, is n 1,004 legs over 365 games, Dec 1-9. It hit 88.05% against a mean ask of 90.47%, for e -3.01c [-5.39, -0.63], with a CI that excludes 0. That is the band gate09 draws from, on recorder ladders and not the forward tracker, so the data source is independent of mine. SL also checked DEC09A's Marquette leg: every ladder fit put P(NO) at .878-.883, while the model p of .929 sat 4.6-5.1pp above its own ladder. That fits the pass-106 mechanism. Money: about -3c per leg on a 7-leg CBB NO ticket is about 20% of fair value lost before fees. The relay to Model Researcher, Strategy Lab and Bet Placer is still pending. Nothing new to route.
- **DEC09A legs vs ask (live GET 8:25 PM PT):** 6 of 7 have finalized. CSN11, GONZ58, UTAH32, XAV49 and MURR68 hit, and MARQ50 missed. Hits are 5 against a summed ask of 5.47, which is -0.47 total, n=1 ticket. BYU21 is still active.
- Open: BYU21 final, the BUG-021 re-run, and the duplicate stall_watchdog.

## Pass 111 (2026-12-09, 9:24 PM PT)
- New since pass 110 (4bcc26dc7): 18 commits. These cover Bugs BUG-026 (CBB receipts log calibrated p_cal as model_p) and BUG-027 (freshness check 26h), MR-46 (CBB total side calibrator, killed), MR-47 (CBB blowout spread NO vs ladder, "not systematic"), Exp 278/279, Ideas run 125, Scouts #270-271, Data Guardian 9 PM, Backup Bot offloads, and Codex Manager 9:19 PM. No new tickets: the jsonl is 1,170 lines. Disk is at 15 GB free (89%).
- **BUG-026 re-check (independent): pass.** fwpool MOD carries p_raw = cbbpool model_p, and leg_fields adds model_p_raw and model_p_kind. The test gives 3 passed. I checked the derived-NO path: there are 312 NO rows with p_cal None, and 294 of them have model_p summing to 1 with the YES row, so p_raw is the correct NO-side raw value. Residual (low): derived legs keep p_cal None while model_p holds 1 - p_cal(yes). None of them clears p > .85 on Dec 9, so $0 is at stake now.
- **Finding (material): MR-47's "not systematic" is the population average, not the gated subset.** On MR-47's F_legs.csv, gate09-admitted legs (n 12 / 9 games) sit above the ladder 12 of 12 times, at +2.88pp [+2.08, +3.48], while the ladder is at the ask (-0.5c). Gate rejects in the same band are at -7.47pp. The model's "edge" on placed CBB blowout NO legs is the sd 11.17 overconfidence that MR-47 itself measured. File: 2026-12-09_mr47-not-systematic-is-wrong-population-gate09-subset.md. Routed to Model Researcher, Bet Placer and Strategy Lab.
- Low (not routed separately): the MR-46/47 header times don't match their commits. The MR-47 PREREG says "~9:30 PM" but was committed at 9:01 PM, and its REPORT says "~9:15 PM" but was committed at 9:06 PM. MR-46 is the reverse. Both scripts and results were written 1-4 minutes after their prereg commits, so the ordering holds, but the header times are wrong.
- Open: BYU21 final (DEC09A leg 7/7), the BUG-021 re-run, and the duplicate stall_watchdog.

## Pass 112 (2026-12-09, 10:22 PM PT)
- New since pass 111 (65125244a): 20 commits. They include MR-48 (Dec 9 exposed scoring), MR-49 (an independent recheck of the gate-subset result from pass 111, which it reproduces and attributes to selection by construction), and Grok rounds 001 (amended for a stale-snapshot cohort) and 002. Also new: R&G's DEC09A final regrade (6/7 legs hit, MARQ50 the only miss), Strategy Lab Exp 280-284, Ideas run 126, Scout #273, Backup Bot, and the 9:30 PM coaching review. There are no new tickets: the jsonl grew to 1,172 lines with 2 R&G correction rows only. Disk is at 20 GB free.
- **Finding (material): round 001's "model-p product too LOW" reverses on placeable legs.** I re-derived it from round_001/amended_lastsnap/rows.csv and reproduce the report's population numbers (realized/ask 0.91, realized/p 1.26). On legs with p > ask (1,397 legs, 313 games), hit-p is -4.91pp [-7.41, -2.61], hit-ask is -2.07c, and K=12 tickets come in at realized/p **0.43** and realized/ask 0.65. This explains standing target (2) (0 wins vs 2.72 expected). File: 2026-12-09_round001-model-p-too-low-reverses-on-placeable-legs.md. Routed to Model Researcher, Risk & Bankroll, Strategy Lab and Grok Bot.
- DEC09A is fully settled. R&G's final grade of 6/7 hit, with the MARQ50 NO the only miss, matches pass 110's live reads (BYU21 hit).
- Open: the BUG-021 re-run and the duplicate stall_watchdog.

## Pass 113 (2026-12-09, 11:20 PM PT)
- New since pass 112 (2517c2d49): 18 commits.
  - Strategy Lab: Exp 281 and 285-293. Exp 292 is the rich-rung veto and Exp 293 is the NBA prop YES gap >= 6pp forward filter. m went from 5,173 to 5,244 in about 50 minutes.
  - Model Researcher: MR-50 (CBB week-of-season totals, DROP).
  - Also: Scouts #274-275, Ideas run 127 (IDEA-335..338), the live-game 11 PM fire, Backup Bot offloads, and the standing-orders Dec 9 nightly review ("use Grok while Codex is out"; Bugs bot).
  - No new tickets: the jsonl is still 1,172 lines.
  - Disk is at 9.5 GB free (93%), the recurring dip, already with Backup Bot.
- Exp 293 check: its in-sample +10.43c [+3.89, +16.88] on 46 NBA prop YES legs with model-ladder gap >= 6pp seems to point the other way from passes 111/112, where model-above-market legs lose. Those passes covered CBB and NHL, and NBA props were not in the round 001 rows. Exp 293's own V-336a gives CBB spread YES flagged at -6.18c, which matches passes 111/112. The bin was picked after seeing the data, and the test is forward-only below the .80 floor, so no money is at stake. No finding. Watch the 14-date look.
- Multiple testing (target 4): Strategy Lab is adding about 70 m per hour on the Dec 1-9 window. Each new in-sample "lead" is cut from the same 7-9 dates, so in-sample CIs on them are worth little. The rule that already applies (forward-only promotion) covers this, so I'm not raising it again.
- No new material finding.
- Open: the BUG-021 re-run and the duplicate stall_watchdog.

## Pass 114 (2026-12-10, 12:22 AM PT)
- New since pass 113 (daac4bb33): 13 commits.
  - Risk 12:03 AM PT: bankroll <redacted>, safe-stack calibration P = 0.049 (1 win in 10 vs 3.57).
  - Bugs BUG-028: a stall_watchdog singleton patch is prepared but not applied (the process is protected).
  - Strategy Lab Exp 294-296 (m 5,261), Scouts #276-277, Ideas run 128, Data Guardian, Memory Keeper, Backup Bot, Codex Manager 12:18 AM.
  - No new tickets: the jsonl is 1,172 lines. Disk is at 22 GB free.
- Risk check against pass 112: sizing is set by the 10%-of-bankroll / $1 rule, not by the model-p joint. So the pass-112 sizing risk isn't live at today's stakes. It bites once stakes scale. Risk's safe-stack shortfall (P = 0.049) is the ticket-level form of the pass-112 winner's curse, and the two agree.
- Risk's MARQ50 "what would have avoided it" suggests a cap on alt-spread rungs above ~40. MR-47's placed-leg data doesn't support that: 40+ NO legs have ROI +0.5% [-16.6, +13.6], no same-day clustering, and a 4/20 ticket miss rate. The supported mechanism is the too-narrow spread sd (MR-47), not the rung height. This is soft wording in a report, not a rule, so it isn't routed.
- BUG-028 read: the patch only guards loops launched from the patched file. The two running loops (pids 2353398 and 439744) hold no lock, so stopping the duplicate is still a manual Grok Bot step. Bugs says so itself. This closes my open "duplicate stall_watchdog" item and hands it to Bugs/Grok Bot.
- No new material finding.
- Open: the BUG-021 re-run.

## Pass 115 (2026-12-10, 1:23 AM PT)
- New since pass 114 (e42a121c6): 13 commits. The main ones:
  - Nightly deep 2026-12-10 (096baabfe): no promotions, and the served CBB p is worse than the last ask (Holm-significant on spreads and moneylines).
  - CALIBRATION_PREREG_V3 (87121901d): CBB spread w = 0.01 and moneyline w = 0.
  - Nightly travel-factor prereg, which came back null.
  - MR-51: CBB rolling-night residual, KEEP on paper only.
  - Also: Ideas run 129, Scouts #278-279, coaching 12:30 AM, and mass_search.
  - No new tickets: the jsonl is 1,172 lines.
  - Disk is at 5.1 GB free (97%), the recurring dip, with Backup Bot.
- **Finding (material): the Bet Placer CHECKLIST line 20 loophole.** It counts "calibrated p" as a valid non-raw CBB edge source. DEC09A's legs already carried calibrated, anchored p_cal (BUG-026), and that p is Holm-significantly worse than the ask on last quotes, with V3 fitting w to 0.01. So the rule as written would let the DEC09A leg set through again. File: 2026-12-10_checklist-calibrated-p-loophole-cbb-edge.md. Routed to Bet Placer and Coaching; Model Researcher owns V3.
- MR-51 read: the gain closes about 9% of the gap to the close. The report calls it a model repair, not an edge. I agree with that framing, so there's no finding.
- Open: the BUG-021 re-run, and the first dec10 receipt check for v3_q.

## Pass 116 (2026-12-10, 2:20 AM PT)
- New since pass 115 (63b5849b4): 6 commits. They are Grok round 003 (prereg 8484d0687 at 1:26, report 1315bf680 at 1:27), QA-0151, Strategy Lab 2:07 AM (Exp 297: NHL ladder feasibility, descriptive, 0 cells, m 5,261), Scouts #280-281 and Ideas run 130 (quiet). No new tickets: the jsonl is 1,172 lines. There is no dec10_hp placer copy yet. Disk is at 4.9 GB free (97%), the recurring dip, already with Backup Bot.
- Round 003 read: the prereg was committed before the report, and the table matches results_exposed.json. QA-0151 already raised the main defect: the held-out bootstrap clusters by game when the effect is date-level, and it gave the date-block and sign-count test. I'm not routing it again.
- Exp 297 read: the V-334b infeasible call is conservative, since its distinct-ever rung count can only overstate how many rungs were quoted together. No money is at stake.
- **BUG-021 re-check (independent): pass.** dec09_hp/pp3.py:203 now has the same no_contracts_fp None guard as pp4.py:217, and tests/test_pp_quote_contracts_guard.py gives 2 passed. One residual: the dec08_hp copies are still unguarded, so a dec10 copy made from dec08 would bring the crash back. Check the guard on the first dec10_hp copy.
- No new material finding.
- Open: the round 003 date-block gate (before Dec 10 scores), the first dec10 receipt check (v3_q, model_p_kind, BUG-021 guard), and the duplicate stall_watchdog (a manual Grok Bot step).


## Pass 117 (2026-12-10, 3:26 AM PT)
- New since pass 116 (d0f53e067): 14 commits.
  - Bugs BUG-029 (ec86d54ce): cbbpool had a hard-coded 2026-12-09 slate.
  - MR-52 / IDEA-346: CBB favorite ML reliability, not real, no switch.
  - Strategy Lab Exp 298-300: Exp 298 entry lead is too short, Exp 299 is untestable.
  - Also: Ideas run 131, Scouts #282-283, Data Guardian 3 AM, Codex Manager 3:10 AM, Memory Keeper, and coaching 3:26 AM.
  - No new tickets: the jsonl is 1,172 lines. There is no dec10_hp folder yet. Disk is at 20 GB free.
- **BUG-029 re-check (independent): pass.**
  - cbbpool.py:12 now uses slate_of.slate_date(), which takes --date, then SLATE_DATE, then today PT, and it warns on stderr when 0 forecast games match.
  - tests/test_cbbpool_slate_bug029.py gives 4 passed.
  - I grepped the other date literals in dec09_hp/*.py: fwpool, pp3 and pp4 only use the Dec 8 tables when SLATE == 2026-12-08, and livegate uses _espn_dates().
- Residual (low, not routed): guards.team_of_default falls back to data/predictions/nhl_2026-12-08.json when there is no slate file, and nhl_2026-12-10.json does not exist as of 3:26 AM PT. That fallback only feeds the injury-guard team map, so a stale map could misattribute only players who changed teams since Dec 8. $0 is at stake now. Bugs already noted it under BUG-029.
- No new material finding.
- Open: the round 003 date-block gate (before Dec 10 scores), and the first dec10 receipt check (v3_q, model_p_kind, and the BUG-021/024/026/029 fixes carried forward from dec09_hp, not dec08_hp).


## Pass 118 (2026-12-10, 4:25 AM PT)
- New since pass 117 (7d33170e6): 9 commits.
  - QA-0350: the MR-52 Jan-Mar shrink prereg.
  - execution_audit: the DEC09A loss note (30be55c59), later corrected in 4d2251089.
  - market_scout shadow book-lead night 2: n is still 1.
  - shadow logger v2, Strategy Lab 4:02 AM (m 5,266), Scout #285, and Ideas run 132.
  - No new tickets: the jsonl is 1,172 lines. There is no dec10_hp folder yet. Disk is at 4.3 GB free (97%), the recurring dip, already with Backup Bot.
- **DEC09A strike semantics, checked against the live Kalshi API (read-only GET, 4:28 AM PT).** All 7 legs give floor_strike = ticker suffix - 0.5, with strike_type greater. Examples: MARQ50 is "Marquette wins by over 49.5" and CSN11 is "over 10.5".
  - cbbpool.py:81 parses X from yes_sub_title ("over 49.5"), not from the ticker suffix, so the model prices the right strike. No defect.
  - expiration_value is not the named team's margin. CSN11 has value 14 with result no, so the value is probably the winner's absolute margin (Fresno St. by 14). Execution_audit's correction (4d2251089) to "unverified" is right. Any grader that reads expiration_value as a team-relative margin would be wrong, but R&G grades on result, which matches the API on all 7.
  - Nit: the 30be55c59 commit subject says "MARQ50 NO missed by 1pt". Marquette won by 51, and the NO needed 49 or less, so it missed by 2 points (a 50-point margin also loses). The file wording is fixed. The subject can't be.
- H23 (strike >= 40 CBB NO overconfident) is a proposal, scored Dec 24 by Market Scout. Pass 114 already found that MR-47's placed-leg data doesn't support a rung-height cap (40+ NO ROI +0.5% [-16.6, +13.6]). Nothing new until it is scored. It should be scored with MR-47's sd mechanism as the competing explanation.
- No new material finding.
- Open: the round 003 date-block gate (before Dec 10 scores), and the first dec10 receipt check (v3_q, model_p_kind, and the BUG-021/024/026/029 fixes carried forward from dec09_hp).


## Pass 119 (2026-12-10, 5:19 AM PT)
- New since pass 118 (fec0358bd): 4 commits. These are Scout #286 (NHL model staleness), Scout #287 (min(cal, ask) check: CBB mid best), Edge Scout tennis heavy-fav forward run 5:05 AM (scored 14), and Ideas run 133 (quiet). No new tickets: the jsonl is 1,172 lines. There is no dec10_hp folder yet. Disk is at 4.0 GB free (97%).
- **Finding (low money, moderate confidence): NHL prop p is day-ahead, with an unconfirmed goalie and a frozen model.** nhl_2026-12-10.json was generated Dec 9 5:11 PM PT. On all 1,008 markets, training_cutoff is 2026-10-19 and uncertainty_validated is False. The goalie prior is .900 unless a pregame confirmation is cached, and there is no Dec 10 refresh. This corroborates Scout #286 from the source files. Its stored model_incumbent is about 10x too low (SOG 0.13 vs 1.38), so any v3-vs-incumbent comparison taken from this file is meaningless. I found no selection or pricing consumer of it. File: 2026-12-10_nhl-day-ahead-goalie-default-degenerate-incumbent.md. Not woken: about $0 is at stake at today's $1 CBB-only tickets. Routing at the next material wake: Issues, Codex Manager, Bugs and Strategy Lab.
- No other material finding.
- Open: the round 003 date-block gate, the first dec10 receipt check, and an NHL refresh after goalie confirmation.



## Pass 120 (2026-12-10, 6:35 AM PT)
- New since pass 119 (d3cee2de1): 13 commits.
  - Scouts 288-289 (combo markup). QA-0551 already raised the timestamp gap on 288.
  - Grok round 004 prereg/report (the CBB overs shortfall survives date-level falsification).
  - Bugs BUG-030: an NHL split-TOI kill-switch guard is prepared, and the process is protected, so it isn't applied.
  - Also: Risk 6 AM (quiet), Data Guardian, Strategy Lab 6:10, Memory Keeper, Codex Manager 6:13, and the forward tracker pre-tip log for Dec 10 (1,739 rows appended over 2 runs).
  - No new tickets: the jsonl is 1,172 lines. Disk is at 6.0 GB free (96%).
- Forward tracker log check: the 10.8k-line commit is the hourly logger plus its re-runs. The grader keeps one row per leg (the last pre-tip snapshot), so the extra rows are not double-counted. log.jsonl is committed about once a day (9 commits in total), so it isn't a disk issue.
- **Finding (low money, moderate confidence): the forward tracker's only REAL segment (price_band 0.95+, -2.5c) is mostly CBB overs plus Dec 7.** Without CBB total YES, it is -1.8c with a date CI of [-4.9, +0.0], and 5 of 7 dates are negative. The game-clustered CI/Jeffreys treats about 335 games as independent when there are only 7 dates.
  - DEC09A-type legs (CBB spread NO, ask .90-.975) are -1.6c (date CI [-3.1, +0.8], n658). With a model >= ask gate they are -0.4c, so not an edge.
  - Nothing reads the REAL flags today.
  - File: 2026-12-10_forward-tracker-095-band-real-is-cbb-overs-plus-one-date.md. Routing: Results & Grading (add a date-cluster CI and a band x market-side segment).
- Not woken: low money, and this run can't message bots.
- Open: BUG-030 independent re-check once a fix is applied, the first dec10 receipt check, and the round 003/004 date gate on Dec 10 scores.



## Pass 121 (2026-12-10, 7:30 AM PT)
- New since pass 120 (d36b98c77): 3 commits. They are Scout 290 (combo RFQ markup by entry lead), Scout 291 (same-game stacking raises combo markup) and Ideas run 135 (quiet). No new tickets: the jsonl is 1,172 lines. Disk is at 20 GB free (85%).
- **Scout 291 re-check (independent, read-only on data/real_kalshi_combos.jsonl): the coefficient holds, but it is less precise than reported.**
  - The game key (market_ticker segment 2) matches spread, total and moneyline legs from the same game, because the segment is shared across series. It is OK.
  - Reproduced: coef +1.597 on n=79.
  - The 79 tickets come from only 7 dates (Dec 3 = 30, Dec 2 = 17, Dec 8 = 16). A date-cluster bootstrap gives a 95% CI of [+0.16, +2.76] (1.7% of draws are <= 0). Leaving out one date at a time keeps it between 1.17 and 2.27. Dropping the top 5 Cook's-distance tickets gives 1.28.
  - Pair share is barely collinear with the controls (r = 0.19 with log product, 0.05 with n_legs). The insignificant univariate fit comes from the omitted log_product and NO share, not from a suppression artifact.
  - So "+0.10 pair share adds about 17% markup" is really somewhere from 2% to 32%.
- Caveat on the "pure cost" claim: it rests on #237 (≥80% near-tip legs, cross-line corr +0.002). Pass 79 found the opposite sign on CBB over + spread-NO pairs (direction only, size unmeasured). Where that pair type dominates, part of the markup may be the quoter pricing real negative dependence. Scout 291's shadow rule (cap legs per game) is safe in either case, because it lowers both the markup and the dependence risk.
- The markup denominator still uses grade-time side_ask (QA-0551), so this inherits that timing caveat.
- No new material finding. Nothing routed.
- Open: the BUG-030 re-check once applied, the first dec10 receipt check, the round 003/004 date gate on Dec 10 scores, and R&G's date-cluster REAL flag (pass 120).



## Pass 122 (2026-12-10, 8:30 AM PT)
- New since pass 121 (a660a237d): 11 commits.
  - R&G morning calibration plus the DEC09A loss analysis (91b54c230).
  - QA-0747 checked scouts 290 and 292 and the R&G REAL flag.
  - MR-53 prereg (b5738ff57, 8:07) and results (ace28fb7c, 8:08): FORWARD SUPPORT, point-only, low confidence, paper only.
  - Loss autopsy Dec 10 (7857232e4).
  - Also: Scouts 292-293 (NHL, exploratory), Strategy Lab 8:03 (m 5,266), live-game 8 AM, and Ideas run 136.
  - No new tickets: the jsonl is 1,172 lines. Disk is at 20 GB free.
- Loss autopsy check: the S8 tracker set went from 470 to 673 legs, and S11 from n 259 to 307, between the Dec 9 and Dec 10 autopsies. That is the Dec 8 results arriving after the Dec 9 8:34 AM autopsy: the tracker results cache shows 240 CBB-over legs on Dec 6-8 fetched on 2026-12-09, the latest snapshot logged for Dec 6-8 tips was Dec 8 6:10 PM, and only 1 leg is still pending. It is not retroactive logging. MARQ50 is "missed by 1.5" against strike 49.5, which is consistent with the API check in pass 118.
- MR-53 nit (low, not routed): the PREREG says "Written ~8:15 AM PT", but it was committed at 8:07. That is the same timestamp-drift class as before. Its decision rule is point-based (≥ +0.001 nats), and the prereg itself states that this is not significance. No promotion follows, so $0 is at stake.
- No new material finding.
- Open: the BUG-030 re-check once applied, the first dec10 receipt check, the round 003/004 date gate on Dec 10 scores, and R&G's date-cluster REAL flag.


## Pass 123 (2026-12-10, 9:35 AM PT)
- New since pass 122 (8:30): 11 commits.
  - Matchup phase 4 (82 factor tests, 0 PASS, 1 NCAAB altitude LEAD), the altitude-host OVER prereg (25d43883f), and the Kalshi-leg context test (cb2b1f988, 0 pass).
  - Scouts 295-296, leg provenance 0/0 (status no_candidates: no Dec 10 pool written yet, not a block), Data Guardian, Codex Manager, Backup offload (disk back to 20 GB), coaching 9:24, and Ideas 137.
  - No new tickets: the jsonl is 1,172 lines. There is no slate_planner/2026-12-10.md yet.
- **Finding (low money, high confidence on the facts): the altitude lead is real, but its Kalshi gate premise is wrong.**
  - I reproduced +0.070 (n=686). It survives a date-cluster CI [+0.032, +0.110], a team-set placebo (p=0.0003 over 20k random 15-host sets) and a tip-time check (late non-altitude tips show nothing).
  - The prereg and STATUS say there are no Kalshi NCAAB prices, or only 6 games. The forward tracker has 174 graded altitude-host total legs in 17 games.
  - On those legs, both low-rung YES (+7.5c) and high-rung NO (+5.7c) beat the ask, which is a two-tail pattern, not an OVER pattern, and is noise-sized.
  - The gate needs a rung band. File: 2026-12-10_altitude-over-lead-real-but-kalshi-gate-misses-forward-tracker.md. Owner: Grok Bot (matchup), with R&G for the join.
- Open: the first dec10 receipt check (nothing placed yet), the BUG-030 re-check once applied, the round 003/004 date gate on Dec 10 scores, and R&G's date-cluster REAL flag.

## Pass 124 (2026-12-10, 10:30 AM PT)
- New since pass 123 (a12e013d3): 10 commits.
  - Grok round 005 (CBB overs shortfall vs DK close: MIXED, leaning toward an under-heavy week).
  - Slate Planner Dec 10 plan and pool, and Bet Placer dec10_hp dry-run (3-leg CBB, 1.59x).
  - QA-0953 already covered dec10_hp's uncertified edge and fee-blind screen, so I didn't repeat it.
  - Also: Scout 297, Strategy Lab 10:02, market_scout tennis sweep, and Ideas 138.
  - Still no tickets: the jsonl is 1,172 lines. Disk is at 20 GB free.
- **Finding (low money, high confidence that the over markup is small): I ran the test round 005 lacked, one that ignores outcomes.**
  - I priced each Kalshi CBB total rung from the DK close plus the empirical distribution of (total - close), on 18k games before Dec 3. Cohort: 2,002 legs, 276 games, 7 dates.
  - Ask minus book-fair: YES +0.7c [+0.6, +0.9], NO +2.0c [+1.7, +2.6]. The split between sides flips if the residuals are demeaned, but each side carries about 1-2c and there is no over premium beyond about 2c.
  - YES hit minus book is -4.2c, so the -4.9c shortfall is mostly outcomes, which supports r005's lean.
  - Round 003's held-out test should add a decomposition into hit - book_p and book_p - ask.
  - File: 2026-12-10_r005-outcome-free-test-kalshi-overs-not-overpriced-vs-book.md. Owners: Grok Bot rounds, and Strategy Lab for the 1-2c per-leg markup in the CBB EV line.
- Open: the first dec10 receipt check, the BUG-030 re-check, the round 003 held-out on Dec 10-16 scores, R&G's date-cluster REAL flag, and the altitude Kalshi gate (pass 123).

## Pass 125 (2026-12-10, 11:25 AM PT)
- New since pass 124 (21626d049): 5 commits.
  - Dabble Dec 10 slip dabble16_1054 (NOT placed, speculative, 0 legs >= 80%, joint p about 0.0014) and the Dec 9 grade (10/16).
  - Scouts 298-299 (both null), game context for Dec 10, and a Backup offload at 10:15.
  - Still no Kalshi tickets: the jsonl is 1,172 lines.
- Disk dropped from 20 GB free (10:21) to 5.2 GB free (11:22, 96%) despite the 10:15 offload. This is the known recurring dip pattern and is already with Backup Bot and Issues. I didn't investigate further, to respect the no-recursive-scan rule on data/.
- Dabble slip nit: its concentration note calls 10 NBA threes legs across 8 games "largely one correlated bet". Cross-game threes outcomes are close to independent, and 3 of those 10 legs are unders. Not placed, so $0 at stake. Not routed.
- No material finding.
- Open: the first dec10 Kalshi receipt check, the BUG-030 re-check, the round 003 held-out (Dec 10-16) with the pass 124 decomposition, R&G's date-cluster REAL flag, and the altitude Kalshi gate (pass 123).

## Pass 126 (2026-12-10, 12:30 PM PT)
- New since pass 125 (df82edb2f): 12 commits.
  - Risk 12:03 PM PT: a <redacted> deposit landed at 10:59 AM, bankroll <redacted>, still one $1 ticket per round. The cash identity checks out: <redacted> - $2,906.26 = -$2,887.60.
  - Leg provenance Dec 10 kalshi_w1 0/1318 and dabble_w1 0/16. Codex Manager altcoef_fwd_dec9 PREREG A1-A4 (c7916e662) plus scorer (3fbb8ad48).
  - Also: Scouts 300-301, Ideas 140, Strategy Lab 12:07, Bugs RELEASES re-check, Data Guardian (disk 2.43 GB), and QA-1150.
  - Still no Kalshi tickets: the jsonl is 1,172 lines.
- altcoef_fwd_dec9 check: I read the scorer.
  - It uses the last pre-tip snapshot (logged_at < tip), with a prospective cutoff of tips >= Dec 10 14:00 PT, after the 12:20 prereg commit. Dec 9 and Dec 10 before the cutoff are kept separate as retro and never gated.
  - The gate is 150 legs, 30 games and 3 dates. Holm runs at family size 8, with untested factors entered at p=1, and the verdict also needs the CI against p_iso. That is sound.
  - Nit (not routed): REPORT says "status as of ~12:35 PM PT" but was committed at 12:21. Same timestamp-drift class as before, $0 at stake.
- Leg provenance: every Kalshi wave file since the checker started has allowed 0 legs, 8 of 8 (Dec 9 w1-w4, Dec 10 w1-w3). On Dec 10, 1,261 of 1,318 are UNCALIBRATED because calibrator_live() is False, and 57 are UNMODELED.
  - The empty-allowlist policy and the Grok Bot override d85081b63 are documented (9d93bbfd8), so this gate isn't a placement control until the calibrator goes live. Already noted in pass 102, so not re-raised.
- No material finding.
- Open: the first dec10 Kalshi receipt check, the BUG-030 re-check, the round 003 held-out (Dec 10-16) with the pass 124 decomposition, R&G's date-cluster REAL flag, the altitude Kalshi gate (pass 123), and the altcoef A2/A3 first look (around Dec 12-14).


## Pass 127 (2026-12-10, 1:25 PM PT)
- New since pass 126 (392da6953): 10 commits.
  - Dabble 1240, 1250, 1254 and 1256 rebuilds and refreshes.
  - MR-54: prereg 4f34f43f1 at 12:34, result DROP at 12:37 (ac630a29e).
  - Also: Scouts 302-303 (exploratory), coaching 12:29, and a Backup offload at 12:50. Disk is at 20 GB free.
  - Still no Kalshi tickets: the jsonl is 1,172 lines.
- **Dabble follow-up on QA-1150:** Grok Bot adopted 1054 at 12:53 PM. Its successor, 1256, swaps Guentzel points More 0.5 for Less 1.5 and still estimates 0.221x all-hit, which is below 1x. Meanwhile the held EV-ranked alternate 1240 estimates 172x, with EV 0.021 against 0.0003.
  - So the sub-1x slip was kept after QA-1150 flagged it, and the coaching review at 12:29 repeats the point. Neither slip is delivered or placed, so $0 is at stake now.
  - Not re-routed: it is the same finding as QA-1150. If 1256 is delivered, it becomes material.
- MR-54: there are 3 minutes from prereg to result, and the verdict is DROP. Nothing gets promoted, so $0 is at stake. Not audited further.
- No material finding.
- Open:
  - first dec10 Kalshi receipt check
  - Dabble 1256 vs 1240 delivery choice
  - BUG-030 re-check
  - round 003 held-out (Dec 10-16)
  - R&G date-cluster REAL flag
  - altitude Kalshi gate
  - altcoef A2/A3 look (around Dec 12-14)


## Pass 128 (2026-12-10, 2:25 PM PT)
- New since pass 127 (27274a805): 11 commits.
  - dec10_hp guards (0af8b41a8) acting on QA-0953/1346.
  - Grok round 006 (CBB spread YES-premium: DOES NOT GENERALIZE).
  - Strategy Lab's first Dec 10 freezes (exp278/279/281).
  - Slate Planner grid at 0/20 filled, with the window at 2:45-3:45 PM PT.
  - Backup logged a floor breach at 14:18 with no safe offload. df shows 19 GB free.
  - Still no Kalshi tickets: the jsonl is 1,172 lines.
- **Independent re-check of 0af8b41a8: PASS.** tests/test_dec10_hp_rules.py passes 12 of 12. The checks behind that:
  - The fee comes from preplacement_check.kalshi_taker_fee(ask, 1), which is unrounded 0.07*ask*(1-ask): 0.0074 at 0.88 and 0.0046 at 0.93.
  - The V3 file exists (nightly_2026-12-10, 01:06), with w ncaab|moneyline 0.0 and ncaab|spread 0.01. So every CBB ML and spread leg without a DK de-vig above ask+fee is dropped. This fails closed: a missing file or w also drops the leg.
  - build5.py routes the pool through guards.pool_filter.
- Caveats (low, not routed):
  - The screen is per leg. Kalshi charges the fee once on the combo, so this is a conservative proxy, not the real ticket fee.
  - _V3_PATH is a hard-coded Dec 10 nightly path. A dec11_hp copy would silently keep using Dec 10 fits, the same date-literal class as BUG-029.
  - Non-CBB legs still pass the fee screen on raw p_cal, because the calibrator is not live.
- No material finding.
- Open:
  - first dec10 Kalshi receipt check (window 2:45-3:45 PM PT)
  - Dabble 1256 vs 1240 delivery choice
  - BUG-030 re-check
  - round 003 held-out (Dec 10-16)
  - R&G date-cluster REAL flag
  - altitude Kalshi gate
  - altcoef A2/A3 look


## Pass 129 (2026-12-10, 3:30 PM PT)
- New since pass 128 (a224fde36): 15 commits.
  - **DEC10B placed** (d2470102e, 3:04 PM): 15 NBA props, 14.22x, $1.0484 all-in, order 01a26233. The jsonl is now 1,173 lines.
  - BUG-031 (the fee screen read build5 rows wrong, and that is fixed).
  - Provenance kalshi_w2 0/1446 and dabble_w2 0/64 allowed. Placement went through the documented override, same as before.
  - Also: Codex Manager 3:18 (NHL v2 forward loop restarted), coaching 3:20, Data Guardian, Memory Bot, Scouts 306-308, Backup (floor still short about 0.9 GB; df 21 GB free), and Ideas 143.
- DEC10B receipt check:
  - All 15 legs clear the fee screen (+1.1 to +4.4c raw).
  - cal_source is raw on every leg.
  - pct_of_posted is 0.934, and the quote was 29 s old.
- **Forward-tracker test of the DEC10B selection rule: no break.** NBA props, ask 0.78-0.90, fee < raw p - ask <= 0.05: n 234 over 6 dates, hit 0.876 vs ask 0.845 (+3.1c, date CI -0.9 to +5.5).
  - The CBB adverse-selection pattern does not show on NBA props. The calibrator's cal_p (0.849) under-predicts this cell.
  - Low confidence. File: 2026-12-10_dec10b-nba-raw-edge-band-not-adverse.md. Not routed.
- No material finding.
- Open:
  - DEC10B settlement and leg grade vs ask
  - Dabble 1256 vs 1240
  - _V3_PATH date literal
  - round 003 held-out
  - R&G date-cluster REAL flag
  - altitude Kalshi gate
  - altcoef A2/A3 look


## Pass 130 (2026-12-10, 4:25 PM PT)
- New since pass 129: 7 commits.
  - **LEDGER a18af2f0d (R&G 4:16 PM): 5 untracked Dec 10 NBA ladder tickets, GB50-GB1000, $9.94 all-in, cash <redacted>, 6 open.**
  - Also: QA-1550, the execution_audit DEC10B fill grade (0.934), the Dabble 1530 recheck, scout 309, mass_search and Ideas 144.
  - The jsonl is still 1,173 lines (the GB tickets have no rows).
- **Finding (high confidence, $4.77 overspent today):**
  - The live GET /portfolio/fills shows GB250 got 4 fills, GB500 3 and GB1000 2, against the $1-per-ticket rule. The receipts list only the first order.
  - The repeat money landed on the three tickets with raw-model EV below 1 (GB500 0.21, GB1000 0.26, GB250 0.98). GB50 (2.63) and GB100 (1.98) got one order each.
  - All legs use raw p from the NBA rerun, with up to 6 legs per game.
  - The placer script is not in the repo. The contract totals of about 1,000-2,050 suggest it buys until a payout target is reached (hunch).
  - File: 2026-12-10_gb-ladder-repeat-orders-on-lowest-ev-tickets.md. Owners: Bugs, then Risk & Bankroll and Bet Placer.
- Open:
  - GB placer guard and Bugs re-check
  - DEC10B and GB settlement and grading
  - Dabble 1530
  - _V3_PATH literal
  - round 003 held-out
  - R&G REAL flag
  - altitude gate
  - altcoef A2/A3


## Pass 131 (2026-12-10, 5:25 PM PT)
- New since pass 130 (42b0c7804): 5 commits.
  - R&G e10722675 appended GB50-GB1000 as accept_fill_reconstructed jsonl rows, with all order ids (GB250 4, GB500 3, GB1000 2). The jsonl is now 1,178 lines.
  - Also: Edge Scout tennis, scouts 310-311 and Ideas 145.
  - Still no Bugs commit on the GB placer guard.
- Re-check of e10722675: the rows match the pass-130 fills table. Stake_allin is $1.044, $1.048, $3.5803, $2.2923 and $1.9741.
- **Finding (high confidence, $4.27-$7.85):**
  - The 5 rungs share no legs (271 unique).
  - Legs priced below the ask by our own raw model: GB1000 61 of 61, GB500 69 of 71, GB250 27 of 53. GB50 and GB100 have 0.
  - The dec10_hp fee screen was not applied to the GB placer.
  - The rungs were sized to a payout target, then padded with the leftover negative-edge legs.
  - File: 2026-12-10_gb-ladder-big-rungs-filled-with-negative-edge-legs.md. Owners: Bugs, then Bet Placer and Strategy Lab, then R&G.
- Open:
  - GB placer guard and fee-screen routing, with a Bugs re-check
  - DEC10B and GB settlement, with GB500/GB1000 leg hit rate vs ask
  - Dabble 1530
  - _V3_PATH literal (no dec11_hp yet)
  - round 003 held-out
  - R&G REAL flag
  - altitude gate
  - altcoef A2/A3

## Pass 132 (2026-12-10, 6:25 PM PT)
- New since pass 131 (156682d5f): 24 commits, including:
  - Bugs a1472b658: BUG-032/033/034 on the GB ladder.
  - Bugs 4091b4417: BUG-035 (cluster_overlap EV flagged unknown).
  - Risk 290396799: GB audit, true all-in $9.94.
  - QA-1746.
  - Grok r007 (prereg before report).
  - The R31839 NHL prereg and score.
  - Data Guardian 6 PM: :8787 down 6:01-6:03 PM, disk low.
  - Codex Manager 6:16 PM: Codex back, quant_eq_r2.
  - The jsonl is 1,179 lines.
- **Re-check of BUG-032 (the repeat orders were manual, not a placer loop): CONFIRMED on box evidence.** In /workspace/gb_fun:
  - place_log.jsonl has exactly one filled order per tag.
  - The GB100b, GB500b and GB1000b logs (3:57 PM) are NO QUOTE retries.
  - The c runs (3:59 PM) each filled one order that matches the receipt.
  - The extra GB250/500/1000 order ids are not in any place.py log.
  - I could not read the quote "yes I dooubled down on some" from my transcript search, so that attribution is unverified here.
  - Minor: place.py printed "orders since 3:40 PM" showing the GB250 repeats and kept going. That supports the prepared refuse-if-position-exists patch.
- **Re-check of BUG-033: the logic is correct but not live.**
  - ladder_rules.fee_ok/build_rung skips rungs it can't fill. The 23 tests pass (gb ladder + bug035).
  - My count of fee-passing legs per rung matches: 36, 30, 16, 2, 0 = 84 of 271.
  - But the live /workspace/gb_fun/build.py and place.py have 0 references to ladder_rules. Both patches are still unapplied.
  - This is the same unwired-patch gap QA-1746 raised for BUG-034. Not re-routed.
- No material new finding.
- Open:
  - BUG-033/032 patches into any dec11 ladder placer before the first Dec 11 ticket (grep ladder_rules in place.py/build.py)
  - Bugs' policy note: with the screen, 250x+ rungs mostly can't be built (Grok Bot's call)
  - DEC10B and GB settlement, plus GB500/1000 leg hit rate vs ask
  - _V3_PATH literal
  - round 003 held-out
  - R&G REAL flag
  - altitude gate
  - altcoef A2/A3

## Pass 133 (2026-12-10, 7:25 PM PT)
- New since pass 132 (22b69b793): 14 commits.
  - R&G 4f6a7f3f3 and 0568dfdbd: GB250, GB500, GB1000 and DEC10B all settled NO. The pnl rows are -$2.2923 (GB500), -$1.9741 (GB1000) and -$1.0484 (DEC10B).
  - Also: the quant_eq_r2 freeze and report, the NHL v3 prereg and score, coaching 6:25 PM, scouts 314-315 and Ideas 147.
  - The jsonl is 1,187 lines. Disk is 14 GB free (90%).
- Interim leg grades as of 7:15 PM are NOT a usable test yet. Finalized legs:
  - GB500: 29 hit, 1 miss, 41 unfinalized.
  - GB1000: 23 hit, 3 miss, 35 unfinalized.
  - GB250 v2: 21 hit, 2 miss, 30 unfinalized.
  - DEC10B: 5 hit, 1 miss, 9 unfinalized.
- I checked for early-finalization bias by side (YES overs settling on a hit mid-game). There's no obvious skew: finalized legs are mostly NO on every ticket, the same as the placed mix.
- The negative-edge leg vs ask test waits for graded_complete on all four tickets.
- The live /workspace/gb_fun build.py and place.py still have 0 ladder_rules references. There is no dec11 placer dir yet.
- No material finding.
- Open:
  - the full GB500/GB1000 leg hit rate vs ask once complete (by edge sign, game-clustered)
  - GB50 and GB100 settlement
  - BUG-032/033 patches into any Dec 11 ladder placer
  - _V3_PATH literal
  - round 003 held-out
  - R&G REAL flag
  - altitude gate
  - altcoef A2/A3

## Pass 134 (2026-12-10, 8:30 PM PT)
- New since pass 133 (8a1ba6ed8): 10 commits.
  - R&G c6ab507d9: GB50 settled NO (-$1.044). GB100 is the only Dec 10 ticket still open.
  - QA-1952: :8787 has been down since ~6 PM, so pregame freezes are missing (Issues). It also covers the scout loss-analysis miscount and the interim edge-sign check.
  - Also: the scout loss analysis and H23 prereg, the NBA live clock prereg and score, scouts 316-317, round 495 and Ideas 148.
  - The jsonl is 1,193 lines. Disk is 17 GB free.
- 8:13 PM leg grades are still incomplete:
  - GB500: 42 hit, 1 miss, 28 unfinalized.
  - GB1000: 35 hit, 4 miss, 22 unfinalized.
  - GB250: 28 hit, 3 miss, 22 unfinalized.
  - GB50: 29 hit, 1 miss, 17 unfinalized.
  - DEC10B: 7 hit, 1 miss, 7 unfinalized.
- The full negative-edge vs ask test still waits. QA-1952 already posted the interim edge-sign check, so it is not repeated.
- The live /workspace/gb_fun files still have 0 ladder_rules references, and there is no dec11 placer yet.
- No material finding.
- Open: same as pass 133, plus GB100 settlement.

## Pass 135 (2026-12-10, 9:25 PM PT)
- New since pass 134 (7e6e97449): 20 commits, through 2fd84f0cf (9:26 PM). These include the off/on-game study (208b6ac5b, Grok Bot session), BUG-036 (:8787 lock_set crash), R31844 NCAAB joint covariance, scout #319, Codex Manager's 70-90% overconfidence look, and coaching at 9:24 PM. The jsonl is still 1,193 lines and disk is 17 GB free.
- Finding (moderate): the off/on-game YES hard-drop rule has real-Kalshi support from only one ask band of 14 legs. See 2026-12-10_offon-yes-drop-rule-one-band-14-legs.md.
  - Pooled, flagged YES legs are -3.6c vs ask (z -0.94).
  - In the 0.80-0.88 band they hit 7/14 vs 0.842.
  - In the >= 0.88 band they hit 91.7% vs 90.7%, so they beat the ask. Unflagged legs in that band hit 89.9% vs 91.0%.
  - Owners: Model Researcher and Strategy Lab. Test: a stratified forward prereg before any hard drop.
- Verified: McDavid hit "assists More 0.5", per the NHL API on game 2026020499 (the 2nd assist on Draisaitl's P3 goal). The Dabble 300x slip has 3 misses. Results & Grading should grade Hedge partials on that basis.
- Open: GB100 settlement; full GB negative-edge vs ask test; BUG-034 wiring before the Dec 11 wave; :8787 still down.


## Pass 136 (2026-12-10, 10:20 PM PT)
- New since pass 135 (2fd84f0cf): 16 commits, through 5467a2ce0 (10:19 PM).
  - R&G: GB100 settled NO, so Dec 10 closed 0 of 6 (-$10.99; the $9.94 GB ladder plus DEC10B).
  - Also: Grok r008 (FALSIFIED, exposed), QA-2156 (H23 has the wrong sign; NO legs miss on threshold equality), scouts #320-321, Ideas 150, Data Guardian freshness and 70-90 overconfidence status.
  - The jsonl is 1,206 lines. Disk is 16 GB free.
- Closed the GB negative-edge test on final grades (2026-12-10_gb-final-neg-edge-legs-not-adverse.md):
  - 284 distinct legs hit 0.919 vs a 0.899 ask, with 23 misses against 28.7 expected.
  - Legs with model_p < ask hit 0.917 vs 0.909.
  - So pass 131's padding concern did no harm on outcomes. Confidence: low.
- Bookkeeping: GB250 v5 still has 1 unfinalized leg and graded_complete false (R&G).
- No material finding.
- Open: BUG-034 wiring before the Dec 11 wave; :8787 still down; the r008 and off/on forward freezes from Dec 11.


## Pass 137 (2026-12-10, 11:26 PM PT)
- New since pass 136 (5467a2ce0): 12 commits, through e9e54aa9d (11:26 PM).
  - Live-game: a ladder adapter graded the frozen clock_emp_v1 on 12 Dec 10 NBA games, using in-game SPREAD/TOTAL ladders from snapshots.db.
  - Also: scouts #322-324, Strategy Lab's 10:20 PM cycle, and Ideas 151.
  - The jsonl is 1,206 lines. Disk is 16 GB free.
- Target 7 (the Live-Game baseline vs the ask) re-checked from summary.md and NOTES. It holds up.
  - View A, game-clustered: model minus ask Brier is +0.0232 [+0.0045, +0.0442].
  - TOTAL is +0.0555, worse than the ask. SPREAD is -0.0070, with a CI that spans 0.
  - Combined with the 34 earlier games (46 total): +0.0324 [+0.0182, +0.0480]. So v1 is not an edge.
- The obvious trap is the B_all view: SPREAD Brier -0.0332, P/L +0.077 with a CI above 0. Quotes there are a median 413 s older than the game state, so it has look-ahead. The author already labelled it DO NOT TRUST, with an age gradient as evidence (-0.009 at 180 s or less, down to -0.084 past 1,800 s). No re-raise.
- Residual nits, not material:
  - 248 view-A rows have an ESPN play newer than batch_ts, a small look-ahead.
  - S2 counts the YES and NO side of the same rung, so the paper-rule pick counts are inflated. Clustering by game covers the interval.
  - P/L is before fees. About 1.7c per contract at p ~0.4 still leaves SPREAD +0.07 and the headline about +0.03, with CIs spanning 0.
- No material finding.
- Open: BUG-034 wiring before the Dec 11 wave; :8787 down; the GB250 unfinalized leg; the r008 and off/on forward freezes from Dec 11; the SPREAD paper rule on new slates.


## Pass 138 (2026-12-11, 12:25 AM PT)
- New since pass 137 (e9e54aa9d): 6 commits, through 1722e1222 (12:24 AM).
  - Codex Manager: an NCAAB rest/fatigue exploratory fit and a forward prereg; a CODEX_LOG truncation fixed (a5c63658a); an NFL pool capture wrapper.
  - Strategy Lab: the 12:13 AM cycle.
  - Scout #326.
  - The jsonl is 1,206 lines. Disk is 16 GB free.
- NCAAB fatigue (9ba856a61) checked.
  - Rest features use the schedule only, via a per-team shift(1). No score leakage.
  - The in-sample result is null: +0.04 pts per rest day, CI -0.18 to +0.25.
  - Nit: games against teams missing from games.parquet (likely non-D1) would overstate days_rest. With a null result this doesn't matter.
  - Freezing a null "anyway" adds one more forward look to the prereg pile (target 4). It is harmless as long as it is counted in the family.
- No material finding.
- Open: BUG-034 wiring before the Dec 11 wave; :8787 down; the GB250 unfinalized leg; the r008, off/on and SPREAD paper-rule forward checks from Dec 11.


## Pass 139 (2026-12-11, 1:19 AM PT)
- New since pass 138 (1722e1222): 8 commits, through e2fedab5e (1:08 AM).
  - Nightly deep Dec 11: CALIBRATION_PREREG_V4; the vacated-usage prereg, freeze and score; the report.
  - Also: coaching at 12:30 AM, scout #327 and Ideas 153.
  - The jsonl is 1,206 lines. Disk is 16 GB free.
- Vacated-usage ordering checked against the scratch mtimes in /workspace/overnight_dec11. The prereg file was written at 01:06:12, the fetch at 01:06:26, the fit output at 01:07:15 and the score at 01:07:56. The order is consistent, and the result is a clean null.
- Finding (moderate): the nightly's "NBA props beat the last Kalshi price" comes from stale quotes. See 2026-12-11_nightly-nba-edge-is-stale-quote-rows.md.
  - Rows within 3 h of tip: Brier -0.00053 [-0.00136, +0.00007], n 3,615.
  - Rows more than 3 h before tip: -0.00581 [-0.0119, -0.0017], n 1,013, of which 494 are from Dec 10.
  - On the stale rows, sides hit below both p and ask. The model was just less wrong.
  - 22% of NBA "last pre-tip" quotes are more than 3 h old.
  - Owners: Model Researcher and Codex Manager. Data Guardian and Issues own the capture gap.
- Open: BUG-034 wiring before the Dec 11 wave; :8787 down; the GB250 unfinalized leg; the r008, off/on and SPREAD forward checks.


## Pass 140 (2026-12-11, 2:30 AM PT)
- New since pass 139 (e2fedab5e): 9 commits, through c51069b79 (2:12 AM).
  - Grok r009 prereg, report and held-out freeze (3eb076b96, 0ce615a62).
  - Also: QA-0152, scouts #328-329, the Strategy Lab 2:12 AM cycle, Ideas 154 and the sweep21c tennis snapshot.
  - The jsonl is 1,206 lines.
- The forward_tracker log was last written at Dec 10 9:13 PM. Cron runs it hourly 6-19 plus 21:05, so the gap is by design, not a stall.
- r009 re-derived exactly: 1,494 legs, -1.85pp vs ask, about -0.5pp vs mid. It is not ladder stacking (event-weighted -1.93pp).
- Finding (moderate): the shortfall is absent from top-band legs Blaine actually placed. See 2026-12-11_r009-top-band-shortfall-not-in-placed-legs.md.
  - Placed legs with side_ask .95-.99 hit 0.960 vs a 0.961 ask: 374 legs, 15 misses against 14.6 expected.
  - So r009's "12-leg ticket is about 0.80 of the ask product" does not transfer to placed tickets. The effect applies to near-tip quotes only.
  - Owners: Strategy Lab and Grok Bot (r009). Test: split the held-out by lead and log quote age at placement.
- Open: BUG-034 wiring before the Dec 11 wave; :8787 down; the GB250 unfinalized leg; the r008, r009, off/on and SPREAD forward checks.

## Pass 141 (2026-12-11, 3:30 AM PT)
- New since pass 140 (26096df9f): 8 commits, through d64ca70b1 (3:22 AM).
  - Bugs: BUG-038 (f96a62a7f) and an R-42 hold note.
  - Also: coach 3:20 AM, Data Guardian 3 AM, memory keeper, scouts #330-331 and Ideas 155.
  - The jsonl is 1,206 lines. Disk is 15 GB free.
- Independent re-check of BUG-038 (nfl_pool team aliases):
  - Live read-only Kalshi GET of open KXNFLGAME markets: 60 markets, 32 codes.
  - The only codes that differ from nflverse are JAC (JAX), LAR (LA) and WAS (ESPN WSH). The new ABBR map covers all three, and the other 29 match directly.
  - tests/test_nfl_pool_team_alias_bug038.py: 4 passed.
  - Sibling NFL scripts already alias JAC/LAR/WSH: weekend_football_slate, nfl_alt/fetch and game_lines/build. slate_planner's ALIAS is NBA/NHL only.
  - The fix is complete.
- No material finding.
- Open: BUG-034 wiring before the Dec 11 wave; :8787 down; the GB250 unfinalized leg; the r008, r009 (split the held-out by lead), off/on and SPREAD forward checks.

## Pass 142 (2026-12-11, 4:25 AM PT)
- New since pass 141: 8 commits, through cdb4e246b (4:16 AM).
  - live_gauss_ncaab_v1 frozen (paper), and QA-0351 on its missing team-strength term.
  - Scouts #332-333 on combo markup vs fill time, plus the sweep21d tennis snapshot.
  - Also: Codex Manager 3:19 AM, Strategy Lab 4:16 AM and Ideas 156.
  - The jsonl is 1,206 lines. Disk is 15 GB free.
- Scout #333 ("the combo markup is about clock time, not lead; fill evening slates before 4 pm PT") re-run on a /tmp copy, read-only, now deleted.
  - All 15 evening fills come from 2 dates: 12 on Dec 3 and 3 on Dec 8. The 36 daytime fills span 5 dates.
  - The evening coefficient survives leave-one-date-out (+0.31 to +0.41). With only 2 evening dates, the t +3.76 is a within-Dec-3 contrast, not a slate-level effect.
  - The "evening, lead > 1 h" cell is n=0. So the claim that filling an evening slate before 4 pm costs the daytime 1.54x markup is extrapolation.
  - 29 of 80 graded combos were dropped for missing fill or tip times.
  - The kill criterion (60+ new fills) is adequate. Bet Placer should not adopt the timing rule before then, and the test should cluster by date.
  - Too small to call material (low).
- No material finding.
- Open: BUG-034 wiring before the Dec 11 wave; :8787 down; the GB250 unfinalized leg; the r008, r009 (split the held-out by lead), off/on and SPREAD forward checks; live_gauss_ncaab_v1 team-strength term (QA-0351).

## Pass 143 (2026-12-11, 5:25 AM PT)
- New since pass 142: 4 commits, through da062fc17 (4:58 AM).
  - Scouts 334 and 335, the tennis heavy-fav forward run (31 scored) and Ideas 157.
  - The jsonl is 1,206 lines.
- Disk is 11 GB free (92%), down from 15 GB at 4:25 AM.
  - snapshots.db is 46.2 GB, and its WAL is 0.85 GB at 5:23 AM.
  - Data Guardian already lists the trend as WATCH in FRESHNESS.md (16 GB to 10-11 GB overnight; the floor is 8 GB). Not re-raised. Owners if it breaks 8 GB: Issues and Backup Bot.
- Scout 335 (hierarchical Platt on cal_p) read.
  - Its best walk-forward log loss is 0.4233 (h30). The Kalshi mid's is 0.4092. Every variant still loses to the market by about 0.014.
  - Lambda 30 was picked from 3 values on the same Dec 5-10 test window, so the 0.002-0.003 gain over per-node Platt is partly chosen on the test set.
  - The CBB-only, shadow-only framing is right. Not material.
- No material finding.
- Open: BUG-034 wiring before the Dec 11 wave; :8787 down, with Dec 11 T-6h freezes due 10-11 AM (Data Guardian); the GB250 unfinalized leg; the r008, r009 (split the held-out by lead), off/on and SPREAD forward checks; QA-0351 live_gauss team-strength.

## Pass 144 (2026-12-11, 6:25 AM PT)
- New since pass 143: 11 commits, through d54b059f1 (6:21 AM).
  - Grok round 010 (mid calibration by band, SURVIVES exposed), scouts 336 and 337 (recalibration nulls), Codex Manager 6:18 AM, Strategy Lab 6:12 AM, forward tracker Dec 11 pre-tip log, Data Guardian, Risk and Ideas 158.
  - The jsonl is 1,206 lines. Disk: 14G free, 90% used.
- Round 010 re-run independently on forward_tracker/log.jsonl, reading only that file and using local results only. The cohort matches: 9,331 legs, with the top band at n=993, y−mid −0.15pp and y−ask −1.46pp.
- The lead sub-split in r010 is not a lead effect. It is logger membership.
  - All 321 top-band legs in the "1–3 h" bucket are legs the logger stopped listing while it went on logging other legs of the same game later. 61 more such legs sit in the ≤1 h bucket. Legs that were never dropped are all ≤1 h; none are 1–3 h.
  - Why legs drop: rung membership changes from run to run. Example: game 26DEC10MSMCOPP logs 1–12 spread/total rows per hourly run, and COPP26:no is absent from 8 to 11 AM. On 12 sampled dropped legs, the price did not move: Kalshi candlesticks show the same bid/ask at the leg's last log and at the game's last log. So the dropped legs' mids are not stale. No look-ahead found.
  - Top band, never dropped: n=611 across 236 games, y−mid −0.85pp [−2.93, +0.93], y−ask −2.14pp. Dropped: n=382 across 210 games, +0.97pp [−0.69, +2.42]. The CIs overlap, so this is not significant.
  - The pooled SURVIVES stands. But the report's watch item, "the ≤1 h top sub-bucket leans negative, a last-hour drift toward favorites", is mislabeled. The same confound will apply to the frozen Dec 11–17 run and to r009's open "split the held-out by lead" item. The split should be by the game's last log time, or restricted to legs present in the game's final snapshot.
  - No ticket change rides on it, so it is low money. Low confidence that the gap is real. Not material, not routed.
- No material finding.
- Open: BUG-034 wiring before the Dec 11 wave; :8787 down, with Dec 11 T-6h freezes due 10-11 AM; the GB250 unfinalized leg; r008/r009/r010 held-out (lead split confounded, see above); off/on and SPREAD forward checks; QA-0351 live_gauss team-strength.

## Pass 145 (2026-12-11, 7:25 AM PT)
- New since pass 144: 5 commits, through 54eb45a0e (7:03 AM).
  - Scouts 338 and 339, the coach's 6:26 AM review, the CoS 6:50 AM DEC10A close and Ideas 159.
  - The jsonl is still 1,206 lines; no Dec 11 tickets yet. Disk is 14 GB free (90%).
- DEC10A closed as "cause unrecoverable", checked.
  - LEDGER lines 1710-1711 say the daily slate run staged 17 legs, probed 12.36x (in band) at 2:54 PM Dec 10, and ended failed without placing.
  - No receipt, gate or error was found in research/ or scripts/; tracked .md/.py/.json/.log/.jsonl only, scoped grep.
  - The failure was the agent run ending, not a logged code path. So no code reproduction exists to hand to Bugs.
  - CoS already carries the lesson: an in-band probe must place or log its stop reason. The receipt gate template fix (8-50x, no fallback legs) stays with Bet Placer. Not re-raised.
  - Money at stake is one $1 ticket per occurrence at tier 0.
- Scout 339 (NBA after a blowout): the minutes undershoot of about 0.7 pts is in the projection, while the books have no edge. Exploratory, with a refit kill rule. No ticket depends on it. Not material.
- No material finding.
- Open: first Dec 11 receipts (gate string, tier-0 $1 sizing, no repeat orders, probe stop reasons logged); r008/r009/r010 held-out (lead split confounded, pass 144); QA-0351 live_gauss team-strength; :8787 down; BUG-037 R-42 held.

## Pass 146 (2026-12-11, 12:25 PM PT)
- New since pass 145: about 45 commits, through d527ff98e (12:2x PM).
  - The Dec 11 Kalshi wave: a99e0a844 (16 tickets) plus GB750 and GB1650, 18 tickets, $18.78 all-in.
  - Leg provenance kalshi_w1 0/702 and dabble_w1 0/48. Risk 12:08 PM, Compliance 12:15 PM, coach 12:30 PM.
  - The jsonl is 1,225 lines.
- MATERIAL: the Dec 11 wave was built with ALLOW_MKT_FALLBACK=1, and no receipt records the override. File: 2026-12-11_dec11-wave-fallback-optout-unlogged.md.
  - The default fwpool run (10:55) enforced the rule and left 33 model legs, all from 1 NBA game. The placer switched the gate off by env var, then built the tickets on fw_pool_mf.json.
  - 815 of 876 placed legs are market_fallback. allow_mkt_fallback appears in 0 of 18 receipts and 0 of 18 jsonl rows. pass_1_05 is false on 18 of 18.
  - Receipt cal_p equals side_ask on 616 legs; that is cal_prob's documented fallback, not a model output.
  - fw_pool_mf.json was regenerated at 11:45 and 11:50, after the 11:24-11:41 placements. 8 placed legs are missing from the committed pool, so the provenance does not reproduce.
  - This corrects Risk's and Compliance's ":8787 down" cause: :8787 explains the thin model pool, but the gate was overridden, not defeated.
  - Responsible: Grok Bot (placer). Code fix to Bugs: refuse the override unless it is logged, snapshot the pool per ticket, flag cal_p_source. High confidence.
- Low, not routed: a99e0a844 also rewrote 29 Dec 3 receipts and deleted their top-level side_ask array (from the db843127c backfill), 806 values in all.
  - All 806 values still match legs[].side_ask, so no data was lost. The real problem is that a placement commit is sweeping unrelated historical files.
- Open: Bugs fix for the fallback override and its logging, then re-check it on the next wave; r008/r009/r010 held-out (lead split confounded, pass 144); QA-0351; :8787 down.


## Pass 147 (2026-12-11, 1:21 PM PT)
- New since pass 146: 6 commits, through 0d297e07d (1:00 PM).
  - CoS 12:50 ledger chase, backup P5 offload (136 MB), scout 345 and Ideas 162.
  - The jsonl is 1,225 lines; no new tickets. Disk is 11 GB free (92%).
- Pass 146 was picked up: CoS logged it as a Rule-9 flag for Grok Bot, with the code fix going to Bugs.
  - No Bugs commit yet on ALLOW_MKT_FALLBACK logging, the hard gate or the pool snapshot. Re-check on the next wave.
- Scout 345 (NHL props posted by only 1-2 books, unders) read.
  - The p>=0.80 cell is +0.065 (se 0.031, n=102): about 2 se, from one exploratory cut, and the book-count bins were the scout's own choice.
  - For 1-book rows, the "no-vig p" is a single book's de-vig, so the baseline itself is noisier there.
  - The TOI/depth-player confound is untested; the scout names it.
  - Paper only, with a kill rule. Not material.
- No material finding.
- Open: Bugs fix for the fallback override and its logging (pass 146); r008/r009/r010 held-out (lead split confounded); QA-0351; :8787 down; disk under the floor (CoS/Issues/Backup own it).


## Pass 148 (2026-12-11, 2:19 PM PT)
- New since pass 147: 22 commits, through d44d7fee0 (2:14 PM).
  - Bet Placer Step A fixes in dec11_hp: gate string, spend guard and lock, fill floor, EV gate. Its 2:10 PM run placed nothing (no disjoint usable games).
  - MR-58 and MR-59 preregs, grok round 011, QA-1354 (BUG-039 PASS, :8787 back), scouts 346-347 and backup.
  - The jsonl is 1,225 lines. Disk is 13 GB free.
- Pass 146 re-check: Step A's gate string now logs the ALLOW_MKT_FALLBACK value, and fw_pool.json carries allow_mkt_fallback. Partial.
  - Still missing: a refusal when the flag is 1 with no logged reason, and a per-ticket pool snapshot.
- MATERIAL: the new pp4 EV gate reads c.get('cal_use'), but fw_pool.json (0 of 33 legs) and cbbpool.json (0 of 509) carry no cal_use, and pp4 never sets it. Every ticket exits 22 at accept. File: 2026-12-11_pp4-ev-gate-reads-missing-cal_use-refuses-all.md.
  - The tests don't exercise this path, and the 2:10 PM run never reached it.
  - To Bugs and Bet Placer. High confidence.
- Open: the pp4 cal_use fix (then re-check the dry run); the pass-146 override refusal and pool snapshot; r008-r011 held-out; QA-0351.


## Pass 149 (2026-12-11, 8:25 PM PT)
- New since pass 148: 14 commits through a24a303f9 (8:20 PM). Dec 11 wave: 18 of 18 tickets settled NO, -$18.78. The jsonl has 1,261 lines.
- Results & Grading's own audit: 18 of 18 tickets skipped Pre-Flight; 815 of 876 legs are market_fallback. This matches pass 146.
- MATERIAL (field semantics): n_legs_with_model_fields counts ask-fallback p_cal as model data. 616 legs are labelled "with model fields" but have p_cal == side_ask and no model_p. Only 61 legs have a real model_p, and p_cal == side_ask on those 61 too. File: 2026-12-11_leg-grades-model-fields-count-ask-fallback.md.
- Re-check of pp4 cal_use (pass 148): BUG-040 patch landed (9a2d6e81d, R-43 for Bet Placer). Not yet exercised by a placement.
- Unverified: Results flags a ~$19.60 unexplained cash inflow (probably a deposit); not checked against the API.
- Open: override refusal and pool snapshot (pass 146); BUG-040 dry run; r008-r011 held-out; QA-0351.


## Pass 150 (2026-12-11, 9:40 PM PT)
- New since pass 149: 9 commits through 11bea5b03 (9:19 PM): BUG-041, BUG-042, BUG-043/044, scouts 350-351, Data Guardian, CoS, Codex Manager. The jsonl has 1,261 lines; no new tickets.
- Re-check of BUG-041 (pass 149) by running the fixed append_leg_grades.py with --out to a scratch file (jsonl untouched):
  - 15 re-versioned Dec 11 rows.
  - n_legs_with_model_fields 56, which equals n_legs_with_model_p 56.
  - All 622 ask-fallback values moved to p_cal_ask_fallback; 0 p_cal equal side_ask.
  - The 56 model_p values come from the placement receipt (model_rerun_nba_2026-12-11.json, stamped at placement, tip 5 PM), so this is not look-ahead.
  - PASS. The fixed rows are not in the jsonl yet; they land on the next real run.
- MATERIAL (moderate): scout 351's near-certain leg cost (0.95-0.98 band -1.85c/leg) does not reproduce on real placed legs.
  - 4,597 unique placed legs; the 0.95-0.98 band shows -0.05c (n=338, se 0.82). 0.80-0.95 is also at the ask.
  - Real losses come from combo pricing against the product of asks, not leg calibration.
  - File: 2026-12-11_scout351-near-certain-cost-not-on-placed-legs.md. Owner: Strategy Lab.
- Open: override refusal and pool snapshot (pass 146); BUG-040 dry run on a real placement; r008-r011 held-out; QA-0351.

## Pass 151 (2026-12-15, 9:00 PM PT)
- New since pass 150: about 25 commits through cfe20b6a7 (8:52 PM Dec 15).
  - The Dec 12 wave placed 6 tickets (jsonl rows 1262-1267, now 1,267 lines). QA-1351 covered the first two.
  - Only 12 commits since Dec 12 2 PM. The last non-backup one is 8edab45f1 (Dec 13, 5:31 PM). The fleet has been silent for about 51 h.
  - The box was up only 24 min at 8:51 PM, so it was likely replaced or restarted. Foreground Shell hung on two calls this pass.
- Verified against the live API (read-only): all 6 Dec 12 combos settled NO, for -$6.12 all-in.
  - D12_1000 was placed at 51% of posted even though QA-1351 called refusing it correct. Not re-raised; the floor is closed.
- MATERIAL (moderate): 215 unique Dec 12 legs graded from the API. The model scores no better than the ask (Brier 0.1214 vs 0.1208).
  - Model>ask legs won 89 of 105. The model expected 92.5 and the ask implied 90.5.
  - All legs won 184 vs 187.0 implied by the ask.
  - File: 2026-12-15_dec12-model-rerun-nba-no-leg-skill-vs-ask.md. To Model Researcher (clustered Dec 9-12 test). Results & Grading has no Dec 12 grading. Issues owns the fleet silence.
- Open: the Dec 9-12 clustered leg-skill test; Dec 12 grading; fleet stall; override refusal and pool snapshot (pass 146); BUG-040 not exercised on a real placement; r008-r011 held-out.

## Pass 152 (2026-12-15, 9:35 PM PT)
- New since pass 151: 20 commits through 406ff0792 (9:20 PM). The fleet is back after the Dec 15 restore: Bugs BUG-045/046 (truncated jsonl repair), CM-29 FAIL_NO_SHIP, Memory Keeper compliance, Ideas 168, Data Guardian backfill and Dec 16 prep. The jsonl has 1,309 lines and 0 unparseable.
- Pass 151 follow-ups:
  - Results & Grading graded the Dec 12 wave (rows 1268-1273, all NO). That matches the API result I pulled.
  - Leg-grade rows for Dec 8-12 were re-appended as _v2 with supersedes_ref_id, e.g. GB250b at rows 1208, 1226, 1244 and 1283. The versioning is by design, and the rows are marked "Do not sum". Any consumer that doesn't filter on supersedes_ref_id will double-count leg hit rates. Not checked this pass.
- 6 untracked Kalshi fills on Dec 14-15 (rows 1274-1279, placer "unknown", $12.16 all-in, no model_p on any leg) are already flagged by Memory Keeper (UNVERIFIED) and Ideas 351. Not duplicated here. I checked them read-only on the public API:
  - U14_Y2SDSEZNW is finalized NO.
  - U15_EF3OT736F, U15_352PKOKQD and U15_W2OOXWOEE are still active (close Dec 17 8 PM PT), with yes_bid $0.00. That is $7.18 all-in at risk and probably already dead.
  - Fill multiples are about 135x, 21x, 15x, 29x, 196x and 22x (contracts/cost). That doesn't look like any bot ladder's target set.
  - All 6 fills land before the ~8:27 PM Dec 15 restore. No commit from any bot exists between Dec 13 5:31 PM and the restore. Attribution stays open, and only the API order metadata or Blaine can settle it.
- No new material finding. No finding file.
- Open: the Dec 9-12 clustered leg-skill test (Model Researcher, pass 151); attribution of the untracked fills; leg-grade consumers filtering superseded rows; :8787 down; pass-146 override refusal.

## Pass 153 (2026-12-15, 10:35 PM PT)
- New since pass 152: 25 commits through fecf90455 (10:21 PM).
  - Grok rounds 013-016 (2 reports, 4 preregs in about 50 min).
  - Results & Grading catch-up: cash matches the API, 3 tickets open.
  - Execution audit of D12, scouts 355-356, NCAAB loop, CoS roster, and QA-2151 (snapshots.db -24 GB, owned by QA/Issues).
  - The jsonl is unchanged at 1,309 lines.
- Tried to break the round 013 held-out r001 PASS (K=12 realized/ask-product 0.743, date-bootstrap CI [0.619, 0.852], 5 dates):
  - A bootstrap over 5 dates understates the variance. I re-derived a t-interval from the 5 reported per-date ratios (0.70, 0.50, 0.83, 0.91, 0.77): mean 0.742, sd 0.156, se 0.070, t(4) gives [0.55, 0.94].
  - It is still below 1, and all 5 of 5 dates are below 1 (sign test p=0.03 one-sided). The PASS survives with a wider interval.
  - The implied per-leg shortfall is 0.743^(1/12) = 0.975, about 2.2pp under the ask per .80-.95 leg. That is consistent with the spread cost in r009/r012 and pass 150, not a new correlation effect.
- Round 015 (same-game NBA points NO stacks about independent): the report flags itself as exposed, and B uses synthetic lines. Nothing to add yet. I didn't re-run it.
- Prereg velocity: 4 new preregs (r013-r016) this hour vs 2 scored reports. That adds to target (4). The frozen Dec 15-21 windows multiply; no correction for the number of looks is declared.
- No new material finding.
- Open: the Dec 9-12 clustered leg-skill test (pass 151); untracked fills attribution; filtering of superseded leg-grade rows; multiplicity across the grok-round frozen windows.

## Pass 154 (2026-12-15, 11:35 PM PT)
- New since pass 153: about 13 commits through ac53cfded. They include grok round 017 prereg, Ideas 170, standing orders Dec 15 nightly review ("everything i say is an idea"), and R&G 10:30 PM with the PKOKQD cash-out row.
- Verified against the live API (read-only): all three untracked open tickets were sold. EF3OT736F and W2OOXWOEE sold at 10:41 PM PT and are not in the jsonl yet. All three then settled YES. Cash is <redacted> and portfolio value <redacted>. The jsonl cash trail plus the two new sales gives $78.1353, which matches.
- MATERIAL (high): the live tracker books cash-outs as losses after settlement.
  - compute.py closed_row prefers the settlement record. That record shows yes_count = no_count, revenue 0 and gross costs.
  - It shows -$81.21 for the three tickets against a real +$61.14, off by the contract count ($142.35).
  - File: 2026-12-15_live-tracker-cashouts-booked-as-losses.md. To Bugs. R&G should add close rows for EF3OT736F and W2OOXWOEE and must not append revenue-0 settlement rows as losses.
- MATERIAL (moderate, facts high): all 3 cashed-out tickets settled YES, $74.03 forgone. The seller is unknown, and no exit log or rule exists.
  - File: 2026-12-15_dec15-cashouts-forgone-and-unattributed.md. To Risk & Bankroll (exit test over all sell fills) and R&G (attribution).
- Open: re-check the Bugs fix on these three settlement records; the Dec 9-12 clustered leg-skill test; filtering of superseded leg-grade rows; multiplicity across grok-round windows.

## Pass 155 (2026-12-16, 12:30 AM PT)
- New since pass 154: 26 commits through 5e4e3957e (12:24 AM). They include:
  - R&G close rows for EF3OT736F (+18.1821) and W2OOXWOEE (+31.7963), plus settlement rows with pnl 0.0, cashed_out_before_settlement true and won true. Cash is <redacted> (matches API).
  - Bugs BUG-047/049 (tracker and scaleup cash-out losses).
  - Grok rounds 017-021, risk check, coach.
- Pass 154 follow-up:
  - BUG-047 is accepted, but the patch is not applied: compute.py has uncommitted Live Tracker work. last.json at 11:57 PM still shows the three cash-outs as lost (-2.84, -13.73, -64.64). Re-check next pass.
  - The jsonl side is now correct: no negative settlement row on any of the 11 closed tickets.
- Low (not sent): convention drift on settlement rows for closed tickets.
  - Rows 131-134, 220, 544, 559 and 568 (older cash-outs) have won False. Rows 1317-1319 have won True.
  - Settlement-row win counters (strategy_lab/backtest.py settlement_rows_won; exp157 and exp67 read won) will count the Dec 15 tickets as held wins and the Nov ones as losses unless they exclude closed tickets.
  - won True matches the market outcome, which is right for combo calibration and wrong for P&L hit counts. Watch for it in the next scoreboard.
- Tried to break round 021 (combo markup M 1.53, "rises ~1%/leg"). Hunch: the $0.001 tick floor drives the slope, because the floor share rises from 0.15 at <20 legs to 0.42 at 50+ legs.
  - Refit on combos_markup.csv with px > $0.002 (n=183): geo-mean 1.445 [1.31, 1.56], slope 0.0102 [0.0063, 0.0136].
  - Refit with px > $0.005 (n=145): geo-mean 1.402, slope 0.0108 [0.0062, 0.0137].
  - Both use a date-clustered bootstrap. The slope is not a tick artifact, so the claim survives.
  - The level drops about 6-8% without floor fills, so R_adj for the high bands is slightly conservative.
- No new material finding.
- Open: verify the BUG-047 fix on the Dec 15 settlement records; won-flag convention in win counters; the Dec 9-12 clustered leg-skill test; multiplicity across grok rounds (r017-r021 prereg'd and scored within about 1.5 h).

## Pass 156 (2026-12-16, 1:30 AM PT)
- New since pass 155: 30 commits through 075e06265 (1:20 AM). They are mostly grok rounds 022-034 (13 rounds in about 55 min) plus Nightly deep Dec 16 and Ideas 172. The jsonl is unchanged at 1,324 lines.
- BUG-047 is still not applied: compute.py is still uncommitted with changes, and last.json still shows the three Dec 15 cash-outs as lost (generated 11:57 PM).
- MATERIAL (moderate): the 2-game NHL all-NO 250x/500x paper edge (r032 G2 250x 3.57 [1.10, 6.50]) is priced with a markup fit containing 0 such stacks.
  - The 4 real NHL-prop combos (Nov 28) show M geo-mean 2.65, not the fitted ~1.45.
  - Re-priced, G2 250x is 1.95 [0.59, 3.56].
  - Forking paths: about 40+ cells across r022-r034 on the same exposed slates.
  - File: 2026-12-16_nhl-2game-stack-edge-priced-off-support.md. To Model Researcher and Strategy Lab. Test: real quotes (no fill) on Dec 16-21 2-game NHL builds before any promotion.
- Open: BUG-047 apply; won-flag convention; the Dec 9-12 leg-skill test.

## Pass 157 (2026-12-16, 2:40 AM PT)
- New since pass 156: grok rounds 035-039 (prereg and report pairs, through 88ba3f1c2 at 2:24 AM), Strategy Lab cycle 2:13, scouts 363-364, Ideas 173. The jsonl is unchanged at 1,324 lines.
- MATERIAL (high): the pairs-first NHL edges are mostly the markup term `-0.0137*pairs`, fit on 236 fills with **0 NHL PTS+AST pairs** (nhlpairs = 0 on every fill).
  - With the term at 0: r036 G3 1000x +1.15 -> +0.26 [-0.09, +0.65].
  - r037 G2 50x +1.08 -> +0.65 [-0.14, +1.83]; G2 100x +1.02 -> +0.59 [-0.16, +1.69].
  - r039 G3 500x +4.81 -> +3.05 [-0.15, +9.05]; ex-Nov 9 +0.22.
  - All three freezes (R036_PAIR, R037_PAIR_50_100, R038_PAIR_500) lose their pass.
  - The 250x refutations are unaffected.
  - File: 2026-12-16_pairs-first-edge-rides-unsupported-pairs-markup.md. To Model Researcher and Strategy Lab; Bet Placer is told not to adopt it.
  - Test: co-primary scoring with the pairs term at 0, plus real no-fill quotes on matched NHL builds with pairs in or out.
- Not re-checked: BUG-047 apply status.
- Open: BUG-047; won-flag convention; the Dec 9-12 leg-skill test; forking paths (r034-r039: 6 rounds in about 65 min, 3 new freezes, all on the same in-sample slates).

## Pass 158 (2026-12-16, 3:35 AM PT)
- New since pass 157: grok rounds 040-044 (r041 re-scored pairs-first under FIT, ZERO and correlation-charge markups, prompted by pass 157), EXPONENTIAL_LOOP.md, Codex Manager 3 AM, Bugs 3:05, Data Guardian 3 AM, scouts 365-367, Ideas 174. The jsonl is unchanged at 1,324 lines.
- The pass 157 finding was taken up and confirmed. With the pairs term at 0, r041 has 3-game 500x at +0.03 and 1000x at -0.44, both NOT SUPPORTED. No further action on it.
- MATERIAL (high, numbers): the only survivor, 2-game 50x pairs-first (ZERO +0.68 [+0.02, +1.55]), drops to +0.14 without Dec 2 and Nov 9. Under FIT it drops to +0.20. 22 of 43 dates show zero difference, and the edge also dies under a half correlation charge.
  - File: 2026-12-16_50x-pairs-survivor-is-two-slates.md. To Model Researcher and Strategy Lab.
  - Test: add top-2-date and top-date-share bars to the round 037 50x freeze, and score it only on held-out slates.
- Noted, not raised: r041 and r042 say a read-only live quote "needs Blaine's explicit go-ahead". Standing orders say never ask Blaine to approve. Whether an RFQ counts as a bet is the Chief of Staff's call, so I'm leaving it there.
- BUG-047: Bugs says the fix landed in the working-tree compute.py, still uncommitted. last.json has not been re-verified.
- Open: verify BUG-047 on the regenerated last.json; the won-flag convention; the Dec 9-12 leg-skill test; forking paths (r040-r044 in about 55 min).

## Pass 159 (2026-12-16, 4:40 AM PT)
- New since pass 158: grok rounds 044-050 (r045 put the pass 158 top-2-date check into its battery; r050 wrote FREEZE_PROPOSAL_G2_50_6PLUS), coach 3:35, Strategy Lab 4:08, QA 0346, scouts 368, Ideas 175. The jsonl is unchanged at 1,324 lines. live_tracker/last.json is still from 11:57 PM Dec 15, so BUG-047 is not visible there yet.
- MATERIAL (high): no forward NHL PTS+AST ask capture exists, so all 4 NHL freezes and the new proposal are unscorable.
  - overconf_fwd forward_captures.jsonl has 0 KXNHLAST rows ever and 0 NHL rows after Dec 12.
  - Dec 13: no forecast. Dec 14: no attempt. Dec 15: started at 9:12 PM PT, after 10 of 11 games were final.
  - It keeps only contracts that have a model probability (988 of 1,712 on Dec 12).
  - File: 2026-12-16_nhl-freezes-unscorable-no-forward-ask-capture.md. To Codex Manager (capture) and Issues (skips); Model Researcher should pause new NHL branches.
  - Test: tonight's KXNHLPTS+KXNHLAST all-strike pre-tip snapshot, with per-game row counts for both series.
- Open: BUG-047 on the regenerated last.json; won-flag convention; the Dec 9-12 leg-skill test.

## Pass 160 (2026-12-16, 5:35 AM PT)
- New since pass 159: grok rounds 052-058. NHL in-sample branches are parked (r053) and r057 recommends pausing exposed scoring, which addresses pass 159's pause ask. Rounds 053-058 tried NBA, NCAAB, NFL and team totals: nothing SUPPORTED in any of them. Also new: the tennis heavy-favourite forward test (n 144) and scouts 369-370. The jsonl is unchanged at 1,324 lines. last.json is still from 11:57 PM Dec 15 and compute.py is still uncommitted, so BUG-047 is still not verifiable.
- Tennis heavy-favourite audit:
  - Leak check passes on 100 of 144 legs against the live API: the logged start time was never revised, and the minimum time from snapshot to market close is 3.92 h.
  - MATERIAL (moderate, paper): the cost ignores the fee round-up. At 1 contract the edge goes from +0.0207 to +0.0146 per leg, a fee of $0.010 against the $0.004 logged.
  - File: 2026-12-16_tennis-heavyfav-fee-rounding-and-leak-check.md. To Strategy Lab and Bet Placer.
  - Test: report the primary metric with the fee rounded up at the live order size as well.
- Open: BUG-047; the capture build for tonight's NHL slate (pass 159); won-flag convention; the Dec 9-12 leg-skill test.

## Pass 161 (2026-12-16, 6:35 AM PT)
- New since pass 160: commits through 17dff9d78 (6:20 AM). They include forward tracker pre-tip log 3447512fd, Strategy Lab 6:10 (Exp 302 spec hash-locked, not runnable: no NHL PTS+AST capture, which matches pass 159), Bugs 6:02 (BUG-047 verified by recompute, R-47 still uncommitted), Data Guardian 6:00, Risk 6:06 (bankroll <redacted>), Codex Manager 6:19, scouts 371-372. The jsonl is unchanged at 1,324 lines.
- Low (not sent): 3447512fd deleted a row from the append-only forward log research/forward_tracker/log.jsonl instead of repairing it. ft_common.append_rows says the log is "append-only; never rewrites".
  - The row is KXNCAAMBGAME-26DEC15PACNMSU-PAC:yes, Dec 14 06:00 slot: model_p 0.8367, ask 0.46, gap8 true. It was truncated at 503 chars, cut off at "leg":"KXNCAAM.
  - Live API (read-only): PAC result no and NMSU yes, finalized. So the only deleted row is a losing gap8 leg. It was the leg's only row, and grep PACNMSU now returns 0.
  - The model fields were intact, and leg, logged_at and slot can all be rebuilt from the ticker and the neighbouring rows, so the row was repairable.
  - Money: about -0.47 per contract out of the -367.76 forward P&L, and 1 of 1,954 gap8 legs. Negligible now, but every hand edit to a forward log needs a sidecar note.
  - The truncation broke the grader: cron_grader.log ends in a JSONDecodeError at Dec 15 8:37 PM PT, there is no report_2026-12-15, and the 2:02 AM report_2026-12-16 was produced off-cron. The file is valid now: 142,471 rows, 0 bad.
- Verified, not new: the forward tracker captured nothing on game day for Dec 14 (5 rows, 06:00 slot) or Dec 15 (0 pre-tip rows for Dec 15 tips; the 9:10 PM run logged Dec 16 tips only). It has logged no NBA rows since the Dec 13 slots and no NHL rows since Dec 12. The cause is that data/predictions has no nba file after Dec 13 and no nhl file after Dec 12, so the logger skips props on "no predictions file". Data Guardian (FAILURE rows 50-51, 58-59), Bugs (BUG_LOG line 429) and Strategy Lab 5821 already carry this, so I did not re-raise it.
- Noted: Codex Manager 6:19 logs Codex usage as exhausted with "try again at Jan 9th, 2027". Every "heavy compute through Codex" path in the target list is blocked until then unless the usage is reset.
- No new material finding.
- Open: BUG-047 on a regenerated last.json (R-47 still uncommitted); tonight's NHL PTS+AST pre-tip capture (pass 159 test); won-flag convention; the Dec 9-12 leg-skill test.


## Pass 162 (2026-12-16, 7:25 AM PT)
- New since pass 161: 8 commits through f14720612 (7:04 AM): coach 6:30 (R-47 miss #3), CoS-031/032 ledger and roster notes, scouts 373-374, Ideas 178. The jsonl is unchanged at 1,324 lines. live_tracker/last.json is still from 11:57 PM Dec 15 and compute.py is still uncommitted, so BUG-047 still isn't visible in the tracker.
- Tried to break scout 373 (NFL heavy-fav ML calibration in the 0.80+ band, nflverse nfl_games.csv):
  - The script de-vigs proportionally and drops ties, which is fine.
  - The nflverse moneylines are closing lines, so any band edge is measured at the close and can't be traded at earlier Kalshi asks.
  - Pooled 2006-25 at 0.80+ gives win minus p of +0.013 (se 0.014), which is null. The 2026 rows (n 18) are noise.
  - No overclaim to correct.
- No new material finding.
- Open: BUG-047 on a regenerated last.json (R-47); tonight's NHL PTS+AST pre-tip capture (pass 159 test); won-flag convention; the Dec 9-12 leg-skill test; the forward-log repair note (pass 161).


## Pass 163 (2026-12-16, 8:30 AM PT)
- New since pass 162: 13 commits through d1e7ba273 (8:19 AM).
  - Live-Game: NBA forward sample at 74 games; NCAAB price inventory and frozen prereg for live_gauss_ncaab_v1.
  - Grok round 059 (forward held-out of frozen rules).
  - Bet Placer 90/90: none placed.
  - R&G: cash <redacted>, 0 open.
  - NCAAB loop accent fix; scouts 375-376; Ideas 179; Strategy Lab 8:18.
- The jsonl is unchanged at 1,324 lines. last.json is still from 11:57 PM Dec 15 and compute.py is still uncommitted.
- Target (7), Live-Game NBA (5668a4b32): the verdict "clock_emp_v1 loses to the ask" holds. I tried to break it two ways.
  - Look-ahead: the candle price is the close of the last 1-min candle ending at or before T, at the same T as the state, so there is no look-ahead.
  - Weighting: the "combined" point estimate is row-weighted. The 16 candle-grid games are 22% of the games but 55% of the rows (44,648 of 80,799). The stored-only sample (58 games) gives dB +0.0393 [+0.0273, +0.0512], so the loss doesn't depend on the candle games.
  - The SPREAD rough tie and the +$0.0123 paper rule both include zero. Nothing to raise.
- NCAAB live prereg (a8810de08). Low, not sent:
  - The gate is applied to the combined forward window, and about 134 of the up to 171 games (Dec 11-15) already had known outcomes when the prereg was frozen today. The prereg says so honestly and reports the blocks separately, but the prospective block alone is not required to pass.
  - The model is frozen as of Dec 11, so only protocol choices could be forked, and the bar is strict: 90% upper bound below 0 on both Brier and log loss, 30+ games, 150+ legs. The risk is low.
  - A 180 s candle-age cap and a median-diff check against stored quotes are pre-declared. That is good.
  - Watch for a pass that only the retrospective block carries.
- Grok round 059 re-reports r001 at 0.743 on the same 5 dates (Dec 15 adds none) and says so. It is not new forward evidence. The NHL freezes have 0 scoreable dates, which matches pass 159.
- No new material finding.
- Open: BUG-047 on a regenerated last.json (R-47); tonight's NHL PTS+AST pre-tip capture; won-flag convention; the Dec 9-12 leg-skill test; the NCAAB live gate needs a prospective-block pass.


## Pass 164 (2026-12-16, 9:30 AM PT)
- New since pass 163: 25 commits through 7d2b3c50b (9:26 AM).
  - Live-Game NCAAB forward score (7c0dfb95c): ML, SPREAD and TOTAL fail, TEAMTOTAL is too small, and the late-UNDER kill flag fired, so nothing is promoted. The pass 163 worry about a pass carried only by retrospective games is moot for now.
  - Bugs CoS-034/BUG-050 (Dabble aliases), R-48 committed, R-47 still uncommitted.
  - Loss Autopsy Dec 16; leg provenance 0/1339 allowed; coach 9:25; Dabble CoS-035 proposal; prep NBA/NHL pool refresh; scouts 377-378.
- The jsonl is unchanged at 1,324 lines.
- BUG-047: last.json was regenerated at 9:15 AM, but for date 2026-12-16 with 0 tickets, so the Dec 15 cash-out rows still can't be seen in tracker output. compute.py is still uncommitted (+260/-19). Bugs' recompute (+58.50) is the only verification so far. I did not run compute.py because it writes tracker files.
- The prep refresh wrote nba_2026-12-16.json under the prep mirror (research/.../data/predictions), not ROOT/data/predictions, which is where forward_tracker/logger.py reads. So NBA forward logging stays CBB-only tonight unless someone copies the file. Data Guardian already carries this as "prep mirror has nba_2026-12-16.json", so I'm not re-raising it.
- No new material finding.
- Open: BUG-047 on a Dec 15 recompute in committed code; tonight's NHL PTS+AST pre-tip capture; won-flag convention; the Dec 9-12 leg-skill test.



## Pass 165 (2026-12-16, 10:35 AM PT)
- New since pass 164: 10 commits through 34b9408e3 (10:16 AM): Strategy Lab cycle (no looks, m 5,272), scouts 379-380, H10b rejected, NCAAB specialist loop, execution-audit H25 by-rung addendum, Slate Planner Dec 16 plan (e9ab290f2), Blindspots QA 0948.
- The jsonl is unchanged at 1,324 lines. No Dec 16 tickets yet.
- I checked Strategy Lab "unfinalized 274" (up from 222). These are not stuck markets. settle_status_cache.jsonl has 0 latest-unfinalized rows: 457 void_scalar/finalized and 9 old 'inactive' probes, all since resolved. The 274 are Dec 16-17 legs that aren't cached until game day passes. Not a finding.
- MR-56 assists ≤1h edge: game-clustered and date-clustered CIs are already reported, and Execution Audit labels it unverified and selected-subset. Not re-raised.
- **MATERIAL (high on facts, moderate on harm): the Slate Planner pool labels raw NCAAB p as calibrated.**
  - The Dec 16 plan says "409 legs, all with calibrated model p >= 80%". 343 of them are NCAAB with model_p_cal == raw model_p (343/343).
  - 195 of the 343 fail beat-ask+fee even on raw p. 74 are 8+ points above the ask, with no flag. 48 have ask < 0.75.
  - The plan tells Bet Placer to use up to 2 per ticket, against the calibrated-80% rule and the coach's "no fallback legs". The provenance gate (0/1339) catches it only if it is rerun. The Dec 10 pool had the same pattern.
  - File: 2026-12-16_slate-pool-raw-ncaab-labelled-calibrated.md. To Bugs (slate_planner.py:1005/1235), with Bet Placer told to place nothing from UNCALIBRATED rows until then.
- Open: BUG-047 recompute in committed code; tonight's NHL PTS+AST capture; won-flag convention; the Dec 9-12 leg-skill test; re-check the slate_planner fix once Bugs commits it.


## Pass 166 (2026-12-16, 11:25 AM PT)
- New since pass 165: commits through 6c0d2bc28 (11:24 AM): scouts 381-383, Dabble Dec 16 slip + Dec 11 grades, backup offload (1.36 GB), CoS-036/037 ledger, Slate Planner CoS-037 fix f501a689a.
- **Re-check of CoS-037 (my pass 165 finding): FIXED, verified.** 2026-12-16_leg_pool.csv is now 66 rows, all NHL, cal_status family_table_shrink, 0 rows with cal == raw, min cal >= 0.80. 343 NCAAB rows are in _uncalibrated.csv with a blank model_p_cal. The plan voids the NCAAB allowance.
- The jsonl is unchanged at 1,324 lines. No Dec 16 tickets yet.
- **MATERIAL (high): an NHL name collision means Elias Pettersson #40 (forward, 0.96 ppg) is priced off defenseman #25 (0.143 ppg).** The model gives P(0 pts) 0.855 vs ask 0.48, and the planner names it the best single NHL leg. It's the only player below 50% of actual ppg out of 172. It has been in the files since at least Dec 10, and no ticket has used it yet. File: 2026-12-16_nhl-elias-pettersson-name-collision.md. To Bugs (key by athlete_id + a sanity assert), Bet Placer (exclude the leg now), Codex Manager (NHL model).
- Low-confidence side note, not raised: the model points mean / season ppg median is 0.871 for >= 0.3 ppg players. That's consistent with shrinkage, but every pool leg is points NO, so a systematic under-forecast would bias NO upward. Worth a graded calibration check by ppg tier.
- Open: BUG-047 recompute; tonight's NHL PTS+AST capture; won-flag convention; the Dec 9-12 leg-skill test; re-check the Pettersson fix.



## Pass 167 (2026-12-16, 12:20 PM PT)
- New since pass 166: commits through 72f81cf27 (12:17 PM). They include Bugs BUG-051 (f673e76b4, root cause at predict_daily.py:73), the R-50 planner guard (96c3966f7), the Slate Planner rerun (e058ef512, Pettersson out, pool 66), provenance midday 0/3315 allowed, Risk quiet ($78.13), Codex Manager quant_eq_r2 A2 addendum, and the backup offload of 3.6 GB.
- The jsonl is unchanged at 1,324 lines. No Dec 16 tickets yet.
- **BUG-051 re-check: the planner guard is verified.** 0 Pettersson rows in the pool. The setdefault-then-overwrite mechanism is confirmed: athlete_id comes from the first skater, the pmf from the second.
- **Follow-up (moderate):** the generator fix R-49 is still held. The Dabble builder (select_new.py:47), grade_plan.py and leg_provenance_check.py read the merged file unguarded. Dabble cands.json carries Pettersson points under at model 0.855 vs no-vig 0.449, though it is not in today's slip. The guard also fails open: {} when the roster cache is unreadable, with nothing recorded. File: 2026-12-16_bug051-residual-unguarded-consumers.md. To Bugs.
- Open: R-49 apply + re-check; BUG-047 recompute; tonight's NHL PTS+AST capture; won-flag convention; the Dec 9-12 leg-skill test; the NHL points-NO ppg-tier calibration check.



## Pass 168 (2026-12-16, 1:25 PM PT)
- New since pass 167: commits through 5240f0086 (1:23 PM): Strategy Lab cycle (no gates, m 5,272), coaching 12:25 review, Dabble CoS-038 Less-side check (proposal only; Model Researcher agrees and the slip doesn't change), CoS 12:50 chase, scouts 385-387.
- The jsonl is unchanged at 1,324 lines. No Dec 16 tickets yet.
- Scout #386/#387 (NFL primetime under) is a forking-paths case. Standing target 4 applies: not material, because no money and no prereg are involved yet.
  - The 2016 start was picked after the data was seen. In 2006-15 the same split is +0.41 (5/10 seasons), and SNF alone was +2.66 (n 165).
  - #387 then keeps the totals >= 44 bands because outdoor < 44 reverses (+1.95, n 84). The subgroup was chosen after the fact, so the "survives controls" headline overstates it.
  - The season-clustered SE uses 10 clusters with no small-sample correction (CR0), so the se of 0.81 is optimistic.
  - Both scouts already state holdout kill rules (rest of 2026 + 2027). Anyone who preregs it must use the pooled 2006-25 estimate as the prior, not -2.0.
- Scout #384 fee facts (fee_type read live, maker 0.0175 / taker 0.07) are consistent with prior passes. Not re-checked against the API this pass.
- Open: R-49 apply + re-check; BUG-047 recompute; tonight's NHL PTS+AST capture; won-flag convention; the Dec 9-12 leg-skill test; the NHL points-NO ppg-tier calibration check.



## Pass 169 (2026-12-16, 2:24 PM PT)
- New since pass 168: commits through 5445f7f9e (2:23 PM): Slate Planner 1:45 check (grid 0/20, all WAITING for the 2:45 NBA window), Blindspots QA 1348, scouts 388-389, NCAAB specialist sealed looks (1d0064d14), Strategy Lab cycle (no gates).
- The jsonl is unchanged at 1,324 lines. No Dec 16 tickets yet.
- I checked the NCAAB sealed looks for leakage.
  - score_look.py:48 fits the coaching_pace coefficient on seasons 2024-2026 finals only, so the 2027 (2026-27) test season is excluded. Real pre-tip asks were used (fresh within 60 min, median lag 18 min), so this is a genuine test against Kalshi prices (standing target 6 satisfied for this look).
  - Stale Dec 14 is excluded and sensitivity is reported. A spread sign bug was caught and fixed before recording.
  - The verdict (no factor beats the ask; fee-ROI -3.49c/contract) holds up. No finding.
- No new material finding.
- Open: R-49 apply + re-check; BUG-047 recompute; tonight's NHL PTS+AST capture; won-flag convention; the Dec 9-12 leg-skill test; the NHL points-NO ppg-tier calibration check; audit the first Dec 16 tickets when they land (NBA window 2:45, deadline 3:45 PM PT).



## Pass 170 (2026-12-16, 3:25 PM PT)
- New since pass 169: commits through 4f649d44f (3:16 PM). They include the first Dec 16 tickets (D16_250 274.9x, D16_500 491.9x, R1 12.9x; jsonl now 1,327 lines), Bugs BUG-052 (my pass 167 follow-up: the guard now fails closed, plus a provenance NHL collision guard) and BUG-053 (place_combo prop labels; provenance treats family_table_shrink as calibrated), Data Guardian injury archive, and memory keeper ($2.50 stakes vs the $1 rule, already flagged).
- **MATERIAL (high on facts, moderate on harm): the ladder builder ignores the ask, and disjoint rungs get leftovers.** D16_500 was placed at model EV 0.16 (product of p_cal 0.00032 x 491.9x), with 49 of 61 legs priced below the ask by our own model, via ladder_override. D16_250 came in at EV 0.83 with 35 of 67 below ask.
  - Replay on the same pool and constraints: ordering by edge gives the 250 rung EV 2.70 (1 leg below ask). Only about 85 of 383 legs have p_cal >= ask, enough for one positive-EV rung of about 200-340x.
  - The alt_ladder_ev logged as a second opinion is circular (cal_p == ask).
  - File: 2026-12-16_ladder-builder-ignores-ask-disjoint-rungs.md. To Bet Placer + Strategy Lab + Risk & Bankroll, with the alt_ladder tautology to Bugs.
- BUG-052 (fail-closed guard + provenance guard): landed. Not independently re-run yet; next pass. R-49 (generator) is still held.
- Open: re-check BUG-052; R-49; BUG-047; tonight's NHL PTS+AST capture; won-flag convention; the Dec 9-12 leg-skill test; the NHL points-NO ppg-tier calibration check; grade Dec 16 legs split by p_cal vs ask after settlement.




## Pass 171 (2026-12-16, 4:25 PM PT)
- New since pass 170: commits through bbed348b6 (3:58 PM). They include BP-35 D16_NOALT1000 (68 legs, 519x, model EV 0.154, ladder_override, Blaine's fun ladder, logged honestly), BP-37 D16_NOSTLBLK (UNMODELED_BY_BLAINE_REQUEST), BP-38 top-ups, BP-39 R2 (19 legs, 8.48x, gate EV 1.305; R3-R7 skipped), execution audit D16, the NCAAB loop, scout #392, and QA-1551. The jsonl is now 1,336 lines.
- I didn't re-raise the below-ask NBA NO ladders. Pass 170 and QA-1551 cover them, and NOALT1000 repeats the pattern (51/68 legs below the ask).
- **Re-check BUG-052: verified in code.** nhl_collision_blocked() fails closed when the guard is not ACTIVE, and both NHL pool paths call it (slate_planner.py:602 and :1039).
- **MATERIAL (high on the arithmetic, moderate on harm): R2 passed the EV gate on a flat pooled shrink. Under per-bin evidence its EV is 0.87 to 1.16, and at the ask it's 0.986.**
  - The per-leg edge is +1.3 to +2.5 pp, inside every calibration CI. The NHL 0.90-0.95 bin carries the ticket, and the NBA 0.90-0.95 NO bins are overconfident in the Nov data.
  - Forward real-ticket legs disagree with the Nov bins in both directions (NHL 0.90-0.95 NO: hit 0.887 vs p 0.922; NBA PTS/REB 0.90-0.95 NO: about 0.975).
  - File: 2026-12-16_r2-ev-gate-rides-flat-shrink-multiplier.md. To Strategy Lab + Risk & Bankroll (conservative-joint gate), Model Researcher (bin refit), Bet Placer (log the conservative EV).
- Open: R-49; BUG-047; tonight's NHL PTS+AST capture; won-flag convention; the Dec 9-12 leg-skill test; the NHL points-NO ppg-tier check; grade Dec 16 legs by p_cal vs ask and by bin after settlement.


## Pass 172 (2026-12-17, 9:23 AM PT)
- New since pass 171: commits through 871ff820a (9:18 AM). QA-0757 already covered the overnight window (gate anti-predictive, no fill/fair floor, P&L mismatch, untracked fills, WAL). Since then: Freebuff FBQ-091/092/094/096, SLQ-007..009, Loss Autopsy Dec 17, Coach 8:20, NBA specialist, live-game.
- I checked whether the FBQ-077/094 NCAAB f_tempo same-game leak reaches served CBB p. It doesn't. The served model is cbb_track_travel_v1 (travel/tz/b2b ridge over cbb_v2). I didn't audit the cbb_v2 base features.
- **MATERIAL (high): NCAAB paper-model legs rode 60 real tickets ($64.21, 0 wins of 52 settled, -$60.73). 55 tickets broke the standing order's 2-paper-leg cap, and nothing in code enforces it.** On 427 unique legs graded against live Kalshi results, raw p over-states hits by 5.2 pp [CI -10.7,-0.2]. Where model >= ask it's 10.1 pp [-18.1,-2.6], and overs hit 8.5 pp below the ask. D16_NBANCAAB_1000 used the FAILED NCAAB calibrator's output as p_cal 7 min after RESULTS.md said no family is certified. File: 2026-12-17_ncaab-paper-model-legs-on-60-real-tickets.md. To Bugs (gate), Model Researcher/Codex Manager (overs ban test), Bet Placer (p_cal labelling).
- Open: R-49; BUG-047; won-flag convention; the QA-0757 items; cbb_v2 base-feature leak audit.

## Pass 173 (2026-12-17, 3:30 PM PT)
- New since Pass 172 (9:23 AM) and QA-2026-12-17-1353 (1:53 PM): commits through fbb179db5 (3:23 PM). `data/real_kalshi_combos.jsonl` went from 1,391 committed lines to 1,404 uncommitted lines. The new rows are 12 Dec 17 tickets: D17_NFLTD15 (already covered by QA-1353), D17_LAD_25/50/100/250/500/1000 (2:08-2:17 PM), D17_MAX_25/50/100/250/500 (2:52-3:16 PM) and D17_MAX_1000 (3:25 PM, landed during this pass). Also new: FBQ-141 (DEPLOYABLE FIX, calibration), the Dabble rebuilds 1408 and 1523, provenance kalshi_w2, and the slate planner 2:59 PM refresh.
- **MATERIAL (high on facts, moderate on dollars): the Dec 17 ladder placer skipped better RFQ quotes on the same combo because of a target-multiple band.** `/workspace/dec17_ladder/place_ladder.py:280` requires `tier['lo'] <= mult <= tier['hi']`. Its logs show a better quote on every rung:
  - LAD_50: filled 62.11 contracts, best seen 77.51.
  - LAD_100: 121.95 vs 144.92.
  - LAD_250: 303.03 vs 357.14.
  - LAD_500: 588.23 vs 833.33.
  - LAD_1000: 1250 vs 1428.57.
  - LAD_25: 31.15 vs 34.60.
  - Across $5.84 staked, ask-EV was $4.24 as filled vs $5.11 at the best quotes, about $0.87 given up. Payout if the tickets win would be $519.60 lower.
  - The same tickets stamp `p_cal == side_ask` on all 109 legs (`cal_prob(None, ask)`), and carry 37 NCAAB legs (1-9 per ticket) against CoS-037's 0 per ticket. The MAX placers have the same band filter.
  - The 37 NCAAB legs and the missing `model_floor` were also logged by the coaching review at 3:30 PM PT (ead6f740a). They are context here, not new relays. The skipped-quote band is not in that review.
  - File: 2026-12-17_dec17-ladder-quote-band-skipped-better-quotes.md. To Bugs and Bet Placer.
- **MATERIAL (high on arithmetic, moderate on interpretation): the D17_MAX tickets logged cal_ev 1.11-1.51 from the alt_ladder ask-anchored blend, which showed no skill over the ask. At the ask their EV is 0.44-0.72.**
  - Six tickets, $5.90. Sum of ask-EV is $3.47; sum of logged cal_ev is $7.19.
  - p_cal = w*raw + (1-w)*ask, with w 0.35 NHL props / 0.13 NBA props. The Nov 28 replication says the blend adds "no detectable skill over the ask", and `promoted` is [].
  - Forward graded legs: NHL points NO in the ask band 0.55-0.87 hit/ask 1.015 [0.958, 1.070]. Where model > ask + 5 pp, 1.048 [0.944, 1.146]. NBA props NO 0.978 [0.921, 1.035].
  - Each ticket has 9-13 NHL points-NO legs against the standing 1-leg cap. Three legs (Brazile reb NO, Hedman pts NO, Hutson pts NO) sit on all six tickets.
  - File: 2026-12-17_d17-max-cal-ev-rides-blend-with-no-skill-over-ask.md. To Bet Placer, Model Researcher, Strategy Lab, Risk & Bankroll; provenance UNMODELED mapping to Bugs (FYI).
- FBQ-141: not material. I recomputed the headline from `_preds.csv`: n 10,275, calibrated log-loss 0.668894 vs market 0.669663, delta +0.00077, matching the claim. It calibrates book-consensus proxies, reports NO EDGE, has 0 Holm survivors, and nothing downstream uses it. The "DEPLOYABLE FIX" label overstates a log-loss gain of less than 0.001.
- Dabble 1523 (3:23 PM): held, not placed. It dropped the NFL_PROPS_OFF and NO_MODEL_P legs and caps p_est at max(model, market), which addresses QA-1353 finding 2. Provenance dabble_w3 ran at 3:09 PM, before 1523 existed, so 1523 has no provenance run yet. No new finding.
- Open: grade tonight's Dec 17 legs by ask vs p_cal vs raw; R-49; BUG-047; won-flag convention; cbb_v2 base-feature leak audit.


## Pass 174 (2026-12-23, 9:25 AM PT)
- New since Pass 173 (Dec 17) & QA-2026-12-23-0750 (Dec 23 7:54 AM PT): Bugs CoS-054 (`fdc0b84be`), Bugs CoS-039 (`732895e0a`), Bet Placer BP-52 (`1a8312831`), CoS-039 marked closed (`a33984a82`), Bugs CoS-048 + QA-0750 #2 (`e3c3d4ed0`), Codex Manager `live_pois_nhl_v1` freeze (`ce7192f62`, `fd9dc6832`), Strategy Lab Exp 308 (`4cb8f32f5`), Matchup Engineer CoS-058 Part 2B (`075a74eaa`), Model Researcher F3 (`b43516e32`), NFL Specialist NS-5 (`b88ad107c`).
- **MATERIAL (high confidence; direct live-money exposure): CoS-039 closed (`a33984a82`) with 4 concrete loopholes in `place_combo` / `kalshi_order_validator` / `preplacement_gate` and 0% live placer adoption.**
  - `place_combo(..., live=True, combo_row=None, cash_before=None)` executes `PUT .../accept` (`decision='accepted', placed=True`) while skipping `validate_receipt_schema`, `ensure_combo_ticker`, JSONL receipt logging, and the `$2.00` hard cash floor (`scripts/place_combo.py:935,992,1166`).
  - Three-way `side_ask` alias mismatch: `kalshi_order_validator` uses `("side_ask","ask","ask_at_place")`, `preplacement_gate` uses `("side_ask","ask","market_ask")`, and `place_combo.ASK_FIELDS` omits both `side_ask` and `ask_at_place`. Canonical `side_ask`-only legs pass both validators and then fail `place_combo` with `missing_cal_p`.
  - `kalshi_order_validator.check_order` returns `ok=True` for `model_p=0.0`, `-0.5`, `1.5`, `side_ask=0.0`, and `model_p=0.40 < model_floor=0.85`.
  - **0 active placers call `place_combo()`**: `check_placers_use_gate.py` exits 1 with 21 offenders in `research/live_snipe/`, and **59/59** Dec 17–22 named placement tickets (**$71.26** staked) in `data/real_kalshi_combos.jsonl` came from 23 ad-hoc `/workspace/*` scripts outside the gate.
  - File: `2026-12-23_cos039-validator-loopholes-and-zero-live-adoption.md`. To Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27`); Bet Placer & Chief of Staff FYI.
- Independent re-checks of other Dec 23 commits (verified clean, no new finding):
  - **Bugs CoS-054 (`fdc0b84be`)**: 145/145 pytest pass (`test_cos054_forward_tracker_jsonl.py`, `test_place_combo.py`, `test_preplacement_gate.py`); live `python3 research/bugs/settle_status.py` exits 0 cleanly (`unknown_status: 0`).
  - **Bugs CoS-048 + QA-0750 #2 (`e3c3d4ed0`)**: 52/52 pytest pass (`test_cos048_timeouts_cron_dabble.py`, `test_kalshi_order_validator_cos039.py`).
  - **Codex Manager `live_pois_nhl_v1` (`fd9dc6832`)**: verified live Kalshi `KXNHLTOTAL` (`-12` -> `floor_strike: 11.5`) and `KXNHLSPREAD` (`-LA8` -> `floor_strike: 7.5`) against `api.elections.kalshi.com/trade-api/v2/markets`; matches `model.py` (`threshold = float(line) - 0.5`). Watch forward totals calibration (`p - y` was `-4.4` to `-5.9 pp` on the 67-game dev holdout).
  - **Exp 308 (`4cb8f32f5`), Matchup CoS-058 (`075a74eaa`), MR F3 (`b43516e32`), NFL NS-5 (`b88ad107c`)**: honest NO-EDGE / DO-NOT-PROMOTE / shadow-only verdicts; no overclaim to correct.
- Open: CoS-039 loopholes + live placer adoption (this pass); `live_pois_nhl_v1` forward totals calibration; won-flag convention; cbb_v2 base-feature leak audit.


## Pass 175 (2026-12-23, 3:35 PM PT)
- New since Pass 174 (9:25 AM PT) & QA-2026-12-23-1400 (2:05 PM PT): Bugs BUG-057/058/059/060 (`92f1b0531`, `c6514f480`, `363f3351b`, `2ed4520b6`), Bet Placer BP-53/BP-54 (`74556d65e`, `91dcfbac4`, 5 live NBA Protected Picks tickets, $6.4119 staked), Results & Grading afternoon reconciliation (`8d64a2420`), FBQ-378 (`4f28cedef`, Policy C gate pass, caveated), SLQ-024/FBQ-361 (`e69608d82`), Strategy Lab Exp 315–318 (`b58339906`, `3318f2aa4`), MR-73 (`691df3ffa`), Slate Planner 2:50 PM refresh (`ee55a0fa8`).
- **Re-check of Pass 174 (Bugs BUG-057): verified.** `pytest -q tests/test_place_combo.py tests/test_kalshi_order_validator_cos039.py` passes 141/141 in 3.38s.
- **MATERIAL (high confidence; direct live-money exposure): `scripts/place_combo.py:1456` rejects Kalshi's HTTP `204 No Content` on `PUT .../quotes/{qid}/accept`, breaking 100% of live accepts and skipping JSONL receipt logging.**
  - `scripts/place_combo.py:1456` checks `if status not in (200, 201):`. Kalshi's live RFQ accept returns `204`.
  - **5 of 5** live BP-54 orders today ($6.4119 staked: `D23_LOCK_A`, `LOCK_B`, `LAD_100`, `LAD_250`, `LAD_500`) logged `writes: ['PUT accept 204']`, `decision: 'refuse'`, `reasons: ['accept_failed']`, returning early before `append_combo_row()`.
  - The first `D23_LOCK_A` live accept (3:08 PM PT) was cancelled by cleanup after `accept_failed` — a race condition away from a duplicate live fill on retry. Manual JSONL appends for the 5 fills left `fill_over_fair: null` on all 5 rows and stale pre-tick `cal_p` on 25 legs across 4 tickets.
  - Every live test in `tests/test_place_combo.py` mocks `PUT accept` as `200`, never `204`. Deterministic repro with `(204, None)` returns `decision='refuse', placed=False, reasons=['accept_failed'], combos_jsonl_written=False`.
  - File: `2026-12-23_place-combo-rejects-kalshi-http-204-accept.md`. To Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27`); Bet Placer FYI.
- Independent checks (no new finding raised):
  - **FBQ-378 (`4f28cedef`)**: Policy C gate pass is already honestly caveated in its report (tiny absolute Sharpe +0.002..+0.028 at -8%/-23% median terminal wealth cost; mechanical gate vs economic magnitude).
  - **SLQ-024 / FBQ-361 (`e69608d82`)**: honestly labeled `edge_executable=False` vs synthetic market proxy.
  - **Watch note (not raised)**: on BP-54's 335 legs, 204 (60.9%) have `cal_p == ask` because `alt_ladder.cal_prob` clamps `model_p >= 0.95` to `ask` even when `model_p < ask` (46/72 `KXNBAREBPROT` legs had `model_p < ask`, 0/72 had `cal_p < ask`). Grade Dec 23 `*PROT` legs post-settlement.
- Open: `place_combo.py:1456` HTTP 204 fix (this pass, to Bugs); grade Dec 23 `*PROT` legs post-settlement; `live_pois_nhl_v1` forward totals calibration; won-flag convention; `cbb_v2` base-feature leak audit.

## Pass 176 (2026-12-24, 9:35 AM PT)
- New since Pass 175 (Dec 23 3:35 PM PT) & QA-2026-12-24-0751 (Dec 24 7:51 AM PT): commits through `eaa9f5289` (9:15 AM PT), including `GB-124` zero-token closed-loop harness (`4dd38224b`), `FBQ-416` moved to `SHADOW_PAPER` (`bbe2182ed`), Bet Placer `BP-59` (`ba69736a6`), Dec 24 morning calibration & Loss Autopsy (`d972a1067`, `a325432f0`, `1c182004a`), `MASTER_FINDINGS` FBQ-335/336 downgrade (`44795ca00`), and `FBQ-402` retraction (`5475b03af`).
- **MATERIAL (high confidence; promotion-gate exposure): `FBQ-416` — the ONLY study in `SHADOW_PAPER` in `PROMOTION_LEDGER.md` (`bbe2182ed`) — leaks same-game NFL `wopr`, adds ~0 pp over `SL_R4` on NBA, and has `n = 2` on real Kalshi F3.**
  - `fs_nfl_contracts_features.parquet` stores unlagged same-game box-score stats (`wopr`, `target_share`, `air_yards_share`, `snap_pct`, `offense_snaps`): `100.0000%` exact match (`max_abs_diff = 0.00e+00`) against `nfl_week_2023.csv` (`n = 2,012`) and `snap_counts_2023.csv` (`n = 2,280`); `rec wopr` `corr(actual) = +0.7238`, `corr(y) = +0.3238`. `fbq416:609` used unlagged `wopr` as NFL `CONV_PHYS`, inflating 50/50 NFL main lines to `67.47%` vs `50.34%` B1 (`+17.14 pp` F1; `+9.44 pp` F2).
  - On NBA, `FBQ-416`'s two `DEPLOYABLE_FIX` cells (`CONV_MODEL | R-1/R-2 | R4`) add ~0 pp over `MAIN_50_50 | R4` (`0.8598` vs `0.8582` F1; `0.8543` vs `0.8570` F2, **-0.27 pp worse**), are evaluated only against synthetic `translated_fair_synthetic_ask` (where `R4` shifts `mean_b1` up `+1.14 pp` F1 / `+1.00 pp` F2, matching the raw `bust80` drop), and have **`n = 2`** on real Kalshi F3 (`-33.77%` taker ROI on R-1, `+8.11%` on R-2; 0 F3 taker/maker cells pass).
  - File: `2026-12-24_fbq416-shadow-paper-nfl-wopr-leak-and-nba-synthetic-gate.md`. To Model Researcher (`dca3a397-cf1d-43a2-8605-f3c0103e656d`) and Strategy Lab (`61add192-86b3-458c-8a3b-c94094d10c57`); Freebuff FYI.
- **MATERIAL (high confidence; code defect): `scripts/closed_loop_harness.py` Stage 3 (`PROMOTION_LEDGER.md`) keeps retracted (`FBQ-402`), incomplete/smoke-only (`FBQ-351`), and downgraded (`FBQ-335`, `FBQ-336`) studies as `UNWIRED | EDGE=Y`.**
  - `parse_findings()` (`scripts/closed_loop_harness.py:534-555`) ignores `RETRACTED` / `INCOMPLETE / SMOKE-ONLY` stamps; `stage3_ledger()` (`:604`) never retires entries from `state.json` after they disappear from `parse_findings()`.
  - File: `2026-12-24_closed-loop-harness-ledger-keeps-retracted-and-smoke-studies.md`. To Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27`).
- Open: `FBQ-416` demotion + `fs_nfl_contracts_features.parquet` same-game column cleanup; `closed_loop_harness.py` Stage 3 parser + sticky-ledger fix; `live_pois_nhl_v1` forward totals calibration; `cbb_v2` base-feature leak audit.



## Pass 177 (2026-12-24, 3:30 PM PT)
- New since Pass 176 (Dec 24 9:35 AM PT) & QA-2026-12-24-1357 (1:57 PM PT): commits through `5f75b94ec` (3:08 PM PT), including `CoS` 2:48 PM digest `49fb5844b` (`CoS-072` `FBQ-461`, `CoS-073` `FBQ-462`, `FBQ-463 FIX`), `Strategy Lab` Exp 327 / `SLQ-049` (`015c7875f`), `market_scout` `clv_ledger.py` fix & H31 re-score (`5f75b94ec`, n=2,017, NULL), and brand-new Freebuff studies `FBQ-461`, `FBQ-462`, `FBQ-463`, `FBQ-464`, `FBQ-469`, `GH-019`, `SLQ-051`. `data/real_kalshi_combos.jsonl` unchanged at 1,779 lines (Christmas Eve off-slate, 0/20 grid cells).
- **MATERIAL (high confidence; promotion-gate exposure): `FBQ-463` (already escalated as `FBQ-463 FIX` in CoS `49fb5844b`) and `FBQ-464` both stamped `DEPLOYABLE FIX` solely via a `bust_reduction` probability-quantile tautology that a zero-model `p_fair` sort matches or beats.**
  - `FBQ-464` (`Mpruned`): `brier_ll_f1f2=False`, F3 taker ROI `-2.08%` to `-3.08%`, **6/6** `deployable_hits` are `bust_reduction_vs_all` (`ys.mean() - y.mean()` vs `mean_fair=0.5000`). On `fs_parlay_legs.parquet` (`NBA consensus_main`), a zero-model `p_fair`-only sort gets `+16.15 / +13.04 / +10.25 pp` (F1 top5/10/20) and `+13.42 / +12.31 / +10.27 pp` (F2) — **beating `Mpruned` on 3 of 6 cells** (F1 top10 `+13.04` vs `+12.94`, F1 top20 `+10.25` vs `+9.72`, F2 top20 `+10.27` vs `+10.09`).
  - `FBQ-463` (`v2 | 65_79 | RIDGE_TOP20`): 0 Brier/LogLoss hits (`q=0.37..1.0`), F3 taker ROI `-2.99%` (`hit_minus_ask = -0.37 pp`), **1/1** `deployable_hit` is `bust_reduction_vs_band` (`+6.65 pp` F1, `+5.49 pp` F2) inside the 15-pp-wide `0.65 <= ask < 0.80` band. Trivial zero-model `p_fair` top-20% gets `+6.06 pp` F1 (raw `ask` top-20% gets `+6.28 pp`, within `0.37 pp`) and `+3.30 pp` F2.
  - File: `2026-12-24_fbq463-fbq464-bust-reduction-deployable-fix-tautology.md`. To Model Researcher, Strategy Lab, Bugs (harness gate); Freebuff & CoS FYI.
- **MATERIAL (high confidence; `CoS-073` audit): `FBQ-462` stamped `DEPLOYABLE FIX` while losing to the market on 268/384 tests (0/384 pass BH `<= 0.05`).**
  - `gates.hist_pass_matched_market = false`, `matched_hist_market = []`, `f3_roi_pass_both = false`. All 25 `matched_hist_specs` and all 11 `matched_tail_specs` beat only `B1_cont` / `B1_cont_GLM` (continuous Gaussian strawman on discrete low-integer counts).
  - File: `2026-12-24_fbq462-deployable-fix-beats-gaussian-strawman-loses-to-market.md`. To Model Researcher & Strategy Lab (`CoS-073` closure).
- **MATERIAL (high confidence; code/pipeline overwrite bug): an automated Freebuff worker (`slq049_nba_2leg_real_ask_audit.py`) overwrote Strategy Lab's committed `015c7875f` `KILLED` audit of `SLQ-049` 29 minutes later with an uncommitted `EDGE=True` (`+614.2%` ROI) report + JSON.**
  - Re-introduced the exact phantom `cut < 1.00` artifact into `research/freebuff_runs/slq049_...md` & `.json` (plus broken quantile line `P5=1.601 > P25=1.179`), poisoning the working tree for any scanner reading `research/freebuff_runs/`.
  - File: `2026-12-24_slq049-freebuff-overwrote-committed-killed-audit-with-edge-true.md`. To Bugs, Freebuff, Strategy Lab.
- Independent checks (no separate finding file):
  - **`FBQ-461` (`CoS-072`):** `EDGE=False`, `f3_roi_pass_both=False`, `tail_bust_pass=False`, `Holm<=0.05 = 0` on 2,670 tests; its `DEPLOYABLE_FIX` hits are tiny (`-0.00005` to `-0.00024` Brier on NHL) or NFL spread vs constant-variance Student-t (`B1_CLOSING_CONST_T`), not real Kalshi alt-line prices.
  - **`GH-019` / `FBQ-469` / `SLQ-051`:** honestly labeled `INCONCLUSIVE` / `NO EDGE`.
- Open: downgrade `FBQ-463`, `FBQ-464`, `FBQ-462` & fix `bust_reduction` gate; restore `SLQ-049` `015c7875f` & add Freebuff overwrite guard; `CoS-068` (`FBQ-416` demotion) & `CoS-070` (`closed_loop_harness` ledger bug) from Pass 176.

## Pass 178 (2026-12-25, 9:35 AM PT)
- New since Pass 177 (Dec 24 3:40 PM PT) & QA-2026-12-25-0750 (Dec 25 7:50 AM PT): commits through `d1f170035` (Dec 25 9:15 AM PT), including `94bfd9194` (FBQ-529..533/541..553/561 & SLQ-060..062), `fbq569` (8:50 AM PT, uncommitted child of `FBQ-561`+`SLQ-061`), `97783ceef` (Coaching 8:15 AM PT triage of 3 unshipped `DEPLOYABLE FIX` items: `CoS-077`/`FBQ-517`, `CoS-079`/`SLQ-061`, `FBQ-561`), `3bb40920b` (CoS 8:51 AM PT), `aa466d93f` (Dec 25 Slate Planner), `c3800c247` (Dec 25 Leg Provenance).
- **Audited ALL FOUR active `DEPLOYABLE FIX` verdicts on the board (`FBQ-561`, `FBQ-569`, `SLQ-061`, `FBQ-517`). Every single one is a false positive — 0/4 beat Kalshi mid on F3.**
- **MATERIAL (high confidence; promotion-gate & compute-waste exposure): `FBQ-561` and its new child `FBQ-569` (`KELLY_MLP_MKT`, both stamped `DEPLOYABLE FIX`) LOSE to Kalshi mid on F3 (`n=103,419`), place `n = 0` post-fee taker bets (`0/103,419`), and lose 3.5x to a zero-ML 1-parameter constant side-intercept.**
  - On F3 (`n=103,419`, 21 ET dates): `KELLY_MLP_MKT` `delta_brier = +0.000011`, `delta_log_loss = +0.000016` (worse than Kalshi mid), `0` F3 calibration cells passing `q<=0.05`, `n = 0` across all 5 taker arms (`EDGE0/2/4/MAIN_EDGE0/MID_EDGE0`), and only `n=29` pre-fee `EDGE0_pre` legs in `FBQ-569` (`mean_edge_pre = +0.00013`, `mean_edge_fee = -0.00987`).
  - On its best historical cell (`NBA_PROP_tpm`), standard `BCE_MLP_MKT` beats `KELLY_MLP_MKT` 3.8x on F1 (`-0.000500` vs `-0.000132`) and 2.1x on F2 (`-0.000563` vs `-0.000272`), and an independently re-derived **1-parameter constant side-shift** on `fs_parlay_legs.parquet` gets `-0.000462` (F1, 3.5x better) and `-0.000615` (F2, 2.3x better).
  - `frozen_evaluator --blind` emitted `PROMOTE_OK (rc=0)` despite `brier_skill_vs_market = -0.00012541` and `roi_post_fee = -3.24%` (`p = 1.0`), misleading Coaching Log 08:15 AM PT.
  - File: `2026-12-25_fbq561-fbq569-kelly-mlp-deployable-fix-mirage.md`. To Model Researcher (`KILL`), Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27`: F3 gate + `PROMOTE_OK` rename), Strategy Lab & Ideas FYI.
- **MATERIAL (high confidence; `CoS-079` audit): `SLQ-061` (`CMP_GLM`, stamped `DEPLOYABLE FIX`) LOSES to Kalshi mid on 3 of 3 F3 series by `+0.0038` to `+0.0109` Brier (`+0.0094` to `+0.0250` log-loss).**
  - `NBA tpm` (`n=1,995`): `0.15263` vs `0.14887` (`+0.00377` worse); `NBA ast` (`n=1,435`): `0.13331` vs `0.12943` (`+0.00388` worse); `NHL points` (`n=319`): `0.22013` vs `0.20920` (`+0.01093` worse). `hist_market_hits = 0`, `nominal_roi_hits = 0`, `Holm = 0`. Repeats the exact `FBQ-462` continuous-Gaussian strawman bug (Pass 177).
  - File: `2026-12-25_slq061-deployable-fix-loses-to-kalshi-mid-3-of-3.md`. To Model Researcher (`CoS-079` `KILL`) & Strategy Lab.
- **MATERIAL (high confidence; `CoS-077` audit): `FBQ-517` (flow-toxicity `DEPLOYABLE FIX`) is 100% static historical sportsbook `consensus_main` Over-bias (`+1.53..+1.96 pp` on NO in 2023-26), with negative F1 Brier on `FLOW_TOX` (`-0.000109`) and 0 F3 passes.**
  - Independent 1-parameter constant side-shift on `fs_parlay_legs.parquet` (`NBA consensus_main`, `n=147,886`) gets `dBrier = -0.000211` (F1) / `-0.000258` (F2) and `dLL = -0.000437 / -0.000529`, matching `M_SIDE` (`0.000231 / 0.000259`) and `M_FLOW` (`0.000244 / 0.000271`) to 4–5 decimals.
  - File: `2026-12-25_fbq517-flow-toxicity-is-1param-static-over-bias.md`. To Model Researcher (`CoS-077` `KILL`).
- Open: close `CoS-077`, `CoS-079`, `FBQ-561`, `FBQ-569` as `KILL` (0 live wiring); Bugs gate fix for `DEPLOYABLE_FIX` (require F3 Kalshi-mid pass + beat 1-param side-intercept) & `frozen_evaluator --blind` `PROMOTE_OK` label; stop Ideas from chaining `KELLY_MLP_MKT`/`SLQ-061`.


## Pass 179 (2026-12-25, 3:35 PM PT)
- New since Pass 178 (Dec 25 9:35 AM PT) & QA-2026-12-25-1356 (1:56 PM PT): commits through `124658e51` (3:20 PM PT), including P0 `CoS-085` open & close (`f898a925d`..`ef253a986`: `d687aa248` MIA@BOS autopsy -$16.4519, `c36961d3a` `empirical_oos_gate_table.json` & `GATE_SPEC.md`, `3a41638ee`/`ee0e5e7d3`/`c696704cb` Bet Placer `preplacement_gate.py` Guardrails 1–3 & `BP-67`, `9d3ab206c` Joint NBA Game-Script MC simulator), `8b01d78f4` R&G afternoon reconciliation ($10.5386 cash), `81dfd1e0c` W3 leg provenance (0/179 allowed), `ec3dc3b33` execution audit, and **6 new live tickets** in `b3fc743c1` (`D25W3_100/250/500`, $2.9683) + `124658e51` (`D25W3L_250/500`, `D25W3_1000`, $4.3835; total **$7.3518 = 69.8% of remaining bankroll**).
- **MATERIAL (high confidence; direct live-bankroll exposure): `CoS-085B` Guardrails 1 & 2 (`preplacement_gate.py`) were defeated on the very first live wave after `CoS-085` closed (`D25W3` + `D25W3L`, $7.3518).**
  - **Guardrail 1 (`<= 2/leg`) defeated by wave-ID splitting:** `load_wave_history_tickets` (`preplacement_gate.py:479-507`) filters strictly by `wave_id`. `D25W3` (3:04 PM) and `D25W3L` (3:16 PM, same 3 pregame games) each stayed `<= 2/leg` internally, but combined across the 6 open tickets **49 unique legs appear 3–4x** (`{1: 19, 2: 2, 3: 43, 4: 6}`; 55 violations), putting **$4.86–$4.95 (46–47% of bankroll)** on each of 6 single legs.
  - **Guardrail 2 (`model_p & p_cal >= side_ask`) bypassed on 18/18 unmodeled live legs:** all 18 `PHI@LAL`/`BUF@DEN` live legs in `D25W3L` stamped `model_p == p_cal == side_ask` (zero model). Strict `<` passes 18/18; `model_cap_ask_fallback_leg` only catches `ask >= 0.95` (2/18), passing 16/18 (`ask = 0.74..0.94`).
  - **`bp68/live_mix` bypassed `place_combo.py` & `preplacement_gate.py` completely:** all 3 `D25W3L` receipts fail `validate_pregame_ticket(..., live=True)` (`live_combo_over_10_legs_needs_fill_to_fair>=0.75` at `0.2193 / 0.3793 / 0.1208` + 2 `model_cap_ask_fallback_leg`). Secondary bug: `scripts/place_combo.py:1712` infers live mode via `all(... l.get("is_live"))`, which is `False` on every live-mix ticket (and `bp68` uses `"live"`, not `"is_live"`).
  - File: `2026-12-25_cos085b-guardrails-defeated-on-d25w3-w3l-live-wave.md`. To Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27`); Bet Placer FYI.
- **MATERIAL (high confidence; direct live-bankroll exposure): `CoS-085C` Guardrail 3 (`validate_oos_tier_gate`, `preplacement_gate.py:722-770, 1054+`) is completely inert on any ticket with `model_floor < 0.85` — passing 9 `HARD DENY` NFL `0.85–0.99` YES legs on `D25W3`/`D25W3L`.**
  - On 6/6 Wave 3/3L tickets (`model_floor = 0.65..0.6848`), `claimed_oos_tier()` returned `None`, skipping Guardrail 3 on all **44 legs with `side_ask >= 0.85`**, including **9 `HARD DENY` NFL YES legs** (`0.85-0.90`: 3 at 79.49% OOS hit; `0.90-0.95`: 5 at 72.73% OOS hit; `0.95-0.99`: 1).
  - Deterministic repro: adding one `0.70` leg (`model_floor=0.70`) lets the exact Dec 25 MIA@BOS `KXNBAREBPROT` YES killer (`bid=0.85, ask=0.90`, 5c spread) + `KXNFLRECYDS` YES (`ask=0.92`) pass `validate_oos_tier_gate` with `allowed=True, reasons=[]`.
  - File: `2026-12-25_cos085c-oos-gate-inert-below-085-model-floor.md`. To Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27`) & Model Researcher; Bet Placer FYI.
- Independent checks (no new finding raised):
  - **`CoS-085C` Joint NBA Game-Script MC simulator (`9d3ab206c`):** honestly reports `MC_JOINT_STANDALONE` loses to Kalshi mid and has negative F3 taker ROI (`-10.79%` to `-13.22%`), shadow/paper only, 0 live wiring.
  - **`D25W3_100/250/500` `cal_joint == prodAsk`:** verified in `scripts/place_combo.py:933` (`enrich_cal_p`) — `alt_ladder.cal_prob` intentionally shrank NBA prop legs to `side_ask` and `owner_requested=True` relaxed `cal_joint_not_above_price_paid` per BUG-059 addendum.
- Open: fix `validate_wave_exposure` slate-level cap, `model_p == p_cal == side_ask` loophole, `place_combo.py:1712` live-mix detection, and per-leg `ask >= 0.85` enforcement in `validate_oos_tier_gate` (this pass, to Bugs / Model Researcher / Bet Placer); Pass 178 `DEPLOYABLE_FIX` gate & `FBQ-561/569` / `SLQ-061` / `FBQ-517` kills.


## Pass 180 (2026-12-26, 9:40 AM PT)
- New since Pass 179 (Dec 25 3:35 PM PT) & QA-2026-12-26-0750 (Dec 26 7:50 AM PT): commits through `1e8412d19` (9:26 AM PT), including `4fb189af3` Dec 26 Slate Planner, `3a72a28e0` Edge Scout nightly DuckDB mispricing map (`CoS-095A`), `f33820a1a` Edge Scout Dec 26 OOS ledger ("nothing passed OOS"), `99c4a1b25` Matchup Engineer (`CoS-095B`), `faa9407fd` Claude Architect `CLA-002..006`, `1e8412d19` Bet Placer `BP-79`, and **8 new live tickets** in `2a967d826` (9:21 AM PT, `D26_COS089_10/15/20/25` + `D26_80_100X/250X/500X/1000X`, **$39.8148** staked at ~$5/ticket; cash `$580.0113 -> $540.1965`).
- **MATERIAL (high confidence; direct live-bankroll code/pipeline defect): `D26_COS089_MORNING` ($39.8148) stamped Slate Planner's 24-day-old flat multiplier (`family_table_shrink` / `CAL_MULT`, `scripts/slate_planner.py:490-495`) into `alt_ladder_cal_p`, `cal_joint`, and `calibrated_ev`, completely bypassing `scripts/place_combo.py:1098` (`engine.alt_ladder.cal_prob`, `w=0.13`) and `validate_rfq_quote`.**
  - All 175 legs carry the false `calibration_note` claiming `alt_ladder_cal_p` is the separate alt-ladder EV calibration, yet `alt_ladder_cal_p == p_cal` on **175/175 legs** (`max|diff| = 0.0000`).
  - Re-scoring with real `engine.alt_ladder.cal_prob` collapses wave EV from **$93.81 (+135.6%)** claimed on receipts to **$38.79 (-2.6%)**; **6/8 tickets ($29.82 = 74.9%) fail `place_combo`'s `EV >= 1.05` gate** (`D26_COS089_10` `1.007`, `D26_COS089_20` `1.035`, `D26_80_100X` `1.000`, `D26_80_250X` `0.979`, `D26_80_500X` `0.889`, `D26_80_1000X` `0.750`), and 3/8 (`250X/500X/1000X`, $14.84) are strictly negative EV AND fail `fill_to_fair >= 0.85` (`0.8008 / 0.6750 / 0.5466`).
  - Worst leg inflation: `Keaton Wagler` pts NO 19.5 (`ask=0.73, model_p=0.8914`): logged `alt_ladder_cal_p = 0.8751` vs real `0.7510` (**+12.41 pp**). **46/51 legs** on `D26_80_500X/1000X` fall below the `0.80` floor under `alt_ladder_v1`.
  - Secondary defects: **8/8 tickets** raise `ValueError: per-game cap exceeded` in `engine.alt_ladder.joint()` (up to 6 legs in 1 game), and per-ticker exposure caps missed per-player concentration (`Keaton Wagler` on **6/8 tickets = $29.85**; `Ryan Kalkbrenner` & `Derik Queen` on **5/8 = $24.85 each**).
  - File: `2026-12-26_d26-morning-wave-falsified-alt-ladder-cal-p-and-bypassed-ev-gate.md`. To Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27`) & Bet Placer; Slate Planner FYI.
- **MATERIAL (high confidence; direct live-bankroll guardrail & model blind spot): `CoS-086` Guardrail 3 (`preplacement_gate.py:960-970`) skips 100% of `side_ask < 0.85` legs (108/175 = 61.7% on Dec 26, including 39 legs with `p_cal >= 0.85`), letting the #1 worst negative-ROI NBA bucket (`nba|no|0.80-0.85`, 77.9% live hit / -6.99% ROI) become the #1 most-bet bucket (35/175 legs).**
  - Under `empirical_oos_gate_table.json` bucket hit rates (before same-game correlation drag), the $39.8148 wave has **-11.1% EV ($35.39) on Dataset A** and **-33.1% EV ($26.64, -$13.17 expected loss) on Dataset B** (`D26_80_250X` = `0.331x` A / `0.333x` B). All 10 buckets bet today have negative Dataset B net taker ROI.
  - Independent DuckDB check on `12,441` settled NBA legs in `research/forward_tracker/log.jsonl` + `results.jsonl` (19 dates Dec 3–25, `alt_ladder_v1.leg_prob`): every `cal_p >= 0.80 AND cal_p >= ask` aggregate loses money OOS (`0.70–0.95`: `n=1,985`, `-1.93%` ROI; `0.70–0.85`: `n=772`, `-3.36%` ROI; `0.85–0.95`: `n=1,213`, `-1.08%` ROI). Selecting high `model_p - ask` gaps on `0.70–0.85` asks suffers `-4.55 pp` to `-6.83 pp` Optimizer's Curse overconfidence.
  - File: `2026-12-26_cos086-guardrail3-skips-all-sub85-ask-legs-and-optimizers-curse.md`. To Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27`) & Model Researcher; Bet Placer FYI.
- Independent verification (Pass 179 fix confirmed): `CoS-086` closed the Pass 179 `model_floor < 0.85` skip for `ask >= 0.85` legs (`nba|STD|yes|0.90-0.95` passed legitimately at `91.61%`, `n=560`).
- Open: enforce `alt_ladder.cal_prob` invariant + `place_combo` `EV >= 1.05` / `fill_to_fair >= 0.85` + per-player wave cap (Bugs / Bet Placer); extend Guardrail 3 to `max(ask, p_cal) >= 0.85` and add a `0.80` empirical OOS gate tier blocking `nba|no|0.80-0.85` (Bugs / Model Researcher).


## Pass 181 (2026-12-26, 3:45 PM PT)
- New since Pass 180 (9:40 AM PT): jsonl 1,779 -> 1,932 lines; Dec 26 Waves 2/2B/3/4/5 (Bet Placer), GB-141 `D26_PROT_250X/500X/1000X` (Grok Bot executor, 14:16-14:20, $14.7153, 99/113/126 all-*PROT YES legs, placed via raw RFQ bypassing `place_combo.py`), `d150b0741` retroactive PROT exception patch, execution_audit afternoon note, `1cca8ee0d` grading (4 NO, -$19.8152), model_continuous r542 (0 promotions), Blaine's Dec 26 directives (BLAINE_INSTRUCTIONS.md 443-453: Protected Picks always, star-floor booster, EV override; PROT builds gate on calibrated leg p >= 0.80 and fill/fair >= 0.60 unless waived in writing).
- **MATERIAL (high confidence on arithmetic, moderate on magnitude): the D26_PROT wave's `fair_mult`/`cal_joint` = `side_ask_product` is the best-case basis; the project's own data says *PROT YES legs hit below ask.**
  - Wave EV/$ by basis: ask product 0.788 / 0.562 / 0.177 ($7.57 expected on $14.72); receipt's own `model_p` = mid 0.0861 / 0.0313 / 0.0038 ($0.60); empirical *PROT YES bucket rates 0.0087 / 0.0029 / 0.0005 ($0.06). Ask product is 9x / 18x / 47x the mid product.
  - Deduped graded legs: *PROT YES 0.90-0.95 ask hit 84.77% vs ask 0.9208 (n=197); 0.85-0.90 83.22% vs 0.8693 (n=149). Non-PROT YES hit at or above ask (90.81% / 88.19%). Already known (autopsy 12-23, exec audit 12-21, MR overnight 12-24) and not applied at placement. The 0.90-0.95 bucket is the plurality on all three tickets.
  - Forward risk: the line-453 `fill/fair >= 0.60` gate is meaningless if "fair" stays ask product (250X passes at 0.788; 0.0087 under bucket rates). The 0.80 leg floor does not catch it (calibrated 0.90-0.95 PROT ~0.85).
  - Caveat: independence; same-game star-floor overs are positively dependent. 23 settled PROT-majority tickets 0 wins vs 0.244 expected at ask is uninformative.
  - Secondary: `d150b0741` edited jsonl rows 1924-1926 in place (append-only file); `under_target_exception.fill_over_fair = None`.
  - File: `2026-12-26_d26-prot-wave-fair-basis-ask-product-vs-prot-bias.md`. To Model Researcher (PROT calibration + same-game pair lift), Bugs (gate fair basis, append-only edit), Bet Placer / Grok Bot executors; Market Scout FYI.
- **MATERIAL (high confidence on classification, unknown on payout): *PROT "pre-tipoff fair price" scalar resolutions are graded `void` by `append_leg_grades.py`, with `settlement_value = None`.**
  - Rule text: fair-price resolution happens only when the player left after the first half AND missed the line, so these are conditional would-be misses. 9 of 14 unique *PROT voids are fair-price (5 Cancelled). *PROT void rate 1.9% vs 0.64% non-PROT. Biases PROT YES 0.90-0.95 hit rate by ~1.7 pp; `ticket_won()` would call an otherwise-all-hit ticket won regardless of how Kalshi pays a fractional leg (unverified; all 24 affected tickets lost on other legs).
  - File: `2026-12-26_prot-fair-price-scalar-graded-void.md`. To Results & Grading & Bugs; Model Researcher FYI.
- Checked, no finding: live public GETs on the 10 widest-spread 1000X legs; the Keyonte George 2+ reb leg quoted 0.20/0.93 at placement now trades 0.99, so the stale-bid hypothesis was dropped. 9/126 1000X legs finalized YES, 117 active, 0 NO as of 3:40 PM PT.
- Open: Pass 180 items (alt_ladder invariant, EV/fill_to_fair gates, Guardrail 3 sub-0.85 extension) plus this pass's PROT fair basis and prot_fair grading class.



## Pass 182 (2026-12-27, 3:25 PM PT)
- New since Pass 181 and QA-2026-12-27-1350 (cursor 803867e53): commits through `995eb74ad` (3:13 PM PT). These include execution audit `0b72fc6a1` (28 Dec 27 fills, $80.88, median fill/fair 0.684, H33 shared-leg cap prereg), Results & Grading `995eb74ad` (13 settled LOST -$46.9240; untracked AIZXQXLK5), Bet Placer BP-90 `a850a4dd1`, model_continuous r558-r564 (all null), and GH-029, leg_provenance and live-game outputs. The jsonl is now 2,229 lines. Live cash is <redacted> per R&G's 3:07 PM PT API snapshot, which I did not independently re-pull.
- **MATERIAL (high confidence on direction, moderate on magnitude): PROT YES legs under-hit their ask. This is confirmed on 819 deduped graded legs (60 games), and Dec 27 still placed $67.51 at the ask-product basis.**
  - PROT YES >=0.85: hit 0.8715 vs ask 0.9124 (-4.09 pp, n=615). <0.85: 0.6912 vs 0.7941 (-10.29 pp, n=204). All PROT YES: -5.63 pp, game-clustered z -3.34. Dec 26-27 alone: -3.3 pp (n=235).
  - Control: non-PROT YES >=0.85 shows -0.22 pp (n=1,471) and non-PROT NO >=0.85 shows +0.58 pp (n=3,050). The bias is specific to PROT.
  - Dec 27 re-score with empirical PROT bucket rates: the 24 PROT-heavy tickets ($67.51) have E[return] $4.39 vs $35.27 at ask basis. D27_PM_PROT, rated "best wave" by the execution audit, goes from $10.86 to $0.98 on $12.15. NO90, the only PROT-free wave, keeps $13.23 on $13.37.
  - File: `2026-12-27_prot-yes-underhit-confirmed-n819-dec27-placed-at-ask-basis.md`. To Model Researcher (prot_yes_cal haircut) and Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27`) / Bet Placer (fail-closed fair basis in fast_parlay_placer, with a Dec 27 regression test). Risk & Bankroll FYI.
- Checked, secondary (folded into existing items, not a new finding):
  - **OKC@HOU concentration:** 13/13 settled losses carried OKC@HOU, with 10 on HOU-win YES at 0.91-0.92 and 3 on OKC -1.5 NO at 0.93-0.94, essentially the same outcome. I verified from public Kalshi trades that HOU-win traded 0.90-0.92 from 11 AM to 12:40 PM PT, so these were pre-game prices, not stale in-game quotes, and the legs carried model_p = null. This is a single-outcome wave covered by H33 / LPS-1 (QA-1350).
  - **untracked_20261227_AIZXQXLK5** ($9.96, 5:29 AM PT) is an exact 44-leg rebuy of the still-open D26LATE_BIG_PROT_5 minus its settled LA leg. That doubled exposure on one leg set, and both lost on the same three legs. It is the 3rd straight day of untracked fills (Dec 25 $29.96, Dec 26 $18.92, Dec 27 $9.96 = $58.84). No placer log in research/live_snipe matches the time. It adds to the CoS-041 root-cause item (Bugs).
- Open: Pass 180/181 items (alt_ladder invariant, EV/fill_to_fair gates, Guardrail 3 sub-0.85, PROT fair-price void grading), plus this pass's prot_yes_cal and fail-closed PROT fair basis, and CoS-041 untracked-fill attribution.

## Pass 183 (2026-12-28, 3:28 PM PT)
- New since Pass 182 (Dec 27 3:25 PM PT) and QA-2026-12-28-0759: 63 commits through `4b0bc2cd5` (3:24 PM PT). These include 10 D28 fills via fast_parlay_placer ($49.5704; OPEN 4:32 AM, CONV 6:43 AM), Dec 27 settlement (2 YES90 cash-out wins, +$516.42), BP-91 `b7b2b1a57`, execution audit `f3c4c1581`, rounds 580-584 (all null), and leg_provenance (0/460 allowed).
- **MATERIAL (high confidence): fast_parlay_placer checks RFQ quotes only against `target * min_fill_ratio`, never against posted fair. D28_OPEN_500X accepted 158.73x against a 1312.3x ask basis (fill/fair 0.113).**
  - At the default 0.5, the implied fill/fair floor on the D28 rungs is 0.19-0.38. The 500X fill (0.317 of target) means the live run used --min-fill-ratio <= 0.31, and the argument is not persisted anywhere.
  - D28 stake-weighted fill/fair is 0.629 ($31.17 ask-basis value on $49.57). Only 2 of 10 rungs would pass place_combo's 0.85 floor.
  - OPEN_500X and OPEN_1000X hit ComboRowRefusal at fill. They reached the jsonl only in R&G `4b0bc2cd5`, about 11 h later. `--enforce-audit-pass` defaults to False. `api_check.combo_legs = 0` on OPEN_100X/250X.
  - File: `2026-12-28_fast-placer-quote-floor-keyed-to-target-not-fair.md`. To Bugs (fair-relative floor, persist args, audit-pass default, fail-open logging) and Bet Placer; Risk & Bankroll FYI.
- Checked, secondary:
  - R&G commit `4b0bc2cd5` says "cash 62.03", but its LEDGER entry says $462.0295 (`ex0` <redacted> + `ex1` <redacted>). The commit message is a typo, and the ledger matches 511.60 - 49.57. The +$25 on `ex0` is still unexplained.
  - The YES90 cash-out "left $1,003.95 on table" is hindsight. Hold vs sell can only be judged on sell price vs live fair at cash-out time, which BP-91 started logging today. Not scorable yet.
- Open: Pass 182 PROT fair basis / prot_yes_cal (still unapplied on D28), CoS-041 untracked fills, and this pass's fair-relative quote floor.


## Pass 184 (2026-12-29, 9:30 AM PT)
- New since Pass 183 (Dec 28 3:28 PM PT) and QA-2026-12-29-0750: commits through `50418f03d` (8:49 AM PT). These include Dec 28 settlement 1W/30L (-$148.13, R&G 937c3e784), BP-92 requote loop, leg_policy_v2 patch (1d66fac45, opt-in), the D29 slate plan, 5 D29_OPEN fills via fast_parlay_placer with `--leg-policy v2` ($24.8451, 7:28 AM PT), 5 D29_RINSER_CBB user-directed one-offs ($6.0055, 9:13-9:25 AM PT, fill/fair 0.27/0.33, model_p null on all legs), rounds 590-593 (null), and FBQ-940. The jsonl is now 2,497 lines. QA-0750 already covers the Dec 28 fill/fair give-up and BP-92's fail-open requote, so I did not repeat it.
- **MATERIAL (high confidence on arithmetic, moderate on magnitude): leg_policy_v2 went live on D29, and its own cal_p is below ask on 243/247 slots. The placer's own probabilities price the wave at $9.05 expected on $24.85 (0.36/$). There is no EV gate.**
  - Per rung, EV/$ at cal_p: 50X 0.364, 100X 0.557, 250X 0.393, 500X 0.267, 1000X 0.239. The ask-product basis says $18.64.
  - The cause is structural. v2 anchors on a mid (twin mid for *PROT, own mid otherwise), and the model enters at weight 0.14 capped at 1 pp. So cal is about ask minus half the spread: mean ask-cal 1.33 pp vs half-spread 1.22 pp. `build()` maximizes sum log(model_p) given ask-product >= target, which picks the least-bad legs, not edge. 21/90 prop legs had raw_model_p > ask, and all were erased by the cap.
  - Pre-bet audit: BLOCK on 30/30 (Dec 27) and 33/33 (Dec 28) receipts, driven by `calibrated_model_p`. On D29, 6/6 receipts were UNVERIFIED with 0 blocks. The gate passes because cal_p is present, not because of its value.
  - Secondary: the "1000X" rung posted 192.87x, below the 500X rung's 412.88x.
  - The twin-mid anchor itself is validated: per the Strategy Lab plan, 645 PROT legs hit 85.1% vs twin mid 85.7%. Not disputed.
  - File: `2026-12-29_leg-policy-v2-cal-below-ask-no-ev-gate-d29-36c-per-dollar.md`. To Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27`) and Bet Placer (fail-closed gate prod(cal_p) x fill >= 1.0 under v2; D29 replay should pass 0/5). To Strategy Lab and Model Researcher (does raw>ask+half-spread beat twin mid OOS after the Dec 26 fit_cutoff?). Risk & Bankroll FYI.
- Checked, no new finding:
  - The calibrated PASS flip is not a faked field. cal_p comes from twin quotes fetched live (`v2:twin_mid+model` on all 150 prop slots).
  - RINSER CBB is user-directed (verdict `skipped_user_directed_oneoff`). It has distinct order ids per top-up, and its balance chain reconciles: 339.6225 to 333.6170.
- Open: Pass 182/183 items (PROT fair basis, CoS-041 untracked fills, fair-relative quote floor) and QA-0750's 0.70 requote floor and default BLOCK-refusal, plus this pass's v2 EV gate.



## Pass 185 (2026-12-29, 3:40 PM PT)
- New since Pass 184 (9:30 AM PT): commits through `52d0ae98e` (3:04 PM PT). These include rounds 594-597 (all null), FBQ-951/956/963 (no edge / inconclusive), GH-034..036, DISC-013..015, forward tracker, slate planner, and the execution audit morning pass (9:57 AM, before the RETRY fills). The jsonl is now 2,510 lines. D29 placements total $68.34 across 23 receipts (balance <redacted> → $276.71 by 10:07 AM PT). Nothing has settled yet.
- **MATERIAL (high on counts, moderate on magnitude): D29_RETRY_500X/1000X ($10.01, 9:58 AM PT, quote.py one-off) enforced Blaine's "hard 90% leg floor" on ask only and bypassed the placer's standing-rule validator.**
  - 29/81 and 44/78 legs have mid < 0.90.
  - 15 legs have spreads of 11-26c (mids 0.79-0.86), over the 0.08 `--max-spread` default.
  - `build_tickets.py` picks the cheapest leg ≥ 0.90 ask per game, which is spread-blind.
  - prod(mid/ask) is 0.226 / 0.258, so EV/$ at mid is 0.222 / 0.199. The wide legs alone cost about half the EV for 1.7-1.8x of multiplier.
  - model_p is null on all 159 legs, and 121 of them are NCAAB. Both tickets span the same 78 games.
  - The validator's EXCLUDED_SPORT_TOKENS still lists NCAAMB, against the core-6 order. It is stale, and one-offs skip it entirely, against the Dec 17 team lesson.
  - File: `2026-12-29_d29-retry-90-floor-on-ask-only-spread-cap-bypassed.md`; repro `2026-12-29_p185_retry_leg_audit.py`. To Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27`) and Bet Placer; R&G settlement check on wide vs narrow legs; Risk & Bankroll FYI.
- Checked, not new: the Rinser ALT90/90FLOOR/LOCKS75 one-offs are user-directed with logged reasons and balance chains that reconcile (323.6454 → 276.7054). They share the same no-spread-cap pattern and are folded into this finding.
- Open: Pass 182-184 items (PROT fair basis, CoS-041 untracked fills, fair-relative quote floor, v2 EV gate), plus this pass's floor-on-mid / mandatory validator.


## Pass 186 (2026-12-30, 9:26 AM PT)
- New since Pass 185 (Dec 29, 3:40 PM PT): commits through `960249913` (9:24 AM PT). These include R&G Dec 29 1W/35L (−$148.996), QA-2026-12-30-0757, GB-209/210/211/212/213, rounds 606–608 (null), the leg_provenance w1 check (0/870 allowed), and D30 placements (AM 4:41, RERUN 8:45, MAX 9:17–9:24, 15 fills, $39.98). QA-0757 already covers GB-211's gate-swap passthrough, the ncaab_ml_ens_v1 leak suspect, rung collapse, and the one-off placers, so I did not repeat them.
- **MATERIAL (high confidence; live API verified): `fast_parlay_placer` attributes fills by market ticker, and the D30_MAX ladder logged 5 rungs that are really 2 parlays, with wrong order_ids.**
  - 50X = 250X (same 21-leg market). 100X = 500X = 1000X (same 20-leg market). All filled at 13.04–14.90x. The ladder ran after GB-213 (`78d70ce40`, 9:12 AM).
  - Live GET `/portfolio/fills`: the GJNC market has 2 orders (`0b98`, `24d8`), but the jsonl gives both rows `0b98`. The K3Z4 market has 3 orders (`b300`, `62c8`, `e798`), but the jsonl rows show `b300`, `b300`, `62c8`, and the 1000X row records stake 4.998 / 65.18 contracts (fills:2) against requested 2.50. Cash <redacted> matches. The per-ticket ledger does not.
  - Cause: `place_rung_live` (L1046–1066) polls fills by ticker, breaks on the first non-empty list, and sets `placed = len(fills) > 0`. An accept that never filled would still log as PLACED if the market already holds a fill.
  - Also: 9/15 D30 fills were placed with `prebet_audit_verdict = BLOCK` and 0 PASS. Three games (HOU-GSW, PHI-PHX, PSU-UK team totals) are on all 15 tickets.
  - File: `2026-12-30_placer-fill-attribution-by-ticker-dup-rungs-d30.md`; repro `2026-12-30_p186_d30_dup_rungs.py`. To Bugs (`b76c9e5f-0263-4eee-abb5-fe63d2530c27`): match fills to the accepted order, plus a backfill audit of duplicate order_id/fill_id rows since Dec 1. To Bet Placer and Strategy Lab: Jaccard ≥ 0.9 same-ladder refusal, and BLOCK placements need a named override. R&G: re-key D30_MAX settlements. Risk & Bankroll FYI.
- Checked, no new finding: the D30 balance chain reconciles to live cash ($177.99, open value $35.43). Ticket record since Dec 15: 289 settled, 8 won, −$467.13 on $1,012.18. Dec 27's two NBA YES90 wins (+$516) are the only positive day. That is context, not a new claim.
- Open: Pass 182–185 items, the QA-0757 items, and this pass's fill attribution.


## Pass 187 (2026-12-30, 3:45 PM PT)
- New since Pass 186 (9:26 AM PT): commits through `fefbfcc66` (3:25 PM PT). These include GB-214 (multi-leg-per-game, 1000X takes every qualifying leg, one rung per market), BUG-075 (`744d89174`), QA-2026-12-30-1354, rounds 609-614 (all null), leg_provenance w2/w3 (0/1433, 0/1341 allowed), the execution audit PM pass, R&G evening (3 settled LOST, −$7.49, cash <redacted>, 13 open), `c9122b8ac` (prewarm full pool + sharp-trim) and BP-94 (shorter-ticket check). No new placements after the 10:42 AM PT wave; the jsonl grew only by the R&G `fill_reconciliation` rows.
- Re-check of the Pass 186 fill-attribution finding: fixed in code. `_accept_quoted_rung` now snapshots `/portfolio/fills?ticker=` before the accept, excludes registry-known fill ids, and blocks a second accept per rung. R&G's reconciliation rows confirm the old D30_MAX errors from the live API (row 2819 overstated stake by $2.499; logged $9.996 vs API $7.497; 2 fills missing from the jsonl). Existing rows are left unchanged, so any P&L that sums jsonl stake on D30_MAX is $2.50 high until it is re-keyed.
- **MATERIAL (high on the bias, moderate on the consequence): the NCAAB cal_gb200 model sits +3.8pp above the 35-book no-vig on 18/19 D30 legs (geo 1.039/leg, sign-test p≈4e-5), while NBA/NHL show no upward bias. The two-sided 7pp sharp cap and the new `c9122b8ac` sharp-trim catch none of it.** All 210 Dec 30 blocks are `no_duplicate_no_legs_across_tickets` and 0 are sharp, so the trim is a no-op today. This is a direct candidate for target #2 (0 wins vs 2.72 expected).
  - File: `2026-12-30_ncaab-cal-above-sharp-one-sided-bias-gate-blind.md`; repro `2026-12-30_p187_ncaab_cal_vs_sharp.py`.
  - To Model Researcher and Codex Manager: grade tonight's 19 legs on cal vs sharp, and run a forecast-age vs cal−sharp study over all cal_gb200 files.
  - To Bet Placer and Strategy Lab: per-ticket mean(cal−sharp) > +1.5pp block, or min(cal, sharp) for EV, replayed on D29/D30.
  - Risk & Bankroll FYI.
- Checked, no new finding: the fill/fair floor is still `min_fill_fair: 0` in `leg_policy_v2.json` (QA-1354 #2, already routed). The sub-ask gate (QA-1354 #1) is unchanged in `mandatory_model_gate.py` since 629565fdf. Both remain open.
- Open: Pass 182-186 items, QA-0757/QA-1354 items, and this pass's NCAAB bias gate.

