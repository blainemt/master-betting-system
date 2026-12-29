
from pathlib import Path
p=Path('/workspace/master-betting/research/agent37_fleet/jobs/afl14_build_cloud.py')
s=p.read_text()
a="\nD=D.drop(columns=['game_date','home_team','away_team'])\nimport gc;gc.collect()"
assert a in s
s=s.replace(a,"")
b="for c in E:\n if isinstance(E[c].dtype,pd.CategoricalDtype):E[c]=E[c].astype(str)"
assert b in s
s=s.replace(b,b+a)
s=s.replace("mapping={};matchstats=","print('matching events',len(E),flush=True)\nmapping={};matchstats=")
s=s.replace("# Attach matched game identifiers.","print('kalshi mapping done',len(kmap),flush=True)\n# Attach matched game identifiers.")
p.write_text(s)
