# CLA-380 — Leg-Selection Rules: C. Simulation & Correlation

**Worker:** Claude Architect, Worker 7 · **Written:** 2026-12-27, from 8:48 PM PT · **Status:** research, spec and shadow prototype only. No bet, RFQ, production edit, daemon restart, commit or push. No SQLite database or `-wal`/`-shm` file was opened. Results for games on or after December 27, 2026 were not opened.

**Scope:** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. Measurements cover the sports that appear in placed tickets and the tracked panel: NBA, NHL and NFL, plus NCAAB and NCAAF as clean-block rows only. NCAAB stays excluded from live Kalshi tickets under the standing order. Protected Picks stays on for every ticket, and every YES player prop must be a `*PROT` market. Dabble slips are exactly 16 legs. When the safer rung on a player is at its cap, switch to another player.

Reference input: `research/discovery/external_models_gap_audit_2026-12-23.md`, section C. It names one remaining gap: SaberSim-style joint player distributions conditioned on game script, for same-game parlay and combo correlation. CLA-282 built and rejected that model. This brief turns what the correlation work has measured into selection rules, and adds five new measurements, all anchored on the **mid** rather than the ask.

---

## 1. Summary for Blaine

**Main point:** correlation does not change whether any single leg wins. On an all-or-nothing ticket, **positive** dependence between correctly priced legs *raises* the chance that every leg hits, and **negative** dependence lowers it. So the rules below do three things:

- **Veto** negatively correlated (anti-aligned) leg pairs.
- **Do not stack** positively correlated legs on the same player. This is not because the correlation hurts. Stacked legs miss their own prices, and the maker's same-game haircut costs more than the correlation pays back.
- **Treat everything else as independent.** That covers other players in the same NBA game and every pair of legs from different games.

What the new measurements show (all games December 26 or earlier):

1. **Anti-aligned pairs cost win probability.** Examples are a player YES leg next to a spread or moneyline leg that points the other way, or YES and NO on the same player. Mid-centered same-player mixed-direction correlation is **−0.051 ± 0.013** in NBA (9,559 pairs, 117 games), and **−0.126 ± 0.017** on the same ladder. Placed player legs paired against an opposing spread or moneyline leg: **−0.089 ± 0.043** (NBA), **−0.195 ± 0.062** (NHL), **−0.142 ± 0.087** (NFL). Ticket-game blocks containing any anti-aligned pair hit **33.2% against 39.2%** at the product of asks (−6.0 ± 3.3 pp, 346 blocks, 104 games). Clean blocks hit **59.8% against 59.8%**.
2. **Same-player stacks are the worst blocks, although their dependence is positive.** Blocks with two or more same-direction legs on one player hit **30.5% against 38.1%** (−7.6 ± 4.1 pp, 210 blocks, 87 games). Against the mid, stacked placed player legs hit **4.7 and 11.2 points below** solo legs on the same tickets: NBA NO 84.9% at mid 86.9%, against solo 89.8% at 87.1%; NBA YES 72.7% at mid 84.5% (55 legs, 11 games), against solo 86.3% at 87.0%.
3. **Other NBA players in the same game are independent at the mid.** Teammates and opponents fall inside ±0.016 in all six direction cells, about 337,000 pairs. Correlation that is real and stable at the mid: same player, other stat (YES+YES **+0.169 ± 0.035**, NO+NO **+0.110 ± 0.019**); same ladder (NO+NO **+0.66**); NHL teammates NO+NO (**+0.130 ± 0.031**).
4. **A correlation overlay does not help rank or price legs.** A walk-forward overlay at the mid (ρ from earlier dates only, tested December 10–26) changes pair-joint Brier only in the fourth or fifth decimal. No cell with more than 60 pairs reaches |z| ≥ 2, and the one NHL ladder cell got worse (z −2.2, 27 pairs). This agrees with CLA-104 and CLA-282: use correlation only for **vetoes and audits**, not for ranking.
5. **Overlap between tickets in a wave does not change the chance that some ticket wins at 100x and above.** With 30 tickets at 100x and a 92c leg shared by every ticket, P(at least one win) goes from 19.00% to 18.84%. At 5x it goes from 99.5% to 91.7%. On real slates, wins do not cluster by date (dispersion **0.93**; 20 wins against 29.8 expected from asks, over 452 ticket-dates). Caps on shared legs across tickets are therefore a **model-risk** control at long rungs, and a win-probability control only at short ones.
6. **Dabble 16.** At fixed leg accuracy, the measured slip-level variance ratio of 1.58 (CLA-192, 54 slips) raises P(16/16) from 0.566 to 0.641 at 96.5% legs. It also nearly triples P(13 or fewer hits), from 1.7% to 4.6%. Pick for leg accuracy and keep the independence caps. Never stack to push P(16/16) up.

Nothing here is promoted. Section 9 lists four candidate rules and their promotion tests on December 27+ data once the holdout is opened.

---

## 2. Data and what is new

| Source | Rows | Used for |
|---|---:|---|
| `CLA-356_scripts/asof_slim.jsonl` (CLA-306 v2 as-of replay) | 18,607 tracked NBA/NHL prop legs, Dec 3–26, with own mid, ask, bid, outcome | Mid-anchored pair correlations (P2), walk-forward overlay (P9) |
| `CLA-282_scripts/legs_keys.jsonl` | 14,598 placed ticket-leg rows, 413 tickets, Oct 21 – Dec 26 | Stack test (P3), wave dispersion (P8) |
| `CLA-282_scripts/b_pairs.jsonl` | Placed same-game pairs with orientation | Player × game-leg signed correlation (P6) |
| `CLA-282_scripts/a_blocks.jsonl` | 4,273 ticket-game blocks | Anti-aligned and stack block tests (P7) |

Only 3,730 of 14,598 placed ticket-leg rows (26%) join to a tracked mid: 3,019 NBA, 711 NHL. NFL legs, game-level legs and pre-December legs have no mid on disk, so their tests use the ask. Every program body is in `CLA-380_scripts/README.md`. `python3` was refused in this runner, so all passes ran as inline `jq`.

**What is new compared with earlier briefs:**

- CLA-087, CLA-104, CLA-282 and CLA-362 measured dependence with residuals taken **against the ask**. Here residuals are taken against the mid (P2, P3, P9).
- Splitting by **direction alignment** (aligned or anti-aligned) for player × spread, player × total and same-player mixed pairs (P6, P7).
- The **stack-versus-solo** comparison at the mid (P3). CLA-282 recorded the ask-based version (−3.8 pp) as lead CLA-282-H1.
- The **wave-overlap** algebra (P11) with the realised slate dispersion (P8).
- The **Dabble miss-count** table under measured over-dispersion (P10).

