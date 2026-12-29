# CLA-471: Failure-mode and post-mortem review, topic C (Simulation and Correlation)

Claude Architect, worker 6. Written December 27, 2026, 11:06 PM to about 11:50 PM PT.

This is research only. No bets were placed and no RFQs were created or accepted. No production code was edited, no daemons were restarted, and nothing was committed or pushed. No SQLite database was opened.

**Holdout.** No result from a game on December 27, 2026 or later was read. Every graded ticket-leg carries a `26DEC26`-or-earlier ticker date token, and the check returned 0 sealed rows.

**Scope.** Only the core six sports appear. Every NCAAB leg on these tickets predates the live NCAAB exclusion; NCAAB is reported for diagnosis only.

**Reproducibility.** Every number below comes from an inline `jq` program that ran on saved extracts. The exact bodies and golden values are in `CLA-471_scripts/README.md`. `python3` was refused in this runner, so the Python port `CLA-471_scripts/cla471_dependence_shadow.py` has **not been executed**.

---

## 0. Answer first

The brief asks: did dependence between legs (the thing a game-script simulator or copula would model) cause the losses on our settled tickets, and would correlation-aware rules have raised ticket hit rates?

**No, on both counts.** Once each leg is priced at an honest probability, the misses on a placed ticket behave almost exactly like independent coin flips:

1. **Miss-count variance is 1.03× the independent value** (232 tickets, Dec 3–26).
   - The only real dependence is between legs on the same player: +0.08 of variance ratio.
   - Same-game, different-player legs contribute −0.02. Cross-game legs contribute −0.10.
   - A first pass reported 2.87×. That figure was an artifact: empty-book quotes carry fake mids near 0.50 (§2.1).
2. **A walk-forward same-player Gaussian copula does not beat the product of mids.**
   - Block Brier changes by −0.00011, with a game-clustered SE of 0.00030 (359 test blocks, 37 games, 5 dates).
   - On whole tickets, expected clean tickets move from 4.89 to 4.92.
   - The external-model gap audit's open item C (SaberSim-style joint player simulation) therefore has an upper bound near zero for all-hit Kalshi tickets (§2.2, §2.6).
3. **Stacked legs on one player do miss, but only in two classes that house rules already cut: *PROT YES under 96c, and unprotected YES props.**
   - Only the *PROT-on-YES half is enforced live. A grep of `research/live_snipe/fast_parlay_placer.py` (commit c3203d137) found neither the 96c *PROT floor nor any same-player cap, which agrees with CLA-467. The 96c floor is a research rule that has not been wired into the placer.
   - *PROT YES at 96c or higher inside stacks went 36 for 36.
   - Inside stacks, *PROT YES under 96c ran −5.8 pp (aligned) and −12.7 pp (mixed direction) against its mid. Unprotected YES ran −5.8 and −14.6 pp.
   - With those two classes removed, the non-best stacked legs hit at their mid: −1.5 pp, z −0.44, 186 legs, 39 games. From Dec 20 on: +1.2 pp (§2.3, §2.5).
4. **The two-sided ticket counterfactuals point the same way (§2.4).**
   - Booster game exclusivity (R4) and the anti-aligned game-leg veto (R5) rescue 0 tickets. The legs they would drop hit at or above their mid: 85.1% vs 85.1%, and 87.4% vs 86.3%. These rules would only pass up winners.
   - One leg per player (R1) rescues 1 ticket against 0.62 for random drops of the same size. Added on top of the existing *PROT-96c and no-unprotected-YES cuts, it rescues 2 more tickets (31 vs 29).
   - A three-legs-per-game cap rescues 23, but random drops of the same size rescue 14.5. That is a ticket-length effect, not a correlation effect.
5. **Dabble 16-leg slips are overdispersed (variance 2.13×), but not because of game scripts.**
   - The excess is cross-event and day-level: Oct 29–30 alone carry 38.5 excess misses, more than the 36.5 total; the other 17 dates net −2.0.
   - The same-team term is only +0.13, and centring on each date's residual removes the excess.
   - The fix for Dabble is per-date calibration of the marginals, not pair modelling (§2.7).
6. **The RFQ maker shows no detectable pre-game charge for same-player stacks.**
   - On all 32 tickets with a fill multiple, the slope of fill efficiency on duplicate-player share is −3.29 ± 0.80.
   - That slope rests entirely on four D26LATE tickets placed after tip. Without them it is +0.53 ± 1.55 (§2.8).

