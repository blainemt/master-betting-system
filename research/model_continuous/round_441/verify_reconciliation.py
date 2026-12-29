import csv, hashlib, json
from pathlib import Path
r=Path('research/model_continuous/round_441'); result=json.loads((r/'reconciliation.json').read_text()); base=Path('research/model_continuous')
rows=list(csv.DictReader((base/'freeze_2026-12-02/freeze.csv').open())); included=[x for x in rows if x['status']=='INCLUDED']; priced=[x['game_id'] for x in included if x['ask']]
assert len(included)==result['included']==71 and len(priced)==len(set(priced))==result['priced']==54
scored=set(result['prior_scored_ids']); rejected=set(result['prior_rejected_ids']);assert len(scored)==20 and len(rejected)==34 and not scored & rejected and scored|rejected==set(priced) and not result['remaining_priced_ids']
paths=[base/'round_426/verified_delta.json',base/'round_431/verified_delta.json',base/'round_433/verified_delta.json',Path('research/codex_buckwild_2026-11-17/round_1290/verified_delta.json'),Path('research/codex_buckwild_2026-11-17/round_1293/verified_delta.json')]
name_ids=[]
for p in paths:
 for x in json.loads(p.read_text())['independent_rejections']:
  assert x['reason']=='forecast_freeze_team_name_mismatch';name_ids.append(x['game_id'])
assert len(name_ids)==len(set(name_ids))==12 and set(name_ids)<=rejected
out={'verified':True,'included':len(included),'priced':len(priced),'scored':len(scored),'rejected':len(rejected),'name_mismatch_rejections':len(name_ids),'name_mismatch_ids':sorted(name_ids),'remaining_priced':len(set(priced)-scored-rejected),'evidence_sha256':{str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}}
(r/'verification.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
