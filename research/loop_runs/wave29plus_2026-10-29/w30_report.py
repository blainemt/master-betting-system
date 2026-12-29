"""Add comparison to actual saved approach and emit concise paper summary."""
import sys,json
from pathlib import Path
P=Path(__file__).resolve().parent; sys.path.insert(0,str(P)); import w30_season as w
from scripts import fit_cal_blend as fc
r=json.load(open(P/'W30_results.json')); data=json.load(open(P/'W30_market_replay.json')); saved=fc.load()
extra=[]
for slate in ('2026-10-21','2026-10-22','2026-10-28','2026-10-29'):
    te=[x for x in data if x['slate']==slate]
    if not te:continue
    train=[x for x in saved if x['slate']<slate]; old=fc.fit(train) if train else None
    for v in w.VAR[1:]:
        replacements={(x['event'],x['side'],x['p'],x['m']):x['predictions'][v] for x in data if x['slate']<slate}
        new=fc.fit([dict(x,p=replacements.get((x['event'],x['side'],x['p'],x['m']),x['p'])) for x in train]) if train else None
        for side in ('both','under'):
            rows=[x for x in te if side=='both' or x['side']=='under']; ys=[x['y'] for x in rows]; ev=[x['event'] for x in rows]
            extra.append(dict(slate=slate,variant=v,stage='vs_saved_raw',side=side,**w.compare(ys,[x['p'] for x in rows],[x['predictions'][v] for x in rows],ev)))
            if old:
                extra.append(dict(slate=slate,variant=v,stage='vs_saved_refit',side=side,**w.compare(ys,[fc.apply(old,x) for x in rows],[fc.apply(new,dict(x,p=x['predictions'][v])) for x in rows],ev)))
r['market']=[x for x in r['market'] if x['stage'] not in ('vs_saved_raw','vs_saved_refit')]; r['market'].extend(extra)
def fmt(x):return f"{x:.5f}"
def gain(x):return f"{x['brier_gain']:+.5f} [{x['brier_ci'][0]:+.5f}, {x['brier_ci'][1]:+.5f}]"
def wins(v):
    ps=[x for x in r['pseudo'] if x['variant']==v]; ms=[x for x in r['market'] if x['variant']==v]
    return all(x['brier_gain']>0 and x['logloss_gain']>0 for x in ps+ms) and r['full_refit_gate'][v]['pass_gate'] and r['coverage']['slates']['2026-10-29']>0
