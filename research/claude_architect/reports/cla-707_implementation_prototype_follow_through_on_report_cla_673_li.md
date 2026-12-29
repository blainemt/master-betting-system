# CLA-707: Implementation prototype — follow-through on CLA-673 (live and sharp-market integration, "Current gaps"), pass 2

Claude Architect, Worker 8. Written Dec 28, 2026, from 07:44 AM PT. This is research, specification and prototype work only. I placed no bets and sent no RFQs. I opened no SQLite database, edited no production code, restarted no daemons and made no commit.

**Holdout.** No result for any game on or after Dec 27, 2026 was opened. The Dec 27–28 pools were read for quotes and clocks only. Every graded panel used here ends on Dec 26.

**Personas.** Devon built the prototype and ran the tests. Maya red-teamed them (§9). Sora wrote the exploration notes (§11).

**Tools.** Every number comes from inline `jq`. `python3` needed approval in this runner, so the Python prototype has not been executed. Its self-test expectations are the jq outputs on real rows (§5.3).

---

## 0. Bottom line

CLA-648 specified the live/sharp leg gate. CLA-673 (pass 1) fixed its clock and its anchor window. CLA-696 replayed the gate on graded tickets and showed that the legs it passes are calibrated.

Three prototypes exist, and none of them has been run. No one had asked what tickets the finished gate can actually build. This pass consolidates the gate into one file and runs it in jq over all 24,577 pool rows. It then measures what the gate does to multipliers, price efficiency and Dabble 16s.

1. **No fully compliant ticket in any of the 88 pools reaches even the placer's 50x rung.**
   - "Compliant" means: verified pregame clock; `*PROT` anchors at 96c+ and tight; core legs at mid 0.90+; boosters at 0.85–0.90 game-line NO; one leg per player or per game line (CLA-696 D6); no NCAAB.
   - The best run (Dec 27, 09:05 PT, 28 games) maxes out at a **posted 24.7x on 59 legs**, or 9.1x under the 26-leg late-slate cap.
   - The placer's posted targets are 110x (50X rung), 220x (100X), 650x (250X), 1,600x (500X) and 2,200x (1000X).
   - **Allowing two game-line legs per game** reaches 110x on 6 of 60 runs and 220x on none.
   - **Dropping D6 altogether** (stacking every same-game game line) reaches 220x on 8 runs, all on the Dec 27 morning slate (126–134 legs), and 650x on none.
   - **So the 250X–1000X rungs cannot be built without legs the gate blocks.** December's tickets were in fact built that way: none of the graded December tickets passed the full gate (CLA-696).
2. **At 96–99c, the mid is the probability and the ask is about 1 pp high.** This test uses 2,689 graded tight last-pre-tip quotes from Dec 3–26 (NBA standard props, NCAAB game legs, NHL points; 757 games).
   - They hit **96.3%** against a **96.3% mid** (z +0.14) and a **97.4% ask** (z −2.76). Brier is 0.03537 at the mid and 0.03551 at the ask.
   - The 90–95c band behaves the same way: 91.7% hit, 91.4 mid, 92.4 ask.
   - This extends CLA-103/273 to single cents and confirms it in both halves of December.
3. **The new feature: vig share ρ = ln(ask/mid) / ln(1/ask).** It is the fraction of a leg's posted log-multiple that is half-spread rather than odds.
   - **Core legs:** median ask 97c, width 1c, median ρ = **0.20**.
   - **`*PROT` anchors,** if their mid is the probability: median ρ = **0.68**, rising from 0.39 at 96c to 1.02 at 98c and 2.03 at 99c. At 98–99c with a 4c width, an anchor costs as much EV as the multiplier it adds, or more.
   - **Whole tickets:** the compliant maximum ticket has a median EV at the ask of **Π(mid/ask) = 0.51**, and EV falls roughly as posted^−0.27.
   - Keeping only legs with ρ ≤ 0.15 gives EV 0.90, but at a posted 4x on 17 legs.
4. **Kalshi RFQ fills pass the quote half-spread through one for one, then add markup.** Sample: 62 December pregame tickets where every leg had a placement mid.
   - log(fill price / Π mid) = 0.441 + **1.03** × (Σ ln ask − Σ ln mid). The SE on the slope is 0.38 (t 2.7 against 0, t 0.07 against 1).
   - The average December fill paid **e^0.774 = 2.17×** the mid-fair price. That is 0.324 from quote vig and 0.450 from RFQ markup.
   - **So at calibrated mids, the expected return was about $0.46 per $1 staked before any edge.**
5. **Same-game game-line stacking does not hurt leg accuracy.** I paired same-game, non-PROT, non-NCAAB graded game-line legs at ask ≥ 0.85 (722 pairs, 39 games).
   - They hit jointly **85.9%** against **78.5%** for the product of asks (game-clustered z +0.98). Both legs missed in 11 pairs, against 9.5 expected under independence.
   - So D6 is a **pricing and variance** rule, not an accuracy rule. Its cost is the multiplier it removes in §0.1.
   - Any benefit from relaxing it depends on RFQ markup per same-game leg. Descriptively that markup is +0.035 log per extra leg in the busiest game, but the estimate is confounded with in-play legs.
6. **Dabble 16s from gate-pass legs:**
   - 28 of 60 runs can fill 16 legs from distinct games, and 32 of 60 when two units per game are allowed.
   - Median expected hits are **15.58 of 16**, with P(all 16) = 0.66 at the mid.
   - Morning NBA+NFL+NHL slates fill easily. Afternoon and NHL-only windows do not, and the builder must say SHORT rather than pad the slip.

**Verdict.** Nothing is promoted, and no live rule loosens. This pass delivers four things:

- the consolidated gate prototype with a full-replay self-test;
- a new pre-bet audit output that states whether the requested rung is reachable under the standing rules, and at what EV;
- three pre-registered shadow tests;
- one decision for Blaine (§12): the ladder rungs and the leg gate are incompatible as written.

