# CLA-099: Leg probability coverage fix

Claude Architect, Worker 5. Dec 26, 2026 PT. Research, spec and prototype only. No production code, live database, daemon, bet, RFQ or git state was touched.

Scope: NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Every number below was computed in this session with inline `jq` on JSON/JSONL files (Python and DuckDB are refused in this runner). Extracts and the prototype output are in `research/claude_architect/reports/CLA-099_scripts/`.

## 0. Verdict

**Most UNMODELED labels are a plumbing fault, not a missing model. Fixing the plumbing gives every pre-game leg a probability, but that probability is no better than the Kalshi price, and no live estimator beats the in-game ask yet.**

1. **Root cause of the bulk.** 2,696 `NO_MODEL_P` rows appear in 16 of the 61 Kalshi provenance files that had candidates. 2,189 of them (81%) come from `research/slate_planner/<date>_cell_pools.csv`. That file stores its probability in a column named `calibrated_p` and its price in `ask`. The checker's CSV loader reads `model_p`, `model_p_cal` and `kalshi_ask` (`scripts/leg_provenance_check.py:344-354`), so both the probability and the ask arrive as null. The legs are modeled; the label is wrong.
2. **Recovery works.** For Dec 17 to 25, 793 of 881 unique `NO_MODEL_P` Kalshi legs (90%) have a `calibrated_p` in the cell-pool file, and 1,109 of 1,409 (79%) for Dec 9 to 25 had a tracker `cal_p` logged before the wave ran. On Dec 26, 365 of 438.
3. **The recovered numbers are honest but not better than the price.** Cell-pool p on 778 graded legs (28 games): hit 77.3%, p 75.2%, Brier 0.1754 against 0.1669 for the ask (difference +0.0085 ± 0.0017). These legs all sit at p 0.70 to 0.80, below the 0.80 floor.
4. **Calibration maps per sport and leg type.** Walk-forward on 15,552 legs (543 games): a per-cell map of the ask does not improve Brier (0.0000 ± 0.0001) but removes the ask's overstatement above 0.80 in NBA and NCAAB (1 to 2 pp). The NCAAB model `cal_p` is worse than the ask in every NCAAB cell (+0.006 to +0.016 Brier). Nothing beats the price.
5. **Live legs.** A pre-game pmf attached to a leg whose game has started is wrong: on the Dec 26 evening wave, 12 legs from a game in progress had a pre-game model p of 0.741 against an ask of 0.958. The live estimators specified here are well calibrated at checkpoints (NBA legs rated 97%+ hit 98.9%; NCAAB margin legs 99.6%), but the NBA one loses to the in-game ask (+0.0048 ± 0.0024 Brier, 20 games). No live cell passes any promotion bar today.
6. **Recommendation.** Ship the structured sidecar in shadow, fix the loader aliases, gate on a conservative `p_floor`, rank on a market-anchored `p_best`, and keep live legs labeled as not modeled until the criteria in §5 pass. Three owner decisions are listed in §7.

Confidence: high on the root cause (read from code and reproduced by join). Moderate on the calibration tables (10 to 12 test days). Low on the live results (20 games of in-game quotes, all from Dec 11 to 14).

## 1. What UNMODELED is made of

### 1.1 Counts

Source: all 86 output files in `research/leg_provenance/2026-12-*.json` (extract `prov_all_rows.jsonl`, 28,933 candidate rows, 13,179 unique legs).

| Measure (Kalshi files with candidates) | Value |
|---|---:|
| Files | 61 |
| Candidate rows | 28,301 |
| Allowed rows | 6,544 |
| Files with zero allowed | 22 |
| `NO_MODEL_P` rows | 2,696 (in 16 files) |
| Unique `NO_MODEL_P` legs | 1,847 |
| `NO_CAL_USE` rows | 11,585 |
| `RAW_P_CAL_NOT_CALIBRATED` rows | 5,537 |
| `GAME_STARTED_OR_IMMINENT` rows | 2,026 |
| `LIVE_INGAME_NO_LIVE_P` rows | 0 |
| Rows carrying the `NO_TIP_TS` warning | 16,035 |

`NO_MODEL_P` share in recent pool waves:

| Wave | Candidates | `NO_MODEL_P` | Share |
|---|---:|---:|---:|
| Dec 23 kalshi_w3 | 1,458 | 573 | 39% |
| Dec 25 kalshi_w1 | 371 | 151 | 41% |
| Dec 25 kalshi_w2 | 284 | 110 | 39% |
| Dec 26 kalshi_w1 | 1,003 | 365 | 36% |
| Dec 26 kalshi_w3 (GB-148 live pool) | 73 | 73 | 100% |

By sport (rows): NBA 1,807, NHL 516, NCAAB 356, NFL 16, NCAAF 1. Dabble adds 13 rows (no-vig-only legs).

### 1.2 Where the rows come from

| Source file family | Rows | What is wrong |
|---|---:|---|
| `slate_planner/<date>_cell_pools.csv` | 2,189 | Probability is in `calibrated_p`, price in `ask`; neither is read |
| `live_snipe/dec11_gb/fw_pool_mf.json` | 314 | `model_source=market_fallback` (NHL goals and assists, NCAAB totals, team totals): no model ran |
| `live_snipe/dec16_nostlblk/*.json` | 118 | NBA steals, blocks, stocks: no model family exists |
| `/workspace/gb148_live_250/cands.json` | 73 | Live pool with ask only: 42 NBA `*PROT` props, 15 NFL `*PROT` props, 10 NHL totals NO, 6 other totals |
| Other | 2 | Placed-ticket file |

Three further defects sit behind the first row:

- **The ask is lost too.** The loader sets `r['ask'] = r.get('kalshi_ask')` (line 352), which overwrites the cell pool's own `ask` column with null. 1,133 of the 1,409 unique legs before Dec 26 have a null ask in the provenance output, so no price-based fallback is possible downstream either.
- **No leg is ever recognised as live.** `LIVE_INGAME_NO_LIVE_P` fired on 0 rows. A leg is live only if the pool says so (`model_source == 'live_ingame'`, a `LIVE_` game prefix or `live_state_reason`; lines 260-261). The GB-148 pool carries none of these and no tip time, so its in-progress legs were labeled plain `NO_MODEL_P`.
- **The existing sidecar is stale.** `data/leg_prob_sidecar.jsonl` has 174,015 rows; its latest snapshot rows are dated Dec 13 (ticket rows Dec 11) and the file was last written Dec 15. It has no stat, line, phase, calibration or source-tier field, and 815 rows are `ticket_missing` with no probability.

### 1.3 Probabilities in free-text notes: what I found

The brief says some props carry their model p only in notes. In the JSON pools I could read, I did not find a case where the number itself lives only in a note:

- Slate-planner `notes` say "model_p from fresh nba forecast file (not the older quote-log model_p); ask from latest quote-log snapshot". That is a source description; the number is in `calibrated_p`.
- Dabble slip legs carry structured `model_p`. Their free text holds the projection time ("data/predictions/nhl_2026-12-26.json pmf (generated 7:33 PM PT Dec 25)"), which the checker does not parse, so `projection` is null on those legs.
- One slip (`2026-12-17_dabble_nbaalt_1419.json`) has notes such as "+13.9 pt model edge". That is a gap in percentage points, not a probability. A loose parser would read it as one.

The GB-148 pool file is outside the directory this runner may read, so I could not check its notes. The parser in §4.3 is therefore specified and guarded, but it has no real positive example to be tested on.

## 2. Evidence: recovering a probability for unmodeled legs

All joins use `leg_key = ticker|side`. Grading comes from the CLA-090 tracker panel (`legs_fl.jsonl`, Dec 3 to 25). Standard errors are game-clustered. Brier differences are p minus ask, so positive means the ask is better.

### 2.1 Cell-pool `calibrated_p` (root-cause check, read from the CSV)

The prototype is JSON-only as the brief requires. This one check reads the CSV column that the JSON output dropped, because it is the cause.

| Slate | Unique `NO_MODEL_P` legs | With `calibrated_p` | Graded | Games | Hit | Mean p | Mean ask | Brier p | Brier ask |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Dec 17 | 147 | 147 | 145 | 11 | 0.710 | 0.753 | 0.761 | 0.2043 | 0.1911 |
| Dec 23 | 573 | 573 | 561 | 15 | 0.781 | 0.751 | 0.782 | 0.1717 | 0.1651 |
| Dec 25 | 161 | 73 | 72 | 2 | 0.833 | 0.750 | 0.784 | 0.1463 | 0.1326 |
| Dec 26 | 438 | 365 | not final | | | | | | |
| Dec 17 to 25 | 881 | 793 | 778 | 28 | 0.773 | 0.752 | 0.778 | 0.1754 | 0.1669 |

On Dec 25 only 73 of 161 legs are still in the cell-pool file; the file is rewritten during the day, so legs from the earlier waves are probably gone from it (not traced).

Pooled: Brier difference +0.0085 ± 0.0017. Calibration gap (hit minus p) +2.1 ± 1.7 pp for the recovered p and −0.5 ± 1.5 pp for the ask. Every recovered value lies between 0.7001 and 0.7998: these are the 70% and 75% grid-cell legs that the 0.80 leg pool leaves out. NBA is 744 of the 778 graded legs.

### 2.2 Tracker `cal_p` as of the wave

For each leg I took the tracker's last `cal_p` logged before the provenance file's `generated_at`, else the first one if that was earlier than the wave. Nothing later than the wave is used.

| Sport | Unique legs | Tracker row | As-of p | Games | Hit | Mean p | Mean ask | Brier p | Brier ask | Difference |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA | 986 | 830 | 824 | 23 | 0.774 | 0.781 | 0.783 | 0.1670 | 0.1667 | +0.0002 ± 0.0002 |
| NCAAB | 231 | 201 | 197 | 60 | 0.746 | 0.759 | 0.779 | 0.1932 | 0.1874 | +0.0058 ± 0.0085 |
| NHL | 192 | 88 | 88 | 24 | 0.727 | 0.734 | 0.719 | 0.1983 | 0.1987 | −0.0004 ± 0.0023 |
| All | 1,409 | 1,119 | 1,109 | 107 | 0.766 | 0.773 | 0.777 | 0.1741 | 0.1729 | +0.0012 ± 0.0015 |

Reading: a structured join gives 79 to 90% of these legs a probability that was computed before the wave. Its calibration is within 1 to 2 pp. It does not beat the price. NHL coverage is the weak spot (88 of 192): the tracker does not log NHL goals or assists.

## 3. Evidence: calibration maps and live estimators

### 3.1 Calibration map per sport and leg type (pre-game)

Panel: `legs_fl.jsonl`, last pre-tip quote and last pre-tip `cal_p`. Map: q = sigmoid(a + b·logit(p)), ridge 20 toward (0, 1), refit before each test day on strictly earlier days, first seven days of each cell are training only. Test days: NBA Dec 11 to 25 (10 days), NCAAB Dec 10 to 23 (12), NHL Dec 10 to 21 (7). Output: `cal_wf_preds.jsonl`.

