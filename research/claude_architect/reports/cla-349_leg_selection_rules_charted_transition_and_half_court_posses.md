# CLA-349 — Leg-Selection Rules: Charted transition and half-court possession types

Claude Architect, Worker 3. Written December 27, 2026, about 6:15 to 7:00 PM PT. Catalog row NCAAB-06, extended to the NBA. Research and shadow specification only: no bets, no RFQs, no production code, no SQLite, no commits. Results for games on December 27 or later were not opened; the December 27 tickets are used through their pre-bet fields only.

Follows CLA-164 (walk-forward validation, null) and CLA-254 (prototype feed `cla254.ptype.v1`; three in-sample leads failed on unseen slates). This brief turns that evidence into leg rules and adds five new tests: ask-defined cells with an expanding walk-forward, same-game dependence by possession-type class, right-tail breakouts, Protected floors by cell and price band, and a lint of tonight's real tickets.

## 1. Summary

**Possession type does not pick legs.** On 5,922 tracked NBA player-prop legs at an 85c+ ask (December 3 to 25, 106 games), no possession-type cell of 100 legs or more beat the Kalshi mid in an expanding walk-forward (0 of 28 flag cells better by two standard errors; 4 worse). The mid was calibrated to within 0.2 points in three of four bands; the ask sat 0.6 to 0.8 points above the hit rate in those three.

**It does not create dependence either.** Same-game pair correlation of leg residuals is between −0.10 and +0.10 in every possession-type class, each within 1.4 standard errors of zero (YES floors, same team, both transition-dependent scorers: −0.07 ± 0.07 on 44 pairs).

**One veto lead, shadow only.** Protected YES floors under 96c on transition-dependent scorers hit 37 of 53 (69.8%) against an 89.1c ask, versus 286 of 335 (85.4%) for other Protected floors in the same band (contrast −15.9 points; z −2.6 clustered by game, −1.9 clustered by slate). It rests mainly on two of five slates (December 21 and 26), the plain series shows the same sign at one-seventh the size (−2.2 points, z −1.1), and this brief made about 290 statistical looks. It is logged at $0 as rule S1 with pre-registered forward criteria (section 8). It is not a recommendation to change live tickets.

**What the rules therefore are:**

| Area | Rule | Status |
|---|---|---|
| Protected star floors | Anchor tier = `*PROT` YES at ask ≥ 96c, quote under 5c wide. Every possession-type cell was 100% there (75 of 75 across tracked and placed). No possession-type bonus or penalty | Restates the existing price rule; this brief only shows that no cell breaks it |
| Fill legs 85c to 95c | Possession type neither promotes nor demotes. Rank by mid as now | Evidence: section 4.1 |
| Shadow veto S1 | `*PROT` YES, ask under 96c, player flagged `TR_DEP_HI`: switch player (never a tighter rung) | Shadow, $0 |
| Exposure caps S2 to S4 | Fallback when flagged legs cannot all be switched: at most one S1 leg per ticket; two flagged teammates count as one unit; one flagged player on at most 20% of a slate's Protected dollars | Shadow, $0; sized from the lead, not from dependence |
| Right-tail breakouts | No possession-type inclusion. Points at 1.6 times a player's average or more happened 11.0% of the time against a 12.1% mid | Rejected as a selector |
| Tail-total and spread boosters | No possession-type veto. The fat-tail pattern in high-transition games (first half of the sample) vanished in the second half | Rejected |
| Dabble 16-leg slips | Flags do not select legs. Graded legs with features hit 60.0% (Less) and 62.5% (More) | Rejected as a selector |
| Auditing | Run the linter pre-bet and tag misses afterwards; tags are descriptive | Prototype ran on tonight's tickets |

**Tonight's tickets, pre-bet view.** The 15 Protected tickets placed for December 27 ($41.76) hold 678 NBA `*PROT` legs: 36 at 96c or more, 642 below. Every ticket carries at least one S1 leg (75 leg slots, 14 players). One flagged player (Daniss Jenkins) sits on 11 of 15 tickets, $31.93 of the $41.76. The rule stage wrote 1,007 leg rows for these tickets: 802 pass, 130 warn, 75 shadow veto, no hard block. Rule hits: 111 wide quotes, 45 legs without a usable feed row, 75 S1, and on those S1 legs 24 teammate-cluster tags and 2 same-player-stack tags.

**Do not build the charted-data scraper.** No charted possession file exists on disk for any sport; all labels here are play-by-play clock proxies. CLA-164 measured that a perfect label could add at most 4 points of reliability to the transition share, which cannot turn these nulls into edges.

## 2. Data and method

| Source | Rows used | Dates | Use |
|---|---:|---|---|
| `CLA-254_scripts/legs254.jsonl` | 5,922 legs at ask 0.85 to 0.989, quote under 5c, features matched (of 13,215) | Dec 3 to 25, 17 slates, 106 games | Cells, walk-forward, pairs, breakouts |
| `CLA-254_scripts/prot254.jsonl` | 346 graded `*PROT` YES legs with features | Dec 21, 22, 23, 25 | Protected floors |
| `CLA-254_scripts/fwd26_254.jsonl` | 144 placed `*PROT` YES legs with features | Dec 26 | Forward day for Protected floors |
| `CLA-254_scripts/dabble254.jsonl` | 236 graded Dabble NBA legs with features | Oct 21 to Dec 25 | Dabble accuracy |
| `CLA-163_scripts/nba_gf163.jsonl` | 205 NBA games with 60 or more earlier games | Nov 8 to Dec 25 | Tail totals and margins |
| `CLA-164_scripts/kal_legs.jsonl` | 538 NCAAB NO Over legs at ask ≥ 90c, one per game | to Dec 23 | Research only (NCAAB is excluded from live tickets) |
| `CLA-254_scripts/postmortem_ptype_unseen_dec22_23_26.jsonl` | 1,147 legs at ask ≥ 85c | Dec 22, 23, 26 | Post-mortem tags |
| `CLA-254_scripts/shadow_ptype_2026-12-27_28.jsonl` | 24 team and 424 player rows | features as of Dec 25 or earlier | Tonight's flags |
| `data/real_bets/2026-12-27_D27_PROT_*.json` | 15 receipts, pre-bet fields only | Dec 27 | Ticket lint and dollar exposure |

Method notes:

- All work ran as inline `jq`. Python is refused in this runner, so the Python in section 7 and in the scripts folder was not executed.
- Cells are defined on the **ask** at quote time (CLA-254 found mid-defined and ask-defined cells can give opposite verdicts).
- Standard errors are clustered by game. With 17 slates of plain legs and 5 slates of Protected legs, slate-level clustering would be wider still.
- Walk-forward: for each test slate from December 10, the cell's shift is the mean of (hit − mid) on all earlier slates, shrunk by 50 pseudo-legs; the test is the Brier change of `mid + shift` against the mid.
- A cell needs at least 100 legs and 20 games to be read. Cells where every leg hit have near-zero clustered variance and produce meaningless z values; they are marked as artefacts.
- Features use only games before the leg's slate (CLA-254 stage B, leak check 0 failures).

