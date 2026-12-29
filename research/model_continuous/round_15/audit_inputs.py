#!/usr/bin/env python3
"""Bounded, outcome-blind source inventory for round 15; never opens databases."""
import hashlib
import json
from pathlib import Path
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
college = ROOT / 'research/college_pregame_2026-11-28'
paths = [college / n for n in ('cfb_v2_features.parquet', 'cfb_v2_predictions.parquet', 'cfb_2026_replay_forecasts.parquet', 'kalshi_pregame_prices.parquet')]
def fingerprint(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()
files = []
for p in paths:
    schema = pq.read_schema(p)
    relevant = [name for name in schema.names if any(token in name.lower() for token in ('rival', 'playoff', 'cfp', 'leverage', 'timestamp', 'quote', 'ask', 'time', 'asof'))]
    files.append({'path': str(p.relative_to(ROOT)), 'sha256': fingerprint(p), 'schema_columns': schema.names, 'relevant_columns': relevant})
rival_path = ROOT / 'data/ref/rivalries_cfb.json'
rival = json.loads(rival_path.read_text())
shadow_paths = [college / 'shadow/2026-11-28.json', college / 'shadow/2026-11-28-v2.json']
shadows = []
for path in shadow_paths:
    obj = json.loads(path.read_text())
    shadows.append({'path': str(path.relative_to(ROOT)), 'sha256': fingerprint(path), 'top_level_keys': sorted(obj) if isinstance(obj, dict) else ['<list>']})
report = {'parquet_schemas_only': files, 'rivalry_reference': {'path': str(rival_path.relative_to(ROOT)), 'sha256': fingerprint(rival_path), 'curation': rival.get('curation'), 'knowledge_cutoff_claim': rival.get('knowledge_cutoff'), 'pair_records': len(rival['pairs'])}, 'shadow_envelopes_only': shadows, 'custody_files': sorted(str(p.relative_to(ROOT)) for p in (ROOT / 'research/forecast_custody').glob('*') if p.is_file()), 'limitations': 'Schemas and envelope keys do not establish complete records, pregame custody, eligibility, or absence of data elsewhere. No row values or outcomes were inspected.'}
(HERE / 'input_audit.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
