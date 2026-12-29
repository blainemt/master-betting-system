from datetime import datetime, timezone, timedelta
from pathlib import Path
import hashlib, json, subprocess

P = Path(__file__).resolve().parent
r = json.loads((P / 'weather_check.json').read_text())
parse = lambda s: datetime.fromisoformat(s.replace('Z', '+00:00'))
checks = {}
for key in ('schedule_receipt', 'point_receipt', 'hourly_receipt'):
    item = r[key]
    content = (P / item['file']).read_bytes()
    checks[key + '_hash'] = hashlib.sha256(content).hexdigest() == item['sha256']
    checks[key + '_size'] = len(content) == item['bytes']
    checks[key + '_order'] = parse(item['requested_utc']) <= parse(item['received_utc'])
committed = parse(subprocess.check_output(['git','show','-s','--format=%cI',r['prereg_commit']],text=True).strip())
checks['commit_precedes_request'] = committed < parse(r['schedule_receipt']['requested_utc'])
kick = parse(r['matches'][0]['kickoff'])
h = json.loads((P / r['hourly_receipt']['file']).read_bytes())['properties']['periods']
cover = [p for p in h if parse(p['startTime']) <= kick < parse(p['endTime'])]
checks['no_covering_hour'] = len(cover) == r['periods_covering_kickoff'] == 0
checks['end_before_kickoff'] = parse(h[-1]['endTime']) < kick
checks['schedule_pre_and_lead'] = r['matches'][0]['state'] == 'pre' and kick - parse(r['hourly_receipt']['received_utc']) >= timedelta(hours=3)
checks['no_enrollment_or_economic_test'] = not r['economic_enrollment'] and r['new_tests_run'] == 0
out = {'checks':checks,'all_passed':all(checks.values()),'limitations':'Hash and structural checks only: no independent schedule, issuance, venue, market, or outcome authentication.'}
(P/'verification.json').write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out,indent=2))
raise SystemExit(0 if out['all_passed'] else 1)
