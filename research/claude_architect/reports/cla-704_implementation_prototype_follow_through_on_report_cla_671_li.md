# CLA-704 — Implementation Prototype: follow-through on CLA-671 (Live and Sharp-Market Integration × GB-145 §3 RFQ findings, steam, injury news and in-game state), pass 2

Claude Architect, Worker 6. Dec 28, 2026, 07:40–08:00 AM PT. Research, spec and prototype only.

- I placed no bets and sent no RFQs.
- I opened no database, no `-wal`/`-shm` file and no parquet.
- I edited no production code and restarted nothing.
- Outcomes are read only for Dec 1–26. For the Dec 27 and Dec 28 pool snapshots I read prices, phase and start times only; the Dec 27+ results holdout stays sealed.
- Scope is the six core sports. NCAAB is excluded from every live-ticket cell and appears only as a scope test.

**Tooling.** This session refused `python3`, so every number below comes from inline `jq`. The executed prototype is the jq gate `CLA-704_scripts/gate704.jq`. The Python port (`cla704_inplay_start_anchor.py`) and its 13 unit tests mirror it line by line, but **they were not executed here**. The test file asserts equality with the jq outputs in `fixtures704_expected.jsonl`.

## Executive summary

1. **New production gap: the pregame-only rule cannot work while `start_utc` can be 3 hours late.**
   - I read all 88 pool builds (Dec 26 19:19 → Dec 28 04:31 PT; 24,577 leg rows).
   - **122 rows (70 legs, 15 games) were stamped `phase: pregame` while already 19–172 min in play** (median 140 min). 120 of them had an ask ≥ 0.85, so they were eligible for a ticket.
   - Every one had `start_source` = `kalshi_occurrence_datetime(unreliable)` or no source at all. Those starts ran **+2.78 to +3.00 h late** against the Odds API commence of the same game (all 674 such rows).
   - CLA-700 first saw this on the Dec 26 pools. It recurred on Dec 27: 18 of the 122 rows are on 7 Dec 27 NBA games, from builds between about 3 and 9 PM PT.
   - CLA-671's proposed fix (P1: recompute in-play from `start_utc` at submit) **would not catch any of the 122**, because the start time itself is wrong.
   - The new check `START_VERIFIED` does catch them, using only information available at each build: take the earliest Odds API commence seen for the game in this build or an earlier one, and fail closed when none exists.
2. **The in-play shortfall is a level shift, not a function of how far the ask rose.**
   - Regressing hit − ask on (ask − pregame anchor) for in-play legs gives a slope of **−0.16 (SE 0.35, n 180, 20 games)**.
   - CLA-671's mechanism ("the leg hits at its pregame value") implies a slope of −1. That is rejected at t 2.4 overall and t 4.7 on Dec 21–26.
   - Legs whose ask stayed flat (within 3c) ran −5.7 pp, about the same as legs that rose 3–15c (−7.5 to −9.2 pp). In-play legs hit about 84% almost whatever the ask.
   - So `min(mid, anchor)` fixes the **level** of in-play legs, but only because the average rise (5.1c) happens to match the average shortfall (5.2 pp).
3. **Walk-forward (expanding window by day): no in-play probability beats the ask on Brier.**
   - A fitted chase haircut is worse: Brier +0.0069 (SE 0.0064), and λ swings between 0.03 and 1.5 from day to day.
   - `min(ask, anchor)` fixes the level (−0.15 pp vs −6.1 pp for the ask) at equal Brier.
   - On all 470 in-play legs, a flat trailing haircut (ask − h, with h ≈ 4 pp) halves the residual (−3.8 → −1.9 pp) at equal Brier.
   - These are **floor inputs only, never ranking inputs**.
4. **Mirror test: pregame, the current mid is right and earlier quotes are wrong.**
   - Pregame legs whose fill ask cleared 0.90 while their mid 60 min earlier did not hit **−0.3 pp against the current mid** (n 190, 66 games).
   - Pregame legs that rose 5c+ from their first quote hit **+12.4 pp above that first quote** (t 3.4, n 94).
   - The pregame pass-through slope is +1.34 (SE 0.67), the opposite of in play.
   - An anchor floor must therefore **never** be applied pregame. It would block good legs: about 236 floor-crossers in Dec 1–25 that hit 89.8%.