| Cell | n | Games | Hit | Ask | `cal_p` | Mapped ask | Brier ask | Brier `cal_p` | Brier mapped ask | `cal_p` − ask | Mapped ask − ask |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| NBA points | 2,039 | 71 | 0.810 | 0.827 | 0.824 | 0.820 | 0.1458 | 0.1454 | 0.1457 | −0.0004 ± 0.0003 | −0.0001 ± 0.0002 |
| NBA rebounds | 2,183 | 71 | 0.843 | 0.839 | 0.836 | 0.836 | 0.1266 | 0.1264 | 0.1266 | −0.0002 ± 0.0002 | 0.0000 ± 0.0001 |
| NBA assists | 1,495 | 71 | 0.848 | 0.846 | 0.842 | 0.834 | 0.1215 | 0.1217 | 0.1217 | +0.0002 ± 0.0002 | +0.0002 ± 0.0003 |
| NBA threes | 2,009 | 71 | 0.830 | 0.837 | 0.834 | 0.831 | 0.1350 | 0.1350 | 0.1350 | 0.0000 ± 0.0002 | +0.0001 ± 0.0001 |
| NHL points | 872 | 45 | 0.853 | 0.829 | 0.839 | 0.817 | 0.1184 | 0.1178 | 0.1191 | −0.0006 ± 0.0007 | +0.0007 ± 0.0004 |
| NCAAB moneyline | 220 | 220 | 0.800 | 0.798 | 0.826 | 0.791 | 0.1319 | 0.1478 | 0.1323 | +0.0159 ± 0.0067 | +0.0004 ± 0.0007 |
| NCAAB spread | 3,239 | 398 | 0.845 | 0.854 | 0.864 | 0.847 | 0.1087 | 0.1240 | 0.1088 | +0.0153 ± 0.0033 | 0.0000 ± 0.0002 |
| NCAAB total | 3,495 | 384 | 0.825 | 0.829 | 0.850 | 0.820 | 0.1345 | 0.1407 | 0.1342 | +0.0062 ± 0.0033 | −0.0003 ± 0.0003 |
| All | 15,552 | 543 | 0.834 | 0.837 | 0.844 | 0.830 | 0.1274 | 0.1321 | 0.1274 | +0.0047 ± 0.0011 | 0.0000 ± 0.0001 |
| All, ask ≥ 0.80 | 10,756 | 522 | 0.889 | 0.899 | 0.885 | 0.890 | 0.0955 | 0.0977 | 0.0954 | +0.0022 ± 0.0005 | −0.0001 ± 0.0001 |

Calibration gap by ask band (hit minus p, pp):

| Sport | Band | n | Games | Raw ask | Mapped ask | `cal_p` |
|---|---|---:|---:|---:|---:|---:|
| NBA | 0.80 to 0.85 | 1,333 | 71 | −1.9 ± 1.1 | −1.2 ± 1.1 | −1.5 ± 1.1 |
| NBA | 0.85 to 0.90 | 1,547 | 71 | −1.2 ± 0.9 | −0.3 ± 0.9 | −0.8 ± 0.9 |
| NBA | 0.90 to 0.95 | 1,574 | 71 | −0.6 ± 0.8 | +0.2 ± 0.8 | −0.2 ± 0.8 |
| NBA | 0.95+ | 815 | 71 | −1.4 ± 0.8 | −0.7 ± 0.8 | −0.8 ± 0.7 |
| NCAAB | 0.80 to 0.85 | 698 | 346 | −2.3 ± 1.5 | −1.0 ± 1.5 | −2.8 ± 1.5 |
| NCAAB | 0.85 to 0.90 | 1,009 | 366 | −1.6 ± 1.2 | −0.2 ± 1.2 | +0.2 ± 1.3 |
| NCAAB | 0.90 to 0.95 | 1,450 | 365 | −1.2 ± 0.9 | +0.2 ± 0.9 | +2.1 ± 0.9 |
| NCAAB | 0.95+ | 1,730 | 368 | −0.9 ± 0.6 | −0.2 ± 0.6 | +3.1 ± 0.6 |
| NCAAB | below 0.70 | 1,088 | 363 | +2.2 ± 2.2 | +1.6 ± 2.2 | −15.7 ± 2.3 |
| NHL | 0.80 to 0.85 | 156 | 43 | +6.3 ± 3.2 | +7.5 ± 3.2 | +5.0 ± 3.2 |
| NHL | 0.85 to 0.90 | 205 | 45 | +2.2 ± 2.2 | +3.1 ± 2.2 | +1.3 ± 2.2 |
| NHL | 0.90 to 0.95 | 202 | 44 | +2.6 ± 1.8 | +3.4 ± 1.8 | +2.3 ± 1.9 |

What this supports:

- **NBA props.** The raw ask overstates by 0.6 to 1.9 pp in every band above 0.80. The mapped ask closes that to within ±1.2 pp. The model `cal_p` is indistinguishable from the ask. A separate study found it never sits more than 7 pp from the Kalshi mid, so it is not independent evidence.
- **NCAAB.** The mapped ask is calibrated to within ±1 pp above 0.80. The model `cal_p` must not be used as the leg probability: it is 15.7 pp too high on legs priced below 0.70 and loses to the ask in all three cells.
- **NHL points.** Legs hit above the ask in this window and the map moved the wrong way. Seven test days and 45 games: keep the identity map and do not treat the excess as edge.
- The ask's overstatement matches CLA-097's finding that the ask overstates by about half the spread while the mid is calibrated. I did not rerun that; the maps here take the ask as input.

Map coefficients at the last fold (fit through the day before the last test day):

| Cell | Ask map (a, b) | `cal_p` map (a, b) | Training legs |
|---|---|---|---:|
| NBA points | −0.032, 0.964 | −0.078, 1.015 | 2,933 |
| NBA rebounds | 0.184, 0.882 | 0.130, 0.934 | 3,180 |
| NBA assists | 0.185, 0.845 | 0.136, 0.897 | 2,178 |
| NBA threes | 0.064, 0.925 | 0.039, 0.954 | 2,962 |
| NHL points | −0.033, 1.034 | −0.113, 1.037 | 1,820 |
| NCAAB moneyline | −0.084, 1.048 | −0.070, 0.882 | 379 |
| NCAAB spread | 0.024, 0.930 | 0.269, 0.753 | 5,278 |
| NCAAB total | 0.195, 0.829 | 0.440, 0.646 | 6,044 |

