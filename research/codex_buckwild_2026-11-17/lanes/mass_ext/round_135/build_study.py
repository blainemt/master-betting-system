from pathlib import Path
p=Path(__file__).resolve().parent
s=(p.parent/'round_134/study.py').read_text()
s=s.replace("pr=P/'PREREG_2.md'; rel=pr.relative_to(ROOT).as_posix(); commit='bbaf35adb'", "pr=P/'PREREG.md'; rel=pr.relative_to(ROOT).as_posix(); commit='6c525e86e'")
s=s.replace("seasons=['2023-24','2024-25','2025-26']", "seasons=['2022-23','2023-24','2024-25','2025-26']")
start=s.index('names={'); end=s.index('rows=[]',start)
s=s[:start]+s[s.index("alias={",start):s.index('validteams=',start)]+"validteams=set('ATL BOS BKN CHA CHI CLE DAL DEN DET GSW HOU IND LAC LAL MEM MIA MIL MIN NOP NYK OKC ORL PHI PHX POR SAC SAS TOR UTA WAS'.split())\n"+s[end:]
s=s.replace("'concentration':float(q.m.nlargest(5).sum()/minutes) if minutes>0 else 0", "'concentration':float(q.m.nlargest(5).sum()/minutes) if minutes>0 else 0,'minutes':minutes")
s=s.replace("games.append({'gid':str(gid),'date':g.date.iloc[0],'sides':sides})", """classes=[0 if 236<=v['minutes']<=244 else 1 if 261<=v['minutes']<=269 else None for v in sides]
   ot=classes[0] if classes[0] is not None and classes[0]==classes[1] else None
   c['ot_unknown_games']+=int(ot is None);c['ot_games']+=int(ot==1);c['regulation_games']+=int(ot==0)
   games.append({'gid':str(gid),'date':g.date.iloc[0],'sides':sides,'ot':ot})""")
start=s.index('   matches=keys.get'); end=s.index("   row={'gid'",start)
s=s[:start]+"""   if min(len(hh),len(ah))<10:c['insufficient_history']+=1;continue
   if any(hist[-1]['ot'] is None for hist in (hh,ah)):c['unknown_prior_ot']+=1;continue
"""+s[end:]
start=s.index("; venue=(tag=='h')");end=s.index("\n   rows.append(row)",start)
s=s[:start]+";row[tag+'ot']=hist[-1]['ot'];row[tag+'ot_b2b']=row[tag+'ot']*row[tag+'b2b']"+s[end:]
s=s.replace("'home':side['home'],'tip':g['tip']", "'home':side['home'],'ot':g['ot']")
s=s.replace(";c['match_fraction']=c.get('unique_matched_games',0)/c['valid_games']","")
start=s.index("base=[s+v for s in ('h','a')");end=s.index('out[\'exclusion_gate_pass\']',start)
s=s[:start]+"""base=[s+v for s in ('h','a') for v in ('sc','allow','win','margin','b2b','ot')];challenger=base+['hot_b2b','aot_b2b'];train=x.season.isin(seasons[:2]); evaluate=x.season.isin(seasons[2:])
out['training_n']=int(train.sum());out['eligibility']={s:{'games':int(x.season.eq(s).sum()),'dates':int(x.loc[x.season.eq(s),'date'].nunique()),'high_classes':int((x.loc[x.season.eq(s),'total']>240.5).nunique()),'low_classes':int((x.loc[x.season.eq(s),'total']<210.5).nunique()),'home_ot_b2b':int(x.loc[x.season.eq(s),'hot_b2b'].sum()),'away_ot_b2b':int(x.loc[x.season.eq(s),'aot_b2b'].sum())} for s in seasons}
"""+s[end:]
start=s.index('coverage=all(');end=s.index("out['coverage_gate_pass']",start)
s=s[:start]+"""coverage=all(v['valid_games']>=1100 for v in out['source_checks'].values());eligible=all(v['games']>=200 and v['dates']>=30 and v['high_classes']==2 and v['low_classes']==2 for v in out['eligibility'].values());var=all(x.loc[train,col].nunique()>1 for col in challenger)
"""+s[end:]
s=s.replace("13300+2*(2*j+k)","13600+2*j").replace("13400+2*j+k","13500+2*j")
s=s.replace("for period in seasons[1:]+['pooled']:","for period in seasons[2:]+['pooled']:")
s=s.replace("r[seasons[1]]['gain']>0 and r[seasons[2]]['gain']>0", "r[seasons[2]]['gain']>0 and r[seasons[3]]['gain']>0")
s=s.replace("['gid','date','season','total','hhours','ahours']", "['gid','date','season','total','hot','aot','hb2b','ab2b','hot_b2b','aot_b2b']")
(p/'study.py').write_text(s)
