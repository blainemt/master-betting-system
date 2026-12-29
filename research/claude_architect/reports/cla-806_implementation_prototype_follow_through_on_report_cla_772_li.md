# CLA-806: Implementation prototype — follow-through on CLA-772 (live and sharp-market integration of CLA-740), pass 3

**Worker:** Claude Architect, Worker 5. **Written:** Dec 28, 2026, 11:46 AM to about 12:30 PM PT.
**Builds on:** `cla-772_live_and_sharp_market_integration_follow_through_on_report_c.md` (pass 2, "CLA-772"), which specified `cla772.live_fill_gate.v1` and left a Python prototype that was never run. This pass does not repeat CLA-772's tables. It (a) **executes** the gate on every December ticket and placed leg on disk, (b) re-tests CLA-772's three quantitative claims with designs CLA-772 did not use (rolling-origin refits, posted-versus-target replay, a realized swap backtest, Brier scores), and (c) fixes 26 defects a desk check found in the CLA-772 port plus two new ones the fixtures exposed.
**Scope and safety:** research, spec and prototype only. The research-only hold of Dec 27 applies. I placed no bets, sent or accepted no RFQs, touched no Dabble slip, edited no production code, touched no daemon and changed no git state. I opened no SQLite database, `-wal`/`-shm` file, parquet file or protected app, and made no network call. Sports: NBA, NFL, NHL, NCAAB (informational only; never on live tickets) and NCAAF. MLB has no placed December legs. No soccer, tennis or UFC.
**Holdout:** every graded outcome is from a game on or before **Dec 26, 2026** (`tk740.jsonl` and `l765.jsonl` already exclude 26DEC27+ legs). I opened no Dec 27+ result, settlement or fill. I listed the prewarm pool snapshots (Dec 26 19:19 PT onward) only to check which leg kinds they hold. I used no prices or outcomes from them.
**Tools:** inline one-line `jq` only. This runner refuses `python3`, so the **jq stages are the executed prototype**. The Python port in `CLA-806_scripts/` is written to match the jq output on the fixtures, but it has **not been executed**. Programs and check values are in `CLA-806_scripts/README.md`.

---

## 1. Summary

1. **The gate now runs on data on disk.**
   - `stage_a_leg_tagger.jq` tags all 10,953 placed December legs.
   - `stage_b_ticket_gate.jq` writes one `cla806.live_fill_gate.v2` shadow row for each of the 264 tickets (`shadow806_replay.jsonl`).
   - Verdicts: **63 OK, 159 REBUILD, 42 BLOCK**.
   - The most common REBUILD causes:

     | Cause | Tickets |
     |---|---|
     | NCAAB present | 92 |
     | Wide quote (≥ 5c) | 99 |
     | *PROT YES under 96c | 77 |
     | Overlap with an earlier ticket in the wave (Jaccard > 0.5) | 53 |

   - BLOCK comes only from started games (42 tickets), 14 of them with a *PROT YES or alt-spread NO leg in its first 20 live minutes.
   - Fixture tickets cover every action and label, with expected outputs saved, so a port can be checked line for line.
2. **Legs the gate leaves alone beat the mid in both halves.**
   - "Clean" means no action and no S1 label. Counted contract-first, game-clustered, at the gate's own price:

     | Period | Hit | Mid | Gap | t | n | Brier |
     |---|---|---|---|---|---|---|
     | Dec 1–22 | 88.0% | 85.8% | +2.1 pp | 2.64 | 1,984 | 0.1007 |
     | Dec 23–26 | 89.5% | 87.0% | +2.5 pp | 1.98 | 677 | 0.0899 |

   - Flagged *PROT YES under 96c (R1) stays below the mid in both halves: −4.1 then −2.0 pp, Brier 0.124 on test.
   - The test-period clean residual is calibrated in every price band: 81.5/79.7, 88.8/87.3, 92.5/91.9 and 97.0/96.8 (hit/mid).
3. **CLA-772's leg-count term in the fill model survives refitting, but it is not a large gain.**
   - Method: refit before each of 12 slate dates, Dec 9–26, 166 out-of-sample tickets.

     | Model | Pooled RMSE of log fill ratio |
     |---|---|
     | Constant | 0.782 |
     | f1: posted only | 0.572 |
     | f2: posted + legs | 0.567 |

   - On the Dec 23–26 folds, f2 scores 0.412 against 0.449 for f1. That reproduces CLA-772's single-split result.
   - The coefficients are stable: posted slope −0.37 to −0.45, leg slope +0.18 to +0.34.
   - Adding *PROT-under-96 share, in-play share or a stale-quote flag never helps. The stale-flag coefficient goes from −0.33 in early folds to about 0 in late folds, so **CLA-772's staleness lead (P1) does not survive refits**.
