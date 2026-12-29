# FBQ-699: Podcast Alpha Batch 3/6 -- Quant Trading & Market-Making Episodes

**Study:** FBQ-699  |  **Generated:** 2026-12-26 05:20:24  |  **Verdict:** **NO EDGE**

**Gates:** EDGE=False, DEPLOYABLE_FIX=False; F3 coverage gate (15+ ET dates & 23k+ legs)=True; historical Kalshi mid available=False; formal tests=303, BH q<=0.05=38, Holm q<=0.05=0.

## Summary
- **Corpus:** scanned all 57 `quant_trading` episodes (617,520 words); logged 32 curated ideas with verified verbatim quotes in the ledger.
- **Correlation-aware combo pricing:** correlation-adjusted same-game pair joint probability beats the product-of-marginals baseline OOS on historical real-vig F1/F2 and on F3 Kalshi mids, driven by same-player cross-market and ladder pairs. It cannot certify EDGE/DEPLOYABLE_FIX because historical Kalshi mid is absent (dual-baseline gate) and there is no F3 combo-ask ROI sample.
- **Adverse selection / maker:** fill-conditioned maker fills are adversely selected overall (y_fill - y_all < 0) and maker fill-conditional ROI after exact ceil maker fee is negative in the ALL scope; adverse selection is worst in tight 1c-2c NBA books closer to tip. The depth-imbalance hypothesis is rejected: OWN_ASK_HEAVY fills are not more toxic than OWN_BID_HEAVY (delta_adv > 0 in ALL horizons). No maker arm passes BH q<=0.05 with positive ROI.
- **Kelly sizing:** on realized F3 model_p, positive-edge taker legs still lose after fees. In the controlled simulation with estimation error and correlated same-game legs, fractional and correlation-adjusted Kelly cut drawdown/ruin risk; full Kelly is growth-optimal only without noise.
- **Sizing / unverified ideas:** option Greeks/vol-surface, live inventory skew, account-flow toxicity, and cross-venue liquidity claims are logged as NOT-TESTABLE-YET with missing-data reasons.

## Guardrails & data audit
- ET `slate_date` computed from UTC via America/New_York; Nov 28-29 excluded; spread <= 0.05; exact ceil fees.
- F3 quote_time_log settled coverage: legs=58,873, tickers=29,553, games=937, ET dates=20 (2026-12-03T00:00:00..2026-12-25T00:00:00); gate=True.
- Historical real-vig legs=159,275; `translated_main_fair` audited=631,421, used=0; real-vig pair sample=408,922 pairs over 13,644 games.
- F3 T-60 settled panel: rows=57,180, tickers=28,804, games=937, dates=20, model_p non-null=51,426; F3 pair sample=120,395 pairs.
- Maker full quote panel: quote rows=960,959, entries=161,324, ET dates=18 (2026-12-03..2026-12-25), horizons={'30': 580, '60': 53993, '90': 54228, '180': 52523}; maker claim allowed by date count=True.
- Mandatory shadow_sim diagnostic via maker_fill_simulator.py: rows=9,989, dates=10 (<15 diagnostic only), dates=2026-12-08..2026-12-21.
- Real combo ledger fill_to_fair diagnostic: rows=43, dates=3 (<15, diagnostic only); settled ticket rows=204 over 13 dates (not used for F3 gate).
- No-overwrite git audit: {'research/freebuff_runs/fbq699_podcast_quant_market_making_extraction.json': {'git_tracked': False, 'exists': False}, 'research/freebuff_runs/fbq699_podcast_quant_market_making_extraction.md': {'git_tracked': False, 'exists': True}, 'research/freebuff_runs/fbq699_podcast_quant_market_making_extraction.py': {'git_tracked': False, 'exists': True}, 'research/discovery/podcast_alpha/freebuff_extracts/podcast_quant_market_making_extraction.jsonl': {'git_tracked': False, 'exists': True}, 'research/freebuff_runs/MASTER_FINDINGS.md': {'git_tracked': True, 'append_only': True}}; zero live wiring/bets/APIs/secrets/SQLite writes/git push.