**What to implement** (shadow only; §3–§5):
- **(a)** Use the S1 leg-probability rule wherever a dependence or calibration statistic is computed: mid only when the book is bid-backed, otherwise the ask.
- **(b)** Add a ticket dependence lint, D1–D4. D1, one leg per player keeping the highest-probability leg, is the only new action candidate, and it stays a tie-break until it passes forward. D2–D4 relabel existing rules.
- **(c)** Add a daily overdispersion monitor that alerts if the clean-priced variance ratio exceeds 1.5.
- **(d)** Give no correlation credit in ranking or in the ticket probability.
- **(e)** Do not adopt game-exclusivity or anti-aligned vetoes.

---

## 1. Data

| Source | Content | Use here |
|---|---|---|
| `CLA-453_scripts/legs453.jsonl` | 10,953 placed ticket-legs; 277 tickets; Dec 3–26; 5,524 unique leg-sides; 414 games; $661.14 staked. Placement ask, bid, mid, quote class, result. | All Kalshi passes |
| `CLA-282_scripts/a_blocks.jsonl` | Ticket-game blocks with atom direction and team side | Anti-aligned flags (310 flagged blocks) |
| `CLA-457_scripts/tk457.jsonl` | Ticket fill multiple, posted multiple, leg flags | Fill efficiency (32 tickets with a fill multiple) |
| `CLA-055_scripts/legs_graded.jsonl` | 704 graded Dabble slip legs, 44 slips, Oct 21 – Dec 11; Dabble mid `pm` | Dabble dependence |

Leg sports: NBA 6,903, NHL 2,018, NCAAB 1,162, NFL 857, NCAAF 13.

Leg classes:

| Class | Legs |
|---|---|
| NO ceiling | 4,922 |
| *PROT YES | 2,626 |
| Standard YES | 1,318 |
| Alt-spread NO | 684 |
| Tail-total NO | 561 |
| Total-floor YES | 505 |
| Moneyline | 258 |
| Spread YES | 79 |

**Leg probability p (rule S1).**
- Use the placement mid when the quote is TIGHT, WIDE_5_7C or WIDE_BID_BACKED (bid ≥ 30c, ask within 80–98c). That covers 7,780 legs, which hit 87.2% at a mean p of 88.0%.
- Otherwise use the ask: 1,701 legs, which hit 77.7% at 81.4%.
- 1,472 legs on 45 untracked or manual tickets have neither, so the probability passes use 232 tickets.

The mid is the leg probability by the standing house result (CLA-274, CLA-463). The ask is a conservative stand-in only where no bid backs the mid.

**Walk-forward protocol.**
- Dependence parameters are learned only from earlier dates, and a test date is scored only when at least 60 training blocks exist.
- That gives test dates Dec 21, 22, 23, 25 and 26.
- Standard errors are clustered by game, or by date where stated.
- Every tested variant is logged in `CLA-471_scripts/multiple_testing_ledger.jsonl` (15 rows).

---

## 2. Findings

### 2.1 Where the variance of misses comes from (P1)

For each ticket, the squared deviation of the miss count from its expectation equals the sum of individual residual variances plus twice the sum of pairwise residual products. Splitting the pair sum by relation gives each relation's share of the variance ratio (VR). VR = 1 means independent legs.

| Version | Tickets | VR | Same player | Same game, other unit | Cross-game |
|---|---|---|---|---|---|
| **S1 probability (correct)** | 232 | **1.027** | **+0.083** | −0.020 | −0.102 |
| S1, date-centred residuals | 232 | 0.864 | +0.080 | −0.047 | −0.231 |
| Raw mid on every row (superseded) | 232 | 2.868 | +0.087 | +0.267 | **+1.457** |

**The trap behind the raw row.** On Dec 8, sixteen tickets (FX/FW/BA… tags) held NCAAB and NHL legs whose books had no bid. The raw mid on these quotes was about 0.50. Tail-total NO legs "at 0.50" went 57 for 57, and tickets with 36 expected misses had 6.

Every residual on that slate was therefore large and positive. Their products appear as a cross-game "correlation" of 16× variance on that one date.

Any correlation, calibration or audit statistic that centres on a mid must apply the S1 bid-backed rule first.

**Same-player dependence is the only stable component.** By date it ranges from 0.00 to +0.25, rising late in the month: Dec 25 +0.17, Dec 26 +0.25. That matches the larger stacks placed then.

At VR 1.03, dependence explains about 3% of the spread in miss counts. Misses on our tickets are driven by marginals and ticket length, not by game script.

### 2.2 Walk-forward copula for same-player blocks (B1, P2)

