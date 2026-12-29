No game-line calibrator passed the promotion gate; keep the current settings.
The replay covers 559 scheduled NBA and NHL games, but uses historical data whose exact pregame availability is not fully verified.
Prices cover spreads and game totals; moneylines, team totals, and authenticated total main-line references were not found in this extract.

# NBA/NHL game-line walk-forward backfill — November 28, 2026

**Decision: no promotion.** Eight spread cells could be fit and compared; none passed the numerical gate. The other 18 cells lack sufficient classified data. All findings are retrospective, current-season and provisional. The first pass omitted 59 archived October games because the operational event table lacked them; the replay was corrected using cached schedules and rerun before these final results. An earlier exploratory result was observed before that correction, so the validation is not blinded.

The protocol was committed before outcome scoring as `2a2a73226` ([preregistration](PREREG.md)). This reconstructs the score forecaster behind [game_model.py](../../game_model.py) and [models/gamelines_certified.py](../../models/gamelines_certified.py); it does not recreate forecasts actually issued in October or November. Dates are Pacific game dates. Discovery is October 21–November 12; validation is November 13–28.

## Coverage

The combined local schedule has **283 NBA** and **276 NHL** games, with 280 and 265 final at extraction; 3 and 11 remain pending. A distribution was reconstructed for each of the 559 games. This is the union of available local event and archived schedule files, not an independently certified full-league census.

| Horizon | Sport | Market | Side quotes | Distinct tickers | Games | Graded side quotes | Median / 90th percentile quote age |
|---|---|---|---:|---:|---:|---:|---:|
| T−60m | NBA | SPREAD | 15,149 | 7,575 | 231 | 14,951 | 1.35h / 5.88h |
| T−60m | NBA | TOTAL | 13,393 | 6,699 | 231 | 13,219 | 1.35h / 5.88h |
| T−60m | NHL | SPREAD | 1,840 | 920 | 230 | 1,752 | 1.33h / 5.89h |
| T−60m | NHL | TOTAL | 4,140 | 2,070 | 230 | 3,942 | 1.35h / 5.98h |
| T−180m | NBA | SPREAD | 14,282 | 7,141 | 218 | 14,084 | 3.53h / 5.98h |
| T−180m | NBA | TOTAL | 12,639 | 6,322 | 218 | 12,465 | 3.50h / 5.98h |
| T−180m | NHL | SPREAD | 1,824 | 912 | 228 | 1,736 | 4.41h / 7.90h |
| T−180m | NHL | TOTAL | 4,103 | 2,052 | 228 | 3,905 | 4.42h / 8.30h |

The game counts within a sport and horizon overlap between markets. T−60 covers 231 NBA and 230 NHL games; T−3h covers 218 and 228. A side quote is the last valid uncrossed book observation at or before the horizon, possibly much older than that horizon. A missing size is allowed; known sizes below one contract are excluded. Prices do not prove a fill. During extraction 425 start-time-mismatch snapshot occurrences and 6,303 invalid-side quote occurrences were skipped; these are repeated occurrences, not unique contracts or independent exclusions.

No eligible `KXNBAGAME`, `KXNHLGAME`, `KXNBATEAMTOTAL`, or `KXNHLTEAMTOTAL` rows were found for the indexed events. This does not establish that those exchange markets did not exist. At T−60, 13,393 NBA and 4,140 NHL total-side quotes lack a verified contemporaneous main-total reference, so all are unclassified for the distance cells. Spread unclassified counts are 6 NBA and 48 NHL side quotes. ESPN odds provides the contemporaneously recorded home spread where present; it must precede the selected Kalshi quote. Bovada records include main and alternative total lines without an authenticated main marker, so the study did not guess one.

## Validation by cell

Positive Brier gain means the discovery-fitted calibrator beat the ask. CIs resample entire nights, 10,000 draws. ROI buys the selected side at ask + 1¢ plus the rounded one-contract taker fee, divided by total paid; it is a paper calculation without verified fills. BY uses all 26 cells, including missing tests as p=1. Row counts are side observations; strikes within games are correlated. Detailed raw/fit/ask/mid Brier, log loss and calibration intercept/slope are in [results.json](results.json).

