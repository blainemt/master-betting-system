"""Read-only exact-contract as-of cross-venue coverage, no fabricated grades/probabilities."""
import sys,json,sqlite3
from pathlib import Path
from collections import defaultdict,Counter
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'research/loop_runs/gap_register_2026-10-30'))
from h_calibration import stamp,PT
from models.harness import norm_name
from engine.matchup.calib_cells import consensus,tier
OUT=ROOT/'research/loop_runs/matchup_2026-10-30'

def main():
 rows=[r for r in json.loads((OUT/'C_ROWS.json').read_text()) if r['route']=='pick_log']
 bykey=defaultdict(list);bysoft=defaultdict(list);matched={}
 for i,r in enumerate(rows):
  bykey[(r['league'],r['event_id'],r['player'],r['market'],r['line'])].append(i)
  bysoft[(r['league'],r['date'],r['player'],r['market'].removeprefix('player_'),r['line'])].append(i)
  try:qs=json.loads(r.get('book_prices') or '[]')
  except (TypeError,ValueError):qs=[]
  matched[i]=dict(consensus(qs,r),dabble=None,kalshi=None)
 c=sqlite3.connect(f'file:{ROOT}/data/snapshots.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
 counts=Counter()
 for q0 in c.execute("select league,event_id,player,market,line,threshold,yes_bid,yes_ask,no_bid,no_ask,fetched_at,start_utc from kalshi_ladder_snapshot where league in ('nba','nhl','nfl','cfb')"):
  q=dict(q0);counts['kalshi_read']+=1
  key=(q['league'],str(q['event_id']),norm_name(q['player'] or ''),(q['market'] or '').removeprefix('PROP:'),q['line'])
  for i in bykey.get(key,[]):
   r=rows[i];age=(stamp(r['capture'])-stamp(q['fetched_at'])).total_seconds()
   if not 0<=age<=21600 or not q['start_utc'] or stamp(q['fetched_at'])>=stamp(q['start_utc']):continue
   if not isinstance(q['threshold'],(int,float)) or q['line']!=q['threshold']-.5:continue
   b,a=q['yes_bid'],q['yes_ask']
   if b is None or a is None or not 0<=b<=a<=1:continue
   old=matched[i]['kalshi']
   if old is None or stamp(q['fetched_at'])>stamp(old['fetched_at']):
    matched[i]['kalshi']=dict(fetched_at=q['fetched_at'],mid=(b+a)/2 if r['side']=='over' else 1-(b+a)/2,yes_bid=b,yes_ask=a,threshold=q['threshold'])
 c.close()
 c=sqlite3.connect(f'file:{ROOT}/data/dabble_board.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
 aliases={'threes':'threes','three_pointers':'threes','shots_on_goal':'shots_on_goal','rebounds':'rebounds','points':'points','assists':'assists','receptions':'receptions','reception_yds':'reception_yds','rush_yds':'rush_yds','pass_yds':'pass_yds'}
 for q0 in c.execute('select league,player,stat,line,fetched_at,start_utc,over,under,fixture_id from board'):
  q=dict(q0);counts['dabble_read']+=1
  if not q['start_utc']:continue
  day=stamp(q['start_utc']).astimezone(PT).date().isoformat()
  key=(q['league'],day,norm_name(q['player'] or ''),aliases.get(q['stat'],q['stat']),q['line'])
  indices=bysoft.get(key,[])
  if len({rows[i]['event_id'] for i in indices})>1:counts['ambiguous_dabble']+=1;continue
  for i in indices:
   r=rows[i];age=(stamp(r['capture'])-stamp(q['fetched_at'])).total_seconds()
   if not 0<=age<=21600 or stamp(q['fetched_at'])>=stamp(q['start_utc']) or not q['over' if r['side']=='over' else 'under']:continue
   old=matched[i]['dabble']
   if old is None or stamp(q['fetched_at'])>stamp(old['fetched_at']):matched[i]['dabble']=dict(fetched_at=q['fetched_at'],fixture_id=q['fixture_id'],line=q['line'])
 c.close()
 out={}
 for lg in ('nba','nhl','nfl','cfb'):
  idx=[i for i,r in enumerate(rows) if r['league']==lg]
  out[lg]=dict(model_rows=len(idx),kalshi=sum(matched[i]['kalshi'] is not None for i in idx),dabble=sum(matched[i]['dabble'] is not None for i in idx),both=sum(matched[i]['kalshi'] is not None and matched[i]['dabble'] is not None for i in idx),dk=0,prizepicks=0)
 result=dict(coverage=out,scanned=dict(counts),note='Kalshi midpoint is a quote diagnostic, not no-vig book probability or executable ask. Dabble supplies fixed strikes/side availability, not marginal implied odds. No native DK Predictions/PrizePicks as-of model/grade join. No multi-venue odds inferred from payouts.',matched=[dict(rows[i],venue_receipts=v) for i,v in matched.items() if v['kalshi'] or v['dabble']])
 (OUT/'C_VENUE_COVERAGE.json').write_text(json.dumps(result,indent=2,allow_nan=False)+'\n')
 print(json.dumps(out));print(dict(counts))
if __name__=='__main__':main()
