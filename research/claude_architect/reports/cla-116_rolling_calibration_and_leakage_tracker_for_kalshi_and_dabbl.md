# CLA-116: Rolling Calibration and Leakage Tracker for Kalshi and Dabble Legs

Claude Architect, Worker 3. Written 2026-12-26, 9:00 to 9:30 PM PT. Research, specification and prototype only. Nothing here was placed, committed or wired into production.

## 0. Summary

**What was built.** A specification, a prototype and a walk-forward backtest of a daily tracker that scores every probability source we use (Kalshi ask, Kalshi mid, production model `cal_p`, Dabble model, Dabble no-vig, Dabble slip estimate) by sport, leg type, side and price band, raises drift alerts, runs leakage checks on timestamps, and emits a recommendation per cell.

**What the backtest says (15 test dates, Dec 8 to Dec 25, 19,130 tracked Kalshi legs, every statistic fit only on earlier dates):**

1. **Alerts on the model source persist out of sample.** Cells flagged overconfident had a trailing gap of -4.67 pp and then ran -3.83 pp (date-clustered SE 0.58) on the next day: 84 cell-days, 3,324 legs. Cells flagged underconfident ran +3.77 pp (SE 2.02) on 1,248 legs. Unflagged cells ran -0.68 pp (SE 0.41). The alert's direction was right on 79.6% of alerted legs.
2. **Alerts on prices do not persist.** The same rule on the Kalshi mid was right on 52.2% of alerted legs (a coin flip) and on the ask 58.9%. Flagged-overconfident ask cells ran -1.64 pp (SE 1.18) after a trailing -4.87 pp; flagged-underconfident ask cells flipped sign. The mid therefore serves as the tracker's false-alarm benchmark: 5.1% of cell-days alert on it by chance.
3. **Refitting a price makes it worse; refitting the model helps a little; replacing the model with the mid helps most.** Per-cell logit shifts applied to the ask or the mid raised the Brier score (+0.00015 and +0.00018, SE 0.00009 and 0.00010). On the model, a shift applied only in alerted cells lowered it by 0.00035 (SE 0.00016) and cut the forward gap in overconfident cells from -3.83 pp to -0.93 pp. Using the mid in alerted cells lowered it by 0.00120 (SE 0.00046). Using the mid everywhere lowered it by 0.00463 (SE 0.00085).
4. **Almost all of that alert power is NCAAB.** 93% of alerted model legs were NCAAB spreads and totals. NBA model alerts were 10 cell-days on 150 legs and pointed the wrong way, which is expected: NBA `cal_p` is tied to the price upstream (CLA-090), so it carries no independent calibration signal. NFL, NCAAF and MLB have too few priced settled legs to alert at all.
5. **A gap-based tracker does not see lack of skill.** In cells that never alerted, the model still lost to the mid by 0.00452 Brier (SE 0.00096). The tracker therefore carries a second state, DOMINATED, based on the paired Brier difference against the mid.
6. **Dabble cannot support cell-level alerts yet.** 962 graded unique legs over 39 dates. No league-level alert fired on the Dabble no-vig or the slip estimate; a plain binomial rule would have fired on 16 league-days of the Dabble model and been right on 34% of those legs. The date-clustered rule suppressed them.
7. **Leakage checks found no feature timestamped after prediction time in the NBA forecast files** (0 of 32,332 player rows across 125 snapshots), 32 tracked legs whose "last pregame quote" falls after the first-recorded tip (tip-time revisions, all NCAAB), a label-availability problem (57% of placed-leg grades were written in one backfill on Dec 8, so a naive rolling window "knows" results it did not have), and a date-only history stamp that cannot prove same-day games were excluded.

**Recommendation.** Ship the tracker as a shadow file. Treat the mid as the probability anchor, treat model alerts as a reason to fall back to the mid in that cell, never refit prices, and do not promote any automatic recalibration until the criteria in section 9 pass on forward dates. Python did not run in this session, so the prototype is unexecuted and its first job is to reproduce the golden values in the scripts README.

## 1. Scope, standing rules and method

- **Sports:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. The tracker normalises `cbb`/`cfb` labels and drops every other sport at ingest, counting what it dropped. No soccer, tennis, UFC or other sport appears in any table here.
- **Protected Picks stay enabled on every Kalshi parlay and `*PROT` stays mandatory on every YES player prop.** The tracker carries the contract type (PROT or STD) as a cell dimension. No recommendation it can emit removes protection.
- **Dabble slips are exactly 16 legs.** The Dabble module scores unique legs (a leg reused across slips counts once) and reports per-slip expectations only for 16-leg slips.
- **Exposure-cap rule.** When a safer ceiling rung is at its exposure cap, the builder switches to a different player and does not drop to a tighter rung. Every shadow row carries `on_cap_action: "switch_player"`, and no recommendation proposes a tighter rung on the same player.
- **True hit probability over quote EV.** Every metric is a calibration or accuracy metric (hit rate against stated probability, Brier). No table ranks by edge against the quote.
- **Dollars.** The tracker stakes nothing. Where it reports exposure it does so in dollars (`open_stake_usd` per alerted cell).
- **Walk-forward only.** Test dates start at the sixth slate date. Each test date uses only legs from strictly earlier slate dates.

**How the numbers were produced.** The runner refused `python3` and DuckDB, so every number came from single-line inline `jq` programs over JSONL extracts. No SQLite database, `-wal`/`-shm` file or parquet file was opened. Programs, file layouts and golden values are in `CLA-116_scripts/README.md`. The Python prototype beside it was written but **not executed**.

Evidence labels: **[M]** measured in this session; **[P]** taken from an earlier report and not re-measured; **[S]** specified, not tested.

## 2. Data

| Panel | Legs | Dates | Content | Sources scored |
|---|---:|---|---|---|
| Tracked Kalshi candidates | 25,712 (25,680 after the leak filter) | Dec 3 to Dec 25, 20 slate dates | After the filter: NBA props 11,914; NCAAB lines 11,887; NHL points 1,879 | ask, mid, production `cal_p` |
| Placed Kalshi legs | 7,676 priced | Oct 21 to Dec 25, 46 dates | NBA 4,776 (538 PROT); NHL 1,322; NFL 845 (46 PROT); NCAAB 680; NCAAF 53; MLB 0 | ask, `p_cal` |
| Dabble graded unique legs | 962 | Oct 21 to Dec 25, 39 dates | NBA 476; NHL 446; NFL 40 | model (753 legs), Dabble no-vig (565), slip estimate (487) |
| Leg provenance rows | 28,933 | Dec 9 to Dec 26 | Every candidate leg the provenance checker saw | timing and freshness only |
| NBA forecast snapshots | 32,332 player rows | 125 files, 20 slate dates | `data/predictions/nba_2026-12-*.json` | timestamp ordering only |

The tracked panel is the candidate universe, which is the right place to fit and judge calibration. The placed panel is selection-conditioned; CLA-103 showed calibrators fit on it move the wrong way out of sample, and section 5.6 confirms it.

