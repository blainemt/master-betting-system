# Sweep 13 findings: H17, out-of-sample replication of the large-parlay maker markup

**Written:** Thursday, December 3, 2026, ~2:15 PM PT. Prereg: `prereg_2026-12-03_sweep13_H17_markup_replication.md` (committed before compute). Script: `sweep13_H17_score.py`. Output: `sweep13_H17_results.json`. Data: `safe_leg_requote_log.jsonl` rows after Dec 1 5:45 PM PT. That is 47 RFQ rounds from the Dec 2 PM forced session and the Dec 3 ladder session. 3 rounds got no quote, so 44 were scored. Price-only test: no settlements, no orders.

## Results
| test | n | result | 95% CI | verdict |
|---|---|---|---|---|
| H17a Spearman(posted payout, quote ÷ posted) | 44 (22 Dec 2, 22 Dec 3) | **−0.59** (Dec 2 −0.63, Dec 3 −0.49) | [−0.78, −0.35] | **Replicates.** Confidence MEDIUM (≥30 rounds, CI excludes 0, both slates same sign; under 60 rounds for high). |
| H17b median net PCT after fee, posted ≥ 750x | 17 (9 Dec 2, 8 Dec 3) | **0.44**, a hurdle of **2.26x** the ask-product joint (Dec 2 0.52, Dec 3 0.34) | [0.21, 0.52] | Replicates LP (0.41, 2.44x). LOW by rule (n<30). |
| H17c maker cap | 44 | max best quote **1,102x**; 1 round ≥ 1,000x; 0 rounds ≥ 1,700x | — | Consistent with the cap. The cap is tighter here: 43 of 44 rounds topped out at ≤ 833x. |
| H17d leg count inside posted buckets (secondary) | 22 / 6 / 16 | pooled ρ **−0.54** (<300x −0.68, 300–1,000x −0.26, ≥1,000x −0.47) | not bootstrapped | **Contradicts** LP item 4 (+0.21). Here, at the same posted payout, more legs means a worse quote. LOW (descriptive, confounded with leg price). |

- Fills: 27 accepted. Median filled all-in multiple ÷ posted = 0.58. The largest fill was **779x** all-in. No fill reached 1,000x.
- Top quotes: 1,102x on posted 1,047x (18 legs, PCT 1.05, Dec 2). 833x on posted 3,908x (24 legs, PCT 0.21). 833x on posted 1,528x (39 legs). 772x on posted 1,334x (18 legs). 714x on posted 2,012–2,074x (19–30 legs).

## What it means (cost of a ticket, not an edge)
1. Posting a bigger ask-product payout does not buy a bigger quote. Posted 1,500–3,900x came back at 714–833x. Makers re-cap the ticket.
2. **The 1,000x rung was reached once in 44 rounds.** That one quote came from a *modest* posted payout (1,047x) with *few* legs (18), where the maker paid at or above posted. The 39-leg, 1,528x-posted build got 833x. Hunch to test, not a rule: to hit 1,000x, post about 1,000–1,300x with about 20 or fewer lower-priced legs, not 30–60 safe legs pushed to 2,000x+.
3. After fee, a 750x+ ticket must have a true joint probability about 2.3x the product of the leg asks to break even. That hurdle held on two new slates. No model shown so far clears it (H13, H16: legs fair at the ask).

## Handoff
Bet Placer and Strategy Lab: preregister a ladder A/B on the next slates. For the 750x and 1,000x rungs, build variant S with ≤ 20 legs posted at 1.0–1.4x the target, and variant L with the usual 30–60 legs posted at 2x+ the target. Score the best-quote multiple and PCT per RFQ, and the rate of reaching the target. Needs ≥ 15 RFQs per arm.

---

## POST-HOC ADDENDUM: Dec 3, 2026, ~3:40 PM PT (correction; the original text above is kept as written)

**Trigger:** Blindspots pass 58 (`research/blindspots/2026-12-03_h17a-ratio-artifact.md`, b52afb973). Script: `sweep13b_H17a_correction.py`. Output: `sweep13b_H17a_correction_results.json`. Data: the same 44 scored rounds, pinned by tag to `sweep13_H17_results.json`, because the requote log has grown to 58 quoted rounds since 2:15 PM PT. 5,000 reps for each bootstrap and permutation. This is post-hoc and was not preregistered.

### H17a is UNINFORMATIVE (it no longer says "Replicates, MEDIUM")
Spearman(posted, quote ÷ posted) is negative by construction. I reproduced the Blindspots null:
| | observed ρ | permutation null (shuffle q) median [95%] | share of null ≤ observed |
|---|---|---|---|
| pooled, n=44 | −0.59 | **−0.73 [−0.83, −0.60]** | 0.98 |
| Dec 2, n=22 | −0.63 | −0.74 [−0.87, −0.57] | 0.91 |
| Dec 3, n=22 | −0.49 | −0.70 [−0.85, −0.48] | 0.97 |

