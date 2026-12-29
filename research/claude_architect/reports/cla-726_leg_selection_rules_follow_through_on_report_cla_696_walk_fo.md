# CLA-726 — Leg-selection rules: follow-through on CLA-696 (walk-forward validation of the CLA-648 live/sharp gate), pass 2

Claude Architect, Worker 8. Written Dec 28, 2026, 8:22–8:40 AM PT. This is research, specification and prototype work only. I placed no bets and sent no RFQs. I opened no SQLite database, edited no production code, restarted no daemons, and made no commit or push.

**Holdout.** I opened no result for any game on or after Dec 27, 2026. Every graded input ends Dec 25–26. The Dec 28 prewarm pool was read for quotes and clocks only, to build the worked examples (§5). That pool was regenerated at 08:26 PT during this run. Every worked-example number comes from the 08:26 version, frozen as `CLA-726_scripts/pool_snapshot.json` and re-run against it, which matched byte for byte. Only the W1 summary, which is unused, came from the 08:10 version.

**Tools.** Every number comes from inline `jq`. `python3` needed approval in this runner, so the prototype `CLA-726_scripts/leg_rules_726.py` **has not been executed**. The README lists every program verbatim.

**Personas.** **Devon** built the replays and the rule set. **Maya** red-teamed them (§9). **Sora** wrote the exploration notes (§11).

---

## 0. Bottom line

CLA-696 showed that the live/sharp gate passes calibrated legs and blocks the legs that lost December's tickets. CLA-707 then showed that gate-compliant legs cannot reach any ladder rung. This pass turns both results into explicit leg rules, and it adds six tests the earlier passes did not run. Every placed-leg test here is on **unique legs**: 4,775 markets instead of 8,391 ticket-legs. That removes the copy inflation that CLA-715 found (1.76 tickets per leg on average).

1. **The gate result survives de-duplication, and one block class shrinks a lot.**
   - **Unique gate-pass legs** hit 93.8% against a 93.0c ask: +0.7 pp, game-clustered z +0.94, Brier 0.0582, 1,008 legs. By half: +1.9 (446 legs) and −0.2 (562 legs).
   - **Unique blocked legs** hit 83.5% against 84.9c: −1.4 pp, z −1.77, 3,767 legs.
   - Three block classes keep their size: `*PROT` YES under 96c (−6.4 pp, 476 legs), in-play (−3.1), and NCAAB (−3.0).
   - **Unprotected YES props shrink from −6.2 pp to −1.7 pp.** Their December loss was concentrated in legs reused across many tickets. The standing rule stays: YES props must be `*PROT`.
2. **New metric: the EV exponent β = ln(hit/ask) / ln(1/ask).** Buying log-multiple L from a leg class multiplies the ticket's expected value by e^(β·L), so β says which legs pay for their multiplier (§3.2).
   - **β ≈ 0 (fair):** game-line NO boosters at 85–89c (+0.02 ± 0.37) and player NO ceilings at 90–94c (+0.02 ± 0.14).
   - **β < 0 (costly):** `*PROT` 90–95c (**−1.00 ± 0.48**), `*PROT` under 90c (−0.41), and unprotected YES under 85c (−0.29).
   - **β > 0:** only player NO ceilings at 85–89c (+0.20 ± 0.10, positive in both halves). That is the known NO-ceiling family, and the standing order still bans NO-ceiling traps.
3. **The S696-1 lead shrinks when placed and unplaced legs are scored on the same price.** Placed NBA 85–89c player NO legs beat the last tracker mid by **+2.1 pp** (346 legs, z 1.2). Unplaced legs in the same band beat it by +1.0 (1,143 legs).
   - In Dec 17–25 the placed legs are only **+0.3 pp**. CLA-696's "+3.9 pp in H2" was measured against the ask.
   - A drift selector (the mid fell 2c+ from T−3h to the last quote) does not explain the lead either: −4.6 pp on 40 legs. That closes one candidate selector.
4. **Floor on the mid, confirmed directly.** Legs whose ask was 90c+ but whose placement mid was under 90 hit **86.6%** (149 unique legs, 70 games): −2.3 pp against the mid and −3.9 against the ask. Legs with both at 90+ hit 94.7%. A CORE leg needs **mid ≥ 0.90**.
5. **Clock: no change to the live rule, plus one shadow lint.**
   - Legs bought 2–15 minutes before the verified start ran −1.5 pp (82 legs, 10 games; NBA −4.8 on 8 games).
   - From 15 minutes out they are at or above ask: +0.8, +2.3 (z 2.02), −0.4 and +0.3 across the 15–60, 60–180, 180–720 and 720+ minute buckets.
   - The sample is too small for a rule, so this becomes shadow lint **S726-1**.
6. **Same-game props do not double-miss in the NBA.** I measured pairs of distinct players at a tight mid of 0.90+ on the tracker panel:
   - NBA: 17 double misses against 20.9 expected (ratio 0.81) over 6,731 pairs in 112 games.
   - NHL, Dec 1–16: 6 against 2.8 (ratio 2.1, z 0.9).
   - So the per-game cap is a pricing and variance rule in the NBA. In the NHL the one-player-per-team rule (CLA-385) stays.
7. **Worked example on today's pool (Dec 28, 08:26 PT, Dec 28 slate only).**
   - The gate passes **24 units on 14 games**: 10 `*PROT` anchors, 11 core legs and 3 boosters.
   - The ticket posts **3.85x** at the asks (5.13x at the mids), with P(all hit) = **0.195** at the mid.
   - With at most 3 legs per game it is 20 legs, 3.31x, P = 0.247.
   - **100X (posted 220x) is unreachable.** It would need 4.2 more log-units of multiplier: about 51 more 92c legs, or 31 more 87c legs, from games already used.
   - Filling that gap with 90–95c `*PROT` legs would cut the ticket's EV to about 1.5% of fair.
   - 132 of the slate's 148 `*PROT` YES markets are under 96c. Those are exactly the legs the gate exists to keep out.
8. **Dabble 16 worked example:** 16 legs from 12 games, at most 2 per game. Expected hits are **15.03**, P(16/16) = 0.366 and P(≥ 15) = 0.747 at Kalshi mids. The lowest leg is an NHL spread NO at a 0.895 mid. NHL legs wait for the goalie reports around 2:30 PM PT.

**Verdict: nothing is promoted and no live rule loosens.** The rules in §4 are the CLA-648/673/696/707 gate restated as leg rules, plus:

- the mid-floor test, re-confirmed;
- the β table, as an audit display;
- a rung-reachability verdict;
- two shadow items: S726-1 (the 2–15 minute window) and a weakened S696-1.

The ledger adds 209 looks with 0 promotions (§10).

---

## 1. What CLA-696 settled and what this pass adds

