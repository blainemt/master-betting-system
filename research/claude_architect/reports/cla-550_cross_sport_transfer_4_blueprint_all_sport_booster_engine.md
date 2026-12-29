# CLA-550 — Cross-Sport Transfer 4: Blueprint for an all-sport booster engine

**Worker:** Claude Architect, worker 4. **Written:** December 28, 2026, 01:52–02:20 PT.
**Status:** research, spec and prototype only. No bets, no RFQs, no production edits, no databases opened. The December 27+ holdout stays sealed: every input ends at game date 2026-12-26 or earlier.
**Reference input:** `research/discovery/all_sport_booster_universe.md` (GB-145), section 4.
**Scripts and outputs:** `research/claude_architect/reports/CLA-550_scripts/` (README has every program and golden value).
**Builds on:** CLA-179, CLA-210, CLA-269, CLA-298, CLA-364, CLA-403 (booster engine line) and CLA-542 (combo access map).

> **Tooling note.** `python3` is refused in this runner. Every number below came from inline `jq` on jq-readable extracts. The Python prototype in section 8 has **never been executed**.

---

## 1. Bottom line

1. **The blueprint does not transfer as one engine. It transfers as one skeleton with a per-sport parameter table.** Of the six GB-145 components, only one (independent tail-total NO boosters) beats the ask in more than one sport, and that lead sits in the late-December half of the sample.
2. **Tail-total NO (the "extreme Over" NO leg):** NBA +5.0 pp against ask (94 legs, SE 3.0) and NHL +7.0 pp (43 legs, SE 3.3) in the 82–97c band. NCAAB is calibrated (−0.4, 85 legs). NFL and NCAAF are too thin (6 and 1 placed legs). Pooled outside NCAAB: **9 misses against 17.4 expected** (144 legs, one-sided Poisson p = 0.021). Split chronologically: **7 against 8.8** in the first half (calibrated), **2 against 8.6** in the second half (Dec 8–26 NHL, Dec 21–26 NBA). This stays a **shadow lead (F550-1)**, well below the forward t ≥ 3.0 bar.
3. **Cross-sport pooling helps only for tail-total NO.** An offset learned on *other* sports and applied walk-forward improved NBA tail-total NO Brier by −0.00196 (z −3.0 on 67 scored legs). For every other component, any learned offset (own sport, other sports or pooled) ties the ask or loses to it. Spread NO with an own-sport offset is significantly worse than the ask (all sports, z +2.36).
4. **The base-rate layer does not transfer at a fixed σ multiple.** The walk-forward rule "NO Over close + 2σ" hits **95.2% in NHL, 95.8% in MLB and 96.6% in NFL**, against **97.4% in NCAAB, 98.1% in NBA and 98.7% in NCAAF** (Normal reference 97.7%). Count sports have fatter right tails. The tables are stable across chronological halves (within 0.8 pp in the large samples). The engine therefore needs a per-sport `k_s` for each target probability, not one global k (table in section 6.3).
5. **Protected-floor haircut transfers NBA → NFL in sign.** `*PROT` YES at 82–97c: NBA −4.8 pp (587 legs, z −2.9), NFL −8.6 pp (59 legs, z −1.2). An NBA-learned haircut improves NFL Brier slightly (−0.00114, z −0.2). Keep the existing rule in both sports: **`*PROT` YES only at 96c+** (CLA-210, CLA-276). NHL, NCAAF and MLB have **no `*PROT` series**, so they have no allowed YES player-prop leg at all.
6. **NO ceilings are priced at the ask in every sport that has them** (NBA +0.4, NHL +1.7, NFL −1.2). They are calibrated filler, not boosters. Offsets hurt (NFL own-sport z +2.24).
7. **Dabble structural unders transfer NBA → NHL.** NBA 88.5% against p 0.872 (26 legs); NHL 84.0% against p 0.786 (106 legs). Other NHL Dabble legs over-predict (58.5% against 0.634).
8. **Multiplier efficiency ranks components the same way in every sport.** Realised payout per unit of miss risk, `ln(1/ask)/(1 − hit)`: NHL tail-total NO 2.65, NBA tail-total NO 1.79, NHL NO ceilings 1.25, NBA NO ceilings 1.10, NBA `*PROT` 0.73, NFL `*PROT` 0.61. The priced value is about 1.06 for every cell.
9. **0 promotions.** Five forward tests (F550-1 to F550-5) are specified for when Blaine opens the holdout. MLB analogs wait for the 2027 season: the combo collection had 0 MLB series on Dec 26.

---

## 2. What the blueprint says and what was tested

GB-145 section 4 lists six components. This brief maps each to a measurable class (`comp` in the scripts) and tests whether it carries across the six core sports.

| GB-145 component | Measured class in this brief | Notes |
|---|---|---|
| 1. Independent tail totals and alt spreads | `B1_total_no` (TOTAL / TEAMTOTAL / 1H/1Q TOTAL, NO side); `B1y_total_yes` (floors, YES); `B2_spread_no` | Vetoes: NHL goalies/xG/refs, NBA pace, NFL wind, MLB parks |
| 2. Role-locked structural NO ceilings | `B3_prop_no` | Role lock itself was rejected in CLA-210; tested here as a class |
| 3. Live cushion scanner | Not testable here (pre-game panels only) | CLA-124 cushion tables; shadow only |
| 4. RFQ haircut map | Section 4.7 (reused GB-145 credits) plus section 4.5 efficiency | No RFQs sent |
| 5. Game-script stacking | Section 4.7 same-game dispersion (reused CLA-403) | Same-game legs are haircut in RFQ quotes |
| 6. Integration (`*PROT` mandatory, no NCAAB live, Dabble 16) | `B4_prot_yes`, `B5_unprot_yes` (blocked by rule), NCAAB research-only | Standing rules |

Moneyline legs (`B0_ml_*`) and spread YES (`B2y`) appear in the tables for completeness. Samples are tiny (under 40 legs per sport).

---

## 3. Data and method

### 3.1 Sources (all read-only, all jq-readable, none from a database)

| Panel | Rows | Span | Used for |
|---|---|---|---|
| CLA-295 `wf_plc.jsonl`: placed unique Kalshi legs | 7,272 | Nov 8 – Dec 26 | Calibration against ask by sport × component (P1), walk-forward transfer (P2), halves (P5) |
| Unified game totals (P3): NFL `nfl_feat` (REG 2010+), MLB `mlb_feat`, NBA `nba_feat`, NCAAB `analysis_2027`, NCAAF `gx`, NHL `g_hist` + `g_2026` | 18,178 games | 2010 – Dec 26, 2026 | σ-standardised tail-rung base rates by sport |
| CLA-269 `shadow_dabble16_replay.jsonl` | 380 graded selected legs | Oct 21 – Dec 25 | Dabble 16-leg accuracy by sport |
| Reused results: GB-145 RFQ credits, CLA-403 same-game dispersion, CLA-364 ticket-leg miss attribution, CLA-542 keep ratio | — | — | Sections 4.7 and 9 |

