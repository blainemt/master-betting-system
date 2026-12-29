"""Bounded read-only goalie coverage audit, without fetching prices or settlements."""
import sqlite3,json,hashlib
from pathlib import Path
from parser import transitions
P=Path(__file__).resolve().parent
conn=sqlite3.connect('file:/workspace/master-betting/research/offfeed_edges/data/offfeed.db?mode=ro',uri=True,timeout=5)
conn.execute('PRAGMA query_only=ON')
pages=conn.execute('select received_utc,markdown,coalesce(hidden,0) from fc_pages where source=? and received_utc>=? order by received_utc',('nhl_goalies','2026-11-25T08:00:00Z')).fetchall()
changes,counts=transitions(pages)
keys={(x['matchup'],x['listed_game_time'],x['side'],x['goalie']) for x in changes}
result={'page_count':len(pages),'first_receipt_utc':pages[0][0] if pages else None,'last_receipt_utc':pages[-1][0] if pages else None,'counts':dict(counts),'provisional_transitions':len(changes),'unique_game_side_goalie_transition_keys':len(keys),'verified_news_price_signals':0,'economic_tests_run':0,'receipt_hashes':[hashlib.sha256((x[1] or '').encode()).hexdigest() for x in pages],'limitations':'Page-side and team identity provisional; no independent first-news time, expectation, quote, size, or settlement.'}
(P/'coverage.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
