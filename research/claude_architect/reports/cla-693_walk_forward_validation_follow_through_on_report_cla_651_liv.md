# CLA-693 — Walk-forward validation: follow-through on CLA-651 (Live and sharp-market integration: Verdict), pass 2

**Worker:** Claude Architect, worker 3. **Date:** December 28, 2026 (PT). **Status:** research and specification only. No bets, orders or RFQs. No SQLite. No production edits. No commits.
**Builds on:** `cla-651_live_and_sharp_market_integration_verdict.md` (the gate `cla651_v1`, its `p_use` rule, G0–G7 and shadow lead S651-1). No earlier follow-through on CLA-651 exists in `reports/`, so this pass does not repeat CLA-651's horizon, ask-premium or book-age passes (A1–A5). It tests what CLA-651 **specified but never validated**: the `p_use` definition, the gates as a set on real placed legs and tickets, the final-minute gate inside the 85%+ band, the Dabble floor, and the prototype itself.
**Programs, row files and the corrected prototype:** `research/claude_architect/reports/CLA-693_scripts/` (README has every jq body and its check values).

---

## 0. Verdict (read this first)

1. **Reject one part of CLA-651: the "a rise is not credited" term in `p_use`.** CLA-651 set `p_use = min(selection mid, current mid, model_p)`. On 7,795 tight tracker legs priced 85–99.5¢ (Dec 3–26, 697 games):
   - **Risen legs.** Legs whose mid rose 2¢ or more before tip hit **0.905 against a current mid of 0.903** (796 legs, 215 games). The min rule priced them at 0.873, which under-states them by 3.2 pp (SE 1.1).
   - **Legs that rose into 90¢+.** These hit 0.920 against 0.908 (337 legs, 165 games), with the same sign in both date halves.
   - **Walk-forward.** The fixed min rule is worse than the current mid on Brier by +2.0 ×10⁻⁴ (SE 1.1) and loses on 11 of 15 test dates. A fitted walk-forward rise weight is unstable (0.56 → −0.09) and also loses (+0.36 ×10⁻⁴, SE 0.19).
   - **The one Holm-surviving cell rejects the rule.** On NCAAB total YES legs the min rule adds +8.0 ×10⁻⁴ Brier (SE 2.0, z 4.0).
   - **New rule:** `p_use = min(mid_now, model_p)`. This is the CLA-184 anchor; the current mid is the leg probability.
   - **One exception to watch, not to act on.** NBA legs that were *already* at 90¢+ and then rose a further 2¢ hit 0.908 against a current mid of 0.943 (−3.5 pp, SE 2.3; 163 legs, 74 games; same sign in both halves). That agrees in sign with sibling lead S689-1 (CLA-689: −5.6 pp on 114 legs). These legs pass the floor under either rule, so only their `p_use` value changes, not their eligibility. NCAAB legs in the same cell went the other way (+2.1 pp). It is logged as shadow flag F2 `NBA_UP_FROM_90` and cross-referenced to S689-1.
2. **The other gates hold up on real placed legs and real tickets. They are process gates and carry no probability claim.**
   - **Leg level.** Replaying `cla651_v1` on 3,025 placed legs priced 85¢+ (Dec 3–25):
     - Kept legs: 1,420 hit **0.914 against a 0.895 ask** (+1.9 pp, SE 1.5).
     - Blocked legs: 1,605 hit 0.872 against 0.906 (−3.4 pp, SE 1.7).
     - Both date halves keep the same sign.
   - **In-play block (G1).** In-play legs ran −7.0 pp against the ask (139 legs, 12 games).
   - ***PROT YES ≥ 96¢ (G0).** At 96¢ or higher, pregame legs went **109 of 109**. At 90–96¢ they ran −7.7 pp (537 legs, 29 games), and −11.1 pp when bought in play.
   - **Tickets.** "Clean" tickets, where no leg hit any G0/G1 flag: 20 tickets won 3 against 0.67 price-implied, +$102.35 on $40 staked. Flagged tickets: 193 won 2 against 7.88, −$353.34 on $361.89.
   - **Caveat on the clean-ticket result.** All three clean wins came on one date (Dec 15), and the G0 thresholds were set on December data. This is in-sample support, not walk-forward proof.
3. **A prototype defect means `cla651_v1` would never block a \*PROT YES leg under 96¢.** `cla651_verdict_gate.py:126` treats a leg as a prop only when `leg_type` or `kind` starts with "player". The pool labels every \*PROT leg `leg_type = "prot_yes_floor"`, `kind = "prot_prop"`. In the Dec 28 04:31 PT pool, **109 of 126 \*PROT legs are under 96¢** (55 of them at 90–96¢), and v1 passes all of them. The corrected detection is in `CLA-693_scripts/cla693_gate_v2_delta.py`, along with four smaller fixes (§4.2).
4. **The final-minute gate (G6) is mostly covered by the width gate (G3) inside the 85%+ band.**
   - In-game 85–99.5¢ sides with 1–3 minutes left carry an ask premium of 3.5 pp over the hit rate, against 1.3 pp earlier in the game.
   - In the last 60 seconds, 22 of 38 sides are wider than 5¢, so G3 already blocks them.
   - The 16 tight final-minute sides went 0.875 against a 0.959 ask, but on only 4 games.
   - Keep G6 as a cheap rule; it adds little beyond G3.
5. **The Dabble floor (G7, `p_use ≥ 0.92`) is inert.** The top-16 legs by mid already average 0.969, so the floor never changed a slip on 19 slates. Swapping the min rule in for the mid changed 9 of 16 picks per slate for +2 hits in total over 304 legs (297 vs 299). That is noise.
6. **S651-1 (NHL late-game shadow) still cannot be tested.** The in-game captures after Dec 13 (`research/live_game/capture/2026-12-14…26.jsonl`) hold only `live_state_v1` tape rows and no Kalshi quotes. The data prerequisite is unchanged.
7. **Promotions: 0.** Across 102 looks, the only cell above the Holm bar (z ≈ 3.48) is the NCAAB rejection in item 1, which retires a rule rather than promoting one.