### 3.2 Walk-forward and leakage controls

- **Prediction timestamp.** The placed-leg ask is the price at placement (pre-tip). Offsets in P2 use only legs from strictly earlier *dates*: the state updates after a whole date is scored, so same-day outcomes never leak.
- **Shrinkage.** Offset = Σ(y − ask) / (n + 50), added to the ask and clipped to [0.01, 0.995].
- **σ rungs (P3).** σ_s is the SD of (final total − closing total) over strictly earlier dates. Burn-in is 200 games, or 80 for NBA and NCAAF. NHL files carry no closing total, so its residual is the final total minus the expanding mean total. That inflates NHL σ slightly and is labelled where it matters.
- **Holdout.** Every input filters `d < 2026-12-27`.
- **Clustering.** SEs are clustered by game (`gk`), because rungs on one game are not independent.

### 3.3 Known limits

- The placed panel is **selected by the production builder**, so it measures "legs we chose", not the whole market. CLA-542 showed allowed and blocked legs both hit at their ask on unselected panels, so selection is unlikely to fake a calibration gap. It can, however, concentrate a lead in a few slates.
- Cells where every leg hit have a clustered SE of 0. Their printed z values (for example NCAAF total YES z 29) mean nothing. They are marked "all hit" below.
- NFL and NCAAF Kalshi team-market samples are tiny: NFL has 6 tail-total NO and 5 spread NO legs placed; NCAAF has 1 and 15.
- MLB: no Kalshi combo series in season and no placed legs. Only base rates are measured.

---

## 4. Results

### 4.1 Component × sport calibration at the ask (P1, 82–97c, cells with 15+ legs)

| Sport | Component | Legs | Games | Slates | Hit | Ask | Hit − ask (pp) | SE | z |
|---|---|---|---|---|---|---|---|---|---|
| NBA | tail-total NO | 94 | 44 | 12 | 0.926 | 0.876 | **+5.0** | 3.0 | 1.63 |
| NBA | total YES floor | 116 | 51 | 14 | 0.853 | 0.875 | −2.1 | 4.6 | −0.47 |
| NBA | spread NO | 109 | 55 | 13 | 0.853 | 0.867 | −1.3 | 4.3 | −0.31 |
| NBA | prop NO ceiling | 1,749 | 140 | 20 | 0.904 | 0.900 | +0.4 | 0.8 | 0.45 |
| NBA | `*PROT` YES | 587 | 40 | 7 | 0.847 | 0.895 | **−4.8** | 1.6 | **−2.93** |
| NBA | unprotected YES prop (blocked by rule) | 956 | 149 | 25 | 0.895 | 0.895 | 0.0 | 1.0 | 0.01 |
| NHL | tail-total NO | 43 | 37 | 11 | 0.953 | 0.883 | **+7.0** | 3.3 | 2.13 |
| NHL | total YES floor | 19 | 17 | 6 | 0.895 | 0.864 | +3.1 | 7.0 | 0.44 |
| NHL | spread NO | 37 | 32 | 13 | 0.838 | 0.878 | −4.0 | 6.6 | −0.61 |
| NHL | prop NO ceiling | 838 | 110 | 15 | 0.906 | 0.889 | +1.7 | 1.2 | 1.37 |
| NFL | prop NO ceiling | 354 | 39 | 8 | 0.887 | 0.899 | −1.2 | 1.3 | −0.98 |
| NFL | `*PROT` YES | 59 | 7 | 4 | 0.797 | 0.883 | **−8.6** | 7.0 | −1.23 |
| NFL | unprotected YES prop (blocked) | 33 | 13 | 6 | 0.909 | 0.879 | +3.0 | 4.6 | 0.66 |
| NFL | tail-total NO / spread NO | 6 / 5 | 3 / 3 | 3 / 3 | 6 of 6 / 3 of 5 | 0.877 / 0.890 | — | — | too thin |
| NCAAB (research only) | tail-total NO | 85 | 61 | 6 | 0.894 | 0.898 | −0.4 | 4.0 | −0.09 |
| NCAAB | total YES floor | 155 | 92 | 5 | 0.832 | 0.896 | −6.4 | 4.4 | −1.46 |
| NCAAB | spread NO | 184 | 135 | 9 | 0.908 | 0.900 | +0.8 | 2.2 | 0.36 |
| NCAAF | total YES floor | 18 | 16 | 1 | 18 of 18 | 0.901 | all hit, one slate | — | — |
| NCAAF | spread NO | 15 | 15 | 2 | 0.800 | 0.888 | −8.8 | 10.5 | −0.84 |
| MLB | — | 0 | — | — | — | — | offseason, 0 combo series | — | — |

**At 90–97c only:** NBA tail-total NO 28 of 28 at 0.925 (all hit). NHL tail-total NO 0.952 against 0.926 (21 legs). NBA `*PROT` YES 0.875 against 0.928 (312 legs, −5.3 pp, z −2.57). NCAAB tail-total NO 0.848 against 0.918 (46 legs, −7.0). NCAAB spread NO 0.961 against 0.927 (103 legs, +3.4, z 1.77). NFL prop NO 0.937 against 0.939 (189). NHL prop NO 0.937 against 0.923 (365).

**Reading.** Only the tail-total NO class is positive in two sports. NO ceilings sit at the ask everywhere. Protected floors are negative wherever they exist. Spreads are negative or flat outside NCAAB, and NCAAB is barred from live tickets.

### 4.2 Does a learned offset transfer across sports? (P2, walk-forward Brier)

ΔBrier = Brier(ask + offset) − Brier(ask), ×10⁴. Negative is better. z is game-clustered. The "other" arm uses only the other sports' earlier legs and is scored where that pool has 30+ legs.

