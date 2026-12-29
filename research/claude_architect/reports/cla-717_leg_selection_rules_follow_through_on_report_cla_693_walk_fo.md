# CLA-717 — Leg-selection rules: follow-through on CLA-693 (walk-forward validation of the CLA-651 verdict gate), pass 2

**Worker:** Claude Architect, worker 2. **Date:** December 28, 2026 (PT). **Status:** research and specification only. No bets, orders or RFQs. No SQLite. No production edits. No commits.
**Builds on:** `cla-693_walk_forward_validation_follow_through_on_report_cla_651_liv.md`. That report fixed the leg probability (`p_use = min(mid_now, model_p)`), confirmed the process gates G0/G1/G3 on placed legs, found the \*PROT-detection defect D2, and found the Dabble floor G7 inert. This pass does not re-run any of that. It adds the parts CLA-693 left out and that leg-selection rules need: **dependence and exposure caps, a walk-forward test of per-class inclusion lists, multiplier efficiency by price band, whether 100x–1000x rungs can be built from clean legs, Dabble 16 cap variants, and a breakdown of shadow flag F2.**
**Programs, row files and prototype:** `research/claude_architect/reports/CLA-717_scripts/` (the README holds every jq body). `python3` was gated in this runner, so all numbers come from inline jq. The prototype `cla717_leg_selector.py` has not been run; it carries a `--self-check`.

---

## 0. Verdict (read this first)

1. **Most of the penalty on 96¢+ legs is mechanical. Rank legs by κ, the hidden cost per unit of multiplier.**
   - Definition: `κ = ln(ask ÷ p_use) ÷ (−ln ask)`. If the mid is calibrated, a band returns `R10 ≈ 10^(−κ)` of its priced probability for every 10× of multiplier.
   - Tracker data (NBA and NHL props, Dec 3–26):

     | Ask band | κ | R10 | Legs |
     |---|---:|---:|---:|
     | 85–88¢ | 0.064 | 0.85 | 2,003 |
     | 88–91¢ | 0.082 | 1.03 | 2,247 |
     | 91–94¢ | 0.111 | 0.88 | 2,112 |
     | 94–97¢ | 0.190 | 0.61 | 1,520 |
     | 97–99.5¢ | 0.514 | **0.30** | 727 |

   - The ordering is the same in both date halves. Hit against mid is within ±1 pp in every band, so this is spread arithmetic, not a statistical claim.
   - What it means for a 100x ticket built from one band: true win chance is about **1.06%** from 88–91¢ legs and about **0.09%** from 97¢+ legs, before the RFQ markup.
   - New rules:
     - **V1:** veto any non-anchor Kalshi leg with κ > 0.25.
     - Fill rungs by κ, lowest first.
     - Keep the CLA-679 hidden-spread budget H ≤ 0.357. That is the same as requiring mean κ ≤ 0.357 ÷ ln M, which is 0.078 at 100x and 0.052 at 1000x.
2. **On today's pool, the clean rules cannot build any 100x–1000x rung.** The Dec 28 08:10 PT pool has 235 legs.
   - At a 90% floor, 35 pass every gate plus V1:
     - 131 are blocked as \*PROT YES under 96¢;
     - 33 fail the floor;
     - 21 fail width or bid;
     - 15 fail κ.
   - Using every clean leg, the price product is about 9x, or 5x with ≤ 3 legs per game. At an 85% floor the most is 94x (48x capped).
   - Legs with κ ≤ 0.12 supply only about 8x.
   - The pool carries **no player NO ceilings at all**. Its leg types are \*PROT floors, spreads, team totals, one tail total and one moneyline.
   - On December tracker slates, the 100x–1000x rungs became reachable **only with player NO ceilings at 86–93¢**: 7 of 19 slates reached 100x, and 3 reached 1000x, with NBA ≤ 5 legs per game and NHL ≤ 1 per team. With safest-first selection, 0 of 19 slates reached 100x.
   - Whether NO ceilings outside the "trap" definition may supply multiplier is **Blaine's call**. Until then, a rung the clean set cannot reach is reported as `NOT_BUILT_clean_supply`. It is never filled with blocked legs.
3. **Learned per-class inclusion lists fail walk-forward. Do not use them.** Over 15 expanding-window test dates (10,856 test legs), the sport × side × band cells whose training hit beat the ask went on to hit **−1.1 pp against the ask (SE 0.8)** on the test date. The cells they skipped hit −0.4 (SE 0.3). A list built against the mid instead of the ask does the same (−0.7 vs −0.4). The fixed rule (current mid ≥ 0.90) keeps a 0.943 hit rate against 0.878 for dropped legs, at the same −0.6 pp against the ask in both sets. The floor buys hit rate, and history-picked classes add only noise. This confirms CLA-184/CLA-693: the mid is the leg probability.
4. **Dependence and exposure rules, with residual correlations of misses beyond what the mid implies (Dec 3–26):**
   - **Same-game total YES plus total NO** (NCAAB "middles"): ρ = **−0.112** (SE 0.020, 627 games), the same in both halves (−0.115 / −0.107), and it survives Holm.
     - This is the only true accuracy hazard here: the pair hits together less often than the product of its probabilities.
     - **V2:** never put both sides of a game total on one ticket or one Dabble slip, in any sport.
   - **Same NBA player, different market** (for example points NO and rebounds NO): ρ = **+0.061** (SE 0.013, z 4.7; 0.059 / 0.062 by half), which survives Holm.
     - **V3:** one leg per player per ticket. This matches Dabble's `one_stat_per_player` rule and the CLA-306 "switch player" rule.
   - **NHL teammates' points NO:** ρ = **+0.127** (SE 0.040, z 3.2; 0.158 / 0.055 by half). This is below the Holm bar.
     - **V4:** at most one skater NO per team per game, as an exposure cap.
   - **Independent pairs.** NBA teammates (+0.001, SE 0.004), NBA opponents (−0.007, SE 0.004), NHL opponents (−0.018, SE 0.034) and NCAAB spread × total (−0.017 / −0.024, SE 0.020) are all independent. So NBA may carry up to 5 legs per game, and a spread plus a total from the same game is allowed.
   - Positive dependence slightly *raises* a single ticket's all-hit probability: an NHL teammate pair at 0.90 each goes from 0.810 to 0.821. V3 and V4 are therefore **price and concentration** caps, because makers charge for same-game correlation (CLA-268, CLA-282). They are not accuracy claims.
