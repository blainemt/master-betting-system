# SLQ-088 — FBQ-829 F3 NBA assists YES near-miss robustness / deflation / Kelly / forward spec

Verdict: **NO EDGE** | confidence: moderate

date_min=2026-12-03 date_max=2026-12-23 n_days=16 n=6294

## Cells (id | n | n_days | roi | ci_date)
| id | n | n_days | roi | ci_date |
|---|---|---|---|---|
| RAW_HURDLE|ast|all | 498 | 16 | 0.0400 | [-0.0790, 0.1361] |
| RAW_HURDLE|ast|ast_8+ | 95 | 16 | -0.2558 | [-0.6610, 0.2185] |
| RAW_HURDLE|ast|high_all | 144 | 16 | 0.1167 | [-0.2230, 0.3822] |
| RAW_HURDLE|ast|normal | 354 | 16 | 0.0293 | [-0.0824, 0.1217] |
| RAW_HURDLE|reb|all | 456 | 16 | -0.0939 | [-0.1943, 0.0237] |
| RAW_HURDLE|reb|high_all | 105 | 15 | 0.0045 | [-0.4479, 0.5440] |
| RAW_HURDLE|reb|normal | 351 | 16 | -0.1045 | [-0.1837, -0.0106] |
| RAW_HURDLE|reb|reb_10+ | 54 | 14 | 0.1060 | [-0.4214, 0.7544] |
| RAW_HURDLE|reb|reb_12+ | 41 | 14 | -0.1039 | [-0.7899, 0.6746] |
| RAW_NB2|ast|all | 498 | 16 | 0.0400 | [-0.0790, 0.1361] |
| RAW_NB2|ast|ast_8+ | 95 | 16 | -0.2558 | [-0.6610, 0.2185] |
| RAW_NB2|ast|high_all | 144 | 16 | 0.1167 | [-0.2230, 0.3822] |
| RAW_NB2|ast|normal | 354 | 16 | 0.0293 | [-0.0824, 0.1217] |
| RAW_NB2|reb|all | 466 | 16 | -0.0870 | [-0.1814, 0.0208] |
| RAW_NB2|reb|high_all | 106 | 15 | -0.0006 | [-0.4481, 0.5307] |
| RAW_NB2|reb|normal | 360 | 16 | -0.0961 | [-0.1711, -0.0088] |
| RAW_NB2|reb|reb_10+ | 54 | 14 | 0.1060 | [-0.4214, 0.7544] |
| RAW_NB2|reb|reb_12+ | 42 | 14 | -0.1182 | [-0.7899, 0.6557] |
| RAW_PL|ast|all | 493 | 16 | 0.0432 | [-0.0749, 0.1386] |
| RAW_PL|ast|ast_8+ | 92 | 16 | -0.2248 | [-0.6479, 0.2529] |
| RAW_PL|ast|high_all | 141 | 16 | 0.1442 | [-0.2126, 0.4128] |
| RAW_PL|ast|normal | 352 | 16 | 0.0295 | [-0.0814, 0.1221] |
| RAW_PL|reb|all | 454 | 16 | -0.0824 | [-0.1768, 0.0248] |
| RAW_PL|reb|high_all | 101 | 15 | -0.0070 | [-0.4509, 0.5076] |
| RAW_PL|reb|normal | 353 | 16 | -0.0899 | [-0.1660, 0.0025] |
| RAW_PL|reb|reb_10+ | 50 | 14 | 0.0945 | [-0.4247, 0.7486] |
| RAW_PL|reb|reb_12+ | 41 | 14 | -0.1039 | [-0.7899, 0.6746] |

