"""Read-only outcome reconciliation and preservation audit before local commit."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[1]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    protected=json.loads((HERE/'protected_before.json').read_text())
    changed=[name for name,value in protected.items() if not (ROOT/name).exists() or sha(ROOT/name)!=value]
    assert not [n for n in changed if n.startswith(('data/real_bets/','research/dabble_tracking/slips/'))]
    k=json.loads((HERE/'grading_v3/kalshi_grades.json').read_text())
    assert len(k['tickets'])==14 and all(t['status']=='loss' for t in k['tickets'])
    assert all(t['receipt_leg_count_matches'] is not False for t in k['tickets'])
    checked=0
    for t in k['tickets']:
        assert t['counts']==dict(Counter(r['result'] for r in t['legs']))
        assert t['counts'].get('loss',0)>0
        for r in t['legs']:
            p=ROOT/r['refresh_evidence'] if r.get('refresh_evidence') else HERE/'grading_v1/kalshi'/f"{r['ticker']}.json"
            m=json.loads(p.read_text()).get('market',{})
            if r['result'] in ('win','loss'):
                assert m.get('ticker')==r['ticker'] and m['status'] in ('settled','finalized')
                assert r['result']==('win' if m['result']==r.get('side','yes') else 'loss')
                checked+=1
            elif r['result']=='pending':assert r['ticker'].split('-')[1].startswith('26NOV04')
    d=json.loads((HERE/'grading_v2/dabble_grades.json').read_text())
    recent=[s for s in d['slips'] if s['date']>='2026-11-02']
    assert all(s['counts'].get('unresolved',0)==0 for s in recent)
    rows=json.loads((HERE/'grading_v2/dabble_legs.json').read_text())
    assert all((ROOT/r['box_source']).exists() for r in rows if r.get('box_source'))
    neers=[r for r in rows if r['date']=='2026-11-03' and r['player']=='Riley Neer']
    assert len(neers)==3 and all(r['actual']==54 and r['result']=='win' for r in neers)
    g=json.loads((HERE/'nov4_game_line_candidates.json').read_text())
    assert len(g['candidates'])==90
    for r in g['candidates']:
        assert abs(r['model_prob']+r['loss_prob']+r['push_prob']-1)<1e-8
        assert r['combo_eligible'] is False and r['ticker'] is None
        assert r['features_asof']<'2026-11-04'
    daily=json.loads((HERE/'nov4_daily_top_bets.json').read_text())
    assert [len(r.get('rows',[])) for r in daily['runs']]==[0,100,40,0,0]
    assert not [r for run in daily['runs'] for r in run.get('rows',[]) if r['recovery_calibrated_p'] is not None]
    report=(ROOT/'REPORT.md').read_text()
    for link in re.findall(r'\]\(([^)]+)\)',report):
        if '://' not in link:assert (ROOT/link).exists(),link
    log=(HERE/'tests_verified.log').read_text();assert '85 passed' in log
    source_paths=[ROOT/'engine/recovery_calibration.py',ROOT/'models/sport_priors/team_scores.py',ROOT/'tests/test_recovery_2026_11_03.py']+list(HERE.glob('*.py'))
    for path in source_paths:compile(path.read_text(),str(path),'exec')
    result=dict(status='pass',tests='85 passed',kalshi_tickets=14,kalshi_binary_component_appearances_verified=checked,
      future_pending_component_appearances=sum(t['counts'].get('pending',0) for t in k['tickets']),
      protected_real_bets_and_slips_unchanged=True,concurrent_list_changes=changed,
      official_parent_unresolved=[t['tag'] for t in k['tickets'] if t['official_parent_result'] is None],
      grading_outputs='v3 Kalshi, v2 Dabble; v1 retained as capture/reconciliation evidence',
      no_service_control_or_trading_commands=True,service_continuity='No restart issued; independent continuous PID proof is unavailable',
      report_previous_version_preserved=sha(HERE/'previous_root_REPORT.md'),
      preserved_input_snapshot_sha256=sha(HERE/'grading_v1/pick_log_snapshot.json.gz'))
    with (HERE/'validation.json').open('x') as f:json.dump(result,f,indent=2);f.write('\n')
    print(json.dumps({k:v for k,v in result.items() if k!='concurrent_list_changes'}))


if __name__=='__main__':main()
