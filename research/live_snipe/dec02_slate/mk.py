import re
s=open('pool_src.py').read()
s=s.replace("if not(0.50<=ya<=0.94): dr('ask band'); continue","if not(0.50<=ya<=0.96): dr('ask band'); continue")
s=s.replace("if es not in('not listed','Active'): dr('injury'); continue","if es not in('not listed','Active'): dr('injury'); continue\n                if team in STALE_NHL: dr('nhl team model predates new Outs'); continue")
s=s.replace("('KXNHLPTS','nhl','player_points'),","('KXNHLPTS','nhl','player_points'),('KXNHLSOG','nhl','player_shots_on_goal'),")
s=s.replace("C=[];drop={}","C=[];drop={}\nSTALE_NHL={'TBL','TB','MTL','STL'}  # Watcher: Guhle/Bolduc Out (MTL), Buchnevich DTD (STL), Cirelli DTD/Cernak (TBL) after Dec 1 20:04 model",1)
assert 'STALE_NHL' in s and '0.96' in s
open('pool.py','w').write(s)
