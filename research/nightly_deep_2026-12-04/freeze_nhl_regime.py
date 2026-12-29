#!/usr/bin/env python3
"""Freeze training-only NHL coefficients for prospective paper collection."""
import datetime as dt,hashlib,json
from pathlib import Path
O=Path(__file__).resolve().parent;result=O/'experiment_results.json';z=json.loads(result.read_text());assert 'model' in z and z['coverage']['feature_games_by_season'].get('2023') and z['coverage']['feature_games_by_season'].get('2024')
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
files=['EXPERIMENT_PREREG.md','EXPERIMENT_PREREG_ADDENDUM.md','nhl_experiment.py','nhl_pbp_common.py','nhl_pbp_manifest.json.gz','experiment_results.json']
out={'freeze_created_utc':dt.datetime.now(dt.timezone.utc).isoformat(),'training_seasons':[2023,2024],'training_cutoff':'2025-09-01','feature_lookback':'only games on strictly earlier Pacific dates; team/league empirical Bayes weights as in experiment prereg','models':z['model'],'source_sha256':{x:sha(O/x) for x in files},'purpose':'Future paper predictions only; historical result was exposed, no model promotion. Captures require verified schedule, final past-game source custody, timestamped sized quotes, and native results.'}
(O/'frozen_nhl_regime.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(json.dumps({'freeze_created_utc':out['freeze_created_utc'],'training_seasons':out['training_seasons'],'source_sha256':out['source_sha256']},indent=2))
