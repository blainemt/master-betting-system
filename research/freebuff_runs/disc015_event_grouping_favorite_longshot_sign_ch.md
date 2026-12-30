# DISC-015: Event-grouped vs contract-level favorite-longshot sign check on Kalshi sports legs

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False).

The pre-registered kill criterion triggers. Across the 2025-26 multi-season proxy panel and the Nov-Dec 2026 real Kalshi ask panels, **no sport shows a sign flip between contract-level and event-grouped gaps that is significant, replicated across both seasons, and survives fees/RFQ haircuts**. In the F3 real-ask audit, event-grouped gap 95% CIs include 0 in 15/18 NBA, 16/20 NCAAB and 12/14 NHL price bands. The event-grouped calibration map does not beat raw ask, the contract-level map, or the current production `parlay_calib_v1` baseline out-of-sample on both Brier and log-loss with BH/Holm significance and \>=14 ET dates. All-row post-fee ROI on real asks is negative, and no take strategy has positive real-ask ROI with a date-clustered CI excluding 0 after the 5% RFQ payout haircut.

Research only. No bets, no trading APIs, no live model/recorder/refresh loop/watchdog/port 8787/forever2.sh or running process touched, no credential file read, no SQLite opened, no git commit/push. All new files are under `research/freebuff_runs/`.

## 1. Hypothesis, test plan, and kill criterion

**Hypothesis:** the sign of favorite-longshot miscalibration in Kalshi sports legs depends on whether same-game contracts are grouped by event, so a contract-level FLB estimate overstates tradeable mispricing in multi-leg same-game tickets.

**Test plan (as pre-registered in the prompt):**
- Bucket legs by side ask price in 5c bands (0-5c, ..., 95-100c).
- Statistic: realized-minus-ask gap `hit - ask` in percentage points (pp).
- **Grouping (a) contract-level:** every leg row is an independent observation.
- **Grouping (b) event-level:** event = `gid x market x side`; one observation per event. Primary estimator is the expected random-leg gap, i.e. the unweighted mean of per-event mean gaps. A deterministic rule (leg closest to the 5c band midpoint) is a sensitivity.
- Inference: ET-date-clustered percentile bootstrap (B = 2000, seed 20261229), two-sided p, 95% CI. BH and Holm applied across price bands within each sport/season/source family, and also as a global ledger across all primary tests.
- Walk-forward: strict prior-season train -> next-season test calibration maps (no Nov 28-29 dates exist or were used). Grouped/contract band shifts are fitted on training seasons only and applied to held-out seasons and to the Nov-Dec 2026 real-ask panels.
- Production baseline: current `parlay_calib_v1` map (through 2026-10-20; Platt only for the 4 gate-passed NBA prop markets, raw otherwise), compared on the same OOS rows.
- Fees/RFQ: exact Kalshi taker fee `ceil(0.07*ask*(1-ask)*100)/100`; RFQ 5% payout haircut (`0.95*hit`) and +1c cost sensitivity.
- **Kill criterion:** the sign does not flip between groupings in at least one sport across both seasons, or the grouped gap CI includes 0.

## 2. Data, coverage, and guardrails

**Proxy panel (multi-season, no timestamped Kalshi asks exist for 2023-24..2025-26):**
`research/runpod_gpu/batch08_build/data/freebuff_runs/fs_parlay_legs.parquet`, read-only derived parquet. 949,971 legs across NBA (2023-24, 2024-25, 2025-26; `translated_main_fair` and `consensus_main`), NCAAB (2024-25, 2025-26; `book_game_contract`), NFL and NHL (2023-24, 2024-25, 2025-26; `book_contract`). All dates have `n_dates >= 14` per season.

**Real Kalshi ask panel, Nov-Dec 2026 (forward legs):**
`research/runpod_gpu/batch08_build/data/freebuff_runs/fs_parlay_forward_legs.parquet`, `price_source == 'kalshi_ask'`, 58,133 legs after removing 543 null asks and Nov 28-29 (none present): NBA 7,230 legs / 560 events / **13 ET dates**; NCAAB 50,135 / 43 dates (Nov 27, Dec 16); NHL 768 / 18 dates (Nov 12, Dec 6).

