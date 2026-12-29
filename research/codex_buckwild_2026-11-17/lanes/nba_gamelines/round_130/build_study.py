from pathlib import Path
p=Path(__file__).resolve().parent
s=(p.parent/'round_129'/'study.py').read_text()
def rep(a,b):
 global s
 assert s.count(a)==1,(a,s.count(a))
 s=s.replace(a,b)
rep('Frozen four-season recent scoring-shock replay with union game spine.', 'Frozen four-season opponent-adjusted possession-shock replay with union game spine.')
rep('round_129/PREREG.md', 'round_130/PREREG.md')
s=s.replace("d25131edd", "5a86c97b2")
rep("'home','pts'])", "'home','pts','fga','fta','oreb','tov'])")
rep("for team,q in g.groupby('team'):\n   if len(q)<5", "for team,q in g.groupby('team'):\n   if q[['fga','fta','oreb','tov']].isna().any().any() or not np.isfinite(q[['fga','fta','oreb','tov']].to_numpy()).all() or (q[['fga','fta','oreb','tov']].to_numpy()<0).any(): why.append('invalid_possessions')\n   if len(q)<5")
rep("'pts':float(q.pts.sum())})", "'pts':float(q.pts.sum()),'poss':float(q.fga.sum()+.44*q.fta.sum()-q.oreb.sum()+q.tov.sum())})")
rep("if any(x is None for x in hh+aa):counts['history_gaps']+=1;continue", "if any(x is None or x[6] is None for x in hh+aa):counts['history_gaps']+=1;continue")
rep("np.mean([x[1]+x[2] for x in v[-3:]])-np.mean([x[1]+x[2] for x in v])", "np.mean([x[6] for x in v[-3:]])-np.mean([x[6] for x in v])")
rep("joint=(hi+ai)/120", "joint=(hi+ai)/100")
rep("hist[h['team']].append((date,h['pts'],a['pts'],g['ot'],g['shape']));hist[a['team']].append((date,a['pts'],h['pts'],g['ot'],g['shape']))", """pace=(h['poss']+a['poss'])/2
    def adjusted(opponent):
     recent=hist[opponent][-10:]
     if len(recent)<5 or any(x is None for x in recent): return None
     return pace-np.mean([x[5] for x in recent])
    hadj=adjusted(a['team']);aadj=adjusted(h['team'])
    hist[h['team']].append((date,h['pts'],a['pts'],g['ot'],g['shape'],pace,hadj));hist[a['team']].append((date,a['pts'],h['pts'],g['ot'],g['shape'],pace,aadj))""")
rep('seed=129000+j*100+k*3','seed=130000+j*100+k*3')
(p/'study.py').write_text(s)
