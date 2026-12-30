# Edge Research Cycle — 2026-12-29 1515 PT

**Lane:** Freebuff research routine (paused-routine offload)  
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB; full game and 1Q/1H/1P period markets  
**Data cutoff:** all cited evaluation evidence is dated **on or before 2026-12-26**; later dates are post-cutoff context only and are not used as evaluation data  
**Mode:** research and analysis only. No bets, no RFQs, no live-model edits, no recorder or process changes, no SQLite opened, no credentials read, no git commit or push.  
**Rules in play:** Protected Picks stay on for Kalshi parlays; Dabble slips are exactly 16 legs; stakes in dollars; nothing goes live without Blaine's explicit yes.  
**Companion ledger:** `research/freebuff_runs/00_LLMR_edge_research_20261229_1515_variant_ledger.csv` — every variant considered in this cycle, including mirrors and data gates.

---

## 1. Bottom line

**No new candidate earns promotion or an `EDGE=True` label from this cycle.**

- The evidence base still has **0 theories that passed OOS** (Edge Scout leaderboard; Dec 26 refresh found no pass). The all-time audit has **0 certified winners** (2,546 records; 1,733 dead ends; 813 untested).
- **New studies since the 0615 cycle all close out negative or calibration-only.** Across the 20+ studies written between 07:30 and 15:20 PT today, every one of the following is **NO EDGE / FAIL / INCONCLUSIVE**: FBQ-958 (Skellam alt spreads), FBQ-960 (coach rotation), FBQ-959 (live exit hazard), FBQ-957 (NHL linemate zeros), FBQ-963 (NHL physicality), FBQ-956 (NHL PP-promotion unders), FBQ-954 (sequence MLP / quantile GBDT), FBQ-951 (NFL neutral-site/rest), FBQ-962 (hidden luck), FBQ-965 (BH survivors refit), FBQ-AC1229-2 (close distillation: calibration fix only), GH-035 (EdgeForager: calibration fix only, 0 edge rows), FBQ-FS-20261229-1353-0073/0075/0076/0077/0068/0062/0066, clone real cash-out. **0 of them produce a certified per-leg edge.**
- **One carried nomination is downgraded to KILL:** the "drop the maximum model-gap leg" guardrail (ER3-02). SLQ-090 (12:10 PT) replicated the F3 rank test and found the **opposite sign** (rank-1 hit−ask **+4.09pp**, CI [-4.45, +13.58]; drop-max and drop-min arms both negative). The original FBQ-AC1228-7 game/date CIs already crossed zero. Treat as not replicated.
- **One carried watch remains open:** NBA 1H TEAMTOTAL YES 85–90c (MA-01) and the two adjacent bands (85–87c, 93–95c) stay **WATCH forward-shadow only**; all period scans are from one Dec-2026 window with 0 BH hits.
- **The single strongest new research lead is still the same-player dependence family** (Q12/Q18 all-UNDER stacks and points+threes joint OOS). It is a **pricing input**, not a tradeable edge, until a real same-game combo/RFQ quote panel exists. 0073 confirms positive dependence in every fold and adds conditional tests (70 recalibration models + 48 stratified cells, 175 ledger rows); no real quote, no ROI claim.
- This cycle **nominates 8 research-only screens** (no bets), **watches 9** carried/under-tested items, **kills 14** candidates or carried claims on new or existing evidence, and records **13 data gates**.

### Verdict summary

| Verdict | Candidates |
|---|---|
| **NOMINATE: research-only screen (no bets)** | ER4-01 NCAAB high-prob YES-side level bias 85–95c; ER4-02 NCAAB same-game spread×total corr stacks (data blocked); ER4-03 early-period variance scaling (NBA/NHL); ER4-06 Q12/Q18 same-player all-UNDER real-quote audit; ER4-08 NBA blowout starter/bench NO stacks; ER4-13 residual close-drift selection; ER4-18 NCAAB Kalshi-vs-sharp steam; ER4-20 2H shooting-luck fade; ER4-21 parlay-kill tail-miss calibration |
| **WATCH (carried/under-tested, no new claim)** | ER4-04 NBA 1H TEAMTOTAL YES 85–90c; ER4-07 same-player pts+3PM joint; ER4-09 NHL blowout same-team NO stacks; ER4-10 teammate-out cascades; ER4-12 `*PROT` 96c+; ER4-17 sharp-book lead/lag stale Kalshi; ER4-22 NFL extreme alt totals + weather; ER4-23 NCAAB extreme alt + tempo; ER4-24 NHL extreme alt totals 85–95c |
| **KILL** | ER4-11 NCAAF bowl roster shocks (data); ER4-14 max-gap drop guardrail (not replicated); ER4-15 EdgeForager evidence-gated gate (0 edge rows; small-n noise); ER4-16 near-miss line inversion next-game (both directions negative); ER4-19 broad 0.75–0.95 pocket scan; ER4-25 MLB umpire geometry (0077); plus all 20+ new NO EDGE studies in §2.2 |
| **DATA GATE (no test possible today)** | ER4-05 NFL/NCAAB/MLB period/F5 real-ask panel; ER4-11 NCAAF; ER4-25 MLB F5/totals+ABS; ER4-26 NCAAB prop ceilings; ER4-27 live Q3/Q4 blowout; ER4-28 two-stage rollover; ER4-29 MLB umpire skill |

**One-line mechanism read:** every new NO EDGE study tested a real mechanism (luck regression, rotation microstructure, physicality, linemate changes, alt-spread cushions, close-drift calibration) and the market price plus exact fee absorbed it. The only repeatable dependence signal is same-player multi-stat correlation; it has high lift but no executable combo quote. No safe floor, protected prop, winning-side alternate, or extreme tail total beats the executable Kalshi ask after fee on certified evidence as of 2026-12-26.

---

## 2. Evidence state used for this cycle

### 2.1 Leaderboard and forward baseline

- **Standard:** executable Kalshi side ask + exact taker fee `ceil(0.07*p*(1-p)*100)/100` (or Dabble 0.5345 per-leg break-even); fresh games after freeze; game-clustered CIs; one look unless preregistered; multiple-comparison count stated.
- **Passed OOS:** 0. **Promising-needs OOS:** 7 (E7, T10, T18, T20/T21/T22, T28). **In test:** 15. **Failed:** 15. **Retired:** 4.
- **Forward tracker (read-only baseline, 2026-12-29 report, graded through 2026-12-28):** all graded legs n=35,120 / 1,027 games, hit 83.3% vs mean ask 84.1%, hit−ask −0.9pp, EV after fee −$0.017/contract, ROI **−2.0%** (`SEED-MIX`). Every market and price band is negative or flat; 95c+ is the worst band (−2.8%, hit−ask −2.5pp, CI [-3.3, -1.7]); 75–80c is the least negative (−1.0%, hit−ask +0.4pp, CI [-0.8, +1.7]). Treat 95c+ as a confirmed negative cost center, not a safe floor.
- **Broad 85–95c baseline (W6-D27, Dec 3–26, 23 ET dates):** all-sport 85–90c ROI **−1.61%** (date t=−2.82); 90–95c ROI **−2.53%** (date t=−6.05, BH q≤0.05 negative).
- **All-time audit (inventory, updated this cycle):** 0 certified winners; top red-team rejects are post-hoc price/line survivors from large scans (see §6).

### 2.2 New findings written since the 0615 cycle (all data ≤ 2026-12-26 unless noted)

