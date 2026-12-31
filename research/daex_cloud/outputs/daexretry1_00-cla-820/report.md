historical results can only KILL an idea or NOMINATE it for a forward paper test. Nothing goes live without Blaine's approval.

# CLA-820 Pass 3 — Explicit Leg-Selection Rules for Kalshi Protected Combos (100x/250x/500x/1000x) and Dabble 16-Leg Slips

**Research/spec/prototype only.** No bets, RFQs, orders, production edits, daemons, databases, credentials, commits, or pushes. Core 6 sports only: NBA, NFL, NHL, NCAAB, NCAAF, MLB; no soccer, tennis, UFC, or other sports. Every Kalshi parlay keeps Protected Picks enabled; exact `*PROT` is mandatory on every YES player prop; Dabble slips are always exactly 16 legs; stakes are plain dollars; auto cash-out is locked OFF; a capped safer-ceiling rung switches to a different player at the same tier and never drops to a tighter rung.

**Verdict: KILL universal broad high-ask leg selection; NOMINATE only zero-stake forward shadow evaluation of two train-selected rules and the CLA-776 live/audit gate set.** The historical graded-leg corpus confirms the standing `*PROT` ≥ 96c floor is the dominant rule (from CLA-776), confirms that fees and 16-leg multiplication erode small calibration gaps, and yields only two train-selected sport-specific candidates: NCAAB `R_NO_ONLY_TIGHT` (NO boosters + spread ≤ 1c) and NCAAF `R_NO_TOTAL_YES` (veto total-floor YES). Neither meets the forward `t >= 3` bar out of sample; no live rules are promoted. The previous failover partial report was incomplete and contained a rung-leg arithmetic error (9 legs at 0.92 is ~2.1x fair, not 100x); this report replaces it with complete arithmetic, tests, worked examples, risks, and next tests.

## 1. Inputs and data verification

- **Reference inputs:** `research/claude_handoff/real_tickets_export.csv`, `real_ticket_legs_export.csv`, and derived JSONL/CSV postmortem files named in the brief are **not present in this cloud worktree** (searched the worktree and project). The embedded CLA-776 report is used for its executed ticket/live findings; the SHA-256-verified graded-leg dataset is used as the graded-leg postmortem corpus. No ticket-level counts are invented.
- **Dataset used:** `/home/node/Projects/daex-cloud-bundles/.daex/worktrees/lane2-combo-multiplier-5fb10a73/data/kalshi_legs/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.csv.gz`; SHA-256 `1c2ae1c77fc68815651d1cb57133ef42b8ee41e9ae0ece7c909fb7845d5dca28` verified.
- **QA:** 50,022 raw rows; all **50,022 retained, 0 excluded** (0 unsupported sport, 0 dated after 2026-12-26, 0 ticker/sport mismatch, 0 bad ask/outcome, 0 duplicate quote key). All 23 Kalshi ticker prefixes map uniquely to one labeled sport (NBA 7, NFL 7, NHL 3, NCAAB 3, NCAAF 3; MLB 0 rows). No soccer/tennis/UFC rows present. Exact `*PROT` tags in tickers/sides: **0**; the 10 "PROT" substrings are player surname Protas, not tags.
- **Splits:** train ≤ 2026-09-30; test 2026-10-01..2026-11-30; historical holdout 2026-12-01..2026-12-26. Rules selected on train only; all splits reported.
- **Math:** entry = ask; taker fee per contract = `0.07 * P * (1 - P)` dollars (never ×100); profit = `outcome_hit - ask - fee`. Standard errors cluster separately by game and date; the larger available SE is reported. Strict sport isolation: every feature, calibration, threshold, threshold selection, pair test, slip test, and ladder example is computed separately per sport; no cross-sport model, ranking, calibration, or backtest.

| Sport | train legs / games / dates | test | holdout | B0 train / test / holdout |
|---|---:|---:|---:|---:|
| NBA | 0 / 0 / 0 | 4,657 / 248 / 33 | 8,958 / 145 / 22 | 0 / 2,113 / 1,477 |
| NFL | 402 / 7 / 2 | 5,005 / 65 / 27 | 503 / 39 / 12 | 0 / 0 / 261 |
| NHL | 0 / 0 / 0 | 702 / 232 / 32 | 1,501 / 141 / 19 | 0 / 288 / 203 |
| NCAAB | 2,004 / 1,115 / 132 | 9,644 / 1,168 / 28 | 5,830 / 729 / 19 | 913 / 1,928 / 2,235 |
| NCAAF | 523 / 362 / 15 | 10,293 / 944 / 43 | 0 / 0 / 0 | 246 / 3,530 / 0 |
| MLB | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |

Population breaks matter: NBA/NHL start Oct 21 2026 (no train); NFL train is 7 player-prop-heavy games while its holdout is game lines only; NCAAF has no holdout; NCAAB train is the prior 2025-26 season; MLB is absent.

## 2. Baseline B0, explicit inclusion thresholds, and pass-3 admission gate

**B0** is the CLA-776/802-compliant game-line universe measurable in this 0.85-0.95 file:

