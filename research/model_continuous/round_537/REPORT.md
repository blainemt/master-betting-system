# Round 537 report — full-season multi-season walk-forward discrete Negative Binomial count decomposition on NFL player-props alt-line rungs vs a Poisson shape and the closing bookmaker alt-line price

**Date:** 2026-12-26 PT
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (1) — **discrete count decomposition** on the multi-season NFL player-props panel (`research/freebuff_runs/fs_nfl_contracts_features.parquet`; bookmaker-close no-vig proxy, not Kalshi asks), walk-forward train 2023 → test 2024 and train 2023–24 → test 2025, scored on the panel's multi-threshold **alt-line rungs**.
**Status:** PARTIAL — **16,839 alt-line observations / 387 games** across 2 chronological folds scored; **0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions**.

## Strongest counterargument to this result (lead)

The headline "NB beats Poisson, ΔBrier −0.0161, p 1.8e-45" is **not an edge**. It only says a Negative Binomial with a fitted dispersion (`r ≈ 1.1–1.6` for yardage, `r ≈ 17` for receptions) captures the huge overdispersion of NFL player counts far better than a one-parameter Poisson shape anchored at the same main line; a Poisson is a strawman for yardage (variance/mean ≈ 30). The question that matters for the north star — does the count shape beat the **closing bookmaker alt-line price** — is **null**: pooled ΔBrier **+0.000277 [−0.000251, +0.000802]** (p 0.304) and the pure-count receptions market **+0.000783 [−0.000222, +0.001878]** (p 0.144). This is **bookmaker-close**, not Kalshi: there are no Kalshi alt-line asks in the panel, the alt-line `market_p` is a bookmaker no-vig closing probability, and the anchor hands NB the market's own main-line price. The panel is already-exposed historical data (rounds 525/531 used it), a single per-market dispersion ignores player role and minutes, most test alt rows sit one step from the main line (`n=9,238`), and the alt rows are dependent within player-games (the 387 game clusters are the real unit). The honest takeaway: **for this fixed NB spec anchored at the closing main line, the registered alt-line looks show no significant difference vs the closing bookmaker alt-line price in either fold; the fixed specification is closed as null on this panel.**

## Queue assignment check

- CURRENT 9 stays **OPEN / WAITING** (no unioned historical-tier ledger exists in `data/` or `scripts/`).
- CURRENT 10 stays **OPEN / WAITING** (no newly established eligible live-clock capture; the daily reliability refresh exists and no new timed ask source was found).
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- **Prospective post-Dec-23 real-ask shadow validation is NOT newly scoreable this round.** `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) still ends at settled tickers for 2026-12-25 PT; round 532 already scored that single Dec 25 PT slice. No Dec 26 PT game has settled.
- **Fresh real-Kalshi slices checked before scoring and aborted for overlap / anchor reasons (0 outcomes opened):**
  - `research/strategy_lab/chalk_capture/data/settled.jsonl` Dec 18–25, 2026 PT records only `ticker / result / settlement_value_dollars / status / fetch_ts` (no ask column); the chalk snapshots hold only high-ask ("chalk", 0.88–0.99) rungs with no main-line rung, so a main-line-anchored count distribution cannot be anchored there. Not used.
  - `research/model_continuous/quote_time_log` Dec 18–23, 2026 PT settled NBA prop tickers are **100% present in `research/forward_tracker/log.jsonl`**, and rounds 510/521 already scored the forward-tracker Dec 19/21/22/23 prop legs; round 534 additionally scored 353 of those tickers. Re-scoring would violate the 2026-12-22 HARD RULE (>20% overlap). Aborted; not used.
- Under the 2026-12-26 PT HARD RULE, rounds 531/533/535 completed GBDT residual tests on NFL/NBA/NHL props (null), round 534 the microstructure quote-shock test, and round 536 the NBA NB count decomposition (null). The named remaining option — a discrete count decomposition on the NFL player-props panel's **multi-threshold alt-line rungs** — had never been scored. This round is that test.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- `research/model_continuous/round_537/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## Pre-registration and the voided first run

[PREREG.md](PREREG.md) was written before any outcome metric (only schema/counts inspected). New sample id **`nfl_count_decomp_altline_fs_wf_2023_2025_fix`** (3 looks).

**First-run bug, voided.** The very first execution registered three looks under sample id `nfl_count_decomp_altline_fs_wf_2023_2025` before a training-fit bug was noticed: `nbinom.logpmf` underflows to `-inf` for a handful of extreme yardage outcomes (21 rows of `player_reception_yds`, 39 of `player_rush_yds` in 2023), and the guard returned a flat `1e12` penalty, so both yardage dispersion fits collapsed to the upper bound `r = 499.9967` with `train_ll = -1e12`. Those two all-alt looks were invalid. The `player_receptions` fit (`r = 17.4676`, finite LL) was unaffected. The three old-id ledger rows are **void and not counted as looks**, and the first-run all-alt values are not reported. The fix (clip non-finite `logpmf` to a fixed finite floor `-700.0`, constant across `r` for the same rows) leaves the specification unchanged and confirms interior optima inside the pre-registered `[log 0.25, log 500]` bounds. The corrected three looks are registered under the new `_fix` sample id. This mirrors the round 531 `_leakfix` precedent; see [PREREG_CORRECTION.md](PREREG_CORRECTION.md).

