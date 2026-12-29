# CLA-793 — Walk-forward validation: follow-through on CLA-748 (cross-sport transfer of the CLA-722 leg-selection rules from the CLA-688 / CLA-654 live-sharp gate), pass 3

**Worker:** Claude Architect, Worker 3 · **Date:** 2026-12-28 (PT), started 11:15
**Builds on:** `cla-748_cross_sport_transfer_follow_through_on_report_cla_722_leg_se.md` (CLA-748, pass 2), which proposed the cross-sport rule set `cla748.xsport_leg_rules.v1`:
- XK4: leg probability = tight mid, with a per-sport tier;
- XK5: Protected YES only at 96c or higher;
- XK6: one leg per player entity;
- XK8: no model-edge exemption;
- W748-RB: opposing-running-back lint;
- XD3x: cross-sport Dabble pool;
- XL1: per-sport factor display.

CLA-748 tested these rules on pooled data and on two calendar halves.

**What this pass adds (no CLA-748 table is repeated):**
- **W1:** a true expanding-window walk-forward test of whether per-sport or per-class probability offsets (the idea behind XK4 tiers and XL1) beat the raw mid out of sample (§2);
- **W2:** reliability tables in 2-cent buckets for 90%+ floors, NO ceilings and NCAAB tail totals, with ECE (§3);
- **W3 and W7:** week-by-week stability of the rules on placed legs, plus a fine-grained `*PROT` threshold test with exact all-hit probabilities (§4);
- **W3b:** a ticket-level test of rule compliance: misses against Σ(1 − ask) (§5);
- **W4:** a chronological Dabble 16-leg replay of XD3x against the single-sport D3 rule and a no-cap pool (§6);
- **W5:** a tail-total booster audit that counts one leg per game (§7);
- **W6:** NFL walk-forward floor calibration by season, 2022–2026 (§8).

**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. No other sport appears in any input. MLB has no outcome data inside the walk-forward window (off-season), so MLB is covered only by the CLA-748 structure tests.
**Limits:** research, spec and prototype only. No bets, RFQs, SQLite, `-wal`/`-shm` files, production edits, daemon restarts, commits or pushes.
**Holdout:** no outcome for a game on or after 2026-12-27 is used.
- Placed legs are filtered by date and by the CLA-748 sealed-ticker pattern (`26DEC2[789]|26DEC3`).
- The tracker panel ends Dec 26.
- The NFL panel drops 2026 weeks 16 and later.

**Personas:** Devon built the tests and rules. **[Maya]** notes are the red-team audit. **[Sora]** notes are the mirror/inverse and cross-domain angles.
**Method:**
- This runner refuses `python3`, so every number comes from inline single-line `jq`. The programs are in `CLA-793_scripts/README.md`.
- `wf_monitor_793.py` is **desk-checked, not executed**.
- Statistics:
  - gap = mean(y − p);
  - `z_c` is clustered by game;
  - f = Σy / Σp, the realised/claimed factor per leg;
  - Brier and log-loss are on the same legs.
- All probabilities are prices or model outputs stamped before tip.

---

## 0. Bottom line

**Verdict: 0 promotions, 1 rejection, 4 confirmations, 1 new structural proposal.**

1. **REJECT: probability offsets by sport or class (W1, §2).** On each test fold I applied an offset learned only from earlier folds, shrunk by n/(n + 300), and added it to the mid. It was **worse than the raw mid in 8 of 8 sport-class groups**:
   - all legs: Brier +0.000136 (z +2.12);
   - NBA and NHL ticket-eligible legs: +0.000108 (z +1.90).

   One offset pooled across all sports is neutral (z +0.80). Calibration gaps by fold flip sign from fold to fold (NBA NO ceilings −1.6 → +2.0 → +1.0 pp), so last week's gap does not predict this week's.

   **Consequences:**
   - XK4 stays exactly "p_leg = tight mid".
   - The sport tier is a **gate** (NCAAB excluded), never a probability adjustment.
   - CLA-748's XL1 factor product must be labelled *descriptive, not predictive*, and must never feed p_leg, the floor or ranking.
2. **CONFIRM: the tight-mid gate is calibrated in 2-cent buckets for 90%+ legs (W2, §3).**
   - ECE: NBA YES floors 0.69 pp, NBA NO ceilings 1.09 pp, NHL NO ceilings 1.43 pp, NCAAB tail-total NO 1.08 pp.
   - No bucket with n ≥ 100 is off by more than 2.1 pp, and none has |z_c| > 1.3.
3. **CONFIRM: XK5 (Protected YES ≥ 96c) holds week by week, and the threshold sits at the right place (W7, §4.2).**
   - Under 96c, every NBA bucket from 0.90 to 0.96 hits 6.3–7.2 pp below the ask.
   - At 96c and up, legs went 85 of 85.
   - In the post-rule week (Dec 22–26), the 0.95–0.96 bucket went 17/20 (−10 pp) and the 0.96+ buckets 76/76.
   - **[Maya]** If the asks are right, an 85/85 record has probability 0.126. So 96c+ legs are *consistent with* their asks, not proven better. The rule's value is entirely in blocking sub-96c legs.
4. **CONFIRM: legs that pass the rules are calibrated in every week, and blocked legs hit below their ask in every week from W2 on (W3, §4.1).**

   | Legs | W1 | W2 | W3 | W4 | All weeks |
   |---|---:|---:|---:|---:|---|
   | Pass (gap vs ask, pp) | +1.07 | −0.51 | +0.66 | +0.78 | f 1.0059, 3,758 legs |
   | Blocked (gap vs ask, pp) | −0.84 | −4.67 | −6.36 | −4.36 | f 0.949, z −2.85, 1,273 legs |

   **Tickets (W3b, §5):**
   - Rule-clean tickets missed 0.955× their claimed legs and won 2 of 3.24 claimed.
   - Tickets with a sub-96c `*PROT` leg, an NCAAB leg or a duplicate player missed **1.174×** (z_ticket +5.0) and won 0 of 4.40 claimed (Poisson P = 0.012).

   Translated to dollars: each blocked leg on a $5 ticket costs about **$0.25 of expected value** (1 − 0.949 = 5.1% of the stake when the price is fair at the asks).