## 3. Feature definitions and thresholds

Possession types (CLA-254 stage A, from ESPN play-by-play): `TS` steal start with a first action within `w1` seconds; `TD` defensive-rebound start within `w1`; `EM` after a make within `w1`; `HE` other start within `w1`; `HM` first action between `w1` and `w2`; `HL` after `w2`; `U` no first action. `w1`, `w2` are 8 and 16 seconds (NBA), 10 and 20 (NCAAB). Transition = `TS` + `TD`.

NBA league rates before December 27: transition share of possessions 0.1587; late-clock share 0.3138; points per possession 1.252 in transition, 1.119 in the half court. League player shares of points: transition 0.1742, late clock 0.3018.

| Flag | Definition (centred on the as-of league value) | Share of YES legs at 90c+ |
|---|---|---:|
| `TR_DEP_HI` | Player's share of points scored in transition ≥ league + 0.05 (≥ 0.2242) | 14.8% |
| `LATE_SCORER` | Player's share of points scored late in the clock ≥ league + 0.055 (≥ 0.3568) | 17.0% |
| `LATE_CLOCK_HI` | Team's expected late-clock possession share in this matchup ≥ league + 0.045 | 14.7% |
| `TR_ENV_HI` / `TR_ENV_LO` | Team's expected transition share in this matchup ≥ league + 0.021 / ≤ league − 0.021 | 14.9% / 18.5% |
| `OPP_TR_ALLOW_HI` / `OPP_TR_DENY` | Opponent's allowed transition share ≥ league + 0.014 / ≤ league − 0.014 | 14.5% / 18.9% |

Price tiers used by the rules: `SECURE_96` (ask ≥ 0.96), `BAND_90_95`, `BAND_85_89`, `BELOW_85`.

## 4. Evidence

### 4.1 Ask-defined cells on plain-series legs: null

Tracked NBA player-prop legs, December 3 to 25, quote under 5c. "d ask" is hit rate minus mean ask. "WF ΔBrier" is the walk-forward Brier change against the mid (positive = worse than the mid).

**YES floors, ask 0.90 to 0.989**

| Cell | Legs | Games | Hit | Ask | Mid | d ask (z) | Brier of mid | WF ΔBrier (z) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 982 | 106 | 0.916 | 0.925 | 0.916 | −0.008 (−0.8) | 0.0762 | +0.0001 (1.4) |
| `TR_DEP_HI` | 145 | 63 | 0.917 | 0.927 | 0.918 | −0.010 (−0.3) | 0.0754 | +0.0012 (2.0) |
| `LATE_SCORER` | 167 | 66 | 0.910 | 0.925 | 0.916 | −0.014 (−0.7) | 0.0813 | +0.0011 (2.2) |
| `LATE_CLOCK_HI` | 144 | 26 | 0.931 | 0.928 | 0.920 | +0.003 (0.1) | 0.0641 | +0.0008 (0.7) |
| `TR_ENV_HI` | 146 | 29 | 0.952 | 0.928 | 0.920 | +0.024 (1.3) | 0.0461 | −0.0007 (−1.2) |
| `TR_ENV_LO` | 182 | 36 | 0.879 | 0.920 | 0.912 | −0.041 (−1.4) | 0.1070 | +0.0006 (0.4) |
| `OPP_TR_ALLOW_HI` | 142 | 28 | 0.958 | 0.927 | 0.919 | +0.030 (1.8) | 0.0426 | −0.0005 (−0.5) |
| `OPP_TR_DENY` | 186 | 39 | 0.914 | 0.922 | 0.914 | −0.008 (−0.3) | 0.0783 | +0.0006 (1.1) |

**YES floors, ask 0.85 to 0.899**

| Cell | Legs | Games | Hit | Ask | Mid | d ask (z) | Brier of mid | WF ΔBrier (z) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 850 | 106 | 0.881 | 0.870 | 0.862 | +0.011 (0.9) | 0.1043 | +0.0003 (0.4) |
| `TR_DEP_HI` | 125 | 63 | 0.880 | 0.871 | 0.862 | +0.009 (0.3) | 0.1059 | +0.0014 (0.9) |
| `LATE_SCORER` | 141 | 64 | 0.879 | 0.871 | 0.862 | +0.009 (0.3) | 0.1039 | +0.0010 (0.7) |
| `LATE_CLOCK_HI` | 112 | 25 | 0.866 | 0.871 | 0.863 | −0.005 (−0.2) | 0.1149 | +0.0005 (2.1) |
| `TR_ENV_HI` | 119 | 28 | 0.874 | 0.872 | 0.863 | +0.002 (0.1) | 0.1093 | +0.0009 (0.6) |
| `TR_ENV_LO` | 147 | 34 | 0.850 | 0.871 | 0.862 | −0.021 (−0.6) | 0.1246 | +0.0023 (2.3) |
| `OPP_TR_ALLOW_HI` | 131 | 28 | 0.893 | 0.872 | 0.864 | +0.021 (0.7) | 0.0945 | +0.0007 (0.3) |
| `OPP_TR_DENY` | 185 | 37 | 0.865 | 0.871 | 0.862 | −0.006 (−0.2) | 0.1156 | +0.0018 (2.0) |

**NO legs (player ceilings), ask 0.90 to 0.989** — shown for calibration and auditing; the standing order against player NO ceiling traps is unchanged.

| Cell | Legs | Games | Hit | Ask | Mid | d ask (z) | Brier of mid | WF ΔBrier (z) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 2,545 | 106 | 0.928 | 0.936 | 0.927 | −0.008 (−1.5) | 0.0668 | +0.0001 (1.7) |
| `TR_DEP_HI` | 442 | 80 | 0.955 | 0.937 | 0.927 | +0.018 (1.7) | 0.0433 | −0.0001 (−0.1) |
| `LATE_SCORER` | 424 | 83 | 0.920 | 0.936 | 0.927 | −0.016 (−1.2) | 0.0736 | 0.0000 (0.2) |
| `LATE_CLOCK_HI` | 321 | 26 | 0.916 | 0.935 | 0.926 | −0.019 (−1.1) | 0.0760 | +0.0001 (0.4) |
| `TR_ENV_HI` | 398 | 29 | 0.905 | 0.938 | 0.928 | −0.033 (−2.1) | 0.0856 | −0.0003 (−0.5) |
| `TR_ENV_LO` | 434 | 36 | 0.906 | 0.933 | 0.924 | −0.028 (−1.6) | 0.0862 | 0.0000 (−0.1) |
| `OPP_TR_ALLOW_HI` | 400 | 28 | 0.953 | 0.937 | 0.928 | +0.015 (1.4) | 0.0464 | −0.0004 (−0.6) |
| `OPP_TR_DENY` | 561 | 39 | 0.930 | 0.935 | 0.926 | −0.005 (−0.4) | 0.0645 | +0.0002 (0.7) |