`leg_type ∈ {game_total, game_team}`, `0.90 ≤ ask ≤ 0.95`, `ask - bid ≤ 0.02`, `10 ≤ quote_minutes_before_start ≤ 360`.

It covers tail-total NO, alt-spread NO, moneyline NO boosters and total-floor/spread/moneyline YES core game lines. Player_yes anchors are excluded because no exact `*PROT` tag exists in the file and anchor ask must be ≥ 0.96; player_no ceilings are outside CLA-802 compliant families (and CLA-776 shows the player-NO cap of 2 should be dropped).

**Ordered pass-3 leg vetoes (first match blocks; record all reasons):**

1. `SPORT_OUT_OF_SCOPE`: sport not in core 6.
2. `REJECT_DATE_AFTER_CAP` / `TICKER_SPORT_MISMATCH`.
3. `PROT_MISSING` / `PROT_LT_96`: Kalshi YES player prop needs exact `*PROT`; anchor ask must be ≥ 0.96 (standing; 75/75 at ≥96c in CLA-776 §3.3). In this file no player_yes qualifies.
4. `NCAAB_LIVE_BLOCK`: per CLA-776 standing hard rule, NCAAB is blocked on live tickets and Dabble; NCAAB is still analyzed separately here for research/shadow. Lift only by explicit Blaine decision.
5. `STALE_BOOK`: no submit-time orderbook GET or book age > 30 s (CLA-776).
6. `NO_STAMP`: missing placement timestamp (CLA-776 Dec 25 cluster; 364 unstamped ticket-legs cannot be replayed).
7. `IN_PLAY_OR_T20`: in play or < 20 minutes before tip (CLA-776: −5.33 pp on 405 copies, SE 2.38; combined hard-rule replay −3.14 pp z=−1.97; shadow-until-promoted).
8. `STALE_OR_UNMODELED_SHARP`: sharp prop cache > 20 min (game line max 20 min; CLA-776). Warnings `NO_CEIL_LINT`, `UNMODELED_NO`, `NEWS_UNSEEN`, `LEG_WAVE_2`, `LTT_ALERT` do not select legs.
9. `LEG_SLATE_3`: more than 3 ticket copies of the same leg ticker in a slate (CLA-732/776 concentration control; reduces max tickets killed by one miss from 13 to 3).
10. `REPRICE_2C`: re-use with `|ask_now - ask_first| >= 0.02` (integer half-cents; CLA-776 −8.8 pp, 371 copies, SE 3.8). Treat as a fresh new-leg decision next wave, not an automatic copy.
11. `QUOTE_WINDOW`: outside 20-360 min to tip.
12. `SPREAD_GATE`: spread > sport max (≤ 0.02; NCAAB ≤ 0.01 per train-selected rule).
13. `ASK_OR_CLASS_GATE`: ask outside 0.90-0.95 or class vetoed for sport (see per-sport table).
14. `P_CAL_LT_FLOOR`: calibrated hit probability below rung floor or ladder break-even (Section 3).
15. `INDEPENDENCE`: same player or same game duplicate on a ticket; no same-game same-side boosters; no opposite-side same-game pairs without an explicit correlation model.
16. `CAP_OR_STAKE`: exposure or dollar cap exceeded (Section 5).
17. Warnings: `LEG_WAVE_2`, `NO_CEIL_LINT`, `NEWS_UNSEEN` (hold 20 min and re-run gate when news public but our snapshot older than 10 min), `LTT_ALERT`.

**Selection method:** 22 predeclared leg variants × 6 sports × 3 splits are in `variant_ledger.csv` (all rule and slip variants: 540 rows). Train-only gate: n ≥ 200, games ≥ 50, dates ≥ 5, calibration gap `hit - ask >= +0.010`, net profit > 0, cluster-robust t ≥ 1.0; lowest train Brier wins. NBA/NHL/MLB have zero train rows; NFL has 7 games/2 dates and fails the support floor. Only NCAAB and NCAAF selected a rule:

| Sport | Train-selected pass-3 rule | Train n / hit / ask / gap / net / t | Test n / hit / ask / gap / net / t | Holdout n / hit / ask / gap / net / t |
|---|---|---:|---|---|
| NCAAB | `R_NO_ONLY_TIGHT` (B0 + NO only + spread ≤ 0.01) | 392 / .9515 / .9249 / +.0266 / +$0.0218 / 2.01 | 457 / .9365 / .9239 / +.0126 / +$0.0077 / 0.56 | 505 / .9208 / .9248 / -.0040 / -$0.0088 / -0.64 |
| NCAAF | `R_NO_TOTAL_YES` (B0 + veto total-floor YES) | 217 / .9447 / .9226 / +.0221 / +$0.0171 / 1.02 | 2,912 / .9135 / .9232 / -.0097 / -$0.0146 / -1.64 | 0 rows |

- NCAAB's best measured rule is a real improvement (train +2.66pp over ask; test +1.26pp; holdout only -0.40pp, t=-0.64), but holdout net is still negative after fee and no t≥3; shadow-only. It replaces the simpler tight-spread rule with the extra NO-only condition.
- NCAAF's selected veto fails test outright; no holdout; killed for live, shadow only.
- NBA, NHL, NFL have no train-selected rule; their explicit thresholds in the table below are **provisional prior/risk guards**, not tuned on test/holdout. MLB has no rows and default guard only.

