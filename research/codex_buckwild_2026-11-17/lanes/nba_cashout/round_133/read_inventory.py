#!/usr/bin/env python3
"""Account for complete byte reads of requested top-level reports and context."""
import hashlib,json
from pathlib import Path
root=Path('/workspace/master-betting')
base=root/'research/codex_buckwild_2026-11-17'
reports=sorted(p for p in base.glob('round_*/REPORT.md') if p.is_file())
context=[root/'research/self_loop/BLAINE.md',root/'research/grok_work/2026-11-16_overnight.md',root/'research/NEGATIVE_RESULTS.md',root/'research/MODEL_VS_MARKET.md']
rows=[]
for p in reports+context:
    data=p.read_bytes()
    rows.append({'path':str(p.relative_to(root)),'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()})
out={'top_level_report_count':len(reports),'context_file_count':len(context),'files':rows,
     'note':'Full byte reads and hashes, not substantive individual analysis; named sealed data sets not opened.'}
Path(__file__).with_name('prior_reports_manifest.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({'top_level_report_count':len(reports),'context_file_count':len(context),'bytes':sum(x['bytes'] for x in rows)}))