## What was tried

Per [PREREG.md](PREREG.md), corrected run (all numbers verified by `verify_round537.py`, **47/47 checks PASS**):

- **Panel:** `fs_nfl_contracts_features.parquet` — **41,038 rows / 561 games**, seasons 2023 (12,629 rows), 2024 (13,825), 2025 (14,584); markets `player_reception_yds` 21,145, `player_rush_yds` 10,105, `player_receptions` 9,788. `y = 1(actual > line)` matches on 100% of rows; `actual` all integer; `market_p` and `line` complete. `modal` flags the main line (one per player-game, 16,396 rows); alt rows 24,642 (`high` 13,225 / `low` 11,417), each with a matching main-line row (0 missing). All main lines are half-integers; 4 alt rows carry an integer line (handled exactly by `floor`/`sf`).
- **Folds (strictly chronological, game-disjoint):** Fold 1 train 2023 → test 2024 (**8,235 alt rows, 193 games**); Fold 2 train 2023–24 → test 2025 (**8,604 alt rows, 195 games**). Test alt rows = **16,839 / 387 games**; train/test and test/test `gid` sets disjoint.
- **Challenger (discrete count decomposition):** per-market Negative Binomial anchored at each player-game's main line (solve μ so `P(X > modal_line) = main market_p`, max anchor error **9.44e-15**) with dispersion `r_m` fitted by MLE of realized counts on the training seasons' **main-line** rows only:
  - `player_receptions`: r = 17.4676 (fold 1) / 17.0124 (fold 2)
  - `player_reception_yds`: r = 1.1134 / 1.0876
  - `player_rush_yds`: r = 1.6413 / 1.4630
  All `train_ll` finite (receptions −3,771.30 / −8,055.02; rec_yds −23,610.25 / −54,796.62; rush_yds −31,206.76 / −59,773.58).
- **Baseline A — Poisson shape proxy:** Poisson anchored at the same main line (solve λ so `P(X > modal_line) = main market_p`), then `P(over alt) = 1 − F_Poisson(floor(alt_line), λ)`.
- **Baseline B — market:** the alt row's own closing bookmaker no-vig probability `market_p` at the alt line.
- **Registered looks (3, Holm; positive ΔBrier = NB worse):** NB vs Poisson all-alt; NB vs market all-alt; NB vs market on `player_receptions` only. 2,000-draw game-cluster bootstrap (seed 20261237), raw p from bootstrap SD, Holm across 3.

## Results (bookmaker-close proxy; 16,839 alt rows / 387 games)

Positive ΔBrier = NB (challenger) worse. CIs are 2,000-draw **game-cluster** bootstrap 95% intervals (seed 20261237).

### Registered looks (3, Holm)

| Look | n | games | Brier NB | Brier base | ΔBrier vs base [95% CI] | raw p | Holm p |
|---|---:|---:|---:|---:|---|---:|---:|
| `nb_vs_poisson_all_alt_dBrier` | 16,839 | 387 | 0.243326 | 0.259464 | **−0.016138 [−0.018388, −0.013947]** | 6.1e-46 | **1.8e-45** |
| `nb_vs_market_all_alt_dBrier` | 16,839 | 387 | 0.243326 | 0.243049 | **+0.000277 [−0.000251, +0.000802]** | 0.304 | **0.304** |
| `nb_vs_market_receptions_dBrier` | 2,115 | 371 | 0.220655 | 0.219873 | **+0.000783 [−0.000222, +0.001878]** | 0.144 | **0.288** |

- **NB vs Poisson:** significant NB win (Δlog-loss −0.0848 [−0.0974, −0.0729]); the Poisson shape badly miscalibrates the count tails. This is a model-family sanity result, **not** a market edge.
- **NB vs closing market:** both registered looks have CIs crossing 0 → **no demonstrated difference vs the bookmaker alt-line price** in either the pooled or the pure-count receptions market.

### Descriptive slices

- **Poisson vs market (descriptive):** ΔBrier **+0.016415 [+0.014077, +0.018829]** (p 3.4e-41) — the Poisson shape is far worse than the market alt price, confirming the market already prices overdispersion.
- **NB vs market, per market × fold (ΔBrier [CI]; all CIs cross 0):**

| Market | Fold 1 (test 2024) | Fold 2 (test 2025) |
|---|---|---|
| reception_yds | +0.000569 [−0.000550, +0.001724] | −0.000346 [−0.001133, +0.000372] |
| receptions | +0.000116 [−0.000935, +0.001182] | +0.002428 [−0.000141, +0.004944] |
| rush_yds | +0.001299 [−0.000496, +0.003102] | −0.000219 [−0.001575, +0.001236] |

  Signs are **mixed** (reception_yds and rush_yds negative in fold 2; everything else positive at small magnitude).

