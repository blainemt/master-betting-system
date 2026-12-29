
import json,csv,shutil,subprocess,math,collections
from pathlib import Path
F=Path('/workspace/master-betting/research/agent37_fleet')
O=F/'outputs/afl14_opening_lines_and_clv'
I=F/'jobs/afl14_inputs'

def finite(x):
 try:return x is not None and math.isfinite(float(x))
 except:return False
def pct(x):return '—' if not finite(x) else f'{100*float(x):+.1f}%'
def num(x,d=2):return '—' if not finite(x) else f'{float(x):+.{d}f}'
def bh(p):
 n=len(p);order=sorted(range(n),key=lambda i:p[i]);q=[1.]*n;prev=1.
 for rank in range(n-1,-1,-1):
  i=order[rank];prev=min(prev,p[i]*n/(rank+1));q[i]=prev
 return q
def dump(p,d):
 with open(p,'w') as f:json.dump(d,f,indent=1,default=str,allow_nan=False)
def cl(s):return str(s).replace('|',' / ')

R={}
for b in [O/'batch_main']+sorted(O.glob('batch_retry*')):
 if not (b/'summary.json').exists():continue
 successful={f"{j['index']:03d}":j for j in json.load(open(b/'summary.json'))['jobs'] if j['status']=='succeeded'}
 for p in sorted(b.glob('*/output/result.json')):
  if p.parent.parent.name not in successful:continue
  d=json.load(open(p));s=int(d['shard'])
  assert int(successful[p.parent.parent.name]['name'].split('_')[0])==s
  if s in R:continue
  R[s]=d
  dest=O/'shards'/f'{s:03d}';dest.mkdir(parents=True,exist_ok=True)
  for extra in p.parent.iterdir():
   if extra.is_file():shutil.copy2(extra,dest/extra.name)
assert set(range(36))<=set(R),sorted(set(range(36))-set(R))
rows=[r for s in sorted(R) for r in R[s]['ledger']]
keys=[(r['track'],r['family'],r['hypothesis']) for r in rows]
assert len(keys)==len(set(keys)),[k for k,v in collections.Counter(keys).items() if v>1][:10]
pp=[float(r['p_conservative']) if finite(r.get('p_conservative')) else 1. for r in rows]
q=bh(pp)
cp=[float(r['clv_p']) if finite(r.get('clv_p')) else 1. for r in rows]
cq=bh(cp)
prev=0
for p in sorted((F/'outputs').glob('afl*/multiple_testing_ledger.csv')):
 if p.parent==O:continue
 with open(p) as f:prev+=max(0,sum(1 for _ in f)-1)

for i,r in enumerate(rows):
 r['ledger_id']=f'AFL14-{i+1:05d}'
 r['bh_q']=q[i];r['bonferroni_p']=min(1.,pp[i]*len(rows))
 r['bonferroni_p_cumulative']=min(1.,pp[i]*(len(rows)+prev))
 r['clv_bh_q']=cq[i];r['clv_bonferroni_p']=min(1.,cp[i]*len(rows))
 why=[]
 if r.get('shadow') or r.get('sport')=='NCAAB':why.append('NCAAB shadow')
 if r.get('kind')!='strategy':why.append('diagnostic or baseline')
 if not r.get('forward'):why.append('not forward-only')
 if (r.get('games') or 0)<30:why.append('<30 forward games')
 if (r.get('dates') or 0)<5:why.append('<5 forward dates')
 if not finite(r.get('roi')) or r['roi']<=0:why.append('net ROI not positive')
 if not finite(r.get('t_game')) or r['t_game']<3:why.append('game t < 3')
 if not finite(r.get('t_date')) or r['t_date']<3:why.append('date t < 3')
 if r['bh_q']>.05:why.append('BH q > 0.05')
 if r['bonferroni_p']>.05:why.append('Bonferroni > 0.05')
 if not finite(r.get('ex_top')) or r['ex_top']<=0:why.append('not positive excluding top payout')
 for h in ['first_half_roi','second_half_roi','lodo_min']:
  if not finite(r.get(h)) or r[h]<=0:why.append(h+' not positive')
 r['promotion_failure_reason']='; '.join(why);r['promoted']=not why

cols=[]
for r in rows:
 for k in r:
  if k not in cols:cols.append(k)
with open(O/'multiple_testing_ledger.csv','w',newline='') as f:
 w=csv.DictWriter(f,fieldnames=cols);w.writeheader();w.writerows(rows)
with open(O/'multiple_testing_ledger.jsonl','w') as f:
 for r in rows:f.write(json.dumps(r,allow_nan=False)+'\n')

