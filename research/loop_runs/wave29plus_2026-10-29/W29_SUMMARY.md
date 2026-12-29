# W29 — Kalshi soft-floor pricing audit

Paper only. Broad soft-band rules fail date holdouts; no robust rule established; no `kalshi_underpriced` or `combo_value` change. `combo` and all production code remain unchanged.

Negative-results precheck found related floor calibration and ladder research, but no prior full last-pregame-quote pricing audit. This tests the unselected ladder rather than the selected real stacks.

## Coverage

Cutoff 2026-10-29T07:19:23.238647+00:00. 8464 unique mapped pregame tickers; recovered 30227 snapshot rows with missing event metadata. 0 unique tickers remain unmapped ({} raw rows by league). Public ESPN finals cached in `data/raw/w29_boxes/`; missing NBA finals copied to `data/raw/nba_box/`. Fetch errors: {}. Exclusions: `{'unresolved_nba': 93, 'unresolved_nhl': 70, 'void_nba': 7, 'future_nfl': 255, 'future_nba': 330}`. Unresolved players stay unresolved; explicit nonparticipation is excluded, not counted as a loss.

| Group | Rungs / events | Ask | Mid | Floor model (n) | Hit | Hit − ask (95% event CI, pp) |
|---|---:|---:|---:|---:|---:|---:|
| nba | 5758 / 30 | 44.1% | 39.8% | 39.6% (5014) | 39.7% | -4.4 [-6.6, -2.2] |
| nhl | 1951 / 18 | 18.4% | 16.3% | 24.3% (852) | 17.3% | -1.1 [-3.5, +1.4] |

## Ask calibration

| Group | Rungs / events | Ask | Mid | Floor model (n) | Hit | Hit − ask (95% event CI, pp) |
|---|---:|---:|---:|---:|---:|---:|
| 0.75-0.80 | 266 / 32 | 76.8% | 71.2% | 68.8% (198) | 70.3% | -6.5 [-12.9, -0.4] |
| 0.80-0.85 | 244 / 31 | 81.9% | 75.7% | 74.1% (209) | 84.0% | +2.1 [-2.8, +7.2] |
| 0.85-0.90 | 245 / 30 | 87.0% | 79.8% | 79.9% (226) | 80.4% | -6.6 [-10.9, -2.2] |
| 0.90-0.95 | 232 / 30 | 92.1% | 84.8% | 86.1% (218) | 90.1% | -2.1 [-5.0, +0.7] |
| 0.95-1.00 | 224 / 30 | 96.9% | 81.6% | 87.5% (208) | 90.6% | -6.3 [-11.0, -1.4] |

Buckets are [80,85), [85,90), [90,95), [95,100) cents; the final bucket includes 99¢ and excludes 100¢. Ask is a purchase-price benchmark including spread, not a fair-probability estimate. Mid=(bid+ask)/2; crossed/missing bids are excluded from mid metrics. No fees or combo-fill markup is deducted, so negative excess already fails before those costs. All quotes are included regardless of size, spread or age; a last observed pregame quote need not be fresh or executable.

## Chronological holdouts

| Group | Rungs / events | Ask | Mid | Floor model (n) | Hit | Hit − ask (95% event CI, pp) |
|---|---:|---:|---:|---:|---:|---:|
| 2026-10-21 | 278 / 11 | 81.8% | 75.1% | 76.1% (220) | 81.3% | -0.5 [-6.4, +5.1] |
| 2026-10-22 | 58 / 3 | 80.5% | 76.6% | 74.2% (49) | 72.4% | -8.1 [-23.2, +23.0] |
| 2026-10-23 | 116 / 5 | 82.3% | 69.4% | 71.2% (98) | 72.4% | -9.9 [-21.5, +1.7] |
| 2026-10-28 | 303 / 13 | 81.8% | 77.8% | 74.5% (266) | 78.2% | -3.6 [-10.1, +2.7] |

Oct 21 is exploratory; Oct 22, Oct 23 and Oct 28 are later date evaluations. No rule is refitted using a holdout outcome. The fixed 75–89¢ band does not show consistent underpricing. The apparent 80–84¢ aggregate advantage must also survive each date:

| Group | Rungs / events | Ask | Mid | Floor model (n) | Hit | Hit − ask (95% event CI, pp) |
|---|---:|---:|---:|---:|---:|---:|
| 2026-10-21:80 | 91 / 11 | 81.9% | 76.6% | 75.8% (75) | 86.8% | +4.9 [-2.9, +11.7] |
| 2026-10-22:80 | 20 / 2 | 81.6% | 78.0% | 77.7% (18) | 80.0% | -1.6 [-18.1, +18.6] |
| 2026-10-23:80 | 39 / 5 | 81.9% | 68.2% | 65.4% (34) | 69.2% | -12.7 [-22.1, -4.1] |
| 2026-10-28:80 | 94 / 13 | 81.9% | 77.5% | 75.3% (82) | 88.3% | +6.4 [-0.1, +12.6] |

## Model disagreement (absolute model−ask ≥5 pp)

| Direction | Rungs / events | Model | Ask | Hit | Ask Brier → model Brier | Brier gain (95% event CI) |
|---|---:|---:|---:|---:|---:|---:|
| ask_higher | 2324 / 48 | 36.0% | 48.9% | 45.2% | 0.17644 → 0.18221 | -0.00577 [-0.01489, +0.00280] |
| model_higher | 918 / 45 | 46.9% | 35.3% | 34.3% | 0.17300 → 0.19007 | -0.01707 [-0.02409, -0.00927] |

Positive gain favors the model. When model exceeds ask, pooled accuracy does not validate the claimed edge. Complete per-date disagreement losses and per-market/floor calibration are in `W29_results.json` and `W29_CALIBRATION.md`.

## As-of method and limits

One latest snapshot strictly before scheduled tip per ticker, after repairing event metadata from unique existing links/date-team matches; pregame rows at tip are excluded. Scheduled time is the observable pregame boundary, not a claim about actual first-play time. PT game dates define holdouts. All SQLite opens use `file:...?mode=ro`.

NBA features use only games on dates strictly before the quote date: last-10 minutes × last-25 shrunk per-minute rates, with prior-only running league rates. Shape selection and per-floor correction use `engine/floor_cal` on completed months strictly before the quote month; selected dispersion may then refit counts strictly before quote date. Historical coefficients are the fixed earlier-trained v1 comparator. Final current floor artifact is never loaded. Unsupported rungs use the as-of chosen NB shape without a floor correction; these are extrapolations, not eligible live floors. NHL points uses the existing diagnostic prior-only same-season last-10 mean shrunk toward .5, with as-of shape/correction; native abbreviated names require a unique initial/surname match. No floor model exists for NBA PRA or NHL goals: their model probability stays null. NFL has no final historical game here. Model comparisons use matched subsets only; missing probabilities are never invented.

All uncertainty resamples entire events (4,000 bootstrap draws, seed 29); nested rungs and players in a game stay together. These are descriptive 95% percentile intervals, without multiplicity correction. One-event intervals are degenerate and provide no defensible uncertainty estimate; two-event holdouts are extremely weak. Same-day cross-game shocks and repeated players across dates can further understate uncertainty. Cached backfilled finals reconstruct prior public information; historical ingestion/injury timestamps cannot be fully verified. Missing player grades may cause selection bias. Model means use available modeled subsets; ask/mid/hit columns cover all graded rows, so compare Brier losses only on matched subsets in the JSON. This short recorder window cannot establish systematic market efficiency or inefficiency.

## Validation

`python3 -m pytest -q tests/ -p no:cacheprovider`: **1317 passed, 1 skipped, 49 subtests passed** (58.01 s). Production files untouched. Recorder PID 103032 and `python3 app.py` remain running. No orders/RFQs/authenticated requests, Odds API, database writes, routines, process changes, commits or pushes.

Artifacts: `w29_audit.py` (reproducible public-cache audit), `W29_rungs.json` (all graded contracts), `W29_asof_params.json` (past-only model parameters), `W29_results.json` (full metrics and exclusions), `W29_CALIBRATION.md` (market/floor detail), `W29_pytest.log`.
