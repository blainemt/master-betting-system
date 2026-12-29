# FBQ-789: Hierarchical Bayesian residual-over-market model with player, role and opponent partial pooling

**Verdict: NO EDGE** (EDGE=0, DEPLOYABLE_FIX=0).

## Design and guardrails

- Panel: NBA YES-side player props, real-vig `consensus_main` only (73,146 eligible rows from 2023-24..2025-26; `translated_main_fair` never loaded), exact ceil fee `ceil(0.07*p*(1-p)*100)/100`, Nov 28-29 excluded.
- Strict chronological walk-forward: F1 trains 2023-24 -> tests 2024-25; F2 trains 2023-24+2024-25 -> tests 2025-26; zero gid overlap asserted. F3 uses a frozen fit on all pre-2026-27 seasons evaluated on Dec-2026 NBA player-prop real Kalshi quotes (ET slate dates).
- Hierarchical residual model: logistic likelihood with market logit as offset; fixed controls; Gaussian random effects for role-by-market, player-within-role (pid x role) and opponent-by-market, with per-group variance components fitted by Laplace approximation + empirical-Bayes EM. Posterior uncertainty drives abstention when the 95% interval of the residual includes zero.
- Role bucket is lagged box position group x lagged starter status; all same-game box/PBP stats are lagged before the decision date. odds_hist.db read only via SQLite URI mode=ro. No maker-ROI claim; no bets placed.

## Coverage

- Historical eligible rows: 73,146; seasons: {'2023-24': 24582, '2024-25': 25016, '2025-26': 23548}; markets: {'ast': 17994, 'pts': 19141, 'reb': 18938, 'tpm': 17073}.
- Feature bridge: box matched=1.0000; opponent-defense box matched=1.0000; opponent-pace box matched=1.0000; matchup history matched=0.5354; odds_hist matched=1.0000.
- Full F3 coverage audit: 30,952 settled quote tickers over 20 ET dates (quote log 69,693 tickers / 26 ET dates); gate (15+ dates, 23k+ tickers)=1.
- Scored F3 NBA prop panel: 13,981 paired real-ask contracts over 17 ET dates; player-pid match share=1.0000; box match share=1.0000.

## Primary walk-forward metrics

Lower Brier/log-loss is better. `d` values are model minus baseline; clustered 95% CIs and BH/Holm q-values are in the JSON. Baselines: `market` = real-vig B1_market_close (consensus_main fair) for F1/F2 and Kalshi quote mid for F3; `parent` = pooled L2 residual logistic on fixed controls; `role_specific` = separate L2 residual logistic per role bucket.

| Fold | n | Model | Brier | LogLoss | Market Brier | d Brier vs market | d Brier vs role_specific |
|---|---:|---|---:|---:|---:|---:|---:|
| F1 | 25016 | market | 0.244765 | 0.682445 | 0.244765 | 0.000000 | -0.000802 |
| F1 | 25016 | parent | 0.244652 | 0.682186 | 0.244765 | -0.000114 | -0.000915 |
| F1 | 25016 | role_specific | 0.245567 | 0.684204 | 0.244765 | 0.000802 | 0.000000 |
| F1 | 25016 | hb | 0.244748 | 0.682377 | 0.244765 | -0.000018 | -0.000820 |
| F1 | 2571 | hb_kept_subset | 0.247271 | 0.687594 | 0.245718 | 0.001553 | 0.000775 |
| F2 | 23548 | market | 0.245381 | 0.683807 | 0.245381 | 0.000000 | 0.000035 |
| F2 | 23548 | parent | 0.245098 | 0.683233 | 0.245381 | -0.000284 | -0.000249 |
| F2 | 23548 | role_specific | 0.245347 | 0.683763 | 0.245381 | -0.000035 | 0.000000 |
| F2 | 23548 | hb | 0.245141 | 0.683321 | 0.245381 | -0.000240 | -0.000205 |
| F2 | 823 | hb_kept_subset | 0.241369 | 0.676065 | 0.241361 | 0.000008 | -0.000334 |
| F3 | 13981 | market | 0.134989 | 0.432044 | 0.134989 | 0.000000 | -0.001355 |
| F3 | 13981 | parent | 0.135369 | 0.433309 | 0.134989 | 0.000380 | -0.000975 |
| F3 | 13981 | role_specific | 0.136344 | 0.436592 | 0.134989 | 0.001355 | 0.000000 |
| F3 | 13981 | hb | 0.135341 | 0.433191 | 0.134989 | 0.000351 | -0.001003 |
| F3 | 1451 | hb_kept_subset | 0.187236 | 0.553663 | 0.186881 | 0.000355 | -0.000126 |