| Sport | Component | Legs | Brier at ask | Own sport | Other sports (n scored) | Pooled |
|---|---|---|---|---|---|---|
| NBA | tail-total NO | 94 | 0.0682 | −5.4 (z −0.59) | **−19.6 (z −3.01, 67)** | −6.5 (−0.42) |
| NHL | tail-total NO | 43 | 0.0511 | −16.3 (−1.22) | −21.9 (z −4.52, 20 — all hit, z not meaningful) | −17.1 (−1.13) |
| NCAAB | tail-total NO | 85 | 0.0971 | +33.4 (+1.95) | +3.8 (+0.33, 85) | +20.9 (+1.23) |
| All | tail-total NO | 229 | 0.0741 | +6.8 (+0.84) | −5.4 (−0.81) | +0.7 (+0.07) |
| All | spread NO | 350 | 0.1075 | **+12.9 (z +2.36)** | +1.5 (+0.32) | +5.7 (+1.63) |
| NHL | spread NO | 37 | 0.1342 | +38.0 (+1.43) | +15.9 (+2.01, 30) | +14.9 (+0.87) |
| All | total YES floor | 318 | 0.1240 | +1.6 (+0.16) | +6.5 (+0.79) | +5.5 (+0.66) |
| All | prop NO ceiling | 2,941 | 0.0868 | +1.6 (+0.92) | +1.2 (+1.11) | +0.7 (+0.91) |
| NFL | prop NO ceiling | 354 | 0.0962 | **+7.8 (z +2.24)** | +2.9 (+1.14) | +4.0 (+1.39) |
| All | `*PROT` YES | 646 | 0.1333 | −13.6 (−1.48) | −14.3 (−1.21) | −14.8 (−1.38) |
| NBA | `*PROT` YES | 587 | 0.1296 | −14.4 (−1.61) | −23.6 (−1.80, 138) | −15.2 (−1.42) |
| NFL | `*PROT` YES | 59 | 0.1697 | −5.7 (−0.12) | −11.4 (−0.20, 46) | −11.1 (−0.23) |

**Reading.**
- **Tail-total NO outside NCAAB** is the only class where borrowing other sports' record helps. NCAAB's own offset hurts it (+33.4), so NCAAB and the pro sports should not share a tail-total pool.
- **Protected floors** carry a haircut in the same direction in NBA and NFL. Every arm improves Brier, but none reaches |z| 2. That matches the standing 96c+ rule, which removes these legs rather than re-pricing them.
- **NO ceilings and spreads**: the ask is the probability. Any offset adds noise.

### 4.3 Where the tail-total NO lead comes from (P5)

| Sport | Legs | Misses | Expected at ask | First half (dates, misses / expected) | Second half (dates, misses / expected) |
|---|---|---|---|---|---|
| NBA | 94 | 7 | 11.7 | Nov 11 – Dec 21: 5 / 5.8 | Dec 21 – Dec 26: 2 / 5.8 |
| NHL | 43 | 2 | 5.0 | Nov 11 – Dec 8: 2 / 2.6 | Dec 8 – Dec 26: 0 / 2.4 |
| NFL | 6 | 0 | 0.7 | 0 / 0.4 | 0 / 0.4 |
| NCAAF | 1 | 0 | 0.1 | — | — |
| **Outside NCAAB** | **144** | **9** | **17.4** (p 0.021) | **7 / 8.8** (p 0.35) | **2 / 8.6** (p 0.009) |
| NCAAB (research) | 85 | 9 | 8.7 | 3 / 4.4 | 6 / 4.3 |

By series: KXNBATOTAL 4 misses against 7.3 expected (59 legs), KXNBATEAMTOTAL 2 against 4.0 (33), KXNHLTOTAL 2 against 4.8 (41).

**Maya's read:** the full lead is one late-December stretch: six NBA slates and about ten NHL slates. The first half is priced. That is the shape a hot streak or a builder selection change would produce, as well as a real edge. The class has also been tested in CLA-298, CLA-364 and CLA-403. Logged as **F550-1 (shadow)**. Promotion needs fresh forward data.

### 4.4 Base-rate layer: σ-standardised tail rungs by sport (P3)

Rule tested: **NO on "total ≥ close + k·σ_s"**, where σ_s is the walk-forward SD of (final − close). The mirror rule is **YES floor on "total ≥ close − k·σ_s"**.

| Sport | Games scored | σ_s (last) | k = 1.5 NO Over | k = 2 NO Over | k = 2.5 NO Over | k = 2 first / second half | k = 1.5 YES floor | k = 2 YES floor |
|---|---|---|---|---|---|---|---|---|
| Normal reference | — | — | 0.933 | 0.977 | 0.994 | — | 0.933 | 0.977 |
| MLB (2023 – Aug 2025) | 6,146 | 4.41 runs | 0.915 | **0.958** | 0.982 | 0.961 / 0.955 | 0.979 | 1.000 |
| NHL (2023-24 – Dec 22, 2026) | 4,332 | 2.32 goals* | 0.927 | **0.952** | 0.988 | 0.956 / 0.947 | 0.970 | 0.986 |
| NFL (2010 – Dec 25, 2026) | 4,197 | 13.2 pts | 0.920 | **0.966** | 0.987 | 0.967 / 0.964 | 0.950 | 0.988 |
| NCAAB (2026-27, to Dec 23) | 1,981 | 16.8 pts | 0.934 | 0.974 | 0.989 | 0.976 / 0.973 | 0.939 | 0.984 |
| NBA (2026-27, to Dec 25) | 263 | 17.5 pts | 0.947 | 0.981 | 0.992 | 0.977 / 0.985 | 0.962 | 0.989 |
| NCAAF (Oct 27 – Dec 26, 2026) | 231 | 14.7 pts | 0.948 | 0.987 | 1.000 | 0.991 / 0.983 | 0.957 | 1.000 |

\*NHL σ is measured around the expanding mean total, not a closing line.

**Findings.**
- Count sports (MLB, NHL, NFL) have **right tails 1.1–2.5 pp fatter than Normal at 2σ**. Basketball is at Normal or thinner. A single k would over-state MLB and NHL NO Over boosters by about 2 pp, which is a third to a half of their whole miss budget.
- Left tails are thin in every sport (totals cannot go below zero, and blowouts slow scoring), so floors at 2σ are 98.4–100%. But **placed total YES floors lose against the ask** (NBA −2.1, NCAAB −6.4 pp; 4.1), because the placed rungs sit near the line, not at 2σ. The market already prices the rungs we can buy. The thin left tail is not a free edge.
- Stability: k = 2 halves agree within 0.9 pp in MLB, NHL, NFL and NCAAB.
- Cross-check with existing priors: the NHL NO Over 9.5 rung is about 1.5σ above a 6.2 mean, and P3 gives 92.7%. That matches CLA-364's 0.925 from finals, and also shows that **94c+ NHL NO Over 9.5 asks are above base rate** unless the goalie/xG filter has moved the game.

### 4.5 Multiplier efficiency by sport and component (P4)

`eff = ln(1/ask) / (1 − hit)` is log-multiplier gained per unit of miss probability. A fairly priced 88–90c leg scores about 1.06.

