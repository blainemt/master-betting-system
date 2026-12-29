# CLA-468 — Failure-mode and post-mortem review: "Top gaps we are NOT doing yet (prioritized)"

**Worker:** Claude Architect, worker 2 · **Written:** 2026-12-27, 11:01 PM–11:30 PM PT · **Status:** research/spec only. No bets, RFQs, orders, production edits, daemon restarts or commits. No SQLite database was opened.

**Personas:** Devon built the joins and flags. Maya red-teamed each one: a matched random-drop control, an offered-universe check against the mid, a fold split, and a re-test after today's rules. Sora's open questions are in §9.

**Topic source.** This brief takes the numbered list under "Top gaps we are NOT doing yet (prioritized)" in `research/discovery/external_models_gap_audit_2026-12-23.md` (13 items plus the joint-simulation and sharp-trader notes). CLA-189 already tested those ideas walk-forward on the *offered* universe. This brief asks the post-mortem question instead: on the tickets we actually placed, did any of these gaps cause misses? Would closing it have won tickets without passing up as many winners?

**Data window.** Graded games through 2026-12-26 only. The 2026-12-27+ holdout stays sealed: no file read here holds outcomes from Dec 27 or later.

---

## 0. Executive summary

1. **Nothing on the 13-item list improves ticket hit rates once today's rules are applied.** Today's rules are: Protected YES at 96c or more only, unprotected YES props retired, NCAAB off live tickets. After those cuts, the 261 remaining tickets have 5,553 priced legs. They missed **677 times against 663 expected from the ask (+14, about 2%)**, so the legs that survive the rules hit at their price.
   - Each gap flag was then re-tested on those surviving legs.
   - None rescued more tickets than a random drop of the same size, except the half-life upswing flag: 2 rescued against 0.24 expected by chance.
   - Those 2 rest on unpriced Protected copies that the real 96c rule would cut (§4b, trap 7) plus 3 NBA points NO ceilings, so this is not a systematic gap.
2. **Per-stat decay half-lives (gap 1, DARKO) had the strongest placed-leg failure signal, and the market prices it.**
   - The flag: the short-half-life projection sits ≥0.151 SD above the flat projection, in the leg's favour ("HL_UP").
   - Placed NBA ticket-legs with it hit **−14.6 ± 3.4 pp under the ask** (245 ticket-legs, both folds negative: −19.1 and −13.3).
   - On unique legs that is −7.7 ± 1.8 (135 legs); on points YES floors alone, −21.2 ± 3.7 (36 legs).
   - On the offered universe the same flag is **−1.1 ± 1.5 vs the mid** (372 legs). The market prices the trend. The placed-leg damage is **selection**: our engine already chases recent form and placed the upswing legs the market had correctly marked down. This matches CLA-460's "selection on a noisy model".
   - Of the HL_UP legs, 109 of 135 sit in the now-retired region: Protected YES under 96c and standard YES. They hit −9.6 ± 2.8 pp there. The 26 survivors hit at their ask (+0.1 ± 8.6).
   - **Verdict:** adopting short half-lives as an *edge* input would make tickets worse. Keep HL_UP as a guard lint on any request to re-open sub-96c Protected YES or standard YES, and shadow it on NO points ceilings.
3. **NHL starting-goalie probability (gap 2) runs the wrong way for a veto.**
   - Placed NHL NO ceilings against an opponent with a low walk-forward P(No.1 starts), under 0.42, hit **+6.6 ± 3.2 pp over the ask** (413 legs; +7.8 and +3.9 by fold).
   - When the opponent's backup actually started, NO ceilings hit +2.9 ± 2.2. When the No.1 started, −3.4 ± 2.4.
   - A low-prior veto after today's rules drops 433 ticket-legs with 30 misses against 55.2 expected, and rescues 3 tickets against **4.0 by chance**.
   - **Rejected as a veto.** The real risk is the opponent's goalie getting shelled (5+ goals against: −17.1 ± 2.3), which nobody can see before the game.
4. **The last-10 "traffic light" (gap 11) fails on Kalshi but is a shadow lead on Dabble.**
   - Kalshi red (≤8 of 10): placed −5.1 ± 4.1, and the folds disagree (−10.2, then −1.4). Universe −1.9 ± 1.7 vs the mid. Live survivors **+2.6 ± 3.5**. **0 tickets rescued** against 1.16 random.
   - Dabble NBA legs with ≤4 of the last 10 at the Dabble line: **15 of 36 hit (41.7%) against 58.7% implied**, about −17 pp and z ≈ 2. Both periods are low (11 of 24 late, 4 of 12 early).
   - Green (62.5% hit against 67.0% implied) is *worse* than yellow (67.1% against 61.8%), so the light is not monotone. Shadow-only swap rule (§6.4).
5. **Team-total anchoring (gap 4) is a sign-consistent but tiny lead.**
   - Points legs where the team-anchored probability sits ≥5.5c below the unanchored one: −12.7 ± 8.0 placed (66 ticket-legs; −4.0 and −21.3 by fold); live survivors −4.1 ± 8.9 (26 legs).
   - **0 tickets rescued.** Shadow flag only.