---

## 1. What CLA-651 specified, and what this pass tests

| CLA-651 element | Status in CLA-651 | Test in this pass | Panel |
|---|---|---|---|
| `p_use = min(mid_sel, mid_now, model_p)` ("a rise is not credited") | Asserted from CLA-375, never tested on its own | **B1/B1b/B1c**: risen legs vs current mid; walk-forward rise weight; legs crossing into 90¢ | Tracker legs `e685` |
| G0 (\*PROT YES ≥ 96¢, NCAAB excluded, no unprotected YES prop) | Standing orders | **B3/B4/B5**: blocked vs kept realized hit, per class and half; ticket replay | Placed legs `pl_join`, `tl_lead`, `tickets` |
| G1 (block in-play legs, phase recomputed at submit) | From CLA-641/644 | **B3/B4/B5** on the same placed panels | same |
| G3 (width > 5¢ or bid < 30¢) | From CLA-125/637 | **B3**, **B2b** (overlap with G6) | placed, in-game |
| G6 (no buy in the final regulation minute) | Ask premium measured on all prices only (CLA-651 limitation 3) | **B2/B2b**: the 85%+ band by clock | In-game sides `live_sides` |
| G7 (Dabble `p_use ≥ 0.92`) | From CLA-466 | **B6/B6b**: 16-leg replay | Tracker legs |
| Prototype `cla651_verdict_gate.py` | Unexecuted | Field check against the live pool schema | `latest_pool.json` (quotes only) |
| S651-1 | Shadow, no data after Dec 13 | Data check | `live_game/capture` |

Scope is the six core sports. The tracker panel covers NBA props, NHL points and NCAAB game lines. The placed panels add NFL *PROT legs (tickets only). No MLB or NCAAF leg reached a placed panel in December.

---

## 2. Data, splits and holdout

| Panel | Rows used | Dates | Unit |
|---|---:|---|---|
| `CLA-685_scripts/e685.jsonl` (tracker legs, first/last pre-tip quote) | 7,795 at last mid 85–99.5¢, tight at both quotes (width ≤ 5¢, bid ≥ 30¢); 6,427 in walk-forward test dates | Dec 3–26 | one row per tracker leg |
| `CLA-638_scripts/live_sides.jsonl` (in-game Kalshi spread/total sides) | 2,062 first observations at mid 85–99.5¢ | Dec 9–13 | first quote per (ticker, side, clock bucket) |
| `CLA-641_scripts/pl_join.jsonl` (placed legs + nearest tracker quote) | 3,025 settled legs with fill ask ≥ 0.85 | Dec 3–25 | one row per ticket-leg |
| `CLA-641_scripts/tl_lead.jsonl` (all placed legs with lead to start) | 1,305 settled \*PROT YES legs | Dec 15–25 | one row per ticket-leg |
| `CLA-685_scripts/tickets.jsonl` | 213 settled tickets with payout | Dec 1–25 | one row per ticket |
| `data/prewarm_pool/latest_pool.json` | 171 legs (quotes and labels only) | built Dec 28 04:31 PT | schema/defect check |

**Holdout.** No result for any game on or after Dec 27 was read. The Dec 28 pool was opened for labels and asks only; it holds no outcomes. `research/live_game/capture/2026-12-27.jsonl` and `forward/dec27_*` were not opened.

**Splits.** B1b is an expanding-window walk-forward: train on all dates before the test date, test dates Dec 10–26, 15 dates. Every other table reports H1 (≤ Dec 14) and H2 (≥ Dec 15) separately as a chronological stability check. The gate thresholds were fixed before this pass (CLA-651), so the placed-leg replay is out of sample for the thresholds' *values*. It is not out of sample for their *origin*, because the 96¢ and NCAAB rules came from December data. Standard errors are clustered by game everywhere.

---

## 3. Results

### 3.1 B1: the `p_use` min rule against the current mid (tracker legs)

`pu = min(m0, m1)`, where `m0` is the first pre-tip mid and `m1` the last. "Rise" means `m1 − m0 ≥ 2¢`, "fall" means `≤ −2¢`.

| Cell | n | games | hit | mean m1 | mean pu | hit − m1, pp (SE) | hit − pu, pp (SE) | Brier m1 | Brier pu | ΔBrier ×10⁻⁴ (SE) |
|---|---:|---:|---:|---:|---:|---|---|---:|---:|---|
| All | 7,795 | 697 | 0.916 | 0.912 | 0.906 | +0.4 (0.4) | +1.0 (0.3) | 0.07585 | 0.07601 | +1.6 (0.8) |
| Rose ≥ 2¢ | 796 | 215 | 0.905 | 0.903 | 0.873 | +0.2 (1.1) | **+3.2 (1.1)** | 0.08602 | 0.08729 | +12.6 (7.6) |
| Flat | 6,645 | 666 | 0.919 | 0.914 | 0.911 | +0.5 (0.4) | +0.9 (0.4) | 0.07302 | 0.07306 | +0.4 (0.4) |
| Fell ≥ 2¢ | 354 | 158 | 0.879 | 0.889 | 0.889 | −1.0 (1.8) | −1.0 (1.8) | 0.10603 | 0.10603 | 0 |
| 85–90¢, rose | 403 | 152 | 0.888 | 0.875 | 0.844 | +1.4 (1.6) | +4.5 (1.6) | 0.09919 | 0.10159 | +24.0 (10.5) |
| 90–95¢, rose | 303 | 142 | 0.908 | 0.922 | 0.892 | −1.4 (1.8) | +1.5 (1.8) | 0.08458 | 0.08441 | −1.8 (13.4) |
| 95–99.5¢, rose | 90 | 72 | 0.967 | 0.965 | 0.938 | +0.2 (2.4) | +2.9 (2.4) | 0.03192 | 0.03296 | +10.4 (12.8) |
| H1, rose | 308 | 101 | 0.903 | 0.904 | 0.874 | −0.1 (1.7) | +2.9 (1.7) | 0.08715 | 0.08798 | +8.2 (14.0) |
| H2, rose | 488 | 114 | 0.906 | 0.902 | 0.872 | +0.4 (1.4) | +3.3 (1.4) | 0.08531 | 0.08685 | +15.4 (8.6) |