| Sport | Component | Legs | ln(M) per leg | Miss rate | eff realised | eff priced | EV per $1 of leg |
|---|---|---|---|---|---|---|---|
| NHL | tail-total NO | 43 | 0.124 | 0.047 | **2.65** | 1.06 | +$0.079 |
| NBA | tail-total NO | 94 | 0.132 | 0.074 | **1.79** | 1.07 | +$0.057 |
| NHL | prop NO ceiling | 838 | 0.118 | 0.094 | 1.25 | 1.06 | +$0.019 |
| NCAAB | spread NO (research) | 184 | 0.105 | 0.092 | 1.15 | 1.05 | +$0.009 |
| NBA | prop NO ceiling | 1,749 | 0.105 | 0.096 | 1.10 | 1.05 | +$0.004 |
| NBA | unprotected YES (blocked) | 956 | 0.111 | 0.105 | 1.06 | 1.06 | $0.000 |
| NCAAB | tail-total NO (research) | 85 | 0.108 | 0.106 | 1.01 | 1.05 | −$0.004 |
| NBA | spread NO | 109 | 0.143 | 0.147 | 0.97 | 1.07 | −$0.016 |
| NFL | prop NO ceiling | 354 | 0.106 | 0.113 | 0.94 | 1.05 | −$0.013 |
| NBA | total YES floor | 116 | 0.134 | 0.147 | 0.91 | 1.07 | −$0.025 |
| NHL | spread NO | 37 | 0.130 | 0.162 | 0.80 | 1.07 | −$0.046 |
| NBA | `*PROT` YES | 587 | 0.111 | 0.153 | 0.73 | 1.06 | −$0.054 |
| NCAAB | total YES floor | 155 | 0.110 | 0.168 | 0.65 | 1.06 | −$0.071 |
| NFL | `*PROT` YES | 59 | 0.124 | 0.203 | 0.61 | 1.06 | −$0.097 |

The ranking is consistent across sports: tail-total NO, then NO ceilings, then spreads and floors, with protected floors under 96c last. Combined with the RFQ credit evidence in 4.7, the payout-per-risk order for an all-sport engine is: **independent tail-total NO > NO ceilings from other games > anything same-game > `*PROT` YES under 96c (blocked)**.

### 4.6 Dabble 16-leg accuracy by sport (CLA-269 selector replay)

| Sport | Leg type | Legs | Hit | Mean p | Brier |
|---|---|---|---|---|---|
| NBA | structural under | 26 | 0.885 | 0.872 | 0.104 |
| NBA | other | 200 | 0.645 | 0.613 | 0.232 |
| NHL | structural under | 106 | **0.840** | 0.786 | 0.141 |
| NHL | other | 130 | 0.585 | **0.634** | 0.246 |
| NFL | other | 18 | 0.778 | 0.620 | 0.203 |

Structural unders (role-locked "less" legs: NHL goals/assists on depth players, NBA double-double "less") beat their model p in both sports that have them. Other NHL Dabble legs are over-predicted by 4.9 pp. For a 16-leg slip, swapping three "other" NHL legs for structural NHL unders adds about +0.75 expected hits ((0.840 − 0.585) × 3), with no change to slip size. NFL, NCAAF and MLB have no structural-under sample yet.

### 4.7 Independence and RFQ credit (reused, not re-measured)

- **RFQ credit (GB-145, Dec 26):** independent legs from other sports or other games are paid 99–101% of 1/ask (NHL NO Over 9.5, NCAAF spread NO, NBA other-game totals). Same-game additions are paid 92–96%, and twice made the best quote worse. A 99–100c leg can drive away the best maker.
- **Same-game miss dispersion of 85–95c NO ceilings (CLA-403):** NBA 1.006 (114 games), NFL 0.917 (18), NHL 1.228 (63). The NHL figure is the only one above 1. It supports CLA-403's caps: NBA 6, NFL 3 and NHL 1 per team, and one game-level leg per game.
- **Cross-game correlation:** zero within prop NO (CLA-087, CLA-179 miss-pair ratio 0.91).
- **Ticket-leg miss attribution (CLA-364 P3, Dec 3–26):** team tails 38 misses against 47.8 expected (348 ticket-legs); `*PROT` YES 116 against 73.6 (622); NCAAB 169 against 146.1 (1,043); player NO 408 against 389.8 (2,934); unprotected YES 161 against 137.1 (810).
- **Fill composition (CLA-403):** NO-only tickets filled at 0.99–1.02 of posted at 100x/250x/500x and 1,869x on a 1000x target. YES/PROT-heavy tickets filled at 0.67–0.75 at 100x.

---

## 5. Per-sport transfer cards

Every card follows the same order: the analog, the data, the expected effect on leg hit probability, and the test plan. "Expected effect" is the change in true hit rate against the mid when the engine admits a leg, versus a random leg in the same price band.

### 5.1 NBA

- **Analog.** The reference sport. Booster legs: KXNBATOTAL / TEAMTOTAL NO at close + 1.55σ or more (σ about 17.5), and NO ceilings from other games. Anchors: winning-side YES (`KXNBAGAME` is YES-only) and `*PROT` floors at 96c+ only.
- **Data.** Placed legs 6,003 (Nov 8 – Dec 26); CLA-085 `nba_feat` 344 games with close and quarter scores; CLA-298 as-of quote table (103k rows); 10 `*PROT` series.
- **Expected effect.** Tail-total NO: +0 to +5 pp against ask. The point estimate is +5.0 (SE 3.0), but the first half is priced, so plan on +1 to +2. NO ceilings: 0 (priced). `*PROT` YES under 96c: −5 pp, so blocked. Overtime trap: CLA-179's BP-88 veto split 95.3% against 95.7%, so no veto is needed.
- **Test plan.** F550-1 (tail-total NO forward, section 10). Also re-run P3 on the full 2026-27 season at the All-Star break with the k table frozen today.

### 5.2 NFL

- **Analog.** KXNFLTOTAL / TEAMTOTAL NO at close + 1.85σ (σ about 13.2; for example NO Over 64.5 with a 41.5 close is +1.75σ). Spread NO beyond margin 19–24 (CLA-106: margin 19 hits 91.6%, margin 24 hits 95.1%). Wind 15+ mph under-tail rule (CLA-364: +5.1 / +5.6 pp, train/test). `*PROT` floors at 96c+ only (8 series).
- **Data.** `nfl_feat` 7,504 games 1999–2026 (weather null for 117 of 161 outdoor 2026 games — trap); `nfl_wf_legs` 68,865 walk-forward tail legs; placed legs 803 (mostly prop NO).
- **Expected effect.** Tail-total NO: 0 to +1 pp (only 6 placed legs; the market is liquid and closes sharp). Wind veto on Over-side YES: +2 to +5 pp on affected games, about one or two games a week. `*PROT` under 96c: −8.6 pp observed, so blocked.
- **Test plan.** F550-2 (k table, section 10) on the remaining 2026 weeks plus playoffs. Score the wind rule only where nflverse weather is non-null, and say so (missing weather must not count as calm).