4. **New finding: the fill model is wrong about padded tickets, and padding is worse than CLA-772 said.** On the 140 tickets whose tag names a target multiple:
   - When posted is 1.5–3× target, f2 under-predicts the fill by a factor of **1.33** (SE 0.07 log units, n 47).
   - The realized net fill lands at a median **1.10× target**, against 0.85× target when posted is 0.8–1.05× target.
   - So posting about 2× the target buys about 1.3× more payout at half the hit chance. CLA-772's f2 arithmetic implied 1.5×.
   - Mean EV at the ask:

     | Posted ÷ target | EV per $1 |
     |---|---|
     | 0.8–1.05 | −$0.24 |
     | 1.5–3 | −$0.40 |
     | above 3 | −$0.81 |

   - Matched by target, the geometric-mean fill ratio at ≤ 1.05× is **1.26–3.11 times** that at > 1.5× (4 of 5 target groups ≥ 1.3). That is CLA-772's promotion criterion 4, checked historically, not forward.
   - A model with a "posted over target" term had 0.416 RMSE against 0.634 on the Dec 21–26 folds, but **the whole gain is one slate** (Dec 21). Without it the two tie (0.462 against 0.461). It stays a shadow lead.
5. **There is enough swap supply for the S1 shared-NO swap, and the realized swap result has the right sign.**
   - Among the placed legs alone (a lower bound on pool supply), **91%** of the 266 S1 contracts had an unshared NO in another game within ±2c. That passes CLA-772's ≥ 70% availability criterion.
   - The candidate was a tail-total NO for 37% of S1 contracts (72% on test).
   - Swapping each S1 leg for its closest-priced candidate would have gained **+3.7 pp per leg** on the realized outcomes (t 1.26; +3.8 train, +3.4 test). The S1 legs themselves stay −3.5 / −1.5 pp under the mid.
   - The accuracy half of the criterion (t ≤ −3) is still not met, so S1 stays a label.
6. **Live-clock block (L3) on test.**
   - *PROT YES or alt-spread NO legs in the first 20 live minutes hit 77.6% against an 86.8% mid on test: −9.3 pp, t −4.0, n 49.
   - Those 49 legs come from only 5 games, so the t is not trustworthy. L3 stays as specified (block), with no promotion claim.
7. **Signals to keep as labels, not price changes:**
   - **Price memory** (price = min of now and first-wave mid). Its Brier effect flips: better on train (0.1325 vs 0.1342), worse on test (0.1032 vs 0.0998). Drop it as a reprice; keep a `PRICE_ROSE` label.
   - **Wide-quote (R7) and stale-quote (P1) cells** flip sign train-to-test: +11.6 → −2.4 and +3.6 → −2.4 pp. They are quote-hygiene rules, not accuracy vetoes.
   - **Class correction** leaves leg Brier unchanged (0.1075 both). Its value is at ticket level, which is CLA-772's +22%.

**Nothing here goes live without Blaine's yes.**

---

## 2. What is new relative to CLA-772

| Question | CLA-772 | This pass |
|---|---|---|
| Does the gate run on real rows? | Python written, not executed | jq stages executed on 10,953 legs and 264 tickets; fixtures with expected outputs |
| Is the port correct? | – | Desk check: 26 defects (§7.1), plus 2 found by fixtures |
| Fill model out of sample | One split (Dec 1–22 → 23–26) | 12-fold rolling-origin refits, 6 variants (§3.1) |
| Posted-multiple ceiling | Arithmetic from f2 | Replay of 140 tagged tickets by posted ÷ target; f2 residual by k; target-aware models (§3.2) |
| S1 swap | Contrast only; supply untested | Supply at ±2c in another game; realized swap backtest (§4) |
| Calibration and Brier per gate flag | Gaps only | Hit, mid, gap, t and Brier for 13 flags × 2 periods (§5) |
| Price memory (L4) | Assumed safe because it only lowers prices | Brier on re-buys after a price rise, train and test (§5.2) |

Conventions are CLA-772's:
- **Posted** = 1/Π ask.
- **r** = net fill ÷ posted.
- **Placer mid `p2`** is the leg price. The gate's `p_leg_c` = floor(100·(p2 ∥ mid ∥ ask)), lowered only by a steam reprice.
- Leg statistics are contract-first (each slate-contract once, at its earliest placement), game-clustered.
- "Train" is Dec 1–22 and "test" is Dec 23–26.

---

## 3. Fill model and the posted-multiple ceiling

### 3.1 Rolling-origin walk-forward (`q1_rolling_fill.json`)

Each fold refits on all tickets settled before the fold date, then predicts that date. There are 12 folds (Dec 9–26) and 166 test tickets. The response is log r.

| Model | Regressors | Pooled RMSE | Dec 16–26 folds | Dec 23–26 folds (69) |
|---|---|---|---|---|
| f0 | constant | 0.782 | 0.785 | 0.543 |
| f1 | ln posted | 0.572 | 0.537 | 0.449 |
| **f2** | ln posted, ln legs | **0.567** | 0.535 | **0.412** |
| f3 | f2 + *PROT<96 share | 0.570 | 0.539 | – |
| f4 | f2 + in-play share | 0.566 | 0.529 | – |
| f5 | f2 + median leg-quote age > 90 min | 0.586 | 0.538 | – |

- f2 beats f1 on 8 of 12 folds. On Dec 9–22 (97 tickets) f1 is slightly better (0.645 vs 0.656). The leg term earns its place on the late folds.
- f2 coefficients across folds:
  - intercept 0.37 to 0.93
  - ln posted −0.37 to −0.45
  - ln legs +0.18 to +0.34