5. **Anchor coverage from pool history alone is 49% of in-play legs (NHL 20%), and it is biased.** The pool stores only in-band legs, so legs that rose into the band from below have no pregame row. CLA-671's P4 must snapshot every scanned market, not only the pool.
6. **Deliverable.** The prototype has three parts:
   - the jq gate, executed on 18 fixtures and replayed as-of on all 24,577 pool rows;
   - the Python port and tests;
   - a shadow schema, `cla704.inplay_start_anchor.v1`, that nests under the CLA-671 v1 row.

   Replay at build time, live-ticket mode, 0.85 floor:

   | Gate result | Rows |
   |---|---|
   | PASS | 15,581 |
   | BELOW_FLOOR (on the mid) | 5,834 |
   | PREGAME_ONLY | 2,551 |
   | START_UNVERIFIED | 611 |

   With a 15-minute submit lag, PREGAME_ONLY grows to 3,024 rows. 760 rows stamped `pregame` were in play by submission.

**No promotion.** The start check is a correctness and safety fix, not an edge claim. It is ready for Blaine's review as proposed change P5. The in-play anchor floor stays shadow-only. Nothing reaches forward t ≥ 3.0.

---

## 1. What pass 2 adds to CLA-671

CLA-671 left these items open:

| CLA-671 item | Pass 2 action |
|---|---|
| Mechanism "selection on a risen ask → leg hits at pregame value" was shown on a pooled cut only | Pass-through slope test, rise buckets, ask buckets (§3) |
| Anchor floor and in-play pricing were fitted on Dec 1–26 with no walk-forward | Expanding-window walk-forward of five probability arms (§2) |
| The "use the anchor" idea was untested pregame (EE² mirror) | Pregame mirror on CLA-641 `pl_join`: `m60`, `mfirst`, `mnow` (§4) |
| P1 assumed `start_utc` is right | Start-time audit across 88 pool builds; as-of gate replay (§5) |
| P4 anchor coverage 38% (tracker only) | Coverage from pool history, by sport, with its selection bias (§5.4) |
| Prototype gate had no start verification and failed closed with no anchor | New gate module, fixtures, port, schema (§6) |

Data, all read-only:

| Source | Use | Rows |
|---|---|---|
| `CLA-671_scripts/panel671.jsonl` → `CLA-704_scripts/u704.jsonl` | Dec 1–26 ticket-legs, non-NCAAB, one row per source and `ticker:side` at earliest placement | 4,564 (180 in play with anchor; reproduces CLA-671 A4 exactly) |
| `CLA-641_scripts/pl_join.jsonl` | Dec 1–25 pregame legs with tracker mid at placement (`mnow`), 60 min earlier (`m60`) and first quote (`mfirst`), all at or before placement | 1,832 unique pregame legs (NBA, NHL) |
| `data/prewarm_pool/pool_2026*.json` (88 builds) → `poolsnap704.jsonl` | Per-build leg rows: phase, `start_utc`, `start_source`, bid, ask. **No outcomes.** | 24,577 rows, 1,641 legs |
| `research/live_snipe/prewarm_pool.py:1133-1166` | Read only: how `start_utc`, `start_source` and `phase` are set | — |

Statistics are game-clustered. Residual = hit − p.

---

## 2. Walk-forward of in-play probability arms

**Design.** For each test day D, fit on days before D only:

- λ in p = ask − λ·max(0, ask − anchor), by least squares;
- h, the trailing mean of (ask − hit) over in-play legs;
- c, the trailing in-play hit rate.

Then score day D. No parameter sees its test day.

### 2.1 Anchored in-play legs (174 forward legs, 19 games, 6 test days)

| Arm | Mean residual (SE) | Brier |
|---|---|---|
| Fill ask | −6.14 pp (2.21), t −2.77 | 0.1368 |
| Pregame anchor mid | −0.96 (2.43) | 0.1369 |
| Fitted chase haircut, λ walk-forward | −1.82 (3.46) | **0.1437** |
| `min(ask, anchor)` (no parameter) | **−0.15 (2.54)** | 0.1374 |

λ by test day: 0.23 (Dec 17), 0.03 (Dec 18), 1.50 (cap; Dec 22), 0.49 (Dec 23), 0.32 (Dec 25), 0.51 (Dec 26). The full-sample λ is 0.46.

Paired Brier differences against the ask:

- fitted haircut: +0.0069 (SE 0.0064);
- `min`: +0.0006 (SE 0.0053).

**Verdict:** reject the fitted haircut. Keep the parameter-free `min(ask, anchor)` as a level and floor correction.

### 2.2 All in-play legs (470 forward legs, 35 games, 8 test days Dec 16–26)