### 5.3 NHL

- **Analog.** The second reference sport. KXNHLTOTAL NO Over 9.5 / 10.5 (about 1.5σ / 2σ). The goalie/xG filter from CLA-084 (CLA-120: the xG twin fails on tail totals) is a veto only. Team-total NO; spread NO not admitted (−4.0 pp). **No `*PROT` series, so no YES player props.** NO ceilings are calibrated filler, capped at one per team.
- **Data.** 4,535 finals 2023–2026 (`g_hist`, `g_2026`) including empty-net goal flags and referee crews; CLA-084 `wf_lr` tail-leg walk-forward; MoneyPuck goalie table; placed legs 1,293.
- **Expected effect.** Tail-total NO: +1 to +3 pp against ask at 85–93c. The observed +7.0 is concentrated after Dec 8. At 94c+ the ask is above the 92.5% base rate, so expect −1 to −2 pp unless a goalie confirmation moves the true rate. Dabble structural unders: +5.4 pp over model p.
- **Test plan.** F550-1 (pooled with NBA) and F550-4 (Dabble NHL structural unders). Goalie confirmation at about 2:30 PM PT is a hard prerequisite on NHL Dabble slates, and the shadow writer must record goalie status at build time.

### 5.4 NCAAB (research only; never on live Kalshi tickets)

- **Analog.** KXNCAAMBTOTAL NO at close + 1.7σ (σ about 16.8); spread NO at 90–97c. The NCAAB price cap holds (CLA-181/208).
- **Data.** `analysis_2027` 2,233 lined games (DraftKings open/close, finals, as-of tempo); `cbb/summaries` 2,757 ESPN summaries with play-by-play; placed legs 654.
- **Expected effect on a live ticket: not applicable (excluded).** As research: tail-total NO is priced (−0.4); spread NO at 90–97c is +3.4 pp (z 1.8); total YES floors are −6.4 pp. The own-sport offset hurts tail-total NO Brier (+33.4×10⁻⁴), so **NCAAB must not share a tail pool with the pro sports.**
- **Test plan.** Shadow tracking only: S550-NCAAB records spread NO 90–97c forward. No promotion path exists unless Blaine lifts the exclusion.

### 5.5 NCAAF

- **Analog.** KXNCAAFTOTAL / TEAMTOTAL NO at close + 1.55σ (σ about 14.7), and spread NO in bowl games. Opt-outs are already priced (CLA-531). No `*PROT` series.
- **Data.** `gx` 311 games (Oct 27 – Dec 26), CLA-086 `cfb_team_plays`; placed 43 legs.
- **Expected effect.** 0 pp against ask. Total YES floors went 18 of 18 on one slate and spread NO 12 of 15, which is noise in both directions. Bowl season gives about 40 games in total. It cannot carry a separate parameter set: borrow NFL's skew class with NCAAF σ.
- **Test plan.** Fold into F550-2. Keep the S542-2 `secure_unproven` label until 60 graded NCAAF booster legs exist.

### 5.6 MLB (2027 season)

- **Analog.** NO Over close + 1.9σ (σ about 4.4 runs; for example NO Over 13.5 on an 8.5 close is +1.1σ, only about 90%). Run-line NO on big favourites. Park and wind filters keyed by **venue id** (CLA-086 trap). No `*PROT`, so no YES player props, if MLB props ever enter the collection.
- **Data.** `mlb_feat` 6,352 games 2023 – Aug 2025 with weather, venue, close total, run line, probable pitchers; `mlb_wf_legs` 155,970 walk-forward legs. **0 MLB series in the combo collection on Dec 26.**
- **Expected effect.** Unknown against Kalshi asks. The base-rate layer says a Normal-σ engine would over-state MLB NO Over by 1.9 pp at 2σ. CLA-191 found the MLB total is a median line, so the right tail is fatter than the left by construction.
- **Test plan.** F550-5: on opening week 2027, check the collection for MLB series. If they are present, run the shadow writer for 30 slates before any review.

---

## 6. Engine specification (skeleton + per-sport parameter table)

### 6.1 Leg features (exact definitions)

| Feature | Definition |
|---|---|
| `mid` | (best YES bid + best YES ask)/2 for the side being bought, at build time `tb` (last quote at or before `tb`) |
| `width` | ask − bid in dollars; legs with `width > 0.05` are not admitted (CLA-125 quote-width trap) |
| `p_leg` | `min(mid, cap_s,c)`; caps: NO ceilings 0.965 (CLA-403), NBA/NFL `*PROT` YES only with `ask ≥ 0.96` |
| `comp` | Classifier in the README: B1 total NO, B1y total YES, B2 spread NO, B3 prop NO, B4 `*PROT` YES, B5 unprotected YES |
| `k_rung` | For totals: `(line − close_total) / σ_s`, where `close_total` is the consensus sportsbook close (or the Kalshi 50c rung if no book line) and σ_s comes from the sport table, refreshed weekly on strictly earlier games |
| `p_base` | Sport base rate at `k_rung` from the frozen P3 table (linear interpolation between k = 1.5, 2, 2.5) |
| `base_gap` | `p_base − mid`; a monitor, never an admission input until F550-2 passes |
| `ukey` | Exposure unit: player id for props; `game|total`, `game|margin` (spread plus moneyline) and `game|teamtotal|team` for team markets |
| `same_game_n` | Count of legs already on the ticket with the same game key |
| `veto` | Sport veto flags (6.4) |

### 6.2 Admission rules (all sports)

1. Kalshi-eligible series in the combo collection; **NCAAB never** on a live ticket; sport is in the core 6.
2. `0.82 ≤ ask ≤ 0.97` for boosters (`B1`, `B3`); 98c+ is watch-only (CLA-269: 98c NO ceilings −2.5 pp).
3. Any YES player prop must be `*PROT` **and** `ask ≥ 0.96`. Unprotected YES props are never admitted.
4. `B2` spread NO and `B1y` total YES floors: **shadow only** (negative in every sport with data).
5. One game-level leg per game. Team caps on NO ceilings: NBA 6, NFL 3, NHL 1.
6. Copy cap 1 per unit per wave (CLA-269). If the safer rung of a player is at its exposure cap, **switch to a different player**; never drop to a tighter rung of the same player.
7. Rank by keep ratio `ln(ask)/ln(mid)` (CLA-542), then by `p_leg`.
8. Re-quote after each addition and confirm the best maker still quotes (GB-145). This is an RFQ-side check for the live placer, not this research engine.

