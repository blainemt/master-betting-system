# Round 618 — Fresh multi-season NCAAF `alternate_spreads` close-ladder walk-forward (all 3 looks null, 0 promotions)

- Round folder: `research/model_continuous/round_618/`
- Preregistration: `PREREG.md` (written 2026-12-30 ~19:35 PT, after an outcome-free preflight, before any outcome join or model fit)
- Sample id: `oa_hist_ncaaf_alt_spreads_microstructure_wf_2024_2027` (3 looks, closed)
- Compute: off-box on Agent37 via `research/model_researcher/cos108_offload.sh` (CoS-108/CoS-111); local box used only for light read-only checks and JSON merge.

## Lead counterargument: this is not a real-Kalshi result

The comparator is the closing **bookmaker consensus** on each rung of a historical `odds_api_historical` NCAAF alternate-spread ladder (median no-vig implied probability over the book prices at that rung), not a Kalshi ask or an executable price. Every outcome was already settled in the historical tape before this round started, and the 3 factors (rung distance from the main rung, cross-book dispersion at the rung, football key-number rung) are public microstructure features that a sharp closing market has already priced. There are **0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS rows, and 0 clock snapshots** in this round. Even a positive ΔBrier here would be a calibration fact about a bookmaker-close proxy, not an edge over Kalshi.

On top of that the panel is a **closing-consensus walk-forward family** that has now produced 18 consecutive null or harm rounds (rounds 552, 556–559, 588, 590, 613–617 and this one); the prior on a fresh factor in this family is strongly null, and the results below match that prior.

## What I tried

Queue order on 2026-12-30 (~19:05–19:35 PT): CURRENT 9 and CURRENT 10 are OPEN/WAITING (no data); P1 is locked BLOCKED; P2–P6 are DONE/BLOCKED; no fresh settled real-Kalshi per-leg slice exists on disk (the 8 Dec 29 NBA+NHL games that round 604 excluded for missing grading files now have only 20 unscored legs in 7 games, too thin for the 3 registered looks; no 2026-12-30 game is settled yet, `forward_tracker/results.jsonl` has 0 `26DEC30` rows). So this is queue order step 5 (fresh multi-season walk-forward / closing-consensus panel), following round 617 (`alternate_spreads` NBA+NHL) and round 614–616 (NCAAF spreads/h2h/totals).

I built a never-scored multi-season NCAAF `alternate_spreads` close-ladder panel from `data/odds_api_historical/event_odds/sport=ncaaf/kind=close_alts`, PT dates in [2024-08-01, 2027-01-01):

- **Outcome-free extract** (`extract_618.py`, 44.7 s): 2,816 files (file-name sha256 `461f7491e4ef2b180d186676e9ff372787eb9884784150a7c97a40321a5131fa`; 60 files have no alt-spreads rows, 0 bad files) → 989,656 `alternate_spreads` rows / 2,756 events / 9 books (`alt_spreads_618_extract.parquet`, 10.4 MB).
- **Outcomes** (`build_outcomes_618.py`): `round_614/ncaaf_schedule_outcomes.parquet` (multi-season schedule/outcome table, already validated 314/314 against `data/raw/cfb/games.jsonl` in round 614): 11,485 rows → 21 `is_holdout` rows excluded → 53 missing-score rows dropped → 11,437 games. Score validation on this round's scored panel: 333 validation rows, 314 covered, **314/314 agree, 0 mismatches**, 5 unmatched game.
- **Outcome-free preflight** (`preflight_618.py`, off-box on Agent37): 492,368 book-pair rows → **222,965 consensus rungs / 2,756 events**; whole-rung share 0.380441; key-rung share 0.065136; dispersion non-missing 130,278 rows / 2,721 events (mean 0.01147); `rung_distance` mean 11.896; `ladder_len` mean 85.78; `rung` mean −6.85 sd 20.62 range −82.0..58.5; `p_raw` mean 0.49822 sd 0.28057 median 0.49697; n_books 1: 92,687, 2: 52,130, 3: 41,577, 4: 19,303, 5: 11,249, 6: 4,903, 7: 1,113, 8: 3; PT dates 2024-08-24..2026-12-12. Match coverage: 2,751 / 2,756 events matched (0 ambiguous, 0 unmapped; 5 unmatched excluded: UAB-FSU 2024-08-29, USC-LSU 2024-09-01, ASU-Kansas and WVU-Virginia 2026-09-19, Navy-Army 2026-12-12).
- **Preregistered 3 zero-refit looks** (all factors defined per-rung from the closing ladder only):
  1. `look1_rung_distance` — |rung − main_rung|, where main_rung is the consensus rung closest to p_raw 0.5.
  2. `look2_cross_book_dispersion` — cross-book dispersion (std of book no-vig probabilities, ddof=1) at the rung, rows with n_books ≥ 2.
  3. `look3_key_number_rung` — football key-number rung indicator (|rung| ∈ {3, 7, 10, 14, 21}).
