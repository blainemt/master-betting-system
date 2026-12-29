from pathlib import Path
import hashlib,json
root=Path(__file__).resolve().parents[5]
base=root/'research/codex_buckwild_2026-11-17'
paths=sorted(base.glob('round_*/REPORT.md'))
required=[root/'research/self_loop/BLAINE.md',root/'research/COACH_LOG.md',root/'research/grok_work/2026-11-16_overnight.md',root/'research/NEGATIVE_RESULTS.md',root/'research/MODEL_VS_MARKET.md']
items=[]
for p in paths+required:
 b=p.read_bytes(); text=b.decode('utf-8',errors='replace')
 items.append({'path':str(p.relative_to(root)),'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'lines':len(text.splitlines())})
output={'main_reports_read':len(paths),'required_documents_read':len(required),'interpretation':'Files read and inventoried programmatically; this does not claim a line-by-line substantive review. No outcome pool was opened.','items':items}
Path(__file__).with_name('prior_reports_manifest.json').write_text(json.dumps(output,indent=2)+'\n')
print(json.dumps({'main_reports_read':len(paths),'required_documents_read':len(required),'total_bytes':sum(v['bytes'] for v in items)}))
