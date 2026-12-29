# FBQ-291 - Hierarchical EB-ZINB with the FBQ-269 minutes-shock hurdle

- Study: `FBQ-291` | seed 291 | bootstrap B=1000 | k0=10.0 | kappa=0.5
- **Verdict: NO EDGE** - shock-hurdle parameterization does not improve OOS count-CDF proper scores over NB2/ZINB (literal ROI sub-gate=True, ROI attributable to shock=False, deployable gate=False)
- Excluded month-days: 11-28, 11-29. Read-only derived inputs only; no database opened.
- ROI price is the market side probability p_market treated as an ask proxy; not an executable quote.

## Fixed walk-forward folds (full-season primary)

| fold | sport | train seasons | test | OOS shock AUC | pi mean |
|---|---|---|---|---|---|
| NBA_fold2_2025-26 | NBA | 2023-24,2024-25 | 2025-26 | 0.6898 | 0.1156 |
| NBA_fold1_2024-25 | NBA | 2023-24 | 2024-25 | 0.6943 | 0.1097 |
| NHL_fold1_2024-25 | NHL | 2023-24 | 2024-25 | 0.7539 | 0.0944 |
| NHL_fold2_2025-26 | NHL | 2023-24,2024-25 | 2025-26 | 0.6160 | 0.0889 |
| NHL_fold3_2026-27 | NHL | 2023-24,2024-25,2025-26 | 2026-27 | 0.7155 | 0.0876 |

## Pooled results per sport/fold (all stats, tail rungs)

