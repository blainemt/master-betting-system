# CoS-094 — OOS hit-rate and tail-risk audit of low-count Poisson NO props (Dec 25, 2026)

Paper only. 0 live wiring. Prereg committed before scoring (`PREREG.md`, sha256 `d5964d2c2d411c48a69f7388c23cfc0cdc51f565d736ec5603afe6560bae8bf7`).

## Counterarguments first

1. **Low-count NO props do not show a general negative calibration bias versus the ask on legs we actually placed.** Dataset A, unique contracts, NO, ask >= 0.85: low-count pooled hit 0.9106 vs mean ask 0.9041 (**+0.66pp**, ET-date clustered 95% [-0.66, +1.76], n=1,365 unique, 24 dates). High-count anchor NO pooled: hit 0.9179 vs ask 0.9116 (**+0.63pp**, [-1.03, +2.09], n=1,316). Difference low-count minus anchor: **+0.02pp** [-1.84, +1.91]. At ask >= 0.90: low-count -0.16pp [-1.51, +1.04] vs anchor +0.54pp; difference -0.69pp [-2.58, +0.73]. Confidence that low-count NO as a group is not worse calibrated than anchor NO on placed legs: **MODERATE** (placed legs are a selected sample).
2. **On the full forward board (Dataset B), low-count NO is slightly below the ask, but no worse than anchors, and it matches the mid.** B only contains KXNBA3PT and KXNHLPTS among low-count series (no steals, blocks, TDs, goals, assists). Ask >= 0.85: low-count hit - ask **-1.21pp** [-2.45, +0.21], hit - mid +0.16pp; anchor NO **-1.83pp** [-2.72, -1.09], hit - mid -0.39pp. Difference +0.62pp [-0.70, +2.16]. Ask >= 0.90: low-count -1.67pp [-2.99, -0.22] vs ask, -0.04pp vs mid; anchor -2.02pp vs ask. The board-wide shortfall versus the ask is the ask being above the mid (spread), not something specific to low-count stats. Confidence: **MODERATE**.
3. **The pain is stacking, repetition, and exact-line jumps, not a mispriced steal market.** A 90c leg misses about 9-10% of the time even when perfectly calibrated. In >=8-leg tickets, 503 of 510 tickets have at least one missed leg. Low-count NO legs are 4,306 of 16,647 leg instances (25.9%) and 571 of 2,817 missed-leg instances (20.3%) in those tickets, so they are not over-represented among misses. What makes them hurt: (a) the same contract is reused across tickets, so one event kills several tickets (Derrick Jones Jr. 3+ steals NO was on 3 tickets and was the only miss on all 3; NHL points NO repeated missed contracts account for 183 ticket-leg kills); (b) misses land exactly on the line: steals 5/5, NHL assists 10/10, NHL goals 13/13, NBA 3PM 29/37 (78.4%), NHL points 30/42 (71.4%), versus NBA points 10/42 (23.8%). One extra steal, goal, or assist flips a ~90c NO to 0. Confidence: **HIGH** on the exact-line share where expiration values are numeric; **MODERATE** on the stacking interpretation.
4. **Steals specifically: no evidence of overpricing, and not enough data to certify.** KXNBASTL NO ask >= 0.85: 59 unique, 4 ET dates, hit 0.9153 vs ask 0.9042 (+1.11pp, clustered [-10.11, +3.10]). 50 of 68 unique settled steal NO contracts come from one ticket on Dec 16 (D16_NOSTLBLK). Quarantine below is fail-closed on sample size, not a finding that steals NO are overpriced. Confidence: **HIGH** that the sample is too thin; **LOW** on any steal-specific bias.
5. **Series that do look worse than their ask (point estimates, none significant):** NHL assists NO >= 0.85 hit 0.8507 vs ask 0.9178 (**-6.70pp**, [-20.06, +1.09], 5 dates); NFL TD NO >= 0.85 hit 0.8553 vs ask 0.8890 (**-3.37pp**, [-7.84, +2.48], 4 dates); NBA stocks NO 6/8 hit (1 date). Confidence these are real biases: **LOW**.
6. **Dataset A is selected** (legs chosen for tickets), and the cash-out tickets had no leg_grades row, so their legs and prices come from the placement rows and outcomes from public Kalshi results plus the Results & Grading final regrade. 1 leg remains unresolved (a PRA protected YES leg, irrelevant here). 119 void (scalar) instances are excluded.

## Incident context (commits 564116669, abe6322ad)

`564116669` logs Blaine's 10:19 PM PT cash-out directive (CoS-093) and opens **CoS-094: Volatile Low-Count Prop Quarantine** — Model Researcher audits low-count Poisson NO props (steals, blocks, TDs) in high-leg anchor pools; Slate Planner and Bet Placer add stricter caps plus the rule never to repeat a volatile low-count prop across tickets. Results & Grading `abe6322ad`: DEN 116, GS 108. The three cashed-out tickets finished 44/45, 44/45, 49/50, each missing only **Derrick Jones Jr. 3+ steals NO** (`KXNBASTL-26DEC25DENGSW-DENDJONES5-3`), side ask 0.90, bid 0.87, 3 steals, exactly on the line. On D25W4_45 and D25W4_45_PROT `model_p` 0.90 = ask with `has_model` false; on D25W5_90PLUS `model_p` null. Rebuilt data reproduces this: all three tickets have exactly 1 miss, that leg.

## Data and method

- **Dataset A:** `data/real_kalshi_combos.jsonl`, 531 combo tickets, 16,743 leg instances. Latest `leg_grades` row per ticket (506 tickets). 23 Dec 25 tickets without leg_grades: legs from placement rows. 2 tickets without local legs: legs from public Kalshi combo market. Outcomes missing locally (362 legs) resolved from public Kalshi market results (read-only GET). Cross-check against later `missed_legs_final_regrade` rows: 0 mismatches. Unique NO contracts settled: 5,105. Outcome conflicts within a contract: 0.
- **Dataset B:** `research/forward_tracker/log.jsonl` (214,944 rows, all pre-tip by logged_at and model_generated < tip) joined to `results.jsonl`. Last pre-tip snapshot per (ticker, side). Series present: KXNBA3PT, KXNBAPTS, KXNBAREB, KXNBAAST, KXNHLPTS, plus NCAAB. No steals/blocks/TD/goals/assists.
- Absent on disk: KXNHLSOG, KXNFLANYTD, KXNFL2TD, KXNHLATGS. TD legs are `KXNFLTD` (anytime TD). Protected (*PROT) variants of low-count stats appear only on YES.
- ET slate date from the ticker date code; game = ticker event code. Unique contract = (market_ticker, side); price = median side ask across instances. Bands [0.80,0.85), [0.85,0.90), [0.90,0.95), [0.95,0.99].
- Fee: per contract `ceil(7*ask*(1-ask))/100`. Taker ROI = mean((hit - ask - fee)/(ask + fee)). Bootstrap: B=2000, ET-date clusters, seed 94.
- `p_cal` is sparse on low-count legs and often a market fallback; `mean_p_cal` uses recorded `p_cal` only. No `translated_main_fair` rows used.

## Dataset A — low-count NO by series and ask band

