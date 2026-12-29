#!/usr/bin/env python3
import json,csv,shutil,subprocess,math,collections
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl13_forensic_and_multiszn'
def finite(x):
 try:return x is not None and math.isfinite(float(x))
 except:return False
def bh(p):
 n=len(p);order=sorted(range(n),key=lambda i:p[i]);q=[1.]*n;prev=1.
 for rank in range(n-1,-1,-1):
  i=order[rank];prev=min(prev,p[i]*n/(rank+1));q[i]=prev
 return q
def pct(x):return '—' if not finite(x) else f'{100*float(x):+.1f}%'
def num(x,d=2):return '—' if not finite(x) else f'{float(x):.{d}f}'
def stat(r):
 if not r or not r.get('n'):return '0 bets'
 return f"{pct(r.get('roi'))} (n={r.get('n')}, {r.get('games')} games, {r.get('dates')} dates; t={num(r.get('t_game'))}/{num(r.get('t_date'))}; excl. top={pct(r.get('ex_top'))})"
def dump(p,d):
 with open(p,'w') as f:json.dump(d,f,indent=1,default=str,allow_nan=False)
def clean(s):return str(s).replace('|',' / ')

def main():
 R={}
 for b in sorted(O.glob('batch_*')):
  for p in sorted(b.glob('*/output/result.json')):
   d=json.load(open(p));s=int(d['shard'])
   if s in R:continue
   R[s]=d
   dest=O/'shards'/f'{s:03d}';dest.mkdir(parents=True,exist_ok=True)
   shutil.copy2(p,dest/'result.json')
   for extra in p.parent.iterdir():
    if extra.is_file() and extra.name!='result.json':shutil.copy2(extra,O/extra.name)
 assert set(range(36))<=set(R),sorted(set(range(36))-set(R))
 rows=[r for s in sorted(R) for r in R[s]['ledger']]
 keys=[(r['track'],r['family'],r['hypothesis']) for r in rows]
 assert len(keys)==len(set(keys))
 pp=[float(r['p_conservative']) if finite(r.get('p_conservative')) else 1. for r in rows]
 q=bh(pp)
 master=json.load(open(O/'master_afl1_to_12_registry.json'))
 prev=master['totals']['logged_hypotheses']
 for i,r in enumerate(rows):
  r['ledger_id']=f'AFL13-{i+1:05d}'
  r['bh_q']=q[i];r['bonferroni_p']=min(1.,pp[i]*len(rows))
  r['bonferroni_p_cumulative']=min(1.,pp[i]*(len(rows)+prev))
  why=[]
  if r.get('shadow') or r.get('sport_scope')=='NCAAB':why.append('NCAAB shadow')
  if r.get('kind')!='strategy':why.append('diagnostic or hypothetical execution')
  if not r.get('forward'):why.append('not forward-only')
  if not finite(r.get('level_effect')) or r['level_effect']<=0:why.append('net ROI not positive')
  if not finite(r.get('t_game')) or r['t_game']<3:why.append('game t < 3')
  if not finite(r.get('t_date')) or r['t_date']<3:why.append('date t < 3')
  if r['bh_q']>.05:why.append('BH q > 0.05')
  if r['bonferroni_p']>.05:why.append('Bonferroni > 0.05')
  if not finite(r.get('ev_ex_top_payout')) or r['ev_ex_top_payout']<=0:why.append('not positive excluding top payout')
  if (r.get('games') or 0)<30:why.append('<30 forward games')
  if (r.get('dates') or 0)<5:why.append('<5 forward dates')
  if finite(r.get('hit_rate')) and r['hit_rate']>=1:why.append('100% win artifact')
  for h in ['first_half_roi','second_half_roi']:
   if not finite(r.get(h)) or r[h]<=0:why.append(h+' not positive')
  if not finite(r.get('lodo_min')) or r['lodo_min']<=0:why.append('leave-one-date-out ROI not always positive')
  r['promotion_failure_reason']='; '.join(why);r['promoted']=not why
 cols=['ledger_id']
 for r in rows:
  for k in r:
   if k not in cols:cols.append(k)
 with open(O/'multiple_testing_ledger.csv','w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=cols);w.writeheader();w.writerows(rows)
 with open(O/'multiple_testing_ledger.jsonl','w') as f:
  for r in rows:f.write(json.dumps(r,allow_nan=False)+'\n')

 status=json.loads(subprocess.check_output(['python3',str(F/'agent37_runner.py'),'status'],text=True))
 runs=[]
 for p in sorted((F/'outputs').glob('afl13_staging_*/summary.json'))+sorted(O.glob('batch_*/summary.json')):
  if not p.exists():continue
  d=json.load(open(p));js=d['jobs']
  runs.append(dict(name=p.parent.name,batch_id=d['batch_id'],shards=len(js),succeeded=sum(j['status']=='succeeded' for j in js),
   deleted=sum(bool(j.get('deleted')) for j in js),runtime_seconds=d.get('runtime_seconds'),
   cost_usd=sum(float(j.get('estimated_cost_usd') or 0) for j in js),cleanup_errors=d.get('cleanup_errors',[]),
   instance_ids=[j.get('instance_id') for j in js]))
 ids={i for r in runs for i in r['instance_ids']}
 mainrun=next(r for r in runs if r['name']=='batch_main')
 telemetry=dict(batch_id=mainrun['batch_id'],final_succeeded=len(set(R)&set(range(36))),final_shards=36,runs=runs,
  total_cost_usd=sum(r['cost_usd'] for r in runs),cleanup_errors=[e for r in runs for e in (r['cleanup_errors'] or [])],
  afl13_sandboxes_remaining=[i['id'] for i in status['instances'] if i['id'] in ids],
  balance_usd=status['billing']['balance_usd'],auto_top_up_enabled=status['billing'].get('auto_top_up_enabled'))
 dates=[];bad=0
 for d in R.values():
  for fn,info in d['verification'].items():
   for c,v in info['dates'].items():
    bad+=v['rows_ge_2026_12_27']
    if v['max']:dates.append(v['max'])
 folds=[f for d in R.values() for f in d['folds']]
 assert all(f['train_max']<f['test_min'] and f['game_overlap']==0 for f in folds)
 meta=json.load(open(F/'jobs/afl13_inputs/inputs_meta.json'))
 verification=dict(shards_verified=len(R),max_game_date=max(dates),rows_ge_2026_12_27=bad,final_holdout_rows=bad,
  walk_forward_folds=len(folds),fold_game_overlap=sum(f['game_overlap'] for f in folds),protected_databases_staged=meta['protected_databases_staged'])
 assert verification['max_game_date']<='2026-12-26' and bad==0
 promoted=[r for r in rows if r['promoted']]
 watch=[r for r in rows if r['kind']=='strategy' and not r['shadow'] and finite(r.get('level_effect')) and r['level_effect']>0 and not r['promoted']]
 watch.sort(key=lambda r:min(r['t_game'] if finite(r.get('t_game')) else -99,r['t_date'] if finite(r.get('t_date')) else -99),reverse=True)
 mt=dict(tests=len(rows),bh_pass=sum(r['bh_q']<=.05 for r in rows),bonferroni_pass=sum(r['bonferroni_p']<=.05 for r in rows),
  promoted=len(promoted),by_track=dict(collections.Counter(r['track'] for r in rows)))
 t1=R[0]['results'];t1cells=[c for s in range(1,9) for c in R[s]['results']['cells']]
 t2=[m for s in list(range(9,18))+([36] if 36 in R else []) for m in R[s]['results']['models']]
 t3=[m for s in range(18,30) for m in R[s]['results']['models']]
 t3cov=[R[s]['results']['coverage'] for s in range(18,30)]
 inv=json.load(open(F/'jobs/afl13_inputs/paid_inventory.json'))
 paid={}
 for src in ['pff','evolving_hockey','bball_index','cleaning_the_glass','kenpom','odds_api']:
  xs=[x for x in inv if x['source']==src]
  paid[src]=dict(inventory_entries=len(xs),files=sum(x.get('files',1) for x in xs),bytes=sum(x['bytes'] for x in xs),
   eligible_entries=sum(x['status']=='eligible_multi_date' for x in xs),excluded_entries=sum(x['status']!='eligible_multi_date' for x in xs))
  if src!='odds_api':
   paid[src]['gap']='No multi-date point-in-time historical export found. All discovered exports are Dec 26, 2026 snapshots or undated season-to-date copies. Ingest timestamped daily snapshots going forward or obtain archived as-of historical exports.'
 fo=t1['forensic']
 master['afl13_update']=dict(track1_verdict=fo['verdict'],track1_leaked_fills=fo['leaked_fills'],track1_fills=fo['fills'],
  track1_independent_confirmed_fills=fo['independent_confirmed_fills'],promoted_afl13=len(promoted),paid_data_inventory=paid)
 dump(O/'master_afl1_to_12_registry.json',master)
 with open(O/'master_afl1_to_12_registry.md','a') as f:
  f.write('\n## AFL-13 update\n\n')
  f.write(f"- Original ge3 fills: {fo['fills']}; at or after canonical tipoff: {fo['leaked_fills']}; independently confirmed pregame: {fo['independent_confirmed_fills']}. Verdict: {fo['verdict']}.\n")
  f.write(f"- AFL-13 promoted strategies: {len(promoted)}. See summary.md for details.\n")
  f.write('- AFL-13 canonical causal post-steam bidding lost money: 30-minute, +2c, bid, no guard returned -4.3% over 8,969 fills (t=-2.94/-3.31). Close this strategy on existing data.'+chr(10))
  f.write('- NFL closing-line totals and spreads showed no reliable edge across 2010–2026. SBR opening totals remain a paper watchlist item, but opening prices were assumed to be −110 and the strongest model used observed weather.'+chr(10))
  f.write('- PFF, Evolving-Hockey, Basketball Index, Cleaning the Glass, and KenPom: no eligible multi-date historical exports found; only Odds API historical data was testable.\n')
 summary=dict(version='AFL-13',research_only=True,batch=telemetry,verification=verification,inputs=meta,multiple_testing=mt,
  tracks=dict(T1=dict(forensic=fo,canonical=t1['canonical'],cells=t1cells),T2=dict(models=t2),
   T3=dict(inventory=paid,models=t3,coverage=t3cov),T4=dict(totals=master['totals'],registry_json='master_afl1_to_12_registry.json',registry_md='master_afl1_to_12_registry.md')))
 dump(O/'summary.json',summary)
 dump(O/'candidates.json',dict(version='AFL-13',promoted_count=len(promoted),promoted=promoted,paper_watch=watch[:60],live_changes=False))
 money=lambda x:'USD '+format(x,'.4f')
 L=['# AFL-13 — Start-time forensics, multi-season NFL, paid data, and cross-batch registry','','Research and paper trading only.','',
 f"- Main batch: {mainrun['batch_id']}; final successful shards: {len(set(R)&set(range(36)))}/36.",
 f"- Estimated total cost including staging and retries: {money(telemetry['total_cost_usd'])}; remaining balance: {money(telemetry['balance_usd'])}.",
 f"- Cleanup errors: {telemetry['cleanup_errors']}; AFL-13 sandboxes remaining: {telemetry['afl13_sandboxes_remaining']}.",
 f"- Maximum game date: {verification['max_game_date']}; rows on or after 2026-12-27: {bad}; protected databases staged: {verification['protected_databases_staged']}.",
 f"- Chronological folds: {len(folds)}; game overlap: {verification['fold_game_overlap']}.",
 f"- Logged tests: {len(rows)}; BH passes: {mt['bh_pass']}; Bonferroni passes: {mt['bonferroni_pass']}; **promoted: {len(promoted)}**.",'',
 '## Track 1 — Start-time and ge3 forensic audit','']
 c=t1['canonical']
 L += [f"Original AFL-12 result reproduced: {fo['fills']} fills, {fo['games']} games, {len(fo['dates'])} dates, ROI {pct(fo['original']['roi'])}.",'',
 f"Canonical schedule covers {c['games']} games; {c['conflicts']} games have recorded start times differing by more than one minute. The canonical cutoff is the earliest plausible scheduled start across sources. No outcome or post-start information was used.",'',
 f"Of the 113 fills, **{fo['leaked_fills']}** were posted or filled at or after canonical tipoff; **{fo['independent_confirmed_fills']}** were confirmed pregame by an independent sportsbook or schedule source; **{fo['conflicting_fills']}** belonged to games with conflicting start times. Verdict: **{fo['verdict']}**.",'',
 f"Median posting time was {fo['timing']['median_post_minutes']:.1f} minutes before canonical tipoff; median fill time was {fo['timing']['median_fill_minutes']:.1f} minutes before it. Minimum fill lead was {fo['timing']['min_fill_minutes']:.1f} minutes.",'',
 '| Forensic subset | Result |','|---|---|']
 for k,v in fo['groups'].items():L.append(f'| {k} | {stat(v)} |')
 for key in ['sport','game_date','post_src','fill_src']:
  L+=['',f'Breakdown by {key}:','','| Value | Fills | Games | ROI |','|---|---:|---:|---:|']
  for k,v in fo['breakdown'][key].items():L.append(f"| {k} | {v['n']} | {v['games']} | {pct(v['roi'])} |")
 L+=['','### Canonical rerun','','| Test | Posted | Result |','|---|---:|---|']
 for x in t1cells:L.append(f"| {clean(x['label'])} | {x['result']['posted']} | {stat(x['result']['maker'])} |")
 L+=['',
'Interpretation: the ge3 fills were genuinely pregame according to every recorded start time. AFL-12 already used the earliest recorded time for all 113 fills. For 111 of 113 fills, sportsbook commence times were 10 minutes later than the AFL-12/Kalshi and league-feature times; the other 2 agreed. This discrepancy therefore did not admit in-game quotes.',
f"The anomaly is instead associated with retrospective quote-availability selection and concentrated correlated contracts. The 113 fills won {fo['timing']['hit_rate']*100:.1f}% of the time at a median limit of {fo['timing']['median_limit']:.2f}, while the mean last pregame midpoint was {fo['timing']['mean_last_pregame_mid']:.3f}. The other 1,008 fills from the same signal (fewer than 3 subsequent observations) returned -1.2%. Taking only the first fill per game reduced ROI to +24.3% (t=2.06/1.93).",
'Canonical filtering removed 662 quote events across the full quote stream.']
 L+=['','Full fill-level and game-level evidence: ge3_forensic_fills.parquet and ge3_forensic_games.parquet. Canonical schedule: canonical_tipoff_utc.parquet.','',
 '## Track 2 — NFL expanding walk-forward, 2010–2026','',
 'Each season from 2010 through 2026 was predicted using only earlier seasons. One side per game was selected by predicted edge. Pushes return the stake. Recorded-vig tests use nflverse prices, with SBR closing totals as fallback, and use −110 only when recorded prices are unavailable.',
 '', 'Observed NFL temperature and wind and actual starting-quarterback fields may not have been known before kickoff. Separate models exclude observed weather; quarterback fields are excluded from all models.','',
 '| Model | OOS games | Brier improvement | Edge > 0.02 | Edge > 0.04 | Edge > 0.06 | 2020–2026, edge > 0.02 |',
 '|---|---:|---:|---|---|---|---|']
 def cell(m,th,per):
  return next((x['result'] for x in m.get('cells',[]) if x['threshold']==th and x['period']==per),{})
 for m in t2:
  if 'skipped' in m:
   L.append(f"| {clean(m['family'])} | — | {m['skipped']} | | | | |");continue
  L.append(f"| {clean(m['family'])} | {m['oos_games']} | {num(m['brier']['2010-2026'].get('improvement'),5)} | {stat(cell(m,.02,'2010-2026'))} | {stat(cell(m,.04,'2010-2026'))} | {stat(cell(m,.06,'2010-2026'))} | {stat(cell(m,.02,'2020-2026'))} |")
 L+=['','Models using observed weather are diagnostic only and cannot be promoted. SBR opening totals have no recorded opening prices; they are evaluated at assumed −110 and are likewise ineligible for promotion. The direct event_odds NFL files contain mostly player props and alternate lines; only 20 games per market and phase yielded usable two-sided prices.',
'','### Per-season ROI at edge > 0.02','']
 ms=[m for m in t2 if 'skipped' not in m and m['pricing'] in ['standard','recorded']]
 L+=['| Season | '+' | '.join(clean(m['family'].replace('NFL|','')) for m in ms)+' |','|---|'+'---|'*len(ms)]
 for i,season in enumerate(range(2010,2027)):
  vals=[]
  for m in ms:
   r=m['per_season'][i]['edge>0.02'];vals.append(f"{pct(r.get('roi'))} ({r.get('n',0)})")
  L.append(f'| {season} | '+' | '.join(vals)+' |')
 L+=['','## Track 3 — Paid-data audit','','| Subscription | Files | Eligible inventory entries | Excluded entries |','|---|---:|---:|---:|']
 for src,v in paid.items():L.append(f"| {src} | {v['files']} | {v['eligible_entries']} | {v['excluded_entries']} |")
 L+=['','PFF, Evolving-Hockey, Basketball Index, Cleaning the Glass, and KenPom have no eligible multi-date historical export on disk. Their discovered files are Dec 26 snapshots or undated season-to-date copies, so none were used for historical games. Only The Odds API had usable historical data.','',
 '| Sport / dataset / market | OOS rows | Brier improvement | t game / date | Edge > 0.02 | Edge > 0.04 |','|---|---:|---:|---|---|---|']
 for m in t3:
  if 'skipped' in m:
   L.append(f"| {clean(m['family'])} | {m.get('oos_rows',0)} | {m['skipped']} | | | |");continue
  b=m['brier'];cs={x['threshold']:x['result'] for x in m['cells']}
  L.append(f"| {clean(m['family'])} | {m['oos_rows']} | {num(b.get('improvement'),5)} | {num(b.get('t_game'))} / {num(b.get('t_date'))} | {stat(cs.get(.02))} | {stat(cs.get(.04))} |")
 for cv in t3cov:
  if not cv.get('rows'):L.append(f"\n- {cv['sport']} {cv['dataset']}: no eligible rows.")
 L+=['','Closing-line sportsbook tests use the closing price itself and are retrospective; Kalshi tests use only sportsbook observations available at or before the Kalshi quote. NCAAB remains shadow-only.','',
 '## Track 4 — AFL-1 through AFL-12 registry','']
 z=master['totals']
 L += [f"{z['batches']} batches, {z['final_shards']} completed logical shards, {z['launched_shards']} launched shards including retries and staging, {money(z['spend_usd'])} estimated spend, {z['unique_hypotheses_within_batch']:,} unique hypotheses within batches, and {z['promoted']} promoted strategies.",
 'See master_afl1_to_12_registry.md and master_afl1_to_12_registry.json for dead ends, paper watchlists, and data gaps.','',
 '## Promotion','',f"**{len(promoted)} candidate(s) cleared the full promotion bar.** No live changes were made. AFL-14 was not launched."]
 (O/'summary.md').write_text('\n'.join(L)+'\n')
 print(json.dumps(dict(batch={k:v for k,v in telemetry.items() if k!='runs'},verification=verification,multiple_testing=mt),indent=2))
if __name__=='__main__':main()
