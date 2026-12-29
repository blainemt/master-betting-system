# FBQ-842 — W5-D27 vs XRES-043: maker contradictions reconciled on identical rows

**Generated (UTC):** 2026-12-27T23:21:16Z  
**Mode:** research only; read-only derived inputs; no SQLite opened/written; no bets/APIs/secrets/live wiring; no git commit/push.  
**Verdict:** **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False); confidence: moderate-high for NO EDGE on deployment; low on the narrow near-tip 15-45m passive-maker question because shadow_quotes.db is 0 bytes and the proxy has only 10 ET dates (<15 gate).

## 0. Bottom line (strongest counterargument first)
- **Strongest counterargument:** W5-D27 +4.1% is real on its own identical rows: 85-95c bid band, join bid, 160 fills out of 1,730 (fill 9.25%), y_fill 0.9313 vs y_all 0.9064, AS +2.49pp, ROI/fill +4.14% (fee .0175), date-clustered CI [+2.31%, +6.58%] and game-clustered CI [+0.02%, +7.48%]. The 85-95c band looks like the only passive regime because pooled XRES-043 mixes <50c legs (ROI/fill -6.93% at fee .0175, n=4,941).
- **Reconciliation:** The two verdicts are both right for their own universes and do not contradict: (1) W5-D27 is a 10-ET-date, 1,730-posted/160-fill, near-tip (15-22.5m = 948/1,730 rows) quote-crossing proxy with pooled 0.0175 fee; (2) XRES-043's NO EDGE is pooled across all price bands and uses the 18-date model-positive quote panel where the 85-95c subset is itself negative (ROI/fill -1.33% series fee, n=9024, fills=680, AS -2.16pp). On the identical 9,989 shadow rows, band restriction is the main cause of the sign flip: <50c is the drag and 50-70/70-80 are also positive, so 85-95c is NOT uniquely safe. On the 19-date W5 F3 panel, the same 85-95c bid cell is ROI/fill -0.52% (series fee, n=28542, fills=2115, AS -1.35pp), and OOS (Dec13-26) is -1.49%; the shadow +4.1% does not replicate outside the 10-date near-tip cache. Fee assumption is secondary (series-verified fee is 0 for NBA/NHL props, so W5's pooled 0.0175 understates props ROI, but the sign of the F3 panel stays negative).
- **Key numbers:** W5 identical-row cell: n=1730, fills=160, fill=9.25%, AS=2.49pp, ROI/fill=4.14% (fee .0175), ROI/posted=0.38%, date CI ROI/fill [0.0234, 0.0658]; series fee ROI/fill=5.07%, ROI/posted=0.47%, queue-haircut 50% ROI/posted=0.14%. XRES pooled shadow cell: ROI/fill=-0.97%, ROI/posted=-0.13%. F3 19-date 85-95c bid: n=28542, fills=2115, fill=7.41%, AS=-1.35pp, ROI/fill=-0.52%, date CI [-0.0230, 0.0142]. Simulator guardrail on shadow 85-95c bid: ROI/fill=4.14%.
- **Proxy label:** PROXY ONLY: shadow_sim / maker_fill_simulator results use the 10-ET-date cache; shadow_quotes.db is 0 bytes; no maker-ROI claim is made.

## 1. Data verification, fixed split and F3 coverage
- Fixed split: Dec-2026 train ET dates 2026-12-03..2026-12-12; OOS test 2026-12-13..2026-12-26 expanding by ET date; zero game overlap; Nov 28-29 excluded; prior-season/box history is used only with dates strictly before each target (never Nov 28-29 2026).
- Guardrail 1: real Kalshi two-sided quotes only; `translated_main_fair` rows used = 0. Exact maker fee ceil(rate*p*(1-p)*100)/100; taker ceil(0.07*p*(1-p)*100)/100.
- Guardrail 2: ET `slate_date` computed from UTC via America/New_York; no UTC `[:10]` slicing.
- F3 quote_time_log + results.jsonl coverage: rows=1,351,737, ticker-sides=61,911, tickers=30,964, ET dates=20 (2026-12-03..2026-12-25); gate(15+ dates, 23k+ legs)=True.
- `shadow_quotes.db` bytes=0; shadow_sim has 9,989 rows / 10 ET dates / 435 games (85-95c band: 1,730 rows / 286 games) < 15-date formal gate => **all shadow_sim / simulator results are PROXY ONLY**.

| Input | Verified rows | Expected | Match |
|---|---:|---:|---|
| kalshi_pregame_snapshots | 3,028,906 | 3,028,906 | True |
| book_game_snapshots_dec | 1,515,041 | 1,515,041 | True |
| sharp_event_odds | 5,442,994 | 5,442,994 | True |
| nba_games | 3,904 | 3,904 | True |
| nhl_games | 4,547 | 4,547 | True |
| nfl_games | 1,127 | 1,127 | True |
| nba_box_player_games | 6,579 | 6,579 | True |
| nhl_box_player_games | 17,712 | 17,712 | True |

