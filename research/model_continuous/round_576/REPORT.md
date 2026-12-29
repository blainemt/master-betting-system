# Round 576 report — zero-refit real-ask shadow validation on the newly settled Dec 27, 2026 PT forward-tracker slice (NBA props + NHL player points)

**Date:** 2026-12-28 PT (round started ~04:40 PT; report written ~05:20 PT)
**Work item:** Queue-top HARD RULE 2026-12-26 PT option (3) / priority queue (a) — **prospective post-Dec-18 real-ask shadow validation** of the frozen `engine/shadow_fixes.py` rules on the newly settled Dec 27, 2026 PT forward-tracker slice (round-575 lead).
**Status:** PARTIAL — **1,512 exposed real-Kalshi legs / 1,507 unique tickers / 19 games / 1 PT date** scored; **0 held-out OOS, 0 prospective legs, 0 promotions**.
**Sample id:** `shadow_fixes_post_dec27_2026` (3 looks, closed).

## Strongest counterargument to this result (lead)

Read everything below as a **small, exposed, single-date diagnostic**, not as an out-of-sample test or an edge.

1. **Exposed, not OOS.** The 19 games settled on 2026-12-27 PT *before* [PREREG.md](PREREG.md) was written at ~04:55 PT 2026-12-28. Outcomes were visible to the rules only after the freeze, but the date is exposed, and all 3 registered looks are exposed real-Kalshi comparisons. There is no held-out OOS and no prospective leg.
2. **One PT date, 19 games, tracker-selected legs.** The cohort is what `forward_tracker/log.jsonl` chose to log (7,568 pre-tip rows → 1,583 dedup legs), not the full board. Game-cluster bootstrap resamples only **12 NBA games** and **7 NHL games**; intervals with 7–12 clusters are unstable, and any per-date inference is null (1 date).
3. **The only near-zero-rejecting look is harm, not help.** `fbq029_nba_all` has raw p 0.0341 and a CI above zero (+0.001661 Brier) but **fails Holm (p 0.1023)** after 3 looks. It replicates round 549's NBA harm direction (+0.002230), so FBQ-029 NBA remains unstable-to-harmful rather than useful. FBQ-188 pooled is null (CI crosses 0) and FBQ-029 NHL is null.
4. **No rule beat the ask after fees.** Pooled ROI at Kalshi ceil fee is −2.44% [−5.90%, +0.56%]; NBA −2.57% [−6.43%, +0.65%]; NHL −1.37% [−6.29%, +3.44%]. The live model is already close to the ask on this slice (pooled hit 0.822751 vs mean ask 0.828869; mean model 0.807584).

## Queue assignment check

- **CURRENT 9** stays **OPEN / WAITING** (no unioned historical-tier ledger exists in `data/`, `scripts/` or `research/codex_manager/`; do not invent one).
- **CURRENT 10** stays **OPEN / WAITING** (no newly established eligible live-clock capture; `research/model_continuous/live_clock_2026-11-29/output.json` stays `blocked_no_eligible_join`, n=0 / n_games=0 / n_ask=0). The December 28, 2026 reliability refresh already exists under `research/model_continuous/round_575/2026-12-28_RELIABILITY_REFRESH.md` (5,020 sides / 2,304 hits / 16 games; 0 newly scored sides); not reopened. See `date_checks_576.py` / `date_checks_576.json`.
- **P1** is locked **BLOCKED** and was **not** picked; **P2–P6** and CURRENT 4/5/6/8/13/14/15/19 are DONE, BLOCKED or time-gated.
- November 29 holdout: **0 qualifying held-out OOS**. Round 450 CBB capture stays sealed (not opened).
- **Fresh settled real-Kalshi slice was scoreable:** `research/forward_tracker/results.jsonl` (mtime 2026-12-28 02:08 PT) holds **1,578 `26DEC27` settled tickers**; `research/forward_tracker/log.jsonl` holds 7,568 `26DEC27` pregame rows. No earlier round scored any 2026-12-27 PT leg (no `shadow_fixes_post_dec27_2026` rows in `LOOK_LEDGER.jsonl` before this round; overlap 0 by date construction). `chalk_capture/data/settled.jsonl` still has 0 `26DEC27` lines.
- `research/model_continuous/round_576/` had no earlier PREREG / REPORT / script work; nothing was left to finish.

## What was tried

Per [PREREG.md](PREREG.md), all numbers re-checked by `verify_round576.py` (**65/65 checks PASS**; `verification.json`):

