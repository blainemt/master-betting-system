"""Extract observed page status transitions; a receipt is not first-public news."""
import collections,datetime as dt,hashlib,json,re,sqlite3
from pathlib import Path
P=Path(__file__).resolve().parent
c=sqlite3.connect('file:/workspace/master-betting/research/offfeed_edges/data/offfeed.db?mode=ro',uri=True);c.execute('pragma query_only=on')
rows=c.execute("select received_utc,markdown,coalesce(hidden,0) from fc_pages where source='nhl_goalies' and received_utc>=? and received_utc<=? order by received_utc",('2026-11-25T08:00:00Z','2026-11-30T07:59:59Z')).fetchall()
header=re.compile(r'(?m)^([^\n]+ at [^\n]+)\n\n([A-Z][a-z]{2} \d{1,2}, \d{4} \\?\| [^\n]+)\n\n')
player=re.compile(r'!\[([^\]]+)\]\(https://api\.dailyfaceoff\.com/uploads/player/headshot/[^\n]+\)\n\n([^\n]+)\n\n(Confirmed|Unconfirmed|Likely|Expected|Starter)\b')
prior={};trans=[];counts=collections.Counter()
for received,md,hidden in rows:
 if hidden:counts['hidden_pages_skipped']+=1;continue
 if not md:counts['empty_pages']+=1;continue
 counts['pages']+=1;headers=list(header.finditer(md))
 if not headers:counts['pages_without_matchup']+=1
 for i,h in enumerate(headers):
  block=md[h.end():headers[i+1].start() if i+1<len(headers) else len(md)];players=list(player.finditer(block))
  if len(players)!=2:counts['invalid_block']+=1;continue
  for side,m in zip(('away','home'),players):
   if m[1].strip()!=m[2].strip():counts['name_mismatch']+=1;continue
   key=(h[1],h[2].replace('\\|','|'),m[2].strip(),side);status=m[3];old=prior.get(key)
   if old and old['status']!=status:
    trans.append({'matchup_label':key[0],'listed_game_time':key[1],'player':key[2],'provisional_page_side':side,'previous_status':old['status'],'previous_receipt_utc':old['receipt_utc'],'status':status,'receipt_utc':received,'page_sha256':hashlib.sha256(md.encode()).hexdigest()})
   prior[key]={'status':status,'receipt_utc':received};counts['observations']+=1
out={'counts':dict(counts),'unique_page_players':len(prior),'observed_status_changes':len(trans),'newly_confirmed_changes':sum(x['status']=='Confirmed' for x in trans),'eligible_signals':0,'transitions':trans,'limitations':'The preceding scrape is an upper bound on stale page state, not independent first-public news. Provisional matchup, side and name; no contract mapping, pre-news expectation, or verified executable quote. No predictive or CLV results.'}
(P/'goalie_transitions.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='transitions'},indent=2))