The NO band at 0.85 to 0.899 (1,545 legs) reads the same: hit 0.865, ask 0.871, mid 0.863; no flag cell beyond 1.6 standard errors against the ask; best walk-forward cell −0.0010 (z −1.3). Full rows are in `CLA-349_scripts/res_a1_cells.jsonl`.

Reading:

- Across the 28 flag cells, one differs from its ask by two standard errors (NO 90c+ in `TR_ENV_HI`, −3.3 points, z −2.1). With 28 cells, about 1.3 are expected by chance. Both extremes of the same feature under-hit (`TR_ENV_LO` is −2.8), which a real transition effect would not do.
- Walk-forward: 0 of 28 flag cells improve on the mid by two standard errors; 4 are worse by two.
- Twelve combination cells (transition scorer against a transition-denying defence, transition scorer in a low-transition matchup, late scorer in a late-clock matchup) hold 7 to 148 legs. The three with large z values are the low-transition combination with 7 to 26 legs on 5 to 9 games where every leg hit: artefacts.
- The CLA-254 lead "NO ceiling on transition-dependent scorers" shows again in sample (+1.8 points against the ask at 90c+, z 1.7) and again gains nothing in the walk-forward (ΔBrier −0.0001, z −0.1).

### 4.2 Protected floors by price band and cell

`*PROT` YES legs. Tracked = December 21, 22, 23 and 25; placed = December 26 real tickets.

| Ask band | Tracked legs | Hit | Ask | d ask (z) | Placed legs | Hit | Ask | d ask (z) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 96c+ | 37 | 37 of 37 | 0.975 | +0.025 | 38 | 38 of 38 | 0.980 | +0.020 |
| 90c to 95c | 141 | 119 (84.4%) | 0.923 | −0.079 (−2.3) | 50 | 43 (86.0%) | 0.924 | −0.064 (−1.5) |
| under 90c | 168 | 136 (81.0%) | 0.839 | −0.029 (−0.9) | 56 | 45 (80.4%) | 0.844 | −0.040 (−0.7) |
| All | 346 | 292 (84.4%) | 0.888 | −0.044 (−1.8) | 144 | 126 (87.5%) | 0.908 | −0.033 (−1.7) |

Every possession-type cell is 100% at 96c or more (2 to 10 legs per cell per source). The price band, not the possession type, separates clean legs from misses; this repeats the earlier price-floor result and adds only that no cell breaks it. A one-sided 95% lower bound on a 75-of-75 hit rate is 96.1%, so the anchor tier is at worst fairly priced on this evidence.

Per-leg value ratio (true hit rate divided by ask), pooling tracked and placed:

| Tier | Legs | Hit rate | Mean ask | Value ratio | Log-multiple added per leg | Log-value lost per leg |
|---|---:|---:|---:|---:|---:|---:|
| `SECURE_96` | 75 | 1.000 (lower bound 0.961) | 0.978 | 1.02 (lower bound 0.98) | 0.023 | none measured (bound 0.017) |
| `BAND_90_95` | 191 | 0.848 | 0.923 | 0.919 | 0.080 | 0.085 |
| under 90c | 224 | 0.808 | 0.840 | 0.962 | 0.174 | 0.039 |
| S1 legs (4.3) | 53 | 0.698 | 0.891 | 0.783 | 0.115 | 0.245 |

On these five slates a 92c Protected leg added 8% to the payout multiple and removed about 8.5% of the ticket's fair value, so it bought no multiplier efficiency at all. That is a five-slate figure (game-clustered z −2.3 on tracked legs) and has been fragile by date in earlier briefs; it is context for the rules, not a new finding.

Cells with all bands pooled:

| Cell | Tracked legs | Hit | Ask | d ask (z) | Placed legs | Hit | Ask | d ask (z) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `TR_DEP_HI` | 46 | 35 (76.1%) | 0.878 | −0.117 (−2.0) | 17 | 10 (58.8%) | 0.905 | −0.317 (−2.9) |
| `LATE_SCORER` | 50 | 39 (78.0%) | 0.891 | −0.111 (−1.6) | 10 | 10 (100%) | 0.947 | +0.053 |
| `TR_ENV_HI` | 47 | 43 (91.5%) | 0.902 | +0.012 (0.4) | 13 | 10 (76.9%) | 0.922 | −0.153 (−1.6) |
| `TR_ENV_LO` | 47 | 45 (95.7%) | 0.902 | +0.055 (1.8) | 19 | 17 (89.5%) | 0.946 | −0.052 |
| `OPP_TR_ALLOW_HI` | 60 | 56 (93.3%) | 0.906 | +0.027 (0.9) | 26 | 23 (88.5%) | 0.920 | −0.035 (−0.4) |
| `OPP_TR_DENY` | 53 | 47 (88.7%) | 0.903 | −0.016 (−0.5) | 29 | 22 (75.9%) | 0.907 | −0.148 (−1.8) |

`TR_DEP_HI` is the only cell with the same sign and two standard errors in both sources. `LATE_SCORER`, `TR_ENV_HI`, `TR_ENV_LO` all change sign between sources.

### 4.3 The one lead: transition-dependent scorers on Protected floors under 96c

Cell: `*PROT` YES, ask 0.80 to 0.959, tracked plus placed, 388 legs.

| Group | Legs | Hits | Hit rate | Mean ask | Hit − ask (clustered SE) |
|---|---:|---:|---:|---:|---:|
| `TR_DEP_HI` | 53 | 37 | 69.8% | 0.891 | −0.192 (0.063) |
| Other | 335 | 286 | 85.4% | 0.890 | −0.033 (0.022) |
| Contrast | | | | | −0.159; z −2.58 by game (32 games), −1.88 by slate (5 slates) |

The contrast's standard error is computed jointly (the two groups share games): 0.062 clustered by game, 0.084 clustered by slate (`res_a8b_prot_trdep_clustered_contrast.json`).

By slate:

| Slate | Flagged | Other |
|---|---:|---:|
| Dec 21 | 18 of 24 (75.0%) | 119 of 143 (83.2%) |
| Dec 22 | 1 of 2 | 14 of 15 |
| Dec 23 | 10 of 12 (83.3%) | 60 of 72 (83.3%) |
| Dec 25 | 1 of 1 | 17 of 18 |
| Dec 26 (placed) | 7 of 14 (50.0%) | 76 of 87 (87.4%) |

A rule fixed after December 21 and scored on the four later slates: flagged 19 of 29 (65.5%) at an 89.7c ask; other 167 of 192 (87.0%) at an 89.1c ask.

By stat: points 7 of 14 against 79 of 97; rebounds 20 of 25 against 131 of 149; assists 6 of 9 against 58 of 68. By scoring average: under 12 points per game 12 of 19 against 94 of 107; 12 to 18, 20 of 28 against 106 of 127; 18 or more, 5 of 6 against 86 of 101. No player holds more than 6 of the 53 legs; about 24 distinct players.

Why it stays a shadow lead:

