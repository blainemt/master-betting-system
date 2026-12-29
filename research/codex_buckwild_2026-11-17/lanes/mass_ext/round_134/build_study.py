from pathlib import Path
p=Path(__file__).parent
s=(p.parent/'round_133/study.py').read_text()
s=s.replace('from zoneinfo import ZoneInfo','import sqlite3')
s=s.replace("commit='5d05ea6fb'","commit='bbaf35adb'").replace("pr=P/'PREREG.md'","pr=P/'PREREG_2.md'")
s=s.replace("seasons=['2022-23','2023-24','2024-25','2025-26']","seasons=['2023-24','2024-25','2025-26']")
s=s.replace("train=x.season.isin(seasons[:2]); evaluate=x.season.isin(seasons[2:])","train=x.season.eq(seasons[0]); evaluate=x.season.isin(seasons[1:])")
s=s.replace('for s in seasons[2:]', 'for s in seasons[1:]').replace("for period in seasons[2:]+['pooled']:","for period in seasons[1:]+['pooled']:")
s=s.replace("r[seasons[2]]['gain']>0 and r[seasons[3]]['gain']>0", "r[seasons[1]]['gain']>0 and r[seasons[2]]['gain']>0")
coverage=(p/'coverage.py').read_text()
block=coverage[coverage.index('names={'):coverage.index("out={'prereg_commit'")]
block=block.replace("with sqlite3.connect('file:'+str(R/'data/odds_hist.db')", "with sqlite3.connect('file:'+str(ROOT/'data/odds_hist.db')")
# Use only the exact three eligible season windows. The bounds are fixed and exclude sealed data.
block=block.replace("'2022-10-01T00:00:00Z'", "'2023-10-01T00:00:00Z'")
a=s.index('zones = {');b=s.index('rows=[]',a);s=s[:a]+block+s[b:]
s=s.replace("for side in sides: offset(side['team'],g.date.iloc[0])", "for side in sides:\n    side['team']=alias.get(side['team'],side['team']);side['opp']=alias.get(side['opp'],side['opp'])\n    assert side['team'] in validteams and side['opp'] in validteams")
old="home=next(s for s in g['sides'] if s['home']); away=next(s for s in g['sides'] if not s['home']); hh=history[home['team']]; ah=history[away['team']]"
new=old+"\n   matches=keys.get((str(day.date()),home['team'],away['team']),[]);g['tip']=matches[0][1] if len(matches)==1 else None\n   if g['tip'] is not None:c['unique_matched_games']+=1"
s=s.replace(old,new)
s=s.replace("if any(sum(int(v['home']) for v in hist[-10:]) < 2 or sum(not v['home'] for v in hist[-10:]) < 2 for hist in (hh,ah)):continue", "if any(sum(int(v['home']) for v in hist[-10:]) < 2 or sum(not v['home'] for v in hist[-10:]) < 2 for hist in (hh,ah)):continue\n   if g['tip'] is None or any(hist[-1]['tip'] is None for hist in (hh,ah)):continue\n   hours=[(g['tip']-hist[-1]['tip']).total_seconds()/3600 for hist in (hh,ah)]\n   if not all(0<v<=240 for v in hours):continue")
a=s.index("   for tag,hist in [('h',hh),('a',ah)]:\n    row[tag+'jump']")
b=s.index('   rows.append(row)',a)
s=s[:a]+"   row['hhours'],row['ahours']=hours\n"+s[b:]
s=s.replace("'venue':side['team'] if side['home'] else other['team']", "'tip':g['tip']")
s=s.replace("c['sha256']=h.hexdigest();out['source_checks'][season]=c", "c['match_fraction']=c.get('unique_matched_games',0)/c['valid_games'];c['sha256']=h.hexdigest();out['source_checks'][season]=c")
s=s.replace("for v in ('sc','allow','win','margin','b2b','dense4','jump')];challenger=base+['hinter','ainter']", "for v in ('sc','allow','win','margin','b2b')];challenger=base+['hhours','ahours']")
a=s.index("out['interaction_counts']=");b=s.index("out['training_n']=",a);s=s[:a]+s[b:]
s=s.replace("coverage=all(v['valid_games']>=1100 for v in out['source_checks'].values())", "coverage=all(v['valid_games']>=1100 and v['match_fraction']>=.90 for v in out['source_checks'].values())")
s=s.replace("eligible=all(v['games']>=200 and v['dates']>=30 and v['high_classes']==2 and v['low_classes']==2 for v in out['eligibility'].values());", "eligible=all(v['games']>=200 and v['dates']>=30 and v['high_classes']==2 and v['low_classes']==2 for v in out['eligibility'].values()) and train.sum()>=200 and x.loc[train,'date'].nunique()>=30;")
s=s.replace("['gid','date','season','total','hdense4','adense4','hjump','ajump','hinter','ainter']", "['gid','date','season','total','hhours','ahours']")
(p/'study.py').write_text(s)