5. **CONFIRM: XD3x for Dabble is safe on accuracy, and its benefit is supply (W4, §6).**
   - Chronological replay over 19 slate dates using NBA + NHL tracker legs:
     - XD3x built 18 slips and 1 `NO_SLIP`.
     - 11 of the 18 went 16/16, against 8.86 expected from Π mid (z ≈ +1.0).
     - Leg gap +1.26 pp.
   - The single-sport NBA D3 built 17 slips and 2 `NO_SLIP`s, with 8 at 16/16 against 8.77 expected.
   - The extra wins came from NHL Less legs on 3 dates. That lead appears in W1 and does not predict forward, so it is not a selector.
6. **NEW, structural: the tail-total NO booster "edge" exists only when several legs per game are counted (W5, §7).**
   - Ticket-eligible placed total NO legs: 127 of 135 hit against 117.25 claimed (+7.2 pp, z_c 2.78).
   - **One leg per game: +1.7 pp (z 0.48) on the safest rung and +2.6 pp (z 0.63) on the tightest.**
   - A low-scoring game pays every rung, so stacked rungs are one bet, not several.
   - **Proposal XB1:** at most one tail-total leg per game per ticket (the safest rung), with p = mid. The edge stays a shadow lead (z 2.4–2.8 on clustered legs, positive in 3 of 3 weeks). It does not reach t ≥ 3 at the game level.
7. **NFL model floors are calibrated walk-forward but slip late in 2026 (W6, §8).**
   - Top eligible rung ≥ 0.90: 2,338 player-games over 2022–26, gap −0.11 pp.
   - 2026 season: −2.14 pp (z −1.17).
   - The model's 96%+ rungs over-claim by 1–2 pp in 4 of 5 seasons.
   - So a model probability of 96% or more is **not** a substitute for a 96c Protected ask. XK5 must be checked against the market price.

**Multiple-testing ledger:** about 315 looks this pass, 0 promotions (§11). The running total for this topic is about 1,215 looks with 0 promotions.

---

## 1. Inputs

| Input | Rows used | Sports | Role |
|---|---:|---|---|
| `CLA-688_scripts/p688.jsonl` | 32,356 tracker legs, Dec 3–26. Gate legs after deduplication: 4,866 (W2), split over 4 folds | NBA, NHL, NCAAB | Tight mid and ask before tip, outcome (W1, W2, W4) |
| `research/loss_autopsy/legs_all.jsonl` | 5,031 unique graded placed legs; 201 complete tickets | NBA, NHL, NFL, NCAAB, NCAAF | Fill ask, class, copies, ticket (W3, W3b, W5, W7) |
| `CLA-081_scripts/preds.jsonl` | 24,673 NFL player-games of walk-forward rung probabilities (`p2`), 2022 to 2026 week 15 | NFL | Season-level floor calibration (W6) |

**Folds (tracker):** F1 Dec 3–8, F2 Dec 9–13, F3 Dec 14–20, F4 Dec 21–26. Before deduplication they hold 2,152 / 1,964 / 1,551 / 2,035 gate rows. **Weeks (placed legs):** W1 Dec 1–7, W2 8–14, W3 15–21, W4 22–26.

**Ticket reconciliation:** CLA-748 counted 205 tickets with 2 wins. This pass first de-duplicates legs within each ticket. It then drops records where `legs_all` holds only one row of a ticket, or where the stored `ticket_won` disagrees with the graded legs. One such single-row record had been looking like a "win". The result is 201 tickets, 7.64 claimed wins and 2 won, which agrees with CLA-748.

## 2. W1 — Do per-sport or per-class probability offsets survive walk-forward? (`w1_wf_offset_by_fold.json`, `w1b_wf_offset_brier_diff.json`)

**Design (pre-registered in this report before any test-fold metric was read):**
- For each test fold k ∈ {F2, F3, F4} and each sport × class cell, I computed δ = mean(y − mid) on folds before k and shrank it: δ* = δ · n_prior / (n_prior + 300).
- The corrected forecast was clip(mid + δ*).
- The comparator is a single pooled offset learned the same way from all prior legs.
- The metric is the leg-level Brier difference against the raw mid, with SE clustered by game. A positive difference means the correction is worse.

**Pooled over test folds F2–F4:**

| Sport · class | n | Games | Hit | Mid | Brier(sport-class corrected − mid) | z | Brier(pooled − mid) | z |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA · YES floor | 551 | 97 | 0.922 | 0.927 | +0.000044 | +0.56 | −0.000011 | −0.24 |
| NBA · NO ceiling | 1,058 | 97 | 0.943 | 0.938 | +0.000070 | +1.65 | −0.000002 | −0.06 |
| NHL · NO ceiling | 310 | 61 | 0.955 | 0.923 | +0.000353 | +1.26 | +0.000096 | +1.08 |
| NCAAB · total NO (tail-total booster analog) | 320 | 320 | 0.925 | 0.929 | +0.000252 | +0.75 | −0.000004 | −0.06 |
| NCAAB · total YES | 395 | 395 | 0.929 | 0.931 | +0.000083 | +0.32 | −0.000001 | −0.01 |
| NCAAB · spread NO | 423 | 423 | 0.948 | 0.949 | +0.000204 | +1.43 | +0.000027 | +0.55 |
| NCAAB · spread YES | 120 | 120 | 0.942 | 0.939 | +0.000230 | +0.47 | +0.000106 | +1.87 |
| NCAAB · moneyline YES | 54 | 54 | 0.944 | 0.937 | +0.000097 | +0.56 | +0.000117 | +1.35 |
| **All** | **3,231** | | | | **+0.000136** | **+2.12** | +0.000016 | +0.80 |
| **NBA + NHL (ticket-eligible)** | **1,919** | | | | **+0.000108** | **+1.90** | +0.000011 | +0.45 |

**Gap against the mid in each test fold, in pp, with z_c in brackets** (why the offsets fail):