Other verified inputs: shadow_sim=9,989, w5_f3_panel=28,956, panel_entries=159,398, box_all=90,951, pbp_player_games=27,304
- results.jsonl rows=31,540; series fee map entries=29 (series-verified maker rates: quadratic props = 0, NCAAB game/spread/total = 0.0175).

## 2. Reconciliation on identical shadow_sim rows (9,989 rows, 10 ET dates)
Definitions tested: band (L=bid by default; ask-band sensitivity) x side x fee (0, 0.0175, series-verified) x fill rule (fill_at_L, fill_at_L_plus_1c uncapped, passive_1c capped, queue_haircut_50 deterministic 50% thinning). ROI per fill = sum(hit-price-fee)/sum(price+fee) on fills; ROI per posted order = sum(fill*(hit-price-fee))/sum(price+fee over all posted). AS = E[hit|fill]-E[hit]. CIs are 95% percentile cluster bootstraps (B=1000) by ET date and by game. Placebo = price-matched expectation at the same price-cent strata (z/p).

### 2a. Exact headline reproductions
| Definition | n | fills | fill% | y_all | y_fill | AS pp | ROI/fill | ROI/posted | buy-all ROI | date CI ROI/fill | gid CI ROI/fill |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|
| W5-D27 +4.1% (L=bid 85-95, join bid, fee .0175) | 1,730 | 160 | 9.25% | 0.9064 | 0.9313 | 2.49 | 4.14% | 0.38% | 0.67% | [0.0234, 0.0658] | [-0.0013, 0.0783] |
| Same cell, series-verified fee | 1,730 | 160 | 9.25% | 0.9064 | 0.9313 | 2.49 | 5.07% | 0.47% | 1.49% | [0.0311, 0.0778] | [0.0095, 0.0876] |
| Same cell, queue haircut 50% (series fee) | 1,730 | 80 | 4.62% | 0.9064 | 0.9125 | 0.61 | 3.08% | 0.14% | 1.49% | [-0.0243, 0.0766] | [-0.0418, 0.0916] |
| Same cell, passive bid+1c capped (series fee) | 1,730 | 402 | 23.24% | 0.9064 | 0.9030 | -0.34 | 0.89% | 0.21% | 0.83% | [-0.0167, 0.0358] | [-0.0239, 0.0400] |
| Same cell, shadow fill_at_L_plus_1c uncapped (series fee) | 1,730 | 969 | 56.01% | 0.9064 | 0.9051 | -0.13 | 0.37% | 0.21% | 0.37% | [-0.0139, 0.0171] | [-0.0154, 0.0232] |
| XRES-043 guardrail (all rows, join bid, fee .0175) | 9,989 | 1,260 | 12.61% | 0.5057 | 0.5270 | 2.13 | -0.97% | -0.13% | -0.25% | [-0.0484, 0.0329] | [-0.0573, 0.0412] |
| XRES-043 guardrail (all rows, passive bid+1c, fee .0175) | 9,989 | 2,508 | 25.11% | 0.5057 | 0.5104 | 0.47 | -1.78% | -0.45% | -1.16% | [-0.0445, 0.0115] | [-0.0496, 0.0182] |

Notes: W5-D27's reported 85-95c counts (992/738/1,730) match **bid/L bands**, not the ask bands (876/926/1,802) despite the W5 report text; both are shown. W5's `roi_uncond_ceil`=buy-all-at-L (+0.67%) is NOT per posted order; the economically relevant per-posted-order ROI is +0.38% at fee .0175 (+0.47% series). Queue-haircut 50% halves fill rate and per-posted ROI; per-fill ROI is unchanged in expectation. `fill_at_L_plus_1c` in shadow_sim is uncapped L+1c (56.0% fill in band) and is not a passive order; the W5/XRES 'bid+1c' is the capped passive rule.