## Posterior scale of residuals and variance components

Counterargument first: market residuals may be almost pure noise, so hierarchical pooling should shrink all random effects toward zero. Posterior variance-component scales test this directly (values are posterior variance tau^2 in logit space).

- F1: role tau2 by market={'ast': 0.001735, 'pts': 0.009465, 'reb': 0.000939, 'tpm': 0.001289}; player-within-role tau2 by role={'CB': 0.002595, 'CS': 0.002442, 'FB': 0.00269, 'FS': 0.002592, 'GB': 0.002689, 'GS': 0.002614}; opponent tau2 by market={'ast': 0.004041, 'pts': 0.002189, 'reb': 0.001816, 'tpm': 0.003687}; posterior residual SD mean=0.093165 median=0.092700; mean |residual|=0.097398; abstain share=0.8972.
- F2: role tau2 by market={'ast': 0.002119, 'pts': 0.00181, 'reb': 0.000969, 'tpm': 0.000749}; player-within-role tau2 by role={'CB': 0.002563, 'CS': 0.00292, 'FB': 0.002919, 'FS': 0.002587, 'GB': 0.002685, 'GS': 0.00275}; opponent tau2 by market={'ast': 0.004666, 'pts': 0.002147, 'reb': 0.001359, 'tpm': 0.003597}; posterior residual SD mean=0.080062 median=0.079434; mean |residual|=0.069989; abstain share=0.9651.
- F3: role tau2 by market={'ast': 0.001356, 'pts': 0.000923, 'reb': 0.000383, 'tpm': 0.00043}; player-within-role tau2 by role={'CB': 0.002565, 'CS': 0.002349, 'FB': 0.002989, 'FS': 0.002522, 'GB': 0.002843, 'GS': 0.002768}; opponent tau2 by market={'ast': 0.00465, 'pts': 0.001287, 'reb': 0.001346, 'tpm': 0.003003}; posterior residual SD mean=0.116416 median=0.121664; mean |residual|=0.139853; abstain share=0.8962.

## H1 hierarchical pooling vs market and separate role models

- F1: HB vs market dBrier=-0.000018 (gid CI=[-0.00038106394885662213, 0.00036184209620069256], q_BH=0.9810); HB vs role_specific dBrier=-0.000820 (q_BH=0.0240); HB vs parent dBrier=0.000096 (q_BH=0.4977).
- F2: HB vs market dBrier=-0.000240 (gid CI=[-0.0005096527774099757, 3.3115104274063915e-05], q_BH=0.2656); HB vs role_specific dBrier=-0.000205 (q_BH=0.3756); HB vs parent dBrier=0.000043 (q_BH=0.7331).
- F3: HB vs market dBrier=0.000351 (gid CI=[-7.944027981250282e-05, 0.0007849110406849241], q_BH=0.2877); HB vs role_specific dBrier=-0.001003 (q_BH=0.0240); HB vs parent dBrier=-0.000028 (q_BH=0.7049).

## H2 posterior-uncertainty abstention

- F1: directional hit rate all=0.5316 kept=0.5371 abstained=0.5309 (kept n=2571, abstained n=22445, abstain share=0.8972); kept vs abstained hit-rate diff=0.0062 (q_BH=0.7592); kept vs all diff=0.0056 (q_BH=0.7592); kept-subset Brier HB vs market dBrier=0.001553.
- F2: directional hit rate all=0.5317 kept=0.5844 abstained=0.5298 (kept n=823, abstained n=22725, abstain share=0.9651); kept vs abstained hit-rate diff=0.0547 (q_BH=0.0240); kept vs all diff=0.0528 (q_BH=0.0240); kept-subset Brier HB vs market dBrier=0.000008.
- F3: directional hit rate all=0.6049 kept=0.6582 abstained=0.5987 (kept n=1451, abstained n=12530, abstain share=0.8962); kept vs abstained hit-rate diff=0.0594 (q_BH=0.0240); kept vs all diff=0.0533 (q_BH=0.0240); kept-subset Brier HB vs market dBrier=0.000355.

