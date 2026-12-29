# CLA-809: Leg-Selection Rules, Findings (pass 3)

**Worker:** Claude Architect, Worker 4
**Written:** Dec 28, 2026, 11:59 AM to about 12:25 PM PT
**Status:** research and spec only

I placed no bets and sent or accepted no RFQs. I opened no SQLite database, `-wal`/`-shm` file, parquet file or protected app. I edited no production file, restarted no daemon, and ran no git command.

**Holdout:**
- Every graded row is for a game dated Dec 26, 2026 or earlier.
- The 12:08 PT Dec 28 prewarm pool was read for **prices only**.
- So were the CLA-798 RFQ fills dated Dec 27–28 (posted payout per stake).

**Reference input:** `research/discovery/2026-12-24_discovery.md`, which lists three findings:
- **F1, Moshrefi (arXiv:2607.14430).** Kalshi parlays are priced above the product of their leg prices, and the markup grows with leg count. Leg calibration drifts near expiry, with a step in the last 10 minutes.
- **F2, Le (arXiv:2602.19520).** Sports calibration slopes are near 1 at short horizons. About half of the raw slope variation is noise.
- **F3, the Kaggle March Mania 2026 write-ups.** Season-grouped CV, symmetric matchup rows, isotonic or spline calibration, and probability clipping.

---

## 0. Summary

### What earlier passes covered

- **Pass 1, CLA-362**, used the GB-145 Findings. CLA-401 later corrected it: a single miss pays $0.
- **Pass 2, CLA-716**, used the Dec 26 Findings.
- **This pass** uses the Dec 24 Findings. CLA-780 (walk-forward) and CLA-796 (prototype) already tested them as **calibrators**: noise share, empirical-Bayes cells, clipping, slopes, a ticket haircut and a leg-count effect on outcomes. All of those lose to the tight mid.

This pass does not refit any calibrator. It asks a different question: **given that the tight mid is the leg probability, how should legs be chosen so that a ticket wins most often at a given multiplier?**

### Headline

Ranking legs by mid (CLA-716 rule 4) is right when the **leg count** is fixed, as with Dabble's 16 legs or a fixed number of anchor slots. It is wrong when the **multiplier** is fixed, as with Kalshi 100x, 250x, 500x and 1000x rungs.

At a fixed multiplier M, the ticket's win probability is:

> P(win) = (1/M) × Π(mid/ask) × (RFQ efficiency)

- **Π(mid/ask)** is a per-leg half-spread tax. It is about 1.5% of win probability per leg below 96c, and 3–4.4% per leg at 97–99c.
- **The RFQ maker does not refund it.** Holding the multiple fixed, an extra leg raises fill efficiency by only +0.36% (SE 0.27%). Full refund would be about +1.5% (z ≈ 4.2 against).

So the leg count needed to reach a rung is a direct cost to the ticket's chance of winning. The selector should buy the most multiplier per unit of log-probability, ρ = ln(1/ask) / ln(1/mid). It should not buy the highest-probability legs.

