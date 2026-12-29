from pathlib import Path
p=Path(__file__).resolve().parent
s=(p/'study.py').read_text()
s=s.replace("pr=P/'PREREG.md'; rel=pr.relative_to(ROOT).as_posix(); commit='6c525e86e'", "pr=P/'PREREG_2.md'; rel=pr.relative_to(ROOT).as_posix(); commit='11b838c99'")
s=s.replace("(P/'results.json')", "(P/'results_b.json')")
s=s.replace("236<=v['minutes']<=244 else 1 if 261<=v['minutes']<=269", "230<=v['minutes']<=244 else 1 if 255<=v['minutes']<=269")
s=s.replace("out={'prereg_commit':commit", "out={'period_audit':{},'prereg_commit':commit")
needle=" bydate=defaultdict(list); history=defaultdict(list)"
insert=""" ref=pd.read_parquet(ROOT/'research/quirky_edges/data/nba_games_pbp.parquet',columns=['game_id','season','max_period'],filters=[('season','==',int(season[:4]))])
 ref['gid']=ref.game_id.astype(str).str.zfill(10); ref=ref.loc[ref.gid.str.fullmatch(r'002\\d{7}')].copy()
 if ref.gid.duplicated().any():out['stop']='duplicate period-reference IDs';save();raise SystemExit(out['stop'])
 ref['max_period']=pd.to_numeric(ref.max_period,errors='coerce'); lookup=dict(zip(ref.gid,ref.max_period))
 audit=Counter(reference_games=len(ref),source_valid_games=len(games))
 for game in games:
  period=lookup.get(game['gid']); flag=game['ot']
  if period is None or pd.isna(period):audit['unmatched_or_missing']+=1;continue
  audit['matched']+=1
  if period not in (4,5):audit['other_periods']+=1;continue
  audit['denominator']+=1
  if flag is None:audit['unclassified']+=1;continue
  audit['classified']+=1
  if period==5 and flag==1:audit['tp']+=1
  elif period==5:audit['fn']+=1
  elif flag==1:audit['fp']+=1
  else:audit['tn']+=1
 for k in ('tp','fn','fp','tn','classified','unclassified','unmatched_or_missing','other_periods'):audit[k]+=0
 audit['coverage']=audit['classified']/audit['denominator'] if audit['denominator'] else 0
 audit['sensitivity']=audit['tp']/(audit['tp']+audit['fn']) if audit['tp']+audit['fn'] else 0
 audit['specificity']=audit['tn']/(audit['tn']+audit['fp']) if audit['tn']+audit['fp'] else 0
 audit['pass']=bool(audit['matched']>=1100 and audit['coverage']>=.95 and audit['sensitivity']>=.95 and audit['specificity']>=.95)
 out['period_audit'][season]=dict(audit)
"""+needle
assert needle in s;s=s.replace(needle,insert)
needle="x=pd.DataFrame(rows);out['feature_rows']=len(x)"
s=s.replace(needle,"""if not all(v['pass'] for v in out['period_audit'].values()):
 out['stop']='period-reference gate failed before model fitting';save();print(json.dumps(out,indent=2));raise SystemExit(0)
"""+needle)
s=s.replace("f'predictions_{name}.csv.gz'", "f'predictions_b_{name}.csv.gz'")
(p/'study_b.py').write_text(s)
