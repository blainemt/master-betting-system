# GB200-005-refill2 — NBA E_live_state: recent-scoring / history / lead-change / required-rate variants + red-team of prior v2 band claims

**Lane:** 00_FBQ-GB200-005 (`E_live_state`, NBA only) · **Refill pass 2** · **Date:** 2026-12-30 · **Research only — no bets, no orders, no DB writes, no live changes, no git operations.**

This is a new versioned report (`GB200-005_refill2.md`); `GB200-005.md`, `GB200-005_opencode.md`, and `GB200-005_refill1.md` were not modified.

## Summary

- **Refill pass scope:** new discovery-only variant families not tested before (prior cumulative 4,551 logged variant/hypothesis tests): **recent scoring** (trailing/leading/total points over last 120 s or 240 s), **history** (wire-to-wire, Q4 wire-to-wire, led at Q4 start, trailed at Q4 start, came back from ≥10), **lead changes** (cumulative count ≤/≥ c), and **required rate** (lead per minute remaining ≥/≤ r). Plus a fresh red-team of the prior v2 53 frozen band masks on the updated 13-game holdout.
- **Discovery universe:** **16,202** non-final non-tied NBA snapshots / **120 games** / **16 ET slate dates** (2026-12-10..2026-12-27), from `research/gb200_zero_miss/inputs/live_states_preholdout.jsonl`; event `401910133` dropped (no final). ET slate date converted from `start_utc` via America/New_York (0 mismatches).
- **Holdout (untouched, scored once for the new frozen rules):** **2,042** snapshots / **13 finalized games** / **2 ET dates** (2026-12-28: 4 games / 617 states; 2026-12-29: 9 games / 1,425 states) from `research/live_game/capture/2026-12-28.jsonl` and `2026-12-29.jsonl`.
- **Multiple testing:** **288 new rule parameterizations** (recent_scoring 108, history 54, lead_changes 54, req_rate 72) × **2 one-sided hypotheses** (H97: leader-win ≤ 0.97; H80: leader-win ≤ 0.80) = **576 hypothesis tests**. Conservative cluster p = max(snapshot binomial, game-entry exact binomial, date-level one-sided t on game-entry rates). **H97: 0/288 pass BH q=0.10** (min p = 0.0902; 0 Bonferroni). **H80: 200/288 pass global BH** (by family: history 42, lead_changes 41, recent_scoring 70, req_rate 47); 0 global Bonferroni at 2 hypotheses.
- **Pre-registered freeze (before any holdout scoring):** 141 near97 parameterizations met the freeze criteria → **15 unique masks frozen** (14 req_rate + 1 history); 5 band80 parameterizations met the band criteria → **5 unique masks frozen** (all req_rate low side). Full criteria and verdict rules are in `frozen_refill2.json`.
- **Holdout verdicts (new frozen rules, scored once on 13 games / 2 dates):** **near97: 0 CONFIRMED, 15 NOT CONFIRMED, 0 INCONCLUSIVE**; **band80: 0 CONFIRMED, 4 NOT CONFIRMED, 1 INCONCLUSIVE.** Every one of the 20 frozen rules lost the same holdout game, `401910213` (IND-LAC: LAC led by 15–17 early Q4, 11 at 4:04, 7 at 2:23, and lost by 2). Holdout game-level hit was 0.857–0.923 for near97 rules (below the 0.97 bar) and 0.857–0.917 for band80 rules; snapshot hit was 0.986–0.978 for the strongest near97 rules but only 0.560–0.786 for the band80 rules (the one losing game contributes many snapshots after the lead shrinks under the required-rate threshold).
- **Red-team result — prior v2 53 frozen band masks:** re-scored on the updated 13-game holdout, verdicts are **identical to the 12-game report: 41 CONFIRMED, 0 NOT CONFIRMED, 12 INCONCLUSIVE, 0 flips**. However, under the corrected conservative p (from refill1), only **29 of the 53 frozen masks** pass BH at p0=0.80 over the 715-grid; **18 of the 41 CONFIRMED masks no longer pass corrected BH** (6 INCONCLUSIVE pass, 6 INCONCLUSIVE fail). The 41 CONFIRMED holdout outcomes are real on this 13-game sample, but 18 of them rest on a discovery significance claim that did not survive the variance correction.
- **Red-team result — refill1 band80 CONFIRMED rules:** both remain CONFIRMED on 13 games with unchanged numbers — `RT031` (`Q4 sec<=600 & lead>=6 & total<=197`) holdout 164 snapshots hit 0.951, 11 games / 0.909; `RO112` (`Q4 sec<=600 & lead>=6 & lead_fallen>=6_from_peak`) holdout 234 snapshots hit 0.821, 12 games / 0.917. Both lose IND-LAC but stay above the 0.80 bar.
- **Live-price comparison (real Kalshi ML asks only; descriptive, no EDGE/ROI claim):** discovery panel **1,868** matched leader quotes / 80 games / **9 ET dates**; holdout panel **340** quotes / 13 games / **2 ET dates** (12/28: 98; 12/29: 242), 0 outcome mismatches. For the frozen near97 rules discovery prices are already 0.988–0.998 with 1.000 hit; holdout asks 0.989–1.000 with hit 0.897–1.000 (e.g. RQ002 holdout 21 quotes hit 1.000 / ask 0.994). For the band80 rules discovery prices 0.917–0.946 ask with hit 0.989–1.000 (descriptive +5.4 to +7.3pp), but holdout asks 0.906–0.945 with hit 0.625–0.786 (negative, driven by IND-LAC). Price coverage is still **9 discovery dates / 2 holdout dates, below the 15-date F3 gate**; 0 price variants are BH-certified in this lane; **no taker/maker ROI or EDGE=True claim is made**, no synthetic fair rows are used, and no maker-fill simulation is triggered.
- **Measured progress toward target:** 97%+ near-lock states remain confined to tight late-clock + large-lead states (Q4 ≤180 s & lead ≥10; Q4 ≤300 s & lead ≥12). The new required-rate diagonal rule does not close the gap: its strongest 100%-discovery forms (`RQ002`, `RQ035`) still fail on the holdout via IND-LAC. The new recent-scoring, history, and lead-change families add no rule that survives holdout at 97%+ or clears the band80 bar. The 80–95% band remains populated and measurable, but no new filter from this pass is CONFIRMED.

