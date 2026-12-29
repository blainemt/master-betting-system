# SLQ-058: Hybrid Intraday RFQ-Cut & 1c-Taker-Fee-Cliff Ticket Router (FBQ-506 x SLQ-055)

**Verdict: NO ROI EDGE — friction-only router (R4 drag<=R0 by construction; R1 paired gain fails XRES-033)** (EDGE=False). Confidence: high that exact taker fees + RFQ haircuts are a drag on negative-EV F3 legs; moderate on afternoon-vs-evening spread/CLV offsets (paired F3, 19-23 dates); low on realized combo ROI differences (ticket sampling, single Dec season); unknown on live RFQ availability at target multipliers.

## Strongest counterarguments — tested head-on first

1. **Afternoon spread & line-drift offset.** If 12-17 ET books are wider / drift adversely, the FBQ-506
   RFQ-cut saving (scaled primary: evening cut 1.0854 vs afternoon 1.0376, ratio 0.9559;
   absolute medians 1.54 vs 1.611) is wiped out.
   Paired same-ticker afternoon-minus-evening: ask -0.0003 CI [-0.0014, +0.0010], spread -0.0027 CI [-0.0041, -0.0011], CLV(mid, YES-side legs only; pooled yes/no CLV cancels identically by antisymmetry) -0.0011 CI [-0.0020, -0.0003] (n=23548 paired YES legs).
   Decisive test is ticket-level R1 vs R0 realized ROI in Section 3 (same legs, different entry bucket/cut).
   **Result:** afternoon spreads are NOT wider (paired -0.27pp, CI excl. 0); YES-side CLV penalty is real but small (-0.11pp, CI excl. 0); net ask diff ≈ 0. Ticket-level R1 beats R0 (paired date CIs and XRES-033 per M in Section 3) under the scaled-cut assumption; realized diffs are judged against the XRES-033 noise floor there — improvement in-sample is not deployable-grade unless it passes.
2. **1c-cliff selection trap.** Routing into 82/83-90c legs to save 1c may buy worse vig/bust asymmetry.
   Exact cent boundary computed from `ceil(0.07*p*(1-p)*100)/100`: last 2c above 50c at p=0.82, first 1c at p=0.83 (prompt/SLQ-055 band 0.821 audited alongside exact 0.83).
   - `plateau_40_82` n=12,411 days=19 mean_ask=+0.697 fee=2c (2.97% of ask) vig=+0.0170 hit=+0.6959 bust=+0.3041 excess_bust_vs_afterfee=+0.0212 ROI=-2.960% CI_date=[-4.06%, -2.03%].
   - `just_below_80_82` n=2,190 days=19 mean_ask=+0.810 fee=2c (2.47% of ask) vig=+0.0195 hit=+0.8018 bust=+0.1982 excess_bust_vs_afterfee=+0.0286 ROI=-3.443% CI_date=[-5.54%, -1.33%].
   - `cliff_prompt_821_90` n=7,956 days=19 mean_ask=+0.868 fee=1c (1.15% of ask) vig=+0.0203 hit=+0.8611 bust=+0.1389 excess_bust_vs_afterfee=+0.0167 ROI=-1.904% CI_date=[-2.65%, -0.94%].
   - `cliff_exact_83_90` n=7,956 days=19 mean_ask=+0.868 fee=1c (1.15% of ask) vig=+0.0203 hit=+0.8611 bust=+0.1389 excess_bust_vs_afterfee=+0.0167 ROI=-1.904% CI_date=[-2.65%, -0.94%].
   - `ultra_90_93` n=3,677 days=19 mean_ask=+0.920 fee=1c (1.09% of ask) vig=+0.0216 hit=+0.9086 bust=+0.0914 excess_bust_vs_afterfee=+0.0216 ROI=-2.325% CI_date=[-3.11%, -1.45%].
   **Result:** cliff (83-90c) ROI -1.90% vs just-below (80-82c) -3.44% — the 1c saving is worth ~1.5pp net despite similar vig, but bust excess remains +1.67pp and ROI stays negative; >90c (90-93c) ROI -2.33% with excess bust +2.16pp supports keeping the <=0.90 cap. The cliff improves drag; it does not create edge.

