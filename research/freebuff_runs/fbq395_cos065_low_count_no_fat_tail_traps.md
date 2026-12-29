# FBQ-395 / CoS-065 Track 3 #1: Discrete Low-Count NO-Side Fat-Tail Traps

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## Objective

Test whether low-count discrete player props (4+ AST NO, 2+/3+ 3PM NO, 3+ NHL SOG NO) show right-tail overdispersion and whether causal Empirical-Bayes NB/ZINB/Hurdle dispersion models predict `>=80%`/`>=90%` NO bust traps, cut bust rate, beat closing market B1 tail Brier/log-loss, and earn positive real-ask taker or fill-conditional maker ROI on Dec-2026 F3.

## Data & Guardrails

- Historical real-vig NO legs (odds_hist.db `?mode=ro` book consensus closing, >=2 books; no synthetic `translated_main_fair` rows): n=62209, dates=514, gids=1568; Nov 28-29 excluded (4009 rows).
- Named trap lines: n=17184; ask in [0.80,0.96]: n=536; ask in [0.90,0.96]: n=203.
- Dec-2026 F3 real Kalshi (`quote_time_log` snapshots + `results.jsonl`): results rows=28643, unique tickers=28643; target-series settled binary legs=10654 on 16 ET slate dates (2026-12-03..2026-12-22); DNP scalar settlements excluded; spread<=0.05; band80_96=4806, band90_96=2117.
- Maker sim: `shadow_quotes.db` read-only (`?mode=ro`), matched tickers=2392, quotes rows=442605.
- F1 (`2023-24 -> 2024-25`) and F2 (`2023-24..2024-25 -> 2025-26`) expanding walk-forward, zero gid overlap; F3 zero-refit. Causal features use only strictly earlier dates per player. B=1000 game/date clustered bootstrap; BH+Holm per family.

## 1. Count Dispersion (Player-Game History)

| Sport|Market | n | mean | var | Var/Mean | zero mass | Var/Mean>1.5 |
|---|---:|---:|---:|---:|---:|---:|
| NBA|ast | 14235 | 3.370 | 6.838 | 2.029 | 0.100 | True |
| NBA|reb | 16085 | 4.373 | 8.087 | 1.849 | 0.043 | True |
| NBA|tpm | 16164 | 1.701 | 2.583 | 1.519 | 0.265 | True |
| NHL|player_points | 4431 | 0.683 | 0.725 | 1.061 | 0.517 | False |
| NHL|player_shots_on_goal | 4064 | 2.301 | 2.879 | 1.251 | 0.127 | False |

### Named / supplementary target lines (causal EB features)

| Target | n | mean ask | mean fair | realized hit | bust rate | median EB Var/Mean | mean EB zero |
|---|---:|---:|---:|---:|---:|---:|---:|
| target|NBA|ast|3.5 | 2881 | 0.544 | 0.509 | 0.520 | 0.480 | 1.596 | 0.085 |
| target|NBA|tpm|1.5 | 8236 | 0.553 | 0.518 | 0.547 | 0.453 | 1.277 | 0.257 |
| target|NBA|tpm|2.5 | 4099 | 0.572 | 0.536 | 0.557 | 0.443 | 1.224 | 0.174 |
| target|NHL|player_shots_on_goal|2.5 | 1968 | 0.563 | 0.527 | 0.555 | 0.445 | 1.110 | 0.106 |
| target|NHL|player_points|0.5 | 4170 | 0.543 | 0.509 | 0.526 | 0.474 | 0.997 | 0.527 |
| target|NBA|reb|3.5 | 4536 | 0.536 | 0.502 | 0.521 | 0.479 | 1.756 | 0.043 |

## 2. OOS Tail Metrics vs Closing Market B1 (Historical F1/F2)

### F1 (n_train=23164, n_test=19915, gid_overlap=0, date_overlap=0)