- **Cohort (read-only extraction, `extract_576.py`):** `research/forward_tracker/log.jsonl` rows whose ticker contains `26DEC27` (7,568 pre-tip rows; 0 seed/import rows, 0 post-tip rows) → last pre-tip row per `(ticker, side)` → **1,583 dedup legs / 1,578 unique tickers** → settle from **official `results.jsonl`** (`status == finalized`, `result in {yes,no}`) → **71 `void`/`scalar` legs excluded** (NBA only: points 20, rebounds 19, assists 14, threes 18) → **1,512 settled binary legs / 1,507 unique tickers**.
- **Disclosures:** (a) **5 tickers have both `yes` and `no` sides logged at the same `logged_at`** (KXNBAAST-26DEC27PHILAC-LACMSTRUSSF-2/-4/-6, LACKSANDERS4-2/-4; 10 legs); the frozen per-`(ticker, side)` selection keeps both as separate legs. (b) Settlement cross-validation against the ESPN box-score rule (round 549 rule) on the 10 of 19 games with completed grading files on disk: **860 legs checked, 860 matches, 0 mismatches** (652 legs had no completed grading box/ambiguous player on disk; those settle from `results.jsonl` only). (c) PREREG's preflight listed raw `model_p >= 0.80`: 905 and `>= 0.90`: 308 on all 1,583 dedup legs; on the 1,512 settled-binary cohort they are **865** and **299** (the 71 void/scalar legs are excluded). The registered look definition is unchanged; look 1 n = 865.
- **Final cohort:** **1,512 legs / 19 games / 1 date (2026-12-27 PT)**. NBA 1,349 across 12 games (assists 275, points 353, rebounds 387, threes 334); NHL `player_points` 163 across 7 games. Sides: NO 1,008 / YES 504. Ask 0.43–0.99; `model_p` 0.0681–0.9499. `model_p >= 0.95`: **0** legs (so the GH-008 p≥0.95 band is empty by input).
- **Frozen rules:** exact MR-60 / round-532 / round-539 / round-549 zero-refit evaluations from `engine/shadow_fixes.py`; GH-008 gate fitted only on `fs_nba_base.parquet` seasons 2023-24..2025-26 (223,073 train rows, 16 cells fitted; zero refit on Dec 2026). 2,000-draw game-cluster bootstrap (seed 20261222), Holm across the 3 looks.
- **Look ledger:** capacity checked before scoring (existing 0 / planned 3 / remaining 3); 3 rows registered under new sample `shadow_fixes_post_dec27_2026` (round 576) after scoring.
- **Verification note:** the first Agent37 verification attempt had 1 wrong assumption (`gh008_gated_ceil_zero` — on Dec 26 the gate accepted 0 legs, on Dec 27 it accepts 2 ceil / 3 continuous). The check was corrected to verify the actual gate outputs (p≥0.95 empty; ast+reb p 0.90–0.95 n=120; gated_ceil n=2, gated_cont n=3; gated shadow equals model), then re-run: **65/65 PASS**.
- **Off-box compute (CoS-108):** extraction was a light read-only merge (`legs_dec27.csv`); scoring ran on Agent37 (batch `059150a946f74fcb8c029a43e43a228b`, succeeded, job 5.1 s, cost $0.00148); verification ran on Agent37 (batch `f2e71f8ba78d49208228b89fdb81d693`, succeeded, 7.6 s, cost $0.00022). Total ~$0.0019. Local RAM stayed below the 3 GiB floor during the session; no heavy job ran locally.

## Results (exposed real-Kalshi asks; 1,512 legs / 19 games / 1 date)

Positive ΔBrier = shadow rule worse than the live served `model_p`. CIs are 2,000-draw **game-cluster** bootstrap 95% intervals (7–12 clusters; unstable, see lead).

### Registered looks (3, Holm; sample `shadow_fixes_post_dec27_2026`)

| Look | n | games | ΔBrier shadow − model [95% CI] | raw p | Holm p |
|---|---:|---:|---|---:|---:|
| `fbq188_pooled_p080_099_dBrier_vs_model` | 865 | 19 | −0.000603 [−0.002170, +0.000881] | 0.44047 | 0.880942 |
| `fbq029_nba_all_dBrier_vs_model` | 1,349 | 12 | **+0.001661 [+0.000032, +0.003131]** | 0.03411 | 0.102321 |
| `fbq029_nhl_all_dBrier_vs_model` | 163 | 7 | −0.000399 [−0.002271, +0.001508] | 0.67683 | 0.880942 |