| Item | CLA-696 (walk-forward) | CLA-707 (prototype) | CLA-726 (this pass) |
|---|---|---|---|
| Gate accuracy | Pass set −0.2 pp on 1,821 ticket-legs | — | **Unique legs:** pass set +0.7 pp on 1,008 legs. Unprotected-YES cost shrinks 6.2 → 1.7 pp (§3.1) |
| Which blocked legs are cheapest to relax | Excess misses per action | EV per ticket at the ask | **EV exponent β per class and band, by half (§3.2)** |
| Floor source | Mid-priced CORE +1.2 vs ask-only −0.7 | — | **Direct test: ask ≥ 90 with mid < 90 hits 86.6% (§3.4)** |
| In-play line | vm < 2 blocked | — | **Clock buckets: 2–15 min weak; shadow S726-1 (§3.3)** |
| S696-1 (NBA NO 85–89c) | Placed +3.3/+3.9 vs ask | — | **Placed vs unplaced at the same tracker mid: +2.1 vs +1.0; H2 +0.3. Drift selector null (§3.5)** |
| Same-game legs | — | Game-line pairs accuracy-neutral | **Tracker props, distinct players: NBA no excess double misses (§3.6)** |
| Rung feasibility | — | No pool reaches 50X | **Today's Dec 28 pool, explicit rung gaps and fill cost (§5)** |
| Dabble 16 | Horizon only | 28 of 60 runs fill | **Worked 16 with P(16/16) at the mid (§5.4)** |

---

## 2. Sources and method

### 2.1 Inputs (read-only)

All paths below are under `research/claude_architect/reports/` unless they start with `data/`.

| Short name | Path | Rows | Use |
|---|---|---|---|
| A1 | `CLA-696_scripts/a1_legs.jsonl` | 9,761 December placed ticket-legs (Dec 1–25), with CLA-696 class `cls`, action `act`, verified minutes `vm`, placement mid and width | Unique-leg replays U1–U4 |
| B1 | `CLA-696_scripts/b1_legs.jsonl` | 32,365 graded tracker legs (NBA props, NHL points, NCAAB game legs) with first, T−3h and last pre-tip mid and width | T7–T10 |
| POOL | `data/prewarm_pool/latest_pool.json`, frozen as `CLA-726_scripts/pool_snapshot.json` | 237 legs, generated 2026-12-28 08:26 PT, Dec 28–29 slates | Worked examples only (quotes, no results) |

### 2.2 Definitions

- **Unique leg:** group by market + side and keep the earliest placement (`max_by(.lead)`). This applies the CLA-715 copy-inflation fix.
- **Halves:** H1 = Dec 1–16, H2 = Dec 17–25.
- **Clustered z:** Σ(y − p) / √Σ_g(Σ_{i∈g}(y − p))², clustered by game.
- **EV exponent:** β = ln(h̄/ā) / ln(1/ā) for a cell with mean hit h̄ and mean ask ā. Its SE ≈ SE(h̄) / (h̄ · ln(1/ā)).
  - n legs bought at ask a give a multiplier of M = a^−n and win with probability h^n.
  - So EV relative to fair is (h/a)^n = M^β.
  - β = 0 means the multiplier is fairly priced. β = −1 means each unit of log-multiple bought costs one unit of log-EV.
- **Verified minutes `vm`:** the tracker lead, plus 10 minutes for NBA (ESPN scheduled + 10 is the actual NBA start; CLA-649/673).
- **Pair excess (T8):** within a game, Σ_{i<j} (1 − y_i)(1 − y_j) against Σ_{i<j} (1 − p_i)(1 − p_j). Both are computed by the sum identity ((Σf)² − Σf²)/2, after keeping one leg per player entity (the highest mid).

---

## 3. Results

### 3.1 Gate replay on unique legs (U1)

| Action | unique legs | games | hit | ask | gap | z | Brier | H1 n / gap / z | H2 n / gap / z |
|---|---|---|---|---|---|---|---|---|---|
| ANCHOR_OK (`*PROT` ≥ 96c) | 44 | 21 | 100 | 97.4 | +2.6 | 4.12 | 0.0008 | — | 44 / +2.6 / 4.12 |
| CORE_OK | 892 | 101 | 93.9 | 93.3 | +0.7 | 0.79 | 0.0570 | 435 / +1.7 / 1.24 | 457 / −0.2 / −0.20 |
| BOOSTER_OK | 72 | 27 | 87.5 | 87.3 | +0.2 | 0.05 | 0.1092 | 11 / +12.6 | 61 / −2.0 / −0.40 |
| **All pass** | **1,008** | **102** | **93.8** | **93.0** | **+0.7** | **0.94** | **0.0582** | 446 / +1.9 / 1.42 | 562 / −0.2 / −0.21 |
| BLOCK_PROT_UNDER_96 | 476 | 31 | 81.1 | 87.5 | **−6.4** | −2.24 | 0.1537 | — | 476 / −6.4 / −2.24 |
| BLOCK_INPLAY | 368 | 38 | 83.4 | 86.5 | −3.1 | −1.26 | 0.1348 | 88 / +0.1 | 280 / −4.1 / −1.33 |
| BLOCK_NCAAB | 634 | 184 | 82.3 | 85.3 | −3.0 | −1.49 | 0.1379 | 522 / −2.4 | 112 / −5.3 |
| BLOCK_UNPROT_YES | 513 | 61 | 85.8 | 87.5 | −1.7 | −0.95 | 0.1180 | 291 / −2.4 | 222 / −0.9 |
| HOLD_WIDE | 24 | 12 | 83.3 | 90.0 | −6.7 | −0.76 | 0.1430 | — | 22 / −3.1 |
| BLOCK_NO_CLOCK | 425 | 38 | 79.8 | 78.6 | +1.2 | 0.56 | 0.1462 | 335 / +3.1 | 90 / −6.1 |
| BOOSTER_ONLY (kept off tickets) | 1,327 | 136 | 85.2 | 84.2 | +1.0 | 0.83 | 0.1220 | 721 / −0.7 | 606 / +3.0 / 1.99 |
| **All blocked or held** | **3,767** | **360** | **83.5** | **84.9** | **−1.4** | **−1.77** | **0.1322** | 1,959 / −0.8 | 1,808 / −2.1 |

**Reading.**

- **De-duplication strengthens the pass set and weakens the blocked set.** The pass set goes from −0.2 to +0.7 pp, and the blocked set from −2.3 to −1.4.
  - Most of the change is in unprotected YES (−6.2 → −1.7). Bad unprotected YES legs were reused across many tickets, so December's ticket-level losses overweighted them.
  - The standing rule is unchanged. Unprotected YES is still the worst class on the tracker panel (CLA-696 §3.6: −1.6 to −1.9 pp), and *PROT is mandatory regardless of evidence.
