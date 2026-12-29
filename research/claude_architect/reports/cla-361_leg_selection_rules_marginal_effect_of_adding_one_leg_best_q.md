# CLA-361: Leg-selection rules from the marginal effect of adding one leg (best quote)

Worker 7, 2026-12-27, about 7:52–8:30 PM PT. Reference input: `research/discovery/all_sport_booster_universe.md` (GB-145, section 3 table "Marginal effect of adding one leg (best quote)"). This builds on CLA-176, CLA-207, CLA-266 and CLA-302, which already measured the **price** side of an added leg. This brief turns that into leg-selection rules and adds the **hit-probability** side: what one more leg costs in survival, by ask band, class, reuse and position, on real placed tickets and on the tracked candidate panel.

Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. NCAAB is reported for research but stays excluded from live Kalshi tickets. Research and shadow output only: no database was opened, no order or RFQ was sent, no production file was edited, nothing was committed.

**Holdout.** No result for any game dated December 27 or later was read. All graded data end on December 26.

**How it was run.** `python3` is refused in this runner. Every number below comes from single-line inline `jq` programs on files already on disk; they and their inputs are listed in `research/claude_architect/reports/CLA-361_scripts/README.md`. The Python in section 8 is a spec and **has not been executed**.

---

## 1. Summary

The GB-145 table answers "how much payout does one more leg buy". The leg-selection question is the other half: "how much survival does it cost, and which leg costs least for the payout we still need". Five findings.

1. **Once Blaine fixes the rung, the number of legs is set by the price model, not by the leg.** Paid price ≈ product of asks + a dollar floor `f` (CLA-266; walk-forward `f` = $0.001525 entering December 27). To be paid `T`, a ticket needs a posted multiple of `1/(1/T − f)`: **118x for 100X, 404x for 250X, 2,105x for 500X; 1000X sits above the cap of 656x**. Every leg either moves the ticket toward that number or is surplus. A surplus leg buys almost nothing and costs its full miss probability.

2. **Surplus legs were rare on real tickets.** Using each ticket's own fill (known at the RFQ, before acceptance), only **193 of 5,784 placed ticket-legs (3.3%)** could have been removed while keeping 95% of the paid multiple (162 tickets, November 30 – December 26). They hit 93.3% at a 93.6c mean ask. Removing them changes nothing: 2 wins before and after. **Tickets lose because of the level of the legs, not the last leg**: the average ticket carried 36 legs and missed 5.6 of them. Expected wins at the ask were 5.71, at ask − 1c 4.95; realized wins were 2.

3. **The cheapest survival per unit of multiplier is in the 85–95c band; 96c+ legs are an expensive way to add multiplier.** On 12,767 tracked NBA/NHL candidate legs (18 days) the realized efficiency `kappa_real = ln(ask)/ln(hit)` was 0.97 at 85–90c and 0.95 at 90–95c, **0.77 at 95–98c and 0.31 at 98c+**. The ordering held in both halves of the sample and in NCAAB (0.90 / 0.87 / 0.73 / 0.63). At 250X that is a survival of about 0.19% with 85–95c fillers against 0.046% with 95–98c fillers. The mid stays the right leg probability: a walk-forward band offset on top of the mid did not improve Brier (section 5.3).

4. **Reused legs ran under their ask; single-use legs did not.** Ex-NCAAB, a leg carried by one ticket on its slate hit +0.7 pp against its ask (n 1,428), a leg carried by two or more tickets hit −2.2 pp (n 950). Difference −2.9 pp, date-clustered SE 1.7, 11 days: **a shadow lead, not a rule.** It is the leg-level reason for an exposure cap, and it agrees with CLA-302 (legs that reach the biggest tickets miss by the same margin on their small tickets).

5. **Protected YES floors under 96c remain the weakest class on real tickets.** `PROT_YES` ticket-legs hit 81.4% against an 88.2c ask (−6.8 pp, SE 1.5, n 622; unique legs on only 3 days). This repeats CLA-296/CLA-207. Nothing in this brief suggests relaxing the existing 96c+ requirement for `*PROT` YES anchors.

**What to change.** Nothing goes live without Blaine's approval. Recommended shadow fields for the pre-bet receipt (section 7): `need_posted(T)`, `surplus_ln`, per-leg `kappa_mid`, `kappa_eff` (with the same-game credit), `reuse_count` and an admission verdict. Rules R1–R12 in section 6 are written so the placer can compute them from the pool and the RFQ quote alone.

---

## 2. Inputs

| Input | Rows used | Dates | Use |
|---|---|---|---|
| `CLA-176_scripts/tl.jsonl` | 5,784 ticket-legs on 162 fully priced, fully graded core-sport tickets with a recorded fill | Placed Nov 30 – Dec 26, 16 days | Pruning replay, leg-level gaps, reuse, position, class |
| `CLA-079_scripts/obs.jsonl` | 341 all-core fills at 20x posted or more (for the floor); fill price `P` and target for the 162 tickets | Oct 21 – Dec 26 | Walk-forward floor, fill price, target |
| `CLA-103_scripts/panel_trk.jsonl` | 12,767 tracked NBA/NHL legs and 10,022 NCAAB legs, ask 70–99.5c, quote no wider than 5c, mid present | Dec 3 – Dec 25, 18–19 days | Band drag per unit of multiplier, walk-forward offset test |
| `CLA-088_scripts/legs_all.jsonl` | 1,040 graded legs on 67 Dabble 16-leg slips (49 complete) | Nov 12 – Dec 25 | Dabble leg calibration |
| `research/discovery/all_sport_booster_universe.md` | GB-145 RFQ table | Dec 26 | Same-game credit 0.92–0.96, independent legs 0.99–1.01 |

Data caveats.