Earlier measurements reused without re-deriving: cross-game correlation **0.000** (CLA-087, 7,675 legs); same-entity residual correlation **0.166**, and same-entity double misses **3.8×** independence (CLA-362); NBA different-player legs independent and pace not a common factor (CLA-348); the four-factor game-script copula losing to the product of asks (CLA-282); P(win) = R/M with multiplier efficiency κ = ln(ask)/ln(p) (CLA-356); misses ≈ ln M (CLA-357); `*PROT` YES under 96c failing forward (CLA-359, CLA-369); the maker's flat same-game charge of about 5.7% (GB-145); NHL NO Over 9.5 prior of 0.925 (CLA-364).

---

## 3. Theory the rules rest on

For two binary legs with true probabilities p₁ and p₂ and outcome (phi) correlation r:

```
P(both) = p1·p2 + r·sqrt(p1(1−p1)·p2(1−p2))
```

For a ticket of n legs, to first order in the pairwise r:

```
ln P(all) ≈ Σ ln p_i + Σ_{i<j} r_ij · sqrt(v_i v_j)/(p_i p_j),  v = p(1−p)
```

- **r > 0** (aligned): P(all) is above the product. A double miss still loses the ticket only once, so CLA-362's "3.8× double misses" means misses cluster on fewer tickets. That is not a loss of win probability.
- **r < 0** (anti-aligned): P(all) is below the product. This is the only case in which correlation *by itself* costs a combo.
- Between games r = 0 (CLA-087), so a ticket is the product of independent game blocks.

**Why aligned stacks are still vetoed:**

1. **The marginal cost is large.** Stacked legs hit 2–12 points under their own mid (P3) and 3.8 points under ask (CLA-282). That is a selection effect: the builder reaches for a second leg on a player whose first leg is already the most aggressively priced.
2. **The pricing cost is larger than the gain.** The best measured aligned pair, NBA same-player YES+YES (r = 0.169) at 97c and 96c, adds **+0.6%** to the joint (worked example 7.1). The RFQ maker removes about **5.7%** for any same-game structure (GB-145). CLA-356 measured the net at +0.4% gain against a 4–8% haircut.
3. **The ladder rule already forbids it.** Same-ladder legs are one entity; one rung per entity is standing practice (CLA-362).

---

## 4. Measurements

### 4.1 Mid-centered same-game pair correlation, tracked legs (P2)

Mid between 0.80 and 0.99. Residual = outcome − mid − cell mean, where the cell is sport × class × side. Phi scale, game-clustered SE. Halves split at December 15.

| Sport | Relation | Direction | Pairs | Games | r | SE | H1 | H2 |
|---|---|---|---:|---:|---:|---:|---:|---:|
| NBA | same ladder | NO+NO | 1,120 | 117 | **+0.660** | 0.081 | 0.829 | 0.524 |
| NBA | same ladder | YES+YES | 109 | 63 | +0.544 | 0.278 | 0.635 | 0.475 |
| NBA | same ladder | mixed | 3,322 | 117 | **−0.126** | 0.017 | −0.151 | −0.108 |
| NBA | same player, other stat | YES+YES | 2,683 | 117 | **+0.169** | 0.035 | 0.154 | 0.180 |
| NBA | same player, other stat | NO+NO | 9,789 | 117 | **+0.110** | 0.019 | 0.119 | 0.103 |
| NBA | same player, other stat | mixed | 9,559 | 117 | **−0.051** | 0.013 | −0.049 | −0.052 |
| NBA | teammates | YES+YES | 16,025 | 117 | +0.014 | 0.011 | 0.016 | 0.011 |
| NBA | teammates | NO+NO | 72,291 | 117 | +0.010 | 0.011 | 0.023 | −0.001 |
| NBA | teammates | mixed | 68,035 | 117 | −0.001 | 0.007 | −0.012 | 0.007 |
| NBA | opponents | YES+YES | 19,246 | 117 | −0.016 | 0.010 | −0.021 | −0.012 |
| NBA | opponents | NO+NO | 82,193 | 117 | −0.008 | 0.006 | −0.020 | 0.003 |
| NBA | opponents | mixed | 79,394 | 117 | +0.005 | 0.006 | 0.013 | −0.001 |
| NHL | teammates | NO+NO | 4,068 | 106 | **+0.130** | 0.031 | 0.144 | 0.096 |
| NHL | opponents | NO+NO | 5,818 | 106 | −0.011 | 0.017 | −0.013 | −0.006 |
| NHL | ladder | NO+NO | 32 | 23 | +0.51 | 0.50 | — | — |

Cells with under 150 pairs are omitted. The tracked panel has almost no NHL YES pairs, so NHL YES-floor dependence is **not measured** here.

**Reading:**

- Every effect larger than its SE in both halves involves the **same player** or **NHL teammates**. Every NBA cross-player cell is zero to two decimals.
- The direction of the same-player effect is fixed: aligned positive, mixed negative.
- Signs and sizes agree with the ask-based estimates in CLA-104 and CLA-362 (same player 0.49 tetrachoric ≈ 0.15 phi at these prices; NHL teammates +0.15).

### 4.2 Player legs against same-game spread, moneyline and totals, placed legs (P6)

Placed ticket legs; residuals against the ask, centered within cell. `aligned` means the player leg and the game leg point the same way. Example: home player YES with home spread YES; player YES with game total YES. **The outcome correlation of an anti pair is the negative of the signed value.**

| Sport | Pair | Alignment | Pairs | Games | Outcome r | SE |
|---|---|---|---:|---:|---:|---:|
| NBA | player × spread/ML | aligned | 3,012 | 75 | **+0.118** | 0.056 |
| NBA | player × spread/ML | anti | 2,937 | 71 | **−0.089** | 0.043 |
| NHL | player × spread/ML | aligned | 332 | 41 | **+0.182** | 0.073 |
| NHL | player × spread/ML | anti | 371 | 41 | **−0.195** | 0.062 |
| NFL | player × spread/ML | aligned | 630 | 21 | +0.108 | 0.056 |
| NFL | player × spread/ML | anti | 534 | 21 | −0.142 | 0.087 |
| NBA | player × game total | aligned | 2,796 | 71 | −0.038 | 0.019 |
| NBA | player × game total | anti | 3,039 | 59 | −0.032 | 0.031 |
| NHL | player × game total | aligned | 579 | 37 | +0.026 | 0.030 |
| NHL | player × game total | anti | 274 | 17 | −0.106 | 0.104 |
| NFL | player × game total | both | 646 | 10 | ≈ 0 | ≤ 0.014 |
| NBA | player × team total | both | 2,575 | 35–63 | 0.00 to +0.03 | 0.034 |