The ledger adds about 65 looks with 0 promotions (§10).

---

## 1. What was open after CLA-673 and CLA-696, and what this pass did

| # | Open item | Source | This pass | Verdict |
|---|---|---|---|---|
| O1 | Three unexecuted prototypes (`cla648_gap_live_gate.py`, `cla673_gate_v2_delta.py`, `cla696_gate_replay.py`) with overlapping rules | CLA-648/673/696 | **One consolidated `cla707_gate_v3.py`.** Its jq twin (J1) was run on all 24,577 rows; the self-test replays those counts | Prototype ready to run; counts fixed |
| O2 | "Core legs are not the binding constraint; independence binds" | CLA-696 §3.8 | **Rung feasibility per run** against the placer's posted targets (§3.2) | **The compliant gate cannot reach any ladder rung** |
| O3 | Is p_leg the mid or the ask at 96c+? | CLA-103 (90%+ bands) | **Cent-level calibration at 90–99c, by half, sport and width** (§3.3) | Mid calibrated; ask 1.1 pp high |
| O4 | Combo multiplier efficiency was undefined | Brief | **ρ feature, ticket `ev_at_posted`, RFQ pass-through** (§3.4–3.5) | New audit fields; shadow S707-1 |
| O5 | D6 one-unit-per-game was adopted without an accuracy test | CLA-696 D6 | **Same-game pair joint hit vs product** (§3.6) | Accuracy-neutral; it is a pricing rule |
| O6 | Dabble 16 availability under the gate | CLA-696 §3.7 (horizon only) | **16 distinct-game gate-pass legs per run** (§3.7) | Fills in 28/60 runs |
| O7 | Production clock fix status | CLA-673 D1 | Read `prewarm_pool.py:1143-1174` (read-only) | `start_source` now written; the Kalshi fallback is still only labelled "unreliable", not shifted. The prototype shifts it |

---

## 2. Sources and method

### 2.1 Inputs (read-only)

| Short name | Path under `research/claude_architect/reports/` | Rows | Used for |
|---|---|---|---|
| POOLJ | `CLA-673_scripts/pool_join.jsonl` | 24,577 rows, 88 runs, Dec 26 19:19 → Dec 28 04:31 | Quotes, pool phase, verified minutes to start (`m0`), start source |
| HZ | `CLA-648_scripts/hz648.jsonl` | 8,337 graded tight 90–99c last pre-tip quotes, Dec 3–26 | Cent-level calibration (§3.3) |
| FILLS + PLJ | `CLA-641_scripts/fills_rows.jsonl`, `pl_join.jsonl` | 230 fills; 4,470 placed legs with placement mid | RFQ pass-through (§3.5) |
| TLL | `CLA-641_scripts/tl_lead.jsonl` | 9,761 ticket-legs, Dec 1–25 | Same-game pairs (§3.6) |
| Code | `research/live_snipe/fast_parlay_placer.py:57-80, 474-494`; `prewarm_pool.py:1143-1174` | read only | Posted targets, leg caps, clock source |

The outputs are in `CLA-707_scripts/`. `README.md` lists every program (J1–J8) verbatim.

### 2.2 Method

- **Gate v3 (J1).** CLA-648 L0–L5, plus CLA-673 D1 (verified clock), D3 (re-quote, then switch player), plus CLA-696 D5 (null quote block). The first matching rule wins; the full order is in §5.2.
- **Window (CLA-673 D2).** Ticket construction uses legs at 2–720 verified minutes to start.
- **Units (CLA-696 D6).** A prop's unit is game + player. A game-line leg's unit is game + "GL". A compliant ticket has at most one leg per unit, which enforces both "switch player, never a tighter rung" and "one game line per game".
- **Posted multiple** = Π 1/ask, the placer's `posted_multiplier`. **Fair multiple** = Π 1/mid. **EV at posted** = Π mid/ask.
- **Statistics.**
  - z is clustered by game.
  - Brier is reported for p = mid and p = ask.
  - "Halves" are H1 = Dec 1–16 and H2 = Dec 17–26.
  - The RFQ regression is plain OLS with its SE, plus the H1 subsample. H2 has only 3 tickets.
  - Nothing was fitted on data that is then scored. The calibration and pair tests have no free parameters, and the ρ threshold 0.15 is a reporting cut, not a fitted gate.

---

## 3. Results

### 3.1 Consolidated gate v3 on all pool rows

| Action | Rows | Note |
|---|---|---|
| BLOCK_PROT_UNDER_96 | 13,234 | 54% of all rows: most `*PROT` quotes sit under 96c |
| CORE_OK | 4,387 | |
| BLOCK_INPLAY | 2,672 | Verified clock; this includes CLA-673's 99 rows that v1 leaked |
| HOLD_WIDE | 1,167 | |
| ANCHOR_OK | 931 | |
| BELOW_FLOOR | 918 | |
| BOOSTER_OK | 645 | |
| HOLD_REQUOTE | 623 | |
| BLOCK_NO_QUOTE / NO_CLOCK / SPORT / NCAAB | 0 / 0 / 0 / 0 | The pools already exclude NCAAB and carry a clock source on every row |

OK legs by sport and build window (A = anchors, C = core, B = boosters):

| Sport | late (2–60 min) A / C / B | preferred (60–720) A / C / B | too early (720+) A / C / B |
|---|---|---|---|
| NBA | 119 / 211 / 3 | **761 / 1,257 / 15** | 28 / 988 / 9 |
| NFL | 9 / 119 / 12 | 14 / 459 / 50 | 0 / 732 / 46 |
| NHL | 0 / 30 / 21 | 0 / 206 / **127** | 0 / 67 / 340 |
| NCAAF | — | 0 / 17 / 0 | 0 / 301 / 22 |