5. **Dabble 16: per-game caps are inert on hit rate.** On 19 common full slates (304 legs), allowing 1, 2 or 4 legs per game gave 6, 4 and 3 misses, against 9.6, 9.3 and 9.2 expected. Without NCAAB (13 slates), caps of 2 and 4 both gave 8 misses (8.2 and 7.5 expected). Keep ≤ 2 per game for concentration, and apply V2–V4. Ranking stays by current mid (CLA-693).
6. **F2 `NBA_UP_FROM_90` stays a shadow flag.** NBA legs that were already 90–99¢ and rose a further 2¢ ran under their mid in **all 8** market × side cells (130 legs). The gap is worst when the last pre-tip quote was 30–120 minutes out: −7.7 pp (SE 4.3, 44 games), against −2.0 when it was within 30 minutes. No cell passes Holm. Use F2 only as a last-place tie-break, never in pricing.
7. **Promotions: 0** across 137 looks (Holm first bar z ≈ 3.57). Two dependence results survive Holm: V2 (z −5.6) and the same-player cell behind V3 (z 4.7). Both are structural caps that change no probability. Like every rule here, they need Blaine's yes before they touch live tickets.

---

## 1. What this pass adds to CLA-693

| Leg-selection need from the brief | Covered by CLA-693? | This pass |
|---|---|---|
| Inclusion thresholds | Floor on `p_use`; G0 96¢ \*PROT; tight; pregame | **P2**: walk-forward test of learned class × band lists vs the fixed floor |
| Vetoes | G0/G1/G3/G6/G7; D2 defect | **V1** κ veto (P3/P3b), **V2** total-middle veto (P1b) |
| Exposure caps | none | **P1/P1c/P1d**: player / teammate / opponent / class-pair dependence → V3, V4, game caps |
| Independence requirements | cross-game only (CLA-087) | **within-game** decomposition by sport (P1–P1d) |
| Combo multiplier efficiency | leg count noted | **κ / R10** by band (P3, P3b); rung admissibility under H ≤ 0.357; slate reach (P4–P4e) |
| 100x / 250x / 500x / 1000x ladders | not addressed | **P4/P4b–d**: which rungs clean legs can reach, on today's pool and on December slates |
| Dabble 16 accuracy | rank by mid; G7 inert | **P5**: per-game cap variants, with and without NCAAB |
| F2 shadow flag | registered | **P6**: market × side and timing breakdown |

**Agreement with earlier briefs.**
- CLA-404 found the 98¢+ inefficiency with t 14 and attributed 95–98¢ to width. §3.3 generalizes that into a single quantity, κ, that covers every band.
- CLA-399 found that a 3-per-game cap halves reach with no hit-rate basis. §3.1 and §3.4 supply the dependence evidence behind a sport-specific cap: NBA 5, NHL one per team.
- CLA-403 found NBA same-game NO ceilings independent, and P1c agrees: teammates +0.001, opponents −0.007.

---

## 2. Data, splits and holdout

| Panel | Rows used | Dates | Unit |
|---|---:|---|---|
| `CLA-685_scripts/e685.jsonl` (tracker legs; first and last pre-tip quote; outcome) | 15,604 tight at last quote with mid 85–99.5¢ (P1); 10,856 test legs (P2); 16,836 with ask 85–99.5¢ (P3b) | Dec 3–26 | one row per leg |
| `CLA-641_scripts/tl_lead.jsonl` (placed ticket-legs; fill ask; protected flag; lead) | settled rows with ask 85–99.9¢; cells with ≥ 40 rows | Dec 1–25 | one row per ticket-leg |
| `data/prewarm_pool/latest_pool.json` | 235 legs, quotes and labels only | built Dec 28 08:10 PT | supply check |

- **Holdout.** No outcome for any game on or after Dec 27 was read. The Dec 28 pool holds asks, bids and model probabilities only.
- **Splits.** P2 is an expanding-window walk-forward: train on dates before t, then test on t, for 15 test dates from Dec 10 to 26. Every dependence cell that sets a rule is also reported by half (H1 ≤ Dec 14, H2 ≥ Dec 15).
- **Standard errors.** Clustered by game for hit-rate cells. Correlations use a ratio-estimator SE over games.
- **Scope.** NBA, NHL and NCAAB in the tracker. NBA, NHL, NFL and NCAAB in the placed legs (NCAAB results are reported but stay excluded from live tickets). NFL, NCAAF and MLB legs in the pool were checked for supply only. No MLB leg reached any panel in December.

---

## 3. Results

### 3.1 P1: within-game dependence (exposure and independence)

Residual `r = miss − (1 − m1)`. ρ is the pairwise residual correlation over pairs inside the group. Under independence and calibration it is 0. Legs are tight at the last quote, with mid 85–99.5¢.

**NBA and NHL player legs (P1, P1c, P1d):**