**Per-sport explicit pass-3 thresholds and vetoes (`pass3_rule_table.csv`):**

| Sport | Min ask | Max ask | Max spread | Quote window (min) | Allowed classes | Sport-specific vetoes / status |
|---|---:|---:|---:|---|---|---|
| NBA | 0.90 | 0.95 | 0.02 | 20-360 | boosters NO; core game lines YES | player_yes no tag/<96c; player_no; in-play/T20; reuse ≥2c; >3 copies; no train — provisional |
| NFL | 0.90 | 0.95 | 0.02 | 20-360 | boosters NO; core game lines YES | player_yes no tag/<96c; player_no; in-play/T20; reuse ≥2c; >3 copies; train 2 dates — provisional |
| NHL | 0.90 | 0.95 | 0.02 | 20-360 | boosters NO; core game lines YES | player_yes no tag/<96c; player_no; in-play/T20; reuse ≥2c; >3 copies; no train — provisional |
| NCAAB | 0.90 | 0.95 | **0.01** | 20-360 | **NO boosters only** (selected `R_NO_ONLY_TIGHT`) | live NCAAB block per CLA-776; total-floor YES; player props absent; in-play/T20; reuse ≥2c; >3 copies; shadow only |
| NCAAF | 0.90 | 0.95 | 0.02 | 20-360 | boosters NO; spread/ML YES | **total-floor YES vetoed**; player props absent; in-play/T20; reuse ≥2c; >3 copies; no holdout; shadow only |
| MLB | 0.90 | 0.95 | 0.02 | 20-360 | none until data | all MLB blocked until forward rows exist; no train — no data |

Baseline B0 calibration supporting the defaults (fee-adjusted, cluster-robust larger SE):

| Sport | Split | B0 n | Hit | Mean ask | Gap | Net $/leg | Brier | Larger SE | t |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | test | 2,113 | .9134 | .9266 | -.0132 | -$0.0180 | .0791 | .0086 | -2.10 |
| NBA | holdout | 1,477 | .9127 | .9287 | -.0160 | -$0.0206 | .0797 | .0156 | -1.32 |
| NFL | holdout | 261 | .9349 | .9259 | +.0090 | +$0.0042 | .0609 | .0213 | +0.20 |
| NHL | test | 288 | .9132 | .9213 | -.0081 | -$0.0132 | .0791 | .0168 | -0.79 |
| NHL | holdout | 203 | .8966 | .9205 | -.0239 | -$0.0290 | .0940 | .0218 | -1.33 |
| NCAAB | train | 913 | .9398 | .9260 | +.0137 | +$0.0089 | .0567 | .0110 | +0.81 |
| NCAAB | test | 1,928 | .9253 | .9246 | +.0007 | -$0.0041 | .0689 | .0076 | -0.54 |
| NCAAB | holdout | 2,235 | .9078 | .9259 | -.0180 | -$0.0228 | .0837 | .0105 | -2.16 |
| NCAAF | train | 246 | .9390 | .9220 | +.0170 | +$0.0120 | .0577 | .0163 | +0.74 |
| NCAAF | test | 3,530 | .9127 | .9230 | -.0102 | -$0.0152 | .0792 | .0077 | -1.98 |

Priority remains true leg hit probability and calibration over quote EV: the ask itself already sorts outcomes better than model-edge proxies in CLA-776, and any admission uses calibrated `p_cal` (or frozen sport calibration) rather than raw EV.

## 3. Kalshi protected combo ladders (100x / 250x / 500x / 1000x)

### 3.1 Exact ladder math and thresholds

For a ladder with gross payout multiplier `M ∈ {100, 250, 500, 1000}` and legs `i=1..N` with calibrated hit probabilities `p_i`:

- Fair all-hit probability at zero fees: `Π p_i ≥ 1/M`.
- Under the standing combo-contract fee convention from prior work (`price P = 1/M`, taker fee `f(P) = 0.07 P (1-P)` per contract), non-negative EV requires `Π p_i ≥ 1/M + f(1/M)`. For M=100 the hurdle is `0.010693` (93.5x effective), M=250 `0.004279`, M=500 `0.002140`, M=1000 `0.001070`.
- If Kalshi charges fees per leg instead, multiply each leg's effective factor by `ask_i/(ask_i+fee_i)`; equivalently require `Π p_i * Π(ask_i/(ask_i+fee_i)) ≥ 1/M`.
- Equal-p maximum independent legs: `N_max_gross = floor(ln(1/M)/ln(p))`, `N_max_combo_fee = floor(ln(1/M + f(1/M))/ln(p))`, `N_max_per_leg_fee = floor(ln(1/M)/ln(p * ask/(ask+fee)))`.
- If the offered ladder has more legs than `N_max` at calibrated p, **reject** (`REJECT_LADDER_EV_NEGATIVE`); never fill a ladder by adding correlated legs or dropping to a tighter rung.