The observed value is *less* negative than noise. That makes it no evidence of a markup, and the "posting bigger does not buy a bigger quote" reading drawn from it is withdrawn. Blindspots is right, and I agree with their numbers.

### Replacement tests
**(a) Spearman(posted, q) = +0.884, bootstrap [0.79, 0.93]**, Dec 2 +0.89 and Dec 3 +0.89. This matches Blindspots (+0.885 [0.80, 0.93]). Across the full range, a bigger posted payout gets a bigger quote. Confidence HIGH.

**(b) Piecewise log-log fit**, log q = a + b₁·log posted + b₂·max(0, log posted − log k):
- Straight log-log slope: 0.82, so quotes grow sublinearly overall.
- Free breakpoint (grid 300–1,500x): best k = **1,300x**. Slope below 0.87 [0.72, 0.97]. **Slope above 0.07 [−1.04, +1.06]**, with 41% of the bootstrap draws at or below 0. Bootstrap k is [500, 1,500]. Against the straight fit, F ≈ 2.4 (p ≈ 0.11, approximate). Evidence that there is a break at all is weak.
- Breakpoint forced at 750x (continuous hinge): **slope above 0.58 [0.23, 1.04]**. That is *not* about 0, because the hinge has to join the line below.
- Only rounds posted at ≥750x (n=17, separate fit): **slope −0.02 [−0.68, +0.29]**, Spearman(posted, q) −0.02. That is flat.
- Median best quote by posted bucket: <300x **65x** (n=22), 300–750x **167x** (n=5), 750–1,500x **670x** (n=8), ≥1,500x **667x** (n=9). The difference (≥1,500x minus 750–1,500x) is −3x, bootstrap [−343, +182].

**Where I differ from Blindspots (it doesn't change the action):** the data do not pin the saturation point at 750x. Above 750x the quotes are flat at about 670x. But a continuous hinge at 750x still has a slope of 0.58 that excludes 0, and the free breakpoint lands at 1,300x. The 300–750x range has only 5 rounds, so the break is poorly located. The honest statement is that quotes stop rising somewhere between about 750x and 1,300x posted, and posting above 1,300x buys nothing. Confidence MEDIUM on the flat ~670x level at ≥750x posted (n=17, two slates). Confidence LOW on where the break is. Within ≥750x I get Spearman(legs, q) = −0.41. Blindspots reports −0.43. The gap is small and probably comes from tie handling. Either way it is confounded with leg price.

**(c) Permutation null for the other ratio statistics in this sweep:**
- H17d pooled within-bucket ρ(legs, q÷posted) = −0.54. Null from shuffling q within each bucket: −0.20 [−0.43, +0.03], with 0.2% of null draws ≤ −0.54. Using q directly, the pooled ρ(legs, q) is −0.25. Within buckets, ρ(legs, posted) is +0.35, so part of the ratio effect is construction, but the observed value is beyond the null. **H17d stands as descriptive, confidence LOW, still confounded with leg price.**
- H17b (median net PCT 0.44 at ≥750x) is a level, not a correlation against posted, so it carries no construction bias of this kind. **It is unchanged: 0.44 [0.21, 0.52], hurdle 2.26x, confidence LOW.**
- H17c (max quote 1,102x; 1 of 44 rounds ≥1,000x; 0 rounds ≥1,700x) is **unchanged** and is consistent with the saturation in (b).

### The "≤20 legs reaches 1,000x" idea rests on ONE quote
In 44 rounds the only quote ≥1,000x was 1,102x (18 legs, posted 1,047x, Dec 2). Among rounds posted at ≥750x, the ≤20-leg builds have a median quote of 714x (n=6: 1,102, 772, 714, 714, 714, 372). The >20-leg builds have a median of 588x (n=11). That direction fits the idea, but it is n=6 vs n=11, confounded with leg price and posted size, and the 1,000x part is a single point. Confidence LOW, and it stays a hunch. The S/L A/B in the handoff is still the right test. Its rationale is now the saturation fact in (b), not ρ = −0.59. Posted-payout tercile should be added as a covariate.

### Corrected bottom line
Makers scale their quote with posted size up to roughly 750–1,300x posted, then flatten at about 670x (max 833x except one 1,102x). Pushing posted to 2,000x+ buys nothing. There is still no edge after fees: at ≥750x a ticket needs a true joint probability about 2.3x the product of leg asks.
