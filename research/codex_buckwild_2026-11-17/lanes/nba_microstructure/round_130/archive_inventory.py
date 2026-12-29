from pathlib import Path
import hashlib,json,re,subprocess
root=Path('research/codex_buckwild_2026-11-17')
entries=[]
for p in sorted(root.glob('round_*/REPORT.md'),key=lambda x:int(re.search(r'round_(\d+)',str(x)).group(1))):
 b=p.read_bytes()
 entries.append({'path':str(p),'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)})
tracked=subprocess.check_output(['git','ls-tree','-r','--name-only','HEAD','--',str(root)],text=True).splitlines()
tracked={x for x in tracked if re.fullmatch(r'research/codex_buckwild_2026-11-17/round_\d+/REPORT\.md',x)}
missing=sorted(tracked-{e['path'] for e in entries})
result={'method':'read and SHA-256 each accessible top-level report; mechanical inventory only, not substantive review','accessible_reports':len(entries),'tracked_missing_in_worktree':len(missing),'missing':missing,'entries':entries}
Path('research/codex_buckwild_2026-11-17/lanes/nba_microstructure/round_130/prior_reports_manifest.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({'accessible':len(entries),'tracked_missing':len(missing)}))