| cell | n | model | log-loss | Brier | tail ECE | mean pred | obs rate |
|---|---|---|---|---|---|---|---|
| NBA|ALL|NBA_fold2_2025-26 | 173353 | poisson | 0.2216 | 0.0579 | 0.0213 | 0.9606 | 0.9356 |
| NBA|ALL|NBA_fold2_2025-26 | 173353 | nb2_global | 0.2041 | 0.0565 | 0.0044 | 0.9357 | 0.9356 |
| NBA|ALL|NBA_fold2_2025-26 | 173353 | eb_nb2 | 0.2048 | 0.0564 | 0.0043 | 0.9400 | 0.9356 |
| NBA|ALL|NBA_fold2_2025-26 | 173353 | static_eb_zinb | 0.2043 | 0.0565 | 0.0041 | 0.9356 | 0.9356 |
| NBA|ALL|NBA_fold2_2025-26 | 173353 | shock_hurdle_eb_zinb | 0.2105 | 0.0580 | 0.0131 | 0.9123 | 0.9356 |
| NBA|ALL|NBA_fold2_2025-26 | 173353 | shock_mix_eb_zinb | 0.2041 | 0.0564 | 0.0040 | 0.9327 | 0.9356 |
| NBA|ALL|NBA_fold2_2025-26 | 173353 | market_only | 0.2091 | 0.0567 | 0.0092 | 0.9419 | 0.9356 |
| NBA|ALL|NBA_fold1_2024-25 | 185266 | poisson | 0.2198 | 0.0580 | 0.0210 | 0.9609 | 0.9352 |
| NBA|ALL|NBA_fold1_2024-25 | 185266 | nb2_global | 0.2023 | 0.0564 | 0.0023 | 0.9363 | 0.9352 |
| NBA|ALL|NBA_fold1_2024-25 | 185266 | eb_nb2 | 0.2029 | 0.0563 | 0.0036 | 0.9404 | 0.9352 |
| NBA|ALL|NBA_fold1_2024-25 | 185266 | static_eb_zinb | 0.2021 | 0.0563 | 0.0012 | 0.9358 | 0.9352 |
| NBA|ALL|NBA_fold1_2024-25 | 185266 | shock_hurdle_eb_zinb | 0.2082 | 0.0576 | 0.0120 | 0.9142 | 0.9352 |
| NBA|ALL|NBA_fold1_2024-25 | 185266 | shock_mix_eb_zinb | 0.2024 | 0.0563 | 0.0016 | 0.9333 | 0.9352 |
| NBA|ALL|NBA_fold1_2024-25 | 185266 | market_only | 0.2084 | 0.0567 | 0.0096 | 0.9429 | 0.9352 |
| NHL|ALL|NHL_fold1_2024-25 | 7909 | poisson | 0.2412 | 0.0642 | 0.0127 | 0.9361 | 0.9288 |
| NHL|ALL|NHL_fold1_2024-25 | 7909 | nb2_global | 0.2401 | 0.0643 | 0.0071 | 0.9247 | 0.9288 |
| NHL|ALL|NHL_fold1_2024-25 | 7909 | eb_nb2 | 0.2402 | 0.0642 | 0.0098 | 0.9305 | 0.9288 |
| NHL|ALL|NHL_fold1_2024-25 | 7909 | static_eb_zinb | 0.2404 | 0.0643 | 0.0076 | 0.9256 | 0.9288 |
| NHL|ALL|NHL_fold1_2024-25 | 7909 | shock_hurdle_eb_zinb | 0.2410 | 0.0645 | 0.0107 | 0.9244 | 0.9288 |
| NHL|ALL|NHL_fold1_2024-25 | 7909 | shock_mix_eb_zinb | 0.2403 | 0.0643 | 0.0100 | 0.9292 | 0.9288 |
| NHL|ALL|NHL_fold1_2024-25 | 7909 | market_only | 0.2348 | 0.0637 | 0.0127 | 0.9179 | 0.9288 |
| NHL|ALL|NHL_fold2_2025-26 | 7878 | poisson | 0.2243 | 0.0584 | 0.0080 | 0.9359 | 0.9362 |
| NHL|ALL|NHL_fold2_2025-26 | 7878 | nb2_global | 0.2241 | 0.0586 | 0.0058 | 0.9249 | 0.9362 |
| NHL|ALL|NHL_fold2_2025-26 | 7878 | eb_nb2 | 0.2243 | 0.0586 | 0.0073 | 0.9295 | 0.9362 |
| NHL|ALL|NHL_fold2_2025-26 | 7878 | static_eb_zinb | 0.2247 | 0.0587 | 0.0059 | 0.9262 | 0.9362 |
| NHL|ALL|NHL_fold2_2025-26 | 7878 | shock_hurdle_eb_zinb | 0.2251 | 0.0589 | 0.0070 | 0.9235 | 0.9362 |
| NHL|ALL|NHL_fold2_2025-26 | 7878 | shock_mix_eb_zinb | 0.2244 | 0.0587 | 0.0070 | 0.9283 | 0.9362 |
| NHL|ALL|NHL_fold2_2025-26 | 7878 | market_only | 0.2176 | 0.0577 | 0.0178 | 0.9206 | 0.9362 |
| NHL|ALL|NHL_fold3_2026-27 | 10681 | poisson | 0.1979 | 0.0514 | 0.0082 | 0.9436 | 0.9439 |
| NHL|ALL|NHL_fold3_2026-27 | 10681 | nb2_global | 0.1975 | 0.0515 | 0.0051 | 0.9342 | 0.9439 |
| NHL|ALL|NHL_fold3_2026-27 | 10681 | eb_nb2 | 0.1977 | 0.0515 | 0.0090 | 0.9380 | 0.9439 |
| NHL|ALL|NHL_fold3_2026-27 | 10681 | static_eb_zinb | 0.1980 | 0.0516 | 0.0086 | 0.9353 | 0.9439 |
| NHL|ALL|NHL_fold3_2026-27 | 10681 | shock_hurdle_eb_zinb | 0.1985 | 0.0517 | 0.0084 | 0.9323 | 0.9439 |
| NHL|ALL|NHL_fold3_2026-27 | 10681 | shock_mix_eb_zinb | 0.1978 | 0.0515 | 0.0079 | 0.9367 | 0.9439 |
| NHL|ALL|NHL_fold3_2026-27 | 10681 | market_only | 0.1921 | 0.0507 | 0.0153 | 0.9289 | 0.9439 |