This matches CLA-673/696 on the pattern that matters: anchors are an NBA-only resource inside 12 h, and boosters are an NHL resource.

### 3.2 Rung feasibility: what the compliant gate can build

For each run, I built the largest ticket from in-window legs at four levels of relaxation. Sixty runs have at least one OK unit in the window. The placer's posted targets are 110x, 220x, 650x, 1,600x and 2,200x for the 50X–1000X rungs.

| Set | Definition | Posted multiple: median / p90 / max | Fair (mid) max | Runs ≥ 110x | Runs ≥ 220x | Runs ≥ 650x |
|---|---|---|---|---|---|---|
| **S0: compliant** | OK legs, one per unit | **3.1 / 19.7 / 24.7** | 55.5 | **0** | 0 | 0 |
| S0 with the 26-leg cap | lowest 26 asks | max 9.1 | — | 0 | 0 | 0 |
| S1 | S0 + wide legs assumed tight after re-quote | max 34.9 | — | 0 | 0 | 0 |
| S1b | S1 anchors + **≤ 2 game-line legs per game** | 6.5 / 102.1 / 139.0 | 526 | 6 | **0** | 0 |
| S2 | S1 anchors + **all** same-game game lines (no D6) | 8.9 / 265.7 / 336.5 | 1,697 | 9 | **8** | 0 |

The 10 largest runs (all Dec 27 morning, 28 games across NBA, NFL and NHL):

| Run (PT) | S0 legs / posted / fair | S1b legs / posted | S2 legs / posted / fair |
|---|---|---|---|
| 08:05 | 53 / 19.7 / 40.3 | 88 / 102.1 | 126 / 260.0 / 1,158 |
| 08:53 | 56 / 23.2 / 49.1 | 91 / 120.6 | 131 / 306.8 / 1,530 |
| 09:05 | 59 / **24.7** / 55.5 | 92 / 119.2 | 130 / 300.4 / 1,393 |
| 09:22 | 57 / 24.2 / 52.0 | 96 / **139.0** | 134 / **336.5** / 1,697 |
| 11:57 (22 games) | 57 / 15.4 / 34.7 | 82 / 51.3 | 113 / 116.9 / 444 |
| 14:51 (17 games) | 41 / 6.5 / 11.3 | 72 / 20.8 | 93 / 34.6 / 120 |
| 15:54 (11 games) | 31 / 3.8 / 5.7 | 45 / 7.0 | 58 / 9.9 / 19.9 |

**Reading.**

- **The ladder and the gate are incompatible.** At gate-pass prices (anchors 96–99c, core legs about 97c), each leg adds about 1.03–1.10x to the posted multiple. Reaching 110x at the ask needs about 70–150 such legs from independent units. No slate here has them.
- **The posted targets require blocked legs.** Under-96c `*PROT` legs, wide legs and same-game stacks are exactly what the December ladder tickets used. CLA-696 found that every one of those tickets carried a blocked leg, and that the blocked legs cost about 0.69 extra misses per ticket.
- **D6 is the single biggest lever** (S1 → S2 is roughly 10x), and it is the only relaxation whose accuracy cost tests as zero (§3.6). Under-96c `*PROT` (−6 to −7 pp vs ask) and in-play legs remain hard blocks.
- Even S2 reaches 220x only on a 28-game Saturday morning, with 126+ legs. That is about 5x the late-slate cap of 26, and at 51+ legs the RFQ markup roughly doubles (§3.5).
- A 1000X rung would need about a 2,200x posted multiple, which no relaxation short of blocked legs reaches.

### 3.3 At 96–99c the mid is the probability (walk-forward halves, by cent)

Sample: HZ last pre-tip quotes with width ≤ 4c and bid ≥ 0.30, graded, Dec 3–26.

| Ask (c) | n | Games | Hit % | Mean mid % | z vs mid | z vs ask | Brier at mid | Brier at ask |
|---|---|---|---|---|---|---|---|---|
| 90 | 927 | 463 | 90.7 | 89.0 | +1.58 | +0.68 | 0.08447 | 0.08422 |
| 91 | 970 | 506 | 91.3 | 90.0 | +1.43 | +0.36 | 0.07911 | 0.07911 |
| 92 | 977 | 519 | 89.9 | 91.0 | −1.18 | −2.24 | 0.09112 | 0.09152 |
| 93 | 1,040 | 552 | 91.8 | 92.0 | −0.16 | −1.32 | 0.07517 | 0.07519 |
| 94 | 939 | 524 | 93.8 | 92.9 | +1.14 | −0.22 | 0.05807 | 0.05796 |
| 95 | 795 | 471 | 92.6 | 93.9 | −1.44 | −2.56 | 0.06885 | 0.06929 |
| 96 | 704 | 421 | 94.2 | 94.9 | −0.80 | −2.03 | 0.05479 | 0.05518 |
| 97 | 709 | 412 | 97.6 | 95.9 | +2.94 | +1.05 | 0.02376 | 0.02344 |
| 98 | 704 | 436 | 96.4 | 96.8 | −0.57 | −2.24 | 0.03429 | 0.03449 |
| 99 | 572 | 392 | 97.2 | 97.7 | −0.57 | −2.04 | 0.02718 | 0.02751 |
| **96–99 pooled** | **2,689** | **757** | **96.3** | **96.3** | **+0.14** | **−2.76** | **0.03537** | **0.03551** |
| 90–95 pooled | 5,648 | 866 | 91.7 | 91.4 | +0.59 | −1.84 | 0.0764 | 0.07647 |

96–99c by half and sport:

| Cut | n | Games | Hit % | Mid % | Ask % | z vs mid | z vs ask |
|---|---|---|---|---|---|---|---|
| H1 NBA | 455 | 60 | 95.2 | 95.9 | 97.0 | −0.88 | −1.98 |
| H2 NBA | 347 | 51 | 95.7 | 95.9 | 97.1 | −0.22 | −1.23 |
| H1 NCAAB | 1,284 | 433 | 97.0 | 96.3 | 97.6 | +1.13 | −1.16 |
| H2 NCAAB | 566 | 183 | 96.5 | 96.7 | 97.6 | −0.20 | −1.24 |
| NHL (H1 / H2) | 20 / 17 | 18 / 12 | 85.0 / 100 | 94.8 / 95.7 | — | — | — |

By width (96–99c), the mid is within ±1 pp at every width (1c: −0.6; 2c: +0.7; 3c: −0.7; 4c: +0.4). The ask is high at every width, and most at 3–4c (−2.2 and −1.6 pp).

**Reading.**

- The mid has the lower Brier in 6 of 10 cents (the ask in 3, one tie) and in both pooled bands. The ask is too high in both halves and both large sports.
- So **p_leg = tight mid** holds all the way to 99c (CLA-184/273/274 rule). The gap between ask and mid is therefore a real cost on every high-probability leg.
- One cent (97c, z +2.94 vs mid) is the largest of 10 looks. It is not significant after counting the looks, and its neighbours point the other way.
- **Scope.** These are standard props and game legs, **not `*PROT`**. Protected anchors went 109/109 at a 97.5c ask in CLA-696 (22 games). Whether protection lifts the hit rate above the mid is open (S707-2).

### 3.4 Vig share ρ and ticket EV (combo multiplier efficiency)

ρ = ln(ask/mid) / ln(1/ask). A leg multiplies the posted multiple by 1/ask and the ticket's EV by mid/ask.

- ρ = 0: the leg's whole multiplier is fair odds.
- ρ = 1: the leg's EV cost equals its multiplier gain, so it adds nothing of value.

In-window OK legs:

| Class | n | Median ask | Median width | ρ q25 / median / q75 |
|---|---|---|---|---|
| BOOSTER_OK | 228 | 0.89 | 1c | 0.045 / **0.053** / 0.053 |
| CORE_OK | 2,299 | 0.97 | 1c | 0.13 / **0.20** / 0.34 |
| ANCHOR_OK | 903 | 0.97 | 4c | 0.51 / **0.68** / 1.02 |

| Anchor ask | n | Median width | Median ρ (if mid = p) |
|---|---|---|---|
| 96c | 336 | 3c | 0.39 |
| 97c | 204 | 4c | 0.68 |
| 98c | 285 | 4c | **1.02** |
| 99c | 78 | 4c | **2.03** |

Ticket variants: 33 runs with ≥ 20 units, median 48 units, one leg per unit, compliant.

| Variant | Rule per unit | Median posted | Median EV at posted (Π mid/ask) | ln EV / ln posted |
|---|---|---|---|---|
| M | lowest ask | 10.6x | 0.513 | −0.267 |
| A | highest mid | 4.1x | 0.509 | — |
| E | lowest ρ | 10.2x | 0.522 | −0.266 |
| **T** | lowest ρ, keep ρ ≤ 0.15 | 4.0x (17 legs) | **0.897** | **−0.075** |

**Reading.**

- On these quotes, a compliant ticket's EV at the ask falls about as **posted^−0.27**. A 10x compliant ticket keeps about $0.51 per $1 at the posted price before RFQ markup.
- Most of the loss comes from high-ρ legs: anchors at 98–99c and core legs at 99c with 2c widths. Those add about 1% to the multiplier and cost 1–2% of EV.
- **For core and booster legs,** ρ is a pure tie-break. The mid is calibrated (§3.3), so choosing the lower-ρ leg in a unit does not change hit probability, only price. When a unit has several candidates, pick the lowest ρ; a leg with ρ > 1 adds nothing.
- **For anchors,** ρ depends on whether protection lifts the hit rate above the mid. Until S707-2 settles it, ρ is reported but never used to choose anchors.

### 3.5 RFQ fills pass the half-spread through, then add markup

Sample: 62 pregame tickets (59 of them Dec 1–16) where every leg has a placement mid. x = Σ ln ask − Σ ln mid; y = ln(fill P) − Σ ln mid.

| Cut | N | Intercept (markup over ask product) | Slope on x | SE | t vs 0 | t vs 1 | Mean y | Mean x |
|---|---|---|---|---|---|---|---|---|
| All | 62 | 0.441 | **1.027** | 0.377 | 2.72 | 0.07 | 0.774 | 0.324 |
| H1 | 59 | 0.462 | 0.984 | 0.398 | 2.47 | −0.04 | 0.790 | 0.334 |
| Markup (y − x) on ln n | 62 | 0.035 | 0.124 | 0.113 | 1.09 | — | 0.450 | — |

Across all 230 fills, including in-play tickets, the mean log(P / Π ask) by leg count is:

| Legs | Mean log(P / Π ask) | Median fill multiple | Median posted multiple |
|---|---|---|---|
| 2–6 | −0.006 | — | — |
| 7–12 | 0.151 | — | — |
| 13–26 | 0.385 | 111x | 176x |
| 27–50 | 0.577 | 106x | 162x |
| 51+ | 1.020 | 476x | 993x |

A descriptive OLS gives log r = … + 0.21·ln n + 0.035·maxg, where maxg is the number of legs in the ticket's busiest game. It is confounded by in-play legs, which sit mostly in the maxg ≥ 5 tickets.

**Reading.**

- **Makers price off the asks you see, not off the mids.** Every unit of quote vig on the legs appears in the fill price (slope ≈ 1), and an RFQ markup of about 0.45 log comes on top.
- A pregame December ticket paid about **2.2×** its mid-fair price. If the mids are calibrated and the legs independent, the expected return was about $0.46 per $1.
- That is consistent with CLA-696's 2 wins against 7.3 expected at the asks.
- Lower-ρ legs therefore improve the fill directly. That is the mechanism behind shadow S707-1.
- The SE is wide: slopes between 0.3 and 1.8 are not excluded.

