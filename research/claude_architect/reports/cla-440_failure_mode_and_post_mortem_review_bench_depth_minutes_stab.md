# CLA-440: Failure-mode and post-mortem review, bench-depth minutes stability (catalog NCAAB-03)

Claude Architect Worker 4, December 27, 2026 (22:18 to about 22:50 PT). Research only. No bet, RFQ, database, production file, daemon or commit was touched. No result for a game dated December 27 or later was opened: the ticket table ends at the December 26 slate.

`python3 -c` was refused at the start of the session. Every number below comes from single-line `jq` programs run on other reports' extracts. The bodies are saved in `CLA-440_scripts/README.md`. The Python in section 8 is a specification and **has never been executed**.

Personas: Devon proposed the eight rules in section 4. Maya red-teamed them against the known `*PROT` under-96¢ cost, leg reuse and single-ticket P&L (sections 4.3, 5.3 and 5.4).

---

## 0. Verdict

1. **No bench-depth or minutes-stability rule would have rescued a meaningful number of placed tickets.** Across 244 NBA-bearing tickets (December 3–26, $589.70 staked, 4 clean, 18 with at most one miss), the union of seven topic rules flags 207 tickets and drops 328 missed ticket-legs. It also drops 1,615 winning ticket-legs. It would have turned 7 losing tickets clean. One of those carries no asks, which leaves 6 priced rescues, five of them on December 25.
2. **Every priced rescue but one sits inside the existing `*PROT` YES under-96¢ rule (C2).** The four deep-rotation rescues all turn on one leg: Giannis Antetokounmpo's Protected 8+ rebounds at 90¢ on December 25, copied into 10 tickets. The big bench-role rescue is a Protected points leg at under 96¢ on a $1.50 ticket that would have paid $143. Outside C2, the topic adds one $1.05 ticket worth $13.25 at the ask.
3. **Minutes are a real failure mechanism, but the minutes window does not see them coming.** 40.3% of missed placed YES legs came with 4+ fewer minutes than the player's last-10 mean, against 16.4% of winning legs. 40.0% of missed NO legs came with 4+ extra minutes, against 25.3% of hits. The pre-game flags (volatile starter, 2+ short games, bench role, deep team rotation) were on 68.5% of the short-minute misses and 59.5% of all YES legs. That gap is too small to act on.
4. **Leg-level, nothing reaches the promotion bar.** The strongest cell is a deep team rotation (10+ minute players ≥ 9.6) on YES legs at 90¢+: 88.1% of 252 unique legs against a 92.9¢ ask, −4.8 pp, date-clustered z −2.24. Without `*PROT` legs under 96¢ it falls to −3.7 (z −1.45). Its market signs disagree (threes +5.0, points −10.0). The walk-forward Brier gain has z −0.65. It overlaps CLA-161 and CLA-251, so it is not an independent replication.
5. **The volatile-minutes starter NO flag stays neutral on placed legs.** 134 of 150 unique legs hit against an 89.9¢ ask (−0.6 ± 2.9 pp). Its walk-forward Brier is worse than the ask (z +1.32). It hit 7 of 8 on December 26. This matches the CLA-251 and CLA-346 corrections: it holds on the tracker panel but not on what we bought.
6. **Wide closing spreads are where short-minute floors happen,** as CLA-346 found. Placed YES legs at spreads of 8–12 had 4+ fewer minutes 32.5% of the time, against 12.1% under 4. But the flagged-leg deficit (−4.8 pp) almost disappears without `*PROT` under 96¢ (−1.8 against −0.8 unflagged).
7. **Dabble and NCAAB:** minutes class sorts nothing in 476 graded Dabble NBA legs (63.7% hit against 63.5% model). Placed NCAAB legs cannot be joined to team bench state from tickers. NCAAB is excluded from live tickets anyway.

**What would actually have raised ticket hit rates** (section 7): keep C2 (`*PROT` YES under 96¢ is filler, not an anchor), cap how many tickets one sub-96¢ leg can appear in, and tag realised minutes on every miss. Do not add a bench or minutes veto.

---

## 1. Scope, data and leakage controls

| Input (read-only) | Rows used | Role |
|---|---:|---|
| `CLA-424_scripts/legs424c.jsonl` (from `CLA-269_scripts/audit_legs_replay.jsonl`) | 6,361 NBA player-prop ticket-legs, 238 tickets, Dec 3–26 | Placed legs, including 2,303 `*PROT` legs: ask `a`, outcome `y`, ticket, stake, same-game box key |
| `CLA-424_scripts/tk424.jsonl` | 244 tickets with every leg (all sports) | Ticket-level counterfactuals |
| `CLA-346_scripts/hist346.json` | per-player minutes history keyed by ESPN id | As-of last-10 minutes window and realised minutes |
| `CLA-250_scripts/stage_a_nba.jsonl` | 688 team-games with player names | Name → ESPN id map for legs without a same-game box (Dec 22–26) |
| `CLA-161_scripts/nba_bench_state.jsonl` | 688 team-games, `pre`/`post` rotation state | Team bench SD, 10+ minute count `n10m`, overlap, starter changes |
| `CLA-250_scripts/stage_b_asof.jsonl` | NBA team rows | As-of competitive bench share `bshc` (CLA-250 flag A) |
| `CLA-251_scripts/forward_ledger_2026-12-26.jsonl` | 248 graded Dec 26 placed legs with frozen flags | Forward-day slice |
| `CLA-161_scripts/dabble_nba161.jsonl` | 476 graded Dabble NBA legs | Dabble check |
| `research/loss_autopsy/legs_all.jsonl` | 634 unique placed NCAAB legs | NCAAB check |