1. **Two slates carry it.** December 23 shows no gap at all (83.3% both). December 21 and 26 supply 13 of the 16 flagged misses. Clustered by slate the contrast is 1.9 standard errors, not 2.6.
2. **The plain series barely shows it.** Plain YES floors at 0.80 to 0.959 on the same flag, December 3 to 25: 316 of 373 (84.7%) at an 87.1c ask against 1,900 of 2,185 (87.0%) at 87.2c. Contrast −2.2 points, z −1.1. In the same window as the Protected legs (December 21 to 25): 90 of 106 against 519 of 597, contrast −2.0 points.
3. **The composition disagrees.** In the plain series the shortfall sits in four players averaging 18 points or more (43 of 60); players under 18 are at their ask (273 of 313, 87.2% at 86.9c). In the Protected series it is the reverse: the sub-18 players miss.
4. **Multiple looks.** About 290 cell statistics were read in this brief; roughly 13 are expected beyond two standard errors by chance, and about that many appeared.
5. **History.** CLA-254 had three leads of z 3.2 to 3.8 in sample that hit below their ask on unseen legs.

A veto costs no accuracy and no multiple when the replacement leg has the same ask, which is why it is worth logging forward at $0.

### 4.4 Same-game dependence by possession-type class

One leg per player per game per side (the quote nearest 92c), ask 0.85 to 0.989, 106 games. `rho` is the mean product of standardised residuals `(hit − mid) / sqrt(mid(1 − mid))` over pairs, with a game-clustered SE. "Co-miss" is pairs where both legs missed against the count expected under independence.

| Side | Pair class | Pairs | Games | rho (SE) | Co-miss observed / expected |
|---|---|---:|---:|---:|---:|
| YES | Same team, all | 1,745 | 106 | +0.010 (0.025) | 16 / 17.8 |
| YES | Same team, both `TR_DEP_HI` | 44 | 32 | −0.073 (0.074) | 0 / 0.4 |
| YES | Same team, both `LATE_SCORER` | 60 | 37 | −0.018 (0.064) | 0 / 0.6 |
| YES | Same team, transition scorer with late scorer | 69 | 40 | −0.100 (0.072) | 0 / 0.6 |
| YES | Same team, team in high-transition matchup | 270 | 29 | +0.038 (0.038) | 1 / 2.7 |
| YES | Same team, team in low-transition matchup | 300 | 35 | +0.010 (0.085) | 5 / 3.2 |
| YES | Opposing teams, all | 2,040 | 106 | −0.021 (0.024) | 13 / 20.6 |
| YES | Opposing teams, both `TR_DEP_HI` | 53 | 26 | −0.018 (0.067) | 0 / 0.5 |
| NO | Same team, all | 3,161 | 106 | +0.014 (0.017) | 21 / 24.7 |
| NO | Same team, both `TR_DEP_HI` | 86 | 50 | −0.027 (0.043) | 0 / 0.7 |
| NO | Same team, team in high-transition matchup | 532 | 29 | −0.036 (0.030) | 3 / 4.1 |
| NO | Same team, team in low-transition matchup | 533 | 36 | +0.095 (0.086) | 10 / 4.1 |
| NO | Opposing teams, all | 3,603 | 106 | −0.012 (0.013) | 17 / 28.4 |

No class shows positive dependence beyond 1.1 standard errors. Possession type gives no reason to discount same-game legs, and no reason to treat them as hedges. The small classes (44 to 86 pairs) cannot exclude a correlation near +0.07, which is why the caps in section 5 treat flagged teammates as one unit while the lead is open.

### 4.5 Right-tail breakouts

Points thresholds relative to the player's as-of scoring average (players averaging 8 or more), one row per player, game and threshold. "Event" = the player reached the threshold; the comparison is the YES mid.

| Threshold / average | Cell | Rows | Games | Event rate | Mid | Diff (z) |
|---|---|---:|---:|---:|---:|---:|
| 1.25 to 1.4 | All | 309 | 100 | 23.9% | 21.7% | +2.3 (0.9) |
| 1.4 to 1.6 | All | 441 | 105 | 18.8% | 16.8% | +2.1 (1.2) |
| 1.6+ | All | 618 | 106 | 11.0% | 12.1% | −1.1 (−0.9) |
| 1.6+ | `TR_DEP_HI` | 117 | 62 | 9.4% | 12.0% | −2.6 (−1.0) |
| 1.6+ | `OPP_TR_ALLOW_HI` | 99 | 28 | 14.1% | 11.8% | +2.3 (0.7) |
| 1.6+ | `TR_ENV_HI` | 117 | 27 | 13.7% | 13.4% | +0.3 (0.1) |
| 1.6+ | `TR_ENV_LO` | 83 | 31 | 15.7% | 11.8% | +3.9 (1.1) |
| 1.6+ | `LATE_SCORER` | 92 | 58 | 8.7% | 12.3% | −3.6 (−1.1) |
| 1.4 to 1.6 | Late scorer in late-clock matchup | 27 | 17 | 3.7% | 13.8% | −10.1 (−2.5) |
| 1.25+ | Transition scorer against transition-allowing defence | 29 | not counted | 13.8% (4 of 29) | 17.5% | −3.7 |

The market prices the right tail correctly on these rows and no possession-type cell finds breakouts. The intuitive cell (a transition scorer against a defence that allows transition) produced 4 breakouts in 29 against 5.1 expected. Of 30 cells, two pass two standard errors: one with 5 rows, and the late-scorer cell above, which points the wrong way for a breakout hunt and has the opposite sign in the 1.25 to 1.4 band.

### 4.6 Tail-total and spread boosters

NBA, 205 games, expanding terciles of the as-of expected game transition share. Residual = final total minus closing total.

| Tier | Games | SD of residual | Total ≥ close + 20 | ≥ close + 25 | ≤ close − 20 | ≤ close − 25 | Margin miss ≥ 20 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Low transition | 83 | 15.3 | 8 (9.6%) | 3 (3.6%) | 6 | 2 | 11 |
| Middle | 68 | 16.5 | 10 (14.7%) | 6 (8.8%) | 1 | 1 | 17 |
| High transition | 54 | 18.9 | 9 (16.7%) | 5 (9.3%) | 8 | 5 | 6 |
| All | 205 | 16.7 | 27 (13.2%) | 14 (6.8%) | 15 | 8 | 34 |

Pooled, high-transition games look fat-tailed in both directions (total 25 or more from the close: 10 of 54 against 5 of 83, z 2.3). The chronological split removes it:

| Half | Tier | Games | SD of residual | 25+ from close (either side) | ≥ close + 25 |
|---|---|---:|---:|---:|---:|
| Nov 8 to Dec 1 | Low | 32 | 11.9 | 0 | 0 |
| Nov 8 to Dec 1 | High | 22 | 22.5 | 7 | 5 |
| Dec 2 to Dec 25 | Low | 51 | 17.0 | 5 | 3 |
| Dec 2 to Dec 25 | High | 32 | 15.5 | 3 | 0 |

