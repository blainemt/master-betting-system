# FBQ-896 — Teammate Rebound Cannibalization (t2735u-c)

**Study:** FBQ-896 | **Date:** 2026-12-28 | **Status:** research only
**Verdict:** **NO EDGE** | **Confidence:** LOW

## Bottom line (strongest counterargument first)

- **Counterargument:** Market lines and Kalshi asks already drop when the second high-REB teammate is active, and the test window has only 12 settled ET dates (<15 gate), so any tail overpricing is either already priced or statistically unproven.
- **Verdict:** **NO EDGE**. The hypothesis was: when a second high-REB teammate is active, a player's REB variance and upper tail shrink more than the line moves, so high-REB rungs YES are overpriced.
- **Gate failures:** TEST window has only 12 settled ET dates (<15 required by pass gate); Model does not beat both Kalshi mid and real-vig B1_market_close on both Brier and log-loss with clustered CI <0; No formal cell has ROI>0 with game+date clustered CI lower bound>0, BH/Holm q<=0.05, n>=50, >=15 ET dates

## 1. Data & fixed split

- Quote log NBA `prop_rebounds` legs (latest pregame before tip, Dec 3-27 ET, <=2026-12-27): **14,778**; settled finalized yes/no: **9,412**; DNP excluded: **0**; valid: **9,412**.
- Dec train (2026-12-03..2026-12-10): **2,502** spread-filtered legs. Dec test (2026-12-11..2026-12-27): **6,432** legs over **12** settled ET dates (gate needs >=15 -> not met). Scalar/void legs excluded: 228; legs missing from results.jsonl: 5,138; matched box DNP rows inside finalized yes/no: 0.
- F3 coverage check: all-sport quote log has **151,642** pregame legs / **75,821** tickers; all-sport settled legs joined to `results.jsonl` = **33,724** over **22** ET dates (>=15 dates, >=23k legs -> full multi-date F3 coverage verified; no single-date real_kalshi_combos.jsonl used). NBA REB settled has **19** ET dates. ET slate_date = `game_start_utc` -> America/New_York (0 date mismatches vs source PT date).
- Historical real-vig consensus legs (odds_hist `player_rebounds`, n_books>=3, played only): **15,745** ({'2023-24': 5183, '2024-25': 4972, '2025-26': 5590}). Box rows: **91,288**; quote legs matched to box: **13,304**.
- Split: historical WF F1 train 2023-24 -> test 2024-25; F2 train 2023-24..2024-25 -> test 2025-26; Dec model train 2023-24..2025-26 + 2026-12-03..10, test 2026-12-11..27, zero game overlap, no Nov 28-29 fitting.

## 2. Flag definition & verification

- `primary_other_top2_active = 0 if the team's other top-2 rebounder (pregame season-to-date reb avg) is listed Out/Suspension in the latest injury batch before the quote, else 1; never uses postgame box.`
- Test arm counts: {'1.0': 6192, '0.0': 240}; injury status counts: {'NOT_LISTED': 5742, 'Day-To-Day': 444, 'Out': 240, 'NO_PID': 6}; strict (DTD treated inactive) arm counts: {'1': 5748, '0': 684}; player-is-top2 counts: {'0.0': 4410, '1.0': 2016}.