| Arm | Mean residual (SE) | Brier | ΔBrier vs ask (SE) |
|---|---|---|---|
| Fill ask | −3.81 pp (1.92), t −1.98 | 0.1370 | — |
| Flat haircut: ask − h | **−1.90 (2.04)** | 0.1371 | +0.0001 (0.0011) |
| Constant: trailing in-play hit rate c | −1.02 (2.46) | 0.1438 | +0.0068 (0.0039) |
| Blend: (ask + c)/2 | −2.41 (2.02) | 0.1378 | +0.0009 (0.0019) |

Trailing h by test day: −0.032, −0.001, −0.036, −0.002, +0.038, +0.036, +0.040, +0.041. The early negative values come from Dec 8 in-play legs that beat their asks. The Python `trailing_h` clips h to [0, 0.08] and falls back to 0.04 when fewer than 20 legs are available. This jq walk-forward did not clip.

On the 180 anchored legs, the blend scores the best Brier (0.1329 against 0.1366 for the ask). On all 470 legs it is worse, so I do not adopt it.

**Verdict.** No arm improves ranking. The ask is as good a ranking score as anything else tested. For the floor decision:

- use `min(mid, anchor)` where a valid anchor exists;
- otherwise use mid − h, with h = 0.04 by default.

---

## 3. Mechanism test: is the shortfall proportional to the rise?

**Regression.** OLS of (hit − ask) on x = ask − anchor, in-play anchored legs, game-clustered SE.

| Sample | n (games) | mean x | α | β (SE) | t vs β = 0 | t vs β = −1 |
|---|---|---|---|---|---|---|
| Dec 1–26 | 180 (20) | 5.1c | −5.2 pp | **−0.16 (0.35)** | −0.46 | **2.40** |
| Dec 21–26 | 148 (15) | 5.6c | −5.6 pp | +0.12 (0.24) | 0.49 | **4.74** |

**By rise bucket** (hit − ask):

| Rise since anchor | Legs (games) | Ask | Hit | Hit − ask (SE) |
|---|---|---|---|---|
| Fell 3c+ | 18 (10) | 0.845 | 0.889 | +4.4 (6.1) |
| Within ±3c | 57 (14) | 0.899 | 0.842 | **−5.7 (3.3)** |
| +3 to +8c | 58 (17) | 0.919 | 0.828 | −9.2 (4.5) |
| +8 to +15c | 26 (13) | 0.921 | 0.846 | −7.5 (5.3) |
| +15c and up | 21 (10) | 0.908 | 0.857 | −5.0 (8.5) |

**By ask bucket**:

| Ask | Legs | Hit | Hit − ask | Hit − anchor |
|---|---|---|---|---|
| < 0.85 | 22 | 0.909 | +9.6 | +8.5 |
| 0.85–0.90 | 45 | 0.822 | −5.1 | −0.3 |
| **0.90–0.95** | 83 | 0.807 | **−11.5 (SE 3.1)** | −5.8 (3.4) |
| ≥ 0.95 | 30 | 0.933 | −3.4 | +5.1 |

**Reading.**

- In-play legs bought by the live waves hit about 81–86% across the 0.85–0.95 ask range. The shortfall concentrates in that range and shows up whenever the ask did not fall.
- That fits a sibling finding ("live legs ~85% whatever the ask") better than CLA-671's proportional story.
- Practical consequence: **an anchor alone under-corrects flat legs.** Of the in-play legs, 57 of 180 were flat and ran −5.7 pp against the ask and −4.6 pp against the anchor.
- PREGAME_ONLY remains the right live rule. In shadow, the anchor floor is a level fix, not a selector.
- **Book width.** CLA-700 traced most of the in-game shortfall to non-tight in-game books (−8.8 pp vs ask), with tight in-game mids calibrated. I could not test that here. In CLA-641 `pl_join`, the tracker "mid at placement" for all 143 in-play legs is the last pre-tip quote: its age exceeds the minutes in play on 143 of 143, and `mnow == mlast` on all of them. So that panel's width is the pregame width. Legs with a tight pregame book (≤ 4c, n 129, 17 games) ran −6.9 pp against the ask and −1.2 pp against that anchor; the wide subset has only 14 legs. The prototype therefore keeps CLA-671's book check, and CLA-702's width veto runs upstream of this module.

**Floor-cross rule split in time.** The rule is ask ≥ 0.90 with anchor < 0.90; CLA-671 measured it pooled at −13.2 pp.