status=json.loads(subprocess.check_output(['python3',str(F/'agent37_runner.py'),'status'],text=True))
runs=[]
for p in sorted((F/'outputs').glob('afl14_staging_*/summary.json'))+sorted(O.glob('batch_*/summary.json')):
 d=json.load(open(p));js=d['jobs']
 runs.append(dict(name=p.parent.name,batch_id=d['batch_id'],shards=len(js),succeeded=sum(j['status']=='succeeded' for j in js),
  deleted=sum(bool(j.get('deleted')) for j in js),runtime_seconds=d.get('runtime_seconds'),
  cost_usd=sum(float(j.get('estimated_cost_usd') or 0) for j in js),cleanup_errors=d.get('cleanup_errors',[]),
  instance_ids=[j.get('instance_id') for j in js]))
# Include the cancelled second retry, which left no runner summary.
import sys
sys.path.insert(0,str(F))
from agent37_runner import shard_cost
cancelled_id='5606c20d85824b4fb79e47c550ec2cf0'
cancelled=json.load(open(Path.home()/'.local/state/agent37_fleet/ledger.json'))['batches'][cancelled_id]
cs=list(cancelled['shards'].values())
runs.append(dict(name='batch_retry2',batch_id=cancelled_id,shards=len(cs),succeeded=0,
 deleted=sum(bool(x.get('deleted')) for x in cs),runtime_seconds=cancelled['closed']-cancelled['created'],
 cost_usd=sum(shard_cost(x) for x in cs),cleanup_errors=[] if all(x.get('deleted') for x in cs) else ['cancelled retry not fully deleted'],
 instance_ids=[x.get('id') for x in cs],status='cancelled'))
ids={i for r in runs for i in r['instance_ids']}
main=next(r for r in runs if r['name']=='batch_main')
telemetry=dict(batch_id=main['batch_id'],final_succeeded=len(R),final_shards=36,runs=runs,
 total_cost_usd=sum(r['cost_usd'] for r in runs),cleanup_errors=[e for r in runs for e in (r['cleanup_errors'] or [])],
 afl14_sandboxes_remaining=[i['id'] for i in status['instances'] if i['id'] in ids],
 balance_usd=status['billing']['balance_usd'],auto_top_up_enabled=status['billing'].get('auto_top_up_enabled'))

dates=[];bad=0
for d in R.values():
 for fn,v in d['verification'].items():
  bad+=v['rows_ge_cutoff']
  if v['max_game_date']:dates.append(v['max_game_date'])
folds=[f for d in R.values() for f in d['folds']]
assert all(f['train_max']<f['test_min'] and f['game_overlap']==0 for f in folds)
meta=json.load(open(I/'inputs_meta.json'))
verification=dict(shards_verified=len(R),max_game_date=max(dates),rows_ge_2026_12_27=bad,final_holdout_rows=bad,
 walk_forward_folds=len(folds),fold_game_overlap=sum(f['game_overlap'] for f in folds),
 protected_databases_staged=meta['protected_databases_staged'])
assert verification['max_game_date']<='2026-12-26' and bad==0

promoted=[r for r in rows if r['promoted']]
def rank(r):
 a=r.get('t_game');b=r.get('t_date')
 return min(a,b) if finite(a) and finite(b) else -999
watch=sorted([r for r in rows if r['kind']=='strategy' and not r['shadow'] and not r['promoted'] and finite(r.get('roi')) and r['roi']>0 and r['games']>=30],key=rank,reverse=True)
dump(O/'candidates.json',dict(version='AFL-14',promoted=promoted,watchlist=watch[:30]))

L={(r['track'],r['family'],r['hypothesis']):r for r in rows}
def get(t,f,l):return L.get((t,f,f+'|'+l))
def line(label,r):
 if not r or not r.get('n'):return f'| {cl(label)} | 0 | — | — | — | — | — | — |'
 return (f"| {cl(label)} | {r['n']} | {pct(r['roi'])} | {num(r['t_game'])} / {num(r['t_date'])} | "
  f"{pct(r['ex_top'])} | {num(r['line_clv'])} | {num(r['clv_pp'])} ({num(r['clv_t_game'])} / {num(r['clv_t_date'])}) | {pct(r['close_ev'])} |")
H=['| Test | Bets | ROI | t game / date | ROI excl. top payout | Directional line CLV (pts) | De-vigged CLV (pp; t game / date) | EV at closing fair |',
 '|---|---:|---:|---:|---:|---:|---:|---:|']