**Reading:**

- Player legs move with their team's margin in all three sports, in both directions. The anti-aligned cost is significant in NHL (z ≈ 3.1) and NBA (z ≈ 2.1).
- The game total is **not** a common factor for NBA player legs. This confirms CLA-282 (0.003) and CLA-348.
- For NHL player × game total anti pairs (a player YES floor beside a game-total NO), the point estimate is −0.106 but on only 17 games. That is the booster case (section 5.3), so it is treated as a veto on prior grounds, flagged as not yet measured.

### 4.3 Ticket-game blocks: anti-aligned and stacked against clean (P7)

Blocks with two or more atoms. `pc` = product of the block's asks (same-ladder YES rungs collapsed to the tightest). "Anti" = the block holds an anti-aligned player × spread/ML pair, an anti-aligned player × game-total pair, or YES and NO on one player. "Stack" = two or more same-direction legs on one player, with no anti pair. Halves split at December 11 (the CLA-282 split).

| Block class | Half | Blocks | Games | Hit | Product of asks | Hit − product | SE |
|---|---|---:|---:|---:|---:|---:|---:|
| clean | all | 2,065 | 510 | 0.598 | 0.598 | **0.000** | 0.018 |
| clean | H1 | 1,298 | 378 | 0.620 | 0.601 | +0.020 | 0.021 |
| clean | H2 | 767 | 132 | 0.561 | 0.595 | −0.034 | 0.034 |
| anti | all | 346 | 104 | 0.332 | 0.392 | **−0.060** | 0.033 |
| anti | H1 | 96 | 50 | 0.385 | 0.353 | +0.033 | 0.059 |
| anti | H2 | 250 | 54 | 0.312 | 0.407 | **−0.095** | 0.038 |
| stack (aligned) | all | 210 | 87 | 0.305 | 0.381 | **−0.076** | 0.041 |
| stack (aligned) | H1 | 80 | 49 | 0.313 | 0.294 | +0.018 | 0.056 |
| stack (aligned) | H2 | 130 | 38 | 0.300 | 0.434 | **−0.134** | 0.053 |

By sport and flag (n ≥ 15):

| Cell | Blocks | Games | Hit | Product | Δ | SE |
|---|---:|---:|---:|---:|---:|---:|
| NBA clean | 978 | 207 | 0.574 | 0.564 | +0.009 | 0.025 |
| NBA stack only | 188 | 81 | 0.314 | 0.378 | −0.065 | 0.044 |
| NBA player × spread anti only | 62 | 32 | 0.452 | 0.473 | −0.021 | 0.071 |
| NBA player × total anti only | 34 | 24 | 0.529 | 0.617 | −0.088 | 0.081 |
| NBA player × spread anti **and** player × total anti | 44 | 17 | 0.159 | 0.384 | **−0.225** | 0.052 |
| NHL clean | 559 | 132 | 0.646 | 0.595 | +0.051 | 0.040 |
| NHL player × spread anti | 40 | 21 | 0.475 | 0.428 | +0.047 | 0.108 |
| NFL clean | 267 | 58 | 0.479 | 0.563 | −0.083 | 0.042 |
| NCAAB clean (research only) | 236 | 91 | 0.703 | 0.765 | −0.061 | 0.059 |

**Reading:**

- Both flagged classes fall short **only in H2** (December 11–26). In H1 both are at or slightly above the product, within error. Two halves pointing different ways are not a walk-forward pass.
- The anti veto has the sign theory predicts and a consistent pair-level estimate (4.1–4.2). The stack veto is better explained by stacked legs' marginals (4.4) than by correlation.
- The worst cell, NBA blocks that are anti on both spread and total (−22.5 pp, 17 games), comes from a builder that mixed spread NO legs, game-total legs and player YES floors in one game. That pattern should not reach a ticket under any rule set.
- NFL and NCAAB clean blocks also fall short of the product. That is overpricing of the legs themselves, not correlation; see CLA-358 by sport.

### 4.4 Stacked against solo placed player legs at the mid (P3)

Unique leg-sides with a tracked mid. "Stack" = the leg ever sat on a ticket beside another leg on the same player in the same game.

| Sport, side | Class | Legs | Games | Hit | Mid | Ask | Hit − mid (SE) | Hit − ask (SE) | Brier vs mid |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA NO | solo | 1,076 | 92 | 0.898 | 0.871 | 0.883 | +0.027 (0.010) | +0.014 (0.010) | 0.0896 |
| NBA NO | stack | 146 | 19 | 0.849 | 0.869 | 0.893 | −0.020 (0.040) | −0.043 (0.041) | 0.1301 |
| NBA YES | solo | 476 | 76 | 0.863 | 0.870 | 0.880 | −0.006 (0.017) | −0.017 (0.018) | 0.1152 |
| NBA YES | stack | 55 | 11 | 0.727 | 0.845 | 0.859 | −0.118 (0.078) | −0.131 (0.077) | 0.1959 |
| NHL NO | solo | 370 | 51 | 0.841 | 0.826 | 0.835 | +0.015 (0.027) | +0.006 (0.027) | 0.1258 |

The stack-minus-solo gap at the mid is **−4.7 pp** (NBA NO) and **−11.2 pp** (NBA YES). Neither is significant on its own: 19 and 11 games. Both agree in sign with CLA-282-H1 (−3.8 ± 1.6 pp against ask, 855 legs). The NO rows describe Blaine-requested or older NO legs; standing orders bar player NO ceiling traps.

### 4.5 Walk-forward correlation overlay at the mid (P9)

Pair joint forecast `q1 = p_i p_j + ρ̂·sqrt(v_i v_j)`, clipped to [0, min(p_i, p_j)]. ρ̂ is estimated from strictly earlier dates and shrunk by G/(G+10). Compared with `q0 = p_i p_j`. Test window December 10–26; 30,760 pairs.