- **Model**: per chronological fold, logistic MLE `y ~ 1 + logit(p_raw) + z_rung` baseline vs challenger adding that look's z-scored factor; seasons: fold 1 train season 2024 → test season 2025; fold 2 train seasons 2024+2025 → test season 2026. Cluster bootstrap 2,000 draws by `gid`, seed base 20261831, Holm across 3. Shape criterion: ΔBrier<0, CI upper<0, Holm<0.05, both folds negative. Leakage guard |corr(factor,y)|<0.25.

## Exact counts in the scored panel

- 2,756 events → 2,751 matched → 222,590 panel rows before push handling → **1,760 pushes dropped** → **220,830 settled rungs / 2,751 events / 2,751 unique gids** (y ones 113,038, mean 0.511878; PT dates 2024-08-24..2026-12-05; seasons 2024 61,942 rows/917 gids, 2025 78,912/935, 2026 79,976/899).
- Test rows across the 3 looks: **416,326** (158,888 + 98,550 + 158,888), **1,834 unique test games** (fold 1 935, fold 2 899).
- 0 failed fits; max |grad| 4.157909e-12; leakage |corr(factor,y)|: rung_distance 0.012791, disp 0.004414, key_rung 0.012743 (pooled |corr(logit_p, y)| 0.592906).

## Results (all exposed bookmaker-close-proxy; all null; 0/3 shape criteria)

| Look | n (games) | Brier base → chal | ΔBrier [95% CI] | raw p | Holm p | ΔLL [CI] | folds ΔBrier |
|---|---|---|---|---|---|---|---|
| `look1_rung_distance` | 158,888 (1,834) | 0.15656599 → 0.15662988 | +0.0000638872 [−0.0000163488, +0.0001468088] | 0.149925 | 0.434783 | +0.000181106 [−0.000129584, +0.000465437] | +0.0000839250 / +0.0000441160 |
| `look2_cross_book_dispersion` | 98,550 (1,831) | 0.18019743 → 0.18027275 | +0.0000753217 [−0.0000232195, +0.0001774056] | 0.144928 | 0.434783 | +0.000194009 [−0.0000551385, +0.000448467] | +0.000161080 / −0.0000034160 |
| `look3_key_number_rung` | 158,888 (1,834) | 0.15656599 → 0.15656758 | +0.0000015930 [−0.0000022794, +0.0000056124] | 0.414793 | 0.434783 | +0.0000052735 [−0.0000048225, +0.0000154032] | +0.0000037694 / −0.0000005545 |

- `look1`: naïve p_raw Brier 0.15713009; the frozen baseline is slightly better than naïve; challenger is **worse** in both folds, CI crosses 0, Holm 0.43; training slopes +0.0711 / +0.0374.
- `look2`: naïve p_raw Brier 0.18066522; challenger is worse overall (+7.5e-5 Brier), fold signs opposite, CI crosses 0; high-dispersion tercile hit 0.506987 vs low 0.517169.
- `look3`: effect ~1.6e-6 Brier, CI crosses 0, fold signs opposite; key-rung rows (n=10,352) hit 0.542600 vs mean base 0.546086 and mean raw 0.529119.
- 0 promotions; sizes: leakage |corr| max 0.0128, 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots.

