#!/usr/bin/env python3
"""Offline audit of already-frozen R139 pregame artifacts. Never reads settlement."""
import base64, collections, datetime as dt, gzip, hashlib, json, math, re, subprocess
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[4]
R139=HERE.parent/'round_139'
sha=lambda x:hashlib.sha256(x).hexdigest()
manifest=json.loads((R139/'manifests/discovery-401873096.json').read_text())
raw=(R139/manifest['receipt']).read_bytes()
checks={
 'receipt_hash':sha(raw)==manifest['receipt_sha256'],
 'prereg_hash':sha((R139/'PREREG.md').read_bytes())==manifest['prereg_sha256'],
 'capture_hash':sha((R139/'capture.py').read_bytes())==manifest['code_sha256'],
}
source=json.loads(gzip.decompress(raw))
events=[];all_reads=[]
for response in source['reads']:
 if 'body_b64' not in response:continue
 body=base64.b64decode(response['body_b64'],validate=True)
 all_reads.append(sha(body)==response['sha256'])
 if 'series_ticker=KXNFLREC' in response['url']:
  events.extend(json.loads(body)['events'])
checks['all_response_hashes']=all(all_reads)
matched=[e for e in events if e['event_ticker']==manifest['event_ticker']]
checks['one_raw_event']=len(matched)==1
listing=next(x for x in source['reads'] if 'series_ticker=KXNFLREC' in x['url'])
checks['listing_end_match']=listing['end']==manifest['listing_end']
start=dt.datetime.fromisoformat(manifest['game']['start'])
end=dt.datetime.fromisoformat(listing['end'])
checks['at_least_10min_before_game']=(start-end).total_seconds()>=600
markets=matched[0]['markets']
groups=collections.defaultdict(list)
for m in markets:
 mt=re.fullmatch(re.escape(manifest['event_ticker'])+r'-([A-Z0-9]+)-(\d+)',m.get('ticker',''))
 name=re.fullmatch(r'(.+?):\s*(\d+)\+',m.get('yes_sub_title') or '')
 if mt and name and mt[2]==name[2] and m.get('event_ticker') in (None,manifest['event_ticker']):
  groups[mt[1]].append((int(mt[2]),name[1],m))
expected={}; reject=collections.Counter()
for token,group in sorted(groups.items()):
 if len({v[1] for v in group})!=1 or len({v[0] for v in group})!=len(group):reject['identity']+=1;continue
 d={v[0]:v[2] for v in group};pairs=sorted(k for k in d if k+1 in d)
 if not pairs:reject['no_structural_pair']+=1;continue
 k=pairs[0]; first,second=d[k],d[k+1]
 try:
  for v in (first,second):
   bid=float(v['yes_bid_dollars']);ask=float(v['yes_ask_dollars'])
   if v['status'] not in ('open','active') or not 0<bid<=ask<1 or float(v['yes_bid_size_fp'])<1 or float(v['yes_ask_size_fp'])<1:raise ValueError
  norm=lambda v:re.sub(r'\brecords \d+\+ receptions\b','records N+ receptions',v)
  if not first['rules_primary'] or norm(first['rules_primary'])!=norm(second['rules_primary']) or not first['rules_secondary'] or first['rules_secondary']!=second['rules_secondary']:raise ValueError
  mid=(float(first['yes_bid_dollars'])+float(first['yes_ask_dollars']))/2
  if not .05<=mid<=.95:raise ValueError
  expected[token]=(k,first,second,mid)
 except (KeyError,ValueError,TypeError):reject['screen']+=1
checks['all_selected_tokens_match']=set(expected)=={r['player_token'] for r in manifest['rows']}
checks['rejection_counts_match']=dict(reject)==manifest['rejected']
rows=[]
for r in manifest['rows']:
 k,a,b,mid=expected[r['player_token']]
 ok=(r['k']==k and r['quotes'][0]['ticker']==a['ticker'] and r['quotes'][1]['ticker']==b['ticker'])
 for q,m in zip(r['quotes'],(a,b)):
  ok &= all(math.isclose(q[key],float(m[src]),abs_tol=1e-12) for key,src in [('yes_bid','yes_bid_dollars'),('yes_ask','yes_ask_dollars'),('bid_size','yes_bid_size_fp'),('ask_size','yes_ask_size_fp')])
 ok &= math.isclose(r['yes_p'],.8*mid,abs_tol=1e-12) and math.isclose(r['no_p'],1-.8*mid,abs_tol=1e-12)
 ok &= math.isclose(r['yes_ask'],float(b['yes_ask_dollars']),abs_tol=1e-12) and math.isclose(r['no_ask'],1-float(b['yes_bid_dollars']),abs_tol=1e-12)
 rows.append(bool(ok))
checks['every_row_reconstructed']=all(rows)
lineage={}
for path in ['research/codex_buckwild_2026-11-17/round_62/capture.py','research/codex_buckwild_2026-11-17/round_37/watch.py','research/codex_buckwild_2026-11-17/round_55/probe.py']:
 frozen=subprocess.check_output(['git','show','f4cfe713b:'+path],cwd=ROOT)
 current=(ROOT/path).read_bytes()
 lineage[path]={'same_as_capture_commit':frozen==current,'sha256':sha(current)}
checks['current_dependencies_match_commit']=all(v['same_as_capture_commit'] for v in lineage.values())
# Guard must refuse before post-guard imports and any use of receipts or settlement.
guards={}
for block in ('discovery','validation'):
 p=subprocess.run(['python3',str(R139/'grade.py'),block],capture_output=True,text=True,timeout=5)
 guards[block]={'exit':p.returncode,'message':p.stderr.strip()}
checks['both_grading_guards_block']=all(x['exit']!=0 and 'EMBARGO: no files or network read' in x['message'] for x in guards.values())
fee=lambda a:.07*a*(1-a)
scenarios={}
for side in ('yes','no'):
 ps=[r[side+'_p'] for r in manifest['rows']]; asks=[r[side+'_ask'] for r in manifest['rows']]
 scenarios[side]={'n':len(ps),'mean_scenario':sum(ps)/len(ps),'mean_ask':sum(asks)/len(asks),'above_ask_fee':sum(p>a+fee(a) for p,a in zip(ps,asks)),'above_ask_plus_cent_fee':sum(p>a+.01+fee(a+.01) for p,a in zip(ps,asks))}
output={'checks':checks,'response_bodies_verified':len(all_reads),'rows_reconstructed':len(rows),'scheduled_game':manifest['game']['start'],'listing_end':listing['end'],'seconds_before_kickoff':(start-end).total_seconds(),'dependency_lineage':lineage,'guard_results':guards,'scenario_arithmetic':scenarios,'limitations':'Offline identity and source reconstruction only. Commit-time file equality does not authenticate code bytes used at capture; listing time is not book update age; displayed depth is not execution; no settlement read.'}
out=HERE/'audit.json'
with out.open('x') as f:json.dump(output,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps({'checks':checks,'rows':len(rows),'scenario_arithmetic':scenarios},sort_keys=True))
if not all(checks.values()):raise SystemExit(1)