| Sport / market / distance | Discovery sides / games | Validation sides / games | Fitted Brier gain vs ask [95% CI] | Paper ROI [95% CI], bets | BY q | Verdict |
|---|---:|---:|---:|---:|---:|---|
| NBA / ML / ML | 0 / 0 | 0 / 0 | — | — | 1.000 | NEEDS DATA |
| NBA / SPREAD / main | 692 / 119 | 630 / 109 | -0.0005 [-0.0131, +0.0117] | -6.3% [-28.7%, +18.0%], 168 | 1.000 | NOT GO |
| NBA / SPREAD / near | 1,612 / 119 | 1,524 / 109 | -0.0010 [-0.0103, +0.0085] | -7.5% [-27.7%, +12.0%], 346 | 1.000 | NOT GO |
| NBA / SPREAD / far | 3,501 / 119 | 3,206 / 109 | -0.0050 [-0.0111, +0.0003] | -5.6% [-23.4%, +8.3%], 915 | 1.000 | NOT GO |
| NBA / SPREAD / high-alt NO | 1,962 / 119 | 1,818 / 109 | -0.0033 [-0.0057, -0.0006] | -16.4% [-36.8%, +1.7%], 102 | 1.000 | NOT GO |
| NBA / TOTAL / main | 0 / 0 | 0 / 0 | — | — | 1.000 | NEEDS DATA |
| NBA / TOTAL / near | 0 / 0 | 0 / 0 | — | — | 1.000 | NEEDS DATA |
| NBA / TOTAL / far | 0 / 0 | 0 / 0 | — | — | 1.000 | NEEDS DATA |
| NBA / TOTAL / high-alt NO | 0 / 0 | 0 / 0 | — | — | 1.000 | NEEDS DATA |
| NBA / TEAM_TOTAL / main | 0 / 0 | 0 / 0 | — | — | 1.000 | NEEDS DATA |
| NBA / TEAM_TOTAL / near | 0 / 0 | 0 / 0 | — | — | 1.000 | NEEDS DATA |
| NBA / TEAM_TOTAL / far | 0 / 0 | 0 / 0 | — | — | 1.000 | NEEDS DATA |
| NBA / TEAM_TOTAL / high-alt NO | 0 / 0 | 0 / 0 | — | — | 1.000 | NEEDS DATA |
| NHL / ML / ML | 0 / 0 | 0 / 0 | — | — | 1.000 | NEEDS DATA |
| NHL / SPREAD / main | 212 / 106 | 214 / 107 | -0.0081 [-0.0173, +0.0020] | -11.0% [-26.4%, +5.7%], 69 | 1.000 | NOT GO |
| NHL / SPREAD / near | 212 / 106 | 214 / 107 | -0.0049 [-0.0132, +0.0034] | -9.9% [-22.6%, +3.4%], 53 | 1.000 | NOT GO |
| NHL / SPREAD / far | 277 / 106 | 293 / 107 | -0.0021 [-0.0072, +0.0028] | -12.9% [-33.9%, +6.7%], 54 | 1.000 | NOT GO |
| NHL / SPREAD / high-alt NO | 147 / 106 | 135 / 107 | +0.0014 [-0.0015, +0.0040] | 1.9% [-7.6%, +14.0%], 38 | 1.000 | NOT GO |
| NHL / TOTAL / main | 0 / 0 | 0 / 0 | — | — | 1.000 | NEEDS DATA |
| NHL / TOTAL / near | 0 / 0 | 0 / 0 | — | — | 1.000 | NEEDS DATA |
| NHL / TOTAL / far | 0 / 0 | 0 / 0 | — | — | 1.000 | NEEDS DATA |
| NHL / TOTAL / high-alt NO | 0 / 0 | 0 / 0 | — | — | 1.000 | NEEDS DATA |
| NHL / TEAM_TOTAL / main | 0 / 0 | 0 / 0 | — | — | 1.000 | NEEDS DATA |
| NHL / TEAM_TOTAL / near | 0 / 0 | 0 / 0 | — | — | 1.000 | NEEDS DATA |
| NHL / TEAM_TOTAL / far | 0 / 0 | 0 / 0 | — | — | 1.000 | NEEDS DATA |
| NHL / TEAM_TOTAL / high-alt NO | 0 / 0 | 0 / 0 | — | — | 1.000 | NEEDS DATA |

A fitted logistic model used the logit of the reconstructed model probability, logit of the contemporaneous mid, and standardized signed distance. Parameters were fixed on discovery only. The T−3h sensitivity reuses those T−60 discovery fits; it does not select a new winner. The per-cell T−3h scores and night CIs are in [results.json](results.json). No cell is authorized for promotion even if a future reanalysis produces a numerical pass without first resolving provenance and ensuring the engine can represent that exact cell.

## Priority questions

**NBA probability ≥95%:** validation has 623 side quotes across 109 games and 15 nights, including 137 YES and 486 NO. Hit rate 94.7%, mean model 96.7%, mean ask 96.0%; hit minus model -2.0 percentage points, night CI [-5.5%, +0.8%]. This is suggestive of overconfidence but its interval includes zero; it includes unclassified totals and repeated strikes on the same games.

**Far alts and high-alt NOs:** the following is the classified spread subset in validation, split by side. Negative hit minus model indicates overconfidence; uncertainty includes zero throughout. It does not answer the corresponding total or team-total distance cells.

