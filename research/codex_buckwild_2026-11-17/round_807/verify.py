import base64, datetime as dt, gzip, hashlib, json, math
from pathlib import Path
h=Path(__file__).resolve().parent
c=json.loads((h/'cohort_pilot_2026-12-01.json').read_text())
rp=h/'receipt_pilot_2026-12-01.json.gz'
assert hashlib.sha256(rp.read_bytes()).hexdigest()==c['receipt_sha256']
r=json.loads(gzip.decompress(rp.read_bytes()))
for read in r['reads']:
 raw=base64.b64decode(read['body_b64'],validate=True)
 assert hashlib.sha256(raw).hexdigest()==read['sha256']
assert r['protocol_sha256']==hashlib.sha256((h/'PREREG.md').read_bytes()).hexdigest()
assert r['code_sha256']==hashlib.sha256((h/'capture.py').read_bytes()).hexdigest()
seen=set(); cutoff=dt.datetime.fromisoformat(r['reads'][-1]['end'])
for row in c['selected']:
 assert row['schedule_id'] not in seen; seen.add(row['schedule_id'])
 assert (dt.datetime.fromisoformat(row['start'])-cutoff).total_seconds()>=95*60
 assert .5<=row['max_winner_mid']<=.6
 a=row['lower']; b=row['upper']; gap=b['strike']-a['strike']
 assert 2<=gap<=15 and 0<a['bid']<=a['ask']<1 and 0<b['bid']<=b['ask']<1
 assert a['ask']-a['bid']<=.120000001 and b['ask']-b['bid']<=.120000001
 z=math.log(a['mid']/(1-a['mid']))-gap/10
 p0=1/(1+math.exp(-z));p1=1/(1+math.exp(-(z+.18)))
 assert abs(row['p0_yes']-p0)<1e-12 and abs(row['p1_yes']-p1)<1e-12
 assert abs(row['ask_yes']-b['ask'])<1e-12 and abs(row['ask_no']-(1-b['bid']))<1e-12
 assert row['yes_screen']==(p1-row['ask_yes']>=.05)
 assert row['no_screen']==(1-p1-row['ask_no']>=.05)
assert len(seen)==c['counts']['selected_games']
print(json.dumps({'checked':len(seen),'reads':len(r['reads']),'result':'PASS','limitations':'Does not independently reconstruct exhaustive selection, match schedule identities, authenticate venue quotes, depth, execution or rules.'},sort_keys=True))
