"""Extract goalie page observations, not first-public news or trade signals."""
import collections, datetime as dt, hashlib, json, re, sqlite3
from pathlib import Path
P=Path(__file__).resolve().parent
c=sqlite3.connect('file:/workspace/master-betting/research/offfeed_edges/data/offfeed.db?mode=ro',uri=True);c.execute('pragma query_only=on')
rows=c.execute("select received_utc,markdown,coalesce(hidden,0) from fc_pages where source='nhl_goalies' and received_utc>=? and received_utc<=? order by received_utc",('2026-11-25T08:00:00Z','2026-11-29T01:24:00Z')).fetchall()
header=re.compile(r'(?m)^([^\n]+ at [^\n]+)\n\n([A-Z][a-z]{2} \d{1,2}, \d{4} \\?\| [^\n]+)\n\n')
player=re.compile(r'!\[([^\]]+)\]\(https://api\.dailyfaceoff\.com/uploads/player/headshot/[^\n]+\)\n\n([^\n]+)\n\n(Confirmed|Unconfirmed|Likely|Expected|Starter)\b(?:\n\n([^\n]+))?')
observations=[]; counts=collections.Counter()
for received,md,hidden in rows:
 if hidden:counts['hidden_pages_skipped']+=1;continue
 if not md:counts['empty_pages']+=1;continue
 headers=list(header.finditer(md));counts['pages']+=1
 if not headers:counts['pages_no_matchup']+=1
 for i,h in enumerate(headers):
  block=md[h.end():headers[i+1].start() if i+1<len(headers) else len(md)]
  players=list(player.finditer(block));counts['matchup_blocks']+=1
  if len(players)!=2:counts['blocks_not_exactly_two_players']+=1;continue
  for side,m in zip(('away','home'),players):
   if m[1].strip()!=m[2].strip():counts['name_mismatch']+=1;continue
   if m[3]!='Confirmed':counts['not_confirmed']+=1;continue
   observations.append({'receipt_utc':received,'matchup_label':h[1],'listed_game_time':h[2].replace('\\|','|'),'goalie':m[2].strip(),'page_side_candidate':side,'page_status':m[3],'listed_confirmation_text':m[4], 'page_sha256':hashlib.sha256(md.encode()).hexdigest()})
first={}
for x in observations:
 key=(x['matchup_label'],x['listed_game_time'],x['goalie'])
 first.setdefault(key,x)
out={'counts':dict(counts),'confirmation_observations':len(observations),'unique_candidates':len(first),'candidates':list(first.values()),'proven_first_public':0,'matched_native_quotes':'not_assessed_this_round','eligible_n1c_signals':0,'limitations':'Page order for side is tentative, not authenticated; matchups and player status need reconciliation. Receipt and page-provided times do not establish first public time. No quote records in collector. No signals.'}
(P/'goalie_candidates.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({k:v for k,v in out.items() if k!='candidates'},indent=2))