| series | band | n_unique | n_inst | dates | games | mean_ask | mean_mid | mean_p_cal | hit | hit−ask [cluster 95%] | hit−mid | hit−p_cal | Wilson lo | cluster lo | taker ROI [cluster 95%] |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXNBASTL | 0.80-0.85 | 0 | | | | | | | | | | | | | |
| KXNBASTL | 0.85-0.90 | 20 | 32 | 4 | 11 | 0.8808 | 0.8694 | 0.8700 | 0.9000 | +0.0192 [-0.1213, +0.1300] | 0.0718 | 0.1300 | 0.6990 | 0.7500 | +0.0098 [-0.1523, +0.1366] |
| KXNBASTL | 0.90-0.95 | 39 | 48 | 4 | 16 | 0.9162 | 0.9022 | 0.9000 | 0.9231 | +0.0069 [-0.2040, +0.0800] | 0.0188 | -0.4000 | 0.7968 | 0.7000 | -0.0028 [-0.2355, +0.0754] |
| KXNBASTL | 0.95-0.99 | 0 | | | | | | | | | | | | | |
| KXNBASTL | >=0.85 | 59 | 80 | 4 | 17 | 0.9042 | 0.8921 | 0.8820 | 0.9153 | +0.0111 [-0.1011, +0.0310] | 0.0352 | -0.0820 | 0.8165 | 0.7857 | +0.0015 [-0.1301, +0.0305] |
| KXNBASTL | >=0.90 | 39 | 48 | 4 | 16 | 0.9162 | 0.9022 | 0.9000 | 0.9231 | +0.0069 [-0.2040, +0.0800] | 0.0188 | -0.4000 | 0.7968 | 0.7000 | -0.0028 [-0.2379, +0.0754] |
| KXNBABLK | 0.80-0.85 | 0 | | | | | | | | | | | | | |
| KXNBABLK | 0.85-0.90 | 5 | 5 | 1 | 4 | 0.8820 | 0.8700 | — | 1.0000 | +0.1180 [—, —] | 0.1300 | — | 0.5655 | — | +0.1212 [—, —] |
| KXNBABLK | 0.90-0.95 | 10 | 10 | 1 | 7 | 0.9180 | 0.9040 | — | 1.0000 | +0.0820 [—, —] | 0.0960 | — | 0.7225 | — | +0.0777 [—, —] |
| KXNBABLK | 0.95-0.99 | 0 | | | | | | | | | | | | | |
| KXNBABLK | >=0.85 | 15 | 15 | 1 | 9 | 0.9060 | 0.8927 | — | 1.0000 | +0.0940 [—, —] | 0.1073 | — | 0.7961 | — | +0.0922 [—, —] |
| KXNBABLK | >=0.90 | 10 | 10 | 1 | 7 | 0.9180 | 0.9040 | — | 1.0000 | +0.0820 [—, —] | 0.0960 | — | 0.7225 | — | +0.0777 [—, —] |
| KXNBASTOCK | 0.80-0.85 | 0 | | | | | | | | | | | | | |
| KXNBASTOCK | 0.85-0.90 | 1 | 1 | 1 | 1 | 0.8800 | 0.8550 | — | 0.0000 | -0.8800 [—, —] | -0.8550 | — | 0.0000 | — | -1.0000 [—, —] |
| KXNBASTOCK | 0.90-0.95 | 7 | 7 | 1 | 4 | 0.9157 | 0.8850 | — | 0.8571 | -0.0586 [—, —] | -0.0279 | — | 0.4869 | — | -0.0764 [—, —] |
| KXNBASTOCK | 0.95-0.99 | 0 | | | | | | | | | | | | | |
| KXNBASTOCK | >=0.85 | 8 | 8 | 1 | 5 | 0.9112 | 0.8813 | — | 0.7500 | -0.1613 [—, —] | -0.1313 | — | 0.4093 | — | -0.1918 [—, —] |
| KXNBASTOCK | >=0.90 | 7 | 7 | 1 | 4 | 0.9157 | 0.8850 | — | 0.8571 | -0.0586 [—, —] | -0.0279 | — | 0.4869 | — | -0.0764 [—, —] |
| KXNBA3PT | 0.80-0.85 | 28 | 40 | 12 | 25 | 0.8273 | 0.8182 | 0.8415 | 0.8929 | +0.0655 [-0.0600, +0.1713] | 0.0865 | 0.0918 | 0.7280 | 0.7666 | +0.0618 [-0.0790, +0.1853] |
| KXNBA3PT | 0.85-0.90 | 145 | 239 | 15 | 66 | 0.8727 | 0.8642 | 0.8562 | 0.9241 | +0.0514 [+0.0196, +0.0779] | 0.0650 | 0.0723 | 0.8693 | 0.8921 | +0.0470 [+0.0103, +0.0769] |
| KXNBA3PT | 0.90-0.95 | 228 | 367 | 15 | 90 | 0.9206 | 0.9108 | 0.8780 | 0.9035 | -0.0171 [-0.0424, +0.0090] | -0.0096 | 0.0358 | 0.8582 | 0.8776 | -0.0293 [-0.0581, -0.0022] |
| KXNBA3PT | 0.95-0.99 | 87 | 110 | 12 | 42 | 0.9683 | 0.9574 | 0.9547 | 0.9540 | -0.0143 [-0.0866, +0.0175] | 0.0034 | -0.0316 | 0.8877 | 0.8571 | -0.0248 [-0.1134, +0.0075] |
| KXNBA3PT | >=0.85 | 460 | 716 | 17 | 101 | 0.9145 | 0.9007 | 0.8741 | 0.9196 | +0.0050 [-0.0131, +0.0223] | 0.0193 | 0.0461 | 0.8911 | 0.9006 | -0.0044 [-0.0244, +0.0139] |
| KXNBA3PT | >=0.90 | 315 | 477 | 16 | 96 | 0.9338 | 0.9214 | 0.8857 | 0.9175 | -0.0163 [-0.0372, +0.0023] | -0.0066 | 0.0290 | 0.8818 | 0.8958 | -0.0281 [-0.0482, -0.0098] |
| KXNFLTD | 0.80-0.85 | 38 | 40 | 3 | 17 | 0.8242 | 0.8250 | — | 0.7895 | -0.0347 [-0.0508, +0.1700] | 0.1750 | — | 0.6365 | 0.7692 | -0.0581 [-0.0785, +0.1905] |
| KXNFLTD | 0.85-0.90 | 46 | 58 | 4 | 16 | 0.8662 | 0.8666 | 0.8733 | 0.8261 | -0.0401 [-0.0871, +0.0417] | 0.0425 | 0.1267 | 0.6928 | 0.7746 | -0.0578 [-0.1121, +0.0361] |
| KXNFLTD | 0.90-0.95 | 25 | 39 | 3 | 5 | 0.9188 | 0.9120 | 0.9100 | 0.8800 | -0.0388 [-0.0867, +0.0850] | -0.0120 | 0.0900 | 0.7004 | 0.8333 | -0.0517 [-0.1075, +0.0811] |
| KXNFLTD | 0.95-0.99 | 5 | 5 | 2 | 3 | 0.9500 | 0.9450 | — | 1.0000 | +0.0500 [+0.0500, +0.0500] | 0.0550 | — | 0.5655 | 1.0000 | +0.0417 [+0.0417, +0.0417] |
| KXNFLTD | >=0.85 | 76 | 102 | 4 | 16 | 0.8890 | 0.8953 | 0.8880 | 0.8553 | -0.0337 [-0.0784, +0.0248] | 0.0214 | 0.1120 | 0.7591 | 0.7875 | -0.0492 [-0.1025, +0.0176] |
| KXNFLTD | >=0.90 | 30 | 44 | 3 | 5 | 0.9240 | 0.9196 | 0.9100 | 0.9000 | -0.0240 [-0.0411, +0.0850] | 0.0035 | 0.0900 | 0.7438 | 0.8824 | -0.0361 [-0.0578, +0.0811] |
| KXNFLREC | 0.80-0.85 | 6 | 7 | 2 | 4 | 0.8133 | 0.7942 | — | 0.8333 | +0.0200 [-0.0600, +0.1800] | 0.0392 | — | 0.4365 | 0.7500 | +0.0042 [-0.0926, +0.1980] |
| KXNFLREC | 0.85-0.90 | 10 | 25 | 2 | 3 | 0.8740 | 0.8588 | 0.8821 | 0.8000 | -0.0740 [-0.1225, -0.0417] | -0.0587 | -0.0821 | 0.4902 | 0.7500 | -0.0970 [-0.1506, -0.0613] |
| KXNFLREC | 0.90-0.95 | 18 | 28 | 3 | 3 | 0.9217 | 0.9111 | 0.9134 | 1.0000 | +0.0783 [+0.0700, +0.0917] | 0.0889 | 0.0866 | 0.8241 | 1.0000 | +0.0736 [+0.0639, +0.0891] |
| KXNFLREC | 0.95-0.99 | 3 | 7 | 2 | 2 | 0.9533 | 0.9383 | 0.9636 | 1.0000 | +0.0467 [+0.0450, +0.0500] | 0.0617 | 0.0364 | 0.4385 | 1.0000 | +0.0381 [+0.0363, +0.0417] |
| KXNFLREC | >=0.85 | 31 | 60 | 3 | 4 | 0.9094 | 0.8969 | 0.9091 | 0.9355 | +0.0261 [+0.0206, +0.0900] | 0.0386 | 0.0140 | 0.7928 | 0.9286 | +0.0151 [+0.0089, +0.0870] |
| KXNFLREC | >=0.90 | 21 | 35 | 3 | 3 | 0.9262 | 0.9150 | 0.9260 | 1.0000 | +0.0738 [+0.0683, +0.0900] | 0.0850 | 0.0740 | 0.8454 | 1.0000 | +0.0685 [+0.0621, +0.0870] |
| KXNFLPASSTDS | 0.80-0.85 | 0 | | | | | | | | | | | | | |
| KXNFLPASSTDS | 0.85-0.90 | 1 | 2 | 1 | 1 | 0.8600 | 0.8550 | 0.8600 | 1.0000 | +0.1400 [—, —] | 0.1450 | 0.1400 | 0.2065 | — | +0.1494 [—, —] |
| KXNFLPASSTDS | 0.90-0.95 | 0 | | | | | | | | | | | | | |
| KXNFLPASSTDS | 0.95-0.99 | 0 | | | | | | | | | | | | | |
| KXNFLPASSTDS | >=0.85 | 1 | 2 | 1 | 1 | 0.8600 | 0.8550 | 0.8600 | 1.0000 | +0.1400 [—, —] | 0.1450 | 0.1400 | 0.2065 | — | +0.1494 [—, —] |
| KXNFLPASSTDS | >=0.90 | 0 | | | | | | | | | | | | | |
| KXNFLPASSINT | 0.80-0.85 | 0 | | | | | | | | | | | | | |
| KXNFLPASSINT | 0.85-0.90 | 0 | | | | | | | | | | | | | |
| KXNFLPASSINT | 0.90-0.95 | 0 | | | | | | | | | | | | | |
| KXNFLPASSINT | 0.95-0.99 | 0 | | | | | | | | | | | | | |
| KXNFLPASSINT | >=0.85 | 0 | | | | | | | | | | | | | |
| KXNFLPASSINT | >=0.90 | 0 | | | | | | | | | | | | | |
| KXNHLGOAL | 0.80-0.85 | 12 | 20 | 3 | 8 | 0.8267 | 0.8206 | — | 0.9167 | +0.0900 [+0.0487, +0.1900] | 0.0960 | — | 0.6461 | 0.8750 | +0.0914 [+0.0436, +0.2048] |
| KXNHLGOAL | 0.85-0.90 | 62 | 266 | 5 | 14 | 0.8720 | 0.8622 | — | 0.9194 | +0.0473 [-0.0900, +0.0768] | 0.0688 | — | 0.8247 | 0.7778 | +0.0410 [-0.1182, +0.0746] |
| KXNHLGOAL | 0.90-0.95 | 81 | 291 | 6 | 14 | 0.9228 | 0.9152 | — | 0.9259 | +0.0031 [-0.0357, +0.0565] | 0.0173 | — | 0.8477 | 0.8876 | -0.0070 [-0.0480, +0.0505] |
| KXNHLGOAL | 0.95-0.99 | 33 | 53 | 4 | 8 | 0.9561 | 0.9448 | — | 0.9394 | -0.0167 [-0.0678, +0.0447] | -0.0217 | — | 0.8039 | 0.8889 | -0.0276 [-0.0806, +0.0360] |
| KXNHLGOAL | >=0.85 | 176 | 610 | 6 | 17 | 0.9111 | 0.9006 | — | 0.9261 | +0.0150 [-0.0082, +0.0354] | 0.0298 | — | 0.8777 | 0.9087 | +0.0061 [-0.0238, +0.0284] |
| KXNHLGOAL | >=0.90 | 114 | 344 | 6 | 15 | 0.9324 | 0.9229 | — | 0.9298 | -0.0026 [-0.0280, +0.0338] | 0.0071 | — | 0.8676 | 0.9010 | -0.0129 [-0.0417, +0.0251] |
| KXNHLPTS | 0.80-0.85 | 162 | 332 | 11 | 74 | 0.8220 | 0.8142 | 0.8240 | 0.8519 | +0.0299 [-0.0639, +0.1002] | 0.0760 | 0.0839 | 0.7890 | 0.7595 | +0.0167 [-0.0903, +0.1023] |
| KXNHLPTS | 0.85-0.90 | 285 | 607 | 12 | 77 | 0.8726 | 0.8652 | 0.8497 | 0.8877 | +0.0151 [-0.0209, +0.0477] | -0.0134 | 0.0099 | 0.8458 | 0.8526 | +0.0063 [-0.0376, +0.0424] |
| KXNHLPTS | 0.90-0.95 | 170 | 297 | 11 | 50 | 0.9161 | 0.9069 | 0.9012 | 0.9412 | +0.0251 [+0.0037, +0.0552] | 0.0375 | 0.0731 | 0.8951 | 0.9200 | +0.0164 [-0.0084, +0.0500] |
| KXNHLPTS | 0.95-0.99 | 17 | 31 | 6 | 10 | 0.9553 | 0.9467 | 0.9349 | 1.0000 | +0.0447 [+0.0435, +0.0475] | 0.0533 | 0.0651 | 0.8157 | 1.0000 | +0.0360 [+0.0348, +0.0390] |
| KXNHLPTS | >=0.85 | 472 | 935 | 13 | 83 | 0.8912 | 0.8807 | 0.8638 | 0.9110 | +0.0198 [-0.0068, +0.0387] | 0.0050 | 0.0265 | 0.8819 | 0.8818 | +0.0110 [-0.0177, +0.0337] |
| KXNHLPTS | >=0.90 | 187 | 328 | 11 | 51 | 0.9197 | 0.9085 | 0.9029 | 0.9465 | +0.0269 [+0.0054, +0.0572] | 0.0381 | 0.0727 | 0.9044 | 0.9247 | +0.0181 [-0.0057, +0.0507] |
| KXNHLAST | 0.80-0.85 | 1 | 2 | 1 | 1 | 0.8300 | 0.7950 | — | 1.0000 | +0.1700 [—, —] | 0.2050 | — | 0.2065 | — | +0.1905 [—, —] |
| KXNHLAST | 0.85-0.90 | 14 | 42 | 4 | 9 | 0.8693 | 0.8561 | — | 0.7143 | -0.1550 [-0.8700, +0.0809] | -0.1418 | — | 0.4535 | 0.0000 | -0.1871 [-1.0000, +0.0816] |
| KXNHLAST | 0.90-0.95 | 47 | 168 | 4 | 10 | 0.9272 | 0.9142 | — | 0.9149 | -0.0123 [-0.0676, +0.0667] | -0.0168 | — | 0.8007 | 0.8525 | -0.0236 [-0.0831, +0.0602] |
| KXNHLAST | 0.95-0.99 | 6 | 17 | 2 | 2 | 0.9567 | 0.9100 | — | 0.6667 | -0.2900 [-0.3560, +0.0400] | 0.0900 | — | 0.3000 | 0.6000 | -0.3091 [-0.3771, +0.0309] |
| KXNHLAST | >=0.85 | 67 | 227 | 5 | 12 | 0.9178 | 0.8991 | — | 0.8507 | -0.0670 [-0.2006, +0.0109] | -0.0472 | — | 0.7466 | 0.7097 | -0.0833 [-0.2485, +0.0097] |
| KXNHLAST | >=0.90 | 53 | 185 | 4 | 11 | 0.9306 | 0.9141 | — | 0.8868 | -0.0438 [-0.0888, +0.0210] | -0.0141 | — | 0.7742 | 0.8485 | -0.0559 [-0.1007, +0.0127] |
## Dataset A — high-count anchor NO (comparators)