| Cell | Test pairs | Games | Joint rate | q0 | q1 | Brier q0 | Brier q1 | z (gain) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA ladder mixed | 2,755 | 97 | 0.743 | 0.764 | 0.753 | 0.18980 | 0.18956 | 0.97 |
| NBA ladder NO+NO | 895 | 97 | 0.819 | 0.800 | 0.840 | 0.14674 | 0.14718 | −0.33 |
| NBA ladder YES+YES | 97 | 55 | 0.763 | 0.794 | 0.830 | 0.19618 | 0.19614 | 0.01 |
| NBA same player mixed | 7,899 | 97 | 0.762 | 0.774 | 0.771 | 0.17909 | 0.17905 | 0.59 |
| NBA same player NO+NO | 7,913 | 97 | 0.800 | 0.789 | 0.798 | 0.15637 | 0.15623 | 0.81 |
| NBA same player YES+YES | 2,272 | 97 | 0.775 | 0.770 | 0.783 | 0.17317 | 0.17315 | 0.06 |
| NHL teammates NO+NO | 2,286 | 55 | 0.821 | 0.779 | 0.791 | 0.15113 | 0.14998 | 1.81 |
| NHL ladder NO+NO | 27 | 19 | 0.704 | 0.835 | 0.871 | 0.23657 | 0.25241 | −2.17 |

**Reading:**

- The overlay moves joint forecasts in the right direction in six of the eight cells, but the Brier gain is negligible. Correlation carries little information about **which** pair hits.
- The mixed cells show the anti-aligned cost directly at the mid. Mixed-ladder pairs hit jointly **2.1 pp** under independence and same-player mixed pairs **1.2 pp** under.
- Verdict: the **overlay is rejected for ranking and pricing**, in line with CLA-104 and CLA-282. The ρ table is kept for vetoes and the pre-bet audit only.

### 4.6 Waves: shared legs across tickets (P8, P11)

On real slates (47 dates, 452 ticket-dates), wins were 20 against 29.82 expected from asks. Slate-level dispersion of wins is **D = 0.93**, so wins show no clustering by date beyond what single tickets imply. 14 dates had at least one win against 18.0 expected under independence at asks; the shortfall is the same overpricing of asks, not overlap. On the last slates one leg sat on up to 14 of 30 tickets (December 25) and 13 of 34 (December 26).

P(at least one win) for a wave of K tickets. Per-ticket P = R/M, with R the CLA-356/362 median credit:

| Rung | P per ticket | K | Independent | One leg (q) on all K | One leg on K/3 |
|---|---:|---:|---:|---:|---:|
| 5x | 0.160 | 10 | 0.825 | 0.784 (q 0.92) | 0.823 |
| 5x | 0.160 | 30 | 0.995 | 0.917 (q 0.92) | 0.993 |
| 100x | 0.0070 | 30 | 0.1900 | 0.1884 (q 0.92) | 0.1899 |
| 250x | 0.0024 | 30 | 0.0695 | 0.0693 | 0.0695 |
| 500x | 0.0009 | 30 | 0.0278 | 0.0278 | 0.0278 |
| 1000x | 0.0005 | 30 | 0.0143 | 0.0143 | 0.0143 |

At 100x and above, sharing even one leg across every ticket leaves P(any win) unchanged to the third decimal. Expected wins are unchanged at every rung, because expectation is linear. What overlap **does** do at long rungs is copy one leg's **model error** onto every ticket. If that leg's mid is 5 points too high, every ticket's true P falls by 5% together. That is a diversification argument, not a win-probability one.

### 4.7 Dabble 16: miss-count distribution under over-dispersion (P10)

Exchangeable beta-binomial with the mean leg accuracy p and intra-slip correlation ρ. Variance ratio VR = 1 + 15ρ. CLA-192 measured VR = 1.58 on 54 graded 16-leg slips (ρ ≈ 0.039).

| Leg p | VR | P(16/16) | P(15/16) | P(≥15) | P(≤13) |
|---:|---:|---:|---:|---:|---:|
| 0.965 | 1.00 | 0.566 | 0.328 | 0.894 | 0.017 |
| 0.965 | 1.30 | 0.609 | 0.268 | 0.877 | 0.034 |
| 0.965 | 1.58 | 0.641 | 0.229 | 0.869 | 0.046 |
| 0.965 | 1.90 | 0.670 | 0.195 | 0.866 | 0.057 |
| 0.950 | 1.00 | 0.440 | 0.370 | 0.811 | 0.043 |
| 0.950 | 1.58 | 0.527 | 0.271 | 0.798 | 0.080 |
| 0.930 | 1.00 | 0.313 | 0.377 | 0.690 | 0.097 |
| 0.930 | 1.58 | 0.405 | 0.296 | 0.701 | 0.136 |

**Reading:**

- Dependence moves probability from 15/16 to both 16/16 and the left tail.
- If a slip pays only on 16/16, positive dependence helps at fixed accuracy. Any payout that rewards 15/16 loses about a third of that tier at VR 1.58.
- Accuracy matters far more than either effect. Going from 0.95 to 0.965 per leg adds 12.6 points to P(16/16) under independence, more than any plausible dependence.
- Dabble's payout conventions were mixed in the settlement audit (CLA-112). The rules therefore keep slips near independence and spend selection effort on accuracy.
- Prior Dabble dependence (CLA-362): same player **0.384**; NHL opponents in one game **0.144** (lead). CLA-356's D1 replay (top 16 by p, one per player, at most two per game) went 7 of 12 slips 16/16 against 6.86 expected, with legs at 96.9% against p 96.5%.

---

## 5. Rules

The rules are numbered for the shadow lint (section 7) and the ledger (section 9). Every threshold applies to the **mid** (`p_mid = (bid + ask)/2` from the as-of quote, width ≤ 5c) unless stated otherwise. Admission rules from CLA-356, CLA-361, CLA-363 and CLA-369 still apply first: ask 85–98.5c, width ≤ 5c, `*PROT` YES at 96c or higher, no NCAAB legs on live tickets, no player NO ceiling traps.

### 5.1 Dependence classes (every same-game pair is assigned one)

| Class | Definition | Measured r (phi) | Rule |
|---|---|---|---|
| **I — independent** | Different games; different players in one NBA game; NHL opponents' NO legs; player × game total (NBA, NFL); player × team total (NBA) | \|r\| ≤ 0.04 | No restriction beyond the share caps in 5.4 |
| **D+ — aligned dependent** | Player leg × own-direction spread/ML; NHL teammates in the same direction; same player, other stat, same direction | +0.11 to +0.18 | Allowed across players; **not** on the same player (C2); counts toward the game share cap |
| **D− — anti-aligned** | Same player in opposite directions; player leg × spread/ML pointing the other way; NHL player YES floor × game-total NO in the same game; any leg against a booster's direction | −0.05 to −0.20 | **Veto (C1)** |
| **L — same entity** | Same player and stat family (a ladder), or the same game market across rungs | +0.54 to +0.66 aligned, −0.13 mixed | **One leg per entity (C3)**; if the safer rung is capped, switch player |