**By leg class (all moves; 100+ legs):**

| Class | n | games | hit | m1 | hit − m1 (SE) | ΔBrier pu − m1 ×10⁻⁴ (SE) |
|---|---:|---:|---:|---:|---|---|
| NBA NO (player ceilings) | 4,029 | 117 | 0.915 | 0.910 | +0.5 (0.5) | +1.0 (1.2) |
| NBA YES (player floors, unprotected book) | 1,539 | 113 | 0.899 | 0.897 | +0.1 (0.8) | +1.4 (2.3) |
| NHL NO (points ceilings) | 649 | 105 | 0.894 | 0.899 | −0.5 (1.5) | −0.7 (1.7) |
| NCAAB spread NO | 793 | 354 | 0.956 | 0.949 | +0.7 (0.9) | +3.8 (2.0) |
| NCAAB total NO (tail-total boosters) | 230 | 137 | 0.913 | 0.901 | +1.2 (2.9) | −0.2 (4.9) |
| NCAAB total YES | 269 | 155 | 0.926 | 0.913 | +1.2 (2.2) | **+8.0 (2.0)** |
| NCAAB moneyline YES | 188 | 188 | 0.952 | 0.943 | +0.9 (1.5) | +3.7 (6.2) |

**B1c: legs that rose into the 90¢ floor (tight both quotes, `m1 ≥ 0.90`):**

| Cell | n | games | hit | m0 | m1 | ask1 | hit − m1 (SE) | H1 / H2 hit − m1 |
|---|---:|---:|---:|---:|---:|---:|---|---|
| Rose into 90¢ (`m0 < 0.90`) | 337 | 165 | 0.920 | 0.885 | 0.908 | 0.918 | +1.2 (1.5) | +1.8 (111) / +0.8 (226) |
| Ask rose into 90¢ (`a0 < 0.90 ≤ a1`) | 98 | 74 | 0.918 | 0.869 | 0.909 | 0.918 | +1.0 (2.6) | +1.2 / +0.9 |
| Stayed 90¢+ (`m0 ≥ 0.90`) | 4,306 | 644 | 0.939 | 0.938 | 0.939 | 0.949 | 0.0 (0.4) | −1.1 / +0.5 |
| Rose into 90¢: NBA | 251 | 96 | 0.912 | 0.885 | 0.908 | 0.917 | +0.4 (1.8) | — |
| Rose into 90¢: NCAAB | 66 | 56 | 0.939 | 0.885 | 0.911 | 0.920 | +2.9 (2.9) | — |
| Rose into 90¢: NHL | 20 | 13 | 0.950 | 0.891 | 0.904 | 0.913 | +4.6 (4.5) | — |

**B1b: walk-forward (expanding window, 15 test dates Dec 10–26, 6,427 test legs, 624 risen):**

| Arm | Test Brier | Δ vs current mid ×10⁻⁴ (date-clustered SE) | Dates worse / better |
|---|---:|---|---|
| Current mid `m1` | 0.074258 | — | — |
| Fitted rise haircut `m1 − w·max(0, m1 − m0)` | 0.074294 | +0.36 (0.19) | 10 worse |
| Fixed min rule `min(m0, m1)` (CLA-651) | 0.074461 | +2.03 (1.13) | 11 worse / 3 better |

The fitted weight starts at 0.56 on the Dec 3–9 training data and decays to −0.09 by Dec 26 (range −0.19 to 0.56). Once the training sample is large, it says a rise should be credited in full.

**Reading.** On real tracker quotes, a mid that rises before tip is **right**. The mid follows information (injury news, lineup confirmations, steam), and CLA-635/638/645 already showed it absorbs that information. Discarding a rise throws away good legs: 337 legs that rose into 90¢+ hit 0.920. Following a fall (`min` = `m1` when the mid falls) is already what the current mid does, so the min rule only ever *removes* information. This matches CLA-184 (`min(model, mid)` holds) and CLA-685 (drift haircuts on the fresh mid fail walk-forward). CLA-651 took the "selection mid" term from CLA-375. I did not re-read CLA-375's panel, so I cannot say whether the term holds over the shorter selection-to-fill gap of a single wave (see §8). On a first-quote-of-day anchor it does not hold.

**B1d. Cross-check with sibling lead S689-1** (screened at 90–99¢ tight, rose ≥ 2¢):

| Sport | Tight at last quote | n | games | hit | m0 | m1 | hit − m1 pp (SE) | hit − m0 pp | H1 / H2 / Dec 22+ hit − m1 |
|---|---|---:|---:|---:|---:|---:|---|---:|---|
| NBA | yes | 163 | 74 | 0.908 | 0.919 | 0.943 | −3.5 (2.3) | −1.1 | −2.3 (63) / −4.2 (100) / −4.3 (49) |
| NBA | no | 10 | 9 | 0.900 | 0.913 | 0.938 | −3.8 (9.6) | −1.3 | — |
| NCAAB | yes | 50 | 44 | 0.980 | 0.936 | 0.959 | +2.1 (1.9) | +4.5 | +3.6 / +1.1 / +3.9 |
| NHL | yes | 5 | 5 | 1.000 | 0.916 | 0.937 | — | — | — |