- **All 3 looks are null after Holm at α = 0.05.** Look 2's CI excludes zero but its sign is **worse** (shadow makes the live model worse) and Holm p = 0.102; two prior slices had the same NBA-worse direction (round 532 +0.001724, round 549 +0.002230), one was null-ish (round 539 −0.002141 CI crosses 0).
- **FBQ-188 / FBQ-202 (80–99% band, pooled):** n=865, Brier shadow 0.103785 vs model 0.104389; hit 0.877457 vs mean ask 0.880486 (mean model 0.878034, mean shadow 0.855128); ΔLL −0.001257 [−0.009331, +0.005464]; ROI ceil −1.6495% [−4.7429%, +1.1914%]. By sport: NBA n=751 ΔBrier −0.000633 [−0.002384, +0.000947] (p 0.467); NHL n=114 ΔBrier −0.000404 [−0.003644, +0.002576] (p 0.798) — both null.
- **FBQ-029 NBA:** n=1,349, Brier shadow 0.144475 vs model 0.142813; hit 0.821349 vs mean ask 0.828510 (mean model 0.803076, mean shadow 0.775301); ΔLL +0.004711 [−0.001812, +0.009923]; ROI ceil −2.5746% [−6.4307%, +0.6548%]. Worse sign, fails Holm.
- **FBQ-029 NHL:** n=163, Brier shadow 0.125124 vs model 0.125523; hit 0.834356 vs mean ask 0.831840 (mean model 0.844895, mean shadow 0.825104); ΔLL +0.001984 [−0.005162, +0.009016]; ROI ceil −1.3707% [−6.2946%, +3.4392%]. Null.

### Overall (live served `model_p` vs ask; exposed)

- Pooled n=1,512: hit 0.822751 vs mean ask 0.828869; mean model 0.807584; Brier 0.140949; LL 0.446966; ROI ceil −2.4444% [−5.9044%, +0.5633%]; continuous −1.8426%.
- NBA n=1,349: hit 0.821349 vs ask 0.828510; mean model 0.803076; Brier 0.142813; ROI ceil −2.5746% [−6.4307%, +0.6548%].
- NHL n=163: hit 0.834356 vs ask 0.831840; mean model 0.844895; Brier 0.125523; ROI ceil −1.3707% [−6.2946%, +3.4392%].
- By model-p band: `p<=0.50` n=10 hit 0.600 vs ask 0.854, ROI −30.96%; `0.50<p<=0.80` n=637 hit 0.751962 vs ask 0.758383, ROI −3.18%; `0.80<p<=0.90` n=566 hit 0.842756 vs ask 0.856873, ROI −3.05%; `p>0.90` n=299 hit 0.943144 vs ask 0.925184, ROI **+0.82%**.
- By sport×market ROI ceil: NBA assists n=275 −0.96% [−8.14%, +6.03%]; points n=353 −1.36%; rebounds n=387 −3.53% [−7.74%, +0.87%]; threes n=334 −4.07% [−10.57%, +1.63%]; NHL points n=163 −1.37% [−6.29%, +3.44%].
- **GH-008 (Venn-Abers conformal gate, zero refit):** p≥0.95 band empty (n=0); ast+reb `0.90<=p<0.95` n=120 (hit 0.983333 vs ask 0.932833, model 0.923957); gated_ceil **n=2**, gated_cont **n=3** (pooled ast+reb); gated shadow equals live model (ΔBrier 0). Overall ast+reb n=662 (hit 0.827795 vs ask 0.834502, model 0.803631). By stat overall: assists n=275, rebounds n=387, points n=353, threes n=334 — all ΔBrier 0 (unfiltered shadow = model).
- **GH-010 NCAAB:** 0 rows (no NCAAB legs in this slice).
- **FBQ-191 +5pp adverse-selection veto:** pooled kept n=1,327 hit 0.846270 vs mean ask 0.846662, ROI −1.6569%; vetoed n=185 hit 0.654054 vs mean ask 0.701243 (vetoed legs underperformed by 4.72 pp, so the veto would have helped here). NBA kept 1,188 hit 0.843434 vs ask 0.846027; vetoed 161 hit 0.658385 vs ask 0.699255. NHL kept 139 hit 0.870504 vs ask 0.852086 ROI +0.61%; vetoed 24 hit 0.625 vs ask 0.714583.
- **FBQ-048 date-latent copula pseudo-tickets (1 date, 19 games):** K=5 38 pseudo-tickets, realized hit 1.0, mean p independence 0.611596 vs copula 0.619757, ΔBrier −0.006342; K=10 38 pseudo-tickets, hit 1.0, mean p 0.370986 vs 0.392859, ΔBrier −0.027104. Single-date, descriptive only.
- **FBQ-190 NBA same-player pts+tpm main lines:** OO n=76, realized joint 0.684211 vs independence ask product 0.639771 (lift 1.0695), FBQ-190 joint 0.771974 (Brier 0.224270 vs 0.220840); UU n=105, realized 0.657143 vs ask product 0.575130 (lift 1.1426), FBQ-190 joint 0.715476 (Brier 0.208374 vs 0.208398).
- **FBQ-197 Venn-Abers width q80 fallback (NBA p≥0.80, n=751):** kept 751, abstained 0 (width q80 threshold 0.0), ΔBrier 0, ROI ceil −1.8189% [−4.9737%, +1.1012%].
- **Blocked/non-joinable unchanged:** FBQ-092/106/107, FBQ-112/134, FBQ-128, FBQ-159, FBQ-196 need fields or sports absent from `forward_tracker/log.jsonl`.