**Orientation:**

- `dir` = +1 for YES and −1 for NO.
- `side` = +1 if the leg's team is home and −1 if away; game legs on a total use side 0.
- A player × spread/ML pair is aligned when `dir_p · side_p · dir_g · side_g > 0`.
- A player × total pair is aligned when `dir_p · dir_g > 0`. Total YES means over; a player YES floor beside a total NO (under) is anti.

### 5.2 Kalshi combo rules (every rung)

- **C1, anti-aligned veto.** A ticket may not contain any D− pair. If one appears, drop in this order:
  1. The game-level leg (spread, moneyline, total or booster), so that the protected floor stays (PF3, BX1).
  2. If both legs are player legs, the one with the lower κ.
  - Exception: legs Blaine requests directly (`owner_requested_*` in receipts). Log them, do not block them (CLA-348).
- **C2, one leg per player per ticket.** This applies across stat families, even though aligned same-player dependence is positive. Reason: the marginal and pricing costs in section 3. If the player's safest rung is already used on two other tickets in the wave (the C6 cap), **switch to a different player**; never drop to a tighter rung on the same player.
- **C3, one leg per entity.** Restates the ladder rule. Never put a YES rung and a NO rung of one ladder on one ticket (that is a band, and also D−).
- **C4, game share cap.** Legs from one game ≤ max(3, ⌈0.25·n_legs⌉), the CLA-348 share form. Real 100x–1000x tickets carry 40–130 legs, so per-game counts cannot be small. Class I pairs inside a game cost nothing; this cap limits the D+ pairs and model risk.
- **C5, NHL team cap.** At most 3 legs on the same NHL team on one ticket, all in the same direction. Teammates' NO legs correlate +0.13. YES-floor teammate dependence is unmeasured; assume it is at least as large.
- **C6, wave exposure.** Within one wave (one `--label`):
  - At **100x and above**, any single leg may appear on at most **50%** of the wave's tickets and **50%** of the wave's dollars. This is the model-risk cap; win probability is unaffected (4.6).
  - At **10x and below**, the cap is **1/3** of tickets. There, overlap does lower P(any win).
  - Vary players across tickets, as the standing order already says.
- **C7, no correlation credit in ranking.** Rank and admit legs on mid and κ only. Never raise a leg's probability, or a ticket's estimated P, because of positive dependence. The overlay failed walk-forward (4.5), and the maker charges more than the gain.
- **C8, independence of boosters.** See 5.3.

### 5.3 Rules by component

**Protected star floors (`*PROT` YES):**

- PF1. Admit at mid ≥ 0.96 on the protected quote. The CLA-359 and CLA-369 veto under 96c stands.
- PF2. One star floor per player per ticket (C2). Two stars from the same NBA team in one game are class I and may share a ticket.
- PF3. A star floor may not share a ticket with a spread or ML leg **against** its team (C1). The NBA, NHL and NFL anti-aligned spread costs are measured in 4.2.
- PF4. In NHL, a star YES floor (points, goals, assists, SOG) may not share a ticket with a game-total NO booster from the **same** game (D−, booster exclusivity BX1).

**Right-tail breakout legs** (high-rung YES on volume stats, below the 85% band; used only where Blaine asks for them):

- RT1. A breakout is the same entity as that player's floor. Never place both on one ticket (C3); the breakout replaces the floor.
- RT2. A breakout is anti-aligned with an under booster in the same game, so never combine them (C1).
- RT3. A breakout counts as a D+ leg with that team's spread/ML leg. Allowed, but within C4.

**Independent extreme tail-total and spread boosters** (for example NHL NO Over 9.5 goals, NBA/NCAAF NO Over close + 20, alt-spread NO on a large underdog cover):

- BX1, **booster game exclusivity.** A booster's game may contribute **no other leg pointing against the booster**. For an under (total NO) booster that means no player YES floors, no team-total YES and no over legs from that game. For an alt-spread booster it means no player YES floor on the team the booster bets against. In practice: take boosters from games with no other legs on the ticket.
- BX2. One booster per game. Boosters from different games are independent (r = 0.000, CLA-087), so how many to use is set by κ and accuracy (CLA-357: 85–94c band), not by correlation.
- BX3. Booster admission by mid: NHL NO Over 9.5 needs mid ≥ 0.92 after the goalie, xG and referee screens (standing order; CLA-364 prior 0.925). NBA and NCAAF tail NO needs mid ≥ 0.90 and a total at least 15 points beyond the close. Reference hit rates at close + 15 / + 20 / + 25: NBA 78.0 / 88.1 / 93.0% (CLA-348).
- BX4. Overtime is the tail for the NBA and NCAAF NO Over boosters (CLA-348). Do not take a NO Over booster from a game with a closing spread under 3.

### 5.4 Ladder-specific settings (100x, 250x, 500x, 1000x)

The leg count follows n ≈ ln M / (−ln p̄_ask), ignoring the fill credit. Expected misses at true probabilities are Σ(1 − p_true) ≈ ln M when κ ≈ 1 (CLA-357).

| Rung | Typical legs at 90c ask | D− pairs allowed | Same-player legs | Game share cap | Wave leg cap | Audit `p_mid_ind` floor |
|---|---:|---:|---:|---|---|---:|
| 100x | ≈ 44 | 0 | 1 | max(3, 25%) | ≤ 50% of tickets | ≥ 0.70/M |
| 250x | ≈ 52 | 0 | 1 | max(3, 25%) | ≤ 50% | ≥ 0.60/M |
| 500x | ≈ 59 | 0 | 1 | max(3, 25%) | ≤ 50% | ≥ 0.47/M |
| 1000x | ≈ 66 | 0 | 1 | max(3, 25%) | ≤ 50% | ≥ 0.47/M |

The `p_mid_ind` floor is the product of leg mids under independence, checked against the CLA-362 median credit at that rung. A ticket below it is paying more for its multiplier than the median filled ticket and should be rebuilt with higher-κ legs. Long rungs reach their multiplier with **more independent games**, not more legs per game.

### 5.5 Dabble 16 rules