- The final fold (Dec 26) fits 0.586 / −0.379 / +0.222, close to CLA-772's 0.839 / −0.398 / +0.184.
- The f4 in-play gain (0.566 vs 0.567) is noise.
- The stale-age term (f5) makes things worse: its coefficient goes −0.33 → −0.15 → about 0 → −0.08 across folds. **P1 is retired as a fill signal.** A book re-read before computing the posted multiple remains free hygiene.

### 3.2 Posted ÷ target replay (`q2_ceiling_replay.json`, `q2b_ceiling_bins.json`, `q3_target_fill_wf.json`)

The target is parsed from the ticket tag, for example `D26_PROT_250X` → 250 and `D21_PROT80_250` → 250. Of 264 tickets, 140 have a parsable target and a fill. The f2 residual uses CLA-772's train coefficients, so it is partly in-sample.

| Posted ÷ target (k) | n | Geo-mean r | f2 residual factor (SE log) | Median fill ÷ target | Fill ≥ target | Mean EV per $1 at ask | Σ ask-implied P(win) |
|---|---|---|---|---|---|---|---|
| < 0.8 | 20 | 0.634 | 0.62 (0.09) | 0.09 | 0% | −$0.29 | 1.64 |
| 0.8–1.05 | 10 | 0.731 | 1.11 (0.13) | 0.85 | 0% | −$0.24 | 0.20 |
| 1.05–1.5 | 42 | 0.721 | 1.16 (0.08) | 0.96 | 33% | −$0.25 | 0.57 |
| 1.5–3 | 47 | 0.543 | **1.33 (0.07)** | **1.10** | 70% | −$0.40 | 0.22 |
| > 3 | 21 | 0.132 | 0.75 (0.14) | 0.96 | 48% | −$0.81 | 0.01 |

Readings:
- **Makers price toward the target, not toward the posted multiple.** From k ≈ 1 to k ≈ 2, the median fill rises from 0.85× to 1.10× target, about 1.3×. Over the same move P(hit) halves. f2 assumed fill ∝ posted^0.60, about 1.5× per doubling, and under-predicts padded fills by 1.33×. That makes padding look *less* bad than it is.
- **k < 0.8 tickets** are tags whose posted multiple ended far under the name (for example a `D25_50` tag posted at 3x). They fill 38% under f2. That fits the leg-count effect running the other way: small, short tickets.
- **Matched-target ratio** of geometric-mean r at k ≤ 1.05 over k > 1.5:

  | Target | Ratio | n (≤ 1.05 / > 1.5) |
  |---|---|---|
  | 50x | 1.26 | 6/10 |
  | 100x | 1.70 | 6/10 |
  | 250x | 1.70 | 3/13 |
  | 500x | 1.81 | 6/20 |
  | 1000x | 3.11 | 9/15 |

  4 of 5 are ≥ 1.3, CLA-772's criterion 4. This is historical and partly selection: padded tickets were built on different days.
- **A target-aware fill model is a lead, not a result.** f7 adds max(0, ln k) to f2. Over all data its fit is log r ≈ 0.35 + 0.09 ln n − 0.16 ln target − 0.79 ln k (for k > 1), so fill ≈ 1.4 · n^0.09 · target^0.84 · k^0.21.

  | Folds | f7 RMSE | f1 RMSE | f2 RMSE |
  |---|---|---|---|
  | Dec 21–26 (90 tagged tickets) | 0.416 | 0.634 | 0.633 |
  | Same, without Dec 21 (63) | 0.462 | 0.461 | – |

  Its early folds were unstable (Dec 17 fold SSE 24.7 vs 11.7). f6 (+ ln target alone) is worse than f2. So the receipt shows f2's `fill_hat` and adds a `PAD_GT3X` / `F2P_OVER_TARGET` label rather than a new model.

**Recommendation (product decision for Blaine, unchanged in direction, stronger in size):**
- Posting more than the target buys little payout: about 1.3× for 2× padding, by the replay.
- It also halves the hit chance and costs about $0.16 per $1 in EV at the ask.
- A ceiling of posted ≤ 1.0–1.05× target is the research-supported setting. The cost is that the realized multiple comes in at about 0.85× target.

---

## 4. S1 shared-NO swap: supply and realized backtest (`s1_swap806.jsonl`, `q4_s1_swap_bt.json`)

**Definitions:**
- **S1 contract** (CLA-772): a NO leg with placer mid < 0.95, not NCAAB, not *PROT<96, carried by more than 20% of the slate's tickets. This pass adds **≥ 2 tickets**, see §7.2. This build reproduces CLA-772's **266** contracts exactly.
- **Candidate**: on the same slate, an unshared (share ≤ 0.20) player-ceiling, tail-total or alt-spread NO in a **different game**, with |mid difference| ≤ 2c.
- The candidate universe is **placed legs only**, so supply is a lower bound. The current prewarm pools hold no player-ceiling NO legs at all (only *PROT YES, spreads, game totals, team totals and moneylines). The live swap pool is therefore tail-total, team-total and spread NO.

