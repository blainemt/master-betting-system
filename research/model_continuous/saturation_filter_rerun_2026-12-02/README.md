# Saturation-filter rerun, Dec 2 2026 (~8 AM PT). Paper only. Promotes nothing.

Trigger: Blindspots pass 30 (`research/blindspots/2026-12-02_serve-cap-masks-saturation-filters.md`, 37e2b48a1): commit 524a0cac8 clamps served `model_p` to [0.01, 0.99], so value-based saturation tests (`0.001<model_p<0.999`) stop catching the 448 saturated legs (184 raw>=0.999, 264 raw<=0.001) in the 7:08 AM `k_legs.parquet`.

## Verified facts (all re-checked this run)
- 7:08 AM `k_legs.parquet` (67,704 rows) columns: `model_p` (clamped, served), `model_p_raw` (un-clamped), `model_p_capped` (bool). Old value rule on `model_p`: **0** saturated. Raw rule: **448** (184 + 264). Same 448 legs the frozen Dec 1 table flags by value (275 of them More/Less, which is what lpj uses).
- Blindspots' proposed filter `model_p_capped | raw>=.999 | raw<=.001` flags **756**, not 448: `model_p_capped` also fires on 308 legs with raw in (0.99,0.999) or (0.001,0.01), which the old rule KEPT (e.g. raw 0.99-0.999 NFL NO legs hit 0.933). I used **raw>=.999 or raw<=.001 only** (exactly the old rule, on the right column). `model_p_capped` is used nowhere as a filter. Say if you want the stricter 756.
- **None of the tail-shrink rounds were scored on the 7:08 AM k_legs.** Rounds 1224-1227 and NBA-micro 165 (and 1208/1218/1219/164/163) read `data/paper_trial_*/days/*/leg_grades*.json.gz` directly (raw, uncapped, 423 exact 0/1 rows; newest file mtime Dec 1 18:16, before the clamp). `mass_search/search.py` has not run since the Dec 1 18:54 pass (`state.json`), and model_continuous rounds 340-345 use `nba_factors` summaries. So the clamp did not corrupt any tail-shrink verdict. The saturated rows are still in those samples as raw 1.0/0.0, so excluding them is a legitimate sensitivity, and that is what was rerun.

## Job A edits (code)
| file | change | result |
|---|---|---|
| `research/large_parlay_joint_2026-12-01/lpj.py` (lines ~114-115) | new `saturated_mask(d)`: uses `model_p_raw` when present, else the old value test plus exact 0.99/0.01 | On the frozen Dec 1 table the mask and every `p2` are **identical** to before (275/275), so published lpj results are unchanged (TEST look not re-run; `TEST_LOOKED.stamp` honoured). On the 7:08 file it catches 448 where the old rule caught 0. `test_satfilter.py` passes. |
| `research/strategy_lab/exp119_scout141_model_vs_price.py` (+ results json) | inventory now counts raw>=.999 and raw<=.001 separately (old one only counted the high side, and on clamped values) | Counts: 193 high, 281 low saturated of 70,284 model_p rows. Verdict still **UNSCOREABLE**; no verdict used the 7:08 file. |
| Exp 112 (`exp112_idea147_frozen_overlap.py`) | **not edited**: it is a frozen/hashed preregistered script (verdict "FROZEN / NOT YET SCOREABLE", 0 of 14 nights). Strategy Lab's 7:29 addendum (f3c794f66) already specifies the sensitivity row (raw>=.999 or <=.001, or exactly .99/.01 when raw is absent), which matches `saturated_mask`. | no verdict exists to change |
`exp22_scout40_results.json` shows as modified in the worktree: not mine, not committed here.

## Job A reruns (`run_reruns.py`, `compare.py`, `headline.py`)
Method: each round's own `score.py` copied with only two changes: absolute ROOT, and one inserted guard that drops rows with raw p>=0.999 or <=0.001 at load time (`sat_excluded/`). A `baseline/` copy without the guard is run too. **Baseline reproduction check: all 10 baseline `results.json` match the committed ones leaf for leaf (0 mismatches).** Rounds rerun: 1218, 1219, 1224, 1225, 1226, 1227, NBA-micro 165, NBA-micro 163 (game lines: 0 saturated rows, unchanged), NBA-maker 164, NFL-props 163. Saturated rows dropped: 361 of the loaded prop rows overall; **61 of the 731 high-band (p>.9) sides (32 of their 608 wins, hit 52%, matching Blindspots' 53%)**; 130 in the narrower date window loaded by rounds 1218, 164 and NFL-props 163 (not separately verified by date).
Full table: `HEADLINE.md`; every CI: `comparison_all_cis.json`; per-round summary: `comparison_summary.json`. Positive loss difference = candidate WORSE.

**Verdicts that changed (the official NOT_GO / promote-nothing verdict did not change in any round):**
- Candidate vs RAW model, high band (the "shrink fixes the tail" result): 1224 [-0.548,-0.038] -> [-0.101,+0.004]; 1225 [-0.544,-0.047] -> [-0.104,+0.000]; 1226 [-0.551,-0.044] -> [-0.104,+0.011]; 165 [-0.542,-0.039] -> [-0.092,+0.000]. All four go from CI-excludes-0 to includes-0. Point shift about -0.27 -> about -0.05. **About 80% of the apparent gain over the raw model came from the 61 saturated rows.** 1227 still excludes 0 (-0.093 to -0.009).
- vs ASK / INCUMBENT: 1224, 1225, 1226, 1227: no change (all include 0 both before and after; n 731 -> 670). Round 165 (tapered): candidate vs incumbent flips to **significantly worse** (game CI [+0.0021,+0.0169], date CI [+0.0032,+0.0171]); vs ask date-cluster [+0.0004,+0.0161] (game CI [-0.0007,+0.0163] still includes 0). Direction: the taper loses to the market once the artifact rows are removed.
- Round 1218: vs ask date-CI [+0.0031,+0.0146] (worse) -> [-0.0036,+0.0075] (includes 0); vs raw excluded 0 -> includes 0; vs cap date-CI now excludes 0 on the better side ([-0.0293,-0.0070]) but that is vs a cap arm, not the market.
- Round 164 (maker): "candidate worse than ask / incumbent" CIs (above_90 Brier, log loss, incumbent log loss) go from excluding 0 to including 0, i.e. the "loses to the price" finding is weaker without saturated rows; raw-comparison date CIs also lose significance.
- 1219, 1227 (vs ask/incumbent), 163 (micro, NFL): no flag changes.
Count of CI flag flips across all CIs in the 10 rounds: 30 (many are sub-band/date/sport cells), 0 point-estimate sign flips.

Confidence: **high** that the reruns are mechanically correct (baselines match the committed output exactly; exclusion rule is outcome-independent); **high** that no official verdict flips; **moderate** on interpretation, since these are exposed, reused, correlated samples and none of this is evidence of an edge. Every p/CI here is a look on an exposed sample; see `../look_ledger/` (this is the Nth look on a CLOSED sample, so read it as descriptive).

Reproduce: `python3 run_reruns.py && python3 compare.py && python3 headline.py && python3 test_satfilter.py`.