### 6.3 Per-sport parameter table (frozen Dec 28, 2026; research values)

| Sport | σ_s (total) | Right-tail class | k for 95% NO Over | k for 97.5% | Tail pool | `*PROT` exists | Veto set |
|---|---|---|---|---|---|---|---|
| NBA | 17.5 | thin (Normal) | 1.54 | ~2.0 | PRO | yes (10) | none extra (OT veto null) |
| NFL | 13.2 | fat | 1.83 | ~2.25 | PRO | yes (8) | wind ≥ 15 mph (Over side), weather-null flag |
| NHL | 2.3* | fat | 1.96 | ~2.3 | PRO | no | starting goalie unconfirmed, backup goalie, pulled-goalie script |
| NCAAB | 16.8 | Normal | 1.70 | ~2.0 | NCAAB (separate; research only) | no | live exclusion |
| NCAAF | 14.7 | borrow NFL skew | 1.55 → use 1.83 until n ≥ 60 | ~2.25 | PRO | no | opt-out list (priced) |
| MLB | 4.4 | fat | 1.91 | ~2.4 | PRO | no | venue-id park factor, wind out ≥ 10 mph |

The "k for 95%" column is linear interpolation in the P3 table. "k for 97.5%" is interpolated between k = 2 and k = 2.5 and is rounded.

### 6.4 Pseudocode

```
for slate in slates:
    quotes = last_quote_at_or_before(tb = first_non_ncaab_tip - 30 min)
    for leg in quotes:
        leg.comp   = classify(leg.ticker, leg.side)
        leg.sport  = sport_of(leg.series)
        if leg.sport not in CORE6: drop
        leg.mid, leg.width = quote(leg)
        leg.p_leg  = min(leg.mid, CAP[leg.comp])
        if leg.comp in {B1, B1y}: leg.k_rung = (leg.line - close_total(leg.game)) / SIGMA[leg.sport]
                                  leg.p_base = interp(P3_TABLE[leg.sport], leg.k_rung, side)
        leg.veto   = VETO[leg.sport](leg)
        leg.admit, leg.reasons = admission_rules(leg)   # 6.2, records every failed rule
    tickets = assemble(admitted, rank = keep_ratio then p_leg,
                       caps = {copy:1, game_level_per_game:1, team_no_ceiling:TEAMCAP[sport]},
                       budget_expected_misses <= 0.69)
    audit(tickets)            # section 9
    write_shadow(legs, tickets, stake_usd = 0.00)
```

---

## 7. Shadow-output schema

One JSONL file per slate, `research/claude_architect/reports/CLA-550_scripts/shadow/<slate>_legs.jsonl`, plus a ticket file. Nothing is written to production paths.

**Leg row, schema `cla550.booster_engine.sport_leg.v1`:**

```json
{
  "schema": "cla550.booster_engine.sport_leg.v1",
  "run_ts_pt": "2026-12-28T15:30:00-08:00",
  "slate_date": "2026-12-28",
  "tb": "2026-12-28T15:30:00",
  "sport": "nhl",
  "ticker": "KXNHLTOTAL-26DEC28XXXYYY-9",
  "side": "no",
  "series": "KXNHLTOTAL",
  "comp": "B1_total_no",
  "game": "26DEC28XXXYYY",
  "ukey": "26DEC28XXXYYY|total",
  "ask": 0.91, "bid": 0.89, "mid": 0.90, "width": 0.02,
  "quote_age_min": 12,
  "close_total": 6.0, "sigma_s": 2.32, "k_rung": 1.51,
  "p_base": 0.927, "base_gap": 0.027,
  "p_leg": 0.90, "cap": null,
  "keep_ratio": 0.895,
  "tail_pool": "PRO",
  "prot_required": false, "prot_ok": null,
  "ncaab_block": false,
  "veto": [],
  "admit": true,
  "reasons": [],
  "monitors": ["goalie_status:confirmed", "size_not_checked"],
  "stake_usd": 0.00,
  "y": null
}
```

The `y` field stays `null` until the holdout is opened by Blaine. The grader fills it from settled results, never from a database read by this worker.

**Ticket row, schema `cla550.booster_engine.ticket.v1`:** `{schema, slate_date, wave_label, ticket_id, legs:[ticker+side], n_legs, n_games, sports:{nba:n,…}, comps:{B1_total_no:n,…}, posted_mult, exp_misses, p_all_hit_indep, same_game_max, yes_share, prot_compliant (bool), dup_overlap_max, audit_verdict, audit_reasons[], stake_usd: 0.00}`.

**Dabble row, schema `cla550.booster_engine.dabble16.v1`:** `{slate_date, n_legs: 16 (hard assert), legs:[{player, stat, line, side, sport, struct_under, p}], exp_hits, p_13plus, nhl_goalie_gate_passed}`. A slip with any number other than 16 legs is not written.

---

## 8. Prototype (Python, standard library; **never executed**, because `python3` is refused in this runner)

