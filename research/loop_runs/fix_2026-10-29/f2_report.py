"""Render F2 measured failures and transparent replay limits; no runtime writes."""
import json
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
OUT=Path(__file__).parent
ROOT=OUT.parents[2]
x=json.loads((OUT/'F2_results.json').read_text())

def pct(v):return 'N/A' if v is None else f'{v*100:.2f}%'
def interval(v,percent=False):
    if not v:return 'N/A'
    return '['+', '.join(f'{z*100:+.2f}pp' if percent else f'{z:+.6f}' for z in v)+']'
def gain(v,k):
    if not v.get('n'):return 'N/A'
    a=v['gain'][k];return f"{a['mean']:+.6f} {interval(a['ci95'])}"
def prob_interval(v):
    return 'N/A' if not v else '['+', '.join(pct(z) for z in v)+']'

def metric_table(data):
    out=['| Cohort | Rows / games | Model → candidate | Hit | Brier gain [95% CI] | Log-loss gain [95% CI] |','|---|---:|---:|---:|---|---|']
    for n,v in data.items():
        out.append(f"| {n} | {v['n']} / {v['games']} | {pct(v.get('model'))} → {pct(v.get('candidate'))} | {pct(v.get('hit'))} | {gain(v,'brier')} | {gain(v,'logloss')} |")
    return out
lines=['# F2 — completed-date calibration and selection audit','',
'**No promotion. Current live Model %, leg eligibility, and combo builders remain unchanged.** No candidate establishes both required loss gains on its intended affected cohort with valid current-incumbent provenance. No PROMOTED changelog line or kill switch was added.', '',
'All test events have PT dates before 2026-10-29. October 29 misses supplied motivation only. The fixed protocol and implementation corrections are in F2_PREREG.md. Expanding earlier-date residual fits use minimum five earlier games, G/(G+20) shrinkage, ±.10 cap, and [.001,.999] probability bounds. All paired score intervals resample whole games for 4,000 draws (seed 102902). Positive gain favors the candidate. Intervals condition on the already-fitted chronological forecasts and omit refit uncertainty. Empty or one-game panels have no defensible CI. October dates were reused in earlier research; this is chronological replay, not fresh blind evidence.', '',
'## Prior measured dead ends and pivot','',
'Searched NEGATIVE_RESULTS.md, iteration/CHANGELOG.md, and loop_runs/*/*_SUMMARY.md before testing all five requested ideas. W29 broad soft-price bands, W36 fitted blowout/minutes mixture, W44 same-game correlation/caps, and B6 Less correlation already failed. These were not retuned. F2 instead measured the actual C2 goal-book formula, fixed earlier-date residual corrections per leg type, and fixed selection diagnostics. Previous floor/calibration provenance limits remain binding.', '',
'## Affected-cohort score gates','']
affected={n:p['metrics']['affected'] for n,p in x['panels'].items()}
affected['B1 soft85 affected']=x['cohorts']['floor:soft85']['affected']
affected['B1 numeric live90 affected']=x['cohorts']['floor:numeric_live90']['affected']
lines+=metric_table(affected)
lines+=['', 'Probability-only changes keep the same test contracts and therefore the same realized hit before/after: no-goal affected 35/46 (76.09%); alt-line affected 808/986 (81.95%); B1 soft85 affected 136/150 (90.67%). Selection effects are reported separately below.', '', 'The 4,045-row floor panel is the current B1 50/50 blend of B1_predictions.current_live and book, rather than the obsolete unblended baseline. Its fitted floor artifact may include evaluated dates; it is explicitly retrospective and cannot authorize promotion. The relevant soft85 cohort is 270 rows / 25 games; affected subset is 150 / 14. Numeric live90 is only the probability/ask gate (20 / 17), not certified historical injury, floor-eligibility, freshness, or spread/minutes admission.', '',
'## NHL anytime-goal NO','',
'C2 Model is an arithmetic mean of Pinnacle/DraftKings two-way no-vig goal probabilities plus FanDuel one-way goal implied probability /1.07, complemented to NO. Calling the entire blend two-way no-vig is inaccurate. F2 reconstructs it with synchronized same-book pairs and latest pregame quotes. The original builder groups latest sides independently and used a morning quote window; this is a stricter as-of reconstruction, not a recovered original served forecast. No builder, placing script, or authenticated module was executed.', '']
ng=x['panels']['no_goal']['metrics']['pooled']
lines += [f"Graded history: {ng['n']} player-games / {ng['games']} games; Model {pct(ng['model'])}, realized {pct(ng['hit'])}; hit minus Model {ng['hit_minus_model']*100:+.2f}pp, 95% game CI {interval(ng['hit_minus_model_ci95'],True)}. This does not support general downward shrinkage of no-goal Model %.", '',
'| Fixed cohort | Rows / games | Model | Realized hit | Hit − Model 95% game CI |','|---|---:|---:|---:|---|']
for n,v in x['cohorts'].items():
    if n.startswith('no_goal:'):
        lines.append(f"| {n.split(':')[1]} | {v['n']} / {v['games']} | {pct(v.get('model'))} | {pct(v.get('hit'))} | {interval(v.get('hit_minus_model_ci95'),True)} |")
