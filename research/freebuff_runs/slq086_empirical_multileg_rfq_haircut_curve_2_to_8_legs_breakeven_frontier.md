# SLQ-086 — Empirical 2-8 leg Kalshi RFQ haircut curve and break-even frontier

**Verdict: TOO SHORT** (EDGE=False, DEPLOYABLE_FIX=False; confidence=high).

> Lead with the strongest counterargument: the 2-8 leg curve is **TOO SHORT**.
> (a) Fill rows are Blaine-selected tickets (mostly forced attempts), so any measured haircut is a **lower bound** on the quote haircut. (b) `quote_time_log` snapshots are ~20-30 min apart; the 3 quote-matched 2-8 leg fills have pre-fill snapshots 14.3-18.7 min stale, so the primary <=10 min gate matches **0** 2-8 leg fills; the Dec 25 K=8 fill has 4 PROT tickers missing from quote_time_log. (c) n per K bucket is 0 (primary) or 1 (30-min sensitivity, K=2,5,7) across 3 fill dates; the curve is indistinguishable from a constant and every 2-8 cell is TOO SHORT (n_days < 14).

## 1. Data coverage and guardrails
- Fills parsed from `data/real_kalshi_combos.jsonl` (read-only): 450 unique fill tickets with price+timestamp+legs; 24 with 2-8 legs; fill ET date range 2026-09-26 to 2026-12-27, n_days=59.
- Fill extraction drops: `{"nov2829_excluded": 39}`.
- Quote-time-log coverage: 544 files, 3125146 rows, 69693 unique tickers, 26 ET dates (from `game_start_utc` -> America/New_York); quote∩results.jsonl settled tickers=31336. F3 gate (>=15 ET dates, >=23k legs): **PASS**.
- Guardrails: `translated_main_fair_used=0`; no synthetic ask/zero-vig rows; real-vig only for frontier; ET slate_date via `game_start_utc`; Nov 28-29 excluded; no SQLite opened; no maker ROI/EDGE claim (maker_fill_simulator not invoked because no maker claim); exact taker fee `ceil(0.07*p*(1-p)*100)/100`; no raw prediction dumps written.

## 2. Match rate and drop reasons
| max snapshot age | all fills matched (of 450) | 2-8 fills matched (of 24) | n_days matched | date_min | date_max |
|---|---|---|---|---|---|
| <=2 min | 9 (2.0%) | 0 (24) | 5 | 2026-12-03 | 2026-12-26 |
| <=5 min | 20 (4.4%) | 0 (24) | 7 | 2026-12-03 | 2026-12-26 |
| <=10 min | 28 (6.2%) | 0 (24) | 7 | 2026-12-03 | 2026-12-26 |
| <=30 min | 97 (21.6%) | 3 (24) | 10 | 2026-12-03 | 2026-12-26 |
| <=60 min | 98 (21.8%) | 3 (24) | 10 | 2026-12-03 | 2026-12-26 |

Primary (<=10 min) drop reasons: `{"no_quote_rows_after_2026-12-03T06:18Z": 245, "stale_snapshot_gt_10min": 70, "leg_ticker_missing_in_quote_log": 107}`.