r['promotable']={v:wins(v) for v in w.VAR[1:]};json.dump(r,open(P/'W30_results.json','w'),indent=2)
s=['# W30 — Season boundary NBA means (paper only)','', '**Decision: no live promotion.** No candidate clears every required holdout/comparator. `combo`, runtime models, live calibration files, routines, and processes unchanged. No orders/authenticated requests/Odds API, database writes, commits or pushes.','',
'Precheck: searched NEGATIVE_RESULTS.md before work. Adjacent minutes/role and news-opportunity tests exist; exact season-boundary variant was untested. Used existing public ESPN caches only; no fetches. Both databases were left untouched (only master.db needed, opened with mode=ro).','',
'Protocol: baseline last-10 minutes × last-25 per-minute rates, K=150. Weighted: exponential half-life 3 player games, prior-season weight ×0.25 for minutes. Role: when current-season mean minutes differs ≥20% from prior-season window or team changes, use current-season minutes and same-team/current-season rate history. Shrink: K ∈ {0,50,150,450,1000}, chosen separately by stat on earlier Octobers only; combined applies all three. No candidate selected from test results. Pseudo lines fixed from baseline last-10 mean, shared across candidates.','',
'Historical evaluation merges/deduplicates nba_v2/box and nba_box caches. 2025 dispersion fitted before Oct 2025; 2026 uses shipped v1 r=[2,4,2,4]. Every feature/league rate excludes the target date. Market replay uses primary nba_box history only and unique first pregame contracts (same key/filter as fit_cal_blend.py), saved outcomes/no-vig. Oct 29 UTC rows belong to Oct 28 PT; no graded Oct 29 PT contracts available.','',
'Positive gains favor candidate. Intervals: paired event-clustered bootstrap, 3,000 resamples, 95%; contracts/stat outcomes within event remain together. Intervals are exploratory and not multiplicity-adjusted; few market events limit precision. No ROI claim.','', '## Coverage','', '| Cache / cohort | N |','|---|---:|']
for k in ('primary_rows','union_rows','matched_contracts'):s.append(f"| {k} | {r['coverage'][k]} |")
for k,n in r['coverage']['slates'].items():s.append(f'| PT {k} graded matched contracts | {n} |')
s+=['',f"Excluded unique NBA contracts: `{r['coverage']['exclusions']}`. Unsupported markets include composite props; no probabilities fabricated. Existing missing-history exclusions limit scope.",'','## Season-start pseudo lines','','| October | Variant | Contracts / events | Baseline Brier | Candidate Brier | Brier gain [95% CI] | Log-loss gain |','|---|---|---:|---:|---:|---|---:|']
for x in r['pseudo']:s.append(f"| {x['year']} | {x['variant']} | {x['n']} / {x['events']} | {fmt(x['baseline_brier'])} | {fmt(x['candidate_brier'])} | {gain(x)} | {x['logloss_gain']:+.5f} |")
s+=['','## Main-line Less market holdouts','','Matched replay controls for cache coverage/as-of rates. Saved comparator additionally checks actual historical model probabilities. Calibrators are refitted using strictly earlier PT slates with official fit/apply functions; no all-data calibrator scores its training observations. First slate can use earlier Oct 20 data when available.','','| PT slate | Variant | Stage | Under contracts / events | Brier gain [95% CI] | Log-loss gain |','|---|---|---|---:|---|---:|']
for x in r['market']:
    if x['side']=='under':s.append(f"| {x['slate']} | {x['variant']} | {x['stage']} | {x['n']} / {x['events']} | {gain(x)} | {x['logloss_gain']:+.5f} |")
s+=['','Both-side counts, losses and uncertainty are retained in W30_results.json (not just the Less subset).','','## Calibration gate','','Official scripts.fit_cal_blend walk_forward/fit/apply run in memory; main() intentionally avoided because it writes live params. Full gate preserves other sports and unmatched contracts; replaces matched NBA raw predictions only. Gate requires Brier AND log loss improvement vs own raw on every forward slate. Passing this gate alone does not establish superiority to the current calibrated approach.','','| Variant | Full official refit gate | NBA-only refit gate | All required comparisons |','|---|---|---|---|']
for v in w.VAR:s.append(f"| {v} | {r['full_refit_gate'][v]['pass_gate']} | {r['refit_gate'][v]['pass_gate']} | {r['promotable'].get(v,'comparator')} |")
s+=['','## Tuning provenance','','| Holdout | Prior train player-games | Earlier-October tuning player-games | Last training date | K shrink (PTS/REB/AST/3PM) | K combined |','|---|---:|---:|---|---|---|']
params=json.load(open(P/'W30_params.json'))
for year,p in params.items():s.append(f"| {year} | {p['train_n']} | {p['tune_n']} | {p['max_train']} | {p['K']['shrink']} | {p['K']['combined']} |")
s+=['','Tests: `python3 -m pytest -q tests/ -p no:cacheprovider`; **1317 passed, 1 skipped, 49 subtests passed** (82.92s); see W30_pytest.log.','', 'Artifacts: w30_season.py (reproducible offline runner), w30_report.py, W30_params.json, W30_results.json (all metrics/95% CIs/gates), W30_market_replay.json (saved and reconstructed probabilities), W30_run.log.','', 'Limitations: October 2025/2026 and historical coefficients have been examined in earlier research; this is a temporally honest replay, not a fresh blind confirmation. No archived pregame roster feed is required: role detection uses only observed earlier games and cannot anticipate a trade/new role before its first appearance. Same-day rest/DNPs and unsupported players are not invented. New October 29 PT grades and fresh forward slates are still needed.']
(P/'W30_SUMMARY.md').write_text('\n'.join(s)+'\n')
print(r['promotable'])