- DB1. Exactly 16 legs (standing order). Rank by calibrated leg probability; mid where a Kalshi twin exists.
- DB2. **One leg per player** (same-player r 0.384 on Dabble, CLA-362).
- DB3. **At most 2 legs per game.** If the 2 are opponents in an NHL game, the second must point the same way for both teams (both unders) or come from another game (NHL opponents r 0.144, lead).
- DB4. No D− pair in a slip (same logic as C1).
- DB5. Target a slip-level variance ratio near 1. Never add a leg *because* it correlates with another. Ranking by accuracy dominates (4.7).
- DB6. NHL slates: finalise after the goalie and injury report, about 2:30 PM PT (standing order).

### 5.6 Pre-bet audit and post-mortem rules

- AU1. The pre-bet snapshot records, per ticket: `p_mid_ind` (product of mids), `ln_lift_pairs` (the first-order sum in section 3 using the 5.1 ρ table), counts of D+, D− and L pairs, the largest game share, the wave share of each leg, and `p_mid_corr = exp(ln p_mid_ind + ln_lift_pairs)`. The audit must **BLOCK** on any D− pair (unless owner-requested) or any L duplicate, and **WARN** when ln_lift_pairs > +0.03 (a stacking signal) or a game share exceeds C4.
- AU2. The post-mortem attributes each ticket loss to the first-missing **block** (game), with its class (clean, D+ only, D−). It compares the block hit rate against the product of mids by class, clustered by game, and appends to the multiple-testing ledger.
- AU3. When scoring a wave, cluster outcomes by **leg**, not by ticket. Tickets sharing a leg are not independent observations.

---

## 6. Feature definitions

| Feature | Definition |
|---|---|
| `p_mid` | (bid + ask)/2 of the as-of quote at build time; requires width ≤ 5c |
| `v` | p_mid·(1 − p_mid) |
| `dir` | +1 if side = yes, −1 if no |
| `side` | +1 if the leg's team is the home team, −1 if away, 0 for game totals |
| `gf` | `P` (player), `M` (spread/moneyline), `T` (game total), `TT` (team total) |
| `entity` | game + player code (third ticker segment) + stat family for player legs; game + series with `PROT` removed for game legs |
| `rel(i,j)` | `ladder` if same entity; `same` if same player, other family; `tm` / `opp` for other players by team; `PM`, `PT`, `PTT` for player × game legs |
| `align(i,j)` | PM: sign(dir_i·side_i·dir_j·side_j); PT: sign(dir_i·dir_j); player pairs: + if dir_i = dir_j else − |
| `class(i,j)` | Section 5.1, from (sport, rel, align) |
| `rho(i,j)` | Table 7.1, by (sport, rel, align); 0 for class I |
| `ln_lift_pairs` | Σ over same-game pairs of rho·sqrt(v_i v_j)/(p_i p_j) |
| `kappa` | ln(ask)/ln(p_mid) |
| `game_share` | legs in the game / legs on the ticket |
| `wave_share(leg)` | tickets in the wave holding the leg / tickets in the wave |

---

## 7. Prototype (Python, never executed in this runner)

### 7.1 ρ table (phi scale, rounded; measured in 4.1–4.2 and by CLA-362)

```python
RHO = {
    # (sport, rel, align): rho
    ("nba", "same", "+"): 0.17,  ("nba", "same", "-"): -0.05,
    ("nba", "ladder", "+"): 0.60, ("nba", "ladder", "-"): -0.13,
    ("nba", "PM", "+"): 0.12,    ("nba", "PM", "-"): -0.09,
    ("nhl", "PM", "+"): 0.18,    ("nhl", "PM", "-"): -0.20,
    ("nfl", "PM", "+"): 0.11,    ("nfl", "PM", "-"): -0.14,
    ("nhl", "tm", "+"): 0.13,    # NO+NO measured; YES+YES assumed
    ("nhl", "PT", "-"): -0.10,   # 17 games, prior-grade
    ("nfl", "same", "+"): 0.39,  ("nhl", "same", "+"): 0.34,  # CLA-282 tetrachoric, shrink before use
}
D_MINUS_FLOOR = -0.03   # any pair with rho <= this is class D-
```

### 7.2 Pair classification and ticket lint

