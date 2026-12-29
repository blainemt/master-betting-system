# SLQ-028 — H29 Empirical `posted_mult`- & `no_share`-Dependent RFQ Cut Stress and Optimal Sub-25x Ticket Decomposition

## Strongest counterargument (tested head-on)

- Every prior correlated-NO combo winner (`FBQ-308`, `FBQ-310`, `FBQ-320`, `FBQ-336` S3) has `no_share = 1.0`. The H29 full multivariate `no_share` coefficient is **+0.8832** log-points (wave 95% CI [+0.2555, +1.8411], p=0.0080), i.e. exp(0.883) = **2.42x** higher cut; the reduced 5-predictor surface gives `no_share` **+0.6499** (CI [+0.0418, +1.6328], p=0.0260).
- **Direct stratum test inside `<25x` (n=12, waves=8):** median cut = **1.0854x**, median `no_share` = 0.985, `no_share` min = 0.60, `prot_share` max = 0.00, **low-`no_share` (<0.5) controls = 0**. Therefore the within-`<25x` `no_share` slope is **NOT IDENTIFIED** (confidence: **LOW / UNKNOWN**): the H29 `+0.883` penalty cannot be confirmed inside `<25x`, but it also cannot be refuted there.
- **Confounding structure:** all 12 `<25x` fills are near-all-NO and zero-PROT, while `<100x` has 6 low-`no_share` fills with median cut 1.4089x vs 1.198x for `no_share>=0.75`. The multivariate `no_share` coefficient is partially collinear with `prot_share` and `sport_mix` and is wave-clustered on 39 waves; it is a **moderate-confidence structural warning**, not a proven causal `<25x` surcharge.
- **Forward Dec-23 check (5 late fills outside the H29 reference cohort):** D23_LOCK_A M=4.8x cut=1.026x (H_M1=1.000, H_M2=1.000, no=0.71, prot=0.29); D23_LOCK_B M=22.9x cut=0.929x (H_M1=1.000, H_M2=1.000, no=0.47, prot=0.53); D23_LAD_100 M=149.6x cut=1.024x (H_M1=1.685, H_M2=1.353, no=0.63, prot=0.37); D23_LAD_250 M=417.5x cut=1.161x (H_M1=2.326, H_M2=1.872, no=0.77, prot=0.23); D23_LAD_500 M=908.3x cut=1.652x (H_M1=2.969, H_M2=2.383, no=0.84, prot=0.16)
  All 5 late fills are NBA-only with high `prot_share` and 4/5 cleared the 0.85 requote target even at 149.6x and 417.5x — direct evidence that the cut surface has strong quote-regime/time structure beyond `M` and `no_share`, and that un-floored power-law extrapolation understates sub-25x cuts (H_M1 raw predicts 0.58x at 5x vs empirical 1.085x).

**Verdict: DEPLOYABLE FIX** (execution architecture fix, not a new betting edge). Counterargument answer: the claim that the H29 `no_share` penalty makes direct all-NO RFQ combos net-negative at ALL multiples is **NOT supported** (confidence: MODERATE). Inside `<25x` the 12 observed all-NO-heavy fills cleared at median cut 1.0854x [1.0276, 1.1788] with 66.7% >= 0.85 acceptance, and there are zero low-`no_share` controls, so the within-`<25x` penalty is unidentified rather than proven. Conversely, the `posted_mult` power law and requote collapse decisively kill direct RFQ above ~100x-250x. The deployable fix is therefore to decompose high-multiple demand into sub-25x sequential rollover or pure orderbook singles (with a 1.0854x sub-25x cut and exact cent/1c fees), while treating the H29 `no_share` surcharge as an unidentified tail risk requiring live requote gating on all-NO tickets.

## 1. H29 empirical cut surface (wave-clustered bootstrap, B=1,000)

Reference cohort reproduced exactly: n=110, waves=39, median cut=1.6539, fill/fair=0.6046, staked=$167.23, 20 `fill/fair>=0.85` tags identical. 5 later Dec-23 fills held out as forward check; 0 unclassified ticker prefixes.

| Model | n | waves | R2 | coefs [wave 95% CI] |
|---|---:|---:|---:|---|
| H_M1 | 110 | 39 | 0.5297 | intercept=-1.0504 [-1.5952,-0.6067] p=0.0000; log_posted_mult=+0.3140 [+0.2158,+0.4080] p=0.0000 |
| H_M2_full | 110 | 39 | 0.6512 | intercept=-1.2458 [-2.7564,+0.0560] p=0.0640; log_n_legs=-0.1745 [-0.4965,+0.2489] p=0.4160; log_posted_mult=+0.3470 [+0.2276,+0.4467] p=0.0000; is_live=+0.3972 [-0.0002,+0.8988] p=0.0600; prop_share=-0.9236 [-1.4949,+0.0207] p=0.0640; no_share=+0.8832 [+0.2555,+1.8411] p=0.0080; prot_share=+0.6480 [+0.0302,+1.7910] p=0.0320; sg_share=+0.7482 [-0.7982,+1.3632] p=0.2960 |
| H_M2 | 110 | 39 | 0.6797 | intercept=-1.8267 [-2.9380,-0.9887] p=0.0000; log_posted_mult=+0.3025 [+0.2038,+0.3817] p=0.0000; no_share=+0.6499 [+0.0418,+1.6328] p=0.0260; is_mixed=+0.4450 [+0.1311,+0.7348] p=0.0080; is_live=+0.4114 [-0.1734,+0.8842] p=0.1800; prot_share=+0.5543 [-0.0464,+1.5362] p=0.0720 |

Stratified by posted multiple (`cut` = all-in `1/fill_fair_a`, wave-clustered bootstrap):

| Bin | n (waves) | cut [95% CI] | fill/fair [95% CI] | p85 fill rate [95% CI] | pass cut | no_share med (min) |
|---|---:|---|---|---|---:|---|
| <25x | 12 (8) | 1.0854 [1.0276,1.1788] | 0.9215 [0.8651,0.9857] | 66.7% [40.0%,100.0%] | 1.053 | 0.985 (0.60) |
| 25-100x | 16 (8) | 1.4738 [1.2380,1.5919] | 0.6785 [0.6282,0.8181] | 25.0% [6.2%,56.2%] | 1.052 | 0.631 (0.08) |
| 100-300x | 18 (14) | 1.4244 [1.2256,1.7141] | 0.7023 [0.5847,0.8159] | 16.7% [0.0%,28.6%] | 1.001 | 0.680 (0.08) |
| 300-1000x | 28 (19) | 1.7064 [1.3977,2.0012] | 0.5860 [0.4889,0.7155] | 7.1% [0.0%,21.1%] | 1.075 | 0.816 (0.00) |
| >=1000x | 36 (19) | 4.0455 [2.2422,5.4948] | 0.2473 [0.1820,0.4471] | 8.3% [0.0%,22.8%] | 1.088 | 0.659 (0.00) |