**F3 real-ask cross-check (quote_time_log + results.jsonl derived audit):**
`research/freebuff_runs/fbq793_work/inputs/f3_audit.parquet`, 53,206 valid legs / 18 ET dates 2026-12-03..2026-12-22 (NBA 23,122 / 15 dates; NCAAB 25,843 / 18 dates; NHL 4,241 / 14 dates). This clears the CoS-064 F3 gate (>=15 ET dates, >=23k legs) and is not a single-date `real_kalshi_combos.jsonl` slice.

**Guardrails:**
- No synthetic-ask ROI claims: NBA `translated_main_fair` (ask == fair, zero-vig) is used for calibration shape only; ROI is not computed for it (`roi_eligible=False`). `consensus_main` and book-contract rows are labelled proxy book-vig prices, not Kalshi asks. Real-ask ROI claims use only `kalshi_ask` forward legs and the F3 audit.
- ET slate dates from the derived stores; no raw UTC `[:10]` slicing was done.
- No maker-priced claim; maker fill simulator is not triggered. Taker only.
- No Nov 28-29 rows in any panel (`bad_dates_present = false`).

**Event leg multiplicity:** events average 76 legs per (game x market x side) for NBA `translated_main_fair`, 15-24 for NBA `consensus_main` / NFL / NHL book contract, and 1 for NCAAB `book_game_contract` (so NCAAB proxy event grouping equals contract grouping by construction). Real F3/forward NCAAB events have multiple lines/contracts per event.

## 3. Results

### 3.1 Proxy panel, 2025-26 test season (descriptive band gaps)

Representative bands (pp = percentage points; full band tables in the JSON):

| Sport / source | Testable bands | Point sign-flip bands | Significant event-gap bands (BH q<=0.05) | Key observation |
|---|---:|---:|---:|---|
| NBA `translated_main_fair` | 11 | 3 (65-70c, 70-75c, 75-80c) | 2 (90-95c, 95-100c) | Contract vs event gaps differ by <0.1-0.9pp; all three flip bands have event-gap CI including 0 (e.g. 70-75c: contract +0.27, event -0.65, CI [-1.48,+0.14], q=0.444). High-ask bands are negative under both groupings (90-95c: -1.23 vs -1.43; 95-100c: -1.49 vs -1.42; both q<0.001). |
| NBA `consensus_main` (real-vig proxy) | 12 | 0 | 7 | Contract and event gaps nearly identical (-3.0 to -4.0pp mid bands); no sign flip; all negative after fee+RFQ. |
| NCAAB `book_game_contract` | 20 | 0 | 9 | One leg per event, so contract == event exactly; event-vs-contract difference = 0.00pp and q=1.000 in every band. |
| NFL `book_contract` | 10 | 0 | 4 | Same sign in all bands; most negative (e.g. 45-50c event -4.72; 50-55c -3.91). No flip. |
| NHL `book_contract` | 9 | 1 (30-35c, n=73 legs/52 events) | 4 | The only point flip is sparse, CI includes 0 (contract -1.46, event +1.14, CI [-10.35,+13.98]); all other bands same sign (e.g. 55-60c -5.40 vs -6.73). |

Proxy 2024-25 vs 2025-26 comparison: NBA `translated_main_fair` had 1 consistent point flip (out of 11 common bands), NBA `consensus_main` 0/12, NCAAB 0/20, NFL 0/10, NHL 0/9. No consistent point flip was significant in both seasons.

### 3.2 Real Kalshi asks, Nov-Dec 2026 forward panel

