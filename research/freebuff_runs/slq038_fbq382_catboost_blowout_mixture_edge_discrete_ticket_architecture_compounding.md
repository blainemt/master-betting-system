# SLQ-038: FBQ-382 catboost blowout-mixture edge -> discrete-$1 ticket-architecture shootout

Generated 2026-12-23T23:30:43 | seed 3820388 | runtime 435s | model key `catboost_oblivious|bce|raw`

## 0. Verdict (read this first)

**NO EDGE — every architecture is TOO SHORT on the gated walk-forward folds; FBQ-382's razor-thin score edge does not convert into any tradable discrete-$1 ticket architecture.** (confidence: unknown)

| Arm | F1 | F2 | F3 | shadow maker gate | claim |
|---|---|---|---|---|---|
| T1_Taker_Singles | — (n=0, d=0) | — (n=0, d=0) | -0.362245 (n=2, d=2) | True | **TOO SHORT** |
| T2_Maker_Singles | — (n=0, d=0) | -1.086932 (n=2, d=2) | -0.067119 (n=366, d=15) | False | **TOO SHORT** |
| T3_CrossGame_Rollover | — (n=0, d=0) | 0.479904 (n=3, d=3) | -0.172857 (n=7, d=7) | True | **TOO SHORT** |
| T4_SameGame_Blowout_Bundle | — (n=0, d=0) | — (n=0, d=0) | -0.524941 (n=21, d=9) | True | **TOO SHORT** |
| T5_Sub25x_CrossGame_Combo | — (n=0, d=0) | 3.761905 (n=1, d=1) | -0.108346 (n=669, d=14) | True | **TOO SHORT** |

Gates applied: source: consensus_main / real Kalshi only (zero translated_main_fair); maker arms shadow-gated (shadow_quotes.db fill-conditional); date-clustered and gid-clustered CI lower bound > 0; BH q<=0.05 AND Holm adj<=0.05 on the full grid; replicated in F1 AND F2 (same arm, same variant); F3 same arm/variant ROI >= 0 at F2-selected tau; n_days >= 14 else TOO SHORT

### Strongest counterargument (lead)

FBQ-382's scoring gain is real but razor-thin: F1 dBrier `-0.000206` / dLogLoss `-0.001381` (n=267250), F2 dBrier `-0.000165` / dLogLoss `-0.001194` (n=255331) — verified here to 0.0% relative error (confidence: **high**). The counterargument is that a sub-0.00021 Brier improvement cannot pay exact cent-rounded Kalshi taker fees (`ceil(0.07*p*(1-p)*100)/100`), the Dec-2026 real ask gap (`+3.4c/+4.0c`), or FBQ-399's empirical maker fill rate `31.4%` with `+3.56pp` fill-conditional adverse selection. FBQ-382's own Dec-2026 maker ROI `+6.22%` used zero adverse selection and one date (3 games). This study confirms the counterargument on real-vig F3 data (15 dates, 23,063 legs): T1 taker `+3.4c` ROI `-0.362245` (n=2), T2 maker shadow/AS `3.56pp` ROI `-0.067119` (n=366), T4 same-game blowout bundle ROI `-0.524941` (n=21), T5 sub-25x cross-game combo ROI `-0.108346` (n=669). The bold common-Q4-pull correlation construction is **refuted**, not merely unproven: F3 K=2 same-game NO bundles hit `19.05%` vs independent `prod(p_model)=37.31%` (excess `-18.26pp`, date-cluster 95% CI `[-28.91pp, -1.89pp]`, cross-leg permutation p=1.000) — strong *negative* joint correlation, i.e. blowout-rotation tail dependence runs the wrong way for an all-legs-hit NO parcel. Confidence: **moderate** (15-date Dec-2026 sample, flagged TOO SHORT for walk-forward F1/F2 ticket counts).

Explicit confidence levels: scoring reproduction **high**; F1/F2 discrete ticket viability **unknown / TOO SHORT** (zero to 13 legs clear a 1pp real-vig hurdle on 159-161-date OOS seasons); F3 execution-drag rejection across all five arms **moderate**; `$10 -> $1M` impossibility (`P($1M)=0` over 2,000 paths × 3 folds × 5 arms × 2 horizons × 3 B0 × 3 k) **high**.

## 1. Inputs & guardrails

- **sqlite**: read-only URI ?mode=ro on research/line_movement/shadow_logger/shadow_quotes.db only
- **writes**: only slq038_fbq382_catboost_blowout_mixture_edge_discrete_ticket_architecture_compounding.json and slq038_fbq382_catboost_blowout_mixture_edge_discrete_ticket_architecture_compounding.md
- **banned_price_sources**: ['translated_main_fair']
- **allowed_price_sources**: ['consensus_main', 'book_contract', 'book_game_contract']
- **no_bets_no_live_apis**: True
- **no_git**: True
- **no_secrets**: True
- No bets, no trading APIs, no live recorders, no git, no env/secrets.

## 2. FBQ-382 target reproduction (catboost|bce|raw, slice ALL)

| Fold | n (got/target) | dBrier (got/target) | rel err | dLogLoss (got/target) | rel err | within 5% |
|---|---|---|---|---|---|---|
| F1 | 267250/267250 | -0.0002059831/-0.0002059831 | 0.000% | -0.0013812399/-0.0013812399 | 0.000% | YES |
| F2 | 255331/255331 | -0.0001651188/-0.0001651188 | 0.000% | -0.0011941928/-0.0011941928 | 0.000% | YES |

