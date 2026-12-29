
import json,subprocess
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
B=F/'outputs/afl14_staging_build_16b/000/output'
inputs=[str(B/'books.parquet'),str(B/'events.parquet')]+[str(p) for p in sorted((F/'jobs/afl14_stage/build').glob('pairs_*.parquet'))]
json.dump({'jobs':[{'name':'weekly_nfl','script':str(F/'jobs/afl14_weekly_nfl.py'),'args':[],'inputs':inputs}]},open(F/'jobs/afl14_weekly_manifest.json','w'))