| Study (time PT today) | Verdict | Key numbers | Effect on this cycle |
|---|---|---|---|
| **FBQ-AC1229-2** close-distilled leg model (15:05) | **DEPLOYABLE FIX (calibration only) / NO EDGE** | Kalshi holdout n=6,491: `D_close_cal` Brier .1650 vs entry_mid .1651 (ΔBrier −0.00006, p=.555); beats raw model_p (ΔBrier −0.01129, q<.0005) but only ties mid. Gates: D_close_cal selects 0/1,703 YES 35–70c; raw model_p gate ROI −2.70%; maker sim negative (shadow L_bid −0.97%, own L_bid −2.48%); 271 tests. | **ER4-13 NOMINATE residual close-drift branch** (target close_mid − entry_mid). Calibration fix is deployable but not an edge. |
| **GH-035** EdgeForager evidence-gated verification (15:18) | **DEPLOYABLE FIX / 0 edge rows** | 0 EGV rows clear any gate; reviewer_only (Kalshi T-60 fold) n=40 ROI **+34.18%** CI [9.85, 112.17] q=1.0; egv_q90 n=19 ROI +63.93% CI [-70, 305] q=1.0; analyst_only F3 −19.51% CI [-26.78, -12.47]; 38 primary/secondary tests. | **ER4-15 KILL as edge**; small-n false-positive flag. |
| **FBQ-962** hidden luck vs opportunity quality (15:11) | **NO EDGE** | 73 cells, BH 0/Holm 0; NBA pooled Brier Δ−0.00025 (game CI [-0.00044, -0.00007], p=.013) but q=.068; all 9 F3 ROI cells negative; MLB arm INCONCLUSIVE (no real-vig MLB prop prices, PBP 2 days). | Kills conversion-luck fade as a leg edge; MLB data gate persists. |
| **FBQ-958** Skellam/bivariate alt-spread cushions (14:54) | **NO EDGE** | Family 180 tests; 0 edge cells; models lose to B1 consensus; canonical F3 Kalshi execution check INCONCLUSIVE (`results.jsonl` has 0 NFL/NHL game-market tickers). | Kills NFL/NHL/NBA alt-spread cushion family. |
| **FBQ-960** NBA coach rotation microstructure (14:36) | **NO EDGE** | 1,185 formal tests; BH 0/Holm 0; F3 coverage gate False (14 ET dates < 15). | Kills first-substitution/inheritance props. |
| **FBQ-959** NBA live competing-risk exit hazard (13:31) | **NO EDGE** | 102 tests; BH 77 beneficial but Holm 0; no live in-game quotes local (pregame only). | Live/exit models are structurally unavailable today (ER4-27 data gate). |
| **FBQ-957** NHL linemate absence ZIP (13:30) | **NO EDGE** | Primary diff zero-resid −0.0068 (CI [-0.0232, +0.0104]); 16 features + 8 ROI ledger; F3 KXNHLPTS dates below gate. | Kills linemate-change zeros; supports ER4-09/24 data gate. |
| **FBQ-963** NHL physicality/OT recovery (13:11) | **INCONCLUSIVE** | 132 tests, BH 0/Holm 0; per-player hits/blocks PBP only 2 dates / 21 games; KXNHLPTS 11 settled dates < 15. | Data gate; no claim. |
| **FBQ-956** NHL PP-promotion unders hierarchical EB (12:23) | **NO EDGE** | 124 ledger rows; min BH q=.785; fold-positive 2/3 but ROI gate False. | Kills PP-promotion fade. |
| **FBQ-954** sequence MLP vs quantile GBDT (12:38) | **NO EDGE** | 521 tests, beneficial BH 14 / Holm 4, but no family cell beats mid on both metrics and no fee-adjusted ROI edge; one historical seq-MLP cell (points 2024-25 dBrier −0.00574) only. | Model-class upgrade does not beat mid (ER3-03 unaffected). |
| **FBQ-951** NFL neutral-site/rest script drift (12:42) | **NO EDGE** | n_bets 44 / 29 dates ROI **−32.57%** CI [-57.76, -9.73]; all FE candidate p ≥ .993. | Kills neutral-site/short-week script. |
| **FBQ-965** BH-survivors independent refit (15:05) | **NO EDGE** | 76 new tests; frozen prior flips parent +22.69% to **−28.40%**; cumulative 562 tests / 44 BH / 0 Holm. | Kills FBQ-921 BH cells as short-window artifact. |
| **FBQ-FS-20261229-1353-0073** same-player pts+3PM joint overs (14:30) | **POSITIVE DEPENDENCE CONFIRMED; no tradeable claim** | Replicates 17,045 hist pairs and 1,276 F3 pairs / 18 dates; OO lift 1.559 / 1.577 / 1.386; UU 1.437 / 1.464 / 1.224; mixed OU/UO below product; 70 recalibration + 48 stratified cells, 175 ledger rows. | **ER4-07 WATCH data gate**; extends ER3-08. |
| **FBQ-FS-20261229-1353-0075** NCAAB favorite alt-spread cushions (14:06) | **FAIL** | 38 variants; primary 85–95c YES n=248 / 17 dates hit .9274 vs ask .9072 ROI +1.12% CI [-3.79, +5.74]; early vs late Dec reversal; inverse NO −43.24%. | Re-confirms ER3-14 FAIL; blocks ER4-23 alt-cushion prior. |
| **FBQ-FS-20261229-1353-0076** NFL late-season rest (14:41) | **NO EDGE** | Seed-locked starters lose 35.9pp snap share (real), but seed_locked prop subset only 4 legs; 857 W17–18 legs not actionable. | Kills locked-seed prop angle. |
| **FBQ-FS-20261229-1353-0077** MLB umpire zone vs totals (14:38) | **NO EDGE** | 116 formal tests, 0 BH/Holm; real-vig SBR consensus beats every geometry feature in F2; 2026 outcome-only validation; cumulative 344 tests with prior runs. | Kills umpire-zone totals; ER4-25 stays data gate. |
| **FBQ-FS-20261229-0739-0068** goalie fatigue alt totals V3 (14:51) | **NO EDGE** | 15 new + 2 anchor variants; 484 formal tests / 714 ledger rows, 0 BH; primary all-over n=271 ROI −0.81% CI [-13.73, +12.33]; two small F3 rung cells q=.121 (9 dates). | Kills ER3-15/ER4-24 again. |
| **FBQ-FS-20261229-0729-0062** cross-sport near-miss inversion (10:xx) | **NO EDGE** | 236 tests; F2 all 16 pregame rules negative (top sig-negative `T_any_nm_follow` −14.23% q=.00014; `S_home_nm_fade` −14.90%); F3 5/8 gates never open; 0 positive survives BH. | **ER4-16 KILL** both directions across NBA/NFL/NHL/NCAAB. |
| **FBQ-FS-20261229-0739-0066** ml feature models (10:xx) | **NO EDGE** | 14 BH+Holm calibration cells all baseline (`served_model`); 0 beat base_fit or raw market; 0 ROI survivors. | Kills schedule/price-curvature/liquidity/team-context recalibrations. |
| **Clone real cash-out pattern twin** (13:18) | **NO EDGE** | All rules lose on stake (policy ROI −59% to −86%); OOS 236 tickets / 17 dates / 2 hold wins. | No cash-out edge; not a leg edge. |
| **SLQ-090 strategy lab** (12:12) | **KILL all arms** | 23 arms; 0 cells with positive ROI CI lower > 0; all 21 BH q≤0.05 cells negative; k=2 −6.3% → k=12 −100%; drop-max/drop-min negative; rank-1 max-gap hit−ask +4.09pp (opposite sign). | **ER4-14 KILL**; confirms fee/variance drag dominates construction. |

### 2.3 Alpha digest (cycles 34–48) and hidden-sharp playbook

- **Alpha digest cycles 35–48:** 0 top-decile items cleared the relevance floor in 13 of 14 cycles; cycle 36 kept 3 Reddit/Polymarket items: historic orderbook depth (paid data license), a self-reported live bot, and a "buy both YES and NO" thread. None gives a new per-leg hit-probability mechanism. Latest method themes: calibration reliability horizon (arXiv 2612.37000; maps to ER3-03 screening), prediction-market evaluation framework (PredictionMarketBench), orderbook depth (maps to maker simulation, which already shows negative fill risk).
- **Hidden sharp playbook (54 cycles, 15:10 PT):** top candidates are unverified indie repos/blogs on CLV timing, alt-line ladders/periods, micro-mechanics and positive correlation (ranked substance 4.7–6.3, all PENDING AUDIT). No new local data. The method tags overlap existing families: CLV timing → ER4-13/ER4-17; alt lines/periods → ER4-03/ER4-22; positive correlation → ER4-06/07/08/09; micro-mechanics → ER4-17.
- **Untested high-leverage inventory (ALL_TIME_IDEAS_INVENTORY §6, 2026-12-29):** 25 ranked rows. This cycle evaluates the ones that fit the four requested archetypes and records data gates for the rest. Inventory families with most untested records: environment_injury_schedule 306, other_research 114, calibration 82, execution 77, correlation 68, prop/alt 44, live 32.

