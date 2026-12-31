historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.

# CLA-833 Pass 3 — Failure-Mode and Post-Mortem Review: Follow-through on CLA-801 (CLA-774 / CLA-729 v3 live sharps)

**Verdict: KILL the broad G0 game-line baseline; NOMINATE only two zero-stake forward shadow rules and the audit/gate fixes.** The historical graded-leg corpus does not support broad live-parlay edge; fee-adjusted profit is negative in every available test/holdout split except the tiny NFL holdout (n=161, t=0.22) and train-regime cells. Train-selected NCAAB `G_NO_WIDTH1` (NO boosters, width ≤ 1c) improves test (+$0.0075/leg, t=0.54) but fails holdout (−$0.0119, t=−0.67); NCAAF `G_ASK_LE_93` fails test badly (−$0.0241/leg, t=−3.13; no holdout). No rule reaches `t >= 3`; no live path or production change. All metrics are historical research; nothing goes live without Blaine's approval.

## 1. Inputs, data verification, and what could be replayed

- **Named handoff exports absent:** `research/claude_handoff/real_tickets_export.csv`, `real_ticket_legs_export.csv`, and derived postmortem JSONL/CSV files are not present in this cloud worktree. The embedded CLA-801 report is used for its executed pool/jq/quote-only findings; the SHA-256-verified public graded-leg file is used as the graded-leg postmortem corpus. No ticket-level numbers are invented.
- **Dataset:** `/home/node/Projects/daex-cloud-bundles/.daex/worktrees/lane2-combo-multiplier-5fb10a73/data/kalshi_legs/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz`; SHA-256 `1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28` verified.
- **QA:** 50,022 raw rows; **50,022 retained, 0 excluded** (0 unsupported sport, 0 after 2026-12-26, 0 ticker/sport mismatch, 0 bad ask/outcome, 0 duplicate quote key). 23 ticker prefixes each map to exactly one sport; MLB has 0 rows; soccer/tennis/UFC absent. Exact `*PROT` tags: **0** (10 "PROT" substrings are surname Protas, not tags). No crossed/locked books, no non-whole-cent quotes.
- **Splits:** train ≤ 2026-09-30; test 2026-10-01..2026-11-30; historical holdout 2026-12-01..2026-12-26. Rules selected on train only; all splits reported.
- **Math:** entry = ask; taker fee per contract = `0.07 * P * (1 - P)` dollars (never ×100); profit = `outcome_hit - ask - fee`. Standard errors cluster separately by game and date; the larger available SE is reported. Strict sport isolation: every feature, rule, calibration, threshold, slip, pair test, and ladder example is per sport; no cross-sport pooling.
- **Replay limits (stated plainly):** the graded-leg file has no per-leg quote timestamp, no pool/build snapshot history, no injury-status label, no sharp-cache age, and no `*PROT`/ask ≥ 96c quotes. Therefore CLA-801's S1 quote-age, S2 flip-rate, S3 sharp-age, I1/I2 injury labels, H_PROT_WIDTH_REQUOTE recovery, R3 ticket stack, and real-pool ladder infeasibility cannot be re-executed here. What is replayed: settlement outcomes by sport/class/ask/width/lead, two-sided counterfactuals, per-sport train-selected gates, Dabble 16 simulation, pair independence, ladder thresholds, and the v4.1 gate components on synthetic unit tests. The independent CLA-801 claims remain prior executed evidence; this pass adds complementary graded-leg tests and corrects/extends the prototype gaps.

| Sport | train legs / games / dates | test | holdout | G0 train / test / holdout |
|---|---:|---:|---:|---:|
| NBA | 0 / 0 / 0 | 4,657 / 248 / 33 | 8,958 / 145 / 22 | 0 / 2,973 / 1,300 |
| NFL | 402 / 7 / 2 | 5,005 / 65 / 27 | 503 / 39 / 12 | 0 / 0 / 161 |
| NHL | 0 / 0 / 0 | 702 / 232 / 32 | 1,501 / 141 / 19 | 0 / 319 / 150 |
| NCAAB | 2,004 / 1,115 / 132 | 9,644 / 1,168 / 28 | 5,830 / 729 / 19 | 935 / 5,433 / 2,286 |
| NCAAF | 523 / 362 / 15 | 10,293 / 944 / 43 | 0 / 0 / 0 | 284 / 4,161 / 0 |
| MLB | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |

Population breaks: NBA/NHL start Oct 21 2026 (no train); NFL train is 7 player-prop-heavy games while holdout is game lines; NCAAF has no holdout; NCAAB train is the prior season; MLB absent.

## 2. Baseline G0 and train-selected pass-3 rules