| Cell | F2 | F3 | F4 | Offset learned before F2 / F3 / F4 |
|---|---:|---:|---:|---|
| NBA NO ceiling | −1.57 (−1.10) | +2.02 (+1.71) | +1.01 (+0.79) | −0.0002 / −0.0059 / +0.0010 |
| NBA YES floor | −0.30 | −1.15 | −0.10 | +0.0058 / +0.0033 / +0.0001 |
| NHL NO ceiling | +0.54 | **+6.04 (+2.92)** | **+5.03 (+2.52)** | −0.0108 / −0.0073 / −0.0011 |
| NCAAB total NO | +0.19 | −3.18 | +1.09 | +0.0139 / +0.0113 / +0.0062 |
| NCAAB spread NO | +1.47 | −4.38 (−1.65) | +2.16 | −0.0091 / −0.0031 / −0.0091 |

Reading:
- **The mid is the best forecast available in every cell.** All 8 sport-class corrections lose to it. Under a fair coin, 8 of 8 losses has a one-sided sign-test P of 0.004. The leg-level z is +2.12. At the finer fold level, the correction has the worse Brier in 17 of 24 fold-cells and the worse log-loss in 16 of 24 (`w1_wf_offset_by_fold.json`, `b_sc` and `ll_sc` against the mid).
- **The gaps are regime noise, not stable biases.** The NHL NO-ceiling surplus arrived only in F3 and F4, after the earlier folds had taught the correction a *negative* offset. The NBA ceilings flipped sign between F2 and F3. Any correction by sport or class trails the regime by one fold, so it is wrong exactly when the regime turns.
- **Rule consequences:**
  - XK4's sport tier stays categorical: `tested` / `spec` / `excluded`. It decides admission; it never shifts p.
  - The XL1 display (Π f by sport) is retained only as a post-mortem diagnostic, labelled "descriptive; failed walk-forward (CLA-793 W1)".
  - This also extends to sports the earlier "min(model, mid)" and "mid is leg p" findings (memory index CLA-356 to 391).
- **[Maya]** The shrinkage prior (n0 = 300) was fixed before the run. I did not tune it; a tuned prior would add looks without changing the sign, because even the pooled offset only ties.
- **[Sora] Inverse (EE² axis 3).** The mirror forecast "fade last week's gap" is mid − δ*. It is computed analytically from the fold-cell values: B(mid − δ) − B(mid) = −[B(mid + δ) − B(mid)] + 2δ², ignoring clipping. It would have *improved* Brier by 0.000037 on average and won in 15 of 24 fold-cells. That is about a quarter of what the momentum correction lost, with no SE computed. Mild reversal of this kind is what pure noise around a calibrated mid produces once the offset is shrunk, so it is not a selector. It is logged as one look and not proposed.

## 3. W2 — Reliability in 2-cent buckets for 90%+ gate legs (`w2_reliability_buckets.json`)

Pooled F1–F4, one leg per player, side and date. Columns: n · hit · mid · gap pp (z_c). H1/H2 gaps split at Dec 15.

| Sport · class | 0.90–0.92 | 0.92–0.94 | 0.94–0.96 | 0.96–0.98 | All: n, gap (z), Brier, ECE |
|---|---|---|---|---|---|
| NBA · YES floor | 244 · 0.906 · 0.909 · −0.32 (−0.18) | 240 · 0.933 · 0.929 · +0.45 (0.25) | 138 · 0.935 · 0.946 · −1.11 (−0.55) | 28 · **1.000** · 0.963 · +3.75 | 650, −0.03 (−0.03), 0.0682, **0.69** |
| NBA · NO ceiling | 239 · 0.929 · 0.910 · +1.91 (1.23) | 364 · 0.940 · 0.929 · +1.09 (0.78) | 477 · 0.939 · 0.948 · −0.91 (−0.71) | 220 · 0.968 · 0.962 · +0.61 (0.51) | 1,300, +0.43 (0.61), 0.0542, **1.09** |
| NHL · NO ceiling | 236 · 0.928 · 0.909 · +1.94 (1.22) | 207 · 0.918 · 0.927 · −0.91 (−0.44) | 87 · 0.954 · 0.944 · +0.97 (0.43) | n < 15 | 541, +0.74 (0.59), 0.0655, **1.43** |
| NCAAB · total NO | 183 · 0.913 · 0.908 · +0.47 | 130 · 0.946 · 0.928 · +1.81 (0.91) | 174 · 0.960 · 0.947 · +1.32 (0.89) | 27 · 0.963 · 0.961 · +0.22 | 514, **+1.08 (1.03)**, 0.0562, 1.08 |
| NCAAB · total YES | 202 · 0.891 · 0.912 · −2.04 (−0.93) | 201 · 0.925 · 0.927 · −0.20 | 197 · 0.934 · 0.947 · −1.33 (−0.75) | 30 · 0.967 · 0.961 · +0.55 | 630, **−1.11 (−1.02)**, 0.0741, 1.16 |
| NCAAB · spread NO | 31 · −0.84 | 112 · −1.98 (−0.73) | 329 · −1.49 (−1.08) | 188 · +1.18 (1.00) | 660, −0.78 (−0.84), 0.0564, 1.45 |

Reading:
- **The 90%+ gate legs are calibrated at bucket resolution.** No bucket with n ≥ 100 is off by more than 2.1 pp, and none has |z_c| above 1.3. ECE is 0.7–1.4 pp for every class allowed on tickets or Dabble.
- **The halves still flip.** Example: NBA NO ceilings at 0.90–0.92 went −0.51 in H1 and +3.48 in H2. This reproduces W1's finding at bucket level.
- **Protected-floor analog:** NBA standard YES floors at a tight mid of 0.96–0.98 went 28/28. That is the tracker mirror of the placed XK5 cell, and it is also a zero-miss cell. P(28/28 | mid) = 0.9625^28 ≈ 0.34, so it is consistent with calibration.
- **[Sora] Mirror: the NCAAB totals tilt (EE² axis 3).** Over legs at 90%+ YES under-hit by 1.11 pp. Their mirror, the NO legs (the tail-total booster type, i.e. "Under X"), over-hit by 1.08 pp. Both point the same way: December NCAAB totals landed slightly below the market's centre. Each side is only z ≈ 1, and they share games, so this is one weak observation, not two. It matches the placed-ticket booster lead in §7. NCAAB stays excluded from live tickets regardless.

