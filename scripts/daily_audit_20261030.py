"""Read-only Oct 30 operator evidence export; never reconstructs frozen forecasts."""
import hashlib
import json
import sqlite3
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import fit_cal_blend as fc
import daily_top50

OUT = ROOT / 'data/iteration'
DATE = '2026-10-29'
BACKUP = '/workspace/backups/master-betting/master.db.bak-20261030-preloop'


def main():
    c = sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True, timeout=120)
    c.row_factory = sqlite3.Row
    c.execute('ATTACH DATABASE ? AS before', (BACKUP,))
    audit = {}
    for table, excluded in {
        'pick_log': {'result', 'actual', 'graded_at', 'close_fair', 'close_captured_at', 'close_status'},
        'forecasts': {'status', 'y', 'actual', 'graded_at'},
        'list_snapshots': set(),
    }.items():
        cols = [r[1] for r in c.execute(f'PRAGMA table_info({table})') if r[1] not in excluded]
        # Detect changes to all original fields, including original frozen probabilities.
        condition = ' OR '.join(f'a."{col}" IS NOT b."{col}"' for col in cols if col != 'id')
        changes = [r[0] for r in c.execute(f'SELECT a.id FROM before.{table} a LEFT JOIN main.{table} b ON a.id=b.id WHERE b.id IS NULL OR {condition}')]
        audit[table] = dict(original_rows=c.execute(f'SELECT count(*) FROM before.{table}').fetchone()[0], changed_original_ids=changes)
    paths = json.loads(Path('/tmp/daily1030-frozen.json').read_text())
    audit['frozen_files_changed'] = [p for p, h in paths.items() if hashlib.sha256((ROOT/p).read_bytes()).hexdigest() != h]
    audit['frozen_files_diff_vs_git'] = subprocess.check_output(['git','diff','HEAD','--',*paths], cwd=ROOT).decode()
    counts = {}
    for table, field in [('pick_log','result'),('ticket_log','result'),('forecasts','y')]:
        counts[table] = dict(newly_graded_existing=c.execute(f'SELECT count(*) FROM {table} a JOIN before.{table} b USING(id) WHERE b.{field} IS NULL AND a.{field} IS NOT NULL').fetchone()[0],
                             new_rows=c.execute(f'SELECT count(*) FROM {table} WHERE id NOT IN (SELECT id FROM before.{table})').fetchone()[0])
    counts['list_grades_added'] = c.execute('SELECT (SELECT count(*) FROM main.list_grades)-(SELECT count(*) FROM before.list_grades)').fetchone()[0]
    counts['new_pick_results'] = dict(c.execute('SELECT result,count(*) FROM pick_log WHERE id NOT IN (SELECT id FROM before.pick_log) GROUP BY result').fetchall())
    unresolved = [dict(r) for r in c.execute('SELECT p.id,p.league,p.event_id,p.player,p.market,p.selection,p.line FROM pick_log p JOIN events e USING(event_id) WHERE p.result IS NULL AND e.completed=1')]
    (OUT/'unresolved_2026-10-30.json').write_text(json.dumps(unresolved, indent=1))
    audit.update(grading=counts, unresolved_finished=dict(Counter(r['league'] for r in unresolved)))
    (OUT/'audit_2026-10-30.json').write_text(json.dumps(audit, indent=2))
    lists = []
    for s in c.execute("SELECT * FROM list_snapshots WHERE version=1 AND (tag LIKE 'list:top50_props:%' OR tag LIKE 'list:top100_all:%') ORDER BY list_date,tag"):
        grades = daily_top50.grades(c, s['id'])
        lists.append(dict(snapshot_id=s['id'],tag=s['tag'],date=s['list_date'],n=s['n'],results=dict(Counter(grades.values())),pending=s['n']-len(grades)))
    (OUT/'list_results_2026-10-30.json').write_text(json.dumps(lists, indent=2))
    prior = fc.fit([r for r in fc.load() if r['slate'] < DATE])
    source = ROOT/'research/postmortems/final_2026-10-29_work'
    board = [json.loads(s) for s in (source/'board_graded.jsonl').read_text().splitlines()]
    def enrich(r):
        r = dict(r)
        p = r.get('model_prob') if r.get('genuine_model') else None
        m = r.get('book_nv')
        r['calibrated_prior_only'] = fc.apply(prior, dict(p=p,m=m,side=r['side'],league=r['sport'])) if p is not None else None
        cause, evidence = None, None
        if r['result'] == 'loss':
            cause, evidence = 'noise', 'Single outcome; no demonstrated systematic cause.'
            delta, mean = r.get('minutes_vs_prior'), r.get('prior_minutes_mean')
            if delta is not None and mean and ((r['side']=='under' and delta >= .15*mean) or (r['side']=='over' and delta <= -.15*mean)):
                cause, evidence = 'minutes/TOI', f'Actual minutes minus prior mean = {delta:.2f}; association only.'
            elif p is not None and m is not None and p-m >= .15:
                cause, evidence = 'market qualification', f'Model minus captured book = {p-m:.1%}; model bias hypothesis requires OOS confirmation.'
        r.update(root_cause=cause, cause_evidence=evidence)
        return r
    board = [enrich(r) for r in board]
    groups = {
        'confident_pregame_80plus': [r for r in board if r.get('genuine_model') and r.get('pregame_eligible') and (r.get('model_prob') or 0)>=.8],
        'less_board': [r for r in board if any(t.startswith('list:unders:') for t in r.get('list_membership',[]))],
        'passed_on_hits': [r for r in board if not r.get('listed') and r['result']=='win' and r.get('pregame_eligible')],
        'easy_hits_80plus': [r for r in board if r['result']=='win' and r.get('genuine_model') and (r.get('model_prob') or 0)>=.8 and r.get('pregame_eligible')],
    }
    # Preserve the research audit's actual slip membership; first slip played only 14/20.
    slips = json.loads((source/'graded.json').read_text())
    for name, rows in slips.items():
        selected = rows[:14] if name=='slip1_best20_v1' else rows
        groups[name] = []
        for original in selected:
            r = dict(original)
            p, m = r.get('model'), r.get('book')
            r['calibrated_prior_only'] = fc.apply(prior, dict(p=p,m=m,side=r['side'],league=r['league'])) if p is not None else None
            r['root_cause'] = 'unresolved' if r.get('result') not in ('hit','miss','win','loss') else 'noise' if r.get('result') in ('miss','loss') else None
            r['cause_evidence'] = 'See matched board context and source report; no single miss establishes systematic cause.'
            matched = next((b for b in board if (b.get('player'), b.get('stat'), b.get('side'), b.get('line'), b.get('sport')) == (r.get('player'), r.get('stat'), r.get('side'), r.get('line'), r.get('league'))), None)
            if matched:
                r.update(root_cause=matched['root_cause'], cause_evidence=matched['cause_evidence'],
                         minutes_vs_prior=matched.get('minutes_vs_prior'), prior_minutes_mean=matched.get('prior_minutes_mean'))
            groups[name].append(r)
    combos = [r for r in json.loads((OUT/'real_kalshi.json').read_text()) if '20261029' in r['id']]
    for combo in combos:
        receipt = json.loads((ROOT/combo['legs_file']).read_text())
        receipt = receipt.get('legs') if isinstance(receipt,dict) else receipt
        for settled, saved in zip(combo['legs'], receipt):
            settled['saved_model'] = saved.get('hit_prob', saved.get('model_live', saved.get('model')))
            settled['saved_calibrated'] = saved.get('calibrated', saved.get('cal'))
            settled['saved_book'] = saved.get('book_nv')
            settled['saved_ask'] = saved.get('yes_ask', saved.get('ask'))
            settled['root_cause'] = 'noise' if settled['result']=='loss' else None
            settled['cause_evidence'] = 'No new systematic change passes the OOS promotion gate.' if settled['result']=='loss' else None
    summary = {k:dict(n=len(v),results=dict(Counter(r.get('result') for r in v))) for k,v in groups.items()}
    doc = dict(date=DATE, sources=[str(source.relative_to(ROOT)), 'pick_log/ticket_log via normal guarded grader', 'data/real_bets','data/real_kalshi_combos.jsonl'],
               calibration='Prior-night-only counterfactual, not original displayed calibration. Saved calibrated values are retained separately; missing model/book values stay null.',
               interpretation='Root causes are hypotheses. No inferred injury or stale-line cause without evidence. Slips use saved source audit; no inferred payout. Passed-on hits are descriptive selection analysis, not a tested strategy.',
               model_decision='No new distribution or angle promoted from this one slate; preserve game-clustered bootstrap and >=2 slate-date gate.',
               summary=summary,groups=groups,real_combos=combos)
    (OUT/f'postmortem_{DATE}.json').write_text(json.dumps(doc,indent=1))
    pc=lambda x:'—' if x is None else f'{x:.1%}'
    lines=[f'# Post-mortem — {DATE}', '',doc['calibration'],'',doc['interpretation'],'',doc['model_decision'],'',
           'Detailed cached context, all-history OOS probes and measured TOI/PP associations: [source report](../../research/postmortems/final_2026-10-29.md). Cohorts overlap. Injury/lineup and stale-line causes are unassigned without evidence.','']
    for name, rows in groups.items():
        lines += [f'## {name}', '',json.dumps(summary[name]),'','| Player / market / side / line | Model | Prior calibrated | Book | Actual | Result | Cause / evidence |','|---|---:|---:|---:|---:|---|---|']
        for r in rows:
            lines.append(f"| {r.get('player')} / {r.get('stat')} / {r.get('side')} {r.get('line')} | {pc(r.get('model_prob',r.get('model')))} | {pc(r.get('calibrated_prior_only',r.get('cal')))} | {pc(r.get('book_nv',r.get('book')))} | {r.get('actual')} | {r.get('result')} | {r.get('root_cause') or '—'} / {r.get('cause_evidence') or '—'} |")
    lines += ['', '## Real Kalshi combos', '', '| Combo | Wins | Losses | Void/check | Pending | Status | Payout |','|---|---:|---:|---:|---:|---|---:|']
    for r in combos:
        cnt=Counter(l['result'] for l in r['legs'])
        lines.append(f"| {r['id']} | {cnt['win']} | {cnt['loss']} | {cnt['void']+cnt['push']+cnt['void_leg_check_venue']+cnt['void, check venue rule']} | {cnt[None]} | {r['status']} | {r['payout']} |")
    for combo in combos:
        lines += ['', f"### {combo['id']} misses", '', '| Player / market / line | Saved Model | Saved calibrated | Saved book | Ask | Actual | Cause |', '|---|---:|---:|---:|---:|---:|---|']
        for leg in combo['legs']:
            if leg['result']!='loss':continue
            lines.append(f"| {leg['player']} / {leg['market']} / {leg['line']} | {pc(leg['saved_model'])} | {pc(leg['saved_calibrated'])} | {pc(leg['saved_book'])} | {leg['saved_ask']} | {leg['actual']} | {leg['root_cause']} |")
    lines += ['', 'Combo receipt probabilities and every leg actual/result are preserved in the companion JSON. A2 has Dejounte Murray void/check; payout remains unknown. No-goal and live formula probabilities are saved source values, not certified standalone model evidence.']
    (OUT/f'postmortem_{DATE}.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(audit=audit,postmortem=summary,lists_oct29=[r for r in lists if r['date']==DATE]),indent=1))

if __name__ == '__main__':
    main()
