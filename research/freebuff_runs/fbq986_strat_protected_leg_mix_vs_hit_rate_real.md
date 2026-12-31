# FBQ-986: Protected-leg share in real tickets — does adding safe legs improve the posted multiple per unit risk?

Generated: 2026-12-31T04:09:19.399450+00:00. Research only: no bets, no trading APIs, no SQLite opened, no live/recorder changes, no secrets, no git push/commit. Preregistration written before scoring: `research/freebuff_runs/fbq986_preregistration.json`.

## Verdict: NO EDGE

- **Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False). Confidence: high against a positive protected-leg quote quirk on the evaluated real-ticket panel (5,324 protected legs over 10 ET dates; 128 complete protected tickets); moderate overall because protected legs are absent from F3 (`quote_time_log`) and from 2023-24..2025-26 historical panels, and the EDGE gate's >=15 ET-date and dual-baseline (B1 close + Kalshi mid) checks cannot be met for *PROT legs with local data.
- **Strongest counterargument first:** Kalshi combo `posted_mult` is mechanically `1 / product(leg side_ask)` (verified on every ticket here with per-leg asks and in FBQ-821 245/245), so adding a protected leg with ask `a` multiplies `posted_mult` by exactly `1/a` — there is no independent quote term to exploit unless protected legs realize hit rates above their asks after fees, or the actual RFQ fill multiple gives protected-heavy tickets a higher multiple than posted. The market already prices the *PROT 1H-exit protection: FBQ-742/Exp332 estimate its value at ~1.06c at p0=0.90 vs a 1.7-1.9c observed *PROT ask surcharge; exact ceil taker fees and the 1-cent fee floor further reduce any edge. On this real-ticket panel protected legs realize **below** their ask and have **worse** fee-adjusted ROI than matched non-protected legs.

## 1. Data audit and guardrails
- **Inputs:** `data/real_kalshi_combos.jsonl` read-only (2,881 rows, 697 unique ticket tickers; events {'leg_grades': 1093, 'settlement': 690, 'none': 390, 'missed_legs_final_regrade': 290, 'combo_fill': 219, 'accept_fill': 77, 'accept_fill_reconstructed': 47, 'leg_grades_update': 34, 'close': 19, 'ev_correction': 7, 'fill_reconciliation': 5, 'combo_group': 3, 'correction': 3, 'combo_placed': 3, 'ticket_dead_unsettled': 1}). `research/claude_handoff/real_ticket_legs_export.csv` (24,798 legs / 715 tickets; brief path `research/runpod_gpu/batch19_build/data/real_ticket_legs_export.csv` does not exist — verified fallback used). Field verification: export `is_protected` == *PROT series (0 mismatches); JSON leg `protected` == *PROT series (6753 legs, 0 mismatches); JSON `leg.protected` set == export `is_protected` set on 597/681 matched tickets.
- **Leg panel (settled hit/miss, real ask at fill):** 19,113 legs / 496 tickets / 45 ET dates (2026-10-21..2026-12-30); protected 5,324 vs non-protected 13,789; protected sports {'nba': 4746, 'nfl': 578}. ET dates converted from UTC `time_placed_utc` to America/New_York; ticker game dates parsed separately as ET game dates; 2026-11-28/29 excluded (1313 legs); void/unfinalized/DNP excluded from hit/miss panels.
- **Ticket panel:** 676 tickets; posted_mult 366, fill_mult 359, both 352; complete settled outcomes 556 (128 protected; 18 wins). Fixed `fill_mult` (recorded all-in multiple incl. recorded combo fee) recovers pre-fee price via `p*(1+0.07*(1-p)) = 1/fill_mult` (median residual ~0 on rows with recorded pre-fee cost/contracts). Mandated exact ceil fee per contract applied to every gate/ROI number; recorded actual combo fees reported separately.
- **Guardrails:** exact ceil taker fee `ceil(0.07*p*(1-p)*100)/100`; spread <=0.05 enforced on F3 (not recorded on real selected ticket legs — limitation); zero `translated_main_fair` rows; no synthetic-ask ROI claim; no maker-ROI claim; no SGP product claim; no SQLite opened; no bets/RFQs/API calls; no live files touched; no existing git-tracked report overwritten.