**G0** is the CLA-801 v4.1-compatible game-line gate ceiling measurable here: `leg_type ∈ {game_total, game_team}`; `0.90 ≤ ask ≤ 0.95`; `ask − bid ≤ 0.08` (CLA-801 `B_WIDE_GT8C`); `quote_minutes_before_start ≥ 20` (in-play/T20 proxy). Player_yes anchors are excluded because *PROT is absent and ask < 0.96; player_no is blocked by CLA-801 `B_PLAYER_NO_CEILING`.

**G0 results (larger of game/date cluster SE):**

| Sport | Split | G0 n | Hit | Mean ask | Gap | Net $/leg | Brier | Larger SE | t |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | test | 2,973 | .9065 | .9270 | -.0205 | -$0.0252 | .0850 | .0081 | -3.11 |
| NBA | holdout | 1,300 | .9231 | .9299 | -.0068 | -$0.0114 | .0710 | .0117 | -0.97 |
| NFL | holdout | 161 | .9379 | .9264 | +.0115 | +$0.0067 | .0587 | .0300 | +0.22 |
| NHL | test | 319 | .9185 | .9216 | -.0031 | -$0.0082 | .0746 | .0154 | -0.53 |
| NHL | holdout | 150 | .8933 | .9216 | -.0283 | -$0.0333 | .0971 | .0259 | -1.29 |
| NCAAB | train | 935 | .9358 | .9260 | +.0098 | +$0.0050 | .0600 | .0111 | +0.45 |
| NCAAB | test | 5,433 | .9080 | .9269 | -.0190 | -$0.0237 | .0836 | .0055 | -4.31 |
| NCAAB | holdout | 2,286 | .9055 | .9262 | -.0207 | -$0.0255 | .0855 | .0074 | -3.44 |
| NCAAF | train | 284 | .9366 | .9221 | +.0145 | +$0.0095 | .0594 | .0152 | +0.62 |
| NCAAF | test | 4,161 | .9075 | .9235 | -.0160 | -$0.0209 | .0837 | .0070 | -2.99 |

**Train-only selection:** 24 predeclared leg variants + 9 slip variants = 594 ledger rows. Gate: n ≥ 200, games ≥ 50, dates ≥ 5, gap ≥ +0.010, net profit > 0, cluster t ≥ 1.0; lowest train Brier wins. NBA/NHL/MLB have zero train rows; NFL has 7 games/2 dates (fails support floor). Selected:

| Sport | Train-selected rule | Train n / hit / ask / gap / net / t | Test n / hit / ask / gap / net / t | Holdout n / hit / ask / gap / net / t |
|---|---|---:|---|---|
| NCAAB | `G_NO_WIDTH1` (G0 + NO boosters + width ≤ 0.01) | 384 / .9505 / .9250 / +.0255 / +$0.0207 / 1.87 | 456 / .9364 / .9240 / +.0124 / +$0.0075 / 0.54 | 320 / .9187 / .9258 / -.0071 / -$0.0119 / -0.67 |
| NCAAF | `G_ASK_LE_93` (G0 + ask ≤ 0.93) | 210 / .9381 / .9143 / +.0238 / +$0.0183 / 1.10 | 3,011 / .8967 / .9154 / -.0187 / -$0.0241 / -3.13 | 0 rows |

NCAAB's tight-1c NO rule improves test/holdout versus G0 (+0.85pp test hit, +$0.0123 test net; +1.32pp holdout hit? vs G0 .9055→.9187, +$0.0136) but holdout remains negative after fee and t<1; shadow-only. NCAAF's ask≤.93 rule loses outright on test; killed for live, shadow only. Other train-eligible NCAAB variants `G_WIDTH_1C` and `G_NO_WIDTH2` were also above gate but lost on train Brier to `G_NO_WIDTH1`.

**Per-sport explicit pass-3 rules table (`pass3_rule_table.csv`):**

| Sport | Status | Min ask | Max ask | Max width | Min lead | Allowed / vetoes |
|---|---|---:|---:|---:|---:|---|
| NBA | no train; provisional | .90 | .95 | .08 | 20m | boosters NO + core game lines YES; veto player_yes no exact *PROT/<96c, player_no, NCAAB, in-play/<20m, early >8h needs S2 re-gate, reuse ≥2c, >3 copies, same-player duplicates, stale book |
| NFL | train insufficient; provisional | .90 | .95 | .08 | 20m | same gate; no live edge claim from 7-game train |
| NHL | no train; provisional | .90 | .95 | .08 | 20m | same gate + goalies-confirmed hold (CLA-801; time proxy shadow only) |
| NCAAB | train-selected `G_NO_WIDTH1` | .90 | .95 | .01 | 20m | NO boosters only; live NCAAB block per CLA-801 B_NONCORE_OR_NCAAB remains; research/shadow only |
| NCAAF | train-selected `G_ASK_LE_93` | .90 | .93 | .08 | 20m | all G0 classes up to ask .93; test-failed; no holdout; shadow only |
| MLB | no data | .90 | .95 | .08 | 20m | blocked until forward rows exist; default guards only |

