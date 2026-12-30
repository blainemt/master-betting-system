import sys,json,shutil,collections,math
from pathlib import Path
D=Path('/workspace/master-betting/research/live_snipe/dec29_nbanhl/')
T=D/'tomorrow'
for fn in ['mapping.py','context.py','build.py']:
 s=(D/fn).read_text()
 s=s.replace("D='/workspace/master-betting/research/live_snipe/dec29_nbanhl/'","D='/workspace/master-betting/research/live_snipe/dec29_nbanhl/tomorrow/'")
 s=s.replace("/workspace/master-betting/research/live_snipe/dec29_nbanhl'","/workspace/master-betting/research/live_snipe/dec29_nbanhl/tomorrow'")
 s=s.replace('date(2026,12,29)','date(2026,12,30)')
 (T/fn).write_text(s)
# Preserve context imports: mapping defines D, context imports mapping.
