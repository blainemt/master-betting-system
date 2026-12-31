# CLA-875 — Live and sharp-market integration: follow-through on CLA-811 (leg-selection rules, CLA-784 / CLA-757 / CLA-716), pass 3

**Run:** Claude Architect, Worker 5, 2026-12-30, from 1:20 AM PT. **Type:** research, spec and prototype only.

**What I did not do:** place a bet, send or accept an RFQ, open any SQLite database or `-wal`/`-shm` file, edit production code, touch a daemon, commit or push. The Dec 27 research-only hold applies.

**Holdout:** every graded row is a game on Dec 21–26, 2026. No result for a game on or after Dec 27 was read. The NBA scoreboard files I read (Dec 21, 22, 23, 25, 26) are pre-game snapshots with every event still `STATUS_SCHEDULED`, so they hold lines and no scores.

**Tooling:** `python3` needs approval in this runner, so every number comes from inline `jq`. Programs, extracts and outputs are in `CLA-875_scripts/` (see its `README.md`). The Python in §8 is a specification and **was not executed**. Everything ran in seconds locally, so nothing was sent to Runpod.

**Evidence tags:** [M] measured here · [R] taken from a named earlier report · [P] proposed, not tested.

**Personas:** Devon builds (§2–§8), Maya red-teams (§9), Sora explores (§10).

---

## 0. Summary

CLA-811 explained the 96¢ rule: a `*PROT` YES ask at 85–96¢ carries a premium of about 2.5¢ over the standard-series mid and buys no hit rate. It left a residual of about −1.9 pp against the standard mid, and it never looked at **when** a leg was placed, **what the sharp book had done** to that team's line, or **whether injury news was in flight**. Its panel had no placement clock.

This pass adds the clock. I joined CLA-811's 544-leg standard-mid panel to CLA-765's placed-leg table (placement epoch, lead to tip, teammate-news flags) and to pre-game DraftKings open and current lines for all five slates. That gives 751 unique NBA `*PROT` YES legs and 925 other NBA player legs for Dec 21–26, each with a placement phase and a team spread move.

| # | Question | Result |
|---|---|---|
| T1 | Is the `*PROT`<96 shortfall an in-play artefact? | **No.** Pre-game placements run −4.6 pp against the ask (403 legs), almost the same as the whole class (−4.84 pp, 451 legs, 36 games, z −2.82). In-play placements are worse (−7.0 pp, 48 legs, 6 games) but are only 11% of the class. Lead time before tip does not sort the pre-game legs. |
| T1b | Where is the pre-game loss? | In the **93–96¢ band: 84.7% against a 0.939 ask (−9.2 pp, 111 legs, 29 games, z −2.48)**. The 85–90¢ and 90–93¢ bands run −2.8 and −2.9 pp. Anchors at 96¢+ went **81 of 81**, none placed in play. |
| T2 | Does a sharp-book spread move against the player's team mark the misses? | **In direction, yes.** Pre-game YES player legs whose team's DraftKings spread had moved **1+ point against the team** hit **74.3% against a 0.880 ask (−13.7 pp, 167 legs, 17 team-games, z −2.91)**. Legs on the team the line moved **toward** hit 94.9% against 0.883 (+6.6 pp, 157 legs). Flat lines: −3.1 pp (313 legs). |
| T3 | Does it hold by date and within a game? | The against-minus-toward gap is −21, −18 and −19 pp on Dec 21, 23 and 25. Within a game, the against team's legs did worse than the toward team's in **14 of 16 games** (sign test p = 0.004). Dec 23 is a slate CLA-869 never saw. **For the `*PROT` class alone, Dec 23 does not replicate** (15 of 16 hit on against teams). |
| T3b | Was the move visible when the leg was placed? | Only **349 of 637** legs were placed after their slate's snapshot. On those the against side is **−14.2 pp (62 legs, 11 games, z −1.97)**, flat +0.1 pp (242), toward +5.8 pp (45). The size holds; the evidence is thinner, and the within-game count falls to 6 of 9. |
| T2b | Does the standard-mid residual survive once state is known? | **No.** `*PROT` 85–96¢ against the standard mid: in play −3.3 pp, pre-game with a 2+ point move against −14.5 pp, **pre-game clean −0.9 pp (307 legs, z −0.49)**. CLA-811's leftover gap sits in the two bad states. |
| T2c | Injury news in flight | Teammate Out news that was public but not yet in our snapshot: **76.3% against 0.906 (−14.2 pp, 38 legs, 8 games, z −1.65)**. News already in the snapshot: −3.3 pp (76 legs), the same as no news (−3.7 pp, 289 legs). |
| T2d | Mirror: NO ceilings | Null. Against +0.1 pp (135 legs), toward +1.7 pp (156), flat +1.8 pp (256). A bad line move hurts YES floors and does not help NO ceilings, as CLA-869 found. |
| T4 | Should the band prior (R811-2) depend on phase? | **No.** Walk-forward on 275 test legs: ask 0.1269, pooled band prior 0.1247, phase-conditional prior 0.1254. The pooled prior beats the ask on 4 of 4 dates; the phase split is worse than the pooled prior (t +2.1). |
| T5 | Walk-forward state offset on the placer mid | Brier on 383 test legs (Dec 23, 25, 26): ask 0.1111, mid 0.1088, **mid with state offset 0.1058** (game-clustered z −1.45, 26 games). On the 122 moved-line legs: 0.1403 → 0.1311 (z −1.70). Calibration on the test legs: against 73.1% hit, mid 0.853, adjusted 0.776; toward 92.7%, mid 0.859, adjusted 0.925. |
| T7 | Dabble 16: NBA legs by spread move | "Less" legs in games whose line moved 2+ points either way hit **50% against a 0.609 no-vig p (−10.9 pp, 70 legs, z −1.67)**. Smaller moves: 68.5% against 0.633 (73 legs). |
| T8 | Ticket replay, Dec 21–26 | 112 fully priced tickets. With any in-play leg: 27 tickets, 0 wins. With any YES leg on a 2+ against team: 54 tickets, 0 wins (0.48 expected). Neither flag: 51 tickets, 1 win (2.64 expected). Of 7 one-miss tickets, the lone miss was a `*PROT`<96 leg in 5 and an against-team leg in 2. |
| T9 | Tail-total boosters against total steam | No penalty. NBA NO Over tails after the total had already steamed up 2+ points: 16 of 17. All 43 NO Over tails: 93.0% against 0.853. |

**Verdict: 0 promotions.** This pass makes about 299 looks; the pass bar is |z| ≈ 3.76 and the family bar (CLA-757 + 784 + 811 + 875, about 830 looks) is about 4.0. The best statistic is z −2.91 (T2), which falls to z −1.97 on legs placed after the line snapshot (T3b). The within-game sign test is p = 0.004 on all legs and 6 of 9 on those. The one unseen date agrees in sign for all YES legs but not for `*PROT` legs, and not for legs placed after the snapshot. Two cells print |z| above 5 (toward-team legs); those are near-ceiling cells whose sandwich variance collapses, and their binomial z is 2.6–2.8 (§9).

