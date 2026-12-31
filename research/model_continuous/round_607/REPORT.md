# Round 607 report — zero-refit real-ask shadow validation on the fresh never-scored 2026-12-29 PT leftover-settled real-Kalshi slice (NBA game 401910219 + NCAAB SDSUUCLA / AFAUTAH)

**Round:** 607 — model_continuous, 2026-12-30 PT.
**Sample id:** `shadow_fixes_post_dec29_qtl_residual_games_yes_2026` (3 looks, closed).
**Result:** all 3 registered looks null; 0 confirmed winners; 0 promotions. Engine, boxes, and production were not touched. Paper only.

## Strongest counterargument to this result (read first)

Every outcome is from **2026-12-29 PT and settled before PREREG**. This is an **exposed diagnostic**, not held-out OOS and not a prospective score. The slice has only **3 game clusters** (1 NBA game + 2 NCAAB games) and one date. Under the frozen bootstrap rule a cluster count below 5 returns an undefined CI and undefined raw p, so **no registered look can be a confirmed winner this round**; the point estimates are all that exist. The slice is also a **residual selection**: the 261 tickers were left out of rounds 603 and 604 only because their grading data arrived late. And the realized outcomes are extreme and non-representative: on the 2 NCAAB games, **35 of 38 YES totals hit (0.921053)** while **only 1 of 33 YES spreads hit (0.030303)**, which produces a large descriptive NCAAB ROI (+0.199495 ceil) from 2 games. That is a two-game pattern, not evidence of an edge. The pooled model-vs-ask Brier is essentially zero (−0.00052), and the NCAAB look-1 gain is against a served model that is known weak, not against the Kalshi ask. **Confidence: moderate** (arithmetic and settlement are fully verified; the statistical read is weak by design because of 3 clusters).

## What was tried

Queue order check before work: **CURRENT 9** stayed OPEN / WAITING (no unioned historical-tier ledger exists); **CURRENT 10** stayed OPEN / WAITING (no eligible live-clock capture; Dec 28 reliability refresh already exists); **P1** is locked BLOCKED and was not picked; **P2–P6** are DONE, BLOCKED or time-gated; no OPEN Scout hypothesis was scoreable on already-settled real-Kalshi per-leg data ahead of this fresh slice. This round follows the queue-top HARD RULE 2026-12-26 PT option (3) (prospective post-Dec-18 real-ask shadow validation of frozen `engine/shadow_fixes.py`) and the explicit round 606 lead: the r603/r604 excluded tickers whose grading sources now exist need a separate fresh sample.

**Cohort origin (outcome-free freeze):**
- Round 603 extracted the 2026-12-29 NCAAB QTL slice at **22:24:11 PT Dec 29** and excluded 96 tickers as `no_completed_scoreboard_event` (games 401911067, 401911344, 401926140). `data/cbb/scoreboard_20261229.json` now has mtime **06:22:19 PT Dec 30**; games 401911344 (AFAUTAH) and 401926140 (SDSUUCLA) are completed Final; 401911067 (AKRMASS) is still absent. **32 + 43 = 75** NCAAB game-line tickers.
- Round 604 extracted the 2026-12-29 NBA/NHL QTL slice at **23:14:04 PT Dec 29** and excluded 1,090 tickers. `data/raw/grading/espn_nba_401910219.json` (HOU@LAL) now exists (mtime **23:39:02 PT Dec 29**, completed `STATUS_FINAL` — 25 minutes after r604 extraction). **186** NBA player-prop tickers. The other missing grading files (NBA 401910214/15/16; NHL 401893024/25/26/27) are still absent, and the 35 `unmatched_player` tickers stay excluded under the frozen rules.
- **261 candidate tickers** (186 NBA + 75 NCAAB), 0 overlap with any other round's `legs*.csv` / `events*.csv`, 0 overlap with r603's 1,707 scored rows or r604's 1,322 scored rows. `forward_tracker/log.jsonl` membership 166/261.

**Settlement (frozen mappers unchanged):** NBA via round 604 boxscore mapper on `espn_nba_401910219.json`; NCAAB via round 603 scoreboard mapper on `scoreboard_20261229.json`. 13 NBA tickers excluded `dnp_or_empty_stats`. 0 contract scalar/void excluded. 0 cross-check conflicts; **248/248 settled legs agree** with `forward_tracker/results.jsonl` and/or `chalk_capture/data/settled.jsonl` binary results.