Cut surface at all-NO / NBA-or-NHL-only / pregame / zero-PROT (`no_share=1, is_mixed=0, is_live=0, prot_share=0`), with a pre-registered physical floor `cut >= 1.0` (un-floored power law predicts 0.58x at 5x, contradicting the empirical `<25x` median 1.085x):

| M | H_M1 | H_M1_emp | H_M2 gamma=0 | H_M2 gamma=0.5 | H_M2 gamma=1.0 | H_M2_full (H29 7-var) | H_M3 pass_cut / p85 |
|---:|---:|---:|---:|---:|---:|---:|---|
| 5x | 1.000 | 1.085 | 1.000 | 1.000 | 1.000 | 1.000 | 1.053 / 66.7% |
| 10x | 1.000 | 1.085 | 1.000 | 1.000 | 1.000 | 1.000 | 1.053 / 66.7% |
| 25x | 1.000 | 1.474 | 1.000 | 1.000 | 1.000 | 1.000 | 1.052 / 25.0% |
| 50x | 1.195 | 1.474 | 1.000 | 1.000 | 1.007 | 1.000 | 1.052 / 25.0% |
| 100x | 1.485 | 1.424 | 1.000 | 1.000 | 1.242 | 1.144 | 1.001 / 16.7% |
| 250x | 1.980 | 1.424 | 1.000 | 1.184 | 1.638 | 1.572 | 1.001 / 16.7% |
| 500x | 2.461 | 1.706 | 1.055 | 1.460 | 2.020 | 2.000 | 1.075 / 7.1% |
| 1000x | 3.060 | 4.046 | 1.301 | 1.800 | 2.492 | 2.544 | 1.088 / 8.3% |
| 2000x | 3.804 | 4.046 | 1.604 | 2.221 | 3.073 | 3.236 | 1.088 / 8.3% |

## 2. Walk-forward OOS ticket-stream stress test (F1 2024-25, F2 2025-26)

Zero `gid` overlap asserted in every fold; Nov 28-29 excluded; `n_days < 14` flagged `TOO SHORT`; exact cent-rounded taker `ceil(0.07*p*(1-p)*100)/100`, maker `ceil(0.0175*p*(1-p)*100)/100`; `dLogW` uses quarter-Kelly vs `CASH_ZERO` = 0.