**Correction to the partial previous report:** its "6-9 legs for 100x / 8-11 for 250x / 10-13 for 500x / 12-14 for 1000x at p≈0.92-0.96" is mathematically impossible: at 0.92, 9 legs give 0.92^9=0.472 (fair ~2.1x, not 100x). At these high prices, 100x requires ~42-68 legs depending on sport; 250x ~50-81; 500x ~56-92; 1000x ~63-102. The correct table is below. If Kalshi's rung actually uses fewer legs, the platform is either sourcing lower-probability legs outside this 0.85-0.95 file or the rung multiplier is not a simple product payout; do not assume fair value without checking.

### 3.2 Ladder thresholds per sport and worked examples

For each sport use the selected pass-3 policy (`R_NO_ONLY_TIGHT` NCAAB, `R_NO_TOTAL_YES` NCAAF, B0 provisional NBA/NFL/NHL; MLB illustrative only) and its latest available split's realized hit rate as example `p` (descriptive only, not a promotion). Every worked example uses ask 0.92 for the concrete fee example: fee = `$0.005152`, net cost `$0.925152`, hit profit `+$0.074848`, miss profit `-$0.925152` per $1-notional contract.

| Sport (policy, split) | Example real leg (ticker, side/class, outcome) | p_hat (n) | Mean ask | Max legs **gross** 100x/250x/500x/1000x | Max legs **combo fee** | Max legs **per-leg fee** | Dabble 16: p^16 / ask-product16 / EV at ask-implied payout |
|---|---|---:|---:|---|---|---|---:|
| NBA (B0, holdout) | `KXNBASPREAD-26DEC02CHABOS-BOS31`, NO alt-spread, hit | .9127 (1,477) | .9287 | 50 / 60 / 68 / 75 | 49 / 59 / 67 / 74 | 47 / 57 / 64 / 71 | 0.2317 / 0.3061 / -24.30% |
| NFL (B0, holdout) | `KXNFLGAME-26DEC06MIADEN-DEN`, YES moneyline, hit | .9349 (261) | .9259 | 68 / 81 / 92 / 102 | 67 / 80 / 91 / 101 | 63 / 76 / 85 / 95 | 0.3404 / 0.2916 / +16.75% |
| NHL (B0, holdout) | `KXNHLSPREAD-26DEC08CHIPIT-CHI3`, NO alt-spread, hit | .8966 (203) | .9205 | 42 / 50 / 56 / 63 | 41 / 49 / 56 / 62 | 40 / 48 / 54 / 60 | 0.1743 / 0.2657 / -34.40% |
| NCAAB (`R_NO_ONLY_TIGHT`, holdout) | `KXNCAAMBSPREAD-26DEC03WEBUTU-UTU22`, NO alt-spread, hit | .9208 (505) | .9248 | 55 / 66 / 75 / 83 | 54 / 66 / 74 / 82 | 52 / 62 / 70 / 78 | 0.2670 / 0.2860 / -6.64% |
| NCAAF (`R_NO_TOTAL_YES`, test) | `KXNCAAFGAME-26NOV05SCSTHOW-HOW`, NO moneyline, hit | .9135 (2,912) | .9232 | 50 / 61 / 68 / 76 | 50 / 60 / 67 / 75 | 48 / 57 / 64 / 72 | 0.2350 / 0.2782 / -15.54% |
| MLB (no data — illustrative) | No real MLB rows; illustrative ask 0.92, bid 0.91, qmin 30 | .9000 (illustrative) | .9200 | 43 / 52 / 58 / 65 | 43 / 51 / 58 / 64 | 41 / 49 / 56 / 62 | 0.1853 / 0.2634 / -29.66% |

Reading these examples:

- At 0.92 ask, the concrete leg fee is `$0.005152`; an all-hit 16-leg slip from NBA holdout B0 has p^16=23.17% versus ask-product 30.61%, i.e. ~24% negative EV at ask-implied payout. Only NFL holdout (tiny n=261, 2 slips) and NCAAB selected rule test are near/above price; NCAAB holdout still -6.64% slip EV and holdout leg net -$0.0088/leg.
- Ladder caps are strict: at the NBA holdout p=.9127 a 500x ladder cannot exceed 68 independent legs gross (67 with combo fee, 64 if per-leg fees compound); at NHL holdout p=.8966 a 100x ladder cannot exceed 42 gross/41 combo fee/40 per-leg. If Kalshi offers more legs at that rung, reject at the gate. For a **ceiling rung at cap**, substitute a different player at the same rung/tier; never tighten that player's rung or add a correlated leg (`REJECT_NO_SAME_TIER_ALTERNATIVE`).
- Protected star floors: no YES player prop in this 0.85-0.95 file has exact `*PROT` or ask ≥ .96; under the standing rule all are vetoed. CLA-776's 75/75 at ≥96c remains the single strong promoted rule; news/timing does not rescue `<96c` (−3.9 to −7.6 pp in CLA-776).
- Right-tail breakouts / extreme boosters: B0 class results show alt-spread NO is the main failure in NBA and NCAAF test (removing it, `R_EXCL_ALT_SPREAD_NO`, improves profit in those cells but remains negative), while tail-total NO is strongest in NBA/NCAAF and fails in NHL holdout. Right-tail YES-only is negative in NBA, NCAAB, NCAAF; NFL holdout 53-leg slice and NHL test 54-leg slice are small flips (not promotable). Keep boosters independent, apply same gate and caps to all.

