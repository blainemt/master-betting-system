# Round 609 report — fresh multi-season NHL `game_snapshots` closing-total walk-forward with strictly-prior rest/schedule-density factors (all 3 looks null, 0 promotions)

**Written:** 2026-12-30 ~10:35 PT. Paper only. No bets, orders, RFQs, production edits or live-DB writes. No real-Kalshi comparison was scored this round (0 exposed real-Kalshi legs, 0 prospective legs, 0 held-out OOS).

## Lead counterargument (read first)

- This is an **exposed bookmaker-close proxy test**, not a Kalshi price test. The comparator is the closing consensus NHL game total from `odds_api_historical/game_snapshots/sport=nhl` (two-sided devigged Over/Under at the modal closing line across ≥3 books), **not a Kalshi ask and not an executable price**. 0 real-Kalshi comparisons were made.
- Every outcome **settled before PREREG** (PT dates through 2026-12-26). This is an exposed diagnostic, not held-out OOS and not a prospective score.
- The frozen baseline `y ~ 1 + logit(p_close)` is **worse than naïve `p_close`** on the test folds (baseline Brier 0.249281/0.249238 vs naïve `p_close` 0.248458; mean `p_base` 0.479 vs test hit 0.5008), because training season 2024 had a 47.2% Over rate vs 49.4% in 2025 and 51.4% in 2026. Every challenger Brier value is also above naïve `p_close`.
- **All three point estimates are challenger-worse** (positive ΔBrier), all three 95% CIs cross zero, and all three Holm p are ~0.76. Rest / back-to-back / schedule density is public, well-known hockey context that closing totals should already price. A null is the expected result; this is a **null calibration fact, not an edge**.
- The `game_snapshots` bookmaker-close family has now been null on rounds 594/595/597/598/599/600/601/602/605/608 and this round (**11 consecutive nulls**). This is the first NHL `totals` panel and the first rest/schedule factor family tested on it, but the outcome is the same null.

## What I tried

Queue order step 5 / HARD RULE 2026-12-26 PT option (1)/(2): **no fresh settled real-Kalshi per-leg slice existed on disk**, so I ran a fresh never-scored multi-season `game_snapshots` walk-forward on the **NHL `totals`** market (never scored by any `model_continuous` round; round 598 scored NHL `h2h`). Following the round-608 lead ("prefer a fresh question over another microstructure triple"), I tested a new **closing-total-vs-strictly-prior rest/schedule-density** factor family.

**Queue check (before choosing work):**
- CURRENT 9 stays OPEN / WAITING (no unioned historical-tier ledger exists; not invented).
- CURRENT 10 stays OPEN / WAITING (no eligible live-clock capture; Nov 29 holdout adds 0 held-out OOS; Dec 28 reliability refresh already exists in round 575). Round 450 CBB capture stayed sealed.
- P1 locked BLOCKED (not picked); P2–P6 DONE/BLOCKED/time-gated. No OPEN Scout hypothesis was scoreable on already-settled real-Kalshi per-leg data ahead of this fresh panel.
- **No fresh settled real-Kalshi per-leg slice:** `research/forward_tracker/results.jsonl` (mtime 02:26 PT Dec 30) ends at **`26DEC29`**; all `26DEC29` tickers are scored or excluded by rounds 603/604/606/607 (remaining 78 tracker-only NCAAB chalk-overlap tickers are already in the prior scored union). Quote-time-log snapshots (newest `snap_20261230T1710Z.parquet` ~09:10 PT) hold pre-tip quotes for **unplayed 2026-12-30 games**. Dec 29 late-graded games (NBA `401910214/15/16`, NHL `401893024–27`) still have no completed grading file on disk. Those were not scored.

## Cohort and exact counts (exposed bookmaker-close proxy; NOT real Kalshi)

Extract (outcome-free, light local streaming read of the NHL tape, 113.9 s): **3,607 files** (file-name sha256 `4e71bfd1af9aaa93a0a64fab11068f035466f00911f469f519f89af1f3433567`) → **5,863,125 rows** → **1,538,846 totals rows** → **1,344,700 pregame totals rows** (`snapshot_ts < commence_time`; finite non-zero price and point) → **671,741 book-pair rows** after per-(event, book, snapshot) two-sided Over/Under devig (equal `point_Over == point_Under` required) → **40,594 qualifying ≥3-book modal-line snapshots** → **3,416 events with a ≥3-book modal total close** (3,416 with ≥2 qualifying snapshots; 3,394 with Pinnacle at close; 2,959 with Pinnacle on the modal close line; **30 books**).