6. **Median-to-mean inversion (gap 5) would have vetoed winners.**
   - The 53 unique placed NBA tail rungs with an inversion price hit 98.0% (NO) and 94.6% (YES), above their asks of 91.6 and 91.3. Both readings priced them lower still: median 87.6 and 85.2, mean 91.2 and 82.0.
   - A median-below-ask-by-5c flag picks 45 ticket-legs hitting 91.1% at a 91.4c ask: no signal. **Rejected.**
7. **Per-stat model ≥9.4c under the ask ("QP_UNDER") fails its second fold.** Placed −6.4 ± 3.7 (−12.2, then −2.7); live 64 unique legs −2.2 ± 6.0 (−3.8, then +1.3); 0 tickets rescued. **Rejected.**
8. **The remaining gaps cannot change leg hit rates, or the repo has no data to test them.**
   - 3, talent-adjusted xG: no data, and the CLA-120 xG twin already fails on tail totals.
   - 6 and 8, recency-of-move weighting and no-news moves: CLA-113 and CLA-189 found the last mid calibrated after moves.
   - 7, maker NO tails: execution, and research workers may not send orders.
   - 9 to 13, UI features. **One exception is worth building:** gap 10's "fair price plus worst acceptable price" as two fields in the pre-bet audit. This puts the measured mid-is-the-leg-probability rule into the snapshot (§6.2).
9. **Prioritized "do next" list for Blaine** (none of it touches live code without his sign-off):

| Rank | Item | Why | Status |
|---|---|---|---|
| 1 | Same-player joint dependence (the "SaberSim joint sims" gap, section C) | Measured same-player residual correlation 0.32 (CLA-457); copies of one leg across tickets are the leftover cost (CLA-455/456). This is the only structural gap on the list that still costs tickets after today's rules. | Spec §6.1, paper test |
| 2 | Fair / worst-acceptable price fields in the pre-bet audit (gap 10) | Cheap. Records mid and ask gap per leg, so any wide-quote leg is visible pre-bet (CLA-453/460: standard wide quotes +26 excess misses). | Spec §6.2, audit-only |
| 3 | HL_UP guard lint (gap 1) | −9.6 ± 2.8 in the retired region; 0.1 in the live region. It protects against re-opening sub-96c Protected YES or standard YES. | Shadow §6.3 |
| 4 | Dabble red-light swap (gap 11) | −17 pp on 36 legs, z ≈ 2; light not monotone. | Shadow §6.4 |
| 5 | Team-anchor flag on points legs (gap 4) | Sign-consistent, n = 26 live. | Shadow §6.3 |
| — | Goalie-prior veto, median inversion, Kalshi traffic light, QP_UNDER, recency-of-move, xG talent | Rejected or untestable (below). | Logged in the multiple-testing ledger (§7) |

---

## 1. Inputs, joins and checks

All work ran as one-line inline `jq` programs. Python and DuckDB are not available in this runner. Programs and check values are in `CLA-468_scripts/README.md`. Inputs were reused from earlier briefs, not rebuilt.

| Input | Rows | Role |
|---|---|---|
| `CLA-457_scripts/legs457.jsonl` | 10,953 ticket-legs, 277 tickets, Dec 3–26 | placed legs: ask `a`, outcome `y`, class, ticket, tag |
| `CLA-457_scripts/tk457.jsonl` | 277 tickets | ticket-level legs and flags (`PROT_LT96`, …) for counterfactual replays |
| `CLA-189_scripts/legs_feat.jsonl` | 13,215 NBA tracker legs, Dec 3–25 | offered universe with mid, flat (`pf`) and per-stat half-life (`pp`) projections, `sd`, last-5/10/20 shares, team-anchored probability `qanc` |
| `CLA-189_scripts/ladder_inv.jsonl` | 295 NBA tail rungs | median (`pmed`) and mean (`pmean`) inversion prices |
| `CLA-110_scripts/tg.jsonl` + `CLA-189_scripts/goalie_wf.jsonl` | 6,352 NHL team-games with walk-forward P(No.1 starts) | zipped by row order; check `d` and `gga` match on every row (0 mismatches) |
| `CLA-189_scripts/dabble_tl.jsonl` | 419 graded Dabble NBA legs, 58 slips, Oct 21–Dec 25 | last-10 share at the Dabble line, implied probability `pm` |

**NBA join (`legs468_nba.jsonl`).** Each placed NBA PTS, REB, AST and 3PT leg (Protected or standard) is mapped to a tracker row. The key is:

- game date, from the ticker's game code;
- ESPN team code, mapped from Kalshi: GSW→GS, NOP→NO, NYK→NY, SAS→SA, UTA→UTAH, WAS→WSH;
- stat and rung threshold;
- player: the first initial and surname from the Kalshi token must match the start and end of the ESPN name slug.

A Protected leg takes its standard twin's player features. The Protected mid equals the standard mid (CLA-303). If only the opposite side is tracked, probabilities and last-N shares are complemented.

