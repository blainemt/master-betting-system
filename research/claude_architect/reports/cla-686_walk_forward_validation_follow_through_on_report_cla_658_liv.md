# CLA-686: Walk-forward follow-through on CLA-658 (live and sharp-market integration: niche models and reverse-engineered sharp accounts), pass 2

Claude Architect, worker 7. Written 2026-12-28, 07:12–07:45 AM PT. This is research, spec and shadow prototype only. No bets, no RFQs, no SQLite or `-wal`/`-shm` files, no production edits, no daemon changes, no commits, no push.

`python3` needed approval in this runner, so every number below comes from inline jq programs over JSONL extracts that earlier briefs saved. The programs and their check values are in `CLA-686_scripts/README.md`. The v2 prototype `CLA-686_scripts/cla686_s658_shadow_v2.py` **has not been run**. A fork desk-checked the CLA-658 prototype; its findings are in `CLA-686_scripts/desk_check_cla658_prototype.md`. Every slate used is before Dec 27, 2026, and the Dec 27+ holdout was not opened.

**What CLA-658 left open, and what this pass adds.** CLA-658 turned the sharp-account recipes into timing gates: G-MOVE, G-STEAM, G-NEWS, G-AGE, G-INPLAY and G-GOALIE. It also left one rank-only lead, S658-1: when the calibrated one-sided NBA alt-Over book is at or above the Kalshi mid + 3 pp, the leg beats the mid. That lead scored walk-forward z −2.6, but its book was the close, which post-dates the Kalshi quote (look-ahead). This pass does not repeat CLA-658's tables. It runs seven new tests aimed at that look-ahead question and at the decision the placer actually makes:

1. Lag dose-response.
2. The flag re-measured at earlier Kalshi quotes from the full quote path.
3. An as-of book test from open main lines.
4. A daily walk-forward of a book blend against the threshold shift.
5. A replay on placed legs at placement time.
6. Reliability tables by leg class and mid band.
7. G-MOVE moved horizontally to NBA props.

---

## 1. Bottom line

1. **S658-1: rejected for promotion. It stays a placement-time shadow only.**
   - **It holds at the tracker's last pre-tip quote.**
     - The daily expanding walk-forward threshold shift cuts Brier by 0.00054 on 1,396 Dec 21–26 legs at 85c+ (game SE 0.00026, **z −2.1**). On the 151 flagged legs that is about −0.0050.
     - All 7 dates are positive. The effect does not grow with lag, and the Kalshi mid does not drift toward the book before tip (−0.3c).
     - So it does not behave like late news leaking from the close.
   - **It does not hold at the time we actually place legs.**
     - Placed non-`*PROT` legs whose close book sat 2+ pp above the placement ask hit at the ask, not above it: ≤ 1.5 h before tip, 86 legs, −0.4 pp (SE 2.9). At 1.5–3 h, 35 legs, −5.7 (SE 6.9).
     - The same ticker set measured at the tracker's last quote shows +5.7 (70 legs).
     - Placed NO ceilings with the flag hit 83.5% against an 87.2c ask (79 legs).
   - The placer's own selection already captures whatever the flag carries. Unflagged placed legs placed 1.5–3 h out beat the ask by +4.5 (SE 1.8).
   - **Verdict:** it fails the t ≥ 3.0 bar, and it fails the decision-time replay. The forward test must be scored at placement-time quotes with an as-of book (§7).
2. **The mechanism is specific to the rung, not to the player.**
   - Test: does an as-of gap between the open two-way main line and the Kalshi rung at the same N predict the same player's 85c+ legs?
   - No gradient. Book above Kalshi: +5.2 (82 legs). Middle: +3.6 (311). Book below: +5.3 (128). The close main line is flat too.
   - Whatever S658-1 carries is the alt-ladder shape at that rung. A "the book likes this player" signal does not exist. Main-line transmission is closed.
3. **The book blend is rejected.**
   - Fitted in-sample, the blend puts all its weight on the calibrated book (w = 0.95–1.0 in every fold).
   - Out of sample it is null: Brier −0.00022 (SE 0.00033, z −0.7).
   - The calibrated book and the mid are about equally good. Only the one-directional threshold carries anything.
