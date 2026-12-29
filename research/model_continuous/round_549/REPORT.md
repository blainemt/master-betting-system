# Round 549 report — zero-refit real-ask shadow validation on the newly settled Dec 26, 2026 PT forward-tracker slice (NBA props + NHL player points)

**Date:** 2026-12-27 PT (work written mostly 2026-12-26 23:50 PT)
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (3) — **prospective post-Dec-18 real-ask shadow validation** of the frozen `engine/shadow_fixes.py` rules on the newly settled Dec 26, 2026 PT forward-tracker slice.
**Status:** PARTIAL — **1,265 exposed real-Kalshi ticker-sides / 1,265 contracts / 19 games / 1 PT date** scored; **0 held-out OOS, 0 prospective legs, 0 promotions**.

## Strongest counterargument to this result (lead)

Read everything below as a **small, exposed, single-date diagnostic**, not as an out-of-sample test or an edge.

1. **Exposed, not OOS.** The 19 games settled on 2026-12-26 PT *before* [PREREG.md](PREREG.md) was written at 23:50 PT that night. Outcomes were visible to the rules only after the freeze, but the date is exposed, and all 3 registered looks are exposed real-Kalshi comparisons. There is no held-out OOS and no prospective leg.
2. **One PT date, 19 games, tracker-selected legs.** The cohort is what `forward_tracker/log.jsonl` chose to log (6,154 pre-tip rows → 1,281 dedup legs), not the full board. Game-cluster bootstrap resamples only **8 NBA games** and **11 NHL games**; intervals with 8–11 clusters are unreliable, and any per-date inference is null (1 date).
3. **The one positive finding is harm, not help.** Only `fbq029_nba_all` rejects zero, and it says the frozen FBQ-029 NBA shadow calibration is **worse** than the live served `model_p` on this slice (+0.002230 Brier, Holm p 0.00774). That replicates round 532's NBA harm (+0.001724) and contradicts round 539's small null-ish improvement (−0.002141), so FBQ-029 NBA looks unstable-to-harmful rather than useful. FBQ-188 is null here (CI spans 0) after being slightly worse on both Dec 25 slices.
4. **No rule beat the ask after fees.** Pooled ROI at Kalshi ceil fee is −1.31% [−4.46%, +1.44%], NBA −1.66%, NHL −0.13%. The live model is already close to the ask on this slice (NBA hit 0.838477 = mean ask 0.838477; NHL hit 0.843003 vs mean ask 0.829522).

## Queue assignment check

