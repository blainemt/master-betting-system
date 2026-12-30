from pathlib import Path
p=Path('/workspace/master-betting/research/live_snipe/dec29_live80/runlive.py')
lines=p.read_text().splitlines()
out=[];i=0;count=0
while i<len(lines):
 line=lines[i]
 if line=="   elif attempt>0:":
  out.extend(["   elif attempt>0:","    rebuild()","    exclude.clear()"])
  i+=3;count+=1;continue
 if line=="     fresh,_=refresh(transport(),E.C['legs'])":
  i+=2;count+=1;continue
 out.append(line);i+=1
assert count==2,count
p.write_text(chr(10).join(out)+chr(10))
