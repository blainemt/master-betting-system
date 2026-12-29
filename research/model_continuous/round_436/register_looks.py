import json,sys
from pathlib import Path
sys.path.insert(0,'research/model_continuous')
from look_ledger import register_look,is_closed
r=json.loads(Path('research/model_continuous/round_436/grade_results.json').read_text())
entries=[('pooled',r['all'],r['scores'])]+[(k,v['stats'],v['scores']) for k,v in r['series'].items()]
for label,stats,score in entries:
 sample='nba_gamelines_dec02_increment436_'+label
 if is_closed(sample):raise RuntimeError('closed sample '+sample)
 for ix,metric in enumerate(('brier','logloss')):
  ci=score['game_ci'][ix] if score['game_ci'] is not None else None
  register_look(sample,436,metric,score[metric] if ci else None,ci,stats['n'])