**Credit.** The spread-tax framework is not new to this pass:
- CLA-717 defined κ (identical to this report's κ).
- CLA-721 defined the per-leg τ = ln(mid)/ln(ask), which is 1/ρ, and replayed a τ-ranked ladder on NBA and NHL props over 19 dates. Its κ_mid at 100x was 1.08 for τ order vs 1.25 for mid order.

This pass **replicates** that result and **extends** it in five ways:
1. NCAAB lines and a 70c floor (T6).
2. A realized-miss check that the cheap legs are not adversely selected (T6).
3. Rungs up to 1000x, plus the placed-ticket tax by rung (T4).
4. CLA-721's open question, "does the 100x+ RFQ markup scale with leg width?" The answer is no: the markup scales with the multiple and refunds almost none of the spread (T7).
5. Three tests the earlier passes did not run: selection by horizon (T1), ladder monotonicity (T2) and today's pool (T8).

| # | Finding mapped | New test | Result |
|---|---|---|---|
| T1 | F1/F2: horizon calibration | Select at mid 0.90–0.99 and width ≤ 5c at 12 h, 6 h, 3 h, 90 min, 30 min and 10 min before tip (32,100 tracker legs, Dec 3–26) | **The mid is calibrated at every horizon** (12 cells, all \|z\| ≤ 1.34). Early selection costs nothing. |
| T1b | F1: drift before tip | Paired 6 h vs 30 min selection; faders and joiners | Faders and joiners hit at their **latest** mid. NCAAB joiners beat their 6 h mid by +2.3 pp (z 3.15), which is steam passing through. The 30 min snapshot admits **47% more** qualifying NCAAB lines (4,810 vs 3,282) at the same calibration. |
| T2 | F3: isotonic and symmetric rows | Isotonic (PAV) projection of mids across each player or game ladder | **0 of 15,682** same-snapshot ladder legs moved. Kalshi ladders are already monotone at the mid, so cross-rung recalibration has nothing to fix. |
| T3 | F1: markup grows with legs | Spread tax per unit of log-multiplier, κ = Σ ln(a/m) / Σ ln(1/a), by band and class | κ is 0.04 at 70–80c, 0.08 at 85–90c, 0.19 at 93–96c, **0.35 at 96–98c and 0.90 at 98–99c**. A 98c leg costs almost as much win probability as the multiplier it buys. |
| T4 | F1 on our tickets | Imputed spread tax of 243 placed tickets (Dec 1–26) | 1000x+ tickets carried 51.3 legs and **kept 44.6%** of fair win probability. 100x tickets carried 31.5 legs and kept 61.6%. |
| T5 | F2/F3: low-band calibration | Tight 70–90c legs by class (15 cells, 17,089 legs) | Calibrated to the mid: hit 0.816 vs mid 0.811, Brier 0.1472 at the mid vs 0.1471 at the ask. One lead: NHL points NO at 80–85c, +6.2 pp (z 3.04, about 0.035 after Bonferroni). |
| T6 | F1 as a ticket builder | Per-date replay of four greedy builders at 100x, 250x, 500x and 1000x | **ρ order keeps 0.86–0.89** of fair win probability with 14–21 legs. Mid order keeps 0.11–0.18 with 150–200 legs, and on most dates it cannot reach the rung at all. ρ with an 85c floor keeps 0.73–0.82. Realized misses equal expected for every rule (\|z\| ≤ 1.71), so the cheaper legs are **not** adversely selected. Without NCAAB, ρ keeps 0.86–0.91. |
| T7 | F1 inside the RFQ | OLS of ln(fill efficiency) on ln M and leg count, 111 fills | Fill efficiency is a function of the **multiple** (b = −0.339, z −3.2), not the leg count (b_n = +0.0036, z 1.3). |
| T8 | All, on today's prices | 12:08 PT Dec 28 pool, rule-compliant legs only | 77 legs are eligible. With one leg per entity and at most 3 per game, the best possible ticket is **125x**. ρ order reaches 100x with 42 legs (P(win) at mid 0.68%). Mid order stalls at 54.9x with all 51 slots used. **250x, 500x and 1000x cannot be built from this pool.** |
| T9 | Dabble | No-vig p × Dabble decimal by p band (315 legs) | Mean ln(p·d) is −0.008 to +0.019 in every band, so there is no band-dependent vig. With 16 legs fixed, **rank by p** (CLA-716 holds). |

### Rules this pass adds (shadow only; nothing goes live without Blaine's yes)

1. **R1, fixed-multiplier builder** (confirms CLA-717/721 τ ranking, since ρ = 1/τ, and extends it to all rungs and line classes). After the required anchors, fill a Kalshi rung in descending ρ = ln(1/ask)/ln(1/p̂), where p̂ is the tight mid with any class haircut. Stop when Π(1/ask) ≥ M. Equivalently: use the fewest legs that reach the rung.
2. **R2, fixed-count slots.** Dabble's 16 legs and `*PROT` anchor slots rank by p̂ (mid or no-vig p). Mid order and ρ order apply to different problems, so they do not conflict.
3. **R3, spread-tax budget.** A ticket must have T = Σ ln(ask/mid) ≤ 0.35, which keeps at least 70% of fair. If no rule-compliant build stays within budget, skip the rung.
4. **R4, anchor minimum.** Each `*PROT` YES anchor (96c+, ≤ 4c wide, per the standing order) costs κ ≈ 0.26 at 2c and ≈ 0.13 at 1c. Use the fewest the standing order requires (default 1 to 3), and prefer the 1c-wide anchor.
5. **R5, 97c+ multiplier legs.** Outside the anchor slots, a 97–99c leg is allowed only if it is 1c wide (ρ ≥ 0.75). Otherwise it is vetoed, because it buys almost no multiplier.
6. **R6, horizon.** Build early, after injury checks. **Re-quote at placement** and score every leg at its latest mid. A leg that drifted out of its band is re-ranked at the new mid, not kept at the old one. Never place in the last 10 minutes: Moshrefi's step cannot be tested here (55 quotes), and CLA-558 found no gain from waiting.
7. **R7, ladder integrity.** If a ladder's mids are non-monotone at one snapshot, treat the quote as stale and re-quote. This never fired on Dec 3–26.
8. **R8, research price floor.** Shadow-test a 0.70 pool floor; the live floor stays at 0.80. The 70–85c legs are calibrated in 14 of 15 cells, and they cut leg count by roughly 2.5x at every rung.

Earlier rules are unchanged:
- `*PROT` on every YES prop.
- No NCAAB on live tickets.
- No player NO ceiling traps.
- One leg per entity.
- If a safer rung is at its exposure cap, switch player rather than drop to a tighter rung.
- The CLA-716 edge budget and dollar exposure cap.

---

## 1. Scope, data and guardrails

**Sports.** NBA, NFL, NHL, NCAAB, NCAAF and MLB only.
- The graded tracker panels cover NBA props (points, rebounds, assists, threes), NHL points, and NCAAB moneyline, spread and total.
- NCAAB is research context only; standing orders exclude it from live tickets, and every result is also reported without it.
- No MLB, NFL or NCAAF legs are graded in these panels, so their rules are inherited.

**Data.** Only earlier briefs' JSONL extracts and today's pool JSON were read:

| Source | Rows | Use |
|---|---:|---|
| `CLA-781_scripts/rows781.jsonl` | 220,855 quotes | Quote paths (Dec 3–26 game dates) |
| `CLA-781_scripts/legs781.jsonl` | 32,100 legs | Settled outcomes `y` |
| `CLA-796_scripts/s1b_ticket_legs.jsonl` | 243 core tickets with complete asks | Placed ticket legs |
| `CLA-796_scripts/cert_table.jsonl` | 35 cells | Placed class × band hit rates |
| `CLA-798_scripts/fill_eff.jsonl` | 111 usable fills, 5 dates | RFQ payout/stake vs Π ask |
| `CLA-055_scripts/legs_graded.jsonl` | 512 legs in 32 sixteen-leg slips; 315 with Dabble decimals | Dabble |
| `data/prewarm_pool/latest_pool.json` | 235 legs, generated 12:08:31 PT | Prices only |

**Tooling.** `python3` is refused in this runner, so every number comes from inline jq. The programs and golden values are in `CLA-809_scripts/README.md`. The Python prototype has **not been run**.

**Point-in-time discipline.**
- Every quote used was logged at or before its stated horizon.
- Builders sort only on quantities known at the quote.
- Nothing in T1–T8 is fitted on outcomes, so there is no training window to leak. The only outcome-scored claims (T1, T5, T6) score fixed rules against fixed pre-game prices.
- Calibrators that were fitted walk-forward are CLA-780's, and they are not repeated here.

**Multiple testing.** 108 cells in 12 families (`multiple_testing_ledger.jsonl`). One cell clears |z| ≥ 3 as a selector lead (T5, NHL points NO 80–85c). The T1b z of 3.15 is descriptive steam, not a selector.

---

## 2. What earlier passes established (not re-tested)

| Source | Settled result | Consequence here |
|---|---|---|
| CLA-780 | Cell gaps at 90c+ are noise. Empirical-Bayes offsets, clipping and slopes all lose to the mid. | p̂ = tight mid, plus only the certified class haircuts |
| CLA-796 | Realized excess misses are flat in ticket size (+0.06 pp per 10 legs, z 0.27). The ticket haircut equals the half-spread (h_mid 1.186). | Moshrefi's leg-count effect is **price-only**. This pass makes the price the selection lever. |
| CLA-558 | Waiting until 10 minutes before tip buys at most 0.0005 Brier. The last-10-minute step cannot be tested (26 tight quotes). | Early placement is safe (confirmed again in T1) |
| CLA-716 | Top-K by mid is unbeaten; long tickets fail only through vetoed classes; edge budget E ≥ −0.05 | Top-K is the right order for a fixed K, not for a fixed M (R1/R2) |
| CLA-401 | One miss pays $0 (33 of 33 fills) | Only all-hit probability matters, so P(win) = Π p |
| CLA-798 | eff = (payout/stake) × Π ask; 0.56–0.71 stake-weighted; 491.93x stall | Used in T7 |
| CLA-276/716/781/796 | `*PROT` YES is good only at 96c+ and ≤ 4c wide (85/85 and 93/93 at 96c+) | Anchor rule unchanged; its multiplier cost is quantified in T3 |
| CLA-717 / CLA-721 | Ticket κ; P(win at M) = M^−(1+κ) at a calibrated mid; τ-ranked ladder at 100x gives κ_mid 1.08 vs 1.25 for mid order on NBA and NHL props. Open question: does the RFQ markup scale with width? | T3 and T6 replicate this. T7 answers the open question. R1 is the CLA-721 τ order written as ρ = 1/τ. |
| CLA-812 (sibling, same day) | The width tax compounds (12 legs at 2–4c keep 0.88). 100x+ at 90c+ legs is infeasible inside 26 legs. | Same mechanism. T3, T6 and T7 add the per-multiplier κ, the ρ builder and the RFQ non-refund test. |

---

## 3. New tests

### 3.1 T1: does selecting early cost accuracy? (F1, F2)

**Rule tested:** mid in [0.90, 0.99] and width ≤ 5c at quote qH, the last quote at or before tip − H. Values are hit − mid in pp, with game-clustered z.

| Group | H | n | Games | Hit | Mid | Δ pp | z | Brier (mid) | Brier (ask) | Brier (constant) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Props | 12 h | 1,111 | 47 | 0.920 | 0.931 | −1.1 | −1.34 | 0.0738 | 0.0743 | 0.0737 |
| Props | 6 h | 2,827 | 170 | 0.934 | 0.930 | +0.4 | 0.83 | 0.0617 | 0.0617 | 0.0618 |
| Props | 3 h | 3,190 | 188 | 0.930 | 0.929 | 0.0 | 0.06 | | | |
| Props | 90 min | 3,782 | 212 | 0.931 | 0.930 | +0.1 | 0.28 | 0.0638 | 0.0638 | 0.0640 |
| Props | 30 min | 4,161 | 224 | 0.934 | 0.931 | +0.4 | 0.87 | 0.0614 | 0.0614 | 0.0615 |
| Props | 10 min | 4,184 | 224 | 0.934 | 0.931 | +0.3 | 0.81 | | | |
| NCAAB lines | 12 h | 1,374 | 433 | 0.941 | 0.946 | −0.5 | −0.67 | 0.0542 | 0.0550 | 0.0555 |
| NCAAB lines | 6 h | 3,282 | 570 | 0.940 | 0.944 | −0.4 | −0.77 | 0.0556 | 0.0561 | 0.0567 |
| NCAAB lines | 3 h | 4,569 | 667 | 0.944 | 0.943 | 0.0 | 0.06 | | | |
| NCAAB lines | 90 min | 5,161 | 689 | 0.946 | 0.943 | +0.3 | 0.69 | 0.0503 | 0.0505 | 0.0511 |
| NCAAB lines | 30 min | 5,522 | 705 | 0.945 | 0.943 | +0.2 | 0.56 | 0.0509 | 0.0510 | 0.0517 |
| NCAAB lines | 10 min | 5,580 | 706 | 0.946 | 0.943 | +0.3 | 0.73 | | | |

Brier was not computed for the 3 h and 10 min rows.

**Reading.**
- Selecting on the mid gives no winner's curse at any horizon.
- Inside the 90–99c band, the prop mid barely beats a constant (Brier 0.0614 vs 0.0615), so the mid sorts almost nothing within that band. This is CLA-780's noise result seen from the selection side. It is also why re-ordering inside the band by ρ (T6) costs no accuracy.

**T1b, paired panel** (legs quoted at both 6 h and 30 min; props 12,173, NCAAB lines 13,181):

| Group | Set | n | Hit | vs 6 h mid | vs 30 min mid |
|---|---|---:|---:|---|---|
| Props | Selected at both | 2,604 | 0.935 | | +0.4 (z 0.74) |
| Props | Faders (in at 6 h, out at 30 min) | 223 | 0.915 | +0.9 (z 0.51) | +2.6 (z 1.41) |
| Props | Joiners (out at 6 h, in at 30 min) | 239 | 0.891 | 0.0 (z 0.01) | −1.9 (z −0.76) |
| NCAAB | Selected at both | 3,138 | 0.943 | | −0.3 (z −0.64) |
| NCAAB | Faders | 144 | 0.875 | −3.5 (z −1.21) | −2.1 (z −0.71) |
| NCAAB | Joiners | 1,672 | 0.943 | **+2.3 (z 3.15)** | +0.7 (z 0.96) |
| NCAAB | Early set / late set | 3,282 / 4,810 | 0.940 / 0.943 | −0.4 | 0.0 |

**Rule R6.**
- Use the early build only as a draft, and re-quote every leg at placement.
- NCAAB joiners show that the market's late move is information: their early mid understated them by 2.3 pp.
- Late quotes are also tighter, so the late snapshot passes the width rule for 47% more NCAAB lines.
- Prop faders and joiners sit between their two mids (both |z| < 1.5). Use the late mid for both, as CLA-781 already said for stale quotes.

### 3.2 T2: isotonic and symmetric consistency across a ladder (F3)

Kaggle's tools (isotonic or spline calibration, symmetric rows) only help when the raw probabilities are internally inconsistent. The natural inconsistency on Kalshi is a non-monotone ladder, for example P(Over 20) quoted above P(Over 15) for the same player.

**Test.**
- Group legs by entity: player × stat × game, game total, or team spread.
- Keep the members quoted at the entity's latest decision snapshot.
- Convert each to P(over) (YES: mid; NO: 1 − mid) and apply pool-adjacent-violators.

**Result.** 21,077 legs share a snapshot with their ladder, and 15,682 sit in ladders of 2 to 18 rungs. **None** moves by 0.5c or more. Kalshi's ladders are monotone at the mid, so no cross-rung calibrator can add anything. The symmetric-rows idea could not be tested: the tracker carries only one team's moneyline market per game (431 NCAAB games, 0 with both sides).

**Rule R7.** Use monotonicity only as an integrity check. A violation means one of the quotes is stale, so re-quote; never trade the gap.

### 3.3 T3: the spread tax per unit of multiplier (F1)

For a leg with ask a and tight mid m:
- it contributes ln(1/a) to ln M;
- it costs ln(1/m) of log win probability;
- the excess cost over fair is ln(a/m).

κ = Σ ln(a/m) / Σ ln(1/a) is that excess per unit of log-multiplier. A ticket built at a constant κ wins with probability **M^−(1+κ)** before RFQ efficiency. Fair is M^−1.

**By band** (width 1–5c at the 30 min quote, all tracker classes):

| Ask band | n | Games | Ask | Mean width (c) | Hit | Mid | κ (mid) | κ (realized) | Legs for 100x |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 70–80 | 6,413 | 921 | 0.747 | 1.63 | 0.752 | 0.739 | 0.038 | −0.02 | 16 |
| 80–85 | 4,121 | 839 | 0.821 | 1.76 | 0.817 | 0.812 | 0.055 | 0.028 | 23 |
| 85–90 | 5,401 | 902 | 0.871 | 1.85 | 0.862 | 0.862 | 0.077 | 0.074 | 33 |
| 90–93 | 3,745 | 856 | 0.910 | 1.98 | 0.903 | 0.900 | 0.117 | 0.086 | 49 |
| 93–96 | 3,596 | 860 | 0.939 | 2.17 | 0.928 | 0.928 | 0.185 | 0.183 | 73 |
| 96–98 | 1,892 | 707 | 0.965 | 2.36 | 0.959 | 0.953 | 0.346 | 0.183 | 129 |
| 98–99 | 2,047 | 755 | 0.985 | 2.62 | 0.977 | 0.972 | 0.895 | 0.583 | 307 |

**By class** (κ on a mid basis, n ≥ 150):

| Class | 80–90c | 90–96c | 96–99c |
|---|---:|---:|---:|
| NBA prop NO | 0.06 | 0.12 | 0.36 |
| NBA prop YES (standard series) | 0.06 | 0.10 | |
| NHL points NO | 0.06 | 0.12 | |
| NCAAB spread NO | 0.06 | 0.16 | 0.61 |
| NCAAB spread YES | 0.07 | 0.14 | 0.49 |
| NCAAB total NO | 0.10 | 0.20 | 0.67 |
| NCAAB total YES | 0.09 | 0.20 | 0.56 |

`lam_by_cent.json` gives the per-leg tax λ = mean ln(a/m) by ask cent:
- 0.012–0.020 for every cent from 50c to 96c;
- 0.030 at 97c, 0.037 at 98c and 0.044 at 99c.

**So the tax is nearly constant per leg (about 1.5%) and rises sharply at 97c+.** This is the mechanism behind Moshrefi's "markup grows with leg count": every leg adds its half-spread.

### 3.4 T4: what placed tickets paid

The 243 placed core tickets (Dec 1–26) are bucketed by posted multiple, ln(1/Π ask). The tax is imputed per leg from λ at the leg's ask cent; placed legs carry no bids.

| Rung bucket | Tickets | Mean legs | Median M | Tax T | Fair share kept | Legs at 96c+ | Share of ln M from 96c+ | Share of tax from 96c+ |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| < 75x | 66 | 26.5 | 25 | 0.410 | 66.4% | 5.2% | 1.5% | 9.0% |
| ~100x | 49 | 31.5 | 106 | 0.484 | 61.6% | 2.7% | 0.5% | 5.4% |
| ~250x | 38 | 37.0 | 264 | 0.575 | 56.3% | 3.1% | 0.6% | 5.7% |
| ~500x | 27 | 42.3 | 525 | 0.669 | 51.2% | 5.8% | 1.1% | 11.1% |
| 1000x+ | 63 | 51.3 | 1,529 | 0.808 | 44.6% | 3.8% | 0.7% | 7.7% |

**Reading.**
- Placed tickets filled their rungs with about 87c legs. At 1000x+ they gave up more than half of their fair win probability to spreads alone, before the RFQ markup.
- The 96c+ legs (mostly `*PROT` anchors) supply under 1.5% of the multiplier but 5–11% of the tax.

### 3.5 T5: are the cheaper legs calibrated? (F2, F3)

ρ ordering pulls in 70–90c legs, so they must be calibrated. Values are tight legs at the 30 min quote, hit − mid in pp with game-clustered z, and hit − ask.

| Class | Band | n | Games | Hit | Mid | Δ vs mid | z | Δ vs ask |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| NBA prop NO | 70–80 | 2,202 | 117 | 0.761 | 0.739 | +2.2 | 2.11 | +1.4 |
| NBA prop NO | 80–85 | 1,448 | 117 | 0.800 | 0.813 | −1.3 | −1.17 | −2.1 |
| NBA prop NO | 85–90 | 1,909 | 117 | 0.862 | 0.863 | −0.1 | −0.11 | −0.9 |
| NBA prop YES | 70–80 | 1,744 | 117 | 0.741 | 0.740 | +0.2 | 0.15 | −0.6 |
| NBA prop YES | 80–85 | 987 | 117 | 0.812 | 0.813 | −0.1 | −0.08 | −0.9 |
| NBA prop YES | 85–90 | 1,042 | 117 | 0.876 | 0.863 | +1.4 | 1.28 | +0.5 |
| NCAAB spread | 70–80 | 721 | 586 | 0.741 | 0.739 | +0.1 | 0.09 | −0.6 |
| NCAAB spread | 80–85 | 464 | 384 | 0.819 | 0.815 | +0.4 | 0.25 | −0.3 |
| NCAAB spread | 85–90 | 716 | 517 | 0.856 | 0.862 | −0.5 | −0.44 | −1.4 |
| NCAAB total | 70–80 | 1,129 | 663 | 0.760 | 0.740 | +2.0 | 1.43 | +1.0 |
| NCAAB total | 80–85 | 792 | 525 | 0.823 | 0.808 | +1.5 | 1.14 | +0.2 |
| NCAAB total | 85–90 | 1,182 | 625 | 0.851 | 0.858 | −0.7 | −0.62 | −2.1 |
| NHL points NO | 70–80 | 493 | 107 | 0.738 | 0.738 | +0.1 | 0.03 | −0.8 |
| NHL points NO | 80–85 | 385 | 106 | 0.875 | 0.814 | **+6.2** | **3.04** | +5.3 |
| NHL points NO | 85–90 | 512 | 109 | 0.863 | 0.862 | +0.1 | 0.04 | −0.7 |

**Pooled:** 17,089 legs, hit 0.816 vs mid 0.811, Brier 0.1472 at the mid vs 0.1471 at the ask.

**Caveats.**
- The tracker's NBA YES props are standard series, not `*PROT`. On placed tickets, `*PROT` YES under 96c ran 8–16 pp below its ask (CLA-796 cert table). **So the 70–90c multiplier legs must come from game lines and team totals, never from YES props.** Player NO legs are also barred by the standing order against NO ceiling traps.
- The NHL points NO cell is a multiple-testing lead for Maya, not a selector.

### 3.6 T6: builder replay on tracker legs (F1 as a selection rule)

**Setup.**
- Per date (Dec 3–26), the pool is tracker legs at the 30 min quote, width 1–5c, mid in [rule floor, 0.99].
- Greedy add in rule order until Π(1/ask) ≥ M, with one leg per entity and at most 4 legs per game.
- **Fair share** = Π(mid/ask). The win probability at the mid is fair share / M.
- **Misses** are realized misses per ticket against Σ(1 − mid), with a date-clustered z. This checks for adverse selection.

| Rung | Rule | Dates feasible | Legs | Mean ask | Realized M | Fair share | Expected misses | Realized misses | z |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 100x | A: mid descending | 14 | 153.4 | 0.967 | 105 | 0.184 | 6.34 | 6.43 | 0.14 |
| 100x | **B: ρ descending** | 21 | **14.5** | 0.717 | 118 | **0.889** | 4.14 | 4.19 | 0.17 |
| 100x | C: ρ, floor 85c | 19 | 32.6 | 0.866 | 106 | 0.824 | 4.51 | 4.26 | −0.55 |
| 100x | D: mid, floor 90c | 10 | 173.6 | 0.972 | 104 | 0.148 | 6.54 | 6.80 | 0.34 |
| 250x | A | 12 | 176.3 | 0.967 | 272 | 0.132 | 7.55 | 8.17 | 0.73 |
| 250x | **B** | 20 | **17.2** | 0.714 | 322 | **0.886** | 4.99 | 5.25 | 1.06 |
| 250x | C | 19 | 39.8 | 0.869 | 260 | 0.788 | 5.39 | 5.26 | −0.27 |
| 250x | D | 5 | 221.0 | 0.974 | 261 | 0.099 | 7.98 | 7.20 | −0.50 |
| 500x | A | 11 | 185.5 | 0.964 | 564 | 0.123 | 8.31 | 9.36 | 1.11 |
| 500x | **B** | 20 | **19.2** | 0.715 | 618 | **0.874** | 5.55 | 5.80 | 0.83 |
| 500x | C | 19 | 45.6 | 0.871 | 529 | 0.757 | 6.09 | 6.00 | −0.19 |
| 500x | D | 3 | 253.0 | 0.975 | 509 | 0.056 | 9.24 | 7.00 | −1.71 |
| 1000x | A | 8 | 202.6 | 0.964 | 1,047 | 0.106 | 9.12 | 9.50 | 0.29 |
| 1000x | **B** | 19 | **21.4** | 0.716 | 1,265 | **0.861** | 6.18 | 6.26 | 0.27 |
| 1000x | C | 19 | 51.3 | 0.873 | 1,039 | 0.725 | 6.77 | 6.47 | −0.57 |
| 1000x | D | 2 | 292.5 | 0.977 | 1,026 | 0.021 | 10.63 | 7.50 | −1.40 |

About 40–45% of B's and C's legs are NCAAB.

**Without NCAAB:**

| Rung | Rule | Dates | Legs | Fair share | Expected misses | Realized misses | z |
|---|---|---:|---:|---:|---:|---:|---:|
| 100x | B | 17 | 14.1 | 0.906 | 4.10 | 4.12 | 0.04 |
| 100x | C | 12 | 32.2 | 0.830 | 4.51 | 4.08 | −0.78 |
| 1000x | B | 14 | 21.1 | 0.862 | 6.13 | 6.07 | −0.11 |
| 1000x | C | 10 | 50.5 | 0.742 | 6.78 | 6.10 | −0.71 |
| 100x | A | 1 | 81.0 | 0.467 | 5.18 | 6.00 | |

**Reading.**
- The fair-share gaps follow from the prices (Π mid/ask), so they are arithmetic, not luck.
- The empirical content is the miss columns. Legs chosen for cheap multiplier miss exactly as their mids say, in every rule and rung (all |z| ≤ 1.71). So there is no hidden adverse selection in the 70–85c legs.
- The all-hit count cannot be tested: 1 observed (C at 100x) against 0.51 expected across all B and C tickets. This is a structural limit; any 100x+ ticket wins under 1% of the time.
- **Mid order (A, D) is not just worse. It is usually infeasible:** it needs 150–290 legs, and the entity and game caps run out first.

### 3.7 T7: does the RFQ maker charge by leg or by multiple? (F1)

This is an OLS of ln eff on ln(posted multiple) and leg count n, where eff = (payout/stake) × Π ask. The sample is 111 fills over 5 dates (Dec 23–28, prices only), with a date-cluster sandwich SE.

| Term | Coefficient | SE | z |
|---|---:|---:|---:|
| Constant | 1.004 | | |
| ln M | −0.339 | 0.107 | −3.17 |
| n (legs) | +0.0036 | 0.0027 | 1.34 |

The correlation between ln M and n is 0.66.

**Reading.**
- The RFQ markup scales with the **multiple**: eff ≈ 2.73 · M^−0.34 · e^(0.0036 n).
- At a fixed multiple, extra legs earn back only +0.36% each, against the 1.5% half-spread they cost. Full pass-through is rejected at z ≈ 4.2. The maker effectively prices off the asks.
- So cutting legs at a fixed rung keeps about 1.1% of win probability per leg removed (1.5% − 0.36%).
- **Caveat:** 5 clusters make the SE fragile. The direction agrees with CLA-187 (leg count is a proxy for the multiple). Treat b_n ≤ 0.005 as the working value and re-estimate on every new fill (promotion criterion P3).

### 3.8 T8: today's pool (12:08 PT Dec 28, prices only)

**Eligibility.**
- Not NCAAB, and a bid present.
- `*PROT` YES: ask ≥ 96c and width ≤ 4c (6 of 130 NBA and 0 of 15 NFL `*PROT` legs pass).
- Everything else ≤ 4c wide.
- That leaves 77 legs. One leg per `event_ticker|player` and at most 3 per game gives 51 slots.
- The pool is built at `--min-price 0.80`, so no leg is under 80c.

| Rule | Target | Reached | Legs | Posted M | P(win) at mid | Fair share | RFQ eff (T7 model) |
|---|---:|---|---:|---:|---:|---:|---:|
| Mid descending | 100x | No | 51 | 54.9x | 1.06% | 0.581 | 0.84 |
| **ρ descending** | **100x** | **Yes** | **42** | **100.1x** | **0.68%** | **0.682** | **0.67** |
| ρ descending | 250x / 500x / 1000x | No | 51 | 125.2x | 0.47% | 0.584 | 0.64 |

The ρ-ordered 100x ticket's leg mix:

| Sport | Leg type | Legs |
|---|---|---:|
| NHL | spread NO | 18 |
| NHL | team total YES | 5 |
| NHL | team total NO | 2 |
| NCAAF | spread NO | 5 |
| NCAAF | moneyline YES | 2 |
| NCAAF | team total NO | 1 |
| NBA | spread NO | 3 |
| NBA | team total YES | 3 |
| NBA | team total NO | 1 |
| NBA | `*PROT` YES floor | 1 |
| NFL | spread NO | 1 |

The mid-ordered build used 3 `*PROT` anchors, 4 NBA spread NO legs and 18 NHL spread NO legs, and still reached only 54.9x.

**Reading.**
- At this snapshot, **250x and above cannot be built** within the rules (CLA-774 found the same: caps make 50x+ hard).
- The 100x rung is reachable only in ρ order, and only with 42 legs, because the pool's 80c floor forbids the 70–80c legs that make B efficient.
- Even then, its tax T = −ln(0.682) = 0.383 is over the R3 budget of 0.35. **So R3 would skip this rung today.**
- The legs are listed by `cla809_rho_builder_shadow.py` (unexecuted); the jq replay is in the README.

### 3.9 T9: Dabble

32 sixteen-leg slips (512 legs) have mean no-vig p 0.641 and hit 0.623 (CLA-716 and CLA-796 already covered this calibration). The 315 legs with Dabble decimals show mean ln(p × decimal) of:

| No-vig p band | Legs | Mean ln(p × decimal) |
|---|---:|---:|
| < 0.55 | 44 | −0.008 |
| 0.55–0.65 | 141 | +0.006 |
| 0.65–0.75 | 95 | +0.017 |
| 0.75+ | 35 | +0.019 |

There is no band where the price tax per unit of multiplier blows up, as it does on Kalshi at 97c+. Dabble's count is fixed at 16, so **P(win) = Π p and the order is p descending** (R2).

Worked example: with 16 legs at the sample mean p of 0.641, P(all hit) = 0.641^16 = 0.081%. Each leg moved from p 0.64 to 0.70 multiplies that by 1.094.

---

## 4. Leg-selection rules (explicit)

### 4.1 Feature definitions (all at the placement re-quote, point in time)

| Feature | Definition |
|---|---|
| `ask`, `bid` | Side ask and bid at the quote used for placement. The quote must be at least 10 minutes before the scheduled start. |
| `width_c` | round((ask − bid) × 100). Round before comparing (the CLA-699 float trap). |
| `mid` | (ask + bid)/2. If there is no bid, the leg is ineligible for Kalshi builds. |
| `p_hat` | mid, minus any certified class haircut (CLA-796 cert table). Currently 0 for game lines and team totals, and 0 for `*PROT` YES at 96c+ and ≤ 4c wide. |
| `rho` | ln(1/ask) / ln(1/p_hat) |
| `tax` | ln(ask/mid) |
| `entity` | Player × stat × game for props; event ticker for game lines (one leg per entity) |
| `T` | Σ tax over the ticket |
| `lnM` | Σ ln(1/ask) over the ticket |
| `E` | CLA-716 edge budget, Σ ln(p_hat/mid) |

### 4.2 Vetoes (any one excludes the leg)

| Code | Condition | Source |
|---|---|---|
| V_SPORT | Not one of the six core sports | Standing order |
| V_NCAAB | NCAAB on a live ticket | Standing order |
| V_YES_PROP_NOT_PROT | A YES player prop that is not a `*PROT` series | Standing order |
| V_PROT_LT96 | `*PROT` YES ask < 0.96 | CLA-276/716/781/796 |
| V_PROT_WIDE | `*PROT` YES width_c > 4 | CLA-701/716 |
| V_NO_CEILING | A player NO ceiling | Standing order |
| V_WIDE | Any other leg with width_c > 4 | CLA-781 (5c); 4c for symmetry with anchors |
| V_97_WIDE | Non-anchor leg with ask ≥ 0.97 and width_c ≥ 2 (ρ < 0.75) | T3, **new** |
| V_LADDER | Entity mids non-monotone at the snapshot: re-quote first; veto if it persists | T2, **new** |
| V_TIGHTER_RUNG | Safer rung at its cap: switch player; never drop to a tighter rung | Standing order |

### 4.3 Inclusion and ordering

**Anchors (fixed count, R2/R4).**
- Take 1 to 3 `*PROT` YES legs that pass the vetoes, in descending p_hat order, breaking ties on narrower width.
- Default to 1 for rungs of 250x and up, where each anchor's κ of about 0.26 matters most.
- Blaine's request overrides this count.

**Multiplier legs (fixed multiple, R1).**
- Take eligible game lines and team totals in descending ρ order. Add independent extreme tail boosters only after their booster vetting (goalies, xG, referees).
- Stop at Π(1/ask) ≥ M.
- Live floor: mid ≥ 0.80, the current pool floor. Shadow floor: 0.70 (R8).

**Caps.**
- One leg per entity.
- At most 3 legs per game.
- Booster game exclusivity (CLA-380).
- At most 3 open tickets per leg per wave (CLA-716).

**Ticket gates.**
- T ≤ 0.35 (R3).
- E ≥ −0.05 (CLA-716).
- Long-ticket gate: more than 20 legs only if every leg is a clean class (CLA-716).
- If a gate fails, skip the rung. Never relax a veto to reach it.

### 4.4 Pseudocode

```
legs = [l for l in pool if not any_veto(l)]                 # §4.2
for l in legs: l.mid=(l.ask+l.bid)/2; l.p_hat=l.mid-haircut(l); l.rho=ln(1/l.ask)/ln(1/l.p_hat)
for M in requested_rungs:                                   # e.g. 100, 250, 500, 1000
    t = Ticket()
    add_in_order(t, sort(anchors(legs), key=-p_hat), limit=n_anchor(M))   # fixed count
    add_in_order(t, sort(non_anchors(legs), key=-rho), until=lnM >= ln(M)) # fixed multiple
    if t.lnM < ln(M) or t.T > 0.35 or t.E < -0.05 or long_ticket_gate_fails(t): emit SKIP(M)
    else: emit SHADOW(t)          # live only on Blaine's explicit request, through fast_parlay_placer
dabble = top16(sort(eligible_dabble_legs, key=-p_novig), one_per_player=True)  # exactly 16
```

`cla809_rho_builder_shadow.py` implements this for Kalshi pools. It is **not executed**.

### 4.5 Shadow-output schema `cla809.rho_builder_shadow.v1`

One JSON row per (pool snapshot, rule, rung):

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla809.rho_builder_shadow.v1` |
| `pool_generated` | ISO str | Pool `generated_pt` |
| `rule` | `rho` \| `mid` | Builder order (`mid` = CLA-716 control) |
| `rung` | int | Target M |
| `reached` | bool | Posted M ≥ rung |
| `within_tax_budget` | bool | spread_tax ≤ 0.35 |
| `n_legs`, `n_anchor` | int | Leg counts |
| `posted_mult` | float | Π(1/ask) |
| `p_win_mid` | float | Π mid |
| `spread_tax`, `fair_share` | float | T and exp(−T) |
| `eligible_legs`, `veto_counts` | int, object | Pool funnel |
| `legs` | [str] | `ticker:side` |

The forward scorer appends, after settlement (only for dates Blaine has unsealed): `misses`, `exp_misses` = Σ(1 − mid), `all_hit`, and the fill's `payout/stake` if one was placed.

---

## 5. Worked examples

**1. A 1000x rung, three ways** (T4/T6 averages, $2.50 stake, RFQ efficiency from the T7 model):

| Build | Legs | Fair share | RFQ eff | P(win) | Expected return per $2.50 |
|---|---:|---:|---:|---:|---:|
| Placed style (about 87c legs, average widths) | 51 | 0.446 | 0.315 | 0.045% | $2.50 × 0.315 × 0.446 = **$0.35** |
| C: ρ with an 85c floor (tight legs) | 51 | 0.725 | 0.315 | 0.073% | **$0.57** |
| B: ρ with a 70c floor | 21 | 0.861 | 0.283 | 0.086% | **$0.61** |

Every version loses money at 1000x, because the RFQ markup at that multiple (eff about 0.3) dominates. That agrees with CLA-798 (median eff 0.33 above 100 legs). **The rule improves the chance of winning about 1.9x at the same rung, but it does not make 1000x tickets profitable.** That is why R3 and the T7 efficiency belong in the go/no-go for any rung.

**2. An anchor's cost.** A `*PROT` YES leg at 96c ask and 94c bid (2c wide, mid 0.95):
- buys ln(1/0.96) = 0.041 of ln M;
- costs ln(0.96/0.95) = 0.0105 of win probability (κ 0.26);
- at 1c wide (bid 95c, mid 0.955), the tax is 0.0052 and κ falls to 0.13.

An NHL spread NO leg at 80c ask and 79c bid buys 0.223 of ln M for a tax of 0.0063 (κ 0.028). **The first anchor costs about 1% of the ticket's win probability; every extra one costs another 1%.**

**3. Today's 100x request** (12:08 PT pool, prices only):
- The ρ build needs 42 legs (1 `*PROT` anchor, 18 NHL spread NO, 5 NCAAF spread NO, and so on) and posts 100.1x.
- P(win) at mid is 0.68% and fair share 0.68, so T is 0.38, **over the 0.35 budget: SKIP under R3.**
- The mid-order build cannot reach 100x.
- If Blaine asks for 100x anyway, the ρ build is the least bad. He sees T = 0.38 before placing.

**4. Horizon.** A 93c NCAAF spread NO leg chosen at 9 AM PT for a 5 PM PT start is re-quoted at placement at 91c ask / 90c bid. It stays in the build and is scored at mid 0.905, not 0.925, and its ρ is recomputed. If the mid had fallen below the floor, it would be dropped for that reason (floor), not because it moved.

**5. Dabble 16.** Take the 16 highest no-vig p legs (one per player). Do not swap a 0.72 leg for a 0.66 leg to diversify games: CLA-401 retired the game cap, and the swap cuts P(all 16) by 8.3%. Blaine places the slip himself. On NHL slates, wait for the 2:30 PM goalie and injury reports.

---

## 6. Promotion criteria (Devon builds, Maya audits)

Nothing here changes live tickets until Blaine has seen it and says yes.

- **P1, forward calibration of ρ-selected legs.** On each forward date Blaine unseals, log every shadow ticket. Promote R1 only if the pooled realized-minus-expected misses of ρ-selected non-anchor legs sit within ±1 pp per leg with a game-clustered |z| < 2 over at least 1,500 legs and 10 dates, **and** a forward t ≥ 3.0 on the paired difference in per-leg log score between the ρ build and the mid build at equal M. (If the misses match and the leg counts differ, the log-score gap is the tax, so this test mostly confirms calibration.)
- **P2, the 70c floor (R8).** Paper-test single contracts at 70–80c on game lines and team totals in non-NCAAB sports first. A Wilson lower bound on hit − mid of at least −2 pp is required before any pool change. NFL, NCAAF and MLB need their own 300 legs each, because none are graded here.
- **P3, RFQ check.** Re-estimate b_n on every new fill. If b_n ≥ 0.01 (z ≥ 2), the maker is refunding the spread and R1's benefit shrinks. In that case keep R1 as a tie-breaker only.
- **P4, NHL points NO 80–85c lead (T5).** Route to Maya. It is one cell of 15, and player NO legs are barred live anyway. Research only.
- **Ledger and holdout.** Count every variant in `multiple_testing_ledger.jsonl` (108 cells this pass). Keep one untouched holdout.

---

## 7. EE² expansion (brief)

- **Horizontal:** R1 applies to every Kalshi rung and sport. Dabble is a fixed-K problem, so R2 applies there. NCAAB stays research-only.
- **Vertical:** pool floor (data) → p̂ = mid (calibration) → ρ order (selection) → T and eff (RFQ pricing) → re-quote (placement) → misses vs Σ(1 − mid) (audit).
- **Mirror:** the cheapest legs per unit of multiplier are the tightest, lowest-priced calibrated legs. The dearest are the 97–99c legs, which "feel safe" and do almost nothing for the multiplier.
- **Second-order:** if makers start pricing off mids (b_n → 0.015), R1's gain disappears. P3 watches for that.
- **Automation:** run the shadow builder against every prewarm refresh (every 15 minutes) and log the rows. That is a zero-Grok monitor.

---

## 8. Limits

- Every number comes from inline jq. The Python port is unexecuted.
- The fill regression has only 5 date clusters.
- The tracker grades only NBA props, NHL points and NCAAB lines.
- All-hit outcomes are too rare to test directly at 100x+.
- T4 imputes placed-leg widths from tracker averages.
- The 12:08 pool reading is a single snapshot.