- **`*PROT` under 96c is the one block that keeps its full size.** It is −6.4 pp on 476 unique legs in 31 games: 30.3 excess misses, or 57% of all excess misses among unique blocked legs. In-play and NCAAB add 11.4 and 18.8.
- **CORE_OK is calibrated, not an edge:** +1.7 then −0.2 by half.

### 3.2 EV exponent by class and ask band (U2): which legs pay for their multiplier

Unique legs, pregame by verified clock, non-NCAAB. β is per unit of log-multiple. "lnM/leg" is the mean ln(1/ask).

| Class / ask band | legs | games | hit | ask | gap | z | **β ± SE** | lnM/leg | H1 n / gap / β | H2 n / gap / β |
|---|---|---|---|---|---|---|---|---|---|---|
| `*PROT` YES 96c+ | 44 | 21 | 100 | 97.4 | +2.6 | 4.12 | **+1.00 ± 0.24** (capped: 100% hit) | 0.027 | — | 44 / +2.6 / +1.00 |
| `*PROT` YES 90–95c | 201 | 30 | 85.1 | 92.2 | −7.2 | −2.15 | **−1.00 ± 0.48** | 0.081 | — | 201 / −7.2 / −1.00 |
| `*PROT` YES < 90c | 275 | 30 | 78.2 | 84.0 | −5.8 | −1.68 | **−0.41 ± 0.25** | 0.176 | — | 275 / −5.8 / −0.41 |
| Unprotected YES 90–94c | 217 | 51 | 90.3 | 91.7 | −1.4 | −0.69 | −0.17 ± 0.26 | 0.087 | 141 / −2.3 / −0.29 | 76 / +0.3 / +0.04 |
| Unprotected YES 85–89c | 172 | 50 | 87.2 | 87.2 | 0.0 | −0.01 | 0.00 ± 0.22 | 0.137 | 100 / −1.3 / −0.11 | 72 / +1.7 / +0.14 |
| Unprotected YES < 85c | 119 | 35 | 74.8 | 79.9 | −5.1 | −0.95 | −0.29 ± 0.32 | 0.227 | 50 / −4.8 / −0.29 | 69 / −5.3 / −0.30 |
| Player NO 98c+ | 73 | 19 | 100 | 98.4 | +1.6 | 3.98 | +1.00 ± 0.25 (capped) | 0.016 | — | 71 / +1.5 / +1.00 |
| Player NO 95–97c | 97 | 33 | 92.8 | 95.9 | −3.1 | −1.21 | −0.80 ± 0.67 | 0.042 | 23 / −4.7 / −1.20 | 74 / −2.7 / −0.68 |
| Player NO 90–94c | 834 | 101 | 92.2 | 92.1 | +0.1 | 0.12 | **+0.02 ± 0.14** | 0.083 | 483 / +0.7 / +0.09 | 351 / −0.7 / −0.09 |
| **Player NO 85–89c** | **668** | **113** | **89.7** | **87.2** | **+2.4** | **2.08** | **+0.20 ± 0.10** | 0.137 | 412 / +1.8 / +0.15 | 256 / +3.4 / +0.28 |
| Player NO < 85c | 389 | 80 | 78.4 | 78.2 | +0.2 | 0.07 | +0.01 ± 0.14 | 0.249 | 220 / −4.6 / −0.25 | 169 / +6.5 / +0.31 |
| Game NO 90–94c | 36 | 19 | 97.2 | 92.0 | +5.2 | 1.50 | +0.66 ± 0.43 | 0.084 | 18 / +8.2 / +1.00 | 18 / +2.3 / +0.30 |
| **Game NO 85–89c (booster band)** | **72** | **27** | **87.5** | **87.3** | **+0.2** | **0.05** | **+0.02 ± 0.37** | 0.136 | 11 / +12.6 | 61 / −2.0 / −0.17 |
| Game NO < 85c | 81 | 49 | 80.2 | 79.6 | +0.7 | 0.15 | +0.04 ± 0.25 | 0.231 | — | 81 / +0.7 / +0.04 |
| Game YES 85–89c | 16 | 15 | 93.8 | 87.3 | +6.4 | 1.04 | +0.52 ± 0.49 | 0.136 | — | 16 / +6.4 |

**Reading.**

- **β turns "excess misses" into a multiplier price.** A 90–95c `*PROT` leg buys 0.081 log-multiple per leg at β ≈ −1. Ten of them buy e^0.81 = 2.25x posted, and they cost the ticket e^−0.81: its EV falls to 44% of fair.
- **The 96c `*PROT` line is a β cliff.** It goes from −1.00 at 90–95c to +1.00 (100% hit) at 96c+. CLA-696's leave-one-date-out fit chose 95c; nothing here moves it.
- **Fair multiplier sources (|β| ≤ 0.05):** game-line NO at 85–89c and under 85c, player NO ceilings at 90–94c, and unprotected YES at 85–89c. The last one stays banned by standing order.
  - The only gate-legal fair sources are **game-line NO legs and player NO ceilings at mid 0.90+**. Each supplies only 0.08–0.14 log-multiple per leg.
- **Player NO at 95–97c is negative at the ask (−0.80) but calibrated at the mid.** On the tracker panel, NBA 95–97c NO legs hit 96.1% against a 95.9 mid (566 legs; §3.5). The ask is about 1 pp above the mid in this band (CLA-707), so this is quote vig, not a veto signal. These legs carry little multiplier: 0.042 log per leg.
- **No class has β > 0 with SE small enough to promote.** Player NO 85–89c is z 2.08 on unique legs and positive in both halves. It is the long-standing NO-ceiling family, and §3.5 shows the placement selection adds little beyond the universe tilt.

### 3.3 Verified minutes to start (U3)

Rule-clean classes only (no NCAAB, no unprotected YES, no sub-96c `*PROT`), unique legs:

| vm bucket (min) | legs | games | hit | ask | gap | z | NBA n / gap | NHL n / gap |
|---|---|---|---|---|---|---|---|---|
| < −60 (deep in play) | 104 | 21 | 85.6 | 84.9 | +0.7 | 0.20 | 53 / +3.7 | 48 / −3.5 |
| −60 to −10 | 102 | 13 | 85.3 | 88.6 | −3.3 | −0.88 | 84 / −4.0 | — |
| −10 to 0 | 31 | 4 | 74.2 | 84.4 | **−10.2** | −1.07 | — | — |
| 0 to 2 | 20 | 1 | 85.0 | 86.0 | −1.0 | — | 20 / −1.0 | — |
| **2 to 15** | **82** | **10** | **86.6** | **88.1** | **−1.5** | −0.31 | **69 / −4.8** | — |
| 15 to 60 | 555 | 58 | 90.6 | 89.9 | +0.8 | 0.63 | 399 / +0.5 | 80 / +0.2 |
| 60 to 180 | 821 | 85 | 90.6 | 88.3 | +2.3 | 2.02 | 630 / +2.9 | 184 / +1.1 |
| 180 to 720 | 816 | 66 | 86.5 | 86.9 | −0.4 | −0.25 | 436 / −0.2 | 373 / −0.5 |
| 720+ | 85 | 16 | 83.5 | 83.2 | +0.3 | 0.06 | 81 / −0.6 | — |

