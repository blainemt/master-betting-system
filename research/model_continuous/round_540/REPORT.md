# Round 540 report — served NFL alt-rung model_p audit + fresh settled 2026-12-24 PT real-ask slice

**Date:** 2026-12-26 PT
**Work item:** Queue-top HARD RULE 2026-12-26 PT. With CURRENT 9 and CURRENT 10 OPEN / WAITING (no unioned historical-tier ledger; no new eligible live-clock capture), P1–P6 BLOCKED (P1 locked, not picked), the Nov 29 holdout at 0 qualifying held-out OOS and round 450 CBB still sealed, and no post-Dec-23 settled real-ask increment left unscored except Dec 24 (Dec 25 was scored by rounds 532, 534, 539; Dec 26 has not tipped/settled), this round scored the **only fresh settled post-Dec-23 real-Kalshi slice on disk** and audited the served NFL alt-rung model that it exposes.

**Pre-registration:** [PREREG.md](PREREG.md), written before any model-vs-outcome arithmetic. **Disclosure:** during pre-registration metadata exploration the raw `result` text of the 32 finalized `26DEC24` tickers was printed in a listing of `chalk_capture/data/settled.jsonl` before PREREG was written. No model-vs-outcome arithmetic was run before registration, but all 32 outcomes were already visible to the round author, so the slice score below is an **exposed diagnostic, not a clean prospective score**.

## Queue and data checks