- **Coverage:** 5,954 NBA prop ticket-legs; 3,566 matched on the same side and 20 on the flipped side. That gives 3,586 matched ticket-legs, 1,957 unique legs with an ask, across 12 slates.
- The 2,368 unmatched legs are mostly Dec 26, which is outside `legs_feat`, plus Protected rungs with no tracked twin.
- **Outcome check:** the tracker's `hit` disagrees with the placed outcome on **0 of 3,586** matched legs.

**NHL join (`nhl468.jsonl`).** 2,018 placed NHL ticket-legs.

- The game code is split into two Kalshi team codes from a fixed list, then mapped LA→LAK, SJ→SJS, TB→TBL, NJ→NJD.
- The skater's team comes from the player-token prefix.
- 1,916 legs have both teams' goalie rows and 1,819 have an opponent row; the goalie table ends Dec 22.

**Folds.** NBA placed legs: A = Dec 3–16 (6 slates), B = Dec 17–25 (6 slates). NBA universe: split at Dec 14. NHL: split at Dec 15.

**Standard errors** are date-clustered; slates are the independent unit. With 9–12 slates per cell, a "± 3" is ±1 date-clustered SE, not a 95% interval.

**Feature definitions** (all computed from information available before tip):

- `s` = +1 for a YES (over) leg, −1 for a NO (under) leg.
- `hd = s · (pp − pf) / sd`: how far the per-stat half-life projection moves the forecast in the leg's favour, relative to the flat projection, in units of the player's stat SD. CLA-189's per-stat projection uses minutes half-lives of 2–3 games and rate half-lives of 40 games.
  - **HL_UP** = `hd ≥ 0.151` (top decile of placed legs).
  - **HL_DROP** = `hd ≤ −0.108` (bottom decile).
- `qg = qp − ask`: per-stat normal-curve probability minus the placement ask. **QP_UNDER** = `qg ≤ −0.094` (bottom decile).
- `an = qanc − qp`: team-total-anchored probability minus unanchored; points legs only. **ANCH_AG** = `an ≤ −0.055` (bottom decile).
- Last-10 light (Kalshi): leg-side hit share over the last 10 games.
  - **L10_RED** = ≤ 0.8.
  - **L10_YEL** = 0.9.
  - **L10_GRN** = 1.0.
- Dabble light: share of the last 10 games over (More) or under (Less) the Dabble line.
  - red ≤ 0.4.
  - yellow between 0.4 and 0.8.
  - green ≥ 0.8.
- **GOALIE_LO** (NHL): the opponent's walk-forward P(No.1 starts) < 0.42 (bottom quartile).
  - The prior is CLA-189's: (cell starts + 5·base) / (cell games + 5), using strictly earlier dates.
  - Cell = second night of a back-to-back × No.1 played last game × No.1 usage share band.

---

## 2. Placed-leg failure cells (NBA), gap by gap

Hit minus ask, in percentage points. The first five columns use all ticket-leg copies; the last three columns split those same copies by leg type.

| Flag (gap) | n | slates | ask | hit | gap ± SE | fold A | fold B | Protected | std YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|
| all matched | 3,314 | 12 | 88.2 | 85.5 | −2.7 ± 1.2 | −3.7 | −2.0 | −5.0 ± 1.3 | −7.3 ± 3.6 | +0.4 ± 1.8 |
| HL_UP (1) | 245 | 9 | 86.8 | 72.2 | **−14.6 ± 3.4** | −19.1 ± 14.5 | −13.3 ± 1.0 | −15.8 ± 1.1 | −17.6 ± 9.4 | −3.0 ± 9.1 |
| HL_DROP (1) | 245 | 9 | 87.1 | 82.4 | −4.7 ± 4.4 | −2.4 | −6.9 | −24.4 (41) | −5.8 | −0.2 ± 4.3 |
| QP_UNDER (1) | 256 | 9 | 88.5 | 82.0 | −6.4 ± 3.7 | −12.2 ± 6.9 | −2.7 ± 1.0 | −4.9 | −8.1 | −7.7 ± 10 |
| QP_OVER (1) | 254 | 9 | 83.6 | 76.8 | −6.8 ± 6.2 | −5.2 | −8.9 | −16.1 (10) | −39.1 (37) | −0.6 |
| L10_RED (11) | 490 | 10 | 84.5 | 79.4 | −5.1 ± 4.1 | −10.2 ± 9.0 | −1.4 ± 3.5 | −6.3 ± 2.7 | −16.2 ± 8.9 | +3.4 ± 5.4 |
| L10_YEL (11) | 644 | 10 | 88.0 | 84.3 | −3.7 ± 1.9 | −4.8 | −2.1 | −2.3 | −7.1 | −2.5 |
| L10_GRN (11) | 663 | 10 | 89.9 | 87.2 | −2.7 ± 1.7 | −2.6 | −3.0 | −5.2 | −1.5 | −2.1 |
| ANCH_AG (4) | 66 | 8 | 85.4 | 72.7 | −12.7 ± 8.0 | −4.0 | −21.3 | −24.7 (20) | −10.8 | −6.1 |
| ANCH_FOR (4) | 66 | 9 | 81.8 | 69.7 | −12.1 ± 14.6 | −22.5 | +2.0 | +7.1 | −55.5 (17) | +1.4 |