| Window | Legs (games) | Hit − ask (SE) | Hit − anchor |
|---|---|---|---|
| Dec 1–19 | 10 (5) | −23.0 (12.2) | −15.3 |
| Dec 21–26 | 59 (15) | **−11.6 (4.6), t −2.53** | −2.1 (5.7) |

Dec 21–26 is not unseen: CLA-671 defined the rule on Dec 1–26. No day after Dec 26 can be scored without opening the sealed holdout.

**Splits** (hit − ask / hit − anchor):

| Split | Legs | Hit − ask | Hit − anchor |
|---|---|---|---|
| Anchor age ≤ 60 min | 142 | −6.4 | −2.2 |
| Anchor age > 60 min | 38 | −4.6 | **+4.1 (t 1.5)** |
| YES | 99 | −5.2 | −1.4 |
| NO | 81 | −7.0 | −0.3 |
| `*PROT` YES | 60 | −2.2 | +1.2 |
| Standard series | 120 | **−7.9 (t −2.8)** | −1.9 |

The `*PROT` in-play legs are the least affected, and an old anchor (> 60 min) understates the leg. This argues for keeping the 240-minute validity window but always taking the **latest** pre-start read.

---

## 4. Mirror test: pregame risers (EE² axis 3)

The sample is CLA-641 `pl_join` pregame legs (NBA 1,401 and NHL 315; Dec 1–25). One row per `ticker:side` at earliest placement. Every reference quote is at or before placement: `nq ≥ 1` guarantees that `mfirst` and `m60` precede the fill.

| Cell | Legs (games) | Hit | Hit − ask | Hit − mid now | Hit − earlier quote |
|---|---|---|---|---|---|
| All with `m60` | 1,716 (113) | 0.878 | +0.5 (0.9) | +1.3 | +1.4 (vs m60) |
| Ask rose 3c+ vs m60 | 71 (33) | 0.859 | −2.2 (4.1) | **+0.3** | +2.1 |
| **Ask ≥ 0.90, m60 < 0.90** | 190 (66) | 0.889 | −1.5 (2.2) | **−0.3** | 0.0 |
| Ask ≥ 0.85, m60 < 0.85 | 136 (72) | 0.875 | +2.0 | — | +3.6 |
| Ask ≥ 0.90, first quote < 0.90 | 236 (72) | 0.898 | −1.1 (1.9) | 0.0 | +3.6 |
| Ask rose 5c+ vs first quote | 94 (29) | 0.862 | −1.3 (3.2) | — | **+12.4 (3.6), t 3.42** |

**Pass-through slope, pregame.** Regressing (hit − ask) on (ask − m60) gives β **+1.34 (SE 0.67)** on n 1,745 and 114 games. β = −1 is rejected at t 3.5. On movers only (|x| ≥ 2c, n 196), β is +0.68 (SE 1.22).

**Verdict.** Before the start, Kalshi moves carry information and the current mid is calibrated. This agrees with CLA-645 and CLA-647. Applying the anchor floor pregame would have blocked the 236 legs that crossed 0.90 from their first quote; they hit 89.8%, at −1.1 pp against the ask. The prototype therefore:

- uses the current mid for every pregame leg;
- emits `pregame_riser_info_only` as a tag that has no effect on the decision.

---

## 5. Start-time audit on 88 pool builds (no outcomes)

### 5.1 Inventory

| Item | Count |
|---|---|
| Builds | 88 (Dec 26 19:19 → Dec 28 04:31 PT; offset −08:00 on all) |
| Leg rows / unique legs | 24,577 / 1,641 |
| Rows by sport | NBA 15,776, NFL 5,689, NHL 2,717, NCAAF 395 |
| Phase | pregame 22,113, live 2,464 |
| `start_source` | `odds_api_commence` 23,903; `kalshi_occurrence_datetime(unreliable)` 169; null (older builds) 505 |

### 5.2 The fallback start is about 3 hours late

On all 674 rows whose start did not come from the Odds API, the stamped start minus the Odds API commence for the same `game_key` was:

| Offset | Rows |
|---|---|
| +2.78 h | 10 |
| +2.83 h | 472 |
| +2.85 to +2.88 h | 95 |
| +3.00 h | 97 |

Across builds, 186 legs had their `start_utc` change by more than 2 h. In 180 of them, the late value came first and was corrected in a later build.

Example: `KXNBA3PTPROT-26DEC26MEMLAC-MEMCSPENCER24-1`.

