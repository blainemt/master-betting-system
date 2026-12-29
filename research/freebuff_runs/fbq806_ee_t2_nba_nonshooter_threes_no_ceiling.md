# FBQ-806: EE all-sport boosters T2 — NBA three-pointers-made NO ceilings for non-shooters

**Generated:** 2026-12-27T10:59:20.617388+00:00 | **Verdict:** **INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False; available-folds verdict=NO EDGE; coverage_ok=False)

Research only. Read-only inputs; zero SQLite writes; zero bets/APIs/live wiring; no maker-ROI claim; no translated_main_fair rows used.

## 1. Objective & Hypothesis
- **Hypothesis:** NO on 2.5+ or 3.5+ threes for players with low strictly prior 3PA per 36 minutes hits more than the real ask implies, unless the opponent's drop coverage invites open threes (high opponent 3PA allowed/rate) or the player's shot diet recently shifted (prior-5 vs prior-20 3PA/36 momentum).
- **Strongest counterargument first:** the real ask at 85-98c is already near fair and the exact ceil taker fee is 1c (~1.1% of stake) across the whole band; flat high-ask NO buckets already failed replication (FBQ-629), FBQ-793 (3PM Poisson-binomial, verdict NO EDGE, F3 15 ET dates / 6070 sides) found no cell beating B1/Kalshi mid and no real-ask ROI pass, and alternate 3PM ladder NO asks do not exist in the historical real-vig archives (translated_main_fair rows are zero-vig synthetic and banned). A low-volume player's NO 2.5/3.5 ceiling is only listed at 85-98c when the market already expects very few threes; a veto must overcome the price gap and fee before ROI can be positive.