All existing hard rules: core 6 only; Protected Picks enabled on every Kalshi parlay; exact `*PROT` on every YES player prop; >= 96c anchor floor; Dabble exactly 16 legs; stakes plain dollars; auto cash-out locked OFF; capped safer ceiling switches to different player at same tier, never tighter rung.

## 3. Two-sided counterfactuals: missed legs and passed winners

**Included misses by class (excess misses = actual misses − price-implied misses):**

- **NBA:** test alt-spread NO 242 misses (excess **+55.6**), total-floor YES 155 (**+35.6**), tail-total NO 124 (**−1.5**, better than price); holdout alt-spread 148 (**+32.1**), total-floor YES 82 (**+12.4**), tail-total NO 66 (**−6.8**). Alt-spread NO is the repeated NBA failure; tail-total NO is the strongest booster class.
- **NFL:** holdout alt-spread 28 excess −0.3, tail-total NO 10 excess −0.2, total-floor YES 9 excess +0.46; only 161 G0 holdout legs; no strength claim.
- **NHL:** holdout tail-total NO 19 misses (excess **+5.3**), total-floor YES 21 (+2.9), alt-spread 12 (−3.4, better than price but only n=133 full). Test alt-spread was +2.2pp gap over ask; holdout tail-total degrades.
- **NCAAB:** holdout alt-spread 75 misses/excess +34.2, total-floor YES +28.5, tail-total NO +19.0, spread YES −6.15 (positive holdout but test was −2.6pp gap; unstable). Test classes all lose after fee except ML near 0.
- **NCAAF:** test alt-spread 624 misses/excess **+95.9**, total-floor YES 288 (**+103.9**), tail-total NO 289 (+61.1), spread YES 70 (+17.3), ML NO/YES small. Total-floor YES and alt-spread NO are the main failure classes.

**Excluded cohorts / passed winners (winners alone do not justify inclusion):**

- NBA holdout protected-star-floor YES proxy (player_yes) 2,048 rows, hit .8940 vs ask .8958 (gap −.0017, net −$0.0082), **1,831 winners**; player_no 4,057, gap −.0074, 3,622 winners; game lines ask < .90 1,004, hit .8616 vs .8713, 865 winners; in-play/T20 549, hit .8962 vs .9278 (gap −.0317), 492 winners. All excluded cohorts either lose after fee or are blocked by standing rules; admitting them does not raise hit-rate edge.
- NFL test player_yes 538, hit .9052 vs ask .8810 (+.0242 gap, +$0.0169/leg, 487 winners) is the one favorable excluded proxy, but has no `*PROT` tag, ask < .96, no train support and no holdout; do not relax `*PROT`. NFL test player_no 4,467 loses after fee (gap −.0061, 4,033 winners).
- NCAAB test game lines ask < .90: 3,607, hit .8464 vs ask .8709 (gap −.0245, 3,053 winners); width > .08: 554, hit .8917 vs .9340 (gap −.0423, 494 winners). NCAAF test ask < .90: 4,672, hit .8433 vs .8709 (gap −.0275, 3,940 winners); width > .08: 1,303, hit .8588 vs .9305 (gap −.0718, 1,119 winners). Correctly excluded.
- NCAAB holdout in-play/T20 proxy (<20 min) 1,263, hit .9184 vs .9269 (gap −.0084, 1,160 winners): still negative after fee; NCAAF test <20m 157, hit .9490 vs .9229 (gap +.0261, 149 winners) is a small positive passed-winner cell (n=157) but lead is not quote age and cannot justify relaxing in-play/T20 without CLA-801's timestamp field. Keep the block; log it.
- CLA-801/protected star floor: exact `*PROT` tags **0**; all 2,620 player_yes rows have ask < .96; 2,468 have width ≤ 4c, 152 width > 4c would be blocked by `B_PROT_YES_LT96_OR_GT4C`; no quote path available to test `H_PROT_WIDTH_REQUOTE` recovery. Prior CLA-801 evidence (75/75 at ≥96c; 45% width-failure recovery; width>4c causes 75% of *PROT failures) remains the governing result; the file cannot contradict it.
- Right-tail breakouts (`G_CORE_YES_ONLY` etc) are not a broad rescue: NBA/NCAAF YES-only negative; NCAAB spread YES holdout positive but test negative. Keep right-tail breakouts gated by same width/ask/class/calibration check and capped; no blanket boost.
- At the extreme tail, `G_ADD_PLAYER_NO` and `G_ADD_PROT_YES_PROXY` are counterfactual only; CLA-801's `B_PLAYER_NO_CEILING` and exact `*PROT` floor remain hard vetoes. The NO-ceiling lint warning is not a selector.