| series | band | n_unique | n_inst | dates | games | mean_ask | mean_mid | mean_p_cal | hit | hit−ask [cluster 95%] | hit−mid | hit−p_cal | Wilson lo | cluster lo | taker ROI [cluster 95%] |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXNBAPTS | 0.80-0.85 | 62 | 103 | 10 | 32 | 0.8226 | 0.8117 | 0.8411 | 0.8548 | +0.0323 [-0.0579, +0.1739] | 0.0358 | 0.1232 | 0.7466 | 0.7561 | +0.0201 [-0.0944, +0.1904] |
| KXNBAPTS | 0.85-0.90 | 169 | 226 | 20 | 86 | 0.8728 | 0.8616 | 0.8647 | 0.8580 | -0.0148 [-0.0580, +0.0168] | -0.0005 | -0.0092 | 0.7974 | 0.8101 | -0.0283 [-0.0808, +0.0064] |
| KXNBAPTS | 0.90-0.95 | 218 | 363 | 19 | 94 | 0.9222 | 0.9131 | 0.9007 | 0.9220 | -0.0002 [-0.0306, +0.0489] | -0.0031 | 0.0203 | 0.8787 | 0.8908 | -0.0111 [-0.0432, +0.0404] |
| KXNBAPTS | 0.95-0.99 | 29 | 46 | 8 | 17 | 0.9598 | 0.9521 | 0.9000 | 0.9655 | +0.0057 [-0.0374, +0.0429] | 0.0479 | 0.1000 | 0.8282 | 0.9200 | -0.0047 [-0.0480, +0.0345] |
| KXNBAPTS | >=0.85 | 416 | 635 | 20 | 118 | 0.9047 | 0.8942 | 0.8859 | 0.8990 | -0.0057 [-0.0328, +0.0214] | 0.0007 | 0.0102 | 0.8663 | 0.8731 | -0.0177 [-0.0451, +0.0090] |
| KXNBAPTS | >=0.90 | 247 | 409 | 20 | 98 | 0.9266 | 0.9167 | 0.9007 | 0.9271 | +0.0005 [-0.0241, +0.0421] | 0.0016 | 0.0237 | 0.8878 | 0.8997 | -0.0104 [-0.0381, +0.0340] |
| KXNBAREB | 0.80-0.85 | 45 | 67 | 14 | 31 | 0.8247 | 0.8103 | 0.8349 | 0.7111 | -0.1136 [-0.3111, +0.0393] | -0.0960 | -0.1920 | 0.5663 | 0.5263 | -0.1527 [-0.3767, +0.0222] |
| KXNBAREB | 0.85-0.90 | 143 | 270 | 18 | 82 | 0.8732 | 0.8618 | 0.8696 | 0.9091 | +0.0359 [-0.0116, +0.0750] | 0.0661 | 0.0558 | 0.8507 | 0.8607 | +0.0291 [-0.0244, +0.0749] |
| KXNBAREB | 0.90-0.95 | 183 | 295 | 17 | 87 | 0.9194 | 0.9106 | 0.8975 | 0.9508 | +0.0314 [+0.0016, +0.0519] | 0.0451 | 0.0733 | 0.9092 | 0.9213 | +0.0234 [-0.0103, +0.0452] |
| KXNBAREB | 0.95-0.99 | 40 | 63 | 12 | 31 | 0.9675 | 0.9560 | 0.9190 | 0.9750 | +0.0075 [-0.0461, +0.0400] | 0.0095 | 0.0255 | 0.8712 | 0.9167 | -0.0028 [-0.0572, +0.0310] |
| KXNBAREB | >=0.85 | 366 | 628 | 19 | 110 | 0.9066 | 0.8969 | 0.8896 | 0.9372 | +0.0306 [+0.0074, +0.0520] | 0.0494 | 0.0625 | 0.9075 | 0.9148 | +0.0227 [-0.0038, +0.0462] |
| KXNBAREB | >=0.90 | 223 | 358 | 18 | 96 | 0.9280 | 0.9177 | 0.9007 | 0.9552 | +0.0271 [+0.0057, +0.0473] | 0.0395 | 0.0662 | 0.9194 | 0.9333 | +0.0187 [-0.0045, +0.0387] |
| KXNBAAST | 0.80-0.85 | 31 | 40 | 14 | 25 | 0.8211 | 0.8115 | 0.8251 | 0.6452 | -0.1760 [-0.3091, +0.0184] | -0.2281 | -0.1584 | 0.4695 | 0.5000 | -0.2277 [-0.3854, -0.0076] |
| KXNBAAST | 0.85-0.90 | 83 | 140 | 14 | 51 | 0.8698 | 0.8601 | 0.8674 | 0.8795 | +0.0097 [-0.0847, +0.0820] | 0.0542 | 0.0576 | 0.7922 | 0.7812 | -0.0006 [-0.1083, +0.0795] |
| KXNBAAST | 0.90-0.95 | 148 | 235 | 17 | 80 | 0.9244 | 0.9155 | 0.9072 | 0.9054 | -0.0190 [-0.0550, +0.0111] | -0.0203 | -0.0220 | 0.8475 | 0.8692 | -0.0313 [-0.0715, +0.0008] |
| KXNBAAST | 0.95-0.99 | 79 | 104 | 9 | 35 | 0.9713 | 0.9621 | 0.9279 | 0.9747 | +0.0034 [-0.0099, +0.0444] | 0.0067 | -0.0188 | 0.9123 | 0.9655 | -0.0067 [-0.0203, +0.0359] |
| KXNBAAST | >=0.85 | 310 | 479 | 17 | 100 | 0.9217 | 0.9117 | 0.8950 | 0.9161 | -0.0056 [-0.0397, +0.0155] | 0.0088 | 0.0068 | 0.8799 | 0.8744 | -0.0168 [-0.0533, +0.0065] |
| KXNBAAST | >=0.90 | 227 | 339 | 17 | 88 | 0.9407 | 0.9331 | 0.9104 | 0.9295 | -0.0112 [-0.0401, +0.0073] | -0.0101 | -0.0215 | 0.8886 | 0.8901 | -0.0228 [-0.0550, -0.0027] |
| KXNBAPRA | 0.80-0.85 | 14 | 31 | 3 | 8 | 0.8257 | 0.8020 | 0.8395 | 1.0000 | +0.1743 [+0.1720, +0.1760] | 0.1980 | 0.1605 | 0.7847 | 1.0000 | +0.1896 [+0.1877, +0.1906] |
| KXNBAPRA | 0.85-0.90 | 17 | 27 | 4 | 12 | 0.8582 | 0.8317 | 0.8935 | 0.7647 | -0.0935 [-0.2242, +0.0188] | 0.0017 | 0.1065 | 0.5274 | 0.6316 | -0.1200 [-0.2718, +0.0093] |
| KXNBAPRA | 0.90-0.95 | 0 | | | | | | | | | | | | | |
| KXNBAPRA | 0.95-0.99 | 0 | | | | | | | | | | | | | |
| KXNBAPRA | >=0.85 | 17 | 27 | 4 | 12 | 0.8582 | 0.8317 | 0.8935 | 0.7647 | -0.0935 [-0.2242, +0.0450] | 0.0017 | 0.1065 | 0.5274 | 0.6316 | -0.1200 [-0.2718, +0.0093] |
| KXNBAPRA | >=0.90 | 0 | | | | | | | | | | | | | |
| KXNFLRECYDS | 0.80-0.85 | 38 | 67 | 6 | 17 | 0.8197 | 0.7865 | — | 0.8158 | -0.0039 [-0.0471, +0.1819] | -0.0173 | — | 0.6658 | 0.7636 | -0.0246 [-0.0823, +0.1984] |
| KXNFLRECYDS | 0.85-0.90 | 38 | 68 | 5 | 12 | 0.8714 | 0.8701 | 0.8775 | 0.9737 | +0.1022 [-0.0509, +0.1346] | 0.0743 | 0.1225 | 0.8651 | 0.8182 | +0.1056 [-0.0640, +0.1425] |
| KXNFLRECYDS | 0.90-0.95 | 53 | 78 | 5 | 17 | 0.9208 | 0.9089 | 0.9100 | 0.9434 | +0.0226 [-0.0558, +0.0789] | 0.0476 | 0.0900 | 0.8463 | 0.8519 | +0.0140 [-0.0778, +0.0749] |
| KXNFLRECYDS | 0.95-0.99 | 51 | 73 | 4 | 19 | 0.9621 | 0.9225 | — | 0.9412 | -0.0209 [-0.0636, +0.0433] | 0.0775 | — | 0.8408 | 0.8983 | -0.0314 [-0.0753, +0.0345] |
| KXNFLRECYDS | >=0.85 | 142 | 219 | 5 | 27 | 0.9224 | 0.8933 | 0.8840 | 0.9507 | +0.0283 [-0.0376, +0.0886] | 0.0602 | 0.1160 | 0.9017 | 0.8929 | +0.0222 [-0.0483, +0.0888] |
| KXNFLRECYDS | >=0.90 | 104 | 151 | 5 | 23 | 0.9410 | 0.9100 | 0.9100 | 0.9423 | +0.0013 [-0.0667, +0.0517] | 0.0500 | 0.0900 | 0.8798 | 0.8807 | -0.0083 [-0.0728, +0.0451] |
| KXNFLRSHYDS | 0.80-0.85 | 17 | 28 | 4 | 13 | 0.8209 | — | — | 0.6471 | -0.1738 [-0.5775, +0.1700] | — | — | 0.4130 | 0.2500 | -0.2283 [-0.7024, +0.1835] |
| KXNFLRSHYDS | 0.85-0.90 | 11 | 26 | 3 | 7 | 0.8691 | 0.8230 | 0.8700 | 0.6364 | -0.2327 [-0.8600, -0.1200] | -0.2230 | -0.1200 | 0.3538 | 0.0000 | -0.2808 [-1.0000, -0.1477] |
| KXNFLRSHYDS | 0.90-0.95 | 16 | 25 | 5 | 8 | 0.9231 | 0.9119 | 0.9050 | 0.9375 | +0.0144 [-0.1692, +0.0769] | -0.0369 | -0.4050 | 0.7167 | 0.7494 | +0.0039 [-0.2125, +0.0719] |
| KXNFLRSHYDS | 0.95-0.99 | 13 | 18 | 3 | 13 | 0.9631 | — | — | 1.0000 | +0.0369 [+0.0333, +0.0500] | — | — | 0.7719 | 1.0000 | +0.0277 [+0.0239, +0.0417] |
| KXNFLRSHYDS | >=0.85 | 40 | 69 | 5 | 21 | 0.9213 | 0.8777 | 0.8817 | 0.8750 | -0.0462 [-0.1459, +0.0300] | -0.1085 | -0.2150 | 0.7389 | 0.7586 | -0.0666 [-0.1697, +0.0192] |
| KXNFLRSHYDS | >=0.90 | 29 | 43 | 5 | 17 | 0.9410 | 0.9119 | 0.9050 | 0.9655 | +0.0245 [-0.1131, +0.0654] | -0.0369 | -0.4050 | 0.8282 | 0.8125 | +0.0146 [-0.1344, +0.0587] |
| KXNFLPASSYDS | 0.80-0.85 | 6 | 6 | 1 | 6 | 0.8233 | — | — | 0.8333 | +0.0100 [—, —] | — | — | 0.4365 | — | -0.0007 [—, —] |
| KXNFLPASSYDS | 0.85-0.90 | 5 | 13 | 3 | 4 | 0.8800 | 0.8650 | 0.8700 | 1.0000 | +0.1200 [+0.1100, +0.1300] | 0.1350 | 0.1300 | 0.5655 | 1.0000 | +0.1238 [+0.1111, +0.1365] |
| KXNFLPASSYDS | 0.90-0.95 | 9 | 15 | 4 | 8 | 0.9244 | 0.9150 | — | 0.8889 | -0.0356 [-0.2018, +0.0800] | 0.0850 | — | 0.5650 | 0.7273 | -0.0478 [-0.2252, +0.0755] |
| KXNFLPASSYDS | 0.95-0.99 | 11 | 16 | 3 | 9 | 0.9636 | — | — | 1.0000 | +0.0364 [+0.0320, +0.0500] | — | — | 0.7412 | 1.0000 | +0.0272 [+0.0225, +0.0417] |
| KXNFLPASSYDS | >=0.85 | 25 | 44 | 4 | 16 | 0.9328 | 0.8817 | 0.8700 | 0.9600 | +0.0272 [-0.0561, +0.0943] | 0.1183 | 0.1300 | 0.8046 | 0.8929 | +0.0195 [-0.0705, +0.0933] |
| KXNFLPASSYDS | >=0.90 | 20 | 31 | 4 | 15 | 0.9460 | 0.9150 | — | 0.9500 | +0.0040 [-0.0626, +0.0700] | 0.0850 | — | 0.7639 | 0.8889 | -0.0066 [-0.0777, +0.0641] |
## Dataset B — forward tracker, last pre-tip snapshot, NO

