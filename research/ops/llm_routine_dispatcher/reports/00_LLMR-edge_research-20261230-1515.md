# Edge Research Cycle — 2026-12-30 1515 PT

**Lane:** Freebuff research routine (paused-routine offload), Hunter role  
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB; full game and 1Q/1H/1P period markets  
**Data cutoff:** all evaluation evidence cited is dated **on or before 2026-12-26 ET**. Later dates appear only as forward context from already-written reports.  
**Mode:** research and analysis only. No bets, no orders, no RFQs, no Dabble slips, no live-model edits, no recorder or process changes, no SQLite opened, no credential files read, no git commit or push.  
**Rules in play:** Protected Picks stay on for Kalshi parlays; Dabble slips are exactly 16 legs; stakes in dollars; nothing goes live without Blaine's explicit yes.  
**Companion ledger:** `research/freebuff_runs/00_LLMR_edge_research_20261230_1515_variant_ledger.csv` — 93 rows, every candidate, mirror and data gate considered in this cycle.

---

## 1. Bottom line

**No edge is promoted or labelled `EDGE=True` from this cycle.** The leaderboard still has **0 theories that passed OOS**, and the all-time audit still has **0 certified deployable winners**.

- **One new research-only gate-pass candidate appeared since the last cycle:** `NBA|1H|TEAMTOTAL|85-90|YES|hist1hshare_low` (FBQ-FS-20261229-1856-0150). It passes frozen evaluation + blind recompute on 89 legs / 21 dates / 74 games (hit 95.51% vs mean ask 87.17%, post-fee ROI +8.32%, date t 4.05, BH q 0.0223). It is **NOT deployable**: train n=20, only 11 teams, and my red-team read this cycle finds 7 of 11 teams went 100% hit, the in-season rolling version of the same feature earns only +2.77% (t 0.27), the pooled logistic coefficient has the opposite sign (+0.387), and adding the features worsens Brier (+0.00530). Keep it **forward-shadow only on ET dates after 2026-12-26**.
- **Every other study written since 2026-12-29 15:15 closes NO EDGE / INCONCLUSIVE / NOT CERTIFIED.** That includes the daily board refills (V3–V5 goalie fatigue, positive-correlation stacks IV–V, game-lines v8–v9, 1Q/1H context variants, prop alt lines), all four FBQ-AC1230 studies, DISC-016/017, GH-037/038, FBQ-966/968/987, DREAM-H1, the GB200 R3 refills and the CLA walk-forward passes.
- **This cycle adds 6 research-only screen nominations** (no bets): ER5-04 NHL 1P cheap-NO fade, ER5-06 NFL wind-conditioned receiver prop unders, ER5-08 NCAAB underdog alt-spread cushion, ER5-09 NBA blowout starter/bench NO stacks, ER5-10 Dabble 16-leg same-player dependence slip construction, and ER5-11 MLB F5 / first-inning totals (data-gated design).
- **18 watches** carry forward or downgrade, **42 kills** close or reaffirm closures, and **19 data-gate rows** mark what cannot be tested today.
- **The single best untested real-money lead is NFL `<60m` post-inactives conformal abstention (ER5-07).** It shows F1 +10.79% and F2 +15.30% ROI in the existing reports, but only on **proxy asks**. NFL has no real-ask F3 panel and 0 NFL game rows in `results.jsonl`. Capturing real Kalshi NFL prop asks with quote timestamps is the top data priority.

### Verdict summary

| Verdict | Candidates |
|---|---|
| **NOMINATE: research-only screen** | ER5-04 NHL 1P TOTAL 85–90 YES fade via cheap NO; ER5-06 NFL WR/TE prop UNDER in wind ≥12 mph; ER5-08 NCAAB underdog alt-spread cushion 85–95c; ER5-09 NBA blowout starter/bench NO stacks; ER5-10 Dabble 16-leg same-player dependence slip; ER5-11 MLB F5/1st-inning (design + data gate) |
| **WATCH (carried/under-tested)** | ER5-01 certified NBA 1H TEAMTOTAL cell (forward-shadow only, high FP risk); ER5-02 NBA 1H TEAMTOTAL broad; ER5-03 microband; ER5-04N/ER5-05 boundary near-miss; ER5-07 NFL `<60m` real-ask replication (data gate); ER5-14 residual close-drift (weakened); ER5-15 Q12/Q18 all-UNDER stacks (data gate); ER5-16 same-player points+threes; ER5-17 NCAAB spread×total stacks; ER5-18 NHL blowout stacks; ER5-19 teammate-out cascades; ER5-20 NFL extreme alt totals + weather; ER5-21 Kalshi RFQ combo tax; ER5-52 pair-dependence pricing input |
| **KILL** | ER5-22 NCAAB level bias 85–95c; ER5-23 NHL extreme alt totals/goalie fatigue V2–V5; ER5-24 sharp stale follow on game lines; ER5-25 V11 NCAAB favorite cushion; ER5-26 2H shooting-luck/fatigue fade; ER5-28 PROT slice veto; ER5-29 prop alt-line ladder; ER5-30 attention bias; ER5-31 miss-hazard diversification; ER5-32 settlement-rule asymmetry; ER5-33 TTE drift; ER5-34 combo leg-count filter; ER5-35 conformal abstention; ER5-36 posterior joint selection; ER5-37 NHL SOG overdispersion; ER5-39 goalie-confirmation drift; ER5-40 post-injury return star UNDER; ER5-41 referee crew interactions; ER5-42 travel/tz/altitude; ER5-43 entry timing; ER5-44 injury-news latency; ER5-45 longshot right-tail; ER5-46 Kelly sizing; ER5-47 live pace-shock rule; ER5-49 micro RFQ timing; ER5-50 ML feature refills; ER5-51 live-state refills; plus all prior kills reaffirmed |
| **DATA GATE (no test today)** | ER5-DG1..DG10 and inline gates: NFL real-ask prop panel; same-game/same-player combo RFQ quote panel; NFL/NHL game tickers in settled results; NCAAF real quotes; MLB real-vig props and F5 asks; NHL SOG/saves series; PROT real-ask panel; order-book depth/maker fills; injury timestamps; live in-game quotes |

