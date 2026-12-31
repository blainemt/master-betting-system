# Round 619 — Fresh multi-season NCAAB `alternate_spreads` close-ladder walk-forward (all 3 looks null, 0 promotions)

- Round folder: `research/model_continuous/round_619/`
- Preregistration: `PREREG.md` (written 2026-12-30 ~20:57 PT, after an outcome-free preflight, before any outcome join or model fit)
- Sample id: `oa_hist_ncaab_alt_spreads_microstructure_wf_2025_2027` (3 looks, closed)
- Compute: off-box on Agent37 via `research/model_researcher/cos108_offload.sh` (CoS-108/CoS-111); local box used only for light read-only checks, extraction and JSON merge.

## Lead counterargument: this is not a real-Kalshi result

The comparator is the closing **bookmaker consensus** on each rung of a historical `odds_api_historical` NCAAB alternate-spread ladder (median no-vig implied probability over the book prices at that rung), not a Kalshi ask or an executable price. Every outcome was already settled in the historical tape before this round started, and the 3 factors (rung distance from the main rung, cross-book dispersion at the rung, whole-number rung flag) are public microstructure features that a sharp closing market has already priced. There are **0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS rows, and 0 clock snapshots** in this round. Even a positive ΔBrier here would be a calibration fact about a bookmaker-close proxy, not an edge over Kalshi.

On top of that the panel is a **closing-consensus walk-forward family** that has now produced 19 consecutive null or harm rounds (rounds 552, 556–559, 588, 590, 613–618 and this one); the prior on a fresh factor in this family is strongly null, and the results below match that prior.

## What I tried

Queue order on 2026-12-30 (~20:40–20:57 PT): CURRENT 9 and CURRENT 10 are OPEN/WAITING (no data: no unioned historical-tier ledger, no eligible live-clock capture, November 29 holdout 0 qualifying held-out OOS); P1 is locked BLOCKED; P2–P6 are DONE/BLOCKED; no fresh settled real-Kalshi per-leg slice exists on disk (`forward_tracker/results.jsonl` has 0 `26DEC30` rows, `chalk_capture` settled has 0 `26DEC30` rows, the only unscored Dec 29 residual is 20 legs in 7 games). So this is queue order step 5 (fresh multi-season walk-forward / closing-consensus panel), following round 617 (NBA+NHL `alternate_spreads`) and round 618 (NCAAF `alternate_spreads`). NCAAB `alternate_spreads` has never been scored in `model_continuous`.

I built a never-scored multi-season NCAAB `alternate_spreads` close-ladder panel from `data/odds_api_historical/event_odds/sport=ncaab/kind=close_alts`, PT dates in [2024-08-01, 2027-01-01):

- **Outcome-free extract** (`extract_619.py`, 217.8 s): 13,446 files (file-name sha256 `ee47d2a5605fd0d7aee7808be57732819b806f1893ec34ede8002e12ba7922a1`; 74 files have no alt-spreads rows, 0 bad files) → 2,022,511 `alternate_spreads` rows / 13,372 events / 6 books (`betmgm, betrivers, bovada, draftkings, fanduel, williamhill_us`); `alt_spreads_619_extract.parquet`, 39,634,324 bytes.
- **Outcomes** (`build_outcomes_619.py`): `data/cbb/games.parquet`, seasons 2025/2026/2027, `state == "post"` and `final == True`, non-missing scores: 15,501 games (2025 6,292 / 2026 6,300 / 2027 2,909; dates 2024-11-04..2026-12-30; 0 conflict gids, 0 duplicate gid rows). Score-table validation on the four prior settled NCAAB leg CSVs copied into this folder: 1,504 covered legs (165 + 293 + 22 + 1,024), **1,504/1,504 agree on `stat_value`/`y`, 0 mismatches** (145 uncovered legs with a ticker team code that is not a direct games abbr, disclosed).
- **Outcome-free preflight** (`preflight_619.py`, off-box on Agent37): 1,010,789 book-pair rows → **456,702 consensus rungs / 13,372 events**; `p_raw` mean 0.49536 sd 0.20860 median 0.49134; `rung` mean −6.47 sd 13.13 range −66.5..51.5; `n_books` 1: 159,286, 2: 127,414, 3: 97,611, 4: 59,189, 5: 12,126, 6: 1,076; `disp` non-missing 297,416 rows / 13,293 events (mean 0.01292); whole-rung share 0.20766; `rung_distance` mean 6.39; `ladder_len` mean 35.41; `overround_mean` mean 0.07110; PT dates 2024-11-04..2026-12-14. Match coverage: 13,349 / 13,372 events matched (5 unmatched, 18 ambiguous).
- **Preregistered 3 zero-refit looks** (all factors defined per-rung from the closing ladder only):
  1. `look1_rung_distance` — |rung − main_rung|, where main_rung is the consensus rung closest to p_raw 0.5.
  2. `look2_cross_book_dispersion` — cross-book dispersion (std of book no-vig probabilities, ddof=1) at the rung, rows with n_books ≥ 2.
  3. `look3_whole_number_rung` — whole-number rung indicator (rung is an integer).