| series | band | n_unique | n_inst | dates | games | mean_ask | mean_mid | mean_p_cal | hit | hit−ask [cluster 95%] | hit−mid | hit−p_cal | Wilson lo | cluster lo | taker ROI [cluster 95%] |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXNBA3PT | 0.80-0.85 | 373 | 373 | 16 | 104 | 0.8213 | 0.8118 | 0.8190 | 0.7748 | -0.0465 [-0.0675, -0.0210] | -0.0370 | -0.0442 | 0.7297 | 0.7521 | -0.0745 [-0.1006, -0.0443] |
| KXNBA3PT | 0.85-0.90 | 485 | 485 | 16 | 104 | 0.8715 | 0.8607 | 0.8681 | 0.8701 | -0.0014 [-0.0335, +0.0225] | 0.0094 | 0.0020 | 0.8373 | 0.8379 | -0.0131 [-0.0480, +0.0146] |
| KXNBA3PT | 0.90-0.95 | 556 | 556 | 16 | 104 | 0.9203 | 0.9092 | 0.9165 | 0.9173 | -0.0030 [-0.0259, +0.0197] | 0.0081 | 0.0008 | 0.8914 | 0.8966 | -0.0140 [-0.0378, +0.0095] |
| KXNBA3PT | 0.95-0.99 | 321 | 321 | 15 | 97 | 0.9661 | 0.9468 | 0.9592 | 0.9346 | -0.0315 [-0.0571, -0.0061] | -0.0123 | -0.0246 | 0.9021 | 0.9088 | -0.0423 [-0.0675, -0.0151] |
| KXNBA3PT | >=0.85 | 1362 | 1362 | 16 | 104 | 0.9137 | 0.9008 | 0.9093 | 0.9046 | -0.0092 [-0.0291, +0.0093] | 0.0038 | -0.0048 | 0.8878 | 0.8857 | -0.0204 [-0.0426, +0.0007] |
| KXNBA3PT | >=0.90 | 877 | 877 | 16 | 104 | 0.9371 | 0.9230 | 0.9321 | 0.9236 | -0.0135 [-0.0346, +0.0090] | 0.0006 | -0.0085 | 0.9041 | 0.9037 | -0.0244 [-0.0459, -0.0006] |
| KXNHLPTS | 0.80-0.85 | 356 | 356 | 14 | 97 | 0.8221 | 0.8117 | 0.8339 | 0.8764 | +0.0543 [+0.0178, +0.0896] | 0.0647 | 0.0426 | 0.8381 | 0.8398 | +0.0464 [+0.0048, +0.0897] |
| KXNHLPTS | 0.85-0.90 | 471 | 471 | 14 | 99 | 0.8706 | 0.8620 | 0.8784 | 0.8620 | -0.0086 [-0.0538, +0.0359] | 0.0000 | -0.0164 | 0.8279 | 0.8182 | -0.0206 [-0.0719, +0.0271] |
| KXNHLPTS | 0.90-0.95 | 510 | 510 | 14 | 98 | 0.9189 | 0.9089 | 0.9212 | 0.9118 | -0.0071 [-0.0303, +0.0146] | 0.0029 | -0.0094 | 0.8840 | 0.8896 | -0.0182 [-0.0425, +0.0050] |
| KXNHLPTS | 0.95-0.99 | 112 | 112 | 13 | 53 | 0.9610 | 0.8985 | 0.9371 | 0.8750 | -0.0860 [-0.1595, -0.0091] | -0.0235 | -0.0621 | 0.8011 | 0.8034 | -0.0978 [-0.1732, -0.0203] |
| KXNHLPTS | >=0.85 | 1093 | 1093 | 14 | 99 | 0.9024 | 0.8876 | 0.9044 | 0.8866 | -0.0158 [-0.0341, +0.0035] | -0.0011 | -0.0178 | 0.8664 | 0.8691 | -0.0274 [-0.0478, -0.0051] |
| KXNHLPTS | >=0.90 | 622 | 622 | 14 | 98 | 0.9265 | 0.9070 | 0.9241 | 0.9051 | -0.0213 [-0.0367, -0.0047] | -0.0019 | -0.0189 | 0.8796 | 0.8889 | -0.0326 [-0.0486, -0.0156] |
| KXNBAPTS | 0.80-0.85 | 351 | 351 | 16 | 103 | 0.8209 | 0.8095 | 0.8182 | 0.8120 | -0.0090 [-0.0514, +0.0336] | 0.0025 | -0.0063 | 0.7678 | 0.7685 | -0.0294 [-0.0811, +0.0227] |
| KXNBAPTS | 0.85-0.90 | 476 | 476 | 16 | 103 | 0.8713 | 0.8607 | 0.8671 | 0.8571 | -0.0141 [-0.0320, +0.0037] | -0.0036 | -0.0100 | 0.8228 | 0.8392 | -0.0276 [-0.0474, -0.0067] |
| KXNBAPTS | 0.90-0.95 | 508 | 508 | 16 | 103 | 0.9198 | 0.9070 | 0.9147 | 0.9035 | -0.0162 [-0.0349, -0.0020] | -0.0034 | -0.0112 | 0.8748 | 0.8834 | -0.0283 [-0.0479, -0.0113] |
| KXNBAPTS | 0.95-0.99 | 235 | 235 | 16 | 93 | 0.9642 | 0.9412 | 0.9567 | 0.9191 | -0.0451 [-0.0888, -0.0060] | -0.0221 | -0.0376 | 0.8772 | 0.8723 | -0.0567 [-0.1018, -0.0165] |
| KXNBAPTS | >=0.85 | 1219 | 1219 | 16 | 104 | 0.9094 | 0.8955 | 0.9042 | 0.8884 | -0.0210 [-0.0346, -0.0078] | -0.0071 | -0.0158 | 0.8695 | 0.8745 | -0.0335 [-0.0494, -0.0197] |
| KXNBAPTS | >=0.90 | 743 | 743 | 16 | 104 | 0.9338 | 0.9178 | 0.9280 | 0.9085 | -0.0253 [-0.0422, -0.0117] | -0.0093 | -0.0195 | 0.8856 | 0.8920 | -0.0373 [-0.0542, -0.0227] |
| KXNBAREB | 0.80-0.85 | 336 | 336 | 16 | 104 | 0.8204 | 0.8085 | 0.8172 | 0.8036 | -0.0168 [-0.0672, +0.0240] | -0.0050 | -0.0137 | 0.7578 | 0.7553 | -0.0395 [-0.0961, +0.0084] |
| KXNBAREB | 0.85-0.90 | 433 | 433 | 16 | 104 | 0.8704 | 0.8601 | 0.8668 | 0.8568 | -0.0136 [-0.0403, +0.0107] | -0.0033 | -0.0100 | 0.8207 | 0.8323 | -0.0271 [-0.0579, +0.0001] |
| KXNBAREB | 0.90-0.95 | 421 | 421 | 16 | 104 | 0.9197 | 0.9064 | 0.9143 | 0.9192 | -0.0004 [-0.0277, +0.0222] | 0.0128 | 0.0050 | 0.8893 | 0.8936 | -0.0108 [-0.0373, +0.0138] |
| KXNBAREB | 0.95-0.99 | 325 | 325 | 16 | 101 | 0.9664 | 0.9393 | 0.9573 | 0.9200 | -0.0464 [-0.0878, -0.0166] | -0.0193 | -0.0373 | 0.8854 | 0.8758 | -0.0574 [-0.1023, -0.0287] |
| KXNBAREB | >=0.85 | 1179 | 1179 | 16 | 104 | 0.9145 | 0.8985 | 0.9087 | 0.8965 | -0.0179 [-0.0346, -0.0053] | -0.0020 | -0.0122 | 0.8778 | 0.8810 | -0.0296 [-0.0473, -0.0167] |
| KXNBAREB | >=0.90 | 746 | 746 | 16 | 104 | 0.9400 | 0.9208 | 0.9330 | 0.9196 | -0.0205 [-0.0437, +0.0004] | -0.0012 | -0.0134 | 0.8978 | 0.8950 | -0.0311 [-0.0566, -0.0094] |
| KXNBAAST | 0.80-0.85 | 275 | 275 | 16 | 99 | 0.8213 | 0.8048 | 0.8171 | 0.7564 | -0.0650 [-0.1312, +0.0027] | -0.0484 | -0.0607 | 0.7023 | 0.6896 | -0.0969 [-0.1769, -0.0099] |
| KXNBAAST | 0.85-0.90 | 344 | 344 | 16 | 100 | 0.8702 | 0.8578 | 0.8645 | 0.8517 | -0.0185 [-0.0475, +0.0064] | -0.0061 | -0.0128 | 0.8103 | 0.8207 | -0.0321 [-0.0630, -0.0040] |
| KXNBAAST | 0.90-0.95 | 340 | 340 | 16 | 103 | 0.9200 | 0.9088 | 0.9151 | 0.9118 | -0.0082 [-0.0325, +0.0182] | 0.0029 | -0.0033 | 0.8768 | 0.8877 | -0.0196 [-0.0452, +0.0075] |
| KXNBAAST | 0.95-0.99 | 321 | 321 | 16 | 101 | 0.9675 | 0.9507 | 0.9605 | 0.9470 | -0.0205 [-0.0445, +0.0070] | -0.0036 | -0.0135 | 0.9168 | 0.9241 | -0.0311 [-0.0557, -0.0045] |
| KXNBAAST | >=0.85 | 1005 | 1005 | 16 | 104 | 0.9181 | 0.9047 | 0.9123 | 0.9025 | -0.0156 [-0.0261, -0.0043] | -0.0023 | -0.0098 | 0.8826 | 0.8913 | -0.0276 [-0.0386, -0.0152] |
| KXNBAAST | >=0.90 | 661 | 661 | 16 | 104 | 0.9431 | 0.9292 | 0.9371 | 0.9289 | -0.0142 [-0.0232, -0.0024] | -0.0003 | -0.0082 | 0.9067 | 0.9201 | -0.0252 [-0.0340, -0.0125] |
## Parlay-killer and tail risk (Dataset A, instance level)