| rung | arm | side | n | hit_rate | mean_ask | p_model | kalshi_mid | b1_market | fee_adj_edge |
|------|-----|------|---|----------|----------|---------|------------|-----------|--------------|
| LOW<=5.5 | 0 | no | 75 | 0.3733 | 0.4245 | 0.4535 | 0.4137 | 0.3949 | -0.0661 |
| LOW<=5.5 | 0 | yes | 75 | 0.6267 | 0.5971 | 0.5465 | 0.5863 | 0.6051 | +0.0147 |
| LOW<=5.5 | 1 | no | 1906 | 0.4281 | 0.4293 | 0.4492 | 0.4186 | 0.5279 | -0.0161 |
| LOW<=5.5 | 1 | yes | 1906 | 0.5719 | 0.5921 | 0.5508 | 0.5814 | 0.4721 | -0.0350 |
| MID6.5-8.5 | 0 | no | 25 | 0.8000 | 0.8192 | 0.8352 | 0.8076 | nan | -0.0332 |
| MID6.5-8.5 | 0 | yes | 25 | 0.2000 | 0.2040 | 0.1648 | 0.1924 | nan | -0.0188 |
| MID6.5-8.5 | 1 | no | 685 | 0.8058 | 0.8148 | 0.7986 | 0.8040 | 0.5476 | -0.0217 |
| MID6.5-8.5 | 1 | yes | 685 | 0.1942 | 0.2068 | 0.2014 | 0.1960 | 0.4524 | -0.0257 |
| HIGH9.5-10.5 | 0 | no | 9 | 0.7778 | 0.7533 | 0.7068 | 0.7422 | nan | +0.0078 |
| HIGH9.5-10.5 | 0 | yes | 9 | 0.2222 | 0.2689 | 0.2932 | 0.2578 | nan | -0.0644 |
| HIGH9.5-10.5 | 1 | no | 224 | 0.6964 | 0.7241 | 0.7069 | 0.7139 | nan | -0.0442 |
| HIGH9.5-10.5 | 1 | yes | 224 | 0.3036 | 0.2963 | 0.2931 | 0.2861 | nan | -0.0100 |
| EXTREME>=11.5 | 0 | no | 11 | 0.9091 | 0.8455 | 0.8265 | 0.8314 | nan | +0.0509 |
| EXTREME>=11.5 | 0 | yes | 11 | 0.0909 | 0.1827 | 0.1735 | 0.1686 | nan | -0.1055 |
| EXTREME>=11.5 | 1 | no | 278 | 0.8309 | 0.8439 | 0.7946 | 0.8345 | 0.5260 | -0.0264 |
| EXTREME>=11.5 | 1 | yes | 278 | 0.1691 | 0.1749 | 0.2054 | 0.1655 | 0.4740 | -0.0199 |

## 3. Historical WF NB2 model (F1/F2) vs B1_market_close

| fold | n_train | n_test | model Brier | B1 Brier | model logloss | B1 logloss | alpha act/inact | alpha ratio | interaction p |
|------|---------|--------|-------------|----------|---------------|------------|------------------|-------------|----------------|
| F1 | 26,309 | 4,972 | 0.2551 | 0.2459 | 0.7063 | 0.6848 | 0.135/0.144 | 0.937 | 0.4643 |
| F2 | 52,540 | 5,590 | 0.2549 | 0.2469 | 0.7050 | 0.6870 | 0.130/0.149 | 0.871 | 0.0549 |

### Candidate feature ablation (WF F1/F2; added to base NB2; BH/Holm across 8 tests)

| fold | feature | delta Brier | delta logloss | p | BH q | Holm p |
|------|---------|-------------|---------------|---|------|--------|
| F1 | teammate_pressure | +0.00003 | +0.00006 | 0.5156 | 0.7554 | 1.0000 |
| F1 | team_top2_reb_share | +0.00148 | +0.00322 | 0.0153 | 0.1226 | 0.1226 |
| F1 | player_reb_cv | -0.00028 | -0.00082 | 0.2619 | 0.7076 | 1.0000 |
| F1 | opp_reb_allowed_sd | +0.00001 | +0.00001 | 0.6870 | 0.7554 | 1.0000 |
| F2 | teammate_pressure | +0.00011 | +0.00025 | 0.2654 | 0.7076 | 1.0000 |
| F2 | team_top2_reb_share | +0.00015 | +0.00044 | 0.7554 | 0.7554 | 1.0000 |
| F2 | player_reb_cv | -0.00009 | -0.00022 | 0.6268 | 0.7554 | 1.0000 |
| F2 | opp_reb_allowed_sd | -0.00000 | -0.00001 | 0.7429 | 0.7554 | 1.0000 |

- **Feature discovery summary:** 4 candidate opportunity-quality variables were derived from box/PBP-grade box tables (`teammate_pressure`, `team_top2_reb_share`, `player_reb_cv`, `opp_reb_allowed_sd`) and WF-tested by adding each to the NB2 base model. None passes BH/Holm: `team_top2_reb_share` only helps F1 (delta Brier +0.00148, p=0.015, BH q=0.123) and reverses in F2; `player_reb_cv` is slightly better in both folds (delta Brier -0.00028 / -0.00009) but not significant (p=0.262 / 0.627).
## 4. Dec-2026 OOS test: model vs baselines