- **Model**: per chronological fold, logistic MLE `y ~ 1 + logit(p_raw) + z_rung` baseline vs challenger adding that look's z-scored factor; seasons: fold 1 train season 2024 (Nov24–Apr25) → test season 2025 (Nov25–Apr26); fold 2 train seasons 2024+2025 → test season 2026 (Nov26–Dec26). Cluster bootstrap 2,000 draws by `gid`, seed base 20261931, Holm across 3. Shape criterion: ΔBrier<0, CI upper<0, Holm<0.05, both folds negative. Leakage guard |corr(factor,y)|<0.25.

## Exact counts in the scored panel

- 13,372 events → 13,349 matched → 6 duplicate-gid events dropped → 344 reversed-orientation events → 455,800 panel rows before push handling → **3,375 pushes dropped** → **452,425 settled rungs / 13,343 events / 13,343 unique gids** (y ones 221,553, mean 0.489701; PT dates 2024-11-04..2026-12-14; seasons 2024 208,004 rows/5,748 gids, 2025 188,183/5,734, 2026 56,238/1,861).
- Test rows across the 3 looks: **668,384** (244,421 + 179,542 + 244,421), **7,595 unique test games** for look1/look3 (fold 1 5,734, fold 2 1,861) and 7,578 for look2.
- 0 failed fits; max |grad| 1.467694e-09 (looks: look1 6.693e-12, look2 1.468e-09, look3 5.198e-12); leakage |corr(factor,y)|: rung_distance 0.010311, disp 0.001922, is_whole_rung 0.002952 (pooled |corr(logit_p, y)| 0.476991).

## Results (all exposed bookmaker-close-proxy; all null; 0/3 shape criteria)

| Look | n (games) | Brier base → chal | ΔBrier [95% CI] | raw p | Holm p | ΔLL [CI] | folds ΔBrier |
|---|---|---|---|---|---|---|---|
| `look1_rung_distance` | 244,421 (7,595) | 0.19122799 → 0.19123961 | +0.0000116156 [−0.0000026592, +0.0000259516] | 0.117941 | 0.169915 | +0.0000539160 [+0.0000139060, +0.0000918926] | +0.0000150633 / +0.0000000788 |
| `look2_cross_book_dispersion` | 179,542 (7,578) | 0.19624382 → 0.19627492 | +0.0000310974 [−0.0000033787, +0.0000669725] | 0.084958 | 0.169915 | +0.0000838746 [−0.0000020675, +0.0001744823] | +0.0000406479 / −0.0000009682 |
| `look3_whole_number_rung` | 244,421 (7,595) | 0.19122799 → 0.19124079 | +0.0000127916 [+0.0000009852, +0.0000241205] | 0.032984 | 0.098951 | +0.0000380772 [+0.0000056144, +0.0000693804] | +0.0000165467 / +0.0000002266 |

- `look1`: naïve p_raw Brier 0.19211102; the frozen baseline is slightly better than naïve (0.191228 vs 0.192111), yet the challenger is **worse** in both folds (ΔBrier +0.0000150633 fold 1 / +0.0000000788 fold 2), ΔBrier CI crosses 0, Holm 0.17; ΔLL CI excludes 0 in the worse direction (raw p 0.006997); training slopes +0.01577 / −0.00103.
- `look2`: naïve p_raw Brier 0.19701084; challenger **worse** in fold 1 (+0.0000406479), ~zero in fold 2 (−0.0000009682, signs opposite); Holm 0.17; training slopes +0.01715 / −0.00077.
- `look3`: naïve p_raw Brier 0.19211102; challenger **worse** in both folds, ΔBrier CI lower bound just above 0, but **Holm p 0.098951 misses alpha 0.05**, so no shape criterion; whole-rung test share 30,752 / 244,421 = 12.58%; training slopes −0.01147 / −0.00063.
- No look has a positive challenger gain: all three ΔBrier point estimates are positive (challenger worse than baseline).
- Descriptive hit rates (cover rate) show no helpful monotone gradient: rung_distance terciles 0.491779 / 0.486610 / 0.479154 vs mean_p_raw 0.499499 / 0.495667 / 0.489166 (realized below mean raw in every tercile); dispersion terciles 0.490493 / 0.477568 / 0.489331 vs raw 0.495845 / 0.490444 / 0.498008; whole-rung=0 0.485531 vs whole-rung=1 0.491285 (raw 0.494576 vs 0.498748).

