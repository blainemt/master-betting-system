from pathlib import Path
p=Path('/workspace/master-betting/research/agent37_fleet/jobs/afl15_aggregate.py')
s=p.read_text()
a=s.index('unique=[];seen={};duplicate_tests=0')
b=s.index("keys=[r['hypothesis'] for r in rows]")
new="""seen=set()
for r in rows:
 k=r['hypothesis']
 if k in seen:
  assert not r['primary']
  r['hypothesis']=k+f"|duplicate_shard_{r['shard']}"
 seen.add(r['hypothesis'])
"""
p.write_text(s[:a]+new+s[b:])