---

## 2. Evidence state used for this cycle

### 2.1 Baseline and forward tracker

- **Standard:** executable Kalshi side ask + exact taker fee `ceil(0.07*p*(1-p)*100)/100`; fresh games after freeze; game-clustered CIs; one look unless preregistered; multiple-comparison count stated. Dabble break-even is 0.5345 per leg.
- **Edge Scout leaderboard:** Passed OOS **0**, Promising-needs OOS **7** (E7, T10, T18, T20/T21/T22, T28), In test **15**, Failed **15**, Retired **4**.
- **Forward tracker, report 2026-12-30 (graded through Dec 29):** graded **37,827 legs / 1,107 games** (40,055 unique legs logged; 1,692 pending; 536 void/scalar). Hit **83.3%** vs mean ask **84.1%**, hit−ask **−0.9pp** (95% CI [−1.4, −0.3]), EV after fee **−$0.017 per $1-payout contract**, ROI **−2.0%** (`SEED-MIX`).
  - NBA 18,381 legs / 144 games: hit 82.5% vs ask 83.4%, ROI −2.2%.
  - NCAAB 16,403 / 828: hit 84.2% vs ask 85.1%, ROI −1.9%.
  - NHL 3,043 / 135: hit 82.7% vs ask 83.1%, ROI −1.5%.
  - Price bands: 75–80c hit−ask +0.1pp, ROI −1.4%; 85–90c −1.0pp, ROI −2.0%; 90–95c −0.6pp, ROI −1.2%; **95c+ −2.4pp CI [−3.2, −1.7] (REAL negative), ROI −2.7%**. The 95c+ band is a confirmed cost center, not a safe floor.
- **All-time inventory:** 0 certified winners; top red-team rejects are post-hoc price/line survivors from large scans.
- **Recent forward context (already-written reports only):** NCAAB calibration pass 187 shows `cal_gb200` above the 35-book no-vig consensus on 18 of 19 Dec 30 NCAAB legs, median +3.82pp (ratio ~1.039 per leg, about 1.36× ticket overstatement at 8 legs and 1.84× at 16). This is a **deployable-fix candidate, not an edge**.

### 2.2 New studies written since 2026-12-29 15:15 PT

All are data ≤ 2026-12-26 unless the report itself notes a later holdout; none certifies a deployable edge.

