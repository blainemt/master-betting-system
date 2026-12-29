#!/usr/bin/env python3
"""Audit receipt filenames, mtimes and worker presence only; never read receipts."""
import collections, datetime as dt, importlib.util, json
from pathlib import Path
HERE=Path(__file__).resolve().parent
LANE=HERE.parent
spec=importlib.util.spec_from_file_location('audit', LANE/'round_5/audit.py')
audit=importlib.util.module_from_spec(spec);spec.loader.exec_module(audit)
old=json.loads((LANE/'round_5/audit_20261125T052900462768Z.json').read_text())
games=collections.defaultdict(set)
for row in old['games']:
    if 'error' in row or 'start_utc' not in row: raise ValueError('invalid schedule metadata')
    games[str(row['id'])].add(audit.parse(row['start_utc']))
now=dt.datetime.now(dt.timezone.utc)
report=audit.make_report(now,games,old['schedule_week_sha256'],old['archived_early_schedule_asof'])
report['schedule_asof_utc']=old['at_utc']
with (HERE/'coverage.json').open('x') as f:json.dump(report,f,indent=2,sort_keys=True);f.write('\n')
issues=[{'id':r['id'],'start_utc':r.get('start_utc'),'warnings':r.get('warnings',[]),'p4_status':r.get('p4_status'),'elapsed_bins':r.get('elapsed_bins')} for r in report['games'] if r.get('warnings') or r.get('error') or r.get('p4_status') in ('MISSING_DUE','MISSING_PENDING','STAT_ERROR','MTIME_CONFLICT')]
with (HERE/'COVERAGE_WARNING.md').open('x') as f:
    f.write('# Immediate coverage metadata warning\n\nAt '+now.isoformat()+', issues: `'+json.dumps(issues,sort_keys=True)+'`; workers: `'+json.dumps(report['workers'],sort_keys=True)+'`. The old schedule may be incomplete or revised. Fixed bins are phase-sensitive; filenames, mtimes and processes do not verify usable quote bodies, complete capture, prices, depth or fills. Thanksgiving and Sunday windows were not yet due. No receipt bodies or outcomes were read. See coverage.json.\n')
print(json.dumps({'at_utc':now.isoformat(),'issues':issues,'workers':report['workers']}))
