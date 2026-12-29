"""Offline reconciliation of the single pass; no requests."""
import sys,json,collections
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app,feeds,app_picks
from models.harness import norm_name
p=Path('research/feed_pass_evidence.json');evidence=json.loads(p.read_text());games=evidence['games']
notes=['','Dabble discovery: /competitions/active → /frontend-api/competitions/{active id}/sport-fixtures. Both fixture requests returned HTTP 200; no 404 reproduced. No hardcoded competition IDs.',
'Clippers matching fixed: LA Clippers and Los Angeles Clippers are equivalent; both teams and start within 30 minutes still required. Reconciliation below uses saved pass responses only.','',
'| Game (PT date Oct 21) | Dabble contracts (side-free) | Quotes | Players | Known player contracts | Unmatched player contracts |','|---|---:|---:|---:|---:|---:|']
examples=[]
for lg,item in evidence['dabble'].items():
 data=item['data'];rows=feeds.parse('Dabble',data,lg);groups=collections.defaultdict(list)
 for r in rows:groups[r['source_event_id']].append(r)
 notes.insert(2,f"{lg.upper()} active competition: `{item['competition']}`.")
 # Reconcile saved fixture contracts with corrected parsing, without HTTP.
 for group in groups.values():
  game=feeds.match_event(group,games)
  if not game:
   examples.append('Unmatched event: '+group[0]['title']+' '+group[0]['start_utc']);continue
  if game:
   fixture=next(f for f in data['data'] if f['id']==group[0]['source_event_id'])
   feeds.store(app,'Dabble',lg,{'data':[fixture]},[game],item['url'])
 for game in [g for g in games if g['league']==lg]:
  rr=[r for group in groups.values() if feeds.match_event(group,[game]) for r in group]
  contracts={(norm_name(r['player']),r['market'],r['line']) for r in rr}
  with app.db() as c:
   known={norm_name(r[0]) for r in c.execute("select distinct player from quotes where event_id=? and book not in ('Dabble','Underdog','PrizePicks') and player is not null",(game['event_id'],))}
  preds=app_picks.predictions(app,game);known|={norm_name(r['player']) for r in preds}
  missing=[r for r in rr if norm_name(r['player']) not in known]
  unknown={c for c in contracts if c[0] not in known}
  notes.append(f"| {game['away']} @ {game['home']} | {len(contracts)} | {len(rr)} | {len({r['player'] for r in rr})} | {len(contracts)-len(unknown)} | {len(unknown)} |")
  for r in missing:
   example=f"{game['event_id']}: {r['player']} / {r['market']} / {r['line']} (no sportsbook/model player identity)"
   if example not in examples and len([x for x in examples if x.startswith(game['event_id'])])<3:examples.append(example)
with app.db() as c:
 for lg in ('nba','nhl'):
  ids=[g['event_id'] for g in games if g['league']==lg]
  # Latest receipt for each feed endpoint, not stale historical snapshots.
  q=c.execute("select count(distinct event_id),count(*) from quotes where book='Dabble' and event_id in ("+','.join('?' for _ in ids)+") and receipt_id in (select max(id) from receipts where source_url like '%dabble%/sport-fixtures' group by source_url)",ids).fetchone()
  c.execute("update direct_feed_audit set events=?,quotes=? where book='Dabble' and league=?",(*q,lg))
notes+=['','Coverage counts unique player/market/line contracts; over/under are separate quote rows. Known player means an exact normalized match to sportsbook evidence or model identity in the same game. Unsupported market types are excluded.','', 'Unmatched examples (parsed contracts):']
notes+=['- '+x for x in examples] or ['- None among parsed contracts.']
notes+=['','Excluded source examples: Jalen Johnson first-quarter-points; Paolo Banchero blocks + steals; NHL powerplay-points / blocked-shots. These are unsupported contracts, not unmatched full-game player identities.', 'Fixed combo stat order/name stripping and three-made mapping; exact resulting-type whitelist excludes period markets. Erroneous original rows were archived in dabble_parser_rejected_quotes.json and dabble_pre_reparse_quotes.json before rebuilding Dabble slate snapshots from saved responses.', '', 'FanDuel NBA returned HTTP 400; NHL was skipped under the resulting host backoff. No backoff was reset. Cached responses have no newly observed HTTP status.',
'Dabble audit counts reconciled from the saved responses after parser fixes; see corrected table above.']
report=Path('research/FEEDS_LIVE_TEST.md')
text=report.read_text().split('\n\nDabble discovery:')[0]
with app.db() as c:
 for row in c.execute("select * from direct_feed_audit where book='Dabble'"):
  import re
  text=re.sub(r'\| Dabble \| '+row['league'].upper()+r' \|[^\n]+',f"| Dabble | {row['league'].upper()} | {row['http_status']} | {row['events']} | {row['quotes']} | {row['error'] or 'none'} | {bool(row['blocked'])} | {row['elapsed']:.2f} |",text)
report.write_text(text+'\n'+'\n'.join(notes)+'\n')
print('\n'.join(notes),flush=True)