---

## 3. Candidates evaluated

Each candidate states the mechanism, existing evidence, data needed, a leak-free walk-forward design, near-miss/inverse behavior, false-positive risk, and a verdict. **No new p-values were computed in this cycle**; all numbers are copied from named reports. New cells must be added to the parent family count **before** any future outcome is seen.

### 3.1 Safe floors

#### ER4-01 — NCAAB high-probability YES-side level bias, 85–95c (inventory rank 9; FBQ-132)
- **Mechanism:** NCAAB high-probability legs (85–95c) showed positive ROI in prior scans; the YES-vs-NO substitution rule is untested. If NCAAB closes are softer than NBA/NHL, the YES side at 85–95c could hold hit−ask above fee.
- **Existing evidence:** no structured verdict. Against it: all-sport 85–90c baseline ROI −1.61% (t=−2.82) and 90–95c −2.53% (t=−6.05, BH negative); NCAAB favorite alt-cushion 85–95c FAIL (0075: +1.12% point ROI, CI crosses 0, early/late reversal, inverse NO −43.24%); NCAAB main-line legs in the forward tracker are −1.9% (hit−ask −0.9pp).
- **Data needed:** `research/model_continuous/quote_time_log` + `research/forward_tracker/results.jsonl`, NCAAB game-line/total tickers, real asks only, ET slate dates converted from America/New_York, 15+ ET dates / 23k+ legs gate; NCAAB prop quotes absent.
- **Leak-free walk-forward design:** freeze three substitution rules (YES-only, NO-only, choose side by calibrated gap) in 85–90c and 90–95c before new dates. Expanding ET-date folds; fit calibration only on prior dates; exact taker fee; require BH q≤0.05 over the sport×band×side grid, date-cluster t≥3, and test-fold ROI > 0. Report the NO inverse at the same tickers.
- **Near-miss / inverse:** adjacent bands 80–85c and 95–98c are the near-miss sensitivity slices; inverse NO at the same tickers is fee-heavy and was negative in every NCAAB cushion cell.
- **False-positive risk:** high (broad baseline is negative; NCAAB scans already show temporal reversal).
- **Verdict:** **NOMINATE — research-only screen, low prior.**

#### ER4-02 — NCAAB same-game spread×total positive-correlation stacks (inventory rank 4; FBQ-140)
- **Mechanism:** in high-scoring NCAAB games, the favorite cover and the over co-hit (blowout pace); the product of asks may underprice the joint hit. Inverse is dog cover + under (negative-correlation direction).
- **Existing evidence:** no structured verdict. F3 NCAAB game-line panel exists (0062: 29,449 all-rung tickers / 20 ET dates; 0075: 9,041 spread tickers / 17 dates). No real combo/RFQ quote; empirical combo haircut 0.834–0.862; break-even haircut ~0.93.
- **Data needed:** NCAAB historical real-vig consensus spread+total pairs (multi-season), F3 real Kalshi asks for both legs, and a real combo/RFQ quote or calibrated haircut model.
- **Leak-free walk-forward design:** freeze pair definitions (fav + over; dog + under; same game only) and conditioning (total tercile, spread band) using training seasons only. Compute joint hit vs product of no-vig marginals in F1/F2; then on F3 test fee-adjusted ROI at real asks with the conservative haircut; require date-cluster t≥3, BH over full pair grid, and fold consistency. No product-of-asks ROI claim without the haircut.
- **Near-miss / inverse:** near-miss lines are the adjacent rung (±0.5 spread, ±0.5 total); the inverse direction (dog + under) must be measured in the same ledger family.
- **False-positive risk:** high (period corr stack MA-03 lift 1.057 had break-even haircut 0.932 vs 0.834–0.862 empirical and went negative).
- **Verdict:** **NOMINATE — research-only dependence screen; KILL as tradeable until a real quote clears the haircut.**

#### ER4-03 — Early-period non-sqrt(t) variance distortion across 1Q/1H/1P (inventory rank 8; FBQ-516)
- **Mechanism:** scoring variance may not scale as sqrt(time) in early periods, so period totals/team totals near the 85–95c band could be mispriced relative to the full-game total.
- **Existing evidence:** no structured verdict. MA-01/02/03 period scans were 0 BH; FBQ-0045 (91 variants) 0 BH; ER3-07 85–87c point ROI +6.07% t=2.65 q=.251; only one Dec-2026 window.
- **Data needed:** NBA/NHL period snapshots (quote_time_log has NBA/NHL period series; NFL/NCAAB/MLB periods absent), outcomes from results.jsonl, ET slate dates.
- **Leak-free walk-forward design:** fit the variance-scaling model on prior season/historical consensus only; freeze 1Q/1H/1P 85–90c and 90–95c cells; expanding ET-date folds; require date/game CI lower > 0, BH q≤0.05 across sport×period×strike cells, and consistency across two independent seasons or forward dates. Report both total sides and the opposite strike.
- **Near-miss / inverse:** adjacent strike ladder (main, main±0.5/1.5) and opposite side at the same strike; the 85–87c vs 93–95c bands behaved inconsistently in 0045.
- **False-positive risk:** high (single-season, large grid, adjacent cells inconsistent).
- **Verdict:** **NOMINATE — research-only screen; no new claim.**

#### ER4-04 — NBA 1H TEAMTOTAL YES 85–90c (carried watch, MA-01)
- **Mechanism:** high-probability early team-total YES may be a safe floor if the market underprices early scoring certainty.
- **Existing evidence:** MA-01 n=305 / 34 dates hit 90.49% vs mean ask 87.06%, ROI +2.81%, date t=1.10, BH q=1.0 (63 variants); train +6.82%, test +2.10%. F3 benchmark n=265 ROI +2.35%, t=0.27. Adjacent 85–87c n=97 ROI +6.07% t=2.65 q=.251; 93–95c n=59 +2.33% t=2.68 q=.251; 90–93c n=151 t=−0.72 q=.991.
- **Data needed:** continuing real-ask period panel; fresh ET dates after 2026-12-26; independent season or consensus panel.
- **Leak-free walk-forward design:** freeze the exact cells (85–90c, 85–87c, 93–95c) before new dates; expanding ET-date folds; date-cluster t≥3; global BH over period scan; report inverse NO.
- **Near-miss / inverse:** adjacent bands are the near-miss slices (one positive, one negative: 85–87c +6.07% vs 85–90c +2.35% vs 93–95c +2.33%); inverse NO at the same ticker is −45% to −59%.
- **False-positive risk:** high (91–127 variant family, 0 BH, one Dec-2026 window).
- **Verdict:** **WATCH — forward-shadow only, no promotion.**

#### ER4-05 — Real-ask period/F5 panel for NFL, NCAAB, MLB (inventory rank 1)
- **Mechanism:** period/F5 markets outside NBA/NHL likely have the same or larger mispricing, but quote capture does not cover them.
- **Existing evidence:** quote_time_log has no NFL/NCAAB/MLB period series; FBQ-958 notes results.jsonl has 0 NFL/NHL game-market tickers; MLB totals absent in 2026.
- **Data needed:** 15+ ET dates of real bid/ask + depth for NFL 1H/1Q, NCAAB 1H, MLB F5/full totals; ET date conversion; exact fee.
- **Leak-free walk-forward design:** frozen 85–95c and corr-stack screens after capture; chronological folds; BH; both sides; no claim before 15 dates.
- **Near-miss / inverse:** paired opposite side and adjacent strike must be captured from day one.
- **False-positive risk:** n/a until data exists.
- **Verdict:** **DATA GATE.**

### 3.2 Protected props and same-player dependence