## Per-stat cells (tail ECE / log-loss)

| cell | n | poisson | nb2_global | static_eb_zinb | shock_hurdle | shock_mix | market |
|---|---|---|---|---|---|---|---|
| NBA|pts|NBA_fold2_2025-26 | 29159 | 0.0938/0.4996 | 0.0220/0.4067 | 0.0156/0.4035 | 0.0335/0.4079 | 0.0167/0.4036 | 0.0153/0.4022 |
| NBA|reb|NBA_fold2_2025-26 | 53347 | 0.0135/0.2051 | 0.0006/0.2007 | 0.0013/0.2020 | 0.0179/0.2135 | 0.0050/0.2018 | 0.0110/0.2113 |
| NBA|ast|NBA_fold2_2025-26 | 47277 | 0.0075/0.1627 | 0.0021/0.1614 | 0.0023/0.1619 | 0.0094/0.1683 | 0.0021/0.1619 | 0.0112/0.1699 |
| NBA|tpm|NBA_fold2_2025-26 | 43570 | 0.0035/0.1197 | 0.0013/0.1192 | 0.0024/0.1197 | 0.0046/0.1205 | 0.0020/0.1192 | 0.0035/0.1197 |
| NBA|pts|NBA_fold1_2024-25 | 31007 | 0.0968/0.5051 | 0.0213/0.4092 | 0.0119/0.4049 | 0.0262/0.4092 | 0.0106/0.4063 | 0.0200/0.4086 |
| NBA|reb|NBA_fold1_2024-25 | 55743 | 0.0129/0.2046 | 0.0017/0.2011 | 0.0003/0.2017 | 0.0179/0.2135 | 0.0053/0.2019 | 0.0114/0.2109 |
| NBA|ast|NBA_fold1_2024-25 | 51744 | 0.0060/0.1569 | 0.0009/0.1559 | 0.0011/0.1563 | 0.0096/0.1615 | 0.0030/0.1563 | 0.0096/0.1671 |
| NBA|tpm|NBA_fold1_2024-25 | 46772 | 0.0034/0.1185 | 0.0007/0.1181 | 0.0012/0.1187 | 0.0045/0.1203 | 0.0009/0.1187 | 0.0034/0.1184 |
| NHL|points|NHL_fold1_2024-25 | 4069 | 0.0110/0.1752 | 0.0072/0.1742 | 0.0060/0.1747 | 0.0080/0.1750 | 0.0090/0.1750 | 0.0036/0.1670 |
| NHL|sog|NHL_fold1_2024-25 | 3840 | 0.0155/0.3112 | 0.0114/0.3100 | 0.0145/0.3100 | 0.0185/0.3110 | 0.0159/0.3094 | 0.0281/0.3067 |
| NHL|points|NHL_fold2_2025-26 | 4141 | 0.0068/0.1560 | 0.0045/0.1559 | 0.0058/0.1563 | 0.0042/0.1558 | 0.0057/0.1556 | 0.0101/0.1504 |
| NHL|sog|NHL_fold2_2025-26 | 3737 | 0.0102/0.3000 | 0.0149/0.2997 | 0.0101/0.3005 | 0.0137/0.3020 | 0.0096/0.3007 | 0.0312/0.2921 |
| NHL|points|NHL_fold3_2026-27 | 6120 | 0.0054/0.1236 | 0.0034/0.1234 | 0.0044/0.1238 | 0.0041/0.1242 | 0.0046/0.1237 | 0.0110/0.1178 |
| NHL|sog|NHL_fold3_2026-27 | 4561 | 0.0137/0.2977 | 0.0084/0.2970 | 0.0172/0.2975 | 0.0170/0.2983 | 0.0145/0.2973 | 0.0240/0.2917 |

## Post-fee ROI on high-tail NO rungs (shock-hurdle EB-ZINB, ask proxy)