```python
import math
from collections import Counter, defaultdict

def gf(leg):
    if leg["lvl"] == "P":
        return "P"
    if leg["fam"] == "TEAMTOTAL":
        return "TT"
    return "T" if "TOTAL" in leg["fam"] else "M"

def rel_align(a, b):
    ga, gb = gf(a), gf(b)
    da = 1 if a["side"] == "yes" else -1
    db = 1 if b["side"] == "yes" else -1
    if ga == "P" and gb == "P":
        if a["unit"] == b["unit"]:
            rel = "ladder" if a["fam"] == b["fam"] else "same"
        else:
            rel = "tm" if a["team_side"] == b["team_side"] else "opp"
        return rel, "+" if da == db else "-"
    if "P" not in (ga, gb):
        return "GG", "+"
    p, g = (a, b) if ga == "P" else (b, a)
    dp = 1 if p["side"] == "yes" else -1
    dg = 1 if g["side"] == "yes" else -1
    kind = gf(g)
    if kind == "M":
        s = dp * p["team_side"] * dg * g["team_side"]
        return "PM", "+" if s > 0 else "-"
    return ("PT" if kind == "T" else "PTT"), "+" if dp * dg > 0 else "-"

def pair_class(sport, rel, align):
    if rel == "ladder":
        return "L"
    if rel == "GG":
        return "I"
    r = RHO.get((sport, rel, align), 0.0)
    if rel == "same" and align == "-":
        return "D-"
    if r <= D_MINUS_FLOOR:
        return "D-"
    if r >= 0.08:
        return "D+"
    return "I"

def ticket_lint(legs, rung_mult, wave_counts=None, wave_tickets=1):
    """legs: dicts with ticker, side, sport, game, lvl, unit, fam, team_side (+1/-1/0),
    p_mid, ask, prot (bool), owner_requested (bool). Returns a shadow row (section 8)."""
    out = {"block": [], "warn": [], "pairs": Counter()}
    by_game = defaultdict(list)
    for l in legs:
        by_game[l["game"]].append(l)
        if l["lvl"] == "P" and l["side"] == "yes" and not l["prot"]:
            out["block"].append(("PROT_MISSING", l["ticker"]))
        if l["sport"] == "ncaab":
            out["block"].append(("NCAAB_LIVE", l["ticker"]))
    ln_lift = 0.0
    for g, L in by_game.items():
        if len(L) > max(3, math.ceil(0.25 * len(legs))):
            out["warn"].append(("GAME_SHARE", g, len(L)))
        units = Counter(l["unit"] for l in L if l["lvl"] == "P")
        for u, c in units.items():
            if c > 1:
                out["block"].append(("SAME_PLAYER", g, u, c))
        for i in range(len(L)):
            for j in range(i + 1, len(L)):
                a, b = L[i], L[j]
                rel, al = rel_align(a, b)
                cls = pair_class(a["sport"], rel, al)
                out["pairs"][cls] += 1
                r = 0.0 if cls == "I" else RHO.get((a["sport"], rel, al), 0.0)
                va, vb = a["p_mid"] * (1 - a["p_mid"]), b["p_mid"] * (1 - b["p_mid"])
                ln_lift += r * math.sqrt(va * vb) / (a["p_mid"] * b["p_mid"])
                if cls in ("D-", "L"):
                    tag = "OWNER_D_MINUS" if (a.get("owner_requested") or b.get("owner_requested")) else cls
                    (out["warn"] if tag == "OWNER_D_MINUS" else out["block"]).append((tag, a["ticker"], b["ticker"]))
    p_ind = math.prod(l["p_mid"] for l in legs)
    if ln_lift > 0.03:
        out["warn"].append(("STACK_SIGNAL", round(ln_lift, 4)))
    credit_floor = {100: 0.70, 250: 0.60, 500: 0.47, 1000: 0.47}.get(rung_mult, 0.47)
    if p_ind * rung_mult < credit_floor:
        out["warn"].append(("LOW_CREDIT", round(p_ind * rung_mult, 3)))
    if wave_counts:
        cap = 0.5 if rung_mult >= 100 else 1 / 3
        for l in legs:
            share = wave_counts.get((l["ticker"], l["side"]), 0) / max(wave_tickets, 1)
            if share > cap:
                out["warn"].append(("WAVE_SHARE", l["ticker"], round(share, 2)))
    return {
        "p_mid_ind": p_ind,
        "ln_lift_pairs": ln_lift,
        "p_mid_corr": p_ind * math.exp(ln_lift),
        "n_pairs_I": out["pairs"]["I"], "n_pairs_Dplus": out["pairs"]["D+"],
        "n_pairs_Dminus": out["pairs"]["D-"], "n_pairs_L": out["pairs"]["L"],
        "verdict": "BLOCK" if out["block"] else ("WARN" if out["warn"] else "PASS"),
        "block_reasons": out["block"], "warn_reasons": out["warn"],
    }
```

### 7.3 Dabble miss-count pmf (beta-binomial; matches P10)

```python
from math import lgamma, exp

def dabble_pmf(p_bar, rho, n=16):
    """P(k hits), k = 0..n, exchangeable beta-binomial; rho -> 0 gives the binomial."""
    rho = max(rho, 1e-6)
    s = 1 / rho - 1
    a, b = p_bar * s, (1 - p_bar) * s
    lb = lgamma(a) + lgamma(b) - lgamma(a + b)
    return [exp(lgamma(n + 1) - lgamma(k + 1) - lgamma(n - k + 1)
                + lgamma(a + k) + lgamma(b + n - k) - lgamma(a + b + n) - lb)
            for k in range(n + 1)]

# Golden (from jq): dabble_pmf(0.965, 0.0387)[16] = 0.641, sum(pmf[:14]) = 0.046
```

### 7.4 Wave P(any win) (matches P11)

```python
def p_any_win(P, K, q=None, m=0):
    """K tickets at per-ticket win prob P; m of them share one leg with prob q."""
    if not q or m == 0:
        return 1 - (1 - P) ** K
    none_shared = 1 - q * (1 - (1 - P / q) ** m)
    return 1 - none_shared * (1 - P) ** (K - m)

# Golden: p_any_win(0.007, 30) = 0.1900 ; p_any_win(0.007, 30, 0.92, 30) = 0.1884
#         p_any_win(0.16, 30, 0.92, 30) = 0.917
```

Before any use, run these against the golden values. The Python was not executed here; the jq passes were.

---

## 8. Shadow-output schema (`cla380.shadow.v1`)

One JSON line per candidate ticket, written by the dry-run path only, beside the existing pre-bet snapshot. Never read by the placer.

```json
{
  "schema": "cla380.shadow.v1",
  "built_at": "2026-12-28T17:05:00-08:00",
  "slate_date": "2026-12-28",
  "label": "D28A",
  "rung_mult": 250,
  "stake_usd": 2.50,
  "n_legs": 52,
  "n_games": 11,
  "p_mid_ind": 0.00251,
  "ln_lift_pairs": 0.0064,
  "p_mid_corr": 0.00253,
  "credit_ind": 0.63,
  "n_pairs_I": 198, "n_pairs_Dplus": 6, "n_pairs_Dminus": 0, "n_pairs_L": 0,
  "max_game_share": 0.19,
  "max_wave_share": 0.40,
  "boosters": [{"ticker": "KXNHLTOTAL-...-9", "side": "no", "p_mid": 0.935, "game_exclusive": true}],
  "verdict": "PASS",
  "block_reasons": [],
  "warn_reasons": [],
  "rho_table_version": "cla380-2026-12-27",
  "post": {"settled": null, "y": null, "first_miss_game": null, "first_miss_class": null}
}
```

Field rules: probabilities are on the mid; dollars are plain dollars; `post.*` is filled by the post-mortem only after settlement.

---

## 9. Promotion criteria and ledger

Ledger entries added by this brief (every tested version counts):

| ID | Version tested | Data | Result | Status |
|---|---|---|---|---|
| CLA-380-V1 | Anti-aligned block veto (PM, PT, mixed same player) | P7, 346 flagged blocks | −6.0 ± 3.3 pp all; H1 +3.3, H2 −9.5 | Candidate; needs forward |
| CLA-380-V2 | Aligned same-player stack veto | P7, P3 | Blocks −7.6 ± 4.1 pp (H1 +1.8, H2 −13.4); legs −4.7 / −11.2 pp vs solo at mid | Candidate; needs forward |
| CLA-380-V3 | Booster game exclusivity (BX1) | P6 NHL PT anti, 17 games | −0.106 ± 0.104 | Prior-grade; shadow only |
| CLA-380-O1 | Walk-forward ρ overlay at mid | P9, 30,760 pairs | Gain ≤ 0.0002 Brier; no cell with > 60 pairs at \|z\| ≥ 2 | **Rejected** |
| CLA-380-W1 | Wave shared-leg cap as a win-probability rule at 100x+ | P8, P11 | No effect on P(any win); D = 0.93 | Rejected as an accuracy rule; kept as a model-risk cap |

