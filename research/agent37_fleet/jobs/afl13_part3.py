
def fnum(x):
 try:
  v=float(x)
  return v if np.isfinite(v) else None
 except:return None
def truth(x):return str(x).strip().lower() in ['true','1','yes']
def reg_batch(p):
 s=str(p)
 if 'afl3_priced_tail_and_piecewise_cal' in s:return 4
 m=re.search(r'afl(\d+)',s)
 return int(m.group(1)) if m else None

def registry_scan(b):
 import csv
 csv.field_size_limit(10_000_000)
 R=IN/'registry'
 files=[p for p in sorted(R.rglob('*')) if p.is_file() and reg_batch(p.relative_to(R))==b]
 runs={};summaries=[];candidates=[];ledgers=[];reports=[]
 for p in files:
  rel=str(p.relative_to(R))
  if p.suffix=='.json':
   d=json.load(open(p))
   if isinstance(d,dict) and 'batch_id' in d and isinstance(d.get('jobs'),list):
    js=d['jobs']
    runs[d['batch_id']]=dict(batch_id=d['batch_id'],path=rel,shards=len(js),
     succeeded=sum(j.get('status')=='succeeded' for j in js),deleted=sum(bool(j.get('deleted')) for j in js),
     cost_usd=sum(float(j.get('estimated_cost_usd') or 0) for j in js),cleanup_errors=d.get('cleanup_errors',[]))
   elif p.name in ['summary.json','afl1_first_batch_summary.json']:summaries.append((rel,d))
   elif p.name=='candidates.json':candidates.append((rel,d))
  elif p.name=='multiple_testing_ledger.csv':
   with open(p,newline='') as f:ledgers.append((rel,list(csv.DictReader(f))))
  elif p.suffix=='.md':reports.append((rel,p.read_text()))
 rows=[]
 def add(track,family,hyp,r,source):
  roi=fnum(r.get('level_effect'))
  if roi is None:roi=fnum(r.get('roi_net'))
  rows.append(dict(batch=b,track=str(track),family=str(family),hypothesis=str(hyp),
   effect=fnum(r.get('effect')),roi=roi,t_game=fnum(r.get('t_game')),t_date=fnum(r.get('t_date')),
   n=fnum(r.get('n',r.get('forward_n',r.get('n_forward_rows')))),
   games=fnum(r.get('games',r.get('forward_n_games',r.get('n_games')))),
   dates=fnum(r.get('dates',r.get('n_dates'))),promoted=truth(r.get('promoted',False)),
   shadow=truth(r.get('shadow',r.get('shadow_only',False))) or 'NCAAB' in str(family)+str(hyp),
   kind=str(r.get('kind',r.get('metric',''))),source=source))
 if ledgers:
  for rel,L in ledgers:
   for r in L:
    if b==3:
     fam='|'.join(str(r.get(k,'')) for k in ['sport','dataset','price_source','test_window'])
     add(r.get('track',''),fam,fam+'|'+str(r.get('version',''))+'|'+str(r.get('metric','')),r,rel)
    else:add(r.get('track',''),r.get('family',''),r.get('hypothesis',''),r,rel)
 elif b in [2,4] and candidates:
  rel,d=candidates[0]
  L=d if isinstance(d,list) else d.get('candidates',[])
  for r in L:
   if b==2:
    fam=str(r.get('sport',''))+'|'+str(r.get('segment',''))
    add(r.get('track',''),fam,fam+'|'+str(r.get('candidate','')),r,rel)
   else:
    c=str(r.get('candidate',''))
    add('candidates','|'.join(c.split('|')[:2]),c,r,rel)
 elif b==1 and summaries:
  rel,d=summaries[0]
  for r in d.get('strategy_cells',[]):
   z=dict(r);v=fnum(r.get('roi_net_pct'));z['level_effect']=v/100 if v is not None else None
   z['effect']=z['level_effect'];z['t_game']=r.get('t_cluster_pnl');z['games']=r.get('n_games')
   fam=str(r.get('sport'))+'|'+str(r.get('test_season'))
   add('strategy_cells',fam,fam+'|'+str(r.get('predictor'))+'|'+str(r.get('rule')),z,rel)
  for r in d.get('brier_vs_fair',[]):
   z=dict(r);z['effect']=r.get('brier_diff_vs_fair');z['t_game']=r.get('t_cluster_brier_diff');z['kind']='diagnostic'
   fam=str(r.get('sport'))+'|'+str(r.get('test_season'))
   add('brier_vs_fair',fam,fam+'|'+str(r.get('predictor'))+'|brier',z,rel)
 unique={}
 for r in rows:
  key=(r['track'],r['family'],re.sub(r'\|repeat shard \d+$','',r['hypothesis']))
  unique.setdefault(key,r)
 families=collections.defaultdict(list)
 for r in unique.values():families[(r['track'],r['family'])].append(r)
 famout=[]
 for (tr,fa),L in families.items():
  rois=[r['roi'] for r in L if r['roi'] is not None]
  substantial=[r for r in L if r['roi'] is not None and (r['games'] or 0)>=30]
  famout.append(dict(track=tr,family=fa,hypotheses=len(L),roi_tests=len(rois),
   negative_roi=sum(v<0 for v in rois),positive_roi=sum(v>0 for v in rois),
   median_roi=float(np.median(rois)) if rois else None,promoted=sum(r['promoted'] for r in L),
   worst=min(substantial,key=lambda r:r['roi']) if substantial else None,
   best=max(substantial,key=lambda r:r['roi']) if substantial else None))
 final=None
 for rel,d in summaries:
  if not isinstance(d,dict):continue
  if isinstance(d.get('batch'),dict) and 'shards' in d['batch']:final=int(d['batch']['shards'])
  elif b==1:final=int(d.get('batch',{}).get('jobs_total',0))
  elif b==2:final=int(d.get('shards',0))
  elif b==3:final=int(str(d.get('final_shards_ok','0/0')).split('/')[-1])
  elif b==4:final=int(d.get('n_ok',0))
 title=reports[0][1].splitlines()[0].lstrip('# ').strip() if reports else 'AFL-'+str(b)
 promoted=sum(r['promoted'] for r in unique.values())
 return dict(batch=b,title=title,files=[str(p.relative_to(R)) for p in files],runs=list(runs.values()),
  final_shards=final,launched_shards=sum(r['shards'] for r in runs.values()),
  cost_usd=sum(r['cost_usd'] for r in runs.values()),logged_hypotheses=len(rows),unique_hypotheses=len(unique),
  recorded_promoted_flags=promoted,promoted_after_review=0 if b in [1,2,3,4] else promoted,
  hypothesis_source='ledger' if ledgers else 'candidates' if b in [2,4] else 'summary excerpt',
  families=famout),list(unique.values())