## 4. W3 and W7 — Week-by-week stability of the rules on placed legs

### 4.1 Rule pass vs block by week (`w3_placed_weekly_class_rules.json`)

"Blocked" means a leg the current rules exclude: `*PROT` YES under 96c (XK5) or an NCAAB leg (standing order). Unique legs, first-copy fill ask.

| Week | Pass: n · hit · ask · gap pp (z_c) · f | Block: n · hit · ask · gap pp (z_c) · f | Block composition |
|---|---|---|---|
| W1 Dec 1–7 | 649 · 0.815 · 0.804 · **+1.07** (0.61) · 1.013 | 255 · 0.828 · 0.836 · −0.84 (−0.24) · 0.990 | NCAAB only |
| W2 Dec 8–14 | 800 · 0.881 · 0.886 · **−0.51** (−0.44) · 0.994 | 240 · 0.829 · 0.876 · **−4.67** (−1.52) · 0.947 | NCAAB only |
| W3 Dec 15–21 | 1,247 · 0.881 · 0.875 · **+0.66** (0.61) · 1.008 | 422 · 0.794 · 0.857 · **−6.36** (−1.90) · 0.926 | `*PROT` < 96c (283) + NCAAB |
| W4 Dec 22–26 | 1,062 · 0.902 · 0.894 · **+0.78** (0.69) · 1.009 | 356 · 0.843 · 0.886 · **−4.36** (−2.20) · 0.951 | `*PROT` < 96c only |
| **All** | **3,758 · 0.876 · 0.871 · +0.52 (0.84) · 1.0059** | **1,273 · 0.821 · 0.865 · −4.38 (−2.85) · 0.949** | |

**Passing legs by sport and week** (gap pp, n):

| Sport | W1 | W2 | W3 | W4 |
|---|---|---|---|---|
| NBA | +0.96 (419) | +0.33 (589) | +0.97 (858) | −0.11 (864) |
| NHL | +1.27 (230) | −2.84 (211) | +0.64 (293) | +2.94 (82) |
| NFL | — | — | −2.04 (96) | +5.80 (105) |
| NCAAF | — | — | — | +6.73 (11) |

**Classes of interest by week** (gap vs ask in pp; n ≥ 10 only):

| Class | W1 | W2 | W3 | W4 | All: n, gap (z), f, copies |
|---|---|---|---|---|---|
| Protected floors ≥ 96c | — | — | 9/9 (n < 10) | **76/76, +2.21** | 85, +2.40, 1.025, 3.26 |
| Protected floors < 96c | — | — | **−7.56** (283) | **−4.36** (356) | 639, **−5.78 (−2.47)**, 0.934, **2.82** |
| Player NO ceilings | +0.55 (394) | −0.77 (569) | +0.84 (845) | +1.50 (642) | 2,450, +0.59 (0.74), 1.007, 1.91 |
| Standard player YES | +1.77 (273) | −1.17 (188) | +0.27 (226) | −3.11 (151) | 838, −0.17 (−0.13), 0.998, 1.47 |
| Total NO (all sports) | — | +2.44 (80) | −1.48 (91) | **+9.40** (57) | 228, +2.61 (1.06), 1.030, 2.13 |
| Total YES | −2.79 (141) | **−19.35** (75) | +8.21 (48) | −0.74 (62) | 326, −4.59 (−1.34), 0.946, 1.65 |
| Spread/game NO | −1.53 (76) | +1.43 (105) | −2.54 (130) | −7.58 (60) | 371, −2.02 (−0.99), 0.977, 1.77 |

Reading:
- **The rule set's split is stable over time.** Passing legs stayed within ±1.1 pp of their ask in every week. Blocked legs fell 4.4–6.4 pp below the ask in every week from W2 on. This is the walk-forward property the brief asks for: the rules were set from earlier data (NCAAB exclusion; 96c from the CLA-171 to 302 briefs) and they held in later weeks.
- **NO ceilings are calibrated at the ask in every week** (+0.6 pp over 2,450 legs). The standing order against player NO-ceiling *traps* is about ticket structure. Under it, no tighter rung on a capped player; switch players instead. It is not about calibration, and nothing here changes it.
- **[Maya]**
  - Weekly cells cluster on 15–60 games, and only the pooled blocked cell clears |z| 2.8.
  - Placed legs are selected, so "pass legs are calibrated" means calibrated *conditional on the placer's own selection*. That is the relevant population, but it is not a random sample.

### 4.2 Threshold for Protected YES legs (`w7_prot_threshold_by_week.json`, `w7b_prot96_exact.json`)

Unique placed `*PROT` YES legs by first-copy ask. Columns: n · hits · gap pp (z_c) · copies.

| Ask bucket | NBA | NFL | W3 Dec 15–21 (all) | W4 Dec 22–26 (all) |
|---|---|---|---|---|
| < 0.85 | 142 · 109 · −3.72 (−0.74) · 1.70 | 19 · 10 · −25.4 · 1.32 | 98 · −9.11 | 63 · −1.87 |
| 0.85–0.90 | 168 · 143 · −1.86 (−0.81) · 2.48 | 29 · 22 · −11.6 · 2.62 | 79 · −5.91 | 118 · −1.53 |
| 0.90–0.93 | 149 · 125 · **−7.22 (−1.96)** · 3.73 | 9 · 7 · −13.0 | 59 · −6.32 | 99 · **−8.28 (−1.98)** |
| 0.93–0.95 | 94 · 82 · **−6.29 (−1.51)** · 3.46 | 3 · 2 · −26.7 | 41 · −10.63 | 56 · −4.20 |
| 0.95–0.96 | 26 · 23 · **−6.54** · **4.08** | — | 6 · 6/6 | 20 · **17/20, −10.0** |
| 0.96–0.97 | 21 · **21/21** · +4.0 | — | 9 · 9/9 | 12 · 12/12 |
| 0.97+ | 59 · **59/59** · +1.9 | 5 · **5/5** | — | 64 · 64/64 |