**Mapper validations:** round 604 mapper re-settled **1,322/1,322** of round 604's own settled legs with **0 mismatches**; round 603 mapper re-settled **1,707/1,707** of round 603's settled legs with **0 mismatches**.

**Cohort profile (from `extract_607_meta.json` / `legs_dec29_qtl_residual_games_yes.csv`):**
- 261 candidates → **248 settled binary YES legs** (173 NBA + 75 NCAAB), 3 games (1 NBA + 2 NCAAB), 1 PT date.
- NBA: assists 35, points 42, rebounds 44, threes 52; models `nba-p0-cv-selected|v3_glm` 87 / `|v3_glm_empirical` 86.
- NCAAB: total 38, spread 33, moneyline 4; all `ncaab_shadow:cbb_track_travel_v1_2026-11-30`.
- `y` ones 115, mean 0.463710; ask 0.02–0.99; `model_p` 0.01–0.986278; tracker 158 / non-tracker 90.
- Bands: p<=0.50 154, 0.50<p<=0.80 64, 0.80<p<=0.90 17, p>0.90 13; 0.80<=p<=0.99 30.

## Results (all numbers from `result.json`, independently recomputed in `verify_607.py` on Agent37 — **259/259 checks PASS**)

Registered looks (zero refit; 2,000-draw game-cluster bootstrap seed 20261308; Holm across 3; CI and raw p are **undefined** because there are only 3 game clusters, k < 5):

| Look | n | ΔBrier (shadow − model) | 95% CI | raw p | Holm p | Winner |
|---|---:|---:|---|---|---|---|
| `gh010_ncaab_all_dBrier_vs_model` | 75 | **−0.006533** | undefined | undefined | 1.0 | no |
| `fbq029_nba_all_dBrier_vs_model` | 173 | **+0.001015** | undefined | undefined | 1.0 | no |
| `fbq188_pooled_p080_099_dBrier_vs_model` | 30 | **+0.005464** | undefined | undefined | 1.0 | no |

Look detail:
- **Look 1 (GH-010 NCAAB, n=75):** shadow Brier 0.202529 vs model 0.209062 vs ask 0.211572; shadow LL 0.580231 vs model 0.607109 vs ask 0.599297 (ΔLL −0.026878); mean shadow 0.417868 vs model 0.424516. It improves Brier vs the served model by 0.006533 on 2 NCAAB games, but the CI is undefined and it is not a registered winner.
- **Look 2 (FBQ-029 NBA, n=173):** shadow Brier 0.167360 vs model 0.166345 vs ask 0.166001; ΔLL +0.001851; mean shadow 0.394364 vs model 0.399926. Slightly worse than the served model on 1 game.
- **Look 3 (FBQ-188/202 pooled 80–99%, n=30):** shadow Brier 0.039882 vs model 0.034418 vs ask 0.039320; mean shadow 0.864394 vs model 0.894603. Worse than the model both pooled and per sport (NCAAB n=12 +0.005673; NBA n=18 +0.005324).

Descriptive (not registered):
- Pooled (n=248): hit **0.463710** vs mean ask 0.407863 (mean model 0.407363); model−ask Brier **−0.00052** (CI undefined), LL +0.001076; ROI at Kalshi ceil fee **+0.095551** (CI undefined), continuous +0.107999.
- NCAAB (n=75): hit 0.506667 vs mean ask 0.406800; model−ask Brier −0.002510; ROI ceil +0.199495. NBA (n=173): hit 0.445087 vs mean ask 0.408324; model−ask Brier +0.000344; ROI ceil +0.050621.
- By market: NCAAB total hit 0.921053 (n=38 mean ask 0.520526), NCAAB spread hit 0.030303 (n=33 mean ask 0.263939), NCAAB moneyline hit 0.5 (n=4); NBA rebounds model−ask Brier +0.024174, NBA points −0.020845.
- FBQ-191 veto: kept 194 hit 0.453608 vs vetoed 54 hit 0.500000 (veto rate 0.2177).
- FBQ-048 pseudo-tickets K=5/10: 0 (only 3 games on one date).
- FBQ-190 NBA pts+tpm OO pairs: n=11, empirical lift 1.4027, Brier ind 0.229500 vs FBQ-190 0.218308 (1 game).
- Non-joinable blockers unchanged: GH-008 / FBQ-197 (historical fit input absent), FBQ-092/106/107/112/128/134/159/196.

## What this means

