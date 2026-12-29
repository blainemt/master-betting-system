from pathlib import Path
D=Path(__file__).resolve().parent
s=(D.parent/'round_135/study.py').read_text()
s=s.replace('R135 injury flags, no 2026 rows or quotes.', 'R136 injury flag interaction; no 2026 rows or quotes.')
s=s.replace("rec=dict(receiver_flag=rf,qb_flag=qf,season=", "rec=dict(receiver_flag=rf,qb_flag=qf,joint_flag=rf*qf,season=")
s=s.replace("[('filtered',features),('full',features+['receiver_flag','qb_flag'])]", "[('filtered',features+['receiver_flag','qb_flag']),('full',features+['receiver_flag','qb_flag','joint_flag'])]")
s=s.replace('random_state=135','random_state=136').replace('1352026','1362026')
s=s.replace("'hits':int(y.sum()),'observed'", "'hits':int(y.sum()),'joint_positive':int(d.joint_flag.sum()),'joint_positive_games':int(d.loc[d.joint_flag==1,'game'].nunique()),'observed'")
s=s.replace("and res['validation']['ci95'][0]>0 and by<=.10", "and all(res[str(y)]['joint_positive']>=10 for y in (2023,2024,2025)) and res['validation']['joint_positive']>=50 and res['validation']['ci95'][0]>0 and by<=.10")
assert "joint_flag=rf*qf" in s and "'joint_positive_games'" in s and "features+['receiver_flag','qb_flag','joint_flag']" in s and "joint_positive']>=50" in s
(D/'study.py').write_text(s)