- The placed-ticket set includes NCAAB legs and standard (non-`*PROT`) YES player props from before the current standing orders. Rules below exclude both; the evidence uses them only where stated.
- Only 2 of the 162 tickets won. Ticket-level win rates cannot discriminate between rules at this sample size; the leg-level and tracked-panel results carry the inference.
- The tracked panel has no `*PROT` quotes, no NFL, NCAAF or MLB and no game-line legs outside NCAAB (CLA-266 trap). NFL, NCAAF and MLB thresholds below are carried over from NBA/NHL and flagged as such.

---

## 3. Definitions

Prices are dollars per $1 contract. `ln` is the natural log.

| Symbol | Definition |
|---|---|
| `a` | Candidate leg's ask (the side being bought). |
| `m` | Candidate's mid, `(bid + ask)/2`. For a `*PROT` YES leg: the standard twin's mid when quoted with width at most 5c, otherwise its own mid (CLA-302: own mid within 0.45c of the twin on average). |
| `p_hat` | `min(m, a)`. The leg probability. CLA-184/CLA-273: the mid is calibrated in every disagreement band; CLA-266: shrinking toward a model made Brier worse. |
| `A` | Product of the asks already on the ticket. Posted multiple is `1/A`. |
| `f` | Dollar floor: walk-forward median of (fill price − product of asks) on all-core fills at 20x posted or more from earlier days. $0.001525 entering December 27 (file `wf_floor_by_day.jsonl`; it ranged $0.00159–0.00170 through December). |
| `T` | Target paid multiple of the rung (100, 250, 500, 1000). |
| `need_posted(T)` | `1/(1/T − f)` when `1/T > f`; else the target is above the cap `1/f` (`TARGET_ABOVE_CAP`). |
| `gap_ln` | `ln(need_posted) − ln(1/A)`: log multiple still missing. Negative means surplus. |
| `credit_sg` | Payout credit of an added leg relative to `1/a`: 1.00 if no other leg from its game is on the ticket, 0.94 if one is (GB-145: same-game legs paid 92–96%). |
| `gain_ln` | `ln(1/a) + ln(credit_sg)`: log posted multiple the leg actually buys. |
| `kappa_mid` | `ln(a)/ln(p_hat)` = log payout per log survival at fair credit (CLA-176). 1.0 means the leg is priced at its probability. |
| `kappa_eff` | `gain_ln / (−ln p_hat)`: the same with the same-game credit. |
| `kappa_real` | `ln(mean ask)/ln(realized hit)` in a cell: the realized version. |
| `drag_per_lnX` | `ln(hit/ask)/ln(1/ask)`: log survival lost against fair, per unit of log multiple bought. Survival of a ticket built at posted `X` from one band is `X^(−1/kappa_real)`. |
| `reuse_count` | Number of tickets in the current wave that already carry this exact leg (ticker + side). |
| Surplus leg | A leg that can be removed while the modeled paid multiple stays at 95% or more of the target (or of the fill). |

### 3.1 Why the target fixes the leg count

Paid multiple ≈ `1/(A + f)`. Setting it to `T` gives `A = 1/T − f`. With `f` = $0.001525:

| Rung | Cap check `1/T` vs `f` | Posted needed | Legs if all at 90c | Legs if all at 96c | Legs if all at 98.5c |
|---|---|---|---|---|---|
| 100X | 0.0100 > f | **118x** | 45.3 | 116.9 | 315.7 |
| 250X | 0.0040 > f | **404x** | 57.0 | 147.0 | 397.1 |
| 500X | 0.0020 > f | **2,105x** | 72.6 | 187.5 | 506.3 |
| 1000X | 0.0010 < f | above cap (656x) | n/a | n/a | n/a |

Ticket survival at that posted multiple for a build whose legs all run at the same realized efficiency:

| Rung | `kappa` 1.00 (fair) | 0.96 (85–95c realized) | 0.78 (95–98c realized) | 0.31 (98c+ realized, NBA) |
|---|---|---|---|---|
| 100X | 0.85% | 0.70% | 0.22% | ~0% |
| 250X | 0.25% | 0.19% | 0.046% | ~0% |
| 500X | 0.048% | 0.035% | 0.005% | ~0% |

These are ticket survival probabilities with all legs independent and no free miss. CLA-207 found no placed ticket ever received a free miss (all 33 fully graded one-miss fills paid $0), so no one-miss discount is applied.

---

## 4. Ticket-level replay: is the last leg the problem?

### 4.1 Pruning with the walk-forward floor

For each of the 162 tickets, legs were removed in a fixed order whenever the modeled paid multiple `1/(A_after + f)` stayed at 95% or more of the actual fill multiple `1/P`. Five orders were tried. `f` is the walk-forward floor for the placement day.

| Posted band | Tickets | Legs | Wins | Exp. wins at ask − 1c | H: legs kept | H: exp. wins | H: wins | POS | SG | PROT | LOW |
|---|---|---|---|---|---|---|---|---|---|---|---|
| under 100x | 51 | 1,342 | 2 | 4.735 | 1,168 | 5.089 | 2 | 1,229 / 5.080 / 2 | 1,188 / 5.094 / 2 | 1,169 / 5.088 / 2 | 1,258 / 5.080 / 2 |
| 100–1,000x | 67 | 2,487 | 0 | 0.197 | 2,328 | 0.259 | 0 | 2,375 / 0.263 / 0 | 2,349 / 0.260 / 0 | 2,346 / 0.258 / 0 | 2,415 / 0.263 / 0 |
| 1,000–10,000x | 42 | 1,734 | 0 | 0.015 | 1,628 | 0.026 | 0 | 1,658 / 0.028 / 0 | 1,641 / 0.028 / 0 | 1,640 / 0.028 / 0 | 1,682 / 0.028 / 0 |
| 10,000x+ | 2 | 221 | 0 | 0.000 | 221 | 0.000 | 0 | 221 / 0 / 0 | 221 / 0 / 0 | 221 / 0 / 0 | 221 / 0 / 0 |
| **All** | **162** | **5,784** | **2** | **4.946** | **5,345** | **5.374** | **2** | 5,483 / 5.371 / 2 | 5,399 / 5.383 / 2 | 5,376 / 5.374 / 2 | 5,576 / 5.371 / 2 |