| Sport | Pair type | ρ | SE | H1 / H2 | Pair weight | Reading |
|---|---|---:|---:|---|---:|---|
| NBA | all pairs in the game | +0.001 | 0.002 | — | 31,688 | independent |
| NBA | same player, same market (rungs) | +0.035 | 0.027 | — | 304 | nested rungs; thin |
| NBA | **same player, different market** | **+0.061** | 0.013 | 0.059 / 0.062 | 1,907 | **dependent (z 4.7)** |
| NBA | teammates, different players | +0.001 | 0.004 | — | 13,684 | independent |
| NBA | opponents | −0.007 | 0.004 | — | 15,793 | independent |
| NHL | all pairs in the game | +0.062 | 0.022 | — | 942 | driven by teammates |
| NHL | **teammates' points NO** | **+0.127** | 0.040 | 0.158 / 0.055 | 518 | dependent (z 3.2) |
| NHL | opponents | −0.018 | 0.034 | −0.019 / −0.014 | 424 | independent |

**NCAAB game lines, by class pair inside the game (P1b, P1d):**

| Pair | Games | ρ | SE | H1 / H2 | Reading |
|---|---:|---:|---:|---|---|
| spread NO × total NO | 632 | −0.017 | 0.020 | | independent |
| spread NO × total YES | 651 | −0.024 | 0.020 | | independent |
| spread NO × total (both) | 658 | | | −0.021 / −0.020 | independent |
| **total YES × total NO** | 627 | **−0.112** | 0.020 | −0.115 / −0.107 | **negative (z −5.6): a middle** |
| spread NO × spread NO (rungs, both teams) | 673 | +0.195 | 0.030 | | nested |
| total YES × total YES (rungs) | 612 | +0.771 | 0.135 | | nested |
| total NO × total NO (rungs) | 589 | +0.945 | 0.221 | | nested |
| moneyline YES × spread NO | 174 | +0.180 | 0.067 | | same-team result |

**What the numbers mean for one ticket.**
- Two legs at p = 0.90 with ρ = 0.127 hit together with probability 0.81 + 0.127 × 0.09 = **0.821**, against 0.810 if independent.
- Two total legs at 0.92 each with ρ = −0.112 hit together with probability 0.8464 − 0.112 × 0.0736 = **0.838**, against 0.846.
- Positive dependence therefore helps a single all-must-hit ticket slightly, and negative dependence hurts it.
- The total YES + total NO middle is the only accuracy hazard here.
- Same-player and NHL-teammate stacks matter through **price**: makers charge for same-game correlation (CLA-268), and stacked same-player legs ran −3.8 pp (CLA-282). They also matter through **concentration**: several waves end up holding the same game script.

### 3.2 P2: walk-forward test of learned inclusion lists (tracker, 15 test dates, 10,856 legs)

Cells: class (sport × side × market family) × mid band (85–90 / 90–93 / 93–96 / 96–99.5). A cell is selected on test date t if its training data (all dates before t) has n ≥ 100 and mean hit − ask ≥ 0, or hit − mid ≥ 0 for the "on mid" arm.

| Arm | Set | n | Games | Hit | Ask | Mid | Hit − ask, pp (SE) | Brier vs mid |
|---|---|---:|---:|---:|---:|---:|---|---:|
| Learned on ask | selected | 2,089 | 353 | 0.897 | 0.907 | 0.897 | **−1.1 (0.8)** | 0.0916 |
| | skipped | 8,767 | 592 | 0.924 | 0.928 | 0.918 | −0.4 (0.3) | 0.0691 |
| Learned on mid | selected | 6,111 | 513 | 0.909 | 0.916 | 0.906 | −0.7 (0.4) | 0.0817 |
| | skipped | 4,745 | 589 | 0.932 | 0.935 | 0.925 | −0.4 (0.5) | 0.0629 |
| **Fixed mid ≥ 0.90** | kept | 6,797 | 584 | **0.943** | 0.949 | 0.938 | −0.6 (0.3) | 0.0532 |
| | dropped | 4,059 | 554 | 0.878 | 0.884 | 0.874 | −0.6 (0.5) | 0.1073 |
| Fixed ∩ learned on ask | | 656 | 254 | 0.939 | 0.958 | 0.947 | −1.9 (1.0) | 0.0565 |
| Fixed, not learned | | 6,141 | 582 | 0.943 | 0.948 | 0.937 | −0.4 (0.3) | 0.0529 |

**Reading.**
- Cells that beat the ask in training do worse than average on the next date. The classic sign of selection on noise.
- The fixed floor separates hit rate (0.943 vs 0.878) and leaves the cost against the ask unchanged (−0.6 pp in both sets).
- The last training window (`p2_wf_inclusion.json`, `selected_cells_last_date`) shows why this happens. The "winning" cells are a shifting mix, for example NBA YES 85–90 (+1.3 pp) and NCAAB total YES 96¢+ (+1.0 pp), and none sits more than about 2 SE from zero.
- **Rule:** no class allow-list or deny-list built from historical hit rates. The standing-order exclusions (NCAAB, unprotected YES props, \*PROT under 96¢) are not historical cell picks; they stay as they are.

### 3.3 P3/P3b: multiplier efficiency by price band

`R10 = exp(ln 10 · (ln hit − ln ask) ÷ (−ln ask))` is the realized probability divided by the priced probability for each 10× of multiplier the band supplies. `κ = ln(ask ÷ mid) ÷ (−ln ask)`. If the mid is calibrated, R10 ≈ 10^(−κ).

**Tracker legs, by ask band (P3b):**

