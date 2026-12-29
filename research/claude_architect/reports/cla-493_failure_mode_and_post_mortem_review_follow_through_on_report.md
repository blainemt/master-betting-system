# CLA-493 — Failure-Mode and Post-Mortem Review: follow-through on CLA-452 ("By Sport")

**Claude Architect, worker 3 · December 27, 2026, late evening PT · research and specification only.** I placed no bets, sent or accepted no RFQs, edited no production code, restarted no daemons, opened no SQLite database and made no git commits or pushes. No secret was read or printed.

**Scope:** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. Every graded row is from a game dated **December 26, 2026 or earlier**; the Dec 27+ holdout stays sealed.

**Tooling:** inline single-line `jq` over saved JSONL extracts. This runner refuses `python3`, `duckdb` and `jq -f`. The Python shadow writer in `CLA-493_scripts/` is a port and **was not executed**.

**Personas:** **Maya** (red-team) re-audits CLA-452's open items in §1, §2 and §5. **Devon** (builder) builds the walk-forward gate, the replays and the spec in §3, §4 and §9. **Sora**'s note on mechanisms is in §5.3.

---

## 0. Bottom line

1. **Protected settlements are coded correctly (Maya's CLA-452 open item: CLEARED).** The 25 unique void legs, including 14 `*PROT` YES legs settled at "protected pre-tipoff fair price", are *excluded* from `wf_plc`, not coded as misses. All 1,052 `y = 0` rows are real exchange misses (`kalshi_outcome = miss`). The sub-96c gap is **not** inflated by settlement coding.

2. **The sub-96c `*PROT` YES failure is a Dec 21–26 regime of the protected star-floor builder, not a stable price-class effect.**
   - Before Dec 21, NBA **standard** YES props at 90–96c (the class CLA-394 matched to PROT) ran **+0.3 pp on 428 legs** across three periods (+2.9, −1.7, −1.1). Below 90c they ran +1.3 pp on 622 legs.
   - From Dec 21, YES floors fell short on **every** slate (−1.8 to −7.4 pp, NBA) and at **every** reuse level (−5.4 pp even for single-use legs). Standard YES fell short in the same week (−5.7 pp at 90–96c, −8.8 pp below 90c).
   - The offered NBA YES universe in the same week was only **−2.1 pp at the ask** (−1.2 at the mid; 269 legs at 90–96c). That gives a **selection gap of about −4.5 pp** that did not exist before (−1.4 and +0.8 in the two earlier December periods).
   - **Consequence:** the 96c cut is a price proxy for one week of bad selection. Its only out-of-sample-style check (standard YES before Dec 21) is null. 96c+ is not a general safe harbour either: November standard YES at 96c+ went 42 of 45 (−3.6 pp).

3. **The selection mechanism cannot be identified from the logs, and that is an auditing failure.**
   - **None of the 544 late sub-96c NBA YES legs has an `injury_at_entry` record.** Before Dec 21, 244 of 625 did.
   - Only 53 of the 544 joined to a box score, so the post-mortem cannot attribute minutes or role on the very legs that failed.
   - Model edge (`cal_p − ask`) flips sign between windows: late −6.4 pp (edge < 0) against +1.0 (edge 0–3c); early +3.2 against −2.0. It is not a gate.

4. **A self-correcting rolling VF gate is null (two-sided).** The gate blocks a cell when its trailing 7-day shrunk value factor is below 0.97. It caught the NBA PROT slide from Dec 22 (419 blocked legs, −3.7 pp, z −2.08). It also blocked six other cells that then **won** (NCAAB YES +9.8, NFL NO ceilings +4.8, NCAAB NO +6.8). Blocked and passed legs both ran **−0.6 pp**. Cell residuals mean-revert, so no rolling cell gate.

5. **Ticket rescues come from two slates, and switching to keep length gives most of them back.**
   - The 16 rescues that come only from dropping sub-96c PROT legs all fall on **Dec 21 (5) and Dec 25 (11)**. The 10 NCAAB-only rescues fall on Dec 3–9.
   - Rescued tickets needed a median of **17** dropped legs. Re-filling them with fair substitutes to keep the multiplier turns 26 rescues into **7.6–14.9 expected clean tickets** (substitute hit rate 0.90–0.963).
   - **The fix works by shortening tickets, not by better legs** (agrees with CLA-456: tickets win at 5x or shorter).

6. **Tail-total NO 85c+ (CLA-452's booster lead) is consistent but weaker than reported.**
   - It was positive in all four periods: +5.5, +2.8, +5.3 and +8.8 pp.
   - The mirror side, YES on low total rungs at 85c+, sat at its ask (+0.1 and −1.7 pp). This fits a mechanism: the YES-taker longshot premium on Over tails.
   - **However,** rungs in the same game are nested outcomes. Weighted by leg, z = 2.82. With each of the 66 games weighted equally, the edge is **+4.1 pp, z 1.39**. Taking the lowest-ask leg per game gives 62/66 against 0.891, exact binomial p = 0.14. One game carried 10 legs.
   - **Verdict:** shadow only. Promotion must be judged per game, with at most one tail-total rung per game per ticket.

7. **Reuse gradient: mostly class mix.** Within cells, hit − ask by copies is +0.5 / −0.7 / −0.8 / −2.7 pp at 1 / 2–3 / 4–6 / 7+ copies (7+: z −1.0). The raw gradient was +0.1 to −4.5. Keep the BP-87 caps to limit **correlated ruin** (one miss kills many tickets), not to recover EV.

8. **Dabble:** the "more"-side lead keeps its sign out of sample: +12.7 pp on 32 legs to Nov 14, then +6.0 pp on 133 legs Dec 1–11 (z 1.29). It is a calibration offset in low-`pf` legs (more-side `pf` averages 0.58), not a better pick class. The most accurate 16-slip legs remain less-side legs with `pf` ≥ 0.75 (0.820 hit on 211 legs). Shadow only.

9. **Promotion: nothing promoted. No live change is recommended without Blaine's yes.**
   - The production grep still finds no 96c PROT floor in `preplacement_gate.py`, `fast_parlay_placer.py` or `prewarm_pool.py`.
   - The **highest-value change is an audit fix, not a model change:** require a logged injury check and a quote snapshot on every YES prop before placement (A1 in §9), and require 90% box-score join coverage before any post-mortem verdict (A2).

---

## 1. Maya: how protected settlements are coded (CLA-452 §10 open item)

| Source | Finding |
|---|---|
| `research/loss_autopsy/legs_all.jsonl` | 8,440 ticket-legs: 7,189 hit, 1,203 miss, 48 void |
| `*PROT` YES legs, by `result`/`kalshi_outcome` | Every row has `result == kalshi_outcome`. Voids: 17 ticket-legs. 14 carry `kalshi_value` "… protected pre-tipoff fair price"; 3 are "Cancelled" |
| `CLA-295_scripts/wf_plc.jsonl` (`kind=leg`) | 7,272 unique legs: 6,220 with `y = 1` and 1,052 with `y = 0`. **0 of the 25 unique void `ticker:side` keys appear** |
| `*PROT` YES misses with a box-score record | 37 of 203 (34 with minutes: 16 at 12–24, 18 at 24+). All were settled `miss` by Kalshi, so protection did not apply |

**Verdict:** a protected fair-price settlement is a refund, and it is correctly *excluded* from the leg-accuracy panel. The sub-96c gap is not a coding artefact. One ticket-level caveat remains: a voided leg still counts in `ticket_n_legs` in `legs_all`. Every ticket replay in this report filters `r != "void"` before counting.

---

## 2. Maya: is F1 (no `*PROT` YES under 96c) a price class or a regime?

### 2.1 Placed YES props by period (unique legs, game-clustered; `res_yes_floor_period.jsonl`)

Δ = hit − ask in percentage points. The four periods are chronological and not chosen after the fact. The first three precede the window where CLA-276 and CLA-296 found the 96c cut.

| NBA, ask band | Class | Nov 8–30 | Dec 1–10 | Dec 11–20 | **Dec 21–26** |
|---|---|---|---|---|---|
| < 90c | std YES | 259, +1.0 | 217, +1.9 | 146, +1.1 | 118, **−8.8** (z −1.73) |
| < 90c | `*PROT` YES | 11, −22.0 | — | — | 340, **−3.7** (z −1.39) |
| 90–96c | std YES | 166, +2.9 | 120, −1.7 | 142, −1.1 | 37, **−5.7** |
| 90–96c | `*PROT` YES | 1 | — | — | 271, **−6.7** (z −2.47) |
| 96c+ | std YES | 45, **−3.6** | 1 | — | 6, +4.0 |
| 96c+ | `*PROT` YES | 2 | — | — | 80, +2.6 (80/80) |

NFL: the only pre-Dec 21 YES props are November standard legs (71 legs below 90c, +3.7 pp). `*PROT` YES exists only from Dec 21 (below 90c 59 legs −20.1; 90–96c 17 legs −9.7; 96c+ 8/8).

**Reading:**
- Pre-Dec 21 standard YES at 90–96c pooled: **428 legs, +0.3 pp**. Below 90c: 622 legs, +1.3 pp. CLA-394 says the PROT gap is shared by standard YES matched on rung. If so, a fixed 96c class effect should have shown up in these 1,050 legs, and it does not.
- In Dec 21–26, **both** YES classes fail at every band under 96c. The common factor is the week and the builder (the `protected_yes_star_floor` strategy and tags such as `D21_PROT80_100`), not protection.
- The 96c+ cell is not a proven safe harbour. Late PROT went 80/80 (exact p 0.12 at a 0.974 ask), while November standard YES at 96c+ went 42/45 (−3.6 pp).

### 2.2 The late cell, split three ways (`res_late_yes_sub96_split.json`)

| Split | Rows |
|---|---|
| **By slate (NBA)** | Dec 21: 274 legs, −5.2 · Dec 22: 19, −1.8 · Dec 23: 220, −7.4 · Dec 25: 86, −6.8 · Dec 26: 167, −4.0 |
| **By slate (NFL)** | Dec 21: 21, −34.2 · Dec 25: 46, −0.9 · Dec 26: 33, −9.9 |
| **By copies on tickets** | 1: 369, −5.4 (z −2.14) · 2–3: 299, −8.5 (z −2.36) · 4+: 200, −4.6 (z −2.21) |
| **By series (NBA)** | PTSPROT 146, **−10.1** · ASTPROT 102, −7.1 · PRAPROT 34, −4.0 · REBPROT 209, −2.7 · 3PTPROT 120, −1.5 · std PRA 19, −21.1 · std REB 48, −9.6 · std PTS 35, −7.1 |
| **By series (NFL)** | RECYDSPROT 31, −25.3 · PASSYDSPROT 13, −25.1 · RECPROT 22, −9.4 · RSHYDSPROT 7, +18.6 |

- The failure is broad, with no single bad slate and no reuse gradient. It is worst on **points floors** (NBA) and **yardage floors** (NFL), the script-dependent counting stats (CLA-321, CLA-410).
- Rebound and three-point floors are closer to fair.

### 2.3 Placed against offered: the selection gap (`res_offered_nba_period.jsonl`)

The offered side is every NBA tracker YES prop in `CLA-103_scripts/panel_trk.jsonl`, placed or not (standard markets; the PROT mid equals the standard mid per CLA-303).

| NBA YES, 90–96c | Offered: n, Δ ask (Δ mid) | Placed: n, Δ ask | Selection gap |
|---|---|---|---|
| Dec 1–10 | 271, −0.3 (+0.5) | 120, −1.7 | −1.4 |
| Dec 11–20 | 313, −1.9 (−1.1) | 142, −1.1 | +0.8 |
| **Dec 21–25/26** | 269, −2.1 (−1.2) | 308, −6.6 | **−4.5** |

The offered NBA YES universe was mildly rich all month (−0.3 to −2.1 pp at the ask, −1.2 to +0.5 at the mid). The placed side matched it until Dec 20 and then fell 4.5 pp below it. **Passing on the offered legs cost nothing. The damage is on the placed side, and it is new.**

The offered NO side is a useful two-sided control. NO legs at 96c+ were −2.8 / +0.5 / −3.0 pp at the ask (−1.8 / +1.6 / −1.7 at the mid). At 96c+ the ask overstates the probability on both sides, which supports using the mid as `p_leg`.

### 2.4 What did the late builder select on? (`res_sub96_selection.json`, `res_sub96_inj_role.json`)

These tables cover sub-96c NBA YES props, unique legs from `legs_all`, voids excluded.

| Candidate selector | Before Dec 21 | Dec 21–26 | Verdict |
|---|---|---|---|
| Model edge `cal_p − ask` < 0 | 226, **+3.2** | 351, **−6.4** | Sign flips: not a gate |
| Model edge 0–3c | 241, −2.0 | 162, +1.0 | Sign flips |
| Model edge 3c+ | 4 | 23, −29 (small) | Too small |
| L10 side rate = 1.0 | 233, −1.0 | 9 | No late coverage |
| Season minutes 33+ ("star") | 153, +3.9 | 17, −0.7 | No late coverage |
| **`injury_at_entry` present** | **244 of 625** | **0 of 544** | **Audit gap** |
| Box-score join (minutes) | 608 of 625 | **53 of 544** (139 with minutes) | **Post-mortem gap** |

**Maya's reading:**
- In the late window the builder placed 351 sub-96c YES floors that its own model priced *below* the ask (`cal_p < ask`). Those lost 6.4 pp; the ones the model liked were fair. In the early window the same contrast ran the other way. This matches CLA-452 §3.2 (the model filter separates nothing) and CLA-460 (selection on a noisy model).
- The one feature that changed cleanly on Dec 21 is **audit coverage**: no injury record on any late sub-96c YES leg, and no box-score join for 90% of them.
- I cannot say from these logs whether the late failures were injury or minutes news, role changes or simple variance. CLA-462 found the same thing from the other direction: Dec 27 availability was UNVERIFIED for 85% of legs.

---

## 3. Devon: walk-forward self-correcting cell gate (two-sided; `res_vf_gate_wf_base.json`)

**Rule (pre-registered before running; one configuration only):**
- For each slate day D and cell (sport × class × side), take unique placed legs with games in [D−7, D−1].
- Compute VF_shrunk = (Σy + 20) / (Σask + 20).
- BLOCK the cell on day D if the window holds ≥ 50 legs and VF_shrunk < 0.97.

Grading uses day-D outcomes only, so nothing in the gate sees its own day.

| Decision | Legs | Games | hit | ask | Δ pp | z (game) | Brier at ask |
|---|---|---|---|---|---|---|---|
| BLOCK | 844 | 104 | .887 | .893 | **−0.6** | −0.43 | .0991 |
| PASS | 6,428 | 615 | .851 | .858 | **−0.6** | −1.15 | .1196 |

| Blocked cell | Days | Blocked legs: n, Δ pp |
|---|---|---|
| NBA `*PROT` YES | Dec 22, 23, 25, 26 | 419, **−3.7** (z −2.08) |
| NBA std YES | Dec 10, 26 | 117, −0.9 |
| NHL NO ceiling | Dec 11 | 93, −2.0 |
| NFL NO ceiling | Nov 22 | 77, **+4.8** |
| NCAAB YES line | Dec 3, 12 | 77, **+9.8** |
| NBA NO ceiling | Nov 14 | 35, +1.9 |
| NCAAB NO line | Dec 4 | 26, +6.8 |

**Two-sided verdict: null.**
- The gate would have caught the PROT slide one slate late. Dec 21 PROT legs were unblockable because the cell had no history.
- Elsewhere the gate blocked cells that then recovered. Across all blocked legs, Δ equals the pass group's Δ.
- Short-window cell residuals mean-revert (CLA-479, CLA-482). A rolling placed-only cell gate cannot replace a pre-registered rule. It is useful only as a **WARN** that prompts a human audit (§9.2, flag `cell_trailing_short`).

---

## 4. Devon: ticket replay, two-sided (`res_rescue_split.json`)

215 fully priced tickets, Dec 1–25, voids removed. "Rescued" means every miss on the ticket was a dropped leg.

| Rule | Tickets rescued | Where |
|---|---|---|
| Drop sub-96c `*PROT` YES only | 16 | Dec 21: 5 · Dec 25: 11 |
| Drop NCAAB only | 10 | Dec 3: 2 · Dec 4: 3 · Dec 8: 4 · Dec 9: 1 |
| Drop both (CLA-452 F1 + NCAAB) | 26 (+1 already clean) | Dec 1–15: 10 · Dec 21–25: 16 |
| Also drop std YES props | 43 | — |

- **Slate clustering:** every PROT rescue sits on two slates. As CLA-482 and CLA-485 found, a date-clustered t on these rescues is about 1.5 ("TWO_SLATE"). The rescue count is not independent evidence.
- **Switch instead of drop (combo multiplier efficiency).** The 27 tickets clean after the drop shed a median of 17 legs (range 0–44). Re-filling each dropped leg with a fair substitute at hit probability p_sub keeps the posted multiplier but multiplies each ticket's clean chance by p_sub^k:

| p_sub (substitute class) | Expected clean of the 27 after the swap |
|---|---|
| 0.90 (85c+ NO ceiling) | 7.6 |
| 0.93 (mixed 90c+ fair legs) | 10.1 |
| 0.95 | 12.6 |
| 0.963 (in-sample tail-total NO rate) | 14.9 |

**Reading:**
- At fair substitutes (VF = 1), switching keeps EV per dollar unchanged but returns most of the realized rescues. The rescue mechanism is **shorter tickets**.
- This agrees with CLA-456: 10 of 561 tickets won, all at 5x or shorter. It also agrees with CLA-459: once the fixes are applied, tickets fall to 1–24x.
- So for **hit rate**, "drop" beats "switch". For **multiplier**, switching is only worthwhile with a substitute whose VF is above 1.0 out of sample, and none is proven (§5).
- The standing order still governs rung choice: when the safer ceiling rung is at its cap, switch to a different player, never to a tighter rung on the same player. Nothing here changes that.

---

## 5. Maya and Sora: tail-total NO 85c+ booster lead (`res_tail_total_wf.json`)

Placed game-total and team-total legs in NBA, NHL, NFL and NCAAF (NCAAB excluded), unique legs, `wf_plc`.

### 5.1 Chronological stability and mirror side

| Side, band | Nov 8–30 | Dec 1–10 | Dec 11–20 | Dec 21–26 |
|---|---|---|---|---|
| **NO, 85c+** (Over tail is a longshot) | 19, **+5.5** | 15, **+2.8** | 20, **+5.3** | 53, **+8.8** (z 2.95) |
| NO, < 85c | 45, −6.9 | — | 14, +0.7 | 37, +8.2 |
| YES, 85c+ (mirror: low-rung Over floor) | 62, **+0.1** | — | 1 | 56, **−1.7** |
| YES, < 85c | 107, +1.6 | — | 12, +5.1 | 24, −2.2 |

By sport (NO 85c+): NBA 70 legs on 34 games, +6.6 pp · NHL 31 legs on 28 games, +6.3 pp · NFL 5 legs on 3 games, +11.2 pp · NCAAF 1 leg.
By ask: 85–90c +7.8 (55) · 90–95c +5.8 (45) · 95c+ +4.6 (7).

### 5.2 Maya's effective-sample correction

| Weighting | n | hit | ask | Δ pp | Test |
|---|---|---|---|---|---|
| Per leg (CLA-452's basis) | 107 legs | .963 | .895 | +6.7 | game-clustered z **2.82**; exact binomial on legs p 0.010 |
| **Per game (equal weight)** | **66 games** | .939 | .898 | **+4.1** | z **1.39** |
| Lowest-ask leg per game | 66 | 62/66 | .891 | +4.8 | exact binomial **p 0.14** |

- Legs per game: 45 games with 1 leg, 12 with 2, 6 with 3, then single games with 4, 6 and **10** legs.
- Rungs in the same game are nested: if NO on Over 240.5 wins, every higher rung wins too. So the game is the unit of evidence.
- The four misses are DEN team total 135 (Nov 22, 86c), NHL CHI-PIT 8 (Dec 8, 93c), NBA UTA-BOS 244 (Dec 18, 85c) and NBA SAC-ORL 237 (Dec 21, 88c).

**Verdict:** the sign is stable in every period and both sports, and the mirror side is at its ask. On a per-game basis it is **z 1.4, not 2.3–2.9**. That is short of the t 3.0 bar by a wide margin. **Shadow only.** CLA-482's "+9.2 pp OOS z 2.86" should be re-read on a per-game basis before anyone cites it.

### 5.3 Sora: mechanism note

The asymmetry (NO on the Over tail beats its ask; YES on the low-rung floor does not) is what a **YES-taker longshot premium** predicts. Retail buyers overpay 5–15c YES contracts on "shootout" totals, so the NO side is cheap. This is the favourite-longshot bias, documented for prediction markets and consistent with CLA-474 (YES-taker selection).

Testable prediction, logged for the exploration ledger:
- The premium should be largest on nationally televised and holiday slates, where retail flow is heaviest.
- It should be absent on low-attention games.

The slate tag is pre-bet information, so this can be tested in shadow without touching results.

---

## 6. Reuse: class mix against a true gradient (`res_reuse_within_cell.json`)

Unique legs in `wf_plc` by number of tickets carrying the leg (`copies`). "Within cell" subtracts each sport × class × side cell's mean residual first.

| Copies | Legs | Raw Δ pp | Within-cell Δ pp | z (game) |
|---|---|---|---|---|
| 1 | 4,514 | +0.1 | +0.5 | 0.89 |
| 2–3 | 2,045 | −1.5 | −0.7 | −0.79 |
| 4–6 | 544 | −2.3 | −0.8 | −0.52 |
| 7+ | 169 | −4.5 | −2.7 | −1.01 |

- Inside NBA `*PROT` YES alone the gradient is flat: +1.3 / −2.3 / +1.6 / +0.8.
- About 60% of the raw gradient is class mix: heavily reused legs were sub-96c PROT and NBA standard YES legs. This agrees with CLA-488.
- The residual −2.7 pp at 7+ copies is not significant.
- **The real cost of reuse is variance.** One 85% leg on 15 tickets turns a 15% miss into 15 dead tickets at once (CLA-479: 5+ reuse legs caused 28% of kills). Keep the BP-87 caps (YES on at most 2 tickets per slate, NO on at most 1) as a **ruin control**.

---

## 7. Dabble 16-leg accuracy: side lead walk-forward (`res_dabble_side_wf.json`)

Source: 844 graded in-slip legs (NBA, NHL and NFL, `in16 == true`, with `pf`) from `CLA-088_scripts/legs_u.jsonl`, Oct 21–Dec 11. z is clustered by game event.

| Side | Oct 21–Nov 14 | Nov 15–30 | Dec 1–11 (out of sample) |
|---|---|---|---|
| less | 312, **−7.7** (z −2.49) | 151, +2.1 | 211, +2.5 |
| **more** | 32, **+12.7** | 5, −24.9 | 133, **+6.0** (z 1.29) |

| Band of `pf` | More side | Less side |
|---|---|---|
| < .55 / < .65 | 53, +12.3 | 283, −2.3 |
| .55–.65 / .65–.75 | 81, +4.2 | 180, −3.2 |
| .65+ / .75+ | 36, +2.4 | 211, −1.5 (**hit .820**) |

- The "more" lead keeps its sign out of sample (Dec, both NBA +7.2 and NHL +5.0). The size shrinks as `pf` rises, which looks like **underconfidence at low `pf`** (shrinkage toward 0.5 in the more-side model) rather than a better side.
- For 16-leg accuracy the lever is unchanged: **rank by probability**. A slip of 16 legs at 0.82 hits with probability 0.042; at 0.67 it is 0.0016.
- The less side at `pf` ≥ 0.75 is the only large, accurate pool here.
- November's `manifest_model_p` source ran −5.1 pp (296 legs). The December `p_est`/blend sources are calibrated (+1.0, +8.2). The bad era is retired.
- **Shadow rule D1:** log `pf_more_adj = pf + 0.5·(0.60 − pf)₊` beside `pf`, and grade the rank order forward. No sport quota; still exactly 16 legs; NHL slips still wait for the 2:30 PM PT goalie and injury reports.

---

## 8. What would have raised ticket hit rates: two-sided summary

| Candidate fix | Missed legs it removes | Passed winners it costs | Out-of-sample status | Verdict |
|---|---|---|---|---|
| F1: no `*PROT` YES < 96c | Late −5 to −18 pp cells | Pre-Dec 21 std YES < 96c were **fair** (1,050 legs, +0.3 to +1.3 pp) | Regime-only; rescues on 2 slates | Keep in **shadow**; re-frame as a builder audit (A1) |
| NCAAB off live tickets | −3 to −6 pp selection | Offered NCAAB ML/spread YES were fair | Already live policy | **Keep** |
| Rolling cell VF gate | 419 late PROT legs | 425 legs in recovering cells | Walk-forward null | **Reject** |
| Model-edge gate (`cal_p ≥ ask`) | Late `edge<0` −6.4 | Early `edge<0` +3.2 | Sign flips | **Reject** |
| Drop instead of switch | 26 tickets | Multiplier 193x → ~52x | Mechanism is length | Use for **hit rate**; ladder rungs above ~25x stay low-probability |
| Tail-total NO 85c+ booster | — | — (mirror side at ask) | Per game z 1.39 | **Shadow**; at most 1 rung per game |
| BP-87 reuse caps | Correlated kills | Little EV (within-cell null) | Mix-adjusted null | **Keep** as a ruin control |
| Dabble more-side adjust | — | — | OOS sign holds, z 1.29 | **Shadow** (D1) |

---

## 9. Implementable spec (shadow only; nothing blocks live placement)

### 9.1 Feature definitions (computed pre-bet from the quote snapshot used for the ticket)

| Feature | Definition |
|---|---|
| `sport` | League from the series prefix. `cbb` maps to `ncaab`, `cfb` to `ncaaf`. Reject anything outside {nba, nfl, nhl, ncaab, ncaaf, mlb} |
| `cls` | `prot_floor_yes` if the series contains PROT and side = yes. `game_line` if the series contains GAME, SPREAD, TOTAL, WINMARGIN, 1H or 1Q. Otherwise `prop_no_ceiling` (NO) or `std_prop_yes` (YES) |
| `p_leg` | `(bid+ask)/2` if bid ≥ 0.30, else the ask (CLA-470 empty-book rule) |
| `prot_yes_sub96` | `cls == prot_floor_yes and ask < 0.96` |
| `yes_prop_not_prot` | `cls == std_prop_yes`. Standing orders make `*PROT` mandatory on YES props |
| `yes_prop_no_injury_log` | YES prop and no injury-source record with a timestamp ≤ `quote_ts` (official report edition and ESPN status) |
| `tail_total_no85` | `cls == game_line`, side no, series contains TOTAL (team totals included), ask ≥ 0.85, sport ≠ ncaab |
| `tail_total_same_game_dup` | `tail_total_no85` and an earlier leg on the same ticket has the same game key. Keep the safest rung only |
| `uses_on_slate` | 1 + earlier same-slate tickets holding the same PROT-stripped `ticker:side` |
| `reuse_over_cap` | `uses_on_slate` > 2 (YES) or > 1 (NO), the BP-87 caps |
| `cell_trailing` | Trailing 7-day unique placed legs in sport × cls × side: n and Δ pp (hit − ask). WARN when n ≥ 100 and Δ ≤ −3 pp. WARN only; §3 shows it is null as a gate |
| `sel_gap_asof` | Trailing 7-day placed Δ at the mid minus offered Δ at the mid in the same sport × family × side × band. Requires the offered-side panel (A3). WARN at ≤ −3 pp with both n ≥ 100 |

### 9.2 Shadow rules (pseudocode)

```
for each candidate ticket T on slate S (pre-bet, after injury checks):
  for leg L in T:
    if non_core_sport or live_excluded_sport:                      action = drop
    elif yes_prop_not_prot or prot_yes_sub96 or reuse_over_cap
         or tail_total_same_game_dup:                              action = drop_or_switch_player
         # switch order: different player's 96c+ *PROT floor -> independent tail_total_no85 from an
         # unused game -> 85c+ NO ceiling on a different player. Never a tighter rung on the same player;
         # if the safer rung is capped, switch player. If no candidate has VF_asof >= 1.00, DROP (shorter ticket).
    elif yes_prop_no_injury_log:                                    action = audit_block   # A1
    else:                                                           action = keep
    attach WARNs: cell_trailing_short, sel_gap_short
  write cla493.leg_shadow.v1 rows and one cla493.ticket_shadow.v1 row
```

Prototype: `CLA-493_scripts/cla493_shadow.py` (standalone, no production imports, **not executed**). `CLA-493_scripts/vf_gate_wf.jq` documents the §3 walk-forward. The runner refused `jq -f`, so the run used the identical inline program recorded in the README.

### 9.3 Audit fixes (highest priority, independent of model changes)

- **A1. Injury and quote evidence on every YES prop.** No YES prop leaves the builder without an `injury_at_entry` record timestamped before `quote_ts`. Dec 21–26: 0 of 544 late sub-96c NBA YES legs had one. Shadow: count and WARN. Live: Blaine's call.
- **A2. Post-mortem coverage floor.** A post-mortem verdict on a cell needs a box-score join (minutes, DNP, final) on ≥ 90% of its graded legs. Late cell coverage was 10% (53/544) for season minutes and 26% (139/544) for minutes.
- **A3. Offered-side panel for PROT and totals.** Archive every `*PROT` YES and game-total quote offered by `prewarm_pool.py`, with bid, ask and timestamp, so `sel_gap_asof` and the tail-total two-sided check become measurable. CLA-452 §11 asked for this and it is still missing.

### 9.4 Shadow-output schemas

**`cla493.leg_shadow.v1`** (one row per leg, written before placement):
```json
{"schema":"cla493.leg_shadow.v1","slate_date":"YYYY-MM-DD","ticket":"<label>","ticker":"KX...","side":"yes",
 "sport":"nba","cls":"prot_floor_yes","ask":0.93,"bid":0.91,"p_leg":0.92,"uses_on_slate_incl_this":1,
 "cell_trailing":{"ck":"nba|prot_floor_yes|yes","n":271,"d_pp":-6.7},
 "flags":{"non_core_sport":false,"live_excluded_sport":false,"yes_prop_not_prot":false,"prot_yes_sub96":true,
          "yes_prop_no_injury_log":true,"reuse_over_cap":false,"tail_total_no85":false,
          "tail_total_same_game_dup":false,"cell_trailing_short":true},
 "shadow_action":"drop_or_switch_player","quote_ts":"ISO-8601","graded":null}
```

**`cla493.ticket_shadow.v1`** (one row per ticket):
```json
{"schema":"cla493.ticket_shadow.v1","slate_date":"YYYY-MM-DD","ticket":"<label>","stake_usd":2.50,
 "n_legs":24,"n_keep":17,"n_flag":{"prot_yes_sub96":5,"yes_prop_no_injury_log":5,"tail_total_same_game_dup":1},
 "exp_miss_mid":3.1,"p_clean_mid":0.041,"p_clean_mid_after_drop":0.12,"fair_multiple_after_drop":8.3,
 "verdict_shadow":"WARN"}
```
Grading is appended later as `graded: {y, settled_ts}`, only after the Dec 27+ holdout is released.

### 9.5 Promotion criteria (all must hold; Blaine signs off; Backtest 05 stays first)

1. **Forward window.** At least 10 slates after the holdout release, with one untouched slate block held back as the final holdout. Paper-test on single contracts first.
2. **F1 (sub-96c `*PROT` YES).** Forward unique legs at hit − ask ≤ −3 pp with game-clustered t ≤ −3.0, **and** a **date-clustered** t ≤ −2.0, so no two-slate result qualifies. 96c+ PROT legs must not run below their ask (Δ ≥ −1 pp).
3. **Regime test for F1.** Standard and PROT YES must fail together, and the selection gap against the offered side must be ≤ −3 pp. If the offered side fails equally, the issue is market pricing and the rule is a price rule. If only the placed side fails, the fix belongs in the builder (A1), not a price cut.
4. **F3 (tail-total NO 85c+).** Judged per **game**, at most one rung per game: Δ ≥ +2 pp with t ≥ 3.0, separately for NBA and NHL. NHL legs must also pass the goalie, xG and referee screen. The YES mirror must stay within ±2 pp of its ask, which is the mechanism check.
5. **Dabble D1.** Forward 16-slip legs with `pf` < 0.60 on the more side: Δ ≥ +3 pp, t ≥ 3.0, game-clustered.
6. **Ticket level.** Realized clean tickets after rules must not fall below the at-mid expectation (binomial lower tail p > 0.05), and shadow `p_clean_mid_after_drop` must be at least the pre-rule value on ≥ 60% of tickets.
7. **Ledger.** Every variant is counted. This brief adds about 190 looks (§10), taking the CLA-452 family to about 530, so the Bonferroni-equivalent bar is about |z| 3.8. Forward t ≥ 3.0 on pre-registered rules remains the operating bar.

---

## 10. Maya's red-team audit of this brief

- **Looks counted:** period table 36, offered table 18, late splits 31, selection features 20, injury/role 9, rolling gate 1 configuration (10 cell rows), rescue splits 5, swap scenarios 4, tail-total tables 22, Dabble tables 21 and reuse 8, for about **190**. No contrast here clears |z| 3.8. The largest are late NBA PROT 90–96c (z −2.47) and tail-total NO late (z 2.95, per leg).
- **Leakage:** none known. The rolling gate uses games strictly before day D. Period boundaries are calendar-fixed. No Dec 27+ result was read.
- **Proxy-price trap:** all placed Δ values are at the ask. At the mid they move about +0.5 to +1 pp toward zero (§2.3), and no sign changes.
- **Coverage bias:** the §2.4 selector table covers only legs with the feature present, so the late coverage collapse makes its late rows uninformative. That is reported as an audit gap, not as a finding about players.
- **Offered panel limits:** standard markets only (no PROT series), NBA props, NCAAB lines and NHL points. No NBA or NHL game totals, so the tail-total two-sided check rests on the mirror side, not on the offered universe (A3).
- **The swap table assumes substitute independence.** Same-game substitutes would lower p_sub^k further (CLA-457: same-player rho 0.32).
- **Ticket results** use `ticket_n_missed` with voids removed, never `ticket_won`, which counts cash-outs as wins.

---

## 11. Recommendations (research only; nothing changes without Blaine's yes)

1. **For Blaine:** treat the sub-96c protected-floor failure as a **builder audit problem first**. Shadow-log A1 (injury evidence on every YES prop) and A3 (offered PROT and totals archive) from the next slate. Keep F1 in shadow with the date-clustered promotion test in §9.5.
2. **Drop rather than switch** when a flagged leg has no substitute with an as-of VF of at least 1.00. Shorter tickets drove every rescue. The standing order still holds: never a tighter rung on the same player; switch players when the safer rung is capped.
3. **Tail-total NO 85c+:** at most one rung per game in shadow, graded per game. Re-state CLA-452's and CLA-482's z values on a per-game basis.
4. **Keep the BP-87 reuse caps and the NCAAB exclusion.**
5. **Reject** rolling cell VF gates and model-edge gates as selectors.
6. **Dabble:** exactly 16 legs, ranked by probability. Log D1 beside `pf`.
7. **Queue for Devon:** build the A3 archive reader and a per-game tail-total panel from `CLA-085_scripts/nba_feat.jsonl` and `CLA-084_scripts/feat.jsonl`, keyed to Kalshi rungs. **Queue for Maya:** rerun §2.3 on PROT series once A3 exists.

---

## 12. Files

All under `research/claude_architect/reports/CLA-493_scripts/`:
- `res_yes_floor_period.jsonl`: §2.1 YES props by sport, period, band and class
- `res_offered_nba_period.jsonl`: §2.3 offered NBA props by side, period and band (ask and mid)
- `res_late_yes_sub96_split.json`: §2.2 late cell by slate, copies and series
- `res_sub96_selection.json`, `res_sub96_inj_role.json`: §2.4 selectors and coverage
- `res_vf_gate_wf_base.json`: §3 walk-forward rolling gate
- `res_rescue_split.json`: §4 ticket rescues by rule and period, and dropped-leg counts
- `res_tail_total_wf.json`: §5 tail totals by side, band, period, sport and game duplication
- `res_reuse_within_cell.json`: §6 reuse, raw and within-cell
- `res_dabble_side_wf.json`: §7 Dabble side walk-forward
- `vf_gate_wf.jq`: §3 program (documented copy; the run used the inline equivalent)
- `cla493_shadow.py`: §9 shadow writer prototype (not executed)
- `README.md`: inputs and conventions