The rise result is therefore **band-dependent**. A rise *into* the 85–90¢ or 90¢ region is information the mid gets right, or even under-prices. In NBA, a further rise from 90¢+ overshoots by about 3.5 pp. This cell (z −1.5) is too small to change the rule, and it does not affect eligibility, since `m0 ≥ 0.90` already clears the floor. It is shadow flag **F2 `NBA_UP_FROM_90`**: record it, never price on it, and test it forward together with S689-1.

**Placed-leg cross-check (B3, below).** On placed legs, the small group that crossed the 90¢ floor only through a rise (`FLOOR_RISE_ONLY`: 92 legs, 34 games) hit 0.870, which is −4.1 pp against `mnow` (SE 4.6). It points the other way, but it is a tenth of the tracker sample and not significant. It is logged as shadow flag **F1 ROSE_INTO_FLOOR** so it can be watched forward. It does not override the tracker result.

### 3.2 B2: final-minute ask premium inside the 85%+ band (in-game sides, Dec 9–13)

First observation per (ticker, side, clock bucket), mid 85–99.5¢:

| League | Regulation time left | n | games | games with a miss | hit | mid | ask | width ¢ | ask − hit pp | hit − mid pp (SE) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| NBA | > 10 min | 1,031 | 24 | 18 | 0.900 | 0.906 | 0.913 | 1.5 | 1.3 | −0.5 (1.9) |
| NBA | 5–10 min | 314 | 16 | 8 | 0.908 | 0.927 | 0.935 | 1.7 | 2.8 | −1.9 (3.2) |
| NBA | 3–5 min | 75 | 5 | 3 | 0.933 | 0.928 | 0.935 | 1.3 | 0.1 | +0.5 (2.6) |
| NBA | 1–3 min | 128 | 9 | 3 | 0.898 | 0.929 | 0.938 | 1.8 | 4.0 | −3.1 (5.4) |
| NBA | last 60 s | 37 | 4 | 2 | 0.919 | 0.909 | 0.949 | **8.1** | 3.0 | +1.0 (6.1) |
| NHL | > 10 min | 367 | 28 | 17 | 0.913 | 0.914 | 0.924 | 2.2 | 1.1 | −0.1 (1.6) |
| NHL | 5–10 min | 70 | 15 | 0 | 1.000 | 0.934 | 0.940 | 1.2 | −6.0 | +6.6 (—)† |
| NHL | 3–5 min | 23 | 8 | 0 | 1.000 | 0.927 | 0.934 | 1.4 | −6.6 | +7.3 (—)† |
| NHL | 1–3 min | 16 | 6 | 1 | 0.938 | 0.928 | 0.938 | 1.9 | 0.0 | +1.0 (5.8) |
| All | > 10 min | 1,398 | 52 | 35 | 0.903 | 0.908 | 0.916 | 1.7 | 1.3 | −0.4 (1.5) |
| All | 5–10 min | 384 | 31 | 8 | 0.924 | 0.928 | 0.936 | 1.6 | 1.2 | −0.4 (2.6) |
| All | 3–5 min | 98 | 13 | 3 | 0.949 | 0.928 | 0.935 | 1.4 | −1.4 | +2.1 (2.1) |
| All | 1–3 min | 144 | 15 | 4 | 0.903 | 0.929 | 0.938 | 1.8 | 3.5 | −2.6 (4.9) |
| All | last 60 s | 38 | 5 | 2 | 0.921 | 0.910 | 0.950 | 7.9 | 2.9 | +1.1 (6.0) |

† Zero miss games; the cluster SE is degenerate. These are the S651-1 games (same Dec 9–13 sample as CLA-651 and CLA-638). Not new evidence.

**B2b. Width inside the last 3 minutes:**

| Bucket | Width | n | games | hit | ask | mid |
|---|---|---:|---:|---:|---:|---:|
| 1–3 min | ≤ 5¢ | 142 | 15 | 0.901 | 0.938 | 0.929 |
| 1–3 min | > 5¢ | 2 | 2 | 1.000 | 0.930 | 0.888 |
| Last 60 s | ≤ 5¢ | 16 | 4 | 0.875 | 0.959 | 0.947 |
| Last 60 s | > 5¢ | **22** | 3 | 0.955 | 0.943 | 0.884 |

**Reading.**
- Inside the 85%+ band, the final-minute "step" CLA-651 found on all prices shows up mainly as a **width blow-out**: 7.9¢ against 1.4–1.8¢ earlier.
- 58% of final-minute sides (22 of 38) are wider than 5¢, so G3 already blocks them.
- What G6 adds is the 16 tight final-minute sides (0.875 vs a 0.959 ask, 4 games) and the 1–3 minute bucket (ask − hit 3.5 pp, 15 games), which G6 does not cover.
- None of this is significant. All of it is live-only, and live legs are blocked on every pregame ticket by G1. Keep G6 as written and add no probability claim.

### 3.3 B3: `cla651_v1` replayed on 3,025 placed legs (fill ask ≥ 0.85, Dec 3–25)

Gate order as specified: G0 NCAAB → G0 unprotected YES prop → G1 in play at fill → no tracker quote → G3 width/bid → floor (0.90). `FLOOR_RISE_ONLY` is the set that only the CLA-651 min rule would block.