### 2b. Band diagnostic (L bands, join bid, side=all; series-verified vs fee 0.0175)
| Band (L) | fee | n | fills | fill% | y_all | y_fill | AS pp | ROI/fill | ROI/posted | date CI ROI/fill | placebo p | BH q | Holm q |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|
| lt50 | series | 4,941 | 582 | 11.78% | 0.2107 | 0.2629 | 5.22 | -4.92% | -0.76% | [-0.2277, 0.1421] | 0.667 | 0.907 | 1.000 |
| lt50 | fee0.0175 | 4,941 | 582 | 11.78% | 0.2107 | 0.2629 | 5.22 | -6.93% | -1.06% | [-0.2460, 0.1092] | 0.667 | 0.846 | 0.503 |
| 50-70 | series | 1,356 | 243 | 17.92% | 0.6232 | 0.6296 | 0.65 | 3.36% | 0.59% | [-0.0277, 0.0976] | 0.630 | 0.842 | 1.000 |
| 50-70 | fee0.0175 | 1,356 | 243 | 17.92% | 0.6232 | 0.6296 | 0.65 | 2.79% | 0.49% | [-0.0347, 0.0971] | 0.630 | 0.846 | 1.000 |
| 70-80 | series | 1,052 | 192 | 18.25% | 0.7681 | 0.7604 | -0.76 | 2.64% | 0.48% | [-0.0649, 0.1050] | 0.889 | 0.907 | 1.000 |
| 70-80 | fee0.0175 | 1,052 | 192 | 18.25% | 0.7681 | 0.7604 | -0.76 | 1.52% | 0.28% | [-0.0674, 0.0880] | 0.889 | 0.942 | 1.000 |
| 80-85 | series | 654 | 73 | 11.16% | 0.8180 | 0.7397 | -7.83 | -10.19% | -1.14% | [-0.2435, -0.0245] | 0.121 | 0.126 | 1.000 |
| 80-85 | fee0.0175 | 654 | 73 | 11.16% | 0.8180 | 0.7397 | -7.83 | -11.07% | -1.24% | [-0.2502, -0.0339] | 0.121 | 0.046 | 1.000 |
| 85-90 | series | 992 | 112 | 11.29% | 0.8901 | 0.9107 | 2.06 | 4.24% | 0.48% | [0.0117, 0.0805] | 0.415 | 0.093 | 1.000 |
| 85-90 | fee0.0175 | 992 | 112 | 11.29% | 0.8901 | 0.9107 | 2.06 | 3.31% | 0.37% | [0.0028, 0.0689] | 0.415 | 0.273 | 1.000 |
| 90-95 | series | 738 | 48 | 6.50% | 0.9282 | 0.9792 | 5.10 | 6.92% | 0.45% | [0.0260, 0.0932] | 0.039 | 0.063 | 1.000 |
| 90-95 | fee0.0175 | 738 | 48 | 6.50% | 0.9282 | 0.9792 | 5.10 | 6.00% | 0.39% | [0.0158, 0.0843] | 0.039 | 0.126 | 0.927 |
| 85-95 | series | 1,730 | 160 | 9.25% | 0.9064 | 0.9313 | 2.49 | 5.07% | 0.47% | [0.0311, 0.0778] | 0.135 | 0.028 | 1.000 |
| 85-95 | fee0.0175 | 1,730 | 160 | 9.25% | 0.9064 | 0.9313 | 2.49 | 4.14% | 0.38% | [0.0234, 0.0658] | 0.135 | 0.028 | 0.503 |
| 95+ | series | 256 | 10 | 3.91% | 0.9922 | 0.9000 | -9.22 | -6.83% | -0.27% | [-0.6531, 0.0381] | 0.394 | 0.922 | 1.000 |
| 95+ | fee0.0175 | 256 | 10 | 3.91% | 0.9922 | 0.9000 | -9.22 | -6.93% | -0.27% | [-0.5859, 0.0383] | 0.394 | 0.922 | 1.000 |
| ask_85-95 | series | 1,802 | 177 | 9.82% | 0.8923 | 0.8870 | -0.53 | 0.94% | 0.09% | [-0.0230, 0.0499] | 0.811 | 0.896 | 1.000 |
| ask_85-95 | fee0.0175 | 1,802 | 177 | 9.82% | 0.8923 | 0.8870 | -0.53 | 0.03% | 0.00% | [-0.0321, 0.0402] | 0.811 | 0.991 | 1.000 |

### 2c. Side and fill-rule sensitivity inside 85-95c (series fee, L band)
| side | fill rule | n | fills | fill% | y_fill | AS pp | ROI/fill | ROI/posted | date CI ROI/fill | gid CI ROI/fill |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| all | fill_at_L | 1,730 | 160 | 9.25% | 0.9313 | 2.49 | 5.07% | 0.47% | [0.0311, 0.0778] | [0.0095, 0.0876] |
| all | passive_1c_capped | 1,730 | 402 | 23.24% | 0.9030 | -0.34 | 0.89% | 0.21% | [-0.0167, 0.0358] | [-0.0239, 0.0400] |
| all | fill_at_L_plus_1c | 1,730 | 969 | 56.01% | 0.9051 | -0.13 | 0.37% | 0.21% | [-0.0139, 0.0171] | [-0.0154, 0.0232] |
| all | queue_haircut_50 | 1,730 | 80 | 4.62% | 0.9125 | 0.61 | 3.08% | 0.14% | [-0.0243, 0.0766] | [-0.0418, 0.0916] |
| yes | fill_at_L | 739 | 106 | 14.34% | 0.9151 | 0.71 | 3.60% | 0.51% | [-0.0429, 0.0866] | [-0.0242, 0.0867] |
| yes | passive_1c_capped | 739 | 199 | 26.93% | 0.8945 | -1.35 | 0.51% | 0.14% | [-0.0487, 0.0628] | [-0.0447, 0.0533] |
| yes | fill_at_L_plus_1c | 739 | 461 | 62.38% | 0.9067 | -0.13 | 0.66% | 0.41% | [-0.0258, 0.0343] | [-0.0205, 0.0330] |
| yes | queue_haircut_50 | 739 | 55 | 7.44% | 0.8909 | -1.71 | 1.03% | 0.08% | [-0.1189, 0.0947] | [-0.0962, 0.0913] |
| no | fill_at_L | 991 | 54 | 5.45% | 0.9630 | 5.78 | 7.93% | 0.43% | [-0.0394, 0.1251] | [0.0196, 0.1231] |
| no | passive_1c_capped | 991 | 203 | 20.48% | 0.9113 | 0.62 | 1.27% | 0.26% | [-0.0212, 0.0511] | [-0.0352, 0.0597] |
| no | fill_at_L_plus_1c | 991 | 508 | 51.26% | 0.9035 | -0.16 | 0.11% | 0.06% | [-0.0247, 0.0193] | [-0.0307, 0.0306] |
| no | queue_haircut_50 | 991 | 25 | 2.52% | 0.9600 | 5.49 | 7.53% | 0.19% | [-0.0240, 0.1236] | [-0.0338, 0.1283] |

