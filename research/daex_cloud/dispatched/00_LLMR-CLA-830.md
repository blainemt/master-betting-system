# [Rerouted from Claude] CLA-830: Failure-Mode and Post-Mortem Review: Follow-through on report: CLA-802 — Implementation prototype: follow-through on CLA-770 (live and sharp-market integration of the CLA-733 compl (pass 3)

Original Claude job id: CLA-830

Follow-up pass 3: build on any earlier report on this topic, do not repeat it, and extend it with new data or tests. Topic: Follow-through on report: CLA-802 — Implementation prototype: follow-through on CLA-770 (live and sharp-market integration of the CLA-733 compliant ticket), pass 3. Review settled tickets and graded legs in JSONL/CSV postmortem files for failures connected to this topic. Build two-sided counterfactuals (missed legs and passed winners) and identify fixes that would have raised ticket hit rates. Prioritize impact on winning each parlay leg: protected star floors, right-tail breakouts, independent extreme tail-total/spread boosters, Dabble 16-leg accuracy, combo multiplier efficiency, and pre-bet/post-mortem auditing. Standing rules for this brief: scope is strictly our 6 core sports (NBA, NFL, NHL, NCAAB, NCAAF, MLB); never include soccer, tennis, UFC or other sports. Every Kalshi parlay keeps Protected Picks enabled, and *PROT stays mandatory on every YES player prop. Dabble slips are always exactly 16 legs. If a safer ceiling rung is at its exposure cap, switch to a different player rather than dropping to a tighter rung. Prioritize true leg hit probability and calibration over quote EV. Express stakes in dollars. Research/spec/prototype only: write only your report (and optional scripts/outputs beside it under research/claude_architect/reports/); never open master.db, pm.db, snapshots.db, any other SQLite database, or -wal/-shm files; never edit production code, place bets, create or accept RFQs, restart daemons, git commit, or git push. Never print secrets or API keys. Backtest only with information available before the prediction timestamp, use chronological walk-forward splits, and report hit rate, calibration, Brier score and sample sizes. Deliver concrete, implementable output: exact feature definitions, thresholds, pseudocode or prototype Python, a shadow-output schema, and promotion criteria.

Reference inputs (read-only):
- research/claude_architect/reports/cla-802_implementation_prototype_follow_through_on_report_cla_770_li.md

Derived settled-ticket data you may use (read-only CSV exports):
- research/claude_handoff/real_tickets_export.csv
- research/claude_handoff/real_ticket_legs_export.csv

REROUTE NOTE (Claude Bridge, CB-5): this brief was rerouted from the Claude Architect queue because the Claude workers are rate-limited (backoff until Dec 30 3:08 AM PT). Research/spec only. Never open master.db, pm.db, snapshots.db, odds_hist.db, any *.db/-wal/-shm, the recorder, port :8787, or live production models. Work only from the prior report(s) and derived JSONL/CSV/parquet/markdown files. No bets, no orders, no RFQs, no production edits, no daemon restarts, no git commit/push, never print secrets. Core 6 sports only (NBA, NFL, NHL, NCAAB, NCAAF, MLB). *PROT mandatory on every Kalshi YES player prop; Dabble slips exactly 16 legs; stakes in plain dollars; auto cash-out stays locked OFF. Forward promotion bar: t-stat >= 3. Nothing here goes live without Blaine's approval.

PRIOR REPORT TEXT IS EMBEDDED BELOW because this cloud lane cannot read the box filesystem. Base your follow-through on it.

===== BEGIN PRIOR REPORT research/claude_architect/reports/cla-802_implementation_prototype_follow_through_on_report_cla_770_li.md =====
# CLA-802 — Implementation prototype: follow-through on CLA-770 (live and sharp-market integration of the CLA-733 compliant ticket), pass 3

Claude Architect, Worker 2. Written Dec 28, 2026, PT. This is research, spec and prototype only:

- I placed no bets and sent or accepted no RFQs.
- I opened no SQLite database and no `-wal`/`-shm` file.
- I edited no production code, restarted no daemon, and made no commit or push.
- No secrets were read or printed.

**Holdout.** Every graded number comes from games on Dec 3–26, 2026. The Dec 26–28 pool builds were read for **pregame quotes only**, with a pool lead of at least 180 minutes. That margin absorbs the CLA-303 `start_utc` +3 h trap. No result and no in-game quote for a Dec 27+ game was opened.

**Tools.** Every number comes from inline `jq` over read-only extracts, and the programs are in `CLA-802_scripts/README.md`. `python3` needs approval in this runner. So `CLA-802_scripts/cla802_live_layer_v2.py` is a desk-checked prototype that **has not been executed** (`--selftest` has 18 cases). Its jq twin, `stage_k60_pool.jq`, **was executed**, and its rows are in `shadow_k60_pool.jsonl`.

**Personas.** Devon built the joins, the v2 port and the stage. Maya red-teamed CLA-770 and this pass (§7). Sora wrote §9.

**Scope.** Graded rows are NBA and NHL props plus NCAAB game lines (HZ), and NBA, NHL and NFL placed contracts (C765). The pool quotes cover NBA, NHL, NFL and NCAAF. NCAAB appears only where it is being excluded or used as a contrast. Nothing from soccer, tennis or UFC.

---

## 0. Bottom line

CLA-770 left four things open:

- a live-layer spec (L770-1) with no data source;
- a "sticky pick" shadow rule (S770-2) resting on a winner's-curse story nobody had tested;
- a Dabble supply problem (8 of 19 dates SHORT);
- an unexecuted prototype.

This pass tests each one on new cuts of the data on disk.