### Cross-slice stability (exposed real-Kalshi, all dates)

| Slice | n | FBQ-188 pooled ΔBrier | FBQ-029 NBA ΔBrier | FBQ-029 NHL ΔBrier |
|---|---:|---|---|---|
| Dec 25 forward tracker (r532) | 725 (NBA) | n=386 +0.001484 (worse) | +0.001724 (worse) | — |
| Dec 25 residual quote-log YES (r539) | 269 | n=11 +0.001616 (worse) | n=184 −0.002141 (CI crosses 0) | — |
| Dec 26 forward tracker (r549) | 1,265 | n=754 +0.000117 (null) | n=972 +0.002230 (worse, Holm p 0.00774) | n=293 +0.000402 (null) |
| **Dec 27 forward tracker (r576)** | **1,512** | **n=865 −0.000603 (null, Holm p 0.881)** | **n=1,349 +0.001661 (worse sign, raw p 0.034, Holm p 0.102)** | **n=163 −0.000399 (null, Holm p 0.881)** |

- Direction summary: on Dec 27 the frozen FBQ-188 band filter is a small null improvement (not significant), FBQ-029 NBA again makes the live model worse (fails Holm), and FBQ-029 NHL is a wash. The live model itself is close to the ask and loses slightly after fees. Nothing here supports promoting any shadow fix.
- Counts: **1,512 exposed real-Kalshi comparisons (1,512 legs, 1,507 unique tickers, 19 games, 1 date); 0 prospective, 0 held-out OOS, 0 clock snapshots, 0 promotions.** Production left untouched.

## What to do next

1. **Keep FBQ-029 NBA flagged harmful/worse** (3 of 4 real-ask slices worse, the fourth non-significant) and do not promote it. Keep FBQ-188 and FBQ-029 NHL at "not shown" until multi-date pooled slices accumulate.
2. **Do not rescore this slice.** The look family `shadow_fixes_post_dec27_2026` is closed (3 of 3 looks used, round 576).
3. **Pool multiple settled dates before judging any band**; single-date game-cluster CIs with 7–12 clusters should not be read as significance. Wait for newly settled Dec 28+ PT forward-tracker / quote-log slices and score the same zero-refit rules (plus the pending `alt_dist-v1` NFL serve look when NFL rows appear).
4. CURRENT 9 and CURRENT 10 remain OPEN / WAITING; P1 stays locked BLOCKED and was not picked.

**Confidence:** high in the counts, settlement cross-validation arithmetic and verification; moderate in this slice-specific null/harm replication; low in any general or tradable-edge claim.

VERDICT_SUMMARY: PARTIAL with 3 pre-registered zero-refit exposed real-Kalshi shadow looks on the fresh never-scored Dec 27, 2026 PT forward-tracker slice (7,568 pregame rows → 1,583 dedup legs / 1,578 unique tickers → 71 void/scalar legs excluded → 1,512 settled binary legs / 1,507 tickers / 19 games / 1 date: NBA 1,349 across 12 games [assists 275, points 353, rebounds 387, threes 334] + NHL player_points 163 across 7 games; box-score cross-validation 860/860 matches on the 10 games with grading files; 5 double-sided tickers kept as separate legs), 0 promotions — FBQ-188 pooled 80–99% n=865 ΔBrier −0.000603 [−0.002170, +0.000881] (raw p 0.44047, Holm p 0.880942, null), FBQ-029 NBA all n=1,349 ΔBrier +0.001661 [+0.000032, +0.003131] (raw p 0.03411, Holm p 0.102321, worse sign, null after Holm), FBQ-029 NHL all n=163 ΔBrier −0.000399 [−0.002271, +0.001508] (raw p 0.67683, Holm p 0.880942, null), pooled hit 0.822751 vs mean ask 0.828869 (mean model 0.807584, ROI ceil −2.4444% [−5.9044%, +0.5633%]), descriptive GH-008 gate accepted 2/662 ast+reb legs (p≥0.95 band empty n=0), GH-010 NCAAB 0 rows, 65/65 verification checks PASS (after correcting one wrong zero-accepted-gate assumption), 1,512 exposed real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: exposed single PT date settled before PREREG, 12 NBA / 7 NHL game clusters, tracker-selected legs, forward-tracker pregame quotes not fills; 26DEC27 is a narrow replication that repeats null/harm directions, not proof about executable edges; confidence: moderate).
