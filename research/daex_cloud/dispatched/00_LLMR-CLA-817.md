# [Rerouted from Claude] CLA-817: Leg-Selection Rules: Follow-through on report: CLA-778 — Live and sharp-market integration: follow-through on CLA-726 (leg-selection rules for the CLA-648/696 live/sharp gate), pas (pass 3)

Original Claude job id: CLA-817

Follow-up pass 3: build on any earlier report on this topic, do not repeat it, and extend it with new data or tests. Topic: Follow-through on report: CLA-778 — Live and sharp-market integration: follow-through on CLA-726 (leg-selection rules for the CLA-648/696 live/sharp gate), pass 2. Translate this topic into explicit leg-selection rules for Kalshi protected combos (100x, 250x, 500x, 1000x ladders) and Dabble 16-leg slips: inclusion thresholds, vetoes, exposure caps and independence requirements. Include worked examples. Prioritize impact on winning each parlay leg: protected star floors, right-tail breakouts, independent extreme tail-total/spread boosters, Dabble 16-leg accuracy, combo multiplier efficiency, and pre-bet/post-mortem auditing. Standing rules for this brief: scope is strictly our 6 core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB); never include soccer, tennis, UFC or other sports. Every Kalshi parlay keeps Protected Picks enabled, and *PROT stays mandatory on every YES player prop. Dabble slips are always exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung. Prioritize true leg hit probability and calibration over quote EV. Express stakes in dollars. Research/spec/prototype only: write only your report (and optional scripts/outputs beside it under research/claude_architect/reports/); never open master.db, pm.db, snapshots.db, any other SQLite database, or -wal/-shm files; never edit production code, place bets, create or accept RFQs, restart daemons, git commit, or git push. Never print secrets or API keys. Backtest only with information available before the prediction timestamp, use chronological walk-forward splits, and report hit rate, calibration, Brier score and sample sizes. Deliver concrete, implementable output: exact feature definitions, thresholds, pseudocode or prototype Python, a shadow-output schema, and promotion criteria.

Reference inputs (read-only):
- research/claude_architect/reports/cla-778_live_and_sharp_market_integration_follow_through_on_report_c.md

Derived settled-ticket data you may use (read-only CSV exports):
- research/claude_handoff/real_tickets_export.csv
- research/claude_handoff/real_ticket_legs_export.csv

REROUTE NOTE (Claude Bridge, CB-5): this brief was rerouted from the Claude Architect queue because the Claude workers are rate-limited (backoff until Dec 30 3:08 AM PT). Research/spec only. Never open master.db, pm.db, snapshots.db, odds_hist.db, any *.db/-wal/-shm, the recorder, port :8787, or live production models. Work only from the prior report(s) and derived JSONL/CSV/parquet/markdown files. No bets, no orders, no RFQs, no production edits, no daemon restarts, no git commit/push, never print secrets. Core 6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). *PROT mandatory on every Kalshi YES player prop; Dabble slips exactly 16 legs; stakes in plain dollars; auto cash-out stays locked OFF. Forward promotion bar: t-stat >= 3. Nothing here goes live without Blaine's approval.

PRIOR REPORT TEXT IS EMBEDDED BELOW because this cloud lane cannot read the box filesystem. Base your follow-through on it.

===== BEGIN PRIOR REPORT research/claude_architect/reports/cla-778_live_and_sharp_market_integration_follow_through_on_report_c.md =====
# CLA-778 — Live and sharp-market integration: follow-through on CLA-726 (leg-selection rules for the CLA-648/696 live/sharp gate), pass 2

Claude Architect, Worker 4. Written Dec 28, 2026, 10:33–11:00 AM PT. This is research, specification and prototype work only. I placed no bets and sent no RFQs. I opened no SQLite database, edited no production code, restarted no daemons, and made no commit or push.

**Holdout.** I read no result for any game on or after Dec 27, 2026. Every graded input ends Dec 23–26. Two prewarm pools were read for quotes, clocks and stamps only, to build the worked examples (§5):

- 08:26 PT, frozen by CLA-726 as `CLA-726_scripts/pool_snapshot.json`;
- 10:27 PT, `data/prewarm_pool/latest_pool.json`, generated `2026-12-28T10:27:33-08:00`.

**Tools.** Every number comes from inline `jq`. The runner withholds `python3`, so the prototype `CLA-778_scripts/cla778_live_layer.py` **has not been executed**. Its README lists the programs.

**Personas.** **Devon** built the replays and the layer. **Maya** red-teamed them (§8). **Sora** wrote the exploration notes (§10).

---

## 0. Bottom line

CLA-726 wrote the gate as leg rules (L0–L10, T1–T8, D1–D6), but it priced every leg on one quote. It did not say what the builder does with three things that change between build and submit: Kalshi or book steam, injury news, and the game clock. This pass adds those as a **live/sharp layer (LS1–LS9)** that runs at T_submit, and tests it on data CLA-726 did not use: **as-of placement quotes** (the last tracker quote at or before each placement, CLA-715) on **unique** legs, and a **two-hour re-read of today's pool**.

1. **Steam is rare on placed gate-pass legs, and the current mid absorbs it. No block and no boost.**
   - Of 488 unique gate-pass legs with an as-of quote, 389 were flat in the 60+ minutes before placement. 14 had fallen 2c or more and 24 had risen 2c or more.
   - Fallen legs: +3.4 pp against the as-of mid (14 legs, z 0.45). Risen legs: +1.1 pp (24 legs).
   - Flat legs: +3.0 pp (389 legs, z 2.18). That is all first half (+5.1, z 3.64); the second half is +0.2 (z 0.06).
   - Steam becomes a shadow tag only (§3.1).
2. **The submit quote is the only price that matters, and a learned offset hurts.** Tracker quotes were a median **59 minutes** old at placement, yet age showed no penalty (§3.2).
   - Among pregame legs, where the ask at submit was 2c+ above the stale tracker ask, legs hit **93.7%**: +6.8 pp against the stale mid, +3.2 against the ask paid (63 legs).
   - In the walk-forward from Dec 10 (8 test dates, 453 gate-pass legs), the submit ask has the best Brier (0.0638). An offset learned on earlier dates **overshoots: −2.9 pp, z −2.04, Brier 0.0643**, because the first-half tilt reversed.
   - **Rule LS2:** p_leg is the submit mid, with no recalibration offset.
3. **Re-running the gate at submit changes the ticket a lot but costs no accuracy.**
   - On the tracker panel, **547 of 5,392 legs (10.1%)** that pass at T−3h fail by the last quote. They hit 91.6%, against 92.2% for legs that pass both times, and are calibrated at either mid. 1,365 legs enter late and hit 92.2%.
   - **Rule LS1:** the T_submit re-run binds. It is a price-consistency rule, not an accuracy edge.
4. **The `*PROT` anchor set turns over within hours, and the live/sharp inputs cannot see it.**
   - Between the 08:26 and 10:27 pools, **5 of the 10 Dec 28 anchors fell from 96c to 95c** and became BLOCK_PROT_UNDER_96: Lendeborg, Podziemski, Ighodaro, Quickley and Zion Williamson. Two wide legs became anchors (Booker, Murray).
   - Not one `*PROT` leg has a tracker quote in the placed-leg data (0 of 429 unique), and no pool `*PROT` leg has a sharp price.
   - Anchors are therefore re-verified **only** by the submit quote (LS6). When an anchor flips, switch to another player's 96c+ rung. Never drop to a tighter rung or a sub-96c leg.
