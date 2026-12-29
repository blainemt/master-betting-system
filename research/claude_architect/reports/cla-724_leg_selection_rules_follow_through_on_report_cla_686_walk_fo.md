# CLA-724: Leg-selection rules from CLA-686 (walk-forward follow-through on CLA-658, live and sharp-market integration: niche models and reverse-engineered sharp accounts), pass 2

Claude Architect, worker 4. Written 2026-12-28, 08:20–08:55 AM PT. This is research, specification and an unexecuted shadow prototype only. I placed no bets and sent or accepted no RFQs. I opened no SQLite, `-wal` or `-shm` file, edited no production code, touched no daemon, and made no commit or push.

`python3` was not used. Every number below comes from one-line inline `jq` programs over JSONL extracts that earlier briefs saved. The programs and their check values are in `CLA-724_scripts/README.md`. The rules prototype `CLA-724_scripts/cla724_leg_rules_lint.py` **has not been run**. The latest graded slate used is Dec 26, 2026, and the Dec 27+ holdout was not opened.

**What CLA-686 left open, and what this pass adds.** CLA-686 rejected S658-1 (calibrated alt book ≥ Kalshi mid + 3 pp) for promotion because it held at the tracker's last quote but not at the placement ask. It also logged three Sora leads and flagged a weak 85–88c band in tracked Dec 21–26 legs. This pass does not repeat CLA-686's tables. It turns the gate set into ticket rules and runs six new tests aimed at the decisions a ticket builder actually makes:

| # | New test | Question for the rules |
|---|---|---|
| N1 | Calibration by band at the **as-of placement mid**, NBA and NHL (and NCAAB as a control), two halves | Does an 88c inclusion floor follow from CLA-686's 85–88c weakness? |
| N1b | Tracked NBA bands over three windows (Dec 3–14, 15–20, 21–26) | Is the 85–88c deficit stable? |
| N2 | Sora lead 2: does a player having an **as-of open main line** predict his 85c+ legs? Controls for game, stat family and band | A new admission or ranking signal? |
| N5 | The same flag on **placed legs at the placement ask** | Does it survive the decision-time replay that killed S658-1? |
| N3 | Placement lead time against the as-of mid and the paid ask | Is there a timing rule? |
| N4 | Placed `*PROT` YES legs by ask band, game-clustered | Re-check of the 96c floor on the newest data |
| N6 | Same-game miss dispersion with one leg per player | Is a game cap about accuracy or only price? |
| N7 | Worked 100x, 250x, 500x and 1000x ladders and a Dabble 16 from the Dec 26 NBA pool | Capacity and multiplier efficiency under the rules |

---

## 1. Bottom line

1. **No new admission or ranking signal survives. `p_leg` stays the tight Kalshi mid at submit.**
   - **Open-line availability looks strong on tracked legs but fails at placement. Shadow only.**
     - On tracked legs it is the best lead in this family so far. Players with an as-of open main line beat the mid by +2.2 pp (1,325 legs), against −0.3 for players without one (1,380). The within-game difference is +3.6 pp (SE 1.5, 54 games, z 2.4), and it is the same sign on all 7 dates.
     - On placed legs at the placement ask it reverses: −1.1 (124 legs) against +0.8 (470). For NO ceilings it is −3.1 (48) against +4.1 (223).
     - This is the second lead in a row that holds at the tracker's last quote and fails at the placement decision (§3.3). The general rule M-1 follows: **a lead counts only if it is scored at the placement quote.**
2. **No band floor above 85c.**
   - CLA-686's 85–88c deficit (−4.1 pp on unflagged Dec 21–26 tracked legs) is a subset effect and does not replicate.
     - Across all tracked NBA legs, the 85–88c band was +2.6, +4.9 and −0.7 pp in the three windows.
     - At the as-of placement mid, NBA and NHL 85–88c legs were +5.4 (195 legs) in Dec 1–14 and −1.2 (190) in Dec 15–25.
   - No window shows a consistently weak band. Admission stays at Blaine's floor (default 0.85).
   - κ ordering (CLA-382 R1) actually prefers 85–89c legs at a fixed spread, so a higher floor would also cost multiplier efficiency (§5.1).
3. **NCAAB is under the mid in every placed band from 85c to 94c, and under the paid ask by −2.5 to −4.4 pp.** This re-confirms the standing exclusion of NCAAB from live tickets (NCAAB is only a control here).
4. **`*PROT` YES under 96c fails again.**
   - Placed 85–96c `*PROT` YES legs: −4.9 pp against the ask (291 legs, SE 2.2, 24 games, Dec 21–23). The 91–94c cell alone is −11.5 (92 legs).
   - At 96c+, all 37 placed legs hit.
   - The 96c admission floor stays a hard veto. No book signal, open-line flag or lead-time effect changes it.
5. **Same-game NBA player legs are independent at one leg per player.**
   - The dispersion ratio is φ = 0.92 (117 games, 1,376 legs, 80 misses against 82.5 expected). By window it is 0.99, 0.74 and 0.94.
   - The per-game cap stays a price and fill rule (CLA-372), not an accuracy rule. The real dependence is **within a player**: one leg per player, and switch players rather than tighten a rung (C1).
6. **Lead time is an unpromoted timing lead (T-LATE shadow).**
   - NBA legs placed 0.5–1.5 h before tip beat the paid ask by +3.0 pp (398 legs, SE 1.5). Legs placed 3–6 h out ran −2.3 (248, SE 2.2). The sign is the same in both halves.
   - The contrast is z ≈ 2.0, it is not monotone (1.5–3 h is +0.3), and it conflicts with the standing order to place early after injury checks. **No change**; it is logged for Blaine (§3.4).
   - Its sharpest slice, NBA prop NO ceilings at 0.5–1.5 h (+6.4 pp, 196 legs, 26 games), nominally clears Holm. It is a post-hoc slice, so it becomes the top candidate for the next paired paper test rather than a rule (§8).