| Build (PT) | Stamped start (UTC) | Phase |
|---|---|---|
| 19:19 | 06:30 | pregame |
| 19:28 | 03:40 | pregame |
| 19:45 | 03:40 | live |

This is the CLA-649 "3 h late" trap.

**Prior art.** CLA-700 had already shown this on the 22 Dec 26 pools:

- Kalshi occurrence time = Odds API commence + 3 h on 3,462 matched legs;
- DET@CHI and PHX@DAL were labelled pregame 2 h+ after tip;
- 14 Dec 26 tickets carried in-game legs;
- the Odds API commence itself runs about 10 min after the ESPN scheduled NBA tip, so the trusted clock is min(ESPN, Odds API).

This pass adds four things:

- it extends the audit to all 88 builds through Dec 28 04:31;
- it shows that the mislabelling recurs after Dec 26. Of the 122 rows, 104 come from Dec 26 19:xx PT builds (8 Dec 26 games). The other **18 come from Dec 27 builds between about 3 and 9 PM PT (7 Dec 27 games: OKC@HOU, BKN@NYK, MIL@ORL, UTA@SAC, WAS@CLE, MEM@LAL, PHI@LAC)**. In all, 611 unverified-start rows span 45 games;
- it shows that CLA-671's P1 recompute misses it;
- it supplies an as-of, cross-build fix.

The gate takes an optional `espn_start` into the min() so the 10-minute Odds API lag is covered when an ESPN schedule is available. No fixture and no replay row carries it, so the outputs above do not depend on it.

### 5.3 Legs stamped pregame while in play

`prewarm_pool.py:1143-1166` sets `start_utc` and `phase` from the Odds API commence only when some leg of the same game in the **current build** has one. Otherwise it keeps the Kalshi occurrence time and labels it unreliable. The resulting phase is used as-is downstream.

| Cell | Rows | Legs | Games | Minutes in play |
|---|---|---|---|---|
| Stamped pregame, start source fallback or null, in play by the earliest Odds API commence known **at that build** | **122** | **70** | **15** | 19–172 (median 140) |
| Stamped pregame at the start minute (`odds_api_commence`, built within the start minute) | 58 | 58 | 2 | 0 |

By kind, the 122 rows were:

- `*PROT` props: 46;
- spreads: 39;
- team totals: 24;
- game totals: 8;
- moneylines: 5.

120 of the 122 had an ask ≥ 0.85.

**Placed overlap (Dec 26 results allowed).** 6 of the 70 legs appear on Dec 26 tickets. At their earliest placement, 5 were pregame by tracker tips. One, an NHL spread NO (`KXNHLSPREAD-26DEC26UTALA-LA3`, 76c ask), was placed 69 min in play and missed. From the repo I cannot tell whether a stale pool phase let it through, so I count it as unattributed.

**Submit-lag staleness.**

- 512 pregame rows (2.3%) were within 15 min of their start at build time; 1,090 were within 30 min.
- With a 15-minute lag between build and submit, 760 rows (480 legs) stamped pregame are in play by submit.
- CLA-671's P1 recompute catches the lag cases. It does not catch the 122 rows with a wrong start.

### 5.4 Anchor coverage available from pool history (as-of, shadow mode, +15 min)

The anchor is the leg's mid in the latest earlier build taken before the earliest known Odds API commence, valid for 240 min.

| Sport | In-play rows | With anchor | Share |
|---|---|---|---|
| NBA | 1,696 | 1,060 | 62% |
| NFL | 1,139 | 723 | 63% |
| NHL | 377 | 74 | **20%** |
| NCAAF | 12 | 0 | 0% |
| All | 3,224 rows / 1,235 legs | 1,857 rows / 610 legs | 58% rows / 49% legs |

Among anchored in-play rows, 898 (48%) had ask − anchor ≥ 3c. 299 anchored rows with ask ≥ 0.85 would be blocked by the anchor floor.

**Bias.** The pool keeps only in-band legs (`--min-price`). A leg that rose into the band during play has no pregame pool row, so the missing anchors are disproportionately the cushion-chased legs. Pool history alone cannot satisfy CLA-671 promotion criterion 2 (≥ 80% coverage). P4 must snapshot every scanned market with its bid and ask at T−1 min.

---

## 6. Prototype

### 6.1 Feature definitions (all as-of the decision time `now`)