Order key: H highest ask first, POS last-submitted first, SG most same-game first, PROT protected floors first, LOW lowest ask first. Cells for the other orders are legs kept / expected wins / realized wins.

The walk-forward floor is too harsh on tickets that filled near the product of asks (CLA-266: worse above 3,000x posted; NBA-only tickets filled cheaper in CLA-302), so it allows little pruning exactly where the tickets were most over-built. The second replay fixes that.

### 4.2 Pruning with each ticket's own quote

Here `f_t = P − A` from the ticket's own fill. This is known when the RFQ quote arrives, before accepting it.

| Posted band | Tickets | Median `f_t` | Legs | Surplus legs | Their hits | Their mean ask | Exp. wins at ask before / after | Wins before / after | Return on $ staked before / after |
|---|---|---|---|---|---|---|---|---|---|
| under 100x | 51 | $0.00432 | 1,342 | 32 | 32 | 0.957 | 5.402 / 5.459 | 2 / 2 | $9 / $9 on $69 |
| 100–1,000x | 67 | $0.00208 | 2,487 | 44 | 40 | 0.946 | 0.288 / 0.296 | 0 / 0 | $0 / $0 on $93 |
| 1,000x+ | 44 | $0.00099 | 1,955 | 117 | 108 | 0.926 | 0.023 / 0.026 | 0 / 0 | $0 / $0 on $56 |
| **All** | **162** | $0.00150 | **5,784** | **193 (3.3%)** | **180 (93.3%)** | 0.936 | 5.713 / 5.781 | 2 / 2 | $9 / $9 on $218 |

Reading: the real tickets were not padded with surplus legs at their own fill prices. The few surplus legs were high-ask legs that mostly hit. Removing them would have raised the expected win count by 1.2% and changed no realized result.

### 4.3 Target-based pruning

For the 132 tickets with a numeric target, legs were removed (highest ask first) while posted stayed above `need_posted(T)` at the walk-forward floor (targets above the cap were replaced with `0.95/f`).

| Group | Tickets | Above cap | Legs before / after | Surplus share | Median posted | Median `need_posted` | Wins before / after | Tickets with ≤ 1 miss before / after |
|---|---|---|---|---|---|---|---|---|
| Target under 500 | 73 | 0 | 2,472 / 2,182 | 11.7% | 116x | 112x | 0 / 0 | 5 / 7 |
| Target 500+ | 59 | 30 | 2,473 / 2,396 | 3.1% | 1,016x | 5,449x | 1 / 1 | 2 / 2 |

At the floor model, half of the 500X/1000X tickets were *under*-built (median posted 1,016x against 5,449x needed), yet they filled at a median 500x. The floor is a median across fills; individual fills vary from about zero to $0.0038 (CLA-266). So `need_posted` is a planning number, and the RFQ quote is the final check (rule R2).

### 4.4 Which leg loses a ticket

Of 162 tickets, 12 had at most one miss: 2 won and 10 lost by exactly one leg. Those 10 pivotal misses:

| Class | Count | Asks | Note |
|---|---|---|---|
| Standard YES player prop (no `*PROT`) | 5 | 0.58, 0.83, 0.91, 0.92, 0.96 | Now barred: YES player props must be `*PROT` |
| NHL player NO (points, assists) | 2 | 0.88, 0.90 | Both reused on 2–4 tickets |
| NBA player NO (steals) | 1 | 0.86 | Same-game count 18 |
| NCAAB spread / total | 2 | 0.82, 0.89 | Now excluded |

Every other losing ticket had at least two misses (mean 5.6). A single-leg veto cannot rescue a 36-leg ticket; only the level of the legs can.

---

## 5. Leg-level evidence: survival cost by band, class, reuse and position

### 5.1 Placed ticket-legs (Nov 30 – Dec 26)

Ticket-leg rows (a leg on several tickets counts several times); asks under 99.5c. Date-clustered SE.

| Cut | Cell | n | Ask | Hit | Hit − ask (pp) | SE (pp) |
|---|---|---|---|---|---|---|
| All | | 5,784 | 0.862 | 0.844 | −1.7 | 0.6 |
| Ask band | under 80c | 983 | 0.721 | 0.674 | −4.6 | 2.2 |
| | 80–90c | 2,453 | 0.858 | 0.854 | −0.4 | 0.8 |
| | 90–95c | 2,074 | 0.920 | 0.902 | −1.8 | 0.8 |
| | 95–98c | 268 | 0.955 | 0.933 | −2.2 | 1.7 |
| Class | PLAYER_NO | 2,934 | 0.867 | 0.861 | −0.6 | 0.8 |
| | TAIL_NO | 816 | 0.873 | 0.876 | +0.3 | 2.4 |
| | PROT_YES | 622 | 0.882 | 0.814 | **−6.8** | 1.5 |
| | PLAYER_YES_STD | 810 | 0.831 | 0.801 | −3.0 | 3.8 |
| | TOTAL_YES | 429 | 0.848 | 0.797 | −5.1 | 7.1 |
| | TEAM_YES | 173 | 0.817 | 0.844 | +2.7 | 4.7 |
| Submitted position (quartile of `i/(n−1)`) | first | 1,469 | 0.863 | 0.825 | −3.8 | 2.3 |
| | second | 1,383 | 0.865 | 0.860 | −0.6 | 2.2 |
| | third | 1,424 | 0.862 | 0.848 | −1.4 | 1.1 |
| | last | 1,508 | 0.856 | 0.845 | −1.0 | 1.4 |
| Legs from same game on ticket | 1 | 924 | 0.828 | 0.799 | −2.9 | 2.2 |
| | 2–3 | 1,224 | 0.833 | 0.835 | +0.2 | 1.2 |
| | 4–8 | 2,005 | 0.878 | 0.852 | −2.5 | 1.2 |
| | 9+ | 1,631 | 0.882 | 0.868 | −1.5 | 1.1 |