**Model.** Each ticket's legs on one player form a block: 433 unique blocks, 343 aligned and 90 mixed-direction. A one-factor Gaussian copula gives each leg's hit probability given the player factor z:

  P(hit | z) = Φ((Φ⁻¹(p) + dir·√ρ·z)/√(1−ρ))

Here dir is +1 for YES floors and −1 for NO ceilings. The integral over z uses 41 nodes; ρ is chosen from a grid 0, 0.05, …, 0.70 by training log loss on earlier dates.

**Result.** The full-sample optimum is ρ = 0.15. Walk-forward, the chosen ρ was 0 or 0.15.

| Test set (Dec 21–26) | n | Games | Hits | Σ product of mids | Σ copula | Brier, product | Brier, copula | Δ Brier (SE) | Log loss, product | Log loss, copula |
|---|---|---|---|---|---|---|---|---|---|---|
| All blocks | 359 | 37 | 251 | 261.7 | 262.8 | 0.19992 | 0.19981 | −0.00011 (0.00030) | −0.58758 | −0.58741 |

**Lift-bucket slope test.** CLA-282 required this before any joint model is re-proposed on mid marginals. The test checks whether blocks to which the copula gives more lift actually hit more often. At ρ = 0.15 the lift is too small to sort blocks:

| Lift bucket | Blocks | Hit | Product of mids | Copula |
|---|---|---|---|---|
| Under 1.00 | 17 | 0.706 | 0.678 | 0.672 |
| 1.00–1.05 | 332 | 0.702 | 0.739 | 0.742 |
| 1.05–1.10 | 10 | 0.600 | 0.480 | 0.512 |

No bucket has 1.10 or more.

By kind (test set):

| Kind | Blocks | Hit | Product of mids | Copula |
|---|---|---|---|---|
| NBA aligned | 213 | 0.742 | 0.733 | 0.738 |
| NBA mixed | 77 | 0.597 | 0.709 | 0.708 |
| NFL aligned | 54 | 0.722 | 0.740 | 0.745 |
| NFL mixed | 13 | 0.462 | 0.719 | 0.716 |

**Verdict.** Rejected (CLA-471-T2). This is the third independent rejection of a joint model on this panel, after CLA-104 (pair overlay) and CLA-282 (four-factor script model). It is the first to use mid marginals and clean quotes.

The mixed-block shortfall (−11 to −26 pp) is **not** dependence: the copula predicts it at only −0.1 pp. Section 2.3 shows it is the YES legs' own marginals.

### 2.3 Stacked legs: dependence or bad marginals? (P3)

These are unique leg-sides. A leg is "stacked" when its ticket has at least one other leg on the same player.

| Block | Side | n | Games | Hit | p | Gap (pp) | z | Before Dec 16 | Dec 16 on |
|---|---|---|---|---|---|---|---|---|---|
| Solo | NO ceiling | 2,116 | 155 | 0.886 | 0.870 | +1.6 | 1.82 | +0.2 | +2.4 |
| Solo | YES | 1,192 | 110 | 0.848 | 0.864 | −1.6 | −1.38 | −0.3 | −1.9 |
| Aligned stack | NO ceiling | 283 | 35 | 0.883 | 0.886 | −0.3 | −0.12 | −4.4 | +0.9 |
| Aligned stack | YES | 358 | 32 | 0.816 | 0.865 | −4.9 | −1.91 | −13.0 | −4.1 |
| Mixed stack | NO ceiling | 87 | 19 | 0.862 | 0.875 | −1.3 | −0.37 | — | −1.3 |
| Mixed stack | YES | 85 | 19 | 0.741 | 0.862 | **−12.0** | −1.96 | — | −12.0 |

Splitting the stacked YES legs by protection and price shows the whole shortfall sits in two classes. The live placer already removes one (unprotected YES); the other (*PROT under 96c) is removed only by a research rule that is not yet wired live:

| Stacked YES class | n | Games | Hit | p | Gap (pp) |
|---|---|---|---|---|---|
| *PROT, ask 96c+ (aligned 31 + mixed 5) | 36 | 12 + 3 | **1.000** | 0.955 | +4.5 |
| *PROT, ask under 96c, aligned | 255 | 25 | 0.804 | 0.862 | −5.8 |
| *PROT, ask under 96c, mixed | 60 | 15 | 0.733 | 0.860 | −12.7 |
| Unprotected YES, aligned | 72 | 14 | 0.778 | 0.835 | −5.8 |
| Unprotected YES, mixed | 20 | 8 | 0.700 | 0.846 | −14.6 |

The two rules are:
- every YES player prop must be *PROT, which is a standing order and is enforced in `fast_parlay_placer.py`;
- *PROT YES must be 96c or higher, a research rule (CLA-276/296) that is not in the placer at commit c3203d137 (CLA-467).