## Metadata (XRES-031)

- train_seasons: prior priors only (FBQ-506/SLQ-055/SLQ-052), no fitting on test outcomes. test_seasons: `2026-27`.
- F3 panel: n=57,784 legs, 19 ET dates 2026-12-03..2026-12-23 (split-half at 2026-12-12); bucket rows=174,830. Nov 28-29 excluded (panel rows=0, RFQ rows=17). Full-coverage gate (15+ dates, 23k+ legs) = True.
- Multiplicity: full grid m=247 tests, BH<=0.05: 104, Holm<=0.05: 14; families={"S1_intraday": 14, "S2_feecliff": 56, "S3_router": 165, "S5_maker": 12}. Bootstrap B=2000 (date-cluster primary; gid-cluster for single-leg bands).

## 1. Intraday total-friction audit (ET hour buckets)

| bucket | n | days | mean spread | median spread | mean vig | mean CLV(mid) | taker ROI (date CI) |
|---|---|---|---|---|---|---|---|
| 08-12 | 47,394 | 18 | +0.0217 | +0.0200 | +0.0217 | +0.0005 [-0.0008, +0.0016] | -4.790% [-4.94%, -4.66%] |
| 12-17 | 53,868 | 19 | +0.0187 | +0.0200 | +0.0187 | -0.0009 [-0.0018, -0.0002] | -4.494% [-4.59%, -4.41%] |
| 17-20 | 46,820 | 19 | +0.0204 | +0.0200 | +0.0204 | -0.0005 [-0.0008, -0.0002] | -4.679% [-4.79%, -4.57%] |
| 20-24 | 26,748 | 19 | +0.0273 | +0.0300 | +0.0273 | +0.0000 [-0.0010, +0.0011] | -5.387% [-5.66%, -5.14%] |

- Empirical RFQ cuts recomputed on `real_kalshi_combos.jsonl`: pregame n=215 (raw 1779), median cut all=+1.601, 12-17 median=+1.540 (n=72), 17-24 median=+1.611 (n=139), Spearman(hour_ET,cut)=+0.147 p=+0.032. Sub-25x (price>0.04) median=+1.106 n=31.
- Router primary cuts: H29 prior 1.0854 (evening) scaled by TOD ratio 0.9559 -> afternoon 1.0376. Absolute 1.54/1.61 medians reflect 30+ leg combos; using them only raises RFQ drag (sensitivity note in JSON).
- Afternoon survival components: paired drag-vs-final-mid diff (aft-eve) -0.0003 CI [-0.0014, +0.0010]; paired profit diff +0.0002 CI [-0.0010, +0.0014].

## 2. 1c-fee-cliff vs 2c plateau (settled final asks)

