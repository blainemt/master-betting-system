#!/usr/bin/env python3
"""Offline receipt and selected-row consistency check; never fetch outcomes."""
import base64,datetime as dt,gzip,hashlib,json,math,re,subprocess
from pathlib import Path
H=Path(__file__).resolve().parent
x=json.loads((H/'summary.json').read_text());raw=(H/'receipt.json.gz').read_bytes();assert hashlib.sha256(raw).hexdigest()==x['receipt_sha256']
reads=json.loads(gzip.decompress(raw))['reads']; events=[];listreads=[]
for r in reads:
 if 'body_b64' not in r:continue
 body=base64.b64decode(r['body_b64']);assert hashlib.sha256(body).hexdigest()==r['sha256']
 if 'series_ticker=KXNFLREC' in r['url']:events.extend(json.loads(body)['events']);listreads.append(r)
assert listreads
commit=dt.datetime.fromisoformat(subprocess.check_output(['git','log','-1','--format=%cI','--',str(H/'PREREG.md')],text=True).strip());assert all(dt.datetime.fromisoformat(r['start'])>commit for r in listreads)
market={m['ticker']:m for e in events for m in e['markets']}; rows=[]
for row in x['candidates']:
 qs=row['quotes']; m=[market[q['ticker']] for q in qs]; e=next(z for z in events if z['event_ticker']==m[0]['event_ticker']); token=row['player_token'];pattern=re.compile(re.escape(e['event_ticker'])+r'-'+re.escape(token)+r'-(\d+)')
 thresholds=[]
 for z in e['markets']:
  mt=pattern.fullmatch(z.get('ticker',''));sub=re.fullmatch(r'(.+?):\s*(\d+)\+',z.get('yes_sub_title') or '')
  if mt and sub and mt[1]==sub[2] and z.get('event_ticker') in (None,e['event_ticker']):thresholds.append(int(mt[1]))
 k=row['k']; eligible=sorted(t for t in set(thresholds) if t-1 in thresholds and t+1 in thresholds)
 norm=lambda a:re.sub(r'\brecords \d+\+ receptions\b','records N+ receptions',a)
 lo=(qs[0]['yes_bid']+qs[0]['yes_ask'])/2;hi=(qs[2]['yes_bid']+qs[2]['yes_ask'])/2; p=1/(1+math.exp(-(math.log(lo/(1-lo))+math.log(hi/(1-hi)))/2))
 checks={'lowest_structural_center':bool(eligible) and k==eligible[0] and len(thresholds)==len(set(thresholds)), 'three_matching_rules':bool(m[0].get('rules_primary')) and len({norm(z.get('rules_primary','')) for z in m})==1 and bool(m[0].get('rules_secondary')) and len({z.get('rules_secondary','') for z in m})==1,'start_after_receipt':dt.datetime.fromisoformat(listreads[-1]['end'])+dt.timedelta(minutes=10)<dt.datetime.fromisoformat(row['start']),'formula_and_asks':abs(p-row['yes_p'])<1e-12 and abs(1-p-row['no_p'])<1e-12 and row['yes_ask']==qs[1]['yes_ask'] and abs(row['no_ask']-(1-qs[1]['yes_bid']))<1e-12,'sizes':all(q['bid_size']>=1 and q['ask_size']>=1 for q in qs)}
 rows.append({'target':qs[1]['ticker'],'checks':checks,'pass':all(checks.values())})
out={'receipt_sha256':x['receipt_sha256'],'prereg_commit_time':commit.isoformat(),'rows':rows,'passed':sum(v['pass'] for v in rows),'games':len({z['game'] for z in x['candidates']}),'limits':'Arithmetic and same-response rule checks only; source freshness, real execution and final binary settlement are unverified.'}
(H/'verification.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n');print(json.dumps({'rows':len(rows),'passed':out['passed'],'games':out['games']}))