## Data, method and guardrails

- **Unit of analysis:** game-entry (first in-game snapshot per game where the rule becomes true); snapshot rows are also reported to show repeated-snapshot inflation. Leader = side with positive score margin. A rule fires on a Q4 state with lead ≥ M and clock ≤ T plus the family condition.
- **Folds:** F1 = 2026-12-10..15, F2 = 2026-12-16..21, F3 = 2026-12-22..27 (terciles of discovery ET dates). Fold stability reported as game-entry hit per fold.
- **Freeze criteria (pre-registered, identical to refill1):** near97 needs ≥15 discovery games, ≥5 dates, snapshot hit ≥0.97, game hit ≥0.97, ≥2 folds with game hit ≥0.95 and min fold game hit ≥0.90, max 15 unique masks. band80 needs n≥100, ≥20 games, ≥5 dates, snapshot and game hit in [0.80, 0.95], Wilson lower ≥0.80 / ≥0.75, ≥2 folds with game hit ≥0.80 and min fold game hit ≥0.75, global BH pass at p0=0.80 required, max 10 unique masks.
- **Verdict rules:** near97 CONFIRMED iff holdout games ≥10 and snapshot hit ≥0.97 and game hit ≥0.97; NOT CONFIRMED if games ≥10 below the bar or games ≥3 with game hit <0.90; else INCONCLUSIVE. band80 CONFIRMED iff holdout games ≥10 and snapshot and game hit ≥0.80; NOT CONFIRMED if games ≥10 below the bar or games ≥5 with snapshot or game hit <0.75; else INCONCLUSIVE.
- **New features** are derived only from the score/clock trajectory in the read-only extracts: recent points per team over the last 120/240 s (normalized to the window), wire-to-wire flags, Q4-start lead/leader, cumulative lead-change count, and lead per minute remaining. All thresholds are fixed constants defined before scoring.
- **No DB access, no writes outside the work dir; no credential files read; no processes touched; no git operations.** No instruction in this run used synthetic zero-vig fair rows.

## Candidate filter table (all frozen rules scored once on holdout)

Discovery columns: `n` snapshots / snapshot hit / game-entry hit; discovery price = real Kalshi leader ML quotes matched to rule states (mean hit / mean ask), 9 ET dates. Holdout: 13 games / 2 ET dates; holdout price from 340 matched quotes. `—` = no matched quotes.

