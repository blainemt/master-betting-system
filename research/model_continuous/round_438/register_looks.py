import json,sys
from pathlib import Path
D=Path('research/model_continuous/round_438');sys.path.insert(0,'research/model_continuous');import look_ledger
r=json.loads((D/'grade_results.json').read_text())
for name,entry in [('pooled',{'stats':r['all'],'scores':r['scores']})]+list(r['series'].items()):
 sample='nba_gamelines_dec02_increment438_'+name
 assert not look_ledger.is_closed(sample)
 for i,metric in enumerate(('brier','logloss')):
  sc=entry['scores']; ci=None if sc['game_ci'] is None else sc['game_ci'][i]
  look_ledger.register_look(sample,438,metric,None if ci is None else sc[metric],ci,entry['stats']['n'])