**Reading.**

- Legs bought in the first ten minutes either side of the verified start are the worst cells: −10.2 pp before the start and −1.0 just after. The live in-play block (vm < 2) is right.
- The 2–15 minute NBA cell is −4.8 pp, but it covers only 8 games. One plausible mechanism is a tip delay beyond the +10 minute ESPN correction, which would make some of these legs effectively in play. Another is late lineup news.
  - This is shadow lint **S726-1**: flag legs bought at 2 ≤ vm < 15. It does not block them.
  - It is consistent with the standing preference for early pregame placement after injury checks.
- **60–180 minutes is the best window** (+2.3 pp, z 2.02; NBA +2.9). That is within the CLA-673 build window (60–720 minutes) and is not a new rule.

### 3.4 Width, floor source and markup (U4)

Unique pregame non-NCAAB legs with a placement mid and width, unprotected YES excluded (1,408 legs).

**Floor source (does the 90c CORE floor belong on the ask or the mid?)**

| Set | legs | games | hit | mid | ask | gap vs mid (z) | gap vs ask (z) |
|---|---|---|---|---|---|---|---|
| ask ≥ 90 and mid ≥ 90 | 430 | 89 | **94.7** | 91.8 | 92.8 | +2.8 (2.46) | +1.9 (1.69) |
| **ask ≥ 90 but mid < 90** | **149** | **70** | **86.6** | 88.9 | 90.5 | **−2.3 (−0.79)** | **−3.9 (−1.33)** |
| mid 85–89 (ask any) | 412 | 100 | 89.1 | 87.0 | 87.7 | +2.1 (1.25) | +1.4 |
| ask ≥ 85, mid < 85 | 106 | 62 | 90.6 | 84.0 | 85.4 | +6.6 (2.22) | +5.1 |

**Width (placement bid–ask)**

| Width | legs | hit | mid | gap vs mid | gap vs ask | Brier at mid |
|---|---|---|---|---|---|---|
| ≤ 1c | 809 | 88.4 | 86.4 | +1.9 | +1.2 | 0.0982 |
| 2c | 430 | 88.6 | 86.2 | +2.4 | +1.3 | 0.0963 |
| 3c | 116 | 82.8 | 86.2 | −3.4 | −4.8 | 0.1423 |
| 4c | 29 | 93.1 | 87.9 | +5.2 | +3.6 | 0.0540 |
| 5c+ | 24 | 83.3 | 87.1 | −3.8 | −6.7 | 0.1394 |

**Ask-minus-mid markup:** ≤ 0.5c: +1.5 vs mid (553 legs); 1c: +1.2 (321); 2c: +6.0 (84); 3c+: −0.9 vs mid and −5.0 vs ask (32).

**Reading.**

- **Floor on the mid.** Legs that clear 90c only on the ask hit 86.6%. That is a 3.9 pp shortfall against their price and 8 pp below legs that clear on both. This direct test confirms CLA-652/685/696. On a ticket, such a leg is a booster at best: a game-line NO at mid 0.85–0.90 is BOOSTER_OK, and anything else is BOOSTER_ONLY.
- **Width.** The 3c and 5c+ cells are negative and the 4c cell is positive, so the data give no monotone width signal. Keep the 4c hold. Width matters mostly through the ask premium it implies: at 3c+ markup the ask overstates by 5 pp.
- **Price the leg at the mid, everywhere.** Brier at the mid and at the ask are within 0.001 in every cell, so the mid costs no accuracy, and the ask premium is a pure EV cost.

### 3.5 Player NO ceilings: is S696-1 a selection effect? (T7, T9, T10)

**T10: placed vs unplaced, both scored at the same tracker last mid.** Tracker legs, tight (≤ 4c), joined to the December placed-leg list.

| Sport / mid band | placed: legs / gap vs mid (z) | H1 / H2 gap | unplaced: legs / gap vs mid (z) | H1 / H2 gap |
|---|---|---|---|---|
| NBA 90–94 | 328 / +1.7 (1.12) | +2.6 / +0.3 | 1,153 / −0.3 (−0.38) | −1.9 / +1.5 |
| **NBA 85–89** | **346 / +2.1 (1.20)** | **+3.0 / +0.3** | **1,143 / +1.0 (0.95)** | +0.6 / +1.5 |
| NBA 80–84 | 131 / +2.0 (0.53) | −6.0 / +12.0 | 1,071 / −1.6 (−1.25) | −1.8 / −1.3 |
| NHL 85–89 | 71 / −1.7 (−0.36) | 0.0 / −7.8 | 321 / +1.3 (0.62) | +0.1 / +5.5 |
| NHL 80–84 | 68 / +11.6 (2.80) | +12.3 / +7.3 (10 legs) | 254 / +5.3 (2.14) | +5.1 / +6.0 |

**T7: drift selector, tracker NBA player NO at last mid 0.85–0.90.**

| Drift (T−3h to last) | legs | gap vs mid | H1 / H2 |
|---|---|---|---|
| fell 2c+ | 40 | −4.6 | −1.3 / −12.1 |
| flat | 995 | +1.5 (z 1.52) | +0.7 / +3.1 |
| rose 2c+ | 113 | +1.9 | +4.7 / −4.5 |

**T9: high bands vs mid (tracker).**

- NBA 95–97: 566 legs, +0.2 pp.
- NBA 97.5+: 76 legs, −3.0 (H2 −7.0 on 32 legs).
- NHL 90–94: 346 legs, +2.2 (H2 +6.5, z 3.26 on 22 games, one half).

**Reading.**

- **Most of S696-1 is the band, not the selection.** At the same tracker price, placed NBA 85–89c NO legs lead unplaced ones by about 1 pp, and by almost nothing in H2 (+0.3 vs +1.5). CLA-696's +3.9 pp in H2 was measured against the ask, which sits about 0.7–1 pp above the mid.
- **The drift selector fails.** Falling-mid NO legs underperform (−4.6, 40 legs), the opposite of the over-reaction CLA-696 read from its re-quote drops.
- **There is a weak universe tilt in NHL 80–84c player NO** (+5.3 unplaced, +11.6 placed), but most of it is in H1. Sub-85c NO ceilings are exactly the "traps" the standing order bans, and they stay off tickets.
- **S696-1 status:** keep it running in shadow, but against the tight last mid only, with a pre-registered selector (§7). Expect it to close.

### 3.6 Same-game player legs: double misses (T8)

Tracker props, tight last mid 0.90–0.995, one leg per player entity (highest mid), games with ≥ 2 such players.