| Study | Verdict | Key numbers | Effect on this cycle |
|---|---|---|---|
| **FBQ-FS-20261229-1856-0150** NBA 1Q/1H team totals | **CERTIFIED OOS GATE-PASS CANDIDATE, not deployable** | 1 of 72 formal cells: `NBA 1H TEAMTOTAL 85-90 YES hist1hshare_low` n=89/21 dates/74 games, hit 95.51% vs ask 0.8717, ROI +8.32%, date t 4.05, BH q 0.0223, PROMOTE_OK 8/8. Base MA-01 n=265/24 dates ROI +2.32%, t −0.55. Boundary near-miss mean ROI −1.15% (9/27 positive). Selector folds F1 −2.44%, F2 +0.59%, F3 −5.83%. | **ER5-01 WATCH forward-shadow only; red-team flags in §3.1.** 1Q TEAMTOTAL family absent. |
| **FBQ-FS-20261229-1856-0149** MLB umpire zone vs totals | NO EDGE | 116 formal tests, 0 BH/Holm. | Kills MLB umpire geometry (again). |
| **FBQ-FS-20261229-1735-0123** NCAAB cushions full CBB grading | FAIL | n=285, hit 92.28%, point estimate positive but CI crosses 0; late reversal. | Kills favorite cushion; ER5-25. |
| **FBQ-FS-20261229-1856-0148** NFL late-season rest | NO EDGE | Seed-locked starters lose 35.9pp snap share, but testable prop subset tiny. | Kills locked-seed angle (again). |
| **FBQ-FS-20261229-1942-0152** NCAAF garbage time | INCONCLUSIVE | 2026 only, 336 games. | Data gate ER5-DG4. |
| **FBQ-FS-20261229-1942-0154** cross-book lead-lag | NO EDGE | Sharp does not lead Kalshi game lines; Kalshi leads next book change (p<1e-10); stale sharp follow ROI **−16.94%** (n=276/13 dates); calibration skill +0.10% p 0.65. | **Kills ER4-17 / ER5-24 for game lines.** |
| **FBQ-FS-20261229-1702-0109** longshot right tail | NO EDGE | 61 variants, 267 ledger rows, 0 BH/Holm. | Kills ER5-45. |
| **FBQ-FS-20261229-1702-0113 / 2011-0161** bankroll Kelly | NO EDGE | F3 flat-$1 ROI −8.66% (n=57,416). | Sizing is not a leg edge. |
| **FBQ-FS-20261229-0739-0068 / 1534-0092 / 1715-0116 / 1735-0122** goalie fatigue alt totals V3–V5, b2b unders | NO EDGE | V3 484 tests 0 BH; V5 F3 all-over −19.72% (n=88, 10 games); 0122 650 ledger rows, 0 date BH, 0 Holm. | Kills ER5-23 family. |
| **FBQ-FS-20261229-1633-0107 / 1455-0083** positive-correlation stacks IV–V | NO EDGE | 0/22 primary OOS real-ask winners; 31 new variants none certified. | No Kalshi combo stack claim. |
| **FBQ-FS-20261229-0729-0062 / 1455-0086** near-miss v1/v2 | NO EDGE | F2 all 16 pregame rules negative; 236 tests. | Kills near-miss inversion broadly. |
| **FBQ-FS-20261229-2322-0043 / 1534-0091** game lines v8/v9 | NO EDGE | 0/33 and 0/45 new variants pass. | No game-line alt edge. |
| **FBQ-FS-20261229-2011-0159** prop alt lines | NO EDGE | 170,131 hist rungs/576 dates; F3 15,805 rungs/19 dates; broken ladder V17/V18 NO EDGE; near-miss/inverse negative. | Kills ER5-29 generic prop ladder. |
| **FBQ-FS-20261229-0093/0117/0126/0141/0162** 1Q/1H context variants | WATCH only | Team pace, rest, quote freshness, goalie context, ladder sigma; all no deployable edge; BH hits fragile. | 1Q/1H family retired by hypothesis ledger; only 0150 cell survives. |
| **FBQ-FS-20261229-1455-0084 / 1534-0094** in-game live markets, micro RFQ timing | NO EDGE | No live quotes; timing variants none. | Kills/ gates. |
| **FBQ-AC1229-4** live pace shock | NO EDGE | 150,124 settled legs / 23 dates; entry rule 26,504 (17.7%); ROI −11.11% CI [−15.86, −5.63], p 0.002. | Live entry rule dead for now. |
| **FBQ-AC1230-1** V11 depth+cushion | CANDIDATE / NOT CERTIFIED (KILL) | T75 n=164/117 games/16 dates, hit 96.34% vs ask 90.87%, ROI +5.04% CI [+1.63, +7.94], t 2.92, q 0.0501; late window +0.95% t 0.32; early 85/85 all-hit degenerate; one-rung +4.24% t 1.81; inverse −66.24%. | **KILL ER5-25.** |
| **FBQ-AC1230-2** attention bias NO/under 80–97c | NO EDGE | OOS quintile diff +0.38c, CI [−2.15, +3.68], p 0.84, q 0.84; non-monotone; n=9,881. | KILL ER5-30. |
| **FBQ-AC1230-3** miss-hazard diversification | NO EDGE | 81,181 legs/21 dates; placer_model 25 tickets/15 dates ROI −15.6% CI [−82.9, +61.7]; copula adds nothing. | KILL ER5-31. |
| **FBQ-AC1230-4** settlement-rule asymmetry | NO EDGE | Premise refuted (DNP settles scalar, not NO); 0/16 primary pass; QDTD YES 35–70c n=13 +22.95% CI [−18.91, +32.23], q 0.455. | KILL ER5-32. |
| **DISC-016** TTE calibration drift | NO EDGE | 62,236 rows/15 held-out ET dates; 10–60m NO −0.86pp; post-fee ROI −2.31%; BH q 0.005 negative. | KILL ER5-33. |
| **DISC-017** combo leg-count filter | NO EDGE / INCONCLUSIVE | Strict guard 9 slates vs 30; fold2 +0.28 CI lower 0 p 0.36; capped ROI still deeply negative. | KILL ER5-34. |
| **GH-037** conformal abstention 80–95% | NO EDGE | 46,210 rows/83 dates raw edge −2.64pp CI [−3.12, −2.15]; best selected −2.09pp; 0/78 BH; NCAAB 90%+ hit 90.73% vs ask 92.72% (−2.99pp, n=9,593); NBA 91.09 vs 92.58 (−2.49pp). | **KILL NCAAB level bias / ER5-22.** |
| **GH-038** posterior joint selection k=3–5 | NO EDGE | 29,231 hist tickets/378 dates; F3 3,668/16 dates; clb_top1 hist +1.38pp q 0.174, F3 +0.24pp q 0.96; 0/9 BH; interval coverage 2.3–13.8%; 42.97% point-positive flip at −5bp correlation. | KILL ER5-36; dependence stays a pricing input. |
| **FBQ-966** RFQ correlation tax by leg structure | INCONCLUSIVE | 676 combo tickets; **0 same-player multi-leg**, 5 same-game with complete asks; median h_real 1.3989 cross-game; `posted_mult` median 1.0000 (not a quote). | Data gate ER5-DG5. |
| **FBQ-968** NHL goalie saves + opposing skater SOG | INCONCLUSIVE | 0 goalie-saves rows in odds_hist (SOG 41,796; points 23,032); 0 paired quote dates; positive descriptive dependence. | Data gate ER5-DG6. |
| **FBQ-987** NHL SOG/points overdispersion by role | NO EDGE | Market_p Brier 0.2446 vs heterogeneous NB2 0.2517 (D); no NHL SOG market. | KILL ER5-37. |
| **DREAM-H1** PROT-slice veto/reprice | NO EDGE / INCONCLUSIVE | Test PROT slice −7.55% (n=779) vs all-leg −2.72% (n=3,290); best cell −1.19% CI [−2.57, +0.39]; 11 ET dates. | KILL ER5-28. |
| **GB200-013/014/025/034-R3** refills | NO EDGE | 16 NHL live-state rules 97%+ but no price; 0/27 NHL submarket, 0/76 NFL, 0/204 NCAAF confirmed. | KILL ER5-51; no price claim. |
| **CLA-971 / 972 / 973 / 968** walk-forward passes | No leg-accuracy promotion | Same-team NHL pair corr +0.156 (SE 0.036); 8-leg same-game NHL tickets survive 1.19× product; cross-player inside-game corr 0.011; same-player 0.17; quote-width cost 1.73 log units vs mids. | Supports ER5-10; no new rule. |

### 2.3 Changes to carried ideas

