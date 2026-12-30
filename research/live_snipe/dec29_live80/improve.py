from pathlib import Path
import shutil
base=Path('/workspace/master-betting/research/live_snipe')
src=(base/'dec29_live80/runlive.py').read_text()

for name in ('dec29_live','dec29_live80'):
 p=base/name/'runlive.py'
 shutil.copy(p,base/name/'runlive_before_rebuild_each.py')
 s=p.read_text()
 lines=s.splitlines()
 out=[];i=0
 while i<len(lines):
  line=lines[i]
  if line=="   elif attempt>0:" and lines[i+1].strip().startswith('fresh,bad'):
   out.extend([line,"    rebuild()","    exclude.clear()"])
   i+=3
   continue
  if line=="     fresh,_=refresh(transport(),E.C['legs'])":
   out.append("     pass")
   assert lines[i+1].strip()=="E.C['legs']=fresh"
   i+=2
   continue
  out.append(line);i+=1
 s=chr(10).join(out)+chr(10)
 old="   if i==0 or i==3:rebuild()"
 assert old in s
 s=s.replace(old,"   if i>0:rebuild()"+chr(10)+"   elif i==0:rebuild()")
 s=s.replace(
 "   place(tier)",
 """   try:
    place(tier)
   except Exception as e:
    import traceback,glob as _glob
    traceback.print_exc()
    unresolved=False
    for pp in _glob.glob(D+'pending_*.json'):
     if json.load(open(pp)).get('state') in ('accepting','accepted_unverified'):
      unresolved=True
    if unresolved or existing(tier):
     raise
    print('Ticket failed; continuing with remaining tickets',tier,repr(e),flush=True)"""
 )
 compile(s,str(p),'exec')
 p.write_text(s)
 print('updated',p)