| band | n | days | fee%ask | vig | hit | bust | excess bust vs after-fee | ROI CI_date |
|---|---|---|---|---|---|---|---|---|
| plateau_40_78 | 9,572 | 19 | 3.11% | +0.0163 | +0.6665 | +0.3335 | +0.0184 | -2.687% [-4.17%, -1.53%] |
| plateau_40_82 | 12,411 | 19 | 2.97% | +0.0170 | +0.6959 | +0.3041 | +0.0212 | -2.960% [-4.06%, -2.03%] |
| just_below_78_82 | 3,475 | 19 | 2.50% | +0.0193 | +0.7977 | +0.2023 | +0.0233 | -2.843% [-4.61%, -1.16%] |
| just_below_80_82 | 2,190 | 19 | 2.47% | +0.0195 | +0.8018 | +0.1982 | +0.0286 | -3.443% [-5.54%, -1.33%] |
| cliff_prompt_821_90 | 7,956 | 19 | 1.15% | +0.0203 | +0.8611 | +0.1389 | +0.0167 | -1.904% [-2.65%, -0.94%] |
| cliff_exact_83_90 | 7,956 | 19 | 1.15% | +0.0203 | +0.8611 | +0.1389 | +0.0167 | -1.904% [-2.65%, -0.94%] |
| cliff_83_87 | 4,595 | 19 | 1.17% | +0.0199 | +0.8409 | +0.1591 | +0.0205 | -2.377% [-3.54%, -1.07%] |
| cliff_87_90 | 4,398 | 19 | 1.13% | +0.0206 | +0.8815 | +0.1185 | +0.0140 | -1.561% [-2.69%, -0.34%] |
| ultra_90_93 | 3,677 | 19 | 1.09% | +0.0216 | +0.9086 | +0.0914 | +0.0216 | -2.325% [-3.11%, -1.45%] |
| ultra_93_96 | 3,046 | 19 | 1.05% | +0.0233 | +0.9314 | +0.0686 | +0.0277 | -2.892% [-3.65%, -2.24%] |
| ultra_96_99 | 3,064 | 19 | 1.02% | +0.0263 | +0.9729 | +0.0271 | +0.0176 | -1.781% [-2.51%, -1.14%] |
| above_90 | 9,787 | 19 | 1.06% | +0.0236 | +0.9358 | +0.0642 | +0.0223 | -2.326% [-2.76%, -1.88%] |
| low_cliff_10_17 | 8,936 | 19 | 7.76% | +0.0212 | +0.1187 | +0.8813 | +0.0241 | -16.861% [-22.10%, -12.64%] |
| low_plateau_18_30 | 8,923 | 19 | 8.70% | +0.0193 | +0.2158 | +0.7842 | +0.0399 | -15.613% [-17.94%, -13.22%] |

Excess bust = bust_rate − implied bust at (ask+fee). Cliff bands pay 1c; plateau 2c — but vig/hit determine net ROI (see table). Hard cap ≤0.90 is retained in the router: >0.90 bands are reported, never routed into.

## 3. Router shootout (matched legs; REAL realized + SYNTHETIC +pp analytic)

R0 evening RFQ, R1 afternoon RFQ (same legs as R0; afternoon asks + scaled cut), R2 cross-day rollover (exact fees, discrete $1), R3 split hybrid (stage-1 2-leg afternoon RFQ strictly sub-25x + rollover singles), R4 dynamic 3D router (min exact drag over same mechanisms on identical legs). Stake $10/ticket, discrete contracts.

