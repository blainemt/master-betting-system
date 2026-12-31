# Round 617 — Fresh multi-season NBA + NHL `alternate_spreads` close-ladder walk-forward (all 3 looks null, 0 promotions)

- Round folder: `research/model_continuous/round_617/`
- Preregistration: `PREREG.md` (written 2026-12-30 ~17:52 PT, after an outcome-free preflight, before any outcome join or model fit)
- Sample id: `oa_hist_alt_spreads_microstructure_multi_season_wf_2024_2026` (3 looks, closed)
- Compute: off-box on Agent37 via `research/model_researcher/cos108_offload.sh` (CoS-108/CoS-111); local box used only for light read-only checks.

## Lead counterargument: this is not a real-Kalshi result

The comparator is the closing **bookmaker consensus** on each leg of a historical `odds_api_historical` alternate-spread ladder (median no-vig implied probability over the median book price at each rung), not a Kalshi ask or an executable price. Every outcome was already settled in the historical tape before this round started, and the 3 factors (rung distance from main line, cross-book dispersion at the rung, whole-number vs half-number rung) are public microstructure features that a sharp closing market has already priced. There are **0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS rows, and 0 clock snapshots** in this round. Even a positive ΔBrier here would be a calibration fact about a bookmaker-close proxy, not an edge over Kalshi.

On top of that the panel is a **closing-consensus walk-forward family** that has now produced 17 consecutive null or harm rounds (rounds 552, 556–559, 588, 590, 613–616 and this one); the prior on a fresh factor in this family is strongly null, and the results below match that prior.

## What I tried

Queue order on 2026-12-30 (~17:24 PT): CURRENT 9 and CURRENT 10 are OPEN/WAITING (no data); P1 is locked BLOCKED; P2–P6 are DONE/BLOCKED; no fresh settled real-Kalshi per-leg slice exists on disk (`forward_tracker` results end `26DEC29`, 0 `26DEC30` rows; Dec 30 games unplayed at the ~17:08 PT quote-log snapshot). So this is queue order step 5 (fresh multi-season walk-forward / closing-consensus panel), following round-590 (`alternate_totals`) and round-588 (NFL `alternate_spreads`).

I built a never-scored multi-season NBA + NHL `alternate_spreads` close-ladder panel from `data/odds_api_historical/event_odds/sport={nba,nhl}/kind=close_alts`, PT dates in [2024-09-01, 2026-09-01):

- **Outcome-free extract** (`extract_617.py`, 114.4 s): NBA 3,039 files → 1,076,708 rows / 2,643 events / 7 books; NHL 3,340 files → 142,160 rows / 2,792 events / 7 books; total 1,218,868 rows / 5,435 events (`alt_spreads_617_extract.parquet`, 17.1 MB).
- **Outcomes** (`build_outcomes_617.py`): NBA 2,432 window games from batch19 `nba_games.parquet`, NHL 2,624 from `round_598/panel_598.csv.gz`; 0 duplicate/conflict rows. Score validation: NBA 2,432/2,432 agree, NHL 2,428/2,428 agree, **0 mismatches**.
- **Outcome-free preflight** (`preflight_617.py`, off-box, 200 s): 601,858 book-pair rows → **203,187 consensus rungs / 5,435 events**; whole-rung share 0.288631; dispersion non-missing 143,712 rows (all 5,435 events have ≥1 rung with n_books≥2); PT dates 2024-10-04..2026-06-14; match coverage 5,057 matched / 378 unmatched (playoffs) / 0 ambiguous / 0 unmapped.
- **Preregistered 3 zero-refit looks** (all factors defined per-rung from the closing ladder only):
  1. `look1_rung_distance` — |rung − main_rung|, where main_rung is the consensus rung closest to p_raw 0.5.
  2. `look2_cross_book_dispersion` — cross-book dispersion (std of book no-vig probabilities) at the rung, rows with n_books ≥ 2.
  3. `look3_whole_number_rung` — integer vs half-number rung indicator.
- **Model**: per fold, logistic `y ~ 1 + logit(p_raw) + z_rung + I(sport == nhl)` baseline vs challenger adding that look's z-scored factor; chronological folds: fold 1 train <2025-09-01 → test 2025-09-01..2025-12-31; fold 2 train <2026-01-01 → test 2026-01-01..2026-08-31. Cluster bootstrap 2,000 draws by `sport:gid`, seeds 20261742/43/44, Holm across 3. Shape criterion: ΔBrier<0, CI upper<0, Holm<0.05, both folds negative. Leakage guard |corr(factor,y)|<0.25 pooled and per sport.

## Exact counts in the scored panel

- 5,435 events → 5,057 matched (NBA 2,433; NHL 2,624) → 188,724 panel rows before push handling → **2,855 pushes dropped** → **185,869 settled rungs / 5,057 events / 5,056 unique gids** (1 multi-event gid) → y ones 92,132 (mean 0.495682); PT dates 2024-10-04..2026-04-16; NBA 157,252 rows, NHL 28,617 rows.
- Test rows across the 3 looks: **263,018** (98,171 + 66,676 + 98,171), **2,524 unique test games**; folds: 1,109 (fold 1) + 1,415 (fold 2).
- 0 failed fits; max |grad| 3.780087e-12; leakage |corr(factor,y)|: rung_distance 0.009511 (NHL 0.053082), disp 0.012628, is_whole_rung 0.004845.

## Results (all exposed bookmaker-close-proxy; all null; 0/3 shape criteria)