- **ER4-04 (MA-01):** still WATCH; 0150 adds the certified conditional cell (ER5-01) and reproduces the broad cell at +2.32% ROI, t −0.55, not certified.
- **ER4-17 sharp-book lead/lag stale Kalshi:** **KILL for game lines** (0154). Prop-line branch remains data-gated only.
- **ER4-13 residual close-drift:** **downgrade to WATCH-WEAKENED.** The "sharp money leads Kalshi" premise is dead for game lines (0154); early entry is worse than close (FBQ-019: earliest-vs-close fee-ROI delta −0.60pp, CI [−0.87, −0.34], q 0.0001); TTE calibration adds nothing (DISC-016). Only Kalshi self-momentum remains.
- **ER4-01 NCAAB 85–95c level bias:** **KILL** (GH-037 NCAAB 90%+ −2.99pp; 0075/0123 fail; V11 not certified).
- **ER4-06 Q12/Q18 all-UNDER stacks:** **downgrade to WATCH-LOW.** No real combo quote; GH-038 shows credible lower-bound joint selection fails BH and RFQ tax erases lift; FBQ-966 finds 0 same-player real combo fills.
- **ER4-07 same-player points+threes:** WATCH data gate; dependence confirmed but not executable.
- **ER4-02 NCAAB spread×total stacks:** WATCH data gate; RFQ cuts 0.834–0.862 vs ~0.93 break-even; GH-038 RFQ cuts negative.
- **ER4-08 / ER4-09 / ER4-10 / ER4-22 / ER4-23 / ER4-24:** unchanged gates; ER4-23 favorite-cushion branch now KILL (AC1230-1/0123), underdog mirror is the only open piece (ER5-08).
- **ER4-20 2H shooting-luck fade:** **KILL** (FBQ-472/794/858 no edge; FBQ-762 no tz/early edge).
- **ER4-12 `*PROT` 96c+:** still forward-shadow only; PROT real-ask coverage is 4 ET dates (0 PROT rows in `quote_time_log`; 862 rows/7 days in batch19).

---

## 3. Candidate registry

Every row below is also in the ledger. "Inverse" is the opposite side of the same line or rule; all inverse diagnostics are reported with the parent.

### 3.1 Safe floors and high-prob period legs

#### ER5-01 — NBA 1H TEAMTOTAL YES 85–90c, pre-2026 team 1H share low (0150)
- **Mechanism:** teams that historically score a low share of their points in the first half are systematically priced too low on 1H team-total YES at 85–90c; the full-game line anchors the period ladder, leaving the upper half rung cheap.
- **Evidence:** new certified gate-pass cell; numbers in §2.2. Train n=20, threshold 0.5002; folds F1 n=25 ROI +4.50%, F2 n=34 +6.67%, F3 n=30 +13.38%; full sample n=109 ROI +7.35%, t 4.21; inverse ROI −72.92%.
- **Red-team findings from the existing JSON (this cycle):** 11 OOS teams, top-3 net share 49.8%; 7 of 11 teams (WAS, CHI, TOR, HOU, LAC, MIN, GSW) went **100% hit** (56 of 89 legs); leave-one-team-out min ROI +7.73% (t 3.69) and leave-one-date-out min +7.69% (t 3.78) only show no single club/date drives it, not that the effect generalizes. The in-season `roll1hshare_low` cell is n=116/24 dates, ROI +2.77%, t 0.27, q 0.39, folds +7.43% / −1.08% / +2.21%. The pooled logistic coefficient on `hist_1h_share` is +0.387 (z 2.46), opposite in sign to the split, and adding features worsens OOS Brier for 1H TEAMTOTAL (+0.00530). Team-feature persistence is only Spearman 0.406; p_model is essentially the 0.90 train hit rate. **Flag as likely team-identity artifact / false-positive risk HIGH.**
- **Data needed:** forward ET dates after 2026-12-26 with real Kalshi asks (same panel build); team 1H share from seasons ≤ 2025-26 frozen; no refit.
- **Leak-free walk-forward design:** freeze rule and threshold now; one-sided forward-shadow only; report n, dates, hit−ask, post-fee ROI, date- and game-cluster CIs; pre-register BH family of 1 (single cell); no new feature mining on the same panel.
- **Near-miss / inverse:** 85–87c YES calibration tail hit +6.30pp (n=97), but part of hindsight calibration; 85–90 NO inverse −2.78% (broad) / −72.9% (cell); kill inverse. Exact same-ticker inverse pays spread + two fees and is dominated.
- **Verdict: WATCH — forward-shadow only, no deployment, no sizing.**

#### ER5-02 — NBA 1H TEAMTOTAL YES 85–90c broad (MA-01; carried ER4-04)
- **Mechanism:** the 1H team-total ladder is less liquid than the full-game total; the 85–90c YES rungs may carry a small level premium.
- **Evidence:** n=265/24 dates/147 games, ask 0.8714, hit 90.19%, hit−ask +3.05pp, ROI +2.32%, date t −0.55, BH q 0.96; inverse NO −2.78% (n=264). Not significant after multiplicity.
- **Data / design:** same forward panel; freeze one cell; 15+ new ET dates; one look; BH family size stated; no maker claim.
- **Near-miss / inverse:** 85–87c +6.13% ROI, 87–90c +0.19%; NO negative. Treat 85–87 as diagnostic, not a new cell.
- **FP risk:** medium-high (single 49-date window, 0 BH over 63 variants).
- **Verdict: WATCH.**

#### ER5-03 — NBA 1H TEAMTOTAL 85–87c calibration tail
- **Mechanism:** price-band level premium concentrated at the low end of the 85–90c band.
- **Evidence:** n=97, hit 91.75% vs mean 0.855, ROI +6.13% in 0150 calibration table; not a formal certified cell.
- **Data / design:** must be preregistered as one cell on new dates; do not select post hoc from calibration bins.
- **Near-miss / inverse:** 87–90c +1.17pp; NO 85–87c −2.01%.
- **FP risk:** high (band mining).
- **Verdict: WATCH-LOW diagnostic.**