- Reproduction pass (all folds, both metrics, n): **True**

## 3. F3 Dec-2026 real Kalshi panel (quote_time_log + results.jsonl)

- **legs**: 23117
- **dates**: 15
- **date_min**: 2026-12-03
- **date_max**: 2026-12-22
- **gids**: 89
- **by_series**: {'KXNBAREB': 6521, 'KXNBA3PT': 6067, 'KXNBAPTS': 6046, 'KXNBAAST': 4483}
- **median_spread**: 0.01999999999999999
- **ask_minus_fair_mean**: 0.009638793961154128
- **base_pid_name_match_frac**: 0.9330795518449626
- **home_away_unresolved_excluded_legs**: 0
- **player_team_unresolved_excluded_legs**: 5
- **home_rate**: 0.5009733096855128
- **scalar_or_unsettled_excluded_legs**: 406509
- **pre_dedup_rows**: 429631
- **scalar_excluded_legs**: None
- **results_binary_tickers**: 28327
- **snapshot_files**: 464
- Minimum requirements (15+ dates, 23k+ legs): PASS

## 4. Eval pools (source gate)

| Pool | source | n | n_days | dates | n_gids | ask-fair | banned rows |
|---|---|---|---|---|---|---|---|
| F1 | real_vig_consensus_main | 49870 | 161 | 2024-10-22..2025-04-13 | 435 | 0.0342 | 0 |
| F2 | real_vig_consensus_main | 46898 | 159 | 2025-10-21..2026-04-12 | 428 | 0.0341 | 0 |
| F3 | kalshi_f3_real_ask | 23063 | 15 | 2026-12-03..2026-12-22 | 89 | 0.0096 | 0 |

Zero `translated_main_fair` rows in any eval pool: **True**

## 5. Strata (n / n_days / date range per fold)

| Fold | stratum | n | n_days | date_min | date_max | hit_rate | ask-fair |
|---|---|---|---|---|---|---|---|
| F1 | ALL | 49870 | 161 | 2024-10-22 | 2025-04-13 | 0.5000 | 0.0342 |
| F1 | HIGH_SPREAD_STARTERS | 11232 | 109 | 2024-10-23 | 2025-04-13 | 0.5000 | 0.0339 |
| F1 | STARTERS | 29611 | 161 | 2024-10-22 | 2025-04-13 | 0.5000 | 0.0339 |
| F1 | BLOWOUT_ABS_GE_8_5 | 20949 | 115 | 2024-10-23 | 2025-04-13 | 0.5000 | 0.0342 |
| F1 | NO_SIDE | 24934 | 161 | 2024-10-22 | 2025-04-13 | 0.5226 | 0.0347 |
| F1 | ALT_RUNGS | 0 | 0 | None | None | — | — |
| F2 | ALL | 46898 | 159 | 2025-10-21 | 2026-04-12 | 0.5000 | 0.0341 |
| F2 | HIGH_SPREAD_STARTERS | 9050 | 104 | 2025-10-22 | 2026-04-12 | 0.5000 | 0.0340 |
| F2 | STARTERS | 28346 | 159 | 2025-10-21 | 2026-04-12 | 0.5000 | 0.0340 |
| F2 | BLOWOUT_ABS_GE_8_5 | 17070 | 111 | 2025-10-22 | 2026-04-12 | 0.5000 | 0.0341 |
| F2 | NO_SIDE | 23449 | 159 | 2025-10-21 | 2026-04-12 | 0.5230 | 0.0346 |
| F2 | ALT_RUNGS | 0 | 0 | None | None | — | — |
| F3 | ALL | 23063 | 15 | 2026-12-03 | 2026-12-22 | 0.4998 | 0.0096 |
| F3 | HIGH_SPREAD_STARTERS | 2377 | 8 | 2026-12-03 | 2026-12-22 | 0.4998 | 0.0091 |
| F3 | STARTERS | 16985 | 15 | 2026-12-03 | 2026-12-22 | 0.4999 | 0.0094 |
| F3 | BLOWOUT_ABS_GE_8_5 | 3673 | 9 | 2026-12-03 | 2026-12-22 | 0.4999 | 0.0094 |
| F3 | NO_SIDE | 11525 | 15 | 2026-12-03 | 2026-12-22 | 0.6019 | 0.0096 |
| F3 | ALT_RUNGS | 14368 | 15 | 2026-12-03 | 2026-12-22 | 0.4999 | 0.0095 |

## 6. Tau selection (held-out cal split; F3 = F2 tau)