## 2. Preregistered primary test (matched protected vs non-protected legs)
- **Panel:** ET dates with protected legs (10 dates), NBA/NFL, 8,942 settled legs (5,324 protected). **Common-support strata** = (ET date, base series family, 5-cent ask band): 99 strata, 3,591 legs (1,777 protected / 1,814 control), 5 ET dates, 68 games; legs come from 85 protected tickets and 86 control tickets (effective clusters are much smaller than the leg count). Common support covers 2026-12-21..26 only: on 2026-12-27..29 non-protected legs in this export are team markets (KXNBATEAMTOTAL/KXNBASPREAD) while protected legs are player props, so no within-series/date match exists; 3,113 protected legs on those dates are outside common support.

| protected-leg ET date | legs | tickets | mean ask | hit rate | fee-adj ROI (mean per leg) |
|---|---:|---:|---:|---:|---:|
| 2026-11-10 | 16 | 3 | 0.8137 | 0.5000 | -41.1402% |
| 2026-11-27 | 10 | 1 | 0.6360 | 0.5000 | -39.1678% |
| 2026-12-21 | 692 | 27 | 0.8864 | 0.8107 | -9.8334% |
| 2026-12-22 | 191 | 12 | 0.8851 | 0.8220 | -8.5780% |
| 2026-12-23 | 257 | 16 | 0.9286 | 0.8949 | -4.8830% |
| 2026-12-25 | 165 | 14 | 0.8782 | 0.8182 | -7.8680% |
| 2026-12-26 | 880 | 16 | 0.9142 | 0.8693 | -6.1496% |
| 2026-12-27 | 1584 | 29 | 0.9204 | 0.9318 | +0.0063% |
| 2026-12-28 | 1150 | 30 | 0.9135 | 0.9322 | +0.9645% |
| 2026-12-29 | 379 | 22 | 0.9220 | 0.9261 | -0.6693% |

- Date pattern: protected legs were below ask on 2026-12-21/22/23/25/26 and tiny 2026-11-10/27; they were roughly at/above ask on 2026-12-27/28/29 (~0.6pct mean ROI). The preregistered matched test covers the only 5 dates with same-series controls.

| endpoint | matched delta (prot − ctrl) | 95% CI ET-date | p_date | 95% CI game | p_game | raw delta |
|---|---:|---|---:|---|---:|---:|
| Fee-adjusted ROI per $1 | -0.0774 | [-0.0983, -0.0485] | 0.0020 | [-0.1286, -0.0367] | 0.0020 | -0.0661 |
| hit − ask | -0.0706 | [-0.0895, -0.0446] | 0.0020 | [-0.1152, -0.0340] | 0.0020 | -0.0601 |
| Fee-adjusted profit per leg | -0.0706 | [-0.0894, -0.0443] | 0.0020 | [-0.1149, -0.0342] | 0.0020 | -0.0597 |
| Realized log-wealth b=0.01 | -0.0008 | [-0.0010, -0.0005] | 0.0020 | [-0.0013, -0.0004] | 0.0020 | -0.0007 |

- **Protection-value sensitivity (upper bound):** crediting the documented 1.173% *PROT 1H-exit scalar refund at the full ask to protected legs changes the matched fee-adjusted ROI delta to -0.0658 (date CI [-0.0867, -0.0369], p=0.0020; game CI [-0.1174, -0.0191], p=0.0140). It remains negative.
- **Reading:** Protected legs do NOT improve the posted multiple per unit risk. Their matched fee-adjusted ROI delta is -7.7392% vs non-protected controls and hit-rate minus ask delta is -0.0706. Because `posted_mult = 1/Πask`, adding a protected leg multiplies the posted multiple by `1/ask` while the true probability rises by `p_hit`; the measured `p_hit/ask` below 1 means the posted multiple rises MORE than the true probability justifies — but in the buyer's **disfavour**, and the 1-cent exact fee floor makes it worse.

## 3. Secondary real-ticket results