| Feature | Definition | Threshold / constant |
|---|---|---|
| `start_verified` | True if `start_source == "odds_api_commence"` **or** any Odds API commence is known for the same `game_key` in this or an earlier build (`game_oc`), **or** a verified historical start exists for the leg (`hist_min_start`) | — |
| `start_eff_utc` | min(verified own start, `game_oc`, `hist_min_start`); if unverified, `start_utc − 10800` (the fallback is 2.78–3.00 h late) | `FALLBACK_SHIFT_S = 10800` |
| `start_shift_h` | (`start_utc` − `start_eff_utc`)/3600 | Audit field |
| `in_play`, `min_in` | `now ≥ start_eff_utc`; minutes since | Recomputed at submit |
| `k_mid` | (bid + ask)/2 when bid > 0, else ask, with flag `ONE_SIDED_BOOK_ASK_USED` | — |
| `anchor_valid` | Anchor quoted before `start_eff_utc` and no more than 240 min before it | `ANCHOR_MAX_AGE_S = 14400` |
| `chase_c` | round((ask − anchor) × 100), in play with a valid anchor | Tag at ≥ 3c |
| `p_floor` | Pregame: `k_mid`. In play: min(`k_mid`, anchor) if the anchor is valid, else `k_mid − h` | `h = 0.04` (trailing, clipped [0, 0.08]) |
| `p_rank` | Always `k_mid`; the anchor and haircut never re-rank | — |

### 6.2 Gate order (the `gate704` def in `gate704.jq`; mirrored by `cla704_inplay_start_anchor.gate704`)

| # | Condition | Action / reason |
|---|---|---|
| 0 | Sport not in the core 6 | BLOCK `SCOPE_SPORT` |
| 0 | NCAAB on a live ticket or Dabble | BLOCK `SCOPE_NCAAB_LIVE` |
| 0 | YES player prop without `*PROT` | BLOCK `YES_PROP_NOT_PROT` |
| 1 | No start at all | BLOCK `START_UNKNOWN` |
| 1 | Live ticket or Dabble with an unverified start | **BLOCK `START_UNVERIFIED`** (new; fail closed) |
| 2 | Live ticket or Dabble, in play by `start_eff_utc` | BLOCK `PREGAME_ONLY` |
| 3 | Shadow in-play, posted ≥ 25x or a same-game leg | BLOCK `INPLAY_TICKET_SHAPE` |
| 4 | `floor > p_floor` | BLOCK `BELOW_FLOOR` |
| — | Otherwise | PASS |

Integration: run CLA-671's news, book and steam checks (steps 2–5 of its gate), then this module, and keep the stricter action (`to_shadow_row`). If a blocked leg's safer ceiling rung is at its exposure cap, **switch players, never drop to a tighter rung**. Protected Picks stays on for every Kalshi parlay.

An option for Blaine: `START_UNVERIFIED` could use the 3 h shift in live mode instead of blocking. In the replay, blocking costs 518 rows (159 legs) that were pregame even after the shift, which is 2.1% of rows. The shift would still have caught all 93 unverified in-play rows, because the measured lateness never exceeded 3.00 h. I recommend blocking: it fails closed if Kalshi's fallback offset ever changes.

### 6.3 Fixtures (executed in jq, `fixtures704_expected.jsonl`)

| Case | Result |
|---|---|
| T01 pregame verified | PASS, p 0.965 |
| T02 YES prop not `*PROT` | BLOCK YES_PROP_NOT_PROT |
| T03 NCAAB live | BLOCK SCOPE_NCAAB_LIVE |
| T04 soccer | BLOCK SCOPE_SPORT |
| T05 fallback start, live ticket | **BLOCK START_UNVERIFIED** |
| T06 fallback start, game commence known, in play | **BLOCK PREGAME_ONLY** (CLA-671 rule would PASS) |
| T07 fallback, game commence known, pregame | PASS |
| T08 Dabble, earlier verified start | BLOCK PREGAME_ONLY |
| T09 start unknown | BLOCK START_UNKNOWN |
| T10 shadow in play, ask 93c, anchor 84c | BLOCK BELOW_FLOOR, p 0.84, chase 9, tag `in_play_ask_rose` |
| T11 shadow in play, anchor 91c | PASS, p 0.91 |
| T12 shadow in play, no anchor, mid 0.885 | BLOCK BELOW_FLOOR (0.845) |
| T13 stale anchor (5.6 h) | PASS on flat haircut 0.905 |
| T14 shadow in play at 30x | BLOCK INPLAY_TICKET_SHAPE |
| T15 pregame riser, earlier quote 84c | PASS at current mid 0.915 (no anchor used) |
| T16 pregame mid 0.89 vs floor 0.90 | BLOCK BELOW_FLOOR |
| T17 one-sided book | PASS on ask, flag ONE_SIDED_BOOK_ASK_USED |
| T18 shadow fallback | in play via −3 h shift, PASS |