4. **G-MOVE scope fix: own market only.**
   - On NBA props, a stale Kalshi quote (> 60 min before tip) with a DraftKings game total that moved against the leg did **not** lose. Result: +1.8 (514 legs, SE 1.1). Moves of 3 points or more were +1.9 and +4.5 in the two halves.
   - CLA-658's G-MOVE evidence was the leg's own market (NCAAB spreads and totals).
   - So G-MOVE fires on a move in the leg's own market (team spread, total, moneyline, or the same prop rung). A game-total move is never a prop trigger.
5. **Calibration of 85c+ NBA prop legs (Dec 21–26):**
   - The tight mid is calibrated overall: 90.5% hit against a 90.5 mid on 1,396 legs.
   - The miss is concentrated in the 85–88c band without the flag: 82.4% against 86.5 (295 legs).
   - At 97c+, 41 legs hit 92.7% against a 97.3 mid.
   - Placed `*PROT YES` legs at 85c+ with the book near the ask: 262 legs, 87.0% against a 90.8 ask (−3.8, SE 2.3).
   - That cell includes 25 legs at 96c+ that all hit. Taking them out, the under-96c remainder is about 85.7% against 90.2 (derived from cell totals).
   - At 96c+, all 28 placed `*PROT YES` legs hit.
6. **The CLA-658 spec and prototype need correcting before anyone runs them:**
   - **§5.1 calibration formula is wrong.** δ applies to `logit(raw implied Over)`, not to `logit(raw / 1.07)`. The wrong form puts a 96c book about 8 pp low and would disable S658-1.
   - **The prototype has 28 defects:** 2 crash, 7 wrong-result, 5 fail-open, 7 spec-gap and 7 cosmetic. Among them, G-MOVE and G-STEAM can never clear after a re-quote, a missing input passes as PASS, and there is no 96c `*PROT YES` floor.
   - A corrected v2 has been written but not executed.
7. **New data trap:** `CLA-675_scripts/paths.jsonl` timestamps and `tip` are true epoch − 28,800 s (§4.2).

**Net:** no promotion. `p_leg = tight mid` at submit stays the rule. Gate set after this pass:

- **Unchanged:** G-INPLAY, G-STEAM, G-NEWS, G-GOALIE and the fail-closed rule.
- **G-MOVE:** narrowed to the leg's own market.
- **G-AGE:** logs only for books of 5c or tighter (CLA-637).
- **S658-1:** shadow at placement only.

---

## 2. Scope, data and guardrails

| Item | Value |
|---|---|
| Sports | All tests are NBA props (the only sport with a per-leg book × Kalshi × quote-path join on disk). NCAAB evidence is cited from CLA-658. NFL, NHL, NCAAF and MLB have no as-of prop book join (CLA-658 T6, CLA-643, CLA-676). No soccer, tennis or UFC. |
| Inputs | `CLA-285_scripts/legs_book_nba.jsonl` (21,366 legs; close book from Dec 15; open book main lines only, 0 at 85c+); `CLA-675_scripts/paths.jsonl` (full tracker quote paths); `CLA-638_scripts/dk_join.jsonl` (12,653 legs × DraftKings open/close game total) |
| Book probability | One-sided alt Over: `pb_over = sigmoid(logit(raw) + δ_side)` with raw = `pc × 1.07` (YES) or `(1 − pc) × 1.07` (NO). δ_yes −0.2698 and δ_no −0.4890 were fit Dec 15–20 (CLA-285). Flip for NO. |
| Flag | `gap = pb − mid ≥ +0.03`, mid ≥ 0.85, width ≤ 5c, not name-ambiguous. For placed legs (no bid or mid stored): `pb − ask ≥ +0.02`. |
| Windows | W1 = Dec 15–20 (the δ and k fit window), W2 = Dec 21–26. The daily expanding walk-forward trains on all earlier dates and tests each of Dec 21, 22, 23 and 25. |
| Errors | Game-clustered SEs. Hit − mid is in percentage points. |
| Standing rules | Protected Picks are on every ticket and `*PROT` is on every YES player prop. NCAAB stays off live tickets. Dabble is exactly 16 legs. When the safer ceiling rung is capped, switch players. Stakes are plain dollars. |

---

## 3. Verdict table

