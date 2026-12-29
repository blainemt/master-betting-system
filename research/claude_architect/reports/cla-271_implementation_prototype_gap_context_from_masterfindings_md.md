# CLA-271 — Implementation prototype: Gap context (price-capped leg probability, quote-width audit estimate, drift state, RFQ price predictor)

Chief Quant and Pre-Live Auditor run, 2026-12-27 (9:10–9:30 AM PT). Research and prototype only. No bets, RFQs, database reads, production edits, commits or pushes.

## Executive summary

1. **A working prototype now exists and was executed.** `CLA-271_scripts/cla271_gap_context.py` (Python 3.13, standard library) turns the CLA-181 and CLA-208 specifications into one module with 32 passing unit tests and four replay outputs. Earlier briefs on this topic could not run Python; this one did.
2. **It reproduces the earlier jq results exactly.** Eleven check values from CLA-181 and CLA-208 match to the printed digit (section 5.1).
3. **The NCAAB price cap holds on quotes taken 3 hours before tip, the time tickets are actually built.** On 1,847 forward legs (Dec 17–23) the capped probability cuts the calibration gap from −3.8 pp to −1.0 pp and the Brier score from 0.0810 to 0.0766 (change −0.0044, z −4.0). The 0.90 screen keeps 1,527 legs that hit 93.7%; the 320 it drops hit 79.1%.
4. **One promotion check from CLA-208 is too brittle to use as written.** Replayed on 3-hour quotes, the four checks pass 7 of 10 evaluable six-date windows. Check 3 fails three times because one date showed a screen lift of 0.99 pp against a 1.00 pp bar. Section 8 proposes a pooled form.
5. **The drift monitor should be a display, not a switch.** Its roll-back alert fired on two NCAAB dates, and the cap was calibrated on both (+1.0 and 0.0 pp). The NCAAB model has been 2.3 to 5.5 pp over-confident on every build date since Dec 8: a level bias, not drift.
6. **Protected star floors remain the weakest class and this feed cannot price them.** Placed protected YES floors asked under 96c hit 80.9% against an 87.4c ask (687 legs, Dec 17–26); those at 96c or more hit 89 of 89. The tracker logs no `*PROT` quotes, so the builder must supply them.
7. **Pre-live audit finding:** the production gate's mandatory-`*PROT` check is off unless the caller asks for it (`preplacement_gate.py:2068`, `2416–2428`). The ledger holds 89 unprotected NBA and NFL YES props on 29 tickets placed Dec 25–26.
8. **No NCAAB games are in today's tracker**, so the cap gets no fresh forward day. Shadow rows for today's 1,310 NBA and NHL legs were written before any of those games started.

## 1. What was built

All files are in `research/claude_architect/reports/CLA-271_scripts/`.

| File | Content | Executed |
|---|---|---|
| `cla271_gap_context.py` | The module: leg features, ranking, five-leg check, drift state, RFQ price predictor, ticket audit row, Dabble 16-leg check, promotion checks, and the `replay` and `today` commands | Yes |
| `test_cla271_gap_context.py` | 32 unit tests | Yes, all pass |
| `ticket_replay.py` | Runs the leg and ticket functions over 224 real placed tickets | Yes |
| `print_tables.py` | Prints `res_replay.json` as text tables | Yes |
| `res_replay.json`, `res_ticket_replay.json`, `res_today_2026-12-27.json` | Result summaries behind every number in section 5 | Output |
| `shadow_legs_replay.jsonl` (3,550 rows) | Leg rows, forward window, 3-hour quotes | Output |
| `shadow_drift_replay.jsonl` (49 rows) | One drift state per sport per build date | Output |
| `shadow_rfq_replay.jsonl` (169 rows) | One row per scored combo fill | Output |
| `shadow_tickets_replay.jsonl` (224 rows) | One audit row per placed ticket | Output |
| `shadow_dabble_replay.jsonl` (22 rows) | One row per graded 16-leg Dabble slip | Output |
| `shadow_legs_2026-12-27.jsonl` (1,310 rows), `shadow_drift_2026-12-27.jsonl` | Today's ungraded slate | Output |
| `tracker_dec27_raw.jsonl` (3,337 rows) | Today's rows copied from `research/forward_tracker/log.jsonl` with one `grep` | Input extract |

## 2. Scope: what "Gap context" means and how each part maps to code

The topic is the first heading of `research/discovery/2026-12-26_discovery.md` (lines 5–7). It names four open gaps and two fixes. CLA-181 scored them forward and CLA-208 corrected the specification. This brief implements what those two reports left standing.

| Gap or fix in the paragraph | Status after CLA-181 and CLA-208 | Prototype component |
|---|---|---|
| Real-ask calibration of 90%+ legs; NCAAB over-confidence | Confirmed. Promote `min(cal_p, ask)` for NCAAB legs the model rates 0.90+ | `leg_features()`: `p_used`, `counts_as_90_capped` |
| Fix: NCAAB "ask or 0.94–0.95" | Ask half promoted; flat value rejected except as a no-quote fallback | `p_used_rule` = `min_calp_ask` or `no_quote_cap_0945` |
| Proxy-to-ask transfer | Confirmed on the real-ask side: model edge above the ask does not survive | `price_basis`, `model_minus_ask`, flag `model_above_price_5pp` |
| Thin contracts carry the error | Confirmed with quote width | `width_bucket`, `audit_est`, flag `wide_quote` |
| RFQ haircut | Additive dollars per contract; shadow | `fit_k100()`, `price_hat()`, `price_hat_0006()` |
| Leg-count markup | Rejected as a separate term | Not implemented; `n_legs` is logged only |
| Fix: split 3-sport RFQ tickets | Kept in force | Ticket flag `THREE_SPORT_TICKET_SPLIT_RULE` |
| Calibrator drift | Shorter windows do not fix it; no correction promoted | `drift_state()`: a monitor with two alerts |

Terms used below:

- **`cal_p`**: the production calibrated model probability logged with a quote.
- **Ask, bid, mid, width**: own-side Kalshi quote; the mid is their average; width is ask minus bid.
- **Gap**: hit rate minus stated probability, in percentage points (pp). Negative means over-confident.
- **Brier change**: Brier score of a rule minus that of raw `cal_p` on the same legs. Negative is better.
- **Claim window**: Dec 3–16. **Forward window**: Dec 17–26 (NCAAB tracked legs end Dec 23).
- **Checkpoint**: the latest tracker quote at or before tip minus 6 or 3 hours; "last" is the last pre-game quote. Placed NCAAB legs went in a median 2.9 hours before tip (CLA-208), so the 3-hour checkpoint is the build-time view.
- **Fair multiple**: 1 divided by the product of a combo's leg asks.

## 3. Data, split and method

| Source | Rows used | Dates | Supplies |
|---|---:|---|---|
| `CLA-185_scripts/panel.jsonl` | 32,773 tracked legs (NBA 15,686; NCAAB 14,626; NHL 2,461) | Dec 3–26 | Quote and `cal_p` at each checkpoint, result |
| `CLA-181_scripts/fills_sp.jsonl` | 223 December combo fills | Dec 1–26 | Fill price, product of asks, sports, stake |
| `CLA-175_scripts/tl.jsonl` | 224 priced tickets, 4,749 unique placed legs | Dec 3–26 | Placed ask, result, leg class |
| `CLA-088_scripts/legs_u.jsonl` | 409 Dabble legs with both probabilities; 22 slips of exactly 16 modelled legs | Oct 21–Dec 25 | Model and no-vig probability, result |
| `research/forward_tracker/log.jsonl` | 3,337 rows with a Dec 27 tip | Dec 27 | Today's quotes and `cal_p` |

Method:

- **Nothing in the cap is fitted.** `min(cal_p, ask)` has no parameter, so both windows test it honestly.
- **Fitted items are walk-forward.** The RFQ constant is refit before each fill date on strictly earlier fills. The drift state for a build date uses only legs dated before it; `drift_state()` raises an error if given a row from the build date or later.
- **Standard errors** are clustered by slate date, with the same estimator as CLA-181. Where a binomial error is larger, the larger one is shown.
- **Coverage.** Tracked legs with a model probability and a two-sided quote exist for NBA, NCAAB and NHL only. NFL, NCAAF and MLB legs take the price-only path (`p_used_rule` = `price_only`), which is covered by unit tests and by placed-leg asks, not by a model test.
- **Six core sports only.** Any other sport is flagged `out_of_scope_sport` and blocked.

## 4. Unit tests

`python3 CLA-271_scripts/test_cla271_gap_context.py` runs 32 tests in 0.06 s; all pass. They cover:

| Group | Tests | Examples |
|---|---:|---|
| Leg features | 14 | `cal_p` 0.95, ask 0.94, bid 0.90 gives `p_used` 0.94, quarter-width cap 0.93, mid cap 0.92, `audit_est` 0.92; `cal_p` 0.95 with ask 0.88 fails the capped screen and returns `SWAP_DIFFERENT_PLAYER_OR_GAME`; the same leg in NBA is untouched; no usable ask falls back to 0.945; a soccer leg is blocked |
| Ranking | 2 | Ties ordered by ask descending then ticker; the five-leg check gives the same answer when the input order is reversed |
| Drift | 5 | Alert fires at 41 misses in 400 against `cal_p` 0.95; no alert when calibrated; a two-date window is "not ready"; a row from the build date raises `ValueError` |
| RFQ | 3 | Product 0.001 with constant 0.0011 gives 0.0021; no floor under 25x; a $5.00 stake at 0.0021 buys 2,173 contracts |
| Ticket | 2 | Flags for Protected Picks off, a missing `*PROT`, three sports; joint probability, expected misses, weakest leg |
| Dabble | 2 | 15 or 17 legs raise `ValueError`; 16 legs at 0.8 give 12.8 expected hits; an out-of-scope sport and a duplicate player-stat are flagged |
| Promotion and I/O | 3 | Check function runs on 1,800 synthetic legs; the clustered error matches a hand value; database paths are refused |

One test failed on the first run. Its fixture gave every date the same gap, so the clustered standard error was zero and no z-score existed. I changed `_z()` to return a capped value of ±99 in that case and added a test for it.

## 5. Results

### 5.1 Parity with CLA-181 and CLA-208

| Quantity | Earlier jq value | This run (Python) |
|---|---|---|
| NCAAB, last quote, forward: legs, hit rate | 2,068; 0.9154 | 2,068; 0.9154 |
| Same: Brier change of the cap (SE) | −0.0038 (0.0008) | −0.00380 (0.00079) |
| Same: screen keeps / hit; dropped hit | 1,696 at 0.9363; 0.8199 | 1,696 at 0.9363; 0.8199 |
| NCAAB, 6 h, forward: legs, Brier change, kept | 1,553; −0.0043; 1,284 at 0.9354 | 1,553; −0.00429; 1,284 at 0.9354 |
| NCAAB, 6 h, claim: gap of ask cap / mid cap / quarter-width cap | −0.0081 / +0.0118 / 0.0000 | −0.0081 / +0.0118 / 0.0000 |
| Five-leg test, last quote, forward, fixed tie order | 46 tickets, 37 won, 37.7 predicted, 42.0 raw | 46, 37, 37.70, 41.98 |
| Width buckets, 6 h, claim: legs | 2,358 / 2,565 / 921 / 1,305 | 2,358 / 2,565 / 921 / 1,305 |
| Same: hit minus ask | −0.003 / −0.022 / −0.017 / −0.072 | −0.0030 / −0.0218 / −0.0172 / −0.0721 |
| RFQ: scored fills, dates; error of product / $0.0006 rule / one constant | 169, 14; 0.634 / 0.311 / 0.287 | 169, 14; 0.634 / 0.311 / 0.287 |
| RFQ forward, 93 fills | 0.731 / 0.290 / 0.236 | 0.731 / 0.290 / 0.236 |
| Dabble min rule, Brier change by window (105 / 226 / 78 legs) | −0.0039 / −0.0043 / +0.0052 | −0.0039 / −0.0043 / +0.0052 |
| Placed NCAAB legs with model over 5 pp above the ask | 116 legs, hit 0.716, ask 0.798 | 116 legs, hit 0.716, ask 0.798 |

