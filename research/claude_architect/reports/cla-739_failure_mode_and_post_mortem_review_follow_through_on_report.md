# CLA-739: Follow-through (pass 2) on the LLMR overnight improvement pass (Dec 28, 01:30 PT): leg-level failure modes and ranked fixes

Claude Architect, Worker 3. Written December 28, 2026. Research only. I placed no bets, sent or accepted no RFQs, touched no Dabble slip, edited no production code, restarted nothing, opened no SQLite database, parquet file or protected app, and made no commit or push.

**What pass 1 was.** Pass 1 is `research/claude_architect/reports/llmr-overnight_improvement-20261228-0130.md` (Worker 4). It found the leg-level leak in the price used for the leg, ranked nine fixes (P1–P9), and left four tests specified but not run:
- the `*PROT` mid recovery behind P1 ("placed rows carry no bid, so I cannot prove that");
- the NFL script gate (P3);
- the sign split for the model-versus-mid veto (P7);
- any ticket-level counterfactual.

This pass runs those tests and does not repeat pass 1's tables.

**Holdout.** Every graded number here uses games dated **December 26 or earlier**. No December 27+ result was opened. The Dabble finding in §6 comes from grader *logs* and file metadata, not results.

**Tooling.** Inline `jq` only (Python and DuckDB are refused in this runner). Extracts and verbatim programs are in `research/claude_architect/reports/CLA-739_scripts/` (`README.md`). Every t-statistic is clustered on the game (Kalshi event token or tracker `game_id`) and computed on **unique legs**, not ticket copies (CLA-715 copy-inflation trap).

---

## 0. Bottom line

1. **P1 mechanism, now tested. About 60% of the `*PROT` YES shortfall is the `*PROT` ask sitting above the standard twin's mid.** I joined 577 placed NBA `*PROT` YES legs (Dec 21–26, 35 games) to the forward-tracker quotes of the same market without `PROT`.

   | Scored against | Hit − price | Game-clustered t |
   |---|---:|---:|
   | Placed `*PROT` ask (88.5c) | **−4.5 pp** | −2.45 |
   | Twin ask (87.0c) | −2.9 pp | −1.64 |
   | **Twin mid (85.9c)** | **−1.9 pp** | **−1.06** |
   | Twin first-quote mid (no look-ahead) | −1.7 pp | −0.94 |

   Three qualifications:
   - **The residual sits in points.** `KXNBAPTSPROT` runs −7.0 pp against the twin mid (t −2.07, n 136). Rebounds (+0.6) and threes (+1.5) are calibrated to the twin mid; assists are −3.9 (t −1.1).
   - **Brier barely moves** (0.1312 at the `*PROT` ask against 0.1308 at the twin mid). The fix is about *which price you believe*, not about sharper ranking.
   - **96c+ `*PROT` legs went 48 of 48** with a twin mid of only 93.3c. Under the twin mid, P(48 of 48) ≈ 0.036, so the void-if-DNP protection plausibly adds real hit probability at the top. That is a reason to keep the 96c band, not a proven edge.
2. **Two-sided ticket counterfactual (new): blocking `*PROT` YES under 96c (rule B1) costs no winning ticket.** This covers 399 fully priced tickets from Nov 1 to Dec 26.
   - **None of the 89 tickets carrying a B1 leg won**, against 2.08 expected at the ask (P ≈ 0.125). So there are no passed winners at ticket level.
   - On **24 of those 89 tickets, every other leg hit.** Replacing each B1 leg with a calibrated leg at the same ask (fixed multiplier) gives an expected **+4.1 winning tickets out of 89**, with an expected 0 winners lost.
   - **The cost is supply, not accuracy.** At leg level, B1 removes 701 unique priced legs: about 561 hits and 140 misses, but those 140 misses caused **606 ticket-leg kills**.
3. **P3, the NFL script gate, is falsified as specified.** On 162 unique NFL YES volume legs priced 80c+:
   - The arm P3 would *keep* (team total ≥ 22.5 and game total ≥ 41.5) ran **−13.5 pp**. The arm it would *veto* ran −3.1 pp.
   - Team totals of 25.5+ were the worst bucket (−27.9 pp, t −2.53, 10 games).
   - The NFL leak is `*PROT`, not game script. `*PROT` YES runs −12 to −15 pp in both arms. Standard YES in the low-total arm runs **+7.2 pp** (t 2.22).
   - **Fold NFL into P1. Do not build a total-based veto.**