| Item | CLA-658 status | Pass-2 test | Result | Verdict |
|---|---|---|---|---|
| S658-1 book ≥ mid + 3 pp (NBA props) | Shadow lead, WF z −2.6, look-ahead | Lag dose-response, earlier quotes, daily WF, placed replay | Holds at the tracker's last quote (z −2.1), null at placement | **Reject promotion**; placement-time shadow only |
| Main-line transmission (player-level book view) | — (new) | As-of open main-line gap → same player's 85c+ legs | No gradient | **Reject**; family closed |
| Book/mid log-odds blend | — (new) | Daily WF weight | In-sample w → 1, OOS null | **Reject** |
| G-MOVE on NBA props via game total | Spec allowed any book move | DK total move × quote staleness | Stale and against +1.8, no loss | **Remove**; G-MOVE is own-market only |
| G-MOVE own-market (NCAAB team markets) | −3.4 / −5.5 pp stale and against | Not re-tested (no new data) | — | **Keep** (process gate) |
| Mirror veto, book ≤ mid − 3 pp | Untestable (1 leg) | Tracked plus placed | 13 tracked legs; placed 50 legs −5.1 / −9.9 vs ask, SE 6–7 | **Audit field only** |
| CLA-658 prototype | Never run | Fork desk-check | 28 defects | **Do not run as is**; v2 written, not run |

---

## 4. Executed tests

### 4.1 Lag dose-response (tracked legs, mid ≥ 0.85, all Dec 15–26)

Lag is the time from the tracker's last Kalshi quote to the book close snapshot (about 4 minutes before tip).

| Lag | Flagged legs | Games | Hit % | Mid | Hit − mid | SE | Unflagged legs | Hit − mid | SE |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0–20 min | 1 | 1 | 100 | 85.5 | — | — | 39 | +3.8 | (1 game) |
| 20–60 min | 206 | 57 | 94.7 | 88.6 | **+6.0** | 1.7 | 1,699 | +0.2 | 0.7 |
| 60–120 min | 50 | 29 | 94.0 | 89.2 | +4.8 | 3.4 | 446 | +1.8 | 1.2 |
| 120–180 min | 21 | 14 | 95.2 | 88.3 | +6.9 | 4.5 | 150 | −0.2 | 2.6 |
| 3–6 h | 20 | 16 | 90.0 | 89.9 | +0.1 | 6.9 | 165 | +0.4 | 2.5 |
| 6 h+ | 15 | 12 | 93.3 | 90.6 | +2.7 | 6.5 | 70 | −0.1 | 3.6 |

If the close book won because of late news (look-ahead), the effect would grow with lag. It does not: it is flat through 3 h and fades past 3 h (35 legs, SE 6–7). The mirror bucket (book ≥ 3 pp below the mid) has 13 legs at all lags combined, and all of them hit. Rows with fewer than 2 books make up every one-sided row (`nbc` < 2), so a "two or more books agree" refinement cannot be tested.

### 4.2 The flag at earlier Kalshi quotes, and whether Kalshi converges (full quote paths)

**Trap.** In `CLA-675_scripts/paths.jsonl`, the quote timestamps and `tip` are **true epoch − 28,800 s**, the same trap CLA-654 found in `e645`. Uncorrected, every quote looks 8 h earlier than CLA-285's `qt`. Corrected, the last pre-close path quote equals `qt` on 3,983 of 3,985 legs. Use the book close `sc` as the tip clock.

| Flag measured at | Book vs that quote | Legs | Games | Hit % | Mid at that quote | Last mid | Hit − that mid | SE | Hit − last mid | Mid drift to last (c) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Last quote (flagged; legs with a T−3 h quote) | ≥ +3 | 157 | 38 | 94.3 | 88.7 (T−3 h) | 88.5 | +5.5 | 2.0 | +5.8 | **−0.3** |
| Last quote (unflagged) | < +3 | 1,317 | 39 | 91.6 | 90.3 | 90.7 | +1.3 | 0.8 | +0.9 | +0.4 |
| Quote ≥ 3 h before tip | ≥ +3 | 174 | 38 | 93.1 | 88.1 | 89.2 | +5.0 | 2.0 | +3.9 | +1.0 |
| Quote ≥ 1 h before tip | ≥ +3 | 247 | 55 | 93.5 | 88.5 | 89.0 | +5.0 | 1.8 | +4.5 | +0.5 |
| First quote (≥ 3 quotes) | ≥ +3 | 222 | 43 | 91.9 | 87.9 | 89.2 | +4.0 | 2.0 | +2.7 | +1.3 |
| Quote ≥ 3 h before tip | ≤ −3 | 14 | 8 | 78.6 | 89.1 | 87.2 | −10.6 | 16.1 | −8.7 | −1.9 |