- NB2 alpha active/inactive: **0.127 / 0.148** (ratio **0.856**). Negative interaction on high-REB teammate active would support tail compression; see coefficients in JSON.
- Test legs: 6,426 feature-complete of 6,432; B1 real-vig matched: 92 (sharp_event_odds close, >=2 books, lines also in results; mostly near-50/50 main lines, so Brier ~0.25 on that subset is not comparable to all-leg mid Brier 0.135).
- Model Brier 0.1421 vs Kalshi mid 0.1347 vs live model 0.1383 vs B1 real-vig 0.2457.
- Model logloss 0.4542 vs Kalshi mid 0.4313 vs live model 0.4426 vs B1 real-vig 0.6844.
- On the same 92-leg B1 subset: model Brier 0.2670 vs B1 0.2457 (delta +0.0213, CI [-0.0168, +0.0599]).
- Delta Brier model-mid: +0.0074 (95% CI [+0.0045, +0.0105], p=0.0000); delta Brier model-B1: +0.0213 (CI [-0.0168, +0.0599], p=0.3313).
- Beats both baselines on Brier+logloss: **False**.

### Calibration by ask bin

| ask_bin | n | hit_rate | p_model | kalshi_mid | b1_market | live_model |
|---------|---|----------|---------|------------|-----------|------------|
| (0.0, 0.3] | 2869 | 0.1481 | 0.1840 | 0.1531 | nan | 0.1769 |
| (0.3, 0.5] | 344 | 0.3779 | 0.3329 | 0.3500 | 0.4420 | 0.2953 |
| (0.5, 0.6] | 54 | 0.6667 | 0.6171 | 0.5607 | 0.5474 | 0.6733 |
| (0.6, 0.7] | 246 | 0.6098 | 0.6786 | 0.6604 | 0.5822 | 0.7112 |
| (0.7, 0.8] | 819 | 0.7717 | 0.7198 | 0.7464 | nan | 0.7329 |
| (0.8, 0.9] | 1193 | 0.8382 | 0.8115 | 0.8480 | nan | 0.8227 |
| (0.9, 1.0] | 901 | 0.9323 | 0.9018 | 0.9297 | nan | 0.8999 |

## 5. Formal ROI cells (spread<=0.05, real Kalshi asks, fee-adjusted, BH/Holm all cells)