| Verdict | n | games | hit | fill ask | hit − ask pp (SE) | H1 (n, pp) | H2 (n, pp) | hit − mnow pp |
|---|---:|---:|---:|---:|---|---|---|---:|
| **KEEP** | 1,420 | 111 | 0.914 | 0.895 | **+1.9 (1.5)** | 546, +2.9 | 874, +1.3 | +2.8 |
| G0 NCAAB | 646 | 136 | 0.867 | 0.908 | −4.1 (3.6) | 562, −4.9 | 84, +0.7 | −2.7 |
| G0 unprotected YES prop | 480 | 67 | 0.883 | 0.899 | −1.6 (1.9) | 235, −2.0 | 245, −1.2 | −0.1 |
| G1 in play at fill | 139 | 12 | 0.849 | 0.919 | **−7.0 (3.1)** | — | 139, −7.0 | +0.1 |
| G3 width/bid | 9 | 4 | 0.889 | 0.903 | −1.4 (12.5) | — | 9, −1.4 | +2.6 |
| Floor: `mnow` < 0.90 | 210 | 72 | 0.876 | 0.904 | −2.8 (2.8) | 76, −3.4 | 134, −2.4 | −1.3 |
| Floor: rise only (min rule) | 92 | 34 | 0.870 | 0.920 | −5.0 (4.6) | 41, −1.8 | 51, −7.6 | −4.1 |
| No tracker quote | 29 | 14 | 0.897 | 0.878 | +1.9 (7.6) | 1 | 28, +1.5 | — |

**B3b. By leg class and ask band (KEEP vs any BLOCK):**

| Cell | Verdict | n | games | hit | ask | hit − ask pp (SE) |
|---|---|---:|---:|---:|---:|---|
| Player NO ceilings (NBA, NHL) | KEEP | 1,420 | 111 | 0.914 | 0.895 | +1.9 (1.5) |
| Player NO ceilings (NBA, NHL) | BLOCK | 479 | 85 | 0.868 | 0.910 | −4.1 (2.1) |
| Unprotected YES props (NBA) | BLOCK | 480 | 67 | 0.883 | 0.899 | −1.6 (1.9) |
| NCAAB totals (tail-total boosters) | BLOCK (G0) | 366 | 105 | 0.814 | 0.907 | −9.3 (6.1) |
| NCAAB spreads | BLOCK (G0) | 268 | 119 | 0.940 | 0.911 | +3.0 (1.9) |
| Ask 90¢+ | KEEP | 566 | 89 | 0.943 | 0.929 | +1.5 (2.2); H1 +4.9 (170), H2 0.0 (396) |
| Ask 90¢+ | BLOCK | 1,141 | 203 | 0.877 | 0.920 | −4.2 (1.9); H1 −4.6 (659), H2 −3.7 (482) |
| Ask 85–90¢ | KEEP | 854 | 105 | 0.895 | 0.872 | +2.2 (1.6); H1 +2.0, H2 +2.5 |
| Ask 85–90¢ | BLOCK | 464 | 151 | 0.860 | 0.872 | −1.2 (2.4) |
| All | KEEP − BLOCK | | | | | **+5.3 pp** (approx. SE 2.3) |

**Reading.**
- The gate set separates real placed legs in the right direction, in both halves and in both ask bands. On 90¢+ legs it is worth about 6 pp of hit rate between kept and blocked (+1.5 vs −4.2).
- The tracker panel holds no \*PROT legs, so every kept leg is a NO-side player prop. \*PROT floors are covered in §3.4.
- **The NCAAB block is not uniform.** NCAAB spreads placed at 85¢+ beat their ask (+3.0), while NCAAB totals lost 9.3 pp. The standing-order exclusion stays: Blaine set it and only he can change it. The split is recorded for him and is not a proposal.

### 3.4 B4: \*PROT YES floors by ask band and phase (Dec 15–25 tickets)

| Ask band | Phase at fill | n | games | hit | ask | hit − ask pp (SE) | Sports |
|---|---|---:|---:|---:|---:|---|---|
| **≥ 96¢** | pregame | **109** | 22 | **1.000** | 0.975 | +2.5 (—)† | NBA |
| ≥ 96¢ | lead unknown | 9 | 1 | 1.000 | 0.960 | +4.0 | NFL |
| 90–96¢ | pregame | 537 | 29 | 0.845 | 0.923 | **−7.7 (3.9)** | NBA, NFL |
| 90–96¢ | in play | 59 | 6 | 0.814 | 0.925 | −11.1 (3.5) | NBA |
| 90–96¢ | lead unknown | 24 | 3 | 0.833 | 0.930 | −9.7 (10.6) | NFL |
| < 90¢ | pregame | 481 | 30 | 0.788 | 0.846 | −5.8 (2.8) | NBA, NFL |
| < 90¢ | in play | 68 | 7 | 0.765 | 0.840 | −7.6 (14.6) | NBA, NFL |

† No misses; SE degenerate.

**Reading.** This is the cleanest separation in the brief, and it is the third independent read of the 96¢ rule (CLA-276, CLA-296, now CLA-693): 109 of 109 at 96¢+, and 7.7 pp short at 90–96¢. In-play purchase makes it worse (−11.1). All rows are H2, because \*PROT legs started on Dec 15. These are the legs the v1 prototype fails to block (§4.2 D2).

### 3.5 B5: ticket-level replay (213 settled tickets, Dec 1–25)

A ticket is FLAGGED if any leg is NCAAB, an unprotected YES prop, a \*PROT YES leg under 96¢ (or with no recorded ask), or in play at fill. These flags are known before the bet. Price-implied win probability is `stake / payout`.

| Set | Tickets | Won | Price-implied wins | P(≥ observed) | Staked | Returned | P&L | Mean legs |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| CLEAN | 20 | 3 | 0.67 | 0.023 | $40.00 | $142.35 | **+$102.35** | 28.0 |
| FLAGGED | 193 | 2 | 7.88 | 0.999 | $361.89 | $8.55 | **−$353.34** | 35.7 |
| CLEAN H1 / H2 | 2 / 18 | 0 / 3 | 0.10 / 0.57 | | $1.97 / $38.03 | | −$1.97 / +$104.32 | |
| FLAGGED H1 / H2 | 93 / 100 | 1 / 1 | 4.92 / 2.95 | | $105.65 / $256.25 | | −$103.76 / −$249.59 | |

