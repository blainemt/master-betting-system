"""Read-only reconciliation of accuracy, settlement and iteration history."""
import json,sqlite3,hashlib
from pathlib import Path
from collections import Counter
from datetime import datetime
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[3];RUN=Path(__file__).parent
c=sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro',uri=True);c.row_factory=sqlite3.Row
out={};counter=Counter();dates=Counter();timing=Counter()
for v in c.execute("select s.payload,p.result from pick_settlement s join pick_log p on p.id=s.pick_id where p.league='nhl'"):
 payload=json.loads(v['payload']);counter[(str(payload.get('result')),str(v['result']))]+=1
out['nhl_settlement_payload_and_pick_log_result']={'|'.join(k):v for k,v in counter.items()}
out['settlement_outcome_note']='pick_settlement contains close/CLV/profit/grading-status metadata, not additional binary result labels; outcomes live in pick_log.'
for v in c.execute("select p.shown_at,coalesce(p.start_utc,e.start_utc) start from pick_log p left join events e using(event_id) where p.league='nhl' and p.result in ('win','loss') and p.model_prob is not null"):
 if v['start']:
  d=datetime.fromisoformat(v['start']).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat();dates[d]+=1
  timing[d+'|'+('pregame' if datetime.fromisoformat(v['shown_at'])<datetime.fromisoformat(v['start']) else 'poststart')]+=1
out['model_bearing_binary_pick_log_PT_dates']=dict(sorted(dates.items()))
out['timing_by_PT_date']=dict(sorted(timing.items()))
c.close()
paths=['models/pick_tracking.py','research/accuracy_audit/results.json','research/accuracy_audit/results_a2.json','data/iteration/nhl_r2.json','data/iteration/nhl_r2b.json','data/iteration/odds_hist_eval_nhl.json','data/iteration/edge_search_nhl.json']
out['source_receipts']={}
for name in paths:
 p=ROOT/name;b=p.read_bytes();r=dict(sha256=hashlib.sha256(b).hexdigest(),bytes=len(b))
 if p.suffix=='.json':
  d=json.loads(b);r['top_level_keys']=list(d)
  if 'promotion' in d:r['promotion']=d['promotion']
  if 'coverage' in d:r['coverage']=d['coverage']
  if 'frozen' in d:r['frozen_timing']=d['frozen'].get('timing')
 out['source_receipts'][name]=r
out['warning']='Source inventories are not added as independent test observations. Existing rows overlap; late/postgame captures and retrospective model artifacts cannot certify current pregame incumbent forecasts.'
(RUN/'C_SOURCE_AUDIT.json').write_text(json.dumps(out,indent=1)+'\n')
