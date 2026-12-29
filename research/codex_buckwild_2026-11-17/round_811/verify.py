#!/usr/bin/env python3
"""Independently check arithmetic, chronology and receipt custody without outcomes."""
import base64,datetime as dt,gzip,hashlib,json,math
from pathlib import Path
H=Path(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
cohort=json.loads((H/'cohort_pilot_2026-12-01.json').read_text())
raw=(H/'receipt_pilot_2026-12-01.json.gz').read_bytes()
assert sha(raw)==cohort['receipt_sha256']
r=json.loads(gzip.decompress(raw)); assert not cohort['errors']
assert r['protocol_sha256']==sha((H/'PREREG.md').read_bytes())
assert r['code_sha256']==sha((H/'capture.py').read_bytes())
assert r['selector_sha256']==sha((H.parent/'round_223'/'selector.py').read_bytes())
assert r['ladder_sha256']==sha((H.parent/'round_789'/'capture_followup.py').read_bytes())
for x in r['reads']:
 assert x['status']==200 and sha(base64.b64decode(x['body_b64']))==x['sha256']
 assert dt.datetime.fromisoformat(x['start'])<=dt.datetime.fromisoformat(x['end'])
end=dt.datetime.fromisoformat(r['reads'][-1]['end']); ids=set(); yes=no=0; gaps=[]; sizes=0; times=0
for x in cohort['selected']:
 assert x['schedule_id'] not in ids;ids.add(x['schedule_id'])
 assert (dt.datetime.fromisoformat(x['start'])-end).total_seconds()>=95*60
 a,b,z=(x['lower'],x['target'],x['upper'])
 assert 2<=b['strike']-a['strike']<=15 and 2<=z['strike']-b['strike']<=15
 for q in (a,b,z):assert 0<q['bid']<=q['ask']<1 and q['ask']-q['bid']<=.120000001 and abs(q['mid']-(q['bid']+q['ask'])/2)<1e-12
 assert a['mid']>=z['mid']
 w=(b['strike']-a['strike'])/(z['strike']-a['strike'])
 p0=(1-w)*a['mid']+w*z['mid']; odds=(a['mid']/(1-a['mid']))**(1-w)*(z['mid']/(1-z['mid']))**w;p1=odds/(1+odds)
 assert .15<=p0<=.4 and abs(p0-x['p0_yes'])<1e-12 and abs(p1-x['p1_yes'])<1e-12
 qy=b['ask'];qn=1-b['bid'];assert abs(qy-x['ask_yes'])<1e-12 and abs(qn-x['ask_no'])<1e-12
 gy=p1-qy-.07*qy*(1-qy);gn=1-p1-qn-.07*qn*(1-qn)
 assert x['yes_screen']==(gy>=.05) and x['no_screen']==(gn>=.05)
 assert x['yes_screen_stress']==(gy-.01>=.05) and x['no_screen_stress']==(gn-.01>=.05)
 yes+=x['yes_screen'];no+=x['no_screen'];gaps.append((gy,gn));sizes+=b['yes_ask_size'] is not None;times+=b['quote_time'] is not None
assert len(ids)==cohort['counts']['selected_games'];assert yes==cohort['counts']['yes_screens'] and no==cohort['counts']['no_screens']
rows=cohort['selected'];n=len(rows)
out={'checks':'PASS','games':n,'request_start_utc':r['reads'][0]['start'],'request_end_utc':r['reads'][-1]['end'],'mean_p0':sum(x['p0_yes'] for x in rows)/n if n else None,'mean_p1':sum(x['p1_yes'] for x in rows)/n if n else None,'mean_yes_ask':sum(x['ask_yes'] for x in rows)/n if n else None,'mean_no_ask':sum(x['ask_no'] for x in rows)/n if n else None,'best_yes_after_fee_proxy':max((x[0] for x in gaps),default=None),'best_no_after_fee_proxy':max((x[1] for x in gaps),default=None),'target_yes_size_fields':sizes,'target_quote_time_fields':times,'limitations':'No independent exhaustive source-to-selection matching, native settlement rules, quote freshness, NO depth, fill or execution verification.'}
(H/'verification.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n')
print(json.dumps(out,sort_keys=True))
