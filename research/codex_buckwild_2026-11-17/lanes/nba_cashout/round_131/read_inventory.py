#!/usr/bin/env python3
"""Read and hash requested historical reports without opening data pools."""
import hashlib
import json
from pathlib import Path
root=Path('research/codex_buckwild_2026-11-17')
reports=sorted(p for p in root.glob('round_*/REPORT.md') if p.is_file())
docs=[Path('research/self_loop/BLAINE.md'),Path('research/COACH_LOG.md'),
      Path('research/grok_work/2026-11-16_overnight.md'),Path('research/NEGATIVE_RESULTS.md'),
      Path('research/MODEL_VS_MARKET.md')]
combined=hashlib.sha256()
rows=[]
for p in reports+docs:
    b=p.read_bytes()
    h=hashlib.sha256(b).hexdigest()
    combined.update((str(p)+'\0'+h+'\n').encode())
    rows.append({'path':str(p),'bytes':len(b),'sha256':h})
out={'top_level_report_count':len(reports),'requested_context_document_count':len(docs),
     'aggregate_sha256':combined.hexdigest(),'files':rows,
     'note':'Programmatic full-text read for inventory; not individual substantive analysis of every report.'}
path=root/'lanes/nba_cashout/round_131/prior_reports_manifest.json'
path.write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps({'top_level_reports':len(reports),'context_documents':len(docs),'aggregate_sha256':combined.hexdigest()}))