7. **Capacity (worked example, Dec 26 NBA, 8 games, 94 eligible players with one safest NO-ceiling rung each):**
   - 100x took 66 legs and 250x took 89. 500x and 1000x could not be reached (303x maximum with every player used).
   - At the mid, P(win) was 0.56% for 100x, against 0.97% implied by the asks. The compounded half-spread costs 42% of expected value before any RFQ haircut.
   - Rule CAP-1 follows: **do not build a rung the eligible pool cannot reach**, and never add tighter rungs or second legs per player to get there.

**Net: no promotion.** The gate set from CLA-686 stands (G-INPLAY, G-STEAM, G-NEWS, G-GOALIE, G-WIDTH, own-market G-MOVE, fail-closed `NOT_EVALUATED`). Two new shadow fields are added: `sh_open_line_asof` and `sh_lead_h`. The rule card is §4.

---

## 2. Scope, data and guardrails

| Item | Value |
|---|---|
| Sports | NBA (book join, tracked and placed legs), NHL (placed legs at the as-of mid), NCAAB (control only; excluded from live tickets). NFL, NCAAF and MLB have no per-leg book × Kalshi join or as-of placement quote on disk (CLA-658 T6, CLA-643, CLA-676). No soccer, tennis or UFC. |
| Inputs | `CLA-285_scripts/legs_book_nba.jsonl`: 21,366 NBA legs. Tracked Dec 3–25, placed Oct 21–Dec 25, and the Dec 26 pool with outcomes. The open book is about 12 h before tip and is marked as-of (`o_asof`). `CLA-715_scripts/placed_gate_input.jsonl`: 7,358 graded placed ticket-legs, each with the last tracker quote at or before placement (median age 61 min). |
| Leg probability | `m = (ask + bid)/2` of a quote with width ≤ 5c. For placed legs, `m` is the as-of placement quote and `ask_submit` is the price paid. |
| Open-line flag | `ol = true` if the same game × player (ticker player segment) has any main-line row with an open book stamped before the Kalshi quote (`po != null and o_asof`). Only games with at least one such line are used: 55 games, Dec 16–26. |
| De-duplication | Unique legs (ticker and side), taking the earliest placement for placed legs (CLA-715 copy-inflation warning). |
| Errors | Game-clustered SEs. Hit − mid (or − ask) is in percentage points. |
| Standing rules | Protected Picks is on every Kalshi parlay, and `*PROT` is mandatory on every YES player prop. NCAAB is off live tickets. Dabble slips are exactly 16 legs. When the safer ceiling rung is capped, switch players. Stakes are plain dollars. Paper testing comes first and Blaine signs off before any live use. |

---

## 3. New tests

### 3.1 Band calibration: no floor above 85c (N1, N1b)

**At the as-of placement mid (unique placed legs, width ≤ 5c, pregame):**

| Sport | Band | Legs | Games | Hit % | Mid | Hit − mid (SE) | Hit − paid ask (SE) |
|---|---|---:|---:|---:|---:|---:|---:|
| NBA | 85–88c | 327 | 68 | 89.3 | 86.4 | +2.9 (2.0) | +2.0 (2.0) |
| NBA | 88–91c | 420 | 69 | 90.0 | 89.3 | +0.7 (1.6) | −0.2 (1.6) |
| NBA | 91–94c | 356 | 68 | 93.8 | 92.1 | +1.7 (1.6) | +0.8 (1.6) |
| NHL | 80–85c | 91 | 32 | 90.1 | 82.6 | +7.5 (3.3) | +6.7 (3.3) |
| NHL | 85–88c | 58 | 24 | 84.5 | 86.4 | −1.9 (5.2) | −2.7 (5.2) |
| NHL | 88–91c | 73 | 25 | 87.7 | 89.0 | −1.4 (4.1) | −2.0 (4.1) |
| NHL | 91–94c | 20 | 9 | 95.0 | 92.1 | +2.9 (4.1) | +2.0 (4.1) |
| NCAAB | 85–88c | 76 | 63 | 84.2 | 86.5 | −2.3 (4.2) | −3.4 (4.2) |
| NCAAB | 88–91c | 90 | 69 | 87.8 | 89.3 | −1.5 (3.4) | −2.5 (3.4) |
| NCAAB | 91–94c | 107 | 82 | 88.8 | 92.1 | −3.3 (3.1) | −4.4 (3.1) |

Only 22 placed legs had an as-of mid of 94c or more, so those bands are not reported. Every one of them hit.

**Live sports (NBA and NHL) by half:**

| Band | Dec 1–14 legs | Hit − mid (SE) | Dec 15–25 legs | Hit − mid (SE) |
|---|---:|---:|---:|---:|
| 80–85c | 204 | +0.5 (3.0) | 112 | +3.4 (2.8) |
| 85–88c | 195 | **+5.4** (2.0) | 190 | **−1.2** (3.2) |
| 88–91c | 237 | −1.9 (2.2) | 256 | +2.5 (2.0) |
| 91–94c | 151 | +2.5 (1.9) | 225 | +1.2 (2.1) |

**Tracked NBA legs at the last pre-tip quote (5,644 legs):**

| Band | Dec 3–14 | Dec 15–20 | Dec 21–26 |
|---|---:|---:|---:|
| 85–88c | +2.6 (1.2), 742 legs | +4.9 (1.6), 332 | −0.7 (2.0), 415 |
| 88–91c | −0.2 (0.9), 740 | +2.2 (1.4), 419 | +1.4 (1.7), 445 |
| 91–94c | −0.4 (0.9), 618 | +0.5 (1.5), 344 | −0.3 (1.5), 437 |
| 94–97c | −1.0 (1.1), 433 | +0.8 (1.1), 253 | −0.3 (1.4), 272 |
| 97c+ | −0.9 (1.8), 85 | +2.6 (0.1), 46 | −2.1 (2.6), 63 |