- CURRENT 9 stays **OPEN / WAITING** (no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/`).
- CURRENT 10 stays **OPEN / WAITING** (no newly established eligible live-clock capture).
- P1 is locked **BLOCKED** and was **not** picked; P2–P6 and CURRENT 4/5/6/8/13/14/15/19 are DONE, BLOCKED or time-gated.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **Prospective Dec 26 PT validation was newly scoreable** via the forward-tracker log + final Dec 26 ESPN box scores in `data/raw/grading/`. `research/forward_tracker/results.jsonl` still ends at Dec 25 PT (0 `26DEC26` rows). No earlier round scored any 2026-12-26 PT leg (round 545 explicitly excluded Dec 26–27 as unsettled), so ticker overlap with prior scored panels is **0 by date construction**.
- `research/model_continuous/round_549/` had partial work from the earlier attempts in this round: PREREG, extraction script + cohort CSV (`legs_dec26.csv`, 1,281 legs) and the scoring worker were already on disk, but two Agent37 runs had failed (attempt 1: worker read `dec26_legs.csv` instead of the uploaded `legs_dec26.csv`; attempt 2: `pyarrow` was missing from the remote pip list). This round fixed the submit inputs and ran the scoring worker on Agent37 (batch `b4c799b42d9941c78f852b5d1c958e83`, succeeded, job 10.6 s, cost $0.00106).

## What was tried

Per [PREREG.md](PREREG.md), all numbers re-checked by `verify_round549.py` (**60/60 checks PASS**):

- **Cohort (read-only extraction, `extract_549.py`):** `research/forward_tracker/log.jsonl` rows containing `26DEC26` (6,154 pre-tip rows; 0 seed/import rows, 0 post-tip rows) → last pre-tip row per `(ticker, side)` → **1,281 dedup legs / 1,281 unique tickers** → settle from final ESPN box scores in `data/raw/grading/` using the rule validated in PREREG (NBA Dec 25 results 719/719, NHL `KXNHLPTS` 1,653/1,654) → **16 non-participant DNP/scalar legs excluded** (7 distinct players: 10 NBA Anthony Davis legs + 6 NHL legs) → **1,265 settled binary legs**.
- **Final cohort:** **1,265 legs / 19 games / 1 date (2026-12-26 PT)**. NBA 972 across 8 games (rebounds 276, points 261, threes 251, assists 184); NHL `player_points` 293 across 11 games. Sides: NO 913 / YES 352. Ask 0.49–0.99; `model_p` 0.4402–0.9499. `model_p >= 0.95`: **0** legs (so the GH-008 p≥0.95 band is empty by input).
- **Frozen rules:** exact MR-60 / round-532 / round-539 zero-refit evaluations from `engine/shadow_fixes.py`; GH-008 gate refit only on `fs_nba_base.parquet` seasons 2023-24..2025-26 (223,073 train rows, 16 cells fitted), zero refit on Dec 2026. 2,000-draw game-cluster bootstrap (seed 20261222), Holm across the 3 looks.
- **Disclosed preflight discrepancy:** PREREG's preflight line listed `model_p >= 0.80`: 764 and `>= 0.90`: 315; those counts were computed on all 1,281 dedup legs. On the 1,265 settled-binary cohort the counts are **754** and **313** (10 and 2 of the excluded DNP legs sat in those bands). The registered look definition ("all settled legs, 0.80 <= model_p <= 0.99") is unchanged; the actual look n is 754.
- **Look ledger:** capacity checked before scoring (existing 0 / planned 3); 3 rows registered under new sample `shadow_fixes_post_dec26_2026` (round 549) after scoring. `look_ledger.py --render` currently crashes on 24 pre-existing legacy rows with degenerate `[0, 0]` CIs, so `LOOK_COUNTS.md` was not refreshed by this round.

## Results (exposed real-Kalshi asks; 1,265 legs / 19 games / 1 date)

Positive ΔBrier = shadow rule worse than the live served `model_p`. CIs are 2,000-draw **game-cluster** bootstrap 95% intervals (8–11 clusters; unstable, see lead).

### Registered looks (3, Holm; sample `shadow_fixes_post_dec26_2026`)

| Look | n | games | ΔBrier shadow − model [95% CI] | raw p | Holm p |
|---|---:|---:|---|---:|---:|
| `fbq188_pooled_p080_099_dBrier_vs_model` | 754 | 19 | +0.000117 [−0.001443, +0.001395] | 0.874 | 1.000 |
| `fbq029_nba_all_dBrier_vs_model` | 972 | 8 | **+0.002230 [+0.000759, +0.003669]** | 0.00258 | **0.00774** |
| `fbq029_nhl_all_dBrier_vs_model` | 293 | 11 | +0.000402 [−0.001882, +0.002327] | 0.715 | 1.000 |

- **FBQ-188 / FBQ-202 (80–99% band, pooled):** null. By sport: NBA n=565 ΔBrier +0.000023 [−0.001704, +0.001460] (hit 0.883186 vs mean ask 0.893699); NHL n=189 ΔBrier +0.000401 [−0.002606, +0.002702] (hit 0.910053 vs mean ask 0.885608).
- **FBQ-029 NBA:** shadow calibration is **significantly worse** than the live model (Brier 0.134578 vs 0.132348; ΔLL +0.006392 [+0.000666, +0.011470]; mean shadow 0.785527 vs mean model 0.813341; hit 0.838477). This matches round 532 (Dec 25 forward tracker: +0.001724 [+0.000781, +0.002926]) and differs from round 539 (Dec 25 residual quote-log YES sides: −0.002141 [−0.004655, +0.000111], non-significant).
- **FBQ-029 NHL:** null (Brier 0.124412 vs 0.124010; ΔLL +0.002782 [−0.005837, +0.009820]).
- **Overall performance vs ask (live model):** pooled hit **0.839526** vs mean ask **0.836403**, mean model 0.819081, ROI ceil **−0.013075 [−0.044557, +0.014442]** (continuous −0.006945). NBA hit 0.838477 vs ask 0.838477, ROI −0.016591 [−0.051977, +0.014719]. NHL hit 0.843003 vs ask 0.829522, ROI −0.001294 [−0.060690, +0.046335]. By market: rebounds −3.34% ROI, points −2.49%, assists −0.43%, threes +0.12%, NHL points −0.13%.

### Other frozen rules (descriptive; none registered this round)

- **GH-008 (Venn-Abers conformal gate):** untestable as a gate — **0 of 972 NBA legs accepted** (no `gated_ceil` rows in any band). p≥0.95 band n=0; ast+reb p 0.90–0.95 n=100 ΔBrier +0.000028 [−0.002192, +0.002119]; ast+reb overall n=460 ΔBrier −0.000779 [−0.002516, +0.001325]; all-NBA unfiltered overall: assists n=184 −0.002508, rebounds n=276 +0.000374, points n=261 −0.000597, threes n=251 +0.002505.
- **GH-010 NCAAB:** 0 rows (no NCAAB legs in this slice).
- **FBQ-191 +5pp adverse-selection veto:** pooled kept n=1,132, hit 0.857774 vs mean ask 0.851060, ROI −0.8131%; vetoed n=133, hit 0.684211 vs mean ask 0.711654 (vetoed legs underperformed by 2.74 pp, so the veto would not have helped). NBA kept 877 hit 0.852908 vs ask 0.851927; NHL kept 255 hit 0.874510 vs ask 0.848078.
- **FBQ-048 date-latent copula pseudo-tickets (1 date, 19 games):** K=5 38 pseudo-tickets, realized hit 1.0 (all ≥0.90 tails won), mean p independence 0.685387 vs copula 0.691267, ΔBrier −0.003772; K=10 38 pseudo-tickets, hit 1.0, mean p 0.470006 vs 0.487713, ΔBrier −0.018559. Single-date, descriptive only.
- **FBQ-190 NBA same-player pts+tpm main lines:** OO n=52, realized joint 0.653846 vs independence ask product 0.635069 (lift 1.0296), FBQ-190 joint 0.764423 (Brier 0.237871 vs 0.225325 independence); UU n=84, realized 0.714286 vs ask product 0.599796 (lift 1.1909), FBQ-190 joint 0.730611 (Brier 0.213842 vs 0.229145).
- **FBQ-197 Venn-Abers width q80 fallback (NBA p≥0.80, n=565):** kept 452 ΔBrier +0.000821 [−0.002590, +0.003408], ROI −2.7668%; abstained 113 ΔBrier −0.000200 [−0.009058, +0.005159].
- **Blocked/non-joinable unchanged:** FBQ-092/106/107, FBQ-112/134, FBQ-128, FBQ-159, FBQ-196 need fields or sports absent from `forward_tracker/log.jsonl`.

### Cross-slice stability (exposed real-Kalshi, all dates)

| Slice | n | FBQ-188 pooled ΔBrier | FBQ-029 NBA ΔBrier |
|---|---:|---|---|
| Dec 25 forward tracker (r532) | 725 (NBA) | n=386 +0.001484 (worse) | +0.001724 (worse) |
| Dec 25 residual quote-log YES (r539) | 269 | n=11 +0.001616 (worse) | n=184 −0.002141 (CI crosses 0) |
| **Dec 26 forward tracker (r549)** | **1,265** | **n=754 +0.000117 (null)** | **n=972 +0.002230 (worse)** |

- Direction summary: on Dec 26 the frozen FBQ-188 band filter is a wash, FBQ-029 NBA again makes the live model worse, and FBQ-029 NHL is a wash. The live model itself is close to the ask and loses slightly after fees. Nothing here supports promoting any shadow fix.
- Counts: **1,265 exposed real-Kalshi comparisons (1,265 contracts, 19 games, 1 date); 0 prospective, 0 held-out OOS, 0 clock snapshots, 0 promotions.**

## What to do next

1. **Retire FBQ-029 NBA from any promotion path** (2 of 3 real-ask slices worse, the third non-significant) or at least mark it harmful; keep FBQ-188/FBQ-029 NHL at "not shown" until more dates accumulate.
2. **Do not rescore this slice.** The look family `shadow_fixes_post_dec26_2026` is closed (3 of 3 looks used, round 549).
3. **Wait for the next settled forward-tracker date (Dec 27+)** and score the same zero-refit rules with multiple dates pooled before judging any band; single-date game-cluster CIs with 8–11 clusters should not be read as significance.
4. **GH-008 gate returns 0 accepted legs** on Dec 26 (all conformal margins wide) — check whether the gate is supposed to accept anything at all in p 0.90–0.95; if never, it is a no-trade rule, not a shadow model.
5. CURRENT 9 and CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED and was not picked.

Files: [PREREG.md](PREREG.md), [extract_549.py](extract_549.py), [legs_dec26.csv](legs_dec26.csv), [legs_dec26_meta.json](legs_dec26_meta.json), [score_549_worker.py](score_549_worker.py), [merge_round549.py](merge_round549.py), [result.json](result.json), [verify_round549.py](verify_round549.py), [verification.json](verification.json), [agent37_submit3.log](agent37_submit3.log). Look-ledger rows: `shadow_fixes_post_dec26_2026` (3 looks, round 549). Verification 60/60 checks PASS.

VERDICT_SUMMARY: PARTIAL with 3 pre-registered zero-refit exposed real-Kalshi shadow looks on the newly settled Dec 26, 2026 PT forward-tracker slice — 1,265 settled binary legs / 19 games / 1 date (NBA 972 across 8 games, NHL player points 293 across 11 games; 16 DNP/scalar legs excluded), 0 promotions — FBQ-188 pooled 80–99% n=754 ΔBrier +0.000117 [−0.001443, +0.001395] (Holm p 1.000, null), FBQ-029 NBA all n=972 ΔBrier +0.002230 [+0.000759, +0.003669] (Holm p 0.00774, shadow worse; replicates round 532 harm), FBQ-029 NHL all n=293 ΔBrier +0.000402 [−0.001882, +0.002327] (Holm p 1.000, null), pooled hit 0.839526 vs mean ask 0.836403 (ROI ceil −0.013075 [−0.044557, +0.014442]), GH-008 gate accepted 0/972 NBA legs (untestable), GH-010 NCAAB 0 rows, 60/60 verification checks PASS, 1,265 exposed real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions; confidence: high in the counts, settlement arithmetic and verification, moderate in the FBQ-029 NBA harm replication on this slice, low in any general or tradable-edge claim (one exposed PT date, 19 games, tracker-selected legs, 8–11 game clusters).
