"""Wave D source coverage; all SQLite connections are read-only."""
from pathlib import Path
import json,sqlite3,hashlib
import pandas as pd
ROOT=Path(__file__).resolve().parents[3];RUN=Path(__file__).resolve().parent
out={}
for db in ROOT.glob('data/*.db'):
 rel=str(db.relative_to(ROOT))
 try:
  with sqlite3.connect(f'file:{db}?mode=ro',uri=True) as c:
   tables=[x[0] for x in c.execute("select name from sqlite_master where type='table'")]
   out[rel]={'tables':tables}
   if 'prop_lines' in tables:out[rel]['prop_line_sports']=c.execute('select sport,market,count(*) from prop_lines group by sport,market').fetchall()
 except sqlite3.DatabaseError as e:out[rel]={'error':str(e)}
out['predictions']=[str(p.relative_to(ROOT)) for p in ROOT.glob('data/predictions/nfl_*.json')]
out['cfb_predictions']=[str(p.relative_to(ROOT)) for p in ROOT.glob('data/predictions/cfb_*.json')]
out['historical_contracts']=pd.read_pickle(ROOT/'data/projection_cache/nfl_contracts.pkl').groupby('market').size().to_dict()
p=ROOT/'research/postmortems/final_2026-10-29_work/board_graded.jsonl'
rows=[json.loads(l) for l in p.read_text().splitlines()];nfl=[r for r in rows if r.get('sport')=='nfl']
out['oct29_final']={'nfl_rows':len(nfl),'nfl_games':len({r['event_id'] for r in nfl}),'binary_rows':sum(r.get('result') in ['win','loss'] for r in nfl),'market_counts':pd.Series([r.get('stat') for r in nfl]).value_counts().to_dict(),'note':'Outcome/postmortem inputs overlap pick_log and list_snapshots; never counted as independent games.'}
for rel in ['research/accuracy_audit/results_a2.json','data/iteration/projection_v4.json','models/backtest_nfl.json','research/nfl_factors/results.json','research/nfl_factors/results_r2.json']:
 p=ROOT/rel;d=json.loads(p.read_text());out[rel]={'keys':list(d),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}
out['iteration_graded_candidates']=[str(p.relative_to(ROOT)) for p in (ROOT/'data/iteration').glob('*') if any(k in p.name for k in ['ledger','graded','tracking','nfl'])]
(RUN/'D_COVERAGE.json').write_text(json.dumps(out,indent=2)+'\n')
print(out['oct29_final'])
