"""Render persisted audit tables; no network or database access."""
import json
from pathlib import Path
P=Path(__file__).parent
r=json.loads((P/'W29_results.json').read_text());t=r['tables']
def pct(x):return '—' if x is None else f'{100*x:.1f}%'
def ci(x):return f'[{100*x[0]:+.1f}, {100*x[1]:+.1f}]'
def table(groups):
 lines=['| Group | Rungs / events | Ask | Mid | Floor model (n) | Hit | Hit − ask (95% event CI, pp) |','|---|---:|---:|---:|---:|---:|---:|']
 for k,v in sorted(groups.items()):
  if v['n']:lines.append(f"| {k} | {v['n']} / {v['events']} | {pct(v['ask'])} | {pct(v['mid'])} | {pct(v.get('model'))} ({v.get('model_n',0)}) | {pct(v['hit'])} | {100*v['excess']:+.1f} {ci(v['excess_ci'])} |")
 return '\n'.join(lines)
full=['# W29 calibration detail',table(t['market_floor']), '\n## Soft quotes (ask ≥75¢) by market/floor',table(t['market_floor_soft']), '\n## Date × ask bucket (lower bound in cents)',table(t['bucket_date']), '\n## Date × market, asks 75–89¢',table(t['date_market_soft'])]
(P/'W29_CALIBRATION.md').write_text('\n\n'.join(full)+'\n')
lines=['# W29 — Kalshi soft-floor pricing audit','Paper only. Broad soft-band rules fail date holdouts; no robust rule established; no `kalshi_underpriced` or `combo_value` change. `combo` and all production code remain unchanged.',
'Negative-results precheck found related floor calibration and ladder research, but no prior full last-pregame-quote pricing audit. This tests the unselected ladder rather than the selected real stacks.',
f"## Coverage\n\nCutoff {r['cutoff']}. {r['snapshot_unique']} unique mapped pregame tickers; recovered {r['recovered_rows']} snapshot rows with missing event metadata. {r['unmapped_unique']} unique tickers remain unmapped ({r['unmapped_rows']} raw rows by league). Public ESPN finals cached in `data/raw/w29_boxes/`; missing NBA finals copied to `data/raw/nba_box/`. Fetch errors: {r['fetch_errors']}. Exclusions: `{r['excluded']}`. Unresolved players stay unresolved; explicit nonparticipation is excluded, not counted as a loss.",table(t['league']),
'## Ask calibration',table(t['ask_buckets']),
'Buckets are [80,85), [85,90), [90,95), [95,100) cents; the final bucket includes 99¢ and excludes 100¢. Ask is a purchase-price benchmark including spread, not a fair-probability estimate. Mid=(bid+ask)/2; crossed/missing bids are excluded from mid metrics. No fees or combo-fill markup is deducted, so negative excess already fails before those costs. All quotes are included regardless of size, spread or age; a last observed pregame quote need not be fresh or executable.',
'## Chronological holdouts',table(t['date_soft']),
'Oct 21 is exploratory; Oct 22, Oct 23 and Oct 28 are later date evaluations. No rule is refitted using a holdout outcome. The fixed 75–89¢ band does not show consistent underpricing. The apparent 80–84¢ aggregate advantage must also survive each date:',table({k:v for k,v in t['bucket_date'].items() if k.endswith(':80')}),
'## Model disagreement (absolute model−ask ≥5 pp)',
'| Direction | Rungs / events | Model | Ask | Hit | Ask Brier → model Brier | Brier gain (95% event CI) |\n|---|---:|---:|---:|---:|---:|---:|']
for k,v in sorted(t['disagreement'].items()):
 lines[-1] += f"\n| {k} | {v['n']} / {v['events']} | {pct(v.get('model'))} | {pct(v['ask'])} | {pct(v['hit'])} | {v['brier_ask_matched']:.5f} → {v['brier_model']:.5f} | {v['brier_gain']:+.5f} [{v['brier_gain_ci'][0]:+.5f}, {v['brier_gain_ci'][1]:+.5f}] |"
lines += ['Positive gain favors the model. When model exceeds ask, pooled accuracy does not validate the claimed edge. Complete per-date disagreement losses and per-market/floor calibration are in `W29_results.json` and `W29_CALIBRATION.md`.',
'## As-of method and limits',
'One latest snapshot strictly before scheduled tip per ticker, after repairing event metadata from unique existing links/date-team matches; pregame rows at tip are excluded. Scheduled time is the observable pregame boundary, not a claim about actual first-play time. PT game dates define holdouts. All SQLite opens use `file:...?mode=ro`.',
'NBA features use only games on dates strictly before the quote date: last-10 minutes × last-25 shrunk per-minute rates, with prior-only running league rates. Shape selection and per-floor correction use `engine/floor_cal` on completed months strictly before the quote month; selected dispersion may then refit counts strictly before quote date. Historical coefficients are the fixed earlier-trained v1 comparator. Final current floor artifact is never loaded. Unsupported rungs use the as-of chosen NB shape without a floor correction; these are extrapolations, not eligible live floors. NHL points uses the existing diagnostic prior-only same-season last-10 mean shrunk toward .5, with as-of shape/correction; native abbreviated names require a unique initial/surname match. No floor model exists for NBA PRA or NHL goals: their model probability stays null. NFL has no final historical game here. Model comparisons use matched subsets only; missing probabilities are never invented.',
'All uncertainty resamples entire events (4,000 bootstrap draws, seed 29); nested rungs and players in a game stay together. These are descriptive 95% percentile intervals, without multiplicity correction. One-event intervals are degenerate and provide no defensible uncertainty estimate; two-event holdouts are extremely weak. Same-day cross-game shocks and repeated players across dates can further understate uncertainty. Cached backfilled finals reconstruct prior public information; historical ingestion/injury timestamps cannot be fully verified. Missing player grades may cause selection bias. Model means use available modeled subsets; ask/mid/hit columns cover all graded rows, so compare Brier losses only on matched subsets in the JSON. This short recorder window cannot establish systematic market efficiency or inefficiency.',
'## Validation',
'`python3 -m pytest -q tests/ -p no:cacheprovider`: **1317 passed, 1 skipped, 49 subtests passed** (58.01 s). Production files untouched. Recorder PID 103032 and `python3 app.py` remain running. No orders/RFQs/authenticated requests, Odds API, database writes, routines, process changes, commits or pushes.',
'Artifacts: `w29_audit.py` (reproducible public-cache audit), `W29_rungs.json` (all graded contracts), `W29_asof_params.json` (past-only model parameters), `W29_results.json` (full metrics and exclusions), `W29_CALIBRATION.md` (market/floor detail), `W29_pytest.log`.']
(P/'W29_SUMMARY.md').write_text('\n\n'.join(lines)+'\n')
