# FBQ-260 — Parameter-free robust book consensus and quote freshness vs equal-weight mean

**Verdict:** **NO EDGE**  (EDGE=False, DEPLOYABLE_FIX=False)

## Data and design

- Read-only source: `data/odds_hist.db` (`mode=ro`), 689,912 raw rows, 569,430 rows on matched settled lines.
- Settled rows used: 123,694 (NBA 73,146, NHL 9,821, NFL 40,727); Nov 28-29 excluded.
- Books: 13 (barstool, betmgm, betonlineag, betrivers, bovada, draftkings, fanatics, fanduel, mybookieag, pointsbetus, unibet_us, williamhill_us, wynnbet); no Pinnacle/Circa.
- Folds: F1 test 2024-25 (train 2023-24; gid overlap 0); F2 test 2025-26 (train 2023-24..2024-25; gid overlap 0).
- De-vig per book: proportional, power, Shin. Estimators: equal probability mean, equal logit mean, logit median, 20% trimmed logit mean, Huber M-estimator (c=1.345), freshness-weighted logit mean (tau=3600s).
- Bootstrap B=1000, date- and game-clustered 95% CIs; 834 tests with BH + Holm correction.

## Pooled OOS metrics by fold (equal-probability baseline vs robust)

| Fold | De-vig | Estimator | LogLoss | Brier | Tail ECE |
|---|---|---|---:|---:|---:|
| F1 | proportional | eq_logit | 0.679938 | 0.243566 | 0.071342 |
| F1 | proportional | logit_median | 0.679966 | 0.243580 | 0.069257 |
| F1 | proportional | trim20_logit | 0.679966 | 0.243580 | 0.071342 |
| F1 | proportional | huber_logit | 0.679960 | 0.243577 | 0.069630 |
| F1 | proportional | fresh_logit | 0.679943 | 0.243568 | 0.071342 |
| F1 | power | eq_logit | 0.680009 | 0.243592 | 0.053751 |
| F1 | power | logit_median | 0.680039 | 0.243607 | 0.049707 |
| F1 | power | trim20_logit | 0.680039 | 0.243606 | 0.053751 |
| F1 | power | huber_logit | 0.680032 | 0.243603 | 0.052148 |
| F1 | power | fresh_logit | 0.680015 | 0.243595 | 0.054525 |
| F1 | shin | eq_logit | 0.679939 | 0.243564 | 0.056126 |
| F1 | shin | logit_median | 0.679968 | 0.243579 | 0.055739 |
| F1 | shin | trim20_logit | 0.679968 | 0.243578 | 0.056126 |
| F1 | shin | huber_logit | 0.679961 | 0.243575 | 0.055975 |
| F1 | shin | fresh_logit | 0.679944 | 0.243567 | 0.054317 |
| F2 | proportional | eq_logit | 0.684865 | 0.245909 | 0.201609 |
| F2 | proportional | logit_median | 0.684903 | 0.245927 | 0.201609 |
| F2 | proportional | trim20_logit | 0.684886 | 0.245919 | 0.201609 |
| F2 | proportional | huber_logit | 0.684892 | 0.245922 | 0.201609 |
| F2 | proportional | fresh_logit | 0.684805 | 0.245879 | 0.201609 |
| F2 | power | eq_logit | 0.684810 | 0.245881 | 0.058115 |
| F2 | power | logit_median | 0.684859 | 0.245904 | 0.083793 |
| F2 | power | trim20_logit | 0.684834 | 0.245892 | 0.058115 |
| F2 | power | huber_logit | 0.684844 | 0.245897 | 0.083703 |
| F2 | power | fresh_logit | 0.684748 | 0.245850 | 0.058115 |
| F2 | shin | eq_logit | 0.684808 | 0.245881 | 0.113254 |
| F2 | shin | logit_median | 0.684851 | 0.245902 | 0.113254 |
| F2 | shin | trim20_logit | 0.684831 | 0.245893 | 0.113254 |
| F2 | shin | huber_logit | 0.684838 | 0.245896 | 0.113254 |
| F2 | shin | fresh_logit | 0.684747 | 0.245851 | 0.113254 |

## Pooled robust-minus-baseline differences (date-clustered)