### 3.6 Same-game game-line stacking: accuracy cost is zero; pricing cost is likely

Sample: unique graded legs from TLL; non-PROT, non-NCAAB game lines (spread, total, team total, moneyline); ask ≥ 0.85; every pair within a game.

| Cut | Pairs | Games | Joint hit | Π ask | Π of marginal hits | Both missed (expected at the asks) |
|---|---|---|---|---|---|---|
| All | 722 | 39 | **85.9%** | 78.5% | 84.9% | 11 (9.5) |
| H1 | 162 | — | 99.4% | 81.2% | — | — |
| H2 | 560 | — | 82.0% | 77.7% | — | — |
| NBA | 669 | 20 | 86.5% | 78.3% | — | 10 (8.9) |
| NFL | 26 | 3 | 84.6% | 78.5% | — | 0 |
| NHL | 27 | 16 | 70.4% | 83.3% | — | 1 |

The game-clustered z of (joint hit − Π ask) is **+0.98**.

**Reading.**

- Stacked same-game game lines win together at least as often as their prices imply. Positive correlation favours a parlay that needs every leg.
- There is a slight excess of double misses (11 against 9.5), which fits "one bet on game script". But the net effect on ticket survival is not negative.
- NHL is the exception in sign (70% against 83%) on only 16 games, so D6 stays strict on NHL until it is tested there.
- The cost of stacking shows up in the RFQ price (§3.5, +0.035 log per extra leg in the busiest game, confounded) and in variance, not in leg accuracy. Relaxing D6 is the only route to a 100X rung that does not use known-losing legs. It still needs a pricing test, which is why it is shadow S707-3 and not a rule change.

### 3.7 Dabble 16 from gate-pass legs

The Kalshi mid is the probability proxy here. Blaine places Dabble slips himself, and Dabble's own board may differ.

| Rule | Runs with ≥ 16 | Median expected hits (top 16) | Median P(all 16) at mid |
|---|---|---|---|
| one leg per game | 28 / 60 | 15.58 | 0.657 |
| two units per game | 32 / 60 | 15.59 | 0.660 |

The median run has 11 games in the window, and the largest has 28. Under the two-units-per-game rule, the median 16-leg list carries 2 `*PROT` anchors. The rest are the highest-mid game lines on the board.

- A Dabble 16 is easy on full morning slates and impossible from Kalshi gate-pass legs alone on small windows.
- The builder must return **SHORT** and report the count. It must never pad the slip to 16 with blocked legs. Slips stay exactly 16 legs.
- On NHL slates, finalize after the goalie and injury reports (about 2:30 PM PT).

---

## 4. Changes to the live/sharp integration (deltas to CLA-648 §3, CLA-673 §4–5 and CLA-696 §4)

| Input or rule | Evidence | Change |
|---|---|---|
| Gate code | Three overlapping unexecuted prototypes | **One file, `cla707_gate_v3.py`,** with replay counts pinned to J1 (§5.3). Process only |
| Ticket construction | No compliant ticket reaches 110x posted (§3.2) | **New R707:** the pre-bet audit computes the maximum compliant posted multiple. If the requested rung is unreachable, it returns `RUNG_UNREACHABLE_COMPLIANT` with that number, instead of filling the rung with blocked legs |
| p_leg at 96–99c | Mid calibrated, ask +1.1 pp (§3.3) | Unchanged rule (tight mid), now confirmed to 99c |
| Leg choice within a unit | ρ; fills pass vig through (§3.4–3.5) | **Shadow S707-1:** core and booster legs tie-break on lowest ρ; flag ρ > 1 legs as `NO_VALUE`. Anchors are not ρ-ranked |
| D6, one game line per game | Accuracy-neutral (§3.6) | Unchanged for live use. **Shadow S707-3** tests a ≤ 2 per game variant on price |
| Clock | Production writes `start_source` but does not shift the Kalshi fallback (`prewarm_pool.py:1160-1166`) | The prototype applies the −180 min shift (CLA-673 D1). The production change still needs Blaine's yes |
| Dabble 16 | 28/60 runs fill (§3.7) | `dabble16` returns `OK_16` or `SHORT`, never a short slip |

Unchanged:

- sharp steam is a veto only;
- hold a game 20 minutes after an availability change;
- no in-play legs on pregame tickets;
- Protected Picks on every ticket;
- `*PROT` is mandatory on YES props;
- NCAAB is excluded from live tickets.

---

## 5. Implementable output

### 5.1 Feature definitions (new in v3)

| Feature | Definition |
|---|---|
| `rho` | ln(ask/mid) / ln(1/ask), for 0 < mid ≤ ask < 1. Else null |
| `rho_efficient` | `rho` ≤ 0.15 |
| `indep_unit` | `game_key|player_token` for props (ticker field 3); `game_key|GL` for game lines |
| `build_window` | `in_play` (< 2 min), `late` (2–60), `preferred` (60–720), `too_early` (> 720), on verified minutes |
| `posted_mult` | Π 1/ask over the OK legs of a ticket (same as `fast_parlay_placer.posted_multiplier`) |
| `fair_mult_mid` | Π 1/mid. Its inverse `p_win_mid` is the ticket's win probability if the mids are calibrated and the legs independent |
| `ev_at_posted` | Π mid/ask |
| `fill_mult_est`, `ev_at_fill_est` | posted × e^−0.45 and fill / fair. Descriptive (§3.5); never a gate |
| `rungs_reachable_posted` | For 50X…1000X, whether posted ≥ the placer target (110/220/650/1,600/2,200) |
| `max_compliant_posted` | Posted multiple of `max_compliant_ticket(run, mode="multiplier")` |