Reading:

- Kalshi does **not** move toward the book in the last 3 hours on legs flagged at the last quote. The disagreement persists, so it is a standing difference in ladder shape, not information Kalshi absorbs later.
- When the flag is set at the first quote, Kalshi closes about a third of the gap (+1.3c), and the residual against the last mid is +2.7.
- All of this still uses the close book. It is consistent with a persistent pricing difference, but it does not prove the book knew it at screen time.

### 4.3 As-of test: open main-line gap → the same player's 85c+ legs

The open book is as-of: about 12 h before tip, and before every Kalshi quote it is paired with. It only covers two-way main lines, never an 85c+ rung. So the test is indirect:

- For each game × stat family × player, take the Kalshi rung at the main-line N.
- Compute `main_gap = book YES probability − Kalshi YES mid` (power devig).
- Sign it toward each of that player's 85c+ legs: + for YES, − for NO.

| Book main line | Signed gap | Legs | Games | Hit % | Mid | Hit − mid | SE |
|---|---|---:|---:|---:|---:|---:|---:|
| Open (as-of, 401 player keys) | ≥ +3 pp | 82 | 39 | 95.1 | 90.0 | +5.2 | 2.5 |
| Open | −3 to +3 | 311 | 50 | 93.6 | 90.0 | +3.6 | 1.4 |
| Open | ≤ −3 pp | 128 | 48 | 96.1 | 90.8 | +5.3 | 1.6 |
| Close (757 keys) | ≥ +3 | 81 | 44 | 91.4 | 89.9 | +1.5 | 3.4 |
| Close | −3 to +3 | 711 | 69 | 92.4 | 90.1 | +2.3 | 1.0 |
| Close | ≤ −3 | 114 | 50 | 91.2 | 90.9 | +0.3 | 2.4 |

There is no gradient at open or at close. Players with an open main line out-hit the mid by 3.6–5.3 pp whatever the gap. That looks like a selection effect: books open lines early on the players they expect to play. This pass does not follow it up; it is logged for Sora (§9).

The book's view of the player's whole distribution does not carry over to his safe rungs. Whatever S658-1 picks up sits at the **specific alt rung**. That is consistent with §4.2: book and Kalshi build their ladder tails differently.

### 4.4 Daily expanding walk-forward: blend against threshold (Dec 21–26 test days)

| Arm | Fit on (per fold) | Fold parameters (Dec 21, 22, 23, 25) | Test legs | ΔBrier vs mid | Game SE | z |
|---|---|---|---:|---:|---:|---:|
| Log-odds blend `(1 − w)·logit(mid) + w·logit(pb)` | All earlier legs | w = 1, 0.95, 1, 1 | 1,396 | −0.00022 | 0.00033 | −0.7 |
| Threshold shift `logit(mid) + k` on flagged legs | Earlier flagged legs | k = 0.618, 0.759, 0.868, 0.859 | 1,396 (151 flagged) | **−0.00054** | 0.00026 | **−2.1** |

The mid's Brier on the test legs is 0.0845. In sample, the blend always moves all the way to the book. Out of sample it gains almost nothing, so the book on its own is no better than the mid. k rises across folds because flagged legs kept winning, which is the same signal as in §4.1.

The daily walk-forward z (−2.1) is weaker than CLA-658's single-split −2.6. Both are below 3.0.

### 4.5 Decision-time replay: placed legs (placement ask, close book)

Placed legs (`src = plc`) carry only the placement ask, with no bid. The flag is therefore `pb − ask ≥ +0.02`, roughly the same as mid + 3 at a 2c spread. Legs are de-duplicated by ticker and side, and the time is the ticket time.