| Group | n | mean ask | realized hit | realized-ask | bust | Model | mean p_cal | Brier | LogLoss |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| all | 19915 | 0.5444 | 0.5274 | -0.0169 | 0.4726 | B1 | 0.5097 | 0.24297 | 0.67886 |
| all | 19915 | 0.5444 | 0.5274 | -0.0169 | 0.4726 | NB | 0.5294 | 0.24252 | 0.67794 |
| all | 19915 | 0.5444 | 0.5274 | -0.0169 | 0.4726 | ZINB | 0.5295 | 0.24253 | 0.67795 |
| all | 19915 | 0.5444 | 0.5274 | -0.0169 | 0.4726 | HURDLE | 0.5297 | 0.24254 | 0.67798 |
| all | 19915 | 0.5444 | 0.5274 | -0.0169 | 0.4726 | ENS | 0.5286 | 0.24244 | 0.67778 |
| named_traps | 5509 | 0.5591 | 0.5406 | -0.0185 | 0.4594 | B1 | 0.5237 | 0.24172 | 0.67637 |
| named_traps | 5509 | 0.5591 | 0.5406 | -0.0185 | 0.4594 | NB | 0.5466 | 0.24137 | 0.67562 |
| named_traps | 5509 | 0.5591 | 0.5406 | -0.0185 | 0.4594 | ZINB | 0.5466 | 0.24138 | 0.67564 |
| named_traps | 5509 | 0.5591 | 0.5406 | -0.0185 | 0.4594 | HURDLE | 0.5467 | 0.24140 | 0.67568 |
| named_traps | 5509 | 0.5591 | 0.5406 | -0.0185 | 0.4594 | ENS | 0.5463 | 0.24131 | 0.67549 |
| target_lines | 8387 | 0.5545 | 0.5323 | -0.0222 | 0.4677 | B1 | 0.5196 | 0.24260 | 0.67817 |
| target_lines | 8387 | 0.5545 | 0.5323 | -0.0222 | 0.4677 | NB | 0.5405 | 0.24241 | 0.67777 |
| target_lines | 8387 | 0.5545 | 0.5323 | -0.0222 | 0.4677 | ZINB | 0.5403 | 0.24241 | 0.67777 |
| target_lines | 8387 | 0.5545 | 0.5323 | -0.0222 | 0.4677 | HURDLE | 0.5405 | 0.24243 | 0.67781 |
| target_lines | 8387 | 0.5545 | 0.5323 | -0.0222 | 0.4677 | ENS | 0.5408 | 0.24235 | 0.67764 |
| band80_96 | 78 | 0.8248 | 0.8205 | -0.0043 | 0.1795 | B1 | 0.7709 | 0.14963 | 0.47750 |
| band80_96 | 78 | 0.8248 | 0.8205 | -0.0043 | 0.1795 | NB | 0.7815 | 0.14906 | 0.47586 |
| band80_96 | 78 | 0.8248 | 0.8205 | -0.0043 | 0.1795 | ZINB | 0.7832 | 0.14903 | 0.47578 |
| band80_96 | 78 | 0.8248 | 0.8205 | -0.0043 | 0.1795 | HURDLE | 0.7843 | 0.14888 | 0.47534 |
| band80_96 | 78 | 0.8248 | 0.8205 | -0.0043 | 0.1795 | ENS | 0.7751 | 0.14947 | 0.47704 |
| band_lt80 | 19837 | 0.5433 | 0.5263 | -0.0170 | 0.4737 | B1 | 0.5087 | 0.24334 | 0.67965 |
| band_lt80 | 19837 | 0.5433 | 0.5263 | -0.0170 | 0.4737 | NB | 0.5284 | 0.24289 | 0.67873 |
| band_lt80 | 19837 | 0.5433 | 0.5263 | -0.0170 | 0.4737 | ZINB | 0.5285 | 0.24290 | 0.67874 |
| band_lt80 | 19837 | 0.5433 | 0.5263 | -0.0170 | 0.4737 | HURDLE | 0.5287 | 0.24291 | 0.67878 |
| band_lt80 | 19837 | 0.5433 | 0.5263 | -0.0170 | 0.4737 | ENS | 0.5277 | 0.24281 | 0.67857 |

### F2 (n_train=43079, n_test=19130, gid_overlap=0, date_overlap=0)

| Group | n | mean ask | realized hit | realized-ask | bust | Model | mean p_cal | Brier | LogLoss |
|---|---:|---:|---:|---:|---:|---|---:|---:|---:|
| all | 19130 | 0.5464 | 0.5347 | -0.0117 | 0.4653 | B1 | 0.5114 | 0.24344 | 0.67987 |
| all | 19130 | 0.5464 | 0.5347 | -0.0117 | 0.4653 | NB | 0.5276 | 0.24300 | 0.67896 |
| all | 19130 | 0.5464 | 0.5347 | -0.0117 | 0.4653 | ZINB | 0.5277 | 0.24300 | 0.67896 |
| all | 19130 | 0.5464 | 0.5347 | -0.0117 | 0.4653 | HURDLE | 0.5277 | 0.24301 | 0.67899 |
| all | 19130 | 0.5464 | 0.5347 | -0.0117 | 0.4653 | ENS | 0.5270 | 0.24304 | 0.67904 |
| named_traps | 5616 | 0.5631 | 0.5493 | -0.0137 | 0.4507 | B1 | 0.5271 | 0.24066 | 0.67421 |
| named_traps | 5616 | 0.5631 | 0.5493 | -0.0137 | 0.4507 | NB | 0.5462 | 0.24013 | 0.67309 |
| named_traps | 5616 | 0.5631 | 0.5493 | -0.0137 | 0.4507 | ZINB | 0.5461 | 0.24013 | 0.67309 |
| named_traps | 5616 | 0.5631 | 0.5493 | -0.0137 | 0.4507 | HURDLE | 0.5460 | 0.24013 | 0.67309 |
| named_traps | 5616 | 0.5631 | 0.5493 | -0.0137 | 0.4507 | ENS | 0.5453 | 0.24009 | 0.67301 |
| target_lines | 8333 | 0.5583 | 0.5484 | -0.0099 | 0.4516 | B1 | 0.5229 | 0.24243 | 0.67781 |
| target_lines | 8333 | 0.5583 | 0.5484 | -0.0099 | 0.4516 | NB | 0.5393 | 0.24195 | 0.67681 |
| target_lines | 8333 | 0.5583 | 0.5484 | -0.0099 | 0.4516 | ZINB | 0.5391 | 0.24196 | 0.67684 |
| target_lines | 8333 | 0.5583 | 0.5484 | -0.0099 | 0.4516 | HURDLE | 0.5391 | 0.24198 | 0.67686 |
| target_lines | 8333 | 0.5583 | 0.5484 | -0.0099 | 0.4516 | ENS | 0.5396 | 0.24191 | 0.67673 |
| band_lt80 | 19115 | 0.5461 | 0.5344 | -0.0117 | 0.4656 | B1 | 0.5112 | 0.24353 | 0.68008 |
| band_lt80 | 19115 | 0.5461 | 0.5344 | -0.0117 | 0.4656 | NB | 0.5274 | 0.24309 | 0.67916 |
| band_lt80 | 19115 | 0.5461 | 0.5344 | -0.0117 | 0.4656 | ZINB | 0.5275 | 0.24309 | 0.67917 |
| band_lt80 | 19115 | 0.5461 | 0.5344 | -0.0117 | 0.4656 | HURDLE | 0.5275 | 0.24311 | 0.67920 |
| band_lt80 | 19115 | 0.5461 | 0.5344 | -0.0117 | 0.4656 | ENS | 0.5268 | 0.24313 | 0.67924 |