## Candidate variables (new, pregame, walk-forward tested)

Four new pregame candidates span opponent defense (lagged box), player-vs-opponent residual history (EB-shrunk, strictly prior dates), opponent pace geometry (lagged box), and odds-hist opening-to-latest line movement (read-only SQLite). Each is a one-variable L2 residual correction fitted on the prior training slice; all fold/metric tests enter global BH/Holm. F3 odds-hist history is unavailable, so `c_mkt_move` is skipped there.

| Candidate | Family | F1 dBrier vs mkt | F2 dBrier vs mkt | F3 dBrier vs mkt | min q_BH |
|---|---|---:|---:|---:|---:|
| c_opp_pos_def_box | schedule_opponent_defense_box | -0.000188 | -0.000227 | 0.000022 | 0.0719 |
| c_player_opp_matchup | opponent_matchup_history | 0.000001 | 0.000001 | 0.000000 | 0.3102 |
| c_opp_pace_box | schedule_pace_geometry_box | -0.000207 | -0.000263 | 0.000080 | 0.1608 |
| c_mkt_move | market_microstructure_line_movement | 0.000003 | 0.000002 | n/a | 0.2656 |

## Fee-adjusted execution / ROI

Taker selection uses `p_model - ask - fee >= 0.02`; fees are exact ceil `ceil(0.07*p*(1-p)*100)/100`. Historical uses real-vig consensus_main ask; F3 uses real Kalshi yes/no asks with spread <= 0.05. Abstain-gated ROI additionally requires the residual 95% posterior interval to exclude zero.

- F1 HB all: n=0, ROI=n/a, game CI=None, date CI=None, profit=$0.00, staked=$0.00; abstain-gated n=0, ROI=n/a; parent n=0, role_specific n=115.
- F2 HB all: n=0, ROI=n/a, game CI=None, date CI=None, profit=$0.00, staked=$0.00; abstain-gated n=0, ROI=n/a; parent n=0, role_specific n=4.
- F3 HB all: n=460, ROI=0.0142, game CI=[-0.057498469205244554, 0.09383846294339408], date CI=[-0.065549766194329, 0.1133031638104825], profit=$3.76, staked=$265.24; abstain-gated n=455, ROI=0.0156; parent n=415, role_specific n=3947.

## Counterargument and decision

Strongest counterargument: market residuals are close to noise, so player/role/opponent partial pooling will shrink every effect toward zero and any apparent improvement is selection noise. The posterior variance-component estimates, fixed chronological folds, temporal-only selection, lagged box features, both game- and date-clustered CIs, global BH/Holm correction, and real-ask exact-fee evaluation test this directly. Historical Kalshi mid is absent locally, so F1/F2 benchmark real-vig B1_market_close and F3 benchmarks real Kalshi mid/ask; the full dual-venue dual-baseline certification is therefore not available for F1/F2.

**Decision: NO EDGE**. Gate: coverage=1; HB improves vs market all folds={'brier': 0, 'logloss': 0}; significant vs market all folds={'brier': 0, 'logloss': 0}; significant vs role_specific all folds={'brier': 0, 'logloss': 0}; abstention hit-rate significant all folds=0; F3 ROI gate=0; ROI BH/Holm significant=0.

## Artifacts

- Reproducible script: `fbq789_ml_hierarchical_bayes_role_residual_market.py` (prep helper: `fbq789_prep.py`)
- Metrics and audit: `fbq789_ml_hierarchical_bayes_role_residual_market.json`
- Report: `fbq789_ml_hierarchical_bayes_role_residual_market.md`
- Per-row OOS predictions: removed after evaluation per disk-hygiene rule for non-winner raw prediction dumps (only compact eval JSON, report and scripts remain).
- Verified five-line summary appended to `MASTER_FINDINGS.md`.