#### ER5-04 — NHL 1P TOTAL 85–90c YES fade via cheap NO (new)
- **Mechanism:** 1P totals have high scoring variance relative to a full-game total; the top of the 1P ladder (85–90c YES) may be overpriced, so the cheap NO (roughly 12–17c at the bid) can carry positive expectation even after fee. Same-ticker inverse is not a two-way mispricing; this is a one-way fade of an overpriced high-prob side.
- **Evidence:** 0150 baseline row: NHL 1P TOTAL 85–90 YES n=118/23 dates, mean ask 0.859, hit 80.51%, hit−ask −5.35pp, ROI −7.31%, t −1.16; exact-inverse NO ROI +13.30% (inverse hit 0.1949). The 80–85c YES boundary cell is n=58/20 dates, hit 91.38% vs 0.833, ROI +8.21% (t 0.79) — hindsight grid only.
- **Data needed:** frozen period panel `strategy_lab/leg_selection_grid_data/periods/snapshots.json` + `mk_*.json` (real bids/asks; already local); new ET dates after 2026-12-26 for shadow.
- **Leak-free walk-forward design:** pre-register exactly 3 cells (1P TOTAL NO bid 12–17c; 1P TOTAL 80–85 YES; 1P TOTAL 85–90 YES parent) on the 23 existing dates as a frozen walk-forward fold (thresholds fixed before scoring), then forward shadow; require n≥50, ≥15 dates, post-fee ROI > 0 with date-cluster t≥3 and BH q≤0.05 over the 3-cell family; exact fee on NO at the ask for NO side (`1-bid` is not the executable ask — use the actual NO ask).
- **Near-miss / inverse:** 80–85 YES +8.21% (hindsight, weak t) is the near-miss; the 85–90 YES is the overpriced parent.
- **FP risk:** high (1 season, weak t, small-N; buying NO at the bid is not executable — must use real NO ask).
- **Verdict: NOMINATE — research-only screen.**

#### ER5-05 — NBA 1H TOTAL 90–92c / 1H TEAMTOTAL 92–95c YES boundary near-miss
- **Mechanism:** boundary near-miss rungs just above the certified band may inherit the same level premium.
- **Evidence:** 0150 boundary grid: 1H TOTAL 90–92 YES n=90/21 dates ROI +3.17% (t −0.06); 1H TEAMTOTAL 92–95 YES n=99/20 dates ROI +2.28% (t +0.37); all-27 boundary mean ROI −1.15%; strict train-only selector F1 −2.44%, F2 +0.59%, F3 −5.83%.
- **Data / design:** if tested, must be frozen on new ET dates, no re-scan of the grid; include as 2 pre-registered cells in the ER5-01 forward family.
- **Near-miss / inverse:** exact inverse NO −44% to −56%; kill.
- **FP risk:** high (hindsight selection).
- **Verdict: WATCH-LOW.**

### 3.2 Protected props, dependence, late news

#### ER5-06 — NFL WR/TE receptions or receiving-yards UNDER / alt-under in wind ≥12 mph or cold (new)
- **Mechanism:** wind and cold reduce passing efficiency and deep-ball accuracy. Game totals move with weather, but player prop lines may adjust more slowly. Under / alt-under is the win-probability side.
- **Evidence:** FBQ-311 wind ≥12 subset (proxy ask, F1) n=137, ROI +25.86% CI [+9.27, +41.25], q 0.0067; WR slice +26.05% (n=211); FBQ-799 found game-level weather alt totals INCONCLUSIVE (weather already in closing totals); FBQ-0159 tested generic alt lines NO EDGE but without weather conditioning. Weather fields exist locally (`data/raw/nfl_games.csv`: roof/temp/wind; precipitation absent). F3 carries `KXNFLRECYDS` prop quotes (seen in GB200-025-R3).
- **Data needed:** historical real-vig NFL prop lines + weather (2023–2025) and Dec-2026 F3 real Kalshi NFL prop quotes with quote timestamps; strictly pregame weather/venue; ET slate date conversion.
- **Leak-free walk-forward design:** pre-register one cell (WR/TE receptions or rec_yds UNDER when kickoff wind ≥12 mph or temp ≤25°F outdoors) plus alt-under near rung; train ≤2024-25, test 2025-26, then forward F3; require n≥50, ≥15 ET dates, exact fee, date/game CIs, BH across the small family (weather thresholds 10/12/15 and under vs alt — count all); do not use post-tip weather updates.
- **Near-miss / inverse:** calm/dome OVER is the mirror (report separately, not a claim); alt-under one rung below main is the near-miss.
- **FP risk:** high (weather is public and partly priced; Dec-2026 F3 may not reach 15 dates).
- **Verdict: NOMINATE — research-only screen (fail-closed if coverage gate fails).**

#### ER5-07 — NFL `<60m` pre-kickoff post-inactives conformal abstain: real-ask replication
- **Mechanism:** after official inactives (~90 min pre-kickoff), late lineup/injury information is not fully in Kalshi prop quotes. The original studies show a selected subset with ask-gap cushion 20–44c.
- **Evidence:** FBQ-296/311/313: F1 n=811, ROI +10.79% CI [+2.25, +19.39], q 0.011; F2 n=838, ROI +15.30% CI [+6.85, +23.77], q 0.004; NO side +20.07% (n=392) vs YES +1.65% (n=419); wind ≥12 subset +25.86%. **All on proxy asks** (consensus no-vig + recorded markup). PAPER_TEST_READY audit: untestable on real asks with current data.
- **Data needed:** real Kalshi NFL prop asks with quote timestamps inside the `<60m` window and official inactives timestamps; 15+ ET dates; historical real-vig props remain the training base.
- **Leak-free walk-forward design:** freeze the FBQ-296 selector and threshold; score only real asks at the last pre-tip quote before kickoff; exact fee; one look; BH; require date/game-clustered lower CI > 0; no maker ROI claim without running `maker_fill_simulator.py` on `fbq404_work/shadow_sim.parquet`.
- **Near-miss / inverse:** YES side is the weak mirror (+1.65% proxy, CI crosses 0) — do not trade it; near-miss = `<90m` vs `<60m` window.
- **FP risk:** medium (proxy ask assumptions drove the result; real asks may erase it, as happened with FBQ-188).
- **Verdict: WATCH — top data-capture priority; not an edge on current evidence.**

