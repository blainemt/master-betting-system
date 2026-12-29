"""Streaming immutable-input baseline; no DB copies and no row-sized hash maps."""
import hashlib,json,sqlite3
from datetime import datetime,timezone
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'research/daily_grading_2026-11-11'
def file_hash(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()
def db_hash(conn,sql):
    h=hashlib.sha256();n=0
    for row in conn.execute(sql):
        h.update(json.dumps(tuple(row),default=str,separators=(',',':')).encode());h.update(b'\n');n+=1
    return {'rows':n,'sha256':h.hexdigest()}
def main():
    target=WORK/'baseline_2026-11-11.json'
    if target.exists(): raise SystemExit('baseline exists; preserving first capture')
    c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True,timeout=120)
    c.row_factory=sqlite3.Row
    listgrades=[list(r) for r in c.execute('SELECT snapshot_id,idx,result FROM list_grades')]
    doc={'at':datetime.now(timezone.utc).isoformat(),'streaming_hashes':{},'pending':{},'protected_files':{}}
    doc['streaming_hashes']['frozen_forecast_inputs']=db_hash(c,"SELECT id,league,model,market,player,line,prob,best_over,best_under,locked_at,start_utc FROM forecasts WHERE locked_at<start_utc AND prob IS NOT NULL ORDER BY id")
    doc['streaming_hashes']['frozen_v1_lists']=db_hash(c,"SELECT id,tag,list_date,n,version,rows_json FROM list_snapshots WHERE version=1 AND tag LIKE 'list:%' ORDER BY id")
    doc['pending']={'pick_log_ids':[r[0] for r in c.execute('SELECT id FROM pick_log WHERE result IS NULL')],
                    'ticket_log_ids':[r[0] for r in c.execute('SELECT id FROM ticket_log WHERE result IS NULL')],
                    'forecast_ids':[r[0] for r in c.execute('SELECT id FROM forecasts WHERE y IS NULL')],
                    'list_grades_count':len(listgrades),
                    'list_grade_keys':[f'{r[0]}:{r[1]}' for r in listgrades]}
    for directory in ('data/real_bets','research/dabble_tracking/slips'):
        for p in sorted((ROOT/directory).rglob('*')):
            if p.is_file():doc['protected_files'][str(p.relative_to(ROOT))]=file_hash(p)
    target.write_text(json.dumps(doc,separators=(',',':'))+'\n')
    (WORK/'registry_before_2026-11-11.json').write_bytes((ROOT/'data/iteration/registry.json').read_bytes())
    print('baseline',doc['streaming_hashes'],'pending', {k:(len(v) if isinstance(v,list) else v) for k,v in doc['pending'].items()},'protected files',len(doc['protected_files']))
if __name__=='__main__':main()
