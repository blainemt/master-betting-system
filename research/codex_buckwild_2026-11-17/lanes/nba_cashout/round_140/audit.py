#!/usr/bin/env python3
import base64,datetime as dt,gzip,hashlib,json
from pathlib import Path
R=Path(__file__).resolve().parent
m=json.loads((R/'roster.json').read_text()); d=json.load(gzip.open(R/'capture_baseline.json.gz','rt')); s=json.loads((R/'baseline_summary.json').read_text())
assert len(m['roster'])==28 and len(d['frames'])==28
assert hashlib.sha256((R/'roster.json').read_bytes()).hexdigest()==d['roster_sha256']
assert hashlib.sha256((R/m['source']).resolve().read_bytes()).hexdigest()==m['source_sha256']
assert len({x['ticker'] for x in m['roster']})==28
n=0; empty_yes=0; empty_both=0; maxskew=0
for f,c in zip(d['frames'],m['roster']):
    assert f['ticker']==c['ticker']; assert len({l['game'] for l in c['legs']})>=2
    assert [r['ticker'] for r in f['reads']]==[c['ticker']]+[l['ticker'] for l in c['legs']]
    t=[]
    for r in f['reads']:
        assert r['http_status']==200 and r['endpoint']=='/orderbook'; raw=base64.b64decode(r['body_base64']); assert hashlib.sha256(raw).hexdigest()==r['sha256']; json.loads(raw)
        t += [dt.datetime.fromisoformat(r[k]) for k in ('start','end')]; n+=1
    skew=(max(t)-min(t)).total_seconds(); assert abs(skew-f['skew_s'])<1e-6 and skew<=10 and max(t)<dt.datetime(2026,12,2,0,tzinfo=dt.timezone.utc); maxskew=max(maxskew,skew)
    ob=json.loads(base64.b64decode(f['reads'][0]['body_base64']))['orderbook_fp']
    empty_yes+=not ob['yes_dollars']; empty_both+=not ob['yes_dollars'] and not ob['no_dollars']
assert n==160 and empty_yes==28 and empty_both==26
assert s['eligible_count']==0 and s['with_sized_combo_bid']==0 and s['requests']==n
for file in ('roster.py','observe.py','score_baseline.py','audit.py'):compile((R/file).read_bytes(),str(R/file),'exec')
print(json.dumps({'audit':'PASS','frames':len(d['frames']),'responses_verified':n,'empty_yes':empty_yes,'empty_both':empty_both,'max_skew_s':maxskew,'scope':'local integrity and timings only'}))