Shadow grid multiplicity: 252 cells; BH q<=0.05 = 22, Holm <=0.05 = 0; positive ROI/fill cells (date p<=0.05) = 23.

### 2d. Per-ET-date breakdown for 85-95c L band, join bid
| ET date | n | fills | fill% | y_all | y_fill | AS pp | ROI/fill (.0175) | ROI/posted (.0175) | ROI/fill (series) | ROI/posted (series) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026-12-08 | 153 | 16 | 10.46% | 0.8824 | 0.9375 | 5.51 | 3.81% | 0.40% | 4.38% | 0.46% |
| 2026-12-09 | 30 | 2 | 6.67% | 0.9333 | 1.0000 | 6.67 | 13.64% | 0.88% | 13.64% | 0.88% |
| 2026-12-10 | 271 | 26 | 9.59% | 0.9041 | 0.9231 | 1.90 | 3.81% | 0.36% | 4.94% | 0.47% |
| 2026-12-11 | 68 | 8 | 11.76% | 0.8676 | 1.0000 | 13.24 | 11.58% | 1.36% | 12.52% | 1.46% |
| 2026-12-12 | 309 | 19 | 6.15% | 0.9094 | 0.8947 | -1.46 | -0.29% | -0.02% | 0.24% | 0.01% |
| 2026-12-13 | 108 | 14 | 12.96% | 0.9722 | 1.0000 | 2.78 | 11.38% | 1.47% | 12.63% | 1.62% |
| 2026-12-16 | 321 | 25 | 7.79% | 0.9221 | 0.9200 | -0.21 | 2.45% | 0.19% | 3.46% | 0.27% |
| 2026-12-17 | 85 | 19 | 22.35% | 0.8588 | 0.8947 | 3.59 | 0.71% | 0.16% | 1.86% | 0.41% |
| 2026-12-18 | 215 | 19 | 8.84% | 0.9023 | 0.9474 | 4.50 | 6.01% | 0.53% | 7.08% | 0.62% |
| 2026-12-21 | 170 | 12 | 7.06% | 0.8941 | 0.9167 | 2.25 | 3.38% | 0.24% | 3.97% | 0.28% |

## 3. W5-D27 19-date F3 panel (28,542 rows 85-95c ask band, spread rounded <=5c, real Kalshi quotes)
This panel is built from `kalshi_pregame_snapshots.parquet` with ET dates 2026-12-03..2026-12-26 (19 dates) and series-verified fees. Spread is rounded to 4 decimals before the <=0.05 filter, so exact-5c rows with float noise (0.05000000000000004) are included: 28,542 rows; a strict float `spread<=0.05` drops 652 exact-5c rows and gives 27,890 rows. It has horizons 30/60/120 only: the near-tip 0-22.5m horizon is absent because the final pregame snapshot has no later snapshot before tip (`future_min_ask` null). That is the structural reason the shadow near-tip 15-22m proxy cannot be replicated on quote_time_log at 15+ dates.