DEAD=[
 ('D1','Generic calibration and model shrinkage',[1,2,3,4,10],'Repeated generic calibration and shrinkage did not produce a promotable betting edge.',[(2,'Promoted after caveats: 0'),(3,'No AFL-3 candidate is promoted')]),
 ('D2','Right-tail totals and alternate-line boosters',[2,4],'Right-tail and priced tail-total sweeps did not clear the promotion bar.',[(4,'0 non-shadow candidates promoted')]),
 ('D3','Long-ticket exposure caps and rollover staking',[6,7,8],'Exposure caps did not create a stable edge; the selected-ticket three-leg rollover failed on the full board.',[(8,'13.2%')]),
 ('D4','Blind high-probability Kalshi favorites and blind contrarian fades',[8,9,10],'Kalshi midpoints are well calibrated. Crossing the spread and paying fees removes the apparent edge.',[(8,'1.50'),(9,'15.5%')]),
 ('D5','Passive maker orders assuming no adverse selection',[10,11],'Hypothetical passive-bid profit disappeared under simulated market fills.',[(11,'2.66')]),
 ('D6','NFL passing and NHL spread pockets as structural mispricings',[10,11],'Multi-season NFL base rates and NHL sportsbook comparisons did not confirm these pockets.',[(11,'82.4%'),(11,'174/174')]),
 ('D7','Post-steam passive bidding conditioned on future quote availability',[11,12],'Profit was concentrated in a small subset selected by future quote availability.',[(12,'54.3%')]),
 ('D8','Dabble parlays using assumed standard payout tables',[11,12],'Recorded Dabble results were negative and too few payout adjustments were recorded.',[(11,'78.3%')])
]
def report_evidence(b,needle):
 R=IN/'registry'
 for p in sorted(R.rglob('*.md')):
  if reg_batch(p.relative_to(R))!=b:continue
  for i,l in enumerate(p.read_text().splitlines(),1):
   if needle.lower() in l.lower():
    return [dict(batch=b,path=str(p.relative_to(R)),line=i,text=l.strip()[:1000])]
 return []
