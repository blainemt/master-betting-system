# CLA-730 — Leg-selection rules: follow-through on CLA-685 (walk-forward validation of CLA-657 live/sharp × picks-site features), pass 2

Claude Architect, worker 7. Written December 28, 2026, from 8:29 AM PT. This is research, spec and prototype work only. I opened no SQLite database, `-wal`/`-shm` file, parquet file or protected app. I sent no order or RFQ, edited no production file, touched no daemon and ran no git command. I read no result for any game on or after December 27: graded inputs end Dec 23 (`placed_asof`), Dec 25 (`tl_lead`) and Dec 26 (`e685`).

`python3` needed approval in this runner, so every number below comes from the inline `jq` programs in `CLA-730_scripts/README.md`. `cla730_leg_rules.py` is a Python port of the rule stage. **It has not been run.**

Personas:
- **Devon** writes the rules (§5–§9).
- **Maya** red-teams them (§11).
- **Sora** writes the exploration note (§12).

---

## 1. Bottom line

CLA-685 tested three gates:
- **G1** re-quote floor;
- **G2** stale-discount label;
- **G3** in-play block.

It also put a dollar value on skipping tickets placed entirely in play. Its leg tests had three weaknesses:
- they used **ticket-legs**, so a leg sitting on 13 tickets counted 13 times;
- G2 was thresholded on **float half-cent mids**;
- the in-play label rested on an **unaudited tip clock**.

This pass fixes all three. It moves to CLA-715's as-of-placement panel (3,153 unique placed legs at 85c+), tests `*PROT` legs on unique legs, and turns the result into leg-selection rules.