### Primary score tests (positive = model better than B1)

| Fold | Group | Model | Metric | Cluster | n | diff | CI95 | p | BH q |
|---|---|---|---|---|---:|---:|---|---:|---:|
| F1 | band80_96 | NB | brier | game | 78 | +0.00058 | [-0.00170, +0.00251] | 0.5594 | 0.8172 |
| F1 | band80_96 | NB | brier | date | 78 | +0.00058 | [-0.00183, +0.00257] | 0.6314 | 0.8172 |
| F1 | band80_96 | NB | log_loss | game | 78 | +0.00164 | [-0.00481, +0.00721] | 0.5714 | 0.8172 |
| F1 | band80_96 | NB | log_loss | date | 78 | +0.00164 | [-0.00516, +0.00738] | 0.6394 | 0.8172 |
| F1 | band80_96 | ZINB | brier | game | 78 | +0.00061 | [-0.00206, +0.00289] | 0.6094 | 0.8172 |
| F1 | band80_96 | ZINB | brier | date | 78 | +0.00061 | [-0.00229, +0.00298] | 0.6873 | 0.8172 |
| F1 | band80_96 | ZINB | log_loss | game | 78 | +0.00172 | [-0.00604, +0.00821] | 0.6334 | 0.8172 |
| F1 | band80_96 | ZINB | log_loss | date | 78 | +0.00172 | [-0.00664, +0.00854] | 0.7013 | 0.8172 |
| F1 | band80_96 | HURDLE | brier | game | 78 | +0.00076 | [-0.00208, +0.00318] | 0.5534 | 0.8172 |
| F1 | band80_96 | HURDLE | brier | date | 78 | +0.00076 | [-0.00231, +0.00326] | 0.6114 | 0.8172 |
| F1 | band80_96 | HURDLE | log_loss | game | 78 | +0.00216 | [-0.00599, +0.00907] | 0.5594 | 0.8172 |
| F1 | band80_96 | HURDLE | log_loss | date | 78 | +0.00216 | [-0.00672, +0.00937] | 0.6214 | 0.8172 |
| F1 | band80_96 | ENS | brier | game | 78 | +0.00017 | [-0.00121, +0.00135] | 0.7992 | 0.8172 |
| F1 | band80_96 | ENS | brier | date | 78 | +0.00017 | [-0.00109, +0.00131] | 0.7992 | 0.8172 |
| F1 | band80_96 | ENS | log_loss | game | 78 | +0.00047 | [-0.00354, +0.00391] | 0.8072 | 0.8172 |
| F1 | band80_96 | ENS | log_loss | date | 78 | +0.00047 | [-0.00317, +0.00380] | 0.8172 | 0.8172 |

## 3. Bust-Rate Reduction in >=80% / >=90% NO Bands

**Sample limitation:** historical OOS high-NO bands are thin because high-price NO alt lines (e.g., 0.5 lines) cluster in 2023-24 (training). F1 test band80 n=78, band90 n=0; F2 test band80 n=15, band90 n=0 (cells with n<30 are not estimated). F3 contributes 4806 band80 and 2117 band90 legs.

Gate keeps the safest half of NO legs ranked by model p_NO within each band (top-50% median split); reduction = bust_all - bust_gated.

