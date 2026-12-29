"""Audit only grading-field writes against the resumed-run compact baseline."""
import hashlib,json,sqlite3,sys
from collections import Counter,defaultdict
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import daily_top50
OUT=ROOT/'data/iteration'
WORK=ROOT/'research/daily_grading_2026-11-05'

def main():
    base=json.loads((WORK/'baseline_resume.json').read_text())
    c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True,timeout=120);c.row_factory=sqlite3.Row
    audit=dict(at=datetime.now(timezone.utc).isoformat(),baseline_at=base['at'],quick_check=base['quick_check'],immutable={})
    for table,saved in base['tables'].items():
        changed=[];seen=set()
        for r in c.execute(f'SELECT * FROM {table}'):
            ident=str(r['id'])
            if ident not in saved['hashes']:continue
            seen.add(ident)
            digest=hashlib.sha256(json.dumps([r[x] for x in saved['columns']],default=str).encode()).hexdigest()
            if digest!=saved['hashes'][ident]:changed.append(ident)
        audit['immutable'][table]=dict(original_rows=len(saved['hashes']),changed_original_ids=changed,deleted_ids=sorted(set(saved['hashes'])-seen))
    manifest=json.loads((WORK/'protected_manifest_resume.json').read_text())
    audit['protected_files_changed']=[path for path,h in manifest.items() if not (ROOT/path).exists() or hashlib.sha256((ROOT/path).read_bytes()).hexdigest()!=h]
    audit['historical_protected_files_changed']=[p for p in audit['protected_files_changed'] if '2026-11-05' not in p]
    audit['grading']={}
    for table,col in [('pick_log','result'),('ticket_log','result'),('forecasts','y')]:
        done={r[0] for r in c.execute(f'SELECT id FROM {table} WHERE {col} IS NOT NULL')}
        audit['grading'][table]=dict(newly_graded_existing=len(done&set(base['counts'][table]['pending_ids'])),new_rows=c.execute(f'SELECT count(*) FROM {table} WHERE id>?',(base['counts'][table]['max_id'],)).fetchone()[0])
    audit['grading']['list_grades_added']=c.execute('SELECT count(*) FROM list_grades').fetchone()[0]-base['counts']['list_grades']
    unresolved=[dict(r) for r in c.execute('SELECT p.id,p.league,p.event_id,p.player,p.market,p.selection,p.line,p.venue FROM pick_log p JOIN events e USING(event_id) WHERE p.result IS NULL AND e.completed=1')]
    audit['unresolved_finished']=dict(Counter(r['league'] for r in unresolved))
    (OUT/'unresolved_2026-11-05.json').write_text(json.dumps(unresolved,indent=1)+'\n')
    lists=[]
    for s in c.execute("SELECT * FROM list_snapshots WHERE version=1 AND tag LIKE 'list:%' ORDER BY list_date,tag"):
        grades=daily_top50.grades(c,s['id'])
        lists.append(dict(snapshot_id=s['id'],tag=s['tag'],date=s['list_date'],n=s['n'],results=dict(Counter(grades.values())),pending=s['n']-len(grades)))
    (OUT/'list_results_2026-11-05.json').write_text(json.dumps(lists,indent=2)+'\n')
    rows=[dict(r) for r in c.execute("SELECT p.id,p.event_id,p.player,p.market,p.selection,p.line,p.venue,p.result,p.model_prob,p.blended_prob,p.fair_prob,p.shown_at,p.flags,e.start_utc FROM pick_log p JOIN events e USING(event_id) WHERE e.start_utc>='2026-11-04T08:00:00+00:00' AND e.start_utc<'2026-11-05T08:00:00+00:00' ORDER BY p.shown_at,p.id")]
    unique={}
    for r in rows:unique.setdefault(tuple(r[k] for k in ('event_id','player','market','selection','line','venue')),r)
    def score(rs):
        binary=[r for r in rs if r['result'] in ('win','loss')]
        return dict(n=len(rs),results=dict(Counter(r['result'] or 'pending' for r in rs)),binary_n=len(binary),hit_rate=sum(r['result']=='win' for r in binary)/len(binary) if binary else None)
    audit['nov4_picks']=dict(all_shown=score(rows),unique_contracts=score(list(unique.values())))
    audit['nov4_picks']['by_venue']={venue:score([r for r in unique.values() if r['venue']==venue]) for venue in sorted({r['venue'] for r in unique.values()})}
    tickets=[dict(r) for r in c.execute("SELECT * FROM ticket_log WHERE shown_at>='2026-11-04T08:00:00+00:00' AND shown_at<'2026-11-05T08:00:00+00:00'")]
    audit['nov4_app_tickets']=dict(n=len(tickets),results=dict(Counter(r['result'] or 'pending' for r in tickets)),paper_stake=sum(r['stake'] or 0 for r in tickets if not r['mode'].startswith('real:')),paper_return=sum(r['payout'] or 0 for r in tickets if not r['mode'].startswith('real:')))
    audit['nov4_forecasts']=[dict(r) for r in c.execute("SELECT league,status,count(*) n,sum(y) over_hits FROM forecasts WHERE start_utc>='2026-11-04T08:00:00+00:00' AND start_utc<'2026-11-05T08:00:00+00:00' GROUP BY league,status")]
    audit['original_fields_preserved']=all(not v['changed_original_ids'] and not v['deleted_ids'] for v in audit['immutable'].values())
    (OUT/'audit_2026-11-05.json').write_text(json.dumps(audit,indent=2)+'\n')
    print(json.dumps(audit,indent=2))

if __name__=='__main__':main()