| Fold | arm | selected tau (pp) | best mean cal ROI |
|---|---|---|---|
| F1 | T1_Taker_Singles | 1 | — |
| F1 | T2_Maker_Singles | 1 | — |
| F1 | T3_CrossGame_Rollover | 1 | — |
| F1 | T4_SameGame_Blowout_Bundle | 1 | — |
| F1 | T5_Sub25x_CrossGame_Combo | 1 | — |
| F2 | T1_Taker_Singles | 1 | -1.00000 |
| F2 | T2_Maker_Singles | 1 | -1.03633 |
| F2 | T3_CrossGame_Rollover | 1 | -0.98643 |
| F2 | T4_SameGame_Blowout_Bundle | 1 | — |
| F2 | T5_Sub25x_CrossGame_Combo | 1 | — |
| F3 | T1_Taker_Singles | 1 | (zero-refit, F2 tau) |
| F3 | T2_Maker_Singles | 1 | (zero-refit, F2 tau) |
| F3 | T3_CrossGame_Rollover | 1 | (zero-refit, F2 tau) |
| F3 | T4_SameGame_Blowout_Bundle | 1 | (zero-refit, F2 tau) |
| F3 | T5_Sub25x_CrossGame_Combo | 1 | (zero-refit, F2 tau) |

## 7. Cell grid + BH/Holm multiplicity

- cells total: 405 | in multiplicity: 78 | finite p: 78 | p=NaN (n=0): 246
- BH q<=0.05: **3** | Holm adj<=0.05: **0** | min p: 0.00100
- p definition: max(one-sided date-cluster bootstrap p_le0, one-sided gid-cluster bootstrap p_le0)

### 7a. Gated cells at the selected tau (primary variant)

| fold | arm | variant | tau | n | n_days | dates | ROI | CI date | CI gid | p | BH q | Holm | conf |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | T1_Taker_Singles | gap=3.4c | 1 | 0 | 0 | None..None | — | —,— | —,— | — | — | — | TOO SHORT |
| F2 | T1_Taker_Singles | gap=3.4c | 1 | 0 | 0 | None..None | — | —,— | —,— | — | — | — | TOO SHORT |
| F3 | T1_Taker_Singles | gap=3.4c | 1 | 2 | 2 | 2026-12-12..2026-12-17 | -0.362245 | -1.000000,0.291990 | -1.000000,0.291990 | 0.7642 | 1.0000 | 1.0000 | TOO SHORT |
| F1 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 0 | 0 | None..None | — | —,— | —,— | — | — | — | TOO SHORT |
| F2 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 2 | 2 | 2026-03-10..2026-03-15 | -1.086932 | -1.093745,-1.081043 | -1.093745,-1.081043 | 1.0000 | 1.0000 | 1.0000 | TOO SHORT |
| F3 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 366 | 15 | 2026-12-03..2026-12-22 | -0.067119 | -0.109065,-0.021138 | -0.119825,-0.007879 | 0.9970 | 1.0000 | 1.0000 | low |
| F1 | T3_CrossGame_Rollover | stages=2 | 1 | 0 | 0 | None..None | — | —,— | —,— | — | — | — | TOO SHORT |
| F2 | T3_CrossGame_Rollover | stages=2 | 1 | 3 | 3 | 2026-03-01..2026-04-03 | 0.479904 | -0.986391,3.238747 | -0.986391,3.238747 | 0.3087 | 1.0000 | 1.0000 | TOO SHORT |
| F3 | T3_CrossGame_Rollover | stages=2 | 1 | 7 | 7 | 2026-12-03..2026-12-18 | -0.172857 | -0.607286,0.312857 | -0.583107,0.316036 | 0.7682 | 1.0000 | 1.0000 | TOO SHORT |
| F1 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 0 | 0 | None..None | — | —,— | —,— | — | — | — | TOO SHORT |
| F2 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 0 | 0 | None..None | — | —,— | —,— | — | — | — | TOO SHORT |
| F3 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 21 | 9 | 2026-12-03..2026-12-22 | -0.524941 | -0.874376,-0.081115 | -0.882928,-0.123744 | 0.9890 | 1.0000 | 1.0000 | TOO SHORT |
| F1 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 0 | 0 | None..None | — | —,— | —,— | — | — | — | TOO SHORT |
| F2 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 1 | 1 | 2026-04-03..2026-04-03 | 3.761905 | 3.761905,3.761905 | 3.761905,3.761905 | 0.0010 | 0.0260 | 0.0779 | TOO SHORT |
| F3 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 669 | 14 | 2026-12-03..2026-12-22 | -0.108346 | -0.173689,-0.060145 | -0.171438,-0.048103 | 1.0000 | 1.0000 | 1.0000 | low |

## 8. T4 same-game blowout bundle: joint excess vs independent null