| Fold | Group | Model | n | n_gated | coverage | bust_all | bust_gated | reduction | CI95 | BH q |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---:|
| F1 | band80_96 | NB | 78 | 39 | 0.500 | 0.1795 | 0.1795 | +0.00000 | [-0.07937, +0.08626] | 0.4925 |
| F1 | band80_96 | NB | 78 | 39 | 0.500 | 0.1795 | 0.1795 | +0.00000 | [-0.08169, +0.07657] | 0.4925 |
| F1 | band80_96 | ZINB | 78 | 39 | 0.500 | 0.1795 | 0.1538 | +0.02564 | [-0.05936, +0.10556] | 0.4076 |
| F1 | band80_96 | ZINB | 78 | 39 | 0.500 | 0.1795 | 0.1538 | +0.02564 | [-0.05383, +0.10776] | 0.4076 |
| F1 | band80_96 | HURDLE | 78 | 39 | 0.500 | 0.1795 | 0.1538 | +0.02564 | [-0.05424, +0.10597] | 0.4076 |
| F1 | band80_96 | HURDLE | 78 | 39 | 0.500 | 0.1795 | 0.1538 | +0.02564 | [-0.05169, +0.09803] | 0.4076 |
| F1 | band80_96 | ENS | 78 | 39 | 0.500 | 0.1795 | 0.1538 | +0.02564 | [-0.05221, +0.10514] | 0.4076 |
| F1 | band80_96 | ENS | 78 | 39 | 0.500 | 0.1795 | 0.1538 | +0.02564 | [-0.06041, +0.12089] | 0.4076 |

### Dispersion bucket contrast (high EB Var/Mean vs low)

| Fold | Group | high n | high bust | low n | low bust |
|---|---|---:|---:|---:|---:|
| F1 | named_traps | 1340 | 0.46940298507462686 | 4169 | 0.4562245142720077 |
| F1 | band80_96 | 17 | 0.11764705882352944 | 61 | 0.19672131147540983 |
| F2 | named_traps | 1171 | 0.44321093082835183 | 4445 | 0.4526434195725534 |
| F2 | band80_96 | 2 | 0.0 | 13 | 0.15384615384615385 |

## 4. Historical Real-Vig Taker ROI (selection: p_model > ask + ceil fee)

| Fold | Model | Cluster | n_sel | coverage | hit_rate | mean_ask | ROI | CI95 | BH q |
|---|---|---|---:|---:|---:|---:|---:|---|---:|
| F2 | ENS | game | 38 | 0.002 | 0.4211 | 0.5287 | -0.2414 | [-0.55320, +0.06991] | 0.1199 |
| F2 | ENS | date | 38 | 0.002 | 0.4211 | 0.5287 | -0.2414 | [-0.52759, +0.03871] | 0.1199 |

Historical maker ROI is not claimed (no historical adverse-selection tape); maker claims use only the F3 `shadow_quotes.db` fill-conditional simulation.

## 5. Dec-2026 F3 Real Kalshi (zero-refit)

### all (n=10654, mean ask=0.6534, realized hit=0.6424, realized-ask=-0.0110, bust=0.3576)

| Model | mean p_cal | Brier | LogLoss | mean p - ask |
|---|---:|---:|---:|---:|
| B1 | 0.6437 | 0.13154 | 0.42364 | -0.0097 |
| NB | 0.6589 | 0.13185 | 0.42490 | +0.0055 |
| ZINB | 0.6588 | 0.13184 | 0.42486 | +0.0054 |
| HURDLE | 0.6588 | 0.13183 | 0.42482 | +0.0054 |
| ENS | 0.6591 | 0.13185 | 0.42489 | +0.0057 |

### named_traps (n=1780, mean ask=0.6753, realized hit=0.6618, realized-ask=-0.0135, bust=0.3382)

| Model | mean p_cal | Brier | LogLoss | mean p - ask |
|---|---:|---:|---:|---:|
| B1 | 0.6653 | 0.14454 | 0.45392 | -0.0100 |
| NB | 0.6832 | 0.14501 | 0.45504 | +0.0079 |
| ZINB | 0.6831 | 0.14499 | 0.45499 | +0.0078 |
| HURDLE | 0.6831 | 0.14497 | 0.45493 | +0.0078 |
| ENS | 0.6829 | 0.14511 | 0.45529 | +0.0076 |

### band80_96 (n=4806, mean ask=0.8842, realized hit=0.8766, realized-ask=-0.0076, bust=0.1234)

| Model | mean p_cal | Brier | LogLoss | mean p - ask |
|---|---:|---:|---:|---:|
| B1 | 0.8743 | 0.10617 | 0.36447 | -0.0099 |
| NB | 0.8945 | 0.10655 | 0.36646 | +0.0103 |
| ZINB | 0.8943 | 0.10654 | 0.36639 | +0.0100 |
| HURDLE | 0.8940 | 0.10653 | 0.36632 | +0.0098 |
| ENS | 0.8948 | 0.10655 | 0.36652 | +0.0106 |

### band90_96 (n=2117, mean ask=0.9278, realized hit=0.9169, realized-ask=-0.0110, bust=0.0831)