### 6.4 Pool replay (`poolgate704.jsonl`, live-ticket mode, 0.85 floor)

| Reason | At build | At build + 15 min |
|---|---|---|
| PASS | 15,581 | 15,264 |
| BELOW_FLOOR (mid) | 5,834 | 5,678 |
| PREGAME_ONLY | 2,551 | 3,024 |
| START_UNVERIFIED | 611 (205 legs, 45 games) | 611 |

Compared with a CLA-671-style rule (in play when `now ≥` stamped `start_utc`), the replay newly blocks 180 rows at build time and 248 rows (98 legs) at +15 min, as in play. These are the false-pregame legs of §5.3.

### 6.5 Shadow schema `cla704.inplay_start_anchor.v1`

The fields nest under key `cla704` inside each CLA-671 `cla671.live_sharp_gate.v1` row, and `action_combined` keeps the stricter of the two actions. Proposed path: `research/live_sharp_gate/shadow/<slate>.jsonl`, the same as CLA-671.

| Field | Type | Meaning |
|---|---|---|
| `action`, `reason` | str | PASS / BLOCK and the reason code from §6.2 |
| `start_source`, `start_verified`, `start_eff_utc`, `start_shift_h` | str, bool, epoch, float | Start provenance |
| `in_play`, `min_in` | bool, float | Recomputed at decision time from `start_eff_utc` |
| `k_mid`, `p_floor`, `p_rank` | float | Probability used for the floor; probability used to rank (always the mid) |
| `anchor_used`, `chase_c` | bool, int | Anchor validity; ask − anchor in cents |
| `flags` | list | `START_FALLBACK_MINUS_3H`, `NO_ANCHOR_FLAT_HAIRCUT`, `PREGAME_CURRENT_MID`, `ONE_SIDED_BOOK_ASK_USED` |
| `tags` | list | Post-mortem tags: `in_play_ask_rose`, `in_play_flat_or_fell`, `in_play_no_anchor`, `pregame_riser_info_only`, `start_unverified` |
| `action_combined` (top level) | str | Stricter of the CLA-671 and CLA-704 actions |
| `result` (top level) | hit / miss / void / null | Filled by the grader |

Readers:

- **Parlay builder:** drop any leg whose `action_combined` is BLOCK, and rank by `p_rank`.
- **Dabble 16 builder:** the same, and refill to exactly 16 legs from verified-start pregame legs only.
- **Pre-bet audit:** store the `cla704` block in the immutable snapshot, and refuse the ticket if any leg has `start_verified == false` or `in_play == true`.
- **Post-mortem:** group misses by `tags`.

---

## 7. Effect on each lane

- **Protected star floors (`*PROT` YES).** 46 of the 122 false-pregame rows were `*PROT` props, so star floors are the lane most exposed to the start bug. In play, `*PROT` legs showed the smallest shortfall (−2.2 pp against the ask, n 60). That does not argue for allowing them: the payout markup (CLA-671: +0.73 log per unit of in-play share) still applies. Pregame, the 96c+ evidence from earlier briefs stands, and nothing here changes it.
- **Right-tail breakouts.** These YES legs at 30–70c are outside this panel. The start check applies unchanged, and no anchor logic is used pregame.
- **Independent tail-total and spread boosters.**
  - 71 of the 122 false-pregame rows were spreads, team totals or game totals.
  - NHL anchor coverage is only 20%, so any NHL in-play booster in shadow mostly gets the flat haircut.
  - Live boosters stay pregame-only and verified-start-only. Re-read the book at the 2:30 PM PT goalie window.
- **Dabble 16-leg accuracy.** The Dabble builder must use the same `START_VERIFIED` test, because a late fallback start would let a leg already in play onto a 16-leg slip. Refilling to exactly 16 from verified pregame legs costs about 2% of the candidate pool (§6.2).
- **Combo multiplier efficiency.** Every false-pregame leg that reaches a ticket carries the in-play markup with no compensating edge. Blocking it protects payout, at a volume cost of about 2.5% of pool rows (611 of 24,577).
- **Pre-bet and post-mortem auditing.**
  - Add `start_source` and `start_eff_utc` to the immutable pre-bet snapshot.
  - Post-mortems should report misses by tag, and per slate the count of legs with `start_verified == false`, so that a blind start check is never read as a pass.

