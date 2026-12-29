#!/usr/bin/env python3
"""Inspect root game fields only; no ticket settlements or outcome grading."""
from pathlib import Path
import hashlib,json
root=Path(__file__).resolve().parents[3]; p=root/'data/live_snipe/boxes_2026-10-21.json'; obj=json.loads(p.read_text()); games=list(obj.values()); fields=sorted({k for r in games for k in r}); names={'timestamp','observed_at','captured_at','snapshot_time','period','clock','display_clock','game_clock','yes_ask','live_ask'}
with p.open('rb') as f: sha=hashlib.file_digest(f,'sha256').hexdigest()
r={'file':str(p.relative_to(root)),'sha256':sha,'game_entries':len(games),'game_level_fields':fields,'matching_timing_clock_or_ask_fields':sorted(names.intersection(fields)),'eligible_new_scored_rows':0,'note':'Game-level fields only; not a proof about nested fields or other sources.'}
Path(__file__).with_name('clock_inventory.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
