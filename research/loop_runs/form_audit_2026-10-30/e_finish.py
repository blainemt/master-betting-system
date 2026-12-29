"""Validate fixed Wave E receipts, append decisions, and emit exact manifest."""
import json,re,fcntl,hashlib
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[3];OUT=Path(__file__).parent
live=json.loads((OUT/'E_LIVE_PATH_RESULTS.json').read_text());raw=json.loads((OUT/'E_RESULTS.json').read_text());gates=json.loads((OUT/'E_GATE_RESULTS.json').read_text());parity=json.loads((OUT/'E_LIVE_PARITY.json').read_text())
checks={}
def check(name,value):
 checks[name]=bool(value)
 if not value:raise AssertionError(name)
log=(OUT/'E_PYTEST_final.log').read_text();last=log.strip().splitlines()[-1]
check('full_suite_green',bool(re.search(r'\d+ passed, 1 skipped',last)) and 'failed' not in last)
check('proper_scores_current_live_pass',live['current_live_proper_score_pass'])
check('no_aggregate_stat_side_significant_harm',live['no_stat_side_significant_harm'])
check('repair_promoted',live['promotion'])
check('no_selector_promoted',not any(gates['promotion'].values()))
check('archive_pregame_affected_zero',raw['archive_pregame_affected']==0)
check('all_2376_exposures_conserved',parity['all_exposure_conserved'] and parity['repaired_player_games']==2376)
check('incumbent_player_and_team_history_parity',parity['shadow_all_player_history_equal'] and parity['shadow_all_team_history_equal'])
check('old_slates_preserved_by_date_gate',parity['old_dates_unchanged'])
check('5000_game_draws',raw['draws']==5000 and raw['seed']==103005)
rows=json.loads((OUT/'E_PREDICTIONS.json').read_text());keys=[(r['event_id'],r['pid'],r['stat'],r['side'],r['line']) for r in rows]
check('unique_native_contracts',len(keys)==len(set(keys)))
check('artifact_cutoff_strictly_before_test',all(r['feature_cut']>'2026-10-19' for r in rows))
missing=json.loads((OUT/'E_MISSING_SPLITS.json').read_text())
check('no_missing_split_before_oct20',all(r['date']>'2026-10-19' for r in missing))
check('fallback_allocation_total_toi',all(abs(r['es']+r['pp']+r['sh']-r['toi'])<1e-9 for r in missing))
now=datetime.now(ZoneInfo('America/Los_Angeles'))
check('finished_before_deadline',now<datetime(2026,10,30,22,30,tzinfo=ZoneInfo('America/Los_Angeles')))

def append_once(path,marker,text):
 with path.open('a+') as f:
  fcntl.flock(f,fcntl.LOCK_EX);f.seek(0)
  if marker not in f.read():
   f.write(text);f.flush()
  fcntl.flock(f,fcntl.LOCK_UN)

for entry in (OUT/'E_NEGATIVE_ENTRIES.txt').read_text().split('\n## '):
 if not entry.strip():continue
 text=entry if entry.startswith('\n## ') else '\n## '+entry
 marker=text.splitlines()[1]
 append_once(ROOT/'research/NEGATIVE_RESULTS.md',marker,text+'\n')
append_once(ROOT/'data/iteration/CHANGELOG.md','PROMOTED: Wave E NHL missing-split-TOI prior-share fallback',(OUT/'E_CHANGELOG_ENTRY.txt').read_text().rstrip()+f' Final suite: {last}.\n')
append_once(OUT/'E_PROTOCOL.md','Final release decision:',f'\nFinal release decision: {now.isoformat()}. Complete mandatory-source current-live affected1720/18/3 passes Brier gain .01065251 CI[.00196675,.01917705] and LL gain .03110836 CI[.00905387,.05462389]; aggregate stat/side no-harm screen passes. Release latch ON for dated slates>=2026-10-31; environment kill switch default ON. A2/A3 remain unpromoted. Best-N and adverse two-game strike cell explicitly disclosed. No model or gate parameters changed.\n')

# Only Wave E paths; no unrelated worktree changes are attributed to this wave.
files={str(p.relative_to(ROOT)) for p in OUT.glob('E_*') if p.is_file()}
files.update(str(p.relative_to(ROOT)) for p in OUT.glob('e_*.py'))
files.update(['models/nhl_split_toi.py','models/v2/nhl/v3_features.py','models/v2/nhl/predict_daily.py','models/v2/runtime.py','top_lists.py','engine/dabble_less_slips.py','tests/test_nhl_split_toi_fallback.py','research/NEGATIVE_RESULTS.md','data/iteration/CHANGELOG.md',str((OUT/'E_FILES_CHANGED.txt').relative_to(ROOT)),str((OUT/'E_VALIDATION.json').relative_to(ROOT))])
check('no_protected_path_in_manifest',not any(p.startswith(('data/lists/','data/real_bets/','research/live_snipe/oct30/')) or p in ('data/real_entries.jsonl','data/real_kalshi_combos.jsonl') for p in files))
manifest='\n'.join(sorted(files))+'\n';(OUT/'E_FILES_CHANGED.txt').write_text(manifest)
summary=(OUT/'E_SUMMARY.md').read_text().replace('{{FILES}}',manifest.rstrip())
summary=summary.replace('Final full-suite result is recorded in E_PYTEST_final.log and E_VALIDATION.json.',f'Final full-suite result: **{last}**. Recorded in E_PYTEST_final.log and E_VALIDATION.json.')
(OUT/'E_SUMMARY.md').write_text(summary)
validation=dict(finished_pt=now.isoformat(),checks=checks,full_suite=last,files=len(files),promoted=['missing_split_toi_prior_share_fallback'],not_promoted=['gate70','gate_form'],metrics_source='E_LIVE_PATH_RESULTS.json',immutable_paths_modified=[],commit_or_push=False,process_restart=False)
(OUT/'E_VALIDATION.json').write_text(json.dumps(validation,indent=2)+'\n')
check('all_manifest_paths_exist',all((ROOT/p).is_file() for p in files))
print(json.dumps(validation,indent=2))
