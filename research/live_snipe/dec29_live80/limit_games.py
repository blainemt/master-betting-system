from pathlib import Path
p=Path('/workspace/master-betting/research/live_snipe/dec29_live80/build_full.py')
s=p.read_text()
marker="shutil.copy(D+'candidates.json',D+'candidates_previous.json')"
assert marker in s
add="""# Limit exposure to live-price changes by keeping a smaller set of strong candidates.
def confidence(l):
 p=l.get('model_p')
 if p is None:p=float(l.get('live_p') or 0)
 lp=l.get('live_p')
 lower=min(float(p),float(lp)) if lp is not None else float(p)
 return min(float(p)-float(l['side_ask']),.15)+.3*(float(l['side_bid'])-float(l['side_ask']))+.1*(lower-.8)

ranked_legs=sorted(legs,key=confidence,reverse=True)
selected_small=[]
used_games=set()
for l in ranked_legs:
 if l.get('player') or l.get('segment')!='full':continue
 if l['game'] in used_games:continue
 selected_small.append(l);used_games.add(l['game'])
 if len(selected_small)>=12:break
if len(selected_small)>=4:
 # Allow several alternatives per selected game for the runner's own selection.
 legs=[l for l in ranked_legs if l['game'] in used_games and not l.get('player') and l.get('segment')=='full']
"""
s=s.replace(marker,add+marker)
compile(s,str(p),'exec')
tmp=p.with_suffix('.tmp');tmp.write_text(s);tmp.replace(p)