The mixed-direction pattern (a YES floor and a NO ceiling on one player) does make the YES leg worse, by about 7 pp beyond the aligned stack. The likely mechanism is selection: the builder picks a ceiling NO on a player whose floor it also likes when that player's projection is uncertain.

The effect appears only inside the two banned classes. Once they are removed, five mixed legs remain (§2.5), too few to act on.

### 2.4 Two-sided ticket counterfactuals (P4)

The panel is all 277 placed tickets; only 4 of them were clean.

- **Rescued:** the ticket had a miss, the rule drops every missed leg, and at least one leg is left.
- **Random control:** the exact hypergeometric expectation of rescues if the same number of legs were dropped at random from each ticket.
- **Passed winners:** the hits among the dropped legs.
- **Estimated pay:** stake × Π(1/ask) over the kept legs × 0.60, where 0.60 is the median fill-to-fair ratio (CLA-282). It is an in-sample upper bound, not P&L.

| Rule | Tickets touched | Legs dropped | Dropped hits (passed winners) | Dropped misses | Dropped hit rate | Mean p of dropped | Rescued | Random control | Down to ≤1 miss | Clean tickets damaged | Estimated pay of rescued | Median multiple | Rescued at 10x+ |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R0 *PROT YES under 96c | 85 | 1,877 | 1,540 | 337 | 0.820 | 0.870 | **23** | 8.85 | 26 | 0 | $158.00 | 2.4x | 3 |
| R0b unprotected YES | 135 | 1,318 | 1,051 | 267 | 0.797 | 0.850 | 6 | 11.28 | 15 | 0 | $54.79 | 5.0x | 0 |
| R1 one leg per player | 108 | 1,127 | 907 | 220 | 0.805 | 0.861 | 1 | 0.62 | 8 | 1 | $16.64 | 26.5x | 1 |
| R2 mixed direction, drop the YES | 41 | 147 | 112 | 35 | 0.762 | 0.861 | 0 | 0.00 | 0 | 0 | — | — | 0 |
| R3 at most 3 legs per game | 223 | 4,896 | 4,137 | 759 | 0.845 | 0.865 | 23 | 14.47 | 62 | 4 | $111.45 | 3.8x | 1 |
| R4 one game-level leg per game | 115 | 571 | 486 | 85 | 0.851 | 0.851 | 0 | 0.42 | 0 | 1 | — | — | 0 |
| R5 anti-aligned block, drop game legs | 81 | 421 | 368 | 53 | **0.874** | 0.863 | 0 | 0.52 | 0 | 1 | — | — | 0 |
| R6 = R0 + R0b | 196 | 3,195 | 2,591 | 604 | 0.811 | 0.863 | **29** | 20.26 | 42 | 0 | $212.79 | 3.0x | 3 |
| R7 = R6 + R1 | 212 | 3,649 | 2,977 | 672 | 0.816 | 0.864 | **31** | 21.30 | 50 | 1 | $228.94 | 3.0x | 5 |

How to read this table:

- **R4 and R5 are pure passed-winner rules.** They are the correlation vetoes that CLA-380 and CLA-451 left as leads (booster game exclusivity; anti-aligned player and game legs). The legs they remove hit at or above their own mid, and neither rescues a single ticket. The same-game booster double-miss excess in CLA-451 (2.2×) matters only on tickets that allow a miss; no placed ticket was in the 1-miss collection. **Do not adopt R4 or R5 as live vetoes.**
- **R1 drops legs that miss 5.6 pp below their mid**, counted per placement. Yet it rescues one ticket, because a 40-leg ticket carries about five misses spread across many players. Most of R1's dropped legs are already in R0 or R0b. Its increment over R6 is 2 rescued tickets, 5 against 3 at 10x or more, and $16 of estimated pay. That is a tie-break, not a rescue rule.
- **R3's 23 rescues beat its random control by 8.5 tickets.** But it drops 4,896 legs that hit at 84.5% against an 86.5% mid. That is the leg-count curve CLA-455 measured, not a correlation effect.
- **Ticket hit rate is decided by R0 and R6.** R0 is the *PROT-96c research rule; R6 adds the live *PROT-only-YES rule. They beat the random control by 14 and 9 tickets respectively. R0b on its own (6 rescues against 11.3 random) does not beat its control, because unprotected YES legs sat on long tickets that carried other misses. Even with every rule here applied, rescued tickets have a median multiple of 3.0x. The 100x–1,000x ladder cannot be rescued after the fact: CLA-456 found winners came only from short tickets of near-certain floors.