**What changes in the shadow spec** (nothing goes live without Blaine's yes):

1. **R875-1 (state on every player leg).** Stamp each leg with `book_state` ∈ {AGAINST2, AGAINST1, FLAT, TOWARD, NOT_EVALUATED}, `news_state` ∈ {NONE, IN_SNAPSHOT, IN_FLIGHT} and `phase` ∈ {PRE, LIVE}, each with the age of its input. A stale input gives NOT_EVALUATED, never FLAT.
2. **R875-2 (anchors hold, they do not drop).** A 96¢+ `*PROT` anchor in AGAINST or IN_FLIGHT state is **held for an injury refresh and a re-quote**. It is admitted if it still asks 96¢+ afterwards. Anchors in those states went 9 of 9, so a block is not warranted.
3. **R875-3 (post-mortem reference).** Score `*PROT`<96 legs at `p̂ = min(ask·r_band, std_mid) − offset(state)`, with a one-sided walk-forward offset for AGAINST only. No upward adjustment for TOWARD.
4. **R875-4 (no phase split in the prior).** Keep CLA-811's pooled band prior. In-play is handled by the proposed block (CLA-763 G-LIVE-ALL), not by a price.
5. **R875-5 (Dabble tag).** `DAB_NEWS_GAME` on "less" legs in a game with a 2+ point line move. Tie-break and post-mortem only; slips stay exactly 16 legs.

The live standing rules for Kalshi 100x–1000x tickets and Dabble 16-leg slips are **unchanged**.

---

## 1. What this pass adds

| Open item | State before | CLA-875 (here) |
|---|---|---|
| CLA-811: residual −1.9 pp against the standard mid | Unexplained, z −0.97 | Decomposed by state: clean pre-game −0.9 pp; the rest is in-play and against-move legs (T2b) |
| CLA-811: no placement clock on the `*PROT` panel | Not measured | Lead to tip for 747 of 751 legs; phase split (T1) |
| CLA-811 X3: band prior, pooled | t −2.51 on 6 dates | Re-measured on first-placement asks (4 of 4 dates) and tested against a phase-conditional variant (T4) |
| CLA-869 S869-1: spread move 2+ against, close line, Dec 3–25 | −12.1 pp, z −1.73, 17 games; 1–2 points null | **Pre-game snapshot** lines, a new slate (Dec 23), the toward side, a within-game paired test, and a walk-forward offset (T2, T3, T5) |
| CLA-868: in-play loss is early-game; pre-game timing is free | Pooled classes | Confirmed for `*PROT`<96 specifically: no lead-time gradient pre-game (T1) |
| CLA-765: news in flight | Placement-level flags | Unique-leg `*PROT`<96 split with the standard-mid reference (T2c) |
| Dabble and sharp steam | Not joined | NBA slip legs joined to DraftKings open and close (T7) |

---

## 2. Data

| Extract (read-only) | Rows used | Notes |
|---|---:|---|
| `CLA-765_scripts/l765.jsonl` | 5,890 placements on 136 tickets (Dec 21–26); NBA player legs reduce to 1,676 unique legs | First placement per ticker and side. Gives placer ask `a`, bid `b`, lead to tip, teammate-news count `tmN` and knowability `tmK` |
| `CLA-811_scripts/p811.jsonl` | 544 NBA `*PROT` legs with a standard-series mid | The mid is the tracker's last quote at or before tip − 30 min (CLA-781 [R]), so it is later than most placements |
| `CLA-641_scripts/tips.jsonl` | Tip times | Used to compute Dec 26 leads from the placement epoch |
| `data/raw/nba_v2/scoreboard/2026-12-{21,22,23,25,26}.json` → `g875_asof.jsonl` | 41 games | DraftKings open and current spread and total. All events scheduled. One game (Dec 26 DET–CHI) has no line |
| `CLA-869_scripts/g869.jsonl` + `CLA-055_scripts/legs_graded.jsonl` | 180 of 198 delivered NBA Dabble legs | DraftKings open and close by ESPN event id, Oct 21–Dec 11 |

**Panel `j875g.jsonl`:** 751 `*PROT` YES, 218 unprotected YES and 707 NO-ceiling legs. In-play first placements: 57 `*PROT` (Dec 22 and 23 only).

**Snapshot timing [M].** The line snapshots were fetched at Dec 21 2:45 PM, Dec 22 2:45 PM, Dec 23 6:34 AM, Dec 24 3:00 AM (for the Dec 25 slate) and Dec 25 7:33 PM (for the Dec 26 slate). Two consequences:
- **Dec 26 is not evaluated.** Every Dec 26 line equals its open because the snapshot was taken the evening before. Those 151 YES legs are labelled FLAT in the tables, but the honest label is NOT_EVALUATED.
- **Every snapshot is pre-game, but not every one is pre-placement.** Of the 637 pre-game YES legs with a line, 349 were placed after their slate's snapshot: Dec 21, 27 of 254; Dec 23, 98 of 159; Dec 25, 73 of 73; Dec 26, 151 of 151 (no moves). The other 288 were placed earlier in the day, so for them the move is a pre-tip fact that the placer could not have seen. §3.3 reports both.

---

## 3. Measurements

Residuals are hit rate minus the reference, in pp. z is game-clustered unless stated. "PROT mid" is the placer's own (bid + ask)/2 on the protected market; "std mid" is the standard-series tracker mid.

### 3.1 T1: `*PROT` YES by placement phase (unique legs, ask 85–96¢)

| Phase at first placement | Legs | Games | Hit | Ask | Hit − ask (z) | Hit − PROT mid (z) | Hit − std mid (z) |
|---|---:|---:|---:|---:|---|---|---|
| Pre-game, 180+ min | 304 | 24 | 0.855 | 0.901 | **−4.58 (−2.31)** | −2.63 (−1.25) | −2.17 (−1.02) |
| Pre-game, 60–180 min | 50 | 18 | 0.840 | 0.902 | −6.22 (−1.23) | −4.73 (−0.93) | −4.87 (−0.85) |
| Pre-game, 0–60 min | 49 | 9 | 0.878 | 0.906 | −2.86 (−0.37) | −0.85 (−0.11) | +0.48 (0.06) |
| In play | 48 | 6 | 0.833 | 0.904 | **−7.02 (−2.21)** | −4.84 (−1.55) | −3.26 (−0.76) |
| **All** | **451** | **36** | **0.854** | **0.902** | **−4.84 (−2.82)** | **−2.91 (−1.64)** | **−2.24 (−1.22)** |

By ask band and phase:

| Band | Phase | Legs | Games | Hit | Ask | Hit − ask (z) | Hit − std mid (z) |
|---|---|---:|---:|---:|---:|---|---|
| 80–85 | pre | 110 | 26 | 0.773 | 0.824 | −5.14 (−1.17) | −1.57 (−0.34) |
| 85–90 | pre | 165 | 32 | 0.842 | 0.870 | −2.78 (−1.21) | +0.04 (0.01) |
| 90–93 | pre | 127 | 29 | 0.882 | 0.911 | −2.87 (−1.20) | −0.64 (−0.24) |
| **93–96** | **pre** | **111** | **29** | **0.847** | **0.939** | **−9.19 (−2.48)** | **−6.77 (−1.57)** |
| 85–90 | live | 17 | 6 | 0.882 | 0.871 | +1.12 | +2.69 |
| 90–93 | live | 19 | 5 | 0.789 | 0.911 | −12.16 (−1.08) | −11.17 (−0.89) |
| 93–96 | live | 12 | 5 | 0.833 | 0.937 | −10.42 (−1.17) | +1.45 |
| 96+ | pre (80) + lead unknown (1) | 81 | 28 | 1.000 | 0.976 | +2.4 | +6.1 |

Pre-game by date: Dec 21 −4.76 (176 legs), Dec 23 −3.59 (82), Dec 25 −5.41 (39), Dec 26 −4.74 (106, z −2.72). The sign is the same on 4 of 4 dates. In play: Dec 22 −1.8 (9 legs, 1 game), Dec 23 −8.2 (39 legs, 5 games, z −2.10).

**Reading (Devon).**
- The 96¢ rule is **not** a by-product of in-play placements. Remove all 48 in-play legs and the class still runs −4.6 pp.
- Lead time does not matter pre-game. The 0–60, 60–180 and 180+ minute buckets are −2.9, −6.2 and −4.6 pp with no trend. This matches CLA-868's "placement timing is free" [R] for the one class it had not isolated.
- The loss is concentrated in the band nearest the anchor rule. Pre-game 93–96¢ asks lose 9.2 pp. With the standard mid as reference they still lose 6.8 pp. That is the "near-miss" class of CLA-811 X1b, here on 111 pre-game legs.
- No anchor was placed in play, and all 81 hit.

### 3.2 T2: state splits (pre-game legs only)

`mv` = the team's spread in the snapshot minus its spread at open. Positive means the line moved against the player's team.

**`*PROT` YES, ask 85–96¢**

| Team spread move | Legs | Team-games | Hit | Ask | Hit − ask (z) | Hit − std mid (z) |
|---|---:|---:|---:|---:|---|---|
| 2+ against | 37 | 7 | 0.757 | 0.897 | **−14.00 (−1.54)** | −14.47 (−1.47) |
| 1 against | 62 | 10 | 0.823 | 0.900 | −7.73 (−1.27) | −6.32 (−0.98) |
| Flat (incl. Dec 26, not evaluated) | 188 | 16 | 0.851 | 0.903 | −5.19 (−2.15) | −2.44 (−1.08) |
| 1 toward | 66 | 9 | 0.970 | 0.900 | +6.92 | +10.70 |
| 2+ toward | 35 | 7 | 0.857 | 0.905 | −4.80 (−0.79) | −1.00 (−0.19) |

**All YES player legs (`*PROT` and unprotected), ask ≥ 80¢**

| Direction | Legs | Team-games | Hit | Ask | Hit − ask (z) | Hit − placer mid (z) |
|---|---:|---:|---:|---:|---|---|
| **Against (1+)** | **167** | **17** | **0.743** | **0.880** | **−13.74 (−2.91)** | −11.51 (−2.45) |
| Flat | 313 | 18 | 0.872 | 0.904 | −3.14 (−1.49) | −1.93 (−0.95) |
| **Toward (1+)** | **157** | **17** | **0.949** | **0.883** | **+6.58** (binomial z 2.56) | +9.11 |

**State decomposition of the `*PROT`<96 class** (legs with a known lead)

| State | Legs | Games | Hit | Ask | Hit − ask (z) | Hit − PROT mid (z) | Hit − std mid (z) |
|---|---:|---:|---:|---:|---|---|---|
| In play | 48 | 6 | 0.833 | 0.904 | −7.02 (−2.21) | −4.84 (−1.55) | −3.26 (−0.76) |
| Pre-game, 2+ against | 37 | 7 | 0.757 | 0.897 | −14.00 (−1.54) | −12.12 (−1.32) | −14.47 (−1.47) |
| **Pre-game, clean** | **366** | **34** | **0.866** | **0.902** | **−3.62 (−1.93)** | **−1.67 (−0.85)** | **−0.94 (−0.49)** |

The clean row includes 15 legs from Dec 26 DET–CHI, whose line is missing, and the 91 Dec 26 legs whose line was not evaluated. "Clean" here means "not in play and no 2+ move against seen", not "verified flat".

**Injury news** (`*PROT` 85–96¢, pre-game)

| Teammate Out or Doubtful news at placement | Legs | Games | Hit | Ask | Hit − ask (z) | Hit − std mid (z) |
|---|---:|---:|---:|---:|---|---|
| None | 289 | 30 | 0.865 | 0.902 | −3.65 (−2.00) | −0.86 (−0.43) |
| Public and in our snapshot | 76 | 16 | 0.868 | 0.901 | −3.26 (−0.90) | −2.58 (−0.58) |
| **Public, not yet in our snapshot** | **38** | **8** | **0.763** | **0.906** | **−14.24 (−1.65)** | −10.59 (−1.25) |

**Other cuts**
- By stat (85–96¢, pre-game): 3PT +1.6 (75 legs), REB −2.6 (145), PTS −8.1 (96, z −2.04), AST −9.2 (64, z −1.87), PRA −9.9 (23). Same order as CLA-811 X8.
- Near-miss band (93–96¢, pre-game): standard mid below 0.93: **83.0% against 0.938 (−10.8 pp, 88 legs, 24 games, z −2.31)**; standard mid 0.93+: 7 of 7. Near-miss legs on a 2+ against team: 5 of 9.
- Anchors (96¢+): against (1+) 9 of 9, flat 58 of 58, toward 8 of 8, no line 6 of 6.
- NO ceilings (mirror): against +0.09 (135 legs), flat +1.79 (256), toward +1.74 (156).

**Reading.**
- **In the clean state a `*PROT`<96 leg is priced at its standard mid** (−0.9 pp on 307 legs). CLA-811's residual is state, not a second pricing error.
- **The team's line direction sorts YES floors.** The against side loses 13.7 pp and the toward side gains 6.6 pp, a 20-point spread between two groups of about 160 legs each. The two groups come from the same games, so game-level shocks (pace, overtime) are shared.
- **News in flight is the injury-feed staleness that costs.** News already in the snapshot is harmless: the ask has absorbed it. News the public had and we did not shows the same −14 pp as a 2+ point move against.
- **Anchors are robust to all of it** in this sample. The state is a reason to refresh and re-quote an anchor, not to drop it.

### 3.3 T3: by date and within game (all YES, pre-game, ask ≥ 80¢)

| Date (snapshot) | Against: legs, hit − ask (z) | Flat | Toward: legs, hit − ask | Gap |
|---|---|---|---|---:|
| Dec 21 (2:45 PM, later than most placements) | 100, −13.19 (−1.98) | 52, −9.81 | 102, +8.03 | −21.2 |
| **Dec 23 (6:34 AM, unseen by CLA-869)** | **33, −15.06 (−1.42)** | 89, −7.72 | 37, +3.27 | **−18.3** |
| Dec 25 (Dec 24 3:00 AM) | 34, −14.06 (−1.25) | 21, +10.9 | 18, +5.17 | −19.2 |
| Dec 26 (previous evening: not evaluated) | — | 151, −0.10 | — | — |

`*PROT` 85–96¢ only: Dec 21 against −10.8 (67 legs), toward +4.3 (71); **Dec 23 against +3.5 (16 legs, 15 hit), toward −2.4 (17)**; Dec 25 against −20.8 (16), toward +1.6 (13).

**Paired within game.** In 16 games with YES legs on both teams, the against team's mean residual was below the toward team's in 14 (Dec 21: 8 of 8; Dec 23: 4 of 5; Dec 25: 2 of 3). Two-sided sign test p = 0.0042. The exceptions are UTA–NYK (3 legs a side) and PHI–LAL.

**T3b: was the move known at placement?** (`t3b_known_at_placement.json`; a leg is "known" when its first placement is later than the snapshot.)

| Subset | Against: legs / games, hit − ask (z) | Flat | Toward |
|---|---|---|---|
| **Known at placement (349 legs)** | **62 / 11, −14.21 (−1.97)** | 242, +0.14 (0.09) | 45 / 12, +5.84 |
| Placed before the snapshot (288 legs) | 105 / 10, −13.46 (−2.55) | 71 / 4 games, −14.32 | 112 / 11, +6.88 |
| Known, `*PROT` 85–96¢ | 31 / 9, −12.68 (−1.24) | 147, −2.62 | 26 / 10, +1.65 |

Known-at-placement by date: Dec 21 against −29.9 (14 legs, 3 games), toward +13.6 (12); **Dec 23 against +1.1 (14 legs, 13 hit), toward +0.5 (15)**; Dec 25 against −14.1 (34), toward +5.2 (18). Within game, known legs only: 6 of 9.

**Reading.** The direction repeats on each slate and inside games when every pre-game leg is counted. Restricted to legs placed after the line snapshot, the against side keeps its size (−14.2 pp) on 62 legs and 11 games, and it rests on Dec 21 and Dec 25. On Dec 23, the slate CLA-869 never saw, the against legs placed after the snapshot went 13 of 14; the Dec 23 shortfall in the table above came from 19 legs placed the evening before. For the live-eligible `*PROT` class the unseen slate is 15 of 16. That is why this stays a hold-and-audit state, not a veto.

### 3.4 T4: band prior with and without a phase split (walk-forward, `*PROT` 85–96¢)

Train on earlier dates; ratio = (Σy + 100)/(Σask + 100).

| Test date | Legs | In play | Brier×n ask | Pooled band prior (R811-2) | Phase-conditional prior |
|---|---:|---:|---:|---:|---:|
| Dec 22 | 9 | 9 | 0.947 | 0.933 | 0.947 |
| Dec 23 | 121 | 39 | 15.680 | 15.402 | 15.555 |
| Dec 25 | 39 | 0 | 5.170 | 5.087 | 5.092 |
| Dec 26 | 106 | 0 | 13.112 | 12.871 | 12.891 |
| **Pooled Brier** | **275** | | **0.1269** | **0.1247** | **0.1254** |

Learned ratios for Dec 26: 85–90¢ 0.985, 90–96¢ 0.953. The pooled prior beats the ask on 4 of 4 dates (per-date t −13.1 on 3 degrees of freedom). The phase-conditional prior is worse than the pooled prior on 4 of 4 dates (t +2.1). These are the dates CLA-811 X3 used, so this is a re-measurement on first-placement asks, not a forward test.

### 3.5 T5: walk-forward state offset (all YES, pre-game, known move)

For each test date, offset(state) = Σ(mid − y)/(n + 50) over earlier dates in that state; p̂ = mid − offset for against and toward legs, clipped to [0.01, 0.995].

| Test date | Legs | Learned offset: against / toward | Brier ask | Brier mid | Mid + two-sided offset | Mid + against-only offset |
|---|---:|---|---:|---:|---:|---:|
| Dec 23 | 159 | +0.073 / −0.069 | 0.1347 | 0.1302 | 0.1267 | 0.1277 |
| Dec 25 | 73 | +0.081 / −0.069 | 0.1154 | 0.1141 | 0.1064 | 0.1078 |
| Dec 26 | 151 | (no moves) | 0.0843 | 0.0836 | 0.0836 | 0.0836 |
| **Pooled** | **383** | | **0.1111** | **0.1088** | **0.1058** | **0.1065** |

Two-sided offset against the mid: z −1.45 (26 games); against the ask: z −1.91. On the 122 moved-line test legs: 0.1403 → 0.1311 (z −1.70, 10 games). Test-leg calibration: against 49 of 67 (73.1%), mid 0.853, adjusted 0.776; toward 51 of 55 (92.7%), mid 0.859, adjusted 0.925.

**Reading.** An offset learned on Dec 21 alone moves both states to within 5 pp of their realized rate on the next two slates and improves Brier on both. It is two dates and 10 moved games, and 61 of the 159 Dec 23 test legs were placed before that slate's snapshot (T3b), so the test is chronological by slate but not fully as-of by leg. It is the right shape for a shadow column and far short of a pricing rule.

### 3.6 T7: Dabble NBA slip legs by DraftKings spread move (delivered legs, Oct 21–Dec 11)

| Side | Move for the player's team (open → close) | Legs | Events | Hit | No-vig p | Hit − p (z) |
|---|---|---:|---:|---:|---:|---|
| less | 2+ against | 32 | 14 | 0.469 | 0.605 | −13.65 (−1.55) |
| less | 2+ toward | 38 | 14 | 0.526 | 0.613 | −8.63 (−1.01) |
| less | **2+ either way** | **70** | | **0.500** | **0.609** | **−10.92 (−1.67)** |
| less | under 2 points | 73 | | 0.685 | 0.633 | +5.2 |
| more | 2+ against | 4 | 3 | 0.250 | 0.597 | −34.7 |
| more | other | 33 | | 0.697 | 0.595 | +10.2 |

**Reading.** Dabble NBA slips are 84% "less" legs. A large line move in either direction marks a game where someone's role changed; unders on that game's players lose about 11 pp. The close is later than slip time, so this needs an as-of replay before any use. It is a tag for the post-mortem and a tie-break when two candidate legs have the same p.

### 3.7 T8: ticket replay (Dec 21–26, 112 fully priced tickets of 136)

| Group | Tickets | Slates | Wins | Expected at ask | Leg misses | …on in-play legs | …on 2+ against YES legs | …on `*PROT`<96 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Any in-play leg | 27 | 4 | 0 | 0.09 | 205 | 91 | 24 | 63 |
| Any YES leg on a 2+ against team | 54 | 4 | 0 | 0.48 | 343 | 58 | 75 | 164 |
| Neither flag | 51 | 4 | 1 | 2.64 | 315 | 0 | 0 | 156 |
| Neither flag and no `*PROT`<96 | 19 | 2 | 1 | 1.18 | 82 | 0 | 0 | 0 |

Of the 7 tickets that lost by exactly one leg, the lone miss was a `*PROT`<96 leg in 5 and a 2+ against YES leg in 2 (the classes overlap). Expected wins are far below 1 per group, so this is a description of where misses sit, not a test.

### 3.8 T9: NBA total boosters against total steam (pre-game, 68 unique legs)

| Class | Total move before placement | Legs | Games | Hit | Ask |
|---|---|---:|---:|---:|---:|
| NO Over tail | up 2+ (against) | 17 | 7 | 0.941 | 0.864 |
| NO Over tail | under 2 | 6 | 4 | 0.833 | 0.855 |
| NO Over tail | down 2+ (toward) | 20 | 12 | 0.950 | 0.842 |
| YES Over floor | down 2+ (against) | 9 | 7 | 0.778 | 0.833 |
| YES Over floor | up 2+ (toward) | 11 | 6 | 1.000 | 0.856 |

No steam penalty on tail-total boosters. This agrees with the standing result that book steam passes through to the Kalshi mid on game lines (CLA-113, CLA-769 [R]). Boosters need no player-state gate.

### 3.9 Multiplier keep by state (`*PROT` YES; keep = 1 + ln(hit/ask)/(−ln ask))

| Cell | Hit | Ask | keep |
|---|---:|---:|---:|
| Pre-game 85–90¢ | 0.842 | 0.870 | 0.77 |
| Pre-game 90–93¢ | 0.882 | 0.911 | 0.65 |
| **Pre-game 93–96¢** | 0.847 | 0.939 | **−0.64** |
| Pre-game clean, 85–96¢ | 0.866 | 0.902 | 0.61 |
| In play, 85–96¢ | 0.833 | 0.904 | 0.19 |
| Pre-game 2+ against, 85–96¢ | 0.757 | 0.897 | **−0.56** |
| Anchor 96¢+ | 1.000 | 0.976 | 1.0 (zero-miss; use 1.0) |

A negative keep means the leg removes more win probability than the multiplier it adds. A 93–96¢ `*PROT` leg adds 0.063 of log-multiplier and costs 0.103.

**In dollars.** On a ticket whose expected payout is $5.00:
- one against-team YES leg (0.743 / 0.880 = ×0.844) costs about **$0.78**;
- one news-in-flight `*PROT`<96 leg (×0.842) costs about $0.79;
- one in-play `*PROT`<96 leg (×0.921) costs about $0.39;
- one clean pre-game `*PROT`<96 leg (×0.960) costs about $0.20, which is the protected premium.

---

## 4. Integration spec: timing, staleness, gate and boost

### 4.1 Inputs and their clocks

| Input | Source | Field built | Fresh if | When stale |
|---|---|---|---|---|
| Sharp-book line | The Odds API 5M feed, game spreads and totals (sharpest available book, else consensus) | `team_spread_now`, `total_now` | our **poll time** ≤ 20 min before the decision | `book_state = NOT_EVALUATED` |
| Opening line | First line the feed returned for the event, cached once per event | `team_spread_open`, `total_open` | captured 12+ hours before tip, or ESPN `pointSpread.home.open.line` as fallback | `NOT_EVALUATED` |
| Injury news | The Odds API feed plus ESPN NBA injuries | `news_state`, `inj_age_min`, `tm_out_n` | snapshot ≤ 10 min old | `news_state = UNKNOWN` → hold |
| Start time | Schedule source, recomputed at submit (CLA-651 [R]) | `phase` | read at submit | block as LIVE if unknown inside 30 min of scheduled start |
| Protected and standard quotes | Kalshi GET at build and at submit (CLA-808 [R]) | `ask`, `prot_mid`, `std_mid`, `prot_premium_c` | ≤ 90 s at submit | re-quote |

Two rules carried from earlier briefs and confirmed by this pass's data:
- **Age is our poll clock, not the feed's `last_update`** (CLA-635 [R]: the pool's `sharp_age_min` was the cache file's age). The Dec 26 snapshot here was 5–15 hours old at placement and showed every line flat [M].
- **Stale is not flat.** The 151 Dec 26 YES legs would have passed an "is the line flat" test. They must log NOT_EVALUATED.

### 4.2 Feature definitions

```
team_spread      = spread from the player's team's side (negative = favourite)
mv_team          = team_spread_now − team_spread_open          # + = against the team
book_state       = NOT_EVALUATED  if book_age_min > 20 or open missing
                   AGAINST2       if mv_team ≥ +2.0
                   AGAINST1       if +1.0 ≤ mv_team < +2.0
                   TOWARD         if mv_team ≤ −1.0
                   FLAT           otherwise
news_state       = UNKNOWN        if inj_age_min > 10
                   IN_FLIGHT      if a teammate Out/Doubtful item exists whose public time is later
                                  than the snapshot the pool was built from
                   IN_SNAPSHOT    if such an item exists and the pool snapshot contains it
                   NONE           otherwise
phase            = LIVE if now ≥ start_time − 2 min else PRE
prot_premium_c   = 100 · (ask − std_mid)                       # CLA-811
near_miss        = *PROT YES and 0.93 ≤ ask < 0.96 and std_mid < 0.93
```

### 4.3 Sequence

| Step | When | Action |
|---|---|---|
| S0 open capture | First feed sighting of each event | Store `team_spread_open`, `total_open` |
| S1 build | Blaine's request; early pre-game after injury checks. NHL after the ~2:30 PM PT goalie report | Poll lines (≤ 20 min) and injuries (≤ 10 min); GET protected and standard quotes; stamp states; apply §4.4 |
| S2 hold loop | Any held leg | Refresh injuries, wait for the snapshot to contain the news, re-GET quotes. Maximum two refreshes, 10 minutes apart. Still held → switch player |
| S3 submit check | ≤ 90 s before the order | Recompute `phase` from the start-time source; re-GET quotes; recompute `book_state` if the line poll is older than 20 min. A leg that became LIVE, IN_FLIGHT or AGAINST2 since S1 goes back to S2 |
| S4 audit | Immediately after | Immutable snapshot with all state fields and ages (never `--skip-audit`) |
| S5 post-mortem | After settlement | Score each leg at §5's `p_hat`; attribute misses by state |

Lead time itself is not a gate. Pre-game `*PROT` legs showed no gradient from 0 to 180+ minutes (T1), and CLA-868 found the same on mids [R]. Place early once news is fresh.

### 4.4 Actions by class and state

LIVE = standing rule, unchanged. SHADOW = logged, no effect on the ticket.

| Class | State | Action | Status | Basis |
|---|---|---|---|---|
| Any leg | `phase = LIVE` | Block | Standing preference is pre-game tickets; the block itself (G-LIVE-ALL, CLA-763 [R]) is SHADOW, and the placer has no phase gate (CLA-652 [R]) | T1: −7.0 pp, 48 legs |
| `*PROT` anchor, ask ≥ 96¢ | FLAT, TOWARD, NONE or IN_SNAPSHOT | Admit | LIVE (96¢ rule) | 66 of 66 |
| `*PROT` anchor, ask ≥ 96¢ | AGAINST1, AGAINST2 or IN_FLIGHT | **HOLD_REQUOTE** (S2). Admit only if the ask is still ≥ 96¢ after the refresh | SHADOW (R875-2) | 9 of 9 in against states; premise is refresh, not doubt |
| `*PROT` anchor, ask ≥ 96¢ | NOT_EVALUATED or UNKNOWN | Admit and log `STATE_BLIND` | SHADOW | Dec 26: all anchors hit |
| `*PROT` YES, ask < 96¢ | any | Veto (V-2) | LIVE | CLA-784, CLA-811; T1b |
| the same, audit | any | `p_hat` per §5; tag `NEAR_MISS` when it applies | SHADOW (R875-3) | T2, T5 |
| Unprotected YES player prop | any | Veto (V-1) | LIVE | standing order |
| Player NO ceiling | any | Veto (V-3). No state adjustment in research scoring | LIVE | T2d mirror null |
| Tail-total or spread booster | any `book_state` | Admit on the submit mid, one tail per game (E-2). No player-state gate | LIVE | T9; CLA-793 [R] |
| Right-tail breakout (high-rung YES) | TOWARD | Log `BREAKOUT_TW_WATCH` only. Not placeable: unprotected YES is banned and no right-tail rung is 96¢+ | SHADOW | T2 toward side; §10 |

**Boosts.** There is no upward adjustment. The toward side out-hit its ask by 6.6 pp, but the cell is near its ceiling, the one unseen date is +3.3 pp, and a boost applied to a leg that is already 96¢+ changes nothing. The only use is a **tie-break**: between two admissible anchors at the same ask, prefer the one whose team is TOWARD or FLAT.

**Switch rule.** A held anchor that does not clear is replaced by an anchor on a **different player**, preferably on a team in FLAT or TOWARD state, or by an independent tail-total booster from a game with no tail leg yet. It is never replaced by a tighter rung on the same player.

### 4.5 Dabble 16-leg slips

| ID | Rule | Status |
|---|---|---|
| D-1 | Exactly 16 legs; Blaine places the slip | LIVE |
| D-2 | NHL: finalize after goalie and injury reports (~2:30 PM PT) | LIVE |
| D-7 (new) | `DAB_NEWS_GAME`: tag a "less" leg when its game's spread has moved 2+ points either way from open at slip time (line poll ≤ 20 min old) | SHADOW, post-mortem |
| D-8 (new) | Tie-break only: between two candidate legs within 1 pp of each other on no-vig p, prefer the untagged one. Never drop below 16 legs | SHADOW |

---

## 5. Pre-bet and post-mortem audit fields (additions to CLA-811 §5)

| Field | Definition | When |
|---|---|---|
| `book_state`, `mv_team`, `book_age_min` | §4.2 | build and submit |
| `news_state`, `tm_out_n`, `inj_age_min` | §4.2 | build and submit |
| `phase`, `lead_min` | minutes from the decision to the start time; `LIVE` if < 2 | submit |
| `state_blind` | `book_state = NOT_EVALUATED or news_state = UNKNOWN` | build |
| `off_against(d)` | `max(0, Σ(p_ref − y)/(n + 50))` over pre-game YES player legs in AGAINST states settled before d, where `p_ref` is the placer mid | nightly |
| `p_hat` (`*PROT` < 96¢) | `min(ask · r_band(d), std_mid) − (off_against(d) if AGAINST else 0)`; `ask · r_band(d)` when `std_mid` is null | pre-bet and post-mortem |
| `p_hat` (anchor) | `ask` | — |
| `ticket_state_counts` | counts of legs by `book_state`, `news_state`, `phase`, plus `n_state_blind` | pre-bet |
| `ticket_keep_log` | CLA-811's Σ ln(p_hat/ask), now with the state offset | pre-bet |
| `miss_state` | for each missed leg: its three states at placement | post-mortem |

**Post-mortem template (extends CLA-811 §6.5).**
1. List missed legs with class, `p_hat`, `std_mid`, `prot_premium_c`, and the three states with their ages.
2. Count misses in each of: LIVE, AGAINST, IN_FLIGHT, `*PROT`<96, state-blind. On Dec 21–26 these were 91, 75 (2+ only), not counted at ticket level, 337 and unknown, of 708 misses.
3. A miss on a state-blind leg is reported as "not evaluated", never as "clean".
4. One-miss tickets get a named line: which class and state held the lone miss.

---

## 6. Worked examples

Prices are class means from §3, not current markets. Stakes are whatever Blaine specifies in dollars, passed as `--stake` (for example `--stake 2.50`).

### 6.1 Kalshi 250x, NBA slate, built at 11:05 AM PT for 4:00–7:30 PM tips

| # | Leg | Ask | std mid | book_state (age) | news_state (age) | Outcome |
|---|---|---:|---:|---|---|---|
| 1 | Star A REB 6+ `*PROT` YES | 0.97 | 0.94 | FLAT (6 min) | NONE (4 min) | **Admit** |
| 2 | Star B AST 4+ `*PROT` YES | 0.96 | 0.92 | AGAINST2, +2.5 (6 min) | IN_FLIGHT: teammate ruled out 3 min ago | **HOLD_REQUOTE.** After the snapshot contains the news and a re-GET, the ask is 0.95 → fails the 96¢ rule → **switch player** |
| 3 | Star C REB 5+ `*PROT` YES (replacement) | 0.965 | 0.935 | TOWARD (6 min) | NONE | **Admit** (tie-break preferred a TOWARD team) |
| 4 | Star D PTS 18+ `*PROT` YES | 0.94 | 0.905 | AGAINST1 | NONE | **Veto** V-2. Audit: `NEAR_MISS`; p_hat = min(0.94 × 0.953, 0.905) − 0.08 = 0.816 |
| 5 | Star D PTS 22+ `*PROT` YES | 0.88 | 0.85 | AGAINST1 | NONE | **Veto** V-2, and it is a tighter rung: never the fallback for row 4 |
| 6 | NBA game G1 total NO Over 245.5 | 0.90 | — | total up 2.5 since open | — | **Admit** (T9: no steam penalty); uses G1's tail slot |
| 7 | NHL game G2 total NO Over 8.5 | 0.91 | — | — | goalies confirmed 2:40 PM | Admit **after** the goalie report; if the ticket is built at 11:05 AM this leg waits or is left out |
| 8 | Any leg whose game has started by submit | — | — | — | — | **Block** (`phase = LIVE` at S3) |

Pre-bet log: `ticket_state_counts = {AGAINST: 0, IN_FLIGHT: 0, LIVE: 0, state_blind: 0}`, `ticket_keep_log ≈ 0`. Had rows 2 and 4 been placed as first quoted, the ticket's win probability would be multiplied by about 0.844 × (0.816 / 0.94) = 0.73, which is about $1.34 of a $5.00 expected payout.

### 6.2 The same ticket when the line feed is 6 hours old

Every `book_state` is NOT_EVALUATED. Anchors are admitted with `STATE_BLIND` logged; the audit shows `n_state_blind = 7`. The ticket is placeable under the standing rules. The post-mortem will not count those legs as clean. This is the Dec 26 case in the data.

### 6.3 Dabble 16, NBA + NHL

- 16 legs. Twelve are "less" legs. Two of them are on a game whose spread has moved 3 points since open: tag both `DAB_NEWS_GAME`.
- A third candidate from a quiet game sits 0.6 pp below one tagged leg on no-vig p. D-8 swaps it in (shadow only until promoted). The slip still has 16 legs.
- P(16/16) = Π p. Swapping a 0.50-realized leg for a 0.685-realized leg at the same quoted p raises the slip's true win probability by 37% relative for that slot, if T7 holds forward.

---

## 7. Shadow-output schema

`cla875.leg_state.v1`: one row per candidate player leg at build and again at submit.

```json
{"schema":"cla875.leg_state.v1","stage":"build","asof":"2026-12-23T11:05:00-08:00","ticker":"KXNBAASTPROT-26DEC23UTANYK-NYKJBRUNSON11-4","sport":"nba","cls":"PROT_FLOOR_YES","team":"NYK","ask":0.96,"prot_mid":0.945,"std_mid":0.92,"prot_premium_c":4.0,"lead_min":325,"phase":"PRE","team_spread_open":-8.5,"team_spread_now":-6.5,"mv_team":2.0,"book_age_min":6,"book_state":"AGAINST2","news_state":"IN_FLIGHT","tm_out_n":1,"inj_age_min":4,"state_blind":false,"near_miss":false,"p_hat":0.96,"action":"HOLD_REQUOTE","live_admit":false,"tags":["R875-2"],"rule_version":"R875-1..4"}
```

`cla875.ticket_state.v1`: one row per candidate ticket.

```json
{"schema":"cla875.ticket_state.v1","asof":"2026-12-23T11:09:30-08:00","label":"D23W1","rung":250,"legs":44,"n_against":0,"n_in_flight":0,"n_live":0,"n_state_blind":0,"n_held_cleared":1,"n_switched_player":1,"ticket_keep_log":-0.003,"book_age_max_min":8,"inj_age_max_min":5,"tags":[]}
```

`cla875.dabble_state.v1`: one row per slip leg.

```json
{"schema":"cla875.dabble_state.v1","slate":"2026-12-11","league":"nba","player_team":"SA","side":"less","p":0.631,"game_spread_move":3.0,"book_age_min":12,"tags":["DAB_NEWS_GAME"],"use":"postmortem_and_tiebreak"}
```

(Illustrative rows: the field layout is the specification. The first uses a real Dec 23 game's open and snapshot line.)

---

## 8. Prototype (Python, unexecuted specification)

```python
import math

BOOK_MAX_AGE_MIN = 20
INJ_MAX_AGE_MIN = 10
MV_AG1, MV_AG2, MV_TW = 1.0, 2.0, -1.0
ALPHA_STATE = 50
BANDS = ((0.85, 0.90), (0.90, 0.96))

def team_spread(home_spread, is_home):
    return home_spread if is_home else -home_spread

def book_state(spread_open, spread_now, book_age_min):
    if spread_open is None or spread_now is None or book_age_min is None:
        return "NOT_EVALUATED", None
    if book_age_min > BOOK_MAX_AGE_MIN:
        return "NOT_EVALUATED", None
    mv = spread_now - spread_open            # + = moved against the team
    if mv >= MV_AG2:
        return "AGAINST2", mv
    if mv >= MV_AG1:
        return "AGAINST1", mv
    if mv <= MV_TW:
        return "TOWARD", mv
    return "FLAT", mv

def news_state(tm_items, pool_snapshot_ts, inj_age_min):
    """tm_items: teammate Out/Doubtful items, each with a public timestamp ts."""
    if inj_age_min is None or inj_age_min > INJ_MAX_AGE_MIN:
        return "UNKNOWN"
    if not tm_items:
        return "NONE"
    if any(it["ts"] > pool_snapshot_ts for it in tm_items):
        return "IN_FLIGHT"
    return "IN_SNAPSHOT"

def phase(now_ts, start_ts):
    if start_ts is None:
        return "LIVE"                        # fail closed
    return "LIVE" if now_ts >= start_ts - 120 else "PRE"

def off_against(history, asof):
    """history: settled pre-game YES player legs {d, state, p_ref, y}. One-sided, shrunk."""
    rows = [h for h in history if h["d"] < asof and h["state"] in ("AGAINST1", "AGAINST2")]
    raw = sum(h["p_ref"] - h["y"] for h in rows) / (len(rows) + ALPHA_STATE)
    return max(0.0, raw)

def p_hat(leg, r_band, off_ag):
    """leg: {prot, side, ask, std_mid, book_state}. r_band: {(lo, hi): ratio} from CLA-811."""
    if not leg["prot"] or leg["side"] != "yes":
        return leg.get("mid", leg["ask"])
    if leg["ask"] >= 0.96:
        return leg["ask"]                    # anchors: no prior, no state offset
    base = leg["ask"]
    for lo, hi in BANDS:
        if lo <= leg["ask"] < hi:
            base = leg["ask"] * r_band[(lo, hi)]
    if leg.get("std_mid") is not None:
        base = min(base, leg["std_mid"])
    if leg["book_state"] in ("AGAINST1", "AGAINST2"):
        base -= off_ag
    return min(max(base, 0.01), 0.995)

def leg_action(leg):
    """Shadow action. Standing vetoes first; state never relaxes a veto."""
    if leg["phase"] == "LIVE":
        return "BLOCK_LIVE"
    if leg["cls"] == "PLAYER_YES" and not leg["prot"]:
        return "VETO_V1"
    if leg["cls"] == "PLAYER_NO":
        return "VETO_V3"
    if leg["prot"] and leg["side"] == "yes":
        if leg["ask"] < 0.96:
            return "VETO_V2"
        if leg["book_state"] in ("AGAINST1", "AGAINST2") or leg["news_state"] == "IN_FLIGHT":
            return "HOLD_REQUOTE"
        if leg["news_state"] == "UNKNOWN":
            return "HOLD_REQUOTE"
        return "ADMIT"                       # incl. NOT_EVALUATED: admit, state_blind logged
    return "ADMIT"                           # game lines and tail boosters: no player-state gate

def resolve_hold(leg, requote_ask, refreshed_news_state, n_refresh):
    if refreshed_news_state in ("IN_FLIGHT", "UNKNOWN") and n_refresh < 2:
        return "HOLD_REQUOTE"
    if refreshed_news_state in ("IN_FLIGHT", "UNKNOWN"):
        return "SWITCH_PLAYER"
    return "ADMIT" if requote_ask >= 0.96 else "SWITCH_PLAYER"   # never a tighter rung

def tie_break_key(leg):
    order = {"TOWARD": 0, "FLAT": 1, "NOT_EVALUATED": 2, "AGAINST1": 3, "AGAINST2": 4}
    return (-leg["ask"], order[leg["book_state"]])

def ticket_state(legs, r_band, off_ag):
    keep = sum(math.log(p_hat(l, r_band, off_ag) / l["ask"]) for l in legs)
    return {
        "n_against": sum(l["book_state"] in ("AGAINST1", "AGAINST2") for l in legs),
        "n_in_flight": sum(l["news_state"] == "IN_FLIGHT" for l in legs),
        "n_live": sum(l["phase"] == "LIVE" for l in legs),
        "n_state_blind": sum(l["book_state"] == "NOT_EVALUATED" or l["news_state"] == "UNKNOWN" for l in legs),
        "ticket_keep_log": keep,
    }

def dabble_tag(side, game_spread_open, game_spread_now, book_age_min):
    if book_age_min is None or book_age_min > BOOK_MAX_AGE_MIN:
        return []
    if side == "less" and abs(game_spread_now - game_spread_open) >= 2.0:
        return ["DAB_NEWS_GAME"]
    return []
```

A port should reproduce the T2 state counts and the T5 offsets (0.073, 0.081, 0.088 for the three test dates) from `CLA-875_scripts/j875g.jsonl`. The jq programs in the scripts README are the reference implementation.

---

## 9. Red team (Maya) and multiple-testing ledger

1. **The line snapshot is not uniformly as-of.** 288 of the 637 legs were placed before their slate's snapshot, including 227 of 254 on Dec 21, the largest slate. For those the move is look-ahead relative to placement, though still pre-tip. On the 349 legs placed after the snapshot the against side is −14.2 pp at z −1.97 on 11 games, and the within-game count is 6 of 9. The headline z −2.91 and the 14-of-16 sign test should be read as "pre-tip line direction", not "information available at placement". An unexplained cell sits beside it: flat-line legs placed before the snapshot ran −14.3 pp (71 legs, 4 games).
2. **Seen dates.** CLA-869 built S869-1 on a sample that includes Dec 21 and Dec 25. Only Dec 23 is new to the spread hypothesis: 33 against legs, −15.1 pp, z −1.42, carried by unprotected YES legs. For `*PROT` legs Dec 23 points the other way (15 of 16).
3. **Threshold drift.** CLA-869 found 1–2 point moves null on closing lines. Here a 1-point move in an early snapshot is −7.7 (`*PROT`) to −13.6 pp (all YES). An early 1-point move may be the start of a larger one, or this may be a new cut found by looking. The 1.0 threshold is exploratory.
4. **Near-ceiling z values.** The toward cells print sandwich z of 3.4 to 5.3 because almost every leg hit and the within-sample variance is small. Under the binomial null the toward cell is z 2.56 (157 legs) and the 1-toward cell z 2.79 (103 legs), before any allowance for clustering. I report the binomial figure and treat these like zero-miss cells.
5. **Clusters.** 17 team-games per side, 10 of them on one slate. DEN–LAC (Dec 21, a blowout), HOU–PHI (Dec 23) and MIA–BOS (Dec 25) carry much of the against residual (−38.5, −43.6 and −56.5 pp on 20, 10 and 6 legs). The sign test (14 of 16) is the statistic least sensitive to them.
6. **News in flight.** 38 legs in 8 games, z −1.65. The flag comes from CLA-708's ESPN event join [R]; I did not re-audit event times. CLA-650 [R] found the ESPN-label source over-blocks, so this is a hold trigger only.
7. **The standard mid is a near-close quote.** `std_mid` is the last tracker quote before tip − 30 min, later than most placements. "Clean legs sit at the standard mid" is therefore a statement about the closing standard mid. At placement the twin must be fetched (CLA-808 [R]).
8. **T4 is a re-measurement**, on the dates CLA-811 X3 used. The t of −13.1 has 3 degrees of freedom and reflects four small, same-signed differences.
9. **Dabble.** 70 legs, close-line look-ahead, both directions pooled after seeing them separately. Hypothesis only.
10. **Ticket replay.** Expected wins per group are 0.09 to 2.64. Descriptive.

**Ledger**

| Test | Looks |
|---|---:|
| T1 phase, band, date (20 cells × 3 references) | 60 |
| T2 state, news, stat, near-miss, anchors (61 cells × 2) | 122 |
| T3 sign by date, paired, mirror (27 × 2) | 54 |
| T4 prior variants | 3 |
| T5 state offset | 4 |
| T7 Dabble | 14 |
| T8 ticket replay (descriptive) | 8 |
| T9 boosters | 8 |
| T3b known-at-placement splits | 26 |
| **Total (this pass)** | **≈ 299** |
| Family (CLA-757 + 784 + 811 + 875) | ≈ 830 |

Two-sided 5% Bonferroni bars: |z| ≈ 3.76 for this pass, about 4.0 for the family. Largest non-degenerate statistic: z −2.91 (against, all YES). **Nothing is promoted.**

### Promotion criteria (forward dates after Backtest 05 and the holdout unlock; each needs a ledger entry, a single-contract paper test and Blaine's yes)

| Rule | Promote when |
|---|---|
| R875-1 state stamps | Audit-only. Requires the line poll and injury snapshot ages to be logged on 100% of build rows for 10 slates, with `state_blind` under 20% of legs |
| R875-2 anchor HOLD_REQUOTE on AGAINST or IN_FLIGHT | 150 forward anchors in those states, logged with pre- and post-refresh asks. Becomes a live hold if held anchors that fell below 96¢ on re-quote hit at least 5 pp below those that stayed (z ≤ −2), or immediately on Blaine's instruction as a no-cost refresh. It never becomes a block unless tagged anchors miss at 3× the untagged rate |
| R875-3 state offset in `p_hat` | 20 forward NBA slates with strictly as-of lines (poll ≤ 20 min before placement); Brier against the placer mid at game-clustered t ≤ −3; the offset within ±0.03 of its value at promotion over the last 10 slates. It never relaxes V-2 |
| Against threshold (1.0 vs 2.0 points) | Fixed in advance at 1.0 for the forward test; report 2.0 as a secondary cut only |
| R875-4 no phase split | Already the default; reopen only if in-play placement is ever allowed |
| D-7, D-8 Dabble tag and tie-break | As-of replay on 300 forward "less" legs: tagged minus untagged ≤ −6 pp at t ≤ −3, in two leagues. Slips stay 16 legs |
| Toward-side boost or `BREAKOUT_TW_WATCH` | 300 forward toward legs at hit − mid ≥ +3 pp, t ≥ 3 under the binomial null with game clustering. Unprotected YES stays banned regardless |
| Any change to the 96¢ anchor rule | Unchanged from CLA-784: 150 forward anchors, Wilson LB ≥ 0.96, Blaine's sign-off |

---

## 10. Sora: exploration notes (for `research/alpha_scanner/EXPLORATION_LOG.md`; not appended by this worker)

- **The line move is a team-level minutes forecast.** YES floors on the against team lose and NO ceilings do not gain (T2d). That asymmetry fits CLA-869's minutes-deficit mechanism: a team expected to be worse loses minutes for its stars in a blowout, which kills floors, while a ceiling needs the player to stay under and gains little. Hypothesis for Maya: the against effect should vanish for players whose minutes are script-insensitive (centres on rebounds), and T2's stat cut already shows REB −2.6 against PTS −8.1.
- **Toward-side breakouts.** The toward team's YES floors hit 94.9%. If the same teams' high-rung YES legs (right-tail breakouts) are underpriced, that is where a breakout screen should look first. They are not placeable under the standing rules; log only.
- **Dabble unders in news games.** A 2+ point move marks a role change; unders on that game lose 11 pp. Cross-domain framing: this is a regime-switch indicator for the usage distribution, the same variable an options desk would call a volatility event. Test as-of on the first forward slates.
- **Dead end:** conditioning the `*PROT` band prior on placement phase (T4). The pooled prior is better on every date.
- **Dead end:** a player-state gate on tail-total boosters (T9). Total steam is already in the mid.

---

## 11. Files

`CLA-875_scripts/`:

| File | What |
|---|---|
| `g875_asof.jsonl` | 41 NBA games, Dec 21–26: DraftKings open and snapshot spread and total (no scores) |
| `j875.jsonl` | 1,676 unique NBA player legs: first placement, lead, news flags, standard mid |
| `j875g.jsonl` | The same with team spread move `mv`, total move `tmv` |
| `t1_phase.json` | T1 |
| `t2_steam_news.json` | T2, T2b–d, near-miss, anchors |
| `t3_sign_by_date.json` | T3 |
| `t3b_known_at_placement.json` | T3b: the same splits for legs placed after and before the line snapshot (run by the packaging fork) |
| `t4_wf_phase_prior.json` | T4 |
| `t5_wf_state_offset.json` | T5 |
| `t7_dabble_spread.json` | T7 |
| `t8_ticket_replay.json` | T8 |
| `t9_total_boosters.json` | T9 |
| `multiple_testing_ledger.jsonl` | Looks by test |
| `README.md` | Every program as run, field definitions, notes and defects |