- **By alt direction:** high (n=8,716) +0.000167 [−0.000647, +0.000986]; low (n=8,123) +0.000395 [−0.000367, +0.001197]. Both null.
- **By distance from main line:** one step (n=9,238) +0.000328 [−0.000155, +0.000815]; two steps (n=3,913) −0.000847 [−0.001679, +0.000044]; thin deep slices mix (dist 8 n=66 −0.0174; dist 20 n=58 +0.0242).
- **Calibration by NB predicted band (n / hit / mean NB / mean Poisson / mean market):** 0.20–0.35: 1,219 / 0.2929 / 0.2973 / 0.1812 / 0.2889; 0.35–0.50: 7,190 / 0.4547 / 0.4662 / 0.3636 / 0.4772; 0.50–0.65: 7,773 / 0.5115 / 0.5306 / 0.6228 / 0.5165; 0.65–0.80: 600 / 0.7000 / 0.7008 / 0.7818 / 0.7009. NB and the market are close and slightly overstate in 0.35–0.65; Poisson misses by ~10–16 pp.
- **Row-equal-weight sensitivity (8,105 player-games / 387 games):** NB vs Poisson −0.008344 [−0.010282, −0.006467] (p 3.1e-18); NB vs market **+0.000542 [−0.000094, +0.001187]** (p 0.096) — same null sign as the registered market looks.

## Decision

- **No promotion.** No model, calibrator, blend, threshold or production file changed. This is an exposed **bookmaker-close proxy** panel, not real Kalshi asks and not held-out OOS.
- PREREG decision rule for a paper-only shape result: a registered look with ΔBrier CI strictly below 0, Holm p ≤ 0.05, and consistent market × fold + row-equal signs. **Not met** — the two market looks cross 0 and the per-market×fold signs are mixed. The NB-vs-Poisson win does not meet the gate because it is not the market comparator. **Fixed NB specification closed as null vs the closing market price on this panel.**
- Counts: **16,839 exposed historical alt-line rows / 387 games** scored; **0 real-Kalshi comparisons, 0 held-out OOS, 0 promotions.** First-run old-id registered looks are void (see [PREREG_CORRECTION.md](PREREG_CORRECTION.md)).

## What to do next

1. **Do not rerun this fixed NB spec on this panel.** Registered market looks are null and market×fold signs are mixed; the look ledger family is closed at 3 looks under `nfl_count_decomp_altline_fs_wf_2023_2025_fix` (plus 3 void old-id rows).
2. **The only usable signal is a family sanity fact:** a fitted-dispersion NB captures NFL count overdispersion far better than Poisson, but the closing bookmaker alt-line ladder already prices it to within noise. A real edge test would need **fresh Kalshi alt-line asks** (both sides) with a main-line anchor — the Dec 18–25 chalk_capture slice has no main line and the post-Dec-18 quote_time_log/forward-tracker slices are overlap-blocked.
3. **Prospective post-Dec-23 real-ask shadow validation** remains blocked until `results.jsonl` has newly settled Dec 26+ dates; round 532 already scored Dec 25 PT. Check again next round for a post-Dec-25 settled increment.
4. CURRENT 9 and CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED and was not picked.

Files: [PREREG.md](PREREG.md), [PREREG_CORRECTION.md](PREREG_CORRECTION.md), [score_round537.py](score_round537.py), [result.json](result.json), [verify_round537.py](verify_round537.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Corrected look-ledger rows registered under `nfl_count_decomp_altline_fs_wf_2023_2025_fix` (3 looks, round 537); 3 void rows remain under `nfl_count_decomp_altline_fs_wf_2023_2025`.

VERDICT_SUMMARY: PARTIAL with 3 pre-registered full-season walk-forward NFL player-props discrete Negative Binomial count-decomposition looks scored on 16,839 bookmaker-close-proxy alt-line rows / 387 games (folds 2023→2024 and 2023–24→2025; bookmaker-close proxy, not Kalshi asks) and 0 promotions — NB significantly beats a Poisson shape on all alt rows (ΔBrier −0.016138 [−0.018388, −0.013947], p 6.1e-46, Holm p 1.8e-45; Brier NB 0.243326 vs Poisson 0.259464) but is NOT different from the closing bookmaker alt-line price on all alt rows (ΔBrier +0.000277 [−0.000251, +0.000802], raw p 0.304, Holm p 0.304) or on player_receptions only (n=2,115, ΔBrier +0.000783 [−0.000222, +0.001878], Holm p 0.288); per-market×fold NB-vs-market signs mixed (reception_yds +0.000569/−0.000346, receptions +0.000116/+0.002428, rush_yds +0.001299/−0.000219, all CIs cross 0), Poisson-vs-market descriptive +0.016415 [+0.014077, +0.018829] (Poisson far worse), row-equal-weight sensitivity NB-vs-market +0.000542 [−0.000094, +0.001187], 47/47 verification checks PASS, first-run dispersion-MLE bug voided under the old sample id and re-scored under the `_fix` id (documented in PREREG_CORRECTION.md), 0 real-Kalshi comparisons, 0 held-out OOS, 0 clock snapshots, 0 timed live-ask comparisons, and 0 models or policies promoted; confidence: high (in the counts, arithmetic and null market looks for this fixed specification; low in any general claim beyond the bookmaker-close proxy panel)