| Group | Ask band | n | Games | Hit | Ask | Mid | Hit − ask pp (SE) | κ | 10^(−κ) | R10 | R10 H1 / H2 |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---|
| NBA+NHL props | 85–88 | 2,003 | 219 | 0.851 | 0.860 | 0.852 | −0.9 (0.8) | 0.064 | 0.86 | 0.85 | 1.06 / 0.69 |
| | **88–91** | 2,247 | 223 | 0.892 | 0.890 | 0.882 | +0.1 (0.7) | 0.082 | 0.83 | **1.03** | 0.98 / 1.08 |
| | 91–94 | 2,112 | 223 | 0.915 | 0.920 | 0.911 | −0.4 (0.6) | 0.111 | 0.77 | 0.88 | 0.57 / 1.27 |
| | 94–97 | 1,520 | 198 | 0.938 | 0.948 | 0.939 | −1.1 (0.7) | 0.190 | 0.65 | 0.61 | 0.58 / 0.63 |
| | **97–99.5** | 727 | 139 | 0.964 | 0.976 | 0.964 | −1.2 (0.7) | **0.514** | 0.31 | **0.30** | 0.11 / 0.59 |
| NCAAB lines | 85–88 | 1,117 | 599 | 0.835 | 0.861 | 0.850 | −2.5 (1.1) | 0.082 | 0.83 | 0.63 | 0.60 / 0.71 |
| | 88–91 | 1,286 | 598 | 0.885 | 0.890 | 0.879 | −0.5 (0.9) | 0.113 | 0.77 | 0.89 | 0.88 / 0.91 |
| | 91–94 | 1,785 | 653 | 0.906 | 0.921 | 0.908 | −1.4 (0.8) | 0.165 | 0.68 | 0.64 | 0.62 / 0.69 |
| | 94–97 | 1,700 | 647 | 0.935 | 0.950 | 0.937 | −1.4 (0.6) | 0.256 | 0.55 | 0.51 | 0.61 / 0.37 |
| | 97–99.5 | 2,339 | 676 | 0.978 | 0.982 | 0.969 | −0.4 (0.4) | 0.717 | 0.19 | 0.61 | 0.67 / 0.52 |

**True win chance for a ticket priced at M, built from one band** (≈ R10^(log₁₀ M) ÷ M, before the RFQ markup; NBA+NHL props):

| Band | 100x | 250x | 500x | 1000x |
|---|---:|---:|---:|---:|
| 85–88¢ | 0.72% | 0.27% | 0.13% | 0.061% |
| **88–91¢** | **1.06%** | **0.43%** | **0.22%** | **0.109%** |
| 91–94¢ | 0.77% | 0.29% | 0.14% | 0.068% |
| 94–97¢ | 0.37% | 0.12% | 0.05% | 0.023% |
| 97–99.5¢ | 0.09% | 0.02% | 0.01% | 0.003% |

**Placed ticket-legs (P3, selected cells; in-sample, December):**

| Cell | n | Unique legs | Games | Hit | Ask | Hit − ask pp (SE) | R10 |
|---|---:|---:|---:|---:|---:|---|---:|
| NBA prop NO 85–90, pregame | 705 | 447 | 73 | 0.901 | 0.871 | +3.0 (1.5) | 1.75 |
| NBA prop NO 90–96, pregame | 906 | 602 | 78 | 0.916 | 0.922 | −0.6 (1.9) | 0.83 |
| NBA prop NO 96+, pregame | 144 | 125 | 23 | 0.972 | 0.976 | −0.4 (1.1) | 0.70 |
| NHL prop NO 85–90, pregame | 510 | 198 | 36 | 0.886 | 0.874 | +1.3 (2.7) | 1.28 |
| NHL prop NO 90–96, pregame | 539 | 204 | 21 | 0.907 | 0.923 | −1.5 (3.5) | 0.62 |
| NBA \*PROT YES 96+, pregame | 109 | 47 | 22 | 1.000 | 0.975 | +2.5 | no misses |
| NBA \*PROT YES 90–96, pregame | 528 | 185 | 27 | 0.850 | 0.923 | −7.2 (3.9) | 0.10 |
| NBA \*PROT YES 85–90, pregame | 282 | 137 | 26 | 0.837 | 0.872 | −3.5 (2.5) | 0.50 |
| NBA line NO 85–90, pregame | 102 | 61 | 20 | 0.931 | 0.872 | +6.0 (4.3) | 3.04 |
| NCAAB line YES 90–96, pregame | 129 | 67 | 50 | 0.845 | 0.925 | −8.0 (5.2) | 0.07 |

**Reading.**
- On tracker legs, the fall in R10 with price **matches 10^(−κ) band by band**. A 1¢ half-spread is about 3% of an 85¢ leg's multiplier, but half of a 98¢ leg's.
- For a fixed rung, the true win chance is therefore highest when the multiplier comes from tight 86–93¢ legs, not from many 97¢+ legs.
- Placed legs show the same order, plus an in-sample premium on 85–90¢ NO ceilings (R10 1.75), which is not used.
- **The exception is \*PROT YES ≥ 96¢.** These legs went 109 for 109 (Wilson lower bound about 0.966 with 22 game clusters), so the protected mid probably *under*-states them.
  - They are **anchors**: exempt from V1, but their hidden spread counts against H.
  - Their role is accuracy, not multiplier. In today's pool, their median κ on `p_use` is 0.97, because `model_p` sits below the mid.

### 3.4 P4: can clean legs reach the 100x–1000x rungs?

**Dec 28 08:10 PT pool (P4, P4e):**

| Floor | Clean legs | Games | Leg types | Price product, all | Price product, ≤ 3 per game | 100 / 250 / 500 / 1000x reached |
|---|---:|---:|---|---:|---:|---|
| 0.90 | 50 (35 after V1) | 18 | 9 \*PROT ≥ 96¢, 19 spread NO, 11 team-total NO, 10 team-total YES, 1 tail-total NO | 9x | 5x | none |
| 0.85 | 70 | 25 | 11 \*PROT, 29 spread NO, 12 TT NO, 17 TT YES, 1 tail NO | 94x | 48x | none |

- First block reason across all 235 legs at the 0.90 floor with V1: **131 \*PROT YES under 96¢**, 33 floor, 21 width or bid, 15 κ, 35 eligible.
- κ ≤ 0.12 legs supply only Σ −ln ask ≈ 2.05, which is about 7.8x.
- Median κ by type: spread NO 0.17, team-total NO 0.17, team-total YES 0.21, \*PROT 0.97.