## 4. Dabble 16-leg slips

**Rules:** exactly 16 legs, never padded; if fewer than 16 eligible and independent legs exist, return `SHORT`/reject. All legs pass their sport's pass-3 gate, standing `*PROT` rule, quote window, freshness, and independence checks. Provisional portfolio rules (governance, not backtested across sports due strict sport isolation): max 8 legs per sport; at least 3 sports represented; max 1 leg per player and max 1 per game per slip; no same-game same-side pair. All stakes plain dollars; auto cash-out OFF; NCAAB live block per CLA-776 (research shadow separately).

Per-sport daily 16-leg slip backtests (each sport independent; mid-descending candidate selection, cap per game enforced, deterministic tie-break, exact 16 or no slip):

| Sport / split | Variant | Full slips | All-hit rate (hits) | Leg hit | Mean ask | Expected all-hit/slip (prod ask) | Realized/expected | Net 16-leg multiplier | Fee efficiency | Profit per $1 slip | Slip t (date) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA test | CAP2 B0 | 15 | 20.0% (3) | .9250 | .9484 | .4283 | .4669 | 2.21 | .9439 | -$0.5660 | -2.44 |
| NBA test | CAP3 B0 | 21 | 19.0% (4) | .9256 | .9484 | .4283 | .4448 | 2.21 | .9439 | -$0.5825 | -3.03 |
| NBA test | CAP2 NO-only | 15 | 40.0% (6) | .9333 | .9466 | .4161 | .9614 | 2.27 | .9421 | -$0.1188 | -0.41 |
| NBA test | CAP2 NO+ask≥.93 | 13 | 46.2% (6) | .9471 | — | .4211 | 1.0960 | 2.24 | .9428 | +$0.0168 | 0.05 |
| NBA holdout | CAP2 B0 / CAP3 B0 / NO-only | 9 / 11 / 9 | 22.2% / 27.3% / 22.2% | .9306 / .9318 / .9306 | — | .43 / .42 / .42 | .522 / .647 / .533 | 2.23-2.25 | .943- .942 | -$0.479 / -$0.360 / -$0.466 | negative |
| NFL holdout | CAP2 B0 | 2 | 50.0% (1) | .9062 | .9497 | .4378 | 1.142 | 2.16 | .9453 | +$0.0849 | 0.08 |
| NHL test / holdout | CAP2 B0 / CAP3 B0 | 4 / 2 ; 6 / 5 | 0% / 0% | .8750 / .9062 ; .8854 / .8750 | .92 | .28 / .28 | 0 | 3.26-3.46 | .918 | -$1.00 | NA |
| NCAAB train | CAP2 B0 | 12 | 58.3% (7) | .9323 | .9310 | .3193 | 1.827 | 2.92 | .9259 | +$0.7258 | 1.63 |
| NCAAB test | CAP2 B0 | 23 | 52.2% (12) | .9429 | .9440 | .4013 | 1.300 | 2.39 | .9394 | +$0.2063 | 0.83 |
| NCAAB holdout | CAP2 B0 | 17 | 23.5% (4) | .9154 | .9473 | .4211 | .559 | 2.24 | .9428 | -$0.4691 | -1.96 |
| NCAAB holdout | CAP2 tight (≤.01) | 16 | 37.5% (6) | .9531 | .9404 | .3770 | .995 | 2.53 | .9356 | -$0.0245 | -0.07 |
| NCAAF train | CAP2 B0 / NO-only | 5 / 4 | 20% (1) / 50% (2) | .925 / .953 | .937 / .933 | .353 / .332 | .566 / 1.505 | 2.68 / 2.80 | .932 / .928 | -$0.496 / +$0.382 | -0.99 / 0.48 |
| NCAAF test | CAP2 B0 / CAP3 B0 | 10 / 12 | 50% (5) / 50% (6) | .9500 / .9427 | .9489 / .9479 | .432 / .425 | 1.157 / 1.176 | 2.19 / 2.23 | .944 | +$0.090 / +$0.100 | 0.25 / 0.30 |
| NCAAF test | CAP2 NO-only / NO+ask≥.93 | 10 / 9 | 60% (6) / 66.7% (6) | .9625 / .9653 | .948 | .429 / .436 | 1.398 / 1.530 | 2.21 / 2.17 | .944 / .945 | +$0.309 / +$0.455 | 0.87 / 1.25 |

- **Dabble 16 accuracy is dominated by the weakest leg and correlation:** 0.95^16=44.0%, 0.90^16=18.5%; 16-leg fee efficiency is 0.915-0.945 (~5.5-8.5% multiplier loss). CAP3 adds supply on NBA/NHL/NCAAF but not quality (NBA test slip profit worsens -$0.566→-$0.583, NHL 0 all-hit); keep CAP3 shadow-only, never use it to pad a SHORT date.
- **Per-sport NO-only and NCAAB tight-spread improve the 16-leg product** in test/holdout (NCAAB holdout 23.5%→37.5% all-hit, EV -$0.469→-$0.025; NCAAF NO-only test 60% vs 50%, +$0.309 vs +$0.090; NBA NO-only test 40% vs 20%, EV -$0.119 vs -$0.566) but holdout NBA remains negative and NCAAF has no holdout. Shadow only; no promotion.
- Exact-16 is enforced; dates with insufficient independent legs remain SHORT. No padding, no cross-sport mixing in these backtests.