| Scope | split | fee | fill rule | n | fills | fill% | y_all | y_fill | AS pp | ROI/fill | ROI/posted | date CI ROI/fill | gid CI ROI/fill | placebo p | BH q | Holm q |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|
| 85-95_askband | full | series | fill_bid | 28,542 | 2,115 | 7.41% | 0.8915 | 0.8780 | -1.35 | -0.52% | -0.04% | [-0.0230, 0.0142] | [-0.0271, 0.0161] | 0.221 | 0.825 | 1.000 |
| 85-95_askband | full | fee0.0175 | fill_bid | 28,542 | 2,115 | 7.41% | 0.8915 | 0.8780 | -1.35 | -1.13% | -0.08% | [-0.0293, 0.0077] | [-0.0342, 0.0104] | 0.221 | 0.593 | 1.000 |
| 85-95_askband | full | fee0 | fill_bid | 28,542 | 2,115 | 7.41% | 0.8915 | 0.8780 | -1.35 | -0.01% | -0.00% | [-0.0171, 0.0203] | [-0.0221, 0.0208] | 0.221 | 0.988 | 1.000 |
| 85-90_askband | full | series | fill_bid | 12,757 | 1,145 | 8.98% | 0.8655 | 0.8533 | -1.22 | -0.85% | -0.08% | [-0.0345, 0.0193] | [-0.0405, 0.0259] | 0.248 | 0.799 | 1.000 |
| 90-95_askband | full | series | fill_bid | 15,785 | 970 | 6.15% | 0.9125 | 0.9072 | -0.53 | -0.14% | -0.01% | [-0.0261, 0.0207] | [-0.0293, 0.0228] | 0.611 | 0.962 | 1.000 |
| 85-95_askband | full | series | fill_1c_capped | 28,542 | 4,520 | 15.84% | 0.8915 | 0.8750 | -1.65 | -1.42% | -0.22% | [-0.0263, 0.0001] | [-0.0296, 0.0008] | 0.006 | 0.251 | 1.000 |
| 85-95_askband | full | series | queue_haircut_50 | 28,542 | 1,107 | 3.88% | 0.8915 | 0.8799 | -1.16 | -0.34% | -0.01% | [-0.0315, 0.0208] | [-0.0329, 0.0219] | 0.361 | 0.909 | 1.000 |
| 85-95_askband | full | series | fill_1c_uncapped | 28,542 | 13,684 | 47.94% | 0.8915 | 0.8847 | -0.68 | -1.36% | -0.65% | [-0.0232, -0.0035] | [-0.0226, -0.0036] | 0.001 | 0.068 | 1.000 |
| 85-95_askband | full | series | fill_bid | 8,775 | 634 | 7.23% | 0.8907 | 0.8943 | 0.36 | 1.36% | 0.10% | [-0.0221, 0.0424] | [-0.0219, 0.0434] | 0.796 | 0.793 | 1.000 |
| 85-95_askband | full | series | fill_bid | 19,767 | 1,481 | 7.49% | 0.8918 | 0.8710 | -2.08 | -1.32% | -0.10% | [-0.0374, 0.0108] | [-0.0400, 0.0141] | 0.124 | 0.644 | 1.000 |
| 85-95_askband | IS | series | fill_bid | 14,243 | 952 | 6.68% | 0.8895 | 0.8866 | -0.29 | 0.67% | 0.04% | [-0.0239, 0.0334] | [-0.0254, 0.0343] | 0.907 | 0.851 | 1.000 |
| 85-95_askband | OOS | series | fill_bid | 14,299 | 1,163 | 8.13% | 0.8935 | 0.8710 | -2.25 | -1.49% | -0.12% | [-0.0361, 0.0125] | [-0.0479, 0.0145] | 0.139 | 0.593 | 1.000 |
| 85-95_askband | IS | fee0.0175 | fill_bid | 14,243 | 952 | 6.68% | 0.8895 | 0.8866 | -0.29 | 0.05% | 0.00% | [-0.0281, 0.0259] | [-0.0311, 0.0289] | 0.907 | 0.978 | 1.000 |
| 85-95_askband | OOS | fee0.0175 | fill_bid | 14,299 | 1,163 | 8.13% | 0.8935 | 0.8710 | -2.25 | -2.09% | -0.17% | [-0.0399, 0.0027] | [-0.0536, 0.0100] | 0.139 | 0.327 | 1.000 |

F3-panel grid multiplicity: 156 cells; BH q<=0.05 = 19, Holm <=0.05 = 0. Horizon detail (85-95c, join bid, series fee): h30: n=172, fill=2.33%, AS=-16.86pp, ROI/fill=-14.53%; h60: n=14454, fill=4.47%, AS=-0.45pp, ROI/fill=0.51%; h120: n=13916, fill=10.53%, AS=-1.67pp, ROI/fill=-0.93%

## 4. XRES-043 18-date quote panel (panel_entries, 159,398 entries) reconciliation
Model-positive = served model_p > real Kalshi ask. Reproduction and band cells on identical entries:

| Scope | side | fee | fill rule | n | fills | fill% | y_all | y_fill | AS pp | ROI/fill | ROI/posted | date CI ROI/fill | gid CI ROI/fill | placebo p |
|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|
| all_entries | all | fee0.0175 | fill_bid | 159,398 | 18,061 | 11.33% | 0.4983 | 0.4644 | -3.39 | -4.79% | -0.53% | [-0.0650, -0.0295] | [-0.0695, -0.0262] | 0.000 |
| all_entries | all | fee0.0175 | fill_1c_capped | 159,398 | 33,394 | 20.95% | 0.4983 | 0.4683 | -2.99 | -4.59% | -0.94% | [-0.0584, -0.0311] | [-0.0595, -0.0319] | 0.000 |
| model_positive | all | fee0.0175 | fill_bid | 59,433 | 6,706 | 11.28% | 0.4487 | 0.4483 | -0.05 | -3.67% | -0.43% | [-0.0701, -0.0071] | [-0.0774, 0.0049] | 0.091 |
| model_positive | all | fee0.0175 | fill_1c_capped | 59,433 | 11,933 | 20.08% | 0.4487 | 0.4424 | -0.63 | -3.57% | -0.73% | [-0.0598, -0.0075] | [-0.0681, 0.0005] | 0.031 |
| model_positive | all | series | fill_bid | 59,433 | 6,706 | 11.28% | 0.4487 | 0.4483 | -0.05 | -2.24% | -0.26% | [-0.0547, 0.0076] | [-0.0626, 0.0213] | 0.091 |
| mp_ask_85-95 | all | series | fill_bid | 9,024 | 680 | 7.54% | 0.8863 | 0.8647 | -2.16 | -1.33% | -0.10% | [-0.0411, 0.0172] | [-0.0575, 0.0279] | 0.272 |
| mp_ask_85-95 | all | fee0.0175 | fill_bid | 9,024 | 680 | 7.54% | 0.8863 | 0.8647 | -2.16 | -2.04% | -0.15% | [-0.0470, 0.0105] | [-0.0638, 0.0192] | 0.272 |
| all_ask_85-95 | all | series | fill_bid | 30,656 | 2,541 | 8.29% | 0.8901 | 0.8788 | -1.13 | 0.03% | 0.00% | [-0.0170, 0.0175] | [-0.0219, 0.0217] | 0.336 |
| all_ask_85-95 | all | fee0.0175 | fill_bid | 30,656 | 2,541 | 8.29% | 0.8901 | 0.8788 | -1.13 | -0.75% | -0.06% | [-0.0223, 0.0084] | [-0.0295, 0.0129] | 0.336 |
| all_ask_85-95 | all | series | fill_1c_capped | 30,656 | 5,600 | 18.27% | 0.8901 | 0.8796 | -1.05 | -0.65% | -0.12% | [-0.0188, 0.0060] | [-0.0214, 0.0073] | 0.031 |
| mp_bid_85-95 | all | series | fill_bid | 8,213 | 587 | 7.15% | 0.9032 | 0.8910 | -1.22 | 0.64% | 0.05% | [-0.0175, 0.0354] | [-0.0347, 0.0428] | 0.764 |

