from pathlib import Path
p=Path('/workspace/master-betting/research/agent37_fleet/jobs/afl15_sports.py')
s=p.read_text()
a=" h=h[h.t>h.signal_t]\n"
a=a.replace('\\n','\n')
lines=s.splitlines()
out=[]
count=0
for i,l in enumerate(lines):
 if l=="   D=D.merge(C,on=K3,how='left')":
  out.append("   D=D.drop(columns=['close_t','close_line','close_fair'],errors='ignore')")
  count+=1
 out.append(l)
 if l==" h=h[h.t>h.signal_t]":
  out.append(" h=h.drop(columns=['close_t'],errors='ignore')")
  count+=1
assert count==2,count
p.write_text('\n'.join(out)+'\n')