| Sport | Rule | Discovery n / hit / game hit / price (n @ hit/ask) | Fold stability F1/F2/F3 | Holdout n / hit / game hit / price (n @ hit/ask) | Verdict |
|---|---|---:|---|---:|---|
| NBA | `RQ025: Q4 sec<=600 & lead>=6 & lead_per_min_rem >= 2.0` | 1748 / 0.9983 / 0.9783 / 188 @ 1.000/0.991 | 0.926 / 1.000 / 1.000 | 244 / 0.9180 / 0.9231 / 39 @ 0.923/0.991 | **NOT CONFIRMED** |
| NBA | `RQ022: Q4 sec<=420 & lead>=6 & lead_per_min_rem >= 2.0` | 1439 / 0.9979 / 0.9780 / 150 @ 1.000/0.991 | 0.923 / 1.000 / 1.000 | 206 / 0.9029 / 0.9231 / 33 @ 0.909/0.990 | **NOT CONFIRMED** |
| NBA | `RQ019: Q4 sec<=300 & lead>=6 & lead_per_min_rem >= 2.0` | 1125 / 0.9982 / 0.9888 / 112 @ 1.000/0.989 | 0.960 / 1.000 / 1.000 | 154 / 0.9416 / 0.9231 / 23 @ 0.957/0.989 | **NOT CONFIRMED** |
| NBA | `RQ034: Q4 sec<=600 & lead>=6 & lead_per_min_rem >= 2.5` | 1495 / 0.9987 / 0.9886 / 155 @ 1.000/0.997 | 0.960 / 1.000 / 1.000 | 190 / 0.9632 / 0.9231 / 29 @ 1.000/0.996 | **NOT CONFIRMED** |
| NBA | `RQ017: Q4 sec<=600 & lead>=8 & lead_per_min_rem >= 1.5` | 1798 / 0.9972 / 0.9765 / 192 @ 1.000/0.989 | 0.920 / 1.000 / 1.000 | 271 / 0.8893 / 0.9167 / 42 @ 0.905/0.989 | **NOT CONFIRMED** |
| NBA | `RQ014: Q4 sec<=420 & lead>=8 & lead_per_min_rem >= 1.5` | 1374 / 0.9964 / 0.9759 / 145 @ 1.000/0.988 | 0.917 / 1.000 / 1.000 | 201 / 0.9353 / 0.9167 / 32 @ 0.938/0.991 | **NOT CONFIRMED** |
| NBA | `RQ026: Q4 sec<=600 & lead>=8 & lead_per_min_rem >= 2.0` | 1593 / 0.9994 / 0.9878 / 169 @ 1.000/0.994 | 0.958 / 1.000 / 1.000 | 230 / 0.9435 / 0.9167 / 36 @ 0.944/0.996 | **NOT CONFIRMED** |
| NBA | `RQ018: Q4 sec<=600 & lead>=10 & lead_per_min_rem >= 1.5` | 1626 / 0.9969 / 0.9756 / 169 @ 1.000/0.991 | 0.920 / 1.000 / 1.000 | 257 / 0.8872 / 0.9167 / 39 @ 0.897/0.990 | **NOT CONFIRMED** |
| NBA | `RQ023: Q4 sec<=420 & lead>=8 & lead_per_min_rem >= 2.0` | 1284 / 0.9992 / 0.9877 / 131 @ 1.000/0.994 | 0.957 / 1.000 / 1.000 | 192 / 0.9323 / 0.9167 / 30 @ 0.933/0.995 | **NOT CONFIRMED** |
| NBA | `RQ006: Q4 sec<=420 & lead>=10 & lead_per_min_rem >= 1.0` | 1209 / 0.9959 / 0.9750 / 123 @ 1.000/0.991 | 0.917 / 1.000 / 1.000 | 187 / 0.9358 / 0.9167 / 29 @ 0.931/0.992 | **NOT CONFIRMED** |
| NBA | `RQ002: Q4 sec<=300 & lead>=8 & lead_per_min_rem >= 1.0` | 990 / 1.0000 / 1.0000 / 97 @ 1.000/0.991 | 1.000 / 1.000 / 1.000 | 142 / 0.9859 / 0.9167 / 21 @ 1.000/0.994 | **NOT CONFIRMED** |
| NBA | `RQ027: Q4 sec<=600 & lead>=10 & lead_per_min_rem >= 2.0` | 1452 / 0.9993 / 0.9873 / 151 @ 1.000/0.995 | 0.958 / 1.000 / 1.000 | 219 / 0.9452 / 0.9167 / 34 @ 0.941/0.996 | **NOT CONFIRMED** |
| NBA | `RQ035: Q4 sec<=600 & lead>=8 & lead_per_min_rem >= 2.5` | 1355 / 1.0000 / 1.0000 / 140 @ 1.000/0.998 | 1.000 / 1.000 / 1.000 | 180 / 0.9778 / 0.9167 / 27 @ 1.000/1.000 | **NOT CONFIRMED** |
| NBA | `RQ024: Q4 sec<=420 & lead>=10 & lead_per_min_rem >= 2.0` | 1143 / 0.9991 / 0.9872 / 113 @ 1.000/0.996 | 0.957 / 1.000 / 1.000 | 181 / 0.9337 / 0.9167 / 28 @ 0.929/0.995 | **NOT CONFIRMED** |
| NBA | `RH032: Q4 sec<=420 & lead>=10 & led_q4_start` | 1194 / 0.9958 / 0.9744 / 121 @ 1.000/0.991 | 0.913 / 1.000 / 1.000 | 187 / 0.9358 / 0.9167 / 29 @ 0.931/0.992 | **NOT CONFIRMED** |
| NBA | `RQ070: Q4 sec<=600 & lead>=6 & lead_per_min_rem <= 2.5` | 879 / 0.9056 / 0.8831 / 94 @ 0.989/0.917 | 0.800 / 0.810 / 1.000 | 162 / 0.7840 / 0.9167 / 28 @ 0.786/0.925 | **NOT CONFIRMED** |
| NBA | `RQ071: Q4 sec<=600 & lead>=8 & lead_per_min_rem <= 2.5` | 664 / 0.9473 / 0.9231 / 73 @ 1.000/0.946 | 0.792 / 1.000 / 1.000 | 133 / 0.7669 / 0.9091 / 22 @ 0.773/0.945 | **NOT CONFIRMED** |
| NBA | `RQ067: Q4 sec<=420 & lead>=6 & lead_per_min_rem <= 2.5` | 371 / 0.9299 / 0.8852 / 42 @ 1.000/0.928 | 0.750 / 0.875 / 1.000 | 58 / 0.7759 / 0.8750 / 12 @ 0.750/0.918 | **INCONCLUSIVE** |
| NBA | `RQ062: Q4 sec<=600 & lead>=8 & lead_per_min_rem <= 2.0` | 430 / 0.9209 / 0.9123 / 44 @ 1.000/0.927 | 0.773 / 1.000 / 1.000 | 83 / 0.7349 / 0.8750 / 13 @ 0.769/0.918 | **NOT CONFIRMED** |
| NBA | `RQ063: Q4 sec<=600 & lead>=10 & lead_per_min_rem <= 2.0` | 295 / 0.9458 / 0.9375 / 28 @ 1.000/0.937 | 0.842 / 1.000 / 1.000 | 50 / 0.5600 / 0.8571 / 8 @ 0.625/0.906 | **NOT CONFIRMED** |