| | All (266) | Train (234) | Test (32) |
|---|---|---|---|
| Has ≥ 1 candidate | **91.0%** | 91.0% | 90.6% |
| Has a tail-total NO candidate | 36.8% | 32.1% | 71.9% |
| Median candidates | 7 | 6 | 16 |
| S1 leg gap vs mid (pp, t) | −3.8 (−1.43) | −4.1 (−1.39) | −1.9 (−0.34) |
| Best-match candidate gap | +0.8 (0.45) | +1.0 | −0.8 |
| **Paired: best candidate − S1 leg** | **+3.7 (t 1.26, n 242, 45 games)** | +3.8 (1.15) | +3.4 (0.58) |
| Paired: mean of all candidates − S1 leg | +7.7 (t 2.57) | +7.2 (2.16) | +11.6 (1.98) |
| S1 hit / best-candidate hit | 84.2% / 89.3% | 84.2 / 89.7 | 84.4 / 86.2 |

The best match was a player-ceiling NO 187 times, an alt-spread NO 32 times and a tail-total NO 23 times.

Reading:
- The availability half of CLA-772's S1 criterion (≥ 70% with a ±2c swap) is **met historically**.
- The realized swap gain has the predicted sign in both halves.
- The "mean of all candidates" row is larger, but candidates overlap across S1 legs, so its t is optimistic. The best-match row is the fair one.
- The accuracy half (shared minus unshared contrast ≤ −4 pp with t ≤ −3 on ≥ 150 forward contracts) is not met.
- So: label plus suggested swap (`s1_swap` field), no forced swap.
- The swap must also respect the standing rules. A swapped-in player-ceiling NO is still a NO ceiling, so the builder should prefer tail-total or spread NO candidates, which the gate lists first when available.

---

## 5. Calibration, hit rate and Brier by gate flag

### 5.1 Contract-first leg cells at the gate price (`q7_flag_calibration.json`)

Game-clustered t. "Brier" uses `p_leg_c/100`.

| Flag | Train n (games) | Train hit / mid / gap (t) | Train Brier | Test n (games) | Test hit / mid / gap (t) | Test Brier |
|---|---|---|---|---|---|---|
| **CLEAN** (no action, no S1) | 1,984 (125) | 88.0 / 85.8 / **+2.1 (2.64)** | 0.1007 | 677 (42) | 89.5 / 87.0 / **+2.5 (1.98)** | 0.0899 |
| R1_SWAP (*PROT YES < 96c) | 310 (12) | 80.0 / 84.1 / −4.1 (−1.12) | 0.1552 | 427 (32) | 85.0 / 87.1 / −2.0 (−1.12) | 0.1240 |
| R2 NCAAB (info) | 559 (169) | 83.0 / 80.7 / +2.3 (1.09) | 0.1511 | 1 | – | – |
| R7 wide ≥ 5c | 357 (68) | 84.0 / 72.4 / +11.6 (2.37) | 0.1901 | 338 (34) | 82.8 / 85.3 / −2.4 (−1.07) | 0.1353 |
| L3 live 0–20 *PROT/alt-NO | 7 (1) | 28.6 / 77.0 / −48.4 | 0.4054 | 49 (5) | 77.6 / 86.8 / **−9.3 (−4.0)** | 0.1799 |
| F4 started | 328 (51) | 84.1 / 78.5 / +5.7 (1.69) | 0.1542 | 239 (15) | 85.4 / 87.3 / −2.0 (−0.96) | 0.1253 |
| S1 label | 236 (36) | 84.3 / 87.8 / −3.5 (−1.23) | 0.1262 | 32 (11) | 84.4 / 85.9 / −1.5 (−0.28) | 0.1282 |
| P1 stale > 90 min | 801 (198) | 88.5 / 84.9 / +3.6 (3.16) | 0.1017 | 134 (19) | 85.1 / 87.3 / −2.2 (−0.85) | 0.1255 |
| STEAM_AGAINST ≤ −3c | 13 (10) | 61.5 / 79.0 / −17.5 (−1.08) | 0.2511 | 5 (3) | 80.0 / 85.8 / −5.8 | 0.1530 |
| STEAM_FOR ≥ +3c | 28 (15) | 92.9 / 84.0 / +8.9 (1.52) | 0.0829 | 1 | – | – |
| NEWS_IN_FLIGHT | 108 (13) | 83.3 / 86.4 / −3.1 (−0.81) | 0.1406 | 66 (8) | 90.9 / 85.9 / +5.0 (1.13) | 0.0944 |
| START_UNKNOWN | 48 (13) | 79.2 / 81.0 / −1.8 | 0.1245 | 415 (22) | 85.5 / 85.8 / −0.2 | 0.1179 |

Test-period CLEAN legs (residual class) by price band, hit / mid:

| Band | n | Hit | Mid |
|---|---|---|---|
| < 85c | 352 | 81.5 | 79.7 |
| 85–90c | 260 | 88.8 | 87.3 |
| 90–95c | 228 | 92.5 | 91.9 |
| ≥ 95c | 133 | 97.0 | 96.8 |

Readings for winning each leg:
- **Protected star floors.** A *PROT YES at ≥ 96c is the only *PROT the gate keeps. The 2,626 *PROT YES rows split into:
  - 2,080 R1 (< 96c)
  - 116 at ≥ 96c
  - 430 with no price on record (`NO_PRICE_REMOVE`)

  The R1 class loses to the mid in both halves and has the worst Brier among pregame classes. The rule does not change.
- **Boosters.** Tail-total NO is the one class the steam reprice acts on. Steam-against cells are tiny (13 + 5) but negative in both halves. The reprice only lowers the price. Steam-for is never used to raise a price.
- **Live 0–20.** It is the worst test cell, but from 5 games.
- **Hygiene rules are not accuracy evidence.** R7 and P1 flip sign between halves. R7 stays because a 5c spread makes the mid unreliable for the fill, not because those legs lose.

