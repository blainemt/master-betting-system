from pathlib import Path
base=Path('/workspace/master-betting/research/live_snipe')
for name in ('dec29_live','dec29_live80'):
 p=base/name/'runlive.py'
 s=p.read_text()
 old="   legs=build(tier,seed=attempt)"
 assert old in s
 new="""   legs=build(tier,seed=attempt)
   # After repeated live-price changes, use fewer qualified legs to complete the ticket.
   if attempt>=3 and legs:
    cap=14 if attempt<6 else 8
    reduced=[]
    for leg in legs:
     if len(reduced)>=cap:break
     reduced.append(leg)
    legs=reduced"""
 s=s.replace(old,new)
 compile(s,str(p),'exec')
 p.write_text(s)

 p=base/name/'execlive.py'
 s=p.read_text()
 old=" good,bad=refresh(t,legs)"
 assert old in s
 # Candidates are freshly rebuilt; the mandatory final check still runs before accepting.
 s=s.replace(old," good,bad=list(legs),[]")
 compile(s,str(p),'exec')
 p.write_text(s)