1. **There is no winner's curse in the unit pick. The risk lies in the rise itself, and that risk is NCAAB.**
   - On HZ, legs that rose 1c or more between E (about 6 h out) and the last quote hit under their last mid, whether or not they became the unit's top pick. Risen and picked: 92.3% against 95.7% (220 legs). Risen and not picked: 90.9% against 92.7% (626 legs).
   - Picking adds nothing beyond the rise (§3.1).
   - Over all risen legs, the shortfall is 91.4% against 93.4% (1,103 legs, z −2.15). It sits in **NCAAB**: 90.3% against 93.8%, z −2.32.
   - Outside NCAAB, risen legs are calibrated to the last mid in both halves (H1 −1.1 pp, H2 +0.3 pp). The CLA-765 "price memory" price, min(first mid, current mid), gains **0 Brier** there in both halves.
   - **Decision:** for allowed sports, L4 price memory becomes log-only and never sets `p_leg`.
2. **The choice of pick rule is immaterial** (§3.2). Over 1,264 units, three rules land within 0.3 pp of each other in hit rate: pick by last mid (95.1% hit), sticky pick by build mid (95.4%), and Sora's fixed shrink pick by (build + last)/2 (95.3%).
   - Every rule-versus-rule z is under 2, and H2 reverses H1 for both alternatives.
   - S770-2 stays shadow-only. Its justification is now **stability**: fewer re-quotes and swaps, and an auditable pick. It is not accuracy. The shrink pick is closed.
3. **The placer's own submits cannot feed the L770-1 steam check** (§3.3). A compliant contract placed on several tickets has submits 50 minutes or more apart on only:
   - 23 of 96 `*PROT` 96c+ anchors;
   - 12 of 247 game-line boosters;
   - 5 of 98 core game lines.

   None of the anchors has a submit inside the 50–70 minute window.
4. **The pool builds can feed L770-1, but only about 70% of the time** (§3.4, quotes only). Over 6,920 compliant pregame pool rows, a same-leg snapshot 50–70 minutes earlier exists for:
   - 72% of anchors;
   - 67% of boosters;
   - 69% of core game lines.

   The misses are build gaps (17–24% of rows) and legs that dropped out of the pool (8–10%). When the check can run, it rarely fires: a 2c move hits 3.9% of anchor rows (26 of 27 upward), 0.75% of boosters and 1.2% of core lines. 6.9% of evaluated anchor rows were below a 96c ask an hour earlier. Graded anchors that crossed up into 96c+ hit 11 of 11 (§3.3).
   - **L802-1:** the source is pool history plus last-seen retention plus a 15-minute GET poller, with a 95% coverage bar. On anchors, a move in the bid alone is a width change, not steam.
5. **A per-game cap of 3 fills more Dabble 16s and stays calibrated, but the new fills are the weak ones** (§3.5). This is a rebuild at 2:30 PM PT from as-of quotes, games tipping at 3:00 PM or later, no NCAAB.
   - **Cap 3** gives 13 full slips of 19, against 11 under the cap of 2. Slip hits are 15.38 against 15.40 expected (z −0.07), with 7 slips at 16/16 against 7.12 expected. Third-in-game legs hit 95.3% against a 95.9% mid (43 legs). There is no same-game miss clustering: 0 games with 2+ misses against 0.19 expected.
   - **The two newly filled dates** are both 6-game slates. Each went **14/16** (28 hits against 30.34 expected). Their third legs hit 7 of 9 against a 94.6% mid.
   - **D802-1 stays shadow-only.** Log a cap-3 slip beside the cap-2 slip, and leave SHORT as the live answer.
6. **The CLA-770 prototype had 8 defects. Two of them would have broken the compliant ticket** (§3.6):
   - **V1-D1:** "no injury check, so block" was applied to game lines, which have no own player. On CLA-770's own v3-kept set it blocks **292 of 335** ticket-legs (87%): every booster and core game line, plus 66 anchors.
   - **V1-D2:** the 2c REPRICE threshold compared floats. **684 of 3,856** exact 2c mid moves built from whole-cent quotes (17.7%) compute as less than 0.02 and are missed. This is the same bug family as CLA-680.

   v2 fixes all 8, adds the pool steam builder, and adds the Dabble cap-3 shadow.

**Verdict.** Nothing is promoted, no live rule changes, and the research-only hold stands. This pass:

- adds one spec item (L802-1, replacing L770-1's source);
- adds one shadow (D802-1);
- downgrades one shadow (CLA-765 L4 becomes log-only outside NCAAB);
- closes one family (shrink pick / winner's curse).

The multiple-testing ledger adds 93 looks with 0 promotions (§8).

---

## 1. What CLA-770 left open, and what this pass tested

| # | CLA-770 item | Pass-3 question | Test | Verdict |
|---|---|---|---|---|
| O1 | S770-2 sticky pick; Sora's winner's-curse mechanism | Is the risen-leg shortfall caused by *selection*, or by the rise itself? | P1: HZ rise × picked | Rise, not selection. NCAAB-driven |
| O2 | CLA-765 L4 price memory and CLA-693 (risen mids calibrated) disagree | Which holds on a third panel, and for which sports? | P1c: Brier of memory price vs last mid | L4 helps only NCAAB. Log-only elsewhere |
| O3 | Sora: shrink before picking | Does a fixed, unfitted shrink pick beat both alternatives? | P1b: three pick rules, halves | All within 0.3 pp. Closed |
| O4 | L770-1 "placer's own 60-minute path" | Does that path exist for the compliant classes? | P2: C765 first/last submit | No. Only 0–24% have 50+ minute spans |
| O5 | L770-1 coverage bar of 95% | Can the pool builds supply it? What would fire? | P3: stage `cla802.k60_pool.v1` | About 70% coverage. REPRICE 1–4% |
| O6 | Sora: Dabble supply via 3 legs per game | Does cap 3 fill SHORT dates without losing calibration? | P4: 2:30 PM as-of rebuild | Fills 2 dates, both 14/16. Shadow |
| O7 | `cla770_live_layer.py` was never executed | Does it do what the spec says? | Desk check plus counts on L765 and A1 | 8 defects. v2 written |

---

## 2. Data and method

### 2.1 Inputs (read-only; no SQLite)

`R` = `research/claude_architect/reports`.

| Short | Path | Content |
|---|---|---|
| HZ | `R/CLA-648_scripts/hz648.jsonl` | 81,641 graded quote-horizon rows (F about 11 h, E about 6 h, L = last pre-tip), Dec 3–26. NBA props, NHL props and NCAAB game lines |
| TIPS | `R/CLA-641_scripts/tips.jsonl` | Kalshi game code → tip time (PT wall clock) |
| C765 | `R/CLA-765_scripts/contracts765.jsonl` | 5,487 slate × contract rows: first and last placer mid `pf`/`pl`, `span` (minutes between the first and last submit), `np`, graded `y` |
| L765 | `R/CLA-765_scripts/l765.jsonl` | 10,953 placed legs: `lead`, `tmK`, `m60` |
| PP | `R/CLA-676_scripts/pool_panel.jsonl` | 24,577 rows from 88 pool builds, Dec 26 7:19 PM to Dec 28 4:31 AM PT. Quotes only |

### 2.2 Definitions

- **Tight**, **unit**, **clustered z**: as in CLA-770 §2.2.
  - Tight means 0.90 ≤ ask < 1, bid ≥ 0.30, width ≤ 4c, and 0 < mid ≤ ask.
  - A unit is game + player token for props, or game + `GL` for game lines.
  - z values are clustered by game for legs and by slip for Dabble.
- **Rise.** ri = mid_L − mid_E. The buckets are `up2` (≥ 2c), `up1` (1–2c), `down` (≤ −1c) and `flat`. Tolerances are ±0.0001 so that half-cent mids cannot fall through the float trap.
- **Picks in a unit** (units with at least 2 legs tight at both E and L):
  - **L-pick:** the highest last mid.
  - **E-pick (sticky):** the highest build mid.
  - **S-pick (shrink):** the highest (mid_E + mid_L)/2. The 50% shrink is fixed, not fitted.

  Every pick is scored against its own last mid, because that is the `p_leg` we would use.
- **Price memory (CLA-765 L4):** p_mem = min(mid_E, mid_L).
- **Compliant families.**
  - In C765: ANCHOR is `PROT_FLOOR_YES` with ask ≥ 0.96. BOOSTER is `TAIL_TOTAL_NO`, `ALT_SPREAD_NO` or `MONEYLINE_NO`. CORE_GL is `MONEYLINE_YES`, `SPREAD_YES` or `TOTAL_FLOOR_YES`.
  - In PP: ANCHOR is `prot_yes_floor` with ask ≥ 0.96. BOOSTER is a team, tail or game total NO, or `spread_no`. CORE_GL is `moneyline_yes` or `team_total_yes`.
  - NCAAB is always excluded.
- **k_move_60.** In integer half-cents: mid_hc(now) − mid_hc(the snapshot nearest now − 60 min inside [now − 70, now − 50] min), where mid_hc = (ask + bid) × 100. REPRICE fires at |k| ≥ 4 half-cents (2c).
- **Dabble.** The rebuild follows CLA-770 Q4:
  - build at 2:30 PM PT, using games tipping at 3:00 PM or later;
  - each leg uses its as-of HZ row, which must be tight with mid ≥ 0.90; no NCAAB;
  - best mid per unit, then at most k legs per game, then the top 16 by mid;
  - a slip counts only with exactly 16 legs, and is never padded.
- **Halves.** H1 is Dec 1–16 and H2 is Dec 17–26. No test fits a parameter, so each half replicates the other cleanly.

---

## 3. Results

### 3.1 Is the risen-leg shortfall a selection effect? (P1, P1c)

**Units with at least 2 legs, by rise and by whether the leg was the L-pick.** Brier is ×10⁴, scored at the last mid.

| Rise | Picked at L | n | Games | Hit | Last mid | z | Brier |
|---|---|---|---|---|---|---|---|
| down ≥ 1c | no | 589 | 338 | 91.5 | 91.6 | −0.09 | 779 |
| down ≥ 1c | yes | 90 | 74 | 94.4 | 94.3 | +0.07 | 516 |
| flat | no | 2,511 | 609 | 93.1 | 92.7 | +0.70 | 640 |
| flat | yes | 925 | 519 | 95.7 | 95.7 | −0.10 | 409 |
| up 1–2c | no | 626 | 351 | **90.9** | 92.7 | −1.40 | 827 |
| up 1–2c | yes | 220 | 162 | **92.3** | 95.7 | −1.97 | 718 |
| up ≥ 2c | no | 107 | 80 | **86.0** | 93.1 | −1.79 | 1,248 |
| up ≥ 2c | yes | 29 | 24 | 100 | 94.3 | +4.43* | 35 |

\* Mechanical: 29 of 29 hit against 1.65 expected misses.

**Halves.**

- Risen and not picked: H1 91.0% against 92.7% (513 legs, z −1.18); H2 88.2% against 92.8% (220 legs, z −1.83).
- Risen and picked: H1 94.1% against 95.7% (170 legs, z −0.91); H2 91.1% against 95.2% (79 legs, z −1.34).

**Price memory on all risen legs (≥ 1c, 1,103 legs).** dBr is Brier(memory price) − Brier(last mid), ×10⁴; negative favours memory.

| Cut | n | Games | Hit | Last mid | Memory price | z vs last mid | dBr (z) |
|---|---|---|---|---|---|---|---|
| All | 1,103 | 468 | 91.4 | 93.4 | 92.1 | **−2.15** | −4 (−1.54) |
| H1 | 763 | 347 | 92.0 | 93.4 | 92.1 | −1.29 | −1 (−0.40) |
| H2 | 340 | 121 | 90.0 | 93.5 | 92.1 | −1.86 | −12 (−1.75) |
| **NCAAB** | 568 | 346 | 90.3 | 93.8 | 92.5 | **−2.32** | −9 (−1.90) |
| NBA | 490 | 91 | 92.4 | 93.1 | 91.8 | −0.59 | 0 (+0.03) |
| NHL | 45 | 31 | 93.3 | 92.0 | 90.9 | +0.29 | −1 (−0.03) |
| No NCAAB, H1 | 335 | 81 | 91.9 | 93.0 | 91.7 | −0.70 | 0 (+0.07) |
| No NCAAB, H2 | 200 | 41 | 93.5 | 93.2 | 91.8 | +0.18 | 0 (−0.04) |
| Rise ≥ 2c | 158 | 106 | 89.2 | 93.4 | 91.0 | −1.50 | −15 (−1.13) |
| Last mid 97c+ | 128 | 116 | 95.3 | 97.7 | 96.5 | −1.25 | −4 (−0.90) |

**Reading.**

- **The winner's curse is not the mechanism.** If picking the leg that rose to the top were the problem, picked risers would trail unpicked ones. They don't. At 1–2c the gaps are −3.4 and −1.8 pp. At 2c+, picked risers went 29 of 29, while unpicked risers ran −7.1 pp.
- **What predicts a shortfall is the rise itself, and it lives in NCAAB.** It is the only cell past |z| 2, and the memory price is a real Brier gain only there.
- For NBA and NHL, the last mid is the right `p_leg` for a risen leg, and the memory price is worse or no better in both halves.
- This reconciles the three earlier results:
  - **CLA-693** (risen mids calibrated) is true for the sports we bet.
  - **CLA-765 L4** (−9.1 pp on risen re-placed contracts) was mostly player NO ceilings (−14.3), which are banned. Its `*PROT` cell was −11.0 with SE 11.9.
  - **CLA-770 "both moved"** is a 22–27 unit post-hoc cell.
- **Decision.** CLA-765 L4 becomes **log-only** for allowed sports: `price_memory.use_for_p_leg = false`. NCAAB is excluded from live tickets anyway, so L4 has no live role left.

### 3.2 Pick rule: last mid, sticky build mid, or shrink (P1b)

All rules are scored against their pick's last mid. Brier is ×10⁴. The last column counts units where the alternative pick differs from the L-pick (E / S).

| Cut | Units | Hit L / E / S | Last mid L / E / S | Brier L / E / S | z (E − L) | z (S − L) | Differ E / S |
|---|---|---|---|---|---|---|---|
| All | 1,264 | 95.1 / 95.4 / 95.3 | 95.6 / 95.5 / 95.6 | 462 / 435 / 448 | +1.15 | +0.71 | 178 / 86 |
| H1 | 884 | 94.5 / 95.0 / 94.8 | 95.6 / 95.5 / 95.6 | 518 / 469 / 488 | +1.89 | +1.34 | 122 / 60 |
| H2 | 380 | 96.6 / 96.3 / 96.3 | 95.5 / 95.4 / 95.5 | 329 / 355 / 355 | **−0.45** | **−0.58** | 56 / 26 |
| No NCAAB | 709 | 93.7 / 93.8 / 93.9 | 94.6 / 94.5 / 94.6 | 592 / 583 / 569 | +0.38 | +0.82 | 84 / 44 |
| No NCAAB, H1 | 459 | 92.4 / 92.8 / 92.8 | 94.7 / 94.6 / 94.7 | 707 / 670 / 669 | +1.00 | +1.00 | 50 / 25 |
| No NCAAB, H2 | 250 | 96.0 / 95.6 / 96.0 | 94.6 / 94.5 / 94.6 | 382 / 422 / 384 | −0.58 | 0.00 | 34 / 19 |
| Units with 3+ legs | 880 | 95.3 / 95.7 / 95.5 | 96.1 / 96.0 / 96.1 | 439 / 410 / 430 | +1.00 | +0.45 | 136 / 68 |

The "All" row reproduces CLA-770 Q2 and Q7 exactly: 178 differing units, z +1.15, H1 +1.89, H2 −0.45.

**Reading.** The three rules land within 0.4 pp of each other in every cut. The H1 lean reverses in H2, and Sora's prediction, that the effect grows with unit size, fails: the 3+ leg row has z +1.00, below the all-units +1.15.

- **The shrink pick is closed** as a dead end.
- **S770-2 stays shadow-only, for operational reasons.** A sticky pick means fewer swaps, a pick that was audited at build time, and none of the re-quote churn CLA-676 measured. Accuracy is not the reason, and the report no longer claims a hit-rate gain for it.

### 3.3 Is there an own-path for the compliant classes in the placer's submits? (P2, C765, no NCAAB)

| Family | Contracts | Placed ≥ 2 times | Span ≥ 50 min | Span 50–70 min | Moved ≥ 2c | Tracker steam / age |
|---|---|---|---|---|---|---|
| ANCHOR (`*PROT` 96c+) | 96 | 73 | 23 | **0** | 13 | 0 / 0 |
| BOOSTER (game-line NO) | 247 | 103 | 12 | 1 | 10 | 0 / 0 |
| CORE_GL | 98 | 27 | 5 | 0 | 3 | 0 / 0 |

**Graded moved contracts.** Each cell is n, games, then hit against the first mid → last mid:

- **Anchors:** fell 2c+ 5 · 3 · 100% (95.1 → 81.3); flat 60 · 23 · 100%; rose 2c+ 8 · 4 · 100% (92.6 → 97.3).
- **Anchors that crossed up into a 96c+ ask** (first ask < 0.96, last ≥ 0.96): 11 · 5 · **100%**. No anchor crossed down.
- **Boosters:** flat 93 · 50 · 87.1% (mid 79.4); rose 2c+ 8 · 6 · 87.5% (85.3); fell 2c+ 2 · 2 · 1 of 2.
- **Core game lines:** flat 24 · 22 · 83.3% (84.3); fell 2c+ 2 · 2 · 0 of 2.

**Reading.**

- Re-placing a leg on several tickets gives a quote path only by accident, and never at 60 minutes for anchors. L770-1 must have its own source.
- The 5 anchors whose mid "fell" 14 points kept a 96c+ ask: the *bid* disappeared. That is a width change, not steam, and all 5 hit. On anchors, a mid move driven by the bid alone must not trigger REPRICE (L802-1(c)).
- The graded moved samples (2–13 per cell) are too small for any accuracy claim.

### 3.4 Can the pool builds feed L770-1? (P3, executed stage `cla802.k60_pool.v1`, quotes only)

This uses 88 pool builds, pregame, pool lead ≥ 180 min, no NCAAB. The history lookup includes anchors below 96c, so an anchor that was cheaper an hour ago still has a path.

| Family | Rows | Legs | EVALUATED | No build in window | Leg absent from that build | Evaluated when a build exists | REPRICE (≥ 2c) | Width > 4c |
|---|---|---|---|---|---|---|---|---|
| ANCHOR | 967 | 87 | **700 (72.4%)** | 167 | 100 | 87.5% | 27 (26 up, 1 down) | 411 (42.5%) |
| BOOSTER | 4,180 | 201 | **2,800 (67.0%)** | 992 | 388 | 87.8% | 21 (16 up, 5 down) | 710 (17.0%) |
| CORE_GL | 1,773 | 69 | **1,229 (69.3%)** | 398 | 146 | 89.4% | 15 (10 up, 5 down) | 455 (25.7%) |

**k_move_60 on evaluated anchor rows, in half-cents:**

| k | −4 | −3 | −2 | −1 | 0 | +1 | +2 | +3 | +4 | +5 | +6 | +7 | +9 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Rows | 1 | 10 | 16 | 87 | 387 | 111 | 45 | 17 | 15 | 3 | 3 | 3 | 2 |

So anchors drift **up** toward tip: 199 rows moved up and 114 down. **48 evaluated anchor rows (6.9%) had an ask under 96c an hour earlier.**

**Reading.**

- **Pool history is the cheapest source for L770-1, but it misses the 95% bar on its own.**
  - "No build in window" (17–24% of rows) is build cadence: overnight gaps and irregular intervals.
  - "Leg absent" (8–10%) is pool churn (CLA-676): the leg was not in the earlier build.

  Both can be fixed without new data: keep each leg's last-seen quote after it leaves the pool, and run a GET-only poller at 15 minutes or less over the compliant legs from T − 6 h.
- **Once it can run, the check almost never changes anything.** REPRICE fires on 0.4–3.9% of rows and only re-prices: `p_leg` becomes the current mid, which is calibrated (§3.1, CLA-648, CLA-688). Its value is in the audit. It turns `NOT_EVALUATED` into `EVALUATED`, which CLA-650 showed must never be read as `PASS`.
- **Anchors that crossed up into 96c+.** Under CLA-765 L4 (memory) + R96, these 6.9% would have been cut and replaced. §3.1 (no memory gain outside NCAAB) and §3.3 (11 of 11 crossed anchors hit) both say not to. The current ask decides R96.

### 3.5 Dabble 16 with 3 legs per game (P4)

This is the 2:30 PM PT as-of rebuild on 19 slate dates, using games tipping at 3:00 PM or later, no NCAAB.

| Variant | Full slips of 19 | Exp. hits | Real hits | z (slip) | 16/16 real (exp.) | Legs: hit / mid | Leg Brier ×10⁴ |
|---|---|---|---|---|---|---|---|
| Cap 2 (**CLA-770 reproduced**) | 11 | 15.38 | 15.36 | −0.09 | 5 (5.94) | 176: 96.0 / 96.1 | 383 |
| **Cap 3** | **13** | 15.40 | 15.38 | −0.07 | 7 (7.12) | 208: 96.2 / 96.2 | 357 |
| Cap 3 only on dates SHORT at cap 2 | 13 | 15.35 | 15.15 | −0.96 | 5 (6.80) | — | — |

**Where cap 3 changes things:**

- **The 11 dates that are full at both caps:** cap 3 gets 172 hits against 169.9 expected, and cap 2 gets 169 against 169.2.
- **Third-in-game legs across all cap-3 slips:** 43 legs, 95.3% hit against a 95.9% mid.
- **The 2 newly filled dates** (Dec 4 and Dec 7, both 6-game slates):
  - each went **14/16**, against 15.03 and 15.31 expected (28 hits against 30.34, z about −1.4 over 2 slips);
  - their third legs hit **7 of 9** against a 94.6% mid.
- **Same-game misses in cap-3 slips:**
  - 43 three-leg games (37 NBA, 6 NHL): 0 games with 2+ misses against 0.19 expected; 5 games with 1+ miss against 4.53.
  - 26 two-leg games: 0 against 0.05, and 2 against 2.12.
- **Still SHORT at cap 3:** Dec 9 (6 legs), 11 (15), 13 (9) and 25 (6), plus Dec 18 and 22, which had no candidates.

**Reading.**

- On full slates, cap 3 swaps the 15th–16th best legs for higher-mid third legs from strong games. It stays calibrated and slightly improves Brier (357 against 383).
- The supply gain, though, comes entirely from thin 6-game slates, where the third leg is a weaker filler. Both of those slips lost 2 legs.
- Two slips cannot settle it either way.
- **D802-1 (shadow).** Build both the cap-2 slip (live answer, SHORT allowed) and a cap-3 shadow slip. Log both and grade both.
- The slip is always exactly 16 legs or SHORT, never padded. Cap 3 changes how the slip is built; it does not pad. It still needs Blaine's yes before any live use, because it touches the Dabble standing construction.

### 3.6 Desk check of `cla770_live_layer.py` and the v2 fixes

| ID | v1 defect | Size on our data | v2 fix |
|---|---|---|---|
| **V1-D1** | `news_own is None` → `BLOCK_NO_INJURY_CHECK` for every class. Game lines have no own player, and CLA-770 §8.7 says the news join exists only for NBA props | Blocks **292 of 335** CLA-770 v3-kept ticket-legs: all 126 boosters, all 100 core game lines, and 66 of 109 anchors. On L765 compliant-family placements, 1,187 of 1,244 | Anchors need an own-player check. Game lines need `team_injury_ok` (both teams checked). Both fail closed |
| **V1-D2** | `abs(mid − m60) >= 0.02` on floats | 684 of 3,856 exact 2c moves from whole-cent quotes (17.7%) are missed | Integer half-cents; REPRICE at \|k\| ≥ 4 |
| V1-D3 | Only NCAAB was blocked; soccer, tennis and UFC would pass | No such rows today; it is a standing-order gap | Core-6 allowlist, with NCAAB still excluded from live tickets |
| V1-D4 | `leg["tip_ts"]` assumed present. Missing → KeyError; None → TypeError | `lead` is null on 210 of 319 anchor, 124 of 606 booster and 92 of 319 core placements (mostly Dec 26 rows with no submit stamp). 5 of CLA-733's 18 one-miss legs had no clock | `BLOCK_NO_CLOCK` (fail closed) |
| V1-D5 | A crossed book (bid > ask) was not rejected | — | `BLOCK_NO_TWO_SIDED_QUOTE` |
| V1-D6 | The steam window was undefined (the caller passed `mid_60m`) | — | `k_move_60(history, now)`: 50–70 min, snapshot nearest 60 min |
| V1-D7 | `sticky_pick` logged an alternative that failed the gate | — | The alternative is taken from gated legs only |
| V1-D8 | Dabble ties fell back to input order, so results were not reproducible | — | Tie-break on (−mid_hc, leg id) |

The v2 self-test has 18 cases, including V1-D1, D2, D4 and D5, the anchor `WIDTH_CHANGE` case, the NCAAB and non-core-sport blocks, and the §3.5 cap-2/cap-3 shape.

---

## 4. Specification changes (all shadow or spec; nothing live without Blaine's yes)

### 4.1 L802-1: data source for the Kalshi own-path steam check (replaces the L770-1 source)

```
for each compliant leg in the T-6h .. T-20min window:
  (a) history = pool-build snapshots of this leg (any price, including *PROT < 96c)
              + last-seen quote retained after the leg drops out of the pool
              + GET-only poller snapshots every <= 15 min (no orders, no RFQs)
  (b) k60_hc = mid_hc(now) - mid_hc(snapshot nearest now-60min within [now-70, now-50]); else NOT_EVALUATED
  (c) anchors: if ask_c(now) == ask_c(60) and |k60_hc| >= 4 -> flag WIDTH_CHANGE (bid-side), no REPRICE
  (d) |k60_hc| >= 4 otherwise -> REPRICE: p_leg = mid_now; re-run floors (anchor ask >= 96c; core mid >= 0.90)
  (e) never boost; NOT_EVALUATED is never PASS
```

### 4.2 Other changes

- **CLA-765 L4 (price memory):** log `p_memory` and `risen_1c` for every leg. Use it as `p_leg` only if NCAAB were ever allowed. It is not allowed for live tickets, so in practice it is never used (§3.1).
- **R96** is decided on the **current** ask. A leg that crossed up into 96c+ is not cut by memory (§3.3, §3.4).
- **S770-2:** unchanged and shadow-only. Its rationale is now stability and auditability, not accuracy (§3.2).
- **D802-1:** Dabble cap-3 shadow slip beside the live cap-2 slip (§3.5).
- **Fail-closed inputs:** `BLOCK_NO_CLOCK`; anchors need `news_own`; game lines need `team_injury_ok`; crossed or one-sided books block.

### 4.3 Order at the placement second (v2, `live_leg_check`)

1. Core-6 allowlist and NCAAB block.
2. Clock: `BLOCK_NO_CLOCK`, then `BLOCK_INPLAY`.
3. Injury check: own player for anchors, team level for game lines.
4. Two-sided quote, and a re-quote no older than 120 s.
5. `HOLD_LATE` inside 20 minutes before tip; `HOLD_NEWS` if a teammate's news is less than 20 minutes old.
6. Class floors and width:
   - anchors: ask ≥ 96c; width 5–8c means re-quote once, then place at the ask;
   - core game lines: mid ≥ 0.90;
   - other classes: width > 4c means `HOLD_REQUOTE`.
7. L802-1 steam: `REPRICE`, `WIDTH_CHANGE` or `NOT_EVALUATED`.
8. Book move on game lines (L770-2): `HOLD_BOOK_MOVE`, or `SHARP_NOT_EVALUATED`.
9. p_leg = the mid at re-quote.

---

## 5. Prototype and shadow-output schemas

### 5.1 Files (`CLA-802_scripts/`)

- **`cla802_live_layer_v2.py`** (stdlib only, **not executed**):
  - `live_leg_check`, `k_move_60`, `price_memory_flag`, `sticky_pick`;
  - `dabble_build`, which returns `primary` (cap 2) and `shadow_cap3`;
  - `shadow_row`, and `pool_k60_rows` (the Python twin of the jq stage);
  - `--selftest` (18 cases) and `--pool-k60 <pool_panel.jsonl>`.
- **`stage_k60_pool.jq`** (**executed**). It wrote `shadow_k60_pool.jsonl` (6,920 rows). The check values are in the README.
- **`p1_rows.jsonl`** and **`p4_dabble_asof_legs.jsonl`**: reusable panels for M770-1, S770-2 and D802-1 re-runs.

### 5.2 `cla802.live_layer.v2`: one row per compliant leg per requested ticket

This extends `cla770.live_layer.v1`. Every v1 key is kept, and the new or changed keys are:

| Key | Type | Meaning |
|---|---|---|
| `schema` | string | `cla802.live_layer.v2` |
| `sport` | string | Must be in the core 6; NCAAB is blocked for live tickets |
| `clock_status` | string | `SCHEDULE`, or `MISSING` (gives `BLOCK_NO_CLOCK`) |
| `ask_c`, `bid_c`, `width_c` | int | Whole cents |
| `k_move_60_hc` | int or null | Half-cents |
| `ask_move_60_c` | int or null | Used for the anchor `WIDTH_CHANGE` test |
| `k60_source` | string | `POOL`, `LAST_SEEN`, `POLLER` or `PLACER` |
| `k60_age_min` | int | Age of the reference snapshot (50–70) |
| `steam_status` | string | `EVALUATED`, `NOT_EVALUATED_NO_BUILD`, `NOT_EVALUATED_LEG_ABSENT` or `NOT_EVALUATED` |
| `news_status` | string | `OWN_CHECKED`, `TEAM_CHECKED` or `NOT_EVALUATED` |
| `anchor_crossed_96` | bool | Ask was under 96c in the reference snapshot (log only) |
| `price_memory` | object | `{risen_1c, p_memory, use_for_p_leg}`; `use_for_p_leg` is false outside NCAAB |
| `width_action` | string | `OK`, `REQUOTE_ONCE_THEN_ASK` (anchors, 5–8c) or `HOLD_REQUOTE` |
| `action` | string | v1 actions plus `BLOCK_NO_CLOCK`, `BLOCK_NON_CORE_SPORT`, `BLOCK_NO_TWO_SIDED_QUOTE` and `WIDTH_CHANGE` (flag) |
| `p_leg`, `outcome` | number, int | As in v1; `outcome` is filled by the post-mortem job |

`cla802.k60_pool.v1` is the stage output. It is a per-build feature row that the parlay builder and the pre-bet audit can join on `leg` + `b`. Its fields:

- `leg`, `fam`, `sp`, `gk`, `b`, `bp`, `lead_pool`;
- `ask_c`, `bid_c`, `width_c`, `mid_now`;
- `m60`, `m60_age_min`, `k_move_60_hc`, `steam_status`;
- `reprice`, `anchor_crossed_96`, `width_action`.

`cla802.dabble16.v2` (one row per slate) holds:

- `build_pt` (14:30), `n_games_after_build`;
- `primary` and `shadow_cap3` blocks, each `{status: OK_16 | SHORT(n), legs[]: {leg, game, sport, mid_hc}, exp_hits_mid}`;
- `third_legs[]` (the cap-3 legs that were third in their game);
- `n_replaced_recheck`, and later `hits_primary` and `hits_shadow`.

Readers:

- the **parlay builder** reads `action`/`p_leg`;
- the **Dabble builder** reads `primary` only;
- the **pre-bet audit** checks that no leg has `steam_status` or `news_status` read as `PASS` when it is `NOT_EVALUATED`;
- the **post-mortem** joins `outcome`.

---

## 6. Promotion criteria and pre-registered tests

These need a forward walk-forward t ≥ 3.0, every version counted in the ledger, and one untouched holdout. Backtest 05 stays first, and Dec 27+ results stay sealed until it runs.

| ID | Type | Pass rule | Stop rule |
|---|---|---|---|
| **L802-1** steam source | spec (coverage) | `steam_status=EVALUATED` on ≥ 95% of compliant legs over 10 slates. REPRICE legs: \|hit − mid_now\| ≤ 2 pp on ≥ 150 legs. `WIDTH_CHANGE` anchors: hit ≥ ask − 1 pp on ≥ 50 legs | Coverage < 85% after 5 slates with the poller on → fix the poller before any steam rule is discussed |
| **L4-log** (CLA-765 L4 downgrade) | log | None (never used for `p_leg` on allowed sports) | Re-open only if a forward non-NCAAB window of ≥ 500 risen legs shows Brier(memory) < Brier(mid) with z ≤ −3 |
| **S770-2** sticky pick | shadow (operational) | Report swap and re-quote counts saved per slate. No accuracy claim | Retire if the re-pick is ahead by z ≥ 1 after 150 differing units (unchanged) |
| **D802-1** Dabble cap 3 | shadow | Over ≥ 30 forward slates where the cap-3 and cap-2 slips differ: cap-3 real − expected ≥ −0.2 hits per slip, and third legs \|hit − mid\| ≤ 2 pp on ≥ 150 legs. Thin-slate (≤ 7 games) fills are reported separately, and they must pass on their own before cap 3 is used to fill a SHORT date | Third legs ≥ 3 pp under the mid after 100 legs → retire |
| **M770-1** | monitor (unchanged) | NBA 97c+ at build-time quotes | — |
| v2 prototype | engineering | `--selftest` PASS; `--pool-k60` output equal row for row to `shadow_k60_pool.jsonl` (6,920 rows; anchors EVALUATED 700, REPRICE 27) | Any mismatch → fix before use |

---

## 7. Maya's red-team notes

1. **HZ is not the compliant universe.** §3.1–3.2 are NBA and NHL standard props plus NCAAB game lines. They speak to the *mechanism* (rise against selection, memory against last mid). They do not measure anchors or boosters directly. §3.3 is the only graded compliant evidence, and its moved cells are 2–13 contracts.
2. **NCAAB carries 3,177 of the 5,804 P1 legs.** Pooled statements are NCAAB-weighted, which is why every pooled result is also shown without NCAAB.
3. **The 29 of 29 cell (up 2c+, picked) is mechanical** at 1.65 expected misses. It is not evidence of a positive selection effect. My claim is only that picking does not make the rise worse.
4. **The pool panel covers 1.4 days** (Dec 26–28) of builds, so coverage percentages could change with build cadence. The 180-minute lead filter also drops the near-tip rows where placements cluster. Coverage there could be higher (more frequent builds on game day) or lower (churn near tip). L802-1's forward bar measures it directly.
5. **D802-1's supply gain rests on 2 slips,** and the only negative cell (14/16 twice) was found after looking. It is counted, and it sets the stop rule. It does not set the rule itself. No threshold (for example a minimum number of games) was tuned.
6. **The V1-D1 count uses CLA-770's own Q1 table** (tmK null on 66 anchors, and on all game lines). If the production injury source is team-level, the live blocking would be smaller. The fix is still required, because the code must not depend on a join that exists only for NBA props.
7. **No fitted parameters.** The 2c and 1c thresholds, the 50–70 minute window, the 2:30 PM build, the 3:00 PM game cut, cap 3 and the 50% shrink are all fixed choices taken from earlier briefs or the standing orders.
8. **Reproduction gates passed before any new cell was read:** P1b reproduces CLA-770 Q2/Q7 exactly, and P4 cap 2 reproduces CLA-770 Q4 exactly (11 full, 15.38 / 15.36, 176 legs, median age 137 min).

---

## 8. Multiple-testing ledger (this brief)

| Family | Looks | Best statistic | Status |
|---|---|---|---|
| P1 rise × picked (winner's curse) | 35 | z −1.99 (risen, not picked); +4.43 mechanical | mechanism closed |
| P1b pick rule L / E / S | 14 | z +1.89 (E − L, H1), reverses in H2 | S770-2 operational shadow; shrink closed |
| P1c memory price on risen legs | 26 | z −2.32 (NCAAB); non-NCAAB dBr 0 | L4 log-only |
| P2 compliant own-path moves | 11 | 11 of 11 up-crossed anchors (z +1.35) | descriptive |
| P3 pool k60 coverage | 0 | coverage 67–72% | spec L802-1 |
| P4 Dabble cap 2 / 3 / fallback | 7 | z about −1.4 (fallback-filled slips) | D802-1 shadow |
| **Total** | **93** | | **0 promoted** |

The live/sharp sub-index gains one closed family (selection winner's curse / shrink pick) and one shadow (Dabble cap 3).

---

## 9. Sora's exploration notes (15% slot)

These are for `research/alpha_scanner/EXPLORATION_LOG.md`; I did not edit that file.

- **Anchors drift up into tip.** On evaluated pool rows, 1c+ moves split 199 up and 114 down over an hour, and 6.9% of rows crossed into a 96c+ ask. **Hypothesis (to Maya):** 96c+ anchor supply rises in the last 3 hours because makers tighten toward 99c. CLA-765 put the supply peak at 3–6 h. This can be tested on the pool panel with quotes only, and it decides whether the R96 refill window should move later.
- **The bid side of a 96c+ `*PROT` book carries no information.** Five anchors kept a 96c+ ask while the bid collapsed (mid −14 pts), and all hit. CLA-770 had 27 of 27 wide-book anchors hit. **Testable:** on graded placed anchors, compare hit against the ask by bid bucket (≥ 0.92, 0.85–0.92, < 0.85). If the bid tells us nothing, the mid is the wrong `p_leg` for anchors, and ask − 1c is better.
- **Dabble's binding constraint is thin slates, not accuracy.** Cap 3 helps only on 6-game slates, which is exactly where the third leg is weakest. **Idea:** on thin slates, fill from a second *market type* in the same game (for example an NHL team total floor alongside a skater floor) rather than a third player. This needs the CLA-751 same-team coupling check first.
- **Dead end:** shrinking toward the build mid before picking. The three pick rules land within 0.4 pp in every cut.

---

## 10. What Blaine needs to know

- **Late price rises are only a warning sign in college basketball.** For NBA and NHL, a leg whose price rose since the morning still hits at its current price, so the current price is the right one to use. The "use the lower, earlier price" idea from earlier research helps only in college basketball, which you don't bet live. I've made it log-only.
- **How we pick the best leg per player doesn't matter for accuracy.** Picking by the latest price, the morning price, or an average gives the same hit rate within half a point. Keeping the morning pick is still sensible because it means fewer last-minute swaps.
- **Your protected anchors and game-line boosters still have no live price watch.** The pool builds could cover about 70% of them today. To reach 95% we would need a read-only price check every 15 minutes, which is spec only and needs your approval. When the watch did fire on the pool data, it almost never changed a decision: 1–4% of legs would have been re-priced, and none would have been boosted.
- **Allowing 3 legs per game in Dabble 16s fills 2 more slates (13 of 19 instead of 11) and stays accurate overall.** But both extra slips came from thin 6-game nights and went 14/16. I've logged it as a shadow slip beside the normal one; it doesn't replace SHORT. Slips stay exactly 16 legs, never padded.
- **The earlier live-check prototype would have blocked almost every legal leg.** It required a player injury check on game lines, which have no player, and it missed about 1 in 6 two-cent price moves through a rounding bug. The new version fixes both and six smaller issues. It is research code only.
- Nothing promoted, no live code touched, no stakes changed. Stakes stay in dollars (the placer defaults to $5 per ticket, and the stake is always passed explicitly).

===== END PRIOR REPORT research/claude_architect/reports/cla-802_implementation_prototype_follow_through_on_report_cla_770_li.md =====

Deliverable: write the full report as report.md inside your outputs/<task>/ folder (plus any analyze.py / variant ledger you produce).

PERSONALITY: The Architect/Professor — methodical, deep, evidence-first; designs and verifies the research that improves the model.
MINDSET: WE hit the targets — 75%+ main-line accuracy, then near-perfect alt lines.
No "nobody can" talk; report measured progress toward the target plainly. All existing hard rules still apply.