- `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) ends at `26DEC25`; **0** `26DEC26` tickers. `chalk_capture/data/settled.jsonl` max date code is 26DEC25. No Dec 26 PT game has settled. **Prospective Dec 26 shadow validation: not scoreable.**
- `chalk_capture/data/settled.jsonl` finalizes **32** `26DEC24` tickers (16 `KXNFLSPREAD`, 16 `KXNFLTOTAL`; 1 game, `26DEC24HOUPHI`). `quote_time_log` has valid pre-tip quotes for all 32 → **32 canonical YES legs / 32 contracts / 1 game / 1 date** (last snapshot per ticker-side, `minutes_to_tip = 9.39` for all). Overlap with `forward_tracker` (0 `26DEC24`), `round_534` (0), `round_539` (0): **0**.
- **Shadow-fix looks untestable on this slice:** all 32 legs have `model_p` 0.3966–0.5237; FBQ-188/202 0.80–0.99 band has **0** legs, GH-008 (NBA ast+reb) 0, FBQ-029 (NBA) 0, GH-010 (NCAAB) 0. No shadow look registered.
- CURRENT 9 / CURRENT 10 remain **OPEN / WAITING**. P1 stays locked BLOCKED and was not picked.

## Strongest counterargument to this round's result (lead)

The scored slice is **one game with two nested ladders** — 16 spread rungs are nested events of one margin and 16 total rungs are nested events of one total, so the effective number of independent outcomes is about **2**, not 32. The contract-level bootstrap CI on 32 legs is anti-conservative, a game-cluster CI is undefined with one game, and the 32 outcomes were visible before PREREG was written. The large model-minus-ask Brier gap therefore proves only that the old served NFL alt-rung probability was wildly wrong on this one game; it is **not** a calibration estimate, not a tradable edge, and does not generalize. The audit finding stands on 61,304 served `model_p` rows and 1,371+1,371 within-game slope fits across 364 snapshots, not on this game's outcome.

## What was tried

Per [PREREG.md](PREREG.md), all numbers verified by [verify_round540.py](verify_round540.py) (**91/91 checks PASS**, see [verification.json](verification.json)):

1. **Audit (outcome-free, `quote_time_log` all 527 snapshots):** line-responsiveness of served NFL spread/total YES `model_p` by `model_source`, versus the same-ladder `ask`.
2. **Exposed scoring (fresh settled Dec 24 slice):** 2 registered looks (`nfl_dec24_flat_alt_model_exposed_2026`) comparing served `model_p` to the closing ask on Brier and log loss; plus descriptive hit/mean/ROI/by-series.

## Results

### 1. Served NFL alt-rung model audit (no outcomes)

| Segment | Model source | Snapshots (first–last UTC) | YES rows | Slope fits | Median model slope /pt | Median ask slope /pt | `model_p` range | Rows `|model−ask| > 0.20` |
|---|---|---:|---:|---:|---:|---:|---|---:|
| Old spread | `v2-games-frozen:nfl:spreads:elo` | 364 (2026-12-03T06:18Z – 2026-12-26T17:05Z) | 35,255 | 1,371 | **−0.00363** | −0.01693 | 0.3734–0.5366 | **20,722 (58.8%)** |
| Old total | `v2-games-frozen:nfl:totals:elo` | 364 (same) | 26,049 | 1,371 | **−0.00144** | −0.02364 | 0.4173–0.5571 | **14,268 (54.8%)** |
| New spread | `elo-glm-ml+alt_dist-v1` | 5 (2026-12-26T18:38Z – 20:34Z) | 270 | 10 | −0.01651 | −0.01440 | 0.0375–0.7067 | 3 (1.1%) |
| New total | `prior-scoring-total+alt_dist-v1` | 5 (same) | 1,045 | 55 | −0.02337 | −0.02397 | 0.0331–0.9709 | 0 (0.0%) |

- The old `v2-games-frozen` serve is **near line-invariant**: its within-ladder slope is 4.7× too small on spreads and 16.4× too small on totals, with `model_p` squeezed into ~0.37–0.56 regardless of rung. This covered all `quote_time_log` NFL spread/total YES rows from Dec 3 06:18Z through Dec 26 17:05Z across 13 PT game dates (Dec 3, 6, 7, 10, 13, 14, 17, 19, 21, 24, 25, 26, 27).
- From **2026-12-26T18:38Z (10:38 AM PT)** snapshots switch to the new `alt_dist-v1` models with line-responsive probabilities and slopes close to the market slope. No production change was made by this round; this is an observation of the served files.
- **Prior-round exposure note:** round 539's 85 NFL game-line legs in `round_539/legs.csv` have `model_p` 0.4195–0.5450 — they were scored against the old flat serve. More generally, any Dec 2026 `model_continuous` real-ask comparison of NFL spread/total legs from `quote_time_log` before Dec 26 17:05Z compared against this flat `model_p`, so those NFL game-line results are not model-calibration evidence.

### 2. Fresh settled 2026-12-24 PT slice — exposed real-Kalshi scoring (32 YES legs / 32 contracts / 1 game)

Registered looks under `nfl_dec24_flat_alt_model_exposed_2026` (2 looks; Holm; positive = model worse than ask; contract-level 2,000-draw bootstrap, seed 20261226):

| Look | n | Effect | 95% CI | raw p | Holm p |
|---|---:|---:|---|---:|---:|
| `model_minus_ask_brier_dec24` | 32 | **+0.174528** | [+0.162059, +0.185964] | < 1e-6 | < 1e-6 |
| `model_minus_ask_logloss_dec24` | 32 | **+0.426832** | [+0.386908, +0.462686] | < 1e-6 | < 1e-6 |

Descriptive: hit **0.09375** (3/32), mean model **0.466172**, mean ask **0.235312**; Brier model **0.214631** vs ask **0.040103** (constant-0.5 Brier 0.25); log loss model **0.622070** vs ask **0.195238**; ROI buying at ask with Kalshi ceil fee **−0.624060** (continuous −0.616450). By series: spread n=16 hit 0.0, Brier model 0.195176 vs ask 0.030394, model slope −0.002589/pt vs ask −0.002028/pt; total n=16 hit 0.1875, Brier model 0.234086 vs ask 0.049812, model slope −0.001442/pt vs ask −0.022728/pt. The model was wrong on almost every rung and the market was close to the realized 3/32.

## Verdict and confidence

The old served NFL spread/total alt-rung `model_p` was effectively line-invariant (slope ~5–16× smaller than the market, >50% of rows off by >20 points), and on the one fresh settled game on disk it lost to the closing ask on Brier by +0.1745 and on log loss by +0.4268. A new `alt_dist-v1` serve appears from Dec 26 10:38 AM PT with line-responsive probabilities, but it has no settled real-ask score yet. **No promotion, no production change.** Confidence: **high** in the audit counts/slopes/source boundary and in the Dec 24 arithmetic; **low** in any general claim from the 1-game 2-ladder exposed score.

## What to do next

1. **Do not rescore this cohort.** `nfl_dec24_flat_alt_model_exposed_2026` has 2 of 3 looks used.
2. **Add a line-responsiveness guard** to the game-line serve tests: for every served NFL spread/total ladder (≥3 rungs, ≥10-point span), assert `model_p` decreases with the line (for over/favored-by rungs), that its span exceeds a floor (e.g. ≥0.30 on a ≥10-point ladder) and that its slope is at least ~0.5× the same-snapshot market ask slope. The old serve would have failed all three.
3. **Score the new `alt_dist-v1` model prospectively** on the first settled Dec 26+ PT quote-log slice once games settle (and on the forward-tracker slice when `results.jsonl` updates), using one side per contract and the same frozen metrics.
4. Treat prior Dec 2026 `model_continuous` NFL spread/total real-ask comparisons (`quote_time_log` before Dec 26 17:05Z, including round 539's 85 NFL legs) as scored against the flat serve; do not cite them as NFL game-line calibration evidence.
5. CURRENT 9 and CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED.

Files: [PREREG.md](PREREG.md), [score_round540.py](score_round540.py), [result.json](result.json), [legs_dec24.csv](legs_dec24.csv), [verify_round540.py](verify_round540.py), [verification.json](verification.json), [score.out](score.out).

VERDICT_SUMMARY: PARTIAL with (a) an outcome-free audit of 527 quote_time_log snapshots showing the served NFL spread/total alt-rung model_p (`v2-games-frozen:nfl:spreads:elo` / `totals:elo`, 364 snapshots, 35,255 spread + 26,049 total YES rows, Dec 3 06:18Z–Dec 26 17:05Z) was near line-invariant (median within-ladder slope −0.00363/pt spread and −0.00144/pt total vs market ask slopes −0.01693 and −0.02364; model_p range 0.373–0.537 / 0.417–0.557; 20,722/35,255 and 14,268/26,049 rows off ask by >0.20) and was replaced from Dec 26 18:38Z UTC by line-responsive `alt_dist-v1` models (270 spread + 1,045 total rows, slopes −0.01651/−0.02337 vs ask −0.01440/−0.02397, no production change by this round), and (b) 2 pre-registered exposed looks on the fresh settled 2026-12-24 PT NFL HOU@PHI slice (32 canonical YES legs / 32 contracts / 1 game / 1 date; 0 overlap with previously scored tickers; outcomes visible before preregistration) where served model_p lost to the closing ask: ΔBrier +0.174528 [+0.162059, +0.185964] (Brier model 0.214631 vs ask 0.040103, hit 0.09375, mean model 0.466172 vs mean ask 0.235312) and Δlog-loss +0.426832 [+0.386908, +0.462686] (LL model 0.622070 vs ask 0.195238), Holm p < 1e-6 for both, ROI at ask+ceil fee −0.624060, shadow-fix looks untestable (0 legs in the 0.80–0.99 band, 0 NBA/NCAAB), 91/91 verification checks PASS, 32 exposed real-Kalshi comparisons, 0 prospective, 0 held-out OOS, 0 clock snapshots, 0 promotions; confidence: high (in the audit metadata, counts and Dec 24 arithmetic) and low in any general claim from the 1-game 2-nested-ladder exposed score