## 2. Data, Coverage & Guardrails
- **Box panel:** local box scores + Dec 25 2026 ET games parsed from `data/raw/nba_box/*.json` with UTC timestamps converted to America/New_York ET dates; rows=91086, games=4151, seasons={'2023-24': 26309, '2024-25': 26231, '2025-26': 26565, '2026-27': 11981}, date range=2023-10-24..2026-12-25; Dec-25 added games=5.
- **Historical real-vig tpm panel:** `fs_nba_base.parquet` stat=tpm (verified identical to `fs_parlay_legs.parquet` market=tpm `consensus_main`: YES ask=po/fair=nv_over, NO ask=pu/fair=1-nv_over); raw rows=17255, Nov28-29 excluded=182, DNP excluded=0, spread>0.05 excluded=338, eligible NO legs=16735 by season {'2023-24': 5629, '2024-25': 5720, '2025-26': 5386}; date range=2023-10-24..2026-04-12; translated_main_fair rows used=0.
- **`fs_parlay_legs` tpm audit:** by price source [{'price_source': 'consensus_main', 'n': 34510, 'games': 1296}, {'price_source': 'translated_main_fair', 'n': 80531, 'games': 1296}]; real-vig `consensus_main` NO legs with ask 85-98c = **22** (lines [{'line': 0.5, 'n': 22, 'ask': 0.897, 'hit': 0.955}]; NO at 2.5/3.5 in band = 0); `translated_main_fair` NO 85-98c line>=2.5 rows = **27850** (BANNED, not used).
- **Read-only `odds_hist.db` audit (`?mode=ro`):** `player_threes` main lines rows=116623, events=1296, de-vigged closing player-lines=22846; NO real-vig ask 85-98c (nbooks>=2) = **7** (lines {'0.5': 7}). Main-line quotes are ~50/50 by construction, so they cannot supply 85-98c ceiling legs.
- **Odds API `player_threes_alternate` audit (`kind=close`):** events=85, commence=2026-12-16T01:11:00Z..2026-12-27T03:40:00Z; alternate rows=42956 with outcomes {'Over': 42956} (Under rows=0); main `player_threes` rows=14591 outcomes={'Over': 7385, 'Under': 7206}; main two-way consensus rows=1086 dates=['2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-19', '2026-12-20', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25', '2026-12-26']. **Required field absent:** the alternate archive has only Over-side quotes, so no real-vig book NO ask exists at 2.5+/3.5+ rungs; synthetic translation is banned.
- **Same-rung real-vig book main-line match to F3 candidate legs:** matched rows=0 over dates=0 (same-rung real-vig book main-line consensus (nbooks>=2) matched by (pid, ET date, line)).
- **Dec-2026 F3 Kalshi KXNBA3PT:** `f3_panel.parquet` (built from multi-date `quote_time_log` joined to settled `results.jsonl`, ET slate dates): rows=3550, tickers=3550, ET dates=17, games=109, players=240; dates=['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25']; box match=1.0000, DNP excluded=0, Nov28-29 excluded=0, KXNBA3PT scalar settlements excluded from results.jsonl=96; settlement cross-check vs box tpm: checked=3550, mismatch=0. Global quote_time_log+results coverage: legs=1351021, tickers=30952, ET dates=20, gate(>=15 dates & >=23k legs)=True; KXNBA3PT per-series gate(>=15 dates)=True.
- **Paid-feed lookahead ban:** Cleaning the Glass snapshot captured at 2026-12-26T17:25:38.310232+00:00 (2026-12-26T09:25:38.310232-08:00); used_as_feature=False. single Dec 26 2026 09:25 PT snapshot; results.jsonl last settled NBA game is ET 2026-12-25, so no settled forward game exists after capture; pre-capture games cannot use it (lookahead).
- **Coverage gaps (required data missing):** ['F1/F2 real-ask NO 3PM alternate-ladder quotes in 85-98c band (consensus_main has 22 rows)', 'Odds API player_threes_alternate Under-side quotes (0 rows; Over only)'].
- **Guardrails:** ET slate dates; Nov 28-29 excluded; DNP scalar settlements excluded; exact ceil taker fee `ceil(7*p*(1-p))/100` with p=contract ask; taker-only real-ask ROI; no translated_main_fair zero-vig rows; no maker-ROI claim; no SGP/RFQ pricing; no SQLite writes; no paid-feed features; no live/model/API/secrets/bets.

## 3. Method
- **Non-shooter / low-volume definition (strictly prior, training-fitted):** strictly prior 10-game 3PA per 36 minutes from local box scores (games on earlier ET dates only). Training box player-games (2023-24..2025-26, min>=10): 33rd percentile = **4.282 3PA/36** (non-shooter threshold), 50th percentile = **5.477 3PA/36** (low-volume shooter threshold). Corner-three share and pull-up/assisted shares come from local PBP (2025-26 and 2026-27 only); 2023-24/2024-25 have no PBP so PBP variables are INCONCLUSIVE on F1/F2 and tested on 2025-26 walk-forward + F3.
- **Model (frozen prior-season fit for F3):** NB2 count model for 3PM with mean exp(beta*x), features prior-10 3PA/36 (log), prior-10 minutes (log), empirical-Bayes prior 3P%, prior starter rate, opponent prior-10 3PA rate allowed, opponent prior-10 3P% allowed, shot-diet momentum (prior-5 minus prior-20 3PA/36), back-to-back flag; p_model = P(3PM <= floor(line)) = NB2 CDF. F1 fit 2023-24; F2 fit 2023-24+2024-25; F3 frozen fit 2023-24..2025-26 (r=6.807). All features strictly prior; decision-time box/PBP lags enforced by ET date.
- **Cells:** F3 NO legs on real KXNBA3PT asks in 0.85-0.98 with side spread<=0.05, line>=2.5, excluding DNP/scalar settlements and Nov 28-29. Base segments: non-shooter (<=q33), low-volume (<=q50), all players, price-matched placebo (complement players >q33 in the same market/price band/line set). Line sets: 2.5, 3.5, 2.5+3.5, >=2.5.
- **Vetoes (thresholds fitted on training box player-games):** opponent prior-10 3PA rate allowed >=q67; opponent prior-10 3PA per game >=q67; opponent prior-10 3P% allowed >=q67; shot-diet shift momentum >=q75. Each veto compares unvetoed, kept and flagged legs; placebo is the band-weighted complement segment in the same line set/price band.
- **Historical F1/F2 mechanism test:** real-vig `consensus_main` NO legs at main lines 2.5/3.5 (ask ~0.55-0.65, not the 85-98c booster band) split by prior 3PA/36; model vs B1_market_close (real-vig fair) on Brier/log-loss. F1/F2 85-98c booster-band real-ask legs are absent (see coverage gaps) -> INCONCLUSIVE for that fold.
- **Scoring & multiplicity:** Brier/log-loss deltas with game- and date-clustered bootstrap 95% CIs (B=1000) and one-sided/two-sided bootstrap p-values; BH and Holm applied globally across all formal score+ROI tests and separately across veto tests and new-variable tests. EDGE needs dual-baseline score beat (B1_market_close F1/F2 AND Kalshi mid F3), fee-adjusted taker ROI >0 at real ask with both clustered CI lower bounds >0, n>=50, and BH q<=0.05 across every cell tested.

## 4. Results

### 4.1 F3 real Kalshi NO-ceiling booster universe
Universe: n=1250, games=109, ET dates=17, players=215, hit=0.9168, mean ask=0.9126, hit-ask=+0.42%, fee-adjusted taker ROI=-0.63% (per $1 staked). Lines {'2.5': 247, '3.5': 479, '4.5': 479, '5.5': 42, '6.5': 3}; bands {'85_90': 453, '90_95': 494, '95_98': 303}. Dates ['2026-12-03', '2026-12-04', '2026-12-05', '2026-12-06', '2026-12-07', '2026-12-08', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21', '2026-12-22', '2026-12-23', '2026-12-25'].

### 4.2 Booster accounting (F3, every base cell)
| cell | n | games | dates | hit | mean ask | hit-ask | fee | fee-adj taker ROI | ROI CI gid | ROI CI date | blowup | score beat |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F3|ns_q33|L2.5 | 104 | 73 | 17 | 0.9327 | 0.9059 | +2.68% | 0.010 | +1.84% | [-0.0393, 0.0646] | [-0.0265, 0.0624] | 0.0673 | False (q=0.193) |
| F3|ns_q33|L3.5 | 41 | 35 | 12 | 0.9268 | 0.9568 | -3.00% | 0.010 | -4.14% | [-0.1245, 0.0307] | [-0.1358, 0.0330] | 0.0732 | False (q=0.631) |
| F3|ns_q33|L2.5_3.5 | 145 | 79 | 17 | 0.9310 | 0.9203 | +1.08% | 0.010 | +0.08% | [-0.0474, 0.0447] | [-0.0376, 0.0435] | 0.0690 | False (q=0.186) |
| F3|ns_q33|Lge2.5 | 145 | 79 | 17 | 0.9310 | 0.9203 | +1.08% | 0.010 | +0.08% | [-0.0474, 0.0447] | [-0.0376, 0.0435] | 0.0690 | False (q=0.186) |
| F3|lv_q50|L2.5 | 189 | 93 | 17 | 0.9312 | 0.8991 | +3.21% | 0.010 | +2.43% | [-0.0165, 0.0596] | [-0.0130, 0.0671] | 0.0688 | False (q=0.007) |
| F3|lv_q50|L3.5 | 175 | 90 | 15 | 0.9371 | 0.9279 | +0.93% | 0.010 | -0.08% | [-0.0380, 0.0319] | [-0.0411, 0.0344] | 0.0629 | False (q=0.166) |
| F3|lv_q50|L2.5_3.5 | 364 | 104 | 17 | 0.9341 | 0.9129 | +2.11% | 0.010 | +1.21% | [-0.0157, 0.0389] | [-0.0195, 0.0457] | 0.0659 | False (q=0.007) |
| F3|lv_q50|Lge2.5 | 398 | 104 | 17 | 0.9372 | 0.9168 | +2.04% | 0.010 | +1.12% | [-0.0162, 0.0376] | [-0.0202, 0.0450] | 0.0628 | False (q=0.007) |
| F3|all_players|L2.5 | 247 | 101 | 17 | 0.9231 | 0.8949 | +2.81% | 0.010 | +2.00% | [-0.0144, 0.0501] | [-0.0123, 0.0534] | 0.0769 | False (q=0.027) |
| F3|all_players|L3.5 | 479 | 109 | 17 | 0.9081 | 0.9113 | -0.31% | 0.010 | -1.42% | [-0.0428, 0.0144] | [-0.0487, 0.0177] | 0.0919 | False (q=0.123) |
| F3|all_players|L2.5_3.5 | 726 | 109 | 17 | 0.9132 | 0.9057 | +0.75% | 0.010 | -0.27% | [-0.0256, 0.0185] | [-0.0288, 0.0221] | 0.0868 | False (q=0.023) |
| F3|all_players|Lge2.5 | 1250 | 109 | 17 | 0.9168 | 0.9126 | +0.42% | 0.010 | -0.63% | [-0.0248, 0.0110] | [-0.0326, 0.0177] | 0.0832 | False (q=0.007) |
| F3|placebo_hi|L2.5 | 143 | 77 | 17 | 0.9161 | 0.8870 | +2.91% | 0.010 | +2.13% | [-0.0307, 0.0666] | [-0.0225, 0.0578] | 0.0839 | False (q=0.063) |
| F3|placebo_hi|L3.5 | 438 | 108 | 17 | 0.9064 | 0.9070 | -0.06% | 0.010 | -1.16% | [-0.0442, 0.0169] | [-0.0461, 0.0222] | 0.0936 | False (q=0.123) |
| F3|placebo_hi|L2.5_3.5 | 581 | 108 | 17 | 0.9088 | 0.9021 | +0.67% | 0.010 | -0.36% | [-0.0316, 0.0218] | [-0.0354, 0.0247] | 0.0912 | False (q=0.033) |
| F3|placebo_hi|Lge2.5 | 1105 | 109 | 17 | 0.9149 | 0.9116 | +0.33% | 0.010 | -0.73% | [-0.0263, 0.0107] | [-0.0357, 0.0173] | 0.0851 | False (q=0.007) |

Model-gated cells (p_model > ask + fee):
| cell | n | hit | mean ask | hit-ask | ROI | ROI CI gid | ROI CI date | blowup |
|---|---|---|---|---|---|---|---|---|
| F3|ns_q33|L2.5|model_gated | 34 | 0.8529 | 0.8847 | -3.18% | -4.67% | [-0.1809, 0.0788] | [-0.1482, 0.0690] | 0.1471 |
| F3|ns_q33|L3.5|model_gated | 6 | 1.0000 | 0.9267 | +7.33% | +6.76% | [0.0490, 0.0870] | [0.0526, 0.0782] | 0.0000 |
| F3|ns_q33|L2.5_3.5|model_gated | 40 | 0.8750 | 0.8910 | -1.60% | -2.89% | [-0.1553, 0.0665] | [-0.1180, 0.0689] | 0.1250 |
| F3|ns_q33|Lge2.5|model_gated | 40 | 0.8750 | 0.8910 | -1.60% | -2.89% | [-0.1553, 0.0665] | [-0.1180, 0.0689] | 0.1250 |
| F3|lv_q50|L2.5|model_gated | 41 | 0.8780 | 0.8849 | -0.68% | -1.88% | [-0.1341, 0.0822] | [-0.1039, 0.0808] | 0.1220 |
| F3|lv_q50|L3.5|model_gated | 29 | 0.8966 | 0.8986 | -0.21% | -1.33% | [-0.1415, 0.0911] | [-0.1178, 0.0712] | 0.1034 |
| F3|lv_q50|L2.5_3.5|model_gated | 70 | 0.8857 | 0.8906 | -0.49% | -1.65% | [-0.1084, 0.0645] | [-0.0806, 0.0559] | 0.1143 |
| F3|lv_q50|Lge2.5|model_gated | 73 | 0.8904 | 0.8922 | -0.18% | -1.31% | [-0.1035, 0.0628] | [-0.0770, 0.0567] | 0.1096 |
| F3|all_players|L2.5|model_gated | 46 | 0.8913 | 0.8841 | +0.72% | -0.32% | [-0.1133, 0.0844] | [-0.0829, 0.0889] | 0.1087 |
| F3|all_players|L3.5|model_gated | 51 | 0.9020 | 0.8898 | +1.22% | +0.24% | [-0.0966, 0.0832] | [-0.0864, 0.0864] | 0.0980 |
| F3|all_players|L2.5_3.5|model_gated | 97 | 0.8969 | 0.8871 | +0.98% | -0.02% | [-0.0691, 0.0611] | [-0.0497, 0.0631] | 0.1031 |
| F3|all_players|Lge2.5|model_gated | 135 | 0.8889 | 0.8888 | +0.01% | -1.10% | [-0.0708, 0.0427] | [-0.0759, 0.0599] | 0.1111 |

### 4.3 Veto accounting: with and without each veto, plus price-matched placebo
| parent | veto | n unvet | hit unvet | ask unvet | blowup unvet | n kept | hit kept | ask kept | hit-ask kept | ROI kept | ROI CI gid | blowup kept | n flagged | blowup flagged | blowup lift p (BH q) | ROI-not-lower p (BH q) | placebo ROI (bw) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| ns_q33|L2.5_3.5 | v_opp_3pa_rate | 145 | 0.9310 | 0.9203 | 0.0690 | 69 | 0.9420 | 0.9267 | +1.54% | +0.57% | [-0.0513, 0.0531] | 0.0580 | 76 | 0.0789 | 0.3347 (0.873) | 0.4525 (1.000) | -1.43% |
| ns_q33|L2.5_3.5 | v_opp_3pa_pg | 145 | 0.9310 | 0.9203 | 0.0690 | 78 | 0.9359 | 0.9242 | +1.17% | +0.18% | [-0.0600, 0.0514] | 0.0641 | 67 | 0.0746 | 0.4016 (0.873) | 0.4955 (1.000) | -1.29% |
| ns_q33|L2.5_3.5 | v_opp_3p_pct | 145 | 0.9310 | 0.9203 | 0.0690 | 108 | 0.9259 | 0.9228 | +0.31% | -0.73% | [-0.0738, 0.0458] | 0.0741 | 37 | 0.0541 | 0.7063 (1.000) | 0.7343 (1.000) | -1.31% |
| ns_q33|L2.5_3.5 | v_diet_shift | 145 | 0.9310 | 0.9203 | 0.0690 | 124 | 0.9194 | 0.9194 | +0.00% | -1.08% | [-0.0714, 0.0378] | 0.0806 | 21 | 0.0000 | 1.0000 (1.000) | 0.9990 (1.000) | -1.16% |
| ns_q33|Lge2.5 | v_opp_3pa_rate | 145 | 0.9310 | 0.9203 | 0.0690 | 69 | 0.9420 | 0.9267 | +1.54% | +0.57% | [-0.0513, 0.0531] | 0.0580 | 76 | 0.0789 | 0.3047 (0.873) | 0.4476 (1.000) | -0.86% |
| ns_q33|Lge2.5 | v_opp_3pa_pg | 145 | 0.9310 | 0.9203 | 0.0690 | 78 | 0.9359 | 0.9242 | +1.17% | +0.18% | [-0.0600, 0.0514] | 0.0641 | 67 | 0.0746 | 0.4326 (0.873) | 0.5215 (1.000) | -0.81% |
| ns_q33|Lge2.5 | v_opp_3p_pct | 145 | 0.9310 | 0.9203 | 0.0690 | 108 | 0.9259 | 0.9228 | +0.31% | -0.73% | [-0.0738, 0.0458] | 0.0741 | 37 | 0.0541 | 0.6663 (1.000) | 0.7243 (1.000) | -0.80% |
| ns_q33|Lge2.5 | v_diet_shift | 145 | 0.9310 | 0.9203 | 0.0690 | 124 | 0.9194 | 0.9194 | +0.00% | -1.08% | [-0.0714, 0.0378] | 0.0806 | 21 | 0.0000 | 1.0000 (1.000) | 1.0000 (1.000) | -0.62% |
| lv_q50|L2.5_3.5 | v_opp_3pa_rate | 364 | 0.9341 | 0.9129 | 0.0659 | 181 | 0.9392 | 0.9188 | +2.04% | +1.12% | [-0.0262, 0.0468] | 0.0608 | 183 | 0.0710 | 0.3666 (0.873) | 0.5155 (1.000) | -0.99% |
| lv_q50|L2.5_3.5 | v_opp_3pa_pg | 364 | 0.9341 | 0.9129 | 0.0659 | 205 | 0.9463 | 0.9167 | +2.96% | +2.12% | [-0.0120, 0.0511] | 0.0537 | 159 | 0.0818 | 0.1588 (0.873) | 0.2418 (1.000) | -0.90% |
| lv_q50|L2.5_3.5 | v_opp_3p_pct | 364 | 0.9341 | 0.9129 | 0.0659 | 272 | 0.9301 | 0.9139 | +1.63% | +0.68% | [-0.0243, 0.0371] | 0.0699 | 92 | 0.0543 | 0.6723 (1.000) | 0.7443 (1.000) | -0.88% |
| lv_q50|L2.5_3.5 | v_diet_shift | 364 | 0.9341 | 0.9129 | 0.0659 | 302 | 0.9272 | 0.9121 | +1.51% | +0.55% | [-0.0285, 0.0366] | 0.0728 | 62 | 0.0323 | 0.9241 (1.000) | 0.8841 (1.000) | -0.83% |
| lv_q50|Lge2.5 | v_opp_3pa_rate | 398 | 0.9372 | 0.9168 | 0.0628 | 199 | 0.9397 | 0.9227 | +1.70% | +0.75% | [-0.0328, 0.0431] | 0.0603 | 199 | 0.0653 | 0.4366 (0.873) | 0.5994 (1.000) | -0.96% |
| lv_q50|Lge2.5 | v_opp_3pa_pg | 398 | 0.9372 | 0.9168 | 0.0628 | 225 | 0.9467 | 0.9208 | +2.59% | +1.71% | [-0.0165, 0.0477] | 0.0533 | 173 | 0.0751 | 0.1818 (0.873) | 0.3097 (1.000) | -0.91% |
| lv_q50|Lge2.5 | v_opp_3p_pct | 398 | 0.9372 | 0.9168 | 0.0628 | 296 | 0.9324 | 0.9177 | +1.48% | +0.51% | [-0.0273, 0.0353] | 0.0676 | 102 | 0.0490 | 0.7313 (1.000) | 0.8062 (1.000) | -0.85% |
| lv_q50|Lge2.5 | v_diet_shift | 398 | 0.9372 | 0.9168 | 0.0628 | 328 | 0.9329 | 0.9156 | +1.73% | +0.79% | [-0.0237, 0.0366] | 0.0671 | 70 | 0.0429 | 0.7792 (1.000) | 0.6953 (1.000) | -0.72% |
| lv_q50|L2.5 | v_opp_3pa_rate | 189 | 0.9312 | 0.8991 | 0.0688 | 95 | 0.9368 | 0.9063 | +3.05% | +2.24% | [-0.0265, 0.0663] | 0.0632 | 94 | 0.0745 | 0.3796 (0.873) | 0.5345 (1.000) | +2.50% |
| lv_q50|L2.5 | v_opp_3pa_pg | 189 | 0.9312 | 0.8991 | 0.0688 | 108 | 0.9537 | 0.9044 | +4.93% | +4.29% | [-0.0000, 0.0826] | 0.0463 | 81 | 0.0988 | 0.0859 (0.873) | 0.1459 (1.000) | +2.46% |
| lv_q50|L2.5 | v_opp_3p_pct | 189 | 0.9312 | 0.8991 | 0.0688 | 144 | 0.9236 | 0.8997 | +2.40% | +1.53% | [-0.0283, 0.0535] | 0.0764 | 45 | 0.0444 | 0.8122 (1.000) | 0.8242 (1.000) | +2.32% |
| lv_q50|L2.5 | v_diet_shift | 189 | 0.9312 | 0.8991 | 0.0688 | 148 | 0.9189 | 0.8951 | +2.38% | +1.52% | [-0.0297, 0.0590] | 0.0811 | 41 | 0.0244 | 0.9570 (1.000) | 0.8821 (1.000) | +2.07% |
| all_players|Lge2.5 | v_opp_3pa_rate | 1250 | 0.9168 | 0.9126 | 0.0832 | 609 | 0.9212 | 0.9166 | +0.46% | -0.58% | [-0.0339, 0.0216] | 0.0788 | 641 | 0.0874 | 0.3137 (0.873) | 0.4965 (1.000) | -0.97% |
| all_players|Lge2.5 | v_opp_3pa_pg | 1250 | 0.9168 | 0.9126 | 0.0832 | 704 | 0.9219 | 0.9153 | +0.65% | -0.37% | [-0.0303, 0.0201] | 0.0781 | 546 | 0.0897 | 0.2388 (0.873) | 0.3786 (1.000) | -0.72% |
| all_players|Lge2.5 | v_opp_3p_pct | 1250 | 0.9168 | 0.9126 | 0.0832 | 973 | 0.9106 | 0.9127 | -0.21% | -1.32% | [-0.0357, 0.0083] | 0.0894 | 277 | 0.0614 | 0.9381 (1.000) | 0.9271 (1.000) | -0.53% |
| all_players|Lge2.5 | v_diet_shift | 1250 | 0.9168 | 0.9126 | 0.0832 | 934 | 0.9165 | 0.9111 | +0.54% | -0.50% | [-0.0271, 0.0147] | 0.0835 | 316 | 0.0823 | 0.5425 (1.000) | 0.3786 (1.000) | -0.14% |

### 4.4 Score tests vs baselines (model NB2 p_model vs baseline)
| fold | cell | baseline | metric | n | model loss | base loss | delta | CI gid | CI date | p | q BH global | beat |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F3 | F3|ns_q33|L2.5 | Kalshi_mid | brier | 104 | 0.06564 | 0.06320 | 0.00244 | [-0.0006, 0.0060] | [0.0004, 0.0040] | 0.0719 | 0.1928 | False |
| F3 | F3|ns_q33|L2.5 | Kalshi_mid | logloss | 104 | 0.25532 | 0.24421 | 0.01111 | [-0.0048, 0.0291] | [-0.0023, 0.0201] | 0.0909 | 0.2106 | False |
| F3 | F3|ns_q33|L3.5 | Kalshi_mid | brier | 41 | 0.06800 | 0.06790 | 0.00010 | [-0.0018, 0.0025] | [-0.0017, 0.0034] | 0.4805 | 0.6817 | False |
| F3 | F3|ns_q33|L3.5 | Kalshi_mid | logloss | 41 | 0.26478 | 0.26270 | 0.00207 | [-0.0128, 0.0209] | [-0.0116, 0.0260] | 0.4276 | 0.6308 | False |
| F3 | F3|ns_q33|L2.5_3.5 | Kalshi_mid | brier | 145 | 0.06631 | 0.06453 | 0.00178 | [-0.0005, 0.0042] | [0.0002, 0.0029] | 0.0679 | 0.1861 | False |
| F3 | F3|ns_q33|L2.5_3.5 | Kalshi_mid | logloss | 145 | 0.25799 | 0.24944 | 0.00855 | [-0.0036, 0.0227] | [0.0004, 0.0160] | 0.0919 | 0.2106 | False |
| F3 | F3|ns_q33|Lge2.5 | Kalshi_mid | brier | 145 | 0.06631 | 0.06453 | 0.00178 | [-0.0005, 0.0046] | [0.0004, 0.0030] | 0.0669 | 0.1861 | False |
| F3 | F3|ns_q33|Lge2.5 | Kalshi_mid | logloss | 145 | 0.25799 | 0.24944 | 0.00855 | [-0.0032, 0.0224] | [0.0008, 0.0151] | 0.0869 | 0.2106 | False |
| F3 | F3|lv_q50|L2.5 | Kalshi_mid | brier | 189 | 0.06859 | 0.06462 | 0.00397 | [0.0017, 0.0062] | [0.0023, 0.0054] | 0.0010 | 0.0070 | False |
| F3 | F3|lv_q50|L2.5 | Kalshi_mid | logloss | 189 | 0.26706 | 0.25040 | 0.01666 | [0.0069, 0.0281] | [0.0084, 0.0251] | 0.0010 | 0.0070 | False |
| F3 | F3|lv_q50|L3.5 | Kalshi_mid | brier | 175 | 0.06071 | 0.05885 | 0.00186 | [-0.0005, 0.0047] | [-0.0000, 0.0037] | 0.0779 | 0.2004 | False |
| F3 | F3|lv_q50|L3.5 | Kalshi_mid | logloss | 175 | 0.24778 | 0.23390 | 0.01388 | [-0.0029, 0.0349] | [-0.0004, 0.0251] | 0.0579 | 0.1659 | False |
| F3 | F3|lv_q50|L2.5_3.5 | Kalshi_mid | brier | 364 | 0.06480 | 0.06185 | 0.00295 | [0.0010, 0.0048] | [0.0018, 0.0040] | 0.0010 | 0.0070 | False |
| F3 | F3|lv_q50|L2.5_3.5 | Kalshi_mid | logloss | 364 | 0.25779 | 0.24247 | 0.01533 | [0.0046, 0.0277] | [0.0075, 0.0204] | 0.0010 | 0.0070 | False |
| F3 | F3|lv_q50|Lge2.5 | Kalshi_mid | brier | 398 | 0.06174 | 0.05913 | 0.00261 | [0.0010, 0.0046] | [0.0015, 0.0035] | 0.0010 | 0.0070 | False |
| F3 | F3|lv_q50|Lge2.5 | Kalshi_mid | logloss | 398 | 0.24737 | 0.23432 | 0.01306 | [0.0029, 0.0241] | [0.0064, 0.0177] | 0.0060 | 0.0302 | False |
| F3 | F3|all_players|L2.5 | Kalshi_mid | brier | 247 | 0.07467 | 0.07105 | 0.00362 | [0.0009, 0.0064] | [0.0011, 0.0058] | 0.0070 | 0.0326 | False |
| F3 | F3|all_players|L2.5 | Kalshi_mid | logloss | 247 | 0.28314 | 0.26888 | 0.01426 | [0.0032, 0.0250] | [0.0030, 0.0230] | 0.0050 | 0.0274 | False |
| F3 | F3|all_players|L3.5 | Kalshi_mid | brier | 479 | 0.08575 | 0.08329 | 0.00246 | [-0.0003, 0.0051] | [-0.0001, 0.0046] | 0.0380 | 0.1226 | False |
| F3 | F3|all_players|L3.5 | Kalshi_mid | logloss | 479 | 0.31524 | 0.30520 | 0.01004 | [-0.0022, 0.0227] | [-0.0021, 0.0202] | 0.0539 | 0.1639 | False |
| F3 | F3|all_players|L2.5_3.5 | Kalshi_mid | brier | 726 | 0.08198 | 0.07913 | 0.00286 | [0.0008, 0.0049] | [0.0006, 0.0046] | 0.0040 | 0.0229 | False |
| F3 | F3|all_players|L2.5_3.5 | Kalshi_mid | logloss | 726 | 0.30432 | 0.29285 | 0.01147 | [0.0018, 0.0213] | [0.0011, 0.0192] | 0.0110 | 0.0477 | False |
| F3 | F3|all_players|Lge2.5 | Kalshi_mid | brier | 1250 | 0.07878 | 0.07588 | 0.00290 | [0.0013, 0.0044] | [0.0016, 0.0040] | 0.0010 | 0.0070 | False |
| F3 | F3|all_players|Lge2.5 | Kalshi_mid | logloss | 1250 | 0.29472 | 0.28246 | 0.01226 | [0.0050, 0.0192] | [0.0070, 0.0174] | 0.0010 | 0.0070 | False |
| F3 | F3|placebo_hi|L2.5 | Kalshi_mid | brier | 143 | 0.08124 | 0.07676 | 0.00448 | [0.0005, 0.0084] | [0.0007, 0.0083] | 0.0170 | 0.0629 | False |
| F3 | F3|placebo_hi|L2.5 | Kalshi_mid | logloss | 143 | 0.30338 | 0.28682 | 0.01656 | [0.0010, 0.0305] | [0.0030, 0.0297] | 0.0180 | 0.0647 | False |
| F3 | F3|placebo_hi|L3.5 | Kalshi_mid | brier | 438 | 0.08741 | 0.08473 | 0.00268 | [-0.0001, 0.0056] | [0.0000, 0.0055] | 0.0370 | 0.1226 | False |
| F3 | F3|placebo_hi|L3.5 | Kalshi_mid | logloss | 438 | 0.31996 | 0.30918 | 0.01078 | [-0.0023, 0.0241] | [-0.0041, 0.0232] | 0.0549 | 0.1639 | False |
| F3 | F3|placebo_hi|L2.5_3.5 | Kalshi_mid | brier | 581 | 0.08589 | 0.08277 | 0.00312 | [0.0006, 0.0055] | [0.0004, 0.0056] | 0.0070 | 0.0326 | False |
| F3 | F3|placebo_hi|L2.5_3.5 | Kalshi_mid | logloss | 581 | 0.31588 | 0.30368 | 0.01220 | [0.0009, 0.0231] | [0.0002, 0.0223] | 0.0200 | 0.0699 | False |
| F3 | F3|placebo_hi|Lge2.5 | Kalshi_mid | brier | 1105 | 0.08041 | 0.07737 | 0.00305 | [0.0013, 0.0047] | [0.0015, 0.0045] | 0.0010 | 0.0070 | False |
| F3 | F3|placebo_hi|Lge2.5 | Kalshi_mid | logloss | 1105 | 0.29954 | 0.28680 | 0.01274 | [0.0057, 0.0200] | [0.0062, 0.0185] | 0.0020 | 0.0126 | False |
| F1 | HIST|F1|ns_q33|all_lines | B1_market_close | brier | 1126 | 0.24373 | 0.23397 | 0.00976 | [0.0049, 0.0150] | [0.0046, 0.0154] | 0.0010 | 0.0070 | False |
| F1 | HIST|F1|ns_q33|all_lines | B1_market_close | logloss | 1126 | 0.68447 | 0.65984 | 0.02463 | [0.0117, 0.0377] | [0.0100, 0.0404] | 0.0010 | 0.0070 | False |
| F1 | HIST|F1|lv_q50|all_lines | B1_market_close | brier | 2240 | 0.24304 | 0.23573 | 0.00731 | [0.0034, 0.0116] | [0.0032, 0.0113] | 0.0010 | 0.0070 | False |
| F1 | HIST|F1|lv_q50|all_lines | B1_market_close | logloss | 2240 | 0.68207 | 0.66376 | 0.01831 | [0.0091, 0.0284] | [0.0083, 0.0309] | 0.0010 | 0.0070 | False |
| F1 | HIST|F1|lv_q50|L2.5 | B1_market_close | brier | 30 | 0.23684 | 0.24234 | -0.00550 | [-0.0515, 0.0433] | [-0.0534, 0.0425] | 0.4016 | 0.6308 | False |
| F1 | HIST|F1|lv_q50|L2.5 | B1_market_close | logloss | 30 | 0.66309 | 0.67796 | -0.01487 | [-0.1204, 0.0994] | [-0.1150, 0.0969] | 0.4096 | 0.6308 | False |
| F1 | HIST|F1|lv_q50|L2.5_3.5 | B1_market_close | brier | 30 | 0.23684 | 0.24234 | -0.00550 | [-0.0530, 0.0456] | [-0.0501, 0.0450] | 0.4306 | 0.6308 | False |
| F1 | HIST|F1|lv_q50|L2.5_3.5 | B1_market_close | logloss | 30 | 0.66309 | 0.67796 | -0.01487 | [-0.1176, 0.0985] | [-0.1213, 0.0962] | 0.4126 | 0.6308 | False |
| F1 | HIST|F1|le6|all_lines | B1_market_close | brier | 2781 | 0.24512 | 0.23775 | 0.00737 | [0.0040, 0.0108] | [0.0040, 0.0112] | 0.0010 | 0.0070 | False |
| F1 | HIST|F1|le6|all_lines | B1_market_close | logloss | 2781 | 0.68594 | 0.66796 | 0.01799 | [0.0096, 0.0268] | [0.0086, 0.0282] | 0.0010 | 0.0070 | False |
| F1 | HIST|F1|le6|L2.5 | B1_market_close | brier | 70 | 0.22849 | 0.23419 | -0.00570 | [-0.0311, 0.0185] | [-0.0306, 0.0197] | 0.3387 | 0.5845 | False |
| F1 | HIST|F1|le6|L2.5 | B1_market_close | logloss | 70 | 0.64551 | 0.66132 | -0.01581 | [-0.0770, 0.0456] | [-0.0768, 0.0395] | 0.3167 | 0.5542 | False |
| F1 | HIST|F1|le6|L2.5_3.5 | B1_market_close | brier | 71 | 0.22605 | 0.23333 | -0.00728 | [-0.0343, 0.0168] | [-0.0322, 0.0180] | 0.2757 | 0.4963 | False |
| F1 | HIST|F1|le6|L2.5_3.5 | B1_market_close | logloss | 71 | 0.64020 | 0.65960 | -0.01940 | [-0.0751, 0.0384] | [-0.0777, 0.0381] | 0.2847 | 0.5053 | False |
| F1 | HIST|F1|hi_gt_q33|all_lines | B1_market_close | brier | 4593 | 0.24926 | 0.24181 | 0.00745 | [0.0049, 0.0101] | [0.0050, 0.0101] | 0.0010 | 0.0070 | False |
| F1 | HIST|F1|hi_gt_q33|all_lines | B1_market_close | logloss | 4593 | 0.69305 | 0.67654 | 0.01651 | [0.0110, 0.0222] | [0.0106, 0.0229] | 0.0010 | 0.0070 | False |
| F1 | HIST|F1|hi_gt_q33|L2.5 | B1_market_close | brier | 1114 | 0.24878 | 0.24273 | 0.00605 | [0.0012, 0.0112] | [0.0012, 0.0113] | 0.0060 | 0.0302 | False |
| F1 | HIST|F1|hi_gt_q33|L2.5 | B1_market_close | logloss | 1114 | 0.69170 | 0.67850 | 0.01321 | [0.0021, 0.0246] | [0.0027, 0.0252] | 0.0120 | 0.0503 | False |
| F1 | HIST|F1|hi_gt_q33|L3.5 | B1_market_close | brier | 399 | 0.25234 | 0.24720 | 0.00514 | [-0.0036, 0.0139] | [-0.0023, 0.0131] | 0.1329 | 0.2790 | False |
| F1 | HIST|F1|hi_gt_q33|L3.5 | B1_market_close | logloss | 399 | 0.69879 | 0.68752 | 0.01127 | [-0.0059, 0.0302] | [-0.0064, 0.0276] | 0.1149 | 0.2540 | False |
| F1 | HIST|F1|hi_gt_q33|L2.5_3.5 | B1_market_close | brier | 1513 | 0.24972 | 0.24391 | 0.00581 | [0.0015, 0.0100] | [0.0017, 0.0098] | 0.0080 | 0.0360 | False |
| F1 | HIST|F1|hi_gt_q33|L2.5_3.5 | B1_market_close | logloss | 1513 | 0.69357 | 0.68088 | 0.01270 | [0.0042, 0.0219] | [0.0039, 0.0222] | 0.0030 | 0.0180 | False |
| F2 | HIST|F2|ns_q33|all_lines | B1_market_close | brier | 1067 | 0.23650 | 0.23282 | 0.00368 | [-0.0020, 0.0089] | [-0.0013, 0.0087] | 0.0889 | 0.2106 | False |
| F2 | HIST|F2|ns_q33|all_lines | B1_market_close | logloss | 1067 | 0.66695 | 0.65805 | 0.00889 | [-0.0026, 0.0218] | [-0.0032, 0.0216] | 0.0759 | 0.1993 | False |
| F2 | HIST|F2|lv_q50|all_lines | B1_market_close | brier | 2090 | 0.24132 | 0.23750 | 0.00381 | [0.0000, 0.0077] | [-0.0001, 0.0076] | 0.0250 | 0.0851 | False |
| F2 | HIST|F2|lv_q50|all_lines | B1_market_close | logloss | 2090 | 0.67669 | 0.66770 | 0.00898 | [0.0006, 0.0178] | [0.0003, 0.0171] | 0.0160 | 0.0610 | False |
| F2 | HIST|F2|lv_q50|L2.5 | B1_market_close | brier | 41 | 0.27004 | 0.25176 | 0.01827 | [-0.0305, 0.0714] | [-0.0314, 0.0678] | 0.2378 | 0.4471 | False |
| F2 | HIST|F2|lv_q50|L2.5 | B1_market_close | logloss | 41 | 0.73823 | 0.69680 | 0.04143 | [-0.0771, 0.1616] | [-0.0656, 0.1602] | 0.2557 | 0.4670 | False |
| F2 | HIST|F2|lv_q50|L2.5_3.5 | B1_market_close | brier | 41 | 0.27004 | 0.25176 | 0.01827 | [-0.0322, 0.0695] | [-0.0280, 0.0698] | 0.2537 | 0.4670 | False |
| F2 | HIST|F2|lv_q50|L2.5_3.5 | B1_market_close | logloss | 41 | 0.73823 | 0.69680 | 0.04143 | [-0.0753, 0.1585] | [-0.0760, 0.1545] | 0.2348 | 0.4471 | False |
| F2 | HIST|F2|le6|all_lines | B1_market_close | brier | 2612 | 0.24194 | 0.23827 | 0.00367 | [0.0004, 0.0069] | [0.0005, 0.0067] | 0.0160 | 0.0610 | False |
| F2 | HIST|F2|le6|all_lines | B1_market_close | logloss | 2612 | 0.67787 | 0.66928 | 0.00858 | [0.0012, 0.0157] | [0.0017, 0.0153] | 0.0130 | 0.0528 | False |
| F2 | HIST|F2|le6|L2.5 | B1_market_close | brier | 99 | 0.23155 | 0.22662 | 0.00493 | [-0.0198, 0.0293] | [-0.0223, 0.0333] | 0.3477 | 0.5919 | False |
| F2 | HIST|F2|le6|L2.5 | B1_market_close | logloss | 99 | 0.65691 | 0.64589 | 0.01102 | [-0.0505, 0.0693] | [-0.0472, 0.0745] | 0.3686 | 0.6112 | False |
| F2 | HIST|F2|le6|L2.5_3.5 | B1_market_close | brier | 99 | 0.23155 | 0.22662 | 0.00493 | [-0.0224, 0.0304] | [-0.0211, 0.0329] | 0.3676 | 0.6112 | False |
| F2 | HIST|F2|le6|L2.5_3.5 | B1_market_close | logloss | 99 | 0.65691 | 0.64589 | 0.01102 | [-0.0493, 0.0715] | [-0.0501, 0.0732] | 0.3776 | 0.6179 | False |
| F2 | HIST|F2|hi_gt_q33|all_lines | B1_market_close | brier | 4314 | 0.24770 | 0.24315 | 0.00455 | [0.0021, 0.0071] | [0.0018, 0.0073] | 0.0020 | 0.0126 | False |
| F2 | HIST|F2|hi_gt_q33|all_lines | B1_market_close | logloss | 4314 | 0.68926 | 0.67930 | 0.00997 | [0.0045, 0.0152] | [0.0038, 0.0162] | 0.0010 | 0.0070 | False |
| F2 | HIST|F2|hi_gt_q33|L2.5 | B1_market_close | brier | 1168 | 0.24633 | 0.24296 | 0.00337 | [-0.0014, 0.0078] | [-0.0017, 0.0080] | 0.0839 | 0.2106 | False |
| F2 | HIST|F2|hi_gt_q33|L2.5 | B1_market_close | logloss | 1168 | 0.68616 | 0.67892 | 0.00724 | [-0.0027, 0.0184] | [-0.0036, 0.0177] | 0.0909 | 0.2106 | False |
| F2 | HIST|F2|hi_gt_q33|L3.5 | B1_market_close | brier | 281 | 0.24569 | 0.24054 | 0.00514 | [-0.0038, 0.0142] | [-0.0040, 0.0149] | 0.1399 | 0.2889 | False |
| F2 | HIST|F2|hi_gt_q33|L3.5 | B1_market_close | logloss | 281 | 0.68586 | 0.67411 | 0.01175 | [-0.0083, 0.0348] | [-0.0079, 0.0330] | 0.1219 | 0.2648 | False |
| F2 | HIST|F2|hi_gt_q33|L2.5_3.5 | B1_market_close | brier | 1449 | 0.24620 | 0.24249 | 0.00371 | [-0.0007, 0.0079] | [-0.0007, 0.0082] | 0.0559 | 0.1639 | False |
| F2 | HIST|F2|hi_gt_q33|L2.5_3.5 | B1_market_close | logloss | 1449 | 0.68610 | 0.67799 | 0.00812 | [-0.0009, 0.0180] | [-0.0015, 0.0178] | 0.0450 | 0.1416 | False |

### 4.5 Historical F1/F2 real-vig main-line mechanism cells (NOT 85-98c booster band)
| fold | cell | n | games | dates | hit | mean ask | hit-ask | fee | ROI | ROI CI gid | ROI CI date | blowup | ROI pass |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | HIST|F1|ns_q33|all_lines | 1126 | 411 | 159 | 0.5790 | 0.5737 | +0.54% | 0.020 | -2.45% | [-0.0717, 0.0257] | [-0.0737, 0.0221] | 0.4210 | False |
| F1 | HIST|F1|lv_q50|all_lines | 2240 | 434 | 160 | 0.5571 | 0.5614 | -0.42% | 0.020 | -4.16% | [-0.0750, -0.0086] | [-0.0722, -0.0123] | 0.4429 | False |
| F1 | HIST|F1|lv_q50|L2.5 | 30 | 27 | 26 | 0.6000 | 0.6167 | -1.67% | 0.020 | -5.77% | [-0.3768, 0.2237] | [-0.3672, 0.2185] | 0.4000 | False |
| F1 | HIST|F1|lv_q50|L2.5_3.5 | 30 | 27 | 26 | 0.6000 | 0.6167 | -1.67% | 0.020 | -5.77% | [-0.3768, 0.2237] | [-0.3672, 0.2185] | 0.4000 | False |
| F1 | HIST|F1|le6|all_lines | 2781 | 434 | 160 | 0.5530 | 0.5579 | -0.49% | 0.020 | -4.31% | [-0.0748, -0.0122] | [-0.0708, -0.0139] | 0.4470 | False |
| F1 | HIST|F1|le6|L2.5 | 70 | 59 | 52 | 0.6286 | 0.6177 | +1.09% | 0.020 | -1.43% | [-0.2091, 0.1740] | [-0.2012, 0.1642] | 0.3714 | False |
| F1 | HIST|F1|le6|L2.5_3.5 | 71 | 60 | 53 | 0.6338 | 0.6178 | +1.60% | 0.020 | -0.62% | [-0.1915, 0.1777] | [-0.1770, 0.1771] | 0.3662 | False |
| F1 | HIST|F1|hi_gt_q33|all_lines | 4593 | 434 | 160 | 0.5262 | 0.5441 | -1.79% | 0.020 | -6.71% | [-0.0913, -0.0434] | [-0.0898, -0.0448] | 0.4738 | False |
| F1 | HIST|F1|hi_gt_q33|L2.5 | 1114 | 421 | 160 | 0.5359 | 0.5636 | -2.77% | 0.020 | -8.18% | [-0.1291, -0.0355] | [-0.1268, -0.0340] | 0.4641 | False |
| F1 | HIST|F1|hi_gt_q33|L3.5 | 399 | 283 | 143 | 0.5238 | 0.5684 | -4.46% | 0.020 | -10.98% | [-0.1925, -0.0216] | [-0.1900, -0.0262] | 0.4762 | False |
| F1 | HIST|F1|hi_gt_q33|L2.5_3.5 | 1513 | 432 | 160 | 0.5327 | 0.5649 | -3.22% | 0.020 | -8.92% | [-0.1299, -0.0472] | [-0.1296, -0.0491] | 0.4673 | False |
| F2 | HIST|F2|ns_q33|all_lines | 1067 | 391 | 156 | 0.5661 | 0.5551 | +1.10% | 0.020 | -1.57% | [-0.0643, 0.0299] | [-0.0620, 0.0307] | 0.4339 | False |
| F2 | HIST|F2|lv_q50|all_lines | 2090 | 422 | 158 | 0.5555 | 0.5537 | +0.18% | 0.020 | -3.17% | [-0.0654, 0.0029] | [-0.0688, 0.0029] | 0.4445 | False |
| F2 | HIST|F2|lv_q50|L2.5 | 41 | 36 | 35 | 0.5610 | 0.6328 | -7.18% | 0.020 | -14.06% | [-0.3916, 0.0965] | [-0.3761, 0.1078] | 0.4390 | False |
| F2 | HIST|F2|lv_q50|L2.5_3.5 | 41 | 36 | 35 | 0.5610 | 0.6328 | -7.18% | 0.020 | -14.06% | [-0.3916, 0.0965] | [-0.3761, 0.1078] | 0.4390 | False |
| F2 | HIST|F2|le6|all_lines | 2612 | 428 | 159 | 0.5494 | 0.5494 | +0.00% | 0.020 | -3.51% | [-0.0686, -0.0032] | [-0.0710, -0.0021] | 0.4506 | False |
| F2 | HIST|F2|le6|L2.5 | 99 | 85 | 75 | 0.6566 | 0.6262 | +3.04% | 0.020 | +1.60% | [-0.1398, 0.1634] | [-0.1295, 0.1660] | 0.3434 | False |
| F2 | HIST|F2|le6|L2.5_3.5 | 99 | 85 | 75 | 0.6566 | 0.6262 | +3.04% | 0.020 | +1.60% | [-0.1398, 0.1634] | [-0.1295, 0.1660] | 0.3434 | False |
| F2 | HIST|F2|hi_gt_q33|all_lines | 4314 | 428 | 159 | 0.5313 | 0.5454 | -1.41% | 0.020 | -6.02% | [-0.0850, -0.0367] | [-0.0860, -0.0358] | 0.4687 | False |
| F2 | HIST|F2|hi_gt_q33|L2.5 | 1168 | 418 | 159 | 0.5454 | 0.5675 | -2.21% | 0.020 | -7.16% | [-0.1202, -0.0295] | [-0.1179, -0.0257] | 0.4546 | False |
| F2 | HIST|F2|hi_gt_q33|L3.5 | 281 | 200 | 128 | 0.6014 | 0.5840 | +1.74% | 0.020 | -0.43% | [-0.0925, 0.0890] | [-0.0934, 0.0882] | 0.3986 | False |
| F2 | HIST|F2|hi_gt_q33|L2.5_3.5 | 1449 | 423 | 159 | 0.5562 | 0.5707 | -1.44% | 0.020 | -5.83% | [-0.1041, -0.0172] | [-0.1003, -0.0168] | 0.4438 | False |

### 4.6 New-variable feature discovery (strictly prior, walk-forward / frozen OOS, BH/Holm; logistic baseline includes base features + logit real ask)
| panel | variable | metric | n train | n test | base loss | alt loss | improvement | CI gid | p | BH q | Holm p | sig BH |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| WF_2526 | nv_3pa36_mom5_20 | logloss | 2436 | 1630 | 0.66831 | 0.66786 | 0.00045 | [-0.0010, 0.0019] | 0.2657 | 0.5475 | 1.0000 | False |
| WF_2526 | nv_3pa36_mom5_20 | brier | 2436 | 1630 | 0.23785 | 0.23763 | 0.00022 | [-0.0005, 0.0009] | 0.2737 | 0.5475 | 1.0000 | False |
| WF_2526 | nv_opp_rim_rate_allowed | logloss | 2436 | 1630 | 0.66831 | 0.66830 | 0.00001 | [-0.0000, 0.0000] | 0.2038 | 0.5475 | 1.0000 | False |
| WF_2526 | nv_opp_rim_rate_allowed | brier | 2436 | 1630 | 0.23785 | 0.23785 | 0.00000 | [-0.0000, 0.0000] | 0.2038 | 0.5475 | 1.0000 | False |
| WF_2526 | nv_pbp_corner_share | logloss | 2436 | 1629 | 0.66816 | 0.66800 | 0.00016 | [-0.0003, 0.0007] | 0.2567 | 0.5475 | 1.0000 | False |
| WF_2526 | nv_pbp_corner_share | brier | 2436 | 1629 | 0.23778 | 0.23770 | 0.00009 | [-0.0001, 0.0003] | 0.2458 | 0.5475 | 1.0000 | False |
| WF_2526 | nv_pbp_pullup_share | logloss | 2436 | 1629 | 0.66816 | 0.66903 | -0.00086 | [-0.0019, 0.0003] | 0.9391 | 1.0000 | 1.0000 | False |
| WF_2526 | nv_pbp_pullup_share | brier | 2436 | 1629 | 0.23778 | 0.23819 | -0.00041 | [-0.0009, 0.0001] | 0.9371 | 1.0000 | 1.0000 | False |
| WF_2526 | nv_opp_pbp_corner_share_allowed | logloss | 2436 | 1630 | 0.66831 | 0.66945 | -0.00115 | [-0.0028, 0.0006] | 0.9011 | 1.0000 | 1.0000 | False |
| WF_2526 | nv_opp_pbp_corner_share_allowed | brier | 2436 | 1630 | 0.23785 | 0.23839 | -0.00054 | [-0.0015, 0.0003] | 0.8981 | 1.0000 | 1.0000 | False |
| WF_2526 | nv_opp_pbp_pullup_share_allowed | logloss | 2436 | 1630 | 0.66831 | 0.66792 | 0.00038 | [-0.0002, 0.0010] | 0.1189 | 0.5475 | 1.0000 | False |
| WF_2526 | nv_opp_pbp_pullup_share_allowed | brier | 2436 | 1630 | 0.23785 | 0.23766 | 0.00019 | [-0.0001, 0.0005] | 0.1019 | 0.5475 | 1.0000 | False |
| F3_frozen | nv_3pa36_mom5_20 | logloss | 4066 | 1250 | 0.28292 | 0.28359 | -0.00067 | [-0.0017, 0.0003] | 0.9091 | 1.0000 | 1.0000 | False |
| F3_frozen | nv_3pa36_mom5_20 | brier | 4066 | 1250 | 0.07619 | 0.07632 | -0.00013 | [-0.0003, 0.0001] | 0.8821 | 1.0000 | 1.0000 | False |
| F3_frozen | nv_opp_rim_rate_allowed | logloss | 4066 | 1250 | 0.28292 | 0.28292 | 0.00000 | [-0.0000, 0.0000] | 0.1898 | 0.5475 | 1.0000 | False |
| F3_frozen | nv_opp_rim_rate_allowed | brier | 4066 | 1250 | 0.07619 | 0.07619 | 0.00000 | [-0.0000, 0.0000] | 0.2368 | 0.5475 | 1.0000 | False |
| F3_frozen | nv_pbp_corner_share | logloss | 4065 | 1250 | 0.28278 | 0.28329 | -0.00051 | [-0.0010, -0.0000] | 0.9800 | 1.0000 | 1.0000 | False |
| F3_frozen | nv_pbp_corner_share | brier | 4065 | 1250 | 0.07616 | 0.07627 | -0.00011 | [-0.0002, -0.0000] | 0.9940 | 1.0000 | 1.0000 | False |
| F3_frozen | nv_pbp_pullup_share | logloss | 4065 | 1250 | 0.28278 | 0.28284 | -0.00006 | [-0.0001, -0.0000] | 0.9920 | 1.0000 | 1.0000 | False |
| F3_frozen | nv_pbp_pullup_share | brier | 4065 | 1250 | 0.07616 | 0.07617 | -0.00001 | [-0.0000, -0.0000] | 1.0000 | 1.0000 | 1.0000 | False |
| F3_frozen | nv_opp_pbp_corner_share_allowed | logloss | 4066 | 1250 | 0.28292 | 0.28308 | -0.00016 | [-0.0010, 0.0009] | 0.6184 | 1.0000 | 1.0000 | False |
| F3_frozen | nv_opp_pbp_corner_share_allowed | brier | 4066 | 1250 | 0.07619 | 0.07624 | -0.00005 | [-0.0003, 0.0001] | 0.6853 | 1.0000 | 1.0000 | False |
| F3_frozen | nv_opp_pbp_pullup_share_allowed | logloss | 4066 | 1250 | 0.28292 | 0.28208 | 0.00085 | [-0.0005, 0.0021] | 0.0869 | 0.5475 | 1.0000 | False |
| F3_frozen | nv_opp_pbp_pullup_share_allowed | brier | 4066 | 1250 | 0.07619 | 0.07598 | 0.00021 | [-0.0000, 0.0004] | 0.0529 | 0.5475 | 1.0000 | False |

### 4.7 Multiplicity & gate summary
- Formal score+ROI tests=126 (score rows=76, ROI rows=50); score beats=0; ROI passes=0; global BH<=0.05=29, global Holm<=0.05=0.
- Veto rows=24; blowup-lift BH<=0.05=0, Holm<=0.05=0; deployable veto rows=0.
- Feature tests=24; BH<=0.05=0, Holm<=0.05=0.
- frozen_evaluator ran=True n=1250 brier_model=0.07878 brier_market_ask=0.07564 brier_skill_vs_ask=-0.04156 log_loss=0.29472 hit_rate=0.9168 roi_post_fee_at_ask=-0.56%; blind_recompute={'rc': 0, 'result': 'REPRO_OK_NO_EDGE', 'first_line': 'REPRO_OK_NO_EDGE  preds=/workspace/master-betting/research/freebuff_runs/fbq806_work/fbq806_f3_eval_preds.csv  claimed=/workspace/master-betting/research/freebuff_runs/fbq806_work/claims.json'}.

### 4.8 Comparison with FBQ-793 (parent 3PM Poisson-binomial study)
- FBQ-793 verdict=NO EDGE on F3 15 ET dates / 6070 eligible sides; FBQ-793 Poisson-binomial 3PM model also found no cell beating B1/Kalshi mid and no real-ask ROI pass; this study targets role-locked NO ceiling booster legs and does not re-fit an attempt-level 3PM distribution.
- This study does not duplicate the attempt-level Poisson-binomial model; it tests the role-locked NO ceiling booster mechanism directly on real Kalshi NO asks with a frozen prior-season NB2 fit and explicit drop-coverage / shot-diet-shift vetoes.

## 5. Verdict Gate & Conclusion
- **Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False; available-folds verdict=NO EDGE).
- **Why INCONCLUSIVE:** required real-ask 85-98c NO ceiling ladder data for F1/F2 are absent (['F1/F2 real-ask NO 3PM alternate-ladder quotes in 85-98c band (consensus_main has 22 rows)', 'Odds API player_threes_alternate Under-side quotes (0 rows; Over only)']); translated_main_fair zero-vig rows are banned. F3 Kalshi coverage passes the 15-date gate (17 ET dates, 3,550 tickers, global quote_time_log+results gate=True) but no F3 cell passes the EDGE/DEPLOYABLE FIX gates: score beats=0 of 76 rows, ROI passes=0 of 50 rows, veto blowup BH<=0.05=0.
- **Key counter-evidence:** at the real Kalshi ask, the 85-98c NO-ceiling band is close to fair; several small cells show positive point-estimate ROI (e.g., line 2.5 and low-volume line 2.5/3.5 subsets) but their game- and date-clustered 95% ROI CI lower bounds cross zero, so none pass the ROI gate; BH across all tested cells is also not significant. Veto directions do not consistently reduce blowup rate (flagged groups often have LOWER loss rates in this small F3 sample), so no veto qualifies as a DEPLOYABLE FIX.
- **Historical mechanism:** on real-vig main-line 2.5/3.5 NO legs, low prior 3PA/36 players show only a small hit-vs-ask edge that is not significant and disappears after the 2c ceil fee; the main-line population at 2.5/3.5 rarely includes true non-shooters (prior 3PA/36 <=q33), so F1/F2 cannot validate the booster-band mechanism.
- No bets, no APIs, no live wiring, no secrets; no SQLite writes; no paid-feed features; no maker-ROI claim; no SGP/RFQ smearing.

## 6. Artifacts & Hygiene
- Script: `fbq806_ee_t2_nba_nonshooter_threes_no_ceiling.py`; metrics JSON: `fbq806_ee_t2_nba_nonshooter_threes_no_ceiling.json`; report: `fbq806_ee_t2_nba_nonshooter_threes_no_ceiling.md`.
- OOS predictions: `fbq806_ee_t2_nba_nonshooter_threes_no_ceiling_preds.csv`. raw OOS predictions retained only for EDGE/DEPLOYABLE FIX; removed per disk hygiene otherwise (verdict=INCONCLUSIVE).
- Intermediate parquet/CSV dumps under `fbq806_work/` are removed after frozen_evaluator/blind_recompute; only compact eval JSONs, report, script remain. No shared input parquet or existing study report was modified. MASTER_FINDINGS.md received a verified 5-line summary append.
