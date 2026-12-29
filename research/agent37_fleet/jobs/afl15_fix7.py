from pathlib import Path
import re
J=Path('/workspace/master-betting/research/agent37_fleet/jobs')
p=J/'afl15_kalshi.py'
s=p.read_text()
old=" L,_=ticket_data()\n G=pd.concat"
assert old in s
s=s.replace(old," L=data('ticket_legs.parquet')[['sport','game','game_date']].copy()\n L['game_key']=L.sport.astype(str)+':'+L.game.astype(str)\n G=pd.concat",1)
lines=s.splitlines()
n=0
for i,l in enumerate(lines):
 if "m=re.match(" in l and "A-Z]+?)" in l:
  lines[i]="   m=re.match(r'^([A-Z]+?)([0-9]+(?:[.][0-9]+)?)$',suf)"
  n+=1
assert n==1,n
p.write_text('\n'.join(lines)+'\n')
w=''.join((J/n).read_text() for n in ['afl15_common.py','afl15_sports.py','afl15_kalshi.py','afl15_tickets.py','afl15_main.py'])
(J/'afl15_worker.py').write_text(w)
(J/'afl15_versions/afl15_worker_v5.py').write_text(w)
