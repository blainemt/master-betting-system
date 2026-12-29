"""Audit delivered snapshots without network, account access or shared writes."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import sys
sys.dont_write_bytecode=True
from collections import Counter
from datetime import datetime, timedelta
import hashlib
import json
import math
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT=Path('/workspace/master-betting')
BASE=ROOT/'research/codex_nov5_today_only'
DEST=ROOT/'research/live_snipe/nov5/today_only'
sys.path.insert(0,str(ROOT))
from research.codex_nov5_spec_alts.score_spec import key,dt
from research.codex_nov4_kalshi.score import calibrate
from models.sport_priors.team_scores import score_samples,masses,calibrated_masses
from models import gamelines_certified as rebuilt
from engine import leg_floor

def read(p):return json.loads(Path(p).read_text())

def main():
    hashes={**read(BASE/'model_hashes.json'),**read(BASE/'additional_input_hashes.json')}
    for path,sha in hashes.items():
        assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==sha,path
    rows=read(DEST/'cands_eligible.json');summary=read(DEST/'exclusion_summary.json')
    games={(g['sport'],g['event_id']):g for g in read(BASE/'schedule_verified.json')}
    assert len(rows)==len({r['ticker'] for r in rows})==summary['eligible']
    assert summary['same_day_filter']>=summary['future_day_rejected']>0
    artifacts=read(ROOT/'research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json')
    cal=read(ROOT/'data/iteration/cal_blend_v1.json')
    panels={r['gid']:r for r in read(ROOT/'research/codex_nov5_best_mix/cbb_rebuild_panel_receipt.json')}
    predictions={s:{key(p['display']):p for p in read(ROOT/f'data/predictions/{s}_2026-11-05.json')['players'].values()} for s in ('nba','nhl')}
    max_difference=0.
    for r in rows:
        g=games[r['sport'],r['event_id']]
        assert r['eligible'] and not r['rejection_reasons'] and r['status']=='active'
        assert r['local_start_date']=='2026-11-05'
        assert dt(r['start_utc']).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat()=='2026-11-05'
        assert r['start_utc']==g['start_utc'] and g['state']==r['pregame_state']=='pre'
        assert dt(r['start_utc'])>=dt(summary['captured_at'])+timedelta(minutes=20)
        assert dt(r['start_utc'])>=dt(r['captured_at'])+timedelta(minutes=20)
        assert dt(summary['captured_at'])-dt(r['captured_at'])<timedelta(minutes=3)
        assert r['p']==r['model_p'] and r['price']==r['ask_now']
        assert .55<=r['price']<=.97 and r['price']<=r['p'] and r['p']-r['price']<=.15+1e-12
        assert not leg_floor.check_slip([r],'kalshi')
        assert not r['certified'] and r['features_asof']<'2026-11-05'
        if r['kind']=='PROP':
            assert r['role_evidence'] and r['injury_status'].lower() in ('not listed','active','probable')
            model=predictions[r['sport']][key(r['player'])]['markets'][r['market']]
            if model.get('pmf'):
                raw=max(0.,min(1.,1-sum(model['pmf'][:math.floor(r['line'])+1])))
            else:
                q=model['quantiles'];raw=max(.5/(len(q)+1),min(1-.5/(len(q)+1),1-(sum(v<=r['line'] for v in q)+.5)/(len(q)+1)))
            p=calibrate(raw,cal['platt']['over|'+r['sport']])
        elif r['sport']=='cbb':
            side='home' if r['team']==g['home'] else 'away'
            kwargs=dict(team=side) if r['market']=='TEAM_TOTAL' else {}
            result=rebuilt.forecast('cbb','2026-11-05',dict(panel_row=panels[r['event_id']]),r['market'],
                'over' if r['market'] in ('TOTAL','TEAM_TOTAL') else side,
                -float(r['line']) if r['market']=='SPREAD' else float(r['line'] or 0),**kwargs)
            p=min(result['raw_prob'],result['prob'],r['retained_round4_p'])
        else:
            samples=score_samples([r['home_mean'],r['away_mean']],artifacts[r['sport']])
            side='home' if r['team']==g['home'] else 'away'
            kwargs=dict(selection='over' if r['market'] in ('TOTAL','TEAM_TOTAL') else side)
            if r['market']=='TEAM_TOTAL':kwargs['team']=side
            raw=masses(samples,r['market'],-float(r['line']) if r['market']=='SPREAD' else float(r['line'] or 0),**kwargs)
            mapped=calibrated_masses(raw,artifacts[r['sport']]['calibrators'][r['market']])
            p=min(raw['win'],mapped['win'])
        max_difference=max(max_difference,abs(p-r['p']))
        assert abs(p-r['p'])<1e-12,r['ticker']
    assert not any((DEST/f'chosen_T{target}.json').exists() for target in (100,250,500))
    for target in (100,250,500):
        blocked=read(DEST/f'chosen_T{target}.blocked.json')
        assert blocked['status']=='BLOCKED' and blocked['target']==blocked['suggested_MIN_MULT']==target
        assert all(attempt['status']==2 for attempt in blocked['solver'])
    bound=read(BASE/'feasibility_bound.json')
    assert bound['weak_dependence_upper_bound']<100
    receipts=read(BASE/'get_receipts.json')
    assert receipts and all(r['method']=='GET' and r['status']==200 for r in receipts)
    assert all('/portfolio/' not in str(r) and '/communications/' not in str(r) for r in receipts)
    result=dict(status='PASS',eligible_candidates=len(rows),independently_recomputed_model_probabilities=len(rows),
        maximum_probability_difference=max_difference,source_hashes_checked=len(hashes),
        same_day_and_20min_buffer_checked_at=summary['captured_at'],
        blocked_targets=[100,250,500],weak_dependence_max_posted=bound['weak_dependence_upper_bound'],
        all_recorded_requests_are_public_or_market_GET=True,
        limitation='Eligibility is a timestamped snapshot; PENN @ ILL expires at 17:10 PT. No executable ticket emitted.')
    with (BASE/'verification.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()