| Model | mean p_cal | Brier | LogLoss | mean p - ask |
|---|---:|---:|---:|---:|
| B1 | 0.9172 | 0.07590 | 0.28440 | -0.0106 |
| NB | 0.9331 | 0.07617 | 0.28650 | +0.0052 |
| ZINB | 0.9328 | 0.07616 | 0.28641 | +0.0050 |
| HURDLE | 0.9326 | 0.07615 | 0.28634 | +0.0048 |
| ENS | 0.9333 | 0.07618 | 0.28663 | +0.0055 |

### F3 score tests vs B1

| Group | Model | Metric | Cluster | n | diff | CI95 | p | BH q |
|---|---|---|---|---:|---:|---|---:|---:|
| all | NB | brier | game | 10654 | -0.00031 | [-0.00070, +0.00010] | 0.1279 | 0.1992 |
| all | NB | brier | date | 10654 | -0.00031 | [-0.00073, +0.00003] | 0.0899 | 0.1985 |
| all | NB | log_loss | game | 10654 | -0.00125 | [-0.00270, +0.00024] | 0.0819 | 0.1985 |
| all | NB | log_loss | date | 10654 | -0.00125 | [-0.00286, +0.00015] | 0.0939 | 0.1985 |
| all | ZINB | brier | game | 10654 | -0.00030 | [-0.00069, +0.00010] | 0.1339 | 0.1992 |
| all | ZINB | brier | date | 10654 | -0.00030 | [-0.00072, +0.00003] | 0.0939 | 0.1985 |
| all | ZINB | log_loss | game | 10654 | -0.00122 | [-0.00263, +0.00027] | 0.0879 | 0.1985 |
| all | ZINB | log_loss | date | 10654 | -0.00122 | [-0.00277, +0.00016] | 0.0939 | 0.1985 |
| all | HURDLE | brier | game | 10654 | -0.00029 | [-0.00068, +0.00010] | 0.1419 | 0.2063 |
| all | HURDLE | brier | date | 10654 | -0.00029 | [-0.00070, +0.00003] | 0.0979 | 0.1985 |
| all | HURDLE | log_loss | game | 10654 | -0.00118 | [-0.00258, +0.00029] | 0.0899 | 0.1985 |
| all | HURDLE | log_loss | date | 10654 | -0.00118 | [-0.00267, +0.00016] | 0.0939 | 0.1985 |
| all | ENS | brier | game | 10654 | -0.00031 | [-0.00071, +0.00011] | 0.1339 | 0.1992 |
| all | ENS | brier | date | 10654 | -0.00031 | [-0.00075, +0.00004] | 0.1079 | 0.1985 |
| all | ENS | log_loss | game | 10654 | -0.00125 | [-0.00273, +0.00031] | 0.0979 | 0.1985 |
| all | ENS | log_loss | date | 10654 | -0.00125 | [-0.00290, +0.00024] | 0.1079 | 0.1985 |
| named_traps | NB | brier | game | 1780 | -0.00047 | [-0.00129, +0.00036] | 0.2537 | 0.2800 |
| named_traps | NB | brier | date | 1780 | -0.00047 | [-0.00087, +0.00008] | 0.0799 | 0.1985 |
| named_traps | NB | log_loss | game | 1780 | -0.00112 | [-0.00365, +0.00142] | 0.3756 | 0.3816 |
| named_traps | NB | log_loss | date | 1780 | -0.00112 | [-0.00227, +0.00017] | 0.0859 | 0.1985 |
| named_traps | ZINB | brier | game | 1780 | -0.00045 | [-0.00125, +0.00037] | 0.2617 | 0.2839 |
| named_traps | ZINB | brier | date | 1780 | -0.00045 | [-0.00084, +0.00008] | 0.0879 | 0.1985 |
| named_traps | ZINB | log_loss | game | 1780 | -0.00108 | [-0.00356, +0.00143] | 0.3756 | 0.3816 |
| named_traps | ZINB | log_loss | date | 1780 | -0.00108 | [-0.00219, +0.00021] | 0.0879 | 0.1985 |
| named_traps | HURDLE | brier | game | 1780 | -0.00042 | [-0.00121, +0.00038] | 0.2917 | 0.3061 |
| named_traps | HURDLE | brier | date | 1780 | -0.00042 | [-0.00081, +0.00012] | 0.1039 | 0.1985 |
| named_traps | HURDLE | log_loss | game | 1780 | -0.00101 | [-0.00350, +0.00149] | 0.4096 | 0.4096 |
| named_traps | HURDLE | log_loss | date | 1780 | -0.00101 | [-0.00214, +0.00027] | 0.1079 | 0.1985 |
| named_traps | ENS | brier | game | 1780 | -0.00056 | [-0.00140, +0.00028] | 0.1598 | 0.2273 |
| named_traps | ENS | brier | date | 1780 | -0.00056 | [-0.00101, -0.00000] | 0.0519 | 0.1985 |
| named_traps | ENS | log_loss | game | 1780 | -0.00137 | [-0.00400, +0.00122] | 0.2817 | 0.3005 |
| named_traps | ENS | log_loss | date | 1780 | -0.00137 | [-0.00260, -0.00004] | 0.0480 | 0.1985 |
| band80_96 | NB | brier | game | 4806 | -0.00039 | [-0.00088, +0.00009] | 0.1099 | 0.1985 |
| band80_96 | NB | brier | date | 4806 | -0.00039 | [-0.00091, +0.00019] | 0.1818 | 0.2364 |
| band80_96 | NB | log_loss | game | 4806 | -0.00199 | [-0.00426, +0.00044] | 0.0899 | 0.1985 |
| band80_96 | NB | log_loss | date | 4806 | -0.00199 | [-0.00443, +0.00061] | 0.1179 | 0.1985 |
| band80_96 | ZINB | brier | game | 4806 | -0.00037 | [-0.00086, +0.00009] | 0.1159 | 0.1985 |
| band80_96 | ZINB | brier | date | 4806 | -0.00037 | [-0.00089, +0.00019] | 0.1898 | 0.2364 |
| band80_96 | ZINB | log_loss | game | 4806 | -0.00192 | [-0.00414, +0.00046] | 0.0919 | 0.1985 |
| band80_96 | ZINB | log_loss | date | 4806 | -0.00192 | [-0.00431, +0.00063] | 0.1279 | 0.1992 |
| band80_96 | HURDLE | brier | game | 4806 | -0.00037 | [-0.00085, +0.00010] | 0.1179 | 0.1985 |
| band80_96 | HURDLE | brier | date | 4806 | -0.00037 | [-0.00087, +0.00020] | 0.1898 | 0.2364 |
| band80_96 | HURDLE | log_loss | game | 4806 | -0.00186 | [-0.00404, +0.00047] | 0.0959 | 0.1985 |
| band80_96 | HURDLE | log_loss | date | 4806 | -0.00186 | [-0.00418, +0.00065] | 0.1339 | 0.1992 |
| band80_96 | ENS | brier | game | 4806 | -0.00039 | [-0.00089, +0.00009] | 0.1119 | 0.1985 |
| band80_96 | ENS | brier | date | 4806 | -0.00039 | [-0.00092, +0.00020] | 0.1938 | 0.2364 |
| band80_96 | ENS | log_loss | game | 4806 | -0.00205 | [-0.00438, +0.00041] | 0.0899 | 0.1985 |
| band80_96 | ENS | log_loss | date | 4806 | -0.00205 | [-0.00453, +0.00055] | 0.1159 | 0.1985 |
| band90_96 | NB | brier | game | 2117 | -0.00027 | [-0.00069, +0.00014] | 0.2258 | 0.2602 |
| band90_96 | NB | brier | date | 2117 | -0.00027 | [-0.00059, +0.00003] | 0.0819 | 0.1985 |
| band90_96 | NB | log_loss | game | 2117 | -0.00210 | [-0.00511, +0.00085] | 0.1818 | 0.2364 |
| band90_96 | NB | log_loss | date | 2117 | -0.00210 | [-0.00463, +0.00005] | 0.0539 | 0.1985 |
| band90_96 | ZINB | brier | game | 2117 | -0.00026 | [-0.00067, +0.00015] | 0.2318 | 0.2602 |
| band90_96 | ZINB | brier | date | 2117 | -0.00026 | [-0.00057, +0.00004] | 0.0899 | 0.1985 |
| band90_96 | ZINB | log_loss | game | 2117 | -0.00202 | [-0.00498, +0.00087] | 0.1858 | 0.2364 |
| band90_96 | ZINB | log_loss | date | 2117 | -0.00202 | [-0.00450, +0.00010] | 0.0639 | 0.1985 |
| band90_96 | HURDLE | brier | game | 2117 | -0.00025 | [-0.00066, +0.00015] | 0.2318 | 0.2602 |
| band90_96 | HURDLE | brier | date | 2117 | -0.00025 | [-0.00055, +0.00004] | 0.0939 | 0.1985 |
| band90_96 | HURDLE | log_loss | game | 2117 | -0.00194 | [-0.00484, +0.00091] | 0.1958 | 0.2364 |
| band90_96 | HURDLE | log_loss | date | 2117 | -0.00194 | [-0.00437, +0.00011] | 0.0739 | 0.1985 |
| band90_96 | ENS | brier | game | 2117 | -0.00028 | [-0.00070, +0.00014] | 0.2178 | 0.2581 |
| band90_96 | ENS | brier | date | 2117 | -0.00028 | [-0.00060, +0.00003] | 0.0779 | 0.1985 |
| band90_96 | ENS | log_loss | game | 2117 | -0.00223 | [-0.00527, +0.00076] | 0.1658 | 0.2307 |
| band90_96 | ENS | log_loss | date | 2117 | -0.00223 | [-0.00479, -0.00004] | 0.0460 | 0.1985 |