## Verification

- Independent off-box verifier (`verify_618.py`) re-reads the extract, re-derives the book-pair devig and consensus rung table (median across books, n_books, dispersion, overround, ladder_len, main_rung, rung_distance, is_whole_rung, key_rung), the outcome join and home-cover rule, folds, fits/predictions, every Brier/log-loss value, the 2,000-draw game-cluster bootstrap CIs/p-values, Holm p, shape flags, leakage guards and ledger rows.
- Prepared run (`agent37_verify/000`, before ledger write): **267/267 checks PASS, 0 fail**.
- `merge_round618.py --register` added the 3 looks to `research/model_continuous/LOOK_LEDGER.jsonl` under the sample. Re-run on the registered rows (`agent37_verify2/000`): **267/267 checks PASS, 0 fail**; `verification.json` copied to `research/model_continuous/round_618/verification.json`.
- Compute cost (Agent37 est.): preflight $0.00063562, scoring $0.00084749, verify1 $0.00190685, verify2 $0.00190685; total $0.00529681.

## Plain-English conclusion and next steps

This was a clean, pre-registered, outcome-free extract → preflight → freeze → score → independent verify walk-forward on a fresh never-scored NCAAF alternate-spread close-ladder panel, and **all 3 microstructure factors are null** (none improves Brier out of sample; rung distance and dispersion are slightly worse than the baseline; key-number rung is ~zero). Nothing was promoted and production was not touched.

Do not add `rung_distance` / `disp` / `key_rung` to a closing NCAAF alternate-spread consensus; do not rescore this sample (3 of 3 looks used, closed under `oa_hist_ncaaf_alt_spreads_microstructure_wf_2024_2027`). Next: prefer a different question or a fresh real-ask cohort, and wait for settled Dec 30+ QTL/tracker slices scored only on genuinely new tickers; CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED.

VERDICT_SUMMARY: PARTIAL — 3 pre-registered zero-refit exposed bookmaker-close-proxy looks on the fresh multi-season NCAAF `alternate_spreads` close-ladder panel (2,816 files → 989,656 rows / 2,756 events / 9 books → 492,368 book-pair rows → 222,965 consensus rungs → 2,751 matched → 1,760 pushes dropped → 220,830 settled rungs / 2,751 events / 2,751 unique gids; y ones 113,038 mean 0.511878; PT dates 2024-08-24..2026-12-05) are all null with 0/3 shape criteria met and 0 promotions: `look1_rung_distance` n=158,888 ΔBrier +0.0000638872 [−0.0000163488, +0.0001468088] (raw p 0.149925, Holm p 0.434783, both folds worse), `look2_cross_book_dispersion` n=98,550 ΔBrier +0.0000753217 [−0.0000232195, +0.0001774056] (raw p 0.144928, Holm p 0.434783, fold signs opposite), `look3_key_number_rung` n=158,888 ΔBrier +0.0000015930 [−0.0000022794, +0.0000056124] (raw p 0.414793, Holm p 0.434783, fold signs opposite); leakage |corr(factor,y)| 0.012791/0.004414/0.012743, 0 failed fits max |grad| 4.157909e-12, score-table validation 314/314 with 0 mismatches, 267/267 verification checks PASS pre- and post-register, 416,326 exposed bookmaker-close-proxy test rows across 3 looks (1,834 unique test games), 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: comparator is the closing bookmaker consensus on the NCAAF alternate-spread ladder, not a Kalshi ask or executable price; all outcomes settled before PREREG; factors public and already priced; 18th consecutive null/harm on the closing-consensus family; a null calibration fact on a fresh proxy panel, not proof about Kalshi prices; confidence: moderate)