**Sub-96c legs by market:**
- NBA:
  - points `*PROT` −9.54 pp (136 legs, z −2.34);
  - assists −6.99 (94);
  - rebounds −2.40 (203);
  - threes −2.23 (115);
  - PRA +0.68 (31).
- NFL:
  - receiving yards −27.4 (23);
  - receptions −9.7 (18);
  - pass yards −23.4 (8);
  - rush yards +17.8 (8).

**Exact test for the ≥ 96c cell:** 85/85 hit (54 players).

| Population | P(all hit) |
|---|---:|
| All 85 legs, if the asks are right and the legs are independent | **0.126** |
| One leg per player (tightest leg kept) | 0.231 |
| W4 only (76 legs) | 0.182 |

The expected number of misses is 2.04.

Reading:
- **The break is sharp, at 96c.** Every NBA bucket from 0.90 to 0.96 runs 6–7 pp below the ask, and every bucket at 0.96 or above is unbeaten. In the week after the rule was set, 0.95–0.96 went 17/20 and 0.96+ went 76/76. **XK5 stays at 0.96.** The evidence does not support 0.95, because that bucket is −6.5 pp on 26 legs and was the most-copied bucket (4.08 copies).
- **[Maya]**
  - The perfect record above 96c is *not* evidence of an edge (P = 0.13 if the asks are right). The z-scores of 4–5 printed for zero-miss cells are artefacts of zero variance; ignore them.
  - The rule is justified by the sub-96c failure: −5.78 pp over 639 legs, z −2.47, plus the 2.82 copies concentrated there.
  - Because sub-96c points and assists `*PROT` fail the most, a "96c except rebounds" carve-out is not worth its multiple-testing cost: rebounds are still −2.4 pp.

## 5. W3b — Ticket-level compliance test (`w3b_ticket_compliance_weekly.json`)

There are 201 complete placed tickets, Dec 1–26. A ticket is **clean** when it has no `*PROT` < 96c leg, no NCAAB leg and no two non-NCAAB legs on the same player.

Columns:
- `miss ratio` = Σ misses / Σ(1 − ask);
- `z_ticket` uses the spread of (miss − expected) across tickets;
- `claimed` = Σ Π ask.

| Group | Tickets | Mean legs | Misses / ticket | Expected | Miss ratio | z_ticket | Claimed wins | Won |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **Clean** | 50 | 27.9 | 3.92 | 4.10 | **0.955** | −0.91 | 3.24 | **2** |
| **Not clean** | 151 | 38.1 | 5.81 | 4.95 | **1.174** | **+5.04** | 4.40 | **0** (P 0.012) |
| has `*PROT` < 96c | 51 | 49.0 | 6.43 | 5.27 | 1.221 | +3.46 | 1.71 | 0 |
| has duplicate player | 45 | 41.8 | 5.87 | 5.25 | 1.117 | +1.78 | 0.70 | 0 |
| Clean, ≤ 14 legs | 11 | 9.2 | 2.18 | 2.57 | 0.849 | −1.26 | 2.38 | 2 |
| Not clean, ≤ 14 legs | 9 | 10.0 | 2.00 | 1.82 | 1.098 | +1.16 | 2.41 | 0 |
| All | 201 | 35.6 | 5.34 | 4.74 | 1.127 | +4.25 | 7.64 | 2 |

**By week, clean against not clean (miss ratio):**

| Week | Clean | Not clean |
|---|---:|---:|
| W1 | 0.782 (11 tickets) | 1.086 (44) |
| W2 | 0.806 (5) | 1.216 (32) |
| W3 | 0.904 (15) | 1.301 (38) |
| W4 | 1.145 (19, z_ticket +2.41) | 1.076 (37) |

Reading:
- **Compliance with the three structural rules separates the tickets that hit at their price from those that do not.**
  - Clean tickets missed 4.5% fewer legs than their asks implied.
  - The other tickets missed 17.4% more, and they won 0 of 4.4 claimed.
  - In dollars, on the placer's $5 default stake: when the asks are fair, a ticket's expected return is $5.
    - Non-clean tickets hit 0.847 of legs against 0.870 claimed, so f ≈ 0.974 per leg. At 38 legs that compounds to f^38 ≈ 0.37, about **$1.85 of each $5**. Zero wins against 1.6 predicted by that factor is unremarkable (P ≈ 0.2).
    - Clean tickets ran at f ≈ 1.007 per leg.
- **W4 is the exception.** Clean tickets in W4 missed 1.145×. Their extra misses sit in passing classes that ran cold that week: spread/game NO −7.6 pp and standard player YES −3.1 pp (§4.1). The rules are necessary but not sufficient. Nothing in W1/W2 (§2–§3) suggests a forward selector for those classes.
- **[Maya]**
  - Tickets share legs (mean 1.95 copies), so z_ticket overstates independence. Treat +5.0 as "large", not as an exact t.
  - Only 2 wins exist in the whole sample, so "won" columns are direction only.
  - Non-clean tickets are also longer (38 vs 28 legs). The miss *ratio* controls for length; the win count does not.

## 6. W4 — Chronological Dabble 16-leg replay (`w4_dabble16_d3x_replay.json`, `w4b_dabble16_summary.json`)

Each date from Dec 3 to Dec 26 is replayed in order, using only that date's tracker legs. NCAAB is excluded per the standing order.

**Eligible legs:** non-NCAAB player legs with tight mid 0.90–0.98, one per player. Mostly Dabble "Less" (NO) legs, which Dabble allows.

**Selection:** greedy by mid, descending, with a per-game cap.

**Variants:**
- **XD3x:** NBA + NHL pooled; cap = max(3, ⌈16/G⌉), with G counted across both sports.
- **D3 NBA-only:** the single-sport rule.
- **Pool, no cap:** both sports, cap 16.