**Promotion test for V1 and V2** (both are vetoes, so the test asks whether flagged blocks fall short):

1. Data: December 27+ placed or shadow tickets, opened only when Blaine releases them. Keep every third slate date untouched as the final holdout.
2. Statistic: flagged-block hit minus product of **mids**, game-clustered. Promote when **t ≤ −3.0** on at least 150 flagged blocks across at least 60 games and 8 slate dates.
3. Guard: clean blocks within ±2 pp of their mid product over the same window. Otherwise the shortfall is in the marginals, not the flag.
4. Shadow first: log V1 and V2 verdicts in `cla380.shadow.v1` for at least 8 slates before any change to a live builder. Change live construction only after Blaine has seen the numbers and said yes.

**V3:** promote only after at least 40 NHL games in which a game-total NO booster sat beside same-game player YES floors, with the joint short of the mid product at t ≤ −3.0. Until then, apply BX1 in shadow only. It costs some capacity: the booster must come from a game the ticket does not otherwise use.

**Dabble rules DB1–DB5:** already consistent with the CLA-356 D1 replay. Re-check on December 27+ slips with the slip-level variance ratio, and treat VR ≤ 1.3 as the pass mark.

---

## 10. Worked examples

### 10.1 Same-player stack (C2): reject, switch player

Candidate block, NBA game G, 250x ticket:

- Player A points 20+ `*PROT` YES, mid 0.97, ask 0.975.
- Player A rebounds 6+ `*PROT` YES, mid 0.96, ask 0.965.

Pair: same player, aligned, r = 0.17. Lift = 0.17 · sqrt(0.0291 · 0.0384) / (0.97 · 0.96) = 0.17 · 0.03343 / 0.9312 = **+0.0061** (+0.6%). The maker's same-game charge is about 5.7%, and stacked YES legs hit 11 points under their mid in P3.

**Decision:** keep one leg on A, the one with the higher κ: rebounds, κ = ln 0.965 / ln 0.96 = 0.87, against points at ln 0.975 / ln 0.97 = 0.83. Drop points and replace it with Player B's rebounds 6+ `*PROT` YES at mid 0.965 from another game: class I, no lift lost, no same-game charge.

If Player B's safest rung is already on half the wave's tickets (C6), use Player C. Do not move to B's 8+ rung.

### 10.2 Anti-aligned spread pair (C1): veto

Real block `26DEC21DENLAC`, ticket `S202625GWZ3AS7HZCNCR4`, December 21:

- LAC spread NO (LAC does not cover): dir −1, side +1, ask 0.80.
- B. Lopez (LAC) rebounds YES: dir +1, side +1, ask 0.93.
- Four DEN player legs.

Orientation (+1)(+1)(−1)(+1) = −1, so the pair is **anti-aligned** (NBA PM anti r −0.089). Pair cost: −0.089 · sqrt(0.0651 · 0.16) = −0.0091 against a product of 0.744, about **−1.2%** relative.

The block's product of asks was 0.562 and the block lost; the Lopez leg missed. Under C1 the builder drops the game-level leg, the spread NO, and keeps the floor. A spread leg against a protected star floor is also what PF3 forbids. Replacement: a class I leg from another game.

### 10.3 NHL booster with same-game floors (BX1)

Candidate 500x ticket:

- Game H, NO Over 9.5 goals, mid 0.935 after the goalie and xG screens.
- Game H, home C `*PROT` points 1+ YES, mid 0.965.
- Game H, away W `*PROT` SOG 2+ YES, mid 0.97.

Both floors need goals or shots; the under booster needs few. NHL PT anti r −0.106 (prior-grade). Cost per pair ≈ −0.106 · sqrt(0.0608 · 0.0338)/(0.935 · 0.965) ≈ −0.0053 for points. Smaller for SOG, whose link to the total is weaker; treat it as the same until measured.

**Decision:** move the booster to game J, which has no other legs on the ticket (BX1), or keep the two floors and drop the booster. Either way the ticket has no D− pair. The multiplier is unchanged in expectation, because the booster's κ is the same in either game.

### 10.4 Wave of 30 tickets at 100x, $2.50 each ($75.00 total)

Builder output: one 92c `*PROT` floor on all 30 tickets. P(any win) is 18.84%, against 19.00% if it were on none, so win probability is unaffected.

The risk is model error. If that floor's true probability is 0.87 rather than 0.92, every ticket's P falls 5.4% together, and so does the whole $75.00 wave's expected payout. Spread over 30 different floors, independent errors of that size would mostly cancel. Sharing does not create the error, but it puts all of it on one leg.

**Decision under C6:** cap it at 15 of 30 tickets. Use the next-best class I floor (another player, safest rung) on the other 15.

### 10.5 Dabble 16

Candidate slip with 16 legs at mean probability 0.965, one per player, at most 2 per game, no D− pairs. Under independence, P(16/16) = 0.566 and P(15/16) = 0.328.

The builder proposes swapping a 0.970 leg in game K for a 0.955 leg on a second NHL forward from game L's same team "because they move together". Accuracy drops 1.5 points on that leg: P(16/16) × 0.955/0.970 = −1.5% relative. The swap also adds a D+ pair that DB3 and DB5 rule out. **Reject the swap.**

---

## 11. Limitations

- Mid coverage of placed legs is 26%. NFL and every game-level leg use the ask, so the PM and PT values in 4.2 are ask-centered.
- The flagged-block shortfalls are H2-only. Blocks overlap across tickets (one game appears on many tickets), so game-clustered SEs are the honest scale and they are wide.
- NHL YES-floor dependence is unmeasured in the tracked panel, and NHL player × total anti pairs cover 17 games.
- Team assignment in P2 uses the first three letters of the player code; two-letter team codes would be misclassified.
- The NBA YES stack cell (P3) has 11 games.
- The Dabble table is a model (exchangeable beta-binomial) with one measured variance ratio from 54 slips; it is not a slip replay.
- The prototype Python has not been executed.
- December 27+ results were not opened. Every rule here is a candidate for that forward window.

## 12. Provenance

- Programs, outputs and golden values: `research/claude_architect/reports/CLA-380_scripts/README.md`.
- Inputs are inherited extracts from CLA-282 and CLA-356; no extract was rebuilt.
- Session: Worker 7, started 8:48 PM PT on December 27, 2026, with `jq` only.