### 2.5 Stack cost left after the current rules (P5)

This pass first removes *PROT YES under 96c and unprotected YES. Within each player unit on each ticket it then ranks the legs by p.

| Group | n | Games | Hit | p | Gap (pp) | z |
|---|---|---|---|---|---|---|
| Solo player legs | 2,253 | 158 | 0.890 | 0.874 | +1.7 | 2.04 |
| Best leg of a stack | 160 | 39 | 0.888 | 0.907 | −2.0 | −0.71 |
| Other legs of a stack | 186 | 39 | 0.860 | 0.875 | −1.5 | −0.44 |
| … NO ceilings | 180 | 37 | 0.856 | 0.873 | −1.7 | −0.50 |
| … NBA | 139 | 33 | 0.856 | 0.873 | −1.7 | −0.39 |
| … NFL | 41 | 3 | 0.878 | 0.876 | +0.2 | 0.12 |
| … mixed direction | 5 | 3 | 0.400 | 0.870 | −47 | (n too small) |
| … Dec 20 on | 120 | 27 | 0.883 | 0.872 | +1.2 | 0.35 |

**Verdict.** Under the current rules, stacking costs about 1.5 pp per extra leg, with z −0.44. That cannot be told apart from zero, and the late-December slice is positive.

D1 (one leg per player) therefore stays a shadow lint (§3). The promotion test in §5 decides it on forward data.

### 2.6 Ticket joint calibration (P6)

The table compares outcomes with the Poisson-binomial distribution of misses at the S1 probability, and with the copula version at ρ = 0.15.

| Outcome | Observed | Expected (independent) | Expected (copula) |
|---|---|---|---|
| Clean (0 misses) | 1 | 4.89 | 4.92 |
| ≤ 1 miss | 14 | 16.32 | — |
| ≤ 2 misses | 35 | 35.77 | — |
| ≤ 3 misses | 52 | 62.93 | — |

| P(clean) bucket | Tickets | Mean legs | Clean | Expected (independent) | Expected (copula) | ≤ 1 miss | Expected ≤ 1 |
|---|---|---|---|---|---|---|---|
| 10% or more | 10 | 13 | 1 | 2.83 | 2.84 | 6 | 6.11 |
| 1–10% | 50 | 29 | 0 | 1.63 | 1.64 | 6 | 7.19 |
| 0.1–1% | 95 | 38 | 0 | 0.40 | 0.41 | 2 | 2.72 |
| Under 0.1% | 77 | 56 | 0 | 0.03 | 0.03 | 0 | 0.31 |

The Brier score for "ticket is clean" is 0.006856 with the independent probability and 0.006869 with the copula.

**Shortfall in clean tickets.** We saw 1 where 4.89 were expected. Under a Poisson model P(≤1) is 0.044, but tickets on one slate share legs, so the effective n is smaller and this is not significant.

The ≤1 and ≤2 miss counts match independence. The ≤3 shortfall (52 vs 62.9) comes from the long tickets.

Dependence modelling would move the expected number of clean tickets by 0.03 out of 4.9. That is the upper bound on the value of a SaberSim-style joint simulator for these tickets.

### 2.7 Dabble 16-leg slips (P7)

The panel is slips of 12 or more legs with a Dabble mid, Oct 21 – Dec 11: 38 slips, of which 24 have exactly 16 legs.

| Panel | Slips | Legs | Misses | Expected misses | VR | VR, date-centred | Same team | Same event, opposing team | Different event | Different event, date-centred | 16/16 | Expected | ≤1 miss | Expected | ≤2 misses | Expected |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 12+ legs | 38 | 593 | 235 | 198.5 | 2.13 | 0.18 | +0.13 | −0.06 | **+0.91** | −0.75 | 0 | 0.42 | 0 | 1.65 | 2 | 4.18 |
| Exactly 16 | 24 | 384 | 145 | 129.9 | 1.56 | 0.19 | +0.07 | −0.10 | +0.51 | −0.64 | 0 | 0.32 | 0 | 1.11 | 2 | 2.54 |

Excess misses by date (misses minus expected, per slip):

| Date | Slips | Excess per slip |
|---|---|---|
| Oct 29 | 3 | +6.1 |
| Oct 30 | 9 | +2.2 |
| Oct 28 | 1 | +2.4 |
| Nov 29 | 1 | +3.8 |
| Dec 3 | 1 | +3.1 |
| Dec 4 | 1 | +4.5 |
| 13 other dates | — | −3.2 to +1.3 |