### 3.1 Exact same-leg *PROT vs standard pairs
- 73 keys (identical base series + game + player + line + side present in both *PROT and standard series), 5 ET dates, 21 games; outcomes identical on 100.0% of keys (same event). Mean ask *PROT 0.8833 vs standard 0.8684.
- Paired ask surcharge (PROT − STD): **+0.0149** (date CI [0.0108, 0.0200], p=0.0020; game CI [0.0107, 0.0198]). Paired fee-adjusted ROI difference: -1.4657% (date CI [-1.7379%, -1.2471%], p=0.0020). Surcharge minus 1H-exit protection upper-bound value: +0.0047 (CI [0.0001, 0.0100], p=0.0380).
- Same event, same outcome, higher price: the *PROT label costs ~1.5c more per $1 face while the binary outcome is identical. Even crediting the full documented 1H-exit scalar hazard, the surcharge exceeds the protection value.

### 3.2 Tickets matched by non-protected leg structure
- **Exact non-protected leg-set groups:** 8 nested ticket pairs sharing an identical non-protected leg set (from export; 7 with both fill multiples). Posted ratio over product(1/ask) of added protected legs median 1.0000 (mechanical identity confirmation); actual fill_mult ratio median 1.9356 (fell in 1/7 pairs); **change in fill_mult/posted_mult median 0.6369, below 1 in 7/7 pairs** — the actual fill multiple rose less than the posted multiple in every nested pair with both prices.

| base ticket → big ticket (ticker tail; target) | legs | added *PROT legs | posted ratio | Π(1/ask added) | fill_mult ratio | fill/posted change |
|---|---:|---:|---:|---:|---:|---:|
| AV6C2BC6R (NAx) → QF5TMGMHW (NAx) | 58→65 | 7 | NA | 2.5389 | NA | NA |
| XDPFDHQZU (250x) → PRKJHJJXR (1000x) | 70→82 | 12 | 4.2923 | 4.2923 | 2.5834 | 0.6019 |
| XDPFDHQZU (250x) → T7JK5JMKD (500x) | 70→77 | 7 | 2.1874 | 2.1874 | 1.7222 | 0.7874 |
| T7JK5JMKD (500x) → PRKJHJJXR (1000x) | 77→82 | 5 | 1.9623 | 1.9623 | 1.5000 | 0.7644 |
| YW6W4GFLJ (100x) → PRKJHJJXR (1000x) | 63→82 | 19 | 10.2697 | 10.2696 | 5.0002 | 0.4869 |
| YW6W4GFLJ (100x) → XDPFDHQZU (250x) | 63→70 | 7 | 2.3926 | 2.3926 | 1.9356 | 0.8090 |
| YW6W4GFLJ (100x) → T7JK5JMKD (500x) | 63→77 | 14 | 5.2336 | 5.2335 | 3.3335 | 0.6369 |
| UPBEBK3RN (250x) → A4YFKCISY (500x) | 99→107 | 8 | 2.6577 | 2.6577 | 0.3968 | 0.1493 |

- Example: the 99→107 leg nested pair (D28_OPEN 250X → 500X) adds 8 protected legs (asks 0.88-0.89) and raises posted_mult exactly by the product of 1/ask (2.6577 vs 2.6577), but the actual filled all-in multiple **falls** from 400.0x to 158.73x (fill/posted change 0.149). Across the other nested pairs fill/posted also declines (median change 0.64): added protected legs deliver less actual multiple than posted.
- **Structure-matched tickets (nearest non-protected-structure control on same ET date):** 106 protected tickets, 159 non-protected tickets, 106 matched pairs (43 distinct controls), 8 protected ET dates.

| matched ticket diff (protected − control) | estimate | 95% CI date | p_date | n |
|---|---:|---|---:|---:|
| fill_mult / posted_mult | -0.1719 | [-0.3253, 0.0432] | 0.1099 | 106 |
| pre-fee fill / posted | -0.1900 | [-0.3462, 0.0434] | 0.0959 | 106 |
| expected log-wealth b=0.01 | -0.0049 | [-0.0068, -0.0027] | 0.0020 | 105 |
| log(posted_mult × Π p_model) | -2.6864 | [-4.8207, -1.1330] | 0.0020 | 105 |
| realized log-wealth b=0.01 (ceil fee) | +0.0002 | [-0.0006, 0.0015] | 0.8472 | 106 |
| ticket ROI recorded all-in fee | +4.4672 | [-0.0620, 14.1969] | 0.6474 | 106 |