**Fix candidates that improve hit rate/calibration (all reported with splits, never promoted):**

- **NCAAB `G_NO_WIDTH1`** (selected on train): improves test and holdout vs G0; still negative holdout net. Best measured leg candidate.
- **NCAAB `G_WIDTH_2C`** slip variant improves 16-leg accuracy: test 22 slips/12 hits (54.5%, EV +$0.261/$1) vs G0 27/12 (44.4%, −$0.012); holdout 14/3 (21.4%, −$0.513) vs 17/4 (23.5%, −$0.464). No holdout profit; shadow.
- **NBA `D_CAP2_NO_WIDTH2`**: test slip 16/6 (37.5%, EV −$0.174) vs G0 16/3 (18.8%, −$0.596) — big test hit-rate improvement, but holdout 7/1 (14.3%, −$0.629) vs G0 7/2; not durable, keep shadow.
- **NCAAF `D_CAP2_NO_ONLY`**: train 4 slips/2 hits (50%, +$0.397), test 10/6 (60%, +$0.309) vs G0 test 10/5 (50%, +$0.090); no holdout. Shadow only.

## 4. Dabble 16-leg analysis (exact 16; no padding)

Revision rule enforced in builder: exact 16 legs or `DABBLE16_SHORT`; R3 one prop per player; per-game cap; plain dollars; auto cash-out off. All 774 simulated slips are in `dabble_slips.csv`.

| Sport / split | Variant | Full slips | All-hit (hits) | Leg hit | Mean ask | Expected all-hit/slip | Realized/expected | P(≤1 miss) | Net 16x | Fee eff | Profit/$1 | Slip t |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA test | CAP2 G0 | 16 | 18.8% (3) | .9219 | — | .4307 | .435 | .803 | 2.19 | .943 | -$0.596 | -2.74 |
| NBA test | CAP2 NO+width≤2c | 16 | 37.5% (6) | .9258 | — | .4135 | .907 | .789 | 2.28 | .942 | -$0.174 | -0.63 |
| NBA test | CAP3 G0 | 23 | 17.4% (4) | .9239 | — | .4288 | .405 | .802 | 2.20 | .943 | -$0.620 | -3.51 |
| NHL test | CAP2 G0 / CAP3 G0 | 5 / 8 | 0% / 12.5% (1) | .8875 / .9062 | — | .283 / .281 | 0 / .445 | .655/.652 | 3.25/3.28 | .918 | -$1.00 / -$0.560 | NA / -1.27 |
| NFL holdout | CAP2 G0 | 1 | 0% (0) | .8125 | — | .422 | 0 | .796 | 2.24 | .945 | -$1.000 | NA |
| NCAAB train | CAP2 G0 / CAP2 width≤2c | 12 / 11 | 50% (6) / 54.5% (6) | .9271 / .9261 | — | .326 / .323 | 1.54 / 1.69 | .704/.701 | 2.86/2.88 | .926/.922 | +$0.414 / +$0.582 | 0.97 / 1.26 |
| NCAAB test | CAP2 G0 / width≤2c | 27 / 22 | 44.4% (12) / 54.5% (12) | .9398 / .9460 | — | .423 / .409 | 1.05 / 1.33 | .797/.783 | 2.23/2.32 | .939/.935 | -$0.012 / +$0.261 | -0.06 / 1.03 |
| NCAAB holdout | CAP2 G0 / width≤2c | 17 / 14 | 23.5% (4) / 21.4% (3) | .9044 / .9018 | — | .417 / .416 | .565/.515 | .791/.791 | 2.27/2.27 | .943 | -$0.464 / -$0.513 | -1.92 / -1.98 |
| NCAAF train | CAP2 G0 / NO-only | 5 / 4 | 20% (1) / 50% (2) | .925 / .953 | — | .364 / .350 | .549/1.43 | .741/.728 | 2.61/2.69 | .931/.926 | -$0.481 / +$0.397 | -0.93 / 0.49 |
| NCAAF test | CAP2 G0 / NO-only | 10 / 10 | 50% (5) / 60% (6) | .950 / .9625 | — | .432 / .429 | 1.16/1.40 | .804/.802 | 2.19/2.21 | .944 | +$0.090 / +$0.309 | 0.25 / 0.87 |
| NCAAF test | CAP3 G0 | 13 | 46.2% (6) | .9423 | — | .419 | 1.10 | .793 | 2.26 | .944 | +$0.015 | 0.05 |