#### ER4-06 — Same-player NBA 3/4-leg all-UNDER stacks real-quote audit (carry ER3-01)
- **Mechanism:** points/rebounds/assists/threes share minutes, usage and game script; the independence product of asks is too low for joint all-UNDER stacks.
- **Existing evidence:** FBQ-0035 `Q12_PRT3_UUU` (pts+reb+3PM UNDER): F3 n=614 / 17 dates, joint .238 vs product .1457, lift 1.514 (date CI [1.350, 1.689]), product-benchmark ROI +83.03% (h=1) / +53.00% (h=.834), break-even h=.542, t=3.55, q_roi=.020. `Q18_PRAT4_UUUU`: F3 n=342 / 17 dates, joint .173 vs product .0861, lift 1.813, ROI +156.62% / +114.23%, break-even h=.386, t=3.09, q_roi=.001. FBQ-940 replication: product-of-asks diagnostic only; no real combo quote; calibration beats product-of-mid but not B1 on partial subset (Q12 24/668).
- **Data needed:** real same-game combo/RFQ quote panel for same-player multi-stat stacks over 15+ ET dates; matched outcomes; maker simulator if any maker claim is made.
- **Leak-free walk-forward design:** freeze Q12/Q18 definitions and cost benchmark before new games; build quote panel from pregame quote_time_log only (ET dates, 5–240 min to tip); expanding date folds; dependence model fit only on prior dates; require break-even haircut test, date-cluster CI lower > 0, global BH ≤ .05, 15+ fresh dates; run frozen evaluator + blind recompute + Maya 6-gate audit before any promotion.
- **Near-miss / inverse:** near-miss subset (stacks within ~1 leg of missing) is broad 66–79% and not a separate signal; all-OVER mirrors Q11/Q17 have high lift (1.904/2.722) but fail t≥3 (2.59/1.38); mixed OU/UO sit below product.
- **False-positive risk:** high (product-of-asks not executable; 17 dates; 4-leg cost ~8.6c magnifies ROI; under/over asymmetry).
- **Verdict:** **NOMINATE — real-quote audit; not promoted.**

#### ER4-07 — Same-player NBA points+threes joint overs / conditional dependence (0073; carry ER3-08)
- **Mechanism:** same as ER4-06; this pair is the cleanest measured dependence cell.
- **Existing evidence:** 0073 replicates 17,045 historical main pairs and 1,276 F3 pairs / 18 dates; OO lift 1.559 / 1.577 / 1.386; UU 1.437 / 1.464 / 1.224; mixed OU/UO below product; 70 pregame-conditional recalibration models + 48 stratified lift tests; 175 global ledger rows; no real combo quote, no ROI/EDGE claim. Prior FBQ-157 found same-player PTS×3PM clears 1.1348x lift hurdle in both folds but proxy prices only; Dec-2026 alt-line panel showed no lift.
- **Data needed:** real joint combo/RFQ quote for points+threes pair; multi-date quote panel; conditional feature coverage for F3 (prior-box context absent in F3).
- **Leak-free walk-forward design:** freeze pair and side; fit conditional dependence only on prior ET dates; evaluate joint hit vs real combo ask after fee; require 15+ dates, date/game CI lower > 0, BH, and both OO/UU reported.
- **Near-miss / inverse:** near-miss = one stat exactly on the line (half-point lines); mixed OU/UO is the inverse dependence direction (below product) and must be recorded, not traded on product.
- **False-positive risk:** medium-high (dependence real, executability unproven; F3-UU conditional feature hits likely level-shift artifact per 0073).
- **Verdict:** **WATCH — data gate (real combo quote).**

#### ER4-08 — NBA high-spread blowout starter-NO × opponent starter-NO / bench-YES stacks (inventory rank 5; FBQ-334)
- **Mechanism:** at |spread| ≥ 9.5, starters sit in blowouts; starter UNDERs co-hit and bench OVERs co-hit more than the product of marginals.
- **Existing evidence:** no structured verdict. Nearby negative evidence: FBQ-960 coach rotation NO EDGE (1,185 tests); FBQ-962 luck NO EDGE; blowout-regime FBQ-AC1228-1 NO EDGE; FBQ-AC1229-2 close-distilled no edge.
- **Data needed:** F3 NBA prop real asks (KXNBAPTS/REB/AST/3PT, 15+ ET dates), pregame spread (historical/F3), outcomes; real combo/RFQ quote or calibrated haircut.
- **Leak-free walk-forward design:** freeze spread threshold (≥9.5) and stack definition; train-only quantile for any feature; pair lift vs product-of-mid marginals in F1/F2; then F3 real-ask ROI at the conservative RFQ haircut; BH across pair/stake cells; report inverse (starter OVER / bench NO).
- **Near-miss / inverse:** near-miss is the adjacent spread band (7.5–9.5) as sensitivity; inverse stacks (starter OVER / bench NO) in same family.
- **False-positive risk:** high (multiple-testing stack family; no existing verdict; fee and haircut large).
- **Verdict:** **NOMINATE — research-only dependence screen.**

#### ER4-09 — NHL pregame-blowout same-team NO stacks k=2–4 (inventory rank 6; FBQ-45)
- **Mechanism:** pregame blowout conditioning can lift same-team NO co-miss on NHL player props.
- **Existing evidence:** no structured verdict. F3 KXNHLPTS coverage is thin: recent runs report 11 settled ET dates < 15 (FBQ-963/957); KXNHLPTS only in shadow sim; FBQ-963 physicality INCONCLUSIVE.
- **Data needed:** real-ask KXNHLPTS panel over 15+ ET dates; historical real-vig consensus; real combo quote / haircut.
- **Leak-free walk-forward design:** freeze blowout threshold and k; historical pair lift then F3 real-ask ROI with haircut; chronological folds; BH; no claim on product-of-asks.
- **Near-miss / inverse:** inverse same-team YES stacks; adjacent blowout threshold sensitivity.
- **False-positive risk:** high (coverage below gate; small sample).
- **Verdict:** **WATCH — data gate.**

#### ER4-10 — Teammate-out usage/assist cascades (inventory rank 15; FBQ-396)
- **Mechanism:** an injured teammate vacates usage and assists, raising a teammate's floor; the market may lag role news.
- **Existing evidence:** no structured verdict. FBQ-957 no edge for linemate-change zeros; FBQ-AC1228-2 R opponent big-OUT REB NOT_DEPLOYABLE_FIX; E3 late-news lag Failed (−4.91c, n=47); availability/injury archives exist daily but pre-tip timestamps and 15 dates are not assembled.
- **Data needed:** pregame injury designations with timestamps, player prop real asks (F3), historical real-vig consensus + injury history; ET date alignment.
- **Leak-free walk-forward design:** pre-register one teammate-out cell (e.g., starter OUT → teammate points/assists OVER floor); features only from prior official reports; frozen threshold; chronological folds; exact fee; BH; report inverse (teammate returns → fade).
- **Near-miss / inverse:** adjacent line/rung near-miss; inverse is the returning-teammate fade.
- **False-positive risk:** high (news timing and selection; resembles failed E3).
- **Verdict:** **WATCH — data-limited screen.**

#### ER4-11 — CFP bowl roster shocks opt-outs/transfer portal vs spreads (inventory rank 24; FBQ-785)
- **Mechanism:** bowl opt-outs/portal losses can move spreads; timing vs line move may be tradable.
- **Existing evidence:** quote_time_log and results.jsonl have 0 NCAAF rows; local NCAAF data 2026 only; only 25 bowl events / 9–10 ET dates in diagnostic; no multi-season prop/alt lines.
- **Data needed:** multi-season NCAAF odds/props, pre-kickoff roster-news timestamps, real Kalshi bowl quotes; 15+ ET dates.
- **Leak-free walk-forward design:** freeze news-shock definition and threshold before bowl season; chronological folds; BH; both favorite and underdog sides.
- **Near-miss / inverse:** paired opposite spread side; near-miss line = moved line.
- **False-positive risk:** high (small bowl sample).
- **Verdict:** **KILL for now / DATA GATE.**

