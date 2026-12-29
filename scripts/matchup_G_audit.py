"""Intensity audit plus attributed owner audits; no repeat of their experiments."""
import json,hashlib,re
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'research/loop_runs/matchup_2026-10-30'
def line(path,needle):
 p=ROOT/path
 for i,s in enumerate(p.read_text().splitlines(),1):
  if needle in s:return f'{path}:{i}'
 raise ValueError((path,needle))

def main():
 rows=[];manifest=[]
 specs=[
 ('Curated named historical rivalry','basic','historic','engine/matchup/intensity.py','pairs =','Versioned data/ref/rivalries_{sport}.json; subjective expert priors,0 downloads.'),
 ('Division / per-game conference rival','basic','historic','engine/matchup/intensity.py','division =','NBA/NFL static divisions; NHL modern alignment only; CFB event conference IDs preserve realignment.'),
 ('Marquee national television / broadcast network','basic','historic','scripts/matchup_G_data.py','NETWORKS=','NBA/CFB ESPN cached broadcast fields; NHL/NFL unavailable in reused panels. Exact whitelist excludes ESPN+.'),
 ('Raw ESPN national tag versus actual marquee network','advanced','historic','scripts/matchup_G_data.py','broadcast_national_tag=','Raw national label would flag most CFB streaming games; retained separately, never equated with heated game.'),
 ('Recent playoff series last three seasons','advanced','meetings','engine/matchup/intensity.py','playoff =','Earlier archived playoff game/season types; distinct seasons, not round/winner. Missing earlier seasons undercount.'),
 ('Prior head-to-head blowout revenge','advanced','meetings','engine/matchup/intensity.py','threshold =','Earlier scores only, fixed sport margins with365day decay; symmetric game hypothesis, not private player motive.'),
 ('Season-series state and competitive meetings','advanced','meetings','engine/matchup/intensity.py','series =','Earlier same-season head-to-head wins,4game prior; no current/final series state.'),
 ('Close market spread','basic','close_interaction','engine/matchup/intensity.py','scale =','NFL archived spreads, most CFB; very sparse NBA; NHL missing. Historical quote-vintage uncertified.'),
 ('Market total and correctly signed implied team total','basic',None,'engine/matchup/intensity.py',"c['implied_home']",'Cached NFL/CFB and sparse NBA; home total=(total-home signed handicap)/2. NHL absent.'),
 ('Prior-role star intensity interaction','advanced','role_interaction','engine/matchup/intensity.py','def role(','NBA/NHL prior minute thresholds; NFL/CFB prior production thresholds. Not measured usage or confirmed starter.'),
 ('Prior-role bench intensity interaction','advanced','role_interaction','scripts/matchup_G_data.py','bench_intensity=','No target-game starters/minutes determine features. Actual lineup roles still missing.'),
 ('Player-specific intensity sensitivity in exposure','super-advanced','rate_exposure','engine/matchup/intensity.py','def sensitivity(','NBA/NHL prior minutes,20own/100league priors,90day decay; missing football minutes not fabricated.'),
 ('Player-specific intensity sensitivity in scoring rate','super-advanced','rate_exposure','scripts/matchup_G_data.py','rate_sensitivity=','NBA/NHL stat/minute; NFL/CFB full-stat proxy is production, not true route/snap efficiency.'),
 ('Rate times exposure decomposition','super-advanced','rate_exposure','scripts/matchup_G_data.py',"oldrate=",'Separate exposure and rate residuals/conditional sensitivities, rather than a blanket rivalry bump.'),
 ('Combined heavily shrunk pregame intensity score','super-advanced','combined','engine/matchup/intensity.py','score =','Fixed weights,75% shrink toward neutral. Component coverage/missingness preserved.'),
 ('Intensity times spread closeness','super-advanced','close_interaction','engine/matchup/intensity.py','close_intensity=','No market-line substitution; NHL cannot estimate this increment without a signed spread.'),
 ('Intensity effects on stars versus regular versus bench','advanced','role_interaction','scripts/matchup_G_eval.py',"for rr,v in z.groupby('role')",'Separate prior-role reliability and mechanism tables. Roles are proxies, not announced lineup.'),
 ('Player versus former team / current roster spell','advanced','blocked','research/loop_runs/matchup_2026-10-30/G_DATA_GAPS.md','Former-team revenge','Earlier spells cached, but target roster changes need timestamped identity; not inferred from target box.'),
 ('Prior fight / technical / ejection revenge linkage','super-advanced','blocked','research/loop_runs/matchup_2026-10-30/G_DATA_GAPS.md','Fight/ejection revenge','Historical PBP cached; complete official discipline/player linkage and quote-time roster not built.'),
 ('Standings games back and playoff bubble','advanced','blocked','research/loop_runs/matchup_2026-10-30/G_DATA_GAPS.md','Standings/playoff stakes','Earlier wins cached; official historical seed/tiebreak/clinched-state snapshots unavailable in G.'),
 ('Late-season elimination / clinch / seeding leverage','super-advanced','blocked','research/loop_runs/matchup_2026-10-30/G_DATA_GAPS.md','Standings/playoff stakes','Month alone is not playoff leverage; no made-up late-season urgency bonus.'),
 ('Star versus star actual usage and active status','super-advanced','blocked','research/loop_runs/matchup_2026-10-30/G_DATA_GAPS.md','Star-vs-star usage','Prior production/minutes available; on-court usage and both-star confirmed pregame availability missing.'),
 ('Rivalry multiplied by referee foul/penalty tendency','super-advanced','blocked','research/loop_runs/matchup_2026-10-30/G_DATA_GAPS.md','Referee assignment','Partial historical crews exist; timestamped pregame assignment and joint calibration missing.'),
 ('Rest/load management versus marquee TV','advanced','blocked','research/loop_runs/matchup_2026-10-30/G_DATA_GAPS.md','Coach tactical change','Owner N/O/P/Q audits cover baseline rest; no new generic rest recipe. Need announced availability.'),
 ('Coach rivalry-specific tactical deployment / changes','super-advanced','blocked','research/loop_runs/matchup_2026-10-30/G_DATA_GAPS.md','Coach tactical change','Observed rotation is not a pregame coach plan; timestamped announcement corpus absent.'),
 ('Contract year / new-team motivation / NIL','advanced','blocked','research/loop_runs/matchup_2026-10-30/G_DATA_GAPS.md','Contract year','No all-sport as-of contract/transaction corpus; CFB NIL is not pro contract year.'),
 ('Lookahead / schedule sandwich / rivalry next game','advanced','absent','research/loop_runs/matchup_2026-10-30/G_DATA_GAPS.md','personal motivation','Future schedules are public; actual effort/rotation intent unobserved. Not numerically tested.'),
 ('Travel/time zones/altitude interaction with rivalry','advanced','absent','research/loop_runs/matchup_2026-10-30/G_DATA_GAPS.md','Coach tactical change','Baseline inputs audited by sport owners; no new generic travel increment repeated.'),
 ('In-game technicals/fouls/ejections analysis only','advanced','analysis','scripts/matchup_G_pbp.py','def nba(','Cached PBP and box PF; outcome counts only, never pregame predictors. NBA parser-specific, not football zero.'),
 ('NHL penalty/PIM/fight/misconduct analysis only','advanced','analysis','scripts/matchup_G_pbp.py','def nhl(','Native NHL cached PBP/independent PIM boxes; analysis only; other sports use discipline analogues.'),
 ('NFL/CFB penalties / unsportsmanlike analysis only','advanced','analysis','scripts/matchup_G_pbp.py','def football(','Public E/Q parquet, no large download. Unsportsmanlike parser NFL-only; CFB penalty flag/count proxy.'),
 ('Pace and game-total versus market intensity effects','advanced','analysis','scripts/matchup_G_eval.py','def mechanisms(','Pace proxies explicitly sport-specific; archived final market lines have unknown pre-quote vintage.'),
 ('Blowout probability versus rivalry/intensity','advanced','analysis','scripts/matchup_G_eval.py',"g['blowout']",'Fixed20/4/21/28 margins; high-vs-other association, not causal minutes projection.'),
 ('Lead changes / close late as in-game heat proxy','super-advanced','analysis','scripts/matchup_G_pbp.py','def score_path(','Outcome-only; verified score paths; sport-specific late-close thresholds5NBA/1NHL/8football.'),
 ('Line steam / CLV versus rivalry public narrative','super-advanced','blocked','research/loop_runs/matchup_2026-10-30/G_DATA_GAPS.md','Line movement/steam/CLV','Timestamped same-strike quote histories not integrated; no public-narrative chase rule.'),
 ('Current-live real-line intensity increment and tail calibration','super-advanced','combined','scripts/matchup_G_eval.py','def evaluate(','Separate60–70/70–85/85+ n/mean/hit, deciles, ECE and top10/20 paired game CIs. Pseudo success never certifies live85+.'),
 ]
 for sport,wave in [('nba','N'),('nhl','O'),('nfl','P'),('cfb','Q')]:
  src=OUT/f'{wave}_AUDIT.json';body=src.read_bytes();manifest.append(dict(source=str(src.relative_to(ROOT)),sha256=hashlib.sha256(body).hexdigest(),role='Attributed existing sport-owner audit; no G repeat experiment'))
  for r in json.loads(body)['rows']:
   rows.append(dict(r,sport=sport.upper(),origin=f'Inherited {wave} audit, retained without rerunning its tests',data_availability=r.get('data_availability',r.get('availability','See attributed owner audit')),test_result=f"{wave} owner evidence (not a G test): "+r.get('test_result','No new G test')))
  results=json.loads((OUT/f'G_{sport.upper()}_RESULTS.json').read_text()) if (OUT/f'G_{sport.upper()}_RESULTS.json').exists() else {}
  for inp,level,group,path,needle,avail in specs:
   ev=line(path,needle);keys=[k for k in results if k.endswith('/'+str(group))];passed=sum(results[k]['score_gate'] for k in keys);affected=sum(results[k]['affected_rows'] for k in keys)
   status='present-research-only';test='No separate predictive candidate; see G component/mechanism outputs. No promotion.'
   if group in ['blocked','absent']:status='blocked-no-data' if group=='blocked' else 'absent';test='Not tested; exact as-of input/measurement unavailable. No zero-valued invented effect.'
   elif group=='analysis':test='Outcome-only associations with5000 whole-game CIs in G_'+sport.upper()+'_PBP_EFFECTS.json / G_'+sport.upper()+'_EFFECTS.json; never features.'
   elif group:
    status='tested-failed' if affected and not passed else 'present-research-only'
    test=f'{len(keys)} stat/cohort/season screens; {passed} nominal joint-loss passes; {affected} summed affected side rows (not unique contracts). All unpromoted: current-live/vintage/selection gate not certified. See G_{sport.upper()}_RESULTS.json.'
   if inp.startswith('In-game technicals') and sport!='nba':status='blocked-no-data';test='NBA-specific parser; use sport penalty discipline analogue. No literal basketball technical claim.'
   if inp.startswith('NHL penalty') and sport!='nhl':status='blocked-no-data';test='NHL-specific input; use corresponding sport discipline measure.'
   if inp.startswith('NFL/CFB penalties') and sport not in ['nfl','cfb']:status='blocked-no-data';test='Football-specific input; use sport foul/PIM analogue.'
   if inp.startswith('Marquee national') and sport in ['nfl','nhl']:status='blocked-no-data';test='Broadcast field missing from reused panel, no weekday-to-national inference.'
   if inp=='Close market spread' and sport=='nhl':status='blocked-no-data';test='No signed pregame puck spread in reused schedule; feature unavailable.'
   rows.append(dict(sport=sport.upper(),input=inp,level=level,status=status,evidence=ev,data_availability=avail.format(sport=sport),test_result=test,origin='G intensity audit',candidate=group if group in ['historic','meetings','close_interaction','role_interaction','rate_exposure','combined'] else None))
 for i,r in enumerate(rows,1):r['G_id']=f'G-{r["sport"]}-{i:03d}'
 out=dict(wave='G',scope='Intensity-specific audit plus attributed full sport-owner table-stakes audits, avoiding duplicate generic experiments',rows=rows,status_counts=dict(Counter(r['status'] for r in rows)),promotion=False,owner_sources=manifest)
 (OUT/'G_AUDIT.json').write_text(json.dumps(out,indent=2));lines=['# G all-sport table-stakes and intensity audit','','Each sport has a full three-level table. Existing N/O/P/Q rows are attributed carry-forward evidence, not repeated experiments. G-specific rows distinguish actual built hypotheses from data blockers. Present-live means existence, not proven incremental value. Tested-failed means the specified gate failed, not proof the real-world mechanism is zero. Missing sport-inapplicable literal inputs explicitly use their sport analogue; no basketball technicals imputed into football.','']
 for sport in ['NBA','NHL','NFL','CFB']:
  z=[r for r in rows if r['sport']==sport];lines+=['## '+sport,f'{len(z)} rows; statuses {dict(Counter(r["status"] for r in z))}.','','| Input | Level | Status | File:line evidence | Data availability | Test result |','|---|---|---|---|---|---|']
  for r in z:
   vals=[r['input']+(' (G)' if r['origin']=='G intensity audit' else ' (owner)'),r['level'],r['status'],r['evidence'],r['data_availability'],r['test_result']];lines.append('| '+' | '.join(str(x).replace('|','/').replace('\n',' ') for x in vals)+' |')
  lines.append('')
 (OUT/'G_AUDIT.md').write_text('\n'.join(lines));print('G audit',len(rows),'rows; all four sports, no promotion')
if __name__=='__main__':main()