#### ER5-08 — NCAAB underdog alt-spread cushion YES 85–95c (mirror of V11; new)
- **Mechanism:** large-spread college games produce garbage-time cover dynamics; the underdog plus a large cushion may be underpriced at the top of the ladder. This is the mirror of the favorite-cushion family that just failed certification.
- **Evidence:** favorite V11 fails certification (AC1230-1); the underdog mirror had 0 qualifying rows after the main-line ≥21 filter, so it is untested at scale. W1-D27 underdog cushions in NBA/NFL at 85–90c are negative (NBA n=186 ROI −1.8%; NFL n=46 +1.5% train −12.7%). FBQ-FS-20261229-1735-0123 built full CBB grading covering 97.2% of NCAAB spread rows.
- **Data needed:** NCAAB real-ask alt-spread panel (CBB grading) with main line, rung, side, ask; ET dates; Nov 28–29 excluded.
- **Leak-free walk-forward design:** pre-register one cell: underdog cushion ≥10.5 points, YES ask 85–95c; chronological date folds; require n≥50, ≥15 dates, date t≥3, BH q≤0.05, and a late-window check; mirror favorite V11 logged as killed.
- **Near-miss / inverse:** favorite cushion parent (killed); adjacent cushion rung.
- **FP risk:** high (the sibling failed; price-band edge is saturated).
- **Verdict: NOMINATE — research-only screen.**

#### ER5-09 — NBA blowout starter/bench NO stacks (carried ER4-08; still untested)
- **Mechanism:** in games with |spread| ≥ 9.5, starters on both teams lose minutes in the fourth quarter, raising the joint hit rate of starter-NO and bench-YES prop legs.
- **Evidence:** FBQ-334 no structured verdict; no study since; F3 NBA prop real asks exist (15+ dates); combo/RFQ tax is the binding constraint (FBQ-966 h_real median 1.3989 cross-game; GH-038 RFQ cuts negative).
- **Data needed:** F3 NBA prop real asks, spread, player roles/minutes priors, and executable combo quote (Kalshi RFQ fill or Dabble fixed-payout slip).
- **Leak-free walk-forward design:** freeze role definitions from strictly prior games; pre-register one stack cell; estimate joint hit on train dates using only prior outcomes; test on later dates; evaluate at real combo asks/fills, not product of asks; BH over cells; report inverse.
- **Near-miss / inverse:** starter-OVER / bench-NO mirror; adjacent spread threshold 7.5/11.5.
- **FP risk:** high without a real combo quote; medium if Dabble slip-level.
- **Verdict: NOMINATE — research-only screen.**

#### ER5-10 — Dabble 16-leg slip construction from positive-dependence leg pairs (new)
- **Mechanism:** the Dabble 16-leg payout is fixed by the slip multiplier, not by a product of per-leg prices. Positive dependence between same-player same-direction props (or same-team legs) raises P(all 16 hit) above the product of marginals. This is the one repeatable dependence signal in the repo, and it may be monetizable on Dabble slips without a Kalshi combo quote.
- **Evidence:** same-player pts+3PM OO lift 1.559/1.577/1.386 and UU 1.437/1.464/1.224 (0073); GH-038 same-player correlations NBA +0.26, NFL +0.52–0.59, NHL +0.17–0.20; CLA-971 NHL same-team pair corr +0.156 (SE 0.036), 8-leg same-game NHL tickets survive 1.19× product; CLA-972 same-player/same-series pairs 0.17 (SE 0.03) vs cross-player inside-game 0.011. All-time final 16-leg slips: 1 of 61 at 16/16, avg 10.82 hits/16, leg hit 662/971 = 68.2%.
- **Data needed:** historical real-vig leg marginals and outcomes for 2023–2025 + Dec-2026 real boards; Dabble payout table (`dabble_payouts.py`) and actual slip rules; correlation estimates from strictly earlier dates.
- **Leak-free walk-forward design:** fit pair correlations and slip hit model on seasons ≤ 2024-25; freeze selection rule (replace the weakest marginal leg with a positive-dependence partner, or reorder pairs); test on 2025-26 and Dec-2026; compare all-16 hit and expected dollars per $1 stake against a marginal-matched independence slip of the same 16 legs; date-cluster CI; pre-register the number of pair families; no leg-price or EDGE claim.
- **Near-miss / inverse:** negative-dependence pairs (same-player mixed OU/UO, opposing team totals) lower joint hit — avoid; report as mirror. Near-miss = slip with 15/16 hits.
- **FP risk:** medium-high (payout table and leg-availability constraints; correlation estimates noisy; selection on marginals can dominate).
- **Verdict: NOMINATE — research-only slip screen.**

#### ER5-11 — MLB F5 / first-inning totals and team totals (new, data-gated)
- **Mechanism:** F5 totals have high variance relative to price; top-of-order handedness, starter first-time-through-lineup ERA, and park/weather can shift F5 scoring without moving the full-game line equally. Umpire geometry is dead (0149), so the open branch is starter/order context.
- **Evidence:** no F5/1st-inning real-ask panel locally; MLB has no real-vig prop panel (FBQ-962) and PBP coverage only 2 days in prior studies; season is over.
- **Data needed:** multi-season real-vig F5/1st-inning lines (historical) + real Kalshi MLB F5 quotes on 15+ ET dates when the season resumes; starter handedness and lineup order from prior-only data.
- **Leak-free walk-forward design:** train 2023–2024, test 2025; freeze one high-prob UNDER cell and one OVER cell; exact fee; then forward shadow; BH over the small family; ET dates; no in-game data.
- **Near-miss / inverse:** over side is the mirror; near-miss = adjacent F5 rung.
- **FP risk:** high (likely already priced; data absent).
- **Verdict: NOMINATE design + DATA GATE.**

