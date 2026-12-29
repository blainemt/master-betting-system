"""Seal bounded column extracts; never writes to any input database.

python3 research/codex_scale_plan_2026-11-04/capture.py
Do not rerun over an existing extraction: use a new research directory.
"""
import csv
import gzip
import json
from datetime import datetime, timezone
from common import HERE, ROOT, ro, save, digest, protected

def extract(name, db, sql):
    path=HERE/name
    if path.exists():
        raise FileExistsError(path)
    c=ro(db)
    high={r['name']:r['sql'] for r in c.execute("SELECT name,sql FROM sqlite_master WHERE type='table'")}
    query=c.execute(sql)
    with gzip.open(path,'wt') as stream:
        writer=csv.writer(stream)
        writer.writerow([d[0] for d in query.description])
        count=0
        for row in query:
            writer.writerow(row);count+=1
    c.close()
    print(name,count,flush=True)
    return dict(rows=count,sha256=digest(path),database=db,query=sql,schema=high)

def main():
    if (HERE/'capture_manifest.json').exists():
        raise FileExistsError('Existing sealed capture; reuse it.')
    save('protected_before.json',protected())
    manifest={'started_at':datetime.now(timezone.utc).isoformat(),'access':'SQLite mode=ro, query_only; one SELECT read snapshot per extract; databases are not atomically synchronized','extracts':{}}
    queries=[('ladder.csv.gz','data/snapshots.db', '''SELECT id,league,event_id,start_utc,series,ticker,market,player,player_norm,line,threshold,yes_bid,yes_ask,no_bid,no_ask,yes_bid_size,yes_ask_size,no_bid_size,no_ask_size,last_price,fetched_at,slot,json_extract(raw_json,'$.volume_fp') volume,json_extract(raw_json,'$.status') status,json_extract(raw_json,'$.updated_time') updated_time FROM kalshi_ladder_snapshot WHERE id<=(SELECT max(id) FROM kalshi_ladder_snapshot)'''),
    ('lines.csv.gz','data/snapshots.db','SELECT id,source,league,event_id,market,player,selection,line,price,fetched_at,source_updated_at FROM line_snapshot'),
    ('picks.csv.gz','data/master.db', '''SELECT p.id,p.shown_at,p.venue,p.league,p.event_id,p.player,p.market,p.selection,p.line,p.model_prob,p.venue_implied,p.result,p.actual,p.flags,p.model_version,p.ranking_source,p.entry_snapshot_json,p.prob_clv,p.clv_status,e.start_utc event_start FROM pick_log p LEFT JOIN events e USING(event_id)'''),
    ('news_lag.csv.gz','data/snapshots.db','SELECT id,news_event_id,book,player,market,selection,as_of,pre_quote_at,first_move_at,seconds,line_move,prob_move FROM news_lag'),
    ('game_lines.csv.gz','data/game_lines.db','''SELECT l.*,e.completed,e.source_event_id,r.home_score,r.away_score FROM game_lines l JOIN game_events e USING(event_key) LEFT JOIN game_results r USING(event_key)''')]
    for name,db,sql in queries:
        manifest['extracts'][name]=extract(name,db,sql)
        save('capture_progress.json',manifest)
    c=ro('data/snapshots.db')
    save('news_events.json',[dict(r) for r in c.execute('SELECT * FROM news_event')]);c.close()
    for rel in ['research/codex_parlay_strategy_2026-11-04/tickets.json.gz','data/iteration/dabble_2026-11-04/dabble_slips_summary.json','data/iteration/dabble_2026-11-04/dabble_ledger.csv','research/codex_live_2026-11-03/test_safe_legs.csv','research/codex_live_2026-11-03/calibration_safe_legs.csv']:
        manifest.setdefault('reused_inputs',{})[rel]=digest(ROOT/rel)
    manifest['finished_at']=datetime.now(timezone.utc).isoformat()
    save('capture_manifest.json',manifest)

if __name__=='__main__':main()