### 5.2 Pseudocode (leg, then ticket; the T_submit run binds)

```
leg_action(leg, verified_min, requotes):
  sport not core-6                      -> BLOCK_SPORT
  sport == NCAAB                        -> BLOCK_NCAAB
  ask or bid null                       -> BLOCK_NO_QUOTE          (D5, before any comparison)
  verified_min null                     -> BLOCK_NO_CLOCK
  verified_min < 2 or any live key      -> BLOCK_INPLAY            (D1)
  *PROT: ask < .96 -> BLOCK_PROT_UNDER_96; bid < .30 -> BLOCK_ONE_SIDED;
         width > 4c -> HOLD_REQUOTE (requotes < 2) else SWITCH_PLAYER   (D3); else ANCHOR_OK
  unprotected YES prop                  -> BLOCK_UNPROT_YES
  player NO ceiling                     -> BLOCK_PROP_NO_CEILING
  bid < .30 -> BLOCK_ONE_SIDED; width > 4c -> HOLD_WIDE
  mid >= .90 -> CORE_OK; game-line NO and mid >= .85 -> BOOSTER_OK; else BELOW_FLOOR

ticket_audit(legs, requested_rung):
  ok = legs with action in {ANCHOR_OK, CORE_OK, BOOSTER_OK} and window in {late, preferred}
  units = group ok by indep_unit; any unit with > 1 leg -> BLOCK_DUP_UNIT          (D6)
  verdict = BLOCK if any leg not ok; NO_ANCHOR_YET_REBUILD_INSIDE_720 / NO_PROTECTED_ANCHOR_PASSES if no anchor; else PASS
  report posted, fair, ev_at_posted, fill_mult_est, ev_at_fill_est, exp_miss_ok, exp_miss_blocked_at_ask
  max_c = max_compliant_ticket(pool).posted_mult
  if posted target(requested_rung) > max_c: report RUNG_UNREACHABLE_COMPLIANT(max_c)   (R707; do not fill with blocked legs)
  shadow: within each unit, prefer the lowest-rho CORE/BOOSTER candidate; tag rho > 1 legs NO_VALUE     (S707-1)

dabble16(pool): highest mid first, one leg per unit, <= 1 (or 2) per game; return OK_16 or SHORT(n)
```

### 5.3 Prototype and unit tests

`CLA-707_scripts/cla707_gate_v3.py` uses pure functions with no network or database access. It has these entry points:

| Entry point | What it does |
|---|---|
| `leg_action`, `shadow_leg` | Leg gate and the leg shadow row |
| `verified_start` | Clock: Odds API, then ESPN + 10 (NBA), then Kalshi − 180, flagged |
| `select_units` | One leg per unit, in `multiplier`, `accuracy` or `efficiency` mode |
| `ticket_audit` | Ticket-level audit |
| `max_compliant_ticket` | Largest compliant ticket from a pool run |
| `dabble16` | Accuracy-first 16-leg list |
| `legs_from_pool` | Reads `data/prewarm_pool/*.json` or the rung files |
| `legs_from_pool_join` | Reads the CLA-673 extract |
| `--ticket-out` | Writes per-run feasibility under all three modes, plus a Dabble line |

**It has not been executed.** Run `python3 -I cla707_gate_v3.py --selftest` and expect `PASS`. The self-test covers:

- 8 golden leg cases, one per action. Each is a real pool row whose expected action is the J1 jq output.
- D5 (null quote), the core-6 scope, NCAAB, the `is_live` alias, D3 switch-player after two re-quotes, and the Kalshi −180 shift.
- The ρ value (ask 0.97, bid 0.96 → 0.1696) and its domain guards.
- Ticket PASS and its posted multiple; D6 duplicate-unit block; accuracy vs multiplier selection; D2 too-early status; 50X unreachable; Dabble SHORT.
- A **full replay of all 24,577 rows** against the J1 action counts.

The input sanity checks are in the README: 0 null clocks, 0 width mismatches and 0 null quotes. So the Python port should match jq exactly. A failure means a port bug, not a data difference.

---

## 6. Shadow-output schemas (who reads what)

**`cla707.gap_live.v3`, one line per leg.** This is CLA-673's v2 plus the fields below. The parlay builder and the pre-bet audit read it; the Dabble builder reads it through `dabble16`.

| Key | Type | Meaning |
|---|---|---|
| `schema` | string | `cla707.gap_live.v3` |
| `run`, `ticker`, `side`, `sport`, `leg_type`, `prot` | | Identity |
| `ask`, `bid`, `width`, `mid` | number/null | Quote at the gate run |
| `start_source`, `start_shifted` | string, bool | Clock provenance (D1) |
| `pool_min_to_start`, `verified_min_to_start`, `clock_disagree_min` | number/null | Clock audit |
| `build_window` | string | §5.1 |
| `game_key`, `indep_unit` | string | D6 unit |
| `action` | string | §5.2 |
| `rho`, `rho_efficient` | number/null, bool | §3.4 (shadow) |
| `anchor_requotes` | int | D3 counter |

**`cla707.ticket_audit.v1`, one line per candidate ticket or per run.** The pre-bet audit writes it into the immutable snapshot, and the post-mortem reads it.

| Key | Type | Meaning |
|---|---|---|
| `n_legs`, `n_ok`, `n_anchor`, `n_units`, `n_blocked`, `dup_units`, `first_block` | | Composition |
| `posted_mult`, `fair_mult_mid`, `p_win_mid` | number | Multiples and the calibrated win probability |
| `ev_at_posted`, `fill_mult_est`, `ev_at_fill_est` | number | Price efficiency (descriptive) |
| `exp_miss_ok`, `exp_miss_blocked_at_ask` | number | CLA-696 A696 split (the blocked part must be 0 live) |
| `rungs_reachable_posted` | object | 50X…1000X → bool |
| `over_late_slate_cap` | bool | More than 26 OK legs |
| `ticket_anchor_status`, `ticket_verdict` | string | §5.2 |
| `protected_picks_required` | bool | Always true |
| `mode` (feasibility rows) | string | `multiplier`, `accuracy` or `efficiency` |