#### ER5-12 — NCAAF bowl season totals/team totals/underdog cushions (new, forward capture only)
- **Mechanism:** bowl opt-outs, transfer-portal absences, motivation and weather can move totals and spreads after markets open; late information may lag.
- **Evidence:** `quote_time_log` and `results.jsonl` have 0 NCAAF rows; local NCAAF data cover 2026 only (336 games); FBQ-FS-20261229-1942-0152 INCONCLUSIVE; GB200-034-R3 0/204.
- **Data needed:** real Kalshi NCAAF quotes with timestamps and outcomes for Dec-2026 bowls onward; multi-season historical book lines for base rates (not present locally).
- **Leak-free walk-forward design:** forward-capture only; pre-register 3 cells (bowl total UNDER, underdog + cushion YES, team-total UNDER at 85–95c) before kickoff; score when 15+ ET dates exist; BH; report inverse.
- **Near-miss / inverse:** over / favorite side; adjacent rung.
- **FP risk:** very high on small bowl samples.
- **Verdict: DATA GATE / forward capture only.**

### 3.3 Dependence, winning-side stacks and pricing inputs (watches)

#### ER5-14 — Residual close-drift selection (`close_mid − entry_mid`)
- **Mechanism:** if pregame features predict logit(close) − logit(entry), legs with positive expected drift are under-priced at entry.
- **Evidence:** untested directly after FBQ-AC1229-2 calibration-only result. FBQ-0154 shows Kalshi leads books and sharp does not lead Kalshi game lines (stale sharp follow −16.94%); FBQ-019 shows earliest entry is worse than close (delta −0.60pp, q 0.0001); DISC-016 TTE adds nothing.
- **Data needed:** pregame features + quote-time log entry/close mids (pre-tip only), ET dates, outcomes.
- **Leak-free walk-forward design:** target `logit(close_mid) − logit(entry_mid)`; train on strictly earlier ET dates (expanding folds); trade only when expected drift > spread + fee; evaluate net ROI and hit−ask; BH; mirror = fade negative drift.
- **Near-miss / inverse:** near-miss = drift just below fee threshold; inverse = NO side on negative drift.
- **FP risk:** high (close is efficient; 271-test parent).
- **Verdict: WATCH-WEAKENED.**

#### ER5-15 — Q12/Q18 same-player all-UNDER k=3–4 stacks
- **Mechanism:** same-player multi-stat unders co-hit above product (negative outcome dependence in unders).
- **Evidence:** F3 product-of-asks ROI +83.03%/+156.62%, lift 1.904/2.722 (t 2.59/1.38); GH-038 `clb_top1` historical +1.38pp nominal (q 0.174), F3 +0.24pp (q 0.96), 0/9 BH; RFQ cuts −0.68 to −2.23pp; FBQ-966 0 same-player real combo fills.
- **Data / design:** requires real same-game combo quote; otherwise no claim. Test as pricing input only.
- **Near-miss / inverse:** Q11/Q17 all-OVER lift fails t≥3; mixed pairs below product (kill as mirror).
- **Verdict: WATCH-LOW data gate.**

#### ER5-16 — Same-player NBA points+threes joint OO/UU
- **Mechanism / evidence:** positive dependence repeatedly confirmed (17,045 hist pairs; 1,276 F3 pairs/18 dates; OO lift 1.559/1.577/1.386; UU 1.437/1.464/1.224); no real quote.
- **Design:** if a real RFQ/slip quote exists, compare joint hit at the quoted combo price against the implied product; BH over pair families; mirror mixed OU/UO negative.
- **Verdict: WATCH data gate.**

#### ER5-17 — NCAAB same-game spread×total stacks
- **Mechanism:** favorite cover + over (or dog + under) same-game correlation lifts joint hit above product.
- **Evidence:** F3 NCAAB game-line panel 20 ET dates; RFQ haircut 0.834–0.862 vs ~0.93 break-even; GH-038 RFQ negative.
- **Design:** real combo quote required; joint-lift test only until then; report both directions.
- **Verdict: WATCH data gate.**

#### ER5-18 — NHL blowout same-team NO stacks
- **Mechanism:** blowout games reduce star minutes; same-team NO props co-hit above product.
- **Evidence:** F3 `KXNHLPTS` settled dates below 15; no Kalshi SOG/saves series; FBQ-968 0 saves markets; FBQ-987 no SOG market.
- **Verdict: DATA GATE.**

#### ER5-19 — Teammate-out cascades
- **Mechanism:** teammate absence shifts usage/assists to rotation players; returning players fade.
- **Evidence:** injury timestamps not assembled; FBQ-551 post-injury return star UNDER / bench YES NO EDGE (F3 star-return rows 43, bench-return 28).
- **Design:** pre-register one cell from official pre-tip designations; 15+ dates; mirror returning-teammate fade.
- **Verdict: DATA GATE.**

#### ER5-20 — NFL extreme alt totals + weather
- **Mechanism:** weather-driven low totals; extreme alt rungs.
- **Evidence:** FBQ-799 INCONCLUSIVE (real-vig alt ladder 2024-09..2026-12-15; weather embedded in close; no precipitation); results.jsonl has 0 NFL game tickers; FBQ-958 same gap.
- **Design:** needs real Kalshi NFL totals/spreads in settled results; freeze one cell; mirror over; fail-closed.
- **Verdict: WATCH data gate.**

#### ER5-21 — Kalshi RFQ realized correlation tax
- **Mechanism:** realized combo fill price vs product of leg asks reveals the combo tax; structure classes may differ.
- **Evidence:** FBQ-966: 676 combo tickets; 0 same-player multi-leg; 5 same-game with complete asks; median h_real 1.3989 cross-game; `posted_mult` median 1.0000 (n=388). Not a quote.
- **Verdict: WATCH data gate; product-of-asks/synthetic combo price banned.**

### 3.4 Execution and data gates