| cell | kind | n | hit | mean price | ROI | date 95% CI | game 95% CI |
|---|---|---|---|---|---|---|---|
| NBA|ALL|NBA_fold2_2025-26 | taker | 4609 | 0.8928 | 0.8791 | 0.0025 | [-0.012252909877185983, 0.017884116909193677] | [-0.012764436513036114, 0.018086032476886477] |
| NBA|ALL|NBA_fold2_2025-26 | maker | 4839 | 0.8907 | 0.8760 | 0.0053 | [-0.00971875922060932, 0.020542921008524107] | [-0.01023862465737907, 0.02024438958004182] |
| NBA|ALL|NBA_fold1_2024-25 | taker | 4795 | 0.8974 | 0.8792 | 0.0074 | [-0.008132975255741694, 0.021794964126716776] | [-0.006517261070318418, 0.02250782671793285] |
| NBA|ALL|NBA_fold1_2024-25 | maker | 5040 | 0.8915 | 0.8760 | 0.0061 | [-0.009390578920108578, 0.021082143679384404] | [-0.008343545099404484, 0.019995188198593413] |
| NHL|ALL|NHL_fold1_2024-25 | taker | 3068 | 0.9283 | 0.9041 | 0.0147 | [0.0022081181123410967, 0.02746618217084495] | [0.0012383659013175357, 0.028469081304552633] |
| NHL|ALL|NHL_fold1_2024-25 | maker | 3071 | 0.9284 | 0.9040 | 0.0157 | [0.0034512614000610756, 0.028526944421678694] | [0.0022046313649710663, 0.02943176184355295] |
| NHL|ALL|NHL_fold2_2025-26 | taker | 2797 | 0.9353 | 0.9082 | 0.0178 | [0.0053673593543514305, 0.029968163977353895] | [0.005475562310908791, 0.0304381166318598] |
| NHL|ALL|NHL_fold2_2025-26 | maker | 2800 | 0.9354 | 0.9081 | 0.0188 | [0.00627647030384716, 0.03095065320881087] | [0.006477947976801406, 0.03140206227899291] |
| NHL|ALL|NHL_fold3_2026-27 | taker | 3728 | 0.9345 | 0.9115 | 0.0135 | [-0.002128461526410807, 0.029581614810752086] | [0.0006125392361840503, 0.025444787455255788] |
| NHL|ALL|NHL_fold3_2026-27 | maker | 3733 | 0.9346 | 0.9113 | 0.0144 | [-0.000911351550185725, 0.03041786114022414] | [0.001548853876425492, 0.02641545626430113] |

## Gate detail

### NBA
- EDGE pass: **False**
  - NBA|ALL|NBA_fold1_2024-25: ROI=0.0074 dateCI=[-0.008132975255741694, 0.021794964126716776] gameCI=[-0.006517261070318418, 0.02250782671793285] q_bh_date=0.289485 -> False
  - NBA|ALL|NBA_fold2_2025-26: ROI=0.0025 dateCI=[-0.012252909877185983, 0.017884116909193677] gameCI=[-0.012764436513036114, 0.018086032476886477] q_bh_date=0.466689 -> False