The last legs added to a ticket did **not** hit worse than the first (−1.0 against −3.8, both within noise). There is no "marginal leg is the weak leg" effect by build order. The solo-game row (−2.9) is mostly NCAAB, as CLA-176 found.

### 5.2 Unique legs: sport and reuse

Grouped by (placement day, ticker+side): 3,539 unique legs, hit 85.1% against an 85.7c ask (−0.6 pp).

| Cut | Cell | Unique legs | Ticket-legs | Ask | Hit | Hit − ask (pp) | Days |
|---|---|---|---|---|---|---|---|
| Sport | NBA | 1,997 | | 0.865 | 0.863 | −0.2 | 14 |
| | NHL | 712 | | 0.846 | 0.851 | +0.6 | 11 |
| | NFL | 210 | | 0.833 | 0.810 | −2.4 | 4 |
| | NCAAB (research only) | 620 | | 0.853 | 0.824 | −2.9 | 10 |
| Reuse on the slate | 1 ticket | 2,383 | 2,383 | 0.848 | 0.848 | 0.0 | 16 |
| | 2–3 tickets | 881 | 2,023 | 0.881 | 0.864 | −1.7 | 12 |
| | 4–8 tickets | 258 | 1,190 | 0.872 | 0.849 | −2.3 | 9 |
| | 9+ tickets | 17 | 188 | 0.773 | 0.647 | −12.6 | 1 |
| `*PROT` YES by ask | under 90c | 184 | | 0.828 | 0.761 | −6.7 | 3 |
| | 90–96c | 114 | | 0.923 | 0.851 | −7.3 | 3 |
| | 96c+ | 5 | | 0.962 | 1.000 | +3.8 | 2 |

Reuse contrast, ex-NCAAB, days with both kinds (11 days): single-use +0.7 pp (n 1,428), reused −2.2 pp (n 950), **difference −2.9 pp, SE 1.7 (z 1.7)**. Reused legs are 59% of ticket-legs but 33% of unique legs, so a reused miss kills several tickets at once: the ticket-leg gap (−1.7 pp) is three times the unique-leg gap (−0.6 pp).

### 5.3 Tracked candidates: survival drag per unit of multiplier

`CLA-103_scripts/panel_trk.jsonl`, ask 70–99.5c, quote width at most 5c. This is the candidate universe the builder picks from, so it is free of placement selection.

**NBA and NHL (12,767 legs, 18 days):**

| Ask band | n | Ask | Mid | Hit | Hit − ask (pp) | SE | Hit − mid (pp) | `kappa_real` | `drag_per_lnX` | Brier ask | Brier mid |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 70–80c | 3,505 | 0.748 | 0.740 | 0.755 | +0.7 | 0.8 | +1.5 | 1.03 | +0.032 | 0.1843 | 0.1846 |
| 80–85c | 2,339 | 0.821 | 0.813 | 0.812 | −0.9 | 1.2 | −0.1 | 0.95 | −0.058 | 0.1523 | 0.1522 |
| 85–90c | 2,819 | 0.871 | 0.863 | 0.867 | −0.4 | 0.7 | +0.4 | 0.97 | −0.032 | 0.1149 | 0.1149 |
| 90–95c | 2,821 | 0.919 | 0.910 | 0.915 | −0.4 | 0.5 | +0.4 | 0.95 | −0.055 | 0.0781 | 0.0781 |
| 95–98c | 1,023 | 0.959 | 0.949 | 0.947 | −1.2 | 0.7 | −0.2 | **0.77** | −0.303 | 0.0499 | 0.0497 |
| 98c+ | 260 | 0.983 | 0.970 | 0.946 | −3.7 | 0.9 | −2.4 | **0.31** | −2.177 | 0.0522 | 0.0513 |

**NCAAB (10,022 legs, 19 days; research only):** `kappa_real` 1.04 / 0.94 / 0.90 / 0.87 / 0.73 / 0.63 for the same bands; hit − mid between −0.4 and +1.6 pp in every band.

**Stability.** Split at December 14 (NBA/NHL first half 11 days, second half 7 days), `kappa_real` for 85–95c / 95–98c / 98c+: 0.96 / 0.73 / 0.25 and 0.97 / 0.82 / 0.38. NCAAB: 0.88 / 0.78 / 0.63 and 0.88 / 0.65 / 0.64. NBA alone: 0.95 / 0.78 / 0.31; NHL alone: 0.99 / 0.63 (n 72) / none.

**Why high-ask legs are inefficient even though they hit more.** A 98c leg buys `ln(1/0.98)` = 0.020 of log multiple. Its quote is typically 2–3c wide, so its mid sits 1–1.5c under the ask and it costs about 0.03 of log survival. It takes ten such legs to buy what two 90c legs buy, and the ten carry ten half-spreads. Per leg the 98c leg is far safer; per unit of multiplier it is far worse.

**Corroboration.** CLA-357 (same day, different extract: quoted NBA/NHL NO ceilings Dec 3–26) found the same shape with the same `drag_per_lnX` definition: about 0 at 85–94c and negative at 95c+ in both halves, and a walk-forward 85–94c band policy that cut 1.25 expected misses per 100x ticket (SE 0.56, shadow). Two independent cuts agree; neither reaches t 3.

**Walk-forward offset test.** For each NBA/NHL day from the fourth onward, an offset `Σ(y − m)/(n + 100)` fitted on earlier days was added to the mid for 95–98c and 98c+ legs separately.

| Band | Test legs | Days | Brier ask | Brier mid | Brier mid + offset | Paired difference vs mid (×1e4) | Days offset better |
|---|---|---|---|---|---|---|---|
| 95–98c | 909 | 15 | 0.05091 | 0.05066 | 0.05077 | +1.06 (worse) | 4 of 15 |
| 98c+ | 244 | 12 | 0.04762 | 0.04698 | 0.04672 | −2.61 | 7 of 12 |