A veto fitted on the first half ("no tail-total booster in a high-transition game") would have removed the tier with zero overs of 25 or more in the second half. Rejected. The margin tail runs the other way (fewest 20-point spread misses in the high tier) and is not usable either. Kalshi asks for these rungs were not joined; the test is on outcomes against the closing line only.

NCAAB, research only (538 real Kalshi NO Over legs at ask ≥ 90c, one per game):

| Period | Low transition | Middle | High transition |
|---|---:|---:|---:|
| To Dec 9 | 77 of 82 (93.9%), ask 93.7c | 77 of 86 (89.5%) | 71 of 72 (98.6%), ask 93.0c |
| Dec 10 to 23 | 86 of 98 (87.8%), ask 93.7c | 86 of 92 (93.5%) | 99 of 108 (91.7%), ask 92.9c |

The first-period advantage of high-transition games (71 of 72) fell to 1.2 points under the ask in the second period. Same verdict as CLA-164: not stable.

### 4.7 Dabble legs

Graded NBA Dabble legs that were in a 16-leg slip and matched to features: Less 108 of 180 (60.0%, model 62.7%, Brier 0.241); More 35 of 56 (62.5%, model 57.5%, Brier 0.242). No flag cell differs from the model by one standard error on Less legs (largest: `TR_ENV_LO` −5.0 points, z −0.5). On More legs two cells pass two standard errors on 9 and 18 legs from 3 and 6 games; too small to read.

At 60% per leg a 16-leg slip is all-correct 0.028% of the time (1 in 3,545); at the model's own 62.7% it would be 1 in 1,753. A 1-in-100 slip needs 75.0% legs and a 1-in-20 slip needs 82.9%. Possession type does not move leg accuracy toward either.

### 4.8 Post-mortem tags

Legs at ask ≥ 85c on slates held back from CLA-254's fitting:

| Source | Legs with any flag | Misses | Legs with no flag | Misses |
|---|---:|---:|---:|---:|
| Tracked Dec 22 and 23 | 743 | 80 (10.8%) | 231 | 25 (10.8%) |
| Placed Dec 26 | 100 | 15 (15.0%) | 73 | 2 (2.7%) |

On tracked legs a flag says nothing about a miss. On the one placed slate the flagged legs missed far more often, on 8 games; that is the same December 26 slate that drives the S1 lead and is not an independent confirmation. Of 122 misses, 99 carried no possession-type explanation (`MISS_NO_PTYPE_SIGNAL`). The tags are a record, not a diagnosis.

## 5. Rule set v1 (`cla349.ptype_rules.v1`)

All rules are shadow: `action = "none"`, `p_adj = 0`, `stake_usd = 0`. Nothing here changes a live ticket until Blaine has seen the forward result and said yes.

### 5.1 Hard rules echoed by the linter (standing orders, not findings)

| Code | Rule | Verdict |
|---|---|---|
| `H1_YES_PROP_NOT_PROT` | Every YES player prop on a Kalshi parlay is a `*PROT` series with Protected Picks on | `BLOCK_HARD` |
| `H2_SPORT_OUT_OF_SCOPE` | Live legs come from NBA, NFL, NHL, NCAAF, MLB. NCAAB rows are research only. No soccer, tennis, UFC or anything else | `BLOCK_HARD` |
| H3 (builder) | If the safer rung is at its exposure cap, switch to a different player; never a tighter rung on the same player | Builder rule; the linter flags stacks (`S2B`) |
| H4 | This module never raises or lowers a probability, a rank or a stake | Always |

### 5.2 Inclusion thresholds

| Leg class | Threshold | Possession-type input |
|---|---|---|
| Protected star floor, anchor | `*PROT` YES, ask ≥ 0.96, quote width under 0.05, feed row `OK` or `OK_STALE` | None. All cells were 100% at this tier |
| Protected floor, fill (0.90 to 0.959, 0.85 to 0.899) | Allowed at the probability floor Blaine sets for the wave; counted in expected misses | None for inclusion; S1 shadow veto applies |
| Right-tail YES rungs | No inclusion from this module | Rejected (4.5) |
| Tail-total and spread boosters (for example NHL NO Over 9.5, NBA NO Over tail rungs) | Chosen by the existing booster rules | Tier logged only (4.6) |
| Player NO ceilings | Not supplied by this module; standing order against NO ceiling traps stands | `W3_PLAYER_NO_CEILING` warning |
| NFL, NHL, MLB, NCAAF legs | Pass through with `module = "NA"` | No possession-type data exists for them |
| Dabble legs | Chosen by the Dabble engine; slip is exactly 16 legs | Flags logged only |

### 5.3 Vetoes

| Code | Trigger | Action | Basis |
|---|---|---|---|
| `S1_TRDEP_PROT_UNDER_96` | NBA `*PROT` YES, ask under 0.96, player flagged `TR_DEP_HI` from a feed row dated before the slate | `VETO_SHADOW`: replace with the next leg by mid from an unflagged player at a similar ask | 37 of 53 against 286 of 335; z −2.6 by game, −1.9 by slate; not promoted |
| `W1_WIDE_QUOTE` | Ask minus bid ≥ 0.05, compared after rounding to four decimals (a raw float comparison misses exact 5c widths: 74 of 111 tonight) | Warning | Quote-width trap (CLA-125) |
| `W2_FEED_MISSING` | NBA player prop with no feed row, a feed status other than `OK` or `OK_STALE` (`THIN`, `NO_HISTORY`), or a failed leak check | Warning; leg treated as unflagged | Feed integrity. Tonight: 26 `THIN` and 19 `NO_HISTORY` |

No veto is attached to `TR_ENV_*`, `OPP_TR_*`, `LATE_SCORER` or `LATE_CLOCK_HI`: none held its sign across sources.

### 5.4 Exposure caps (shadow, in dollars)

S1 asks for every flagged leg to be switched. The caps below are the fallback for a wave whose pool cannot supply enough unflagged legs at the requested probability floor: they bound the damage if flagged legs stay. They are sized from the S1 lead: if the lead is real, each S1 leg multiplies a ticket's win chance by 0.698 / 0.848 = 0.82 relative to an unflagged leg in the same band. One such leg costs 18%, two cost 32%, five cost 62%.

| Code | Cap | Example on Dec 27 |
|---|---|---|
| `S3_TRDEP_TICKET_CAP` | At most 1 S1 leg per ticket | 14 of 15 tickets exceed it (2 to 11 S1 legs); `D27_PROT_B_50X` holds one |
| `S2_TRDEP_TEAM_CLUSTER` | Two flagged teammates count as one unit: at most one flagged player per team per ticket | Detroit pair (Jenkins, Robinson) on the 50X, 100X and 250X tickets; Philadelphia pair (Maxey, Edgecombe) on 250X |
| `S2B_TRDEP_PLAYER_STACK` | One S1 leg per player per ticket | Dosunmu rebounds and assists on one 1000X ticket |
| `S4_TRDEP_SLATE_USD_CAP` | One flagged player's S1 legs on tickets totalling at most 20% of the slate's Protected dollars | 20% of $41.76 is $8.35; 10 of 14 flagged players are above it, led by Jenkins at $31.93 |