odds=meta['odds_api']
md=['# AFL-14 — Opening lines and closing line value','','Research and paper trading only.','',
 f"- Main batch: {main['batch_id']}; successful shards: {len(R)}/36.",
 f"- Estimated Agent37 cost including staging and retries: USD {telemetry['total_cost_usd']:.4f}; remaining balance: USD {telemetry['balance_usd']:.4f}.",
 f"- Cleanup errors: {telemetry['cleanup_errors']}; AFL-14 sandboxes remaining: {telemetry['afl14_sandboxes_remaining']}.",
 f"- Odds API: {odds['credits_used']:,} credits used across {odds['requests']} requests; {odds['credits_remaining']:,} remaining.",
 f"- Maximum game date: {verification['max_game_date']}; rows on or after 2026-12-27: {bad}; protected databases staged: 0.",
 f"- Chronological folds: {len(folds)}; game overlap: 0.",
 f"- Logged tests: {len(rows)}; BH passes: {sum(r['bh_q']<=.05 for r in rows)}; Bonferroni passes: {sum(r['bonferroni_p']<=.05 for r in rows)}; **promoted: {len(promoted)}**.",
 '',
 '## Data and definitions','',
 f"Inventoried {meta['inventory']['existing_files']:,} existing safe files in the historical Odds API archive. Protected database files were not opened.",
 'For NFL, the primary opening line is the earliest two-sided snapshot within 192 hours and at least six hours before kickoff; unrestricted earliest snapshots are logged as sensitivity tests. For other sports, an opening line is the earliest observed two-sided snapshot at least six hours before the scheduled start. A closing line is the latest pregame snapshot within six hours of start. These are sampled early snapshots, not guaranteed first-ever market openings.',
 'All sportsbook bets use recorded two-sided prices and flat $1 stakes; pushes return the stake. Consensus prices are the actual quotes nearest the median at the modal line. Best-price tests select the highest model edge across books.',
 'Probability CLV compares de-vigged closing and opening fair probabilities at the same bet line. When lines differ, probabilities are translated with fixed sport-specific normal approximations. Positive directional line CLV means the market moved toward the selected side.',
 'NFL models use the AFL-13 no-observed-weather features and ridge penalty, trained only on earlier seasons. Test features use opening markets and team history available before the opening snapshot. No observed weather or actual starting-quarterback fields are used.',
 '',
 '| Sport | Matched odds events | Odds events | Opening games | Games with opening and closing |',
 '|---|---:|---:|---:|---:|']
for sp,c in meta['coverage'].items():
 md.append(f"| {sp} | {c.get('matched_events',0)} | {c.get('events',0)} | {c.get('opening_games',0)} | {c.get('paired_games',0)} |")
md+=['',f"NCAAF supplemental recorded DraftKings opening/closing data: {meta['coverage'].get('NCAAF',{}).get('supplemental_games',0)} games. These rows have no exact quote timestamps and are excluded from Track 4.",
 '', '## Track 1 — NFL opening totals and spreads','']
for per in ['2022-2026','2020-2026']:
 md += [f'### {per}'+(' — preregistered modern block' if per=='2022-2026' else ''),'']+H
 for mk in ['Total','Spread']:
  for mode in ['best','consensus','pinnacle','soft','sharp']:
   for th in [.02,.04,.06]:
    md.append(line(f'{mk} {mode} edge>{th:.2f}',get('T1',f'NFL|{mk}|{mode}',f'edge>{th:.2f}|{per}')))
  md.append(line(f'{mk} all model directions',get('T1',f'NFL|{mk}|direction',f'all_directions|{per}')))
 md.append('')
md+=['### NFL coverage by season','','| Season | Total games | Totals with close | Spread games | Spreads with close | Median opening lead (hours) |','|---|---:|---:|---:|---:|---:|']
ct={x['season']:x for x in R[0]['result']['coverage']};cs={x['season']:x for x in R[4]['result']['coverage']}
for y in range(2020,2027):
 a=ct.get(y,{});b=cs.get(y,{})
 lead=a.get('median_open_lead_hours')
 md.append(f"| {y} | {a.get('games',0)} | {a.get('with_close',0)} | {b.get('games',0)} | {b.get('with_close',0)} | {lead:.1f} |" if lead is not None else f'| {y} | 0 | 0 | 0 | 0 | — |')
md+=['','### NFL per-season results at edge > 0.02','']+H
for mk in ['Total','Spread']:
 for mode in ['best','consensus']:
  for y in range(2020,2027):
   md.append(line(f'{mk} {mode} {y}',get('T1',f'NFL|{mk}|{mode}',f'edge>0.02|{y}')))
md+=['','### NFL sensitivity — earliest observed snapshot, including lookahead lines','']+H
for r in rows:
 if r['track']=='T1' and 'earliest_lookahead' in r['family']:
  md.append(line(r['hypothesis'],r))
md+=['','### NFL probability accuracy','','Positive values mean the model has a lower Brier score than the market.','',
 '| Test | Games | Brier improvement | t game / date |','|---|---:|---:|---:|']