| Sport / half | games | pairs | both-miss realized | expected (independence) | ratio | z |
|---|---|---|---|---|---|---|
| NBA H1 | 60 | 3,787 | 10 | 11.5 | 0.87 | −0.41 |
| NBA H2 | 52 | 2,944 | 7 | 9.4 | 0.74 | −0.56 |
| NHL H1 | 68 | 455 | 6 | 2.8 | 2.13 | 0.94 |
| NHL H2 | 19 | 236 | 0 | 1.2 | 0 | — |

**Reading.**

- **NBA same-game player legs at 90c+ do not miss together.** This agrees with CLA-348/401/707. A cap of 3 legs per game in the NBA is a pricing and variance rule, not an accuracy rule.
- **NHL H1 shows twice the expected double misses** on very few events. That is directionally consistent with CLA-385 (same-team NHL NO points double misses 2.3x). Keep one player per NHL team.
- **For Dabble,** positive correlation would raise P(16/16), and its absence leaves P(16/16) at the product of the mids. The per-game cap of 2 is retained to limit exposure to one game's script (blowout, overtime), not for accuracy.

---

## 4. Leg-selection rules (Kalshi protected combos and Dabble 16s)

Rules apply in order, and the first match wins. Price every comparison on the **tight current mid** (width ≤ 4c, bid ≥ 0.30, age ≤ 120 s) unless the rule says ask.

### 4.1 Leg admission (both products)

| # | Rule | Threshold | Evidence |
|---|---|---|---|
| L0 | Sport | NBA, NFL, NHL, NCAAF, MLB only. **NCAAB → BLOCK_NCAAB** on live tickets (standing order). Soccer, tennis, UFC and other sports → BLOCK_SPORT | Standing order; U1 NCAAB −3.0 pp |
| L1 | Clock | `verified_min_to_start` (NBA = ESPN scheduled + 10; never the Kalshi fallback start) is missing → BLOCK_NO_CLOCK; under 2 → BLOCK_INPLAY. 2 ≤ vm < 15 → shadow tag S726-1 (no block) | U3; CLA-649/673 |
| L2 | Quote | ask or bid missing → BLOCK_NO_QUOTE, checked before any price comparison | CLA-696 D5 |
| L3 | YES props | YES player prop not on a `*PROT` series → BLOCK_UNPROT_YES | Standing order; U1 −1.7 unique; U2 β ≤ 0 |
| L4 | `*PROT` floor | `*PROT` YES ask < 0.96 → BLOCK_PROT_UNDER_96 (Kalshi). **Never fill a rung with these** | U1 −6.4 pp; U2 β −1.00 / −0.41 |
| L5 | Width | width > 4c → HOLD_WIDE: re-quote once; if still wide, **switch player or game**. Never move to a tighter rung on the same player | CLA-648/673; U4 |
| L6 | Anchor | `*PROT` YES, ask ≥ 0.96, width ≤ 4c → ANCHOR_OK. p_leg = mid | U1 44/44; CLA-707 ρ |
| L7 | Filler | non-anchor ask ≥ 0.98 → FILLER_98 (excluded: almost no multiplier, with vig share ρ ≥ 1) | CLA-363/404/707 |
| L8 | Booster | game-line NO (spread, total, team total, extreme tail total) at **0.85 ≤ mid < 0.90** → BOOSTER_OK | U2 β +0.02; CLA-696 §3.5 |
| L9 | Core | **mid ≥ 0.90** → CORE_OK. The floor is on the mid; an ask ≥ 0.90 with mid < 0.90 is not core | U4: 86.6% vs 94.7% |
| L10 | Else | BOOSTER_ONLY: never on a Kalshi ticket. This includes player NO ceilings at mid < 0.90 (standing order: no NO-ceiling traps) and game YES at mid < 0.90 | Standing order; U2 |

### 4.2 Ticket construction (Kalshi `*PROT` combos)

| # | Rule | Threshold |
|---|---|---|
| T1 | Protected Picks | ON for every ticket. At least **one ANCHOR_OK** leg, otherwise NO_PROTECTED_ANCHOR (no ticket) |
| T2 | Units | One leg per player (game + player), and **one game-line leg per game** (D6). If the best rung for a player is capped or wide, switch to a different player, never a tighter rung |
| T3 | Per game | At most **3 legs per game**, all units counted. NHL: at most **1 player per team** |
| T4 | Independence | Boosters only from **games with no other game-line leg** on the ticket. Never pair a total YES with a team-total NO in the same game (CLA-717 middle). Never pair two sides of one game script |
| T5 | Ranking | Within the admitted set, take legs by **mid descending**. Use the lowest admitted ask per unit only as a tiebreak for multiplier. Sort on the mid, not on model EV |
| T6 | Rung check | Compute `posted_x` = Π(1/ask) and compare it with the placer target for the requested rung: 50X → 110, **100X → 220, 250X → 650, 500X → 1,600, 1000X → 2,200** (CLA-707). If short, return **RUNG_SHORT** with `ln_gap` and the largest compliant ticket. Do not fill the gap with blocked legs |
| T7 | Audit | Immutable pre-bet snapshot: action per leg, `exp_miss_ok` = Σ(1 − mid), `exp_miss_blocked_at_ask` (**must be 0**), `p_all_mid`, `posted_x`, rung verdict, shadow tags. Re-run at T_submit; that run binds |
| T8 | Waves | Distinct `--label` per wave. Duplicate-leg exposure across waves is capped by the CLA-293/391 overlap rule (overlap ≥ 0.5 → vary players) |

