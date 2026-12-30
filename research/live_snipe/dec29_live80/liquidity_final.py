from pathlib import Path
base=Path('/workspace/master-betting/research/live_snipe')
for name,bid in [('dec29_live','.80'),('dec29_live80','.70')]:
 p=base/name/'fullmodel.py'
 s=p.read_text()
 old=f"if bid<{bid} or ask-bid>.1001:"
 assert old in s
 s=s.replace(old,f"if not l.get('_final_check') and (bid<{bid} or ask-bid>.1001):")
 compile(s,str(p),'exec')
 p.write_text(s)