Tickets: 531; tickets with >= 8 legs: 510; of those, with >= 1 missed leg: 503.
Leg instances in >=8-leg tickets by group: {'other': 9485, 'low_count_NO': 4306, 'anchor_NO': 2856}. Missed-leg instances by group: {'other': 1919, 'low_count_NO': 571, 'anchor_NO': 327}.

| series | NO instances in >=8-leg tickets | misses | tickets containing | tickets busted by this NO | sole-killer tickets | sole-killer share of containing | share of all >=8 misses |
|---|---|---|---|---|---|---|---|
| KXNBA3PT | 875 | 95 | 131 | 53 | 1 | 0.0076 | 0.0337 |
| KXNBAAST | 590 | 66 | 148 | 55 | 0 | 0.0 | 0.0234 |
| KXNBABLK | 15 | 0 | 1 | 0 | 0 | 0.0 | 0.0 |
| KXNBAPRA | 86 | 9 | 30 | 6 | 0 | 0.0 | 0.0032 |
| KXNBAPTS | 880 | 88 | 182 | 64 | 1 | 0.0055 | 0.0312 |
| KXNBAREB | 770 | 91 | 180 | 76 | 0 | 0.0 | 0.0323 |
| KXNBASTL | 92 | 11 | 22 | 8 | 4 | 0.1818 | 0.0039 |
| KXNBASTOCK | 9 | 2 | 2 | 1 | 0 | 0.0 | 0.0007 |
| KXNFLPASSINT | 2 | 0 | 1 | 0 | 0 | 0.0 | 0.0 |
| KXNFLPASSTDS | 2 | 0 | 2 | 0 | 0 | 0.0 | 0.0 |
| KXNFLPASSYDS | 64 | 6 | 32 | 6 | 0 | 0.0 | 0.0021 |
| KXNFLREC | 74 | 10 | 26 | 10 | 0 | 0.0 | 0.0035 |
| KXNFLRECYDS | 343 | 36 | 55 | 25 | 1 | 0.0182 | 0.0128 |
| KXNFLRSHYDS | 123 | 31 | 40 | 20 | 0 | 0.0 | 0.011 |
| KXNFLTD | 241 | 46 | 26 | 12 | 0 | 0.0 | 0.0163 |
| KXNHLAST | 266 | 43 | 44 | 27 | 2 | 0.0455 | 0.0153 |
| KXNHLGOAL | 1028 | 107 | 64 | 45 | 0 | 0.0 | 0.038 |
| KXNHLPTS | 1702 | 257 | 115 | 94 | 3 | 0.0261 | 0.0912 |