#### ER5-13 — Maker-bid harvest on the ER5-01 cell (required test only, no claim)
- **Mechanism:** resting a bid instead of taking the ask saves the spread/fee, but fills are adversely selected.
- **Evidence / rule:** CoS-064 mandates `research/freebuff_runs/maker_fill_simulator.py` against `fbq404_work/shadow_sim.parquet` (raw `shadow_quotes.db` offloaded; not available). Fill-conditional adverse selection benchmark −0.81pp to −2.19pp. No maker ROI/EDGE claim is made here.
- **Design:** only after forward taker shadow confirms; simulate fill-conditional `E[y | ask crosses bid pre-tip]`, strict `min ask <= L` at bid and bid+1c; report both fill rules and fee schedules.
- **Verdict: REQUIRED TEST — no claim.**

#### ER5-DG1..DG10 — Data gates
1. **DG1:** `KXNBA1QTEAMTOTAL` family absent (0 rows; `KXNBA1HTEAMTOTAL` 7,179). 1Q team totals cannot be tested; 1Q TOTAL only proxy.
2. **DG2:** NFL real-ask F3 period/forward panel and game tickers (0 NFL game tickers in results.jsonl; 0 real-ask NFL prop panel). Top capture priority with post-inactives timestamps.
3. **DG3:** MLB real-vig prop panel and F5/1st-inning real asks. MLB arms blocked.
4. **DG4:** NCAAF real quotes and multi-season data (0 rows; 2026 only).
5. **DG5:** Real same-game/same-player combo RFQ quote panel (0 same-player multi-leg fills; 5 same-game fills; RFQ cuts 0.834–0.862).
6. **DG6:** NHL SOG/goalie-saves/prop series coverage (F3 `KXNHLPTS` only; 0 saves rows).
7. **DG7:** PROT series real-ask/outcome panel (0 PROT rows in `quote_time_log`; 862 rows/7 days batch19; 4 ET dates local).
8. **DG8:** Order-book depth/size and maker fill panel (no depth on disk; shadow_quotes unavailable; `shadow_sim.parquet` only).
9. **DG9:** Injury designations with pre-tip timestamps (archives exist; 15 dates not assembled).
10. **DG10:** Live in-game quote/states panel (pregame-only quotes; live states outcome-only).

---

## 4. Multiple-testing ledger

- File: `research/freebuff_runs/00_LLMR_edge_research_20261230_1515_variant_ledger.csv`, **93 rows**: 42 KILL-family, 19 DATA_GATE, 18 WATCH*, 6 NOMINATE, 6 MIRROR, 1 REQUIRED_TEST, 1 BANNED. Every parent has a mirror row or an explicit "not separately tested" flag where no mirror exists.
- **No new hypothesis p-values were generated this cycle.** The only new computation is the red-team read of the existing FBQ-FS-20261229-1856-0150 JSON (team/date/game leave-outs, fold ROIs, rolling-feature cell).
- **Family sizes for any future test:** ER5-01 forward shadow = 1 pre-registered cell, no refit, one look; ER5-04 = 3 frozen cells (NO 12–17c, YES 80–85c, YES 85–90c parent); ER5-06 = 6 cells (3 wind thresholds × main/alt-under) plus calm mirror reported separately; ER5-08 = 1 cell + killed favorite parent; ER5-09 = 1 stack cell + mirror; ER5-10 = pre-register pair families (≤6: same-player pts/tpm, same-team NHL, same-team NBA, cross-player same-game, total/team-total); ER5-07 = frozen FBQ-296 selector, 1 look.
- Promotion bar (unchanged): real executable ask + exact taker fee; fresh games after freeze; n≥50 and ≥15 ET dates; date- and game-clustered CIs; BH/Holm q≤0.05; positive point estimate in late folds; no maker claim without the FBQ-400 simulator; nothing live without Blaine's explicit yes.

---

## 5. Measured progress toward the target (plain numbers)

- **Target:** 75%+ main-line accuracy, then near-perfect alt lines.
- **Placed Kalshi leg pool (forward tracker 2026-12-30):** raw hit **83.3%** vs mean ask **84.1%** → hit−ask **−0.9pp**, ROI **−2.0%**. Raw accuracy is above 75%, but the price still wins. The gap to target is price outperformance, not more raw hit rate.
- **Dabble 16-leg slips (all-time final, from the already-written 2026-12-26 autopsy):** 1 of 61 slips at 16/16; average 10.82 hits per 16; leg hit **662/971 = 68.2%**. Nov 28–Dec 25 unique final legs: **247/380 = 65.0%**. The 75% leg target is not met on slips.
- **Near-perfect alt lines:** 95c+ band 6,649 legs / 1,044 games, hit 94.7% vs ask 97.1%, hit−ask **−2.4pp** (CI [−3.2, −1.7], REAL negative), ROI **−2.7%**. That band remains a cost center.
- **Biggest measured leak:** NCAAB calibration is above sharp consensus on 18/19 legs (median +3.82pp, ~1.039× per leg). Fixing calibration improves ticket EV; it is not an edge.
- **Only repeatable positive lift:** same-player/same-team dependence (NBA +0.26, NFL +0.52–0.59, NHL +0.17–0.20; NHL same-team pair +0.156). It has no executable Kalshi combo quote today; ER5-10 is the first slip-level test design for it.

---

## 6. Hard-rule compliance and files

- No SQLite opened; only derived parquet/JSON/markdown/CSV read.
- No bets, orders, RFQs, Dabble slips, trading APIs, external messages, live-model or recorder edits, process changes, port 8787 access, credential reads, git commits or pushes.
- ET dates are taken from existing panels/reports; no raw UTC `[:10]` slicing was done this cycle.
- No synthetic-ask ROI claim; `translated_main_fair` not used; no maker-priced claim; FBQ-400 simulator listed as required if a maker test is ever run.
- No prediction dumps created; no existing study report or JSON was overwritten; target report path was untracked before write.
- Files written this cycle:
  - `research/ops/llm_routine_dispatcher/reports/00_LLMR-edge_research-20261230-1515.md` (this report)
  - `research/freebuff_runs/00_LLMR_edge_research_20261230_1515_variant_ledger.csv` (93-row ledger)