Flag mix on flagged tickets: unprotected YES prop on 114, NCAAB on 104, \*PROT under 96¢ on 55, in play on 42 (one ticket can carry several).

**Reading and caveats.**
- The direction fits the leg results, and the dollar gap is large.
- It is **not promotable evidence**:
  - all three clean wins (payouts $96.44, $14.00 and $31.91) came on Dec 15, one date;
  - 18 of the 20 clean tickets are H2;
  - the flags encode rules that were set on this same December data.
- Two side notes:
  - Ticket-leg asks are missing on 1,045 of the ticket-leg rows (178 on clean tickets), so a product-of-asks expectation is not computable. The price-implied figure from stake and payout includes the RFQ markup.
  - Clean tickets averaged 28 legs. Leg count, not the gate, is the main driver of the small win counts (CLA-679: leg-count budget H ≤ 0.357).

### 3.6 B6: Dabble 16 under the `p_use` rule and the G7 floor

Per slate (date): tight last quote, last mid 80–97¢, best leg per game, top 16. Uses tracker legs, so NBA props, NHL points and NCAAB game lines.

| Arm | Slates | Mean hits of 16 | Perfect 16/16 | ≥ 15 | Mean leg p (m1) | Expected hits (m1) | Leg Brier vs m1 |
|---|---:|---:|---:|---:|---:|---:|---:|
| A: rank by current mid | 19 | 15.63 | 13 | 18 | 0.969 | 15.50 | 0.0224 |
| B: rank by min(m0, m1) | 19 | 15.74 | 14 | 19 | 0.965 | 15.44 | 0.0165 |
| C: A + G7 (`p_use ≥ 0.92`) | 19 | 15.63 | 13 | 18 | 0.969 | 15.50 | 0.0224 |
| D: B + G7 | 17 | 15.71 | 12 | 17 | 0.967 | 15.47 | 0.0181 |

Paired (B6b): over 19 slates, B made 299 hits and A 297; B was better on 4 slates, A on 3; an average of 9 of 16 legs differ. On NBA + NHL only (5 slates with ≥ 120 tracker legs): A 78, B 77.

**Reading.** C equals A on every slate: no top-16 slip contains a leg under 92¢, so G7 never binds. B's +2 hits over 304 legs is noise, and it runs against the larger B1 result. Dabble selection by the current mid stays. G7 stays as a safety guard with no measured effect. As before, NHL slips wait for the ~2:30 PM PT goalie/injury reports, and every slip is exactly 16 legs.

### 3.7 S651-1 data check

`research/live_game/capture/2026-12-16.jsonl` and `2026-12-21.jsonl` hold only `schema = live_state_v1` rows (NBA, NHL and NCAAB game state), and a search for Kalshi quote fields in the Dec 21 file found none. `capture/joined/` and `joined_ladder/` stop at Dec 13–15, and the Dec 14–15 files are near-empty. The NHL tape after Dec 13 exists, but no in-game Kalshi price does, so S651-1's hypothesis (the mid under-states late NHL sides) cannot be tested. It stays shadow and UNMODELED.

---

## 4. Gate specification `cla651_v2` (implementable delta to CLA-651 §4)

### 4.1 Changed and new features