### 5.2 Price memory and class correction (`q5_brier_memory_class.json`)

| Set | n (games) | Hit | Mid now | Memory price (min of first-wave and now) | Brier, mid | Brier, memory | Brier, class-corrected |
|---|---|---|---|---|---|---|---|
| Re-buys after a price rise, train | 306 (91) | 83.7 | 87.3 | 86.0 | 0.1342 | **0.1325** | 0.1343 |
| Re-buys after a price rise, test | 239 (28) | 88.3 | 88.6 | 86.7 | **0.0998** | 0.1032 | 0.0993 |
| All test contracts except NCAAB | 1,434 (43) | 87.2 | 87.0 | 87.0 | 0.1075 | 0.1075 | 0.1075 |

- Price memory (CLA-765's L4, carried into CLA-772 as R1's `p_leg`) helps on train and hurts on test. **v2 drops it from the price** and keeps it as a `PRICE_ROSE` label.
- Class gaps (train: *PROT<96 −4.4, NCAAB +2.0, shared NO −4.1, residual +2.6 pp) do not move leg Brier. They matter only when compounded over a ticket. CLA-772 showed +22% expected held wins from the *PROT swap alone.

---

## 6. Executed replay of the gate (`shadow806_replay.jsonl`, `q6_replay_summary.json`)

The replay runs in `mode: "replay"`. Every December ticket is evaluated as if the gate had run at its placement. Started games are blocked (F4) because no "live ticket requested" flag exists in history.

| Verdict | Tickets | Train / test | Median posted | Σ P(win) at gate price | Wins | Geo-mean fill ratio r |
|---|---|---|---|---|---|---|
| OK | 63 | 40 / 23 | 119x | 0.52 | 2 | 0.71 |
| REBUILD | 159 | 108 / 51 | 150x | 3.51 | 0 | 0.55 |
| BLOCK | 42 | 29 / 13 | 666x | 0.07 | 0 | 0.32 |

Most common reason combinations on non-OK tickets:

| Reasons | Tickets |
|---|---|
| NCAAB | 52 |
| *PROT<96 + wide | 32 |
| NCAAB + overlap | 19 |
| *PROT<96 + overlap + wide | 13 |
| Started + live 0–20 + *PROT<96 + wide | 12 |
| No price | 11 |

Ticket labels:

| Label | Tickets |
|---|---|
| EXPECT_SHORT_FILL (f2 r_hat < 0.50) | 116 |
| F2P_OVER_TARGET | 115 |
| HAS_S1_LEG | 114 |
| MAJORITY_STALE | 30 |
| NO_LEG_FEATURES (ticket missing from `l765`) | 29 |
| PAD_GT3X | 21 |

Reading:
- The REBUILD bucket holds most of the expected wins (3.5 of 4.1) because it holds most of the small and medium tickets. Verdicts sort *construction*, not luck. With 2 wins in 264 tickets, a won-ticket comparison has no power. That is why §5 grades legs.
- OK tickets filled best: r 0.71 against 0.55 and 0.32. Part of that is size; part is that clean legs are mostly TIGHT quotes.
- The two wins (posted 1.9x and 2.3x) were both OK.
- 29 tickets have no leg features. The gate labels them and does not guess. In live use every ticket has its legs, so this label should never appear.

---

## 7. Prototype: `cla806.live_fill_gate.v2` (shadow only)

### 7.1 Files (`CLA-806_scripts/`)

| File | Status |
|---|---|
| `stage_a_leg_tagger.jq` | **Executed.** Leg tagger. Input: `l765`-shaped leg rows plus S1 swap rows (`ncand` key). Output: `legs806.jsonl` |
| `stage_b_ticket_gate.jq` | **Executed.** Ticket gate. Input: `tk806`-shaped tickets plus tagged legs. Output: shadow JSONL |
| `fixtures806_legs.jsonl`, `fixtures806_tickets.jsonl` | 20 leg rows plus 1 S1 row, 5 tickets on 2 synthetic slates (Dec 30 and 31; no real outcome) |
| `fixtures806_legs_expected.jsonl`, `fixtures806_shadow_expected.jsonl` | Outputs of the two executed stages on the fixtures, the test oracle |
| `cla806_live_fill_gate.py`, `test_cla806_live_fill_gate.py` | Stdlib port and unittest asserting equality with the expected files. **Not executed** (Python refused here) |
| `desk_check_cla772_port.md` | 26 defects in the CLA-772 port, with fixes |
| `tk806.jsonl`, `s1_swap806.jsonl`, `legs806.jsonl`, `shadow806_replay.jsonl`, `q1`–`q7` | Extracts and analysis outputs |

The fixtures cover each desk-check case:

| Fixture leg | Expected result |
|---|---|
| Protas YES | Not *PROT |
| Tatum 95.5c mid | R1 at 95c |
| Brown 96c | No R1 |
| NCAAB caught by series prefix, blank sport | R2 |
| Brunson, unknown start | `START_UNKNOWN` + `L3_UNVERIFIED` |
| James, live minute 10 | L3 + F4 |
| GSW alt spread, live minute 30 | F4 only |
| NHL total, −3c steam | Repriced 92 → 90 |
| Towns ceiling, −3c steam | Labelled, not repriced |
| McDavid, null price | NO_PRICE_REMOVE |
| Draisaitl, 5c wide | R7 |
| Cook, 88 → 91 | `PRICE_ROSE` |