Oct 29–30 carry 38.5 excess misses (18.3 + 20.2), more than the 36.5 total; the other 17 dates net −2.0. On Oct 29 two of the three "slips" are an ungrouped top-20 candidate list and an ambiguously delivered slip, per the CLA-466 cohort labels.

**Reading.** Legs on different games miss together because whole dates go bad. The Dabble mid was overconfident on those slates, especially late October. Games do not share scripts here: same-team pairs add only +0.13 and opposing-team pairs −0.06.

Centring on the date's residual removes the excess. The centred VR of 0.18 over-corrects, because each date has few slips and their own legs set the date mean. The truth lies between 0.18 and 2.13, and none of the excess is pair structure.

**Fix.** Dabble needs per-date calibration of the marginals, not pair or script modelling:
- The rolling calibration tracker (CLA-116) should shrink the slate toward the date's observed residual once early games settle.
- The CLA-393 rule (Dabble mid ≥ 0.965 hits about 95%) remains the accuracy lever.

**Discrepancy left open.** CLA-457's team-concentration table puts 58 misses against 36.9 expected on the 7 slips whose largest team had 3 legs. Those slips sit mostly on the bad late-October dates. The pair decomposition here gives the same-team term only +0.13, so this is a date effect, not a team-stacking effect, with 7 slips.

### 2.8 Combo multiplier efficiency against stacking (P8)

The regression is OLS of ln(filled multiple) − ln Π(1/ask) on ln Π(1/ask) and the share of legs that duplicate a player.

| Sample | Tickets | Stacked tickets | Slope on ln fair (SE) | Slope on duplicate share (SE) |
|---|---|---|---|---|
| All with a fill multiple | 32 | 9 | −0.141 (0.029) | −3.29 (0.80) |
| Without the D26LATE in-play tickets | 28 | 5 | −0.162 (0.027) | **+0.53 (1.55)** |

The four D26LATE_PROT tickets have duplicate shares of 6–24% and fill efficiencies of 0.18–0.57. CLA-396 already identified them as placed past the started-game BLOCK.

Pre-game, the maker does not visibly price same-player stacks beyond its usual length markup: −0.16 log-units per log-unit of fair multiple, which is the CLA-457 fill curve. With 5 stacked tickets this is unpowered. It is reported so nobody cites the −3.29.

---

## 3. Fixes, ranked by effect on winning each leg

| Rank | Fix | Evidence | Status |
|---|---|---|---|
| 1 | **S1 leg-probability rule** in every dependence, calibration and audit statistic: mid only when the book is TIGHT, WIDE_5_7C or WIDE_BID_BACKED; otherwise the ask. | §2.1: a raw mid turns VR 1.03 into 2.87 and manufactures a 16× cross-game "correlation" | Spec, for audit and post-mortem code; it does not change live pricing |
| 2 | Treat the *PROT-96c floor and the *PROT-only-YES rule as **the** controls for stacked legs. Together they remove the whole stacked-leg shortfall. | §2.3–2.5: 36/36 at 96c+; residual −1.5 pp, z −0.44; R0 rescues 23 vs 8.85 random | *PROT-only YES is live. **The 96c floor is not in `fast_parlay_placer.py` (c3203d137; CLA-467).** Wiring it is the highest-value fix here and needs Blaine's sign-off (research-only hold). |
| 3 | **D1 one-leg-per-player lint** (keep the highest-p leg) as a shadow tie-break. If a builder must choose, switch player rather than add a second leg on the same player. This matches the rung rule "switch players rather than a tighter rung". | §2.4 R7 − R6 = +2 rescued; §2.5 null after the rules | Shadow; promotion test in §5 |
| 4 | **No correlation credit** in leg ranking or ticket probability; keep the product of mids. | §2.2 Δ Brier −0.00011 ± 0.00030; §2.6 clean 4.92 vs 4.89 | Confirms current practice |
| 5 | **Do not adopt** booster game exclusivity (R4) or the anti-aligned game-leg veto (R5) on all-hit tickets. | §2.4: 0 rescued; dropped legs hit 85.1% / 87.4% at 85.1 / 86.3 mid | Closes the CLA-380 BX1 and CLA-451 GC1 leads for all-hit tickets |
| 6 | **Daily overdispersion monitor**: VR and its split on graded tickets with S1 probabilities; alert if VR > 1.5 on a clean-quote date, or if the same-player term exceeds +0.3. | §2.1: the same-player term is rising (+0.25 on Dec 26) | Shadow monitor |
| 7 | **Dabble:** calibrate per date, not per pair. Keep the 16 legs at mid ≥ 0.965. On a slate whose early games are already settling badly, shrink the remaining legs' probabilities toward that date's observed residual before finalising. | §2.7: the excess is a date effect; same-team +0.13 | Research; Blaine builds Dabble slips himself |