XRES-panel grid multiplicity: 168 cells; BH q<=0.05 = 29, Holm <=0.05 = 0.

## 5. Mandated FBQ-400 maker_fill_simulator guardrail (PROXY ONLY)
Module: `/workspace/master-betting/research/freebuff_runs/xres042_work/inputs/maker_fill_simulator.py`; shadow rows=9989, dates=10, coverage_gate_15_dates=False. All results are proxy-only because shadow_quotes.db is 0 bytes and the shadow panel has 10 ET dates (<15). CoS-064 adverse-selection haircut applied in the report cells: linear 2.19pp at fill 11.28pct to 0.81pp at fill 20.08pct, clamped.

| Cell | n | fills | fill% | y_all | y_fill | AS pp | ROI/fill | ROI/uncond |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| shadow_all_bid_fee0.0175 | 9,989 | 1,260 | 12.61% | 0.5057 | 0.5270 | 2.13 | -0.97% | -0.25% |
| shadow_all_bid_fee0 | 9,989 | 1,260 | 12.61% | 0.5057 | 0.5270 | 2.13 | 0.92% | 1.76% |
| shadow_85-95_bid_fee0.0175 | 1,730 | 160 | 9.25% | 0.9064 | 0.9313 | 2.49 | 4.14% | 0.67% |
| shadow_85-95_bid_fee0 | 1,730 | 160 | 9.25% | 0.9064 | 0.9313 | 2.49 | 5.32% | 1.81% |
| shadow_85-95_bid1c_fee0.0175 | 1,730 | 402 | 23.24% | 0.9064 | 0.9030 | -0.34 | 0.02% | 0.02% |
| shadow_85-95_mid_fee0.0175 | 1,730 | 425 | 24.57% | 0.9064 | 0.9035 | -0.28 | 0.02% | -0.06% |
| f3panel_85-95_bid_fee0.0175 | 28,542 | 2,115 | 7.41% | 0.8915 | 0.8780 | -1.35 | -1.13% | 0.21% |
| f3panel_85-95_bid1c_fee0.0175 | 28,542 | 4,520 | 15.84% | 0.8915 | 0.8750 | -1.65 | -2.00% | -0.38% |
| f3panel_85-95_mid_fee0.0175 | 28,542 | 4,857 | 17.02% | 0.8915 | 0.8752 | -1.63 | -1.96% | -0.48% |

## 6. Feature discovery — new candidate variables from local box/PBP tables
Invented and walk-forward-tested 13 new candidate variables (NBA/coach-rotation, usage/opportunity, FG hidden luck, 3PA shot-diet, PBP corner/distance geometry, opponent matchup, rest/b2b; NHL SOG/points/minutes trend, finish luck, b2b). Strict prior dates (`< slate_date`); no Nov 28-29 2026; train ET dates Dec 3-12, expanding OOS Dec 13-26; OOS dates available = 8 max (NBA 8 dates, NHL 4 dates; test window Dec 13-25 in panel_entries). Walk-forward logistic model = logit(mid) + feature(s), compared with raw Kalshi mid and B1_market_close (last pregame mid).

Rows merged onto prop panel: 90,623 (NBA=78,355, NHL=12,268); feature join coverage on matching-sport prop rows: NBA [nba_min_trend=99.9%, nba_usage_trend=99.9%, nba_fg_luck=99.9%, nba_tpa_trend=99.9%, nba_pbp_corner_share_5=96.3%, nba_pbp_avg_dist_5=96.3%, nba_opp_allowed_5=100.0%, nba_team_b2b=100.0%]; NHL [nhl_sog_trend=93.0%, nhl_pts_trend=93.0%, nhl_finish_luck_5=93.2%, nhl_min_trend=93.0%, nhl_team_b2b=99.1%].

