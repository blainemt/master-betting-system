from pathlib import Path
p=Path(__file__).resolve().parent
s=(p.parent/'round_135/study.py').read_text()
def rep(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a))
 s=s.replace(a,b)
rep("commit='424276955'", "commit='fb7629ca1'")
rep("rows.append({'ownshare':ownshare", """prior=Counter();appear=Counter()
     for previous in h[:-1]:
      for otherid,v in previous['players'].items():
       prior[otherid]+=v[3];appear[otherid]+=1
     denominator=sum(prior.values())
     if denominator<=0:counts['zero_prior_nine_attempts']+=1;continue
     missing=sum(v for otherid,v in prior.items() if otherid!=pid and appear[otherid]>=4 and otherid not in h[-1]['players'])/denominator
     rows.append({'missing_share':missing,'ownshare':ownshare""")
rep("B=np.column_stack([A,d.interaction.to_numpy()])", "A=np.column_stack([A,d.interaction.to_numpy()]);B=np.column_stack([A,d.missing_share.to_numpy()])")
rep("13500+floor", "13600+floor")
rep("13600+floor)[0]", "13700+floor)[0]")
rep("'interaction_mean':float(z.interaction.mean()),", "'missing_share_mean':float(z.missing_share.mean()),'missing_share_positive':int((z.missing_share>0).sum()),")
(p/'study.py').write_text(s)