| fold | cut | K | tau | bundles | mean hit | mean prod(p) | excess | CI date | p | perm p | BH q | Holm |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | 1.0854 | 2 | 0.010 | 0 | — | — | — | —,— | — | — | — | — |
| F1 | 1.0854 | 3 | 0.010 | 0 | — | — | — | —,— | — | — | — | — |
| F1 | 1.1500 | 2 | 0.010 | 0 | — | — | — | —,— | — | — | — | — |
| F1 | 1.1500 | 3 | 0.010 | 0 | — | — | — | —,— | — | — | — | — |
| F1 | 1.2500 | 2 | 0.010 | 0 | — | — | — | —,— | — | — | — | — |
| F1 | 1.2500 | 3 | 0.010 | 0 | — | — | — | —,— | — | — | — | — |
| F2 | 1.0854 | 2 | 0.010 | 0 | — | — | — | —,— | — | — | — | — |
| F2 | 1.0854 | 3 | 0.010 | 0 | — | — | — | —,— | — | — | — | — |
| F2 | 1.1500 | 2 | 0.010 | 0 | — | — | — | —,— | — | — | — | — |
| F2 | 1.1500 | 3 | 0.010 | 0 | — | — | — | —,— | — | — | — | — |
| F2 | 1.2500 | 2 | 0.010 | 0 | — | — | — | —,— | — | — | — | — |
| F2 | 1.2500 | 3 | 0.010 | 0 | — | — | — | —,— | — | — | — | — |
| F3 | 1.0854 | 2 | 0.010 | 21 | 0.1905 | 0.3731 | -0.18260 | -0.289123,-0.018850 | 0.0200 | 1.0000 | 0.0480 | 0.1199 |
| F3 | 1.0854 | 3 | 0.010 | 11 | 0.1818 | 0.2588 | -0.07697 | -0.262430,0.148800 | 0.2328 | 1.0000 | 0.2607 | 0.6983 |
| F3 | 1.1500 | 2 | 0.010 | 21 | 0.1905 | 0.3731 | -0.18260 | -0.285418,-0.003984 | 0.0240 | 1.0000 | 0.0480 | 0.1199 |
| F3 | 1.1500 | 3 | 0.010 | 11 | 0.1818 | 0.2588 | -0.07697 | -0.281948,0.199346 | 0.2607 | 0.9990 | 0.2607 | 0.6983 |
| F3 | 1.2500 | 2 | 0.010 | 21 | 0.1905 | 0.3731 | -0.18260 | -0.288262,-0.008722 | 0.0230 | 1.0000 | 0.0480 | 0.1199 |
| F3 | 1.2500 | 3 | 0.010 | 11 | 0.1818 | 0.2588 | -0.07697 | -0.263666,0.171032 | 0.2358 | 1.0000 | 0.2607 | 0.6983 |

## 9. Shadow fill-conditional maker gate (shadow_quotes.db, mode=ro)

- available: False
- **f3_selected_tau**: 0.01
- **f3_variant**: fill=shadow|as=3.56pp
- **n_selected**: 1227
- **n_filled**: 366
- **fill_rate**: 0.2982885085574572
- **n_days**: 15
- **date_min**: 2026-12-03
- **date_max**: 2026-12-22
- **roi_filled_fee175c**: -0.015825525549169384
- **roi_filled_fee0**: -0.0014379293816903847
- **roi_attempted_fee175c**: -0.004717202534616295
- **hit_rate_filled**: 0.6830601092896175
- **hit_rate_all**: 0.6854115729421353
- **adverse_selection_fill_minus_all**: -0.0023514636525178156
- **gate_pass**: False
- audit.sim_rows: 0

## 10. Discrete-$1 compounding (primary variant per arm, N=2000 paths)

