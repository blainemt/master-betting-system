"""Read-only admission reliability burn; python3 -m research.cal89.wave19_reliability."""
import hashlib
import json
import sqlite3
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from engine import parlay_rules as rules
from research.cal89.wave10_backtest import ROOT, load, load_live, numeric, date_of, summary

DEST = ROOT / 'research/loop_runs/confident_picks_wave19_2026-10-28'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def metrics(rows):
    rows = [r for r in rows if type(r.get('y')) is int and r['y'] in (0, 1)]
    out = summary(rows)
    n = len(rows)
    ask = sum(r['ask'] for r in rows)/n if n else None
    out.update(mean_ask=ask, hit_minus_ask=out['hit_rate']-ask if n else None,
               hit_minus_model=out['hit_rate']-out['mean_model'] if n else None,
               ask_brier=sum((r['ask']-r['y'])**2 for r in rows)/n if n else None,
               model_minus_ask_brier=sum((r['p']-r['y'])**2-(r['ask']-r['y'])**2 for r in rows)/n if n else None,
               unit_contract_profit_before_fees=sum(r['y']-r['ask'] for r in rows),
               wilson_lower_above_mean_ask=out['wilson95'][0]>ask if n else None)
    return out


def main():
    with sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True, timeout=60) as c:
        c.row_factory=sqlite3.Row; c.execute('BEGIN')
        rows, conflicts=load(c)
        quota=dict(c.execute('SELECT * FROM oa_log ORDER BY id DESC LIMIT 1').fetchone())
        inventory={t:c.execute(f'SELECT count(*) FROM {t}').fetchone()[0] for t in ('pick_log','list_snapshots','forecasts','list_grades')}
        forecast_n=c.execute('SELECT count(*) FROM forecasts WHERE prob>=.89 AND y IS NOT NULL').fetchone()[0]
    live, coverage=load_live(); rows+=live
    archive_path=ROOT/'research/cal89/results.json'
    rows += [dict(r,p=r.get('model_p'),ask=r.get('price'),date=date_of(r.get('start_utc'))) for r in json.loads(archive_path.read_text())['rows'] if r['source']=='real_kalshi']
    # Local, previously fetched ESPN final receipt; no network calls or retrospective model reconstruction.
    receipts=[]; attempts=[]
    for r in rows:
        if not numeric(r) or r.get('y') is not None: continue
        path=ROOT/f"research/loop_runs/confident_picks_wave18_2026-10-28/W3_espn_{r.get('event_id')}.json"
        attempt=dict(source=r['source'],source_id=r['source_id'],result=None)
        if not path.exists():
            attempt['reason']='No exact local ESPN receipt; remains ungraded'
        else:
            from models.harness import norm_name
            j=json.loads(path.read_text()); comp=j['header']['competitions'][0]
            matches=[]
            for team in j.get('boxscore',{}).get('players',[]):
                for group in team.get('statistics',[]):
                    for a in group.get('athletes',[]):
                        if norm_name(a['athlete']['displayName'])==norm_name(r.get('player') or ''):
                            matches.append(dict(zip(group['keys'],a.get('stats') or [])))
            stat={'PROP:player_points':'points','PROP:player_rebounds':'rebounds','PROP:player_assists':'assists'}.get(r.get('market'))
            if comp['status']['type'].get('completed') is True and str(comp['id'])==str(r['event_id']) and date_of(comp['date'])==r['date'] and len(matches)==1 and stat in matches[0]:
                actual=float(matches[0][stat])
                if actual != r['line']:
                    r['y']=int(actual<r['line']) if r.get('selection')=='under' else int(actual>r['line'])
                    r['grade_provenance']=dict(path=str(path.relative_to(ROOT)),sha256=digest(path),actual=actual)
                    attempt.update(result=r['y'],reason='Exact local ESPN final player/stat/line',**r['grade_provenance'])
                    receipts.append(r['grade_provenance'])
            if attempt['result'] is None: attempt['reason']='Missing/ambiguous player/stat, push, or event not verified final'
        attempts.append(attempt)
    candidates=[]; nights=defaultdict(list)
    for r in rows:
        nights[(r['source'],r.get('timing','unknown'),r['date'])].append(r)
        if numeric(r):
            ok,reasons=rules.admit(r)
            candidates.append(dict(r,full_admitted=ok,exclusion_reasons=reasons,
                ask_provenance='logged execution-price proxy' if r['source']=='pick_log' else 'archived price; inherited source semantics'))
    groups=defaultdict(list)
    for r in candidates:
        kind='props' if r.get('player') else 'game_lines'
        for k in ('all',kind): groups[(r['source'],r.get('timing','unknown'),k)].append(r)
    cohorts={}
    for key,rs in sorted(groups.items()):
        cohorts['/'.join(key)]=dict(captures=len(rs),numeric=metrics(rs),full_admission=metrics([r for r in rs if r['full_admitted']]),
            by_night={d:dict(numeric=metrics([r for r in rs if r['date']==d]),full_admission=metrics([r for r in rs if r['date']==d and r['full_admitted']])) for d in sorted({r['date'] for r in rs})})
    previous_path=ROOT/'research/loop_runs/confident_picks_wave18_2026-10-28/W3_harvest.json'
    previous=json.loads(previous_path.read_text())
    old={(r['source'],str(r['source_id'])) for r in previous['numeric_candidates'] if r['full_admitted'] and type(r.get('y')) is int}
    admitted=[r for r in candidates if r['full_admitted'] and type(r.get('y')) is int]
    auxiliary={}
    for db, tables in [('game_lines',('game_results','game_lines')),('snapshots',('raw_blob','kalshi_ladder_snapshot','kalshi_alt_cache'))]:
        with sqlite3.connect(f'file:{ROOT}/data/{db}.db?mode=ro',uri=True) as c:
            auxiliary[db]={t:c.execute(f'SELECT count(*) FROM {t}').fetchone()[0] for t in tables}
    report=dict(status='NOT-READY',generated_at=datetime.now(timezone.utc).isoformat(),
        rules=dict(our_model_p_min=.89,ask_min_exclusive=0,ask_max=.90,model_minus_ask_max=.15,full_production_gates_unchanged=True),
        inventory=inventory,auxiliary_inventory=auxiliary,input_rows=len(rows),conflicts=conflicts,live_coverage=coverage,
        night_coverage={'/'.join(k):dict(captures=len(rs),binary=sum(type(r.get('y')) is int for r in rs),numeric=sum(numeric(r) for r in rs)) for k,rs in sorted(nights.items())},
        cohorts=cohorts,numeric_candidates=candidates,local_grade_attempts=attempts,receipts=receipts,
        expansion=dict(new_full_admitted_graded=sum((r['source'],str(r['source_id'])) not in old for r in admitted),full_admitted_graded=len(admitted),admitted_nights=sorted({r['date'] for r in admitted}),graded_high_forecasts_without_exact_kalshi_pair=forecast_n),
        model_promotion=False,admission_changes=False,odds_api_calls=0,network_calls=0,orders=0,odds_api_latest_logged=quota,
        provenance=dict(previous_report_sha256=digest(previous_path),archive_sha256=digest(archive_path),rules_sha256=digest(ROOT/'engine/parlay_rules.py'),script_sha256=digest(Path(__file__))),
        methodology=['Earliest exact contract before filtering, later outcomes only; conflicting grades excluded by inherited loader.',
        'Source cohorts overlap and are never pooled. Numeric diagnostics do not waive NBA role or other full admission gates.',
        'Frozen captured model probabilities only; never market mid or reconstructed probabilities. Post-start and live cohorts are separate from pregame.',
        'Wilson 95% is descriptive and assumes independent contracts; shared games, alternate lines and one night invalidate an independent OOS claim.',
        'Ask is a price benchmark including spread/fees limitations, not a calibrated fair probability. Profit excludes fees/slippage.',
        'No new held-out dates can be manufactured from grades: historical game_results lack paired frozen model probabilities and exact Kalshi asks; forecasts are not joined to unrelated contracts.',
        'No historical fit cutoff or untouched multi-day holdout is established. This is an observational reliability audit, not certified OOS validation.',
        'Local grade receipts never establish pregame starter/lineup confirmation. Missing grades remain missing; no DNP-to-win inference.'])
    DEST.mkdir(exist_ok=True)
    (DEST/'W2_reliability.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    pc=lambda x:'—' if x is None else f'{x:.2%}'
    lines=['# Wave19 W2 admission reliability burn','', '**NOT-READY. Report only; no admission or model-weight changes.**', '',
        f"Refreshed {len(rows):,} earliest-contract source records. Additional full admitted graded contracts versus Wave18: {report['expansion']['new_full_admitted_graded']}. Full admitted graded sample: {len(admitted)} contracts on {len(report['expansion']['admitted_nights'])} night(s).",'',
        'Fixed intersection: OUR model_p ≥0.89, 0 < Kalshi ask ≤0.90, model_p − ask ≤0.15. Full admissions also retain every production gate, including NBA role confirmation. Numeric props below remain diagnostics.', '',
        '| Source / timing / kind | Gate | Wins/N | Hit rate | Wilson 95% | Mean model | Mean ask | Hit − ask | Model Brier / ask Brier |',
        '|---|---|---:|---:|---|---:|---:|---:|---:|']
    for key,group in cohorts.items():
        if key.endswith('/all'): continue
        for gate in ('numeric','full_admission'):
            m=group[gate];ci=m['wilson95']
            lines.append(f"| {key} | {gate} | {m['wins']}/{m['n']} | {pc(m['hit_rate'])} | {pc(ci[0])}–{pc(ci[1])} | {pc(m['mean_model'])} | {pc(m['mean_ask'])} | {pc(m['hit_minus_ask'])} | {('—' if m['brier'] is None else format(m['brier'], '.4f'))} / {('—' if m['ask_brier'] is None else format(m['ask_brier'], '.4f'))} |")
    lines += ['', 'The nine admitted contracts remain October 21 live NBA spreads/totals across two games. Alternate lines share outcomes. There is no admitted graded pregame or confirmed-prop sample and no multi-night admitted evidence. A 9/9 result cannot justify a promotion; the descriptive lower Wilson bound is below the mean ask.', '',
        'Expanded coverage checks include local master records, every scan with local finals, frozen real-Kalshi archive, local ESPN final receipts, and auxiliary game-line/snapshot inventories. No additional admitted graded night was recoverable. Existing game results and high-probability forecasts cannot supply missing contemporaneous exact-contract model/ask pairs. Re-reading the prior ESPN receipt recovers the same diagnostic prop grade, not a new observation versus Wave18.', '',
        *report['methodology'], '',
        f"Odds API calls: 0; latest logged remaining: {quota['remaining']} (>10,000). Network calls: 0. Orders: 0. No production writes. Local-only commit; no push.", '',
        'Reproduce: `python3 -m research.cal89.wave19_reliability`. Exact candidates, exclusions, nightly coverage, source hashes, price comparison and Brier metrics are in `W2_reliability.json`.']
    (DEST/'W2_SUMMARY.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(report['expansion'])); print(json.dumps(cohorts,indent=1))

if __name__=='__main__': main()