5. **Injury news on the player himself is rare in the tradeable band, and the last mid prices it.** Only 93 of 6,620 tight NBA legs priced 85–99.5c had a label change (1.4%), and no cell is significant against the last mid. News stays a **20-minute hold and re-quote** (LS4, from CLA-114's 10–20 minute Kalshi lag), not a boost (§3.4).
6. **In-game state: the block holds on a new dataset.** Unique NBA legs placed in play hit 82.8% against an as-of mid of 83.9 (−1.1 pp; 99 legs, 17 games). Against the ask paid they hit **82.6% vs 90.0** (−7.4 pp, z −1.82; 92 legs, 15 games). In play, the ask overstates the leg. The mid does not.
7. **The pool's sharp inputs are present but not usable as a gate.**
   - `sharp_age_min` is **0.0 on all 48** sharp-priced Dec 28 legs. It is the cache file's age (CLA-635), not a book update stamp.
   - `sharp_p − mid` has a **sign that depends on the sport and leg type**: NHL spread NO +4.5 pp, NHL team totals +2.5, NBA spread NO +1.7, NCAAF spread NO −3.2, NBA team-total YES −2.4. That pattern is a construction bias, not information.
   - The model p on `*PROT` legs was built **14.3 hours** before this pool (20:12 PT Dec 27), before today's injury reports.
   - Sharp gaps are a shadow display only (S778-1, LS7).
8. **Timing correction to the CLA-726 Dabble 16.** On NHL slates the slip is finalized at about 2:30 PM PT, after the goalie reports. Three games in CLA-726's slip start before then: Army–VT at 11:00 AM, VGK–MIN at 11:10 AM and Duke–Arizona at 2:00 PM. **LS8:** every Dabble leg must start at least 15 minutes after the finalize time.
   - The rebuilt 10:27 slip has 16 legs from 11 games, expected hits **15.21**, P(16/16) = **0.444** and P(≥ 15) = 0.815 at Kalshi mids (§5.4).
9. **Kalshi ticket at 10:27, built with the CLA-726 rules and timed by LS5:**
   - submitted before 10:50 AM: 20 legs on 14 games, **3.17x** posted, P(all) 0.256;
   - submitted 11:10 AM–2:00 PM: 18 legs, 2.83x, P 0.291;
   - submitted after 2:00 PM: 17 legs, 2.75x, P 0.303.
   - 100X (posted 220x) stays **RUNG_SHORT** by 4.2–4.4 log-units.

**Verdict: nothing is promoted and no live rule loosens.** The layer adds:

- process rules: LS1 (the submit re-run binds), LS2 (price at the submit mid), LS5 (verified clock), LS6 (anchor re-verify) and LS8 (Dabble timing);
- holds: LS3 (unabsorbed book steam, currently blind) and LS4 (news);
- tags: steam, model staleness (LS7) and S778-1 (sharp gap).

The ledger adds 232 looks with 0 promotions (§9).

---

## 1. What CLA-726 settled and what this pass adds

| Item | CLA-726 (pass 1 of this thread) | CLA-778 (this pass) |
|---|---|---|
| Price used | Tight current mid (age ≤ 120 s), stated as a rule | **Tested:** stale tracker mid vs submit ask vs submit-mid estimate vs walk-forward offset (§3.2) |
| Steam | Not in the rules | Steam × CLA-726 action on unique as-of placed legs (§3.1) |
| Re-run at T_submit | "T_submit snapshot binds", untested | **Action churn T−3h → last quote** on 20,136 tracker legs, plus a two-hour pool re-read (§3.3, §5.1) |
| Injury news | Not in the rules | Player-label change on 6,620 tight NBA legs (§3.4) |
| In play | vm < 2 blocked (placed-leg clock buckets) | Re-confirmed on as-of quotes: −7.4 vs ask, −1.1 vs mid (§3.5) |
| Sharp book | Not in the rules | Pool sharp fields audited: stamp blind, sign bias by sport and type (§5.2) |
| Dabble timing | 2:30 PM NHL wait | **Start-time feasibility:** 3 legs of the CLA-726 slip start before 2:30 PM (§5.4) |
| Ticket clock | Not computed | Multiplier and P(all) by submit window (§5.3) |

---

## 2. Sources and method

### 2.1 Inputs (read-only)

All paths below are under `research/claude_architect/reports/` unless they start with `data/`.

| Short | Path | Rows | Use |
|---|---|---|---|
| ASOF | `CLA-715_scripts/placed_asof.jsonl` | 7,358 placed ticket-legs, Dec 1–23 (NBA, NHL, NCAAB) | **4,338 unique legs**, of which 2,368 have a two-sided tracker quote at or before placement (`q1`); 2,051 also have a quote 60+ minutes earlier (`q0`) |
| B1 | `CLA-696_scripts/b1_legs.jsonl` | 32,365 tracker legs (NBA props, NHL points, NCAAB game legs), Dec 1–26 | T−3h (E) and last pre-tip (L) mid and width; 20,136 graded legs with both |
| J638 | `CLA-638_scripts/j638.jsonl` | 32,368 tracker legs | First and last injury label |
| POOL0826 / POOL1027 | as above | 237 / 241 legs; Dec 28 slate 193 / 196 | Worked examples |

**Coverage gap (a finding, not only a caveat).** ASOF has **no tracker quote for any `*PROT` leg**: 0 of 290 NBA `*PROT` YES props and 0 of 139 `*PROT` game YES legs. NHL game lines (66) and NHL YES props (44) have none either. Anchors and NHL game lines are therefore outside the steam, age and drift tests. In production they are seen only through the placer's own quote at submit.

### 2.2 Definitions

- **Unique leg.** Earliest placement per market and side (`min_by(.pt)`), following the CLA-715 copy-inflation fix.
- **As-of mid** m1 = (a1 + b1)/2 from the last tracker quote at or before placement. **m0** is the same 60+ minutes earlier.
- **Steam** mv = round(100 · (m1 − m0)) on the leg's side. DN2 means mv ≤ −2 (moving against the leg), UP2 means mv ≥ +2, and noE means no q0.
- **Quote age** = placement time − q1 time.
- **Submit drift** sd = round(100 · (ask paid − a1)).
- **CLA-726 action on the as-of quote**, first match wins:
  - NCAAB → BLOCK_NCAAB;
  - vm missing → NO_CLOCK; vm < 2 → INPLAY (vm = tip − placement, +10 min for NBA);
  - bid < 0.30 → ONESIDED;
  - width > 4c → HOLD_WIDE;
  - unprotected YES prop → BLOCK_UNPROT_YES;
  - ask ≥ 0.98 → FILLER;
  - mid ≥ 0.90 → CORE_OK;
  - line NO at mid ≥ 0.85 → BOOSTER_OK;
  - otherwise BOOSTER_ONLY.
- **Halves:** H1 = Dec 1–16, H2 = Dec 17–26. **Clustered z** = Σ(y − p) / √Σ_g(Σ_{i∈g}(y − p))², with games as clusters.
- **Gate-pass ("ok")** = CORE_OK ∪ BOOSTER_OK. **Pre set** = every pregame, non-NCAAB, non-unprotected-YES leg (ok plus BOOSTER_ONLY, HOLD_WIDE and FILLER).

---

## 3. Results

### 3.1 Pre-placement Kalshi steam × CLA-726 action (N1, unique as-of legs)

**Gate-pass legs by steam class**

| Steam (m1 − m0) | legs | games | hit | as-of mid | gap vs mid (z) | ask paid | gap vs ask (z) | Brier | H1 n / gap vs mid | H2 n / gap vs mid |
|---|---|---|---|---|---|---|---|---|---|---|
| DN2 (fell ≥ 2c) | 14 | 12 | 92.9 | 89.5 | +3.4 (0.45) | 90.8 | +2.1 (0.29) | 0.071 | 7 / −4.6 | 7 / +11.4 |
| FLAT | 389 | 75 | 94.1 | 91.1 | **+3.0 (2.18)** | 92.0 | +2.1 (1.57) | 0.057 | 227 / **+5.1 (3.64)** | 162 / **+0.2 (0.06)** |
| UP2 (rose ≥ 2c) | 24 | 17 | 91.7 | 90.6 | +1.1 (0.18) | 91.6 | +0.1 | 0.078 | 15 / +2.0 | 9 / −0.4 |
| no q0 | 61 | 30 | 91.8 | 91.5 | +0.3 (0.08) | 92.4 | −0.6 | 0.072 | 16 / +1.8 | 45 / −0.2 |

**Blocked and booster-only classes (cells with more than 15 legs)**

| Cell | legs | gap vs as-of mid (z) | gap vs ask (z) |
|---|---|---|---|
| BLOCK_NCAAB / DN2 | 33 | **−14.6 (−1.52)** | −15.5 |
| BLOCK_NCAAB / FLAT | 387 | +0.6 | −0.5 |
| BLOCK_NCAAB / noE | 35 | −5.3 | −6.9 |
| BLOCK_INPLAY / FLAT | 47 | −1.3 | **−7.9 (−1.66)** |
| BLOCK_UNPROT_YES / FLAT | 318 | −0.5 | −1.3 |
| BLOCK_UNPROT_YES / UP2 | 19 | +5.4 | +4.6 |
| BOOSTER_ONLY / DN2 | 61 | −2.8 | −4.0 |
| BOOSTER_ONLY / FLAT | 637 | +1.4 | +0.5 |
| BOOSTER_ONLY / UP2 | 38 | −3.1 | −4.0 |
| CORE_OK / FLAT | 319 | +3.1 (2.49) | +2.3 (1.84) |
| CORE_OK / UP2 | 19 | −1.9 | −2.9 |
| BOOSTER_OK / FLAT | 70 | +2.5 | +1.4 |

**Reading.**

- **The gate already filters steam out.** Only 38 of 488 gate-pass legs (7.8%) moved 2c or more in the hour before placement. Across all pregame non-NCAAB classes the share is 181 of 1,537 (11.8%).
- **No steam cell is significant**, and the two directions do not differ in a consistent way. Steam-against legs that were still placed sit at or above their mid. This is the CLA-635/638/645 result (Kalshi steam is absorbed by the current mid) on unique as-of legs.
- **Steam-against NCAAB legs are the worst cell** (−14.6 pp, 33 legs, 30 games). NCAAB is already blocked on live tickets, so this changes nothing live. It agrees with CLA-636 (NCAAB spread NO drift under-reacts).
- **The FLAT gate-pass excess (+3.0 pp) is all first half** (+5.1, then +0.2). It is the same December H1 tilt CLA-726 saw (CORE_OK +1.7 / −0.2), and it is not a selector.

### 3.2 Quote age, submit drift and which price to use (N2, N4)

**Quote age at placement (gate-pass legs)**

| Age of the as-of tracker quote | legs | games | hit | gap vs as-of mid (z) | gap vs ask (z) | Brier |
|---|---|---|---|---|---|---|
| 0–15 min | 123 | 47 | 91.9 | +1.2 (0.43) | +0.3 (0.10) | 0.074 |
| 15–60 min | 175 | 48 | 93.7 | +2.6 (1.43) | +1.5 | 0.060 |
| 60–120 min | 70 | 45 | 95.7 | +4.5 (1.77) | +3.8 | 0.044 |
| 120+ min | 120 | 46 | 94.2 | +2.9 (1.42) | +2.2 | 0.056 |

The pre set shows the same pattern: +0.5, −0.3, +3.6 and +3.2 pp on 280, 513, 223 and 347 legs. The median age is 59 minutes and the maximum is 1,216.

**Submit drift: ask paid minus the as-of tracker ask**

| Set / class | legs | hit | gap vs as-of mid (z) | gap vs ask paid (z) | gap vs shifted mid m1 + sd |
|---|---|---|---|---|---|
| ok / FELL2 (ask fell ≥ 2c) | 8 | 100 | +7.6 | +8.6 | — |
| ok / ±1c | 105 | 94.3 | +3.2 | +2.0 | — |
| ok / unchanged | 355 | 93.2 | +2.2 | +1.5 | — |
| ok / ROSE2 | 20 | 95.0 | +4.7 | +1.2 | — |
| pre / FELL2 | 22 | 81.8 | −6.6 (−0.90) | −6.3 (−0.89) | −4.3 |
| pre / ±1c | 289 | 86.5 | −0.3 | −1.4 | −0.5 |
| pre / unchanged | 989 | 87.9 | +1.7 (1.34) | +0.9 | +1.7 |
| **pre / ROSE2** | **63** | **93.7** | **+6.8 (2.13)** | **+3.2 (1.11)** | +4.1 |

**Walk-forward (N4): test dates Dec 10–23, offset learned only on earlier dates**

| Set | Predictor | n | games | mean p | gap | z | **Brier** |
|---|---|---|---|---|---|---|---|
| ok (453 legs, 8 dates) | p1 as-of tracker mid | 453 | 76 | 91.0 | +2.2 | 1.54 | 0.06420 |
| | **p2 submit ask** | 453 | 76 | 91.9 | +1.2 | 0.88 | **0.06380** |
| | p3 submit-mid estimate = ask − (a1 − m1) | 453 | 76 | 91.2 | +2.0 | 1.43 | 0.06401 |
| | p4 = p3 + walk-forward offset (last +3.9 pp) | 453 | 76 | 96.1 | **−2.9** | **−2.04** | 0.06425 |
| pre (1,016 legs) | p1 | 1,016 | 88 | 87.7 | +1.9 | 1.70 | 0.09162 |
| | **p2** | 1,016 | 88 | 88.7 | +0.9 | 0.82 | **0.09112** |
| | p3 | 1,016 | 88 | 87.9 | +1.7 | 1.55 | 0.09128 |
| | p4 (last +1.4 pp) | 1,016 | 88 | 88.7 | +0.8 | 0.74 | 0.09123 |

**Calibration of p3 (pre set, walk-forward rows):** under 85c, +2.0 pp (198 legs); 85–90, +1.7 (416); 90–95, +1.8 (390); 95c+, −4.0 (12 legs).

**Reading.**

- **The tracker quote is stale but harmless, because the placer re-reads the ask.** Legs whose tracker quote was over an hour old did no worse. The submit price carries what the stale quote missed. Where the submit ask had risen 2c+, the leg hit 93.7%, and scoring it at the stale mid would understate it by 6.8 pp.
- **Price at submit; never learn an offset.** The four predictors are within 0.0005 Brier of each other. The walk-forward offset is the only one with a significant miss (z −2.04 on the gate-pass set), because H1's +5 pp did not carry into H2. This repeats CLA-682 and CLA-691 (every recalibrator loses to the mid) at the submit horizon.
- **LS2:** p_leg = submit mid when the submit book has a bid. If only the ask is known at submit, use ask − (as-of half-spread). Never apply a learned offset.

### 3.3 Does re-running the CLA-726 gate at submit change accuracy? (N3, tracker panel)

The CLA-726 action was computed at T−3h (E) and at the last pre-tip quote (L) on 20,136 graded tracker legs. OK means CORE or BOOST.

| E → L | legs | games | hit | gap vs E mid (z) | gap vs L mid (z) | Brier |
|---|---|---|---|---|---|---|
| OK → OK | 4,845 | 771 | 92.2 | −0.1 (−0.16) | −0.2 (−0.35) | 0.0709 |
| **OK → not OK** (re-run drops it) | **547** | 370 | **91.6** | −0.9 (−0.75) | −0.5 (−0.43) | 0.0743 |
| **not OK → OK** (re-run adds it) | **1,365** | 560 | **92.2** | +1.2 (1.36) | +0.5 (0.61) | 0.0706 |
| not OK → not OK | 13,379 | 840 | 79.4 | +0.9 | +0.8 | 0.1536 |

**By sport (gap vs L mid)**

| Sport | OK→OK | OK→not | not→OK |
|---|---|---|---|
| NBA props | 1,420 / −0.0 | 122 / +1.5 | 147 / +1.2 |
| NHL points | 269 / +1.4 (H2 +6.0, z 3.13, 82 legs) | 47 / +4.0 | 22 / +8.7 (22/22, z 4.34) |
| NCAAB game legs (research only) | 3,156 / −0.4 | 378 / −1.8 (H2 −5.5, 77 legs) | 1,196 / +0.3 |

**Transitions that cross the 0.90 mid line or the booster band**

| E → L cell | legs | hit | gap vs E mid | gap vs L mid |
|---|---|---|---|---|
| CORE → CORE | 3,958 | 93.4 | +0.1 | −0.0 |
| CORE → FILLER (≥ 97.5) | 185 | 96.8 | −0.1 | −0.9 |
| CORE → OUT (mid fell under 0.90) | 146 | 91.1 | +0.7 | +2.2 |
| CORE → WIDE | 122 | 91.8 | −1.5 | −1.8 |
| CORE → BOOST | 79 | 86.1 | **−4.2** | −2.9 |
| **BOOST → CORE** | 79 | 82.3 | −6.8 | **−8.3 (−1.59)** |
| BOOST → OUT | 70 | 80.0 | −5.6 | −3.7 |
| BOOST → BOOST | 729 | 87.7 | +0.3 | +0.3 |
| OUT → CORE | 189 | 92.6 | +3.6 (1.97) | +2.0 |
| WIDE → CORE | 765 | 93.5 | +1.0 | +0.3 |

**Reading.**

- **About one in ten legs that pass at T−3h fail by the last quote, and about one in four legs that pass at the last quote were not passing at T−3h** (1,365 of 6,210). Dropped legs are calibrated (−0.5 pp at L) and added legs are calibrated too (+0.5). So the re-run does not improve accuracy. It keeps each leg on the right side of the price rules (the 96c anchor, the 0.90 core floor, the 4c width) at the moment of purchase.
- **Game-line NO legs that move across the 0.90 line in either direction are the one weak spot**: BOOST → CORE −8.3 pp and CORE → BOOST −4.2, on 79 legs each, mostly NCAAB.
  - That is consistent with CLA-643, where wide first quotes on tail totals ran about 11 points low.
  - It is too small for a rule (|z| ≤ 1.6), so it becomes a shadow tag, `S778_2_GL_CROSSED_090`.
- **LS1:** re-quote every leg at T_submit (quote age ≤ 120 s), recompute the CLA-726 action, and the T_submit run binds. Never place on a build-time action.

### 3.4 Injury news on the player (N5, NBA tracker, tight 85–99.5c)

| Label path (first → last) | side | legs | gap vs T−3h mid | gap vs last mid (z) | mean mid move |
|---|---|---|---|---|---|
| Not listed → Not listed | NO | 4,515 | +0.6 | +0.4 (0.88) | +0.3c |
| Not listed → Not listed | YES | 1,904 | +0.5 | +0.9 (1.27) | +0.1c |
| Day-To-Day → Not listed | NO / YES | 36 / 18 | −5.0 / −4.7 | −2.0 / −1.5 | +0.3c / +0.4c |
| Not listed → Day-To-Day | NO | 14 | +9.2 | +8.6 (2.35) | +0.8c |
| Questionable → Not listed | NO | 11 | +11.2 | +8.8 (1.62) | +2.0c |
| Day-To-Day (both) | NO / YES | 52 / 32 | +7.9 (E, 33 legs) | −1.2 / +3.5 | +0.6c / −0.2c |

Placed legs with as-of quotes were all "not listed" for the player at placement (2,368 of 2,368). The CLA-715 injury text never matched questionable, doubtful, out or GTD.

**Reading.**

- **Label changes are rare in the band the gate trades** (93 legs, 1.4%), and the last mid is closer than the T−3h mid in four of the five changed cells.
- Players newly listed Day-To-Day show their NO legs at +8.6 pp against the last mid (14 legs, 6 games). That is the sign of the CLA-602/653 "listed or out raises NO ceilings" lead, but it is far too small for a rule.
- Teammate-out news is not in these files. CLA-602, 608 and 609 found it priced, or shadow only.
- **LS4:** if the player's label, or the official report, changed within the last **20 minutes** (CLA-114: Kalshi lags ESPN by 10–20 minutes), hold the leg, re-quote after the window, and recompute the action. No boost from news.

### 3.5 Live in-game state (N6)

| Set | legs | games | hit | gap vs as-of mid (z) | gap vs ask paid (z) | Brier |
|---|---|---|---|---|---|---|
| Unique legs placed in play (all NBA) | 99 / 92 with ask | 17 / 15 | 82.8 | −1.1 (−0.31) | **−7.4 (−1.82)** | 0.150 |

**Placed legs crossing the 0.90 mid between q0 and q1 (pregame, tight, non-NCAAB):**

| q0 → q1 | legs | hit | gap vs q1 mid | gap vs q0 mid |
|---|---|---|---|---|
| ≥ 90 → ≥ 90 | 317 | 94.6 | +2.7 (2.17) | +2.7 |
| ≥ 90 → < 90 | 39 | 94.9 | +6.0 | +4.2 |
| < 90 → ≥ 90 | 31 | 93.5 | +3.0 | +4.5 |
| < 90 → < 90 | 777 | 84.4 | +0.9 | +1.0 |

**Reading.** In play, the mid is roughly right and the ask overstates the leg by about 7 pp. This is the third independent dataset showing it, after CLA-641/644/655 and CLA-726 U3. A live leg could be priced only with a live p from game state (CLA-617/655). Until such a p is validated, **live legs stay blocked on every ticket (LS9)**. Placed legs that crossed the floor before placement show nothing (39 and 31 legs).

---

## 4. The live/sharp layer (LS1–LS9), applied after CLA-726 L0–L10

The CLA-726 rules are unchanged. The layer decides **which quote and clock** those rules see, and **when a leg must wait**. Order: LS5 → LS1 → CLA-726 L0–L10 on the submit quote → LS6 → LS4 → LS3 → tags.

| # | Rule | Exact definition and threshold | Action | Evidence |
|---|---|---|---|---|
| **LS1** | Submit re-quote binds | Every leg re-quoted at T_submit with quote age ≤ 120 s; CLA-726 action recomputed on that quote | Stale quote → `HOLD_LS1_REQUOTE_STALE_QUOTE`. The T_submit action binds | N3: 10% of T−3h passes fail by the last quote; W1: 5 of 10 anchors flipped in 2 h |
| **LS2** | Price source | p_leg = (ask + bid)/2 at submit. If there is no bid at submit: ask − (a1 − m1) from the last tight quote. **No learned offset**, and the model never raises p | Pricing | N4: the WF offset −2.9 pp, z −2.04 |
| **LS3** | Book steam | Requires `book_last_update_utc` per leg. If the book moved ≥ 4c against the leg in the last 30 min and the Kalshi mid moved < 2c → one re-quote, then switch the unit | `HOLD_LS3_UNABSORBED_BOOK_STEAM`. Missing stamp → tag `LS3_BOOK_STAMP_MISSING` (no block) | CLA-640 (unabsorbed ≥ 4c against costs −8% EV); CLA-635/643 (the pool has no book stamp); W1 `sharp_age_min` = 0.0 on 48/48 |
| LS3b | Kalshi steam | mv = round(100·(mid_submit − mid_build)) | Tag only: `STEAM_DN2` (≤ −2), `STEAM_UP2` (≥ +2) | N1 null; CLA-635/638/645 |
| **LS4** | Injury news | Player's ESPN or official label changed in the last 20 min, or the team's report edition is newer than the last re-quote | `HOLD_LS4_NEWS_HOLD`; re-quote after 20 min, recompute the action. Never a boost | N5; CLA-114, CLA-653 |
| **LS5** | Verified clock | vm = (start − T_submit)/60 from `odds_api_commence` (NBA ESPN + 10). If `start_source` contains "unreliable" (Kalshi occurrence fallback) → vm = null | BLOCK_NO_CLOCK; vm < 2 → BLOCK_INPLAY; 2 ≤ vm < 15 → tag S726_LATE_2_15 | CLA-649/673; 4 such legs in the 10:27 pool |
| **LS6** | Anchor re-verify | A `*PROT` YES leg admitted at build must still have ask ≥ 0.96 and width ≤ 4c at submit | `HOLD_LS6_ANCHOR_FLIPPED_SWITCH_PLAYER`: replace with another player's ≥ 96c tight `*PROT` rung in a game with capacity under T3. **Never a tighter rung or a sub-96c leg**. No anchor → NO_PROTECTED_ANCHOR | W1: 5 of 10 flipped 96 → 95c; CLA-726 β cliff at 96c |
| **LS7** | Model staleness | model age = T_submit − `model_generated` > 6 h | Tag `LS7_MODEL_STALE`; the model may not admit, rank or tiebreak | 10:27 pool: model built 20:12 PT Dec 27 (14.3 h) |
| **LS8** | Dabble timing | The finalize time T_f is about 2:30 PM PT on NHL slates (or the build time if earlier). Each leg needs a verified start ≥ T_f + 15 min | Not eligible → refill by mid. Never pad; return SHORT if fewer than 16 | §5.4 (3 CLA-726 legs start before T_f) |
| **LS9** | In play | vm < 2 | BLOCK_INPLAY on Kalshi tickets and Dabble slips. Live p is research only | §3.5; CLA-644/655 |
| S778-1 | Sharp gap (shadow) | g = sharp_p − mid, de-meaned by (sport, leg_type) over the slate: g* = g − mean_type(g) | Tag if g* ≤ −0.03. No action | §5.2 type bias |
| S778-2 | Game line crossed 0.90 (shadow) | Game-line leg whose mid crossed 0.90 between build and submit | Tag only | N3: −8.3 / −4.2 pp on 79 legs each |

### 4.1 How the layer touches each priority

- **Protected star floors (`*PROT` anchors).**
  - The 96c floor is a price cliff (CLA-726 β −1.00 → +1.00), and anchors sit right on it: 132–139 of 148 Dec 28 `*PROT` markets are under 96c, and the 10:27 anchors are mostly at exactly 0.96–0.98.
  - A one-cent tick flips the action, so **LS6 at submit is the anchor rule that matters most**.
  - Steam, sharp and tracker data are all blind on `*PROT` legs (0 of 429 placed legs had tracker quotes; no sharp_p). Anchor safety therefore rests only on the 96c floor and the submit quote. CLA-726 found 44 of 44 hits at 96c+ (H2 only).
- **Right-tail breakouts.** Player NO ceilings and right-tail YES legs are still banned as traps. Nothing in the live layer creates a breakout lead. The Day-To-Day NO cell (+8.6, 14 legs) stays a shadow note.
- **Independent extreme tail-total and spread boosters.**
  - Boosters are game-line NO legs at mid 0.85–0.90 (L8). LS3 is the only steam rule that could apply to them, and it is blind until a book stamp exists.
  - S778-2 flags boosters that crossed the 0.90 line.
  - The NYG–DET tail total NO (CORE_OK at 08:26) was **gone from the 10:27 pool**. A booster used at build must be confirmed present at submit (LS1).
- **Dabble 16 accuracy.** LS8 changes which games can appear. Picking the highest mids within the eligible games raises P(16/16) from CLA-726's 0.366 to 0.444 (§5.4).
- **Combo multiplier efficiency.** Waiting for the clock and the news window costs multiplier, because games start and leave the pool: 3.17x → 2.75x from 10:50 AM to after 2 PM. It raises P(all) from 0.256 to 0.303 (§5.3). EV at the mid is unchanged (β ≈ 0 for gate-legal legs), so the choice is variance, not edge.
- **Pre-bet and post-mortem auditing.** The immutable snapshot records both the build and submit quotes per leg, the holds, the tags and the binding action (§6). The post-mortem splits misses by binding action and by tag. Leg statistics use unique legs only.

---

## 5. Worked examples (Dec 28 slate; quotes only)

### 5.1 Two hours of pool churn (08:26 → 10:27 PT)

Dec 28 gate actions at 10:27:

- 7 ANCHOR_OK;
- **139 BLOCK_PROT_UNDER_96**;
- 26 CORE_OK;
- 3 BOOSTER_OK;
- 12 BOOSTER_ONLY;
- 7 FILLER_98;
- 2 HOLD_WIDE.

There are 196 legs in all.

| Transition | Legs | Detail |
|---|---|---|
| ANCHOR_OK → BLOCK_PROT_UNDER_96 | **5** | Lendeborg, Podziemski, Ighodaro (GSW–PHX); Quickley, Zion Williamson (NOP–TOR). All 0.96 → 0.95 except Lendeborg, 0.97 → 0.95 |
| HOLD_WIDE → ANCHOR_OK | 2 | Booker (0.98/0.93 → 0.96/0.92), Murray (0.98/0.93 → 0.98/0.94) |
| ANCHOR_OK → ANCHOR_OK | 5 | White, Jokić, Bassey, Bridges, Barrett |
| CORE_OK → absent | 5 | Includes the NYG–DET tail total NO, Cleveland team total YES, and the alternate VT/Duke spread and total rungs, which were replaced by new rungs |
| absent → CORE_OK | 7 | New rungs on MIN–DEN, CLE–BOS, Army–VT and Duke–Arizona |
| CORE_OK → FILLER_98 | 1 | NYG spread NO 14.5 (0.97 → 0.98) |

Ask moves on the 183 legs present in both pools:

- 110 unchanged;
- 33 down 1c and 24 up 1c;
- 16 moved 2c or more (9 down, 7 up).

The anchor flips are 1c moves. **LS6 would have replaced half the anchors on a ticket built at 08:26 and submitted at 10:27.**

### 5.2 Sharp inputs in the 10:27 pool

| Sport / type | legs | mean sharp_p − mid (pp) | range |
|---|---|---|---|
| NHL spread NO | 7 | **+4.5** | +3.4 to +6.3 |
| NHL team total NO / YES | 7 / 7 | +2.5 / +2.4 | +1.5 to +3.6 |
| NBA spread NO | 8 | +1.7 | +0.8 to +2.7 |
| NBA team total NO / YES | 3 / 4 | −1.2 / −2.4 | −3.3 to −0.5 |
| NCAAF spread NO | 3 | **−3.2** | −5.3 to −1.9 |
| NCAAF team total YES | 2 | −3.5 | Army over 9.5: −5.7 |
| NFL spread NO | 2 | −1.7 | |

Coverage:

- `sharp_age_min` is 0.0 on all 48 sharp-priced Dec 28 legs (`sharp_tier`: 47 sharp, 1 all).
- The 148 `*PROT` legs have no sharp price: `prob_source` is model on 144 and none on 4.
- 237 of 241 legs carry `start_source = odds_api_commence`. Four carry the unreliable Kalshi fallback, and LS5 blocks them.

**Reading.** Every NHL line has sharp above the mid, and most NCAAF and NBA team-total YES legs have sharp below it. That is a property of how `sharp_p` is built per market type (devig and distribution assumptions). It does not tell us about individual legs. Prior work found the book losing to the Kalshi mid on props (CLA-284) and the mid-vs-model veto wrong (CLA-691). So S778-1 de-means by type before tagging. On this slate it tags nothing at the −3 pp threshold. The most negative leg is Army over 9.5, at g* ≈ −2.2. Display only.

### 5.3 Largest compliant Kalshi ticket at 10:27, by submit window

The ticket uses CLA-726 T2–T5: one unit per player, one game line per game (lowest ask, tiebreak on mid), at most 3 legs per game, ranked by mid. LS5 removes games that will have started.

| Game (PT start) | Legs (ask / mid) |
|---|---|
| CLE–BOS (5:10 PM) | White `*PROT` 0.96/0.945; BOS team total YES 0.95/0.945 |
| GSW–PHX (6:10 PM) | Bridges `*PROT` 0.98/0.96; Bassey `*PROT` 0.97/0.955; PHX spread NO 0.96/0.955 |
| MIN–DEN (7:40 PM) | Jokić `*PROT` 0.99/0.975; Murray `*PROT` 0.98/0.96; MIN team total YES 0.95/0.935 |
| NOP–TOR (4:40 PM) | Barrett `*PROT` 0.98/0.96; TOR team total NO 0.95/0.945 |
| Army–VT (**11:00 AM**) | Army team total YES 0.95/0.945 |
| Duke–Arizona (**2:00 PM**) | Duke spread NO 0.97/0.96 |
| NYG–DET (5:15 PM) | DET spread NO 0.94/0.935 |
| NHL (4:10 PM; LA–VAN 6:40 PM) | EDM spread NO 0.88/0.875 (booster); VAN spread NO 0.90/0.895 (booster); NSH spread NO 0.88/0.875 (booster); TB spread NO 0.91/0.905; DET team total NO 0.93/0.92; SJ team total NO 0.92/0.915 |
| VGK–MIN (**11:10 AM**) | VGK team total NO 0.94/0.93 |

| Submit window | legs | games | anchors | posted x (Π 1/ask) | mid-fair x | P(all hit) at mid | expected misses | 100X ln gap |
|---|---|---|---|---|---|---|---|---|
| before ~10:50 AM (Army–VT vm ≥ 15) | 20 | 14 | 6 | **3.17** | 3.91 | 0.256 | 1.31 | 4.24 |
| 11:10 AM – 2:00 PM | 18 | 12 | 6 | 2.83 | 3.44 | 0.291 | 1.19 | 4.35 |
| after 2:00 PM (NHL goalies confirmed ~2:30) | 17 | 11 | 6 | 2.75 | 3.30 | 0.303 | 1.15 | 4.38 |

- Between 10:45 and 10:58, Army–VT is in the S726-1 window (2 ≤ vm < 15): tag only.
- The six anchors are the same in all three windows. They come from the 10:27 set, not the 08:26 set (§5.1).
- **At a $5 stake** (an example only; Blaine sets stakes in dollars), the ask-product bound is about **$15.85, $14.15 or $13.75**. Actual RFQ quotes run lower (fills at about 2.17x mid-fair markup, CLA-707).
- **A 100X request is RUNG_SHORT in every window.** No live/sharp input changes the rung math, because steam, age and news do not create β > 0 legs.

### 5.4 Dabble 16, timed for a 2:30 PM PT finalize (Kalshi mids as p)

LS8 drops Army–VT, VGK–MIN and Duke–Arizona. The slip takes the highest mids first, at most 2 per game:

| Game | Legs (mid) |
|---|---|
| MIN–DEN | Jokić 0.975; Murray 0.96 |
| CLE–BOS | BOS spread NO (35.5) 0.965; White 0.945 |
| GSW–PHX | Bridges 0.96; GS team total YES (85.5) 0.96 |
| NOP–TOR | NOP spread NO (21.5) 0.965; Barrett 0.96 |
| NYG–DET | NYG spread NO (14.5) 0.975; DET spread NO (27.5) 0.935 |
| NHL | LA–VAN team total NO 0.955; TB–CAR team total NO 0.95; EDM–WSH team total NO 0.935; NSH–FLA team total NO 0.935; DET–BUF team total NO 0.92; SJ–WPG team total NO 0.915 |

Expected hits are **15.21**, P(16/16) = **0.444** and P(≥ 15) = **0.815**. The lowest leg is the SJ team total NO at 0.915.

- Six NHL legs need the goalie and injury check at about 2:30 PM. Re-quote them then (LS1), and swap only legs that fail a gate.
- Dabble's own lines may differ from Kalshi's. The p values are Kalshi mids, so this is an accuracy figure, not a payout.
- **Compared with CLA-726's slip** (P16 0.366): its legs from Army–VT, Duke–Arizona and VGK–MIN would have been in play or locked at 2:30 PM. That slip could not have been placed as listed.

---

## 6. Implementable output

### 6.1 Feature definitions (new in this pass)

| Feature | Definition |
|---|---|
| `quote_utc`, `quote_age_s` | Timestamp of the submit quote; T_submit − `quote_utc` (≤ 120 required) |
| `mid_build`, `mid_submit` | Mid at build snapshot and at submit, on the leg's side |
| `steam_c` | round(100 · (mid_submit − mid_build)) |
| `submit_drift_c` | round(100 · (ask_submit − ask_build)) |
| `anchor_flip` | build action ANCHOR_OK and submit action ≠ ANCHOR_OK |
| `label_change_utc` | Latest change of the player's ESPN or official injury label (from the injury guardian archive) |
| `book_last_update_utc` | Per-leg bookmaker `last_update` from the Odds API event payload (**not** the cache file mtime). Absent today |
| `book_move_c_against` | Change of the devigged book probability for the leg's outcome over the last 30 min, signed against the leg |
| `verified_min_to_start` | (start − T_submit)/60, start from `odds_api_commence` (NBA ESPN scheduled + 10). Null if `start_source` contains "unreliable" |
| `model_age_h` | (T_submit − `model_generated`)/3600 |
| `sharp_gap_dm` | (sharp_p − mid) − mean over the slate's legs of the same (sport, leg_type) |
| `dabble_eligible` | start ≥ T_finalize + 15 min |

### 6.2 Pseudocode

```
build = snapshot(pool, t_build)                              # CLA-726 L0-L10 + T1-T8 on build quotes
at T_submit:
  for leg in build.ticket ∪ replacement_candidates:
      q = requote(leg)                                       # LS1: age <= 120 s, else HOLD
      vm = verified_minutes(leg)                             # LS5: null if start_source unreliable
      act = cla726_action(leg, q, vm)                        # L0-L10 on the submit quote
      if build_act(leg) == ANCHOR_OK and act != ANCHOR_OK:   # LS6
          replace with another player's >=96c tight *PROT rung (game capacity under T3); never tighter rung
      if label_changed_within(leg.player, 20 min): HOLD_NEWS # LS4
      if book_stamp(leg) and book_move_against >= 4c and kalshi_move < 2c: HOLD_REQUOTE   # LS3
      tags += steam(q, build), S726_LATE_2_15, LS7_MODEL_STALE, S778_1, S778_2
      p_leg = q.mid                                          # LS2: no offset
  ticket = CLA-726 T2-T6 on legs whose binding action is *_OK
  snapshot_submit = {per-leg build+submit quotes, holds, tags, binding action, posted_x, p_all_mid, rung verdict}
  the submit snapshot binds; never place on a build-time action
dabble (T_f = ~2:30 PM PT on NHL slates):
  eligible = legs with start >= T_f + 15 min, *_OK at the T_f re-quote, no NCAAB
  take by mid desc, 1 per player, 2 per game, NHL 1 player per team; exactly 16 or SHORT
```

### 6.3 Prototype

`CLA-778_scripts/cla778_live_layer.py` (not executed) provides:

- `cla726_action`: L0–L10 on the submit quote;
- `live_layer`: LS1–LS7 plus the tags;
- `dabble_eligible`: LS8;
- `ticket_summary`: rung verdict, anchor flips, book-stamp coverage;
- `--selftest`: 16 checks covering anchor pass, anchor flip, stale quote, unreliable clock, in play, late tag, news hold, booster, core, NCAAB, sport block, unabsorbed book steam, Dabble early and late, rung short, and model staleness.

Run `python3 -I CLA-778_scripts/cla778_live_layer.py --selftest` and expect `PASS`. For the shadow run on today's pools:

`--pool data/prewarm_pool/latest_pool.json --build-pool research/claude_architect/reports/CLA-726_scripts/pool_snapshot.json --slate 26DEC28 --out /tmp/cla778_shadow.jsonl`

Expect 5 `LS6_ANCHOR_FLIPPED_SWITCH_PLAYER` holds.

### 6.4 Shadow-output schemas

**`cla778.live_layer.leg.v1`** (one line per leg per submit attempt)

| Key | Type | Meaning |
|---|---|---|
| `schema`, `t_submit`, `leg` | string | `ticker:side` |
| `sport`, `game_key`, `leg_type`, `player` | string | |
| `ask`, `bid`, `mid`, `width_c` | number | Submit quote |
| `p_leg` | number | = submit mid (LS2) |
| `quote_age_s` | int | Must be ≤ 120 to be OK |
| `verified_min_to_start`, `start_source` | number / string | LS5 |
| `cla726_action` | string | L0–L10 on the submit quote |
| `binding_action` | string | `cla726_action`, or `HOLD_<first hold>` if a hold fired on an `_OK` leg |
| `holds` | array | `LS1_REQUOTE_STALE_QUOTE`, `LS3_UNABSORBED_BOOK_STEAM`, `LS4_NEWS_HOLD`, `LS6_ANCHOR_FLIPPED_SWITCH_PLAYER` |
| `tags` | array | `STEAM_DN2`, `STEAM_UP2`, `S726_LATE_2_15`, `LS3_BOOK_STAMP_MISSING`, `LS5_UNRELIABLE_START_SOURCE`, `LS7_MODEL_STALE`, `S778_1_SHARP_GAP`, `S778_2_GL_CROSSED_090` |

**`cla778.live_layer.ticket.v1`** (one line per built ticket or slip)

This extends `cla726.leg_rules.v1` with:

- `n_holds`, `anchor_flips`, `book_stamp_missing`;
- `t_build`, `t_submit`, `build_to_submit_min`;
- `n_legs_dropped_by_clock`.

Dabble lines add `t_finalize`, `n_ineligible_start`, `exp_hits`, `p16_mid` and `p15plus_mid`.

---

## 7. Promotion criteria and pre-registered tests

Nothing goes live without Blaine's yes. Accuracy items need a forward walk-forward t ≥ 3.0, every version counted in the ledger, and one untouched holdout. Backtest 05 stays first, and results from Dec 27 on stay sealed.

| ID | Type | Requirement | Pass | Fail / stop |
|---|---|---|---|---|
| **P778-A** | process (Blaine sign-off) | LS1 + LS2 + LS5 + LS6 in the builder: the submit re-quote binds, p = submit mid, verified clock, anchors re-verified | Next 10 requested tickets: every leg `quote_age_s` ≤ 120; 0 placed legs with a build-only action; every anchor flip logged and replaced by a ≥ 96c rung or the ticket returns NO_PROTECTED_ANCHOR | Any sub-96c `*PROT` leg or in-play leg on a ticket → stop and report |
| **P778-B** | process | LS8 Dabble timing | Next 10 slips: 0 legs with start < T_f + 15 min; `p16_mid` logged | Any ineligible leg → re-audit the builder |
| **P778-C** | data (prerequisite for LS3) | The pool carries `book_last_update_utc` per leg from the Odds API event payload | ≥ 95% of game-line legs stamped over 3 slates | — |
| **S778-1** | shadow, accuracy | Type-de-meaned sharp gap g* ≤ −0.03 predicts misses beyond the mid | After the holdout opens: ≥ 300 unique graded game-line legs on ≥ 10 dates; clustered z ≤ −3 vs the submit mid; same sign in both halves | z > −1 after 150 legs → close |
| **S778-2** | shadow, accuracy | Game-line legs that crossed 0.90 between build and submit underperform the submit mid | ≥ 300 legs, z ≤ −3 | z > −1 after 150 → close |
| S778-3 | shadow | LS4-held legs, re-quoted after 20 min, are calibrated at the new mid | ≥ 100 held legs: gap vs new mid within ±2 pp | gap ≤ −4 pp → lengthen the hold |
| S726-1, S696-1, M726-β | unchanged | As CLA-726 §7 | | |

---

## 8. Maya's red-team notes

1. **As-of coverage is not random.** Only 2,368 of 4,338 unique placed legs have a tracker quote. NBA props and NHL points are covered; `*PROT` legs, NHL game lines and NFL are not. The steam, age and drift results apply to the legs the tracker watches, and anchors are outside them. That is why the anchor rule (LS6) is built on the submit quote alone.
2. **The FLAT gate-pass excess (+3.0, z 2.18) is a half effect.** H1 is +5.1 and H2 +0.2. The N4 walk-forward is exactly the test of whether it carries forward, and it does not (the offset fails at z −2.04). This is not an edge.
3. **ROSE2 (+6.8 vs stale mid, 63 legs, 29 games) is mostly a measurement effect.** Against the ask actually paid it is +3.2 (z 1.11). That fits the CLA-725 pattern: the build mid is stale and the last mid is calibrated.
4. **Ask paid vs a1 mixes two clocks.** The placement ask comes from the placer and a1 from the tracker. Some of `sd` is feed difference rather than market movement. The submit-mid estimate p3 assumes the half-spread did not change.
5. **The N3 tracker panel is mostly NCAAB game legs** (10,284 of 20,136), which are blocked on live tickets. The NBA and NHL rows are shown separately. The result (dropped legs calibrated) holds in each sport except the NCAAB H2 OK → not-OK cell (−5.5, 77 legs).
6. **Injury labels are coarse.** ESPN "Day-To-Day" covers everything from probable to doubtful, the CLA-715 text field never names a status other than "not listed", and teammate news is absent. N5 can only bound the player-own effect. It cannot close the news question.
7. **The worked examples use quotes at 10:27.** They will move again before any submit, which is the point of LS1. The 3.17x / 2.83x / 2.75x figures are illustrations, not forecasts.
8. **Multiple testing.** 232 looks. The largest statistics are:
   - NHL not-OK → OK, 22 of 22 hit, z 4.34. That is capped at 100%, mostly H1, and in the NO-ceiling family the standing order bans.
   - NHL OK → OK in H2, z 3.13 (one half).
   - CORE_OK/FLAT, z 2.49 (H1).
   None survives a family-wise correction, and none is promoted.
9. **Leakage.** As-of quotes are at or before placement (CLA-715). T−3h and last quotes are pre-tip. The walk-forward offset uses only earlier dates. No Dec 27+ outcome was read.

---

## 9. Multiple-testing ledger (this brief)

| Family | Looks | Best statistic | Status |
|---|---|---|---|
| N1 steam × action | 68 | CORE_OK/FLAT +3.1 z 2.49 (H1 only) | tag only |
| N2 quote age and submit drift | 36 | pre ROSE2 +6.8 vs stale mid, z 2.13 | LS2 |
| N3 action churn T−3h → last | 84 | NHL not-OK → OK z 4.34 (22 legs, capped) | LS1 (process) |
| N4 walk-forward submit price | 12 | WF offset −2.9, z −2.04 | no offset |
| N5 injury label path | 18 | DTD NO vs T−3h mid z 2.24 | LS4 hold |
| N6 in play and floor crossing | 14 | ≥ 90 → ≥ 90, z 2.17 | LS9 |
| **Total** | **232** | | **0 promoted** |

The ledger is saved in `CLA-778_scripts/multiple_testing_ledger.jsonl`. The thread total is CLA-726's 209 plus 232, or **441 looks with 0 promotions**.

---

## 10. Sora's exploration notes (15% slot)

These are for `research/alpha_scanner/EXPLORATION_LOG.md`. I did not edit that file.

- **Anchor supply is a one-cent problem.** Five anchors flipped on a single 96 → 95c tick in two hours. **Hypothesis (to Maya):** `*PROT` asks cluster at 95–96c because makers quote in whole cents around a protected-pricing boundary, so anchor supply is mostly tick noise. Test it on the pool archive by counting 95 ↔ 96 oscillations per market per hour. If oscillation is high, submitting at a re-quote moment when the ask is 96c is legitimate under LS6, and it is not cherry-picking.
- **The sharp feed's per-type bias is itself a KPI.** NHL lines show sharp above the mid by 2.5–4.5 pp on every leg. A stable per-type offset would mean `sharp_p` is mis-built (for example, a puck-line devig on a Poisson tail) rather than that Kalshi is cheap. Track the per-type mean gap daily, which costs nothing.
- **The clock is a multiplier lever nobody prices.** Submitting before the early games start adds 15% to the posted multiplier (3.17x vs 2.75x) at the same β ≈ 0. Whether that is worth giving up the injury window is a variance-preference question for Blaine, not an edge.
- **Dead end:** stale tracker quotes as a selector, by quote age or by stale-to-submit drift. The placer's re-read already contains the information.

---

## 11. What Blaine needs to know

- **The leg filter is the same as CLA-726. What changes is when it runs.** Every leg should be re-priced and re-checked in the minute before submission, and that check decides. Half of this morning's protected anchors (5 of 10) dropped from 96c to 95c between 8:26 and 10:27 AM. A ticket built at 8:26 would have carried 5 legs the filter now blocks.
- **Price legs at the quote at submission. Don't adjust it.** Old tracker quotes (median 59 minutes) do no harm because the placer re-reads the price. A correction learned from earlier days made calibration worse.
- **Steam and injury news are holds, not edges.** Kalshi absorbs steam into the current price. A fresh injury-status change means waiting 20 minutes and re-checking. Book steam can't be checked yet, because the pool has no real bookmaker update time (its "sharp age" is always 0).
- **In-game legs stay off.** Legs bought in play hit 83% against a 90c price.
- **Today's (Dec 28) compliant ticket at the 10:27 quotes** has six anchors (White, Bridges, Bassey, Jokić, Murray, Barrett). Its posted multiple depends on when it is submitted:
  - **3.17x** before about 10:50 AM, when it can still include Army–VT;
  - **2.83x** between 11:10 AM and 2 PM;
  - **2.75x** after 2 PM.
  - P(all legs hit) at the mid is 26–30%.
  - 100X and above remain out of reach without blocked legs.
- **Today's Dabble 16 must be built from games that start after the 2:30 PM goalie check.** Army–VT, VGK–MIN and Duke–Arizona start earlier. A 16-leg slip from the remaining games expects 15.2 hits, with a **44% chance of 16/16**.
- **Nothing is promoted, and no stake or live rule changes.** Stakes stay in dollars. Three process items need your yes:
  1. the submit re-check binds, including the anchor swap rule (switch player, never a tighter or sub-96c rung);
  2. the verified-clock and Dabble start-time check;
  3. adding a real bookmaker update time to the pool so book steam can be checked.

===== END PRIOR REPORT research/claude_architect/reports/cla-778_live_and_sharp_market_integration_follow_through_on_report_c.md =====

Deliverable: write the full report as report.md inside your outputs/<task>/ folder (plus any analyze.py / variant ledger you produce).

PERSONALITY: The Architect/Professor — methodical, deep, evidence-first; designs and verifies the research that improves the model.
MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.
No "nobody can" talk; report measured progress toward the target plainly. All existing hard rules still apply.