| Cell | n_OOS | dates | model Brier | mid Brier | close Brier | delta vs mid | delta vs close | beats both | gid p (Brier) | BH q | Holm q | taker ROI/fill | taker fills | maker band ROI/fill | maker band fills |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---:|
| NBA COMBO (85-95) | 8,974 | 8 | 0.0960 | 0.0956 | 0.0955 | 0.0004 | 0.0005 | False | 0.112 | 0.861 | 1.000 | 0.16% | 3027 | -0.18% | 718 |
| NBA nba_fg_luck (85-95) | 8,974 | 8 | 0.0957 | 0.0956 | 0.0955 | 0.0001 | 0.0002 | False | 0.388 | 0.951 | 1.000 | -2.80% | 688 | -0.09% | 891 |
| NBA nba_min_trend (85-95) | 8,974 | 8 | 0.0956 | 0.0956 | 0.0955 | 0.0001 | 0.0001 | False | 0.629 | 0.951 | 1.000 | -0.20% | 1032 | -0.00% | 865 |
| NBA nba_opp_allowed_5 (85-95) | 8,974 | 8 | 0.0957 | 0.0956 | 0.0955 | 0.0001 | 0.0002 | False | 0.316 | 0.861 | 1.000 | -4.11% | 945 | -0.16% | 867 |
| NBA nba_pbp_avg_dist_5 (85-95) | 8,974 | 8 | 0.0957 | 0.0956 | 0.0955 | 0.0001 | 0.0002 | False | 0.262 | 0.861 | 1.000 | -6.27% | 434 | 0.42% | 894 |
| NBA nba_pbp_corner_share_5 (85-95) | 8,974 | 8 | 0.0957 | 0.0956 | 0.0955 | 0.0002 | 0.0002 | False | 0.244 | 0.861 | 1.000 | -2.16% | 942 | 0.29% | 889 |
| NBA nba_team_b2b (85-95) | 8,974 | 8 | 0.0958 | 0.0956 | 0.0955 | 0.0002 | 0.0003 | False | 0.308 | 0.861 | 1.000 | -3.86% | 885 | 0.10% | 906 |
| NBA nba_tpa_trend (85-95) | 8,974 | 8 | 0.0955 | 0.0956 | 0.0955 | -0.0000 | 0.0000 | False | 0.951 | 0.951 | 1.000 | 0.61% | 2187 | -0.22% | 761 |
| NBA nba_usage_trend (85-95) | 8,974 | 8 | 0.0957 | 0.0956 | 0.0955 | 0.0001 | 0.0002 | False | 0.268 | 0.861 | 1.000 | -5.50% | 397 | 0.11% | 907 |
| NBA COMBO (all) | 44,614 | 8 | 0.1318 | 0.1318 | 0.1311 | -0.0000 | 0.0007 | False | 0.871 | 0.951 | 1.000 | - | 0 | - | - |
| NBA nba_fg_luck (all) | 44,614 | 8 | 0.1318 | 0.1318 | 0.1311 | -0.0000 | 0.0007 | False | 0.921 | 0.951 | 1.000 | - | 0 | - | - |
| NBA nba_min_trend (all) | 44,614 | 8 | 0.1318 | 0.1318 | 0.1311 | -0.0000 | 0.0007 | False | 0.861 | 0.951 | 1.000 | - | 0 | - | - |
| NBA nba_opp_allowed_5 (all) | 44,614 | 8 | 0.1318 | 0.1318 | 0.1311 | -0.0000 | 0.0007 | False | 0.911 | 0.951 | 1.000 | - | 0 | - | - |
| NBA nba_pbp_avg_dist_5 (all) | 44,614 | 8 | 0.1318 | 0.1318 | 0.1311 | -0.0000 | 0.0007 | False | 0.873 | 0.951 | 1.000 | - | 0 | - | - |
| NBA nba_pbp_corner_share_5 (all) | 44,614 | 8 | 0.1318 | 0.1318 | 0.1311 | -0.0000 | 0.0007 | False | 0.821 | 0.951 | 1.000 | - | 0 | - | - |
| NBA nba_team_b2b (all) | 44,614 | 8 | 0.1318 | 0.1318 | 0.1311 | -0.0000 | 0.0007 | False | 0.801 | 0.951 | 1.000 | - | 0 | - | - |
| NBA nba_tpa_trend (all) | 44,614 | 8 | 0.1318 | 0.1318 | 0.1311 | -0.0000 | 0.0007 | False | 0.855 | 0.951 | 1.000 | - | 0 | - | - |
| NBA nba_usage_trend (all) | 44,614 | 8 | 0.1318 | 0.1318 | 0.1311 | -0.0000 | 0.0007 | False | 0.829 | 0.951 | 1.000 | - | 0 | - | - |
| NHL COMBO (85-95) | 530 | 4 | 0.0976 | 0.0957 | 0.0957 | 0.0019 | 0.0019 | False | 0.206 | 0.861 | 1.000 | -7.18% | 154 | 16.96% | 14 |
| NHL nhl_finish_luck_5 (85-95) | 530 | 4 | 0.0969 | 0.0957 | 0.0957 | 0.0012 | 0.0012 | False | 0.278 | 0.861 | 1.000 | -8.03% | 126 | 16.37% | 15 |
| NHL nhl_min_trend (85-95) | 530 | 4 | 0.0967 | 0.0957 | 0.0957 | 0.0010 | 0.0011 | False | 0.164 | 0.861 | 1.000 | -0.59% | 142 | 16.60% | 17 |
| NHL nhl_pts_trend (85-95) | 530 | 4 | 0.0965 | 0.0957 | 0.0957 | 0.0008 | 0.0008 | False | 0.298 | 0.861 | 1.000 | -0.28% | 112 | 16.60% | 17 |
| NHL nhl_sog_trend (85-95) | 530 | 4 | 0.0969 | 0.0957 | 0.0957 | 0.0012 | 0.0012 | False | 0.422 | 0.951 | 1.000 | -0.61% | 148 | 16.96% | 14 |
| NHL nhl_team_b2b (85-95) | 530 | 4 | 0.0968 | 0.0957 | 0.0957 | 0.0011 | 0.0011 | False | 0.222 | 0.861 | 1.000 | -3.23% | 106 | 16.60% | 17 |
| NHL COMBO (all) | 2,499 | 4 | 0.1183 | 0.1185 | 0.1181 | -0.0002 | 0.0002 | False | 0.707 | 0.951 | 1.000 | - | 0 | - | - |
| NHL nhl_finish_luck_5 (all) | 2,499 | 4 | 0.1183 | 0.1185 | 0.1181 | -0.0002 | 0.0002 | False | 0.737 | 0.951 | 1.000 | - | 0 | - | - |
| NHL nhl_min_trend (all) | 2,499 | 4 | 0.1183 | 0.1185 | 0.1181 | -0.0002 | 0.0002 | False | 0.681 | 0.951 | 1.000 | - | 0 | - | - |
| NHL nhl_pts_trend (all) | 2,499 | 4 | 0.1183 | 0.1185 | 0.1181 | -0.0002 | 0.0002 | False | 0.663 | 0.951 | 1.000 | - | 0 | - | - |
| NHL nhl_sog_trend (all) | 2,499 | 4 | 0.1183 | 0.1185 | 0.1181 | -0.0002 | 0.0002 | False | 0.695 | 0.951 | 1.000 | - | 0 | - | - |
| NHL nhl_team_b2b (all) | 2,499 | 4 | 0.1183 | 0.1185 | 0.1181 | -0.0002 | 0.0002 | False | 0.649 | 0.951 | 1.000 | - | 0 | - | - |