Outcome join (`nhl_games.parquet`, 4,547 completed games, read-only; 0 score-conflict gids): **3,416 panel events** → **3,235 matched pre-dedupe** → **0 duplicate-`gid` events dropped** → **178 exact pushes dropped** (total == integer line) → **3,057 settled panel games**, PT dates **2024-10-04..2026-12-26**, seasons **2024: 1,228; 2025: 1,236; 2026: 593**; `y` (Over) ones **1,496** (2024 580/1,228 = 47.2%; 2025 611/1,236 = 49.4%; 2026 305/593 = 51.4%); **181** unmatched, **0** ambiguous, **0** unmapped, **12** multi-game windows. Factor coverage: `min_rest` 3,056 / `rest_diff` 3,056 / `density_4d` 3,057 of 3,057 (one missing row: the opening 2024-10-04 game has no prior game in the table).

Preflight (outcome-free): `line_total_close` mean 6.018 sd 0.399 (range 5.0–7.0); `p_close` mean 0.504361 sd 0.020874 (range 0.4202–0.5866); `line_is_whole_close` share 0.3929; `nbooks_close` mean 19.38; outcome-free match coverage 3,235 matched / 181 unmatched / 0 ambiguous / 0 unmapped.

## Registered looks (zero refit; 2,000-draw game-cluster bootstrap cluster=`gid`, seeds 20261330/31/32, Holm across 3)

| Look | n (games) | Brier base | Brier chal | Naïve `p_close` Brier | ΔBrier [95% CI] | raw p | Holm p | ΔLL [95% CI] | fold 1 ΔBrier | fold 2 ΔBrier |
|---|---:|---:|---:|---:|---|---:|---:|---|---:|---:|
| `look1_min_rest` | 1,829 (1,829) | 0.249280842 | 0.249576384 | 0.248457683 | **+0.00029554 [−0.00021901, +0.00081910]** | 0.253873 | 0.761619 | +0.00059185 [−0.00041674, +0.00159175] | +0.00044876 | −0.00002381 |
| `look2_rest_diff` | 1,829 (1,829) | 0.249280842 | 0.249444598 | 0.248457683 | **+0.00016376 [−0.00092013, +0.00126271]** | 0.764618 | 0.764618 | +0.00035285 [−0.00177181, +0.00245272] | +0.00020490 | +0.00007800 |
| `look3_density_4d` | 1,829 (1,829) | 0.249237918 | 0.249706330 | 0.248457683 | **+0.00046841 [−0.00038914, +0.00130197]** | 0.275862 | 0.761619 | +0.00093504 [−0.00075222, +0.00269895] | +0.00058023 | +0.00023535 |