| Variant | Dates | Slips | `NO_SLIP` | 16/16 slips | Expected (Σ Π mid) | Legs hit / legs | Expected | Leg gap pp | Games used | NHL legs | Misses 0 / 1 / 2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **XD3x pool** | 19 | 18 | 1 | **11** | 8.86 | 279 / 288 | 275.4 | **+1.26** | 7.2 | 66 | 11 / 5 / 2 |
| D3 NBA-only | 19 | 17 | 2 | 8 | 8.77 | 260 / 272 | 261.0 | −0.35 | 5.5 | 0 | 8 / 6 / 3 |
| Pool, no cap | 19 | 18 | 1 | 8 | 9.23 | 277 / 288 | 276.2 | +0.28 | 5.8 | 17 | 8 / 9 / 1 |

Reading:
- **XD3x is supply-positive and accuracy-neutral or slightly better.**
  - It produced a 16-leg slip on Dec 11, a 1-NBA-game night, by adding NHL legs; the NBA-only rule produced `NO_SLIP` there.
  - The one `NO_SLIP` (Dec 9: 2 games, 9 eligible players) is correct behaviour: the rule emits no short slip and no lower floor.
  - The 16/16 rate of 11/18 is about +1.0 SD above Π mid. The variance of the count is about 18 × 0.25, so the SD is about 2.1.
- **The game cap is what pulls in NHL legs** (66 against 17 without the cap). On Dec 5, 11 and 17 the capped slip went 16/16 and the uncapped one missed a leg. Those slips held 10, 12 and 7 NHL legs. On Dec 4 the reverse happened: the capped slip, with 10 NHL legs, went 14/16 against 15/16 uncapped. The net gain is the late-December NHL NO-ceiling surplus (W1 F3/F4). Because W1 shows that surplus does not carry forward, **the cap's benefit here is luck plus diversification, not a selector**. XD3x keeps the cap for supply and diversification only.
- **[Maya]**
  - The tracker has no NHL goalie-confirmation timestamp, so this replay does not enforce the 2:30 PM PT wait. Live NHL Dabble legs must still wait.
  - The tracker covers only NBA and NHL player markets, so NFL/NCAAF Dabble supply on thin football days remains CLA-748's model-rung proxy.
- **Dabble 16-leg accuracy, per leg:** the 288 selected legs hit 96.9% against a mean mid of 95.6%. For a 16-leg slip at a mean mid of 0.956, Π ≈ 0.49. That is the realistic 16/16 rate to plan against: about one perfect slip in two, not better.

## 7. W5 — Tail-total and spread boosters, one leg per game (`w5_booster_lines_by_sport_band.json`, `w5b_tail_total_no_combined.json`)

Placed unique legs; the claimed probability is the fill ask. "Ticket-eligible" means not NCAAB.

| Set | n legs | Games | Hits | Expected | Gap pp | z_c | f |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ticket-eligible total NO, all legs | 135 | 64 | 127 | 117.25 | **+7.22** | **2.78** | 1.083 |
| …ask ≥ 0.90 | 50 | 38 | 49 | 46.06 | +5.88 | 2.39 | 1.064 |
| …**one per game, safest rung** | **64** | 64 | 58 | 56.93 | **+1.67** | **0.48** | 1.019 |
| …**one per game, tightest rung** | **64** | 64 | 56 | 54.36 | **+2.56** | **0.63** | 1.030 |
| …by week: W2 / W3 / W4 | 29 / 49 / 57 | 17 / 29 / 18 | 28 / 44 / 55 | | +5.93 / +5.45 / +9.40 | | |
| …NBA full game / NBA half, quarter or team total | 54 / 27 | 28 / 10 | 51 / 26 | | +7.78 / +8.22 | | |
| …NHL full game | 39 | 29 | 36 | | +5.92 | | |
| …NFL (full game, partial) | 7, 3 | 3, 1 | 7, 3 | | +14.4, +8.7 | | |
| Ticket-eligible spread NO, ask ≥ 0.90 / < 0.90 | 30 / 114 | 26 / 59 | | | +0.90 / **−4.44** (−1.04) | | |
| Ticket-eligible total YES, ask ≥ 0.90 / < 0.90 | 25 / 66 | 20 / 36 | | | −3.96 / +3.52 | | |
| NCAAB placed total NO, ask ≥ 0.90 (excluded) | 45 | 37 | 39 | | −5.13 (−1.01) | | |