NFL, NCAAF and MLB have no graded leg panel in the tracker, so no map can be fit for them here.

### 3.2 Live game-line estimator from score, clock and pre-game line

Model `live_line_v1`. At a state with fraction f of regulation remaining, current home margin m, current total t, pre-game home margin μ (minus the home spread) and pre-game total L:

- deviation so far: dev = m − μ(1 − f), devT = t − L(1 − f)
- remaining margin ~ Normal(b0 + b1·μ·f + b2·dev, sd)
- remaining total ~ Normal(c0 + c1·L·f + c2·devT, sdT)
- P(margin > k) = 1 − Φ((k − m − mean) / sd); totals likewise. Probabilities are clipped to [0.001, 0.999].

Parameters are fit by least squares per checkpoint on games before Dec 1 and tested on December games (one chronological split). The baseline uses the state only: zero drift for margin, pace extrapolation t·f/(1 − f) for totals. Test legs are a fixed rung grid per checkpoint (margin: pre-game line −15 to +15 in steps of 5; total: −20 to +20 in steps of 10), so legs within a game are dependent and all errors are game-clustered.

**NBA** (train 210 games Oct 20 to Nov 30; test 134 December games; sources: quarter line scores and the ESPN summary's closing spread and total, which are labeled DraftKings and have not been audited against a book).

| Checkpoint | f | Margin (b0, b1, b2) | sd | Total (c0, c1, c2) | sdT |
|---|---:|---|---:|---|---:|
| End Q1 | 0.75 | −0.43, 1.144, −0.281 | 13.00 | 26.68, 0.845, −0.074 | 16.41 |
| Half | 0.50 | 0.40, 0.913, −0.131 | 10.57 | 25.77, 0.772, −0.056 | 14.18 |
| End Q3 | 0.25 | −0.46, 0.717, −0.139 | 7.78 | 1.43, 0.960, 0.073 | 10.05 |

Continuous form used between checkpoints (pooled, no intercept, variance proportional to f): remaining margin mean 0.990·μ·f − 0.396·dev·f with sd 15.25·√f; remaining total mean 0.997·L·f + 0.009·devT·f with sd 19.79·√f.

| Market | Rung legs | Games | Brier state-only | Brier anchored | Difference | Legs rated 90%+: n, mean p, hit | Legs rated 97%+: n, mean p, hit |
|---|---:|---:|---:|---:|---:|---|---|
| Margin | 2,814 | 134 | 0.1398 | 0.1415 | +0.0017 ± 0.0036 | 957, 0.962, 0.962 | 456, 0.990, 0.989 |
| Total | 2,010 | 134 | 0.1473 | 0.1220 | −0.0253 ± 0.0053 | 733, 0.963, 0.974 | 362, 0.991, 0.997 |

The pre-game line adds nothing for NBA margins once the score is known. It adds a lot for totals.

**NCAAB** (train 1,295 November games; test 930 December games; sources: CLA-061 play-by-play marks and DraftKings closes).

| Checkpoint | f | Margin (b0, b1, b2) | sd | Total (c0, c1, c2) | sdT |
|---|---:|---|---:|---|---:|
| Half | 0.50 | −0.47, 0.937, −0.191 | 8.87 | 15.15, 0.863, 0.122 | 12.52 |
| 10:00 left | 0.25 | −0.17, 0.834, −0.116 | 6.57 | 19.03, 0.627, 0.039 | 9.92 |
| 5:00 left | 0.125 | −0.11, 0.582, −0.057 | 4.85 | 16.52, 0.333, −0.007 | 8.66 |
| 2:00 left | 0.05 | 0.08, 0.266, −0.029 | 3.33 | 13.25, −0.287, −0.009 | 7.79 |

| Market | Rung legs | Games | Brier state-only | Brier anchored | Difference | Legs rated 90%+: n, mean p, hit | Legs rated 97%+: n, mean p, hit |
|---|---:|---:|---:|---:|---:|---|---|
| Margin | 26,040 | 930 | 0.0962 | 0.0841 | −0.0121 ± 0.0012 | 15,897, 0.981, 0.981 | 11,835, 0.995, 0.996 |
| Total | 18,600 | 930 | 0.1044 | 0.0880 | −0.0164 ± 0.0017 | 10,275, 0.976, 0.979 | 7,051, 0.993, 0.988 |

NCAAB totals are overconfident late: legs rated 97%+ at 5:00 and 2:00 left hit 98.8% against a mean p of 99.4% (2,042 and 2,314 legs). Late fouling and overtime (117 of 2,225 games) give a right tail a Normal does not have. The spec caps NCAAB total probabilities at 0.985 inside the last 10 minutes.

**Against the in-game Kalshi ask** (the only readable in-game quotes: NBA spread and total ladders, Dec 11 to 14, 20 games; first observation of each leg with ask 0.80 to 0.99, quarters 2 to 4; continuous form with the pre-December parameters).

| Slice | Legs | Games | Hit | Ask | Model | Brier ask | Brier model | Model − ask | 50/50 blend − ask |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 1,144 | 20 | 0.888 | 0.893 | 0.875 | 0.0945 | 0.0994 | +0.0048 ± 0.0024 | +0.0014 ± 0.0010 |
| Spread | 601 | 20 | 0.880 | 0.893 | 0.891 | 0.0985 | 0.0989 | +0.0004 ± 0.0021 | −0.0001 ± 0.0010 |
| Total | 543 | 20 | 0.897 | 0.894 | 0.858 | 0.0902 | 0.0999 | +0.0098 ± 0.0041 | +0.0030 ± 0.0016 |
| Q4 only | 155 | 16 | 0.923 | 0.886 | 0.883 | 0.0678 | 0.0933 | +0.0256 ± 0.0131 | +0.0080 ± 0.0046 |
| Model at least 8 pp below ask | 92 | 18 | 0.946 | 0.861 | 0.721 | 0.0617 | 0.1207 | +0.0590 ± 0.0228 | |
| Model at least 3 pp above ask | 129 | 18 | 0.868 | 0.847 | 0.913 | 0.1101 | 0.1107 | +0.0005 ± 0.0057 | |

The model ties the ask on spreads and loses on totals. Where it sits far below the ask, the legs hit above the ask: the disagreement is model error, not a warning. This repeats the CLA-075 result. For context, CLA-075's NHL totals model scores −0.0046 ± 0.0061 against the ask on 191 legs (24 games): a tie.

### 3.3 Live player-prop estimator

Model `live_prop_v1`. For stat X with pre-game expectation M, current count s and fraction f of regulation remaining:

- remaining mean E = max(0.05, a·M·f + b·(s − M(1 − f)))
- remaining count ~ negative binomial with mean E and variance φ·E (Poisson if φ ≤ 1.02)
- P(final ≥ k) = P(remaining ≥ k − s)

Test: `CLA-033_scripts/pq_2026_27.jsonl` (per-player per-quarter counts). M is the player's own mean over earlier games this season (at least 8), which stands in for the pre-game projection. Rows require the player to have a recorded stat before the checkpoint. Train before Dec 1 (1,366 to 1,395 player-games per cell), test on 134 December games (2,311 player-games). Rungs: 2, 5, 8, 12 more points; 1, 2, 3, 5 more rebounds or assists.

| Cell | a | b | φ | Rung legs | Brier pace-only | Brier anchored | Difference | p ≥ 0.80: n, mean p, hit | p ≥ 0.90: n, mean p, hit |
|---|---:|---:|---:|---:|---:|---:|---:|---|---|
| Points, half | 1.002 | 0.129 | 4.00 | 9,244 | 0.2833 | 0.1507 | −0.1326 ± 0.0031 | 1,396, 0.902, 0.922 | 720, 0.950, 0.953 |
| Rebounds, half | 0.910 | 0.125 | 1.75 | 9,244 | 0.2553 | 0.1631 | −0.0922 ± 0.0028 | 1,012, 0.887, 0.902 | 416, 0.940, 0.942 |
| Assists, half | 0.920 | 0.100 | 1.56 | 9,244 | 0.1946 | 0.1291 | −0.0656 ± 0.0024 | 442, 0.876, 0.914 | 144, 0.931, 0.938 |
| Points, end Q3 | 0.910 | 0.063 | 5.40 | 9,480 | 0.1512 | 0.1276 | −0.0236 ± 0.0012 | 49, 0.835, 0.816 | 3 legs |
| Rebounds, end Q3 | 0.825 | 0.047 | 2.37 | 9,480 | 0.1512 | 0.1385 | −0.0128 ± 0.0011 | 24, 0.817, 0.917 | none |
| Assists, end Q3 | 0.809 | 0.024 | 2.05 | 9,480 | 0.1060 | 0.0948 | −0.0112 ± 0.0009 | none | none |
| All | | | | 56,172 | 0.1896 | 0.1338 | −0.0558 ± 0.0011 | 2,923, 0.891, 0.912 | 1,283, 0.944, 0.948 |

Legs rated 95%+ (523): mean p 0.974, hit 0.969. Across all rungs the model under-predicts by 3.7 pp (mean p 0.262, hit 0.299), which is conservative for YES legs.

Limits: the points column is parsed from play text and matches the box score on about 90% of player-games (rebounds and assists 99%+). No in-game prop quotes are readable, so this estimator has **not** been compared with the ask. It uses no minutes, foul or blowout input.

### 3.4 Prototype on the Dec 26 evening wave (JSON only)

Input: `research/leg_provenance/2026-12-26_kalshi_w3.json` (73 legs, all `NO_MODEL_P`) joined to `data/predictions/nba_2026-12-26.json`. Output: `sidecar_proto_2026-12-26_kalshi_w3.jsonl`.

| Tier assigned | Legs | Mean ask | What supplied the number |
|---|---:|---:|---|
| T1 structured model | 37 | 0.911 | Production pmf (`nba-p0-cv-selected`), tail sum at the ticker's threshold |
| T3 market, mapped | 1 | 0.920 | §3.1 map on the ask |
| T4 market, haircut | 35 | 0.925 | Ask minus 0.02 (NFL props 15, NHL totals 10, NBA totals 4, NBA PRA 4, NCAAF and NFL totals 2) |
| T5 none | 0 | | |

- Coverage goes from 0 of 73 to 73 of 73 with a number and a source tier.
- All 57 prop legs are YES on `*PROT` series. The `*PROT` ticker maps to its base series for the model and the calibration cell.
- The T1 legs split by game. Tip 7:30 PM PT (pre-game at the 6:08 PM wave): 25 legs, ask 0.888, model 0.832, 7 legs disagree by 7 pp or more. Tip 5:00 PM PT (**in progress** at the wave): 12 legs, ask 0.958, pre-game model 0.741, 9 disagree. The prototype file shows this failure on purpose; under the spec those 12 rows get `phase=live` and the pre-game pmf is rejected.
- The forecast file was generated at 6:15 PM PT, seven minutes after the wave. Rows carry `FORECAST_NEWER_THAN_WAVE`. This is a coverage demonstration, not a backtest: these games were not final when I wrote this.

## 4. Design

### 4.1 Sidecar row (`leg_prob_sidecar/2`, shadow output)

One row per (leg, computation). Append-only JSONL at `data/leg_prob_sidecar_v2/<PT date>.jsonl`.

```json
{
  "schema": "leg_prob_sidecar/2",
  "leg_key": "KXNBAPTSPROT-26DEC26MEMLAC-MEMCCOWARD23-10|yes",
  "venue": "kalshi", "sport": "nba",
  "series": "KXNBAPTSPROT", "base_series": "KXNBAPTS", "protected": true,
  "cell": "nba|player_points", "player": "Cedric Coward", "stat": "points",
  "threshold": 10, "side": "yes", "game_id": "401910194",
  "tip_utc": "2026-12-27T03:30:00Z", "computed_at": "2026-12-27T02:08:55Z",
  "phase": "pregame",
  "quote": {"ask": 0.95, "bid": null, "mid": null, "ts": "...", "age_s": null, "source": "pool"},
  "p_model": 0.905, "p_model_tier": "T1_STRUCTURED",
  "p_model_source": {"file": "data/predictions/nba_2026-12-26.json", "model_version": "nba-p0-cv-selected",
                     "generated": "...", "injury_status": "Not listed", "projected_minutes": 30.0},
  "p_notes": null, "p_notes_raw": null,
  "p_live": null, "live_rule_id": null,
  "live_state": null,
  "p_market_cal": 0.943, "market_map": {"cell": "nba|player_points", "a": -0.032, "b": 0.964, "release": "2026-12-24"},
  "p_best": 0.943, "p_best_tier": "T3_MARKET_MAPPED",
  "p_floor": 0.905,
  "status": "SHADOW", "certified": false,
  "flags": ["NOT_CERTIFIED"],
  "inputs_sha": "..."
}
```

The ask, model p and mapped market p in this example are the real values of that leg in the prototype file; the pool gave no bid, so bid, mid and quote age are null here. With a bid present, `p_market_cal` takes the mid as input once a mid-based map is released.

Rules for the two numbers consumers use:

- `p_best` is the best-calibrated estimate: the mapped market price when a two-sided quote under 30 minutes old exists; otherwise the calibrated model; otherwise null.
- `p_floor` is the minimum of the valid sources (`p_model` after its cell map, `p_market_cal`, and `p_live` for live legs). Floors and tiers gate on `p_floor`. Ranking uses `p_best`. Quote EV is recorded but never ranks ahead of either.
- A source is valid only if its timestamp is earlier than `computed_at` and its phase matches the leg's phase.

### 4.2 Resolution ladder

| Tier | Source | Valid when | Counts as modeled |
|---|---|---|---|
| T1 structured | Registered model file or pool column (`model_p`, `calibrated_p`, pmf tail) with model version and generated time | Pre-game only; projection under 36 h old; player not Out | Yes |
| T2 notes | Number parsed from free text (§4.3) | Only when T1 is absent; flag `P_FROM_NOTES` | No (shadow) |
| T3 market, mapped | Cell map of the quote, from a released map | Quote under 30 min old, spread at most 5c | No: labeled market-anchored |
| T4 market, haircut | Mid minus max(0.02, half the spread) | Cells with no graded panel (NFL, NCAAF, MLB, totals, PRA, steals, blocks) | No |
| L1 live state | `live_line_v1` or `live_prop_v1` | `phase=live`; feed age at most 60 s; no score mismatch | Only per §5 |
| T5 none | | | No: stays UNMODELED with an explicit reason |

Phase: `pregame` if `computed_at` is at least 8 minutes before tip, `imminent` inside 8 minutes, `live` after tip until final. A leg with no tip time takes its phase from the state tape by game id; if neither exists the row is flagged `NO_TIP_TS` and treated as `live` (fail closed). A pre-game model on a live leg sets `PREGAME_P_ON_LIVE_LEG` and is not used.

Prototype resolver (written for this report; **not executed**, Python is refused in this runner):

```python
import math, re

def logit(p): p = min(max(p, 0.01), 0.99); return math.log(p / (1 - p))
def sigmoid(x): return 1 / (1 + math.exp(-x))

COL_ALIASES = {"model_p": ["model_p", "model_prob", "p_model"],
               "p_cal":   ["p_cal", "cal_p", "model_p_cal", "calibrated_p"],
               "ask":     ["side_ask", "ask", "kalshi_ask", "ask_at_place"]}

def first(row, names):
    return next((float(row[n]) for n in names if row.get(n) not in (None, "")), None)

def phase(tip_ts, now_ts):
    if tip_ts is None: return "live"                 # fail closed
    if now_ts < tip_ts - 480: return "pregame"
    return "imminent" if now_ts < tip_ts else "live"

def pmf_tail(pmf, k, side):
    p_yes = sum(pmf[k:]) if len(pmf) > 1 else None   # single-point pmf = Out / no forecast
    return None if p_yes is None else (p_yes if side == "yes" else 1 - p_yes)

def market_p(quote, cell_map):
    if not quote or quote.get("ask") is None: return None, "T5_NONE"
    if cell_map:                                     # released map for this cell
        return sigmoid(cell_map["a"] + cell_map["b"] * logit(quote["ask"])), "T3_MARKET_MAPPED"
    mid = quote["mid"] if quote.get("bid") is not None else quote["ask"]
    half = (quote["ask"] - quote["bid"]) / 2 if quote.get("bid") is not None else 0.0
    return max(0.01, mid - max(0.02, half)), "T4_MARKET_HAIRCUT"

def resolve(leg, forecast, maps, live_state, now_ts):
    ph = phase(leg.get("tip_ts"), now_ts)
    flags, p_model, tier = [], None, None
    if forecast and forecast["generated_ts"] < now_ts:
        p = pmf_tail(forecast["pmf"], leg["threshold"], leg["side"])
        if p is not None and ph == "pregame": p_model, tier = p, "T1_STRUCTURED"
        elif p is not None: flags.append("PREGAME_P_ON_LIVE_LEG")
    if p_model is None and ph == "pregame":
        p_model = first(leg, COL_ALIASES["p_cal"]) or first(leg, COL_ALIASES["model_p"])
        tier = "T1_STRUCTURED" if p_model is not None else None
    p_notes = parse_note_p(leg.get("notes") or leg.get("note") or "") if p_model is None else None
    if p_notes is not None: flags.append("P_FROM_NOTES")
    p_mkt, mkt_tier = market_p(leg.get("quote"), maps.get(leg["cell"]))
    p_live = live_p(leg, live_state) if ph == "live" and live_state else None
    valid = [p for p in (p_model, p_mkt, p_live) if p is not None]
    p_best = p_mkt if p_mkt is not None else (p_model if p_model is not None else p_live)
    if p_model is not None and p_mkt is not None and abs(p_model - p_mkt) >= 0.07:
        flags.append("MODEL_MARKET_DISAGREE_7PP")
    return {"phase": ph, "p_model": p_model, "p_model_tier": tier, "p_notes": p_notes,
            "p_live": p_live, "p_market_cal": p_mkt, "p_best": p_best,
            "p_best_tier": mkt_tier if p_mkt is not None else (tier or ("L1_LIVE" if p_live else "T5_NONE")),
            "p_floor": min(valid) if valid else None, "flags": flags + ["NOT_CERTIFIED"]}
```

`live_p` dispatches on the cell to the formulas in §3.2 and §3.3.

### 4.3 Notes parser (fallback only)

```python
NOTE_P = re.compile(
    r"(?<![\w.])(?:model[_ ]?p|p[_ ]?model|cal[_ ]?p|p[_ ]?cal|model\s+prob(?:ability)?)\s*[:=~]?\s*"
    r"(?:(0?\.\d{2,4})|(\d{2}(?:\.\d)?)\s*%)", re.I)
REJECT = re.compile(r"\bpt\b|\bpts\b|\bpp\b|edge|gap|ev\b|hold|vig|multiplier|x\b", re.I)

def parse_note_p(text):
    hits = []
    for m in NOTE_P.finditer(text):
        window = text[max(0, m.start() - 12): m.end() + 12]
        if REJECT.search(window): continue
        p = float(m.group(1)) if m.group(1) else float(m.group(2)) / 100
        if 0.05 <= p <= 0.995: hits.append(p)
    return hits[0] if len(set(hits)) == 1 else None   # zero or conflicting values: no recovery
```

Guards: an explicit probability token is required (a bare number or percentage is never taken); a unit or the words edge, gap, EV within 12 characters rejects the hit; conflicting values reject the note. The value is stored as `p_notes` with the raw text, flagged `P_FROM_NOTES`, never treated as calibrated, never above `p_market_cal`, and never used if a T1 value exists. Unit cases to ship with it: "model_p=0.87" gives 0.87; "model prob 87%" gives 0.87; "+13.9 pt model edge" gives none; "p_cal 0.91, model_p 0.84" gives none (two labels disagree, so require the caller to ask for one label). The same pass parses "generated <time> PT <date>" out of `model_src` strings into `projection_ts`.

### 4.4 Live estimators by sport

| Sport | Game lines | Props | State inputs | Status today |
|---|---|---|---|---|
| NBA | `live_line_v1`, §3.2 parameters | `live_prop_v1`, §3.3 parameters | State tape period, clock, score; pre-game close | Fitted; loses to ask on totals; props untested against ask |
| NCAAB | `live_line_v1`, §3.2 parameters, totals capped at 0.985 in the last 10 minutes | none | Scoreboard-only tape | Fitted; no in-game quotes to compare |
| NHL | Poisson remaining goals by lead and minutes (CLA-075 parameters), pre-game total as the mean scale | Poisson on remaining shots or points with the same anchor | Period, clock, score, empty-net flag | Game lines tie the ask on 24 games; props unfitted |
| NFL | Same Normal form with drive-state mean (possession, down, distance, timeouts from the tape) | none (NFL props are off) | `sb_situation` | Unfitted: too few taped games |
| NCAAF | Same as NFL | none | No tape | Unfitted |
| MLB | Remaining runs negative binomial by inning and base-out state | Strikeouts and outs from batters-faced remaining | No tape; off-season | Unfitted |

Every live row also requires: last play age at most 60 s, no scoreboard and play-by-play score mismatch, quote lag at most 120 s, and a cap of 0.985 on any live probability (0.97 in overtime or inside the last 2 minutes). A state that fails a guard yields `p_live = null`, not a guess.

### 4.5 Calibration registry by cell

| Cell | `p_best` source | Map | Model `cal_p` usable in `p_floor` | Basis |
|---|---|---|---|---|
| NBA points, rebounds, assists, threes | T3 | §3.1 coefficients, weekly refit | Yes | Gap within ±1.2 pp after mapping |
| NHL points | T3 | Identity | Yes | Map moved the wrong way on 45 games |
| NCAAB moneyline, spread, total | T3 | §3.1 coefficients | **No** | `cal_p` loses to ask in all three cells |
| NFL props | T4 | None | No (`NFL_PROPS_OFF` stays) | No panel; CoS-028 open |
| NCAAF, MLB, game totals, PRA, steals, blocks | T4 | None | No | No graded panel |
| Dabble (all) | No-vig price as market anchor, T4 form | None | No | Blend not live |

A map is refit weekly on all earlier legs, released as an immutable file, and falls back to identity if its cell has under 1,500 training legs. This slots into the lease and certificate split proposed in CLA-034; nothing here asks for a different registry.

### 4.6 Changes to the checker (tickets, not edits)

| # | Change | Where | Effect on Dec 26 |
|---|---|---|---|
| K1 | Add `calibrated_p` to the p_cal aliases; do not overwrite `ask` when `kalshi_ask` is absent | CSV branch, lines 344-354; `normalize`, line 243 | 365 of 438 legs stop being `NO_MODEL_P`; they become 0.70 to 0.80 legs with a real number |
| K2 | Read `phase` from the sidecar; fire `LIVE_INGAME_NO_LIVE_P` on any leg whose game has started | Lines 260-261, 441-443 | The 12 in-progress legs get the right label |
| K3 | New report-only fields per excluded leg: `p_best`, `p_best_tier`, `p_floor` from the sidecar | Output writer | 73 of 73 evening legs carry a number and its tier |
| K4 | New rule `PREGAME_P_ON_LIVE_LEG` (UNMODELED) | `rules.json` | Stops a pre-game pmf backing a live leg |
| K5 | Alarm when a pool file yields more than 20% `NO_MODEL_P` or any null ask | Wrapper | Would have fired on Dec 9 |
| K6 | Parse `model_src` time into `projection_ts` | `normalize` | Dabble legs get a projection age |

K1 changes labels, not policy: those legs still fail a 0.80 floor on their own number.

### 4.7 Standing rules in the sidecar contract

- Sports outside the six are dropped at ingest with `OUT_OF_SCOPE_SPORT`; no row is written.
- A YES player prop whose series does not end in `PROT` gets `YES_PROP_WITHOUT_PROT` and `p_floor = null`. Protected Picks stays on for every Kalshi parlay; the sidecar never proposes turning it off. (Dec 26 evening pool: 0 of 57 YES props lacked `PROT`.)
- Dabble slips stay at exactly 16 legs. A leg with `p_floor = null` is replaced from the next-best leg, never dropped.
- Each row carries `ladder_group = player|stat` and `rung_rank` (1 = safest). If the safest rung is at its exposure cap, the builder moves to the next player by `p_floor` in the same cell. It does not step to a tighter rung of the same player.
- This brief places nothing. Dollars at risk from this work: $0. Shadow rows carry no stake field.

## 5. Promotion criteria

All tests are forward, on rows written after the protocol is frozen, with game-clustered intervals.

| Stage | Applies to | Pass when | Today |
|---|---|---|---|
| P0 plumbing | Sidecar | 3 consecutive slates with 99%+ of candidate legs holding a non-null `p_best` or an explicit T5 reason; 0 rows whose source is newer than `computed_at`; replay reproduces the file | Not started |
| P1 pre-game cell | `p_floor` may back a floor in that cell | 14+ slate days, 1,500+ legs, 60+ games; gap within ±2 pp in each band from 0.80 up, with the 90% interval inside ±3 pp; Brier minus mid at most +0.001 at the 90% upper bound | NBA props close (bands −1.2 to +0.2 pp on 10 days); NHL and NCAAB not yet |
| P2 live, covered | Live leg may carry `p_live` as a labeled, uncertified number | 30+ games, 150+ first-observation legs; legs rated 90%+ within ±2 pp; Brier minus ask at most +0.003 at the 90% upper bound | NBA all: upper bound +0.0087, fail. NBA spreads: +0.0039, fail. |
| P3 live, modeled | Live leg leaves UNMODELED | The existing rule in `LIVE_LEG_STATUS.md`: Brier and log-loss intervals entirely below zero on 30+ games and 150+ legs | No cell |
| Demotion | Any promoted cell | Trailing 500 legs gap below −3 pp, or two straight weeks with Brier minus mid above +0.002 | |

P2 is a new, weaker status. It does not replace P3 and needs an owner ruling (§7).

## 6. Limitations

- The recovery and calibration panels are tracker legs from Dec 3 to 25: NBA props, NHL points, NCAAB lines. There is no NFL, NCAAF or MLB leg evidence in this report.
- NBA and NHL test windows cover 71 and 45 games. NHL band results are noise-level.
- Live results against the ask rest on 20 NBA games in four days. The rung-grid checkpoint tests measure calibration against outcomes, not against any price.
- The live prop test uses a season-mean proxy for the pre-game projection and a points column with a known 10% parse error.
- The GB-148 pool and every file outside the repository were unreadable; the 73-leg prototype used the provenance JSON, which carries ask and ticker only.
- The Python in §4 was not run. The `jq` programs that produced every table were.
- Line numbers refer to `scripts/leg_provenance_check.py` as read at about 7:25 PM PT Dec 26; other agents edit that file.

## 7. Owner decisions

1. **Approve K1** (read `calibrated_p`, keep `ask`). It removes about 80% of `NO_MODEL_P` rows without admitting any leg to a 0.80 floor.
2. **Choose what backs a floor.** My recommendation: `p_floor`, the minimum of the mapped market price and the model. On this evidence the price is the best single estimate and the model adds nothing measurable in NBA or NHL and subtracts in NCAAB.
3. **Rule on the P2 status for live legs.** Without it, every live leg stays UNMODELED until a model beats a well-calibrated ask, which the evidence says is unlikely soon.

## 8. Files

`research/claude_architect/reports/CLA-099_scripts/`:

| File | Rows | Content |
|---|---:|---|
| `prov_all_rows.jsonl` | 28,933 | Every candidate leg from every provenance file, with status and rules |
| `unmodeled_rows.jsonl` | 2,709 | Legs with an UNMODELED reason, with source file and detail |
| `unmodeled_join.jsonl` | 1,847 | Unique `NO_MODEL_P` Kalshi legs joined to the graded tracker panel |
| `cal_wf_preds.jsonl` | 15,552 | Walk-forward mapped probabilities per leg with fold coefficients |
| `nba_live_base.jsonl` | 344 | NBA quarter scores joined to pre-game spread and total |
| `ncaab_live_base.jsonl` | 2,225 | NCAAB checkpoint scores joined to pre-game spread and total |
| `sidecar_proto_2026-12-26_kalshi_w3.jsonl` | 73 | Prototype sidecar rows for the Dec 26 evening wave |
| `README.md` | | Inputs and how each table was produced |