- The frozen shadow-fix rules did not earn a confirmed winner on this slice. With only 3 game clusters the registered CI/p are undefined by construction, so the round is **null**; no promotion is possible or made.
- GH-010 again reduced Brier against the weak served NCAAB model (−0.006533 here; −0.014119 in round 603 on a different Dec 29 slice), but on 2 games and without a defined CI this is a calibration-toward-market observation, not an edge over executable Kalshi prices. The pooled model is essentially tied with the ask in Brier (−0.00052) and slightly worse in log loss (+0.001076).
- The large descriptive pooled ROI (+0.095551) comes mostly from the 2-game NCAAB total/spread split and is not trustworthy: the CI is undefined and the selection is a late-graded leftover subset.

## What to do next

1. Do **not** rescore this sample (`shadow_fixes_post_dec29_qtl_residual_games_yes_2026`, 3/3 looks used). Do not promote anything.
2. Wait for **settled Dec 30+ real-Kalshi QTL/tracker slices** and score only genuinely new tickers. The Dec 30 QTL snapshots (newest `snap_20261230T0530Z`) are pre-tip quotes for unplayed games.
3. The remaining late-graded leftovers (NBA 401910214/15/16 and NHL 401893024/25/26/27, 869 r604-excluded ticks) need their own separate fresh samples once grading files exist — not this sample.
4. CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 remains locked BLOCKED. Round 450 CBB capture stayed sealed; Nov 29 holdout adds 0 held-out OOS.
5. Paper only: no bets, orders, RFQs, spending, production edits, or live-DB writes.

## Verification and cost

- Independent off-box verification on Agent37: **259/259 checks PASS** (`verification.json`; `agent37_verify2/000/output/verification.json`). Re-implemented the GH-010, FBQ-029 NBA, and FBQ-188 parameters without calling the shadow functions, recomputed all registered effects, descriptives, bands, markets, tracker split, FBQ-191, FBQ-048, FBQ-190, and ledger rows.
- Off-box runs: scoring submit (1 succeeded), verification attempt 1 (failed on a verifier check bug: moneyline NaN line and None-effect ledger row format), verification attempt 2 (1 succeeded). Estimated cost ≈ **$0.000647** ($0.00021553 × 3 remote runs; no local heavy compute).
- Files: `PREREG.md`, `extract_607.py`, `extract_607_meta.json`, `legs_dec29_qtl_residual_games_yes.csv`, `score_607_worker.py`, `verify_607.py`, `merge_round607.py`, `result.json`, `verification.json`, `ledger_rows_607.json`, `agent37_run/`, `agent37_verify/` (failed), `agent37_verify2/` (passed). Ledger rows registered in `research/model_continuous/LOOK_LEDGER.jsonl`.

VERDICT_SUMMARY: PARTIAL with 3 pre-registered zero-refit exposed real-Kalshi shadow-fix looks on the fresh never-scored settled 2026-12-29 PT leftover slice (261 r603/r604 excluded candidate tickers now gradable → 248 settled binary YES legs / 248 tickers / 3 games [1 NBA HOU@LAL 173 + 2 NCAAB SDSUUCLA/AFAUTAH 75] / 1 date; 13 excluded dnp; y ones 115 mean 0.463710; ask 0.02–0.99; model_p 0.01–0.986278; 0 overlap with prior scored legs; mapper validations 1,322/1,322 and 1,707/1,707 with 0 mismatches; 248/248 contract cross-check agreement) — all 3 looks null with undefined CI/raw p because only 3 game clusters (Holm 1.0): `look1 gh010_ncaab_all_dBrier_vs_model` n=75 ΔBrier −0.006533 (shadow Brier 0.202529 vs model 0.209062 vs ask 0.211572), `look2 fbq029_nba_all_dBrier_vs_model` n=173 ΔBrier +0.001015 (shadow Brier 0.167360 vs model 0.166345), `look3 fbq188_pooled_p080_099_dBrier_vs_model` n=30 ΔBrier +0.005464 (shadow Brier 0.039882 vs model 0.034418); pooled hit 0.463710 vs mean ask 0.407863, model−ask Brier −0.00052, ROI ceil +0.095551 [CI undefined]; 259/259 verification checks PASS, 0 confirmed winners, 0 promotions, 0 prospective legs, 0 held-out OOS, 0 clock snapshots; lead counterargument: all outcomes settled before PREREG, only 3 game clusters make every CI/p undefined, the slice is a residual late-graded selection and the 2-game NCAAB totals/spreads hit split is extreme and non-representative, so this is a null exposed check, not an edge; confidence: moderate
