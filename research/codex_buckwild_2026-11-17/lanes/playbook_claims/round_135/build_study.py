from pathlib import Path
p=Path(__file__).resolve().parent
s=(p.parent/'round_89/study.py').read_text()
def rep(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a))
 s=s.replace(a,b)
rep("commit='e9315c735'","commit='424276955'")
rep("rows.append({'season':season", """vol=Counter()
     for prev in h:
      for other,v in prev['players'].items():vol[other]+=v[3]
     own=vol[pid];total=sum(vol.values());other=total-own
     if total<=0 or other<=0:counts['zero_attempt_history']+=1;continue
     concentration=sum(sorted((v for k,v in vol.items() if k!=pid),reverse=True)[:2])/other
     ownshare=own/total
     rows.append({'ownshare':ownshare,'other_conc':concentration,'interaction':ownshare*concentration,'season':season""")
rep("d.last_attempts.to_numpy()]);B=np.column_stack([A,d.scoreless.to_numpy()])", "d.last_attempts.to_numpy(),d.ownshare.to_numpy(),d.other_conc.to_numpy()]);B=np.column_stack([A,d.interaction.to_numpy()])")
rep("89000+floor","13500+floor")
rep("90000+floor","13600+floor")
rep("'scoreless':int(z.scoreless.sum()),", "'interaction_mean':float(z.interaction.mean()),")
(p/'study.py').write_text(s)