```python
"""cla550_booster_engine_shadow.py  -- research prototype, never executed.
Reads a pool JSONL of quotes, writes shadow leg and ticket rows. No network, no DB, no orders."""
import json, math, sys

CORE6 = {"nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"}
LIVE_EXCLUDED = {"ncaab"}
HOLDOUT_FIRST_DATE = "2026-12-27"   # grader must not read outcomes on/after this unless Blaine opens it

SIGMA = {"nba": 17.45, "nfl": 13.2, "nhl": 2.32, "ncaab": 16.76, "ncaaf": 14.66, "mlb": 4.41}
# P3 walk-forward table: k -> P(NO Over hits), P(YES floor hits)
P3 = {
    "mlb":   {1.5: (0.915, 0.979), 2.0: (0.958, 1.000), 2.5: (0.982, 1.000)},
    "nba":   {1.5: (0.947, 0.962), 2.0: (0.981, 0.989), 2.5: (0.992, 1.000)},
    "ncaab": {1.5: (0.934, 0.939), 2.0: (0.974, 0.984), 2.5: (0.989, 0.997)},
    "ncaaf": {1.5: (0.948, 0.957), 2.0: (0.987, 1.000), 2.5: (1.000, 1.000)},
    "nfl":   {1.5: (0.920, 0.950), 2.0: (0.966, 0.988), 2.5: (0.987, 0.998)},
    "nhl":   {1.5: (0.927, 0.970), 2.0: (0.952, 0.986), 2.5: (0.988, 1.000)},
}
TEAMCAP = {"nba": 6, "nfl": 3, "nhl": 1, "ncaaf": 1, "mlb": 1, "ncaab": 0}
PROT_SPORTS = {"nba", "nfl"}

def sport_of(series):
    s = series.upper()
    for key, sp in (("NCAAMB", "ncaab"), ("NCAAF", "ncaaf"), ("NBA", "nba"),
                    ("NFL", "nfl"), ("NHL", "nhl"), ("MLB", "mlb")):
        if s.startswith("KX" + key):
            return sp
    return None

def classify(series, side, is_player_prop):
    s = series.upper()
    if s.endswith("PROT"):
        return "B4_prot_yes" if side == "yes" else "B4_prot_no"
    if "TOTAL" in s:                       # test TOTAL first: TOTALPRECISE contains "REC"
        return "B1_total_no" if side == "no" else "B1y_total_yes"
    if "SPREAD" in s:
        return "B2_spread_no" if side == "no" else "B2y_spread_yes"
    if is_player_prop:
        return "B3_prop_no" if side == "no" else "B5_unprot_yes"
    return "B0_ml_" + side

def interp_base(sport, k, side_idx):
    tab = P3[sport]
    ks = sorted(tab)
    if k <= ks[0]:
        return None                        # below the tested range: no base-rate claim
    if k >= ks[-1]:
        return tab[ks[-1]][side_idx]
    for lo, hi in zip(ks, ks[1:]):
        if lo <= k <= hi:
            w = (k - lo) / (hi - lo)
            return tab[lo][side_idx] * (1 - w) + tab[hi][side_idx] * w

def score_leg(q):
    sp = sport_of(q["series"])
    reasons, monitors = [], []
    if sp not in CORE6:
        return None
    comp = classify(q["series"], q["side"], q.get("is_player_prop", False))
    ask, bid = q["ask"], q["bid"]
    mid, width = (ask + bid) / 2, ask - bid
    p_leg = min(mid, 0.965) if comp == "B3_prop_no" else mid
    row = {"schema": "cla550.booster_engine.sport_leg.v1", "sport": sp, "comp": comp,
           "ticker": q["ticker"], "side": q["side"], "game": q["game"], "ask": ask, "bid": bid,
           "mid": round(mid, 4), "width": round(width, 4), "p_leg": round(p_leg, 4),
           "keep_ratio": round(math.log(ask) / math.log(mid), 4) if 0 < mid < 1 else None,
           "tail_pool": "NCAAB" if sp == "ncaab" else "PRO", "stake_usd": 0.00, "y": None}
    if comp in ("B1_total_no", "B1y_total_yes") and q.get("close_total") is not None:
        k = (q["line"] - q["close_total"]) / SIGMA[sp]
        k_eff = k if comp == "B1_total_no" else -k
        base = interp_base(sp, k_eff, 0 if comp == "B1_total_no" else 1)
        row.update(k_rung=round(k, 3), p_base=base,
                   base_gap=None if base is None else round(base - mid, 4))
    # admission rules (section 6.2)
    if sp in LIVE_EXCLUDED: reasons.append("ncaab_live_excluded")
    if width > 0.05: reasons.append("width_over_5c")
    if comp in ("B1_total_no", "B3_prop_no") and not (0.82 <= ask <= 0.97):
        reasons.append("ask_outside_82_97")
    if comp == "B5_unprot_yes": reasons.append("unprotected_yes_prop")
    if comp == "B4_prot_yes":
        if sp not in PROT_SPORTS: reasons.append("no_prot_series")
        elif ask < 0.96: reasons.append("prot_yes_under_96c")
    if comp in ("B2_spread_no", "B1y_total_yes", "B2y_spread_yes"): reasons.append("shadow_only_class")
    if comp.startswith("B0_"): reasons.append("class_not_listed")
    for v in q.get("veto", []): reasons.append("veto:" + v)
    row.update(admit=not reasons, reasons=reasons, monitors=monitors)
    return row

def assemble(legs, max_legs=10, budget=0.69):
    pool = sorted((l for l in legs if l["admit"]),
                  key=lambda l: (-(l["keep_ratio"] or 0), -l["p_leg"]))
    ticket, games_level, team_n, used_units, exp_miss = [], set(), {}, set(), 0.0
    for l in pool:
        unit = l.get("ukey", l["ticker"])
        if unit in used_units:
            continue                      # copy cap 1; caller switches player, never a tighter rung
        if l["comp"] == "B1_total_no" and l["game"] in games_level:
            continue
        team = l.get("team")
        if l["comp"] == "B3_prop_no" and team and team_n.get(team, 0) >= TEAMCAP[l["sport"]]:
            continue
        if exp_miss + (1 - l["p_leg"]) > budget + 1e-6:
            continue
        ticket.append(l); used_units.add(unit); exp_miss += 1 - l["p_leg"]
        if l["comp"] == "B1_total_no": games_level.add(l["game"])
        if team: team_n[team] = team_n.get(team, 0) + 1
        if len(ticket) >= max_legs: break
    p_all = math.prod(l["p_leg"] for l in ticket) if ticket else None
    return {"schema": "cla550.booster_engine.ticket.v1", "legs": [l["ticker"] + ":" + l["side"] for l in ticket],
            "n_legs": len(ticket), "exp_misses": round(exp_miss, 3),
            "p_all_hit_indep": None if p_all is None else round(p_all, 4),
            "posted_mult": None if not ticket else round(1 / math.prod(l["ask"] for l in ticket), 3),
            "prot_compliant": all(l["comp"] != "B5_unprot_yes" for l in ticket), "stake_usd": 0.00}

if __name__ == "__main__":
    rows = [score_leg(json.loads(x)) for x in open(sys.argv[1])]
    rows = [r for r in rows if r]
    with open(sys.argv[2], "w") as f:
        for r in rows: f.write(json.dumps(r) + "\n")
        f.write(json.dumps(assemble(rows)) + "\n")
```

Tests to add before any run: a classifier fixture (TOTALPRECISE must not classify as a REC prop; `*PROT` NO side), an NCAAB leg that must always carry `ncaab_live_excluded`, a 95c `*PROT` YES that must fail, a Dabble writer that refuses 15 or 17 legs, and a copy-cap fixture where the safer rung is taken and the tighter rung of the same player must not be chosen.

---

## 9. Pre-bet and post-mortem audit hooks

**Pre-bet (per ticket, verdict PASS / WARN / BLOCK):**
- BLOCK: any unprotected YES player prop; any `*PROT` YES under 96c; any NCAAB leg; any leg in a sport outside the core 6; a Dabble slip without exactly 16 legs; a tighter rung of a player whose safer rung is capped.
- WARN: `exp_misses > 0.69`; more than one game-level leg per game; NHL more than one NO ceiling per team; same-game share above 30% of legs (RFQ credit 92–96%); a 99–100c leg (maker flight risk); NHL leg with goalie not confirmed at build; NFL Over-side leg with weather null.
- Record `base_gap` for every total leg as a monitor (F550-2 evidence), never as a reason.

