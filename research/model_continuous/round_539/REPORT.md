# Round 539 report — zero-refit real-ask shadow validation on the residual settled Dec 25, 2026 PT real-Kalshi slice never scored by rounds 532 or 534

**Date:** 2026-12-26 PT
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (3) — **prospective post-Dec-23 real-ask shadow validation** of the frozen `engine/shadow_fixes.py` rules on the residual `26DEC25` quote-log tickers that were never scored by round 532 (forward-tracker Dec 25) or round 534 (quote-shock/Test-B tickers).
**Status:** PARTIAL — **269 exposed real-Kalshi ticker-sides / 269 contracts / 8 games / 1 PT date** scored after a documented both-sides void-and-correction; **0 held-out OOS, 0 prospective legs, 0 promotions**.

## Strongest counterargument to this result (lead)

This slice cannot support a general claim, and the first pre-registered run was void. Two facts decide how to read everything below:

1. **The residual slice is small and heavily selected, not random.** It is **one PT date** (Dec 25, 2026), **8 games** (5 NBA + 3 NFL), and it contains only the quote-log tickers left after removing every forward-tracker Dec 25 ticker and every round-534 ticker. Those residual contracts skew to longshot YES sides: mean ask **0.327**, model mean **0.357**, actual hit **0.167** (45/269), and 215 of 269 legs sit at `model_p <= 0.50`. Both the model and the market are overconfident on this slice, with the model slightly more overconfident than the ask. The slice says almost nothing about the tracker's chosen legs (which round 532 scored: hit 0.817 vs mean ask 0.830).
2. **The first pre-registered cohort was voided and the correction was written after outcomes were opened.** `quote_time_log` records **both sides of every contract**, so the original `(ticker, side)` cohort was 537 rows = both YES and NO of 269 contracts (pooled hit 0.499 by construction). That first run (`shadow_fixes_post_dec25_residual_2026`) is void per [PREREG_CORRECTION.md](PREREG_CORRECTION.md) and preserved in `result_bothsides_void.json`; the corrected cohort keeps one canonical side per contract (`side == 'yes'`, 269 rows) under `shadow_fixes_post_dec25_residual_yes_2026`. Because outcomes were already seen during the void run, this is a **corrective exposed diagnostic**, not a fresh pre-registered test.

Two of the three corrected looks also rest on **n = 11 legs across 4 game clusters**. Their game-cluster bootstrap p-values (`~1e-6` and `~1e-32`) are artifacts of very few clusters and tiny within-cluster variance, not credible significance. Read the signs and magnitudes, not the p-values.

## Queue assignment check