for r in rows:
 if r['track']=='T1' and r['kind']=='diagnostic':
  md.append(f"| {cl(r['hypothesis'])} | {r['games']} | {num(r['effect'],5)} | {num(r['t_game'])} / {num(r['t_date'])} |")

md+=['','## Track 2 — Multi-sport opening-line efficiency','']+H
for r in rows:
 if r['track']=='T2' and r['kind'] in ['strategy','diagnostic_untimestamped']:
  md.append(line(r['hypothesis'],r))
md+=['','MLB had no usable timestamped opening-and-closing archive. Its recorded multi-book prices are reported only as an untimestamped diagnostic and cannot establish opening-to-closing CLV. NCAAB is shadow-only.','',
 '## Track 3 — Cross-book opener dispersion','',
 'Sharp reference is Pinnacle when present, otherwise the median of Circa, Bookmaker, BetOnline, and lowvig. Soft books are compared at the exact same opening timestamp.','']
md+=['| Sport / market | Multi-book games | Games with sharp reference | Pinnacle games | Mean line range | Mean same-line fair range (pp) |','|---|---:|---:|---:|---:|---:|']
for s in range(22,28):
 for d in R[s]['result'].get('dispersion',[]):
  if d['reference']=='sharp':
   md.append(f"| {d['sport']} / {d['market']} | {d['multi_book_games']} | {d['sharp_games']} | {d['pinnacle_games']} | {num(d['mean_line_range'])} | {num(d['mean_same_line_fair_range_pp'])} |")
md+=['']+H
for r in rows:
 if r['track']=='T3' and ('|sharp_vs_soft|' in r['hypothesis']):
  md.append(line(r['hypothesis'],r))
md+=['','Pinnacle-only, Bovada-only, and individual soft-book results are included in the full ledger.','',
 '## Track 4 — Early Kalshi versus sportsbook openers','',
 'Each test requires sportsbook opening time ≤ Kalshi quote time < AFL-13 canonical tipoff. Edges are measured after the Kalshi taker fee of 0.07 × p × (1 − p). One bet is taken per game and market, at the first time the rule triggers.','']
md+=['| Sport | Reference | Joined quote rows | Games | Exact-line rows | Timing violations |','|---|---|---:|---:|---:|---:|']
for s in range(30,35):
 for d in R[s]['result'].get('coverage',[]):
  md.append(f"| {d['sport']} | {d['reference']} | {d['rows']} | {d['games']} | {d['exact_rows']} | {d['timing_violations']} |")
md+=['']+H
for r in rows:
 if r['track']=='T4' and r['kind']=='strategy' and ('|kalshi_vs_sharp|' in r['hypothesis']) and (r['sport']=='CORE5' or '|all_translated|' in r['hypothesis'] or '|exact_line|' in r['hypothesis']):
  if r['n'] or r['sport']=='CORE5':md.append(line(r['hypothesis'],r))

md+=['','## Promotion','',f"**{len(promoted)} candidate(s) cleared the full promotion bar.** No live changes were made. AFL-15 was not launched.",'']
for r in promoted:md.append('- '+cl(r['hypothesis'])+f": ROI {pct(r['roi'])}, {r['games']} games.")
if watch:
 md+=['','Highest-ranked positive but unpromoted strategies:','']+H
 for r in watch[:10]:md.append(line(r['track']+' '+r['hypothesis'],r))
 md.append('')

rec="AFL-15: freeze the pooled non-NCAAB sharp-versus-soft totals rule CORE5|Total|sharp_vs_soft|price>=0.03 for a single preregistered prospective paper test. First audit, using only data through 2026-12-26, whether the soft-book quotes were executable after a short delay and whether the CLV result persists on exact unchanged lines. Do not touch the final holdout."
md+=['## Recommendation for AFL-15','',rec,'']
(O/'summary.md').write_text('\n'.join(md)+'\n')
summary=dict(version='AFL-14',telemetry=telemetry,odds_api=odds,verification=verification,
 inventory=meta['inventory'],coverage=meta['coverage'],
 multiple_testing=dict(tests=len(rows),bh_passes=sum(r['bh_q']<=.05 for r in rows),bonferroni_passes=sum(r['bonferroni_p']<=.05 for r in rows),promoted=len(promoted),previous_logged_tests=prev),
 tracks={f'T{t}':{str(s):R[s]['result'] for s in range(36) if (1 if s<12 else 2 if s<22 else 3 if s<30 else 4)==t} for t in range(1,5)},
 promoted=[r['hypothesis'] for r in promoted],recommendation=rec)
dump(O/'summary.json',summary)
print(json.dumps(dict(telemetry={k:v for k,v in telemetry.items() if k!='runs'},verification=verification,multiple_testing=summary['multiple_testing']),indent=1))