- **NCAAB** (43 dates, 17 testable bands): 0 point flips. Event and contract gaps are close (e.g. 60-65c -0.48 vs -0.74; 95-100c -2.45 vs -1.94, diff +0.51). High-ask event gaps remain significantly negative after grouping: 85-90c -2.02 (q<0.001), 90-95c -1.82 (q<0.001), 95-100c -1.94 (q<0.001); after fee+RFQ5 those bands are -7.30, -7.38, -7.72pp.
- **NHL** (18 dates, only 2 testable bands due to sparse events): 0 flips; 80-85c event -3.99 (CI [-15.57,+6.33]) and 85-90c event +5.16 (CI [+2.54,+8.05], q<0.001; contract +1.89). No flip and the walk-forward event map does not beat raw ask.
- **NBA** (13ET dates) fails `n_days >= 14` in the forward derived panel, so no NBA forward band cell is testable under the frozen threshold. F3 (15 NBA dates) is used as the real-ask NBA test below.

### 3.3 F3 real-ask cross-check, Dec 2026 (18 dates)

| Sport | Testable bands | Point flip bands | Event-gap CI includes 0 | Significant event-gap bands | Notable flip / gap |
|---|---:|---:|---:|---:|---|
| NBA | 18 | 1 (05-10c) | 15 | 3 | 05-10c: contract -0.74 vs event +0.32 (diff +1.07, global q=0.018), but event CI [-0.77,+1.91] includes 0. 10-15c, 25-30c are significantly negative under both groupings (e.g. 10-15c -2.29, CI [-3.99,-0.34]). |
| NCAAB | 20 | 0 | 16 | 4 | High-ask bands significantly negative under both groupings: 90-95c -1.74 (CI [-2.71,-0.66], q<0.001), 95-100c -0.76 (CI [-1.74,-0.04], q=0.185), 85-90c -0.79 (q=0.448). No sign flip. |
| NHL | 14 | 0 | 12 | 2 | 80-85c event +6.84 (CI [+3.96,+9.95], q<0.001; contract +4.60, both positive, no flip) and rfq5 +0.83pp; 85-90c not significant. The walk-forward event map still fails to beat raw ask on F3 NHL (dBrier +0.000292, p=0.177). |

The event-gap CI includes 0 in 79% of testable F3 bands (43/52), and no sign flip is significant in both seasons in any sport. The deterministic midpoint-ask rule changed point sign classification in 19 of 288 testable cells across all panels (max 7.3pp difference, mostly sparse bands), so isolated point flips are rule-sensitive and not robust.

### 3.4 Flip gate / kill criterion

- Common testable bands between proxy 2025-26 and forward real panel: NBA 0 (13 dates), NCAAB 17 (0 flips), NHL 0 (only 2 testable bands, none common). No consistent flip.
- Common testable bands between proxy 2025-26 and F3: NBA 9 (3 proxy flips, 0 real flips, 0 consistent), NBA `consensus_main` 10 (0/0/0), NCAAB 20 (0/0/0), NHL 5 (0/0/0).
- **Significant consistent flip bands across both seasons: 0 in NBA, NCAAB and NHL.** Sports missing a significant flip: all three (`sports_missing_sig_flip = ['NBA','NCAAB','NHL']`).
- **Grouped gap CI includes 0** in many bands (e.g. F3 NBA 15/18, NCAAB 16/20, NHL 12/14; proxy 2025-26 NBA 9/11, NBA consensus 5/12, NCAAB 11/20, NFL 6/10, NHL 5/9). The kill criterion triggers on both limbs.
- NFL has no real Kalshi legs in the Nov-Dec 2026 derived stores; it is proxy-only (no flip in 2024-25 vs 2025-26 and 2025-26 vs 2024-25: 0 significant consistent flips). This is the only coverage limitation that would otherwise argue for INCONCLUSIVE for NFL; the three sports with real-ask F3 coverage all fail.

### 3.5 Walk-forward OOS calibration vs production baseline

All proxy test blocks have >=14 ET dates. Event-vs-contract and event-vs-baseline OOS deltas are tiny and frequently the wrong sign for the hypothesis:

| OOS block (test season) | Rows / dates | Event vs contract ΔBrier (CI, global q) | Event vs raw ΔBrier | Event vs prod ΔBrier |
|---|---:|---|---|---|
| NBA translated, test 2025-26 | 212,272 / 161 | +0.000030 ([+0.000014,+0.000045], q=0.005) — event worse | -0.000021 (CI includes 0) | -0.000308 (q<0.001) |
| NBA consensus, test 2025-26 | 47,950 / 161 | -0.000007 (CI includes 0, q=0.675) | -0.001152 (q<0.001) | -0.001414 (q<0.001) |
| NCAAB, test 2025-26 | 33,944 / 147 | 0.000000 (identical; q=1.000) | -0.000619 (q<0.001) | -0.000619 |
| NFL, test 2025-26 | 29,168 / 48 | -0.000004 (CI includes 0, q=0.928) | -0.001085 (q<0.001) | -0.001085 |
| NHL, test 2025-26 | 6,186 / 92 | -0.000036 (CI includes 0, q=0.883) | -0.001236 (q<0.001) | -0.001236 |

The event map's OOS gain over raw is ~0.00-0.001 Brier even where significant, and event-vs-contract is not a reliable improvement (significant worse for NBA translated; null or 0 elsewhere). The production `parlay_calib_v1` Platt map is actually worse than raw ask on NBA 2025-26 (`prod` Brier 0.14098 vs raw 0.14069), so "event better than prod" is not evidence for event grouping.

**Real-ask walk-forward blocks (maps trained on 2025-26 proxy only):**

| Block | Rows / dates | >=14 dates | Event vs contract ΔBrier (CI, q) | Event vs raw ΔBrier |
|---|---:|---|---|---|
| Forward NCAAB | 50,135 / 43 | yes | 0.000000 (q=1.0) | +0.000093 (CI includes 0) |
| Forward NBA | 7,230 / 13 | **no** | -0.000065 (CI [-0.000125,-0.000011], q=0.051) | -0.000129 (CI includes 0) |
| Forward NHL | 768 / 18 | yes | -0.000179 (CI includes 0) | -0.000218 (CI includes 0) |
| F3 NBA | 23,122 / 15 | yes | +0.000032 (CI includes 0) | +0.000030 (CI includes 0) |
| F3 NCAAB | 25,843 / 18 | yes | 0.000000 (q=1.0) | +0.000799 (CI [+0.000579,+0.001015], q<0.001) — event worse |
| F3 NHL | 4,241 / 14 | yes | +0.000039 (CI includes 0) | +0.000292 (CI includes 0) |

No real-ask block with >=14 dates has event-map beating any baseline on Brier with CI excluding 0 and BH q<=0.05 (`real_wf_event_map_beats_baselines_brier_bh05 = []`).

### 3.6 Fee/RFQ survival and real-ask ROI

All-row post-fee ROI at real Kalshi asks is negative in every primary real-ask block:
- Forward NCAAB: -3.9% after fee (CI [-5.0%,-2.9%]), -8.8% with 5% RFQ haircut, -5.2% with +1c.
- Forward NBA: -3.2% after fee, -8.2% RFQ5, -4.4% +1c.
- Forward NHL: -2.1% after fee (CI [-5.4%,+0.8%]), -7.1% RFQ5, -3.3% +1c.
- F3 NBA/NCAAB/NHL: -4.7% after fee, -9.6% RFQ5, -6.7% +1c each.

Event-grouped calibration does not create a positive take strategy: on real panels the event and contract maps produced **0 fee-positive take signals** in NCAAB, NHL, and F3 NBA; F3 NBA prod had 0 too; forward NBA prod (baseline) took 5,709 bets at -3.0% ROI (CI [-4.7%,-1.4%]) and had 0 after RFQ5. No event/contract strategy has positive ROI with CI lower >0 after fee or after RFQ haircut (`real_wf_positive_roi_rfq5_ci_excl0 = []`). Band-level event gaps after fee+RFQ5 are negative in essentially every testable band; the only positive F3 band is NHL 80-85c (+0.83pp, n=99 events/14 dates), which is not a sign flip and does not survive walk-forward calibration.