Feature multiplicity: 30 feature cells; calibration beats-both (nominal) = 0; beats-both with BH q<=0.05 = 0; any OOS taker ROI cell with gid/date CI LB>0 and n>=50 over >=15 dates = 0; no feature model passes the EDGE or DEPLOYABLE FIX gate. Small-sample positive maker-band cells (NHL 85-95, 14-17 fills on 4 dates) are not edge candidates: proxy only, OOS dates < 15, and no clustered CI lower bound > 0.

## 7. Pass/Fail Gate
| Criterion | Result | Pass |
|---|---|---|
| OOS fee-adjusted taker ROI at real asks > 0 | best feature cell feature|NBA|nba_tpa_trend|scope=85-95: ROI/fill=0.61%, fills=2187, OOS dates=8 | False |
| Game- and ET-date-clustered 95% CI lower bound > 0 | best taker date CI [-0.0144, 0.0321]; gid CI [-0.0153, 0.0258] | False |
| BH q<=0.05 and Holm <=0.05 across feature ROI cells | best taker ROI BH q=0.929; any edge candidate=0 | False |
| n>=50 bets over >=15 ET dates | OOS dates available max=8 (NBA=8, NHL=4); full F3 dates=20 | False |
| Model beats B1_market_close and Kalshi mid on Brier/log-loss (with BH/Holm) | beats-both nominal=0/30; beats-both with BH q<=0.05 & Holm=0 | False |
| Price-matched placebo passed for edge cell | best taker placebo p=0.079 | False |
| No synthetic-ask / zero-vig rows; ET slate dates; proxy label respected | translated_main_fair rows used=0; ET America/New_York; shadow_quotes.db 0 bytes => no maker-ROI claim | True |

## 8. Artifacts and hygiene
- Script: `research/freebuff_runs/fbq842_env_maker_contradiction_w5_vs_xres043.py`.
- Metrics JSON: `research/freebuff_runs/fbq842_env_maker_contradiction_w5_vs_xres043.json`.
- Report: `research/freebuff_runs/fbq842_env_maker_contradiction_w5_vs_xres043.md`.
- OOS predictions CSV: NOT written because verdict is neither EDGE nor DEPLOYABLE FIX
- No intermediate raw prediction dumps created; no existing git-tracked study report overwritten; read-only parquet/jsonl inputs only; no SQLite opened/written; no bets/APIs/secrets/live wiring/git commit/push.
