from pathlib import Path
p=Path('/workspace/master-betting/research/agent37_fleet/jobs/afl15_aggregate.py')
s=p.read_text()
a="keys=[r['hypothesis'] for r in rows]"
b="""unique=[];seen={};duplicate_tests=0
for r in rows:
 k=r['hypothesis']
 if k in seen:
  prev=seen[k]
  assert not r['primary']
  for c in ['n','roi','effect','t_game','t_date']:
   assert prev.get(c)==r.get(c),(k,c,prev.get(c),r.get(c))
  duplicate_tests+=1
 else:
  seen[k]=r;unique.append(r)
rows=unique
keys=[r['hypothesis'] for r in rows]"""
assert a in s
p.write_text(s.replace(a,b))