4. **P7, the model-below-mid veto, looks real when pooled but decays walk-forward.** It covers 11,858 graded NBA/NHL tracker legs priced 80c+.
   - **Pooled:** legs with `model_p` ≤ mid − 8 pp hit 3.6 pp under the mid (t −2.88, 1,228 legs, 134 games).
   - **By half:** −6.6 pp to Dec 13 (t −2.84), but only **−1.5 pp from Dec 14 to 26 (t −1.16)**.
   - **The fitted blend fails.** Fitting p = mid + β(model − mid) on the first half gives β = 0.4, which then scores *worse* than the plain mid on the second half (Brier 0.10068 against 0.10051). min(model, mid) is worse still (0.10284).
   - The pooled signal sits mostly in wide quotes (5c+: −12.6 pp), which P2 already vetoes, and in NO legs (−5.3).
   - **Verdict: no promotion. Keep P7 as a shadow flag only.**
5. **New post-mortem blocker: Dabble grading has crashed on every daily run from Dec 26 to Dec 28.**
   - The cause: `research/dabble_tracking/slips/2026-12-23_capture_blocker.json` is a status note with no `legs` key, written Dec 23 at 15:35 PT. `scripts/daily_dabble_20261115.py:568` reads `slip['legs']` before it checks `exclude_from_grading`, so every run since then raises `KeyError: 'legs'`.
   - **The effect: Dabble 16-leg accuracy is currently unaudited.** This is the cheapest fix on the list: a one-line guard, or moving the note out of `slips/`. Both need Blaine's yes, because the first is a production edit.
6. **Revised ranking (§7):**
   1. P1 (`*PROT` gate, scored at the twin mid; now covers NFL).
   2. D1 (Dabble grader guard).
   3. P2 (width gate).
   4. P5 (`START_VERIFIED` in-play gate).
   5. P8 (exposure cap).
   6. P7 (shadow only).
   7. P3: dropped.

   Nothing is promotable yet. Every item still needs a sealed forward test at t ≥ 3.0 and Blaine's yes.

---

## 1. P1 mechanism: `*PROT` YES against the standard twin