| ticket regression log(fill_mult/posted_mult) | coefficient | 95% CI date | p_date | 95% CI game | p_game |
|---|---:|---|---:|---|---:|
| prot_share | +0.1016 | [-0.1185, 0.3628] | 0.3950 | [-0.0381, 0.2547] | 0.1500 |
| log_n | -0.1379 | [-0.2142, -0.0498] | 0.0100 | [-0.2112, -0.0731] | 0.0050 |
| same_game_share | -0.5100 | [-0.8544, -0.1226] | 0.0150 | [-0.8631, -0.1085] | 0.0150 |
| log_target | -0.0610 | [-0.1062, -0.0055] | 0.0400 | [-0.0954, -0.0256] | 0.0050 |
| intercept | +1.4779 | [1.2189, 1.7511] | 0.0000 | [1.2657, 1.6973] | 0.0000 |

- n=265 tickets with posted_mult+fill_mult+complete outcome; 265 rows in raw fill/posted comparison. Raw protected-vs-control fill/posted diff -0.0606 (p=0.5754).
- **Ticket win / expected log-wealth:** complete tickets won 1.8868% (protected) vs 0.6289% (control) raw; realized fee-adjusted ticket ROI (recorded all-in fee) diff +447.5596% (p=0.7512).

### 3.3 Walk-forward leg calibration model (OOS)
- Expanding ET-date WF logistic model on 18,700 OOS legs / 41 ET dates / 958 games (5,324 protected); folds {'F3': 7234, 'expanding_pre_dec': 4760, 'F4_reserve': 3373, 'F1': 2085, 'F2': 1248}. Features: logit(ask), is_protected, ask band, sport, top base-series dummies, model_prob with missing flag; fit strictly on earlier ET dates.
- **model − ask:** ΔBrier +0.00232 (date CI [0.00071, 0.00482], p=0.0020; game CI [0.00066, 0.00409], p=0.0100); Δlog-loss +0.00761 (date CI [0.00322, 0.01368], p=0.0020; game CI [0.00203, 0.01333], p=0.0080); n=18700.
- **model(+prot) − base(no prot):** ΔBrier +0.00077 (date CI [-0.00004, 0.00173], p=0.0819; game CI [-0.00039, 0.00218], p=0.2058); Δlog-loss +0.00244 (date CI [0.00009, 0.00457], p=0.0400; game CI [-0.00143, 0.00664], p=0.2258); n=18700.
- **model − closing price (non-prot subset):** ΔBrier +0.00063 (date CI [-0.00377, 0.00521], p=0.7872; game CI [-0.00155, 0.00274], p=0.5574); Δlog-loss +0.00234 (date CI [-0.00934, 0.01380], p=0.7093; game CI [-0.00427, 0.00849], p=0.4995); n=7695.
- Model beats Kalshi/ask on both Brier and log-loss point estimate: **False** (significant both clusters: False); beats closing price point estimate: **False** (significant: False). B1_market_close is not archived on real ticket legs (closing_market_price covers non-protected legs only); Kalshi mid is not recorded on ticket legs.

| OOS rule (real ask, exact ceil fee) | n | dates | ROI cap-wt | 95% CI date | p_date | 95% CI game | p_game |
|---|---:|---:|---:|---|---:|---|---:|
| all | 18,700 | 41 | -2.3353% | [-3.6951%, -1.2629%] | 0.0050 | [-3.5631%, -1.1927%] | 0.0050 |
| prot_only | 5,324 | 10 | -2.9312% | [-7.5208%, -0.5947%] | 0.0100 | [-5.3849%, -0.7755%] | 0.0100 |
| nonprot_only | 13,376 | 41 | -2.0865% | [-3.0256%, -1.1586%] | 0.0050 | [-3.5001%, -0.7802%] | 0.0100 |
| high_ask_ge085 | 14,597 | 38 | -1.5369% | [-2.7154%, -0.5205%] | 0.0100 | [-2.8013%, -0.3105%] | 0.0150 |
| prot_high_ask_ge085 | 4,921 | 10 | -2.1812% | [-6.3835%, -0.3047%] | 0.0150 | [-4.2131%, -0.2628%] | 0.0349 |
| model_ev_pos | 5,811 | 37 | -1.5604% | [-3.2866%, 0.2456%] | 0.0998 | [-3.3807%, 0.1528%] | 0.0848 |

