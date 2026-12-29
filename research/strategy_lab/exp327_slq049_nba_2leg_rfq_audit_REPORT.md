# Exp 327 / SLQ-049 — Forensic Audit of FBQ-435 F3 NBA 2-Leg Real-Ask Combo EDGE (all_2plus)

**Verdict:** **KILLED — PHANTOM EDGE (SUB-1.00 RFQ CUT ARTIFACT); ZERO LIVE TAKER EDGE** (EDGE=False, 0/26 realistic F3 cells pass; **Confidence: High**).

## Strongest Counterargument (Tested Head-On & Confirmed)
100% of FBQ-435's +16.21% F3 NBA all_2plus EDGE is a data/simulation artifact caused by 23/215 (10.7%) sub-1.00 historical RFQ cut draws (min cut=0.1318) in real_kalshi_combos.jsonl. FBQ-435 applied all 215 cuts to every 2-leg pair and selectively accepted only EV>0 draws (mean accepted cut=0.823). The instant impossible cut<1.00 draws are excluded, F3 NBA 2-leg RFQ ROI collapses from +16.10% to -6.29% (exact 2-leg cut=0.999: -4.39%). Underlying F3 NBA 80c+ singles bleed -2.68% ALL / -1.96% EV>0 after cent-rounded fees, and 2-stage ET-wave rollover bleeds -6.32% ALL / -8.01% EV>0.

## 1. Exact Reproduction of FBQ-435 & Forensic Dissection of all_2plus
- **F3 NBA Panel:** 8,548 finalized 80c+ real-ask legs (spread<=0.05, ask_valid, pregame), 416 games, 16 ET dates (2026-12-03..2026-12-23, n_excl_nov28_29=0), 68,812 same-game distinct-player 2-leg pairs.
- **Reproduction Check:** Independence all_2plus ROI = **+16.10%** vs FBQ-435 reported **+16.21%** (abs diff = 0.11 pp <= 0.50 pp target).
- **Root Cause of Phantom EDGE:** data/real_kalshi_combos.jsonl contains **23/215 (10.7%)** pregame rows with **cut < 1.00** (min=0.1318, median=0.9548, n_legs dist={'2': 1, '8': 1, '10': 1, '11': 1, '17': 1, '18': 1, '19': 1, '21': 1, '22': 3, '26': 1, '27': 1, '33': 1, '39': 1, '40': 1, '43': 1, '47': 2, '48': 2, '51': 1, '53': 1}). FBQ-435 selectively accepted EV>0 draws (accept_rate=4.01%, mean accepted cut=0.8227).
- **Removing cut < 1.00 Kills Edge Instantly:** Restricted to cut >= 1.00 (n=192 cuts, median=1.6806), F3 NBA 2-leg ROI collapses from **+16.10%** to **-6.29%** (CI_date [-11.73%, -0.85%], BH q=0.0378).

## 2. Full Multi-Architecture & RFQ-Cut Shootout Table (N_cells = 40, BH & Holm Adjusted)