| Look | n (games) | Brier base → chal | ΔBrier [95% CI] | raw p | Holm p | ΔLL [CI] | folds ΔBrier |
|---|---|---|---|---|---|---|---|
| `look1_rung_distance` | 98,171 (2,524) | 0.15788483 → 0.15785829 | −0.00002654 [−0.00008656, +0.00003226] | 0.408796 | 0.817591 | −0.00012742 [−0.00029953, +0.00003871] | −0.00000706 / −0.00003983 |
| `look2_cross_book_dispersion` | 66,676 (2,524) | 0.16888296 → 0.16892753 | +0.00004456 [−0.00001456, +0.00010104] | 0.134933 | 0.404798 | +0.00009477 [−0.00004051, +0.00023154] | +0.00001881 / +0.00006144 |
| `look3_whole_number_rung` | 98,171 (2,524) | 0.15788483 → 0.15788192 | −0.00000291 [−0.00001841, +0.00001348] | 0.740630 | 0.817591 | −0.00002225 [−0.00005809, +0.00001462] | −0.00000005 / −0.00000486 |

- `look1`: naïve p_raw Brier 0.15796313; both fold ΔBrier negative but small, CI crosses 0, Holm 0.82; training slopes −0.0366 / −0.0330. Toothless.
- `look2`: challenger is **worse** in both folds (+5.0e-5 Brier overall), CI crosses 0; high-dispersion tercile hit 0.483915 vs mean base 0.493060.
- `look3`: effect is ~3e-6 Brier, CI crosses 0; no shape criterion met.
- 0 promotions; sizes: leakage |corr| max 0.053 (NHL rung_distance), 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS.

## Verification

- Independent off-box verifier (`verify_617.py`) re-reads the extract, re-derives book-pairs and consensus rows, re-derives the scores/outcomes and folds, re-fits, re-runs the 2,000-draw cluster bootstrap and Holm, and checks result.json, meta, predictions, panel rows and ledger rows.
- First verifier pass (`agent37_verify/000`) flagged 2 of 278 checks: `row_match_main_rung` and `row_match_rung_distance` (detail 3.5). Cause, confirmed by an off-box diagnostic (`diag_617.py`, `agent37_diag/000`): **26 of 5,435 events** have two rungs that are exact symmetric ties at floating precision (p_raw around 0.5, e.g. rung −1.5 vs +2.0 equal |p_raw−0.5| to ~1e-8). The frozen pre-PREREG preflight panel resolved those ties via its float32 odds arithmetic; the float64 verifier rebuild picked the other tied rung on those 26 events. This is an exact-tie artifact at ~1e-8, only on 26/5,435 events; it was found after scoring, not used to select any look, and all 3 looks are null with or without it. I froze the definition as executed and changed the verifier to check consensus and factors against the **pre-PREREG outcome-free panel** (`panel_617.parquet`) with a 1e-6 tolerance and a tie-equivalence check (frozen main_rung's |p_raw−0.5| equals the float64 minimum to <1e-6), plus exact checks that the frozen panel satisfies the PREREG factor rule from its own p_raw.
- Re-run (`agent37_verify2/000`, prepared): **301/301 checks PASS**. `merge_round617.py --register` added the 3 looks to `LOOK_LEDGER.jsonl` under the sample. Final re-run on the registered rows (`agent37_verify3/000`): **301/301 checks PASS, 0 fail**; verification.json copied to `research/model_continuous/round_617/verification.json`.
- Compute cost (Agent37 est.): preflight $0.00105936, scoring $0.00084749, diag $0.00084749, verify1 $0.00127123, verify2 $0.00169498, verify3 $0.00148311; total $0.00720366.

## Plain-English conclusion and next steps

This was a clean, pre-registered, outcome-free extract → preflight → freeze → score → independent verify walk-forward on a fresh never-scored NBA+NHL alternate-spread close-ladder panel, and **all 3 microstructure factors are null** (none improves Brier out of sample; the dispersion one is slightly worse in both folds; rung-distance tiny and non-significant; whole-number ~zero). Nothing was promoted and production was not touched.

Do not rescore this sample. Do not add `rung_distance`, `disp`, or `is_whole_rung` to a closing alternate-spread consensus. Remaining untested closing-tape avenues are thin (MLB 2024 partial month only, NCAAB alt ladders lack a matching outcome source); the higher-value next step is a genuinely **fresh real-ask cohort**: wait for the first settled Dec 30+ PT QTL/forward-tracker slice and score only genuinely new tickers; until then, prefer a different question over another closing-consensus factor.

VERDICT_SUMMARY: PARTIAL — 3 pre-registered zero-refit exposed bookmaker-close-proxy looks on the fresh multi-season NBA+NHL `alternate_spreads` close-ladder panel (1,218,868 extract rows / 5,435 events → 203,187 consensus rungs → 5,057 matched → 2,855 pushes dropped → 185,869 settled rungs / 5,056 unique gids; test rows 263,018 across 3 looks) are all null with 0/3 shape criteria met and 0 promotions: `look1_rung_distance` n=98,171 ΔBrier −0.00002654 [−0.00008656, +0.00003226] (raw p 0.408796, Holm p 0.817591, both folds negative), `look2_cross_book_dispersion` n=66,676 ΔBrier +0.00004456 [−0.00001456, +0.00010104] (raw p 0.134933, Holm p 0.404798, both folds worse), `look3_whole_number_rung` n=98,171 ΔBrier −0.00000291 [−0.00001841, +0.00001348] (raw p 0.740630, Holm p 0.817591), leakage |corr| ≤0.053, 0 failed fits, score validation 0/4,860 mismatches, 301/301 verification checks PASS, 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: comparator is the closing bookmaker consensus on the alternate-spread ladder, not a Kalshi ask or executable price; all outcomes were settled before PREREG; 26/5,435 events have exact symmetric p_raw ties resolved by the frozen float32 preflight arithmetic; factors are public and already priced; 17th consecutive null/harm on the closing-consensus family; a null calibration fact on a fresh proxy panel, not proof about Kalshi prices; confidence: moderate)
