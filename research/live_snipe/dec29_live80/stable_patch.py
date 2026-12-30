from pathlib import Path
base=Path('/workspace/master-betting/research/live_snipe')
for name,floor in [('dec29_live',.9),('dec29_live80',.8)]:
 p=base/name/'build_full.py'
 s=p.read_text()
 marker="shutil.copy(D+'candidates.json',D+'candidates_previous.json')"
 assert marker in s
 addition=f"""def stable(l):
 p=l.get('model_p')
 if p is None:return True
 lp=l.get('live_p')
 return (l['side_ask']>={floor}+.01-1e-9 and p>={floor}+.015
         and p-l['side_ask']>=.015 and (lp is None or float(lp)>={floor}+.015))
stable_legs=[l for l in legs if stable(l)]
import math
games={{}}
for l in stable_legs:
 games[l['game']]=min(games.get(l['game'],1.),l['side_ask'])
capacity=math.prod(1/v for v in games.values())
required=4 if {floor}>=.9 else 12
if len(games)>=4 and capacity>=required:
 legs=stable_legs
"""
 s=s.replace(marker,addition+marker)
 compile(s,str(p),'exec')
 p.write_text(s)