The prototype's leg classifier also agrees with the ledger's class label on 4,749 of 4,749 placed legs.

### 5.2 The NCAAB cap at build-time quotes

Legs with `cal_p` ≥ 0.90, a two-sided quote and an ask under 0.995. "Capped" is `p_used` = `min(cal_p, ask)`.

| Checkpoint | Window | Legs | Dates | Hit | Mean `cal_p` | Raw gap (SE) | Capped gap (SE) | Brier raw | Brier capped | Change (SE), z |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 6 h | Claim | 3,675 | 14 | 91.8% | 94.6% | −2.8 (0.6) | −0.8 (0.6) | 0.0757 | 0.0714 | −0.0044 (0.0012), −3.5 |
| 6 h | Forward | 1,553 | 5 | 90.7% | 94.9% | −4.2 (0.8) | −1.4 (0.9) | 0.0851 | 0.0809 | −0.0043 (0.0008), −5.1 |
| **3 h** | Claim | 3,824 | 14 | 91.9% | 94.7% | −2.8 (0.6) | −0.6 (0.6) | 0.0752 | 0.0708 | −0.0044 (0.0011), −3.9 |
| **3 h** | **Forward** | 1,847 | 6 | 91.2% | 94.9% | −3.8 (0.8) | −1.0 (0.9) | 0.0810 | 0.0766 | −0.0044 (0.0011), −4.0 |
| Last | Claim | 3,948 | 14 | 92.0% | 94.7% | −2.7 (0.6) | −0.3 (0.5) | 0.0740 | 0.0685 | −0.0055 (0.0016), −3.5 |
| Last | Forward | 2,068 | 6 | 91.5% | 95.0% | −3.4 (0.8) | −0.6 (0.8) | 0.0777 | 0.0739 | −0.0038 (0.0008), −4.8 |

The 0.90 screen (`cal_p` ≥ 0.90 and ask ≥ 0.90):

| Checkpoint | Window | Kept | Kept hit | Dropped | Dropped hit | Lift over raw screen |
|---|---|---:|---:|---:|---:|---:|
| 3 h | Claim | 3,267 | 94.1% | 557 | 78.8% | +2.2 pp |
| 3 h | Forward | 1,527 | 93.7% | 320 | 79.1% | +2.5 pp |
| 6 h | Forward | 1,284 | 93.5% | 269 | 77.3% | +2.8 pp |

Other anchors at 3 hours, forward: the plain ask has a gap of −2.5 pp; the quarter-width cap −0.4 pp with Brier change −0.0047; the mid cap +0.5 pp with −0.0045. These orderings match CLA-208. The module logs all three and uses the plain ask cap.

Other sports at 3 hours:

| Sport | Window | Legs | Dates | Hit | Mean `cal_p` | Gap (SE) | Brier | Ask gap |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | Claim | 1,783 | 11 | 92.9% | 93.3% | −0.5 (0.5) | 0.0659 | −0.8 |
| NBA | Forward | 813 | 5 | 93.1% | 93.4% | −0.2 (0.9) | 0.0637 | −0.7 |
| NHL | Claim | 494 | 11 | 89.9% | 92.5% | −2.7 (1.0) | 0.0919 | −2.4 |
| NHL | Forward | 55 | 2 | 98.2% | 92.9% | +5.3 | 0.0200 | +5.5 |

The cap would change nothing that matters for NBA. Of 813 forward NBA legs, 129 have `cal_p` above the ask, but never by more than 0.6c (6 legs by more than half a cent). Applying the cap would move the mean probability by 0.03 pp and the Brier score by −0.00002. CLA-208 reported "under 1%" of NBA legs above the ask; by a strict count it is 16% here, so its reopen test for NBA needs a margin (section 8). A likely reason the NBA model hugs the price is in production code. `engine/alt_ladder.py:41` sets `MODEL_CAP = 0.95`, and line 50 describes an ask-anchored blend in which a raw model value at or above that cap is treated as missing and replaced by the ask. I did not trace the NBA path end to end, so this is a hypothesis consistent with the data.

NHL legs were 2.7 pp over-confident in the claim window, and the ask was no better. The forward sample is 55 legs. No NHL rule is supported.

### 5.3 Reliability by probability bin (3-hour quotes)

NCAAB, forward window. No NCAAB leg has `cal_p` between 0.94 and 0.96.

| Bin | Raw `cal_p`: legs | Stated | Hit | Capped `p_used`: legs | Stated | Hit |
|---|---:|---:|---:|---:|---:|---:|
| Under 0.90 (fails screen) | — | — | — | 320 | 81.7% | 79.1% |
| 0.90–0.92 | 400 | 91.0% | 87.3% | 373 | 90.9% | 90.9% |
| 0.92–0.94 | 457 | 92.5% | 89.1% | 380 | 92.5% | 91.6% |
| 0.94–0.96 | 0 | — | — | 90 | 94.5% | 94.4% |
| 0.96–0.98 | 747 | 97.3% | 93.2% | 607 | 97.1% | 96.5% |
| 0.98+ | 243 | 98.8% | 95.5% | 77 | 98.6% | 94.8% |

Between 0.90 and 0.98 the capped number is within 1 pp of the hit rate in every bin. Above 0.98 it is still high: 77 forward legs hit 94.8% and 200 claim-window legs hit 96.0%, against 98.6% stated. Pooled, that is 265 of 277 (95.7%, binomial SE 1.2 pp). I looked at this bin after seeing the table, so it is an observation to log, not a rule.

NBA forward: the four bins with 100 or more legs (262, 258, 177 and 108) are each within 1 pp. The 0.98+ bin has 8 legs.