| Fold | Stream | Cell | n | n_days | date_min..date_max | H_M1 ROI [date CI]/[gid CI] | H_M1_emp ROI | H_M2 g=0.5 | H_M2 g=1.0 | H_M3 ROI (coverage) |
|---|---|---|---:|---:|---|---|---|---|---:|---|
| F1 | A | ALL | 32097 | 160 | 2024-10-22..2025-04-13 | +55.95% [+50.1,+61.5]/[+51.2,+60.7] | +68.55% [+62.2,+74.5]/[+63.4,+73.7] | +55.33% [+49.5,+60.8]/[+50.6,+60.1] | +55.55% [+49.7,+61.0]/[+50.8,+60.3] | +3.75% (55.7%) |
| F1 | A | K2_C1_pts+tpm | 5842 | 160 | 2024-10-22..2025-04-13 | +42.04% [+38.4,+46.2]/[+38.1,+46.1] | +53.46% [+49.6,+58.0]/[+49.2,+57.9] | +42.04% [+38.4,+46.2]/[+38.1,+46.1] | +42.04% [+38.4,+46.2]/[+38.1,+46.1] | -2.18% (66.7%) |
| F1 | A | K4_C1_pts+reb+ast+tpm | 5655 | 160 | 2024-10-22..2025-04-13 | +81.11% [+70.6,+92.6]/[+70.5,+91.3] | +95.12% [+83.8,+107.5]/[+83.7,+106.0] | +81.10% [+70.6,+92.6]/[+70.5,+91.3] | +81.10% [+70.6,+92.6]/[+70.5,+91.3] | +22.54% (65.5%) |
| F1 | A | K3_C3_pts+reb+tpm | 453 | 86 | 2024-10-23..2025-04-13 | +39.00% [-76.2,+172.5]/[-59.8,+152.4] | +33.94% [-77.1,+162.7]/[-61.3,+143.1] | +30.11% [-77.7,+155.0]/[-62.4,+135.9] | +36.08% [-76.7,+166.8]/[-60.7,+147.0] | -86.11% (8.8%) |
| F1 | B | ALL | 776 | 95 | 2024-10-04..2025-04-17 | +5.42% [-12.9,+25.6]/[-14.7,+25.8] | +13.99% [-5.9,+35.9]/[-7.8,+36.0] | +5.42% [-12.9,+25.6]/[-14.7,+25.8] | +5.42% [-12.9,+25.6]/[-14.7,+25.8] | -27.37% (66.7%) |
| F1 | B | L0p5_K3_all | 84 | 42 | 2024-10-04..2025-04-15 | +20.45% [-26.5,+66.1]/[-28.7,+75.6] | +30.47% [-20.5,+80.2]/[-22.7,+90.2] | +20.45% [-26.5,+66.1]/[-28.7,+75.6] | +20.45% [-26.5,+66.1]/[-28.7,+75.6] | -16.91% (66.7%) |
| F1 | B | L0p5_K3_low_total | 106 | 53 | 2024-10-08..2025-04-17 | +26.44% [-16.9,+75.8]/[-19.5,+77.2] | +36.92% [-9.8,+90.3]/[-12.9,+91.8] | +26.44% [-16.9,+75.8]/[-19.5,+77.2] | +26.44% [-16.9,+75.8]/[-19.5,+77.2] | -12.86% (66.7%) |
| F1 | C | ALL | 639 | 161 | 2024-10-22..2025-04-13 | +21.66% [+7.6,+35.9]/[+11.3,+32.2] | +31.59% [+16.4,+47.0]/[+20.4,+43.0] | +21.66% [+7.6,+35.9]/[+11.3,+32.2] | +21.66% [+7.6,+35.9]/[+11.3,+32.2] | -16.17% (66.7%) |
| F1 | C | NBA_K3 | 161 | 161 | 2024-10-22..2025-04-13 | +22.86% [+4.9,+42.0]/[+2.5,+43.0] | +32.78% [+13.4,+53.5]/[+10.7,+54.6] | +22.86% [+4.9,+42.0]/[+2.5,+43.0] | +22.86% [+4.9,+42.0]/[+2.5,+43.0] | -15.37% (66.7%) |
| F1 | C | NBA_K5 | 157 | 157 | 2024-10-22..2025-04-13 | +42.09% [+8.3,+75.8]/[+7.9,+80.1] | +53.88% [+17.1,+90.5]/[+16.6,+95.1] | +42.09% [+8.3,+75.8]/[+7.9,+80.1] | +42.09% [+8.3,+75.8]/[+7.9,+80.1] | -1.98% (66.7%) |
| F2 | A | ALL | 29236 | 159 | 2025-10-21..2026-04-12 | +62.47% [+56.5,+68.7]/[+57.0,+68.3] | +75.59% [+69.2,+82.3]/[+69.7,+81.9] | +61.82% [+55.9,+68.0]/[+56.4,+67.6] | +62.05% [+56.1,+68.3]/[+56.6,+67.9] | +7.69% (55.9%) |
| F2 | A | K2_C1_pts+tpm | 5476 | 159 | 2025-10-21..2026-04-12 | +44.24% [+40.0,+48.2]/[+39.8,+48.6] | +55.84% [+51.3,+60.2]/[+51.1,+60.6] | +44.24% [+40.0,+48.2]/[+39.8,+48.6] | +44.24% [+40.0,+48.2]/[+39.8,+48.6] | -0.67% (66.7%) |
| F2 | A | K4_C1_pts+reb+ast+tpm | 5090 | 159 | 2025-10-21..2026-04-12 | +94.79% [+82.3,+107.3]/[+83.1,+107.7] | +109.82% [+96.5,+123.3]/[+97.2,+123.7] | +94.77% [+82.3,+107.3]/[+83.1,+107.7] | +94.77% [+82.3,+107.3]/[+83.1,+107.7] | +32.24% (65.5%) |
| F2 | A | K3_C3_pts+reb+tpm | 389 | 89 | 2025-10-22..2026-04-12 | +16.43% [-75.4,+121.3]/[-76.1,+132.0] | +12.37% [-76.2,+113.7]/[-77.0,+123.9] | +9.41% [-76.8,+108.2]/[-77.6,+117.6] | +14.12% [-75.9,+117.0]/[-76.6,+127.3] | -92.57% (8.4%) |
| F2 | B | ALL | 740 | 91 | 2025-10-07..2026-04-16 | +20.75% [-1.6,+40.9]/[+1.0,+41.3] | +30.61% [+6.4,+52.3]/[+9.2,+52.9] | +20.75% [-1.6,+40.9]/[+1.0,+41.3] | +20.75% [-1.6,+40.9]/[+1.0,+41.3] | -16.79% (66.7%) |
| F2 | B | L0p5_K3_all | 106 | 53 | 2025-10-09..2026-04-16 | +53.70% [+4.5,+97.8]/[+4.4,+107.1] | +66.87% [+13.6,+115.3]/[+13.3,+124.7] | +53.70% [+4.5,+97.8]/[+4.4,+107.1] | +53.70% [+4.5,+97.8]/[+4.4,+107.1] | +6.06% (66.7%) |
| F2 | B | L0p5_K3_low_total | 76 | 38 | 2025-10-07..2026-04-07 | +50.00% [-4.2,+106.4]/[+0.9,+107.5] | +62.66% [+4.0,+123.6]/[+9.3,+125.6] | +50.00% [-4.2,+106.4]/[+0.9,+107.5] | +50.00% [-4.2,+106.4]/[+0.9,+107.5] | +3.43% (66.7%) |
| F2 | C | ALL | 637 | 159 | 2025-10-21..2026-04-12 | +6.65% [-5.1,+17.7]/[-3.1,+16.1] | +15.37% [+2.6,+27.3]/[+4.8,+25.5] | +6.65% [-5.1,+17.7]/[-3.1,+16.1] | +6.65% [-5.1,+17.7]/[-3.1,+16.1] | -26.52% (66.7%) |
| F2 | C | NBA_K3 | 159 | 159 | 2025-10-21..2026-04-12 | +1.46% [-18.4,+20.1]/[-16.3,+20.6] | +9.67% [-11.8,+29.9]/[-9.6,+30.4] | +1.46% [-18.4,+20.1]/[-16.3,+20.6] | +1.46% [-18.4,+20.1]/[-16.3,+20.6] | -30.11% (66.7%) |
| F2 | C | NBA_K5 | 159 | 159 | 2025-10-21..2026-04-12 | +12.04% [-18.3,+44.6]/[-18.7,+43.4] | +21.29% [-11.4,+56.4]/[-12.0,+55.2] | +12.04% [-18.3,+44.6]/[-18.7,+43.4] | +12.04% [-18.3,+44.6]/[-18.7,+43.4] | -22.81% (66.7%) |

Effective break-even `no_share` penalty `gamma_no_crit` (grid 0..2.0): H_M2 reduced (floor 1.0), H_M2_full H29 7-var (floor 1.0), and H_M2_full unfloored. Both floored surfaces absorb the entire `no_share` surcharge inside `<25x` (`gamma_no_crit > 2` in every stream/fold); the unfloored H29 7-var extrapolation predicts cut < 1 and is negative even at `gamma_no = 0`, so the within-`<25x` `no_share` penalty is **unidentified**, not confirmed.

| Fold | Stream | Cell | H_M2 crit | H_M2_full crit | H_M2_full unfloored crit | ROI_full@g=0 | ROI_full@g=1 |
|---|---|---|---|---|---|---:|---:|
| F1 | A | ALL | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +55.27% | +55.53% |
| F1 | A | K2_C1_pts+tpm | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +42.04% | +42.04% |
| F1 | A | K3_C1_pts+reb+tpm | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +61.08% | +61.08% |
| F1 | A | K4_C1_pts+reb+ast+tpm | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +81.10% | +81.10% |
| F1 | B | ALL | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +5.42% | +5.42% |
| F1 | B | L0p5_K2_all | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +1.59% | +1.59% |
| F1 | B | L0p5_K3_all | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +20.45% | +20.45% |
| F1 | B | L0p5_K3_low_total | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +26.44% | +26.44% |
| F1 | C | ALL | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +21.66% | +21.66% |
| F1 | C | NBA_K2 | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +12.31% | +12.31% |
| F1 | C | NBA_K3 | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +22.86% | +22.86% |
| F1 | C | NBA_K4 | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +24.41% | +24.41% |
| F2 | A | ALL | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +61.76% | +62.03% |
| F2 | A | K2_C1_pts+tpm | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +44.24% | +44.24% |
| F2 | A | K3_C1_pts+reb+tpm | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +67.20% | +67.20% |
| F2 | A | K4_C1_pts+reb+ast+tpm | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +94.77% | +94.77% |
| F2 | B | ALL | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +20.75% | +20.75% |
| F2 | B | L0p5_K2_all | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +7.73% | +7.73% |
| F2 | B | L0p5_K3_all | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +53.70% | +53.70% |
| F2 | B | L0p5_K3_low_total | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +50.00% | +50.00% |
| F2 | C | ALL | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +6.65% | +6.65% |
| F2 | C | NBA_K2 | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +8.51% | +8.51% |
| F2 | C | NBA_K3 | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +1.46% | +1.46% |
| F2 | C | NBA_K4 | >2 (robust to full H29 penalty) | >2 (robust to full H29 penalty) | <=0 (negative even without no_share penalty) | +6.61% | +6.61% |