The offset does not reliably beat the mid. So the probability stays `p_hat = min(m, a)`, and the high-ask penalty enters through `kappa`, not through a recalibration. The 98c+ cell (hit 2.4 pp under the mid on 260 legs) is a shadow lead for a dedicated test (P3 in section 9).

### 5.4 Dabble legs

1,040 graded legs on 67 Dabble 16-leg slips (Nov 12 – Dec 25), probability `pf` from the slip builder:

| `pf` band | n | Mean `pf` | Hit | Hit − `pf` (pp) | Slips |
|---|---|---|---|---|---|
| under 70% | 752 | 0.607 | 0.594 | −1.2 | 52 |
| 70–80% | 167 | 0.760 | 0.731 | −3.0 | 27 |
| 80–85% | 35 | 0.816 | 0.800 | −1.6 | 10 |
| 85–90% | 29 | 0.882 | 0.828 | −5.4 | 9 |
| 90%+ | 57 | 0.917 | 0.965 | +4.8 | 9 |
| All | 1,040 | 0.663 | 0.650 | −1.3 | 67 |

By league: NBA −3.5 pp (n 563), NHL +1.5 (n 439), NFL −1.8 (n 38). By side: "less" −3.4 pp (n 835), "more" +7.3 (n 205). Of 49 complete slips, none hit 16 of 16; the best hit 15 (one slip), the median 10.

Sixteen legs at 0.65 survive 0.10% of the time; at 0.85, 7.4%; at 0.90, 18.5%. On Dabble the marginal leg question is a swap question (the count is fixed), and the level dominates: every leg moved from 0.60 to 0.88 multiplies slip survival by 1.47. CLA-266 found no within-slip weakest-leg effect (weakest leg −10.9 pp, SE about 8), so the rule is about the admission floor, not about pruning one leg.

---

## 6. Leg-selection rules

Rules are evaluated in order. A leg that fails a hard veto never reaches the ranking step. "Shadow" means the rule writes its verdict to the receipt but does not change the ticket until Blaine approves.

### 6.1 Hard vetoes (existing standing orders, restated as checks)

| ID | Rule | Check |
|---|---|---|
| V1 | Core sports only | Series prefix in NBA, NFL, NHL, NCAAF, MLB (NCAAB research only). Reject soccer, tennis, UFC, darts, cricket, international basketball. |
| V2 | No NCAAB on live Kalshi tickets | Series starting `KXNCAAMB` or `KXNCAAWB` → `NCAAB_EXCLUDED`. |
| V3 | YES player props must be `*PROT` | YES side on a player-prop series without `PROT` in the series name → `YES_PLAYER_NEEDS_PROT`. NHL has no `*PROT` series, so NHL YES player props are not admissible. |
| V4 | Protected Picks on every ticket | Ticket-level: the collection and the protected flag must be set before RFQ. |
| V5 | No player NO ceiling traps; no tighter ceiling rung on the same player | If the safer rung for this player is at its exposure cap (R9), reject the tighter rung (`SWITCH_PLAYER`) and take the best candidate from a different player. CLA-305: switching players beat the tighter rung by 34 pp in replay. |
| V6 | One leg per player per ticket | Second leg on the same athlete → `SAME_PLAYER`. CLA-207 enforces this before any ordering comparison; CLA-282 measured stacked same-player legs at −3.8 pp. |
| V7 | Quote quality | Width over 5c → `WIDE_QUOTE` (CLA-125). Bid of zero → no mid → reject. |
| V8 | `*PROT` YES floor under 96c | `*PROT` YES with `p_hat` under 0.96 → `PROT_LT96` (CLA-296, CLA-297; this brief: −6.8 pp on 622 ticket-legs). |

### 6.2 Ticket planning

| ID | Rule | Formula |
|---|---|---|
| R1 | Compute the posted multiple the rung needs before choosing any leg | `need_posted(T) = 1/(1/T − f)`; `TARGET_ABOVE_CAP` if `1/T <= f`. With f = $0.001525: 118x, 404x, 2,105x, above cap. For an above-cap target, report the cap `1/f` (656x) and plan to `need_posted(0.95/f)` only if Blaine keeps the rung (CLA-302: 31 of 38 earlier 1000X-class targets fell short). |
| R2 | The RFQ quote is the final multiplier check | After the build, read every quote and take the best; if best paid `< 0.95·T`, add the next-ranked leg (R5) and re-quote; if paid `>= T` with legs to spare, remove surplus legs (R3). Never assume the posted product (GB-145 finding 4). |
| R3 | No surplus legs | When `gap_ln < 0` (posted beyond need), remove legs in order of lowest `kappa_eff` while posted stays above `need_posted`. A surplus leg costs its full miss probability and buys about `f·T` of credit. |
| R4 | Re-quote after any 99c+ leg | `MAKER_CHECK`: a 99–100c leg drove the best maker away twice in GB-145. |

### 6.3 Ranking the next leg (target-fill mode)

| ID | Rule | Threshold |
|---|---|---|
| R5 | Rank admissible candidates by `kappa_eff` | `kappa_eff = (ln(1/a) + ln(credit_sg)) / (−ln p_hat)`. Take the highest until `gap_ln <= 0`. Ties: higher `p_hat` first (hit probability beats payout). |
| R6 | Admission floor on efficiency | `kappa_eff >= 0.60` (the CLA-207 bottom label, which held forward). In practice this rejects most 98c+ legs (ask 0.983 with mid 0.970 gives 0.56) and almost every same-game addition with a wide quote. |
| R7 | Filler band | Legs whose job is to add multiplier come from **85–95c asks** with width at most 3c. On the tracked panel this band ran at `kappa_real` 0.95–0.97 against 0.77 at 95–98c and 0.31 at 98c+. |
| R8 | High-ask legs are anchors, not fillers | A 96c+ leg is admitted only as an anchor (protected star floor at 96c+, or a vetted independent tail-total/spread booster) and counts toward the anchor cap: at most 25% of the legs on a ticket at 96c+. Above that share, survival per unit of multiplier falls toward the 0.77 regime (section 3.1). |