- **Exact-16, R3 and caps:** builder returns `None` (SHORT) if fewer than 16 eligible after per-game/player caps; no date was padded. NBA CAP2 NO+width≤2c is 6/16 vs 3/16 baseline, but holdout flips to 1/7; do not promote. NCAAB width≤2c improves test hit/EV and train but not holdout; still shadow only. NCAAF NO-only is positive train/test, no holdout; shadow only.
- **Fee efficiency:** 16-leg fee drag is ~5.5–8.5% of multiplier across cells (0.915–0.945). `CAP3` adds supply (NBA 16→23 full test slips, NHL 5→8, NCAAF 10→13) but generally lowers realized/expected and EV; keep CAP3 shadow-only; never fill SHORT.
- **P(≤1 miss)** at ask is ~0.65 for NHL and ~0.78–0.81 for NBA/NCAAB/NCAAF, showing 16-leg all-hit is fragile; prioritize true hit rate/calibration.

## 5. Kalshi ladder rules, combo multiplier efficiency, worked examples

**Gate math (CLA-801 v4.1, independently rebuilt):** at build, BLOCK if `ask > .99`, `width > 8c`, `ask < floor`, `ask < .96` or `width > 4c` on `*PROT YES`, any `player_no`, or YES player prop without exact `*PROT`; DEMOTE if `mid < floor`; otherwise ELIGIBLE. At placement, additionally BLOCK/HOLD on `quote_ts` missing or age >20 min (S1), re-gate early builds >8h (S2), sharp age >40 min when prob source sharp (S3), NHL goalies unconfirmed release (I1/I2; use real `goalies_confirmed` or shadow 14:30 PT proxy), `H_INJURY_LISTED` (status outside null/""/Not listed/Active), `H_INJURY_CHANGED` at placement with normalized CLEAR mapping, and `H_START_UNTRUSTED` unless start source is odds_api_commence/espn. Ladder rungs 50X/100X target posted 110x/220x; if ceiling < target, return `RUNG_INFEASIBLE` and never relax the gate. In CLA-801's real pool the capped eligible ceiling was 13.8x max (1.95x on six latest snapshots), so 50X/100X were infeasible in 103/103 snapshots.

**Projected combo efficiency at current calibrated hit rates (latest split policy; descriptive, not a promise):**

| Sport / policy / split | Example leg (ticker, side/class, outcome) | p_hat (n) | Mean ask | Max independent legs gross 50X / 100X / 250X / 500X / 1000X | With combo fee | Per-leg fee convention | Dabble 16 p^16 / ask-product16 / EV at ask payout |
|---|---|---:|---:|---|---|---|---:|
| NBA G0 holdout | `KXNBASPREAD-26DEC02CHABOS-BOS31`, NO alt-spread, hit | .9231 (1,300) | .9299 | 48 / 57 / 68 / 77 / 86 | 48 / 56 / 68 / 76 / 85 | 46 / 54 / 65 / 73 / 81 | .2778 / .3127 / -11.14% |
| NFL G0 holdout | `KXNFLGAME-26DEC06MIADEN-DEN`, YES ML, hit | .9379 (161) | .9264 | 61 / 71 / 86 / 96 / 107 | 59 / 70 / 85 / 95 / 106 | 56 / 66 / 79 / 89 / 99 | .3584 / .2943 / +21.80% |
| NHL G0 holdout | `KXNHLSPREAD-26DEC16NYICOL-NYI3`, NO alt-spread, hit | .8933 (150) | .9216 | 34 / 40 / 48 / 55 / 61 | 34 / 40 / 48 / 54 / 60 | 33 / 38 / 46 / 52 / 58 | .1645 / .2708 / -39.25% |
| NCAAB `G_NO_WIDTH1` holdout | `KXNCAAMBSPREAD-26DEC04QUINIONA-QUIN13`, NO alt-spread, hit | .9187 (320) | .9258 | 46 / 54 / 65 / 73 / 81 | 45 / 53 / 64 / 72 / 80 | 43 / 51 / 61 / 69 / 76 | .2577 / .2915 / -11.58% |
| NCAAF `G_ASK_LE_93` test | `KXNCAAFGAME-26NOV05SCSTHOW-HOW`, NO ML, hit | .8967 (3,011) | .9154 | 35 / 42 / 50 / 57 / 63 | 35 / 41 / 50 / 56 / 62 | 34 / 40 / 48 / 54 / 60 | .1748 / .2432 / -28.14% |
| MLB no data (illustrative) | no real row; illustrative ask .92, qmin 30 | .9000 (illustrative) | .9200 | 37 / 43 / 52 / 58 / 65 | 36 / 43 / 51 / 58 / 64 | 35 / 41 / 49 / 56 / 62 | .1853 / .2634 / -29.66% |

