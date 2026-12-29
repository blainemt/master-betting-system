"""Audit Nov 6-9 PT grading deltas and frozen-input preservation with bounded SQL/hash streams."""
import hashlib,json,sqlite3,sys
from collections import Counter
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import daily_top50
OUT=ROOT/'data/iteration';WORK=ROOT/'research/daily_grading_2026-11-10'
START='2026-11-06T08:00:00+00:00';END='2026-11-10T08:00:00+00:00'
def file_hash(path):
 h=hashlib.sha256()
 with path.open('rb') as f:
  for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
 return h.hexdigest()
def db_hash(conn,sql):
 h=hashlib.sha256();n=0
 for row in conn.execute(sql):h.update(json.dumps(tuple(row),default=str,separators=(',',':')).encode());h.update(b'\n');n+=1
 return {'rows':n,'sha256':h.hexdigest()}
def grouped(conn,table,col,where,params=()):
 return {r[0] or 'pending':r[1] for r in conn.execute(f'SELECT {col},count(*) FROM {table} {where} GROUP BY {col}',params)}
def graded_ids(conn,table,col,ids):
 total=0
 for i in range(0,len(ids),800):
  batch=ids[i:i+800]
  if batch: total+=conn.execute(f"SELECT count(*) FROM {table} WHERE id IN ({','.join('?' for _ in batch)}) AND {col} IS NOT NULL",batch).fetchone()[0]
 return total
def main():
 base=json.loads((WORK/'baseline_2026-11-10.json').read_text())
 c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True,timeout=120);c.row_factory=sqlite3.Row
 doc={'at':datetime.now(timezone.utc).isoformat(),'baseline_at':base['at'],'slate_window_utc':[START,END],'immutable':{},'grading':{}}
 now_forecast=db_hash(c,"SELECT id,league,model,market,player,line,prob,best_over,best_under,locked_at,start_utc FROM forecasts WHERE locked_at<start_utc AND prob IS NOT NULL ORDER BY id")
 now_lists=db_hash(c,"SELECT id,tag,list_date,n,version,rows_json FROM list_snapshots WHERE version=1 AND tag LIKE 'list:%' ORDER BY id")
 doc['immutable']['frozen_forecast_inputs']={'before':base['streaming_hashes']['frozen_forecast_inputs'],'after':now_forecast,'preserved':base['streaming_hashes']['frozen_forecast_inputs']==now_forecast}
 doc['immutable']['frozen_v1_lists']={'before':base['streaming_hashes']['frozen_v1_lists'],'after':now_lists,'preserved':base['streaming_hashes']['frozen_v1_lists']==now_lists}
 changed=[]
 for path,digest in base['protected_files'].items():
  p=ROOT/path
  if not p.is_file() or file_hash(p)!=digest:changed.append(path)
 doc['immutable']['protected_real_bets_and_slips']={'baseline_files':len(base['protected_files']),'changed_or_missing':changed,'preserved':not changed}
 doc['grading']['newly_resolved_preexisting']={'pick_log':graded_ids(c,'pick_log','result',base['pending']['pick_log_ids']),'ticket_log':graded_ids(c,'ticket_log','result',base['pending']['ticket_log_ids']),'forecasts':graded_ids(c,'forecasts','y',base['pending']['forecast_ids']),'list_grades_added':c.execute('SELECT count(*) FROM list_grades').fetchone()[0]-base['pending']['list_grades_count']}
 rows=[dict(r) for r in c.execute("SELECT p.id,p.event_id,p.player,p.market,p.selection,p.line,p.venue,p.result,p.model_prob,p.blended_prob,p.fair_prob,p.shown_at,p.flags,e.start_utc FROM pick_log p JOIN events e USING(event_id) WHERE e.start_utc>=? AND e.start_utc<? ORDER BY p.shown_at,p.id",(START,END))]
 unique={}
 for r in rows:unique.setdefault(tuple(r[k] for k in ('event_id','player','market','selection','line','venue')),r)
 def score(rs):
  counts=Counter(r['result'] or 'pending' for r in rs);binary=[r for r in rs if r['result'] in ('win','loss')]
  return {'n':len(rs),'results':dict(counts),'binary_n':len(binary),'hit_rate':sum(r['result']=='win' for r in binary)/len(binary) if binary else None}
 doc['grading']['slate_nov6_9_app_picks']={'all_shown':score(rows),'unique_contracts':score(list(unique.values())),'by_venue':{v:score([r for r in unique.values() if r['venue']==v]) for v in sorted({r['venue'] for r in unique.values()})}}
 ticket_rows=[dict(r) for r in c.execute('SELECT * FROM ticket_log WHERE shown_at>=? AND shown_at<?',(START,END))]
 doc['grading']['slate_nov6_9_app_tickets']={'n':len(ticket_rows),'results':dict(Counter(r['result'] or 'pending' for r in ticket_rows)),'rows':[{'id':r['id'],'venue':r['venue'],'mode':r['mode'],'result':r['result'],'stake':r['stake'],'payout':r['payout']} for r in ticket_rows]}
 doc['grading']['slate_nov6_9_frozen_v1_lists']=[]
 for s in c.execute("SELECT * FROM list_snapshots WHERE version=1 AND list_date BETWEEN '2026-11-06' AND '2026-11-09' AND tag LIKE 'list:%' ORDER BY tag,id"):
  grades=daily_top50.grades(c,s['id']);doc['grading']['slate_nov6_9_frozen_v1_lists'].append({'snapshot_id':s['id'],'tag':s['tag'],'date':s['list_date'],'n':s['n'],'results':dict(Counter(grades.values())),'pending':s['n']-len(grades)})
 unresolved=[dict(r) for r in c.execute('SELECT p.id,p.league,p.event_id,p.player,p.market,p.selection,p.line,p.venue FROM pick_log p JOIN events e USING(event_id) WHERE p.result IS NULL AND e.completed=1')]
 doc['grading']['finished_event_unresolved']=dict(rows=len(unresolved),by_sport=dict(Counter(r['league'] for r in unresolved)))
 doc['grading']['frozen_forecast_closes_nov6_9']=json.loads((OUT/'forecast_closes_2026-11-10.json').read_text()) if (OUT/'forecast_closes_2026-11-10.json').exists() else None
 doc['original_inputs_preserved']=all(x['preserved'] for x in doc['immutable'].values())
 (OUT/'unresolved_2026-11-10.json').write_text(json.dumps(unresolved,indent=1)+'\n')
 # Retain all v1 scoreboard dates as grade metadata; this does not rewrite snapshots.
 all_lists=[]
 for s in c.execute("SELECT * FROM list_snapshots WHERE version=1 AND tag LIKE 'list:%' ORDER BY list_date,tag,id"):
  grades=daily_top50.grades(c,s['id']);all_lists.append({'snapshot_id':s['id'],'tag':s['tag'],'date':s['list_date'],'n':s['n'],'results':dict(Counter(grades.values())),'pending':s['n']-len(grades)})
 (OUT/'list_results_2026-11-10.json').write_text(json.dumps(all_lists,indent=2)+'\n')
 (OUT/'audit_2026-11-10.json').write_text(json.dumps(doc,indent=2)+'\n')
 print(json.dumps({k:v for k,v in doc.items() if k not in ('immutable',)},indent=2))
 print('immutable',json.dumps(doc['immutable'],indent=2))
if __name__=='__main__':main()