- Protected-rule fold ROI: {"F3": {"n": 3769, "roi_cap": -0.04154736468776763, "dates": 6}, "F4_reserve": {"n": 1529, "roi_cap": 0.005064167308222021, "dates": 2}, "expanding_pre_dec": {"n": 26, "roi_cap": -0.3440968718466196, "dates": 2}}; price+date-matched placebo: PROT ROI mean -3.1165% vs placebo -12.9193%, diff +9.8028% (date CI [-7.7515%, 25.4445%], p=0.7133).

## 4. F3 Dec-2026 Design B secondary execution check
- F3 derived panel from full `quote_time_log` (653 parquet files) + `results.jsonl` (38,257 lines): 37,485 rows, 37,485 valid rows / 20 ET dates / 571 games; coverage gate (>=15 dates & >=23k legs) = **True**. *PROT rows in F3: **0** (series ['KXNBA3PT', 'KXNBAAST', 'KXNBAPTS', 'KXNBAREB', 'KXNCAAMBGAME', 'KXNCAAMBSPREAD', 'KXNCAAMBTOTAL', 'KXNHLPTS']) — protected legs cannot be tested in F3.
- Kalshi mid available: True; B1_market_close available: False (F3 derived panel has no B1_market_close column; quote_time_log carries Kalshi quotes only).

| fold | train n | test n | test dates | Brier model | Brier mid | d Brier vs mid (p_date) | d log-loss vs mid (p_date) |
|---|---:|---:|---:|---:|---:|---|---|
| fold1 | 7,523 | 12,130 | 7 | 0.1403 | 0.1398 | +0.00049 (0.0349) | +0.00133 (0.1047) |
| fold2 | 19,653 | 7,330 | 3 | 0.1361 | 0.1360 | +0.00004 (0.0798) | +0.00021 (0.0798) |
| fold3 | 26,983 | 10,502 | 6 | 0.1339 | 0.1339 | -0.00002 (0.6783) | +0.00005 (0.6633) |

| F3 OOS rule | n | dates | ROI cap-wt | 95% CI date | p_date | 95% CI game | p_game |
|---|---:|---:|---:|---|---:|---|---:|
| all | 29,962 | 16 | -4.4807% | [-4.5826%, -4.3749%] | 0.0050 | [-4.5671%, -4.3907%] | 0.0050 |
| ask_ge_085 | 7,522 | 16 | -2.4169% | [-3.0319%, -1.8771%] | 0.0050 | [-3.3420%, -1.4865%] | 0.0050 |
| ask_ge_090 | 4,765 | 16 | -1.9442% | [-2.6856%, -1.3229%] | 0.0050 | [-2.9026%, -1.1249%] | 0.0050 |
| ask_085_095 | 6,049 | 16 | -2.4603% | [-3.0865%, -1.7796%] | 0.0050 | [-3.4092%, -1.4628%] | 0.0050 |
| ask_lt_080 | 20,164 | 16 | -7.0833% | [-8.1314%, -5.9810%] | 0.0050 | [-8.2669%, -6.0069%] | 0.0050 |
| model_ev_pos | 110 | 7 | -25.7610% | [-55.7002%, -8.0264%] | 0.0050 | [-50.8180%, -1.0787%] | 0.0299 |

## 5. Historical full-season walk-forward (real-vig consensus_main, NBA 2023-24..2025-26)
- Rows 147,886; seasons {'2024-25': 50512, '2023-24': 49424, '2025-26': 47950}; sports {'NBA': 147886}; no *PROT series exist historically and B1_market_close is unavailable (no *PROT series in historical real-vig data; B1_market_close unavailable locally). High-ask (>=0.80) subset: {"n": 218, "seasons": {"2024-25": 122, "2023-24": 52, "2025-26": 44}, "hit": 0.7889908256880734, "ask_mean": 0.835347056388855, "fair_mean": 0.7807318568229675, "roi_mean": -0.074212847486942}.