**December tracker slates, non-NCAAB, tight, one leg per player (P4b–P4d):**

| Construction | Median legs | Slates reaching 100x / 250x / 500x / 1000x (of 19) | Misses vs expected |
|---|---:|---|---|
| Safest first (highest mid), ≤ 3 per game | 39 | 0 / 0 / 0 / 0 (median 4x) | — |
| 86–93¢ legs, ≤ 3 per game | 39 | 4 / 2 / 1 / 0 | 60 vs 64.6 |
| 86–93¢ legs, NBA ≤ 5 per game, NHL ≤ 1 per team | 32 | **7 / 7 / 4 / 3** | 69 vs 78.4 |

The slates that reached 1000x were Dec 10 (24 games, 4,028x), Dec 16 (17 games, 1,243x) and Dec 23 (15 games, 1,842x). Dec 18 reached 834x and Dec 12 reached 428x.

**Reading.**
- The ladder is a **supply** problem. A rung needs Σ −ln ask ≥ ln M from legs that pass every gate and keep H ≤ 0.357.
- At an 89¢ ask with 1¢ width (κ 0.048), that takes 40 legs for 100x and 60 for 1000x, across roughly 8–12 NBA games at 5 per game.
- Today's morning pool has no player NO ceilings and 131 sub-96¢ \*PROT legs, so the clean set tops out near 9x at a 90% floor.

### 3.5 P5: Dabble 16 per-game caps (tracker proxy; mid 80–97¢; one leg per player; ranked by mid)

| Variant | Common full slates | Hits | Misses | Expected misses | 16/16 slates | Expected 16/16 | Mean games per slip |
|---|---:|---:|---:|---:|---:|---:|---:|
| ≤ 1 per game, NCAAB allowed | 19 | 298 | 6 | 9.6 | 13 | 11.4 | 16.0 |
| ≤ 2 per game, NCAAB allowed | 19 | 300 | 4 | 9.3 | 15 | 11.6 | 12.1 |
| ≤ 4 per game, NCAAB allowed | 19 | 301 | 3 | 9.2 | 16 | 11.6 | 11.6 |
| ≤ 2 per game, no NCAAB | 13 | 200 | 8 | 8.2 | 6 | 6.9 | 9.7 |
| ≤ 4 per game, no NCAAB | 13 | 200 | 8 | 7.5 | 6 | 7.3 | 7.9 |

**Reading.**
- A difference of 3 misses over 304 legs is noise, so the cap does not move accuracy.
- Without NCAAB, only 13 of 19 slates fill 16 legs at all under ≤ 2 per game, and 6 slates are short. A Dabble 16 on a light NBA/NHL night needs ≤ 4 per game or more sports.
- The NCAAB-allowed misses run below expectation (6 against 9.6). This matches CLA-685 q7: the 96¢+ bin hits about 0.9 pp above its mid.
- Dabble's Hedge table (`data/dabble_payouts.json`) pays 10,000x / 250x / 20x for 0 / 1 / 2 misses, but it applies only to lines Dabble actually offers. This proxy tests leg accuracy, not Dabble payout.

### 3.6 P6: F2 `NBA_UP_FROM_90` breakdown (NBA; tight at both quotes; first mid 90–99¢)

| Cell | Rose ≥ 2¢: n (games), hit − m1 pp (SE) | Flat: n, hit − m1 pp (SE) |
|---|---|---|
| points NO | 35 (30), −5.6 (5.1) | 534, +0.1 (1.1) |
| assists NO | 24 (21), −6.7 (6.2) | 458, +1.1 (1.0) |
| rebounds NO | 34 (28), −3.1 (4.6) | 491, −0.3 (1.1) |
| threes NO | 17 (16), −6.2 (7.8) | 637, +1.3 (1.0) |
| YES cells (4) | 2–7 legs each, all negative | 91–242 each, −4.8 to −0.2 |
| last quote ≤ 30 min to tip | 53 (22), −2.0 (4.2) | |
| last quote 30–120 min | 66 (44), **−7.7 (4.3)** | |
| last quote > 120 min | 11 (10), −11.7 (11.9) | |

All 8 market × side cells are negative. The cells share games, so this is not 8 independent tests. The result fits an overshoot on early-day steam that partly reverts by tip. F2 stays shadow and is tested together with S689-1. Its only use is as a last-place tie-break inside `select_legs`.

---

## 4. Leg-selection rule set `lsr717_v1` (implementable)

### 4.1 Feature definitions

| Feature | Definition | Source |
|---|---|---|
| `mid_now` | (ask + bid) ÷ 2 from the placer's own GET at submit | placer refresh |
| `width` | ask − bid | same |
| `p_use` | min(`mid_now`, `model_p` when `prob_source == "model"`) | CLA-693 |
| `lnmult` | −ln(ask) | |
| `κ` | ln(ask ÷ `p_use`) ÷ `lnmult` | this brief |
| `H` (ticket) | Σ ln(ask ÷ `p_use`) = Σ κ·lnmult | CLA-679 |
| `is_prop`, `is_protected` | CLA-693 D2 fix (`kind`, `leg_type` prefix `prot_`, series suffix `PROT`) | CLA-693 |
| `player`, `game`, `team` | pool `player` / `game_key`; team side from the player code vs the game code | this brief |
| `lead_min` | `start_utc` − now, recomputed at submit (never the pool phase) | CLA-649/693 |
| `F2` | NBA, 0.90 ≤ `selection_mid` ≤ 0.99, `mid_now − selection_mid` ≥ 0.02 | CLA-693, P6 |

### 4.2 Leg gates (BLOCK unless stated otherwise)

