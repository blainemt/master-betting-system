"""Complete Oct31 miss cohorts from recorded contracts; never reconstruct wagers."""
import os,sys,json,sqlite3
from pathlib import Path
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));os.environ['SCHEDULER']='0'
from scripts import fit_cal_blend as fc
import app,daily_top50
OUT=ROOT/'data/iteration';DATE='2026-10-31'
def main():
 c=sqlite3.connect('file:'+str(ROOT/'data/master.db')+'?mode=ro',uri=True,timeout=120);c.row_factory=sqlite3.Row
 doc=json.loads((OUT/f'postmortem_{DATE}.json').read_text());prior=fc.fit([r for r in fc.load() if r['slate']<DATE])
 def row(r):
  r=dict(r);p=r.get('model_prob',r.get('hit_prob'));m=r.get('market_nv',r.get('book_no_vig'));result=r.get('result');actual=r.get('actual')
  event=c.execute('SELECT * FROM events WHERE event_id=?',(r['event_id'],)).fetchone()
  if m is None and r.get('shown_at'):
   captured=c.execute('SELECT market_nv FROM pick_log WHERE event_id=? AND player IS ? AND market=? AND selection=? AND line IS ? AND shown_at<=? AND market_nv IS NOT NULL ORDER BY shown_at DESC LIMIT 1',(r['event_id'],r.get('player'),r['market'],r.get('selection'),r.get('line'),r['shown_at'])).fetchone()
   if captured:m=captured[0]
  if result is None and event and event['completed']:
   result=app.grade(dict(r,manual_result=None),event)
   if r['market'].startswith('PROP:'):actual=app.box_stat(event,r.get('player'),r['market'][5:])
  cause='noise' if result=='loss' else None;why='Single miss; no demonstrated systematic cause.' if cause else None
  if cause and p is not None and m is not None and p-m>=.15:cause='market qualification';why='Model exceeds captured books by >=15pp; bias hypothesis requires forward validation.'
  return dict(event_id=r['event_id'],league=r['league'],player=r.get('player'),market=r['market'],selection=r.get('selection'),line=r.get('line'),model_prob=p,calibrated_prob=fc.apply(prior,dict(p=p,m=m,side=r.get('selection'),league=r['league'])) if p is not None else None,book_prob=m,actual=actual,result=result,root_cause=cause,evidence=why)
 groups=doc['groups'];less=[];seen=set()
 saved_legs={}
 for f in (ROOT/'data/real_bets').glob('*2026-10-31_legs.json'):
  raw=json.loads(f.read_text());raw=raw.get('legs',[]) if isinstance(raw,dict) else raw
  for leg in raw:saved_legs[(leg.get('ticker',leg.get('kalshi_ticker')),leg.get('side','yes'))]=leg
 for snap in c.execute("SELECT * FROM list_snapshots WHERE list_date=? AND tag LIKE 'list:unders%' ORDER BY id",(DATE,)):
  grades=daily_top50.grades(c,snap['id'])
  for i,r in enumerate(json.loads(snap['rows_json'])):
   key=tuple(r.get(k) for k in ('event_id','player','market','selection','line'))
   if key in seen:continue
   seen.add(key);less.append(row(dict(r,result=grades.get(i))))
 groups['all_frozen_less_contracts']=less
 tickets=[]
 for t in c.execute("SELECT * FROM ticket_log WHERE mode IN ('real:kalshi_combo','real:hedge')"):
  entry=json.loads(t['rules_json'] or '{}');stamp=entry.get('placed_at',t['shown_at'])
  if not stamp or datetime.fromisoformat(stamp.replace('Z','+00:00')).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()!=DATE:continue
  rs=[dict(c.execute('SELECT * FROM pick_log WHERE id=?',(i,)).fetchone()) for i in json.loads(t['legs_ids_json'] or '[]')]
  enriched=[]
  for r,leg in zip(rs,entry.get('legs',[])):
   raw=saved_legs.get((leg.get('ticker',leg.get('kalshi_ticker')),leg.get('side','yes')),leg)
   raw_p=raw.get('model',raw.get('p_raw',raw.get('hit_prob')))
   out=row(dict(r,model_prob=raw_p if raw_p is not None else r.get('model_prob')))
   out['saved_calibrated']=leg.get('p_cal',leg.get('p'));out['saved_book_nb']=leg.get('book_nb')
   enriched.append(out)
  groups['real_ticket:'+str(t['id'])]=enriched
  tickets.append(dict(ticket_id=t['id'],receipt=entry.get('source'),market_ticker=entry.get('market_ticker'),n=len(rs),result=t['result'],payout=t['payout']))
 doc['tickets']=tickets
 doc['receipt_note']='Confirmed receipt imports only. No Oct31 Dabble receipt in data/real_entries.jsonl; saved suggestions do not establish placement.'
 doc['summary']={k:dict(n=len(rs),results=dict(Counter(r['result'] for r in rs)),miss_causes=dict(Counter(r['root_cause'] for r in rs if r['result']=='loss'))) for k,rs in groups.items()}
 (OUT/f'postmortem_{DATE}.json').write_text(json.dumps(doc,indent=2)+'\n')
 pc=lambda p:'—' if p is None else f'{p:.1%}'
 lines=[f'# Miss post-mortem — {DATE} PT','',doc['calibration'],'',doc['receipt_note'],'','Cause labels are hypotheses. Missing probabilities/stats stay null. No distribution fix justified by one slate. Existing production forecasts were preserved.']
 for k,rs in groups.items():
  lines+=['',f'## {k}','',json.dumps(doc['summary'][k]),'','| Player / market / side / line | Model | Calibrated | Book | Actual | Cause | Evidence |','|---|---:|---:|---:|---:|---|---|']
  for r in rs:
   if r['result']=='loss':lines.append(f"| {r['player']} / {r['market']} / {r['selection']} {r['line']} | {pc(r['model_prob'])} | {pc(r['calibrated_prob'])} | {pc(r['book_prob'])} | {r['actual']} | {r['root_cause']} | {r['evidence']} |")
 (OUT/f'postmortem_{DATE}.md').write_text('\n'.join(lines)+'\n');print(json.dumps(doc['summary'],indent=1))
if __name__=='__main__':main()