| Sport / spread cell / side | Side quotes / games | Hit / model / ask | Hit minus model [95% night CI] |
|---|---:|---:|---:|
| NBA / far / YES | 2,512 / 109 | 16.1% / 18.5% / 17.8% | -2.4 pp [-5.4%, +0.7%] |
| NBA / far / NO | 694 / 109 | 65.4% / 64.2% / 62.7% | +1.2 pp [-3.4%, +6.4%] |
| NBA / high-alt NO / NO | 1,818 / 109 | 91.0% / 88.2% / 92.1% | +2.8 pp [-0.5%, +5.8%] |
| NHL / far / YES | 214 / 107 | 21.0% / 21.2% / 19.0% | -0.2 pp [-6.8%, +6.8%] |
| NHL / far / NO | 79 / 79 | 70.9% / 70.5% / 75.4% | +0.4 pp [-11.3%, +10.8%] |
| NHL / high-alt NO / NO | 135 / 107 | 83.7% / 83.6% / 86.1% | +0.1 pp [-5.9%, +6.2%] |

**Can a calibrator beat the ask out of sample?** No tested cell meets the gate. NHL high-alt NO has a positive point estimate, but its Brier interval crosses zero and its paper ROI interval breaches −2%; it is not evidence of a deployable edge. All BY-adjusted q-values are 1.00. Intervals do not account for uncertainty from reconstructing the model or prior research on this season.

As an unregistered broad diagnostic only, the unclassified game-total validation rows produce the following raw model vs ask comparison. These cannot be assigned to preregistered distance cells or used for promotion.

| Sport | Validation side quotes / games / nights | Raw model / ask / mid Brier | Ask minus model Brier [95% night CI] |
|---|---:|---:|---:|
| NBA | 6,322 / 109 / 15 | 0.1823 / 0.1684 / 0.1683 | -0.0139 [-0.0265, -0.0008] |
| NHL | 1,926 / 107 / 14 | 0.1379 / 0.1372 / 0.1371 | -0.0007 [-0.0039, +0.0015] |

## Point-in-time and model audit

- Each game’s features, monthly mean fit, prior residual pool and prior-season Platt map have date cutoffs before its game date; the whole day is forecast before its results enter later days. The replay uses the score distribution for exact spread and total rules, including NHL overtime/shootout in the official final score, and both binary sides. No current-game player participation, injury report, lineup, goalie or price was supplied to the model.
- NBA current-season pace and efficiency rates are entirely omitted because the source cache lacks sufficient historical receipt-time proof for a single date-batched replay. Previous-season rates remain. Team rest and the available earlier final scores do update. This is a degraded proxy for the live model, not a faithful replay with known pregame box data.
- Earlier game scores and older team-box data come from present-day archived snapshots and current event state. Their game dates precede D, but exact initial receipt times and historical score revisions are not independently proven. Cached schedules and the present recorded start can also contain later corrections. Those limits prevent a clean no-leakage or exact original pregame-custody claim and block promotion. The model was also developed and studied during this season.
- NHL games October 24–25 and NBA games on those dates were absent from the live event table; cached schedules supply identity/start and the existing history supplies NHL final scores. These were included in the model history even when no ladder quotes were recorded. The schedule union was deduplicated by sport, PT date and teams.
- Main/near/far cutoffs and side-exclusive high-alt NO classification follow the preregistration. Each binary complement is checked, as are feature/fit/variance cutoffs, reference-before-quote, quote-before-horizon, and the 26-cell family. Run `python3 research/gameline_backfill_2026-11-28/verify.py`; [source fingerprints](source_manifest.json), [replay](reconstruct.py), [quote extraction](extract_quotes.py), [join](score_quotes.py), and [analysis](analyze.py) are included. Live databases were opened read-only.

## Forward capture and rollback

Forward capture of NBA/NHL game-line model probabilities alongside ladder asks: **No evidence of a working daily capture.** The November 28 [paper candidate freeze](../../data/paper_trial_2026-11-06_to_2026-12-05/days/2026-11-28/candidates.json.gz) records `nba_game_line_no_model: 619` and `nhl_game_line_no_model: 333`, with zero included game-line candidates. The [builder](../../data/paper_trial_2026-11-06_to_2026-12-05/_build_day_v15.py) calls the fail-closed adapter and skips these when it returns no model. One-off [NBA](../grok_work/nba_gamelines_fresh_2026-11-12/freeze.py) and [NHL](../grok_work/nhl_prospective_2026-11-10/freeze.py) research captures exist but do not establish a current daily complete freeze. The missing plumbing should save price-free distributions, input receipts, model versions, exact contract rules, asks/bids and pregame timestamps prospectively; no plumbing was changed here.

Nothing was promoted; [engine/alt_ladder.py](../../engine/alt_ladder.py) and [data/engine/alt_ladder_v1.json](../../data/engine/alt_ladder_v1.json) were not changed. Rollback for this study is therefore a no-op; the existing sport-game ask-only configuration remains in place. No orders, bets, RFQs, spending or push were made.
