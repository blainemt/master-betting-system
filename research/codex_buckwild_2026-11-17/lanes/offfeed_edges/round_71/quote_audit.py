"""Audit the paper pairs' own quote receipts without assuming a fill."""
import collections,datetime as dt,json,sqlite3
from pathlib import Path
p=Path(__file__).resolve().parent
c=sqlite3.connect('file:/workspace/master-betting/research/offfeed_edges/data/offfeed.db?mode=ro',uri=True);c.row_factory=sqlite3.Row;c.execute('pragma query_only=on')
result=json.loads((p/'wind_sides_results.json').read_text()); audit=[]
for sport,z in result['sports'].items():
 for pair in z['pairs']:
  paper=c.execute("select detail,created_utc from paper where id=?",('W1a|'+pair['game_id'],)).fetchone()
  if not paper:audit.append({'ticker':pair['ticker'],'error':'paper_id_missing'});continue
  det=json.loads(paper['detail']);cap=det.get('ladder_cap')
  q=c.execute('select captured_utc,yes_ask,no_ask,yes_ask_size,yes_bid_size,status from kalshi_ladder where ticker=? and captured_utc=?',(pair['ticker'],cap)).fetchone()
  def ts(s):return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
  age=(ts(pair['created_utc'])-ts(cap)).total_seconds() if cap else None
  audit.append({'sport':sport,'ticker':pair['ticker'],'paper_utc':pair['created_utc'],'quote_utc':cap,'quote_age_seconds':age,'quote_row_present':q is not None,'yes_ask_matches':q is not None and q['yes_ask'] is not None and abs(q['yes_ask']-pair['over_ask'])<1e-8,'no_ask_matches':q is not None and q['no_ask'] is not None and abs(q['no_ask']-pair['under_ask'])<1e-8,'yes_ask_size':q['yes_ask_size'] if q else None,'yes_bid_size':q['yes_bid_size'] if q else None,'status':q['status'] if q else None})
out={'pairs':len(audit),'rows_found':sum(x.get('quote_row_present',False) for x in audit),'both_prices_match':sum(x.get('yes_ask_matches',False) and x.get('no_ask_matches',False) for x in audit),'nonnegative_quote_age':sum(x.get('quote_age_seconds') is not None and x['quote_age_seconds']>=0 for x in audit),'positive_yes_ask_size':sum((x.get('yes_ask_size') or 0)>0 for x in audit),'positive_yes_bid_size':sum((x.get('yes_bid_size') or 0)>0 for x in audit),'note':'NO ask depth is not stored; no evidence of actual fill. Size fields require exchange semantics verification.','records':audit}
(p/'quote_audit.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps({k:v for k,v in out.items() if k!='records'},indent=2))