### 5.5 Independence requirements

- Same-game legs carry no possession-type dependence penalty and no hedge credit (4.4): correlation within ±0.10 and within 1.4 standard errors of zero in every class.
- Until S1 is resolved, flagged teammates are one exposure unit (S2), because 44 pairs cannot exclude a correlation near +0.07.
- Tail-total boosters are independent of the possession-type cluster on this evidence: the tier does not predict tail events out of sample (4.6). Their dependence on player floors in the same game was not measured here; the existing booster rules govern.
- Dabble: one leg per player; flags do not group legs.

### 5.6 By product

| Product | What changes under v1 |
|---|---|
| Kalshi 100x | Anchors at 96c+ where available; fill legs ranked by mid; at most one S1 leg (shadow); linter row per leg |
| Kalshi 250x, 500x | Same; the larger leg count makes S2 team clusters likely, so check them explicitly |
| Kalshi 1000x | Same; these tickets held 5 to 11 S1 legs tonight, so S3 is the binding shadow cap |
| Dabble, exactly 16 legs | No selection change; log flags per leg for the post-mortem |

### 5.7 Reconciliation with sibling briefs written the same evening

- **CLA-348 (possession length and transition frequency)** reached the same two nulls on overlapping data: no pace or transition class beats the mid, and same-game player legs are independent (teammate pair correlation 0.002 ± 0.012). Its R2 says no pace class vetoes or rescues a Protected floor. S1 here does not contradict that: R2 is about game and team classes, which are also null in this brief (4.2); S1 is a player-level flag and is shadow only.
- **General caps live elsewhere.** Game caps per ticket, the wave cap in dollars and the Dabble caps (at most 4 legs per game, 2 per team, 1 per player) are CLA-348 R9 to R12, with the same wave figure in CLA-340 and CLA-344. This brief adds only the flagged-player caps S2 to S4 and does not restate or change the general ones.
- **CLA-347 (tempo and pace)** also found pace null on real NBA legs and no dependence. Nothing here conflicts.

## 6. Worked examples

All from pre-bet fields of the December 27 receipts and the feed built from games through December 25. No result was opened.

**Example 1 — 100x ticket (`D27_PROT_A_100X`, $2.49 stake, 45 legs, filled at 100.6x).** 29 NBA `*PROT` props, 5 NBA spreads, 1 moneyline, 7 NFL legs, 3 NHL spreads. Price tiers of the 29: none at 96c+, 18 at 90c to 95c, 11 under 90c; 6 quotes are 5c wide or more (`W1`). Two S1 legs: Daniss Jenkins 1+ three at 90c (transition share of points 0.248) and Duncan Robinson 1+ three at 94c (0.243). They are teammates, so `S2` fires on both and `S3` fires on the ticket. Shadow action: replace both with unflagged players at a similar ask. Not allowed: moving Jenkins to a tighter threes rung or to his 10+ points rung to keep him on the ticket. If the lead is real the two legs cost the ticket 32% of its win chance; if it is noise the swap costs nothing at equal asks.

**Example 2 — 250x ticket (`D27_PROT_A_250X`, $2.48, 59 legs, 239.7x).** 41 NBA `*PROT` props, 40 under 96c. Five S1 legs: Jenkins threes 90c, Robinson threes 94c, Cameron Johnson 2+ rebounds 89c, VJ Edgecombe 2+ assists 93c, Tyrese Maxey 2+ rebounds 87c. Two team clusters (Detroit, Philadelphia). Six props sit in one game (Philadelphia at the Clippers). Under S1 all five would be switched; under the fallback cap S3 at least four. The relative win-chance cost of keeping all five, if the lead is real, is 62%.

**Example 3 — 500x ticket (`D27_PROT_A_500X`, $2.42, 68 legs, 491.9x).** 35 NBA `*PROT` props, all under 96c, 17 under 90c. Four S1 legs: AJ Dybantsa 4+ rebounds 88c, Giannis Antetokounmpo 6+ rebounds 94c, Jenkins threes 90c, Luguentz Dort 1+ three 87c. No team cluster. Giannis shows why S1 is a shadow rule: a 27-point scorer's rebound floor is flagged because of how he scores, and the Protected evidence for players at 18 points or more is 5 of 6.

**Example 4 — 1000x tickets.** `D27_PROT_A_1000X` ($2.42, 73 legs, filled 491.9x): 43 NBA `*PROT` props, every one under 90c, five S1 legs (Jenkins 10+ points 85c, Dybantsa 2+ assists 87c, Dort threes 87c, Maxey rebounds 87c, Quentin Grimes 1+ three 88c). `D27_PROT_C90_1000X` ($3.39, 124 legs, filled 491.9x): 93 NBA `*PROT` props, 86 under 96c, 11 S1 legs including two on Ayo Dosunmu (`S2B`), and 11 props in one game (Brooklyn at New York). If the lead is real, 11 S1 legs leave 12% of the win chance the same ticket would have with unflagged legs.

**Example 5 — slate exposure in dollars.** Across the 15 Protected tickets ($41.76): 75 S1 leg slots on 14 players; all 15 tickets hold at least one. Dollars riding on each flagged player's legs: Jenkins $31.93 (11 tickets), Giannis $27.08 (9), Robinson $23.56 (8), Dosunmu, LaRavia and Edgecombe $17.52 each (6), Dort $14.11, Vassell and Maxey $14.07, Dybantsa $13.19, Cameron Johnson and Grimes $7.28, Coulibaly $2.42, Nesmith $2.38. The S4 shadow cap of $8.35 is exceeded by ten players. For scale, unflagged players are just as concentrated (Deni Avdija $31.93, Jalen Brunson $31.92), so concentration is a general wave-allocation matter rather than a possession-type one; S4 only bounds the flagged part.

**Stage output for all 15 tickets** (`shadow_rules349_2026-12-27.jsonl`, ticket rows). Expected misses are sums over every leg of one minus the leg's probability under three readings: the ask, the mid, and the five-slate Protected shortfalls of section 4.2.

| Ticket | Legs | S1 legs | Teammate clusters | Most props in one game | Expected misses at ask | At mid | With shortfalls |
|---|---:|---:|---:|---:|---:|---:|---:|
| `A_50X` | 39 | 2 | 1 | 4 | 4.00 | 4.54 | 5.78 |
| `A_100X` | 45 | 2 | 1 | 4 | 4.68 | 5.38 | 6.61 |
| `A_250X` | 59 | 5 | 2 | 6 | 5.96 | 6.91 | 9.02 |
| `A_500X` | 68 | 4 | 0 | 6 | 7.98 | 8.91 | 10.42 |
| `A_1000X` | 73 | 5 | 0 | 5 | 9.82 | 10.78 | 11.99 |
| `B_50X` | 38 | 1 | 0 | 4 | 3.97 | 4.49 | 5.28 |
| `B_100X` | 45 | 3 | 0 | 4 | 4.76 | 5.38 | 6.64 |
| `B_250X` | 56 | 6 | 0 | 5 | 5.91 | 6.70 | 8.42 |
| `B_500X` | 76 | 9 | 2 | 8 | 7.55 | 8.89 | 12.11 |
| `B_1000X` | 88 | 7 | 0 | 8 | 9.80 | 11.09 | 14.07 |
| `C90_50X` | 46 | 2 | 0 | 4 | 4.03 | 4.64 | 6.06 |
| `C90_100X` | 57 | 3 | 1 | 6 | 4.81 | 5.58 | 7.63 |
| `C90_250X` | 77 | 6 | 1 | 7 | 6.20 | 7.31 | 10.57 |
| `C90_500X` | 116 | 9 | 2 | 11 | 8.55 | 10.34 | 15.44 |
| `C90_1000X` | 124 | 11 | 2 | 11 | 9.55 | 11.38 | 17.27 |