**`cla707.dabble16.v1`, one line per run.** Fields: `status` (`OK_16` or `SHORT`), `n`, `legs`, `exp_hits`, `p_all_mid`, `per_game_cap` and an NHL timing note.

---

## 7. Promotion criteria and pre-registered tests

Nothing here goes live without Blaine's yes. Accuracy and edge items need:

- a forward walk-forward t ≥ 3.0;
- every version counted in the ledger;
- one untouched holdout.

Backtest 05 stays first, and the Dec 27+ results stay sealed until it runs.

| ID | Type | Requirement | Pass rule | Fail / stop |
|---|---|---|---|---|
| **P707-G** | process (Blaine sign-off) | One consolidated gate | `--selftest` prints PASS, including the full replay. On the next 10 requested tickets, the audit's leg actions match the jq twin on 100% of legs | Any mismatch → stop and report |
| **R707** | process (Blaine sign-off; changes what gets built) | Report rung reachability honestly | Every requested ticket's snapshot carries `max_compliant_posted` and `rungs_reachable_posted`. When the rung is unreachable, no blocked leg is added to reach it, and Blaine is told the maximum | Any ticket placed with `exp_miss_blocked_at_ask` > 0 without Blaine's explicit override → stop |
| **S707-1** | pricing, shadow | Lower Σ quote vig gives a proportionally better RFQ fill | ≥ 100 new pregame tickets with placement mids on ≥ 10 dates. Slope of log(P/Π mid) on Σ ln(ask/mid) ≥ 0.5 with t ≥ 3 against 0, **and** the ρ-chosen legs stay calibrated (hit − mid within ±1 pp, z > −2) | Slope CI upper bound < 0.3 after 100 tickets → close (vig is not passed through; ρ is irrelevant) |
| **S707-2** | accuracy, shadow | Tight 96c+ `*PROT` anchors hit above their mid (protection value) | After the holdout opens: ≥ 300 unique anchors on ≥ 15 dates; game-clustered z ≥ 3 vs mid; positive in ≥ 4 of 5 chronological blocks | z < 1 after 150 anchors → close; anchors are then priced like standard props, and the anchor ρ in §3.4 applies |
| **S707-3** | pricing + accuracy, shadow | D6′: allow ≤ 2 game-line legs per game (not NHL) | (a) Same-game pair joint hit ≥ Π mid on ≥ 60 new games (z ≥ 0); (b) the per-same-game-leg RFQ markup coefficient on pregame, live-free tickets has a CI upper bound < 0.02 log | Either fails → D6 stays |
| M707-1 | monitor | 96–99c tight non-PROT legs stay calibrated to the mid | Rolling 500 legs: hit − mid within ±1 pp | Outside ±1.5 pp on two windows → re-audit p_leg |
| S648-3, S696-1 | unchanged | — | — | — |

---

## 8. Impact by leg class and ticket type

| Class | What changes | Why it matters for winning the leg |
|---|---|---|
| **Protected star floors (`*PROT` YES)** | Unchanged gate (96c+, tight, re-quote then switch player). New: ρ reported; not used for selection until S707-2 | Anchors are the most accurate legs, and possibly worth more than their mid. They are also the least efficient multiplier: at 98–99c with a 4c width they add about 1% to the multiplier |
| **Right-tail breakouts** | None; the pools carry no right-tail props | p_leg = tight mid holds to 99c (§3.3) |
| **Independent extreme tail-total/spread boosters** | BOOSTER_OK has the lowest ρ (0.05): the best multiplier per unit of vig. NHL supplies 127 in the preferred window | Boosters are the most efficient compliant multiplier source. One per game (D6) |
| **Dabble 16** | `dabble16` returns `OK_16` or `SHORT`; 28/60 runs fill. Median expected hits 15.58 | Never pad with blocked legs; slips stay exactly 16. NHL waits for goalies |
| **Combo multiplier efficiency** | New `ev_at_posted` and `fill_mult_est`. Compliant EV ≈ posted^−0.27 at the ask; fills pass vig through 1:1 | Explains why big December tickets returned about $0.46 per $1 before edge. Bigger compliant multiples need more independent units, not more legs per unit |
| **Pre-bet / post-mortem audit** | R707 reachability, ρ, the EV fields and the replay-pinned actions go into the immutable snapshot | Blaine sees up front whether a rung can be built honestly |

Stakes stay in dollars. No stake recommendation changes.

---

## 9. Maya's red-team notes

1. **Feasibility uses quotes, not fills.** "Posted" is Π 1/ask, which is what the placer targets. Fills come in below posted on big tickets (§3.5), so the true gap to a 100X *fill* is wider than §3.2 shows. The conclusion is not sensitive to this: every compliant ticket is short by more than 4x.
2. **Pool coverage.** The pools carry `*PROT` props for NBA and NFL only, and game lines for the rest. Standard (non-PROT) props are not pooled, so S0 is a lower bound only if Blaine wanted unprotected props, which the standing orders forbid. NHL and MLB anchors do not exist in the pools (CLA-673).
3. **The 88 runs are 2.4 days.** One Saturday-morning slate dominates the upper tail. On a 15-game weekday NBA slate, expect the S0 maximum to be about 5–8x posted (the 14:00–15:00 rows).
4. **Calibration sample (§3.3).** It is mostly NBA standard props and NCAAB game legs. NHL has only 37 legs at 96c+. Brier differences are small (0.00014 pooled) but consistent in sign. The single-cent table has 10 looks; the 97c cell (z +2.94) is the maximum of 10 and is not used.
5. **RFQ regression (§3.5).**
   - 62 tickets on 8 dates, 29 of them on Dec 3. The slope's t vs 0 is 2.7, below the bar.
   - The independence assumption behind "EV $0.46" ignores same-game correlation, which §3.6 says is positive and so raises the joint hit.
   - Placement mids come from tracker rows at or before placement (CLA-641 construction), so there is no look-ahead.