| cell | type | n | n_games | n_dates | hit_rate | mean_ask | fee_adj_edge | mean_roi | game CI low | date CI low | p_formal | BH q | Holm p | placebo p |
|------|------|---|---------|---------|----------|----------|--------------|----------|-------------|-------------|----------|------|--------|-----------|
| rung=LOW<=5.5|arm=0|side=yes | core | 75 | 8 | 3 | 0.6267 | 0.5971 | +0.0147 | -0.0304 | -0.3240 | -0.6374 | 0.8559 | 0.9018 | 1.0000 | 0.5333 |
| rung=LOW<=5.5|arm=0|side=no | core | 75 | 8 | 3 | 0.3733 | 0.4245 | -0.0661 | -0.1835 | -0.4971 | -0.8546 | 0.3463 | 0.7703 | 1.0000 | 0.6967 |
| rung=LOW<=5.5|arm=1|side=yes | core | 1909 | 96 | 12 | 0.5710 | 0.5915 | -0.0353 | -0.1187 | -0.1842 | -0.1710 | 0.0031 | 0.0384 | 0.0738 | 0.5333 |
| rung=LOW<=5.5|arm=1|side=no | core | 1909 | 96 | 12 | 0.4290 | 0.4299 | -0.0159 | -0.0991 | -0.1766 | -0.1724 | 0.0269 | 0.2245 | 0.6195 | 0.6967 |
| rung=MID6.5-8.5|arm=0|side=yes | core | 25 | 8 | 3 | 0.2000 | 0.2040 | -0.0188 | -0.3672 | -0.8635 | -1.1414 | 0.2696 | 0.7703 | 1.0000 | 0.7167 |
| rung=MID6.5-8.5|arm=0|side=no | core | 25 | 8 | 3 | 0.8000 | 0.8192 | -0.0332 | -0.0259 | -0.3418 | -0.2835 | 0.8657 | 0.9018 | 1.0000 | 0.7533 |
| rung=MID6.5-8.5|arm=1|side=yes | core | 685 | 96 | 12 | 0.1942 | 0.2068 | -0.0257 | -0.1220 | -0.3412 | -0.2747 | 0.2740 | 0.7703 | 1.0000 | 0.7167 |
| rung=MID6.5-8.5|arm=1|side=no | core | 685 | 96 | 12 | 0.8058 | 0.8148 | -0.0217 | -0.0440 | -0.0917 | -0.1062 | 0.2042 | 0.7703 | 1.0000 | 0.7533 |
| rung=HIGH9.5-10.5|arm=0|side=yes | core | 9 | 5 | 2 | 0.2222 | 0.2689 | -0.0644 | -0.3773 | -1.0873 | -1.0991 | 0.6163 | 0.7703 | 1.0000 | 0.5767 |
| rung=HIGH9.5-10.5|arm=0|side=no | core | 9 | 5 | 2 | 0.7778 | 0.7533 | +0.0078 | +0.0133 | -0.5739 | -0.0551 | 0.9664 | 0.9664 | 1.0000 | 0.7433 |
| rung=HIGH9.5-10.5|arm=1|side=yes | core | 224 | 85 | 12 | 0.3036 | 0.2963 | -0.0100 | -0.0215 | -0.2300 | -0.1816 | 0.8583 | 0.9018 | 1.0000 | 0.5767 |
| rung=HIGH9.5-10.5|arm=1|side=no | core | 224 | 85 | 12 | 0.6964 | 0.7241 | -0.0442 | -0.0618 | -0.1612 | -0.1816 | 0.3554 | 0.7703 | 1.0000 | 0.7433 |
| rung=EXTREME>=11.5|arm=0|side=yes | core | 11 | 5 | 2 | 0.0909 | 0.1827 | -0.1055 | -0.4295 | -1.0892 | -1.1056 | 0.5964 | 0.7703 | 1.0000 | 0.7167 |
| rung=EXTREME>=11.5|arm=0|side=no | core | 11 | 5 | 2 | 0.9091 | 0.8455 | +0.0509 | +0.0750 | -0.3455 | +0.0422 | 0.6065 | 0.7703 | 1.0000 | 0.4800 |
| rung=EXTREME>=11.5|arm=1|side=yes | core | 278 | 90 | 12 | 0.1691 | 0.1749 | -0.0199 | -0.1445 | -0.4902 | -0.4280 | 0.4206 | 0.7703 | 1.0000 | 0.7167 |
| rung=EXTREME>=11.5|arm=1|side=no | core | 278 | 90 | 12 | 0.8309 | 0.8439 | -0.0264 | -0.0338 | -0.1098 | -0.0907 | 0.3796 | 0.7703 | 1.0000 | 0.4800 |
| feature=teammate_pressure|side=yes|high_vs_low | feature | 502 | | | | | diff=+0.1690 | | | | | 0.4898 | 0.7703 | 1.0000 | 0.3400 |
| feature=teammate_pressure|side=no|high_vs_low | feature | 502 | | | | | diff=-0.0445 | | | | | 0.4977 | 0.7703 | 1.0000 | 0.3533 |
| feature=team_top2_reb_share|side=yes|high_vs_low | feature | 502 | | | | | diff=-0.1844 | | | | | 0.3544 | 0.7703 | 1.0000 | 0.3833 |
| feature=team_top2_reb_share|side=no|high_vs_low | feature | 502 | | | | | diff=+0.0665 | | | | | 0.2880 | 0.7703 | 1.0000 | 0.1433 |
| feature=player_reb_cv|side=yes|high_vs_low | feature | 502 | | | | | diff=-0.1392 | | | | | 0.5822 | 0.7703 | 1.0000 | 0.4367 |
| feature=player_reb_cv|side=no|high_vs_low | feature | 502 | | | | | diff=+0.0432 | | | | | 0.5445 | 0.7703 | 1.0000 | 0.3367 |
| feature=opp_reb_allowed_sd|side=yes|high_vs_low | feature | 502 | | | | | diff=-0.0606 | | | | | 0.7826 | 0.9018 | 1.0000 | 0.7567 |
| feature=opp_reb_allowed_sd|side=no|high_vs_low | feature | 502 | | | | | diff=+0.0456 | | | | | 0.4581 | 0.7703 | 1.0000 | 0.5500 |
| MODEL_POS_EDGE | model_select | 2274 | 96 | 12 | 0.3333 | 0.3517 | -0.0331 | -0.1775 | -0.2654 | -0.2378 | 0.0002 | 0.0060 | 0.0060 | nan |