| fold | arm | variant | tau | B0 | k | H | mean log w | median W | Sharpe | maxDD p95 | P(ruin) | P(10x) | P($1M) | mean bets | tickets |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | T1_Taker_Singles | gap=3.4c | 1 | 10 | 0.125 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T1_Taker_Singles | gap=3.4c | 1 | 10 | 0.25 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T1_Taker_Singles | gap=3.4c | 1 | 10 | 0.5 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T1_Taker_Singles | gap=3.4c | 1 | 50 | 0.125 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T1_Taker_Singles | gap=3.4c | 1 | 50 | 0.25 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T1_Taker_Singles | gap=3.4c | 1 | 50 | 0.5 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T1_Taker_Singles | gap=3.4c | 1 | 100 | 0.125 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T1_Taker_Singles | gap=3.4c | 1 | 100 | 0.25 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T1_Taker_Singles | gap=3.4c | 1 | 100 | 0.5 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T1_Taker_Singles | gap=3.4c | 1 | 10 | 0.125 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T1_Taker_Singles | gap=3.4c | 1 | 10 | 0.25 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T1_Taker_Singles | gap=3.4c | 1 | 10 | 0.5 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T1_Taker_Singles | gap=3.4c | 1 | 50 | 0.125 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T1_Taker_Singles | gap=3.4c | 1 | 50 | 0.25 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T1_Taker_Singles | gap=3.4c | 1 | 50 | 0.5 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T1_Taker_Singles | gap=3.4c | 1 | 100 | 0.125 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T1_Taker_Singles | gap=3.4c | 1 | 100 | 0.25 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T1_Taker_Singles | gap=3.4c | 1 | 100 | 0.5 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 10 | 0.125 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 10 | 0.25 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 10 | 0.5 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 50 | 0.125 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 50 | 0.25 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 50 | 0.5 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 100 | 0.125 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 100 | 0.25 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 100 | 0.5 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 10 | 0.125 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 10 | 0.25 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 10 | 0.5 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 50 | 0.125 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 50 | 0.25 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 50 | 0.5 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 100 | 0.125 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 100 | 0.25 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 100 | 0.5 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T3_CrossGame_Rollover | stages=2 | 1 | 10 | 0.125 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T3_CrossGame_Rollover | stages=2 | 1 | 10 | 0.25 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T3_CrossGame_Rollover | stages=2 | 1 | 10 | 0.5 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T3_CrossGame_Rollover | stages=2 | 1 | 50 | 0.125 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T3_CrossGame_Rollover | stages=2 | 1 | 50 | 0.25 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T3_CrossGame_Rollover | stages=2 | 1 | 50 | 0.5 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T3_CrossGame_Rollover | stages=2 | 1 | 100 | 0.125 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T3_CrossGame_Rollover | stages=2 | 1 | 100 | 0.25 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T3_CrossGame_Rollover | stages=2 | 1 | 100 | 0.5 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T3_CrossGame_Rollover | stages=2 | 1 | 10 | 0.125 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T3_CrossGame_Rollover | stages=2 | 1 | 10 | 0.25 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T3_CrossGame_Rollover | stages=2 | 1 | 10 | 0.5 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T3_CrossGame_Rollover | stages=2 | 1 | 50 | 0.125 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T3_CrossGame_Rollover | stages=2 | 1 | 50 | 0.25 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T3_CrossGame_Rollover | stages=2 | 1 | 50 | 0.5 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T3_CrossGame_Rollover | stages=2 | 1 | 100 | 0.125 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T3_CrossGame_Rollover | stages=2 | 1 | 100 | 0.25 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T3_CrossGame_Rollover | stages=2 | 1 | 100 | 0.5 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 10 | 0.125 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 10 | 0.25 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 10 | 0.5 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 50 | 0.125 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 50 | 0.25 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 50 | 0.5 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 100 | 0.125 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 100 | 0.25 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 100 | 0.5 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 10 | 0.125 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 10 | 0.25 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 10 | 0.5 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 50 | 0.125 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 50 | 0.25 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 50 | 0.5 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 100 | 0.125 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 100 | 0.25 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 100 | 0.5 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 10 | 0.125 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 10 | 0.25 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 10 | 0.5 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 50 | 0.125 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 50 | 0.25 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 50 | 0.5 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 100 | 0.125 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 100 | 0.25 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 100 | 0.5 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 10 | 0.125 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 10 | 0.25 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 10 | 0.5 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 50 | 0.125 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 50 | 0.25 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 50 | 0.5 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 100 | 0.125 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 100 | 0.25 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F1 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 100 | 0.5 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T1_Taker_Singles | gap=3.4c | 1 | 10 | 0.125 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T1_Taker_Singles | gap=3.4c | 1 | 10 | 0.25 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T1_Taker_Singles | gap=3.4c | 1 | 10 | 0.5 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T1_Taker_Singles | gap=3.4c | 1 | 50 | 0.125 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T1_Taker_Singles | gap=3.4c | 1 | 50 | 0.25 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T1_Taker_Singles | gap=3.4c | 1 | 50 | 0.5 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T1_Taker_Singles | gap=3.4c | 1 | 100 | 0.125 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T1_Taker_Singles | gap=3.4c | 1 | 100 | 0.25 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T1_Taker_Singles | gap=3.4c | 1 | 100 | 0.5 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T1_Taker_Singles | gap=3.4c | 1 | 10 | 0.125 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T1_Taker_Singles | gap=3.4c | 1 | 10 | 0.25 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T1_Taker_Singles | gap=3.4c | 1 | 10 | 0.5 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T1_Taker_Singles | gap=3.4c | 1 | 50 | 0.125 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T1_Taker_Singles | gap=3.4c | 1 | 50 | 0.25 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T1_Taker_Singles | gap=3.4c | 1 | 50 | 0.5 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T1_Taker_Singles | gap=3.4c | 1 | 100 | 0.125 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T1_Taker_Singles | gap=3.4c | 1 | 100 | 0.25 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T1_Taker_Singles | gap=3.4c | 1 | 100 | 0.5 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 10 | 0.125 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/13 |
| F2 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 10 | 0.25 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/13 |
| F2 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 10 | 0.5 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/13 |
| F2 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 50 | 0.125 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/13 |
| F2 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 50 | 0.25 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/13 |
| F2 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 50 | 0.5 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/13 |
| F2 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 100 | 0.125 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/13 |
| F2 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 100 | 0.25 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/13 |
| F2 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 100 | 0.5 | 365 | -0.0357 | 96.72 | -2.00 | 0.064 | 0.000 | 0.0000 | 0.000000 | 4.3 | 2/13 |
| F2 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 10 | 0.125 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/13 |
| F2 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 10 | 0.25 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/13 |
| F2 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 10 | 0.5 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/13 |
| F2 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 50 | 0.125 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/13 |
| F2 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 50 | 0.25 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/13 |
| F2 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 50 | 0.5 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/13 |
| F2 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 100 | 0.125 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/13 |
| F2 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 100 | 0.25 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/13 |
| F2 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 100 | 0.5 | 730 | -0.0716 | 93.33 | -2.03 | 0.108 | 0.000 | 0.0000 | 0.000000 | 8.4 | 2/13 |
| F2 | T3_CrossGame_Rollover | stages=2 | 1 | 10 | 0.125 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 3/3 |
| F2 | T3_CrossGame_Rollover | stages=2 | 1 | 10 | 0.25 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 3/3 |
| F2 | T3_CrossGame_Rollover | stages=2 | 1 | 10 | 0.5 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 3/3 |
| F2 | T3_CrossGame_Rollover | stages=2 | 1 | 50 | 0.125 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 3/3 |
| F2 | T3_CrossGame_Rollover | stages=2 | 1 | 50 | 0.25 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 3/3 |
| F2 | T3_CrossGame_Rollover | stages=2 | 1 | 50 | 0.5 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 3/3 |
| F2 | T3_CrossGame_Rollover | stages=2 | 1 | 100 | 0.125 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 3/3 |
| F2 | T3_CrossGame_Rollover | stages=2 | 1 | 100 | 0.25 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 3/3 |
| F2 | T3_CrossGame_Rollover | stages=2 | 1 | 100 | 0.5 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 3/3 |
| F2 | T3_CrossGame_Rollover | stages=2 | 1 | 10 | 0.125 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 3/3 |
| F2 | T3_CrossGame_Rollover | stages=2 | 1 | 10 | 0.25 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 3/3 |
| F2 | T3_CrossGame_Rollover | stages=2 | 1 | 10 | 0.5 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 3/3 |
| F2 | T3_CrossGame_Rollover | stages=2 | 1 | 50 | 0.125 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 3/3 |
| F2 | T3_CrossGame_Rollover | stages=2 | 1 | 50 | 0.25 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 3/3 |
| F2 | T3_CrossGame_Rollover | stages=2 | 1 | 50 | 0.5 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 3/3 |
| F2 | T3_CrossGame_Rollover | stages=2 | 1 | 100 | 0.125 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 3/3 |
| F2 | T3_CrossGame_Rollover | stages=2 | 1 | 100 | 0.25 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 3/3 |
| F2 | T3_CrossGame_Rollover | stages=2 | 1 | 100 | 0.5 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 3/3 |
| F2 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 10 | 0.125 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 10 | 0.25 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 10 | 0.5 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 50 | 0.125 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 50 | 0.25 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 50 | 0.5 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 100 | 0.125 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 100 | 0.25 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 100 | 0.5 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 10 | 0.125 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 10 | 0.25 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 10 | 0.5 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 50 | 0.125 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 50 | 0.25 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 50 | 0.5 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 100 | 0.125 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 100 | 0.25 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 100 | 0.5 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 0/0 |
| F2 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 10 | 0.125 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 1/1 |
| F2 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 10 | 0.25 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 1/1 |
| F2 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 10 | 0.5 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 1/1 |
| F2 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 50 | 0.125 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 1/1 |
| F2 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 50 | 0.25 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 1/1 |
| F2 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 50 | 0.5 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 1/1 |
| F2 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 100 | 0.125 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 1/1 |
| F2 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 100 | 0.25 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 1/1 |
| F2 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 100 | 0.5 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 1/1 |
| F2 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 10 | 0.125 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 1/1 |
| F2 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 10 | 0.25 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 1/1 |
| F2 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 10 | 0.5 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 1/1 |
| F2 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 50 | 0.125 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 1/1 |
| F2 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 50 | 0.25 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 1/1 |
| F2 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 50 | 0.5 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 1/1 |
| F2 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 100 | 0.125 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 1/1 |
| F2 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 100 | 0.25 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 1/1 |
| F2 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 100 | 0.5 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 1/1 |
| F3 | T1_Taker_Singles | gap=3.4c | 1 | 10 | 0.125 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/2 |
| F3 | T1_Taker_Singles | gap=3.4c | 1 | 10 | 0.25 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/2 |
| F3 | T1_Taker_Singles | gap=3.4c | 1 | 10 | 0.5 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/2 |
| F3 | T1_Taker_Singles | gap=3.4c | 1 | 50 | 0.125 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/2 |
| F3 | T1_Taker_Singles | gap=3.4c | 1 | 50 | 0.25 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/2 |
| F3 | T1_Taker_Singles | gap=3.4c | 1 | 50 | 0.5 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/2 |
| F3 | T1_Taker_Singles | gap=3.4c | 1 | 100 | 0.125 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/2 |
| F3 | T1_Taker_Singles | gap=3.4c | 1 | 100 | 0.25 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/2 |
| F3 | T1_Taker_Singles | gap=3.4c | 1 | 100 | 0.5 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/2 |
| F3 | T1_Taker_Singles | gap=3.4c | 1 | 10 | 0.125 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/2 |
| F3 | T1_Taker_Singles | gap=3.4c | 1 | 10 | 0.25 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/2 |
| F3 | T1_Taker_Singles | gap=3.4c | 1 | 10 | 0.5 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/2 |
| F3 | T1_Taker_Singles | gap=3.4c | 1 | 50 | 0.125 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/2 |
| F3 | T1_Taker_Singles | gap=3.4c | 1 | 50 | 0.25 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/2 |
| F3 | T1_Taker_Singles | gap=3.4c | 1 | 50 | 0.5 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/2 |
| F3 | T1_Taker_Singles | gap=3.4c | 1 | 100 | 0.125 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/2 |
| F3 | T1_Taker_Singles | gap=3.4c | 1 | 100 | 0.25 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/2 |
| F3 | T1_Taker_Singles | gap=3.4c | 1 | 100 | 0.5 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 2/2 |
| F3 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 10 | 0.125 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 366/1227 |
| F3 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 10 | 0.25 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 366/1227 |
| F3 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 10 | 0.5 | 365 | 0.7553 | 21.40 | 1.68 | 0.306 | 0.000 | 0.0000 | 0.000000 | 771.1 | 366/1227 |
| F3 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 50 | 0.125 | 365 | 0.3072 | 68.10 | 3.18 | 0.053 | 0.000 | 0.0000 | 0.000000 | 381.2 | 366/1227 |
| F3 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 50 | 0.25 | 365 | -0.1362 | 43.58 | -0.48 | 0.306 | 0.000 | 0.0000 | 0.000000 | 1595.7 | 366/1227 |
| F3 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 50 | 0.5 | 365 | -0.8519 | 21.47 | -1.31 | 0.709 | 0.000 | 0.0000 | 0.000000 | 2224.1 | 366/1227 |
| F3 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 100 | 0.125 | 365 | -0.1073 | 89.78 | -0.77 | 0.203 | 0.000 | 0.0000 | 0.000000 | 1778.3 | 366/1227 |
| F3 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 100 | 0.25 | 365 | -0.8036 | 44.32 | -2.26 | 0.633 | 0.000 | 0.0000 | 0.000000 | 3069.3 | 366/1227 |
| F3 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 100 | 0.5 | 365 | -1.5411 | 21.57 | -2.06 | 0.851 | 0.000 | 0.0000 | 0.000000 | 2959.4 | 366/1227 |
| F3 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 10 | 0.125 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 366/1227 |
| F3 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 10 | 0.25 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 366/1227 |
| F3 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 10 | 0.5 | 730 | 0.7606 | 21.55 | 0.74 | 0.386 | 0.000 | 0.0000 | 0.000000 | 2141.3 | 366/1227 |
| F3 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 50 | 0.125 | 730 | 0.5298 | 86.64 | 2.30 | 0.106 | 0.000 | 0.0000 | 0.000000 | 1467.1 | 366/1227 |
| F3 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 50 | 0.25 | 730 | -0.1351 | 43.65 | -0.24 | 0.331 | 0.000 | 0.0000 | 0.000000 | 3060.9 | 366/1227 |
| F3 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 50 | 0.5 | 730 | -0.8479 | 21.59 | -0.70 | 0.724 | 0.000 | 0.0000 | 0.000000 | 3590.8 | 366/1227 |
| F3 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 100 | 0.125 | 730 | -0.1117 | 89.13 | -0.41 | 0.229 | 0.000 | 0.0000 | 0.000000 | 3375.8 | 366/1227 |
| F3 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 100 | 0.25 | 730 | -0.8283 | 43.65 | -1.29 | 0.661 | 0.000 | 0.0000 | 0.000000 | 4561.1 | 366/1227 |
| F3 | T2_Maker_Singles | fill=shadow|as=3.56pp | 1 | 100 | 0.5 | 730 | -1.5420 | 21.56 | -1.16 | 0.861 | 0.000 | 0.0000 | 0.000000 | 4339.4 | 366/1227 |
| F3 | T3_CrossGame_Rollover | stages=2 | 1 | 10 | 0.125 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 7/7 |
| F3 | T3_CrossGame_Rollover | stages=2 | 1 | 10 | 0.25 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 7/7 |
| F3 | T3_CrossGame_Rollover | stages=2 | 1 | 10 | 0.5 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 7/7 |
| F3 | T3_CrossGame_Rollover | stages=2 | 1 | 50 | 0.125 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 7/7 |
| F3 | T3_CrossGame_Rollover | stages=2 | 1 | 50 | 0.25 | 365 | -0.0317 | 48.44 | -1.74 | 0.031 | 0.000 | 0.0000 | 0.000000 | 3.0 | 7/7 |
| F3 | T3_CrossGame_Rollover | stages=2 | 1 | 50 | 0.5 | 365 | -0.3724 | 33.63 | -2.78 | 0.393 | 0.000 | 0.0000 | 0.000000 | 82.7 | 7/7 |
| F3 | T3_CrossGame_Rollover | stages=2 | 1 | 100 | 0.125 | 365 | -0.0317 | 96.88 | -2.47 | 0.031 | 0.000 | 0.0000 | 0.000000 | 6.0 | 7/7 |
| F3 | T3_CrossGame_Rollover | stages=2 | 1 | 100 | 0.25 | 365 | -0.2162 | 80.57 | -3.25 | 0.287 | 0.000 | 0.0000 | 0.000000 | 91.3 | 7/7 |
| F3 | T3_CrossGame_Rollover | stages=2 | 1 | 100 | 0.5 | 365 | -0.6516 | 50.08 | -3.39 | 0.601 | 0.000 | 0.0000 | 0.000000 | 118.9 | 7/7 |
| F3 | T3_CrossGame_Rollover | stages=2 | 1 | 10 | 0.125 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 7/7 |
| F3 | T3_CrossGame_Rollover | stages=2 | 1 | 10 | 0.25 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 7/7 |
| F3 | T3_CrossGame_Rollover | stages=2 | 1 | 10 | 0.5 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 7/7 |
| F3 | T3_CrossGame_Rollover | stages=2 | 1 | 50 | 0.125 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 7/7 |
| F3 | T3_CrossGame_Rollover | stages=2 | 1 | 50 | 0.25 | 730 | -0.0317 | 48.44 | -1.23 | 0.031 | 0.000 | 0.0000 | 0.000000 | 3.0 | 7/7 |
| F3 | T3_CrossGame_Rollover | stages=2 | 1 | 50 | 0.5 | 730 | -0.4553 | 32.35 | -1.83 | 0.490 | 0.000 | 0.0000 | 0.000000 | 130.6 | 7/7 |
| F3 | T3_CrossGame_Rollover | stages=2 | 1 | 100 | 0.125 | 730 | -0.0317 | 96.88 | -1.74 | 0.031 | 0.000 | 0.0000 | 0.000000 | 6.0 | 7/7 |
| F3 | T3_CrossGame_Rollover | stages=2 | 1 | 100 | 0.25 | 730 | -0.3730 | 67.69 | -2.78 | 0.367 | 0.000 | 0.0000 | 0.000000 | 169.5 | 7/7 |
| F3 | T3_CrossGame_Rollover | stages=2 | 1 | 100 | 0.5 | 730 | -1.0375 | 34.14 | -3.07 | 0.709 | 0.000 | 0.0000 | 0.000000 | 202.9 | 7/7 |
| F3 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 10 | 0.125 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 21/21 |
| F3 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 10 | 0.25 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 21/21 |
| F3 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 10 | 0.5 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 21/21 |
| F3 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 50 | 0.125 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 21/21 |
| F3 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 50 | 0.25 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 21/21 |
| F3 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 50 | 0.5 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 21/21 |
| F3 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 100 | 0.125 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 21/21 |
| F3 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 100 | 0.25 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 21/21 |
| F3 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 100 | 0.5 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 21/21 |
| F3 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 10 | 0.125 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 21/21 |
| F3 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 10 | 0.25 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 21/21 |
| F3 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 10 | 0.5 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 21/21 |
| F3 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 50 | 0.125 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 21/21 |
| F3 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 50 | 0.25 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 21/21 |
| F3 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 50 | 0.5 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 21/21 |
| F3 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 100 | 0.125 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 21/21 |
| F3 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 100 | 0.25 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 21/21 |
| F3 | T4_SameGame_Blowout_Bundle | cut=1.0854|K=2 | 1 | 100 | 0.5 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 21/21 |
| F3 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 10 | 0.125 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 669/669 |
| F3 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 10 | 0.25 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 669/669 |
| F3 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 10 | 0.5 | 365 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 669/669 |
| F3 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 50 | 0.125 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 669/669 |
| F3 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 50 | 0.25 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 669/669 |
| F3 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 50 | 0.5 | 365 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 669/669 |
| F3 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 100 | 0.125 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 669/669 |
| F3 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 100 | 0.25 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 669/669 |
| F3 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 100 | 0.5 | 365 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 669/669 |
| F3 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 10 | 0.125 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 669/669 |
| F3 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 10 | 0.25 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 669/669 |
| F3 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 10 | 0.5 | 730 | 0.0000 | 10.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 669/669 |
| F3 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 50 | 0.125 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 669/669 |
| F3 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 50 | 0.25 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 669/669 |
| F3 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 50 | 0.5 | 730 | 0.0000 | 50.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 669/669 |
| F3 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 100 | 0.125 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 669/669 |
| F3 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 100 | 0.25 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 669/669 |
| F3 | T5_Sub25x_CrossGame_Combo | cut=1.0854|K=2 | 1 | 100 | 0.5 | 730 | 0.0000 | 100.00 | 0.00 | 0.000 | 0.000 | 0.0000 | 0.000000 | 0.0 | 669/669 |