| ID | Rule | Kalshi | Dabble | Evidence |
|---|---|---|---|---|
| G0a | NCAAB leg | BLOCK | BLOCK (standing exclusion on live tickets) | Standing orders |
| G0b | YES player prop that is not \*PROT | BLOCK | n/a | Standing orders; CLA-693 |
| G0c | \*PROT YES with ask < 0.96 | BLOCK | n/a | CLA-276/296/693: 109/109 vs −7.7 pp |
| G1 | `lead_min` ≤ 0 or start unverified | BLOCK | BLOCK | CLA-693: −7.0 pp in play |
| G3 | width > 5¢ or bid < 30¢ | BLOCK | BLOCK | CLA-651/693 |
| FLOOR | `p_use` < Blaine's floor (default 0.90) | BLOCK | BLOCK | CLA-693 |
| G7 | `p_use` < 0.92 | — | BLOCK (guard) | CLA-466; inert |
| **V1** | κ > 0.25, unless the leg is a \*PROT YES ≥ 96¢ anchor | BLOCK | — | §3.3: R10 ≤ 0.56 |
| — | Player NO ceiling that meets the CLA-087/BP-87 "trap" definition | BLOCK | BLOCK | Standing orders |
| F2 | see §4.1 | flag; sort last | flag; sort last | §3.6 |

### 4.3 Dependence and exposure caps (applied in the selection order)

| ID | Cap | Kalshi | Dabble | Evidence |
|---|---|---|---|---|
| **V2** | One side only of a game total: never total YES and total NO on the same game | yes | yes | ρ −0.112, z −5.6, stable |
| **V3** | One leg per player per ticket (rungs and other markets alike). If the safer rung is capped, switch to another player | yes | yes (Dabble `one_stat_per_player`) | ρ +0.061, z 4.7; CLA-282/306 |
| **V4** | NHL: at most one skater points/goals/assists NO per team per game | yes | yes | ρ +0.127, z 3.2 (price and concentration cap) |
| CAP-G | Legs per game: NBA 5, NHL 2, NFL 3, NCAAF 3, MLB 3 | yes | ≤ 2 per game | NBA teammates and opponents independent; others untested, so conservative |
| CAP-L | Game lines (spread, total, moneyline, team total) per game ≤ 2; a spread plus a total is allowed | yes | yes | NCAAB spread × total ρ ≈ −0.02 |
| CAP-W | Across waves: a leg (ticker + side) on at most ⌈waves ÷ 2⌉ tickets; vary players across waves | yes | n/a | CLA-293 wave-duplicate exposure |
| Cross-game | No cap needed | — | — | CLA-087: −0.001 (SE 0.001) |

### 4.4 Ticket and rung construction (Kalshi protected combos)

1. Build the eligible set: every leg that passes §4.2.
2. **Anchors.** Add up to 4 \*PROT YES ≥ 96¢ legs, highest `p_use` first, subject to V3/CAP-G. They contribute accuracy, not multiplier.
3. **Multiplier legs.** Add the remaining legs in ascending κ (ties: higher `p_use`, then F2 last), subject to V2–V4, CAP-G and CAP-L. Stop when Σ lnmult ≥ ln(M ÷ q). M is the rung (100/250/500/1000) and q is the expected RFQ quote ratio. Use q = 1.0 until CLA-679's E1′ measures it.
4. **Budget.** Skip any leg that would push H above 0.357. That is the same as requiring mean κ ≤ 0.357 ÷ ln M:

   | Rung | Max mean κ | At an 89¢ ask, max width | Legs needed at 89¢ |
   |---|---:|---:|---:|
   | 100x | 0.078 | about 1.6¢ | 40 |
   | 250x | 0.065 | about 1.3¢ | 47 |
   | 500x | 0.057 | about 1.2¢ | 53 |
   | 1000x | 0.052 | about 1.1¢ | 60 |

5. **Rung verdict.** `BUILD` if step 3 reaches ln M. Otherwise `NOT_BUILT_clean_supply`: report the reachable multiple and stop. Never fill a rung with a blocked leg or a tighter ceiling rung.
6. The placer's existing checks still apply: fill/fair ≥ 60% with no silent relaxation, immutable pre-bet snapshot, no `--skip-audit`, Protected Picks on, stake in dollars as Blaine requests.

### 4.5 Dabble 16 construction

Use the eligible set under the Dabble column of §4.2. Rank by `p_use` (current mid), with F2 last among ties, and apply V2/V3/V4 and ≤ 2 per game (≤ 4 on light nights, which is inert on accuracy per §3.5). Take exactly 16. If fewer than 16 qualify, deliver **no slip** and never pad it. Require at least 2 teams. On NHL slates, finalize after the ~2:30 PM PT goalie and injury reports. Rank slips on probability × payout, and never deliver a slip whose estimated all-hit payout is under 1.0x (standing order, Dec 10).

### 4.6 Pseudocode (the prototype implements this)

```python
def build_rung(pool, M, now, floor=0.90, q=1.0):
    elig = [l for l in pool if leg_verdict(l, now, "kalshi", floor).status == "ELIGIBLE"]
    anchors = top_k([l for l in elig if l.protected and l.side == "yes"], k=4, key=-p_use)
    rest = sorted([l for l in elig if l not in anchors],
                  key=lambda l: (kappa(l), l.has_flag("F2"), -p_use(l)))
    chosen, ln, H = [], 0.0, 0.0
    for l in anchors + rest:
        if violates(chosen, l, caps=("V2", "V3", "V4", "CAP_G", "CAP_L")): continue
        if H + log(l.ask / p_use(l)) > 0.357:                           continue
        chosen.append(l); ln += -log(l.ask); H += log(l.ask / p_use(l))
        if ln >= log(M / q): return BUILD(chosen, H, p_win=prod(p_use))
    return NOT_BUILT("clean_supply", reachable=exp(ln))
```