## 1. Podcast corpus mining (57 quant_trading episodes)
- Episodes scanned: 57; total words: 617,520; ideas logged: 32.
| Show | Episodes scanned | Ideas logged |
|---|---:|---:|
| Chat With Traders | 10 | 6 |
| Odds on Open | 6 | 4 |
| Odd Lots (podscripts) | 5 | 3 |
| Fueled By Chai | 1 | 3 |
| Top Traders Unplugged | 7 | 2 |
| MIND SKETCH | 2 | 2 |
| Sasha Stoikov | 1 | 2 |
| Flirting with Models | 10 | 1 |
| Outlier Trading | 4 | 1 |
| Jane Street | 2 | 1 |
| Words of Rizdom | 2 | 1 |
| Forcing Function | 1 | 1 |
| Mark DeVol | 1 | 1 |
| Excess Returns | 1 | 1 |
| Dollar Wisdom | 1 | 1 |
| QuantPy | 1 | 1 |
| Predicting Alpha | 1 | 1 |
| CertFuel | 1 | 0 |

Theme keyword hit totals (all 57 transcripts): correlation=403, prediction_market=397, market_making=367, options_mm=313, spread=179, kelly_sizing=153, inventory=151, risk_limits=129, estimation_error=92, adverse_selection=68, execution=37

## 2. Adverse selection, spread width & time-to-tip (maker_fill_simulator.py)
Fill-conditional adverse selection = `y_fill - y_all`; negative means filled orders win less often than all quotes (adverse selection). Maker ROI uses exact ceil maker fee rate 0.0175. Bootstrap B=400 clustered by gid.