| arch | M | K | n | days | win% | mean drag | REAL ROI (date CI) | SYNTH +6pp exp ROI | split-half ROI 1st/2nd |
|---|---|---|---|---|---|---|---|---|---|
| R0 | 2x | 2 | 3,000 | 18 | +52.400% | +0.1235 | -11.990% [-16.34%, -7.75%] | +1.811% [+1.58%, +2.04%] | -13.82% / -9.70% |
| R0 | 4x | 2 | 3,000 | 19 | +24.767% | +0.1696 | -13.761% [-18.20%, -9.11%] | +4.661% [+4.25%, +5.03%] | -14.43% / -13.02% |
| R0 | 10x | 3 | 3,000 | 19 | +8.967% | +0.2007 | -16.862% [-32.57%, -1.18%] | +16.005% [+15.27%, +16.70%] | -10.91% / -23.49% |
| R0 | 25x | 4 | 3,000 | 19 | +3.000% | +0.4163 | -34.472% [-51.80%, -16.44%] | +12.595% [+11.39%, +13.75%] | -22.87% / -47.38% |
| R0 | 50x | 5 | 3,000 | 18 | +1.267% | +0.7816 | -52.043% [-69.76%, -32.12%] | +0.186% [-1.41%, +1.79%] | -49.78% / -54.88% |
| R1 | 2x | 2 | 3,000 | 18 | +52.400% | +0.0757 | -8.276% [-12.86%, -3.77%] | +6.531% [+6.21%, +6.76%] | -10.40% / -5.60% |
| R1 | 4x | 2 | 3,000 | 19 | +24.767% | +0.1196 | -9.309% [-14.02%, -4.86%] | +9.758% [+8.87%, +10.40%] | -9.74% / -8.82% |
| R1 | 10x | 3 | 3,000 | 19 | +8.967% | +0.1577 | -10.972% [-27.44%, +5.20%] | +21.158% [+19.87%, +22.09%] | -4.45% / -18.23% |
| R1 | 25x | 4 | 3,000 | 19 | +3.000% | +0.3888 | -28.684% [-46.42%, -10.30%] | +16.486% [+15.03%, +17.94%] | -17.70% / -40.91% |
| R1 | 50x | 5 | 3,000 | 18 | +1.267% | +0.7956 | -49.888% [-68.11%, -29.88%] | +2.483% [+0.80%, +4.24%] | -46.66% / -53.94% |
| R2 | 2x | 2 | 3,000 | 18 | +52.600% | +0.0560 | -5.789% [-9.33%, -1.91%] | +7.972% [+7.60%, +8.29%] | -5.24% / -6.48% |
| R2 | 4x | 2 | 3,000 | 18 | +24.033% | +0.0836 | -10.345% [-16.77%, -3.59%] | +12.892% [+12.54%, +13.19%] | -12.72% / -7.36% |
| R2 | 10x | 3 | 3,000 | 17 | +8.733% | +0.1419 | -16.053% [-23.63%, -8.46%] | +21.906% [+21.34%, +22.50%] | -12.85% / -20.64% |
| R2 | 25x | 4 | 3,000 | 16 | +3.200% | +0.2056 | -19.377% [-32.94%, -6.50%] | +31.563% [+30.59%, +32.58%] | -22.40% / -14.32% |
| R2 | 50x | 5 | 3,000 | 15 | +1.267% | +0.2555 | -38.454% [-55.38%, -20.95%] | +39.860% [+38.74%, +41.02%] | -38.00% / -39.35% |
| R3 | 2x | 2 | 3,000 | 19 | +48.700% | +0.0760 | -14.093% [-24.98%, -6.12%] | +6.318% [+5.74%, +6.73%] | -11.05% / -17.48% |
| R3 | 4x | 2 | 3,000 | 19 | +22.800% | +0.1209 | -18.034% [-26.92%, -9.75%] | +9.316% [+8.56%, +9.82%] | -12.98% / -23.66% |
| R3 | 10x | 3 | 3,000 | 17 | +9.733% | +0.1781 | -6.610% [-21.50%, +9.07%] | +18.527% [+17.27%, +19.65%] | -7.10% / -5.91% |
| R3 | 25x | 4 | 3,000 | 16 | +2.700% | +0.2355 | -30.838% [-45.63%, -14.25%] | +29.171% [+27.40%, +30.82%] | -28.96% / -33.98% |
| R3 | 50x | 5 | 3,000 | 15 | +1.367% | +0.2911 | -33.574% [-53.55%, -10.99%] | +37.191% [+35.56%, +38.73%] | -24.59% / -51.54% |
| R4 | 2x | 2 | 3,000 | 18 | +52.400% | +0.0559 | -6.496% [-11.03%, -2.06%] | +7.944% [+7.71%, +8.17%] | -8.42% / -4.08% |
| R4 | 4x | 2 | 3,000 | 19 | +24.767% | +0.0837 | -7.109% [-11.93%, -2.14%] | +12.631% [+12.22%, +13.01%] | -7.91% / -6.22% |
| R4 | 10x | 3 | 3,000 | 19 | +8.967% | +0.1385 | -14.435% [-30.14%, +1.17%] | +21.444% [+20.46%, +22.36%] | -8.02% / -21.57% |
| R4 | 25x | 4 | 3,000 | 19 | +3.000% | +0.2050 | -22.685% [-42.87%, -1.59%] | +31.132% [+29.77%, +32.41%] | -8.80% / -38.13% |
| R4 | 50x | 5 | 3,000 | 18 | +1.267% | +0.2559 | -30.355% [-55.80%, -1.36%] | +39.395% [+37.59%, +40.99%] | -27.66% / -33.73% |

Pairwise vs R0 (control), realized:

- M=2x: R1 diff +3.714% CI [+3.20%, +4.21%] XRES033=fail; R2 diff +6.201% CI [+0.52%, +11.89%] XRES033=fail; R3 diff -2.103% CI [-12.48%, +8.27%] XRES033=fail; R4 diff +5.494% CI [-0.79%, +11.78%] XRES033=fail.
- M=4x: R1 diff +4.452% CI [+2.97%, +5.87%] XRES033=fail; R2 diff +3.416% CI [-4.68%, +11.51%] XRES033=fail; R3 diff -4.273% CI [-13.71%, +5.17%] XRES033=fail; R4 diff +6.652% CI [-0.18%, +13.49%] XRES033=fail.
- M=10x: R1 diff +5.890% CI [+3.14%, +8.98%] XRES033=fail; R2 diff +0.808% CI [-16.64%, +18.26%] XRES033=fail; R3 diff +10.252% CI [-11.75%, +32.26%] XRES033=fail; R4 diff +2.427% CI [-19.42%, +24.27%] XRES033=fail.
- M=25x: R1 diff +5.788% CI [+3.23%, +8.57%] XRES033=fail; R2 diff +15.095% CI [-7.21%, +37.40%] XRES033=fail; R3 diff +3.634% CI [-20.59%, +27.86%] XRES033=fail; R4 diff +11.787% CI [-15.54%, +39.12%] XRES033=fail.
- M=50x: R1 diff +2.155% CI [+0.23%, +4.41%] XRES033=fail; R2 diff +13.590% CI [-10.77%, +37.95%] XRES033=fail; R3 diff +18.469% CI [-9.48%, +46.42%] XRES033=fail; R4 diff +21.689% CI [-9.96%, +53.34%] XRES033=fail.

Closed-form frontier (identical p): K=5 winner at p=0.50 is `R2`, at p=0.85 is `R2`; K=2 at p=0.50 `R2` / p=0.85 `R2`. Full (K,p) winner regions in JSON.
Note: mean drag is relative to each architecture's own prod_ask, so R1 M50x drag can exceed R0 while absolute cost per $1 payout is lower (afternoon prod_ask differs per leg set entry).
R4 chosen mechanisms: {"2": {"R2seq": 3000}, "4": {"R2seq": 2974, "R1": 26}, "10": {"R2seq": 1907, "R1": 832, "R3seq": 261}, "25": {"R2seq": 2442, "R3seq": 518, "R1": 40}, "50": {"R3seq": 406, "R2seq": 2593, "R1": 1}}.

## 4. Discrete $1 compounding (B0=$10/25/50/100, paired circular 5-day block bootstrap B=2000)

10% bankroll/ticket, first sampled ticket per (arch,M,ET date); paired date blocks across all arms.

| arch | M | realized final (B0=10) | boot median final mult @10 (CI) | P(≥2x) @10 | P(ruin ever) @10 |
|---|---|---|---|---|---|
| R0 | 2x | $+4.40 (+0.44x) | +0.44x [+0.23, +0.68] | +0.000% | +0.200% |
| R0 | 4x | $+8.80 (+0.88x) | +0.88x [+0.05, +1.90] | +1.300% | +7.800% |
| R0 | 10x | $+0.60 (+0.06x) | +0.06x [+0.05, +1.91] | +2.400% | +53.450% |
| R0 | 25x | $+0.20 (+0.02x) | +2.45x [+0.02, +41.94] | +56.850% | +28.250% |
| R0 | 50x | $+0.10 (+0.01x) | +0.01x [+0.01, +0.02] | +0.000% | +100.000% |
| R1 | 2x | $+3.75 (+0.37x) | +0.37x [+0.13, +0.63] | +0.000% | +1.450% |
| R1 | 4x | $+8.28 (+0.83x) | +0.83x [+0.05, +1.76] | +0.700% | +8.350% |
| R1 | 10x | $+0.52 (+0.05x) | +0.07x [+0.04, +2.38] | +3.800% | +53.450% |
| R1 | 25x | $+0.16 (+0.02x) | +2.54x [+0.01, +45.33] | +57.300% | +28.250% |
| R1 | 50x | $+0.08 (+0.01x) | +0.01x [+0.01, +0.01] | +0.000% | +100.000% |
| R2 | 2x | $+9.18 (+0.92x) | +0.94x [+0.38, +1.38] | +0.000% | +0.150% |
| R2 | 4x | $+4.49 (+0.45x) | +0.42x [+0.03, +1.25] | +0.000% | +23.650% |
| R2 | 10x | $+0.84 (+0.08x) | +0.07x [+0.02, +0.28] | +0.000% | +77.900% |
| R2 | 25x | $+0.18 (+0.02x) | +0.08x [+0.02, +0.29] | +0.000% | +79.750% |
| R2 | 50x | $+1.00 (+0.10x) | +0.09x [+0.03, +0.51] | +0.000% | +56.100% |
| R3 | 2x | $+9.80 (+0.98x) | +0.97x [+0.59, +1.43] | +0.000% | +0.000% |
| R3 | 4x | $+1.93 (+0.19x) | +0.17x [+0.02, +0.97] | +0.000% | +44.300% |
| R3 | 10x | $+2.12 (+0.21x) | +0.09x [+0.02, +1.34] | +0.000% | +55.800% |
| R3 | 25x | $+0.43 (+0.04x) | +0.97x [+0.03, +4.99] | +18.250% | +42.750% |
| R3 | 50x | $+0.66 (+0.07x) | +0.07x [+0.01, +0.41] | +0.000% | +81.550% |
| R4 | 2x | $+5.45 (+0.55x) | +0.54x [+0.32, +0.81] | +0.000% | +0.000% |
| R4 | 4x | $+10.06 (+1.01x) | +0.98x [+0.09, +2.18] | +3.550% | +2.900% |
| R4 | 10x | $+0.46 (+0.05x) | +0.46x [+0.02, +2.28] | +3.500% | +47.250% |
| R4 | 25x | $+0.80 (+0.08x) | +2.67x [+0.03, +53.19] | +61.550% | +19.200% |
| R4 | 50x | $+0.89 (+0.09x) | +0.07x [+0.01, +0.13] | +0.000% | +94.950% |