Repeat exposure (low-count NO, unique settled contracts):

| series | unique | on 2+ tickets | missed and on 2+ tickets | ticket-leg kills from repeated missed contracts | max tickets one missed contract |
|---|---|---|---|---|---|
| KXNBA3PT | 552 | 220 | 23 | 65 | 6 |
| KXNBABLK | 15 | 0 | 0 | 0 | 0 |
| KXNBASTL | 68 | 17 | 2 | 6 | 3 |
| KXNBASTOCK | 9 | 0 | 0 | 0 | 0 |
| KXNFLPASSINT | 2 | 0 | 0 | 0 | 0 |
| KXNFLPASSTDS | 1 | 1 | 0 | 0 | 0 |
| KXNFLREC | 46 | 19 | 3 | 9 | 4 |
| KXNFLTD | 200 | 29 | 6 | 13 | 3 |
| KXNHLAST | 100 | 56 | 9 | 38 | 6 |
| KXNHLGOAL | 490 | 206 | 20 | 65 | 7 |
| KXNHLPTS | 849 | 332 | 54 | 183 | 13 |

Discrete jump: where misses landed, unique NO contracts ask >= 0.85 (expiration_value vs threshold):

| series | unique | misses | exact on line | one over | two+ over | no numeric expiration | exact share of known |
|---|---|---|---|---|---|---|---|
| KXNBA3PT | 460 | 37 | 29 | 7 | 1 | 0 | 0.7838 |
| KXNBAAST | 310 | 26 | 15 | 3 | 8 | 0 | 0.5769 |
| KXNBABLK | 15 | 0 | 0 | 0 | 0 | 0 | None |
| KXNBAPRA | 17 | 4 | 1 | 0 | 3 | 0 | 0.25 |
| KXNBAPTS | 416 | 42 | 10 | 10 | 22 | 0 | 0.2381 |
| KXNBAREB | 366 | 23 | 12 | 3 | 8 | 0 | 0.5217 |
| KXNBASTL | 59 | 5 | 5 | 0 | 0 | 0 | 1.0 |
| KXNBASTOCK | 8 | 2 | 1 | 0 | 1 | 0 | 0.5 |
| KXNFLPASSINT | 0 | 0 | 0 | 0 | 0 | 0 | None |
| KXNFLPASSTDS | 1 | 0 | 0 | 0 | 0 | 0 | None |
| KXNFLPASSYDS | 25 | 1 | 0 | 0 | 0 | 1 | None |
| KXNFLREC | 31 | 2 | 0 | 0 | 0 | 2 | None |
| KXNFLRECYDS | 142 | 7 | 0 | 0 | 0 | 7 | None |
| KXNFLRSHYDS | 40 | 5 | 0 | 0 | 0 | 5 | None |
| KXNFLTD | 76 | 11 | 0 | 0 | 0 | 11 | None |
| KXNHLAST | 67 | 10 | 10 | 0 | 0 | 0 | 1.0 |
| KXNHLGOAL | 176 | 13 | 13 | 0 | 0 | 0 | 1.0 |
| KXNHLPTS | 472 | 42 | 30 | 11 | 1 | 0 | 0.7143 |