### F3 bust reduction

| Group | Model | n | n_gated | bust_all | bust_gated | reduction | CI95 | BH q |
|---|---|---:|---:|---:|---:|---:|---|---:|
| band80_96 | NB | 4806 | 2403 | 0.1234 | 0.0874 | +0.03600 | [+0.02634, +0.04632] | 0.0020 |
| band80_96 | NB | 4806 | 2403 | 0.1234 | 0.0874 | +0.03600 | [+0.02609, +0.04626] | 0.0020 |
| band90_96 | NB | 2117 | 1059 | 0.0831 | 0.0727 | +0.01043 | [-0.00277, +0.02204] | 0.0810 |
| band90_96 | NB | 2117 | 1059 | 0.0831 | 0.0727 | +0.01043 | [-0.00265, +0.02610] | 0.0754 |
| band80_96 | ZINB | 4806 | 2404 | 0.1234 | 0.0874 | +0.03603 | [+0.02615, +0.04529] | 0.0020 |
| band80_96 | ZINB | 4806 | 2404 | 0.1234 | 0.0874 | +0.03603 | [+0.02667, +0.04570] | 0.0020 |
| band90_96 | ZINB | 2117 | 1059 | 0.0831 | 0.0718 | +0.01137 | [-0.00084, +0.02473] | 0.0591 |
| band90_96 | ZINB | 2117 | 1059 | 0.0831 | 0.0718 | +0.01137 | [-0.00151, +0.02462] | 0.0599 |
| band80_96 | HURDLE | 4806 | 2403 | 0.1234 | 0.0874 | +0.03600 | [+0.02537, +0.04609] | 0.0020 |
| band80_96 | HURDLE | 4806 | 2403 | 0.1234 | 0.0874 | +0.03600 | [+0.02588, +0.04649] | 0.0020 |
| band90_96 | HURDLE | 2117 | 1059 | 0.0831 | 0.0718 | +0.01137 | [-0.00100, +0.02352] | 0.0591 |
| band90_96 | HURDLE | 2117 | 1059 | 0.0831 | 0.0718 | +0.01137 | [-0.00146, +0.02505] | 0.0596 |
| band80_96 | ENS | 4806 | 2403 | 0.1234 | 0.0874 | +0.03600 | [+0.02519, +0.04666] | 0.0020 |
| band80_96 | ENS | 4806 | 2403 | 0.1234 | 0.0874 | +0.03600 | [+0.02539, +0.04600] | 0.0020 |
| band90_96 | ENS | 2117 | 1059 | 0.0831 | 0.0737 | +0.00948 | [-0.00189, +0.02168] | 0.0676 |
| band90_96 | ENS | 2117 | 1059 | 0.0831 | 0.0737 | +0.00948 | [-0.00421, +0.02503] | 0.0939 |