Reading the mid column against the ask column: the mid implies 0.5 to 1.8 more misses per ticket than the price paid assumes. The stage also writes `value_ratio_shadow` (0.22 for `B_50X` down to 0.0001 for `C90_1000X`). That figure compounds a per-leg shortfall across 30 to 90 legs as if the shortfall were independent leg to leg; earlier ticket-level replays put large tickets nearer $0.40 of value per $1, so use it to rank tickets, not to value them.

**Example 6 — a booster check.** Tonight's expected game transition share is highest for Atlanta at San Antonio (+0.0155 against the league) and lowest for Houston against Oklahoma City (−0.0157) and Brooklyn at New York (−0.0155). The module logs the tier on any tail-total booster in those games and does nothing else: in the second half of the sample high-tier games produced 0 of 32 totals 25 or more over the close, and low-tier games 3 of 51.

**Example 7 — Dabble 16-leg slip.** Take 16 legs from the Dabble engine, one per player. Attach each NBA leg's flags from the feed for the post-mortem. Do not reorder, add or drop a leg because of a flag: on 180 graded Less legs the largest flag effect was −5.0 points with z −0.5. Slip arithmetic to keep in view: 16 legs at 60% is 1 in 3,545.

**Example 8 — post-mortem.** A missed Protected floor is tagged with its flags and its rule hits. A miss on an S1 leg increments the forward tally in section 8. A miss with no flag is tagged `MISS_NO_PTYPE_SIGNAL` (81% of misses on the held-back slates) and goes to the other post-mortem modules.

## 7. Prototype

### 7.1 Pseudocode

```
for each ticket (or candidate pool) on the slate:
    feed = player rows of cla254.ptype.v1 for that slate, keyed by lowercase-letters name
    for each leg:
        tier = price tier from the ask
        if YES player prop and not Protected            -> H1
        if sport not in {NBA, NFL, NHL, NCAAF, MLB}      -> H2
        if ask - bid >= 0.05                             -> W1
        if player prop and side is NO                    -> W3
        if NBA player prop:
            row = feed[name_key]; if missing, status not OK or OK_STALE, or leak check failed -> W2
            if side YES and ask < 0.96 and TR_DEP_HI in row.flags       -> S1
        else module = NA
    within the ticket:
        S1 legs of different players on one team   -> S2 on each
        two or more S1 legs on one player          -> S2B on each
        more than one S1 leg                       -> S3 on the ticket
    verdict = BLOCK_HARD > VETO_SHADOW > WARN > PASS
across the slate:
    dollars per S1 player = sum of stakes of tickets holding one of that player's S1 legs
    share above 0.20 of slate Protected dollars    -> S4
write leg, ticket and slate rows; action stays "none"
```

### 7.2 Python (not executed in this session)

```python
SCOPE = {"NBA", "NFL", "NHL", "NCAAF", "MLB"}
SHIFT = {"SECURE_96": 0.0, "BAND_90_95": -0.075, "BAND_85_89": -0.032, "BELOW_85": -0.032}
S1_SHIFT = -0.19
ORDER = ["BLOCK_HARD", "VETO_SHADOW", "WARN", "PASS"]

def name_key(player):
    return "".join(c for c in (player or "").lower() if "a" <= c <= "z")

def price_tier(ask):
    if ask >= 0.96: return "SECURE_96"
    if ask >= 0.90: return "BAND_90_95"
    if ask >= 0.85: return "BAND_85_89"
    return "BELOW_85"

def lint_leg(leg, feed):
    hits, flags, status = [], [], "NA"
    is_prop = leg["kind"] in ("prot_prop", "prop")
    ask, bid = leg["side_ask"], leg["side_bid"]
    if is_prop and leg["side"] == "yes" and not (leg.get("protected") is True and leg["series"].endswith("PROT")):
        hits.append("H1_YES_PROP_NOT_PROT")
    if leg["sport"] not in SCOPE:
        hits.append("H2_SPORT_OUT_OF_SCOPE")
    if round(ask - bid, 4) >= 0.05:
        hits.append("W1_WIDE_QUOTE")
    if is_prop and leg["side"] == "no":
        hits.append("W3_PLAYER_NO_CEILING")
    if is_prop and leg["sport"] == "NBA":
        row = feed.get(name_key(leg["player"]))
        status = row["status"] if row else "NO_ROW"
        if row is None or status not in ("OK", "OK_STALE") or row.get("leak_ok") is not True:
            hits.append("W2_FEED_MISSING")
        else:
            flags = row["flags"]
            if leg["side"] == "yes" and ask < 0.96 and "TR_DEP_HI" in flags:
                hits.append("S1_TRDEP_PROT_UNDER_96")
    return {"price_tier": price_tier(ask), "feed_status": status, "ptype_flags": flags, "rule_hits": hits}

def verdict(hits):
    if any(h.startswith("H") for h in hits): return "BLOCK_HARD"
    if "S1_TRDEP_PROT_UNDER_96" in hits: return "VETO_SHADOW"
    return "WARN" if hits else "PASS"

def lint_ticket(ticket, feed):
    rows = [dict(leg, **lint_leg(leg, feed)) for leg in ticket["legs"]]
    s1 = [r for r in rows if "S1_TRDEP_PROT_UNDER_96" in r["rule_hits"]]
    for r in s1:
        mates = [o for o in s1 if o.get("player_team") == r.get("player_team") and o["player"] != r["player"]]
        if r.get("player_team") and mates: r["rule_hits"].append("S2_TRDEP_TEAM_CLUSTER")
        if sum(o["player"] == r["player"] for o in s1) > 1: r["rule_hits"].append("S2B_TRDEP_PLAYER_STACK")
    for r in rows:
        r.update(verdict=verdict(r["rule_hits"]), action="none", p_adj=0, stake_usd=0)
    return rows, {"n_s1": len(s1), "ticket_verdict": "S3_TRDEP_TICKET_CAP" if len(s1) > 1 else "OK"}
```

