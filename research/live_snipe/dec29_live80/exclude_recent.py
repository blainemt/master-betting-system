from pathlib import Path
base=Path('/workspace/master-betting/research/live_snipe')
for name,logs,floor in [
 ('dec29_live',['run_live_retry.log','finish_missing.log'],.9),
 ('dec29_live80',['run_live80.log','finish_missing.log'],.8)]:
 p=base/name/'build_full.py'
 s=p.read_text()
 marker="shutil.copy(D+'candidates.json',D+'candidates_previous.json')"
 assert marker in s
 add=f"""import ast,os
recent=set()
for logname in {logs!r}:
 lp=D+logname
 if not os.path.exists(lp):continue
 recent_lines=[]
 for line in open(lp,errors='replace'):
  if line.startswith('FILLED '):
   recent_lines=[]
  elif line.startswith('Final check rejected legs '):
   recent_lines.append(line)
 for line in recent_lines[-5:]:
  try:
   for b in ast.literal_eval(line.split('Final check rejected legs ',1)[1].strip()):
    recent.add((b['ticker'],b['side']))
  except Exception:pass
filtered=[l for l in legs if (l['ticker'],l['side']) not in recent]
if len(filtered)>=8:
 legs=filtered
"""
 s=s.replace(marker,add+marker)
 compile(s,str(p),'exec')
 p.write_text(s)