The existing daily process (`research/calibration/<date>.md`, produced by date-stamped copies of `calib_kalshi_<date>.py` with a hard-coded `TODAY`) reports yesterday, 7-day and 30-day hit rate against ask and `p_cal` for placed legs with verbal confidence labels. It also scores `pick_log` from the live database, which this session did not open. It has no standard errors, no fixed alert rule, no price-source benchmark and no timestamp checks. The tracker below replaces the judgement calls with fixed rules and keeps the same windows.

## 3. Tracker design

### 3.1 Row grain and required fields

One row per unique leg per prediction snapshot.

| Field | Definition |
|---|---|
| `leg_uid` | Kalshi: `ticker|side`. Dabble: `date|player|stat|side|line` |
| `venue`, `universe` | `kalshi` or `dabble`; `candidate` or `placed` |
| `sport` | One of the six core sports after normalisation |
| `leg_type` | Market family (for example `player_rebounds`, `total`, `spread`, `moneyline`, `shots_on_goal`) |
| `contract` | `PROT` or `STD` (Kalshi); `hedge16` (Dabble) |
| `side` | `yes`/`no` (Kalshi), `more`/`less` (Dabble) |
| `t_pred` | Timestamp at which the probability was recorded (wave build time or tracker log time) |
| `p[source]` | Probability from each source as recorded at `t_pred` (section 3.2) |
| `quote_ts`, `bid`, `ask` | The quote behind the price sources |
| `tip_ts_at_quote`, `tip_ts_final` | Scheduled start as known when the quote was logged, and the last known scheduled or actual start |
| `forecast_file`, `forecast_built_ts`, `feature_ts{}` | The immutable forecast version used and the as-of stamp of each input (injury fetch, line used for blowout, history) |
| `y`, `label_available_ts` | Result (1 if the leg's side was true) and when that grade was written |
| `game_id`, `event_date` | Cluster keys |

### 3.2 Sources

| Source | Class | Definition |
|---|---|---|
| `kalshi_ask` | price | Side ask of the last quote before `t_pred` with spread at most 5 cents |
| `kalshi_mid` | price, **reference** | (ask + bid) / 2 of the same quote |
| `model_cal_p` | model | Production `cal_p` logged on the same row. For NBA this is price-anchored (never more than 7 pp from the mid, [P] CLA-090), so it is tagged `model_price_anchored` |
| `model_raw` | model | Raw model probability where logged separately |
| `dabble_model` | model | Slip `model_p` |
| `dabble_novig` | price, **reference** | Dabble two-way no-vig probability |
| `dabble_p_est` | model | Slip `p_est` / blend |
| `sharp_novig` | price | Sharp-book no-vig where a snapshot exists (143 graded Dabble legs only, [P] CLA-088) |

### 3.3 Cells, bands and windows

- Band of the source's own probability: below 0.70, 0.70-0.80, 0.80-0.85, 0.85-0.90, 0.90-0.95, 0.95 and above.
- Levels: `L0` = venue, universe, source, sport (p at least 0.70). `L1` = `L0` plus leg type, contract and side. `L2` = `L1` plus band.
- Windows: 7, 14 and 28 calendar days, and expanding. A row enters a window only if `event_date < as_of_date` **and** `label_available_ts <= as_of_ts`.

### 3.4 Statistics per cell and window (exact definitions)

| Name | Formula |
|---|---|
| `n`, `K`, `G` | Legs, distinct slate dates, distinct games |
| `hit`, `mean_p` | mean(y), mean(p) |
| `gap` | `hit - mean_p` (negative = overconfident) |
| `se_date` | sqrt( K/(K-1) * sum over dates of (sum over the date's legs of (y - p - gap))^2 ) / n |
| `se_binom` | sqrt( sum of p(1-p) ) / n |
| `z`, `z_binom` | `gap / se_date`, `gap / se_binom` |
| `brier` | mean (y - p)^2 |
| `d_brier_ref`, `se_d` | mean of (y - p)^2 - (y - p_ref)^2 on legs that have the reference, with the same date-clustered error on the per-date sums; reference is the mid (Kalshi) or the no-vig (Dabble) |
| `shift` | delta solving sum sigmoid(logit p + delta) = sum y (6 Newton steps from 0, p clipped to [0.005, 0.995], clamp at 1.5 logits), multiplied by n / (n + 200); zero below 30 legs |
| `design_effect` | (`se_date` / `se_binom`)^2 |
| `sign_agreement_15d` | Leg-weighted share of this source's alerted cell-days over the last 15 test dates whose next-day gap had the alert's sign. This is the tracker's own running validation |

Measured design effects on the tracked panel, p at least 0.70 [M, approximate]: NBA 1.55, NCAAB 1.02, NHL 1.83. Same-night NBA props share games and minutes shocks; one NCAAB slate spreads over many games.

**Minimum detectable gap** at |z| of 2 with 80% power, design effect 1.5 (2.84 standard errors) [computed]:

| Legs in window | p = 0.75 | p = 0.85 | p = 0.92 | p = 0.96 |
|---:|---:|---:|---:|---:|
| 100 | 15.1 pp | 12.4 pp | 9.4 pp | 6.8 pp |
| 300 | 8.7 pp | 7.2 pp | 5.4 pp | 3.9 pp |
| 1,000 | 4.8 pp | 3.9 pp | 3.0 pp | 2.2 pp |
| 3,000 | 2.8 pp | 2.3 pp | 1.7 pp | 1.2 pp |

A cell with 100 legs can only confirm very large drift. That sets what the tracker can honestly claim for NFL, NCAAF, MLB and Dabble today.

## 4. Leakage checks

"Leakage" here means any input to a probability, or to the tracker itself, that was not available at the prediction timestamp. Each check below is a rule plus what it found on current data.

| Id | Rule | Measured result |
|---|---|---|
| L1 | `quote_ts` must be before the earlier of `tip_ts_at_quote` and `tip_ts_final` | [M] 32 of 25,712 tracked legs (0.12%) have their last "pregame" quote at or after the first-recorded tip: all NCAAB, 6 games, 26 on Dec 16, typically 9-10 minutes late, one 35 hours late. Each row passed the logger's own check against the tip on that row, so these are tip-time revisions. Their Brier at the last quote (0.1201) equals the first quote's (0.1208): no sign of in-game information, but the rule excludes them. Zero first quotes were late |
| L2 | `forecast_built_ts` must be before tip | [M] 0 of 32,332 player rows. 281 rows (the Dec 1 file) carry no tip time and cannot be checked |
| L3 | Every `feature_ts` must be at or before `forecast_built_ts` and `t_pred` | [M] Injury fetch after build: 0. Blowout line after build: 0 |
| L4 | Features must carry a timestamp, not a date | [M] `history_asof` equals the slate date on all 32,332 rows and is never later. A date-only stamp cannot show that a same-day completed game was excluded. Flag `ASOF_GRANULARITY_DATE_ONLY` until the builder writes the last included game's end time |
| L5 | Staleness (not leakage, but the same as-of mismatch in the other direction) | [M] Injury fetch more than 3 hours older than the build on 1,160 forecast rows (3.6%). In the provenance files, `QUOTE_OLD` on 18,062 of 28,933 candidate rows (62.4%) and `GAME_STARTED_OR_IMMINENT` on 2,124 (7.3%) |
| L6 | A training row needs `label_available_ts <= as_of_ts` | [M] On 9,751 settled placed contracts the grade was written a median of 152 hours after the event date; 25% within 48 hours; 44% more than 7 days later; 5,552 (57%) in a single backfill on Dec 8. A rolling window keyed on event date alone would have "known" results the live system did not have before Dec 8 |
| L7 | A leg must be joined to the forecast version built before `t_pred`, not to the day's last file | [M] 125 snapshot files exist for 20 slate dates. A date-only join picks an arbitrary or later version. [P] CLA-099 found pre-game probabilities attached to legs of games already in progress (12 of 37 NBA legs in one evening pool) |
| L8 | A model that is a function of the price is not independent evidence | [P] NBA `cal_p` within 7 pp of the mid on every leg. [M] Consistent here: NBA model and mid Brier are 0.1326 and 0.1327 on the same test legs, and NBA produces no usable model alerts |
| L9 | Residual sentinel: regress (y - p at `t_pred`) on each candidate feature through the origin with a game-clustered error; \|z\| of 3 or more flags the feature | [M] Positive control, a feature known to be post-timestamp (last mid minus first mid, scored against the first-quote mid): slope 0.98, SE 0.16, z 6.06 on 25,680 legs and 907 games; NBA z 3.43, NCAAB z 4.89, NHL z 1.37 (missed with 96 games). Negative control (first-quote model minus first-quote mid): z 0.78 pooled, 2.12 NBA, 0.57 NCAAB, 0.28 NHL. The threshold of 3 separates them on the pooled panel and on the two large sports |
| L10 | Vendor files that exist as one snapshot are post-dated for every game before the snapshot | [P] KenPom and Cleaning the Glass files are single snapshots that leak results (CLA-085). Not re-measured. Any feature from them is `ASOF_UNKNOWN` and is barred from calibrator fits |
| L11 | Count a leg once | [M] Dabble: 1,425 slip-leg rows are 1,089 unique legs. Kalshi: YES and NO of one market sit in different cells and are mirror images, so their alerts are one piece of evidence (section 5.3) |

Rows that fail L1, L2, L3, L6 or L7 are excluded from every window and counted in the daily output. Rows with L4, L5, L8 or L10 flags stay in the reliability tables but cannot be used to fit a shift. The backtest below applies L1 and a date-level embargo (training dates strictly before the test date). It could not apply L6 at timestamp resolution because the tracked panel extract has no grade timestamp; this is a stated limitation.

## 5. Walk-forward backtest

### 5.1 Full-sample reliability by source (tracked panel, p at least 0.70) [M]

| Source | Sport | Legs | Dates | Hit | Mean p | Gap | SE | Brier |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| ask | NBA | 11,221 | 17 | 84.26% | 84.82% | -0.56 pp | 0.42 | 0.1274 |
| ask | NCAAB | 10,266 | 19 | 87.53% | 88.42% | -0.89 pp | 0.32 | 0.1034 |
| ask | NHL | 1,691 | 14 | 85.57% | 84.72% | +0.85 pp | 1.14 | 0.1198 |
| mid | NBA | 11,049 | 17 | 84.42% | 84.18% | +0.24 pp | 0.43 | 0.1263 |
| mid | NCAAB | 10,119 | 19 | 87.75% | 87.59% | +0.16 pp | 0.33 | 0.1019 |
| mid | NHL | 1,661 | 14 | 85.61% | 84.15% | +1.46 pp | 1.20 | 0.1193 |
| model | NBA | 11,247 | 17 | 84.24% | 84.37% | -0.14 pp | 0.42 | 0.1274 |
| model | NCAAB | 11,248 | 19 | 84.37% | 86.16% | -1.79 pp | 0.44 | 0.1269 |
| model | NHL | 1,739 | 14 | 84.65% | 85.13% | -0.48 pp | 1.16 | 0.1243 |

Gap by band, pp (SE):

| Sport | Band | Ask legs | Ask | Mid | Model legs | Model |
|---|---|---:|---:|---:|---:|---:|
| NBA | 0.70-0.80 | 3,124 | +0.73 (0.71) | +0.88 (0.74) | 3,468 | +0.70 (0.72) |
| NBA | 0.80-0.85 | 2,044 | -2.01 (1.31) | -1.43 (1.01) | 2,152 | -1.87 (1.12) |
| NBA | 0.85-0.90 | 2,422 | -0.50 (0.66) | +1.12 (0.64) | 2,482 | +0.50 (0.66) |
| NBA | 0.90-0.95 | 2,412 | -0.51 (0.52) | -0.08 (0.53) | 2,295 | -0.26 (0.52) |
| NBA | 0.95+ | 1,219 | -1.63 (0.66) | +0.04 (0.61) | 850 | -0.73 (0.72) |
| NCAAB | 0.70-0.80 | 1,798 | +0.70 (1.06) | +1.50 (0.66) | 3,478 | -1.01 (0.84) |
| NCAAB | 0.80-0.85 | 1,241 | -1.20 (0.88) | -0.53 (1.03) | 1,894 | +0.10 (0.76) |
| NCAAB | 0.85-0.90 | 1,823 | -1.54 (0.73) | -0.38 (0.61) | 1,253 | -2.35 (0.84) |
| NCAAB | 0.90-0.95 | 2,557 | -1.04 (0.58) | -0.36 (0.48) | 2,426 | -2.74 (0.50) |
| NCAAB | 0.95+ | 2,847 | -1.20 (0.46) | +0.53 (0.48) | 2,197 | -3.29 (0.46) |
| NHL | 0.70-0.80 | 410 | -0.44 (2.42) | -0.15 (2.74) | 418 | -2.93 (2.58) |
| NHL | 0.80-0.85 | 329 | +5.61 (2.07) | +6.80 (1.90) | 325 | +3.27 (2.44) |
| NHL | 0.85-0.90 | 436 | -0.13 (2.36) | +0.01 (1.97) | 454 | +0.11 (2.13) |
| NHL | 0.90-0.95 | 443 | +0.02 (1.25) | +0.19 (1.44) | 512 | -1.28 (0.91) |
| NHL | 0.95+ | 73 | -2.49 (2.35) | -0.92 (6.14) | 30 | -2.30 (5.38) |

The mid is within two standard errors of calibrated in NBA and NCAAB in every band above 0.85 (largest: NBA 0.85-0.90 at +1.12 pp, SE 0.64). The ask runs 0.5 to 1.6 pp high above 0.85 in both sports. These agree with CLA-097 and CLA-103.

### 5.2 Do alerts predict the next day? [M]

Rule under test: at least 100 training legs, at least 4 training dates, |gap| at least 2 pp, date-clustered |z| at least 2. Finest cells (sport, market, side, band), expanding window, 15 test dates. "Forward gap" is the pooled next-day gap of the cells in that state; its SE is clustered on test date.

| Source | State on the test morning | Cell-days | Test legs | Trailing gap | Forward gap (SE) | Brier raw | Brier after shift |
|---|---|---:|---:|---:|---:|---:|---:|
| model | overconfident | 84 | 3,324 | -4.67 pp | **-3.83 pp (0.58)** | 0.1173 | 0.1158 |
| model | underconfident | 39 | 1,248 | +5.92 pp | **+3.77 pp (2.02)** | 0.1356 | 0.1340 |
| model | none | 788 | 14,558 | -0.66 pp | -0.68 pp (0.41) | 0.1354 | 0.1353 |
| ask | overconfident | 50 | 1,071 | -4.87 pp | -1.64 pp (1.18) | 0.1304 | 0.1302 |
| ask | underconfident | 23 | 429 | +4.95 pp | -0.68 pp (2.09) | 0.1472 | 0.1482 |
| ask | none | 921 | 17,630 | -0.70 pp | -0.36 pp (0.26) | 0.1270 | 0.1271 |
| mid | overconfident | 13 | 289 | -4.76 pp | +0.61 pp (0.96) | 0.1341 | 0.1348 |
| mid | underconfident | 37 | 689 | +5.50 pp | +1.45 pp (1.61) | 0.1203 | 0.1202 |
| mid | none | 927 | 18,152 | +0.01 pp | +0.45 pp (0.27) | 0.1278 | 0.1280 |

Alert rates and direction accuracy (leg-weighted share of alerted legs whose next-day gap had the alert's sign):

| Source | Alerted cell-days / all | Alerted cells per day (max) | Direction right |
|---|---:|---:|---:|
| model | 123 / 911 = 13.5% | 8.2 (10) | 79.6% |
| ask | 73 / 994 = 7.3% | 4.9 (8) | 58.9% |
| mid | 50 / 977 = 5.1% | 3.3 (6) | 52.2% |

Reading: on the model, 82% of the trailing overconfidence carried into the next day. On the mid, alerts are noise at about the nominal two-sided rate. The ask sits between, consistent with a small structural overstatement (about half the spread) that a cell-level alert only sometimes isolates.

**Which model cells alerted** (expanding window; first alert date; pooled over alert days):

| Cell | Alert days / test days | State | First alert | Legs | Trailing gap | Forward gap | Forward gap after shift |
|---|---:|---|---|---:|---:|---:|---:|
| NCAAB total YES 0.70-0.80 | 12 / 14 | over | Dec 10 | 609 | -6.46 | -6.17 | -1.35 |
| NCAAB total YES 0.80-0.85 | 10 / 14 | over | Dec 9 | 231 | -5.07 | -1.01 | +2.17 |
| NCAAB total YES 0.85-0.90 | 13 / 14 | over | Dec 9 | 422 | -5.53 | -5.99 | -2.53 |
| NCAAB total YES 0.90-0.95 | 13 / 14 | over | Dec 9 | 541 | -4.62 | -4.51 | -1.33 |
| NCAAB total YES 0.95+ | 12 / 14 | over | Dec 10 | 313 | -6.79 | -4.50 | -3.02 |
| NCAAB total NO 0.70-0.80 | 14 / 14 | under | Dec 8 | 638 | +7.18 | +5.21 | -0.19 |
| NCAAB total NO 0.80-0.85 | 13 / 13 | under | Dec 8 | 325 | +5.41 | +6.04 | +2.69 |
| NCAAB total NO 0.85-0.90 | 5 / 12 | under | Dec 8 | 179 | +4.00 | +1.41 | -1.05 |
| NCAAB total NO 0.90-0.95 | 5 / 13 | under | Dec 8 | 68 | +2.65 | -2.79 | -4.34 |
| NCAAB spread NO 0.95+ | 10 / 14 | over | Dec 10 | 818 | -2.54 | -2.88 | -0.93 |
| NCAAB spread NO 0.90-0.95 | 2 / 14 | over | Dec 22 | 114 | -2.52 | -0.67 | +1.30 |
| NHL points NO 0.90-0.95 | 4 / 9 | over | Dec 8 | 164 | -2.58 | -1.43 | -0.06 |
| NBA (five cells) | 10 cell-days | mixed | Dec 11 on | 150 | | wrong sign on 4 of 5 cells | |

The tracker would have flagged NCAAB totals on Dec 8 and Dec 9, the first and second test dates. That matches when the team found it by hand: `rules.json` blocked NCAAB game-total Overs at 0.75+ on Dec 9 from Dec 8 results. The YES and NO total cells are mirror images of one model bias (the model's total sits too high), so they are one finding, not nine.

### 5.3 Windows, levels and thresholds [M]

Model source, forward gap in flagged-overconfident cells:

| Level | Window | Cell-days | Legs | Trailing | Forward (SE) |
|---|---|---:|---:|---:|---:|
| L2 | 7 days | 69 | 2,670 | -5.11 | -3.41 (0.60) |
| L2 | 14 days | 78 | 3,153 | -4.88 | -4.31 (0.57) |
| L2 | expanding | 84 | 3,324 | -4.67 | -3.83 (0.58) |
| L1 | expanding | 26 | 3,562 | -4.58 | -3.43 (0.77) |
| L0 (sport) | expanding | 1 | 520 | -2.05 | -0.27 |
| L0 (sport) | 14 days | 4 | 2,254 | -2.50 | -1.13 (0.81) |

Sport-level tracking nearly misses the problem: the YES-side overconfidence and NO-side underconfidence cancel in the sport mean. Alerts must be raised at `L1` or `L2`. The 14-day and expanding windows are equivalent on a 22-day sample; the 7-day window alerts less and no better.

Threshold grid, model source, expanding window (cell-days, legs, forward gap for overconfident / underconfident; direction right), with the mid's alert count at the same thresholds as the false-alarm benchmark:

| n min | Gap min | z min | Over: cell-days, legs, forward | Under: cell-days, legs, forward | Direction right | Mid alerts (direction right) |
|---:|---:|---:|---|---|---:|---|
| 50 | 2 pp | 2.0 | 93, 3,426, -3.73 | 46, 1,418, +3.01 | 77.5% | 78 (56.6%) |
| 100 | 1 pp | 2.0 | 87, 3,459, -3.75 | 39, 1,248, +3.77 | 79.0% | 55 (50.4%) |
| 100 | 2 pp | 1.5 | 115, 4,251, -3.57 | 65, 1,827, +2.53 | 73.4% | 88 (53.1%) |
| **100** | **2 pp** | **2.0** | 84, 3,324, -3.83 | 39, 1,248, +3.77 | 79.6% | 50 (52.2%) |
| 100 | 2 pp | 2.5 | 61, 2,304, -4.08 | 36, 1,159, +4.24 | 80.6% | 27 (56.6%) |
| 100 | 2 pp | 3.0 | 42, 1,612, -4.60 | 25, 726, +3.76 | 78.6% | 14 (61.6%) |
| 100 | 3 pp | 2.0 | 71, 2,510, -4.26 | 34, 1,180, +4.15 | 79.1% | 42 (47.5%) |
| 200 | 2 pp | 2.0 | 74, 3,127, -3.96 | 34, 1,124, +4.12 | 81.1% | 19 (50.4%) |
| 200 | 3 pp | 2.5 | 52, 1,903, -4.20 | 29, 1,015, +4.91 | 82.3% | 10 (49.3%) |

Direction accuracy is flat (77% to 82%) across the grid, so thresholds mainly trade alert volume against benchmark false alarms. Lowering z to 1.5 costs accuracy. The chosen row keeps the most true alerts at a benchmark rate near 5%.

**Waiting for a repeat does not help.** Model alerts on their first day were right on 88.0% of 853 legs (forward 3.95 pp in the alert's direction), on the second consecutive day 63.5% of 405 legs, on the third day or later 79.5% of 3,314 legs. No confirmation delay is specified.

### 5.4 Recalibration recommendations, tested [M]

Paired Brier difference against the raw source, date-clustered SE, expanding window, finest cells.

**Prices (do not refit):**

| Source | Policy | Test legs | Brier raw | Difference (SE) |
|---|---|---:|---:|---:|
| ask | shift only when alerted | 19,130 | 0.12764 | +0.000013 (0.000045) |
| ask | shift always | 19,130 | 0.12764 | +0.000148 (0.000090) |
| mid | shift only when alerted | 19,130 | 0.12760 | +0.000005 (0.000048) |
| mid | shift always | 19,130 | 0.12760 | +0.000179 (0.000098) |

**Model (raw Brier 0.13223 on 19,130 test legs):**

| Policy | Scope | Difference vs raw model (SE) |
|---|---|---:|
| Shift when alerted | all test legs | -0.000351 (0.000162) |
| Shift when alerted | the 4,572 alerted legs | -0.001470 (0.000542) |
| Mid when alerted | all test legs | -0.001196 (0.000462) |
| Mid when alerted | the 4,572 alerted legs | -0.005006 (0.001561) |
| min(shifted model, mid) when alerted | all test legs | -0.000997 (0.000443) |
| Mid only when flagged overconfident | all test legs | -0.000899 (0.000473) |
| min(model, mid) always | all test legs | -0.003526 (0.000695) |
| Mid always | all test legs | -0.004633 (0.000852) |
| Mid instead of model | the 14,558 unalerted legs | -0.004516 (0.000963) |
| Shift | the 14,558 unalerted legs | -0.000013 (0.000076) |

Forward gap by predictor inside alerted model cells:

| State | Legs | Hit | Raw model | Shifted model | Mid | min(shifted, mid) | min(raw, mid) |
|---|---:|---:|---:|---:|---:|---:|---:|
| overconfident | 3,324 | 85.59% | -3.83 pp | -0.93 pp | +1.31 pp | +2.89 pp | +1.84 pp |
| underconfident | 1,248 | 83.89% | +3.77 pp | -0.35 pp | -0.13 pp | +2.42 pp | +5.08 pp |
| none | 14,558 | 82.80% | -0.68 pp | -0.45 pp | +0.35 pp | +1.53 pp | +1.34 pp |

Brier inside flagged-overconfident cells: raw 0.1173, shifted 0.1158, mid 0.1121, min(shifted, mid) 0.1129.

Conclusions used in section 6:

- The shift removes about three quarters of the forward bias in flagged-overconfident cells (-3.83 to -0.93 pp) but only about 28% of the Brier distance to the mid. Bias is the smaller part of the model's deficit.
- The mid beats the model by almost the same margin in cells that never alerted (-0.0045) as in alerted cells (-0.0050). **A calibration alert is not needed to prefer the mid, and the absence of an alert is not evidence that the model is good.** Hence the DOMINATED state.
- For a floor, min(model, mid) is conservative everywhere (legs hit 1.3 to 5.1 pp above it).

By sport, the alerted legs were NCAAB 4,258 (overconfident 3,048: raw -4.20, shifted -1.20, mid +1.31), NHL 164 (raw -1.43, shifted -0.06) and NBA 150 (wrong-signed). Unalerted NCAAB legs still ran -2.15 pp on the model against -0.24 pp on the mid (Brier 0.1415 against 0.1250). NCAAB is banned on Kalshi tickets by the pre-bet audit ([P] `zero_ncaab_on_kalshi`), so most of the measured alert value sits on a segment we do not currently place. On the segments we do place, this sample shows the tracker working as a guard, not yet as a source of corrections.

### 5.5 Date-clustered z against a plain binomial z [M, binomial variance approximated]

| Panel, source | Both rules fire | Only clustered | Only binomial |
|---|---|---|---|
| Tracked, model | 105 cell-days, 4,107 legs, 82.2% right | 18, 465 legs, 57.4% | 19, 731 legs, 81.7% |
| Tracked, mid | 23, 468 legs, 63.9% | 27, 510 legs, 41.4% | 11, 228 legs, 38.2% |
| Tracked, ask | 46, 900 legs, 61.2% | 27, 600 legs, 55.5% | 18, 470 legs, 55.3% |
| Dabble, model, league level | 1, 14 legs, 0% | 0 | 16, 186 legs, 33.9% |

Alerts that only one of the two tests supports are close to a coin flip, except binomial-only alerts on the tracked model. Requiring both keeps 90% of the model's alerted legs (4,107 of 4,572), halves the benchmark alert rate on the mid (2.4% of cell-days instead of 5.1%), and blocks all 16 false alarms on the Dabble model. **The production rule requires both.** The golden values and section 5.2 use the clustered rule alone; the prototype exposes the stricter rule behind `REQUIRE_BOTH_Z`.

### 5.6 Placed legs and the protected contract [M]

Placed-leg alerts on the ask (46 dates, 7,288 test legs): 23 flagged-underconfident cell-days (498 legs) had a trailing gap of +3.89 pp and then ran -1.37 pp (SE 1.14). The sign flipped, as CLA-103 warned: placed NBA YES legs beat the ask in November (alerts Nov 11 to Nov 22) and ran under it in December. Refitting when alerted worsened Brier by 0.000064 (SE 0.000040). **No shift is ever fit on placed legs.** The placed universe is tracked only to report selection drift against the candidate universe.

Placed-leg reliability, ask at least 0.70:

| Sport | Contract | Side | Legs | Dates | Hit | Ask | Gap (SE) |
|---|---|---|---:|---:|---:|---:|---:|
| NBA | PROT | YES | 532 | 6 | 83.27% | 88.30% | -5.03 pp (0.64) |
| NBA | STD | YES | 1,786 | 35 | 86.90% | 86.61% | +0.29 pp (0.86) |
| NBA | STD | NO | 2,194 | 23 | 89.43% | 88.92% | +0.51 pp (0.70) |
| NHL | STD | NO | 1,171 | 20 | 86.42% | 86.16% | +0.26 pp (1.18) |
| NFL | STD | NO | 514 | 9 | 83.85% | 86.12% | -2.27 pp (1.71) |
| NFL | STD | YES | 164 | 16 | 82.93% | 82.03% | +0.90 pp (4.89) |
| NFL | PROT | YES | 46 | 3 | 63.04% | 84.92% | -21.9 pp (12.3) |
| NCAAB | STD | YES | 317 | 13 | 81.07% | 85.35% | -4.28 pp (3.69) |
| NCAAB | STD | NO | 322 | 10 | 86.96% | 88.27% | -1.32 pp (2.16) |

The tracker raises an overconfident alert on NBA PROT YES on Dec 23 and Dec 25 (230 test legs, trailing -5.1 pp, forward -5.0 pp). The matched-date contrast shows why that alert must not be read as a verdict on protection:

| Set | Legs | Dates | Hit | Ask | Gap (SE) |
|---|---:|---:|---:|---:|---:|
| NBA PROT YES | 532 | 6 | 83.27% | 88.30% | -5.03 pp (0.64) |
| NBA STD YES, the same 6 dates | 210 | 6 | 82.38% | 86.38% | -4.00 pp (2.47) |
| NBA STD YES, other December dates | 570 | 10 | 87.54% | 87.64% | -0.10 pp (1.04) |

Standard YES props were nearly as weak on the dates protected legs were placed, and 446 of the 532 protected legs come from two dates (Dec 21 and Dec 23). The shortfall is a date effect on NBA YES props, not a protection effect. The tracker therefore reports `matched_contrast` for every PROT cell, and its recommendation for a flagged PROT YES cell is a lower probability for the cell and a player switch at the cap. Protection stays on.

### 5.7 Dabble [M]

| Source | League | Legs | Dates | Hit | Mean p | Gap (SE) | Brier |
|---|---|---:|---:|---:|---:|---:|---:|
| model | NBA | 416 | 28 | 63.46% | 65.43% | -1.97 pp (3.19) | 0.2245 |
| no-vig | NBA | 236 | 20 | 68.22% | 64.57% | +3.65 pp (3.28) | 0.2044 |
| slip estimate | NBA | 215 | 18 | 68.37% | 65.78% | +2.59 pp (3.83) | 0.2040 |
| model | NHL | 297 | 23 | 62.96% | 67.33% | -4.37 pp (4.31) | 0.2434 |
| no-vig | NHL | 329 | 24 | 71.12% | 69.78% | +1.35 pp (2.40) | 0.1914 |
| slip estimate | NHL | 272 | 22 | 72.06% | 72.18% | -0.12 pp (2.68) | 0.1865 |
| model | NFL | 40 | 2 | 67.50% | 73.10% | -5.60 pp (7.21) | 0.2165 |

On the 409 legs that carry both, the model's Brier is 0.2173 and the no-vig's 0.2128. The model's gap by chronological block: -7.76 pp (SE 4.81) through Nov 6, -4.63 (4.55) through Nov 27, -1.81 (3.45) through Dec 11, +7.59 (2.66) after. It drifts, and no block is large enough to pin it down.

Walk-forward at league level (rule: 60 legs, 4 dates, 3 pp, |z| 2): the no-vig raised 0 alerts in 44 league-days (565 test legs, forward gap +2.31 pp, SE 2.15); the slip estimate 0 in 40 (487 legs, +1.07 pp, SE 2.44); the model 1 (14 legs, wrong sign). Shifts applied always made each source worse (model +0.0012, no-vig +0.0003, slip estimate +0.0007 Brier). The 16 binomial-only alerts on the model had a trailing gap of -10.4 pp and a forward gap of -2.6 pp.

Dabble verdict: report league-level and league-by-side reliability daily; mark every finer cell `INSUFFICIENT`; fit nothing. At the current rate of graded unique legs it takes roughly 300 legs in a cell to confirm an 8 to 9 pp drift (section 3.4).

## 6. Rules

### 6.1 Alert states

| State | Condition (computed each morning on the 14-day and expanding windows; the worse state wins) |
|---|---|
| `INSUFFICIENT` | n below 100 (Dabble 60) or fewer than 4 dates |
| `OVERCONFIDENT` | gap at most -2 pp (Dabble -3 pp), date-clustered z at most -2 **and** binomial z at most -2 |
| `UNDERCONFIDENT` | gap at least +2 pp (Dabble +3 pp), both z at least +2 |
| `DOMINATED` | source is a model, the reference exists on at least 300 legs and 6 dates, and `d_brier_ref / se_d` is at least 2 (the model's Brier is worse) [S: rule specified from 5.4; its thresholds were not walked forward] |
| `OK` | none of the above |

Severity for the two calibration states: S1 otherwise; S2 when |z| is at least 2.5 and |gap| at least 3 pp; S3 when |z| is at least 3 and |gap| at least 5 pp.

Levels: alerts are raised at `L1` and `L2`. `L0` is a dashboard row only (5.3). Mirror cells (YES and NO of the same market family and sport) are reported as one finding.

### 6.2 Tracker health (the tracker audits itself)

- `sign_agreement_15d` per source. Expected from this backtest: model about 80%, mid about 50%.
- Benchmark alert rate: share of mid cell-days in an alert state. Expected about 2.4% under the both-z rule.
- If the model's agreement falls below 60% over 15 test dates, or the mid's alert rate exceeds 8%, every recommendation is downgraded to `HOLD` and the daily note says so.

### 6.3 Recommendations

| Source class | State | Recommendation | Basis |
|---|---|---|---|
| price | any alert | `INFO_PRICE_DRIFT_NO_REFIT` | 5.2, 5.4: no persistence, refits hurt |
| price (ask) | always | Use the mid as the probability; the ask is a cost | 5.1; [P] CLA-097, CLA-103 |
| model | `OVERCONFIDENT` | `FALLBACK_TO_MID` in that cell: `p_use = min(shifted model, mid)`. With no two-sided quote: `SHADOW_SHIFT_AND_EXCLUDE_FROM_FLOOR` (apply the shrunk shift in shadow and keep the cell out of floors of 0.80 and above) | 5.4 |
| model | `UNDERCONFIDENT` | `HOLD_NO_UPGRADE`: keep `min(model, mid)`; never raise a probability above the mid on the strength of an alert | 5.4: the mid already captures it; SE 2.0 pp |
| model | `DOMINATED` | `USE_REFERENCE`: the model may veto (lower) but not lift the reference | 5.4 |
| model, price-anchored (NBA `cal_p`) | any | `NOT_INDEPENDENT`: report, do not act | L8 |
| any, placed universe | any | `SELECTION_DRIFT_REPORT_ONLY` | 5.6 |
| Dabble, any cell below league level | any | `INSUFFICIENT_REPORT_ONLY` | 5.7 |
| PROT YES cell | `OVERCONFIDENT` | Lower `p_use` for the cell; at an exposure cap switch player; protection stays on; show `matched_contrast` | 5.6 |

No recommendation changes a stake. Where the note quotes exposure, it is the sum in dollars of open ticket stakes with at least one leg in the cell.

### 6.4 Alert sheet as of the morning of Dec 26 (all settled tracked legs through Dec 25, both-z rule) [M]

| Source | Cell | Legs | Dates | Hit | Mean p | Gap | z (clustered / binomial) | Shrunk shift (logit) | Recommendation |
|---|---|---:|---:|---:|---:|---:|---|---:|---|
| model | NCAAB total YES 0.70-0.80 | 1,025 | 19 | 69.17% | 75.45% | -6.28 | -4.4 / -4.7 | -0.264 | fall back to mid |
| model | NCAAB total YES 0.80-0.85 | 541 | 19 | 77.63% | 81.96% | -4.33 | -2.5 / -2.6 | -0.197 | fall back to mid |
| model | NCAAB total YES 0.85-0.90 | 659 | 19 | 81.79% | 87.98% | -6.19 | -4.2 / -4.9 | -0.375 | fall back to mid |
| model | NCAAB total YES 0.90-0.95 | 882 | 19 | 88.10% | 92.50% | -4.40 | -4.1 / -5.0 | -0.416 | fall back to mid |
| model | NCAAB total YES 0.95+ | 430 | 19 | 93.26% | 98.75% | -5.49 | -4.1 / -10.3 | -1.024 | fall back to mid |
| model | NCAAB spread NO 0.90-0.95 | 895 | 19 | 88.72% | 91.02% | -2.30 | -2.3 / -2.4 | -0.208 | fall back to mid |
| model | NCAAB spread NO 0.95+ | 1,442 | 19 | 94.45% | 97.26% | -2.81 | -3.9 / -6.5 | -0.645 | fall back to mid |
| model | NCAAB total NO 0.70-0.80 | 950 | 19 | 81.37% | 75.50% | +5.87 | +3.3 / +4.2 | +0.289 | hold, no upgrade |
| model | NCAAB total NO 0.80-0.85 | 485 | 18 | 87.63% | 81.96% | +5.67 | +3.9 / +3.2 | +0.314 | hold, no upgrade |
| ask | NBA assists YES 0.90-0.95 | 157 | 16 | 87.26% | 91.83% | -4.57 | -2.6 / -2.1 | -0.218 | information only |
| ask | NBA points YES 0.70-0.80 | 428 | 17 | 70.79% | 75.03% | -4.24 | -3.0 / -2.0 | -0.147 | information only |
| ask | NBA threes NO 0.80-0.85 | 351 | 17 | 77.78% | 82.10% | -4.32 | -3.3 / -2.1 | -0.173 | information only |
| ask | NBA rebounds NO 0.70-0.80 | 499 | 17 | 78.96% | 74.86% | +4.09 | +2.2 / +2.1 | +0.166 | information only |
| ask | NCAAB total YES 0.85-0.90 | 561 | 18 | 83.42% | 87.01% | -3.59 | -2.6 / -2.5 | -0.212 | information only |
| ask | NCAAB total YES 0.95+ | 395 | 18 | 93.92% | 96.46% | -2.53 | -2.2 / -2.7 | -0.378 | information only |
| ask | NHL points NO 0.80-0.85 | 325 | 14 | 87.69% | 82.24% | +5.45 | +2.7 / +2.6 | +0.267 | information only |
| mid | NBA rebounds NO 0.70-0.80 | 541 | 17 | 78.74% | 74.95% | +3.80 | +2.1 / +2.0 | +0.157 | information only |
| mid | NHL points NO 0.80-0.85 | 355 | 14 | 89.30% | 82.55% | +6.74 | +3.6 / +3.3 | +0.363 | information only |

Eighteen of the 251 source-cells that had test legs. Nine are the one NCAAB model bias. The price alerts are listed because the tracker must show them, and section 5.2 says how little weight they carry: for the ask, flagged cells were right 59% to 61% of the time. NFL, NCAAF and MLB have no tracked candidate legs in this panel and report `INSUFFICIENT`.

## 7. Daily job

Schedule: 06:00 PT, after overnight grading; rerun on demand before a wave. Read-only on its inputs. Output is one JSONL file and one short note.

```
as_of_ts   = now
rows       = load_snapshots()                      # section 3.1 rows; JSONL only
rows       = [r for r in rows if norm_sport(r.sport) in CORE_SPORTS]      # count the rest
for r in rows: r.leak_flags = leak_checks_leg(r)   # L1-L7
fit_rows   = [r for r in rows if no hard flag (L1, L2, L3, L6, L7)]
train      = [r for r in fit_rows if r.event_date < as_of_date and r.label_available_ts <= as_of_ts]
for venue, universe, source in configured sources:
    for level in (L0, L1, L2):
        for cell, legs in group(train, cell_key(level, source)):
            for window in (7, 14, 28, expanding):
                st    = window_stat(legs in window)          # n, K, gap, se_date, se_binom, z, z_binom
                ref   = paired_brier_vs_reference(legs in window)
                state = alert_state(st, ref, RULES[venue])   # section 6.1
                shift = fit_shift(legs in window) if source is a model and no soft flag else 0
                emit shadow row (section 8) with recommend(source, universe, state, has_reference)
for feature in registered model features:
    emit residual_slope_z(feature)                 # L9; |z| >= 3 raises FEATURE_POST_TIMESTAMP
health = sign_agreement_15d(yesterday's shadow rows joined to today's new labels)   # section 6.2
write research/calibration/tracker/<date>_cells.jsonl and <date>_alerts.md
```

Prototype: `CLA-116_scripts/cla116_calibration_tracker_proto.py` implements `window_stat`, `fit_shift`, `alert_state`, `severity`, `recommend`, `leak_checks_leg`, `residual_slope_z`, `daily_cells`, a `--replay` walk-forward and a `--selftest`. It was not executed in this session. Acceptance: `--selftest` prints `selftest ok`, and `--replay CLA-116_scripts/panel_trk.jsonl` reproduces the nine golden rows in the README (for example model, overconfident: 84 cell-days, 3,324 legs, forward gap -0.0383, Brier 0.1173 raw and 0.1158 shifted). The `DOMINATED` state and the health monitor are specified here and not yet in the prototype.

## 8. Shadow-output schema (`cla116_calibration_shadow/1`)

One JSON object per (as-of date, venue, universe, source, level, cell, window):

| Field | Type | Meaning |
|---|---|---|
| `schema`, `as_of_date`, `as_of_ts`, `generated_at` | string | Identity and timing |
| `venue`, `universe`, `source`, `source_class` | string | Section 3 |
| `level`, `cell`, `sport`, `leg_type`, `contract`, `side`, `band` | string | Cell key and its parts |
| `window_days` | int | 7, 14, 28 or 999 (expanding) |
| `n`, `dates`, `games` | int | Sample |
| `hit`, `mean_p`, `gap` | float | Reliability |
| `se_date_clustered`, `se_binom`, `z`, `z_binom`, `design_effect` | float | Uncertainty |
| `brier`, `brier_ref`, `d_brier_ref`, `se_d_brier_ref`, `n_ref` | float, int | Accuracy against the reference |
| `state`, `severity` | string | Section 6.1 |
| `shift_logit_shrunk` | float | Shadow only; never applied by this job |
| `recommendation` | string | Section 6.3 |
| `mirror_cell`, `matched_contrast` | string, object | Mirror-side cell id; for PROT cells the STD gap on the same dates |
| `leak_excluded{}` | object | Count of rows excluded per leak rule in this cell and window |
| `soft_flags[]` | array | `ASOF_GRANULARITY_DATE_ONLY`, `STALE_INJURY`, `NOT_INDEPENDENT`, `ASOF_UNKNOWN` |
| `open_stake_usd` | float | Dollars of open ticket stakes with a leg in this cell (null in backtests) |
| `health{}` | object | `sign_agreement_15d`, `benchmark_alert_rate` for the source |
| `on_cap_action`, `protected_picks` | string | Constants `switch_player`, `keep_enabled` |
| `shadow_only` | bool | `true` until section 9 passes |

The daily note lists, in order: tracker health, leak counts, new alerts, cleared alerts, standing alerts with days in state, and the mirror-collapsed findings. A second file, `<date>_leg_shadow.jsonl`, holds per-leg rows for today's candidates: `leg_uid`, each source's probability, the cell state per source, `p_use_shadow = min(shifted model, mid)` where the model cell is flagged and `min(model, mid)` otherwise, and `leak_flags[]`.

## 9. Promotion criteria

All judged on forward slate dates after the shadow job starts, never on the dates used here.

**Stage 1, advisory (alerts shown as warnings in the pre-bet audit; no probability changes).** All of:
1. At least 20 forward slate dates and at least 1,500 alerted model legs.
2. Flagged-overconfident model cells: pooled forward gap at most -2.0 pp with the date-clustered 95% upper bound below 0; direction right on at least 70% of alerted legs.
3. Benchmark: mid alert rate at most 8% of cell-days and its direction accuracy between 40% and 60%.
4. Zero rows with a hard leak flag inside any window; L6 enforced from recorded grade timestamps.
5. The prototype reproduces the golden values and the shadow file validates against the schema on every one of those dates.

**Stage 2, enforced (`p_use_shadow` feeds floors and the leg sidecar).** Stage 1 plus:
6. At least 40 forward slate dates.
7. "Mid when alerted" beats the raw model on alerted legs with the paired date-clustered upper bound below 0 (backtest value -0.0050, SE 0.0016), separately in at least two sports that we place on Kalshi. NCAAB alone does not qualify while it is banned on Kalshi tickets.
8. Per sport: a cell becomes actionable only with at least 300 legs and 8 dates. NFL, NCAAF and MLB stay advisory until they reach that.
9. Sign-off by Blaine.

**Never promoted on this evidence:** any refit of the ask, the mid or the Dabble no-vig; any shift fit on placed legs; any Dabble cell below league level; any upgrade of a probability above the mid; any change to protection or to the 16-leg slip size.

**Kill switch.** Revert to shadow if, over the trailing 15 test dates, model direction accuracy falls below 60%, or the gated policy's Brier is worse than raw by more than one standard error, or a hard leak flag appears in a fitted window.

## 10. Implementation tickets

| Id | Change | Where | Size |
|---|---|---|---|
| T1 | Write immutable snapshot rows with `t_pred`, bid, `tip_ts_at_quote`, forecast file name and `forecast_built_ts` at every wave and tracker log | new writer beside the forward tracker; no change to placement code | small |
| T2 | Record `label_available_ts` when a grade is written (Kalshi `leg_grades`, Dabble ledger) | grading scripts | small |
| T3 | Nightly `calibration_tracker` job from the prototype; outputs under `research/calibration/tracker/` | new script | medium |
| T4 | Forecast builder writes `history_max_game_end_utc` so L4 can pass | NBA and NHL forecast builders | small |
| T5 | Daily extension of the Dabble unique-leg table (CLA-088 layout) so the Dabble module has a ledger | Dabble grading | small |
| T6 | Fix the provenance loader's column aliases for cell-pool files so those legs carry a probability and an ask ([P] CLA-099 ticket K1) | `scripts/leg_provenance_check.py` | small |
| T7 | Add `DOMINATED` and the health monitor to the prototype; walk the `DOMINATED` thresholds forward | prototype | small |

None of these was applied.

## 11. Limitations

- **Short history.** 20 slate dates in one month for the tracked panel; 15 test dates. A date-clustered error on 15 clusters is itself noisy; a z of 2 there is nearer 93% than 95% two-sided.
- **One sport carries the result.** 93% of alerted model legs are NCAAB lines. The NBA model cannot be evaluated independently (price-anchored), NHL has one market, and NFL, NCAAF and MLB have no tracked candidate legs here. The claim "model alerts persist" is established for NCAAB and weakly for NHL.
- **Date-level embargo.** Training used slate dates strictly before the test date. Grade timestamps were not available on the tracked extract, so L6 was not enforced at timestamp resolution. A game finishing after midnight PT would be attributed to its slate date.
- **Complement legs.** YES and NO cells of one market are dependent; cell-day counts overstate independent evidence. Date clustering absorbs it in the errors but not in the counts.
- **Many cells, no formal error-rate control.** The mid's alert rate is the empirical guard (5.1%, or 2.4% under the both-z rule).
- **Binomial comparison is approximate.** Section 5.5 used the test-day mean probability in the binomial variance.
- **Mid availability.** The mid needs a two-sided quote within a 5-cent spread; placed-leg records and Dabble have none (the Dabble no-vig is the stand-in).
- **Prototype not run.** The Python was written by hand against the jq logic and has never been executed.
- **Placed panel composition changes** (waves, floors, manual tickets), so its drift is not a model property.

## 12. Files

- This report: `research/claude_architect/reports/cla-116_rolling_calibration_and_leakage_tracker_for_kalshi_and_dabbl.md`
- `research/claude_architect/reports/CLA-116_scripts/README.md`: programs, layouts, golden values
- `.../CLA-116_scripts/cla116_calibration_tracker_proto.py`: prototype (not executed)
- `.../CLA-116_scripts/panel_trk.jsonl`: tracked panel with lead-time and post-tip flag
- `.../CLA-116_scripts/wf_cells_trk_L2.jsonl`, `wf_cells_trk_L1.jsonl`, `wf_cells_plc.jsonl`, `wf_cells_dab.jsonl`: walk-forward cell-days
- Inputs reused: `CLA-090_scripts/legs_fl.jsonl`, `CLA-103_scripts/panel_plc.jsonl`, `CLA-088_scripts/legs_u.jsonl`, `CLA-099_scripts/prov_all_rows.jsonl`, `CLA-057_scripts/dataset_a_dedup.jsonl`, `data/predictions/nba_2026-12-*.json`, `research/leg_provenance/rules.json`, `research/calibration/2026-12-26.md`