**Leakage controls.**
- The player window uses only games dated strictly before the slate date (`.[0] < d`), last 10 games.
- Team state uses the `pre` block of that night's team row. If that row is missing (Dec 22–24 and 26 have no box), it uses the latest earlier row's `post` block. That state is stale by the missing games (`tstale` days) but contains nothing from the night of the leg.
- Realised minutes and margin are used only to label misses, never as predictors.
- Walk-forward: offsets are fitted on slates up to December 16 and scored on December 17–26. Each offset is shrunk with 20 pseudo-legs at zero.
- December 27+ is sealed. Nothing from it was read.

**Join coverage.**
- 5,996 of 6,361 ticket-legs resolve to an ESPN id: 3,494 by the same-game box key, the rest by a unique name key. 215 are ambiguous; 150 have no match.
- 5,955 have 5+ prior games.
- Realised minutes exist for 3,494 legs. There are none for December 22, 23 and 26, because no box is on disk.
- Deduplicating to one row per market ticker and side, with the ask averaged over copies, leaves **2,861 unique priced and graded legs: 1,298 YES and 1,563 NO.**

**Feature definitions** (identical to CLA-161, CLA-251 and CLA-346):

| Field | Definition |
|---|---|
| `pn` | Prior games in the window (cap 10) |
| `pmm`, `pmsd` | Mean and sample SD of minutes in the window |
| `psr` | Share of window games started |
| `nsh` | Window games with minutes ≤ `pmm` − 8 |
| `min_class` | `unk` if `pn` < 5; `bench` if `psr` < 0.5; `vol` if `pmsd` ≥ 6.0; `stable` if `pmsd` < 4.0 and `nsh` = 0; else `mid` |
| `n10m` | Team's mean count of 10+ minute players over its as-of window (CLA-161) |
| `bshc` | Team's as-of bench share in games decided by 12 or fewer (CLA-250) |
| `sp` | Closing spread from CLA-330 rows; present only for legs with a same-game feature row (745 of 1,223 YES legs with a window) |

---

## 2. What failed on placed tickets

### 2.1 Ticket outcomes

| | Value |
|---|---:|
| NBA-bearing tickets | 244 (207 fully priced) |
| Slate dates | 18 (Dec 3–26) |
| Stake | $589.70 |
| Clean tickets | 4 |
| Tickets with at most one miss | 18 |

### 2.2 Miss mechanism (unique legs with a realised box and a 5+ game window)

| Side | Legs (misses) | Mechanism | Share of misses | Share of hits |
|---|---|---|---:|---:|
| YES | 953 (134) | 4+ fewer minutes than `pmm` | **40.3%** (54) | 16.4% (134) |
| YES | | 8+ fewer minutes | 23.1% (31) | 5.6% (46) |
| YES | | DNP (0 minutes) | 0 | 0 |
| YES | | Final margin ≥ 15 | 35.8% (48) | 26.0% (213) |
| YES | | Margin ≥ 15 **and** 4+ fewer minutes | 19.4% (26) | — |
| NO | 1,109 (115) | 4+ extra minutes | **40.0%** (46) | 25.3% (251) |
| NO | | Final margin ≥ 15 | 22.6% (26) | 26.4% (262) |

Short minutes are the most common way a placed YES floor fails, and half of those short nights are blowouts. Extra minutes are the most common way a NO ceiling fails. No placed miss in this window was a DNP: the injury checks did their job.

### 2.3 Did pre-game minutes state see the short nights coming?

| Pre-game class (YES legs with a box) | Legs | 4+ short | Short rate | Misses | Misses that were short |
|---|---:|---:|---:|---:|---:|
| bench | 137 | 24 | 17.5% | 36 | 11 |
| mid | 409 | 67 | 16.4% | 45 | 17 |
| stable | 297 | 72 | **24.2%** | 35 | 16 |
| vol | 110 | 25 | 22.7% | 18 | 10 |