### All 2-8 leg fills (quote-covered, embedded and pre-log)
| ticket | K | fill_ts_utc | fill ET date | p_fill | band | max age min | matched 10/30/60 | h_ask(0) | h_mid(0) | h_emb_ask | lag30 h | lag60 h | sport | same_game | note |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 0A443DBCE | 6 | 2026-09-26T22:25:33.000000Z | 2026-09-26 | 0.1350 | 5-20c | n/a | N/N/N | n/a | n/a | n/a | n/a | n/a | n/a | n/a | no quote history (pre-2026-12-03) |
| E4018106D | 8 | 2026-10-11T16:20:26.000000Z | 2026-10-11 | 0.0081 | <1c | n/a | N/N/N | n/a | n/a | n/a | n/a | n/a | n/a | n/a | no quote history (pre-2026-12-03) |
| XNM7W2ECX | 4 | 2026-10-22T03:08:26.000000Z | 2026-10-21 | 0.2660 | 20-50c | n/a | N/N/N | n/a | n/a | 0.2114 | n/a | n/a | n/a | n/a | no quote history (pre-2026-12-03) |
| M4SWNLPHJ | 5 | 2026-10-22T03:38:39.000000Z | 2026-10-21 | 0.0027 | <1c | n/a | N/N/N | n/a | n/a | n/a | n/a | n/a | n/a | n/a | no quote history (pre-2026-12-03) |
| CWFTQHWZJ | 4 | 2026-10-22T03:49:34.000000Z | 2026-10-21 | 0.0051 | <1c | n/a | N/N/N | n/a | n/a | 0.0914 | n/a | n/a | n/a | n/a | no quote history (pre-2026-12-03) |
| SSFDVUX63 | 5 | 2026-10-22T04:06:59.522967Z | 2026-10-22 | 0.0960 | 5-20c | n/a | N/N/N | n/a | n/a | 0.1762 | n/a | n/a | n/a | n/a | no quote history (pre-2026-12-03) |
| POZ7W6MIQ | 2 | 2026-10-29T00:33:02.000000Z | 2026-10-28 | 0.0012 | <1c | n/a | N/N/N | n/a | n/a | 0.0000 | n/a | n/a | n/a | n/a | no quote history (pre-2026-12-03) |
| VGI6QQGV4 | 8 | 2026-10-30T20:53:00.337561Z | 2026-10-30 | 0.2210 | 20-50c | n/a | N/N/N | n/a | n/a | -0.0978 | n/a | n/a | n/a | n/a | no quote history (pre-2026-12-03) |
| DLGDZEFA3 | 8 | 2026-11-10T19:09:14.000000Z | 2026-11-10 | 0.0130 | 1-5c | n/a | N/N/N | n/a | n/a | n/a | n/a | n/a | n/a | n/a | no quote history (pre-2026-12-03) |
| LNKOA6JIM | 2 | 2026-11-14T22:08:31.000000Z | 2026-11-14 | 0.6350 | >=50c | n/a | N/N/N | n/a | n/a | 0.0172 | n/a | n/a | n/a | n/a | no quote history (pre-2026-12-03) |
| NYW3NZKF4 | 3 | 2026-11-14T22:09:03.000000Z | 2026-11-14 | 0.5670 | >=50c | n/a | N/N/N | n/a | n/a | 0.0043 | n/a | n/a | n/a | n/a | no quote history (pre-2026-12-03) |
| JMLL7WAC7 | 7 | 2026-11-15T17:34:50.000000Z | 2026-11-15 | 0.0150 | 1-5c | n/a | N/N/N | n/a | n/a | 0.1378 | n/a | n/a | n/a | n/a | no quote history (pre-2026-12-03) |
| O6Z5PDBOT | 3 | 2026-11-23T23:46:46.000000Z | 2026-11-23 | 0.0170 | 1-5c | n/a | N/N/N | n/a | n/a | 0.0868 | n/a | n/a | n/a | n/a | no quote history (pre-2026-12-03) |
| EQHM5AIM6 | 4 | 2026-11-23T23:47:20.000000Z | 2026-11-23 | 0.0057 | <1c | n/a | N/N/N | n/a | n/a | 0.0393 | n/a | n/a | n/a | n/a | no quote history (pre-2026-12-03) |
| L3CEE6RLF | 3 | 2026-11-23T23:48:01.000000Z | 2026-11-23 | 0.0170 | 1-5c | n/a | N/N/N | n/a | n/a | 0.0513 | n/a | n/a | n/a | n/a | no quote history (pre-2026-12-03) |
| Y4IYDN6QQ | 4 | 2026-11-26T22:01:21.379499Z | 2026-11-26 | 0.3410 | 20-50c | n/a | N/N/N | n/a | n/a | 0.0027 | n/a | n/a | n/a | n/a | no quote history (pre-2026-12-03) |
| DZC6HKOSV | 6 | 2026-12-01T23:40:55.230077Z | 2026-12-01 | 0.6750 | >=50c | n/a | N/N/N | n/a | n/a | -0.0001 | n/a | n/a | n/a | n/a | no quote history (pre-2026-12-03) |
| VO3BHZ4WH | 6 | 2026-12-01T23:41:40.259294Z | 2026-12-01 | 0.6560 | >=50c | n/a | N/N/N | n/a | n/a | -0.0067 | n/a | n/a | n/a | n/a | no quote history (pre-2026-12-03) |
| 7GL3BFDWF | 6 | 2026-12-01T23:41:50.207211Z | 2026-12-01 | 0.5210 | >=50c | n/a | N/N/N | n/a | n/a | -0.0182 | n/a | n/a | n/a | n/a | no quote history (pre-2026-12-03) |
| ETZWH56EH | 8 | 2026-12-02T01:42:40.207650Z | 2026-12-01 | 0.0150 | 1-5c | n/a | N/N/N | n/a | n/a | 0.2756 | n/a | n/a | n/a | n/a | no quote history (pre-2026-12-03) |
| KIVSNQIMD | 2 | 2026-12-03T18:26:10.634540Z | 2026-12-03 | 0.7290 | >=50c | 14.28 | N/Y/Y | -0.0247 | 0.0167 | -0.0011 | -0.0494 | -0.0494 | NCAAB | False | stale snapshot |
| HRLV5F5D7 | 7 | 2026-12-09T22:22:37.627375Z | 2026-12-09 | 0.4790 | 20-50c | 18.74 | N/Y/Y | -0.0746 | 0.0214 | -0.0747 | -0.0861 | -0.1225 | NCAAB | False | stale snapshot |
| NDZJIZTZN | 5 | 2026-12-25T18:23:19.614135Z | 2026-12-25 | 0.3310 | 20-50c | 14.78 | N/Y/Y | -0.0003 | 0.0305 | n/a | -0.0003 | -0.0126 | mixed | False | stale snapshot |
| X4NDKKZB4 | 8 | 2026-12-25T18:41:18.315874Z | 2026-12-25 | 0.3730 | 20-50c | n/a | N/N/N | n/a | n/a | -0.0393 | n/a | n/a | n/a | n/a | missing quote tickers: leg_ticker_missing_in_quote_log x4 |