NFL expiration values are text (e.g. "anytime_td"), so exact-line share is unknown for NFL.
Steals NO sole killers: FW2 (Devin Vassell 3+ steals NO, ask 0.86, exactly 3) and the three Dec 25 cash-out tickets (Derrick Jones Jr. 3+ steals NO, ask 0.90, exactly 3). 4 of 22 tickets that carried a steals NO were killed by that leg alone. That is a repetition effect: 2 contracts, 4 tickets.

## Threshold split (Dataset A, NO, ask >= 0.85, unique)

- KXNBASTL: 2+ : n=7, hit=1.0, ask=0.9029; 3+ : n=52, hit=0.9038, ask=0.9043
- KXNBABLK: 2+ : n=5, hit=1.0, ask=0.896; 3+ : n=10, hit=1.0, ask=0.911
- KXNBASTOCK: 3+ : n=3, hit=0.6667, ask=0.92; 4+ : n=5, hit=0.8, ask=0.906
- KXNBA3PT: 1+ : n=3, hit=0.6667, ask=0.8833; 2+ : n=9, hit=0.8889, ask=0.9111; 3+ : n=106, hit=0.8962, ask=0.896; 4+ : n=201, hit=0.9154, ask=0.9154; 5+ : n=137, hit=0.9562, ask=0.9286; 6+ : n=4, hit=0.75, ask=0.9088
- KXNFLTD: 1+ : n=70, hit=0.8429, ask=0.8858; 2+ : n=5, hit=1.0, ask=0.922; 3+ : n=1, hit=1.0, ask=0.95
- KXNFLREC: 11+ : n=1, hit=1.0, ask=0.9; 12+ : n=1, hit=1.0, ask=0.95; 3+ : n=5, hit=1.0, ask=0.894; 4+ : n=6, hit=1.0, ask=0.9117; 5+ : n=6, hit=0.6667, ask=0.8967; 6+ : n=8, hit=1.0, ask=0.9225; 7+ : n=4, hit=1.0, ask=0.91
- KXNHLGOAL: 1+ : n=159, hit=0.9182, ask=0.9089; 2+ : n=17, hit=1.0, ask=0.9318
- KXNHLPTS: 1+ : n=3, hit=1.0, ask=0.8867; 2+ : n=360, hit=0.8944, ask=0.8871; 3+ : n=107, hit=0.9626, ask=0.9048; 4+ : n=2, hit=1.0, ask=0.915
- KXNHLAST: 1+ : n=4, hit=0.5, ask=0.9075; 2+ : n=62, hit=0.8871, ask=0.9177; 3+ : n=1, hit=0.0, ask=0.96