| Class | Book vs ask | Legs | Games | Hit % | Ask | Hit − ask | SE |
|---|---|---:|---:|---:|---:|---:|---:|
| All placed, ask ≥ 0.85 | — | 1,143 | 52 | 91.0 | 91.0 | −0.0 | 1.2 |
| NO ceiling | ≥ +2 | 79 | 35 | 83.5 | 87.2 | **−3.7** | 4.6 |
| NO ceiling | −3 to +2 | 563 | 52 | 94.0 | 91.9 | +2.1 | 1.3 |
| NO ceiling | ≤ −3 | 22 | 12 | 90.9 | 94.5 | −3.5 | 4.4 |
| Std YES | ≥ +2 | 56 | 24 | 92.9 | 90.6 | +2.2 | 3.4 |
| Std YES | −3 to +2 | 124 | 24 | 91.1 | 89.9 | +1.2 | 3.2 |
| `*PROT` YES | ≥ +2 | 9 | 7 | 100 | 88.2 | +11.8 | — |
| `*PROT` YES | −3 to +2 | 262 | 27 | 87.0 | 90.8 | −3.8 | 2.3 |
| `*PROT` YES | ≤ −3 | 25 | 14 | 80.0 | 90.5 | −10.5 | 9.1 |
| `*PROT` YES, ask ≥ 96c | any | 28 | — | 100 | 96.9 | +3 | — |

By window: flagged placed legs were −1.0 (78 legs, SE 2.7) in W1 and +0.3 (66, SE 4.9) in W2. Book ≤ −3 legs were −9.9 (11) and −5.1 (39).

By ticket lead time (non-`*PROT`, ask 85–96c):

| Lead before tip | Flagged legs | Hit − ask | SE | Unflagged legs | Hit − ask | SE |
|---|---:|---:|---:|---:|---:|---:|
| ≤ 1.5 h | 86 | −0.4 | 2.9 | 415 | +0.9 | 1.9 |
| 1.5–3 h | 35 | −5.7 | 6.9 | 142 | **+4.5** | 1.8 |
| 3–6 h | 13 | +3.5 | 8.0 | 30 | +5.3 | 2.9 |

The same tickers measured at the tracker's last quote:

| Tracked legs, mid ≥ 0.85 | Flagged | Hit − mid | SE |
|---|---|---:|---:|
| Ticker also placed | 70 | +5.7 | 2.7 |
| Ticker never placed | 208 | +6.0 | 1.5 |
| Unflagged, placed | 518 | +0.4 | 1.5 |

Reading:

- At the tracker's last quote, the flag works on placed and unplaced tickers alike. At the placement ask and time, it does not.
- Placed legs are already pre-selected; unflagged placed legs placed 1.5–3 h out beat the ask by 4.5 pp. Inside that set the flag adds nothing.
- One caveat: CLA-675 found that the placer floors on a screen-age ask, so the stored placement ask may predate the ticket time. That noise works against the flag, but it is exactly the price the placer used.
- The decision S658-1 would have to improve is the placement decision, and there it is null with wide errors. That is enough to reject promotion.

### 4.6 Reliability of 85c+ legs, Dec 21–26 (tracked, lag 0–180 min; shadow = frozen k 0.6178 on flagged legs)

| Cell | Legs | Hit % | Mid | Shadow p | Brier mid | Brier shadow |
|---|---:|---:|---:|---:|---:|---:|
| All | 1,396 | 90.5 | 90.5 | 91.0 | 0.0845 | 0.0840 |
| NO ceiling, flagged | 44 | 95.5 | 86.5 | 92.2 | 0.0521 | 0.0448 |
| NO ceiling, unflagged | 942 | 90.6 | 91.2 | 91.2 | 0.0840 | 0.0840 |
| Std YES, flagged | 107 | 95.3 | 89.3 | 93.9 | 0.0488 | 0.0450 |
| Std YES, unflagged | 303 | 88.1 | 89.4 | 89.4 | 0.1032 | 0.1032 |
| 85–88c flagged | 73 | 97.3 | 86.2 | 92.0 | 0.0395 | 0.0297 |
| 85–88c unflagged | 295 | **82.4** | 86.5 | 86.5 | 0.1463 | 0.1463 |
| 88–91c flagged | 46 | 91.3 | 89.5 | 94.0 | 0.0787 | 0.0795 |
| 88–91c unflagged | 346 | 91.0 | 89.3 | 89.3 | 0.0815 | 0.0815 |
| 91–94c flagged | 28 | 96.4 | 92.0 | 95.5 | 0.0357 | 0.0341 |
| 91–94c unflagged | 345 | 92.2 | 92.3 | 92.3 | 0.0722 | 0.0722 |
| 94–97c unflagged | 218 | 94.5 | 95.1 | 95.1 | 0.0518 | 0.0518 |
| 97c+ unflagged | 41 | 92.7 | 97.3 | 97.3 | 0.0700 | 0.0700 |