- DEPLOYABLE pass: **False**
  - NBA|ALL|NBA_fold1_2024-25|log_loss|poisson: delta=-0.0116 dateCI=[-0.013951391211228993, -0.009566063201002542] gameCI=[-0.014031243894519641, -0.009279666268432346] q_bh_date=0.003216 -> True
  - NBA|ALL|NBA_fold1_2024-25|tail_ece|poisson: delta=-0.0090 dateCI=[-0.012950035857153874, -0.004876171565645133] gameCI=[-0.01306709958570094, -0.005122386885126808] q_bh_date=0.003216 -> True
  - NBA|ALL|NBA_fold1_2024-25|log_loss|nb2_global: delta=0.0059 dateCI=[0.0049553335662482845, 0.006667688855137605] gameCI=[0.0049770706236578425, 0.006667914795361277] q_bh_date=0.003216 -> False
  - NBA|ALL|NBA_fold1_2024-25|tail_ece|nb2_global: delta=0.0097 dateCI=[0.006279433577895583, 0.012257237343800844] gameCI=[0.00609177040328492, 0.012221587721376517] q_bh_date=0.003216 -> False
  - NBA|ALL|NBA_fold1_2024-25|log_loss|static_eb_zinb: delta=0.0061 dateCI=[0.005343239248844945, 0.006917326630523851] gameCI=[0.005322187849783631, 0.006915773034697217] q_bh_date=0.003216 -> False
  - NBA|ALL|NBA_fold1_2024-25|tail_ece|static_eb_zinb: delta=0.0108 dateCI=[0.007047804648409073, 0.01270864568768132] gameCI=[0.006960198166923597, 0.01273037873977308] q_bh_date=0.003216 -> False
  - NBA|ALL|NBA_fold2_2025-26|log_loss|poisson: delta=-0.0111 dateCI=[-0.013443232837833977, -0.008861011333345228] gameCI=[-0.013422600469176408, -0.008824516970649567] q_bh_date=0.003216 -> True
  - NBA|ALL|NBA_fold2_2025-26|tail_ece|poisson: delta=-0.0082 dateCI=[-0.012679355868309114, -0.004048532638745527] gameCI=[-0.01214723376164489, -0.004324648584448792] q_bh_date=0.003216 -> True
  - NBA|ALL|NBA_fold2_2025-26|log_loss|nb2_global: delta=0.0064 dateCI=[0.005315102135725613, 0.007292054936185199] gameCI=[0.005371161781614212, 0.007258769630209752] q_bh_date=0.003216 -> False
  - NBA|ALL|NBA_fold2_2025-26|tail_ece|nb2_global: delta=0.0087 dateCI=[0.005841430135993186, 0.011218292841151476] gameCI=[0.006037825012545159, 0.011188737862510428] q_bh_date=0.003216 -> False
  - NBA|ALL|NBA_fold2_2025-26|log_loss|static_eb_zinb: delta=0.0062 dateCI=[0.005420815599395322, 0.007054479540268955] gameCI=[0.005438039471671753, 0.007125217792821511] q_bh_date=0.003216 -> False
  - NBA|ALL|NBA_fold2_2025-26|tail_ece|static_eb_zinb: delta=0.0090 dateCI=[0.0060562027358626504, 0.01139680337362279] gameCI=[0.0064883825333706185, 0.011295587634504731] q_bh_date=0.003216 -> False
### NHL
- EDGE pass: **True**
  - NHL|ALL|NHL_fold1_2024-25: ROI=0.0147 dateCI=[0.0022081181123410967, 0.02746618217084495] gameCI=[0.0012383659013175357, 0.028469081304552633] q_bh_date=0.026198 -> True
  - NHL|ALL|NHL_fold2_2025-26: ROI=0.0178 dateCI=[0.0053673593543514305, 0.029968163977353895] gameCI=[0.005475562310908791, 0.0304381166318598] q_bh_date=0.003216 -> True