Unique legs (one row per contract, ask averaged over copies):

| Cell | n | slates | ask | hit | gap ± SE |
|---|---|---|---|---|---|
| all | 1,957 | 12 | 88.3 | 87.1 | −1.1 ± 0.6 |
| all YES | 895 | 12 | 87.9 | 84.5 | −3.4 ± 0.9 |
| all Protected | 414 | 4 | 87.9 | 83.8 | −4.1 ± 1.0 |
| HL_UP | 135 | 9 | 87.0 | 79.3 | **−7.7 ± 1.8** |
| HL_UP, YES | 110 | 9 | 86.8 | 77.3 | −9.5 ± 2.7 |
| HL_UP, Protected | 55 | 2 | 86.5 | 72.7 | −13.7 ± 0.3 (2 slates only) |
| HL_DROP | 148 | 9 | 87.2 | 84.5 | −2.7 ± 1.4 |

HL_UP by stat (ticket-legs): PTS −21.2 ± 3.7 (36), AST −6.9 ± 4.8 (21), 3PT −3.4 ± 11.1 (18), REB −1.3 ± 3.5 (60).

The 245 HL_UP ticket-legs come from 135 unique contracts. One leg, a 77c rebound floor (`KXNBAREB-26DEC03CLECHI-CHIIOKORO35-2`), sat on 12 tickets and missed.

**Maya's read:**

- HL_UP is the only flag that is negative on both folds with a fold-B SE near 1.
- It is also the only flag whose *ticket-leg* gap is much worse than its unique-leg gap, from −7.7 to −14.6, so reuse doubles its damage.
- Every other flag either flips sign between folds (QP_UNDER, L10_RED, ANCH_FOR) or has n < 70.

---

## 3. Two-sided check 1: the offered universe (passed winners)

The same flags on all offered NBA tracker legs at 80–98c, scored against the mid and the ask (`p2_universe_gap_cells.json`):

| Flag | n | slates | mid | hit | hit − mid ± SE | hit − ask | fold A | fold B | YES | NO |
|---|---|---|---|---|---|---|---|---|---|---|
| all | 8,667 | 17 | 87.3 | 87.1 | −0.2 ± 0.6 | −1.5 | −0.7 | +0.3 | +0.3 | −0.4 |
| HL_UP | 372 | 15 | 86.6 | 85.5 | −1.1 ± 1.5 | −2.3 | −0.5 | −1.4 | −1.6 ± 2.5 | +0.4 |
| HL_DROP | 973 | 15 | 87.6 | 86.6 | −1.0 ± 1.7 | −2.4 | −2.6 | +0.1 | +0.8 | −1.2 |
| QP_UNDER | 1,167 | 15 | 84.0 | 82.4 | −1.5 ± 1.6 | −4.8 | −3.2 | +0.8 | +0.4 | −2.6 |
| L10_RED | 1,702 | 15 | 84.3 | 82.4 | −1.9 ± 1.7 | −3.9 | −3.8 | +0.6 | −1.8 | −1.9 |
| L10_GRN | 1,571 | 15 | 90.1 | 90.7 | +0.6 ± 0.5 | −0.4 | +0.4 | +0.8 | +1.1 | +0.3 |

Every flag is within about 1 SE of the mid on the offered universe. **The market already prices every one of these features.** So the placed-leg damage in §2 is what happens when a selector that trusts its own form-chasing model picks the legs the market marked down. It does not mean a feature the market misses. The fix is to stop selecting on the model, which today's mid-anchor rule already does. It is not to add the feature.

---

## 4. Two-sided check 2: ticket counterfactuals with a random-drop control

**Method.** For each rule, drop the flagged legs from each of the 277 placed tickets. A ticket is **rescued** if it had at least one miss and every miss was flagged.

The control is the exact expected number of rescues if the same number of legs were dropped at random from each ticket: C(n−m, k−m) / C(n, k), where n is the ticket's legs, m its misses and k the legs dropped. "Winners passed" counts flagged ticket-legs that hit.

**4a. All placed tickets (`p3_ticket_rescue.json`, `p3b_ticket_rescue_counts.json`).**