### Price-matched placebo (arm contrast, active vs inactive within ask bins)

| rung | side | real diff | placebo mean | placebo p | n_perm |
|------|------|-----------|--------------|-----------|--------|
| LOW<=5.5 | yes | -0.0882 | -0.0190 | 0.5333 | 300 |
| LOW<=5.5 | no | +0.0844 | +0.0308 | 0.6967 | 300 |
| MID6.5-8.5 | yes | +0.2453 | +0.0242 | 0.7167 | 300 |
| MID6.5-8.5 | no | -0.0181 | -0.0273 | 0.7533 | 300 |
| HIGH9.5-10.5 | yes | +0.3558 | +0.0926 | 0.5767 | 300 |
| HIGH9.5-10.5 | no | -0.0751 | +0.0662 | 0.7433 | 300 |
| EXTREME>=11.5 | yes | +0.2850 | -0.0844 | 0.7167 | 300 |
| EXTREME>=11.5 | no | -0.1088 | -0.0599 | 0.4800 | 300 |

## 6. Why it missed / next branches

- **NO EDGE because:** no registered cell shows positive fee-adjusted ROI at real asks with both game- and date-clustered CI lower bounds >0 and BH/Holm significance; the model does not beat both Kalshi mid and real-vig B1_market_close on Brier/log-loss; and the fixed Dec test window has only 12 settled ET dates (<15 required). The counterargument wins: Kalshi asks and book closes already adjust when the second high-REB teammate is active, and residual mispricing is not detectable at this sample size.
- **What the tail hypothesis did show:** the NB2 dispersion estimate is lower when the other top-2 teammate is active (Dec alpha 0.127 vs 0.148, ratio 0.856; historical F2 ratio 0.871), which is directionally consistent with variance compression, but the mean interaction is weak/mixed (F1 p=0.464, F2 p=0.055; Dec coefficient +0.0275, p=0.044) and the model probabilities are worse than Kalshi mid (Brier 0.1421 vs 0.1347, delta CI excludes 0). High-rung active YES ROI is negative in the expected direction (HIGH 9.5-10.5 -0.0215; EXTREME>=11.5 -0.1445) but so is the tradable NO side (-0.0618 / -0.0338) after fees, and price-matched placebo p-values are 0.59 / 0.71. Model-selected positive-edge bets lose significantly (n=2,274, ROI -0.1775, game CI low -0.2654).
- **Next branch 1:** extend fixed test window through early Jan 2027 to >=15 settled ET dates and pre-register the high-rung teammate-active NO cell; keep the Dec 3-10 train / later test split unchanged.
- **Next branch 2:** use lineup/stint microdata (which players share the floor and minutes overlap) instead of team top-2 season averages, and model NB2 dispersion directly with a teammate-activity interaction; also test individual teammate severity (Out vs Day-To-Day) and returning-from-absence shock.

## 7. Guardrails

- Read-only inputs; SQLite odds_hist opened `?mode=ro` only (`basketball_nba.player_rebounds` real-vig consensus, >=3 books, 0 synthetic translated_main_fair rows).
- Real Kalshi asks only; spread <= 0.05; exact taker fee `ceil(7*p*(1-p))/100`; DNP excluded.
- ET slate_date from UTC `game_start_utc` -> America/New_York; Nov 28-29 excluded; strict chronology; no bets/RFQs/APIs/secrets; no maker-ROI claim; no live wiring; all new files in `research/freebuff_runs/`.
- Game- and ET-date-clustered bootstrap 95% CIs; BH and Holm across all 25 formal cells; price-matched placebo per cell family.