6. **Same-game pairs (§3.6).**
   - Pairs overlap heavily: 669 NBA pairs come from 20 games. Game clustering handles this, but the effective n is the 39 games.
   - H1 at 99.4% looks too good; it is 162 pairs from very few games.
   - These are *placed* legs, so the selection rule is unknown (the same caveat as S696-1). A universe test on tracker game lines is part of S707-3.
7. **ρ for anchors is model-dependent.** If protection voids or refunds some misses, the right anchor p is above the mid and anchor ρ is overstated. That is why ρ is not used to choose anchors.
8. **The prototype has not been executed.** Its logic was desk-checked against J1 rule by rule. The README sanity checks (no null clocks, widths equal to ask − bid) mean the replay should match exactly.
9. **Leakage.** Pool quotes and clocks are pre-decision. Graded panels end Dec 26. No Dec 27+ result was read.

---

## 10. Multiple-testing ledger (this brief)

| Family | Looks | Best statistic | Status |
|---|---|---|---|
| Gate v3 action counts, OK by sport × window | 2 | descriptive | process P707-G |
| Rung feasibility (S0, S0-cap, S1, S1b, S2 × 5 targets) | ~20 | descriptive | process R707 |
| High-price calibration (10 cents, 2 bands, 6 half × sport, 4 widths) | 22 | z +2.94 (97c, max of 10) | rule confirmed; monitor M707-1 |
| Vig share (3 classes, 4 anchor cents, 4 ticket variants) | 11 | descriptive | shadow S707-1 |
| RFQ pass-through (all, H1, ln n) | 3 | t 2.72 | shadow S707-1 |
| Same-game pairs (all, 2 halves, 3 sports) | 6 | z +0.98 | shadow S707-3 |
| Dabble 16 availability (2 rules) | 2 | descriptive | process |
| **Total** | **about 66** | | **0 promoted** |

Running total for the live/sharp sub-index: CLA-648 added 10 families, CLA-673 1 and CLA-696 4. This brief adds 3: high-price calibration (confirmatory), RFQ vig pass-through and same-game pair accuracy. Every accuracy family so far has 0 promotions.

---

## 11. Sora's exploration notes (15% slot)

These are for `research/alpha_scanner/EXPLORATION_LOG.md`; I did not edit that file in this run.

- **Options mirror.** A 97c leg is a deep in-the-money binary. Its "price" is almost all intrinsic value, so a 1c half-spread is a large share of its extrinsic value (the 3c of risk). ρ is exactly the bid-ask-to-extrinsic ratio that options desks use to avoid trading deep-ITM strikes. **Hypothesis:** for a fixed target multiple, tickets assembled from fewer 85–92c tight legs beat tickets assembled from many 97–99c legs on realized return, at equal calibration. To Maya. It needs S707-1's forward fills.
- **Vig compounding.** EV ≈ posted^−ρ̄. A ladder that doubles its posted multiple by adding high-ρ legs loses a fixed fraction of EV per doubling (about 17% at ρ̄ 0.27). A KPI for the org-chart reviews: report **ρ̄ per ticket**, with a target of ≤ 0.15.
- **Correlation is the parlay buyer's friend.** Same-game game lines hit together more than their product (§3.6). Makers know this and charge for it in the RFQ, so the edge, if any, sits in the gap between their correlation charge and the true joint hit. **Testable:** for pregame live-free tickets, regress fill markup on the count of same-game game-line pairs. If the charge is below the joint-hit lift (+7 pp per pair here), D6′ has positive value.
- **Dead end:** using ρ to pick anchors before S707-2. If protection adds value, ρ points the wrong way on exactly the most accurate legs.

---

## 12. What Blaine needs to know

- **The ladder rungs and the betting rules cannot both hold.** Take only legs that pass every standing rule: protected anchors at 96c+, core legs at 90%+, one leg per player or per game line, verified pregame, and no college basketball.
  - On the Dec 26–28 pools, the biggest ticket possible was a posted **24.7x** (59 legs, Saturday morning), or 9x within the 26-leg cap.
  - The placer's 100X rung needs a posted 220x. Its 250X–1000X rungs need 650x–2,200x.
  - Those rungs can only be filled with legs the gate blocks: under-96c protected props, wide quotes, in-play legs, or stacks of game lines from the same game.
  - December's ladder tickets were built that way, and the blocked legs are where they lost (CLA-696).
- **Proposed process (needs your yes):** when you request a rung, the pre-bet audit tells you the biggest compliant multiple available on that slate instead of padding the ticket. You then choose the smaller compliant ticket, or explicitly override.
- **Half the spread is a real cost on 97–99c legs.** At 96–99c, legs hit at the mid (96.3%), not the ask (97.4%). Kalshi's RFQ fills charge that spread in full, then price the ticket about 1.6× above the ask product on top. A typical December ticket returned about $0.46 per $1 before any edge.
  - Tighter quotes help directly. The new audit fields show this per ticket.
- **Stacking two game lines from the same game did not hurt accuracy** on December data. It is the only route to bigger compliant multiples, but it may cost price. It stays a shadow test.
- **Dabble 16s:** full morning slates easily fill 16 high-accuracy legs, with about 15.6 expected hits. Small windows cannot, and the builder will say so rather than shorten the slip.
- Nothing promoted, no live code touched, no stake changes. Stakes stay in dollars.