#### ER4-12 — Protected `*PROT` YES carried watch
- **Mechanism:** protected picks are designed to raise hit probability; whether they beat the ask is separate.
- **Existing evidence:** carried from ER2-08/ER3-27: `*PROT` YES under 96c hit 85.9% vs ask 90.3% (−4.34pp, n=377, z=−2.13); 96c+ all-hit small samples are not significant after Wilson lower bound; `*PROT` NO is dominated. No new data this cycle.
- **Data needed:** forward `*PROT` 96c+ quotes and outcomes; 15+ dates.
- **Leak-free walk-forward design:** freeze 96c+ cell; forward-shadow only; Wilson lower bound and date cluster; no under-96c claim.
- **Near-miss / inverse:** NO is strictly dominated; do not use.
- **False-positive risk:** high for 96c+ (zero-variance all-hit small n).
- **Verdict:** **WATCH 96c+ forward-shadow; KILL under 96c and KILL NO.**

### 3.3 Winning-side alternates and selection

#### ER4-13 — Residual close-drift selection (new branch from FBQ-AC1229-2)
- **Mechanism:** the closing mid is a denoised probability. If pregame entry features predict the logit change from entry mid to close mid (`close_mid − entry_mid`), then legs with positive expected drift are under-priced at entry (late sharp money arriving), which can raise pre-fee hit probability per ask.
- **Existing evidence:** FBQ-AC1229-2 tested close-level distillation: `D_close_cal` matches entry_mid (ΔBrier −0.00006, p=.555) and beats raw model_p, but **no gate has positive executable ROI** (D_close_cal gate selects 0/1,703; raw model_p gate −2.70%; maker sim negative; 271 tests). The **residual drift model is explicitly the next branch and is untested.**
- **Data needed:** synchronized entry (T-60 or earlier) and close (or latest pregame) mids per ticker-side from quote_time_log; pregame-only features; ET dates; historical open/close consensus panel if available; outcomes.
- **Leak-free walk-forward design:** target `logit(close_mid) − logit(entry_mid)`; train only on strictly-earlier ET dates (expanding folds); predict drift at entry time; trade only when expected drift exceeds spread + exact taker fee; evaluate fee-adjusted ROI and hit−ask; BH/Holm over variants; report game/date cluster CIs; mirror: fade negative-drift legs (NO side) and hold-to-close control.
- **Near-miss / inverse:** near-miss = legs with drift just below fee threshold (sensitivity band); inverse = negative-drift fade; also verify the result is not just the spread.
- **False-positive risk:** medium-high (close level is already efficient; only residual drift could survive; 271-test parent family).
- **Verdict:** **NOMINATE — research-only screen.**

#### ER4-14 — Drop the maximum model-gap leg guardrail (ER3-02 update)
- **Mechanism:** the top model-gap leg on placed tickets may be a winner's-curse pick and hit below ask; dropping it could raise ticket hit probability.
- **Existing evidence (new):** SLQ-090 (12:10 PT) on F3 real asks did **not** replicate FBQ-AC1228-7: rank-1 top-gap legs show hit−ask **+4.09pp** (CI [-4.45, +13.58]), not −5.89pp; top-3 gap tickets point ROI +3.26% (CI [-32.95, +57.74], p=.903, q=.948); drop-max-gap and drop-min-gap arms are both negative; k=5 all-anchor −7.22% (CI [-10.04, -4.37]). The original effect was ticket-clustered only; game CI [-14.29, +1.61] and date CI [-11.76, +0.02] crossed/included zero. Max-gap leg was last placed only 3.37% (not an ordering artifact).
- **Data needed:** forward placed tickets with fee-adjusted ticket ROI if ever retested.
- **Leak-free walk-forward design:** freeze ticket construction and rank rule; test on future tickets only; fee-adjusted ROI, not hit−ask.
- **Near-miss / inverse:** keeping the max-gap leg is the inverse rule; post hoc and not tradable.
- **False-positive risk:** high (sign flip; not replicated).
- **Verdict:** **KILL — not replicated.**

#### ER4-15 — EdgeForager evidence-gated verification (GH-035)
- **Mechanism:** combine analyst direction with an independent market-structure reviewer plus train-window quantile thresholds; only trade when both agree (cost-aware).
- **Existing evidence:** GH-035: 264k season rows; real Kalshi T-60 fold 49k rows / 18 dates; 0 EGV rows clear every promotion gate on executable-price folds; reviewer_only n=40 ROI +34.18% (date CI [9.85, 112.17], p=.498, q=1.0); egv_q90 n=19 ROI +63.93% (CI [-70.36, 305.43], q=1.0); analyst_only F3 n=4,297 ROI −19.51% (CI [-26.78, -12.47], q=1.0); 2024-25/2025-26 analyst_only negative (−8.40% / −16.69%). Calibration improves (5 dBrier CI<0 cells) but no executable edge.
- **Data needed:** larger independent out-of-sample folds for any gated cell; 15+ fresh ET dates; no maker claim without simulator.
- **Leak-free walk-forward design:** refit reviewer and thresholds on all strictly-earlier dates; only count the gated intersection; test fee-adjusted ROI; BH/Holm; require date/game CI lower > 0 and n≥50 over 15+ dates.
- **Near-miss / inverse:** inverse (fade analyst-only) is also negative, so no two-way rescue.
- **False-positive risk:** high (n=19–40, CI spans 0, q=1.0).
- **Verdict:** **KILL as edge; DEPLOYABLE FIX (calibration) only.**

#### ER4-16 — Near-miss line inversion next-game pregame (carry ER3-06)
- **Mechanism:** if a leg barely missed by 0.5, the opposite side would have easily hit; maybe the same player/team repeats near the line and the opposite side is underpriced next game.
- **Existing evidence (new):** FBQ-FS-20261228-1901-0033 pregame-observable rules: primary OOS n=19,578 hit 51.56%, post-fee ROI **−8.46%** (CI [-9.67, -7.17]); extended union n=34,949 ROI **−8.11%**; all strategy BH q≥0.25. FBQ-FS-20261229-0729-0062 cross-sport: 236 tests; F2 (2025-26) **all 16 pregame rules negative** (`T_any_nm_follow` n=1,028 ROI −14.23% q=.00014; `S_any_nm_fade` n=1,466 −11.32% q=.00041; `S_home_nm_fade` n=847 −14.90% q=.00041); F3 expanding ROI gates 5/8 never open; zero positive-ROI rows survive BH.
- **Data needed:** none for this claim; any new rule must freeze before new dates.
- **Leak-free walk-forward design:** freeze rule + sport + market; chronological folds; exact fee; BH; both follow and fade arms.
- **Near-miss / inverse:** post-game conditional inverse lookahead ROI is +82% (historical) and +131.9% (F3) **by construction** (the inverse side wins every near-miss row) — this is selection lookahead, not tradable. The pregame-observable follow and fade rules are both negative.
- **False-positive risk:** extreme (lookahead conditional; both directions fail after fee).
- **Verdict:** **KILL — both directions.**

#### ER4-17 — Sharp-book lead/lag stale Kalshi line (inventory rank 16; FBQ-214/847)
- **Mechanism:** sharp book moves may lead stale Kalshi quotes; buying the lagging side at the ask may beat the close.
- **Existing evidence:** FBQ-847 inconclusive; FBQ-214 dynamic book-sharpness weights untested on current real-ask panel; E3 late-news lag Failed (−4.91c, n=47) shows stale-quote lags are small and noisy.
- **Data needed:** synchronized timestamped sharp-book snapshots and Kalshi quote_time_log (with ET conversion), 15+ dates; pregame only.
- **Leak-free walk-forward design:** event-time lead-lag; freeze lag threshold and direction; chronological folds; require predicted move > spread + fee; BH; report fade-stale mirror.
- **Near-miss / inverse:** fade stale Kalshi move (opposite side) as mirror; near-miss = lag just below threshold.
- **False-positive risk:** high (latency and timestamp quality; E3 failure).
- **Verdict:** **WATCH — data-limited screen.**

#### ER4-18 — NCAAB Kalshi vs sharp-book late divergence/steam (carry ER3-05)
- **Mechanism:** late sharp-book moves before tip may not be fully in Kalshi NCAAB asks.
- **Existing evidence:** descriptive only; no certified cell; 0075 shows NCAAB spread panel exists (17 ET dates, 24,655 tickers); 0077/0062 show consensus comparisons work.
- **Data needed:** pregame sharp consensus timestamps + Kalshi real asks; 15+ ET dates; frozen divergence threshold.
- **Leak-free walk-forward design:** freeze divergence rule; chronological folds; only pre-tip quotes; exact fee; BH; report inverse (fade divergence).
- **Near-miss / inverse:** near-miss divergence band; fade mirror.
- **False-positive risk:** medium-high (no certified evidence yet).
- **Verdict:** **NOMINATE — carried research-only screen.**