| Fold | De-vig | Estimator | Metric | Mean diff | Date CI95 | Game CI95 | BH q |
|---|---|---|---|---:|---|---|---:|
| F1 | proportional | eq_logit | logloss | -0.000001 | [-0.000002, 0.000000] | [-0.000002, 0.000000] | 0.9947 |
| F1 | proportional | eq_logit | brier | -0.000000 | [-0.000001, 0.000000] | [-0.000001, 0.000000] | 1.0000 |
| F1 | proportional | logit_median | logloss | 0.000027 | [-0.000028, 0.000089] | [-0.000038, 0.000093] | 1.0000 |
| F1 | proportional | logit_median | brier | 0.000013 | [-0.000014, 0.000043] | [-0.000019, 0.000046] | 1.0000 |
| F1 | proportional | trim20_logit | logloss | 0.000027 | [-0.000000, 0.000057] | [-0.000002, 0.000057] | 1.0000 |
| F1 | proportional | trim20_logit | brier | 0.000013 | [0.000000, 0.000028] | [-0.000001, 0.000028] | 1.0000 |
| F1 | proportional | huber_logit | logloss | 0.000022 | [-0.000012, 0.000060] | [-0.000017, 0.000062] | 1.0000 |
| F1 | proportional | huber_logit | brier | 0.000011 | [-0.000006, 0.000030] | [-0.000009, 0.000030] | 1.0000 |
| F1 | proportional | fresh_logit | logloss | 0.000004 | [-0.000006, 0.000015] | [-0.000006, 0.000017] | 1.0000 |
| F1 | proportional | fresh_logit | brier | 0.000002 | [-0.000003, 0.000008] | [-0.000003, 0.000008] | 1.0000 |
| F1 | power | eq_logit | logloss | 0.000000 | [-0.000001, 0.000002] | [-0.000001, 0.000002] | 1.0000 |
| F1 | power | eq_logit | brier | 0.000000 | [-0.000001, 0.000001] | [-0.000001, 0.000001] | 1.0000 |
| F1 | power | logit_median | logloss | 0.000030 | [-0.000029, 0.000096] | [-0.000043, 0.000104] | 1.0000 |
| F1 | power | logit_median | brier | 0.000015 | [-0.000015, 0.000047] | [-0.000021, 0.000051] | 1.0000 |
| F1 | power | trim20_logit | logloss | 0.000029 | [-0.000001, 0.000062] | [-0.000004, 0.000063] | 1.0000 |
| F1 | power | trim20_logit | brier | 0.000015 | [-0.000000, 0.000031] | [-0.000002, 0.000031] | 1.0000 |
| F1 | power | huber_logit | logloss | 0.000023 | [-0.000015, 0.000064] | [-0.000022, 0.000068] | 1.0000 |
| F1 | power | huber_logit | brier | 0.000011 | [-0.000007, 0.000031] | [-0.000011, 0.000033] | 1.0000 |
| F1 | power | fresh_logit | logloss | 0.000006 | [-0.000005, 0.000018] | [-0.000006, 0.000020] | 1.0000 |
| F1 | power | fresh_logit | brier | 0.000003 | [-0.000003, 0.000009] | [-0.000003, 0.000010] | 1.0000 |
| F1 | shin | eq_logit | logloss | -0.000000 | [-0.000002, 0.000001] | [-0.000001, 0.000001] | 1.0000 |
| F1 | shin | eq_logit | brier | -0.000000 | [-0.000001, 0.000001] | [-0.000001, 0.000001] | 1.0000 |
| F1 | shin | logit_median | logloss | 0.000029 | [-0.000028, 0.000095] | [-0.000042, 0.000100] | 1.0000 |
| F1 | shin | logit_median | brier | 0.000014 | [-0.000014, 0.000046] | [-0.000021, 0.000049] | 1.0000 |
| F1 | shin | trim20_logit | logloss | 0.000028 | [-0.000000, 0.000061] | [-0.000004, 0.000060] | 1.0000 |
| F1 | shin | trim20_logit | brier | 0.000014 | [-0.000000, 0.000030] | [-0.000002, 0.000030] | 1.0000 |
| F1 | shin | huber_logit | logloss | 0.000022 | [-0.000014, 0.000062] | [-0.000020, 0.000066] | 1.0000 |
| F1 | shin | huber_logit | brier | 0.000011 | [-0.000007, 0.000031] | [-0.000010, 0.000032] | 1.0000 |
| F1 | shin | fresh_logit | logloss | 0.000005 | [-0.000005, 0.000017] | [-0.000006, 0.000019] | 1.0000 |
| F1 | shin | fresh_logit | brier | 0.000003 | [-0.000003, 0.000008] | [-0.000003, 0.000009] | 1.0000 |
| F2 | proportional | eq_logit | logloss | -0.000001 | [-0.000002, 0.000001] | [-0.000002, 0.000001] | 1.0000 |
| F2 | proportional | eq_logit | brier | -0.000000 | [-0.000001, 0.000000] | [-0.000001, 0.000000] | 1.0000 |
| F2 | proportional | logit_median | logloss | 0.000037 | [-0.000029, 0.000096] | [-0.000027, 0.000102] | 1.0000 |
| F2 | proportional | logit_median | brier | 0.000018 | [-0.000015, 0.000047] | [-0.000014, 0.000050] | 1.0000 |
| F2 | proportional | trim20_logit | logloss | 0.000021 | [-0.000010, 0.000051] | [-0.000014, 0.000055] | 1.0000 |
| F2 | proportional | trim20_logit | brier | 0.000010 | [-0.000006, 0.000025] | [-0.000007, 0.000027] | 1.0000 |
| F2 | proportional | huber_logit | logloss | 0.000026 | [-0.000020, 0.000068] | [-0.000020, 0.000067] | 1.0000 |
| F2 | proportional | huber_logit | brier | 0.000013 | [-0.000010, 0.000033] | [-0.000010, 0.000033] | 1.0000 |
| F2 | proportional | fresh_logit | logloss | -0.000061 | [-0.000118, 0.000001] | [-0.000111, -0.000009] | 0.3947 |
| F2 | proportional | fresh_logit | brier | -0.000030 | [-0.000058, 0.000000] | [-0.000054, -0.000004] | 0.4027 |
| F2 | power | eq_logit | logloss | 0.000000 | [-0.000002, 0.000002] | [-0.000002, 0.000002] | 1.0000 |
| F2 | power | eq_logit | brier | 0.000000 | [-0.000001, 0.000001] | [-0.000001, 0.000001] | 1.0000 |
| F2 | power | logit_median | logloss | 0.000048 | [-0.000026, 0.000114] | [-0.000023, 0.000121] | 1.0000 |
| F2 | power | logit_median | brier | 0.000023 | [-0.000014, 0.000055] | [-0.000012, 0.000058] | 1.0000 |
| F2 | power | trim20_logit | logloss | 0.000024 | [-0.000011, 0.000059] | [-0.000014, 0.000062] | 1.0000 |
| F2 | power | trim20_logit | brier | 0.000012 | [-0.000006, 0.000029] | [-0.000007, 0.000030] | 1.0000 |
| F2 | power | huber_logit | logloss | 0.000033 | [-0.000017, 0.000081] | [-0.000018, 0.000079] | 1.0000 |
| F2 | power | huber_logit | brier | 0.000016 | [-0.000009, 0.000039] | [-0.000009, 0.000039] | 1.0000 |
| F2 | power | fresh_logit | logloss | -0.000062 | [-0.000126, 0.000006] | [-0.000117, -0.000006] | 0.5192 |
| F2 | power | fresh_logit | brier | -0.000030 | [-0.000061, 0.000003] | [-0.000057, -0.000003] | 0.5146 |
| F2 | shin | eq_logit | logloss | -0.000000 | [-0.000002, 0.000001] | [-0.000002, 0.000001] | 1.0000 |
| F2 | shin | eq_logit | brier | -0.000000 | [-0.000001, 0.000001] | [-0.000001, 0.000001] | 1.0000 |
| F2 | shin | logit_median | logloss | 0.000043 | [-0.000029, 0.000105] | [-0.000026, 0.000113] | 1.0000 |
| F2 | shin | logit_median | brier | 0.000021 | [-0.000015, 0.000051] | [-0.000013, 0.000055] | 1.0000 |
| F2 | shin | trim20_logit | logloss | 0.000023 | [-0.000011, 0.000056] | [-0.000014, 0.000059] | 1.0000 |
| F2 | shin | trim20_logit | brier | 0.000011 | [-0.000006, 0.000027] | [-0.000007, 0.000029] | 1.0000 |
| F2 | shin | huber_logit | logloss | 0.000029 | [-0.000018, 0.000074] | [-0.000019, 0.000074] | 1.0000 |
| F2 | shin | huber_logit | brier | 0.000014 | [-0.000009, 0.000036] | [-0.000010, 0.000036] | 1.0000 |
| F2 | shin | fresh_logit | logloss | -0.000062 | [-0.000123, 0.000004] | [-0.000115, -0.000007] | 0.4817 |
| F2 | shin | fresh_logit | brier | -0.000030 | [-0.000060, 0.000002] | [-0.000056, -0.000003] | 0.4817 |