| Fixture ticket | Expected result |
|---|---|
| FX5 (copy of FX1) | R5 |
| FX4 (alone on its slate) | Jaccard 0, r_hat clipped |
| FX2 (*PROT at exactly 96, S1 labels only) | OK |

### 7.2 Changes from v1 (CLA-772), each tied to evidence

| # | Change | Why |
|---|---|---|
| 1 | Labels never change the verdict: `EXPECT_SHORT_FILL`, `RFQ_THIN`, S1, P1 and steam stay labels | v1 put them in actions, so almost every 250x+ ticket would REBUILD (desk check #1) |
| 2 | Wave overlap (R5) compares with **earlier** tickets of the slate only, ordered by first placement time | v1 compared a ticket with itself, so R5 always fired (#2) |
| 3 | Price = floor(100 · (mid ∥ ask)), integer cents; null price → `NO_PRICE_REMOVE` | Float cents and null asks crashed v1 (#6, #9); 1,189 real rows have no price |
| 4 | *PROT = series suffix `PROT` on the ticker's series and side yes; NCAAB = sport **or** series prefix `KXNCAAMB`/`KXNCAAB` | Protas trap; blank-sport NCAAB (#12, #13). The real data has 9 Protas legs, all correctly not *PROT |
| 5 | Steam reprice only on game-line and tail-total classes, as price = min(price, cents(mid now)); never up | v1 repriced every class and double-counted the move (#16); §5.1 steam cells |
| 6 | Price memory removed from the price; `PRICE_ROSE` label kept | §5.2: Brier flips train to test |
| 7 | S1 needs share > 0.20 **and ≥ 2 tickets** carrying the contract | **New defect from fixtures.** On a slate with ≤ 4 tickets, any single-ticket NO has share ≥ 0.25. No effect on the December data (all 269 labelled contracts are multi-ticket), but it would fire on small live waves |
| 8 | `r_hat` clipped to ≤ 1.0 | **New defect from fixtures.** At posted 1.06x f2 gives 2.26, outside the fitted range |
| 9 | Unknown start: `START_UNKNOWN` label; on *PROT YES or alt-spread NO also `L3_UNVERIFIED`. In `mode: "live"` this becomes the action `HOLD_START_UNKNOWN` (fail closed) | Desk check #3; 2,310 replay legs lack a start time because of data gaps, not live uncertainty |
| 10 | P1 is hygiene only (re-read the book if a quote is > 30 min old); `P1_STALE_QUOTE` (> 90 min) and `MAJORITY_STALE` are labels | §3.1 f5 and §5.1 P1 flip |
| 11 | Ticket target parsed from the label; null → `NO_TARGET_TAG`; `F2P_OVER_TARGET` (k > 1.0) and `PAD_GT3X` (k > 3) labels | Desk check #10; §3.2 |
| 12 | Both `r_hat_f1` and `r_hat_f2` reported | §3.1: they tie on pooled RMSE; f2 wins late |

Open items not built here (data not on disk):
- RFQ depth (`DP`) from receipts; quotes must be read as gross payout multiples (#19)
- realized re-quote rule R4 (#5)
- same-player YES unstack W3, which needs a player-game key (#18)
- trim order for F2′ (#21)

These stay as spec lines from CLA-772 §7.2.

### 7.3 Exact feature definitions and thresholds (v2)

| ID | Definition | Threshold → effect | Status |
|---|---|---|---|
| PX | `p_c` = floor(100·(p2 ∥ mid ∥ ask) + 1e−6) | null → action `NO_PRICE_REMOVE` | executed |
| R1 | *PROT YES and `p_leg_c` < 96 | action `R1_SWAP` (another player's 96c+ *PROT, or a game line or tail-total NO at a similar price; never a tighter rung on the same player) | executed; needs Blaine's yes |
| R2 | NCAAB by sport or series prefix | action `R2_REMOVE_NCAAB` | standing order |
| R7 | ask − bid, rounded to cents, ≥ 5 | action `R7_REMOVE_WIDE` | executed |
| L3 | 0 < live minutes < 21 and (*PROT YES or ALT_SPREAD_NO) | action `L3_BLOCK` | executed |
| F4 | live minutes > 0 | action `F4_BLOCK_STARTED`, unless Blaine requested a live ticket in-session | executed |
| SU | start unknown | label; live mode: action `HOLD_START_UNKNOWN` on *PROT YES / ALT_SPREAD_NO | executed (replay) |
| ST | `steam_c` = round(100·(mid now − mid 60 min ago)), our side | ≤ −3 → `STEAM_AGAINST` (and reprice down if line-type); ≥ +3 → `STEAM_FOR` (no effect); null → `NO_STEAM_INPUT` | executed |
| S1 | NO, price < 0.95, not NCAAB, not *PROT<96, share > 0.20, ≥ 2 tickets | label `S1_SWAP_SHADOW` + `s1_swap` (closest unshared NO in another game, ±2c) + `s1_ncand` | executed |
| P1 | tracker quote age > 90 min | label | executed |
| PR | `p_c` > first-wave `p_c` | label `PRICE_ROSE` | executed |
| NW | public injury news not yet in our snapshot | label `NEWS_IN_FLIGHT` | executed |
| R5 | max Jaccard with earlier same-slate tickets > 0.50 | ticket action `R5_REBUILD_OVERLAP` | executed |
| FH | `r_hat_f1` = min(1, exp(1.314 − 0.369 ln posted)); `r_hat_f2` = min(1, exp(0.839 − 0.398 ln posted + 0.184 ln legs)); `fill_hat_f2` = r_hat_f2 × posted | `r_hat_f2` < 0.50 → label `EXPECT_SHORT_FILL` | executed |
| F2′ | k = posted ÷ target | > 1.0 → `F2P_OVER_TARGET`; > 3 → `PAD_GT3X` | labels; ceiling is Blaine's product decision |
| V | verdict | BLOCK if any leg action contains BLOCK; else REBUILD if any leg or ticket action; else OK | executed |

### 7.4 Pseudocode (as the jq runs it)

```
stage A, per slate date D:
  nt = distinct tickets on D; for each contract c: share[c] = tickets(c)/nt, count[c] = tickets(c)
  first_wave[c] = p2 of the earliest-T copy with p2
  for each leg copy x:
    p = p2 or mid or ask; pc = floor(100p)
    prot_yes = series(x) ends "PROT" and side yes;  ncaab = sport ncaab or series starts KXNCAAMB/KXNCAAB
    steam = round(100(mnow - m60)) if both present
    p_leg = min(pc, floor(100 mnow)) if steam <= -3 and line-type class, else pc
    actions: NO_PRICE_REMOVE | R2 | R1 (prot_yes and p_leg < 96) | R7 (width >= 5) | L3 | F4
    labels:  START_UNKNOWN, L3_UNVERIFIED, STEAM_*, REPRICED_DOWN, P1, PRICE_ROSE, S1 (+swap), NEWS
stage B, per slate D, tickets ordered by first placement:
  jac = max Jaccard of leg set with every EARLIER ticket on D
  posted = 1/prod(ask); r_hat_f1, r_hat_f2 clipped to 1; fill_hat
  ticket_actions: R5 if jac > 0.5
  ticket_labels: EXPECT_SHORT_FILL, F2P_OVER_TARGET, PAD_GT3X, NO_TARGET_TAG, NO/PARTIAL_LEG_FEATURES, HAS_S1_LEG, MAJORITY_STALE
  verdict = BLOCK > REBUILD > OK (labels never count)
```

### 7.5 Shadow-output schema (`cla806.live_fill_gate.v2`, one JSON object per ticket per line)

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `"cla806.live_fill_gate.v2"` |
| `mode` | `"replay"` \| `"live"` | live: fail-closed start check; F4 waived only with an in-session live request |
| `slate_date`, `ticket`, `tag` | string | |
| `wave_rank` | int | Order within the slate by first placement |
| `n_legs`, `n_rows` | int | Legs on the ticket; legs with gate features |
| `posted_mult`, `target_mult`, `k_post_over_target` | number \| null | |
| `r_hat_f1`, `r_hat_f2`, `fill_hat_f2` | number \| null | Clipped at r ≤ 1 |
| `p_ticket_mid` | number \| null | Π `p_leg_c`/100 over unique legs; null if any leg lacks a price |
| `jaccard_max` | number | Versus earlier tickets only |
| `leg_action_counts` | object | Action → number of leg rows |
| `ticket_actions`, `ticket_labels` | string[] | |
| `verdict` | `"OK"` \| `"REBUILD"` \| `"BLOCK"` | |
| `r_realized`, `outcome`, `n_miss`, `graded_at` | filled after the fill and once after settlement | Replay: through Dec 26 |
| `rows[]` | `{leg, cls, p_leg_c, share, lead, y, actions[], labels[], s1_swap}` | One per leg copy |

Consumers:
- **Kalshi parlay builder.** Read `verdict`. On REBUILD, apply leg actions in this order: NO_PRICE_REMOVE, R2, R7, R1 swap (switch player, never a tighter rung), then R5 rebuild from another pool slice. *PROT stays mandatory on every YES player prop, and Protected Picks stays on. Use `s1_swap` only as a suggestion, preferring tail-total or spread NO. Show `fill_hat_f2` and `k_post_over_target` on the pre-RFQ receipt.
- **Dabble 16-leg builder.**
  - Read leg rows only. FH, F2′, R5 and DP do not apply, since Dabble has no maker discount.
  - Slips must stay exactly 16 legs. A removed or swapped leg is replaced, never dropped.
  - Arithmetic at test-period rates, assuming independence:

    | All 16 legs | Slip hit |
    |---|---|
    | Clean legs at their mid (87.0%) | 10.8% |
    | Clean legs at their realized rate (89.5%) | 17.0% |

    Each R1-class leg (85.0% realized) in place of a clean leg multiplies the slip by about 0.95.
  - NHL slips wait for goalie and injury reports.
- **Pre-bet audit.** Store the shadow row as the immutable pre-bet snapshot. Compare `r_realized` with `r_hat_*` after the fill. Grade `rows[].y` once after settlement with the preregistered grader. Never use `--skip-audit` on a live ticket.

---

## 8. Promotion criteria (updated; nothing binds until Blaine says yes)

1. **Preregister** v2: thresholds in §7.3, f1/f2 coefficients, the stage programs and the fixtures. This must be committed by an authorized session, not this worker. Count every variant in the ledger.
2. **Shadow ≥ 14 slates**, mode `live`, graded once per slate. Keep the Jan 15 – Feb 25, 2027 window untouched.
3. **Port parity first.** The Python port must reproduce both `*_expected.jsonl` files exactly, and the jq replay on `l765`/`tk806`, before any shadow slate.
4. **FH display.** On ≥ 60 forward tickets, f2 (or f1) RMSE must be ≤ 0.85 × the constant model's RMSE. Historical rolling ratio: 0.567/0.782 = 0.73. The target-aware f7 needs a forward win that survives dropping any single slate.
5. **F2′ ceiling.** Forward matched-target r ratio (k ≤ 1.05 vs k > 1.5) must be ≥ 1.3 in ≥ 3 target groups. It is met historically (1.26–3.11). Then Blaine decides the payout-versus-hit trade.
6. **S1 swap.**
   - Availability (≥ 70% with a ±2c swap) is met historically at 91%. It must be re-checked against live pools, which today hold no player-ceiling NO.
   - Accuracy: a forward shared-minus-unshared contrast ≤ −4 pp with t ≤ −3 on ≥ 150 contracts, **and** a forward paired best-swap gain > 0 with t ≥ 2.
7. **R1 / L3.**
   - R1 needs a forward *PROT<96 gap ≤ −3 pp with t ≤ −3. The current gaps are −4.1 and −2.0.
   - L3 needs ≥ 100 live 0–20 contracts from ≥ 15 games. The current test cell is −9.3 pp but from 5 games.
8. **Retired from promotion tracking:** P1 as a fill or accuracy signal, price memory as a reprice, and R7 as an accuracy veto. They stay as hygiene or labels.

---

## 9. Multiple-testing ledger and limits

**Ledger.** `CLA-806_scripts/multiple_testing_ledger.jsonl` lists the look families run here:
- 6 rolling fill models and 2 target models
- 5 ceiling bins and a matched-target ratio
- S1 supply and swap
- price-memory and class Brier
- 13 flags × 2 periods
- replay verdicts

That is 22 families and 72 cells. Added to CLA-772's 25 families, a Bonferroni bar at α 0.05 is |z| ≥ 3.3.
- **No accuracy cell clears it on test.** L3's t −4.0 rests on 5 clusters.
- The CLEAN-leg gap (t 2.64 train, 1.98 test) and the f2 under-prediction at k 1.5–3 (log 0.285 / SE 0.07 ≈ 4, partly in-sample) are the two structural results.

**Limits (Maya).**
- Fill data: 241 tickets with r and 140 with a target. Makers can change pricing overnight, and Dec 21 drives the f7 result.
- Target parsing is heuristic. It cannot parse tags without a number (e.g. `D26W3_90_MAX`), and some names had drifted from what was posted (k < 0.8).
- S1 swap supply comes from placed legs, not pools. The current prewarm pools offer no player-ceiling NO at all. The swap gain is per leg, not per ticket.
- In-play coverage is low (L3: 49 test contracts from 5 games). There are only 2 ticket wins, so no won-ticket comparison is possible.
- `l765` lacks start times on 2,310 legs and has no tracker age or steam path for any *PROT leg. Every *PROT live statement is about price and clock only.
- **Replay overstates BLOCK.** Replay mode blocks every started leg (F4), including December live tickets Blaine asked for, because history has no live-request flag.
- **Share denominators.** `share` counts all 277 `l765` tickets on a slate, not only the 264 in `tk806`.
- **Mixed price fallback in `PRICE_ROSE`.** It compares a copy's price, which may fall back to the mid or ask, against the first-wave `p2`.
- **S1 is judged per copy.** A contract can be S1 on one ticket and not on another when only some copies are under 95c. That explains the 266 contract-first contracts against 269 labelled ones.
- **Not executed:** the Python port and its tests (Python refused in this runner). A second desk check found no logic differences from the jq in replay mode.
- **Not verified:** sharp-book player-prop lines for *PROT floors in the Odds API plan.

---

## 10. Reproduction

All numbers come from the programs in `CLA-806_scripts/README.md`, run on the inputs as they stood on Dec 28, 11:46 AM – 12:05 PM PT:

| Input | Rows |
|---|---|
| `CLA-772_scripts/tkj772.jsonl` | 264 |
| `CLA-765_scripts/l765.jsonl` | 10,953 |
| `CLA-740_scripts/tk740.jsonl` | 264 (schema check only) |

Check values:

| Check | Value |
|---|---|
| `tk806` | 264 tickets; 143 with a parsed target, 140 of them with a fill |
| `s1_swap806` | 266 S1 contracts (equals CLA-772) |
| `legs806` | 10,953 rows; 2,626 *PROT YES; 2,080 R1 rows; 269 S1-labelled contracts; 242 with a swap |
| `shadow806_replay` | 264 tickets: 63 OK / 159 REBUILD / 42 BLOCK |
| Rolling f2 pooled RMSE | 0.567 (f1 0.572, constant 0.782) over 166 tickets |