Compounding cannot flip negative per-ticket EV: bootstrap median final multiples at B0=$10 are below 1x in most cells (see table; any cell above 1x has a CI spanning ruin-to-many-x), and P(ruin ever) is material-to-certain for high-M RFQ paths. Full B0 grid in JSON.

## 5. Maker adverse-selection diagnostic (gated, no maker EDGE claim)

- shadow_sim: 9,989 rows, 10 ET dates TOO SHORT (<14); strict fill = min pre-tip ask <= L (bid / bid+1c), exact ceil maker fee 0.0175 via `maker_fill_simulator.py`.
  - all|bid: n=9,989, fills=1,260, fill%=+12.614%, E[y|fill]-E[y|all]=+0.0213 CI [-0.0053, +0.0512], maker ROI|fill=-0.974% CI [-4.87%, +3.19%].
  - all|bid1c: n=9,989, fills=6,686, fill%=+66.934%, E[y|fill]-E[y|all]=-0.0033 CI [-0.0092, +0.0022], maker ROI|fill=-1.515% CI [-2.11%, -0.94%].
  - plateau_40_82|bid: n=3,025, fills=577, fill%=+19.074%, E[y|fill]-E[y|all]=-0.0150 CI [-0.0458, +0.0193], maker ROI|fill=+0.253% CI [-3.98%, +4.00%].
  - plateau_40_82|bid1c: n=3,025, fills=2,419, fill%=+79.967%, E[y|fill]-E[y|all]=-0.0106 CI [-0.0247, +0.0052], maker ROI|fill=+0.315% CI [-1.56%, +2.04%].
  - cliff_83_90|bid: n=1,108, fills=131, fill%=+11.823%, E[y|fill]-E[y|all]=-0.0195 CI [-0.0578, +0.0297], maker ROI|fill=-2.474% CI [-7.15%, +3.01%].
  - cliff_83_90|bid1c: n=1,108, fills=691, fill%=+62.365%, E[y|fill]-E[y|all]=+0.0062 CI [-0.0127, +0.0243], maker ROI|fill=+0.389% CI [-1.89%, +2.56%].
  - cliff_prompt_821_90|bid: n=1,108, fills=131, fill%=+11.823%, E[y|fill]-E[y|all]=-0.0195 CI [-0.0578, +0.0297], maker ROI|fill=-2.474% CI [-7.15%, +3.01%].
  - cliff_prompt_821_90|bid1c: n=1,108, fills=691, fill%=+62.365%, E[y|fill]-E[y|all]=+0.0062 CI [-0.0127, +0.0243], maker ROI|fill=+0.389% CI [-1.89%, +2.56%].
  - ultra_gt90|bid: n=1,389, fills=90, fill%=+6.479%, E[y|fill]-E[y|all]=+0.0046 CI [-0.0322, +0.0531], maker ROI|fill=+1.498% CI [-2.41%, +5.95%].
  - ultra_gt90|bid1c: n=1,389, fills=693, fill%=+49.892%, E[y|fill]-E[y|all]=-0.0023 CI [-0.0216, +0.0126], maker ROI|fill=-0.399% CI [-2.29%, +1.08%].
  - 65_80|bid: n=1,474, fills=265, fill%=+17.978%, E[y|fill]-E[y|all]=-0.0095 CI [-0.0494, +0.0268], maker ROI|fill=+0.439% CI [-4.78%, +5.42%].
  - 65_80|bid1c: n=1,474, fills=1,100, fill%=+74.627%, E[y|fill]-E[y|all]=-0.0041 CI [-0.0292, +0.0180], maker ROI|fill=+1.536% CI [-2.03%, +4.95%].