**Design.**
- **Placed legs.** Unique `*PROT` YES legs from `leg_grades`, ≤ Dec 26. The ask is averaged across the tickets carrying the leg.
- **Twin.** The same market ticker with `PROT` removed from the series (for example `KXNBAPTSPROT-26DEC26MEMLAC-…` → `KXNBAPTS-26DEC26MEMLAC-…`).
- **Twin quote.** The forward-tracker YES quote: first and last row with `logged_at` < tip. Only NBA twins exist in the tracker, so the joined sample is **577 of 974 placed `*PROT` YES legs, all NBA, Dec 21–26, 35 games**. NFL `*PROT` legs have no twin quotes; §4 covers them.
- **Placement time.** `leg_grades` rows carry no placement time, so I score against the **last pre-tip** twin quote (pass 1's convention) and, as a look-ahead check, the **first** twin quote. CLA-725 found the last mid calibrated after moves. The first-quote result is the one a gate could actually use, and it agrees (−1.7 pp).

**By `*PROT` ask band:**

| `*PROT` ask band | Legs | Games | Copies | Kills | Hit | `*PROT` ask | Twin ask | Twin mid | Twin width | Hit − `*PROT` ask (t) | Hit − twin mid (t) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| under 90c | 298 | 35 | 1,077 | 215 | 79.9% | 84.1 | 82.9 | 81.9 | 2.0c | −4.2 (−1.52) | −2.0 (−0.75) |
| 90–96c | 231 | 32 | 1,813 | 237 | 86.1% | 92.4 | 90.7 | 89.6 | 2.2c | **−6.2 (−2.38)** | −3.5 (−1.33) |
| 96c+ | 48 | 23 | 614 | 0 | 100% | 97.4 | 94.4 | 93.3 | 2.2c | +2.6 | +6.7 |
| **All** | **577** | **35** | **3,504** | **452** | **84.1%** | **88.5** | **87.0** | **85.9** | **2.1c** | **−4.5 (−2.45)** | **−1.9 (−1.06)** |

The 96c+ row's t-values (9.8 and 13.4) are meaningless: with zero misses there is no variance.

**By stat (all bands):**

| Series | Legs | Hit | `*PROT` ask | Twin mid | Hit − ask (t) | Hit − twin mid (t) |
|---|---:|---:|---:|---:|---:|---:|
| `KXNBAPTSPROT` | 136 | 77.2% | 86.9 | 84.2 | **−9.7 (−2.77)** | **−7.0 (−2.07)** |
| `KXNBAASTPROT` | 112 | 83.0% | 89.3 | 87.0 | −6.2 (−1.76) | −3.9 (−1.10) |
| `KXNBAREBPROT` | 207 | 87.4% | 89.5 | 86.9 | −2.1 (−0.86) | +0.6 (0.24) |
| `KXNBA3PTPROT` | 122 | 86.9% | 87.9 | 85.4 | −1.1 (−0.33) | +1.5 (0.46) |

**By size of the premium (`*PROT` ask − twin mid; post-hoc split, a lead only):**

| Premium | Legs | Hit | Hit − `*PROT` ask (t) | Hit − twin mid (t) |
|---|---:|---:|---:|---:|
| 3c or more | 170 | 88.8% | −0.7 (−0.30) | +4.1 (1.68) |
| under 3c | 407 | 82.1% | **−6.0 (−2.90)** | **−4.4 (−2.14)** |

**Reading.**
- (a) Across all bands the `*PROT` ask runs 2.6c above the twin mid. Scoring at the twin mid removes about 58% of the shortfall and leaves nothing significant.
- (b) A `*PROT` YES should hit *more* often than its standard twin among graded legs, because a DNP voids it instead of losing. Legs that hit *below* the twin mid therefore suggest selection or role risk the twin does not price. Points is the clear case.
- (c) A large premium seems to mark legs where the protection is worth paying for (real DNP risk, and the leg is fine when the player plays). A near-zero premium marks legs where the protection is idle and the leg is simply over-asked.

  Point (c) is one post-hoc split on five slates. It goes into the shadow schema as a field (`prot_premium`), not into a rule.

---

## 2. Placed YES legs by `*PROT` flag and ask band (Nov 1–Dec 26, unique legs)

This refreshes pass 1's §1.3 band table on a cleaner footing: unique legs, the ask averaged across copies, and every sport. It is the denominator for §3.

| Flag | Ask band | Legs | Games | Copies | Kills | Hit | Mean ask | Hit − ask (t) |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `*PROT` | 50–80c | 49 | 11 | 79 | 27 | 59.2% | 73.8 | −14.7 (−1.59) |
| `*PROT` | 80–90c | 367 | 45 | 1,518 | 332 | 79.3% | 85.1 | **−5.8 (−2.59)** |
| `*PROT` | 90–96c | 281 | 43 | 2,021 | 243 | 85.8% | 92.4 | **−6.6 (−2.84)** |
| `*PROT` | 96c+ | 95 | 33 | 1,062 | 0 | 100% | 97.5 | +2.5 (no misses) |
| standard | 50–80c | 701 | 278 | 1,204 | 403 | 69.8% | 68.6 | +1.1 (0.57) |
| standard | 80–90c | 952 | 342 | 1,824 | 266 | 85.1% | 85.2 | −0.2 (−0.13) |
| standard | 90–96c | 735 | 284 | 1,352 | 104 | 91.4% | 92.3 | −0.9 (−0.87) |
| standard | 96c+ | 78 | 45 | 139 | 8 | 93.6% | 96.9 | −3.3 (−1.07) |

Under the ask, P(95 of 95) = 0.975^95 ≈ 0.09. The 96c+ `*PROT` band is consistent with calibration, as pass 1 said.

**Copy concentration is the multiplier.** `*PROT` YES legs priced 80–96c are 648 unique legs but 3,539 ticket copies (5.5 copies each), against 1.9 copies for standard YES (1,687 legs, 3,176 copies). Each `*PROT` miss kills about 5.0 tickets, against 1.8 for a standard miss, or about 2.7 times as many. That is why pass 1 found `*PROT` legs dominate ticket kills even though their per-leg shortfall is only 6 pp.

---

## 3. Two-sided ticket counterfactual

**Universe.** 399 tickets from Nov 1 to Dec 26 where every leg has an ask. I deduped legs within a ticket: 89 ticket IDs appear on more than one `leg_grades` row, and without the dedupe the leg counts double. A ticket counts as won only if every leg hit; cash-outs do not count (the loss-autopsy ledger trap).

**Calibration of tickets against the ask product.**

| Ticket set | Tickets | Mean legs | Won at settlement | Expected at ask (Σ Π ask) | P(that few or fewer) |
|---|---:|---:|---:|---:|---:|
| Carries a `*PROT` YES < 96c leg (B1) | 89 | 49.1 | **0** | 2.08 | 0.125 |
| No B1 leg | 310 | 31.4 | 7 | 13.81 | 0.035 |
| All | 399 | 35.3 | 7 | 15.89 | 0.011 |

Tickets win at about 44% of the ask-implied rate overall. **Even tickets without a B1 leg win at about half the implied rate**, so B1 is not the only leak. Pass 1's in-play (P5), width (P2) and same-game links are the candidates for the rest.

**Counterfactuals per rule.** The fixed-multiplier variant replaces each blocked leg with a calibrated leg at the same ask, with p = ask + 0.4 pp (CLA-715's rule-clean legs ran +0.4 pp against the ask). The expected values below use that replacement p.

| Rule | Tickets with blocked legs | Their wins | Rest-of-ticket all hit (rescue candidates) | Expected rescues at fixed multiplier | Winners carrying blocked legs | Expected winners lost |
|---|---:|---:|---:|---:|---:|---:|
| **B1**: `*PROT` YES < 96c | 89 | 0 | **24** | **4.06** | **0** | **0** |
| B2: NCAAB legs (already excluded live) | 115 | 1 | 5 | 0.88 | 1 | 0.24 |
| B1 + B2 | 196 | 1 | 30 | 5.10 | 1 | 0.24 |

**Dropping without replacement (the multiplier falls), per $1 staked at ask-implied gross before RFQ haircut and fees.**
- Across the 89 B1 tickets, the rest of the ticket won 24 times against 13.6 expected, returning 137.7 units for 89 staked.
- **This is one slate.** Dec 25 alone gave 11 wins against 2.9 expected and 111.1 of the 137.7 units. Without Dec 25, the remaining 67 tickets returned 26.6 units.

**By slate, B1 tickets:**

| Date | Tickets | Mean legs | Mean B1 legs | Median actual multiplier | Rest-of-ticket wins | Expected at ask | Drop-variant units |
|---|---:|---:|---:|---:|---:|---:|---:|
| Nov 10 | 3 | 18 | 5 | 26× | 0 | 0.32 | 0 |
| Nov 27 | 1 | 10 | 8 | 220× | 1 | 0.96 | 1.0 |
| Dec 21 | 27 | 54 | 25 | 1,470× | 3 | 2.87 | 8.3 |
| Dec 22 | 4 | 61 | 16 | 382× | 0 | 0.10 | 0 |
| Dec 23 | 16 | 56 | 11 | 163× | 0 | 0.61 | 0 |
| Dec 25 | 22 | 32 | 12 | 182× | 11 | 2.89 | 111.1 |
| Dec 26 | 16 | 63 | 43 | 1,038× | 9 | 5.84 | 17.3 |

**Reading, two-sided.**
- **Missed legs (the rescue side).** B1 legs were the *only* misses on 24 tickets. At a fixed multiplier the expected recovery is about 4 tickets in 89, against a realised 0. That is the measurable hit-rate gain.
- **Passed winners (the cost side).** No ticket that won carried a B1 leg, so the gate forgoes no winning ticket in-sample. At leg level it forgoes about 561 winning legs, because B1 legs still hit 80% of the time. Those hits are supply: a ticket needs a replacement leg at the same price.
- **Drop without replacement** does not beat replacement once Dec 25 is removed. Its apparent return is one slate of luck on 32-leg tickets.

---

## 4. P3 NFL script gate: falsified as specified

**Design.** I took NFL YES volume legs (receptions, receiving, rushing, rush-plus-receiving and passing yards, passing TDs, completions and anytime TD; `*PROT` and standard), placed Nov 1 to Dec 26 and priced 80c+, and deduped to 162 unique legs in 33 games. I joined them to the nflverse closing spread and total in `data/raw/nfl_games.csv`. The team implied total is total/2 ± spread/2.

The close is pregame information but may postdate placement. A gate in production must use the build-time consensus instead.

Pass 1's veto: team total < 22.5 **or** game total < 41.5.

| Arm | Legs | Games | Copies | Kills | Hit | Ask | Hit − ask (t) |
|---|---:|---:|---:|---:|---:|---:|---:|
| All | 162 | 33 | 847 | 172 | 79.0% | 86.9 | −7.9 (−1.88) |
| **Veto (low total)** | 87 | 24 | 433 | 98 | 83.9% | 87.0 | −3.1 (−0.69) |
| **Keep (high total)** | 75 | 20 | 414 | 74 | 73.3% | 86.8 | **−13.5 (−1.59)** |
| Veto, `*PROT` | 41 | 6 | 318 | 92 | 73.2% | 87.8 | −14.6 (−2.92) |
| Keep, `*PROT` | 33 | 4 | 306 | 39 | 75.8% | 88.1 | −12.3 (−0.94) |
| Veto, standard | 46 | 19 | 115 | 6 | 93.5% | 86.3 | **+7.2 (2.22)** |
| Keep, standard | 42 | 18 | 108 | 35 | 71.4% | 85.8 | −14.4 (−1.89) |

| Team implied total | Legs | Games | Hit − ask (t) |
|---|---:|---:|---:|
| under 19.5 | 38 | 13 | +2.3 (0.38) |
| 19.5–22 | 37 | 14 | −0.3 (−0.07) |
| 22.5–25 | 55 | 14 | −8.4 (−0.96) |
| 25.5+ | 32 | 10 | **−27.9 (−2.53)** |

The direction is wrong in both halves: up to Dec 6, the kept arm ran −16.8 against +6.5 for the vetoed arm. Realised team points relative to the implied total were −0.7 in the veto arm and −1.9 in the keep arm, so the low-total games pass 1 cited were not typical.

**Verdict.**
- The total-based veto would have removed the *better* half of NFL YES legs. Drop P3.
- The remaining NFL leak is `*PROT` YES. Both arms run −12 to −15 pp, matching pass 1's `*PROT` receiving-yards −24.6, so NFL `*PROT` YES under 96c belongs under P1.
- The 25.5+ bucket (10 games) is one of 15 looks and is not a rule. A mechanism worth a forward log: high-total favourites are where Weeks 16–18 blowouts pull starters, which overlaps FBQ-AC1228-5's seed-lock finding.

---

## 5. P7 model-versus-mid disagreement: walk-forward

**Universe.** Forward tracker, NBA and NHL (no NCAAB), last pre-tip row with ask, bid and `model_p`, priced 80c+, tip ≤ Dec 26, joined to `results.jsonl`: 11,858 legs, 227 games.

| `model_p` − mid | Legs | Games | Hit | Mid | Model | Hit − mid (t) | Hit − ask (t) |
|---|---:|---:|---:|---:|---:|---:|---:|
| −8 pp or less | 1,228 | 134 | 80.1% | 83.7 | 70.7 | **−3.6 (−2.88)** | −7.4 (−4.54) |
| −8 to −3 | 3,100 | 148 | 88.9% | 88.5 | 83.5 | +0.5 (0.71) | −0.6 |
| ±3 | 5,791 | 227 | 88.7% | 88.5 | 88.2 | +0.1 (0.31) | −0.8 |
| +3 to +8 | 1,509 | 224 | 86.1% | 84.6 | 89.4 | +1.6 (1.57) | +0.4 |
| +8 pp or more | 230 | 123 | 83.5% | 78.0 | 89.1 | +5.5 (2.20) | −0.6 |
| All | 11,858 | 227 | 87.4% | 87.3 | 85.3 | +0.1 (0.34) | −1.3 (−3.39) |

| Robustness of the −8 pp cell | Legs | Hit − mid (t) |
|---|---:|---:|
| H1 (to Dec 13) | 511 | **−6.6 (−2.84)** |
| H2 (Dec 14–26) | 717 | **−1.5 (−1.16)** |
| Quote width 2c or less | 627 | −2.9 (−1.77) |
| Width 3–4c | 459 | −1.8 (−1.05) |
| Width 5c+ | 142 | −12.6 (−3.08) |
| Width 2c or less, H2 only | 340 | −1.7 (−0.88) |
| NO side | 645 | −5.3 (−3.22) |
| YES side | 583 | −1.7 (−1.00) |
| NBA | 1,200 | −3.5 (−2.73) |
| NHL | 28 | −9.6 (−1.39) |

| Walk-forward (fit H1, score H2: 6,384 legs) | H2 Brier |
|---|---:|
| Mid | **0.10051** |
| Blend: mid + 0.4·(model − mid), β from an 11-point grid on H1 | 0.10068 |
| Mid with the −8 pp cell shifted by −3.6 pp | 0.10054 |
| min(model, mid) | 0.10284 |

**Verdict.**
- The model is badly under-confident in level (+2.1 pp against the model overall, +9.5 pp in the −8 cell), but its *direction* carried information in early December.
- That information has faded: H2 is at a third of the H1 effect, with |t| < 2. With tight quotes, the cell is −1.7 pp (t −0.88).
- The pooled signal comes mostly from wide quotes, which P2 already vetoes, and from NO legs.
- No promotion. Log a `p7_gap` field in shadow only, consistent with CLA-184 and CLA-691.

---

## 6. Dabble 16-leg auditing is blind: grader crash (new failure mode)

**Evidence.**
- `research/daily_grading_2026-12-2{6,7,8}/dabble.log` each end in `KeyError: 'legs'` at `scripts/daily_dabble_20261115.py:568`. That line is `any('market' not in l for l in slip['legs'])`.
- `grep -L '"legs"' research/dabble_tracking/slips/*.json` returns exactly one file, `2026-12-23_capture_blocker.json`. It is 6,834 bytes, modified 2026-12-23 15:35:46 PT, and its keys include `exclude_from_grading`, `status` and `next_step`. It is a blocker note, not a slip.
- The grader globs every `*.json` in `slips/` and dereferences `legs` before it would honour `exclude_from_grading`.
- There are no `daily_grading_2026-12-24` or `-25` directories, so the last successful Dabble grading run came before the note landed.

**Impact.**
- No Dabble ledger or summary has been produced for the last three daily runs. Every 16-leg slip graded "through Dec 25" and later is unaudited.
- Any Dabble calibration claim made since Dec 26 rests on stale grading.
- This is not a leg-selection error, but it disables the post-mortem loop for one of the six priority areas.

**Fix D1 (needs Blaine's yes; production code is not mine to edit).** Use either option:
- (a) Move `2026-12-23_capture_blocker.json` out of `slips/`, to `research/dabble_tracking/notes/`. That is a data move, not a code change.
- (b) Guard the loader:
  ```python
  slip = json.loads(path.read_text())
  if slip.get('exclude_from_grading') or not isinstance(slip.get('legs'), list):
      skipped.append(str(path)); continue
  ```
  Print the skipped list in the run log, and fail the run (non-zero exit) only if a file *without* `exclude_from_grading` lacks legs.

**Acceptance.**
- The next daily run writes `dabble_ledger.csv` and reports how many slips it graded.
- Every graded slip has exactly 16 legs. Add `assert slip['size'] == 16` for placed slips, logged as an audit failure rather than a crash.

---

## 7. Revised ranked fixes with implementable specs

Expected gain is in pp of ticket-leg hit rate minus price at a fixed multiplier, as in pass 1.

| Rank | Fix | Status after pass 2 | Evidence added here | Expected gain |
|---:|---|---|---|---|
| 1 | **P1′** `*PROT` YES gate, scored at the twin mid; covers NBA and NFL | Strengthened | 58% of the shortfall is the premium over the twin mid; B1 tickets 0 of 89; +4.1 expected rescues per 89 tickets; 0 winners lost | +2 to +4 (unchanged); ticket-level +4.6 wins per 100 B1 tickets |
| 2 | **D1** Dabble grader guard | New | 3 consecutive crashed runs | Restores the audit; no hit-rate claim |
| 3 | P2 universal width gate (mid = leg p) | Unchanged | P7's pooled cell is mostly 5c+ quotes (−12.6 pp) | +0.5 to +1.0 |
| 4 | P5 `START_VERIFIED` in-play gate | Unchanged | Tickets without B1 still win at half the implied rate | +0.1 to +0.2 |
| 5 | P8 per-leg exposure cap | Strengthened (variance) | `*PROT` legs carry 5.5 copies each against 1.9 for standard | 0 on hit rate |
| 6 | P7 model-below-mid flag | **Shadow only** | Decays: H1 −6.6, H2 −1.5 (t −1.16); blend loses on Brier | ~0 |
| 7 | P4 zero-mass veto | Unchanged, low prior | Points `*PROT` residual −7.0 pp is the place to try it | 0 to +0.4 |
| — | P3 NFL total gate | **Dropped** | The kept arm is worse (−13.5 against −3.1) | Negative |
| — | P6 compliance replay, P9 watchlist | Unchanged | — | — |

### 7.1 P1′ specification

**Features**, computed at build time from quotes stamped at or before `now`:
- `prot_ask`: the `*PROT` YES ask.
- `twin_ticker` = `market_ticker` with `PROT` removed from the first segment.
- `twin_bid`, `twin_ask`: the latest twin YES quote at or before `now`. Null if there is none, or if it is older than 30 minutes.
- `twin_mid` = (`twin_bid` + `twin_ask`)/2 and `twin_w` = `twin_ask` − `twin_bid`.
- `prot_premium` = `prot_ask` − `twin_mid`.
- `p_use` = `twin_mid` when present, otherwise `prot_mid` when the `*PROT` bid is present. **Never `prot_ask`.**

**Rule.**
- **PASS** if `prot_ask` ≥ 0.96 **and** `twin_w` ≤ 0.04 (or `*PROT` width ≤ 0.04 when there is no twin) **and** `p_use` ≥ Blaine's floor.
- **BLOCK** otherwise.
- Points (`KXNBAPTSPROT`) additionally requires `p_use` ≥ 0.92. This is the points residual; it is a shadow-only condition until its own forward test.
- When a safer rung on the same player is at its exposure cap, the selector moves to a **different player**, never a tighter rung (standing order).

**Pseudocode / prototype** (Python, not executed in this runner):

```python
def g739_prot_gate(leg, twin_q, prot_q, floor, now_utc):
    """leg: dict(market_ticker, side, series); *_q: dict(bid, ask, ts_utc) or None."""
    if leg["side"] != "yes" or "PROT" not in leg["series"]:
        return {"verdict": "N/A"}
    fresh = lambda q: q is not None and q.get("bid") and (now_utc - q["ts_utc"]) <= 1800
    tw = twin_q if fresh(twin_q) else None
    pa = prot_q["ask"]
    twin_mid = (tw["bid"] + tw["ask"]) / 2 if tw else None
    twin_w = (tw["ask"] - tw["bid"]) if tw else None
    prot_w = (prot_q["ask"] - prot_q["bid"]) if prot_q.get("bid") else None
    p_use = twin_mid if tw else ((prot_q["ask"] + prot_q["bid"]) / 2 if prot_w is not None else None)
    width_ok = (twin_w is not None and twin_w <= 0.04) or (twin_w is None and prot_w is not None and prot_w <= 0.04)
    reasons = []
    if pa < 0.96: reasons.append("PROT_ASK_LT_96")
    if not width_ok: reasons.append("WIDTH_GT_4C_OR_UNKNOWN")
    if p_use is None or p_use < floor: reasons.append("P_USE_BELOW_FLOOR")
    if leg["series"].startswith("KXNBAPTSPROT") and (p_use is None or p_use < 0.92):
        reasons.append("SHADOW_PTS_RESIDUAL")          # shadow-only flag
    hard = [r for r in reasons if not r.startswith("SHADOW_")]
    return {"verdict": "BLOCK" if hard else "PASS", "reasons": reasons, "p_use": p_use,
            "twin_mid": twin_mid, "twin_w": twin_w, "prot_premium": (pa - twin_mid) if twin_mid else None}
```

### 7.2 Shadow-output schema (`cla739.prot_twin_gate.v1`, one JSONL row per candidate leg per build)

| Field | Type | Definition |
|---|---|---|
| `schema` | str | `"cla739.prot_twin_gate.v1"` |
| `build_id`, `generated_pt` | str | Pool build stamp. Stamp it into every row (CLA-725 pool-rewrite trap). |
| `leg` | str | `market_ticker:side` |
| `sport`, `series`, `event` | str | Parsed from the ticker |
| `prot_ask`, `prot_bid` | float/null | `*PROT` quote at or before `now` |
| `twin_ticker` | str | Series without `PROT` |
| `twin_ask`, `twin_bid`, `twin_ts_utc` | float/null, int | Latest twin quote at or before `now` |
| `twin_mid`, `twin_w`, `prot_premium`, `p_use` | float/null | As defined in §7.1 |
| `model_p`, `p7_gap` | float/null | `model_p − p_use` (shadow field for P7) |
| `copies_planned` | int | Tickets in this wave carrying the leg (P8) |
| `verdict` | str | `PASS` / `BLOCK` / `N/A` |
| `reasons` | list | Codes from §7.1 |
| `y` | int/null | Filled at grading only, after the seal opens |

### 7.3 Promotion criteria (P1′)

1. Pre-register the rule hash in `hypothesis_families.jsonl`. This pass's 88 looks are in `CLA-739_scripts/multiple_testing_ledger.jsonl`.
2. Forward paper test on single contracts, starting only after Blaine opens the Dec 27+ seal, with one untouched holdout week.
   - Arms: BLOCK and PASS `*PROT` YES legs, NBA and NFL.
   - Size: at least 300 unique legs over at least 60 games.
3. Pass requires all three:
   - BLOCK-arm hit − `prot_ask` ≤ −3 pp at game-clustered **t ≤ −3.0**;
   - BLOCK-arm |hit − `twin_mid`| < 2 pp (the mechanism holds);
   - PASS-arm hit − `p_use` ≥ −1 pp.
4. Fail if any of these holds:
   - the BLOCK arm shows |t| < 2 against the ask;
   - the PASS arm falls 3 pp or more below `p_use`;
   - fewer than 20% of `*PROT` YES legs pass, so the ladder cannot reach the requested multiplier. Report the multiplier each rung can reach (CLA-705).
5. Ticket-level check: the gate must not reduce realised ticket wins against the ask-product expectation. In this backtest it forwent 0 winning tickets.

---

## 8. False positives, caveats and corrections

1. **The twin join covers only NBA, Dec 21–26 (5 slates, 35 games).** Forward-tracker twins do not exist for NFL or for earlier `*PROT` NBA legs. The t-values are game-clustered on 35 clusters, so treat |t| ≈ 2 as weak.
2. **Last pre-tip twin quote against placement time.** Placement time is not on `leg_grades` rows. The first-quote variant (−1.7 pp) shows the conclusion does not depend on look-ahead, but the production gate must use the at-or-before-`now` quote.
3. **The premium split (§1) and the points residual are post-hoc.** They are leads only and are logged as looks.
4. **Ticket counterfactual assumptions.** Replacement legs at p = ask + 0.4 pp, drawn independently, is optimistic if replacements come from the same games. The B1 rescues concentrate on Dec 25–26 (20 of 24), so the +4.1 figure has a wide interval. The drop-variant dollar figure (137.7 units on 89) is one slate (Dec 25) and is **not evidence**.
5. **The NFL P3 test uses the nflverse close, not the build-time consensus,** and has only 33 games. Its result is a falsification of the proposed direction, not a positive finding for the reverse.
6. **P7's H1 effect** would have passed t ≤ −2.8 on its own. This is exactly the sample-size illusion the walk-forward split exists to catch.
7. **Correction to pass 1's §1.3 bands.** Pass 1 reported `*PROT` YES 90–96c at −4.9 pp and under 90c at −8.1 pp. On unique legs with the ask averaged across copies, I get −6.6 (90–96c) and −5.8 (80–90c). The sign and the conclusion are unchanged. The split by band differs, most likely because the two passes aggregate the ask and draw the band edges differently.
8. **jq trap found here.** `null < 0.96` is `true` in jq, so a band filter written as `.a < 0.96` silently admits unpriced legs. My first B1 leg tally (891 legs) included nulls; every number above uses an explicit `.a != null`.
9. **Not done:**
   - P8 re-allocation replay. It needs a same-band replacement pool per wave; pass 1's J4 spec stands.
   - P4 zero-mass walk-forward. It needs box-score history; pass 1's J3 stands. Target it at `KXNBAPTSPROT` first.
   - P5 shadow on pool builds. The pools sit under `data/prewarm_pool/` and were not needed for these tests.

**Looks in this pass, for the multiple-testing ledger:** 88. That is 16 twin cells, 10 band cells, 15 ticket cells, 15 P3 cells and 32 P7 cells (including the 11-point β grid). None is confirmatory.

---

## Appendix A. Cell programs (inline `jq`, absolute paths; S = `research/claude_architect/reports/CLA-739_scripts`)

**A1. Twin join** (§1). `cat S/twin_quotes.jsonl S/placed_ticket_legs.jsonl | jq -n -c` reduces into `Q[tk]` (twin quotes) and `L[l]` (`*PROT` YES ticket-legs). For each unique leg it sets `occ` = copies, `kills` = Σ(1 − y), `a` = mean non-null ask, `m1` = (a1 + b1)/2, `w1` = a1 − b1 and `m0` = first-quote mid. It keeps legs whose twin has `b1` > 0. Output: `S/prot_twin_join.jsonl`.

**A2. Band and series cells** (§1). `jq -s` with `cl(f)` clustered on `.ev` (the Kalshi event token = `split("-")[1]`). Each cell reports n, games, hit, `*PROT` ask, twin mid, twin ask, width, and hit − price with t, plus Brier at the `*PROT` ask and at the twin mid.

**A3. Ticket counterfactual** (§3). `group_by(.t) | map(unique_by(.l)) | map(select(all(.a != null)))`. Then, per ticket:
- `pask` = Π a;
- `prep` = Π(a + 0.004) over blocked legs;
- `cwon` = all non-blocked legs hit.

Rescue candidates are tickets that lost with `cwon` true and at least one non-blocked leg. Expected rescues = Σ `prep` over them. Expected winners lost = Σ(1 − `prep`) over winning tickets with blocked legs. Poisson tails use `lgamma`.

**A4. NFL join** (§4). `grep -h "^2026_" data/raw/nfl_games.csv | cat - S/placed_ticket_legs.jsonl | jq -R -n -c` dispatches on lines starting with `{`. Game key = `"26" + MON + DD + away + home`, with JAX→JAC and LA→LAR. Team implied total = total/2 + spread/2 for home, total/2 − spread/2 for away. Fields used: 4, 7, 8, 9, 10, 26 and 29 of the CSV.

**A5. P7** (§5). `grep -h -v '"sport":"ncaab"' research/forward_tracker/log.jsonl | jq -c 'select(ask, bid>0, model_p, tip present; logged_at[0:19] < tip[0:19]; tip[0:10] <= "2026-12-26")' | jq -s 'group_by(.l) | map(max_by(.t))'`, then join `results.jsonl` with y = (result == side) and keep ask ≥ 0.80. Gap buckets are on `model_p − mid`. The walk-forward fits β ∈ {0, 0.05, …, 0.5} by minimum H1 Brier and scores H2.

**A6. Dabble** (§6). `grep -c "KeyError" research/daily_grading_2026-12-2{6,7,8}/dabble.log` was run per file. `grep -L '"legs"' research/dabble_tracking/slips/*.json` found the file, `jq -c keys` read its keys, and `sed -n 545,570p scripts/daily_dabble_20261115.py` showed the loader (read only).