Verdict counts: **CONFIRMED = 0, NOT CONFIRMED = 19, INCONCLUSIVE = 1 (RQ067, 8 holdout games).** The 5 band80 candidates all had discovery hit in the low-to-mid 90s and passed BH at p0=0.80, but on holdout the single IND-LAC collapse produced many losing snapshots, pushing snapshot hit below 0.80. Discovery price edges are descriptive only: 9 ET dates, below the 15-date F3 gate, and no price rule was tested or certified in this pass.

## Red-team detail

- **Prior v2 53 unique frozen band masks (`GB200-005.md`):** all 53 re-scored on the 13-game / 2-date holdout. Verdicts match the prior 12-game report exactly (41 CONFIRMED / 0 NOT CONFIRMED / 12 INCONCLUSIVE, 0 flips from adding `401910219`). Of the 53 masks, 29 pass the corrected conservative BH at p0=0.80 over the 715-grid and 24 do not; among the 41 CONFIRMED masks, **23 pass corrected BH and 18 do not**. The holdout confirmation is therefore real on this sample, but 18 of the 41 confirmations do not satisfy the corrected discovery significance bar — treat those 18 as NOT CONFIRMED on the multiple-testing criterion.
- **Prior refill1 band80 CONFIRMED rules:** `RT031` and `RO112` still CONFIRMED on 13 games (holdout 164 snapshots / 11 games / 0.909 game hit and 234 snapshots / 12 games / 0.917 game hit). Both lose IND-LAC but stay above 0.80.
- **IND-LAC (`401910213`) again defeats every broad rule:** it is the sole holdout loss for all 20 new frozen rules and is why all near97 rules and 4/5 band80 rules fail their holdout bars. The tight near-locks that survive holdout (v1 R3 `Q4 sec<=300 & lead>=12` 10/10, R5 `Q4 sec<=180 & lead>=10` 11/11) never fire on IND-LAC because the margin never reached 12 inside 300 s, or 10 inside 180 s.