### F3 real-ask taker ROI (exact ceil fee)

| Model | Cluster | n_sel | coverage | hit_rate | mean_ask | ROI | CI95 | BH q |
|---|---|---:|---:|---:|---:|---:|---|---:|
| NB | game | 3256 | 0.306 | 0.8050 | 0.8143 | -0.0285 | [-0.04841, -0.01012] | 0.0064 |
| NB | date | 3256 | 0.306 | 0.8050 | 0.8143 | -0.0285 | [-0.04843, -0.01114] | 0.0064 |
| ZINB | game | 3168 | 0.297 | 0.8040 | 0.8143 | -0.0298 | [-0.04891, -0.00845] | 0.0091 |
| ZINB | date | 3168 | 0.297 | 0.8040 | 0.8143 | -0.0298 | [-0.04945, -0.01008] | 0.0064 |
| HURDLE | game | 3122 | 0.293 | 0.8033 | 0.8134 | -0.0295 | [-0.05033, -0.00827] | 0.0080 |
| HURDLE | date | 3122 | 0.293 | 0.8033 | 0.8134 | -0.0295 | [-0.04754, -0.01230] | 0.0064 |
| ENS | game | 3400 | 0.319 | 0.8018 | 0.8095 | -0.0269 | [-0.04745, -0.00747] | 0.0140 |
| ENS | date | 3400 | 0.319 | 0.8018 | 0.8095 | -0.0269 | [-0.04447, -0.01125] | 0.0064 |

## 6. shadow_quotes.db Fill-Conditional Maker Simulation (F3)

### fill_at_L: n=2388, fill_rate=0.2931, E[y|fill]=0.5071428571428571, E[y|no_fill]=0.4490521327014218, E[y]=0.46608040201005024, adverse_selection=0.041062455132806874