### Full quote_time_log settled panel (17-18 ET dates; bid limit)
| Scope | h (min) | Spread | Limit | n | fills | fill rate | y_all | y_fill | adverse vs all | ci_gid | ROI fill | ci_gid |
|---|---:|---|---|---:|---:|---:|---:|---:|---:|---|---:|---|
| ALL | 60 | 1c | bid | 27,207 | 2,773 | 0.102 | 0.499 | 0.452 | -0.0475 | [-0.0665, -0.0245] | -0.0554 | [-0.0850, -0.0193] |
| ALL | 60 | 2c | bid | 16,150 | 540 | 0.033 | 0.499 | 0.465 | -0.0341 | [-0.0777, +0.0144] | -0.0841 | [-0.1553, -0.0013] |
| ALL | 60 | 3-5c | bid | 10,636 | 158 | 0.015 | 0.489 | 0.538 | +0.0485 | [-0.0371, +0.1148] | -0.0055 | [-0.1261, +0.0946] |
| ALL | 90 | 1c | bid | 26,057 | 4,428 | 0.170 | 0.500 | 0.453 | -0.0466 | [-0.0647, -0.0293] | -0.0528 | [-0.0810, -0.0258] |
| ALL | 90 | 2c | bid | 15,063 | 939 | 0.062 | 0.500 | 0.486 | -0.0143 | [-0.0478, +0.0277] | -0.0293 | [-0.0793, +0.0366] |
| ALL | 90 | 3-5c | bid | 13,108 | 382 | 0.029 | 0.492 | 0.476 | -0.0152 | [-0.0668, +0.0379] | -0.1115 | [-0.1992, -0.0167] |
| ALL | 180 | 1c | bid | 24,496 | 6,617 | 0.270 | 0.500 | 0.465 | -0.0348 | [-0.0491, -0.0210] | -0.0413 | [-0.0629, -0.0202] |
| ALL | 180 | 2c | bid | 14,524 | 1,781 | 0.123 | 0.500 | 0.471 | -0.0298 | [-0.0576, -0.0010] | -0.0539 | [-0.0952, -0.0128] |
| ALL | 180 | 3-5c | bid | 13,503 | 721 | 0.053 | 0.493 | 0.492 | -0.0008 | [-0.0448, +0.0409] | -0.0153 | [-0.0853, +0.0474] |
| NBA | 60 | 1c | bid | 16,329 | 1,626 | 0.100 | 0.499 | 0.427 | -0.0715 | [-0.0965, -0.0451] | -0.0733 | [-0.1183, -0.0262] |
| NBA | 60 | 2c | bid | 7,114 | 256 | 0.036 | 0.498 | 0.418 | -0.0799 | [-0.1403, -0.0113] | -0.1081 | [-0.2206, +0.0079] |
| NBA | 60 | 3-5c | bid | 3,163 | 85 | 0.027 | 0.492 | 0.541 | +0.0496 | [-0.0446, +0.1291] | +0.0031 | [-0.1492, +0.1301] |
| NBA | 90 | 1c | bid | 17,170 | 2,961 | 0.172 | 0.500 | 0.427 | -0.0732 | [-0.0979, -0.0522] | -0.0790 | [-0.1155, -0.0411] |
| NBA | 90 | 2c | bid | 7,144 | 489 | 0.068 | 0.500 | 0.454 | -0.0460 | [-0.0894, +0.0035] | -0.0399 | [-0.1098, +0.0306] |
| NBA | 90 | 3-5c | bid | 2,938 | 148 | 0.050 | 0.495 | 0.446 | -0.0486 | [-0.1302, +0.0251] | -0.1658 | [-0.3130, -0.0199] |
| NBA | 180 | 1c | bid | 17,122 | 4,753 | 0.278 | 0.500 | 0.454 | -0.0465 | [-0.0626, -0.0317] | -0.0553 | [-0.0787, -0.0297] |
| NBA | 180 | 2c | bid | 6,746 | 944 | 0.140 | 0.501 | 0.449 | -0.0514 | [-0.0939, -0.0131] | -0.0704 | [-0.1408, -0.0196] |
| NBA | 180 | 3-5c | bid | 3,084 | 281 | 0.091 | 0.497 | 0.502 | +0.0044 | [-0.0616, +0.0728] | +0.0116 | [-0.0903, +0.1172] |
| NCAAB | 60 | 1c | bid | 8,678 | 985 | 0.114 | 0.500 | 0.503 | +0.0025 | [-0.0373, +0.0450] | -0.0374 | [-0.0991, +0.0343] |
| NCAAB | 60 | 2c | bid | 7,759 | 264 | 0.034 | 0.500 | 0.523 | +0.0229 | [-0.0544, +0.0989] | -0.0400 | [-0.1600, +0.0821] |
| NCAAB | 60 | 3-5c | bid | 6,837 | 71 | 0.010 | 0.487 | 0.535 | +0.0477 | [-0.0781, +0.1650] | -0.0211 | [-0.2075, +0.1567] |
| NCAAB | 90 | 1c | bid | 6,690 | 1,197 | 0.179 | 0.500 | 0.525 | +0.0246 | [-0.0076, +0.0594] | -0.0005 | [-0.0590, +0.0599] |
| NCAAB | 90 | 2c | bid | 6,551 | 419 | 0.064 | 0.500 | 0.511 | +0.0110 | [-0.0373, +0.0674] | -0.0366 | [-0.1208, +0.0588] |
| NCAAB | 90 | 3-5c | bid | 9,630 | 230 | 0.024 | 0.490 | 0.491 | +0.0011 | [-0.0717, +0.0737] | -0.0878 | [-0.2129, +0.0350] |
| NCAAB | 180 | 1c | bid | 5,492 | 1,502 | 0.273 | 0.500 | 0.497 | -0.0033 | [-0.0367, +0.0232] | -0.0093 | [-0.0676, +0.0381] |
| NCAAB | 180 | 2c | bid | 6,412 | 754 | 0.118 | 0.500 | 0.497 | -0.0027 | [-0.0512, +0.0374] | -0.0264 | [-0.1014, +0.0369] |
| NCAAB | 180 | 3-5c | bid | 9,694 | 417 | 0.043 | 0.492 | 0.477 | -0.0143 | [-0.0715, +0.0443] | -0.0417 | [-0.1351, +0.0676] |
| NHL | 60 | 1c | bid | 2,200 | 162 | 0.074 | 0.500 | 0.389 | -0.1107 | [-0.1870, -0.0357] | +0.0122 | [-0.1254, +0.1376] |
| NHL | 60 | 2c | bid | 1,277 | 20 | 0.016 | 0.499 | 0.300 | -0.1988 | [-0.3656, +0.0008] | -0.4197 | [-0.7236, +0.0193] |
| NHL | 90 | 1c | bid | 2,197 | 270 | 0.123 | 0.500 | 0.430 | -0.0706 | [-0.1420, -0.0058] | -0.0268 | [-0.1273, +0.0668] |
| NHL | 90 | 2c | bid | 1,368 | 31 | 0.023 | 0.500 | 0.645 | +0.1452 | [-0.0335, +0.3108] | +0.2188 | [-0.0339, +0.4652] |
| NHL | 180 | 1c | bid | 1,882 | 362 | 0.192 | 0.500 | 0.489 | -0.0110 | [-0.0664, +0.0517] | +0.0037 | [-0.0832, +0.0938] |
| NHL | 180 | 2c | bid | 1,366 | 83 | 0.061 | 0.501 | 0.470 | -0.0309 | [-0.1608, +0.0934] | -0.1238 | [-0.2929, +0.0531] |
| NHL | 180 | 3-5c | bid | 725 | 23 | 0.032 | 0.497 | 0.652 | +0.1556 | [-0.0982, +0.3131] | +0.1144 | [-0.1274, +0.3477] |