## 3. Haircut curve h(K) = 1 - prod(ask_i)/p_fill (primary <=10 min gate)
| K bucket | n | n_days | date_min | date_max | h_ask mean | h_ask median | CI95 date-cluster | CI95 ticket-cluster | h_shrunk (k0=10) | status |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 0.2507 | TOO SHORT (n=0) |
| 3 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 0.2507 | TOO SHORT (n=0) |
| 4 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 0.2507 | TOO SHORT (n=0) |
| 5 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 0.2507 | TOO SHORT (n=0) |
| 6 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 0.2507 | TOO SHORT (n=0) |
| 7 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 0.2507 | TOO SHORT (n=0) |
| 8 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 0.2507 | TOO SHORT (n=0) |
| 9-12 | 0 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | 0.2507 | TOO SHORT (n=0) |
| 13-17 | 2 | 1 | 2026-12-17 | 2026-12-17 | 0.4455 | 0.4455 | [0.4455, 0.4455] | [0.4379, 0.4531] | 0.2831 | TOO SHORT |
| 18-28 | 12 | 4 | 2026-12-03 | 2026-12-26 | 0.2182 | 0.2505 | [-0.0066, 0.3373] | [0.1054, 0.3306] | 0.2329 | TOO SHORT |
| 29+ | 14 | 5 | 2026-12-03 | 2026-12-16 | 0.2584 | 0.2561 | [0.0435, 0.4446] | [0.1109, 0.4042] | 0.2584 | TOO SHORT |

Isotonic monotone fit (10 min) + a-priori pseudo-count shrinkage k0=10; empty buckets carry the nearest non-empty isotonic level. See JSON for 30/60 min sensitivity and mid-price tables.

### Sensitivity 30 min and 60 min (raw cells with n>0)
| K | 30min n | 30min n_days | 30min h mean | 30min CI date | 30min h_mid | 60min n | 60min n_days | 60min h mean | 60min CI date | 60min h_mid |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | 1 | 1 | -0.0247 | [-0.0247, -0.0247] | 0.0167 | 1 | 1 | -0.0247 | [-0.0247, -0.0247] | 0.0167 |
| 5 | 1 | 1 | -0.0003 | [-0.0003, -0.0003] | 0.0305 | 1 | 1 | -0.0003 | [-0.0003, -0.0003] | 0.0305 |
| 7 | 1 | 1 | -0.0746 | [-0.0746, -0.0746] | 0.0214 | 1 | 1 | -0.0746 | [-0.0746, -0.0746] | 0.0214 |
| 9-12 | 2 | 2 | 0.1282 | [-0.0161, 0.2724] | 0.2014 | 2 | 2 | 0.1282 | [-0.0161, 0.2724] | 0.2014 |
| 13-17 | 8 | 4 | 0.2955 | [-0.0055, 0.3958] | 0.3903 | 9 | 5 | 0.2605 | [-0.0157, 0.3769] | 0.3624 |
| 18-28 | 29 | 6 | 0.2254 | [0.0564, 0.3538] | 0.3905 | 29 | 6 | 0.2254 | [0.0564, 0.3538] | 0.3905 |
| 29+ | 55 | 7 | 0.2496 | [0.0676, 0.4196] | 0.4999 | 55 | 7 | 0.2496 | [0.0676, 0.4196] | 0.4999 |

