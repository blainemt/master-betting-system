#!/usr/bin/env python3
"""Offline custody verification only. Does not access settlement."""
import base64,datetime as dt,gzip,hashlib,json,math,re
from pathlib import Path
H=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
out=[]
for path in sorted((H/'manifests').glob('discovery-*.json')):
 x=json.loads(path.read_text()); raw=(H/x['receipt']).read_bytes(); checks={'receipt_hash':sha(raw)==x['receipt_sha256'],'prereg_hash':sha((H/'PREREG.md').read_bytes())==x['prereg_sha256'],'code_hash':sha((H/'capture.py').read_bytes())==x['code_sha256']}
 reads=json.loads(gzip.decompress(raw))['reads']; events=[]; endpoints=[]
 for r in reads:
  if 'body_b64' not in r:continue
  body=base64.b64decode(r['body_b64'],validate=True)
  if sha(body)!=r['sha256']:raise ValueError('raw body hash mismatch')
  if 'series_ticker=KXNFLREC' in r['url']:events+=json.loads(body)['events'];endpoints.append(r)
 ev=[e for e in events if e.get('event_ticker')==x['event_ticker']];checks['unique_event']=len(ev)==1
 if len(ev)!=1:raise ValueError('missing or duplicate event')
 event=ev[0]; by={m['ticker']:m for m in event['markets']}; rows=[]
 num=lambda z,k:float(z[k+'_dollars']) if z.get(k+'_dollars') is not None else float(z[k])/100
 norm=lambda s:re.sub(r'\brecords \d+\+ receptions\b','records N+ receptions',s)
 for row in x['rows']:
  token=row['player_token']; found=[]
  for m in event['markets']:
   t=re.fullmatch(re.escape(event['event_ticker'])+r'-'+re.escape(token)+r'-(\d+)',m.get('ticker','')); sub=re.fullmatch(r'(.+?):\s*(\d+)\+',m.get('yes_sub_title') or '')
   if t and sub and t[1]==sub[2] and m.get('event_ticker') in (None,event['event_ticker']):found.append((int(t[1]),sub[1]))
  ks=[z[0] for z in found]; elig=sorted(k for k in ks if k+1 in ks); q=row['quotes']; ms=[by[z['ticker']] for z in q]
  observed=[]
  for m in ms:observed.append((num(m,'yes_bid'),num(m,'yes_ask'),float(m.get('yes_bid_size_fp',m.get('yes_bid_size'))),float(m.get('yes_ask_size_fp',m.get('yes_ask_size')))))
  p=.8*(observed[0][0]+observed[0][1])/2
  tests={'lowest_pair':bool(elig) and row['k']==elig[0] and len(ks)==len(set(ks)) and len({v for _,v in found})==1,'values_from_receipt':all(all(abs(a-b)<1e-9 for a,b in zip(v,(z['yes_bid'],z['yes_ask'],z['bid_size'],z['ask_size']))) for v,z in zip(observed,q)),'eligible_quotes':all(0<b<=a<1 and min(bs,az)>=1 for b,a,bs,az in observed),'terms':bool(ms[0].get('rules_primary')) and bool(ms[0].get('rules_secondary')) and len({norm(m['rules_primary']) for m in ms})==1 and len({m['rules_secondary'] for m in ms})==1,'formula':abs(row['yes_p']-p)<1e-12 and abs(row['no_p']-(1-p))<1e-12 and abs(row['yes_ask']-observed[1][1])<1e-12 and abs(row['no_ask']-(1-observed[1][0]))<1e-12}
  rows.append({'target':q[-1]['ticker'],'checks':tests,'pass':all(tests.values())})
 checks['pregame']=bool(endpoints) and dt.datetime.fromisoformat(endpoints[-1]['end'])+dt.timedelta(minutes=10)<dt.datetime.fromisoformat(x['game']['start']);checks['rows']=all(r['pass'] for r in rows)
 out.append({'manifest':path.name,'checks':checks,'rows':rows,'pass':all(checks.values())})
result={'manifests':out,'passed':sum(x['pass'] for x in out),'limitation':'Offline field and arithmetic checks only; no source age, execution, schedule changes or settlement verified.'}
with (H/'verification.json').open('x') as f:json.dump(result,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps({'manifests':len(out),'passed':result['passed'],'rows':sum(len(x['rows']) for x in out),'row_passed':sum(sum(z['pass'] for z in x['rows']) for x in out)}))