There is no rule here for right-tail breakouts or boosters beyond R4 and R5. Right-tail and tail-total leads (tail-total NO at 85c+; CLA-452) are independent single-game legs and are unaffected by this brief's findings.

---

## 4. Specification

### 4.1 Feature definitions

| Feature | Definition |
|---|---|
| `p_leg` | S1 rule. `qc = quote_class(ask, bid)` with CLA-453 thresholds: NO_BID if the bid is missing or 0; OUT_OF_BAND if the ask is under 0.7999 or over 0.9801; EMPTY_BOOK if the bid is under 0.2999; WIDE_BID_BACKED at 8c+ width; WIDE_5_7C at 5–7c; otherwise TIGHT. `p_leg = (ask+bid)/2` if qc is TIGHT, WIDE_5_7C or WIDE_BID_BACKED; otherwise the ask, then `cal_p`, then `p_engine`. |
| `unit` | `<game token>|<player code>` for player props, `<game token>|spread`, `|game_total`, `|team_total` or `|moneyline` for game legs (the CLA-206 unit key) |
| `dir` | +1 for PROT_FLOOR_YES or STD_PROP_YES; −1 for PROP_CEILING_NO; 0 for game legs |
| `stack(u)` | Number of legs on the ticket in player unit u |
| `D1_PLAYER_DUP` | Every leg in a unit with stack ≥ 2 except the one with the highest `p_leg` |
| `D2_MIXED_DIR` | The YES legs of a unit that contains both dir +1 and dir −1 |
| `D3_PROT_LT96_IN_STACK` | A *PROT YES leg in a stacked unit with ask under 0.96 (already illegal live) |
| `D4_UNPROT_YES_IN_STACK` | An unprotected YES leg in a stacked unit (already illegal live) |
| `p_clean_indep` | Π p_leg |
| `p_clean_copula` | p_clean_indep × Π over stacked units of [copula(units, ρ = 0.15) / Π p_leg]. Shadow only. |
| `VR`, `c_unit`, `c_same_game_other`, `c_cross_game` | P1 decomposition over the graded tickets of a date (README P1) |

### 4.2 Pseudocode

```
for ticket in candidate_tickets:                 # pre-bet, shadow
    for leg in ticket.legs:
        leg.p = S1(leg.ask, leg.bid, leg.cal_p, leg.p_engine)
    lint = ticket_dependence_lint(ticket.legs)   # D1..D4
    if lint.D3 or lint.D4: report "existing rule violated" (the live gate already blocks)
    if lint.D1: report "switch player" suggestion; do NOT drop automatically
    write shadow row (4.3)

nightly, for graded slate d (only dates Blaine has unsealed):
    od = overdispersion(graded tickets on d, p = S1)
    alert if od.VR > 1.5 or od.c_unit > 0.30
    append the D1 legs' outcomes to the forward ledger for the promotion test (§5)
```

The prototype is `CLA-471_scripts/cla471_dependence_shadow.py`, **unexecuted**. Its normal-CDF constants, bisection and 41-node grid copy the jq B1 stage, and its overdispersion function copies P1. Before any use, run it against `t471.jsonl` and check P1's golden values: VR 1.027, unit term +0.083.