## 5. Exposure caps and independence requirements (plain dollars)

Dollar caps are governance/risk limits, not claims of measured edge; shadow/log them. Stakes are plain dollars; auto cash-out OFF; Protected Picks enabled.

| Level | Cap / rule | Basis |
|---|---|---|
| Single leg ticker, per slate | max **3 tickets** (`LEG_SLATE_3`); at default $5/ticket = $15 max on one leg | CLA-732/776: cuts max tickets killed by one miss from 13→3 |
| Same player per ticket | max 1 leg (no PTS+REB/assists stacks); same player across tickets allowed but aggregate ≤ $50/slate | independence |
| Same game per ticket | max 1 leg; no same-game same-side booster stack; mixed-side pair needs explicit correlation model | same-game same-side excess +1.9 to +4.7pp (NBA/NCAAB/NCAAF test/holdout); NFL holdout +14.5pp YES/YES n=24; 36,019 same-game B0 pairs |
| Single player aggregate, per slate | $50 | concentration risk |
| Single game aggregate, per slate | $75 | correlation risk |
| Kalshi per ticket | $25 | plain-dollar risk cap |
| Kalshi whole slate | $250 | portfolio cap |
| Dabble slip | **exactly 16 legs**, max 8 per sport, ≥3 sports, $25/slip | standing + diversification; never pad |
| Dabble per slate | max 4 slips = $100 | plain-dollar risk cap |
| Player-NO cap 2 | **dropped** | CLA-776: 1,185 copies at +0.06pp; no benefit |
| Auto cash-out | **OFF** | standing |

Pair-independence diagnostics on B0 (joint hit minus product of asks; positive = correlated above price):

| Sport / split | same NO/NO pairs / excess | same YES/YES pairs / excess | same mixed / excess |
|---|---:|---:|---:|
| NBA test / holdout | 4,741 / -0.0035 ; 4,503 / -0.0176 | 571 / +0.0255 ; 490 / +0.0474 | 3,965 / -0.0404 ; 3,402 / -0.0340 |
| NFL holdout | 561 / +0.0179 | 24 / +0.1449 | 316 / +0.0630 |
| NHL test / holdout | 45 / -0.0037 ; 41 / +0.0040 | 0 / NA | 41 / -0.0179 ; 37 / -0.0416 |
| NCAAB test / holdout | 952 / +0.0066 ; 1,253 / -0.0393 | 268 / +0.0250 ; 593 / +0.0411 | 1,268 / -0.0242 ; 2,034 / -0.0246 |
| NCAAF test | 6,329 / +0.0206 | 525 / +0.0185 | 3,602 / -0.0235 |

**Rule consequence:** same-game same-side boosters are positively correlated vs product-of-asks; mixed opposite-side pairs are negatively correlated. Do not stack same-game same-side legs; never treat correlated legs as independent for a ladder or 16-leg product. At the Dec 25 cluster, a sub-96c `*PROT` leg reused 10 times inside an hour and a NO ceiling re-bought 7 times after an 11c adverse move caused ticket kills; `LEG_SLATE_3` and `REPRICE_2C` block those copies.

## 6. Pre-bet / post-mortem audit and shadow schema

**Audit findings verified on the graded-leg file (`postmortem_audit.csv`):**

- `*PROT` exact tags: 0 rows; thus every YES player prop in the file fails K1 if selected live. 10 PROT substrings are Protas.
- **V1-D1:** all 37,451 game-line rows have empty `player`; 13,194/13,194 B0 rows have empty player (100%). A player-only injury check would block every game-line leg. Use own-player check for anchors, team-level check for game lines; and because `team` is empty on all 19,362 game_total rows and 13,599/18,089 game_team rows (11,246/13,194 B0 = 85.2%), the team check needs a canonical team join from game/ticker and must fail closed if unavailable.
- **V1-D2:** float comparison `abs(mid2-mid1) >= 0.02` misses **15/80** exact 2c mid-tick pairs (18.75%) and **2/9** whole-cent grid pairs; integer half-cent comparison (`abs(mid_hc2 - mid_hc1) >= 4`) misses **0**. Use integer half-cents for `REPRICE_2C`.
- `qmin` ranges 0.42-1,440 min; 9,001 rows are <20 min before start and 1,316 >360 min — the CLA-776 IN_PLAY_OR_T20 and 20-360 window are material. 0 crossed/locked books, 0 non-whole-cent quotes, 0 duplicate quote keys.
- Placement stamps/UTC offsets, `NO_STAMP` block, fresh GET book age ≤30 s, teammate news hold 20 min with relist filtering (`first_row` or tier escalation only), `held_win` separate from `realized_result` are mandatory audit rules from CLA-776. Keep LTT/NO_CEIL_LINT/UNMODELED_NO/NEWS_UNSEEN as warnings only.