## Verification and costs

- Independent verification (`verify_619.py`, off-box on Agent37) rechecked extract sha256, outcome-free preflight counts, event/game join and home-cover rule, folds, fits/predictions, every Brier/log-loss value, the 2,000-draw game-cluster bootstrap CIs/p-values, Holm p, shape flags, leakage guards, score-table validation and ledger rows.
- Prepared run (`agent37_verify/000`, before ledger write): **301/301 checks PASS, 0 fail**.
- `merge_round619.py --register` added the 3 looks to `research/model_continuous/LOOK_LEDGER.jsonl` under the sample. Re-run on the registered rows (`agent37_verify2/000`): **301/301 checks PASS, 0 fail**; `verification.json` copied to `research/model_continuous/round_619/verification.json`.
- Compute cost (Agent37 est.): preflight $0.00105936, scoring $0.00190685, verify1 $0.00338995, verify2 $0.00317808; total $0.00953424.

## Plain-English conclusion and next steps

This was a clean, pre-registered, outcome-free extract → preflight → freeze → score → independent verify walk-forward on a fresh never-scored NCAAB alternate-spread close-ladder panel, and **all 3 microstructure factors are null or slightly worse than the baseline** (none improves Brier out of sample; rung distance, dispersion and whole-number rung all have positive ΔBrier; whole-number rung's tiny gap is worse in both folds but misses Holm). Nothing was promoted and production was not touched.

Do not add `rung_distance` / `disp` / `is_whole_rung` to a closing NCAAB alternate-spread consensus; do not rescore this sample (3 of 3 looks used, closed under `oa_hist_ncaab_alt_spreads_microstructure_wf_2025_2027`). Next: prefer a different question or a fresh real-ask cohort, and wait for settled Dec 30+ QTL/tracker slices scored only on genuinely new tickers; CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED.

VERDICT_SUMMARY: PARTIAL — 3 pre-registered zero-refit exposed bookmaker-close-proxy looks on the fresh multi-season NCAAB `alternate_spreads` close-ladder panel (13,446 files → 2,022,511 rows / 13,372 events / 6 books → 1,010,789 book-pair rows → 456,702 consensus rungs → 13,349 matched → 6 duplicate-gid events dropped → 3,375 pushes dropped → 452,425 settled rungs / 13,343 events / 13,343 unique gids; y ones 221,553 mean 0.489701; PT dates 2024-11-04..2026-12-14) are all null with 0/3 shape criteria met and 0 promotions: `look1_rung_distance` n=244,421 ΔBrier +0.0000116156 [−0.0000026592, +0.0000259516] (raw p 0.117941, Holm p 0.169915, both folds worse), `look2_cross_book_dispersion` n=179,542 ΔBrier +0.0000310974 [−0.0000033787, +0.0000669725] (raw p 0.084958, Holm p 0.169915, fold signs opposite), `look3_whole_number_rung` n=244,421 ΔBrier +0.0000127916 [+0.0000009852, +0.0000241205] (raw p 0.032984, Holm p 0.098951, both folds worse); leakage |corr(factor,y)| 0.010311/0.001922/0.002952, 0 failed fits max |grad| 1.467694e-09, score-table validation 1,504/1,504 with 0 mismatches, 301/301 verification checks PASS pre- and post-register, 668,384 exposed bookmaker-close-proxy test rows across 3 looks (7,595 unique test games), 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: comparator is the closing bookmaker consensus on the NCAAB alternate-spread ladder, not a Kalshi ask or executable price; all outcomes settled before PREREG; factors public and already priced; 19th consecutive null/harm on the closing-consensus family; a null calibration fact on a fresh proxy panel, not proof about Kalshi prices; confidence: moderate)