The executable version is `CLA-717_scripts/cla717_leg_selector.py`. It has `--pool`, `--floor`, `--ladder`, `--shadow-out` and `--self-check`, and it is read-only: no orders, RFQs or databases.

---

## 5. Worked examples

All arithmetic is before the RFQ markup.

1. **100x from the sweet spot (BUILD).**
   - Input: 40 NO legs at ask 0.89, bid 0.88 (mid 0.885), from 8 NBA games at 5 per game, one per player.
   - Per leg: κ = ln(0.89 ÷ 0.885) ÷ 0.1165 = 0.048.
   - Ticket: price 0.89⁻⁴⁰ = **106x**. H = 40 × 0.00563 = 0.225, within 0.357.
   - True win chance at `p_use`: 0.885⁴⁰ = **0.75%** (fair 133x).
   - Adding 4 \*PROT YES anchors at 0.97 / 0.96 (κ 0.17) costs H 0.021 and adds 1.13x of multiplier.
2. **The same 100x from 97¢ legs (NOT_BUILT).**
   - Input: legs at ask 0.97, bid 0.96 (κ 0.17).
   - It takes 152 legs (ln 100 ÷ 0.0305), and H = 152 × 0.00517 = **0.79**, which breaks the budget.
   - Even if it were built, the true win chance would be 0.965¹⁵² = **0.45%**, against 0.75% in example 1.
   - V1 alone would block any 98–99¢ leg with 1–2¢ width (κ ≈ 0.5–1.0).
3. **1000x.**
   - Input: 60 legs at 0.89 / 0.88, across ≥ 12 NBA games or a mix of NBA and NHL.
   - Ticket: price 1,087x, H = 0.338, true win chance 0.885⁶⁰ = **0.066%**.
   - With 2¢-wide legs (κ 0.097) the budget breaks at about 32 legs, so the rung is `NOT_BUILT`.
   - In December this was reachable on 3 of 19 slates (Dec 10, 16 and 23), and only with player NO ceilings.
4. **NHL teammates (V4).**
   - Candidates: Pastrnak points NO 3+ and Marchand points NO 3+, both BOS, both at 0.89.
   - The second is skipped (`V4_nhl_one_skater_no_per_team`). The selector moves to the next-κ leg: an NYR skater, or another game.
   - The NHL game cap of 2 then closes this game.
5. **Total middle (V2).** On Dabble, "total over 132.5" (YES, 0.93) and "total under 160.5" (NO, 0.93) on the same game hit together with probability 0.8649 − 0.112 × 0.0651 = 0.857, against 0.865 if independent. Keep the leg with the higher `p_use` and drop the other (`V2_total_middle`).
6. **Player switch (V3).** Jokic rebounds NO 18+ is already on the ticket, and Jokic points NO 40+ is the next-κ leg, so the second is skipped. If Jokic's safer rebounds rung is at its exposure cap, do not drop to the tighter 15+ rung. Switch to Murray or to another game.
7. **Today's pool (Dec 28 08:10 PT).**
   - At the 0.90 floor, 35 of 235 legs survive. Under the caps the best rung is about 5x, so all four rungs come back `NOT_BUILT_clean_supply` (multiples per §3.4).
   - The report to Blaine would read: "Clean legs reach about 5–9x this morning. 131 \*PROT legs are under 96¢ and no player NO ceilings are in the pool. Re-run after the evening pool, or decide whether vetted non-trap NO ceilings may supply multiplier."

---

## 6. Shadow-output schema

**Legs:** `shadow_lsr717_legs_<YYYYMMDDTHHMM>.jsonl`, one row per leg per evaluation.

| Field | Type | Meaning |
|---|---|---|
| `gate_version` | str | `lsr717_v1` |
| `eval_ts` | ISO UTC | evaluation time (placer GET time) |
| `ticket_kind` | str | `kalshi` / `dabble` |
| `floor` | float | Blaine's requested probability floor |
| `ticker`, `side`, `game`, `sport`, `player`, `team` | str | identity and dependence keys |
| `is_prop`, `is_protected` | bool | CLA-693 D2 detection |
| `ask`, `bid`, `mid`, `p_use` | float | quotes and leg probability |
| `lnmult`, `kappa` | float | multiplier contribution and hidden cost per log-multiple |
| `status` | str | `ELIGIBLE` / `BLOCK` |
| `reasons` | list[str] | gate IDs (§4.2) |
| `flags` | list[str] | `ANCHOR_PROT`, `F2_NBA_UP_FROM_90`, `F1_ROSE_INTO_FLOOR` |
| `y`, `graded_ts` | int/null, ISO | filled at settlement |

**Tickets:** `shadow_lsr717_tickets_<…>.jsonl`, one row per rung or slip.

| Field | Type | Meaning |
|---|---|---|
| `rung` | int | 100 / 250 / 500 / 1000, or `dabble16` |
| `verdict` | str | `BUILD` / `NOT_BUILT_clean_supply` / `SLIP_16` / `NO_SLIP_short_supply` |
| `legs`, `games` | int | |
| `price_mult` | float | Π 1/ask |
| `H` | float | Σ ln(ask ÷ `p_use`) |
| `p_win_puse` | float | Π `p_use` |
| `fair_mult` | float | 1 ÷ `p_win_puse` |
| `skip_counts` | dict | counts by cap: V2 / V3 / V4 / CAP_G / CAP_L / BUDGET_H |
| `rfq_quote`, `fill_fair` | float/null | from the placer when a real quote exists (shadow: null) |
| `won`, `n_miss`, `miss_tickers` | settlement fields | for the post-mortem |

**Post-mortem tags** for each miss on a settled ticket:
- `PROCESS`: the leg would have been blocked by §4.2.
- `CAP`: the leg broke a §4.3 cap.
- `PRICE`: an eligible leg missed. This is expected at rate 1 − `p_use`.