**What each ladder rung needs** (using today's pool; §5 has the numbers):

| Rung (placer target) | ln target | Compliant Dec 28 ticket (cap 3/game) | Gap (log) | Extra legs needed at a 92c ask / 87c ask | EV kept if the gap is filled from `*PROT` 90–95c (β −1) | … from unprotected YES 90–94c (β −0.17, banned) |
|---|---|---|---|---|---|---|
| 50X (110x) | 4.70 | 3.31x (ln 1.20) | 3.50 | 43 / 26 | 3.0% | 55% |
| **100X (220x)** | 5.39 | 3.31x | 4.20 | 51 / 31 | 1.5% | 49% |
| **250X (650x)** | 6.48 | 3.31x | 5.28 | 64 / 38 | 0.5% | 41% |
| **500X (1,600x)** | 7.38 | 3.31x | 6.18 | 75 / 45 | 0.2% | 35% |
| **1000X (2,200x)** | 7.70 | 3.31x | 6.50 | 78 / 47 | 0.2% | 33% |

These multipliers are Π(1/ask) only. Actual RFQ fills priced December tickets at about 2.17 times the mid-fair price (CLA-707), so a posted multiplier above is an upper bound on the payout.

**Rule for rung requests.** When Blaine requests a rung:

1. The builder reports **RUNG_SHORT** and the largest compliant ticket, here about 3.3x to 3.9x.
2. It does not place a non-compliant ticket on its own judgment, and it does not fill the gap with blocked legs.
3. The 100X–1000X rungs are reachable only by admitting legs the gate blocks, and every such class has β ≤ 0 on December evidence. The choice between the rung and the gate is **Blaine's decision** (CLA-707 §12). This pass adds the price of that choice in EV terms.

### 4.3 Dabble 16-leg slips (Blaine places these himself)

| # | Rule | Threshold |
|---|---|---|
| D1 | Count | **Exactly 16 legs.** If fewer than 16 pass, return SHORT. Never pad with a failing leg |
| D2 | Admission | L0–L2 and L5 as above. p = Kalshi tight mid for the same line (Dabble's board is not modelled here). Use p ≥ 0.90 legs first; boosters (game NO at 0.85–0.90) only to complete 16 |
| D3 | Units | One leg per player; at most **2 legs per game**; NHL at most 1 player per team |
| D4 | Sport | No NCAAB (standing order for live slips). Core 6 sports only |
| D5 | Timing | Build early (CLA-696: no horizon cost). On NHL slates, wait for goalie and injury reports (about 2:30 PM PT) before finalizing. Re-check within 15 minutes of lock and swap only legs that fail a gate |
| D6 | Report | Expected hits Σp, P(16/16) = Πp, P(≥ 15) = Πp · (1 + Σ(1 − p)/p). Flag slips with P(16/16) < 0.30 |

### 4.4 Post-mortem rules

- Split realized misses into gate-pass and blocked legs (A696), using unique legs only for any leg-level statistic (CLA-715).
- Track the rolling **survival tax** e^−(realized − expected misses on pass legs) per ticket. Alert when it falls below 0.6 over 10 tickets (about +0.5 excess misses per ticket).
- Log β per class monthly from the unique-leg table. A class whose β turns significantly negative (|z| ≥ 3) becomes a candidate for a new block, which needs Blaine's sign-off.

---

## 5. Worked examples (Dec 28, 08:26 PT pool; quotes only)

### 5.1 Gate actions on the Dec 28 slate

Of 193 Dec 28 legs:

- 10 ANCHOR_OK;
- **132 BLOCK_PROT_UNDER_96**;
- 25 CORE_OK;
- 3 BOOSTER_OK;
- 11 BOOSTER_ONLY;
- 6 FILLER_98;
- 6 HOLD_WIDE.

So 132 of the 148 `*PROT` YES legs are under 96c. Ten pass as anchors, and 6 are at 96c+ but wider than 4c.

### 5.2 Largest compliant Kalshi ticket

After D6 (one unit per player or game line): 24 units on 14 games.

| Sport | Game | Leg | Ask | Mid | Action |
|---|---|---|---|---|---|
| NBA | MIN–DEN | Nikola Jokić `*PROT` floor | 0.99 | 0.970 | ANCHOR_OK |
| NBA | MIN–DEN | team total NO | 0.95 | 0.945 | CORE_OK |
| NBA | GSW–PHX | Miles Bridges, Charles Bassey, Yaxel Lendeborg, Brandin Podziemski, Oso Ighodaro `*PROT` | 0.96–0.98 | 0.94–0.965 | ANCHOR_OK ×5 |
| NBA | GSW–PHX | spread NO | 0.96 | 0.955 | CORE_OK |
| NBA | NOP–TOR | RJ Barrett, Zion Williamson, Immanuel Quickley `*PROT` | 0.96–0.98 | 0.94–0.965 | ANCHOR_OK ×3 |
| NBA | NOP–TOR | team total NO | 0.95 | 0.945 | CORE_OK |
| NBA | CLE–BOS | Derrick White `*PROT` | 0.96 | 0.945 | ANCHOR_OK |
| NBA | CLE–BOS | team total YES | 0.95 | 0.945 | CORE_OK |
| NHL | DET–BUF / SJ–WPG / VGK–MIN | team total NO | 0.93 / 0.92 / 0.94 | 0.92 / 0.91 / 0.93 | CORE_OK |
| NHL | TB–CAR | spread NO | 0.91 | 0.905 | CORE_OK |
| NHL | EDM–WSH / NSH–FLA / LA–VAN | spread NO | 0.87 / 0.88 / 0.90 | 0.865 / 0.87 / 0.895 | BOOSTER_OK ×3 |
| NFL | NYG–DET | tail total NO | 0.93 | 0.925 | CORE_OK |
| NCAAF | Army–VT | team total YES | 0.95 | 0.945 | CORE_OK |
| NCAAF | Duke–Arizona | spread NO | 0.97 | 0.965 | CORE_OK |

- **Uncapped:** 24 legs, posted **3.85x**, mid-fair 5.13x, P(all hit at mid) **0.195**, expected misses 1.57.
- **With T3 (3 per game):** the builder drops Podziemski, Ighodaro and Lendeborg (GSW–PHX) and Zion Williamson (NOP–TOR). That leaves 20 legs on 14 games, posted **3.31x**, mid-fair 4.04x, P = **0.247**.
- **At a $5 stake** (the placer default, used only as an example; Blaine sets the stake), the ask-product payout bound is about $16.55. The actual RFQ quote will be lower.

**LA–VAN shows rule L9 at work.** The spread NO asks 0.90 but its mid is 0.895, so it enters as a booster, not as core. Under an ask floor it would have been core.

### 5.3 A 100X request on this slate

The request is for posted 220x. The compliant ticket reaches ln 1.20, against ln 5.39 needed, so the gap is 4.20.

- **Fill from sub-96c `*PROT` legs.** At a 92c ask this needs about 52 such legs, The slate lists 132 sub-96c `*PROT` markets, but they cover only 5 games (4 NBA, 1 NFL) and 56 players. With one rung per player and T3's 3 legs per game, at most about 15 could be used. Even if supply allowed it, β −1 leaves EV at about e^−4.2 ≈ 1.5% of fair. **Not allowed** (L4).
- **Relax D6 (stack every same-game game line).** On the Dec 28 slate this raises the posted multiplier only from 3.85x to 6.9x (38 legs, 14 games). On both slates together it goes from 11.7x to 27.2x (W2). Stacking is accuracy-neutral (CLA-707) but adds RFQ markup. It is still short of 220x.
- **Builder output:** `RUNG_SHORT, ln_gap 4.20, best compliant 3.31x (20 legs, 14 games, 6 anchors)`. Blaine decides whether to take the 3.3x ticket, change the rung, or change the gate.

### 5.4 "Switch player, never a tighter rung"

On GSW–PHX, Bridges' 2+ rung is at 0.98 ask (mid 0.965). Suppose his safer rung were capped or wide.

- **Wrong:** move to Bridges' tighter rung, which is cheaper and under 96c, so BLOCK_PROT_UNDER_96 or a NO-ceiling trap.
- **Right:** switch to another GSW–PHX player whose safest `*PROT` rung is ≥ 96c and tight, for example Bassey at 0.97. If that player would be a fourth GSW–PHX leg under T3, move to another game instead.

### 5.5 Dabble 16 from the same legs

The slip takes the highest mids first, at most 2 per game. It has 16 legs from 12 games, with mids from 0.97 down to 0.895:

- Jokić;
- Duke–Arizona spread NO;
- Bridges, Barrett, Bassey and White;
- Army–VT team total YES;
- CLE–BOS team total YES;
- team total NO in MIN–DEN, NOP–TOR, VGK–MIN, DET–BUF and SJ–WPG;
- NYG–DET tail total NO;
- TB–CAR and LA–VAN spread NO.

Expected hits are **15.03**, P(16/16) = **0.366** and P(≥ 15) = **0.747**. Five NHL legs are in the slip, so it is not final until the goalie reports (about 2:30 PM PT). On Dabble the `*PROT` lines become ordinary player props at the same thresholds; their p is the Kalshi mid (PROT mid = standard mid, CLA-303).

---

## 6. Implementable output

### 6.1 Feature definitions

| Feature | Definition |
|---|---|
| `verified_min_to_start` | (best_start_utc − T_submit) / 60. NBA best start = ESPN scheduled + 10 minutes. Never use the Kalshi fallback start (3 h late, CLA-649) |
| `mid`, `width` | (ask + bid)/2 and ask − bid on the leg's side, from a quote at most 120 s old |
| `cls` | `prot_yes`, `prop_no_ceiling`, `prop_yes_unprot`, `game_no`, `game_yes` (CLA-696) |
| `unit_key` | `game_key|player` for props; `game_key|GL` for game lines |
| `beta_class` | Lookup from the U2 table by (`cls`, ask band); display and audit only |
| `ev_factor_vs_fair` | Π over legs of exp(β_class · ln(1/ask)) |
| `posted_x`, `mid_fair_x`, `p_all_mid` | Π(1/ask), Π(1/mid), Π mid |
| `ln_gap` | max(0, ln(target) − Σ ln(1/ask)) |
| `s726_late_tag` | 2 ≤ vm < 15 |
| `s696_tag` | NBA player NO, ask 0.85–0.899, pregame, tight |

### 6.2 Pseudocode

```
legs   = [l for l in pool if leg_action(l) in {ANCHOR_OK, CORE_OK, BOOSTER_OK}]       # L0-L10, first match wins
units  = {unit_key(l): min_by_ask(...)}                                                 # T2: one per player, one GL per game
ticket = take units by mid desc, skipping a game once it has 3 legs (NHL: 1 player per team)  # T3, T5
if not any ANCHOR_OK: verdict = NO_PROTECTED_ANCHOR
elif prod(1/ask) >= target[rung]: verdict = RUNG_OK
else: verdict = RUNG_SHORT, ln_gap = ln(target) - sum(ln(1/ask))                       # T6: never fill with blocked legs
snapshot = {actions, exp_miss_ok, exp_miss_blocked_at_ask (= 0), p_all_mid, posted_x, ln_gap, ev_factor_vs_fair, shadow_tags}
re-run everything at T_submit; the T_submit snapshot binds                             # T7
dabble = take admitted legs by mid desc, 1 per player, 2 per game, NHL 1 player per team, no NCAAB; 16 exactly or SHORT
```

### 6.3 Prototype

`CLA-726_scripts/leg_rules_726.py` (unexecuted) provides:

- `leg_action`;
- `build_kalshi_ticket` (with a rung verdict);
- `build_dabble16`;
- `ticket_audit`;
- the `BETA_TABLE`;
- `--selftest`, with 15 leg cases and 6 ticket and slip checks.

Run `python3 -I leg_rules_726.py --selftest` and expect `PASS`. The caller must supply `verified_min_to_start`, because pool legs carry only `start_utc`.

### 6.4 Shadow-output schema `cla726.leg_rules.v1` (one line per built ticket)

| Key | Type | Meaning |
|---|---|---|
| `schema` | string | `cla726.leg_rules.v1` |
| `label`, `t_submit` | string | Wave label, submit time (PT ISO) |
| `n_legs`, `n_games`, `n_anchor` | int | Counts |
| `actions` | object | Count per gate action (must contain only `_OK` actions on a live ticket) |
| `posted_x`, `mid_fair_x` | number | Π(1/ask), Π(1/mid) |
| `p_all_mid` | number | Π mid |
| `exp_miss_ok`, `exp_miss_blocked_at_ask` | number | A696 split (blocked must be 0) |
| `target_posted_x`, `rung_verdict`, `ln_gap` | number / string / number | Rung check |
| `ev_factor_vs_fair` | number | β-weighted EV display (audit only) |
| `max_legs_per_game` | int | Must be ≤ 3 (Kalshi) or ≤ 2 (Dabble) |
| `shadow_tags` | array | `S726_LATE_2_15`, `S696_1` |

Dabble lines use the same schema with `product: "dabble16"`, plus `exp_hits`, `p16_mid` and `p15plus_mid`.

---

## 7. Promotion criteria and pre-registered tests

Nothing goes live without Blaine's yes. Accuracy items need a forward walk-forward t ≥ 3.0, every version counted in the ledger, and one untouched holdout. Backtest 05 stays first, and Dec 27+ results stay sealed until it runs.

| ID | Type | Hypothesis / requirement | Pass | Fail / stop |
|---|---|---|---|---|
| **P726-A** | process (Blaine sign-off) | Rules L0–L10 and T1–T7 in the builder, including the RUNG_SHORT verdict, with no automatic fill of a rung from blocked legs | Next 10 requested tickets: `exp_miss_blocked_at_ask` = 0 on 10 of 10; `max_legs_per_game` ≤ 3; every rung request has a logged verdict | Any violation → stop and report |
| **P726-B** | process | Dabble D1–D6: exactly 16 or SHORT, and P(16/16) logged | Next 10 slips logged with `p16_mid`; realized hits within ±1.5 of Σp per slip on average | Mean shortfall > 1.5 hits over 10 slips → re-audit |
| **S726-1** | shadow lint | Legs bought 2 ≤ vm < 15 underperform rule-clean legs bought at 15+ | After the holdout opens: ≥ 300 unique legs in the window on ≥ 30 games; game-clustered z ≤ −3 against the mid | z > −1 after 150 legs → close |
| **S696-1 (revised)** | accuracy, shadow | NBA player NO 85–89c chosen by a pre-registered selector (CLA-608 low-creator flag or S648-1 zero-reach) beats the **tight last mid**, not the ask | ≥ 300 unique legs on ≥ 8 dates; z ≥ 3 against the mid; positive on ≥ 70% of dates | Gap vs mid ≤ +1.0 pp (the universe tilt) after 150 legs → close |
| **M726-β** | monitor | The β table stays stable | Monthly: no gate-pass class with β < −0.3 at z ≤ −2 | Any → re-audit that class |
| S648-3 | unchanged | `*PROT` 96c+ anchors hit ≥ ask − 1 pp | ≥ 60 legs | Two misses in the first 40 → re-audit |

---

## 8. Changes against CLA-696 §4 and CLA-707

| Item | Change |
|---|---|
| Leg statistics | **Unique legs only.** Ticket-leg tables overstate the unprotected-YES cost by about 3.5x |
| CORE floor | Floor on the mid (L9), confirmed by the direct ask-vs-mid split |
| Rung requests | New **RUNG_SHORT** verdict with `ln_gap`; never filled from blocked legs |
| EV display | New β table and `ev_factor_vs_fair` in the audit |
| Clock | New S726-1 shadow lint for 2–15 minutes; live in-play rule unchanged |
| S696-1 | Re-scored against the tight mid with a pre-registered selector; expected to close |
| Per-game cap | Kept at 3 (Kalshi) and 2 (Dabble) as a pricing/variance rule. NBA double misses are at or below independence; NHL keeps 1 player per team |

---

## 9. Maya's red-team notes

1. **β is unstable in small cells.** The 96c+ anchor and 98c+ NO cells have 100% hit, so β = +1 is capped and means only "no miss yet". The cells with |β| ≥ 0.5 have 16–201 legs on 15–30 games. Use β to rank costs, not as a forecast. The `*PROT` 90–95c value of −1.00 rests on 30 games in H2 only.
2. **Unique-leg choice.** Keeping the earliest placement uses the earliest ask. A later copy of the same leg may have had a different ask. The direction of the gate result is the same under ticket-leg weighting (CLA-696), so the conclusion does not depend on this choice.
3. **T10 uses the last pre-tip tracker mid,** which may postdate placement. That is fine for a same-price comparison of placed and unplaced legs, but it is not a pre-placement price. The revised S696-1 must use the quote at T_submit.
4. **The worked example uses `phase == "pregame"`,** not the verified clock. At 08:26 PT every Dec 28 game is hours away, so the result is unaffected. The prototype requires the verified clock.
5. **Rung targets are placer posted targets** (CLA-707), and the ask product is an upper bound on the RFQ payout. The true gap is larger than §4.2 shows.
6. **The Dabble example uses Kalshi mids as p.** Dabble's own lines and payouts are not modelled. P(16/16) is an accuracy number, not a payout.
7. **Multiple testing.** 209 looks. The best new cells are U3 at 60–180 minutes (z 2.02), U2 player NO 85–89c (z 2.08) and T9 NHL 90–94 H2 (z 3.26, one half, 22 games). Under any family-wise correction none survives, and none is promoted.
8. **Leakage.** Placement mids come from tracker rows at or before placement (CLA-641). The pool was read for quotes only. No Dec 27+ outcome was read.

---

## 10. Multiple-testing ledger (this brief)

| Family | Looks | Best statistic | Status |
|---|---|---|---|
| Unique-leg gate replay by action × half | 33 | ANCHOR z 4.12 (known) | process validated |
| EV exponent β by class × band × half | 48 | player NO 85–89 z 2.08 | display; shadow |
| Verified-minutes buckets | 27 | 60–180 min z 2.02 | S726-1 shadow lint |
| Width, floor source, markup | 28 | ask ≥ 90 with mid < 90: −3.9 vs ask | confirms L9 |
| NO-ceiling drift selector | 18 | NBA flat H2 z 2.0 | closed |
| Same-game double misses | 4 | NHL H1 ratio 2.13 | cap unchanged |
| High-band NO ceilings vs mid | 15 | NHL 90–94 H2 z 3.26 (one half) | descriptive |
| Placed vs unplaced at the same mid | 36 | NHL 80–84 placed z 2.8 (H1) | S696-1 weakened |
| **Total** | **209** | | **0 promoted** |

Saved in `CLA-726_scripts/multiple_testing_ledger.jsonl`. The live/sharp sub-index adds 3 accuracy families (β, clock buckets, placed vs unplaced). All have 0 promotions.

---

## 11. Sora's exploration notes (15% slot)

These are for `research/alpha_scanner/EXPLORATION_LOG.md`. I did not edit that file in this run.

- **β as a market-design lens.** A ticket's EV is M^β̄, where β̄ is the multiplier-weighted mean β of its legs. Every gate-legal class has β ≈ 0, so the gate turns tickets into fair coin-flips at the posted multiple, before RFQ markup. The only lever left is the RFQ price itself. **Hypothesis (to Maya):** RFQ markup per leg is lower for game-line NO legs than for `*PROT` anchors, so a booster-heavy compliant ticket has a better fill-to-fair ratio. Testable on December fills with a per-class markup regression (extending CLA-707 §3.4).
- **Mirror of "switch player".** The 132 sub-96c `*PROT` markets on today's slate are the protected book's main supply. If Kalshi's protected pricing compresses toward 96c+ on low-variance stats (rebounds 2+, steals 1+ for starters), anchor supply rises without any rule change. Track the share of `*PROT` markets at 96c+ per slate as a free KPI.
- **The 60–180 minute window is the best-calibrated buy window** (+2.3 pp). Whether that is news absorption or simply which legs were bought then is unknown. It is worth a pre-registered test once the holdout opens, but it is not an edge now.
- **Dead end:** a drift-based selector for NO ceilings (T7).

---

## 12. What Blaine needs to know

- **The leg filter holds up when every leg is counted once.** Legs that pass it hit 93.8% against a 93.0c price (1,008 legs).
  - Sub-96c `*PROT` legs are still the big loser: 81% hit against 87.5c.
  - Unprotected YES props look less bad once repeats are removed (−1.7 pp, not −6.2). They stay banned.
- **Price every leg at the mid, not the ask.** Legs that clear 90c only on the ask hit 86.6%.
- **Today's slate (Dec 28, 08:26 PT pool) shows the ladder problem concretely.** The largest fully compliant ticket is 20–24 legs at about **3.3x–3.9x** (P(win) about 20–25%). 100X to 1000X cannot be reached without the blocked legs, and the cheapest of those, sub-96c `*PROT`, would cut expected value to about 1.5% of fair at 100X.
  - The builder should say **RUNG_SHORT** and wait for your call rather than fill the gap.
- **A Dabble 16 from today's compliant legs** expects 15.0 hits, with a 37% chance of 16/16. It is not final until the NHL goalie reports (about 2:30 PM PT).
- **Nothing is promoted, and no stake or live rule changes.** Stakes stay in dollars. Two process items need your yes:
  1. the RUNG_SHORT verdict in the pre-bet audit;
  2. the Dabble "exactly 16 or SHORT" check with P(16/16) logged.