| Fold | Stream | ROI H_M1_emp | dLogW/day | Sharpe_daily | Confidence | Flag |
|---|---|---:|---:|---:|---|---|
| F1 | A | +68.55% | +0.49767 | +21.933 | HIGH | ok |
| F1 | B | +13.99% | +0.00717 | +1.309 | HIGH | ok |
| F1 | C | +31.59% | +0.02221 | +3.626 | HIGH | ok |
| F2 | A | +75.59% | +0.58545 | +19.012 | HIGH | ok |
| F2 | B | +30.61% | +0.02730 | +2.359 | HIGH | ok |
| F2 | C | +15.37% | +0.01066 | +2.337 | HIGH | ok |

## 3. Optimal sub-25x ticket decomposition shootout

Canonical sub-25x cut = **1.0854x** (wave 95% CI [1.0276, 1.1788]); sensitivity {1.00x, 1.0854x, 1.20x}. Arch-1 = one direct RFQ at M_target; Arch-2 = S sequential `<25x` stages rolled on staggered dates with exact integer-$1 contract rounding; Arch-3 = same stage legs bought as pure orderbook singles (0 RFQ cut, ask-gap +0c/+2c/+3.5c); Arch-4 = $1-per-ticket split across 2 independent `<25x` tickets. All dates shared within each `(fold, stream, M)` cell; paired date- and gid-clustered bootstrap B=1,000.

| Fold | Stream | M_target | direct M | Arch1_H_M1_emp | Arch1_H_M2_full | Arch1_H_M3 | Arch2_Hemp | Arch3_+0c | Arch3_+3.5c | Arch4_C2 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| F1 | A | 10x | 10.0x | +109.31% | +94.33% | +33.66% | +898.13% | +166.06% | +118.99% | +93.83% |
| F1 | A | 25x | 24.43x | +86.07% | +60.52% | -27.50% | +965.95% | +281.66% | +214.41% | +96.82% |
| F1 | A | 50x | 45.8x | +242.67% | +179.22% | -21.50% | +1636.18% | +341.62% | +238.22% | +96.82% |
| F1 | A | 100x | 86.32x | +98.94% | +82.33% | -48.51% | +2771.60% | +620.03% | +387.18% | +96.82% |
| F1 | A | 250x | 212.43x | +34.87% | +30.17% | -58.89% | +3774.15% | +368.62% | +231.25% | +96.82% |
| F1 | A | 500x | 381.3x | +8.04% | +3.32% | -61.31% | +7588.34% | +701.25% | +415.80% | +96.82% |
| F1 | A | 1000x | 595.38x | +10.44% | +5.32% | -60.19% | +9662.50% | +2557.25% | +1280.90% | +98.06% |
| F1 | B | 10x | 8.52x | +112.86% | +97.08% | +35.76% | +718.21% | +162.05% | +122.28% | +88.63% |
| F1 | B | 25x | 8.86x | +102.64% | +87.63% | +29.25% | +753.99% | +205.71% | +156.66% | +106.70% |
| F1 | B | 50x | 8.86x | +102.64% | +87.63% | +29.25% | +1466.26% | +326.45% | +232.77% | +106.70% |
| F1 | B | 100x | 8.86x | +102.64% | +87.63% | +29.25% | +2243.25% | +419.90% | +270.24% | +106.70% |
| F1 | B | 250x | 8.86x | +102.64% | +87.63% | +29.25% | +2254.99% | +413.12% | +264.45% | +106.70% |
| F1 | B | 500x | 8.86x | +102.64% | +87.63% | +29.25% | +2254.99% | +413.12% | +264.45% | +106.70% |
| F1 | B | 1000x | 8.86x | +104.66% | +89.50% | +30.54% | +4302.34% | +543.47% | +329.46% | +109.02% |
| F1 | C | 10x | 6.99x | +49.42% | +38.02% | -4.81% | +563.11% | +93.50% | +70.32% | +46.51% |
| F1 | C | 25x | 7.22x | +44.70% | +33.66% | -7.82% | +806.77% | +185.97% | +125.53% | +39.05% |
| F1 | C | 50x | 7.22x | +44.70% | +33.66% | -7.82% | +1233.84% | +248.86% | +161.76% | +39.05% |
| F1 | C | 100x | 7.22x | +44.70% | +33.66% | -7.82% | +1391.72% | +246.72% | +159.25% | +39.05% |
| F1 | C | 250x | 7.22x | +44.70% | +33.66% | -7.82% | +1423.04% | +219.58% | +142.50% | +39.05% |
| F1 | C | 500x | 7.22x | +44.70% | +33.66% | -7.82% | +1423.04% | +219.58% | +142.50% | +39.05% |
| F1 | C | 1000x | 7.22x | +45.43% | +34.33% | -7.35% | +3201.76% | +700.70% | +367.10% | +39.91% |
| F2 | A | 10x | 9.99x | +91.84% | +78.11% | +22.51% | +898.75% | +153.54% | +113.13% | +90.82% |
| F2 | A | 25x | 24.35x | +183.21% | +148.21% | +21.60% | +1004.50% | +281.45% | +217.11% | +82.38% |
| F2 | A | 50x | 46.58x | +136.03% | +91.88% | -35.29% | +1583.57% | +320.55% | +217.76% | +82.38% |
| F2 | A | 100x | 88.51x | +79.36% | +65.89% | -39.27% | +2675.81% | +445.45% | +293.08% | +82.38% |
| F2 | A | 250x | 219.04x | +116.66% | +112.88% | -30.63% | +3908.37% | +465.43% | +308.00% | +82.38% |
| F2 | A | 500x | 400.37x | +55.89% | +51.75% | -40.01% | +5289.39% | +656.65% | +349.10% | +82.38% |
| F2 | A | 1000x | 638.66x | +19.81% | +16.26% | -40.75% | +6725.65% | +660.06% | +411.42% | +83.54% |
| F2 | B | 10x | 7.99x | +74.08% | +60.64% | +10.72% | +668.21% | +152.11% | +119.28% | +69.73% |
| F2 | B | 25x | 8.45x | +80.50% | +66.56% | +14.79% | +809.06% | +253.44% | +191.56% | +87.61% |
| F2 | B | 50x | 8.45x | +80.50% | +66.56% | +14.79% | +1531.98% | +378.29% | +280.72% | +87.61% |
| F2 | B | 100x | 8.45x | +80.50% | +66.56% | +14.79% | +1890.26% | +416.02% | +300.71% | +87.61% |
| F2 | B | 250x | 8.45x | +80.50% | +66.56% | +14.79% | +2126.13% | +455.97% | +329.27% | +87.61% |
| F2 | B | 500x | 8.45x | +80.50% | +66.56% | +14.79% | +2126.13% | +455.97% | +329.27% | +87.61% |
| F2 | B | 1000x | 8.47x | +74.28% | +60.81% | +10.83% | +4688.97% | +1103.69% | +701.26% | +82.60% |
| F2 | C | 10x | 6.36x | +14.03% | +5.24% | -27.48% | +500.37% | +79.16% | +60.84% | +20.26% |
| F2 | C | 25x | 6.39x | +14.74% | +5.90% | -27.02% | +777.70% | +141.89% | +98.66% | +18.90% |
| F2 | C | 50x | 6.39x | +14.74% | +5.90% | -27.02% | +1016.65% | +174.38% | +115.45% | +18.90% |
| F2 | C | 100x | 6.39x | +14.74% | +5.90% | -27.02% | +1072.03% | +165.69% | +109.65% | +18.90% |
| F2 | C | 250x | 6.39x | +14.74% | +5.90% | -27.02% | +1075.18% | +165.61% | +109.57% | +18.90% |
| F2 | C | 500x | 6.39x | +14.74% | +5.90% | -27.02% | +1075.18% | +165.61% | +109.57% | +18.90% |
| F2 | C | 1000x | 6.39x | +15.39% | +6.50% | -26.61% | +1647.03% | +225.72% | +136.04% | +19.69% |