## 4. Stale-timestamp placebo (lag 30/60 min)
| K bucket | n | h lag0 | h lag30 | h lag60 | delta30 | delta60 | CI half-width (lag0) | flag |
|---|---|---|---|---|---|---|---|---|
| 2 | 1 | -0.0247 | -0.0494 | -0.0494 | -0.0247 | -0.0247 | n/a | CI_unavailable_n1 |
| 3 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | no matched fills |
| 4 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | no matched fills |
| 5 | 1 | -0.0003 | -0.0003 | -0.0126 | 0.0000 | -0.0123 | n/a | CI_unavailable_n1 |
| 6 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | no matched fills |
| 7 | 1 | -0.0746 | -0.0861 | -0.1225 | -0.0116 | -0.0479 | n/a | CI_unavailable_n1 |
| 8 | 0 | n/a | n/a | n/a | n/a | n/a | n/a | no matched fills |
| 9-12 | 2 | 0.1282 | 0.1246 | 0.1513 | -0.0035 | 0.0232 | 0.1443 | n/a |
| 13-17 | 9 | 0.2605 | 0.2653 | 0.2467 | 0.0048 | -0.0138 | 0.1955 | n/a |
| 18-28 | 29 | 0.2254 | 0.2235 | n/a | -0.0019 | n/a | 0.1487 | n/a |
| 29+ | 55 | 0.2496 | n/a | n/a | n/a | n/a | 0.1770 | n/a |

## 5. Break-even haircut frontier — FBQ-836 RT2/RT3/RT4 regenerated from panel.parquet
Regenerated panel pools: panel rows 7256; F1/F2 real-vig valid 4723; RT candidate legs 359 across 64 slates / 201 games. Stored FBQ-836 reference: `{"n": 1410, "roi_no_haircut": 0.004273100674987286, "haircut_assumed": 0.05, "roi_haircut": -0.004663069537778675, "hit_rate": 0.17872340425531916, "avg_prod_ask": 0.16091838868671487, "implied_break_even_h_point": 0.023909015681476478}`.

| combo | n | n_days | date_min | date_max | hit_rate | avg prod ask | mean fee | ROI(h=0) | h* point ROI=0 | h* CI-lower=0 (slate) | h* CI-lower=0 (anchor game) | h* CI-lower=0 (5-day block) | stored FBQ-836 h* point |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| rt_only_2leg | 1410 | 33 | 2024-09-08 | 2025-12-21 | 0.1801 | 0.1609 | 0.0135 | 0.0057 | 0.0315 | none (lowerCI@h0=-0.0942) | none (-0.0560) | none (-0.1192) | 0.0239 |
| rt_only_3leg | 2078 | 29 | 2024-09-08 | 2025-12-21 | 0.0905 | 0.0667 | 0.0100 | 0.0138 | 0.1520 | none (lowerCI@h0=-0.0581) | none (-0.0346) | none (-0.0712) | 0.2347 |
| rt_only_4leg | 1499 | 23 | 2024-09-08 | 2025-12-07 | 0.0560 | 0.0274 | 0.0100 | 0.0186 | >0.30 (0.3320) | none (lowerCI@h0=-0.0346) | none (-0.0215) | none (-0.0362) | 0.3095 |

- CI-lower break-even h*: **none** for RT2/RT3/RT4 under any clustering (slate-date, anchor-game, 5-day block): the 95% CI lower bound is already <0 at h=0 and falls as h rises, so no non-negative haircut gives a positive lower bound. Even at zero haircut, no RT combo has a positive clustered CI lower bound.
- Stored FBQ-836 point break-even h* (roi_no_haircut/hit_rate) = RT2 0.0239, RT3 0.2347, RT4 0.3095; regenerated panel gives RT2 0.0315, RT3 0.1520, RT4 0.3320 (formula 0.3320). Directionally identical: the required h* for RT2 is ~2-3%, far above the measured 2-leg haircut (~-0.1% to -2.5% under stale snapshots); RT3/RT4 require much larger h (~15-33%).