Report `PRICE` misses against Σ(1 − `p_use`) per slate. That is the calibration check the post-mortem should run (CLA-098 pipeline).

---

## 7. Promotion criteria

Nothing here enters live placement, Dabble selection or live model code until Blaine has seen it and said yes.

1. **V1 (κ veto) and rung admissibility.** These are arithmetic on quotes and make no probability claim.
   - Forward shadow on 7 slates: log κ, H and the rung verdicts.
   - On tracker legs, R10 by κ tercile must keep its order (top tercile below bottom) with a game-clustered t ≥ 3.0 on ≥ 30 games per tercile.
   - Recommend to Blaine when both hold.
2. **V2 (middle veto) and V3 (one leg per player).** These already survive Holm in-sample.
   - Forward: the same residual-correlation estimator on 7 shadow slates, with the sign unchanged and the combined z ≥ 3.0.
   - These caps only remove legs, so the cost is supply. Report how many rungs each cap turned into `NOT_BUILT`.
3. **V4 (NHL teammates) and CAP-G for NFL, NCAAF and MLB.** Shadow. Promote V4 when the forward plus in-sample combined ρ has z ≥ 3.57 (the Holm bar) with ≥ 60 games. NFL, NCAAF and MLB need their own within-game estimates; none exist in the tracker.
4. **Player NO ceilings as multiplier legs.** This is a policy question for Blaine, not a statistical one. If he allows vetted non-trap ceilings, shadow them first at 86–93¢, tight, with V3/V4, and compare forward R10 with §3.3 on ≥ 30 games.
5. **F2 and any probability-changing rule.** Forward, real ask, fees included. Game-clustered t ≥ 3.0 on ≥ 30 games and ≥ 150 first-observation legs per cell. Holm across the ledger, with one untouched holdout. Paper-test on single contracts first. Promotion requires forward t ≥ 3.0.

---

## 8. Multiple-testing ledger (this brief)

| Pass | Looks | Best z | Holm (137 looks, first bar z ≈ 3.57) |
|---|---:|---|---|
| P1 dependence by sport and level | 12 | 4.5 (NBA same player), 8.0 (NCAAB game, mostly rung nesting) | NBA same player survives; NCAAB cells are mechanical |
| P1b NCAAB class pairs | 15 | −5.6 (total YES × NO); 6.5 / 5.7 / 4.3 rung nesting | **V2 survives** |
| P1c NBA/NHL pair types | 8 | 4.7 (NBA same player, different market); 3.2 (NHL teammates) | **V3 survives**; V4 fails |
| P1d halves | 10 | same signs | stability only |
| P2 walk-forward arms | 6 | −1.4 (learned-on-ask selected set vs zero; −0.8 vs the skipped set) | fail; rejects learned lists |
| P3 placed cells | 26 | −3.2 (\*PROT 90–96 in play, 6 games) | fail; known G0/G1 |
| P3b tracker bands × halves | 30 | −2.3 (NCAAB 85–88) | fail; the κ ordering is arithmetic |
| P5 Dabble caps | 11 | — (3 misses over 304 legs) | fail; inert |
| P6 F2 breakdown | 19 | −1.8 (30–120 min) | fail; shadow |
| **Total** | **137** | | **0 probability promotions; 2 structural caps supported** |

Registered for forward testing: V1 (κ tercile order), V2, V3, V4, CAP-G (NFL/NCAAF/MLB), F2 timing split (≤ 30 min vs 30–120 min). S651-1 and S689-1 stay registered from earlier briefs.

---

## 9. Limitations

- **No \*PROT legs in the tracker.** κ and R10 for anchors rest on placed legs only (109 at 96¢+, 22 games, no misses). The anchor exemption from V1 is a judgment based on that.
- **Single-leg asks, not RFQ quotes.** R10 and the rung arithmetic use the product of single-leg asks. The combo RFQ quote adds a markup or discount (q) that is not measured here, so the win chances in §3.3 are before markup.
- **Correlations come from tracker legs only.** These cover NBA props, NHL points and NCAAB lines. No NFL, NCAAF or MLB within-game estimate exists, so those caps are conservative defaults.
- **Approximate team side.** It is inferred from code prefixes, which can mislabel a few 2-letter team codes.
- **The Dabble proxy uses Kalshi mids.** Real Dabble lines and payouts differ, and correlated same-game combos change Dabble's multiplier.
- **One pool snapshot.** The supply check is the 08:10 PT morning pool. Evening pools may hold more legs.
- **jq only.** The prototype has not been executed.

## 10. Reproduction

Run the jq bodies in `CLA-717_scripts/README.md` against `CLA-685_scripts/e685.jsonl`, `CLA-641_scripts/tl_lead.jsonl` and the pool file. Every output file is saved beside them (`p1_*.json` … `p6_*.json`). No pass needs network, SQLite or credentials.

## 11. Bottom line for the next Kalshi ladder or Dabble slip

- **Leg probability.** Use the current mid (`p_use`). Floor on it. Keep legs pregame and tight. Keep \*PROT YES at 96¢ or higher. No NCAAB. No unprotected YES props.
- **Where the multiplier comes from.** Tight 86–93¢ legs, picked by lowest κ. A 97¢+ leg (other than a \*PROT anchor) costs more multiplier than it adds. Keep H ≤ 0.357, and if the clean set cannot reach a rung, report the rung as not built instead of padding it.
- **Pairing rules.** One leg per player. Never both sides of a game total. In NHL, one skater NO per team. Up to 5 independent NBA legs per game. A spread plus a total from the same game is fine.
- **Dabble.** Exactly 16, ranked by mid, ≤ 2 per game, the same pairing rules, and no slip if 16 clean legs do not exist.
- **No class allow-lists from history.** They anti-select out of sample (−1.1 pp vs −0.4 pp).