- DEPLOYABLE pass: **False**
  - NHL|ALL|NHL_fold1_2024-25|log_loss|poisson: delta=-0.0002 dateCI=[-0.0020284475011078124, 0.0016946557874908006] gameCI=[-0.0019520323123881004, 0.0016264625645473483] q_bh_date=0.877307 -> False
  - NHL|ALL|NHL_fold1_2024-25|tail_ece|poisson: delta=-0.0020 dateCI=[-0.006976406198937462, 0.002192312700658227] gameCI=[-0.006907787385309626, 0.00228813617530838] q_bh_date=0.557669 -> False
  - NHL|ALL|NHL_fold1_2024-25|log_loss|nb2_global: delta=0.0009 dateCI=[-0.0004334498505900154, 0.002083553560941565] gameCI=[-0.00027441300941570204, 0.0020569641334102907] q_bh_date=0.286000 -> False
  - NHL|ALL|NHL_fold1_2024-25|tail_ece|nb2_global: delta=0.0036 dateCI=[0.0010744537644847016, 0.005638298075898224] gameCI=[0.0011955457278186737, 0.005646820550460539] q_bh_date=0.041294 -> False
  - NHL|ALL|NHL_fold1_2024-25|log_loss|static_eb_zinb: delta=0.0006 dateCI=[-0.00023951448212560203, 0.001570634255879822] gameCI=[-0.00032558562782944824, 0.0015648766260252793] q_bh_date=0.289485 -> False
  - NHL|ALL|NHL_fold1_2024-25|tail_ece|static_eb_zinb: delta=0.0031 dateCI=[0.0002818720378669292, 0.004766050983195304] gameCI=[0.0002522241731779107, 0.004822220483877084] q_bh_date=0.024000 -> False
  - NHL|ALL|NHL_fold2_2025-26|log_loss|poisson: delta=0.0008 dateCI=[-0.000540768636733918, 0.0021433051047851127] gameCI=[-0.0004989306216391191, 0.0021511622878115757] q_bh_date=0.321000 -> False
  - NHL|ALL|NHL_fold2_2025-26|tail_ece|poisson: delta=-0.0010 dateCI=[-0.0034880382059873745, 0.007334737218413819] gameCI=[-0.00338418577080033, 0.007400919476914679] q_bh_date=0.864478 -> False
  - NHL|ALL|NHL_fold2_2025-26|log_loss|nb2_global: delta=0.0010 dateCI=[7.973408617518051e-05, 0.0019350384591727615] gameCI=[8.597241782711523e-05, 0.002089935376423564] q_bh_date=0.073667 -> False
  - NHL|ALL|NHL_fold2_2025-26|tail_ece|nb2_global: delta=0.0012 dateCI=[-0.0009507833785060835, 0.0031874005232696407] gameCI=[-0.0009021468527194882, 0.0032646850754223375] q_bh_date=0.931948 -> False
  - NHL|ALL|NHL_fold2_2025-26|log_loss|static_eb_zinb: delta=0.0004 dateCI=[-0.00028478754940021895, 0.0011557942692869655] gameCI=[-0.000280195677406119, 0.0011898173436387291] q_bh_date=0.341918 -> False
  - NHL|ALL|NHL_fold2_2025-26|tail_ece|static_eb_zinb: delta=0.0011 dateCI=[-0.0005014513503382159, 0.002757245337084694] gameCI=[-0.0005253380189823294, 0.002882264619866388] q_bh_date=0.265967 -> False

## Multiplicity

- 312 registered tests (312 with finite p); BH and Holm applied across all. Min BH q = 0.003216.

## Notes / limits

- The plan's exact two-component formula P(X=k)=pi*NB2_low(k)+(1-pi)*NB2_norm(k) is shock_mix_eb_zinb; shock_hurdle_eb_zinb is the structural-zero ZINB variant with the same shock pi (mean-preserving).
- Shock pi predicts a lagged-minutes shock (minutes < 0.75 * lagged mean), not stat-specific excess zeros; it therefore does not encode each stat's zero rate, which is the likely reason it loses to stat/player-specific EB zero inflation.
- ROI uses p_market as the ask proxy; static EB-ZINB and the shock variants earn similar positive high-tail NO ROI, so the ROI is a market-price artifact, not attributable to the shock hurdle.
- Test rungs are the ESS-003 tail panel (market prob >= 0.80 or <= 0.20). CDF threshold k = floor(alt_line) = strike - 1; audited against raw counts (hit == side outcome) with 100% agreement.
- NBA mean anchor = main-line no-vig Poisson inversion; NHL mean anchor = strictly-prior rate60 x toi_prior/60 (no market main line).
- Two-component shock mixture uses mu_low = kappa*mu with mean preservation for the normal component.