## Classification and spec for Slate Planner and Bet Placer

Preregistered rule (unique NO, ask >= 0.85, Dataset A): QUARANTINE if n_unique < 30 or n_dates < 7, or if hit - ask <= -3pp with clustered upper bound < 0. Otherwise CAPPED if point hit - ask < 0, or clustered lower bound of hit < 0.85, or single-play family. Otherwise ALLOWED_STD.

| series | preregistered class | recommended class | key numbers (A, NO, ask >= 0.85) | rule |
|---|---|---|---|---|
| KXNBASTL | QUARANTINE | QUARANTINE | n=59, 4 dates, hit 0.9153 vs ask 0.9042 (+1.11pp) | deny in >=8-leg anchor pools; sparse |
| KXNBABLK | QUARANTINE | QUARANTINE | n=15, 1 date, 15/15 hit | deny; sparse |
| KXNBASTOCK | QUARANTINE | QUARANTINE | n=8, 1 date, hit 0.7500 vs ask 0.9112 | deny; sparse |
| KXNFLTD | QUARANTINE | QUARANTINE | n=76, 4 dates, hit 0.8553 vs ask 0.8890 (-3.37pp [-7.84, +2.48]) | deny; sparse and negative point |
| KXNFLREC | QUARANTINE | QUARANTINE | n=31, 3 dates, hit 0.9355 vs ask 0.9094 | deny; sparse |
| KXNFLPASSTDS | QUARANTINE | QUARANTINE | n=1 | deny; sparse |
| KXNFLPASSINT | QUARANTINE | QUARANTINE | no priced NO >= 0.85 | deny; sparse |
| KXNHLAST | QUARANTINE | QUARANTINE | n=67, 5 dates, hit 0.8507 vs ask 0.9178 (-6.70pp [-20.06, +1.09]) | deny; sparse and worst point |
| KXNHLGOAL | QUARANTINE | QUARANTINE | n=176, 6 dates, hit 0.9261 vs ask 0.9111 (+1.50pp) | deny under the 7-date floor only; re-score at 7 dates |
| KXNBA3PT | ALLOWED_STD | CAPPED (override) | n=460, 17 dates, +0.50pp; but >=0.90 -1.63pp; B >=0.90 -1.35pp; B 0.95-0.99 -3.15pp [-5.71, -0.61] | max 2 per ticket, min ask 0.90, spread <= 0.04, no repeat across tickets |
| KXNHLPTS | ALLOWED_STD | CAPPED (override) | n=472, 13 dates, +1.98pp; B >=0.90 -2.13pp [-3.67, -0.47] | max 2 per ticket, min ask 0.90, spread <= 0.04, no repeat across tickets |

The two CAPPED overrides are stricter than the preregistered class. They are labeled overrides because the preregistered pooled >= 0.85 test passed, while the >= 0.90 slices and Dataset B are mildly negative. Confidence that the overrides are needed: **LOW to MODERATE**.

Global rules (all low-count NO, >= 8-leg tickets):
- Never place the same low-count NO contract on more than one ticket on the same slate.
- At most 2 low-count NO legs per ticket in total (1 for any single-play family if one is ever readmitted).
- Any low-count NO series not listed: QUARANTINE (fail-closed). Missing side ask: deny.
- A leg whose `model_p` equals the ask with `has_model` false has no independent estimate. The DJJ steal leg was exactly that.

Machine-readable spec: `lowcount_no_thresholds.json`. Status PAPER_SPEC_NOT_WIRED.

## Honest counterargument verdict

Low-count NO props as a group hit about at their ask on placed legs and are not worse than high-count anchor NO on either dataset. They feel worse because (1) a ~90% leg still misses ~1 time in 10, (2) high-leg tickets need every leg, (3) the same low-count contract is repeated across tickets, and (4) low-count misses usually land exactly on the line, so one late event flips the leg. Series-level exceptions with negative point estimates (NHL assists, NFL TD) are too sparse to confirm. Confidence: **MODERATE**.

## Limits

- Placed-leg selection in Dataset A.
- Few ET dates for steals (4), blocks (1), TD (4), NHL assists (5), goals (6), NFL receptions (3).
- 287 unique NHL goal NO contracts have no recorded ask and are excluded from price bands.
- Dataset B has no steals, blocks, TD, goals, or NHL assists.
- Maker/adverse-selection (shadow_quotes) not applicable: these are taker combo legs, and no edge claim is made.

## Files

- `PREREG.md`, `build_dataset_a.py`, `audit_lowcount_no.py`, `write_spec.py`
- `dataset_a_tickets.json`, `kalshi_results_cache.json`, `results.json`, `lowcount_no_thresholds.json`