Reading:

- The whole effect sits in the 85–88c band. In the 88–91c band the shadow probability over-claims (94.0 against 91.3 realized).
- The 85–88c unflagged bucket is the weakest calibrated cell in the panel (−4.1 pp). That matches the standing priority to anchor at 90c+ rather than 85c.
- The 97c+ miss (41 legs, about 1 expected miss, 3 realized) is not significant on its own.
- There are no tracker `*PROT` rows, because the tracker follows standard markets.

### 4.7 G-MOVE moved horizontally: NBA props × DraftKings game-total move

The signed move is the close total minus the open total, signed against the leg (total up is against a NO ceiling). Quote age is the last Kalshi quote's lead before tip: quartiles 46, 50 and 108 minutes, with stale meaning more than 60.

| Kalshi quote | DK move | Legs | Games | Hit % | Mid | Hit − mid | SE |
|---|---|---:|---:|---:|---:|---:|---:|
| Fresh | Against (≥ 1.5 pts) | 1,115 | 57 | 90.9 | 90.2 | +0.7 | 1.0 |
| Fresh | Flat | 1,080 | 31 | 90.8 | 90.5 | +0.3 | 1.0 |
| Fresh | For | 1,081 | 57 | 90.4 | 90.4 | −0.1 | 1.0 |
| Stale | Against | 514 | 52 | 92.6 | 90.8 | **+1.8** | 1.1 |
| Stale | Flat | 688 | 31 | 91.1 | 90.3 | +0.8 | 0.9 |
| Stale | For | 522 | 53 | 92.0 | 90.3 | +1.6 | 1.1 |
| Stale, ≥ 3 pts against, Dec 3–14 | | 174 | 22 | 92.5 | 90.6 | +1.9 | 1.9 |
| Stale, ≥ 3 pts against, Dec 15–26 | | 142 | 15 | 95.8 | 91.3 | +4.5 | 1.7 |

A game-total move is not a loss signal for a stale prop quote; if anything the sign runs the other way. CLA-658's G-MOVE evidence came from moves in the leg's **own** market (NCAAB spread and total legs, −3.4 / −5.5 pp). So:

- **G-MOVE v2:** `bk_move` is measured on the leg's own market only, from the book at the time of the last Kalshi quote change (desk-check D2).
- For props the own market is the same player, stat and rung, which needs the per-leg as-of prop feed.
- Until that feed exists, G-MOVE on props is `NOT_EVALUATED`, never PASS.

---

## 5. Impact on each leg family

| Family | What this pass shows | Action |
|---|---|---|
| Protected star floors (`*PROT YES`) | Placed at 85c+ with the book near the ask: 262 legs at −3.8 pp (SE 2.3). That includes 25 legs at 96c+ that all hit, so the under-96c remainder is about −4.5. With the book 3+ pp below the ask: 25 legs at −10.5. At 96c+: 28 of 28 hit. Book flags almost never occur at 94c+ (4 tracked legs). | Keep the 96c+ admission floor (CLA-276/296). No book signal can admit a sub-96c protected leg. Log the book-below field for the audit. |
| NO ceilings | Tracked flagged NO ceilings +9.0 pp (44 legs, W2); placed flagged NO ceilings −3.7 (79). | No change to selection. When the safer rung is capped, switch players; never tighten the rung on the strength of a book gap. |
| Right-tail breakouts | Mirror bucket essentially empty (13 tracked legs). | Nothing to build. |
| Tail-total and spread boosters | No per-leg book stamp on team markets (CLA-643/676). Game-total moves are not prop triggers (§4.7). | G-MOVE stays own-market; NHL NO Over 9.5 vetting unchanged. |
| Dabble 16 | No graded Dabble legs after Dec 11 and no book join. | S658-1 is no longer even a tie-breaker until the placement-time shadow passes. Pick legs by clean mid, exactly 16 legs, refill dropped legs (CLA-664: by clean mid +1.05 hits). |
| Combo multiplier | Not measurable (no RFQ fills carry the flag). | No change. |
| Pre-bet and post-mortem audit | The CLA-658 attribution step "S658-1 disagreement (gap ≤ −3)" almost never fires, and a game-total move is not a cause. | Post-mortem v2 order: in-play at fill → news after `t_x` → own-market book move after `t_x` → unacted Kalshi steam → variance. Keep `gap` as a logged field. |