- Positive ΔBrier = challenger worse. **0 of 3 looks meet the pre-registered shape criterion** (ΔBrier < 0, CI upper < 0, Holm p < 0.05, both folds negative); **0 confirmed winners, 0 promotions**.
- **Look 1 (`min_rest` = min days since each team's prior game, capped 7):** challenger-worse, CI crosses zero, folds have opposite signs (+0.00045 / −0.00002); training slopes on standardized factor +0.056 / +0.007. Test terciles: rest ≤2 hit 0.5025 (n=1,626) vs rest >2 hit 0.4877 (n=203), mean `p_close` ~0.505.
- **Look 2 (`rest_diff` = home rest − away rest):** challenger-worse in both folds (+0.00020 / +0.00008), CI crosses zero (p 0.765); training slopes +0.109 / +0.075. Test terciles: home-rest ≤ away-rest hit 0.4908 (n=1,302) vs home-rest > away-rest hit 0.5256 (n=527) vs mean `p_close` ~0.5054/0.5058 (descriptive, not monotone in the pre-registered pooled split).
- **Look 3 (`density_4d` = combined prior games in the 4 calendar days before the game):** challenger-worse in both folds (+0.00058 / +0.00024), CI crosses zero (p 0.276); training slopes −0.086 / −0.042. Test terciles: density ≤3 hit 0.5076 (n=1,048) vs density 4 hit 0.4917 (n=781).
- Leakage guards: |corr(factor, y)| = 0.004980 / 0.034646 / 0.014851 (all ≪ 0.25; assert enforced). 0 failed fits; max |grad| 4.615e-14.
- Test hit 0.500820 vs mean `p_close` 0.505468, mean `p_base` 0.478972.

## Data-quality and validation notes

- Score-table sanity validation: `nhl_games.parquet` matched **3,029/3,029** round-598 settled NHL h2h games (scores and `y = home win`) with **0 mismatches**, 0 unmatched. This validates the score table, **not** the totals rule. **No prior settled KXNH total Kalshi leg set exists on disk** (forward_tracker results carry no NHL game-total tickers), so the totals outcome rule (`home_score + away_score` vs line, exact pushes dropped) was not validated directly against Kalshi settlements. It is a simple sum-vs-line rule; 178 exact pushes were dropped.
- Disclosed prior exposure outside `model_continuous`: `research/freebuff_runs/` used other NHL tape subsets; no `model_continuous` round scored NHL `game_snapshots` `totals` before this round. Sample id `oa_hist_nhl_gamesnap_totals_rest_wf_2025_2027` was new (3 looks registered, closed; look ledger look_count = 3).

## Verification and cost

- **250/250 independent verification checks PASS** (off-box on Agent37; `verification.json`). The verifier re-derived join counts, y/total rules, the three strictly-prior rest factors (including the missing mask), folds, all fits/predictions, every Brier/log-loss value, bootstrap CIs/p-values, Holm p, shape flags, leakage guards and ledger rows.
- **Compute:** preflight/scoring/verification off-box on Agent37 (CoS-108/CoS-111). Costs: preflight $0.00127123; scoring $0.00042374; verification $0.00042374. Total ≈ **$0.0021**. Local work: light read-only streaming extract (113.9 s) plus JSON copies.
- Counts: **5,487 exposed bookmaker-close-proxy test rows** (1,829 × 3), **0 real-Kalshi comparisons**, **0 prospective legs**, **0 held-out OOS**, **0 clock snapshots**, **0 promotions**. Production untouched.

## What to do next

1. Do **not** promote, do **not** rescore `oa_hist_nhl_gamesnap_totals_rest_wf_2025_2027` (3/3 looks used, closed), and do **not** add `min_rest` / `rest_diff` / `density_4d` as additive calibration terms to a closing NHL total consensus.
2. Wait for **settled 2026-12-30+ real-Kalshi QTL/tracker slices** and score only genuinely new tickers; do not call exposed diagnostics out of sample. The remaining Dec 29 late-graded leftovers (NBA `401910214/15/16`, NHL `401893024–27`) each need a fresh sample once grading files exist.
3. Remaining unscored fresh `game_snapshots` panels: `sport=nfl` totals, `sport=nhl` spreads, `sport=ncaaf` (outcomes only 2026 season on disk). Given eleven consecutive nulls on bookmaker-close proxy factors, prefer a fresh real-Kalshi cohort over another proxy panel.
4. CURRENT 9 / CURRENT 10 remain OPEN / WAITING; P1 locked BLOCKED; Round 450 CBB capture stayed sealed.

VERDICT_SUMMARY: PARTIAL with 3 pre-registered zero-refit exposed bookmaker-close-proxy looks on the fresh multi-season NHL `game_snapshots` closing-total panel (3,607 files → 5,863,125 rows → 1,538,846 totals rows → 1,344,700 pregame totals rows → 671,741 book-pair rows → 40,594 qualifying ≥3-book snapshots → 3,416 events with a ≥3-book modal total close [3,416 with ≥2 qualifying snapshots; 3,394 Pinnacle at close; 2,959 Pinnacle on the modal close; 30 books] → 3,235 matched to `nhl_games.parquet` pre-dedupe → 0 duplicate-`gid` dropped → 0 score conflicts → 178 exact pushes dropped → 3,057 settled panel games: 2024 1,228, 2025 1,236, 2026 593; `y` ones 1,496; PT dates 2024-10-04..2026-12-26; folds train season 2024 → test 2025 and train 2024+2025 → test 2026; pooled test n 1,829/1,829/1,829; baseline Brier 0.249281/0.249281/0.249238, naïve `p_close` Brier 0.248458, hit 0.500820 vs mean `p_close` 0.505468) — all 3 looks null, 0 shape criteria met, 0 promotions — `look1_min_rest` n=1,829 ΔBrier +0.00029554 [−0.00021901, +0.00081910] (raw p 0.253873, Holm p 0.761619; folds +0.00044876/−0.00002381; ΔLL +0.00059185), `look2_rest_diff` n=1,829 ΔBrier +0.00016376 [−0.00092013, +0.00126271] (raw p 0.764618, Holm p 0.764618; folds +0.00020490/+0.00007800; ΔLL +0.00035285), `look3_density_4d` n=1,829 ΔBrier +0.00046841 [−0.00038914, +0.00130197] (raw p 0.275862, Holm p 0.761619; folds +0.00058023/+0.00023535; ΔLL +0.00093504), leakage |corr(factor,y)| 0.004980/0.034646/0.014851, 0 failed fits max |grad| 4.615e-14, score-table validation 3,029/3,029 round-598 settled NHL h2h games with 0 mismatches (no prior KXNH total Kalshi leg set), 250/250 verification checks PASS, 5,487 exposed bookmaker-close-proxy test rows, 0 real-Kalshi comparisons, 0 prospective legs, 0 held-out OOS, 0 clock snapshots, 0 promotions (lead counterargument: comparator is the closing bookmaker consensus on the NHL game total, not a Kalshi ask or executable price; all outcomes settled before PREREG; the frozen baseline is worse than naïve `p_close` because training season 2024 had a 47.2% Over rate vs 49.4%/51.4% in 2025/2026; all CIs cross zero and every challenger point estimate is worse; rest/schedule density is public and already priced; 11th consecutive null on this bookmaker-close family; a null calibration fact on a fresh proxy panel, not proof about Kalshi prices; confidence: moderate)