ROI grid (mean $ PnL per $1 nominal ticket, FBQ-836 convention; h=0..0.30):

| h | RT2 ROI [CI95 slate] | RT3 ROI [CI95 slate] | RT4 ROI [CI95 slate] |
|---|---|---|---|
| 0.00 | 0.0057 [-0.0942, 0.1198] | 0.0138 [-0.0581, 0.0962] | 0.0186 [-0.0346, 0.0875] |
| 0.02 | 0.0021 [-0.0958, 0.1136] | 0.0119 [-0.0586, 0.0928] | 0.0175 [-0.0347, 0.0850] |
| 0.04 | -0.0015 [-0.0974, 0.1073] | 0.0101 [-0.0589, 0.0894] | 0.0164 [-0.0348, 0.0825] |
| 0.05 | -0.0033 [-0.0982, 0.1041] | 0.0092 [-0.0592, 0.0877] | 0.0158 [-0.0349, 0.0813] |
| 0.06 | -0.0051 [-0.0992, 0.1009] | 0.0083 [-0.0595, 0.0859] | 0.0152 [-0.0349, 0.0800] |
| 0.08 | -0.0087 [-0.1008, 0.0948] | 0.0065 [-0.0600, 0.0819] | 0.0141 [-0.0350, 0.0773] |
| 0.10 | -0.0123 [-0.1022, 0.0884] | 0.0047 [-0.0606, 0.0786] | 0.0130 [-0.0350, 0.0749] |
| 0.12 | -0.0159 [-0.1041, 0.0820] | 0.0029 [-0.0610, 0.0752] | 0.0119 [-0.0352, 0.0723] |
| 0.14 | -0.0196 [-0.1058, 0.0760] | 0.0011 [-0.0613, 0.0714] | 0.0108 [-0.0353, 0.0698] |
| 0.16 | -0.0232 [-0.1076, 0.0701] | -0.0007 [-0.0620, 0.0679] | 0.0096 [-0.0354, 0.0672] |
| 0.18 | -0.0268 [-0.1093, 0.0638] | -0.0025 [-0.0627, 0.0645] | 0.0085 [-0.0355, 0.0647] |
| 0.20 | -0.0304 [-0.1109, 0.0578] | -0.0043 [-0.0632, 0.0611] | 0.0074 [-0.0356, 0.0621] |
| 0.22 | -0.0340 [-0.1126, 0.0516] | -0.0062 [-0.0637, 0.0575] | 0.0063 [-0.0357, 0.0596] |
| 0.24 | -0.0376 [-0.1145, 0.0453] | -0.0080 [-0.0643, 0.0539] | 0.0052 [-0.0359, 0.0572] |
| 0.25 | -0.0394 [-0.1155, 0.0423] | -0.0089 [-0.0646, 0.0521] | 0.0046 [-0.0359, 0.0560] |
| 0.26 | -0.0412 [-0.1164, 0.0391] | -0.0098 [-0.0648, 0.0502] | 0.0040 [-0.0359, 0.0548] |
| 0.28 | -0.0448 [-0.1187, 0.0333] | -0.0116 [-0.0651, 0.0466] | 0.0029 [-0.0360, 0.0523] |
| 0.30 | -0.0484 [-0.1200, 0.0271] | -0.0134 [-0.0656, 0.0431] | 0.0018 [-0.0361, 0.0498] |

Comparison to measured h(K) with CI:
- 2-8 leg measured h is absent under the primary <=10 min gate (TOO SHORT). Under 30/60 min sensitivity, K=2 has n=1 (h_ask=-0.0247, ticket KIVSNQIMD), K=5 n=1, K=7 n=1; K=8 remains unmatched (4 PROT tickers missing). All have n_days=1 and no CI.
- FBQ-706 2-leg exact curve reference: n=162 pregame, direct 2-leg rows=1, h2=price/prod_asks median=1.0255 (CI [1.020147456939403, 1.0314207683656227]) -> h_equiv=0.0249.
- FBQ-778 reference: posted_mult / leg-ask product median=1.0000 (max abs dev 0.0000): posted_mult embeds no haircut.