| Cell | n (pairs/legs) | Days | Accept% | ROI | 95% CI (Game) | 95% CI (Date) | BH q | Holm p | Flag |
|---|---:|---:|---:|---:|---|---|---:|---:|---|
| F3|CutA_all2plus_raw_EVgt0 | 68,812 | 16 | 4.0% | +16.10% | [+13.92%, +18.34%] | [+11.68%, +20.00%] | 0.0016 | 0.0340 | OK |
| F3|CutA_all2plus_raw_ALL | 68,812 | 16 | 30.8% | -9.01% | [-10.51%, -7.49%] | [-11.34%, -6.79%] | 0.0016 | 0.0340 | OK |
| F3|CutA_all2plus_ge1.0_EVgt0 | 4,983 | 16 | 0.3% | -6.29% | [-10.94%, -1.51%] | [-11.73%, -0.85%] | 0.0378 | 0.3118 | OK |
| F3|CutA_all2plus_ge1.0_ALL | 68,812 | 16 | 22.5% | -15.38% | [-16.89%, -13.95%] | [-17.60%, -13.29%] | 0.0016 | 0.0340 | OK |
| F3|CutB_exact2leg_EVgt0 | 5,251 | 16 | 7.6% | -4.39% | [-8.14%, -0.74%] | [-9.74%, +0.91%] | 0.1195 | 0.6117 | OK |
| F3|CutB_exact2leg_ALL | 68,812 | 16 | 100.0% | -4.61% | [-6.14%, -3.13%] | [-6.63%, -2.67%] | 0.0016 | 0.0340 | OK |
| F3|CutB_sub5x_EVgt0 | 29,963 | 16 | 13.9% | +0.50% | [-2.03%, +3.11%] | [-3.95%, +4.64%] | 0.7796 | 0.8696 | OK |
| F3|CutB_sub25x_EVgt0 | 42,858 | 16 | 9.0% | +1.93% | [-0.49%, +4.25%] | [-2.42%, +6.00%] | 0.3790 | 0.8696 | OK |
| F3|CutB_SLQ028_med1.0854_EVgt0 | 485 | 16 | 0.7% | -6.05% | [-14.68%, +2.02%] | [-13.59%, +2.62%] | 0.2105 | 0.8696 | OK |
| F3|CutB_SLQ028_med1.0854_ALL | 66,721 | 16 | 97.0% | -11.65% | [-13.07%, -10.21%] | [-13.81%, -9.63%] | 0.0016 | 0.0340 | OK |
| F3|CutC_H29_floored1.0854_EVgt0 | 485 | 16 | 0.7% | -6.05% | [-14.13%, +1.86%] | [-13.11%, +2.89%] | 0.1971 | 0.8696 | OK |
| F3|CutC_H29_floored1.0854_ALL | 66,721 | 16 | 97.0% | -11.65% | [-13.07%, -10.26%] | [-13.71%, -9.84%] | 0.0016 | 0.0340 | OK |
| F3|CutD_FBQ453_samePlayerCrossStat_cut1.446_ALL | 975 | 16 | 4.6% | -35.74% | [-39.04%, -32.33%] | [-39.58%, -30.97%] | 0.0016 | 0.0340 | OK |
| F3|CutD_samePlayerCrossStat_cut1.0854_ALL | 20,578 | 16 | 97.1% | -11.43% | [-12.74%, -10.27%] | [-13.58%, -9.19%] | 0.0016 | 0.0340 | OK |
| F3|Arch2_Singles_ALL | 8,420 | 16 | 100.0% | -2.68% | [-3.49%, -1.90%] | [-3.89%, -1.62%] | 0.0016 | 0.0340 | OK |
| F3|Arch2_Singles_EVgt0 | 1,159 | 16 | 100.0% | -1.96% | [-4.18%, +0.18%] | [-5.87%, +1.42%] | 0.2899 | 0.8696 | OK |
| F3|Arch2_Singles_YES_ALL | 2,745 | 16 | 100.0% | -2.03% | [-3.34%, -0.71%] | [-3.38%, -0.30%] | 0.0367 | 0.3118 | OK |
| F3|Arch2_Singles_NO_ALL | 5,675 | 16 | 100.0% | -2.99% | [-3.92%, -2.06%] | [-4.34%, -1.81%] | 0.0016 | 0.0340 | OK |
| F3|Arch3_2StageRollover_ALL | 50,785 | 13 | 100.0% | -6.32% | [-7.35%, -5.36%] | [-8.43%, -3.79%] | 0.0016 | 0.0340 | TOO SHORT |
| F3|Arch3_2StageRollover_EVgt0 | 1,127 | 13 | 100.0% | -8.01% | [-12.38%, -3.70%] | [-15.47%, -0.33%] | 0.0485 | 0.3118 | TOO SHORT |
| F3|Arch4_RFQ_Floor85_ge1.0_EVgt0 | 4,983 | 16 | 1.9% | -6.25% | [-10.66%, -1.64%] | [-11.78%, -0.69%] | 0.0378 | 0.3118 | OK |
| F3|Arch4_RFQ_Floor85_ge1.0_ALL | 68,812 | 16 | 95.5% | -10.63% | [-12.08%, -9.19%] | [-12.72%, -8.76%] | 0.0016 | 0.0340 | OK |
| F3|Arch4_RFQ_Floor90_ge1.0_EVgt0 | 4,983 | 16 | 2.3% | -6.17% | [-10.71%, -1.80%] | [-11.66%, -0.84%] | 0.0355 | 0.3118 | OK |
| F3|Arch4_RFQ_Floor90_ge1.0_ALL | 68,812 | 16 | 97.6% | -9.61% | [-11.08%, -8.21%] | [-11.70%, -7.68%] | 0.0016 | 0.0340 | OK |
| F3|Arch4_RFQ_Floor92_ge1.0_EVgt0 | 4,983 | 16 | 3.0% | -6.04% | [-10.41%, -1.63%] | [-11.58%, -0.75%] | 0.0367 | 0.3118 | OK |
| F3|Arch4_RFQ_Floor92_ge1.0_ALL | 68,812 | 16 | 98.9% | -8.36% | [-9.74%, -6.98%] | [-10.42%, -6.53%] | 0.0016 | 0.0340 | OK |
| F3|Arch4_RFQ_Floor95_ge1.0_EVgt0 | 4,983 | 16 | 4.4% | -5.90% | [-10.21%, -1.76%] | [-11.17%, -0.75%] | 0.0355 | 0.3118 | OK |
| F3|Arch4_RFQ_Floor95_ge1.0_ALL | 68,812 | 16 | 99.7% | -6.77% | [-8.17%, -5.34%] | [-8.84%, -4.84%] | 0.0016 | 0.0340 | OK |
| F1_2024-25|Arch2_Singles_ALL | 50,508 | 162 | 100.0% | -9.78% | [-9.79%, -9.77%] | [-9.79%, -9.77%] | 0.0016 | 0.0340 | OK |
| F1_2024-25|Arch2_Singles_EVgt0 | 0 | 0 | 100.0% | N/A | N/A | N/A | N/A | N/A | OK |
| F1_2024-25|Arch1_RFQ_Sub25xCut1.085_EVgt0 | 0 | 162 | 0.0% | N/A | N/A | N/A | N/A | N/A | OK |
| F1_2024-25|Arch1_RFQ_Sub25xCut1.085_ALL | 17,560 | 162 | 100.0% | -23.45% | [-25.33%, -21.53%] | [-25.38%, -21.36%] | 0.0016 | 0.0340 | OK |
| F1_2024-25|Arch3_2StageRollover_ALL | 17,559 | 162 | 100.0% | -17.92% | [-20.07%, -15.76%] | [-20.08%, -15.70%] | 0.0016 | 0.0340 | OK |
| F1_2024-25|Arch3_2StageRollover_EVgt0 | 0 | 0 | 100.0% | N/A | N/A | N/A | N/A | N/A | OK |
| F2_2025-26|Arch2_Singles_ALL | 47,950 | 161 | 100.0% | -9.77% | [-9.77%, -9.76%] | [-9.78%, -9.76%] | 0.0016 | 0.0340 | OK |
| F2_2025-26|Arch2_Singles_EVgt0 | 0 | 0 | 100.0% | N/A | N/A | N/A | N/A | N/A | OK |
| F2_2025-26|Arch1_RFQ_Sub25xCut1.085_EVgt0 | 0 | 161 | 0.0% | N/A | N/A | N/A | N/A | N/A | OK |
| F2_2025-26|Arch1_RFQ_Sub25xCut1.085_ALL | 17,384 | 161 | 100.0% | -25.47% | [-27.25%, -23.64%] | [-27.43%, -23.58%] | 0.0016 | 0.0340 | OK |
| F2_2025-26|Arch3_2StageRollover_ALL | 17,384 | 161 | 100.0% | -20.44% | [-22.42%, -18.46%] | [-22.58%, -18.27%] | 0.0016 | 0.0340 | OK |
| F2_2025-26|Arch3_2StageRollover_EVgt0 | 0 | 0 | 100.0% | N/A | N/A | N/A | N/A | N/A | OK |