#### ER4-19 — Broad 0.75–0.95 single-leg pocket scan across all sports (inventory rank 10; FBQ-329)
- **Mechanism:** there may be a single price pocket across sports where hit rate beats ask after fee.
- **Existing evidence:** W6-D27 all-sport 85–90c −1.61% (t=−2.82), 90–95c −2.53% (t=−6.05, BH negative); MA-01/02/03 and 0045 period scans 0 BH; forward tracker every price band negative or flat (95c+ worst at −2.8%); E10 favorite-longshot all buckets negative.
- **Data needed:** full F3 real-ask panel with BH and cluster-t; only pre-declared single cells are eligible.
- **Leak-free walk-forward design:** pre-declare exact bands before outcomes; expanding date folds; BH over full grid; no post-hoc slicing.
- **Near-miss / inverse:** adjacent bands are near-miss sensitivity; NO complements fee-heavy.
- **False-positive risk:** extreme if scanned broadly (giant grid, all negative after BH).
- **Verdict:** **KILL as broad scan.**

#### ER4-20 — Halftime 1H 3PT shooting luck vs process → 2H margin/total (inventory rank 7; FBQ-537/SCOUT-399)
- **Mechanism:** a team's 1H 3PT% above its process (attempts × expected make rate) regresses in 2H; the 2H market may overreact to the hot 1H shooting.
- **Existing evidence:** no structured verdict. NBA 2H period quotes exist in the period snapshot panel; 2H totals/win overlay in MA-02 had t=1.89/q=1.0 (93 overlay cells) — not this rule; FBQ-516 period variance screen untested.
- **Data needed:** within-game 1H box/PBP (derived feature_mart PBP/box files) + 2H real Kalshi asks (NBA 2H quotes), 15+ ET dates; pre-tip 2H quote timing.
- **Leak-free walk-forward design:** freeze one rule (e.g., 1H 3PT make% minus expected > threshold → UNDER 2H total and/or fade 2H favorite spread); use only information available before 2H tip; chronological folds; exact fee; BH across cells; report inverse (ride hot shooting) and near-miss threshold band.
- **Near-miss / inverse:** adjacent 1H shooting threshold band; inverse = bet the hot-shooting side.
- **False-positive risk:** high (one rule from many possible; period quotes single-season).
- **Verdict:** **NOMINATE — research-only screen, data-limited.**

#### ER4-21 — Parlay-kill tail-miss custom calibration loss for 85–99% legs (inventory rank 13; FBQ-226)
- **Mechanism:** a 16-leg slip loses if one leg misses; Brier/log-loss optimal calibration is not tail-miss optimal. A loss that weights tail misses may select safer 85–99% legs.
- **Existing evidence:** no structured verdict; all calibration attempts to date improve proper scores or tie mid but fail fee-adjusted ROI (FBQ-965, GH-035, FBQ-AC1229-2, FBQ-954); forward tracker shows 95c+ hit−ask −2.5pp.
- **Data needed:** real-ask panel (F3) + historical real-vig consensus; walk-forward GBDT vs Brier baseline; fee-adjusted ROI gate.
- **Leak-free walk-forward design:** fit on strictly earlier dates with the custom loss; evaluate on future ET dates: per-leg hit−ask and fee-adjusted ROI, plus 16-leg/slip-level all-hit rate; BH over model variants; mirror comparison to Brier baseline.
- **Near-miss / inverse:** near-miss = legs in the 95c+ tail where one miss erases many wins; inverse comparator is the Brier-optimal model.
- **False-positive risk:** medium (calibration metric can improve without beating ask).
- **Verdict:** **NOMINATE — research-only screen; must beat exact ask after fee.**

### 3.4 Extreme tail totals

#### ER4-22 — NFL extreme alt totals/spreads + weather veto (inventory rank 17; FBQ-799; carry ER3-11)
- **Mechanism:** extreme NFL alt totals with wind/precip could be mispriced if the market underreacts to weather.
- **Existing evidence:** data gate; no real-ask NFL alt panel; FBQ-958 notes results.jsonl has 0 NFL/NHL game-market tickers; FBQ-951 neutral-site no edge.
- **Data needed:** NFL alt odds + weather (wind, precip, temp) + real Kalshi asks if captured; freeze weather thresholds from prior seasons; 15+ dates.
- **Leak-free walk-forward design:** prior-season thresholds; chronological folds; test both extreme OVER and UNDER; BH across rungs; exact fee; inverse side.
- **Near-miss / inverse:** adjacent rung and opposite tail.
- **False-positive risk:** high (small NFL alt sample; weather data quality).
- **Verdict:** **WATCH — DATA GATE.**

#### ER4-23 — NCAAB extreme alt-total/spread boosters with tempo (inventory rank 18; FBQ-800)
- **Mechanism:** pace/tempo interactions on high-price alt legs could be mispriced.
- **Existing evidence:** inconclusive; 0075 NCAAB favorite alt-cushion 85–95c FAIL (temporal reversal); F3 NCAAB main spread/total quotes exist, alt-line coverage unverified; no NCAAB prop/period panel.
- **Data needed:** NCAAB real-ask alt spread/total panel over 15+ dates; historical alt ladders (2025-26 missing locally); pace features from derived team stats.
- **Leak-free walk-forward design:** freeze tempo cells; chronological folds; exact fee; BH; test opposite tail and adjacent rung.
- **Near-miss / inverse:** adjacent rung; opposite tail side.
- **False-positive risk:** high (0075 reversal).
- **Verdict:** **WATCH — DATA GATE.**

#### ER4-24 — NHL extreme alt totals 85–95c (carry ER3-10)
- **Mechanism:** extreme NHL alt totals at high price may be a safe floor or a fade if the market over-shades.
- **Existing evidence:** FBQ-0044 (616 tests) 0 BH; FBQ-0068 V3 (484 tests / 714 ledger) 0 BH; primary all-over n=271 ROI −0.81% CI [-13.73, +12.33]; F3 near-main over +11.05% (p=.138, q=1.0); under −29.00%; FBQ-958 bivariate margin NO EDGE; 0045 NHL 1P TOTAL YES 80–85c +8.17% t=0.79 q=.991; small F3 rung cells Q1/Q2 q=.121 (9 dates).
- **Data needed:** fresh KXNHLTOTAL real asks 15+ ET dates; independent season; maker sim rows absent (shadow_sim has 0 KXNHLTOTAL rows).
- **Leak-free walk-forward design:** freeze exact rung; expanding ET-date folds; BH; date/game CI lower > 0; report inverse side.
- **Near-miss / inverse:** near-main over is the closest positive (q=1.0); inverse NO at low price is fee-heavy; under cells negative.
- **False-positive risk:** high (two independent studies 0 BH; small rung cells q=.121).
- **Verdict:** **WATCH — forward-shadow only, no new claim.**

#### ER4-25 — MLB F5/totals + umpire/ABS (carry ER3-25; FBQ-0077)
- **Mechanism:** ABS challenge policy and umpire zone shift called-strike tails and run scoring; F5/total tails could be mispriced.
- **Existing evidence (new):** FBQ-FS-20261229-1353-0077: 116 formal tests in 9 families, 0 BH/Holm; market consensus beats every zone-geometry feature on Brier/log-loss in F2; F3 is outcome-only 2026 validation (no 2026 Kalshi panel); cumulative 344 tests with prior runs. FBQ-0077 uses real SBR over/under odds only; shadow_sim has 0 MLB rows.
- **Data needed:** MLB F5/full-total real Kalshi asks (15+ dates), ABS challenge calls, umpire IDs, multi-season PBP; none complete locally.
- **Leak-free walk-forward design:** freeze zone/challenge features on prior seasons; chronological season folds; exact fee; BH; both OVER and UNDER; no synthetic asks.
- **Near-miss / inverse:** near-miss total lines (within 1 run) tested in 0077 and null; opposite total side.
- **False-positive risk:** high.
- **Verdict:** **DATA GATE.**