## 6. Replacement haircut table (for later studies)
| K bucket | h_replacement (shrunk) | h_raw | CI95 date-cluster | n | n_days | date_min | date_max | source | status | recommended_for_use |
|---|---|---|---|---|---|---|---|---|---|---|
| 2 | -0.0324 | -0.0247 | [-0.0247, -0.0247] | 1 | 1 | 2026-12-03 | 2026-12-03 | sensitivity_30min | TOO SHORT | False |
| 3 | n/a | n/a | n/a | 0 | 0 | n/a | n/a | no_measured_fill | TOO SHORT | False |
| 4 | n/a | n/a | n/a | 0 | 0 | n/a | n/a | no_measured_fill | TOO SHORT | False |
| 5 | -0.0302 | -0.0003 | [-0.0003, -0.0003] | 1 | 1 | 2026-12-25 | 2026-12-25 | sensitivity_30min | TOO SHORT | False |
| 6 | n/a | n/a | n/a | 0 | 0 | n/a | n/a | no_measured_fill | TOO SHORT | False |
| 7 | -0.0370 | -0.0746 | [-0.0746, -0.0746] | 1 | 1 | 2026-12-09 | 2026-12-09 | sensitivity_30min | TOO SHORT | False |
| 8 | n/a | n/a | n/a | 0 | 0 | n/a | n/a | no_measured_fill | TOO SHORT | False |
| 9-12 | 0.1282 | 0.1282 | [-0.0161, 0.2724] | 2 | 2 | 2026-12-17 | 2026-12-26 | sensitivity_30min | TOO SHORT | False |
| 13-17 | 0.2831 | 0.4455 | [0.4455, 0.4455] | 2 | 1 | 2026-12-17 | 2026-12-17 | primary_10min | TOO SHORT | False |
| 18-28 | 0.2329 | 0.2182 | [-0.0066, 0.3373] | 12 | 4 | 2026-12-03 | 2026-12-26 | primary_10min | TOO SHORT | False |
| 29+ | 0.2584 | 0.2584 | [0.0435, 0.4446] | 14 | 5 | 2026-12-03 | 2026-12-16 | primary_10min | TOO SHORT | False |

Cells with n_days < 14 are flagged **TOO SHORT** and can never be EDGE. Do not consume the 2-8 leg row as a measured haircut: n=0 under primary gate and n=1 under sensitivity; use as a lower-bound/selection-biased diagnostic only.

## 7. Multiplicity, verdict and confidence
- Full tested grid: 104 tests (11 K-bucket h>0 cells + 3 frontier K x 31 h-grid ROI>0). BH q<=0.05: 0; Holm q<=0.05: 0. n=0/n=1 haircut cells have no p-value.
- EDGE-pass cells: `[]`.
- Verdict: **TOO SHORT**; confidence **high**. EDGE=False, DEPLOYABLE_FIX=False.
  1. No 2-8 leg fill matches the primary <=10-minute quote snapshot gate (n=0 across all K=2..8).
  2. Of 24 total 2-8 leg fills, only 4 fall inside the quote_time_log era (Dec 3 K=2, Dec 9 K=7, Dec 25 K=5 and K=8); the 3 that match have nearest pre-fill snapshots 14.3-18.7 minutes stale (30-min sensitivity only), and the Dec 25 K=8 fill has 4 PROT leg tickers missing from quote_time_log. Pre-Dec-3 fills have zero quote history.
  3. 2-8 leg cells have n_days<=3 (<14) at every sensitivity gate -> TOO SHORT; no EDGE claim possible.
  4. No EDGE or DEPLOYABLE_FIX claim; break-even frontier shows FBQ-836 RT2/RT3/RT4 need h above the point break-even to be negative; no cell passes dual-cluster CI>0 + Holm q<0.05 + n_days>=14.

## 8. Artifacts and hygiene
- Script / JSON / MD: `slq086_empirical_multileg_rfq_haircut_curve_2_to_8_legs_breakeven_frontier.py`, `slq086_empirical_multileg_rfq_haircut_curve_2_to_8_legs_breakeven_frontier.json`, `slq086_empirical_multileg_rfq_haircut_curve_2_to_8_legs_breakeven_frontier.md`.
- No existing git-tracked study report overwritten. No raw prediction dumps written or left behind. No bets, live APIs, SQLite writes, credential reads, recorder/live-process touches, or git commit/push.
- Runtime 94.5s.