## Verdict reasoning

- EDGE gate requires: realized ROI date-CI>0 AND BH q≤0.05 across the full 247-test grid AND (vs R0) XRES-033 pass, with n_days≥14. Edge hits: [].
- Caveat: R4 drag <= R0 drag is partly tautological (R4 picks the minimum-drag mechanism, including R0 itself, on identical legs). The non-tautological evidence is the R1 same-leg paired diff (positive CI at all M, XRES-033 fail) and the closed-form frontier; R2/R3 realized diffs vs R0 are mostly CI-inclusive of 0 (except M50x).
- R4 mean friction drag vs R0 by M: [{"M": 2, "drag_R4": 0.05594269173079248, "drag_R0": 0.12350685960831424, "drag_diff": -0.06756416787752176}, {"M": 4, "drag_R4": 0.08372893228191328, "drag_R0": 0.1696483719625111, "drag_diff": -0.08591943968059781}, {"M": 10, "drag_R4": 0.1385241865414289, "drag_R0": 0.20066715721889994, "drag_diff": -0.06214297067747104}, {"M": 25, "drag_R4": 0.20499728982401239, "drag_R0": 0.41631143588129205, "drag_diff": -0.21131414605727966}, {"M": 50, "drag_R4": 0.25592644114579, "drag_R0": 0.7815830230367804, "drag_diff": -0.5256565818909904}] → friction-only win = True. Lower drag on negative-EV legs still loses money more slowly; it is not an edge.
- No `translated_main_fair` rows used. No SQLite opened. No bets/APIs/secrets. All artifacts under `research/freebuff_runs/`.

## Limitations
- Single Dec-2026 F3 season (test_seasons 2026-27 only); no historical walk-forward refit - router is a-priori deterministic, split-half is stability only.
- RFQ cuts for K<=5 sub-25x tickets use SLQ-055 H29 prior scaled by FBQ-506 TOD ratio; absolute FBQ-506 medians (1.54/1.61) reflect 30+ leg combos and are sensitivity only. Live RFQ quotes at target multipliers are not observed.
- R2 cross-day and R3 hybrid tickets use distinct leg sets by construction; R0/R1/R4 are same-leg matched. Cross-arch realized diffs for R2/R3 are unpaired.
- Synthetic +pp stress shifts de-vigged market fair (mid-based), independence across distinct-gid legs assumed.
- Ticket legs sampled uniform-random within +-0.10 of per-leg p_star (distinct gid/ticker); prod_ask disperses around 1/M per cell (mean/median reported). Legs are reused across tickets within dates - date-cluster bootstrap accounts for date-level dependence but effective leg-n is smaller than ticket-n.
- Compounding uses first ticket per date and 10% stakes; overlapping rollover capital lock is second-order at that size and not modelled.
- Shadow maker panel has 10 ET dates (<14): flagged TOO SHORT; diagnostic only.

*Research only — read-only inputs, no orders placed.*