---

## 8. Proposed production changes (for Blaine's review; none made)

- **P5 (new).** In `prewarm_pool.py:1143-1166`, keep a per-`game_key` Odds API commence cache **across builds**. The current code only looks within the current build.
  - When a leg's start source is not the Odds API, use the cached commence.
  - If none exists, write `start_verified: false`.
  - `fast_parlay_placer.py` and `preplacement_gate.py` should block `start_verified == false` legs on live tickets, and the Dabble builder should exclude them.
- **P1 (amended).** Recompute in-play at submit from `start_eff_utc`, not from `start_utc` or `phase`.
- **P4 (amended).** Snapshot the T−1 min bid and ask of **every scanned market**, including out-of-band legs and the `*PROT` twin. The pool alone gives 49% coverage, biased against risers.
- **P2 (unchanged from CLA-671).** Stop ranking `phase == "live"` legs by `side_ask`. §2 shows that no in-play price ranks better than the ask; the issue is the level, so live legs should be excluded.

---

## 9. Promotion criteria

1. **`START_VERIFIED` and P5.** This is a correctness fix with no edge claim. Promote once all three hold:
   - a 7-slate shadow audit shows zero legs reaching a live ticket or Dabble slip with `in_play == true` by the Odds API commence;
   - the block rate of `START_UNVERIFIED` legs is ≤ 3% of eligible legs;
   - Blaine approves.
2. **In-play anchor floor (shadow path).** CLA-671 §7.2 still applies: ask-pass/anchor-fail legs ≤ −5 pp with forward t ≤ −3.0, on ≥ 150 legs and 10 slates. In addition:
   - anchor coverage must be ≥ 80% by sport, after P4;
   - the forward pass-through slope must be reported. A slope near 0 confirms the level-shift reading of §3, and then the flat haircut must be scored alongside the anchor floor.
3. **Pregame current-mid rule (no anchor).** Keep it as the default. Re-test on unsealed slates: risers must stay within ±2 pp of the current mid.
4. **Multiple testing.** Add this brief's 11 inferential looks (`multiple_testing_ledger.jsonl`) to the CLA-641/671 family, about 90 looks in all. Holm needs |t| ≈ 3.5. The largest new |t| here is 3.42, for the pregame first-quote cell, and that cell argues *against* adding a rule.
5. **Paper first.** Score on single contracts before any multi-leg use. Nothing goes into live code without Blaine's yes.

---

## 10. Limitations

- **No unseen outcomes.** The Dec 27+ holdout is sealed, so the walk-forward covers only Dec 16–26, with 6 to 8 test days and 19 to 35 games. The Dec 21–26 floor-cross cell was already part of CLA-671's sample.
- **The pregame mirror uses tracker-quoted NBA and NHL legs only** (CLA-641 `pl_join`). NFL, NCAAF and MLB pregame risers are untested.
- **The pool audit has no outcomes**, so it measures exposure, not loss. The 122 false-pregame rows are rows that *could* have been ticketed; only one in-play placement on those legs is visible, and it is unattributed.
- **Start truth.** I took the earliest Odds API commence as the true start. No independent tip-off feed was cross-checked here.
- **The Python port was not run.** Parity rests on desk-checking `jround` (half away from zero, as in jq), the null handling and the order of checks. Run the test command in `CLA-704_scripts/README.md` before any use.
- **Carried audit item.** CLA-671 §8 flagged live tickets placed after the Dec 27 12:36 PM PT research-only override. I did not re-examine it, and it still needs Blaine's confirmation.

## 11. Reproduction

All the commands are in `CLA-704_scripts/README.md`: the u704 build, the poolsnap704 build, the gate body, and the as-of pool reduce. The analysis cells in §2–§5 are single inline `jq -s` programs over `u704.jsonl`, `CLA-641_scripts/pl_join.jsonl`, `poolsnap704.jsonl` and `poolgate704.jsonl`. The check values are in the README.

Related briefs:

- CLA-641 and CLA-671 (parents);
- CLA-649 (3 h late fallback; pool clock);
- CLA-700 (Dec 26 pool clock leak; in-game shortfall by book shape; trusted clock min(ESPN, Odds API));
- CLA-702 (gate v3 width veto);
- CLA-645 and CLA-647 (pregame steam calibrated to the current mid);
- CLA-652 (floor on the mid);
- CLA-303 (`*PROT` twin);
- CLA-651 (in-game mid calibrated in general).