#### ER4-26 — NCAAB right-tail ceiling YES points/rebounds/assists (inventory rank 20; FBQ-831)
- **Mechanism:** high-alt ceilings from tempo × role might be underpriced.
- **Existing evidence:** no NCAAB Kalshi prop quotes locally (ER2-19d); inconclusive only.
- **Data needed:** NCAAB real-ask prop panel (15+ dates), historical alt ladders; tail-miss-aware evaluation.
- **Leak-free walk-forward design:** freeze ceiling definition; chronological folds; exact fee; BH; report inverse floor.
- **Near-miss / inverse:** adjacent ceiling and opposite floor.
- **False-positive risk:** high.
- **Verdict:** **DATA GATE.**

### 3.5 Other data gates (recorded for ledger completeness)

#### ER4-27 — Live in-game Q3/Q4 blowout starter-pull survival (inventory rank 3; FBQ-381)
- **Mechanism:** live starter/foul/blowout state could predict starter-pull and alt-line survival.
- **Existing evidence:** FBQ-959 confirms no live in-game quotes local; all quote_time_log panel rows are pregame (`pregame=True`); live exit hazard NO EDGE structurally.
- **Data needed:** live quote capture with timestamps; in-game box/foul/possession state.
- **Leak-free walk-forward design:** real-ask multi-date capture; survival curves with exact fees; chronological folds; BH.
- **Near-miss / inverse:** opposite live side; near-miss within state threshold.
- **Verdict:** **DATA GATE.**

#### ER4-28 — Two-stage early-game → late-game rollover singles (inventory rank 22; FBQ-863)
- **Mechanism:** sequential settlement allows early-game single to fund a late-game single; requires live settlement and quote capture.
- **Existing evidence:** no sequential settlement quote panel found; prior rollover work (xres039) is bookkeeping/EV only.
- **Data needed:** forward-captured two-stage ticket logs with exact fees and timestamps.
- **Leak-free walk-forward design:** freeze rollover rule; forward test; exact fee; BH; report both stages.
- **Verdict:** **DATA GATE.**

#### ER4-29 — MLB difficulty-adjusted umpire skill Ks/walks (inventory rank 23; FBQ-822)
- **Mechanism:** umpire zone tendencies affect strikeouts/walks beyond pitcher quality.
- **Existing evidence:** inconclusive; 0077 no edge on totals; no MLB real-ask prop panel; overlaps ER4-25.
- **Data needed:** pitch-level ABS/umpire data + MLB real-ask K/BB lines 15+ dates.
- **Leak-free walk-forward design:** season folds; pregame features only; BH; both over/under.
- **Verdict:** **DATA GATE.**

---

## 4. Carried-forward nominations and watches

| ID | Candidate | Status | Note |
|---|---|---|---|
| ER4-04 (was ER3-07/MA-01) | NBA 1H TEAMTOTAL YES 85–90c | WATCH forward-shadow | n=305 ROI +2.81% t=1.10 q=1.0; F3 n=265 +2.35% t=0.27 |
| ER4-06 (was ER3-01) | Q12/Q18 same-player all-UNDER stacks | NOMINATE real-quote audit | product-of-asks +83%/+157%; break-even h .542/.386; no real combo quote |
| ER4-07 (was ER3-08) | Same-player pts+3PM joint | WATCH data gate | 0073 confirms dependence all folds; 175 ledger rows; no quote |
| ER4-12 (was ER3-27) | `*PROT` YES | WATCH 96c+ only | under 96c KILL; NO KILL |
| ER4-13 | Residual close-drift selection | NOMINATE screen | new branch from FBQ-AC1229-2; no current p-value |
| ER4-16 (was ER3-06) | Near-miss line inversion next-game | KILL | 0033/0062 negative both directions |
| ER4-18 (was ER3-05) | NCAAB Kalshi vs sharp late divergence | NOMINATE screen | descriptive only; 15+ dates needed |
| ER4-22 (was ER3-11) | NFL extreme alt totals + weather | WATCH data gate | no NFL real-ask alt panel |
| ER4-24 (was ER3-10) | NHL extreme alt totals 85–95c | WATCH forward-shadow | 0044/0068 0 BH; no maker rows |
| ER4-25 (was ER3-25) | MLB F5/totals + ABS/umpire | DATA GATE | 0077 NO EDGE; no 2026 MLB panel |
| (was ER2-06) | NHL KXNHLPTS NO 80–85c | WATCH | OOS ROI +3.8%, BH q=.348; T14 90c+ NO −10.50pp |
| (was ER4-17) | Sharp-book lead/lag stale Kalshi | WATCH data-limited | FBQ-847 inconclusive; needs synchronized capture |

---

## 5. Near-miss lines and inverse/mirror registry

Rule: a line that barely hit (or barely missed by 0.5) means the opposite side would have easily hit. That post-game observation is **selection lookahead, not a tradeable edge**. The table records the near-miss slice and the true inverse side for every candidate family considered this cycle.

| Family | Near-miss line / slice | Inverse / mirror side | Observed inverse result | Tradable? |
|---|---|---|---|---|
| Same-player NBA props (ER4-06/07) | 36.9% of all 2023-26 half-point legs land exactly 0.5 from line (3PM 58.0%, AST 45.4%); combined near-miss subset 66–79% of stacks | all-OVER stack (Q11/Q17); mixed OU/UO | Q11/Q17 lift 1.90/2.72 but t=2.59/1.38 fail gate; mixed below product | No — no real combo quote |
| Near-miss inversion (ER4-16) | `|result − line| = 0.5`: hist 3.0–7.5% except NHL 20–30%; F3 main 1.7–35.7% | opposite side at same line next game | post-game conditional inverse lookahead +82% hist / +131.9% F3; pregame rules F3/0362 both directions −8.1% to −14.9% | No — post-game only; pregame negative |
| NBA 1H TEAMTOTAL (ER4-04) | adjacent bands 85–87c (+6.07% t=2.65 q=.251) and 93–95c (+2.33% t=2.68 q=.251) flatter/cross in 90–93c (t=−0.72 q=.991) | NO at same ticker | −45% to −59% | No |
| NCAAB fav alt cushion (ER4-23/0075) | 75–85c gap −1.71pp; 95–98c flat +1.29pp; early +5.37% vs late −3.48% | NO on cushion tickers | −43.24% (CI [-78.55, -5.22]) | No |
| NCAAB YES-side bias (ER4-01) | adjacent bands 80–85c and 95–98c | NO at same tickers | fee-heavy; not separately positive | No |
| NHL alt totals (ER4-24) | near-main over +11.05% (p=.138 q=1.0); rung cells q=.121 n=42/54 (9 dates) | opposite total side / NO | under −29.00%; longshot NO fee-heavy | No |
| Same-game corr stacks (ER4-02/08/09) | adjacent rung ±0.5; break-even haircut ~0.93 vs 0.834–0.862 empirical | opposite correlation direction (dog+under / starter-OVER+bench-NO) | untested; must be same family | No product-of-asks claim |
| Residual close-drift (ER4-13) | drift just below spread+fee threshold | negative-drift fade (NO) | untested | Screen |
| 2H shooting luck (ER4-20) | adjacent 1H shooting threshold | ride hot-shooting side | untested | Screen |
| Tail-miss calibration (ER4-21) | 95c+ tail legs where one miss erases many wins | Brier-optimal comparator | baseline only | Screen |

---

## 6. False-positive flags (do not trust as edges)

