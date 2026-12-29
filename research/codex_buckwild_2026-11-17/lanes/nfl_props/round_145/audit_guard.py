#!/usr/bin/env python3
"""Run adversarial unit checks and re-evaluate R144's schedule-only rows."""
import copy
import hashlib
import json
from pathlib import Path
from timing_guard import evaluate

HERE = Path(__file__).resolve().parent
source = HERE.parent / 'round_144/schedule_comparison_v2.json'
d = json.loads(source.read_text())
base = {'expected': {'event_id':'123', 'away':'CAR', 'home':'PIT'},
        'espn': {'event_id':'123','away':'CAR','home':'PIT','time_valid':True,'observed_at':'2026-12-01T12:29:00+00:00','kickoff':'2026-12-01T12:41:00+00:00'},
        'other': {'external_game_id':'a', 'away':'CAR','home':'PIT','observed_at':'2026-12-01T12:28:00+00:00','kickoff':'2026-12-01T12:41:00+00:00'},
        'listing_end':'2026-12-01T12:30:00+00:00','clock_uncertainty_seconds':0,
        'sources_independent_and_verified':True,'first_manifest_inventory_verified':True,
        'prior_manifest_exists':False,'schedule_changed_since_manifest':False}
checks = []
def check(name, edit, expected, reason=None):
    x=copy.deepcopy(base); edit(x); result=evaluate(x)
    assert result['pass'] == expected and (reason is None or reason in result['reasons']), (name,result)
    checks.append({'name':name,'result':result})
check('valid hypothetical',lambda x:None,True)
check('false time valid',lambda x:x['espn'].update(time_valid=False),False,'time_not_valid')
check('missing time valid',lambda x:x['espn'].pop('time_valid'),False,'time_not_valid')
check('string time valid',lambda x:x['espn'].update(time_valid='true'),False,'time_not_valid')
check('kickoff mismatch',lambda x:x['other'].update(kickoff='2026-12-01T12:42:00+00:00'),False,'kickoff_mismatch')
check('identity mismatch',lambda x:x['espn'].update(event_id='other'),False,'event_id_mismatch')
check('reversed teams',lambda x:x['other'].update(away='PIT',home='CAR'),False,'team_mismatch')
check('missing external identity',lambda x:x['other'].pop('external_game_id'),False,'missing_external_game_id')
check('uncertified source independence',lambda x:x.update(sources_independent_and_verified=False),False,'source_independence_unverified')
check('prior zero-row manifest',lambda x:x.update(prior_manifest_exists=True),False,'prior_or_unknown_manifest')
check('manifest inventory unknown',lambda x:x.update(first_manifest_inventory_verified=False),False,'manifest_inventory_unverified')
check('rescheduled',lambda x:x.update(schedule_changed_since_manifest=True),False,'changed_or_unknown_schedule')
check('schedule after listing',lambda x:x['espn'].update(observed_at='2026-12-01T12:30:01+00:00'),False,'espn_schedule_not_timely')
check('stale independent schedule',lambda x:x['other'].update(observed_at='2026-11-30T12:29:59+00:00'),False,'other_schedule_not_timely')
def kickoff(x,s):
    x['espn']['kickoff']=s; x['other']['kickoff']=s
check('exact ten minute cutoff',lambda x:kickoff(x,'2026-12-01T12:40:00+00:00'),False,'within_conservative_cutoff')
check('one second beyond cutoff',lambda x:kickoff(x,'2026-12-01T12:40:01+00:00'),True)
check('uncertainty eats margin',lambda x:x.update(clock_uncertainty_seconds=60),False,'within_conservative_cutoff')
check('negative uncertainty',lambda x:x.update(clock_uncertainty_seconds=-1),False,'malformed_input')
check('boolean uncertainty',lambda x:x.update(clock_uncertainty_seconds=True),False,'malformed_input')
check('naive timestamp',lambda x:x['espn'].update(kickoff='2026-12-01T12:41:00'),False,'malformed_input')
check('equivalent offset timestamp',lambda x:x['other'].update(kickoff='2026-12-01T04:41:00-08:00'),True)
check('malformed missing field',lambda x:x.pop('listing_end'),False,'malformed_input')

# Only the four conflicting schedule rows; mtime is used as a hypothetical
# observation time, not certified source publication. No listing is requested.
rows=[]
for r in d['pairs']:
    if r['status'] != 'kickoff_mismatch': continue
    e, a=r['espn'][0],r['archive'][0]
    x=copy.deepcopy(base)
    x['expected']={'event_id':e['event_id'],'away':r['away'],'home':r['home']}
    x['espn'].update(event_id=e['event_id'],away=e['away'],home=e['home'],time_valid=e['time_valid'],kickoff=e['utc'],observed_at=d['inputs'][0]['mtime_utc'])
    x['other'].update(external_game_id=a['game_id'],away=a['away'],home=a['home'],kickoff=a['utc'],observed_at=d['inputs'][1]['mtime_utc'])
    # Source independence and manifest inventory are unknown, not attested.
    x.update(sources_independent_and_verified=False,first_manifest_inventory_verified=False)
    result=evaluate(x)
    assert not result['pass'] and 'time_not_valid' in result['reasons'] and 'kickoff_mismatch' in result['reasons']
    rows.append({'away':r['away'],'home':r['home'],'event_id':e['event_id'],'result':result})
assert len(rows)==4
out={'schedule_source':'round_144/schedule_comparison_v2.json', 'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
     'synthetic_tests':len(checks),'synthetic_passed':len(checks),'tests':checks,'four_schedule_rows':rows,
     'limitations':['All listing timestamps are hypothetical. Archive mtime is not source publication.',
                    'Independent source provenance and manifest inventory are unverified. The gate is offline and does not authorize capture.',
                    'No original selection, quote, settlement, or protected cohort contents were read.']}
p=HERE/'audit_results.json'
with p.open('x') as f:json.dump(out,f,indent=2,sort_keys=True);f.write('\n')
print(json.dumps({'synthetic_tests':len(checks),'passed':len(checks),'archived_disagreements_rejected':len(rows)}))