### 3.7 Multiplicity

Global ledger: **1,055 tests**; min BH q = 0.000, min Holm q = 0.000; **246 tests BH q<=0.05**, **187 tests Holm q<=0.05**. All listed BH survivors are raw band-gap tests (existence of favorite-longshot/overpricing gaps), not grouping-flip or deployment tests. No walk-forward event-map improvement or ROI test survives as a deployable edge.

## 4. Limitations

1. No timestamped multi-season Kalshi ask history exists for 2023-24..2025-26; the multi-season panel uses book/consensus proxies and zero-vig NBA `translated_main_fair`. Proxy event grouping for NCAAB `book_game_contract` is vacuous (one leg per event), so only the 2025-26 proxy + 2026-27 real panel supplies the cross-season test for NCAAB.
2. F3 covers Dec 3-22, 2026 only (18 dates); the forward real panel covers Nov 1-Dec 16, 2026, but NBA has only 13 ET dates in it (<14 gate), leaving F3 as the NBA real-ask panel that passes the day threshold.
3. No real Kalshi NFL legs exist in the Nov-Dec 2026 derived stores; NFL is proxy-only.
4. Event definition is `gid x market x side` as specified. A finer ticket-level or same-game-slate grouping (all markets of one game) is not tested here and would need a multi-season real-ask store.
5. The band-shift calibration map is sport x band (not market x sport x band) because the proxy training cells are sparse; the production map is market-specific Platt for 4 NBA prop markets. This coarse map is the likely reason event-vs-contract walk-forward differences are tiny.
6. Point flips in sparse bands are sensitive to the random-vs-rule selection; the deterministic midpoint rule changed point signs in 19/288 testable cells. None of the rule-sensitive flips became significant across both seasons.

## 5. Verdict and next branch

**Verdict: NO EDGE.** The sign-flip hypothesis fails its kill criterion: no sport has a significant, fee/RFQ-surviving sign flip replicated across the 2025-26 proxy and Nov-Dec 2026 real-ask seasons, and grouped gap CIs include 0 in most price bands. Event grouping does slightly change gap magnitudes in some multi-leg bands (e.g. F3 NCAAB high-ask bands and one sparse NBA 05-10c flip), but not in a consistent or tradeable direction. The event-grouped calibration map does not beat raw/contract/production baselines out-of-sample on Brier/log-loss with BH/Holm significance, and real-ask ROI is negative after fees and RFQ haircut. Not EDGE and not DEPLOYABLE FIX.

Next branch: if pursued, build a multi-season timestamped Kalshi quote + settled-outcome export (2024-25 onward) and test a ticket-level/same-game event grouping with market-specific calibration maps over a full season; the current proxy/Dec-2026 window cannot support a stronger claim, and no live change is justified.

## 6. Artifacts and reproduction

- Report: `research/freebuff_runs/disc015_event_grouping_favorite_longshot_sign_ch.md`
- Compact result JSON: `research/freebuff_runs/disc015_event_grouping_favorite_longshot_sign_ch.json`
- Prep script: `research/freebuff_runs/disc015_work/prep_inputs.py`
- Analysis script (Agent37): `research/freebuff_runs/disc015_work/agent37_in/disc015_analysis.py`
- Agent37 run log: `research/freebuff_runs/disc015_work/agent37_run.log` (job succeeded; local compute limited to lightweight prep/extraction; heavy bootstrap/walk-forward on 8 GB Tier-2 sandbox).
- Intermediate compact input panels and raw Agent37 output directories were deleted after the compact result JSON was written (no raw prediction dumps kept; verdict is not EDGE/DEPLOYABLE FIX). Shared input parquets and other studies' files were not modified.