### 6.4 Exposure and independence

| ID | Rule | Threshold |
|---|---|---|
| R9 | Reuse cap per leg across a wave | A leg may sit on at most `max(2, ceil(0.25·W))` of the `W` tickets in a wave, and on at most 3 tickets of the same rung family. Shadow lead: reused legs ran −2.9 pp (SE 1.7) against single-use legs. When a leg is capped, take the next candidate from a **different player or game**, never the tighter rung on the same player (V5). |
| R10 | Same-game credit | A leg from a game already on the ticket gets `credit_sg` 0.94 in R5 (GB-145: 92–96% credit, two cases below 1.0 of the base). A same-game leg is admitted only if `kappa_eff >= 0.60` after the credit. |
| R11 | Per-game cap | At most 4 legs from one game on any ticket, and the game's legs must not all depend on one script (for example a star's points floor plus team total over plus spread). CLA-348: same-game NBA player legs are independent against the mid, so the cap is a price and concentration rule, not a hit-rate correction. |
| R12 | Independent tail-total/spread boosters | NHL NO Over 9.5/10.5 (goalies, xG and referees vetted), NBA and NFL/NCAAF extreme-total and spread NO legs, from **games not otherwise on the ticket**, at 85–95c with width at most 3c. These received 99–101% credit in GB-145, the best `kappa_eff` available. Vetting rules from CLA-341/CLA-343 apply (no NHL `*PROT` series; empty-net margins). |

### 6.5 Dabble 16-leg slips

| ID | Rule |
|---|---|
| D1 | Exactly 16 legs, always. The marginal decision is a swap: `dln_surv = ln(p_in/p_out)`. |
| D2 | Admission floor: `p_hat >= 0.80` where a Kalshi mid exists for the same line, otherwise the builder probability with the leg's league/side offset from the last 30 graded days (on the 67 slips, "less" legs ran 3.4 pp under the builder probability and NBA legs 3.5 pp under). Fill all 16 from the highest `p_hat` first. |
| D3 | One leg per player, at most 2 legs per game, and no two legs that need the same script. |
| D4 | NHL slates: finalize after goalie and injury reports (about 2:30 PM PT). |
| D5 | Swap only when `p_in − p_out >= 0.03` and the new leg passes D2–D3. CLA-266 found no reliable weakest-leg effect, so smaller swaps are noise. |

### 6.6 Audit

| ID | Rule |
|---|---|
| A1 | Pre-bet: write the immutable receipt (section 7) with every candidate's verdict, the ticket's `need_posted`, `gap_ln`, survival at `p_hat` and the reuse table. Never use `--skip-audit` on a live ticket. |
| A2 | Post-mortem: for each graded ticket record which legs missed, their verdict codes and whether the ticket was lost by one leg (pivotal) or by several. Section 4.4 is the template. |

---

## 7. Worked examples

All use f = $0.001525 and the leg quotes from the GB-145 snapshot (Dec 26) with assumed mids where the snapshot gave only the ask. They show the arithmetic, not recommendations for any slate.

### 7.1 Filling a 250X rung

The ticket stands at 330x posted. `need_posted(250)` = 404x, so `gap_ln` = ln(404/330) = 0.2023.

| Candidate | Ask | `p_hat` | Same game? | `kappa_eff` | Verdict |
|---|---|---|---|---|---|
| NHL CBJ@WSH NO Over 9.5 | 0.92 | 0.915 | no | 0.939 | rank 1 |
| NHL PIT@CAR NO Over 9.5 | 0.94 | 0.935 | no | 0.921 | rank 2 |
| NCAAF MINN NO wins by 17.5+ | 0.94 | 0.93 | no | 0.853 | rank 3 |
| NBA NOP@BKN NO Over 241.5 | 0.98 | 0.97 | no | 0.663 | admissible, low rank (R8 anchor share) |
| DETCHI Ausar Thompson 4+ reb `*PROT` YES | 0.93 | 0.90 | yes | 0.102 | reject: `PROT_LT96` (V8) and `kappa_eff` under 0.60 (R6) |

Taking ranks 1–3 buys 0.2071 of log multiple (≥ 0.2023), so the ticket reaches 404x posted. Survival cost at the mids: 0.915 × 0.935 × 0.93 = 0.796. Reaching the same multiple with 98c legs would take 10.0 legs: survival 0.737 at a 0.97 mid, and 0.574 at the 94.6% that NBA 98c+ legs actually hit.

### 7.2 Above-cap rung

A 1000X ticket built to 21,195x posted (one of the December 27 receipts in CLA-302). `1/1000 = 0.001 < f`: `TARGET_ABOVE_CAP`; the cap is 656x. Planning to 500X needs 2,105x, so `surplus_ln` = ln(21,195/2,105) = 2.31, about 27.7 legs at 92c. At a 0.915 mid those legs cost a factor of 11.7 in survival for no extra payout. Verdict: remove them (R3) or tell Blaine the 1000X rung pays at most about 656x at today's floor.

### 7.3 Single-ticket pricing check

At 300x posted (`A` = 0.00303) a 92c leg gets credit `A/(A + f)` = 0.665 and its break-even hit rate is `(A·a + f)/(A + f)` = 0.947. Taken alone, that leg is never worth adding at a 92c mid. It only belongs on the ticket because Blaine's rung requires the multiplier; that is why the rules rank by `kappa_eff` toward a fixed `need_posted` and do not apply an EV break-even per leg.

### 7.4 Exposure cap