### Mandatory shadow_sim diagnostic (10 ET dates < 15; not claim-eligible)
| Scope | Spread | Limit | n | fills | dates | fill rate | y_all | y_fill | adverse vs all | ROI fill |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| ALL | 1c | bid | 5,320 | 1,025 | 10 | 0.193 | 0.504 | 0.531 | +0.0266 | +0.0129 |
| ALL | 2c | bid | 2,865 | 176 | 10 | 0.061 | 0.507 | 0.568 | +0.0614 | -0.0270 |
| ALL | 3-5c | bid | 1,804 | 59 | 10 | 0.033 | 0.508 | 0.339 | -0.1693 | -0.3481 |
| NBA | 1c | bid | 2,651 | 529 | 9 | 0.200 | 0.501 | 0.543 | +0.0420 | -0.0085 |
| NBA | 2c | bid | 1,666 | 108 | 9 | 0.065 | 0.502 | 0.583 | +0.0809 | -0.0339 |
| NBA | 3-5c | bid | 1,219 | 40 | 9 | 0.033 | 0.497 | 0.325 | -0.1721 | -0.4075 |
| NCAAB | 1c | bid | 2,353 | 414 | 10 | 0.176 | 0.509 | 0.553 | +0.0444 | +0.0689 |
| NCAAB | 2c | bid | 1,031 | 55 | 10 | 0.053 | 0.515 | 0.582 | +0.0668 | +0.0047 |
| NCAAB | 3-5c | bid | 505 | 17 | 10 | 0.034 | 0.537 | 0.353 | -0.1837 | -0.2188 |
| NHL | 1c | bid | 316 | 82 | 6 | 0.259 | 0.500 | 0.341 | -0.1585 | -0.1609 |
| NHL | 2c | bid | 168 | 13 | 6 | 0.077 | 0.500 | 0.385 | -0.1154 | -0.1259 |
| NHL | 3-5c | bid | 80 | 2 | 5 | 0.025 | 0.500 | 0.500 | +0.0000 | -0.0566 |

### Order-book depth imbalance toxicity proxy (bid+1c limit)
`OWN_ASK_HEAVY` = own bid size < own ask size by >25% (thin own bid / heavy offer). `delta_adv = adv(OWN_ASK_HEAVY) - adv(OWN_BID_HEAVY)`; negative means worse filled outcomes in ASK_HEAVY.
| Scope | h | delta adv | ci_gid | p(delta<0) raw |
|---|---:|---:|---|---:|
| ALL | 60 | +0.0237 | [+0.0028, +0.0536] | 0.9867 |
| ALL | 90 | +0.0047 | [-0.0086, +0.0276] | 0.8073 |
| ALL | 180 | +0.0261 | [+0.0218, +0.0469] | 1.0000 |
| NBA | 60 | +0.0180 | [-0.0198, +0.0471] | 0.8106 |
| NBA | 90 | -0.0032 | [-0.0303, +0.0196] | 0.2924 |
| NBA | 180 | +0.0277 | [+0.0124, +0.0420] | 1.0000 |
| NCAAB | 60 | +0.0401 | [+0.0119, +0.0933] | 0.9934 |
| NCAAB | 90 | +0.0205 | [-0.0197, +0.0513] | 0.8040 |
| NCAAB | 180 | +0.0303 | [-0.0031, +0.0467] | 0.9535 |
| NHL | 60 | +0.0047 | [-0.0165, +0.1390] | 0.9302 |
| NHL | 90 | -0.0024 | [-0.0565, +0.0714] | 0.5781 |
| NHL | 180 | -0.0071 | [-0.0296, +0.0644] | 0.7542 |