Ladder hurdles: fair all-hit probability is `1/M` (50X .02, 100X .01, 250X .004, 500X .002, 1000X .001). Under combo contract price `1/M`, fee `0.07*(1/M)*(1-1/M)` raises required all-hit probability to .02137 (50X), .010693 (100X), .004279 (250X), .002140 (500X), .001070 (1000X). Under per-leg fees, multiply each leg by `ask/(ask+fee)`. If offered ladder has more legs than `N_max` for calibrated p, **reject** (`RUNG_INFEASIBLE` / `REJECT_LADDER_EV_NEGATIVE`); never add correlated legs to reach a rung. **Capped safer ceiling rule:** if the requested player's safer ceiling rung is at exposure cap, switch to a **different player at the same ladder tier**, never to a tighter rung; if no same-tier alternative exists, reject (`REJECT_NO_SAME_TIER_ALTERNATIVE`). Worked example: at NBA holdout p=.9231 a 100X rung supports at most 57 independent legs gross; 1000X at most 86; at NHL holdout p=.8933 50X at most 34 gross/33 per-leg. At 0.92 ask fee = $0.005152 on a $1-notional contract (hit profit +$0.074848; miss profit −$0.925152; no ×100).

## 6. Exposure caps and independence requirements (plain dollars)

| Rule | Cap / threshold | Basis |
|---|---|---|
| R3 one prop per player | max 1 leg per player per ticket; aggregate same-player ≤ $50/slate | CLA-801 P5: stacked−solo negative in all 5 weeks (Dec 26 −5.6pp, z −1.27); keep as default, drop decay kill |
| Same game per ticket | max 1 leg; no same-game same-side booster stack | independence; pair excess below |
| Same-game pair correlation | no same-game same-side pair without correlation model | NBA holdout NO/NO +0.0066, YES/YES +0.0415; NCAAB test NO/NO −0.013, YES/YES +0.015; NCAAF test NO/NO +0.0139, YES/YES +0.0072; mixed mostly negative |
| Copies per ticker per slate | max 3 tickets (`LEG_SLATE_3`) | CLA-732/776 concentration control |
| Re-used leg price move | |ask − first_ask| ≥ 2c at reuse → `REPRICE_2C` (integer half-cents) | CLA-776 −8.8pp on 371 copies |
| Quote freshness | max 20 min at placement (S1 apparent; S2 re-gate >8h early builds) | CLA-801 P4/P6; S2 flip share ~2x |
| Kalshi per ticket / slate | $25 / $250 plain dollars | risk governance |
| Dabble slip / slate | exact 16 legs, max 8 per sport, ≥3 sports, $25/slip, max 4 slips/$100 slate | standing; never pad SHORT |
| Player-NO cap 2 | dropped | CLA-776 +0.06pp on 1,185 copies; CLA-801 blocks player_no entirely |
| Auto cash-out | OFF | standing |

Audit on R3 data: G0 has no player labels (game lines), while the full file has **2,475 player-prop units with >1 row and max 12 rows for one player/game**; multiple lines per player are a real stacking risk. Same-player pair test on G0 therefore has 0 pairs; CLA-801 P5's placed-leg evidence is the operative test. Add `release` constraints for NHL goalies; no padding.

## 7. Pre-bet / post-mortem audit and shadow schema

**CLA-801 prototype fixes to carry into production spec (no production edits here):**