**Shadow output schema (`shadow_schema.json`, `cla820.legsel.v1`):** one record per proposed ticket/leg with `logged_at_utc`, `ticket_id`, product (`KALSHI_PROTECTED_COMBO`/`DABBLE_SLIP`/`SHADOW_LEG`), ladder tier (`100x/250x/500x/1000x` or null), sport, date, `protected_picks_enabled=true`, `auto_cashout_enabled=false`, `stake_dollars` plain dollars, status (`PASS/BLOCK/SHORT/SHADOW_ONLY`), `block_reasons`, `warn_reasons`, and per-leg: identifiers, leg_class, ticker, side (YES *PROT/NO), bid/ask/fee/spread, quote_minutes_before_start, p_hat/p_cal, copy_rank, ask_first/ask_now, book_age_s, lead_min, news_state, status, reasons. `postmortem` block (`outcome_hit`, `ticket_hit`, `settled_at_utc`, `missed_legs`, `passed_winners`, `failure_mode`) is written only by a separate settlement job; pre-bet code never reads outcomes.

**Prototype pseudocode (implemented stdlib-only in `analyze.py`):**

```python
def leg_admit(leg, sport_params, slate_count, first_ask):
    if leg["sport"] not in CORE6: return BLOCK("SPORT_OUT_OF_SCOPE")
    if not ticker_sport_ok(leg["sport"], leg["kalshi_ticker"]): return BLOCK("TICKER_MISMATCH")
    if leg["leg_type"] == "player_yes":
        if not leg.get("is_protected") or leg["side"] != "YES *PROT": return BLOCK("PROT_MISSING")
        if leg["ask"] < 0.96: return BLOCK("PROT_LT_96")
    if leg["sport"] == "NCAAB": return BLOCK("NCAAB_LIVE_BLOCK")
    if leg.get("book_age_s", 999) > 30: return BLOCK("STALE_BOOK")
    if leg.get("placement_stamp") is None: return BLOCK("NO_STAMP")
    if leg.get("in_play") or leg["quote_minutes_before_start"] < 20: return BLOCK("IN_PLAY_OR_T20")
    if leg.get("copy_rank", 1) >= 2 and abs(leg["ask"] - first_ask) >= 0.02 - 1e-9:
        return BLOCK("REPRICE_2C")
    if slate_count[ticker] >= 3: return BLOCK("LEG_SLATE_3")
    if not passes_sport_class_ask_spread_qmin(leg, sport_params): return BLOCK("SPORT_GATE")
    if leg.get("p_cal") is None or leg["p_cal"] < rung_floor: return BLOCK("P_CAL_LT_FLOOR")
    return WARN_IF(applicable warnings) or PASS

def ladder_admit(legs, M, p_cal_list):
    if any(not admitted): return BLOCK("LEG_BLOCKED")
    fee = 0.07 * (1/M) * (1 - 1/M)
    if prod(p_cal_list) < 1/M + fee: return BLOCK("REJECT_LADDER_EV_NEGATIVE")
    if len(legs) > floor(log(1/M + fee)/log(min(p_cal_list))): return BLOCK("TOO_MANY_LEGS")
    if any(same player or same game same-side pair): return BLOCK("INDEPENDENCE")
    return PASS
```

`analyze.py` also implements `slip_from_candidates`, `ladder_math`, `compare_sets`, `pair_independence`, `postmortem_audit`, train-only selection, and writes all ledgers; `test_analyze.py` has 13 deterministic tests covering these and the report; all pass.

## 7. Promotion criteria (forward paper only; t-stat ≥ 3)

Everything here is historical research/shadow. No live use without Blaine's explicit approval. Forward evaluation must use new games only, frozen rules, chronological walk-forward, zero-stake logging:

1. **Leg rule (per sport):** ≥ 400 forward legs, ≥ 80 games, ≥ 20 dates, ≥ 2 calendar months; zero standing-rule/audit/cap violations; larger of game/date-clustered SE yields **cluster-robust t >= 3.0** on net profit; hit rate > mean ask + fee and one-sided 95% cluster lower bound on `hit_rate - ask` > 0; Brier score no worse than market-ask benchmark; no confident subgroup with t <= -1; positive in monthly and leave-one-game/date-out checks.
2. **Kalshi ladder rung:** ≥ 30 forward paper combos per reached tier across ≥ 10 slates; realized all-hit rate ≥ required `1/M + fee(1/M)` (or per-leg fee equivalent); ladder-level profit cluster-robust **t >= 3.0**; no ladder with more legs than `N_max` at calibrated p; independence verified; ceiling-cap substitutions logged and audited.
3. **Dabble 16:** ≥ 100 forward full slips (exactly 16, never padded), slip-level cluster-robust **t >= 3.0**; realized all-hit rate within 2pp of `prod(p_cal_i)` and not below cluster lower bound; leg Brier/calibration reported; SHORT dates reported separately; CAP3 fills must pass separately before any CAP3 live use.
4. **Audit/hygiene:** `STALE_BOOK`, `NO_STAMP`, `PROT_LT_96`, exact `*PROT`, integer half-cent move, auto cash-out OFF, plain-dollar stakes, no player-only check on game lines, team join for team checks, and `NCAAB_LIVE_BLOCK` (unless Blaine changes) are zero-tolerance blockers. Warnings become gates only with forward t≥3 on ≥300 unique legs over ≥10 dates.
5. **Approval:** Blaine must explicitly approve any live promotion.