def pct(x):return '—' if x is None else format(100*x,'+.1f')+'%'

def track4(s):
 assigned={30:[1,2],31:[3,4],32:[5,6],33:[7,8],34:[9,10],35:[11,12]}[s]
 if s!=35:return dict(batches=[registry_scan(b)[0] for b in assigned])
 batches=[];allrows=[]
 for b in range(1,13):
  d,rows=registry_scan(b);batches.append(d);allrows.extend(rows)
 return dict(batches=[d for d in batches if d['batch'] in assigned],master=build_master(batches,allrows))

def build_master(batches,allrows):
 cross=set(re.sub(r'\s+',' ',r['hypothesis'].strip().lower()) for r in allrows)
 dead=[]
 for ident,topic,bs,conclusion,needles in DEAD:
  ev=[]
  for b,n in needles:ev+=report_evidence(b,n)
  dead.append(dict(id=ident,topic=topic,batches=bs,conclusion=conclusion,evidence=ev,
   evidence_verified=len(ev)==len(needles),status='closed_for_existing_data'))
 family_dead=[]
 for b in batches:
  for f in b['families']:
   if f['roi_tests']>=3 and f['negative_roi']==f['roi_tests']:
    family_dead.append(dict(batch=b['batch'],track=f['track'],family=f['family'],tests=f['roi_tests'],median_roi=f['median_roi'],worst=f['worst']))
 watch=[]
 specs=[
 (9,'NBA spread model fade','Positive but noisy fades at real opposite asks.',['38.0%']),
 (10,'NFL passing YES 0.85–0.90','Earlier positive pocket; AFL-11 did not confirm a structural mispricing. Low-priority paper observation only.',['98.3%']),
 (12,'NFL multi-season totals','Positive but statistically insignificant in AFL-12; retested in AFL-13.',['15.9%']),
 (7,'Short cross-game combo execution','Short combos fill closer to posted prices; this is an execution observation, not a standalone edge.',['0.977'])]
 for b,name,desc,needles in specs:
  ev=[]
  for n in needles:ev+=report_evidence(b,n)
  watch.append(dict(batch=b,name=name,description=desc,evidence=ev,status='paper_only'))
 gaps=[
 dict(gap='Point-in-time paid analytics',needed='Daily archived PFF, Evolving-Hockey, Basketball Index, Cleaning the Glass, and KenPom snapshots with capture timestamps across multiple seasons. Dec 26 snapshots cannot be applied to historical games.'),
 dict(gap='Synchronized pregame market data',needed='Minute-level Kalshi order books and trades synchronized with sharp sportsbook quotes and one authoritative scheduled start, especially NFL and NCAAF.'),
 dict(gap='Historical opening and closing prices',needed='Multi-season opening and closing sportsbook lines with actual two-sided prices for all core sports, including MLB.'),
 dict(gap='Timestamped injuries and weather forecasts',needed='Injury, lineup, and weather-forecast publications timestamped before each decision.'),
 dict(gap='Maker queue and fill data',needed='Queue position, order duration, cancellations, and trade-through records.'),
 dict(gap='Dabble payout adjustments',needed='Displayed and settled Dabble multipliers for every leg and slip, including losing slips.')]
 totals=dict(batches=len(batches),final_shards=sum(b['final_shards'] or 0 for b in batches),
  launched_shards=sum(b['launched_shards'] for b in batches),cloud_runs=sum(len(b['runs']) for b in batches),
  spend_usd=sum(b['cost_usd'] for b in batches),logged_hypotheses=sum(b['logged_hypotheses'] for b in batches),
  unique_hypotheses_within_batch=sum(b['unique_hypotheses'] for b in batches),
  unique_hypothesis_names_across_batches=len(cross),promoted=sum(b['promoted_after_review'] for b in batches))
 notes=[
 'AFL-4 is stored in outputs/afl3_priced_tail_and_piecewise_cal; its summary identifies it as AFL-4.',
 'Spend includes main runs, retries, and recorded cloud staging, deduplicated by Agent37 batch ID.',
 'Final shards are completed logical shards; launched shards also count retries and staging.',
 'Hypotheses are deduplicated by track, family, and hypothesis within each batch. AFL-1 retains only a summary excerpt; AFL-2 and AFL-4 use candidate lists because no ledger CSV exists.',
 'The cross-batch count merges identical hypothesis strings only; differently named tests can still overlap.']
 master=dict(version='AFL-13',scope='AFL-1 through AFL-12',totals=totals,accounting_notes=notes,
  batches=[{k:v for k,v in b.items() if k!='families'} for b in batches],
  closed_dead_ends=dead,closed_negative_families=family_dead,paper_watchlists=watch,data_gaps=gaps)
 save('master_afl1_to_12_registry.json',master)
 L=['# Master registry — AFL-1 through AFL-12','','Research and paper trading only. Data cutoff: 2026-12-26.','',
 '- Batches: **'+str(totals['batches'])+'**',
 '- Shards: **'+str(totals['final_shards'])+'** completed logical shards; **'+str(totals['launched_shards'])+'** launched including retries and staging.',
 '- Estimated Agent37 spend: **$'+format(totals['spend_usd'],'.4f')+'**',
 '- Hypotheses: **'+format(totals['unique_hypotheses_within_batch'],',')+'** unique within batch; **'+format(len(cross),',')+'** distinct names across batches; '+format(totals['logged_hypotheses'],',')+' logged records.',
 '- Promoted after review: **'+str(totals['promoted'])+'**','',
 '| Batch | Study | Final shards | Launched shards | Cost USD | Unique hypotheses | Source |',
 '|---|---|---:|---:|---:|---:|---|']
 for b in batches:
  L.append('| '+' | '.join(map(str,['AFL-'+str(b['batch']),b['title'].replace('|','/'),b['final_shards'],b['launched_shards'],format(b['cost_usd'],'.5f'),b['unique_hypotheses'],b['hypothesis_source']]))+' |')
 L+=['','## Closed dead-end registry','','Do not repeat these studies on the same historical data. Reopen only with materially new point-in-time data.','']
 for d in dead:
  L+=['### '+d['id']+' — '+d['topic'],'','Batches: '+', '.join('AFL-'+str(b) for b in d['batches'])+'. '+d['conclusion'],'']
  for e in d['evidence']:L.append('- AFL-'+str(e['batch'])+' ('+e['path']+':'+str(e['line'])+'): '+e['text'])
  L.append('')
 L+=['### Additional families with only negative recorded ROI','',str(len(family_dead))+' families had at least three ROI tests, all negative. The complete list is in the JSON registry.','',
 '| Batch | Family | Tests | Median ROI |','|---|---|---:|---:|']
 for f in sorted(family_dead,key=lambda x:x['median_roi'])[:40]:
  L.append('| AFL-'+str(f['batch'])+' | '+f['family'].replace('|',' / ')+' | '+str(f['tests'])+' | '+pct(f['median_roi'])+' |')
 L+=['','## Surviving paper watchlists','']
 for w in watch:
  L.append('- **'+w['name']+' (AFL-'+str(w['batch'])+')** — '+w['description'])
  for e in w['evidence']:L.append('  - '+e['path']+':'+str(e['line'])+': '+e['text'])
 L+=['','## Exact unfilled data gaps','']
 for g in gaps:L.append('- **'+g['gap']+':** '+g['needed'])
 L+=['','## Accounting notes','']+['- '+x for x in notes]
 (OUT/'master_afl1_to_12_registry.md').write_text('\n'.join(L)+'\n')
 return dict(totals=totals,dead_ends=len(dead),negative_families=len(family_dead))

def main():
 global SHARD
 ap=argparse.ArgumentParser();ap.add_argument('--shard',type=int,default=None);a=ap.parse_args()
 SHARD=a.shard if a.shard is not None else int(os.environ.get('AGENT37_SHARD_INDEX','0'))
 start=time.time();OUT.mkdir(parents=True,exist_ok=True)
 v=verify_inputs()
 if 0<=SHARD<=8:res=track1(SHARD)
 elif 9<=SHARD<=17:res=track2(SHARD)
 elif 18<=SHARD<=29:res=track3(SHARD)
 elif 30<=SHARD<=35:res=track4(SHARD)
 else:raise ValueError(SHARD)
 keys=[(r['track'],r['family'],r['hypothesis']) for r in LEDGER]
 assert len(keys)==len(set(keys)),[k for k,c in collections.Counter(keys).items() if c>1][:10]
 save('result.json',dict(version='AFL-13',shard=SHARD,runtime_seconds=time.time()-start,verification=v,folds=FOLDS,results=res,ledger=LEDGER))
 print('finished shard',SHARD,'tests',len(LEDGER),'seconds',round(time.time()-start,1),flush=True)

if __name__=='__main__':main()