| Rule | ticket-legs dropped | misses dropped | winners passed | rescued | random expected | rescued / random |
|---|---|---|---|---|---|---|
| HL_UP | 279 | 79 | 200 | 3 | 0.49 | 6.1× |
| HL_UP (YES only) | 244 | 74 | 170 | 2 | 0.38 | 5.3× |
| QP_UNDER | 240 | 48 | 192 | 0 | 0.09 | — |
| L10_RED | 553 | 113 | 440 | 0 | 1.16 | 0 |
| L10_RED + L10_YEL | 1,253 | 226 | 1,027 | 3 | 3.17 | 0.95× |
| ANCH_AG | 71 | 20 | 51 | 0 | 0.07 | — |
| PROT_LT96 (reference: today's rule) | 1,877 | 337 | 1,540 | 26 | 8.85 | 2.9× |
| HL_UP + PROT_LT96 | 2,031 | 381 | 1,650 | 28 | 9.24 | +2 over PROT_LT96 |
| L10_RED + PROT_LT96 | 2,272 | 418 | 1,854 | 26 | 10.23 | +0 |

HL_UP's three rescued tickets would have been left at 9.3× and 62.6×, plus one ticket whose surviving legs were unpriced. Of the 26 PROT_LT96 rescues, 3 leave an empty ticket (the "emptied-ticket trap" from CLA-458); most of the rest are under 5×.

**4b. After today's rules (`p8_incremental_after_current_rules.json`).** Protected YES under 96c, standard YES props and NCAAB legs are removed first. That leaves 261 tickets, 5,553 priced legs, and 677 misses against 663 expected. Each gap flag is then applied on top:

| Extra rule | ticket-legs dropped | misses dropped | expected misses (from ask) | rescued | random expected |
|---|---|---|---|---|---|
| HL_UP | 58 | 11 | 4.4 | 2 | 0.24 |
| QP_UNDER | 108 | 24 | 12.1 | 0 | 0.44 |
| L10_RED | 224 | 26 | 30.7 | 0 | 1.50 |
| ANCH_AG | 35 | 7 | 4.6 | 0 | 0.06 |
| GOALIE_LO (NHL NO ceilings) | 433 | 30 | 55.2 | 3 | 4.00 |

The 11 HL_UP misses after the rules break down as follows (44 unique flagged legs survive the replay's filter):

- **5 copies of 3 priced NBA points NO ceilings:** Marshall 15 on Dec 16 (3 copies); Sabonis 20 and Achiuwa 15 on Dec 18.
- **6 copies of 5 Protected YES legs with no recorded ask on that ticket.** The `PROT_LT96` flag cannot fire without an ask. Those legs priced under 96c on their other copies, so the live 96c rule would have cut them. This is a replay trap (§8, item 7).

On unique, priced live legs HL_UP is 26 legs at +0.1 ± 8.6 (`p7_live_residual.json`). The 2 "rescued" tickets rest on those unpriced Protected copies plus 3 NO ceilings. They show no systematic gap.

GOALIE_LO drops legs that hit *better* than their ask (30 misses against 55 expected) and rescues fewer tickets than chance.

---

## 5. Gap-by-gap verdicts

### Gap 1 — Per-stat decay half-lives (DARKO)

- **Mechanism in our misses:** the selector's form-chasing. Legs where short minutes half-lives push the projection up are the legs the market discounts; we placed them and they missed (§2).
- **Universe:** priced (−1.1 ± 1.5 vs mid, §3).
- **Walk-forward Brier** (unique placed NBA legs, logit(ask) + b·feature, fit on one fold, scored on the other; `p4_walkforward_brier.json`):

| Feature | b fit on A | b fit on B | Brier B: ask → shifted | Brier A: ask → shifted |
|---|---|---|---|---|
| `hd` (continuous) | −1.217 | −1.947 | 0.12065 → 0.11948 (−0.00117) | 0.10058 → 0.10043 (−0.00015) |
| HL_UP indicator | −0.206 | −0.691 | 0.12065 → 0.11992 | 0.10058 → 0.10068 |
| HL_UP, YES only | −0.328 | −0.768 | 0.12065 → 0.11951 | 0.10058 → 0.10064 |
| L10_RED indicator | −0.178 | −0.152 | 0.12065 → 0.12069 | 0.10058 → 0.10046 |

  (A: 891 legs; B: 596 legs.)

  The negative sign on `hd` is stable: *fade* the half-life upswing on placed legs. The gain is −0.0012 on B and tiny on A. It is also a selection artifact (§3), so it holds only for the population our selector creates.
- **After today's rules:** absorbed (+0.1 on 26 live legs).
- **Verdict:** do **not** add short half-lives as an edge input. Keep HL_UP as (a) a **guard lint** that fires if anyone proposes re-opening Protected YES under 96c or standard YES, where it measured −9.6 ± 2.8 on 109 unique legs, and (b) a **shadow flag** on NBA points NO ceilings.

### Gap 2 — NHL starting-goalie probability (MoneyPuck)

`p5_nhl_goalie_cells.json`, placed NHL legs Dec 3–22:

| Cell | n | slates | ask | hit | gap ± SE |
|---|---|---|---|---|---|
| NO ceilings, all | 1,575 | 8 | 86.5 | 86.2 | −0.3 ± 1.4 |
| opponent P(No.1) < 0.42 | 413 | 8 | 86.6 | 93.2 | **+6.6 ± 3.2** |
| 0.42–0.66 | 415 | 7 | 87.8 | 85.1 | −2.7 ± 4.1 |
| ≥ 0.66 | 747 | 8 | 85.7 | 83.0 | −2.7 ± 1.5 |
| low prior, Dec 3–14 | 283 | 4 | 86.2 | 94.0 | +7.8 ± 3.8 |
| low prior, Dec 15–22 | 130 | 4 | 87.6 | 91.5 | +3.9 ± 6.4 |
| opponent backup actually started (oracle) | 792 | 8 | 86.6 | 89.5 | +2.9 ± 2.2 |
| opponent No.1 actually started (oracle) | 783 | 8 | 86.3 | 82.9 | −3.4 ± 2.4 |
| opponent goalie allowed 5+ (oracle) | 230 | 6 | 86.3 | 69.1 | −17.1 ± 2.3 |
| tail-total NO, all | 62 | 6 | 88.2 | 91.9 | +3.8 ± 3.2 |
| tail-total NO, either backup started | 49 | 6 | 87.6 | 91.8 | +4.2 ± 4.4 |
| total-floor YES, min prior < 0.42 | 18 | 4 | 88.3 | 83.3 | −4.9 ± 14.3 |

The textbook story is "backup in net, more scoring, NO ceilings miss". It is backwards on our placed legs. The market appears to over-adjust ceilings when a backup is likely, so NO ceilings priced against probable backups are slightly *cheap*.

This is a lead in the opposite direction, at z ≈ 2 with 8 slates. It is logged for Sora (§9), not proposed. **Rejected as a veto.** The same goes for the tail-total booster filter: "filter boosters by goalies" in the standing orders should mean *confirmed-goalie news freshness* (CLA-114 lag), not a starter-probability veto.

### Gap 3 — Talent-adjusted xG

No talent-adjusted xG is in the repo. CLA-120's xG twin failed on tail totals, and CLA-110's goalie effect was fading. Not testable here; deprioritized.

### Gap 4 — Team-total anchoring and usage-surge recalibration

ANCH_AG on placed points legs: −12.7 ± 8.0 (66 ticket-legs), live −4.1 ± 8.9 (26 unique legs), 0 rescues in either replay.

CLA-189 found the market team total beats the summed player forecast, and that production player minutes sum to 276 per team (not 240). An anchor *constraint* is still a sound modelling fix. It does not move today's leg selection, which uses the mid. **Shadow flag only.**

### Gap 5 — Median-to-mean market inversion (Unabated)

`ladder468.jsonl`: 107 placed ticket-legs (53 unique) on NBA tail rungs.

| Side | n | ask | hit | median reading | mean reading |
|---|---|---|---|---|---|
| NO | 51 | 91.6 | 98.0 | 87.6 | 91.2 |
| YES | 56 | 91.3 | 94.6 | 85.2 | 82.0 |

- Rungs where the median reading is ≥5c below the ask: 45 ticket-legs hit 91.1% against a 91.4c ask.
- Rungs where the mean reading is ≥5c below the ask: 51 ticket-legs hit 94.1% against 91.7c.

Both inversions price our placed tail rungs *lower* than the ask, and the rungs then hit *above* it. Using either as a veto would have passed winners. **Rejected**, matching CLA-189 (neither reading beats the rung's own mid).

### Gaps 6 and 8 — Recency-of-move book weighting; win-chance-point no-news moves

The placed-ticket extracts hold no per-book move history. CLA-113 found steam passes through to the leg one for one, and CLA-189 found the last mid calibrated after a 3+ point no-news move. Neither can change a leg's hit probability beyond the mid. **Deprioritized.**

### Gap 7 — Maker harvests the taker "optimism tax" (resting NO in the tails)

This is execution, not leg accuracy, and research workers may not create orders or RFQs (GB-145). For the multiplier side, CLA-460 measured RFQ efficiency of 0.40 at 400×+. A maker study would need a paper fill replay on recorded books; see §6.5. **No effect on ticket hit rates.**

### Gaps 9–13 — Picks-site features

None changes a leg's probability. **Gap 10 (fair price plus worst acceptable price) is worth adopting as audit fields.** The pre-bet snapshot would record `fair = mid` and `worst_ok = mid` beside the ask, so a leg bought over its fair price is visible before placement. That turns the measured "mid is the leg probability; wide standard quotes miss against the ask" finding (CLA-453/460) into a per-leg audit line. Gap 11 is tested above. Gaps 9, 12 and 13 are UI work.

### Gap 11 — Traffic light (Outlier L5/L10/L20)

- **Kalshi:** rejected. Folds disagree; universe −1.9 ± 1.7 vs mid; live survivors +2.6 ± 3.5; 0 rescues against 1.16 and 1.50 random.
- **Dabble** (`p6_dabble_light.json`):

| Light (last 10 at the Dabble line) | legs | hit | implied | hit − implied |
|---|---|---|---|---|
| red (≤ 4/10) | 36 | 41.7% | 58.7% | −17.0 |
| yellow (4–8/10) | 140 | 67.1% | 61.8% | +5.3 |
| green (≥ 8/10) | 40 | 62.5% | 67.0% | −4.5 |
| fewer than 10 prior games | 203 | 58.6% | 64.2% | −5.6 |

By period, red went 11 of 24 (Nov 29–Dec 25) and 4 of 12 (Oct 21–Nov 13). The 58 slips include 7 with 16 NBA legs. 17 slips held a red leg, and in 2 every miss was a red leg. **Shadow swap rule** (§6.4).

### Section C — Joint, game-script-conditioned player distributions (SaberSim)

Not re-measured here; it is the top remaining gap from earlier post-mortems:

- Same-player residual correlation 0.32, against roughly 0 for same-game different players (CLA-457 and CLA-348).
- Stacked same-player legs −3.8 pp (CLA-282).
- Reuse of one leg across tickets killed 8 of 40 one-miss tickets (CLA-456).

Our pricing treats a player's legs as independent; that is the structural gap. Spec in §6.1.

### Sharp-trader notes (88M, Swisstony)

- Swisstony's "devigged book vs prediction-market price" on props was tested in CLA-284: the book loses to the Kalshi mid.
- 88M's probe-then-maker cascade and the 50–70c band are execution ideas outside our 85c+ leg regime.
- **No ticket hit-rate effect.**

---

## 6. Concrete deliverables

### 6.1 Same-player joint-dependence rule (priority 1; paper test)

**Feature.**
- `pk` = game code + player token (`unit` in `legs457`).
- For each ticket, `n_same(pk)` = legs on the same player, counting Protected and standard twins as the same player.

**Rule SP1 (spec).**
- Allow at most 1 leg per player per ticket, unless the ticket's priced multiple uses a joint probability.
- Joint probability for two same-player legs *i, j* (Gaussian-copula approximation): `p_ij = Φ₂(Φ⁻¹(p_i), Φ⁻¹(p_j); ρ = 0.32)`, with `p` = the mid.

**Wave rule SP2.**
- No single leg on more than 3 tickets in one wave.
- When a safer rung is at its exposure cap, switch players (standing order). Never drop to a tighter rung.

**Promotion.** Paper-test on single contracts and replayed tickets over the forward window. Promote only if the forward rescue count beats the random-drop control at t ≥ 3.0 and the ask-product calibration of surviving tickets stays within ±1 SE.

### 6.2 Fair / worst-acceptable price fields for the pre-bet audit (priority 2; audit-only)

Add per-leg fields to the immutable pre-bet snapshot. They are not a gate unless Blaine approves.

```
fair_p        = (bid + ask) / 2                 # mid; the measured leg probability
worst_ok_p    = fair_p                          # never pay above fair for a parlay leg
over_fair_c   = round(100 * (ask - fair_p), 1)  # cents paid over fair
width_c       = round(100 * (ask - bid), 1)
flag_wide     = width_c > 4 and not protected   # CLA-125 quote-width trap (filter <5c)
```

Ticket fields: `sum_over_fair_c`, `n_wide`, and `fair_multiple = 1 / Π fair_p` next to the posted multiple.

### 6.3 Shadow flags: HL_UP guard lint and ANCH_AG (priorities 3 and 5)

Prototype: `CLA-468_scripts/cla468_gap_shadow.py`. **Not executed**, because Python is unavailable in this runner. The same logic was run as the jq passes in the README. It reads a pool JSON and a CLA-189-style feature JSONL, writes shadow JSONL, and makes no network or database calls.

```
def flags(leg, feat):
    s  = +1 if leg.side == "yes" else -1
    hd = s * (feat.pp - feat.pf) / feat.sd            if feat.sd > 0
    an = (feat.qanc - feat.qp)                        if stat == PTS and both present
    out = []
    if hd >= 0.151:                       out.append("HL_UP")
    if hd >= 0.151 and leg.side == "yes" and (not leg.protected or leg.ask < 0.96):
                                          out.append("HL_UP_GUARD")   # retired-region lint
    if an is not None and an <= -0.055:   out.append("ANCH_AG")
    return out
```

### 6.4 Dabble red-light swap (priority 4; shadow)

For each candidate Dabble NBA leg, compute `l10` = the share of the player's last 10 games (before the slip date) that would have cleared the Dabble line on the chosen side. If `l10 ≤ 0.4` and another candidate leg exists with a mid of at least the red leg's mid minus 0.02, a non-red light, and a different player and game, *log* the swap. The slip stays at exactly 16 legs.

Do not apply a green bonus; green underperformed yellow.

### 6.5 Maker-NO paper replay (gap 7; spec only)

Use recorded order books only.

- Rest a NO bid at `bid + 1 tick` on tail markets at 90c+ NO.
- Count a paper fill when a later trade prints at or through the price.
- Score after maker fees against a taker buy at the same timestamp.

No orders and no RFQs: research workers may not send either. This brief did not run it, because no order-book tape is in the readable extracts.

### 6.6 Shadow-output schema (one JSON line per candidate leg)

```json
{"brief":"CLA-468","v":1,"slate":"2026-12-28","ts":"2026-12-28T10:00:00-08:00",
 "ticker":"KXNBAPTS-26DEC28XXXYYY-XXXPLAYER0-20","side":"no","sport":"nba",
 "protected":false,"ask":0.91,"bid":0.89,"fair_p":0.90,"over_fair_c":1.0,"width_c":2.0,
 "hd":0.18,"an":null,"l10":0.9,"opp_p_n1":null,
 "flags":["HL_UP"],"would_drop":false,"rule_version":"468-shadow-1",
 "ticket_ids":[],"copies_in_wave":0,"same_player_legs_on_ticket":1,
 "outcome":null}
```

`outcome` is filled only by a later grading pass, after settlement. Shadow rows never feed the live placer.

### 6.7 Promotion criteria (all items)

1. Blaine has seen the item and said yes. No research change reaches live parlays, Dabble slips or live model code without that.
2. Paper test on single contracts first, then a ticket replay against the exact random-drop control (§4).
3. Forward t-stat ≥ 3.0 on date-clustered SE, on legs after the rule's freeze date. Keep one untouched holdout; the Dec 27+ results stay sealed for this cycle.
4. Count every version in the multiple-testing ledger (§7). With 24 versions tested in this brief, a single in-sample cell needs |z| ≥ 3.1 even to stay a lead.
5. The rule must not cut passed winners faster than misses: (misses dropped) ÷ (expected misses dropped, from the mid) ≥ 1.3, and rescues ≥ 2× random.

---

## 7. Multiple-testing ledger entries (CLA-468)

24 versions were tested:

- **NBA placed cells (11):** HL_UP, HL_UP_YES, HL_DROP, QP_UNDER, QP_OVER, L10_RED, L10_YEL, L10_GRN, L10_REDYEL, ANCH_AG, ANCH_FOR.
- **Walk-forward Brier shifts (4):** `hd`, `up`, `upy`, `l10r`.
- **NHL (5):** opponent-prior bands lo/mid/hi, tail-total minimum prior, tail-total any-backup. The oracle cells are diagnostics, not rules.
- **Ladder inversions (2):** median, mean.
- **Dabble lights (2):** red, green.

No cell on legs that survive today's rules reaches |z| ≥ 3.1. The largest in-sample effects are HL_UP placed (z ≈ 4.3 on ticket-legs and 4.3 on unique legs) and Protected HL_UP (2 slates). Both are selection artifacts that the existing rules already remove.

---

## 8. Failure modes and traps found

1. **Selection on the form model.** Every gap feature that ranks "recent form" looks strong on placed legs and is priced on the universe. Placed-leg cells must always be paired with an offered-universe cell against the mid before any gap is called real.
2. **Reuse amplifies.** HL_UP goes from −7.7 (unique) to −14.6 (ticket-legs). One 77c rebound floor sat on 12 tickets. Always report both counts.
3. **Ticket-leg expected misses need priced legs.** An early version of pass 3b counted unpriced legs (`a` null) as certain misses, which made L10_RED look better than its ask. The corrected pass 8 sums expected misses over priced legs only.
4. **jq object shorthand `{k}` reads `.k`, not `$k`.** The first pass-3 run printed nulls for dropped-leg counts; fixed by writing `k:$k`.
5. **NHL "No.1" is a usage label, not a start guarantee.** The opponent "No.1" missed the start on 896 of 1,819 legs (49%). Read the prior as a calibrated probability (Brier 0.195), not a depth chart.
6. **Kalshi and ESPN team codes** differ for 6 NBA teams and 4 NHL teams; NHL game codes mix 2- and 3-letter codes (`LASJ`). Mappings are in the README.
7. **Unpriced Protected copies escape the 96c rule in replay.** Some ticket-leg copies of Protected YES legs have `a = null` in `tk457`, so `PROT_LT96` is not set on them, even when the same contract priced under 96c on other tickets. Any "after today's rules" replay must take the leg's ask from any priced copy (or the pool snapshot) before applying the 96c cut. The pre-bet audit should BLOCK a Protected YES leg with no recorded ask.

---

## 9. Sora: open questions and contrarian leads (not proposals)

- **Goalie over-adjustment.** NO ceilings priced against a probable backup hit +6.6 ± 3.2 (both folds positive). If books and Kalshi over-shade skater ceilings when a backup is *likely* but not confirmed, the mirror trade is to *prefer* those NO ceilings before confirmation. Test on the offered NHL universe (CLA-110 `sk_legs.jsonl`, 79,000 skater legs) before anyone believes it.
- **Half-life fade as a ranking tilt.** Inside the live region, does ranking NO ceilings by `−hd` (fade the upswing) improve the mid's Brier? The sample is too small today; collect it forward through the shadow file.
- **Dabble light non-monotonicity.** Green underperforms yellow. Is that a Dabble line-setting effect, with lines shaded toward recent form? If so, the edge is *against* green, which mirrors the HL_UP finding.

---

## 10. Reproducibility

- Programs, check values and file list: `CLA-468_scripts/README.md`.
- Outputs: `legs468_nba.jsonl`, `nhl468.jsonl`, `ladder468.jsonl`, `p1_nba_gap_cells.json`, `p2_universe_gap_cells.json`, `p3_ticket_rescue.json`, `p3b_ticket_rescue_counts.json`, `p4_walkforward_brier.json`, `p5_nhl_goalie_cells.json`, `p6_dabble_light.json`, `p7_live_residual.json`, `p8_incremental_after_current_rules.json`.
- Prototype (unexecuted): `cla468_gap_shadow.py`.
- Scope: NBA, NHL and Dabble NBA legs were tested directly. NFL, NCAAF, MLB and NCAAB placed legs have no matching gap-feature extracts, and NCAAB is off live tickets. No soccer, tennis or UFC data was read.