Wave of 8 tickets. A 91c NBA player NO is already on 3 tickets. R9 caps it at `max(2, ceil(0.25 × 8))` = 2 tickets, so the leg is already over the cap. The fourth ticket takes the next-ranked leg from a different player. If the only alternative is the same player's tighter NO rung, reject it (V5) and go to the next player.

### 7.5 Dabble swap

A 16-leg slip holds a 0.58 NBA "less" leg. A candidate NHL leg at `p_hat` 0.88 from a game not on the slip passes D2–D3. Swap: survival × 0.88/0.58 = 1.52. A 0.62 → 0.64 swap fails twice: the new leg is under the D2 floor and the gain (0.02) is under the D5 minimum.

---

## 8. Prototype (Python spec, not executed)

```python
# cla361_leg_admission.py  (spec; python3 is refused in the research runner, so this was never run)
import math
from dataclasses import dataclass, field

F_FLOOR = 0.001525              # walk-forward floor entering 2026-12-27; refresh daily (wf_floor_by_day.jsonl)
SAME_GAME_CREDIT = 0.94
KAPPA_MIN = 0.60
FILLER_BAND = (0.85, 0.95)
ANCHOR_ASK = 0.96
ANCHOR_SHARE_MAX = 0.25
PROT_MIN = 0.96
WIDTH_MAX = 0.05
CORE = ("KXNBA", "KXNFL", "KXNHL", "KXNCAAF", "KXMLB")

@dataclass
class Leg:
    ticker: str; side: str; series: str; game: str; player: str | None
    ask: float; bid: float; twin_mid: float | None = None; is_player_prop: bool = False

    @property
    def width(self): return self.ask - self.bid
    @property
    def mid(self): return (self.ask + self.bid) / 2
    @property
    def p_hat(self):
        m = self.twin_mid if ("PROT" in self.series and self.twin_mid is not None) else self.mid
        return min(m, self.ask)

def need_posted(T, f=F_FLOOR):
    return None if 1 / T <= f else 1 / (1 / T - f)

def vetoes(leg, ticket_legs, reuse_count, wave_size, safer_rung_capped=False):
    v = []
    if not leg.series.startswith(CORE): v.append("OUT_OF_SCOPE")
    if leg.series.startswith(("KXNCAAMB", "KXNCAAWB")): v.append("NCAAB_EXCLUDED")
    if leg.is_player_prop and leg.side == "yes" and "PROT" not in leg.series: v.append("YES_PLAYER_NEEDS_PROT")
    if leg.width > WIDTH_MAX or leg.bid <= 0: v.append("WIDE_QUOTE")
    if "PROT" in leg.series and leg.side == "yes" and leg.p_hat < PROT_MIN: v.append("PROT_LT96")
    if leg.player and any(l.player == leg.player for l in ticket_legs): v.append("SAME_PLAYER")
    if safer_rung_capped: v.append("SWITCH_PLAYER")
    if reuse_count >= max(2, math.ceil(0.25 * wave_size)): v.append("REUSE_CAP")
    if sum(l.game == leg.game for l in ticket_legs) >= 4: v.append("GAME_CAP")
    return v

def kappa_eff(leg, ticket_legs):
    credit = SAME_GAME_CREDIT if any(l.game == leg.game for l in ticket_legs) else 1.0
    gain = math.log(1 / leg.ask) + math.log(credit)
    return gain / -math.log(leg.p_hat), gain

def build(ticket_legs, pool, T, reuse, wave_size, f=F_FLOOR):
    target = need_posted(T, f)
    if target is None:
        return {"verdict": "TARGET_ABOVE_CAP", "cap": 1 / f}
    A = math.prod(l.ask for l in ticket_legs)
    log_rows = []
    while 1 / A < target:
        scored = []
        for c in pool:
            v = vetoes(c, ticket_legs, reuse.get(c.ticker + ":" + c.side, 0), wave_size)
            k, g = kappa_eff(c, ticket_legs)
            if k < KAPPA_MIN: v.append("ADD_INEFFICIENT")
            hi = sum(l.ask >= ANCHOR_ASK for l in ticket_legs) + (c.ask >= ANCHOR_ASK)
            if c.ask >= ANCHOR_ASK and hi > ANCHOR_SHARE_MAX * (len(ticket_legs) + 1): v.append("ANCHOR_SHARE")
            log_rows.append({"ticker": c.ticker, "side": c.side, "kappa_eff": k, "gain_ln": g, "verdicts": v})
            if not v: scored.append((k, c.p_hat, c))
        if not scored:
            return {"verdict": "POOL_EXHAUSTED", "posted": 1 / A, "need_posted": target, "log": log_rows}
        scored.sort(key=lambda t: (t[0], t[1]), reverse=True)
        best = scored[0][2]
        ticket_legs.append(best); pool.remove(best); A *= best.ask
    # R3: drop surplus legs, lowest kappa_eff first
    for l in sorted(ticket_legs, key=lambda l: kappa_eff(l, [x for x in ticket_legs if x is not l])[0]):
        if 1 / (A / l.ask) >= target:
            ticket_legs.remove(l); A /= l.ask
    surv = math.prod(l.p_hat for l in ticket_legs)
    return {"verdict": "OK", "posted": 1 / A, "need_posted": target, "paid_hat": 1 / (A + f),
            "survival_p_hat": surv, "legs": ticket_legs, "log": log_rows}

def dabble_swap(slip, cand, min_gain=0.03, p_floor=0.80):
    assert len(slip) == 16, "Dabble slips are always exactly 16 legs"
    out = min(slip, key=lambda l: l.p_hat)
    if cand.p_hat < p_floor or cand.p_hat - out.p_hat < min_gain: return None
    if cand.player and any(l.player == cand.player for l in slip): return None
    if sum(l.game == cand.game for l in slip if l is not out) >= 2: return None
    return {"out": out.ticker, "in": cand.ticker, "dln_surv": math.log(cand.p_hat / out.p_hat)}
```

