#!/usr/bin/env python3
"""CBB F3 custody funnel, allowed dates only. Never reads any outcome."""
import collections, datetime as dt, json, sqlite3
from pathlib import Path
D=Path(__file__).resolve().parent
DB='file:research/firecrawl_sources/fc_signals.db?mode=ro'
def timestamp(s):
    try:
        x=dt.datetime.fromisoformat(s.replace('Z','+00:00'))
        return x if x.tzinfo is not None and x.utcoffset() is not None else None
    except (ValueError,TypeError,AttributeError): return None
q='''SELECT s.game_date_pt,s.game_key,s.tip_time,s.home,s.away,s.espn_id,
 c.source,c.side,c.pct_bets,c.scrape_time,c.tip_time,c.scraped_before_tip
 FROM schedule AS s JOIN consensus AS c ON c.sport=s.sport AND c.game_key=s.game_key
 WHERE s.sport='cbb' AND s.game_date_pt BETWEEN '2026-10-21' AND '2026-11-23'
 AND c.market='moneyline' ORDER BY s.game_date_pt,s.game_key,c.source,c.scrape_time,c.side'''
c=sqlite3.connect(DB,uri=True); c.execute('PRAGMA query_only=ON')
groups=collections.defaultdict(list)
for row in c.execute(q): groups[(row[0],row[1],row[6],row[9])].append(row)
out={}
for label,lo,hi in [('discovery','2026-10-21','2026-11-15'),('validation','2026-11-16','2026-11-23')]:
 g=[(k,v) for k,v in groups.items() if lo<=k[0]<=hi]
 counts=collections.Counter(); sources=collections.Counter(); reasons=collections.Counter(); stage_games=collections.defaultdict(set)
 for k,rows in g:
  date,key,source,scrape=k; counts['paired_snapshot_groups_seen']+=1; sources[source]+=1; stage_games['seen'].add(key)
  sides={r[7] for r in rows}
  if len(rows)!=2 or sides!={'home','away'}:
   reasons['not_exact_home_away_pair']+=1;continue
  counts['exact_side_pair']+=1;stage_games['exact_side_pair'].add(key)
  if any(not isinstance(r[8],(int,float)) or not 0<=r[8]<=100 for r in rows):
   reasons['invalid_tickets_percentage']+=1;continue
  if sum(r[8]>=70 for r in rows)!=1:
   reasons['not_exactly_one_heavy_side']+=1;continue
  counts['one_heavy_side']+=1;stage_games['one_heavy_side'].add(key)
  if len({(r[2],r[3],r[4],r[5],r[10]) for r in rows})!=1:
   reasons['conflicting_identity_or_tip']+=1;continue
  tip=timestamp(rows[0][2]); ctip=timestamp(rows[0][10]); received=timestamp(scrape)
  if tip is None or ctip is None or received is None or ctip!=tip:
   reasons['missing_ambiguous_or_conflicting_time']+=1;continue
  counts['valid_times']+=1;stage_games['valid_times'].add(key)
  if any(r[11]!=1 for r in rows):
   reasons['not_pregame_flagged']+=1;continue
  counts['both_pregame_flagged']+=1;stage_games['both_pregame_flagged'].add(key)
  if received>tip:
   reasons['scrape_after_tip']+=1;continue
  counts['scrape_by_tip']+=1;stage_games['scrape_by_tip'].add(key)
  lead=(tip-received).total_seconds()
  # Necessary, not sufficient: quote is later than scrape and must meet the source lead.
  if source!='actionnetwork_close' and lead<1800:
   reasons['less_than_30m_at_scrape']+=1;continue
  counts['receipt_eligible_candidate']+=1;stage_games['receipt_eligible_candidate'].add(key)
  # Never silently proceed if a future rerun changes the data.
  raise RuntimeError('eligible candidate exists: quote and settlement pipeline requires implementation; no results asserted')
 out[label]={'groups':dict(counts),'unique_games_by_stage':{k:len(v) for k,v in stage_games.items()},'source_groups':dict(sources),'exclusions_sequential':dict(reasons)}
result={'scope':'CBB F3 moneyline; game PT dates 2026-10-21 through 2026-11-23 only; no outcome rows','splits':out,'qualified_native_quote_pairs':0,'settled_priced_pairs':0,'planned_directional_split_tests':4,'estimable_tests':0,'model_vs_ask':None,'fee_adjusted_roi':None,'note':'Coverage funnel only; no price, outcomes, fills or sealed forward rows read. Flags/receipt are necessary, not sufficient for execution.'}
(D/'results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
print(json.dumps(result,indent=2,sort_keys=True))