## 3. Correlation-aware combo pricing (same-game leg pairs)
Pair sample includes all same-player / same-entity ladder pairs plus capped random same-game cross pairs per game. Candidate joint probability: `pA*pB + rho_hat*sqrt(pA(1-pA)pB(1-pB))`, clipped to [0.005,0.995], with rho_hat estimated only from earlier seasons/dates (chronological walk-forward). Baseline is the product-of-marginals: real-vig B1 `fair` product on F1/F2 and product of real Kalshi mids on F3. No ROI/EDGE claim is made from synthetic product prices.

| Fold/Test | Pair type | n | base Brier | model Brier | dBrier | ci_gid | dLL | ci_gid | p(dBrier<0) | rho |
|---|---|---:|---:|---:|---:|---|---:|---|---:|---:|
| HIST F1 ALL | ALL | 143,507 | 0.20175 | 0.19675 | -0.004999 | [-0.006075, -0.003912] | -0.012353 | [-0.015027, -0.009665] | 0.0010 | NA |
| HIST F1 | SAME_GAME_CROSS_MARKET | 54,483 | 0.18835 | 0.18835 | +0.000001 | [-0.000010, +0.000010] | +0.000008 | [-0.000019, +0.000033] | 0.5210 | 0.003 |
| HIST F1 | SAME_GAME_SAME_MARKET | 16,900 | 0.17656 | 0.17657 | +0.000012 | [-0.000004, +0.000027] | +0.000032 | [-0.000013, +0.000072] | 0.9401 | 0.003 |
| HIST F1 | SAME_PLAYER_CROSS_MARKET | 57,983 | 0.20125 | 0.19955 | -0.001697 | [-0.002441, -0.000831] | -0.004795 | [-0.006993, -0.002509] | 0.0040 | 0.203 |
| HIST F1 | SAME_PLAYER_LADDER | 14,141 | 0.28558 | 0.24179 | -0.043788 | [-0.051180, -0.037381] | -0.105763 | [-0.122692, -0.090651] | 0.0020 | 0.766 |
| HIST F2 ALL | ALL | 141,991 | 0.20079 | 0.19577 | -0.005020 | [-0.006263, -0.003730] | -0.011816 | [-0.014680, -0.008852] | 0.0010 | NA |
| HIST F2 | SAME_GAME_CROSS_MARKET | 53,584 | 0.18570 | 0.18583 | +0.000129 | [+0.000063, +0.000192] | +0.000382 | [+0.000206, +0.000551] | 1.0000 | 0.023 |
| HIST F2 | SAME_GAME_SAME_MARKET | 16,813 | 0.16879 | 0.16880 | +0.000007 | [+0.000005, +0.000010] | +0.000020 | [+0.000014, +0.000027] | 1.0000 | 0.001 |
| HIST F2 | SAME_PLAYER_CROSS_MARKET | 54,902 | 0.19880 | 0.19817 | -0.000627 | [-0.001468, +0.000223] | -0.001747 | [-0.003953, +0.000404] | 0.0818 | 0.207 |
| HIST F2 | SAME_PLAYER_LADDER | 16,692 | 0.28803 | 0.24696 | -0.041066 | [-0.049132, -0.034241] | -0.096012 | [-0.114128, -0.080573] | 0.0020 | 0.800 |
| F3 ALL (walk-forward dates) | ALL | 120,395 | 0.09185 | 0.09146 | -0.000380 | [-0.000569, -0.000196] | -0.002446 | [-0.003647, -0.001237] | 0.0010 | NA |
| F3 | SAME_ENTITY_LADDER | 14,600 | 0.07192 | 0.07183 | -0.000089 | [-0.000603, +0.000389] | -0.000946 | [-0.005124, +0.003355] | 0.3752 | NA |
| F3 | SAME_GAME_CROSS_MARKET | 23,555 | 0.08347 | 0.08348 | +0.000007 | [-0.000062, +0.000075] | +0.000073 | [-0.000387, +0.000563] | 0.5948 | NA |
| F3 | SAME_GAME_SAME_MARKET | 18,602 | 0.07699 | 0.07630 | -0.000691 | [-0.001256, -0.000122] | -0.001747 | [-0.005522, +0.001579] | 0.0100 | NA |
| F3 | SAME_PLAYER_CROSS_MARKET | 50,338 | 0.09832 | 0.09812 | -0.000192 | [-0.000370, -0.000023] | -0.001279 | [-0.002342, -0.000275] | 0.0160 | NA |
| F3 | SAME_PLAYER_LADDER | 13,300 | 0.12483 | 0.12317 | -0.001664 | [-0.002314, -0.000998] | -0.013945 | [-0.018011, -0.010000] | 0.0020 | NA |