Unit-test vectors (from the jq runs above): `kappa_eff` 0.939 for (0.92, 0.915, independent); 0.921 for (0.94, 0.935); 0.663 for (0.98, 0.97); 0.102 for (0.93, 0.90, same game). `need_posted` 118.0, 404.0, 2105 for 100/250/500 at f = 0.001525, `None` for 1000. Break-even at A = 0.00303, a = 0.92: 0.947.

---

## 9. Shadow output and promotion

### 9.1 Schema `cla361.leg_admission.v1` (one row per candidate considered, per ticket)

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla361.leg_admission.v1` |
| `ts_pt` | string | Receipt timestamp (Pacific) |
| `wave`, `ticket_label`, `rung_T` | string, string, number | Wave id, placer label, target multiple |
| `f_used`, `need_posted`, `posted_before`, `gap_ln_before` | number | Floor, required posted, ticket posted before this leg, log gap |
| `ticker`, `side`, `series`, `game`, `player` | string | Leg identity |
| `ask`, `bid`, `width`, `mid`, `twin_mid`, `p_hat`, `p_src` | number / string | Quote and probability (`p_src`: `mid`, `twin_mid`, `prot_mid`) |
| `credit_sg`, `gain_ln`, `kappa_mid`, `kappa_eff` | number | Efficiency fields |
| `ask_band` | string | `70-85`, `85-95`, `95-98`, `98+` |
| `reuse_count`, `wave_size`, `game_legs_on_ticket`, `anchor_share` | number | Exposure fields |
| `verdicts` | array | Codes from V1–V8, R6, R8–R11, `SURPLUS`, `TARGET_ABOVE_CAP` |
| `admitted`, `rank` | bool, number | Shadow decision and rank |
| `survival_p_hat_ticket` | number | Product of `p_hat` over the final shadow ticket |
| `result` | 0 / 1 / null | Filled only after grading, never before the holdout is released |

### 9.2 Promotion criteria

Per standing orders: paper-test on single contracts first, count every look, keep one untouched holdout, forward t ≥ 3.0, Blaine approves.

| ID | Claim | Forward test | Promote if | Kill if |
|---|---|---|---|---|
| P1 | Filler band: 85–95c legs have higher `kappa_real` than 95–98c and 98c+ | Tracked NBA/NHL legs, 14 new days | `kappa_real(85–95) − kappa_real(95c+)` ≥ 0.10 with t ≥ 3.0 (day-block bootstrap) | Difference under 0.05 on 14 days |
| P2 | Reuse cap (R9) | Unique legs on placed waves, 14 new days, ex-NCAAB | Reused minus single-use hit − ask ≤ −2 pp with t ≥ 3.0 | Difference above −0.5 pp |
| P3 | 98c+ legs hit under their mid | Tracked 98c+ legs, 500 new legs | Hit − mid ≤ −1.5 pp, t ≥ 3.0 | Within ±0.5 pp |
| P4 | Surplus-leg removal (R3) | Every shadow receipt; paid multiple from the real quote | Mean paid/T ≥ 0.95 on 30 trimmed tickets, survival gain logged | Paid/T under 0.90 on 10 of 30 |
| P5 | Dabble D2 floor (0.80) | 30 new complete slips | Leg hit ≥ 0.80 on admitted legs and slip mean hits ≥ 13 | Leg hit under 0.75 |

Until then all fields are shadow-only. R1, R2 and R4 are checks of existing behavior and can be logged immediately.

### 9.3 Multiple-testing ledger (this brief)

| Look | Variants | Result |
|---|---|---|
| Ticket prune, walk-forward floor | 5 orders (H, POS, SG, PROT, LOW) | 0 realized change (2 → 2 wins) |
| Ticket prune, own-quote residual | 1 | 0 realized change; 3.3% surplus |
| Ticket prune, target-based | 1 | 0 realized change |
| Submitted-position quartile | 1 | null (−3.8 / −0.6 / −1.4 / −1.0, SE 1.1–2.3) |
| Reuse contrast ex-NCAAB | 1 | −2.9 pp, SE 1.7 (lead) |
| Band `kappa_real` on tracked panel | 1 (two folds, two sport groups) | stable ordering (lead, P1) |
| Walk-forward band offset on mid | 2 (95–98c, 98c+) | null |
| Dabble band calibration | 1 | descriptive |

Total: 13 looks, 0 promotions.

---

## 10. Limitations

- Two wins in 162 tickets: no ticket-level rule can be validated on realized wins at this sample. Expected wins (5.71 at the ask, 4.95 at ask − 1c) against 2 realized is in the direction of over-pricing but not significant (Poisson P(≤ 2 | 4.95) ≈ 0.13).
- The placed-ticket evidence includes legs now barred (NCAAB, standard YES player props). Rules do not depend on those rows; the class table shows them for completeness.
- The tracked panel has no `*PROT`, NFL, NCAAF or MLB quotes. Thresholds for those sports are carried over from NBA/NHL and must be confirmed by P1 on their own legs once tracked.
- The same-game credit 0.94 comes from about 10 RFQ variants on one evening (GB-145). Treat it as a planning constant and let the real quote decide (R2).
- The dollar floor varies by day (about zero to $0.0038). `need_posted` is a planning number.
- Reuse is measured after the fact on the slate's placed tickets; in the builder it is the count already placed in the wave, which is the same quantity when waves are built in sequence.

---

## 11. Files

- Report: `research/claude_architect/reports/cla-361_leg_selection_rules_marginal_effect_of_adding_one_leg_best_q.md`
- Scripts and extracts: `research/claude_architect/reports/CLA-361_scripts/` (`README.md`, `wf_floor_by_day.jsonl`, `tickets.jsonl`, `prune_replay.jsonl`)
- Related reports: CLA-176, CLA-207, CLA-266, CLA-302 (price of an added leg), CLA-103 (calibration panels), CLA-296/CLA-297 (`*PROT` under 96c), CLA-305 (switch player), GB-145 (`research/discovery/all_sport_booster_universe.md`).