### 4.3 Shadow output schema (`cla471_dependence_shadow_v1`, one JSONL row per ticket)

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla471_dependence_shadow_v1` |
| `ticket_id` | string | Placer label or the mve `S2026…` id |
| `slate_date` | string | YYYY-MM-DD (PT) |
| `n_legs` | int | Number of legs |
| `n_units_stacked` | int | Player units with 2 or more legs |
| `p_clean_indep` | float or null | Π p_leg (null if any leg has no probability) |
| `p_clean_copula` | float or null | Copula version (ρ = 0.15), never used for ranking |
| `copula_lift` | float or null | Copula ÷ independent |
| `flags` | object | `{D1_PLAYER_DUP: [ticker:side], D2_MIXED_DIR: […], D3_…: […], D4_…: […]}` |
| `n_flag_D1` | int | Count of D1 legs |
| `action` | string | Always `SHADOW_ONLY` |

Nightly monitor row (`cla471_overdispersion_v1`): `slate_date`, `tickets`, `VR`, `c_unit`, `c_same_game_other`, `c_cross_game`, `share_p_from_mid`, `alert` (bool).

---

## 5. Promotion criteria

Nothing here is promoted. Each item below would need Blaine's sign-off, with the Dec 27+ holdout opened only on his instruction.

**D1 one-leg-per-player** (as an automatic drop or switch):
- All of the following must hold on forward graded tickets (dates after the sealed holdout is released), with *PROT under 96c and unprotected YES already excluded:
  - At least 300 unique D1 legs over at least 60 games.
  - The D1 legs hit at least 3 pp below their mid, with game-clustered t ≤ −3.0.
  - Tickets rescued by D1 exceed the hypergeometric random-drop control by 3 or more, with one-sided binomial p < 0.01.
  - The legs D1 drops do not hit above their mid in any sport with 50 or more legs (passed-winner check).
- Today's in-sample values fail every one of these: 186 legs, −1.5 pp, t −0.44. R7 − R6 gives 2 rescues against +1.04 for the random control.

**Copula probability for ranking or ticket P(clean):**
- Forward block Brier improves by at least 0.001, with t ≥ 3.0 and at least 500 test blocks.
- The lift-bucket slope is positive: blocks with lift ≥ 1.10 hit above the product of mids.
- Today: Δ −0.00011 ± 0.00030, and no bucket reaches 1.10.

**R4 or R5 vetoes** would need the dropped legs to hit at least 3 pp under their mid with t ≤ −3.0 on all-hit tickets. Today they hit 0.0 and +1.1 pp above their mid.

**Overdispersion monitor:** shadow from day one; no promotion is needed because it never acts.

The multiple-testing ledger holds 15 tests in this brief (`multiple_testing_ledger.jsonl`). Counting the earlier joint-model tests (CLA-104 overlay, CLA-282 four-factor model, CLA-380 overlay), the simulation-and-correlation family has 18 or more tests and no promotion.

---

## 6. EE² extrapolation (brief)

- **Horizontal.**
  - The finding (dependence ≈ 0 except same-player; marginals decide tickets) holds for NBA, NHL and NFL, the sports with stacks.
  - MLB has no legs in the panel (off-season). NCAAF has 13 legs. NCAAB is out of live scope. None of the three can be tested for stacks.
  - First-quarter and first-half markets were not on these tickets.
- **Vertical.**
  - Data layer: the S1 quote rule.
  - Calibration: per-date shrink for Dabble.
  - Ticket construction: D1 tie-break.
  - Audit: overdispersion monitor.
- **Mirror.**
  - The inverse of "stacks fail" is "solo legs win": solo NO ceilings ran +1.6 pp (z 1.8) and solo YES −1.6.
  - The builder's best leg in each unit is the one to keep.
- **Book reaction.**
  - The RFQ maker's flat same-game charge (CLA-104: 5.7% ≈ ρ 0.32–0.51) is larger than the dependence we measure across players (≈ 0).
  - Pre-game it shows no extra charge for same-player stacks (§2.8).
  - So the maker over-charges same-game, different-player structure. We cannot capture that without a lower-markup venue; noted for the RFQ lane, not actionable now.
- **Automation.** Section 4.2's nightly monitor feeds the forward ledger for §5 with no Grok use.

---

## 7. Limitations

- **In-sample counterfactuals.** Rescue counts use realised outcomes on the same 277 tickets the rules were read from. The random-drop control and the passed-winner columns are the guard.
- **Overlapping tickets.** Tickets on one slate share legs, so ticket-level counts (clean, ≤ k misses) are not independent; treat their z-values as optimistic.
- **Missing probabilities.** 45 untracked or manual tickets have no quote, so the probability passes use 232 tickets. Structural counterfactuals use all 277.
- **R5 approximation.** R5 drops every game leg in a flagged block rather than only the anti-aligned one, which biases it toward more drops. It still rescued nothing.
- **Small Dabble panel.** The Dabble sample is 38 slips with mixed cohorts (delivered, candidate and ambiguous; CLA-466). Exact 16-leg slips number 24.
- **Fill efficiency** uses 32 tickets with a recorded fill multiple; only 5 pre-game tickets had stacks.
- **Python port.** The port is unexecuted; the jq programs are the reference.
- **Reconciling with sibling briefs.**
  - CLA-467 reports a joint-miss lift of 2.37 for same-player pairs, and CLA-457 reports ρ 0.32. Both agree with the positive same-unit term here (+0.083 of VR).
  - Positive dependence between legs on one player raises P(all hit) for a fixed set of marginals. It costs a ticket only through those legs' own marginals (§2.3) or on tickets that allow a miss.
  - The leak those briefs flag is therefore real as a pattern of misses, but it is already explained by the *PROT-under-96c and unprotected-YES legs inside the stacks.