1. **Post-hoc price/line survivors from large scans.** FBQ-WIN85 NBA KXNBAREB YES 3.5–4.5 85–90c (n=96, ROI +7.30%, q=.038) and NCAAB extreme alt 90–96c (n=58, all-hit, q=1.4e-9) are subsets of 351 and 291 tests; prior-season real-vig hit for KXNBAREB was 87.45% vs ask 88.4%; zero-variance all-hit samples make t meaningless. Not promoted; do not use.
2. **Small-n reviewer gates.** GH-035 `reviewer_only` n=40 ROI +34.18% and `egv_q90` n=19 ROI +63.93% both have q=1.0 and wide CIs; analyst-only is negative in every priced fold. Calibration improvement ≠ edge.
3. **Oracle close.** FBQ-AC1229-2 oracle-close +7.15% (q=.273) is diagnostic and not deployable; `D_close_cal` gates select 0 legs in 35–70c.
4. **Tiny F3 rung cells.** FBQ-0068 Q1/Q2 small cells +5.11% / +16.18% have q=.121, 9 dates, <60 rows; FBQ-958 small F3 cells same pattern. Not evidence.
5. **Product-of-asks ROI.** Q12/Q18 +83%/+157% assumes three/four correlated legs at the product of asks. Real RFQ/combo fills carry a haircut (empirical 0.834–0.862; median fill/fair 0.64). Break-even h .542/.386 still needs real quotes; 17 dates and ~8.6c 4-leg product cost magnify ROI.
6. **Under/over asymmetry.** Q12/Q18 pass t≥3 while all-OVER mirrors fail; 0073 shows OO and UU lifts similar. The asymmetry is a selection-risk flag, not proof unders are uniquely mispriced.
7. **Sign-flip non-replication.** FBQ-AC1228-7 max-gap −5.89pp failed game/date CIs and flipped to +4.09pp in SLQ-090; FBQ-965 parent +22.69% flipped to −28.40% with frozen prior; NCAAB cushion early/late Dec reversed. Any single-window cell with sign flip is dead until prospective replication.
8. **Post-game near-miss inverse.** The conditional inverse ROI (+82% hist, +131.9% F3) is guaranteed by construction; pregame-observable rules are negative everywhere (0033, 0809, 1733, 0062).
9. **Synthetic asks banned.** No claim here uses `fs_parlay_legs.parquet` `translated_main_fair` (fair==ask, zero-vig) rows. Historical consensus is used only for dependence/calibration, never for ROI.
10. **Maker claims need fill simulation.** `fbq404_work/shadow_sim.parquet` has only NBA/NCAAB/NHL KXNHLPTS rows (and zero KXNHLTOTAL/NCAAF/MLB/NFL rows). No maker ROI claim is made where simulator data is absent; existing maker sims are negative after adverse selection.
11. **Single-season period windows.** Period studies cover 16–49 ET dates in one Dec-2026 window; no prior-season period panel. Treat all period cells as unconfirmed.
12. **Time-to-resolution calibration drift.** Alpha digest reliability-horizon theme (arXiv 2612.37000) says calibration degrades with horizon; do not pool T-240 and T-60 quotes without checking bucket stability.

---

## 7. Multiple-testing ledger and family counts

- **Companion ledger CSV:** `research/freebuff_runs/00_LLMR_edge_research_20261229_1515_variant_ledger.csv` (58 rows; every ER4 parent + mirror + data gate). **0 new p-values** are claimed by this cycle.
- **New study family counts (must be carried forward before any new test):**
  - FBQ-AC1229-2 close-distilled: 271 tests (160 calibration, 74 gate, 6 hidden-lock, 14 own-maker, 14 shadow-maker, 3 historical diagnostic).
  - GH-035 EdgeForager: 38 primary/secondary tests across 5 folds (25 primary + 13 secondary).
  - FBQ-962 hidden luck: 73 cells; FBQ-958 Skellam: 180-test family; FBQ-960 coach rotation: 1,185 tests; FBQ-959 live exit: 102 tests; FBQ-957 linemate ZIP: 16 features + 8 ROI; FBQ-963 physicality: 132 tests; FBQ-956 PP promotion: 124 ledger; FBQ-954 sequence/GBDT: 521 tests; FBQ-951 NFL script: 3 folds × 4 nodes + 3 features + 1 gate.
  - FBQ-965 BH refit: 76 new tests; cumulative ml_design_b 562 tests (44 BH, 0 Holm).
  - FBQ-FS-20261229-1353-0073 pts+3PM: 175 ledger rows; 0075 NCAAB cushions: 38 variants; 0076 NFL rest: full ledger in its JSON; 0077 MLB umpire: 116 tests (cumulative 344); 0068 goalie fatigue V3: 484 formal tests / 714 ledger; 0062 near-miss cross-sport: 236 tests; 0066 ml feature models: ledger in JSON.
  - SLQ-090: 23 pre-declared arms, 46 test cells, 13 ET dates, 3,250 tickets/arm.
  - Existing families still open: positive-correlation stacks (FBQ-0035) 36 variants / 300 ledger; 1Q/1H mispricing (0045) 91 formal + 36 reproduction + 3 folds; NCAAB cushions 38; game-lines refill v8 33 (cumulative 218); same-player pts+3PM 175; NHL PP-unit pairs 8 features + 4 cell types + F3.
- **Rule:** any future test of ER4-01..29 must add its cells to the parent count **before** outcomes are seen. No promotion without global BH q≤0.05, date/game CI lower > 0, 15+ fresh ET dates, and exact taker fee (or real quote for combos).

---

## 8. What would change the verdict

1. **Real same-game combo/RFQ quote panel** for same-player multi-stat stacks (Q12/Q18, pts+3PM, blowout pairs) over 15+ ET dates. This remains the single highest-value missing input. If the real combo ask keeps at least the break-even payout fraction (0.542 Q12, 0.386 Q18 for product-of-asks; much stricter for haircut-adjusted), run frozen evaluator + blind recompute + Maya 6-gate audit.
2. **Synchronized entry/close snapshot panel** to test ER4-13 residual close-drift and ER4-17 sharp lead/lag (timestamped, pregame, ET dates).
3. **Independent-season period panel** (prior seasons or forward dates) for ER4-03/04/20 and the 85–95c safe-floor cells.
4. **MLB F5/total real asks + ABS/umpire data**, **NCAAF multi-season odds/props**, and **NFL/NCAAB period quotes** to open the data gates (ER4-05/11/22/23/25/26).
5. **Forward tickets with fee-adjusted ROI** to close ER4-14 (max-gap) and ER4-21 (tail-miss calibration) definitively.
6. **Live in-game quote capture** for ER4-27 and sequential settlement logs for ER4-28.

No new candidate is promoted. No safe floor, protected prop, winning-side alternate, or extreme tail total beats the executable Kalshi ask after fee on certified evidence as of 2026-12-26.

---

## 9. Files and compliance

- Report: `research/ops/llm_routine_dispatcher/reports/00_LLMR-edge_research-20261229-1515.md` (new file; target was not git-tracked at check time)
- Ledger: `research/freebuff_runs/00_LLMR_edge_research_20261229_1515_variant_ledger.csv` (new file)
- No existing git-tracked report or JSON was overwritten. No SQLite database was opened. No credentials, environment variables, live models, recorders, processes, or trading APIs were touched. No git commit or push was run.

### Inputs read (read-only)
- `research/edge_scout/LEADERBOARD.md`, `OOS_LEDGER.md`
- `research/alpha_scanner/ALPHA_DIGEST.md`, `HIDDEN_SHARPS_PLAYBOOK.md`, `followup_queue.json`
- `research/freebuff_runs/MASTER_FINDINGS.md` (tail), `ALL_TIME_IDEAS_INVENTORY.md`
- New reports dated 2026-12-29 after 07:30 PT: `fbq_ac1229_2_close_distilled_leg_model`, `gh035_edgeforager_reuse`, `fbq962`, `fbq958`, `fbq960`, `fbq959`, `fbq957`, `fbq963`, `fbq956`, `fbq954`, `fbq951`, `fbq965`, `FBQ-FS-20261229-1353-0073/0075/0076/0077`, `FBQ-FS-20261229-0739-0068/0066`, `FBQ-FS-20261229-0729-0062`, `clone_real-cashout-pattern-twin`
- Prior cycle reports: `00_LLMR-edge_research-20261229-0615.md`, `00_LLMR-edge_research-20261228-1515.md`, `00_LLMR-strategy_lab-20261229-1130.md`
- `research/forward_tracker/report_2026-12-29.md`, `research/model_continuous/SEGMENT_SCOREBOARD.md`, `research/freebuff_runs/00_LLMR_edge_research_20261229_0615_variant_ledger.csv`