Reading:
- **The booster surplus is a rung-stacking effect.** About two total NO legs were placed per game (135 legs over 64 games), on ladders of the same game total. A low-scoring game pays every rung and a shoot-out fails several at once. Counting one leg per game cuts the surplus from +7.2 pp to +1.7–2.6 pp, and the z from 2.8 to about 0.5.
- This is the booster version of XK6: **the game's total is the dependent unit.** Stacking rungs does not add independent evidence or independent hit probability. It concentrates exposure on one outcome while the ticket's multiplier treats the legs as separate.
- **Proposal XB1 (new, structural; needs Blaine's sign-off):** at most **one** total-family leg (full game, half, quarter or team total) per game per Kalshi ticket. Choose the safest rung available, with p = tight mid. If that rung's exposure is capped, use a different game, never a tighter rung on the same game. This mirrors the standing "switch players" rule.
- **The direction is consistent but not promotable.**
  - Total NO is positive in 3 of 3 weeks, and the NFL and NCAAF legs went 11 of 11.
  - The NCAAB tracker mirror (§3) points the same way, as do the earlier CLA-298 (z 1.9) and CLA-344 (z 2.4) leads.
  - The game-level effect is +1.7 to +2.6 pp at z ≈ 0.5, far from t ≥ 3. It stays a **shadow lead** (L793-TT) with a pre-registered game-level test (§10).
- **Spread NO below 0.90 is the weakest ticket-eligible booster class** (−4.4 pp on 114 legs). Spread NO at 0.90 or above is calibrated (+0.9). This supports the existing 0.90 floor for boosters.
- **[Sora] Second-order book reaction (EE² axis 4).** If makers price each rung of a total ladder off one distribution, then the joint "all rungs hit" price on a combo should be close to the safest rung's price, not the product. Stacked rungs on one game are therefore probably *over-charged* in RFQ pricing, just as stacked same-player legs were in CLA-282. Testing this needs RFQ quote data for multi-rung combos, which research workers may not request (GB-145). It is logged as a question for Blaine, not tested.

## 8. W6 — NFL floor calibration walk-forward by season (`w6_nfl_floor_wf_by_season.json`)

The CLA-081 model-2 rung probabilities (`p2`) are walk-forward by season and week. Every rung with 0.85 ≤ p2 ≤ 0.99 is included. The **top eligible rung** is, per player-game, the highest rung with p2 in [0.85, 0.99], kept when p2 ≥ 0.90. That is the "star floor" analog.

| Season | Top eligible rung ≥ 0.90: n · hit · p · gap pp (z_c) · Brier | All rungs 0.96–0.99: n · gap pp (z_c) |
|---|---|---|
| 2022 | 586 · 0.915 · 0.918 · −0.32 (−0.30) · 0.0785 | 465 · −1.93 (−1.63) |
| 2023 | 473 · 0.920 · 0.913 · +0.68 (0.56) · 0.0742 | 384 · −1.45 (−1.11) |
| 2024 | 521 · 0.925 · 0.911 · +1.40 (1.20) · 0.0696 | 270 · +1.18 (1.47) |
| 2025 | 466 · 0.908 · 0.918 · −1.05 (−0.80) · 0.0834 | 263 · −1.02 (−0.71) |
| **2026 (weeks 1–15)** | 292 · 0.894 · 0.915 · **−2.14 (−1.17)** · 0.0952 | 177 · −1.12 (−0.72) |
| **All** | **2,338 · 0.914 · 0.915 · −0.11 (−0.19) · 0.0787** | |

**By market, top eligible rung ≥ 0.90:**
- receptions +0.61 (1,633);
- rushing yards −1.31 (670);
- receiving yards −10.8 (35, thin).

**All rungs 0.96–0.99:**
- receptions −0.84 (1,067);
- receiving yards −1.23 (471);
- rushing yards −5.95 (21).

Reading:
- **The NFL floor model is calibrated over five seasons** (−0.11 pp), so it is a valid proxy for supply and dependence, as CLA-748 used it.
- **At 96%+ the model over-claims slightly** in 4 of 5 seasons (−1.0 to −1.9 pp). A model probability of 0.96+ is therefore not a 96c Protected ask. **XK5 must be evaluated on the market price, never on `model_p`.** This is the NFL instance of CLA-748's K8 finding: the model is a noisy copy of the price at the top end.
- **The 2026 drift (−2.1 pp on top-rung floors)** agrees with the CLA-105 "late-season floors fail" note and with the −16.9 pp NFL sub-96c `*PROT` cell in CLA-748. It is directional only (z −1.17). It argues for keeping NFL in tier `spec` until P748-1 is met on tight quotes.

## 9. Rule status after pass 3 (spec `cla793.wf_leg_rules.v1`)

All items are proposals for Blaine's review. **None changes a leg's probability.**

| ID | Rule | Status after CLA-793 | Evidence |
|---|---|---|---|
| XK4 | p_leg = tight mid (width ≤ 5c); floor on the mid; sport tier is categorical (`tested` NBA/NHL, `spec` NFL/NCAAF/MLB, `excluded` NCAAB) | **Confirmed; tier must never shift p** | W1: offsets lose 8/8, z +2.12; W2 ECE ≤ 1.45 pp |
| XL1 | Per-sport Π f display | **Demoted:** post-mortem diagnostic only, labelled "failed walk-forward" | W1 |
| XK5 | Protected YES only at ask/mid ≥ 0.96 (market price, not `model_p`) | **Confirmed, threshold unchanged** | W7: sub-96 buckets −6 to −7 pp; post-rule week 0.95–0.96 −10 pp; W6 model 96+ over-claims |
| XK6 | One leg per player entity | Confirmed (ticket level) | W3b: duplicate-player tickets miss 1.117× |
| XK8 | Shared-leg cap of 2 per wave, no model-edge exemption | Unchanged (CLA-748) | — |
| **XB1** | **At most one total-family leg per game per ticket; safest rung; p = mid; if capped, switch game** | **New (structural)** | W5: the stacked-rung surplus collapses to +1.7 pp at one per game |
| XD3x | Dabble pool across core sports (NCAAB excluded), cap max(3, ⌈16/G⌉), `NO_SLIP` below 16 | **Confirmed** (supply; accuracy neutral) | W4: 18 slips and 1 `NO_SLIP` against 17 and 2; 16/16 11 against 8.86 expected |
| L793-TT | Tail-total NO game-level surplus | Shadow lead | W5, W2 mirror |
| L793-NHL | Late-season NHL NO ceilings / Dabble Less above mid | Shadow lead; not a selector | W1 F3/F4 +6.0/+5.0 pp; sign flip from F1 |

### 9.1 Exact feature definitions

- `tight_mid = (yes_bid + yes_ask)/2` for the leg's side, from the last pre-placement quote, admitted when `ask − bid ≤ 0.05` and `quote_age_s ≤ 900`.
- `total_family(leg) = game_id` when the market series matches `TOTAL` (full, 1H, 1Q, team total). XB1 counts these per ticket.
- `prot_ok = is_prot and first_quote_ask ≥ 0.96`. The ask used is the one at selection time; a later re-quote under 0.96 removes the leg.
- `clean_ticket = (#prot_lt96 == 0) and (#ncaab == 0) and (max legs per entity_group == 1) and (max total_family legs per game == 1)`.

### 9.2 Pseudocode (XB1 inside the CLA-722 wave builder)

```
for leg in candidates sorted by tight_mid desc:
    if leg.sport == "ncaab": skip
    if leg.is_prot and leg.ask < 0.96: skip
    if entity_used[leg.entity_group]: skip                   # XK6
    if leg.is_total_family and total_used[leg.game_id]: skip # XB1 (never a tighter rung on the same game)
    if exposure[leg.id] >= cap: continue to next game/player # switch, never tighten
    add leg; mark entity_used, total_used; exposure[leg.id] += 1
ticket.p_claim = prod(tight_mid)             # no sport offsets (W1)
ticket.lint = {clean_ticket, n_legs, prod_mid}
```

### 9.3 Shadow-output schema `cla793.wf_monitor.v1` (one row per fold, written by `wf_monitor_793.py`)

```json
{"schema":"cla793.wf_monitor.v1","fold":3,
 "by_sport_class":{"nba:ceil_no":{"n":309,"games":28,"hit":0.958,"p":0.938,"gap_pp":2.02,"zc":1.71,"f":1.0215,"brier":0.0405}},
 "offset_test":{"nba:ceil_no":{"n":309,"offset":-0.0059,"brier_corr_minus_mid":0.00027,"z":1.1}},
 "booster_one_per_game":{"n":20,"games":20,"hit":0.95,"p":0.93,"gap_pp":2.0,"zc":0.4},
 "action":"log_only"}
```

Per-ticket shadow lint row:

```json
{"schema":"cla793.ticket_lint.v1","slate":"2026-12-29","label":"SHADOW","n_legs":26,
 "prot_lt96":0,"ncaab":0,"dup_entity":0,"dup_total_family":0,"clean":true,
 "prod_mid":0.231,"exp_miss":1.52,"would_place":false,"miss":null,"won":null}
```

**Validator:**
- core six sports only;
- `action == "log_only"` and `would_place == false`;
- `clean` equals the conjunction of the four counts;
- no Dec 27+ outcomes are read for research folds (the `--forward` flag is required).

## 10. Pre-registered promotion criteria (frozen now; the window opens with slates logged after this report)

| ID | Population | Statistic | Bar for Blaine review |
|---|---|---|---|
| P793-1 | Any per-sport or per-class probability offset | Brier(corrected − mid), game-clustered, expanding window | z ≤ −3.0 pooled **and** negative in ≥ 3 of 4 consecutive weekly folds. Until then the offset stays at 0 |
| P793-2 | L793-TT: tail-total NO, one leg per game (safest rung), ticket-eligible sports | gap vs mid | t ≥ 3.0 on ≥ 150 games, positive in both chronological halves; even then XB1 stays |
| P793-3 | `*PROT` 0.95–0.96 bucket | gap vs ask | Lowering XK5 to 0.95 needs ≥ 100 legs over ≥ 30 games with gap ≥ 0 at t ≥ 3. Otherwise 0.96 stays |
| P793-4 | XD3x Dabble shadow slips | 16/16 count against Σ Π mid; `NO_SLIP` rate | Within ±2 SD over ≥ 30 slips (rule check). Any 16/16 rate claim above Π mid needs t ≥ 3 |
| P793-5 | L793-NHL: NHL NO points, late season | gap vs mid | ≥ 300 legs, ≥ 40 games, t ≥ 3 in both halves. NHL player NO ceilings stay off Kalshi tickets under the standing order regardless |
| P793-6 | Clean against non-clean shadow tickets | miss ratio | Report weekly. Rules stay unless clean tickets miss ≥ 1.10× for 3 consecutive weeks with ≥ 15 tickets per week (then audit the passing classes) |

Any rule that changes a leg probability still needs a forward t ≥ 3.0 and Blaine's sign-off. None is proposed.

## 11. Multiple-testing ledger (this pass)

| Test | Looks | Max \|z\| | Result |
|---|---:|---:|---|
| W1 fold × sport × class offsets | 24 | 2.92 (NHL F3 gap) | Offsets rejected |
| W1b Brier differences (+ 1 analytic reversal look) | 21 | 2.12 | Mid wins 8/8 |
| W2 buckets + ECE | 44 | 7.3 (zero-miss NCAAB cell; artefact) | Calibrated |
| W3 week × class, pass/block, by sport | 60 | 2.85 (pooled blocked) | Rules stable |
| W3b ticket compliance | 15 | 5.04 (non-clean; legs shared across tickets) | Compliance separates tickets |
| W4 Dabble variants | 9 | 1.0 | XD3x confirmed |
| W5 / W5b boosters | 62 | 2.78 (stacked) → 0.63 (one per game) | XB1; lead L793-TT |
| W6 NFL seasons | 41 | 2.62 (2023, 0.90–0.93 rungs; sign flips by season) | Calibrated; 96+ over-claims |
| W7 / W7b `*PROT` buckets | 40 | 2.34 (NBA points `*PROT` < 96) | XK5 at 0.96 |
| **Total** | **≈ 315** | | **0 promotions** |

The running total for this topic is about 900 looks through CLA-748 plus about 315 here, roughly 1,215 looks with 0 promotions.

## 12. Limitations [Maya]

- **There is still no tight-quote panel for NFL, NCAAF or MLB.** The football walk-forward results come from placed legs (8–10 games) and the model panel. MLB is outside the window (off-season).
- **The tracker's NHL rows are player NO points.** NHL ticket legs (game lines, tail totals) are tested only through placed legs (39 full-game total NO legs on 29 games).
- **Placed legs are selected by the placer.** "Calibrated" means calibrated conditional on the placer's own selection.
- **The ticket z-scores ignore legs shared across tickets** (1.95 copies on average). Wins are 2 in total, so ticket win counts are direction only.
- **The 96c threshold was set from data that partly overlaps W3.** Only W4 (Dec 22–26) is clearly after the rule, so the threshold test is only partly out of sample.
- **The Dabble replay uses Kalshi tracker mids as the reference, not Dabble's board,** and does not enforce the NHL 2:30 PM PT wait.
- **The prototype was not executed.** The jq outputs are the reference.

## 13. Files (`research/claude_architect/reports/CLA-793_scripts/`)

| File | Content |
|---|---|
| `README.md` | Definitions and program bodies |
| `w1_wf_offset_by_fold.json`, `w1b_wf_offset_brier_diff.json` | §2 |
| `w2_reliability_buckets.json` | §3 |
| `w3_placed_weekly_class_rules.json` | §4.1 |
| `w7_prot_threshold_by_week.json`, `w7b_prot96_exact.json` | §4.2 |
| `w3b_ticket_compliance_weekly.json` | §5 |
| `w4_dabble16_d3x_replay.json`, `w4b_dabble16_summary.json` | §6 |
| `w5_booster_lines_by_sport_band.json`, `w5b_tail_total_no_combined.json` | §7 |
| `w6_nfl_floor_wf_by_season.json` | §8 |
| `wf_monitor_793.py` | §9.3 prototype (not executed) |