| fold | train | test n | dates | games | ΔBrier vs consensus fair (p_date) | Δlog-loss vs fair (p_date) | ROI ask>=0.80 |
|---|---|---:|---:|---:|---|---|---|
| H1_2024-25 | 2023-24 → 2024-25 | 50,512 | 162 | 439 | -0.00025 (0.0599) | -0.00053 (0.0648) | -4.1992% (n=122) |
| H2_2025-26 | 2023-24,2024-25 → 2025-26 | 47,950 | 161 | 435 | -0.00027 (0.0499) | -0.00055 (0.0449) | -5.7413% (n=44) |

## 6. Mandatory autonomous feature discovery (all cells in BH/Holm)

| candidate | panel | n | dates | ΔBrier | p_brier | Δlog-loss | p_logloss |
|---|---|---:|---:|---:|---:|---:|---:|
| pbp_nfl_prior_targets_5 | real_legs_pbp | 303 | 3 | +0.01184 | 0.0948 | +0.02558 | 0.6185 |
| pbp_nfl_prior_target_share_5 | real_legs_pbp | 303 | 3 | +0.00714 | 0.0050 | +0.02003 | 0.0050 |
| pbp_nfl_prior_redzone_targets_5 | real_legs_pbp | 303 | 3 | +0.00515 | 0.0050 | +0.01236 | 0.0050 |
| pbp_nfl_prior_snap_pct_5 | real_legs_pbp | 303 | 3 | -0.00822 | 0.0948 | -0.02374 | 0.0948 |
| pbp_nfl_prior_team_pass_oe_3 | real_legs_pbp | 551 | 12 | +0.00010 | 0.9127 | +0.00168 | 0.8579 |
| odds_fair_dispersion | historical_H1H2 | 97600 | NA | -0.00000 | 0.0050 | -0.00000 | 0.0050 |
| odds_fair_move | historical_H1H2 | 97600 | NA | +0.00000 | 0.2045 | +0.00000 | 0.1546 |
| odds_vig_late_minus_mean | historical_H1H2 | 97600 | NA | -0.00000 | 0.0050 | -0.00000 | 0.0050 |
| odds_books_all | historical_H1H2 | 97600 | NA | -0.00000 | 0.0100 | -0.00000 | 0.0499 |
| prot_ask_surcharge_high_vs_low | exact_paired_PROT_keys | 73 | 5 | NA | NA | NA | NA |

- Verified source columns: `pbp_nfl_prior_targets_5`: research/feature_mart/pbp/nfl_opportunity.parquet (game_date, player, targets); `pbp_nfl_prior_target_share_5`: research/feature_mart/pbp/nfl_opportunity.parquet (game_date, player, targets, team_pass_attempts); `pbp_nfl_prior_redzone_targets_5`: research/feature_mart/pbp/nfl_opportunity.parquet (game_date, player, red_zone_targets); `pbp_nfl_prior_snap_pct_5`: research/feature_mart/pbp/nfl_snaps.parquet (game_date, player, offense_pct); `pbp_nfl_prior_team_pass_oe_3`: research/feature_mart/pbp/nfl_team_opportunity.parquet (game_date, team, team_pass_oe); `odds_fair_dispersion`: fbq984_work/inputs/hist_nba.parquet (prop_lines sport=basketball_nba) (odds_fair_dispersion; verified derived column); `odds_fair_move`: fbq984_work/inputs/hist_nba.parquet (odds_fair_move); `odds_vig_late_minus_mean`: fbq984_work/inputs/hist_nba.parquet (odds_vig_late_minus_mean); `odds_books_all`: fbq984_work/inputs/hist_nba.parquet (odds_books_all)