## 11. Blunt answer

NO EDGE — every architecture is TOO SHORT on the gated walk-forward folds; FBQ-382's razor-thin score edge does not convert into any tradable discrete-$1 ticket architecture.

### Limitations

- `shadow_quotes.db` main file is absent (offloaded to cold archive; only stale `-shm`/`-wal` remain), so a fresh fill-conditional adverse-selection simulation could not be re-executed. Maker cells therefore use FBQ-399's PUBLISHED `shadow_quotes.db` aggregates (`fill@L=0.3138`, `AS=+3.562pp`, 10,223 sim rows) via prescribed Bernoulli fills; **no maker EDGE is claimed**, and maker ROI is a stress estimate only (confidence: **low** for exact fill timing).
- Holm multiplicity floor: with B=1000 the minimum attainable raw one-sided p is 0.000999, so over 78 finite-p cells the smallest Holm-adjusted value is 0.0779 > 0.05; Holm cannot reach significance by construction (BH q<=0.05 is reported separately; only 3 F2 T5 K=2 cells with n=1 ticket hit BH).
- F1/F2 maker cells rest on a *proxied* historical bid (ask minus the Dec-2026 F3 median NBA prop spread); no historical order-book exists, so historical maker ROI is a stress test only and can never carry an `EDGE` label. Only the F3 shadow-fill sim is a certified maker claim.
- The T3/T4/T5 gid-clustered CI uses the first stage / first leg's gid as the cluster key (a ticket spans several gids); the date-clustered CI is the primary cluster CI for those arms.
- Historical legs are evaluated only on `consensus_main` (real vig); `translated_main_fair` rows (fair==ask) are banned everywhere.
- Compounding paths resample 5-calendar-day blocks with replacement over each fold's test-date span; horizons are counted in calendar days and a path may repeat a slate.
- Kelly fractions use the closed-form `f*=(p_eff-c)/(1-c)`; rollover tickets use `p_eff=prod(p_i)`, `c_eff=prod(c_i)` and settle through the integer rollover ledger at stake time.