- CURRENT 9 stays **OPEN / WAITING** (no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/`).
- CURRENT 10 stays **OPEN / WAITING** (no newly established eligible live-clock capture; `live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`; last reliability refresh on disk is `reliability_2026-11-29/2026-12-18_REFRESH.md`).
- CURRENT 4 / 5 / 6 / 8 / 13 / 14 / 15 / 19 and P1–P6 are DONE, BLOCKED or time-gated. P1 is locked BLOCKED and was **not** picked.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **Prospective Dec 26 PT validation is not newly scoreable:** `research/forward_tracker/results.jsonl` (mtime 2026-12-26 02:05 PT) still ends at `26DEC25` with **0** `26DEC26` tickers; no Dec 26 PT game has settled.
- Option (3) was newly scoreable on the residual Dec 25 quote-log slice: `quote_time_log` has **1,576 tickers on `game_date_pt == 2026-12-25`**; `chalk_capture/data/settled.jsonl` finalizes **1,344** `26DEC25` tickers; 1,577 valid pre-tip `(ticker, side)` quote rows join to those settlements. Removing all **741** forward-tracker `26DEC25` tickers (covers every r532 leg) and all **566** round-534 tickers leaves **537 ticker-sides / 269 contracts**; the corrected YES-only cohort leaves **269 legs**. Overlap with MR-60 Dec 3–18, rounds 510/512/521 Dec 19–23, round 532 Dec 25 and round 534 Dec 19–25 is **0 by construction / ticker exclusion**.
- `research/model_continuous/round_539/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## What was tried

Per [PREREG.md](PREREG.md) and the correction in [PREREG_CORRECTION.md](PREREG_CORRECTION.md) (all numbers verified by `verify_round539.py`, **41/41 checks PASS**):

- **Cohort (read-only):** `research/model_continuous/quote_time_log/log/snap_*.parquet` (526 snapshots scanned) → rows with `game_date_pt == 2026-12-25`, `pregame == True`, `ask_valid == True`, `minutes_to_tip > 0`, `0 < ask < 1`, `0 < model_p < 1`, `side == 'yes'`, last snapshot by `snapshot_ts_utc` per ticker → join to finalized `26DEC25` results in `research/strategy_lab/chalk_capture/data/settled.jsonl` → drop every ticker in `forward_tracker/results.jsonl` with date code `26DEC25` (741) and every ticker in `round_534/events_testA.csv` + `legs_testB.csv` (566).
- **Final cohort:** **269 legs / 269 contracts / 8 games / 1 date (2026-12-25 PT)**. NBA 184 (5 games: threes 66, assists 48, rebounds 41, points 29); NFL 85 (3 games: spread 43, total 42). `minutes_to_tip` 3.69 / 25.02 / 26.89 (min/median/max); ask 0.02–0.99; `model_p` 0.01–0.99. All sides YES.
- **Frozen rules:** exact MR-60 / round-510/521/532 evaluations from `engine/shadow_fixes.py`, zero refit on Dec 2026; GH-008 gate refit only on `fs_nba_base.parquet` seasons 2023-24..2025-26. 2,000-draw game-cluster bootstrap (seed 20261222), Holm across the 3 looks.
- **Voided first run:** both-sides cohort n=537, hit 0.499069, mean model 0.499088, mean ask 0.506927 — degenerate by construction; 3 ledger rows under `shadow_fixes_post_dec25_residual_2026` are void.

## Results (exposed real-Kalshi asks; 269 legs / 8 games / 1 date)

Positive ΔBrier = shadow rule worse than the live served `model_p`. CIs are 2,000-draw **game-cluster** bootstrap 95% intervals (4–8 clusters; unstable, see lead).

### Registered looks (3, Holm; corrected cohort `shadow_fixes_post_dec25_residual_yes_2026`)

| Look | n | games | ΔBrier shadow − model [95% CI] | raw p | Holm p |
|---|---:|---:|---|---:|---:|
| `fbq188_pooled_p080_099_dBrier_vs_model` | 11 | 4 | **+0.001616 [+0.000813, +0.002074]** | 2.5e-06 | 5.0e-06 |
| `fbq029_nba_all_dBrier_vs_model` | 184 | 5 | **−0.002141 [−0.004655, +0.000111]** | 0.081 | 0.081 |
| `gh008_astreb_p095_100_dBrier_vs_model` | 11 | 4 | **+0.002304 [+0.001825, +0.002604]** | 1.7e-32 | 5.2e-32 |

- **FBQ-188/202 (80–99% band):** the only legs in the band are **11 high-confidence NBA YES legs** (mean model 0.96719, mean ask 0.93818); all 11 hit. The shadow transform lowers them to mean 0.94926, so it moves Brier **up** by +0.001616. Direction: shadow slightly worse; **n=11, not a general result**.
- **FBQ-029 NBA all:** n=184; shadow mean 0.30098 vs model 0.30413. ΔBrier −0.002141 with CI crossing 0 (p 0.081): no demonstrated difference. Direction: tiny non-significant improvement on overconfident low-p YES sides.
- **GH-008 ast+reb p≥0.95:** n=11 (ast 1, reb 10), all 11 hit (model mean 0.96719); the conformal Venn-Abers probability is lower (mean shadow ~0.949), so ΔBrier +0.002304. **No leg was accepted by the GH-008 ceil gate on this slice** (`gated_ceil n=0`), so the gate itself is untestable here. ast+reb pooled overall (n=89) ΔBrier +0.003437 [−0.005006, +0.014194] (CI crosses 0).
- **GH-010 NCAAB:** **0 rows** on this slice (NBA/NFL only); untestable, not registered.

### Descriptive (not registered looks)

- **Overall:** n=269, hit **0.167286** (45/269), mean ask **0.327138**, mean model **0.356801**, Brier model 0.146976, ROI with Kalshi ceil fee **−0.511029** [−0.631947, −0.401383] (continuous −0.504099). Both model and market lose badly on this longshot-YES residual set.
- **By sport:** NBA n=184, hit 0.184783, mean ask 0.322826, mean model 0.304133, ROI ceil −0.453112 [−0.605403, −0.335426]; NFL n=85, hit 0.129412, mean ask 0.336471, mean model 0.470813, ROI ceil −0.631614 (only 3 games, no game CI). The NFL game-line YES legs are heavily overconfident on the model side (0.471 vs 0.129 hit).
- **By model-p band:** `p<=0.50` n=215, hit 0.051163, mean ask 0.236698, mean model 0.284623, ROI −0.796485; `0.50<p<=0.80` n=43, hit 0.534884, mean ask 0.623023, mean model 0.561549, ROI −0.165154; `p>0.95` n=11, hit 1.000, mean ask 0.938182, mean model 0.967190, ROI +0.054650 (n=11, 4 games).
- **FBQ-191 veto:** pooled kept 177 (hit 0.197740, mean ask 0.347514, ROI −0.453808) vs vetoed 92 (hit 0.108696, mean ask 0.287935, ROI −0.642218); vetoed legs were worse, but both sides of the veto lose to ask+fee.
- **FBQ-197 width gate:** kept n=9 (hit 1.0, mean ask 0.937778, ROI +0.0551), abstained n=2; 4 games, unstable and too small to read.
- **FBQ-048 copula:** 0 pseudo-tickets at K=5 and K=10 (one date, 8 games, not enough same-date games).
- **FBQ-190 NBA pts+tpm core:** OO has 17 pairs, empirical joint hit 0.0 vs mean independence ask product 0.157224 and FBQ-190 joint 0.235835 (YES-only has no NO-side UU pairs).
- **FBQ-092/106/107/112/128/134/159/196:** unchanged blockers (missing covariates / no NFL props / no live states in the quote log).

## Decision

- **No promotion, no model or production change.** This is an exposed single-date real-Kalshi diagnostic after a void-and-correction; no registered look has a stable, credible CI below 0 (and the two "significant" ones are n=11 with 4 clusters, in the *worse* direction for the shadow rule).
- Direction summary: on the residual Dec 25 slice the shadow calibrations are **not** an edge; FBQ-188/202 and GH-008 slightly worsen the small high-confidence NBA subset where the live model was already 11/11, and FBQ-029 is a small non-significant improvement on overconfident NBA low-p YES sides. The overall slice loses badly to ask+fee (−51.1% ceil ROI), consistent with both model and market overpricing longshot YES contracts here.
- Counts: **269 exposed real-Kalshi comparisons (269 contracts, 8 games, 1 date); 0 prospective, 0 held-out OOS, 0 promotions.**

## What to do next

1. **Do not rescore this residual slice.** The look family is closed: 3 void rows under `shadow_fixes_post_dec25_residual_2026` plus 3 corrected rows under `shadow_fixes_post_dec25_residual_yes_2026` (round 539).
2. **Wait for post-Dec-26 settled legs.** `research/forward_tracker/results.jsonl` still ends at Dec 25 PT; the next scoreable shadow increment is the first newly settled Dec 26+ PT slice, using the tracker's chosen legs (not both-side quote-log residual tickers).
3. **Method note for future quote-log scoring:** `quote_time_log` records both YES and NO of each contract. Any future cohort built from it must keep **one side per contract** (or the tracker-selected side) before scoring; counting both sides forces pooled hit = 0.5 and double-counts outcomes.
4. CURRENT 9 and CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED and was not picked.

Files: [PREREG.md](PREREG.md), [PREREG_CORRECTION.md](PREREG_CORRECTION.md), [score_round539.py](score_round539.py), [result.json](result.json), [legs.csv](legs.csv), [result_bothsides_void.json](result_bothsides_void.json), [verify_round539.py](verify_round539.py), [verification.json](verification.json), [score.out](score.out), [verify.out](verify.out). Look-ledger rows: `shadow_fixes_post_dec25_residual_yes_2026` (3 looks, round 539; 41/41 verification checks PASS).

VERDICT_SUMMARY: PARTIAL with 3 pre-registered (then correction-registered) zero-refit real-ask shadow looks scored on the residual settled Dec 25, 2026 PT quote-log slice after voiding a both-sides first run — 269 exposed real-Kalshi YES-side legs / 269 contracts / 8 games / 1 date (NBA 184, NFL 85) and 0 promotions — FBQ-188 pooled 80–99% n=11 ΔBrier +0.001616 [+0.000813, +0.002074] (Holm p 5.0e-06; shadow worse, 11/11 hit), FBQ-029 NBA all n=184 ΔBrier −0.002141 [−0.004655, +0.000111] (Holm p 0.081, CI crosses 0), GH-008 ast+reb p≥0.95 n=11 ΔBrier +0.002304 [+0.001825, +0.002604] (Holm p 5.2e-32; shadow worse, gated n=0), overall hit 0.167286 vs mean ask 0.327138 and mean model 0.356801 (ROI ceil −0.511029 [−0.631947, −0.401383]), void both-sides first run n=537 hit 0.499069 documented in PREREG_CORRECTION.md, 41/41 verification checks PASS, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions; confidence: moderate (high in the counts, arithmetic, exclusions and the void/correction record; low in any general claim because this is one exposed PT date with 8 games, a selected longshot-YES residual slice, n=11 looks on 4 game clusters, and game-cluster bootstrap p-values with 4–8 clusters are unreliable)