## Target cell robustness (RAW_PL ast all / normal / high_all / ast_8+)
### RAW_PL|ast|all (n=493, roi=0.0432)
- split_first8_last8 (first8): n=173 roi=0.0213
- split_first8_last8 (last8): n=320 roi=0.0565
- leave_top5_players_out: n=436 roi=-0.0246
- ask_lt_0.20: n=267 roi=0.0163
- ask_0.20_0.40: n=116 roi=-0.1258
- ask_gt_0.40: n=110 roi=0.1233
- spread_lt_0.01: n=341 roi=0.0368
- spread_0.01_0.03: n=152 roi=0.0578
- spread_gt_0.03: n=0 roi=None
- mt_lt_60: n=291 roi=-0.0130
- mt_60_180: n=89 roi=0.2972
- mt_gt_180: n=113 roi=-0.0039
- leave-one-date-out: 2026-12-03(n=480,roi=0.061), 2026-12-04(n=485,roi=0.047), 2026-12-05(n=480,roi=0.035), 2026-12-06(n=462,roi=0.024) ...
- placebo (price-matched, y permuted): mean=0.0427 ci=[-0.0940, 0.1805]
### RAW_PL|ast|normal (n=352, roi=0.0295)
- split_first8_last8 (first8): n=127 roi=0.0035
- split_first8_last8 (last8): n=225 roi=0.0455
- leave_top5_players_out: n=320 roi=0.0177
- ask_lt_0.20: n=139 roi=-0.1022
- ask_0.20_0.40: n=103 roi=-0.1361
- ask_gt_0.40: n=110 roi=0.1233
- spread_lt_0.01: n=241 roi=0.0024
- spread_0.01_0.03: n=111 roi=0.0905
- spread_gt_0.03: n=0 roi=None
- mt_lt_60: n=217 roi=-0.0243
- mt_60_180: n=61 roi=0.2071
- mt_gt_180: n=74 roi=0.0420
- leave-one-date-out: 2026-12-03(n=343,roi=0.043), 2026-12-04(n=346,roi=0.031), 2026-12-05(n=344,roi=0.030), 2026-12-06(n=328,roi=0.009) ...
- placebo (price-matched, y permuted): mean=0.0291 ci=[-0.1109, 0.1699]
### RAW_PL|ast|high_all (n=141, roi=0.1442)
- split_first8_last8 (first8): n=46 roi=0.1667
- split_first8_last8 (last8): n=95 roi=0.1324
- leave_top5_players_out: n=108 roi=-0.1641
- ask_lt_0.20: n=128 roi=0.1814
- ask_0.20_0.40: n=13 roi=-0.0291
- ask_gt_0.40: n=0 roi=None
- spread_lt_0.01: n=100 roi=0.2821
- spread_0.01_0.03: n=41 roi=-0.2000
- spread_gt_0.03: n=0 roi=None
- mt_lt_60: n=74 roi=0.0823
- mt_60_180: n=28 roi=0.7949
- mt_gt_180: n=39 roi=-0.3088
- leave-one-date-out: 2026-12-03(n=137,roi=0.193), 2026-12-04(n=139,roi=0.163), 2026-12-05(n=136,roi=0.076), 2026-12-06(n=134,roi=0.136) ...
- placebo (price-matched, y permuted): mean=0.1481 ci=[-0.3135, 0.6590]
### RAW_PL|ast|ast_8+ (n=92, roi=-0.2248)
- split_first8_last8 (first8): n=28 roi=0.2158
- split_first8_last8 (last8): n=64 roi=-0.4310
- leave_top5_players_out: n=68 roi=-0.0933
- ask_lt_0.20: n=86 roi=-0.1041
- ask_0.20_0.40: n=6 roi=-1.0000
- ask_gt_0.40: n=0 roi=None
- spread_lt_0.01: n=67 roi=0.0540
- spread_0.01_0.03: n=25 roi=-1.0000
- spread_gt_0.03: n=0 roi=None
- mt_lt_60: n=46 roi=-0.5918
- mt_60_180: n=20 roi=0.8587
- mt_gt_180: n=26 roi=-0.6337
- leave-one-date-out: 2026-12-03(n=89,roi=-0.179), 2026-12-04(n=91,roi=-0.216), 2026-12-05(n=88,roi=-0.384), 2026-12-06(n=88,roi=-0.200) ...
- placebo (price-matched, y permuted): mean=-0.2312 ci=[-0.7093, 0.3566]

## Deflation (EB posterior toward all 27 F3 ROI cells)
- RAW_PL|ast|all: roi=0.0432 posterior_mean=0.0301 posterior_sd=0.0492 P(edge>hurdle)=0.622
- RAW_PL|ast|normal: roi=0.0295 posterior_mean=0.0201 posterior_sd=0.0463 P(edge>hurdle)=0.545
- RAW_PL|ast|high_all: roi=0.1442 posterior_mean=0.0294 posterior_sd=0.0932 P(edge>hurdle)=0.562
- RAW_PL|ast|ast_8+: roi=-0.2248 posterior_mean=-0.0639 posterior_sd=0.1025 P(edge>hurdle)=0.221

## Kelly (near-miss ast RAW_PL all)
{
 "f_kelly": 0.0384073092324178,
 "kelly_contracts": 5,
 "q": 0.30831643002028397,
 "price": 0.2806896551724138,
 "total_stake": 145.7,
 "deflated_edge": 0.030128082054883334
}

## Power (min D for 80% power)
{"D": 14, "power": 0.8805}

## Forward spec sha256: 061e1bed6fd2571915c9d5489b93c58b9bce8c3bf559b7a0772ca15be71437c7