**Post-mortem (per graded ticket, after holdout opens):**
- Attribute each miss to `{comp, sport, k_rung band, same_game_n, veto present?}`.
- Tail-total misses: tag `ot_or_shootout`, `empty_net_late`, `pulled_goalie` (NHL), `overtime` (NBA/NFL), `wind_null` (NFL). This tests whether count-sport fat tails come from game-script states the k table cannot see.
- Compare misses with expected at ask per component per sport (P5 format) and append to the CLA-364 attribution ledger. Count cash-outs as cash-outs, not wins (legs_all.jsonl trap).

---

## 10. Forward tests and promotion criteria

No change goes live until Blaine has seen it and said yes. Every forward test is scored once on data after the holdout opens, with one untouched holdout slice reserved (the last 20% of forward slates).

| ID | Hypothesis | Forward sample | Pass bar (all required) | Status |
|---|---|---|---|---|
| **F550-1** | Tail-total NO in NBA + NHL + NFL + NCAAF at 82–96c beats ask | ≥ 150 new legs, ≥ 15 slates, ≥ 3 sports represented | hit − ask ≥ +2.0 pp; game-clustered **t ≥ 3.0**; positive in both chronological halves; Brier(ask + other-sport offset) < Brier(ask); untouched holdout positive | shadow |
| **F550-2** | Per-sport k table beats a single Normal k for total rungs | Each sport's next 300 games (MLB: 2027 April–May) | Brier improvement with t ≥ 3.0 pooled; no sport worse by more than 0.5 pp at k = 2 | shadow |
| **F550-3** | `*PROT` YES at 96c+ is calibrated in NFL as in NBA | ≥ 60 NFL `*PROT` legs at 96c+ | hit ≥ ask − 1 pp; any under-96c NFL leg stays blocked whatever the result | rule already standing |
| **F550-4** | NHL Dabble structural unders beat model p | ≥ 150 legs, ≥ 20 slates | hit − p ≥ +3 pp, t ≥ 3.0; slips stay 16 legs; goalie gate on | shadow |
| **F550-5** | MLB tail-total NO is calibrated against Kalshi asks once listed | 30 slates after MLB series appear | measure only (no promotion before 100 legs) | waiting for the 2027 season |

Promotion means a written proposal to Blaine with these numbers, not a code change.

---

## 11. Multiple-testing ledger entries

Contrasts examined in this brief (each counts toward the ledger):

- P1: 64 cells (two bands × sport × component); 12 with 30+ legs are interpretable.
- P2: 29 sport × component rows × 3 arms = 87 Brier contrasts.
- P3: 6 sports × 3 k × 2 sides = 36 rates, plus 18 half-splits.
- P4: 15 efficiency cells (derived from P1, not independent).
- P5: 5 sports × 3 splits.
- Dabble: 5 cells.

That is about **150 contrasts**. A Bonferroni-style family bar at α 0.05 is |z| ≈ 3.4. The strongest result here (NBA other-sport offset on tail-total NO, z −3.0) does not clear it, and nothing else comes close except degenerate all-hit cells. **0 promotions.**

---

## 12. Maya's red-team pass

1. **Selection.** All Kalshi evidence comes from legs the production builder already chose. If the builder changed its tail-total selection in late December, the second-half lift could be a selection change, not a pricing edge. Check: re-run P5 on CLA-298's unselected `asof_legs` once team markets are added to that panel. It currently has no NBA/NHL/NFL team markets, so this cannot be done yet.
2. **Same slates, four briefs.** CLA-298 (z 1.9), CLA-364 (+4.1 pp), CLA-403 (+5.9 pp) and CLA-544 (tail-total NO 85c+: NBA and NHL agree, NCAAB fails) measured overlapping legs. This brief is not independent confirmation; it decomposes the same lead by sport and by half.
3. **All-hit cells.** Several "significant" z values are artefacts of zero misses. They are excluded from every claim.
4. **σ estimation.** NHL σ is around the expanding mean, not the close, so NHL k values are understated in the line-relative sense. The base rates in the NHL row are still direct frequencies of goals ≥ mean + kσ.
5. **Base rate is not price.** P3 says nothing about whether Kalshi asks over-state or under-state these rungs. Only `base_gap` against real asks (F550-2) can.
6. **Fee and fill.** Efficiency in 4.5 uses posted asks. Real fills on NO-heavy tickets ran at 0.99–1.02 of posted (CLA-403), but YES-heavy tickets fill far worse, so composition dominates any leg-level gain.

---

## 13. Caveats

- Holdout respected: no December 27+ outcomes read.
- Python was not run; all computation was inline jq. The prototype and its tests are unexecuted.
- No live RFQ data was collected; RFQ credits are GB-145's single evening.
- NFL, NCAAF and MLB Kalshi samples are too small for any leg-level claim; their cards rest on base rates and on transfer from NBA/NHL.
- Production files were not read or edited in this brief. Line numbers from earlier briefs are not relied on.

---

## Appendix A. P2b scoring program (one line, `jq -s -c` on `a2_wf_transfer_legs.jsonl`)

```
def b(f): (.y - f)*(.y - f); def agg($f): length as $n | (map(b(.[$f]) - b(.a))|add/$n) as $m | (group_by(.gk)|map((map(b(.[$f]) - b(.a) - $m)|add)|.*.)|add|sqrt/$n) as $se | {d:($m*100000|round/100000), z:(if $se>0 then ($m/$se*100|round/100) else null end)}; map(select(.d < "2026-12-27")) | [ (group_by([.sp,.bc]) | map(select(length>=15)) | map({sp:.[0].sp,bc:.[0].bc,n:length,n_scored_oth:(map(select(.nx>=30))|length),brier_ask:(map(b(.a))|add/length*10000|round/10000), own:agg("p_own"), oth:(map(select(.nx>=30)) | if length>0 then agg("p_oth") else null end), pool:agg("p_pool")})), (group_by(.bc) | map({sp:"ALL",bc:.[0].bc,n:length,brier_ask:(map(b(.a))|add/length*10000|round/10000),own:agg("p_own"),oth:agg("p_oth"),pool:agg("p_pool")})) ] | flatten | .[]
```

## Appendix B. Poisson tail check

`P(X ≤ k | λ)` for observed misses against expected at ask: outside NCAAB 9 against 17.4, p 0.021; NBA 7 against 11.7, p 0.10; NHL 2 against 5.0, p 0.12; first halves 7 against 8.8, p 0.35; second halves 2 against 8.6, p 0.009. Poisson is a slight over-dispersion relative to Poisson-binomial at these asks, so these p values are mildly conservative.
