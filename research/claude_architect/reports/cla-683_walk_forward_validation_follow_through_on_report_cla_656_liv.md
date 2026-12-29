# CLA-683: Walk-forward validation, follow-through on CLA-656 (Live and sharp-market integration × Simulation & Correlation), pass 2

**Worker 8 · Dec 28, 2026 · research only.** No bets were placed and no RFQs were sent. No production code, daemons or git state were touched, and no SQLite database was opened. Every graded row is from a game before Dec 27, 2026. The Dec 27 live-state file was deliberately left out, so the Dec 27+ holdout stays sealed. Scope is the core 6 sports. NCAAB appears in the research panels only; it stays off live tickets.

Runner constraint: every number below came from inline jq over JSON/JSONL extracts. No Python was run. The programs, inputs and golden values are in `CLA-683_scripts/README.md`. The Python in §7 is an **unexecuted** spec sketch.

---

## 0. Bottom line

CLA-656 left four things open: the per-player co-move variant of directional contagion, the operating value of its re-quote rule (R656-A), the live-state lead S656-1 (with Maya's leakage and team-quality checks), and the independence claim for 90%+ boosters. This pass tests each of them chronologically, on new splits and with new joins.

| # | Question | Result | Verdict |
|---|---|---|---|
| 1 | Does the **single most-moved** correlated unit predict a flat leg? (CLA-656 tested group means only.) | The co-move spread is 2× larger (SD 1.6¢; 2,674 legs had ≥ 2¢ moves), but the fitted slope is still ≈ 0. Walk-forward Brier is worse than the mid in 11 of 12 sport × window × target cells. The best cell is +1.2e-4 (t 0.9). | **REJECT. Directional contagion family closed.** |
| 2 | Does re-quoting the whole game and using the fresh mid (R656-A) improve calibration? | In games where some leg moved 3¢+, the fresh mid beats the stale mid by 1.76e-4 Brier (SE 1.17e-4; 6,162 legs, 144 games). Quiet games: 0.21e-4 (SE 0.43e-4). Legs that cross the 90¢ line hit at their **fresh** mid (stale-only 0.894 vs fresh 0.890; fresh-only 0.904 vs 0.904). | **SUPPORT as an operating rule** (no probability claim). Needs Blaine's yes. |
| 3 | S656-1 (halftime NBA state shift): does it survive a third fold and a team-quality control? | Fold 3 (Dec 15–26): M1 vs M0 ΔMSE −0.347 ± 0.160 (t −2.2). Team quality does not explain it (M4 vs M3 −0.315 ± 0.163). Pooled over 3 folds: −0.096 ± 0.156 (**t −0.6**). The trailing-team coefficient shrank from −1.0 to −0.4. | **Stays SHADOW, downgraded.** Forward t is far below 3. |
| 4 | Do placed in-play NBA legs miss in blowouts, as S656-1 implies? | No. 104 live legs joined to the score at fill time (15 games). The shortfall vs the ask is in **close** games (−7.6 pp, game-clustered SE 3.9, 11 games). The 10+ lead/trail cells are at or above the ask (22 legs, 4 games each). | **S656-1 cannot explain the live shortfall.** Live legs stay BLOCK by default. |
| 5 | Are 90%+ legs on different games independent on the same date? (This is the booster and Dabble premise.) | Cross-game residual ρ = 0.002 ± 0.005 (1,818 legs, 21 dates); ex-NCAAB 0.008 ± 0.010 (857 legs). No class reaches \|z\| 1.5. | **CONFIRMED: corr_credit = 0, product of mids.** |
| 6 | Maya: as-of leakage and team-quality artifact in P6? | 0 duplicate (team, date) and 0 duplicate (game, player) keys in either source. The close-lead coefficient stays at +0.59 to +0.74 with as-of team margin and home controls. | **Cleared.** |
| 7 | Mid calibration by class × bucket × fold (90%+ legs, NO ceilings, YES 96+ proxy, tail totals) | 53 cells with n ≥ 30. All \|z\| < 2 (max 1.98). Fresh and stale Brier differ by at most 0.0015 in any cell. | Mid stays the leg probability (re-confirms CLA-103/184/274). |

**Net:** 0 promotions. One operating rule (R656-A) is supported for Blaine's review. One shadow lead (S656-1) is downgraded. One family (directional contagion) is closed. One structural claim (cross-game independence at 90%+) is confirmed. Nothing here changes a live ticket.

Tested in this pass: 9 versions, 0 promoted (§9).

---

## 1. What is new relative to CLA-656

| CLA-656 left open | This pass |
|---|---|
| "Re-open directional contagion only with a per-player co-move panel" (§8) | Built `cm683.jsonl` with the single most-moved other unit's drift (`dxl`, `dxf`). Walk-forward logit offset over 3 test blocks, 4 window/target variants, 3 sports. |
| R656-A had "no probability claim; check re-quoted legs calibrated to the fresh mid" | Fresh vs stale Brier by game-moved; 90¢/96¢ eligibility crossing cells; class × half table. |
| S656-1 walk-forward had 2 folds (fold 1 worse, fold 2 t −1.6) | 3 folds (Dec 5–14 and Dec 15–26 split), plus models M3/M4 with as-of team quality. |
| Maya: duplicate `dt`, close-lead team-quality artifact | Key-uniqueness checks; team-quality control. |
| "Only 31 placed live legs in 5 games had a halftime-state join" | Joined **104 placed in-play NBA legs (15 games)** to the live score tape at the fill second (state row at most 600 s old; max lag observed 42 s). |
| P3 date factor was tested at all mids | Cross-game same-date ρ restricted to **90%+ legs**, one leg per game and class, which is the booster and Dabble use case. |

---

## 2. Data

| Input | Rows used | Window | Notes |
|---|---:|---|---|
| `CLA-656_scripts/x656.jsonl` → `cm683.jsonl` | 27,322 legs | Dec 3–25 | NBA props, NHL points, NCAAB spread/total/ML; H and L widths ≤ 5¢ |
| `CLA-656_scripts/ht656_nba.jsonl` + `CLA-628_scripts/half_nba.jsonl` → `ht683_nba.jsonl` | 2,347 player-games; 688 team-games | Oct 29 – Dec 25 | ppg ≥ 10, at least 5 prior games |
| `CLA-644_scripts/j644.jsonl` | 156 NBA legs placed in play | Dec 16–23 | Fill epoch `pt`; ask `a`; result `y` |
| `research/live_game/capture/2026-12-{09..26}.jsonl` → `nba_state.jsonl` | 15,348 NBA state rows | Dec 9–26 | 45 s cadence; Dec 27 excluded |

Definitions used throughout:
- **Fresh mid** = L (last pre-tip quote). **Stale mid** = H (last quote ≥ 60 min before tip) for the final window, or F (first quote) for the steam window.
- **Over-direction** `o` and units/groups as in CLA-656 §1: team for props, TOT ladder for totals, SIDE for spread + ML.
- **Game moved** = some leg in the game moved ≥ 3¢ between H and L (`gml ≥ 0.03`). This is the F2 trigger.
- Brier differences are reported as **Brier(baseline) − Brier(candidate)**, so positive means the candidate is better. SEs are game-clustered unless stated.

---

## 3. Results

### 3.1 W1: per-unit co-move offset (walk-forward)

Model: `logit(y) = logit(mid) + b · dx`. Here `dx` is the signed drift, in cents, of the most-moved other unit in the leg's group over the same window. b is fitted by Newton with ridge 1 on all earlier dates. Test blocks are Dec 10–13, Dec 14–19 and Dec 21–25. HL = H→L window (outcome against L). FH = F→H window of at least 2 h (outcome against H). `flat` = the leg's own move is under 1¢.

| Window | Target | Sport | Legs | Full-sample b (logit per ¢) | Fold b | Pooled test n | ΔBrier ×1e4 | SE | t |
|---|---|---|---:|---:|---|---:|---:|---:|---:|
| HL | flat | NBA | 5,915 | −0.002 | −0.049, −0.016, −0.015 | 4,740 | −0.4 | 0.3 | −1.24 |
| HL | flat | NHL | 1,026 | +0.004 | +0.143, +0.067, +0.043 | 484 | −5.0 | 4.7 | −1.07 |
| HL | flat | NCAAB | 6,976 | +0.008 | −0.031, −0.045, −0.006 | 4,333 | −0.3 | 0.4 | −0.85 |
| HL | all | NBA | 8,132 | +0.007 | −0.022, −0.003, −0.006 | 6,496 | −0.2 | 0.1 | −1.94 |
| HL | all | NHL | 1,182 | −0.039 | +0.078, +0.029, −0.002 | 575 | −1.8 | 2.8 | −0.66 |
| HL | all | NCAAB | 8,653 | −0.014 | −0.065, −0.070, −0.035 | 5,198 | −0.9 | 1.0 | −0.85 |
| FH | flat | NBA | 2,074 | −0.046 | −0.021, −0.035, −0.046 | 1,636 | **+1.2** | 1.4 | +0.87 |
| FH | flat | NHL | 284 | +0.046 | +0.108, −0.002, +0.042 | 149 | −5.7 | 10.2 | −0.56 |
| FH | flat | NCAAB | 490 | −0.014 | −0.132, −0.121, −0.085 | 389 | −5.6 | 6.7 | −0.83 |
| FH | all | NBA | 4,359 | −0.009 | −0.002, +0.004, +0.002 | 3,320 | −0.1 | 0.1 | −1.15 |
| FH | all | NHL | 505 | +0.027 | +0.017, −0.039, +0.019 | 273 | −5.5 | 2.8 | −2.00 |
| FH | all | NCAAB | 982 | +0.026 | −0.109, −0.118, −0.008 | 751 | −16.6 | 8.1 | −2.05 |

Reading:
- The per-unit variant does what it was meant to do: it surfaces larger moves than the group mean (SD 1.6¢ vs 0.3–1.2¢ for CLA-656's Dt). Even so, the slopes are tiny: |b| ≤ 0.05 logit per cent in the large-sample cells. At a 90% leg, a 2¢ co-move changes p by under 0.01 pp.
- The offset is worse than the mid out of sample in 11 of 12 cells. Three cells are worse at t ≈ −2 (NBA HL all, NHL FH all, NCAAB FH all). The fold slopes flip sign in NHL. The only positive cell (NBA FH flat, +1.2e-4) is at t 0.9.
- **The directional contagion family is closed in both forms (group mean and single unit).** No gate or boost may use a correlated leg's move. The correct response to steam stays "re-quote the game" (§3.2).

### 3.2 W2/W3: value of the re-quote rule R656-A

**Fresh mid vs stale mid, pooled (legs with fresh mid ≥ 0.80):**

| Game state | Legs | Games | Share of legs whose own mid moved ≥ 1¢ | Brier(stale) − Brier(fresh) ×1e4 | SE | t |
|---|---:|---:|---:|---:|---:|---:|
| Game moved 3¢+ | 6,162 | 144 | 33.8% | **+1.76** | 1.17 | 1.50 |
| Quiet | 11,951 | 763 | 16.7% | +0.21 | 0.43 | 0.49 |

Re-quoting helps where the trigger fires and does nothing elsewhere. This is the expected sign and size for a rule that only refreshes prices. It is an operating rule, not an edge.

**Eligibility crossings.** These are legs whose stale and fresh mids sit on opposite sides of a threshold. Hit rates are compared with both prices; z = Σ(y − p)/√Σp(1 − p).

| Window | Threshold | Cell | Legs | Games | Hit | Stale mid | Fresh mid | z vs fresh | z vs stale |
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
| H→L | 0.90 | both ≥ | 8,543 | 893 | 0.942 | 0.939 | 0.939 | 0.88 | 1.14 |
| H→L | 0.90 | fresh only | 332 | 222 | 0.904 | 0.891 | 0.904 | −0.03 | 0.73 |
| H→L | 0.90 | stale only | 236 | 182 | 0.894 | 0.903 | 0.890 | 0.18 | −0.48 |
| H→L | 0.96 | both ≥ | 2,240 | 737 | 0.978 | 0.971 | 0.971 | 1.99 | 2.12 |
| H→L | 0.96 | fresh only | 206 | 162 | 0.966 | 0.952 | 0.962 | 0.31 | 0.91 |
| H→L | 0.96 | stale only | 102 | 87 | 0.980 | 0.962 | 0.953 | 1.29 | 0.98 |
| F→H | 0.90 | fresh only | 231 | 132 | 0.939 | 0.887 | 0.908 | 1.67 | **2.52** |
| F→H | 0.90 | stale only | 253 | 133 | 0.885 | 0.907 | 0.886 | −0.03 | −1.21 |
| F→H | 0.96 | fresh only | 110 | 86 | 0.991 | 0.949 | 0.965 | 1.49 | 1.99 |
| F→H | 0.96 | stale only | 108 | 71 | 0.954 | 0.963 | 0.949 | 0.21 | −0.50 |

Reading:
- A re-quote changes 90¢ eligibility on about 6% of legs in the final hour (568 of 9,111) and 11% over the steam window (484 of 4,274). The crossing legs hit at their fresh mid (|z| ≤ 0.2 in three of the four 90¢ crossing cells). The stale price is the wrong one. In the F→H rise-into-eligibility cell, the stale price under-states the hit rate by 5.2 pp (z 2.5).
- At 96¢ the stale-only cell (102 legs) hit 0.980, above both prices. It is too small to act on, and it is consistent with the known 96¢+ NO-leg surplus (the H→L "both" cell is z 2.0). **It does not support relaxing PROT_UNDER_96.** The `*PROT` floor rule is evaluated on the fresh mid, and a leg that falls below 96¢ on re-quote stays blocked.

**By class and half (W2), cells with ≥ 40 legs.** The fresh − stale Brier gain ranges from −0.0002 to +0.0015. The largest gain is NCAAB totals in moved games, Dec 15–25 (0.0891 → 0.0876; 204 legs, 31 games). NHL had no game-moved cells: NHL points ladders moved less than 3¢ in every game in the panel. The full table is in `w2_requote_by_class.jsonl`.

### 3.3 W4: S656-1 walk-forward with a third fold and Maya's controls

**Leakage check (Maya).** `ht656_nba.jsonl` has 0 duplicate (team, dt) and 0 duplicate (game, player) keys. `half_nba.jsonl` has 0 duplicate (team, dt) and 0 duplicate (game, team) keys. The as-of `ppg`/`p2g` therefore use strictly earlier games, as stated. The team-quality feature was built date-group by date-group, so an opponent's same-night margin cannot enter.

**Team quality.** `tq − oq` is the difference in the two teams' as-of mean final margins (SD 11.1 points). Its correlation with the halftime margin is 0.31. Close leaders average +2.6 and close trailers −2.6, so the artifact Maya suspected is plausible on its face.

**Walk-forward OLS for second-half points.** M0 = [1, prior H2 mean, H1 surprise]. M1 = M0 + lead ≥ 18, trail ≥ 18, close lead. M3 = M0 + (tq − oq)/10 + home. M4 = M1 + the same two. ΔMSE is candidate minus baseline, so negative is better.

| Fold (test) | Train / test | Games | M0 MSE | M1 − M0 | M3 − M0 | M4 − M0 | **M4 − M3** (state given quality) |
|---|---|---:|---:|---|---|---|---|
| Nov 20 – Dec 4 | 1,155 / 203 | 24 | 26.95 | +0.461 ± 0.545 | +0.074 ± 0.087 | +0.542 ± 0.553 | +0.469 ± 0.535 |
| Dec 5–14 | 1,358 / 480 | 54 | 22.80 | −0.066 ± 0.261 | +0.036 ± 0.059 | −0.053 ± 0.259 | −0.089 ± 0.254 |
| Dec 15–26 | 1,838 / 509 | 56 | 25.79 | **−0.347 ± 0.160** (t −2.17) | −0.061 ± 0.058 | −0.377 ± 0.172 | **−0.315 ± 0.163** (t −1.93) |
| Pooled (n-weighted) | — / 1,192 | 134 | — | −0.096 ± 0.156 (t −0.62) | — | — | −0.090 ± 0.154 (t −0.59) |

M1/M4 state coefficients by fold (points of H2 scoring):

| Fold | M1: lead18, trail18, close lead | M4: lead18, trail18, close lead, (tq − oq)/10, home |
|---|---|---|
| Nov 20 – Dec 4 | −1.69, −1.16, +0.78 | −1.77, −1.10, +0.74, +0.09, −0.28 |
| Dec 5–14 | −1.49, −0.98, +0.63 | −1.56, −0.92, +0.59, +0.10, −0.15 |
| Dec 15–26 | −1.43, **−0.42**, +0.66 | −1.53, **−0.31**, +0.62, +0.13, +0.04 |

Reading:
- **Close lead is not a team-quality artifact.** Its coefficient barely moves with the control (+0.59 to +0.74), and team quality adds almost nothing by itself (M3 − M0 t −1.1 at best).
- The blowout-leader effect is the stable part (−1.4 to −1.8 in every fold). The blowout-trailer effect has decayed to −0.3/−0.4 in the latest training window.
- The latest fold reaches t −2.2, but the pooled walk-forward is t −0.6, because fold 1 loses. The promotion bar is forward t ≥ 3 against the **live mid**. This is t −0.6 against a prior-mean baseline. **S656-1 stays shadow.** The shadow re-price should log the fold-3 M4 coefficients as a second version (F10-v2, §5) beside the CLA-656 version.

### 3.4 Live placed NBA legs by score state at the fill

These 156 NBA legs were placed after tip (`hz` < 0). 104 of them joined to a state row 0–42 s before the fill (15 games, Dec 16–23). Four Dec 23 games had no NBA rows on the tape. State is the leg's own team margin at the fill.

| State at fill | Legs | Games | Hit | Mean ask | Hit − ask | Game-clustered SE |
|---|---:|---:|---:|---:|---:|---:|
| Close (\|margin\| < 10) | 82 | 11 | 0.817 | 0.893 | **−7.6 pp** | 3.9 pp |
| Leading by 10+ | 8 | 4 | 1.000 | 0.926 | +7.4 pp | 0.4 pp |
| Trailing by 10+ | 14 | 4 | 0.929 | 0.903 | +2.6 pp | 5.5 pp |

| Split | Legs | Hit | Ask |
|---|---:|---:|---:|
| Close, NO legs | 49 (8 games) | 0.796 | 0.903 |
| Close, YES legs | 33 (10 games) | 0.848 | 0.878 |
| Period 1 at fill | 41 | 0.805 | 0.903 |
| Period 2 | 47 | 0.894 | 0.897 |
| Period 3 | 16 | 0.813 | 0.880 |

Reading:
- The live shortfall CLA-641/644 reported (live legs hit about 85% whatever the ask) sits in **close, early** game states. These are the states where F10 applies no shift, or a positive one for a close leader. Score state cannot explain it on this sample. Per-leg quote staleness at the fill (CLA-645/651: in-play legs widen and re-quote) is the better-supported explanation.
- Cross-check: the sibling follow-through CLA-677 measured the in-game shortfall at −3.3 pp on a wider panel (436 legs, 42 games), against −5.7 pp on the 16-game `j644` set used here. The state split above therefore comes from the smaller, more extreme sample. It should be re-run on CLA-677's panel before anyone reads it as a rule.
- Only 4 placed legs were NBA points YES floors filled in Q3 or later, the exact domain of F10. **F10 has no usable live test yet.**
- Policy is unchanged: in-play legs stay `LIVE_NEEDS_STATE_P` (BLOCK).

### 3.5 Cross-game independence of 90%+ legs (boosters, Dabble, combo efficiency)

Method: one leg per (game, class), taking the highest fresh mid in that game and class, with fresh mid 0.90–0.995. Residual e = y − mid. Per date, the pair sum is Σ_{i<j} e_i e_j, normalised by Σ_{i<j} √(v_i v_j). SE is date-clustered.

| Class | Dates | Legs | ρ (same date, different games) | SE |
|---|---:|---:|---:|---:|
| NBA NO ceilings | 17 | 104 | −0.015 | 0.027 |
| NBA YES < 96¢ | 17 | 104 | −0.040 | 0.027 |
| NBA YES 96¢+ (PROT proxy) | 17 | 45 | +0.035 | n/a (too few misses) |
| NHL NO points | 14 | 95 | −0.038 | 0.033 |
| NCAAB tail spreads | 19 | 679 | +0.002 | 0.005 |
| NCAAB tail totals | 19 | 644 | +0.018 | 0.019 |
| NCAAB ML | 19 | 147 | −0.013 | 0.028 |
| **All 90%+, mixed classes** | 21 | 1,818 | **+0.002** | 0.005 |
| All 90%+, ex-NCAAB | 18 | 857 | +0.008 | 0.010 |

At ρ = 0.01, a 4-leg cross-game ticket of 93% legs changes P(all hit) by under 0.1 pp. **Cross-game boosters price at the product of mids, and corr_credit stays 0.** This also supports CLA-656's Dabble reading: 90%+ legs on different games carry no slate factor at the mid. Any Dabble day-level clustering therefore comes from engine probabilities, not the slate. D656-1 itself (Dabble VR after mid anchoring) is still untestable, because no Dabble slips after Dec 11 with market mids are on disk.

### 3.6 W5: mid calibration by class × bucket × chronological fold

These are the brief's priority buckets: 90%+ legs, protected floors (NBA YES 96¢+ is the proxy, because the tracker panel carries no `*PROT` flag), NO ceilings and tail-total boosters. Folds: F1 Dec 3–9, F2 Dec 10–16, F3 Dec 17–25. Only cells with at least 30 legs are shown.

| Class | Bucket | F1 n / hit / mid / z | F2 n / hit / mid / z | F3 n / hit / mid / z |
|---|---|---|---|---|
| NBA NO ceiling | 90–94 | 276 / 0.924 / 0.917 / +0.40 | 538 / 0.913 / 0.918 / −0.50 | 576 / 0.936 / 0.919 / +1.50 |
| NBA NO ceiling | 94–96 | 122 / 0.951 / 0.948 / +0.16 | 221 / 0.941 / 0.948 / −0.48 | 230 / 0.952 / 0.948 / +0.30 |
| NBA NO ceiling | 96+ | 84 / 0.952 / 0.966 / −0.66 | 185 / 0.957 / 0.967 / −0.80 | 200 / 0.970 / 0.967 / +0.23 |
| NBA YES | 90–94 | 103 / 0.922 / 0.916 / +0.23 | 222 / 0.896 / 0.916 / −1.04 | 275 / 0.927 / 0.916 / +0.65 |
| NBA YES | 94–96 | — | 41 / 0.976 / 0.947 / +0.82 | 65 / 0.892 / 0.946 / −1.90 |
| NHL NO points | 90–94 | 197 / 0.883 / 0.917 / −1.69 | 131 / 0.954 / 0.916 / +1.56 | 45 / 0.978 / 0.918 / +1.46 |
| NCAAB tail total | 90–94 | 606 / 0.908 / 0.916 / −0.71 | 377 / 0.926 / 0.915 / +0.72 | 406 / 0.921 / 0.916 / +0.37 |
| NCAAB tail total | 94–96 | 168 / 0.958 / 0.948 / +0.63 | 116 / 0.957 / 0.947 / +0.49 | 128 / 0.906 / 0.946 / −1.98 |
| NCAAB tail total | 96+ | 137 / 0.956 / 0.970 / −0.93 | 103 / 0.981 / 0.970 / +0.62 | 66 / 0.970 / 0.970 / −0.03 |
| NCAAB tail spread | 96+ | 435 / 0.984 / 0.969 / +1.77 | 524 / 0.983 / 0.971 / +1.59 | 559 / 0.980 / 0.972 / +1.14 |

All 53 cells have |z| < 2 (max 1.98, leg-level; game clustering would widen them). Brier at the fresh mid is at or below Brier at the stale mid in 36 of 53 cells. The largest gaps are +0.0009 for fresh and −0.0015 against it (NBA YES 94–96¢, F3, 65 legs). Per cell, the re-quote gain is below noise; the pooled moved-game gain in §3.2 is the relevant number. The only persistent sign is NCAAB spreads at 96¢+ running about 1.2 pp above the mid in all three folds. This is the known NO-side surplus at the top of the ladder (CLA-184/273), and NCAAB is off live tickets anyway. NBA YES 96¢+ had too few legs per fold for a cell (45 one-per-game legs overall). The `*PROT` 96¢ rule rests on CLA-471/296, not on this panel.

---

## 4. Verdicts

| ID | Candidate | Pass-2 evidence | Verdict |
|---|---|---|---|
| R656-A | Re-quote the whole game on steam/news; use the fresh mid; no p shift | Brier +1.76e-4 (t 1.5) in moved games, ≈ 0 in quiet games; crossing legs hit at the fresh mid | **SUPPORT as an operating/audit rule.** Ship only after Blaine says yes. |
| CM683 | Per-unit co-move logit offset | 11/12 cells worse out of sample | **REJECT. Family closed.** |
| S656-1 | Halftime NBA state shift (F10) | Pooled 3-fold t −0.6; latest fold t −2.2; trail effect decaying; live shortfall sits in close games | **SHADOW, downgraded.** Log F10-v1 and F10-v2; no use. |
| S656-2 | Anti-aligned cross-team lint in lopsided live games | No new live pair data (4 games with a 10+ margin) | Shadow lint, unchanged |
| IND683 | Cross-game 90%+ independence (corr_credit 0) | ρ 0.002 ± 0.005 | **CONFIRMED** (supports existing rule) |
| D656-1 | Dabble mid-anchored independence | No new Dabble data with mids | Untestable; unchanged |

---

## 5. Spec changes for the shadow stage

These are additions to the CLA-656 §7.1 schema (`shadow_cla656_*.jsonl`). The new fields go in `shadow_cla683_*.jsonl`, one row per pool leg, with the same keys plus the following:

| Field | Type | Definition | Use |
|---|---|---|---|
| `mid_stale` | float | Mid at the previous pool build for the same ticker (null if new) | Audit |
| `mid_fresh` | float | Mid at this build (F1 `p_leg`) | Leg p |
| `game_move_60m` | float | F2: max \|mid_now − mid_{now−60m}\| over legs in the game with width ≤ 5¢ at both ends | Re-quote trigger at ≥ 0.03 |
| `crossed_90`, `crossed_96` | enum `none`/`up`/`down` | Whether `mid_stale` and `mid_fresh` straddle 0.90 / 0.96 | Audit; eligibility always uses `mid_fresh` |
| `comove_max_60m` | float | Signed drift of the most-moved other unit in the group | **Log only.** Never used for p, gate or rank (CM683 rejected) |
| `live_state` | enum `close`/`lead10`/`trail10`/`blowLead18`/`blowTrail18`/null | Own-team margin at evaluation, from the live tape (state row ≤ 120 s old) | In-play rows only |
| `state_age_s` | int | Seconds since that state row | Null-state guard |
| `p_live_state_v1` | float | F10 with CLA-656 coefficients (−1.49, −0.98, +0.63) | Shadow |
| `p_live_state_v2` | float | F10 with CLA-683 fold-3 M4 coefficients (−1.53, −0.31, +0.62) | Shadow |
| `tq_diff` | float | As-of mean final margin, team minus opponent | Shadow covariate for F10 |

Gate precedence is unchanged: `BLOCK` > `ALT_ONLY` > `HOLD_REQUOTE` > `ELIGIBLE`. Two new hold reasons:
- `REQUOTE_ELIGIBILITY_CROSSED`: set when `crossed_90` or `crossed_96` is not `none` within 10 minutes of submit. Re-pull the orderbook once more before the ticket is built.
- `LIVE_STATE_STALE`: set when an in-play row has `state_age_s` > 120 or a null state. Combined with `LIVE_NEEDS_STATE_P`, it stays BLOCK.

---

## 6. Pseudocode (R656-A as validated)

```
every pool build (5-15 min) and at T-30..T-2 min:
    for game in slate:
        if news_flag[game] or game_move_60m[game] >= 0.03 or sharp_move_60m[game] >= 0.02:
            HOLD_REQUOTE(game)                       # whole game, NHL: whole team on goalie news
            wait max(news_time + 20 min, now); refresh every orderbook in game
        for leg in game.legs:
            leg.p = p_leg(leg.ask, leg.bid)          # fresh mid; never shifted by comove or steam
            leg.crossed_90 = straddle(leg.mid_stale, leg.p, 0.90)
            leg.crossed_96 = straddle(leg.mid_stale, leg.p, 0.96)
            block if leg is PROT YES and leg.p < 0.96          # fresh mid only
            block if sport == NCAAB
            block if in play                                   # S656-1 stays shadow
            hold  if quote_age > 10 min or (crossed_* != none and minutes_to_submit <= 10)
    ticket builder: unchanged; p_ticket = product(leg.p) across games (corr_credit 0, IND683)
    shadow only: comove_max_60m, p_live_state_v1/v2, live_state, tq_diff
```

---

## 7. Prototype sketch (Python, **unexecuted**)

```python
from math import erf, sqrt
from statistics import NormalDist

N = NormalDist()
F10 = {"v1": {"blowLead18": -1.49, "blowTrail18": -0.98, "closeLead": 0.63},
       "v2": {"blowLead18": -1.53, "blowTrail18": -0.31, "closeLead": 0.62}}

def straddle(p_old, p_new, thr):
    if p_old is None:
        return "none"
    if p_old < thr <= p_new:
        return "up"
    if p_new < thr <= p_old:
        return "down"
    return "none"

def live_state(margin):
    if margin is None:
        return None
    if margin >= 18: return "blowLead18"
    if margin <= -18: return "blowTrail18"
    if margin >= 10: return "lead10"
    if margin <= -10: return "trail10"
    return "closeLead" if margin > 0 else "close"

def p_live_state(p_live_mid, state, version):
    d = F10[version].get(state, 0.0)
    p = min(max(p_live_mid, 1e-4), 1 - 1e-4)
    return N.cdf(N.inv_cdf(p) + d / 5.0)

def shadow_row(leg, prev_mid, game_move_60m, comove, state_row, now_s, minutes_to_submit):
    p = leg["ask"] if (leg.get("bid") or 0) < 0.30 else (leg["ask"] + leg["bid"]) / 2
    c90, c96 = straddle(prev_mid, p, 0.90), straddle(prev_mid, p, 0.96)
    hold = []
    if game_move_60m is not None and game_move_60m >= 0.03:
        hold.append("REQUOTE_GAME_STEAM_SYNC")
    if minutes_to_submit <= 10 and (c90 != "none" or c96 != "none"):
        hold.append("REQUOTE_ELIGIBILITY_CROSSED")
    row = {"mid_fresh": round(p, 4), "mid_stale": prev_mid, "crossed_90": c90, "crossed_96": c96,
           "game_move_60m": game_move_60m, "comove_max_60m": comove, "hold": hold}
    if leg.get("phase") == "live":
        age = None if state_row is None else now_s - state_row["ts"]
        st = None if (age is None or age > 120) else live_state(state_row["own_margin"])
        row.update({"live_state": st, "state_age_s": age,
                    "p_live_state_v1": None if st is None else p_live_state(p, st, "v1"),
                    "p_live_state_v2": None if st is None else p_live_state(p, st, "v2")})
        if st is None:
            row["hold"].append("LIVE_STATE_STALE")
    return row
```

---

## 8. Promotion criteria (updated)

Everything below needs Blaine's explicit yes, a single-contract paper test first, and the Dec 27+ holdout kept sealed until Backtest 05 releases it.

| ID | Promotion test |
|---|---|
| R656-A | Forward, at least 2 weeks: legs re-quoted by the trigger are calibrated to the fresh mid (\|z\| < 2, game-clustered); Brier(fresh) ≤ Brier(stale) in moved games; no increase in duplicate fills. No hit-rate claim is made, so no t ≥ 3 is needed. It is an audit rule. |
| S656-1 | Unchanged from CLA-656 §8, plus: (d) it must beat the **live Kalshi mid**, not the prior mean; (e) v1 and v2 are both counted, and only one may be promoted, with Holm correction. **Blocking gap:** no in-play NBA prop orderbook is captured. The live tape has state only, and `joined_ladder` has spreads/totals only. |
| Live shortfall (new note, not a candidate) | Close/early-state live legs −7.6 pp vs ask (11 games). This is descriptive only. Any rule from it must be pre-registered and tested on new live games (≥ 30 games, ≥ 150 legs, per `LIVE_LEG_STATUS.md`). |
| CM683 | Closed. Re-open only with a new data source that moves before Kalshi (true book stamps from F3) at walk-forward t ≥ 3. |

---

## 9. Multiple-testing ledger (this pass)

| # | Version | Result |
|---|---|---|
| 1 | CM683 HL, own-flat targets (3 sports) | null / worse |
| 2 | CM683 HL, all targets | null / worse (NBA t −1.9 harm) |
| 3 | CM683 FH, own-flat targets | null (best t +0.9) |
| 4 | CM683 FH, all targets | worse (NHL, NCAAB t ≈ −2) |
| 5 | R656-A fresh vs stale, by game-moved | +1.76e-4, t 1.5 (operating rule, no probability claim) |
| 6 | S656-1 M1 re-scored on 3 folds | pooled t −0.6 |
| 7 | M3 team quality alone | null |
| 8 | M4 state given team quality | pooled t −0.6; fold 3 t −1.9 |
| 9 | Cross-game 90%+ independence | ρ 0.002 ± 0.005 (null, as hypothesised) |

That makes 9 versions and 0 promoted, to be added to the running live/sharp ledger: CLA-656's 6 plus these 9 gives 15 on this topic. W3, W5 and the live-state table are descriptive and were not fitted.

---

## 10. Limits

- The tracker panel has no `*PROT` flag. The NBA YES 96¢+ cells are a proxy, and the one-leg-per-game ρ cell is too thin to estimate (45 legs).
- No NFL, NCAAF or MLB legs are in the tracker panel, so CM683 and the cross-game ρ cover NBA, NHL and NCAAB only.
- The live join covers 15 games, and the blowout cells hold 4 games each. The close-state shortfall is a 2-SE result on 11 games and is not a rule.
- F10 still has no live-mid comparison, because there are no in-play NBA prop quotes on disk.
- The game-moved trigger is evaluated on H→L tracker mids, not on the 60-minute rolling window the spec uses. The two windows overlap but are not identical.
- Leg-level z in W3/W5 understates uncertainty where several legs share a game.

---

## 11. Handoff

- **Devon (builder):** add the `mid_stale`, `crossed_90`/`crossed_96` and `REQUOTE_ELIGIBILITY_CROSSED` audit fields to the shadow stage (spec §5; do not touch live code without Blaine's yes). The one data build that unblocks S656-1 is a 60 s in-play orderbook capture for NBA points ladders, keyed to the `live_state_v1` tape.
- **Maya (red team):** the close-state live shortfall (§3.4) is the next thing to break. Check whether those 82 legs were filled on quotes older than 60 s (CLA-645 `qage`), and whether 3 of the 11 games carry most of the misses.
- **Sora (explorer):** NHL in-game analogue of P4. NHL ladders never tripped the 3¢ game-move trigger in December. Is that because NHL points ladders are re-quoted less often, or because NHL news lands mostly at the 2:30 PM PT goalie window, outside H→L?

Files: `research/claude_architect/reports/CLA-683_scripts/` (README with programs and golden values; `cm683.jsonl`, `w1`–`w5` outputs, `nba_state.jsonl`, `live683.jsonl`, `ht683_nba.jsonl`).