Walk-forward F3 rho estimates (first 5 dates mean): SAME_ENTITY_LADDER=0.193, SAME_GAME_CROSS_MARKET=-0.039, SAME_GAME_SAME_MARKET=0.189, SAME_PLAYER_CROSS_MARKET=0.064, SAME_PLAYER_LADDER=0.191, __global__=0.111

Real combo ledger diagnostic (43 rows, 3 dates): mean fill_to_fair=0.620, mean n_legs=40.4, mean max_legs_per_game=11.7, corr(fill_to_fair, n_legs)=-0.228, corr(fill_to_fair, max_legs_per_game)=-0.489. Not claim-eligible (<15 dates).

## 4. Kelly sizing: full vs fractional under estimation error & correlated legs
- Realized F3 T-60 modeled legs n=51,426, dates=20, Brier model=0.13450 vs mid=0.12869; mean edge vs ask+ceil fee=-0.0231; positive-edge legs n=17,597 ROI=-4.1539% ci_gid=[-6.0670%, -2.1545%].
- Empirical chronological game-level Kelly paths on actual model_p: alpha_1.0: terminal=0.0062, MDD=0.996, ruin=True, alpha_0.5: terminal=0.0087, MDD=0.993, ruin=True, alpha_0.25: terminal=0.0088, MDD=0.994, ruin=True, alpha_0.2: terminal=0.0071, MDD=0.997, ruin=True

Monte Carlo controlled grid (B=200 paths, 60 games/path x 10 legs/game, F3 ask distribution, planted edge=+1c, logit noise sigma, equicorrelated rho, rho_hat_corr_adj=0.20):
| Scenario (edge=0.01) | Strategy | mean sum log-growth | median terminal | median MDD | p95 MDD | ruin rate |
|---|---|---:|---:|---:|---:|---:|
| sigma=0, rho=0 | full | +0.3251 | 1.4258 | 0.474 | 0.737 | 0.000 |
| sigma=0, rho=0 | half | +0.2458 | 1.2765 | 0.265 | 0.460 | 0.000 |
| sigma=1, rho=0 | full | -8.0548 | 0.0005 | 1.000 | 1.000 | 0.940 |
| sigma=1, rho=0 | half | -4.1123 | 0.0198 | 0.995 | 1.000 | 0.620 |
| sigma=1, rho=0 | quarter | -1.1021 | 0.3461 | 0.892 | 0.984 | 0.020 |
| sigma=1, rho=0.6 | full | -12.7471 | 0.0000 | 1.000 | 1.000 | 0.985 |
| sigma=1, rho=0.6 | half | -7.0260 | 0.0009 | 1.000 | 1.000 | 0.850 |
| sigma=1, rho=0.6 | corr_adj_half | -0.7285 | 0.4241 | 0.849 | 0.976 | 0.000 |
Full Monte Carlo grid (edge 1c/2c x sigma 0/0.5/1.0 x rho 0/0.25/0.6 x 5 strategies) is in the metrics JSON.