## 3. Exact Break-Even cut* by Pair Class vs Empirical Cuts

| Pair Class | n | Days | Hit Rate | Mean q_real | ROI @ cut=1.00 | ROI @ cut=1.0854 | Break-Even cut* |
|---|---:|---:|---:|---:|---:|---:|---:|
| F3_SameGame_DiffPlayer_ALL | 68,812 | 16 | 76.96% | 0.7904 | -4.69% | -11.59% | **0.9501** |
| F3_SameGame_YES-YES | 7,175 | 16 | 75.34% | 0.7683 | -4.21% | -11.20% | **0.9553** |
| F3_SameGame_NO-NO | 32,079 | 16 | 77.55% | 0.8013 | -5.18% | -12.01% | **0.9445** |
| F3_SameGame_MIXED | 29,558 | 16 | 76.73% | 0.7838 | -4.25% | -11.21% | **0.9547** |
| F3_SameGame_EVgt0_at_cut1 | 5,133 | 16 | 73.80% | 0.7532 | -4.44% | -11.43% | **0.9533** |
| F3_SamePlayer_CrossStat_ALL | 21,190 | 16 | 77.07% | 0.7898 | -4.49% | -11.41% | **0.9521** |
| F3_CrossGame_ET_Waves_ALL | 52,000 | 13 | 75.81% | 0.7889 | -5.96% | -12.78% | **0.9366** |

## 4. ET Tip-Wave Coverage, LODO Stability & Discrete $1 Compounding (B=2,000 CBB)
- **ET Tip-Wave Coverage (F3):** 13/16 ET dates (81.2%) had both Wave 1 (<20:30 ET) and Wave 2 (>=20:30 ET) NBA games (52,000 wave pairs).
- **LODO Stability:** CutA_raw=+14.99%..+17.45%; CutA_ge1.0=-7.66%..-4.75%; Arch2_Singles_ALL=-3.02%..-2.30%.

| B0 | Arch 1 (RFQ cut=1.0854) Final [95% CBB CI] | Arch 2 (Singles) Final [95% CBB CI] | Arch 3 (2-Stage Rollover) Final [95% CBB CI] | Arch 4 (RFQ Floor 92%) Final [95% CBB CI] |
|---:|---|---|---|---|
| $10 | $8.48 [$4.26, $16.89] | $11.09 [$7.98, $14.12] | $11.04 [$5.99, $18.86] | $8.81 [$4.43, $18.92] |
| $25 | $19.27 [$8.51, $45.03] | $28.27 [$20.79, $38.11] | $25.25 [$12.92, $52.85] | $22.59 [$8.83, $50.61] |
| $50 | $40.54 [$15.00, $91.89] | $55.40 [$39.80, $78.19] | $52.57 [$24.89, $108.88] | $44.99 [$16.16, $103.19] |
| $100 | $80.72 [$27.93, $185.16] | $111.07 [$78.55, $158.95] | $106.51 [$48.29, $223.59] | $88.45 [$29.96, $208.77] |