## 8. Risks, limitations, verified vs hypothesized, and recommended next tests

**Risks and limitations:**

- No ticket-level export or JSONL postmortem file exists in this cloud worktree; actual settled-ticket missed-leg/passed-winner counts from the named handoff files could not be audited. Graded-leg analysis and simulated 16-leg slips are not real tickets/fills; sportsbook/Kalshi combo quotes, line values, order-book depth, placement timestamps, injury feeds, and actual sports outcomes for MLB are absent.
- NBA/NHL have no train rows, NFL train is 7 games/2 dates, NCAAF has no holdout, NCAAB train is a prior season; no rule reaches t≥3. Small slip counts (mostly 2-23 slips per cell) limit inference; NFL holdout 2 slips and NCAAF NO-only train 4 slips are anecdotal.
- Exposure dollar caps and cross-sport diversification (max 8/sport, ≥3 sports) are governance choices, not empirically optimized; strict sport isolation prevented cross-sport backtests. Ladder fee convention is not verified against live Kalshi combo fee rules; both combo-fee and per-leg-fee limits are provided.
- `*PROT` anchors at ≥96c cannot be measured in this 0.85-0.95 file; CLA-776's 75/75 is accepted from the prior executed sample but is not re-derived here. Player-NO lint and news warnings remain warnings only.

**Verified from this pass:** SHA/filters/ticker-sport audit/exclusions; split counts; fee/profit math; cluster SEs; 540 ledger rows; B0 and train-selected results; NCAAB `R_NO_ONLY_TIGHT` and NCAAF `R_NO_TOTAL_YES` out-of-sample failure; per-sport ladder max-leg arithmetic; Dabble 16 exact-16 slip results; pair correlation signs; audit defects; 13/13 tests.

**Recommended next tests (forward, in order):**

1. **Freeze pass-3 spec and shadow-run** for ≥10 slates, zero stake: log pre-bet status, reasoning, p_cal, copy rank, book age, lead time, news state, and exact ladder/slip construction. Start with NCAAB shadow-only (live block remains per CLA-776) and NCAAF shadow-only; run NBA/NHL/NFL provisional guard logging; MLB blocked until data exists.
2. **Replay/forward-collect CLA-776 hard gate set** (IN_PLAY_OR_T20, REPRICE_2C, LEG_SLATE_3, STALE_BOOK, NO_STAMP, PROT_LT_96, NCAAB) on new slates; require blocked-vs-kept game-clustered t≥3, kept ±1pp of ask, and ticket kill test z≥2 before promotion. Measure cap-3 vs cap-2 Dabble shadow on same slates; do not fill SHORT.
3. **Forward test NCAAB `R_NO_ONLY_TIGHT`** with leg-level and 16-leg slip endpoints separately; sample ≥400 legs / ≥100 slips; compare against B0 and ask-matched placebo; stop if holdout-like negative or t≤-1 subgroup.
4. **Forward test NCAAF `R_NO_TOTAL_YES` and NO-only/high-ask shadow**; require at least one full untouched holdout window and≥100 slips before any claim; kill if test-like -1.5pp gap repeats.
5. **Fix instrumentation before next replay:** UTC stamps with explicit offsets, fractional-second parser, canonical team join (team missing on 85% B0 rows), integer half-cent mid moves, placement stamp required, and held_win vs realized_result separation. Never use data after Dec 26 until a designated holdout run is authorized.

## 9. Deliverables

- `outputs/daexretry1_00-cla-820/analyze.py` — stdlib-only SHA-verified analysis: rules, train-only selection, ladder math, slips, pair independence, audit, ledgers.
- `outputs/daexretry1_00-cla-820/test_analyze.py` — deterministic tests (13; run with unittest discover).
- `outputs/daexretry1_00-cla-820/report.md` — this report (first line required).
- `outputs/daexretry1_00-cla-820/variant_ledger.csv` — every tested leg and slip variant × sport × split (540 rows).
- `outputs/daexretry1_00-cla-820/failure_modes.csv` — included/excluded class and exclusion-reason breakdowns.
- `outputs/daexretry1_00-cla-820/dabble_slips.csv` — every simulated 16-leg slip (600 rows).
- `outputs/daexretry1_00-cla-820/ladder_worked_examples.csv` — per-sport per-tier ladder thresholds/worked numbers.
- `outputs/daexretry1_00-cla-820/pair_independence.csv`, `postmortem_audit.csv`, `pass3_rule_table.csv`, `shadow_schema.json`, `summary.json`.

**Bottom line for Blaine:** historical graded data kills broad high-ask ladder/Dabble leg selection as a guaranteed edge; it nominates only zero-stake forward paper tests of NCAAB NO-only tight-spread, NCAAF no-total-YES/NO-only shadow, and the CLA-776 live/audit guards. The standing `*PROT` ≥96c floor remains the dominant proven rule; nothing goes live without your explicit approval.