## Stale-quote trap summary (pooled, best-price undercuts)

| Fold | De-vig | Estimator | Baseline trap FP | Robust trap FP | Reduction | Baseline n_sel | Robust n_sel |
|---|---|---|---:|---:|---:|---:|---:|
| F1 | proportional | eq_logit | 24 | 23 | 0.0417 | 4012 | 4002 |
| F1 | proportional | logit_median | 24 | 25 | -0.0417 | 4012 | 5592 |
| F1 | proportional | trim20_logit | 24 | 26 | -0.0833 | 4012 | 4714 |
| F1 | proportional | huber_logit | 24 | 25 | -0.0417 | 4012 | 4943 |
| F1 | proportional | fresh_logit | 24 | 38 | -0.5833 | 4012 | 4019 |
| F1 | power | eq_logit | 23 | 23 | 0.0000 | 3767 | 3772 |
| F1 | power | logit_median | 23 | 24 | -0.0435 | 3767 | 5601 |
| F1 | power | trim20_logit | 23 | 24 | -0.0435 | 3767 | 4603 |
| F1 | power | huber_logit | 23 | 25 | -0.0870 | 3767 | 4853 |
| F1 | power | fresh_logit | 23 | 33 | -0.4348 | 3767 | 3790 |
| F1 | shin | eq_logit | 21 | 21 | 0.0000 | 3622 | 3626 |
| F1 | shin | logit_median | 21 | 23 | -0.0952 | 3622 | 5409 |
| F1 | shin | trim20_logit | 21 | 25 | -0.1905 | 3622 | 4455 |
| F1 | shin | huber_logit | 21 | 21 | 0.0000 | 3622 | 4656 |
| F1 | shin | fresh_logit | 21 | 35 | -0.6667 | 3622 | 3642 |
| F2 | proportional | eq_logit | 45 | 45 | 0.0000 | 3104 | 3087 |
| F2 | proportional | logit_median | 45 | 61 | -0.3556 | 3104 | 4494 |
| F2 | proportional | trim20_logit | 45 | 57 | -0.2667 | 3104 | 3790 |
| F2 | proportional | huber_logit | 45 | 56 | -0.2444 | 3104 | 3963 |
| F2 | proportional | fresh_logit | 45 | 100 | -1.2222 | 3104 | 3189 |
| F2 | power | eq_logit | 52 | 52 | 0.0000 | 2925 | 2941 |
| F2 | power | logit_median | 52 | 67 | -0.2885 | 2925 | 4512 |
| F2 | power | trim20_logit | 52 | 65 | -0.2500 | 2925 | 3776 |
| F2 | power | huber_logit | 52 | 63 | -0.2115 | 2925 | 3951 |
| F2 | power | fresh_logit | 52 | 104 | -1.0000 | 2925 | 3120 |
| F2 | shin | eq_logit | 48 | 48 | 0.0000 | 2759 | 2766 |
| F2 | shin | logit_median | 48 | 66 | -0.3750 | 2759 | 4275 |
| F2 | shin | trim20_logit | 48 | 60 | -0.2500 | 2759 | 3593 |
| F2 | shin | huber_logit | 48 | 58 | -0.2083 | 2759 | 3770 |
| F2 | shin | fresh_logit | 48 | 99 | -1.0625 | 2759 | 2912 |

## Multiplicity

- Tests: 834; BH q<=0.05: 40; Holm p<=0.05: 0; min q=0.020829.
- Deployable pass variants: 0; EDGE pass variants: 0.

## Limitations

- No Pinnacle or Circa books exist in odds_hist.db; consensus uses 13 retail books present.
- Settled NBA rows come from fs_nba_base.parquet (exact event_id match to odds_hist). Settled NHL/NFL rows come from derived scored legs matched by normalized player name, market, line and game date (+/-1 day for UTC date differences), covering >99% of scored rows; unmatched rows are excluded.
- The 13 books have only 2.3% of lines with any cross-book staleness (>0s), so freshness weighting differs from equal-weight logit mean mostly on those lines.
- Historical ask proxies are book prices (best or consensus raw implied), not real Kalshi asks; exact Kalshi taker/maker fee formulas are applied.
- 2026-27 YTD settled prop outcomes are not present in the scoped datasets; Dec 2026 real-ask forward check is inventory-only.