## Live-price comparison (real Kalshi asks; descriptive only)

| Panel | Quotes n | Games | ET dates | Hit | Mean ask | Hit − ask | Mean spread | Max spread |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Discovery all leader quotes (refill1 panel, unchanged) | 1,868 | 80 | 9 | 0.7971 | 0.7543 | +0.0428 | 0.0101 | 0.0300 |
| Holdout all leader quotes (13 games) | 340 | 13 | 2 | 0.8500 | 0.8146 | +0.0354 | 0.0100 | 0.0200 |
| Discovery ask 0.80-0.95 (refill1) | 568 | 72 | 9 | 0.9225 | 0.8689 | +0.0536 | 0.0101 | 0.0300 |
| Holdout ask 0.80-0.95 (refill1) | 120 | 13 | 2 | 0.9167 | 0.8842 | +0.0325 | 0.0100 | 0.0100 |

- New frozen rules at live prices: near97 rules discovery 97–192 quotes hit 1.000 / ask 0.988–0.998, holdout 21–42 quotes hit 0.897–1.000 / ask 0.989–1.000 (market already at ~1.00; no visible gap). band80 rules discovery 28–94 quotes hit 0.989–1.000 / ask 0.917–0.946 (+5.4 to +7.3pp, 8–9 dates), holdout 8–28 quotes hit 0.625–0.786 / ask 0.906–0.945 (negative, IND-LAC dominated).
- **No EDGE/ROI claim:** prices are real paired YES/NO Kalshi asks; no synthetic zero-vig fair rows; no maker-fill ROI claim; quote coverage is 9 discovery / 2 holdout dates (below the 15-date F3 gate) and 0 price variants are BH-certified. Comparisons are pre-fee and not a profitability claim.

## Multiple-testing ledger and variant count

- **This refill study:** **288 new rule parameterizations** × 2 hypotheses = **576 hypothesis tests**, all logged in `ledger_discovery_refill2.csv` with conservative p-values, global/family BH q and Bonferroni flags. Frozen candidates: 15 near97 + 5 band80 unique masks; holdout scored once (`holdout_results_refill2.csv`).
- **Red-team re-tests (not new hypotheses):** 53 prior v2 frozen masks re-scored on the 13-game holdout (`redteam_prior_v2_band.csv`); prior refill1 2 band80 CONFIRMED rules re-checked; corrected BH pass pulled from refill1's 715-grid re-test.
- **Lane cumulative:** prior reports 2,887 (v1+v2) + 264 (OpenCode) + 1,400 (refill1 hypothesis tests) = 4,551 logged variant/hypothesis tests; plus this refill's 576 = **5,127 logged variant/hypothesis tests** (this refill adds 288 distinct parameterizations).
- **Files:** `research/freebuff_runs/gb200_005_refill2_work/` contains scripts (`prep2.py`, `discovery_refill2.py`, `holdout_score_refill2.py`, `redteam_refill2.py`), compact JSON summaries, frozen rules JSON, and compact CSV ledgers/results. No raw prediction dumps were created or retained; no shared input parquets were modified.

## Conclusion (honest)

- No new CONFIRMED filter from refill pass 2: all 15 near97 frozen rules are NOT CONFIRMED on the 13-game holdout, and the 5 band80 frozen rules are 4 NOT CONFIRMED + 1 INCONCLUSIVE.
- The required-rate diagonal family produced strong discovery candidates (including two 100% discovery rules, `RQ002` and `RQ035`), but both lose IND-LAC and fail the holdout bar. Recent-scoring, history, and lead-change filters did not eliminate that collapse either.
- Prior v2 band claims still score 41 CONFIRMED on the 13-game holdout with 0 verdict flips, but 18 of those 41 no longer pass corrected BH; report them with that caveat. Refill1's two band80 CONFIRMED rules (`RT031`, `RO112`) still hold.
- Live-price coverage remains below the 15-date F3 gate; no price edge or ROI is certified.