Reading:

- The 85–88c band swings from the best cell in one window to below the mid in the next. That holds at both scoring points, so it is noise around a calibrated mid.
- CLA-686's −4.1 pp was the unflagged 85–88c subset in Dec 21–26. Taking the flagged winners out of a band that is itself slightly under the mid gives the complement a larger deficit. **An 88c floor is rejected.**
- NBA placed legs overall run about +0.8 pp against the paid ask at 85–94c (1,103 legs). The placer's selection is worth roughly what it pays in spread, no more.
- NCAAB is negative in every band at both scoring points. **The live exclusion stands.**

### 3.2 Open main-line availability (Sora lead 2) on tracked legs (N2, N2b)

Tracked NBA legs at mid ≥ 0.85 and width ≤ 5c, in the 55 games that have any as-of open main line (Dec 16–26, 2,705 legs):

| Cell | Open line | Legs | Hit % | Mid | Hit − mid (SE) |
|---|---|---:|---:|---:|---:|
| All | yes | 1,325 | 92.8 | 90.5 | **+2.2** (0.8) |
| All | no | 1,380 | 90.4 | 90.7 | −0.3 (0.9) |
| NO ceiling | yes | 867 | 93.2 | 90.7 | +2.5 (0.9) |
| NO ceiling | no | 1,010 | 91.2 | 91.0 | +0.1 (1.0) |
| Std YES | yes | 458 | 91.9 | 90.1 | +1.8 (1.5) |
| Std YES | no | 370 | 88.1 | 89.7 | −1.6 (1.7) |
| Dec 16–18 | yes / no | 482 / 657 | | | +3.6 (1.1) / +0.7 (1.2) |
| Dec 21–26 | yes / no | 843 / 723 | | | +1.5 (1.1) / −1.3 (1.2) |
| Std YES, Dec 21–26 | no | 190 | 86.3 | 89.5 | −3.2 (1.9) |

Confound controls:

| Control | Difference, open-line minus no line |
|---|---:|
| Within game (54 games with both kinds) | **+3.6 pp (SE 1.5)** |
| NO ceilings within game | +4.6 (1.7) |
| Std YES within game | +3.5 (2.7) |
| Within game × stat family × mid band (462 strata, 1,802 legs) | +3.2 |
| By family: threes / rebounds / points / assists | +4.1 / +3.7 / +2.1 / 0.0 |
| By band: 85–88 / 88–91 / 91–94 / 94–97 / 97+ | +5.8 / +1.1 / +2.7 / +0.7 / −1.7 |
| By date (7 dates) | Open-line legs ahead on all 7 |

The flag is as-of: the open book is stamped about 12 h before tip, before every Kalshi quote it is paired with. So it is not the close look-ahead that weakened S658-1.

The likely mechanism is availability. Books post early lines on players they expect to play normal minutes, while a player with no line 12 h out carries more minutes risk than his Kalshi mid shows. This matches CLA-686 §4.3, where every player with an open line out-hit the mid.

### 3.3 Decision-time replay: the open-line flag on placed legs (N5)

Placed NBA legs at ask ≥ 0.85 in the same 55-game universe, unique by ticker and side, scored against the placement ask:

| Class | Open line | Legs | Games | Hit % | Ask | Hit − ask (SE) |
|---|---|---:|---:|---:|---:|---:|
| All | yes | 124 | 17 | 90.3 | 91.4 | −1.1 (2.5) |
| All | no | 470 | 15 | 92.1 | 91.3 | +0.8 (1.5) |
| NO ceiling 85–96c | yes | 48 | 11 | 87.5 | 90.6 | **−3.1** (2.8) |
| NO ceiling 85–96c | no | 223 | 15 | 94.2 | 90.1 | **+4.1** (1.5) |
| `*PROT` YES < 96c | yes | 39 | 11 | 87.2 | 90.6 | −3.4 (6.0) |
| `*PROT` YES < 96c | no | 123 | 15 | 87.8 | 90.1 | −2.3 (2.9) |
| `*PROT` YES ≥ 96c | either | 29 | — | 100 | 97.6 | +2.4 |
| Std YES 85–96c | yes | 18 | 10 | 94.4 | 89.4 | +5.1 (5.7) |
| Std YES 85–96c | no | 42 | 12 | 81.0 | 89.2 | −8.2 (6.5) |

Reading:

- **The flag reverses inside the set the placer selects.** CLA-686 §7.5 set the bar that a lead must beat the mid among placed legs, and this one fails it: −1.9 pp overall and −7.2 on NO ceilings. The placed universe is small (15–17 games), but the sign is clearly wrong.
- The only cell that points the right way is standard YES, at +5.1 against −8.2. Standard YES player props are vetoed anyway (they must be `*PROT`), and among `*PROT` YES the flag shows nothing (−3.4 against −2.3).
- **Pattern across briefs.** S658-1 (CLA-686) and the open-line flag (this brief) both carry about 3–6 pp at the tracker's last quote and nothing at the placement decision. Two explanations fit:
  - The tracker's last quote is later and staler than the price the placer paid, and the placer already uses the same information (CLA-686 §4.5: unflagged placed legs 1.5–3 h out beat the ask by +4.5).
  - Placed legs are a non-random subset in which the flag's population is different.
- Either way, **rule M-1: a lead is evaluated only at the placement re-quote**. Tracker-last-quote results are screening evidence and never promotion evidence.

### 3.4 Placement lead time (N3)

Unique placed legs at as-of mid 85–98c, pregame, width ≤ 5c:

| Sport | Lead before tip | Legs | Games | Quote age (min) | Hit − as-of mid (SE) | Hit − paid ask (SE) |
|---|---|---:|---:|---:|---:|---:|
| NBA | 0–0.5 h | 232 | 21 | 90 | +1.8 (1.7) | +0.8 (1.7) |
| NBA | 0.5–1.5 h | 398 | 38 | 98 | +3.9 (1.6) | **+3.0** (1.5) |
| NBA | 1.5–3 h | 236 | 30 | 118 | +1.1 (2.0) | +0.3 (2.0) |
| NBA | 3–6 h | 248 | 19 | 109 | −1.6 (2.2) | **−2.3** (2.2) |
| NHL | 1.5–3 h | 36 | 11 | 97 | −3.5 (5.6) | −4.3 (5.7) |
| NHL | 3–6 h | 67 | 16 | 83 | +0.3 (4.0) | −0.5 (4.0) |
| NCAAB | 6 h+ | 26 | 20 | 93 | −16.8 (9.2) | −18.0 (9.2) |

NBA and NHL combined, by half (hit − paid ask):

| Lead | Dec 1–14 | Dec 15–25 |
|---|---:|---:|
| 0.5–1.5 h | +7.2 (1.1), 80 legs | +2.2 (1.8), 341 |
| 1.5–3 h | +0.6 (1.7), 88 | −0.7 (2.7), 184 |
| 3–6 h | −1.2 (1.9), 260 | −5.1 (6.0), 55 |

NBA prop NO ceilings placed 0.5–1.5 h out hit 96.9% against a 90.5c ask (196 legs, +6.4, SE 1.0), which is the strongest single cell.

Reading:

- Placing late (after final injury reports, inside 90 minutes) looks better than placing 3–6 h early. That fits CLA-114 (Kalshi lags ESPN injury news by 10–20 minutes): a late placer sees the final status the early quote has not priced.
- The NBA contrast between 0.5–1.5 h and 3–6 h is 5.3 pp (z ≈ 2.0). It is not monotone, the 0.5–1.5 h Dec 1–14 cell comes from only 9 games, and the tip clock comes from the tracker (CLA-649 warns that Kalshi fallback starts are 3 h late; this extract uses the tracker `tip`).
- **It also conflicts with the standing order** ("prefer pregame tickets placed early after injury checks"). That order is about fill and RFQ availability as well as accuracy (CLA-399: reach peaks around 9:20 AM PT), so one z-2 cell does not overturn it.
- **T-LATE stays a shadow field** (`sh_lead_h`). Its promotion test is §7.2.

### 3.5 `*PROT` YES by ask band (N4)

Placed `*PROT` YES legs, all NBA, all from Dec 21–23 (the only dates with `*PROT` YES fills in this extract):

| Ask band | Legs | Hit % | Ask | Hit − ask |
|---|---:|---:|---:|---:|
| < 85c | 101 | 75.2 | 80.2 | −5.0 (SE 5.7, 14 games) |
| 85–88c | 68 | 80.9 | 85.9 | −5.0 |
| 88–91c | 84 | 89.3 | 89.2 | +0.1 |
| 91–94c | 92 | 80.4 | 92.0 | **−11.5** |
| 94–96c | 47 | 93.6 | 94.2 | −0.6 |
| **85–96c combined** | **291** | — | — | **−4.9 (SE 2.2, 24 games)** |
| 96–98c | 16 | 100 | 96.4 | +3.6 |
| 98c+ | 21 | 100 | 98.4 | +1.6 |
| **96c+ combined** | **37** | 100 | — | +2.5 |

This re-confirms CLA-276/296/686, with the same split on the newest placed fills. Protected star floors are admitted only at 96c+. When a star's 96c+ rung is not available, use a different star. Never use a cheaper `*PROT` rung on the same star.

### 3.6 Independence: same-game miss dispersion (N6)

Tracked and Dec 26 NBA legs at mid 85–97c, width ≤ 5c. Each player-game keeps one leg, the safest rung (highest mid). φ = Σ_g (misses − expected)² / Σ_g Σ p(1 − p). A value of φ ≈ 1 means independent, calibrated legs.

| Set | Games | Legs | Misses | Expected | φ |
|---|---:|---:|---:|---:|---:|
| One leg per player, all | 117 | 1,376 | 80 | 82.5 | **0.92** |
| Dec 3–14 | 48 | 593 | 43 | 35.7 | 0.99 |
| Dec 15–20 | 28 | 313 | 12 | 18.6 | 0.74 |
| Dec 21–26 | 41 | 470 | 25 | 28.2 | 0.94 |
| NO ceilings only | 117 | 1,070 | 64 | 62.2 | 1.01 |
| Std YES only | 111 | 306 | 16 | 20.3 | 0.80 |
| All rungs (several per player) | 117 | 5,970 | — | — | 1.06 |

Within a game, players' misses do not cluster. The extra dispersion appears only when several rungs of the same player are stacked, which is the nesting C1 already forbids. This agrees with CLA-348 and CLA-403 (NBA same-game NO ceilings are independent) and CLA-362 (same-player double misses 3.8x).

**Consequence: the per-game cap is kept for price and fill (CLA-372: game share above 25% costs about 0.43 in log fill), not for accuracy.** The per-player cap is the accuracy rule. NHL keeps its stricter team rule (CLA-385: one NO points leg per team), because NHL same-team point legs share goals.

---

## 4. Rule card

Status labels:

- **STANDING**: already in force and re-confirmed here.
- **PROPOSED**: needs Blaine's yes before it affects a live ticket.
- **SHADOW**: logged only; it never changes admission, rank or `p_leg`.

### 4.1 Leg admission (all Kalshi ladders: 100x, 250x, 500x, 1000x)