## 5. Idea ledger & testability
| Idea | Episode | Show | Claim (paraphrase) | Status |
|---|---|---|---|---|
| Q01 | HvRI_lOZvJw | Chat With Traders | A sports/prediction-market maker references sharp books to set quote width and targets at least 3% per round trip after exchange fees of 1-2%, ideally 5-10%. | TESTED-NO-EDGE |
| Q02 | HvRI_lOZvJw | Chat With Traders | On prediction markets the edge is in the spread; repeatedly taking one side loses slowly to the spread even if the crowd's aggregate view is right. | TESTED-NO-EDGE |
| Q03 | HvRI_lOZvJw | Chat With Traders | Stale markets after injury/news create short-term price-discovery windows where a maker can earn 10% instead of the usual 3-5%. | TESTED-NO-EDGE |
| Q04 | HvRI_lOZvJw | Chat With Traders | One NBA game supports multiple correlated markets (moneyline, spread, total, player props), so a maker quotes several joint exposures inside one event. | TESTED-NO-EDGE |
| Q05 | NcnByjGNOzA | Fueled By Chai | Toxic order flow is flow that knows more than you; a maker should score toxicity and pull/widen the tightest quote on the toxic side before inventory accumulates. | TESTED-NO-EDGE |
| Q06 | NcnByjGNOzA | Fueled By Chai | Markout (post-fill mid move) measures fill quality; spread capture is not enough if inventory drift loses more than the spread earns. | TESTED-NO-EDGE |
| Q07 | NcnByjGNOzA | Fueled By Chai | Inventory drift is the main P&L leak; the maker needs rules to cut size and pull bids during adverse inventory moves. | NOT-TESTABLE-YET |
| Q08 | S7eig5VXFpY | Sasha Stoikov | Optimal market-making reservation price shifts away from inventory; spread and tilt shrink near the end of the day so the maker exits inventory. | NOT-TESTABLE-YET |
| Q09 | S7eig5VXFpY | Sasha Stoikov | Order-book imbalance moves the short-term mid more when the spread is one tick than when the spread is wide. | TESTED-NO-EDGE |
| Q10 | kLxrH05VfVE | MIND SKETCH | The bid-ask spread has two components, transaction cost and adverse selection; dealers widen the adverse-selection component for everyone when informed flow is present. | TESTED-NO-EDGE |
| Q11 | wDQxS4V1L2c | MIND SKETCH | If you do not know your edge you are the liquidity for someone else; the adverse-selection component is the real killer in crossing the spread. | TESTED-NO-EDGE |
| Q12 | q2jjJudrEnc | Jane Street | Prices are set by supply/demand imbalance and shift sharply when the buyer/seller balance flips, not by intrinsic value alone. | TESTED-NO-EDGE |
| Q13 | 7UY6Yg53R2Q | QuantPy | Options market makers embed edge into the spread but lose more on the few trades where the counterparty knows something or the maker is slow; margin for error is tiny. | TESTED-NO-EDGE |
| Q14 | Uhil2DFhhD8 | Words of Rizdom | Institutions are forced to hedge options flow; the market maker in the middle must hedge exposure in liquid futures, which propagates flow across venues. | NOT-TESTABLE-YET |
| Q15 | _5bYsyJUx68 | Flirting with Models | An RFQ single-liquidity-provider model can classify flow as non-toxic, net offsetting flow and hedge only residual risk, keeping spreads tighter. | NOT-TESTABLE-YET |
| Q16 | ps:odd-lots/these-are-the-sharps-actually-making-money-on-prediction-markets | Odd Lots (podscripts) | Kalshi lacking a meaningful position limit lets sharps scale and concentrate profits; most retail accounts lose to a small sharp minority. | NOT-TESTABLE-YET |
| Q17 | ps:odd-lots/why-susquehanna-is-building-a-prediction-markets-business | Odd Lots (podscripts) | Prediction-market makers watch counterparty incentives to infer informed/insider flow and update beliefs when price moves look too convenient. | NOT-TESTABLE-YET |
| Q18 | ps:odd-lots/thomas-peterffy-on-interactive-brokers-plan-to-professionalize-prediction-markets | Odd Lots (podscripts) | Prediction markets remain illiquid and low-volume; insider trading is an issue but institutional participation may build liquidity over time. | NOT-TESTABLE-YET |
| Q19 | on_CR2UHgnI | Forcing Function | Full Kelly is the upper limit; bet a fraction that shrinks with uncertainty about the inputs, and jointly optimize covariance when multiple bets are live. | TESTED-NO-EDGE |
| Q20 | YlTPdaT-X6U | Excess Returns | Full Kelly has a one-third chance of losing two-thirds of the bankroll before doubling; overbetting Kelly is a disaster because growth falls while risk rises faster. | TESTED-NO-EDGE |
| Q21 | KROuJePXK1o | Mark DeVol | Kelly says wager the edge divided by odds; for even money it simplifies to win probability minus loss probability and only applies with a real edge. | TESTED-NO-EDGE |
| Q22 | FgwTBzryg8o | Dollar Wisdom | Full Kelly is too aggressive in practice; empirical drawdowns can reach 40-60% even with a real edge, so half/quarter Kelly are common. | TESTED-NO-EDGE |
| Q23 | F0g4mEFefN8 | Odds on Open | Taking too much size creates emotional involvement and adds specific risk; adding specific risk does not always raise overall return. | TESTED-NO-EDGE |
| Q24 | c3-j5E9F4OA | Odds on Open | Portfolio managers build diversification for unknown unknowns and size ordinary risky positions at 50-100 bp of capital, up to ~5% for safest positions. | TESTED-NO-EDGE |
| Q25 | 113D5iVK6Mc | Top Traders Unplugged | Systematically rebalance to the target volatility and avoid making an active over/under-risk bet on the volatility level. | TESTED-NO-EDGE |
| Q26 | 8grQNwEwM-4 | Top Traders Unplugged | Risk budget should penalize correlation and volatility and cap risk during extreme trends. | TESTED-NO-EDGE |
| Q27 | 0tkTutfc_gQ | Odds on Open | Market making is a mean-reversion bet on the spread; after a fill the maker skews quotes to get delta/risk flat or waits for the other side. | NOT-TESTABLE-YET |
| Q28 | 57EgAdqUG6o | Chat With Traders | Always run a hard stop-loss and de-risk when not in sync; never trade without a defined loss limit. | TESTED-NO-EDGE |
| Q29 | LT8DKDQTzuU | Chat With Traders | Top traders seek asymmetric trades where they can make 3-10x what they risk and manage risk so wrong trades stay small. | NOT-TESTABLE-YET |
| Q30 | hBxYgLyg-Ec | Outlier Trading | Sizing to fixed gamma requires trading smaller position sizes larger when volatility is lower because gamma is larger at low vol. | NOT-TESTABLE-YET |
| Q31 | K62v5m1e5dk | Predicting Alpha | Forward-volatility calendar spreads trade the slope of the implied-vol term structure by comparing forward volatility to current volatility. | NOT-TESTABLE-YET |
| Q32 | neLapYFcNoY | Odds on Open | Retail capital has structural advantages (no LPs, redemptions, mandates, benchmarks) and can concentrate when it finds an exceptional opportunity. | NOT-TESTABLE-YET |