Paired differences `Arch_alt - Arch1` with date/gid 95% CIs and full-family BH q (M=100x, 1000x rows):

| Test | diff ROI | date CI | gid CI | p_max | BH q_full | Holm_full |
|---|---:|---|---|---:|---:|---:|
| PAIR|F1|A|M100|Arch2_Hemp_minus_Arch1_H_M1_emp | +2672.66% | [+2094.3,+3258.3] | [+2097.1,+3268.5] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|A|M100|Arch3_gap0c_minus_Arch1_H_M1_emp | +521.08% | [+267.3,+785.4] | [+277.2,+789.2] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|A|M100|Arch3_gap2c_minus_Arch1_H_M1_emp | +344.71% | [+143.8,+535.3] | [+151.5,+537.7] | 0.0020 | 0.0032 | 1.0000 |
| PAIR|F1|A|M100|Arch3_gap3p5c_minus_Arch1_H_M1_emp | +288.24% | [+101.6,+470.2] | [+108.6,+461.2] | 0.0040 | 0.0063 | 1.0000 |
| PAIR|F1|A|M100|Arch4_C2_minus_Arch1_H_M1_emp | -2.13% | [-154.7,+137.1] | [-157.3,+122.6] | 0.9940 | 0.9951 | 1.0000 |
| PAIR|F1|A|M100|Arch2_Hemp_minus_Arch1_H_M2_full | +2689.27% | [+2112.1,+3277.3] | [+2121.1,+3290.0] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|A|M100|Arch3_gap0c_minus_Arch1_H_M2_full | +537.69% | [+289.9,+805.0] | [+301.2,+799.8] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|A|M100|Arch3_gap2c_minus_Arch1_H_M2_full | +361.32% | [+169.9,+546.3] | [+180.3,+549.7] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|A|M100|Arch3_gap3p5c_minus_Arch1_H_M2_full | +304.85% | [+126.0,+475.1] | [+134.1,+472.6] | 0.0020 | 0.0032 | 1.0000 |
| PAIR|F1|A|M100|Arch4_C2_minus_Arch1_H_M2_full | +14.48% | [-122.6,+141.9] | [-129.9,+131.8] | 0.8080 | 0.8304 | 1.0000 |
| PAIR|F1|A|M1000|Arch2_Hemp_minus_Arch1_H_M1_emp | +9652.06% | [+5577.0,+14042.9] | [+5708.4,+14079.3] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|A|M1000|Arch3_gap0c_minus_Arch1_H_M1_emp | +2546.81% | [+1128.7,+4207.0] | [+1115.2,+4243.4] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|A|M1000|Arch3_gap2c_minus_Arch1_H_M1_emp | +1539.16% | [+695.5,+2462.1] | [+730.0,+2499.3] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|A|M1000|Arch3_gap3p5c_minus_Arch1_H_M1_emp | +1270.46% | [+577.3,+2032.7] | [+610.2,+2076.1] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|A|M1000|Arch4_C2_minus_Arch1_H_M1_emp | +87.62% | [-45.0,+196.4] | [-36.6,+201.6] | 0.1780 | 0.2143 | 1.0000 |
| PAIR|F1|A|M1000|Arch2_Hemp_minus_Arch1_H_M2_full | +9657.18% | [+5581.9,+14046.5] | [+5714.3,+14080.7] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|A|M1000|Arch3_gap0c_minus_Arch1_H_M2_full | +2551.93% | [+1131.6,+4209.2] | [+1124.9,+4243.6] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|A|M1000|Arch3_gap2c_minus_Arch1_H_M2_full | +1544.29% | [+702.4,+2469.1] | [+733.2,+2507.0] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|A|M1000|Arch3_gap3p5c_minus_Arch1_H_M2_full | +1275.58% | [+581.5,+2039.1] | [+615.3,+2076.3] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|A|M1000|Arch4_C2_minus_Arch1_H_M2_full | +92.74% | [-32.4,+196.8] | [-26.1,+203.1] | 0.1300 | 0.1582 | 1.0000 |
| PAIR|F1|B|M100|Arch2_Hemp_minus_Arch1_H_M1_emp | +2140.61% | [+1660.0,+2656.3] | [+1701.3,+2585.4] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|B|M100|Arch3_gap0c_minus_Arch1_H_M1_emp | +317.27% | [+165.5,+567.0] | [+169.5,+526.2] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|B|M100|Arch3_gap2c_minus_Arch1_H_M1_emp | +232.11% | [+125.9,+399.3] | [+126.4,+376.5] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|B|M100|Arch3_gap3p5c_minus_Arch1_H_M1_emp | +167.60% | [+94.1,+265.3] | [+95.0,+254.3] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|B|M100|Arch4_C2_minus_Arch1_H_M1_emp | +4.06% | [-16.8,+26.7] | [-16.6,+27.3] | 0.7460 | 0.7752 | 1.0000 |
| PAIR|F1|B|M100|Arch2_Hemp_minus_Arch1_H_M2_full | +2155.62% | [+1671.1,+2677.6] | [+1713.4,+2603.9] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|B|M100|Arch3_gap0c_minus_Arch1_H_M2_full | +332.27% | [+180.4,+585.8] | [+182.0,+541.5] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|B|M100|Arch3_gap2c_minus_Arch1_H_M2_full | +247.11% | [+140.1,+417.7] | [+140.7,+391.5] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|B|M100|Arch3_gap3p5c_minus_Arch1_H_M2_full | +182.61% | [+111.3,+281.0] | [+110.6,+270.1] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|B|M100|Arch4_C2_minus_Arch1_H_M2_full | +19.06% | [-2.3,+43.9] | [-2.6,+43.2] | 0.1020 | 0.1269 | 1.0000 |
| PAIR|F1|B|M1000|Arch2_Hemp_minus_Arch1_H_M1_emp | +4197.68% | [+2220.6,+7096.1] | [+2015.1,+6831.2] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|B|M1000|Arch3_gap0c_minus_Arch1_H_M1_emp | +438.81% | [+191.8,+854.5] | [+180.6,+806.9] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|B|M1000|Arch3_gap2c_minus_Arch1_H_M1_emp | +313.96% | [+144.9,+592.2] | [+139.1,+563.3] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|B|M1000|Arch3_gap3p5c_minus_Arch1_H_M1_emp | +224.80% | [+113.3,+392.8] | [+107.6,+382.7] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|B|M1000|Arch4_C2_minus_Arch1_H_M1_emp | +4.36% | [-16.9,+28.1] | [-15.8,+30.3] | 0.7600 | 0.7875 | 1.0000 |
| PAIR|F1|B|M1000|Arch2_Hemp_minus_Arch1_H_M2_full | +4212.84% | [+2233.4,+7111.8] | [+2027.5,+6848.1] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|B|M1000|Arch3_gap0c_minus_Arch1_H_M2_full | +453.97% | [+203.6,+871.2] | [+193.2,+820.8] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|B|M1000|Arch3_gap2c_minus_Arch1_H_M2_full | +329.12% | [+158.2,+608.9] | [+153.4,+577.0] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|B|M1000|Arch3_gap3p5c_minus_Arch1_H_M2_full | +239.96% | [+128.1,+407.5] | [+122.3,+396.8] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|B|M1000|Arch4_C2_minus_Arch1_H_M2_full | +19.52% | [-2.0,+44.6] | [-2.8,+45.1] | 0.1140 | 0.1401 | 1.0000 |
| PAIR|F1|C|M100|Arch2_Hemp_minus_Arch1_H_M1_emp | +1347.02% | [+1117.1,+1601.6] | [+1114.1,+1614.8] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|C|M100|Arch3_gap0c_minus_Arch1_H_M1_emp | +202.02% | [+126.7,+296.8] | [+118.4,+292.5] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|C|M100|Arch3_gap2c_minus_Arch1_H_M1_emp | +150.60% | [+93.7,+220.8] | [+87.8,+220.4] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|C|M100|Arch3_gap3p5c_minus_Arch1_H_M1_emp | +114.55% | [+69.0,+169.6] | [+63.8,+164.8] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|C|M100|Arch4_C2_minus_Arch1_H_M1_emp | -5.65% | [-22.0,+10.8] | [-21.8,+11.0] | 0.4680 | 0.5235 | 1.0000 |
| PAIR|F1|C|M100|Arch2_Hemp_minus_Arch1_H_M2_full | +1358.06% | [+1126.3,+1615.3] | [+1121.3,+1628.4] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|C|M100|Arch3_gap0c_minus_Arch1_H_M2_full | +213.06% | [+138.4,+309.0] | [+128.4,+305.6] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|C|M100|Arch3_gap2c_minus_Arch1_H_M2_full | +161.64% | [+105.2,+232.9] | [+98.6,+232.9] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|C|M100|Arch3_gap3p5c_minus_Arch1_H_M2_full | +125.59% | [+80.7,+180.8] | [+76.1,+176.5] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|C|M100|Arch4_C2_minus_Arch1_H_M2_full | +5.39% | [-11.3,+22.5] | [-11.0,+22.1] | 0.5600 | 0.6087 | 1.0000 |
| PAIR|F1|C|M1000|Arch2_Hemp_minus_Arch1_H_M1_emp | +3156.33% | [+1917.4,+4893.5] | [+1853.0,+4668.5] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|C|M1000|Arch3_gap0c_minus_Arch1_H_M1_emp | +655.27% | [+252.4,+1282.9] | [+228.4,+1184.8] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|C|M1000|Arch3_gap2c_minus_Arch1_H_M1_emp | +459.86% | [+175.6,+900.8] | [+160.9,+836.7] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|C|M1000|Arch3_gap3p5c_minus_Arch1_H_M1_emp | +321.67% | [+127.8,+605.4] | [+121.6,+565.9] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|C|M1000|Arch4_C2_minus_Arch1_H_M1_emp | -5.52% | [-21.9,+10.9] | [-19.8,+10.2] | 0.4840 | 0.5385 | 1.0000 |
| PAIR|F1|C|M1000|Arch2_Hemp_minus_Arch1_H_M2_full | +3167.43% | [+1927.7,+4904.5] | [+1862.1,+4678.3] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|C|M1000|Arch3_gap0c_minus_Arch1_H_M2_full | +666.37% | [+264.2,+1294.3] | [+239.1,+1196.7] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|C|M1000|Arch3_gap2c_minus_Arch1_H_M2_full | +470.96% | [+186.1,+911.9] | [+171.7,+847.9] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|C|M1000|Arch3_gap3p5c_minus_Arch1_H_M2_full | +332.77% | [+139.7,+616.5] | [+132.2,+576.9] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F1|C|M1000|Arch4_C2_minus_Arch1_H_M2_full | +5.58% | [-11.1,+22.4] | [-9.1,+21.4] | 0.5180 | 0.5700 | 1.0000 |
| PAIR|F2|A|M100|Arch2_Hemp_minus_Arch1_H_M1_emp | +2596.45% | [+2060.4,+3200.9] | [+2051.0,+3144.1] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|A|M100|Arch3_gap0c_minus_Arch1_H_M1_emp | +366.09% | [+152.6,+590.9] | [+166.1,+581.5] | 0.0020 | 0.0032 | 1.0000 |
| PAIR|F2|A|M100|Arch3_gap2c_minus_Arch1_H_M1_emp | +267.51% | [+83.2,+448.7] | [+88.3,+451.4] | 0.0080 | 0.0121 | 1.0000 |
| PAIR|F2|A|M100|Arch3_gap3p5c_minus_Arch1_H_M1_emp | +213.72% | [+39.6,+376.6] | [+47.9,+378.8] | 0.0160 | 0.0234 | 1.0000 |
| PAIR|F2|A|M100|Arch4_C2_minus_Arch1_H_M1_emp | +3.02% | [-145.8,+129.5] | [-136.9,+136.5] | 0.9800 | 0.9826 | 1.0000 |
| PAIR|F2|A|M100|Arch2_Hemp_minus_Arch1_H_M2_full | +2609.91% | [+2078.5,+3207.7] | [+2060.6,+3152.5] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|A|M100|Arch3_gap0c_minus_Arch1_H_M2_full | +379.55% | [+174.3,+598.5] | [+183.5,+589.0] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|A|M100|Arch3_gap2c_minus_Arch1_H_M2_full | +280.97% | [+107.4,+453.5] | [+108.7,+458.6] | 0.0040 | 0.0063 | 1.0000 |
| PAIR|F2|A|M100|Arch3_gap3p5c_minus_Arch1_H_M2_full | +227.18% | [+64.4,+384.9] | [+67.8,+386.3] | 0.0100 | 0.0149 | 1.0000 |
| PAIR|F2|A|M100|Arch4_C2_minus_Arch1_H_M2_full | +16.48% | [-121.8,+136.0] | [-113.7,+141.0] | 0.8060 | 0.8297 | 1.0000 |
| PAIR|F2|A|M1000|Arch2_Hemp_minus_Arch1_H_M1_emp | +6705.84% | [+3762.3,+10380.3] | [+3707.1,+10130.5] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|A|M1000|Arch3_gap0c_minus_Arch1_H_M1_emp | +640.25% | [+328.2,+1030.6] | [+310.8,+992.6] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|A|M1000|Arch3_gap2c_minus_Arch1_H_M1_emp | +482.95% | [+234.7,+775.0] | [+213.2,+746.6] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|A|M1000|Arch3_gap3p5c_minus_Arch1_H_M1_emp | +391.61% | [+183.2,+638.1] | [+157.5,+606.3] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|A|M1000|Arch4_C2_minus_Arch1_H_M1_emp | +63.73% | [-68.5,+182.4] | [-80.4,+176.8] | 0.3380 | 0.3875 | 1.0000 |
| PAIR|F2|A|M1000|Arch2_Hemp_minus_Arch1_H_M2_full | +6709.39% | [+3769.1,+10382.4] | [+3710.7,+10131.6] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|A|M1000|Arch3_gap0c_minus_Arch1_H_M2_full | +643.79% | [+334.1,+1031.8] | [+320.2,+998.8] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|A|M1000|Arch3_gap2c_minus_Arch1_H_M2_full | +486.50% | [+240.6,+776.0] | [+221.5,+748.6] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|A|M1000|Arch3_gap3p5c_minus_Arch1_H_M2_full | +395.16% | [+189.2,+639.3] | [+165.2,+609.2] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|A|M1000|Arch4_C2_minus_Arch1_H_M2_full | +67.27% | [-60.3,+183.1] | [-72.6,+178.0] | 0.3020 | 0.3477 | 1.0000 |
| PAIR|F2|B|M100|Arch2_Hemp_minus_Arch1_H_M1_emp | +1809.76% | [+1383.3,+2304.8] | [+1401.4,+2275.5] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|B|M100|Arch3_gap0c_minus_Arch1_H_M1_emp | +335.53% | [+202.8,+498.7] | [+198.1,+498.3] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|B|M100|Arch3_gap2c_minus_Arch1_H_M1_emp | +254.05% | [+158.6,+371.7] | [+153.6,+373.3] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|B|M100|Arch3_gap3p5c_minus_Arch1_H_M1_emp | +220.21% | [+132.7,+330.0] | [+127.7,+331.0] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|B|M100|Arch4_C2_minus_Arch1_H_M1_emp | +7.11% | [-13.5,+29.8] | [-14.3,+29.3] | 0.5520 | 0.6031 | 1.0000 |
| PAIR|F2|B|M100|Arch2_Hemp_minus_Arch1_H_M2_full | +1823.70% | [+1394.1,+2323.3] | [+1410.3,+2293.7] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|B|M100|Arch3_gap0c_minus_Arch1_H_M2_full | +349.47% | [+215.2,+515.4] | [+208.8,+515.0] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|B|M100|Arch3_gap2c_minus_Arch1_H_M2_full | +267.99% | [+170.6,+387.3] | [+164.8,+387.9] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|B|M100|Arch3_gap3p5c_minus_Arch1_H_M2_full | +234.15% | [+145.6,+345.5] | [+140.0,+349.4] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|B|M100|Arch4_C2_minus_Arch1_H_M2_full | +21.05% | [+0.4,+46.9] | [-0.2,+45.2] | 0.0540 | 0.0722 | 1.0000 |
| PAIR|F2|B|M1000|Arch2_Hemp_minus_Arch1_H_M1_emp | +4614.69% | [+1980.6,+7763.3] | [+2049.2,+7938.4] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|B|M1000|Arch3_gap0c_minus_Arch1_H_M1_emp | +1029.42% | [+232.0,+2210.1] | [+284.9,+2188.9] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|B|M1000|Arch3_gap2c_minus_Arch1_H_M1_emp | +741.93% | [+182.6,+1577.2] | [+207.3,+1556.7] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|B|M1000|Arch3_gap3p5c_minus_Arch1_H_M1_emp | +626.98% | [+154.5,+1334.5] | [+183.1,+1303.8] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|B|M1000|Arch4_C2_minus_Arch1_H_M1_emp | +8.32% | [-11.6,+29.4] | [-11.8,+28.6] | 0.4820 | 0.5366 | 1.0000 |
| PAIR|F2|B|M1000|Arch2_Hemp_minus_Arch1_H_M2_full | +4628.16% | [+1991.4,+7776.8] | [+2055.4,+7953.0] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|B|M1000|Arch3_gap0c_minus_Arch1_H_M2_full | +1042.88% | [+244.4,+2224.8] | [+295.1,+2203.3] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|B|M1000|Arch3_gap2c_minus_Arch1_H_M2_full | +755.39% | [+193.1,+1594.9] | [+216.1,+1572.7] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|B|M1000|Arch3_gap3p5c_minus_Arch1_H_M2_full | +640.45% | [+164.7,+1355.6] | [+192.4,+1319.9] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|B|M1000|Arch4_C2_minus_Arch1_H_M2_full | +21.79% | [+0.8,+44.0] | [+0.6,+45.2] | 0.0440 | 0.0598 | 1.0000 |
| PAIR|F2|C|M100|Arch2_Hemp_minus_Arch1_H_M1_emp | +1057.28% | [+889.7,+1239.0] | [+904.0,+1238.6] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|C|M100|Arch3_gap0c_minus_Arch1_H_M1_emp | +150.95% | [+105.0,+210.1] | [+109.5,+212.9] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|C|M100|Arch3_gap2c_minus_Arch1_H_M1_emp | +118.42% | [+86.8,+159.4] | [+88.3,+162.7] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|C|M100|Arch3_gap3p5c_minus_Arch1_H_M1_emp | +94.91% | [+68.1,+126.3] | [+69.5,+127.1] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|C|M100|Arch4_C2_minus_Arch1_H_M1_emp | +4.16% | [-9.4,+18.5] | [-11.5,+19.2] | 0.5880 | 0.6301 | 1.0000 |
| PAIR|F2|C|M100|Arch2_Hemp_minus_Arch1_H_M2_full | +1066.12% | [+896.6,+1250.2] | [+910.8,+1249.3] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|C|M100|Arch3_gap0c_minus_Arch1_H_M2_full | +159.78% | [+112.7,+219.0] | [+118.4,+221.7] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|C|M100|Arch3_gap2c_minus_Arch1_H_M2_full | +127.26% | [+95.7,+168.6] | [+97.6,+170.9] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|C|M100|Arch3_gap3p5c_minus_Arch1_H_M2_full | +103.75% | [+78.3,+134.6] | [+79.6,+136.0] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|C|M100|Arch4_C2_minus_Arch1_H_M2_full | +13.00% | [-1.0,+28.0] | [-2.9,+29.1] | 0.0960 | 0.1206 | 1.0000 |
| PAIR|F2|C|M1000|Arch2_Hemp_minus_Arch1_H_M1_emp | +1631.63% | [+1107.7,+2335.6] | [+1101.6,+2272.9] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|C|M1000|Arch3_gap0c_minus_Arch1_H_M1_emp | +210.33% | [+119.2,+335.5] | [+117.7,+340.2] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|C|M1000|Arch3_gap2c_minus_Arch1_H_M1_emp | +154.72% | [+96.1,+232.5] | [+95.0,+236.8] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|C|M1000|Arch3_gap3p5c_minus_Arch1_H_M1_emp | +120.65% | [+78.6,+178.4] | [+77.2,+176.7] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|C|M1000|Arch4_C2_minus_Arch1_H_M1_emp | +4.30% | [-10.0,+20.1] | [-9.4,+20.7] | 0.5860 | 0.6283 | 1.0000 |
| PAIR|F2|C|M1000|Arch2_Hemp_minus_Arch1_H_M2_full | +1640.52% | [+1114.5,+2348.9] | [+1109.9,+2284.0] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|C|M1000|Arch3_gap0c_minus_Arch1_H_M2_full | +219.22% | [+128.2,+345.2] | [+125.7,+350.9] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|C|M1000|Arch3_gap2c_minus_Arch1_H_M2_full | +163.61% | [+105.1,+241.6] | [+103.7,+245.8] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|C|M1000|Arch3_gap3p5c_minus_Arch1_H_M2_full | +129.54% | [+87.0,+187.0] | [+85.5,+186.1] | 0.0010 | 0.0016 | 1.0000 |
| PAIR|F2|C|M1000|Arch4_C2_minus_Arch1_H_M2_full | +13.19% | [-1.4,+29.4] | [-1.2,+30.2] | 0.0780 | 0.1003 | 1.0000 |

