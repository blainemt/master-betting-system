#!/usr/bin/env python3
"""Cross-check the final report, source artifacts, freeze times and machine summary."""
import json,re,subprocess,datetime as dt,hashlib
from pathlib import Path
O=Path(__file__).resolve().parent;R=O.parents[1];report=(O/'REPORT.md').read_text();z=json.loads((O/'summary.json').read_text());tickets=json.loads((O/'ticket_results.json').read_text());exp=json.loads((O/'experiment_results.json').read_text());roi=json.loads((O/'nhl_roi_ci.json').read_text());
for title in ('## Grading (Dec 3)','## Prereg scoring','## Health/Rollbacks','## Calibration refits/preregs','## Experiment'):assert title in report
last=report.rstrip().splitlines()[-1];assert re.fullmatch(r'NIGHTLY_SUMMARY: promoted=.*; rolled_back=.*; flagged=.*; key_learning=.*; confidence=(high|moderate|low)',last)
assert z['grading']['tickets']['n']==30 and abs(z['grading']['tickets']['net']+31.4636)<1e-10 and z['grading']['tickets']['roi']==-1
assert len(z['grading']['tickets']['grid'])==20 and sum(v['nominal_target_reached']>0 for v in z['grading']['tickets']['grid'].values())==7
assert z['experiment']['coverage']['parsed_games']==4395 and z['experiment']['price_comparison_2026']['spread']['vs_ask']['n']==262 and z['experiment']['forward_capture']['sides_captured']==12
assert abs(z['experiment']['roi_date_game_intervals']['spread']['roi_after_fees']-roi['spread']['roi_after_fees'])<1e-12
assert z['health_rollbacks']['promoted']==[] and z['health_rollbacks']['rolled_back']==[]
assert all(json.loads(line) for line in (O/'look_append.txt').read_text().splitlines());assert (O/'look_append.txt').read_bytes()==(O/'look_append.jsonl').read_bytes()
assert '18 passed' in (O/'pytest.log').read_text();assert json.loads((O/'verification.json').read_text())['checks']=='pass';assert json.loads((O/'nhl_verification.json').read_text())['checks']=='pass';assert json.loads((O/'forward_verification.json').read_text())['checks']=='pass'
for commit in z['commits']:subprocess.run(['git','cat-file','-e',commit+'^{commit}'],cwd=R,check=True)
for commit in ('7f8714c54','940288258','b5b5ef2c7'):
 timestamp=subprocess.check_output(['git','show','-s','--format=%cI',commit],cwd=R,text=True).strip();assert dt.datetime.fromisoformat(timestamp)<dt.datetime.fromisoformat('2026-12-04T09:00:00-08:00')
assert hashlib.sha256((O/'nhl_pbp_manifest.json.gz').read_bytes()).hexdigest()==json.loads((O/'frozen_nhl_regime.json').read_text())['source_sha256']['nhl_pbp_manifest.json.gz']
out={'checks':'pass','required_sections':5,'final_summary_line':last,'report_sha256':hashlib.sha256((O/'REPORT.md').read_bytes()).hexdigest(),'summary_sha256':hashlib.sha256((O/'summary.json').read_bytes()).hexdigest(),'freeze_commits_checked':['7f8714c54','940288258','b5b5ef2c7'],'tests_passed':18,'forward_settled_games':0,'nhl_priced_predictions':524,'notes':'Report commit cannot contain its own hash; COMMITS lists all earlier commits from this pass.'};(O/'final_audit.json').write_text(json.dumps(out,indent=2)+'\n');print(json.dumps(out,indent=2))