lines += ['', 'Prior position and TOI use earlier-date ESPN/native NHL boxes, explicit native player IDs and cached full-name mapping; last-five TOI needs three earlier games. Unknown roles remain unknown. No target-game TOI or final team score was used as a predictor. Two synchronized requested two-way books are unavailable together in the graded cohort (n=0); most usable incumbent blends are one paired book plus FanDuel. Low-TOI and defense filters do not prove positive calibration residual. The defense subgroup has favorable loss gains for the global shrink model on only 7 rows, but the preregistered global correction fails; a newly chosen defense-only correction would be a post-outcome parameter choice and is not promoted. Model≥.85 has one game, so its apparent 100% hit rate cannot establish a robust eligibility rule.', '',
'## Alt spreads and alt totals','',
'C1 fixed formulas are reconstructed from paired pregame sportsbook main-line proxies: NBA Normal SD 13 spread /17 total, NFL 13.5, NHL Poisson total and ML-matched Skellam spread. Positive-handicap spreads represent NO on the other team covering a large spread; totals use Under on an alternate total above the main. Pushes and integer NHL main totals are excluded. Quotes must precede start; anchors must be at or before the retained contract quote. Main-line proxy uses latest pairs per book, same-time strike nearest .5, then modal strike across books and median no-vig. These are distribution reconstructions, not certified served forecasts.', '']
lines+=metric_table(x['panels']['alt_game_lines']['metrics']['by_type'])
lines+=['', 'No alt type clears both score CIs. NHL spread improves Brier but its log-loss interval crosses zero. NFL has one final game and no earlier five-game fit. No cross-sport shrink factor was inferred from pooled results.', '',
'## Player floors and pregame risk','',
'B1 soft85 reliability and risk strata (Model≥.85, ask .80–.97) are more relevant than arbitrary high rungs. No extra blowout or minutes threshold was selected from outcomes. Existing live 28-minute and 10.5-spread gates remain.', '']
risk={k:v for k,v in x['cohorts'].items() if k.startswith('floor:soft85:')}
lines+=metric_table(risk)
lines+=['', '| Soft cohort / type | Rows / games | Model | Hit | Hit − Model 95% game CI |','|---|---:|---:|---:|---|']
for n,v in x['cohorts']['floor:soft85']['by_type'].items():lines.append(f"| {n} | {v['n']} / {v['games']} | {pct(v['model'])} | {pct(v['hit'])} | {interval(v['hit_minus_model_ci95'],True)} |")
lines+=['', 'All-floor threshold strata, complementary strata, date-specific metrics, and fits are retained in F2_results.json. The fitted blowout mixture itself was already a measured dead end and was not repeated. Missing historical eligibility and role confirmations prevent a certified served floor-gate replay.', '',
'## Simulated Best 20 / selection hit rates','',
'Top min(20, available) per PT date, Model-descending, one/player or one game-line family/event; baseline cap three/game. Fixed variants cap one/two per game, two/team, min85, defense, low prior TOI, earlier-date type residual below −3pp exclusion, or shrink ranking. This is a probability-ranked numerical diagnostic, not the production EV-ranked combo builder or a reproduction of full historical Best20 admission. Availability changes are explicit; a one-leg result is not relabeled a Best20.', '',
'| Panel / rule | Incumbent n / hit | Candidate n / hit | Hit gain 95% paired game CI |','|---|---:|---:|---|']
for name,p in x['panels'].items():
    for rule,v in p['selection'].items():
        if rule=='baseline':continue
        lines.append(f"| {name} / {rule} | {v['incumbent']['n']} / {pct(v['incumbent'].get('hit'))} | {v['candidate']['n']} / {pct(v['candidate'].get('hit'))} | {interval(v['hit_gain_ci95'],True)} |")
lines+=['', 'Selection intervals resample the union of games in both selected pools, preserving paired wins and denominators even for dropped games. Empty-bootstrap denominators are omitted. Sparse/one-game candidate cohorts cannot support a practical rule despite occasional favorable conditional intervals. No selection-only rule changes probabilities, so its hit-rate gain alone does not satisfy the mandatory both-loss gate. No goal/team restriction, cap, or per-type exclusion qualifies.', '',
'## Combo size, payout and joint calibration','',
'Each size is formed before inspecting that slate’s outcomes. Products assume independence; products of shrunk marginals are also uncalibrated joints. **Joint-calibrated probability is unavailable**, because W44/B6 did not validate a joint model. We report products versus actual all-hit instead of calling them joint-calibrated. Assumed price is ask-product ×2.460746537486523, bounded below by .0005; fill>$1 is infeasible. This historical haircut is not an executable combo quote and excludes fees. Short-stack probability wins can coexist with infeasible price assumptions. Only feasible stacks enter prior-date size choice, with two earlier slates required.', '',
'| Panel / min Model / max 3 per game | Legs | Available slates / feasible | Product / shrunk product | Realized all-hit | Connected-slate 95% hit CI |','|---|---:|---:|---:|---:|---|']
for name,p in x['panels'].items():
    for key,threshold in [('combos','.85'),('combos_incumbent_min75','.75')]:
        if key not in p:continue
        for v in p[key]['by_size']:
            if v['cap']!=3:continue
            lines.append(f"| {name} / {threshold} | {v['n']} | {v['slates']} / {v['feasible_slates']} | {pct(v['mean_product'])} / {pct(v['mean_shrunk_product'])} | {pct(v['realized_hit'])} | {prob_interval(v['realized_hit_ci95_connected_slate'])} |")