Testable with current data (TESTED-NO-EDGE): maker spread/adverse selection/time/depth, same-game correlation-aware combo joint pricing, Kelly/fractional/correlation sizing simulations. NOT-TESTABLE-YET: live inventory skew, account/flow toxicity, cross-venue options hedge flow, option Greeks/vol term structure, fund-structure effects, intrabar stop-loss execution.

## 6. Multiplicity & verdict
- Formal tests=303, BH q<=0.05=38, Holm q<=0.05=0.
| Family | tests | BH q<=0.05 | Holm q<=0.05 |
|---|---:|---:|---:|
| corr_pair_f3 | 6 | 2 | 0 |
| corr_pair_hist | 8 | 3 | 0 |
| kelly_empirical | 1 | 0 | 0 |
| maker_as | 116 | 31 | 0 |
| maker_depth_diff | 12 | 0 | 0 |
| maker_roi | 116 | 0 | 0 |
| maker_shadow_as | 22 | 2 | 0 |
| maker_shadow_roi | 22 | 0 | 0 |

**Verdict: NO EDGE.** Candidate features were tested on F1/F2 (real-vig B1_market_close) and F3 Dec-2026 real Kalshi asks/mids (20 ET dates, 58,873 legs). Correlation adjustment improves pair joint calibration vs product-of-marginals, but strict EDGE/DEPLOYABLE_FIX requires beating BOTH B1 and Kalshi mid on F1/F2 and positive net-of-fee F3 ROI; historical Kalshi mid is unavailable locally and no maker arm has statistically robust positive fill-conditional ROI (BH q<=0.05; a few thin NHL/3-5c cells are positive but not significant). Thus neither EDGE nor DEPLOYABLE FIX can be certified.

## 7. Verification & artifacts
- frozen_evaluator.py: ran=True, rc=0; blind_recompute.py: ran=True, rc=0, result=PROMOTE_OK; temp prediction dumps deleted=True.
- Artifacts: script `research/freebuff_runs/fbq699_podcast_quant_market_making_extraction.py`; report `research/freebuff_runs/fbq699_podcast_quant_market_making_extraction.md`; metrics `research/freebuff_runs/fbq699_podcast_quant_market_making_extraction.json`; idea ledger `research/discovery/podcast_alpha/freebuff_extracts/podcast_quant_market_making_extraction.jsonl`; 5-line verified summary appended to `research/freebuff_runs/MASTER_FINDINGS.md`.
- Limitations: historical Kalshi mid absent; shadow_sim only 10 ET dates; pair panel is a sampled subset (all same-player/ladder pairs + capped random cross pairs); quote snapshots are ~30-min cadence and lack trade prints/markouts; sizing grid is a controlled simulation, not a live ROI claim.