Exact crossover multiple `M_crit` where sequential sub-25x rollover first dominates direct RFQ (both H_M1_emp and H_M2_full direct, same `(fold,stream)` cells):

| Fold | Stream | smallest M with Arch2 > Arch1 (H_M1_emp) | smallest M with Arch2 > Arch1 (H_M2_full) | smallest M with Arch3_+0c > Arch1 (H_M1_emp) |
|---|---|---|---|---|
| F1 | A | 10x (+788.82pp) | 10x (+803.80pp) | 10x (+56.74pp) |
| F2 | A | 10x (+806.90pp) | 10x (+820.63pp) | 10x (+61.70pp) |
| F1 | B | 10x (+605.35pp) | 10x (+621.13pp) | 10x (+49.19pp) |
| F2 | B | 10x (+594.13pp) | 10x (+607.57pp) | 10x (+78.03pp) |
| F1 | C | 10x (+513.69pp) | 10x (+525.09pp) | 10x (+44.08pp) |
| F2 | C | 10x (+486.35pp) | 10x (+495.13pp) | 10x (+65.14pp) |

## 4. Multiplicity, audit, and confidence

Full tested family = **1887 tests** (stream stress + decomposition arms + paired comparisons); BH q<=0.05 = 1367; Holm<=0.05 = 0; min BH q = 0.00164; min Holm p = 1.00000; min raw p = 0.00100.