| # | Rule | Status | Evidence |
|---|---|---|---|
| A1 | `p_leg` = mid of a tight two-sided Kalshi quote, **re-quoted at submit** (quote age ≤ 300 s) | STANDING | Mid calibrated across 85–97c in every window (§3.1); CLA-382 A1; CLA-686 §7.1 |
| A2 | Admit if `p_leg ≥ floor` (Blaine's request, default 0.85) and width ≤ 5c | STANDING | No band floor above 85c: the 85–88c band swings ±5 pp between windows (§3.1) |
| A3 | Sport ∈ {NBA, NFL, NHL, NCAAF, MLB} on live tickets. NCAAB blocked; any other sport blocked | STANDING | NCAAB placed legs are under the paid ask in every band from 85c to 94c, by −2.5 to −4.4 pp (§3.1) |
| V1 | Veto ask ≥ 98c | STANDING | CLA-382 V1, CLA-404 (t 14) |
| V2 | Every YES player prop must be `*PROT`, and `*PROT` YES needs ask ≥ 96c | STANDING | 85–96c: −4.9 pp (291 legs, SE 2.2); 96c+: 37 of 37 hit (§3.5) |
| V3 | No in-play leg on a pregame ticket (G-INPLAY) | STANDING | CLA-375, CLA-715 |
| V4 | G-MOVE uses the **own market** only. Block if the book's move in the leg's own market since the last Kalshi quote change is ≥ 2 pp against the leg. A missing feed is `NOT_EVALUATED`, never PASS | STANDING (CLA-686) | Game-total moves are not prop triggers (CLA-686 §4.7) |
| V5 | G-NEWS: hold on OUT, DOUBTFUL or GTD_NEW news with `ts ≤ t_x` until Kalshi re-quotes ≥ 20 min after it | STANDING (CLA-686 §6.1) | CLA-114 |
| V6 | NHL: goalie confirmed before any NHL leg is final (G-GOALIE) | STANDING | CLA-110, CLA-378 |
| V7 | **Never admit, up-rank or raise `p_leg` on a sportsbook gap (S658-1) or an open-line flag** | STANDING (re-confirmed twice) | Both fail at placement (CLA-686 §4.5; §3.3 here) |
| M-1 | **Any new lead must be scored at the placement re-quote** (fresh mid, book `last_update` ≤ 300 s). Tracker last-quote results are screening only | PROPOSED (method rule) | Two leads in a row flipped sign between tracker and placement (§3.3) |

### 4.2 Ranking and multiplier efficiency

| # | Rule | Status | Evidence |
|---|---|---|---|
| R1 | Rank admitted legs by κ = ln(ask)/ln(p_leg), highest first; tie-break by `p_leg` | PROPOSED (CLA-382) | At a fixed 0.5c half-spread, κ is 0.96 at 87c and 0.91 at 95c (at 1c it is 0.92 and 0.83), so κ order uses 85–89c legs first. That is safe because those bands are calibrated (§3.1) |
| R2 | Report the ticket's spread drag `D = ∏mid / ∏ask`. Re-quote any leg whose half-spread is above 1.5c before keeping it on a 250x+ ticket | PROPOSED | The Dec 26 100x example has D = 0.58, which loses 42% of expected value before RFQ (§5.1) |
| CAP-1 | **Build a rung only if the eligible pool reaches its nominal multiplier with one leg per player and the game cap.** Otherwise, do not build it. Never fill the gap with tighter rungs, second legs on a player, sub-96c `*PROT` or NCAAB | PROPOSED | Dec 26 NBA: 100x took 66 legs, 250x took 89, and 500x and 1000x were unreachable (303x maximum) (§5.1). CLA-716: long tickets fall short only through these fillers |
| SH-1 | `sh_open_line_asof`: does the player have an as-of open main line? | SHADOW | Tracked +3.6 within game (z 2.4); placed −1.9 (§3.2–3.3) |
| SH-2 | `sh_s658_flag`: calibrated alt book ≥ mid + 3 pp at `t_x` | SHADOW (CLA-686) | Null at placement |
| SH-3 | `sh_lead_h`: hours from submit to tip | SHADOW | NBA 0.5–1.5 h +3.0 against 3–6 h −2.3 (z ≈ 2.0) (§3.4) |

### 4.3 Exposure caps and independence

| # | Rule | Status | Evidence |
|---|---|---|---|
| C1 | One leg per player per ticket. If that player's safest rung is at its exposure cap, **switch to a different player; never drop to a tighter rung** | STANDING | Same-player stacking is the only source of extra dispersion, φ 1.06 against 0.92 (§3.6). Double misses run 3.8x (CLA-362) |
| C2 | Game share ≤ 25% of a ticket's legs; ≤ 2 line or total legs per game | PROPOSED (CLA-382 C2) | A price rule. Same-game player misses are independent (φ 0.92), so no accuracy cap is needed (§3.6) |
| C3 | NHL: at most 1 NO points leg per team | STANDING (CLA-385) | Same-team double misses 2.3x |
| C4 | Across waves: pairwise leg overlap between two tickets ≤ 50%, and each wave uses a distinct `--label` | PROPOSED (CLA-391, CLA-293) | Waves with overlap ≥ 0.5 keep η 0.84 |
| C5 | Per-player open exposure across waves defaults to 1 ticket per slate (the builder's `max_per_player`). Raising it is Blaine's call | PROPOSED (operator default, not evidence-based) | Supports C1 and the switch-player rule |
| C6 | Stakes: flat dollars per ticket at Blaine's request (the placer default is $5, so always pass `--stake`). No conviction or Kelly sizing | STANDING | CLA-194/195 |

### 4.4 Per leg family

| Family | Inclusion | Vetoes | Notes from this pass |
|---|---|---|---|
| **Protected star floors (`*PROT` YES)** | Ask ≥ 96c, width ≤ 5c, star confirmed active after the final injury report | Sub-96c `*PROT`; any standard YES prop; a cheaper rung on the same star | 37 of 37 placed at 96c+ hit; 85–96c −4.9 pp. The open-line flag adds nothing among `*PROT` YES (§3.3) |
| **NO ceilings (player)** | Mid ≥ floor, width ≤ 5c, the safest rung per player | Tightening to a lower ceiling when the safer rung is capped (switch players instead); ask ≥ 98c | Calibrated at 85–94c at placement (§3.1). No book gap or open-line flag changes selection |
| **Right-tail breakouts** | Not admissible on Kalshi tickets unless they come as `*PROT` YES at 96c+ (in practice almost never) | Any breakout YES under 96c | Ladder breakouts are calibrated at the mid (CLA-378). The mirror bucket in CLA-686 is essentially empty |
| **Tail-total and spread boosters** | Total **NO** tail legs only (for example NHL NO Over 9.5 goals with goalies confirmed); ≤ 1 booster per game; own-market G-MOVE PASS | Spreads as boosters (CLA-403: −4.4 shadow); a game-total move as a prop trigger | Total NO is the only class that has beaten the ask (CLA-403 +6.7, CLA-381 z 2.1). Still unpromoted. No new evidence here |
| **Dabble 16** | Exactly 16 legs, one per player, ≤ 2 per game, ranked by tight mid (or no-vig implied), mid ≤ 0.97 | NCAAB; any non-core sport; model-edge ranking; padding with legs below the floor | If fewer than 16 eligible legs exist, do not pad; report it to Blaine. Worked example in §5.3 |

### 4.5 Pre-bet and post-mortem audit

- **Pre-bet:** write an immutable snapshot of every leg's shadow row (§6.3) at `t_x`. Block on any BLOCK gate. `PASS_WITH_NE` is never placed without Blaine's explicit override. Never use `--skip-audit`.
- **Post-mortem order** (CLA-686 v2, unchanged):
  1. In-play at fill.
  2. News after `t_x`.
  3. Own-market book move after `t_x`.
  4. Kalshi steam that was not acted on.
  5. Variance.
- **Post-mortem additions:** grade each leg against its submit mid and its last pre-tip mid (CLV, CLA-382 P1), and log `sh_open_line_asof` and `sh_lead_h` so the §7 tests accumulate.

---

## 5. Worked examples

### 5.1 Dec 26 NBA pool: ladders under the rule card (N7)

The pool is the Dec 26 NBA tracked legs: 8 games and 94 players, each with one safest NO-ceiling rung at ask 85–97c and width ≤ 5c. The mean mid is 93.2% and the realized hit rate was 94.7%. No `*PROT` quotes are on disk for that slate, so no protected anchors could be added.

The legs are ordered by κ. The game cap is 25% of the legs the target needs at a typical 91c (12, 14, 16 and 18 legs for the four rungs). The nominal multiplier is 1/∏ask, before any RFQ haircut.

| Target | Legs | Nominal | Mean ask | P(win) at mid | P(win) at ask | Spread drag D | Largest game share | Realized misses (expected) | Result |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 100x | 66 | 104x | 0.932 | 0.56% | 0.97% | 0.58 | 10/66 | 5 (4.96) | lost |
| 250x | 89 | 257x | 0.940 | 0.17% | 0.39% | 0.44 | 14/89 | 5 (6.13) | lost |
| 500x | — | 303x max | — | — | — | — | — | — | **not built (CAP-1)** |
| 1000x | — | 303x max | — | — | — | — | — | — | **not built (CAP-1)** |

The first three κ-ranked legs were LAC A. Gordon assists NO 6+ (ask 0.87, mid 0.865, κ 0.960), MEM Z. Edey rebounds NO 12+ (0.89 / 0.885, 0.954) and POR T. Camara assists NO 4+ (0.89 / 0.885, 0.954). All three hit.

Lessons:

- **The half-spread is the main cost on long tickets.** At 66 legs, a mean half-spread of about 0.8c (mean ln(ask/mid) ≈ 0.0083) compounds to D = 0.58. Re-quoting wide legs (R2) and preferring 1c-wide quotes matter more than any signal tested in this family.
- **A single-sport slate caps reachable multipliers.** 500x and 1000x need multi-sport slates (NBA + NHL + NFL) or `*PROT` anchors at 96c+, never extra rungs on the same players.
- Expected misses at 100x are about 5, which is why one-miss-pays-zero (CLA-401) makes these tickets close to lottery tickets at the mid. Sizing stays flat dollars.

### 5.2 Hand example: switch player, not rung (C1)

Blaine asks for two 100x waves at $2.50 each. Wave 1 used Player A's safest points NO ceiling, NO 25+ at mid 0.93. In wave 2, Player A has reached `max_per_player = 1`.

- Wrong: add Player A NO 20+ (mid 0.86). It is a tighter rung, and its misses nest with wave 1's leg.
- Right: skip Player A and take the next κ-ranked player, for example Player B NO 15+ at mid 0.92, in a different game if game share allows.

Wave 2's leg overlap with wave 1 must stay ≤ 50% (C4).

### 5.3 Dabble 16 from the same pool

The slip takes the top 16 legs by mid, one per player and at most 2 per game. It uses all 8 games, with a mean mid of 0.961 and a lowest mid of 0.95. P(16/16) at the mid is 52.6%. Realized: 15 of 16 hit, so the slip lost by one leg.

The rule card did not change the slip. The same 16 are chosen with or without the shadow fields, and none of them carried an as-of open-line flag on Dec 26. That is a coverage gap: the Dec 26 open-line rows were not stamped as-of, so on that slate the shadow field could not have been filled.

### 5.4 Hand example: a booster that is blocked

An NHL game has NO Over 9.5 goals at 92c with a 2c width, both goalies confirmed and an own-market total move of +0.5 goals toward the Over after the last Kalshi quote change (+2.4 pp against the NO).

G-MOVE blocks it. If the booster feed has no own-market stamp, the leg is `PASS_WITH_NE` and is not placed without Blaine's override. A DraftKings game-total move on an NBA game never blocks an NBA *prop* (CLA-686 §4.7).

---

## 6. Specification

### 6.1 Feature definitions

| Feature | Definition | Source at `t_x` |
|---|---|---|
| `mid` | `(ask + bid)/2` from the submit re-quote; null if `bid ≤ 0` | Kalshi orderbook GET at `t_x` |
| `width` | `ask − bid` | same |
| `quote_age_s` | `t_x − quote_ts` | same |
| `p_leg` | `mid` (never a book, model or flag) | — |
| `kappa` | `ln(ask)/ln(p_leg)` | — |
| `lead_h` | `(tip_ts − t_x)/3600`, with tip from the ESPN schedule (not the Kalshi fallback start, CLA-649) | schedule |
| `own_market_move` | book move in the leg's own market since the last Kalshi quote change, signed against the leg, in probability units | as-of book with `last_update ≤ 300 s`; else null |
| `open_line_asof` | the same game and player has a main-line book row whose open snapshot is stamped before `t_x` and at least 6 h before tip | open-book snapshot |
| `s658_gap` | calibrated alt-Over book (CLA-686 §6.1 corrected δ) − mid | as-of alt book |
| `spread_drag` | `∏ mid / ∏ ask` over the ticket's legs | — |

### 6.2 Builder pseudocode

```
rows = [evaluate(leg, t_x, floor) for leg in pool]          # gates A1–V6, fail closed
elig = [r for r in rows if r.verdict == PASS]                # PASS_WITH_NE needs Blaine's override
best = safest rung (max mid) per player in elig              # C1
cands = sort(best, key = (-kappa, -mid))                     # R1
for M in requested ladder:
    n_est = ceil(ln M / -ln 0.91); game_cap = max(3, floor(0.25 * n_est))
    ticket = greedy add over cands, skipping capped players (switch, never tighten),
             skipping games at game_cap and a 3rd line/total leg per game
    if nominal(ticket) < M: do not build (CAP-1); report to Blaine
    record spread_drag, shadow rows, pre-bet snapshot
dabble = top 16 by mid, one per player, ≤ 2 per game; if < 16 eligible, do not pad
```

### 6.3 Shadow schema `cla724.leg_rules_shadow.v1`

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla724.leg_rules_shadow.v1` |
| `leg_id`, `sport`, `game_id`, `player_key`, `market_class`, `is_prot` | — | identity |
| `ask`, `mid`, `width` | float | submit re-quote |
| `p_leg` | float | = `mid` |
| `kappa` | float | multiplier efficiency |
| `verdict` | enum | `PASS`, `PASS_WITH_NE`, `BLOCK` |
| `gate` | str | first BLOCK gate (`NON_CORE_SPORT`, `NCAAB_LIVE_EXCLUDED`, `NO_QUOTE`, `NO_TIP_CLOCK`, `IN_PLAY`, `YES_PROP_WITHOUT_PROT`, `PROT_YES_UNDER_96C`, `WIDE_QUOTE`, `STALE_QUOTE_REQUOTE`, `ASK_98C_PLUS`, `BELOW_FLOOR`, `G_MOVE_OWN_MARKET`, `G_NEWS`) |
| `not_evaluated` | list | gates whose inputs were missing |
| `rank_eligible` | bool | `verdict == PASS` |
| `sh_s658_flag`, `sh_open_line_asof`, `sh_lead_h` | bool / bool / float | shadow only |
| `outcome` | int or null | filled after settlement, never before |

### 6.4 Prototype

`CLA-724_scripts/cla724_leg_rules_lint.py` (about 230 lines, standard library, **not executed**) has four parts:

- `evaluate_leg()` runs the gates in the order of §6.3.
- `shadow_row()` writes the schema above.
- `build_ticket()` is the κ-ordered greedy builder with C1, C2, C5 and CAP-1. It returns `reached`, `nominal_mult`, `p_win_mid` and `spread_drag`.
- `dabble16()` builds the slip: exactly 16 legs, no padding.

`--selftest` holds 16 hand-checkable assertions. Examples: `*PROT` YES at 95c is blocked, 96c passes, a missing own-market feed gives `PASS_WITH_NE`, and 60 fixture legs at 0.91 reach 100x in 49 legs (0.91⁻⁴⁹ = 101x). Capped players are switched, never re-used.

It reads JSONL only and opens no database or network. It is not wired into `fast_parlay_placer.py` or `prewarm_pool.py`, and must not be until Blaine approves.

---

## 7. Promotion criteria

### 7.1 SH-1 open-line flag

1. **Scoring point:** the placement re-quote (M-1).
2. **Population:** every leg the rule card admits, placed or not, in games with as-of open-line coverage.
3. **Sample:** at least 400 flagged and 400 unflagged admitted legs across at least 15 slates. Hold out every third slate untouched.
4. **Statistic:** the within-game flagged − unflagged difference in hit − `t_x` mid, game-clustered, t ≥ 3.0 on the non-holdout slates, with the same sign on the holdout.
5. **Incremental:** it must also beat the mid **inside the placed set**. The current placed contrast is −1.9 pp, and that has to reverse.
6. **Use if it passes:** rank tie-break only. No `p_leg` change without its own reliability test (slope 0.9–1.1).

### 7.2 SH-3 late placement (T-LATE)

1. Paper-test single contracts: for the same leg, compare a 3–6 h submit with a 0.5–1.5 h submit, both re-quoted at submit.
2. Need ≥ 300 paired legs over ≥ 12 slates, a paired t ≥ 3.0 on hit − submit mid, and a fill check showing that late RFQ availability does not cost more than the gain (CLA-399 reach curve).
3. Any change to the placement-time standing order is Blaine's decision. This brief only supplies the test.

### 7.3 CAP-1 and R2

These are construction rules and carry no forecast claim. Promote them after one week of paper ladders shows:

- (a) no ticket built short of its rung;
- (b) spread drag recorded on every ticket;
- (c) no rise in fill failures.

---

## 8. Multiple-testing ledger (this brief)

About **187 cells** were inspected:

| Pass | Cells |
|---|---:|
| N1 band × sport, × half, × class | 47 |
| N1b band × window, × class | 25 |
| N2 open-line tracked cells | 18 |
| N2b controls (game, strata, family, band, date) | 29 |
| N5 placed open-line cells | 14 |
| N3 lead-time cells | 38 |
| N4 `*PROT` bands | 10 |
| N6 dispersion sets | 6 |

With CLA-658 (101) and CLA-686 (97), the family total is about 385. Holm at m = 385 needs |z| ≥ 3.8 for the strongest cell.

- **One cell nominally clears it:** NBA prop NO ceilings placed 0.5–1.5 h before tip, 196 legs at +6.4 against the ask (game-clustered SE 1.0, z 6.4).
  - It is a post-hoc slice of a 38-cell lead-time grid.
  - It rests on 26 games. A clustered SE from 26 clusters with only 6 misses is anti-conservative.
  - Its Dec 1–14 half rests on 9 games.
  - It compares against a stale as-of mid, which a late placer beats by construction (Maya 2).
  - It is not a leg rule a builder can use as it stands: leg quality does not change with submit time, only the information available does.
  - So it goes into the T-LATE paired test (§7.2), not into the rule card. Read as a contrast across all NBA classes, the lead-time effect is z ≈ 2.0.
- The next strongest cell is the placed no-open-line NO-ceiling complement (+4.1, SE 1.5). The open-line tracked lead is z 2.4 and fails the placement replay.

**No promotion.** Add these 187 cells to the program ledger. The 0.5–1.5 h NO-ceiling cell is flagged as the top candidate for the next paper test.

---

## 9. Maya (red team) and Sora (dreamer)

**Maya.**

1. *"N5 has only 15–17 games, so it cannot reject the open-line flag."* True: it cannot reject it at 95%. But promotion needs a placement-time t ≥ 3, and the placed point estimate has the wrong sign on NO ceilings (−3.1 against +4.1). The burden is on the lead. *It stays shadow, with the §7.1 test.*
2. *"N1 scores at a stale as-of mid (median age 61 min), so the placed legs' +0.8 against the ask is the placer seeing fresher prices."* Likely, and it is the reason for A1's re-quote at submit. It does not rescue any band floor: the 85–88c swing is present at both scoring points. *The rejection of an 88c floor stands.*
3. *"The lead-time cells could be in-play contamination near tip."* The filter requires `tip > now`, and the 0–0.5 h bucket (closest to tip) is weaker (+0.8) than 0.5–1.5 h. The tip clock is the tracker's, not Kalshi's fallback (CLA-649). *Open; addressed by the paired test in §7.2.*
4. *"φ 0.92 pools games with 5–15 legs. A blowout game could still sink a whole ticket."* Blowouts hit YES floors and NO ceilings in opposite directions, and the one-leg-per-player set mixes both. The NO-only φ is 1.01, so same-game NO ceilings do not cluster either (as CLA-403 found). *Stands for NBA. NHL keeps the per-team rule.*
5. *"The Dec 26 ladder example uses only NO ceilings and no `*PROT` anchors, so it understates reach."* Agreed. It shows the capacity rule; it does not forecast real tickets. Real 500x+ tickets need several sports (§5.1).

**Sora: three contrarian hypotheses for `research/dreamer/CONTRARIAN_BACKLOG.md`.**

1. **The placer as an information filter (survival framing).** Both tracker leads vanish inside the placed set. Model "placed" as a selection hazard driven by observable pool fields (lead, quote age, injury labels) and test whether the placer's residual (+4.5 at 1.5–3 h in CLA-686, +3.0 at 0.5–1.5 h here) is the open-line and S658-1 information under another name. If it is, the useful rule is "replicate the placer's filter at submit", not "add a flag".
2. **Spread drag as an options-style carry cost.** On a 66-leg ticket the half-spread costs more expected value than any signal adds. Treat each leg's `ln(ask/mid)` as carry and solve the ladder as a knapsack: maximise Σ ln p subject to Σ ln ask ≥ ln M with per-player and per-game caps. Test whether this beats greedy κ order on realized P(win) at equal nominal multiplier.
3. **Missing early lines as a minutes-risk detector for Dabble.** No Dabble grades after Dec 11 exist to test SH-1 on 16-leg slips. Paper-log `open_line_asof` on every Dabble candidate from the next slates, and test whether slips with zero no-line YES legs beat P(16/16) at the mid. Dabble pays on all 16, so a 1–2 pp per-leg edge compounds faster than on Kalshi fills.

---

## 10. Reproduction

All programs are in `CLA-724_scripts/README.md`, with check values. Files written:

- `CLA-724_scripts/README.md`
- `CLA-724_scripts/cla724_leg_rules_lint.py` (unexecuted)
- this report

Inputs were read only. No database, network, production file or Dec 27+ result was touched.

Related briefs: CLA-110, 114, 194, 276, 285, 296, 348, 362, 372, 378, 381, 382, 385, 391, 399, 401, 403, 404, 637, 643, 649, 658, 675, 676, 686, 715, 716.