### 5.4 Five-leg ticket check

Best leg per game under the fixed order (`cal_p` descending, ask descending, ticker ascending), cut into blocks of five.

| Checkpoint | Window | Tickets | Won | Predicted, capped | Predicted, raw |
|---|---|---:|---:|---:|---:|
| 3 h | Claim | 93 | 73 | 78.8 (+8%) | 84.3 (+16%) |
| 3 h | Forward | 45 | 35 | 37.2 (+6%) | 40.8 (+17%) |
| Last | Claim | 93 | 76 | 77.9 (+2%) | 84.5 (+11%) |
| Last | Forward | 46 | 37 | 37.7 (+2%) | 42.0 (+13%) |

At build time the capped product still over-predicts wins by 6 to 8%. The raw model over-predicts by 16 to 17%.

### 5.5 CLA-208's promotion checks replayed on history

CLA-208 revised three of the four checks after seeing last-quote tables that began on Dec 6, and asked that they be evaluated on build-time quotes. This is the first run of the revised checks in code, on every six-date NCAAB window from Dec 3.

| Quote | Windows | Check 1 Brier | Check 2 gap ≤ 2.5 pp | Check 3 screen lift | Check 4 five-leg | All four | Evaluable (≥ 1,500 legs) | All four, evaluable |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 3 h | 15 | 14 | 13 | 12 | 13 | 10 | 10 | **7** |
| Last | 15 | 14 | 15 | 15 | 15 | 14 | 11 | 10 |

What fails at 3 hours:

- The three failing evaluable windows are the first three (starting Dec 3, 4 and 5). CLA-208's tables did not include Dec 3–5.
- **Check 3** fails in all three because of one date, Dec 5 (755 legs), where the screen lifted the hit rate by 0.99 pp against a 1.00 pp bar. With three or four qualifying dates, "80% of dates" means every date must pass. The pooled lift was +1.5 to +3.2 pp in all 15 windows.
- **Check 4** fails in the first two windows: 34 wins against 39.4 predicted (+16%) and 37 against 42.9 (+16%), just outside the 15% band.
- **Check 1** fails in the first window (change −0.0015, z −1.6).
- Check 2 fails in two windows that are not evaluable (1,283 and 1,423 legs; gaps −2.9 and −2.5 pp).

The checks are passable but check 3 is fragile. Section 8 gives a revised form.

### 5.6 The audit hit-rate estimate by quote width

`audit_est` is the ask when width is 2c or less and the mid otherwise. Legs of all three sports with an ask of 0.90 to 0.995 at the 3-hour checkpoint; hit rate minus the stated value in pp (SE).

| Width | Claim: legs | Ask | Mid | Forward: legs | Ask | Mid |
|---|---:|---:|---:|---:|---:|---:|
| ≤ 2c | 3,246 | −0.8 (0.3) | −0.1 | 1,824 | −0.5 (0.6) | +0.2 |
| 3–5c | 2,984 | −1.3 (0.6) | +0.5 | 709 | −3.1 (0.5) | −1.4 |
| 6–7c | 633 | −1.8 (0.6) | +1.4 | 262 | −5.3 (1.4) | −2.0 |
| 8c+ | 551 | −13.1 (3.4) | +1.3 | 430 | −4.4 (2.3) | +3.7 |
| **All, ask** | 7,414 | −2.0 (0.4) | | 3,225 | −2.0 (0.6) | |
| **All, `audit_est`** | 7,414 | +0.1 (0.3) | | 3,225 | −0.3 (0.5) | |

Brier score, ask against `audit_est`: 0.0693 against 0.0667 in the claim window and 0.0666 against 0.0653 forward. The same holds at 6 hours and at the last quote (all six cells). Reading the ask as a hit rate over-states a 90c+ leg by 2 pp on average; the audit estimate removes that.

Two cautions. Forward, quotes 3–7c wide ran 1.4 to 2.0 pp below even the mid. And for quotes 8c or wider the mid is 1 to 4 pp too low, so the flag matters more than the number.

### 5.7 Drift monitor, walk-forward

For each sport and build date, `drift_state()` takes legs with `cal_p` ≥ 0.90 from the previous 7 days (3-hour quotes) and reports hit rate minus `cal_p` and hit rate minus `p_used`. It is "ready" with at least 300 legs on 3 dates. Two alerts: `MODEL_OVERCONFIDENT_90` (model gap ≤ −2.0 pp, z ≤ −2) and `P_USED_OVERCONFIDENT_90` (capped gap ≤ −2.5 pp, z ≤ −2). I set these thresholds before running the replay, though with knowledge of the earlier briefs' NCAAB numbers.

| Sport | Build dates | Ready | Model alert on | Next-date model gap when on | Next-date capped gap when on | Capped alert dates |
|---|---:|---:|---:|---:|---:|---|
| NBA | 16 | 11 | 0 | — (off: −0.5 pp, 2,075 legs) | — | none |
| NCAAB | 20 | 17 | 15 | −3.4 pp (4,242 legs) | −0.8 pp | Dec 21, Dec 22 |
| NHL | 13 | 1 | 1 | −1.8 pp (75 legs) | −1.8 pp | Dec 10 |

Findings:

- **NCAAB shows a level bias, not drift.** The model alert has been on at every build date since Dec 8, with a trailing gap between −2.4 and −5.5 pp. On the two ready dates it was off, the next-date gap was still −2.2 pp (385 legs). The alert does not separate good dates from bad ones; it confirms the cap is needed every day.
- **The capped alert must not trigger an automatic roll-back.** It fired on Dec 21 and Dec 22 after four weak dates (Dec 16–19, capped gaps −2.5 to −3.8 pp). On those two dates the capped number was calibrated: +1.0 pp (225 legs) and 0.0 pp (700 legs).
- **NBA never alerts.** Its trailing 7-day gaps range from −1.7 to +0.4 pp over 11 ready dates.
- **NHL is effectively unmonitored.** It reached 300 legs in 7 days on one date. A 14-day window would be the obvious change; it is untested.