| Feature | v1 (CLA-651) | v2 (this brief) | Evidence |
|---|---|---|---|
| `p_use` | `min(mid_sel, mid_now, model_p, 0.85 if in_play)` | **`min(mid_now, model_p)`**; no selection term; no 0.85 live cap (live legs are blocked on pregame tickets and stay UNMODELED on live-only ones) | §3.1; CLA-184; CLA-677 (drop the cap) |
| `is_prop` | `leg_type`/`kind` startswith "player" | `kind ∈ {prot_prop, player_prop, prop}` **or** `leg_type` starts with "player" or "prot_" **or** `series` ends with "PROT" | §4.2 D2 |
| `quote_age_min` | `now − leg.quote_ts` (field absent from the pool) | `now − refresh_ts` of the placer's own GET; missing → REQUOTE `G2_no_refresh_ts` | D4 |
| `tape_stale` | `(last_play_age_s or 1e9) > 120` | missing → stale; `0` → fresh; `> 120 s` or score mismatch → stale | D3 |
| `F1_ROSE_INTO_FLOOR` | — | shadow flag: `mid_sel < floor ≤ mid_now`; no probability change | §3.1, §3.3 |
| `F2_NBA_UP_FROM_90` | — | shadow flag: NBA, `0.90 ≤ mid_sel ≤ 0.99`, `mid_now − mid_sel ≥ 0.02`; no probability change | §3.1 B1d; CLA-689 S689-1 |
| `G0_ceiling_trap_UNCHECKED` | `leg.ceiling_trap` (field absent; always passes) | flag when no rung ladder is supplied; a real check needs the player's ladder with cap state | D5 |
| `FLOOR_on_p_use` | implicit | BLOCK when `ask ≥ floor` but `p_use < floor` (floor is Blaine's requested probability floor, default 0.90) | §3.3 (floor-on-ask legs −2.8 pp); CLA-652/685 |

All other v1 gates are unchanged: G0 scope, G1 in-play recompute and unverified start, G3 width/bid, G4 book steam with real stamps, G5 news hold, G6 tape and final minute, G7 Dabble floor. Verdict precedence stays BLOCK > HOLD > REQUOTE > ELIGIBLE, and `boost = 0`.

### 4.2 Prototype defects found in `cla651_verdict_gate.py` (line numbers as of 06:30 PT Dec 28)

| ID | Line | Defect | Effect on the Dec 28 04:31 pool | Fix (in `cla693_gate_v2_delta.py`) |
|---|---|---|---|---|
| **D2** | 126 | `is_prop` only matches `leg_type`/`kind` starting with "player"; pool \*PROT legs are `prot_yes_floor` / `prot_prop` | **All 126 \*PROT legs read as non-props, so the 96¢ check never runs; 109 are under 96¢** | `is_prop_leg()` |
| D1 | 114, 204 | `mid_sel` in `p_use` | Under-states risen legs by 3.2 pp; false floor rejects | `p_use_v2()` |
| D3 | 195 | `f(age) or 1e9` makes a 0-second age stale | Fresh tape blocked on live-only tickets | `tape_stale()` |
| D4 | 148–150 | `quote_ts` is not a pool field, so `q_age` is None and **every** leg gets `G2_kalshi_quote_age` | REQUOTE carries no information | read `refresh_ts` from the placer refresh |
| D5 | 133 | `ceiling_trap` is not a pool field | The NO-ceiling-trap check silently passes | explicit UNCHECKED flag until the ladder is wired |

Field check (`grep` on `latest_pool.json`, 171 legs): present are `best_p`, `game_key`, `kind`, `leg_type`, `prob_source`, `series`, `side_ask`, `side_bid`, `start_source`. **Absent** are `selection_mid`, `quote_ts`, `last_quote_change_min`, `book_p_now`, `book_age_min`, `prop_cache_age_min`, `ceiling_trap`. G2 (quiet quote), G4 (book steam) and the `mid_sel` term therefore cannot run on today's pool without the placer or the prewarm adding those fields. In CLA-650's terms they are NOT_EVALUATED, not PASS.

### 4.3 Pseudocode (v2 delta)

```python
def leg_verdict_v2(leg, now, ticket_kind, floor=0.90):
    q = placer_refresh(leg)                           # existing GET; returns ask, bid, refresh_ts
    mid_now = (q.ask + q.bid) / 2
    prop = (leg.kind in {"prot_prop", "player_prop", "prop"}
            or leg.leg_type.startswith(("player", "prot_"))
            or leg.series.endswith("PROT"))
    if ticket_kind != "dabble" and prop and leg.side == "yes":
        if not leg.series.endswith("PROT"): return BLOCK("G0_yes_prop_not_PROT")
        if q.ask < 0.96:                    return BLOCK("G0_PROT_yes_under_96c")
    lead = minutes(leg.start_utc, now)               # recomputed at submit, never pool phase
    if ticket_kind in ("kalshi_pregame", "dabble") and lead <= 0: return BLOCK("G1_in_play")
    if q.ask - q.bid > 0.05 or q.bid < 0.30:        return BLOCK("G3")
    p_use = min(mid_now, leg.best_p if leg.prob_source == "model" else 1.0)
    if q.ask >= floor and p_use < floor:            return BLOCK("FLOOR_on_p_use")
    flags = ["F1_ROSE_INTO_FLOOR"] if leg.selection_mid is not None and leg.selection_mid < floor <= mid_now else []
    if ticket_kind == "dabble" and p_use < 0.92:     return BLOCK("G7")
    return ELIGIBLE(p_use, boost=0.0, flags=flags)
```

G4, G5 and G6 are unchanged from CLA-651 §4.4 and run between G3 and the floor.

### 4.4 Impact by leg class

| Leg class | What v2 changes | Measured effect (this brief) |
|---|---|---|
| Protected star floors (\*PROT YES) | The 96¢ block actually fires (D2). In-play purchase is blocked. | 96¢+ pregame 109/109; 90–96¢ −7.7 pp pregame, −11.1 in play |
| NO player ceilings | Kept when tight, pregame and floor-on-`p_use`. No min-rule rejects. | Kept 1,420 at +1.9 pp vs ask; blocked 479 at −4.1 |
| 90%+ legs (all) | Floor on the current mid, not on a stale first quote | Kept 566 at 0.943 vs 0.929 ask; blocked 1,141 at −4.2; risen-into-90 legs calibrated (0.920 vs 0.908) |
| Right-tail breakouts | None; no live or sharp input carries accuracy (CLA-651) | — |
| Tail-total/spread boosters | Price on the current mid (risen boosters credited). NCAAB totals stay excluded from Kalshi tickets. | NCAAB total YES min-rule Brier +8.0 ×10⁻⁴ (z 4.0); placed NCAAB totals −9.3 pp |
| Dabble 16 | Rank by the current mid; G7 is a guard | A vs B 297 vs 299 hits over 19 slates (null); G7 never binds |
| Combo multiplier efficiency | Clean tickets only (no in-play, no sub-96¢ \*PROT, no unprotected YES) | Clean +$102.35 on $40 (3 wins, one date) vs flagged −$353.34 on $361.89 |
| Pre-bet audit | Record `p_use`, `is_prop`, the NOT_EVALUATED gates and F1 in the immutable snapshot | Makes D2/D4-type silent passes visible |
| Post-mortem | Tag each miss with its v2 verdict and F1 | Separates process misses from price misses |

---

## 5. Shadow-output schema (`shadow_cla651v2_<YYYYMMDDTHHMM>.jsonl`, one row per leg per evaluation)

All CLA-651 §5 fields, plus:

| Field | Type | Meaning |
|---|---|---|
| `gate_version` | str | `cla651_v2` |
| `is_prop` | bool | v2 detection (D2) |
| `is_protected` | bool | series ends with PROT or kind `prot_prop` |
| `p_use` | float | `min(mid_now, model_p)` |
| `p_use_v1` | float/null | `min(mid_sel, mid_now, model_p)` for the side-by-side ledger |
| `refresh_ts` | ISO UTC | time of the placer GET used for `mid_now` |
| `not_evaluated` | list[str] | gates whose inputs were missing (for example `G2_quiet_quote`, `G4_book`, `G0_ceiling_trap`) |
| `flags_v2` | list[str] | includes `F1_ROSE_INTO_FLOOR`, `G0_ceiling_trap_UNCHECKED` |
| `floor` | float | Blaine's requested probability floor for the run |
| `y`, `graded_ts` | int/null, ISO | filled after settlement |

---

## 6. Promotion criteria

Nothing here enters live placement, Dabble selection or live model code until Blaine has seen it and said yes.

1. **D2 (prop detection) is a correctness fix to a research prototype, not a model change.** It needs no t-stat. It should be applied before any shadow run of the CLA-651 gate, because without it the shadow reports \*PROT legs under 96¢ as ELIGIBLE. Separately, someone should check whether the production placer enforces \*PROT YES ≥ 96¢ (outside this brief; I did not read or edit production code for it).
2. **Retiring the `mid_sel` term (D1)** removes a rule and makes the probability *less* conservative on risen legs, so it needs Blaine's sign-off like any change. The evidence bar for retiring it is met on the tracker: walk-forward loss on 11 of 15 dates, and a Holm-surviving cell (NCAAB total YES, z 4.0). Forward check: on 7 shadow slates, compare `p_use` and `p_use_v1` calibration on legs with F1 set, game-clustered, 30+ games. Retire the term if the F1 legs' residual against `mid_now` is ≥ −2 pp.
3. **Process gates G0/G1/G3/G6.** These are already shadowed under CLA-651's 7-slate rule. Report blocked-vs-kept forward hit rates per class with game-clustered SE, and recommend them to Blaine when the blocked set's residual against `p_use` is ≤ 0 on 30+ games (met in-sample here: −3.4 pp on 226 games).
4. **Probability-changing rules (S651-1, any rise or fall haircut).** Forward, real-ask, fee-inclusive. Game-clustered t ≥ 3.0 on at least 30 games and 150 first-observation legs per cell. Brier and log loss intervals entirely below the ask's. Holm-adjusted across the ledger, with one untouched holdout. Paper-tested on single contracts first. S651-1 additionally needs an in-game NHL Kalshi quote export after Dec 13; none exists.

---

## 7. Multiple-testing ledger (this brief)

| Pass | Looks | Best valid z | Holm (102 looks, first threshold z ≈ 3.48) |
|---|---:|---|---|
| B1 min rule vs mid, by move/band/class/half | 30 | **4.0** (NCAAB total YES ΔBrier, against the rule); 2.9 (risen legs residual vs pu) | 1 survives, and it **rejects** the CLA-651 term |
| B1b walk-forward arms | 2 | 1.9 (rise weight worse), 1.8 (min worse) | fail |
| B1c risen into 90¢ | 6 | 0.8 | fail |
| B1d S689-1 cross-check | 5 | −1.5 (NBA up from 90¢+) | fail |
| B2/B2b clock × league × width | 19 | −1.0 (NBA 1–3 min); NHL cells degenerate | fail |
| B3/B3b gate replay | 19 | −2.3 (G1 in play); KEEP − BLOCK +2.3 | fail |
| B4 \*PROT ask × phase | 8 | −3.2 (90–96¢ in play, 6 games: too few clusters); −2.0 (90–96¢ pregame) | fail |
| B5/B5b tickets | 7 | P = 0.023 (clean wins; one date) | fail |
| B6/B6b Dabble 16 | 6 | — (2 hits over 304 legs) | fail |
| **Total** | **102** | | **0 promotions; 1 retirement supported** |

Registered: `F1_ROSE_INTO_FLOOR` and `F2_NBA_UP_FROM_90` (shadow flags; F2 defined as NBA, `m0` in [0.90, 0.99], `mid_now − m0 ≥ 0.02`, tight at both quotes; tested jointly with S689-1). S651-1 stays registered from CLA-651 and untested.

---

## 8. Limitations

- **No \*PROT legs in the tracker.** The tracker panel has no \*PROT legs, so the `p_use` result for protected floors is inferred from the standard books. CLA-303 found the \*PROT mid equals the standard mid.
- **Selection mid is a proxy.** The "selection mid" in B1 is the first pre-tip tracker quote of the day. A real `mid_sel` is the pool snapshot that first contained the leg for a wave, which could sit closer to the fill, and CLA-375's evidence came from that shorter gap. Neither the pool nor the placer records `selection_mid` (D4/§4.2), so the shorter-gap version cannot be replayed yet.
- **Thin placed panels.** The placed-leg panel joins only legs the tracker quoted: NBA props, NHL points and NCAAB. NBA/NHL game lines, NFL and every \*PROT leg are only in `tl_lead`, which has asks but no quote path.
- **In-sample ticket replay.** The ticket replay covers December only, with rules set on December data. Its wins cluster on one date.
- **Old in-game quotes.** In-game quotes (B2) are still the Dec 9–13 sample, with final-minute cells of 4–5 games.
- **jq only.** `python3` was refused in this runner. All results come from inline jq, and the v2 delta prototype is unexecuted (it carries a `_self_check()`).

## 9. Reproduction

Run from `research/claude_architect/reports/` with the jq bodies in `CLA-693_scripts/README.md`. Every row and result file is saved there (`b1_*.jsonl` … `b6b_*.json`). No pass needs network, SQLite or credentials.

## 10. Bottom line for the next Kalshi ticket or Dabble slip

- Use the **current** Kalshi mid as the leg probability. A mid that rose before tip is right; do not fall back to the morning quote. The one soft spot is NBA legs that were already 90¢+ and kept rising (about 3.5 pp rich, not significant). Prefer them last when choosing between otherwise equal legs, but do not reprice them.
- **\*PROT YES must be 96¢ or higher at submission**, pregame only (109/109 vs −7.7 pp at 90–96¢). The CLA-651 prototype does not enforce this as written, so check it by hand until D2 is fixed.
- Keep every leg pregame and tight (width ≤ 5¢, bid ≥ 30¢), and floor on the current mid, not the ask.
- For Dabble, rank the 16 by the current mid. The 92¢ floor never binds on a top-16 slip.
- No live or sharp input raises a leg's probability. Set boost = 0.