The executable version is the jq stage `CLA-349_scripts/stage_rules349.jq`, with a fuller Python port and tests beside it (`ptype_rules349.py`, `test_ptype_rules349.py`, not executed). The stage differs from the sketch above in two details: it strips accents before building the name key (so names such as Jokić join to the feed), and it takes a player's team from the feed row when the receipt has none. See the folder README for which files ran.

### 7.3 Shadow-output schema

Leg row:

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla349.ptype_rules.v1` |
| `row` | string | `leg`, `ticket` or `slate` |
| `slate`, `ticket`, `ladder` | string, string, number | Slate date, ticket label, target multiple |
| `leg_ticker`, `sport`, `kind`, `series`, `side` | string | From the pool or receipt |
| `player`, `name_key`, `team`, `game_key` | string | Join keys |
| `ask`, `bid`, `quote_width`, `mid` | number | At build time |
| `module` | string | `ptype` for NBA player props, `NA` otherwise |
| `feed_status` | string | `OK`, `OK_STALE`, `THIN`, `NO_HISTORY`, `NO_ROW`; null when `module` is `NA` |
| `ptype_flags`, `tr_pts_share` | array, number | From `cla254.ptype.v1` |
| `price_tier` | string | `SECURE_96`, `BAND_90_95`, `BAND_85_89`, `BELOW_85` |
| `rule_hits` | array | Codes from section 5 |
| `verdict` | string | `BLOCK_HARD`, `VETO_SHADOW`, `WARN`, `PASS` |
| `action`, `p_adj`, `stake_usd` | string, number, number | Always `none`, 0, 0 while in shadow |

Ticket row: `ticket`, `ladder`, `stake_usd_ticket`, `n_legs`, counts by price tier, `n_s1`, `s1_players`, `n_team_clusters`, `max_legs_one_game`, `exp_miss_ask`, `exp_miss_mid`, `exp_miss_shadow`, `value_ratio_shadow`, `ticket_verdict`. Slate row: `tickets`, `total_stake_usd`, per flagged player `{player, tickets, usd, share}`, and the `S4` list.

`exp_miss_shadow` and `value_ratio_shadow` use the five-slate shortfalls of section 4.2 (0 at 96c+, −0.075 at 90c to 95c, −0.032 below 90c, −0.19 on S1 legs). They are audit figures for comparison with what happens, not probabilities for sizing.

## 8. Promotion criteria, sealed forecast, ledger

**S1 forward test (pre-registered December 27, 2026).**

- Cell: NBA `*PROT` YES player-prop legs with ask 0.80 to 0.959 and quote under 5c at build time, player flagged `TR_DEP_HI` in a feed row dated before the slate. Comparison: every other NBA `*PROT` YES leg in the same band on the same slates. One row per player, game and stat.
- Statistic: difference in mean (hit − ask), standard error clustered by game, reported again clustered by slate.
- Promote to a paper test on single contracts only if: t ≤ −3.0 on at least 150 flagged legs, 40 games and 10 slates; the gap is negative on at least 70% of slates with 5 or more flagged legs; and the plain-series twin has the same sign.
- Retire if, at 150 flagged legs, t is above −1.5.
- Nothing reaches a live ticket or live code without Blaine's yes. Grading waits until results from December 27 onward are opened under the holdout rules.

**Sealed forecast for December 27.** The feed flags the S1 legs listed in example 5 (75 slots on 14 players across the 15 Protected tickets, asks 85c to 95c). The asks imply roughly nine in ten of the distinct legs hit; the lead implies roughly seven in ten. Results are unopened.

**Other shadow items (log only, no forward claim):** NO ceilings in `TR_ENV_HI` matchups (−3.3 points against the ask, z −2.1, walk-forward null); late scorers in late-clock matchups breaking out less often (1 of 27, z −2.5, sign not stable across bands).

**Multiple-testing ledger entry.** About 290 cell statistics read in this brief: 88 in the cell table (44 cells, two statistics), 18 pair classes, 42 tail-total cells, 30 breakout cells, 68 Protected cells, 14 Dabble cells, 2 post-mortem contrasts, 14 S1 cuts, 7 plain-series contrasts, 9 NCAAB cells. Roughly a dozen passed two standard errors outside the artefact cells, in line with chance. Nothing promoted. Holdout from December 28 untouched.

## 9. Limits of this evidence

- **No charted data.** Every label is a clock-and-event proxy from ESPN play-by-play. Recommendation: do not build the Barttorvik or Synergy scraper for this purpose.
- **Short windows.** Plain legs cover 17 slates; Protected legs cover 5. NBA summaries are missing for December 22, 23, 24 and 26, so features for those slates are as of the last available game.
- **Protected grading.** `prot254.jsonl` grades hit, miss or void; five voids were dropped. Protected fair-price settlements may sit inside the miss count, which would make the sub-96c shortfall look larger than the cash result.
- **No Kalshi asks on NBA tail totals** in the tier test; outcomes are measured against the closing line.
- **Python not run.** The jq programs are what ran. One shell-checker trap cost four attempts: a jq program containing the bare word `env` (as a key or the start of a string) is refused.
- **NFL, NHL, MLB, NCAAF** have no possession-type analogue on disk; the module passes those legs through.
- **Packaging checks.** A second pass re-ran nine of the twelve analysis programs and reproduced every output exactly, and ran the rule stage on a 16-leg fixture covering every rule code (38 of 38 assertions pass). `stage_rules349.jq` is a re-typed copy, with line breaks, of the one-line program that ran; it was not diffed against the run, so if it disagrees with `tests/out_fixture.jsonl` the fixture output is right. The early ticket lint (`res_l1`, `res_l2`) joined names without stripping accents, so four players found no feed row there and its teammate-cluster field is wrong on the C90 tickets (their receipts carry no team); none of the four is flagged, so the 75 S1 slots and the dollar figures are unchanged, and the stage output is the one to use.

## 10. Files

Folder `research/claude_architect/reports/CLA-349_scripts/` (see its `README.md` for run order and golden values):

| File | Content |
|---|---|
| `res_a1_cells.jsonl` | Section 4.1, 44 cells |
| `res_a2_pairs.jsonl` | Section 4.4 |
| `res_a3_totals.jsonl`, `res_a3b_totals_halves.jsonl` | Section 4.6, NBA |
| `res_a4_breakout.jsonl` | Section 4.5 |
| `res_a5_prot.jsonl`, `res_a8_prot_trdep.json`, `res_a8b_prot_trdep_clustered_contrast.json`, `res_a9_plain_yes_trdep.jsonl` | Sections 4.2 and 4.3 |
| `res_a6_dabble.jsonl`, `res_a7_postmortem.jsonl` | Sections 4.7 and 4.8 |
| `res_l1_ticket_lint_dec27.jsonl`, `res_l2_exposure_dec27.json` | Section 6 |
| `programs/*.jq` | The inline programs as run |
| `stage_rules349.jq`, `shadow_rules349_2026-12-27.jsonl` | Rule stage and tonight's shadow rows |
| `tests/` | Fixture, expected output, assertion command |
| `ptype_rules349.py`, `test_ptype_rules349.py` | Python port and tests, not executed |
