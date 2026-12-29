#!/usr/bin/env python3
"""Offline receipt and coverage verification; no outcome or venue requests."""
import base64, collections, datetime as dt, gzip, hashlib, json, runpy, subprocess
from pathlib import Path
from zoneinfo import ZoneInfo
H=Path(__file__).resolve().parent
orig=H.parent/'round_139'
summary_file=next((H/'attempts').glob('*.summary.json'))
s=json.loads(summary_file.read_text())
raw=(H/s['receipt']).read_bytes()
assert hashlib.sha256(raw).hexdigest()==s['receipt_sha256']
r=json.loads(gzip.decompress(raw))['reads']
assert all(x.get('http_status')==200 and hashlib.sha256(base64.b64decode(x['body_b64'],validate=True)).hexdigest()==x['sha256'] for x in r)
assert all(x['start']<=x['end'] for x in r)
module=runpy.run_path(str(orig/'capture.py'),run_name='r139_offline')
w=module['w']; dec=module['c'].dec
start,end=dt.date(2026,12,3),dt.date(2026,12,28); pt=ZoneInfo('America/Los_Angeles')
games={}; rejects=collections.Counter()
for x in r[:-1]:
    good,bad=w.eligible_games(dec(x),'nfl',w.parse(x['end']))
    rejects.update(z['reason'] for z in bad)
    for g in good:
        if start<=w.parse(g['start']).astimezone(pt).date()<=end: games[g['event_id']]=g
listing=dec(r[-1]); assert isinstance(listing.get('events'),list) and not listing.get('cursor')
events=listing['events']; expected={x['game']['event_id']:x for x in s['games']}
assert set(games)==set(expected)
for gid,g in games.items():
    n=sum(w.match(e,g,'KXNFLREC') for e in events)
    assert n==expected[gid]['matches']
    assert expected[gid]['reason']==('previously_enrolled' if any((H.parent / name / 'manifests' / f'discovery-{gid}.json').exists() for name in ('round_139','round_141','round_142')) else ('unmatched' if n==0 else 'unexpected'))
original=orig/'manifests'/'discovery-401873096.json'
repo=H.parents[4]
# Resolve repository independently, not from mutable manifest contents.
repo=Path(subprocess.check_output(['git','rev-parse','--show-toplevel'],cwd=H,text=True).strip())
relative=original.relative_to(repo).as_posix()
tracked=subprocess.check_output(['git','show',f'308382bd1:{relative}'],cwd=repo)
assert original.read_bytes()==tracked
out={'receipt_sha256':s['receipt_sha256'],'response_count':len(r),'all_response_hashes_and_http_ok':True,'schedule_games_reconstructed':len(games),'match_counts_reconstructed':True,'listing_event_count':len(events),'schedule_reject_reasons_all_requested_dates':dict(rejects),'reason_counts':dict(collections.Counter(x['reason'] for x in s['games'])),'original_manifest_matches_capture_commit':True,'new_manifests':len(list((H/'manifests').glob('*.json'))),'listing_complete_utc':r[-1]['end'],'limitation':'Same frozen matcher and schedule parser; no independent schedule, venue book freshness, fills or settlement verification.'}
with (H/'verification.json').open('x') as f: json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps(out,sort_keys=True))