State as of today (legs dated before Dec 27):

| Sport | 7-day legs, dates | 7-day model gap (z) | 7-day capped gap | All-history legs, dates | Model gap (z) | Capped gap (z) | Alerts |
|---|---|---:|---:|---|---:|---:|---|
| NBA | 722, 4 | −0.3 pp (−0.3) | −0.3 pp | 2,596, 16 | −0.4 pp (−0.9) | −0.4 pp | none |
| NCAAB | 1,029, 3 | −2.3 pp (−4.4) | +0.7 pp | 5,671, 20 | −3.1 pp (−7.0) | −0.7 pp (−1.6) | `MODEL_OVERCONFIDENT_90` |
| NHL | 13, 1 | not ready | | 549, 13 | −1.9 pp (−1.6) | −1.9 pp | none |

### 5.8 RFQ price predictor

`price_hat` is the product of leg asks plus one constant `k100` when the fair multiple is 25x or more. `k100` is the median of (fill price − product) over earlier fills at 100x or more, refit before each fill date. Error is the absolute log of fill price over prediction.

| Set | Fills | Dates | Staked | Product of asks | $0.0006 rule | `k100` | `k100` bias | `k100` minus $0.0006 rule (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All scored | 169 | 14 | $350.50 | 0.634 | 0.311 | 0.287 | +0.03 | −0.024 (0.033) |
| Forward, Dec 17–26 | 93 | 7 | $220.65 | 0.731 | 0.290 | 0.236 | +0.06 | −0.054 (0.044) |
| 3+ sports | 52 | 5 | $76.24 | 1.006 | 0.486 | 0.344 | +0.22 | −0.141 (0.051) |
| 1–2 sports | 117 | 13 | $274.26 | 0.469 | 0.234 | 0.262 | −0.06 | +0.028 (0.033) |

- Any additive floor beats the bare product (−0.35 log units, SE 0.11). This matches CLA-208.
- The fitted constant does not beat the unfitted $0.0006 rule overall (z −0.7). Weighted by stake the two are 0.243 and 0.250.
- **New in this run:** the fitted constant helps only on tickets spanning three or more sports. Those tickets filled 0.22 log units above the prediction (about 1.25 times the predicted price), while one- and two-sport tickets filled 0.06 below. That direction agrees with the split-sport rule, which stays in force. The split by sport count was chosen after seeing the table and covers 5 dates.
- `k100` as of today, from all December fills: **$0.00104 per contract**.

### 5.9 Placed tickets through the ticket audit function

`ticket_audit()` was run on all 224 fully priced tickets of Dec 3–26. The ledger has no bids, so `audit_est` equals the placed ask here.

| Tickets | Window | Count | Staked | Legs | Expected misses | Actual misses | Expected all-hit | Actual all-hit |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| All | Claim | 101 | $149.03 | 3,849 | 482.0 | 561 (+16%) | 3.10 | 1 |
| All | Forward | 123 | $258.01 | 4,925 | 621.6 | 734 (+18%) | 2.69 | 0 |
| With a protected YES floor under 96c | Forward | 77 | $136.71 | 3,599 | 404.2 | 506 (+25%) | 1.93 | 0 |
| Without one | Forward | 46 | $121.30 | 1,326 | 217.4 | 228 (+5%) | 0.76 | 0 |
| With an NCAAB leg the model put 5 pp+ above the ask | Claim | 65 | $74.68 | 2,311 | 318.9 | 393 (+23%) | 1.80 | 0 |
| Three or more sports | Forward | 24 | $42.23 | 1,199 | 151.1 | 193 (+28%) | 0.11 | 0 |

Forward tickets carrying at least one protected YES floor under 96c account for 102 of the 112 excess misses. These are descriptive splits: the flagged tickets are also the longer ones (47 legs on average against 29).

Unique placed legs, hit rate against the placed ask:

| Leg set | Window | Legs | Dates | Hit | Mean ask | Gap (SE) |
|---|---|---:|---:|---:|---:|---:|
| Protected YES floor, ask under 96c | Forward | 687 | 6 | 80.9% | 87.4c | −6.4 (1.5) |
| Protected YES floor, ask 90c to under 96c | Forward | 288 | 5 | 85.4% | 92.3c | −6.9 (2.1) |
| Protected YES floor, ask 96c+ | Forward | 89 | 4 | 100% | 97.4c | +2.6 |
| YES prop on an unprotected NBA or NFL series | Claim | 292 | 6 | 86.0% | 88.2c | −2.3 (2.0) |
| YES prop on an unprotected NBA or NFL series | Forward | 354 | 9 | 83.1% | 85.5c | −2.5 (2.1) |
| NO ceiling, ask 90c+ | Claim | 515 | 6 | 92.6% | 92.3c | +0.3 (1.2) |
| NO ceiling, ask 90c+ | Forward | 617 | 7 | 93.2% | 93.4c | −0.2 (1.1) |
| Spread or total, ask 90c+ | Claim | 208 | 6 | 91.3% | 92.6c | −1.2 (1.9) |
| Spread or total, ask 90c+ | Forward | 91 | 6 | 91.2% | 91.9c | −0.6 (3.0) |
| NCAAB, model 5 pp+ above the ask | Both | 116 | 8 | 71.6% | 79.8c | −8.2 |

No protected YES floor was placed before Dec 17, so that class has no claim window and no chronological split. The 96c line was drawn on this same data by CLA-178, CLA-184 and CLA-210; the numbers here repeat theirs and are not new evidence. The module flags these legs (`prot_yes_under_96c`) and changes nothing.

NO ceilings at 90c+ are calibrated to the ask in both windows.

### 5.10 Dabble 16-leg slips

`dabble_slip()` refuses any slip that is not exactly 16 legs. Run on every graded slip with 16 modelled legs:

| Window | Slips | Legs | Expected hits per slip (model) | Expected (min of model and no-vig) | Actual hits | Slips at 14+ | Slips at 16 of 16 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Through Dec 16 | 19 | 304 | 11.21 | 10.94 | 10.68 | 3 | 0 |
| After Dec 16 | 3 | 48 | 9.76 | 9.23 | 10.00 | 0 | 0 |

The model over-stated the earlier slips by half a leg per slip (3.3 pp per leg). The min rule was closer there and worse on the three later slips, as CLA-208 found on legs. It stays a logged field (`min_p`); `p_hit` is the model value. The price cap does not apply to Dabble: there is no Kalshi-style ask, and no NCAAB Dabble leg exists in the graded file.

### 5.11 Today's slate (forward seed)

`shadow_legs_2026-12-27.jsonl` was written at 9:20 AM PT from tracker rows logged 6:08–9:05 AM PT. The earliest tip in it is 2.9 hours after the latest quote, so no result was known.

| Sport | Legs | `cal_p` ≥ 0.90 | Pass capped screen | Ask ≥ 0.90 | Of those, wider than 2c | Flagged `prot_missing` | Wide (8c+) |
|---|---:|---:|---:|---:|---:|---:|---:|
| NBA | 1,201 | 283 | 283 | 337 | 46 | 446 | 1 |
| NHL | 109 | 29 | 29 | 35 | — | 0 (3 `yes_prop_no_prot_series`) | 0 |
| NCAAB | 0 | | | | | | |

- **No NCAAB leg is in today's tracker**, so the cap has nothing to do today and gets no forward test.
- The 446 NBA rows flagged `prot_missing` are YES props quoted on the base series. The tracker logs no `*PROT` series at all (0 rows). A ticket must use the `*PROT` twin, whose ask this feed does not have. For protected star floors the builder must pass its own order-book quote for the twin into `leg_features()`.
- For 46 NBA legs asked 90c+ the audit should show the mid, not the ask.

## 6. Specification

### 6.1 Feature definitions (as implemented in `leg_features()`)

| Field | Definition |
|---|---|
| `sport` | Lower case; `cbb` → `ncaab`, `cfb` → `ncaaf`. `in_scope` is true only for NBA, NFL, NHL, NCAAB, NCAAF, MLB |
| `leg_class` | `TAIL` (spread or total), `ML`, `PROT_YES` (series contains `PROT`, side YES), `YES_PROP`, `NO_CEIL` |
| `ask`, `bid` | Own-side quote in dollars. An ask is usable when 0 < ask < 0.995 |
| `width`, `mid` | `ask − bid`, `(ask + bid) / 2`; null without a bid |
| `width_bucket` | `le2c` (≤ 0.02), `3to5c` (≤ 0.05), `6to7c` (< 0.08), `8c_plus`, `no_bid`, `no_quote` |
| `p_cap_ask` | `min(cal_p, ask)` |
| `p_cap_q` | `min(cal_p, ask − width/4)`; shadow |
| `p_cap_mid` | `min(cal_p, mid)`; shadow |
| `model_minus_ask` | `cal_p − ask` |
| `audit_est` | `ask` if width ≤ 0.02 or no bid, else `mid`; null without a usable ask |
| `wide_est` | `ask − 0.37 × width` when width ≥ 0.08; shadow |
| `p_used` | NCAAB with `cal_p` ≥ 0.90: `p_cap_ask`, or `min(cal_p, 0.945)` without a usable ask. Any other modelled leg: `cal_p`. No model: `audit_est` |
| `p_used_rule` | `min_calp_ask`, `no_quote_cap_0945`, `model` or `price_only` |
| `counts_as_90_raw` | `cal_p ≥ 0.90` (or `audit_est ≥ 0.90` when there is no model) |
| `counts_as_90_capped` | `counts_as_90_raw` and `p_used ≥ 0.90` |
| `price_basis` | `kalshi_ask` or `none` |

### 6.2 Flags, actions and thresholds

| Flag | Condition | Effect in shadow output |
|---|---|---|
| `out_of_scope_sport` | Sport not one of the six | `kalshi_action` = `BLOCK_SCOPE`, `dabble_action` = `EXCLUDE_SCOPE` |
| `prot_missing` | YES player prop on a non-`*PROT` series, NBA or NFL | `BLOCK_PROT_MISSING` |
| `yes_prop_no_prot_series` | Same, in NHL, MLB, NCAAB, NCAAF (no `*PROT` series exists, per CLA-267) | Warning only |
| `prot_yes_under_96c` | `PROT_YES` with ask < 0.96 | Warning only |
| `model_above_price_5pp` | NCAAB and `cal_p − ask > 0.05` | Warning on the ticket audit |
| `wide_quote` | Width ≥ 0.08 | Warning; never read the ask as a hit rate |
| `no_usable_ask`, `no_bid`, `no_tracked_model` | As named | Information |

`kalshi_action` is `SWAP_DIFFERENT_PLAYER_OR_GAME` when a leg passes the raw screen and fails the capped one. This encodes the standing rule: the replacement is a different player or game that passes the same screen, never a tighter rung of the same player. The module has no exposure data, so the exposure-cap case of that rule stays with the builder.

Ticket flags: `PROTECTED_PICKS_OFF`, `PROTECTED_PICKS_UNKNOWN`, `PROT_MISSING_ON_YES_PROP`, `OUT_OF_SCOPE_SPORT`, `THREE_SPORT_TICKET_SPLIT_RULE`, `HAS_WIDE_QUOTE_LEG`, `HAS_MODEL_ABOVE_PRICE_LEG`.

Everything is advisory. Every row carries `shadow_only: true`.

### 6.3 Pseudocode

```
for each candidate leg at build time:
    f = leg_features(sport, cal_p, ask, bid, series, side, market, hours_to_tip, ticker)
    joint math uses f.p_used
    the 0.90 screen uses f.counts_as_90_capped
    if f.kalshi_action == SWAP_DIFFERENT_PLAYER_OR_GAME: pick another player or game

rank legs by (cal_p desc, ask desc, ticker asc)

for each ticket before placement:
    t = ticket_audit(id, legs, stake_usd, protected_picks, prior_fills)
    show t.expected_misses_audit, t.weakest_leg, t.ticket_flags,
         t.price_hat, t.payout_usd_at_price_hat

once per sport per build date:
    drift_state(graded 0.90+ legs dated before today, today, sport)   # display only

for each Dabble slip:
    dabble_slip(id, legs)        # raises unless exactly 16 legs; p_hit = model_p
```

### 6.4 Shadow output schema

Proposed location once adopted: `research/claude_architect/shadow/` (does not exist yet). All files are JSON lines.

**Leg row, `cla271_gap_context.leg.v1`** — one per candidate leg per build. Join key for Kalshi legs: `ticker`, formatted `<market ticker>:<side>` as in the tracker's `leg` field.

| Field | Type | Reader |
|---|---|---|
| `schema`, `shadow_only`, `ts_pt`, `slate_date` | string, bool, string, string | all |
| `sport`, `in_scope`, `ticker`, `series`, `side`, `leg_class`, `is_prot` | | all |
| `game`, `player`, `market`, `threshold` | string or null | builder, audit |
| `cal_p`, `ask`, `bid`, `width`, `mid`, `width_bucket`, `hours_to_tip`, `price_basis` | number or null | audit |
| `p_used`, `p_used_rule` | number, string | **parlay builder**: joint math |
| `counts_as_90_raw`, `counts_as_90_capped` | bool | **parlay builder**: screen |
| `p_cap_ask`, `p_cap_q`, `p_cap_mid`, `model_minus_ask`, `wide_est` | number or null | shadow comparison |
| `audit_est` | number or null | **pre-bet audit**: displayed hit rate |
| `flags` | array of strings | audit, builder |
| `kalshi_action`, `dabble_action` | string | builder, Dabble builder |
| `drift_alerts` | array of strings | audit |
| `rank_in_slate` | integer | builder (fixed tie order, per sport) |
| `result` | 0, 1 or null | grader |

**Ticket row, `cla271_gap_context.ticket.v1`**: `ticket_id`, `as_of`, `n_legs`, `n_games` (reserved, null in v1), `sports`, `stake_usd`, `protected_picks`, `joint_p_raw`, `joint_p_used`, `joint_p_audit`, `expected_misses_audit`, `weakest_leg` {`ticker`, `audit_est`}, `product_of_asks`, `fair_multiple`, `k100`, `price_hat`, `price_hat_0006`, `payout_usd_at_price_hat`, `expected_return_usd_audit`, `leg_flag_counts`, `swap_legs`, `ticket_flags`. Dollar fields are in dollars. `expected_return_usd_audit` assumes independent legs and is for display.

**Drift row, `cla271_gap_context.drift.v1`**: `sport`, `as_of_date`, `window_days`, `enough_data`, `alerts`, and for each of `_win` (7 days) and `_exp` (all history): `n`, `dates`, `hit`, `gap_model`, `se_model`, `z_model`, `gap_used`, `se_used`, `z_used`, `gap_ask`.

**RFQ row, `cla271_gap_context.rfq.v1`**: `ticket_id`, `date`, `stake_usd`, `n_legs`, `n_games`, `n_sports`, `product_of_asks`, `fair_multiple`, `k100`, `price_hat`, `price_hat_0006`, `fill_price`, `log_error`, `log_error_0006`, `log_error_product`, `three_sport_flag`, `won`.

**Dabble rows, `cla271_gap_context.dabble.v1`**: per leg `slip_id`, `sport`, `player`, `stat`, `line`, `side`, `model_p`, `novig_p`, `min_p`, `p_hit`, `flags`, `result`; per slip `n_legs` (always 16), `expected_hits`, `expected_hits_min_p`, `p_all_16_independent`, `weakest_leg_p`, `slip_flags`.

### 6.5 Where the three consumers would read it

| Consumer | File seen in the repo | What it reads |
|---|---|---|
| Parlay builder | `research/live_snipe/fast_parlay_placer.py`; dated `place_combo.py` scripts | Leg rows: `p_used`, `counts_as_90_capped`, `kalshi_action`, `rank_in_slate` |
| Pre-bet audit | `audit_ticket_prebet()` at `research/live_snipe/preplacement_gate.py:4045–4050` | Ticket row and leg `audit_est`, `flags`, `drift_alerts` |
| Dabble 16-leg builder | Dated folders such as `research/live_snipe/nov13_dabble16/select16.py` | `dabble_slip()` output |

I found these files by name. I did not confirm which builder script is current, and I made no change to any of them.

## 7. Pre-live audit notes on production code

Read-only observations, with the file state they refer to (`preplacement_gate.py`: 4,060 lines, last modified 5:50 PM PT on Dec 26).

1. **The mandatory `*PROT` check is opt-in.** In `validate_pregame_ticket` (defined at `preplacement_gate.py:2017`) the parameter `mandatory_prot_yes_player_props` defaults to `None` (line 2068). The comment at lines 2416–2420 says the BP-88 checks are "Off unless requested (kwarg or ticket field)", and lines 2424–2428 read the flag from the keyword or the ticket. `tail_total_boosters.py:1187` defaults it to `True` inside that module only. The standing rule says `*PROT` is mandatory on every YES player prop.
2. **The ledger shows unprotected YES props on recent tickets.** For Dec 25–26, `CLA-175_scripts/tl.jsonl` holds 254 ticket-leg rows, 89 unique legs, on 29 tickets, that are YES props on base NBA or NFL series. Across the whole forward window the base series involved are NBA points, rebounds, assists, threes and PRA (312 legs) and NFL receptions, receiving yards, rushing yards, passing yards, touchdowns and pass completions (42 legs). All of these except pass completions (1 leg) appear with a `*PROT` twin in the placed ledger or the CLA-261 registry. The one Dec 26 ticket whose time I checked (tag `D26W2_80_250X`, 10:52 AM PT) predates the BP-88 change at 4:54 PM PT. I could not determine whether today's builders set the flag. **Recommendation for Bet Placer:** make the check default-on, or have every builder pass it.
3. **No NCAAB price cap exists in the gate.** A text search for `price_cap`, `p_cap`, `min(cal_p` and `0.945` finds only `MODEL_CAP_FLAG_FIELDS` at line 152, which detects the alt-ladder's ask fallback (lines 306–319). This is a search, not a full review.
4. **The alt-ladder already anchors to the ask.** `engine/alt_ladder.py:41` and `:50`, described in section 5.2.

## 8. Promotion criteria

**The prototype as a shadow feed: ready now.** Tests pass and parity holds. It writes files only and gates nothing.

**NCAAB price cap (promoted by CLA-181 and CLA-208; this module implements it).** Evaluate with `promotion_checks()` on 3-hour quotes from the shadow log once 6 further NCAAB dates and 1,500 further `cal_p` ≥ 0.90 legs are graded:

1. Paired Brier change against raw `cal_p` at or below −0.0015 with date-clustered z at or below −2.
2. Capped probability within 2.5 pp of the hit rate.
3. **Revised here:** pooled screen lift of at least 1.0 pp, and no date with 200 or more legs showing a negative lift. The CLA-208 form (80% of such dates at 1.0 pp or more) failed three historical windows on a 0.01 pp shortfall. The pooled form passes 15 of 15 windows, but I wrote it after seeing that table, so the next six dates are its first real test. `promotion_checks()` reports both.
4. Five-leg predicted wins within 15% of actual under the fixed tie order.

Roll back if the Brier change is positive over those dates. Do not roll back on the 7-day `P_USED_OVERCONFIDENT_90` alert alone.

**Audit estimate (`audit_est`).** Already promoted by CLA-208 as a display change. This run adds the 3-hour checkpoint: within 0.3 pp in both windows against −2.0 pp for the ask. No further gate.

**Drift monitor.** Display only. Open a manual review when `MODEL_OVERCONFIDENT_90` fires for NBA on three consecutive ready dates, since the NBA model has not alerted once in 11 ready dates. Before any alert becomes an automatic action, it must fire on at least 10 dates and be followed by a next-date gap at least 1.5 pp worse than on non-alert dates. NCAAB cannot meet that test today because the alert is nearly always on.

**RFQ price predictor.** Shadow. On the next 60 pre-game fills with the constant refit before each date: mean absolute log error at or below 0.25, bias within ±0.10, and a paired difference against the $0.0006 rule at or below −0.03 with z at or below −2. On history the paired difference is −0.024 (z −0.7), which fails. Until it passes, the audit should show the $0.0006 rule's payout for one- and two-sport tickets. The three-sport result (−0.141, z −2.8) is a post hoc split to re-test on new fills.

**Protected YES floor under 96c flag.** Warning only. Any floor rule belongs to CLA-178, CLA-184 and CLA-210. If one is adopted, a floor that fails it is replaced by a different player, not a tighter rung.

**Dabble.** `min_p` stays a log. Reopen if its paired Brier change has z at or below −2 over 20 further slates.

**Not promoted, with what would reopen them:** quarter-width cap (10 further NCAAB dates with gap within 1.0 pp while the ask cap's is below −1.0 pp); cap on NBA (more than 5% of 0.90+ legs with `cal_p` more than 2c above the ask; today that share is zero, while 16% are above it by under 0.6c); cap on NHL (Brier change at or below −0.0015 with z at or below −2 on 10 dates); a ceiling on `p_used` above 0.98 (the −2.9 pp gap repeating on 300 further legs).

## 9. What this run could not verify

- **No new NCAAB dates.** Every NCAAB number reuses Dec 3–23. The forward window is 6 dates. Today's tracker has no NCAAB leg.
- **NFL, NCAAF and MLB** have no tracked model probability with a two-sided quote. The price-only path is unit-tested, not back-tested.
- **Protected floors cannot be priced from this feed.** The tracker logs no `*PROT` series, and the placed ledger has no bids, so `audit_est` for those legs is the placed ask.
- **Placed-leg model values** are the tracker's last pre-game `cal_p`, not the value at placement.
- **Tracker quotes are not order-book snapshots.** A checkpoint quote is the latest logged change and may be hours old.
- **Exposure caps** are not modelled; the module has no position data.
- **Post hoc choices** in this report: the pooled form of check 3, the sport-count split of the RFQ table, and the 0.98+ bin. The drift thresholds were fixed before the replay but not blind to earlier results.
- **Ticket splits in 5.9 are descriptive.** No clustered error is attached to the ticket-level miss counts.
- **Consumer wiring.** I did not confirm which builder scripts are current.
- **Two commands were refused by the session's permission layer** (an inline Python block containing braces and quotes, and a `cd` chained with `git ls-files`). I used script files and ran from the repository root instead. No result depends on them.

## 10. Reproduction

From `research/claude_architect/reports/`:

```
python3 CLA-271_scripts/test_cla271_gap_context.py
python3 -I CLA-271_scripts/cla271_gap_context.py replay CLA-185_scripts/panel.jsonl CLA-181_scripts/fills_sp.jsonl CLA-088_scripts/legs_u.jsonl CLA-271_scripts
python3 -I CLA-271_scripts/print_tables.py CLA-271_scripts/res_replay.json
python3 -I CLA-271_scripts/ticket_replay.py CLA-175_scripts/tl.jsonl CLA-185_scripts/panel.jsonl CLA-271_scripts
python3 -I CLA-271_scripts/cla271_gap_context.py today CLA-271_scripts/tracker_dec27_raw.jsonl CLA-185_scripts/panel.jsonl CLA-181_scripts/fills_sp.jsonl CLA-271_scripts 2026-12-27
```

The replay takes about 2.5 seconds. `tracker_dec27_raw.jsonl` was made from the repository root with `grep -h -F '"tip":"2026-12-27' research/forward_tracker/log.jsonl`. No SQLite database, parquet file, network endpoint, RFQ or order was touched.