---

## 6. Specification changes (on top of CLA-658 §5)

### 6.1 Corrected feature definitions

| Feature | CLA-658 text | Corrected |
|---|---|---|
| `bk_p` one-sided | `sigmoid(logit(median raw implied Over / 1.07) + δ_side)` | `sigmoid(logit(median raw implied Over) + δ_side)`, flipped for NO. At raw 0.963 this gives 0.952, not 0.873. |
| `bk_move` | Any book move since `t_s` | Own market only, `bk_p(t_x) − bk_p(at the last Kalshi quote change)`. Clears once Kalshi has re-quoted after the move. |
| `bk_sync_s` | From the snapshot fetch time | From each book's own `last_update` (`bk_age_s ≤ 300`). A missing value is `NOT_EVALUATED`. |
| G-STEAM | Re-screen on any 2c drop | Re-screen on the new mid. Block only if the new mid fails the requested floor. |
| G-AGE | Re-quote if quote age > 90 min or width > 5c | Width > 5c → re-quote; age at width ≤ 5c is logged only (CLA-637). |
| `*PROT YES` floor | Not in the tool | Block a `prot_yes` leg with protected ask < 0.96. |
| `NOT_EVALUATED` | Contradictory (§5.2 against §7) | Verdict `PASS_WITH_NE`. Never ranked for a live ticket without an explicit override that Blaine has approved. |
| S658-1 | Evaluated at screen or submit | Evaluated **only at submit** (`t_x`). Shadow field only; never ranks a live ticket until §7 passes. |
| News events | No upper time bound | `ts ≤ t_x`, kinds OUT, DOUBTFUL and GTD_NEW only. Hold released by a Kalshi quote change ≥ 20 min after the news. |

### 6.2 Prototype v2 (`CLA-686_scripts/cla686_s658_shadow_v2.py`, about 210 lines, standard library, **not executed**)

- `one_sided_book()`: corrected calibration.
- `evaluate()`: gates in order. A sport outside the six core sports is rejected, then:
  1. NO-QUOTE.
  2. G-INPLAY.
  3. PROT-96.
  4. G-WIDTH.
  5. G-AGE (logged only).
  6. FLOOR (the re-screen).
  7. G-MOVE (own market).
  8. G-NEWS.
  9. G-GOALIE.
  10. PASS or PASS_WITH_NE.
- `s658_flag()`: placement-time only, book age ≤ 300 s from `last_update`.
- `shadow_row()`: schema `cla686.s658_shadow.v2`. Fields: `verdict`, `gate`, `not_evaluated`, `k_mid`, `k_ask`, `k_w`, `k_age_s`, `k_move`, `bk_move`, `bk_p`, `gap`, `p_leg` (always `k_mid`), `s658_flag`, `p_shadow`, `rank_eligible` (PASS only, never NCAAB), `outcome`.
- `--selftest`: six hand-checkable assertions, including 0.963 → 0.9521.
- `--replay s1_rows.jsonl`: must print n 1,396, Brier mid 0.0845, Brier shadow 0.0840 (README check values).

It addresses desk-check defects 1–10, 13–15, 17 and 22, and folds the rest into the docstring list. It reads JSONL only and opens no database or network.

Core flow (pseudocode):

```
for leg in pool at submit time t_x:
    verdict, gate, ne, f = evaluate(leg, t_x, floor=requested_floor)
    flag, pb, gap = s658_flag(leg, f)       # rank-only shadow, never shifts p_leg
    row = shadow_row(...)                   # p_leg = k_mid(t_x)
emit rows; rank(rows) keeps PASS only, never NCAAB, tier = floor(p_leg*20)
```

---

## 7. Promotion criteria for S658-1 (replacing CLA-658 §9.2)