- **Stable starters have the highest short-night rate.** That is because their short nights are blowout rests, as CLA-346 found (64% of stable stars' short nights came in games decided by 15+).
- Any of the four pre-game flags (`vol`, `nsh` ≥ 2, `bench`, `n10m` ≥ 9.6) was on 37 of the 54 short-minute misses (68.5%) and on 567 of all 953 YES legs (59.5%). A flag carried by most of the slate cannot tell you which short night is coming.

---

## 3. Unique-leg tables by minutes class

Date-clustered z: (hits − Σask) / √Σ_d(Σ(y − a))².

### 3.1 By side and class

| Side | Class | n | Hit | Ask | Diff (pp) | z | Dates |
|---|---|---:|---:|---:|---:|---:|---:|
| YES | all | 1,298 | 84.9 | 88.3 | −3.4 | −1.95 | 13 |
| YES | bench | 198 | 79.8 | 87.2 | −7.4 | −1.56 | 12 |
| YES | mid | 514 | 87.9 | 88.5 | −0.6 | −0.41 | 13 |
| YES | stable | 374 | 85.0 | 88.4 | −3.4 | −1.17 | 13 |
| YES | vol | 137 | 81.8 | 88.5 | −6.8 | −1.21 | 10 |
| YES | unk | 75 | 82.7 | 89.2 | −6.5 | −1.46 | 7 |
| NO | all | 1,563 | 89.8 | 89.1 | +0.7 | 0.89 | 13 |
| NO | bench | 455 | 90.3 | 89.1 | +1.2 | 0.95 | 13 |
| NO | mid | 561 | 89.1 | 88.9 | +0.2 | 0.15 | 13 |
| NO | stable | 294 | 91.2 | 88.7 | +2.5 | 1.49 | 12 |
| NO | vol | 170 | 89.4 | 89.4 | 0.0 | −0.01 | 12 |
| NO | unk | 83 | 88.0 | 90.9 | −3.0 | −1.51 | 8 |

Ticket-legs span 17 dates. The leg tables have 13 because December 14, 15, 19 and 20 carry no ask on any leg (257 ticket-legs). Another 510 ticket-legs on other dates also lack an ask and are left out.

### 3.2 YES by ask band (all series, then `*PROT` only)

| Band | All: n / hit / ask / diff | `*PROT`: n / hit / ask / diff | Classes inside `*PROT` (diff, pp) |
|---|---|---|---|
| 96¢+ | 92 / **100.0** / 97.4 / +2.6 | 86 / **100.0** / 97.5 / +2.5 | every class 100% |
| 90–96¢ | 513 / 87.9 / 92.1 / −4.2 | 262 / 85.9 / 92.3 / **−6.5** | stable −3.4 (90), mid −9.0 (85), vol −7.5 (26), bench −5.0 (39) |
| 80–90¢ | 622 / 82.5 / 85.4 / −3.0 | 311 / 81.4 / 85.2 / −3.9 | bench −18.8 (41), mid +7.2 (115), stable −9.1 (102), vol −12.2 (30) |
| under 80¢ | 71 / 64.8 / 74.5 / −9.7 | 35 / 68.6 / 74.8 / −6.3 | — |

Non-Protected YES at 90–96¢: 226 of 251 (90.0%) against 91.9¢ (−1.9).

The price tier carries the signal and the minutes class does not. Every class at 96¢+ went 100%. At 90–96¢, Protected legs miss by 3.4 to 9.0 pp in every class, and stable minutes do not rescue them. This replicates CLA-346 §3.2 (stable `*PROT` 90–95¢ 83.6% of 61) on a wider placed set.

### 3.3 NO legs at 80¢+ (all markets)

| Class | n | Hit | Ask | Diff | z |
|---|---:|---:|---:|---:|---:|
| bench | 423 | 91.5 | 90.3 | +1.2 | 0.88 |
| mid | 528 | 89.8 | 89.8 | 0.0 | 0.00 |
| stable | 276 | 90.9 | 89.5 | +1.4 | 0.86 |
| vol | 165 | 90.3 | 89.9 | +0.4 | 0.13 |
| starter with `nsh` ≥ 2 | 70 | 88.6 | 89.8 | −1.2 | −0.24 |

Volatile-starter NO by market: threes 35/40 (−3.7), assists 22/25 (−3.4), points 39/44 (+0.4), rebounds 38/41 (+3.1), steals 11/11, blocks 2/2, PRA 2/2.

---

## 4. Rules tested (Devon) and red-team checks (Maya)

### 4.1 Definitions (all frozen before any rule result was seen; thresholds from CLA-161/250/251/346)

| Rule | Leg condition (requires `pn` ≥ 5) | Base set it is compared against | Source |
|---|---|---|---|
| R1 `VOL_NO` | NO, ask ≥ 0.795, `psr` ≥ 0.5, `pmsd` ≥ 6.0, market PTS/REB/AST/3PT | NO 80¢+ in those markets | CLA-161 |
| R2 `SHORT2_NO` | NO, `psr` ≥ 0.5, `nsh` ≥ 2, same markets | same | CLA-251, CLA-346 V2 |
| R3 `DEEP_YES90` | YES, ask ≥ 0.90, team `n10m` ≥ 9.6 | YES 90¢+ | CLA-161 |
| R4 `FLAGA` | YES PTS/REB, ask ≥ 0.90, `bshc` ≥ 0.38, `pmm` ≥ 30 | YES 90¢+ | CLA-160/250 |
| R5 `BENCH_YES` | YES, `psr` < 0.5 | all YES | new |
| R6 `VOL_YES` | YES, `psr` ≥ 0.5, `pmsd` ≥ 6.0 | all YES | CLA-346 T2 |
| R7 `WIDE_STAR_YES` | YES, `pmm` ≥ 30, abs(`sp`) ≥ 10 | all YES | CLA-346 L1 |
| R8 `WIDE_YES` | YES, abs(`sp`) ≥ 8 | YES legs with a spread | CLA-346 `I_WIDE_SPREAD_STAR_FLOOR` |
| C2 (control) | YES, `*PROT`, ask < 0.96 | — | CLA-296/394/424 |

### 4.2 Unique-leg results

| Rule | Flagged n / hit / ask / diff / z | Unflagged diff | First half (≤ Dec 16) | Second half | Flagged without `*PROT` < 96¢ | Unflagged without `*PROT` < 96¢ |
|---|---|---:|---|---|---|---|
| R1 | 150 / 89.3 / 89.9 / −0.6 / −0.21 | +0.5 | 71: +3.6 | 79: −4.4 | (no `*PROT` NO legs) | — |
| R2 | 68 / 88.2 / 89.7 / −1.5 / −0.29 | +0.5 | 22: +7.3 | 46: −5.7 | — | — |
| R3 | 252 / 88.1 / 92.9 / **−4.8 / −2.24** | −0.8 | 61: −8.0 | 191: −3.8 | 144: −3.7 (z −1.45) | 184: +2.9 |
| R4 | 53 / 83.0 / 92.7 / **−9.7 / −2.13** | −1.8 | 18: −13.8 | 35: −7.6 | 33: −8.1 (z −1.26) | 295: +0.9 |
| R5 | 198 / 79.8 / 87.2 / −7.4 / −1.56 | −2.4 | 39: −13.4 | 159: −5.9 | 110: −6.5 (z −1.01) | 551: −0.7 |
| R6 | 137 / 81.8 / 88.5 / −6.8 / −1.21 | −2.8 | 33: +1.7 | 104: −9.4 | 73: −3.5 (z −0.77) | 588: −1.5 |
| R7 | 114 / 82.5 / 86.4 / −3.9 / −0.73 | −3.2 | 35: +5.1 | 79: −8.0 | 54: +2.0 | 607: −2.0 |
| R8 | 321 / 82.2 / 87.0 / −4.8 / −1.15 | +0.4 | 85: −3.4 | 236: −5.2 | 158: −1.8 (z −1.10) | 308: −0.8 |

### 4.3 Maya's checks

- **The `*PROT` under-96¢ control explains most of R7 and R8 and about half of R3.** R8 falls from −4.8 to −1.8 pp once those legs are removed. R3 falls from −4.8 to −3.7, while its unflagged complement rises to +2.9. The R3 contrast that survives is about 6.6 pp with a z of about 2.1. That is below 3.
- **R3 market signs disagree.** Threes +5.0 (46 legs), rebounds −3.7 (112), assists −9.8 (48), points −10.0 (40). A rotation mechanism would hit every counting stat in the same direction.
- **R3 team concentration.** The 30 R3 misses are spread over 16 teams. LAC (6) and BOS (5) lead, with CHI, GS and UTAH 3 each, the same names CLA-250 found.
- **R3/R4 are not new evidence.** They reuse placed legs that CLA-251 (deep −5.8, z −2.08) and CLA-250 (flag A 79.4% of 34) already scored through a different join.
- **R5 and R6 sign flips by half** (R6 +1.7 then −9.4; R7 +5.1 then −8.0). They are driven by the December 21–26 Protected waves.
- **Multiple testing:** 8 rules + 1 control here, on top of roughly 530 slope tests in CLA-161 and the CLA-346 rule set for this catalog row. Under a Bonferroni bar for even 9 tests, |z| 2.24 is not significant.

### 4.4 Walk-forward Brier (train ≤ Dec 16, test Dec 17–26, unique legs in each rule's base set)

| Rule | Shrunk offset | Test legs (flagged) | Brier, ask | Brier, ask + offset | Δ z (date-clustered) |
|---|---:|---|---:|---:|---:|
| R1 | +0.028 | 666 (79) | 0.08209 | 0.08245 | +1.32 (worse) |
| R2 | +0.038 | 666 (46) | 0.08209 | 0.08243 | worse |
| R3 | −0.060 | 430 (191) | 0.08549 | 0.08509 | −0.65 |
| R4 | −0.065 | 430 (35) | 0.08549 | 0.08503 | −1.52 |
| R5 | −0.088 | 934 (159) | 0.12576 | 0.12531 | −0.36 |
| R6 | +0.011 | 934 (104) | 0.12576 | 0.12600 | +1.32 (worse) |
| R7 | +0.033 | 934 (79) | 0.12576 | 0.12629 | worse |
| R8 | −0.028 | 464 (spread subset) | 0.11908 | 0.11799 | not computed |

No rule improves Brier at |z| ≥ 2. R1, R2 and R6 learned offsets in the wrong direction in the first half: their first-half flagged legs out-hit their asks.

---

## 5. Two-sided ticket counterfactuals

### 5.1 Drop the flagged legs (same stake, payout from the product of the remaining asks)

"Ticket-legs" counts copies. "Excess misses" is observed misses minus Σ(1 − ask) on the flagged ticket-legs. P&L uses only fully priced tickets, ignores fees and ticks, and settles at the ask product.

| Rule | Tickets flagged | Ticket-legs (unique) | Misses removed | Winners removed | Hit / ask | Excess misses | Rescued clean | Rescued to ≤ 1 miss | Clean tickets touched | $ on flagged tickets | P&L actual → drop |
|---|---:|---|---:|---:|---|---:|---:|---:|---:|---:|---|
| R1 | 100 | 281 (150) | 37 | 244 | 86.8 / 89.1 | +6.4 | 0 | 1 | 0 | $217.34 | −$217.34 → −$217.34 |
| R2 | 69 | 154 (83) | 17 | 137 | 89.9 / 88.4 | −2.0 | 0 | 0 | 1 | $152.73 | −$135.90 → −$135.90 |
| R3 | 116 | 659 (265) | 83 | 576 | 87.4 / 93.2 | +38.1 | 4 | 2 | 0 | $251.12 | −$251.12 → −$226.87 |
| R4 | 66 | 129 (56) | 20 | 109 | 84.5 / 93.0 | +11.0 | 0 | 0 | 0 | $142.48 | unchanged |
| R5 | 143 | 492 (215) | 106 | 386 | 80.2 / 88.2 | +36.1 | 3 | 0 | 0 | $331.78 | −$239.49 → −$169.15 |
| R6 | 129 | 371 (163) | 95 | 276 | 74.5 / 88.7 | +45.7 | 0 | 1 | 0 | $316.31 | unchanged |
| R7 | 64 | 310 (145) | 51 | 259 | 82.3 / 87.4 | +12.9 | 0 | 0 | 0 | $95.18 | unchanged |
| Any R1–R7 | 207 | 1,943 (881) | 328 | 1,615 | 83.7 / 89.7 | +105.9 | 7 | 6 | 1 | $508.31 | −$381.09 → −$318.48 |
| C2 (control) | 85 | 1,684 (614) | 279 | 1,405 | 83.4 / 89.1 | +96.1 | 16 | 17 | 0 | $175.78 | −$175.78 → +$21.30 |

R6's ticket-leg hit rate (74.5%) is far below its unique-leg rate (81.8%): its missed legs were copied into many tickets. That is leg reuse, not minutes volatility.

### 5.2 Switch-player replacement (the standing rule: replace with a different player, never a tighter rung)

A flagged leg is replaced by a different player's leg at a similar ask, keeping the ticket's multiplier. If every unflagged leg hit, the ticket is clean with probability Π q over the flagged legs.

| Rule | Tickets | Actual clean | Expected clean, q = leg ask | Expected clean, q fixed | Actual P&L | Expected P&L, q = ask | Expected P&L, q fixed |
|---|---:|---:|---:|---|---:|---:|---:|
| R3 | 116 | 0 | 3.13 | 3.52 (q 0.95) | −$251.12 | −$226.87 | −$223.58 |
| R4 | 66 | 0 | 0 | 0 | −$142.48 | −$142.48 | −$142.48 |
| R5 | 126 | 0 | 1.23 | 1.56 (q 0.90) | −$239.49 | −$169.15 | −$131.21 |
| R6 | 112 | 0 | 0 | 0 | −$239.94 | −$239.94 | −$239.94 |
| C2 | 85 | 0 | 3.85 | — | −$175.78 | +$21.30 | (q = 0.97 at the old multiplier is not achievable; not quoted) |

"Actual clean = 0" here counts priced tickets that carried a flagged leg. The four clean tickets in the book carried no R3–R6 leg.

### 5.3 Where the rescues come from (Maya)

| Rule | Ticket | Slate | Stake | Legs | Missed flagged leg | Payout if clean | Gain at ask |
|---|---|---|---:|---:|---|---:|---:|
| R3 | S2026A46XB5RWHA2TJND7 (`D25_100`) | Dec 25 | $1.50 | 10 | Antetokounmpo REB `*PROT` 8+ (90¢) | $4.94 | $4.05 |
| R3 | S2026GJNTDUAV4K5OYFF5 (`D25_500`) | Dec 25 | $1.50 | 15 | same leg | $9.71 | $7.24 |
| R3 | S2026JA5MVF4SDIZGPESG (`D25_50`) | Dec 25 | $1.50 | 8 | same leg | $3.87 | $3.17 |
| R3 | S2026Y2I23QEJT35XSPAD (`D25_1000`) | Dec 25 | $1.50 | 17 | same leg | $13.14 | $9.79 |
| R5 | S2026YFZBUZADWUUDKAOX (`D25A_50`) | Dec 25 | $1.50 | 19 | Stirtz PTS `*PROT` 5+ (under 96¢) | $143.14 | $57.09 |
| R5 | S2026RBMQOTVXM2TCSVP3 (`DEC10B`) | Dec 10 | $1.05 | 15 | Simons 3PT 1+ (non-Protected) | $15.96 | $13.25 |

- **The Antetokounmpo leg** was a stable starter (SD 2.4, no short game, `pmm` 31.6) on a team at exactly the R3 boundary (`n10m` 9.6). It sat at 90¢ on a `*PROT` series and was copied into 10 tickets ($14.95). C2 flags it. A wave reuse cap would also have caught it.
- **YFZBU** is the same ticket that carries 98% of the CLA-423 cushion gate's P&L. Its missed leg is a C2 leg.
- **Outside C2 the topic rescues one ticket** (RBMQ, $13.25 at the ask).

### 5.4 Net reading

Dropping or replacing on any minutes or bench rule moves P&L by $0 to $70 on $590 staked. All but $13 of that is already captured by C2, and it rests on two December 25 tickets. Measured by winners removed per miss removed, R1 (6.6), R2 (8.1) and R3 (6.9) are worse than C2 (5.0). R5 (3.6) and R6 (2.9) are better on paper but neither survives the walk-forward or the half split.

---

## 6. Forward day, Dabble and NCAAB

### 6.1 December 26 placed legs (CLA-251 frozen-flag ledger, 248 graded legs, all placed)

| Cell | n | Hits | Hit | Ask |
|---|---:|---:|---:|---:|
| Volatile starter NO 80¢+ | 8 | 7 | 87.5 | 85.3 |
| Other NO 80¢+ | 49 | 43 | 87.8 | 87.8 |
| Deep rotation YES 90¢+ | 37 | 34 | 91.9 | 94.7 |
| Other YES 90¢+ | 57 | 53 | 93.0 | 94.7 |
| Volatile starter YES | 19 | 16 | 84.2 | 91.1 |
| Bench-role YES | 32 | 26 | 81.3 | 89.2 |
| Other starter YES | 119 | 105 | 88.2 | 89.8 |
| `*PROT` YES under 96¢ | 106 | 88 | **83.0** | 88.2 |
| YES 96¢+ | 38 | 38 | **100.0** | 98.0 |

The December 26 legs are also inside the section 3–5 tables, so this is a slice, not a holdout. The bench-role YES cell (−7.9) has the same sign as R5. Deep rotation (−2.8) is barely worse than its complement (−1.7): one leg in 37. Price tier again separates best.

### 6.2 Dabble (16-leg slips)

476 graded NBA Dabble legs (October 21 to December 25, 64 slips; 462 inside 16-leg entries) hit 63.7% against a 63.5% mean model probability. By side and class, no cell reaches 100 legs:
- "less" bench 57.6% against 63.0 (66 legs)
- "less" volatile 70.5 against 66.2 (44)
- "more" stable 71.0 against 53.7 (31)

Nothing here is a Dabble rule. Dabble slips stay at exactly 16 legs.

### 6.3 NCAAB

634 unique placed NCAAB legs on 74 tickets (December 2–21). Totals YES went 77.4% against 84.4¢ (235 legs), totals NO 83.9 against 87.9 (93), spreads NO 85.2 against 87.0 (210). Team bench state could not be attached: Kalshi tickers carry no ESPN ids, and only 8 of 328 totals legs matched a unique game by date, side and line in CLA-161's leg file.

NCAAB legs are excluded from live tickets. CLA-160 and CLA-161 already found team bench depth, rotation stability and continuity null on 11,846 real Kalshi NCAAB legs. The catalog row adds nothing to fix there.

CLA-439 (sibling brief, same evening) matched 1,126 of 1,162 placed NCAAB ticket-legs to ESPN games on team codes (`CLA-439_scripts/legs439.jsonl`). A future NCAAB-03 check should join `CLA-161_scripts/ncaab_bench_state.jsonl` through that file rather than rebuild the map.

### 6.4 Cross-check against CLA-439 (independent join, same tickets)

CLA-439 rebuilt team bench state from boxes and matched players by team + name token. This brief used CLA-424's box key plus a league-wide unique name key, with CLA-161/250 team state.

| Quantity | CLA-439 | CLA-440 |
|---|---|---|
| Deep-bench YES 90¢+ (`bshc` ≥ 0.38, all players) | −6.4 pp, 251 unique legs, z −2.2 | — |
| Deep rotation YES 90¢+ (`n10m` ≥ 9.6) | — | −4.8 pp, 252 legs, z −2.24 |
| Deep-bench star floor (`bshc` ≥ 0.38, `pmm` ≥ 30, PTS/REB) | — | −9.7 pp, 53 legs, z −2.13 |
| Deep cell at 96¢+ | 42 of 42 | every class 100% at 96¢+ (92 of 92) |
| Walk-forward Brier gain z | −0.8 | −0.65 (R3), −1.52 (R4) |
| Volatile-starter NO | +0.5 pp on 168 | +0.4 on 165 (all markets), −0.6 on 150 (tested) |
| Mechanism | not minutes: 13 of 20 deep misses on normal minutes | 10 of 19 R3 misses with a box were 4+ short, against 21 of 125 R3 hits |
| Biggest one-miss cost | one Dec 25 MIA `*PROT` rebounds leg on 4 one-miss tickets | the same leg (Antetokounmpo 8+ at 90¢, 10 copies) |
| Only NBA bench rescue beyond C2 | none | one ($13.25, non-Protected bench-role leg) |

The two joins agree on every sign and on the conclusion. They differ on the mechanism share because the boundaries differ: "normal minutes" in CLA-439 against this brief's 4-minute short threshold. Read together: the deep-team deficit sits below 96¢. About half of it comes with short minutes, which the window does not anticipate, and the rest is rate. Neither reading supports a veto.

---

## 7. Fixes that would have raised ticket hit rates, ranked

| # | Fix | Evidence here | Status |
|---|---|---|---|
| F1 | **Keep C2:** a `*PROT` YES leg under 96¢ is filler, never an anchor; prefer 96¢+ `*PROT` legs for anchors | 92 of 92 placed YES 96¢+ (Dec 3–26), 38 of 38 on Dec 26; `*PROT` 90–96¢ −6.5 pp on 262; contains every priced topic rescue except one | Already proposed (CLA-296/394/424); this brief adds no new promotion |
| F2 | **Cap the copies of one sub-96¢ leg per wave** (for example at most 3 tickets per wave) and switch players beyond the cap | One 90¢ `*PROT` leg in 10 tickets ($14.95) broke 4 otherwise clean tickets; R6's ticket-leg hit rate is 7 pp below its unique-leg rate | Already proposed (CLA-410/424); restated as the bench-topic lesson |
| F3 | **Post-mortem minutes tags on every missed NBA leg** (section 8.2) | 40% of YES misses short 4+ minutes; 40% of NO misses had 4+ extra; half of the short nights are blowouts | Logging only, no ticket effect |
| F4 | **Do not** add a volatile-starter NO veto, a deep-rotation veto, a bench-role YES veto, a volatile YES veto or a wide-spread veto | Sections 4–5: each is neutral, explained by C2, or carried by one ticket | Rejected for live use |
| F5 | Keep R3, R4 and R5 as shadow flags measured on legs **outside** C2 | R3 ex-C2 −3.7 against +2.9; R5 ex-C2 −6.5 against −0.7 | Shadow only |

What was checked and does not help:
- **Protected star floors:** minutes class adds nothing beyond price tier.
- **Right-tail breakouts:** extra minutes come in both NO hits and misses (25% against 40%) and the window does not predict them.
- **Tail-total boosters:** none in this topic.
- **Dabble:** null (section 6.2).
- **Combo multiplier efficiency:** the drop rules trade more winners than misses at every ask band below 96¢.

---

## 8. Implementable spec (shadow only)

### 8.1 Features and thresholds

Exactly as section 1, computed strictly before the slate date:
- player: `pn`, `pmm`, `pmsd`, `psr`, `nsh`, `min_class`
- team: `n10m`, `bshc`, `tstale`

Thresholds are frozen at:
- `pmsd` 6.0
- stable `pmsd` < 4.0 with `nsh` = 0
- `psr` 0.5
- `n10m` 9.6
- `bshc` 0.38 with `pmm` 30
- spread 8 and 10
- price tiers 0.96 / 0.90 / 0.795

### 8.2 Pseudocode (unexecuted Python; standard library)

```python
SCHEMA_LEG = "cla440.minutes_postmortem.v1"
TESTED = {"PTS", "REB", "AST", "3PT"}

def window(hist, d, n=10):
    rows = [r for r in hist if r[0] < d][-n:]          # [date, minutes, started, margin, team, ts]
    if not rows:
        return None
    mins = [r[1] for r in rows]
    m = sum(mins) / len(mins)
    sd = (sum((x - m) ** 2 for x in mins) / (len(mins) - 1)) ** 0.5 if len(mins) > 1 else None
    return {"pn": len(rows), "pmm": m, "pmsd": sd,
            "psr": sum(r[2] for r in rows) / len(rows),
            "nsh": sum(1 for x in mins if x <= m - 8),
            "team": rows[-1][4]}

def min_class(w):
    if w is None or w["pn"] < 5:
        return "unk"
    if w["psr"] < 0.5:
        return "bench"
    if w["pmsd"] is not None and w["pmsd"] >= 6.0:
        return "vol"
    if w["pmsd"] is not None and w["pmsd"] < 4.0 and w["nsh"] == 0:
        return "stable"
    return "mid"

def prebet_codes(leg, w, team):
    """Advisory only. Never blocks, never changes stake or probability."""
    c = []
    if leg["side"] == "yes" and leg["protected"] and leg["ask"] is not None and leg["ask"] < 0.96:
        c.append("C2_PROT_YES_LT96")                       # existing control, the only one with ticket value
    if w is None or w["pn"] < 5:
        return c + ["I_NO_WINDOW"]
    mk, sd, a = leg["market"], leg["side"], leg["ask"]
    if sd == "no" and a is not None and a >= 0.795 and w["psr"] >= 0.5 and (w["pmsd"] or 0) >= 6.0 and mk in TESTED:
        c.append("S_R1_VOL_NO")
    if sd == "no" and w["psr"] >= 0.5 and w["nsh"] >= 2 and mk in TESTED:
        c.append("S_R2_SHORT2_NO")
    if sd == "yes" and a is not None and a >= 0.90 and (team.get("n10m") or 0) >= 9.6:
        c.append("S_R3_DEEP_YES90")
    if sd == "yes" and mk in {"PTS", "REB"} and a is not None and a >= 0.90 and (team.get("bshc") or 0) >= 0.38 and w["pmm"] >= 30:
        c.append("S_R4_FLAGA")
    if sd == "yes" and w["psr"] < 0.5:
        c.append("S_R5_BENCH_YES")
    if sd == "yes" and w["psr"] >= 0.5 and (w["pmsd"] or 0) >= 6.0:
        c.append("S_R6_VOL_YES")
    if sd == "yes" and leg.get("close_spread") is not None and abs(leg["close_spread"]) >= 8:
        c.append("S_R8_WIDE_YES")
    return c

def postmortem_tags(leg, w, box):
    """Run after settlement on every NBA player leg, hit or miss."""
    t = []
    if box is None or w is None:
        return ["PM_NO_BOX"]
    mins, mar = box["minutes"], abs(box["team_margin"])
    if mins == 0:
        t.append("PM_DNP")
    elif mins <= w["pmm"] - 8:
        t.append("PM_SHORT8")
    elif mins <= w["pmm"] - 4:
        t.append("PM_SHORT4")
    elif mins >= w["pmm"] + 4:
        t.append("PM_EXTRA4")
    if mar >= 15:
        t.append("PM_BLOWOUT15")
    if box.get("overtime"):
        t.append("PM_OT")
    return t

def wave_reuse_lint(tickets, max_copies=3):
    """F2: count copies of each sub-96c leg across one wave; a switch-player suggestion only."""
    copies = {}
    for tk in tickets:
        for leg in tk["legs"]:
            if leg["side"] == "yes" and leg["ask"] is not None and leg["ask"] < 0.96:
                copies.setdefault((leg["ticker"], leg["side"]), []).append(tk["tag"])
    return [{"ticker": k[0], "side": k[1], "copies": len(v), "tags": v,
             "code": "W_SUB96_LEG_REUSE", "action": "SWITCH_PLAYER_SUGGESTED"}
            for k, v in copies.items() if len(v) > max_copies]
```

Standing-rule checks the consumer must keep:
- Every Kalshi YES player prop must be a `*PROT` market with Protected Picks on.
- A switch suggestion is always a different player, never a tighter rung on the same player.
- Dabble slips stay at exactly 16 legs.

### 8.3 Shadow output schema

Leg row, `cla440.minutes_postmortem.v1`, one per NBA player ticket-leg:

| Field | Type | Notes |
|---|---|---|
| `schema`, `slate_date`, `ticket_id`, `ticket_tag`, `stake_usd` | string / number | |
| `ticker`, `side`, `market`, `protected`, `ask` | | `protected` true for `*PROT` series |
| `espn_id`, `join_route` | string | `box_key`, `name_unique`, `ambiguous`, `none` |
| `pn`, `pmm`, `pmsd`, `psr`, `nsh`, `min_class` | | As-of window |
| `team`, `n10m`, `bshc`, `tstale_days` | | As-of team state |
| `close_spread` | number or null | |
| `prebet_codes` | list | Section 8.2 |
| `result` | `hit` / `miss` / `void` / null | Filled at settlement |
| `pm_minutes`, `pm_margin`, `pm_tags` | | Filled at settlement |
| `blocks` | `[]` | Always empty |
| `action` | `"LOG_ONLY"` | |

Ticket row, `cla440.minutes_postmortem_ticket.v1`:
- `ticket_id`, `slate_date`, `stake_usd`, `n_legs`, `n_missed`
- `n_missed_c2`, `n_missed_flagged_by_rule` (object)
- `rescuable_by` (rules whose flagged legs cover every miss)
- `sub96_reuse_max`, `pm_mechanism_counts`

### 8.4 Promotion criteria (none met today)

A shadow rule R3, R4 or R5 may be proposed to Blaine only if all of these hold:

1. **Forward evidence.** On forward slates after Blaine opens a window, there are ≥ 300 unique flagged legs over ≥ 15 slate dates, counted on legs **outside** C2. The flagged-minus-ask t-stat (date-clustered) is ≥ 3.0, with the same sign in both halves of the window and in at least 3 of 4 markets.
2. **Brier.** The walk-forward Brier improvement over the mid/ask has date-clustered z ≤ −2. It must hold on one untouched holdout block (the last 25% of forward dates, unopened until the decision).
3. **Tickets.** On the forward tickets, two-sided, the drop or switch-player counterfactual rescues more tickets than it breaks. Its $ gain must stay positive after removing the single best ticket and after removing every C2 leg from the comparison.
4. **Paper first.** The flagged legs are paper-tested as single contracts before any ticket use.
5. **Ledger.** Every version, threshold and market split is counted in the multiple-testing ledger.

R1, R2, R6, R7 and R8 are closed for this catalog row unless new data changes the panel result.

---

## 9. Multiple-testing ledger entry

| Item | Count |
|---|---|
| Rules tested at leg level (R1–R8) | 8 |
| Controls | 1 (C2) |
| Class tables (descriptive; not used to pick thresholds) | 5 classes × 2 sides, 4 ask bands × 5 classes for YES |
| Walk-forward fits | 8 |
| Ticket counterfactual variants | 3 (drop, replace at ask, replace at a fixed q) |
| Thresholds tuned in this brief | 0 (all frozen from CLA-160/161/250/251/346) |
| Promotions | 0 |

Prior tests on this catalog row:
- CLA-161: about 530 slope tests
- CLA-251: deep/volatile placed checks
- CLA-346: T1–T3 plus rule set

Holdout: December 27+ results sealed and unread.

---

## 10. Limitations

- **One season, 13–18 slate dates.** The December 21–26 Protected waves dominate the second half.
- **No box for December 22, 23 or 26**, so the miss-mechanism tables (section 2) cover December 3–21 and part of December 25 only. Results for those dates are in the leg-level tables.
- **Name joins.** 365 of 6,361 ticket-legs (5.7%) have no unique ESPN id; accented names are the usual cause (CLA-346 defect 10).
- **Approximate ticket P&L.** It uses the ask product, not fills, and ignores fees, ticks and cash-outs. It is a ranking device, not an accounting figure. `tk424.jsonl` miss counts are held-to-settlement leg results, so cash-outs do not leak in.
- **Patchy spread coverage.** `sp` exists only for legs with a CLA-330 same-game row (10 slate dates), so R7 and R8 rest on a subset.
- **Stale team state.** For legs on dates with no team box, `n10m`/`bshc` come from the latest earlier game (stale by 1–4 days, never leaked).

---

## Appendix: files

All under `research/claude_architect/reports/CLA-440_scripts/` (README holds every program body as run):

| File | Content |
|---|---|
| `legs440.jsonl` | 6,361 placed NBA prop ticket-legs with ESPN id, as-of window, `min_class` inputs, team state, realised minutes and margin |
| `tk440.jsonl` | 244 tickets with every leg and its rule codes |
| `p1_class_tables.json` | Section 3 |
| `p2_miss_attribution.json` | Section 2 |
| `p3_ticket_counterfactuals.json` | Section 5.1 |
| `p4_rule_stability_wf.json` | Sections 4.2 and 4.4 |
| `p5_replacement_counterfactual.json` | Section 5.2 |
| `p6_rescue_concentration.json` | Section 5.3 |
| `p7_wide_spread_floor.json` | R8 |