## 7. Multiplicity, gates and verdict
- Global ledger: 89 cells (89 finite p, two-sided date-cluster bootstrap p); BH q<=0.05: 37; Holm <=0.05: 0; min BH q=0.0148; min Holm p=0.1778.
- Gate checks (EDGE requires all): roi_positive=False, ci_roi_date_lo_positive=False, ci_roi_game_lo_positive=False, n_ge_50=True, dates_ge_15=False, bh_q_le_0.05=False, holm_le_0.05=False, consistent_fold_direction=False, beats_kalshi_mid_brier_logloss_point=False, beats_kalshi_mid_brier_logloss_sig=False, beats_b1_close_brier_logloss_point=False, beats_b1_close_brier_logloss_sig=False, beats_price_matched_placebo=False
- Gate blockers: Protected (*PROT) legs occur on only 10 ET dates (<15 EDGE date gate) and in zero F3/historical series; B1_market_close not archived for real combo legs or F3; Kalshi mid unavailable on real ticket legs; posted_mult is mechanically 1/product(side_ask) (verified), so a quote quirk must be in realized protected-leg calibration or actual RFQ fill multiple
- **Verdict detail:** On the common-support panel protected legs show a matched fee-adjusted ROI delta of -7.7392% vs non-protected controls (date CI [-9.8304%, -4.8463%], game CI [-12.8582%, -3.6686%]; 5 ET dates, 85 protected tickets — date bootstrap has only 5 clusters), hit-rate minus ask -0.0706, and the identical standard leg is ~1.5c cheaper. Adding protected legs raises posted_mult exactly by 1/ask (mechanical) and does not raise the expected multiple per unit risk; across nested tickets actual fill/posted fell in every pair with both prices. In the WF OOS model, is_protected does not improve Brier/log-loss and model-implied rules lose money after exact ceil fees. The practical process note is to prefer the standard series over *PROT when the identical leg is listed (surcharge exceeds 1H-exit value), but that is a routing note, not an ROI edge.

## 8. Frozen evaluator + blind recompute
- Frozen evaluator ran=True rc=0 blind_rc=0 temp_deleted=True; metrics: {"n": 18700, "hit_rate": 0.8697326203208556, "brier": 0.1087779539628561, "log_loss": 0.36794030395674776, "brier_model": 0.1087779539628561, "brier_market": 0.10645343315508021, "brier_skill_vs_market": -0.021836034206520694, "ece_10bin": 0.01724333813171295, "roi_pre_fee": -0.01032513715735003, "roi_post_fee": -0.02335270334458464, "p_value_roi_post_fee_le0": 1.0}; blind_result: {"result": "REPRO_OK_NO_EDGE", "n_recomputed": 18700, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 18700, "claimed": 18700.0, "units": "count", "recomputed": 18700, "diff": 0.0, "status": "MATCH"}, {"claim_path": "hit_rate", "metric": "hit_rate", "claimed_raw": 0.8697326203208556, "claimed": 0.8697326203208556, "units": "fraction", "recomputed": 0.8697326203208556, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier_model", "metric": "brier_model", "claimed_raw": 0.1087779539628561, "claimed": 0.1087779539628561, "units": "fraction", "recomputed": 0.1087779539628561, "d
- OOS predictions CSV is not kept (verdict is not EDGE or DEPLOYABLE FIX); temporary evaluator prediction/claim files were deleted immediately after the run and intermediate panel parquet dumps are not retained.

## 9. Next branches
1. Collect *PROT + standard quotes in `quote_time_log` (currently PROT series are absent from F3/historical panels) so the >=15 ET-date EDGE gate and dual-baseline calibration checks can be evaluated directly; include the scalar-p0 settlement path in outcomes.
2. Test the standard-vs-*PROT routing rule (prefer standard series when the identical leg is available, since the *PROT surcharge ~1.5c exceeds the 1H-exit protection value ~1.06c) in a forward shadow log over >=15 new ET dates.

## 10. Artifacts
- Report: `research/freebuff_runs/fbq986_strat_protected_leg_mix_vs_hit_rate_real.md`; metrics: `research/freebuff_runs/fbq986_strat_protected_leg_mix_vs_hit_rate_real.json`; script: `research/freebuff_runs/fbq986_strat_protected_leg_mix_vs_hit_rate_real.py`; preregistration: `research/freebuff_runs/fbq986_preregistration.json`; work summary: `research/freebuff_runs/fbq986_work/fbq986_fit_summary.json`.
- No git commit/push; no tracked study report overwritten; MASTER_FINDINGS appended once.