1. **Scoring point.** The flag and the comparison price are taken at the **placement re-quote** (`t_x`): the fresh Kalshi mid and a book whose own `last_update` is ≤ 300 s old. Tracker last-quote rows do not count (§4.5 shows they disagree with the decision-time result).
2. **Population.** Legs the placer would admit: 85–96c, non-`*PROT` or `*PROT` 96c+, NBA props. Count every placeable flagged leg, placed or not.
3. **Sample.** At least 300 flagged placeable legs across at least 12 slates. Hold out every third slate untouched.
4. **Statistic.** Game-clustered t ≥ 3.0 on flagged hit − `t_x` mid on the non-holdout slates. The Brier gain against the mid must have a 95% CI that excludes zero, and the holdout must show the same sign.
5. **Incremental test.** The flag must beat the mid **inside the set the placer already selects** (placed and unflagged against placed and flagged). The §4.5 contrast is the bar. It currently runs the wrong way: flagged minus unflagged is −1.3 pp at ≤ 1.5 h and −10.2 at 1.5–3 h.
6. **Use.** Rank-only paper tests on single contracts first. No ticket use until Blaine says yes. A `p_leg` uplift would need its own reliability test (slope 0.9–1.1).

---

## 8. Multiple-testing ledger (this brief)

About **97 cells** were inspected:

| Pass | Cells |
|---|---:|
| §4.1 lag × flag | 18 |
| §4.2 earlier-quote flags | 11 |
| §4.3 main-line transmission | 6 |
| §4.4 walk-forward arms | 2, plus 4 folds |
| §4.5 placed cells | 15 |
| §4.5 lead-time cells | 8 |
| §4.5 placed-ticker, book-count and date cells | 13 |
| §4.6 reliability cells | 14 |
| §4.7 G-MOVE cells | 10 |

With CLA-658's 101, the family total is about 198. Holm at m = 198 needs |z| ≥ 3.7 for the strongest cell.

- Nothing out of sample clears it. The best is the daily walk-forward threshold at z −2.1.
- The strongest in-sample cell is tracked 20–60 min flagged legs: +6.0 / 1.7, z 3.5. It is not out of sample.

**No promotion.** Add these 97 cells to the program ledger.

---

## 9. Maya (red team) and Sora (dreamer)

**Maya.**

1. *"§4.5 placed asks may be screen-age prices, so the placement replay is unfair to S658-1."* Partly true (CLA-675). But that is the price the live placer used, and the promotion test in §7 fixes it by re-quoting at `t_x`. *The rejection stands; the test is now well specified.*
2. *"The flag might just pick out low-mid noise in a 2-noisy-estimates world."* If so, the blend would win out of sample. It does not (z −0.7). The edge is one-directional and specific to the 85–88c band, which looks more like ladder shape than averaging. *Open.*
3. *"k rose from 0.62 to 0.87 across folds: that is drift, not stability."* Agreed. A frozen k would under-shift W2's flagged legs, and the shadow still over-claims in 88–91c. *Any future use refits k by walk-forward only.*
4. *"The open main-line selection effect (+3.6 to +5.3 for every player with an early line) is a new edge."* It is probably availability: books open early on players they expect to play. It is a selection on who has a line, not something we can price. *Logged, not followed up.*
5. *"The path clock correction could be wrong."* The corrected last quote equals `qt` on 3,983 of 3,985 legs, the same 28,800 s offset as CLA-654. *Stands.*

**Sora: three contrarian hypotheses for `research/dreamer/CONTRARIAN_BACKLOG.md`.**

1. **Ladder-shape arbitrage as an options smile.** Fit each player's implied distribution twice, from the Kalshi rung ladder and from the book alt ladder, then test whether a steeper Kalshi left tail predicts floor hits. This is the mechanism §4.3 points to (the effect is per rung, not per player).
2. **Early-line availability as a survival signal.** The hazard of a player having no open main line 12 h before tip may proxy for minutes risk. Test whether "no early line" flags YES floor misses at equal mid (from the §4.3 selection effect).
3. **Placer-selection residual.** Placed and unflagged legs placed 1.5–3 h out beat the ask by +4.5 pp (SE 1.8). Decompose which pool feature drives the placer's choice there; it may already be the S658-1 information under another name.

---

## 10. Reproduction

All programs are in `CLA-686_scripts/README.md`, with check values. Files written:

- `CLA-686_scripts/`: `s1_rows.jsonl`, `s2_paths.jsonl`, `d_wf_blend.json`, `e_placed.json`, `f_reliability.json`, `desk_check_cla658_prototype.md`, `cla686_s658_shadow_v2.py`, `README.md`.
- This report.

Inputs were read only. No database, network, production file or Dec 27+ result was touched.

Related briefs: CLA-114, 194, 276, 284, 285, 296, 306, 635, 637, 643, 645, 650, 654, 658, 664, 675, 676.