| Condition | Bucket | n | fill_rate | E[y|fill] |
|---|---|---:|---:|---:|
| bid_bucket | (-0.001, 0.8] | 1734 | 0.3195 | 0.4043321299638989 |
| bid_bucket | (0.8, 0.85] | 171 | 0.2339 | 0.825 |
| bid_bucket | (0.85, 0.9] | 297 | 0.2357 | 0.9142857142857143 |
| bid_bucket | (0.9, 0.96] | 185 | 0.1946 | 0.9444444444444444 |
| bid_bucket | (0.96, 1.0] | 1 | 0.0000 | None |
| spread_bucket | (-0.001000001, 0.01] | 281 | 0.3452 | 0.28865979381443296 |
| spread_bucket | (0.01, 0.02] | 1101 | 0.3724 | 0.5024390243902439 |
| spread_bucket | (0.02, 0.03] | 701 | 0.1926 | 0.6074074074074074 |
| spread_bucket | (0.03, 0.05] | 305 | 0.1902 | 0.6724137931034483 |
| ttt_bucket | (240.0, 1000000000.0] | 2388 | 0.2931 | 0.5071428571428571 |

- maker_fee0: n_filled=700, mean_L=0.4942, hit_rate=0.5071, ROI=+0.0262, dateCI=[-0.040144225672059, 0.09358302028640317], gameCI=[-0.02709000904172042, 0.0827838004871448], sel_n=615, sel_roi=0.029061170293025917
- maker_fee_stress_1.75c: n_filled=700, mean_L=0.4942, hit_rate=0.5071, ROI=+0.0059, dateCI=[-0.06364050807131526, 0.0787341975265985], gameCI=[-0.047736389373268004, 0.06386928072892809], sel_n=497, sel_roi=0.028823757763975145
### fill_at_L_plus_1c: n=2388, fill_rate=0.7927, E[y|fill]=0.4643423137876387, E[y|no_fill]=0.4727272727272727, E[y]=0.46608040201005024, adverse_selection=-0.0017380882224115601

| Condition | Bucket | n | fill_rate | E[y|fill] |
|---|---|---:|---:|---:|
| bid_bucket | (-0.001, 0.8] | 1734 | 0.8080 | 0.3140613847251963 |
| bid_bucket | (0.8, 0.85] | 171 | 0.7602 | 0.8615384615384616 |
| bid_bucket | (0.85, 0.9] | 297 | 0.7508 | 0.8968609865470852 |
| bid_bucket | (0.9, 0.96] | 185 | 0.7514 | 0.9136690647482014 |
| bid_bucket | (0.96, 1.0] | 1 | 0.0000 | None |
| spread_bucket | (-0.001000001, 0.01] | 281 | 0.9893 | 0.23741007194244604 |
| spread_bucket | (0.01, 0.02] | 1101 | 0.9210 | 0.4990138067061144 |
| spread_bucket | (0.02, 0.03] | 701 | 0.6348 | 0.4764044943820225 |
| spread_bucket | (0.03, 0.05] | 305 | 0.5115 | 0.6089743589743589 |
| ttt_bucket | (240.0, 1000000000.0] | 2388 | 0.7927 | 0.4643423137876387 |

- maker_fee0: n_filled=1893, mean_L=0.4657, hit_rate=0.4643, ROI=-0.0029, dateCI=[-0.043607190994593516, 0.0454323437296982], gameCI=[-0.05011952652751744, 0.03752204337187171], sel_n=1646, sel_roi=-0.0006765016556487996
- maker_fee_stress_1.75c: n_filled=1893, mean_L=0.4657, hit_rate=0.4643, ROI=-0.0244, dateCI=[-0.06308559794220316, 0.022960677622093844], gameCI=[-0.06745341903879834, 0.019416128601051567], sel_n=1223, sel_roi=0.0078828249575639

## 7. Verdict & Gate Detail

- **NB**: score_pass={'F1': False, 'F2': False}, bust_pass={'F1': False, 'F2': False}, deployable_fix=False, F3_positive=False, EDGE=False
- **ZINB**: score_pass={'F1': False, 'F2': False}, bust_pass={'F1': False, 'F2': False}, deployable_fix=False, F3_positive=False, EDGE=False
- **HURDLE**: score_pass={'F1': False, 'F2': False}, bust_pass={'F1': False, 'F2': False}, deployable_fix=False, F3_positive=False, EDGE=False
- **ENS**: score_pass={'F1': False, 'F2': False}, bust_pass={'F1': False, 'F2': False}, deployable_fix=False, F3_positive=False, EDGE=False

## 8. Artifacts & Hygiene

- `fbq395_cos065_low_count_no_fat_tail_traps.py`, `fbq395_cos065_low_count_no_fat_tail_traps.json`, `fbq395_cos065_low_count_no_fat_tail_traps.md`; 5-line summary appended to `MASTER_FINDINGS.md`.
- Read-only inputs: `data/odds_hist.db` (`?mode=ro`), `fs_nba_base.parquet`, `fs_nhl_dataset.parquet`, `fs_nhl_contracts_features.parquet`, `quote_time_log` snapshots, `research/forward_tracker/results.jsonl`, read-only `shadow_quotes.db` (`?mode=ro`). No `master.db`/`pm.db`/`snapshots.db`/WAL/SHM touched; no raw prediction dumps written; no bets, APIs, secrets, live processes, or git push.
