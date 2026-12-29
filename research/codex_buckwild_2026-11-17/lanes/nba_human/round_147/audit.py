#!/usr/bin/env python3
"""R137 pregame receipt audit only; no network or target outcome sources."""
import collections, datetime as dt, gzip, hashlib, json, math, re
from pathlib import Path
P=Path(__file__).resolve().parent
D=P.parent/'round_137'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def when(s): return dt.datetime.fromisoformat(s.replace('Z','+00:00'))
def norm(s): return {'GS':'GSW','NY':'NYK','NO':'NOP','SA':'SAS','UTAH':'UTA','PHO':'PHX','WSH':'WAS'}.get(s,s)
def run():
 meta_path=D/'2026-12-01.metadata.json.gz'; book_path=D/'2026-12-01.books.json.gz'; screen_path=D/'2026-12-01.screen.json'
 meta=json.load(gzip.open(meta_path,'rt')); books=json.load(gzip.open(book_path,'rt')); screen=json.loads(screen_path.read_bytes())
 schedules=meta['receipts'][0]['body']['events']; events={}
 for receipt in meta['receipts'][1:]:
  for event in receipt['body']['events']: events.setdefault(event['event_ticker'],[]).append(event)
 output=[]
 for row in screen['pairs']:
  checks={}; notes={}; matches=[e for e in schedules if str(e['id'])==row['game_id']]; evs=events.get(row['event'],[])
  checks['unique_schedule_and_event']=len(matches)==1 and len(evs)==1
  if not checks['unique_schedule_and_event']:
   output.append({'family':row['family'],'game':row['game_id'],'easy':row['easy_yes'],'hard':row['hard_no'],'checks':checks}); continue
  event=evs[0]; game=matches[0]; teams=[c['team'] for c in game['competitions'][0]['competitors']]; abbrevs=[norm(t['abbreviation']) for t in teams]
  sub=re.fullmatch(r'([A-Z]+) vs ([A-Z]+) \(Dec 1\)',event.get('sub_title',''))
  eq=[e for e in schedules if {norm(c['team']['abbreviation']) for c in e['competitions'][0]['competitors']}==set(abbrevs)]
  checks['schedule_identity_start_pregame']=len(teams)==2 and len(set(abbrevs))==2 and len(eq)==1 and bool(sub) and set(map(norm,sub.groups()))==set(abbrevs) and when(game['date'])==when(row['start']) and game['status']['type']['state']=='pre'
  markets=[]
  for tick in (row['easy_yes'],row['hard_no']):
   found=[m for m in event['markets'] if m['ticker']==tick]
   if len(found)==1: markets.append(found[0])
  checks['unique_markets_event_family']=len(markets)==2 and event.get('series_ticker')==row['family'] and all(m.get('event_ticker')==row['event'] and m['ticker'].startswith(row['event']+'-') for m in markets)
  if len(markets)!=2:
   output.append({'family':row['family'],'game':row['game_id'],'easy':row['easy_yes'],'hard':row['hard_no'],'checks':checks});continue
  low,high=markets; vals=[m.get('floor_strike') for m in markets]
  checks['ordered_half_strikes']=(all(isinstance(z,(float,int)) and math.isfinite(z) and abs(z-math.floor(z)-.5)<1e-9 for z in vals) and vals[0]<vals[1] and all(m.get('strike_type')=='greater' and m.get('cap_strike') is None for m in markets))
  actors=[]; exact=[]; normalized=[]; counts=[]
  for m,z in zip(markets,vals):
   fam=row['family']; sub=m.get('yes_sub_title',''); title=m.get('title',''); primary=m.get('rules_primary','')
   if fam=='KXNBASPREAD':
    match=re.fullmatch(r'(.+?) wins by over (-?\d+(?:\.\d+)?) points',sub)
    actor=match.group(1) if match else None; threshold=match.group(2) if match else None
    ok=bool(match) and float(threshold)==z and title==sub and primary.startswith(f'If {actor} wins by more than {threshold} points in the ')
    token=threshold
   elif fam=='KXNBATOTAL':
    match=re.fullmatch(r'Over (-?\d+(?:\.\d+)?) points',sub); actor='total'; threshold=match.group(1) if match else None
    ok=bool(match) and float(threshold)==z and title==f'Full Game: Over {threshold} points scored' and primary.startswith(f'If over {threshold} total points are scored in the ')
    token=threshold
   else:
    match=re.fullmatch(r'(.+?): (\d+)\+',sub); actor=match.group(1) if match else None; threshold=match.group(2) if match else None
    ok=bool(match) and float(threshold)-.5==z and title==f'{actor}: {threshold}+ points' and m['ticker'].endswith('-'+threshold) and primary.startswith(f'If {actor} records {threshold}+ points in the ')
    token=(threshold+'+') if threshold else None
   actors.append(actor); exact.append(ok)
   n=primary.count(token) if token else 0; counts.append(n)
   normalized.append(primary.replace(token,'<THRESHOLD>',1) if n==1 else None)
  checks['actor_same_and_title_strike_rule_consistent']=all(exact) and actors[0] is not None and actors[0]==actors[1]
  if row['family']=='KXNBAPTS':
   checks['same_player_ticker_stem']=low['ticker'].rsplit('-',1)[0]==high['ticker'].rsplit('-',1)[0]
   checks['actor_in_schedule_team']=None
  elif row['family']=='KXNBASPREAD':
   actor=actors[0]; actor_matches=[t['id'] for t in teams if actor in {t.get('location'),t.get('displayName'),t.get('shortDisplayName'),t.get('name')}]
   checks['actor_in_schedule_team']=len(actor_matches)==1; checks['same_player_ticker_stem']=None
   if len(actor_matches)!=1: notes['actor_match']={'actor':actor,'team_names':[{k:t.get(k) for k in ('id','location','displayName','name','shortDisplayName')} for t in teams]}
  else:checks['actor_in_schedule_team']=None;checks['same_player_ticker_stem']=None
  checks['primary_equal_after_exact_threshold_only']=all(x is not None for x in normalized) and normalized[0]==normalized[1]
  checks['secondary_exact_equal']=low.get('rules_secondary') is not None and low.get('rules_secondary')==high.get('rules_secondary')
  if not checks['primary_equal_after_exact_threshold_only']:notes['primary_texts']=[m.get('rules_primary') for m in markets];notes['threshold_occurrences']=counts
  if not checks['secondary_exact_equal']:notes['secondary_texts']=[m.get('rules_secondary') for m in markets]
  reads=[r for r in books['reads'] if r.get('sha256')==row['read_sha256'] and r.get('start_utc')==row['read_start'] and r.get('end_utc')==row['read_end']]
  checks['unique_book_receipt']=len(reads)==1
  if len(reads)==1:
   r=reads[0]; ticks=[x.get('ticker') for x in r['body'].get('orderbooks',[])]; sec=(r['end_mono_ns']-r['start_mono_ns'])/1e9
   checks['batch_contains_both_unique_tickers']=ticks.count(row['easy_yes'])==1 and ticks.count(row['hard_no'])==1
   checks['timing_request_and_pretip']=r.get('status')==200 and 0<=sec<=5 and abs((when(r['end_utc'])-when(r['start_utc'])).total_seconds()-sec)<=2 and (when(row['start'])-when(r['end_utc'])).total_seconds()>=3600
  else: checks['batch_contains_both_unique_tickers']=None;checks['timing_request_and_pretip']=None
  output.append({'family':row['family'],'game':row['game_id'],'easy':row['easy_yes'],'hard':row['hard_no'],'checks':checks,'notes':notes})
 grouped={}
 for fam in sorted({r['family'] for r in output}):
  rows=[r for r in output if r['family']==fam]; keys=sorted({k for r in rows for k in r['checks']})
  grouped[fam]={'rows':len(rows),'games':len({r['game'] for r in rows}),'checks':{k:dict(collections.Counter('pass' if r['checks'].get(k) is True else 'fail' if r['checks'].get(k) is False else 'unknown' for r in rows)) for k in keys}}
 result={'source_sha256':{'metadata':sha(meta_path),'books':sha(book_path),'screen':sha(screen_path)},'source_links':{'books_to_metadata':books['meta_sha256']==sha(meta_path),'screen_to_books':screen['receipt_sha256']==sha(book_path),'books_to_screen_code':books['screen_sha256']==sha(D/'screen.py')},'scope':'Archived pregame parsed data only; no outcome sources or network.', 'by_family':grouped,'rows':output}
 (P/'audit_results.json').write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
 print(json.dumps({k:v for k,v in result.items() if k!='rows'},indent=2))
if __name__=='__main__':run()