lines+=['', 'Game-overlapping multi-game stacks are connected by slate, so stack intervals resample whole slate components, not legs or overlapping tickets. Only 2–4 slates exist per configuration; percentile intervals can be degenerate at 100% and do not certify reliability. Different sizes sometimes have different available dates and must not be compared as matched trials. Complete cap-one/two/three simulations, joint Brier/log-loss CIs and prior-date chosen sizes are in JSON. No reliable size-versus-payout optimum is identified, and no independent joint-calibration claim is made.', '',
'## Real-combo records (descriptive only)','',
'Only past files were read. The ledger supplies 93 graded contracts; missing grades remain unknown. Saved original Model products do not represent the current B1 incumbent and are never fitted or pooled into OOS tests.', '',
'| Historical file | Legs | Ledger-graded | Locked misses | All hit |','|---|---:|---:|---:|---:|']
for r in x['real_combo_audit']['records']:lines.append(f"| {r['file']} | {r['legs']} | {r['graded']} | {r['locked_misses']} | {r['all_hit'] if r['all_hit'] is not None else 'unknown'} |")
legacy=json.loads((ROOT/'research/kalshi_postmortem/raw/portfolio.json').read_text())
settlements=[r for r in legacy['/trade-api/v2/portfolio/settlements?limit=200']['settlements'] if datetime.fromisoformat(r['settled_time'].replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()<'2026-10-29']
lines += ['', f"Cached legacy postmortem portfolio: {len(settlements)} settlements before Oct29 PT, {sum(r['market_result']=='yes' for r in settlements)} YES outcomes. These older mixed-sport portfolios lack the current per-leg Model/eligibility and independent event-exposure panel. They are descriptive loss history, not calibration data for current B1 or proof that shorter stacks improve payout-adjusted return. Only local cached JSON was read; no portfolio API was called.", '']
lines+=['', 'The files labeled live/just-started are not evidence for a pregame correction. Partial Oct21 postmortems were not treated as final results. Oct28 real stacks contain 1/42, 13/42 and 5/20 ledger-locked misses; these establish failed stacks but cannot identify an optimal number of legs from three overlapping selections.', '',
'## What remains untested','',
'No background test is still running at completion. A fresh forward test still needs exact served B1/no-goal/alt Model versions, synchronized book pairs, pregame eligibility and role/TOI, retained team/game identity and executable combo quotes across many new PT dates. Goal-book two-way-only calibration, NHL SOG B1 risk, NFL alt shrink and an independently joint-calibrated size optimizer remain unestablished; missing data were not invented. Freeze the F2 formulas rather than retuning these reused dates.', '',
'## Validation and exact changed files','',
'Reproduce: `OPENBLAS_NUM_THREADS=1 python3 research/loop_runs/fix_2026-10-29/f2_audit.py`, then `python3 research/loop_runs/fix_2026-10-29/f2_report.py`. Full suite: see F2_pytest.log. Seven research safeguard tests cover earlier-date/type isolation, whole-game bootstrap, same-time pairs, tip embargo/PT dates, unavailable cohorts, paired dropped games and mixed Kalshi price encoding.', '',
'No live code, list, DB row, real-bet file, routine, cron or process was altered by F2. No network, order, RFQ, authenticated Kalshi call, paid Odds API call, commit or push was performed. Source SQLite access is only `file:...?mode=ro` on master.db; snapshots.db and odds_hist.db were not opened by the evaluation runner. The initial inventory inspected all three through mode=ro. Existing unrelated workspace modifications were preserved.']
files=['research/NEGATIVE_RESULTS.md','tests/test_f2_audit.py']+[f'research/loop_runs/fix_2026-10-29/{n}' for n in ['F2_PREREG.md','f2_audit.py','f2_report.py','F2_predictions.json','F2_results.json','F2_run.log','F2_pytest.log','F2_SUMMARY.md']]
lines += ['',*['- `'+p+'`' for p in files], '']
test_log=(OUT/'F2_pytest.log').read_text() if (OUT/'F2_pytest.log').exists() else ''
last=next((line for line in reversed(test_log.splitlines()) if 'passed' in line and 'subtests' in line),'Full suite still running; consult F2_pytest.log.')
lines += ['Full required command: `python3 -m pytest -q tests/ -p no:cacheprovider`. Result: **'+last+'**.', '']
(OUT/'F2_SUMMARY.md').write_text('\n'.join(lines))