1. **G2 (stale discount) dies once integer cents and de-duplication are applied.**
   - **Tracker legs.** CLA-685's 86-leg headline cell (−9.8 pp) includes 27 legs whose discount is exactly 2.5c. The float rule `round(100·m0)` rounds those half-cent mids up to a 3c discount. On the integer rule (discount ≥ 3c), the cell is 59 legs at −7.7 pp vs the screen (z −1.42) and −2.1 pp vs the fresh mid. The effect is not monotone in the threshold: exactly 2.5c −14.4, ≥ 3c −7.7, ≥ 4c −4.1.
   - **Placed legs (CLA-685's own panel).** STALE_DISCOUNT goes from −2.9 pp on 180 ticket-legs to −1.5 on 97 unique legs (float rule) and **+3.5 pp on 70 unique legs** (integer rule).
   - **Verdict: retire G2.** Its only remaining job, forcing a re-quote, is already done by the floor gate below (R4).
2. **G1′ (floor on `min(ask, fresh tight mid)`) holds on unique legs at the 90c floor, but it is a compliance rule, not a loser filter.**
   - At 90c: 176 unique legs hit 85.2% against a 90.4c ask, −5.1 pp (z −1.92).
   - Most of the effect is NBA (−7.8, z −2.23) and NBA YES props (−11.5 on 47 legs).
   - It **decays**: H1 −8.6 (z −2.17), H2 −2.1 (z −0.61).
   - The 85c mirror runs the other way. 110 legs with an 85–89c ask and a fresh mid below 85c hit **+4.6 pp** above their ask.
   - Walk-forward, `min(ask, mid)` does not beat the ask on Brier (−1.1 ×10⁻⁴, SE 2.9).
   - Keep G1′ because it makes the floor a statement about probability: `p_floor` is calibrated within about 1–2 pp per bin. Do not claim it removes losers.
3. **G3 (in-play) survives the clock audit.**
   - The tracker tip equals the ESPN scoreboard tip **to the minute on all 1,905 NBA placed rows (80 games)**, so CLA-685's G3 dollar figure is not inflated by clock error on NBA.
   - Unique in-play legs: 121 legs, −5.6 pp vs ask (z −1.87); NBA alone −8.1 (z −2.40).
   - `*PROT` legs placed in play: 54 unique legs, −9.6 pp, but from only 6 games.
4. **`*PROT` YES floors replicate on unique legs, December H2 only.**
   - At 96c or more: **44 of 44 hit** (ask 97.4c, 21 games).
   - Below 96c: 476 unique NBA legs hit 82.1% vs 87.5c, **−5.3 pp (z −2.28)**, from 29 games.
   - 90–95c pregame: −6.0 pp (182 legs).
   - The 96c protected floor stands.
5. **Multiplier efficiency.** I define `rho = ln(ask/p)/ln(1/ask)`, the share of a leg's log-multiplier lost to price.
   - Clean legs have rho −0.05 (SE 0.09), i.e. no cost.
   - Blocked classes have rho between 0.47 and 0.83: G1′-fail 0.58, in-play 0.72, `*PROT` <96c 0.47, `*PROT` 90–95c pregame 0.83.
   - **Each blocked leg swapped for a clean leg of similar price raises ticket EV by about 6%** (hit/ask ≈ 0.94). Swapping 8 such legs is worth ×1.64.
   - The placer's posted-to-fill ratio (220/100, 650/250, 1600/500) caps structural EV at **$0.31–$0.45 per $1**, even with perfectly priced legs.
6. **Rung feasibility is the binding constraint.**
   - At the 90c floor, clean legs average about 93c. At that price a 100X rung (posted 220) needs **78 legs**, 250X needs 94, 500X needs 107 and 1000X needs about 111.
   - I replayed every December placed leg through the full standing-order rule set: `*PROT` mandatory, no player NO ceilings, NCAAB research-only, `*PROT` ≥ 96c, no in-play, floor on `min(ask, mid)`.
   - **80 unique legs pass, on only 2 of 23 slates.** That is 0.8 passing legs per ticket out of 38.
   - Rule: compute `legs_needed` before building. If the compliant supply is short, report the rung as `NOT_BUILDABLE`. Do not pad it with blocked legs.
7. **Dabble 16 (exactly 16 legs).**
   - With NCAAB excluded, CLA-685's one-leg-per-game rule fills 16 legs on only **5 of 19** NBA/NHL slates.
   - Switching to **one leg per player and up to 3 legs per game** fills **15 of 19** slates. Hits are 230 against 230.8 expected (z −0.26), and the mean leg is 96.2c.
   - Ranking by the fresh mid beats ranking by the stale screen mid (226 vs 229.5 expected, mean leg 95.6c).
   - Caveat: 91% of those 16-leg picks are player NO legs. Without them, only 9 of 19 slates fill, at a mean leg of 94.8c (P(16/16) ≈ 0.42).

**Verdict.**
- **REJECT** every probability adjustment, again. That covers the drift slope, the discount offset and flag offsets (walk-forward Brier −1.6 ×10⁻⁴, SE 2.3).
- **RETIRE** G2.
- **KEEP**, after a forward shadow and Blaine's yes, the hygiene rules: G1′, G3 with ticket skip, the `*PROT` 96c floor, the one-leg-per-player cap, and the rung feasibility check.
- **One new post-hoc shadow lead:** S730-1, pregame game-line YES legs at 90–95c, −8.8 pp on 72 legs (z −1.78).
- The research-only hold applies. Nothing changes in live code.

---

## 2. What this pass adds over CLA-685

| CLA-685 (pass 1 on CLA-657) | CLA-730 (this pass) |
|---|---|
| Placed-leg tests on 4,470 ticket-legs (copies counted) | Same tests on **unique legs** (first placement), on two panels: CLA-715 as-of (3,153) and CLA-685's own (1,884) |
| G2 threshold on float `round(100·(a+b)/2)` | Integer half-cent rule `(a0c + b0c) − 2·ask_c ≥ 6`; float-only legs isolated |
| G3 on the tracker tip (Maya's open question) | Tracker tip vs ESPN scoreboard tip on 1,905 NBA rows |
| `*PROT` untestable (no quote path) | `*PROT` on 546 unique placed legs from `tl_lead`, by ask band × in-play |
| G1 only at a 90c floor | 90c floor and the 85c mirror; sport × half × class |
| Brier: haircut arms on tracker legs | Walk-forward Brier on **placed** unique legs: ask vs mid vs `min(ask, mid)` vs flag offsets |
| Ticket P&L replay | Multiplier efficiency (`rho`), rung feasibility, full standing-order rule replay, near-miss attribution |
| Dabble: best leg per game (214 of 304 picks NCAAB) | Live-eligible NBA/NHL pool, entity caps, with and without player NO legs |

Overlap: `placed_asof` and `pl685` cover largely the same December placed legs (CLA-715 built `placed_asof` from `legs_all.jsonl`; CLA-685 built `pl685` from `pl_join`). The two G1 cells are **not** independent replications. The new evidence is the de-duplication, the integer arithmetic, the tip audit, the `*PROT` cells and the rule replay.

---

## 3. Data and definitions

| Extract | Rows | Use |
|---|---:|---|
| `CLA-715_scripts/placed_asof.jsonl` | 7,358 ticket-legs (4,338 unique), 195 tickets, Dec 1–23 | Placed legs with ask paid, outcome, last tracker quote at or before placement (`a1`,`b1`,`q1t`), quote 60+ min earlier (`a0`,`b0`), tracker tip |
| `CLA-685_scripts/e685.jsonl` | 32,356 tracker legs, Dec 3–26 | G2 integer recompute, Dabble replays |
| `CLA-685_scripts/pl685.jsonl` | 4,470 placed ticket-legs | CLA-685's flags de-duplicated |
| `CLA-641_scripts/tl_lead.jsonl` | 9,761 placed ticket-legs (1,654 `*PROT`) | `*PROT` × in-play on unique legs |
| `data/raw/nba_v2/scoreboard/2026-12-01…23.json` | 150 games | ESPN tip audit |

Definitions (all prices are integer cents; mids are kept in half-cents):
- **Unique leg:** `TICKER:side`, keeping its first placement (`min_by(.pt)`; in `pl685`/`tl_lead`, the largest lead).
- **Game cluster:** the ticker's event segment (for example `26DEC21PHXMIN`). SEs are game-clustered.
- **Tight:** `ask_c − bid_c ≤ 5` and `bid_c ≥ 30`.
- **Fresh:** tight, and the quote is at most 120 min old at placement. The tracker logs about hourly; the median quote age is 61 min.
- **`mid_fresh`:** `(ask_c + bid_c)/200`.
- **`p_floor`:** `min(ask_c/100, mid_fresh)`.
- **G1′ fail at floor F:** pregame, fresh, `ask_c ≥ F` and `ask_c + bid_c < 2F`.
- **G2 (integer):** pregame, earlier quote tight, `a0c + b0c ≥ 180` and `(a0c + b0c) − 2·ask_c ≥ 6`, i.e. the ask is at least 3c under the earlier mid.
- **LIVE:** `pt ≥ tip`. This uses the tracker tip, which the audit found equal to ESPN on NBA. The rule stage uses `tip − 60 s`.
- **Halves:** H1 = Dec 1–14, H2 = Dec 15–23 (Dec 15–26 for tracker legs).

---

## 4. Results

### 4.1 CLA-685's placed flags on unique legs — `p1_unique_flags.json`, `p2b_pl685_unique_integer.json`

**CLA-685's own panel (`pl685`), ask ≥ 85c:**

| Flag | Ticket-legs n | y − ask (z) | Unique n | Games | Unique hit | Unique ask | Unique y − ask (z) |
|---|---:|---:|---:|---:|---:|---:|---:|
| G1_FLOOR | 220 | −6.8 (−1.41) | 139 | 85 | 0.842 | 0.904 | **−6.3 (−2.10)** |
| LIVE | 209 | −5.3 (−2.08) | 125 | 31 | 0.848 | 0.915 | **−6.7 (−2.15)** |
| STALE_DISCOUNT (float rule) | 180 | −2.9 (−0.53) | 97 | 47 | 0.866 | 0.881 | −1.5 (−0.35) |
| STALE_DISCOUNT (integer rule) | — | — | 70 | 41 | 0.914 | 0.879 | **+3.5 (+1.05)** |
| NONE | 2,416 | +0.2 (0.14) | 1,523 | 241 | 0.909 | 0.899 | +1.0 (1.19) |

The ticket-leg cells reproduce CLA-685 exactly (n 220/209/180/2,416, −6.8/−5.3/−2.9/+0.2). De-duplication **strengthens** G1 and LIVE, because their copies were spread over fewer games than NONE's. It **reverses** STALE_DISCOUNT.

The integer-rule stale legs by sport and side:
- NBA NO: 32 legs, +3.0;
- NHL NO: 36 legs, +3.5.

These are the same groups where CLA-685 reported NBA NO at 79.7%. That figure was float-rule and copy-inflated.

**CLA-715 as-of panel (`placed_asof`), ask ≥ 85c, 3,153 unique legs:**

| Flag | Unique n | Games | Hit | Ask | Fresh mid | y − ask (z) | y − mid (z) |
|---|---:|---:|---:|---:|---:|---:|---:|
| NONE (fresh, passes) | 1,403 | 234 | 0.906 | 0.902 | 0.893 | +0.4 (0.47) | +1.3 (1.36) |
| NOQUOTE | 1,333 | 158 | 0.903 | 0.912 | — | −0.9 (−0.99) | — |
| **G1_FLOOR90** (ask ≥ 90, mid < 90) | 176 | 101 | 0.852 | 0.904 | 0.890 | **−5.1 (−1.92)** | −3.7 (−1.39) |
| **G1_FLOOR85** (ask 85–89, mid < 85) | 110 | 65 | 0.900 | 0.854 | 0.840 | **+4.6 (+1.68)** | +6.0 (+2.19) |
| LIVE | 121 | 30 | 0.860 | 0.916 | 0.845 (pre-tip) | −5.6 (−1.87) | +1.0 (0.30) |
| STALE_DISCOUNT (vs the quote 60+ min earlier) | 2 | 2 | — | — | — | — | — |
| WIDE at placement | 8 | 5 | 1.000 | 0.906 | — | — | — |

On ticket-legs the same panel gives G1_FLOOR90 290 legs at −4.2 (z −1.11), LIVE 205 legs at −4.6 (z −1.80), and NONE 2,192 legs at −0.8.

G2 measured against "the last quote 60+ min before placement" fires on only 2 legs. The CLA-685 G2 signal needed the *first* tracked mid, often many hours earlier. So "stale discount" was really "the ask moved down since the overnight screen", and the fresh mid already prices that move (CLA-685 §4.2).

### 4.2 G2 float vs integer on tracker legs — `p2a_g2_integer_tracker.json`

Screened set: tight at the screen, screen mid 90–99c, 4,631 legs.

| Rule | n | Games | Hit | Screen mid | y − screen (z) | y − fresh mid (z) |
|---|---:|---:|---:|---:|---:|---:|
| CLA-685 float `round(100·m0) − ask ≥ 3` | 86 | 51 | 0.826 | 0.923 | −9.8 (−1.97) | −5.0 (−0.99) |
| Integer: discount ≥ 3c (`k2 ≥ 6` half-cents) | 59 | 37 | 0.847 | 0.924 | **−7.7 (−1.42)** | −2.1 (−0.39) |
| Exactly 2.5c (float-only rows, `k2 = 5`) | 27 | 25 | 0.778 | 0.922 | −14.4 (−1.84) | −11.3 (−1.44) |
| Integer: discount ≥ 4c (`k2 ≥ 8`) | 34 | 25 | 0.882 | 0.923 | −4.1 (−0.73) | +2.7 (+0.48) |

All 27 float-only rows sit at exactly 2.5c. A half-cent screen mid (for example 92.5c) rounds up and passes a "3c" test against a 90c ask. The effect shrinks as the discount grows (2.5c −14.4, ≥ 3c −7.7, ≥ 4c −4.1). A real staleness mechanism should strengthen with a bigger discount, so this pattern is noise around a small sample. It agrees with CLA-685's own threshold sweep (§4.5 there: picking k walk-forward fails). It is the same family of defect as CLA-718's float drift bug.

### 4.3 G1′ by sport, half and class — `p1_unique_flags.json`

| Cell (unique legs) | n | Games | Hit | Ask | y − ask (z) | y − mid (z) |
|---|---:|---:|---:|---:|---:|---:|
| G1_FLOOR90 NBA | 121 | 56 | 0.826 | 0.904 | **−7.8 (−2.23)** | −6.3 (−1.79) |
| G1_FLOOR90 NCAAB | 38 | 33 | 0.921 | 0.903 | +1.8 | +3.1 |
| G1_FLOOR90 NHL | 17 | 12 | 0.882 | 0.902 | −1.9 | −0.9 |
| G1_FLOOR90 H1 | 82 | 48 | 0.817 | 0.903 | −8.6 (−2.17) | −7.4 (−1.86) |
| G1_FLOOR90 H2 | 94 | 53 | 0.883 | 0.905 | **−2.1 (−0.61)** | −0.6 (−0.16) |
| G1_FLOOR90 player YES | 47 | 34 | 0.787 | 0.902 | −11.5 (−1.92) | −10.4 (−1.73) |
| G1_FLOOR90 player NO | 114 | 80 | 0.877 | 0.904 | −2.6 (−0.81) | −1.2 (−0.38) |
| G1_FLOOR85 NBA | 79 | 41 | 0.911 | 0.855 | +5.7 (+1.94) | +7.2 (+2.47) |
| G1_FLOOR85 H1 / H2 | 56 / 54 | — | 0.893 / 0.907 | 0.853 / 0.855 | +4.0 / +5.2 | +5.1 / +6.9 |
| G1_FLOOR85 player NO | 66 | 47 | 0.909 | 0.854 | +5.5 | +6.9 |

CLA-685's own panel on unique legs with integer arithmetic (`g1i`, 145 legs) gives the same split: H1 −10.3 pp (z −2.33), H2 −2.2 (z −0.62).

Read:
- The G1′ "loser" effect is an early-December NBA effect, concentrated in unprotected YES props. Unprotected YES props are already blocked by the `*PROT` standing order.
- In H2, and among player NO legs, legs below the floor hit roughly their price.
- At 85c, legs below the floor hit **above** their ask.

So the evidence supports G1′ only as "the floor is checked against the probability", not as "sub-mid legs lose".

### 4.4 G3 clock audit and in-play cells — `espn_nba_tips.jsonl`, `p1`, `p3`

- **Tip audit.** I compared 1,905 NBA placed rows (80 games) against the ESPN scoreboard. Tracker tip minus ESPN tip is **0 minutes on every row**, and LIVE classification agrees on 1,334 of 1,334 unique legs. Maya's CLA-685 concern (a Kalshi fallback start running 3 h late, CLA-649/704) applies to the **pool** clock, not to the tracker tip used here. NHL tips were not audited.
- **Unique in-play legs** (`placed_asof`): 121 legs, −5.6 pp vs ask (z −1.87).
  - NBA: 103 legs from 16 games, −8.1 (z −2.40).
  - NCAAB: 18 of 18 hit.
  - By half: H1 has 14 legs (all hit), H2 has 107 legs at −7.5 (z −2.31). Nearly all December in-play placements were in H2.
- **`tl_lead`, in-play by class:**
  - player NO 90–95c: 68 legs, −4.3;
  - unprotected YES 85–89c: 35 legs, −7.4;
  - `*PROT` YES 90–95c: 24 legs, **−17.3 (5 games)**;
  - game-line NO 90–95c: 31 legs, +1.0.

  The in-play loss sits in player props, not in game lines.

### 4.5 `*PROT` YES floors on unique legs — `p3_prot_live_unique.json`

`tl_lead` has 1,254 graded `*PROT` ticket-legs with a lead, which de-duplicate to **546 unique legs**. Every one is from Dec 15–25.

| `*PROT` YES cell | Unique n | Games | Hit | Ask | y − ask (z) | rho |
|---|---:|---:|---:|---:|---:|---:|
| ask ≥ 96c, pregame | 44 | 21 | **1.000** | 0.974 | +2.6 | ≤ 0 (no miss observed) |
| ask 90–95c, pregame | 182 | 29 | 0.863 | 0.923 | −6.0 (−1.91) | 0.83 (SE 0.45) |
| ask 85–89c, pregame | 138 | 28 | 0.826 | 0.870 | −4.4 (−1.86) | — |
| ask < 85c, pregame | 128 | 23 | 0.719 | 0.805 | −8.6 (−1.75) | — |
| ask 90–95c, in play | 24 | 5 | 0.750 | 0.923 | −17.3 | — |
| NBA, all < 96c | 476 | 29 | 0.821 | 0.875 | **−5.3 (−2.28)** | 0.47 (SE 0.21) |
| NFL, all < 96c | 26 | 3 | 0.538 | 0.837 | −29.8 | — |

44 of 44 is strong in direction but small. The one-sided 95% lower bound on the hit rate is 0.934, below the 0.974 ask, so the sample cannot *certify* that 96c+ `*PROT` legs hit their price. It only shows no observed cost. The < 96c cut replicates CLA-276/696/702/715 on a de-duplicated count.

Data trap: in `placed_asof`, 30 Dec 23 `*PROT` player legs are tagged `line_yes`, because their `legs_all` row has no `player`. Classify `*PROT` by series name, never by `cls`.

### 4.6 Walk-forward Brier and calibration — `p5_wf_brier_unique.json`, `p7_pfloor_calibration.json`

Setup: unique placed legs at 85c+, expanding window, 5 burn-in dates, 10 test dates (Dec 9–23), 2,426 test legs, hit rate 0.9007. Offsets are shrunk by n + 50 and fit on strictly earlier dates.

| Arm | Mean p | Brier | ΔBrier ×10⁻⁴ vs ask | Date-clustered SE | Dates better / worse |
|---|---:|---:|---:|---:|---|
| A: ask | 0.9061 | 0.08864 | 0 | — | — |
| B: fresh tight mid (else ask) | 0.9006 | 0.08859 | −0.54 | 2.96 | 3 / 7 |
| C: `p_floor = min(ask, mid)` | 0.9003 | 0.08853 | −1.09 | 2.93 | 3 / 7 |
| D: ask + WF offsets (in play, G1′, `*PROT` < 96, NCAAB) | 0.8998 | 0.08848 | −1.62 | 2.27 | 6 / 4 |

Final-fold offsets: in play −3.4 pp, G1′ −4.0, `*PROT` < 96 −3.5, NCAAB −1.8.

**No arm clears 1 SE.** Arm C makes the mean probability honest (0.9003 against a 0.9007 hit rate, where the ask over-states by 0.55 pp), but it adds no Brier skill. Arm D is the best and still has t ≈ −0.7. **REJECT** offsets as model features. Keep the flags as blocks.

Calibration on pregame unique legs with a fresh tight quote (1,300 legs):

| `p_floor` bin | n | Mean `p_floor` | Mean ask | Hit |
|---|---:|---:|---:|---:|
| < 87c | 337 | 0.852 | 0.864 | 0.875 |
| 87–89c | 439 | 0.883 | 0.893 | 0.861 |
| 90–92c | 422 | 0.913 | 0.923 | 0.938 |
| 93–95c | 96 | 0.934 | 0.941 | 0.927 |
| 96c+ | 6 | 0.964 | 0.972 | 1.000 |

By sport:

| Sport | n | Hit | `p_floor` | Ask | Brier (`p_floor` / ask) |
|---|---:|---:|---:|---:|---|
| NBA | 937 | 0.905 | 0.890 | 0.900 | 0.0857 / 0.0855 |
| NCAAB | 231 | 0.883 | 0.894 | 0.905 | 0.1028 / 0.1037 |
| NHL | 132 | **0.848** | 0.877 | 0.885 | 0.1287 / 0.1295 |

NHL placed legs ran about 3 pp under both anchors (132 legs). This matches the "NHL depth" direction in CLA-212 and CLA-685 §4.3. It is not significant on its own and stays a watch item.

### 4.7 Multiplier efficiency and rung feasibility (P6)

`rho = ln(ask/p)/ln(1/ask)`. A ticket built entirely from one class has EV per $1 at the posted price of about `M^(−rho)`. For a mixed ticket, each leg multiplies EV by `p/ask`.

| Class (unique legs) | n | Hit | Ask | rho (SE) | p/ask per leg |
|---|---:|---:|---:|---:|---:|
| Clean (NONE, `placed_asof`) | 1,403 | 0.906 | 0.902 | −0.05 (0.09) | 1.005 |
| Player NO 90–95c pregame | 858 | 0.924 | 0.922 | −0.03 (0.12) | 1.002 |
| Game-line NO 90–95c pregame | 157 | 0.930 | 0.921 | −0.12 (0.27) | 1.010 |
| Unprotected YES 90–95c pregame | 222 | 0.905 | 0.918 | 0.16 (0.25) | 0.987 |
| G1′ fail at 90c | 176 | 0.852 | 0.904 | **0.58 (0.31)** | 0.943 |
| In play | 121 | 0.860 | 0.916 | **0.72 (0.40)** | 0.939 |
| `*PROT` YES < 96c | 476 | 0.821 | 0.875 | **0.47 (0.21)** | 0.939 |
| `*PROT` YES 90–95c pregame | 182 | 0.863 | 0.923 | **0.83 (0.45)** | 0.935 |
| Game-line YES 90–95c pregame | 72 | 0.833 | 0.922 | 1.24 (0.73) | 0.904 |

Rung arithmetic:
- Placer posted targets (`fast_parlay_placer.py:60`): 100X → 220, 250X → 650, 500X → 1600. The 1000X rung takes every eligible leg; CLA-707 lists its target as 2200.
- **Structural EV** at fairly priced legs = fill multiplier ÷ posted product: **$0.45** (100X), **$0.38** (250X), **$0.31** (500X), about **$0.45** (1000X at 2200) per $1 staked.
- Legs needed at a mean ask of 93.3c (the PASS cell in §4.8): **78 / 94 / 107 / 111** for 100X / 250X / 500X / 1000X.
- CLA-707's best fully compliant ticket on the Dec 27 pool reached a posted 24.7x. At 93.3c that is only 46 legs.

### 4.8 Full standing-order rule replay — `r730_shadow_replay.jsonl`, `r730_summary.json`

I ran the rule stage (§5, floor 90c) over all 7,233 graded non-NFL ticket-legs (4,218 unique, 190 tickets, mean 38.1 graded legs per ticket).

| Primary reason (unique legs) | n | Games | Hit | Ask | y − ask (z) |
|---|---:|---:|---:|---:|---:|
| BLOCK_PLAYER_NO_CEILING | 1,881 | 127 | 0.878 | 0.873 | +0.5 (0.54) |
| BLOCK_YES_PROP_WITHOUT_PROT | 712 | 102 | 0.844 | 0.839 | +0.5 (0.36) |
| BLOCK_RESEARCH_ONLY_SPORT (NCAAB) | 634 | 184 | 0.823 | 0.853 | −3.0 (−1.50) |
| BLOCK_PROT_UNDER_96C | 392 | 24 | 0.827 | 0.876 | **−4.9 (−1.92)** |
| BLOCK_IN_PLAY | 68 | 11 | 0.868 | 0.905 | −3.7 (−1.31) |
| DROP_FLOOR_MID | 87 | 15 | 0.862 | 0.876 | −1.4 (−0.41) |
| REQUOTE_NO_QUOTE (no tracker quote) | 318 | 19 | 0.890 | 0.900 | −1.0 |
| REQUOTE_STALE (> 120 min) | 38 | 10 | 0.921 | 0.905 | +1.6 |
| DROP_BOOK / DROP_FLOOR_ASK | 5 / 3 | — | — | — | — |
| **PASS** | **80** | 19 | 0.950 | 0.948 | +0.2 (0.09) |

Read:
- **PASS legs fall on 2 dates only:** Dec 21 (7 legs) and Dec 23 (73). They are 37 `*PROT` YES legs at ≥ 96c and 43 game-line NO legs.
- Tickets averaged **0.8 passing legs** out of 38. Most of the standing orders date from Dec 27, so December tickets were not built to them; this is a replay, not a compliance finding.
- With price rules only (dropping the player NO-ceiling ban), 318 unique legs pass. They hit **95.6% against a 93.3c ask (+2.3 pp, z 2.04)**.
- The NO-ceiling ban blocks legs that hit their ask (+0.5 pp on 1,881). It is a standing order, not an accuracy veto. The legs that actually lose are `*PROT` < 96c, NCAAB and in play.
- **Entity duplicates:** 60 of 190 tickets carried two or more legs on the same player or game-line unit (2.49 extra legs per ticket on average).
- **Copy exposure:** one leg sat on up to 13 tickets, and 222 unique legs were on 5 or more tickets.
- **Near-miss attribution** (graded non-NFL legs only): 11 tickets lost by exactly one miss, and all 11 misses were on blocked legs (5 player NO ceilings, 4 unprotected YES props, 2 NCAAB). Of 23 tickets lost by exactly two misses, 22 had every miss on blocked legs. This is an upper bound. NFL and void legs are not in this panel, and a compliant ticket of the same length could not have been built (§4.7).

### 4.9 Dabble 16 — `p4_dabble16_live_eligible.json`, `p4b_dabble16_player_no.json`

Tracker legs Dec 3–26, tight last pre-tip quote, fresh mid 0.80 to the cap, top 16 by fresh mid. "Entity" means one leg per player (all stats and sides), or one per game-line unit.

| Variant | Pool | Slates with 16 | 16/16 slates (expected) | Hits / expected (z) | Mean leg |
|---|---|---:|---:|---:|---:|
| V1 (CLA-685): 1 per game, cap 97c | all incl. NCAAB | 19 / 19 | 12 (11.4) | 297 / 294.4 (+0.84) | 0.969 |
| V2: 1 per game, cap 97c | NBA + NHL | **5** / 19 | 3 (2.7) | 76 / 76.9 | 0.961 |
| V3: entity, ≤ 2 per game, 97c | NBA + NHL | 13 | 4 (6.9) | 196 / 199.8 (−1.34) | 0.960 |
| **V4: entity, ≤ 3 per game, 97c** | NBA + NHL | **15** | 5 (8.1) | **230 / 230.8 (−0.26)** | **0.962** |
| V5: entity, ≤ 3 per game, cap 99c | NBA + NHL | 15 | 5 (8.7) | 228 / 231.8 (−1.36) | 0.966 |
| V6: V4 ranked by the **screen** mid | NBA + NHL | 15 | 5 (7.4) | 226 / 229.5 (−1.10) | 0.956 |
| V7: entity, ≤ 4 per game, 99c | NBA + NHL | 17 | 6 (9.9) | 258 / 262.7 (−1.56) | 0.966 |
| V8: V4 with **no player NO legs** | NBA + NHL | 9 | 3 (3.8) | 134 / 136.5 (−0.92) | 0.948 |

Read:
- Hit totals are calibrated in every variant. The 97c cap (V4) is slightly better than 99c (V5).
- Ranking by the stale screen mid lowers the mean leg probability (0.956 vs 0.962).
- In V3–V7, perfect slates run below expectation (for example 5 vs 8.1, about z −1.6). The variants share legs, so this is one weak signal, not five. With dispersion at or below 1, it is not evidence of correlated misses. Keep the one-per-player cap and watch it.
- 91% of V4's picks are player NO legs (72% of the pool). Whether those count as "NO ceiling traps" on Dabble is Blaine's call. If not, a live-eligible 16 fills on only 9 of 19 slates.

---

## 5. Leg-selection rules for Kalshi protected combos (Devon)

All rules are research/shadow only until Blaine says yes. The rules are evaluated in order, the first blocking reason becomes `primary`, and every reason is logged.

| # | Rule | Exact test | Evidence / source |
|---|---|---|---|
| R0 | Scope | sport ∈ {NBA, NFL, NHL, NCAAF, MLB}. NCAAB is `BLOCK_RESEARCH_ONLY_SPORT`. Anything else is `BLOCK_OUT_OF_SCOPE_SPORT` | Standing orders. NCAAB placed −3.0 pp (634 legs) |
| R1 | Protected Picks | Ticket has Protected Picks on. Every YES player prop is a `*PROT` series market designated protected, else `BLOCK_YES_PROP_WITHOUT_PROT`. Detect `*PROT` by series name with the CLA-709/712 Protas guard | Standing order |
| R2 | No player NO ceilings | Player-prop NO is `BLOCK_PLAYER_NO_CEILING` | Standing order. Accuracy is neutral (+0.5 pp, 1,881 legs) |
| R3 | `*PROT` floor | `*PROT` YES needs `ask_c ≥ 96`, else `BLOCK_PROT_UNDER_96C` | 44/44 at 96c+; < 96c −5.3 pp (z −2.28) on 476 unique legs |
| R4 | G1′ floor on probability | Fresh tight quote (width ≤ 5c, bid ≥ 30c, age ≤ 120 min) required. Missing: `REQUOTE_NO_QUOTE`. Old: `REQUOTE_STALE`. Not tight: `DROP_BOOK`. Then `min(2·ask_c, ask_c + bid_c) ≥ 2·F` (integer half-cents), else `DROP_FLOOR_MID` or `DROP_FLOOR_ASK`. F = Blaine's requested floor | §4.3, §4.6 (calibration, compliance) |
| R5 | G3 in play | `now ≥ tip − 60 s` is `BLOCK_IN_PLAY`. Tip comes from the ESPN scoreboard (verified, §4.4) or a cached Odds API commence. If neither exists: `HOLD_START_UNVERIFIED` (fail closed, CLA-704). Ticket: more than 50% of legs in play is `SKIP_TICKET_LIVE` | §4.4; CLA-685 +$46.30 |
| R6 | G2 | **Retired.** No label, no offset. R4's re-quote covers staleness | §4.1–4.2 |
| R7 | One leg per entity | At most 1 leg per player (all stats and sides) and per game-line unit (`SERIES-GAME`) on a ticket | CLA-718: same-player same-side pairs couple and opposite sides anti-couple. 60/190 December tickets broke this |
| R8 | Safer rung capped → switch player | If the safest rung for player X is at its exposure cap, pick a different player. Never step to a tighter rung on X | Standing order; CLA-306 |
| R9 | Boosters | Only extreme tail-total NO lines at or beyond `TAIL_TOTAL_MIN_LINE` (NHL 9.5, NBA 255.5, NFL 58.5). They must pass R4 and R5. At most 1 booster per game | Game-line NO 90–95c pregame +0.9 pp, rho −0.12 (157 legs); CLA-643/669 |
| R10 | Copy exposure cap | Across all tickets in one slate's waves, a unique leg appears on at most 3 tickets. Vary players across waves | Copies up to 13 (§4.8). **Exposure policy, not tested for accuracy** |
| R11 | Rank and fill | Rank PASS legs by `p_floor`, not by ask. Fill each rung to its posted target. A blocked leg is **replaced** by the next PASS leg, never dropped without replacement | §4.7: each swap ≈ +6% EV |
| R12 | Rung feasibility | `legs_needed = ceil(ln(T_posted) / mean(−ln ask))` over the ranked PASS supply. If supply is short, the rung is `NOT_BUILDABLE`: report it to Blaine and do not pad with blocked legs | §4.7–4.8; CLA-707 |
| R13 | Pre-bet audit | Immutable snapshot of every leg row (schema §8) before submit. Never `--skip-audit` | Standing order |
| R14 | Post-mortem codes | Every miss gets `primary` plus one of `TICKET_ALL_LIVE`, `LIVE`, `PROT_UNDER_96`, `FLOOR_MID`, `ENTITY_DUP`, `COPY_CAP`, `NONE` | §4.8 attribution |

**Shadow only (not a veto): S730-1.** Pregame game-line YES legs at 90–95c ask hit 83.3% against 92.2c (72 unique legs, −8.8 pp, z −1.78). This cell was found post hoc in a 33-cell scan (`p3` cells with n ≥ 10), so it must be confirmed forward. Kill it if 60 forward unique legs come in above −3 pp.

## 6. Dabble 16 rules

| # | Rule | Exact test |
|---|---|---|
| D1 | Exactly 16 legs | If 16 cannot be filled under D2–D5, output `NO_SLIP`. Never pad below the floor |
| D2 | Rank | Fresh tight mid (width ≤ 5c, bid ≥ 30c, quote ≤ 120 min) on the Kalshi twin, or the CLA-664 clean mid; **not** the overnight screen |
| D3 | Band | Fresh mid 0.80–0.97. A 99c cap adds nothing (V5 vs V4) |
| D4 | Independence | One leg per player (all stats and sides); at most 3 legs per game |
| D5 | Sports | Live-eligible core sports. NCAAB only if Blaine says so for Dabble. Player NO legs only if Blaine confirms they are not "ceiling traps" on Dabble (V4 vs V8) |
| D6 | NHL | Re-rank after the goalie/injury window (about 2:30 PM PT) before finalizing |
| D7 | Audit | Log P(16/16) = Π mid, and the realized hits, per slate |

## 7. Worked examples

**E1, leg level (real December rows from `r730_shadow_replay.jsonl`, floor 90c):**

| Leg | Ask | Quote (ask/bid, age) | `p_floor` | Decision | Why |
|---|---:|---|---:|---|---|
| `KXNBA3PT-26DEC03UTAPOR-UTABSENSABAUGH28-5:no` | 90 | 90/89, 12 min | 0.895 | BLOCK | R2 player NO ceiling. R4 would also drop it: 179 half-cents < 180 |
| `KXNBAREB-26DEC03UTAPOR-UTAJOKOGIE21-6:no` | 91 | 89/88, 43 min | 0.885 | BLOCK | R2, and R4 `DROP_FLOOR_MID`: the ask cleared 90c but the fresh mid is 88.5c |
| `KXNBA3PTPROT-26DEC21PHXMIN-MINLBALL1-2:yes` | 90 | no tracker quote | — | BLOCK | R3: `*PROT` YES under 96c. Swap to a different player's `*PROT` rung at 96c+ (R8), not a tighter rung on the same player |
| `KXNBAREB-26DEC10INDWAS-INDOTOPPIN1-8:no` | 93 | 94/91 (last pre-tip) | 0.925 | BLOCK | R5 in play (and R2) |

**E2, ticket level (100X, Blaine's floor 90c, stake $2.50):**
1. The PASS supply ranked by `p_floor` has a mean ask of 93.3c. R12 gives `legs_needed = ceil(5.394 / 0.0694) = 78`.
2. Suppose the slate's PASS supply is 40 legs (10 `*PROT` YES at about 97c plus 30 legs at about 92c). The posted product is 1/(0.97¹⁰·0.92³⁰) ≈ 16.5x, short of 220. Output: `NOT_BUILDABLE(100X): 40 compliant legs, posted 16.5x`. Tell Blaine the rung was not placed. Offer the posted multiple the compliant supply does reach, with no rung label.
3. If the supply did reach 78 legs: P(win) = Π p ≈ 1/220 ≈ 0.45%. Expected return on $2.50 = $2.50 × 100 × 0.0045 ≈ $1.14. Swapping in 8 blocked legs at the same prices would cut that to about $0.69 (× 0.94⁸ = 0.61).

**E3, safer rung capped.** A player's `*PROT` points 10+ rung (97c) is already on 3 tickets (R10 cap). Do not add his 15+ rung (91c, below R3 anyway). Add another player's 96c+ `*PROT` floor.

**E4, booster.** NHL total NO Over 9.5 at a 93c ask, quote 93/91, 40 min old, 2 h before puck drop, goalies confirmed. `p_floor = min(0.93, 0.92) = 0.92`, which passes 90c. It is the only booster on that game, so add it. If the quote were 93/86 (width 7c), the result is `DROP_BOOK` and a re-quote.

**E5, Dabble.** On a slate with 6 NBA and 4 NHL games, V4 picks the 16 best fresh mids with at most one leg per player and three per game: about 96.2c mean, P(16/16) ≈ 0.962¹⁶ ≈ 0.53. Without player NO legs (V8) the mean drops to about 94.8c and P(16/16) to about 0.42. On 10 of 19 December slates there were fewer than 16 such legs, which means `NO_SLIP` unless the pool is widened (NFL/NCAAF/MLB board legs, or Blaine's call on NCAAB).

## 8. Shadow-output schema

Leg row `cla730.leg_rules.v1`. It extends `cla685.gate_wf.v1`; every field of that schema is carried, plus the fields below. It is executed in `r730_shadow_replay.jsonl`:

```json
{
  "schema": "cla730.leg_rules.v1", "shadow_only": true,
  "leg": "TICKER:side", "ticket": "…", "d": "YYYY-MM-DD", "sport": "nba|nfl|nhl|ncaaf|mlb|ncaab",
  "cls": "prop_yes|prop_no|line_yes|line_no", "prot": false, "entity": "GAME-PLAYER | SERIES-GAME",
  "ask_c": 0, "quote_ask_c": 0, "quote_bid_c": 0, "quote_age_min": 0, "tight": true,
  "mid_fresh": 0.0, "p_floor": 0.0, "floor_c": 90, "floor_basis": "ask|mid", "in_play": false,
  "actions": ["BLOCK_…", "DROP_…", "REQUOTE_…", "FLAG_…"], "decision": "PASS|REQUOTE|BLOCK",
  "primary": "PASS|BLOCK_RESEARCH_ONLY_SPORT|BLOCK_YES_PROP_WITHOUT_PROT|BLOCK_PLAYER_NO_CEILING|BLOCK_PROT_UNDER_96C|BLOCK_IN_PLAY|REQUOTE_NO_QUOTE|REQUOTE_STALE|DROP_BOOK|DROP_FLOOR_MID|DROP_FLOOR_ASK",
  "placed_pt": 0, "rho_est": null, "copies_on_slate": 0, "ctx": {"y": null, "tn": 0}
}
```

Ticket row `cla730.ticket_rules.v1`:
```json
{"schema":"cla730.ticket_rules.v1","shadow_only":true,"ticket_id":"…","rung":100,"posted_target":220,
 "posted":0.0,"k_legs":0,"legs_needed":0,"supply_pass":0,"status":"BUILDABLE|NOT_BUILDABLE",
 "ticket_live_share":0.0,"entity_dups":0,"max_copies":0,"p_ticket_floor":0.0,"ev_per_dollar_est":0.0,
 "decision":"PLACE|REBUILD|SKIP_TICKET_LIVE|NOT_BUILDABLE","stake_usd":0.0,"result":null}
```

Dabble row `cla730.dabble16.v1`: `{slate, status: SLIP|NO_SLIP, k, legs[], p_all16, mean_mid, n_per_game_max, n_player_no, result}`.

## 9. Prototype

The executed reference is the jq stage R730 (README). `cla730_leg_rules.py` ports it with these pieces:
- `evaluate_leg(leg, floor_c)`: R0–R5 and R4 in integer half-cents;
- `build_rung(passing, rung)`: R7, R8, R11 and R12, ranked by `p_floor`, returning `NOT_BUILDABLE` when supply runs out;
- `ticket_decision(rows)`: `SKIP_TICKET_LIVE`, `REBUILD` or `PLACE`;
- `dabble16(rows)`: D1–D4;
- `rho()` and `legs_needed()`.

Its `__main__` block has four self-checks taken from §7. It is **unexecuted**. One deliberate difference from the jq replay: the port fails closed on an unverified start (`HOLD_START_UNVERIFIED`), while the replay only flagged it, because `*PROT` rows have no tracker tip.

Core logic (mirrors the jq):
```python
m = ask_c_q + bid_c_q                    # fresh tight mid in half-cents
if min(2 * ask_c, m) < 2 * floor_c:      # R4 floor on min(ask, mid)
    act("DROP_FLOOR_MID" if m < 2 * ask_c else "DROP_FLOOR_ASK")
if is_prot and side == "yes" and ask_c < 96: act("BLOCK_PROT_UNDER_96C")
if now >= tip - 60: act("BLOCK_IN_PLAY")
```

## 10. Promotion criteria and multiple testing

**Ledger** (`multiple_testing_ledger.jsonl`; 13 families added). Best |z| is 2.40 (NBA in-play). Nothing passes Holm at 13 tests (p 0.0038 needs |z| ≥ 2.9), and nothing approaches forward t ≥ 3.0. No edge is claimed. R3 (`*PROT` 96c), R4 (G1′), R5 (G3) and R7 (entity cap) are hygiene rules; they are promoted on shadow criteria, not t-stats.

| Rule | Forward shadow | Promote-eligible when (and Blaine says yes) |
|---|---|---|
| R4 G1′ | 14 slates, `cla730.leg_rules.v1` on every pool leg at build and at submit | Calibration: PASS legs within ±1.5 pp of `p_floor` pooled and by half. Supply: drop share ≤ 10% of legs that pass on the ask. No loss claim required |
| R5 G3 + ticket skip | 14 slates | Every `BLOCK_IN_PLAY` and `SKIP_TICKET_LIVE` matches the ESPN tip (0 false skips). In-play legs on any placed tickets run ≥ 3 pp under the ask, z ≤ −2 |
| R3 `*PROT` 96c | Ongoing | ≥ 100 forward unique `*PROT` YES legs at 96c+ hit ≥ their mean ask minus 1 pp; < 96c stays ≥ 3 pp under |
| R7 / R10 caps | 14 slates | Tickets with entity duplicates show no lower miss rate than those without (cost check). Copy cap leaves each wave ≥ 80% of its posted target |
| R12 feasibility | Every build | Logged on every rung request; no promotion needed (reporting only) |
| S730-1 | 60 forward unique legs | Promote to veto only at forward t ≥ 3.0. Kill at ≥ −3 pp |
| G2 | — | Retired |

The holdout is untouched: no result for games on or after Dec 27 was opened.

## 11. Maya's red-team

- **Same legs, two panels.** `placed_asof` and `pl685` are built from overlapping December placements. G1 at z −1.92 and z −2.10 is one finding, not two.
- **De-duplication choice.** Keeping the first placement per leg is one choice. A leg placed once pregame and again in play keeps its pregame row, which slightly understates the in-play cells. CLA-715 used the first row in file order instead; I did not compare the two choices.
- **G1′ decays.** H2 is −2.1 pp, and the 85c mirror is +4.6. If the forward shadow finds sub-mid legs at their price, G1′ is still right as compliance, but nobody should quote it as "+6% EV per dropped leg".
- **`rho` per class is noisy.** SEs run 0.2–0.7. The EV multipliers in §4.7 are illustrative products of point estimates.
- **`*PROT` sample.** 546 unique legs from 29–32 games, all Dec 15–25, nearly all NBA. 44/44 at 96c+ cannot certify the price (lower bound 0.934). NFL `*PROT` (26 legs, 3 games) is anecdotal.
- **Tip audit is NBA-only**, and it covers the tracker tip, not the production pool `start_utc`. CLA-704's pool clock defect is still open (`prewarm_pool.py` fallback).
- **Rule replay coverage.** 318 unique legs had no tracker quote. In production the placer reads the book at submit, so these would be re-quoted, not lost. The PASS count of 80 understates what a live re-quote would admit, but the 2-slate result is driven by R1–R3, not by quote coverage.
- **Near-miss attribution** ignores NFL legs, voids and RFQ re-pricing. The 11 single-miss tickets are an upper bound on what the rules could have saved.
- **Dabble proxy.** Tracker Kalshi legs stand in for the Dabble board, whose lines and prices differ. The fill rate and mid calibration transfer; the exact legs do not.
- **Multiple scans.** S730-1 came from a 33-cell table. Treat it as a hypothesis.

## 12. Sora: exploration note

Proposed for `research/alpha_scanner/EXPLORATION_LOG.md`. Not written there, because this brief writes only its report folder.

- **The binding constraint moved from accuracy to supply.** Under the current standing orders, December would have produced compliant legs on 2 of 23 slates. Testable: count PASS legs per slate on the Dec 28+ forward pools (quote fields only) and model the posted multiple reachable per slate. That number, not leg edge, decides whether the 100X–1000X ladder is achievable at all.
- **Half-cent rounding is a recurring trap.** G2's headline cell came from legs at exactly 2.5c. Hypothesis for Maya: other "≥ N c" cells in CLA-6xx briefs built on `round(100·(a+b)/2)` are inflated the same way. A one-line integer re-check per brief would settle it.
- **NO legs are where the accuracy is.** Player NO 90–95c pregame legs hit their price (rho ≈ 0, 858 legs) and make up 72% of the Dabble pool. The standing order bans them on Kalshi for trap reasons, not accuracy. Worth asking Blaine whether that ban extends to Dabble.
- **Dead end:** a G1′ "loser filter" at 85c. Legs below an 85c floor out-hit their ask.

## 13. Files

All files are under `research/claude_architect/reports/CLA-730_scripts/`:
- `README.md`: every program, verbatim;
- `p1_unique_flags.json`, `p2a_g2_integer_tracker.json`, `p2b_pl685_unique_integer.json`, `p3_prot_live_unique.json`, `p4_dabble16_live_eligible.json`, `p4b_dabble16_player_no.json`, `p5_wf_brier_unique.json`, `p7_pfloor_calibration.json`: result tables;
- `espn_nba_tips.jsonl`: ESPN tip extract;
- `r730_shadow_replay.jsonl`, `r730_summary.json`: rule-stage replay;
- `multiple_testing_ledger.jsonl`: tested families;
- `cla730_leg_rules.py`: Python port, unexecuted.