1. Per-leg `quote_ts` must be written; `H_QUOTE_STALE` at build should not fire on missing pool quote stamp (CLA-801 defect #1; `vport` produced 0 eligible legs in 103/103 snapshots).
2. `gate()` must be pure (return fresh verdict; never append codes to leg's own lists) so placement re-gate (S2) can clear blocked codes; frozen dataclasses/immutability (defect #2).
3. NHL hold needs `goalies_confirmed` release input; 14:30 PT proxy is shadow-only (defect #3).
4. Normalize injury statuses: null/""/"Not listed"/"Active" → CLEAR; hold only listed/non-clear and test changes at placement only (defects #4). Active is not a hold.
5. S3 belongs at placement using `sharp_fetched_utc` build stamp; pool's per-leg sharp_age is 0/null (defects #5).
6. Explicit rung targets: 50X→110x posted, 100X→220x; None target is infeasible, not whole-pool; `rung_check()` (defect #9).
7. Add shadow `H_PROT_WIDTH_REQUOTE`: on *PROT YES 96–99c with width 4–8c, re-fetch once after ≥5 min; if still wide, switch player (same-tier safer ceiling, never tighter rung). CLA-801: 45% of width-only failures recover ~15 min later; 75% of *PROT failures are width, not ask<96.
8. Keep S1 quote ≤20 min as compliance plumbing; S2 re-gate >8h as outcome-backed staleness fix; LTT/NO_CEIL_LINT/UNMODELED_NO/NEWS_UNSEEN as warnings only. Require placement stamp; no stamp → `BLOCK_NO_STAMP` (Dec 25 cluster); store UTC with explicit offsets; use `held_win` vs `realized_result` separately; news hold 20 min with relist filter (`first_row` or tier escalation only).
9. Float trap: use integer half-cents for 0.02 move; this file has 15/80 exact 2c mid-tick pairs (18.75%) and 2/9 whole-cent grid pairs missed by float `>=0.02`; integer misses 0.
10. Missing fields audit: all 37,451 game-line rows have empty `player` (V1-D1 player-only check blocks every game line); G0 rows missing `team` = 16,026/18,002 (89.0%), so team-level injury check needs canonical team join from game/ticker and must fail closed. Early lead >480 min: 1,198 rows; <20 min: 9,001 rows; no crossed/locked books or non-whole-cent quotes.

**Shadow output schema (`shadow_schema.json`, `cla801gate.postmortem.v1`):** one record per proposed ticket/leg with `logged_at_utc`, `ticket_id`, product (`KALSHI_PROTECTED_COMBO`/`DABBLE_SLIP`/`SHADOW_LEG`), `ladder_tier` (`50x/100x/250x/500x/1000x` or null), sport, date, `protected_picks_enabled=true`, `auto_cashout_enabled=false`, plain-dollar `stake_dollars`, status (`PASS/BLOCK/HOLD_REQUOTE/DEMOTE/RUNG_INFEASIBLE/DABBLE16_SHORT`), `block_codes`, `hold_codes`, `flag_codes`, and per-leg: identifiers, bid/ask/fee/width, quote_minutes_before_start, quote_age_min, sharp_age_min, copy_rank, ask_first, injury status now/at build, p_hat/p_leg, stake, verdict, block/hold/flag codes. `postmortem` block (`outcome_hit`, `ticket_hit`, `held_win`, `realized_result`, `settled_at_utc`, `missed_legs`, `passed_winners`, `failure_mode`) is written only by a separate settlement job; pre-bet code never reads outcomes.

**Prototype functions (`analyze.py`, stdlib-only):** `price_gate` (v4.1 block/demote/eligible), `prot_width_requote`, `normalize_injury_status`, `injury_hold`, `quote_stale`, `sharp_stale`, `early_build_requires_regate`, `rung_check`, `poisson_binomial_probs`, `slip_from_candidates` (R3 + caps + exact 16), `pair_independence`, `ladder_math`, `postmortem_audit`, `passes_train_gate`, plus full analysis and `test_analyze.py` (16 deterministic tests; all pass). No live placement path, no network, no database, no secrets.

## 8. Promotion criteria (forward paper only; t-stat ≥ 3)

No historical result is promoted. Anything live needs Blaine's explicit approval after forward validation on new, unplayed dates, zero-stake shadow logging, and frozen rules:

1. **Leg rule per sport:** ≥ 400 forward legs, ≥ 80 games, ≥ 20 dates, ≥ 2 months; zero standing/audit/cap violations; **larger of game/date-clustered SE yields t ≥ 3.0** on net profit; hit rate > mean ask + fee and one-sided 95% cluster lower bound on hit_rate−ask > 0; Brier no worse than market-ask benchmark; no subgroup with t ≤ −1; positive monthly and leave-one-game/date-out.
2. **Kalshi ladder rung:** ≥ 30 forward paper combos per reached tier across ≥10 slates; realized all-hit rate ≥ `1/M + fee(1/M)` (or per-leg fee equivalent), ladder-level cluster t ≥ 3.0; no ladder exceeding `N_max` at calibrated p; `RUNG_INFEASIBLE` never relaxed; capped safer-ceiling substitution audited (same tier different player, never tighter).
3. **Dabble 16:** ≥ 100 forward full slips (exact 16, never padded); slip-level cluster t ≥ 3.0; realized all-hit within 2pp of `prod(p_cal_i)` and not below cluster lower bound; leg Brier/calibration reported; SHORT dates reported separately; CAP3 and width/timing variants shadow until independent forward pass.
4. **Gate/audit changes:** fixture parity/tests + shadow counts equal; S1 quote ≤20m compliance, S2 re-gate >8h, S3 sharp stale >40m at placement, I1/I2 normalized injury holds, R3 default, `H_PROT_WIDTH_REQUOTE` recovery ≥30% over ≥200 events and recovered legs hit−mid ≥ −2pp over ≥100 graded legs; any parity mismatch blocks.
5. **Audit zero-tolerance:** missing placement stamp, `*PROT` missing/mis-tag on YES player props, ask <96c on *PROT YES, width >4c on *PROT YES, in-play/<20m, stale book, auto cash-out ON, non-dollar stakes, Dabble non-16, player-only check on game lines, team check without team join, float 2c comparison all block.

## 9. Risks, limitations, verified vs hypothesized, and recommended next tests

**Risks and limitations:**

- Named ticket exports, quote snapshots, per-leg timestamps, injury labels, sharp cache, and `*PROT` ≥96c quotes are absent from this worktree; no ticket-level missed-leg/passed-winner count or *PROT width-recovery test could be reproduced here. All slips and G0 results are graded-leg corpus analysis, not live ticket fills; no real edge is claimed.
- NBA/NHL have no train rows; NFL train is 7 games/2 dates; NCAAF has no holdout; NCAAB train is prior season; MLB absent. G0 gate includes early >8h legs because lead is not quote age; S2 proxy handled in variants but not a true re-gate. Small slip counts (1–27 per cell), n=161 NFL holdout, n=150 NHL holdout limit inference.
- Exposure dollar caps and cross-sport Dabble portfolio rules (max 8/sport, ≥3 sports) are governance choices, not empirically optimized; strict sport isolation forbids cross-sport backtests. Ladder fee convention is not verified against live Kalshi combo fee rules; both gross and combo/per-leg fee conventions reported.
- CLA-801's executed prior findings (75/75 *PROT ≥96c, S2 flip share ~2x, 45% width recovery, R3 negative five weeks, 30-slip Dabble calibration, 18 port defects) remain prior evidence; no new outcome data contradicts them, but they are not re-run here.

**Verified from this pass:** SHA-256/QA/exclusions; split counts; fee/profit math; cluster SEs; 594 ledger rows; G0 baseline; two train-selected rules and out-of-sample failures; two-sided class/exclusion counterfactuals; exact-16 Dabble simulations with R3/caps; pair correlations; ladder max-leg arithmetic for 50X/100X/250X/500X/1000X; gate component behaviors and audit defects; 16/16 tests passing.

**Recommended next tests (forward, in order):**

1. Restore/re-export the missing ticket/leg JSONL and quote-path fields (`quote_ts`, `sharp_fetched_utc`, `injury_status`, `goalies_confirmed`, placement stamp) and run the v4.1 fixture parity plus ≥10 new-shadow slates; require zero parity mismatches before any gate use.
2. Forward shadow test NCAAB `G_NO_WIDTH1` leg rule and `D_CAP2_WIDTH2` slip; require ≥400 legs/≥100 slips, holdout-positive, t ≥ 3, Brier/calibration lower bound; kill if negative persists. Keep NCAAB live block until Blaine changes it.
3. Forward shadow test NCAAF `G_ASK_LE_93` (or simpler G0+NO-only if pre-registered) on untouched holdout; kill if test-like −1.9pp gap repeats; require ≥100 slips before any claim.
4. Forward test `H_PROT_WIDTH_REQUOTE` on graded *PROT quote paths: ≥200 width-only events; promote only if recovery ≥30% and recovered legs hit−mid ≥ −2pp over ≥100 graded legs; same-tier player substitution only, never tighter rung.
5. Keep S2 re-gate >8h, S1 ≤20m quote freshness, S3 sharp >40m at placement, R3 default, LEG_SLATE_3, REPRICE_2C, and all audit blocks; monitor per-sport/week with game-clustered t; do not promote any until t ≥ 3 and Blaine approval.
6. Report every new look in the multiple-testing ledger; historical dates were previously researched and cannot confirm anything. Never open Dec 27+ holdout until designated forward evaluation.

## 10. Deliverables (`outputs/daexretry1_00-cla-833/`)

- `analyze.py` — stdlib-only verified analysis: G0, train-only selection, two-sided counterfactuals, slips, pairs, ladder math, v4.1 gate components, audit, ledgers.
- `test_analyze.py` — 16 deterministic tests, all passing.
- `report.md` — this report with required first line.
- `variant_ledger.csv` — every tested leg and slip variant × 6 sports × 3 splits (594 rows).
- `failure_modes.csv` — leg-class and exclusion-reason miss/winner breakdowns.
- `dabble_slips.csv` — every simulated exact-16 slip (774 rows).
- `ladder_worked_examples.csv` — per-sport 50X/100X/250X/500X/1000X thresholds/work examples (30 rows).
- `pair_independence.csv`, `postmortem_audit.csv`, `pass3_rule_table.csv`, `shadow_schema.json`, `summary.json`.