| Group | tests | BH<=0.05 | Holm<=0.05 |
|---|---:|---:|---:|
| decomposition_arm | 504 | 360 | 0 |
| decomposition_paired | 1050 | 825 | 0 |
| stream_stress | 333 | 182 | 0 |

Confidence levels: **HIGH** for the H29 cut-vs-multiple power law (53% R2, 110 fills, 39 waves), the 0.85 requote fill-rate collapse (66.7% at `<25x` vs 8.3% at `>=1000x`), and the arithmetic of integer-$1 rollover; **MODERATE** for the multivariate `no_share` / `is_mixed` / `prot_share` surcharges (wave-clustered but collinear and n=110) and for the OOS decomposition rankings (single historical panel per fold, synthetic ask-gap injection on Stream A); **LOW / UNKNOWN** for the within-`<25x` `no_share` slope (zero low-`no_share` controls) and for Stream C's cross-game K=4/5 coverage (only ~2.7 distinct `gid` per date in `fs_parlay_legs.parquet`).

Limitations: (1) historical Stream A/B asks are sportsbook NO prices plus injected Dec-2026 gap pool, not executable Kalshi quote snapshots; (2) H_M1/H_M2 un-floored predictions below ~25x are economically implausible (cut<1) and are floored at 1.0, with the empirical `<25x` median 1.0854x used as the canonical stage cut; direct high-multiple RFQ prices are not floored at 1c so the exact cent-rounded fee (1c minimum per contract) correctly dominates sub-cent quotes; (3) Arch-2 stages use distinct same-date tickets staggered across date indices, not literally the same legs as Arch-1, so paired date/gid bootstrap controls clustering but not identical-leg variance; (4) H_M3 acceptance is modelled via empirical bin fill rates (selection on unobservables means conditional-on-fill ROI at high multiples is optimistic); (5) no SQLite database was opened, no live model/recorder/process/port/API/secret was touched, no bets placed, no git commit/push, no raw prediction dumps retained.

Artifacts: `slq028_h29_empirical_posted_mult_no_share_rfq_cut_sub25x_decomposition.py/.json/.md` inside `research/freebuff_runs/`.
